import fs from 'node:fs'
import assert from 'node:assert/strict'
import {connect} from '../engine/mcp.mjs'
const {call,end}=await connect()
const names=['State','StepTicks','Alarm','Cmd','CmdSeq','LastCmd','CmdStatus','Inject','PartNo','Aborted','DockAxis.Pos','ClampAxis.Pos','FaultStep'].map(x=>'PLC_PRG.'+x)
const parse=s=>Object.fromEntries([...s.matchAll(/PLC_PRG\.(\S+) = (?:\w+#)?(\S+)/g)].map(([,k,v])=>[k,v==='TRUE'?1:v==='FALSE'?0:Number(v)]))
async function rd(){return parse(await call('codesys_sim_read',{names}))}
async function cycles(n=1){await call('codesys_sim_cycle',{count:n});return rd()}
async function cmd(n){await call('codesys_sim_write',{values:{'PLC_PRG.Cmd':n}});let s;for(let i=0;i<6;i++){s=await cycles(1);if(s.CmdStatus&&s.LastCmd===n)return s}throw Error('command not acknowledged '+n+' '+JSON.stringify(s))}
async function until(fn,max=240){for(let i=0;i<max;i++){const s=await cycles(1);if(fn(s))return s}throw Error('timeout '+JSON.stringify(await rd()))}
const out=[]
try{
 fs.copyFileSync('plc/Station08.project','runtime/Step.project'); await call('open_project',{path:'Step.project'}); await call('codesys_sim_start',{run:false}); await cycles(12); assert.equal((await rd()).State,10)
 for(const [inject,alarm,target] of [[16,106,60],[17,107,70],[18,108,75]]){
  let s=await cmd(inject);console.log('INJECT',inject,s);assert.equal(s.CmdStatus,1);assert.equal(s.Inject,inject-10)
  s=await cmd(1);assert.equal(s.State,15)
  const seen=new Set()
  for(let i=0;i<200;i++){s=await cycles(1);seen.add(s.State);if(s.State===90)break}
  assert.equal(s.State,90);assert.equal(s.Alarm,alarm);assert.equal(s.FaultStep,target);assert(seen.has(target),String([...seen]));
  s=await cmd(6);assert.equal(s.CmdStatus,2)
  await cmd(7);s=await cmd(6);assert.equal(s.CmdStatus,1)
  s=await until(x=>x.State===10);assert.equal(s.Alarm,0);assert.equal(s["DockAxis.Pos"],0);assert.equal(s["ClampAxis.Pos"],0)
  out.push({inject,alarm,target,seen:[...seen],recovered:true,aborted:s.Aborted})
 }
 fs.writeFileSync('runtime/faults.json',JSON.stringify(out,null,2),'utf8'); console.log(JSON.stringify(out,null,2))
} finally {try{await call('codesys_sim_stop')}finally{end()}}