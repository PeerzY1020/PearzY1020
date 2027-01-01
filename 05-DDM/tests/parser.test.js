'use strict';
const test=require('node:test');
const a=require('node:assert/strict');
const {decode,read,fromHex,toDbm,toMw,format,csv}=require('../parser');
const {sfp,qsfp,cmis,put,sum,pack}=require('./fixtures');
function set(c,key,pos,n){
 const b=Buffer.from(fromHex(c.pages[key]));
 b[pos-(key==='lower'?0:128)]=n;c.pages[key]=pack(b);return c;
}
const get=(d,key,lane)=>d.rows.find(r=>r.key===key&&r.lane===lane);
test('SFP identity, units, power conversion and alarm evidence',()=>{
 const d=decode(sfp());
 a.deepEqual([d.meta.vendor,d.meta.part,d.meta.serial],['DEMO OPTICS','SFP-10G-LR','LAB-S001']);
 a.deepEqual(d.rows.map(r=>r.value),[10906/256,3.29,36.2,0.7499,0.0263]);
 a.equal(format(d.rows[3]),'-1.25 dBm');a.equal(format(d.rows[4]),'-15.80 dBm');
 a.deepEqual(d.rows[4].flags,['低告警']);a.equal(d.summary.alarms,1);
});
test('Signed temperature includes negative one LSB',()=>{
 const b=sfp(2000);put(b,352,[-1]);a.equal(decode(b).rows[0].value,-1/256);
});
test('0 mW differs from missing data',()=>{
 const r=decode(sfp(0)).rows[4];a.equal(r.value,0);a.equal(format(r),'−∞ dBm');a.equal(r.dbm,null);
 a.equal(decode(sfp().subarray(0,361)).rows[4].value,null);
});
test('linear and logarithmic power round trip',()=>{
 for(const v of [.0001,.0263,.75,1,6.5535])a.ok(Math.abs(toMw(toDbm(v))-v)<1e-12);
 a.equal(toMw(-Infinity),0);a.equal(toDbm(0),-Infinity);a.throws(()=>toDbm(-1));a.throws(()=>toMw(NaN));
});
for(const [n,expected] of [[399,'低告警'],[400,'低预警'],[899,'低预警'],[900,'正常'],[12000,'正常'],[12001,'高预警'],[16000,'高预警'],[16001,'高告警']]){
 test('Rx threshold boundary '+n,()=>a.equal(decode(sfp(n)).rows[4].comparison,expected));
}
test('latched alarm survives a recovered reading',()=>{
 const b=sfp(2000);b[369]=64;
 const r=decode(b).rows[4];a.equal(r.comparison,'正常');a.equal(r.status,'低告警');
});
test('flags ignored when not advertised',()=>{
 const b=sfp(2000);b[93]=0;b[368]=255;sum(b,64,95);
 a.equal(decode(b).summary.status,'正常');
});
test('SFP high and low alarm and warning bits',()=>{
 for(let i=0;i<5;i++)for(let j=0;j<4;j++){
  const b=sfp(2000);b[368+(i>>2)+(j>>1)*4]=1<<(7-2*(i%4)-j%2);
  a.deepEqual(decode(b).rows[i].flags,[['高告警','低告警','高预警','低预警'][j]]);
 }
});
test('SFP not ready and contradictory calibration',()=>{
 const b=sfp();b[366]=1;a.ok(decode(b).rows.every(r=>r.value===null));
 b[366]=0;b[92]|=16;a.equal(decode(b).summary.unknown,5);
});
test('external calibration, signed offsets, gain, Rx polynomial and limits',()=>{
 const b=sfp(2000);b[92]=88;sum(b,64,95);
 put(b,332,[128,100,256,-5,256,-256,256,10]);
 b.writeFloatBE(1,324);b.writeFloatBE(12,328);sum(b,256,351);
 const r=decode(b).rows;
 a.deepEqual(r.map(x=>x.value),[10906/256-1,3.291,18.3,.7494,.2012]);
 a.equal(r[2].thresholds[0],30.2);a.equal(r[4].thresholds[1],.0412);
 b.writeFloatBE(NaN,312);a.equal(decode(b).rows[4].value,null);
});
test('invalid threshold order never produces a normal verdict',()=>{
 const b=sfp(2000);put(b,288,[10,500]);sum(b,256,351);
 a.equal(decode(b).rows[4].status,'待核验');
});
test('SFF checksums and ASCII',()=>{
 const b=sfp(2000);b[20]=0;b[95]++;b[351]++;
 const d=decode(b);a.equal(d.issues.length,4);a.equal(d.summary.status,'待核验');
});
test('QSFP per-lane high and low nibble and 03 thresholds',()=>{
 const b=qsfp();b[9]=0x14;b[12]=0x02;b[14]=0x80;
 const d=decode(b);a.equal(d.rows.length,14);a.equal(get(d,'rx',1).status,'低预警');
 a.equal(get(d,'rx',2).status,'低告警');a.equal(get(d,'bias',4).status,'高预警');
 a.equal(get(d,'tx',3).status,'高告警');a.equal(get(d,'tx',4).value,.71);
 a.equal(get(d,'rx',1).thresholds[1],.04);
});
test('QSFP compact and sequential layouts equivalent',()=>{
 const b=qsfp();a.deepEqual(decode(b).rows,decode(Buffer.concat([b.slice(0,256),Buffer.alloc(256),b.slice(256)])).rows);
});
test('flat memory ignores surplus threshold page',()=>{
 const b=qsfp();b[2]=4;a.equal(decode(b).summary.unknown,14);
});
test('CMIS scale 1, 2 and 4 for readings and thresholds',()=>{
 for(let i=0;i<3;i++){
  const r=get(decode(set(cmis(),'01',160,7+(i<<3))),'bias',1);
  a.equal(r.value,36.2*2**i);a.equal(r.thresholds[0],60*2**i);
 }
});
test('CMIS reserved encoding suppresses bias only',()=>{
 const d=decode(set(cmis(),'01',160,31));a.equal(d.summary.unknown,8);a.equal(get(d,'rx',3).value,.0263);
});
test('CMIS media lane mask is not a channel count',()=>{
 const d=decode(set(cmis(),'00',210,0xfa));a.deepEqual(d.lanes,[1,3]);a.equal(get(d,'rx',3).status,'低告警');
});
test('CMIS missing thresholds and alarm source independent',()=>{
 const c=cmis();delete c.pages['02'];const d=decode(c);
 a.equal(d.summary.unknown,25);a.equal(get(d,'rx',3).status,'低告警');a.equal(get(d,'rx',3).comparison,null);
});
test('CMIS module flags & upper lane bit',()=>{
 const c=set(set(cmis(),'lower',9,0x81),'11',143,128);
 const d=decode(c);a.equal(d.rows[0].status,'高告警');a.equal(d.rows[1].status,'低预警');
 a.equal(get(d,'bias',8).status,'高告警');
});
test('CMIS absent monitor capability and state',()=>{
 const c=set(set(cmis(),'01',159,0),'lower',3,0);const d=decode(c);
 a.equal(d.rows[0].value,null);a.ok(d.issues.some(t=>t.includes('ModuleReady')));
});
test('JSON 256 byte page captures and compact binary',()=>{
 const c=cmis(), full=cmis();full.pages['00']=c.pages.lower+' '+c.pages['00'];delete full.pages.lower;
 const b=Buffer.concat(['lower','00','01','02','11'].map(k=>Buffer.from(fromHex(c.pages[k]))));
 a.deepEqual(decode(full).rows,decode(c).rows);a.deepEqual(decode(b).rows,decode(c).rows);
});
test('parse address HEX with comments and reject gaps',()=>{
 a.deepEqual(Array.from(fromHex('0000: 03 0x04 # id\n0002: 00FF')),[3,4,0,255]);
 for(const s of ['03 0','00 zz','0002: 11'])a.throws(()=>fromHex(s));
});
test('reject empty, unknown, oversize and non-byte data',()=>{
 for(const b of [[],[255,255],[0,0],[127,11],[3,256],{pages:{lower:[24],foo:[0]}},null])a.throws(()=>decode(b));
 a.throws(()=>read(Buffer.alloc(1048577)));
});
test('CSV contains raw values, UTF-8 BOM and spreadsheet-safe identity',()=>{
 const b=sfp();b[20]=61;const s=csv(decode(b));a.equal(s.charCodeAt(0),65279);
 a.ok(s.includes("'="));a.ok(s.includes('0.0263'));a.equal(s.split('\r\n').length,6);
});
test('all SFP truncation points retain only fully present words',()=>{
 const b=sfp(2000);
 for(let n=1;n<=512;n++) {
   const d=decode(b.slice(0,n));
   a.equal(d.rows[4].value,n<362?null:.2);
   if(n<362)a.notEqual(d.summary.status,'正常');
 }
});

test('CMIS Page 01h checksum skips bytes 128-129',()=>{
  const sample=cmis();
  const b=Buffer.from(fromHex(sample.pages['01']));
  b[0]=0x12;b[1]=0x34;
  sum(b,2,127);
  sample.pages['01']=pack(b);
  const ok=decode(sample);
  a.ok(!ok.issues.some(w=>w.includes('校验和不符')));
  b[127]=(b[127]+1)&255;
  sample.pages['01']=pack(b);
  const bad=decode(sample);
  a.ok(bad.issues.some(w=>w.includes('01 [255] 校验和不符')));
});
