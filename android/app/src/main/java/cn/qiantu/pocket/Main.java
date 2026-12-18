package cn.qiantu.pocket;

import android.app.*;
import android.content.*;
import android.database.*;
import android.database.sqlite.*;
import android.graphics.*;
import android.graphics.drawable.*;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.math.BigDecimal;
import java.time.*;
import java.util.*;

public class Main extends Activity {
  SQLiteDatabase db;
  SharedPreferences prefs;
  final String book = "个人";
  YearMonth month;
  int tab;
  String[] cats = {"餐饮", "购物", "娱乐", "学习", "交通", "生活", "其他"};
  int ink = 0xff133d36,
      green = 0xff106957,
      muted = 0xff52726b,
      pale = 0xffe4f2eb,
      white = -1,
      amber = 0xffa45016;
  LinearLayout body, root;
  ScrollView scroll;

  int dp(int x) {
    return Math.round(x * getResources().getDisplayMetrics().density);
  }

  LinearLayout layout(boolean row) {
    LinearLayout l = new LinearLayout(this);
    l.setOrientation(row ? 0 : 1);
    l.setGravity(Gravity.CENTER_VERTICAL);
    return l;
  }

  void bg(View v, int color, int rad) {
    GradientDrawable g = new GradientDrawable();
    g.setColor(color);
    g.setCornerRadius(dp(rad));
    v.setBackground(g);
  }

  TextView txt(LinearLayout l, String s, int size, int color) {
    TextView t = new TextView(this);
    t.setText(s);
    t.setTextSize(size);
    t.setTextColor(color);
    if (size >= 17) t.setTypeface(Typeface.DEFAULT_BOLD);
    t.setPadding(dp(5), dp(7), dp(5), dp(7));
    l.addView(
        t,
        new LinearLayout.LayoutParams(
            l.getOrientation() == 0 ? 0 : -1, -2, l.getOrientation() == 0 ? 1 : 0));
    return t;
  }

  TextView action(LinearLayout l, String s, boolean on, Runnable fn) {
    TextView v = txt(l, s, 14, on ? white : green);
    v.setGravity(17);
    v.setMinHeight(dp(48));
    bg(v, on ? green : pale, 12);
    v.setOnClickListener(z -> fn.run());
    return v;
  }

  LinearLayout panel(int color) {
    LinearLayout l = layout(false);
    int p = dp(12);
    l.setPadding(p, p, p, p);
    bg(l, color, 18);
    LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
    lp.topMargin = p;
    body.addView(l, lp);
    return l;
  }

  String cash(long v) {
    return String.format(Locale.US, "%,.2f", v / 100.0);
  }

  void toast(String s) {
    Toast.makeText(this, s, Toast.LENGTH_LONG).show();
  }

  public void onCreate(Bundle b) {
    super.onCreate(b);
    getWindow().setStatusBarColor(ink);
    getWindow().setNavigationBarColor(white);
    prefs = getSharedPreferences("local", 0);

    db = openOrCreateDatabase("pocket", 0, null);
    db.execSQL(
        "CREATE TABLE IF NOT EXISTS bills(book TEXT,id TEXT,d TEXT,v INTEGER,m TEXT,c TEXT,PRIMARY"
            + " KEY(book,id))");
    db.execSQL("CREATE TABLE IF NOT EXISTS labels(book TEXT,id TEXT,PRIMARY KEY(book,id))");
    db.execSQL("CREATE TRIGGER IF NOT EXISTS unlabel AFTER DELETE ON bills BEGIN DELETE FROM labels WHERE book=old.book AND id=old.id; END");
    setupCash();
    month =
        YearMonth.parse(
            prefs.getString(
                book + "month", YearMonth.now().toString()));
    if (b != null) tab = b.getInt("tab");
    show();
  }

  protected void onSaveInstanceState(Bundle b) {
    super.onSaveInstanceState(b);
    b.putInt("tab", tab);
  }

  protected void onDestroy() {
    db.close();
    super.onDestroy();
  }

  String[] where() {
    return new String[] {book, month + "%"};
  }

  String[] categories={"生活费","兼职工资","实习工资","工资","奖学金","助学金","红包","二手出售","利息","其他转入","AA 回款"};
  void setupCash(){
    db.execSQL("create table if not exists earnings(book text,id text,d text,v integer,m text,c text,n text,primary key(book,id))");
    db.execSQL("create table if not exists splits(book text,k integer,id text,g text,off integer,n text,primary key(book,k,id))");
    db.execSQL("create view if not exists net8 as select b.rowid as seq,b.book,b.id,b.d,b.v-ifnull(s.off,0) as v,b.m,b.c from bills b left join splits s on s.book=b.book and s.k=0 and s.id=b.id where b.v>ifnull(s.off,0)");
  }
  boolean linked(int k,String id){
    try(Cursor q=db.rawQuery("select 1 from splits where book=? and k="+k+" and id=?",new String[]{book,id})){return q.moveToFirst();}
  }
  void cashInfo(LinearLayout hero){
    long inc=0,back=0;
    try(Cursor q=db.rawQuery("select e.v,e.c,s.g from earnings e left join splits s on e.book=s.book and s.k=1 and e.id=s.id where e.book=? and e.d like ?",where())){
      while(q.moveToNext())if(!q.isNull(2)||q.getString(1).equals("AA 回款"))back+=q.getLong(0);else inc+=q.getLong(0);
    }
    txt(hero,"收入 ¥"+cash(inc)+"    AA 收回 ¥"+cash(back),14,white);
  }
  AlertDialog form8(String t,LinearLayout l,String yes){
    ScrollView sv=new ScrollView(this);sv.addView(l);l.setPadding(dp(18),dp(8),dp(18),dp(12));
    return new AlertDialog.Builder(this).setTitle(t).setView(sv).setNegativeButton("返回",null).setPositiveButton(yes,null).show();
  }
  void income8(String[] r){
    LinearLayout l=layout(false);
    txt(l,"金额（元）",14,green);EditText v=input(l,r==null?"":decimal(Long.parseLong(r[2])));v.setInputType(8194);
    txt(l,"收入类别 · 点选或直接输入",14,green);EditText cat=input(l,r==null?"生活费":r[4]);cat.setSelectAllOnFocus(true);
    LinkedHashSet<String> opts=new LinkedHashSet<>(Arrays.asList(categories));
    try(Cursor q=db.rawQuery("select distinct c from earnings where book=?",new String[]{book})){while(q.moveToNext())opts.add(q.getString(0));}
    String[] names=opts.toArray(new String[0]);
    action(l,"选择已有类别",false,()->new AlertDialog.Builder(this).setItems(names,(d,i)->cat.setText(names[i])).show());
    txt(l,"日期 · 年-月-日",14,green);EditText day=input(l,r==null?(month.equals(YearMonth.now())?LocalDate.now():month.atDay(1)).toString():r[1]);
    txt(l,"付款方（选填）",14,green);EditText m=input(l,r==null?"":r[3]);
    txt(l,"说明（选填）",14,green);EditText note=input(l,r==null?"":r[5]);
    txt(l,"AA 回款不计入收入，关联后抵扣原消费。",13,muted);
    AlertDialog dlg=form8(r==null?"新增收入":"修改收入",l,"保存");
    if(r!=null)action(l,"删除收入",false,()->new AlertDialog.Builder(this).setMessage("删除这一笔收入？").setPositiveButton("删除",(x,y)->{db.delete("earnings","book=? and id=?",new String[]{book,r[0]});dlg.dismiss();show();}).setNegativeButton("取消",null).show());
    dlg.getButton(-1).setOnClickListener(z->{
      String c=cat.getText().toString().trim(); long amount; LocalDate dt;
      try{amount=cents(v.getText().toString());dt=LocalDate.parse(day.getText().toString().trim());if(amount<=0||dt.isAfter(LocalDate.now())||dt.getYear()<1900||c.isEmpty()||c.length()>24)throw new Exception();}
      catch(Exception e){toast("请检查金额、日期和类别（1–24 字），日期不可晚于今天");return;}
      db.execSQL("insert or replace into earnings values(?,?,?,?,?,?,?)",new Object[]{book,r==null?UUID.randomUUID().toString():r[0],dt.toString(),amount,m.getText().toString().trim(),c,note.getText().toString().trim()});
      month=YearMonth.from(dt);dlg.dismiss();tab=1;show();
    });
  }
  void incomes8(){
    ArrayList<String[]> rows=new ArrayList<>();ArrayList<String> lines=new ArrayList<>();Map<String,Long> sums=new LinkedHashMap<>();
    try(Cursor q=db.rawQuery("select e.id,e.d,e.v,e.m,e.c,e.n,s.g from earnings e left join splits s on e.book=s.book and s.k=1 and e.id=s.id where e.book=? and e.d like ? order by e.d desc,e.rowid desc",where())){
      while(q.moveToNext()){
        String[] r=new String[7];for(int i=0;i<7;i++)r[i]=q.getString(i);rows.add(r);
        String c=r[6]==null?r[4]:"AA 回款";long v=q.getLong(2);
        sums.put(c,v+sums.getOrDefault(c,0L));lines.add(r[1]+"   ¥"+cash(v)+"   "+c+"\n"+r[3]+"  "+r[5]);
      }
    }
    StringBuilder info=new StringBuilder(month+" · 收入与回款\n");
    for(String c:sums.keySet())info.append(c+" ¥"+cash(sums.get(c))+"  ");
    if(rows.isEmpty()){income8(null);return;}
    new AlertDialog.Builder(this).setTitle(info.toString().length()>90?month+" · 收入与回款":info.toString()).setItems(lines.toArray(new String[0]),(d,i)->{
      if(rows.get(i)[6]!=null)toast("请先撤销 AA 结算");else income8(rows.get(i));
    }).setPositiveButton("新增收入",(d,i)->income8(null)).setNegativeButton("返回",null).show();
  }
  class Split8 {
    ArrayList<String[]> selected=new ArrayList<>();long[] total=new long[2];TextView info;EditText memo;
    void update(){info.setText("垫付 ¥"+cash(total[0])+"    收回 ¥"+cash(total[1])+"\n自己承担 ¥"+cash(total[0]-total[1])+"   ·   已选 "+selected.size()+" 笔");}
    void select(int k){
      ArrayList<String[]> rs=new ArrayList<>();ArrayList<String> lines=new ArrayList<>();
      try(Cursor q=db.rawQuery("select b.id,b.d,b.m,b.v,b.c from "+(k==0?"bills":"earnings")+" b where b.book=? and not exists(select 1 from splits s where s.book=b.book and s.k="+k+" and s.id=b.id) order by (b.d like ?) desc,b.d desc,b.rowid desc",where())){
        while(q.moveToNext()){rs.add(new String[]{""+k,q.getString(0),q.getString(3)});lines.add(q.getString(1)+"  ¥"+cash(q.getLong(3))+"  "+q.getString(4)+"\n"+q.getString(2));}
      }
      if(rs.isEmpty()){toast(k==0?"请先记下消费":"请先新增或导入收入");return;}
      boolean[] flags=new boolean[rs.size()];Set<String> old=new HashSet<>();
      for(String[] r:selected)if(r[0].equals(""+k))old.add(r[1]);
      for(int i=0;i<flags.length;i++)flags[i]=old.contains(rs.get(i)[1]);
      new AlertDialog.Builder(Main.this).setTitle("可跨月选择 · 本月优先").setMultiChoiceItems(lines.toArray(new String[0]),flags,(d,i,b)->flags[i]=b).setPositiveButton("选好了",(d,i)->{
        selected.removeIf(r->r[0].equals(""+k));total[k]=0;
        for(int j=0;j<flags.length;j++)if(flags[j]){selected.add(rs.get(j));total[k]+=Long.parseLong(rs.get(j)[2]);}update();
      }).setNegativeButton("取消",null).show();
    }
    void open(){
      LinearLayout l=layout(false);info=txt(l,"",17,green);update();
      action(l,"1   选择垫付消费",true,()->select(0));action(l,"2   选择收到的回款",false,()->select(1));
      memo=input(l,"");memo.setHint("活动名称（选填）");
      txt(l,"按每笔付款占比分摊，抵扣原消费月份。回款不计收入，原流水保留。",14,muted);
      AlertDialog dlg=form8("AA 结算",l,"确认关联");
      action(l,"查看记录与撤销",false,()->undo8(dlg));
      dlg.getButton(-1).setOnClickListener(x->{
        long a=total[0],b=total[1];if(b<=0||b>a){toast("请选消费和回款，回款不能大于垫付");return;}
        String g=UUID.randomUUID().toString();long sum=0,prior=0;
        db.beginTransaction();
        try{for(String[] r:selected){
          long off=0;
          if(r[0].equals("0")){
            sum+=Long.parseLong(r[2]);long next=BigDecimal.valueOf(sum).multiply(BigDecimal.valueOf(b)).divide(BigDecimal.valueOf(a),0,java.math.RoundingMode.HALF_UP).longValueExact();
            off=next-prior;prior=next;
          }
          db.execSQL("insert into splits values(?,?,?,?,?,?)",new Object[]{book,r[0],r[1],g,off,memo.getText().toString()});
        }db.setTransactionSuccessful();}finally{db.endTransaction();}
        dlg.dismiss();show();toast("已结算，自付 ¥"+cash(a-b));
      });
    }
  }
  void undo8(AlertDialog parent){
    ArrayList<String> ids=new ArrayList<>(),lines=new ArrayList<>();
    try(Cursor q=db.rawQuery("select s.g,s.n,sum(s.off),group_concat(b.d||' '||b.m||' ¥'||printf('%.2f',b.v/100.0),char(10)) from splits s join (select 0 k,book,id,d,m,v from bills union all select 1,book,id,d,m,v from earnings) b using(k,book,id) where s.book=? group by s.g order by max(s.rowid) desc",new String[]{book})){
      while(q.moveToNext()){ids.add(q.getString(0));lines.add(q.getString(1)+"  已收回 ¥"+cash(q.getLong(2))+"\n"+q.getString(3));}
    }
    if(ids.isEmpty()){toast("还没有结算记录");return;}
    new AlertDialog.Builder(this).setTitle("点击记录可撤销").setItems(lines.toArray(new String[0]),(d,i)->new AlertDialog.Builder(this).setMessage("撤销整组关联，恢复原金额和收入分类？").setPositiveButton("撤销",(u,j)->{db.delete("splits","book=? and g=?",new String[]{book,ids.get(i)});parent.dismiss();show();}).setNegativeButton("取消",null).show()).show();
  }


