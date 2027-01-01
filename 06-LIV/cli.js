const fs=require('node:fs'),path=require('node:path'),L=require('./engine');
const out=process.argv[2]||'samples';
let configs;
try{
  if(process.argv[3]){
    if(fs.statSync(process.argv[3]).size>1024*1024)throw new Error('配置文件超过 1 MB 上限');
    const parsed=JSON.parse(fs.readFileSync(process.argv[3],'utf8').replace(/^\uFEFF/,''));
    if(!parsed||typeof parsed!=='object'||Array.isArray(parsed))throw new Error('配置文件顶层须为 JSON 对象');
    const keys=Object.keys(parsed);
    if(!keys.length)throw new Error('配置文件不能为空对象');
    const unknown=keys.filter(k=>!Object.hasOwn(L.defaults,k));
    if(unknown.length)throw new Error('存在未知配置字段: '+unknown.join(', '));
    configs=[L.validate({...L.defaults,...parsed})];
  }else{
    configs=Object.keys(L.modes).map(mode=>L.validate({...L.defaults,mode}));
  }
}catch(err){
  console.error('配置读取失败:',err.message);
  process.exit(1);
}
fs.mkdirSync(out,{recursive:true});
for(const c of configs){
  const s=new L.Scan(c).run();
  const write=(ext,str)=>fs.writeFileSync(path.join(out,c.mode+ext),str);
  write('-raw.csv','\ufeff'+L.rowsCSV(s));
  write('-summary.csv','\ufeff'+L.summaryCSV(s));
  write('.json',JSON.stringify(L.snapshot(s),null,2));
  console.log(c.mode,s.index,s.groups.map(g=>g.fit.flags.join('/')||'OK').join(' | '));
}
