import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import vm from 'node:vm'
import {record} from '../station.mjs'
import {RecordTracker} from '../engine/recorder.mjs'
import {ScanWatchdog} from '../engine/watchdog.mjs'

const snap=(over={})=>({
 Good:0,Bad:0,Aborted:0,PartNo:0,LastNo:0,LastTx:-150,LastER:430,LastErrors:0,LastReason:0,LastTicks:188,FaultStep:0,Occupied:false,...over
})

test('sequential OK, NG and ABORT parts produce complete records with no gaps',()=>{
 const t=new RecordTracker()
 const s0=snap()
 assert.deepEqual(t.observe(null,s0).rows,[])
 const s1=snap({Good:1,PartNo:1,LastNo:1})
 const r1=t.observe(s0,s1)
 assert.equal(r1.rows.length,1)
 assert.equal(r1.rows[0][0],1)
 assert.equal(r1.rows[0][1],'OK')
 assert.equal(r1.incomplete,false)

 const s2=snap({Good:1,Bad:1,PartNo:2,LastNo:2,LastReason:1,LastTx:-356})
 const r2=t.observe(s1,s2)
 assert.equal(r2.rows.length,1)
 assert.equal(r2.rows[0][1],'NG')

 const s3=snap({Good:1,Bad:1,Aborted:1,PartNo:3,LastNo:2,FaultStep:40})
 const r3=t.observe(s2,s3)
 assert.equal(r3.rows.length,1)
 assert.equal(r3.rows[0][0],3)
 assert.equal(r3.rows[0][1],'ABORT')
 assert.equal(r3.rows[0][6],40)
 assert.equal(r3.incomplete,false)
 assert.equal(r3.missedCount,0)
})

test('polling outage spanning multiple finished parts marks missing part in CSV and flags incomplete',()=>{
 const t=new RecordTracker()
 let prev=snap()
 t.observe(null,prev)
 for(let i=1;i<=10;i++){
  const cur=snap({Good:i,PartNo:i,LastNo:i})
  const r=t.observe(prev,cur)
  assert.equal(r.incomplete,false)
  prev=cur
 }
 const afterOutage=snap({Good:12,PartNo:12,LastNo:12})
 const r=t.observe(prev,afterOutage)
 assert.equal(r.incomplete,true)
 assert.equal(r.missedCount,1)
 assert.deepEqual(r.rows.map(x=>[x[0],x[1]]),[[11,'MISSING'],[12,'OK']])
 assert.ok(r.events.some(m=>m.includes('OM-0011')&&m.includes('MISSING')&&m.includes('记录不完整')))
})

test('multi-part outage combining finishes and aborts preserves total row count without silent drops',()=>{
 const t=new RecordTracker()
 const s10=snap({Good:8,Bad:1,Aborted:1,PartNo:10,LastNo:10})
 t.observe(null,snap())
 t.lastRecordedPart=10
 const s13=snap({Good:10,Bad:1,Aborted:2,PartNo:13,LastNo:12,FaultStep:40})
 const r=t.observe(s10,s13)
 assert.equal(r.incomplete,true)
 assert.equal(r.missedCount,1)
 assert.deepEqual(r.rows.map(x=>[x[0],x[1]]),[
  [11,'MISSING'],
  [12,'OK'],
  [13,'ABORT']
 ])
})

test('first snapshot with part 1 OK and part 2 aborted records 1 OK and 2 MISSING without double-counting on part 3',()=>{
 const t=new RecordTracker()
 const csv=[]
 const first=snap({Good:1,Aborted:1,PartNo:2,LastNo:1,FaultStep:40})
 const r1=t.observe(null,first)
 csv.push(...r1.rows)
 assert.equal(r1.incomplete,true)
 assert.equal(r1.missedCount,1)
 assert.deepEqual(r1.rows.map(x=>[x[0],x[1]]),[[1,'OK'],[2,'MISSING']])
 assert.ok(r1.events.some(m=>m.includes('OM-0002')&&!m.includes('OM-0001')))

 // Part 3 finishes cleanly: must NOT emit a second MISSING row or inflate missedCount
 const next=snap({Good:2,Aborted:1,PartNo:3,LastNo:3,FaultStep:40})
 const r2=t.observe(first,next)
 csv.push(...r2.rows)
 assert.equal(r2.missedCount,1)
 assert.deepEqual(r2.rows.map(x=>[x[0],x[1]]),[[3,'OK']])
 assert.deepEqual(csv.map(x=>[x[0],x[1]]),[[1,'OK'],[2,'MISSING'],[3,'OK']])
})

