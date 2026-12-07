"""Generate the architecture/operations PowerPoint for the Ranger telemetry project."""

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


OUT = Path(__file__).with_name("Mbot_Ranger_Project_Architecture.pptx")
prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
prs.core_properties.title = "mBot Ranger Telemetry and Control Architecture"
prs.core_properties.subject = "Architecture, features, ROS graph, sensors, LEDs, camera proxy, packets, hardware, and manual CI/CD"
prs.core_properties.author = "Project engineering"
prs.core_properties.keywords = "Raspberry Pi 5, ROS 2 Jazzy, mBot Ranger, RFCOMM, AMB82, MediaMTX"

W, H = 13.333, 7.5
NAVY = "17324D"
BLUE = "315B7D"
INK = "171B20"
MID = "5F6973"
MUTED = "7D8790"
LINE = "DCE1E5"
PANEL = "F4F6F7"
WHITE = "FFFFFF"
PALE_BLUE = "EAF0F5"
PALE_NAVY = "D8E3EC"
PALE_GREY = "F7F8F9"
GREEN = "476C3D"
PALE_GREEN = "EEF4EA"
AMBER = "8A641E"
PALE_AMBER = "F8F2E5"
FONT = "Arial"


def rgb(value):
    return RGBColor.from_string(value)


def add_rect(slide, x, y, w, h, fill=WHITE, line=LINE, radius=True):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(fill)
    shape.line.color.rgb = rgb(line)
    shape.line.width = Pt(0.8)
    return shape


def add_text(slide, x, y, w, h, text, size=14, color=INK, bold=False,
             align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, font=FONT,
             margin=0.04, italic=False):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = Inches(margin)
    tf.margin_right = Inches(margin)
    tf.margin_top = Inches(margin)
    tf.margin_bottom = Inches(margin)
    tf.vertical_anchor = valign
    paragraphs = text.split("\n")
    for idx, para_text in enumerate(paragraphs):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.text = para_text
        p.alignment = align
        p.space_after = Pt(3)
        for run in p.runs:
            run.font.name = font
            run.font.size = Pt(size)
            run.font.bold = bold
            run.font.italic = italic
            run.font.color.rgb = rgb(color)
    return box


def add_line(slide, x1, y1, x2, y2, color=LINE, width=1.2):
    line = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2)
    )
    line.line.color.rgb = rgb(color)
    line.line.width = Pt(width)
    return line


def add_arrow(slide, x, y, w=0.32, h=0.22, color=BLUE, direction="right"):
    shape_name = {
        "right": MSO_SHAPE.RIGHT_ARROW,
        "left": MSO_SHAPE.LEFT_ARROW,
        "down": MSO_SHAPE.DOWN_ARROW,
        "up": MSO_SHAPE.UP_ARROW,
    }[direction]
    shape = slide.shapes.add_shape(shape_name, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(color)
    shape.line.fill.background()
    return shape


def add_pill(slide, x, y, w, label, fill=PALE_BLUE, color=NAVY):
    add_rect(slide, x, y, w, 0.31, fill=fill, line=fill, radius=True)
    add_text(slide, x + 0.04, y + 0.015, w - 0.08, 0.27, label, 8.5, color, True,
             PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE, margin=0)


def base_slide(section, title, subtitle=None):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = rgb(WHITE)
    add_rect(slide, 0, 0, W, 0.12, fill=NAVY, line=NAVY, radius=False)
    add_text(slide, 0.58, 0.34, 8.5, 0.22, section.upper(), 8.5, BLUE, True, margin=0)
    add_text(slide, 0.58, 0.62, 12.0, 0.46, title, 24, INK, True, margin=0)
    if subtitle:
        add_text(slide, 0.6, 1.15, 12.0, 0.38, subtitle, 10.5, MID, margin=0)
    add_line(slide, 0.58, 7.06, 12.75, 7.06, LINE, 0.7)
    add_text(slide, 0.6, 7.12, 7.5, 0.18, "MBOT RANGER  /  SYSTEM ARCHITECTURE", 7.5, MUTED, True, margin=0)
    add_text(slide, 12.2, 7.1, 0.55, 0.2, f"{len(prs.slides):02d}", 8, MUTED, True,
             PP_ALIGN.RIGHT, margin=0)
    return slide


def card(slide, x, y, w, h, title, body=None, eyebrow=None, fill=WHITE):
    add_rect(slide, x, y, w, h, fill=fill)
    top = y + 0.18
    if eyebrow:
        add_text(slide, x + 0.18, top, w - 0.36, 0.18, eyebrow.upper(), 8, BLUE, True, margin=0)
        top += 0.27
    add_text(slide, x + 0.18, top, w - 0.36, 0.28, title, 13, INK, True, margin=0)
    if body:
        add_text(slide, x + 0.18, top + 0.36, w - 0.36, h - (top - y) - 0.45,
                 body, 9.5, MID, margin=0)


def add_bullets(slide, x, y, w, h, items, size=11, color=INK, gap=7):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.03)
    tf.margin_bottom = Inches(0.02)
    for idx, item in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.text = chr(8226) + "  " + item
        p.space_after = Pt(gap)
        p.level = 0
        for r in p.runs:
            r.font.name = FONT
            r.font.size = Pt(size)
            r.font.color.rgb = rgb(color)
    return box


