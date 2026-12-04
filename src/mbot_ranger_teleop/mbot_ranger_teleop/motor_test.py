"""Step 2: beep and nudge the motors to prove the BLE link works.

    ros2 run mbot_ranger_teleop mbot_test 00:1B:10:60:0C:8D        # classic Bluetooth (works)
    ros2 run mbot_ranger_teleop mbot_test --ble [BLE-address]        # BLE (the robot ignored it in testing)

Put the robot on a stand with the wheels or tracks off the ground first.
Watch which way each side turns, and note it for the invert_left /
invert_right / swap_sides parameters.
"""

import sys
import time

from .protocol import buzzer_packet, move_packet, stop_packet

SPEED = 80


def main():
    args = sys.argv[1:]
    if args and args[0] == "--ble":
        from .ble_link import BleLink

        link = BleLink(address=args[1] if len(args) > 1 else "")
    elif args:
        from .rfcomm_link import RfcommLink

        link = RfcommLink(args[0])
    else:
        sys.exit("Usage: mbot_test <classic-bluetooth-address>   e.g. 00:1B:10:60:0C:8D")
    link.start()
    try:
        print("Waiting for connection (up to 30 s)...")
        deadline = time.monotonic() + 30
        while not link.connected and time.monotonic() < deadline:
            time.sleep(0.2)
        if not link.connected:
            print("Could not connect. Is the robot on, and did you pair it (bluetoothctl pair <address>)?")
            return
        steps = [
            ("beep", buzzer_packet(500, 200), 0.6),
            ("both FORWARD", move_packet(SPEED, SPEED), 1.5),
            ("stop", stop_packet(), 0.7),
            ("both BACKWARD", move_packet(-SPEED, -SPEED), 1.5),
            ("stop", stop_packet(), 0.7),
            ("LEFT side only forward", move_packet(SPEED, 0), 1.5),
            ("stop", stop_packet(), 0.7),
            ("RIGHT side only forward", move_packet(0, SPEED), 1.5),
            ("stop", stop_packet(), 0.7),
        ]
        for label, packet, hold in steps:
            print(label)
            end = time.monotonic() + hold
            while time.monotonic() < end:  # keep re-sending, like the bridge does
                link.send(packet)
                time.sleep(0.1)
        print("Done. Did both sides go forward together, and left/right match?")
    except KeyboardInterrupt:
        pass
    finally:
        link.close()


if __name__ == "__main__":
    main()
