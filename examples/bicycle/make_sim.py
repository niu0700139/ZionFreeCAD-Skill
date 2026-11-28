# -*- coding: utf-8 -*-
"""Build an interactive kinematic-simulation page (HTML5 canvas) from bicycle_mesh.json."""
import os, json

OUT = os.environ.get("OMNIFC_OUT") or os.path.dirname(os.path.abspath(__file__))
mesh = json.load(open(os.path.join(OUT, "bicycle_mesh.json"), encoding="utf-8"))

# the static chain tubes are replaced by animated links
mesh["parts"] = [p for p in mesh["parts"] if not p["n"].startswith("chain_")]

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Bicycle 运动仿真 — FreeCAD 参数化模型</title>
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
  #tl h1 span{font-weight:400;color:#8b95a1;font-size:12px;margin-left:9px}
  #tl p{margin-top:8px;font-size:12px;color:#9aa3ad;line-height:1.7}
  #tr{right:30px;top:26px;text-align:right;font-size:11.5px;color:#8b95a1}
  #tr .row{margin-bottom:9px}
  #tr b{display:inline-block;min-width:66px;text-align:right;color:#2c353e;
        font-weight:650;font-size:15px;font-variant-numeric:tabular-nums;margin-left:8px}
  #tr i{font-style:normal;color:#aab2bb;font-size:10.5px;margin-left:3px}
  #bar{position:fixed;left:50%;bottom:26px;transform:translateX(-50%);
       display:flex;align-items:center;gap:16px;padding:11px 20px 11px 14px;
       background:rgba(255,255,255,.86);backdrop-filter:blur(14px);
       border:1px solid rgba(180,192,205,.45);border-radius:13px;
       box-shadow:0 6px 26px rgba(40,58,80,.09);user-select:none}
  #play{width:34px;height:34px;border-radius:50%;border:none;cursor:pointer;
        background:#1f2933;color:#fff;font-size:12px;line-height:34px;text-align:center;
        transition:background .15s,transform .1s}
  #play:hover{background:#37424e}
  #play:active{transform:scale(.94)}
  #bar .lab{font-size:11px;color:#8b95a1;letter-spacing:.2px}
  #spd{-webkit-appearance:none;appearance:none;width:190px;height:3px;border-radius:2px;
       background:linear-gradient(90deg,#c0392b var(--p,44%),#dde3e9 var(--p,44%));outline:none}
  #spd::-webkit-slider-thumb{-webkit-appearance:none;width:14px;height:14px;border-radius:50%;
       background:#fff;border:2px solid #c0392b;cursor:pointer;box-shadow:0 1px 4px rgba(0,0,0,.15)}
  #val{font-size:12.5px;color:#2c353e;font-weight:650;font-variant-numeric:tabular-nums;
       min-width:62px;text-align:right}
  #bl{left:30px;bottom:26px;font-size:11px;color:#a3abb4;letter-spacing:.3px}
</style>
</head>
<body>
<canvas id="c"></canvas>
<script>window.onerror=function(m,s,l,c,e){var d=document.getElementById('bl');if(d)d.textContent='ERR: '+m+' @'+l;};</script>
<div class="hud" id="tl">
  <h1>Bicycle 运动仿真<span>FreeCAD 1.1.4 参数化模型</span></h1>
  <p>拖拽旋转 · 滚轮缩放 · 空格暂停</p>
</div>
<div class="hud" id="tr">
  <div class="row">车速<b id="v1">22.0</b><i>km/h</i></div>
  <div class="row">踏频<b id="v2">76</b><i>rpm</i></div>
  <div class="row">传动比<b id="v3">2.22</b><i>:</i><i>1</i></div>
  <div class="row">里程<b id="v4">0.00</b><i>km</i></div>
</div>
<div id="bar">
  <button id="play" title="播放 / 暂停">❚❚</button>
  <span class="lab">车速</span>
  <input id="spd" type="range" min="0" max="50" step="0.5" value="22">
  <span id="val">22.0 km/h</span>
</div>
<div class="hud" id="bl">kinematic sim · __TRIS__ triangles · 96 chain links</div>
<script>
const MESH = __DATA__;

