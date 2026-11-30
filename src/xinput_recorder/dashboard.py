"""SSE web dashboard backed only by the Python standard library."""

import json
import mimetypes
import os
import queue
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .models import Sample


def format_sse(data: dict) -> str:
    return "data: " + json.dumps(data) + "\n\n"


def make_html() -> str:
    return r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>XInput Recorder — Live</title>
<style>
  :root { --bg:#0d1117; --panel:#161b22; --line:#30363d; --txt:#e6edf3;
          --dim:#8b949e; --a:#3fb950; --b:#f85149; --x:#58a6ff; --y:#d29922; }
  * { box-sizing:border-box; }
  body { background:var(--bg); color:var(--txt); margin:0; padding:18px;
         font-family:ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif; }
  header { display:flex; align-items:baseline; gap:14px; margin-bottom:14px; flex-wrap:wrap; }
  h1 { font-size:1.05rem; margin:0; font-weight:600; letter-spacing:.3px; }
  .live { color:var(--a); font-size:.75rem; display:inline-flex; align-items:center; gap:6px; }
  .live::before { content:""; width:8px; height:8px; border-radius:50%; background:var(--a);
                  box-shadow:0 0 8px var(--a); animation:pulse 1.6s infinite; }
  @keyframes pulse { 50% { opacity:.35; } }
  .cards { display:grid; grid-template-columns:minmax(380px,1fr) minmax(380px,1fr); gap:16px; }
  @media(max-width:840px){ .cards { grid-template-columns:1fr; } }
  .card { background:var(--panel); border:1px solid var(--line); border-radius:12px; padding:14px 16px; }
  .card h2 { font-size:.72rem; text-transform:uppercase; letter-spacing:1px;
             color:var(--dim); margin:0 0 10px; font-weight:600; }
  .padwrap { position:relative; width:100%; max-width:560px; margin:0 auto; }
  #padimg, #padfallback { width:100%; height:auto; display:block; border-radius:8px; }
  .overlay { position:absolute; inset:0; pointer-events:none; }
  .holo { position:absolute; transform:translate(-50%,-50%); border-radius:50%;
          transition:none; }
  .holo.btn { width:6.2%; aspect-ratio:1; border-radius:50%;
              border:3px solid transparent; background:transparent; }
  .holo.btn.on { border-color:var(--c); box-shadow:0 0 16px 3px var(--c),
                 inset 0 0 8px var(--c); }
  .holo.stick { width:9.5%; aspect-ratio:1; border:2px solid rgba(88,166,255,.5);
                border-radius:50%; background:rgba(88,166,255,.08); }
  .holo.shoulder { inset:0; width:100%; height:100%; border:none; background:transparent; }
  .holo.shoulder.on { background:rgba(63,185,80,.55); box-shadow:inset 0 0 12px #3fb950; }
  .holo.trig { width:14%; height:2%; border-radius:3px; background:rgba(255,255,255,.12);
               border:1px solid #0a0c0f; }
  .holo.trig i { display:block; height:100%; width:0; border-radius:3px; }
  .holo.mini { width:4.5%; aspect-ratio:1; border:2px solid transparent;
               border-radius:50%; background:transparent; }
  .holo.mini.on { border-color:#3fb950; background:rgba(63,185,80,.5);
                  box-shadow:0 0 10px #3fb950; }
  .holo.unsupported { border:2px dashed rgba(139,148,158,.6);
                      background:rgba(139,148,158,.08); }
  .holo.unsupported.guide { border-radius:50%; }        /* Xbox logo = circle */
  .holo.unsupported.capture { border-radius:22%/40%; }  /* share key = rounded rect */
  /* d-pad: a real cross made of four arms */
  .dpad-wrap { position:absolute; width:10.5%; aspect-ratio:1; transform:translate(-50%,-50%); }
  .holo.dpad-arm { position:absolute; border:2px solid transparent; background:transparent; }
  .holo.dpad-arm.on { background:rgba(63,185,80,.55); border-color:#3fb950;
                      box-shadow:0 0 8px #3fb950; }
  .dpad-arm.up    { left:34%; top:0;   width:32%; height:39%; border-radius:2px 2px 0 0; }
  .dpad-arm.down  { left:34%; top:61%; width:32%; height:39%; border-radius:0 0 2px 2px; }
  .dpad-arm.left  { left:0;   top:34%; width:39%; height:32%; border-radius:2px 0 0 2px; }
  .dpad-arm.right { left:61%; top:34%; width:39%; height:32%; border-radius:0 2px 2px 0; }
  #curve { width:100%; height:210px; display:block; }
  .stats { display:grid; grid-template-columns:repeat(4,1fr); gap:10px; margin-top:14px; }
  .stat { background:var(--panel); border:1px solid var(--line); border-radius:10px;
          padding:10px 12px; }
  .stat .k { font-size:.68rem; color:var(--dim); text-transform:uppercase; letter-spacing:.6px; }
  .stat .v { font-size:1.15rem; font-variant-numeric:tabular-nums; margin-top:3px; }
  .hint { color:var(--dim); font-size:.75rem; margin-top:14px; }
  .legend { display:flex; gap:14px; flex-wrap:wrap; font-size:.72rem; color:var(--dim); margin-top:8px; }
  .legend i { display:inline-block; width:9px; height:9px; border-radius:2px; margin-right:5px; vertical-align:-1px; }
</style></head><body>
<header>
  <h1>XInput Recorder</h1>
  <span class="live" id="live">LIVE</span>
  <span class="hint" id="conn">waiting for controller…</span>
</header>
<div class="cards">
  <div class="card">
    <h2>Controller</h2>
    <div class="padwrap">
      <img id="padimg" src="/controller.png" alt="Xbox controller"
           onerror="this.style.display='none'; document.getElementById('padfallback').style.display='block';">
      <svg id="padfallback" viewBox="0 0 520 340" style="display:none" xmlns="http://www.w3.org/2000/svg">
        <rect width="520" height="340" fill="#161b22"/>
        <text x="260" y="170" fill="#8b949e" font-size="16" text-anchor="middle">Place controller.png in the project folder</text>
      </svg>
      <div id="ov" class="overlay">
        <!-- shoulder buttons + analog triggers -->
        <span class="holo shoulder" data-k="LB" style="clip-path:polygon(17.9% 3.08%, 18.5% 4.62%, 22.43% 1.54%, 27.09% 0.0%, 32.34% 0.17%, 34.37% 2.22%, 35.08% 1.2%, 34.61% 4.27%, 27.21% 5.13%, 19.57% 7.35%)" title="LB"></span>
        <span class="holo shoulder" data-k="RB" style="clip-path:polygon(65.63% 1.03%, 66.11% 1.71%, 67.66% 0.17%, 72.91% 0.0%, 78.04% 1.88%, 82.34% 5.64%, 82.82% 3.76%, 82.34% 6.32%, 81.26% 4.96%, 80.19% 7.18%, 78.64% 7.35%, 72.79% 5.13%, 66.23% 4.44%)" title="RB"></span>
        <span class="holo trig" id="ovLT" style="left:27.4%;top:1.2%;width:12%;height:1.8%" title="LT"><i style="background:#58a6ff"></i></span>
        <span class="holo trig" id="ovRT" style="left:72.5%;top:1.2%;width:12%;height:1.8%" title="RT"><i style="background:#f85149"></i></span>
        <!-- d-pad: four arms forming a cross -->
        <div class="dpad-wrap" style="left:36.3%;top:53.3%">
          <span class="holo dpad-arm up" data-k="DU"></span>
          <span class="holo dpad-arm down" data-k="DD"></span>
          <span class="holo dpad-arm left" data-k="DL"></span>
          <span class="holo dpad-arm right" data-k="DR"></span>
        </div>
        <!-- face buttons -->
        <span class="holo btn" data-k="A" style="left:75.66%;top:37.26%;--c:#3fb950" title="A"></span>
        <span class="holo btn" data-k="B" style="left:82.46%;top:28.03%;--c:#f85149" title="B"></span>
        <span class="holo btn" data-k="X" style="left:68.85%;top:27.52%;--c:#58a6ff" title="X"></span>
        <span class="holo btn" data-k="Y" style="left:75.66%;top:18.12%;--c:#d29922" title="Y"></span>
        <!-- sticks -->
        <span class="holo stick" id="ovLS" style="left:24.34%;top:27.86%" title="Left stick"></span>
        <span class="holo stick" id="ovRS" style="left:63.13%;top:49.40%" title="Right stick"></span>
        <!-- center: view / menu / guide -->
        <span class="holo mini" data-k="BACK" style="left:42.60%;top:27.18%" title="View (Back)"></span>
        <span class="holo mini" data-k="START" style="left:57.28%;top:27.18%" title="Menu (Start)"></span>
        <span class="holo unsupported guide" style="left:49.8%;top:13.3%;width:8.4%;height:14.4%" title="Guide/Xbox key — not exposed by XInputGetState"></span>
        <span class="holo unsupported capture" style="left:49.5%;top:35.4%;width:5.4%;height:4.3%" title="Share/Capture — not exposed by XInputGetState"></span>
      </div>
    </div>
  </div>
  <div class="card">
    <h2>Live signals</h2>
    <canvas id="curve" width="560" height="210"></canvas>
    <div class="legend">
      <span><i style="background:#3fb950"></i>A</span>
      <span><i style="background:#58a6ff"></i>LT</span>
      <span><i style="background:#f85149"></i>RT</span>
      <span><i style="background:#d29922"></i>LS-X</span>
      <span><i style="background:#bc8cff"></i>RS-X</span>
    </div>
  </div>
</div>
<div class="stats">
  <div class="stat"><div class="k">Sample rate</div><div class="v" id="s-rate">— Hz</div></div>
  <div class="stat"><div class="k">Samples</div><div class="v" id="s-count">0</div></div>
  <div class="stat"><div class="k">Pressed</div><div class="v" id="s-btn">—</div></div>
  <div class="stat"><div class="k">Latency</div><div class="v" id="s-lat">— ms</div></div>
  <div class="stat"><div class="k">Connection</div><div class="v" id="s-conn">—</div></div>
</div>
<p class="hint">Recording at 1000 Hz · dashboard @ 240 Hz (TCP_NODELAY) · end-to-end latency shown above · data via SSE · no external libraries</p>
<script>
const $=id=>document.getElementById(id);
const cv=$('curve').getContext('2d');
const N=140;
const hist={a:[],lt:[],rt:[],lsx:[],rsx:[]};
const NAMES={1:'↑',2:'↓',4:'←',8:'→',16:'START',32:'BACK',64:'L3',128:'R3',
  256:'LB',512:'RB',4096:'A',8192:'B',16384:'X',32768:'Y'};
let lastCount=0,lastT=performance.now(),rate=0;
function drawPad(d){
  $('conn').textContent = d.connected?'Controller connected':'Controller disconnected';
  $('s-conn').textContent = d.connected?'OK':'OFFLINE';
  $('s-conn').style.color = d.connected?'#3fb950':'#f85149';
  if(!d.connected) return;
  // face + dpad buttons via overlay hotspots
  const hot = $('ov').querySelectorAll('[data-k]');
  hot.forEach(el=>{
    const k=el.getAttribute('data-k');
    let on=false;
    if(k==='A') on=!!(d.buttons&4096);
    else if(k==='B') on=!!(d.buttons&8192);
    else if(k==='X') on=!!(d.buttons&16384);
    else if(k==='Y') on=!!(d.buttons&32768);
    else if(k==='DU') on=!!(d.buttons&1);
    else if(k==='DD') on=!!(d.buttons&2);
    else if(k==='DL') on=!!(d.buttons&4);
    else if(k==='DR') on=!!(d.buttons&8);
    else if(k==='LB') on=!!(d.buttons&0x100);
    else if(k==='RB') on=!!(d.buttons&0x200);
    else if(k==='BACK') on=!!(d.buttons&0x20);
    else if(k==='START') on=!!(d.buttons&0x10);
    else if(k==='L3') on=!!(d.buttons&0x40);
    else if(k==='R3') on=!!(d.buttons&0x80);
    el.classList.toggle('on', on);
  });
  // sticks: nudge hotspot within a small radius
  const place=(id,bx,by,x,y)=>{
    const el=$(id);
    el.style.left=(bx + x/32768*4.5)+'%';
    el.style.top=(by - y/32768*4.5)+'%';
  };
  place('ovLS',24.2,27.4,d.ls_x,d.ls_y);
  place('ovRS',63.1,48.9,d.rs_x,d.rs_y);
  // triggers: fill bar width
  $('ovLT').querySelector('i').style.width=(d.lt/255*100)+'%';
  $('ovRT').querySelector('i').style.width=(d.rt/255*100)+'%';
  const list=Object.keys(NAMES).filter(k=>d.buttons&k).map(k=>NAMES[k]);
  $('s-btn').textContent=list.length?list.join(' '):'—';
}
function drawCurve(){
  const W=560,H=210; cv.clearRect(0,0,W,H);
  cv.strokeStyle='#30363d'; cv.lineWidth=1;
  for(let i=1;i<4;i++){ cv.beginPath(); cv.moveTo(0,i*H/4); cv.lineTo(W,i*H/4); cv.stroke(); }
  const series=[['a','#3fb950'],['lt','#58a6ff'],['rt','#f85149'],
                ['lsx','#d29922'],['rsx','#bc8cff']];
  series.forEach(([key,color])=>{
    const arr=hist[key]; if(arr.length<2) return;
    cv.strokeStyle=color; cv.lineWidth=1.6; cv.beginPath();
    arr.forEach((v,i)=>{ const x=i/(N-1)*W, y=H-6-(v+1)/2*(H-16);
      i?cv.lineTo(x,y):cv.moveTo(x,y); }); cv.stroke();
  });
}
let latSmoothed=0, pending=null, dirty=false;
const es=new EventSource('/events');
es.onmessage=e=>{
  const d=JSON.parse(e.data);
  // true end-to-end latency: server wall clock -> browser wall clock
  if(d.wall){ const browserNow=performance.timeOrigin+performance.now();
    const lat=Math.max(0,browserNow-d.wall*1000);
    latSmoothed=latSmoothed?latSmoothed*0.85+lat*0.15:lat;
    $('s-lat').textContent=latSmoothed.toFixed(1)+' ms';
    $('s-lat').style.color=latSmoothed>50?'#f85149':(latSmoothed>20?'#d29922':'#3fb950');
  }
  // Just store the newest state; painting happens in rAF, aligned to vsync.
  pending=d; dirty=true;
  if(d.sample_count!=null){
    const now=performance.now();
    const dc=d.sample_count-lastCount, dt=(now-lastT)/1000;
    if(dt>0.1){ rate=rate*0.7+(dc/dt)*0.3; lastCount=d.sample_count; lastT=now; }
    $('s-rate').textContent=Math.round(rate)+' Hz';
  }
  $('s-count').textContent=d.sample_count??'—';
};
// Paint once per display frame (vsync-aligned): no half-frame wasted paint.
function frame(){
  if(dirty && pending){
    const d=pending; pending=null; dirty=false;
    drawPad(d);
    hist.a.push(d.buttons&4096?1:-1);
    hist.lt.push(d.lt/255*2-1); hist.rt.push(d.rt/255*2-1);
    hist.lsx.push(d.ls_x/32768); hist.rsx.push(d.rs_x/32768);
    for(const k in hist){ if(hist[k].length>N) hist[k].shift(); }
    drawCurve();
  }
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
es.onerror=()=>{ $('live').textContent='RECONNECTING'; $('live').style.color='#f85149'; };
es.onopen=()=>{ $('live').textContent='LIVE'; $('live').style.color='#3fb950'; };
</script></body></html>"""


class DashboardServer:
    """Tiny HTTP server streaming live controller state over SSE."""

    def __init__(self, host="127.0.0.1", port=8765, get_latest=None):
        self.host = host
        self.port = port
        self._get_latest = get_latest
        # Latest-value semantics: at 60 Hz a deep queue only adds latency.
        # Keep a single slot so consumers always read the freshest state.
        self._messages: queue.Queue = queue.Queue(maxsize=1)
        self._shutdown = threading.Event()
        self._httpd = None
        self._thread = None
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/":
                    body = make_html().encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                elif self.path == "/controller.png" or self.path.startswith("/img/"):
                    # Serve a locally placed controller image. Auto-discovers any
                    # webp/png/jpg in the work dir so the user can just drop it in.
                    found = None
                    if self.path == "/controller.png":
                        search_dirs = (os.getcwd(),
                                       os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
                        # 1) prefer the exact cut-out we generated
                        for d in search_dirs:
                            cand = os.path.join(d, "controller.png")
                            if os.path.isfile(cand):
                                found = cand
                                break
                        # 2) fall back to any image the user dropped in
                        if found is None:
                            for d in search_dirs:
                                if not os.path.isdir(d):
                                    continue
                                for fn in sorted(os.listdir(d)):
                                    if fn.lower().endswith((".webp", ".png", ".jpg", ".jpeg")):
                                        cand = os.path.join(d, fn)
                                        if os.path.isfile(cand):
                                            found = cand
                                            break
                                if found:
                                    break
                    else:
                        name = os.path.basename(self.path[5:])
                        cand = os.path.join(os.getcwd(), name)
                        if os.path.isfile(cand):
                            found = cand
                    if found is None:
                        self.send_error(404)
                    else:
                        with open(found, "rb") as fh:
                            body = fh.read()
                        ctype = mimetypes.guess_type(found)[0] or "image/png"
                        self.send_response(200)
                        self.send_header("Content-Type", ctype)
                        self.send_header("Content-Length", str(len(body)))
                        self.send_header("Cache-Control", "no-cache")
                        self.end_headers()
                        self.wfile.write(body)
                elif self.path == "/events":
                    # Disable Nagle: at 60 Hz, coalescing packets adds visible lag.
                    try:
                        self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    except OSError:
                        pass
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Cache-Control", "no-cache")
                    self.send_header("Connection", "keep-alive")
                    self.send_header("X-Accel-Buffering", "no")
                    self.end_headers()
                    try:
                        while not outer._shutdown.is_set():
                            if outer._get_latest is not None:
                                msg = outer._get_latest()
                            else:
                                try:
                                    msg = outer._messages.get(timeout=0.2)
                                except queue.Empty:
                                    continue  # no stale keepalive; just wait for fresh data
                            self.wfile.write(format_sse(msg).encode("utf-8"))
                            self.wfile.flush()
                    except (BrokenPipeError, ConnectionResetError, OSError):
                        pass
                else:
                    self.send_error(404)

            def log_message(self, *args):
                pass

        self._Handler = Handler

    def start(self):
        self._httpd = ThreadingHTTPServer((self.host, self.port), self._Handler)
        self._httpd.daemon_threads = True
        self.port = self._httpd.server_address[1]
        self._thread = threading.Thread(target=self._httpd.serve_forever,
                                        daemon=True, name="xinput-dashboard")
        self._thread.start()
        return self

    def put_nowait(self, msg: dict) -> None:
        # Drop any stale value so the SSE reader always sees the newest state.
        try:
            self._messages.get_nowait()
        except queue.Empty:
            pass
        try:
            self._messages.put_nowait(msg)
        except queue.Full:
            pass

    def publish(self, sample: Sample) -> None:
        self.put_nowait({
            "timestamp_us": sample.timestamp_us,
            "buttons": sample.buttons,
            "lt": sample.lt,
            "rt": sample.rt,
            "ls_x": sample.ls_x,
            "ls_y": sample.ls_y,
            "rs_x": sample.rs_x,
            "rs_y": sample.rs_y,
            "connected": sample.connected,
        })

    def stop(self):
        self._shutdown.set()
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)
