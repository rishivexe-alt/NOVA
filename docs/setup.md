# Setup

## Requirements

| Component | Version |
|---|---|
| Ubuntu | 24.04, native or WSL2 |
| Gazebo | Harmonic (Sim 8) |
| PX4 | `v1.18.0-beta1-302-g6f41d858b9`, built in `~/PX4-Autopilot` |

PX4's [WSL2 guide](https://docs.px4.io/main/en/dev_setup/dev_env_windows_wsl.html) covers Windows. For the
exact PX4 version, run `git checkout 6f41d858b9` and `git submodule update --init --recursive` before building.

## Install

Clone to `~/NOVA`, then run each script in order. Each one ends with `STEP n OK`.

| Script | Installs | Where |
|---|---|---|
| `1_install_ros.sh` | ROS 2 Jazzy, Foxglove Bridge, build tools | `/opt/ros/jazzy` (uses sudo) |
| `2_build_agent.sh` | Micro XRCE-DDS Agent v2.4.3 | `~/NOVA/tools` |
| `3_python.sh` | PyTorch (CPU), OpenCV, YOLOv8, starter clips | `~/NOVA/.venv` |
| `4_build_ws.sh` | `px4_msgs` and NOVA, then runs the tests | `~/NOVA/ros2_ws` |

Nothing edits `~/.bashrc`. For manual ROS commands, run `source ~/NOVA/scripts/env.sh` in that terminal.

## Tuning

Edit `ros2_ws/src/nova_drone_ai/config/nova.yaml`, then run `4_build_ws.sh` again.

| Parameter | Default | Effect |
|---|---|---|
| `inference_fps` | 5.0 | Upper limit on inference rate |
| `inference_size` | 512 | Smaller is faster; larger finds smaller people |
| `confidence` | 0.35 | Detection threshold |
| `airborne_debounce_s` | 0.5 | How long to confirm a takeoff |
| `status_timeout_s` | 3.0 | When telemetry counts as lost |

## Downloads that stall in WSL

`curl.exe` uses the Windows connection from inside Ubuntu:

```bash
cd /mnt/c/Users/<you>/Downloads
curl.exe -fL -o ros2-apt-source.deb https://github.com/ros-infrastructure/ros-apt-source/releases/download/1.3.0/ros2-apt-source_1.3.0.noble_all.deb
sudo dpkg -i ros2-apt-source.deb && sudo apt-get update

curl.exe -fL -o yolov8n.pt https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt
mkdir -p ~/NOVA/models && cp yolov8n.pt ~/NOVA/models/
```

Then run the script again.
