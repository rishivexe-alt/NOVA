# Running the demo

## 1. Start the system

Use one terminal for each command, in this order.

| Terminal | Command | Wait for |
|---|---|---|
| 1 | `bash ~/NOVA/scripts/run_agent.sh` | `running...` |
| 2 | `bash ~/NOVA/scripts/run_nova.sh` | `YOLO loaded` |
| 3 | `bash ~/NOVA/scripts/run_px4.sh` | `pxh>` |

## 2. Open the dashboard

In [Foxglove](https://app.foxglove.dev), open a WebSocket connection to `ws://localhost:8765` and add an
Image panel for `/ai/annotated_image/compressed`. A ready-made layout is in `foxglove/nova_dashboard.json`.

## 3. Connect QGroundControl (optional)

On Windows, add a UDP link in **Application Settings > Comm Links** with port `18570` and the first address
printed by `hostname -I` in WSL.

To fly without a ground station, type this at `pxh>`. It is for simulation only:

```text
param set NAV_DLL_ACT 0
```

## 4. Fly

| Step | Action | NOVA |
|---|---|---|
| 1 | Nothing yet | `GROUNDED`, standby feed, AI off |
| 2 | Take off in QGroundControl, or `commander takeoff` | `AIRBORNE`, AI on |
| 3 | `bash ~/NOVA/scripts/feed.sh 1` | Action feed, people detected |
| 4 | Land in QGroundControl, or `commander land` | `LANDED`, AI off, standby restored |
| 5 | `bash ~/NOVA/scripts/feed.sh 1` | Refused, because the drone is parked |

## 5. Stop

Type `shutdown` at `pxh>`, then press Ctrl+C in terminals 2 and 1.
