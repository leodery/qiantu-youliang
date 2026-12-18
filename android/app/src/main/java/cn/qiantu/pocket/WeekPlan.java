package cn.qiantu.pocket;
import java.time.*;
import java.util.*;

final class WeekPlan {
  static final String[] modes={"自动判断","日常支出","固定支出（每月）","偶发支出"};
  static class Row {
    final String id,name;
    final LocalDate date;
    final long value;
    final int mode;
    int kind;
    String reason;
    Row(String id,String name,String date,long v,int mode){
      this.id=id; this.name=name==null?"":name.trim(); this.date=LocalDate.parse(date);
      value=v; this.mode=mode;
    }
    String key(){return name+"|"+value;}
  }
  final long[] weeks=new long[4];
  final int[] counts=new int[4];
  final List<Row> review=new ArrayList<>(),due=new ArrayList<>();
  final Map<Row,LocalDate> dates=new HashMap<>();
  long daily,fixed,rare,limit;
  int empty;
  static long middle(long[] a){
    long[] b=a.clone();Arrays.sort(b);
    return Math.round((b[(b.length-1)/2]+b[b.length/2])/2.0);
  }
  WeekPlan(List<Row> rows,LocalDate today){
    LocalDate start=today.minusDays(27);
    Map<String,List<Row>> groups=new HashMap<>();
    for(Row r:rows){
      if(r.date.isAfter(today)||r.value<=0)continue;
      r.kind=r.mode;r.reason=r.mode==0?"日常消费":"手动指定";
      if(!r.name.isEmpty()&&!r.name.equals("/")&&!r.name.equals("未知"))
        groups.computeIfAbsent(r.key(),k->new ArrayList<>()).add(r);
    }
    for(List<Row> g:groups.values()){
      g.sort((a,b)->b.date.compareTo(a.date));
      Row last=g.get(0);
      boolean recurring=g.size()>=3;
      for(int i=1;recurring&&i<=2;i++){
        Row r=g.get(i);
        recurring=YearMonth.from(last.date).minusMonths(i).equals(YearMonth.from(r.date))
          && Math.abs(r.date.toEpochDay()-last.date.minusMonths(i).toEpochDay())<=3
          && r.mode!=1 && r.mode!=3;
      }
      if(recurring&&g.size()>3&&!g.get(3).date.isBefore(g.get(2).date.withDayOfMonth(1)))recurring=false;
      if(recurring&&last.mode!=1&&last.mode!=3)for(int j=0;j<3;j++){
        Row r=g.get(j);
        if(r.mode==0){r.kind=2;r.reason="连续三个月同商户、同金额，扣款日相近";}
      }
    }
    List<Long> normal=new ArrayList<>();
    for(Row r:rows)if(!r.date.isBefore(start)&&!r.date.isAfter(today)&&r.value>0&&(r.kind==0||r.kind==1))normal.add(r.value);
    long[] values=normal.stream().mapToLong(x->x).toArray();
    limit=values.length<8?Long.MAX_VALUE:Math.max(20000L,5*middle(values));
    Set<String> billed=new HashSet<>();
    rows=new ArrayList<>(rows);rows.sort((a,b)->b.date.compareTo(a.date));
    for(Row r:rows){
      if(r.date.isAfter(today)||r.value<=0)continue;
      if(r.kind==2){
        LocalDate next=r.date.plusMonths(1);
        if(next.isAfter(today)&&!next.isAfter(today.plusDays(7))
           && (r.name.isEmpty()||billed.add(r.key()))){
          boolean paid=false;
          for(Row newer:groups.getOrDefault(r.key(),Collections.emptyList()))
            if(newer.date.isAfter(r.date)&&newer.date.plusDays(7).compareTo(next)>=0)paid=true;
          if(!paid){fixed+=r.value;due.add(r);dates.put(r,next);}
        }
      }
      if(r.date.isBefore(start))continue;
      review.add(r);
      int w=(int)(r.date.toEpochDay()-start.toEpochDay())/7;counts[w]++;
      if(r.kind==0){
        if(r.value>=limit){r.kind=3;r.reason="达到大额参考线，待核对";}
        else r.kind=1;
      }
      if(r.kind==1)weeks[w]+=r.value;
      if(r.kind==3)rare+=r.value;
    }
    for(int c:counts)if(c==0)empty++;
    daily=middle(weeks);
  }
}
