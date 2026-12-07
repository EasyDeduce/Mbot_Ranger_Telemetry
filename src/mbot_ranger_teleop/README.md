# mbot_ranger_teleop

Drive a Makeblock mBot Ranger from any phone or laptop browser on your WiFi.

```
Browser (any device on the WiFi)
   â”‚  http://<rpi-ip>:8080      page
   â”‚  ws://<rpi-ip>:9090        rosbridge
   â”‚  http://<rpi-ip>:8081/stream.mjpg  camera feed
   â–¼
Ubuntu 24.04 ARM64 Raspberry Pi, ROS 2 Jazzy
   rosbridge_server â”€â”€â–º /cmd_vel â”€â”€â–º bridge node â”€â”€classic Bluetooth (RFCOMM)â”€â”€â–º Ranger (Me Auriga)
   rpicam-vid â”€â”€TCP/MJPEG on loopback:8888â”€â”€â–º MJPEG HTTP relay:8081 â”€â”€â–º browser
```

The Ranger keeps its **factory firmware** (confirmed on one robot: it reports version
`09.01.017`). Nothing is uploaded to it. The bridge speaks the Makeblock packet protocol
(layouts from [python-for-mbot](https://github.com/vkmb/python-for-mbot)) over the
module's **classic Bluetooth serial port**.

## What was learned on a real robot

- The Ranger's Bluetooth module is dual-mode and shows up as **two devices**:
  `Makeblock` (classic, the one that works) and `Makeblock_LE` (Bluetooth Low Energy).
- Over BLE the robot accepted connections and writes but **ignored every command**.
  The BLE transport is still in the package (`transport:=ble`) but is not the default.
- Over classic Bluetooth (RFCOMM channel 1, after a one-time pairing) the robot answered
  version and sensor requests. The LED ring, beep and motors are the next things to confirm.

## Safety first

- Do the first runs with the robot **on a stand, wheels/tracks off the ground**.
- The bridge stops the motors if `/cmd_vel` goes quiet for 0.5 s, and the page stops
  when it is hidden or loses focus. But if the **Bluetooth link itself drops** while the
  robot is moving, it may keep running its last command; whether the factory firmware has
  its own timeout is unknown. Test by walking out of range, and keep a hand near the
  power switch.
- rosbridge has **no password**. Anyone on your WiFi who opens the page can drive the
  robot. Use a network you trust.
- Default speed is low (`max_speed` 150 of 255).

## Raspberry Pi compatibility and install

The package is architecture-independent Python and is intended for a 64-bit Raspberry Pi
running Ubuntu 24.04 ARM64 with ROS 2 Jazzy. It has been exercised on a Raspberry Pi 5
with a Camera Module v2 and classic Bluetooth Ranger. Use a Pi model supported by Ubuntu
24.04 ARM64; a 32-bit OS or Raspberry Pi OS is not the documented ROS Jazzy target.
Bluetooth classic/RFCOMM must be available and enabled on the Pi.

The camera uses Raspberry Pi's `rpicam-vid` directly. Its raw MJPEG/TCP output stays on
loopback; a small Python standard-library relay wraps JPEG frames in HTTP multipart MJPEG
for the browser. This avoids building `camera_ros`, publishing raw ROS images, and running
`web_video_server`. The camera must pass a real `cam` capture test before ROS teleop can
stream it.

The Pi runtime needs ROS 2 Jazzy, `rosbridge_server`, BlueZ, colcon, rsync, and the
already-tested `rpicam-vid` package. The app and MJPEG relay use Python's standard library;
there is no camera ROS workspace or pip install. The clean setup and deployment guide
below gives the exact apt commands, cleanup, and build sequence.

## Fresh install, cleanup, services, and deep dive

The full Pi 5 clean-start guide is in [docs/PI5_CLEAN_SETUP_DEEP_DIVE.md](../../docs/PI5_CLEAN_SETUP_DEEP_DIVE.md).
It covers old-service/runner cleanup, a fresh lightweight camera and ROS setup, on-demand
GitHub deployments, service commands, every CLI flag, and the camera/HTTP/ROS/RFCOMM packet
paths.

## Pair once

```bash
bluetoothctl
```
Then, one line at a time:
```
power on
agent on
default-agent
scan on
```
Wait for the classic device (`Makeblock`, not `Makeblock_LE`) to appear, then
`pair <address>` and answer `yes` to the passkey question, then `trust <address>`,
`scan off`, `quit`. Note the address; the launch commands below use `00:1B:10:60:0C:8D`
as the example, so replace it with yours.

## First run, step by step

1. Switch the robot on, on a stand.
2. **Prove the link:** `ros2 run mbot_ranger_teleop mbot_test 00:1B:10:60:0C:8D`
   It beeps, then runs both sides forward, backward, then each side alone. Note anything
   that is backwards.
3. **Fix directions with launch arguments**, using what you saw:
   - both sides backwards: `invert_left:=true invert_right:=true`
   - only one side backwards: invert just that side
   - left and right swapped: `swap_sides:=true`
4. **Check ROS alone, no browser:**
   ```bash
   ros2 launch mbot_ranger_teleop teleop.launch.py address:=00:1B:10:60:0C:8D
   # in another terminal:
   ros2 topic pub -r 10 /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.2}}"
   ```
   The robot drives forward, and stops half a second after you press Ctrl+C.
5. **Open the page** on any device on the same WiFi: `http://<rpi-ip>:8080`
   (`hostname -I` shows the address). The web link and robot status indicators should
   turn green. If the page
   loads but "Web link" stays red, the firewall is the usual cause. Allow TCP ports
   8080, 8081, and 9090 if UFW is enabled:
   `sudo ufw allow 8080/tcp && sudo ufw allow 8081/tcp && sudo ufw allow 9090/tcp`.

To run teleoperation without a camera (or before installing `rpicam-apps`), use
`ros2 launch mbot_ranger_teleop teleop.launch.py address:=<BT_ADDRESS> camera:=false`.

## Parameters

Launch arguments (`ros2 launch ... max_speed:=100`) or `bridge` node parameters.

| Name | Default | Meaning |
| --- | --- | --- |
| `transport` | rfcomm | `rfcomm` (classic, works) or `ble` |
| `camera` | true | Start `rpicam-vid` and the local TCP-to-HTTP MJPEG relay; set false to disable |
| `camera_tcp_port` | 8888 | Loopback-only raw MJPEG TCP source port |
| `camera_http_port` | 8081 | HTTP multipart MJPEG port used by the browser |
| `camera_width`, `camera_height` | 1280, 720 | Encoded video dimensions |
| `camera_framerate` | 24 | Encoded frames per second |
| `joystick_center_x`, `joystick_center_y` | 512, 512 | MCP3008 neutral ADC readings |
| `joystick_deadzone` | 0.10 | Ignore this fraction around stick center |
| `joystick_invert_x`, `joystick_invert_y` | false | Reverse a physical joystick axis if mounted differently |
| `address` | empty | Robot's classic Bluetooth address. Required for `rfcomm` |
| `channel` | 1 | RFCOMM channel (node parameter only) |
| `max_speed` | 150 | Motor units at full stick, 0 to 255 |
| `max_linear` | 0.5 | m/s that maps to full speed |
| `max_angular` | 2.0 | rad/s that maps to full speed |
| `cmd_timeout` | 0.5 | Seconds without `/cmd_vel` before stopping |
| `invert_left`, `invert_right`, `swap_sides` | false | Direction fixes |

`web/index.html` has matching `MAX_LIN` and `MAX_ANG` constants; keep them equal to
`max_linear` and `max_angular`.

## Dashboard modes and current hardware status

- **Controller** is live: the screen joystick/gamepad and physical Pi joystick are
  exclusive sources, and STOP deselects all sources. The Pi joystick requires an MCP3008
  ADC; the Pi itself has no analog inputs. Wiring and safe voltage notes are in the
  [clean setup guide](../../docs/PI5_CLEAN_SETUP_DEEP_DIVE.md#wiring-the-5-wire-joystick-to-the-pi).
- **Path replay** records the browser's outgoing velocity values and timestamps, locks
  the stick after capture, and replays that time series. It is timed command playback, not
  localization or closed-loop route following.
- **Camera** can be enabled/disabled from the dashboard through a ROS service.
- **Line follower**, **obstacle avoidance**, and sensor analytics are present as UI
  scaffolds but remain inactive: this project does not yet decode ultrasonic/IR packets or
  publish `/mbot/telemetry`.
- **Power, encoders, temperature/vibration, Visual SLAM, and guided reinforcement
  learning** are marked coming soon; there is no fake or simulated telemetry.

## Topics

- `/cmd_vel` (`geometry_msgs/Twist`) is the controller mux output consumed by the Ranger
  bridge. Browser commands arrive on `/cmd_vel/web`; the optional physical joystick
  publishes `/cmd_vel/physical`; the active source is selected on `/control/source`
  (`none`, `web`, or `physical`).
- `/mbot/connected` (`std_msgs/Bool`) out: true while the Bluetooth link is up.
- `/camera/set_enabled` (`std_srvs/SetBool`) toggles rpicam; `/camera/enabled` reports the
  encoder/relay process state.
- `/mbot/physical_joystick/connected` (`std_msgs/Bool`) reports whether MCP3008 SPI reads
  are working.
- Camera feed: `http://<rpi-ip>:8081/stream.mjpg` (multipart MJPEG over HTTP). Camera
  data is not a ROS topic; raw camera TCP is bound to Pi loopback on port 8888.
- Future sensor telemetry will use `/mbot/telemetry` (`std_msgs/String` JSON); the project
  does not publish it until IR/ultrasonic request/reply decoding is implemented.

## Limits, and what to build next

- **No sensor data or odometry yet.** The factory protocol answers requests for the
  onboard light, sound, temperature and gyro and for an ultrasonic sensor. Reading those
  is the natural next step (the replies end in `0d 0a`; see `lib/mBot.py` in
  python-for-mbot for the request packets). Real wheel odometry would need your own
  Arduino sketch on the Auriga, which needs a working USB cable.
- **Bluetooth range** is roughly 10 m, so the laptop must stay near the robot.
- Only one device can hold the classic connection at a time.

## Tests

```bash
cd mbot_ranger_teleop && python3 -m pytest test/
```
These cover the packet bytes and wheel mixing only.

## Licences

`web/roslib.min.js` is roslib 1.4.1 (BSD-2-Clause) and `web/nipplejs.js` is
nipplejs 0.10.2 (MIT), both bundled so the page works without internet.
