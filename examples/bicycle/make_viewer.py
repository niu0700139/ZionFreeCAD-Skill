# -*- coding: utf-8 -*-
"""Build an interactive shaded-3D viewer (HTML5 canvas) from bicycle_mesh.json."""
import os, json

OUT = os.environ.get("OMNIFC_OUT") or os.path.dirname(os.path.abspath(__file__))
mesh = json.load(open(os.path.join(OUT, "bicycle_mesh.json"), encoding="utf-8"))

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Bicycle 3D — FreeCAD 参数化模型</title>
<style>
  *{margin:0;padding:0;box-sizing:border-box}
  html,body{width:100%;height:100%;overflow:hidden;background:#f4f6f8}
  body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
       color:#1b2128;-webkit-font-smoothing:antialiased}
  #c{display:block;width:100%;height:100%;cursor:grab;touch-action:none}
  #c.drag{cursor:grabbing}
  .hud{position:fixed;pointer-events:none;user-select:none}
  #tl{left:30px;top:26px}
  #tl h1{font-size:17px;font-weight:650;letter-spacing:.2px}
  #tl h1 span{font-weight:400;color:#8b95a1;font-size:12px;margin-left:9px;letter-spacing:0}
  #tl p{margin-top:8px;font-size:12px;color:#9aa3ad;line-height:1.7}
  #tr{right:30px;top:26px;text-align:right;font-size:11.5px;color:#8b95a1;line-height:1.85}
  #tr b{color:#3d464f;font-weight:600}
  #bl{left:30px;bottom:24px;font-size:11px;color:#a3abb4;letter-spacing:.3px}
  .sep{display:inline-block;width:14px;height:1px;background:#d7dde3;vertical-align:middle;margin:0 8px}
</style>
</head>
<body>
<canvas id="c"></canvas>
<script>window.onerror=function(m,s,l,c,e){var d=document.getElementById('bl');if(d)d.textContent='ERR: '+m+' @'+l+':'+c;};</script>
<div class="hud" id="tl">
  <h1>Bicycle 3D<span>FreeCAD 1.1.4 参数化模型</span></h1>
  <p>拖拽旋转 · 滚轮缩放 · 双击复位</p>
</div>
<div class="hud" id="tr">
  <div>轴距 <b>1020 mm</b><span class="sep"></span>轮径 <b>700C</b></div>
  <div>座高 <b>556 mm</b><span class="sep"></span>头管角 <b>73°</b></div>
  <div>拖曳距 <b>45 mm</b><span class="sep"></span>整车 <b>195 实体</b></div>
</div>
<div class="hud" id="bl">shaded mesh · __TRIS__ triangles</div>
<script>
const MESH = __DATA__;

// ---------- flatten into typed arrays ----------
let verts = [], faces = [], fcol = [];
{
  let base = 0;
  for (const p of MESH.parts) {
    const v = p.v;
    for (let i = 0; i < v.length; i++) verts.push(v[i]);
    const f = p.f;
    for (let i = 0; i < f.length; i += 3) {
      faces.push(f[i] + base, f[i + 1] + base, f[i + 2] + base);
      fcol.push(p.c);
    }
    base += v.length / 3;
  }
}
const V = new Float32Array(verts);
const F = new Int32Array(faces);
const FC = new Uint8Array(fcol);
const NV = V.length / 3, NF = F.length / 3;

const PAL = MESH.palette.map(h => [parseInt(h.slice(1,3),16), parseInt(h.slice(3,5),16), parseInt(h.slice(5,7),16)]);
const LIGHT = (() => { const v=[-0.40,-0.55,-0.73], n=Math.hypot(...v); return v.map(x=>x/n); })();
const FILL  = (() => { const v=[0.62,0.40,-0.42], n=Math.hypot(...v); return v.map(x=>x/n); })();

// ---------- camera state ----------
const DEF = { yaw: 2.72, pitch: 0.20, zoom: 1.0 };
let yaw = DEF.yaw, pitch = DEF.pitch, zoom = DEF.zoom;
let spin = 0.055;           // auto-rotate speed (rad/s)
let autoSpin = true;
try {
  const q = new URLSearchParams(location.hash.slice(1));
  if (q.has('yaw')) yaw = parseFloat(q.get('yaw'));
  if (q.has('pitch')) pitch = parseFloat(q.get('pitch'));
  if (q.has('zoom')) zoom = parseFloat(q.get('zoom'));
  if (q.has('spin')) { spin = parseFloat(q.get('spin')); autoSpin = spin > 0; }
} catch (e) {}

// model bounds
let bx0=1e9,bx1=-1e9,by0=1e9,by1=-1e9,bz0=1e9,bz1=-1e9;
for (let i=0;i<NV;i++){const x=V[3*i],y=V[3*i+1],z=V[3*i+2];
  if(x<bx0)bx0=x; if(x>bx1)bx1=x; if(y<by0)by0=y; if(y>by1)by1=y; if(z<bz0)bz0=z; if(z>bz1)bz1=z;}
const CX=(bx0+bx1)/2, CY=(by0+by1)/2, CZ=(bz0+bz1)/2;
const SPAN=Math.max(bx1-bx0, (by1-by0)*2.2, bz1-bz0);

const cv = document.getElementById('c'), ctx = cv.getContext('2d');
let W=0,H=0,DPR=1;
function resize(){
  DPR = Math.min(window.devicePixelRatio||1, 2);
  W = cv.clientWidth; H = cv.clientHeight;
  cv.width = Math.round(W*DPR); cv.height = Math.round(H*DPR);
  ctx.setTransform(DPR,0,0,DPR,0,0);
}
window.addEventListener('resize', resize);

// ---------- per-frame scratch ----------
const PX = new Float32Array(NV), PY = new Float32Array(NV), PZ = new Float32Array(NV);
const order = new Int32Array(NF), depth = new Float32Array(NF);
const shadeArr = new Float32Array(NF);

function project(){
  const cyw=Math.cos(yaw), syw=Math.sin(yaw), cp=Math.cos(pitch), sp=Math.sin(pitch);
  const s = Math.min(W/(SPAN*1.06), H/(SPAN*0.74)) * zoom;
  const ox = W/2, oy = H/2 + SPAN*0.03*s;
  for (let i=0;i<NV;i++){
    const x=V[3*i]-CX, y=V[3*i+1]-CY, z=V[3*i+2]-CZ;
    const X1 = x*cyw - y*syw, Y1 = x*syw + y*cyw;
    const Y2 = Y1*cp - z*sp, Z2 = Y1*sp + z*cp;
    PX[i] = -X1*s + ox;
    PY[i] = -Z2*s + oy;
    PZ[i] = Y2;
  }
  return s;
}

function drawShadow(s){
  const cyw=Math.cos(yaw), syw=Math.sin(yaw), cp=Math.cos(pitch), sp=Math.sin(pitch);
  for (const ax of [0,1020]){
    for (const pair of [[330,0.055],[280,0.07],[230,0.085]]){
      const rr=pair[0], al=pair[1];
      ctx.beginPath();
      for (let k=0;k<=48;k++){
        const a=k/48*Math.PI*2;
        const x=ax+rr*Math.cos(a)-CX, y=rr*Math.sin(a)-CY, z=-CZ;
        const X1=x*cyw-y*syw, Y1=x*syw+y*cyw;
        const Y2=Y1*cp-z*sp, Z2=Y1*sp+z*cp;
        const px=-X1*s+W/2, py=-Z2*s+H/2+SPAN*0.03*s;
        if(k) ctx.lineTo(px,py); else ctx.moveTo(px,py);
      }
      ctx.closePath();
      ctx.fillStyle='rgba(96,110,128,'+al+')'; ctx.fill();
    }
  }
}

function draw(){
  const s = project();
  const g = ctx.createLinearGradient(0,0,0,H);
  g.addColorStop(0,'#fbfcfd'); g.addColorStop(1,'#e6ecf1');
  ctx.fillStyle=g; ctx.fillRect(0,0,W,H);

  drawShadow(s);

  let n=0;
  for (let f=0; f<NF; f++){
    const a=F[3*f], b=F[3*f+1], c=F[3*f+2];
    const ux=PX[b]-PX[a], uy=PY[b]-PY[a], uz=PZ[b]-PZ[a];
    const vx=PX[c]-PX[a], vy=PY[c]-PY[a], vz=PZ[c]-PZ[a];
    const nx = uy*vz-uz*vy, ny = uz*vx-ux*vz, nz = ux*vy-uy*vx;
    const l = Math.sqrt(nx*nx+ny*ny+nz*nz);
    if (l < 1e-9) continue;
    if (nz > 0) continue;                       // backface: +depth is away
    const d = (nx*LIGHT[0] + ny*LIGHT[1] + nz*LIGHT[2])/l;
    const d2 = (nx*FILL[0] + ny*FILL[1] + nz*FILL[2])/l;
    shadeArr[f] = 0.36 + 0.60*(d>0?d:0) + 0.22*(d2>0?d2:0);
    depth[f] = (PZ[a]+PZ[b]+PZ[c])/3;
    order[n++] = f;
  }
  const arr = Array.prototype.slice.call(order.subarray(0,n));
  arr.sort((i,j)=>depth[j]-depth[i]);

  ctx.lineWidth = 0.8;
  ctx.lineJoin = 'round';
  for (let k=0;k<arr.length;k++){
    const f = arr[k];
    const a=F[3*f], b=F[3*f+1], c=F[3*f+2];
    const col = PAL[FC[f]];
    const sh = shadeArr[f];
    const cs = 'rgb('+((col[0]*sh)|0)+','+((col[1]*sh)|0)+','+((col[2]*sh)|0)+')';
    ctx.fillStyle = cs; ctx.strokeStyle = cs;
    ctx.beginPath();
    ctx.moveTo(PX[a],PY[a]); ctx.lineTo(PX[b],PY[b]); ctx.lineTo(PX[c],PY[c]);
    ctx.closePath(); ctx.fill(); ctx.stroke();
  }
}

// ---------- interaction ----------
let dragging=false, lx=0, ly=0, vYaw=0, vPitch=0, last=performance.now();
cv.addEventListener('pointerdown', e=>{dragging=true; lx=e.clientX; ly=e.clientY; cv.classList.add('drag'); autoSpin=false; cv.setPointerCapture(e.pointerId);});
cv.addEventListener('pointermove', e=>{
  if(!dragging) return;
  const dx=e.clientX-lx, dy=e.clientY-ly; lx=e.clientX; ly=e.clientY;
  yaw += dx*0.0085; pitch += dy*0.0065;
  pitch = Math.max(-1.35, Math.min(1.35, pitch));
  vYaw = dx*0.0085; vPitch = dy*0.0065;
  draw();
});
window.addEventListener('pointerup', ()=>{dragging=false; cv.classList.remove('drag');});
cv.addEventListener('wheel', e=>{e.preventDefault(); zoom *= Math.exp(-e.deltaY*0.0012); zoom=Math.max(0.45,Math.min(4.5,zoom)); draw();}, {passive:false});
cv.addEventListener('dblclick', ()=>{yaw=DEF.yaw; pitch=DEF.pitch; zoom=DEF.zoom; vYaw=vPitch=0; autoSpin=true; draw();});

function loop(t){
  const dt = Math.min(0.05, (t-last)/1000); last=t;
  if (autoSpin && !dragging) { yaw += spin*dt; draw(); }
  else if (!dragging && (Math.abs(vYaw)>1e-4 || Math.abs(vPitch)>1e-4)) {
    yaw += vYaw; pitch = Math.max(-1.35, Math.min(1.35, pitch+vPitch));
    vYaw*=0.92; vPitch*=0.92; draw();
  }
  requestAnimationFrame(loop);
}

resize(); draw(); requestAnimationFrame(loop);
</script>
</body>
</html>
"""

tris = sum(len(p["f"]) // 3 for p in mesh["parts"])
html = HTML.replace("__DATA__", json.dumps(mesh, separators=(",", ":"))).replace("__TRIS__", str(tris))
out = os.path.join(OUT, "bicycle_viewer.html")
open(out, "w", encoding="utf-8").write(html)
print("viewer written: %s  %.0f KB  (%d tris)" % (out, os.path.getsize(out) / 1024.0, tris))
