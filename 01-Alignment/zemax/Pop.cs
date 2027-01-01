using System;
using System.IO;
using System.Text.RegularExpressions;
using System.Text;
using System.Reflection;
using System.Globalization;
using ZOSAPI;
using ZOSAPI.Editors.LDE;
using ZOSAPI.Analysis;
using ZOSAPI.Analysis.PhysicalOptics;

class Pop {
 static int Main(string[] args) {
   CultureInfo.CurrentCulture=CultureInfo.InvariantCulture;
   string root=Environment.GetEnvironmentVariable("ZEMAX_ROOT");
   if(string.IsNullOrWhiteSpace(root)){
     string pf=@"C:\Program Files\Ansys Zemax OpticStudio 2024 R1";
     root=Directory.Exists(pf)?pf:@"C:\Program Files\Zemax OpticStudio";
   }
   AppDomain.CurrentDomain.AssemblyResolve += (s,e) => {
     string p=Path.Combine(root,new AssemblyName(e.Name).Name+".dll");
     return File.Exists(p)?Assembly.LoadFrom(p):null;
   };
   try { Run(Path.GetFullPath(args[0]),int.Parse(args[1]));return 0; }
   catch(Exception ex){ Console.Error.WriteLine(ex); return 1; }
 }
 static void Run(string file,int size) {
   var c=new ZOSAPI_Connection();
   c.ConnectionTimeoutSeconds=45;
   var a=c.CreateNewApplication();
   if(a==null)throw new Exception("No instance");
   try {
     if(!a.IsValidLicenseForAPI)throw new Exception("Invalid API license");
     var sys=a.PrimarySystem;
     sys.New(false);
     sys.SystemData.Wavelengths.GetWavelength(1).Wavelength=1.55;
     sys.SystemData.Aperture.ApertureValue=3.0;
     var l=sys.LDE;
     l.GetSurfaceAt(0).Thickness=0;
     l.GetSurfaceAt(1).Comment="Gaussian waist 5.2 um";
     l.GetSurfaceAt(1).Thickness=5;
     var front=l.InsertNewSurfaceAt(2);
     front.IsStop=true;
     const double n=1.500652;
     front.Radius=5*(n-1);front.Conic=-n*n;
     front.Material="N-BK7"; front.Thickness=2;
     front.Comment="Hyperboloid | input";
     var back=l.InsertNewSurfaceAt(3);
     back.Radius=-5*(n-1);back.Conic=-n*n;back.Thickness=5;
     back.SemiDiameter=1.5;
     back.Comment="Hyperboloid | output";
     var dec=l.InsertNewSurfaceAt(4);
     dec.ChangeType(dec.GetSurfaceTypeSettings(SurfaceType.CoordinateBreak));
     dec.Comment="Fiber XYZ";
     l.GetSurfaceAt(5).Comment="SMF waist 5.2 um";
     sys.SaveAs(file);sys.LoadFile(file,false);
     if(l.GetSurfaceAt(2).Material!="N-BK7")throw new Exception("glass");
     back=l.GetSurfaceAt(3);dec=l.GetSurfaceAt(4);
     var pop=sys.Analyses.New_Analysis_SettingsFirst(AnalysisIDM.PhysicalOpticsPropagation);
     var settings=pop.GetSettings();
     var s=(IAS_PhysicalOpticsPropagation)settings;
     s.StartSurface.SetSurfaceNumber(1);s.EndSurface.UseImageSurface();
     s.Wavelength.SetWavelengthNumber(1);s.Field.SetFieldNumber(1);
     s.SurfaceToBeam=0;s.UsePolarization=false;s.SeparateXY=false;
     s.BeamType=POPBeamTypes.GaussianWaist;
     s.XSampling=s.YSampling=(SampleSizes)Enum.Parse(typeof(SampleSizes),"S_"+size+"x"+size);
     s.XWidth=s.YWidth=0.104;
     s.UseTotalPower=true;s.TotalPower=0.001;
     s.ComputeFiberCouplingIntegral=true;s.IgnoreFiberPolarization=true;
     s.FiberType=POPFiberTypes.GaussianWaist;
     s.FiberPosition=POPFiberPositions.SurfaceVertex;
     s.ShowAs=POPShowAsTypes.FalseColor;s.DataType=POPDataTypes.Irradiance;
     for(int i=0;i<2;i++){

       s.SetParameterValue(i,0.0052);s.SetFiberParameterValue(i,0.0052);
     }
     if(!settings.SaveTo(Path.ChangeExtension(file,"CFG")))throw new IOException("POP config");
     string dir=Path.GetDirectoryName(file);
     int count=0;
     using(var log=new StreamWriter(Path.Combine(dir,"headers.txt"),false,new UTF8Encoding(false))){
     log.AutoFlush=true;
     Console.WriteLine("ZOS-"+a.ZOSMajorVersion+" POP "+size);
     string line;
     while((line=Console.ReadLine())!=null && line!="quit"){
       double[] p=Array.ConvertAll(line.Split(' '),Double.Parse);
       if(p.Length!=3||!(Math.Abs(p[0])<=0.05&&Math.Abs(p[1])<=0.05&&Math.Abs(p[2])<=0.5))
         throw new ArgumentOutOfRangeException("offset (mm)");
       dec.GetSurfaceCell(SurfaceColumn.Par1).DoubleValue=p[0];
       dec.GetSurfaceCell(SurfaceColumn.Par2).DoubleValue=p[1];
       back.Thickness=5+p[2];
       var msg=pop.ApplyAndWaitForCompletion();
       if(msg!=null)throw new Exception(msg.Text);
       var r=pop.GetResults();
       if(r.NumberOfDataGrids!=1)throw new Exception("No POP grid");
       string[] lines=r.HeaderData.Lines;
       log.WriteLine("# "+(++count)+" "+line);
       string value=null;
       foreach(var h in lines){
         log.WriteLine(h);
         if(h.Contains("光纤效率")||h.ToLowerInvariant().Contains("fiber efficiency")){
           var match=Regex.Match(h,@"([-+]?\d+[.]\d+(?:[Ee][+-]?\d+)?)\s*$");
           if(match.Success)value=match.Value;
         }
       }
       foreach(var m in r.Messages)log.WriteLine("MESSAGE "+m.Text);
       if(value==null)throw new Exception("Missing fiber efficiency; check headers.txt / language");
       double eta=Double.Parse(value);
       if(!(eta>=0&&eta<=1.000001))throw new Exception("Invalid coupling");
       if(p[0]==0 && p[1]==0 && p[2]==0){
         var g=r.GetDataGrid(0);
         var dat=g.Values;
         if(g.Nx!=size||g.Ny!=size)throw new Exception("Unexpected grid size");
         using(var f=new StreamWriter(Path.Combine(dir,"irradiance.csv"))){
           f.WriteLine("# x0_mm,y0_mm,dx_mm,dy_mm; rows=y, columns=x; W/mm^2");
           f.WriteLine("# "+g.MinX+","+g.MinY+","+g.Dx+","+g.Dy);
           for(int i=0;i<size;i++){
             for(int j=0;j<size;j++){
               if(j!=0)f.Write(",");
               f.Write(dat[i,j].ToString("R"));
             }
             f.WriteLine();
           }
         }
       }
       Console.WriteLine(value);
     }}
     pop.Close();
   } finally {a.CloseApplication();}
 }
}
