const fs=require('node:fs'),path=require('node:path'),L=require('./engine');
const out=process.argv[2]||'samples';
fs.mkdirSync(out,{recursive:true});
const configs=process.argv[3]?[{...L.defaults,...JSON.parse(fs.readFileSync(process.argv[3],'utf8').replace(/^\uFEFF/,''))}]:Object.keys(L.modes).map(mode=>({...L.defaults,mode}));
for(const c of configs){
  const s=new L.Scan(c).run();
  const write=(ext,str)=>fs.writeFileSync(path.join(out,c.mode+ext),str);
  write('-raw.csv','\ufeff'+L.rowsCSV(s));
  write('-summary.csv','\ufeff'+L.summaryCSV(s));
  write('.json',JSON.stringify(L.snapshot(s),null,2));
  console.log(c.mode,s.index,s.groups.map(g=>g.fit.flags.join('/')||'OK').join(' | '));
}
