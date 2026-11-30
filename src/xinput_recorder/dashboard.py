"""SSE web dashboard backed only by the Python standard library."""

import json
import queue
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
    <svg id="pad" viewBox="0 0 520 340" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id="body" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="#3a4048"/><stop offset="1" stop-color="#1c2026"/>
        </linearGradient>
        <radialGradient id="grip" cx="50%" cy="30%">
          <stop offset="0" stop-color="#333a43"/><stop offset="1" stop-color="#14181d"/>
        </radialGradient>
        <filter id="glow"><feGaussianBlur stdDeviation="4" result="b"/>
          <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
      </defs>
      <!-- grips + body -->
      <path d="M150 70 C90 70 70 120 66 190 C62 250 78 300 118 306 C150 310 172 276 186 232 L334 232
               C348 276 370 310 402 306 C442 300 458 250 454 190 C450 120 430 70 370 70 Z"
            fill="url(#body)" stroke="#0a0c0f" stroke-width="2"/>
      <path d="M150 70 C110 78 92 130 92 196 C92 250 104 286 130 292 C152 296 168 268 178 228 Z"
            fill="url(#grip)" opacity=".6"/>
      <path d="M370 70 C410 78 428 130 428 196 C428 250 416 286 390 292 C368 296 352 268 342 228 Z"
            fill="url(#grip)" opacity=".6"/>
      <!-- shoulder buttons -->
      <path id="LB" d="M150 70 C120 72 100 86 88 104 L120 116 C132 98 146 90 160 88 Z"
            fill="#2b3138" stroke="#0a0c0f"/>
      <path id="RB" d="M370 70 C400 72 420 86 432 104 L400 116 C388 98 374 90 360 88 Z"
            fill="#2b3138" stroke="#0a0c0f"/>
      <text x="104" y="66" fill="#8b949e" font-size="11">LB</text>
      <text x="404" y="66" fill="#8b949e" font-size="11">RB</text>
      <!-- d-pad (lower-left) -->
      <g id="dpad" fill="#2b3138" stroke="#0a0c0f">
        <path id="DU" d="M132 206 h20 v20 h20 v20 h-20 v20 h-20 v-20 h-20 v-20 h20 z"/>
      </g>
      <!-- face buttons (upper-right diamond) -->
      <g font-family="sans-serif" font-weight="700" font-size="15" text-anchor="middle">
        <circle id="BY" cx="390" cy="132" r="19" fill="#2b3138" stroke="#0a0c0f"/>
        <text id="TY" x="390" y="137" fill="#d29922">Y</text>
        <circle id="BX" cx="425" cy="167" r="19" fill="#2b3138" stroke="#0a0c0f"/>
        <text id="TX" x="425" y="172" fill="#58a6ff">X</text>
        <circle id="BA" cx="390" cy="202" r="19" fill="#2b3138" stroke="#0a0c0f"/>
        <text id="TA" x="390" y="207" fill="#3fb950">A</text>
        <circle id="BB" cx="355" cy="167" r="19" fill="#2b3138" stroke="#0a0c0f"/>
        <text id="TB" x="355" y="172" fill="#f85149">B</text>
      </g>
      <!-- sticks (left upper, right lower) -->
      <g>
        <circle cx="180" cy="150" r="42" fill="#15191e" stroke="#0a0c0f" stroke-width="2"/>
        <circle cx="300" cy="236" r="42" fill="#15191e" stroke="#0a0c0f" stroke-width="2"/>
        <g id="LS"><circle cx="180" cy="150" r="22" fill="#3a424c" stroke="#0a0c0f" stroke-width="2"/>
          <circle cx="180" cy="150" r="9" fill="#22272e"/></g>
        <g id="RS"><circle cx="300" cy="236" r="22" fill="#3a424c" stroke="#0a0c0f" stroke-width="2"/>
          <circle cx="300" cy="236" r="9" fill="#22272e"/></g>
      </g>
      <!-- center buttons -->
      <rect id="BACK" x="212" y="126" width="26" height="14" rx="7" fill="#2b3138"/>
      <rect id="START" x="282" y="126" width="26" height="14" rx="7" fill="#2b3138"/>
      <circle id="XBOX" cx="260" cy="158" r="15" fill="#1b3a24" stroke="#3fb950" stroke-width="1.5"/>
      <text x="260" y="163" fill="#3fb950" font-size="11" text-anchor="middle" font-weight="700">X</text>
      <!-- triggers -->
      <g>
        <rect x="150" y="34" width="70" height="12" rx="6" fill="#2b3138"/>
        <rect id="LTbar" x="150" y="34" width="0" height="12" rx="6" fill="#58a6ff"/>
        <rect x="300" y="34" width="70" height="12" rx="6" fill="#2b3138"/>
        <rect id="RTbar" x="300" y="34" width="0" height="12" rx="6" fill="#f85149"/>
        <text x="185" y="28" fill="#8b949e" font-size="10" text-anchor="middle">LT</text>
        <text x="335" y="28" fill="#8b949e" font-size="10" text-anchor="middle">RT</text>
      </g>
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
  <div class="stat"><div class="k">Connection</div><div class="v" id="s-conn">—</div></div>
