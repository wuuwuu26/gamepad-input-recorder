"""Interactive hotspot calibrator (scaled to fit the panel).

Run: python calibrate.py ; open http://127.0.0.1:8766/
Drag the green markers onto the real controls, drag the yellow corner to resize,
then click Save. Coordinates are written to calibrated_coords.txt (in DISPLAY px,
which the tool converts back to the 838x585 source image).
"""
import base64
import http.server
import json
import pathlib
import socketserver
import urllib.parse

SRC_W, SRC_H = 838, 585
SCALE = 0.68                       # display scale so it fits the panel
DW, DH = int(SRC_W * SCALE), int(SRC_H * SCALE)
IMG_B64 = base64.b64encode(pathlib.Path("controller.png").read_bytes()).decode()

# start markers in DISPLAY coords (source coords * SCALE)
ITEMS = [
    ("DU", 292, 282, 34, 24, "U"),
    ("DD", 292, 319, 34, 31, "D"),
    ("DL", 258, 306, 34, 12, "L"),
    ("DR", 326, 306, 36, 12, "R"),
    ("LB", 150, 8, 140, 26, "LB"),
    ("RB", 548, 8, 140, 26, "RB"),
]

HTML = """<!DOCTYPE html><html><head><meta charset="utf-8">
<title>Calibrate hotspots</title><style>
body{background:#0d1117;color:#e6edf3;font-family:system-ui;margin:12px}
h2{font-size:15px;margin:0 0 10px}
#stage{position:relative;width:__DW__px;height:__DH__px}
#stage img{position:absolute;inset:0;width:__DW__px;height:__DH__px}
.mk{position:absolute;border:2px solid #fff;background:rgba(63,185,80,.3);
    cursor:move;display:flex;align-items:center;justify-content:center;
    font:11px monospace;color:#fff;user-select:none}
.mk.sel{border-color:#ffd54f}
.handle{position:absolute;width:10px;height:10px;background:#ffd54f;
        right:-5px;bottom:-5px;cursor:nwse-resize}
#out{white-space:pre-wrap;font:12px monospace;background:#161b22;padding:10px;
     border:1px solid #30363d;margin-top:12px}
button{background:#238636;color:#fff;border:0;padding:8px 14px;border-radius:6px;cursor:pointer}
</style></head><body>
<h2>Drag each marker onto the real control. Yellow corner = resize. Then Save.</h2>
<div id="stage"><img src="data:image/png;base64,__IMG__"><div id="layer"></div></div>
<p><button onclick="save()">Save</button></p>
<div id="out"></div>
<script>
const SC=__SC__, items=__ITEMS__, layer=document.getElementById('layer');
let selected=null, mode=null, ox=0,oy=0,sx=0,sy=0;
items.forEach(it=>{
  const d=document.createElement('div');
  d.className='mk'; d.dataset.id=it[0]; d.textContent=it[5];
  d.style.left=(it[1]*SC)+'px'; d.style.top=(it[2]*SC)+'px';
  d.style.width=(it[3]*SC)+'px'; d.style.height=(it[4]*SC)+'px';
  const h=document.createElement('div'); h.className='handle'; d.appendChild(h);
  layer.appendChild(d);
  d.addEventListener('mousedown',e=>{
    selected=d; mode='move'; ox=e.clientX; oy=e.clientY;
    sx=parseFloat(d.style.left); sy=parseFloat(d.style.top);
    document.querySelectorAll('.mk').forEach(x=>x.classList.remove('sel'));
    d.classList.add('sel'); e.preventDefault(); e.stopPropagation();
  });
  h.addEventListener('mousedown',e=>{
    selected=d; mode='resize'; ox=e.clientX; oy=e.clientY;
    sx=parseFloat(d.style.width); sy=parseFloat(d.style.height);
    e.preventDefault(); e.stopPropagation();
  });
});
window.addEventListener('mousemove',e=>{
  if(!selected||!mode)return; const d=selected;
  if(mode==='move'){
    d.style.left=(sx+e.clientX-ox)+'px'; d.style.top=(sy+e.clientY-oy)+'px';
  } else {
    d.style.width=Math.max(8,sx+e.clientX-ox)+'px';
    d.style.height=Math.max(8,sy+e.clientY-oy)+'px';
  }
});
window.addEventListener('mouseup',()=>{mode=null;});
function save(){
  const lines=[...document.querySelectorAll('.mk')].map(d=>({
    id:d.dataset.id,
    x:parseFloat(d.style.left)/SC, y:parseFloat(d.style.top)/SC,
    w:parseFloat(d.style.width)/SC, h:parseFloat(d.style.height)/SC,
  }));
  const txt=lines.map(o=>o.id+' '+o.x.toFixed(1)+' '+o.y.toFixed(1)+' '+o.w.toFixed(1)+' '+o.h.toFixed(1)).join('\\n');
  document.getElementById('out').textContent=txt;
  fetch('/save?data='+encodeURIComponent(txt));
}
</script></body></html>""".replace("__IMG__", IMG_B64) \
    .replace("__DW__", str(DW)).replace("__DH__", str(DH)) \
    .replace("__SC__, items=__ITEMS__", str(SCALE) + ", items=" + json.dumps(ITEMS))

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/save"):
            data = urllib.parse.unquote(self.path.split("data=", 1)[1])
            pathlib.Path("calibrated_coords.txt").write_text(data, encoding="utf-8")
            print("=== CALIBRATED ===\n" + data, flush=True)
            body, ct = b"saved", "text/plain"
        else:
            body, ct = HTML.encode(), "text/html; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ct)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *a):
        pass

with socketserver.TCPServer(("127.0.0.1", 8766), H) as s:
    print("Calibrator: http://127.0.0.1:8766/", flush=True)
    s.serve_forever()
