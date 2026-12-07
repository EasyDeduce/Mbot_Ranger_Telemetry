"""Start teleop, sensor/autonomy nodes, the dashboard, and AMB82 RTSP proxy."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess
from launch.substitutions import EnvironmentVariable, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    web_dir = os.path.join(get_package_share_directory("mbot_ranger_teleop"), "web")
    mediamtx_config = os.path.join(
        get_package_share_directory("mbot_ranger_teleop"), "config", "mediamtx.yml"
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument("web_port", default_value="8080"),
            DeclareLaunchArgument(
                "camera_rtsp_url",
                default_value=EnvironmentVariable("AMB82_RTSP_URL", default_value="rtsp://127.0.0.1:554"),
                description="AMB82 Mini RTSP source URL",
            ),
            DeclareLaunchArgument("line_port", default_value="9", description="Me line follower on a blue-tag Auriga port; Ranger factory default is 9"),
            DeclareLaunchArgument("ultrasonic_port", default_value="10"),
            DeclareLaunchArgument("sensor_poll_rate", default_value="10.0"),
            DeclareLaunchArgument("led_offset", default_value="0"),
            DeclareLaunchArgument("joystick_center_x", default_value="512"),
            DeclareLaunchArgument("joystick_center_y", default_value="512"),
            DeclareLaunchArgument("joystick_deadzone", default_value="0.10"),
            DeclareLaunchArgument("joystick_invert_x", default_value="false"),
            DeclareLaunchArgument("joystick_invert_y", default_value="false"),
            DeclareLaunchArgument("transport", default_value="rfcomm", description="rfcomm (classic, works) or ble"),
            DeclareLaunchArgument("address", default_value="", description="robot's classic Bluetooth address, e.g. 00:1B:10:60:0C:8D"),
            DeclareLaunchArgument("max_speed", default_value="150", description="motor units, 0-255"),
            DeclareLaunchArgument("invert_linear", default_value="false", description="flip forward/backward only"),
            DeclareLaunchArgument("invert_angular", default_value="false", description="invert ROS yaw at the motor bridge if wheel wiring requires it"),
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
                        "line_port": ParameterValue(LaunchConfiguration("line_port"), value_type=int),
                        "ultrasonic_port": ParameterValue(LaunchConfiguration("ultrasonic_port"), value_type=int),
                        "sensor_poll_rate": ParameterValue(LaunchConfiguration("sensor_poll_rate"), value_type=float),
                        "led_offset": ParameterValue(LaunchConfiguration("led_offset"), value_type=int),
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
                executable="autonomy_manager",
                output="screen",
            ),
            ExecuteProcess(
                cmd=["mediamtx", mediamtx_config],
                output="screen",
                additional_env={
                    "MTX_PATHS_AMB82_SOURCE": LaunchConfiguration("camera_rtsp_url"),
                },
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
