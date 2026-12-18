import csv
import io
import sqlite3
import unicodedata
from datetime import datetime
from decimal import Decimal, InvalidOperation

CATEGORIES = ("餐饮", "购物", "娱乐", "学习", "交通", "生活", "其他")
INCOME_CATEGORIES = ("生活费","兼职工资","实习工资","工资","奖学金","助学金","红包","二手出售","利息","其他转入","AA 回款")
KEYWORDS = dict(zip(CATEGORIES, (
    ("美团外卖", "饿了么", "饿了吗", "外卖", "食堂", "奶茶", "半饭"), ("淘宝", "京东", "服饰"), ("影院", "电影", "游戏"),
    ("教材", "打印", "书店"), ("高德打车", "打车", "滴滴", "地铁", "公交"), ("水电", "话费"), (),
)))
HEADERS = ("交易时间", "交易类型", "交易对方", "商品", "收/支", "金额(元)", "当前状态", "交易单号")
# 不同平台的导出列名不同，统一映射成内部字段名。微信和支付宝都能识别。
ALIASES = {
    "交易类型": ("交易分类",),
    "商品": ("商品说明", "商品名称"),
    "金额(元)": ("金额", "金额（元）"),
    "当前状态": ("交易状态",),
    "交易单号": ("交易订单号",),
}


def canonical_headers(row):
    """把各平台的列名换成内部字段名，其余列名保持原样。"""
    names = []
    for cell in row:
        for field, aliases in ALIASES.items():
            if cell == field or cell in aliases:
                cell = field
                break
        names.append(cell)
    return names
SPECIFIC_KEYWORDS = (
    ("购物", "奢侈品牌", ("古驰", "gucci", "香奈儿", "chanel", "爱马仕", "hermès", "hermes", "路易威登", "louis vuitton")),
    ("餐饮", "水果", ("水果店", "水果铺", "鲜果", "水果", "百果园")),
    ("生活", "日用品", ("日用品", "生活用品", "洗衣液", "洗洁精", "卷纸", "纸巾", "牙膏", "牙刷")),
    ("餐饮", "饭店", ("饭店", "餐厅", "餐馆", "快餐", "小吃", "火锅", "烧烤")),
)
MERCHANT_TERMS = SPECIFIC_KEYWORDS + (
    ("餐饮", "外卖", ("美团外卖", "饿了么", "饿了吗")),
    ("餐饮", "餐饮品牌", ("海底捞", "肯德基", "麦当劳", "星巴克", "瑞幸咖啡", "蜜雪冰城")),
    ("交通", "网约车", ("高德打车", "滴滴出行", "曹操出行", "T3出行")),
    ("学习", "书店", ("新华书店", "当当图书")),
    ("娱乐", "影院与休闲", ("万达影城", "横店影视城", "电影院", "桌游店")),
    ("交通", "公共交通", ("地铁", "轨道交通", "公交", "公共汽车", "公交车", "乘车码", "轻轨", "共享单车", "铁路12306", "高铁票")),
    ("餐饮", "菜品与小吃", (
        "肉夹馍", "煎饼果子", "烤冷面", "手撕鸡架", "炸鸡", "鸡排", "炸串", "鸡公煲",
        "麻辣拌", "麻辣香锅", "麻辣烫", "螺蛳粉", "过桥米线", "米线", "热干面",
        "凉皮", "盖饭", "煲仔饭", "糯米饭", "包子铺","老陶包子","包子","串串香","饺子","食堂","餐饮","面馆","早餐","奶茶","烤串","豆浆","外卖", "饺子馆", "手工饺子", "锅贴",
        "章鱼小丸子", "糖葫芦", "三明治", "寿司", "汉堡", "鸭脖", "涮羊肉",
    )),
    # 公开商户名转录自用户提供的南开八里台西南村手绘地图（Lemon不萌）。
    ("餐饮", "西南村餐饮", (
        "美幸日式小厨", "高记好食汇", "阿姐厨房排骨饭", "抚顺麻辣拌", "山西麻辣拌",
        "小敏家炸鸡", "姐妹俩快餐盖饭", "日新面包店", "悦面馆", "马大姐鱼米线",
        "梁氏韩国料理", "武风武汉热干面", "良心饺子馆", "陶师傅快餐", "贵阳糯米饭",
        "大理寺米线", "老城里锅贴", "王记炸串", "老陶包子铺", "西南村社区食堂",
        "库迪咖啡", "叶记螺蛳粉", "正新鸡排", "等你下课西餐", "大王烤冷面",
        "久久鸭脖凉菜", "老王豆皮", "沪上阿姨", "甜啦啦", "南大肉夹馍", "川味居",
        "恩福来涮羊肉", "清雅饭庄",
    )),
    ("餐饮", "西南村水果店", ("龙美水果店", "惠民水果店", "四季鲜水果店", "学府果园")),
    ("学习", "西南村书店文具", ("未名书店", "荒岛书店", "晨光文具专卖店")),
    ("生活", "西南村生活服务", ("日新时尚造型", "华伟发艺", "南方发艺", "雕刻造型", "雨露按摩", "高工修理铺", "正大药店")),
    ("购物", "西南村购物", ("隆盛手机通讯", "有缘鲜花礼品")),
)


