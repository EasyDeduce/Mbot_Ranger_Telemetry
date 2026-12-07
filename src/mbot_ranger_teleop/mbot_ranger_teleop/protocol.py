"""Makeblock serial protocol helpers for the mBot Ranger (Me Auriga).

Pure functions, no ROS or Bluetooth imports, so they are easy to test.

The packet layouts are taken from the python-for-mbot library
(https://github.com/vkmb/python-for-mbot, lib/mBot.py) and assume the board is
running Makeblock's factory firmware. They are NOT checked against a real
robot by the author of this package: run `mbot_test` first.
"""

import struct

# GATT UUIDs seen on a real Ranger module (service ffe4 holds the write characteristic;
# python-for-mbot expects ffe3, but this module exposes ffe5 for writes).
SERVICE_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"
WRITE_CHAR_UUID = "0000ffe5-0000-1000-8000-00805f9b34fb"
NOTIFY_CHAR_UUID = "0000ffe2-0000-1000-8000-00805f9b34fb"

MAX_MOTOR = 255  # Makeblock motor speeds run from -255 to 255


def clamp(value, low, high):
    return max(low, min(high, value))


def move_packet(left, right):
    """Drive both motors. Positive left and right both mean 'forward'.

    The firmware's left motor is mirrored, so the left value is negated on the
    wire, exactly as python-for-mbot's doMove() does.
    """
    left = int(clamp(round(left), -MAX_MOTOR, MAX_MOTOR))
    right = int(clamp(round(right), -MAX_MOTOR, MAX_MOTOR))
    return bytes([0xFF, 0x55, 0x07, 0x00, 0x02, 0x05]) + struct.pack("<hh", -left, right)


def stop_packet():
    return move_packet(0, 0)


def buzzer_packet(frequency_hz, duration_ms):
    return bytes([0xFF, 0x55, 0x08, 0x00, 0x02, 0x22, 0x2D]) + struct.pack(
        "<hh", int(frequency_hz), int(duration_ms)
    )


def request_ultrasonic_packet(ext_id, port):
    """Ask the Auriga firmware for the Me Ultrasonic distance on an RJ25 port."""
    return bytes([0xFF, 0x55, 0x04, ext_id & 0xFF, 0x01, 0x01, port & 0xFF])


def request_line_follower_packet(ext_id, port):
    """Ask the Auriga firmware for the two-probe line-follower state on a port."""
    return bytes([0xFF, 0x55, 0x04, ext_id & 0xFF, 0x01, 0x11, port & 0xFF])


def onboard_rgb_led_packet(index, red, green, blue):
    """Set one onboard Me Auriga RGB ring pixel (indices 0 through 11)."""
    if not 0 <= int(index) < 12:
        raise ValueError("onboard RGB LED index must be 0..11")
    channels = [int(clamp(value, 0, 255)) for value in (red, green, blue)]
    return bytes([0xFF, 0x55, 0x09, 0x00, 0x02, 0x08, 0x07, 0x02, int(index), *channels])


class SensorResponseParser:
    """Parse Auriga replies: FF 55 extID type payload 0D 0A."""

    _fixed_sizes = {1: 1, 2: 4, 3: 2, 5: 8}

    def __init__(self):
        self._buffer = bytearray()

    def feed(self, data):
        self._buffer.extend(data)
        readings = []
        while True:
            start = self._buffer.find(b"\xFF\x55")
            if start < 0:
                self._buffer[:] = b"\xFF" if self._buffer.endswith(b"\xFF") else b""
                break
            if start:
                del self._buffer[:start]
            if len(self._buffer) < 4:
                break
            response_type = self._buffer[3]
            if response_type in self._fixed_sizes:
                payload_size = self._fixed_sizes[response_type]
            elif response_type == 4:
                if len(self._buffer) < 5:
                    break
                payload_size = 1 + self._buffer[4]
            else:
                del self._buffer[0]
                continue
            frame_size = 4 + payload_size + 2
            if len(self._buffer) < frame_size:
                break
            if self._buffer[frame_size - 2:frame_size] != b"\x0D\x0A":
                del self._buffer[0]
                continue
            ext_id = self._buffer[2]
            payload = bytes(self._buffer[4:frame_size - 2])
            value = self._decode(response_type, payload)
            readings.append((ext_id, response_type, value))
            del self._buffer[:frame_size]
        return readings

    @staticmethod
    def _decode(response_type, payload):
        if response_type == 1:
            return payload[0]
        if response_type == 2:
            return struct.unpack("<f", payload)[0]
        if response_type == 3:
            return struct.unpack("<h", payload)[0]
        if response_type == 4:
            return payload[1:].decode("utf-8", errors="replace")
        if response_type == 5:
            return struct.unpack("<d", payload)[0]
        raise ValueError(f"unsupported Makeblock response type {response_type}")


def mix_twist(linear, angular, max_linear, max_angular, max_speed):
    """Convert a ROS Twist (linear.x, angular.z) to (left, right) motor values.

    ROS convention: positive angular.z is counter-clockwise, i.e. a left turn,
    so the right wheel runs faster. The result is scaled so neither wheel
    exceeds max_speed while keeping the ratio between them.
    """
    lin = clamp(linear / max_linear, -1.0, 1.0)
    ang = clamp(angular / max_angular, -1.0, 1.0)
    left = lin - ang
    right = lin + ang
    scale = max(1.0, abs(left), abs(right))
    left /= scale
    right /= scale
    max_speed = clamp(max_speed, 0, MAX_MOTOR)
    return left * max_speed, right * max_speed
