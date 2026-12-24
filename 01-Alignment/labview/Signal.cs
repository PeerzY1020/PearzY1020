using System;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;

class Signal {
 static double[] ReadArray(string v) {
   double[] a=Array.ConvertAll(v.Split(','),Double.Parse);
   if(a.Length==0||a.Any(x=>Double.IsInfinity(x)||Double.IsNaN(x))) throw new InvalidDataException("Invalid samples");
   return a;
 }
 [STAThread] static int Main(){
   CultureInfo.CurrentCulture=CultureInfo.InvariantCulture;
   dynamic app=null,mean=null,fit=null,peak=null,panel=null;
   try{
     app=Activator.CreateInstance(Type.GetTypeFromProgID("LabVIEW.Application"));
     string path=Environment.GetEnvironmentVariable("LV_ANALYSIS")??@"C:\Program Files (x86)\National Instruments\LabVIEW 2024\vi.lib\Analysis";
     mean=app.GetVIReference(Path.Combine(path,@"baseanly.llb\Mean (DBL).vi"),"",false,0);
     fit=app.GetVIReference(Path.Combine(path,@"6fits.llb\General Polynomial Fit (LS).vi"),"",false,0);
     peak=app.GetVIReference(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"FiberPeakStep.vi"),"",false,0);
     Console.WriteLine("LabVIEW-"+app.Version+" "+mean.Name+" | "+fit.Name+" | "+peak.Name);
     string line;
     while((line=Console.ReadLine())!=null&&line!="quit"){
       string[] parts=line.Split(' ');
       if(parts[0]=="mean"){
          mean.SetControlValue("X",ReadArray(parts[1]));
          mean.Run(true);
          double m=mean.GetControlValue("mean");
          Console.WriteLine(m.ToString("R"));
       } else if(parts[0]=="fit"){
          double[] x=ReadArray(parts[1]),y=ReadArray(parts[2]);
          if(x.Length!=y.Length||x.Length<3)throw new InvalidDataException("Bad fit data");
          fit.SetControlValue("X",x);
          fit.SetControlValue("Y",y);
          fit.SetControlValue("polynomial order",2);
          fit.Run(true);
          if(fit.GetControlValue("error")!=0)throw new Exception("LabVIEW fit error");
          double[] coeff=fit.GetControlValue("Polynomial Coefficients");
          if(coeff.Length!=3)throw new Exception("Fit did not return 3 coefficients");
          Console.WriteLine(String.Join(" ", coeff.Select(v=>v.ToString("R"))));
       } else if(parts[0]=="vertex"){
          double[] ab=ReadArray(parts[1]);
          if(ab.Length!=2||ab[0]>=-1e-9)throw new InvalidDataException("Invalid concave fit");
          peak.SetControlValue("Curvature a",ab[0]);
          peak.SetControlValue("Slope b",ab[1]);
          peak.SetControlValue("Scale",-2.0);
          peak.Run(true);
          double u=peak.GetControlValue("Vertex step");
          Console.WriteLine(u.ToString("R"));
       } else if(parts[0]=="display"){
          if(panel==null)panel=app.GetVIReference(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"FiberAlignment.vi"),"",false,0);
          if((int)panel.ExecState!=2){ Console.WriteLine("stop");continue; }
          panel.SetControlValue("standard output",line.Substring(8).Replace("    |    ",Environment.NewLine));
          Console.WriteLine("ok");
       } else throw new InvalidDataException("Unknown command");
     }
     return 0;
   }catch(Exception e){Console.Error.WriteLine(e);return 1;}
   finally{foreach(object obj in new object[]{panel,peak,fit,mean,app})if(obj!=null)Marshal.FinalReleaseComObject(obj);}
 }
}


