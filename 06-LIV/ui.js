'use strict';
const $=id=>document.getElementById(id);
const colors=['#203f61','#3a6a9b','#177ca0','#5597b9','#6b7280'];
const fix=(x,k=2)=>Number.isFinite(x)?x.toFixed(k):'—';
const fmt=x=>String(Number(x.toFixed(3)));
const states={ready:'待机',running:'扫描中',paused:'已暂停',done:'已完成',stopped:'已停止',error:'扫描错误'};
const keys=['start','end','step','hold','seed'];
let scan,active=0,tab='results',events=[],swap=false,focusIndex=null,frame,epoch,offset,page=0;
const current=()=>scan.groups[active];
const busy=()=>['running','paused'].includes(scan.status);
const log=msg=>events.push([scan.index*scan.c.hold,msg]);
$('mode').innerHTML=Object.entries(LIV.modes).map(([v,s])=>`<option value="${v}">${s}</option>`).join('');
function reset(){
  const c=LIV.defaults;
  for(const k of keys)$(k).value=c[k];
  $('temps').value=c.temps.join(', ');$('mode').value=c.mode;$('speed').value='3';
  estimate();
}
function read(){
  const c=Object.fromEntries(keys.map(k=>[k,$(k).valueAsNumber]));
  c.mode=$('mode').value;
  c.temps=$('temps').value.trim().split(/[,，;；\s]+/).map(s=>s?Number(s):NaN);
  return LIV.validate(c);
}
function alertMsg(s=''){$('alert').hidden=!s;$('alert').textContent=s}
function estimate(){
  try{
    const c=read(),n=c.count*c.temps.length;
    $('estimate').textContent=`${c.count} 点 × ${c.temps.length} 组  ·  虚拟时长 ${fmt(n*c.hold/1000)} s`;
    alertMsg();
  }catch(e){$('estimate').textContent='请检查扫描设置';alertMsg(e.message)}
}
function start(demo=false){
  let c;
  try{c=read()}catch(e){alertMsg(e.message);return}
  clearReplay();cancelAnimationFrame(frame);
  scan=new LIV.Scan(c);scan.started=new Date();scan.speed=$('speed').value;scan.seq=++serial;events=[];active=0;page=0;focusIndex=null;tab='results';
  log(`${demo?'默认样例':'启动扫描'} · ${LIV.modes[c.mode]} · ${c.temps.join(' / ')} °C · 种子 ${c.seed}`);
  alertMsg();
  if(!demo&&narrow.matches)adjustRail();if(demo||+$('speed').value===0)advance(scan.total);
  else {advance(1);play()}
}
function advance(target){
  const c=scan.c;
  try{
    while(scan.index<target){
      active=Math.floor(scan.index/c.count);
      if(scan.index%c.count===0)log(`温度设定 ${current().t} °C · 开始采样`);
      scan.next();
      if(current().fit)log(`${current().t} °C · ${c.count} 点 · ${current().fit.flags.join(' / ')||'正常'} · 电流归零`);
    }
    if(scan.status==='done'){
      log('扫描完成 · 输出已关闭');
      active=Math.max(0,scan.groups.findIndex(g=>g.t===25));
      page=0;
    }
  }catch(e){scan.stop('error');alertMsg(e.message);log('采样失败 · 输出关闭')}
  focusIndex=null;render();
}
function play(){
  epoch=performance.now();offset=scan.index;
  let last=0;
  function tick(now){
    if(scan.status!=='running')return;
    const goal=Math.min(scan.total,offset+Math.floor((now-epoch)*Number($('speed').value)/scan.c.hold));
    if(goal>scan.index&&(now-last>=45||goal===scan.total)){advance(goal);last=now}
    if(scan.status==='running')frame=requestAnimationFrame(tick);
  }
  frame=requestAnimationFrame(tick);
}
$('setup').onsubmit=e=>{
  e.preventDefault();
  if(scan.status==='running'){cancelAnimationFrame(frame);scan.pause();log('暂停 · 输出已关闭');render()}
  else if(scan.status==='paused'){scan.resume();log('继续扫描');render();play()}
  else start();
};
$('stop').onclick=()=>{cancelAnimationFrame(frame);scan.stop();log('手动停止 · 未完成的温度组不拟合 · 输出已关闭');render()};
$('reset').onclick=reset;$('params').oninput=estimate;
function render(){
  const {c,groups,index,total,status,source}=scan,g=current(),f=g.fit;
  $('params').disabled=busy();$('reset').disabled=busy();
  $('stop').disabled=!busy();
  syncHistory();
  $('quick').hidden=!busy();
  $('quickPause').textContent=status==='paused'?'继续':'暂停';
  $('print').disabled=busy()||!index;
  $('seek').disabled=$('replay').disabled=busy()||g.rows.length<2;
  $('seek').max=Math.max(0,g.rows.length-1);
  $('session').textContent='记录 '+String(scan.seq).padStart(2,'0')+'　·　'+index+' 点';
  $('curveHint').textContent=busy()?'当前温度 '+g.t+' °C':f?.flags.length?'当前组需复核':'选中温度 '+g.t+' °C';
  $('curveHint').className=f?.flags.length?'warn':'';
  $('go').innerHTML=status==='running'?'暂停扫描':status==='paused'?'继续扫描':'<svg><use href="#play"/></svg>开始扫描';
  $('export').disabled=busy()||!index;
  $('counter').textContent=index+' / '+total;
  $('progress').value=100*index/total;
  const device=(id,k,v)=>$(id).innerHTML=`<span>${k}</span><b>${v}</b>`;
  device('source','电流源表',source.enabled?fix(source.i)+' mA':'已归零 · 0 mA');
  device('meter','光功率计',source.enabled?fix(g.rows.at(-1)?.p,3)+' mW':'待机');
  device('tec',busy()?'温控器':'末次设定温度',groups[Math.max(0,Math.ceil(index/c.count)-1)].t+' °C');
  $('state').textContent=states[status];$('state').className='pill'+(['stopped','error'].includes(status)?' bad':'');
  $('context').textContent=`${LIV.modes[c.mode]}　·　${c.start}–${c.end} mA　·　步长 ${c.step} mA　·　驻留 ${c.hold} ms　·　种子 ${c.seed}`;
  $('legend').innerHTML=groups.map(({t},k)=>`<button style="--color:${colors[k]};--pattern:${['dashed','solid','dotted','dashed','dotted'][k]}" data-k="${k}" class="${k===active?'active':''}" aria-pressed="${k===active}" ${busy()?'disabled':''}><i></i>${t} °C</button>`).join('');
  const values=[['阈值电流',f?.threshold,2,'mA'],['斜率效率',f?.slope,4,'W/A'],['峰值光功率',f?.peak,2,'mW'],['终点电压',f?.voltage,3,'V']];
  $('metrics').innerHTML=values.map(([title,value,k,unit])=>`<div class="metric">${title} · ${g.t} °C<strong>${fix(value,k)}<em>${unit}</em></strong></div>`).join('');
  const n=groups.filter(r=>r.fit?.flags.length).length;
  $('countFlag').textContent=n?`${n} 组需复核`:`已完成 ${groups.filter(g=>g.fit).length} / ${groups.length} 组`;
  $('countFlag').className=n?'warn':'';
  graphs();table();
}
function table(){
  document.querySelectorAll('[data-tab]').forEach(e=>e.classList.toggle('on',e.dataset.tab===tab));
  const gs=scan.groups,g=current(),f=g.fit;
  let head,body,note;
  const cells=(row,tag='td')=>row.map(s=>`<${tag}>${s}</${tag}>`).join('');
  if(tab==='results'){
    head=['温度','阈值 / mA','斜率 / (W/A)','峰值 / mW','终点 / V','RMSE / mW','判定'];
    body=gs.map(({t,rows,fit:r},k)=>{
      const label=r?r.flags.join('、')||'正常':rows.length?busy()?'采集中':'未完成':'未采集';
      return `<tr data-k="${k}" class="${k===active?'selected':''}">${cells([`<i style="color:${colors[k]}"></i>${t} °C`,fix(r?.threshold,3),fix(r?.slope,4),fix(r?.peak,3),fix(r?.voltage,3),fix(r?.rms,4),`<span class="${!r?'':r.flags.length?'warn':'ok'}">${label}</span>`])}</tr>`;
    }).join('');
    const valid=gs.filter(h=>h.fit?.threshold!=null).sort((a,b)=>a.t-b.t);
    const lo=valid[0],hi=valid.at(-1),delta=(x,n)=>(x>0?'+':'')+fix(x,n);
    if(!f)note=scan.status==='paused'?'已暂停，当前组尚未拟合。':busy()?'扫描进行中，完成当前温度组后计算参数。':'这组扫描未完成，保留已采集的原始数据。';
    else if(f.threshold===null)note=`${g.t} °C · ${f.flags.join('、')}。本组不报告阈值和斜率效率。`;
    else if(f.flags.length)note=`${g.t} °C · ${f.flags.join('、')}。斜率取自 ${fix(f.post.lo,1)}–${fix(f.post.hi,1)} mA，需复核异常区段。`;
    else if(valid.length>1)note=`${lo.t} → ${hi.t} °C　阈值电流 ${delta(hi.fit.threshold-lo.fit.threshold,2)} mA　·　斜率效率 ${delta(100*(hi.fit.slope/lo.fit.slope-1),1)}%`;
    else note=`阈后拟合区间 ${fix(f.post.lo,2)}–${fix(f.post.hi,2)} mA，共 ${f.post.n} 点。`;
  }else if(tab==='raw'){
    head=['编号','虚拟时间 / ms','温度 / °C','设定 / mA','回读 / mA','电压 / V','光功率 / mW'];
    const pages=Math.max(1,Math.ceil(g.rows.length/50));
    page=busy()?pages-1:Math.min(page,pages-1);
    body=g.rows.slice(page*50,page*50+50).map((r,j)=>`<tr data-sample="${page*50+j}" class="${page*50+j===pinned?'selected':''}">${cells([r.id,r.ms,r.t,r.set,fix(r.i,4),fix(r.v,5),r.p===null?'缺测':fix(r.p,5)])}</tr>`).join('');
    note=`<div class="line"><button id="prev" ${!page||busy()?'disabled':''}>上一页</button>${g.t} °C · ${g.rows.length} 点 · ${page+1} / ${pages}<button id="next" ${page===pages-1||busy()?'disabled':''}>下一页</button></div>`;
  }else{
    head=['虚拟时间 / ms','事件'];
    body=events.map(e=>'<tr>'+cells(e)+'</tr>').join('');
    note='虚拟时钟只累计各点的驻留时间。';
  }
  $('table').innerHTML=`<table><thead><tr>${cells(head,'th')}</tr></thead><tbody>${body}</tbody></table>`;
  $('note').innerHTML=note;
  if(tab==='raw'){
    $('prev').onclick=()=>{page--;table();$('table').scrollTop=0};
    $('next').onclick=()=>{page++;table();$('table').scrollTop=0};
  }
  if(busy()&&tab!=='results')$('table').scrollTop=$('table').scrollHeight;
}
document.addEventListener('click',e=>{
  const t=e.target.closest('[data-tab]'),k=e.target.closest('[data-k]');
  if(t){tab=t.dataset.tab;page=0;table();$('table').scrollTop=0}
  if(k&&!busy()){clearReplay();active=+k.dataset.k;focusIndex=null;page=0;render();$('table').scrollTop=0}
  if(!e.target.closest('.popup'))$('menu').hidden=true;
});
function scale(low,high,ticks){
  const raw=(high-low)/ticks,unit=10**Math.floor(Math.log10(raw));
  const inc=unit*[1,1.5,2,2.5,3,4,5,6,8,10].find(v=>v*unit>=raw-1e-10);
  const min=Math.floor(low/inc)*inc,max=Math.ceil(high/inc-1e-8)*inc;
  const marks=Array.from({length:Math.round((max-min)/inc)+1},(_,k)=>min+k*inc);
  return {min,max,marks};
}
let panels=[];
function graphs(){
  const c=scan.c,rows=scan.groups.flatMap(g=>g.rows);
  const max=(k,base)=>rows.reduce((v,r)=>Math.max(v,r[k]??0),base);
  const ranges={i:[c.start,c.end],v:[0,max('v',.6)*1.01],p:[0,max('p',.1)*1.04]};
  const axis={i:'电流 (mA)',p:'光功率 (mW)',v:'电压 (V)'};
  function chart(id,h,v){
    const el=$(id),w=el.clientWidth,H=el.clientHeight;
    if(!w||!H)return;
    const l=39,r=w-16,u=27,b=H-40;
    const xs=scale(...ranges[h],w<330?4:w<420?5:8),ys=scale(...ranges[v],H<235?4:6);
    const x=a=>l+(r-l)*(a-xs.min)/(xs.max-xs.min),y=a=>b-(b-u)*(a-ys.min)/(ys.max-ys.min);
    const line=(x1,y1,x2,y2,stroke='#eaecef',extra='')=>`<line x1="${x1}" x2="${x2}" y1="${y1}" y2="${y2}" stroke="${stroke}" ${extra}/>`;
    const txt=(X,Y,s,anchor='middle',attr='')=>`<text x="${X}" y="${Y}" text-anchor="${anchor}" ${attr}>${s}</text>`;
    let out=txt(0,14,axis[v],'start')+txt((l+r)/2,H-3,axis[h]);
    for(const a of xs.marks)out+=line(x(a),u,x(a),b,'var(--grid)')+txt(x(a),b+18,fmt(a));
    for(const a of ys.marks)out+=line(l,y(a),r,y(a),'var(--grid)')+txt(l-8,y(a)+4,fmt(a),'end');
    out+=line(l,b,r,b,'var(--border)')+line(l,u,l,b,'var(--border)');
    const g=current(),f=g.fit;
    if(v==='p'&&f?.post&&$('showfit').checked){
      const a=x(f.post.lo),z=x(f.post.hi);
      out+=`<rect x="${a}" y="${u}" width="${z-a}" height="${b-u}" fill="${colors[active]}" opacity=".055"/>`;
    }
    const indices=scan.groups.map((_,k)=>k).filter(k=>k!==active).concat(active);
    for(const k of indices){
      let path='',move=true;
      for(const row of scan.groups[k].rows){
        if(row[v]===null){move=true;continue}
        path+=(move?'M':'L')+x(row[h]).toFixed(2)+' '+y(row[v]).toFixed(2);move=false;
      }
      out+=`<path class="trace" stroke-dasharray="${['8 3','none','3 3','10 4 2 4','2 3 6 3'][k]}" d="${path}" stroke="${colors[k]}" opacity="${k===active?1:.85}" fill="none" stroke-linecap="round" stroke-linejoin="round" stroke-width="${k===active?2.7:2.1}"/>`;
    }
    if(v==='p'&&f?.post&&$('showfit').checked){
      const a=x(f.threshold),z=y(f.post.m*f.threshold+f.post.b);
      out+=line(a,u+7,a,b,colors[active],'stroke-dasharray="4 4"');
      const pos=Math.max(l+48,Math.min(a,r-47));
      out+=`<rect x="${pos-46}" y="${u-6}" width="92" height="22" rx="5" fill="${colors[active]}"/>`+txt(pos,u+9,'Ith '+fix(f.threshold)+' mA','middle','style="fill:white;font-weight:600"');
      for(const q of [f.base,f.post]){
        out+=line(x(q.lo),y(q.m*q.lo+q.b),x(q.hi),y(q.m*q.hi+q.b),'#163448','stroke-dasharray="4 4" stroke-width="1.6"');
      }
      out+=`<circle cx="${a}" cy="${z}" r="4.1" stroke="${colors[active]}" fill="white" stroke-width="2"/>`;
    }
    if(f)for(const m of f.marks){
      const row=g.rows.find(q=>q.id===m);
      const electrical=m===g.rows.at(-1).id&&f.flags.includes('高电流区微分电阻偏大');
      if(!row||(electrical?v==='p':v!=='p'))continue;
      const X=x(row[h]),Y=y(row[v]??0);
      out+=`<circle cx="${X}" cy="${Y}" r="4.5" fill="#d64e38" stroke="white" stroke-width="1.5"/>`;
    }
    el.innerHTML=`<svg class="graph" viewBox="0 0 ${w} ${H}" aria-label="${axis[h]} 与 ${axis[v]}"><g>${out}</g><g class="cursor" pointer-events="none"></g></svg>`;
    el.onpointermove=e=>{
      if(busy()||playing)return;
      const rect=el.getBoundingClientRect(),px=e.clientX-rect.left,py=e.clientY-rect.top;
      let nearest=null,d=Infinity;
      g.rows.forEach((row,k)=>{
        const dist=h==='i'?Math.abs(x(row.i)-px):Math.hypot(x(row[h])-px,y(row[v])-py);
        if(dist<d){nearest=k;d=dist}
      });
      focusIndex=nearest;cursor();
    };
    el.onpointerleave=()=>{if(!playing){focusIndex=pinned;cursor()}};
    return row=>{
      let s='';
      if(row&&focusIndex!==null){
        const X=x(row[h]),Y=y(row[v]);
        s=line(X,u,X,b,'#8393a5','stroke-dasharray="3 4"');
        if(row[v]!==null)s+=line(l,Y,r,Y,'#a2b3c0','stroke-dasharray="3 4"')+`<circle cx="${X}" cy="${Y}" r="5" fill="${colors[active]}" stroke="white" stroke-width="2"/>`;
      }
      el.querySelector('.cursor').innerHTML=s;
    };
  }
  panels=[chart('light','i','p'),chart('elec',swap?'i':'v',swap?'v':'i')];
  cursor();
}
function cursor(){
  const g=current(),row=g.rows.at(focusIndex??-1);
  panels.forEach(p=>p?.(row));
  const pos=focusIndex??(g.rows.length-1);
  $('seek').value=Math.max(0,pos);
  $('position').textContent=(pos+1)+' / '+g.rows.length;
  $('point').innerHTML=!row?'等待采样':`<span style="color:${colors[active]}"><i></i> ${g.t} °C</span><span class="sampleId">#${row.id}</span><span>I <b>${fix(row.i,3)} mA</b></span><span>V <b>${fix(row.v,4)} V</b></span><span>L <b>${row.p===null?'缺测':fix(row.p,3)+' mW'}</b></span><span class="sampleTime">${row.ms} ms</span>`;
}
$('showfit').onchange=graphs;
$('swap').onclick=()=>{swap=!swap;$('axisName').textContent=swap?'V–I':'I–V';$('swap').textContent='切换至 '+(swap?'I–V':'V–I');graphs()};
$('export').onclick=()=>$('menu').hidden=!$('menu').hidden;
document.onkeydown=e=>{if(e.key==='Escape')$('menu').hidden=true};
$('menu').onclick=e=>{
  const key=e.target.dataset.save;
  $('menu').hidden=true;
  if(!key)return;
  if(key==='print'){clearReplay();tab='results';focusIndex=null;render();window.print();return}
  const json=key==='json';
  const blob=new Blob([json?JSON.stringify({...LIV.snapshot(scan),started:scan.started.toISOString(),events:events.map(([ms,message])=>({ms,message}))},null,2):'\ufeff'+(key==='rows'?LIV.rowsCSV(scan):LIV.summaryCSV(scan))],{type:json?'application/json':'text/csv;charset=utf-8'});
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);
  a.download=`LIV-SIM-${scan.seq}-${scan.c.mode}-${scan.c.seed}-${key}.${json?'json':'csv'}`;
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),15000);
};
$('guide').innerHTML=[["参数提取判读","算法局部搜索拐点，对阈前和阈后数据分别做最小二乘拟合，以残差平方和最小确定交点作为 Ith，阈后斜率即为斜率效率（mW/mA = W/A）。正常 25 °C 样例的参考值为 15.012 mA 和 0.3200 W/A。"],["有效扫描条件","为保证拟合准确，建议从 0 mA 起扫并越过阈值至少 15 mA。遇到光功率读数缺失、拟合不可靠或扫描区间不足时，界面不报告阈值电流和斜率效率，但会保留原始采样点。"],["高电流区异常","高电流热回落、光功率计饱和与光功率突降只在扫到对应区段时才可见。只要阈值附近数据稳定，系统仍会保留该区间的可靠拟合结果。"],["启发式规则边界","异常识别只依据当前采样数据，涵盖无明显激射、强光功率噪声与串联电阻过大等场景，且异常只在扫到对应区段时才可见。判定属于教学启发式规则，无法确诊器件物理根因。"]].map(([a,b])=>`<b>${a}</b><p>${b}</p>`).join('');
$('info').onclick=()=>$('help').showModal();$('close').onclick=()=>$('help').close();
$('quickPause').onclick=()=>$('go').click();
$('quickStop').onclick=()=>$('stop').click();
const records=[];
let serial=0,playing=0,pinned=null;
function syncHistory(){
  const select=$('history');
  select.disabled=busy();
  if(busy()){
    if(!select.querySelector('[value="live"]'))select.add(new Option('正在采集…','live'));
    select.value='live';select.selectedOptions[0].textContent=scan.status==='paused'?'已暂停':'正在采集…';
    return;
  }
  if(!records.some(entry=>entry.scan===scan)){
    records.unshift({scan,events});
    if(records.length>20)records.pop();
    select.replaceChildren(...records.map(({scan:s})=>{
      const time=s.started.toTimeString().slice(0,8);
      return new Option(String(s.seq).padStart(2,'0')+'   '+time+'   '+LIV.modes[s.c.mode]+(s.status==='done'?'':' · '+states[s.status]),s.seq);
    }));
  }
  select.value=scan.seq;
}
$('history').onchange=e=>{
  if(busy())return;
  const saved=records.find(r=>r.scan.seq===Number(e.target.value));
  if(!saved)return;
  clearReplay();scan=saved.scan;events=saved.events;
  active=Math.max(0,scan.groups.findIndex(g=>g.t===25&&g.rows.length));
  tab='results';page=0;
  for(const k of keys)$(k).value=scan.c[k];
  $('temps').value=scan.c.temps.join(', ');$('mode').value=scan.c.mode;$('speed').value=scan.speed;
  estimate();render();$('table').scrollTop=0;
};
function halt(){
  clearInterval(playing);playing=0;
  $('replay').innerHTML='<svg><use href="#play"/></svg>回放';
}
function clearReplay(){
  halt();pinned=null;focusIndex=null;
}
function seekTo(n){
  if(busy()||!current().rows[n])return;
  pinned=focusIndex=n;cursor();
  if(tab!=='raw')return;
  if(page!==Math.floor(n/50)){page=Math.floor(n/50);table()}
  const body=$('table');
  body.querySelector('.selected')?.classList.remove('selected');
  const row=body.querySelector('[data-sample="'+n+'"]');
  if(!row)return;
  row.classList.add('selected');
  const r=row.getBoundingClientRect(),box=body.getBoundingClientRect();
  if(r.top<box.top+32||r.bottom>box.bottom)body.scrollTop+=r.top-box.top-box.height/2;
}
$('replay').onclick=()=>{
  if(playing){halt();return}
  const last=current().rows.length-1;
  if(last<=0||busy())return;
  seekTo(pinned===null||pinned>=last?0:pinned);
  $('replay').innerHTML='<svg viewBox="0 0 24 24"><path d="M8 5v14M16 5v14" stroke-width="3"/></svg>暂停';
  const stride=Math.max(1,Math.ceil(last/300));
  playing=setInterval(()=>{seekTo(Math.min(last,pinned+stride));if(pinned>=last)halt()},40);
};
$('seek').oninput=()=>{halt();seekTo(Number($('seek').value))};
$('table').addEventListener('click',e=>{
  const r=e.target.closest('[data-sample]');
  if(!r||busy())return;
  halt();seekTo(Number(r.dataset.sample));
});
$('print').onclick=()=>document.querySelector('[data-save=print]').click();
$('fold').onclick=()=>{
  document.body.classList.toggle('folded');
  $('fold').setAttribute('aria-expanded',!document.body.classList.contains('folded'));
};
$('history').parentElement.title='本次会话最近 20 条记录，关闭窗口后清空';

const narrow=matchMedia('(max-width:900px)');
function adjustRail(){
  document.body.classList.toggle('folded',narrow.matches);
  $('fold').setAttribute('aria-expanded',String(!narrow.matches));
}
narrow.addEventListener('change',adjustRail);adjustRail();
reset();start(true);
const observer=new ResizeObserver(graphs);
observer.observe($('light'));observer.observe($('elec'));
window.onbeforeprint=graphs;window.onafterprint=graphs;