def box_label(slide, x, y, w, h, title, detail, fill=PALE_GREY, border=LINE,
              title_color=INK, detail_color=MID, title_size=10.5, detail_size=8.5):
    add_rect(slide, x, y, w, h, fill=fill, line=border)
    add_text(slide, x + 0.09, y + 0.08, w - 0.18, 0.25, title, title_size,
             title_color, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE, margin=0)
    add_text(slide, x + 0.10, y + 0.39, w - 0.20, h - 0.45, detail, detail_size,
             detail_color, False, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE, margin=0.01)


# 1 - cover
s = prs.slides.add_slide(prs.slide_layouts[6])
s.background.fill.solid(); s.background.fill.fore_color.rgb = rgb(WHITE)
add_rect(s, 0, 0, 0.24, H, NAVY, NAVY, radius=False)
add_text(s, 0.9, 0.75, 8, 0.25, "ENGINEERING OVERVIEW  /  DECEMBER 2026", 9, BLUE, True, margin=0)
add_text(s, 0.9, 1.6, 10.9, 1.45, "mBot Ranger\nTelemetry & Control", 34, INK, True, margin=0)
add_text(s, 0.94, 3.45, 8.7, 0.78,
         "Raspberry Pi 5  |  ROS 2 Jazzy  |  Browser teleoperation  |  RFCOMM", 15, MID, margin=0)
add_rect(s, 0.92, 4.7, 11.35, 1.55, fill=PALE_GREY, line=LINE)
add_text(s, 1.18, 4.97, 10.7, 0.72,
         "A compact control stack with on-demand AMB82 video, sensor-driven Ranger modes, onboard LED feedback, and manual deployment.",
         16, NAVY, True, margin=0.02, valign=MSO_ANCHOR.MIDDLE)
add_text(s, 0.94, 6.75, 10, 0.25, "PROJECT ARCHITECTURE  /  FEATURE FLOWS  /  ROS 2  /  DEPLOYMENT", 8, MUTED, True, margin=0)

# 2 - complete architecture
s = base_slide("01 / Architecture", "One robot, four connected paths", "Browser traffic terminates on the Pi. AMB82 RTSP is proxied to browser formats; control and sensors use ROS 2.")
# container regions
add_rect(s, 0.58, 1.72, 2.15, 4.82, fill=PALE_GREY, line=LINE)
add_text(s, 0.78, 1.9, 1.8, 0.25, "CLIENT", 9, BLUE, True, margin=0)
box_label(s, 0.82, 2.35, 1.68, 1.0, "Dashboard", "HTTP :8080\nController / modes", fill=WHITE)
box_label(s, 0.82, 3.75, 1.68, 1.0, "Browser link", "WebSocket :9090\nrosbridge JSON", fill=WHITE)
box_label(s, 0.82, 5.15, 1.68, 1.0, "Camera view", "WebRTC :8889\nHLS fallback :8888", fill=WHITE)

