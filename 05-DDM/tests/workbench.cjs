// Run with Playwright available to Node and Microsoft Edge installed.
const {chromium}=require('playwright'),assert=require('node:assert/strict');
const path=require('node:path'),fs=require('node:fs'),{pathToFileURL}=require('node:url');
const root=path.join(__dirname,'..');
const output=path.resolve(process.argv[2]||path.join(root,'docs'));
fs.mkdirSync(output,{recursive:true});
(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true});
 try{
 const errors=[];
 for(const [w,h,dpr] of [[1440,940,1],[1228,690,1.25],[1024,640,1.5],[820,710,1],[390,844,1]]){
  const p=await browser.newPage({viewport:{width:w,height:h},deviceScaleFactor:dpr});
  p.setDefaultTimeout(4500);
  p.on('pageerror',e=>errors.push(e.message));
  p.on('console',m=>{if(m.type()==='error')errors.push(m.text())});
  const check=async label=>{
   const dims=await p.evaluate(()=>[document.documentElement.scrollWidth,innerWidth,...Array.from(document.querySelectorAll('button,select,#stats>div,.rail,.head')).filter(el=>el.clientWidth>0&&el.scrollWidth>el.clientWidth+2).map(e=>e.id||e.innerText)]);
   assert.equal(dims[0],dims[1],label+' '+JSON.stringify(dims));
   if(dims.length>2)console.log(label,dims);
   assert.deepEqual(errors,[]);
  };
  const shot=async name=>{
   await p.evaluate(()=>{window.scrollTo(0,0);document.getElementById('side').scrollTop=0;document.activeElement.blur()});
   await p.screenshot({path:path.join(output,name+'.png'),fullPage:true,scale:'css'});
  };
  const click=s=>p.locator(s).click();
  const change=(s,v)=>p.selectOption(s,v);
  const download=async s=>{const [d]=await Promise.all([p.waitForEvent('download'),click(s)]);return fs.readFileSync(await d.path(),'utf8')};
  await p.goto(pathToFileURL(path.join(root,w===820?'index.html':'DDM-Lab.html')).href);
  await check('initial');
  assert.match(await p.innerText('#stats'),/-15.80/);
  if(w===1440){
   await shot('preview');
   await p.pdf({path:path.join(output,'sample-report.pdf'),preferCSSPageSize:true,printBackground:true});
  }
  if(w===390)await shot('narrow');
  await click('tr[data-lane="1"]');assert.match(await p.innerText('#stats'),/36.200/);
  await click('#units button:last-child');assert.match(await p.innerText('#stats'),/0.7499/);
  await click('[data-view=threshold]');await check('detail');
  await click('[data-view=raw]');await change('#page','11');assert.match(await p.innerText('#bytes'),/0x80/);
  await check('raw');
  await click('[data-view=home]');
  await click('#units button:first-child');
  if(w===1440){
   await click('#save');const j=await download('#json');
   assert.equal(JSON.parse(j).summary.alarms,1);
   await click('#save');assert.match(await download('#csv'),/QDD-800G/);
   for(let i=0;i<8;i++){
    await change('#sample',{index:i});await check('sample '+i);
    await click('[data-view=threshold]');await check('threshold '+i);
   }
   await click('#open');await p.setInputFiles('#file',path.join(root,'samples','sfp-normal.bin'));
   await p.waitForSelector('#import',{state:'hidden'});assert.match(await p.innerText('#identity'),/8472/);
   await click('#open');await p.fill('#paste','00 zz');await click('#parse');assert.ok(await p.innerText('#error'));
   await p.fill('#paste',j);await click('#parse');assert.match(await p.innerText('#stats'),/-15.80/);
  }
  await click('#simToggle');
  const drawer=async()=>{if(w<=800&&!await p.isVisible('#side'))await click('#drawer')};
  await drawer();await click('[data-fault=break]');await check('break');
  assert.match(await p.innerText('#stats'),/−∞/);
  if(w===1024)await shot('scaled');
  await drawer();await click('[data-fault=normal]');
  await drawer();await click('#lablink');await click('#i2cRead');assert.match(await p.innerText('#i2cDump'),/18 53/);
  await check('lab');
  if(w===1440){
   await change('#model','SFF-8472');await change('#i2cPage','A2');
   await p.fill('#i2cAddr','96');await p.fill('#i2cLen','2');await click('#i2cRead');
   assert.match(await p.innerText('#i2cDump'),/0x60    2[78] /);
   await p.fill('#i2cAddr','255');await click('#i2cRead');assert.match(await p.innerText('#i2cDump'),/失败/);
   await change('#model','SFF-8636');assert.equal(await p.locator('tbody tr').count(),4);
   await change('#model','CMIS');await change('#i2cPage','11');await p.fill('#i2cAddr','186');await click('#i2cRead');
   assert.match(await p.innerText('#i2cDump'),/0xBA/);
   await p.fill('#coldTarget','-30');await p.fill('#dwell','2');await p.fill('#cycles','1');await click('#cycleStart');
   assert.ok(await p.isDisabled('#model'));await p.waitForFunction(()=>document.getElementById('cycleState').innerText.includes('完成'));
   assert.equal((await download('#cycleCsv')).trim().split('\n').length,5);
   await click('#cycleStart');await click('#cycleStop');assert.match(await p.innerText('#cycleState'),/中止/);
   await click('#cycleStart');await click('#simToggle');assert.ok(await p.isHidden('#simMain'));
   await click('#simToggle');await change('#rate','10');await click('#demo');
   await p.waitForFunction(()=>DDMLab.sim.time===30);
   assert.match(await p.innerText('#stats'),/-4\./);
   assert.match(await p.innerText('#transitions'),/低告警/);
   assert.equal((await download('#history')).trim().split('\n').length,249);
   await change('#i2cPage','11');await click('#i2cRead');await shot('simulation');
   await check('replay');
  }
  await click('#simToggle');await check('restore');
  console.log('PASS',w,h,dpr);await p.close();
 }
 assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
