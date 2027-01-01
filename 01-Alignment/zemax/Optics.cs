using System;
using System.IO;
using System.Reflection;
using System.Globalization;
using ZOSAPI;
using ZOSAPI.Editors.LDE;
using ZOSAPI.Editors.MFE;

class Optics {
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
   try { Run(args[0]); return 0; } catch(Exception e){ Console.Error.WriteLine(e); return 1; }
 }
 static void Run(string file){
   var c=new ZOSAPI_Connection();
   c.ConnectionTimeoutSeconds=45;
   var a=c.CreateNewApplication();
   if(a==null) throw new Exception("No OpticStudio instance");
   try {
     if(!a.IsValidLicenseForAPI) throw new Exception("OpticStudio API license unavailable");
     var sys=a.PrimarySystem;
     sys.New(false);
     sys.SystemData.Wavelengths.GetWavelength(1).Wavelength=1.55;
     sys.SystemData.Aperture.ApertureValue=4.0;
     var lde=sys.LDE;
     lde.GetSurfaceAt(0).Thickness=10;
     var lens=lde.GetSurfaceAt(1);
     lens.ChangeType(lens.GetSurfaceTypeSettings(SurfaceType.Paraxial));
     lens.Comment="1:1 relay | f = 5 mm";
     lens.GetSurfaceCell(SurfaceColumn.Par1).DoubleValue=5;
     lens.Thickness=10;
     var offset=lde.InsertNewSurfaceAt(2);
     offset.ChangeType(offset.GetSurfaceTypeSettings(SurfaceType.CoordinateBreak));
     offset.Comment="Fiber decenter XY";
     lde.GetSurfaceAt(3).Comment="SMF | 1550 nm";
     var op=sys.MFE.GetOperandAt(1);
     op.ChangeType(MeritOperandType.FICL);
     double[] values={2,1,1,0,0.095,0.095,0,0};
     for(int j=0;j<8;j++){
       var cell=op.GetCellAt(j+2);
       
       if(cell.DataType.ToString()=="Integer")cell.IntegerValue=(int)values[j]; else cell.DoubleValue=values[j];
     }
     sys.SaveAs(Path.GetFullPath(file));
     sys.LoadFile(Path.GetFullPath(file),false);
     lens=sys.LDE.GetSurfaceAt(1);
     offset=sys.LDE.GetSurfaceAt(2);
     op=sys.MFE.GetOperandAt(1);
     if(op.Type!=MeritOperandType.FICL)throw new Exception("FICL missing");
     Console.WriteLine("ZOS-"+a.ZOSMajorVersion+" FICL");
     string line;
     while((line=Console.ReadLine())!=null && line!="quit"){
       double[] p=Array.ConvertAll(line.Split(' '),Double.Parse);
       if(p.Length!=3||!(Math.Abs(p[0])<=0.05&&Math.Abs(p[1])<=0.05&&Math.Abs(p[2])<=0.5))
         throw new ArgumentOutOfRangeException("offset (mm)");
       offset.GetSurfaceCell(SurfaceColumn.Par1).DoubleValue=p[0];
       offset.GetSurfaceCell(SurfaceColumn.Par2).DoubleValue=p[1];
       lens.Thickness=10+p[2];
       sys.MFE.CalculateMeritFunction();
       double eta=op.Value;
       if(!(eta>=0&&eta<=1.000001)) throw new Exception("Invalid FICL");
       Console.WriteLine(eta.ToString("R"));
     }
   } finally { a.CloseApplication(); }
 }
}
