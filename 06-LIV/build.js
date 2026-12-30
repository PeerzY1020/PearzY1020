const fs=require('node:fs');
process.chdir(__dirname);
const read=f=>fs.readFileSync(f,'utf8').replace(/\r\n/g,'\n');
const html=read('index.html').replace('<link rel="stylesheet" href="style.css">',()=>'<style>'+read('style.css')+'</style>').replace(/<script src="(engine|ui).js"><\/script>/g,(_,name)=>'<script>'+read(name+'.js')+'</script>');
fs.writeFileSync('LIV-Lab.html',html);
console.log('LIV-Lab.html',Buffer.byteLength(html),'bytes');
