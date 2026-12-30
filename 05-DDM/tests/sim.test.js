'use strict';
const test=require('node:test'),a=require('node:assert/strict');
const {decode,toMw}=require('../parser');
const {Run,defaults,channels,presets}=require('../sim');
const {cmis,sfp,qsfp,pack}=require('./fixtures');
const templates={'cmis-8ch.json':cmis(),'sfp-normal.bin':Array.from(sfp(3200)),'qsfp-4ch.hex':pack(qsfp())};
const get=(s,key,lane=s.lane)=>s.result.rows.find(r=>r.key===key&&r.lane===lane);
for(const [protocol,n] of Object.entries(channels)){
 const run=()=>new Run(protocol,templates);
 test(protocol+' reimport JSON report without trusting computed fields',()=>{
   const s=run();s.step({cut:true});
   const report=JSON.parse(JSON.stringify(s.result));
   report.rows[0].value=999;
   report.summary.status='正常';
   a.deepEqual(decode(report),s.result);
   if(protocol==='CMIS'){
     report.laneCountOverride=4;
     a.deepEqual(decode(report).lanes,[1,2,3,4]);
   }
 });
 test(protocol+' normal, quantized, snapshot round-trip and reproducible reset',()=>{
   const s=run(),first=s.snapshot;
   a.equal(s.result.summary.status,'正常');a.equal(s.result.lanes.length,n);
   a.ok(Math.abs(get(s,'tx').value-toMw(-1.25))<0.004);
   for(let i=0;i<30;i++)s.demoStep();
   const csv=s.csv();a.equal(csv.split('\r\n').length,1+n*31);
   a.deepEqual(s.events.map(e=>e.after),['低预警','低告警','正常']);
   a.equal(s.events.at(-1).time,22);
   s.reset();a.deepEqual(s.snapshot,first);a.equal(s.events.length,0);
   for(let i=0;i<30;i++)s.demoStep();
   a.equal(s.csv(),csv);a.deepEqual(s.result,decode(JSON.parse(JSON.stringify(s.snapshot))));
 });
 test(protocol+' lane isolation, loss, cut, flags, recovery',()=>{
   const s=run(),ref=run();
   for(let lane=1;lane<=n;lane++){
     s.step(presets.attenuation,lane);ref.step();
     const rx=get(s,'rx');
     a.ok(Math.abs(rx.value-0.0263)<=0.0002);a.deepEqual(rx.flags,['低告警']);
     a.equal(s.result.summary.alarms,1);
     for(const r of s.result.rows)if(r.key!=='rx'||r.lane!==lane)a.deepEqual(r,get(ref,r.key,r.lane));
     s.step(presets.break);ref.step();a.equal(get(s,'rx').value,0);
     a.equal(get(s,'rx').reason,null);a.equal(get(s,'rx').comparison,'低告警');
     s.step(defaults());ref.step();a.equal(s.result.summary.status,'正常');
     a.deepEqual(s.snapshot,ref.snapshot);
   }
 });
 test(protocol+' thermal response, supply and emission faults',()=>{
   const s=run(),ref=run();
   s.step(presets.heat);a.ok(s.temp>40&&s.temp<45);
   for(let t=0;t<24;t++)s.step();
   a.deepEqual(get(s,'temp',0).flags,['高告警']);
   for(let t=0;t<30;t++)s.step(defaults());
   a.equal(s.result.summary.status,'正常');
   s.step(presets.brownout);a.deepEqual(get(s,'vcc',0).flags,['低告警']);
   s.reset();s.step(presets.laser);ref.step();
   a.deepEqual(get(s,'bias').flags,['高告警']);a.deepEqual(get(s,'tx').flags,['低告警']);
   a.deepEqual(get(s,'rx'),get(ref,'rx'));
   s.step({remote:-6,loss:6});a.deepEqual(get(s,'rx').flags,['低预警']);
   a.throws(()=>s.step({loss:NaN}));a.throws(()=>s.step({},n+1));
 });
 test(protocol+' flags match independent comparisons across all inputs',()=>{
   const s=run();
   for(let t=0;t<100;t++){
     s.step({ambient:t<50?-30:90,supply:2.7+t*0.012,bias:t*0.8,tx:t*0.16-12,remote:3,loss:t*0.3},t%n+1);
     a.deepEqual(s.result.issues,[]);
     for(const r of s.result.rows)a.deepEqual(r.flags,r.comparison==='正常'?[]:[r.comparison]);
   }
 });
}

test('reject array protocol names before choosing a register layout',()=>{
 for(const protocol of Object.keys(channels)){
   a.throws(()=>new Run([protocol],templates),/不支持该仿真协议/);
 }
});
