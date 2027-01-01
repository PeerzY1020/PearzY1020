using System;
using System.IO;
using System.Drawing;
using System.Reflection;
using System.Text;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;
[assembly: AssemblyTitle("LIV Lab")]
[assembly: AssemblyProduct("激光器 L-I-V 自动测试")]
[assembly: AssemblyVersion("2.0.0.0")]
internal static class Program {
    internal static readonly string Data=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"LIVLab","Desktop");
    internal static byte[] Resource(string name) {
        using (var s=Assembly.GetExecutingAssembly().GetManifestResourceStream(name))
        using (var b=new MemoryStream()) { s.CopyTo(b); return b.ToArray(); }
    }
    [STAThread] static void Main(string[] args) {
        AppDomain.CurrentDomain.AssemblyResolve+=(sender,e)=>{
            string n=new AssemblyName(e.Name).Name;
            return n=="Microsoft.Web.WebView2.Core"||n=="Microsoft.Web.WebView2.WinForms"?Assembly.Load(Resource(n+".dll")):null;
        };
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Run(args.Length==1 && args[0]=="--verify");
    }
    [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
    static void Run(bool verify) { Application.Run(new Lab(verify)); }
}
internal sealed class Lab:Form {
    readonly WebView2 view=new WebView2();
    readonly bool verify;
    readonly string evidence=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"validation");
    readonly Label status=new Label {Dock=DockStyle.Fill,Text="正在启动激光器测试工作台…",TextAlign=ContentAlignment.MiddleCenter};
    public Lab(bool check){
        verify=check;
        Text="LIV Lab   ·   激光器 L-I-V 自动测试";
        BackColor=Color.White;
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        StartPosition=FormStartPosition.CenterScreen;
        AutoScaleMode=AutoScaleMode.None;
        var area=Screen.PrimaryScreen.WorkingArea;
        float factor;
        using(var g=CreateGraphics()){factor=g.DpiX/96f;}
        MinimumSize=new Size(720,470);
        ClientSize=new Size(Math.Min((int)(1400*factor),area.Width-60),Math.Min((int)(875*factor),area.Height-95));
        if(!check && (area.Height/factor<850||area.Width/factor<1300))WindowState=FormWindowState.Maximized;
        if(check){ShowInTaskbar=false;Opacity=0;}
        view.Dock=DockStyle.Fill;
        Controls.Add(view);Controls.Add(status);
        Shown+=Initialize;
    }
    protected override void Dispose(bool disposing){
        if(disposing && Icon!=null) Icon.Dispose();
        base.Dispose(disposing);
    }
    void Failed(Exception e){
        Environment.ExitCode=1;
        if(verify){Directory.CreateDirectory(evidence);File.WriteAllText(Path.Combine(evidence,"failure.txt"),e.ToString());Close();}
        else {status.BringToFront();status.Text="无法初始化测试工作台，请检查 Microsoft Edge WebView2 运行时。\n"+e.Message;}
    }
    async void Initialize(object sender, EventArgs args){
        try {
            string loader=Path.Combine(Program.Data,"1.0.3179.45");
            Directory.CreateDirectory(loader);
            string file=Path.Combine(loader,"WebView2Loader.dll");
            byte[] expected=Program.Resource("WebView2Loader.dll");
            if(!File.Exists(file)||!System.Linq.Enumerable.SequenceEqual(File.ReadAllBytes(file),expected)){
                string temp=Path.Combine(loader,Guid.NewGuid().ToString("N")+".tmp");
                File.WriteAllBytes(temp,expected);
                try{if(File.Exists(file))File.Replace(temp,file,null);else File.Move(temp,file);}
                catch(IOException){if(!File.Exists(file)||!System.Linq.Enumerable.SequenceEqual(File.ReadAllBytes(file),expected))throw;}
                finally{if(File.Exists(temp))File.Delete(temp);}
            }
            CoreWebView2Environment.SetLoaderDllFolderPath(loader);
            var env=await CoreWebView2Environment.CreateAsync(null,Path.Combine(Program.Data,verify?"CheckProfile":"Profile"));
            if(IsDisposed)return;
            await view.EnsureCoreWebView2Async(env);
            var core=view.CoreWebView2;
            core.Settings.AreDevToolsEnabled=false;
            core.Settings.AreDefaultContextMenusEnabled=false;
            core.Settings.IsStatusBarEnabled=false;
            core.Settings.IsWebMessageEnabled=false;
            core.Settings.IsZoomControlEnabled=false;
            core.Settings.AreBrowserAcceleratorKeysEnabled=false;
            core.NewWindowRequested+=(s,e)=>e.Handled=true;
            core.PermissionRequested+=(s,e)=>e.State=CoreWebView2PermissionState.Deny;
            bool first=true;core.NavigationStarting+=(s,e)=>{
                bool ok=(first && e.Uri.StartsWith("data:text/html",StringComparison.OrdinalIgnoreCase)) || (!first && e.Uri.StartsWith("blob:",StringComparison.OrdinalIgnoreCase));
                if(!ok)e.Cancel=true;
                first=false;
            };
            core.DownloadStarting+=Save;
            core.NavigationCompleted+=async(s,e)=>{
                try{
                    if(!e.IsSuccess)throw new Exception(e.WebErrorStatus.ToString());
                    status.Hide();
                    if(verify)await Check();
                }catch(Exception ex){Failed(ex);}
            };
            core.NavigateToString(Encoding.UTF8.GetString(Program.Resource("LIV-Lab.html")));
        }catch(Exception ex){Failed(ex);}
    }
    readonly TaskCompletionSource<bool> saved=new TaskCompletionSource<bool>();
    async void Save(object sender,CoreWebView2DownloadStartingEventArgs e){
        var deferral=e.GetDeferral();
        try {
            e.Handled=true;
            await Task.Yield();
            string name=Path.GetFileName(e.ResultFilePath);
            if(!name.StartsWith("LIV-")||!(name.EndsWith(".csv")||name.EndsWith(".json"))){e.Cancel=true;return;}
            if(verify){
                var op=e.DownloadOperation;
                op.StateChanged+=(s,args)=>{
                    if(op.State==CoreWebView2DownloadState.Completed)saved.TrySetResult(true);
                    else if(op.State==CoreWebView2DownloadState.Interrupted)saved.TrySetResult(false);
                };
                e.ResultFilePath=Path.Combine(evidence,"export-check.csv");return;
            }
            using(var dialog=new SaveFileDialog()){
                dialog.FileName=name;
                dialog.Filter=name.EndsWith(".csv")?"CSV (*.csv)|*.csv":"JSON (*.json)|*.json";
                dialog.OverwritePrompt=true;
                dialog.RestoreDirectory=true;
                if(dialog.ShowDialog(this)==DialogResult.OK)e.ResultFilePath=dialog.FileName;
                else e.Cancel=true;
            }
        }catch(Exception ex){e.Cancel=true;Failed(ex);}
        finally{deferral.Complete();}
    }
    async Task Shot(string name,int width,int height,double zoom){
        ClientSize=new Size(width,height);
        view.ZoomFactor=zoom;
        await Task.Delay(500);
        var info=await view.CoreWebView2.ExecuteScriptAsync(@"(()=>{
         const fits=el=>el.scrollWidth<=el.clientWidth+2;
         return {width:innerWidth,height:innerHeight,dpr:devicePixelRatio,state:$('state').textContent,
           active:current().t,traces:document.querySelectorAll('.trace').length,
           fits:[document.documentElement,document.querySelector('article'),$('go'),$('metrics')].every(fits),
           samples:$('counter').textContent,threshold:current().fit?.threshold,mode:scan.c.mode};
        })()");
        File.AppendAllText(Path.Combine(evidence,"desktop.txt"),name+" "+info+Environment.NewLine);
        if(!info.Contains("\"fits\":true")||!info.Contains("\"traces\":6"))throw new Exception(info);
        using(var file=File.Create(Path.Combine(evidence,name+".png")))
            await view.CoreWebView2.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png,file);
    }
    async Task Check(){
        Directory.CreateDirectory(evidence);
        File.WriteAllText(Path.Combine(evidence,"desktop.txt"),"WebView2 "+view.CoreWebView2.Environment.BrowserVersionString+Environment.NewLine);
        double native=Double.Parse(await view.CoreWebView2.ExecuteScriptAsync("devicePixelRatio"), System.Globalization.CultureInfo.InvariantCulture);
        await Shot("desktop",1600,1000,1.25/native);
        await Shot("scale125",1440,900,1.25/native);
        await Shot("scale150",1440,900,1.5/native);
        await Shot("narrow",900,690,1.25/native);
        await view.CoreWebView2.ExecuteScriptAsync("$('speed').value='0';$('mode').value='roll';$('go').click();$('seek').value=119;$('seek').dispatchEvent(new Event('input'));");
        await Shot("roll",1600,950,1.25/native);
        var ok=await view.CoreWebView2.ExecuteScriptAsync("document.querySelectorAll('.cursor circle').length===2 && $('table').textContent.includes('高电流热回落')");
        if(ok!="true")throw new Exception("Replay failed");
        await view.CoreWebView2.ExecuteScriptAsync("document.querySelector('[data-save=summary]').click()");
        var csv=Path.Combine(evidence,"export-check.csv");
        if(await Task.WhenAny(saved.Task,Task.Delay(7000))!=saved.Task||!saved.Task.Result)throw new Exception("Download incomplete"); await Task.Delay(350);
        if(!File.Exists(csv)||!File.ReadAllText(csv).Contains("高电流热回落"))throw new Exception("CSV save failed");
        File.AppendAllText(Path.Combine(evidence,"desktop.txt"),"EXE_PASS");
        Close();
    }
}



