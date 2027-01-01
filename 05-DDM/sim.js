'use strict';
// The encoder writes independently of decoder row addresses and comparisons.
// Only the fixed identity and threshold pages of the three demo templates are reused.
const DDMSim=(()=>{
 const codec=typeof module==='undefined'?DDM:require('./parser');
 const templates={'CMIS':'cmis-8ch.json','SFF-8636':'qsfp-4ch.hex','SFF-8472':'sfp-normal.bin'};
 const ranges={ambient:[-45,90,25],supply:[2.7,3.9,3.3],tx:[-12,4,-1.25],bias:[0,80,36.2],remote:[-10,3,0],loss:[0,30,4]};
 const defaults=()=>({...Object.fromEntries(Object.entries(ranges).map(([k,v])=>[k,v[2]])),cut:false});
 const presets={normal:{},attenuation:{loss:15.8},break:{cut:true},heat:{ambient:78},brownout:{supply:2.9},laser:{bias:66,tx:-9}};
 const channels={'CMIS':8,'SFF-8636':4,'SFF-8472':1};
 const keys=['temp','vcc','bias','tx','rx'];
 function encoder(protocol,demos){
   const source=demos[templates[protocol]];
   const initial=codec.decode(typeof source==='string'?codec.fromHex(source):source);
   const pages=Object.fromEntries(Object.entries(initial.pages).map(([k,x])=>[k,codec.fromHex(x)]));
   const sfp=protocol==='SFF-8472',cmis=protocol==='CMIS';
   const lower=pages[sfp?'A2':'lower'],upper=pages['11'];
   const limits=pages[sfp?'A2':cmis?'02':'03'];
   const thresholdStarts=sfp?[0,8,16,24,32]:cmis?[0,8,56,48,64]:[0,16,56,64,48];
   const bounds=thresholdStarts.map((a,i)=>Array.from({length:4},(_,j)=>{
     const n=limits[a+j*2]*256+limits[a+j*2+1];
     return !i&&n>=32768?n-65536:n;
   }));
   const biasMult=cmis&&pages['01']?([1,2,4,1][(pages['01'][32]>>3)&3]):1;
   function put(i,lane,reading){
     const n=Math.round(reading*[256,10000,500/biasMult,10000,10000][i]);
     if(!Number.isFinite(n)||n<(i?0:-32768)||n>(i?65535:32767))throw RangeError('读数超出寄存器量程');
     const addr=sfp?96+2*i:cmis?[14,16,42,26,58][i]+2*lane:[22,26,42,50,34][i]+2*lane;
     const target=cmis&&i>=2?upper:lower;
     target[addr]=n>>8;target[addr+1]=n&255;
     // Instantaneous highest severity per metric, no latched interrupt model.
     const flag=bounds[i].findIndex((v,j)=>j%2?n<v:n>v);
     if(flag<0)return;
     if(sfp)lower[[112,112,112,112,113][i]+(flag>=2?4:0)]|=1<<([7,5,3,1,7][i]-(flag%2));
     else if(!cmis)lower[[6,7,11,13,9][i]+Math.floor(lane/2)]|=1<<(7-flag-4*(lane%2));
     else if(i<2)lower[9]|=1<<(i*4+flag);
     else upper[[0,0,15,11,21][i]+flag]|=1<<lane;
   }
   return (temp,vcc,lanes)=>{
     // Dynamic bytes are outside these templates' checksum regions.
     if(sfp){lower.fill(0,112,118);lower[110]=lanes[0].rx===0?2:0}
     else if(cmis){lower[9]=0;upper.fill(0,11,19);upper.fill(0,21,25)}
     else lower.fill(0,6,15);
     put(0,0,temp);put(1,0,vcc);
     lanes.forEach((v,l)=>{put(2,l,v.bias);put(3,l,v.tx);put(4,l,v.rx)});
     return {protocol,pages:Object.fromEntries(Object.entries(pages).map(([k,v])=>[k,Array.from(v,codec.hex).join(' ')]))};
   };
 }
 class Run{
   constructor(protocol,demos){
     if(typeof protocol!=='string'||!Object.hasOwn(templates,protocol))throw Error('不支持该仿真协议');
     this.protocol=protocol;this.encode=encoder(protocol,demos);this.reset();
   }
   reset(lane){
     this.time=-1;this.temp=40;this.seed=2026;this.history=[];this.events=[];
     this.controls=defaults();this.lane=lane??Math.min(3,channels[this.protocol]);this.step();
   }
   jitter(){
     this.seed=(Math.imul(this.seed,1664525)+1013904223)>>>0;
     return this.seed/2147483648-1;
   }
   step(patch={},lane=this.lane){
     if(!Number.isInteger(lane)||lane<1||lane>channels[this.protocol])throw RangeError('无效通道');
     const c={...this.controls,...patch};
     for(const [k,[min,max]] of Object.entries(ranges)){
       if(!Number.isFinite(c[k])||c[k]<min||c[k]>max)throw RangeError('参数越界 '+k);
     }
     if(typeof c.cut!=='boolean')throw TypeError('无效断纤状态');
     this.controls=c;this.lane=lane;this.time++;
     this.temp+=(c.ambient+15-this.temp)*(1-Math.exp(-1/12));
     const temp=this.temp+this.jitter()*0.025,vcc=c.supply+this.jitter()*0.001;
     const base=defaults();
     const lanes=Array.from({length:channels[this.protocol]},(_,i)=>{
       const p=i+1===lane?c:base;
       const tx=codec.toMw(p.tx+this.jitter()*0.015);
       const rx=codec.toMw(p.remote-p.loss+this.jitter()*0.015);
       return {bias:Math.max(0,p.bias+this.jitter()*0.03),tx,rx:p.cut?0:rx};
     });
     this.snapshot=this.encode(temp,vcc,lanes);
     this.result=codec.decode(this.snapshot);
     const prev=this.history.at(-1);
     const points={};
     for(const r of this.result.rows){
       const id=r.key+r.lane;
       const before=prev?.points[id].status;
       points[id]={value:r.value,status:r.status};
       if(before&&before!==r.status){
         const name=(r.lane?'CH '+String(r.lane).padStart(2,'0')+' ':'')+r.label;
         this.events.push({time:this.time,name,before,after:r.status,reading:codec.format(r)});
       }
     }
     if(this.events.length>200)this.events.splice(0,this.events.length-200);
     this.history.push({time:this.time,lane,controls:{...c},points});
     if(this.history.length>3600)this.history.shift();
     return this.result;
   }
   demoStep(){
     const t=this.time+1;
     return this.step({...defaults(),loss:t<=5||t>=22?4:Math.min(16,t-1),cut:t>=18&&t<22});
   }
   csv(){
     const lines=['time_s,protocol,target_lane,ambient_C,supply_V,local_tx_dBm,bias_set_mA,remote_tx_dBm,loss_dB,cut,lane,temp_C,vcc_V,bias_mA,tx_mW,rx_mW,tx_dBm,rx_dBm,temp_status,vcc_status,bias_status,tx_status,rx_status'];
     const db=x=>x===0?'-Inf':codec.toDbm(x).toFixed(4);
     for(const f of this.history){
       const c=f.controls;
       for(const l of this.result.lanes){
         const readings=keys.map((k,i)=>f.points[k+(i<2?0:l)]);
         const values=readings.map(r=>r.value);
         lines.push([f.time,this.protocol,f.lane,c.ambient,c.supply,c.tx,c.bias,c.remote,c.loss,+c.cut,l,...values,db(values[3]),db(values[4]),...readings.map(r=>r.status)].join(','));
       }
     }
     return '\ufeff'+lines.join('\r\n');
   }
 }
 return {Run,defaults,presets,ranges,channels};
})();
if(typeof module!=='undefined')module.exports=DDMSim;

