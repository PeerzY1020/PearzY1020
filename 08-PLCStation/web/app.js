const $=id=>document.getElementById(id)
const steps={0:'初始化',10:'等待来料',15:'自动上料',18:'到位检测',20:'夹具夹紧',30:'光纤对接',40:'自动测试',50:'结果判定',60:'接口退回',70:'选择料道',75:'松开夹具',80:'分拣出料',90:'故障锁定',95:'对接轴回零',96:'夹具回零'}
const alarms={101:'到位信号丢失',102:'夹具未到位',103:'接口未对接',104:'测试超时',105:'回执号不匹配',106:'退回超时',107:'分拣互锁异常',108:'松夹超时',199:'未知工步'}
const reasons=['达标','功率超限','消光比不足','检测到误码']
const cmds={1:'单件运行',2:'连续运行',3:'暂停',4:'恢复',5:'本件后停机',6:'异常复位',7:'解除注入',11:'到位信号丢失',12:'夹具卡滞',13:'测试超时',14:'对接卡滞',15:'回执错号',16:'接口原点丢失',17:'分拣互锁丢失',18:'松开到位丢失',21:'混合批次',22:'标准样品',23:'低功率样品',24:'误码样品',31:'切换来料状态'}
const no=v=>'OM-'+String(v).padStart(4,'0')
const move=(id,x,y,rot=0)=>$(id).style.transform='translate('+x+'px,'+y+'px) rotate('+rot+'deg)'
let live={phase:'正在连接'}, archive=null, replay=false, playing=false, sending=false, stopped=false
let timeline=[],frame=0, playBase=0, started=0, lastRows='', toastTimer,hover=null,points=[]
const fmt=t=>(t*.05).toFixed(2)
const time=t=>new Date(t).toLocaleTimeString('zh-CN',{hour12:false})
const label=s=>'S'+String(s.State).padStart(2,'0')+'　'+steps[s.State]
const desc=({msg})=>msg.replace(/S(\d+) · 工步切换/,(_,n)=>'S'+n+'　'+steps[n]).replace(/指令 (\d+)/,(_,n)=>cmds[n])
function notify(msg){
 $('toast').textContent=msg;$('toast').hidden=false
 clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').hidden=true,3000)
}
function controls(s){
 const k=s.State,lock=replay||!live.online||sending||stopped
 const enabled={1:k===10,2:k===10,3:k>=15&&k<=80,4:s.Paused,5:s.Continuous,6:k===90&&!s.Inject,7:s.Inject,31:k===10||k===15||s.FeedHold}
 $('pause').dataset.n=s.Paused?4:3;$('pause').textContent=s.Paused?'恢复运行':'暂停'
 $('feed').setAttribute('aria-checked',!!s.FeedHold)
 $('feed').firstChild.nodeValue=s.FeedHold?'恢复来料':'模拟缺料'
 $('profile').disabled=lock
 if(!sending&&document.activeElement!==$('profile'))$('profile').value=replay?'':21+(s.ProfileID||0)
 $('inj').textContent=replay?'只读':s.Inject?'已注入':'未注入'
 for(const b of document.querySelectorAll('[data-n]')){
   const n=+b.dataset.n,selected=n>=11&&n<=18&&s.Inject===n-10
   b.disabled=lock||!(enabled[n]??(k>=10&&k<=70&&!s.Inject))
   b.classList.toggle('selected',selected)
   if(n===6||n===7||b.id==='pause')b.classList.toggle('primary',!!enabled[n]&&(n!==3))
 }
}
function machine(s){
 const k=s.State,c=s['ClampAxis.Pos']||0,d=s['DockAxis.Pos']||0,r=s.Route||(s.OKGate?1:s.NGGate?2:0)
 move('upper',221,66+39*c/1000); move('lower',221,182-39*c/1000,180)
 move('beam',-86*(1-d/1000),0);move('gate',324,124,r===1?-43:r===2?43:0)
 const f=Math.min(1,(s.StepTicks||0)/16)
 let x=221,y=124
 if(k===15)x=52+169*f
 if(k===80){x=221+241*f;y+=(r===1?-73:73)*Math.max(0,Math.min(1,(x-324)/79))}
 $('unit').style.opacity=s.Occupied||k===15&&!s.FeedHold?'1':'0'
 move('unit',x,y)
 $('led').setAttribute('fill',s.TestRequest?'#6bf1bd':s.Alarm?'#ff8b71':'white')
 $('stroke').textContent=k==null?'':('夹紧 '+c/10+'%　对接 '+d/10+'%')
 const sensors=replay?{TestRequest:'测试请求',OKGate:'OK 料道',NGGate:'NG 料道'}:{Present:'产品到位',Closed:'夹紧',Docked:'对接',TestRequest:'测试请求',Home:'接口原点',Opened:'松夹'}
 $('signals').innerHTML=Object.entries(sensors).map(([key,name])=>'<span><i class="'+(s[key]?'on':'')+'"></i>'+name+' '+(s[key]??'—')+'</span>').join('')
 $('handshake').innerHTML=Object.entries({'请求号':s.RequestID,'回执号':s.ReplyID,'工步用时':k!=null?fmt(s.StepTicks)+' s':null,'测试请求':s.TestRequest==null?'—':s.TestRequest?'有效':'关闭'}).map(([name,val])=>'<span>'+name+'　<b>'+(val??'—')+'</b></span>').join('')
}
function plot(){
 const canvas=$('chart'),w=canvas.clientWidth,h=canvas.clientHeight,scale=devicePixelRatio
 if(!w||!h)return
 canvas.width=w*scale;canvas.height=h*scale
 const ctx=canvas.getContext('2d'),css=getComputedStyle(document.documentElement),color=v=>css.getPropertyValue('--'+v)
 ctx.scale(scale,scale);ctx.font='12px Segoe UI,Microsoft YaHei UI';ctx.fillStyle=color('muted')
 const L=39,R=w-14,T=17,B=h-34, end=points.at(-1)?.Tick||0
 const X=t=>R-(end-t)*(R-L)/300,Y=v=>B-v*(B-T)/1000
 function line(x,y,a,b){ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(a,b);ctx.stroke()}
 ctx.strokeStyle=color('grid')
 ctx.textAlign='right'
 for(let i=0;i<=100;i+=25){let y=Y(i*10);line(L,y,R,y);ctx.fillText(i+'%',L-6,y+4)}
 ctx.textAlign='center'
 for(let i=0;i<=15;i+=w<360?5:3){let x=X(end-i*20);line(x,T,x,B);ctx.fillText(i?'−'+i+' s':'0 s',x,B+21)}
 ctx.save();ctx.beginPath();ctx.rect(L,T-4,R-L+5,B-T+8);ctx.clip()
 for(const [key,col,dash] of [['ClampAxis.Pos','measure',[]],['DockAxis.Pos','reference',[6,4]]]){
  ctx.strokeStyle=ctx.fillStyle=color(col);ctx.lineWidth=2.2;ctx.setLineDash(dash)
  ctx.beginPath()
  for(const s of points)ctx.lineTo(X(s.Tick),Y(s[key]))
  ctx.stroke()
  if(points.length){ctx.beginPath();ctx.arc(R,Y(points.at(-1)[key]),3.6,0,2*Math.PI);ctx.fill()}
 }
 ctx.restore()
 const out=$('point');out.hidden=true
 if(hover!==null&&points.length){
  const p=points.reduce((a,b)=>Math.abs(X(a.Tick)-hover)<Math.abs(X(b.Tick)-hover)?a:b)
  ctx.strokeStyle=color('path');line(X(p.Tick),T,X(p.Tick),B)
  out.hidden=false;out.style.left=Math.max(0,Math.min(w-215,X(p.Tick)-100))+'px'
  out.textContent=fmt(p.Tick-end)+' s　夹紧 '+p['ClampAxis.Pos']/10+'%　对接 '+p['DockAxis.Pos']/10+'%'
 }
}
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
function rows(records,s){
 const filter=$('filter').value, matches=records.filter(r=>!filter||r[2]===filter)
 const signature=[live.runID,replay,records[0]?.[1],records[0]?.[2],records.length,filter,replay?s.PartNo:0,live.missedCount||0,!!live.incomplete,!!live.unknownGap].join('/')
 if(lastRows===signature)return
 lastRows=signature
 const isPart=r=>r[2]!=='RESTART'
 const totalParts=records.filter(isPart).length, matchedParts=matches.filter(isPart).length
 const gapNote=!replay&&live.incomplete
  ?(live.missedCount>0
   ?(live.unknownGap?' · 至少漏记 '+live.missedCount+' 件（重启前数量无法确认）':' · 漏记 '+live.missedCount+' 件（记录不完整）')
   :' · 重启后记录不完整（漏记数量无法确认）')
  :''
 $('count').textContent=matchedParts+' / '+totalParts+' 件'+(!replay&&records.length===80?' · 最近':'')+gapNote
 $('count').classList.toggle('ng',!replay&&!!live.incomplete)
 $('history').innerHTML=matches.map(([,n,r,tx,er,err,secs,reason])=>{
  const name=n===''||r==='RESTART'?'—':replay?'<button data-part="'+esc(n)+'" title="定位到该工件">'+esc(no(n))+'</button>':esc(no(n))
  const note=r==='ABORT'?'中断于 '+(steps[reason]||reason):(r==='MISSING'||r==='RESTART')?reason:(reasons[reason]||reason)
  return '<tr class="'+(replay&&+n===s.PartNo?'chosen':'')+'"><td>'+name+'</td><td>'+esc(tx||'—')+'</td><td>'+esc(er||'—')+'</td><td>'+esc(err===''?'—':err)+'</td><td>'+esc(secs||'—')+'</td><td class="'+esc(String(r).toLowerCase())+'">'+esc(r)+'</td><td>'+esc(note)+'</td></tr>'
 }).join('')||'<tr><td colspan="7" class="empty">'+(filter?'没有符合条件的记录':'等待首件完成')+'</td></tr>'
}
function render(){
 const s=(replay?archive?.samples[frame]:live.data)||{},k=s.State,ready=replay||live.online
 const fail=!live.online&&(!!live.data||/失败|中断|停止/.test(live.phase))
 $('link').textContent=replay?'验收回放 · 只读':live.online?'仿真在线':fail?'未连接':'连接中'
 $('link').className=replay?'':live.online?'on':fail?'fail':''
 $('mode').textContent=replay?'只读':!ready?'未就绪':s.Alarm?'报警锁定':s.Paused?'已暂停':s.FeedHold&&k===15?'等待补料':s.Continuous?'连续运行':k===10?'就绪':k>=95?'复位中':k===0?'初始化':'单件运行'
 $('step').textContent=ready?label(s)+(s.Paused?' · 已暂停':''):live.data?'数据已过期':'连接状态'
 $('serial').textContent=s.Occupied?no(s.PartNo):s.LastNo?'上次 '+no(s.LastNo):k===15?'上料中':''
 $('notice').className=!ready?fail?'error':'':s.Alarm?'error':s.Inject||s.FeedHold||s.Paused?'warn':''
 $('alert').textContent=!ready?live.phase:s.Alarm?'E'+s.Alarm+' '+alarms[s.Alarm]+' · S'+s.FaultStep+(replay?' · 该工件中断隔离':s.Inject?'　先解除注入，再执行异常复位。':'　请复位，中断件将隔离。'):s.Inject?'已注入「'+cmds[s.Inject+10]+'」'+(k===10?'，启动单件以观察报警。':''):s.FeedHold?'来料已暂停，点击恢复来料继续。':s.Paused?'动作和计时已冻结，互锁监测继续。':k===40?'等待测试回执 #'+s.RequestID+'　'+fmt(s.StepTicks)+' / 4.00 s':s.Valid?'判定 '+(s.Passed?'OK':'NG')+' · '+reasons[s.Reason]+'　'+(s.Tx/100).toFixed(2)+' dBm':replay?'按原始扫描号回放 · 点击工件编号定位':k===10?'选择样品后可启动单件或连续运行。':'当前工步已运行 '+fmt(s.StepTicks)+' s'
 const n=s.Good+s.Bad
 $('kpis').innerHTML=[['完成测试',k==null?'—':n,'','件'],['合格 OK',s.Good,'ok','件'],['不合格 NG',s.Bad,'ng','件'],['中断隔离',s.Aborted,'abort','件'],['合格率',n?(100*s.Good/n).toFixed(1):'—','','%'],['上件周期',s.LastTicks?fmt(s.LastTicks):'—','','s']].map(([t,v,c,u])=>'<div>'+t+'<b class="'+c+'">'+(v??'—')+'<small>'+u+'</small></b></div>').join('')
 $('source').textContent=replay?'验收采样 · 只读':'CODESYS 仿真'
 $('scan').textContent='扫描号 '+(s.Tick??'—')+'　周期 50 ms'
 $('port').textContent=replay?(live.online?'后台仿真 · '+label(live.data)+(live.data.Alarm?' E'+live.data.Alarm:''):'回放不连接 PLC'):'Modbus TCP　127.0.0.1 : 15028　/　站号 1'
 $('time').textContent=replay?'相对时间 / s':live.stamp?'更新于 '+time(live.stamp):''
 $('player').hidden=!replay
 $('replay').setAttribute('aria-pressed',replay);$('live').setAttribute('aria-pressed',!replay)
 $('live').disabled=!!live.offline
 $('export').href=replay?'/archive.csv':'/records.csv'
 $('export').download=replay?'验收记录.csv':'工件记录.csv'
 $('export').hidden=!replay&&!live.runID
 if(replay){
  $('cursor').value=frame;$('position').textContent=fmt(s.Tick-archive.first)+' / '+fmt(archive.last-archive.first)+' s'
  $('play').textContent=playing?'暂停':frame===archive.samples.length-1?'重播':'播放'
 }
 rows(replay?archive.rows:live.records||[],s)
 const history=replay?archive.events.filter(e=>e.tick<=s.Tick):live.events||[]
 $('events').innerHTML=history.slice(0,60).map(e=>'<div class="'+(/E1\d+|漏记|记录不完整|无法确认/.test(e.msg)?'ng':'')+'"><time>'+esc(e.at)+'</time>'+esc(desc(e))+'</div>').join('')||'<small>等待工步切换</small>'
 points=(replay?archive.samples.slice(0,frame+1):timeline).filter(p=>p.Tick>=s.Tick-310)
 controls(s);machine(s);plot()
}
async function loadArchive(){
 const csv=async path=>(await (await fetch(path)).text()).trim().split(/\r?\n/).slice(1).map(r=>r.split(','))
 const [trace,rows]=await Promise.all([csv('/trace.csv'),csv('/archive.csv')])
 const samples=[],events=[],first=+trace[0][0]
 let lastOK,previous
 for(const row of trace){
  const [Tick,State,Alarm,StepTicks,PartNo,Good,Bad,Aborted,Paused,c,d,TestRequest,OKGate,NGGate,RequestID,ReplyID]=row.map(Number)
  if(Tick===previous?.Tick)continue
  const record=PartNo>0?rows[PartNo-1]:undefined
  if(Good+Bad>(previous?.Good+previous?.Bad))lastOK=rows[Good+Bad+Aborted-1]
  const s={Tick,State,Alarm,StepTicks,PartNo,Good,Bad,Aborted,Paused,'ClampAxis.Pos':c,'DockAxis.Pos':d,TestRequest,OKGate,NGGate,RequestID,ReplyID,
    Occupied:State>=18&&State<=80,FaultStep:Alarm&&record?record[7]:0,LastNo:lastOK?.[1],LastTicks:lastOK?.[6]*20,
    Route:State>=70&&State<=80&&record?(record[2]==='OK'?1:2):0}
  if(State!==previous?.State||Paused!==previous?.Paused)events.unshift({tick:Tick,at:fmt(Tick-first),msg:label(s)+(Paused?' · 已暂停':Alarm?' · E'+Alarm:'')})
  samples.push(s);previous=s
 }
 return {samples,events,rows:rows.reverse(),first,last:samples.at(-1).Tick}
}
function seek(index){playing=false;frame=index;render()}
function play(){
 if(!playing||!replay)return
 const tick=playBase+(performance.now()-started)/50
 while(frame<archive.samples.length-1&&archive.samples[frame+1].Tick<=tick)frame++
 if(frame===archive.samples.length-1)playing=false
 render()
 if(playing)setTimeout(play,100)
}
$('play').onclick=()=>{
 if(playing)return seek(frame)
 if(frame===archive.samples.length-1)frame=0
 playing=true;started=performance.now();playBase=archive.samples[frame].Tick;play()
}
$('cursor').oninput=e=>seek(+e.target.value)
$('history').onclick=e=>{
 if(!replay||!e.target.dataset.part)return
 const n=+e.target.dataset.part
 const target=archive.samples.findIndex(s=>s.PartNo===n&&(s.Alarm||s.State===40&&archive.rows.find(r=>+r[1]===n)[2]!=='ABORT'))
 if(target>=0){seek(target);if(innerWidth<961)$('notice').scrollIntoView()}
}
$('live').onclick=()=>{replay=playing=false;render()}
$('replay').onclick=async()=>{
 if(replay||sending||stopped)return
 if(live.online&&live.data.State!==10)return notify('请在工站待机时切换回放。')
 try{
  archive??=await loadArchive()
  $('cursor').max=archive.samples.length-1
  replay=true;seek(archive.samples.length-1)
 }catch{notify('无法读取验收记录。')}
}
$('filter').onchange=render
$('chart').onpointermove=e=>{hover=e.offsetX;plot()}
$('chart').onpointerleave=()=>{hover=null;plot()}
new ResizeObserver(plot).observe($('chart'))
function updateLive(state){
 if(state.runID!==live.runID||state.epoch!==live.epoch)timeline=[]
 live=state
 if(state.online&&state.data.Tick!==timeline.at(-1)?.Tick){
  timeline.push(state.data);timeline=timeline.filter(p=>p.Tick>=state.data.Tick-310)
 }
}
async function refresh(){
 try{
  updateLive(await (await fetch('/state',{signal:AbortSignal.timeout(2500)})).json())
  if(live.offline&&!replay)await $('replay').onclick()
 }catch{live.online=false;live.phase='连接中断，请检查工站服务。'}
 if(!stopped){
  if(replay&&live.online&&live.data.State!==10){replay=playing=false;notify('工站离开待机，已返回实时监控。')}
  if(!replay||!playing)render()
  setTimeout(refresh,replay?750:180)
 }
}
async function send(n){
 if(sending||stopped||(n!=='shutdown'&&(replay||!live.online)))return
 sending=true;controls(live.data||{})
 try{
  const res=await fetch(n==='shutdown'?'/shutdown':'/cmd/'+n,{method:'POST',headers:{'X-Station':'08'}})
  if(!res.ok)return notify(await res.text())
  if(n==='shutdown'){stopped=true;playing=replay=false;live={phase:'工站已停止，可以关闭此页。'};timeline=[]}
  else updateLive(await (await fetch('/state')).json())
 }catch{notify('连接失败，请检查工站')}finally{sending=false;render()}
}
for(const b of document.querySelectorAll('[data-n]'))b.onclick=()=>send(+b.dataset.n)
$('profile').onchange=()=>send(+$('profile').value)
$('quit').onclick=()=>$('confirm').showModal()
$('confirm').onclose=()=>{if($('confirm').returnValue==='yes')send('shutdown')}
render();refresh()


