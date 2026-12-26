# -*- coding: utf-8 -*-
"""只读分析 AI漫剧数据库的 set_feed 系列剧表，输出本书可用的清洗数据。

数据口径：
- set_feed.json 是手工日更快照，只代表抓取时点的库存；
- 首季通常没有“第一季”后缀，不能靠剧名判断是否系列；
- 缺失的季卡上线日期用 manju.db 的 work.publish_date 回填；
- 不写原数据库，所有输出写到短剧修仙库目录。

输出：
  系列剧_套汇总.csv          全部系列套（14k 行）
  修仙系列剧_套汇总.csv      与修仙短剧明细精确命中的系列套
  修仙系列剧_季卡明细.csv    修仙系列的每张季卡（含回填日期）
"""
from __future__ import annotations

import csv
import datetime
import json
import sqlite3
import statistics
from pathlib import Path

BASE = Path(__file__).resolve().parent
SET_FEED = Path(r"D:\DeepSeek\AI漫剧数据库\data\set_feed.json")
DB = Path(r"D:\DeepSeek\AI漫剧数据库\data\manju.db")
XX_CSV = BASE / "修仙短剧_明细.csv"


def date_or_none(v):
    try:
        return datetime.date.fromisoformat(str(v)[:10])
    except Exception:
        return None


def bigrams(text: str) -> set[str]:
    t = "".join((text or "").split())
    return {t[i:i + 2] for i in range(len(t) - 1)}


def main() -> None:
    sets = json.loads(SET_FEED.read_text(encoding="utf-8"))["sets"]
    xx_sids: set[str] = set()
    with XX_CSV.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            xx_sids.add(row["series_id"])

    # 需要回填日期的 sid；同时取简介供简介策略分析
    missing_sids = list(dict.fromkeys(
        c["sid"] for s in sets for c in s.get("cards", []) if not c.get("pd")
    ))
    all_sids = list(dict.fromkeys(
        c["sid"] for s in sets for c in s.get("cards", [])
    ))
    con = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True, timeout=15)
    cur = con.cursor()
    work: dict[str, tuple[str, str]] = {}
    for i in range(0, len(all_sids), 400):
        chunk = all_sids[i:i + 400]
        q = ",".join("?" * len(chunk))
        for sid, pub, intro in cur.execute(
            f"SELECT series_id, publish_date, intro FROM work WHERE series_id IN ({q})", chunk
        ):
            work[sid] = (pub or "", intro or "")
    con.close()

    set_rows: list[dict] = []
    card_rows: list[dict] = []
    for s in sets:
        cards = s.get("cards", [])
        xx_hit = any(c.get("sid") in xx_sids for c in cards)
        filled_cards = []
        for c in cards:
            pub = (work.get(c["sid"], ("", ""))[0] or "")
            pd_raw = c.get("pd") or ""
            pd_fill = pd_raw or pub
            filled_cards.append({
                "se": c.get("se") or 1,
                "sid": c.get("sid"),
                "nm": c.get("nm") or "",
                "pd_raw": pd_raw,
                "pd": pd_fill,
                "eps": c.get("eps"),
                "hot": c.get("hot"),
                "cls": c.get("cls") or "",
            })
        dated = [(x["se"], date_or_none(x["pd"])) for x in filled_cards if date_or_none(x["pd"])]
        dates = [d for _, d in dated]
        first = min(dates) if dates else None
        last = max(dates) if dates else None
        span = (last - first).days if dates else None
        # 相邻季简介相似度（按季号排序）
        intro_cards = sorted(
            [x for x in filled_cards if work.get(x["sid"], ("", ""))[1].strip()],
            key=lambda x: x["se"],
        )
        same, sims = [], []
        for a, b in zip(intro_cards, intro_cards[1:]):
            ta = work[a["sid"]][1].strip()
            tb = work[b["sid"]][1].strip()
            A, B = bigrams(ta), bigrams(tb)
            same.append(ta == tb)
            if A | B:
                sims.append(len(A & B) / len(A | B))
        eq_rate = sum(same) / len(same) if same else None
        jac = statistics.median(sims) if sims else None
        if eq_rate is None:
            intro_type = "无简介/单季"
        elif eq_rate >= 0.8:
            intro_type = "固定钩子型"
        elif eq_rate <= 0.2:
            intro_type = "逐季追更型"
        else:
            intro_type = "中间型"
        row = {
            "set_sid": s.get("sid"),
            "title": s.get("title") or "",
            "nse": len(cards),
            "eps": s.get("eps"),
            "first": first.isoformat() if first else "",
            "last": last.isoformat() if last else "",
            "span_days": span,
            "hot_last": s.get("hot_last") or 0,
            "is_xiuxian": int(xx_hit),
            "n_missing_pd_raw": sum(not x["pd_raw"] for x in filled_cards),
            "n_missing_pd_after": sum(not date_or_none(x["pd"]) for x in filled_cards),
            "intro_same_rate": round(eq_rate, 3) if eq_rate is not None else "",
            "intro_jaccard_median": round(jac, 3) if jac is not None else "",
            "intro_type": intro_type,
        }
        set_rows.append(row)
        if xx_hit:
            for x in filled_cards:
                card_rows.append({
                    "set_sid": s.get("sid"),
                    "set_title": s.get("title") or "",
                    "nse": len(cards),
                    "se": x["se"],
                    "sid": x["sid"],
                    "nm": x["nm"],
                    "pd_raw": x["pd_raw"],
                    "pd": x["pd"],
                    "pd_source": "set_feed" if x["pd_raw"] else ("work.publish_date" if x["pd"] else "missing"),
                    "eps": x["eps"],
                    "hot": x["hot"],
                    "cls": x["cls"],
                    "is_xiuxian": 1,
                })

    def write_csv(name: str, rows: list[dict]) -> None:
        if not rows:
            return
        with (BASE / name).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    write_csv("系列剧_套汇总.csv", set_rows)
    xx_rows = [r for r in set_rows if r["is_xiuxian"]]
    for r in xx_rows:
        r["long_bucket"] = ""
        if r["nse"] >= 10:
            if r["span_days"] is None:
                r["long_bucket"] = "日期不全"
            elif r["span_days"] <= 7:
                r["long_bucket"] = "≤7天"
            elif r["span_days"] < 30:
                r["long_bucket"] = "8–29天"
            elif r["span_days"] < 90:
                r["long_bucket"] = "30–89天"
            else:
                r["long_bucket"] = "≥90天真长线"
    write_csv("修仙系列剧_套汇总.csv", xx_rows)
    write_csv("修仙系列剧_季卡明细.csv", card_rows)

    long_sets = [r for r in xx_rows if r["nse"] >= 10]
    print(f"sets={len(set_rows)} xiu_xian_sets={len(xx_rows)} xiu_xian_cards={len(card_rows)} long_sets={len(long_sets)}")
    from collections import Counter
    print("long_bucket_after_backfill", dict(Counter(r["long_bucket"] for r in long_sets)))
    print("intro_type_xiuxian", dict(Counter(r["intro_type"] for r in xx_rows)))
    print("intro_type_long", dict(Counter(r["intro_type"] for r in long_sets)))
    print("missing_pd_cards_raw", sum(r["n_missing_pd_raw"] for r in set_rows),
          "after_backfill", sum(r["n_missing_pd_after"] for r in set_rows))
    print("long_sets_by_bucket:")
    for b in ["≤7天", "8–29天", "30–89天", "≥90天真长线", "日期不全"]:
        g = [r for r in long_sets if r["long_bucket"] == b]
        if g:
            print(" ", b, len(g), [x["title"] for x in g][:30])


if __name__ == "__main__":
    main()