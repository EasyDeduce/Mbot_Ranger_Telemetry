# mbot_ranger_teleop

Drive a Makeblock mBot Ranger from any phone or laptop browser on your WiFi.

```
Browser (phone or laptop on the Wi-Fi)
  HTTP :8080 / page
  WebSocket :9090 / rosbridge
  WebRTC :8889 / onboard Pi camera preview
  HLS :8888 / camera fallback

Raspberry Pi 5 / Ubuntu 24.04 / ROS 2 Jazzy
  rosbridge -> controller mux -> Ranger bridge -> Bluetooth RFCOMM -> mBot Ranger
  CSI camera -> rpicam-vid -> FFmpeg H.264 -> local MediaMTX -> WebRTC/HLS -> browser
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
  version and sensor requests. Motor commands, sensor polling, and onboard LED-ring commands
  now use the Ranger's factory protocol.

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
with a classic Bluetooth Ranger. Use a Pi model supported by Ubuntu
24.04 ARM64; a 32-bit OS or Raspberry Pi OS is not the documented ROS Jazzy target.
Bluetooth classic/RFCOMM must be available and enabled on the Pi.

The onboard Pi camera captures 1280×720 at 25 fps. The first viewer starts `rpicam-vid`
and FFmpeg. MediaMTX shares one H.264 encode across viewers using WebRTC or HLS.

The Pi needs ROS 2 Jazzy, rosbridge_server, BlueZ, colcon, rsync, working `rpicam-vid`,
FFmpeg with libx264, and MediaMTX v1.22.1. Launch uses `~/mediamtx/mediamtx` if
executable, otherwise it looks for `mediamtx` on PATH.

## Fresh install, cleanup, services, and deep dive

The full Pi 5 clean-start guide is in [docs/PI5_CLEAN_SETUP_DEEP_DIVE.md](../../docs/PI5_CLEAN_SETUP_DEEP_DIVE.md).
It covers camera setup, on-demand deployment, service commands and the camera and robot protocols.

## Pair once

Bluetooth pairing is only needed for RFCOMM. To use the onboard Pi's USB cable,
install `python3-serial`, give the service user `dialout` membership, and reboot
after changing groups. Set the following in `~/.config/mbot-ranger-teleop.env`:

```ini
MBOT_TRANSPORT=serial
MBOT_SERIAL_DEVICE=/dev/serial/by-id/usb-1a86_USB2.0-Serial-if00-port0
```

Deploy the updated package and restart `mbot-ranger-teleop.service` with
`systemctl --user restart mbot-ranger-teleop.service`. USB confirms an ultrasonic
reply before reporting connected. To switch back, set `MBOT_TRANSPORT=rfcomm`,
retain your paired `MBOT_ADDRESS`, and restart. For a manual ROS launch pass
`transport:=serial` and optionally `serial_device:=/dev/ttyUSB0`.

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
   - the bridge's motor-wiring correction `invert_angular` defaults to
     `false`; use `invert_angular:=true` only if a test shows all yaw commands reversed.
4. **Check ROS alone, no browser:**
   ```bash
   ros2 launch mbot_ranger_teleop teleop.launch.py address:=00:1B:10:60:0C:8D
   # in another terminal:
   ros2 topic pub --once /control/source std_msgs/msg/String "{data: web}"
   ros2 topic pub -r 10 /cmd_vel/web geometry_msgs/msg/Twist "{linear: {x: 0.2}}"
   ```
   The robot drives forward, and stops half a second after you press Ctrl+C.
5. **Open the page** on any device on the same WiFi: `http://<rpi-ip>:8080`
   (`hostname -I` shows the address). The web link and robot status indicators should
  turn green. If UFW is enabled, allow TCP 8080/9090, MediaMTX HTTP 8888/8889, and UDP
  8189 on the trusted LAN:
  `sudo ufw allow 8080/tcp && sudo ufw allow 9090/tcp && sudo ufw allow 8888/tcp && sudo ufw allow 8889/tcp && sudo ufw allow 8189/udp`.

## Onboard camera

1. End any manual capture pipeline and standalone MediaMTX session with Ctrl+C before
   starting teleop. The service opens the camera and streaming ports itself.
2. Deploy the updated package, then open `http://<pi-ip>:8080/` and enable **Onboard camera**
   in Controller. The direct WebRTC viewer is `http://<pi-ip>:8889/cam/`.
   The fallback is `http://<pi-ip>:8888/cam/`.
3. Switch the preview off and close any separate viewer tabs to release the encoder.
   MediaMTX stops capture three seconds after its last reader disconnects. HLS can
   take another ten seconds to release its reader after playback ends.

To check the encoded stream directly on the Pi, run
`ffprobe -v error -rtsp_transport tcp -show_streams rtsp://127.0.0.1:8554/cam`.
This also starts capture. For service logs, run `journalctl --user -u mbot-ranger-teleop.service -f`.

## Parameters

### Launch settings

Launch arguments (`ros2 launch ... max_speed:=100`) or `bridge` node parameters.

| Name | Default | Meaning |
| --- | --- | --- |
| `transport` | rfcomm | `rfcomm` (classic, works) or `ble` |
| `line_port`, `ultrasonic_port` | 9, 10 | Me line follower and ultrasonic RJ25 ports |
| `sensor_poll_rate` | 10 | Total alternating sensor requests per second |
| `led_offset` | 0 | Rotate the 0..11 ring index if physical orientation differs |
| `address` | empty | Robot's classic Bluetooth address. Required for `rfcomm` |
| `channel` | 1 | RFCOMM channel (node parameter only) |
| `max_speed` | 150 | Motor units at full stick, 0 to 255 |
| `max_linear` | 0.5 | m/s that maps to full speed |
| `max_angular` | 2.0 | rad/s that maps to full speed |
| `cmd_timeout` | 0.5 | Seconds without `/cmd_vel` before stopping |
| `invert_angular` | false | Invert all ROS yaw at the motor bridge only if wheel wiring requires it |
| `invert_left`, `invert_right`, `swap_sides` | false | Direction fixes |