  void show() {
    prefs.edit().putString("book", book).putString(book + "month", month.toString()).apply();
    root = layout(false);
    root.setBackgroundColor(0xfff1f6f3);
    LinearLayout head = layout(true);
    root.addView(head);
    head.setPadding(dp(12), dp(8), dp(12), 0);
    txt(head, "钱途有量", 21, ink);
    action(head,"回到本月",false,()->{month=YearMonth.now();show();});
    LinearLayout months = layout(true);
    root.addView(months);
    action(
        months,
        "‹ 上月",
        false,
        () -> {
          month = month.minusMonths(1);
          show();
        });
    action(
        months,
        month.toString(),
        false,
        () ->
            new DatePickerDialog(
                    this,
                    (v, y, m, d) -> {
                      month = YearMonth.of(y, m + 1);
                      show();
                    },
                    month.getYear(),
                    month.getMonthValue() - 1,
                    1)
                .show());
    action(
        months,
        "下月 ›",
        false,
        () -> {
          month = month.plusMonths(1);
          show();
        });
    scroll = new ScrollView(this);
    root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
    body = layout(false);
    scroll.addView(body);
    body.setPadding(dp(13), 0, dp(13), dp(20));
    LinearLayout nav = layout(true);
    root.addView(nav);
    String[] titles = {"看板", "账单", "＋记账", "分析", "预算"};
    for (int i = 0; i < 5; i++) {
      int j = i;
      action(
          nav,
          titles[i],
          tab == i,
          () -> {
            if (j == 2) new AlertDialog.Builder(this).setItems(new String[]{"记支出","记收入"},(d,choice)->{if(choice==0)edit(null);else income8(null);}).show();
            else {
              tab = j;
              show();
            }
          });
    }
    setContentView(root);
    ArrayList<String[]> rows = new ArrayList<>();
    long total = 0;
    long[] daily = new long[month.lengthOfMonth()];
    Map<String, Long> sums = new HashMap<>();
    try (Cursor q =
        db.rawQuery(
            "SELECT id,d,v,m,c FROM net8 WHERE book=? AND d LIKE ? ORDER BY d DESC,seq DESC",
            where())) {
      while (q.moveToNext()) {
        String[] r = new String[5];
        for (int i = 0; i < 5; i++) r[i] = q.getString(i);
        rows.add(r);
        long v = q.getLong(2);
        total += v;
        daily[Integer.parseInt(r[1].substring(8)) - 1] += v;
        sums.put(r[4], sums.getOrDefault(r[4], 0L) + v);
      }
    }
    boolean planned=prefs.contains(book + month + "cap");
    long cap = prefs.getLong(book + month + "cap", 0),
        save = prefs.getLong(book + month + "save", 0),
        left = cap - save - total;
    LinearLayout hero = panel(ink);
    txt(hero, book + "账本    /    月自付     ·     " + rows.size() + " 笔", 13, 0xffb2e6cf);
    txt(hero, "¥ " + cash(total), 31, white);
    if(!planned) txt(hero,"本月尚未设置预算",15,white); else txt(hero, (left >= 0 ? "预算可用    " : "超出预算    ") + cash(Math.abs(left)) + " 元", 15, white);
    cashInfo(hero);
    if(tab==0 && book.equals("个人") && rows.isEmpty()){
      txt(body,"本月暂无支出 · 账本保存在本机，卸载前请先导出明细。",13,muted);
      action(body,"导入第一份账单",true,()->file(false));
    }
    if (tab == 1) {
      LinearLayout tools = panel(white);
      LinearLayout cashRow=layout(true);tools.addView(cashRow);
      action(cashRow,"＋收入",false,()->income8(null));action(cashRow,"收入明细",false,this::incomes8);action(cashRow,"AA 结算",true,()->new Split8().open());
      action(tools, "导入微信、支付宝或银行卡账单", true, () -> file(false));
      action(tools, "自动分类关键词", false, this::rules);
      action(
          tools,
          covered(month) ? "撤销本月完整确认" : "确认本月账单完整",
          false,
          () -> {
            if (!month.isBefore(YearMonth.now())) {
              toast("仅能确认已结束的月份");
              return;
            }
            prefs.edit().putBoolean(book + "ok" + month, !covered(month)).apply();
            show();
          });
      if (!rows.isEmpty())
        action(
            tools,
            "筛选支出类别",
            false,
            () ->
                new AlertDialog.Builder(this)
                    .setItems(
                        cats,
                        (d, j) -> {
                          ArrayList<String[]> filtered = new ArrayList<>();
                          for (String[] r : rows) if (r[4].equals(cats[j])) filtered.add(r);
                          if (filtered.isEmpty()) toast("本月该类别暂无支出");
                          else choose(filtered, cats[j]);
                        })
                    .show());
      if(!rows.isEmpty())action(tools,"核对「其他」中的餐饮",false,()->reviewFood(rows));
      if(!rows.isEmpty())action(tools,"批量改类别",false,()->bulk(rows,true,null,()->show()));
      action(tools, "导出原始支出 CSV", false, () -> file(true));
      txt(tools, "支持 CSV、XLSX、文字 PDF。点击账单可修改或删除。导出文件含商户和金额，请妥善保存。", 13, muted);
      list(rows, 0);
      return;
    }
    if (tab == 4) {
      LinearLayout l = panel(white);
      txt(l, "本月计划", 19, ink);
      txt(l, "生活费（元）", 14, muted);
      EditText a = input(l, planned ? decimal(cap) : "");
      txt(l, "希望存下（元）", 14, muted);
      EditText b = input(l, decimal(save));
      action(
          l,
          "保存本月计划",
          true,
          () -> {
            try {
              long x = cents(a.getText().toString()), z = cents(b.getText().toString());
              if (z > x) throw new Exception();
              prefs
                  .edit()
                  .putLong(book + month + "cap", x)
                  .putLong(book + month + "save", z)
                  .apply();
              show();
              toast("计划已更新");
            } catch (Exception e) {
              toast("请输入有效金额，储蓄不能超过生活费");
            }
          });
      if(!planned){txt(l,"保存后可查看分类预算建议和可支出金额。",14,muted);return;}
      txt(l, "可支出上限  ¥ " + cash(cap - save) + "\n已扣除储蓄目标。计划只对当前账本和月份生效。", 14, muted);
      action(l, "固定开销与分类底线", false, () -> planEditor(cap - save));
      action(l, "分类预算建议与月度回测", false, () -> history(cap - save));

      return;
    }
    if (tab == 3) {
      LinearLayout a = panel(white);
      txt(a, "消费分析与预测", 18, ink);
      action(a, "训练模型 · 比较四种预测方法", true, () -> train());
      action(a, "跨月对比", false, this::periods);
    }
    if (rows.isEmpty()) {
      LinearLayout l = panel(white);
      txt(l, "这个月还没有记录", 19, ink);
      action(l, "＋ 记下第一笔", true, () -> edit(null));
      action(l, "导入账单", false, () -> file(false));
      return;
    }
    if (tab == 3) {
      analysis(rows, daily);
      compareMonths(sums);
    }
    LinearLayout l = panel(white);
    txt(l, "每日支出   /   元", 18, ink);
    long max = 1;
    for (long v : daily) max = Math.max(max, v);
    final long peak = max;
    l.addView(
        new View(this) {
          protected void onDraw(Canvas c) {
            Paint p = new Paint();
            float w = (float) getWidth() / daily.length;
            for (int i = 0; i < daily.length; i++) {
              p.setColor(daily[i] == peak ? 0xffeb994b : green);
              c.drawRect(
                  i * w,
                  getHeight() * (1 - daily[i] / (float) peak),
                  i * w + w * .75f,
                  getHeight(),
                  p);
            }
          }
        },
        -1,
        dp(98));
    txt(
        l,
        "1 日               峰值 " + cash(peak) + " 元               " + daily.length + " 日",
        13,
        muted);
    LinearLayout cat = panel(white);
    txt(cat, "消费构成   /   点击查看明细", 17, ink);
    ArrayList<String> keys = new ArrayList<>(sums.keySet());
    keys.sort((a, b) -> Long.compare(sums.get(b), sums.get(a)));
    for (String k : keys) {
      long v = sums.get(k);
      int pct = (int) Math.round(v * 100.0 / total);
      TextView t = txt(cat, k + "     " + pct + "%        ¥ " + cash(v), 16, ink);
      ProgressBar bar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
      bar.setProgress(pct);
      bar.setProgressTintList(android.content.res.ColorStateList.valueOf(green));
      cat.addView(bar, -1, dp(9));
      t.setOnClickListener(
          z -> {
            ArrayList<String[]> subset = new ArrayList<>();
            for (String[] r : rows) if (r[4].equals(k)) subset.add(r);
            choose(subset, k);
          });
    }
  }