add_rect(s, 3.02, 1.72, 7.25, 4.82, fill="F7F9FA", line=LINE)
add_text(s, 3.28, 1.9, 6.7, 0.25, "RASPBERRY PI 5  /  UBUNTU 24.04  /  ROS 2 JAZZY", 9, BLUE, True, margin=0)
box_label(s, 3.34, 2.35, 1.75, 1.0, "rosbridge", "9090 WebSocket\nJSON to ROS", fill=WHITE)
box_label(s, 5.48, 2.35, 1.85, 1.0, "Controller mux", "/cmd_vel/web\n/physical -> /cmd_vel", fill=PALE_BLUE)
box_label(s, 7.72, 2.35, 2.05, 1.0, "Ranger bridge", "Twist -> motor mix\nRFCOMM channel 1", fill=WHITE)
add_arrow(s, 5.12, 2.72); add_arrow(s, 7.37, 2.72); add_arrow(s, 10.33, 2.72)
box_label(s, 3.34, 4.12, 1.75, 1.05, "AMB82 Mini", "RTSP source\nport 554", fill=PALE_GREEN)
box_label(s, 5.48, 4.12, 1.85, 1.05, "MediaMTX", "RTSP pull on demand\npath: amb82", fill=WHITE)
box_label(s, 7.72, 4.12, 2.05, 1.05, "Browser outputs", "WebRTC :8889\nHLS :8888", fill=WHITE)
add_arrow(s, 5.12, 4.5); add_arrow(s, 7.37, 4.5); add_arrow(s, 5.02, 5.68, direction="left")
add_text(s, 3.34, 5.65, 6.3, 0.5, "Sensors: ports 9 / 10 -> telemetry; MCP3008 -> physical joystick; Auriga 12-pixel LED ring", 9.0, MID, True, PP_ALIGN.CENTER, margin=0)

add_rect(s, 10.58, 1.72, 2.17, 4.82, fill=PALE_GREY, line=LINE)
add_text(s, 10.82, 1.9, 1.7, 0.25, "HARDWARE", 9, BLUE, True, margin=0)
box_label(s, 10.84, 2.7, 1.65, 1.1, "mBot Ranger", "Me Auriga\nFactory firmware", fill=WHITE)
add_text(s, 10.83, 4.18, 1.68, 1.25, "Ports 9 / 10\nIR + ultrasonic\n12-pixel LED ring\nAMB82 camera", 8.8, MID, False, PP_ALIGN.CENTER, margin=0.03)
add_text(s, 0.67, 6.66, 12, 0.22, "LAN: 8080, 9090, 8888, 8889/TCP and 8189/UDP. Pi pulls AMB82 RTSP at :554.", 8.5, MUTED, False, margin=0)

# 3 - capability status
s = base_slide("02 / Feature map", "What is live now, and what is staged", "IR and ultrasonic readings now come from the Ranger factory protocol; system health and VSLAM remain roadmap work.")
card(s, 0.62, 1.72, 5.93, 4.85, "Available now", "", "RUNNABLE", fill=PALE_GREY)
add_bullets(s, 0.9, 2.35, 5.35, 3.8, [
    "Screen joystick, keyboard, and browser gamepad control through the source mux.",
    "On-demand AMB82 WebRTC/HLS camera preview through MediaMTX.",
    "Timed capture and replay of outgoing Twist commands; joystick locks after capture.",
    "Optional physical joystick support through an MCP3008 ADC and deadman switch.",
    "P9 line following, P10 always-right avoidance, and LED-ring feedback.",
    "Manual-only GitHub Actions deployment to an on-demand Pi runner.",
], 11, INK, 12)
card(s, 6.78, 1.72, 5.93, 4.85, "Coming soon", "", "ROADMAP", fill=PALE_AMBER)
add_bullets(s, 7.06, 2.35, 5.35, 3.8, [
    "Battery / power delivery and motor encoders for measured odometry.",
    "Temperature and vibration sensors for system health.",
    "ESP32-CAM VSLAM and guided reinforcement learning are roadmap items.",
], 11, INK, 12)
add_text(s, 0.72, 6.68, 12, 0.2, "Path distance and LED coverage are estimates from commanded velocity; no wheel encoder odometry is available.", 8.5, MUTED, margin=0)

# 4 - manual control
s = base_slide("03 / Feature flow", "Manual control: browser input to motor frame", "One selected source reaches the bridge. A stale or deselected source becomes zero velocity.")
steps = [(0.65,"01","Input","Stick / keys\n0..100%"),(3.0,"02","WebSocket","rosbridge JSON\nTwist fields"),(5.35,"03","Mux","web / physical\nsource selection"),(7.7,"04","Mixer","linear +/- angular\nscale + clamp"),(10.05,"05","RFCOMM","10-byte frame\nchannel 1")]
for x,n,t,d in steps:
    add_rect(s,x,2.0,1.95,1.25,fill=PALE_GREY if n!="03" else PALE_BLUE,line=LINE)
    add_text(s,x+0.12,2.15,0.4,0.25,n,9,BLUE,True,margin=0)
    add_text(s,x+0.12,2.45,1.7,0.24,t,12,INK,True,margin=0)
    add_text(s,x+0.12,2.78,1.7,0.4,d,8.5,MID,margin=0)
    if n!="05": add_arrow(s,x+2.03,2.5,w=.23,h=.18)
