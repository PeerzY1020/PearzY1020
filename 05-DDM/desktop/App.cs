using System;
using System.IO;
using System.Text;
using System.Drawing;
using System.Reflection;
using System.Windows.Forms;
using System.Threading.Tasks;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

[assembly:AssemblyTitle("DDM Lab")]
[assembly:AssemblyProduct("DDM Lab 光模块数字诊断")]
[assembly:AssemblyVersion("1.1.0.0")]

static class App {
    internal static string Test, Runtime;
    internal static byte[] Resource(string key) {
        using (var input = Assembly.GetExecutingAssembly().GetManifestResourceStream(key))
        using (var buf = new MemoryStream()) {
            input.CopyTo(buf);
            return buf.ToArray();
        }
    }
    internal static void Fail(Exception error) {
        Environment.ExitCode=1;
        if(Test!=null) File.WriteAllText(Path.Combine(Test,"failure.txt"),error.ToString());
        else MessageBox.Show("启动失败。请检查 Microsoft Edge WebView2 运行时及用户目录权限。\n"+error.Message,"DDM Lab");
        Application.Exit();
    }
    [STAThread] static void Main(string[] args) {
        try {
            if(args.Length==1 && args[0]=="--self-test") {
                Test=Path.Combine(Path.GetTempPath(),"DDM-Test-"+Guid.NewGuid().ToString("N"));
                Directory.CreateDirectory(Test);
                Console.WriteLine(Test);
            }
            Runtime=Path.Combine(Test??Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"DDM-Lab");
            Directory.CreateDirectory(Runtime);
            foreach(var key in new[]{"Core","WinForms"}) Assembly.Load(Resource(key));
            AppDomain.CurrentDomain.AssemblyResolve += (s,e)=>{
                foreach(var lib in AppDomain.CurrentDomain.GetAssemblies())
                    if(lib.FullName==e.Name) return lib;
                return null;
            };
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Launch();
        } catch(Exception ex){Fail(ex);}
    }
    static void Launch(){Application.Run(new Station());}
}
class Station:Form {
    readonly WebView2 browser=new WebView2();
    readonly string test=App.Test;
    public Station(){
        Text="DDM Lab  ·  光模块数字诊断";
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        BackColor=Color.White;
        var area=Screen.PrimaryScreen.WorkingArea;
        float scale;
        using(var g=CreateGraphics())scale=g.DpiX/96f;
        Width=Math.Min((int)(1420*scale),area.Width);
        Height=Math.Min((int)(985*scale),area.Height);
        MinimumSize=new Size(400,480);
        StartPosition=FormStartPosition.CenterScreen;
        if(test!=null) {ShowInTaskbar=false;StartPosition=FormStartPosition.Manual;Location=new Point(-24000,-24000);}
        else if(Height>=area.Height) WindowState=FormWindowState.Maximized;
        browser.Dock=DockStyle.Fill;
        Controls.Add(browser);
        Shown+=LoadApp;
    }
    protected override void Dispose(bool disposing){
        if(disposing && Icon!=null) Icon.Dispose();
        base.Dispose(disposing);
    }
    async void LoadApp(object sender,EventArgs args){
        try {
            string dir=Path.Combine(App.Runtime,"1.0.3179.45-x64");
            Directory.CreateDirectory(dir);
            var loader=Path.Combine(dir,"WebView2Loader.dll");
            byte[] payload=App.Resource("loader");
            if(!File.Exists(loader)||!System.Linq.Enumerable.SequenceEqual(payload,File.ReadAllBytes(loader))){
                string tmp=loader+Guid.NewGuid().ToString("N");
                File.WriteAllBytes(tmp,payload);
                if(File.Exists(loader))File.Replace(tmp,loader,null);
                else try{File.Move(tmp,loader);}catch(IOException){if(!File.Exists(loader))throw;File.Delete(tmp);}
            }
            CoreWebView2Environment.SetLoaderDllFolderPath(dir);
            var env=await CoreWebView2Environment.CreateAsync(null,Path.Combine(App.Runtime,"Profile"));
            await browser.EnsureCoreWebView2Async(env);
            CoreWebView2 core=browser.CoreWebView2;
            core.Settings.IsStatusBarEnabled=false;
            core.Settings.AreDevToolsEnabled=false;
            core.Settings.IsWebMessageEnabled=false;
            core.Settings.AreDefaultContextMenusEnabled=false;
            core.NewWindowRequested+=(s,e)=>e.Handled=true;
            bool initial=true;
            core.NavigationStarting+=(s,e)=>{
                if(!initial || !e.Uri.StartsWith("data:text/html",StringComparison.OrdinalIgnoreCase))e.Cancel=true;
                initial=false;
            };
            core.DownloadStarting+=(s,e)=>{
                var file=Path.GetFileName(e.ResultFilePath);
                e.Handled=true;
                if(test!=null){e.ResultFilePath=Path.Combine(test,file);return;}
                var wait=e.GetDeferral();
                BeginInvoke(new Action(()=>{
                    try {
                        var ext=Path.GetExtension(file);
                        var filter=string.IsNullOrEmpty(ext)?"所有文件 (*.*)|*.*":"导出文件 (*"+ext+")|*"+ext;
                        using(var dlg=new SaveFileDialog{FileName=file,Filter=filter,OverwritePrompt=true}){
                            if(dlg.ShowDialog(this)==DialogResult.OK)e.ResultFilePath=dlg.FileName;
                            else e.Cancel=true;
                        }
                    } finally{wait.Complete();}
                }));
            };
            if(test!=null)core.NavigationCompleted+=Check;
            core.NavigateToString(Encoding.UTF8.GetString(App.Resource("frontend")));
        }catch(Exception ex){App.Fail(ex);}
    }
    async void Check(object sender,CoreWebView2NavigationCompletedEventArgs e){
        try{
            var core=browser.CoreWebView2;
            await Task.Delay(650);
            File.WriteAllText(Path.Combine(test,"state.txt"),await core.ExecuteScriptAsync("JSON.stringify([location.href,document.title,document.body.innerText.slice(0,350),typeof data,typeof DDM,typeof DDMLab])"));
            using(var f=File.Create(Path.Combine(test,"desktop.png")))
                await core.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png,f);
            var state=await core.ExecuteScriptAsync(@"(()=>{
                if(data.summary.alarms!==1 || data.lanes.length!==8) return false;
                $('save').click();$('json').click();
                $('simToggle').click();$('step').click();$('i2cRead').click();
                return DDMLab.sim.time===1 && $('i2cDump').textContent.includes('18 53')
            })()");
            await Task.Delay(1200);
            var files=Directory.GetFiles(test,"*.json");
            if(state!="true"||files.Length!=1)throw new Exception("WebView2 UI / download: "+state+" files="+files.Length);
            string report=Convert.ToBase64String(File.ReadAllBytes(files[0]));
            var result=await core.ExecuteScriptAsync("(()=>{ $('open').click();$('paste').value=new TextDecoder().decode(Uint8Array.from(atob('"+report+"'),c=>c.charCodeAt(0)));$('parse').click();return !$('import').open && $('sim').hidden && data.meta.protocol==='CMIS' && data.summary.alarms===1;})()");
            if(result!="true")throw new Exception("Report reimport: "+result);
            File.WriteAllText(Path.Combine(test,"passed.txt"),core.Environment.BrowserVersionString);
            Close();
        }catch(Exception ex){App.Fail(ex);}
    }
}

