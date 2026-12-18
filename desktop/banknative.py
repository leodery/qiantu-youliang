"""Reopen the application's review CSV, keeping the original PDF text and row order."""
import csv
import hashlib
import io
import re
from datetime import date
from decimal import Decimal, InvalidOperation

import pandas as pd

import bank_pdf
from ledger import CATEGORIES

COLS = ["选入","页码","交易日期","收支方向","金额（元）","金额候选","原文","商户","摘要","用途类型"]


def read_review(raw):
    if raw.startswith((b"\xff\xfe",b"\xfe\xff")):
        text = raw.decode("utf-16")
    else:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("gb18030")
    header = None
    items = []
    for separator in [",","\t",";"]:
        reader = csv.reader(io.StringIO(text),delimiter=separator)
        for row in reader:
            names = [x.strip().replace("金额(元)","金额（元）") for x in row]
            if {"交易日期","收支方向","金额（元）","原文","金额候选"} <= set(names):
                header = names
                break
        if header:
            break
    if not header:
        return None
    for n, row in enumerate(reader,2):
        if not any(v.strip() for v in row):
            continue
        if len(row)!=len(header):
            raise ValueError(f"核对表第 {n} 行列数与表头不一致，请检查分隔符。")
        rec = dict(zip(header,row))
        r = {k:rec.get(k,"").strip() for k in COLS}
        r["选入"] = r["选入"].casefold() in {"true","1","是","选入","√","✓","已选"}
        if not r["原文"]:
            raise ValueError(f"核对表第 {n} 行缺少原文，无法可靠去重。")
        ds = re.fullmatch(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?: 00:00:00)?",r["交易日期"])
        if ds:
            try:
                r["交易日期"] = date(*map(int,ds.groups())).isoformat()
            except ValueError:
                pass
        for k, opts in (("收支方向",["支出","收入"]),("用途类型",["消费","退款","转账","还款"])):
            if r[k] not in opts:
                r[k] = "待核对"
        try:
            v = Decimal(r["金额（元）"].strip("￥¥").replace(",",""))
            r["金额（元）"] = float(v) if v.is_finite() and 0<v<=100000000 and v*100==int(v*100) else None
        except InvalidOperation:
            r["金额（元）"] = None
        items.append(r)
    if not items:
        raise ValueError("核对表中没有流水。")
    return pd.DataFrame(items,columns=COLS)


def dc(line):
    # Only recognise a separate D/C immediately followed by amount and balance.
    return re.fullmatch(r".+?\s+([DC])\s+([0-9,]+\.\d{2})\s+[-+]?[0-9,]+\.\d{2}\s*",str(line))


def fill(frame,mask,operation,merchant):
    result=frame.copy()
    for i in result.index[mask]:
        text=result.at[i,"原文"]
        match=dc(text)
        if operation=="按 D/C 填空":
            if not match:
                continue
            direction="支出" if match[1]=="D" else "收入"
            if result.at[i,"收支方向"] not in ("待核对",direction):
                continue
            result.at[i,"收支方向"]=direction
            if pd.isna(result.at[i,"金额（元）"]):
                result.at[i,"金额（元）"]=float(match[2].replace(",",""))
            if result.at[i,"用途类型"]=="待核对":
                result.at[i,"用途类型"]=next((k for k in ("退款","还款","转账") if k in text),
                                                "消费" if direction=="支出" else "转账")
            if not str(result.at[i,"商户"] or "").strip():
                shop=re.sub(r"^\s*\d{4}[-/.年]\d{1,2}[-/.月]\d{1,2}日?\s*","",text[:match.start(1)]).strip()
                result.at[i,"商户"]=re.sub(r"\s+网上支付$","",shop)
        elif operation=="填写商户":
            if merchant.strip():
                result.at[i,"商户"]=merchant.strip()
        else:
            direction,kind=operation.split(" · ")
            result.at[i,"收支方向"]=direction
            result.at[i,"用途类型"]=kind
    return result


