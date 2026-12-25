#!/usr/bin/env bash
# Builds Micro-XRCE-DDS-Agent v2.4.3 (the version PX4 lists for Jazzy) inside
# ~/NOVA/tools. No sudo; nothing goes into /usr/local.
set -eo pipefail
NOVA="$(cd "$(dirname "$0")/.." && pwd)"
if [ -n "$ROS_DISTRO" ]; then echo "Use a fresh terminal without ROS sourced"; exit 1; fi
mkdir -p "$NOVA/tools"; cd "$NOVA/tools"
[ -d agent ] || git clone -b v2.4.3 --depth 1 https://github.com/eProsima/Micro-XRCE-DDS-Agent.git agent
cmake -S agent -B agent/build -DCMAKE_BUILD_TYPE=Release
cmake --build agent/build -j2
ls -lh agent/build/MicroXRCEAgent
echo "STEP 2 OK"