def merchant_terms():
    return [(word.casefold(), cat, detail) for cat, detail, words in MERCHANT_TERMS for word in words]


def connect(path):
    import vault10
    db = vault10.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript("""
      CREATE TABLE IF NOT EXISTS entries (
        id TEXT PRIMARY KEY, day TEXT, merchant TEXT, note TEXT, cents INTEGER,
        kind TEXT, category TEXT, original TEXT
      );
      CREATE TABLE IF NOT EXISTS rules (merchant TEXT PRIMARY KEY, category TEXT);
      CREATE TABLE IF NOT EXISTS plans (month TEXT PRIMARY KEY, data TEXT);
      CREATE TABLE IF NOT EXISTS coverage (month TEXT PRIMARY KEY);
      CREATE TABLE IF NOT EXISTS merchant_terms (keyword TEXT PRIMARY KEY, category TEXT NOT NULL, detail TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS personal_notes (entry_id TEXT PRIMARY KEY, note TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS reconciled (
        imported_id TEXT PRIMARY KEY, manual_id TEXT NOT NULL UNIQUE
      );
    """)
    with db:
        db.execute("CREATE TABLE IF NOT EXISTS split11(id TEXT PRIMARY KEY,g TEXT,off INTEGER,memo TEXT)")
        db.executemany("INSERT OR IGNORE INTO merchant_terms VALUES (?, ?, ?)", merchant_terms())
    return db


def merchant_key(name):
    return " ".join(unicodedata.normalize("NFKC", name).casefold().split())


def classify(merchant, note, rules, terms=None):
    if merchant_key(merchant) in rules:
        return rules[merchant_key(merchant)], "沿用你给这家店选的类别"
    combined = merchant_key(merchant + " " + note)
    custom = {cat for key, cat in rules.items() if key.startswith("词:") and key[2:] in combined}
    if custom:
        return (next(iter(custom)), "命中你添加的关键词") if len(custom) == 1 else ("待确认", "自定义关键词冲突")
    specific = [(cat, detail, word) for word, cat, detail in (merchant_terms() if terms is None else terms)
                if word in combined and (not word.isascii() or ascii_word_match(word, combined))]
    if specific:
        if len({cat for cat, _, _ in specific}) > 1:
            return "待确认", "命中多个类别：" + "、".join(word for _, _, word in specific)
        cat, detail, word = specific[0]
        return cat, f"{detail} · 命中「{word}」"
    matches = [(cat, word) for cat, words in KEYWORDS.items()
               if (word := next((w for w in words if w in combined), None))]
    if len(matches) == 1:
        cat, word = matches[0]
        return cat, f"命中「{word}」"
    return "待确认", "未找到关键词" if not matches else "命中多个类别：" + "、".join(w for _, w in matches)


def ascii_word_match(word, combined):
    import re
    return re.search(r"(?<![a-z0-9])" + re.escape(word) + r"(?![a-z0-9])", combined) is not None


def spending_alert(row, baseline_cents, terms):
    if not baseline_cents or row["kind"] != "expense":
        return ""
    share = row["cents"] / baseline_cents
    text = merchant_key(row["merchant"] + " " + row["note"])
    luxury = any(detail == "奢侈品牌" and word in text and
                 (not word.isascii() or ascii_word_match(word, text)) for word, _, detail in terms)
    if share >= .20 and (luxury or row["category"] == "餐饮"):
        label = "高额品牌消费" if luxury else "高额餐饮"
        return f"{label} · 占历史月均支出 {share:.1%}"
    return ""


