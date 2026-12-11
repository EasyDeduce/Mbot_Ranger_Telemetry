from glob import glob

from setuptools import find_packages, setup

package_name = "mbot_ranger_teleop"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        ("share/" + package_name + "/launch", glob("launch/*.py")),
        ("share/" + package_name + "/config", glob("config/*.yml")),
        ("share/" + package_name + "/web", glob("web/*")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="You",
    maintainer_email="you@example.com",
    description="Browser teleoperation and sensor autonomy for a Makeblock mBot Ranger with onboard Raspberry Pi camera video.",
    license="MIT",
    entry_points={
        "console_scripts": [
            "visual_mapper = mbot_ranger_teleop.slam_node:main",
            "bridge = mbot_ranger_teleop.bridge_node:main",
            "controller_mux = mbot_ranger_teleop.controller_mux:main",
            "autonomy_manager = mbot_ranger_teleop.autonomy_manager:main",
            "mbot_scan = mbot_ranger_teleop.scan:main",
            "mbot_test = mbot_ranger_teleop.motor_test:main",
        ],
    },
)