  void choose(ArrayList<String[]> rows, String title) {
    String[] items = new String[rows.size()];
    for (int i = 0; i < items.length; i++) items[i] = label(rows.get(i));
    new AlertDialog.Builder(this)
        .setTitle(title)
        .setItems(items, (d, j) -> edit(rows.get(j)))
        .show();
  }

  String label(String[] r) {
    return r[1].substring(5) + "   " + r[4] + "   ¥" + cash(Long.parseLong(r[2])) + "\n" + r[3];
  }

  void list(ArrayList<String[]> rows, int start) {
    LinearLayout l = panel(white);
    for (int i = start; i < Math.min(start + 35, rows.size()); i++) {
      String[] r = rows.get(i);
      TextView t = txt(l, label(r), 15, ink);
      if (i % 2 == 0) bg(t, pale, 8);
      t.setOnClickListener(z -> edit(r));
    }
    if (start + 35 < rows.size())
      action(
          l,
          "加载更多",
          false,
          () -> {
            l.removeViewAt(l.getChildCount() - 1);
            list(rows, start + 35);
          });
  }

  EditText input(LinearLayout l, String s) {
    EditText e = new EditText(this);
    e.setSingleLine();
    e.setText(s);
    e.setTextSize(16);
    l.addView(e, -1, -2);
    return e;
  }

  static String decimal(long v) {
    return BigDecimal.valueOf(v, 2).toPlainString();
  }

  static long cents(String s) {
    if (!s.trim().matches("[0-9]{1,8}(\\.[0-9]{1,2})?")) throw new IllegalArgumentException();
    return new BigDecimal(s.trim()).movePointRight(2).longValueExact();
  }

  void edit(String[] r) {
    if(r!=null&&linked(0,r[0])){toast("已扣除 AA 回款，修改前请先撤销结算");return;}
    LinearLayout l = layout(false);
    l.setPadding(dp(18), 0, dp(18), 0);
    EditText a = input(l, r == null ? "" : decimal(Long.parseLong(r[2])));
    a.setHint("支出金额（元）");
    a.setInputType(8194);
    EditText m = input(l, r == null ? "" : r[3]);
    m.setHint("商户或备注（选填）");
    Spinner s = new Spinner(this);
    s.setAdapter(
        new ArrayAdapter<String>(this, android.R.layout.simple_spinner_dropdown_item, cats));
    l.addView(s, -1, dp(48));
    if (r != null) s.setSelection(Math.max(0, Arrays.asList(cats).indexOf(r[4])));
    LocalDate day =
        r != null
            ? LocalDate.parse(r[1])
            : month.equals(YearMonth.now()) ? LocalDate.now() : month.atDay(1);
    TextView date = txt(l, day.toString() + "", 17, green);
    date.setOnClickListener(
        z ->
            new DatePickerDialog(
                    this,
                    (v, y, mo, d) -> date.setText(LocalDate.of(y, mo + 1, d).toString()),
                    day.getYear(),
                    day.getMonthValue() - 1,
                    day.getDayOfMonth())
                .show());
    AlertDialog.Builder b =
        new AlertDialog.Builder(this)
            .setTitle(book + "账本 · " + (r == null ? "记支出" : "修改支出"))
            .setView(l)
            .setNegativeButton("取消", null)
            .setPositiveButton("保存", null);
    if (r != null)
      b.setNeutralButton(
          "删除",
          (dd, j) ->
              new AlertDialog.Builder(this)
                  .setMessage("确定删除此笔支出？")
                  .setPositiveButton(
                      "删除",
                      (d, i) -> {
                        dirty(r[1]);
                        db.delete("bills", "book=? AND id=?", new String[] {book, r[0]});
                        show();
                      })
                  .setNegativeButton("取消", null)
                  .show());
    AlertDialog dialog = b.show();
    dialog
        .getButton(-1)
        .setOnClickListener(
            z -> {
              long v;
              try {
                v = cents(a.getText().toString());
                if (v == 0) throw new Exception();
              } catch (Exception e) {
                a.setError("请输入正数，最多两位小数");
                return;
              }
              String dt = date.getText().toString();
              String editedId=r==null?UUID.randomUUID().toString():r[0];
              db.execSQL(
                  "INSERT OR REPLACE INTO bills VALUES(?,?,?,?,?,?)",
                  new Object[] {
                    book,
                    editedId,
                    dt,
                    v,
                    m.getText().toString().trim(),
                    s.getSelectedItem().toString()
                  });
              mark(book,editedId);
              dirty(dt);
              if (r != null) dirty(r[1]);
              month = YearMonth.parse(dt.substring(0, 7));
              dialog.dismiss();
              show();
            });
  }

  void analysis(ArrayList<String[]> rows, long[] daily) {
    long sum = 0;
    double sq = 0;
    for (long a : daily) {
      sum += a;
      sq += (double) a * a;
    }
    int divisor =
        covered(month) ? daily.length : (int) Arrays.stream(daily).filter(x -> x > 0).count();
    double mean = sum / (double) Math.max(1, divisor);
    LinearLayout l = panel(white);
    txt(l, "本月波动", 18, ink);
    try (Cursor q =
        db.rawQuery(
            "SELECT sum(v) FROM net8 WHERE book=? AND d LIKE ?",
            new String[] {book, month.minusMonths(1) + "%"})) {
      q.moveToFirst();
      long old = q.getLong(0);
      txt(
          l,
          old == 0 ? "暂无上月记录" : (sum >= old ? "比上月多 " : "比上月少 ") + cash(Math.abs(sum - old)) + " 元",
          16,
          green);
    }
    txt(
        l,
        (covered(month) ? "按完整月份计算\n日均 " : "月份未确认，仅统计有支出的日子\n日均 ")
            + cash(Math.round(mean))
            + " 元   标准差 "
            + cash(Math.round(Math.sqrt(Math.max(0, sq / Math.max(1, divisor) - mean * mean))))
            + " 元",
        14,
        muted);
    double ref = 0;
    boolean ok = true;
    for (int t = 1; t <= 3; t++) {
      YearMonth ym = month.minusMonths(t);
      if (!covered(ym)) {
        ok = false;
        break;
      }
      for (long x : byMonth(ym).values()) ref += x / 3.0;
    }
    if (ok && ref > 0) {
      ArrayList<String[]> high = new ArrayList<>();
      for (String[] r : rows)
        if ((r[4].equals("餐饮")
                || r[3].matches("(?i).*(古驰|香奈儿|爱马仕|路易威登|gucci|chanel|hermes|vuitton).*"))
            && Long.parseLong(r[2]) >= ref * .2) high.add(r);
      if (high.size() > 0)
        action(
            l, "餐饮或品牌单笔达到前三月月均的 20% · " + high.size() + " 笔", false, () -> choose(high, "历史对比提醒"));
    }
    if (rows.size() >= 8) {
      long[] v = new long[rows.size()];
      int i = 0;
      for (String[] r : rows) v[i++] = Long.parseLong(r[2]);
      Arrays.sort(v);
      double max = limit(v);
      ArrayList<String[]> odd = new ArrayList<>();
      for (String[] r : rows)
        if (quant(v, .75) > quant(v, .25) && Long.parseLong(r[2]) > max) odd.add(r);
      txt(l, "大额提醒   ·   " + odd.size() + " 笔", 17, amber);
      txt(
          l,
          quant(v, .75) <= quant(v, .25)
              ? "四分位距为零，本月未作单笔异常判定。"
              : "单笔超过 " + cash(Math.round(max)) + " 元。本月上四分位数加 1.5 倍四分位距，仅提醒核对。",
          14,
          muted);
      if (odd.size() > 0) action(l, "查看大额支出", false, () -> choose(odd, "大额支出"));
    } else txt(l, "至少 8 笔才能筛查大额支出", 14, muted);
    LocalDate end = month.atEndOfMonth();
    if (!end.isBefore(LocalDate.now())) end = LocalDate.now().minusDays(1);
    end = end.minusDays(end.getDayOfWeek().getValue() % 7);
    long[] weeks = new long[4];
    try (Cursor q =
        db.rawQuery(
            "SELECT d,v FROM net8 WHERE book=? AND d BETWEEN ? AND ?",
            new String[] {book, end.minusDays(27).toString(), end.toString()})) {
      while (q.moveToNext())
        weeks[(int) ((end.toEpochDay() - LocalDate.parse(q.getString(0)).toEpochDay()) / 7)] +=
            q.getLong(1);
    }
    LinearLayout f = panel(white);
    txt(f, "所选月末的四周均值参考", 18, ink);
    txt(f, "按已记账数据计算，不要求月份完整。截至 " + end + " 的四个完整周（周一至周日）", 13, muted);
    long total = 0;
    for (long w : weeks) {
      if (w == 0) {
        txt(f, "四周中有整周没有记录，暂不估计。", 14, muted);
        return;
      }
      total += w;
    }
    txt(f, "¥ " + cash(Math.round(total / 4.0)), 24, green);
    txt(
        f,
        "四周平均法   /   上周实际 ¥ "
            + cash(weeks[0])
            + "\n估计区间 "
            + end.plusDays(1)
            + " 至 "
            + end.plusDays(7)
            + "，缺失记录可能使估计偏低。",
        14,
        muted);
  }

  static double quant(long[] a, double p) {
    double x = (a.length - 1) * p;
    int i = (int) x;
    return a[i] + (a[i + 1] - a[i]) * (x - i);
  }

  static double limit(long[] a) {
    return 2.5 * quant(a, .75) - 1.5 * quant(a, .25);
  }

  void file(boolean export) {
    pickTrial(export);
  }
  void pickTrial(boolean export) {
    Intent i = new Intent(export ? Intent.ACTION_CREATE_DOCUMENT : Intent.ACTION_OPEN_DOCUMENT);
    i.addCategory(Intent.CATEGORY_OPENABLE);
    i.setType(export ? "text/csv" : "*/*");
    if (export) i.putExtra(Intent.EXTRA_TITLE, "钱途-" + book + "-" + month + ".csv");
    try {
      startActivityForResult(i, export ? 11 : 10);
    } catch (Exception ex) {
      toast("请启用安卓文件选择器");
    }
  }

  static String[] split(String line) {
    ArrayList<String> a = new ArrayList<>();
    StringBuilder b = new StringBuilder();
    boolean quoted = false;
    for (int i = 0; i < line.length(); i++) {
      char ch = line.charAt(i);
      if (ch == '"') {
        if (quoted && i + 1 < line.length() && line.charAt(i + 1) == '"') {
          b.append(ch);
          i++;
        } else quoted = !quoted;
      } else if (ch == ',' && !quoted) {
        a.add(b.toString().trim());
        b.setLength(0);
      } else b.append(ch);
    }
    if (quoted) throw new IllegalArgumentException();
    a.add(b.toString().trim());
    return a.toArray(new String[0]);
  }

  int skipped;

  ArrayList<String[]> read(InputStream in) throws IOException {
    ArrayList<String[]> list = new ArrayList<>();
    skipped = 0;
    try (BufferedReader b = new BufferedReader(new InputStreamReader(in, "UTF-8"))) {
      String h = b.readLine();
      if (h == null || !h.replace("\ufeff", "").trim().equals("日期,金额,商户,类别,交易单号"))
        throw new IOException();
      String s;
      int n = 0;
      while ((s = b.readLine()) != null) {
        if (++n > 10000 || s.length() > 2048) throw new IOException();
        try {
          String[] r = split(s);
          if (r.length != 5
              || r[4].isEmpty()
              || r[4].matches("^[=+@\\-].*")
              || !r[0].matches("\\d{4}-\\d{2}-\\d{2}")
              || cents(r[1]) <= 0
              || !Arrays.asList(cats).contains(r[3])) throw new IllegalArgumentException();
          LocalDate.parse(r[0]);
          list.add(r);
        } catch (Exception e) {
          skipped++;
        }
      }
    }
    return list;
  }

