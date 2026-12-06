"""Relay rpicam-vid's raw MJPEG TCP byte stream as browser-friendly HTTP MJPEG."""

import argparse
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


class FrameStore:
    """Keep only the newest JPEG frame and notify all HTTP clients."""

    def __init__(self):
        self._condition = threading.Condition()
        self._sequence = 0
        self._frame = None
        self._received_at = 0.0

    def publish(self, frame):
        with self._condition:
            self._sequence += 1
            self._frame = frame
            self._received_at = time.monotonic()
            self._condition.notify_all()

    def latest(self):
        with self._condition:
            age = time.monotonic() - self._received_at if self._frame else None
            return self._sequence, self._frame, age

    def wait_for_newer(self, sequence, timeout):
        with self._condition:
            available = self._condition.wait_for(lambda: self._sequence > sequence, timeout=timeout)
            if not available:
                return sequence, None
            return self._sequence, self._frame


class CameraRelay:
    """Read concatenated JPEG frames from rpicam-vid over TCP."""

    MAX_FRAME_BYTES = 16 * 1024 * 1024

    def __init__(self, host, port, frames):
        self.host = host
        self.port = port
        self.frames = frames
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="rpicam-tcp-reader", daemon=True)

    def start(self):
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._thread.join(timeout=2.0)

    def _run(self):
        while not self._stop.is_set():
            try:
                print(f"Connecting to rpicam-vid at {self.host}:{self.port}...", flush=True)
                with socket.create_connection((self.host, self.port), timeout=5.0) as source:
                    source.settimeout(2.0)
                    print("Connected to rpicam-vid.", flush=True)
                    buffer = bytearray()
                    while not self._stop.is_set():
                        try:
                            chunk = source.recv(65536)
                        except socket.timeout:
                            continue
                        if not chunk:
                            raise ConnectionError("rpicam-vid closed the TCP stream")
                        buffer.extend(chunk)
                        self._extract_frames(buffer)
            except OSError as exc:
                if not self._stop.is_set():
                    print(f"Camera TCP stream unavailable: {exc}; retrying in 1 s", flush=True)
                    self._stop.wait(1.0)

    def _extract_frames(self, buffer):
        while True:
            start = buffer.find(b"\xff\xd8")
            if start < 0:
                # Keep a trailing 0xff in case the JPEG start marker is split
                # across two TCP reads.
                keep = 1 if buffer.endswith(b"\xff") else 0
                if keep:
                    if len(buffer) > 1:
                        del buffer[:-1]
                else:
                    buffer.clear()
                return
            if start:
                del buffer[:start]
            end = buffer.find(b"\xff\xd9", 2)
            if end < 0:
                if len(buffer) > self.MAX_FRAME_BYTES:
                    print("Discarding oversized/incomplete JPEG frame.", flush=True)
                    del buffer[0]
                    continue
                return
            frame = bytes(buffer[: end + 2])
            del buffer[: end + 2]
            self.frames.publish(frame)


class MjpegHandler(BaseHTTPRequestHandler):
    server_version = "MbotMjpeg/1.0"
    protocol_version = "HTTP/1.1"

    @property
    def frames(self):
        return self.server.frames

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/healthz":
            sequence, _frame, age = self.frames.latest()
            healthy = age is not None and age < 3.0
            body = f"frames={sequence} age_seconds={age if age is not None else 'none'}\n".encode()
            self.send_response(200 if healthy else 503)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path != "/stream.mjpg":
            self.send_error(404, "Use /stream.mjpg or /healthz")
            return

        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        self.send_header("Connection", "close")
        self.end_headers()

        sequence = -1
        try:
            while True:
                sequence, frame = self.frames.wait_for_newer(sequence, timeout=5.0)
                if frame is None:
                    continue
                part = (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n"
                    + f"Content-Length: {len(frame)}\r\n\r\n".encode("ascii")
                    + frame
                    + b"\r\n"
                )
                self.wfile.write(part)
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass

    def log_message(self, fmt, *args):
        # Avoid logging one line for every browser frame/client request.
        if urlsplit(self.path).path != "/stream.mjpg":
            super().log_message(fmt, *args)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-host", default="127.0.0.1")
    parser.add_argument("--source-port", type=int, default=8888)
    parser.add_argument("--http-host", default="0.0.0.0")
    parser.add_argument("--http-port", type=int, default=8081)
    args = parser.parse_args()

    frames = FrameStore()
    relay = CameraRelay(args.source_host, args.source_port, frames)
    server = ThreadingHTTPServer((args.http_host, args.http_port), MjpegHandler)
    server.daemon_threads = True
    server.frames = frames
    relay.start()
    print(f"MJPEG HTTP stream at http://{args.http_host}:{args.http_port}/stream.mjpg", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        relay.stop()


if __name__ == "__main__":
    main()
