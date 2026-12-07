"""Select one safe source of velocity commands for the Ranger bridge."""

import time

import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node
from std_msgs.msg import String


class ControllerMux(Node):
    def __init__(self):
        super().__init__("controller_mux")
        self.declare_parameter("source_timeout", 0.35)
        self.source = "none"
        self.latest = {"web": (Twist(), 0.0), "physical": (Twist(), 0.0), "auto": (Twist(), 0.0)}
        self.publisher = self.create_publisher(Twist, "/cmd_vel", 10)
        self.create_subscription(Twist, "/cmd_vel/web", self._web, 10)
        self.create_subscription(Twist, "/cmd_vel/physical", self._physical, 10)
        self.create_subscription(Twist, "/cmd_vel/auto", self._auto, 10)
        self.create_subscription(String, "/control/source", self._set_source, 10)
        self.create_timer(0.05, self._tick)

    def _receive(self, name, message):
        self.latest[name] = (message, time.monotonic())

    def _web(self, message):
        self._receive("web", message)

    def _physical(self, message):
        self._receive("physical", message)

    def _auto(self, message):
        self._receive("auto", message)

    def _set_source(self, message):
        requested = message.data.strip().lower()
        if requested not in {"none", "web", "physical", "auto"}:
            self.get_logger().warning(f"Ignoring invalid control source {requested!r}")
            return
        if requested != self.source:
            self.source = requested
            if requested in self.latest:
                self.latest[requested] = (Twist(), 0.0)
            self.publisher.publish(Twist())
            self.get_logger().info(f"Active control source: {self.source}")

    def _tick(self):
        message, received = self.latest[self.source] if self.source != "none" else (None, 0.0)
        if message is None or time.monotonic() - received > float(self.get_parameter("source_timeout").value):
            self.publisher.publish(Twist())
        else:
            self.publisher.publish(message)


def main():
    rclpy.init()
    node = ControllerMux()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.publisher.publish(Twist())
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
