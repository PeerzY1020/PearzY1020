using System;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Text;
using System.Net;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using System.Diagnostics;
using System.Windows.Forms;
using System.Runtime.InteropServices;
using Microsoft.Web.WebView2.WinForms;
using Microsoft.Web.WebView2.Core;

[assembly: AssemblyTitle("光模块测试工站")]
[assembly: AssemblyProduct("PLCStation08")]
[assembly: AssemblyVersion("2.0.0.0")]

static class Boot {
    public static readonly string Root=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"PLCStation08");
    public static string Dir;
    [DllImport("kernel32.dll", CharSet=CharSet.Unicode)] static extern IntPtr LoadLibrary(string file);
    [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr hwnd);
    [STAThread] static void Main(string[] args) {
        bool first;
        using(var guard=new Mutex(true,@"Local\OpticalModuleStation08Desktop",out first)){
            if(!first){
                foreach(var p in Process.GetProcessesByName(Process.GetCurrentProcess().ProcessName))
                    if(p.MainWindowHandle!=IntPtr.Zero)SetForegroundWindow(p.MainWindowHandle);
                return;
            }
            try{
                SetProcessDPIAware();
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                Directory.CreateDirectory(Root);
                Dir=Path.Combine(Root,"app-BUILDSTAMP");
                if(!File.Exists(Path.Combine(Dir,"ready"))){
                    Directory.CreateDirectory(Dir);
                    var rootFull=Path.GetFullPath(Dir+Path.DirectorySeparatorChar);
                    using(var z=new ZipArchive(Assembly.GetExecutingAssembly().GetManifestResourceStream("package"),ZipArchiveMode.Read)){
                        foreach(var e in z.Entries){
                            if(e.Name=="")continue;
                            var file=Path.GetFullPath(Path.Combine(Dir,e.FullName));
                            if(!file.StartsWith(rootFull,StringComparison.OrdinalIgnoreCase))throw new IOException("非法压缩包路径: "+e.FullName);
                            Directory.CreateDirectory(Path.GetDirectoryName(file));
                            e.ExtractToFile(file,true);
                        }
                    }
                    File.WriteAllText(Path.Combine(Dir,"ready"),"2");
                }
                AppDomain.CurrentDomain.AssemblyResolve+=(sender,e)=>{
                    var n=new AssemblyName(e.Name).Name;
                    if(n=="Microsoft.Web.WebView2.WinForms"||n=="Microsoft.Web.WebView2.Core")return Assembly.LoadFrom(Path.Combine(Dir,n+".dll"));
                    return null;
                };
                if(LoadLibrary(Path.Combine(Dir,"WebView2Loader.dll"))==IntPtr.Zero)throw new Exception("无法载入 WebView2Loader.dll");
                Run(args);
            }catch(Exception e){
                File.WriteAllText(Path.Combine(Root,"error.log"),e.ToString());
                MessageBox.Show(e.Message,"工站启动失败");
            }
        }
    }
    [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
    static void Run(string[] args){ Application.Run(new Station(args)); }
}

