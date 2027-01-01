from analyze import *
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.ticker import PercentFormatter
from scipy.ndimage import center_of_mass
import gzip
figdir=root/'figures'
ink='#13334a';teal='#007d79';blue='#245cb0';gold='#cb542b';muted='#567186'
_font='DejaVu Sans'
for _fp,_fn in (('C:/Windows/Fonts/msyh.ttc','Microsoft YaHei'),('/System/Library/Fonts/PingFang.ttc','PingFang SC'),('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc','Noto Sans CJK SC')):
    if Path(_fp).exists():
        font_manager.fontManager.addfont(_fp)
        _font=_fn
        break
mpl.rcParams.update({'font.family':_font,'axes.spines.right':False,'axes.spines.top':False,'axes.edgecolor':'#b6c8d1','font.size':11,'text.color':ink,'axes.labelcolor':ink,'xtick.color':muted,'ytick.color':muted,'axes.titlelocation':'left','axes.titleweight':'bold','axes.titlepad':11,'lines.linewidth':2.4,'legend.frameon':False,'legend.fontsize':9,'axes.unicode_minus':False})
def init(h=3.45):
    fig,ax=plt.subplots(1,2,figsize=(10.6,h),layout='constrained')
    for a in ax:
        a.set_axisbelow(True);a.grid(axis='y',color='#dbe6ed',lw=.7)
    return fig,*ax
def save(name):
    plt.savefig(figdir/(name+'.png'),dpi=220,facecolor='white');plt.close()
def mark(ax,names,xkey,ykey='receiver'):
    ax.scatter([float(pop[i][xkey]) for i in names],[float(pop[i][ykey]) for i in names],edgecolors=gold,color='white',s=36,lw=1.65,zorder=5,label='Zemax POP')
def opt(ax,cap,xlab,ylab='模式耦合效率'):
    ax.set(title=cap,xlabel=xlab,ylabel=ylab)
def ref(ax,v):
    ax.axhline(10**(-.05),ls='--',color=muted,lw=1)
    for x in (v,-v):ax.axvline(x,ls=':',color=muted,lw=1)
    ax.yaxis.set_major_formatter(PercentFormatter(1,0));ax.set_ylim(.2,1.03)
def plot_single(a,key,xlim,crit,title,xlab,pts,pk):
    x=np.linspace(-xlim,xlim,501)
    opt(a,title,xlab);ref(a,crit)
    y=eta(**{key:x}) if key!='point' else eta(sx_um=-4*x)
    a.plot(x,y,c=teal)
    if pts:mark(a,pts,pk)
    a.set_xlim(-xlim,xlim)
    a.text(.5,.12,'±'+format(crit,'.3f')+'  /  0.5 dB',transform=a.transAxes,ha='center',color=ink,fontsize=10)
fig,a,b=init(3.5)
z=np.linspace(0,2*F+2400+D0,1200)
zr=np.pi*5.2**2/1.55
zz=np.minimum(z,z[-1]-z)
q=F+1j*zr
q=1/(1/q-1/F)
w=np.where(zz<F,5.2*np.sqrt(1+(zz/zr)**2),np.sqrt(-1.55/np.pi/(1/(q+np.minimum(zz-F,1200)/n0+np.maximum(zz-F-1200,0))).imag))
a.fill_between(z/1000,-w,w,color='#d8f1ed')
for sign in [1,-1]:
    a.plot(z/1000,sign*w,color=teal,lw=1.7)
    a.scatter([4,5.2,5.2+D0/1000,6.4+D0/1000],sign*np.array([float(pop['S'+str(j)]['wx_um']) for j in range(2,6)]),color=gold,s=18,zorder=4)
for x in (4,5.2+D0/1000):a.axvspan(x,x+1.2,color=blue,alpha=.13)
a.text(8.4,0,'准直段',va='center',ha='center')
opt(a,'光束包络与 POP 采样点','距发射端面 (mm)','光束半径  ±w (µm)')
a.set_xlim(0,z[-1]/1000);a.set_ylim(-450,450)
pop_txt=root/'zemax_raw'/'POP_1550.txt'
if pop_txt.exists():
    M=np.loadtxt(pop_txt,encoding='utf-16',skiprows=16)
else:
    with gzip.open(root/'zemax_raw'/'POP_1550.txt.gz','rt',encoding='utf-16') as _pf:
        M=np.loadtxt(_pf,skiprows=16)
iy,ix=np.unravel_index(M.argmax(),M.shape)
M=M[iy-29:iy+30,ix-29:ix+30]/M.max()
b.grid(False)
im=b.imshow(M,extent=(-18.4375,18.4375,-18.4375,18.4375),origin='lower',cmap='magma',interpolation='bilinear')
b.add_patch(plt.Circle((0,0),5.2,fc='none',ec='white',ls='--',lw=1.3))
fig.colorbar(im,ax=b,shrink=.86,label='归一化辐照度')
opt(b,'像面光斑  /  Zemax POP','X (µm)','Y (µm)')
save('01_Beam')
fig,a,b=init()
plot_single(a,'rx_um',6,1.764,'接收端横移  /  X 与 Y 曲线重合','单轴偏移 (µm)',['X1','X2','X4'],'X_um')
plot_single(b,'z_um',120,38.288,'接收端离焦  /  沿光轴移动','端面轴向偏移 (µm)',['Z-50','Z-20','Z20','Z50'],'Z_um')
save('02_Position')
fig,a,b=init()
plot_single(a,'gx_deg',5,1.845,'接收光纤绕端面中心转动','倾角 (°)',['T1','T2','T3'],'tiltY_deg')
plot_single(b,'point',1.5,.441,'发射偏心引起的准直束指向变化','等效指向角 (mrad)',None,None)
b.scatter([-.25,-.5,-1],[float(pop[i]['receiver']) for i in ('SX1','SX2','SX4')],edgecolors=gold,color='white',s=36,lw=1.65,zorder=5)
save('03_Angle')
fig,a,b=init()
x=np.linspace(-200,200,401)
for fixed,label,c in [(False,'共架',teal),(True,'光纤固定',blue)]:
    a.plot(x,eta(gap_um=x,fixed=fixed),color=c,label=label)