test('controller restart keeps prior incomplete flag for the shared CSV and emits a RESTART boundary row',()=>{
 const t=new RecordTracker()
 const csv=[]
 const s0=snap()
 t.observe(null,s0)
 // Outage creates 1 MISSING and 2 OK
 const s2=snap({Good:2,PartNo:2,LastNo:2})
 const rGap=t.observe(s0,s2)
 csv.push(...rGap.rows)
 assert.equal(rGap.incomplete,true)
 assert.equal(rGap.missedCount,1)

 // Controller restarts into clean idle state on the same CSV
 const idle=snap()
 const rReset=t.observe(s2,idle,{restarted:true})
 csv.push(...rReset.rows)
 assert.equal(rReset.incomplete,true)
 assert.equal(rReset.missedCount,1)
 assert.deepEqual(rReset.rows.map(x=>[x[0],x[1]]),[['','RESTART']])

 // New part 1 after restart must not falsely trigger a gap, while keeping prior CSV incomplete flag
 const s1New=snap({Good:1,PartNo:1,LastNo:1})
 const r1=t.observe(idle,s1New)
 csv.push(...r1.rows)
 assert.equal(r1.incomplete,true)
 assert.equal(r1.missedCount,1)
 assert.deepEqual(csv.map(x=>[x[0],x[1]]),[[1,'MISSING'],[2,'OK'],['','RESTART'],[1,'OK']])
})

test('abort after an earlier fault uses current snapshot FaultStep instead of stale previous FaultStep',()=>{
 const t=new RecordTracker()
 const s0=snap()
 t.observe(null,s0)
 // Part 1 aborts at step 40
 const s1=snap({Aborted:1,PartNo:1,LastNo:0,FaultStep:40})
 const r1=t.observe(s0,s1)
 assert.deepEqual(r1.rows.map(x=>[x[0],x[1],x[6]]),[[1,'ABORT',40]])
 // Host misses fault frames for part 2, catches post-reset snapshot where FaultStep is 60
 const s2=snap({Aborted:2,PartNo:2,LastNo:0,FaultStep:60})
 const r2=t.observe(s1,s2)
 assert.deepEqual(r2.rows.map(x=>[x[0],x[1],x[6]]),[[2,'ABORT',60]])
})

test('attaching mid-run to a PLC with prior completions marks pre-connection gap',()=>{
 const t=new RecordTracker()
 const s5=snap({Good:5,PartNo:5,LastNo:5})
 const r=t.observe(null,s5)
 assert.equal(r.incomplete,true)
 assert.equal(r.missedCount,4)
 assert.deepEqual(r.rows.map(x=>[x[0],x[1]]),[
  [1,'MISSING'],[2,'MISSING'],[3,'MISSING'],[4,'MISSING'],[5,'OK']
 ])
})

test('missed abort while next part is already running does not mislabel the active part as ABORT',()=>{
 const t=new RecordTracker()
 const s10=snap({Good:10,PartNo:10,LastNo:10})
 t.observe(null,snap())
 t.lastRecordedPart=10
 const s12Running=snap({Good:10,Aborted:1,PartNo:12,LastNo:10,Occupied:true})
 const r1=t.observe(s10,s12Running)
 assert.equal(r1.incomplete,true)
 assert.deepEqual(r1.rows.map(x=>[x[0],x[1]]),[[11,'MISSING']])
 const s12Done=snap({Good:11,Aborted:1,PartNo:12,LastNo:12,Occupied:false})
 const r2=t.observe(s12Running,s12Done)
 assert.deepEqual(r2.rows.map(x=>[x[0],x[1]]),[[12,'OK']])
})

