# mBot Ranger setup with the onboard Pi camera

The Pi runs the camera publisher and serves the dashboard. A laptop or phone on the
same Wi-Fi can view the camera and control the Ranger.

```text
Phone / laptop
  HTTP :8080  dashboard
  WebSocket :9090  rosbridge JSON control
  WebRTC :8889  Pi camera preview (HLS fallback :8888)
       |                                  ^
       v                                  |
Raspberry Pi 5 / Ubuntu 24.04 / ROS 2 Jazzy
  rosbridge -> /cmd_vel/web ---\
                                        controller_mux -> /cmd_vel -> Ranger bridge
  autonomy_manager -> /cmd_vel/auto ---/                         |
  CSI -> rpicam-vid -> FFmpeg -> MediaMTX -> browser             RFCOMM ch 1
  Ranger bridge --sensor queries / LED packets------------------> Me Auriga
```

## 1. Commit the project before deployment

From the project root on the development computer, review and push the changes:

```bash
git status --short
git add .github/workflows/deploy.yml deploy src/mbot_ranger_teleop docs
git commit -m "Use the onboard Pi camera for teleop"
git push origin main
```

`git status --short` lists local edits. `git add` stages the workflow, deployment files,
app, and docs. `git commit -m` records them locally. `git push origin main` sends the
commit to GitHub; this workflow has a manual trigger, so that push does not deploy by
itself. Check the staged files first if you have unrelated work.

## 2. Switch an existing Pi to the onboard camera

Keep the working camera packages, your Bluetooth settings, and the registered runner.
Stop your manual `rpicam-vid | ffmpeg` pipeline and standalone `./mediamtx` with Ctrl+C
in their respective terminals before the first deployment. Close any desktop video relay.
The next deploy restarts the teleop service with the project's MediaMTX configuration.

## 3. Check the camera tools

Run these commands as the Pi account that runs teleop.

```bash
command -v rpicam-vid ffmpeg
rpicam-vid --list-cameras
ffmpeg -hide_banner -encoders | grep libx264
```

The first command prints the executable paths. The second should list your CSI sensor.
The last checks that FFmpeg includes the software H.264 encoder used by this pipeline.

## 4. Use your existing MediaMTX binary

```bash
~/mediamtx/mediamtx --version
```

