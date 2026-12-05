# mbot_ranger_teleop

Drive a Makeblock mBot Ranger from any phone or laptop browser on your WiFi.

```
Browser (any device on the WiFi)
   │  http://<rpi-ip>:8080      page
   │  ws://<rpi-ip>:9090        rosbridge
   │  http://<rpi-ip>:8081      camera MJPEG stream
   ▼
Ubuntu 24.04 ARM64 Raspberry Pi, ROS 2 Jazzy
   rosbridge_server ──► /cmd_vel ──► bridge node ──classic Bluetooth (RFCOMM)──► Ranger (Me Auriga)
   camera_ros ──► /camera/image_raw ──► web_video_server ──► browser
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

The package is architecture-independent Python and should build on a 64-bit Raspberry Pi
running Ubuntu 24.04 ARM64 with ROS 2 Jazzy. The current development environment is
x86_64, so the Pi, Bluetooth adapter, and camera stack have not been tested here. Use a
Pi model supported by Ubuntu 24.04 ARM64; a 32-bit OS or Raspberry Pi OS is not the
documented ROS Jazzy target. Bluetooth classic/RFCOMM must be available and enabled on
the Pi.

The camera is launched through ROS 2 `camera_ros` (libcamera), then streamed from the
`/camera/image_raw` ROS topic by `web_video_server`. This is intended for supported
libcamera Raspberry Pi camera modules. Verify that your specific module and Ubuntu image
expose it through libcamera; the legacy Raspberry Pi camera stack may not work. The page
uses the same host as the web server and camera MJPEG endpoint on port 8081.

```bash
sudo apt update
sudo apt install ros-jazzy-rosbridge-server ros-jazzy-camera-ros \
  ros-jazzy-web-video-server bluez

mkdir -p ~/projects/mbot_ws/src
tar xzf mbot_ranger_teleop.tar.gz -C ~/projects/mbot_ws/src
cd ~/projects/mbot_ws
source /opt/ros/jazzy/setup.bash          # setup.zsh if you use zsh
colcon build --symlink-install
source install/setup.bash
```

No Python packages are needed for the default classic transport. (`bleak` is needed
only for `mbot_scan` and `transport:=ble`.) If you work inside a virtualenv, build with
`python3 -m colcon build --symlink-install`; plain `colcon` records the system Python
in each script's first line, so a venv's packages are not found at run time.

## Continuous deployment to a Raspberry Pi

The GitHub Actions workflow runs the package tests on GitHub-hosted infrastructure,
then deploys on the Pi itself using a self-hosted runner. It copies the package to
`~/mbot_ws/src`, builds from that source directory, and restarts a user-level systemd service on pushes to `main`
that change the package, deployment files, or workflow. You can also start it from the
Actions tab with **Run workflow**.

### Prepare the Pi once

Use the Ubuntu 24.04 ARM64 / ROS 2 Jazzy setup described above. Install `colcon` if
it is not already present, create the workspace, and add the robot address to the
deploy user's environment file:

```bash
sudo apt install python3-colcon-common-extensions
sudo apt install rsync
mkdir -p ~/mbot_ws/src ~/.config/systemd/user
cat > ~/.config/mbot-ranger-teleop.env <<'EOF'
MBOT_ADDRESS=00:1B:10:60:0C:8D
EOF
chmod 600 ~/.config/mbot-ranger-teleop.env
sudo loginctl enable-linger "$USER"
```

Replace the example Bluetooth address with the address paired to your robot. The runner
and user service should run as the same account (`srao` in this setup), so the workflow
can build the workspace and restart the user service without `sudo`.

### Register the Pi as a self-hosted runner

In the GitHub repository, open **Settings → Actions → Runners → New self-hosted runner**.
Choose **Linux** and **ARM64**, then follow the commands GitHub displays on the Pi. During
configuration, add the custom runner label `rpi`. Install the runner as a service for the
same Linux account that owns `~/mbot_ws` and the user-level systemd service. Confirm that
the runner appears online before pushing a deployment commit.

Restrict this runner to this repository and avoid running untrusted pull request code on
it. The deployment workflow only runs for pushes to `main` or a manually started run.
With this setup, GitHub's runner makes an outbound connection, so the Pi does not need a
public IP address and the `RPI_HOST`, `RPI_USER`, `RPI_SSH_KEY`, and `RPI_KNOWN_HOSTS`
secrets are not used.

Useful service commands on the Pi:

```bash
systemctl --user status mbot-ranger-teleop.service
journalctl --user -u mbot-ranger-teleop.service -f
```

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

To run teleoperation without a camera (or before installing the camera packages), use
`ros2 launch mbot_ranger_teleop teleop.launch.py address:=<BT_ADDRESS> camera:=false`.

## Parameters

Launch arguments (`ros2 launch ... max_speed:=100`) or `bridge` node parameters.

| Name | Default | Meaning |
| --- | --- | --- |
| `transport` | rfcomm | `rfcomm` (classic, works) or `ble` |
| `camera` | true | Start the libcamera ROS node and MJPEG server; set false to disable |
| `address` | empty | Robot's classic Bluetooth address. Required for `rfcomm` |
| `channel` | 1 | RFCOMM channel (node parameter only) |
| `max_speed` | 150 | Motor units at full stick, 0 to 255 |
| `max_linear` | 0.5 | m/s that maps to full speed |
| `max_angular` | 2.0 | rad/s that maps to full speed |
| `cmd_timeout` | 0.5 | Seconds without `/cmd_vel` before stopping |
| `invert_left`, `invert_right`, `swap_sides` | false | Direction fixes |

`web/index.html` has matching `MAX_LIN` and `MAX_ANG` constants; keep them equal to
`max_linear` and `max_angular`.

## Topics

- `/cmd_vel` (`geometry_msgs/Twist`) in: `linear.x` forward, `angular.z` counter-clockwise.
  Other ROS tools such as `teleop_twist_keyboard` also work.
- `/mbot/connected` (`std_msgs/Bool`) out: true while the Bluetooth link is up.
- `/camera/image_raw` (`sensor_msgs/Image`) from `camera_ros`; `web_video_server` serves
  the browser feed at `http://<rpi-ip>:8081/stream?topic=/camera/image_raw&type=mjpeg`.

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
