"""分析当前账本。未确认的月份不补零，所有判断保留原交易。"""
import calendar
from datetime import date,timedelta
import pandas as pd
import deskui as st
from ledger import previous_months, spending_alert
from weekly_forecast import forecast
from visuals import field, plot, GREEN, ORANGE, monthly

def inspect_month(rows,month,confirmed,terms):
    chosen=[r for r in rows if r['day'][:7]==month]
    prior=set(previous_months(month))
    baseline=sum(r['cents'] for r in rows if r['day'][:7] in prior)/3 if prior<=confirmed else None
    amounts=pd.Series([r['cents'] for r in chosen],dtype='float64')
    limit=None
    if len(chosen)>=8:
        lo,hi=amounts.quantile([.25,.75])
        if hi>lo:
            limit=hi+1.5*(hi-lo)
    records=[]
    for r in chosen:
        reasons=[]
        if limit is not None and r['cents']>limit:
            reasons.append('超出当月单笔上界')
        rule=spending_alert(r,baseline,terms)
        if rule: reasons.append(rule)
        records.append({'日期':r['day'],'日':int(r['day'][-2:]),'类别':r['category'],
            '商户或用途':r['merchant'] or r['note'] or '未填写','金额':r['cents']/100,
            '判断':'、'.join(reasons) or '未触发','标记':'建议核对' if reasons else '其他记录'})
    data=pd.DataFrame(records)
    daily=data.groupby('日')['金额'].sum().round(2)
    if month in confirmed:
        daily=daily.reindex(range(1,calendar.monthrange(*map(int,month.split('-')))[1]+1),fill_value=0)
    return daily,data,limit,baseline

def activity(rows,month,confirmed,terms):
    daily,data,limit,baseline=inspect_month(rows,month,confirmed,terms)
    flagged=data[data.标记=='建议核对'].sort_values('金额',ascending=False)
    st.subheader('消费波动与异常支出')
    full=month in confirmed
    st.caption(('已确认完整，未消费日按 0 元统计。' if full else '仅统计有消费记录的日期，空白日期不补零。')+
        '波动用每日支出的总体标准差表示，数值越大说明每天花费相差越多。')
    with st.container(border=True):
        cols=st.columns(4)
        cols[0].metric('日均支出',f'{daily.mean():,.2f} 元')
        cols[1].metric('日支出标准差',f'{daily.std(ddof=0):,.2f} 元' if len(daily)>1 else '天数不足')
        cols[2].metric('峰值日 · '+str(daily.idxmax())+' 日',f'{daily.max():,.2f} 元')
        cols[3].metric('建议核对',f'{len(flagged)} 笔')
        a,b=st.columns(2)
        end=calendar.monthrange(*map(int,month.split('-')))[1]
        x=field('日','quantitative',scale=dict(domain=[0,end+1]),axis=dict(values=[1,5,10,15,20,25,end]),title='日期（日）')
        def rule(v):
            return dict(mark=dict(type='rule',color='#925538',strokeDash=[5,4]),
                        encoding=dict(y=dict(datum=v,type='quantitative')))
        with a:
            st.markdown('**每日总额  ·  虚线为日均**')
            frame=daily.rename('支出').reset_index()
            plot(frame,dict(layer=[dict(mark=dict(type='bar',size=8,cornerRadiusEnd=3),
                encoding=dict(x=x,y=field('支出','quantitative',title='元'),
                color=dict(condition=dict(test=f"datum['支出']>{daily.mean()}",value=GREEN),value='#91cbb4'),
                tooltip=[field('日'),field('支出','quantitative',format='.2f')])),rule(float(daily.mean()))]),235)
        with b:
            st.markdown('**单笔金额  ·  橙色为建议核对**')
            layer=dict(mark=dict(type='circle',size=77,opacity=.8),encoding=dict(
                x=x,y=field('金额','quantitative',title='元'),
                color=field('标记',scale=dict(domain=['其他记录','建议核对'],range=[GREEN,ORANGE]),legend=None),
                tooltip=[field('日期'),field('类别'),field('金额','quantitative',format='.2f'),field('判断')]))
            layers=[layer]
            if limit is not None: layers.append(rule(limit/100))
            plot(data.drop(columns='商户或用途'),dict(layer=layers),235)
        st.caption((f'单笔虚线约 {limit/100:.2f} 元，超过即标橙。' if limit is not None else '单笔不足 8 笔或中间一半金额无差异，暂停统计筛查。')+
            (f'高额餐饮与品牌提醒线约 {baseline/500:.2f} 元。' if baseline else '前三个月未全部确认或月均为零，未启用历史提醒。'))
        if len(flagged):
            st.markdown(f"**建议核对的 {len(flagged)} 笔共 {flagged.金额.sum():,.2f} 元，占当月 {flagged.金额.sum()/data.金额.sum():.1%}**")
            st.dataframe(flagged[['日期','类别','商户或用途','金额','判断']],hide_index=True)
        else: st.caption('当前可用规则未标记交易。')
        with st.expander('为什么标记？查看筛查规则'):
            st.write('把当月各类单笔消费从小到大排列，取第 25 和 75 百分位数。上界等于第 75 百分位数加上两者差的 1.5 倍。大额学费、购物也可能触发，需自行判断。')
            st.write('另沿用月报规则，餐饮或命中品牌词库的单笔金额达到此前三个完整月月均支出的 20% 时提醒。两条规则同时命中只计一笔。所有记录保留在总额内。')
    with st.expander('跨月比较日支出波动'):
        series=[]
        for m in sorted({r['day'][:7] for r in rows}):
            sums={}
            for r in rows:
                if r['day'][:7]==m: sums[r['day']]=sums.get(r['day'],0)+r['cents']
            values=list(sums.values())
            if m in confirmed: values.extend([0]*(calendar.monthrange(*map(int,m.split('-')))[1]-len(values)))
            if len(values)>1: series.append({'月份':m,'标准差':round(pd.Series(values).std(ddof=0)/100,2),'范围':'整月' if m in confirmed else '消费日'})
        if series:
            plot(pd.DataFrame(series),dict(mark='bar',encoding=dict(x=field('月份','ordinal',title=None,axis=dict(labelAngle=-30)),y=field('标准差','quantitative',title='元'),color=field('范围',scale=dict(domain=['整月','消费日'],range=[GREEN,'#bd9562'])),tooltip=[field('月份'),field('标准差','quantitative'),field('范围')])))
            st.caption('整月与仅有消费的日期分开标色，建议比较同色月份。少于两天的月份不展示。')
        else: st.caption('至少需要两天数据才能计算波动。')