  int insert(ArrayList<String[]> rows, String target) {return insert(rows,target,Collections.emptySet());}
  int insert(ArrayList<String[]> rows, String target,Set<String> corrections) {
    db.beginTransaction();
    int count = 0;
    try {
      for (String[] r : rows) {
        ContentValues cv = new ContentValues();
        cv.put("book", target);
        cv.put("id", r[4]);
        cv.put("d", r[0]);
        cv.put("v", cents(r[1]));
        cv.put("m", r[2]);
        cv.put("c", r[3]);
        if (db.insertWithOnConflict("bills", null, cv, SQLiteDatabase.CONFLICT_IGNORE) != -1){
          count++;if(corrections.contains(r[4]))mark(target,r[4]);}
      }
      db.setTransactionSuccessful();
    } finally {
      db.endTransaction();
    }
    return count;
  }

  static String quote(String s) {
    if (s.matches("^[=+@\\-].*")) s = "'" + s;
    return "\"" + s.replace("\"", "\"\"") + "\"";
  }

  protected void onActivityResult(int req, int result, Intent data) {
    super.onActivityResult(req, result, data);
    if (result != RESULT_OK || data == null) return;
    try {
      if (req == 22) {
        audit(data.getData());
        return;
      }
      if (req == 21) {
        if (resultCsv == null) {
          toast("请重新发起导出");
          return;
        }
        try (Writer writer =
            new OutputStreamWriter(
                getContentResolver().openOutputStream(data.getData(), "wt"), "UTF-8")) {
          writer.write("\ufeff" + resultCsv);
        }
        resultCsv = null;
        toast("已导出");
        return;
      }
      if (req == 11) {
        try (Writer w =
                new OutputStreamWriter(
                    getContentResolver().openOutputStream(data.getData(), "wt"), "UTF-8");
            Cursor q =
                db.rawQuery(
                    "SELECT d,v,m,c,id FROM bills WHERE book=? AND d LIKE ? ORDER BY d", where())) {
          w.write("\ufeff日期,金额,商户,类别,交易单号\n");
          while (q.moveToNext())
            w.write(
                q.getString(0)
                    + ","
                    + decimal(q.getLong(1))
                    + ","
                    + quote(q.getString(2))
                    + ","
                    + q.getString(3)
                    + ","
                    + quote(q.getString(4))
                    + "\n");
        }
        toast("导出完成");
        return;
      }
      load(data.getData(), req == 12);
    } catch (Exception ex) {
      toast("保存失败，请更换目录");
    }
  }

  interface Job<T> {
    T run() throws Exception;
  }

  <T> void work(String title, Job<T> job, java.util.function.Consumer<T> done) {
    AlertDialog wait = new AlertDialog.Builder(this).setMessage(title).setCancelable(false).show();
    new Thread(
            () -> {
              try {
                T v = job.run();
                runOnUiThread(
                    () -> {
                      if (isDestroyed() || isFinishing()) return;
                      wait.dismiss();
                      done.accept(v);
                    });
              } catch (Exception | LinkageError e) {
                runOnUiThread(
                    () -> {
                      if (!isDestroyed() && !isFinishing()) {
                        wait.dismiss();
                        toast(
                            e.getMessage() != null && e.getMessage().matches(".*[一-龥].*")
                                ? e.getMessage()
                                : "文件无法读取，请使用未加密的 CSV、XLSX 或文字 PDF");
                      }
                    });
              }
            })
        .start();
  }

  byte[] bytes(android.net.Uri uri) throws Exception {
    try (InputStream s =
        uri == null ? getAssets().open("survey.csv") : getContentResolver().openInputStream(uri)) {
      ByteArrayOutputStream o = new ByteArrayOutputStream();
      byte[] buf = new byte[8192];
      int n;
      while ((n = s.read(buf)) != -1) {
        if (o.size() + n > 10000000) throw new IOException("文件超过 10 MB，请按月拆分");
        o.write(buf, 0, n);
      }
      return o.toByteArray();
    }
  }

  void load(android.net.Uri uri, boolean survey) {
    if (survey) {
      work(
          "正在比较聚类结果…",
          () -> new Models.Survey(LedgerIO.table(bytes(uri))),
          s -> group(s, s.best, 0, uri == null));
      return;
    }
    work(
        "正在本机识别流水…",
        () -> {
          byte[] raw = bytes(uri);
          LedgerIO io = new LedgerIO();
          if (new String(raw, 0, Math.min(4, raw.length), "US-ASCII").equals("%PDF")) {
            com.tom_roush.pdfbox.android.PDFBoxResourceLoader.init(getApplicationContext());
            try (com.tom_roush.pdfbox.pdmodel.PDDocument doc =
                com.tom_roush.pdfbox.pdmodel.PDDocument.load(raw)) {
              if (doc.getNumberOfPages() > 100) throw new IOException("超过 100 页，请分批导入");
              com.tom_roush.pdfbox.text.PDFTextStripper p =
                  new com.tom_roush.pdfbox.text.PDFTextStripper();
              p.setSortByPosition(true);
              io.pdf(p.getText(doc));
              if (io.good.isEmpty() && io.review.isEmpty())
                throw new IOException("未找到日期开头的流水，请使用文字版明细，扫描件暂不支持");
            }
          } else io.bills(LedgerIO.table(raw));
          return io;
        },
        this::preview);
  }

  String applyRule(String merchant, String current) {
    String prefix = "rules/" + book + "/";
    int best = 0;
    for (Map.Entry<String, ?> e : prefs.getAll().entrySet()) {
      String k = e.getKey();
      if (k.startsWith(prefix)
          && k.length() > best
          && merchant.contains(k.substring(prefix.length()))) {
        best = k.length();
        current = e.getValue().toString();
      }
    }
    return current;
  }

  String reviewId(String line) {
    return "review-"
        + UUID.nameUUIDFromBytes(line.getBytes(java.nio.charset.StandardCharsets.UTF_8));
  }

  void reviewFood(List<String[]> rows){
    ArrayList<String> ids=new ArrayList<>(), choices=new ArrayList<>();
    for(String[] r:rows){
      if(!"其他".equals(r[4]))continue;
      String word=LedgerIO.foodMatch(r[3]);
      if(word.isEmpty()||!applyRule(r[3],"餐饮").equals("餐饮"))continue;
      ids.add(r[0]);
      choices.add(r[1]+"  ¥"+cash(Long.parseLong(r[2]))+"  "+r[3]+"\n命中「"+word+"」");
    }
    if(ids.isEmpty()){toast("本月其他支出中没有匹配的餐饮商户");return;}
    boolean[] picked=new boolean[ids.size()];
    new AlertDialog.Builder(this).setTitle("勾选要改为餐饮的支出")
      .setMultiChoiceItems(choices.toArray(new String[0]),picked,(d,i,on)->picked[i]=on)
      .setNegativeButton("取消",null).setPositiveButton("改为餐饮",(d,j)->{
        int n=0;
        db.beginTransaction();
        try{
          for(int i=0;i<picked.length;i++)if(picked[i]){
            ContentValues cv=new ContentValues();cv.put("c","餐饮");
            if(db.update("bills",cv,"book=? AND id=? AND c='其他'",new String[]{book,ids.get(i)})==1){
              mark(book,ids.get(i));n++;
            }
          }
          db.setTransactionSuccessful();
        }finally{db.endTransaction();}
        show();toast("已修改 "+n+" 笔");
      }).show();
  }
  void mark(String target,String id){
    db.execSQL("INSERT OR IGNORE INTO labels VALUES(?,?)",new Object[]{target,id});
  }
  // Character bigram 1-nearest-neighbour classifier. Abstain on ties or weak matches.
  class Learner {
    Map<String,Set<String>> labels=new HashMap<>();
    Map<String,Set<String>> index=new HashMap<>();
    String clean(String m){return m.toLowerCase(Locale.ROOT).replaceAll("[\\s　·()（）-]","");}
    Set<String> grams(String m){
      Set<String> g=new HashSet<>();
      for(int i=1;i<m.length();i++)g.add(m.substring(i-1,i+1));
      return g;
    }
    Learner(){
      try(Cursor c=db.rawQuery("SELECT DISTINCT m,c FROM bills JOIN labels USING(book,id) WHERE book=?",new String[]{book})){
        while(c.moveToNext()){
          String m=clean(c.getString(0));
          if(m.length()<2||m.length()>100||m.matches("银行流水|未知商户|其他|微信支付|支付宝"))continue;
          labels.computeIfAbsent(m,k->new HashSet<>()).add(c.getString(1));
          for(String g:grams(m))index.computeIfAbsent(g,k->new HashSet<>()).add(m);
        }
      }
    }
    String predict(String text){
      String m=clean(text);
      if(m.length()>100)return null;
      Set<String> exact=labels.get(m);
      if(exact!=null)return exact.size()==1?exact.iterator().next():null;
      Set<String> g=grams(m),winners=new HashSet<>();
      if(g.size()<3)return null;
      Map<String,Integer> hits=new HashMap<>();
      for(String part:g)if(index.containsKey(part))for(String other:index.get(part))
        hits.put(other,hits.getOrDefault(other,0)+1);
      double best=.80;
      for(String other:hits.keySet()){
        if(hits.get(other)<3)continue;
        double score=2.0*hits.get(other)/(g.size()+grams(other).size());
        if(score<best)continue;
        if(score>best){winners.clear();best=score;}
        winners.addAll(labels.get(other));
      }
      return winners.size()==1?winners.iterator().next():null;
    }
  }
  void bulk(List<String[]> records, boolean saved, Set<String> corrections, Runnable refresh) {
    String[] labels=new String[records.size()];
    boolean[] selected=new boolean[records.size()];
    for(int i=0;i<labels.length;i++){
      String[] r=records.get(i);
      labels[i]=saved?r[1]+" ¥"+cash(Long.parseLong(r[2]))+" "+r[4]+"\n"+r[3]:
        r[0]+" ¥"+r[1]+" "+r[3]+"\n"+r[2];
    }
    CheckBox link=new CheckBox(this);
    link.setText("同名商户一起选（关闭可单选）");
    link.setChecked(true);
    String[] keys=new String[labels.length];
    for(int j=0;j<keys.length;j++){
      String m=records.get(j)[saved?3:2];
      keys[j]=m==null?"":java.text.Normalizer.normalize(m,java.text.Normalizer.Form.NFKC).trim().replaceAll("\\s+"," ").toLowerCase(Locale.ROOT);
    }
    Set<String> unknown=new HashSet<>(Arrays.asList("","/","-","—","未知","未知商户","银行流水","其他","微信转账","转账","二维码收款","null"));
    new AlertDialog.Builder(this).setCustomTitle(link)
      .setMultiChoiceItems(labels,selected,(d,i,on)->{
        selected[i]=on;
        if(!link.isChecked()||unknown.contains(keys[i]))return;
        ListView list=((AlertDialog)d).getListView();
        int count=0;
        for(int j=0;j<keys.length;j++)if(keys[i].equals(keys[j])){
          selected[j]=on;
          list.setItemChecked(j,on);
          count++;
        }
        if(count>1)toast((on?"已选中":"已取消")+"同名商户 "+count+" 笔");
      })
      .setNegativeButton("取消",null).setPositiveButton("选类别",(d,j)->{
        int n=0;for(boolean b:selected)if(b)n++;
        if(n==0){toast("未选中支出");return;}
        new AlertDialog.Builder(this).setTitle("将 "+n+" 笔支出改为")
          .setItems(cats,(dialog,k)->{
            if(saved)db.beginTransaction();
            try{
              for(int i=0;i<selected.length;i++)if(selected[i]){
                String[] r=records.get(i);
                if(saved){mark(book,r[0]);db.execSQL("UPDATE bills SET c=? WHERE book=? AND id=?",new Object[]{cats[k],book,r[0]});}
                else {r[3]=cats[k];corrections.add(r[4]);}
              }
              if(saved)db.setTransactionSuccessful();
            }finally{if(saved)db.endTransaction();}
            refresh.run();
            toast(saved?"已保存":"已改类别，入账勾选保持不变");
          }).show();
      }).show();
  }

