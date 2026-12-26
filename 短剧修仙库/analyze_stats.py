# -*- coding: utf-8 -*-
"""analyze_stats.py — 合并播放量快照 + 规则分类 + 全量统计。

输入：修仙短剧_基础.json、修仙短剧_播放量_2026-12-25.jsonl
输出：
  修仙短剧_播放量_2026-12-25.json   合并后的播放量快照（sid -> 字段）
  修仙短剧_明细.csv                 23,803 条（含主类与多标签列）
  修仙短剧_按主类统计.csv
  修仙短剧_多标签词频.csv
  stats.json                        报告与书稿用到的全部数字
"""
import csv, json, re, sqlite3, statistics as st, sys
from collections import Counter, defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from xiuxian_rules import (PRIMARY_CLASSES, DEFAULT_CLASS, PRIMARY_RULE_NOTE, ORIGIN, GOLDEN_FINGER,
                           IDENTITY, PATHS, REALM_WORDS, SECT_WORDS, classify_primary, multi_label, full_text)

DB = "file:D:/DeepSeek/AI漫剧数据库/data/manju.db?mode=ro"

base = json.loads((HERE / "修仙短剧_基础.json").read_text(encoding="utf-8"))["rows"]
by_sid = {r["series_id"]: r for r in base}

# ---------- 合并播放量 ----------
play_map = {}
errs = {}
fetched_ts = []
for line in (HERE / "修仙短剧_播放量_2026-12-25.jsonl").read_text(encoding="utf-8").splitlines():
    if not line.strip():
        continue
    j = json.loads(line)
    fetched_ts.append(j["t"])
    for sid, rec in j.get("results", {}).items():
        play_map[sid] = rec
    for e in j.get("errors", []):
        if isinstance(e, dict) and "sid" in e:
            errs[e["sid"]] = e.get("err", "")
consolidated = {
    "fetched_at_start": fetched_ts[0] if fetched_ts else None,
    "fetched_at_end": fetched_ts[-1] if fetched_ts else None,
    "note": "openhongguo(ohg) PC.fetch 批量拉取；只读原库，仅存本目录；heat 与官网 hot_score 口径不同",
    "rows": play_map,
    "errors": errs,
}
(HERE / "修仙短剧_播放量_2026-12-25.json").write_text(json.dumps(consolidated, ensure_ascii=False), encoding="utf-8")

# ---------- 逐条打标 ----------
SEASON_RE = re.compile(r"第[一二三四五六七八九十百0-9]+季|第[0-9]+部|合集|全集")
NOISE_EP_RE = re.compile(r"[^\w\u4e00-\u9fff]+")

rows = []
for r in base:
    sid = r["series_id"]
    p = play_map.get(sid)
    code, cname = classify_primary(r)
    rec = dict(r)
    rec["class_code"] = code
    rec["class_name"] = cname
    rec["play"] = int(p["play_count"]) if p and p.get("play_count") is not None else None
    rec["heat"] = int(p["heat"]) if p and p.get("heat") is not None else None
    rec["follow"] = int(p["follow_count"]) if p and p.get("follow_count") is not None else None
    rec["ohg_ep"] = p.get("episode_count") if p else None
    rec["ohg_status"] = p.get("status") if p else None
    rec["fetch_err"] = (None if p else errs.get(sid, "not_fetched"))
    rec["noise_ep"] = (NOISE_EP_RE.sub("", (r.get("name") or "")) == "") or (r.get("episode_cnt") in (0, None))
    rec["is_season"] = bool(SEASON_RE.search(r.get("name") or ""))
    fy = r.get("first_visible_time")
    import time as _t
    rec["year"] = _t.strftime("%Y", _t.localtime(fy)) if fy else None
    rec["date"] = _t.strftime("%Y-%m-%d", _t.localtime(fy)) if fy else None
    rec["origin"] = multi_label(r, ORIGIN)
    rec["gf"] = multi_label(r, GOLDEN_FINGER)
    rec["ident"] = multi_label(r, IDENTITY)
    rec["path"] = multi_label(r, PATHS)
    rec["realm"] = [w for w in REALM_WORDS if w in full_text(r)]
    rec["sect"] = [w for w in SECT_WORDS if w in full_text(r)]
    # 原住民：没有任何来路标签
    rec["native"] = not (rec["origin"].get("穿越（含魂穿/身穿/穿成）") or rec["origin"].get("重生 / 转世")
                         or rec["origin"].get("穿书 / 穿剧 / 穿游戏") or rec["origin"].get("修仙归来 / 重返人间"))
    rows.append(rec)

