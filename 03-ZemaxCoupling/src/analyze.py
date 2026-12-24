"""Gaussian complex-field overlap. Internal units um, radians except gx/gy degrees."""
import numpy as np, csv, json, gzip
from pathlib import Path
from scipy.optimize import brentq
root=Path(__file__).resolve().parents[1]
data=root/'data'
pop={r['case']:r for r in csv.DictReader((data/'zemax_pop.csv').open(encoding='utf-8-sig'))}
F=4000.
n0=float(pop['nominal']['index'])
R=F*(n0-1)
D0=2*F-2400/n0
T0=float(pop['fresnel']['total'])
keys='rx_um ry_um sx_um sy_um z_um gx_deg gy_deg gap_um'.split()
def export(name,cols,rows):
    with (data/(name+'.csv')).open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f);w.writerow(cols.split()); w.writerows(rows)
def eta(rx_um=0,ry_um=0,sx_um=0,sy_um=0,z_um=0,gx_deg=0,gy_deg=0,gap_um=0,
        nm=1550,n=n0,wi=5.2,wf=5.2,details=False,fixed=False):
    # Ray coordinate (height, n*angle). P(f+z) L P(gap+2t/n) L P(f).
    k=2*np.pi/(nm*.001)
    power=(n-1)/R
    D=D0+2400/n+gap_um
    u=F+z_um-(gap_um if fixed else 0.)
    A1=1-D*power
    C=-power*(1+A1)
    A=A1+u*C
    B=A*F+D+u*A1
    q0=1j*k*wi**2/2
    q=(A*q0+B)/(C*q0+C*F+A1)
    # exp(-a r^2) convention, a=1/w^2+i*k/(2*Rc)
    a=.5j*k/q
    b=wf**-2
    h=a+b
    acc=0.
    for r,s,g in ((rx_um,sx_um,gx_deg),(ry_um,sy_um,gy_deg)):
        dx=r-A*s
        phase=k*(np.sin(np.deg2rad(g))-C*s)
        acc+=((2*b*dx+1j*phase)**2/(4*h)-b*dx**2).real
    v=4*a.real*b/abs(h)**2*np.exp(2*acc)
    if details:return (v,a.real**-.5,-q.real,np.sqrt(2*q.imag/k))
    return np.clip(v,1e-300,1.)
def loss(**kw):return -10*np.log10(eta(**kw))
def go():
    check=[]; wavelengths=[]
    for name,r in pop.items():
        if r['end']!='6' or r['pol']=='True':continue
        x,y,s,t,z,tilt,g,nm,n,w=[float(r[h]) for h in 'X_um Y_um SX_um SY_um Z_um tiltY_deg gap_um nm index radius_um'.split()]
        v,radius,focus,waist=eta(x,y,s,t,z,tilt,0,g,nm,n,w,w,True)
        obs=float(r['receiver'])
        check.append([name,obs,v,(v-obs)*100,float(r['wx_um']),radius])
        if name=='nominal' or name.startswith('W'): wavelengths.append([nm,w*2,n,focus,waist,radius,float(r['wx_um']),v,obs])
    export('crosscheck','case POP overlap delta_pp POP_radius_um q_radius_um',check)
    export('wavelength','nm MFD_um index focus_shift_um waist_um fixed_radius_um POP_radius_um eta_model eta_POP',sorted(wavelengths))
    print(sorted(check,key=lambda l:-abs(l[3]))[:6])
    limits=[]; curves=[]
    for key,bound in zip(keys+['fixed_gap_um','pointing_mrad'],[6,6,6,6,120,5,5,200,120,1.5]):
        def fn(t):
            if key=='fixed_gap_um':return loss(gap_um=t,fixed=True)
            if key=='pointing_mrad':return loss(sx_um=-t*F/1000)
            return loss(**{key:t})
        t=np.linspace(-bound,bound,481)
        for ti,li in zip(t,fn(t)):curves.append([key,ti,10**(-li/10),li])
        limits.append([key]+[brentq(lambda v:fn(v)-d,0,bound) if fn(bound)>d else '' for d in (.2,.5,1)]+[bound,fn(bound)])
    export('limits','parameter L02 L05 L10 span loss_at_span_dB',limits)
    export('curves','parameter value eta loss_dB',curves)
    print(limits)
    N=100000
    seed=15502026
    Z=np.random.default_rng(seed).standard_normal((N,len(keys)))
    cases={'base':[.8,.8,.5,.5,12,.4,.4,50],'target':[.42,.42,.28,.28,7,.25,.25,50]}
    cases.update(fixed_base=cases['base'],fixed_target=cases['target'],fixed_tight=cases['target'][:-1]+[4])
    summary=[];scores=[];samples=[]
    for name,sigma in cases.items():
        fixed=name.startswith('fixed')
        args=dict(zip(keys,(Z*sigma).T))
        L=loss(**args,fixed=fixed)
        assert np.isfinite(L).all() and min(L)>=0
        samples.append(L)
        mean=L.mean()
        for key,sd in zip(keys,sigma):
            m=loss(**{**args,key:0},fixed=fixed).mean()
            scores.append([name,key,sd,fn_single(key,sd,fixed),mean-m])
        p=(L<=.5).mean()
        b=1.96**2/N; cen=(p+b/2)/(1+b);err=np.sqrt(b*(p*(1-p)+b/4))/(1+b)
        summary.append([name,N,seed,mean,*np.percentile(L,[50,90,95,99]),(L<=.2).mean(),p,cen-err,cen+err,(L<=1).mean(),T0*np.mean(10**(-L/10))])
        print(name,np.round(summary[-1][3:],6))
    export('mc_summary','case N seed mean_dB P50 P90 P95 P99 P_le_02 P_le_05 CI95_lo CI95_hi P_le_10 mean_total',summary)
    export('sensitivity','case parameter sigma loss_at_sigma_dB removed_mean_dB',scores)
    export('budget','case '+' '.join(keys),[[name,*sig] for name,sig in cases.items()])
    with gzip.open(data/'mc_samples.csv.gz','wt',encoding='utf8') as f:
        np.savetxt(f,np.column_stack([Z,*samples]),fmt='%.10g',delimiter=',',header=','.join(['standard_'+k for k in keys]+[k+'_dB' for k in cases]),comments='')
    # independent numerical 2-D integral with nonzero tilt, curvature and shift
    grid=np.linspace(-50,50,801);X,Y=np.meshgrid(grid,grid)
    k=2*np.pi/1.55;q=15+1j*k*5.2**2/2
    U=np.exp(-.5j*k*(X**2+Y**2)/q)
    V=np.exp(-((X-1)**2+(Y+1)**2)/5.2**2-1j*k*X*np.sin(np.deg2rad(.5)))
    num=abs(np.vdot(V,U))**2/np.vdot(U,U).real/np.vdot(V,V).real
    assert abs(num-eta(1,-1,z_um=15,gx_deg=.5))<1e-10
    assert abs(eta(2)-np.exp(-(2/5.2)**2))<1e-12
    assert abs(eta(z_um=50)-1/(1+(50/(k*5.2**2))**2))<1e-12
    print('Numerical integral',num,'nominal dB',-10*np.log10(T0))
def fn_single(key,sd,fixed):
    return loss(**{key:sd},fixed=fixed)
if __name__=='__main__':go()

