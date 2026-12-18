"""Presentation charts. All amounts inside the ledger remain integer cents."""
import deskui as st
import pandas as pd
from ledger import previous_months, classify, merchant_terms
from weekly_forecast import clean, forecast
from datetime import date

GREEN='#127461'
ORANGE='#cf6736'
COLORS=['#163e36','#308c77','#e08b3f','#6079ba','#b45b78','#9b9451','#76b5bf','#908aa5']

def field(name,typ='nominal',**opts):
    return dict(field=name,type=typ,**opts)

def plot(frame,spec,h=223):
    st.vega_lite_chart(frame,spec=dict(height=h,background='transparent',
        config=dict(view=dict(stroke=None),axis=dict(gridColor='#dfebe5',domain=False,
        labelFontSize=12,labelColor='#476159',titleColor='#476159',labelPadding=7),
        legend=dict(orient='bottom',labelFontSize=12,title=None)),**spec),
        width='stretch',theme=None)

def bars(frame,name,val,color=GREEN,h=210):
    order=frame[name].tolist()
    enc=dict(y=field(name,sort=order,title=None),x=field(val,'quantitative',title=val),
        tooltip=[field(name),field(val,'quantitative')])
    plot(frame,dict(mark=dict(type='bar',cornerRadiusEnd=4,size=17),
        encoding=dict(**enc,color=dict(condition=dict(test=f"datum['{val}'] < 0",value=ORANGE),value=color))),h)

def audit_view(audit):
    counts=audit['处理结果'].value_counts()
    other=counts.drop('计入消费',errors='ignore')
    st.progress(float(counts.get('计入消费',0)/len(audit)),text=f"消费保留率  {counts.get('计入消费',0)/len(audit):.2%}")
    if not other.empty:
        a,b=st.columns([1.7,1])
        with a:
            st.markdown('**哪些行没有计入消费？**')
            bars(other.rename('行数').reset_index(),'处理结果','行数',ORANGE,max(150,len(other)*31))
        with b:
            st.markdown('**排除明细合计  ·  '+str(other.sum())+' 行**')
            st.dataframe(other.rename('行数').reset_index(),hide_index=True)
            st.caption('每行只记一个原因。转账和退款不计消费，也不等于数据错误。')
    else: st.success('本次所有记录均计入消费。')

def monthly(rows,month,confirmed):
    data=pd.DataFrame(rows)
    if data.empty: return
    data['月份']=data.day.str[:7]
    matrix=data.pivot_table(index='月份',columns='category',values='cents',aggfunc='sum',fill_value=0)
    sums=matrix.sum(axis=1)
    amounts=matrix.loc[month].sort_values(ascending=False) if month in matrix.index else pd.Series(dtype=float)
    amounts=amounts[amounts>0]
    if amounts.empty:
        st.info('该月没有消费记录。')
        return
    shares=amounts/amounts.sum()
    selected=data[data.月份==month]
    prev=previous_months(month)[-1]
    with st.container(border=True):
        st.markdown(f"**{month}   /   {shares.index[0]}占比最高，约 {shares.iloc[0]:.1%}**")
        st.caption(f"共 {len(selected)} 笔 · 笔均 {selected.cents.mean()/100:,.2f} 元 · 单笔最高 {selected.cents.max()/100:,.2f} 元 · 消费集中度 {(shares**2).sum():.3f}（各类占比平方和，越接近 1 越集中）")
        a,b=st.columns([1.2,1])
        with a:
            st.markdown('**各月支出  /  元**')
            trend=(sums/100).rename('支出').reset_index()
            plot(trend,dict(mark=dict(type='line',point=dict(filled=True,size=72),strokeWidth=3,color=GREEN),
                encoding=dict(x=field('月份','ordinal',axis=dict(labelAngle=-32),title=None),
                y=field('支出','quantitative',title=None),tooltip=[field('月份'),field('支出','quantitative',format=',.2f')])))
        with b:
            st.markdown('**当月每 100 元花在哪里？**')
            parts=pd.DataFrame({'类别':shares.index,'占比':shares.values,'金额':amounts.values/100})
            parts['图例']=[f"{k}  {v:.1%}" for k,v in shares.items()]
            plot(parts,dict(mark=dict(type='arc',innerRadius=51,padAngle=.025),
                encoding=dict(theta=field('占比','quantitative'),color=field('图例',scale=dict(domain=parts['图例'].tolist(),range=COLORS[:len(parts)]),legend=dict(orient='right')),
                tooltip=[field('类别'),field('金额','quantitative',format=',.2f'),field('占比','quantitative',format='.1%')])))
        st.caption('趋势仅列有消费记录的月份。未确认覆盖完整的月份，金额只代表现有流水。')
    if prev in matrix.index:
        delta=(matrix.loc[month]-matrix.loc[prev])/100
        change=delta.sort_values(key=abs,ascending=False)
        st.markdown(f"**比 {prev} 变了多少？**　合计 {delta.sum():+,.2f} 元")
        if not {prev,month}<=confirmed: st.caption('两月尚未全部确认完整，仅比较已记录金额。')
        bars(change.rename_axis('类别').rename('变化（元）').reset_index(),'类别','变化（元）')
        st.caption('绿色为增加，橙色为减少。各类变化相加等于总支出变化。')
    with st.expander('查看当月金额最高的 5 笔，下载分类汇总'):
        st.dataframe(selected.nlargest(5,'cents')[['day','merchant','category','cents']].assign(
            cents=lambda f:f.cents/100).rename(columns=dict(day='日期',merchant='商户',category='类别',cents='金额（元）')),hide_index=True)
        st.download_button('下载月度分类表',(matrix/100).to_csv().encode('utf-8-sig'),'月度分类金额_元.csv')