plays = [r["play"] for r in rows if r["play"] is not None]
n = len(rows)
n_play = len(plays)
S = {}

# ---------- 基础盘 ----------
c = sqlite3.connect(DB, uri=True)
c.execute("pragma query_only=on")
total_lib = c.execute("select count(*) from detail").fetchone()[0]
c.close()
S["meta"] = {
    "lib_total": total_lib, "n": n, "recall_pct": round(n / total_lib * 100, 2),
    "n_play": n_play, "n_err": n - n_play,
    "fetch_start": consolidated["fetched_at_start"], "fetch_end": consolidated["fetched_at_end"],
    "year": dict(Counter(r["year"] or "unknown" for r in rows).most_common()),
    "intro_len_avg": round(sum(len(r["intro"] or "") for r in rows) / n, 1),
    "ep_median": st.median([r["episode_cnt"] for r in rows if r["episode_cnt"]]),
    "ep_mean": round(sum(r["episode_cnt"] for r in rows if r["episode_cnt"]) / sum(1 for r in rows if r["episode_cnt"]), 1),
    "season_n": sum(1 for r in rows if r["is_season"]),
    "tag_top": Counter(t for r in rows for t in (r["tags"] or [])).most_common(25),
}
S["play_totals"] = {
    "sum": sum(plays), "mean": round(sum(plays) / n_play),
    "median": st.median(plays), "max": max(plays),
    "ge_1e6": sum(1 for x in plays if x >= 1e6), "ge_1e7": sum(1 for x in plays if x >= 1e7),
    "ge_5e7": sum(1 for x in plays if x >= 5e7), "ge_1e8": sum(1 for x in plays if x >= 1e8),
    "lt_1e5": sum(1 for x in plays if x < 1e5),
}
sp = sorted(plays, reverse=True)
tot = sum(plays)
S["concentration"] = {k: round(sum(sp[:k]) / tot * 100, 1) for k in (10, 50, 100, 500)}
S["concentration"]["top1pct"] = round(sum(sp[:max(1, int(n_play * 0.01))]) / tot * 100, 1)
S["top20"] = [{"sid": r["series_id"], "name": r["name"], "cls": r["class_code"], "cls_name": r["class_name"],
               "ep": r["episode_cnt"], "play": r["play"], "follow": r["follow"], "heat": r["heat"],
               "tags": (r["tags"] or [])[:6], "date": r["date"], "had_old": bool(r.get("db_play_cnt"))}
              for r in sorted([r for r in rows if r["play"]], key=lambda x: -x["play"])[:20]]

# ---------- 主类 ----------
cls_rows = []
for code, name, _, _ in PRIMARY_CLASSES + [(DEFAULT_CLASS[0], DEFAULT_CLASS[1], None, None)]:
    sub = [r for r in rows if r["class_code"] == code]
    sp_ = [r["play"] for r in sub if r["play"] is not None]
    top = sorted([r for r in sub if r["play"]], key=lambda x: -x["play"])[:3]
    cls_rows.append({
        "code": code, "name": name, "n": len(sub), "pct": round(len(sub) / n * 100, 1),
        "play_sum": sum(sp_), "play_share": round(sum(sp_) / tot * 100, 1),
        "play_mean": round(sum(sp_) / len(sp_)) if sp_ else 0,
        "play_median": st.median(sp_) if sp_ else 0,
        "ep_mean": round(sum(r["episode_cnt"] for r in sub if r["episode_cnt"]) / max(1, sum(1 for r in sub if r["episode_cnt"])), 1),
        "ep_median": st.median([r["episode_cnt"] for r in sub if r["episode_cnt"]]) if sp_ else 0,
        "ge_1e7": sum(1 for x in sp_ if x >= 1e7),
        "top": [{"name": r["name"], "play": r["play"]} for r in top],
    })
