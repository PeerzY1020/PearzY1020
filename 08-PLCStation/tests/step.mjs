import fs from 'node:fs'
import {connect} from '../engine/mcp.mjs'
import assert from 'node:assert/strict'
const {call,end}=await connect()
let log=[]
async function step(count){
 await call('codesys_sim_cycle',{count})
 let values=await call('codesys_sim_read',{names:['Tick','State','StepTicks','Alarm','PartNo','Paused','ClampAxis.Pos','DockAxis.Pos','CmdStatus'].map(x=>'PLC_PRG.'+x)})
 console.log(values)
 log.push(values)
 return Object.fromEntries([...values.matchAll(/PLC_PRG\.(\S+) = (?:\w+#)?(\S+)/g)].map(([,n,v])=>[n,isNaN(v)?v:Number(v)]))
}
async function cmd(n){await call('codesys_sim_write',{values:{'PLC_PRG.Cmd':n}})}
try{
 fs.copyFileSync('plc/Station08.project','runtime/Step.project')
 await call('open_project',{path:'Step.project'})
 console.log(await call('codesys_sim_start',{run:false}))
 const a=await step(12);assert.equal(a.State,10)
 await cmd(1);const b=await step(32);assert.equal(b.State,20)
 await cmd(3);const c=await step(5);assert.equal(c.Paused,'TRUE');assert.equal(c['ClampAxis.Pos'],b['ClampAxis.Pos'])
 await cmd(4);const d=await step(5);assert.ok(+d['ClampAxis.Pos']>+c['ClampAxis.Pos'])
 await cmd(11);const e=await step(2);assert.equal(e.Alarm,101)
 await cmd(6);const f=await step(2);assert.equal(f.CmdStatus,2)
 await cmd(7);await step(1);await cmd(6);const g=await step(30);assert.equal(g.State,10)
 fs.writeFileSync('runtime/step.txt',log.join('\n\n'))
}finally{try{await call('codesys_sim_stop')}finally{end()}}
