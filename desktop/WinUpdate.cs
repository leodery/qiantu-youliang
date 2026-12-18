using System;
using System.IO;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;
using System.Drawing;

class Updates {
 public const string Current="1.8";
 const string Key="<RSAKeyValue><Modulus>uERvcpKgBiI4Zn3XK1iec8jovDw5Ytl4c6nXiCW1u0aRUbv1V6ikovxuxs/r8Z9RL4IJcRBzLHI11RfqBYHmFkc+wvIkwwpzCUyb5rPttuh3TVFD56m1zZu5m6eFoRmXx41SfQ19fQoMkZndW9rImYcbG0CgG5E3W0f8/gX1bzmtOw8eRnNBUDp6/OspOc3xhsJrhFXSO7D2oW1OvNgRgbNFOC+LisuDAyxCFW+6WMlog+VqZCMqum1LB9X6C9Za4aLnCLBvf05urWjWX6ZVgkwliIGJaqYkFo8ptPDdlJXqkCLASNMyJWqJ6XUUAcv+m1F6KcrfAZpcs3h3O+6VAi2EDmxsvOelIgQXxzJXyQcDdqMtPE0b711nrsz84weBKm9YpL5E3m9thfuhdBF+BkJd21SBlB7jh6zZDh2EcHWGtlaEWOuQag5ekw8YFEdpM2lqglbnBS+2ZuRXxFCtRoRJDTtpUS+uKe5/CI00JCZJ8XqBdV85XqxlqmmTRVXV</Modulus><Exponent>AQAB</Exponent></RSAKeyValue>";
 public const string Feed="https://leodery.github.io/qiantu-youliang/windows-release.txt";
 public static string Dir=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"QianTuDesktop","updates");
 static string Index {get{return Path.Combine(Dir,"active.txt");}}
 public string VersionName,Url,FileName,Hash;
 long size;
 public Updates(string body){
  string[] v=body.Replace("\r","").TrimEnd('\n').Split('\n');
  if(v.Length!=5)throw new InvalidDataException("更新信息不完整");
  using(var rsa=new RSACryptoServiceProvider(new CspParameters(24))){
   rsa.PersistKeyInCsp=false;
   rsa.FromXmlString(Key);
   if(!rsa.VerifyData(Encoding.ASCII.GetBytes(String.Join("\n",v,0,4)),"SHA256",Convert.FromBase64String(v[4])))
    throw new InvalidDataException("更新签名无效");
  }
  if(!Regex.IsMatch(v[0],@"^\d+\.\d+(\.\d+)?$")||!Regex.IsMatch(v[1],@"^v\d+\.\d+\.\d+$"))throw new InvalidDataException();
  VersionName=v[0];size=long.Parse(v[2]);Hash=v[3];
  string name="Qiantu-Windows-"+v[0]+".exe";
  FileName=Path.Combine(Dir,name);
  Url="https://github.com/leodery/qiantu-youliang/releases/download/"+v[1]+"/"+name;
 }
 public bool Valid(string path){
  if(!File.Exists(path))return false;
  using(var f=File.OpenRead(path))using(var h=SHA256.Create())
   return f.Length==size && BitConverter.ToString(h.ComputeHash(f)).Replace("-","").ToLowerInvariant()==Hash;
 }
 public static string Target(string current){
  if(!File.Exists(Index))return null;
  var a=new Updates(File.ReadAllText(Index));
  return new Version(a.VersionName)>new Version(current)&&a.Valid(a.FileName)?a.FileName:null;
 }
 public void Stage(string tmp,string body){
  if(!Valid(tmp))throw new InvalidDataException("安装包校验失败，请重新下载。");
  Replace(tmp,FileName);
  File.WriteAllText(Index+".new",body);
  Replace(Index+".new",Index);
 }
 static void Replace(string src,string dst){
  if(File.Exists(dst))File.Replace(src,dst,null);else File.Move(src,dst);
 }
 public static void Backup(string home){
  string p=Path.Combine(home,"personal.qtvault"),b=p+".before-"+Current;
  if(File.Exists(p)&&!File.Exists(b)){File.Copy(p,b+".tmp",true);File.Move(b+".tmp",b);}
 }
 class Client:WebClient {
  protected override WebRequest GetWebRequest(Uri u){
   var r=base.GetWebRequest(u);r.Timeout=20000;return r;
  }
 }
 public static void Run(bool auto){
  const string title="钱途有量 · 软件更新";
  try{
   Directory.CreateDirectory(Dir);
   string off=Path.Combine(Dir,"disabled"),last=Path.Combine(Dir,"checked");
   if(auto&&(File.Exists(off)||File.GetLastWriteTimeUtc(last)>DateTime.UtcNow.AddDays(-1)))return;
   bool first;
   using(var m=new Mutex(true,@"Local\QiantuWinUpdater",out first)){
    if(!first){if(!auto)MessageBox.Show("正在检查或下载，请稍后再试。",title);return;}
    if(!auto){
     var choice=MessageBox.Show("当前版本 "+Current+"   ·   每天自动检查已"+(File.Exists(off)?"关闭":"开启")+"\n\n是   立即检查更新\n否   "+(File.Exists(off)?"开启":"关闭")+"每天自动检查\n取消   返回账本",title,MessageBoxButtons.YesNoCancel);
     if(choice==DialogResult.Cancel)return;
     if(choice==DialogResult.No){if(File.Exists(off))File.Delete(off);else File.WriteAllText(off,"off");return;}
    }
    ServicePointManager.SecurityProtocol=SecurityProtocolType.Tls12;
    using(var c=new Client()){
     string body=Encoding.ASCII.GetString(c.DownloadData(Feed+"?t="+DateTime.UtcNow.Ticks));
     var a=new Updates(body);
     File.WriteAllText(last,Current);
     if(new Version(a.VersionName)<=new Version(Current)){if(!auto)MessageBox.Show("当前已是最新版本 "+Current,title);return;}
     if(Target(Current)!=null){if(!auto)MessageBox.Show("新版已准备好，退出后重新打开即可。",title);return;}
     if(MessageBox.Show("发现新版 "+a.VersionName+"，约 "+(a.size/1048576+1)+" MB。现在下载吗？\n原账本留在本机，下次打开时使用新版。",title,MessageBoxButtons.YesNo)!=DialogResult.Yes)return;
     auto=false;
     string tmp=a.FileName+".part";
     using(var f=new Form{Text=title,StartPosition=FormStartPosition.CenterScreen,ClientSize=new Size(390,82),MaximizeBox=false}){
      var bar=new ProgressBar{Dock=DockStyle.Bottom,Height=25};
      var label=new Label{Dock=DockStyle.Top,Height=48,TextAlign=ContentAlignment.MiddleCenter,Text="正在下载，关闭窗口可取消"};
      f.Controls.Add(bar);f.Controls.Add(label);
      bool done=false;Exception error=null;
      c.DownloadProgressChanged+=(o,e)=>{bar.Value=Math.Max(0,Math.Min(100,e.ProgressPercentage));label.Text="下载中 "+bar.Value+"%   ·   关闭窗口可取消";};
      f.FormClosing+=(o,e)=>{if(!done){e.Cancel=true;c.CancelAsync();}};
      c.DownloadFileCompleted+=(o,e)=>{done=true;error=e.Cancelled?new OperationCanceledException():e.Error;f.Close();};
      f.Shown+=(o,e)=>{try{c.DownloadFileAsync(new Uri(a.Url),tmp);}catch(Exception ex){done=true;error=ex;f.Close();}};
      try{
       f.ShowDialog();
       if(error is OperationCanceledException)return;
       if(error!=null)throw error;
       a.Stage(tmp,body);
      }finally{if(File.Exists(tmp))File.Delete(tmp);}
     }
     MessageBox.Show("下载和校验完成。请正常退出，再双击原来的程序打开新版。",title);
    }
   }
  }catch(Exception e){if(!auto)MessageBox.Show("暂时无法更新，仍可使用当前版本。\n"+e.Message,title);}
 }
}
