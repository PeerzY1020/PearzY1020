# Run within an isolated OpticStudio session. Lengths in mm.
s=TheSystem
s.New(False)
sd=s.SystemData
sd.TitleNotes.Notes='Object = launch waist. POP S1 to S6, 5.2 um Gaussian radii at 1550 nm. Uncoated BK7. See project report.'
sd.TitleNotes.Title='1550 nm | SMF-28 Ultra relay | f = 4 mm'
ap=sd.Aperture
ap.ApertureType=ZOSAPI.SystemData.ZemaxApertureType.FloatByStopSize
waves=sd.Wavelengths
waves.GetWavelength(1).Wavelength=1.55
for lam in [1.31,1.49,1.53,1.57,1.61]: waves.AddWavelength(lam,1.)
ld=s.LDE
for j in range(4): ld.InsertNewSurfaceAt(1)
row=ld.GetSurfaceAt
row(0).Thickness=0
row(2).IsStop=True
for i,(name,d,mat) in enumerate([('DFB pigtail waist',4.,''),('L1 conic',1.2,'N-BK7'),('L1 plane',6.4,''),('L2 plane',1.2,'N-BK7'),('L2 conic',4.,''),('SMF-28 Ultra',0,'')],1):
    r=row(i)
    r.Comment=name
    if i!=6:r.Thickness=d
    if mat:r.Material=mat
    r.SemiDiameter=1.0 if i in (2,3,4,5) else .0625
from System import Array,Double
idx=Array.CreateInstance(Double,6)
ld.GetIndex(2,6,idx)
n=idx[0]
for j,sgn in [(2,1),(5,-1)]:
    row(j).Radius=sgn*4*(n-1)
    row(j).Conic=-n*n
row(3).Thickness=8.-2.4/n
s.SaveAs(str(root/'model'/'SMF1550.zmx'))

s.LoadFile(str(root/'model'/'SMF1550.zmx'),False)
assert s.GetCurrentStatus()=='',s.GetCurrentStatus()
t=s.Tools.Layouts.OpenCrossSectionExport()
try:
    t.OutputFileName=str(root/'figures'/'00_Zemax.png')
    t.SaveImageAsFile=True
    t.OutputPixelWidth=2000
    t.OutputPixelHeight=520
    t.Wavelength=1
    t.UpperPupil=.87
    t.LowerPupil=-.87
    t.NumberOfRays=13
    t.RunAndWaitForCompletion()
    result=[t.Succeeded,t.ErrorMessage]
finally:
    t.Close()