// ---------- flatten ----------
let verts=[], faces=[], fcol=[], vgrp=[], vph=[];
{
  let base=0;
  for (const p of MESH.parts){
    const v=p.v;
    for (let i=0;i<v.length;i++) verts.push(v[i]);
    const nv=v.length/3;
    const g=p.g|0, ph=(p.ph===undefined?0:p.ph);
    for (let i=0;i<nv;i++){ vgrp.push(g); vph.push(ph); }
    const f=p.f;
    for (let i=0;i<f.length;i+=3){
      faces.push(f[i]+base, f[i+1]+base, f[i+2]+base);
      fcol.push(p.c);
    }
    base+=nv;
  }
}
const V=new Float32Array(verts);
const F=new Int32Array(faces);
const FC=new Uint8Array(fcol);
const VG=new Uint8Array(vgrp);
const VPH=new Float32Array(vph);
const NV0=V.length/3, NF0=F.length/3;

const PAL=MESH.palette.map(h=>[parseInt(h.slice(1,3),16),parseInt(h.slice(3,5),16),parseInt(h.slice(5,7),16)]);
const LIGHT=(()=>{const v=[-0.40,-0.55,-0.73],n=Math.hypot(...v);return v.map(x=>x/n);})();
const FILL =( ()=>{const v=[0.62,0.40,-0.42],n=Math.hypot(...v);return v.map(x=>x/n);})();

// ---------- chain path ----------
const CP=MESH.chain.pts, CY=MESH.chain.y;
const CL=[]; let CLEN=0;
for (let i=0;i<CP.length;i++){
  CL.push(CLEN);
  const q=CP[(i+1)%CP.length];
  CLEN+=Math.hypot(q[0]-CP[i][0], q[1]-CP[i][1]);
}
const NLINK=96, LSTEP=CLEN/NLINK, LINK_L=5.2, LINK_W=3.0, LINK_H=2.4;
const linkV=new Float32Array(NLINK*8*3);
const NV=NV0+NLINK*8, NF=NF0+NLINK*12;
// box faces for one link (indices into its 8 corners)
const BOXF=[0,1,3, 0,3,2, 4,6,7, 4,7,5, 0,4,5, 0,5,1, 2,3,7, 2,7,6, 0,2,6, 0,6,4, 1,5,7, 1,7,3];

function sample(s){
  s=((s%CLEN)+CLEN)%CLEN;
  let lo=0, hi=CP.length-1;
  while (lo<hi){ const m=(lo+hi+1)>>1; if (CL[m]<=s) lo=m; else hi=m-1; }
  const a=CP[lo], b=CP[(lo+1)%CP.length];
  const seg=Math.hypot(b[0]-a[0], b[1]-a[1])||1e-6;
  const t=(s-CL[lo])/seg;
  return [a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t, (b[0]-a[0])/seg, (b[1]-a[1])/seg];
}

// ---------- camera ----------
const DEF={yaw:2.72,pitch:0.20,zoom:1.0};
let yaw=DEF.yaw, pitch=DEF.pitch, zoom=DEF.zoom;

let bx0=1e9,bx1=-1e9,by0=1e9,by1=-1e9,bz0=1e9,bz1=-1e9;
for (let i=0;i<NV0;i++){const x=V[3*i],y=V[3*i+1],z=V[3*i+2];
  if(x<bx0)bx0=x; if(x>bx1)bx1=x; if(y<by0)by0=y; if(y>by1)by1=y; if(z<bz0)bz0=z; if(z>bz1)bz1=z;}
const CX=(bx0+bx1)/2, CYc=(by0+by1)/2, CZ=(bz0+bz1)/2;
const SPAN=Math.max(bx1-bx0,(by1-by0)*2.2,bz1-bz0);

const cv=document.getElementById('c'), ctx=cv.getContext('2d');
let W=0,H=0,DPR=1;
function resize(){
  DPR=Math.min(window.devicePixelRatio||1,2);
  W=cv.clientWidth; H=cv.clientHeight;
  cv.width=Math.round(W*DPR); cv.height=Math.round(H*DPR);
  ctx.setTransform(DPR,0,0,DPR,0,0);
}
window.addEventListener('resize',resize);