def overview(root):
    st.markdown('<div class="lab-intro"><p>钱途有量　 /　 01　模拟账单</p><h1>一份账单，三个问题</h1><p>哪些钱算消费？花在哪里？下一周可能花多少？</p></div>',unsafe_allow_html=True)
    audit=clean((root/'sample.csv').read_bytes(),'sample.csv')
    exp=audit[audit.处理结果=='计入消费']
    terms=merchant_terms()
    rows=[dict(kind='expense',note=r.用途,day=r.日期,merchant=r.商户,cents=int(r.金额分),category=classify(r.商户,r.用途,{},terms)[0]) for r in exp.itertuples()]
    _,_,future=forecast(exp,date(2026,5,1),date(2026,11,30))
    month=st.selectbox('分析月份 · 论文模拟样例',sorted({r['day'][:7] for r in rows},reverse=True))
    for col,(label,v) in zip(st.columns(4),[('全部流水',len(audit)),('计入消费',len(exp)),('排除或待核对',len(audit)-len(exp)),('所选月支出（元）',f"{sum(r['cents'] for r in rows if r['day'][:7]==month)/100:,.2f}")]):
        col.metric(label,v)
    monthly(rows,month,{r['day'][:7] for r in rows})
    from insights import activity
    activity(rows,month,{r['day'][:7] for r in rows},terms)
    st.markdown('**全期清洗结果**')
    audit_view(audit)
    st.info(f"全期最后一个完整周之后（11 月 30 日至 12 月 6 日） · 上周法 {future['上周支出法']:.2f} 元 · 四周均值 {future['四周均值法']:.2f} 元。仅用截至 11 月 29 日的完整周，切换月份不改变预测。")
    st.caption('本页固定使用 sample.csv 和内置分类词库。个人数据可在「消费总览」中查看。分类未确认的金额单列，实验排除退款，与按原付款统计的月报可能不同。')

def models(result,metrics):
    frame=pd.DataFrame(metrics).sort_values('MAE').reset_index(drop=True)
    st.subheader('同一批周，哪种方法偏差更小？')
    st.info(f"平均偏差最小的是{frame.iloc[0]['方法']}（{frame.MAE.min():.2f} 元）。大偏差受到更重惩罚时，RMSE 最低的是{frame.loc[frame.RMSE.idxmin(),'方法']}（{frame.RMSE.min():.2f} 元）。按未四舍五入的值排序，同分显示首项。")
    a,b=st.columns([1,1.15])
    with a: bars(frame.round(2),'方法','MAE',h=155)
    with b: st.dataframe(frame.round(2),hide_index=True)
    st.caption('MAE 是平均每周差几元。RMSE 对大误差更敏感。下一周估计还没有实际答案。')
    view=st.radio('查看预测表现',['每周走势','实际与预测','偏差分布'],horizontal=True)
    data=result.copy()
    data['周']=data['周起始日'].astype(str)
    names=['实际支出',*frame['方法'].tolist()]
    if view=='每周走势':
        long=data.melt('周',names,var_name='系列',value_name='金额')
        plot(long,dict(mark=dict(type='line',point=True),encoding=dict(
            x=field('周','ordinal',axis=dict(labelAngle=-38),title=None),y=field('金额','quantitative',title='元'),
            strokeWidth=dict(condition=dict(test="datum.系列 === '实际支出'",value=4),value=1.8),
            color=field('系列',scale=dict(domain=names,range=COLORS[:5])),
            tooltip=[field('周'),field('系列'),field('金额','quantitative')])),300)
    else:
        method=st.selectbox('查看方法',names[1:])
        data['预测']=data[method]
        data['偏差（元）']=(data.预测-data.实际支出).round(2)
        if view=='实际与预测':
            top=float(data[['实际支出','预测']].max().max()) or 1
            plot(data,dict(encoding=dict(x=field('实际支出','quantitative',scale=dict(domain=[0,top]),title='实际（元）'),
                  y=field('预测','quantitative',scale=dict(domain=[0,top]),title='预测（元）')),
                layer=[dict(data=dict(values=[{'实际支出':0,'预测':0},{'实际支出':top,'预测':top}]),mark=dict(type='line',strokeDash=[5,4],color='#879b92')),
                dict(mark=dict(type='circle',size=105,color=GREEN),encoding=dict(tooltip=[field('周'),field('实际支出','quantitative'),field('预测','quantitative')]))]),280)
            st.caption('虚线表示预测等于实际。点在上方说明高估，下方说明低估。')
        else:
            bins=pd.cut(data['偏差（元）'],[-float('inf'),-50,-10,10,50,float('inf')],labels=['≤ −50','−50 至 −10','−10 至 10','10 至 50','> 50'])
            bars(bins.value_counts(sort=False).rename_axis('偏差').rename('周数').reset_index(),'偏差','周数')
            st.caption('偏差 = 预测 − 实际，单位为元。负数代表低估。各区间含右端点、不含左端点。')
        worst=data.loc[data['偏差（元）'].abs().idxmax()]
        st.write(f"偏差最大的一周从 {worst['周']} 开始，实际 {worst.实际支出:.2f} 元，预测 {worst.预测:.2f} 元，偏差 {worst['偏差（元）']:+.2f} 元。")

