# mBot Ranger: clean AMB82 setup and protocol guide

This guide matches the current source. The Pi CSI camera / `rpicam-vid` path has been
removed. The AMB82 Mini supplies RTSP on port 554; MediaMTX proxies it to browser
WebRTC/HLS only while the dashboard has a viewer.

```text
Phone / laptop
  HTTP :8080  dashboard
  WebSocket :9090  rosbridge JSON control
  WebRTC :8889  AMB82 camera preview (HLS fallback :8888)
       |                                  ^
       v                                  |
Raspberry Pi 5 / Ubuntu 24.04 / ROS 2 Jazzy
  rosbridge -> /cmd_vel/web ---\
  physical joystick -> /cmd_vel/physical -> controller_mux -> /cmd_vel -> Ranger bridge
  autonomy_manager -> /cmd_vel/auto ---/                         |
  MediaMTX --RTSP pull on demand--> AMB82 Mini                    RFCOMM ch 1
  Ranger bridge --sensor queries / LED packets------------------> Me Auriga
```

## 1. Commit the project before cleaning the Pi

From the project root on the development computer, review and push the changes:

```bash
git status --short
git add .github/workflows/deploy.yml deploy src/mbot_ranger_teleop docs
git commit -m "Integrate Ranger sensors and AMB82 RTSP camera"
git push origin main
```

`git status --short` lists local edits. `git add` stages the workflow, deployment files,
app, and docs. `git commit -m` records them locally. `git push origin main` sends the
commit to GitHub; this workflow has a manual trigger, so that push does not deploy by
itself. Check the staged files first if you have unrelated work.

## 2. Remove the old deployment and Raspberry Pi camera stack

The cleanup is intentionally targeted. It removes the previous teleop unit, old runner,
old camera build workspace, and old rpicam PPA/packages. It does not remove your home
directory or the project checkout. Back up any unpushed files first.

### Stop/remove the teleop unit

Run as `srao`:

```bash
systemctl --user disable --now mbot-ranger-teleop.service
rm -f "$HOME/.config/systemd/user/mbot-ranger-teleop.service"
rm -f "$HOME/.config/mbot-ranger-teleop.env"
systemctl --user daemon-reload
systemctl --user reset-failed
```

`systemctl --user` manages this account's unit. `disable` removes its boot link and
`--now` stops it immediately. `rm -f` removes only the named unit/environment files.
`daemon-reload` makes systemd reload unit definitions; `reset-failed` clears old failure
state. If the unit is already absent, continue.

### Unregister/remove the old GitHub Actions runner

In **Repository Settings -> Actions -> Runners**, choose the old Pi runner and use
GitHub's remove instructions to get a temporary removal token. Do not share that token.
From the runner install folder (typically `~/actions-runner`):

```bash
cd "$HOME/actions-runner"
sudo ./svc.sh stop
sudo ./svc.sh uninstall
./config.sh remove --token YOUR_TEMPORARY_REMOVE_TOKEN
```

After GitHub no longer lists the runner, confirm the path before deleting its dedicated
folder:

```bash
pwd
```

It must print `/home/srao/actions-runner`. Then:

```bash
cd "$HOME"
rm -rf -- "$HOME/actions-runner"
```

`rm -rf` recursively deletes that exact runner installation. Do not change its target to
`$HOME`, `/`, or an unverified path. The new runner will be foreground/on-demand, not a
background service.

### Remove the old rpicam path

First check which old packages are present:

```bash
dpkg -l | grep -E 'rpicam-apps-rpi|libcamera-rpi|libpisp-rpi|ros-jazzy-camera-ros|ros-jazzy-web-video-server'
```

If listed, remove only those old camera packages:

```bash
sudo apt remove rpicam-apps-rpi libcamera-rpi libpisp-rpi ros-jazzy-camera-ros ros-jazzy-web-video-server
sudo add-apt-repository --remove ppa:manajev/pi5-camera
sudo apt update
```

If some package names are not installed, omit them from `apt remove`. Removing the PPA
does not uninstall packages by itself; the `apt remove` command handles the installed
camera packages. The AMB82 stream is external and does not use Pi camera drivers.

### Clear former ROS outputs and camera source checkout

