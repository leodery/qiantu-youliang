import os,sys,csv,uuid,ctypes,traceback
from pathlib import Path
from datetime import date
from decimal import Decimal
rt=Path(sys.executable).parent
for k in ('tcl','tk'):os.environ[k.upper()+'_LIBRARY']=str(rt/'tcl'/(k+'8.6'))
import tkinter as tk
from tkinter import ttk,filedialog,messagebox as msg,simpledialog as ask
def offline(event,args):
 if event in ('socket.connect','socket.bind','socket.getaddrinfo','socket.sendto','urllib.Request'):
  raise PermissionError('本地模式不允许网络连接')
sys.addaudithook(offline)
import ledger as L
home=Path(os.environ['QT_DATA_HOME'])
base=Path(__file__).parent
ctypes.windll.user32.SetProcessDPIAware()
w=tk.Tk();w.tk.call('tk','scaling',min(1.55,float(w.tk.call('tk','scaling'))));w.title('钱途有量  ·  个人消费管理 · 个人版 1.8');w.geometry('1180x760');w.minsize(1080,660)
w.state('zoomed')
green='#106451';ink='#183b34';bg='#f3f8f6'
w.configure(bg=bg)
w.option_add('*Font','{Microsoft YaHei UI} 10')
style=ttk.Style();style.theme_use('clam')
style.configure('TCombobox',padding=6,arrowsize=13,bordercolor='#cadfd6',lightcolor='#cadfd6',darkcolor='#cadfd6',arrowcolor=green)
style.map('TCombobox',fieldbackground=[('readonly','white')],foreground=[('readonly',ink)])
style.configure('TEntry',padding=6,fieldbackground='white',bordercolor='#cadfd6',lightcolor='#cadfd6',darkcolor='#cadfd6')
for sideName in ['Vertical','Horizontal']:style.configure(sideName+'.TScrollbar',background='#cedfd8',troughcolor=bg,borderwidth=0,arrowsize=11)

style.configure('Treeview',rowheight=37,font=('Microsoft YaHei UI',10),background='white',foreground=ink,borderwidth=0)
style.configure('Treeview.Heading',background='#e0efe9',foreground=ink,padding=9,font=('Microsoft YaHei UI',10,'bold'))
style.configure('Treeview.Heading',borderwidth=0,relief='flat')
style.map('Treeview',background=[('selected','#bee6da')],foreground=[('selected',ink)])
def bar(parent=None,color=bg):
 if parent is None:parent=ledgerpane
 f=tk.Frame(parent,bg=color);f.pack(fill='x',padx=20,pady=5);return f
def label(p,t,size=10,bold=False):
 b=tk.Label(p,text=t,fg=ink,bg=p['bg'],font=('Microsoft YaHei UI',size,'bold' if bold else 'normal'));b.pack(side='left',padx=6,pady=4);return b
def btn(p,t,fun,strong=False):
 b=tk.Button(p,text=t,command=fun,relief='flat',bg=green if strong else '#dcece6',fg='white' if strong else ink,padx=13,pady=6,cursor='hand2');b.pack(side='left',padx=4);return b
def combo(p,v,items,n=9):
 c=ttk.Combobox(p,textvariable=v,values=items,state='readonly',width=n);c.pack(side='left',padx=4);return c
def check(p,t,v):tk.Checkbutton(p,text=t,variable=v,bg=bg,fg=ink).pack(side='left',padx=5)
def warn(t):msg.showinfo('钱途有量',t,parent=w)
def err(e,v,t):msg.showerror('操作未完成',str(v),parent=w)
w.report_callback_exception=err
book=tk.StringVar(value='个人账本');month=tk.StringVar();cat=tk.StringVar(value='餐饮');link=tk.BooleanVar(value=True);remember=tk.BooleanVar()
rows=[];selected=set();pending=False;future={};db=None;lastbook='个人账本'
def abandon():
 return not pending or msg.askyesno('离开预览','尚未保存，放弃本批修改？')
def switch(*args):
 global db,lastbook
 if not abandon():book.set(lastbook);return
 
 try:newdb=L.connect(home/'personal.sqlite3')
 except Exception:
  book.set(lastbook);raise
 if db:db.close()
 lastbook=book.get();db=newdb
 month.set('');history();remember.set(False);navigate('账单管理')
def history(*args):
 global rows,pending
 pending=False;selected.clear();future.clear()
 months=[r[0] for r in db.execute("select distinct substr(day,1,7) from entries order by 1 desc")]
 mc['values']=months
 if month.get() not in months:month.set(months[0] if months else date.today().isoformat()[:7])
 rows=[dict(r,reason='已入账') for r in db.execute('select * from entries where day like ? order by day desc,rowid desc',(month.get()+'%',))]
 linked=aa.links(db)
 for r in rows:
  if r['id'] in linked:
   item=linked[r['id']]
   if r['kind']=='income':r.update(category='AA 回款',reason='不计收入 · '+item['memo'])
   else:r['reason']=f"自付 ¥{(r['cents']-item['off'])/100:.2f} · {item['memo']}"
 render()
def group(r):
 name=L.merchant_key(r['merchant'])
 return name if r['kind']=='expense' and name not in ('','/','-','—','未知','未知商户','银行流水','其他') else ''
def peers(i):
 name=group(rows[i])
 return {j for j,r in enumerate(rows) if name==group(r)} if name and link.get() else {i}
