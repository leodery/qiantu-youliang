package cn.qiantu.pocket;

import java.io.*;
import java.nio.charset.*;
import java.time.*;
import java.util.*;
import java.util.regex.*;
import java.util.zip.*;
import javax.xml.parsers.*;
import org.xml.sax.*;
import org.xml.sax.helpers.DefaultHandler;

class LedgerIO {
  static String[] cats = {"餐饮", "交通", "购物", "娱乐", "生活", "学习"};
  static String[] terms = {
    "食堂|餐厅|外卖|咖啡|奶茶|饭|面馆|水果|小吃|美团|饿了么|早餐",
    "地铁|交通|公交|滴滴|打车|火车|单车|铁路",
    "淘宝|天猫|京东|拼多多|服装|鞋店|购物",
    "游戏|电影|视频|娱乐|桌游|体育馆",
    "电费|水费|话费|便利店|超市|日用",
    "打印|图文|课程|教材|书店|文具"
  };

  // Snapshot of the desktop merchant_terms dining rows plus mobile aliases.
  static final String[] foodWords={"姐妹俩快餐盖饭","武风武汉热干面","西南村社区食堂","阿姐厨房排骨饭","久久鸭脖凉菜","四季鲜水果店","恩福来涮羊肉","梁氏韩国料理","等你下课西餐","美幸日式小厨","马大姐鱼米线","南大肉夹馍","叶记螺蛳粉","大王烤冷面","大理寺米线","小敏家炸鸡","山西麻辣拌","惠民水果店","抚顺麻辣拌","日新面包店","炼炼串串香","章鱼小丸子","老城里锅贴","老陶包子铺","良心饺子馆","贵阳糯米饭","陶师傅快餐","高记好食汇","龙美水果店","学府果园","库迪咖啡","手工饺子","手撕鸡架","正新鸡排","沪上阿姨","清雅饭庄","煎饼果子","王记炸串","瑞幸咖啡","美团外卖","老王豆皮","老陶包子","蜜雪冰城","过桥米线","麻辣香锅","三明治","串串香","包子铺","川味居","悦面馆","星巴克","水果店","水果铺","海底捞","涮羊肉","烤冷面","热干面","煲仔饭","牛肉面","甜啦啦","百果园","米粉店","糖葫芦","糯米饭","肉夹馍","肯德基","螺蛳粉","面包店","饺子馆","饿了么","饿了吗","鸡公煲","麦当劳","麻辣拌","麻辣烫","凉皮","包子","咖啡","外卖","奶茶","寿司","小吃","快餐","拉面","早点","早餐","水果","汉堡","火锅","炸串","炸鸡","烤串","烤肉","烧烤","烧饼","烧麦","盖饭","米线","豆浆","锅贴","面馆","食堂","餐厅","餐饮","餐馆","饭店","饺子","馄饨","鲜果","鸡排","鸭脖"};
  static String foodMatch(String text){
    String value=norm(text);
    for(String word:foodWords)if(value.contains(word))return word;
    return "";
  }
  static String category(String s) {
    if(!foodMatch(s).isEmpty())return "餐饮";
    for (int i = 0; i < 6; i++) if (s.matches(".*(" + terms[i] + ").*")) return cats[i];
    return "其他";
  }

  static String norm(String s) {
    return s.replaceAll("[\\s\\uFEFF\"　]", "").replace('（', '(').replace('）', ')');
  }

  static String field(String[] h, String[] r, String keys) {
    for (String k : keys.split("\\|"))
      for (int j = 0; j < h.length && j < r.length; j++)
        if (h[j].equals(k) && !r[j].trim().isEmpty()) return r[j].trim();
    return "";
  }

  static ArrayList<String[]> table(byte[] raw) throws Exception {
    if (raw.length > 2 && raw[0] == 80 && raw[1] == 75) return excel(raw);
    String text = new String(raw, "UTF-8");
    if (text.indexOf('\ufffd') >= 0) text = new String(raw, "GB18030");
    ArrayList<String[]> out = new ArrayList<>();
    for (String s : text.split("\\r?\\n")) {
      if (out.size() >= 10000 || s.length() > 8192) throw new IOException("文件超过 1 万行或单行过长");
      if (!s.trim().isEmpty()) out.add(s.contains(",") ? Main.split(s) : s.split("\t", -1));
    }
    return out;
  }

