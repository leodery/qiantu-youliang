"""Extract reviewable transaction candidates from text bank statements."""
import re
from datetime import date
from decimal import Decimal


DATE_PREFIX = re.compile(r"^\s*(\d{4})[-/.年](\d{1,2})[-/.月](\d{1,2})日?(?!\d)")
AMOUNT = re.compile(r"(?<![\w.,])([+＋\-−－]?\d+(?:,\d{3})*\.\d{2})(?![\d.:])")
DIRECTION = re.compile(r"(?<!\S)(收入|支出|转入|转出|借|贷)(?!\S)")


def extract(raw):
    import pymupdf

    rows = []
    skipped = 0
    with pymupdf.open(stream=raw, filetype="pdf") as document:
        if document.needs_pass:
            raise ValueError("PDF 有密码保护，请使用银行提供的可读取副本。")
        has_text = False
        for page in document:
            page_text = page.get_text(sort=True)
            has_text |= bool(page_text.strip())
            for line in page_text.splitlines():
                line = line.strip()
                match = DATE_PREFIX.match(line)
                if not match:
                    continue
                try:
                    day = date(*map(int, match.groups())).isoformat()
                except ValueError:
                    skipped += 1
                    continue
                body = line[match.end():].strip()
                amounts = list(AMOUNT.finditer(body))
                if not amounts:
                    skipped += 1
                    continue
                # Multiple numeric fields may include the balance. Leave them for review.
                value = None
                direction = "待核对"
                if len(amounts) == 1 and "余额" not in body:
                    token = amounts[0][1].translate(str.maketrans("＋−－", "+--"))
                    value = float(abs(Decimal(token.replace(",", ""))))
                    labels = {
                        "收入" if label in ("收入", "转入", "贷") else "支出"
                        for label in DIRECTION.findall(body)
                    }
                    if token.startswith(("+", "-")):
                        labels.add("支出" if token.startswith("-") else "收入")
                    if len(labels) == 1:
                        direction = labels.pop()
                rows.append({"页码": page.number + 1, "交易日期": day, "收支方向": direction,
                             "金额（元）": value, "金额候选": " / ".join(m[1] for m in amounts),
                             "原文": line})
    if not has_text:
        raise ValueError("这份 PDF 没有可提取的文字，可能是扫描件。请使用带文字层的 PDF。")
    return rows, skipped
def prepare(reviewed):
    import hashlib
    import pandas as pd
    from collections import Counter

    seen = Counter()
    rows = []
    for item in reviewed.to_dict("records"):
        line = item["原文"]
        seen[line] += 1
        if not item["选入"]:
            continue
        day = date.fromisoformat(str(item["交易日期"])).isoformat()
        money = item["金额（元）"]
        if pd.isna(money) or not 0 < money <= 100000000 or round(money, 2) != money:
            raise ValueError("请填写大于零且最多两位小数的交易金额。")
        direction = item["收支方向"]
        if direction not in ("收入","支出"):
            raise ValueError("请核对所选流水的收支方向。")
        kind = item["用途类型"]
        if kind not in ("消费","转账","退款","还款") or (direction=="收入" and kind=="消费"):
            raise ValueError("请核对用途类型。普通收入请选择转账。")
        key = hashlib.sha256(f"{line}|{seen[line]}".encode()).hexdigest()
        rows.append([day,kind,item["商户"] or "银行流水",item["摘要"],direction,f"{money:.2f}","交易成功","bank:"+key])
    if not rows:
        raise ValueError("请先勾选要导入的行。")
    from ledger import HEADERS
    return pd.DataFrame(rows,columns=HEADERS).to_csv(index=False).encode("utf-8-sig")