S["classes"] = cls_rows

# ---------- 多标签维度 ----------
def dim_stats(table_name, fld):
    out = []
    for label in table_name:
        sub = [r for r in rows if fld in r and label in r[fld]]
        sp_ = [r["play"] for r in sub if r["play"] is not None]
        out.append({"label": label, "n": len(sub), "pct": round(len(sub) / n * 100, 1),
                    "play_sum": sum(sp_), "play_share": round(sum(sp_) / tot * 100, 1),
                    "play_median": st.median(sp_) if sp_ else 0,
                    "play_mean": round(sum(sp_) / len(sp_)) if sp_ else 0})
    out.sort(key=lambda x: -x["n"])
    return out

S["origin"] = dim_stats(ORIGIN, "origin")
S["origin"].append({"label": "原住民（无穿/重/穿书/归来标记）", "n": sum(1 for r in rows if r["native"]),
                    "pct": round(sum(1 for r in rows if r["native"]) / n * 100, 1),
                    "play_sum": sum(r["play"] for r in rows if r["native"] and r["play"]),
                    "play_share": round(sum(r["play"] for r in rows if r["native"] and r["play"]) / tot * 100, 1),
                    "play_median": st.median([r["play"] for r in rows if r["native"] and r["play"]]) if any(r["native"] and r["play"] for r in rows) else 0,
                    "play_mean": round(sum(r["play"] for r in rows if r["native"] and r["play"]) / max(1, sum(1 for r in rows if r["native"] and r["play"])))})
S["golden"] = dim_stats(GOLDEN_FINGER, "gf")
S["identity"] = dim_stats(IDENTITY, "ident")
S["paths"] = dim_stats(PATHS, "path")

# ---------- 场景 / 境界词（纯词频） ----------
def word_counts(words, field="all"):
    out = []
    for w in words:
        if field == "sect":
            k = sum(1 for r in rows if w in r["sect"])
        else:
            k = sum(1 for r in rows if w in full_text(r))
        out.append({"w": w, "n": k})
    return out

S["sect_words"] = sorted(word_counts(SECT_WORDS, "sect"), key=lambda x: -x["n"])
S["realm_words"] = word_counts(REALM_WORDS)
# 更细的境界词（名字/简介里直接数）
realm_extra = ["炼气", "练气", "筑基", "金丹", "元婴", "化神", "炼虚", "合体", "大乘", "渡劫", "飞升", "真仙", "金仙",
               "大罗金仙", "仙帝", "仙尊", "仙王", "仙君", "长生", "寿元", "天劫", "心魔", "道心", "灵根", "天灵根",
               "伪灵根", "五灵根", "单灵根", "混沌", "天道", "气运", "因果", "大道", "法则", "领域", "神识"]
S["realm_extra"] = word_counts(realm_extra)

# ---------- 集数分桶 ----------
buckets = [(0, 50, "≤50 集"), (51, 100, "51–100 集"), (101, 200, "101–200 集"), (201, 400, "201–400 集"),
           (401, 800, "401–800 集"), (801, 10 ** 6, "800 集以上")]
bks = []
for lo, hi, lab in buckets:
    sub = [r for r in rows if r["episode_cnt"] and lo <= r["episode_cnt"] <= hi]
    sp_ = [r["play"] for r in sub if r["play"] is not None]
    bks.append({"label": lab, "n": len(sub), "pct": round(len(sub) / n * 100, 1),
                "play_median": st.median(sp_) if sp_ else 0, "play_mean": round(sum(sp_) / len(sp_)) if sp_ else 0,
                "play_sum": sum(sp_)})
S["ep_buckets"] = bks