  void preview(LedgerIO io) {
    Set<String> known=new HashSet<>();
    try(Cursor q=db.rawQuery("select id from earnings where book=?",new String[]{book})){while(q.moveToNext())known.add(q.getString(0));}
    io.incoming.removeIf(r->!known.add(r[4]));
    if(io.incoming.isEmpty()){previewExpense(io);return;}
    ArrayList<String> lines=new ArrayList<>();boolean[] flags=new boolean[io.incoming.size()];
    for(String[] r:io.incoming)lines.add(r[0]+"  ¥"+r[1]+"  "+r[3]+"\n"+r[2]);
    Runnable next=()->{if(!io.good.isEmpty()||!io.review.isEmpty())previewExpense(io);};
    new AlertDialog.Builder(this).setTitle("勾选要保存的收入 · 含 AA 回款").setMultiChoiceItems(lines.toArray(new String[0]),flags,(d,i,b)->flags[i]=b)
      .setNegativeButton("跳过收入",(d,i)->next.run()).setPositiveButton("保存所选收入",(d,i)->{
        db.beginTransaction();
        try{for(int j=0;j<flags.length;j++)if(flags[j]){
          String[] r=io.incoming.get(j);
          db.execSQL("insert or ignore into earnings values(?,?,?,?,?,?,?)",new Object[]{book,r[4],r[0],cents(r[1]),r[2],r[3],r[5]});
          month=YearMonth.parse(r[0].substring(0,7));
        }db.setTransactionSuccessful();}finally{db.endTransaction();}
        tab=1;show();next.run();
      }).show();
  }
  void previewExpense(LedgerIO io) {
    Set<String> ids = new HashSet<>();
    try (Cursor q = db.rawQuery("SELECT id FROM bills WHERE book=?", new String[] {book})) {
      while (q.moveToNext()) ids.add(q.getString(0));
    }
    ArrayList<String[]> a = io.good;
    int before = a.size();
    a.removeIf(r -> !ids.add(r[4]));
    int pending = io.review.size();
    io.review.removeIf(line -> ids.contains(reviewId(line)));
    int duplicates = before - a.size() + pending - io.review.size();
    if(a.isEmpty() && io.review.isEmpty()){
      new AlertDialog.Builder(this).setTitle("没有新增支出")
        .setMessage("重复 "+duplicates+" 笔，跳过 "+io.ignored+" 笔。账本没有变化。")
        .setPositiveButton("知道了",null).show();
      return;
    }
    LinearLayout box = layout(false);
    TextView info = txt(box, "", 13, ink);
    Runnable update =
        () ->
            info.setText(
                "可选 "
                    + a.size()
                    + "  •  重复 "
                    + duplicates
                    + "  •  跳过 "
                    + io.ignored
                    + "  •  待核对 "
                    + io.review.size());
    update.run();
    TextView counter=txt(box, "", 13, muted);
    String prefix = "rules/" + book + "/";
    Set<String> possible = new HashSet<>(), known = new HashSet<>();
    try (Cursor c = db.rawQuery("select d,v,m from bills where book=?", new String[] {book})) {
      while (c.moveToNext()) known.add(c.getString(0) + "|" + c.getLong(1) + "|" + c.getString(2));
    }
    Set<String> corrections=new HashSet<>(), learned=new HashSet<>();
    Learner learner=new Learner();
    Map<String, ?> all = prefs.getAll();
    for (String[] r : a) {
      int best = 0;
      for (String k : all.keySet())
        if (k.startsWith(prefix)
            && k.length() > best
            && r[2].contains(k.substring(prefix.length()))) {
          best = k.length();
          r[3] = all.get(k).toString();
        }
      if(best==0 && (r[3].equals("其他") || (learner.labels.containsKey(learner.clean(r[2])) && !LedgerIO.foodMatch(r[2]).isEmpty()))){
        String guess=learner.predict(r[2]);
        if(guess!=null&&!guess.equals(r[3])){r[3]=guess;learned.add(r[4]);}
      }
      if (known.contains(r[0] + "|" + cents(r[1]) + "|" + r[2])) possible.add(r[4]);
    }
    ListView list = new ListView(this);
    list.setChoiceMode(ListView.CHOICE_MODE_MULTIPLE);
    ArrayList<String> lines = new ArrayList<>();
    for (String[] r : a)
      lines.add(
          (possible.contains(r[4]) ? "疑似重复 " : "")
              + r[0]
              + "   ¥"
              + r[1]
              + "   "
              + r[3]+(learned.contains(r[4])?" · 学习建议":"")
              + "\n"
              + r[2]);
    list.setAdapter(
        new ArrayAdapter<String>(this, android.R.layout.simple_list_item_multiple_choice, lines));
    if (!io.review.isEmpty()) {
      TextView check = action(box, "核对未识别行并手动补录", false, () -> {});
      check.setOnClickListener(
          v ->
              new AlertDialog.Builder(this)
                  .setTitle("点击需要补录的支出")
                  .setItems(
                      io.review.toArray(new String[0]),
                      (d, j) ->
                          adjust(
                              io.review.get(j),
                              a,
                              lines,
                              (ArrayAdapter) list.getAdapter(),
                              list,
                              () -> {
                                io.review.remove(j);
                                counter.setText("已勾选 "+list.getCheckedItemCount()+" 笔入账，请核对金额及跨平台重复。");
                                update.run();
                                if (io.review.isEmpty()) check.setVisibility(View.GONE);
                              }))
                  .show());
    }
    box.addView(
        list,
        -1,
        Math.max(
            dp(95), Math.min(dp(300), getResources().getDisplayMetrics().heightPixels - dp(415))));
    for (int i = 0; i < a.size(); i++)
      list.setItemChecked(i, !possible.contains(a.get(i)[4]) && !a.get(i)[4].startsWith("auto-"));
    Runnable recount=()->counter.setText("已勾选 "+list.getCheckedItemCount()+" 笔入账。请核对金额及跨平台重复，改类别不会改变勾选。");
    recount.run();
    list.setOnItemClickListener((p,v,i,id)->recount.run());
    TextView multi=txt(box,"批量改类别  ›   无编号或疑似重复请手动勾选入账",14,ink);
    multi.setPadding(0,dp(9),0,dp(9));
    multi.setOnClickListener(v->{
      if(a.isEmpty()){toast("请先核对流水");return;}
      bulk(a,false,corrections,()->{
        for(int i=0;i<a.size();i++){
          String[] r=a.get(i);
          lines.set(i,(possible.contains(r[4])?"疑似重复 ":"")+r[0]+"   ¥"+r[1]+"   "+r[3]+"\n"+r[2]);
        }
        ((ArrayAdapter)list.getAdapter()).notifyDataSetChanged();
      });
    });
    list.setOnItemLongClickListener(
        (p, v, i, id) -> {
          String[] r = a.get(i);
          new AlertDialog.Builder(this)
              .setTitle("修改类别")
              .setItems(
                  cats,
                  (d, j) -> {
                    r[3] = cats[j];corrections.add(r[4]);
                    lines.set(i, r[0] + "   ¥" + r[1] + "   " + r[3] + "\n" + r[2]);
                    ((ArrayAdapter) list.getAdapter()).notifyDataSetChanged();
                  })
              .show();
          return true;
        });
    AlertDialog dlg =
        new AlertDialog.Builder(this)
            .setTitle(book + "账本 · 核对明细")
            .setNeutralButton("核对表", null)
            .setView(box)
            .setNegativeButton("取消", null)
            .setPositiveButton("确认导入", null)
            .show();
    dlg.getButton(-3).setText("核对表");
    dlg.getButton(-3).setVisibility(View.VISIBLE);
    dlg.getButton(-3)
        .setOnClickListener(
            z -> {
              StringBuilder data = new StringBuilder("日期,金额,商户,类别,交易单号,状态\n");
              for (int i = 0; i < a.size(); i++) {
                String[] row = a.get(i);
                data.append(
                    row[0]
                        + ","
                        + row[1]
                        + ","
                        + quote(row[2])
                        + ","
                        + row[3]
                        + ","
                        + quote(row[4])
                        + ","
                        + (list.isItemChecked(i) ? "已勾选" : "未选")
                        + "\n");
              }
              for (String line : io.review) data.append(",," + quote(line) + ",,,待核对\n");
              export("核对表", data.toString());
            });
    dlg.getButton(-1)
        .setOnClickListener(
            z -> {
              ArrayList<String[]> selected = new ArrayList<>();
              for (int i = 0; i < a.size(); i++) if (list.isItemChecked(i)) selected.add(a.get(i));
              if (selected.isEmpty()) {
                toast("请勾选要导入的支出");
                return;
              }
              dlg.dismiss();
              selected.sort((x, y) -> x[0].compareTo(y[0]));
              String target = book;
              work(
                  "保存中…",
                  () -> insert(selected, target,corrections),
                  count -> {
                    for (String[] r : selected) dirty(r[0]);
                    month = YearMonth.parse(selected.get(selected.size() - 1)[0].substring(0, 7));
                    tab = 1;
                    show();
                    toast("新增 " + count + " 笔");
                  });
            });
  }

  LinearLayout sheet(String title) {
    ScrollView sc = new ScrollView(this);
    LinearLayout l = layout(false);
    l.setPadding(dp(14), 0, dp(14), dp(12));
    sc.addView(l);
    new AlertDialog.Builder(this).setTitle(title).setView(sc).setPositiveButton("返回", null).show();
    return l;
  }

  String fmt(double d) {
    return String.format(Locale.CHINA, "%.2f", d);
  }

