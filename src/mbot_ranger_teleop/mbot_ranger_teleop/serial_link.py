"""Exclusive USB UART link to the Me Auriga factory firmware."""
import threading
import time
from collections import deque

import serial

from .protocol import SensorResponseParser, request_ultrasonic_packet, stop_packet


class SerialLink:
    def __init__(self, device, ultrasonic_port, log, on_data):
        self.device = device
        self.ultrasonic_port = ultrasonic_port
        self.log = log
        self.on_data = on_data
        self.connected = False
        self._lock = threading.Lock()
        self._motor = None
        self._aux = deque()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self._thread.start()

    def send(self, packet):
        with self._lock:
            if self.connected:
                self._motor = packet

    def send_aux(self, packet):
        with self._lock:
            if not self.connected or len(self._aux) >= 128:
                return False
            self._aux.append(packet)
            return True

    def close(self):
        self._stop.set()
        self._thread.join()

    def _verify(self, port):
        # Opening the CH340 can reset the board. Use request ID zero only here.
        if self._stop.wait(2):
            return False
        port.reset_input_buffer()
        port.write(stop_packet())
        port.write(request_ultrasonic_packet(0, self.ultrasonic_port))
        parser = SensorResponseParser()
        deadline = time.monotonic() + 2
        while not self._stop.is_set() and time.monotonic() < deadline:
            replies = parser.feed(port.read(port.in_waiting or 1))
            if any(idx == 0 and kind == 2 for idx, kind, _ in replies):
                return True
        if not self._stop.is_set():
            raise serial.SerialException("no Auriga sensor reply at 115200 baud")
        return False

    def _run(self):
        while not self._stop.is_set():
            try:
                with serial.Serial(self.device, 115200, timeout=0.02, write_timeout=0.25,
                                   exclusive=True) as port:
                    if not self._verify(port):
                        return
                    self.log(f"USB serial connected: {self.device}")
                    with self._lock:
                        self.connected = True
                    while not self._stop.is_set():
                        with self._lock:
                            motor, self._motor = self._motor, None
                            aux = self._aux.popleft() if self._aux else None
                        if motor is not None:
                            port.write(motor)
                        if aux is not None:
                            port.write(aux)
                        data = port.read(port.in_waiting or 1)
                        if data:
                            self.on_data(data)
                    port.write(stop_packet())
            except (OSError, serial.SerialException) as exc:
                self.log(f"USB serial {self.device}: {exc}")
            finally:
                with self._lock:
                    self.connected = False
                    self._motor = None
                    self._aux.clear()
            self._stop.wait(1.5)
