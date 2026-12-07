import os
from glob import glob
from setuptools import find_packages, setup

package_name = "ur5_pick_place"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        # Launch files
        (os.path.join("share", package_name, "bringup", "launch"),
         glob("bringup/launch/*.launch.py")),
        # URDF / Xacro description files (vendor the UR5e xacro here in M1)
        (os.path.join("share", package_name, "description"),
         glob("description/*")),
        # Controllers, the scene (scene.yaml, M3) and poses (M5)
        (os.path.join("share", package_name, "config"),
         glob("config/*.yaml")),
        # Gazebo world (ground plane + gazebo_ros_state plugin)
        (os.path.join("share", package_name, "worlds"),
         glob("worlds/*.world")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="Drake Grace",
    maintainer_email="drakegraceblessing@gmail.com",
    description="Project 1: pick-and-place with a simulated UR5e arm, planned with MoveIt 2 in Gazebo.",
    license="MIT",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            "pick_place_node = ur5_pick_place.pick_place_node:main",
            "scene_setup = ur5_pick_place.scene_setup:main",
        ],
    },
)
