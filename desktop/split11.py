import uuid,collections
def links(db):
 return {r['id']:dict(r) for r in db.execute('select * from split11')}
def money(db,m):
 a=b=c=0
 cats=collections.Counter()
 l=links(db)
 for r in db.execute('select * from entries where day like ?',(m+'%',)):
  if r['kind']=='expense':
   a+=r['cents'];b+=l.get(r['id'],{}).get('off',0)
  elif r['kind']=='income':
   if r['id'] in l or r['category'] in ('AA 回款','AA 分摊'):c+=r['cents']
   else:cats[r['category'] or '其他转入']+=r['cents']
 return a,b,c,cats
def settle(db,ids,memo):
 l=links(db)
 rs=[dict(r) for r in db.execute('select * from entries') if r['id'] in ids]
 if len(rs)!=len(ids) or set(ids)&l.keys() or any(r['kind'] not in ('expense','income') or r['cents']<=0 for r in rs):raise ValueError('请重新选择未关联的消费和回款')
 pay=[r for r in rs if r['kind']=='expense']
 a=sum(r['cents'] for r in pay);b=sum(r['cents'] for r in rs)-a
 if not 0<b<=a:raise ValueError('请同时选择消费和回款，回款不得超过垫付。')
 off={r['id']:r['cents']*b//a for r in pay}
 for r in sorted(pay,key=lambda r:r['cents']*b%a,reverse=True)[:b-sum(off.values())]:off[r['id']]+=1
 g=uuid.uuid4().hex
 with db:db.executemany('insert into split11 values(?,?,?,?)',[(i,g,off.get(i,0),memo) for i in ids])
 return g
def undo(db,g):
 with db:db.execute('delete from split11 where g=?',(g,))

