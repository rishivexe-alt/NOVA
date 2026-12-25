#!/usr/bin/env bash
# Terminal 3: flight gate, vision and Foxglove Bridge.
. "$(dirname "$0")/env.sh"
exec ros2 launch nova_drone_ai nova_system.launch.py "$@"
