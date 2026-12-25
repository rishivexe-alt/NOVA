# Video feeds

NOVA plays two clips from this folder:

| File | Scene |
|---|---|
| `standby.mp4` | an empty aerial view |
| `action.mp4` | people in view |

`scripts/3_python.sh` creates a starter pair. To use your own footage:

```bash
~/NOVA/.venv/bin/python ~/NOVA/scripts/use_my_videos.py empty.mp4 people.mp4
```

The script crops and resizes both clips, then checks them with YOLO. Video files are ignored by Git.