</div>
<p class="hint">Recording at 1000 Hz · dashboard rendered at ~30 Hz · data via SSE · no external libraries</p>
<script>
const $=id=>document.getElementById(id);
const cv=$('curve').getContext('2d');
const N=140;
const hist={a:[],lt:[],rt:[],lsx:[],rsx:[]};
const BTN={1:['DU','dpad'],2:['DD','dpad'],4:['DL','dpad'],8:['DR','dpad'],
  16:['START','START'],32:['BACK','BACK'],64:['L3','L3'],128:['R3','R3'],
  256:['LB','LB'],512:['RB','RB'],4096:['BA','A'],8192:['BB','B'],
  16384:['BX','X'],32768:['BY','Y']};
const FACE={BA:'A',BB:'B',BX:'X',BY:'Y'};
let lastCount=0,lastT=performance.now(),rate=0;
function light(id,on,color){
  const el=$(id); if(!el) return;
  if(id in FACE){ el.setAttribute('fill',on?color:'#2b3138');
    el.setAttribute('filter',on?'url(#glow)':''); }
  else if(id==='LB'||id==='RB'||id==='BACK'||id==='START'){
    el.setAttribute('fill',on?'#3fb950':'#2b3138'); }
}
function drawPad(d){
  $('conn').textContent = d.connected?'Controller connected':'Controller disconnected';
  $('s-conn').textContent = d.connected?'OK':'OFFLINE';
  $('s-conn').style.color = d.connected?'#3fb950':'#f85149';
  if(!d.connected) return;
  // sticks
  const lx=180+d.ls_x/32768*22, ly=150-d.ls_y/32768*22;
  const rx=300+d.rs_x/32768*22, ry=236-d.rs_y/32768*22;
  $('LS').setAttribute('transform',`translate(${lx-180},${ly-150})`);
  $('RS').setAttribute('transform',`translate(${rx-300},${ry-236})`);
  // triggers
  $('LTbar').setAttribute('width',70*d.lt/255);
  $('RTbar').setAttribute('width',70*d.rt/255);
  // buttons
  const down=[];
  for(const k in BTN){ if(d.buttons & k){ const [el]=BTN[k]; down.push(el); } }
  const colors={BA:'#3fb950',BB:'#f85149',BX:'#58a6ff',BY:'#d29922'};
  ['BA','BB','BX','BY'].forEach(el=>light(el,down.includes(el),colors[el]));
  ['LB','RB','START','BACK'].forEach(el=>light(el,down.includes(el)));
  // dpad: rebuild highlight by switching fill on the whole dpad paths
  $('DU').setAttribute('fill',down.includes('DU')?'#3fb950':'#2b3138');
  // pressed readout
  const names={1:'↑',2:'↓',4:'←',8:'→',16:'START',32:'BACK',64:'L3',128:'R3',
    256:'LB',512:'RB',4096:'A',8192:'B',16384:'X',32768:'Y'};
  const list=Object.keys(names).filter(k=>d.buttons&k).map(k=>names[k]);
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
const es=new EventSource('/events');
es.onmessage=e=>{
  const d=JSON.parse(e.data);
  drawPad(d);
  hist.a.push(d.buttons&4096?1:-1);
  hist.lt.push(d.lt/255*2-1); hist.rt.push(d.rt/255*2-1);
  hist.lsx.push(d.ls_x/32768); hist.rsx.push(d.rs_x/32768);
  for(const k in hist){ if(hist[k].length>N) hist[k].shift(); }
  drawCurve();
  // real sample-rate from the recorder's own counter
  const now=performance.now();
  if(d.sample_count!=null){
    const dc=d.sample_count-lastCount, dt=(now-lastT)/1000;
    if(dt>0.1){ rate=rate*0.7+(dc/dt)*0.3; lastCount=d.sample_count; lastT=now; }
    $('s-rate').textContent=Math.round(rate)+' Hz';
  }
  $('s-count').textContent=d.sample_count??'—';
};
es.onerror=()=>{ $('live').textContent='RECONNECTING'; $('live').style.color='#f85149'; };
es.onopen=()=>{ $('live').textContent='LIVE'; $('live').style.color='#3fb950'; };
</script></body></html>"""


class DashboardServer:
    """Tiny HTTP server streaming live controller state over SSE."""

    def __init__(self, host="127.0.0.1", port=8765, get_latest=None):
        self.host = host
        self.port = port
        self._get_latest = get_latest
        self._messages: queue.Queue = queue.Queue(maxsize=8)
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
                elif self.path == "/events":
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Cache-Control", "no-cache")
                    self.send_header("Connection", "keep-alive")
                    self.end_headers()
                    try:
                        while not outer._shutdown.is_set():
                            if outer._get_latest is not None:
                                msg = outer._get_latest()
                            else:
                                try:
                                    msg = outer._messages.get(timeout=1.0)
                                except queue.Empty:
                                    self.wfile.write(b": keepalive\n\n")
                                    self.wfile.flush()
                                    continue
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
        try:
            self._messages.put_nowait(msg)
        except queue.Full:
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
