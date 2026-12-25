# Testing

## Unit tests

```bash
cd ros2_ws/src/nova_drone_ai && python3 -m pytest -q test
```

18 tests cover the state machine and feed rules, including armed-only, takeoff debounce, ground-contact
flicker, landing, stale telemetry, failsafe, telemetry returning on the ground, half-speed simulation, feed
refusal and newest-frame behaviour. They need no ROS installation and run in CI on every push.

## Flight tests

Flown on 25 December 2026 with PX4 `v1.18.0-beta1-302-g6f41d858b9`.

| Check | Setup | Result |
|---|---|---|
| Armed on the ground | Laptop, Gazebo | AI stays off |
| Takeoff | Laptop, Gazebo | AI on after a 0.57 s confirmation |
| Feed switch in flight | Laptop, Gazebo | People detected on the action feed |
| Landing | Laptop, Gazebo | AI off, standby restored |
| Feed switch while parked | Laptop, Gazebo | Refused |
| Takeoff and landing from QGroundControl | Laptop, Gazebo | Same behaviour |
| Telemetry cut in flight | Linux test bench, PX4 SIH simulator | AI off, `TELEMETRY_LOST` reported |

## Performance

Laptop: Ryzen 5 3500U, 6 GB RAM, CPU inference, WSL2, Gazebo headless at 0.5x speed. Values come from
`/drone/system_status` and the node logs of one flight, with 640-pixel inference.

| Metric | Value |
|---|---|
| Average inference rate | 4.1 FPS over 107 s (437 inferences) |
| Inference time | 169 ms |
| Frame age at output | 248 ms |
| Gate decision to vision node | 18 ms opening, 8 ms closing |
| Memory used in WSL | 1.2 GiB |

Take your own reading at any time:

```bash
source ~/NOVA/scripts/env.sh
ros2 topic echo --once /drone/system_status
```
