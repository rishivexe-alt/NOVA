#!/usr/bin/env bash
# Terminal 1: PX4 + Gazebo, no 3D window, half speed. SIMULATION ONLY.
cd "${PX4_DIR:-$HOME/PX4-Autopilot}" || exit 1
PX4_SIM_SPEED_FACTOR=${SPEED:-0.5} HEADLESS=1 make px4_sitl "gz_${MODEL:-x500}"
