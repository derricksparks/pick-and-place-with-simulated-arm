#!/usr/bin/env python3
"""
M3: build the pick-and-place scene from config/scene.yaml, then exit.

1. Puts each cube in Gazebo at its YAML pose. A missing cube is spawned
   through /spawn_entity as a small SDF model with mass, inertia, friction
   and colour. A cube that already exists is moved back through
   /set_entity_state (the gazebo_ros_state plugin in worlds/pick_place.world).
2. Adds the floor and the same cubes to MoveIt's planning scene through the
   /apply_planning_scene service, so plans avoid them.

Using one YAML file for both keeps Gazebo and MoveIt in agreement about where
the cubes are. Running it again resets the scene to the YAML. Started by
moveit_gazebo.launch.py (scene:=true), or by hand to reset:
    ros2 run ur5_pick_place scene_setup --ros-args -p use_sim_time:=true
"""
import math
import os
import sys

import rclpy
import yaml
from ament_index_python.packages import get_package_share_directory
from gazebo_msgs.msg import EntityState
from gazebo_msgs.srv import GetEntityState, SetEntityState, SpawnEntity
from geometry_msgs.msg import Pose, Twist
from moveit_msgs.msg import CollisionObject, PlanningScene
from moveit_msgs.srv import ApplyPlanningScene
from rclpy.node import Node
from shape_msgs.msg import SolidPrimitive

# How long to wait for Gazebo and move_group to come up before giving up.
SERVICE_TIMEOUT_S = 120.0


def yaw_to_quaternion(yaw):
    """Rotation about z only, as (x, y, z, w). Cubes rest flat on the floor."""
    return 0.0, 0.0, math.sin(yaw / 2.0), math.cos(yaw / 2.0)


def cube_pose(cube):
    """Pose of a cube's centre: given x, y and yaw, resting on the floor (z = size/2)."""
    pose = Pose()
    pose.position.x, pose.position.y = (float(v) for v in cube["xy"])
    pose.position.z = cube["size"] / 2.0
    q = yaw_to_quaternion(float(cube.get("yaw", 0.0)))
    pose.orientation.x, pose.orientation.y, pose.orientation.z, pose.orientation.w = q
    return pose


def cube_sdf(cube):
    """SDF text for a solid cube Gazebo can simulate and the gripper can grab."""
    s = cube["size"]
    m = cube["mass"]
    inertia = m * s * s / 6.0  # solid cube, same about every axis
    r, g, b, a = cube["color"]
    geometry = f"<geometry><box><size>{s} {s} {s}</size></box></geometry>"
    return f"""<?xml version="1.0"?>
<sdf version="1.6">
  <model name="{cube['name']}">
    <link name="link">
      <inertial>
        <mass>{m}</mass>
        <inertia>
          <ixx>{inertia}</ixx><iyy>{inertia}</iyy><izz>{inertia}</izz>
          <ixy>0</ixy><ixz>0</ixz><iyz>0</iyz>
        </inertia>
      </inertial>
      <collision name="collision">
        {geometry}
        <surface>
          <friction><ode><mu>2.0</mu><mu2>2.0</mu2></ode></friction>
          <contact><ode><kp>1000000.0</kp><kd>100.0</kd><min_depth>0.001</min_depth><max_vel>0.0</max_vel></ode></contact>
        </surface>
      </collision>
      <visual name="visual">
        {geometry}
        <material>
          <ambient>{r} {g} {b} {a}</ambient>
          <diffuse>{r} {g} {b} {a}</diffuse>
        </material>
      </visual>
    </link>
  </model>
</sdf>
"""


def box_object(object_id, frame_id, size_xyz, pose):
    """A MoveIt collision box. ADD also replaces an existing object with the same id."""
    obj = CollisionObject()
    obj.header.frame_id = frame_id
    obj.id = object_id
    obj.primitives = [SolidPrimitive(type=SolidPrimitive.BOX, dimensions=[float(v) for v in size_xyz])]
    obj.primitive_poses = [pose]
    obj.operation = CollisionObject.ADD
    return obj


