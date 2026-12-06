#!/usr/bin/env bash
set -e

source /opt/ros/jazzy/setup.bash
source "$HOME/mbot_ws/install/setup.bash"

exec ros2 launch mbot_ranger_teleop teleop.launch.py "address:=${MBOT_ADDRESS}"