mark(a,['G-200','G200','fixed'],'gap_um')
opt(a,'透镜间距与装配方式','间距变化 (µm)')
a.yaxis.set_major_formatter(PercentFormatter(1,0));a.set_ylim(0,1.06);a.legend(loc='lower center',ncol=3,columnspacing=.7,handlelength=1)
with (data/'sensitivity.csv').open(encoding='utf-8-sig') as _f:
    scr=[r for r in csv.DictReader(_f) if r['case']=='base']
scr_map={r['parameter']:float(r['removed_mean_dB']) for r in scr}
values=[scr_map[k] for k in ('rx_um','ry_um','z_um','sx_um','sy_um','gx_deg','gy_deg','gap_um')]
y=np.arange(8)
b.barh(y,values,color=[teal]*2+[blue]*6,height=.64)
b.set_yticks(y,labels=['接收 X','接收 Y','端面 Z','发射 X','发射 Y','倾角 X','倾角 Y','纯间距'])
for j,v in enumerate(values):b.text(v+.002,j,f'{v:.4f}' if v>.00001 else '< 0.0001',va='center',fontsize=9)
b.invert_yaxis();b.set_xlim(0,.128);b.grid(False)
opt(b,'共架基线的单项敏感度','消除单项误差后的平均损耗降幅 (dB)','')
save('04_Gap_and_rank')
fig,a,b=init(3.6)
with gzip.open(data/'mc_samples.csv.gz','rt') as stream:L=np.loadtxt(stream,delimiter=',',skiprows=1,usecols=range(8,13))
for j,label,c in [(0,'共架基线',blue),(1,'共架建议',teal),(3,'分架建议预算',gold)]:
    v=L[:,j]
    if j!=3:
        a.hist(v,bins=np.arange(0,1.53,.03),weights=np.ones(len(v))/len(v),histtype='stepfilled',color=c,alpha=.65,label=label)
    v=np.sort(v)
    b.plot(v,np.arange(1,len(v)+1)/len(v),label=label,c=c)
    b.scatter(.5,(v<=.5).mean(),c=c,zorder=4)
for ax in (a,b):
    ax.axvline(.5,lw=1.2,ls='--',c=ink);ax.yaxis.set_major_formatter(PercentFormatter(1,0));ax.set_xlim(0,1.5)
opt(a,'损耗分布  /  组距 0.03 dB','附加损耗 (dB)','样本占比')
opt(b,'不同门槛下的通过率','附加损耗上限 (dB)','累计通过率')
a.legend();b.legend(loc='lower right');b.set_ylim(0,1.07)
save('05_Monte_Carlo')
fig,a,b=init(3.2)
W=np.loadtxt(data/'wavelength.csv',delimiter=',',skiprows=1)
for ax,j,title,ylab in [(a,3,'最佳焦面相对标称端面的移动量','近轴焦移 (µm)'),(b,8,'固定端面  /  Zemax POP','模式耦合效率')]:
    ax.plot(W[:,0],W[:,j],'-o',c=teal);opt(ax,title,'工作波长 (nm)',ylab)
    ax.set_xticks([1310,1390,1490,1550,1610])
a.axhline(0,c=muted,lw=.8);b.yaxis.set_major_formatter(PercentFormatter(1,0))
save('06_Spectrum')

with (data/'spectrum_design.csv').open(encoding='utf-8-sig') as _f:
    rows=list(csv.DictReader(_f))
with (data/'correlated_mc.csv').open(encoding='utf-8-sig') as _f:
    corr=list(csv.DictReader(_f))
fig,a,b=init(3.35)
waves=sorted({float(r['nm']) for r in rows})
fixed=[next(r for r in rows if float(r['nm'])==nm and r['policy']=='fixed_1550') for nm in waves]
refocused=[next(r for r in rows if float(r['nm'])==nm and r['policy']=='refocused') for nm in waves]
a.plot(waves,[float(r['eta_model']) for r in fixed],'-o',c=teal,label='固定像面 · 复场模型')
a.scatter(waves,[float(r['eta_POP']) for r in fixed],marker='D',s=34,c=gold,label='固定像面 · Zemax POP',zorder=4)
a.plot(waves,[float(r['eta_model']) for r in refocused],'--',c=blue,label='重调焦 · 模型情境')
opt(a,'色散焦移后的模式耦合','工作波长 (nm)')
a.set_xticks(waves);a.yaxis.set_major_formatter(PercentFormatter(1,0));a.set_ylim(.78,1.02);a.legend(loc='lower left')
rho=np.array([float(r['rho']) for r in corr]);p=np.array([float(r['P_le_05']) for r in corr])
lo=p-np.array([float(r['CI95_lo']) for r in corr]);hi=np.array([float(r['CI95_hi']) for r in corr])-p
b.errorbar(rho,p,yerr=np.array([lo,hi]),fmt='o-',color=blue,ecolor=muted,capsize=3)
b.axhline(.95,color=gold,ls='--',lw=1.1,label='95% 通过目标')
b.set_xticks(rho);b.yaxis.set_major_formatter(PercentFormatter(1,0));b.set_ylim(.93,1.003)
opt(b,'装配横移相关性情境','发射 / 接收横移相关系数 ρ','≤ 0.5 dB 的样本比例')
b.legend(loc='lower left')
save('07_Correlation_Spectrum')