# ---------- 播放量增长（旧快照 -> 新快照） ----------
old = [r for r in rows if (r.get("db_play_cnt") or 0) > 0 and r["play"] is not None]
S["old_snapshot"] = {"n": len(old), "old_sum": sum(r["db_play_cnt"] for r in old),
                     "new_sum": sum(r["play"] for r in old),
                     "growth_pct": round((sum(r["play"] for r in old) / sum(r["db_play_cnt"] for r in old) - 1) * 100, 1)}
for label, key in (("10-24", "2026-10-24"), ("12-25", "2026-12-25")):
    sub = [r for r in old if key in (r.get("db_meta_at") or "")]
    if not sub:
        continue
    gains = sorted(sub, key=lambda r: -(r["play"] - r["db_play_cnt"]))
    S["old_snapshot"][label] = {
        "n": len(sub), "old_sum": sum(r["db_play_cnt"] for r in sub), "new_sum": sum(r["play"] for r in sub),
        "growth_pct": round((sum(r["play"] for r in sub) / sum(r["db_play_cnt"] for r in sub) - 1) * 100, 1),
        "median_growth": round(st.median([(r["play"] / r["db_play_cnt"] - 1) * 100 for r in sub]), 1),
        "up_n": sum(1 for r in sub if r["play"] > r["db_play_cnt"]),
        "down_n": sum(1 for r in sub if r["play"] < r["db_play_cnt"]),
        "top_gainers": [{"name": r["name"], "old": r["db_play_cnt"], "new": r["play"]} for r in gains[:10]],
    }
S["missing_meta"] = {
    "n": sum(1 for r in rows if not (r.get("db_play_cnt") or 0)),
    "recent_oct": sum(1 for r in rows if not (r.get("db_play_cnt") or 0) and (r.get("first_visible_time") or 0) >= 1790784000),
    "fetched": sum(1 for r in rows if not (r.get("db_play_cnt") or 0) and r["play"] is not None),
    "sum": sum(r["play"] for r in rows if not (r.get("db_play_cnt") or 0) and r["play"] is not None),
    "top": [{"name": r["name"], "play": r["play"]} for r in
            sorted([r for r in rows if not (r.get("db_play_cnt") or 0) and r["play"]], key=lambda x: -x["play"])[:10]],
}

# ---------- 标题词 ----------
name_tokens = ["修仙", "修真", "仙", "剑", "丹", "符", "阵", "兽", "灵根", "宗门", "仙宗", "剑宗", "仙门", "仙界",
               "飞升", "长生", "开局", "穿越", "重生", "穿书", "系统", "签到", "无敌", "最强", "神级", "全球",
               "都市", "现代", "高考", "直播", "摆烂", "躺平", "苟", "内卷", "反派", "炮灰", "女配", "师兄",
               "师妹", "师姐", "师尊", "师父", "老祖", "女帝", "魔尊", "圣女", "仙子", "仙尊", "仙帝", "剑仙",
               "剑修", "废柴", "废材", "凡人", "杂役", "外门", "内门", "家族", "世家", "萌宝", "团宠", "小祖宗",
               "下山", "归来", "出山", "逆袭", "打脸", "让你", "我靠", "我在", "说好", "一觉醒来", "醒来",
               "校花", "校霸", "总裁", "豪门", "首富", "杂货铺", "药铺", "火锅", "外卖", "程序员", "科学家",
               "教授", "打工人", "社畜", "大学生", "高中生", "少年", "少女", "奶爸", "仙途", "问道", "永生",
               "天道", "大道", "混沌", "洪荒", "西游", "封神", "三国", "末世", "星际", "赛博", "灵气复苏",
               "高武", "武考", "手机", "网络", "游戏", "副本", "搞笑", "神豪", "亿万", "多子多福", "苟道"]
S["title_words"] = sorted([{"w": w, "n": sum(1 for r in rows if w in (r["name"] or ""))} for w in name_tokens],
                          key=lambda x: -x["n"])

