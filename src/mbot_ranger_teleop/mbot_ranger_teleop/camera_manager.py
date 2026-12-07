"""Control rpicam-vid and the local MJPEG relay through a ROS SetBool service."""

import os
import subprocess
import time

import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool
from std_srvs.srv import SetBool


class CameraManager(Node):
    def __init__(self):
        super().__init__("camera_manager")
        self.declare_parameter("enabled", True)
        self.declare_parameter("tcp_port", 8888)
        self.declare_parameter("http_port", 8081)
        self.declare_parameter("width", 1280)
        self.declare_parameter("height", 720)
        self.declare_parameter("framerate", 24)
        self._camera = None
        self._relay = None
        self._enabled_pub = self.create_publisher(Bool, "/camera/enabled", 1)
        self._service = self.create_service(SetBool, "/camera/set_enabled", self._set_enabled)
        self.create_timer(1.0, self._monitor)
        if bool(self.get_parameter("enabled").value):
            try:
                self._start()
            except (OSError, RuntimeError) as exc:
                self.get_logger().error(f"Could not start camera: {exc}")
                self._stop()
        self._publish_enabled()

    def _monitor(self):
        if self._camera is not None and self._camera.poll() is not None:
            self.get_logger().error("rpicam-vid exited; stopping the camera relay")
            self._stop()
        elif self._camera is not None and (self._relay is None or self._relay.poll() is not None):
            self.get_logger().warning("MJPEG relay exited; restarting it")
            try:
                self._start_relay()
            except OSError as exc:
                self.get_logger().error(f"Could not restart MJPEG relay: {exc}")
            self._publish_enabled()
        else:
            self._publish_enabled()

    def _publish_enabled(self):
        enabled = (
            self._camera is not None and self._camera.poll() is None
            and self._relay is not None and self._relay.poll() is None
        )
        self._enabled_pub.publish(Bool(data=enabled))

    def _start(self):
        p = self.get_parameter
        self.get_logger().info("Starting rpicam-vid and MJPEG HTTP relay")
        if self._camera is None or self._camera.poll() is not None:
            camera_env = os.environ.copy()
            ppa_lib = "/usr/lib/aarch64-linux-gnu"
            inherited_lib = camera_env.get("LD_LIBRARY_PATH", "")
            camera_env["LD_LIBRARY_PATH"] = ppa_lib + (f":{inherited_lib}" if inherited_lib else "")
            self._camera = subprocess.Popen(
                [
                    "rpicam-vid", "-t", "0", "--codec", "mjpeg",
                    "--width", str(p("width").value),
                    "--height", str(p("height").value),
                    "--framerate", str(p("framerate").value),
                    "--listen", "-o", f"tcp://127.0.0.1:{int(p('tcp_port').value)}",
                ],
                env=camera_env,
            )
            time.sleep(0.25)
            if self._camera.poll() is not None:
                raise RuntimeError("rpicam-vid exited during startup; inspect its output above")
        self._start_relay()
        self._publish_enabled()

    def _start_relay(self):
        if self._relay is not None and self._relay.poll() is None:
            return
        p = self.get_parameter
        self._relay = subprocess.Popen(
            [
                "mjpeg_server", "--source-host", "127.0.0.1",
                "--source-port", str(p("tcp_port").value),
                "--http-port", str(p("http_port").value),
            ]
        )
        self._publish_enabled()

    @staticmethod
    def _stop_process(process):
        if process is None or process.poll() is not None:
            return
        process.terminate()
        try:
            process.wait(timeout=3.0)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=2.0)

    def _stop(self):
        self._stop_process(self._relay)
        self._stop_process(self._camera)
        self._relay = None
        self._camera = None
        self._publish_enabled()

    def _set_enabled(self, request, response):
        try:
            if request.data:
                self._start()
                response.success = True
                response.message = "Camera stream started"
            else:
                self._stop()
                response.success = True
                response.message = "Camera stream stopped"
        except (OSError, RuntimeError) as exc:
            self._stop()
            response.success = False
            response.message = str(exc)
        return response

    def destroy_node(self):
        self._stop()
        super().destroy_node()


def main():
    rclpy.init()
    node = CameraManager()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
