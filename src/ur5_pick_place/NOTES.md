# Project 1 notes log

Short, dated entries — matches the "update NOTES.md" step at the end of each day
in the Daily Plan doc. Keep each entry to 2-3 lines: what worked, what to fix.

## Template

### YYYY-MM-DD — M<n>, Day
- What got done:
- What's broken / open:
- Next step:

### 2026-11-18 — M2
- What got done: MoveIt config from the Setup Assistant (`ur5_pick_place_moveit_config`).
  Fixed what the GUI didn't save (group name, home pose, controller joints) and added
  acceleration limits. `moveit_gazebo.launch.py` runs Gazebo + move_group + RViz; plans
  from RViz execute on the Gazebo arm.
- Lessons: xacro copies comments into the URDF, and a colon followed by a space breaks
  gazebo_ros2_control's parameter parsing. A stale `install/` overlay can override apt
  packages: clean it, then start a fresh shell.
- What's broken / open: MoveIt doesn't know about the floor yet. KDL IK sometimes fails on
  reachable poses. `setup.cfg` deprecation warning.
- Next step: M3, gripper + cubes + planning scene.


### 2026-11-30 — M3.1 + M3.2
- What got done: own two-finger parallel gripper on `tool0` (`parallel_gripper.xacro`), driven
  by a GripperActionController; the right finger mimics the left. MoveIt config regenerated:
  the arm chain now ends at `gripper_tcp`, plus a `gripper` group with `open`/`closed` poses and a
  new collision matrix. Docker test: pose goal on `gripper_tcp` within 2.2 mm, the gripper opens
  and closes through MoveIt.
- Lessons: after deleting a source file, clear that package's `build/` folder (the symlink
  install leaves a dead link and the build fails). `xhost +local:docker` resets at every login.
  The Setup Assistant resets acceleration limits to false on every regenerate. MoveIt stops
  anywhere inside the goal tolerance, so use the named gripper poses for exact positions.
- What's broken / open: MoveIt still doesn't know about the floor. "No 3D sensor plugin"
  error in the move_group log is expected (no camera yet).
- Next step: M3.3, scene.yaml + a node that spawns floor-level cubes in Gazebo and adds the
  floor and cubes to MoveIt's planning scene.

### 2026-12-07 — M3.3
- What got done: `config/scene.yaml` is the single source for the floor and three cubes
  (4/5/6 cm). `scene_setup.py` spawns the cubes in Gazebo and adds the floor and cubes to
  MoveIt's planning scene in one update; `moveit_gazebo.launch.py` runs it (scene:=true).
  New `worlds/pick_place.world` adds the gazebo_ros_state plugin, so rerunning scene_setup
  moves existing cubes back to their YAML pose instead of deleting and respawning them.
  Docker test plus hands-on check: Gazebo and RViz agree, reset and live YAML edits work.
- Lessons: deleting and respawning a model with the same name races in Gazebo Classic (a
  cube got lost), so move it with /set_entity_state. Leftover gzserver/move_group after
  Ctrl+C give duplicate nodes and "no reply" service calls: `docker restart` the container.
  In Humble, GetPlanningScene returns an object's pose in `pose`; primitive_poses are relative.
- What's broken / open: planning straight to grasp height fails (finger clips the cube,
  error -2; red cube near the base, no IK, 99999). Fix in M4 with a Cartesian approach and
  ACM entries for the fingers.
- Next step: M4, pick_place_node.py.