add_rect(s,0.65,3.78,5.8,2.18,fill=WHITE,line=LINE)
add_text(s,0.9,4.0,5.3,.25,"MOTOR MIX",9,BLUE,True,margin=0)
add_text(s,0.9,4.38,5.2,.68,"L = linear - angular\nR = linear + angular",18,INK,True,margin=0)
add_text(s,0.9,5.27,5.1,.45,"Clamp to max speed; preserve L/R ratio; apply configured inversion.",9.5,MID,margin=0)
add_rect(s,6.8,3.78,5.85,2.18,fill=PALE_BLUE,line=PALE_BLUE)
add_text(s,7.05,4.0,5.3,.25,"EXAMPLE: +150 / +150",9,BLUE,True,margin=0)
add_text(s,7.05,4.4,5.2,.5,"FF 55 07 00 02 05 6A FF 96 00",16,NAVY,True,margin=0)
add_text(s,7.05,5.16,5.15,.52,"Left is negated on wire because the motor is mirrored. Signed 16-bit little-endian values.",9.5,MID,margin=0)
add_text(s,.72,6.4,12,.36,"Safety: mux timeout 350 ms; bridge timeout 500 ms; motor keepalive 250 ms. Stop is always available.",9,AMBER,True,margin=0)

# 5 - capture/replay
s = base_slide("04 / Feature flow", "Path capture is timed command replay", "It repeats the command sequence; it does not estimate position or correct for wheel slip.")
for x,n,title,body in [
    (.7,"1","Start capture","Select the web source. Begin storing outgoing linear.x, angular.z, and elapsed time."),
    (3.85,"2","Drive the route","The browser records each Twist update at its actual relative timestamp."),
    (7.0,"3","Stop capture","Append zero, deselect the source, lock the joystick, and display the command timeline."),
    (10.15,"4","Replay","Publish the recorded values at the captured relative times; stop at the final zero.")]:
    add_rect(s,x,2.0,2.55,2.0,fill=PALE_GREY if n!="3" else PALE_BLUE,line=LINE)
    add_pill(s,x+.18,2.2,.42,n,PALE_NAVY,NAVY)
    add_text(s,x+.18,2.75,2.15,.28,title,12,INK,True,margin=0)
    add_text(s,x+.18,3.12,2.15,.7,body,9,MID,margin=0)
    if n!="4": add_arrow(s,x+2.7,2.84,w=.25,h=.18)
add_rect(s,.7,4.45,11.95,1.55,fill=WHITE,line=LINE)
add_text(s,.95,4.66,3,.23,"SAMPLE TIMELINE",8.5,BLUE,True,margin=0)
add_line(s,1.05,5.32,12.2,5.32,color=LINE,width=2)
for x,label in [(1.3,"t=0.00  zero"),(3.7,"t=0.10  forward"),(6.4,"t=0.20  turn"),(9.4,"t=0.40  forward"),(11.6,"t=0.70  stop")]:
    add_rect(s,x,5.2,.12,.24,fill=NAVY,line=NAVY,radius=False)
    add_text(s,x-.45,5.58,1.55,.24,label,7.5,MID,False,PP_ALIGN.CENTER,margin=0)
add_text(s,.78,6.35,11.6,.32,"Capture is browser-local, limited to five minutes, and lost on refresh. Replay is safest with the robot raised.",9,AMBER,True,margin=0)

