#!/usr/bin/env bash
# Terminal 2: the PX4 <-> ROS 2 bridge.
NOVA="$(cd "$(dirname "$0")/.." && pwd)"
exec "$NOVA/tools/agent/build/MicroXRCEAgent" udp4 -p 8888
