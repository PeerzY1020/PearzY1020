'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const L=require('../engine');
const make=options=>new L.Scan({...L.defaults,...options});
const simulate=options=>make(options).run();
const checkOff=s=>{assert.equal(s.source.enabled,false);assert.equal(s.source.i,0)};
test('步进、同步编号、虚拟时间与温度切换',()=>{
  const s=make();let r;
  while((r=s.next())){
    assert.equal(r.id,s.index);assert.equal(r.set,((r.id-1)%161)*.5);
    assert.equal(r.ms,20*r.id);assert.equal(r.t,s.c.temps[Math.floor((r.id-1)/161)]);
    assert.ok(Math.abs(r.i-r.set)<.01);
    assert.ok([r.p,r.v].every(Number.isFinite));
    if(r.id%161===0)checkOff(s);
  }
  assert.equal(s.index,483);assert.equal(s.status,'done');checkOff(s);
});
test('暂停、继续和手动停止保持记录与归零',()=>{
  const s=make();for(let i=0;i<91;i++)s.next();s.pause();checkOff(s);
  assert.equal(s.next(),null);s.resume();assert.equal(s.next().id,92);
  s.stop();checkOff(s);assert.equal(s.next(),null);assert.equal(s.groups[0].fit,null);
  assert.match(L.summaryCSV(s),/INCOMPLETE/);
  const a=make();a.next();a.pause();a.resume();a.run();
  assert.deepEqual(a.groups,simulate().groups);
});
test('功率计抛异常时仍关断电流',()=>{
  const s=new L.Scan(L.defaults,new L.SourceMeter(),{read(){throw Error('模拟仪器错误')}});
  assert.throws(()=>s.next(),/模拟仪器错误/);checkOff(s);
  assert.equal(s.status,'error');assert.equal(s.index,0);
});
test('参数边界、端点和小数步长',()=>{
  for(const invalid of [{step:0},{step:3},{step:NaN},{start:90},{end:150},{end:5},{temps:[]},{temps:[25,25]},{temps:[90]},{hold:0},{seed:1.3},{mode:'any'}])assert.throws(()=>make(invalid));
  const s=simulate({step:.1,start:1.1,end:49.9,temps:[25]});
  assert.equal(s.index,489);assert.equal(s.groups[0].rows.at(-1).set,49.9);
});
test('自定义无噪声折线，算法不依赖生成模型',()=>{
  const rows=Array.from({length:161},(_,k)=>{
    const i=k/2;return {i,v:1+.003*i,p:i<18.38?.003*i:.003*18.38+.411*(i-18.38)}
  });
  const f=L.analyze(rows);
  assert.ok(Math.abs(f.threshold-18.38)<1e-7&&Math.abs(f.slope-.411)<1e-7);
});
test('固定种子可复现，换种子会改变读数，温度顺序不改变噪声序列',()=>{
  const a=simulate().groups[1];
  const readings=g=>g.rows.map(({id,ms,...measurements})=>measurements);
  assert.deepEqual(readings(a),readings(simulate({temps:[25,10]}).groups[0]));
  assert.deepEqual(a,simulate().groups[1]);
  assert.notDeepEqual(a.rows,simulate({seed:94}).groups[1].rows);
});
test('扫描区间不跨阈值时拒报，短区间不误报未覆盖的高电流故障',()=>{
  for(const config of [{end:10},{start:40},{end:16}]){
    const f=simulate({...config,temps:[25]}).groups[0].fit;
    assert.equal(f.threshold,null);assert.equal(f.slope,null);assert.ok(f.flags.length);
  }
  assert.deepEqual(simulate({mode:'roll',end:40,temps:[25]}).groups[0].fit.flags,[]);
});
const expected={normal:'',roll:'高电流热回落',clip:'疑似功率计饱和',dark:'未观察到激射拐点',noise:'光功率噪声过大',gap:'光功率缺测',resistance:'高电流区微分电阻偏大',kink:'光功率突降'};
for(const [mode,reason] of Object.entries(expected))test('三温度判定 · '+L.modes[mode],()=>{
  const s=simulate({mode});
  for(const g of s.groups){
    const f=L.analyze(g.rows);
    assert.deepEqual(f.flags,reason?[reason]:[]);
    if(['noise','gap','dark'].includes(mode)){assert.equal(f.threshold,null);assert.equal(f.slope,null)}
    else{assert.ok(Math.abs(f.threshold-L.nominal(g.t).threshold)<.05);assert.ok(Math.abs(f.slope-L.nominal(g.t).slope)<.002)}
  }
});
test('CSV、JSON 与采样点一一对应，缺失光功率不能写作 0',()=>{
  const s=simulate({mode:'gap'});
  const raw=L.rowsCSV(s).split('\r\n'),summary=L.summaryCSV(s).split('\r\n');
  assert.equal(raw.length,484);assert.equal(summary.length,4);
  const missing=s.groups.flatMap(g=>g.rows).filter(r=>r.i>=17&&r.i<=22);
  assert.ok(missing.length>0);
  assert.deepEqual(raw.filter(line=>line.endsWith(',,MISSING')).map(line=>+line.split(',')[0]),missing.map(r=>r.id));
  assert.deepEqual(JSON.parse(JSON.stringify(L.snapshot(s))).groups,s.groups);
  for(const row of s.groups.flatMap(g=>g.rows)){
    const parts=raw[row.id].split(',');
    assert.equal(+parts[5],row.v);assert.equal(parts[6],String(row.p??''));
  }
});
test('正常模型回归 · 7 档步长 × 18 个温度 × 11 个种子',()=>{
  let count=0,maxI=0,maxS=0;
  for(const step of [.05,.1,.25,.5,1,2,2.5])for(let seed=1;seed<=11;seed++)for(let t=0;t<=85;t+=5){
    const f=simulate({step,seed,temps:[t]}).groups[0].fit;
    assert.deepEqual(f.flags,[]);
    maxI=Math.max(maxI,Math.abs(f.threshold-15*Math.exp((t-25)/88)));
    maxS=Math.max(maxS,Math.abs(f.slope-.32*Math.exp(-(t-25)/195)));
    count++;
  }
  console.log({count,maxI,maxS});
  assert.ok(maxI<.06&&maxS<.002);
});

