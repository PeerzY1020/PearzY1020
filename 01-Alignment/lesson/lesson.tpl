<!doctype html>
<html lang="zh-Hans"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>第一课 · 光纤自动耦合</title>
<style>
*{box-sizing:border-box}
:root{
 --bg:#FFFFFF;--surface:#F6F7F9;--raised:#EEF0F4;--border:rgba(17,24,39,.10);--line-soft:rgba(17,24,39,.07);
 --ink:#111827;--ink-2:#4B5563;--muted:#6B7280;--blue:#3A6A9B;--hover:#2C537A;--soft:#EEF3F8;--brand-line:#D3DFEC;
 --font:"Microsoft YaHei UI","PingFang SC","Noto Sans SC","Segoe UI",system-ui,sans-serif;
 --mono:"Consolas","Cascadia Mono","JetBrains Mono",ui-monospace,monospace;
}
body{margin:0;background:var(--surface);color:var(--ink);font:400 14px/1.6 var(--font);font-variant-numeric:tabular-nums;line-break:strict;-webkit-font-smoothing:antialiased}
main{width:min(1040px,94%);margin:24px auto}
header,nav,.line{display:flex;align-items:center;flex-wrap:wrap;gap:12px}
header{justify-content:space-between;padding-bottom:12px;border-bottom:1px solid var(--border)}
h1,h2,p{margin:0}h1{font-size:20px;font-weight:600;letter-spacing:0}h2{font-size:16px;font-weight:600;margin-bottom:8px;letter-spacing:0}
small,.note{font-size:12.5px;color:var(--muted)}p{color:var(--ink-2)}
nav{margin:16px 0;gap:8px}
button,select{font:500 13px/1.3 var(--font);border:1px solid var(--border);background:var(--bg);color:var(--ink);padding:8px 12px;border-radius:8px;cursor:pointer;transition:background-color 140ms cubic-bezier(0.22,1,0.36,1),border-color 140ms cubic-bezier(0.22,1,0.36,1),transform 140ms cubic-bezier(0.22,1,0.36,1)}
button:hover,select:hover{border-color:rgba(17,24,39,.2);background:var(--surface)}
button:active{transform:scale(0.98)}
button.active,.go{background:var(--blue);color:#FFFFFF;border-color:var(--blue);font-weight:500}
button.active:hover,.go:hover{background:var(--hover);border-color:var(--hover);color:#FFFFFF}
button:disabled{opacity:.45;cursor:not-allowed;transform:none}
button:focus-visible,select:focus-visible{outline:2px solid var(--blue);outline-offset:2px}
section{padding:24px;background:var(--bg);border:1px solid var(--border);border-radius:12px}
article{display:grid;grid-template-columns:minmax(240px,370px) minmax(300px,1fr);gap:24px;margin:16px 0}
canvas{display:block;width:100%;height:auto;border-radius:8px}
#slice{border:1px solid var(--border)}
strong{font-weight:600;color:var(--blue)}
output{display:block;font:600 clamp(20px,2.6vw,28px)/1.25 var(--font);letter-spacing:-0.02em;color:var(--ink);margin:12px 0;overflow-wrap:anywhere}
.well{padding:12px 16px;background:var(--soft);border:1px solid var(--brand-line);border-radius:8px;margin:12px 0;color:var(--ink);font-size:13.5px}
input{width:100%;accent-color:var(--blue)}label{display:inline-block}#manual label{display:block;margin-top:16px}
#steps{flex:auto;min-width:130px;width:35%}#xyz,#pos,#count{font-family:var(--mono);font-size:13px}
#pos{font-weight:600;color:var(--ink-2)}#count{min-width:74px;color:var(--muted)}#details{min-height:52px}
#noiseBars{display:flex;align-items:flex-end;margin:16px 0 8px 48px;height:120px;border-bottom:1px solid var(--border);gap:2%;position:relative;background:repeating-linear-gradient(to top,transparent 0 39px,var(--line-soft) 39px 40px)}
#noiseBars:before{content:"0.006\A 0.004\A 0.002\A 0.000";position:absolute;white-space:pre;left:-48px;top:-20px;font:12px/40px var(--mono);color:var(--muted)}
#noiseBars i{width:6.5%;background:var(--blue);min-height:2px;border-radius:2px 2px 0 0}
#noiseBars i:last-child{outline:1px solid var(--hover)}
#samples{max-width:690px}#samples h2+p:after{content:"光功率 / mW";display:block;font-size:12.5px;margin-top:16px;color:var(--muted)}
footer{margin:12px 0}.line{margin:12px 0}summary{cursor:pointer;color:var(--blue);font-weight:500}#manual .line{margin:16px 0}
@media(max-width:740px){article{grid-template-columns:1fr;gap:12px}#xy{max-width:330px;margin:auto}nav,header{gap:8px}h1{font-size:18px}}
@media(max-width:520px){main{margin:16px auto}nav{display:grid;grid-template-columns:repeat(3,1fr);gap:4px}nav button{padding:8px 0;font-size:13px}section{padding:16px}article{grid-template-columns:minmax(0,1fr)}select{max-width:100%}}
</style>
<main>
<header><h1>光纤自动耦合 <small> / 第一课</small></h1><small>1310 nm　·　离线仿真　·　位置单位 μm</small></header>
<nav><button class="active">1　手动对准</button><button>2　原点测量</button><button>3　算法回放</button></nav>
<section id="manual">
<h2>怎样把更多光送进光纤？</h2>
<p>X 控制左右移动，Z 控制沿光轴前后移动。工况 2 先把 Y 固定在 −10 μm，关掉噪声和机械回差。试着让接收功率接近峰值 1 mW，把损耗降到 0.2 dB 以内。</p>
<article>
<div><canvas width="640" height="520" id="slice" aria-label="当前Z位置下功率随X的变化"></canvas><p class="note">横轴为 X，圆点是当前读数。调 Z 时，整条曲线也会变。</p></div>
<div><div id="pos"></div><output id="reading" aria-live="polite"></output>
<div class="line"><button data-dx="-5">X −5</button><button class="go" data-dx="5">X +5</button><button data-dz="-10">Z −10</button><button data-dz="10">Z +10</button></div>
<div id="hint" class="well"></div>
<div class="line"><button id="reset">回到起点</button><button id="next">去原点测量 →</button></div></div></article>
</section>
<section id="samples" hidden>
<h2>位置不动，读数会变吗？</h2>
<p>仍用工况 2，把三个轴都归零。原点的模型功率只有 0.000208 mW，测量噪声的标准差为 0.002 mW。点击复读，看看同一点的变化。</p>
<div id="noiseBars"></div><output id="meter" aria-live="polite"></output>
<div class="line"><button class="go" id="again">原点复读</button><button id="restart">重来</button><button id="toReplay">比较算法 →</button></div>
<p class="note">固定种子的独立练习，共 12 次。每根柱子代表一次读数，纵轴从 0 到 0.006 mW。程序把过低的读数截到 0.000001 mW，图中以短线显示。复读不会改变后面的算法轨迹。</p>
</section>
<section id="replay" hidden>
<h2>从相同起点出发，比较搜索路径</h2>
<div class="line">
<select id="which" aria-label="工况"><option value="2">工况 2 · 弱信号</option><option value="0">工况 0 · 均达标</option><option value="384">工况 384 · 超差</option></select>
<select id="method" aria-label="算法"><option value="climb">局部爬山</option><option value="clean">局部爬山 · 关闭噪声</option><option value="hybrid">粗精搜索</option><option value="spiral">螺旋捕获与精调</option><option value="grid">网格扫描</option></select>
<button id="export">导出轨迹 CSV</button></div>
<article>
<div><canvas id="xy" width="620" height="620" aria-label="XY平面功率热图和实际位置轨迹"></canvas><p class="note">横轴 X，纵轴 Y。底图固定在 Z = 0，越亮功率越高。白线是模拟实际路径，橙点是当前位置，十字是目标投影。算法看不到底图和目标。</p></div>
<div>
<div id="xyz"></div><output id="live"></output>
<canvas id="plots" width="840" height="300" aria-label="随读数序号变化的测量功率与实际Z位置"></canvas>
<div class="note">上图为功率（dBm），下图为 Z（μm）。竖线标出当前读数，虚线表示 0.015 mW。</div>
<div class="well" id="details"></div></div></article>
<div class="line"><button id="play" class="go">播放</button><button id="prev">上一步</button><button id="forward">下一步</button><input id="steps" type="range" min="1" value="1" aria-label="读数序号"><span id="count"></span><button id="end">看结局</button></div>
<details><summary>怎样判断是否对准？</summary><p>搜索结束时，若历次最高读数低于 0.015 mW，程序报告无可靠信号。否则会回到此前读数最高的指令位置，复读一次。评估器再按实际末点计算无噪声损耗，≤ 0.2 dB 算达标。机械回差可能让实际位置偏离指令位置。测量噪声也可能让读数略高于模型峰值 1 mW。</p></details>
</section>
<footer class="note">原型的功率计和位移台均由 Python 模拟。模拟耗时包含移动和读数时间。所有数值仅用于学习。</footer>
</main>
<script>
const D=__TRACES__, samples=__SAMPLES__, $=id=>document.getElementById(id);
const tabs=[...document.querySelectorAll("nav button")], sections=[...document.querySelectorAll("section")];
let timer, x=0,z=0,n=1,r,k;
function tab(i){stop();tabs.forEach((b,j)=>{b.classList.toggle("active",j===i);sections[j].hidden=i!==j})}
tabs.forEach((b,i)=>b.onclick=()=>tab(i));$("next").onclick=()=>tab(1);$("toReplay").onclick=()=>tab(2);
function power(x,y,z,t){let q=1+((z-t[2])/(2*Math.PI*4.6**2/1.31))**2;return Math.exp(-((x-t[0])**2+(y-t[1])**2)/(4.6**2*q))/q}
function line(c,pts,color,w=3){c.beginPath();for(let [a,b] of pts)c.lineTo(a,b);c.strokeStyle=color;c.lineWidth=w;c.stroke()}
function dot(c,x,y){c.beginPath();c.arc(x,y,10,0,7);c.fillStyle="#d46517";c.fill();c.strokeStyle="#fff";c.lineWidth=3;c.stroke()}
function manual(){
 const f=a=>power(a,-10,z,D[2].climb.target),p=f(x),loss=-10*Math.log10(p);
 $("pos").textContent="X = "+x+"　 Y = −10　 Z = "+z+" μm";
 $("reading").textContent=p.toFixed(5)+" mW　"+loss.toFixed(3)+" dB";
 $("hint").textContent=loss<=.2?"已达标。再试着沿原方向移动，观察功率在哪一步开始下降。":x<10?"先点 X +5，观察接收功率。只要它继续升高，就再往这个方向试一步。":"试着调 Z。如果功率下降，先退回上一步，再往反方向试。";
 for(let b of document.querySelectorAll("[data-dx],[data-dz]")){let a=x+(+b.dataset.dx||0),d=z+(+b.dataset.dz||0);b.disabled=Math.abs(a)>12||Math.abs(d)>60;b.onclick=()=>{x=a;z=d;manual()}}
 const c=$("slice").getContext("2d");c.fillStyle="#f9fafb";c.fillRect(0,0,640,520);c.fillStyle="#4b5563";c.font="22px Consolas,sans-serif";
 for(let v of [0,.5,1]){let h=445-365*v;line(c,[[68,h],[600,h]],"#e5e7eb",2);c.fillText(v,15,h+7)}
 c.fillText("P / mW",65,46);
 for(let u of [-10,-5,0,5,10])c.fillText(u,322+22*u,488);
 line(c,Array.from({length:241},(_,j)=>[335+22*(j/10-12),445-365*f(j/10-12)]),"#3a6a9b",6);dot(c,335+22*x,445-365*p);
}
$("reset").onclick=()=>{x=z=0;manual()};manual();
function measure(){$("noiseBars").replaceChildren();for(let m of samples.slice(0,n)){let b=document.createElement("i");b.style.height=m/.006*100+"%";b.title=m.toFixed(6)+" mW";$("noiseBars").append(b)}$("meter").textContent="第 "+n+" 次　"+samples[n-1].toFixed(6)+" mW";$("again").disabled=n===samples.length}
$("again").onclick=()=>{n++;measure()};$("restart").onclick=()=>{n=1;measure()};measure();
const bg=document.createElement("canvas");bg.width=bg.height=260;
function choose(){
 stop();let id=$("which").value;
 $("method").options[1].disabled=id!=="2";if(id!=="2"&&$("method").value==="clean")$("method").value="climb";
 r=D[id][$("method").value];k=1;$("steps").max=r.points.length;
 let c=bg.getContext("2d"),im=c.createImageData(260,260);
 for(let j=0;j<260;j++)for(let i=0;i<260;i++){let v=Math.sqrt(power((i-130)/10,(130-j)/10,0,r.target));im.data.set([18+91*v,48+138*v,96+153*v,255],(260*j+i)*4)}
 c.putImageData(im,0,0);draw()
}
function draw(){
 let pts=r.points,L=pts.length,a=pts[k-1],p=pts.slice(0,k),mx=Math.max(...p.map(t=>t[6])),c=$("xy").getContext("2d");
 c.drawImage(bg,0,0,620,620);const X=u=>310+u*620/26,Y=v=>620-X(v);
 c.font="22px sans-serif";c.fillStyle="#ffffff";
 for(let j of [-10,-5,0,5,10]){line(c,[[X(j),0],[X(j),620]],"#ffffff28",2);line(c,[[0,Y(j)],[620,Y(j)]],"#ffffff28",2);c.fillText(j,X(j)-8,607);c.fillText(j,6,Y(j)+7)}
 let u=X(r.target[0]),v=Y(r.target[1]);line(c,[[u-14,v],[u+14,v]],"#132e52",6);line(c,[[u,v-14],[u,v+14]],"#132e52",6);
 line(c,p.map(t=>[X(t[3]),Y(t[4])]),"#ffffffcc",3);dot(c,X(a[3]),Y(a[4]));
 $("xyz").textContent="指令 XYZ　"+a.slice(0,3).map(m=>m.toFixed(2)).join(" / ")+"\n实际 XYZ　"+a.slice(3,6).map(m=>m.toFixed(2)).join(" / ");
 $("live").textContent=a[6].toFixed(6)+" mW　"+a[7].toFixed(1)+" ms";
 $("steps").value=k;$("count").textContent=k+" / "+L;$("prev").disabled=k===1;$("forward").disabled=k===L;
 c=$("plots").getContext("2d");c.clearRect(0,0,840,300);c.font="22px sans-serif";c.fillStyle="#415866";
 let xx=i=>65+750*i/(L-1),yy=db=>23-1.8*db;
 for(let [s,h] of [["0",23],["−60",131],["+60",175],["−60",280]]){c.fillText(s,5,h+7);line(c,[[65,h],[815,h]],"#d4dfe4",2)}
 c.setLineDash([8,6]);let th=yy(10*Math.log10(.015));line(c,[[65,th],[815,th]],"#bd6618",2);c.setLineDash([]);
 line(c,pts.map((t,i)=>[xx(i),yy(10*Math.log10(t[6]))]),"#3a6a9b",3);
 line(c,pts.map((t,i)=>[xx(i),227.5-.875*t[5]]),"#177ca0",3);
 line(c,[[xx(k-1),8],[xx(k-1),290]],"#d45519",3);
 $("details").textContent="截至这一步，最高读数 "+mx.toFixed(6)+" mW。"+(k<L?"":r.state==="no_signal"?"低于 0.015 mW，未找到可靠信号。":"末点损耗 "+r.loss.toFixed(6)+" dB，"+(r.state==="pass"?"达标。":"超差。"));
}
function stop(){clearInterval(timer);timer=null;$("play").textContent="播放"}
function seek(i){stop();k=i;draw()}
$("play").onclick=()=>{if(timer)return stop();if(k===r.points.length)seek(1);$("play").textContent="暂停";timer=setInterval(()=>{k++;draw();if(k>=r.points.length)stop()},r.points.length>300?35:180)};
$("which").onchange=$("method").onchange=choose;$("steps").oninput=e=>seek(+e.target.value);$("prev").onclick=()=>seek(k-1);$("forward").onclick=()=>seek(k+1);$("end").onclick=()=>seek(r.points.length);
$("export").onclick=()=>{
 let name=$("method").value,id=$("which").value;
 let csv=["case,method,noise_mW,step,cmd_x_um,cmd_y_um,cmd_z_um,actual_x_um,actual_y_um,actual_z_um,power_mW,sim_ms,status,true_loss_dB",...r.points.map((a,i)=>[id,name==="clean"?"climb":name,name==="clean"?0:.002,i+1,...a,i===r.points.length-1?r.state:"running",i===r.points.length-1?r.loss:null].join(","))].join("\r\n");
 let link=document.createElement("a");link.href=URL.createObjectURL(new Blob([csv],{type:"text/csv"}));link.download="case-"+id+"-"+name+".csv";link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000)
};choose();
</script></html>