  void train() {
    YearMonth last = YearMonth.now().minusMonths(1);
    int search = 0;
    while (!covered(last) && search++ < 240) last = last.minusMonths(1);
    if (!covered(last)) {
      toast("请先在账单页确认完整历史月份");
      return;
    }
    YearMonth first = last;
    while (covered(first.minusMonths(1)) && first.isAfter(last.minusMonths(12)))
      first = first.minusMonths(1);
    LocalDate stop = last.atEndOfMonth();
    if (!stop.isBefore(LocalDate.now())) stop = LocalDate.now().minusDays(1);
    final LocalDate end = stop.minusDays(stop.getDayOfWeek().getValue() % 7);
    TreeMap<LocalDate, Double> days = new TreeMap<>();
    try (Cursor q =
        db.rawQuery(
            "SELECT d,sum(v) FROM net8 WHERE book=? AND d<=? GROUP BY d ORDER BY d",
            new String[] {book, end.toString()})) {
      while (q.moveToNext()) days.put(LocalDate.parse(q.getString(0)), q.getLong(1) / 100.0);
    }
    if (days.tailMap(first.atDay(1)).isEmpty()) {
      toast("没有可用于训练的历史流水");
      return;
    }
    LocalDate start = first.atDay(1);
    start = start.plusDays((8 - start.getDayOfWeek().getValue()) % 7);
    if (start.isBefore(end.minusDays(52 * 7 - 1))) start = end.minusDays(52 * 7 - 1);
    int n = (int) (end.toEpochDay() - start.toEpochDay() + 1) / 7;
    if (n < 4) {
      toast("需要至少 4 个完整周，当前 " + Math.max(n, 0) + " 周。请补充历史账单并确认完整月份。");
      return;
    }
    double[] w = new double[n];
    for (LocalDate d : days.tailMap(start).keySet())
      w[(int) (d.toEpochDay() - start.toEpochDay()) / 7] += Math.round(days.get(d) * 100);
    for (int i = 0; i < n; i++) w[i] /= 100;
    if (n < 17) {
      LinearLayout l = sheet("基础预测");
      txt(l, n + " 个完整周，机器学习至少需 17 周", 15, ink);
      txt(l, "预测周 " + end.plusDays(1) + " 起，单位元", 14, muted);
      txt(
          l,
          "上周法 "
              + fmt(w[n - 1])
              + "    四周均值 "
              + fmt((w[n - 1] + w[n - 2] + w[n - 3] + w[n - 4]) / 4),
          16,
          green);
      StringBuilder sb = new StringBuilder("周末日期,实际,上周法,四周均值\n");
      for (int i = 4; i < n; i++)
        sb.append(
            end.minusWeeks(n - 1 - i)
                + ","
                + fmt(w[i])
                + ","
                + fmt(w[i - 1])
                + ","
                + fmt((w[i - 1] + w[i - 2] + w[i - 3] + w[i - 4]) / 4)
                + "\n");
      if (n > 4) action(l, "导出两种基线回测", false, () -> export("基础回测", sb.toString()));
      return;
    }
    work(
        "按时间顺序训练并回测…",
        () -> {
          double[][] out = new double[n + 1][];
          for (int t = 16; t <= n; t++) out[t] = Models.predict(w, t);
          return out;
        },
        out -> {
          LinearLayout l = sheet("机器学习 · 每周消费预测");
          txt(l,"先看过去四周，预测下一周。每轮只用当时已有的账单训练，再与实际支出比较。",14,ink);
          txt(l,"前两项是简单估算，后两项是机器学习。看平均误差，越小越接近实际。",14,green);
          txt(l,"最近一次回测：实际 ¥"+fmt(w[n-1])+"，线性回归 ¥"+fmt(out[n-1][2])+"，随机森林 ¥"+fmt(out[n-1][3]),15,ink);
          StringBuilder sb = new StringBuilder("周末日期,实际,上周法,四周均值,线性回归,随机森林\n");
          for (int j = 4; j < n; j++) {
            sb.append(
                end.minusWeeks(n - 1 - j)
                    + ","
                    + fmt(w[j])
                    + ","
                    + fmt(w[j - 1])
                    + ","
                    + fmt((w[j - 1] + w[j - 2] + w[j - 3] + w[j - 4]) / 4)
                    + ","
                    + (j < 16 ? "," : fmt(out[j][2]) + "," + fmt(out[j][3]))
                    + "\n");
          }
          action(l, "导出逐周回测 CSV", false, () -> export("逐周回测", sb.toString()));
          txt(
              l,
              book
                  + "账本   /   "
                  + n
                  + " 个完整周，最后 "
                  + (n - 16)
                  + " 周共同回测\n预测 "
                  + end.plusDays(1)
                  + " 至 "
                  + end.plusDays(7),
              14,
              ink);
          txt(l, "取最近连续确认的月份，最多 52 周。用前四周作输入，空白周计零。", 13, muted);
          String[] names = {"上周法", "四周均值", "线性回归", "随机森林"};
          for (int j = 0; j < 4; j++) {
            double a = 0, b = 0;
            for (int t = 16; t < n; t++) {
              double e = Math.round(out[t][j] * 100) / 100.0 - w[t];
              a += Math.abs(e);
              b += e * e;
            }
            txt(l, names[j] + "  预计 ¥ " + fmt(out[n][j]), 18, green);
            txt(
                l,
                "平均误差 MAE " + fmt(a / (n - 16)) + "    RMSE " + fmt(Math.sqrt(b / (n - 16))) + " 元",
                14,
                muted);
          }
          txt(l, "MAE 是平均差多少元，RMSE 对大误差更敏感，均越低越好。随机森林使用 40 棵树。", 13, muted);
          txt(l, "逐周回测  /  实际、回归、森林", 16, ink);
          txt(l, "绿 · 实际      橙 · 线性回归      蓝 · 随机森林", 13, muted);
          View graph =
              new View(this) {
                protected void onDraw(Canvas c) {
                  Paint pen = new Paint(1);
                  pen.setStrokeWidth(dp(2));
                  int[] cl = {green, amber, 0xff5062ac};
                  double max = 1;
                  for (int i = 16; i < n; i++)
                    max = Math.max(max, Math.max(w[i], Math.max(out[i][2], out[i][3])));
                  for (int j = 0; j < 3; j++) {
                    pen.setColor(cl[j]);
                    float a = 0, b = 0;
                    for (int i = 16; i < n; i++) {
                      float x = dp(7) + (getWidth() - dp(14)) * (i - 16f) / Math.max(1, n - 17);
                      float y =
                          getHeight()
                              - (float)
                                  ((j == 0 ? w[i] : out[i][j + 1]) / max * (getHeight() - dp(12)))
                              - dp(6);
                      if (i > 16) c.drawLine(a, b, x, y, pen);
                      c.drawCircle(x, y, dp(3), pen);
                      a = x;
                      b = y;
                    }
                  }
                }
              };
          bg(graph, pale, 10);
          l.addView(graph, -1, dp(125));
          for (int i = n - 1; i >= 16; i--)
            txt(
                l,
                end.minusWeeks(n - 1 - i).toString().substring(5)
                    + "    "
                    + fmt(w[i])
                    + "    "
                    + fmt(out[i][2])
                    + "    "
                    + fmt(out[i][3]),
                13,
                green);
        });
  }

  void group(Models.Survey s, int k, int person, boolean demo) {
    Dialog dlg = new Dialog(this);
    ScrollView sc = new ScrollView(this);
    LinearLayout l = layout(false);
    l.setPadding(dp(16), dp(16), dp(16), dp(16));
    sc.addView(l);
    dlg.setContentView(sc);
    txt(l, (demo ? "模拟问卷" : "导入问卷") + " · " + s.ids.size() + " 人，排除 " + s.skipped + " 行", 18, ink);
    stats(l, s);
    txt(l, "平均月支出 ¥" + fmt(s.spend) + "    集中度 " + fmt(s.hhi), 14, muted);
    for (int h = 0; h < 2; h++)
      if (s.budget[h] > 0)
        txt(
            l,
            (h == 0 ? "有预算" : "无预算")
                + "    "
                + s.over[h]
                + "/"
                + s.budget[h]
                + " 人超支    "
                + fmt(100.0 * s.over[h] / s.budget[h])
                + "%",
            14,
            ink);
    txt(l, "K-Means 分组   /   推荐 " + (s.best + 2) + " 组", 17, ink);
    LinearLayout row = layout(true);
    l.addView(row, -1, -2);
    for (int i = 0; i < s.groups.size(); i++) {
      int j = i;
      action(
          row,
          "" + (i + 2),
          i == k,
          () -> {
            dlg.dismiss();
            group(s, j, person, demo);
          });
    }
    Models.Groups g = s.groups.get(k);
    txt(l, "轮廓系数 " + fmt(g.score) + "    组内平方和 " + fmt(g.inertia), 14, muted);
    int[] colors = {green, amber, 0xff5062ac, 0xffb24170, 0xff87711e, 0xff32788d};
    View plot =
        new View(this) {
          protected void onDraw(Canvas c) {
            Paint p = new Paint(1);
            double max = .01;
            for (double[] xy : s.points)
              max = Math.max(max, Math.max(Math.abs(xy[0]), Math.abs(xy[1])));
            for (int i = 0; i < s.ids.size(); i++) {
              float x = (float) ((.5 + .43 * s.points[i][0] / max) * getWidth()),
                  y = (float) ((.5 - .43 * s.points[i][1] / max) * getHeight());
              if (i == person) {
                p.setColor(ink);
                c.drawCircle(x, y, dp(9), p);
                p.setColor(white);
                c.drawCircle(x, y, dp(7), p);
              }
              p.setColor(colors[g.labels[i]]);
              c.drawCircle(x, y, dp(4), p);
            }
          }
        };
    bg(plot, pale, 12);
    l.addView(plot, -1, dp(182));
    txt(l, "PCA 投影 · 每点一人，圈出选中编号", 13, muted);
    for (int i = 0; i < g.count.length; i++)
      txt(l, "●  第 " + (i + 1) + " 组    " + g.count[i] + " 人", 14, colors[i]);
    action(
        l,
        "选择编号 " + s.ids.get(person) + "   /   第 " + (g.labels[person] + 1) + " 组",
        true,
        () ->
            new AlertDialog.Builder(this)
                .setItems(
                    s.ids.toArray(new String[0]),
                    (d, j) -> {
                      dlg.dismiss();
                      group(s, k, j, demo);
                    })
                .show());
    txt(l, "类别      个人 %      同组 %      全体 %", 14, ink);
    for (int j = 0; j < 6; j++)
      txt(
          l,
          LedgerIO.cats[j]
              + "       "
              + fmt(s.shares[person][j] * 100)
              + "       "
              + fmt(g.means[g.labels[person]][j] * 100)
              + "       "
              + fmt(s.avg[j] * 100),
          14,
          ink);
    action(l, "返回", false, dlg::dismiss);
    dlg.show();
    dlg.getWindow().setLayout(-1, -1);
  }

  Map<String, Long> byMonth(YearMonth ym) {
    Map<String, Long> sums = new HashMap<>();
    try (Cursor q =
        db.rawQuery(
            "SELECT c,sum(v) FROM net8 WHERE book=? AND d LIKE ? GROUP BY c",
            new String[] {book, ym + "%"})) {
      while (q.moveToNext()) sums.put(q.getString(0), q.getLong(1));
    }
    return sums;
  }

  void compareMonths(Map<String, Long> current) {
    LinearLayout l = panel(white);
    txt(l, "比上月多花在哪", 18, ink);
    Map<String, Long> prev = byMonth(month.minusMonths(1));
    if (prev.isEmpty()) {
      txt(l, "上月没有记录", 14, muted);
      return;
    }
    List<String> order = new ArrayList<>(Arrays.asList(cats));
    Map<String, Long> delta = new HashMap<>();
    for (String c : cats) delta.put(c, current.getOrDefault(c, 0L) - prev.getOrDefault(c, 0L));
    order.sort((a, b) -> Long.compare(delta.get(b), delta.get(a)));
    for (String c : order) {
      long v = delta.get(c);
      if (v != 0)
        txt(
            l,
            c
                + "    "
                + cash(prev.getOrDefault(c, 0L))
                + " → "
                + cash(current.getOrDefault(c, 0L))
                + "    "
                + (v > 0 ? "+" : "")
                + cash(v),
            14,
            v > 0 ? amber : green);
    }
    txt(l, "仅比较已记支出。月份未结束时，差额会继续变化。", 13, muted);
  }