```bash
rm -rf -- "$HOME/camera_ws"
rm -rf -- "$HOME/mbot_ws/build" "$HOME/mbot_ws/install" "$HOME/mbot_ws/log"
rm -rf -- "$HOME/mbot_ws/src/mbot_ranger_teleop"
mkdir -p "$HOME/mbot_ws/src"
```

This removes the old `camera_ws`, generated colcon output, and deployed app copy. It does
not remove `~/mbot_ws/Mbot_Ranger_Telemetry`, the nested source clone; inspect its Git
status and only remove it after confirming its work is pushed/backed up. The deploy build
uses `--base-paths src` so the nested clone is not searched.

## 3. Check the AMB82 RTSP endpoint

The AMB82 Mini RTSP example uses port 554; the exact URL can include a stream path or
credentials depending on the firmware sketch. The AMB82 documentation gives
`rtsp://<board-ip>:554` as an example URL. [AMB82 RTSP example](https://ameba-doc-arduino-sdk.readthedocs-hosted.com/en/latest/ameba_pro2/amb82-mini/Example_Guides/Multimedia/AutoDayAndNight.html)

From the laptop, verify the RTSP stream with the URL you already use:

```powershell
ffplay -rtsp_transport tcp -i rtsp://<AMB82_IP>:554
```

`ffplay` is FFmpeg's player. `-rtsp_transport tcp` forces RTSP media over TCP (rather
than UDP); `-i` marks the input URL. Replace `<AMB82_IP>` and add the stream path if the
board firmware requires one. This validates the board-to-client stream before involving
the Pi or dashboard.

The Pi must be on a network that can reach the AMB82 address. `AMB82_RTSP_URL` is read by
systemd and passed to MediaMTX at launch. Do not include credentials in screenshots or
commit them into source control.

## 4. Install MediaMTX on the Pi

