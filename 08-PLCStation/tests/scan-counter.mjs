import fs from 'node:fs'
import assert from 'node:assert/strict'
import {connect} from '../engine/mcp.mjs'
import {ScanWatchdog} from '../engine/watchdog.mjs'
import {names,parse,counters,registerValue} from '../engine/gateway.mjs'

const {call,end}=await connect()
try{
 fs.copyFileSync('plc/Station08.project','runtime/CounterCheck.project')
 await call('open_project',{path:'CounterCheck.project'})
 await call('codesys_sim_start',{run:false})
 const wd=new ScanWatchdog()
 async function scan(n){
  await call('codesys_sim_cycle',{count:n})
  const s=parse(await call('codesys_sim_read',{names}))
  counters.forEach((k,i)=>{
   const value=(registerValue(s,50+2*i)<<16)|registerValue(s,51+2*i)
   assert.equal(value,s[k])
  })
  return s
 }
 const initial=await scan(12)
 assert.equal(initial.State,10)
 await call('codesys_sim_write',{values:{'PLC_PRG.Tick':65534}})
 for(const t of [65535,65536,65537]){
  const s=await scan(1)
  assert.equal(s.Tick,t)
  assert.equal(wd.observe(s.Tick).advanced,true)
  console.log(s.Tick,registerValue(s,43),registerValue(s,50),registerValue(s,51))
 }
 await call('codesys_sim_write',{values:{'PLC_PRG.Cmd':1}})
 const before=await scan(32)
 assert.equal(before.State,20)
 await call('codesys_sim_write',{values:{'PLC_PRG.Cmd':3}})
 const paused=await scan(5)
 assert.equal(paused.Paused,1)
 assert.equal(paused['ClampAxis.Pos'],before['ClampAxis.Pos'])
 assert.equal(paused.TestRequest,0)
 await call('codesys_sim_write',{values:{'PLC_PRG.Cmd':4}})
 const done=await scan(190)
 assert.equal(done.Good,1)
 assert.equal(done.State,10)
 assert.equal(done.Alarm,0)
 assert.equal(done.RequestID,done.ReplyID)
 console.log('PASS CODESYS counter boundary, pause, resume, test and sorting',done.Good,done.State)
}finally{try{await call('codesys_sim_stop')}finally{end()}}
