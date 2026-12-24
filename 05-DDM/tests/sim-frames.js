'use strict';
const fs=require('node:fs'),path=require('node:path');
const {Run,channels}=require('../sim');
const {cmis,sfp,qsfp,pack}=require('./fixtures');
const templates={'cmis-8ch.json':cmis(),'sfp-normal.bin':Array.from(sfp(3200)),'qsfp-4ch.hex':pack(qsfp())};
for(const protocol of Object.keys(channels)){
 const sim=new Run(protocol,templates);
 for(let t=0;t<=30;t++){
   if(t)sim.demoStep();
   if(![0,12,15,18,22,30].includes(t))continue;
   const p=sim.snapshot.pages;
   const [ext,bytes]=protocol==='CMIS'?['json',JSON.stringify(sim.snapshot)]:
     protocol==='SFF-8472'?['bin',Buffer.from((p.A0+p.A2).replaceAll(' ',''),'hex')]:
     ['hex',[p.lower,p['00'],p['03']].join(' ')];
   fs.writeFileSync(path.join(process.argv[2],protocol+'-'+t+'.'+ext),bytes);
 }
}
