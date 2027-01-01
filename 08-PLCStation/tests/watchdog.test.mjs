import test from 'node:test'
import assert from 'node:assert/strict'
import {ScanWatchdog} from '../engine/watchdog.mjs'

test('a repeated scan stays online until the timeout',()=>{
 const w=new ScanWatchdog(3000)
 assert.deepEqual(w.observe(1,1000),{advanced:true,recovered:false,expired:false,tripped:false})
 assert.equal(w.online(3999),true)
 assert.deepEqual(w.observe(1,3999),{advanced:false,recovered:false,expired:false,tripped:false})
 assert.equal(w.online(3999),true)
})

test('a stopped scan trips once at the timeout',()=>{
 const w=new ScanWatchdog(3000)
 w.observe(8,1000)
 assert.deepEqual(w.observe(8,4000),{advanced:false,recovered:false,expired:true,tripped:true})
 assert.equal(w.online(4000),false)
 assert.deepEqual(w.observe(8,5000),{advanced:false,recovered:false,expired:true,tripped:false})
})

test('scan advance restores online state and reports recovery once',()=>{
 const w=new ScanWatchdog(3000)
 w.observe(14,1000)
 w.observe(14,4000)
 assert.deepEqual(w.observe(15,4050),{advanced:true,recovered:true,expired:false,tripped:false})
 assert.equal(w.online(4050),true)
 assert.deepEqual(w.observe(15,4100),{advanced:false,recovered:false,expired:false,tripped:false})
})

test('invalid timeout and scan values are rejected',()=>{
 assert.throws(()=>new ScanWatchdog(0),RangeError)
 const w=new ScanWatchdog()
 assert.throws(()=>w.observe(Number.NaN,1000),TypeError)
})

test('old scan after a timeout cannot restore communication',()=>{
 const w=new ScanWatchdog()
 w.observe(100,0)
 w.observe(100,3000)
 assert.equal(w.observe(99,3050).advanced,false)
 assert.equal(w.online(3050),false)
 assert.equal(w.observe(100,3100).recovered,false)
 assert.equal(w.online(3100),false)
 assert.equal(w.observe(101,3150).recovered,true)
})
test('rollback locks out controls even before timeout',()=>{
 const w=new ScanWatchdog()
 w.observe(600,0)
 assert.equal(w.observe(599,50).tripped,true)
 assert.equal(w.online(50),false)
 for(const t of [2,3,4])assert.equal(w.observe(t,t*100).advanced,false)
 assert.equal(w.online(400),false)
})
test('restart needs consecutive advancing clean idle snapshots',()=>{
 const w=new ScanWatchdog()
 w.observe(600,0)
 assert.equal(w.observe(1,50,true).advanced,false)
 assert.equal(w.observe(1,100,true).advanced,false)
 assert.equal(w.observe(2,150,false).advanced,false)
 assert.equal(w.observe(3,200,true).advanced,false)
 const r=w.observe(4,250,true)
 assert.ok(r.restarted&&r.advanced&&r.recovered&&w.online(250))
})
test('signed DINT rollovers progress normally and stale frames do not',()=>{
 const w=new ScanWatchdog()
 for(const [n,t] of [[2147483646,0],[2147483647,50],[-2147483648,100],[-2147483647,150]])
  assert.equal(w.observe(n,t).advanced,true)
 assert.equal(w.observe(2147483647,200).advanced,false)
 assert.throws(()=>w.observe(2147483648,300),TypeError)
 assert.throws(()=>w.observe(1.5,300),TypeError)
})

test('a stale restart candidate cannot unlock the station',()=>{
 const w=new ScanWatchdog(3000)
 w.observe(500,0)
 w.observe(1,100,true)
 assert.equal(w.observe(2,3100,true).advanced,false)
 assert.equal(w.online(3100),false)
 assert.equal(w.observe(3,3150,true).restarted,true)
})


test('restart recovers cleanly even after signed DINT wraps into negative values',()=>{
 const w=new ScanWatchdog(3000)
 w.observe(2147483647,0)
 assert.equal(w.observe(-2147483648,50).advanced,true)
 assert.equal(w.observe(1,100,true).advanced,false)
 const r=w.observe(2,150,true)
 assert.ok(r.restarted&&r.advanced&&r.recovered&&w.online(150))
})
