"""Polygon shape calibrator.

Drag the control points onto the real outline of each control. The page shows a
live polygon preview, so what you see is exactly what the dashboard will draw.

Run: python shape_calibrate.py   ->  http://127.0.0.1:8767/
Save writes polygon_coords.txt (source-image 838x585 coordinates).
"""
import base64
import http.server
import json
import pathlib
import socketserver
import urllib.parse

SRC_W, SRC_H = 838, 585
SC = 0.68
DW, DH = int(SRC_W * SC), int(SRC_H * SC)
IMG_B64 = base64.b64encode(pathlib.Path("controller.png").read_bytes()).decode()

# Initial polygons (source coords). D-pad = 12-point "+", shoulders = arc bands.
CROSS = [
    (292,280),(326,280),(326,305),(360,305),(360,318),(326,318),
    (326,352),(292,352),(292,318),(258,318),(258,305),(292,305),
]
LB = [(150,36),(165,22),(190,12),(220,6),(255,3),(285,7),(290,20),
      (270,16),(240,14),(210,17),(180,24),(160,36)]
RB = [(548,20),(565,10),(595,5),(630,3),(665,7),(688,22),
      (688,32),(665,18),(630,14),(595,15),(568,20),(552,28)]
SHAPES = [("DPAD", CROSS), ("LB", LB), ("RB", RB)]

HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>Shape calibration</title>
<style>
body{background:#0d1117;color:#e6edf3;font-family:system-ui;margin:12px}
h2{font-size:15px;margin:0 0 6px}
#stage{position:relative;width:__DW__px;height:__DH__px;cursor:crosshair}
#stage img{position:absolute;inset:0;width:__DW__px;height:__DH__px}
svg{position:absolute;inset:0;width:__DW__px;height:__DH__px;overflow:visible}
.pt{fill:#ffd54f;stroke:#111;stroke-width:1;cursor:move}
#bar{margin-top:10px;display:flex;gap:8px;align-items:center}
button{background:#238636;color:#fff;border:0;padding:8px 12px;border-radius:6px;cursor:pointer}
button.alt{background:#30363d}
#out{white-space:pre-wrap;font:12px monospace;background:#161b22;padding:10px;
 border:1px solid #30363d;margin-top:10px}
</style></head><body>
<h2>Drag the yellow points onto the real outline. Live polygon = what the dashboard draws.</h2>
<div id="stage"><img src="data:image/png;base64,__IMG__">
<svg id="svg" viewBox="0 0 __DW__ __DH__"><polygon id="poly" fill="rgba(63,185,80,.3)"
stroke="#3fb950" stroke-width="2"></polygon></svg></div>
<div id="bar"><button id="prev" class="alt" onclick="prevShape()">Prev</button>
<span id="label"></span><button id="next" onclick="nextShape()">Next</button>
<button onclick="save()">Save</button></div>
<div id="out"></div>
<script>
const SC=__SC__, shapes=__SHAPES__;
let cur=0, pts=shapes[0][1].map(p=>[p[0]*SC,p[1]*SC]);
const svg=document.getElementById('svg'), poly=document.getElementById('poly');
const NS='http://www.w3.org/2000/svg';
let handles=[];
function render(){
  document.getElementById('label').textContent=(cur+1)+'/'+shapes.length+'  '+shapes[cur][0];
  poly.setAttribute('points',pts.map(p=>p.join(',')).join(' '));
  [...svg.querySelectorAll('.pt')].forEach(n=>n.remove()); handles=[];
  pts.forEach((p,i)=>{
    const c=document.createElementNS(NS,'circle');
    c.setAttribute('class','pt'); c.setAttribute('cx',p[0]); c.setAttribute('cy',p[1]);
    c.setAttribute('r',5);
    c.addEventListener('mousedown',e=>{
      e.preventDefault(); let active=c;
      const mv=ev=>{const r=svg.getBoundingClientRect();
        pts[i]=[ev.clientX-r.left,ev.clientY-r.top]; render();};
      const up=()=>{window.removeEventListener('mousemove',mv);window.removeEventListener('mouseup',up);};
      window.addEventListener('mousemove',mv);window.addEventListener('mouseup',up);
    });
    svg.appendChild(c); handles.push(c);
  });
}
function store(){shapes[cur][1]=pts.map(p=>[p[0]/SC,p[1]/SC]);}
function nextShape(){store();if(cur<shapes.length-1){cur++;pts=shapes[cur][1].map(p=>[p[0]*SC,p[1]*SC]);render();}}
function prevShape(){store();if(cur>0){cur--;pts=shapes[cur][1].map(p=>[p[0]*SC,p[1]*SC]);render();}}
function save(){
  store();
  const txt=shapes.map(s=>s[0]+': '+s[1].map(p=>p[0].toFixed(1)+','+p[1].toFixed(1)).join(' ')).join('\\n');
  document.getElementById('out').textContent=txt;
  fetch('/save?data='+encodeURIComponent(txt));
}
render();
</script></body></html>""".replace("__IMG__", IMG_B64) \
    .replace("__DW__", str(DW)).replace("__DH__", str(DH)) \
    .replace("__SC__, shapes=__SHAPES__", str(SC) + ", shapes=" + json.dumps(SHAPES))

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/save"):
            data = urllib.parse.unquote(self.path.split("data=", 1)[1])
            pathlib.Path("polygon_coords.txt").write_text(data, encoding="utf-8")
            print("=== POLYGONS ===\n" + data, flush=True)
            body, ct = b"saved", "text/plain"
        else:
            body, ct = HTML.encode(), "text/html; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ct)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *a): pass

with socketserver.TCPServer(("127.0.0.1", 8767), H) as s:
    print("Shape calibrator: http://127.0.0.1:8767/", flush=True)
    s.serve_forever()
