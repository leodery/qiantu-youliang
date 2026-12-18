import tkinter as tk,io,re,math,sys,datetime,traceback
from tkinter import ttk,filedialog,messagebox
from pathlib import Path
from contextlib import contextmanager
import pandas as pd
green='#116753';ink='#193d35';bg='#f2f7f5';orange='#c76131'
palette=[green,orange,'#526daa','#9b557a','#9b832b','#457b88','#929982','#774e93']
class Halt(Exception):pass
class Again(Exception):pass
def stop():raise Halt
def rerun():raise Again
def cache_data(*a,**kw):return lambda f:f
class Config:
 def __getattr__(self,k):return lambda *a,**kw:None
column_config=Config()
class Col:
 def __init__(self,frame):self.frame=frame
 def __enter__(self):stack.append(self.frame);return self
 def __exit__(self,*a):stack.pop()
 def __getattr__(self,k):
  def call(*a,**kw):
   with self:return globals()[k](*a,**kw)
  return call
def parent():return stack[-1]
def block(p=None):
 f=tk.Frame(p or parent(),bg='white');f.pack(fill='x',pady=3,padx=4);return f
def columns(n,**kw):
 ratios=[1]*n if isinstance(n,int) else n
 f=block();out=[]
 for i,r in enumerate(ratios):
  f.columnconfigure(i,weight=int(100*r),uniform='a')
  c=tk.Frame(f,bg='white');c.grid(row=0,column=i,sticky='nsew',padx=2)
  out.append(Col(c))
 return out
def container(**kw):return Col(block())
def expander(t,**kw):subheader(t);return container()
@contextmanager
def form(name,**kw):
 global scope
 old=scope;scope=str(name)
 try:yield
 finally:scope=old
def text(t,size=10,color=ink,bold=False,fill='white'):
 t=re.sub('<[^>]+>',' ',str(t)).replace('**','').strip()
 l=tk.Label(parent(),text=t,font=('Microsoft YaHei UI',size,'bold' if bold else 'normal'),bg=fill,fg=color,anchor='w',justify='left',padx=9,pady=5,wraplength=740)
 l.pack(fill='x')
 l.bind('<Configure>',lambda e:l.config(wraplength=max(110,e.width-24)) if abs(int(l.cget('wraplength'))-e.width+24)>3 else None)
 return l
def header(t):text(t,17,green,True,bg)
title=header
def subheader(t):text(t,12,green,True,'#e5f2ed')
def caption(t):text(t,10,'#537168')
def markdown(t,**kw):text(t,11,ink,True)
def write(*a,**kw):text(' '.join(map(str,a)))
def info(t):text(t,10,green,False,'#eaf6f2')
def warning(t):text(t,10,'#99471a',False,'#fff1df')
error=warning;success=info
def divider():ttk.Separator(parent()).pack(fill='x',pady=8)
def metric(label,value,delta=None,**kw):
 f=tk.Frame(parent(),bg='#e8f4ef',padx=10,pady=9);f.pack(fill='x',padx=4,pady=7)
 tk.Label(f,bg='#e8f4ef',fg='#426f61',text=label,anchor='w',font=('Microsoft YaHei UI',10)).pack(fill='x')
 tk.Label(f,bg='#e8f4ef',fg=green,text=value,anchor='w',font=('Microsoft YaHei UI',17,'bold')).pack(fill='x')
 if delta is not None:text(delta,10,orange)
def progress(v,text='',**kw):caption(text);ttk.Progressbar(parent(),value=100*v).pack(fill='x')
def code(t,**kw):
 x=tk.Text(parent(),height=11,wrap='word',bg='#133832',fg='white');x.insert('end',t);x.config(state='disabled');x.pack(fill='x')
def keyfor(label,key):
 if key is not None:return key
 k=(scope,label);counts[k]=counts.get(k,0)+1;return (scope,label,counts[k])
def refresh(trigger=None):
 try:
  tmp={k:get() for k,get in inputs.items()}
 except Exception as e:
  messagebox.showerror('请检查输入',str(e),parent=root);return
 session_state.update(tmp)
 draw(trigger)
