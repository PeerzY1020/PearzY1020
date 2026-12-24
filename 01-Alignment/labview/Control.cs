using System;
using System.IO;
using System.Globalization;
using System.Diagnostics;
using System.Text;
using System.Threading;
using System.Runtime.InteropServices;

class Control {
 static string folder=AppDomain.CurrentDomain.BaseDirectory;
 static string root=Directory.GetParent(folder.TrimEnd('\\')).FullName;
 [STAThread] static int Main(string[] args) {
  CultureInfo.CurrentCulture=CultureInfo.InvariantCulture;
  try{
    if(args.Length==0){
      string line=Console.ReadLine();
      if(String.IsNullOrWhiteSpace(line))line="POP 20261224 0.020 0";
      string[] items=line.Split((char[])null,StringSplitOptions.RemoveEmptyEntries);
      int seed; double noise;
      string model=items[0].ToLowerInvariant();
      if(items.Length!=4||(model!="pop"&&model!="ficl")||!Int32.TryParse(items[1],out seed)||
        !Double.TryParse(items[2],NumberStyles.Float,CultureInfo.InvariantCulture,out noise)||
        !(noise>=0 && !Double.IsInfinity(noise))||(items[3]!="0"&&items[3]!="1"))
          throw new ArgumentException("Expected: POP or FICL, integer seed, noise >= 0 dB, map 0 or 1");
      string py=Path.Combine(root,@".venv\Scripts\python.exe");
      if(!File.Exists(py)) throw new FileNotFoundException("Run uv sync in project folder first.");
      var start=new ProcessStartInfo(py,"-X utf8 -m optical_alignment.panel "+model+" "+seed+" "+noise.ToString("R")+" "+items[3]) {
        WorkingDirectory=root,UseShellExecute=false,CreateNoWindow=true,
        RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=Encoding.UTF8,StandardErrorEncoding=Encoding.UTF8
      };
      using(var p=Process.Start(start)){
        var stdout=p.StandardOutput.ReadToEndAsync();
        var stderr=p.StandardError.ReadToEndAsync();
        p.WaitForExit();Console.Write(stdout.Result);Console.Error.Write(stderr.Result);return p.ExitCode;
      }
    }
    if(args[0]!="--open" && args[0]!="--run") throw new ArgumentException("--open | --run");
    string installed=Environment.GetEnvironmentVariable("LABVIEW_EXE")??@"C:\Program Files (x86)\National Instruments\LabVIEW 2024\LabVIEW.exe";
    if(args[0]=="--open" && Process.GetProcessesByName("LabVIEW").Length==0 && File.Exists(installed)){
      using(var lv=Process.Start(new ProcessStartInfo(installed,"\""+Path.Combine(folder,"FiberAlignment.vi")+"\""){UseShellExecute=false})){
        lv.WaitForInputIdle(20000);
      }
    }
    dynamic app=null;
    for(int attempt=0;attempt<10;attempt++){
      try{app=Activator.CreateInstance(Type.GetTypeFromProgID("LabVIEW.Application"));break;}
      catch(COMException e){
        if((e.ErrorCode!=unchecked((int)0x80040111)&&e.ErrorCode!=unchecked((int)0x80010001))||attempt==9)throw;
        Thread.Sleep(800);
      }
    }
    string path=Path.Combine(folder,"FiberAlignment.vi");
    dynamic vi=app.GetVIReference(path,"",false,0);
    if(!String.Equals(path,(string)vi.Path,StringComparison.OrdinalIgnoreCase))throw new IOException("Unexpected VI path");
    if((int)vi.ExecState!=1)throw new Exception("Check busy or broken VI");
    vi.SetControlValue("command line","\""+Path.Combine(folder,"Control.exe")+"\"");
    vi.SetControlValue("standard input",args.Length>1?String.Join(" ",args,1,args.Length-1):"POP 20261224 0.020 0");
    vi.SetControlValue("run minimized? (F)",true);
    if(args[0]=="--open"){vi.FPWinOpen=true;return 0;}
    vi.Run(false);
    Stopwatch sw=Stopwatch.StartNew();
    while((int)vi.ExecState!=1){
      if(sw.Elapsed.TotalSeconds>300) throw new TimeoutException("VI still busy");
      Thread.Sleep(100);
    }
    Console.WriteLine(vi.GetControlValue("standard output"));
    Console.Error.WriteLine(vi.GetControlValue("standard error"));
    object[] status=(object[])vi.GetControlValue("error out");
    if(Convert.ToBoolean(status[0]))throw new Exception(String.Join(" ",status));
    return Convert.ToInt32(vi.GetControlValue("return code"));
  }catch(Exception ex){Console.Error.WriteLine(ex.Message);return 1;}
 }
}