test('扩展扫描范围及粗步进下区分热回落、突降、饱和和强噪声',()=>{
  let cases=0;
  for(const mode of ['roll','clip','kink','noise'])
    for(const step of [.05,.25,.5,1,2,2.5,4,5])
      for(const end of [80,120])
        for(let t=0;t<=85;t+=5){
          const f=simulate({mode,step,end,temps:[t]}).groups[0].fit;
          assert.equal(f.flags[0],expected[mode],[mode,step,end,t].join('/'));
          cases++;
        }
  console.log({faultCases:cases});
});

test('a JSON array cannot silently select a different scan scenario',()=>{
  for(const engine of [L,require('../web/engine')]){
    assert.throws(()=>new engine.Scan({...engine.defaults,mode:['dark']}),/未知模拟场景/);
  }
});


test('合法粗步长 4 mA 与 5 mA 在低温 0°C 下仍可准确提取正常器件阈值',()=>{
  for(const engine of [L,require('../web/engine')]){
    for(const step of [4,5]){
      const f=new engine.Scan({...engine.defaults,start:0,end:80,step,temps:[0],seed:2026}).run().groups[0].fit;
      assert.deepEqual(f.flags,[]);
      assert.ok(Math.abs(f.threshold-engine.nominal(0).threshold)<.25);
      assert.ok(Math.abs(f.slope-engine.nominal(0).slope)<.01);
    }
  }
});

test('根目录与 web 版引擎保持一致',()=>{
  const fs=require('node:fs'),path=require('node:path');
  const rootSrc=fs.readFileSync(path.join(__dirname,'..','engine.js'),'utf8').replace(/\r\n/g,'\n').trim();
  const webSrc=fs.readFileSync(path.join(__dirname,'..','web','engine.js'),'utf8').replace(/\r\n/g,'\n').trim();
  assert.equal(rootSrc,webSrc);
});


test('CLI 拒绝顶层非对象、空对象及未知字段的 JSON 配置且不建目录或覆盖已有输出',()=>{
  const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),cp=require('node:child_process');
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'liv-cli-'));
  try{
    const outDir=path.join(dir,'out');
    fs.mkdirSync(outDir);
    const sentinel=path.join(outDir,'normal-raw.csv');
    fs.writeFileSync(sentinel,'KEEP');
    const freshOut=path.join(dir,'not-created');
    for(const payload of ['[{"mode":"dark"}]','null','"dark"','123','{}','{"typo":true}']){
      const cfg=path.join(dir,'bad.json');
      fs.writeFileSync(cfg,payload);
      const r1=cp.spawnSync(process.execPath,[path.join(__dirname,'..','cli.js'),outDir,cfg],{encoding:'utf8'});
      assert.notEqual(r1.status,0);
      assert.equal(fs.readFileSync(sentinel,'utf8'),'KEEP');
      const r2=cp.spawnSync(process.execPath,[path.join(__dirname,'..','cli.js'),freshOut,cfg],{encoding:'utf8'});
      assert.notEqual(r2.status,0);
      assert.equal(fs.existsSync(freshOut),false);
    }
  }finally{
    fs.rmSync(dir,{recursive:true,force:true});
  }
});
