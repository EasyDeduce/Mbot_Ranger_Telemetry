"""Small sensor-driven line and always-right avoidance controllers."""

import time

import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node
from std_msgs.msg import Bool, Float32, String, UInt8


class AutonomyManager(Node):
    def __init__(self):
        super().__init__("autonomy_manager")
        self.declare_parameter("sensor_timeout", 0.6)
        self.declare_parameter("operator_heartbeat_timeout", 0.8)
        self.declare_parameter("line_speed", 0.16)
        self.declare_parameter("line_turn", 0.65)
        self.declare_parameter("avoid_speed", 0.16)
        self.declare_parameter("avoid_turn", 0.9)
        self.declare_parameter("obstacle_distance_cm", 25.0)
        self.mode = "none"
        self.line_state = None
        self.line_at = 0.0
        self.distance_cm = None
        self.distance_at = 0.0
        self.obstacle_detected = False
        self.last_heartbeat = 0.0

        self.command = self.create_publisher(Twist, "/cmd_vel/auto", 10)
        self.status = self.create_publisher(String, "/autonomy/status", 10)
        self.led_blink = self.create_publisher(Bool, "/mbot/led/blink", 10)
        self.create_subscription(String, "/autonomy/mode", self._set_mode, 10)
        self.create_subscription(Bool, "/autonomy/heartbeat", self._heartbeat, 10)
        self.create_subscription(UInt8, "/mbot/line_follower/state", self._line, 10)
        self.create_subscription(Float32, "/mbot/ultrasonic/distance_cm", self._distance, 10)
        self.create_subscription(Float32, "/autonomy/obstacle_threshold_cm", self._set_obstacle_threshold, 10)
        self.create_timer(0.05, self._tick)

    def _set_mode(self, message):
        requested = message.data.strip().lower()
        if requested not in {"none", "line", "avoid"}:
            self.get_logger().warning(f"Ignoring unknown autonomy mode {requested!r}")
            return
        self.mode = requested
        if requested != "none":
            self.last_heartbeat = time.monotonic()
        self.obstacle_detected = False
        self.command.publish(Twist())
        self.status.publish(String(data=f"{requested}: armed" if requested != "none" else "stopped"))
        self.get_logger().info(f"Autonomy mode set to {requested}")

    def _heartbeat(self, message):
        if message.data:
            self.last_heartbeat = time.monotonic()

    def _line(self, message):
        if message.data <= 3:
            self.line_state = int(message.data)
            self.line_at = time.monotonic()

    def _distance(self, message):
        value = float(message.data)
        if 3.0 <= value <= 400.0:
            self.distance_cm = value
            self.distance_at = time.monotonic()

    def _set_obstacle_threshold(self, message):
        value = max(5.0, min(100.0, float(message.data)))
        self.set_parameters([rclpy.parameter.Parameter("obstacle_distance_cm", value=value)])

    def _tick(self):
        if self.mode == "none":
            # Mode changes and disarms already publish a stop. Stay quiet while idle.
            return
        now = time.monotonic()
        timeout = float(self.get_parameter("sensor_timeout").value)
        command = Twist()
        status = "stopped"

        if self.mode != "none" and now - self.last_heartbeat > float(self.get_parameter("operator_heartbeat_timeout").value):
            self.mode = "none"
            self.obstacle_detected = False
            self.command.publish(command)
            self.status.publish(String(data="operator link lost; stopped"))
            return

        if self.mode == "line":
            if self.line_state is None or now - self.line_at > timeout:
                self.mode = "none"
                status = "line sensor stale; disarmed"
            elif self.line_state == 0:  # both probes see the black line
                command.linear.x = float(self.get_parameter("line_speed").value)
                status = "line centered"
            elif self.line_state == 1:  # left probe sees black; steer left
                command.linear.x = float(self.get_parameter("line_speed").value) * 0.5
                command.angular.z = float(self.get_parameter("line_turn").value)
                status = "correcting left"
            elif self.line_state == 2:  # right probe sees black; steer right
                command.linear.x = float(self.get_parameter("line_speed").value) * 0.5
                command.angular.z = -float(self.get_parameter("line_turn").value)
                status = "correcting right"
            else:  # 3: both probes see white; lost the black line
                self.mode = "none"
                status = "line lost; disarmed"

        elif self.mode == "avoid":
            if self.distance_cm is None or now - self.distance_at > timeout:
                self.mode = "none"
                status = "range sensor stale; disarmed"
                self.obstacle_detected = False
            elif self.distance_cm <= float(self.get_parameter("obstacle_distance_cm").value):
                command.angular.z = -float(self.get_parameter("avoid_turn").value)
                status = f"obstacle at {self.distance_cm:.1f} cm; turning right"
                if not self.obstacle_detected:
                    self.led_blink.publish(Bool(data=True))
                self.obstacle_detected = True
            else:
                command.linear.x = float(self.get_parameter("avoid_speed").value)
                status = f"clear: {self.distance_cm:.1f} cm"
                self.obstacle_detected = False

        self.command.publish(command)
        self.status.publish(String(data=status))


def main():
    rclpy.init()
    node = AutonomyManager()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.command.publish(Twist())
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
