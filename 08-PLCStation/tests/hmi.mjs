import {tmpdir} from 'node:os'
import {mkdtempSync,copyFileSync,unlinkSync} from 'node:fs'
import {spawn} from 'node:child_process'
import readline from 'node:readline'
import {resolve} from 'node:path'
import {setTimeout as delay} from 'node:timers/promises'
const cp=spawn(process.execPath,[process.env.CHROME_BIN,'--isolated','--headless','--viewport=1440x1024','--no-usage-statistics','--no-performance-crux'],{stdio:['pipe','pipe','inherit'],windowsHide:true})
const queue=new Map();let id=0
readline.createInterface({input:cp.stdout}).on('line',s=>{let m=JSON.parse(s);if(queue.has(m.id))queue.get(m.id)(m)})
const rpc=(method,params)=>new Promise(ok=>{queue.set(++id,ok);cp.stdin.write(JSON.stringify({jsonrpc:'2.0',id,method,params})+'\n')})
try{
await rpc('initialize',{protocolVersion:'2025-06-18',capabilities:{},clientInfo:{name:'station08',version:'1'}})
cp.stdin.write(JSON.stringify({jsonrpc:'2.0',method:'notifications/initialized'})+'\n')
const invoke=async(name,args={})=>{const r=await rpc('tools/call',{name,arguments:name==='new_page'?args:{pageId:2,...args}});if(r.error||r.result.isError)throw Error(JSON.stringify(r).slice(0,500));return r.result.content[0].text}
console.log(await invoke('new_page',{url:'http://127.0.0.1:18088/'}))
await delay(700)
const run=async source=>(await invoke('evaluate_script',{function:'()=>{'+source+'}'}))
const js=async expr=>{
 const result=await run('return '+expr)
 const block=result.match(/```json\s*([\s\S]*?)```/)
 if(!block)throw Error(result.slice(0,500))
 return JSON.parse(block[1])
}
const check=async(expr,msg,ms=4000)=>{
 const until=Date.now()+ms
 while(Date.now()<until){
  if(await js('!!('+expr+')')){console.log('PASS '+msg);return}
  await delay(180)
 }
 throw Error(msg+': '+await js('document.getElementById("notice").innerText'))
}
const el=id=>'document.getElementById("'+id+'")'
const click=async selector=>{
 await check('!document.querySelector(\''+selector+'\').disabled',selector+' enabled')
 await run('document.querySelector(\''+selector+'\').click()')
 await delay(350)
}
const cmd=n=>click('[data-n="'+n+'"]')
const temp=mkdtempSync(resolve(tmpdir(),'plc08-'))
const pic=async name=>{
 const filePath=resolve(temp,name+'.png')
 await invoke('take_screenshot',{filePath,fullPage:true})
 copyFileSync(filePath,resolve('runtime',name+'.png'))
 unlinkSync(filePath)
}
const status=expr=>el('step')+'.innerText.includes("'+expr+'")'
await check(status('S10'),'ready')
await click('#replay')
await check(el('link')+'.innerText.includes("只读") && [...document.querySelectorAll("[data-n]")].every(x=>x.disabled)','read-only replay')
await click('[data-part="7"]')
await check(el('alert')+'.textContent.includes("E104")','jump to aborted part')
await click('#play')
const cursor=await js(el('cursor')+'.value')
await delay(1400)
await check(el('cursor')+'.value>'+cursor,'playback advances')
await click('#play')
await run("document.getElementById('filter').value='NG';document.getElementById('filter').dispatchEvent(new Event('change'))")
await check(el('history')+'.rows.length===2','NG filter')
await click('[data-part="3"]')
await delay(400)
await pic('replay')
await run("document.getElementById('filter').value='';document.getElementById('filter').dispatchEvent(new Event('change'))")
await click('#live')
await check(el('mode')+'.textContent==="就绪"','back to live')
await cmd(1)
await check(status('S40'),'auto test',8000)
await delay(460);await pic('active')
await cmd(3)
await check(el('mode')+'.textContent==="已暂停"','pause')
await cmd(4)
await check(status('S10'),'resume and complete',10500)
await cmd(13);await check(el('inj')+'.textContent==="已注入"','injection')
await cmd(1)
await check(el('alert')+'.textContent.includes("E104")','timeout alarm',13000)
await check('document.querySelector(\'[data-n="6"]\').disabled','reset inhibited')
await pic('alarm')
await cmd(7);await cmd(6)
await check(status('S10'),'ordered reset',7600)
await check(el('history')+'.innerText.includes("ABORT")','abort record')
await pic('recovery')
await invoke('resize_page',{width:390,height:844})
await delay(420)
await check('document.documentElement.scrollWidth<=innerWidth','mobile document width')
await pic('mobile')
console.log((await invoke('list_console_messages',{types:['error','warn']})).slice(0,600))
}finally{cp.stdin.end()}


