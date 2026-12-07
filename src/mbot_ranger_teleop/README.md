# mbot_ranger_teleop

Drive a Makeblock mBot Ranger from any phone or laptop browser on your WiFi.

```
Browser (phone or laptop on the Wi-Fi)
  HTTP :8080 / page
  WebSocket :9090 / rosbridge
  WebRTC :8889 / AMB82 camera preview
  HLS :8888 / camera fallback

Raspberry Pi 5 / Ubuntu 24.04 / ROS 2 Jazzy
  rosbridge -> controller mux -> Ranger bridge -> Bluetooth RFCOMM -> mBot Ranger
  AMB82 Mini RTSP -> MediaMTX on-demand proxy -> WebRTC/HLS -> browser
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

The camera is an external AMB82 Mini. MediaMTX pulls its RTSP stream only while the browser
viewer is open, then serves WebRTC to the dashboard with an HLS fallback. The Raspberry Pi
camera pipeline is not part of this version.

The Pi runtime needs ROS 2 Jazzy, `rosbridge_server`, BlueZ, colcon,
rsync, and the standalone MediaMTX binary. The clean setup and deployment guide below
covers removal of the old Pi camera stack and installation of the AMB82 RTSP proxy.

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

The `AMB82_RTSP_URL` value is read by the teleop launch process. The camera toggle opens
or closes a MediaMTX browser reader; MediaMTX pulls the RTSP source on demand.

## Parameters

### Lower-latency video on a Windows laptop hotspot

When the laptop is both hotspot and viewer, the default Pi relay sends video across
Wi-Fi to the Pi and back to the laptop. To bypass those hops, keep ROS and the
dashboard on the Pi but run the on-demand camera relay on Windows:

1. Download and extract the [MediaMTX Windows standalone binary](https://mediamtx.org/docs/kickoff/install).
   From PowerShell in the project root run the helper below, substituting the actual
   camera RTSP URL (including any path) and the extracted executable location:

   ```powershell
   .\deploy\start-laptop-camera.ps1 -CameraUrl 'rtsp://AMB82_IP:554' -MediaMtx 'C:\Tools\mediamtx\mediamtx.exe'
   ```

2. After deploying this dashboard, open `http://PI_IP:8080/?camera=laptop` **on that laptop**.
   Switch the camera on. The video reader uses the laptop's loopback address while robot
   commands still go to the Pi. Close any old Pi video tabs. Keep this PowerShell window
   open; Ctrl+C stops the laptop relay. The normal dashboard URL still uses the Pi relay
   for phones or when the laptop relay isn't running. Use WebRTC for driving, not HLS.
3. If there is no picture, try `http://127.0.0.1:8889/amb82` directly on Windows.
   If that works but embedding fails, check the browser's local-network access permission.
   If that too is delayed, close it and compare one direct RTSP viewer at a time:
   `ffplay -rtsp_transport tcp -fflags nobuffer -flags low_delay -framedrop rtsp://AMB82_IP:554`.
   Compare steady-state delay by pointing the camera at a stopwatch. If direct RTSP is
   already delayed, try a lower bitrate on the camera itself before changing the Pi.

To investigate remaining
Pi sluggishness, compare `top -b -n 1 -o %CPU | head -20`, `free -h`, and
`vcgencmd get_throttled` with the preview off and then on.

### Launch settings

Launch arguments (`ros2 launch ... max_speed:=100`) or `bridge` node parameters.

| Name | Default | Meaning |
| --- | --- | --- |
| `transport` | rfcomm | `rfcomm` (classic, works) or `ble` |
| `camera_rtsp_url` | `AMB82_RTSP_URL` | AMB82 Mini RTSP source, e.g. `rtsp://192.168.1.60:554` |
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
- **Camera** is the AMB82 RTSP stream proxied to browser WebRTC/HLS by MediaMTX; toggle
  the browser reader in the dashboard to pull/release the upstream stream on demand.
- **Line follower** reads the two-probe state from the configured RJ25 port (currently 1); **obstacle avoidance** uses
  port 10 range and turns right while the path is blocked. Both stop if their sensor data
  goes stale. Verify readings and motor direction with the Ranger raised before use.
- **Data analytics** ingests the decoded port 9 and port 10 values, with name/value filters
  and a sparkline.
- **Power, encoders, temperature/vibration, Visual SLAM, and guided reinforcement
  learning** are marked coming soon; there is no fake or simulated telemetry.

## Topics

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
- Camera: MediaMTX receives `AMB82_RTSP_URL` and serves the browser reader at
  `http://<rpi-ip>:8889/amb82`; HLS fallback is `http://<rpi-ip>:8888/amb82`. Camera data
  is not a ROS topic.
- Makeblock documents the Me Line Follower's blue-tag interface for Auriga ports 6–10;
  Ranger factory examples commonly use port 9. Move the currently reported port-1 cable
  to port 9 before using line-follow mode; `line_port` can be overridden if needed.

## Limits, and what to build next

- **No wheel odometry yet.** The bridge now polls the line follower on port 9 and ultrasonic
  sensor on port 10. Physical path length and LED progress are estimates from commanded
  velocity; encoders or a custom Auriga program are needed for measured distance.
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