Browsers do not play an `rtsp://` URL directly. MediaMTX pulls the RTSP source and offers
WebRTC and HLS pages that browsers can display. [MediaMTX browser readers](https://mediamtx.org/docs/read/web-browsers)
The RTSP source is configured `sourceOnDemand`, so MediaMTX starts pulling only when a
browser reader connects and stops after readers leave. [MediaMTX RTSP source settings](https://mediamtx.org/docs/publish/rtsp-cameras-and-servers)

Install the official standalone ARM64 binary (this guide pins the release checked for
this project):

```bash
cd /tmp
wget https://github.com/bluenviron/mediamtx/releases/download/v1.22.1/mediamtx_v1.22.1_linux_arm64.tar.gz
tar -xzf mediamtx_v1.22.1_linux_arm64.tar.gz
sudo install -m 755 mediamtx /usr/local/bin/mediamtx
mediamtx --version
```

- `cd /tmp` uses temporary storage for the archive.
- `wget URL` downloads the ARM64 Linux release archive.
- `tar -xzf`: `-x` extracts, `-z` handles gzip, `-f` selects the archive file.
- `install -m 755` copies the binary to `/usr/local/bin` and sets owner read/write/execute
  plus group/other read/execute permissions.
- `mediamtx --version` reports the installed build.

The app's `config/mediamtx.yml` sets the path name `amb82`, WebRTC HTTP port 8889, HLS
port 8888, WebRTC media UDP port 8189, TCP RTSP pulling, and on-demand source behavior.
The launch process overrides the path's RTSP source from `AMB82_RTSP_URL`. MediaMTX's
configuration can be overridden using `MTX_...` environment variables. [MediaMTX config](https://mediamtx.org/docs/features/configuration)

## 5. Configure the app and RTSP URL

Install ROS runtime/build tools and the optional ADC driver:

```bash
sudo apt update
sudo apt install ros-jazzy-rosbridge-server bluez python3-colcon-common-extensions python3-spidev rsync
mkdir -p "$HOME/mbot_ws/src" "$HOME/.config/systemd/user"
cat > "$HOME/.config/mbot-ranger-teleop.env" <<'EOF'
MBOT_ADDRESS=00:1B:10:60:0C:8D
AMB82_RTSP_URL=rtsp://192.168.1.60:554
EOF
chmod 600 "$HOME/.config/mbot-ranger-teleop.env"
sudo loginctl enable-linger "$USER"
```

Replace the sample MAC and IP with your paired Ranger address and AMB82 address. `apt
update` refreshes indexes; `apt install` installs ROS rosbridge, BlueZ, colcon, the Python
SPI driver for the optional physical joystick ADC, and rsync for deployments. `mkdir -p`
creates workspace/config directories. The quoted here-document writes the local addresses.
`chmod 600` restricts the file to its owner. `enable-linger` keeps the user's systemd
manager available when logged out; the teleop service itself remains on-demand.

If the AMB82 URL has credentials, put them in the environment file, not the Git repo. If
its RTSP URL requires a path (for example `/live`), include that path in `AMB82_RTSP_URL`.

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

`start` launches ROS, MediaMTX, the robot bridge, sensor poller, autonomy manager, optional
joystick reader, and static dashboard. `stop` closes them. The unit is disabled at boot so
it stays off after reboot until explicitly started or deployed.

## 8. Camera toggle and browser playback

The dashboard toggle loads or removes an iframe. It does not start/stop the AMB82 camera
board itself; it starts/stops a MediaMTX reader. Because MediaMTX is configured for
on-demand source pull, the RTSP connection opens when a reader appears and closes a few
seconds after the last reader leaves. The built-in WebRTC page is
`http://<PI_IP>:8889/amb82`; the HLS fallback is `http://<PI_IP>:8888/amb82`. MediaMTX
documents WebRTC and HLS browser playback at those endpoints. [WebRTC/HLS browser pages](https://mediamtx.org/docs/read/web-browsers)

Open the main UI at `http://<PI_IP>:8080`. On a LAN, allow inbound TCP 8080 (dashboard),
9090 (rosbridge), 8889 (WebRTC signaling), and 8888 (HLS fallback), plus UDP 8189
(WebRTC media). RTSP port 554 is an outbound Pi-to-AMB82 connection. If the WebRTC view
does not connect, try the HLS fallback link. MediaMTX needs a correct LAN ICE candidate
for WebRTC across network boundaries; local Wi-Fi is the target setup.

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

## 10. Physical joystick: analog needs an ADC

Pi 5 GPIO is digital 3.3 V, not analog, and is not 5 V tolerant. [Raspberry Pi GPIO voltage limits](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html)
Use an MCP3008 SPI ADC for Vrx/Vry. Connect joystick power to 3.3 V only if its module
supports it; if it must be powered at 5 V, level-shift both analog axes and the switch
before the ADC. Do not connect the joystick's +5 V signal directly to Pi GPIO or MCP3008.

| Signal | MCP3008 / Pi connection |
| --- | --- |
| Joystick GND | Pi ground and MCP3008 AGND/DGND |
| Joystick VCC | Pi 3V3 only if supported by the joystick module |
| Vrx / Vry | MCP3008 CH0 / CH1 |
| SW | CH2; active-low deadman; 3.3 V pull-up |
| MCP3008 VDD / VREF | Pi 3V3 |
| CLK / DOUT / DIN / CS | GPIO11/SCLK pin 23; GPIO9/MISO pin 21; GPIO10/MOSI pin 19; GPIO8/CE0 pin 24 |

Enable SPI with `dtparam=spi=on` in `/boot/firmware/config.txt` and reboot. The joystick
node publishes `/cmd_vel/physical`; select Pi joystick in the dashboard. Hold SW to drive;
releasing it immediately publishes zero. `/cmd_vel/web`, `/cmd_vel/physical`, and
`/cmd_vel/auto` are arbitrated through one mux before the bridge.

## 11. Protocol path and future modes

Browser controls travel as a rosbridge JSON WebSocket publish on `/cmd_vel/web`; ROS 2
delivers `geometry_msgs/Twist` to the controller mux; the selected Twist is mixed and
clamped, converted to the 10-byte Makeblock movement frame, then written over Bluetooth
SPP/RFCOMM channel 1. The left signed 16-bit little-endian motor value is negated because
the motor is mirrored. The bridge sends keepalives every 250 ms and forces zero if
`/cmd_vel` is silent for 500 ms.

The AMB82 RTSP stream is not played directly by a browser. MediaMTX pulls the RTSP source,
then serves WebRTC/HLS; the dashboard's iframe is a reader. No video transcoding is
configured. VSLAM (ESP32-CAM pose/map), guided reinforcement learning, power monitoring,
encoders, temperature, and vibration remain coming soon. Sensor analytics receives the
real port 9/10 readings; it does not synthesize missing data.
