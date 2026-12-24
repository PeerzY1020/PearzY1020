'use strict';
// Inline the application for portable, offline use. Only the bundled scripts may run.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const read=name=>fs.readFileSync(path.join(__dirname,name),'utf8').replace(/\r\n/g,'\n');
const hashes=[];
const html=read('index.html')
 .replace('<link rel="stylesheet" href="style.css">',()=>'<style>'+read('style.css')+'</style>')
 .replace(/<script src="([^"]+)"><\/script>/g,(_,name)=>{
    const src=read(name);
    hashes.push("'sha256-"+crypto.createHash('sha256').update(src).digest('base64')+"'");
    return '<script>'+src+'</script>';
 })
 .replace("default-src 'self' file:;","default-src 'none'; script-src "+hashes.join(' ')+";");
fs.writeFileSync(path.join(__dirname,'DDM-Lab.html'),html);