class Station : Form {
    [DllImport("kernel32.dll")] static extern IntPtr CreateJobObject(IntPtr attributes,string name);
    [DllImport("kernel32.dll")] static extern bool SetInformationJobObject(IntPtr job,int info,IntPtr ptr,int length);
    [DllImport("kernel32.dll")] static extern bool AssignProcessToJobObject(IntPtr job,IntPtr process);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
    const string Host="http://127.0.0.1:18088";
    readonly string instance=Guid.NewGuid().ToString("N");
    readonly bool offline,verify;
    readonly string log=Path.Combine(Boot.Root,"station.log");
    readonly object gate=new object();
    IntPtr job;
    Process node;
    WebView2 view;
    bool closing,done,owned;
    Label hint=new Label();
    public Station(string[] args){
        var plc=Environment.GetEnvironmentVariable("CODESYS_EXE");
        if(string.IsNullOrEmpty(plc)){
            foreach(var cand in new[]{@"C:\Program Files\CODESYS 3.5.22.60\CODESYS\Common\CODESYS.exe",@"C:\Program Files\CODESYS\CODESYS\Common\CODESYS.exe"}){
                if(File.Exists(cand)){plc=cand;break;}
            }
        }
        offline=Array.IndexOf(args,"--replay")>=0||string.IsNullOrEmpty(plc)||!File.Exists(plc);
        verify=Array.IndexOf(args,"--verify")>=0;
        Text="光模块测试工站"+(offline?"  ·  离线回放":"");
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        StartPosition=FormStartPosition.CenterScreen;
        ClientSize=new Size(1440,900);
        MinimumSize=new Size(720,520);
        BackColor=Color.White;
        if(Screen.PrimaryScreen.WorkingArea.Width<1480||Screen.PrimaryScreen.WorkingArea.Height<952)WindowState=FormWindowState.Maximized;
        hint.Text="正在打开工站…";hint.Dock=DockStyle.Fill;hint.TextAlign=ContentAlignment.MiddleCenter;
        hint.Font=new Font("Microsoft YaHei UI",12);
        Controls.Add(hint);
        Shown+=Start;
        FormClosing+=Exit;
        FormClosed+=(s,e)=>{if(job!=IntPtr.Zero)CloseHandle(job);};
    }
    void Log(string line){if(line!=null)lock(gate){try{File.AppendAllText(log,line+Environment.NewLine,Encoding.UTF8);}catch(IOException){}}}
    void StartNode(){
        // x64 JOBOBJECT_EXTENDED_LIMIT_INFORMATION. Restrict cleanup to this process tree.
        job=CreateJobObject(IntPtr.Zero,null);
        var ptr=Marshal.AllocHGlobal(144);
        try{
            Marshal.Copy(new byte[144],0,ptr,144);
            Marshal.WriteInt32(ptr,16,0x2000);
            if(job==IntPtr.Zero||!SetInformationJobObject(job,9,ptr,144))throw new Exception("无法初始化后台任务。");
        }finally{Marshal.FreeHGlobal(ptr);}
        var info=new ProcessStartInfo(Path.Combine(Boot.Dir,"node.exe"),"station.mjs --headless"+(offline?" --replay":""));
        info.WorkingDirectory=Boot.Dir;
        info.UseShellExecute=false;info.CreateNoWindow=true;
        info.RedirectStandardOutput=info.RedirectStandardError=true;
        info.StandardOutputEncoding=info.StandardErrorEncoding=Encoding.UTF8;
        info.EnvironmentVariables["STATION_RECORDS"]=Path.Combine(Boot.Root,"records");
        info.EnvironmentVariables["STATION_INSTANCE"]=instance;
        node=new Process{StartInfo=info};
        node.OutputDataReceived+=(s,e)=>Log(e.Data);
        node.ErrorDataReceived+=(s,e)=>Log(e.Data);
        node.Start();
        if(!AssignProcessToJobObject(job,node.Handle)){node.Kill();throw new Exception("无法管理工站后台进程。");}
        node.BeginOutputReadLine();node.BeginErrorReadLine();
    }
    string Request(bool stop){
        var r=(HttpWebRequest)WebRequest.Create(Host+(stop?"/shutdown":"/state"));
        r.Proxy=null;r.Timeout=1200;r.ReadWriteTimeout=1200;r.AllowAutoRedirect=false;
        if(stop){r.Method="POST";r.ContentLength=0;r.Headers["Origin"]=Host;r.Headers["X-Station"]="08";}
        using(var res=r.GetResponse())using(var sr=new StreamReader(res.GetResponseStream()))return sr.ReadToEnd();
    }
    bool Match(){try{return Request(false).Contains("\"instance\":\""+instance+"\"");}catch{return false;}}
    async void Start(object sender,EventArgs args){
        try{
            File.WriteAllText(log,"");
            StartNode();
            for(int i=0;i<65&&!closing&&!node.HasExited;i++){
                if(await Task.Run(()=>Match())){owned=true;break;}
                await Task.Delay(160);
            }
            if(closing)return;
            if(!owned)throw new Exception("无法启动工站，请检查端口 18088 和 15028 是否已被占用。");
            view=new WebView2{Dock=DockStyle.Fill};
            Controls.Add(view);
            var env=await CoreWebView2Environment.CreateAsync(null,Path.Combine(Boot.Root,"browser"));
            if(closing)return;
            await view.EnsureCoreWebView2Async(env);
            if(closing)return;
            var core=view.CoreWebView2;
            core.Settings.AreDefaultContextMenusEnabled=false;
            core.Settings.IsStatusBarEnabled=false;
            core.NavigationStarting+=(s,e)=>{if(!e.Uri.StartsWith(Host+"/",StringComparison.OrdinalIgnoreCase))e.Cancel=true;};
            core.NewWindowRequested+=(s,e)=>e.Handled=true;
            core.DownloadStarting+=async (s,e)=>{
                if(verify){e.ResultFilePath=Path.Combine(Boot.Root,"verify-export.csv");e.Handled=true;return;}
                using(var deferral=e.GetDeferral()){
                await Task.Yield();
                using(var dialog=new SaveFileDialog{Filter="CSV (*.csv)|*.csv",FileName="工站记录-"+DateTime.Now.ToString("yyyyMMdd-HHmmss")+".csv"}){
                    if(dialog.ShowDialog(this)==DialogResult.OK){e.ResultFilePath=dialog.FileName;e.Handled=true;}else e.Cancel=true;
                }
                }
            };
            core.Navigate(Host+"/");
            view.BringToFront();
            if(verify)Verify();
            await Task.Run(()=>node.WaitForExit());
            if(closing)return;
            if(node.ExitCode!=0)throw new Exception("工站服务已退出，请检查 CODESYS 和 Scripting 配置。");
            done=true;Close();
        }catch(Exception e){
            if(closing)return;
            Log(e.ToString());
            hint.Text=e.Message+Environment.NewLine+"日志文件  "+log;
            hint.BringToFront();
            if(node!=null&&owned)Shutdown();
            done=true;
        }
    }
    async void Verify(){
        try{
            for(int i=0;i<480&&!closing;i++){
                await Task.Delay(500);
                if(await view.ExecuteScriptAsync("document.querySelector('#link')?.textContent.includes('只读') || document.querySelector('#mode')?.textContent==='就绪'")=="true")break;
            }
            if(closing)return;
            foreach(var zoom in new double[]{1,1.25,1.5}){
                view.ZoomFactor=zoom;await Task.Delay(620);
                Log("VIEW "+zoom+" "+await view.ExecuteScriptAsync("[innerWidth,innerHeight,document.documentElement.scrollWidth,document.querySelector('#link').textContent]"));
                using(var file=File.Create(Path.Combine(Boot.Root,"capture-"+(offline?"replay-":"live-")+(int)(zoom*100)+".png")))
                    await view.CoreWebView2.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png,file);
            }
            view.ZoomFactor=1;
            await view.ExecuteScriptAsync("document.getElementById('export').click()");
            Log("VIEW COMPLETE");
        }catch(Exception e){Log(e.ToString());}
    }
    void Shutdown(){
        try{
            if(node!=null&&!node.HasExited){
                if(owned&&Match())Request(true);
                node.WaitForExit(8000);
            }
        }catch(Exception e){Log(e.Message);}
    }
    async void Exit(object sender,FormClosingEventArgs args){
        if(done||args.CloseReason==CloseReason.WindowsShutDown)return;
        args.Cancel=true;
        if(closing)return;
        if(!offline&&MessageBox.Show(this,"确认退出并停止本次仿真？","光模块测试工站",MessageBoxButtons.OKCancel,MessageBoxIcon.Question)!=DialogResult.OK)return;
        closing=true;hint.Text="正在关闭工站…";hint.BringToFront();
        await Task.Run(()=>Shutdown());done=true;Close();
    }
}


