"""Regenerate every derived result from the frozen upstream cases and plan."""
import json, csv, math, itertools, hashlib
from pathlib import Path
import numpy as np
from scipy import stats
from source01 import ROOT, W, WL, ZR
from quality import terms, response, crossed, capability

P=json.loads((ROOT/'plan.json').read_text(encoding='utf-8'))
OUT=ROOT/'data'
names=['A_um','B_um','C_mrad','D_um']
levels=np.array(P['levels'])
center,step=levels[:,1],levels[:,2]-levels[:,1]

def serial(a):
    if isinstance(a,np.ndarray): return a.tolist()
    if isinstance(a,np.generic): return a.item()
    raise TypeError(type(a))
def save(path,obj):
    path.write_text(json.dumps(obj,default=serial,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
def table(name,cols,rows):
    with (OUT/(name+'.csv')).open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)
def rng(i): return np.random.default_rng([P['seed'],i])

def optical(settings,residual=(0.,0.,0.)):
    x,z,t,d=np.asarray(settings).T
    dx,dy,dz=np.asarray(residual).T
    a=t/1000
    q=1+((dz+z)/(2*ZR))**2
    off=dx+x+d+P['lever_um']*a
    return P['fixed_loss_db']+10/math.log(10)*(np.log(q)+(off**2+dy**2)/(W**2*q)+(math.pi*W*a/WL)**2)

def experiment():
    g=rng(1)
    design=np.array(list(itertools.product([-1,0,1],repeat=4)))
    order=g.permutation(np.repeat(np.arange(81),P['replicates']))
    u=design[order]
    x=center+step*u
    true=optical(x)
    y=true+g.normal(0,P['meter_sd_db'],len(x))
    b,rows,diag,res=response(u,y)
    table('doe',['order','cell',*names,'true_db','noise_db','observed_db','predicted_db','residual_db'],
          ([i+1,j+1,*x[i],true[i],y[i]-true[i],y[i],y[i]-res[i],res[i]] for i,j in enumerate(order)))
    table('anova',rows[0].keys(),[r.values() for r in rows])
    # Hold B,C at nominal. Compare feasible discrete A corrections for a fixed low-shift recipe.
    count=round((levels[0,2]-levels[0,0])/P['offset_step_um'])
    a=np.linspace(*levels[0,[0,2]],count+1).round(8)
    grid=np.column_stack([a,a*0,a*0,a*0+P['new_recipe_cure_um']])
    pred=terms((grid-center)/step)@b
    best=grid[pred.argmin()]
    table('offset_scan',[*names,'fit_db'],np.column_stack([grid,pred]))
    return dict(terms=rows,diagnostics=diag,candidate=best,pred=pred.min(),n=len(x),b=b,
                interaction=[[y[(u[:,0]==i)&(u[:,3]==j)].mean() for i in [-1,0,1]] for j in [-1,0,1]],
                fitted=y-res,residual=res)

def measure(key,sd,base,seq):
    g=rng(seq)
    bias=np.array([-.22,0,.22])*sd
    setting=base[:,None]+bias+g.normal(0,sd*.15,(10,3))
    y=setting[:,:,None]+g.normal(0,sd,(10,3,3))
    rows=[]
    for k in range(3):
        for i,j in g.permutation(list(itertools.product(range(10),range(3)))):
            rows.append([len(rows)+1,i+1,'ABC'[j],k+1,y[i,j,k]])
    table('grr_'+key,['order','part','operator','round','reading'],rows)
    return crossed(y)

def samples(raw,target,stream,fault=False):
    g=rng(stream)
    n=len(raw)
    x=np.array(target)+g.normal(size=(n,4))*P['sigma']
    if fault: x[(P['fault_group']-1)*5:,3]+=P['fault_shift_um']
    true=optical(x,raw[:,1:4])
    y=true+g.normal(0,P['meter_sd_db'],n)
    d=x[:,3]+g.normal(0,P['gauge_sd_um'],n)
    return x,true,y,d

def batch(raw,key,res,msa):
    x,true,y,d=res
    table(key,['case','group','within','loss01_db',*names,'true_db','observed_db','cure_read_um'],
          ([int(r[0]),i//5+1,i%5+1,r[4],*x[i],true[i],y[i],d[i]] for i,r in enumerate(raw)))
    out={'first':int(raw[0,0])}
    for tag,values,limits in [('loss',y,[None,P['loss_usl_db']]),('cure',d,P['cure_limits_um'])]:
        s=capability(values.reshape(-1,5),P['phase1_groups'],*limits,msa[tag]['ok'],P['alpha'])
        flags={v['group']:v['rule'] for v in s['flags']}
        table(key+'_'+tag+'_spc',['group','phase','xbar','R','x_lcl','x_cl','x_ucl','r_lcl','r_cl','r_ucl','signal'],
              ([i+1,1 if i<s['ref'] else 2,m,r,*s['bounds'][0],*s['bounds'][1],flags.get(i+1,'')] for i,(m,r) in enumerate(zip(s['m'],s['r']))))
        s['values']=values
        out[tag]=s
    return out

def contrast(a,b):
    delta=a-b
    ci=stats.t.interval(.95,len(delta)-1,loc=delta.mean(),scale=stats.sem(delta))
    return dict(reduction=delta.mean(),interval=ci)

def analyze():
    OUT.mkdir(exist_ok=True)
    assert P['subgroup_size']==5 and P['phase1_groups']<P['fault_group']<=100
    raw=np.loadtxt(ROOT/'input/residuals.csv',skiprows=1,delimiter=',')
    assert raw.shape==(1000,6) and np.array_equal(raw[:,0],np.arange(20000,21000))
    assert np.max(np.abs(optical([0,0,0,0],raw[:,1:4])-P['fixed_loss_db']-raw[:,4]))<5.1e-9
    meta=json.loads((ROOT/'input/origin.json').read_text(encoding='utf-8'))
    doe=experiment()
    msa={'loss':measure('loss',P['meter_sd_db'],np.linspace(.03,.23,10),2),
         'cure':measure('cure',P['gauge_sd_um'],np.linspace(.10,.60,10),3)}
    before=samples(raw[:500],P['baseline'],4)
    after=samples(raw[:500],doe['candidate'],4)
    fault=samples(raw[500:],doe['candidate'],5,True)
    fix=samples(raw[500:],doe['candidate'],5)
    trials={'before':before,'after':after,'fault':fault,'fix':fix}
    batches={k:batch(raw[:500] if k in ('before','after') else raw[500:],k,v,msa) for k,v in trials.items()}
    first=(P['fault_group']-1)*5
    check=contrast(fault[2][first:],fix[2][first:])
    check.update(n=500-first,fault_ng=int(sum(fault[2][first:]>P['loss_usl_db'])),fix_ng=int(sum(fix[2][first:]>P['loss_usl_db'])))
    doc=dict(plan=P,source=meta,doe=doe,msa=msa,batches=batches,paired=contrast(before[2],after[2]),check=check)
    notes=json.loads((ROOT/'copy.json').read_text(encoding='utf-8'))
    notes['event']=f"从第 {P['fault_group']} 组起，模拟固化位移增加 {P['fault_shift_um']} μm。后 {check['n']} 件中有 {check['fault_ng']} 件损耗超限。其余条件不变，撤销偏移后超限 {check['fix_ng']} 件。"
    notes['eight'][1][1]=notes['event'].split('其余条件')[0]
    notes['eight'][5][1]=f"在同一批 {check['n']} 件上撤销位移扰动，超限件数从 {check['fault_ng']} 变为 {check['fix_ng']}。仍需独立批次复验。"
    notes['eight'][2][1]=notes['eight'][2][1].replace('61',str(P['fault_group']))
    table('pfmea',['工序','模式','后果','原因','现有检查','S','O','D','建议措施','岗位','验证记录','RPN'],
          [r+[math.prod(r[5:8])] for r in notes['pfmea']])
    table('8d',['步骤','主题','说明'],[['D'+str(i),*r] for i,r in enumerate(notes['eight'],1)])
    save(OUT/'notes.json',notes)
    save(OUT/'summary.json',doc)
    for k,row in batches.items():
        for tag in ('loss','cure'):
            s=row[tag]
            print(k,tag,'mean,p95,SW,LB',*[round(s[u],6) for u in ['mu','p95','sw','lb']],s['reject'],s['index'],s['reasons'],len(s['flags']),s['flags'][:2])
    print(doe['candidate'],doe['diagnostics'],[r['term'] for r in doe['terms'] if r['holm'] is not None and r['holm']<.05])
    print({k:(v['pct'],v['ndc']) for k,v in msa.items()},doc['paired'],check)
    return doc

def render():
    txt=(ROOT/'template.html').read_text(encoding='utf-8')
    for name,f in [('STYLE','style.css'),('DATA','data/summary.json'),('COPY','data/notes.json'),('APP','app.js'),('SECOM','input/external/secom_screen_summary.json')]:
        raw=(ROOT/f).read_text(encoding='utf-8')
        if name in ('DATA','COPY','SECOM'):
            raw=raw.replace('</','<\\/')
        txt=txt.replace('@@'+name+'@@',raw)
    (ROOT/'index.html').write_text(txt,encoding='utf-8')

if __name__=='__main__':
    analyze()
    from tools.analyze_secom import analyze as analyze_secom
    analyze_secom()
    if (ROOT/'template.html').exists(): render()