# 6 - camera
s = base_slide("05 / Feature flow", "Camera: RTSP to browser on demand", "AMB82 remains the RTSP source; MediaMTX exposes browser-compatible WebRTC and HLS without transcoding.")
box_label(s,.7,2.0,2.25,1.3,"Dashboard toggle","open / close\nreader iframe",fill=PALE_BLUE)
box_label(s,3.65,2.0,2.35,1.3,"MediaMTX","sourceOnDemand\nRTSP client",fill=PALE_GREY)
box_label(s,6.7,2.0,2.35,1.3,"AMB82 Mini","RTSP source\nport 554",fill=PALE_GREEN)
box_label(s,9.8,2.0,2.75,1.3,"Browser reader","WebRTC :8889\nHLS :8888 fallback",fill=PALE_GREY)
add_arrow(s,3.06,2.52);add_arrow(s,6.1,2.52,direction="left");add_arrow(s,9.2,2.52)
add_text(s,3.82,3.55,2.0,.45,"rtsp://AMB82:554\nconfigured by env",8.5,BLUE,True,PP_ALIGN.CENTER,margin=0)
add_text(s,9.92,3.55,2.5,.45,"http://PI:8889/amb82\nHLS on :8888",8.5,BLUE,True,PP_ALIGN.CENTER,margin=0)
add_line(s,4.82,3.3,4.82,3.5,color=BLUE);add_line(s,11.15,3.3,11.15,3.5,color=BLUE)
add_rect(s,.7,4.35,5.65,1.35,fill=PALE_GREY,line=LINE)
add_text(s,.95,4.58,5.15,.22,"WHY MEDIAMTX",8.5,BLUE,True,margin=0)
add_text(s,.95,4.92,5.1,.52,"Web browsers cannot play RTSP directly. MediaMTX remuxes the source to WebRTC/HLS and pulls it only while a reader is attached.",9.5,INK,margin=0)
add_rect(s,6.7,4.35,5.85,1.35,fill=PALE_AMBER,line=PALE_AMBER)
add_text(s,6.95,4.58,5.3,.22,"NO PI CAMERA PIPELINE",8.5,AMBER,True,margin=0)
add_text(s,6.95,4.92,5.3,.52,"The Pi no longer starts rpicam-vid, camera_ros, or web_video_server. Toggle-off removes the browser reader; MediaMTX closes the upstream pull after its idle delay.",9.5,INK,margin=0)
add_text(s,.75,6.25,12,.35,"WebRTC is low latency; HLS is the browser fallback. The ESP32-CAM VSLAM feature remains separate and future work.",9,MID,margin=0)

# 7 - ROS graph
s = base_slide("06 / ROS 2", "ROS graph: topics arbitrate commands", "Jazzy nodes run locally on the Pi; rosbridge is the browser gateway.")
ros_nodes=[(.7,2.0,2.2,1.15,"rosbridge_websocket","WebSocket :9090"),(3.35,2.0,2.25,1.15,"controller_mux","select source + timeout"),(6.15,2.0,2.15,1.15,"bridge","Twist -> motor bytes"),(9.1,2.0,2.5,1.15,"RFCOMM link","BlueZ channel 1")]
for x,y,w,h,t,d in ros_nodes: box_label(s,x,y,w,h,t,d,fill=PALE_BLUE if t=="controller_mux" else WHITE)
for x in [2.98,5.64,8.35]: add_arrow(s,x,2.48,w=.3,h=.18)
box_label(s,.7,4.05,2.2,.92,"Web UI","/cmd_vel/web",fill=PALE_GREY)
box_label(s,3.35,4.05,2.25,.92,"Mux selection","/control/source",fill=PALE_GREY)
box_label(s,6.15,4.05,2.15,.92,"Selected output","/cmd_vel",fill=PALE_GREY)
box_label(s,9.1,4.05,2.5,.92,"Robot link state","/mbot/connected",fill=PALE_GREY)
add_text(s,.88,5.35,11.5,.98,"Sensors: /mbot/line_follower/state (UInt8), /mbot/ultrasonic/distance_cm (Float32), /mbot/telemetry (String JSON)\nLED control: /mbot/led/progress (UInt8 0..12), /mbot/led/blink (Bool)\nAutonomy: /autonomy/mode + /autonomy/heartbeat -> /cmd_vel/auto",9.5,INK,margin=0)
add_text(s,.78,6.48,11.9,.3,"AMB82 video is proxied by MediaMTX, not represented as a ROS image topic.",8.5,BLUE,True,margin=0)