function replay(){
 const csv=[],events=[]
 const state={
  data:null,watchdog:new ScanWatchdog(3000),tracker:new RecordTracker(),
  save:(...row)=>csv.push(row),event:msg=>events.push(msg)
 }
 return {state,csv,events,tracker:state.tracker,feed:(s,now)=>record(state,s,now)}
}

function checkRecords({tracker,csv,events},expected,missed=0){
 assert.deepEqual(csv.map(row=>row.slice(0,2)),expected)
 assert.deepEqual([tracker.incomplete,tracker.missedCount,tracker.unknownGap],[missed>0,missed,false])
 assert.equal(events.filter(msg=>msg.includes('MISSING')).length,missed?1:0)
}

for(const [counter,result,reason] of [['Good','OK',0],['Bad','NG',1]]){
 test(`station counts a torn ${result} only once when ${counter} catches up`,()=>{
  const run=replay()
  run.feed(snap({Tick:10,State:80,PartNo:1,Occupied:true}),1000)
  const torn=snap({Tick:11,State:80,PartNo:1,LastNo:1,LastReason:reason})
  run.feed(torn,1050)
  checkRecords(run,[[1,result]])
  const caughtUp={...torn,Tick:12,State:10,[counter]:1}
  run.feed(caughtUp,1100)
  checkRecords(run,[[1,result]])
  run.feed({...caughtUp,Tick:212,PartNo:2,LastNo:2,Good:caughtUp.Good+1,LastReason:0},11100)
  checkRecords(run,[[1,result],[2,'OK']])
 })
}

test('station accepts a torn first snapshot without a phantom second part',()=>{
 const run=replay()
 const torn=snap({Tick:100,State:80,PartNo:1,LastNo:1})
 run.feed(torn,1000)
 checkRecords(run,[[1,'OK']])
 run.feed({...torn,Tick:101,State:10,Good:1},1050)
 checkRecords(run,[[1,'OK']])
})

test('station reconciles a torn completion and an intervening abort',()=>{
 const run=replay()
 run.feed(snap({Tick:100,State:80,PartNo:1,LastNo:1}),1000)
 run.feed(snap({Tick:300,State:0,PartNo:2,LastNo:1,Good:1,Aborted:1,FaultStep:40}),11000)
 checkRecords(run,[[1,'OK'],[2,'ABORT']])
 assert.equal(run.csv[1][6],40)
})

for(const attach of [false,true]){
 test(`station counts the real gap once when part 3 is torn (initial attach: ${attach})`,()=>{
  const run=replay()
  if(!attach)run.feed(snap({Tick:100,State:10,Good:1,PartNo:1,LastNo:1}),1000)
  const torn=snap({Tick:500,State:80,Good:2,PartNo:3,LastNo:3})
  const expected=[[1,attach?'MISSING':'OK'],[2,'MISSING'],[3,'OK']]
  run.feed(torn,21000)
  checkRecords(run,expected,attach?2:1)
  run.feed({...torn,Tick:501,State:10,Good:3},21050)
  checkRecords(run,expected,attach?2:1)
 })
}

test('station increments epoch only on accepted restarts and keeps gaps across torn snapshots',()=>{
 const {feed,state,csv,tracker}=replay()
 feed(snap({Tick:500,State:10,Good:2,PartNo:2,LastNo:2}),1000)
 assert.equal(state.epoch,0)
 const idle=snap({Tick:500,State:10})
 feed(idle,5000)
 feed(idle,5050)
 assert.equal(state.epoch,0)
 const torn=snap({Tick:700,State:80,PartNo:1,LastNo:1})
 feed(torn,15000)
 assert.equal(state.epoch,1)
 feed({...torn,Tick:701,State:10,Good:1},15050)
 assert.equal(state.epoch,1)
 feed({...idle,Tick:702},51000)
 assert.equal(state.epoch,2)
 assert.equal(tracker.lastRecordedPart,0)
 feed({...torn,Tick:900,Good:1},61000)
 assert.equal(state.epoch,2)
 assert.deepEqual(csv.map(r=>r.slice(0,2)),[[1,'MISSING'],[2,'OK'],['','RESTART'],[1,'OK'],['','RESTART'],[1,'OK']])
 assert.deepEqual([tracker.incomplete,tracker.missedCount,tracker.unknownGap],[true,1,true])
})