Launch prefers this executable and falls back to `mediamtx` on PATH. On a fresh Pi, extract
the Linux ARM64 MediaMTX v1.22.1 standalone release to `~/mediamtx/`. The teleop launch
passes its installed `config/mediamtx.yml` explicitly. [MediaMTX installation](https://mediamtx.org/docs/kickoff/install)

The first request for `cam` starts this pipeline on the Pi:

```bash
rpicam-vid -n -t 0 --width 1280 --height 720 --framerate 25 --codec yuv420 -o - | \
  ffmpeg -nostdin -hide_banner -nostats -f rawvideo -pixel_format yuv420p \
    -video_size 1280x720 -framerate 25 -i pipe:0 \
    -c:v libx264 -preset ultrafast -tune zerolatency -g 25 \
    -f rtsp -rtsp_transport tcp rtsp://127.0.0.1:8554/cam
```

- `-n` disables the local preview. `-t 0` keeps capturing until the pipeline stops.
  Width, height and framerate set the capture dimensions and cadence.
- `--codec yuv420 -o -` sends raw YUV420 frames to standard output. The pipe passes
  those bytes to FFmpeg on the Pi. Only encoded video crosses Wi-Fi.
- Raw frames carry no header. `-f rawvideo`, `-pixel_format yuv420p`,
  `-video_size 1280x720` and `-framerate 25` tell FFmpeg how to interpret
  `-i pipe:0`, its standard input.
- `-nostdin` disables interactive keyboard commands. `-hide_banner -nostats`
  suppress the startup banner and periodic progress lines in the service journal.
- `-c:v libx264` encodes H.264 in software. `-preset ultrafast` limits encoding work,
  `-tune zerolatency` reduces encoder buffering, and `-g 25` caps the keyframe interval
  at 25 frames (one second at this frame rate).
- `-f rtsp -rtsp_transport tcp` publishes to MediaMTX over TCP on the Pi's loopback
  interface. The browser connects to the Pi's LAN address to read WebRTC or HLS.

## 5. Configure teleop on a fresh Pi

```bash
sudo apt update
sudo apt install ros-jazzy-rosbridge-server bluez python3-colcon-common-extensions rsync ffmpeg python3-opencv python3-numpy
mkdir -p "$HOME/mbot_ws/src" "$HOME/.config/systemd/user"
nano "$HOME/.config/mbot-ranger-teleop.env"
```

Set `MBOT_ADDRESS=00:1B:10:60:0C:8D` for this Ranger, or substitute the address you
paired. On an existing installation, keep that value. The camera needs no IP setting.

```bash
chmod 600 "$HOME/.config/mbot-ranger-teleop.env"
sudo loginctl enable-linger "$USER"
```

The file permissions restrict access to your account. Lingering lets its service manager
keep running after logout.

## 6. Manual-only GitHub deployment

In **Repository Settings -> Actions -> Runners -> New self-hosted runner**, select Linux
ARM64, use the label `rpi`, and follow GitHub's current setup commands. Run as `srao`; do
not install it as a system service.

For one deployment:

1. On the Pi: `cd ~/actions-runner && ./run.sh`.
2. On GitHub: **Actions -> Deploy to Raspberry Pi -> Run workflow**, choose `main`.
3. Wait for green completion, then Ctrl+C in the runner terminal.

The hosted test job runs first. The Pi job rsyncs the app to `~/mbot_ws/src`, runs
`colcon build --base-paths src`, installs/reloads the user unit, disables boot autostart,
and starts teleop. The runner goes offline when `./run.sh` exits. The workflow uses no SSH
secrets because the Pi runner connects outbound to GitHub.

`--base-paths src` prevents colcon from finding the old nested repository and duplicate
package. `rsync -az --delete` (`-a` archive, `-z` compress, `--delete` mirror the exact app
directory) copies source. `--symlink-install` reduces repeated copy work during builds;
`--packages-select mbot_ranger_teleop` limits the build to this app.

## 7. Start and stop teleop

After the first successful deploy, the dashboard's app service is installed. Start/stop:

```bash
systemctl --user start mbot-ranger-teleop.service
systemctl --user stop mbot-ranger-teleop.service
systemctl --user status mbot-ranger-teleop.service --no-pager
journalctl --user -u mbot-ranger-teleop.service -f
```

`start` launches ROS, MediaMTX, the robot bridge, sensor poller, autonomy manager,
and static dashboard. `stop` closes them. The unit is disabled at boot so
it stays off after reboot until explicitly started or deployed.

## 8. Camera toggle and browser playback

Open `http://<PI_IP>:8080/` and turn on **Onboard camera** in Controller. The WebRTC
viewer at `http://<PI_IP>:8889/cam/` requests the stream. All viewers share the encoder.
MediaMTX stops the capture pipeline three seconds after its last reader disconnects.
Close separate HLS tabs too. The HLS muxer can hold a reader for ten seconds after its
last request. [MediaMTX on-demand settings](https://mediamtx.org/docs/references/configuration-file)

On the trusted LAN, the dashboard uses TCP 8080, rosbridge uses TCP 9090, WebRTC uses
TCP 8889 for signaling and UDP 8189 for media, and HLS uses TCP 8888. Try
`http://<PI_IP>:8888/cam/` if WebRTC fails. Test the same publisher locally with
`ffprobe -v error -rtsp_transport tcp -show_streams rtsp://127.0.0.1:8554/cam`.
Look for H.264 at 1280x720. If it fails, check the teleop journal for a port conflict,
a missing executable, camera permissions or a camera already in use.

## 9. Sensor modes and LED ring

The bridge polls two request/reply sensors, alternating at 10 total requests per second:
line follower port 9 and ultrasonic port 10 (about 5 reads/second each). Makeblock's
request layouts are used by `python-for-mbot`; replies carry an extension ID, data type,
payload, and CR/LF terminator. [Reference request packets](https://github.com/xeecos/python-for-mbot/blob/master/lib/mBot.py)

Line follower state values are 0..3: 0 both probes on black, 1 left black/right white,
2 left white/right black, 3 both white/line lost. [Makeblock line follower states](https://support.makeblock.com/hc/en-us/articles/16579569534999-About-Me-Line-Follower)
Ultrasonic returns centimeters; the Ranger module range is documented as 3..400 cm.
[Makeblock ultrasonic module](https://support.makeblock.com/hc/en-us/articles/12403423469463-About-Me-Ultrasonic-Sensor-for-mBot-Ranger)

Hardware compatibility note: Makeblock documents the line follower's blue-tag dual-digital
connector for Auriga ports 6–10, and Ranger factory examples commonly use port 9. The app
defaults to port 9. Move the currently reported port-1 cable to port 9 before using
line-follow mode; other compatible ports can be selected with `line_port:=N`.

The line follower drives straight on state 0, corrects left/right on 1/2, and stops on 3
or stale readings. Obstacle mode drives ahead above its threshold (default 25 cm), turns
right while an obstacle is within range, and stops on stale/invalid readings. Both modes
require testing on a stand before floor use.

The bridge also implements onboard RGB ring commands. The Auriga ring has 12 pixels;
firmware protocol indices are 0..11. [Auriga ring reference](https://github.com/xeecos/python-for-mbot/blob/master/lib/mBot.py)
During path replay, LED progress is an estimate from commanded distance (there is no wheel
odometry); each LED represents one twelfth of the estimated route. Each newly detected
obstacle triggers one brief amber ring blink.

## 10. Protocol path and future modes

Browser controls travel as a rosbridge JSON WebSocket publish on `/cmd_vel/web`; ROS 2
delivers `geometry_msgs/Twist` to the controller mux; the selected Twist is mixed and
clamped, converted to the 10-byte Makeblock movement frame, then written over Bluetooth
SPP/RFCOMM channel 1. The left signed 16-bit little-endian motor value is negated because
the motor is mirrored. The bridge sends keepalives every 250 ms and forces zero if
`/cmd_vel` is silent for 500 ms.

The Pi sends H.264 camera video through MediaMTX. The Visual SLAM view starts an OpenCV reader and displays sparse landmarks and the camera trajectory. See [mapping setup and calibration](../src/mbot_ranger_teleop/README.md#start-visual-mapping). Guided reinforcement learning and system health sensing are planned features.