const PX=new Float32Array(NV), PY=new Float32Array(NV), PZ=new Float32Array(NV);
const order=new Int32Array(NF), depth=new Float32Array(NF), shadeArr=new Float32Array(NF);
const areaArr=new Float32Array(NF);

// ---------- kinematics ----------
const R_WHEEL=346, BBX=430, BBZ=272, CRANK=170, RING=100, COG=45;
const RATIO=COG/RING;              // crank turns 0.45x per wheel turn
let speed=22, playing=true, dist=0, lastT=performance.now();
const PH={'-25':-25, '155':155};

function draw(){
  const cyw=Math.cos(yaw), syw=Math.sin(yaw), cp=Math.cos(pitch), sp=Math.sin(pitch);
  const s=Math.min(W/(SPAN*1.06), H/(SPAN*0.74))*zoom;
  const ox=W/2, oy=H/2+SPAN*0.03*s;

  // --- motion state ---
  const angW = dist/R_WHEEL;            // wheel rotation (rad)
  const angC = angW*RATIO;              // crank rotation
  const chainS = angC*RING;             // chain travel (mm)
  const pedDx=[], pedDz=[];
  for (const ph of [-25,155]){
    const a0=ph*Math.PI/180, a1=a0-angC;
    pedDx.push(CRANK*(Math.cos(a1)-Math.cos(a0)));
    pedDz.push(CRANK*(Math.sin(a1)-Math.sin(a0)));
  }
  const cyw2=cyw, syw2=syw;
  function rotY(x,z,cx,cz,a){
    const c=Math.cos(a), sn=Math.sin(a), dx=x-cx, dz=z-cz;
    return [cx+dx*c+dz*sn, cz-dx*sn+dz*c];
  }
  // --- project body vertices ---
  for (let i=0;i<NV0;i++){
    let x=V[3*i], y=V[3*i+1], z=V[3*i+2];
    const g=VG[i];
    if (g===1){ const r=rotY(x,z,0,346,angW); x=r[0]; z=r[1]; }
    else if (g===2){ const r=rotY(x,z,1020,346,angW); x=r[0]; z=r[1]; }
    else if (g===3){ const r=rotY(x,z,BBX,BBZ,angC); x=r[0]; z=r[1]; }
    else if (g===4){ const k=(VPH[i]<0)?0:1; x+=pedDx[k]; z+=pedDz[k]; }
    x-=CX; y-=CYc; z-=CZ;
    const X1=x*cyw2-y*syw2, Y1=x*syw2+y*cyw2;
    const Y2=Y1*cp-z*sp, Z2=Y1*sp+z*cp;
    PX[i]=-X1*s+ox; PY[i]=-Z2*s+oy; PZ[i]=Y2;
  }
  // --- chain links ---
  for (let j=0;j<NLINK;j++){
    const r=sample(chainS+j*LSTEP);
    const px=r[0], pz=r[1], tx=r[2], tz=r[3];
    const nx=-tz, nz=tx;                 // in-plane normal
    let k=NV0+j*8;
    for (let a=-1;a<=1;a+=2) for (let b=-1;b<=1;b+=2) for (let c=-1;c<=1;c+=2){
      const x=px+a*LINK_L*tx+c*LINK_H*nx-CX;
      const y=CY+b*LINK_W-CYc;
      const z=pz+a*LINK_L*tz+c*LINK_H*nz-CZ;
      const X1=x*cyw2-y*syw2, Y1=x*syw2+y*cyw2;
      const Y2=Y1*cp-z*sp, Z2=Y1*sp+z*cp;
      PX[k]=-X1*s+ox; PY[k]=-Z2*s+oy; PZ[k]=Y2;
      k++;
    }
  }

  // --- background ---
  const bg=ctx.createLinearGradient(0,0,0,H);
  bg.addColorStop(0,'#fbfcfd'); bg.addColorStop(1,'#e6ecf1');
  ctx.fillStyle=bg; ctx.fillRect(0,0,W,H);

  // --- road: fixed edge lines + transverse marks scrolling with distance ---
  function proj(x, y, z){
    const X1=(x-CX)*cyw2-(y-CYc)*syw2, Y1=(x-CX)*syw2+(y-CYc)*cyw2;
    const Y2=Y1*cp-(z-CZ)*sp, Z2=Y1*sp+(z-CZ)*cp;
    return [-X1*s+ox, -Z2*s+oy];
  }
  const EDGE=470;
  ctx.lineWidth=1.5; ctx.strokeStyle='rgba(120,138,160,.42)';
  ctx.beginPath();
  for (const yy of [-EDGE,EDGE]){
    let p=proj(-1300,yy,0); ctx.moveTo(p[0],p[1]);
    p=proj(2500,yy,0);     ctx.lineTo(p[0],p[1]);
  }
  ctx.stroke();

  const SPACING=280, roll=-(dist%SPACING);
  ctx.lineWidth=1.7; ctx.strokeStyle='rgba(100,118,142,.40)';
  ctx.beginPath();
  for (let k=-4;k<=12;k++){
    const wx=roll+k*SPACING;
    let p=proj(wx,-EDGE,0); ctx.moveTo(p[0],p[1]);
    p=proj(wx,EDGE,0);      ctx.lineTo(p[0],p[1]);
  }
  ctx.stroke();

  // --- ground shadow ---
  for (const ax of [0,1020]){
    for (const pr of [[330,.055],[280,.07],[230,.085]]){
      ctx.beginPath();
      for (let k=0;k<=40;k++){
        const a=k/40*Math.PI*2, rr=pr[0];
        const x=ax+rr*Math.cos(a)-CX, y=rr*Math.sin(a)-CYc, z=-CZ;
        const X1=x*cyw2-y*syw2, Y1=x*syw2+y*cyw2;
        const Y2=Y1*cp-z*sp, Z2=Y1*sp+z*cp;
        const px=-X1*s+ox, py=-Z2*s+oy;
        if(k) ctx.lineTo(px,py); else ctx.moveTo(px,py);
      }
      ctx.closePath();
      ctx.fillStyle='rgba(96,110,128,'+pr[1]+')'; ctx.fill();
    }
  }

  // --- faces: cull + shade + depth ---
  let n=0;
  for (let f=0;f<NF;f++){
    let a,b,c;
    if (f<NF0){ a=F[3*f]; b=F[3*f+1]; c=F[3*f+2]; }
    else {
      const lf=(f-NF0)%12, lk=(f-NF0-lf)/12*1;
      const base=NV0+lk*8;
      a=base+BOXF[lf*3]; b=base+BOXF[lf*3+1]; c=base+BOXF[lf*3+2];
    }
    const ux=PX[b]-PX[a], uy=PY[b]-PY[a], uz=PZ[b]-PZ[a];
    const vx=PX[c]-PX[a], vy=PY[c]-PY[a], vz=PZ[c]-PZ[a];
    const nx=uy*vz-uz*vy, ny=uz*vx-ux*vz, nz=ux*vy-uy*vx;
    const l=Math.sqrt(nx*nx+ny*ny+nz*nz);
    if (l<1e-9) continue;
    if (f<NF0 && nz>0) continue;          // cull solids only; links stay double-sided
    let d =(nx*LIGHT[0]+ny*LIGHT[1]+nz*LIGHT[2])/l;
    const d2=(nx*FILL[0] +ny*FILL[1] +nz*FILL[2])/l;
    if (f>=NF0) d=Math.abs(d);
    shadeArr[f]=0.36+0.60*(d>0?d:0)+0.22*(d2>0?d2:0);
    areaArr[f]=nz<0?-nz*0.5:nz*0.5;      // screen area in px^2
    depth[f]=(PZ[a]+PZ[b]+PZ[c])/3;
    order[n++]=f;
  }
  const arr=Array.prototype.slice.call(order.subarray(0,n));
  arr.sort((i,j)=>depth[j]-depth[i]);

  ctx.lineWidth=0.8; ctx.lineJoin='round';
  const linkRGB=[126,133,141];
  for (let k=0;k<arr.length;k++){
    const f=arr[k];
    let a,b,c,col;
    if (f<NF0){
      a=F[3*f]; b=F[3*f+1]; c=F[3*f+2];
      col=PAL[FC[f]];
    } else {
      const lf=(f-NF0)%12, lk=(f-NF0-lf)/12;
      const base=NV0+lk*8;
      a=base+BOXF[lf*3]; b=base+BOXF[lf*3+1]; c=base+BOXF[lf*3+2];
      col=linkRGB;
    }
    const sh=shadeArr[f];
    const cs='rgb('+((col[0]*sh)|0)+','+((col[1]*sh)|0)+','+((col[2]*sh)|0)+')';
    ctx.fillStyle=cs;
    ctx.beginPath();
    ctx.moveTo(PX[a],PY[a]); ctx.lineTo(PX[b],PY[b]); ctx.lineTo(PX[c],PY[c]);
    ctx.closePath(); ctx.fill();
    // only close anti-alias seams on sizeable facets (small ones never show them)
    if (areaArr[f]>4){ ctx.strokeStyle=cs; ctx.stroke(); }
  }
}