# ---------- 系列名（第 N 季） ----------
seasons = Counter()
for r in rows:
    m = re.search(r"第([一二三四五六七八九十百0-9]+)季", r["name"] or "")
    if m:
        seasons[m.group(1)] += 1
S["season_seq"] = dict(seasons.most_common(12))

# ---------- 补充口径：公共设施覆盖率 / 起手高低 / 系统与否 ----------
def cov(pred):
    sub = [r for r in rows if pred(r)]
    sp_ = [r["play"] for r in sub if r["play"] is not None]
    return {"n": len(sub), "pct": round(len(sub) / n * 100, 1),
            "play_share": round(sum(sp_) / tot * 100, 1) if sp_ else 0,
            "play_median": st.median(sp_) if sp_ else 0,
            "play_mean": round(sum(sp_) / len(sp_)) if sp_ else 0}

S["facility_cov"] = {
    "sect": cov(lambda r: any(w in full_text(r) for w in ("宗门", "仙门", "仙宗", "仙派", "门派"))),
    "realm_word": cov(lambda r: bool(r["realm"])),
    "gen": cov(lambda r: any(w in full_text(r) for w in ("灵根",))),
    "dabi": cov(lambda r: any(w in full_text(r) for w in ("大比", "考核", "试炼"))),
    "mijing": cov(lambda r: any(w in full_text(r) for w in ("秘境", "禁地"))),
    "zhanglao": cov(lambda r: any(w in full_text(r) for w in ("长老", "掌门", "宗主"))),
}
LOW = {"废柴 / 废灵根", "凡人 / 无灵根", "杂役 / 扫地", "外门弟子", "散修", "弃子 / 弃徒 / 孤儿", "赘婿"}
HIGH = {"仙尊 / 仙帝 / 仙王", "魔尊 / 魔主", "老祖 / 师祖", "掌门 / 宗主", "女帝"}
S["start_positions"] = {
    "low": cov(lambda r: bool(set(r["ident"].keys()) & LOW)),
    "high": cov(lambda r: bool(set(r["ident"].keys()) & HIGH)),
    "both": cov(lambda r: bool(set(r["ident"].keys()) & LOW) and bool(set(r["ident"].keys()) & HIGH)),
}
S["system_vs_not"] = {
    "with": cov(lambda r: "系统" in r["gf"]),
    "without": cov(lambda r: "系统" not in r["gf"]),
}
S["err_detail"] = {
    "n": n - n_play,
    "with_old": sum(1 for r in rows if r["play"] is None and (r.get("db_play_cnt") or 0) > 0),
    "old_sum": sum(r.get("db_play_cnt") or 0 for r in rows if r["play"] is None),
    "old_median": st.median([r["db_play_cnt"] for r in rows if r["play"] is None and (r.get("db_play_cnt") or 0) > 0]) if any(r["play"] is None and (r.get("db_play_cnt") or 0) > 0 for r in rows) else 0,
    "by_prefix": dict(Counter(r["series_id"][:3] for r in rows if r["play"] is None).most_common(10)),
    "errs": Counter((r.get("fetch_err") or "unknown")[:60] for r in rows if r["play"] is None).most_common(5),
}
_off = [r for r in rows if r["play"] is None]
_on = [r for r in rows if r["play"] is not None]
def _sh(rs, pred):
    return round(sum(1 for r in rs if pred(r)) / len(rs) * 100, 1) if rs else 0
