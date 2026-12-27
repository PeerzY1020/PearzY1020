import test from 'node:test'
import assert from 'node:assert/strict'
import net from 'node:net'
import {once} from 'node:events'
import {gateway,registerCount,counters,tags} from '../engine/gateway.mjs'

test('FC03 preserves old words and exposes all nine counters at 50..67',async t=>{
 const data=Object.fromEntries(tags.map(k=>[k,0]))
 data.Tx=-153
 const server=gateway(()=>data,()=>assert.fail())
 server.listen(0,'127.0.0.1')
 await once(server,'listening')
 const socket=net.createConnection(server.address().port,'127.0.0.1')
 t.after(()=>{socket.destroy();server.close()})
 await once(socket,'connect')
 async function read(start,count){
  const req=Buffer.from([0,1,0,0,0,6,1,3,0,start,0,count])
  socket.write(req)
  let message=Buffer.alloc(0)
  do{message=Buffer.concat([message,(await once(socket,'data'))[0]])}
  while(message.length<6||message.length<6+message.readUInt16BE(4))
  return message
 }
 assert.equal(registerCount,68)
 const indices=[43,40,3,4,5,6,26,34,35]
 assert.deepEqual(counters,indices.map(i=>tags[i]))
 for(const tick of [65535,65536,65537,2147483647,-2147483648,-1,0]){
  counters.forEach((k,j)=>data[k]=(tick+17*j)|0)
  const response=await read(0,68)
  assert.equal(response[7],3)
  assert.equal(response[8],136)
  assert.equal(response.readInt16BE(9+2*22),-153)
  indices.forEach((i,j)=>{
   assert.equal(response.readUInt16BE(9+2*i),data[tags[i]]&65535)
   assert.equal(response.readInt32BE(9+100+4*j),data[tags[i]])
  })
  assert.equal((await read(50,2)).readInt32BE(9),tick)
  assert.deepEqual((await read(0,50)).subarray(9),response.subarray(9,109))
 }
 assert.deepEqual([...(await read(67,2)).subarray(7)],[131,2])
})
