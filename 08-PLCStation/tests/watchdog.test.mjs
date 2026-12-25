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
