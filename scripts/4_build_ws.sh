#!/usr/bin/env bash
# Builds px4_msgs from YOUR PX4 checkout (so the definitions always match),
# then the NOVA package. Only the messages NOVA needs, to save time and RAM.
set -eo pipefail
NOVA="$(cd "$(dirname "$0")/.." && pwd)"
PX4="${PX4_DIR:-$HOME/PX4-Autopilot}"
MSGS="VehicleStatus VehicleLandDetected VehicleLocalPosition VehicleGlobalPosition VehicleOdometry"
PKG="$NOVA/ros2_ws/src/px4_msgs"
. "${ROS_SETUP:-/opt/ros/jazzy/setup.bash}"

git -C "$PX4" describe --tags --always | tee "$NOVA/ros2_ws/px4_version.txt"
V=$(grep -oP 'MESSAGE_VERSION = \K\d+' "$PX4/msg/versioned/VehicleStatus.msg")
if ! grep -q "status_topic: .*_v$V\b" "$NOVA/ros2_ws/src/nova_drone_ai/config/nova.yaml"; then
  echo "STOP: this PX4 has VehicleStatus v$V; update status_topic in config/nova.yaml"; exit 1
fi
if [ ! -d "$PKG" ]; then
  git clone -q --depth 1 -b release/1.18 https://github.com/PX4/px4_msgs.git "$PKG"
fi
rm -f "$PKG"/msg/*.msg "$PKG"/srv/*.srv
for m in $MSGS; do cp "$PX4/msg/versioned/$m.msg" "$PKG/msg/"; done

cd "$NOVA/ros2_ws"
export MAKEFLAGS=-j2 CMAKE_BUILD_PARALLEL_LEVEL=2
colcon build --executor sequential --packages-select px4_msgs nova_drone_ai \
  --cmake-args -DBUILD_TESTING=OFF
. install/setup.bash
ros2 interface show px4_msgs/msg/VehicleStatus | grep MESSAGE_VERSION
( cd src/nova_drone_ai && python3 -m pytest -q test )
echo "STEP 4 OK"
