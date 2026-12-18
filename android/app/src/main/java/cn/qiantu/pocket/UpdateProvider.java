package cn.qiantu.pocket;
import android.content.*;
import android.database.*;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;
import java.io.*;
public final class UpdateProvider extends ContentProvider {
  public boolean onCreate(){return true;}
  public String getType(Uri u){return "application/vnd.android.package-archive";}
  private File apk(Uri u){
    String name=u.getLastPathSegment();
    if(name==null||!name.matches("[a-f0-9]{64}[.]apk")||!name.equals(getContext().getSharedPreferences("updates",0).getString("ready","")))throw new SecurityException();
    return new File(getContext().getCacheDir(),name);
  }
  public ParcelFileDescriptor openFile(Uri u,String mode)throws FileNotFoundException{
    if(!"r".equals(mode))throw new SecurityException();
    return ParcelFileDescriptor.open(apk(u),ParcelFileDescriptor.MODE_READ_ONLY);
  }
  public Cursor query(Uri u,String[] cols,String selection,String[] args,String order){
    File f=apk(u);
    if(cols==null)cols=new String[]{OpenableColumns.DISPLAY_NAME,OpenableColumns.SIZE};
    MatrixCursor c=new MatrixCursor(cols);MatrixCursor.RowBuilder row=c.newRow();
    for(String col:cols)row.add(OpenableColumns.SIZE.equals(col)?Long.valueOf(f.length()):OpenableColumns.DISPLAY_NAME.equals(col)?"Qiantu.apk":null);
    return c;
  }
  public Uri insert(Uri u,ContentValues v){throw new UnsupportedOperationException();}
  public int update(Uri u,ContentValues v,String s,String[] a){throw new UnsupportedOperationException();}
  public int delete(Uri u,String s,String[] a){throw new UnsupportedOperationException();}
}
