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
