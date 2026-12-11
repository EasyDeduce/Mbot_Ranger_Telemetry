function initMapping(ros) {
  const get = id => document.getElementById(id);
  const topic = new ROSLIB.Topic({
    ros, name: "/vslam/map", messageType: "std_msgs/String", queue_length: 1
  });
  const toggle = get("map-toggle");
  const status = get("map-status");
  const canvas = get("map-canvas");
  let active = false;
  let snapshot = null;
  let watchdog;
  function draw() {
    const ctx = canvas.getContext("2d");
    const {width, height} = canvas;
    ctx.clearRect(0, 0, width, height);
    if (!snapshot?.path?.length) return;
    const {path, points} = snapshot;
    // Fit the route. Distant landmarks should never shrink the route to a dot.
    const xs = path.map(p => p[0]), zs = path.map(p => p[1]);
    const left = Math.min(...xs), right = Math.max(...xs);
    const near = Math.min(...zs), far = Math.max(...zs);
    const scale = Math.min((width-48)/Math.max(3,right-left), (height-48)/Math.max(3,far-near));
    const x = p => width/2 + (p[0]-(left+right)/2)*scale;
    const y = p => height/2 - (p[1]-(near+far)/2)*scale;
    ctx.fillStyle = "#89918a";
    for (const p of points) ctx.fillRect(x(p),y(p),3,3);
    ctx.beginPath();
    path.forEach((p,i) => i ? ctx.lineTo(x(p),y(p)) : ctx.moveTo(x(p),y(p)));
    ctx.strokeStyle = "#26332a"; ctx.lineWidth = 2.5; ctx.stroke();
    const pos = path[path.length-1];
    ctx.beginPath(); ctx.arc(x(pos),y(pos),6,0,2*Math.PI);
    ctx.fillStyle = "#719618"; ctx.fill();
  }
  function expectUpdate() {
    clearTimeout(watchdog);
    watchdog = setTimeout(() => {status.textContent = "Waiting for mapper · check the Pi service journal";}, 16000);
  }
  function receive(msg) {
    if (!active) return;
    const data = JSON.parse(msg.data);
    expectUpdate();
    status.textContent = data.status;
    if (!data.path) return;
    snapshot = data;
    get("map-stats").textContent = data.landmarks + " landmarks · " + data.inliers +
      " inliers · " + (data.calibrated ? "Calibrated" : "Estimated intrinsics");
    get("map-save").disabled = !data.path.length;
    if (get("view-vslam").classList.contains("active") && !document.hidden) draw();
  }
  function stop() {
    if (active) topic.unsubscribe(receive);
    active = false;
    clearTimeout(watchdog);
    toggle.textContent = "Start mapping";
    status.textContent = "Stopped";
  }
  toggle.disabled = !ros.isConnected;
  ros.on("connection", () => {toggle.disabled = false;});
  ros.on("close", () => {stop(); toggle.disabled = true;});
  toggle.onclick = () => {
    if (active) {stop(); return;}
    active = true;
    snapshot = null;
    draw();
    get("map-save").disabled = true;
    get("map-stats").textContent = "";
    toggle.textContent = "Stop mapping";
    status.textContent = "Waiting for onboard camera";
    topic.subscribe(receive);
    expectUpdate();
  };
  get("map-save").onclick = () => {
    if (!snapshot) return;
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([JSON.stringify(snapshot)], {type:"application/json"}));
    link.download = "ranger-camera-map.json"; link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
  window.addEventListener("pagehide", stop);
  return draw;
}
