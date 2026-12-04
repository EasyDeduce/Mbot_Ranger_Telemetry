"""Step 1: list nearby BLE devices and highlight the robot.

    ros2 run mbot_ranger_teleop mbot_scan

The Ranger's module should show up as a name starting with "Makeblock_LE".
Make sure the phone app and mBlock are NOT connected to it, because the module
accepts only one connection at a time.
"""

import asyncio

from bleak import BleakScanner


async def _scan(seconds):
    found = await BleakScanner.discover(timeout=seconds, return_adv=True)
    rows = []
    for device, advert in found.values():
        name = advert.local_name or device.name or "(no name)"
        rows.append((name, device.address, advert.rssi))
    rows.sort(key=lambda r: (not r[0].startswith("Makeblock"), -r[2]))
    return rows


def main():
    print("Scanning for 10 seconds...")
    rows = asyncio.run(_scan(10.0))
    if not rows:
        print("No Bluetooth devices seen. Check that Bluetooth is on: `bluetoothctl show`.")
        return
    hit = False
    for name, address, rssi in rows:
        mark = "  <-- robot" if name.startswith("Makeblock") else ""
        hit = hit or bool(mark)
        print(f"{address}  {rssi:>4} dBm  {name}{mark}")
    if not hit:
        print("\nNo 'Makeblock_LE...' device found. Power-cycle the robot and disconnect other apps.")


if __name__ == "__main__":
    main()