test('station records S96 -> S0 with an occupied part as ABORT, not a restart',()=>{
 const {feed,tracker,csv,events}=replay()
 const fault=snap({Tick:800,State:96,PartNo:1,Occupied:true,FaultStep:40,CmdSeq:3,LastCmd:6})
 feed(fault,1000)
 feed({...fault,Tick:801,State:0,Occupied:false,Aborted:1},1050)
 assert.deepEqual(csv,[[1,'ABORT','','','','',40]])
 assert.deepEqual([tracker.incomplete,tracker.missedCount,tracker.unknownGap],[false,0,false])
 assert.deepEqual(events,['S96 · 工步切换','S0 · 工步切换'])
})

for(const prior of [0,1])for(const next of ['idle','occupied','finished']){
 test(`station retains equal-Tick restart with ${prior} prior OK, next scan ${next}`,()=>{
  const {feed,state,tracker,csv,events}=replay()
  const closed=snap({Tick:500,State:10,PartNo:prior,Good:prior,LastNo:prior,CmdSeq:1})
  if(prior)feed(closed,500)
  const old={...closed,Tick:1100,State:20,Occupied:true,PartNo:prior+1}
  feed(old,1000)
  const idle=snap({Tick:1100,State:10,CmdSeq:0,LastCmd:0,CmdStatus:0})
  assert.equal(feed(idle,60000).advanced,false)
  assert.equal(feed(idle,60010).advanced,false)
  assert.equal(state.watchdog.online(60010),false)
  assert.equal(state.data,old)
  assert.equal(state.stamp,1000)
  assert.equal(csv.length,prior)

  const active=snap({Tick:1120,State:20,Occupied:true,PartNo:1,CmdSeq:1,LastCmd:1,CmdStatus:1})
  const done={...active,Tick:1300,State:10,Good:1,LastNo:1,Occupied:false}
  const first=next==='idle'?{...idle,Tick:1101}:next==='occupied'?active:done
  const check=feed(first,60050)
  assert.equal(check.recovered,true)
  assert.equal(check.restarted,true)
  if(next!=='finished')feed(done,70000)
  const expected=prior?[[1,'OK']]:[]
  expected.push([prior+1,'MISSING'],['','RESTART'],[1,'OK'])
  assert.deepEqual(csv.map(r=>r.slice(0,2)),expected)
  assert.deepEqual([tracker.incomplete,tracker.missedCount,tracker.unknownGap],[true,1,true])
  assert.deepEqual(events,[
   ...(prior?['S10 · 工步切换']:[]),'S20 · 工步切换',
   '通信看门狗触发 · PLC 扫描号未变化超过 3 s',
   next==='idle'?'检测到控制器重新初始化，已同步空站状态':'检测到控制器计数器回退，已同步重启后的新运行周期',
   '通信恢复 · PLC 扫描号继续变化',`S${first.State} · 工步切换`,
   `控制器重启前存在未结工件（OM-000${prior+1}），CSV 已标为 MISSING，记录不完整（重启前若另有完工，无法确认总数）`,
   ...(next==='occupied'?['S10 · 工步切换']:[]),
   ...(next==='idle'?['指令 1 已执行']:[])
  ])
 })
}

