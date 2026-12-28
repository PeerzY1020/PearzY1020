const {chromium}=require("playwright"),assert=require('node:assert/strict'),{pathToFileURL}=require("node:url"),path=require("node:path");
(async()=>{
const browser=await chromium.launch({channel:'chrome',headless:true});
try{
const page=await browser.newPage({viewport:{width:1120,height:820}}),err=[];
page.on('pageerror',e=>err.push(String(e)));
const click=s=>page.locator(s).click({timeout:2500}),txt=s=>page.locator(s).innerText();
await page.goto(pathToFileURL(path.resolve('第一课-自动耦合.html')).href);
for(let sel of ['[data-dx="5"]','[data-dx="5"]','[data-dz="-10"]']){await click(sel);console.log(await txt('#reading'))}
assert.match(await txt('#reading'),/0.157/);
await click('#next');for(let i=1;i<12;i++)await click('#again');assert.match(await txt('#meter'),/0.004618/);
await click('#toReplay');await click('#play');await page.waitForTimeout(410);await click('#play');assert.ok(parseInt(await txt('#count'))>1);
await click('#end');assert.match(await txt('#details'),/未找到/);
for(let m of ['clean','hybrid','spiral','grid']){
await page.selectOption('#method',m);await click('#end');console.log(m,await txt('#details'));assert.match(await txt('#details'),/达标/)}
await page.selectOption('#method','climb');await page.selectOption('#which','384');await click('#end');assert.match(await txt('#details'),/超差/);
let download=page.waitForEvent('download');await click('#export');const dl=await download;
assert.equal(require("node:fs").readFileSync(await dl.path(),'utf8').split('\n').length,177);
for(let width of [360,1100]){
await page.setViewportSize({width,height:850});
for(let i of [3,2,1]){await click('nav button:nth-child('+i+')');assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));}}
if(process.argv[2]){await page.goto(pathToFileURL(process.argv[2]).href);
for(let s of ['[data-x="5"]','[data-x="5"]','[data-z="10"]','[data-z="-10"]','[data-z="-10"]']){await click(s);console.log(await txt('#optical-loss'))}
assert.equal(await txt('#optical-result'),'已达标');}assert.deepEqual(err,[]);console.log("OK")
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