// ---------- HUD ----------
const e1=document.getElementById('v1'), e2=document.getElementById('v2'),
      e3=document.getElementById('v3'), e4=document.getElementById('v4'),
      val=document.getElementById('val'), spd=document.getElementById('spd'),
      btn=document.getElementById('play');
function hud(){
  const w=speed*1000/3.6/R_WHEEL;           // wheel rad/s
  e1.textContent=speed.toFixed(1);
  e2.textContent=Math.round(w*RATIO*60/(Math.PI*2));
  e3.textContent=(1/RATIO).toFixed(2);
  e4.textContent=(dist/1e6).toFixed(2);
}
spd.addEventListener('input',()=>{
  speed=parseFloat(spd.value);
  spd.style.setProperty('--p',(speed/50*100)+'%');
  val.textContent=speed.toFixed(1)+' km/h';
  hud(); draw();
});
btn.addEventListener('click',()=>{ playing=!playing; btn.textContent=playing?'❚❚':'▶'; });
window.addEventListener('keydown',e=>{
  if(e.code==='Space'){ e.preventDefault(); playing=!playing; btn.textContent=playing?'❚❚':'▶'; }
});

// ---------- interaction ----------
let dragging=false,lx=0,ly=0;
cv.addEventListener('pointerdown',e=>{dragging=true;lx=e.clientX;ly=e.clientY;cv.classList.add('drag');cv.setPointerCapture(e.pointerId);});
cv.addEventListener('pointermove',e=>{
  if(!dragging)return;
  yaw+=(e.clientX-lx)*0.0085; pitch+=(e.clientY-ly)*0.0065;
  pitch=Math.max(-1.3,Math.min(1.3,pitch));
  lx=e.clientX; ly=e.clientY; draw();
});
window.addEventListener('pointerup',()=>{dragging=false;cv.classList.remove('drag');});
cv.addEventListener('wheel',e=>{e.preventDefault();zoom*=Math.exp(-e.deltaY*0.0012);
  zoom=Math.max(0.45,Math.min(4.5,zoom));draw();},{passive:false});
cv.addEventListener('dblclick',()=>{yaw=DEF.yaw;pitch=DEF.pitch;zoom=DEF.zoom;draw();});

function loop(t){
  const dt=Math.min(0.05,(t-lastT)/1000); lastT=t;
  if(playing && speed>0){ dist+=speed*1000/3.6*dt; draw(); hud(); }
  requestAnimationFrame(loop);
}

resize(); draw(); hud(); requestAnimationFrame(loop);
</script>
</body>
</html>
"""

tris = sum(len(p["f"]) // 3 for p in mesh["parts"])
html = HTML.replace("__DATA__", json.dumps(mesh, separators=(",", ":"))).replace("__TRIS__", str(tris))
out = os.path.join(OUT, "bicycle_sim.html")
open(out, "w", encoding="utf-8").write(html)
print("sim written: %s  %.0f KB  (%d tris)" % (out, os.path.getsize(out) / 1024.0, tris))
