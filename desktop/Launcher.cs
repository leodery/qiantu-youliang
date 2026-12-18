using System;
using System.IO;


using System.Diagnostics;
using System.Threading;
using System.Windows.Forms;
using System.Drawing;
class App {
 static string root=AppDomain.CurrentDomain.BaseDirectory;
 static string home=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"QianTuDesktop");

 static string log;
 static void report(string text){MessageBox.Show(text,"钱途有量",MessageBoxButtons.OK,MessageBoxIcon.Information);}
 [STAThread] static void Main(string[] args){bool check=args.Length==1 && args[0]=="--check";bool smoke=args.Length==1 && args[0]=="--smoke";if(check||smoke)home=Path.Combine(Path.GetTempPath(),"qt"+Guid.NewGuid().ToString("N").Substring(0,8));
 if(args.Length==1&&(args[0]=="--updates"||args[0]=="--auto")){Updates.Run(args[0]=="--auto");return;}
 if(!smoke&&!check){
  try{var next=Updates.Target(Updates.Current);
   if(next!=null){Process.Start(new ProcessStartInfo(next){UseShellExecute=false,WorkingDirectory=Updates.Dir});return;}
  }catch(Exception){}
 }
 using(Mutex single=new Mutex(false,smoke?"QT17Smoke":@"Local\QianTuDesktop6")){
 try{if(!single.WaitOne(0)){
 try{using(var wake=EventWaitHandle.OpenExisting(@"Local\QianTuOpen17"))wake.Set();}
 catch(WaitHandleCannotBeOpenedException){report("钱途有量正在启动或旧版仍在运行，请查看任务栏。");}return;}}catch(AbandonedMutexException){}
 try {
 Directory.CreateDirectory(home);
 var splash=new Form(){Text="钱途有量",StartPosition=FormStartPosition.CenterScreen,ClientSize=new Size(410,128),BackColor=Color.FromArgb(19,72,61),FormBorderStyle=FormBorderStyle.None};
 splash.Controls.Add(new Label(){Text="钱途有量     /     正在打开本地账本…",Dock=DockStyle.Fill,ForeColor=Color.White,Font=new Font("Microsoft YaHei",14),TextAlign=ContentAlignment.MiddleCenter});
 if(!check)splash.Show();Application.DoEvents();
 string cache=Path.Combine(home,"n18auto01");
 if(!File.Exists(Path.Combine(cache,"ready"))){
 string stage=cache+Guid.NewGuid().ToString("N").Substring(0,6);
 Directory.CreateDirectory(stage);
 using(var data=typeof(App).Assembly.GetManifestResourceStream("payload"))
 using(var zip=new System.IO.Compression.ZipArchive(data,System.IO.Compression.ZipArchiveMode.Read)){
 int n=0;
 foreach(var entry in zip.Entries){
 if(!(entry.FullName.StartsWith("runtime/")||entry.FullName.StartsWith("program/"))||entry.Name=="")continue;
 string dest=Path.GetFullPath(Path.Combine(stage,entry.FullName));
 if(!dest.StartsWith(stage+Path.DirectorySeparatorChar))throw new Exception("文件路径异常");
 Directory.CreateDirectory(Path.GetDirectoryName(dest));
 using(var src=entry.Open())using(var output=File.Create(dest)){src.CopyTo(output);}
 if(++n%40==0){splash.Controls[0].Text="首次打开，正在准备程序  "+(100*n/zip.Entries.Count)+"%";Application.DoEvents();}
 }}
 File.WriteAllText(Path.Combine(stage,"ready"),"7");
 Directory.Move(stage,cache);
 }
 splash.Controls[0].Text="钱途有量   正在打开本地账本…";
 var exe=Path.Combine(cache,@"runtime\python.exe");
 var work=Path.Combine(cache,"program");

 var psi=new ProcessStartInfo(exe,"-B -X utf8 native.py"+(smoke?" --smoke":"")){
 WorkingDirectory=work,UseShellExecute=false,CreateNoWindow=true,RedirectStandardError=true};
 if(!smoke&&!check){Updates.Backup(home);psi.EnvironmentVariables["QT_LAUNCHER"]=Application.ExecutablePath;}
 psi.EnvironmentVariables["QT_DATA_HOME"]=home;
 psi.EnvironmentVariables["OPENBLAS_NUM_THREADS"]="2";
 psi.EnvironmentVariables["OMP_NUM_THREADS"]="2";
 using(var wake=new EventWaitHandle(false,EventResetMode.AutoReset,@"Local\QianTuOpen17"))
 using(var app=Process.Start(psi)){
 app.ErrorDataReceived+=(o,e)=>{if(e.Data!=null)log=e.Data;};app.BeginErrorReadLine();
 while(!app.WaitForExit(150)){
 Application.DoEvents();
 app.Refresh();
 if(app.MainWindowHandle!=IntPtr.Zero){
 if(splash.Visible)splash.Hide();
 if(wake.WaitOne(0)){ShowWindow(app.MainWindowHandle,9);SetForegroundWindow(app.MainWindowHandle);}
 }
 }
 splash.Close();
 if(app.ExitCode!=0)throw new Exception("启动失败\n"+log);
 if(smoke)File.WriteAllText("result18.txt",File.ReadAllText(Path.Combine(home,"result.txt")));
 }
 }catch(Exception e){if(smoke)File.WriteAllText("result18.txt",e.ToString());else report(e.Message);}
 finally{single.ReleaseMutex();}
 }}
 [System.Runtime.InteropServices.DllImport("user32.dll")]static extern bool ShowWindow(IntPtr h,int n);
 [System.Runtime.InteropServices.DllImport("user32.dll")]static extern bool SetForegroundWindow(IntPtr h);
}