  static ArrayList<String[]> excel(byte[] raw) throws Exception {
    HashMap<String, byte[]> files = new HashMap<>();
    int size = 0;
    try (ZipInputStream z = new ZipInputStream(new ByteArrayInputStream(raw))) {
      ZipEntry ent;
      while ((ent = z.getNextEntry()) != null) {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] a = new byte[8192];
        int n;
        while ((n = z.read(a)) != -1) {
          if ((size += n) > 24000000) throw new IOException("解压后超过 24 MB");
          out.write(a, 0, n);
        }
        if (ent.getName().matches("xl/(sharedStrings|worksheets/sheet1).xml"))
          files.put(ent.getName(), out.toByteArray());
      }
    }
    ArrayList<String[]> rows = new ArrayList<>();
    ArrayList<String> shared = new ArrayList<>();
    if (!files.containsKey("xl/worksheets/sheet1.xml")) throw new IOException("请用未加密的 XLSX 第一张工作表");
    for (String path : new String[] {"xl/sharedStrings.xml", "xl/worksheets/sheet1.xml"}) {
      byte[] xml = files.get(path);
      if (xml == null) continue;
      if (new String(xml, "UTF-8").contains("<!DOCTYPE")) throw new IOException("工作表不支持 DTD");
      SAXParserFactory f = SAXParserFactory.newInstance();
      f.setNamespaceAware(true);
      f.newSAXParser()
          .parse(
              new ByteArrayInputStream(xml),
              new DefaultHandler() {
                StringBuilder val = new StringBuilder();
                String mode;
                boolean take;
                int col;
                String[] row;

                public InputSource resolveEntity(String a, String b) throws SAXException {
                  throw new SAXException();
                }

                public void startElement(String uri, String name, String q, Attributes a)
                    throws SAXException {
                  if (name.equals("row")) {
                    if (rows.size() >= 10000) throw new SAXException();
                    row = new String[64];
                    Arrays.fill(row, "");
                    col = 0;
                  }
                  if (name.equals("si") || name.equals("c")) val.setLength(0);
                  if (name.equals("c")) {
                    mode = a.getValue("t");
                    String ref = a.getValue("r");
                    if (ref != null) {
                      col = 0;
                      for (char c : ref.toCharArray())
                        if (c >= 'A' && c <= 'Z') col = 26 * col + c - 64;
                      col--;
                    }
                  }
                  if (name.equals("v") || name.equals("t")) take = true;
                }

                public void characters(char[] a, int i, int n) {
                  if (take) val.append(a, i, n);
                }

                public void endElement(String uri, String name, String q) {
                  if (name.equals("v") || name.equals("t")) take = false;
                  if (name.equals("si")) shared.add(val.toString());
                  if (name.equals("c") && row != null && col >= 0 && col < 64) {
                    String s = val.toString();
                    row[col++] =
                        "s".equals(mode) && !s.isEmpty()
                            ? shared.get(Integer.parseInt(s))
                            : s.trim();
                  }
                  if (name.equals("row")) rows.add(row);
                }
              });
    }
    return rows;
  }

  static final Pattern DATE = Pattern.compile("^(\\d{4})[-/.年]?(\\d{1,2})[-/.月]?(\\d{1,2})(?!\\d)");

  static String day(String s) {
    Matcher m = DATE.matcher(s);
    if (!s.matches("\\d{5}(\\.\\d+)?") && m.find())
      return LocalDate.of(
              Integer.parseInt(m.group(1)),
              Integer.parseInt(m.group(2)),
              Integer.parseInt(m.group(3)))
          .toString();
    if (s.matches("\\d{5}(\\.\\d+)?"))
      return LocalDate.of(1899, 12, 30).plusDays((long) Double.parseDouble(s)).toString();
    throw new IllegalArgumentException();
  }

  static String amount(String s) {
    return s.replaceAll("[¥￥,元\\s]", "").replace('−', '-').replace('－', '-').replace('＋', '+');
  }

  ArrayList<String[]> good = new ArrayList<>();
  ArrayList<String> review = new ArrayList<>();
  ArrayList<String[]> incoming=new ArrayList<>();
  int ignored;
  HashMap<String, Integer> counts = new HashMap<>();

  void add(String d, String a, String m, String c, String id) {
    String v = amount(a).replaceFirst("^[+-]", "");
    long cents = Main.cents(v);
    if (cents <= 0) throw new IllegalArgumentException();
    if (id.isEmpty() || id.equals("/") || id.matches(".*[Ee][+\\-]?[0-9]+") && id.contains(".")) {
      String key = d + "|" + cents + "|" + m;
      int n = counts.getOrDefault(key, 0) + 1;
      counts.put(key, n);
      id = "auto-" + UUID.nameUUIDFromBytes((key + "|" + n).getBytes(StandardCharsets.UTF_8));
    }
    if (!Arrays.asList(cats).contains(c) && !c.equals("其他")) c = category(m + " " + c);
    good.add(new String[] {d, Main.decimal(cents), m, c, id});
  }

  void bills(List<String[]> data) throws Exception {
    String[] h = null;
    String dates = "日期|交易时间|交易日期|交易日|记账日期|交易日期时间|入账日期",
        amounts = "金额|金额(元)|交易金额|交易金额(元)|发生额|交易金额(人民币)",
        debits = "支出金额|支出金额(元)|借方发生额|借方金额|支出|支出(元)";
    for (String[] r : data) {
      if (h == null) {
        for (int j = 0; j < r.length; j++) r[j] = norm(r[j]);
        if (!field(r, r, dates).isEmpty() && !field(r, r, amounts + "|" + debits).isEmpty()) h = r;
        continue;
      }
      String d = field(h, r, dates),
          m = field(h, r, "商户|交易对方|对方户名|对方名称|交易摘要|摘要|商户名称|对方账户名称"),
          c = field(h, r, "类别|交易分类|交易类型"),
          note = field(h, r, "商品|商品说明|商品名称|备注|摘要"),
          type = field(h, r, "收/支|收支|收支类型|借贷标志|借贷方向|交易方向|收支方向|收支标志"),
          status = field(h, r, "当前状态|交易状态|状态"),
          id = field(h, r, "交易单号|交易订单号|交易号|订单号|流水号|交易流水号|银行流水号"),
          debit = field(h, r, debits),
          a = amount(debit.isEmpty() ? field(h, r, amounts) : debit);
      String credit=amount(field(h,r,"贷方发生额|贷方金额|收入金额|收入"));
      if(type.matches("收入|贷.*|转入|收|入|C")||(!credit.isEmpty()&&credit.matches(".*[1-9].*")&&debit.matches("[0.]*"))){
        if(!(status+c+note+field(h,r,"用途类型")).matches(".*(退款|还款|失败|撤销|关闭|未支付|提现|充值|理财|待收|退回|零钱通).*")&&status.matches("|/|成功|支付成功|交易成功|已收钱|已收款|已转账|已存入零钱|已完成|正常|已入账|交易完成|已支付")){
          try{
            String value=credit.matches(".*[1-9].*")?credit:a;
            String cat="其他转入";
            for(String word:new String[]{"生活费","奖学金","助学金","兼职","实习","工资","红包","利息","二手出售"})if((c+note).contains(word)){cat=word.matches("兼职|实习")?word+"工资":word;break;}
            add(day(d),value,m.isEmpty()?note:m,"其他",id);
            String[] row=Arrays.copyOf(good.remove(good.size()-1),6);row[3]=cat;row[5]=note;incoming.add(row);
          }catch(Exception e){ignored++;}
        }else ignored++;
        continue;
      }
      if(Arrays.asList(h).contains("金额候选") && Arrays.asList(h).contains("原文")){
        String raw=field(h,r,"原文"), purpose=field(h,r,"用途类型");
        if(type.equals("收入")||purpose.matches("转账|还款|退款")){ignored++;continue;}
        Matcher dc=Pattern.compile("^(.+?)\\s+([DC])\\s+([0-9,]+\\.\\d{2})\\s+[-+]?[0-9,]+\\.\\d{2}$").matcher(raw);
        if(dc.matches() && dc.group(2).equals("C") && !type.equals("支出")){
          ignored++;
          continue;
        }
        if(dc.matches() && dc.group(2).equals("D") && (type.matches("待核对|支出|"))){
          if(a.isEmpty())a=dc.group(3).replace(",","");
          if(m.isEmpty())m=dc.group(1).replaceFirst("^\\S+\\s+","").replaceFirst("\\s+网上支付$","");
          type="支出";
        }
        if(!type.equals("支出")||a.isEmpty()||raw.matches(".*(退款|还款|转账|取现|撤销|失败).*")){
          review.add(raw.isEmpty()?d+" "+m+" "+a:raw);continue;
        }
        if(m.isEmpty())m="银行流水";
      }
      String brief = d + " " + m + " " + a + " " + status + " " + id;
      if (type.matches("收入|贷.*|转入|不计收支|其他|收|入") || status.matches(".*(失败|关闭|撤销|已退款|退款成功|未支付).*")) {
        ignored++;
        continue;
      }
      if (a.isEmpty() && !field(h, r, "贷方发生额|贷方金额|收入金额|收入").isEmpty()) {
        ignored++;
        continue;
      }
      if (d.isEmpty() && a.isEmpty()) {
        ignored++;
        continue;
      }
      try {
        boolean standard = norm(String.join(",", h)).startsWith("日期,金额,商户,类别,交易单号");
        if ((!standard
                && !status.isEmpty()
                && !status.matches("/|成功|支付成功|交易成功|已支付|交易完成|已完成|正常|已入账|已收钱|扣款成功|消费成功"))
            || (!standard
                && (status + c + note + m)
                    .matches(".*(退款|退货|提现|取现|转账|还款|理财|充值|撤销|待支付|红包|零钱通|群收款).*"))
            || (standard && (a.startsWith("-") || id.isEmpty()))
            || a.startsWith("+")
            || (!standard
                && debit.isEmpty()
                && !type.matches("支出|借.*|支|出|转出|付款")
                && !(type.isEmpty() && a.startsWith("-")))) throw new IllegalArgumentException();
        add(day(d), a, m.isEmpty() ? note : m, c + " " + note, id);
        if (standard || Arrays.asList(cats).contains(c))
          good.get(good.size() - 1)[3] =
              Arrays.asList(cats).contains(c) ? c : category(m + note);
      } catch (Exception e) {
        review.add(brief);
      }
    }
    if (h == null) throw new IOException("找不到日期和金额表头。请用 CSV、XLSX 或文字 PDF。");
  }

  void pdf(String text) {
    for (String line : text.split("\\r?\\n")) {
      String s = line.trim().replaceAll("([+＋−－-])\\s+(?=\\d)", "$1");
      Matcher d = DATE.matcher(s);
      if (!d.find()) continue;
      try {
        String body = amount(s.substring(d.end()).replaceAll("\\s+", "_")).replace('_', ' ');
        Matcher am = Pattern.compile("(?<![\\d.:])([+-]?\\d+\\.\\d{2})(?![\\d.])").matcher(body);
        if (!am.find()) throw new IllegalArgumentException();
        String a = am.group(1);
        if (am.find() || body.matches(".*(余额|退款|取现|还款|转账|理财|撤销|失败).*"))
          throw new IllegalArgumentException();
        if (a.startsWith("+") || body.matches(".*(收入|贷方|转入).*")) {
          ignored++;
          continue;
        }
        if (!a.startsWith("-") && !body.matches(".*(支出|借方|付款|消费|扣款|转出|\\s借\\s).*"))
          throw new IllegalArgumentException();
        add(day(s), a, body.replace(a, "").trim(), "", "");
      } catch (Exception ex) {
        review.add(s);
      }
    }
  }
}
