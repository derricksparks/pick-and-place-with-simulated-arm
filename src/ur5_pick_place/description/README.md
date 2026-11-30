# description/

Robot description (URDF/Xacro) for the pick-and-place cell.

| File | What it is |
|------|------------|
| `ur5_pick_place.urdf.xacro` | Top-level robot: the UR5e from the upstream `ur_description` macro, fixed to `world`, with the gripper on `tool0`. Builds with no arguments (how the MoveIt Setup Assistant loads it); Gazebo adds `sim_gazebo:=true simulation_controllers:=<yaml>`. Used by both `bringup.launch.py` and the MoveIt config. |
| `parallel_gripper.xacro` | The project's two-finger parallel gripper macro: box body, two prismatic fingers (0–4 cm each, 0–8 cm gap; the right finger mimics the left), a `gripper_tcp` frame between the fingertips, and its own `ros2_control` block when simulated. |

Comments inside these xacro files must not contain colons: xacro copies comments into the
URDF, and `gazebo_ros2_control` parses the URDF as YAML, where a colon followed by a space
stops the controllers from loading.
