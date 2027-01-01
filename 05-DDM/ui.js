'use strict';
const $=id=>document.getElementById(id);
const escapeHTML=s=>String(s??'—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const names=['CMIS · 8 通道低功率','SFP · 低功率','QSFP · 4 通道正常','SFP · 边界值','CMIS · 缺少阈值','CMIS · 倍率异常','SFP · 数据截断','SFP · 正常'];
const type=s=>s.includes('告警')?'bad':s.includes('预警')?'warn':s==='正常'?'good':'quiet';
const badge=s=>'<span class="badge '+type(s)+'">'+s+'</span>';
let data,source,current,selection,unit='dBm',view='home';
const fmt=(r,num=r.value,show=false)=>DDM.format(r,num,unit,show);
const row=(key,lane)=>data.rows.find(r=>r.key===key&&r.lane===lane);
const ch=l=>'CH '+String(l).padStart(2,'0');
let focusLane;
const laneRows=l=>['bias','tx','rx'].map(k=>row(k,l));
function severity(l){
 return laneRows(l).sort((a,b)=>['good','quiet','warn','bad'].indexOf(type(b.status))-['good','quiet','warn','bad'].indexOf(type(a.status)))[0];
}
function setFocus(l){
 if(!$('sim').hidden||!data.lanes.includes(l))return;
 focusLane=l;render();closeSide();
}
function instruments(m,rows,s){
 const simMode=!$('sim').hidden;
 if(simMode)focusLane=Number($('lane').value);
 if(!data.lanes.includes(focusLane))focusLane=data.lanes.find(l=>type(severity(l).status)==='bad')??data.lanes.find(l=>type(severity(l).status)==='warn')??data.lanes[0];
 const meta=[['厂商',m.vendor],['型号',m.part],['序列号',m.serial],['封装',m.form],['协议',m.protocol+' '+(m.revision||'')]];
 $('identity').innerHTML='<h2>模块信息</h2><dl>'+meta.map(([k,v])=>'<dt>'+k+'</dt><dd>'+escapeHTML(v)+'</dd>').join('')+'</dl>';
 $('count').textContent=data.lanes.length+' 通道';
 if(!simMode)$('channels').innerHTML=data.lanes.map(l=>'<button data-lane="'+l+'" aria-pressed="'+(l===focusLane)+'">'+ch(l)+badge(severity(l).status)+'</button>').join('');
 const all=rows.slice(0,2).concat(focusLane?laneRows(focusLane):[]);
 $('stats').innerHTML=all.map((r,i)=>'<div><span>'+['模块温度','供电电压','偏置电流','发射功率 Tx','接收功率 Rx'][i]+(i>1?' <em>'+ch(focusLane)+'</em>':'')+'</span><strong class="'+type(r.status)+'">'+fmt(r)+'<small>'+(r.unit==='mW'?unit:r.unit)+'</small></strong></div>').join('');
 $('status').className=type(s.status);
 $('status').textContent='诊断'+s.status;
 $('context').textContent=simMode?'软件仿真 · 未连接实机':source.startsWith('模拟')?'模拟样本 · 离线诊断':'本地文件 · 离线诊断';
 $('scope').textContent=simMode?'软件仿真 · 未连接实机':'本地解析 · 文件不上传';
}
function analysisPanel(){
 if(!focusLane||!$('sim').hidden)return '';
 const rails=laneRows(focusLane).map(r=>{
  const cv=x=>x==null?null:r.unit==='mW'&&unit==='dBm'?DDM.toDbm(x):x;
  const v=cv(r.value),th=(r.thresholds||[]).map(cv),[hi,lo,hw,lw]=th;
  const name=r.key==='bias'?'偏置电流':r.key.toUpperCase()+' 光功率';
  const label='<span>'+name+' <b>'+fmt(r,r.value,true)+'</b></span>';
  if(th.length!==4||!Number.isFinite(hi)||!Number.isFinite(hw)||!Number.isFinite(lw)||(lo!==-Infinity&&!Number.isFinite(lo))||hi<=lo||v==null)
   return '<div class="rail">'+label+'<div class="muted">'+escapeHTML(r.reason||'缺少有效阈值')+'</div>'+badge(r.status)+'</div>';
  const finiteVals=[hi,hw,lw,lo,v].filter(Number.isFinite);
  const floor=Math.min(...finiteVals)-10;
  const loPlot=Number.isFinite(lo)?lo:floor;
  const min=Math.min(loPlot,Number.isFinite(v)?v:loPlot),max=Math.max(hi,Number.isFinite(v)?v:hi);
  const pos=n=>n===-Infinity?0:7+86*(n-min)/(max-min||1);
  const mark=(x,t)=>'<i class="'+t+'" style="left:'+pos(x)+'%"></i>';
  return '<div class="rail">'+label+'<div class="track"><div class="band" style="left:'+pos(lw)+'%;width:'+(pos(hw)-pos(lw))+'%"></div>'+mark(lw,'caution')+mark(hw,'caution')+mark(loPlot,'edge')+mark(hi,'edge')+mark(v,'pin '+type(r.status))+
    '<small style="left:'+pos(loPlot)+'%">'+fmt(r,r.thresholds[1])+'</small><small style="left:'+pos(hi)+'%">'+fmt(r,r.thresholds[0])+'</small></div>'+badge(r.status)+'</div>';
 }).join('');
 return '<section class="analysis"><div class="head"><h2>'+ch(focusLane)+' · 读数与阈值</h2><div class="legend"><span><i class="point"></i>当前读数</span><span><i class="orange"></i>预警线</span><span><i class="red"></i>告警线</span></div></div>'+rails+'</section>';
}
function closeSide(){
 $('side').classList.remove('shown');$('shade').hidden=true;$('drawer').setAttribute('aria-expanded','false');
}
$('drawer').onclick=()=>{
 $('side').classList.add('shown');$('shade').hidden=false;$('drawer').setAttribute('aria-expanded','true');
};
$('shade').onclick=closeSide;
window.addEventListener('keydown',e=>{if(e.key==='Escape')closeSide()});
window.matchMedia('(max-width:800px)').onchange=closeSide;
for(const id of ['channels','panel'])$(id).addEventListener('click',e=>{
 const target=e.target.closest('[data-lane]');
 if(target)setFocus(Number(target.dataset.lane));
});

function chart(){
 const values=data.rows.filter(r=>r.unit==='mW');
 const convert=x=>x==null?null:unit==='dBm'?DDM.toDbm(x):x;
 const ref=convert(values.find(r=>r.key==='rx')?.thresholds?.[1]);
 const range=[...values.map(r=>convert(r.value)),ref].filter(Number.isFinite);
 const lo=Math.min(0,...range),hi=Math.max(0,...range);
 const step=Math.max(unit==='dBm'?1:0.0001,10**Math.floor(Math.log10((hi-lo||1)/4)));
 const delta=Math.ceil((hi-lo||1)/4/step)*step;
 const min=Math.floor(lo/delta-(lo<0?0.2:0))*delta, max=Math.max(min+delta*4,Math.ceil(hi/delta)*delta);
 const y=v=>29+256*(max-v)/(max-min);
 const slots=486/Math.max(1,data.lanes.length);
 const grid=[];
 for(let i=0;i<=Math.round((max-min)/delta);i++){
   const v=min+i*delta,yy=y(v);
   grid.push('<text x="42" y="'+(yy+5)+'" text-anchor="end" fill="#62788a">'+Number(v.toFixed(4))+'</text><path stroke="#e1eaf0" d="M52 '+yy+'H544"/>');
 }
 const bars=data.lanes.map((l,i)=>{
   const mid=54+slots*(i+.5);
   const w=Math.min(34,slots*.27);
   return '<g data-lane="'+l+'">'+(l===focusLane?'<rect x="'+(mid-slots/2+1)+'" width="'+(slots-2)+'" y="24" height="264" fill="#105DCE" opacity=".065"/>':'')+['tx','rx'].map((key,j)=>{
     const r=row(key,l),v=convert(r.value),x=mid+(j?1:-1)*(w/2+2);
     const col=type(r.status)==='bad'?'#d85145':type(r.status)==='warn'?'#c77a14':j?'#62a7eb':'#154eab';
     if(!Number.isFinite(v))return '<text x="'+x+'" y="273" fill="'+col+'" text-anchor="middle">'+(v==null?'—':'−∞')+'</text>';
     const yy=y(v);
     const h=285-yy;
     return '<g><title>'+ch(l)+' '+key.toUpperCase()+' · '+fmt(r,r.value,true)+'</title><rect x="'+(x-w/2)+'" y="'+Math.min(283,yy)+'" width="'+w+'" height="'+Math.max(2,h)+'" rx="2" fill="'+col+'"/>'+(j?'<rect x="'+(x-w/2)+'" y="'+Math.min(283,yy)+'" width="'+w+'" height="'+Math.max(2,h)+'" rx="2" fill="url(#rxHatch)"/>':'')+'</g>';
   }).join('')+'<text x="'+mid+'" y="310" text-anchor="middle" fill="#577084">'+ch(l).slice(3)+'</text></g>';
 }).join('');
 const line=Number.isFinite(ref)?'<path d="M52 '+y(ref)+'H544" stroke="#cd4c3a" stroke-dasharray="5 5" stroke-width="1.8"/>':'';
 const refText=ref==null?'未提供有效阈值':fmt(values.find(r=>r.key==='rx'),values.find(r=>r.key==='rx').thresholds[1],true);
 return '<section class="card"><div class="head"><h2>通道光功率 <small class="muted">/ '+unit+'</small></h2><div class="legend"><span><i></i>Tx</span><span><i class="rx"></i>Rx</span><span><i class="limit"></i>Rx 低告警</span></div></div><div class="plot"><svg role="img" aria-label="发射与接收光功率分组图" viewBox="0 0 560 328" font-size="15"><defs><pattern id="rxHatch" width="6" height="6" patternUnits="userSpaceOnUse"><path d="M-1 1L1 -1 M0 6L6 0 M5 7L7 5" stroke="white" stroke-width="1.4" opacity=".78"/></pattern></defs>'+grid.join('')+bars+line+'</svg></div><div class="hint"><b>Rx 低告警阈值</b>　'+refText+'　 ·　红色表示告警，橙色表示预警</div></section>';
}
function table(head,headers,body,detail=false){
 return '<section class="card '+(detail?'detail':'')+'"><div class="head">'+head+'</div><div class="scroll"><table><thead><tr>'+headers.map(h=>'<th>'+h+'</th>').join('')+'</tr></thead><tbody>'+body+'</tbody></table></div></section>';
}
function home(){
 const list=data.lanes.map(l=>{
   const tr=['bias','tx','rx'].map(k=>row(k,l));
   const worst=severity(l);
   return '<tr data-lane="'+l+'" class="'+(l===focusLane?'selected ':'')+(type(worst.status)==='bad'?'fault':'')+'"><td><strong>'+ch(l)+'</strong></td>'+tr.map(r=>'<td class="'+(type(r.status)==='bad'?'danger':'')+'" title="'+escapeHTML(r.reason||r.label+' · '+r.address)+'">'+fmt(r)+'</td>').join('')+'<td>'+badge(worst.status)+'</td></tr>';
 }).join('');
 const t=table('<h2>逐通道读数</h2><span class="muted">'+data.lanes.length+' 个媒体通道</span>',['通道','偏置 (mA)','Tx ('+unit+')','Rx ('+unit+')','状态'],list);
 return '<div class="grid">'+chart()+t+'</div>'+analysisPanel();
}
function details(){
 const body=data.rows.slice().sort((a,b)=>a.lane-b.lane).map(r=>{
  const raw=r.raw==null?'—':'0x'+r.raw.toString(16).toUpperCase().padStart(4,'0');
  const flagAddr=r.flagPairs?.map(([k,a,b])=>k+' ['+a+'].'+b).join(' / ')||'';
  const validFlags=r.flagPairs?.every(([k,a])=>data.pages[k]?.split(' ')[a-(k==='lower'||k==='A2'?0:128)]!=null);
  return '<tr><td>'+(r.lane?ch(r.lane)+' · ':'')+escapeHTML(r.label)+'</td><td>'+escapeHTML(r.address)+'</td><td>'+raw+'</td><td><strong>'+fmt(r,r.value,true)+'</strong></td>'+
   [1,3,2,0].map(i=>'<td title="'+escapeHTML(r.thresholdAddress)+'">'+(r.thresholds?fmt(r,r.thresholds[i]):'—')+'</td>').join('')+'<td>'+escapeHTML(r.reason||r.comparison||'无判据')+'</td><td title="'+escapeHTML(flagAddr)+'">'+(r.flags.join(' / ')||(!r.flagPairs||!validFlags||r.reason?'—':'未置位'))+'</td><td>'+badge(r.status)+'</td></tr>';
 }).join('');
 return table('<h2>阈值与模块标志</h2><span class="muted">阈值单位同读数 · 地址为十进制</span>',['测量项','寄存器','原码','当前读数','低告警','低预警','高预警','高告警','软件比较','模块标志','状态'],body,true);
}
function raw(){
 return '<section class="card"><div class="head"><h2>原始字节</h2><select id="page" aria-label="寄存器页">'+Object.keys(data.pages).sort((a,b)=>a==='lower'?-1:b==='lower'?1:a.localeCompare(b)).map(k=>'<option>'+k+'</option>').join('')+'</select></div><div class="raw"><pre id="bytes"></pre></div><div class="hint">左侧为十进制与十六进制地址，右侧为 ASCII。上半页从 128 开始。</div></section>';
}
function showBytes(){
 const k=$('page').value,base=k==='lower'||k.startsWith('A')?0:128;
 const bytes=data.pages[k].split(' ');
 const lines=['               '+Array.from({length:16},(_,i)=>DDM.hex(i)).join('  ')];
 for(let i=0;i<bytes.length;i+=16){
   const b=bytes.slice(i,i+16);
   lines.push(String(base+i).padStart(3,'0')+'  /  0x'+DDM.hex(base+i)+'    '+b.join('  ').padEnd(62)+'    '+b.map(h=>parseInt(h,16)).map(n=>n>=32&&n<127?String.fromCharCode(n):'.').join(''));
 }
 $('bytes').textContent=lines.join('\n');
}
function render(){
 const oldPage=$('page')?.value,expanded=$('more')?.hidden===false;
 const {meta:m,summary:s,rows}=data;
 instruments(m,rows,s);
 const lines=[...data.notes,...data.issues];
 $('notice').className=s.alarms?'bad':s.warnings||s.unknown||data.issues.length?'warn':'';
 $('notice').innerHTML='<div class="statusline"><strong>'+(s.alarms?s.alarms+' 项告警':s.warnings?s.warnings+' 项预警':s.status)+'</strong><span>'+escapeHTML(lines[0])+'</span>'+(lines.length>1?'<button id="expand">展开其余 '+(lines.length-1)+' 项 ↓</button>':'<button id="check">查看阈值 →</button>')+'</div><div hidden id="more">'+lines.slice(1).map(x=>'<div>'+escapeHTML(x)+'</div>').join('')+'</div>';
 if($('expand'))$('expand').onclick=()=>{$('more').hidden=!$('more').hidden;$('expand').textContent=$('more').hidden?'展开其余 '+(lines.length-1)+' 项 ↓':'收起 ↑'};
 if($('check'))$('check').onclick=()=>switchView('threshold');
 $('source').textContent=source+'　·　'+m.calibration+(m.biasMultiplier?' ×'+m.biasMultiplier:'')+(m.rxType?'　·　Rx '+m.rxType:'');
 $('panel').innerHTML=view==='home'?home():view==='raw'?raw():details();
 if(view==='raw'){if(oldPage&&data.pages[oldPage])$('page').value=oldPage;$('page').onchange=showBytes;showBytes()}
 if(expanded&&$('expand'))$('expand').click();
 $('units').style.visibility=view==='raw'&&$('sim').hidden?'hidden':'visible';
}
function switchView(v){
 view=v;
 document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.dataset.view===view));
 render();
}
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>switchView(b.dataset.view));
document.querySelectorAll('#units button').forEach(b=>b.onclick=()=>{
 unit=b.textContent;data=DDM.decode(current,selection,unit);document.querySelectorAll('#units button').forEach(x=>x.classList.toggle('active',x===b));render();
});
$('sample').innerHTML=Object.keys(demos).map((k,i)=>'<option value="'+k+'">'+names[i]+'</option>').join('')+'<option disabled value="custom">已导入本地文件</option>';
$('sample').onchange=()=>{
 const name=$('sample').value,v=demos[name];
 current=typeof v==='string'?DDM.fromHex(v):v;selection='auto';data=DDM.decode(current,selection,unit);
 focusLane=undefined;source='模拟样本　'+name;switchView('home');
};
$('open').onclick=()=>{$('error').textContent='';$('import').showModal()};
function load(bytes,name){
 const parsed=DDM.read(bytes,name);
 const next=DDM.decode(parsed,$('protocol').value,unit);
 if(!$('sim').hidden)$('simToggle').click();
 current=parsed;selection=$('protocol').value;
 focusLane=undefined;data=next;source='离线快照　'+name;$('sample').value='custom';$('import').close();switchView('home');
}
async function readFile(file){
 if(!file)return;
 try{
   if(file.size>1048576)throw Error('文件超过 1 MB');
   load(new Uint8Array(await file.arrayBuffer()),file.name);
 }catch(e){$('error').textContent='导入失败，保留上次结果。'+e.message}
 finally{$('file').value=''}
}
$('file').onchange=e=>readFile(e.target.files[0]);
$('drop').ondragover=e=>e.preventDefault();
$('drop').ondrop=e=>{e.preventDefault();readFile(e.dataTransfer.files[0])};
$('parse').onclick=()=>{try{load(new TextEncoder().encode($('paste').value),'粘贴内容.txt')}catch(e){$('error').textContent=e.message}};
$('save').onclick=()=>$('export').showModal();
function download(kind){
 const laneCountOverride=Number.isInteger(current.lanes)?current.lanes:current.laneCountOverride;
 const report={source,exportedAt:new Date().toISOString(),...data,laneCountOverride};
 const blob=new Blob([kind==='csv'?DDM.csv(data):JSON.stringify(report,null,2)],{type:kind==='csv'?'text/csv;charset=utf-8':'application/json'});
 const link=document.createElement('a');link.href=URL.createObjectURL(blob);
 link.download='DDM-'+(data.meta.serial||'snapshot').replace(/[^A-Za-z0-9_-]/g,'_')+'.'+kind;
 link.click();setTimeout(()=>URL.revokeObjectURL(link.href),10000);$('export').close();
}
for(const kind of ['json','csv'])$(kind).onclick=()=>download(kind);
window.addEventListener('beforeprint',()=>{$('panel').innerHTML=home()+details()});
window.addEventListener('afterprint',render);
$('print').onclick=()=>{$('export').close();window.print()};
$('sample').onchange();

