<p align="center">
  <img src="assets/banner.png" alt="NOVA: Intelligence Takes Flight" width="100%">
</p>

<p align="center">
  <a href="../../actions/workflows/ci.yml"><img src="../../actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/ROS%202-Jazzy-22314E?logo=ros" alt="ROS 2 Jazzy">
  <img src="https://img.shields.io/badge/PX4-v1.18-0a7ea4" alt="PX4 v1.18">
  <img src="https://img.shields.io/badge/Gazebo-Harmonic-f58113" alt="Gazebo Harmonic">
  <img src="https://img.shields.io/badge/YOLOv8-Nano-6f42c1" alt="YOLOv8 Nano">
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" alt="Python 3.12">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-2dd4bf" alt="MIT License"></a>
</p>

<p align="center">
  <b>A drone that knows when to look.</b><br>
  NOVA listens to live PX4 telemetry and wakes its AI vision only when the drone is really flying.
</p>

<p align="center">
  <img src="assets/demo.gif" alt="NOVA demo: grounded, takeoff, gate opens, people detected" width="85%">
</p>

## Why I built this

Running a neural network on a drone that is parked on the ground wastes compute and power. The obvious
fix is to switch the AI on when the drone arms. That is also wrong: **an armed drone can still be sitting
on the ground.**

That small gap between *armed* and *airborne* is what this project is about. NOVA fuses two PX4 signals,
vehicle status and land detection, into a flight state machine. The state machine decides, moment by
moment, whether the AI is allowed to run.

## What it does

- **Telemetry-gated inference.** YOLOv8 runs only after a confirmed, debounced takeoff, and stops on landing.
- **Fail-safe by design.** Stale telemetry, a PX4 failsafe or a silent gate node all switch the AI off.
- **Live feed switching.** One ROS 2 message moves between the standby and action feeds, with no model reload.
- **Always the newest frame.** A one-slot mailbox drops old frames, so detections stay current.
- **Full observability.** Annotated video, detections, flight state and health stream live to Foxglove.
- **Light enough for a laptop.** The complete stack runs on a Ryzen 5 with 6 GB of RAM and no GPU.

## How it works

```mermaid
flowchart LR
    QGC[QGroundControl] <-->|MAVLink| PX4
    GZ[Gazebo Harmonic] <--> PX4[PX4 SITL]
    PX4 -->|uXRCE-DDS| AG[Micro XRCE-DDS Agent]
    AG -->|vehicle_status<br>land_detected| FG

    subgraph NOVA [NOVA on ROS 2 Jazzy]
        FG[flight_gate<br>state machine] -->|ai_enable| VI[vision<br>YOLOv8n]
        SEL([video_feed_select]) --> VI
    end

    VID[(Standby and<br>action feeds)] --> VI
    VI -->|video, detections, health| FX[Foxglove]
```

The brain of the system is this state machine:

```mermaid
stateDiagram-v2
    direction LR
    [*] --> TELEMETRY_LOST
    TELEMETRY_LOST --> GROUNDED: fresh telemetry
    GROUNDED --> ARMED: armed
    ARMED --> TAKEOFF: ground flags clear
    TAKEOFF --> AIRBORNE: held for 0.5 s
    AIRBORNE --> LANDING: land mode or descending
    LANDING --> LANDED: landed for 0.5 s
    LANDED --> GROUNDED: disarmed
```

The AI is on in **AIRBORNE** and **LANDING**, and off everywhere else. Losing telemetry or entering a
failsafe closes the gate from any state.

A real flight, from the node logs:

```text
[flight_gate]: GROUNDED | AI OFF
[flight_gate]: ARMED | AI OFF
[flight_gate]: TAKEOFF | AI OFF
[flight_gate]: AIRBORNE | AI ON
[vision]: AI gate OPEN: inference on
[vision]: Feed switched to action
[flight_gate]: LANDING | AI ON
[flight_gate]: LANDED | AI OFF
[vision]: AI gate CLOSED: inference off, standby restored
[vision]: Feed switch refused: AI gate is closed; staying on standby
```

The last line is my favourite. I asked for the action feed while the drone was parked, and NOVA said no.

## Measured results

Measured in flight with Gazebo, PX4, ROS 2 and YOLO all running on one laptop (Ryzen 5 3500U, CPU only):

| Metric | Result |
|---|---|
| Inference rate | about 4 FPS |
| Frame age at output | 248 ms |
| Gate decision to vision node | 18 ms |
| Takeoff confirmation | 0.57 s |
| Memory for the full Linux stack | 1.2 GiB |
| Unit tests | 18 passing |

The method is in [docs/testing.md](docs/testing.md).

## Screenshots

