"""ROS 2 node: /cmd_vel (geometry_msgs/Twist) -> mBot Ranger over BLE."""

import json
import queue
import time

import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node
from std_msgs.msg import Bool, Float32, String, UInt8

from .protocol import (
    SensorResponseParser,
    mix_twist,
    move_packet,
    onboard_rgb_led_packet,
    request_line_follower_packet,
    request_ultrasonic_packet,
    stop_packet,
)

KEEPALIVE_S = 0.25  # re-send the current command this often


class MbotBridge(Node):
    def __init__(self):
        super().__init__("mbot_bridge")
        self.declare_parameter("transport", "rfcomm")
        self.declare_parameter("serial_device", "/dev/serial/by-id/usb-1a86_USB2.0-Serial-if00-port0")
        self.declare_parameter("address", "")  # classic address, e.g. 00:1B:10:60:0C:8D
        self.declare_parameter("channel", 1)  # RFCOMM channel
        self.declare_parameter("name_prefix", "Makeblock_LE")  # BLE only
        self.declare_parameter("max_speed", 150)  # motor units, max 255
        self.declare_parameter("max_linear", 0.5)  # m/s that maps to full speed
        self.declare_parameter("max_angular", 2.0)  # rad/s that maps to full speed
        self.declare_parameter("cmd_timeout", 0.5)  # stop if no command for this long
        self.declare_parameter("send_rate", 20.0)
        self.declare_parameter("line_port", 9)
        self.declare_parameter("ultrasonic_port", 10)
        self.declare_parameter("sensor_poll_rate", 10.0)
        self.declare_parameter("led_offset", 0)
        self.declare_parameter("invert_linear", False)  # flip forward/backward only
        self.declare_parameter("invert_angular", False)  # motor wiring correction; UI axes map left/right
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
        self._sensor_parser = SensorResponseParser()
        self._raw_responses = queue.Queue()
        self._pending_sensors = {}
        self._next_ext_id = 1
        self._sensor_request_turn = 0
        self._line_pub = self.create_publisher(UInt8, "/mbot/line_follower/state", 10)
        self._ultrasonic_pub = self.create_publisher(Float32, "/mbot/ultrasonic/distance_cm", 10)
        self._telemetry_pub = self.create_publisher(String, "/mbot/telemetry", 50)
        self._led_progress = 0
        self._led_colors = [None] * 12
        self._led_blink_until = 0.0
        self._led_link_seen = False
        self._led_offset = int(p("led_offset").value) % 12

        log = lambda msg: self.get_logger().info(msg)  # noqa: E731
        transport = str(p("transport").value).lower()
        if transport == "rfcomm":
            if not p("address").value:
                raise RuntimeError(
                    "transport 'rfcomm' needs the robot's classic Bluetooth address, "
                    "e.g. --ros-args -p address:=00:1B:10:60:0C:8D"
                )
            from .rfcomm_link import RfcommLink

            self.link = RfcommLink(
                p("address").value,
                int(p("channel").value),
                log=log,
                on_data=self._raw_responses.put,
            )
        elif transport == "serial":
            from .serial_link import SerialLink

            self.link = SerialLink(p("serial_device").value, int(p("ultrasonic_port").value),
                                   log, self._raw_responses.put)
        elif transport == "ble":
            from .ble_link import BleLink

            self.link = BleLink(name_prefix=p("name_prefix").value, address=p("address").value, log=log)
        else:
            raise RuntimeError(f"unknown transport {transport!r}; use 'serial', 'rfcomm' or 'ble'")
        self.link.start()

        self.create_subscription(Twist, "cmd_vel", self._on_cmd_vel, 10)
        self.create_subscription(UInt8, "/mbot/led/progress", self._on_led_progress, 10)
        self.create_subscription(Bool, "/mbot/led/blink", self._on_led_blink, 10)
        self.create_subscription(UInt8, "/mbot/led/set_index", self._on_led_set_index, 10)
        self._connected_pub = self.create_publisher(Bool, "mbot/connected", 10)
        self.create_timer(1.0 / float(p("send_rate").value), self._tick)
        self.create_timer(1.0 / max(1.0, float(p("sensor_poll_rate").value)), self._poll_sensor)
        self.create_timer(0.05, self._tick_leds)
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
        if self.link.connected and not self._led_link_seen:
            self._led_colors = [None] * 12
            self._render_led_ring()
            self._led_link_seen = True
        elif not self.link.connected:
            self._led_link_seen = False

    def _poll_sensor(self):
        while True:
            try:
                raw = self._raw_responses.get_nowait()
            except queue.Empty:
                break
            for ext_id, response_type, value in self._sensor_parser.feed(raw):
                pending = self._pending_sensors.pop(ext_id, None)
                if pending is None:
                    continue
                name, unit, sent_at = pending
                if time.monotonic() - sent_at >= 0.6:
                    continue
                self._publish_sensor(name, unit, response_type, value)

        if not self.link.connected:
            return
        now = time.monotonic()
        self._pending_sensors = {
            ext: item for ext, item in self._pending_sensors.items() if now - item[2] < 2.0
        }
        ext_id = self._next_ext_id
        self._next_ext_id = 1 if ext_id >= 255 else ext_id + 1
        if self._sensor_request_turn == 0:
            name, unit = "line_follower", "state"
            packet = request_line_follower_packet(ext_id, int(self.get_parameter("line_port").value))
        else:
            name, unit = "ultrasonic_front", "cm"
            packet = request_ultrasonic_packet(ext_id, int(self.get_parameter("ultrasonic_port").value))
        self._sensor_request_turn ^= 1
        if self.link.send_aux(packet):
            self._pending_sensors[ext_id] = (name, unit, now)

    def _publish_sensor(self, name, unit, response_type, value):
        if name == "line_follower":
            try:
                value = int(value)
            except (TypeError, ValueError):
                return
            if not 0 <= value <= 3:
                return
            self._line_pub.publish(UInt8(data=value))
        else:
            try:
                value = float(value)
            except (TypeError, ValueError):
                return
            if value != value or value < 0 or value > 1000:
                return
            self._ultrasonic_pub.publish(Float32(data=value))
        record = {
            "name": name,
            "value": value,
            "unit": unit,
            "timestamp": int(time.time() * 1000),
            "response_type": response_type,
        }
        self._telemetry_pub.publish(String(data=json.dumps(record, separators=(",", ":"))))

    def _on_led_progress(self, message):
        self._led_progress = max(0, min(12, int(message.data)))
        if time.monotonic() >= self._led_blink_until:
            self._render_led_ring()

    def _on_led_set_index(self, message):
        # Values 0..11 select a pixel; 255 is reserved as an all-off command.
        index = int(message.data)
        if index == 255:
            self._led_progress = 0
            self._render_led_ring()
        elif 0 <= index < 12:
            self._send_led((index + self._led_offset) % 12, (40, 145, 255))

    def _on_led_blink(self, message):
        if not message.data:
            return
        self._led_blink_until = time.monotonic() + 0.22
        self._set_all_leds((255, 55, 20))

    def _tick_leds(self):
        if self._led_blink_until and time.monotonic() >= self._led_blink_until:
            self._led_blink_until = 0.0
            self._render_led_ring()

    def _set_all_leds(self, color):
        for index in range(12):
            self._send_led(index, color)

    def _render_led_ring(self):
        for index in range(12):
            color = (40, 145, 255) if index < self._led_progress else (0, 0, 0)
            self._send_led((index + self._led_offset) % 12, color)

    def _send_led(self, index, color):
        if self._led_colors[index] == color:
            return
        if self.link.send_aux(onboard_rgb_led_packet(index, *color)):
            self._led_colors[index] = color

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