# 8 - hardware joystick
s = base_slide("07 / Hardware", "The five-wire joystick needs an ADC", "Pi 5 GPIO is digital-only and 3.3 V. The analog X/Y wipers must never be wired directly to GPIO.")
box_label(s,.65,2.0,2.35,1.45,"Joystick","GND  VCC\nVRx  VRy  SW",fill=PALE_GREY)
box_label(s,3.65,2.0,2.55,1.45,"MCP3008 ADC","10-bit SPI\nCH0 / CH1 / CH2",fill=PALE_BLUE)
box_label(s,6.9,2.0,2.55,1.45,"Pi SPI0","SCLK / MISO\nMOSI / CE0",fill=PALE_GREY)
box_label(s,10.15,2.0,2.45,1.45,"ROS joystick node","50 Hz Twist\nSW = deadman",fill=PALE_GREEN)
add_arrow(s,3.05,2.63);add_arrow(s,6.35,2.63);add_arrow(s,9.6,2.63)
add_text(s,.8,3.85,5.7,1.8,"MCP3008 -> Pi physical pins\nVDD/VREF -> 3V3 (pin 1)\nAGND/DGND -> GND (pin 6)\nCLK -> GPIO11 / pin 23\nDOUT -> GPIO9 / pin 21\nDIN -> GPIO10 / pin 19\nCS -> GPIO8 / CE0 / pin 24",9.5,INK,margin=0)
add_text(s,6.9,3.85,5.5,1.8,"Joystick signal mapping\nGND -> common ground\nVrx -> MCP3008 CH0\nVry -> MCP3008 CH1\nSW -> CH2; active-low deadman\nVCC -> 3V3 only if module supports it\nIf it must run at 5V: level-shift outputs",9.5,INK,margin=0)
add_rect(s,.75,6.0,11.8,.55,fill=PALE_AMBER,line=PALE_AMBER)
add_text(s,.95,6.14,11.4,.24,"Do not feed 5V into Pi GPIO or MCP3008 inputs. Add MCP3008; direct connection of the five wires is not supported.",9,AMBER,True,PP_ALIGN.CENTER,margin=0)

# 9 - analytics / sensor readiness
s = base_slide("08 / Telemetry", "Real sensor values, honest health status", "IR/ultrasonic are read from the Auriga protocol; unavailable health sensors remain clearly marked.")
for x,title,value,desc in [(.7,"Ultrasonic / P10","LIVE","Distance in cm"),(3.85,"IR line / P9","LIVE","State 0..3"),(7.0,"Power / encoders","COMING SOON","No health hardware"),(10.15,"Temperature / vibration","COMING SOON","No telemetry source")]:
    box_label(s,x,2.0,2.5,1.35,title,value+"\n"+desc,fill=PALE_GREEN if value=="LIVE" else PALE_GREY,title_color=GREEN if value=="LIVE" else MID)
add_rect(s,.7,3.8,11.95,1.8,fill=WHITE,line=LINE)
add_text(s,.95,4.02,5.4,.24,"ANALYTICS INGEST CONTRACT",8.5,BLUE,True,margin=0)
add_text(s,.95,4.38,10.9,.72,"ROS topic: /mbot/telemetry (std_msgs/String)\nJSON example: {name, value, unit, timestamp}; dashboard filters by sensor name and numeric threshold, then draws a sparkline.",10,INK,margin=0)
add_text(s,.78,6.15,11.8,.4,"Line following and always-right avoidance are sensor-gated; stale data forces zero command. Analytics filters real samples only.",9,AMBER,True,margin=0)

# 10 - CI/CD
s = base_slide("09 / Delivery", "CI runs in GitHub; deployment runs on demand on the Pi", "No always-on runner: the Pi runner is launched interactively only for a manual workflow dispatch.")
box_label(s,.65,2.0,2.3,1.25,"Developer","commit + push\nmain branch",fill=PALE_GREY)
box_label(s,3.55,2.0,2.5,1.25,"GitHub-hosted test","checkout -> pytest\nubuntu-latest",fill=PALE_BLUE)
box_label(s,6.7,2.0,2.5,1.25,"Manual gate","Actions tab\nRun workflow",fill=PALE_GREY)
box_label(s,9.85,2.0,2.7,1.25,"Pi self-hosted runner","Linux / ARM64 / rpi\n./run.sh on demand",fill=PALE_GREEN)
add_arrow(s,3.0,2.55);add_arrow(s,6.12,2.55);add_arrow(s,9.3,2.55)
add_rect(s,1.0,4.1,11.25,1.35,fill=PALE_GREY,line=LINE)
add_text(s,1.28,4.33,10.7,.22,"DEPLOY JOB",8.5,BLUE,True,margin=0)
add_text(s,1.28,4.7,10.65,.48,"checkout -> rsync package -> colcon build --base-paths src -> install user unit -> start teleop (disabled at boot)",11,INK,True,margin=0)
add_text(s,.78,5.9,12,.5,"Runner lifecycle: start runner -> dispatch workflow -> wait for green -> Ctrl+C. SSH secrets are unused because the Pi runner connects outbound.",9,INK,margin=0)