| Foxglove dashboard | QGroundControl | Detection |
|---|---|---|
| ![Dashboard](assets/dashboard.png) | ![QGroundControl](assets/qgroundcontrol.jpg) | ![Detection](assets/detection.jpg) |

## Quick start

You need Ubuntu 24.04 (native or WSL2), Gazebo Harmonic and a PX4 SITL build in `~/PX4-Autopilot`.
Full instructions are in [docs/setup.md](docs/setup.md).

```bash
git clone https://github.com/YOUR_USERNAME/NOVA.git ~/NOVA
cd ~/NOVA/scripts

bash 1_install_ros.sh     # ROS 2 Jazzy and Foxglove Bridge
bash 2_build_agent.sh     # Micro XRCE-DDS Agent
bash 3_python.sh          # YOLOv8 on CPU, in its own environment
bash 4_build_ws.sh        # PX4 messages and NOVA
```

Then open four terminals:

```bash
bash ~/NOVA/scripts/run_agent.sh     # 1. PX4 <-> ROS 2 bridge
bash ~/NOVA/scripts/run_nova.sh      # 2. NOVA and Foxglove Bridge
bash ~/NOVA/scripts/run_px4.sh       # 3. PX4 and Gazebo
bash ~/NOVA/scripts/feed.sh 1        # 4. after takeoff: 1 = action, 0 = standby
```

Connect [Foxglove](https://app.foxglove.dev) to `ws://localhost:8765` and take off. The full walkthrough
is in [docs/demo.md](docs/demo.md).

## ROS 2 interface

| Topic | Type | Purpose |
|---|---|---|
| `/drone/flight_state` | `std_msgs/String` | Current flight state |
| `/drone/ai_enable` | `std_msgs/Bool` | The AI gate |
| `/drone/video_feed_select` | `std_msgs/Int32` | Feed request: 0 standby, 1 action |
| `/ai/annotated_image/compressed` | `sensor_msgs/CompressedImage` | Annotated video |
| `/ai/detections` | `vision_msgs/Detection2DArray` | Boxes and confidence |
| `/ai/status` | `std_msgs/String` | Readable status |
| `/ai/inference_fps` | `std_msgs/Float32` | Inference rate |
| `/drone/system_status` | `diagnostic_msgs/DiagnosticArray` | Health and timing |

Every threshold, path and rate is a parameter in
[`nova.yaml`](ros2_ws/src/nova_drone_ai/config/nova.yaml).

## Project structure

```text
NOVA/
├── ros2_ws/src/nova_drone_ai/
│   ├── nova_drone_ai/
│   │   ├── flight_logic.py        state machine, pure Python
│   │   ├── flight_gate_node.py    PX4 telemetry in, AI gate out
│   │   ├── vision_logic.py        feed rules and frame mailbox
│   │   └── vision_node.py         video, YOLOv8 and diagnostics
│   ├── config/  launch/  test/
├── scripts/                       install, build and run
├── docs/                          architecture, decisions, setup, testing, demo
├── foxglove/                      dashboard layout
└── assets/                        images
```

## Design notes

I wanted to understand the reason behind each choice, not only make it work. A few that taught me the most:

- **Why arming is not takeoff**, and why the gate waits half a second before trusting the sensors
- **Why the timeouts depend on simulation speed**, because PX4 publishes in simulated time
- **Why the vision pipeline is one process**, not five

The full reasoning is in [docs/design-decisions.md](docs/design-decisions.md).

## Where it goes next

- Bridge the Gazebo onboard camera into the vision node's ROS image input
- Object tracking with persistent IDs across frames
- Hardware-in-the-loop with a Pixhawk flight controller

## About me

I'm **Rishi**, an Electronics and Communication Engineering student. I like getting to the *why* behind a
system instead of memorising how it behaves. That curiosity has taken me from RTL design and digital
systems to embedded platforms and real-time communication, and NOVA is where many of those threads meet:
telemetry, timing, state machines and AI in one loop.

If you're working on something similar, or see a better way to do any of this, please open an issue.

## Acknowledgements

Built on [PX4](https://px4.io), [ROS 2](https://docs.ros.org/en/jazzy/), [Gazebo](https://gazebosim.org),
[Ultralytics YOLOv8](https://github.com/ultralytics/ultralytics) and [Foxglove](https://foxglove.dev).
The mock-streaming concept, HUD and feed-select topic come from the `drone_ai` package by N Harsha
([notice](THIRD_PARTY.md)). Aerial clips in the screenshots are from [Mixkit](https://mixkit.co).

## License

[MIT](LICENSE). Ultralytics YOLOv8 is installed separately and is licensed under AGPL-3.0.
