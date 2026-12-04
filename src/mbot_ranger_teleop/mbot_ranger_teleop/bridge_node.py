"""ROS 2 node: /cmd_vel (geometry_msgs/Twist) -> mBot Ranger over BLE."""

import time

import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node
from std_msgs.msg import Bool

from .protocol import mix_twist, move_packet, stop_packet

KEEPALIVE_S = 0.25  # re-send the current command this often


class MbotBridge(Node):
    def __init__(self):
        super().__init__("mbot_bridge")
        self.declare_parameter("transport", "rfcomm")  # "rfcomm" (classic, works) or "ble"
        self.declare_parameter("address", "")  # classic address, e.g. 00:1B:10:60:0C:8D
        self.declare_parameter("channel", 1)  # RFCOMM channel
        self.declare_parameter("name_prefix", "Makeblock_LE")  # BLE only
        self.declare_parameter("max_speed", 150)  # motor units, max 255
        self.declare_parameter("max_linear", 0.5)  # m/s that maps to full speed
        self.declare_parameter("max_angular", 2.0)  # rad/s that maps to full speed
        self.declare_parameter("cmd_timeout", 0.5)  # stop if no command for this long
        self.declare_parameter("send_rate", 20.0)
        self.declare_parameter("invert_linear", False)  # flip forward/backward only
        self.declare_parameter("invert_angular", False)  # mirror left/right turning only
        self.declare_parameter("invert_left", False)
        self.declare_parameter("invert_right", False)
        self.declare_parameter("swap_sides", False)
        self.declare_parameter("turn_gain", 1.0)  # scales all turning; 0.5 = half-strength turns

        p = self.get_parameter
        self.max_speed = float(p("max_speed").value)
        self.max_linear = float(p("max_linear").value)
        self.max_angular = float(p("max_angular").value)
        self.cmd_timeout = float(p("cmd_timeout").value)
        self.invert_linear = bool(p("invert_linear").value)
        self.invert_angular = bool(p("invert_angular").value)
        self.invert_left = bool(p("invert_left").value)
        self.invert_right = bool(p("invert_right").value)
        self.swap_sides = bool(p("swap_sides").value)
        self.turn_gain = float(p("turn_gain").value)

        self._linear = 0.0
        self._angular = 0.0
        self._last_cmd = 0.0
        self._last_sent = None
        self._last_sent_time = 0.0

        log = lambda msg: self.get_logger().info(msg)  # noqa: E731
        transport = str(p("transport").value).lower()
        if transport == "rfcomm":
            if not p("address").value:
                raise RuntimeError(
                    "transport 'rfcomm' needs the robot's classic Bluetooth address, "
                    "e.g. --ros-args -p address:=00:1B:10:60:0C:8D"
                )
            from .rfcomm_link import RfcommLink

            self.link = RfcommLink(p("address").value, int(p("channel").value), log=log)
        elif transport == "ble":
            from .ble_link import BleLink

            self.link = BleLink(name_prefix=p("name_prefix").value, address=p("address").value, log=log)
        else:
            raise RuntimeError(f"unknown transport {transport!r}; use 'rfcomm' or 'ble'")
        self.link.start()

        self.create_subscription(Twist, "cmd_vel", self._on_cmd_vel, 10)
        self._connected_pub = self.create_publisher(Bool, "mbot/connected", 10)
        self.create_timer(1.0 / float(p("send_rate").value), self._tick)
        self.create_timer(1.0, self._publish_connected)
        self.get_logger().info(
            "Bridge up. Listening on /cmd_vel; stops after "
            f"{self.cmd_timeout:.1f}s without commands."
        )

    def _on_cmd_vel(self, msg):
        self._linear = msg.linear.x
        self._angular = msg.angular.z
        self._last_cmd = time.monotonic()

    def _motor_values(self):
        now = time.monotonic()
        if now - self._last_cmd > self.cmd_timeout:
            return 0, 0
        linear = -self._linear if self.invert_linear else self._linear
        angular = -self._angular if self.invert_angular else self._angular
        angular *= self.turn_gain
        left, right = mix_twist(linear, angular, self.max_linear, self.max_angular, self.max_speed)
        if self.swap_sides:
            left, right = right, left
        if self.invert_left:
            left = -left
        if self.invert_right:
            right = -right
        return int(round(left)), int(round(right))

    def _tick(self):
        values = self._motor_values()
        now = time.monotonic()
        if values != self._last_sent or now - self._last_sent_time > KEEPALIVE_S:
            self.link.send(move_packet(*values))
            self._last_sent = values
            self._last_sent_time = now

    def _publish_connected(self):
        self._connected_pub.publish(Bool(data=self.link.connected))

    def shutdown(self):
        self.link.send(stop_packet())
        self.link.close()


def main():
    rclpy.init()
    node = MbotBridge()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.shutdown()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
