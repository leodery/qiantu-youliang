package cn.qiantu.pocket;

import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;
import android.widget.*;
import java.io.*;
import java.net.*;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.atomic.AtomicBoolean;
import org.json.*;

final class Updates {
  static final String REPO="leodery/qiantu-youliang";
  static final String RELEASE="https://github.com/"+REPO+"/releases/";
  static final String API="https://api.github.com/repos/"+REPO+"/releases/latest";
  static final long MAX=100L*1024*1024;
  static final AtomicBoolean busy=new AtomicBoolean();
  final Main app;
  final SharedPreferences pref;
  final String current;
  Updates(Main a){
    app=a;pref=a.getSharedPreferences("updates",0);
    try{current=a.getPackageManager().getPackageInfo(a.getPackageName(),0).versionName;}
    catch(Exception e){throw new IllegalStateException(e);}
  }
  void continueButton(LinearLayout l){
    String name=pref.getString("ready","");
    if(current.equals(pref.getString("for",""))&&name.matches("[a-f0-9]{64}[.]apk")&&new File(app.getCacheDir(),name).isFile())
      app.action(l,"继续安装已校验版本 "+pref.getString("readyVersion",""),false,this::install);
  }
  static int compare(String x,String y){
    String[] a=x.split("[.]"),b=y.split("[.]");
    for(int i=0;i<Math.max(a.length,b.length);i++){
      int c=Integer.compare(i<a.length?Integer.parseInt(a[i]):0,i<b.length?Integer.parseInt(b[i]):0);
      if(c!=0)return c;
    }
    return 0;
  }
  static final class Asset {
    final String version,url,hash;
    final long size;
    Asset(JSONObject a)throws Exception{
      String name=a.getString("name");
      version=name.substring("Qiantu-Android-".length(),name.length()-4);
      url=a.getString("browser_download_url");hash=a.getString("digest");size=a.getLong("size");
      if(!url.startsWith(RELEASE+"download/")||!url.endsWith("/"+name)||!hash.matches("sha256:[0-9a-f]{64}")||size<=0||size>MAX)throw new IOException();
    }
  }
  static Asset latest()throws Exception{
    ByteArrayOutputStream buf=new ByteArrayOutputStream();
    fetch(API,buf,1048576,null,null);
    JSONArray items=new JSONObject(buf.toString("UTF-8")).getJSONArray("assets");
    Asset best=null;
    for(int i=0;i<items.length();i++){
      JSONObject o=items.getJSONObject(i);
      if(!o.optString("name").matches("Qiantu-Android-[0-9]+([.][0-9]+){1,3}[.]apk"))continue;
      Asset a=new Asset(o);
      if(best==null||compare(a.version,best.version)>0)best=a;
    }
    if(best==null)throw new IOException();
    return best;
  }
  static void fetch(String address,OutputStream out,long limit,AtomicBoolean cancel,java.util.function.IntConsumer progress)throws Exception{
    URL url=new URL(address);
    for(int i=0;i<5;i++){
      String host=url.getHost();
      if(!url.getProtocol().equals("https")||!(host.equals("leodery.github.io")||host.equals("github.com")||host.equals("api.github.com")||host.endsWith(".githubusercontent.com")))throw new IOException();
      HttpURLConnection h=(HttpURLConnection)url.openConnection();
      try{
        h.setConnectTimeout(12000);h.setReadTimeout(progress==null?15000:60000);h.setUseCaches(false);h.setInstanceFollowRedirects(false);
        h.setRequestProperty("User-Agent","Qiantu-Android");
        int status=h.getResponseCode();
        if(status>=300&&status<400){url=new URL(url,h.getHeaderField("Location"));continue;}
        if(status!=200)throw new IOException();
        try(InputStream in=h.getInputStream()){
          byte[] bytes=new byte[32768];long total=0;int n,prev=-1;
          while((n=in.read(bytes))!=-1){
            if(cancel!=null&&cancel.get())throw new InterruptedIOException();
            if((total+=n)>limit)throw new IOException();
            out.write(bytes,0,n);
            int pc=(int)(total*100/limit);
            if(progress!=null&&pc!=prev){progress.accept(pc);prev=pc;}
          }
        }
        return;
      }finally{h.disconnect();}
    }
    throw new IOException();
  }
  static void parts(String address,OutputStream out,long size,AtomicBoolean cancel,java.util.function.IntConsumer progress)throws Exception{
    // Only commit a complete range. Keep the verified prefix on transient errors.
    for(long off=0;off<size;){
      int count=(int)Math.min(32768,size-off);
      byte[] data=new byte[count];
      for(int attempt=0;;attempt++){
        if(cancel.get())throw new InterruptedIOException();
        HttpURLConnection h=(HttpURLConnection)new URL(address).openConnection();
        try{
          h.setInstanceFollowRedirects(false);
          h.setConnectTimeout(8000);h.setReadTimeout(12000);h.setUseCaches(false);
          h.setRequestProperty("Accept-Encoding","identity");
          String range=off+"-"+(off+count-1);
          h.setRequestProperty("Range","bytes="+range);
          if(h.getResponseCode()!=206||!("bytes "+range+"/"+size).equals(h.getHeaderField("Content-Range")))throw new IOException();
          try(DataInputStream in=new DataInputStream(h.getInputStream())){in.readFully(data);}
          break;
        }catch(IOException e){
          if(attempt>=2||cancel.get())throw e;
        }finally{h.disconnect();}
      }
      out.write(data);off+=count;progress.accept((int)(100*off/size));
    }
  }
  boolean alive(){return !app.isFinishing()&&!app.isDestroyed();}
  void settings(){
    LinearLayout l=app.sheet("软件更新");
    app.txt(l,"钱途有量  "+current,20,app.ink);
    CheckBox auto=new CheckBox(app);auto.setText("打开应用时自动检查更新");auto.setChecked(pref.getBoolean("auto",true));l.addView(auto);
    auto.setOnCheckedChangeListener((v,on)->pref.edit().putBoolean("auto",on).apply());
    app.txt(l,"每天最多自动检查一次，只向 GitHub 查询公开版本，不发送账单。下载前会先询问你。",14,app.muted);
    app.action(l,"立即检查更新",true,()->check(true));
    continueButton(l);
    app.txt(l,"请直接覆盖安装，切勿卸载或清除数据。重要账单建议提前导出。",14,app.muted);
  }
  void check(boolean manual){
    long now=System.currentTimeMillis(),age=now-pref.getLong("last",0);
    if(!manual&&(!pref.getBoolean("auto",true)||(age>=0&&age<86400000L)))return;
    if(!busy.compareAndSet(false,true)){if(manual)app.toast("正在检查或下载，请稍候");return;}
    if(manual)app.toast("正在检查更新…");
    pref.edit().putLong("last",now).apply();
    new Thread(()->{
      Asset result=null;
      try{result=latest();}catch(Exception ignored){}
      final Asset a=result;
      busy.set(false);
      app.runOnUiThread(()->{
        if(!alive()||(!manual&&(!pref.getBoolean("auto",true))))return;
        if(a==null){if(manual)app.toast("无法取得版本信息，请稍后重试。离线记账不受影响。");return;}
        if(compare(a.version,current)<=0){if(manual)app.toast("当前已是最新版本 "+current);return;}
        new AlertDialog.Builder(app).setTitle("发现新版本 "+a.version)
          .setMessage("当前版本 "+current+"  ·  下载约 "+String.format(Locale.CHINA,"%.1f",a.size/1048576.0)+" MB\n\n下载后校验签名并打开系统安装界面。覆盖安装保留账本，请勿卸载。")
          .setNegativeButton("稍后",null).setPositiveButton("下载更新",(d,i)->download(a)).show();
      });
    },"version-check").start();
  }
  static android.content.pm.Signature[] signatures(PackageInfo info){
    if(Build.VERSION.SDK_INT>=28)return info.signingInfo.getApkContentsSigners();
    return info.signatures;
  }
  void verify(File f,Asset a)throws Exception{
    if(f.length()!=a.size)throw new IOException();
    MessageDigest md=MessageDigest.getInstance("SHA-256");
    try(InputStream in=new FileInputStream(f)){byte[] b=new byte[32768];int n;while((n=in.read(b))!=-1)md.update(b,0,n);}
    StringBuilder hash=new StringBuilder("sha256:");
    for(byte b:md.digest())hash.append(String.format(Locale.ROOT,"%02x",b&255));
    if(!hash.toString().equals(a.hash))throw new SecurityException();
    PackageManager pm=app.getPackageManager();
    int flags=Build.VERSION.SDK_INT>=28?PackageManager.GET_SIGNING_CERTIFICATES:PackageManager.GET_SIGNATURES;
    PackageInfo remote=pm.getPackageArchiveInfo(f.getAbsolutePath(),flags),local=pm.getPackageInfo(app.getPackageName(),flags);
    if(remote==null||!app.getPackageName().equals(remote.packageName)||!a.version.equals(remote.versionName)
        ||compare(a.version,current)<=0||remote.versionCode<=local.versionCode
        ||signatures(local)==null||signatures(local).length!=1||!Arrays.equals(signatures(local),signatures(remote)))throw new SecurityException();
  }
  void download(Asset a){
    if(!busy.compareAndSet(false,true)){app.toast("已有下载任务");return;}
    AtomicBoolean cancel=new AtomicBoolean();
    ProgressDialog pd=new ProgressDialog(app);pd.setProgressStyle(ProgressDialog.STYLE_HORIZONTAL);
    pd.setTitle("下载并校验 "+a.version);pd.setMax(100);pd.setCancelable(false);
    pd.setButton(DialogInterface.BUTTON_NEGATIVE,"取消",(d,i)->cancel.set(true));pd.show();
    new Thread(()->{
      File tmp=new File(app.getCacheDir(),"update.part"),dest=new File(app.getCacheDir(),a.hash.substring(7)+".apk");
      String error="下载未完成，请检查网络后重试";
      boolean ok=false;
      try{
        String mirror="https://leodery.github.io/qiantu-youliang/Qiantu-Android-"+a.version+".apk";
        for(String address:new String[]{mirror,a.url}){
          if(cancel.get())return;
          try(OutputStream out=new FileOutputStream(tmp)){
            java.util.function.IntConsumer progress=n->app.runOnUiThread(()->{if(alive())pd.setProgress(n);});
            if(address.equals(mirror))parts(address,out,a.size,cancel,progress);
            else fetch(address,out,a.size,cancel,progress);
            if(tmp.length()!=a.size)throw new IOException();
            break;
          }catch(IOException e){
            if(cancel.get()||address.equals(a.url))throw e;
            app.runOnUiThread(()->{if(alive())pd.setTitle("正在切换下载线路");});
          }
        }
        error="安装包校验未通过，已停止安装";
        verify(tmp,a);
        if(!cancel.get()&&tmp.renameTo(dest))ok=true;
      }catch(Exception ignored){}finally{tmp.delete();busy.set(false);}
      final String problem=ok?null:error;
      app.runOnUiThread(()->{
        if(!alive())return;
        pd.dismiss();if(cancel.get())return;
        if(problem!=null){app.toast(problem);return;}
        pref.edit().putString("ready",dest.getName()).putString("for",current).putString("readyVersion",a.version).apply();
        install();
      });
    },"apk-download").start();
  }
  void install(){
    String name=pref.getString("ready","");
    if(!name.matches("[a-f0-9]{64}[.]apk")||!current.equals(pref.getString("for",""))||!new File(app.getCacheDir(),name).isFile()){
      app.toast("安装包已失效，请重新检查更新");return;
    }
    if(!app.getPackageManager().canRequestPackageInstalls()){
      new AlertDialog.Builder(app).setTitle("允许安装这次更新")
        .setMessage("请在系统设置中允许「钱途有量」安装应用，然后返回继续。完成后可关闭此权限。")
        .setNegativeButton("取消",null).setPositiveButton("打开设置",(d,i)->{
          try{app.startActivityForResult(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,Uri.parse("package:"+app.getPackageName())),810);}
          catch(Exception e){app.toast("请在系统设置中查看安装权限");}
        }).show();return;
    }
    Uri uri=Uri.parse("content://"+app.getPackageName()+".updates/"+name);
    try{app.startActivity(new Intent(Intent.ACTION_VIEW).setDataAndType(uri,"application/vnd.android.package-archive").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION));}
    catch(Exception e){app.toast("无法打开系统安装器，请检查安装权限");}
  }
}
