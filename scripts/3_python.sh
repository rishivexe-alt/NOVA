#!/usr/bin/env bash
# CPU-only PyTorch, OpenCV and YOLO in ~/NOVA/.venv. System Python is untouched.
set -eo pipefail
NOVA="$(cd "$(dirname "$0")/.." && pwd)"
[ -d "$NOVA/.venv" ] || /usr/bin/python3 -m venv "$NOVA/.venv"
PIP="$NOVA/.venv/bin/pip"
$PIP install --no-cache-dir torch==2.16.0 torchvision==0.29.2 --index-url https://download.pytorch.org/whl/cpu
$PIP install --no-cache-dir -r "$NOVA/requirements.txt"
# --no-deps: otherwise it pulls an OpenCV that needs a NumPy ROS cannot use.
$PIP install --no-cache-dir --no-deps ultralytics==8.4.255
mkdir -p "$NOVA/models"
MODEL="$NOVA/models/yolov8n.pt"
[ -s "$MODEL" ] || curl -fL --connect-timeout 20 --max-time 300 -o "$MODEL" https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt
echo "f59b3d833e2ff32e194b5bb8e08d211dc7c5bdf144b90d2c8412c47ccfc83b36  $MODEL" | sha256sum -c
if [ ! -s "$NOVA/videos/standby.mp4" ] || [ ! -s "$NOVA/videos/action.mp4" ]; then
  "$NOVA/.venv/bin/python" "$NOVA/scripts/make_demo_videos.py"
fi
"$NOVA/.venv/bin/python" - "$MODEL" <<'P'
import sys, time
import cv2, numpy, torch, ultralytics
from ultralytics import YOLO
from ultralytics.utils import ASSETS
print('torch', torch.__version__, '| cv2', cv2.__version__, '| numpy',
      numpy.__version__, '| ultralytics', ultralytics.__version__)
torch.set_num_threads(2)
m = YOLO(sys.argv[1]); img = cv2.resize(cv2.imread(str(ASSETS / 'bus.jpg')), (640, 480))
m.predict(img, verbose=False)
t = time.time()
for _ in range(10):
    r = m.predict(img, classes=[0], conf=0.35, verbose=False)
print(f'people found: {len(r[0].boxes)} | {(time.time() - t) * 100:.0f} ms per frame')
P
echo "STEP 3 OK"
