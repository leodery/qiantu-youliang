"""Auditable SQLite processing and chronological weekly backtesting."""
import csv
from contextlib import closing
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from io import BytesIO, StringIO
import sqlite3

import pandas as pd


FIELDS = {
    "timestamp": ("交易时间", "交易日期", "时间", "日期"),
    "amount": ("金额(元)", "金额（元）", "金额", "交易金额"),
    "direction": ("收/支", "收支", "收支方向"),
    "merchant": ("交易对方", "商户", "商户名称"),
    "note": ("商品", "商品说明", "用途", "备注"),
    "status": ("当前状态", "交易状态", "状态"),
    "kind": ("交易类型", "交易分类", "类型"),
    "transaction_id": ("交易单号", "交易订单号", "交易编号", "订单号"),
    "book": ("匿名账本编号", "账本编号"),
}


def read_rows(raw, filename):
    if filename.lower().endswith(".xlsx"):
        rows = pd.read_excel(BytesIO(raw), header=None, dtype=str).fillna("").values.tolist()
    else:
        try:
            contents = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            contents = raw.decode("gb18030")
        rows = list(csv.reader(StringIO(contents)))
    for index, row in enumerate(rows):
        header = [str(value).strip() for value in row]
        columns = {field: next((header.index(alias) for alias in aliases if alias in header), None)
                   for field, aliases in FIELDS.items()}
        if all(columns[field] is not None for field in ("timestamp", "amount", "direction")) and (
            columns["merchant"] is not None or columns["note"] is not None
        ):
            return [(number, *(row[col] if col is not None and col < len(row) else ""
                               for col in columns.values()))
                    for number, row in enumerate(rows[index + 1:], index + 2)
                    if any(str(value).strip() for value in row)]
    raise ValueError("找不到账单表头。需要交易时间、金额、收支方向，以及商户或用途。")


def parse_day(value):
    try:
        return datetime.fromisoformat(value.replace("/", "-")).date().isoformat()
    except ValueError:
        return None


def parse_cents(value):
    try:
        cents = Decimal(value.strip("¥￥").replace(",", "")) * 100
        if cents.is_finite() and 0 < cents <= 10_000_000_000 and cents == int(cents):
            return int(cents)
    except InvalidOperation:
        pass
    return None


CLEAN_SQL = """
WITH normalized AS (
    SELECT source_row, parse_day(trim(timestamp)) AS day, parse_cents(trim(amount)) AS cents,
           trim(replace(merchant, '　', ' ')) AS merchant, trim(note) AS note,
           trim(direction) AS direction, trim(status) AS status, trim(kind) AS kind,
           NULLIF(NULLIF(trim(transaction_id), ''), '/') AS transaction_id,
           COALESCE(NULLIF(trim(book), ''), '默认账本') AS book
    FROM raw
), validated AS (
    SELECT *, CASE
        WHEN day IS NULL THEN '日期无效'
        WHEN cents IS NULL THEN '金额无效'
        WHEN direction NOT IN ('支出','收入','不计收支','/') THEN '收支方向待核对'
        WHEN kind LIKE '%退款%' OR status = '已退款' THEN '退款或已退款交易'
        WHEN direction <> '支出' THEN '非支出流水'
        WHEN kind LIKE '%转账%' OR kind LIKE '%红包%' OR kind LIKE '%群收款%'
          OR kind LIKE '%充值%' OR kind LIKE '%提现%' OR kind LIKE '%还款%'
          OR kind LIKE '%零钱通%' THEN '资金划转'
        WHEN status NOT IN ('','/','支付成功','交易成功','已支付','交易完成') THEN '交易状态待核对'
        WHEN merchant IN ('','/') AND note IN ('','/') THEN '缺少商户和用途'
        ELSE '计入消费'
    END AS decision
    FROM normalized
), ranked AS (
    SELECT *, ROW_NUMBER() OVER (
        PARTITION BY book, transaction_id, decision
        ORDER BY source_row
    ) AS occurrence
    FROM validated
)
SELECT source_row AS 行号, book AS 账本, day AS 日期, merchant AS 商户, note AS 用途,
       cents AS 金额分, direction AS 收支, kind AS 交易类型, status AS 状态,
       CASE WHEN decision = '计入消费' AND transaction_id IS NOT NULL AND occurrence > 1
            THEN '交易编号重复' ELSE decision END AS 处理结果
FROM ranked ORDER BY source_row
"""


def clean(raw, filename):
    source = read_rows(raw, filename)
    with closing(sqlite3.connect(":memory:")) as db:
        db.create_function("parse_day", 1, parse_day)
        db.create_function("parse_cents", 1, parse_cents)
        fields = ", ".join(f"{field} TEXT" for field in FIELDS)
        db.execute(f"CREATE TABLE raw (source_row INTEGER, {fields})")
        placeholders = ", ".join("?" for _ in range(len(FIELDS) + 1))
        db.executemany(f"INSERT INTO raw VALUES ({placeholders})", source)
        return pd.read_sql_query(CLEAN_SQL, db)


def forecast(expenses, start, end):
    """回测仅使用覆盖期内完整自然周；预测目标为最后完整周的下一周。"""
    first = start + timedelta(days=(-start.weekday()) % 7)
    last = end - timedelta(days=(end.weekday() - 6) % 7)
    totals = {}
    for day, cents in expenses[["日期", "金额分"]].itertuples(index=False, name=None):
        day = date.fromisoformat(day)
        if first <= day <= last:
            monday = day - timedelta(days=day.weekday())
            totals[monday] = totals.get(monday, 0) + int(cents)
    weeks = [first + timedelta(weeks=i) for i in range(max(0, ((last - first).days + 1) // 7))]
    actual = [totals.get(week, 0) / 100 for week in weeks]
    comparison = pd.DataFrame(
        [(weeks[i], actual[i], actual[i - 1], round(sum(actual[i - 4:i]) / 4, 2))
         for i in range(4, len(weeks))],
        columns=["周起始日", "实际支出", "上周支出法", "四周均值法"],
    )
    comparison.attrs["weekly_totals"] = actual
    next_week = {}
    if len(weeks) >= 4:
        next_week = {
            "上周支出法": actual[-1],
            "四周均值法": round(sum(actual[-4:]) / 4, 2),
        }
    return weeks, comparison, next_week

