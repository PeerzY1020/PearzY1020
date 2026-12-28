import fs from 'node:fs'
import {connect} from './mcp.mjs'
const read=p=>fs.readFileSync(p,'utf8').trim()
const parts=path=>{const [declaration,implementation]=read('plc/'+path+'.st').split('(* BODY *)');return {declaration:declaration.trim(),implementation:implementation.trim()}}
const {call,end}=await connect()
let log=[]
async function run(name,args={}){
 const s=await call(name,args);log.push(name+'\n'+s);console.log(name,s);return s
}
try{
 // Use the bundled project by default. An explicit seed supports a fresh build.
 const arg=process.argv.indexOf('--initial')
 const seed=arg<0?null:process.argv[arg+1]
 const initial=Boolean(seed && !seed.startsWith('--'))
 fs.copyFileSync(initial?seed:'plc/Station08.project','runtime/Build.project')
 await run('open_project',{path:'Build.project'})
 await run('create_graphical',{...JSON.parse(read('plc/FB_Permit.json')),replace:!initial})
 await run(initial?'create_object':'write_object',{...(initial?{kind:'function_block',name:'FB_Axis'}:{path:'FB_Axis'}),...parts('FB_Axis')})
 await run('write_object',{path:'PLC_PRG',...parts('PLC_PRG')})
 await run('save_project')
 await run('get_project_tree');await run('list_tasks')
 const out=await run('compile',{deep:true,clean:true})
 if(!out.includes('0 error(s), 0 warning(s)'))throw Error('Build failed')
 await run('codesys_sim_start',{run:true})
 await run('codesys_sim_read',{names:['State','Tick','Cmd','ClampAxis.Pos','Present','Permit.CanTest'].map(x=>'PLC_PRG.'+x)})
 await run('codesys_sim_stop')
 await run('close_project')
 fs.copyFileSync('runtime/Build.project','runtime/Station08.project')
 fs.copyFileSync('runtime/Build.project','plc/Station08.project')
 fs.writeFileSync('runtime/build.txt',log.join('\n\n'))
}finally{end()}