def button(label,key=None,disabled=False,**kw):
 k=keyfor(label,key)
 b=tk.Button(parent(),text=label,command=lambda:refresh(k),state='disabled' if disabled else 'normal',bg=green,fg='white',relief='flat',pady=6,padx=9,wraplength=320)
 b.pack(anchor='w',padx=8,pady=5)
 return not disabled and pressed==k
form_submit_button=button
def selectbox(label,options,index=0,key=None,format_func=str,**kw):
 opts=list(options);k=keyfor(label,key);caption(label)
 if not opts:info('暂无可选记录。');stop()
 val=session_state.get(k)
 if val not in opts:val=opts[index or 0]
 c=ttk.Combobox(parent(),state='readonly',values=[str(format_func(o)) for o in opts],width=12)
 c.current(opts.index(val));c.pack(fill='x',padx=9,pady=6)
 c.bind('<MouseWheel>',lambda e:'break')
 c.bind('<<ComboboxSelected>>',lambda e:refresh())
 inputs[k]=lambda:opts[c.current()]
 return val
radio=selectbox
def checkbox(label,value=False,key=None,disabled=False,**kw):
 k=keyfor(label,key);v=tk.BooleanVar(value=session_state.get(k,value))
 tk.Checkbutton(parent(),text=label,variable=v,bg='white',fg=ink,command=refresh,state='disabled' if disabled else 'normal',wraplength=520,justify='left').pack(anchor='w',padx=8,pady=4)
 inputs[k]=v.get;return v.get()