test('equal-Tick rollback survives all counters catching up on the next scan with part 2 in flight',()=>{
 const {feed,state,tracker,csv,events}=replay()
 const first=snap({Tick:500,State:10,PartNo:1,LastNo:1,Good:1,CmdSeq:1})
 const second={...first,Tick:1100,State:20,Occupied:true,PartNo:2}
 feed(first,500)
 feed(second,1000)
 feed(snap({Tick:1100,State:10,CmdSeq:0}),3900)
 assert.equal(state.watchdog.online(3999),true)
 assert.equal(state.watchdog.online(4000),false)
 assert.equal(feed({...second,Tick:1400},19000).restarted,true)
 feed({...first,Tick:1600,PartNo:2,LastNo:2,Good:2},29000)
 assert.deepEqual(csv.map(r=>r.slice(0,2)),[[1,'OK'],[2,'MISSING'],['','RESTART'],[1,'OK'],[2,'OK']])
 assert.deepEqual([tracker.incomplete,tracker.missedCount,tracker.unknownGap],[true,1,true])
 assert.deepEqual(events.filter(m=>m.startsWith('指令')),[])
})

test('a delayed lower Tick with lower counters cannot arm a restart',()=>{
 const {feed,state,csv,tracker,events}=replay()
 const old=snap({Tick:1100,State:20,PartNo:1,Occupied:true,CmdSeq:1})
 feed(old,1000)
 assert.equal(feed(snap({Tick:1090,State:10,CmdSeq:0}),1050).rollback,true)
 assert.equal(state.watchdog.online(1050),false)
 assert.equal(feed({...old,Tick:1101},1100).restarted,false)
 assert.deepEqual(csv,[])
 assert.deepEqual([tracker.incomplete,tracker.missedCount,tracker.unknownGap],[false,0,false])
 assert.deepEqual(events,['S20 · 工步切换','扫描号倒退，等待重新同步','通信恢复 · PLC 扫描号继续变化'])
})

test('first part in-flight across PLC restart (with ScanWatchdog) emits MISSING + RESTART and flags unknownGap',()=>{
 const {feed,tracker,csv,events}=replay()
 // Host sees OM-0001 in station before outage
 feed(snap({Tick:100,State:40,Occupied:true,PartNo:1}),1000)
 // PLC finishes OM-0001 (and maybe more), then restarts with Tick reset to 1 then 2
 const c1=feed(snap({Tick:1,State:10}),2000)
 assert.equal(c1.advanced,false)
 const c2=feed(snap({Tick:2,State:10}),2100)
 assert.equal(c2.restarted,true)

 assert.equal(tracker.incomplete,true)
 assert.equal(tracker.missedCount,1)
 assert.equal(tracker.unknownGap,true)
 assert.deepEqual(csv.map(x=>[x[0],x[1]]),[[1,'MISSING'],['','RESTART']])
 assert.ok(events.some(m=>m.includes('OM-0001')&&m.includes('无法确认')))

 // Next part after restart records cleanly while preserving session-level gap flags
 feed(snap({Tick:200,State:10,Good:1,PartNo:1,LastNo:1}),3000)
 assert.deepEqual(csv.map(x=>[x[0],x[1]]),[[1,'MISSING'],['','RESTART'],[1,'OK']])
 assert.equal(tracker.incomplete,true)
 assert.equal(tracker.missedCount,1)
})

test('in-flight part after earlier normal records is preserved as MISSING before RESTART',()=>{
 const {feed,tracker,csv,events}=replay()
 feed(snap({Tick:10,State:10}),1000)
 feed(snap({Tick:200,State:10,Good:1,PartNo:1,LastNo:1}),2000)
 // OM-0002 enters station; PLC then restarts before host reads completion
 feed(snap({Tick:240,State:40,Occupied:true,Good:1,PartNo:2,LastNo:1}),2200)
 feed(snap({Tick:1,State:10}),3000)
 const c=feed(snap({Tick:2,State:10}),3100)
 assert.equal(c.restarted,true)

 assert.equal(tracker.incomplete,true)
 assert.equal(tracker.missedCount,1)
 assert.equal(tracker.unknownGap,true)
 assert.deepEqual(csv.map(x=>[x[0],x[1]]),[[1,'OK'],[2,'MISSING'],['','RESTART']])
 assert.ok(events.some(m=>m.includes('OM-0002')&&m.includes('无法确认')))
})

