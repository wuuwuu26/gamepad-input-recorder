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
  #pad { width:100%; height:auto; display:block; }
  #pad image { pointer-events:none; }
  #pad.noimg image { opacity:0; }
  /* SVG hotspots: invisible until active */
  #pad .hot { fill:transparent; stroke:transparent; stroke-width:3; transition:none; }
  #pad .hot.on { stroke:var(--c,#3fb950); fill:rgba(63,185,80,.28);
                 filter:drop-shadow(0 0 6px var(--c,#3fb950)); }
  #pad .hot.shoulder.on { fill:rgba(63,185,80,.45); }
  #pad .hot.dpad.on { fill:rgba(63,185,80,.5); stroke:#3fb950; }
  #pad .hot.stick { stroke:rgba(88,166,255,.6); fill:rgba(88,166,255,.05); stroke-width:4; }
  #pad .hot.mini { stroke-width:3; }
  #pad .hot.unsupported { stroke:rgba(139,148,158,.55); stroke-width:2;
                          stroke-dasharray:5 4; fill:rgba(139,148,158,.05); }
  #pad .trig-bg { fill:rgba(255,255,255,.14); }
  #pad .trig-fill.lt { fill:#58a6ff; }
  #pad .trig-fill.rt { fill:#f85149; }
  #pad .note { fill:#8b949e; font-size:13px; text-anchor:middle; }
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
    <svg id="pad" viewBox="0 0 838 585" xmlns="http://www.w3.org/2000/svg">
      <image href="/controller.png" width="838" height="585"
             onerror="this.parentNode.classList.add('noimg')"/>
      <!-- analog triggers: bar above each shoulder -->
      <rect class="trig-bg" x="205" y="4" width="50" height="7" rx="3"/>
      <rect class="trig-fill lt" id="ltFill" x="205" y="4" width="0" height="7" rx="3"/>
      <rect class="trig-bg" x="575" y="4" width="50" height="7" rx="3"/>
      <rect class="trig-fill rt" id="rtFill" x="575" y="4" width="0" height="7" rx="3"/>
      <!-- shoulder buttons: exact edge-detected outlines -->
      <polygon class="hot shoulder" data-k="LB" points="150.0,32.0 160.0,20.0 180.0,12.0 200.0,8.0 225.0,6.0 250.0,7.0 270.0,11.0 286.0,18.0 286.0,26.0 270.0,20.0 250.0,17.0 225.0,16.0 200.0,18.0 180.0,23.0 160.0,30.0 150.0,38.0"/>
      <polygon class="hot shoulder" data-k="RB" points="553.0,18.0 570.0,11.0 590.0,7.0 615.0,6.0 640.0,8.0 660.0,13.0 690.0,26.0 690.0,34.0 660.0,20.0 640.0,16.0 615.0,15.0 590.0,16.0 570.0,20.0 553.0,26.0"/>
      <!-- d-pad: four arms measured from the image -->
      <rect class="hot dpad" data-k="DU" x="288.0" y="277.0" width="34.0" height="39.0" rx="2"/>
      <rect class="hot dpad" data-k="DD" x="288.0" y="316.0" width="34.0" height="41.0" rx="2"/>
      <rect class="hot dpad" data-k="DL" x="250.0" y="305.0" width="38.0" height="17.0" rx="2"/>
      <rect class="hot dpad" data-k="DR" x="322.0" y="305.0" width="38.0" height="17.0" rx="2"/>
      <!-- face buttons (Hough centers) -->
      <circle class="hot btn" data-k="A" cx="634" cy="218" r="31" style="--c:#3fb950"/>
      <circle class="hot btn" data-k="B" cx="691" cy="164" r="30" style="--c:#f85149"/>
      <circle class="hot btn" data-k="X" cx="577" cy="161" r="31" style="--c:#58a6ff"/>
      <circle class="hot btn" data-k="Y" cx="634" cy="106" r="32" style="--c:#d29922"/>
      <!-- sticks (moveable rings) -->
      <g class="stick-holder" id="lsHolder" transform="translate(0,0)">
        <circle class="hot stick" cx="204" cy="163" r="56"/>
      </g>
      <g class="stick-holder" id="rsHolder" transform="translate(0,0)">
        <circle class="hot stick" cx="529" cy="289" r="54"/>
      </g>
      <!-- view / menu -->
      <circle class="hot mini" data-k="BACK" cx="357" cy="159" r="17"/>
      <circle class="hot mini" data-k="START" cx="480" cy="159" r="16"/>
      <!-- unsupported (XInput does not expose these) -->
      <circle class="hot unsupported" cx="417" cy="78" r="34"/>
      <rect class="hot unsupported" x="393" y="195" width="45" height="25" rx="9"/>
      <text class="note" x="300" y="575">Guide / Capture: not exposed by XInputGetState</text>
    </svg>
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
  // SVG hotspots share the image's native coordinate system.
  const MASK={A:0x1000,B:0x2000,X:0x4000,Y:0x8000,DU:0x1,DD:0x2,DL:0x4,DR:0x8,
              LB:0x100,RB:0x200,BACK:0x20,START:0x10,L3:0x40,R3:0x80};
  document.querySelectorAll('#pad [data-k]').forEach(el=>{
    const k=el.getAttribute('data-k');
    el.classList.toggle('on', !!(d.buttons & (MASK[k]||0)));
  });
  // sticks: move the whole ring holder within the stick radius
  const mv=(id,x,y)=>{ const el=$(id); if(el) el.setAttribute('transform',
    `translate(${(x/32768*22).toFixed(1)},${(-y/32768*22).toFixed(1)})`); };
  mv('lsHolder',d.ls_x,d.ls_y); mv('rsHolder',d.rs_x,d.rs_y);
  // analog triggers: fill bar width (native px)
  $('ltFill').setAttribute('width',(d.lt/255*50).toFixed(1));
  $('rtFill').setAttribute('width',(d.rt/255*50).toFixed(1));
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

            def handle(self):
                # Browsers close SSE connections abruptly; stay silent.
                try:
                    super().handle()
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                    pass

        self._Handler = Handler

    def start(self):
        class QuietServer(ThreadingHTTPServer):
            def handle_error(self, request, client_address):
                # Suppress noise when a browser drops an SSE connection.
                pass

        self._httpd = QuietServer((self.host, self.port), self._Handler)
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
