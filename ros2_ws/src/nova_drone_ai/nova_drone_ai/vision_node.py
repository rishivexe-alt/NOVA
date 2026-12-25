"""Video source, feed switching, person detection and status in one process.

They share a process so frames are never copied between nodes, and only one
copy of YOLO is loaded. Inference runs in its own thread on the newest frame.
"""
import os
import threading
import time

import cv2
import numpy as np
import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CompressedImage, Image
from std_msgs.msg import Bool, Float32, Int32, String
from vision_msgs.msg import (Detection2D, Detection2DArray,
                             ObjectHypothesisWithPose)

from .vision_logic import ACTION, FEED_NAMES, STANDBY, FeedSelector, LatestFrame

FONT = cv2.FONT_HERSHEY_SIMPLEX
GREEN, AMBER, BLACK = (0, 255, 0), (0, 190, 255), (0, 0, 0)


def label(img, text, org, scale, color, thick=2):
    cv2.putText(img, text, org, FONT, scale, BLACK, thick + 2, cv2.LINE_AA)
    cv2.putText(img, text, org, FONT, scale, color, thick, cv2.LINE_AA)


def centered(img, text, scale, color, thick):
    w, h = cv2.getTextSize(text, FONT, scale, thick)[0]
    label(img, text, ((img.shape[1] - w) // 2, (img.shape[0] + h) // 2),
          scale, color, thick)


class VideoFile:
    """Plays a file in a loop at its own speed, whatever the read rate."""

    def __init__(self, path):
        self.cap = cv2.VideoCapture(path)
        ok, self.frame = self.cap.read()
        if not ok:
            raise RuntimeError(f'cannot read video: {path}')
        self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 30.0
        self.due = time.monotonic()

    def read(self):
        now = time.monotonic()
        steps = int((now - self.due) * self.fps)
        if steps > self.fps:          # the feed was idle: do not catch up
            steps, self.due = 1, now
        else:
            self.due += steps / self.fps
        for _ in range(steps):
            if not self.cap.grab():
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                self.cap.grab()
        if steps:
            ok, frame = self.cap.retrieve()
            if ok:
                self.frame = frame
        return self.frame


class Vision(Node):
    def __init__(self):
        super().__init__('vision')

        def param(name, default):
            return self.declare_parameter(name, default).value

        self.source = param('source', 'mock')
        self.size = (param('width', 640), param('height', 480))
        self.conf = param('confidence', 0.35)
        self.quality = param('jpeg_quality', 70)
        self.gate_timeout = param('gate_timeout_s', 1.0)
        infer_fps = param('inference_fps', 5.0)
        paths = {STANDBY: param('standby_video', '~/NOVA/videos/standby.mp4'),
                 ACTION: param('action_video', '~/NOVA/videos/action.mp4')}
        self.model_path = os.path.expanduser(
            param('model', '~/NOVA/models/yolov8n.pt'))
        camera_topic = param('camera_topic', '/camera/image_raw')
        self.threads = param('torch_threads', 2)
        self.infer_size = param('inference_size', 512)

        if self.source not in ('mock', 'gazebo'):
            raise ValueError("source must be 'mock' or 'gazebo'")
        self.videos = {}
        if self.source == 'mock':
            self.videos = {k: VideoFile(os.path.expanduser(p))
                           for k, p in paths.items()}
        self.camera_frame = None
        self.camera_time = 0.0

        self.lock = threading.Lock()
        self.selector = FeedSelector()
        self.gate_time = 0.0
        self.flight_state = 'UNKNOWN'
        self.box = LatestFrame()
        self.wake = threading.Event()
        self.stop = threading.Event()
        self.model = None
        self.inferences = 0
        self.fps = 0.0
        self.fps_marks = [(time.monotonic(), 0)]   # last 5 s, for a steady rate
        self.frame_age_ms = 0.0
        self.infer_ms = 0.0
        self.count = 0
        self.last_result = 0.0

        self.img_pub = self.create_publisher(
            CompressedImage, '/ai/annotated_image/compressed', 2)
        self.det_pub = self.create_publisher(
            Detection2DArray, '/ai/detections', 5)
        self.status_pub = self.create_publisher(String, '/ai/status', 10)
        self.fps_pub = self.create_publisher(Float32, '/ai/inference_fps', 5)
        self.sys_pub = self.create_publisher(
            DiagnosticArray, '/drone/system_status', 5)

        self.create_subscription(Bool, '/drone/ai_enable', self.on_gate, 10)
        self.create_subscription(String, '/drone/flight_state',
                                 self.on_state, 10)
        self.create_subscription(Int32, '/drone/video_feed_select',
                                 self.on_select, 10)
        if self.source == 'gazebo':
            self.create_subscription(Image, camera_topic, self.on_camera,
                                     qos_profile_sensor_data)

        self.worker = threading.Thread(target=self.detect_loop, daemon=True)
        self.worker.start()
        self.create_timer(1.0 / infer_fps, self.feed_frame)
        self.create_timer(1.0, self.report)
        self.get_logger().info(
            f'Vision ready, source={self.source}. AI is OFF until airborne.')

    # ---- inputs -----------------------------------------------------------
    def on_state(self, msg):
        self.flight_state = msg.data

    def on_gate(self, msg):
        self.gate_time = time.monotonic()
        self.set_gate(msg.data)

    def set_gate(self, is_open):
        with self.lock:
            changed = is_open != self.selector.gate_open
            self.selector.set_gate(is_open)
            if not is_open:
                self.count = 0
            if changed:
                self.fps_marks = [(time.monotonic(), self.inferences)]
        if changed:
            self.box.take()
            self.get_logger().info(
                'AI gate OPEN: inference on' if is_open else
                'AI gate CLOSED: inference off, standby restored')

    def on_select(self, msg):
        with self.lock:
            ok, info = self.selector.request(msg.data)
        if ok:
            self.get_logger().info(f'Feed switched to {info}')
        else:
            self.get_logger().warning(f'Feed switch refused: {info}')

    def on_camera(self, msg):
        if msg.encoding not in ('rgb8', 'bgr8'):
            self.get_logger().error(f'Unsupported encoding {msg.encoding}',
                                    throttle_duration_sec=5.0)
            return
        rows = np.frombuffer(msg.data, np.uint8).reshape(msg.height, msg.step)
        img = rows[:, :msg.width * 3].reshape(msg.height, msg.width, 3)
        if msg.encoding == 'rgb8':
            img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
        self.camera_frame, self.camera_time = img, time.monotonic()

    # ---- pipeline ---------------------------------------------------------
    def current_frame(self, feed):
        if self.source == 'mock':
            return self.videos[feed].read()
        if time.monotonic() - self.camera_time > 2.0:
            return None
        return self.camera_frame

    def feed_frame(self):
        if (self.selector.gate_open
                and time.monotonic() - self.gate_time > self.gate_timeout):
            self.get_logger().error('Flight gate went silent: disabling AI')
            self.set_gate(False)
        with self.lock:
            is_open, feed = self.selector.gate_open, self.selector.feed
        frame = self.current_frame(feed)
        if frame is None:
            frame = np.zeros((self.size[1], self.size[0], 3), np.uint8)
            label(frame, 'NO CAMERA IMAGE', (150, 60), 1.0, AMBER)
            is_open = False
        frame = cv2.resize(frame, self.size)
        if is_open:
            self.box.put((frame, feed, time.monotonic(),
                          self.get_clock().now().to_msg()))
            self.wake.set()
        else:
            # Grounded: show standby, run no inference.
            centered(frame, 'STANDBY - AI OFF', 1.2, AMBER, 3)
            self.publish_image(frame, self.get_clock().now().to_msg())

    def load_model(self):
        import torch
        from ultralytics import YOLO
        torch.set_num_threads(self.threads)
        model = YOLO(self.model_path)
        blank = np.zeros((self.size[1], self.size[0], 3), np.uint8)
        model.predict(blank, imgsz=self.infer_size, classes=[0], device='cpu',
                      verbose=False)
        return model

    def detect_loop(self):
        try:
            started = time.monotonic()
            # Loaded once while grounded, so takeoff does not wait for it.
            self.model = self.load_model()
            self.get_logger().info(
                f'YOLO loaded in {time.monotonic() - started:.1f} s (idle)')
        except Exception as exc:  # report it; the video still works
            self.get_logger().fatal(f'YOLO failed to load: {exc}')
            return
        while not self.stop.is_set():
            self.wake.wait(0.5)
            self.wake.clear()
            item = self.box.take()
            if item is None:
                continue
            try:
                self.detect(*item)
            except Exception as exc:
                if not self.stop.is_set():
                    self.get_logger().error(f'Inference failed: {exc}',
                                            throttle_duration_sec=2.0)

    def detect(self, frame, feed, captured, stamp):
        t0 = time.monotonic()
        result = self.model.predict(frame, imgsz=self.infer_size, classes=[0],
                                    conf=self.conf, device='cpu',
                                    verbose=False)[0]
        self.infer_ms = (time.monotonic() - t0) * 1000
        self.inferences += 1
        boxes = result.boxes.xyxy.cpu().numpy()
        scores = result.boxes.conf.cpu().numpy()
        with self.lock:
            # The gate may have closed, or the feed changed, meanwhile.
            if not self.selector.gate_open or self.selector.feed != feed:
                return
            self.count = len(boxes)

        out = Detection2DArray()
        out.header.stamp = stamp
        out.header.frame_id = 'camera'
        for (x1, y1, x2, y2), score in zip(boxes, scores):
            det = Detection2D(header=out.header)
            det.bbox.center.position.x = float(x1 + x2) / 2
            det.bbox.center.position.y = float(y1 + y2) / 2
            det.bbox.size_x, det.bbox.size_y = float(x2 - x1), float(y2 - y1)
            hyp = ObjectHypothesisWithPose()
            hyp.hypothesis.class_id = 'person'
            hyp.hypothesis.score = float(score)
            det.results.append(hyp)
            out.detections.append(det)
            p = (int(x1), int(y1))
            cv2.rectangle(frame, p, (int(x2), int(y2)), GREEN, 2)
            label(frame, f'person {score:.2f}', (p[0], max(p[1] - 6, 14)),
                  0.5, GREEN, 1)
        if len(boxes) == 0:
            centered(frame, 'TRACKING...', 1.3, GREEN, 3)
        label(frame, f'{self.flight_state} | {self.feed_name(feed)} | '
              f'{self.fps:.1f} FPS', (10, 24), 0.6, GREEN, 1)
        self.det_pub.publish(out)
        self.publish_image(frame, stamp)
        self.last_result = time.monotonic()
        self.frame_age_ms = (self.last_result - captured) * 1000

    def feed_name(self, feed):
        return 'gazebo' if self.source == 'gazebo' else FEED_NAMES[feed]

    def publish_image(self, frame, stamp):
        ok, jpg = cv2.imencode('.jpg', frame,
                               [cv2.IMWRITE_JPEG_QUALITY, self.quality])
        if ok:
            msg = CompressedImage(format='jpeg', data=jpg.tobytes())
            msg.header.stamp = stamp
            msg.header.frame_id = 'camera'
            self.img_pub.publish(msg)

    # ---- status -----------------------------------------------------------
    def report(self):
        now = time.monotonic()
        t, n = self.fps_marks[0]
        self.fps = (self.inferences - n) / (now - t)
        self.fps_marks = (self.fps_marks + [(now, self.inferences)])[-5:]
        with self.lock:
            is_open, feed, count = (self.selector.gate_open,
                                    self.selector.feed, self.count)
        faults = []
        if self.flight_state in ('TELEMETRY_LOST', 'FAILSAFE', 'UNKNOWN'):
            faults.append(self.flight_state)
        if self.model is None:
            faults.append('YOLO not loaded')
        if self.source == 'gazebo' and now - self.camera_time > 2.0:
            faults.append('no camera image')

        if not is_open:
            text = f'[AI OFF] {self.flight_state}: standby feed, no inference.'
        elif count:
            text = f'[ALERT] ACTION CAM ACTIVE: Tracking {count} person(s).'
        else:
            text = ('[STANDBY] CINEMATIC CAM ACTIVE: Scanning area. '
                    'Zero targets detected.')
        self.status_pub.publish(String(data=text))
        self.fps_pub.publish(Float32(data=float(self.fps)))

        values = {
            'flight_state': self.flight_state,
            'ai_gate': 'ON' if is_open else 'OFF',
            'feed': self.feed_name(feed),
            'detections': count,
            'inference_fps': f'{self.fps:.1f}',
            'inference_ms': f'{self.infer_ms:.0f}',
            'frame_age_ms': f'{self.frame_age_ms:.0f}',
            'frames_dropped': self.box.dropped,
            'inferences_total': self.inferences,
            'gate_message_age_s': f'{now - self.gate_time:.2f}'
            if self.gate_time else 'never',
        }
        status = DiagnosticStatus(
            name='NOVA', hardware_id='sitl',
            level=DiagnosticStatus.WARN if faults else DiagnosticStatus.OK,
            message='; '.join(faults) or 'OK',
            values=[KeyValue(key=k, value=str(v)) for k, v in values.items()])
        msg = DiagnosticArray(status=[status])
        msg.header.stamp = self.get_clock().now().to_msg()
        self.sys_pub.publish(msg)

    def destroy_node(self):
        self.stop.set()
        self.wake.set()
        self.worker.join(timeout=3.0)
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = Vision()
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.try_shutdown()
