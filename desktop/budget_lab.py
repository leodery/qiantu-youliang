"""消费类型结构、模拟账单与整数分预算分配。

share 和 keep 是为了演示预算算法而设定的情景参数，不是来自代表性大学生调查的估计值。
使用者输入的预算只负责把比例换算为金额，不能把演示比例解释成真实学生总体规律。
"""
from calendar import monthrange
from datetime import date
from math import ceil

CATEGORIES = ("餐饮", "交通", "购物", "娱乐", "生活", "学习")
LEDGER_COLUMNS = ("日期", "类别", "金额分", "商户", "用途")
PROFILES = {
    "极简佛系型": {
        "share": (63, 9, 10, 9, 7, 2),
        "keep": (95, 90, 70, 70, 90, 60),
        "note": "伙食和日用品占大头，衣服和娱乐本来就花得少，能压的空间有限。",
    },
    "全能分析型": {
        "share": (47, 14, 17, 10, 7, 5),
        "keep": (95, 90, 70, 65, 85, 85),
        "note": "吃得均衡，购物和学习投入都不低，省钱的余地在购物和娱乐。",
    },
    "趣味社交型": {
        "share": (43, 8, 11, 28, 7, 3),
        "keep": (95, 90, 70, 85, 85, 65),
        "note": "娱乐社交是主要支出，硬压这部分体验会明显变差，更适合先动购物。",
    },
    "实用成长型": {
        "share": (44, 23, 12, 8, 7, 6),
        "keep": (95, 95, 70, 60, 85, 90),
        "note": "交通和学习投入高，娱乐最容易压缩，学习和通勤建议保留。",
    },
}
PROFILE_ASSUMPTION_NOTE = (
    "以下消费类型及支出占比、保留比例均为程序演示用的情景假设，"
    "用于比较预算分配方法，不代表调查结论或大学生总体消费规律。"
)
SCENES = {
    "交通": (("天津地铁", "地铁"), ("校园附近公交", "公交"), ("共享单车", "骑车")),
    "购物": (("服装店", "换季上衣"), ("京东", "耳机配件"), ("鞋店", "运动鞋")),
    "娱乐": (("电影院", "电影票"), ("体育馆", "羽毛球场地"), ("视频平台", "会员"), ("桌游店", "周末桌游")),
    "生活": (("物美品超市", "纸巾、牙膏"), ("宿舍便利店", "洗衣液"), ("移动营业厅", "话费")),
    "学习": (("校园图文店", "打印资料"), ("晨光文具专卖店", "笔记本"), ("未名书店", "教材")),
}


def structure(profile):
    """该类型的六类支出占比，与金额无关。"""
    return dict(zip(CATEGORIES, PROFILES[profile]["share"]))


def reference(profile, budget_cents):
    """把月预算按类型结构拆成六类，整数分计算，不丢钱。"""
    return split_cents(max(0, int(budget_cents)), structure(profile))


def floor_plan(profile, reference_cents):
    """紧预算下每类至少保留的钱：保留比例来自类型，金额随预算变化。"""
    keep = dict(zip(CATEGORIES, PROFILES[profile]["keep"]))
    return {c: round(reference_cents[c] * keep[c] / 100) for c in CATEGORIES}


def plan(profile, budget_cents, saving_cents=0):
    """按该类型的结构和弹性，算出最低消费、可省空间和攒钱缺口。"""
    reference_cents = reference(profile, budget_cents)
    floors = floor_plan(profile, reference_cents)
    room = {c: reference_cents[c] - floors[c] for c in CATEGORIES}
    capacity = sum(room.values())
    saving = max(0, int(saving_cents))
    if saving <= capacity:
        cuts = split_cents(saving, room)
        proposal = {c: reference_cents[c] - cuts[c] for c in CATEGORIES}
        shortfall = 0
    else:
        proposal = dict(floors)
        shortfall = saving - capacity
    ratio = capacity / budget_cents if budget_cents else 0
    required = 0 if not saving else (ceil(saving / ratio) if ratio else None)
    return {
        "reference": reference_cents,
        "floors": floors,
        "proposal": proposal,
        "capacity": capacity,
        "minimum": sum(floors.values()),
        "shortfall": shortfall,
        "cuts": {c: reference_cents[c] - proposal[c] for c in CATEGORIES},
        "required_budget": required,
    }