def pdf_page_lines(page):
    """按表格线读取一页；识别不到带列线的表格时返回空，交给调用方提示改用 CSV / Excel。"""
    tables = page.find_tables()
    if not tables:
        tables = page.find_tables(strategy="text")
    rows = []
    for table in tables:
        for row in table.extract():
            rows.append(["" if cell is None else str(cell).replace("\n", " ").strip() for cell in row])
    return rows


def pdf_lines(raw):
    """把文字版 PDF 里的表格读成行；扫描件读不出文字，会由调用方给出提示。"""
    try:
        import pymupdf
    except ImportError:
        try:
            import fitz as pymupdf
        except ImportError as exc:
            raise ValueError("读取 PDF 需要 pymupdf，请先安装：pip install pymupdf") from exc
    try:
        document = pymupdf.open(stream=raw, filetype="pdf")
    except Exception as exc:
        raise ValueError("无法读取这个 PDF，请确认文件没有加密或损坏。") from exc
    lines = []
    try:
        for page in document:
            lines.extend(pdf_page_lines(page))
    finally:
        document.close()
    return lines


def preview(raw, rules, existing, filename="sample.csv", terms=None):
    if filename.lower().endswith(".pdf"):
        lines = pdf_lines(raw)
        if not any(set(HEADERS).issubset(canonical_headers(row)) for row in lines):
            raise ValueError("这个 PDF 里没有识别到账单表格。扫描版或纯文字排版的 PDF 读不出列，"
                             "请改用支付宝、微信导出的 CSV 或 Excel。")
    elif filename.lower().endswith(".xlsx"):
        from openpyxl import load_workbook
        from openpyxl.utils.exceptions import InvalidFileException
        from zipfile import BadZipFile
        try:
            workbook = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        except (BadZipFile, InvalidFileException, KeyError) as exc:
            raise ValueError("无法读取 Excel，请重新导出 .xlsx 文件。") from exc
        try:
            lines = []
            for sheet in workbook:
                candidate = [["" if cell is None else str(cell).strip() for cell in row]
                             for row in sheet.values]
                if any(set(HEADERS).issubset(canonical_headers(row)) for row in candidate):
                    lines = candidate
                    break
        finally:
            workbook.close()
    else:
        try:
            content = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            content = raw.decode("gb18030")
        lines = [[cell.strip() for cell in row] for row in csv.reader(io.StringIO(content))]
    start = next((i for i, row in enumerate(lines) if set(HEADERS).issubset(canonical_headers(row))), None)
    if start is None:
        raise ValueError("未找到账单表头。支持微信、支付宝导出的 CSV、Excel 或文字版 PDF，"
                         "需要包含交易时间、交易对方、收/支、金额、交易状态和交易单号。")
    seen = set(existing)
    output, errors = [], []
    for number, row in enumerate(lines[start + 1:], start + 2):
        if not any(row):
            continue
        if canonical_headers(row) == canonical_headers(lines[start]):
            continue
        data = dict(zip(canonical_headers(lines[start]), row))
        try:
            identifier = data["交易单号"]
            if identifier in ("", "/"):
                raise ValueError()
            day = datetime.fromisoformat(data["交易时间"]).date().isoformat()
            money = Decimal(data["金额(元)"].strip("¥￥").replace(",", ""))
            if not money.is_finite() or not 0 < money <= 100_000_000 or money * 100 != int(money * 100):
                raise ValueError()
        except (ValueError, InvalidOperation, KeyError):
            errors.append(f"第 {number} 行的日期、金额、交易单号或列数有误。")
            continue
        merchant = data["交易对方"]
        note = " · ".join(dict.fromkeys(value for value in (data["商品"], data.get("备注", ""))
                                       if value and value != "/"))
        kind, category, reason = "excluded", "", "非消费或未完成"
        status = data["当前状态"]
        if "退款" in data["交易类型"] or ("退款" in status and data["收/支"] != "支出"):
            kind, reason = "refund", "退款入账跳过，原付款金额保留"
        elif ("零钱通" in data["交易类型"] and data["收/支"] == "/"):
            reason = "账户内资金划转"
        elif (any(word in data["交易类型"] for word in ("转账", "红包", "群收款")) or (data["收/支"]=="收入" and not any(x in data["交易类型"] for x in ("提现","充值","还款","划转","理财","零钱通")))) and (
            status in ("支付成功", "交易成功", "已支付", "已收钱", "已收款", "对方已收钱", "已存入零钱", "已转账")
            or (data["收/支"] == "支出" and "退款" in status)
        ):
            if data["收/支"] == "收入":
                kind, reason = "income", "保存到流水，计入收入"
                category = "其他转入"
                for key,cat in [('生活费','生活费'),('奖学金','奖学金'),('助学金','助学金'),('兼职','兼职工资'),('实习','实习工资'),('工资','工资'),('红包','红包'),('闲鱼','二手出售'),('利息','利息')]:
                    if key in note+data['交易类型']:
                        category,reason=cat,'命中'+key
                        break
                if '群收款' in data['交易类型'] or any(x in note.lower() for x in ('aa','分摊','拼单')):
                    reason='可能是 AA，保存后请在 AA 结算确认'
            elif data["收/支"] == "支出":
                kind, reason = "transfer", "默认保存为转出，选类别可计入消费"
        elif any(word in data["交易类型"] for word in ("充值", "提现", "还款")):
            reason = "资金转移"
        elif data["收/支"] == "支出" and (
            status in ("支付成功", "交易成功", "已支付", "已转账") or "退款" in status
        ):
            kind = "expense"
            category, reason = classify(merchant, note, rules, terms)
        elif data["收/支"] == "支出" and status not in ("支付失败", "已关闭", "交易关闭", "未支付"):
            kind, reason = "review", "未知支出状态，请核对后补录"
        if identifier in seen:
            kind, reason = "duplicate", "交易单号已出现"
        seen.add(identifier)
        output.append(dict(id=identifier, day=day, merchant=merchant, note=note, cents=int(money * 100),
                           kind=kind, category=category, original=data.get("原交易单号", ""), reason=reason,
                           transaction_type=data["交易类型"]))
    return output, errors