def toggle(i):
 if rows[i]['kind']!='expense':return warn('仅消费支出参与同名联动。')
 ids=peers(i)
 if i in selected:selected.difference_update(ids)
 else:selected.update(ids)
 for j in ids:paint(j)
 stats()
def apply(target=None,ids=None):
 ids=set(selected if ids is None else ids);target=target or cat.get()
 if not ids:return warn('请先勾选消费。也可双击类别直接修改。')
 if target not in L.CATEGORIES:raise ValueError('请选择消费类别')
 if not pending and not msg.askyesno('修改已保存账单',f'将本月选中的 {len(ids)} 笔消费改为「{target}」？'):return
 changes={group(rows[j]):target for j in ids if group(rows[j]) and remember.get()}
 if not pending:
  with db:
   db.executemany("update entries set category=? where id=? and kind='expense'",[(target,rows[j]['id']) for j in ids])
   db.executemany('insert or replace into rules values (?,?)',changes.items())
 else:future.update(changes)
 selected.difference_update(ids)
 for j in ids:
  rows[j].update(category=target,reason='同名联动' if len(ids)>1 else '手动修改');paint(j)
 stats(f'已修改 {len(ids)} 笔 · {target}')
def paint(i):
 r=rows[i];kind={'expense':'消费','refund':'退款跳过','duplicate':'重复跳过','income':'收入','transfer':'转出','excluded':'不入账','review':'待核对'}.get(r['kind'],'')
 values=('☑' if i in selected else '☐' if r['kind']=='expense' else '',r['day'],r['merchant'],f"{r['cents']/100:,.2f}",r['category'] or '—',kind,r['note'],r['reason'])
 kw=dict(values=values,tags=('on' if i in selected else 'odd' if i%2 else 'even',))
 if grid.exists(str(i)):grid.item(str(i),**kw)
 else:grid.insert('','end',iid=str(i),**kw)
def stats(note=''):
 total=sum(r['cents'] for r in rows if r['kind']=='expense')
 if not pending:
  gross,off,back,cats=aa.money(db,month.get());total=gross-off
 hero.itemconfigure('heading',text=('导入预览' if pending else '账单管理')+f'    ¥ {total/100:,.2f}');hero.itemconfigure('meta',text=book.get()+'    /    '+('本批消费' if pending else (month.get() or '尚无记录')+f'   自付支出    收入 ¥{sum(cats.values())/100:.2f}    AA 收回 ¥{back/100:.2f}'))
 status.config(text=f'{len(rows)} 条记录    已勾选 {len(selected)} 笔    '+note)
def render():
 grid.delete(*grid.get_children())
 if rows:empty.place_forget()
 else:empty.place(relx=.5,rely=.46,anchor='center')
 for i in range(len(rows)):paint(i)
 mc.config(state='disabled' if pending else 'readonly')
 savebtn.config(text='确认保存' if pending else '＋  记一笔',command=save if pending else manual)
 stats('勾选仅用于改类别，确认保存会导入全部有效流水。' if pending else '点击左侧方框，或双击类别。' if rows else '点击「导入账单」选择文件，或点「随手记一笔」。')
def click(e):
 i=grid.identify_row(e.y);col=grid.identify_column(e.x)
 if i and col=='#1':toggle(int(i));return 'break'
def double(e):
 i=grid.identify_row(e.y)
 if not i or grid.identify_column(e.x)!='#5':return
 i=int(i)
 if rows[i]['kind']=='income':return income(i)
 if pending and rows[i]['kind']=='transfer':
  menu=tk.Menu(w,tearoff=False)
  def convert(c):
   rows[i]['category']=c
   if rows[i]['kind']=='transfer':rows[i]['kind']='expense'
   paint(i);stats()
  for c in L.INCOME_CATEGORIES if rows[i]['kind']=='income' else L.CATEGORIES:menu.add_command(label=c,command=lambda x=c:convert(x))
  menu.tk_popup(e.x_root,e.y_root);return
 if rows[i]['kind']!='expense':return
 menu=tk.Menu(w,tearoff=False)
 for c in L.CATEGORIES:menu.add_command(label=c+'   ·   '+str(len(peers(i)))+' 笔',command=lambda x=c:apply(x,peers(i)))
 menu.tk_popup(e.x_root,e.y_root)
def load(path=None):
 global rows,pending
 if not abandon():return
 path=path or filedialog.askopenfilename(filetypes=[('账单','*.csv *.xlsx *.pdf')])
 if not path:return
 path=Path(path)
 if path.suffix.lower()=='.pdf' and msg.askyesno('银行流水','需要按银行流水方式核对交易金额和余额吗？'):
  import bank_pdf,pandas as pd
  items,skip=bank_pdf.extract(path.read_bytes())
  if not items:raise ValueError('未识别文字流水，请使用带文字层的 PDF。')
  if skip:warn(f'{skip} 行未识别，请核对原件。')
  return bank(pd.DataFrame(items).assign(选入=False,商户='',摘要='',用途类型='待核对'))
 raw=path.read_bytes()
 rules=dict(db.execute('select * from rules'))
 seen=[r[0] for r in db.execute('select id from entries union select imported_id from reconciled')]
 def parse(data,name):return L.preview(data,rules,seen,name)
 if path.suffix.lower()=='.csv':
  import banknative
  frame=banknative.read_review(raw)
 else:frame=None
 if frame is not None:
  return bank(frame)
 try:data,errors=parse(raw,path.name)
 except ValueError:
  if path.suffix.lower()!='.pdf':raise
  import bank_pdf,pandas as pd
  data,skip=bank_pdf.extract(raw)
  if not data:raise ValueError('未找到文字流水，请使用带文字层的 PDF。')
  if skip:warn(f'{skip} 行未识别，请检查原件。')
  return bank(pd.DataFrame(data).assign(选入=False,商户='',摘要='',用途类型='待核对'))
 if errors:raise ValueError('\n'.join(errors[:5]))
 preview(data)
