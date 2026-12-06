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
        ("share/" + package_name + "/web", glob("web/*")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="You",
    maintainer_email="you@example.com",
    description="Browser teleoperation of a Makeblock mBot Ranger with a Raspberry Pi camera.",
    license="MIT",
    entry_points={
        "console_scripts": [
            "bridge = mbot_ranger_teleop.bridge_node:main",
            "mjpeg_server = mbot_ranger_teleop.mjpeg_server:main",
            "mbot_scan = mbot_ranger_teleop.scan:main",
            "mbot_test = mbot_ranger_teleop.motor_test:main",
        ],
    },
)
