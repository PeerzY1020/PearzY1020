"""Statistical routines. No GUI or file I/O."""
import itertools
import numpy as np
from scipy import stats

def terms(u):
    m=np.asarray(u,float).reshape(-1,4)
    return np.column_stack([np.ones(len(m)),m,m*m-2/3,*[m[:,i]*m[:,j] for i,j in itertools.combinations(range(4),2)]])

def response(u,y):
    X=terms(u)
    labels=['A','B','C','D','A²','B²','C²','D²']
    labels=labels+['×'.join(pair) for pair in itertools.combinations('ABCD',2)]
    gram=X.T@X
    if not np.allclose(gram,np.diag(gram.diagonal()),atol=1e-9): raise ValueError('Unbalanced design')
    b=np.linalg.solve(gram,X.T@y)
    residual=y-X@b
    df=len(y)-len(b)
    ss=residual@residual
    mse=ss/df
    ssj=b[1:]**2*gram.diagonal()[1:]
    f=ssj/mse
    p=stats.f.sf(f,1,df)
    idx=np.argsort(p)
    adjusted=np.empty_like(p)
    adjusted[idx]=np.minimum(1,np.maximum.accumulate(p[idx]*np.arange(len(p),0,-1)))
    half=stats.t.ppf(.975,df)*np.sqrt(mse/gram.diagonal()[1:])
    table=[dict(term=t,df=1,coef=v,lo=v-h,hi=v+h,ss=s,F=ff,p=pp,holm=ph,share=100*s/ssj.sum())
           for t,v,h,s,ff,pp,ph in zip(labels,b[1:],half,ssj,f,p,adjusted)]
    cells,group=np.unique(u,axis=0,return_inverse=True)
    means=np.bincount(group,weights=y)/np.bincount(group)
    pure=((y-means[group])**2).sum()
    pdf=len(y)-len(cells)
    ldf=len(cells)-len(b)
    lof=max(0,ss-pure)
    lf=(lof/ldf)/(pure/pdf)
    mf=ssj.mean()/mse
    diag=dict(intercept=b[0],r2=1-ss/np.sum((y-y.mean())**2),rmse=np.sqrt(mse),df=df,sse=ss,
              model_ss=ssj.sum(),model_f=mf,model_p=stats.f.sf(mf,len(p),df),
              pure_ss=pure,pure_df=pdf,lof_ss=lof,lof_df=ldf,lof_f=lf,lof_p=stats.f.sf(lf,ldf,pdf),
              normal_p=stats.shapiro(residual).pvalue,
              spread_p=stats.levene(*[residual[u[:,3]==i] for i in (-1,0,1)]).pvalue)
    return b,table,diag,residual

def crossed(y):
    """Balanced part × operator × repeat random effects, interaction retained."""
    n,o,r=y.shape
    if min(n,o,r)<2 or not np.isfinite(y).all(): raise ValueError('Incomplete crossed design')
    avg=y.mean()
    parts=y.mean((1,2))
    ops=y.mean((0,2))
    cells=y.mean(2)
    ss=np.array([o*r*((parts-avg)**2).sum(),n*r*((ops-avg)**2).sum(),
                 r*((cells-parts[:,None]-ops[None,:]+avg)**2).sum(),
                 ((y-cells[:,:,None])**2).sum()])
    df=np.array([n-1,o-1,(n-1)*(o-1),n*o*(r-1)])
    ms=ss/df
    raw=np.array([(ms[0]-ms[2])/(o*r),(ms[1]-ms[2])/(n*r),(ms[2]-ms[3])/r,ms[3]])
    v=np.maximum(0,raw)
    gauge=v[1:].sum()
    if gauge<=0: raise ValueError('Zero gauge variation')
    pct=100*np.sqrt(gauge/v.sum())
    ndc=max(1,int(1.41*np.sqrt(v[0]/gauge)))
    return dict(ss=ss,df=df,ms=ms,raw=raw,var=v,part_sd=np.sqrt(v[0]),ev=np.sqrt(v[3]),av=np.sqrt(v[1:3].sum()),
                grr=np.sqrt(gauge),pct=pct,ndc=ndc,ok=bool(pct<10 and ndc>=5),means=ops,profile=cells)

def charts(x,ref):
    x=np.asarray(x,float)
    if x.ndim!=2 or x.shape[1]!=5 or not 25<=ref<len(x) or not np.isfinite(x).all():
        raise ValueError('Expected 5 per group, >=25 reference groups and monitoring data')
    m=x.mean(1)
    r=np.ptp(x,axis=1)
    center=m[:ref].mean()
    rb=r[:ref].mean()
    bounds=[[center-.577*rb,center,center+.577*rb],[0,rb,2.115*rb]]
    high_range=r>bounds[1][2]
    outside=(m<bounds[0][0]) | (m>bounds[0][2])
    # A tie breaks the run. Record each nine-point window at its last group.
    side=(m>center).astype(np.int8)-(m<center).astype(np.int8)
    runs=np.zeros(len(m),dtype=bool)
    runs[8:]=np.abs(np.convolve(side,np.ones(9,dtype=np.int8),'valid'))==9
    flags=[]
    for i in np.flatnonzero(high_range | outside | runs):
        hits=[]
        if high_range[i]: hits.append('R')
        if outside[i]: hits.append('X̄')
        if runs[i]: hits.append('9同侧')
        flags.append(dict(group=int(i)+1,rule=' / '.join(hits)))
    return dict(m=m,r=r,bounds=bounds,sigma=r.mean()/2.326,flags=flags,ref=ref)

def capability(x,ref,lsl,usl,msa_ok,alpha=.05):
    x=np.asarray(x,float)
    chart=charts(x,ref)
    a=x.ravel()
    mu=a.mean()
    sigma=chart['sigma']
    reasons=[]
    valid=usl is not None and np.isfinite(usl) and (lsl is None or np.isfinite(lsl) and lsl<usl)
    if not valid: reasons.append('规格缺失或无效')
    if not msa_ok: reasons.append('量具未通过')
    if chart['flags']: reasons.append('存在控制图信号')
    if sigma<=0 or np.ptp(a)==0: reasons.append('无组内变差')
    z=a-mu
    n=len(a)
    if z@z:
        rho=np.array([z[k:]@z[:-k]/(z@z) for k in range(1,11)])
        corr=stats.chi2.sf(n*(n+2)*np.sum(rho**2/(n-np.arange(1,11))),10)
        norm=stats.shapiro(a).pvalue
    else: corr=norm=0.
    if corr<alpha: reasons.append('序列相关')
    if norm<alpha: reasons.append('偏离正态')
    index=None
    if not reasons:
        index=(usl-mu)/(3*sigma)
        if lsl is not None: index=min(index,(mu-lsl)/(3*sigma))
    reject=None if not valid else int(np.count_nonzero(a>usl)+(np.count_nonzero(a<lsl) if lsl is not None else 0))
    hist,edges=np.histogram(a,bins=24)
    return dict(**chart,n=n,mu=mu,sd=a.std(ddof=1),p95=np.quantile(a,.95),reject=reject,
                lsl=lsl,usl=usl,sw=norm,lb=corr,reasons=reasons,index=index,
                label='Cpu' if lsl is None else 'Cpk',hist=hist,edges=edges)