def manual_matches(db, entries):
    candidates = {}
    for row in db.execute("""
        SELECT id, day, cents, category, note FROM entries
        WHERE id LIKE 'manual:%' AND kind='expense'
        AND id NOT IN (SELECT manual_id FROM reconciled)
    """):
        candidates.setdefault((row["day"], row["cents"]), []).append(dict(row))
    return {row["id"]: candidates.get((row["day"], row["cents"]), [])
            for row in entries if row["kind"] == "expense"}


def save(db, entries, rules):
    with db:
        db.executemany("INSERT OR IGNORE INTO entries VALUES (:id,:day,:merchant,:note,:cents,:kind,:category,:original)", entries)
        db.executemany("INSERT OR REPLACE INTO rules VALUES (?,?)", rules.items())


def effective(db):
    rows = db.execute("SELECT * FROM entries ORDER BY day,id").fetchall()
    import split11
    l=split11.links(db)
    return [dict(r,cents=v) for r in rows if r['kind']=='expense' and (v:=r['cents']-l.get(r['id'],{}).get('off',0))>0]


def totals(rows, month):
    result = dict.fromkeys(CATEGORIES, 0)
    for row in rows:
        if row["day"].startswith(month + "-"):
            result[row["category"]] += row["cents"]
    return result


def previous_months(month):
    year, number = map(int, month.split("-"))
    return [f"{(year * 12 + number - 1 - ago) // 12:04d}-{(year * 12 + number - 1 - ago) % 12 + 1:02d}"
            for ago in (3, 2, 1)]


def backtest_months(actual):
    """Compare last-month and two-month averages using only earlier months."""
    results = []
    for month, observed in sorted(actual.items()):
        older, recent = previous_months(month)[-2:]
        if older in actual and recent in actual:
            results.append((month, observed, actual[recent], round((actual[older] + actual[recent]) / 2)))
    return results


def suggest_budget(available, categories, samples):
    """Use historical category averages, then proportionally fit the available amount."""
    averages = {c: round(sum(month[c] for month in samples) / len(samples)) for c in categories}
    target = min(available, sum(averages.values()))
    total = sum(averages.values())
    if not total:
        return averages, dict.fromkeys(categories, 0)
    portions = {c: divmod(averages[c] * target, total) for c in categories}
    draft = {c: whole for c, (whole, _) in portions.items()}
    remainder = target - sum(draft.values())
    for c in sorted(categories, key=lambda c: -portions[c][1])[:remainder]:
        draft[c] += 1
    return averages, draft