`web/index.html` has matching `MAX_LIN` and `MAX_ANG` constants; keep them equal to
`max_linear` and `max_angular`.

## Dashboard modes and current hardware status

- **Controller** uses the on-screen joystick, keyboard, or browser gamepad. STOP deselects the active source.
- **Path replay** records the browser's outgoing velocity values and timestamps, locks
  the stick after capture, and replays that time series. It is timed command playback, not
  localization or closed-loop route following.
- **Camera** shows the onboard Pi camera with a WebRTC preview and an HLS fallback.
- **Line follower** reads the two-probe state from the configured RJ25 port (currently 1); **obstacle avoidance** uses
  port 10 range and turns right while the path is blocked. Both stop if their sensor data
  goes stale. Verify readings and motor direction with the Ranger raised before use.
- **Data analytics** ingests the decoded port 9 and port 10 values, with name/value filters
  and a sparkline.
- **Visual SLAM** builds a sparse session map from the onboard camera. See the setup steps below.
- **Power, encoders, temperature/vibration, and guided reinforcement
  learning** are marked coming soon; there is no fake or simulated telemetry.

## Start visual mapping

1. On the Pi install the OpenCV runtime with `sudo apt install python3-opencv python3-numpy`.
   Deploy the updated ROS package and dashboard together.
2. Open **Visual SLAM → Start mapping**. The first subscriber to `/vslam/map`
   opens the shared local RTSP stream. All subscribers see the same mapping session.
3. Move past textured, stationary objects with some sideways translation. To drive,
   return to **Controller → Enable screen joystick**. Mapping continues as you change views.
4. Return to **Visual SLAM** for the top-down camera trajectory, landmark count and
   geometric inliers. If tracking drops, look back at a previously mapped area.
   **Export map** saves the displayed X/Z projection and recent trajectory as JSON.
   Stop mapping or close the page to release your subscription. The final subscriber
   leaving ends the session. A camera disconnect can also start a fresh map.

The node processes grayscale frames at 640×360 up to four times per second. It
initializes from two views, triangulates sparse 3D landmarks and estimates new
camera poses against them with RANSAC PnP. It retains up to 2,400 landmarks and
600 recent positions. The map has arbitrary scale and can drift. Global pose-graph
optimization, metric odometry and restoring an exported map are outside this version.

For calibrated tracking, save a JSON object in `~/.config/mbot-camera-intrinsics.json`
with `K` (nine row-major intrinsic matrix entries for the **1280×720 stream**) and
`D` (OpenCV pinhole distortion coefficients from calibration at that crop and focus).
Start a new session to load it. With no file, the dashboard labels its focal-length
estimate. The mapper publishes status and geometry only and has no motor publisher.

Open **Project architecture** in the dashboard sidebar to explore the components offline.

## Topics

- `/vslam/map` (`std_msgs/String`) carries tracking status, inlier count, the X/Z trajectory
  and a sample of the sparse landmarks as JSON. Subscribing requests a mapping session.

- `/cmd_vel` (`geometry_msgs/Twist`) is the controller mux output consumed by the Ranger
  bridge. The mux selects browser input (`/cmd_vel/web`), autonomy (`/cmd_vel/auto`), or neither via `/control/source` (`web`, `auto`, or `none`).
- `/mbot/connected` (`std_msgs/Bool`) out: true while the Bluetooth link is up.
- `/mbot/line_follower/state` (`std_msgs/UInt8`) returns 0..3 from the two IR probes on
  configured port 9; `/mbot/ultrasonic/distance_cm` (`std_msgs/Float32`) reports range from port 10.
- `/mbot/telemetry` (`std_msgs/String`) emits JSON sensor records for analytics.
- `/autonomy/mode` selects `none`, `line`, or `avoid`; `/autonomy/status` reports the
  active state; `/autonomy/heartbeat` is required to keep autonomous motion armed.
- `/mbot/led/progress` (`std_msgs/UInt8`, 0..12) controls the 12-pixel path progress ring;
  `/mbot/led/blink` flashes the ring on a newly detected obstacle.
- The camera uses local RTSP on port 8554 and reaches the browser through MediaMTX, outside the ROS graph.
- Makeblock documents the Me Line Follower's blue-tag interface for Auriga ports 6–10;
  Ranger factory examples commonly use port 9. Move the currently reported port-1 cable
  to port 9 before using line-follow mode; `line_port` can be overridden if needed.

## Limits, and what to build next

- **No wheel odometry yet.** The bridge now polls the line follower on port 9 and ultrasonic
  sensor on port 10. Physical path length and LED progress are estimates from commanded
  velocity; encoders or a custom Auriga program are needed for measured distance.
- **Bluetooth range** is roughly 10 m, between the onboard Pi and the Ranger. The laptop reaches the Pi over Wi-Fi.
- Only one device can hold the classic connection at a time.

## Tests

```bash
cd src/mbot_ranger_teleop && python3 -m pytest test/
```
These cover packet bytes, wheel mixing, and synthetic camera motion with tracking loss and recovery.

## Licences

`web/roslib.min.js` is roslib 1.4.1 (BSD-2-Clause) and `web/nipplejs.js` is
nipplejs 0.10.2 (MIT), both bundled so the page works without internet.
