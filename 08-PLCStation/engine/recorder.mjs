const partTag=n=>'OM-'+String(n).padStart(4,'0')
const MONOTONIC_COUNTERS=['Good','Bad','Aborted','PartNo','LastNo','CmdSeq','RequestID']

/**
 * Detect controller re-initialization even when the new PLC scan Tick has already
 * caught up to or surpassed the pre-restart Tick during a long polling outage.
 */
export function detectCounterRestart(prev,curr){
 if(!prev||!curr)return false
 for(const key of MONOTONIC_COUNTERS){
  if(typeof prev[key]==='number'&&typeof curr[key]==='number'&&curr[key]<prev[key])return true
 }
 return false
}

/**
 * Tracks PLC completion snapshots and prevents silent CSV gaps when host polling
 * stalls across multiple finished or aborted parts.
 */
export class RecordTracker{
 constructor(){
  this.lastRecordedPart=0
  this.hasRecordedAny=false
  this.incomplete=false
  this.missedCount=0
  this.unknownGap=false
 }
 /**
  * Inspect a newly accepted advancing PLC snapshot against the previous snapshot.
  * Returns { rows: Array<[part,result,tx,er,errors,secs,reason]>, events: string[], incomplete: boolean, missedCount: number, unknownGap: boolean }.
  */
 observe(prev,curr,{restarted=false}={}){
  const rows=[], events=[]
  const isRestart=!!(restarted||detectCounterRestart(prev,curr))
  if(isRestart){
   // Before clearing PLC-local numbering, preserve any known in-flight/unrecorded parts from prev
   // and flag that pre-restart completions after prev cannot be counted once PLC counters reset.
   const prevPartNo=prev?(prev.PartNo||0):0
   const preRestartMissing=[]
   if(prev&&prevPartNo>this.lastRecordedPart){
    for(let n=this.lastRecordedPart+1;n<=prevPartNo;n++)preRestartMissing.push(n)
   }
   if(preRestartMissing.length>0){
    this.incomplete=true
    this.unknownGap=true
    this.missedCount+=preRestartMissing.length
    for(const n of preRestartMissing){
     rows.push([n,'MISSING','','','','','控制器重启前未采集完工快照（重启前可能另有漏记，总数无法确认）'])
     this.lastRecordedPart=Math.max(this.lastRecordedPart,n)
     this.hasRecordedAny=true
    }
    const range=preRestartMissing.length===1?partTag(preRestartMissing[0]):`${partTag(preRestartMissing[0])}–${partTag(preRestartMissing.at(-1))}`
    events.push(`控制器重启前存在未结工件（${range}），CSV 已标为 MISSING，记录不完整（重启前若另有完工，无法确认总数）`)
   }else if(prev){
    this.incomplete=true
    this.unknownGap=true
    events.push('控制器重新初始化，重启前是否存在未采集完工记录已无法确认，记录完整性无法保证')
   }
   if(this.hasRecordedAny||prev){
    rows.push(['','RESTART','','','','','控制器重新初始化，重启前可能存在未采集记录（总数无法确认），后续工件号重新从 OM-0001 计数'])
   }
   this.lastRecordedPart=0
   prev=null
  }

  // Each closed part has exactly one row, including MISSING. Numbering starts
  // at 1, so lastRecordedPart is also the row count for this PLC run.
  const total=(curr.Good||0)+(curr.Bad||0)+(curr.Aborted||0)
  // LastNo is read after the counters and may already include the next finish.
  const closed=Math.max(total,curr.LastNo||0)
  const aborted=prev&&(curr.Aborted||0)>(prev.Aborted||0)&&!curr.Occupied&&curr.PartNo===closed
  const missingNos=[]
  for(let n=this.lastRecordedPart+1;n<=closed;n++){
   if(n===curr.LastNo){
    rows.push([n,curr.LastReason?'NG':'OK',(curr.LastTx/100).toFixed(2),(curr.LastER/100).toFixed(2),curr.LastErrors,(curr.LastTicks*.05).toFixed(2),curr.LastReason])
   }else if(aborted&&n===curr.PartNo){
    rows.push([n,'ABORT','','','','',curr.FaultStep||prev.FaultStep||0])
   }else{
    missingNos.push(n)
    rows.push([n,'MISSING','','','','',prev?'采集中断漏记（PLC 仅保留最新工件快照）':'连接前已完成，主机未采集历史快照'])
   }
   this.lastRecordedPart=n
   this.hasRecordedAny=true
  }

  if(missingNos.length){
   this.incomplete=true
   this.missedCount+=missingNos.length
   const range=missingNos.length===1?partTag(missingNos[0]):`${partTag(missingNos[0])}–${partTag(missingNos.at(-1))}`
   events.push(prev
    ?`采集中断漏记 ${missingNos.length} 件（${range}），CSV 已标为 MISSING，记录不完整`
    :`连接前已有 ${missingNos.length} 件未采集（${range}），CSV 已标为 MISSING，记录不完整`)
  }
  return {rows,events,incomplete:this.incomplete,missedCount:this.missedCount,unknownGap:this.unknownGap}
 }
}