_cross = lambda r: any(k.startswith("穿越") for k in r["origin"])
_crossbook = lambda r: any(k.startswith("穿书") for k in r["origin"])
_tag = lambda t: (lambda r: t in (r["tags"] or []))
_text = lambda w: (lambda r: w in full_text(r))
S["err_detail"].update({
    "by_class": dict(Counter(r["class_code"] for r in _off).most_common()),
    "by_class_pct": {c: round(v / len(_off) * 100, 1) for c, v in Counter(r["class_code"] for r in _off).items()},
    "ok_by_class_pct": {c: round(v / len(_on) * 100, 1) for c, v in Counter(r["class_code"] for r in _on).items()},
    "year": dict(Counter(r["year"] or "unknown" for r in _off).most_common()),
    "ep_median": st.median([r["episode_cnt"] for r in _off if r["episode_cnt"]]),
    "ep_mean": round(sum(r["episode_cnt"] for r in _off if r["episode_cnt"]) / sum(1 for r in _off if r["episode_cnt"]), 1),
    "ok_ep_median": st.median([r["episode_cnt"] for r in _on if r["episode_cnt"]]),
    "ok_ep_mean": round(sum(r["episode_cnt"] for r in _on if r["episode_cnt"]) / sum(1 for r in _on if r["episode_cnt"]), 1),
    "cross_pct": _sh(_off, _cross), "ok_cross_pct": _sh(_on, _cross),
    "cross_n": sum(1 for r in _off if _cross(r)),
    "crossbook_pct": _sh(_off, _crossbook), "ok_crossbook_pct": _sh(_on, _crossbook),
    "native_pct": round(sum(1 for r in _off if r["native"]) / len(_off) * 100, 1),
    "ok_native_pct": round(sum(1 for r in _on if r["native"]) / len(_on) * 100, 1),
    "tag_compare": {t: {"off": _sh(_off, _tag(t)), "ok": _sh(_on, _tag(t))} for t in ["系统", "修仙问道", "修真", "穿越", "都市"]},
    "text_compare": {w: {"off": _sh(_off, _text(w)), "ok": _sh(_on, _text(w))} for w in ["系统", "穿越", "重生", "归来", "下山", "宗门"]},
    "month_top": dict(Counter((r["date"] or "unknown")[:7] for r in _off).most_common(6)),
    "early_2026_pct": round(sum(1 for r in _off if (r["date"] or "") and (r["date"] or "") <= "2026-05-31") / len(_off) * 100, 1),
    "old_top": [{"name": r["name"], "old": r["db_play_cnt"], "cls": r["class_code"], "year": r["year"]}
                for r in sorted([r for r in _off if (r.get("db_play_cnt") or 0) > 0], key=lambda x: -x["db_play_cnt"])[:5]],
    "old_ge_1e6": sum(1 for r in _off if (r.get("db_play_cnt") or 0) >= 1_000_000),
})
# 职业称谓词的稀有度（“阵”是打架手段，不是职业）
path_titles = ["剑修", "剑仙", "丹师", "炼丹师", "炼器师", "符师", "阵师", "阵法师", "御兽师", "灵兽师", "体修",
               "医修", "毒修", "佛修", "魔修", "符修", "丹修", "器修", "剑客", "剑道"]
S["path_titles"] = sorted([{"w": w, "n": sum(1 for r in rows if w in full_text(r))} for w in path_titles],
                          key=lambda x: -x["n"])

# ---------- 写 CSV ----------
def w_csv(path, fieldnames, it):
    path = Path(path)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for x in it:
            w.writerow(x)
    try:
        tmp.replace(path)
    except PermissionError:
        if path.exists() and path.read_bytes() == tmp.read_bytes():
            tmp.unlink()
            print(f"[warn] {path.name} 被其它程序占用，内容未变，保留原文件")
        else:
            print(f"[warn] {path.name} 被占用且内容有变：新内容在 {tmp.name}")
            raise

detail_cols = ["series_id", "name", "class_code", "class_name", "episode_cnt", "year", "date", "play", "follow",
               "heat", "db_play_cnt", "db_meta_at", "fetch_err", "tags", "intro", "origin", "gf", "ident", "path",
               "realm", "sect"]