test('idle restart still marks session incomplete with unknownGap so silent pre-restart parts cannot go unwarned',()=>{
 const t=new RecordTracker()
 const s0=snap({State:10})
 t.observe(null,s0)
 const s1=snap({State:10,Good:1,PartNo:1,LastNo:1})
 t.observe(s0,s1)
 const r=t.observe(s1,snap({State:10}),{restarted:true})
 assert.equal(r.incomplete,true)
 assert.equal(r.missedCount,0)
 assert.equal(r.unknownGap,true)
 assert.deepEqual(r.rows.map(x=>[x[0],x[1]]),[['','RESTART']])
 assert.ok(r.events.some(m=>m.includes('无法确认')))
})

test('PLC restart where new Tick surpasses old Tick still preserves first in-flight part as MISSING + RESTART',()=>{
 const {feed,tracker,csv,events}=replay()
 // Host last sees OM-0001 in station at Tick=1100
 feed(snap({Tick:1100,State:40,Occupied:true,PartNo:1}),1000)
 // PLC restarts and runs idle long enough that new Tick surpasses 1100
 const c1=feed(snap({Tick:1101,State:10}),60000)
 assert.equal(c1.advanced,true)
 assert.equal(c1.restarted,true)
 const c2=feed(snap({Tick:1102,State:10}),60050)
 assert.equal(c2.restarted,false)
 // New OM-0001 completes cleanly after restart
 feed(snap({Tick:1300,State:10,Good:1,PartNo:1,LastNo:1}),70000)

 assert.equal(tracker.incomplete,true)
 assert.equal(tracker.missedCount,1)
 assert.equal(tracker.unknownGap,true)
 assert.deepEqual(csv.map(x=>[x[0],x[1]]),[[1,'MISSING'],['','RESTART'],[1,'OK']])
 assert.ok(events.some(m=>m.includes('OM-0001')&&m.includes('无法确认')))
})

test('PLC restart with surpassed Tick after prior records preserves OM-0002 MISSING (both idle-reconnect and direct new-part)',()=>{
 // Case 1: reconnect catches empty idle frames at Tick 1101, 1102
 {
  const {feed,tracker,csv}=replay()
  feed(snap({Tick:10,State:10}),1000)
  feed(snap({Tick:500,State:10,Good:1,PartNo:1,LastNo:1}),10000)
  feed(snap({Tick:1100,State:40,Occupied:true,Good:1,PartNo:2,LastNo:1}),20000)
  feed(snap({Tick:1101,State:10}),80000)
  feed(snap({Tick:1102,State:10}),80050)
  feed(snap({Tick:1300,State:10,Good:1,PartNo:1,LastNo:1}),90000)
  assert.equal(tracker.incomplete,true)
  assert.equal(tracker.missedCount,1)
  assert.equal(tracker.unknownGap,true)
  assert.deepEqual(csv.map(x=>[x[0],x[1]]),[[1,'OK'],[2,'MISSING'],['','RESTART'],[1,'OK']])
 }
 // Case 2: reconnect misses empty idle frames and directly observes new OM-0001 OK at Tick 1300
 {
  const {feed,tracker,csv}=replay()
  feed(snap({Tick:10,State:10}),1000)
  feed(snap({Tick:500,State:10,Good:1,PartNo:1,LastNo:1}),10000)
  feed(snap({Tick:1100,State:40,Occupied:true,Good:1,PartNo:2,LastNo:1}),20000)
  feed(snap({Tick:1300,State:10,Good:1,PartNo:1,LastNo:1}),90000)
  assert.equal(tracker.incomplete,true)
  assert.equal(tracker.missedCount,1)
  assert.equal(tracker.unknownGap,true)
  assert.deepEqual(csv.map(x=>[x[0],x[1]]),[[1,'OK'],[2,'MISSING'],['','RESTART'],[1,'OK']])
 }
})