  void history(long available) {
    LinearLayout l = sheet("历史支出与分类预算");
    TreeMap<YearMonth, Long> actual = new TreeMap<>();
    try (Cursor q =
        db.rawQuery(
            "SELECT substr(d,1,7),sum(v) FROM net8 WHERE book=? AND substr(d,1,7)<=? GROUP BY"
                + " substr(d,1,7)",
            new String[] {book, month.toString()})) {
      while (q.moveToNext()) {
        YearMonth ym = YearMonth.parse(q.getString(0));
        if (covered(ym) && ym.isBefore(YearMonth.now())) actual.put(ym, q.getLong(1));
      }
    }
    txt(l, "本月分类建议", 17, ink);
    long[] avg = new long[cats.length];
    int n = 0;
    for (YearMonth ym : actual.descendingKeySet()) {
      if (!ym.isBefore(month)) continue;
      Map<String, Long> hist = byMonth(ym);
      for (int j = 0; j < avg.length; j++) avg[j] += hist.getOrDefault(cats[j], 0L);
      txt(l, "参考 " + ym, 13, muted);
      if (++n >= 3) break;
    }
    if (n == 0) txt(l, "请到账单页确认已结束月份的账单完整。", 14, muted);
    else {
      long sum = 0;
      for (int j = 0; j < avg.length; j++) {
        avg[j] = Math.round(avg[j] / (double) n);
        sum += avg[j];
      }
      long target = Math.min(available, sum), left = target;
      double[] fraction = new double[avg.length];
      long[] plan = new long[avg.length];
      for (int j = 0; j < avg.length && sum > 0; j++) {
        double exact = avg[j] * (double) target / sum;
        plan[j] = (long) exact;
        fraction[j] = exact - plan[j];
        left -= plan[j];
      }
      while (left-- > 0) {
        int b = 0;
        for (int j = 1; j < avg.length; j++) if (fraction[j] > fraction[b]) b = j;
        plan[b]++;
        fraction[b] = -1;
      }
      txt(l, "按最近已确认的历史月均值分配，超出可用额时按比例缩减。请确认这些月份没有漏记。", 13, muted);
      for (int j = 0; j < avg.length; j++)
        txt(l, cats[j] + "   月均 " + cash(avg[j]) + "   建议 " + cash(plan[j]), 14, green);
      txt(l, "未分配 ¥ " + cash(available - target), 15, ink);
    }
    txt(l, "月度回测", 18, ink);
    txt(l, "月份       实际 / 上月法 / 前两月均值法", 13, muted);
    int t = 0;
    StringBuilder monthly = new StringBuilder("月份,实际,上月法,两月均值\n");
    double a = 0, b = 0;
    for (YearMonth ym : actual.keySet()) {
      Long prev = actual.get(ym.minusMonths(1)), older = actual.get(ym.minusMonths(2));
      if (prev == null || older == null) continue;
      long avg2 = Math.round((older + prev) / 2.0), v = actual.get(ym);
      monthly.append(ym + "," + decimal(v) + "," + decimal(prev) + "," + decimal(avg2) + "\n");
      a += Math.abs(v - prev);
      b += Math.abs(v - avg2);
      t++;
      txt(l, ym + "   " + cash(v) + " / " + cash(prev) + " / " + cash(avg2), 13, ink);
    }
    if (t > 0) action(l, "导出月度回测", false, () -> export("月度回测", monthly.toString()));
    txt(
        l,
        t == 0 ? "需要连续三个已确认的月份" : "平均绝对误差    " + fmt(a / t / 100) + " / " + fmt(b / t / 100) + " 元",
        14,
        green);
  }

  void adjust(
      String line,
      ArrayList<String[]> rows,
      ArrayList<String> lines,
      ArrayAdapter adapter,
      ListView list,
      Runnable onAdded) {
    LinearLayout l = layout(false);
    txt(l, line, 14, ink);
    String day = "";
    try {
      day = LedgerIO.day(line);
    } catch (Exception ignored) {
    }
    EditText d = input(l, day);
    d.setHint("日期 YYYY-MM-DD");
    EditText v = input(l, "");
    v.setHint("确认是支出后输入金额（不填余额）");
    v.setInputType(8194);
    EditText m = input(l, "");
    m.setHint("商户或摘要");
    AlertDialog dlg =
        new AlertDialog.Builder(this)
            .setTitle("手动核对支出")
            .setView(l)
            .setPositiveButton("加入预览", null)
            .setNegativeButton("返回", null)
            .show();
    dlg.getButton(-1)
        .setOnClickListener(
            z -> {
              try {
                String a = Main.decimal(Main.cents(v.getText().toString())),
                    dt = LocalDate.parse(d.getText().toString()).toString(),
                    name = m.getText().toString().trim();
                if (a.equals("0.00") || name.isEmpty()) throw new Exception();
                String id =
                    "review-"
                        + UUID.nameUUIDFromBytes(
                            line.getBytes(java.nio.charset.StandardCharsets.UTF_8));
                for (String[] r : rows)
                  if (r[4].equals(id)) {
                    toast("这行已经在预览中");
                    return;
                  }
                try (Cursor q =
                    db.rawQuery(
                        "SELECT 1 FROM bills WHERE book=? AND id=?", new String[] {book, id})) {
                  if (q.moveToFirst()) {
                    toast("此行已入账");
                    return;
                  }
                }
                String c = applyRule(name, LedgerIO.category(name));
                rows.add(new String[] {dt, a, name, c, id});
                lines.add(dt + "   ¥" + a + "   " + c + "\n" + name);
                adapter.notifyDataSetChanged();
                list.setItemChecked(rows.size() - 1, true);
                list.setSelection(rows.size() - 1);
                onAdded.run();
                dlg.dismiss();
              } catch (Exception e) {
                toast("请核对日期、正数金额和商户");
              }
            });
  }

  String resultCsv;

  void export(String name, String text) {
    resultCsv = text;
    try {
      startActivityForResult(
          new Intent(Intent.ACTION_CREATE_DOCUMENT)
              .addCategory(Intent.CATEGORY_OPENABLE)
              .setType("text/csv")
              .putExtra(Intent.EXTRA_TITLE, name + ".csv"),
          21);
    } catch (Exception e) {
      toast("请启用系统文件管理器");
    }
  }

  void rules() {
    String key = "rules/" + book + "/";
    ScrollView sc=new ScrollView(this);
    LinearLayout l=layout(false);
    l.setPadding(dp(16),dp(6),dp(16),dp(8));
    sc.addView(l);
    txt(l, "仅用于之后导入的商户名，优先匹配最长的词。", 14, muted);
    EditText word = input(l, "");
    word.setHint("例如 校园便利店");
    Spinner sp = new Spinner(this);
    sp.setAdapter(
        new ArrayAdapter<String>(this, android.R.layout.simple_spinner_dropdown_item, cats));
    l.addView(sp, -1, dp(48));
    LinearLayout list = layout(false);
    Runnable[] refresh = new Runnable[1];
    refresh[0] =
        () -> {
          list.removeAllViews();
          for (Map.Entry<String, ?> e : prefs.getAll().entrySet())
            if (e.getKey().startsWith(key)) {
              String k = e.getKey();
              action(
                  list,
                  k.substring(key.length()) + " → " + e.getValue() + "   删除",
                  false,
                  () -> {
                    prefs.edit().remove(k).apply();
                    refresh[0].run();
                    toast("已删除");
                  });
            }
        };
    action(
        l,
        "保存关键词",
        true,
        () -> {
          String w = word.getText().toString().trim();
          if (w.isEmpty()) {
            toast("请填写关键词");
            return;
          }
          prefs.edit().putString(key + w, cats[sp.getSelectedItemPosition()]).apply();
          word.setText("");
          refresh[0].run();
        });
    txt(l,"本机学习 · 已学习 "+new Learner().labels.size()+" 个商户。手动改类并保存后，下次导入会给未识别的相似商户建议类别。关键词优先。",13,muted);
    action(l,"清除学习记录",false,()->new AlertDialog.Builder(this).setTitle("清除本账本的学习记录？")
      .setMessage("账单和关键词都会保留。").setNegativeButton("取消",null)
      .setPositiveButton("清除",(d,i)->{db.delete("labels","book=?",new String[]{book});toast("已清除，下次打开可查看");}).show());
    l.addView(list);
    refresh[0].run();
    AlertDialog dlg=new AlertDialog.Builder(this).setTitle("自动分类 · "+book).setView(sc).setPositiveButton("返回",null).create();
    word.setInputType(android.text.InputType.TYPE_CLASS_TEXT);
    word.setSingleLine(true);
    dlg.show();
    dlg.getWindow().clearFlags(WindowManager.LayoutParams.FLAG_ALT_FOCUSABLE_IM);
    dlg.getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
    word.setOnClickListener(v->{
      word.requestFocus();
      ((android.view.inputmethod.InputMethodManager)getSystemService(INPUT_METHOD_SERVICE)).showSoftInput(word,0);
    });
  }

  boolean covered(YearMonth ym) {
    return prefs.getBoolean(
        book + "ok" + ym,
        false);
  }

  void dirty(String day) {
    prefs.edit().putBoolean(book + "ok" + day.substring(0, 7), false).apply();
  }

  String dailySpread(YearMonth ym) {
    long total = 0;
    int n = 0;
    double sq = 0;
    try (Cursor q =
        db.rawQuery(
            "select sum(v) from net8 where book=? and d like ? group by d",
            new String[] {book, ym + "%"})) {
      while (q.moveToNext()) {
        long x = q.getLong(0);
        n++;
        total += x;
        sq += (double) x * x;
      }
    }
    if (covered(ym)) n = ym.lengthOfMonth();
    return ym
        + "   "
        + (n < 2
            ? "数据不足"
            : fmt(Math.sqrt(Math.max(0, sq / n - Math.pow((double) total / n, 2))) / 100) + " 元")
        + (covered(ym) ? "（完整月）" : "（有支出日）");
  }

  void periods() {
    ArrayList<String> months = new ArrayList<>();
    try (Cursor c =
        db.rawQuery(
            "SELECT DISTINCT substr(d,1,7) FROM bills WHERE book=? ORDER BY 1 DESC",
            new String[] {book})) {
      while (c.moveToNext()) months.add(c.getString(0));
    }
    if (months.size() < 2) {
      toast("需要两个有支出的月份");
      return;
    }
    LinearLayout l = sheet("跨月比较");
    Spinner[] pick = new Spinner[2];
    for (int j = 0; j < 2; j++) {
      txt(l, j == 0 ? "基准月" : "对比月", 14, muted);
      pick[j] = new Spinner(this);
      pick[j].setAdapter(
          new ArrayAdapter<String>(this, android.R.layout.simple_spinner_dropdown_item, months));
      pick[j].setSelection(1 - j);
      l.addView(pick[j], -1, dp(45));
    }
    TextView result = txt(l, "", 15, ink);
    action(
        l,
        "对比各类支出",
        true,
        () -> {
          YearMonth a = YearMonth.parse((String) pick[0].getSelectedItem()),
              b = YearMonth.parse((String) pick[1].getSelectedItem());
          Map<String, Long> x = byMonth(a), y = byMonth(b);
          String text =
              (covered(a) && covered(b) ? "已确认两个月份" : "有未确认月份，仅比较已记支出")
                  + "\n分类    基准 → 对比     差额\n";
          long sum = 0;
          for (String c : cats) {
            long u = x.getOrDefault(c, 0L), v = y.getOrDefault(c, 0L);
            sum += v - u;
            text +=
                c
                    + "   "
                    + cash(u)
                    + " → "
                    + cash(v)
                    + "   "
                    + (v > u ? "+" : "")
                    + cash(v - u)
                    + "\n";
          }
          result.setText(
              text + "合计变化 " + cash(sum) + " 元\n日支出标准差\n" + dailySpread(a) + "\n" + dailySpread(b));
        });
  }