def preview(data):
 global pending,rows
 if not data:return warn('没有可导入的交易。')
 if all(r['kind']=='duplicate' for r in data) and '--smoke' not in sys.argv:return warn('全部交易均已记录，无需重复导入。')
 rows=data;pending=True;selected.clear();future.clear();render()
def bank(frame):
 import banknative,bank_pdf
 if msg.askyesno('银行流水核对','确认原文是 D 支出、C 收入，后面依次为交易额和余额？\n确认后只补齐符合此格式的空项。'):
  frame=banknative.fill(frame,frame.index==frame.index,'按 D/C 填空','')
 dialog=tk.Toplevel(w);dialog.title('银行核对 · 点击行切换选入，双击修改');dialog.geometry('1000x580');dialog.grab_set()
 top=bar(dialog)
 lst=tk.Listbox(dialog,selectmode='multiple',exportselection=False,font=('Microsoft YaHei UI',11))
 sb=ttk.Scrollbar(dialog,command=lst.yview);sb.pack(side='right',fill='y');lst.config(yscrollcommand=sb.set);lst.pack(fill='both',expand=True)
 def line(i):
  r=frame.loc[i];return '    '.join(str(r[k]) for k in ('交易日期','收支方向','金额（元）','商户','用途类型','原文'))
 for i in frame.index:
  lst.insert('end',line(i))
  if frame.at[i,'选入']:lst.selection_set(i)
 def edit(e):
  i=lst.nearest(e.y)
  for k in ('交易日期','收支方向','金额（元）','商户','用途类型'):
   v=ask.askstring('核对流水',k+'  （用途可填消费、转账、退款、还款）',initialvalue=str(frame.at[i,k]),parent=dialog)
   if v is None:break
   frame.at[i,k]=float(v) if k=='金额（元）' else v
  lst.delete(i);lst.insert(i,line(i));lst.selection_set(i)
 lst.bind('<Double-1>',edit)
 def done():
  frame['选入']=frame.index.isin(lst.curselection())
  data,errors=L.preview(bank_pdf.prepare(frame),dict(db.execute('select * from rules')),[r[0] for r in db.execute('select id from entries union select imported_id from reconciled')],'bank.csv')
  if errors:raise ValueError(str(errors[:3]))
  dialog.destroy();preview(data)
 btn(top,'预览选中流水',done,True);btn(top,'全选',lambda:lst.selection_set(0,'end'))
 def download():
  path=filedialog.asksaveasfilename(parent=dialog,initialfile='银行流水核对表.csv')
  if path:
   frame['选入']=frame.index.isin(lst.curselection())
   frame.to_csv(path,index=False,encoding='utf-8-sig')
 btn(top,'导出核对表',download);btn(top,'清空选择',lambda:lst.selection_clear(0,'end'))
 def uniform():
  ids=list(lst.curselection())
  if not ids:return
  v=ask.askstring('选中流水','填入商户名，或输入 支出/消费、收入/退款、收入/转账、支出/转账、支出/还款',parent=dialog)
  if not v:return
  for i in ids:
   if v in ('支出/消费','收入/退款','收入/转账','支出/转账','支出/还款'):frame.at[i,'收支方向'],frame.at[i,'用途类型']=v.split('/')
   else:frame.at[i,'商户']=v
   lst.delete(i);lst.insert(i,line(i));lst.selection_set(i)
 btn(top,'批量填写',uniform)
def save():
 valid=[r for r in rows if r['kind'] in ('expense','income','transfer')]
 if selected:return warn('请先应用分类或清空勾选。')
 if not valid:return warn('没有新增流水。')
 missing=sum(r['kind']=='expense' and r['category'] not in L.CATEGORIES for r in valid)
 existing=set(map(tuple,db.execute('select day,cents from entries')))
 possible=sum((r['day'],r['cents']) in existing for r in valid)
 if not msg.askyesno('保存至'+book.get(),f'新增 {len(valid)} 笔，跳过 {len(rows)-len(valid)} 笔。\n{missing} 笔未分类消费归入其他。已有同日同额 {possible} 笔，请核实没有跨平台重复。确定保存？'):return
 for r in valid:
  if r['kind']=='expense' and r['category'] not in L.CATEGORIES:r['category']='其他'
 matches=L.manual_matches(db,valid);merges={};used=set()
 for row in valid:
  for old in matches.get(row['id'],[]):
   if old['id'] in used:continue
   ans=msg.askyesnocancel('可能已手动记过',f"{row['day']}  {row['merchant']}  ¥{row['cents']/100:.2f}\n手动记录：{old['category']}  {old['note']}\n同一笔吗？是：保留手动记录。否：另记一笔。")
   if ans is None:return
   if ans:merges[row['id']]=old['id'];used.add(old['id']);break
 with db:
  db.executemany('INSERT INTO reconciled VALUES (?,?)',merges.items())
  L.save(db,[r for r in valid if r['id'] not in merges],future)
 month.set(max(r['day'][:7] for r in valid));history()

