"""Optional MCP3008-backed 5-wire joystick input with a press-to-drive deadman."""

import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node
from std_msgs.msg import Bool


def normalize(value, center, deadzone):
    delta = (value - center) / 512.0
    magnitude = abs(delta)
    if magnitude <= deadzone:
        return 0.0
    scaled = (magnitude - deadzone) / (1.0 - deadzone)
    return max(-1.0, min(1.0, (1 if delta > 0 else -1) * scaled))


class PhysicalJoystick(Node):
    def __init__(self):
        super().__init__("physical_joystick")
        self.declare_parameter("spi_bus", 0)
        self.declare_parameter("spi_device", 0)
        self.declare_parameter("x_channel", 0)
        self.declare_parameter("y_channel", 1)
        self.declare_parameter("switch_channel", 2)
        self.declare_parameter("center_x", 512)
        self.declare_parameter("center_y", 512)
        self.declare_parameter("deadzone", 0.10)
        self.declare_parameter("max_linear", 0.5)
        self.declare_parameter("max_angular", 2.0)
        self.declare_parameter("invert_x", False)
        self.declare_parameter("invert_y", False)
        self.declare_parameter("rate", 50.0)

        self.spi = None
        self._next_retry = 0.0
        self.command = self.create_publisher(Twist, "/cmd_vel/physical", 10)
        self.connected = self.create_publisher(Bool, "/mbot/physical_joystick/connected", 10)
        self.create_timer(1.0 / float(self.get_parameter("rate").value), self._read)
        self._connect_spi()

    def _connect_spi(self):
        try:
            import spidev

            self.spi = spidev.SpiDev()
            self.spi.open(int(self.get_parameter("spi_bus").value), int(self.get_parameter("spi_device").value))
            self.spi.max_speed_hz = 1_350_000
            self.spi.mode = 0
            self.get_logger().info("MCP3008 joystick ready; hold its switch to enable motion")
            return True
        except (ImportError, OSError) as exc:
            self.spi = None
            self.get_logger().warning(f"Physical joystick unavailable: {exc}; retrying")
            return False

    def _read_adc(self, channel):
        if channel < 0 or channel > 7:
            raise ValueError("MCP3008 channel must be 0..7")
        reply = self.spi.xfer2([1, (8 + channel) << 4, 0])
        return ((reply[1] & 3) << 8) | reply[2]

    def _read(self):
        if self.spi is None:
            self.connected.publish(Bool(data=False))
            self.command.publish(Twist())
            if self.get_clock().now().nanoseconds >= self._next_retry:
                self._connect_spi()
                self._next_retry = self.get_clock().now().nanoseconds + 2_000_000_000
            return
        p = self.get_parameter
        try:
            x = normalize(self._read_adc(int(p("x_channel").value)), int(p("center_x").value), float(p("deadzone").value))
            y = normalize(self._read_adc(int(p("y_channel").value)), int(p("center_y").value), float(p("deadzone").value))
            pressed = self._read_adc(int(p("switch_channel").value)) < 512
            self.connected.publish(Bool(data=True))
        except OSError as exc:
            self.get_logger().warning(f"MCP3008 read failed: {exc}")
            self.spi.close()
            self.spi = None
            self.command.publish(Twist())
            return
        message = Twist()
        if pressed:  # switch is a deadman: release always sends zero
            x = -x if bool(p("invert_x").value) else x
            y = -y if bool(p("invert_y").value) else y
            message.linear.x = -y * float(p("max_linear").value)
            # Match browser convention: right is negative ROS yaw; left is positive.
            message.angular.z = -x * float(p("max_angular").value)
        self.command.publish(message)

    def destroy_node(self):
        if getattr(self, "spi", None) is not None:
            self.spi.close()
        super().destroy_node()


def main():
    rclpy.init()
    node = PhysicalJoystick()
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