def multiselect(label,options,default=(),key=None,**kw):
 k=keyfor(label,key);caption(label);f=block();vs={}
 for i,o in enumerate(options):
  v=tk.BooleanVar(value=o in session_state.get(k,default));vs[o]=v
  tk.Checkbutton(f,text=o,variable=v,bg='white',command=refresh).grid(row=i//4,column=i%4,sticky='w')
 inputs[k]=lambda:[o for o,v in vs.items() if v.get()]
 return inputs[k]()
def entry(label,value,key,parse,disabled=False):
 k=keyfor(label,key);caption(label);val=session_state.get(k,value)
 e=ttk.Entry(parent(),width=12);e.insert(0,str(val));e.pack(fill='x',padx=10,pady=4)
 if disabled:e.config(state='disabled')
 e.bind('<Return>',lambda ev:refresh())
 inputs[k]=lambda:parse(e.get())
 return val
def number_input(label,min_value=None,max_value=None,value=None,step=None,key=None,**kw):
 val=value if value is not None else min_value or 0
 def parse(s):
  x=float(s) if isinstance(val,float) or isinstance(step,float) else int(s)
  if not math.isfinite(x) or min_value is not None and x<min_value or max_value is not None and x>max_value:raise ValueError(label+' 超出范围')
  return x
 if key is not None and key in session_state:
  if max_value!=None and session_state[key]>max_value:session_state[key]=max_value
 return entry(label,val,key,parse,kw.get('disabled',False))
slider=number_input
def date_input(label,value,key=None,**kw):
 def parse(s):
  d=datetime.date.fromisoformat(s)
  if d>kw.get('max_value',datetime.date.max):raise ValueError('日期超出范围')
  return d
 if isinstance(value,(tuple,list)):return tuple(entry(label+n,v,(key,n),parse) for n,v in zip((' · 起',' · 止'),value))
 return entry(label,value,key,parse)
def text_input(label,value='',key=None,**kw):return entry(label,value,key,str)
def file_uploader(label,type=None,key=None,**kw):
 k=keyfor(label,key)
 def choose():
  path=filedialog.askopenfilename(parent=root,filetypes=[('本地文件',' '.join('*.'+t for t in type))])
  if path:session_state[k]=path;refresh()
 f=block();tk.Button(f,text=label,bg='#dceee7',relief='flat',command=choose,pady=5).pack(side='left')
 if session_state.get(k):
  p=Path(session_state[k]);tk.Button(f,text='移除',command=lambda:(session_state.pop(k),refresh())).pack(side='right')
  caption(p.name);data=io.BytesIO(p.read_bytes());data.name=p.name;return data
def download_button(label,data,file_name=None,*a,**kw):
 def save():
  path=filedialog.asksaveasfilename(parent=root,initialfile=file_name or '结果.csv')
  if path:Path(path).write_bytes(data.encode('utf-8-sig') if isinstance(data,str) else data)
 tk.Button(parent(),text=label,command=save,bg='#dceee7',fg=green,relief='flat',pady=5).pack(anchor='w',padx=7,pady=4)
def dataframe(data,hide_index=False,**kw):
 df=pd.DataFrame(data)
 if not hide_index and not isinstance(df.index,pd.RangeIndex):df=df.reset_index()
 if df.empty:caption('暂无记录');return
 f=block();g=ttk.Treeview(f,columns=list(range(len(df.columns))),show='headings',height=min(len(df),7))
 for i,c in enumerate(df.columns):
  g.heading(i,text=str(c));g.column(i,width=min(390,max(96,len(str(c))*16+18,max(len(str(x)) for x in df.iloc[:30,i])*13)),anchor='center')
 for j,r in enumerate(df.itertuples(index=False,name=None)):
  g.insert('','end',values=[str(round(x,4)) if isinstance(x,float) else str(x) for x in r],tags=('alt' if j%2 else 'plain',))
 g.tag_configure('alt',background=bg)
 for a,b,c in [('x','bottom','x'),('y','right','y')]:
  sb=ttk.Scrollbar(f,orient='horizontal' if a=='x' else 'vertical',command=getattr(g,a+'view'));sb.pack(side=b,fill=c);g.config(**{a+'scrollcommand':sb.set})
 g.pack(fill='x',expand=True)


def graph(kind,points,threshold=None,diag=False,stacked=False):
 if not points:return
 series=list(dict.fromkeys(s for x,y,s in points))
 colors={s:palette[i%len(palette)] for i,s in enumerate(series)}
 colors.update({'建议核对':orange,'其他记录':green})
 c=tk.Canvas(parent(),bg='white',height=292,highlightthickness=0,width=160);c.pack(fill='x')
 def paint(e):
  c.delete('all');W=e.width;L=67;R=W-23;B=224;T=40
  def t(x,y,s,a='center',col=ink):c.create_text(x,y,text=s,anchor=a,fill=col,font=('Microsoft YaHei UI',9))
  if kind=='arc':
   angle=90;total=sum(y for x,y,s in points) or 1
   radius=min(94,W*.21);cx=radius+10
   for i,(x,y,s) in enumerate(points):
    extent=360*y/total
    if extent:c.create_arc(10,140-radius,10+radius*2,140+radius,start=angle,extent=min(359.99,extent),fill=colors[s],outline='white')
    angle+=extent;t(cx*2+6,45+28*i,'■ '+str(s),'w',colors[s])
   c.create_oval(cx-radius*.54,140-radius*.54,cx+radius*.54,140+radius*.54,fill='white',outline='white');return
  xs=list(dict.fromkeys(x for x,y,s in points));ys=[y for x,y,s in points]
  if stacked:ys=[sum(y for a,y,s in points if a==x) for x in xs]
  lo=min(ys+[0]);hi=max(ys+[threshold or 0,0.01])
  if diag:hi=max(hi,max(xs))
  def yp(y):return B-(B-T)*(y-lo)/(hi-lo)
  step=(R-L)/len(xs)
  if kind=='scatter':
   left=min(xs+[0]);right=max(xs+[.01]) if not diag else hi
   def xp(x):return L+(x-left)*(R-L)/(right-left)
   for j in range(5):t(L+(R-L)*j/4,B+14,f'{left+(right-left)*j/4:.1f}')
  else:
   loc={x:L+(i+.5)*step for i,x in enumerate(xs)}
   def xp(x):return loc[x]
   for x in xs[::max(1,math.ceil(len(xs)*68/max(1,R-L)))]:t(xp(x),B+14,str(x)[:10])
  for j in range(5):
   v=lo+(hi-lo)*j/4;py=yp(v);c.create_line(L,py,R,py,fill='#dceae5');t(L-6,py,f'{v:,.1f}','e')
  if diag:c.create_line(L,B,R,T,dash=(4,4),fill=green)
  acc={};prev={}
  for x,y,s in points:
   a=xp(x);b=yp(y);color=colors[s]
   if kind=='bar':
    width=step*.75/(1 if stacked else len(series))
    pos=a-step*.375+(0 if stacked else series.index(s)*width)
    base=acc.get(x,0) if stacked else 0;acc[x]=base+y
    c.create_rectangle(pos,yp(base),pos+width,yp(base+y),fill=orange if y<0 else color,outline='')
   else:
    if kind=='line' and s in prev:c.create_line(*prev[s],a,b,fill=color,width=2)
    prev[s]=(a,b);c.create_oval(a-3,b-3,a+3,b+3,fill=color,outline='')
  if threshold is not None:c.create_line(L,yp(threshold),R,yp(threshold),dash=(5,4),fill=orange)
  n=max(1,W//130)
  for j,s in enumerate(series):t(12+(j%n)*130,257+18*(j//n),'■ '+str(s),'w',colors[s])
  def hover(ev):
   x,y,s=min(points,key=lambda p:(ev.x-xp(p[0]))**2+(ev.y-yp(p[1]))**2)
   c.delete('val');c.create_text(W/2,16,text=f'{x}   {s}   {y:,.2f}',fill=green,tags='val')
  c.bind('<Motion>',hover)
 c.bind('<Configure>',paint)
def wide(data,kind,**kw):
 df=pd.DataFrame(data)
 graph(kind,[(i,float(v),str(s)) for s in df.columns for i,v in df[s].items() if pd.notna(v)],stacked=kw.get('stack',False))
def bar_chart(data,**kw):wide(data,'bar',**kw)
def line_chart(data,**kw):wide(data,'line',**kw)
def scatter_chart(data,x,y,color,**kw):graph('scatter',[(r[x],r[y],str(r[color])) for _,r in data.iterrows()])
def vega_lite_chart(frame,spec,**kw):
 layers=spec.get('layer',[spec]);diag='encoding' in spec and 'layer' in spec
 layer=layers[-1] if diag else layers[0];enc=spec.get('encoding',layer.get('encoding',{}))
 mark=layer['mark'];mark=mark if isinstance(mark,str) else mark['type']
 threshold=layers[-1]['encoding']['y'].get('datum') if len(layers)>1 and not diag else None
 x=enc.get('x',{}).get('field');y=enc.get('y',{}).get('field');s=enc.get('color',{}).get('field')
 if mark=='arc':x=s;y=enc['theta']['field']
 elif enc['y']['type']!='quantitative':x,y=y,x
 if mark=='circle':mark='scatter'
 graph(mark,[(r[x],float(r[y]),str(r[s]) if s else y) for _,r in frame.iterrows() if pd.notna(r[y])],threshold,diag)
def init(host):
 global root,canvas,inside,window,states
 states={};root=host
 canvas=tk.Canvas(host,bg=bg,highlightthickness=0);sb=ttk.Scrollbar(host,command=canvas.yview)
 sb.pack(side='right',fill='y');canvas.pack(fill='both',expand=True);canvas.config(yscrollcommand=sb.set)
 inside=tk.Frame(canvas,bg=bg);window=canvas.create_window(0,0,anchor='nw',window=inside)
 canvas.bind('<Configure>',lambda e:canvas.itemconfig(window,width=e.width))
 inside.bind('<Configure>',lambda e:canvas.config(scrollregion=canvas.bbox('all')))
 host.bind_all('<MouseWheel>',lambda e:canvas.yview_scroll(-int(e.delta/120)*3,'units') if host.winfo_ismapped() and not isinstance(e.widget,(ttk.Treeview,ttk.Combobox,tk.Text)) else None,add='+')
def openpage(name,mode,db):
 global page,session_state,context
 page=name;session_state=states.setdefault((mode,name),{});context=(name,mode,db)
 draw(None,True)
def draw(trigger=None,reset=False):
 global stack,scope,counts,inputs,pressed,last_error
 from pages10 import run
 top=0 if reset else canvas.yview()[0]
 for f in inside.winfo_children():f.destroy()
 stack=[inside];scope='';counts={};inputs={};pressed=trigger;last_error=None
 try:run(*context)
 except Halt:pass
 except Again:return draw()
 except Exception as e:
  last_error=traceback.format_exc();warning('请检查输入或本地数据。'+str(e))
 root.update_idletasks()
 canvas.configure(scrollregion=canvas.bbox('all'));canvas.yview_moveto(top)