def manual():
 if not abandon():return
 name=ask.askstring('记一笔','收款方')
 if not name:return
 day=ask.askstring('记一笔','日期',initialvalue=date.today().isoformat())
 if not day:return
 day=date.fromisoformat(day).isoformat()
 money=ask.askstring('记一笔','金额（元） · 当前类别为'+cat.get())
 if not money:return
 value=Decimal(money)*100
 if not 0<value<=10**10 or value!=int(value):raise ValueError('请输入正数，最多两位小数')
 L.save(db,[dict(id='manual:'+uuid.uuid4().hex,merchant=name,day=day,cents=int(value),category=cat.get(),kind='expense',original='',note='手动记录')],{})
 month.set(day[:7]);history()
def export():
 path=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')])
 if path:
  with open(path,'w',encoding='utf-8-sig',newline='') as f:
   wr=csv.writer(f);wr.writerow(['日期','收款方','金额','类别','状态','备注','依据'])
   for i in range(len(rows)):wr.writerow(["'"+str(v) if str(v).lstrip().startswith(('=','+','-','@')) else v for v in grid.item(str(i),'values')[1:]])
def summary():
 data=L.totals(L.effective(db),month.get());prev=L.totals(L.effective(db),L.previous_months(month.get())[-1])
 win=tk.Toplevel(w);win.title('月度消费分析')
 canvas=tk.Canvas(win,width=720,height=480,bg='white');canvas.pack()
 def text(x,y,t):canvas.create_text(x,y,text=t,anchor='w',fill=ink,font=('Microsoft YaHei UI',12))
 text(26,40,month.get()+f'   支出 ¥{sum(data.values())/100:,.2f}     比上月 {(sum(data.values())-sum(prev.values()))/100:+,.2f} 元')
 text(580,85,'比上月')
 for i,(k,v) in enumerate(sorted(data.items(),key=lambda x:-x[1])):
  y=122+i*49;text(26,y,k);canvas.create_rectangle(100,y-9,100+340*v/max(1,max(data.values())),y+9,fill=green,outline='')
  text(455,y,f'¥{v/100:.2f}');text(580,y,f'{(v-prev[k])/100:+.2f}')
def forecast():
 data=L.effective(db)
 if not data:return warn('请先保存消费账单。')
 import pandas as pd,weekly_forecast as wf
 df=pd.DataFrame(data).rename(columns={'day':'日期','cents':'金额分'})
 weeks,result,fut=wf.forecast(df,date.fromisoformat(data[0]['day']),date.fromisoformat(data[-1]['day']))
 if not fut:return warn('至少需要四个完整周。')
 if len(weeks)>=17:
  from fitnative import fit_models
  result,fut=fit_models(tuple(result.attrs['weekly_totals']),result,fut)
 warn(f'按首末消费日期间的 {len(weeks)} 个完整周估算，缺记录周按零计算。请确认账单连续完整。\n最后完整周之后一周的支出预测\n'+'\n'.join(f'{k}    ¥{v:.2f}' for k,v in fut.items()))
def clear():
 selected.clear();render()
def foodagain():
 if pending:return warn('请先保存当前批次。')
 rules=dict(db.execute('select * from rules'))
 found=[]
 for i,r in enumerate(rows):
  if r['kind']=='expense' and r['category']=='其他' and L.classify(r['merchant'],r['note'],rules)[0]=='餐饮':found.append(i)
 if not found:return warn('本月“其他”里没有匹配餐饮词库的消费。')
 link.set(False);clear();selected.update(found);cat.set('餐饮')
 for i in found:paint(i)
 grid.see(str(found[0]));stats('已选中疑似餐饮，核对后点应用。')
def togglelink():
 if link.get():
  for i in tuple(selected):selected.update(peers(i))
  render()
import split11 as aa
def popup11(title):
 d=tk.Toplevel(w);d.title(book.get()+'   /   '+title);d.config(bg=bg,padx=18,pady=15);d.transient(w);d.grab_set()
 return d
def income(i=None):
 if pending and i is None:return warn('请先保存本批账单。')
 r=rows[i] if i is not None else {}
 if r and r['id'] in aa.links(db):return warn('请先在 AA 结算中撤销关联。')
 d=popup11('收入分类' if r else '新增收入')
 def field(t,v=''):
  tk.Label(d,text=t,bg=bg,fg=ink).pack(anchor='w',pady=4)
  e=ttk.Entry(d,width=38);e.insert(0,v);e.pack(fill='x');return e
 if not r:
  day=field('日期',date.today().isoformat());amt=field('收入金额（元）');who=field('付款方（选填）');note=field('说明（选填）')
 else:tk.Label(d,text=f"{r['day']}   {r['merchant'][:20]}   ¥{r['cents']/100:.2f}",bg=bg).pack()
 tk.Label(d,text='收入类别   /   下拉选择或直接输入新类别',bg=bg,fg=green).pack(anchor='w',pady=8)
 opts=list(dict.fromkeys([*L.INCOME_CATEGORIES,*[x[0] for x in db.execute("select distinct category from entries where kind='income'") if x[0]]]))
 e=ttk.Combobox(d,values=opts,width=36);e.set(r.get('category','生活费'));e.pack(fill='x');e.focus_set();e.selection_range(0,'end')
 tk.Label(d,text='AA 回款不计收入，关联垫付后才抵扣支出。',bg=bg,fg=ink).pack(pady=6)
 def commit():
  c=e.get().strip()
  if not 1<=len(c)<=24:return msg.showwarning('类别','请输入 1 至 24 个字',parent=d)
  if not r:
   try:
    dt=date.fromisoformat(day.get().strip()).isoformat();v=Decimal(amt.get().strip())*100
    if not 0<v<=10**10 or v!=int(v):raise ValueError
   except Exception:return msg.showwarning('请核对','日期格式为 2026-11-13，金额为正数，最多两位小数。',parent=d)
   L.save(db,[dict(id='manual:'+uuid.uuid4().hex,day=dt,merchant=who.get().strip() or '手动收入',cents=int(v),note=note.get().strip(),category=c,kind='income',original='')],{})
   month.set(dt[:7]);history()
  else:
   if not pending:
    with db:db.execute('update entries set category=? where id=?',(c,r['id']))
   r.update(category=c,reason='手动分类');paint(i);stats()
  d.destroy()
 ttk.Button(d,text='应用到预览' if pending else '保存',command=commit).pack(fill='x',pady=8)
