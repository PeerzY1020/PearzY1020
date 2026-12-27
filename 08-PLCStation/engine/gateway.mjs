import net from 'node:net'
export const tags=('State Alarm StepTicks PartNo Good Bad Aborted Paused Continuous Occupied Present Closed Opened Docked Home ClampAxis.Pos DockAxis.Pos TestRequest Valid Passed OKGate NGGate Tx ER Errors Reason LastNo LastTx LastER LastErrors LastReason LastTicks CycleTicks Route RequestID ReplyID Inject ProfileID CurrentProfile FeedHold CmdSeq LastCmd CmdStatus Tick FaultStep ClampAxis.Vel DockAxis.Vel ClampCmd DockCmd Permit.CanTest').split(' ')
// FC03 0..49: legacy words. 50..67: signed DINTs, high word first.
export const counters=['Tick','CmdSeq','PartNo','Good','Bad','Aborted','LastNo','RequestID','ReplyID']
export const registerCount=tags.length+2*counters.length
export function registerValue(s,addr){
 if(addr<tags.length)return s[tags[addr]]&0xffff
 const index=addr-tags.length
 const value=s[counters[index>>1]]
 return index%2 ? value&0xffff : value>>>16
}
export const commands=[1,2,3,4,5,6,7,11,12,13,14,15,16,17,18,21,22,23,24,31]
export const names=tags.map(t=>'PLC_PRG.'+t)
export function parse(s){
 const data={}
 for(const [,k,v] of s.matchAll(/PLC_PRG\.(\S+) = (?:[A-Z]+#)?(TRUE|FALSE|-?\d+)/g))data[k]=v==='TRUE'?1:v==='FALSE'?0:Number(v)
 for(const t of tags)if(!(t in data))throw Error('无有效读数 '+t+' '+s.slice(0,300))
 return data
}
export function gateway(read,write){
 return net.createServer(socket=>{
  let buf=Buffer.alloc(0),chain=Promise.resolve()
  socket.setTimeout(30000,()=>socket.destroy())
  socket.on('error',()=>socket.destroy())
  socket.on('data',chunk=>{
   buf=Buffer.concat([buf,chunk])
   while(buf.length>=7){
    const len=buf.readUInt16BE(4)
    if(len>254||len<2||buf.readUInt16BE(2)!==0)return socket.destroy()
    if(buf.length<6+len)return
    const req=buf.subarray(0,6+len);buf=buf.subarray(6+len)
    chain=chain.then(async()=>{
     if(socket.destroyed)return
     const fc=req[7]
     const send=body=>{
      const head=Buffer.from(req.subarray(0,7));head.writeUInt16BE(body.length+1,4)
      socket.write(Buffer.concat([head,Buffer.from(body)]))
     }
     const fail=n=>send([fc|128,n])
     if(req[6]!==1)return fail(11)
     if(fc!==3&&fc!==6)return fail(1)
     if(len!==6)return fail(3)
     const addr=req.readUInt16BE(8),val=req.readUInt16BE(10)
     const s=read()
     if(!s)return fail(11)
     if(fc===3){
      if(val<1||val>125)return fail(3)
      if(addr+val>registerCount)return fail(2)
      const body=Buffer.alloc(2+val*2);body[0]=3;body[1]=val*2
      for(let i=0;i<val;i++)body.writeUInt16BE(registerValue(s,addr+i),2+i*2)
      send(body)
     }else{
      if(addr!==100)return fail(2)
      if(!commands.includes(val))return fail(3)
      try{await write(val);send(req.subarray(7))}catch(e){fail(e.busy?6:4)}
     }
    }).catch(()=>socket.destroy())
   }
  })
 })
}
