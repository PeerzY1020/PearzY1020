'use strict';
(()=>{
 let timer=null,log=[],plan;
 const inputs=['coldTarget','hotTarget','dwell','cycles'];
 function lock(active){
   for(const id of [...inputs,'cycleStart','model','run','demo','step','rate','reset','p_ambient','lane','cut','p_supply','p_tx','p_bias','p_remote','p_loss'])$(id).disabled=active;
   for(const b of document.querySelectorAll('#presets button'))b.disabled=active;
   $('cycleStop').disabled=!active;
   $('cycleCsv').disabled=!log.length;
 }
 function stop(label){
   if(timer===null)return;
   clearInterval(timer);timer=null;lock(false);
   $('cycleState').textContent=label+' · '+log.length+' 个采样点';
   DDMLab.refresh();
 }
 function tick(){
   const i=log.length,part=Math.floor(i/plan.duration),round=Math.floor(part/2)+1;
   const target=part%2?plan.high:plan.low,name=part%2?'高温':'低温';
   DDMLab.step({ambient:target-15});
   lock(true);
   const t=row('temp',0);
   log.push([round,name,target,DDMLab.sim.time,t.value,row('vcc',0).value,t.status,DDMLab.sim.protocol]);
   $('cycleCsv').disabled=false;
   $('cycleState').textContent='第 '+round+' / '+plan.total+' 轮 · '+name+' '+target+' °C · '+(i%plan.duration+1)+' / '+plan.duration+' s';
   if(log.length===2*plan.duration*plan.total)stop('温循完成');
 }
 $('cycleStart').onclick=()=>{
   const [low,high,duration,total]=inputs.map(id=>$(id).valueAsNumber);
   if(inputs.some(id=>!$(id).checkValidity())||!(low<high)){
     $('cycleState').textContent='请检查参数，低温须小于高温';return;
   }
   DDMLab.pause();$('metric').value='temp';
   log=[];plan={low,high,duration,total};lock(true);
   timer=setInterval(tick,250);tick();
 };
 $('cycleStop').onclick=()=>stop('用户中止');
 for(const id of ['simToggle','open','save'])$(id).addEventListener('click',()=>stop('温循中止'),true);
 window.addEventListener('beforeprint',()=>stop('温循中止'));
 $('cycleCsv').onclick=()=>{
   const a=document.createElement('a');
   a.href=URL.createObjectURL(new Blob(['\ufeffcycle,phase,target_C,sim_s,temp_C,vcc_V,temp_status,protocol\r\n'+log.map(r=>r.join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));
   a.download='DDM-temperature-cycle.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000);
 };
 $('lablink').onclick=()=>{closeSide();$('bench').scrollIntoView({block:'start'});$('coldTarget').focus({preventScroll:true})};
 function pages(){
   const snap=DDMLab.sim.snapshot;
   const sfp=snap.protocol==='SFF-8472';
   const pages=Object.keys(snap.pages).filter(k=>k!=='lower').sort();
   $('i2cPage').innerHTML=pages.map(k=>'<option value="'+k+'">'+(k==='A2'?'0x51':'0x50')+' / '+k+(sfp?'':'h')+'</option>').join('');
   $('i2cStatus').textContent='虚拟从机就绪';
   $('i2cDump').textContent='尚未读取';
 }
 window.addEventListener('protocolchange',pages);
 if(!$('sim').hidden)pages();
 lock(false);
 $('i2cRead').onclick=()=>{
   try{
     const sim=DDMLab.sim,p=sim.snapshot.pages,k=$('i2cPage').value;
     const bytes=p.lower?Uint8Array.from([...DDM.fromHex(p.lower),...DDM.fromHex(p[k])]):DDM.fromHex(p[k]);
     if(p.lower)bytes[127]=parseInt(k,16);
     const a=$('i2cAddr').valueAsNumber,n=$('i2cLen').valueAsNumber;
     if(!Number.isInteger(a)||!Number.isInteger(n)||a<0||n<1||n>128||a+n>bytes.length)throw Error('请检查起始地址和长度，读取范围须在当前 '+bytes.length+' 字节内');
     const lines=[];
     for(let at=a;at<a+n;at+=16)lines.push('0x'+DDM.hex(at)+'    '+Array.from(bytes.slice(at,Math.min(at+16,a+n)),DDM.hex).join(' '));
     $('i2cDump').textContent=lines.join('\n');
     $('i2cStatus').textContent=sim.protocol+' · '+$('i2cPage').selectedOptions[0].text+' · '+n+' 字节 · '+sim.time+' s';
   }catch(e){$('i2cDump').textContent='读取失败';$('i2cStatus').textContent=e.message}
 };
})();