def settlement():
 if pending:return warn('请先确认保存，再关联 AA 回款。')
 d=popup11('AA 结算');alltime=tk.BooleanVar(value=False)
 tk.Label(d,text='左边选自己垫付的消费，右边选朋友还的钱。单击多选，再点取消。',bg=bg,fg=green).pack(anchor='w')
 tk.Checkbutton(d,text=month.get()+'   /   显示所有月份',variable=alltime,bg=bg,command=lambda:refresh()).pack(anchor='w')
 holder=tk.Frame(d,bg=bg);holder.pack(fill='both',expand=True)
 boxes=[];data=[[],[]];groups={}
 for title in ('垫付消费','收到的回款'):
  f=tk.Frame(holder,bg=bg);f.pack(side='left',padx=4,expand=True,fill='both')
  tk.Label(f,text=title,bg=bg,fg=ink).pack(anchor='w')
  b=tk.Listbox(f,width=43,height=12,selectmode='multiple',exportselection=False,selectbackground=green,bd=0)
  sc=ttk.Scrollbar(f,command=b.yview);sc.pack(side='right',fill='y');b.config(yscrollcommand=sc.set);b.pack(fill='both',expand=True);boxes.append(b)
  b.bind('<<ListboxSelect>>',lambda e:calc())
 info=tk.Label(d,bg=bg,fg=green);info.pack(pady=9)
 memo=ttk.Entry(d);tk.Label(d,text='聚餐或活动名称（选填）',bg=bg).pack(anchor='w');memo.pack(fill='x')
 def calc():
  picked=[[rs[j] for j in b.curselection()] for rs,b in zip(data,boxes)]
  a,c=[sum(r['cents'] for r in rs) for rs in picked]
  info.config(text=f'垫付 {a/100:.2f} 元     收回 {c/100:.2f} 元     自付 {(a-c)/100:.2f} 元')
  return [r['id'] for rs in picked for r in rs]
 def commit():
  try:aa.settle(db,calc(),memo.get().strip())
  except ValueError as ex:return msg.showwarning('请核对',str(ex),parent=d)
  history();memo.delete(0,'end');refresh()
 ttk.Button(d,text='确认关联   ·   按付款比例抵扣原消费，保留原流水',command=commit).pack(fill='x',pady=10)
 past=ttk.Combobox(d,state='readonly',width=65);past.pack(side='left',fill='x',expand=True)
 def undo():
  if past.current()>=0 and msg.askyesno('撤销结算','恢复整组原始金额和分类？',parent=d):
   aa.undo(db,list(groups)[past.current()]);history();refresh()
 ttk.Button(d,text='撤销所选结算',command=undo).pack(side='right')
 def refresh():
  groups.clear();l=aa.links(db)
  for rs,b in zip(data,boxes):rs.clear();b.delete(0,'end')
  for r in db.execute("select * from entries where kind in ('expense','income') order by day desc,rowid desc"):
   if r['id'] in l:
    x=l[r['id']];g=x['g'];groups.setdefault(g,[r['day'],x['memo'],0]);groups[g][2]+=x['off'];continue
   if not alltime.get() and not r['day'].startswith(month.get()):continue
   k=int(r['kind']=='income');data[k].append(r);boxes[k].insert('end',f"{r['day']}   ¥{r['cents']/100:.2f}   {r['merchant'][:13]}   {r['category']}")
  past['values']=[f"{day}   {t or 'AA 结算'}   收回 {v/100:.2f} 元   · {g[:6]}" for g,(day,t,v) in groups.items()]
  if groups:past.current(0)
  else:past.set('')
  calc()
 refresh()


import deskui as ui
pages=['账单管理', '消费总览', '每月花了多少', '比上月多花在哪', '支出估算准不准', '下月怎么花', '我的消费画像', '预算推演', '随手记一笔']
nav={}
mint='#e6f0ec';soft='#54766a'
side=tk.Frame(w,bg=mint,width=260);side.pack(side='left',fill='y');side.pack_propagate(False)
def roundbox(c,x,y,r,b,fill):
 c.create_polygon(x+13,y,r-13,y,r,y,r,y+13,r,b-13,r,b,r-13,b,x+13,b,x,b,x,b-13,x,y+13,x,y,fill=fill,smooth=True)