# 11 - service operations
s = base_slide("10 / Operations", "Bring-up and shutdown", "Keep the application service and GitHub runner separate; stop whichever workload is not needed.")
card(s,.7,1.85,5.85,3.95,"Teleop service",None,"USER SYSTEMD")
add_bullets(s,.95,2.55,5.25,2.75,[
    "Start: systemctl --user start mbot-ranger-teleop.service",
    "Stop: systemctl --user stop mbot-ranger-teleop.service",
    "Logs: journalctl --user -u mbot-ranger-teleop.service -f",
    "Starts on deployment; disabled at boot to keep idle Pi light.",
],10,INK,10)
card(s,6.8,1.85,5.85,3.95,"GitHub runner",None,"FOREGROUND ONLY")
add_bullets(s,7.05,2.55,5.25,2.75,[
    "cd ~/actions-runner && ./run.sh",
    "Then select Actions -> Deploy to Raspberry Pi -> Run workflow.",
    "Wait for completion; Ctrl+C takes runner offline.",
    "Do not install ./svc.sh as a persistent system service.",
],10,INK,10)
add_rect(s,.75,6.05,11.8,.48,fill=PALE_AMBER,line=PALE_AMBER)
add_text(s,.95,6.17,11.35,.2,"For motion tests, raise the Ranger. Browser controls are unauthenticated on the trusted LAN.",8.8,AMBER,True,PP_ALIGN.CENTER,margin=0)

# 12 - packet view
s = base_slide("11 / Packet detail", "Application data from UI event to motor frame", "Transport layers may segment or coalesce bytes; these are application-level boundaries.")
add_rect(s,.65,1.8,5.9,2.15,fill=PALE_GREY,line=LINE)
add_text(s,.9,2.03,5.3,.22,"ROS MESSAGE",8.5,BLUE,True,margin=0)
add_text(s,.9,2.4,5.25,.72,"Twist.linear.x = forward m/s\nTwist.angular.z = turn rad/s",12,INK,True,margin=0)
add_text(s,.9,3.32,5.1,.38,"Mix -> clamp -> scale -> polarity correction",9,MID,margin=0)
add_rect(s,6.8,1.8,5.85,2.15,fill=PALE_BLUE,line=PALE_BLUE)
add_text(s,7.05,2.03,5.3,.22,"RFCOMM PAYLOAD / 10 BYTES",8.5,BLUE,True,margin=0)
add_text(s,7.05,2.48,5.2,.42,"FF 55 07 00 02 05 6A FF 96 00",14,NAVY,True,margin=0)
add_text(s,7.05,3.13,5.1,.48,"Prefix + signed little-endian left/right values; left is negated.",9,MID,margin=0)
add_text(s,.8,4.45,11.5,.55,"Browser -> WebSocket frame (masked JSON) -> rosbridge -> ROS 2 /cmd_vel/web -> mux -> /cmd_vel -> bridge -> Bluetooth RFCOMM -> Ranger firmware.",10,INK,True,PP_ALIGN.CENTER,margin=0)
add_text(s,.8,5.23,11.5,.66,"The browser-to-Pi WebSocket and camera HTTP streams use TCP. TCP is a byte stream, not one packet per ROS message or JPEG frame. RFCOMM also streams bytes over Bluetooth L2CAP/ACL; the OS handles radio packet segmentation.",9,MID,False,PP_ALIGN.CENTER,margin=0)
add_text(s,.8,6.15,11.5,.4,"Camera path is separate: AMB82 RTSP -> MediaMTX sourceOnDemand -> browser WebRTC; HLS provides a fallback.",9,BLUE,True,PP_ALIGN.CENTER,margin=0)

