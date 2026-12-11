#!/usr/bin/env bash
set -e

source /opt/ros/jazzy/setup.bash
source "$HOME/mbot_ws/install/setup.bash"

args=("transport:=${MBOT_TRANSPORT:-rfcomm}")
if [[ -n "${MBOT_ADDRESS:-}" ]]; then args+=("address:=$MBOT_ADDRESS"); fi
if [[ -n "${MBOT_SERIAL_DEVICE:-}" ]]; then args+=("serial_device:=$MBOT_SERIAL_DEVICE"); fi
exec ros2 launch mbot_ranger_teleop teleop.launch.py "${args[@]}"
