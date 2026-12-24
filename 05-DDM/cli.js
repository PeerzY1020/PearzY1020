'use strict';
const fs=require('node:fs');
const DDM=require('./parser');
const [path,protocol='auto',format='json']=process.argv.slice(2);
try {
 if(!path||!['json','csv'].includes(format))throw Error('node cli.js <文件> [auto|SFF-8472|SFF-8636|CMIS] [json|csv]');
 if(fs.statSync(path).size>1048576)throw Error('单文件限 1 MB');
 const d=DDM.decode(DDM.read(fs.readFileSync(path),path),protocol);
 process.stdout.write((format==='csv'?DDM.csv(d):JSON.stringify(d,null,2))+'\n');
}catch(e){console.error(e.message);process.exitCode=2}