  void stats(LinearLayout l, Models.Survey s) {
    int n = s.ids.size(), yes = s.over[0] + s.over[1];
    double chi = 0;
    boolean enough = true;
    for (int i = 0; i < 2; i++)
      for (int j = 0; j < 2; j++) {
        double expected = s.budget[i] * (j == 0 ? yes : n - yes) / (double) n;
        if (expected < 5) {
          enough = false;
          continue;
        }
        int obs = j == 0 ? s.over[i] : s.budget[i] - s.over[i];
        double diff = Math.max(0, Math.abs(obs - expected) - .5);
        chi += diff * diff / expected;
      }
    double x = Math.sqrt(chi / 2),
        t = 1 / (1 + .3275911 * x),
        p =
            (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - .284496736) * t
                    + .254829592)
                * t
                * Math.exp(-x * x);
    txt(
        l,
        enough
            ? String.format(Locale.CHINA, "预算与超支 · 校正卡方 %.2f，p = %.4f。仅检验关联。", chi, p)
            : "期望人数不足 5，仅展示比例。",
        13,
        muted);
    StringBuilder csv = new StringBuilder("组数,组内平方和,轮廓系数\n");
    for (Models.Groups g : s.groups)
      csv.append(g.count.length + "," + g.inertia + "," + g.score + "\n");
    action(l, "导出聚类指标", false, () -> export("聚类比较", csv.toString()));
  }

  void planEditor(long available) {
    LinearLayout l = sheet("分类底线和固定开销");
    String key = book + "limit" + month;
    txt(l, "可支出 " + cash(available) + " 元。下方勾选固定项并填写每类最低开销。其余资金按最近三个已确认历史月份的支出比例分配。", 14, muted);
    long[] past = new long[7];
    int samples = 0;
    for (int j = 1; j <= 120 && samples < 3; j++) {
      YearMonth ym = month.minusMonths(j);
      if (!covered(ym)) continue;
      Map<String, Long> h = byMonth(ym);
      for (int i = 0; i < 7; i++) past[i] += h.getOrDefault(cats[i], 0L);
      samples++;
    }
    txt(l, "参考 " + samples + " 个月，无历史时剩余资金留作机动。", 13, muted);
    CheckBox[] lock = new CheckBox[7];
    EditText[] floor = new EditText[7];
    Map<String, Long> spent = byMonth(month);
    for (int i = 0; i < 7; i++) {
      LinearLayout row = layout(true);
      l.addView(row);
      lock[i] = new CheckBox(this);
      lock[i].setText(cats[i] + " 固定");
      lock[i].setChecked(prefs.getBoolean(key + "L" + i, false));
      row.addView(lock[i]);
      floor[i] = input(row, decimal(prefs.getLong(key + "F" + i, 0)));
      floor[i].setInputType(8194);
    }
    TextView result = txt(l, "", 14, ink);
    Runnable run =
        () -> {
          try {
            long[] v = new long[7];
            long sum = 0, weight = 0;
            for (int i = 0; i < 7; i++) {
              v[i] = cents(floor[i].getText().toString());
              sum += v[i];
              if (!lock[i].isChecked()) weight += past[i];
            }
            if (sum > available) {
              result.setText("最低开销超出可用额 " + cash(sum - available) + " 元，请调整。");
              return;
            }
            long left = available - sum;
            SharedPreferences.Editor pref = prefs.edit();
            String text = "类别    计划 / 实际 / 剩余（元）\n";
            for (int i = 0; i < 7; i++) {
              pref.putLong(key + "F" + i, v[i]).putBoolean(key + "L" + i, lock[i].isChecked());
              if (!lock[i].isChecked() && weight > 0) {
                long x = Math.round(left * (double) past[i] / weight);
                v[i] += x;
                weight -= past[i];
                left -= x;
              }
              long paid = spent.getOrDefault(cats[i], 0L);
              text +=
                  cats[i]
                      + "    "
                      + cash(v[i])
                      + " / "
                      + cash(paid)
                      + " / "
                      + cash(v[i] - paid)
                      + "\n";
              pref.putLong(key + "C" + i, v[i]);
            }
            pref.apply();
            result.setText(text + "机动 " + cash(left) + " 元");
          } catch (Exception e) {
            toast("请检查金额");
          }
        };
    action(l, "保存并查看执行情况", true, run);
    if (prefs.contains(key + "C0")) {
      String text = "已保存的分配 / 目前剩余\n";
      for (int i = 0; i < 7; i++) {
        long x = prefs.getLong(key + "C" + i, 0);
        text +=
            cats[i] + "    " + cash(x) + " / " + cash(x - spent.getOrDefault(cats[i], 0L)) + "\n";
      }
      result.setText(text);
    }
  }

  void lab() {
    LinearLayout l = sheet("SQL 清洗实验");
    txt(l, "独立运行，不会修改账本。相同编号在不同账本中分别计算。", 14, muted);
    action(l, "运行 5,651 条压力样本", true, () -> audit(null));
    action(
        l,
        "导入脱敏实验 CSV 或 XLSX",
        false,
        () -> {
          try {
            startActivityForResult(
                new Intent(Intent.ACTION_OPEN_DOCUMENT)
                    .addCategory(Intent.CATEGORY_OPENABLE)
                    .setType("*/*"),
                22);
          } catch (Exception e) {
            toast("请启用文件选择器");
          }
        });
    action(
        l,
        "下载实验原始流水",
        false,
        () -> {
          try {
            export("实验流水", new String(sampleBytes(), "UTF-8").replace("\ufeff", ""));
          } catch (Exception e) {
            toast("读取失败");
          }
        });
    action(
        l,
        "下载问卷模板",
        false,
        () -> {
          try {
            export("问卷模板", new String(bytes(null), "UTF-8").replace("\ufeff", ""));
          } catch (Exception e) {
            toast("读取失败");
          }
        });
  }

  byte[] sampleBytes() throws IOException {
    try (InputStream in = getAssets().open("stress.csv");
        ByteArrayOutputStream o = new ByteArrayOutputStream()) {
      byte[] b = new byte[8192];
      int n;
      while ((n = in.read(b)) > 0) o.write(b, 0, n);
      return o.toByteArray();
    }
  }

  class Audit {
    StringBuilder clean = new StringBuilder("行号,账本,日期,金额,商户,处理结果\n");
    Map<String, Integer> counts = new LinkedHashMap<>();
    Map<String, Long> amounts = new TreeMap<>();
    Map<String, List<String>> examples = new HashMap<>();
    StringBuilder data = new StringBuilder("行号,账本,日期,金额,商户,处理结果\n");
    int n;

    Audit(List<String[]> input) throws Exception {
      try (SQLiteDatabase tmp = SQLiteDatabase.create(null)) {
        tmp.execSQL(
            "create table raw(seq integer primary key,book text,d text,v integer,m text,note"
                + " text,dir text,status text,kind text,id text)");
        tmp.beginTransaction();
        String[] h = null;
        int index = 0;
        String[] names = {
          "匿名账本编号|账本编号",
          "交易时间|交易日期|时间|日期",
          "金额(元)|金额|交易金额",
          "交易对方|商户|商户名称",
          "商品|商品说明|用途|备注",
          "收/支|收支|收支方向",
          "当前状态|交易状态|状态",
          "交易类型|交易分类|类型",
          "交易单号|交易订单号|交易编号|订单号"
        };
        try {
          for (String[] row : input) {
            index++;
            if (h == null) {
              for (int j = 0; j < row.length; j++) row[j] = LedgerIO.norm(row[j]);
              if (!LedgerIO.field(row, row, names[1]).isEmpty()
                  && !LedgerIO.field(row, row, names[2]).isEmpty()
                  && !LedgerIO.field(row, row, names[5]).isEmpty()) h = row;
              continue;
            }
            Object[] values = new Object[10];
            values[0] = index;
            for (int j = 0; j < 9; j++) values[j + 1] = LedgerIO.field(h, row, names[j]);
            if (values[1].equals("")) values[1] = "默认账本";
            try {
              values[2] = LedgerIO.day((String) values[2]);
            } catch (Exception e) {
              values[2] = null;
            }
            try {
              values[3] = cents(LedgerIO.amount((String) values[3]));
            } catch (Exception e) {
              values[3] = null;
            }
            tmp.execSQL("insert into raw values(?,?,?,?,?,?,?,?,?,?)", values);
          }
          if (h == null) throw new IOException("需要日期、金额、收支方向和商户列");
          tmp.setTransactionSuccessful();
        } finally {
          tmp.endTransaction();
        }
        tmp.execSQL(
            "create table decisions as select *,case when d is null then '日期无效' when v is null or"
                + " v<=0 then '金额无效' when dir not in ('支出','收入','不计收支','/') then '收支方向待核对' when"
                + " kind like '%退款%' or status='已退款' then '退款或已退款交易' when dir!='支出' then '非支出流水'"
                + " when kind like '%转账%' or kind like '%红包%' or kind like '%群收款%' or kind like"
                + " '%充值%' or kind like '%提现%' or kind like '%还款%' or kind like '%零钱通%' then '资金划转'"
                + " when status not in ('','/','支付成功','交易成功','已支付','交易完成') then '交易状态待核对' when m in"
                + " ('','/') and note in ('','/') then '缺少商户和用途' else '计入消费' end verdict from raw");
        tmp.execSQL("create index dedup on decisions(book,id,verdict,seq)");
        try (Cursor q =
            tmp.rawQuery(
                "select seq,book,d,v,m,case when verdict='计入消费' and id not in ('','/') and"
                    + " seq>(select min(b.seq) from decisions b where b.id=a.id and b.book=a.book"
                    + " and b.verdict=a.verdict) then '交易编号重复' else verdict end from decisions a"
                    + " order by seq",
                null)) {
          while (q.moveToNext()) {
            n++;
            String result = q.getString(5), account = q.getString(1);
            counts.put(result, counts.getOrDefault(result, 0) + 1);
            if (result.equals("计入消费"))
              amounts.put(account, amounts.getOrDefault(account, 0L) + q.getLong(3));
            String line =
                q.getInt(0)
                    + ","
                    + quote(account)
                    + ","
                    + (q.isNull(2) ? "" : q.getString(2))
                    + ","
                    + (q.isNull(3) ? "" : decimal(q.getLong(3)))
                    + ","
                    + quote(q.getString(4))
                    + ","
                    + result;
            data.append(line).append("\n");
            if (result.equals("计入消费")) clean.append(line).append("\n");
            List<String> rows = examples.computeIfAbsent(result, k -> new ArrayList<>());
            if (rows.size() < 25) rows.add(line);
          }
        }
      }
    }
  }

  void audit(android.net.Uri uri) {
    work(
        "正在逐笔检查并在 SQLite 内去重…",
        () -> new Audit(LedgerIO.table(uri == null ? sampleBytes() : bytes(uri))),
        a -> {
          LinearLayout l = sheet("SQL 清洗结果");
          int ok = a.counts.getOrDefault("计入消费", 0);
          txt(
              l,
              a.n + " 条 → " + ok + " 条   " + fmt(100.0 * ok / Math.max(1, a.n)) + "%",
              18,
              green);
          txt(l, "点击原因查看前 25 条。保留率只表示入选比例。", 13, muted);
          action(l, "导出有效支出", false, () -> export("清洗后消费明细", a.clean.toString()));
          action(l, "导出全部清洗记录", true, () -> export("清洗结果", a.data.toString()));
          for (String k : a.counts.keySet())
            action(
                l,
                k + "    " + a.counts.get(k),
                false,
                () ->
                    new AlertDialog.Builder(this)
                        .setTitle(k)
                        .setItems(a.examples.get(k).toArray(new String[0]), null)
                        .show());
          for (String k : a.amounts.keySet())
            txt(l, k + "    ¥ " + cash(a.amounts.get(k)), 14, ink);
        });
  }
}