# 13 - sensors and LEDs
s = base_slide("12 / Auriga protocol", "Sensor requests and ring LED commands", "Factory-firmware extension requests return typed replies; the bridge correlates them by extension ID.")
add_rect(s,.65,1.82,5.9,2.0,fill=PALE_BLUE,line=PALE_BLUE)
add_text(s,.9,2.04,5.3,.22,"REQUEST EXAMPLES",8.5,BLUE,True,margin=0)
add_text(s,.9,2.42,5.2,.66,"Line P9: FF 55 04 ID 01 11 09\nUltrasonic P10: FF 55 04 ID 01 01 0A",12,NAVY,True,margin=0)
add_text(s,.9,3.22,5.1,.4,"Alternate requests at 10 total queries/s; each sensor is sampled about 5 Hz.",8.5,MID,margin=0)
add_rect(s,6.8,1.82,5.85,2.0,fill=PALE_GREY,line=LINE)
add_text(s,7.05,2.04,5.3,.22,"REPLY SHAPE",8.5,BLUE,True,margin=0)
add_text(s,7.05,2.42,5.2,.46,"FF 55 ID TYPE PAYLOAD 0D 0A",13,NAVY,True,margin=0)
add_text(s,7.05,3.0,5.1,.56,"Parser handles byte, little-endian float32, signed int16, string, and float64 reply types. Line value is 0..3; range is centimeters.",8.5,MID,margin=0)
add_rect(s,.65,4.12,5.9,1.72,fill=PALE_GREEN,line=PALE_GREEN)
add_text(s,.9,4.34,5.3,.22,"RGB LED PACKET",8.5,GREEN,True,margin=0)
add_text(s,.9,4.72,5.2,.42,"FF 55 09 00 02 08 07 02 IDX R G B",12,NAVY,True,margin=0)
add_text(s,.9,5.2,5.2,.38,"IDX is 0..11; RGB channels are bytes. Port 07 / slot 02 selects the onboard ring.",8.5,MID,margin=0)
add_rect(s,6.8,4.12,5.85,1.72,fill=PALE_AMBER,line=PALE_AMBER)
add_text(s,7.05,4.34,5.3,.22,"LED BEHAVIOR",8.5,AMBER,True,margin=0)
add_text(s,7.05,4.72,5.1,.58,"Replay fills one LED per 1/12 estimated command-distance segment. Each new obstacle event flashes the full ring amber once.",9.5,INK,margin=0)
add_text(s,.8,6.22,11.5,.35,"Port note: Move the user's current line-sensor cable from P1 to compatible blue-tag P9; Ranger factory examples use P9. Verify replies before motion.",8.5,MUTED,margin=0)

# 14 - roadmap
s = base_slide("13 / Roadmap", "Next integrations", "The current modes work from available port sensors; these outcomes need additional data or hardware.")
roadmap=[
    ("01","Measured odometry","Add encoder feedback for physical route length and closed-loop replay correction."),
    ("02","System health","Battery/power delivery, motor encoders, temperature, vibration, and watchdog telemetry."),
    ("03","ESP32-CAM VSLAM","Camera calibration, pose estimation, localization, and map persistence."),
    ("04","Guided learning","Record a human demonstration, train/evaluate a policy, and replay with safety limits."),
]
for i,(n,t,d) in enumerate(roadmap):
    col=i%2;row=i//2;x=.7+col*6.1;y=1.82+row*1.52
    add_rect(s,x,y,5.78,1.2,fill=PALE_GREY if i<2 else WHITE,line=LINE)
    add_text(s,x+.18,y+.18,.45,.22,n,9,BLUE,True,margin=0)
    add_text(s,x+.72,y+.16,4.8,.24,t,11,INK,True,margin=0)
    add_text(s,x+.72,y+.5,4.8,.5,d,8.5,MID,margin=0)

# 15 - references
s = base_slide("Appendix / References", "Implementation references", "Source-aligned facts used in this architecture deck.")
refs=[
    "Project source: launch, bridge_node.py, protocol.py, sensor parser, autonomy_manager.py, controller_mux.py, MediaMTX config.",
    "Project docs: docs/PI5_CLEAN_SETUP_DEEP_DIVE.md and src/mbot_ranger_teleop/README.md.",
    "Raspberry Pi GPIO voltage guidance: https://www.raspberrypi.com/documentation/computers/raspberry-pi.html",
    "Makeblock sensor references: support.makeblock.com Me Line Follower and Me Ultrasonic guides.",
    "AMB82 RTSP example: Ameba Arduino documentation; default RTSP port 554.",
    "MediaMTX WebRTC/HLS browser reader and RTSP source-on-demand documentation: mediamtx.org/docs.",
]
add_bullets(s,.78,1.9,11.8,4.55,refs,10,INK,13)

prs.save(OUT)
print(f"Wrote {OUT} ({len(prs.slides)} slides)")
