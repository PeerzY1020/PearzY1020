'use strict';
const fs=require('node:fs'),path=require('node:path');
const root=path.resolve(__dirname,'..');
const arr=(n=128)=>Buffer.alloc(n);
const pack=b=>b.toString('hex').match(/../g).join(' ');
function put(b,pos,values){
  values.forEach((v,i)=>b.writeUInt16BE(v&65535,pos+i*2));
}
function id(b,a,v){b.write(v.padEnd(16),a,'ascii')}
function sum(b,a,z){b[z]=b.subarray(a,z).reduce((s,v)=>s+v,0)&255}
const limits=[[80*256,-10*256,70*256,0],[36000,30000,35000,31000],[30000,1000,25000,2000],[20000,2000,16000,3500],[16000,400,12000,900]];
const curr=[10906,32900,18100,7499,263];
function sfp(rx=263){
 const a=arr(256),b=arr(256);
 a[0]=3;a[92]=104;a[93]=128;a[94]=12;
 id(a,20,'DEMO OPTICS');id(a,40,'SFP-10G-LR');id(a,68,'LAB-S001');
 put(b,0,limits.flat());put(b,96,[...curr.slice(0,4),rx]);
 if(rx<400)b[113]=64;
 sum(a,0,63);sum(a,64,95);sum(b,0,95);
 return Buffer.concat([a,b]);
}
function qsfp(){
 const b=arr(384);b[0]=b[128]=17;b[1]=8;b[220]=60;
 id(b,148,'DEMO OPTICS');id(b,168,'QSFP28-100G-LR4');id(b,196,'LAB-Q004');
 put(b,22,[8650]);put(b,26,[33018]);
 put(b,34,[2000,3400,1900,2100,8700,8200,9200,8000,6300,7900,9600,7100]);
 [128,144,184,192,176].forEach((a,i)=>put(b,a+128,limits[i]));
 sum(b,128,191);sum(b,192,223);return b;
}
function cmis(){
 const l=arr(),a=arr(),b=arr(),t=arr(),v=arr();
 l[0]=a[0]=24;l[1]=0x53;l[3]=6;b[31]=3;b[32]=7;
 id(a,1,'DEMO OPTICS');id(a,20,'QDD-800G-DR8');id(a,38,'LAB-C008-0523');
 put(l,14,curr.slice(0,2));
 [128,136,184,176,192].forEach((a,i)=>put(t,a-128,limits[i]));
 put(v,26,[7499,8650,6390,8290,9950,7800,9310,6950]);
 put(v,42,[18100,17840,16950,18430,17360,17400,16790,18360]);
 put(v,58,[3550,4130,263,5300,3970,4510,2580,4920]);
 v[150-128]=4;
 sum(a,0,94);sum(b,0,127);sum(t,0,127);
 return {protocol:'CMIS',pages:{lower:pack(l),'00':pack(a),'01':pack(b),'02':pack(t),'11':pack(v)}};
}
if(require.main===module){
 const edge=sfp(400);put(edge,352,[-2560]);
 const missing=cmis();delete missing.pages['02'];
 const bad=cmis();bad.pages['01']=bad.pages['01'].split(' ').map((x,i)=>i===32?'1f':x).join(' ');
 const files={'cmis-8ch.json':cmis(),'sfp-low.bin':sfp(),'qsfp-4ch.hex':pack(qsfp()).replace(/(.{47}) /g,'$1\n'),'sfp-edge.bin':edge,'cmis-missing.json':missing,'cmis-invalid.json':bad,'sfp-short.bin':sfp().subarray(0,360),'sfp-normal.bin':sfp(3200)};
 const built={};
 for(const [name,data] of Object.entries(files)){
   fs.writeFileSync(path.join(root,'samples',name),Buffer.isBuffer(data)||typeof data==='string'?data:JSON.stringify(data,null,2));
   built[name]=Buffer.isBuffer(data)?Array.from(data):data;
 }
 fs.writeFileSync(path.join(root,'demos.js'),'const demos='+JSON.stringify(built)+';\n');
}
module.exports={sfp,qsfp,cmis,put,sum,pack};
