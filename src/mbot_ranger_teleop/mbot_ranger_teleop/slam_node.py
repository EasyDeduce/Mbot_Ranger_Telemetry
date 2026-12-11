"""Track the local MediaMTX camera only while ROS clients read the map."""
import json
import os
import threading
import time
from pathlib import Path

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class Mapper(Node):
    def __init__(self):
        super().__init__("visual_mapper")
        self.maps = self.create_publisher(String, "/vslam/map", 1)
        self.worker = None
        self.stop = threading.Event()
        self.create_timer(0.5, self.check_readers)

    def check_readers(self):
        if not self.maps.get_subscription_count():
            self.stop.set()
        elif self.worker is None or not self.worker.is_alive():
            self.stop.clear()
            self.worker = threading.Thread(target=self.session, daemon=True)
            self.worker.start()

    def publish(self, status, **values):
        self.maps.publish(String(data=json.dumps(dict(status=status, **values), allow_nan=False)))

    def session(self):
        capture = None
        try:
            import cv2
            import numpy as np
            from .visual_map import VisualMap

            cv2.setNumThreads(1)
            # The existing publisher uses interleaved TCP on loopback.
            os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp")
            self.publish("Opening onboard camera")
            capture = cv2.VideoCapture("rtsp://127.0.0.1:8554/cam", cv2.CAP_FFMPEG, [
                cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 12000, cv2.CAP_PROP_READ_TIMEOUT_MSEC, 3000])
            if not capture.isOpened():
                raise ValueError("Camera unavailable · check MediaMTX and the camera journal")
            # All frames are resized to half the configured 1280 x 720 sensor stream.
            K = np.array([[520., 0, 320], [0, 520., 180], [0, 0, 1]])
            distortion = None
            calibrated = False
            config = Path.home() / ".config/mbot-camera-intrinsics.json"
            if config.exists():
                data = json.loads(config.read_text())
                K = np.asarray(data["K"], dtype=float).reshape(3, 3)
                distortion = np.asarray(data["D"], dtype=float).reshape(-1)
                if (not np.isfinite(K).all() or min(K[0, 0], K[1, 1]) <= 0 or
                        not np.allclose(K[2], [0, 0, 1]) or not np.isfinite(distortion).all() or
                        len(distortion) not in (4, 5, 8, 12, 14)):
                    raise ValueError("Invalid camera calibration")
                K[:2] *= 0.5
                calibrated = True
            mapper = VisualMap(K, distortion)
            next_frame = 0
            while not self.stop.is_set():
                if not capture.grab():
                    raise ValueError("Camera disconnected")
                if time.monotonic() < next_frame:
                    continue
                next_frame = time.monotonic() + 0.25
                ok, frame = capture.retrieve()
                if not ok:
                    raise ValueError("Frame decode failed")
                small = cv2.resize(frame, (640, 360), interpolation=cv2.INTER_AREA)
                status, count = mapper.update(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY))
                self.publish(status, inliers=count, calibrated=calibrated, path=mapper.path,
                             landmarks=len(mapper.points),
                             points=mapper.points[::4, [0, 2]].round(3).tolist())
        except Exception as exc:
            self.publish(str(exc))
            self.get_logger().warning(str(exc))
            self.stop.wait(5)
        finally:
            if capture is not None:
                capture.release()


def main():
    rclpy.init()
    node = Mapper()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.stop.set()
        if node.worker:
            node.worker.join()
        node.destroy_node()
        rclpy.try_shutdown()
