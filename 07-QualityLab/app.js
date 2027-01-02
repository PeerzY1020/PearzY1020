const $=id=>document.getElementById(id), main=$('main'), P=D.plan, B=D.batches, E=D.doe, G=D.msa;
const seriesBlue='#3a6a9b',blue='#203f61',orange='#df8139',slate='#94a3b8',fmt=(n,d=4)=>n==null?'—':Number(n).toFixed(d),pv=n=>n==null?'不可检验':n<.0001?'&lt;0.0001':fmt(n);
const tabs={home:'验证总览',doe:'DOE 与方差分析',spc:'SPC 与能力',msa:'量具 GR&R',risk:'PFMEA 与 8D'};
const shortTabs={home:'总览',doe:'DOE',spc:'SPC',msa:'GR&R',risk:'PFMEA 与 8D'};
const labels={before:'调整前',after:'调整后',fault:'故障注入',fix:'撤销故障'}, factors=['A 横向预偏 / μm','B 轴向偏差 / μm','C 角度 / mrad','D 固化位移 / μm'];
const box=(h,b)=>'<section class="box">'+(h?'<h2>'+h+'</h2>':'')+b+'</section>', grid=(a,b,cl='grid')=>'<div class="'+cl+'">'+a+b+'</div>';
const cards=(...items)=>'<div class="cards">'+items.map(([t,n,u,b,c,meta])=>{
 const m=meta||{};
 const chip=m.chip?'<span class="delta '+(m.chipCls||'')+'">'+m.chip+'</span>':'';
 return '<section class="stat-card"><div class="stat-top"><span>'+t+'</span>'+chip+'</div><div class="num '+(c||'')+'">'+n+'<i>'+u+'</i></div><small>'+b+'</small></section>';
}).join('')+'</div>';
const tag=(s,w=false)=>'<span class="tag '+(w?'warn':'')+'">'+s+'</span>',msg=(s,w=false)=>'<div class="'+(w?'alert':'note')+'">'+s+'</div>',table=(h,rows,cl='')=>'<div class="scroll"><table class="'+cl+'"><thead><tr>'+h.split('|').map(t=>'<th>'+t+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(t=>'<td>'+t+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
function title(a,h,links=[]){
 $('downloads').innerHTML=links.map(([k,t])=>'<a href="'+k+'" download><span>'+t+'</span><span class="mono">↓</span></a>').join('');
 return '<div class="printTitle">光模块制造工艺质量分析　/　'+h+'　·　离线仿真'+(h==='批次验证'?'　'+labels[scenario]:h==='过程稳定性与能力判定'?'　'+labels[batch]:'')+'</div>';
}
const legend=items=>'<div class="legend">'+items.map(([s,c])=>'<span><i class="dot" style="background:'+c+'"></i>'+s+'</span>').join('')+'</div>';
const svg=(b,w,h)=>'<div class="scroll"><svg class="plot" viewBox="0 0 '+w+' '+h+'">'+b+'</svg></div>';
const line=(x,y,u,v,c,dash='')=>'<line x1="'+x+'" y1="'+y+'" x2="'+u+'" y2="'+v+'" stroke="'+c+'" stroke-dasharray="'+dash+'"/>',txt=(x,y,t,a='middle')=>'<text x="'+x+'" y="'+y+'" text-anchor="'+a+'">'+t+'</text>';
const dot=(x,y,c,r,t)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+c+'"><title>'+t+'</title></circle>';
const path=(points,c,width=2,dash="none")=>'<polyline fill="none" stroke="'+c+'" stroke-width="'+width+'" stroke-dasharray="'+dash+'" stroke-linejoin="round" points="'+points.map(p=>p.join(',')).join(' ')+'"/>';
let scenario='after',trend=0,frame=100,clock=null,offset=E.candidate[0],shift=P.new_recipe_cure_um;
const icons={home:'M3 4h7v7H3z M14 4h7v7h-7z M3 15h7v5H3z M14 15h7v5h-7z',doe:'M9 3h6m-5 0v7l-7 10h18l-7-10V3M7 14h10',spc:'M3 3v18h18M5 14l5-6 5 7 6-10',msa:'M4 3v18M4 6h16v5M4 16h11v-4M8 6v3m4-3v3m4-3v3',risk:'M12 3L2 20h20L12 3zM12 9v4m0 3v1',play:'M6 4l13 8-13 8z',pause:'M8 5v14m8-14v14'};
const icon=k=>'<svg aria-hidden="true" viewBox="0 0 24 24"><path d="'+icons[k]+'"/></svg>';
function openSide(open=!document.body.classList.contains('open')){
 document.body.classList.toggle('open',open);
 $('drawer').setAttribute('aria-expanded',String(open));
 $('drawer').textContent=open?'收起操作':'参数与操作';
}
function goControl(k,m='loss',i=null){
 batch=k;metric=m;requested=i;openSide(false);
 if(location.hash==='#spc')draw();else location.hash='spc';
}
const row=(k,v)=>'<div class="kv"><span>'+k+'</span><b>'+v+'</b></div>';
function trialInputs(){
 return '<div class="line"><h2>横向预偏试算</h2><button class="linkbtn" onclick="resetTrial()">复位</button></div>'+
 '<div class="caption">B、C 归零 · 二次回归模型</div>'+
 '<label for="a" class="line"><span>A 横向预偏 / μm</span><output id="av"></output></label>'+
 '<input id="a" type="range" min="-.45" max=".45" step=".01" value="'+offset+'" oninput="predict()">'+
 '<div class="bounds"><span>−0.45</span><span>0</span><span>+0.45</span></div>'+
 '<label>D 固化位移 / μm<select id="d" onchange="predict()">'+P.levels[3].map(v=>'<option '+(v===shift?'selected':'')+'>'+v+'</option>').join('')+'</select></label>'+
 '<div class="field">预测损耗</div><div id="prediction" aria-live="polite"></div><small>试算不改变已保存的批次读数。</small>';
}
function resetTrial(){$('a').value=E.candidate[0];$('d').value=P.new_recipe_cure_um;predict()}
function fit(a,d){
 const u=[a,0,0,d].map((x,i)=>(x-P.levels[i][1])/(P.levels[i][2]-P.levels[i][1])),z=[1,...u,...u.map(x=>x*x-2/3)];
 for(let i=0;i<4;i++)for(let j=i+1;j<4;j++)z.push(u[i]*u[j]);
 return z.reduce((s,t,i)=>s+t*E.b[i],0);
}
function predict(){
 offset=+$('a').value;shift=+$('d').value;
 $('av').textContent=fmt(offset,2);
 $('prediction').innerHTML='<div class="num ok">'+fmt(fit(offset,shift))+'<i>dB</i></div>';
 if($('response')){$('response').innerHTML=response();$('shiftLabel').textContent=fmt(shift,2)}
}
function axis(width,height,xmin,xmax,ymax,yticks,xticks,prec){
 const L=49,R=width-21,T=15,H=height-31,X=x=>L+(x-xmin)/(xmax-xmin)*(R-L),Y=y=>H-y/ymax*(H-T);
 let s='';
 for(let i=0;i<=yticks;i++){let y=ymax*i/yticks;s+=line(L,Y(y),R,Y(y),'var(--grid)')+txt(L-8,Y(y)+4,fmt(y,prec),'end')}
 for(let v of xticks){const x=X(v);s+=line(x,T,x,H,'var(--grid)')+txt(x,H+20,v)}
 return {s,X,Y,L,R,T,H}
}
function dims(id,base=224){
 const w=Math.max(322,Math.round($(id).getBoundingClientRect().width));
 return [w,Math.round(Math.min(base+32,Math.max(base-24,w*.43)))];
}
const referenceBatch={before:'after',after:'before',fix:'fault',fault:'fix'};
function distribution(){
 const [w,h]=dims('hist'),ref=referenceBatch[scenario];
 const pair=[ref,scenario],data=pair.map(k=>B[k].loss.values),n=w<455?30:42;
 const high=Math.ceil(Math.max(...data.flat(),P.loss_usl_db)*10)/10,lo=Math.min(0,...data.flat());
 const freq=data.map(v=>{let bins=Array(n).fill(0);for(let x of v)bins[Math.min(n-1,Math.floor(n*(x-lo)/(high-lo)))]++;return bins});
 const max=Math.ceil(Math.max(...freq.flat())/40)*40;
 let {s,X,Y,L,R,T,H}=axis(w,h,lo,high,max,4,Array.from({length:Math.round(high*10)+1},(_,i)=>i/10),0);
 const bin=(R-L)/n;
 freq.forEach((a,j)=>a.forEach((v,i)=>{const x=L+i*bin;s+='<rect x="'+x+'" y="'+Y(v)+'" width="'+(bin-.7)+'" height="'+(H-Y(v))+'" fill="'+[slate,seriesBlue][j]+'" opacity=".88"><title>'+labels[pair[j]]+' · '+fmt(lo+i*(high-lo)/n,3)+' 至 '+fmt(lo+(i+1)*(high-lo)/n,3)+' dB · '+v+' 件</title></rect>'}));
 const u=X(P.loss_usl_db);s+=line(u,T,u,H,orange,'5 4')+txt(u+5,T+12,'USL '+P.loss_usl_db,'start');
 return legend([[labels[ref],slate],[labels[scenario],seriesBlue],['单件上限',orange]])+svg(s,w,h);
}
function response(){
 const [w,h]=dims('response'),a=Array.from({length:91},(_,i)=>(i-45)/100),v=a.map(x=>fit(x,shift)),limit=Math.ceil(Math.max(...v,E.pred)*1.1*10)/10;
 let {s,X,Y,H}=axis(w,h,-.45,.45,limit,4,w<400?[-.45,-.2,0,.2,.45]:[-.45,-.3,-.15,0,.15,.3,.45],2);
 const x=X(offset),y=Y(fit(offset,shift));
 s+=path(a.map((t,i)=>[X(t),Y(v[i])]),'var(--measure)',2.2)+line(x,y,x,H,'var(--point)','4 3')+dot(x,y,'var(--point)',5,fmt(fit(offset,shift))+' dB');
 a.forEach((t,i)=>s+='<rect class="hit" x="'+(X(t)-(w-70)/180)+'" y="8" width="'+((w-70)/90)+'" height="'+(H-8)+'" onclick="chooseA('+t+')"><title>A '+fmt(t,2)+' μm · '+fmt(v[i])+' dB</title></rect>');
 return legend([['预测损耗 '+fmt(fit(offset,shift))+' dB','var(--measure)'],['A = '+fmt(offset,2)+' μm','var(--point)']])+svg(s,w,h);
}
function chooseA(v){$('a').value=v;predict()}
function changeScenario(k){stopReplay();scenario=k;frame=100;draw()}
function setTrend(v){trend=v;paintTrend()}
function paintTrend(){
 const s=B[scenario].loss,k=trend?'r':'m',values=s[k],n=values.length;
 const w=Math.max(322,Math.round($('timeline').getBoundingClientRect().width)),h=w<590?176:168;
 const [low,c,high]=s.bounds[trend],max=Math.max(...values,high)*1.08,min=Math.min(...values,low),X=i=>52+(w-70)*i/(n-1),Y=y=>h-29-(h-44)*(y-min)/(max-min);
 let b='<rect x="52" y="14" width="'+(X(s.ref-.5)-52)+'" height="'+(h-43)+'" fill="#F6F7F9"/>';
 for(let i=0;i<=3;i++){let v=min+(max-min)*i/3;b+=line(52,Y(v),w-18,Y(v),'var(--grid)')+txt(44,Y(v)+4,fmt(v,3),'end')}
 for(let i of w<580?[1,25,50,75,100]:[1,10,20,30,40,50,60,70,80,90,100])b+=txt(X(i-1),h-8,i);
 b+=line(X(s.ref-.5),12,X(s.ref-.5),h-28,slate,'4 3');
 for(let v of [low,high])b+=line(52,Y(v),w-18,Y(v),'var(--reference)','6 4');
 b+=path(values.slice(0,frame).map((v,i)=>[X(i),Y(v)]),'var(--measure)',1.9);
 for(let i=0;i<n;i++){
  const v=values[i],alert=s.flags.some(f=>f.group===i+1&&(trend?f.rule.includes('R'):/X̄|9同侧/.test(f.rule)));
  if(i<frame&&(alert||i===frame-1))b+=dot(X(i),Y(v),alert?'var(--error)':'var(--measure)',4,fmt(v));
  const width=(w-70)/(n-1);
  b+='<rect class="hit" x="'+(X(i)-width/2)+'" y="12" width="'+width+'" height="'+(h-40)+'" onclick="seek('+(i+1)+')"><title>第 '+(i+1)+' 组 · '+fmt(v)+' dB</title></rect>';
 }
 $('timeline').innerHTML=svg(b,w,h);$('cursor').value=frame;$('count').textContent=frame+' / '+n;
 $('which').textContent=(trend?'极差':'均值')+' '+fmt(values[frame-1])+' dB';
 $('t0').classList.toggle('active',!trend);$('t1').classList.toggle('active',!!trend);
 $('statusDetail').textContent=labels[scenario]+' · 第 '+frame+' 组 · '+(s.flags.find(f=>f.group===frame)?.rule||'无信号');
}
function seek(i){stopReplay();frame=+i;paintTrend()}
function stopReplay(){
 clearInterval(clock);clock=null;
 if($('play'))$('play').innerHTML=icon('play')+'回放';
}
function toggleReplay(){
 if(clock)return stopReplay();
 if(frame===100)frame=1;
 $('play').innerHTML=icon('pause')+'暂停';paintTrend();
 clock=setInterval(()=>{frame++;paintTrend();if(frame>=100)stopReplay()},180)
}
function home(){
 const a=B.before.loss,b=B.after.loss,d=D.paired,c=B.after.cure,s=B[scenario].loss;
 const redPct=a.mu>0?(d.reduction/a.mu*100):0;
 const passPct=(500-s.reject)/5;
 const refKey=referenceBatch[scenario],refP95=B[refKey].loss.p95;
 const p95Delta=refP95>0?((s.p95-refP95)/refP95*100):0;
 const trial=scenario==='after'
  ?['平均损耗降幅',fmt(d.reduction),'dB','95% 配对区间 '+d.interval.map(x=>fmt(x)).join(' – '),'',{chip:'较调整前 −'+redPct.toFixed(1)+'%',chipCls:'ok'}]
  :['平均损耗',fmt(s.mu),'dB',labels[scenario]+' · 500 件','',{chip:labels[scenario],chipCls:'track'}];
 return title('','批次验证',[['input/residuals.csv','01 残差'],...Object.entries(labels).map(([k,v])=>['data/'+k+'.csv',v])])+
 cards(
  trial,
  [labels[scenario]+' P95',fmt(s.p95),'dB',labels[refKey]+'为 '+fmt(refP95)+' dB','',{chip:(p95Delta<=0?'−':'+')+Math.abs(p95Delta).toFixed(1)+'%',chipCls:p95Delta<=0?'ok':'warn'}],
  ['损耗超限件数',s.reject,'/ 500 件','合格率 '+passPct.toFixed(1)+'% · USL '+P.loss_usl_db+' dB',s.reject?'warn':'ok',{chip:s.reject?'存在超限':'零超限',chipCls:s.reject?'warn':'ok'}],
  ['控制图信号',s.flags.length,'/ 100 组',s.index==null?'损耗 Cpu 暂停报告':'损耗 Cpu '+fmt(s.index,2),s.flags.length?'warn':'ok',{chip:s.index==null?'能力暂停':'受控',chipCls:s.flags.length?'warn':'ok'}]
 )+
 '<div class="homecharts">'+grid(box('终检损耗分布','<div id="hist"></div><div class="caption">横轴为损耗 / dB，纵轴为件数。</div>'),box('横向预偏响应','<div id="response"></div><div class="caption">点击曲线试算 A / μm，当前 D = <span id="shiftLabel" class="mono"></span> μm。</div>'),'two')+'</div>'+
 '<section class="trends"><div class="line"><div class="line"><h2>损耗趋势 / dB</h2><div class="switch"><button id="t0" onclick="setTrend(0)">X̄ 均值</button><button id="t1" onclick="setTrend(1)">R 极差</button></div></div>'+legend([['子组读数','var(--measure)'],['控制限','var(--reference)'],['信号','var(--error)']])+'</div><div id="timeline" class="trendPlot"></div>'+
 '<div class="replay"><button id="play" onclick="toggleReplay()">'+icon('play')+'回放</button><input aria-label="回放子组" id="cursor" type="range" min="1" max="100" oninput="seek(this.value)"><output id="count"></output><a href="#spc" onclick="goControl(scenario,\'loss\',frame);return false">追溯本组</a></div><div class="statusline"><small>第 1–50 组建限，51–100 组监测，每组 5 件。</small><small id="which" class="mono"></small></div></section>'+
 '<div class="bottom">'+grid(box('工艺配方',table('工艺参数|调整前|调整后',factors.map((k,i)=>[k,P.baseline[i],E.candidate[i]]))),box('配对验证结果',table('损耗 / dB|调整前|调整后',[['均值',fmt(a.mu),fmt(b.mu)],['标准差',fmt(a.sd),fmt(b.sd)],['P95',fmt(a.p95),fmt(b.p95)],['超限件数',a.reject,b.reject]])+msg('调整后固化位移 Cpk '+fmt(c.index,3)+' · 损耗 Cpu '+(b.index==null?'暂停报告':fmt(b.index,3)),b.index===null)),'two')+'<p>'+T.intro+'</p></div><div class="space"></div>'+
 grid(box('从寻峰结果到固化仿真','<p>'+T.source+'</p><details><summary>核对数据来源与模型</summary><p>来源文件 '+D.source.source+'，最大复算差异 '+D.source.max_error.toExponential(2)+' dB。束腰 4.6 μm，附加固定损耗 '+P.fixed_loss_db+' dB，角度等效力臂 '+P.lever_um+' μm。详见 README.md。</p></details>'),box('复盘一次固化异常','<p>'+T.event+'</p><div class="space"><a href="#risk">查看故障对照与 8D →</a></div>'),'two')+
 box('外部制造数据基准','<p>UCI SECOM 含 1,567 条半导体制造记录、590 个过程变量，失效标签 '+S.labels['fail_1']+' 条、通过标签 '+S.labels['pass_-1'].toLocaleString('en-US')+' 条，缺失率 '+fmt(S.missing_rate*100,2)+'%。对每个变量按标签计算 Welch 均值差检验，并用 Benjamini–Hochberg 校正；'+S.welch_q_below_0_05+' 个变量的校正 q 值低于 0.05。</p>'+table('变量|缺失率|标准化差异 d（失效组减通过组）|Welch q',S.top_effect_features.slice(0,5).map(r=>['F'+r.feature,fmt(r.missing_rate*100,2)+'%',fmt(r.pooled_effect_size,3),pv(r.welch_q)]))+'<p><a href="input/external/secom_feature_screen.csv" download>下载 590 项筛查结果 →</a>　<a href="input/external/secom_screen_summary.json" download>下载筛查摘要 →</a>　<a href="input/external/README.md">查看接入说明 →</a></p>')
}
function lines(series,names,xlabels,unit){
 let colors=[seriesBlue,blue,'#177ca0'],lo=Math.min(0,...series.flat()),hi=Math.max(...series.flat())*1.1,X=i=>62+395*i/(xlabels.length-1),Y=y=>202-(y-lo)*177/(hi-lo),s='';
 for(let i=0;i<=4;i++){let v=lo+(hi-lo)*i/4;s+=line(55,Y(v),469,Y(v),'#eaecef')+txt(48,Y(v)+4,fmt(v,3),'end')}
 xlabels.forEach((v,i)=>s+=txt(X(i),224,v));
 series.forEach((a,j)=>{s+=path(a.map((v,i)=>[X(i),Y(v)]),colors[j],2.2,['none','8 3','3 3'][j]);a.forEach((v,i)=>s+=dot(X(i),Y(v),colors[j],4,fmt(v)+' '+unit))});
 return legend(names.map((k,i)=>[k,colors[i]]))+svg(s,486,235)
}
function doe(){
 let m=E.diagnostics,sorted=[...E.terms].sort((a,b)=>b.ss-a.ss),top=sorted.slice(0,7);
 let sigCount=E.terms.filter(t=>t.holm!=null&&t.holm<P.alpha).length;
 let testable=E.terms.some(t=>t.holm!=null);
 let doeNote=testable?T.doe:'当前响应面残差为零（精确拟合），无法执行方差分析 F 检验与显著性判断。';
 let lofSub=m.lof_note?m.lof_note:('纯误差自由度 '+m.pure_df);
 return title('01  /  随机化三水平全因子设计','哪些偏差会放大固化损耗？',[['data/doe.csv','试验矩阵'],['data/anova.csv','方差分析'],['data/offset_scan.csv','补偿扫描']])+
 cards(
  ['独立读数',E.n,'次','81 种组合 × '+P.replicates+' 次重复','',{chip:'全随机',chipCls:'track'}],
  ['显著模型项',sigCount,'/ 14','Holm 校正 · α = '+P.alpha,'',{chip:Math.round(sigCount/14*100)+'% 显著',chipCls:'track'}],
  ['决定系数 R²',fmt(m.r2,5),'','残差标准差 '+fmt(m.rmse,5)+' dB','ok',{chip:'拟合良好',chipCls:'ok'}],
  ['失拟检验 p',pv(m.lof_p),'',lofSub,m.lof_p!=null&&m.lof_p>=P.alpha?'ok':'',{chip:m.lof_p==null?'不可检':m.lof_p>=P.alpha?'未检出失拟':'存失拟',chipCls:m.lof_p!=null&&m.lof_p>=P.alpha?'ok':'warn'}]
 )+
 grid(box('各项占模型平方和的比例',top.map(t=>'<div class="effect"><b>'+t.term+'</b><div class="bar"><i style="width:'+t.share+'%"></i></div><b>'+fmt(t.share,2)+'%</b></div>').join('')+'<p>'+doeNote+'</p>'),box('A × D 交互作用 · 平均损耗 / dB',lines(E.interaction,P.levels[3].map(x=>'D '+x+' μm'),P.levels[0],'dB')+'<small>横轴为 A 横向预偏 / μm，已对 B、C 和重复读数取平均。</small>'),'two')+
 grid(box('因素与实际水平',table('因素|低|中|高',factors.map((v,i)=>[v,...P.levels[i]]))+'<small>独立读数噪声 σ = '+P.meter_sd_db+' dB。DOE 固定寻峰残差为零。</small>'),box('横向预偏响应', '<div id="response"></div><p class="caption">D = <span id="shiftLabel" class="mono"></span> μm。点击曲线试算横向预偏 A / μm。预测值未叠加寻峰残差、装配散差和测量噪声。默认配方 A = '+E.candidate[0]+' μm。</p>'),'two')+
 box('逐项方差分析 · 编码系数与未校正的 95% 区间',table('模型项|系数 / dB|下限|上限|平方和|df|F|原始 p|Holm p|判断',sorted.map(t=>[t.term,fmt(t.coef,5),fmt(t.lo,5),fmt(t.hi,5),fmt(t.ss,6),t.df,fmt(t.F,2),pv(t.p),pv(t.holm),t.holm==null?'不可检验':t.holm<P.alpha?tag('显著'):'未显著']))+
 '<div class="space">'+table('来源|平方和|df|均方|F|p',[['模型',m.model_ss,14,m.model_f,m.model_p],['残差',m.sse,m.df],['　失拟',m.lof_ss,m.lof_df,m.lof_f,m.lof_p],['　纯误差',m.pure_ss,m.pure_df],['总计',m.sse+m.model_ss,E.n-1]].map(([t,s,d,f,p])=>[t,fmt(s,6),d,fmt(s/d,7),fmt(f,3),p==null?'—':pv(p)]))+'</div><p>残差 Shapiro–Wilk p = '+pv(m.normal_p)+'，按固化水平分组的 Levene p = '+pv(m.spread_p)+'。显著性仅针对当前模型和水平范围。</p>')
}
let batch='after',metric='loss',group=1;
function control(s,k,w){
 const a=k?s.r:s.m,[l,c,u]=s.bounds[k],low=Math.min(...a,l),high=Math.max(...a,u),pad=(high-low)*.13||.01,X=i=>58+i*(w-86)/(a.length-1),Y=x=>180-160*(x-low+pad)/(high-low+2*pad),sep=X(s.ref-.5);
 let b='<rect x="56" y="20" width="'+(sep-56)+'" height="160" fill="#F6F7F9"/>'+line(sep,18,sep,182,slate,'4 3')+txt(63,13,'Ⅰ 建限','start')+txt(sep+9,13,'Ⅱ 监测','start');
 for(let i of [0,24,49,74,99])b+=txt(X(i),200,i+1);
 [l,c,u].forEach((v,i)=>{b+=line(56,Y(v),w-24,Y(v),i==1?seriesBlue:orange,'5 3')});
 b+=txt(49,Y(high)+4,fmt(high,3),'end')+txt(49,Y(low)+4,fmt(low,3),'end');
 b+=path(a.map((v,i)=>[X(i),Y(v)]),blue,1.6);
 a.forEach((v,i)=>{const hit=s.flags.some(f=>f.group==i+1&&(k?f.rule.includes('R'):/X̄|9同侧/.test(f.rule)));
 b+=dot(X(i),Y(v),hit?orange:blue,hit?3.9:1.9,fmt(v))+'<rect class="hit" x="'+(X(i)-(w-86)/198)+'" y="17" width="'+((w-86)/99)+'" height="165" onclick="detail('+(i+1)+')"><title>第 '+(i+1)+' 组 · '+fmt(v)+'</title></rect>'});
 return '<div class="line"><h3>'+(k?'R 极差':'X̄ 均值')+' · '+(metric==='loss'?'dB':'μm')+'</h3><small class="mono">LCL '+fmt(l)+'  CL '+fmt(c)+'  UCL '+fmt(u)+'</small></div>'+svg(b,w,211)
}
function spc(){
 const s=B[batch][metric],unit=metric==='loss'?'dB':'μm';
 const passPct=(s.n-s.reject)/s.n*100;
 const checks=[['规格限',s.lsl==null?'≤ '+s.usl+' '+unit:s.lsl+' – '+s.usl+' '+unit],['量具 GR&R',tag(fmt(G[metric].pct,2)+'%',!G[metric].ok)],['控制图',tag(s.flags.length+' 组信号',s.flags.length>0)],['Shapiro–Wilk 正态性',tag('p '+(s.sw>=.0001?'= ':'')+pv(s.sw),s.sw<P.alpha)],['Ljung–Box 相关性',tag('p '+(s.lb>=.0001?'= ':'')+pv(s.lb),s.lb<P.alpha)],['组内 σ',fmt(s.sigma,5)+' '+unit]];
 return title('02  /  统计过程控制','过程稳定性与能力判定',[['data/'+batch+'.csv','逐件数据'],['data/'+batch+'_'+metric+'_spc.csv','控制图数据']])+
 '<div class="toolbar" id="batchButtons">'+Object.entries(labels).map(([k,v])=>'<button id="'+k+'" class="'+(batch===k?'active':'')+'" onclick="batch=\''+k+'\';draw()">'+v+'</button>').join('')+'<label>质量特性　<select id="metric" onchange="metric=this.value;draw()"><option value="loss">耦合损耗 / dB</option><option value="cure" '+(metric==='cure'?'selected':'')+'>固化位移 / μm</option></select></label></div>'+
 cards(
  ['全部读数均值',fmt(s.mu),unit,'100 组 × 5 件','',{chip:labels[batch],chipCls:'track'}],
  ['单件超规格',s.reject,'/ '+s.n,'合格率 '+passPct.toFixed(1)+'%',s.reject?'warn':'ok',{chip:s.reject?'超规格':'全部合格',chipCls:s.reject?'warn':'ok'}],
  ['信号组数',s.flags.length,'/ 100','建限期 '+s.flags.filter(f=>f.group<=s.ref).length+' 组 · 监测期 '+s.flags.filter(f=>f.group>s.ref).length+' 组',s.flags.length?'warn':'ok',{chip:s.flags.length?'存在信号':'受控',chipCls:s.flags.length?'warn':'ok'}],
  [s.label,s.index==null?'暂停报告':fmt(s.index,3),'',s.lsl==null?'单侧规格 · 上限':'双侧教学规格',s.index==null?'warn':'ok',{chip:s.index==null?'已拦截':'可报告',chipCls:s.index==null?'warn':'ok'}]
 )+
 grid(box('X̄–R 控制图 · 每组连续 5 件',legend([['组统计量',blue],['中心线',seriesBlue],['控制限与信号',orange]])+'<div class="space" id="rPlot"></div><div id="meanPlot"></div><small>横轴为子组序号。点击图上的组，查看对应单件。控制限用于识别波动，规格限用于判定单件。</small>'),box('报告条件',table('检查项|结果',checks)+msg(s.reasons.length?'暂停报告 '+s.label+'。'+s.reasons.join('，')+'。':'本批通过预设检查，可估计 '+s.label+'。能力值仍需对照工程目标。',!!s.reasons.length)+'<div class="space"><p>'+T.spc+'</p></div><div class="statusline"><b id="currentGroup" class="mono"></b><button class="linkbtn" onclick="scrollTrace()">追溯本组 →</button></div>'))+
 '<div id="trace"></div>'+box('单组追溯 · 01 样本号与终检读数','<div class="toolbar"><label>组号　<input type="number" id="group" min="1" max="100" onchange="detail(this.value)"></label><span id="rule" class="mono"></span></div><div id="detail"></div>')
}
function detail(i){
 group=Math.min(100,Math.max(1,Math.round(+i)||1));$('group').value=group;
 const r=B[batch],v=r[metric],j=(group-1)*5,flag=v.flags.find(f=>f.group===group);
 $('selected').textContent='第 '+group+' 组';
 $('currentGroup').textContent='第 '+group+' 组  '+(flag?.rule||'无信号');
 $('statusDetail').textContent='第 '+group+' 组 · '+(flag?.rule||'无信号');
 document.querySelectorAll('[data-g]').forEach(b=>b.classList.toggle('chosen',+b.dataset.g===group));
 document.querySelectorAll('.hit').forEach((b,i)=>b.classList.toggle('selected',i%100===group-1));
 $('rule').innerHTML=tag(flag?flag.rule:'无信号',!!flag)+'  X̄ '+fmt(v.m[group-1])+'  R '+fmt(v.r[group-1]);
 $('detail').innerHTML=table('01 编号|组内序号|损耗 / dB|位移 / μm|所选特性判定',Array.from({length:5},(_,k)=>{let n=k+j,x=v.values[n],ng=x>v.usl||(v.lsl!=null&&x<v.lsl);return [r.first+n,k+1,fmt(r.loss.values[n],6),fmt(r.cure.values[n],6),tag(ng?'超规格':'合格',ng)]}))
}
function msa(){
 return title('03  /  测量系统分析','两套量具的重复性与再现性',[['data/grr_loss.csv','损耗读数'],['data/grr_cure.csv','位移读数']])+
 cards(...Object.entries(G).flatMap(([k,v])=>[
  [k==='loss'?'损耗量具 %GR&R':'位移量具 %GR&R',fmt(v.pct,2),'%','研究变差占比（阈值 < 10%）',v.ok?'ok':'warn',{chip:v.ok?'通过':'超限',chipCls:v.ok?'ok':'warn'}],
  ['可区分类别 ndc',v.ndc,'','10 件 × 3 人 × 3 轮（阈值 ≥ 5）','ok',{chip:v.ndc>=5?'充足':'不足',chipCls:v.ndc>=5?'ok':'warn'}]
 ]))+
 grid(...Object.entries(G).map(([k,v])=>box(k==='loss'?'损耗量具 / dB':'位移量具 / μm',lines([0,1,2].map(j=>v.profile.map(row=>row[j])),['人员 A','人员 B','人员 C'],Array.from({length:10},(_,i)=>i+1),k==='loss'?'dB':'μm')+'<small>横轴为零件号，每点取三轮均值。</small>'+table('指标|标准差',[['重复性 EV',fmt(v.ev,6)],['再现性 AV（含交互）',fmt(v.av,6)],['合计 GR&R',fmt(v.grr,6)],['零件间',fmt(v.part_sd,6)]])+'<div class="space">'+table('方差来源|df|均方|方差分量',['零件','人员','零件 × 人员','重复误差'].map((t,i)=>[t,v.df[i],fmt(v.ms[i],8),fmt(v.var[i],8)]))+'</div>')),'two')+box('如何解读量具结果','<p>'+T.msa+'</p>'+msg('项目演示阈值为 %GR&R < 10% 且 ndc ≥ 5。采用交叉随机效应模型，保留交互，负方差分量按零处理。'))
}
function risk(){
 const s=D.check,firstSig=B.fault.cure.flags[0]?.group??null;
 const sigChip=firstSig==null?'未检出':firstSig===P.fault_group?'当组检出':'延迟检出';
 const sigCls=firstSig===P.fault_group?'ok':'warn';
 const ngChip=s.fix_ng===0?'超限清零':s.fix_ng<s.fault_ng?'超限下降':'未改善';
 const ngCls=s.fix_ng===0?'ok':'warn';
 return title('04  /  工艺风险与异常处理','固化偏移异常复盘',[['data/pfmea.csv','PFMEA'],['data/8d.csv','8D 记录'],['data/fault.csv','故障批'],['data/fix.csv','撤销故障']])+
 cards(
  ['注入起点',P.fault_group,'组','D 增加 '+P.fault_shift_um+' μm','',{chip:'故障注入',chipCls:'warn'}],
  ['位移首次信号',firstSig??'—','组','同一组 5 件',firstSig==null?'warn':'',{chip:sigChip,chipCls:sigCls}],
  ['受影响区间超限',s.fault_ng+' → '+s.fix_ng,'件','对照区间共 '+s.n+' 件',s.fix_ng===0?'ok':'warn',{chip:ngChip,chipCls:ngCls}],
  ['8D 进度','待验证','','损耗仍需复核','warn',{chip:'未关闭',chipCls:'warn'}]
 )+
 box('PFMEA · 按示例风险优先数排序',table('工序|失效模式|后果|潜在原因|已有检查|S/O/D|RPN|拟采取措施|责任岗位|验证记录',T.pfmea.map(([a,b,c,d,e,f,g,h,i,j,k])=>[a,b,c,d,e,[f,g,h].join('/'),f*g*h,i,j,k]).sort((a,b)=>b[6]-a[6]),'risk')+'<p class="mini space">'+T.risk+'</p>')+
 '<div class="space"></div>'+grid(box('8D · 固化位移突增',T.eight.map(([h,p],i)=>'<div class="step"><h3><em>D'+(i+1)+'</em>'+h+'</h3><p>'+p+'</p></div>').join('')),box('受影响区间 · 配对复验','<p>'+T.event+'</p>'+msg('撤销注入后，平均损耗下降 '+fmt(s.reduction)+' dB，配对 95% 区间为 '+s.interval.map(x=>fmt(x)).join(' 至 ')+' dB。')+'<div class="space">'+table('全批 500 件|故障|撤销',[['位移信号组数',B.fault.cure.flags.length,B.fix.cure.flags.length],['损耗信号组数',B.fault.loss.flags.length,B.fix.loss.flags.length],['位移 Cpk',fmt(B.fault.cure.index,3),fmt(B.fix.cure.index,3)]])+'</div><button class="primary" onclick="batch=\'fault\';metric=\'cure\';location.hash=\'spc\'">查看故障控制图 →</button>'))
}
let requested=null;
function sidebar(page){
 const s=B[scenario].loss;
 const about='<div class="division"><h2>仿真条件</h2>'+row('样本数','500 件 / 批')+row('子组容量','5 件')+row('损耗上限',P.loss_usl_db+' dB')+row('读数噪声 σ',P.meter_sd_db+' dB')+'</div>';
 const sp=B[batch][metric];
 const modules={
 home:'<h2>批次验证</h2><small>01 寻峰残差 / 固化后终检</small><label>仿真批次<select id="scenario" onchange="changeScenario(this.value)">'+Object.entries(labels).map(([k,v])=>'<option value="'+k+'" '+(scenario===k?'selected':'')+'>'+v+'</option>').join('')+'</select></label>'+
 '<div class="actions"><button class="primary" id="goSpc" onclick="goControl(scenario)">查看控制图</button><button onclick="goControl(\'fault\',\'cure\')">故障复盘</button></div>'+
 '<div class="division">'+trialInputs()+'<div class="jump"><a href="#doe">查看方差分析 →</a></div></div><div class="division"><h2>定位异常组</h2><small>'+labels[scenario]+' · 损耗 X̄–R</small><div class="signal">'+(s.flags.map(f=>'<button class="tiny" title="'+f.rule+'" onclick="goControl(scenario,\'loss\','+f.group+')">'+f.group+'</button>').join('')||'未触发预设规则')+'</div></div>',
 doe:trialInputs()+'<div class="division"><h2>试验设计</h2>'+row('全因子设计','4 因素 × 3 水平')+row('每种组合',P.replicates+' 次重复')+row('显著性水平',P.alpha)+row('多重校正','Holm')+'</div><div class="space"><a class="button primary" href="#home">查看预偏响应</a></div>',
 spc:'<h2>过程监控</h2><small>按组追溯终检数据</small><div id="batchTools"></div><div class="division"><h2>定位异常组</h2><div class="signal">'+(sp.flags.length?sp.flags.map(q=>'<button class="tiny" data-g="'+q.group+'" title="'+q.rule+'" onclick="detail('+q.group+');openSide(false)">'+q.group+'</button>').join(''):'未触发预设规则')+'</div><div class="statusline"><span id="selected" class="mono"></span><a href="#trace" onclick="scrollTrace();return false">查看 5 件明细</a></div></div>'+about,
 msa:'<h2>量具研究</h2><small>交叉随机效应模型</small><div class="division">'+row('模拟零件','10 件')+row('操作人员','3 人')+row('测量轮次','3 轮')+row('每套读数','90 次')+'</div><div class="division"><h2>演示条件</h2>'+row('%GR&R','&lt; 10%')+row('ndc','≥ 5')+'</div><div class="space"><button class="button primary" onclick="goControl(\'after\')">检查过程能力</button></div>',
 risk:'<h2>异常复盘</h2><small>固化位移 · 配对对照</small><div class="division">'+row('故障起点','第 '+P.fault_group+' 组')+row('附加位移','+'+P.fault_shift_um+' μm')+row('对照区间',D.check.n+' 件')+row('8D 状态','待验证')+'</div><div class="space"><button class="button primary" onclick="goControl(\'fault\',\'cure\')">查看故障控制图</button></div><button class="button" onclick="goControl(\'fix\',\'cure\')">查看撤销故障批次</button>'
 };
 $('side').innerHTML=modules[page]
}
function scrollTrace(){openSide(false);$('trace').scrollIntoView({block:'start'})}
function redrawPlots(){
 if($('hist')){$('hist').innerHTML=distribution();paintTrend()}
 if($('response'))predict();
 if($('rPlot')){
  const w=Math.max(310,Math.round($('rPlot').getBoundingClientRect().width));
  $('rPlot').innerHTML=control(B[batch][metric],1,w);
  $('meanPlot').innerHTML=control(B[batch][metric],0,w);
  document.querySelectorAll('.hit').forEach((b,i)=>b.classList.toggle('selected',i%100===group-1));
 }
}
function draw(){
 stopReplay();
 const page=Object.hasOwn(tabs,location.hash.slice(1))?location.hash.slice(1):'home';
 document.body.dataset.page=page;
 $('nav').innerHTML=Object.entries(tabs).map(([k,t])=>'<button id="nav-'+k+'" aria-label="'+t+'" class="navitem '+(page===k?'active':'')+'" '+(page===k?'aria-current="page"':'')+' onclick="location.hash=\''+k+'\'">'+icon(k)+'<span class="longTab">'+t+'</span><span class="shortTab">'+shortTabs[k]+'</span></button>').join('');
 $('nav-'+page).scrollIntoView({block:'nearest',inline:'nearest'});
 $('files').open=false;
 $('status').textContent=({home:'批次验证',doe:'预偏试算',spc:labels[batch],msa:'交叉量具研究',risk:'8D 待验证'})[page];
 $('statusDetail').textContent=({home:'',doe:'324 次试验 · 14 个模型项',spc:'',msa:'每套量具 90 次读数',risk:'固化位移异常'})[page];
 sidebar(page);
 main.innerHTML=({home,doe,spc,msa,risk})[page]();
 redrawPlots();
 if(page==='spc'){
  $('batchTools').appendChild($('batchButtons'));
  detail(requested||B[batch][metric].flags[0]?.group||1);requested=null;
 }
}
document.addEventListener('click',e=>{
 if(!$('files').contains(e.target))$('files').open=false;
 if(!e.composedPath().includes($('side'))&&!e.composedPath().includes($('drawer')))openSide(false);
});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){openSide(false);$('files').open=false}});
window.addEventListener('hashchange',()=>{openSide(false);draw();window.scrollTo(0,0)});
new ResizeObserver(()=>document.documentElement.style.setProperty('--head',document.querySelector('header').offsetHeight+'px')).observe(document.querySelector('header'));
let lastWidth=0,anim=0;
new ResizeObserver(([entry])=>{
 const w=entry.contentRect.width;
 if(w===lastWidth)return;
 lastWidth=w;cancelAnimationFrame(anim);anim=requestAnimationFrame(redrawPlots);
}).observe(main);
matchMedia('(max-width:1099px)').addEventListener('change',()=>openSide(false));
draw();
