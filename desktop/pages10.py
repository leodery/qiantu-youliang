import csv
import hashlib
import json
import zipfile
from uuid import uuid4
from datetime import date, timedelta
from calendar import monthrange
from pathlib import Path

import pandas as pd
import deskui as st

from ledger import CATEGORIES, INCOME_CATEGORIES, connect, effective, manual_matches, merchant_key, preview, previous_months, save, suggest_budget, totals
from ledger import backtest_months, spending_alert
import budget_lab
import weekly_forecast
import bank_pdf
import insights
import visuals

ROOT = Path(__file__).parent

def run(page,mode,db):
    source=mode
    rows = effective(db)
    terms = db.execute("SELECT keyword, category, detail FROM merchant_terms ORDER BY length(keyword) DESC, keyword").fetchall()
    complete_months = {r[0] for r in db.execute("SELECT month FROM coverage")}
    history_rows = db.execute("""
        SELECT entries.*, personal_notes.note AS personal_note FROM entries
        LEFT JOIN personal_notes ON personal_notes.entry_id = entries.id
        WHERE kind IN ('expense','income','transfer') ORDER BY day DESC,id
    """).fetchall()
    months = sorted({r["day"][:7] for r in history_rows}, reverse=True)

    today = date.today()
    current = today.strftime("%Y-%m")


    def monthly_baseline(month):
        history = previous_months(month)
        if all(m in complete_months and m < current for m in history):
            return sum(sum(totals(rows, m).values()) for m in history) / 3
        return 0

    if page == "消费总览":
        insights.saved(rows,history_rows,{m for m in complete_months if m<current},terms,source)
    elif page == "随手记一笔":
        st.header("随手记一笔")
        st.caption("金额和类别填好就能保存。日期默认是今天，用途可留空。")
        with st.form("quick-expense", clear_on_submit=True):
            value = st.number_input("金额（元）", min_value=0.0, step=0.01, format="%.2f")
            category = st.selectbox("类别", CATEGORIES)
            day = st.date_input("消费日期", today, max_value=today)
            note = st.text_input("备注（选填）", placeholder="例如：午饭吃牛肉面")
            if st.form_submit_button("记下来", type="primary"):
                cents = round(value * 100)
                if abs(value * 100 - cents) > 0.000001:
                    st.error("金额最多保留两位小数。")
                elif cents <= 0:
                    st.error("请输入大于 0 元的金额。")
                else:
                    save(db, [dict(id="manual:" + uuid4().hex, day=day.isoformat(),
                        merchant="", note=note.strip(), cents=cents, kind="expense",
                        category=category, original="")], {})
                    for k in list(st.session_state):
                        if isinstance(k,tuple) and k[0]=="quick-expense":
                            del st.session_state[k]
                    st.session_state["manual_notice"] = (mode, day.isoformat(), value, category)
                    st.rerun()
        notice = st.session_state.pop("manual_notice", None)
        if notice and notice[0] == mode:
            st.success(f"已记下 {notice[1]} 的{notice[3]} {notice[2]:.2f} 元，可在月报查看。")

    elif page == "每月花了多少":
        st.header("每月花了多少")
        st.caption("选一个月份，查看总支出、每天花了多少，以及每笔花在哪。")
        if not months:
            st.info("请先导入并确认一份账单。")
            st.stop()
        month = st.selectbox("下方明细查看哪个月", months, key=f"report-month-{mode}")
        amounts = totals(rows, month)
        total = sum(amounts.values())
        monthly = [r for r in history_rows if r["day"][:7] == month]
        baseline = monthly_baseline(month)
        with st.expander("本月有没有特别大的一笔？"):
            if not baseline:
                st.info("确认此前三个连续完整月份后，就能按你自己的月均消费判断。")
            else:
                st.caption(f"此前三个月平均每月消费 {baseline/100:,.2f} 元。餐饮或识别到的奢侈品牌消费达到该金额的 20% 时提醒。")
                flagged = [{"日期": r["day"], "对方": r["merchant"], "金额（元）": r["cents"]/100, "原因": message}
                           for r in monthly if (message := spending_alert(r, baseline, terms))]
                if flagged:
                    st.dataframe(flagged, hide_index=True)
                else:
                    st.write("本月没有达到提醒条件的记录。")
        cards = st.columns(3)
        cards[0].metric(f"{month} 消费支出", f"{total / 100:,.2f} 元")
        import split11 as aa
        gross,off,back,cats=aa.money(db,month)
        linked=aa.links(db)
        cards[1].metric("实际收入", f"{sum(cats.values())/100:,.2f} 元")
        st.caption(f"原消费 {gross/100:.2f} 元，已关联抵扣 {off/100:.2f} 元。本月收到 AA {back/100:.2f} 元，不计收入。抵扣归原消费月，退款另计。")
        if cats:st.dataframe([{"收入类别":k,"金额（元）":v/100} for k,v in cats.most_common()],hide_index=True)
        cards[2].metric("非消费转出", f"{sum(r['cents'] for r in monthly if r['kind']=='transfer') / 100:,.2f} 元")
        visuals.monthly(rows,month,complete_months)
        with st.expander("查看本月全部已保存流水"):
            st.dataframe([{"日期": r["day"], "来源": "手动记账" if r["id"].startswith("manual:") else "账单导入",
                           "商户或对方": r["merchant"] or "—", "原说明": r["note"] or "—",
                           "补记的备注": r["personal_note"] or "—",
                           "流水类型": {"expense":"消费", "income":"转账收入", "transfer":"转账支出"}[r["kind"]],
                           "类别": "AA 回款" if r["kind"]=="income" and r["id"] in linked else r["category"] or "—", "原金额（元）": r["cents"]/100}
                          for r in monthly], hide_index=True)

        with st.expander("补备注或改类别"):
            by_id = {r["id"]: r for r in monthly}
            def describe(entry_id):
                r = by_id[entry_id]
                hint = r["personal_note"] or r["note"] or r["merchant"] or r["category"] or "转账"
                return f"{r['day']} · {r['cents']/100:.2f} 元 · {hint} · 尾号 {entry_id[-6:]}"
            entry_id = st.selectbox("选一笔要修改的流水", by_id, format_func=describe,
                                    key=f"edit-entry-{mode}-{month}")
            row = by_id[entry_id]
            if row["note"]:
                st.caption(f"原说明：{row['note']}")
            with st.form(f"edit-entry-{mode}-{entry_id}"):
                note = st.text_input("备注（可以留空）", value=row["personal_note"] or "",
                                     placeholder="例如：和室友吃午饭")
                options = CATEGORIES if row["kind"] == "expense" else INCOME_CATEGORIES if entry_id not in linked and row["kind"] == "income" else ()
                category = row["category"]
                if options:
                    options = tuple(dict.fromkeys((category, *options)))
                    category = st.selectbox("类别", options, format_func=lambda value: value or "未分类")
                if st.form_submit_button("保存修改", type="primary"):
                    with db:
                        db.execute("INSERT OR REPLACE INTO personal_notes VALUES (?,?)", (entry_id, note.strip()))
                        db.execute("UPDATE entries SET category=? WHERE id=?", (category, entry_id))
                    st.session_state["edit_notice"] = (mode, month)
                    st.rerun()
            if st.session_state.get("edit_notice") == (mode, month):
                st.success("修改已保存。")

        with st.expander("每天花了多少"):
            daily = {}
            for row in rows:
                if row["day"][:7] == month:
                    spending = daily.setdefault(row["day"], [0, 0])
                    spending[0] += row["cents"]
                    if row["category"] == "餐饮":
                        spending[1] += row["cents"]
            st.dataframe([{"日期": day, "当天消费（元）": all_cents/100, "当天餐饮（元）": food_cents/100}
                          for day, (all_cents, food_cents) in sorted(daily.items())], hide_index=True)
        st.dataframe([{"类别": cat, "金额（元）": value/100, "占比": f"{value/total:.1%}" if total else "—"}
                      for cat, value in amounts.items()], hide_index=True)
        scope = st.selectbox("按类别筛选", ["全部", *CATEGORIES])
        selected = [r for r in rows if r["day"][:7] == month and (scope == "全部" or scope == r["category"])]
        st.dataframe([{"日期": r["day"], "商户": r["merchant"], "商品": r["note"],
                       "类别": r["category"], "消费支出（元）": r["cents"]/100} for r in selected], hide_index=True)
        if month < current:
            covered = db.execute("SELECT 1 FROM coverage WHERE month=?", (month,)).fetchone()
            st.caption("确认完整是指已核对整月账单覆盖。预算建议按此确认选取历史月份。")
            if st.button("撤销整月确认" if covered else "确认该月账单覆盖完整"):
                with db:
                    if covered:
                        db.execute("DELETE FROM coverage WHERE month=?", (month,))
                    else:
                        db.execute("INSERT INTO coverage VALUES (?)", (month,))
                st.rerun()
            st.write("整月覆盖已确认" if covered else "整月覆盖待确认")

    elif page == "比上月多花在哪":
        st.header("比上月多花在哪")
        st.caption("选两个月，看看哪些类别花得更多或更少。")
        complete = [r[0] for r in db.execute("SELECT month FROM coverage WHERE month<? ORDER BY month DESC", (current,))]
        if len(complete) < 2:
            st.info("请在月报里确认至少两个完整月份。")
            st.stop()
        baseline = st.selectbox("基准月份", complete, index=1)
        target = st.selectbox("对比月份", [m for m in complete if m != baseline])
        before, after = totals(rows, baseline), totals(rows, target)
        delta = {c: after[c] - before[c] for c in CATEGORIES}
        st.metric("总支出变化", f"{sum(delta.values()) / 100:+,.2f} 元")
        biggest = max(delta, key=delta.get)
        st.write(f"增支最多的类别为 {biggest}，增加 {delta[biggest]/100:,.2f} 元。" if delta[biggest] > 0 else "各类别均无增支。")
        st.dataframe([{"类别": c, baseline: before[c]/100, target: after[c]/100, "变化（元）": delta[c]/100,
                       "变化率": f"{delta[c]/before[c]:+.1%}" if before[c] else "—"} for c in CATEGORIES], hide_index=True)
        category = st.selectbox("查看类别明细", CATEGORIES, index=CATEGORIES.index(biggest))
        st.dataframe([{"日期": r["day"], "商户": r["merchant"], "商品": r["note"], "消费支出（元）": r["cents"]/100}
                      for r in rows if r["category"] == category and r["day"][:7] in (baseline, target)], hide_index=True)

    elif page == "我的消费画像":
        st.header("我的账单更像哪种消费类型？")
        recent = previous_months(current)
        covered = {r[0] for r in db.execute("SELECT month FROM coverage")}
        missing = [month for month in recent if month not in covered]
        st.caption(f"使用 {mode}最近三个完整月（{recent[0]} 至 {recent[-1]}）。画像按消费结构估算，仅供参考。")
        with st.expander("怎么算出这个类型？", expanded=True):
            st.write("先算餐饮、交通、购物、娱乐、生活、学习各占这六类总支出的多少。再和四种消费类型的结构逐项比较，把占比差的绝对值加起来。总差越小，花钱结构越像。")
            st.caption("类型只描述支出结构和可压缩空间，不对应任何固定金额；账单总额高低不影响比较结果。「其他」不参与比较。")
        if missing:
            st.info("还需要在「每月明细」确认这些月份的账单完整：" + "、".join(missing))
        else:
            monthly = [totals(rows, month) for month in recent]
            amounts = {c: sum(m[c] for m in monthly) for c in budget_lab.CATEGORIES}
            observed, matches = budget_lab.profile_comparison(amounts)
            if not matches:
                st.info("这三个月没有这六类消费，暂无可对比的画像。")
            else:
                best, _, score = matches[0]
                tied = [name for name, _, distance in matches if abs(distance - score) < 1e-9]
                st.subheader("最接近 " + "／".join(tied))
                st.write("这三个月的占比　" + "　".join(f"{c} {v:.1%}" for c, v in zip(budget_lab.CATEGORIES, observed)))
                st.dataframe([{"参考类型": name, **{c: f"{v:.1%}" for c, v in zip(budget_lab.CATEGORIES, reference)},
                               "占比总差（百分点）": round(distance, 1)}
                              for name, reference, distance in matches], hide_index=True)

    elif page == "预算推演":
        st.header("这个月可以从哪里省？")
        st.caption("先选消费类型，再填你自己的月预算。下面每一类的参考金额都由「结构占比 × 月预算」算出。")
        inputs, results = st.columns([1, 2], gap="large")
        with inputs.container(key="budget-inputs"):
            st.subheader("预算条件")
            profile = st.selectbox("选一种消费类型", list(budget_lab.PROFILES))
            st.caption(budget_lab.PROFILES[profile]["note"])
            months = previous_months(current)
            level = st.number_input("平时每月这六类一共花多少？（元）", min_value=0, value=1500, step=50,
                                    key=f"lab-level-{profile}")
            saving = st.number_input("这个月想省出多少？（元）", min_value=0, value=200, step=10,
                                     key=f"lab-saving-{profile}")
            budget = max(0, level - saving)
            ref = budget_lab.reference(profile, level * 100)
            st.caption(f"按这个类型，{level} 元大致这样分；先省 {saving} 元，这个月最多花 {budget} 元。")
            locked = st.multiselect("哪些类别按原来的水平花？", budget_lab.CATEGORIES,
                                    default=["餐饮", "交通"], key=f"lab-lock-{profile}")
            floors = {}
            for c in budget_lab.CATEGORIES:
                if c in locked:
                    floors[c] = ref[c]
                else:
                    floors[c] = round(st.number_input(f"{c}至少留多少钱？（元）", min_value=0.0,
                        max_value=ref[c]/100, value=0.0, step=1.0, key=f"lab-floor-{profile}-{c}") * 100)
        with results.container(key="budget-results"):
            st.subheader("分配结果")
            cap = budget * 100
            baseline, proposal, gap = budget_lab.simulate(ref, floors, cap)
            left, right = st.columns(2)
            left.metric("按类型结构的月支出", f"{sum(ref.values())/100:,.2f} 元")
            right.metric("这个方案预计花", f"{sum(proposal.values())/100:,.2f} 元")
            if gap:
                st.warning(f"按你设定的保留金额，预算还差 {gap/100:,.2f} 元。可以提高月预算、降低想省的钱，或调低某类的最低金额。")
            cuts = sorted((c for c in ref if proposal[c] < ref[c]), key=lambda c: proposal[c] - ref[c])
            if cuts:
                st.write("可以省下 " + "、".join(f"{c} {(ref[c]-proposal[c])/100:,.2f} 元" for c in cuts) + "。")
            else:
                st.info("当前方案没有调整任何类别。")
            frame = pd.DataFrame({"按结构参考": ref, "各类同比例缩减": baseline, "按你的条件分配": proposal}) / 100
            st.bar_chart(frame, stack=False, y_label="金额（元）")
            frame["按你的条件可省"] = pd.Series({c: (ref[c]-proposal[c])/100 for c in ref})
            frame["同比例方案低于保留金额"] = [baseline[c] < floors[c] for c in frame.index]
            st.dataframe(frame)
            st.caption("Python 先用类型占比把月预算拆成六类，再按各类还能让出的额度分摊要省的钱。资金按整数分计算。")
    elif page == "支出估算准不准":
        st.header("支出估算准不准")
        st.caption(f"数据来源：{mode}。使用已保存的消费流水和你在月报里确认过的整月账单。")
        st.write("消费按月加总，只统计消费支出。转账收入、退款收入和未归为消费的转出不参与；已合并的手动账单只算一次。")
        confirmed = [r[0] for r in db.execute("SELECT month FROM coverage WHERE month < ? ORDER BY month", (current,))]
        actual = {m: sum(totals(rows, m).values()) for m in confirmed}
        st.metric("已确认的完整月份", len(actual))
        if actual:
            st.subheader("每个月实际花了多少")
            st.caption("横轴是月份，纵轴是消费支出（人民币元）。每个点是该月实际支出，连线用来看变化。")
            st.line_chart(pd.Series({m: value / 100 for m, value in actual.items()}, name="实际支出（元）"),
                          x_label="月份", y_label="实际支出（元）", height=260)
            st.dataframe([{"月份": m, "实际支出（元）": value/100} for m, value in actual.items()], hide_index=True,
                         column_config={"实际支出（元）": st.column_config.NumberColumn(format="%.2f")})
        st.subheader("多花在哪？")
        consecutive = [m for m in confirmed if previous_months(m)[-1] in actual]
        if not consecutive:
            st.info("确认两个相邻的完整月份后，就能查出支出变化来自哪些类别。")
        else:
            selected_month = st.selectbox("想回顾哪个月？", consecutive, index=len(consecutive)-1)
            prior = previous_months(selected_month)[-1]
            comparisons = ["和上月实际比"]
            if previous_months(selected_month)[-2] in actual:
                comparisons.append("和前两月平均估算比")
            comparison = st.radio("拿什么做比较？", comparisons, horizontal=True)
            latest = totals(rows, selected_month)
            reference = totals(rows, prior)
            if comparison == "和前两月平均估算比":
                older = totals(rows, previous_months(selected_month)[-2])
                reference = {c: (reference[c] + older[c])/2 for c in CATEGORIES}
            difference = {c: latest[c] - reference[c] for c in CATEGORIES}
            net = sum(difference.values())
            direction = "多花" if net > 0 else "少花" if net < 0 else "持平"
            st.metric(f"{selected_month} {direction}", f"{abs(net)/100:,.2f} 元")
            top = max(difference, key=difference.get)
            if difference[top] > 0:
                st.write(f"增加最多的是「{top}」，比参考金额多 {difference[top]/100:,.2f} 元。可以点开明细，看看是一次性支出，还是下个月还会有。")
            else:
                st.write("各类别都没有高于参考金额。")
            changes = pd.DataFrame([{"类别": c, "实际（元）": latest[c]/100, "参考（元）": reference[c]/100,
                                     "差额（元）": difference[c]/100} for c in sorted(CATEGORIES, key=difference.get, reverse=True)])
            st.dataframe(changes, hide_index=True, column_config={
                c: st.column_config.NumberColumn(format="%.2f") for c in ("实际（元）", "参考（元）", "差额（元）")})
            with st.expander("查看该月交易，找出原因"):
                detail_category = st.selectbox("查看哪个类别？", CATEGORIES, index=CATEGORIES.index(top))
                details = [{"日期": r["day"], "对方": r["merchant"], "说明": r["note"], "金额（元）": r["cents"]/100}
                           for r in rows if r["day"][:7] == selected_month and r["category"] == detail_category]
                if details:
                    st.dataframe(details, hide_index=True, column_config={"金额（元）": st.column_config.NumberColumn(format="%.2f")})
                else:
                    st.info("这个月没有该类别的消费。")
        st.write("对每个测试月，用前一个月的支出估一次，再用前两个月的平均支出估一次。哪种方法平均差得更少，就在这份账本上更贴近实际。")
        results = backtest_months(actual)
        if not results:
            st.info("上图已能看实际花费。要比较估算准不准，需要连续 3 个完整月：前 2 个月用来估，第 3 个月用来核对。请到「每月明细」逐月确认。")
        else:
            frame = pd.DataFrame(results, columns=["月份", "实际支出", "按上月估算", "按前两月平均估算"]).set_index("月份") / 100
            methods = ["按上月估算", "按前两月平均估算"]
            errors = frame[methods].sub(frame["实际支出"], axis=0).abs().mean()
            st.bar_chart(frame, stack=False, y_label="金额（元）")
            st.dataframe(frame, column_config={c: st.column_config.NumberColumn(format="%.2f") for c in frame})
            st.dataframe([{"方法": method, "平均差多少（元）": round(errors[method], 2)}
                          for method in methods], hide_index=True,
                         column_config={"平均差多少（元）": st.column_config.NumberColumn(format="%.2f")})
            st.caption(f"共 {len(frame)} 个测试月。")
            st.download_button("下载估算对比表", frame.to_csv().encode("utf-8-sig"),
                               "月度支出估算对比.csv", mime="text/csv")

    else:
        st.header("下月怎么花")
        st.caption("填生活费和想存的钱，看看还剩多少能花。保存预算后可以查看每类还剩多少。")
        month = st.date_input("选择预算月份内任意日期", today).strftime("%Y-%m")
        history = previous_months(month)
        covered = {r[0] for r in db.execute("SELECT month FROM coverage")}
        missing = [m for m in history if m not in covered or m >= current]
        samples = [totals(rows, m) for m in history] if not missing else []
        if missing:
            st.info("可手动编制预算。以下历史月份待补齐或确认：" + "、".join(missing))
        else:
            st.dataframe([{"类别": c, **{m: v[c]/100 for m, v in zip(history, samples)},
                           "月均（元）": round(sum(v[c] for v in samples)/300, 2)} for c in CATEGORIES], hide_index=True)
        stored = db.execute("SELECT data FROM plans WHERE month=?", (month,)).fetchone()
        plan = json.loads(stored[0]) if stored else {}
        def amount(label, field, default=0):
            return round(st.number_input(label, min_value=0.0, value=plan.get(field, default)/100,
                                         step=1.0, format="%.2f", key=f"{mode}-{month}-{field}") * 100)
        income = amount("这个月有多少生活费？（元）", "income")
        saving = amount("想先存下多少钱？（元）", "saving")
        fixed = amount("这个月一定要付多少钱？（元）", "fixed")
        fixed_categories = st.multiselect("哪些类别的钱已经全部算进「一定要付」？", CATEGORIES,
                                         default=plan.get("fixed_categories", []), key=f"{mode}-{month}-fixed-cats")
        st.caption("没有一定要付的开销就填 0，这里留空。如果交通费只有一张月票，且月票钱已算在上面，就选「交通」。如果还要另外留钱打车，就先别选「交通」。")
        available = income-saving-fixed
        enabled = st.multiselect("剩下的钱想分给哪些类别？", [c for c in CATEGORIES if c not in fixed_categories],
                                 default=[c for c in plan.get("limits", list(CATEGORIES)) if c not in fixed_categories],
                                 key=f"{mode}-{month}-enabled")
        eligible = available > 0 and bool(enabled and samples) and (fixed == 0 or bool(fixed_categories))
        st.caption("预算推荐根据最近三个已确认的完整月份计算。历史花费超出可用额度时，按比例调低；有剩余时留给你自己安排。")
        if st.button("帮我分一下", type="primary", disabled=not eligible):
            averages, draft = suggest_budget(available, enabled, samples)
            for c, cents in draft.items():
                st.session_state[f"{mode}-{month}-{c}"] = cents / 100
            if sum(averages.values()) == 0:
                st.info("所选类别在这三个月没有支出，请按下月计划填写。")
            else:
                st.success("草案已填到下方。可以修改，满意后再点「保存预算」。")
                st.dataframe([{"类别": c, "历史月均（元）": averages[c]/100, "建议额度（元）": draft[c]/100,
                               "为什么": "按可用额度调低" if draft[c] < averages[c] else "沿用历史月均"}
                              for c in enabled], hide_index=True)
        limits = {c: amount(f"{c}预算（元）", c, round(sum(v[c] for v in samples)/3) if samples else 0) for c in enabled}
        balance = available-sum(limits.values())
        st.metric("存钱和必付开销扣完后，还能花", f"{available / 100:,.2f} 元")
        st.metric("还有多少钱没安排" if balance >= 0 else "计划超出了多少钱", f"{abs(balance)/100:,.2f} 元")
        if st.button("保存预算", disabled=balance < 0 or (fixed > 0 and not fixed_categories)):
            with db:
                db.execute("INSERT OR REPLACE INTO plans VALUES (?,?)",
                           (month, json.dumps(dict(income=income, saving=saving, fixed=fixed, fixed_categories=fixed_categories,
                                                   limits=limits, **limits), ensure_ascii=False)))
            st.success("预算已保存。")
            plan = dict(limits=limits, fixed_categories=fixed_categories)
        st.subheader("执行跟踪")
        actual = totals(rows, month)
        if month == current:
            st.caption("本月提醒规则：预算使用比例比时间进度高出超过 10 个百分点时提示。")
        progress = today.day/monthrange(today.year, today.month)[1]
        details = []
        for c, used in actual.items():
            limit = plan.get("limits", {}).get(c)
            if limit is None:
                state = "固定支出类" if c in plan.get("fixed_categories", []) else "未设置"
            elif used > limit:
                state = f"超支 {(used-limit)/100:,.2f} 元"
            elif used == limit and limit:
                state = "已用完"
            elif limit and month == current and used/limit > progress + .10:
                state = f"进度偏快（时间进度 {progress:.0%}）"
            else:
                state = "正常"
            details.append({"类别": c, "预算（元）": limit/100 if limit is not None else None,
                            "已花（元）": used/100, "剩余（元）": (limit-used)/100 if limit is not None else None,
                            "使用率": f"{used/limit:.1%}" if limit else "—", "状态": state})
        tracked = pd.DataFrame(details).dropna(subset=["预算（元）"])
        if not tracked.empty:
            st.bar_chart(tracked.set_index("类别")[["预算（元）","已花（元）"]], stack=False,color=["#16735e","#d48442"])
        st.dataframe(details, hide_index=True)