function loadWebApp(){
 const code=fs.readFileSync(new URL('../web/app.js',import.meta.url),'utf8')
 const elements=new Map()
 const makeEl=(id)=>{
  const classes=new Set()
  return {
   id,value:'',textContent:'',innerHTML:'',hidden:false,disabled:false,dataset:{},
   style:{},firstChild:{nodeValue:''},clientWidth:0,clientHeight:0,
   classList:{toggle:(c,on)=>on?classes.add(c):classes.delete(c),has:c=>classes.has(c)},
   setAttribute(){},getContext:()=>null,showModal(){}
  }
 }
 const getEl=id=>{if(!elements.has(id))elements.set(id,makeEl(id));return elements.get(id)}
 const ctx=vm.createContext({
  document:{getElementById:getEl,querySelectorAll:()=>[],activeElement:null,documentElement:{}},
  getComputedStyle:()=>({getPropertyValue:()=>''}),
  ResizeObserver:class{observe(){}},
  fetch:()=>new Promise(()=>{}),
  AbortSignal:{timeout:()=>({})},
  setTimeout:()=>0,clearTimeout:()=>{},devicePixelRatio:1,innerWidth:1200,performance:{now:()=>0}
 })
 // Load app.js definitions without starting the initial render/refresh loop
 vm.runInContext(code.replace(/render\(\);refresh\(\)\s*$/,''),ctx)

 return {ctx,getEl}
}

for(const viaCommand of [false,true]){
 test(`web/app.js clears live trend on epoch change with increasing Tick (command: ${viaCommand})`,async()=>{
  const {ctx}=loadWebApp()
  let state
  ctx.fetch=async()=>({ok:true,json:async()=>state})
  const update=async(Tick,epoch,runID='r1',command=false)=>{
   state={runID,epoch,online:true,data:snap({Tick,State:10})}
   if(command)await ctx.send(1)
   else await ctx.refresh()
   return Array.from(vm.runInContext('timeline',ctx),p=>p.Tick)
  }
  assert.deepEqual(await update(1100,0),[1100])
  assert.deepEqual(await update(1101,0),[1100,1101])
  assert.deepEqual(await update(1120,1,'r1',viaCommand),[1120])
  assert.deepEqual(await update(1121,1),[1120,1121])
  assert.deepEqual(Array.from(vm.runInContext('points',ctx),p=>p.Tick),[1120,1121])
  assert.deepEqual(await update(1122,1,'r2'),[1122])
 })
}

test('web/app.js #count excludes RESTART rows under both all and MISSING filters and reports unknownGap',()=>{
 const {ctx,getEl}=loadWebApp()
 const sampleRecords=[
  ['2027-01-02T00:00:03Z',1,'OK','-1.50','4.30',0,'9.40',0],
  ['2027-01-02T00:00:02Z','','RESTART','','','','','控制器重新初始化'],
  ['2027-01-02T00:00:01Z',2,'MISSING','','','','','控制器重启前未采集完工快照']
 ]
 vm.runInContext(`live={runID:'r1',incomplete:true,missedCount:1,unknownGap:true};replay=false;lastRows=''`,ctx)
 getEl('filter').value=''
 ctx.rows(sampleRecords,{})
 assert.equal(getEl('count').textContent,'2 / 2 件 · 至少漏记 1 件（重启前数量无法确认）')
 assert.equal(getEl('count').classList.has('ng'),true)

 getEl('filter').value='MISSING'
 ctx.rows(sampleRecords,{})
 assert.equal(getEl('count').textContent,'1 / 2 件 · 至少漏记 1 件（重启前数量无法确认）')

 // Idle restart with missedCount=0, unknownGap=true
 const idleRestartRecords=[
  ['2027-01-02T00:00:02Z','','RESTART','','','','','控制器重新初始化'],
  ['2027-01-02T00:00:01Z',1,'OK','-1.50','4.30',0,'9.40',0]
 ]
 vm.runInContext(`live={runID:'r2',incomplete:true,missedCount:0,unknownGap:true};replay=false;lastRows=''`,ctx)
 getEl('filter').value=''
 ctx.rows(idleRestartRecords,{})
 assert.equal(getEl('count').textContent,'1 / 1 件 · 重启后记录不完整（漏记数量无法确认）')
})
