#!/usr/bin/env bash
set -e

source /opt/ros/jazzy/setup.bash
source "$HOME/mbot_ws/install/setup.bash"

# The Pi 5 camera PPA libraries must take precedence over ROS's bundled path.
export LD_LIBRARY_PATH="/usr/lib/aarch64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

exec ros2 launch mbot_ranger_teleop teleop.launch.py "address:=${MBOT_ADDRESS}"
