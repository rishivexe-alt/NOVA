# Architecture

NOVA is two ROS 2 nodes with one job each.

| Node | Input | Output |
|---|---|---|
| `flight_gate` | PX4 vehicle status and land detection | Flight state and the AI gate |
| `vision` | The gate, feed requests, video | Annotated video, detections, health |

## Flight gate

PX4 telemetry reaches ROS 2 through the Micro XRCE-DDS Agent:

| PX4 topic | Fields used |
|---|---|
| `/fmu/out/vehicle_status_v4` | `arming_state`, `nav_state`, `failsafe` |
| `/fmu/out/vehicle_land_detected` | `landed`, `maybe_landed`, `ground_contact`, `in_descend` |

Both are best-effort, so the subscriptions use the sensor-data QoS profile. The gate is evaluated on
every message and again every 100 ms, which is how it notices when messages stop.

| State | Condition | AI |
|---|---|---|
| `TELEMETRY_LOST` | No data, or data older than its timeout | off |
| `GROUNDED` | Disarmed and landed | off |
| `ARMED` | Armed, ground flags still set | off |
| `TAKEOFF` | Ground flags clear, not yet confirmed | off |
| `AIRBORNE` | Ground flags clear for 0.5 s | **on** |
| `LANDING` | Airborne, in land mode or descending | **on** |
| `LANDED` | `landed` true for 0.5 s after a flight | off |
| `FAILSAFE` | PX4 failsafe, or disarmed in the air | off |

## Vision

```mermaid
flowchart LR
    V[Active feed] --> T[Timer, 5 Hz] --> M[One-slot mailbox] --> Y[YOLOv8n thread] --> O[Boxes, HUD, JPEG]
    G[AI gate] --> T
    S[Feed request] --> R{Gate open?} -->|yes| V
    R -->|no| X[Refused]
```

- The model loads once while the drone is grounded, so takeoff does not wait for it.
- Video plays from two prepared clips. This mock-streaming approach makes every demo repeatable. The same
  node also accepts a ROS image topic with `source: gazebo`.
- A result is discarded if the gate closes or the feed changes while it is being computed.
- If the gate node goes silent for one second, the vision node closes the gate itself.
