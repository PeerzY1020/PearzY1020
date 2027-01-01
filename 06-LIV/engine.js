'use strict';
const LIV=(()=>{
  const modes={normal:'正常器件',roll:'高电流热回落',clip:'光功率计饱和',dark:'无明显激射',noise:'强光功率噪声',gap:'光功率读数缺失',resistance:'串联电阻过大',kink:'光功率突降'};
  const defaults={start:0,end:80,step:0.5,temps:[10,25,65],mode:'normal',seed:2026,hold:20};
  const limits={minSlope:.06,maxBase:.025,maxNoise:.055,maxRms:.055,maxR:.008,minPost:6};
  const round=x=>Number(x.toFixed(8));
  function validate(raw){
    const c={...raw}, bad=msg=>{throw new Error(msg)};
    for(const [k,a,b,title] of [['start',0,120,'起点'],['end',0,120,'终点'],['step',.05,5,'步长'],['hold',1,1000,'驻留时间'],['seed',1,2147483647,'随机种子']]){
      if(!Number.isFinite(c[k])||c[k]<a||c[k]>b)bad(title+'须在 '+a+' 至 '+b+' 之间');
      if(['seed','hold'].includes(k)&&!Number.isInteger(c[k]))bad(title+'须为整数');
    }
    if(typeof c.mode!=='string'||!Object.hasOwn(modes,c.mode))bad('未知模拟场景');
    if(!Array.isArray(c.temps)||!c.temps.length||c.temps.length>5||c.temps.some(t=>!Number.isFinite(t)||t<0||t>85)||new Set(c.temps).size!==c.temps.length)bad('请输入 1 至 5 个不重复的温度，范围 0 至 85 °C');
    const n=(c.end-c.start)/c.step;
    if(n<=0||Math.abs(n-Math.round(n))>1e-7)bad('终点须大于起点，扫描范围须能被步长整除');
    if(n<11-1e-7)bad('每个温度至少需要 12 个采样点');
    c.count=Math.round(n)+1;
    c.temps=c.temps.slice();
    return c;
  }
  function generator(seed){
    let s=seed>>>0;
    return ()=>{s=(Math.imul(s,1664525)+1013904223)>>>0;return (s+.5)/4294967296};
  }
  function nominal(t){
    return {threshold:15*Math.exp((t-25)/88),slope:.32*Math.exp(-(t-25)/195)};
  }
  class SourceMeter{
    constructor(){this.off()}
    setCurrent(i){
      if(!(i>=0&&i<=120)){this.off();throw Error('虚拟电流源超出量程')}
      this.enabled=true;this.i=i;
    }
    read(t,mode,g){
      if(!this.enabled)throw Error('电流源输出已关闭');
      const i=Math.max(0,this.i+(this.i?g()*.001:0));
      const r=mode==='resistance'?.013:.0036;
      const v=i?(.049-.000078*(t-25))*Math.log1p(i/1e-8)+r*i+g()*.00045:0;
      return {i:round(i),v:round(v)};
    }
    off(){this.enabled=false;this.i=0}
  }
  class PowerMeter{
    read({i},t,mode,g){
      const {threshold,slope}=nominal(t);
      const over=Math.max(0,i-threshold);
      let p=.004+.0012*Math.min(i,threshold)+slope*over;
      if(mode==='dark')p=.004+.0012*i;
      if(mode==='roll')p-=.010*Math.max(0,i-43)**2;
      if(mode==='kink'&&i>=47)p-=2;
      if(mode==='gap'&&i>=17&&i<=22)return null;
      p+=g()*(mode==='noise'?.23:.006);
      if(mode==='clip')p=Math.min(p,8);
      return round(Math.max(0,p));
    }
  }
  class Scan{
    constructor(config,source=new SourceMeter(),meter=new PowerMeter()){
      this.c=validate(config);this.source=source;this.meter=meter;
      this.index=0;this.total=this.c.count*this.c.temps.length;this.status='ready';
      this.groups=this.c.temps.map(t=>({t,rows:[],fit:null}));
    }
    next(){
      if(!['ready','running'].includes(this.status))return null;
      this.status='running';
      const c=this.c,j=this.index%c.count,group=this.groups[Math.floor(this.index/c.count)];
      try{
        if(j===0){
          const u=generator(c.seed+Math.round(group.t*10000));
          this.g=()=>Math.sqrt(-2*Math.log(u()))*Math.cos(2*Math.PI*u());
        }
        const set=round(c.start+j*c.step);
        this.source.setCurrent(set);
        const sample=this.source.read(group.t,c.mode,this.g);
        const p=this.meter.read(sample,group.t,c.mode,this.g);
        const row={id:this.index+1,ms:(this.index+1)*c.hold,t:group.t,set,...sample,p};
        group.rows.push(row);this.index++;
        if(j===c.count-1){
          this.source.off();
          group.fit=analyze(group.rows);
          if(this.index===this.total)this.status='done';
        }
        return row;
      }catch(e){this.stop('error');throw e}
    }
    pause(){if(this.status==='running'){this.source.off();this.status='paused'}}
    resume(){if(this.status==='paused')this.status='running'}
    stop(reason='stopped'){this.source.off();if(this.status!=='done')this.status=reason}
    run(){while(this.next());return this}
  }
  // Prefix moments give constant-time least-squares segments.
  function lines(data,key){
    const sums=[[0,0,0,0,0]];
    for(const {i:x,[key]:y} of data){
      const [a,b,c,d,e]=sums.at(-1);
      sums.push([a+x,b+y,c+x*x,d+x*y,e+y*y]);
    }
    return (from,to)=>{
      const n=to-from;
      const [x,y,xx,xy,yy]=sums[to].map((v,j)=>v-sums[from][j]);
      const den=xx-x*x/n;
      if(n<2||den<=0)throw Error('电流点不足或重复');
      const m=(xy-x*y/n)/den,b=(y-m*x)/n;
      const sse=Math.max(0,yy-b*y-m*xy);
      return {m,b,sse,lo:data[from].i,hi:data[to-1].i,n};
    };
  }
  function median(xs){
    xs.sort((a,b)=>a-b);
    return (xs[(xs.length-1)>>1]+xs[xs.length>>1])/2;
  }
  // Only synchronized samples enter the estimator. No access to mode or nominal().
  function analyze(rows){
    const n=rows.length,flags=[],marks=[];
    const result={flags,marks,threshold:null,slope:null,rms:null,peak:null,peakI:null,voltage:rows.at(-1)?.v??null};
    function warn(reason,row){if(!flags.includes(reason))flags.push(reason);if(row)marks.push(row.id)}
    const good=rows.filter(r=>Number.isFinite(r.p));
    const peak=good.reduce((a,r)=>!a||r.p>a.p?r:a,null);
    if(peak){result.peak=peak.p;result.peakI=peak.i}
    if(n<12){warn('采样不足');return result}
    if(rows.some((r,k)=>!Number.isFinite(r.i)||!Number.isFinite(r.v)||(k&&r.i<=rows[k-1].i))){warn('电学数据无效');return result}
    const last=rows.at(-1);
    const tail=lines(rows,'v')(Math.floor(.7*n),n);
    if(tail.lo>=10&&tail.m>limits.maxR)warn('高电流区微分电阻偏大',last);
    if(good.length<n){warn('光功率缺测',rows.find(r=>!Number.isFinite(r.p)));return result}
    const step=(last.i-rows[0].i)/(n-1);
    // Third differences suppress a smooth quadratic rollover. For white Gaussian
    // noise, median |Δ³P| is about 0.67449*sqrt(20) times the standard deviation.
    const noise=median(rows.slice(3).map((r,k)=>Math.abs(r.p-3*rows[k+2].p+3*rows[k+1].p-rows[k].p)))/3.0164;
    if(noise>limits.maxNoise){warn('光功率噪声过大');return result}
    // An isolated negative step has a much larger drop than its neighbors.
    const jump=rows.findIndex((r,k)=>{
      if(k<2)return false;
      const prev=rows[k-1].p-rows[k-2].p;
      const next=k+1<n?rows[k+1].p-r.p:prev;
      const diff=r.p-rows[k-1].p;
      return diff<-.05&&Math.min(prev,next)-diff>Math.max(.30,.03*step*step);
    });
    if(jump>0)warn('光功率突降',rows[jump]);
    if(peak.p-last.p>Math.max(.16,peak.p*.025)&&jump<0)warn('高电流热回落',peak);
    let flat=n-1;
    while(flat>0&&Math.abs(rows[flat-1].p-last.p)<.00001)flat--;
    const clipped=n-flat>=4&&last.p>1;
    if(clipped)warn('疑似功率计饱和',rows[flat]);
    const fit=lines(rows,'p');
    const w=Math.max(step>2.51?2:3,Math.ceil(2/step));
    let knee=-1;
    for(let j=0;j+w<n;j++){
      if(rows[j+w].p-rows[j].p>Math.max(.09,.085*w*step)){knee=j;break}
    }
    if(knee<0){warn('未观察到激射拐点');return result}
    if(knee===0){warn('阈前采样不足');return result}
    let end=Math.min(n,knee+w+1+Math.max(6,Math.ceil(12/step)));
    if(jump>0)end=Math.min(end,jump);
    if(clipped)end=Math.min(end,flat);
    let best=null;
    const minBase=step>=3?3:4;
    for(let k=minBase;k<=end-limits.minPost;k++){
      const a=fit(0,k),b=fit(k,end),loss=a.sse+b.sse;
      if(!best||loss<best.loss)best={a,b,loss};
    }
    if(!best||best.a.hi-best.a.lo<Math.max(1,(minBase-1.1)*step)){warn('拟合点不足');return result}
    const {a,b,loss}=best,th=(a.b-b.b)/(b.m-a.m);
    result.rms=Math.sqrt(loss/end);
    if(result.rms>limits.maxRms)warn('拟合残差过大');
    else if(Math.abs(a.m)>limits.maxBase||b.m<limits.minSlope||!Number.isFinite(th)||th<a.hi-.16||th>b.lo+.16)warn('拐点不可靠');
    else if(b.hi-th<Math.max(2,4*step)-.02)warn('阈后扫描不足');
    else Object.assign(result,{threshold:th,slope:b.m,base:a,post:b});
    return result;
  }
  const fields=['id','ms','t','set','i','v','p'];
  const rowsCSV=scan=>['sample_id,virtual_ms,temp_C,set_mA,current_mA,voltage_V,power_mW,quality',...scan.groups.flatMap(g=>g.rows.map(r=>[...fields.map(f=>r[f]),r.p===null?'MISSING':'OK'].join(',')))].join('\r\n');
  const summaryCSV=scan=>['mode,seed,run_state,temp_C,samples,Ith_mA,slope_W_A,peak_mW,peak_at_mA,V_end_V,fit_RMS_mW,base_end_mA,post_start_mA,post_end_mA,diagnosis',...scan.groups.map(({t,rows,fit:f})=>[scan.c.mode,scan.c.seed,scan.status,t,rows.length,f?.threshold,f?.slope,f?.peak,f?.peakI,f?.voltage,f?.rms,f?.base?.hi,f?.post?.lo,f?.post?.hi,!f?'INCOMPLETE':f.flags.join(' / ')||'OK'].join(','))].join('\r\n');
  const snapshot=s=>({format:'LIV-Lab/1',simulation:true,config:s.c,state:s.status,groups:s.groups});
  return {modes,defaults,limits,validate,nominal,Scan,SourceMeter,PowerMeter,analyze,rowsCSV,summaryCSV,snapshot};
})();
if(typeof module!=='undefined')module.exports=LIV;


