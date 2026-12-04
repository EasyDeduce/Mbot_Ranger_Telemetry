import struct

from mbot_ranger_teleop.protocol import buzzer_packet, clamp, mix_twist, move_packet, stop_packet

HEADER = bytes([0xFF, 0x55, 0x07, 0x00, 0x02, 0x05])


def test_move_packet_layout_and_left_negation():
    pkt = move_packet(100, 50)
    assert pkt[:6] == HEADER
    left, right = struct.unpack("<hh", pkt[6:])
    assert (left, right) == (-100, 50)  # left is mirrored on the wire
    assert len(pkt) == 10


def test_move_packet_clamps_and_rounds():
    left, right = struct.unpack("<hh", move_packet(999, -999)[6:])
    assert (left, right) == (-255, -255)
    left, right = struct.unpack("<hh", move_packet(10.6, 10.4)[6:])
    assert (left, right) == (-11, 10)


def test_stop_packet_is_zeroes():
    assert stop_packet() == HEADER + bytes(4)


def test_buzzer_packet():
    pkt = buzzer_packet(500, 200)
    assert pkt[:7] == bytes([0xFF, 0x55, 0x08, 0x00, 0x02, 0x22, 0x2D])
    assert struct.unpack("<hh", pkt[7:]) == (500, 200)


def test_straight_forward_and_back():
    assert mix_twist(0.5, 0, 0.5, 2.0, 150) == (150, 150)
    assert mix_twist(-0.25, 0, 0.5, 2.0, 150) == (-75, -75)


def test_turn_left_speeds_up_right_wheel():
    left, right = mix_twist(0, 1.0, 0.5, 2.0, 100)  # +z = counter-clockwise
    assert left < 0 < right
    assert abs(left) == abs(right) == 50


def test_mix_never_exceeds_max_speed_and_keeps_ratio():
    left, right = mix_twist(0.5, 2.0, 0.5, 2.0, 200)
    assert max(abs(left), abs(right)) <= 200
    assert left == 0 and right == 200


def test_commands_beyond_limits_are_clamped():
    left, right = mix_twist(5.0, 0, 0.5, 2.0, 150)
    assert (left, right) == (150, 150)


def test_clamp():
    assert clamp(5, 0, 3) == 3 and clamp(-1, 0, 3) == 0 and clamp(2, 0, 3) == 2