def pixels(c,x,y,bits,color,n=3):
 for j,line in enumerate(bits.split('/')):
  for i,ch in enumerate(line):
   if ch=='1':c.create_rectangle(x+n*i,y+n*j,x+n*i+n,y+n*j+n,width=0,fill=color)
logo=tk.Canvas(side,height=73,bg=mint,highlightthickness=0);logo.pack(fill='x')
roundbox(logo,18,19,59,60,green);pixels(logo,28,29,'1000001/0100010/0010100/1111111/0001000/1111111/0001000','white')
logo.create_text(72,40,text='钱途有量',font=('Microsoft YaHei UI',18,'bold'),anchor='w',fill=ink)
tk.Label(side,text='个人账本   ·   本机保存',bg=mint,fg=soft,anchor='w').pack(padx=20,pady=8,fill='x')
def update_check(auto=False):
 import subprocess
 try:subprocess.Popen([os.environ['QT_LAUNCHER'],'--auto' if auto else '--updates'],creationflags=subprocess.CREATE_NO_WINDOW)
 except OSError:
  if not auto:warn('无法启动更新，请检查原程序是否已移动。')
lock=tk.Button(side,text='仅本机保存    ·    隐私说明',bg=mint,fg=soft,relief='flat',pady=10,cursor='hand2',command=lambda:privacy());lock.pack(side='bottom',fill='x')
if os.environ.get('QT_LAUNCHER') and '--smoke' not in sys.argv:
 tk.Button(side,text='检查更新  ·  1.8',bg=mint,fg=soft,relief='flat',cursor='hand2',command=update_check).pack(side='bottom',fill='x')
 w.after(2300,lambda:update_check(True))
rail=tk.Canvas(side,bg=mint,highlightthickness=0,width=230)
navscroll=ttk.Scrollbar(side,command=rail.yview);navscroll.pack(side='right',fill='y')
rail.config(yscrollcommand=navscroll.set);rail.pack(side='left',fill='both',expand=True)
icons=['1111111/1000001/1011101/1000001/1011101/1000001/1111111', '1110111/1110111/1110111/0000000/1110111/1110111/1110111', '0000011/0000011/0011011/0011011/0011011/1011011/1011011', '0000100/0000010/1111111/0000000/1111111/0100000/0010000', '0000111/0000011/0000101/0101000/1010000/0000000/1111111', '0111110/1000000/1111111/1000001/1000111/1000001/1111111', '0011100/0100010/0100010/0011100/0000000/0111110/1000001', '0001000/0001000/1111111/0011100/0101010/1001001/1101011', '0000011/0000111/0001110/0011100/0111000/1110000/1100000']
descs=['导入流水与批量分类', '趋势、波动与异常支出', '逐笔明细与整月确认', '对比两个月的支出变化', '回看估算和实际的差距', '设置储蓄目标，跟踪余额', '找到相近的消费类型', '保留必要开销再调整', '手动录入一笔消费']
labels=['账单管理', '消费总览', '每月明细', '月度对比', '预测回顾', '预算与攒钱', '消费画像', '预算推演', '随手记一笔']
active=0
def drawrail():
 rail.delete('all');y=6
 for heading,indices in [('账单',[0,8]),('消费分析',[1,2,3,4,6]),('预算计划',[5,7])]:
  rail.create_text(22,y+16,text=heading,anchor='w',fill=soft,font=('Microsoft YaHei UI',10,'bold'));y+=33
  for i in indices:
   key='nav'+str(i);on=active==i
   roundbox(rail,12,y,232,y+61,green if on else mint)
   rect=rail.find_all()[-1]
   pixels(rail,25,y+20,icons[i],'#c4f2dc' if on else green)
   rail.create_text(61,y+19,text=labels[i],anchor='w',font=('Microsoft YaHei UI',11,'bold'),fill='white' if on else ink)
   rail.create_text(61,y+42,text=descs[i],anchor='w',font=('Microsoft YaHei UI',9),fill='#dff8ee' if on else soft)
   for item in range(rect,rail.find_all()[-1]+1):rail.addtag_withtag(key,item)
   rail.tag_bind(key,'<Button-1>',lambda e,i=i:navigate(pages[i]))
   if not on:
    rail.tag_bind(key,'<Enter>',lambda e,r=rect:rail.itemconfig(r,fill='#d4e7df'))
    rail.tag_bind(key,'<Leave>',lambda e,r=rect:rail.itemconfig(r,fill=mint))
   y+=64
 rail.config(scrollregion=(0,0,240,y+10),cursor='hand2')
rail.bind('<MouseWheel>',lambda e:(rail.yview_scroll(-int(e.delta/120),'units'),'break')[-1])
def banner(host):
 c=tk.Canvas(host,height=109,bg=bg,highlightthickness=0);c.pack(fill='x')
 def draw(e):
  c.delete('grid')
  for x in range(18,e.width,76):c.create_line(x,0,x,109,fill='#e2ede8',tags='grid')
  for y in (26,102):c.create_line(0,y,e.width,y,fill='#e2ede8',tags='grid')
  c.tag_lower('grid')
 c.bind('<Configure>',draw)
 c.create_text(30,26,text='钱途有量',fill=soft,anchor='w',font=('Microsoft YaHei UI',10,'bold'),tags='meta')
 c.create_text(30,68,text='账单管理',fill=ink,anchor='w',font=('Microsoft YaHei UI',22,'bold'),tags='heading')
 return c

