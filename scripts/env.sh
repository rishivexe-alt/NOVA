# Usage: source ~/NOVA/scripts/env.sh   (affects this terminal only)
_nova="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
. "${ROS_SETUP:-/opt/ros/jazzy/setup.bash}"
. "$_nova/ros2_ws/install/setup.bash"
# Lets ROS nodes import torch, OpenCV and YOLO from the NOVA environment.
[ -d "$_nova/.venv" ] && export PYTHONPATH="$(echo "$_nova"/.venv/lib/python3*/site-packages):$PYTHONPATH"
export YOLO_OFFLINE=true
unset _nova