def personal_forecast(rows,confirmed):
    st.subheader('当前账本 · 周支出估计')
    if not confirmed:
        st.info('请在“每月明细”底部确认完整月份。未确认前不生成周预测。')
        return
    last=first=max(confirmed)
    while previous_months(first)[-1] in confirmed: first=previous_months(first)[-1]
    start=date.fromisoformat(first+'-01')
    end=date.fromisoformat(last+'-01').replace(day=calendar.monthrange(*map(int,last.split('-')))[1])
    frame=pd.DataFrame([{'日期':r['day'],'金额分':r['cents']} for r in rows if first<=r['day'][:7]<=last])
    if frame.empty:
        st.info('已确认的连续月份内没有消费可用于预测。')
        return
    weeks,comparison,pred=forecast(frame,start,end)
    st.caption(f'取最近连续确认的 {first} 至 {last}，共 {len(weeks)} 个完整周。只用周一至周日的记录，不随上方月份切换。')
    if not pred:
        st.info('需要至少四个完整周。')
        return
    day=weeks[-1]+timedelta(days=7)
    st.write(f'估计区间 {day} 至 {day+timedelta(days=6)}，以最后一个完整周结束时为准。')
    for col,(label,value) in zip(st.columns(2),pred.items()): col.metric(label,f'{value:,.2f} 元')

    if len(comparison)>12 and st.checkbox('按本账本历史做四种模型回测'):
        import research
        research.compare(comparison.attrs['weekly_totals'],comparison,pred)

def saved(rows,history,confirmed,terms,mode):

    if not rows:
        st.info('当前账本没有消费记录。请在「账单管理」导入并保存账单，或随手记一笔支出。')
        return
    months=sorted({r['day'][:7] for r in rows},reverse=True)
    month=st.selectbox('分析月份',months,key='saved-month-'+mode)
    chosen=[r for r in rows if r['day'][:7]==month]
    for col,(label,value) in zip(st.columns(4),[('已保存流水',len(history)),('全部消费笔数',len(rows)),('所选月笔数',len(chosen)),('所选月支出（元）',f"{sum(r['cents'] for r in chosen)/100:,.2f}")]): col.metric(label,value)
    st.caption('按扣除已关联 AA 回款后的自付金额统计，转账与收入不算消费。这里没有导入前已排除的流水，无法用已保存笔数推算清洗保留率。')
    monthly(rows,month,confirmed)
    activity(rows,month,confirmed,terms)
    personal_forecast(rows,confirmed)

