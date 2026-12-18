import ctypes as c,sqlite3,os
from pathlib import Path
from ctypes import wintypes as wt
class Blob(c.Structure):
 _fields_=[('size',wt.DWORD),('buf',c.c_void_p)]
def crypt(data,lock):
 buf=c.create_string_buffer(data)
 src=Blob(len(data),c.addressof(buf));dst=Blob()
 fn=c.windll.crypt32.CryptProtectData if lock else c.windll.crypt32.CryptUnprotectData
 if not fn(c.byref(src),None,None,None,None,1,c.byref(dst)):
  raise RuntimeError('当前 Windows 用户无法解锁该账本或加密失败，未覆盖文件。')
 try:return c.string_at(dst.buf,dst.size)
 finally:c.windll.kernel32.LocalFree(c.c_void_p(dst.buf))
class Vault(sqlite3.Connection):
 def persist(self):
  blob=crypt(self.serialize(),True)
  tmp=self.path.with_suffix('.pending')
  with tmp.open('wb') as f:
   f.write(blob);f.flush();os.fsync(f.fileno())
  os.replace(tmp,self.path)
 def __exit__(self,*args):
  ret=super().__exit__(*args)
  if args[0] is None:
   try:self.persist()
   except Exception:
    if self.path.exists():self.deserialize(crypt(self.path.read_bytes(),False))
    raise
  return ret
def connect(path):
 path=Path(path)
 db=sqlite3.connect(':memory:',factory=Vault)
 db.path=path.with_suffix('.qtvault')
 if db.path.exists():
  db.deserialize(crypt(db.path.read_bytes(),False))
 elif path.exists():
  old=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)
  try:old.backup(db)
  finally:old.close()
 db.execute('PRAGMA temp_store=MEMORY')
 return db

