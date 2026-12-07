"""Classic Bluetooth (RFCOMM / Serial Port Profile) link to the Ranger.

This is the link that worked on a real robot: the module's classic side
(the device named "Makeblock", not "Makeblock_LE") exposes the Serial Port
Profile on RFCOMM channel 1, and the factory firmware answers on it.

Pair once first:  bluetoothctl -> pair <address>  (confirm the passkey).

Same small API as BleLink: start(), send(packet), close(), .connected.
"""

import socket
import queue
import threading
import time

from .protocol import stop_packet

AF_BLUETOOTH = getattr(socket, "AF_BLUETOOTH", 31)
BTPROTO_RFCOMM = getattr(socket, "BTPROTO_RFCOMM", 3)


class RfcommLink:
    def __init__(self, address, channel=1, log=print, on_data=None):
        self.address = address
        self.channel = channel
        self.log = log
        self.on_data = on_data
        self.connected = False
        self._pending = None
        self._aux_queue = queue.Queue(maxsize=128)
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._main, daemon=True)

    # ---- public, thread-safe API -------------------------------------
    def start(self):
        self._thread.start()

    def send(self, packet):
        """Queue a packet. Replaces any packet not yet written."""
        self._pending = packet

    def send_aux(self, packet):
        """Queue a sensor request or LED packet behind the latest motor command."""
        if not self.connected:
            return False
        try:
            self._aux_queue.put_nowait(packet)
            return True
        except queue.Full:
            self.log("RFCOMM auxiliary packet queue full; dropping packet")
            return False

    def close(self, timeout=1.5):
        """Send a stop command, then disconnect."""
        self._pending = stop_packet()
        deadline = time.monotonic() + timeout
        while self.connected and self._pending is not None and time.monotonic() < deadline:
            time.sleep(0.02)
        self._stop.set()
        self._thread.join(timeout=timeout)

    # ---- internals ----------------------------------------------------
    def _connect(self):
        s = socket.socket(AF_BLUETOOTH, socket.SOCK_STREAM, BTPROTO_RFCOMM)
        s.settimeout(8.0)
        try:
            s.connect((self.address, self.channel))
        except OSError:
            s.close()
            raise
        s.settimeout(0.02)
        return s

    def _drain(self, s):
        """Read and discard replies so the module's buffer never backs up."""
        try:
            data = s.recv(256)
        except (socket.timeout, BlockingIOError):
            return
        if data == b"":
            raise ConnectionError("module closed the connection")
        if data and self.on_data is not None:
            self.on_data(data)

    def _main(self):
        while not self._stop.is_set():
            s = None
            try:
                self.log(f"Connecting to {self.address} (RFCOMM channel {self.channel})...")
                s = self._connect()
                self.connected = True
                self._pending = stop_packet()  # always start from a known state
                while not self._aux_queue.empty():
                    try:
                        self._aux_queue.get_nowait()
                    except queue.Empty:
                        break
                self.log("Connected.")
                while not self._stop.is_set():
                    packet, self._pending = self._pending, None
                    if packet is not None:
                        s.sendall(packet)
                    try:
                        auxiliary = self._aux_queue.get_nowait()
                    except queue.Empty:
                        auxiliary = None
                    if auxiliary is not None:
                        s.sendall(auxiliary)
                    self._drain(s)
                    time.sleep(0.005)
                s.sendall(stop_packet())  # leaving because of close()
            except Exception as exc:  # keep the link alive whatever the stack throws
                self.log(f"Bluetooth error: {exc!r}")
            finally:
                if self.connected:
                    self.log("Disconnected.")
                self.connected = False
                if s is not None:
                    try:
                        s.close()
                    except OSError:
                        pass
            if not self._stop.is_set():
                time.sleep(1.5)
