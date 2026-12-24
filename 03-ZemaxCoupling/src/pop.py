# Execute in the MCP ZOS-API standalone session after build.py
from System import Array,Double
import csv,re,os
s=TheSystem
s.LoadFile(str(root/'model'/'SMF1550.zmx'),False)
ld=s.LDE
idx=Array.CreateInstance(Double,6)
ld.GetIndex(2,6,idx)
D=ld.GetSurfaceAt(3).Thickness
raw=root/'zemax_raw'
lines=[]
def pop(name,wave=1,x=0,y=0,dz=0,tilt=0,gap=0,end=6,pol=False,N=512,width=.32,sx=0,sy=0):
    ld.GetSurfaceAt(3).Thickness=D+gap/1000
    ld.GetSurfaceAt(5).Thickness=4.+dz/1000
    lam=s.SystemData.Wavelengths.GetWavelength(wave).Wavelength*1000
    w=(4.6+(lam-1310)*.0025)/1000
    an=s.Analyses.New_Analysis_SettingsFirst(ZOSAPI.Analysis.AnalysisIDM.PhysicalOpticsPropagation)
    try:
        a=an.GetSettings().__implementation__
        a.StartSurface.SetSurfaceNumber(1)
        if end==6: a.EndSurface.UseImageSurface()
        else: a.EndSurface.SetSurfaceNumber(end)
        a.Field.SetFieldNumber(1)
        a.Wavelength.SetWavelengthNumber(wave)
        a.ComputeFiberCouplingIntegral=end==6
        a.UseTotalPower=True
        a.TotalPower=1.
        a.XSampling=a.YSampling=getattr(ZOSAPI.Analysis.SampleSizes,f'S_{N}x{N}')
        a.XWidth=a.YWidth=width
        a.UsePolarization=pol
        a.IgnoreFiberPolarization=True
        a.TiltAboutY=tilt
        for j in (0,1):
            a.SetParameterValue(j,w)
            a.SetFiberParameterValue(j,w)
        a.SetParameterValue(2,float(sx/1000))
        a.SetParameterValue(3,float(sy/1000))
        a.SetFiberParameterValue(2,float(x/1000))
        a.SetFiberParameterValue(3,float(y/1000))
        if name in ('nominal','fresnel'):
            assert a.SaveTo(str(root/'model'/('POP_'+name+'.CFG')))
        an.ApplyAndWaitForCompletion()
        rs=an.GetResults()
        tmp=raw/'buffer.txt'
        assert rs.GetTextFile(str(tmp))
        with tmp.open(encoding='utf-16') as f:
            header=''.join([f.readline() for i in range(16)])
        if name=='nominal': os.replace(tmp,raw/'POP_1550.txt')
        else: tmp.unlink()
        (raw/(name+'.txt')).write_text(header,encoding='utf8')
        def numbers(key):
            line=next(l for l in header.splitlines() if key in l)
            return [float(t) for t in re.findall(r'[-+]?\d+\.?\d*(?:E[+-]?\d+)?',line)]
        wx,wy=numbers('光束宽度')[:2]
        eff=numbers('光纤效率') if end==6 else ['']*3
        lines.append([name,lam,idx[wave-1],w*1000,N,width,pol,end,x,y,dz,tilt,gap,wx*1000,wy*1000,sx,sy,*eff])
        with (root/'data'/'zemax_pop.csv').open('w',newline='',encoding='utf-8-sig') as f:
            writer=csv.writer(f)
            writer.writerow('case nm index radius_um N width_mm pol end X_um Y_um Z_um tiltY_deg gap_um wx_um wy_um SX_um SY_um system receiver total'.split())
            writer.writerows(lines)
    finally:
        an.Close()
        ld.GetSurfaceAt(3).Thickness=D
        ld.GetSurfaceAt(5).Thickness=4.
pop('nominal')
pop('fresnel',pol=True)
pop('grid256',N=256)
pop('grid1024',N=1024)
pop('window',width=.24)
for j in range(2,6):pop(f'S{j}',end=j)
for j in range(2,7):pop(f'W{j}',wave=j)
for j in (1,2,4):pop(f'X{j}',x=j)
pop('Y2',y=2)
for j in (1,2,3):pop(f'T{j}',tilt=j)
for j in (-50,-20,20,50):pop(f'Z{j}',dz=j)
for j in (-200,200):pop(f'G{j}',gap=j)
pop('fixed',gap=50,dz=-50)
pop('mixed',x=1,y=-1,dz=15,tilt=.5,gap=50)
for v in (1,2,4):pop(f'SX{v}',sx=v)
pop('opposite',sx=2,x=-2)
pop('mix2',sx=.8,sy=-.6,x=1.2,y=-.4,dz=-20,tilt=-.45,gap=-100)
pop('refocus1310',wave=2,dz=-46)
s.LoadFile(str(root/'model'/'SMF1550.zmx'),False)
result=len(lines)

