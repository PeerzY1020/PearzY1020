import fs from 'node:fs'
import http from 'node:http'
import {spawn} from 'node:child_process'
import {connect} from './engine/mcp.mjs'
import {gateway,commands,names,parse,tags} from './engine/gateway.mjs'
import {setTimeout as delay} from 'node:timers/promises'
import {fileURLToPath} from 'node:url'
import {ScanWatchdog} from './engine/watchdog.mjs'
import {RecordTracker,detectCounterRestart} from './engine/recorder.mjs'
const host='127.0.0.1', port=18088, url='http://'+host+':'+port
const runID=new Date().toISOString().replace(/[:.]/g,'-')
const offline=process.argv.includes('--replay')
const root=process.env.STATION_RECORDS||'runtime'
const hist=root+'/'+runID+'.csv'
let tcp,server,records=[],events=[],pending=null,busy=false,stopped=false,session=null,sim=false
const watchdog=new ScanWatchdog(3000)
const tracker=new RecordTracker()
const station={phase:'正在启动 CODESYS',data:null,stamp:0,epoch:0,watchdog,tracker,event,save}
function current(){return watchdog.online()&&!stopped?station.data:null}
function event(msg){events.unshift({at:new Date().toLocaleTimeString('zh-CN',{hour12:false}),msg});events.length=Math.min(60,events.length)}
function command(n){
 if(!current()||busy||pending)throw Object.assign(Error('控制器忙，请稍后再试'),{busy:true})
 if(!commands.includes(n))throw Error('指令无效')
 return new Promise((ok,bad)=>pending={n,ok,bad})
}
function openUI(){spawn('rundll32.exe',['url.dll,FileProtocolHandler',url],{windowsHide:true,stdio:'ignore'}).unref()}
async function handleRequest(req,res){
 function send(text,type='text/plain',status=200){
  res.writeHead(status,{'Content-Type':type+'; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"});res.end(text)
 }
 if(req.headers.host!==host+':'+port)return send('Invalid host','text/plain',403)
 try{
  if(req.method==='GET'){
   const {phase,data,stamp}=station
   if(req.url==='/icon.svg')return send('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 36"><rect width="36" height="36" rx="8" fill="#285fe4"/><path d="M4 19 17 5h12L16 19h16L19 32H7l13-13Z" fill="#fff"/></svg>','image/svg+xml')
   if(req.url==='/state')return send(JSON.stringify({phase,offline,instance:process.env.STATION_INSTANCE,online:!!current(),data,records,events,stamp,runID,epoch:station.epoch,incomplete:tracker.incomplete,missedCount:tracker.missedCount,unknownGap:tracker.unknownGap}),'application/json')
   if(req.url==='/trace.csv')return send(fs.readFileSync('evidence/trace.csv'),'text/csv')
   if(req.url==='/archive.csv')return send(fs.readFileSync('evidence/records.csv'),'text/csv')
   if(req.url==='/records.csv'){
    if(offline||!fs.existsSync(hist))return send('暂无在线运行记录','text/plain',404)
    return send(fs.readFileSync(hist),'text/csv')
   }
   const file={'/':'index.html','/app.js':'app.js','/style.css':'style.css'}[req.url]
   if(file)return send(fs.readFileSync('web/'+file),file.endsWith('js')?'text/javascript':file.endsWith('css')?'text/css':'text/html')
  }
  if(req.method==='POST'&&req.headers.origin===url&&req.headers['x-station']==='08'){
   if(req.url==='/shutdown'){send('已退出');void stop();return}
   if(/^\/cmd\/\d+$/.test(req.url)){const result=await command(Number(req.url.split('/')[2]));return send(result?'指令已执行':'当前状态不允许此操作','text/plain',result?200:409)}
  }
  send('Not found','text/plain',404)
 }catch(e){send(e.message,'text/plain',409)}
}
async function stop(){
 if(stopped)return
 stopped=true;station.phase='已停止';pending?.bad(Error('服务已停止'));tcp.close();server.close()
 try{if(sim)console.log(await session.call('codesys_sim_stop'))}catch(e){console.error(e.message)}
 session?.end()
}
async function listen(s,p){return new Promise((ok,bad)=>{s.once('error',bad);s.listen(p,host,ok)})}
export function record(state,s,now=Date.now()){
 state.epoch??=0
 const {data:prev,watchdog,tracker,event,save}=state
 const resetState=(s.State===0||s.State===10)&&!s.Occupied&&!s.PartNo&&!s.CmdSeq&&!s.Alarm&&!s.RequestID&&!s.LastNo
 const check=watchdog.observe(s.Tick,now,resetState)
 if(!check.advanced){
  // Keep equal-Tick evidence without accepting a stalled scan or an older frame.
  if(s.Tick===prev?.Tick&&detectCounterRestart(prev,s))state.pendingRestart=true
  if(check.tripped){
   state.phase='控制器数据过期 · 通信看门狗触发'
   event(check.rollback?'扫描号倒退，等待重新同步':'通信看门狗触发 · PLC 扫描号未变化超过 3 s')
  }
  return check
 }
 const restarted=!!(state.pendingRestart||check.restarted||detectCounterRestart(prev,s))
 state.pendingRestart=false
 if(restarted){
  state.epoch++
  event(resetState?'检测到控制器重新初始化，已同步空站状态':'检测到控制器计数器回退，已同步重启后的新运行周期')
 }
 if(check.recovered){
  state.phase='CODESYS 仿真已连接'
  event('通信恢复 · PLC 扫描号继续变化')
 }
 if(restarted||prev?.State!==s.State)event('S'+s.State+' · '+(s.Alarm?'E'+s.Alarm:'工步切换'))
 if(!restarted&&prev&&s.CmdSeq!==prev.CmdSeq)event('指令 '+s.LastCmd+(s.CmdStatus===1?' 已执行':' 已拦截'))
 const tracked=tracker.observe(prev,s,{restarted})
 for(const msg of tracked.events)event(msg)
 for(const r of tracked.rows)save(...r)
 state.data=s;state.stamp=now
 return {...check,restarted}
}
function save(no,result,tx,er,errors,secs,reason){
 const row=[new Date().toISOString(),no,result,tx,er,errors,secs,reason]
 records.unshift(row);if(records.length>80)records.pop()
 fs.appendFileSync(hist,row.join(',')+'\r\n')
}
async function main(){
 try{await listen(server,port)}catch(e){
  if(e.code==='EADDRINUSE'&&!process.argv.includes('--headless')&&await fetch(url+'/state').then(r=>r.json()).then(j=>!!j.runID).catch(()=>false)){openUI();return}
  throw e
 }
 if(offline){station.phase='离线回放';console.log('REPLAY',url);if(!process.argv.includes('--headless'))openUI();return}
 await listen(tcp,15028)
 console.log(url,'Modbus TCP 127.0.0.1:15028, unit 1')
 fs.writeFileSync(hist,'\uFEFFutc,part,result,tx_dBm,er_dB,error_bits,active_seconds,reason_or_abort_step\r\n')
 if(!process.argv.includes('--headless'))openUI()
 fs.copyFileSync('plc/Station08.project','runtime/Live.project')
 session=await connect()
 if(stopped){session.end();return}
 const {call}=session
 console.log(await call('open_project',{path:'Live.project'}))
 if(stopped){session.end();return}
 station.phase='正在编译并载入仿真'
 const message=await call('codesys_sim_start',{run:true})
 console.log(message);sim=true
 if(stopped){session.end();return}
 if(!message.includes('application run'))throw Error(message)
 station.phase='CODESYS 仿真已连接'
 while(!stopped){
  let job=pending; pending=null
  try{
   if(job){
    if(!current()){job.bad(Object.assign(Error('扫描数据已失效'),{busy:true}));continue}
    busy=true
    await call('codesys_sim_write',{values:{'PLC_PRG.Cmd':job.n}})
   }
   const seq=station.data?.CmdSeq
   for(let i=0;i<(job?25:1);i++){
    const s=parse(await call('codesys_sim_read',{names}))
    if(!station.data)console.log('READY',s)
    record(station,s)
    if(!job||(seq!==s.CmdSeq&&s.LastCmd===job.n))break
    await delay(20)
   }
   if(job){
    const {data}=station
    if(!current()||seq===data.CmdSeq||data.LastCmd!==job.n){
     job.bad(Error('未收到 PLC 命令回执'))
    }else{
     job.ok(data.CmdStatus===1)
    }
   }
  }catch(e){job?.bad(e);throw e}finally{busy=false}
  await delay(35)
 }
}
if(import.meta.main){
 process.chdir(fileURLToPath(new URL('.',import.meta.url)))
 fs.mkdirSync('runtime',{recursive:true})
 fs.mkdirSync(root,{recursive:true})
 tcp=gateway(current,command)
 server=http.createServer(handleRequest)
 for(const s of ['SIGINT','SIGTERM','SIGHUP'])process.on(s,stop)
 main().catch(async e=>{console.error(e);station.phase='启动或通信失败 · '+e.message;station.stamp=0;process.exitCode=1;if(!stopped)await delay(4500);await stop()})
}