class SceneSetup(Node):
    def __init__(self):
        super().__init__("scene_setup")
        default_file = os.path.join(
            get_package_share_directory("ur5_pick_place"), "config", "scene.yaml")
        self.declare_parameter("scene_file", default_file)
        scene_file = self.get_parameter("scene_file").value
        with open(scene_file) as f:
            self.scene = yaml.safe_load(f)
        self.get_logger().info(f"Loaded {len(self.scene['cubes'])} cubes from {scene_file}")

        self.spawn_client = self.create_client(SpawnEntity, "/spawn_entity")
        # From the gazebo_ros_state plugin in worlds/pick_place.world
        self.get_state_client = self.create_client(GetEntityState, "/get_entity_state")
        self.set_state_client = self.create_client(SetEntityState, "/set_entity_state")
        self.apply_client = self.create_client(ApplyPlanningScene, "/apply_planning_scene")

    def wait_for(self, client, what):
        self.get_logger().info(f"Waiting for {what} ({client.srv_name}) ...")
        if not client.wait_for_service(timeout_sec=SERVICE_TIMEOUT_S):
            self.get_logger().error(f"{client.srv_name} not available after {SERVICE_TIMEOUT_S:.0f} s")
            return False
        return True

    def call(self, client, request):
        future = client.call_async(request)
        rclpy.spin_until_future_complete(self, future, timeout_sec=30.0)
        return future.result()

    def place_cubes(self):
        """Put every cube in Gazebo at its YAML pose. Returns True if all succeeded.

        A cube that is missing is spawned. A cube that already exists (from an
        earlier run, or knocked around by the arm) is moved back to its YAML
        pose and stopped, so Gazebo always ends up matching scene.yaml, the
        same as MoveIt does. Rerunning the node therefore resets the cubes.
        Moving only changes the pose; a new size, mass or colour in the YAML
        needs a fresh launch.
        """
        if not all(self.wait_for(c, "Gazebo") for c in
                   (self.spawn_client, self.get_state_client, self.set_state_client)):
            return False
        ok = True
        for cube in self.scene["cubes"]:
            name = cube["name"]
            existing = self.call(self.get_state_client, GetEntityState.Request(name=name))
            if existing is not None and existing.success:
                ok &= self.move_cube(cube)
            else:
                ok &= self.spawn_cube(cube)
        return ok

    def move_cube(self, cube):
        """Move an existing cube to its YAML pose, with zero velocity."""
        state = EntityState()
        state.name = cube["name"]
        state.pose = cube_pose(cube)
        state.twist = Twist()  # all zeros, so the cube doesn't keep sliding
        state.reference_frame = self.scene["frame_id"]
        res = self.call(self.set_state_client, SetEntityState.Request(state=state))
        if res is not None and res.success:
            self.get_logger().info(f"Moved {cube['name']} back to its scene.yaml pose")
            return True
        self.get_logger().error(f"Failed to move {cube['name']}")
        return False

    def spawn_cube(self, cube):
        """Spawn a cube that isn't in Gazebo yet."""
        req = SpawnEntity.Request()
        req.name = cube["name"]
        req.xml = cube_sdf(cube)
        req.initial_pose = cube_pose(cube)
        req.reference_frame = self.scene["frame_id"]
        res = self.call(self.spawn_client, req)
        if res is not None and res.success:
            self.get_logger().info(f"Spawned {cube['name']} in Gazebo")
            return True
        msg = res.status_message if res is not None else "no reply"
        self.get_logger().error(f"Failed to spawn {cube['name']}: {msg}")
        return False

    def add_to_moveit(self):
        """Add the floor and the cubes to MoveIt's planning scene in one update."""
        if not self.wait_for(self.apply_client, "move_group"):
            return False
        frame = self.scene["frame_id"]

        floor = self.scene["floor"]
        floor_pose = Pose()
        floor_pose.position.z = floor["top_z"] - floor["size"][2] / 2.0  # box pose is its centre
        objects = [box_object("floor", frame, floor["size"], floor_pose)]
        for cube in self.scene["cubes"]:
            s = cube["size"]
            objects.append(box_object(cube["name"], frame, [s, s, s], cube_pose(cube)))

        # is_diff means "change only what is listed", not "replace the whole scene".
        scene = PlanningScene(is_diff=True)
        scene.world.collision_objects = objects
        res = self.call(self.apply_client, ApplyPlanningScene.Request(scene=scene))
        if res is None or not res.success:
            self.get_logger().error("move_group did not apply the planning scene")
            return False
        self.get_logger().info(
            "Added to MoveIt: " + ", ".join(o.id for o in objects))
        return True


def main(args=None):
    rclpy.init(args=args)
    node = SceneSetup()
    # Run both steps even if the first fails, so one problem doesn't hide the other.
    placed = node.place_cubes()
    added = node.add_to_moveit()
    ok = placed and added
    node.get_logger().info("Scene ready" if ok else "Scene setup FAILED")
    node.destroy_node()
    rclpy.shutdown()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
