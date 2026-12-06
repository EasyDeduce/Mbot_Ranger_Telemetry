from mbot_ranger_teleop.mjpeg_server import CameraRelay, FrameStore


class FrameCollector:
    def __init__(self):
        self.frames = []

    def publish(self, frame):
        self.frames.append(frame)


def test_relay_reassembles_jpeg_split_across_tcp_reads():
    collector = FrameCollector()
    relay = CameraRelay("127.0.0.1", 8888, collector)
    buffer = bytearray()
    frame = b"\xff\xd8jpeg-payload\xff\xd9"

    buffer.extend(b"noise" + frame[:5])
    relay._extract_frames(buffer)
    assert collector.frames == []

    buffer.extend(frame[5:])
    relay._extract_frames(buffer)
    assert collector.frames == [frame]


def test_relay_extracts_multiple_jpegs_from_one_tcp_read():
    collector = FrameCollector()
    relay = CameraRelay("127.0.0.1", 8888, collector)
    first = b"\xff\xd8first\xff\xd9"
    second = b"\xff\xd8second\xff\xd9"
    buffer = bytearray(b"header" + first + second + b"trailing")

    relay._extract_frames(buffer)

    assert collector.frames == [first, second]
    assert buffer == b""


def test_frame_store_waits_for_new_frame_sequence():
    frames = FrameStore()
    assert frames.wait_for_newer(0, timeout=0) == (0, None)

    frames.publish(b"\xff\xd8one\xff\xd9")

    sequence, frame = frames.wait_for_newer(0, timeout=0)
    assert sequence == 1
    assert frame == b"\xff\xd8one\xff\xd9"