ledgerpane=tk.Frame(w,bg=bg);analysis=tk.Frame(w,bg=bg)
ahead=banner(analysis)
strip=tk.Frame(ahead,bg=bg);strip.place(relx=1,x=-20,y=54,anchor='e')
btn(strip,'刷新计算',lambda:ui.refresh(),True)
btn(strip,'返回账单',lambda:navigate('账单管理'))
view=tk.Frame(analysis,bg=bg);view.pack(fill='both',expand=True,padx=12,pady=4);ui.init(view)
def navigate(page):
 global active
 active=pages.index(page);drawrail()
 if page=='账单管理':
  analysis.pack_forget();ledgerpane.pack(fill='both',expand=True)
  if not pending:history()
  return
 ledgerpane.pack_forget();analysis.pack(fill='both',expand=True)
 ahead.itemconfigure('heading',text=labels[active]);ahead.itemconfigure('meta',text=book.get())
 w.config(cursor='watch');w.update_idletasks()
 try:ui.openpage(page,book.get(),db)
 finally:w.config(cursor='')
def rules():
 popup=tk.Toplevel(w);popup.title(book.get()+' · 自动分类');popup.geometry('640x460');popup.grab_set()
 l=bar(popup);e=ttk.Entry(l,width=19);e.pack(side='left');c=tk.StringVar(value='餐饮');combo(l,c,L.CATEGORIES)
 ls=tk.Listbox(popup);keys=[]
 def refill():
  ls.delete(0,'end');keys.clear()
  for k,v in db.execute('select * from rules order by merchant'):
   keys.append(k);ls.insert('end',('关键词  '+k[2:] if k.startswith('词:') else '同名商户  '+k)+'   →   '+v)
 def add(exact):
  k=L.merchant_key(e.get())
  if not k:return
  L.save(db,[],{('' if exact else '词:')+k:c.get()});refill()
 def remove():
  if ls.curselection():
   with db:db.execute('delete from rules where merchant=?',(keys[ls.curselection()[0]],))
   refill()
 btn(l,'添加关键词',lambda:add(False),True);btn(l,'记住全名',lambda:add(True))
 btn(bar(popup),'删除选中规则',remove)
 label(bar(popup),'全名优先。关键词匹配商户和备注，仅影响以后导入。')
 ls.pack(fill='both',expand=True,padx=22,pady=12);refill();e.focus_set()
def privacy():
 warn('数据只在当前 Windows 用户目录中处理。个人账本加密保存，只有独立更新组件会访问 GitHub 检查版本或下载程序，不发送账单。\n\n'+str(home)+'\n\n旧版 SQLite 文件会在首次使用时读取，原文件仍保留且未加密。手动导出的文件也未加密，请不要放在共享或云同步目录。多人共用电脑请使用不同 Windows 账号。')
hero=banner(ledgerpane)
heroactions=tk.Frame(hero,bg=bg);heroactions.place(relx=1,x=-20,y=53,anchor='e')
btn(heroactions,'＋  导入账单',load,True);btn(heroactions,'分类规则',rules)
top=bar();mc=combo(top,month,[],10);mc.bind('<<ComboboxSelected>>',lambda e:history())
tools=top;cb=check(tools,'同名收款方一起改',link);tools.winfo_children()[-1].config(command=togglelink)
combo(tools,cat,L.CATEGORIES,7);btn(tools,'应用到勾选项',apply,True);btn(tools,'清空勾选',clear);check(tools,'下次也这样分',remember)
cashbar=bar();btn(cashbar,'＋ 收入',income,True);btn(cashbar,'AA 结算',settlement)
label(cashbar,'双击收入类别可自定义，保存后可关联 AA。勾选消费可联动同名商户。',9).config(fg=soft)
bottom=tk.Frame(ledgerpane,bg=bg);bottom.pack(side='bottom',fill='x',padx=18,pady=12)
savebtn=btn(bottom,'确认保存',save,True);btn(bottom,'返回账本',lambda:history() if abandon() else None);btn(bottom,'复核餐饮',foodagain);btn(bottom,'导出 CSV',export)
status=label(bottom,'');status.config(font=('Microsoft YaHei UI',9),fg=soft,wraplength=380,justify='left')
body=tk.Frame(ledgerpane);body.pack(padx=23,pady=6,fill='both',expand=True)
cols=['勾选','日期','收款方','金额（元）','类别','状态','商品或备注','分类依据']
grid=ttk.Treeview(body,columns=cols,show='headings',selectmode='none')
for c,n in zip(cols,[58,103,158,100,86,84,155,160]):
 grid.heading(c,text=c);grid.column(c,width=n,minwidth=max(56,int(n*.76)),anchor='center' if n<125 else 'w')
for orient,side,fill in [('vertical','right','y'),('horizontal','bottom','x')]:
 sb=ttk.Scrollbar(body,orient=orient,command=grid.yview if side=='right' else grid.xview);sb.pack(side=side,fill=fill)
 if side=='right':grid.config(yscrollcommand=sb.set)
 else:grid.config(xscrollcommand=sb.set)