w_csv(HERE / "修仙短剧_明细.csv", detail_cols, ({
    "series_id": r["series_id"], "name": r["name"], "class_code": r["class_code"], "class_name": r["class_name"],
    "episode_cnt": r["episode_cnt"], "year": r["year"], "date": r["date"], "play": r["play"], "follow": r["follow"],
    "heat": r["heat"], "db_play_cnt": r["db_play_cnt"], "db_meta_at": r["db_meta_at"], "fetch_err": r["fetch_err"],
    "tags": "|".join(r["tags"] or []), "intro": (r["intro"] or "").replace("\n", " "),
    "origin": "|".join(r["origin"].keys()), "gf": "|".join(r["gf"].keys()), "ident": "|".join(r["ident"].keys()),
    "path": "|".join(r["path"].keys()), "realm": "|".join(r["realm"]), "sect": "|".join(r["sect"]),
} for r in rows))
w_csv(HERE / "修仙短剧_按主类统计.csv", ["code", "name", "n", "pct", "play_sum", "play_share", "play_mean",
                                   "play_median", "ep_mean", "ep_median", "ge_1e7"], cls_rows)
multi_rows = []
for dim, lst in (("来路", S["origin"]), ("金手指", S["golden"]), ("开局身份", S["identity"]), ("修行路数", S["paths"])):
    for x in lst:
        multi_rows.append({"dim": dim, **x})
w_csv(HERE / "修仙短剧_多标签词频.csv", ["dim", "label", "n", "pct", "play_sum", "play_share", "play_median", "play_mean"], multi_rows)

(HERE / "stats.json").write_text(json.dumps(S, ensure_ascii=False, indent=1), encoding="utf-8")

# ---------- 控制台摘要 ----------
print("== meta ==", json.dumps(S["meta"], ensure_ascii=False)[:600])
print("== play_totals ==", S["play_totals"])
print("== concentration ==", S["concentration"])
print("== classes ==")
for x in cls_rows:
    print(f"  {x['code']} {x['name']:22s} n={x['n']:5d} ({x['pct']:4.1f}%)  play={x['play_sum']/1e8:6.2f}亿 ({x['play_share']:4.1f}%)  中位={x['play_median']:>10,.0f}  均值={x['play_mean']:>10,.0f}  集均={x['ep_mean']:5.1f}  ≥千万={x['ge_1e7']}  top={x['top'][0]['name'] if x['top'] else '-'}")
print("== origin ==")
for x in S["origin"]:
    print(f"  {x['label']:24s} {x['n']:6d} {x['pct']:5.1f}%  中位={x['play_median']:>10,.0f} 均值={x['play_mean']:>10,.0f} 播放占比={x['play_share']}%")
print("== golden ==")
for x in S["golden"]:
    print(f"  {x['label']:24s} {x['n']:6d} {x['pct']:5.1f}%  中位={x['play_median']:>10,.0f}")
print("== identity ==")
for x in S["identity"]:
    print(f"  {x['label']:20s} {x['n']:6d} {x['pct']:5.1f}%  中位={x['play_median']:>10,.0f}")
print("== paths ==")
for x in S["paths"]:
    print(f"  {x['label']:22s} {x['n']:6d} {x['pct']:5.1f}%  中位={x['play_median']:>10,.0f}")
print("== sect ==", ", ".join(f"{x['w']}:{x['n']}" for x in S["sect_words"]))
print("== realm ==", ", ".join(f"{x['w']}:{x['n']}" for x in S["realm_extra"]))
print("== ep_buckets ==")
for x in S["ep_buckets"]:
    print(f"  {x['label']:12s} n={x['n']:6d} ({x['pct']:4.1f}%) 中位={x['play_median']:>10,.0f} 均值={x['play_mean']:>10,.0f}")
print("== old_snapshot ==", json.dumps(S["old_snapshot"], ensure_ascii=False)[:1200])
print("== missing_meta ==", json.dumps({k: v for k, v in S["missing_meta"].items() if k != 'top'}, ensure_ascii=False))
print("== title words ==", ", ".join(f"{x['w']}:{x['n']}" for x in S["title_words"] if x["n"] >= 100))
print("== seasons ==", S["season_seq"])
print("== top20 ==")
for i, x in enumerate(S["top20"], 1):
    print(f"  {i:2d}. {x['play']:>12,} | {x['name']} | {x['cls']} | ep={x['ep']} | {x['date']}")
print("DONE")