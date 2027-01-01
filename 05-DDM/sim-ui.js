'use strict';
(()=>{
 const fields={ambient:['环境温度','°C',1],supply:['供电电压','V',0.01],tx:['本端 Tx','dBm',0.05],bias:['本端偏置','mA',0.1],remote:['对端 Tx','dBm',0.05],loss:['链路损耗','dB',0.1]};
 let sim,timer=null,automatic=false,saved;
 const knobs=Object.keys(fields);
 $('knobs').innerHTML=knobs.map(k=>{
   const [label,,step]=fields[k],[min,max]=DDMSim.ranges[k];
   return '<label>'+label+'<input id="p_'+k+'" type="range" min="'+min+'" max="'+max+'" step="'+step+'"><output id="v_'+k+'"></output></label>';
 }).join('');
 const readKnob=k=>$('v_'+k).textContent=$('p_'+k).value+' '+fields[k][1];
 function sync(){
   for(const k of knobs){$('p_'+k).value=sim.controls[k];readKnob(k)}
   $('cut').checked=sim.controls.cut;
   $('lane').value=sim.lane;
 }
 function trend(){
   const k=$('metric').value,l=['temp','vcc'].includes(k)?0:sim.lane,r=row(k,l);
   $('traceName').textContent=(l?ch(l)+' · ':'')+'读数趋势';
   const db=r.unit==='mW'&&unit==='dBm';
   const cv=x=>db?DDM.toDbm(x):x;
   const pts=sim.history.slice(-61).map(f=>({t:f.time,v:cv(f.points[k+l].value)}));
   if(!r.thresholds||r.thresholds.length<4){$('trace').innerHTML='<div class="muted">缺少有效阈值</div>';return;}
   const [ha,la,hw,lw]=r.thresholds.map(cv);
   const vals=pts.map(p=>p.v).filter(Number.isFinite);
   const bottom=Math.min(la,...vals),top=Math.max(ha,...vals),span=top-bottom||1;
   const x=t=>54+(t-pts[0].t)*636/Math.max(30,pts.length-1);
   const y=v=>v===-Infinity?195:17+158*(top-v)/span;
   const label=v=>Number(v.toFixed(3));
   let svg='';
   for(let t=pts[0].t;t<=Math.max(sim.time,pts[0].t+30);t+=pts.length>31?10:5){
     svg+='<path d="M'+x(t)+' 9V199" stroke="#e4edf2"/><text x="'+x(t)+'" y="219" text-anchor="middle">'+t+' s</text>';
   }
   for(const [v,color,dash] of [[ha,'#ce5747',6],[la,'#ce5747',6],[hw,'#c58824',3],[lw,'#c58824',3]]){
     svg+='<path stroke="'+color+'" stroke-dasharray="'+dash+' 5" d="M54 '+y(v)+'H690"/>';
   }
   for(const v of [ha,la,(ha+la)/2]){
     svg+='<text x="46" y="'+(y(v)+4)+'" text-anchor="end">'+label(v)+'</text>';
   }
   const zero=pts.some(p=>p.v===-Infinity);
   if(zero)svg+='<text x="46" y="199" text-anchor="end">−∞</text>';
   const xy=p=>x(p.t)+','+y(p.v);
   svg+='<polyline fill="none" stroke="#087b68" stroke-width="2.8" stroke-linejoin="round" points="'+pts.map(xy).join(' ')+'"/>';
   for(const [i,p] of pts.entries()){
     const c=p.v<la||p.v>ha?'#cb3e33':p.v<lw||p.v>hw?'#bd760f':'#087b68';
     svg+='<circle cx="'+x(p.t)+'" cy="'+y(p.v)+'" fill="'+c+'" r="'+(i===pts.length-1?5:2.6)+'"><title>'+p.t+' s · '+(p.v===-Infinity?'0 mW':p.v.toFixed(4)+' '+(db?'dBm':r.unit))+'</title></circle>';
   }
   $('trace').innerHTML='<svg role="img" aria-label="'+r.label+'时间曲线" viewBox="0 0 720 232" font-size="15" fill="#526b80">'+svg+'</svg>';
   $('readout').innerHTML='<strong>'+fmt(r,r.value,true)+'</strong>'+badge(r.status)+'<span class="muted">红虚线为告警，橙虚线为预警'+(zero?' · −∞ 表示零光功率':'')+'</span>';
   $('transitions').innerHTML='<b>状态变化</b>　最近 3 条'+(sim.events.length?sim.events.slice(-3).reverse().map(e=>'<div><time>'+e.time+' s</time>'+e.name+'　'+e.before+' → '+badge(e.after)+'　'+e.reading+'</div>').join(''):'<div>尚无状态变化</div>');
 }
 function paint(){
   current=sim.snapshot;selection='auto';data=unit==='dBm'?sim.result:DDM.decode(current,selection,unit);
   source='动态仿真 · '+sim.time+' s · 教学模型';
   $('timer').textContent=($('cycleStart').disabled?'温循':automatic?'演示':timer?'运行':'暂停')+' · '+sim.time+' s';
   $('run').textContent=timer?'暂停':'开始';
   for(const el of document.querySelectorAll('#knobs input,#lane,#cut,#presets button'))el.disabled=automatic;
   render();trend();
 }
 function stop(){
   clearInterval(timer);timer=null;
 }
 function tick(){
   if(automatic){
     sim.demoStep();sync();
     if(sim.time===30){automatic=false;stop()}
   }else sim.step();
   paint();
 }
 function start(){
   stop();timer=setInterval(tick,1000/Number($('rate').value));paint();
 }
 function manual(patch,lane){
   automatic=false;sim.step(patch,lane);sync();paint();
 }
 function init(){
   stop();automatic=false;
   sim=new DDMSim.Run($('model').value,demos);
   $('lane').innerHTML=sim.result.lanes.map(l=>'<option value="'+l+'">'+ch(l)+'</option>').join('');
   $('metric').value='rx';sync();paint();window.dispatchEvent(new Event('protocolchange'));
 }
 $('simToggle').onclick=()=>{
   const enter=$('sim').hidden;
   $('sim').hidden=!enter;$('sample').hidden=enter;
   $('offline').hidden=enter;$('simMain').hidden=!enter;closeSide();
   $('simToggle').querySelector('span').textContent=enter?'退出仿真':'动态仿真';
   $('simToggle').setAttribute('aria-pressed',String(enter));
   if(enter){
     saved={current,source,selection,view,focusLane};
     $('model').value=data.meta.protocol;init();switchView('home');
   }else{
     stop();automatic=false;
     ({current,source,selection,focusLane}=saved);
     data=DDM.decode(current,selection,unit);switchView(saved.view);
   }
 };
 $('model').onchange=init;
 $('reset').onclick=init;
 $('run').onclick=()=>{if(timer){stop();paint()}else {closeSide();start()}};
 $('step').onclick=()=>{stop();tick()};
 $('rate').onchange=()=>{if(timer)start()};
 $('demo').onclick=()=>{
   const target=sim.lane;sim.reset(target);
   closeSide();automatic=true;$('metric').value='rx';sync();start();
 };
 for(const btn of document.querySelectorAll('[data-fault]'))btn.onclick=()=>{
   const name=btn.dataset.fault;
   $('metric').value=({heat:'temp',brownout:'vcc',laser:'tx'})[name]||'rx';
   closeSide();manual({...DDMSim.defaults(),...DDMSim.presets[name]});
 };
 for(const k of knobs){
   $('p_'+k).oninput=()=>readKnob(k);
   $('p_'+k).onchange=()=>manual({[k]:Number($('p_'+k).value)});
 }
 $('cut').onchange=()=>manual({cut:$('cut').checked});
 $('lane').onchange=()=>manual({},Number($('lane').value));
 $('metric').onchange=trend;
 $('units').addEventListener('click',()=>{if(!$('sim').hidden)trend()});
 for(const id of ['open','save'])$(id).addEventListener('click',()=>{if(timer){stop();paint()}});
 window.addEventListener('beforeprint',stop);
 window.addEventListener('afterprint',()=>{if(!$('sim').hidden)paint()});
 $('history').onclick=()=>{
   const a=document.createElement('a');
   a.href=URL.createObjectURL(new Blob([sim.csv()],{type:'text/csv;charset=utf-8'}));
   a.download='DDM-'+sim.protocol+'-'+sim.time+'s.csv';a.click();
   setTimeout(()=>URL.revokeObjectURL(a.href),10000);
 };
 if(location.hash==='#sim')$('simToggle').click();
 window.DDMLab={pause(){stop();automatic=false;paint()},get sim(){return sim},step(patch){sim.step(patch);sync();paint()},refresh(){sync();paint()}};
})();
