"""A small, self-reconnecting BLE link to the Ranger's Bluetooth module.

Runs bleak's asyncio loop in a background thread so ROS callbacks can call the
plain, thread-safe `send()` method. Only the latest packet is kept: motor
commands are state, so a stale one is worth less than a new one.
"""

import asyncio
import threading
import time

from bleak import BleakClient, BleakScanner

from .protocol import WRITE_CHAR_UUID, stop_packet


class BleLink:
    def __init__(self, name_prefix="Makeblock_LE", address="", log=print):
        self.name_prefix = name_prefix
        self.address = address
        self.log = log
        self.connected = False
        self._pending = None
        self._stop = threading.Event()
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)

    # ---- public, thread-safe API -------------------------------------
    def start(self):
        self._thread.start()
        asyncio.run_coroutine_threadsafe(self._main(), self._loop)

    def send(self, packet):
        """Queue a packet. Replaces any packet not yet written."""
        self._pending = packet

    def close(self, timeout=1.5):
        """Send a stop command, then disconnect."""
        self._pending = stop_packet()
        deadline = time.monotonic() + timeout
        while self.connected and self._pending is not None and time.monotonic() < deadline:
            time.sleep(0.02)
        self._stop.set()
        self._thread.join(timeout=timeout)

    # ---- internals ----------------------------------------------------
    def _run_loop(self):
        asyncio.set_event_loop(self._loop)
        self._loop.run_forever()

    async def _find_device(self):
        if self.address:
            return await BleakScanner.find_device_by_address(self.address, timeout=10.0)

        def match(device, advert):
            name = advert.local_name or device.name or ""
            return name.startswith(self.name_prefix)

        return await BleakScanner.find_device_by_filter(match, timeout=10.0)

    async def _main(self):
        while not self._stop.is_set():
            try:
                self.log("Scanning for the robot's Bluetooth module...")
                device = await self._find_device()
                if device is None:
                    self.log("Robot not found. Is it switched on and not connected to the phone app?")
                    await asyncio.sleep(2.0)
                    continue
                self.log(f"Connecting to {device.name or ''} [{device.address}]")
                async with BleakClient(device) as client:
                    self.connected = True
                    self._pending = stop_packet()  # always start from a known state
                    self.log("Connected.")
                    while client.is_connected and not self._stop.is_set():
                        packet, self._pending = self._pending, None
                        if packet is not None:
                            await client.write_gatt_char(WRITE_CHAR_UUID, packet, response=False)
                        await asyncio.sleep(0.02)
                    if client.is_connected:  # leaving because of close()
                        await client.write_gatt_char(WRITE_CHAR_UUID, stop_packet(), response=False)
            except Exception as exc:  # keep the link alive whatever bleak throws
                self.log(f"BLE error: {exc!r}")
            finally:
                if self.connected:
                    self.log("Disconnected.")
                self.connected = False
            await asyncio.sleep(1.0)
