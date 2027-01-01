import {spawn} from 'node:child_process'
import {createInterface} from 'node:readline'
import {resolve} from 'node:path'
import {existsSync,mkdirSync} from 'node:fs'
export async function connect(){
 const candidates=[process.env.CODESYS_EXE,'C:/Program Files/CODESYS 3.5.22.60/CODESYS/Common/CODESYS.exe','C:/Program Files/CODESYS/CODESYS/Common/CODESYS.exe'].filter(Boolean)
 const exe=candidates.find(p=>existsSync(p))||process.env.CODESYS_EXE||''
 const profile=process.env.CODESYS_PROFILE||'CODESYS V3.5 SP22 Patch 6'
 if(!exe||!existsSync(exe))throw Error('找不到 CODESYS，请设置 CODESYS_EXE 和 CODESYS_PROFILE')
 const cli=resolve('vendor/dist/cli.mjs')
 if(!existsSync(cli))throw Error('找不到内置 MCP 桥接文件 vendor/dist/cli.mjs')
 mkdirSync('runtime',{recursive:true})
 const cp=spawn(process.execPath,[cli,'--no-viewer','--no-shared','--codesys-path',exe,'--codesys-profile',profile,'--workspace',resolve('runtime')],{windowsHide:true,stdio:['pipe','pipe','inherit'],env:{...process.env,CODESYS_MCP_STATE_DIR:resolve('runtime/state')}})
 let id=0; const pending=new Map()
 createInterface({input:cp.stdout}).on('line',line=>{
  let msg;try{msg=JSON.parse(line)}catch{return}
  if(msg.id!=null&&pending.has(msg.id))pending.get(msg.id)(msg)
 })
 cp.on('exit',()=>{for(const fn of pending.values())fn({error:{message:'MCP 服务退出'}})})
 function request(method,params){
  return new Promise((ok,bad)=>{
   const n=++id,t=setTimeout(()=>{pending.delete(n);bad(Error('MCP timeout '+method))},180000)
   pending.set(n,msg=>{clearTimeout(t);pending.delete(n);msg.error?bad(Error(msg.error.message)):ok(msg.result)})
   cp.stdin.write(JSON.stringify({jsonrpc:'2.0',id:n,method,params})+'\n')
  })
 }
 const init=await request('initialize',{protocolVersion:'2025-06-18',capabilities:{},clientInfo:{name:'Station08',version:'1.0'}})
 console.error(init.serverInfo)
 cp.stdin.write(JSON.stringify({jsonrpc:'2.0',method:'notifications/initialized'})+'\n')
 async function call(name,args={}){
  for(let i=0;i<8;i++){
   const r=await request('tools/call',{name:'codesys',arguments:{action:name,args}})
   const s=r.content.map(x=>x.text).join('\n')
   if(s.includes('is still running in CODESYS')){name='result';args={};continue}
   if(/CODESYS is still starting/i.test(s)){await new Promise(r=>setTimeout(r,2000));continue}
   if(r.isError)throw Error(s)
   return s
  }
  throw Error('CODESYS 启动超时')
 }
 return {call,end:()=>cp.stdin.end(),request}
}
