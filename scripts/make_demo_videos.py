"""Stand-in videos, used until you copy your own into ~/NOVA/videos.

standby.mp4: drawn landscape with no people.
action.mp4:  slow pan over the street photo that ships with Ultralytics.
"""
from pathlib import Path

import cv2
import numpy as np
from ultralytics.utils import ASSETS

OUT = Path(__file__).resolve().parent.parent / 'videos'
W, H, FPS, N = 640, 480, 15, 150


def write(name, frames):
    path = OUT / name
    if path.exists():
        print('kept your', path)
        return
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*'mp4v'), FPS, (W, H))
    for frame in frames:
        out.write(frame)
    out.release()
    print('wrote', path)


def standby():
    rng = np.random.default_rng(1)
    land = np.full((H + N * 2, W, 3), (45, 95, 50), np.uint8)
    for x, y, r, g in zip(rng.integers(0, W, 900), rng.integers(0, len(land), 900),
                          rng.integers(6, 20, 900), rng.integers(60, 130, 900)):
        cv2.circle(land, (int(x), int(y)), int(r), (30, int(g), 35), -1, cv2.LINE_AA)
    cv2.rectangle(land, (380, 0), (450, len(land)), (95, 95, 95), -1)
    for y in range(0, len(land), 60):
        cv2.line(land, (415, y), (415, y + 30), (230, 230, 230), 3)
    for i in range(N):
        y = N * 2 - i * 2
        yield land[y:y + H]


def action():
    photo = cv2.imread(str(ASSETS / 'bus.jpg'))
    photo = cv2.resize(photo, (720, int(photo.shape[0] * 720 / photo.shape[1])))
    low = min(300, photo.shape[0] - H)
    for i in range(N):
        s = (1 - np.cos(2 * np.pi * i / N)) / 2
        x, y = int(80 * s), int(low + (photo.shape[0] - H - low) * s)
        yield photo[y:y + H, x:x + W]


OUT.mkdir(exist_ok=True)
write('standby.mp4', standby())
write('action.mp4', action())
