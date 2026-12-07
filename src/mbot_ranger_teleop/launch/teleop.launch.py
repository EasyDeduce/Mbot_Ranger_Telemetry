"""Start the robot bridge, web interfaces, and Raspberry Pi camera stream."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    web_dir = os.path.join(get_package_share_directory("mbot_ranger_teleop"), "web")

    return LaunchDescription(
        [
            DeclareLaunchArgument("web_port", default_value="8080"),
            DeclareLaunchArgument("camera", default_value="true", description="Start rpicam-vid and the MJPEG HTTP relay"),
            DeclareLaunchArgument("camera_tcp_port", default_value="8888"),
            DeclareLaunchArgument("camera_http_port", default_value="8081"),
            DeclareLaunchArgument("camera_width", default_value="1280"),
            DeclareLaunchArgument("camera_height", default_value="720"),
            DeclareLaunchArgument("camera_framerate", default_value="24"),
            DeclareLaunchArgument("joystick_center_x", default_value="512"),
            DeclareLaunchArgument("joystick_center_y", default_value="512"),
            DeclareLaunchArgument("joystick_deadzone", default_value="0.10"),
            DeclareLaunchArgument("joystick_invert_x", default_value="false"),
            DeclareLaunchArgument("joystick_invert_y", default_value="false"),
            DeclareLaunchArgument("transport", default_value="rfcomm", description="rfcomm (classic, works) or ble"),
            DeclareLaunchArgument("address", default_value="", description="robot's classic Bluetooth address, e.g. 00:1B:10:60:0C:8D"),
            DeclareLaunchArgument("max_speed", default_value="150", description="motor units, 0-255"),
            DeclareLaunchArgument("invert_linear", default_value="false", description="flip forward/backward only"),
            DeclareLaunchArgument("invert_angular", default_value="false", description="mirror left/right turning only"),
            DeclareLaunchArgument("invert_left", default_value="false"),
            DeclareLaunchArgument("invert_right", default_value="false"),
            DeclareLaunchArgument("swap_sides", default_value="false"),
            DeclareLaunchArgument("turn_gain", default_value="1.0", description="scales all turning, e.g. 0.5"),
            Node(
                package="mbot_ranger_teleop",
                executable="bridge",
                output="screen",
                parameters=[
                    {
                        "transport": LaunchConfiguration("transport"),
                        "address": LaunchConfiguration("address"),
                        "max_speed": ParameterValue(LaunchConfiguration("max_speed"), value_type=int),
                        "invert_linear": ParameterValue(LaunchConfiguration("invert_linear"), value_type=bool),
                        "invert_angular": ParameterValue(LaunchConfiguration("invert_angular"), value_type=bool),
                        "invert_left": ParameterValue(LaunchConfiguration("invert_left"), value_type=bool),
                        "invert_right": ParameterValue(LaunchConfiguration("invert_right"), value_type=bool),
                        "swap_sides": ParameterValue(LaunchConfiguration("swap_sides"), value_type=bool),
                        "turn_gain": ParameterValue(LaunchConfiguration("turn_gain"), value_type=float),
                    }
                ],
            ),
            Node(
                package="rosbridge_server",
                executable="rosbridge_websocket",
                output="screen",
                parameters=[{"port": 9090}],
            ),
            Node(
                package="mbot_ranger_teleop",
                executable="controller_mux",
                output="screen",
            ),
            Node(
                package="mbot_ranger_teleop",
                executable="camera_manager",
                output="screen",
                parameters=[
                    {
                        "enabled": ParameterValue(LaunchConfiguration("camera"), value_type=bool),
                        "tcp_port": ParameterValue(LaunchConfiguration("camera_tcp_port"), value_type=int),
                        "http_port": ParameterValue(LaunchConfiguration("camera_http_port"), value_type=int),
                        "width": ParameterValue(LaunchConfiguration("camera_width"), value_type=int),
                        "height": ParameterValue(LaunchConfiguration("camera_height"), value_type=int),
                        "framerate": ParameterValue(LaunchConfiguration("camera_framerate"), value_type=int),
                    }
                ],
            ),
            Node(
                package="mbot_ranger_teleop",
                executable="physical_joystick",
                output="screen",
                parameters=[
                    {
                        "center_x": ParameterValue(LaunchConfiguration("joystick_center_x"), value_type=int),
                        "center_y": ParameterValue(LaunchConfiguration("joystick_center_y"), value_type=int),
                        "deadzone": ParameterValue(LaunchConfiguration("joystick_deadzone"), value_type=float),
                        "invert_x": ParameterValue(LaunchConfiguration("joystick_invert_x"), value_type=bool),
                        "invert_y": ParameterValue(LaunchConfiguration("joystick_invert_y"), value_type=bool),
                    }
                ],
            ),
            ExecuteProcess(
                cmd=["python3", "-m", "http.server", LaunchConfiguration("web_port"), "--directory", web_dir],
                output="screen",
            ),
        ]
    )