def profile_comparison(amounts):
    """只比较六类支出的占比结构，与账单总额无关。"""
    total = sum(amounts.get(c, 0) for c in CATEGORIES)
    if not total:
        return (), []
    observed = tuple(amounts.get(c, 0) / total for c in CATEGORIES)
    comparisons = []
    for profile in PROFILES:
        weights = structure(profile)
        reference = tuple(weights[c] / 100 for c in CATEGORIES)
        distance = sum(abs(a - b) for a, b in zip(observed, reference)) * 100
        comparisons.append((profile, reference, distance))
    return observed, sorted(comparisons, key=lambda item: item[2])


def demo_ledger(profile, months, monthly_budget_cents=150000):
    """生成可重复的逐笔模拟账单；比例和消费日均为演示规则，不是真实记录。"""
    counts = (0, 20, 5, 6, 8, 5)
    for month in months:
        year, number = map(int, month.split("-"))
        days = monthrange(year, number)[1]
        weekends = [d for d in range(1, days + 1) if date(year, number, d).weekday() >= 5]
        weekdays = [d for d in range(1, days + 1) if d not in weekends]
        monthly = reference(profile, monthly_budget_cents)
        for category, count in zip(CATEGORIES, counts):
            if category == "餐饮":
                # 每日 2–4 笔；周末次数略少，单笔金额带有早餐、正餐和零食差异。
                meal_days = []
                for day in range(1, days + 1):
                    weekday = date(year, number, day).weekday()
                    count_today = (2 + ((day * 7 + number) % 3)) if weekday < 5 else (1 + ((day + number) % 3))
                    meal_days.extend([day] * count_today)
                count = len(meal_days)
                weights = {i: (3, 8, 9, 5, 2)[(i * 7 + i // 3 + number) % 5]
                           for i in range(count)}
            else:
                weights = {i: 4 + (i * 7) % 9 for i in range(count)}
            amounts_by_purchase = split_cents(monthly[category], weights)
            for i in range(count):
                if category == "餐饮":
                    day = meal_days[i]
                    daily_indices = [j for j, meal_day in enumerate(meal_days[:i]) if meal_day == day]
                    slot = len(daily_indices)
                    meal_name = ("早餐", "午饭", "晚饭", "加餐")[min(slot, 3)]
                    merchant, note = "校园食堂", meal_name
                    if slot == 1 and day % 5 == 0:
                        merchant, note = "西南村脆皮肉夹馍", "午饭 · 肉夹馍"
                    if slot >= 2 and day in weekends:
                        merchant, note = "西南村饭店", "周末聚餐 · 个人份"
                else:
                    day = 1 + i * days // count
                    merchant, note = SCENES[category][i % len(SCENES[category])]
                    if category == "娱乐":
                        day = weekends[i * len(weekends) // count]
                    elif category == "学习":
                        day = weekdays[min(len(weekdays)-1, i * 2 if month.endswith("-09") else i * 4)]
                iso_day = date(year, number, day).isoformat()
                amount = amounts_by_purchase[i]
                yield iso_day, category, amount, merchant, note


def split_cents(total, weights):
    denominator = sum(weights.values())
    if denominator == 0:
        return dict.fromkeys(weights, 0)
    parts = {c: divmod(total * weight, denominator) for c, weight in weights.items()}
    remaining = total - sum(value for value, _ in parts.values())
    extra = set(sorted(parts, key=lambda c: -parts[c][1])[:remaining])
    return {c: value + (c in extra) for c, (value, _) in parts.items()}


def simulate(reference, floors, cap):
    """Distribute required cuts by how much each category can give up."""
    baseline = split_cents(min(cap, sum(reference.values())), reference)
    needed = max(0, sum(reference.values()) - cap)
    room = {c: reference[c] - floors[c] for c in reference}
    cuts = split_cents(min(needed, sum(room.values())), room)
    proposal = {c: reference[c] - cuts[c] for c in reference}
    return baseline, proposal, max(0, sum(proposal.values()) - cap)

