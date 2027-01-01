const fs=require('node:fs'),crypto=require('node:crypto');
process.chdir(__dirname);
const read=f=>fs.readFileSync(f,'utf8').replace(/\r\n/g,'\n');
const hashes=[];
const html=read('index.html')
  .replace('<link rel="stylesheet" href="style.css">',()=>'<style>'+read('style.css')+'</style>')
  .replace(/<script src="(engine|ui).js"><\/script>/g,(_,name)=>{
    const src=read(name+'.js');
    hashes.push("'sha256-"+crypto.createHash('sha256').update(src).digest('base64')+"'");
    return '<script>'+src+'</script>';
  })
  .replace("default-src 'self' file:;","default-src 'none'; script-src "+hashes.join(' ')+";");
fs.writeFileSync('LIV-Lab.html',html);
console.log('LIV-Lab.html',Buffer.byteLength(html),'bytes');
