"""Fine-tune the 4 d-pad arms. Drag the yellow corner points; the page draws
each arm with straight sides and a rounded OUTER edge, exactly like the dashboard.

Run: python arm_tune.py  ->  http://127.0.0.1:8768/
Save writes arm_coords.txt (source image 838x585 coords).
"""
import base64, http.server, json, pathlib, socketserver, urllib.parse

SC = 0.68
IMG_B64 = base64.b64encode(pathlib.Path("controller.png").read_bytes()).decode()

# current arm corner points: innerA, outerA, outerB, innerB (+ bulge for the arc)
ARMS = {
    "DU": [[288.2,276.5],[286.8,239.7],[329.4,239.7],[329.4,276.5],[0,-8]],
    "DR": [[329.4,276.5],[367.6,276.5],[367.6,320.6],[327.9,319.1],[8,0]],
    "DD": [[327.9,319.1],[327.9,354.4],[289.7,354.4],[288.2,317.6],[0,8]],
    "DL": [[288.2,317.6],[251.5,317.6],[251.5,276.5],[288.2,276.5],[-8,0]],
}
LABELS = ["innerA","outerA","outerB","innerB","arc"]

HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>Arm tuning</title>
<style>
body{background:#0d1117;color:#e6edf3;font-family:system-ui;margin:12px}
h2{font-size:14px;margin:0 0 6px}
#stage{position:relative;width:570px;height:398px}
#stage img{position:absolute;inset:0;width:570px;height:398px}
svg{position:absolute;inset:0;width:570px;height:398px;overflow:visible}
.pt{fill:#ffd54f;stroke:#111;stroke-width:1;cursor:move}
.bulge{fill:#ff7b72;stroke:#111;stroke-width:1;cursor:move}
#bar{margin-top:8px;display:flex;gap:6px;align-items:center}
button{background:#238636;color:#fff;border:0;padding:7px 12px;border-radius:6px;cursor:pointer}
button.alt{background:#30363d}
#out{white-space:pre-wrap;font:12px monospace;background:#161b22;padding:8px;
 border:1px solid #30363d;margin-top:8px}
</style></head><body>
<h2>Drag yellow points (corners) and the red point (arc bulge). Green = live shape.</h2>
<div id="stage"><img src="data:image/png;base64,__IMG__">
<svg id="svg" viewBox="0 0 570 398"><g id="g"></g></svg></div>
<div id="bar"><button id="prev" class="alt" onclick="prev()">Prev</button>
<span id="label"></span><button onclick="next()">Next</button><button onclick="save()">Save</button></div>
<div id="out"></div>
<script>
const SC=0.68, arms=__ARMS__, labels=__LABELS__;
const NS='http://www.w3.org/2000/svg', g=document.getElementById('g');
let cur='DU', pts=arms[cur].map(p=>[p[0]*SC,p[1]*SC]);
function dstr(p){
  const [ia,oa,ob,ib,bu]=p;
  const mx=(oa[0]+ob[0])/2, my=(oa[1]+ob[1])/2;
  return `M ${ia[0]},${ia[1]} L ${oa[0]},${oa[1]} Q ${mx+bu[0]},${my+bu[1]} ${ob[0]},${ob[1]} L ${ib[0]},${ib[1]} Z`;
}
function render(){
  document.getElementById('label').textContent=cur;
  g.innerHTML='';
  const path=document.createElementNS(NS,'path');
  path.setAttribute('d',dstr(pts)); path.setAttribute('fill','rgba(63,185,80,.45)');
  path.setAttribute('stroke','#3fb950'); path.setAttribute('stroke-width','2');
  g.appendChild(path);
  pts.forEach((p,i)=>{
    const c=document.createElementNS(NS,'circle');
    c.setAttribute('class',i===4?'bulge':'pt');
    c.setAttribute('cx',p[0]); c.setAttribute('cy',p[1]); c.setAttribute('r',5);
    c.addEventListener('mousedown',e=>{
      e.preventDefault();
      const mv=ev=>{const r=document.getElementById('svg').getBoundingClientRect();
        if(i===4){ pts[4]=[(ev.clientX-r.left)-(pts[0][0]+pts[1][0])/2,
                          (ev.clientY-r.top)-(pts[0][1]+pts[1][1])/2]; }
        else pts[i]=[ev.clientX-r.left,ev.clientY-r.top];
        render();};
      const up=()=>{window.removeEventListener('mousemove',mv);window.removeEventListener('mouseup',up);};
      window.addEventListener('mousemove',mv);window.addEventListener('mouseup',up);
    });
    g.appendChild(c);
  });
}
function store(){arms[cur]=pts.map(p=>[p[0]/SC,p[1]/SC]);}
function next(){store();const ks=Object.keys(arms);cur=ks[(ks.indexOf(cur)+1)%ks.length];pts=arms[cur].map(p=>[p[0]*SC,p[1]*SC]);render();}
function prev(){store();const ks=Object.keys(arms);cur=ks[(ks.indexOf(cur)-1+ks.length)%ks.length];pts=arms[cur].map(p=>[p[0]*SC,p[1]*SC]);render();}
function save(){
  store();
  const txt=Object.entries(arms).map(([k,ps])=>k+': '+ps.map(p=>p[0].toFixed(1)+','+p[1].toFixed(1)).join(' ')).join('\\n');
  document.getElementById('out').textContent=txt;
  fetch('/save?data='+encodeURIComponent(txt));
}
render();
</script></body></html>""".replace("__IMG__", IMG_B64) \
    .replace("__ARMS__, labels=__LABELS__", json.dumps(ARMS) + ", labels=" + json.dumps(LABELS))

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/save"):
            data = urllib.parse.unquote(self.path.split("data=", 1)[1])
            pathlib.Path("arm_coords.txt").write_text(data, encoding="utf-8")
            print("=== ARMS ===\n" + data, flush=True)
            body, ct = b"saved", "text/plain"
        else:
            body, ct = HTML.encode(), "text/html; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ct)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *a): pass

with socketserver.TCPServer(("127.0.0.1", 8768), H) as s:
    print("Arm tuner: http://127.0.0.1:8768/", flush=True)
    s.serve_forever()