grid.pack(fill='both',expand=True);grid.tag_configure('odd',background='#f5faf7');grid.tag_configure('on',background='#ccefe2');grid.bind('<Button-1>',click);grid.bind('<Double-1>',double)
empty=tk.Frame(body,bg='white')
tk.Label(empty,text='从第一份账单开始',font=('Microsoft YaHei UI',18,'bold'),fg=ink,bg='white').pack(pady=10)
tk.Label(empty,text='微信、支付宝或银行流水  ·  CSV / Excel / 文字 PDF',fg=soft,bg='white').pack()
act=bar(empty,'white');btn(act,'选择本地文件',load,True);btn(act,'随手记一笔',lambda:navigate('随手记一笔'))
switch()
w.protocol('WM_DELETE_WINDOW',lambda:w.destroy() if abandon() else None)
if '--smoke' in sys.argv:
 def test():
  import tempfile
  logs=[]
  def log(v):
   logs.append(str(v));(home/'result.txt').write_text('\n'.join(logs),encoding='utf8')
  w.report_callback_exception=lambda a,b,c:log('ERROR '+str(b))
  try:
   msg.askyesno=lambda *a,**k:True
   import banknative,fitnative
   path=home/'test.csv'
   with path.open('w',encoding='utf-8-sig',newline='') as f:
    wr=csv.writer(f);wr.writerow(L.HEADERS)
    for i,m in enumerate(['南开大学','南开大学四季鲜水果店','南开大学','南开大学']):
     wr.writerow(['2026-11-04','商户消费',m,m,'支出','5.00','交易成功',str(i+10)])
   load(path);w.update_idletasks();x,y,_,_=grid.bbox('0','#1');grid.event_generate('<Button-1>',x=x+8,y=y+8);assert selected=={0,2,3}
   apply();save();switch();assert len(rows)==4
   assert b'SQLite format' not in (home/'personal.qtvault').read_bytes()
   log('vault and group OK')
   ids=['qa11'+str(j) for j in range(7)]
   L.save(db,[dict(id=ids[j],day='2026-10-13',merchant='测试',note='',kind=k,cents=v,category='餐饮' if j<2 else '稿费' if j==6 else '其他转入',original='') for j,(k,v) in enumerate(zip(['expense']*2+['income']*3+['transfer','income'],[9360,200,2690,1990,2290,550,12000]))],{})
   month.set('2026-10');history()
   for fn in (income,settlement):
    fn();w.update_idletasks()
    for child in w.winfo_children():
     if isinstance(child,tk.Toplevel):child.destroy()
   g=aa.settle(db,ids[:5],'聚餐');switch();month.set('2026-10');history()
   assert L.totals(L.effective(db),'2026-10')['餐饮']==2590
   assert aa.money(db,'2026-10')==(9560,6970,6970,{'稿费':12000})
   try:aa.settle(db,ids[:5],'重复')
   except ValueError:pass
   else:raise AssertionError
   aa.undo(db,g);assert L.totals(L.effective(db),'2026-10')['餐饮']==9560
   with db:db.executemany('delete from entries where id=?',[(x,) for x in ids])
   switch();log('AA 2590 custom income duplicate undo OK')
   import sqlite3
   old=home/'legacy.sqlite3';legacy=sqlite3.connect(old)
   legacy.execute('create table entries(id TEXT PRIMARY KEY,day TEXT,merchant TEXT,note TEXT,cents INTEGER,kind TEXT,category TEXT,original TEXT)')
   legacy.execute("insert into entries values('x','2026-09-01','mock','',222,'expense','其他','')")
   legacy.commit();legacy.close()
   check=L.connect(old);check.close();check=L.connect(old)
   assert L.effective(check)[0]['cents']==222;check.close()
   log('legacy migration OK')
   import socket
   try:socket.socket().bind(('127.0.0.1',0))
   except PermissionError:log('network block OK')
   else:raise AssertionError('network')
   from datetime import timedelta
   L.save(db,[dict(id='test'+str(i),day=str(date(2026,5,1)+timedelta(days=i)),merchant='QA',note='',kind='expense',cents=1200+i%17,category='餐饮',original='') for i in range(214)],{})
   history()
   with db:
    for m in mc['values']:db.execute('insert or ignore into coverage values(?)',(m,))
   assert len(rows)>4
   for name in pages[1:]:
    navigate(name);w.update_idletasks();log(name+' '+(ui.last_error or 'OK'))
    if name=='消费总览':
     ui.session_state[('','按本账本历史做四种模型回测',1)]=True
     ui.draw();assert not ui.last_error,ui.last_error
     assert any('查看预测表现' in str(k) for k in ui.inputs)
    if name=='下月怎么花':
     key=next(k for k in ui.inputs if str(k).endswith('-income'))
     ui.session_state[key]=10000.0
     ui.draw(('','帮我分一下',1))
     ui.draw(('','保存预算',1));log(ui.last_error or db.execute('select count(*) from plans').fetchone()[0])
     assert db.execute('select count(*) from plans').fetchone()[0]==1
   switch();assert db.execute('select count(*) from entries').fetchone()[0]==218
   navigate('随手记一笔')
   k=('quick-expense','金额（元）',1)
   submit=('quick-expense','记下来',1)
   ui.session_state[k]=12.34
   ui.draw(submit)
   assert ui.inputs[k]()==0
   ui.refresh(submit)
   switch()
   assert db.execute("select count(*) from entries where id like 'manual:%' and cents=1234").fetchone()[0]==1
   log('manual reset and repeat OK')
   log('DONE')
  except Exception:log(traceback.format_exc())
  w.destroy()
 w.after(300,test)
w.mainloop()

