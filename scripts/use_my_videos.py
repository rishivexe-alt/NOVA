"""Turn your own clips into NOVA's two feeds and check them with YOLO.

Usage: ~/NOVA/.venv/bin/python use_my_videos.py STANDBY_CLIP ACTION_CLIP

Each clip is cropped to 4:3, resized to 640x480 at 15 FPS (so playback costs
little CPU) and cut to 60 s. Your originals are not changed. The feeds they
replace are kept as standby.old.mp4 and action.old.mp4.
"""
import os
import sys
from pathlib import Path

import cv2

NOVA = Path(__file__).resolve().parent.parent
W, H, FPS, SECONDS = 640, 480, 15, 60


def convert(src, dst):
    cap = cv2.VideoCapture(str(src))
    rate = cap.get(cv2.CAP_PROP_FPS) or 30.0
    out = cv2.VideoWriter(str(dst), cv2.VideoWriter_fourcc(*'mp4v'), FPS, (W, H))
    read = written = 0
    while written < FPS * SECONDS:
        if not cap.grab():
            break
        if read >= written * rate / FPS:
            ok, img = cap.retrieve()
            if not ok:
                break
            h, w = img.shape[:2]
            cw, ch = min(w, h * 4 // 3), min(h, w * 3 // 4)
            x, y = (w - cw) // 2, (h - ch) // 2
            img = cv2.resize(img[y:y + ch, x:x + cw], (W, H),
                             interpolation=cv2.INTER_AREA)
            out.write(img)
            written += 1
        read += 1
    out.release()
    if not written:
        sys.exit(f'STOP: cannot read {src}. Your current feeds are unchanged.')
    return written / FPS


def people(path, model):
    cap = cv2.VideoCapture(str(path))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    counts = []
    for i in range(total):
        if not cap.grab():
            break
        if i % max(1, total // 20) == 0:
            _, img = cap.retrieve()
            found = model.predict(img, classes=[0], conf=0.35, device='cpu',
                                  verbose=False)[0]
            counts.append(len(found.boxes))
    return counts


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    clips = dict(zip(('standby', 'action'), map(Path, sys.argv[1:])))
    for clip in clips.values():
        if not clip.is_file():
            sys.exit(f'STOP: no such file: {clip}')
    from ultralytics import YOLO
    model = YOLO(str(NOVA / 'models' / 'yolov8n.pt'))
    videos = NOVA / 'videos'
    share = {}
    for name, clip in clips.items():
        new = videos / f'{name}.new.mp4'
        length = convert(clip, new)
        counts = people(new, model)
        share[name] = sum(c > 0 for c in counts) / len(counts)
        print(f'{name}: {length:.0f} s, people in {share[name]:.0%} of '
              f'{len(counts)} sampled frames (most at once: {max(counts)})')
    for name in clips:
        feed = videos / f'{name}.mp4'
        if feed.exists():
            os.replace(feed, videos / f'{name}.old.mp4')
        os.replace(videos / f'{name}.new.mp4', feed)
    good = True
    if share['standby'] > 0.1:
        good = False
        print('WARNING: the standby clip shows people; pick one without any.')
    if share['action'] < 0.7:
        good = False
        print('WARNING: people are often missed in the action clip; pick one '
              'where they look larger.')
    print('VIDEOS OK' if good else 'VIDEOS SAVED, but see the warnings')


main()
