# -*- coding: utf-8 -*-
"""build_report_html.py — 读 stats.json，生成 修仙短剧类型学报告.html。"""
import json, sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
S = json.loads((HERE / "stats.json").read_text(encoding="utf-8"))
OUT = HERE / "修仙短剧类型学报告.html"

M = S["meta"]; P = S["play_totals"]; C = S["concentration"]; CL = S["classes"]
BY = {c["code"]: c for c in CL}


def fi(x):
    return f"{x:,.0f}" if isinstance(x, float) else f"{x:,}"


def fy(x):
    if x >= 1e8:
        return f"{x / 1e8:.2f} 亿"
    if x >= 1e4:
        return f"{x / 1e4:.1f} 万"
    return f"{x:,}"


def pc(x):
    return f"{x:.1f}%"


def bar(label, n, maxn, text, cls=""):
    w = max(0.6, n / maxn * 100) if maxn else 0
    c = f' class="{cls}"' if cls else ""
    return (f'<div class="bar"><span class="lb">{label}</span>'
            f'<span class="tk"><i{c} style="width:{w:.1f}%"></i></span>'
            f'<span class="vv">{text}</span></div>')


def chips(items, big=400, key_n="n"):
    out = []
    for it in items:
        w = it.get("w") or it.get("label")
        n = it[key_n]
        c = "chip big" if n >= big else "chip"
        out.append(f'<span class="{c}">{w}<b>{n:,}</b></span>')
    return "\n".join(out)


def table(headers, rows, num_cols=()):
    th = "".join(f'<th class="n">{h}</th>' if i in num_cols else f"<th>{h}</th>" for i, h in enumerate(headers))
    body = []
    for r in rows:
        tds = "".join(f'<td class="n">{c}</td>' if i in num_cols else f"<td>{c}</td>" for i, c in enumerate(r))
        body.append(f"<tr>{tds}</tr>")
    return f"<table><thead><tr>{th}</tr></thead><tbody>{''.join(body)}</tbody></table>"


# ---- 常用数 ----
n_tot = M["n"]; n_play = M["n_play"]; n_err = M["n_err"]
cov_pct = n_play / n_tot * 100
top20 = S["top20"]
orig = {x["label"]: x for x in S["origin"]}
gf = {x["label"]: x for x in S["golden"]}
ident_l = S["identity"]
paths = S["paths"]
sect = S["sect_words"]
realm = {x["w"]: x["n"] for x in S["realm_extra"]}
fc = S["facility_cov"]; sp_ = S["start_positions"]; sysv = S["system_vs_not"]
old = S["old_snapshot"]; miss = S["missing_meta"]
m6 = BY["M6"]; m10 = BY["M10"]; m5 = BY["M5"]; m3 = BY["M3"]; m1 = BY["M1"]; m2 = BY["M2"]; m9 = BY["M9"]; m8 = BY["M8"]; m4 = BY["M4"]; m7 = BY["M7"]
cls_mean_max = max(CL, key=lambda x: x["play_mean"])
cls_mean_min = min(CL, key=lambda x: x["play_mean"] if x["n"] > 0 else 1e18)
mean_rank = sorted(CL, key=lambda x: -x["play_mean"])
m5_mean_rank = mean_rank.index(m5) + 1
tw_map = {x["w"]: x["n"] for x in S["title_words"]}
sect_map = {x["w"]: x["n"] for x in sect}
ident_map = {x["label"]: x["n"] for x in ident_l}
eff = {c["code"]: round(c["play_share"] / c["pct"], 2) if c["pct"] else 0 for c in CL}
low_p = P["lt_1e5"] / n_play * 100
err = S["err_detail"]
topttitle = top20[0] if top20 else {"name": "—", "play": 0, "ep": "—"}

years = M["year"]
y26 = years.get("2026", 0); y25 = years.get("2025", 0); y24 = years.get("2024", 0)
yold = years.get("2023", 0) + years.get("unknown", 0)
timeline = (
    f'<div class="timeline"><i style="flex:{y26};background:var(--red)"></i><i style="flex:{y25};background:var(--gold)"></i>'
    f'<i style="flex:{max(1, y24)};background:var(--blue)"></i><i style="flex:{max(1, yold)};background:#c9bfae"></i></div>'
    f'<div class="lg"><span><s style="background:var(--red)"></s>2026 · {fi(y26)}</span>'
    f'<span><s style="background:var(--gold)"></s>2025 · {fi(y25)}</span>'
    f'<span><s style="background:var(--blue)"></s>2024 · {fi(y24)}</span>'
    f'<span><s style="background:#c9bfae"></s>2023 及更早 / 未知 · {fi(yold)}</span></div>'
)

# ---- 一、主类 bars（统一按数值从高到低排序）----
cls_sorted = sorted(CL, key=lambda c: -c["n"])
max_cls = max(c["n"] for c in cls_sorted)
cls_bars = "\n".join(
    bar(f'{c["code"]} {c["name"]}', c["n"], max_cls, f'{c["n"]:,} · {pc(c["pct"])}',
        "g" if c["code"] == "M5" else ("b" if c["code"] == "M3" else ""))
    for c in cls_sorted
)
cls_play_sorted = sorted(CL, key=lambda c: -c["play_share"])
max_ps = max(c["play_share"] for c in cls_play_sorted)
cls_play_bars = "\n".join(bar(f'{c["code"]} {c["name"]}', c["play_share"], max_ps, f'{c["play_share"]:.1f}%', "b") for c in cls_play_sorted)

# ---- 主类 x 播放表 ----
cls_table = table(
    ["", "主类", "部数", "部数占比", "播放合计", "播放份额", "单部均值", "中位播放", "≥ 千万", "播放最高的一部"],
    [[c["code"], c["name"], f'{c["n"]:,}', pc(c["pct"]), fy(c["play_sum"]), pc(c["play_share"]),
      fy(c["play_mean"]), fi(c["play_median"]), f'{c["ge_1e7"]}',
      (c["top"][0]["name"] + f'（{fy(c["top"][0]["play"])}）') if c["top"] else "—"] for c in CL],
    num_cols=(2, 3, 4, 5, 6, 7, 8),
)

# ---- 集数分桶 ----
ep_tab = table(
    ["集数段", "部数", "占比", "中位播放", "平均播放"],
    [[b["label"], f'{b["n"]:,}', pc(b["pct"]), fi(b["play_median"]), fy(b["play_mean"])] for b in S["ep_buckets"]],
    num_cols=(1, 2, 3, 4),
)

# ---- TOP20 ----
top20_rows = []
for i, x in enumerate(top20, 1):
    top20_rows.append((str(i), x["name"], f'{x["cls"]} {x["cls_name"]}', str(x["ep"]), f'{x["play"]:,}',
                       f'{x["follow"]:,}' if x["follow"] else "—", f'{x["heat"]:,}' if x["heat"] else "—"))
top20_tab = table(["#", "剧名", "主类", "集数", "播放量", "追剧", "热度"], top20_rows, num_cols=(3, 4, 5, 6))

# ---- 来路 ----
origin_sorted = sorted(S["origin"], key=lambda x: -x["n"])
max_o = max(x["n"] for x in origin_sorted)
origin_bars = "\n".join(
    bar(x["label"], x["n"], max_o, f'{x["n"]:,} · {pc(x["pct"])}', "b" if "原住民" in x["label"] else ("g" if "归来" in x["label"] or "穿书" in x["label"] else ""))
    for x in origin_sorted)

# ---- 金手指 ----
golden_sorted = sorted(S["golden"], key=lambda x: -x["n"])
max_g = max(x["n"] for x in golden_sorted)
gold_bars = "\n".join(bar(x["label"], x["n"], max_g, f'{x["n"]:,} · {pc(x["pct"])}', "b" if x["label"] in ("系统",) else "")
                      for x in golden_sorted[:11])

# ---- 身份 ----
ident_sorted = sorted(ident_l, key=lambda x: -x["n"])
max_i = max(x["n"] for x in ident_sorted)
ident_bars = "\n".join(bar(x["label"], x["n"], max_i, f'{x["n"]:,} · {pc(x["pct"])}', "b" if x["label"] in ("废柴 / 废灵根", "凡人 / 无灵根", "杂役 / 扫地") else "")
                       for x in ident_sorted[:16])

# ---- 宗门解剖 ----
sect_sorted = sorted(sect, key=lambda x: -x["n"])
max_s = max(x["n"] for x in sect_sorted)
sect_bars = "\n".join(bar(x["w"], x["n"], max_s, f'{x["n"]:,} · {x["n"] / n_tot * 100:.1f}%', "b" if x["w"] in ("杂役", "外门", "内门", "真传") else "")
                     for x in sect_sorted[:18])

# ---- 路数 ----
paths_sorted = sorted(paths, key=lambda x: -x["n"])
max_p = max(x["n"] for x in paths_sorted)
path_bars = "\n".join(bar(x["label"], x["n"], max_p, f'{x["n"]:,} · {pc(x["pct"])}', "b" if x["label"].startswith("剑修") else ("g" if x["label"].startswith(("符", "阵", "体", "佛", "鬼")) else ""))
                     for x in paths_sorted)

# ---- 境界词 ----
realm_sorted = sorted(S["realm_extra"], key=lambda x: -x["n"])
max_r = max(x["n"] for x in realm_sorted)
realm_bars = "\n".join(bar(x["w"], x["n"], max_r, f'{x["n"]:,}', "") for x in realm_sorted[:20])
mid_realm = ["炼虚", "合体", "大乘", "金仙", "大罗金仙", "真仙", "仙王", "仙君"]
mid_line = "、".join(f"{w} {realm.get(w, 0)}" for w in mid_realm)
low_realm = ["炼气", "练气", "筑基", "金丹", "元婴", "化神"]
low_sum = sum(realm.get(w, 0) for w in ("炼气", "练气", "筑基", "金丹", "元婴", "化神"))
low_line = "、".join(f"{w} {realm.get(w, 0)}" for w in low_realm)

# ---- 标题词 ----
tw = [x for x in S["title_words"] if x["n"] >= 100]
tw_chips = chips(tw, big=300)

# ---- 公式表 ----
formulas = [
    ("T1", "废柴穿越 · 系统流", "现代人穿成五灵根废柴／外门杂役 → 被退婚、被踩 → 绑定系统 → 宗门大比打脸 → 秘境夺宝 → 飞升",
     "1.5 你的开局身份 · 7.1 系统 · 3.4 宗门大比"),
    ("T2", "杂役凡人 · 苟道流", "无灵根凡人入宗 → 扫地、被欺 → 坠崖得残魂／灵田 → 藏拙发育 → 一鸣惊人",
     "1.3 灵根 · 3.1 宗门是公司 · 7.6 无金手指"),
    ("T3", "直播 / 模拟器 / 聊天群 · 新外挂", "觉醒直播修仙系统／模拟器／万界聊天群 → 观众打赏／每日模拟 → 别人苦修他开挂 → 掉马甲",
     "7.1 系统 · 7.5 模拟器、聊天群与直播"),
    ("T4", "女频团宠 · 小师妹", "穿成炮灰／被捡回宗门 → 师兄师姐师尊全宠 → 奶团、福星、团宠 → 反派来犯被全宗团灭",
     "8.5 女频修仙 · 8.6 萌宝与团宠 · 8.1 师尊、师姐与师妹"),
    ("T5", "女频穿书 · 炮灰自救", "穿进修仙小说 → 知道剧情与死法 → 抱大腿或抢机缘 → 原女主翻车 → 改写命运",
     "1.2 怎么到修仙界 · 8.4 反派图鉴 · 8.5 女频修仙"),
    ("T6", "师尊师徒 · 护短流", "拜师／收徒 → 徒弟个个是大佬（或师尊是隐藏大佬）→ 师门日常互坑 → 一句「且看为师」打回去",
     "3.2 拜师 · 8.1 师尊、师姐与师妹"),
    ("T7", "修仙归来 · 都市隐藏大佬", "修仙千年归来 → 家人被欺／女儿被欺 → 隐藏身份当司机、当同学 → 一巴掌拍碎反派 → 豪门跪服",
     "9.2 修仙归来 · 9.1 都市修仙与灵气复苏"),
    ("T8", "都市灵气复苏 · 全球修仙", "蓝星灵气复苏／武考来临 → 全球进入修仙时代 → 官方组织、宗门抢人 → 我靠系统／传承抢先一步",
     "9.1 都市修仙与灵气复苏 · 9.3 修仙界的凡人 · 9.5 双界往返"),
    ("T9", "末世废土 · 赛博修仙", "末世／废土／星际 → 异能、丧尸、机甲横行 → 我拿修仙功法当外挂 → 建基地、护人心",
     "6.4 妖兽、魔修与天灾 · 9.1 都市修仙与灵气复苏"),
    ("T10", "剑修丹修 · 手艺流", "剑宗弟子／丹房杂役 → 本命飞剑、丹炉、符笔 → 以一门手艺入道 → 别人拼境界我拼专业",
     "5.1 炼丹 · 5.3 炼器与法宝 · 5.4 符箓与阵法 · 5.5 修行路数"),
    ("T11", "重生复仇 · 道侣背刺", "前世被师尊、师兄或道侣所害 → 重生回关键日 → 先知先觉 → 退婚、断亲、抢机缘 → 杀伐果断",
     "7.3 重生与先知 · 6.6 渡劫、陨落与重生 · 8.2 道侣与双修"),
    ("T12", "空间种田 · 修仙家族", "得到灵田／随身空间 → 种灵草、催熟灵药 → 灵植师、丹师 → 养家族、养宗门 → 一人养出一界",
     "7.4 空间与种田 · 4.5 灵田、灵植与灵兽 · 8.3 家族与血脉"),
    ("T13", "洪荒神话 · 借壳流", "穿到洪荒／封神／西游 → 认准哪条大腿（石矶、通天、大圣）→ 抢气运、改命数 → 圣人之下我无敌",
     "9.4 诸天万界 · 10.3 因果、气运与天道"),
]
formula_tab = table(["编号", "类型", "一句公式", "对应《修仙指南》哪几节"], formulas)

# ---- 口径表 ----
method_tab = table(["项", "说明"], [
    ("数据源", "manju.db · detail 表 765,325 行（含 name / intro / tags / episode_cnt / first_visible_time），左连接 work（genre、trope、publish_date）与 hongguo_series_meta（旧播放量）；只读连接，不写原库"),
    ("召回规则", "name / intro / tags 任一含「修仙」→ 23,803 部（占全库 3.11%）。另有宽口径（再加 修真、仙侠、飞升、渡劫、灵根、仙尊、剑修 等 35 个硬词）可召回 59,260 部，本版未纳入，留待下一版做敏感性对照"),
    ("分类方式", "主类：标签命中或关键词命中，按 M1→M9→M10 优先级一条只归一类；来路 / 金手指 / 开局身份 / 修行路数 / 境界词为多标签，一条可中多个，故合计可 >100%"),
    ("播放量", f"openhongguo v0.4.2（ohg.exe）PC.fetch 逐部拉取：2026-12-25 {M['fetch_start'][11:16]}–{M['fetch_end'][11:16]} 刷新 {n_play:,} 部（覆盖 {cov_pct:.1f}%、合计 {fy(P['sum'])}）。另 {n_err:,} 部（{pc(n_err / n_tot * 100)}）ohg 返回「no data in response」——即该 sid 已从红果下架、平台不再返回，不等于剧不存在：红果只是发行平台之一，这些剧多在其它平台仍可找到（尤其早期的穿越修仙与传统修仙短剧）。它们照常保留在 23,803 部的部数、主类、标签等一切计数里，只有播放量不计入；其中 {err['with_old']:,} 部在旧快照留过值（合计 {fy(err['old_sum'])}、中位 {fi(err['old_median'])}），仅作下架前参考，不补估、不顶替。字段：play_count（主）/ heat / follow_count；结果另存本项目，不写原库"),
    ("旧值对账", f"库内 17,398 部有旧快照：12-25 01:xx 那批 {old.get('12-25', {}).get('n', 0):,} 部与今日几乎一致（合计 {old.get('12-25', {}).get('growth_pct', 0):+.1f}%，中位变化 0%）；10-24 那批 {old.get('10-24', {}).get('n', 0):,} 部中 {old.get('10-24', {}).get('down_n', 0):,} 部低于旧值（其中约四成不足旧值一半）、{old.get('10-24', {}).get('up_n', 0):,} 部高于旧值，合计 {old.get('10-24', {}).get('growth_pct', 0):+.1f}%——旧批次疑有重复计数或口径变化，不作增长基线；本报告一律用 12-25 新快照"),
    ("已知偏差", f"①「修仙」召回会混入少量非修仙（如末世囤物资剧因简介出现「修仙」入）；②主类为规则分类，抽检每类 10 条约 8 成准确，M1 神话类误伤最多（「封神」「天庭」等词被泛用）；③带「第 N 季 / 合集」标记的 {M['season_n']:,} 条未做系列去重（同一系列第 8 季也能单独上榜）；④2026 年入库占 {y26 / n_tot * 100:.0f}%，是库的入库节奏，不代表年度产量；⑤播放量是单日快照（{M['fetch_end'][5:16]}），次日会变，且 ohg 的 heat 与官网 hot_score 口径不同；⑥中位播放只有 {fi(P['median'])}，{low_p:.0f}% 的剧不到 10 万播放，均值被头部 420 部千万级拉高；⑦已下架的 {n_err:,} 部不计入播放量（但仍保留在部数与标签统计中），这批剧偏老、集数偏短（中位 {err['ep_median']:.0f} 集），全盘播放均值 / 中位可能略低估老剧；⑧播放量只统计红果一个平台，已下架或未在红果上架的剧在其它平台的播放未纳入"),
    ("交付文件", "修仙短剧_明细.csv（23,803 条，含主类与多标签列）· 修仙短剧_按主类统计.csv · 修仙短剧_多标签词频.csv · 修仙短剧_播放量_2026-12-25.json（快照）· 本报告；脚本 extract_xiuxian.py / fetch_play_counts.py / xiuxian_rules.py / analyze_stats.py / build_report_html.py"),
])

# ---- 结论里的动态数 ----
ov = orig["穿越（含魂穿/身穿/穿成）"]
on = orig["原住民（无穿/重/穿书/归来标记）"]
og = orig["修仙归来 / 重返人间"]
oc = orig["穿书 / 穿剧 / 穿游戏"]
orst = orig["重生 / 转世"]
boost_n = n_tot - on["n"]
eff_o = round(og["play_share"] / og["pct"], 2)
sysw = gf["系统"]
lz = gf["传承 / 血脉 / 体质"]
xz = gf["先知 / 剧本"]
no_sys = sysv["without"]
zhendao = next(x for x in S["paths"] if x["label"].startswith("阵道"))
fudao = next(x for x in S["paths"] if x["label"].startswith("符道"))
foxiu = next(x for x in S["paths"] if x["label"].startswith("佛修"))
guixiu = next(x for x in S["paths"] if x["label"].startswith("鬼修"))
tiziu = next(x for x in S["paths"] if x["label"].startswith("体修"))
zhishi = {x["w"]: x["n"] for x in S["path_titles"]}
first_cls = max(CL, key=lambda x: x["n"])
low_p = P["lt_1e5"] / n_play * 100
err = S["err_detail"]
off_p6 = sum(err['by_prefix'].get(k, 0) for k in ('758', '759', '760', '761', '762', '763'))
off_cross_n = err['cross_n']
off_tab = table(
    ["维度", f"已下架 · {err['n']:,} 部", f"在架 · {n_play:,} 部"],
    [
        ("占 23,803 部", f"{err['n'] / n_tot * 100:.1f}%", f"{cov_pct:.1f}%"),
        ("集数中位 / 平均", f"{err['ep_median']:.0f} / {err['ep_mean']:.1f}", f"{err['ok_ep_median']:.0f} / {err['ok_ep_mean']:.1f}"),
        ("2026-05-31 前上线", f"{err['early_2026_pct']:.1f}%", "—"),
        ("主类 M10 传统修仙", f"{err['by_class_pct'].get('M10', 0):.1f}%", f"{err['ok_by_class_pct'].get('M10', 0):.1f}%"),
        ("主类 M6 系统流", f"{err['by_class_pct'].get('M6', 0):.1f}%", f"{err['ok_by_class_pct'].get('M6', 0):.1f}%"),
        ("主类 M4 穿书 · 快穿", f"{err['by_class_pct'].get('M4', 0):.1f}%", f"{err['ok_by_class_pct'].get('M4', 0):.1f}%"),
        ("来路：穿越系（多标签）", f"{err['cross_pct']:.1f}%", f"{err['ok_cross_pct']:.1f}%"),
        ("来路：无穿越 / 重生 / 归来标记", f"{err['native_pct']:.1f}%", f"{err['ok_native_pct']:.1f}%"),
        ("标签含「系统」", f"{err['tag_compare']['系统']['off']:.1f}%", f"{err['tag_compare']['系统']['ok']:.1f}%"),
        ("标签含「修仙问道」", f"{err['tag_compare']['修仙问道']['off']:.1f}%", f"{err['tag_compare']['修仙问道']['ok']:.1f}%"),
        ("旧快照（10-24）残留播放量", f"{err['with_old']:,} 部（{err['with_old'] / err['n'] * 100:.1f}%）· 合计 {fy(err['old_sum'])} · 中位 {fi(err['old_median'])}", "以 12-25 新快照为准"),
    ],
)
off_top = "、".join(f"《{x['name']}》{fy(x['old'])}" for x in err["old_top"][:3])

html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>修仙短剧类型学 · 2.38 万部修仙短剧读后报告</title>
<style>
:root{{--paper:#f6f0e4;--paper2:#fffaf0;--ink:#211f1a;--ink2:#4a453b;--ink3:#7c7566;--red:#a8412c;--blue:#2f5d62;--line:#d9cdb8;--gold:#b3893c}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--paper);color:var(--ink);font-family:"Noto Serif SC","Songti SC","SimSun",serif;line-height:1.8}}
.wrap{{max-width:1040px;margin:0 auto;padding:36px 28px 80px}}
.kicker{{font-family:"Noto Sans SC",sans-serif;font-size:11px;letter-spacing:.22em;color:var(--red);margin:0 0 6px}}
h1{{font-size:32px;margin:0 0 5px;letter-spacing:.06em}}
.dek{{font-size:14.5px;color:var(--ink3);margin:0 0 4px}}
.small{{font-size:12.5px;color:var(--ink3)}}
h2{{font-size:19px;margin:34px 0 12px;padding-bottom:6px;border-bottom:2px solid var(--ink);letter-spacing:.05em;display:flex;align-items:baseline;gap:10px}}
h2 .en{{font-family:"Noto Sans SC",sans-serif;font-size:11px;color:var(--ink3);letter-spacing:.12em;font-weight:400}}
h3{{font-size:15px;margin:20px 0 8px;color:var(--ink2);letter-spacing:.04em}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:16px 0}}
.card{{background:var(--paper2);border:1px solid var(--line);padding:12px 14px}}
.card b{{display:block;font-size:24px;color:var(--red);font-family:"Noto Sans SC",sans-serif;line-height:1.3}}
.card span{{font-size:12.5px;color:var(--ink3)}}
.box{{background:var(--paper2);border:1px solid var(--line);border-left:3px solid var(--red);padding:14px 18px;margin:14px 0;font-size:14px}}
.box.blue{{border-left-color:var(--blue)}}
.box p{{margin:0 0 6px}}
.box p:last-child{{margin:0}}
table{{width:100%;border-collapse:collapse;font-size:13.5px;margin:10px 0 16px;background:var(--paper2)}}
th,td{{border:1px solid var(--line);padding:7px 9px;vertical-align:top;text-align:left}}
th{{background:#efe5cf;font-family:"Noto Sans SC",sans-serif;font-weight:500}}
td.n,th.n{{text-align:right;white-space:nowrap;font-family:"Noto Sans SC",sans-serif}}
.bar{{display:flex;align-items:center;gap:8px;margin:5px 0;font-size:13px}}
.bar .lb{{width:218px;flex:none;color:var(--ink2)}}
.bar .tk{{flex:1;height:16px;background:#ece2cc;position:relative}}
.bar .tk i{{display:block;height:100%;background:var(--red)}}
.bar .tk i.b{{background:var(--blue)}}
.bar .tk i.g{{background:var(--gold)}}
.bar .vv{{width:120px;flex:none;text-align:right;font-family:"Noto Sans SC",sans-serif;font-size:12px;color:var(--ink3)}}
.chips{{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 14px}}
.chip{{background:var(--paper2);border:1px solid var(--line);padding:2px 9px;font-size:12.5px;color:var(--ink2);border-radius:2px}}
.chip b{{color:var(--red);font-family:"Noto Sans SC",sans-serif;margin-left:4px;font-size:11.5px}}
.chip.big{{font-size:15px;border-color:#b9a888}}
.two{{display:grid;grid-template-columns:1fr 1fr;gap:24px}}
@media(max-width:760px){{.two{{grid-template-columns:1fr}}.bar .lb{{width:130px}}}}
.muted{{color:var(--ink3);font-size:12.5px}}
footer{{margin-top:40px;padding-top:12px;border-top:1px solid var(--line);font-size:12px;color:var(--ink3);display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px}}
.timeline{{display:flex;gap:2px;margin:8px 0 14px;height:22px}}
.timeline i{{display:block;height:100%}}
.lg{{font-size:12px;color:var(--ink3);display:flex;gap:16px;flex-wrap:wrap}}
.lg s{{display:inline-block;width:10px;height:10px;margin-right:5px;text-decoration:none}}
</style>
</head>
<body>
<div class="wrap">

<p class="kicker">XIUXIAN-GUIDE × MANJU.DB · 数据读后报告</p>
<h1>修仙短剧类型学</h1>
<p class="dek">把红果短剧库里 76.5 万部过一遍：2.38 万部与「修仙」有关——它们到底在卖什么？</p>
<p class="small">数据源：<code>D:\\DeepSeek\\AI漫剧数据库\\data\\manju.db</code>（detail 表 765,325 行，2026-12-25 只读）；播放量：openhongguo 于 2026-12-25 {M['fetch_start'][11:16]}–{M['fetch_end'][11:16]} 逐部刷新（在架 {n_play:,} / {n_tot:,}，另 {n_err:,} 部已从红果下架、平台不再返回）；以下统计为关键词 + 标签规则分类，非平台官方分类；各条形图均按数值从高到低排列。</p>

<div class="cards">
  <div class="card"><b>{fi(M['lib_total'])}</b><span>全库 detail 条数</span></div>
  <div class="card"><b>{n_tot:,}</b><span>修仙相关（召回 {pc(M['recall_pct'])}）</span></div>
  <div class="card"><b>{y26 / n_tot * 100:.1f}%</b><span>为 2026 年入库</span></div>
  <div class="card"><b>{M['ep_median']:.0f} / {M['ep_mean']:.1f}</b><span>中位 / 平均集数</span></div>
  <div class="card"><b>{M['intro_len_avg']:.0f} 字</b><span>平均简介长度</span></div>
  <div class="card"><b>{fy(P['sum'])}</b><span>总播放（12-25 快照）</span></div>
</div>

<div class="box">
  <p><b>一句话结论：</b>红果的「修仙」不是一种修炼方法，而是<b>一部电梯</b>——起点几乎钉在最低一格（废柴、凡人、杂役、小师妹），终点钉在最高一格（仙帝、飞升、长生）。电梯门怎么开——<b>穿越（{pc(ov['pct'])}）、系统（{pc(sysw['pct'])} 的标签命中率）、重生（{pc(orst['pct'])}）</b>——决定了它是哪一类；而电梯里的每一层长什么样（<b>宗门 {pc(fc['sect']['pct'])}、灵根 {pc(fc['gen']['pct'])}、秘境 {pc(fc['mijing']['pct'])}</b>），是所有类别共享的公共设施。短剧不写电梯的每一级台阶，只写按钮——这就是这本书要补的那段。</p>
</div>

<h2>一、十类主类：谁在撑起盘子 <span class="en">TEN CLASSES</span></h2>
<p class="muted">按「世界设定 / 卖点」给每条打一个主类（优先级 M1→M9 → 默认 M10，一条只归一类；区间与类别见文末口径）。</p>

{cls_bars}

<div class="box blue">
  <p><b>最反直觉的四组数：</b>① 第一大类是<b>系统流 M6</b>（{m6['n']:,} 部，{pc(m6['pct'])}），以 {m6['n'] - m10['n']} 部险胜「什么标签都没命中」的传统修仙界 M10（{m10['n']:,} 部，{pc(m10['pct'])}）——<b>外挂已经比不写外挂更主流</b>；② 效率最高的大类是<b>都市·灵气复苏 M3</b>：{pc(m3['pct'])} 的部数拿走 <b>{pc(m3['play_share'])}</b> 的播放（{eff['M3']} 倍），均值 {fy(m3['play_mean'])} 排十类第 2；而系统流 M6 的 {pc(m6['pct'])} 部数只换回 {pc(m6['play_share'])} 播放（{eff['M6']} 倍）——<b>系统是标配，不是卖点</b>；③ 女频（团宠 / 师徒 / 师妹）M5 {m5['n']:,} 部（{pc(m5['pct'])}）→ {pc(m5['play_share'])} 播放（{eff['M5']} 倍），均值 {fy(m5['play_mean'])} 排第 {m5_mean_rank}；④ 神话·洪荒 M1 只有 {m1['n']:,} 部（{pc(m1['pct'])}）是最小类，均值 {fy(m1['play_mean'])} 却排第 {mean_rank.index(m1) + 1}（样本小，被《{m1['top'][0]['name'] if m1['top'] else '—'}》这类头部撑起）；空间·种田 M7 均值 {fy(m7['play_mean'])} 全类最低（{eff['M7']} 倍）。</p>
</div>

{timeline}

<h2>二、播放量：钱堆在哪一类 <span class="en">PLAYS · {fy(P['sum'])}</span></h2>
<p class="muted">{n_play:,} 部在架有播放量（覆盖 {cov_pct:.1f}%；另 {n_err:,} 部已从红果下架、平台不再返回，播放量不计入，但保留在部数与标签统计中）。单日快照，随平台变化。</p>

<div class="cards">
  <div class="card"><b>{fy(P['sum'])}</b><span>播放合计</span></div>
  <div class="card"><b>{fy(P['mean'])}</b><span>单部平均</span></div>
  <div class="card"><b>{fi(P['median'])}</b><span>单部中位</span></div>
  <div class="card"><b>{P['ge_1e7']:,}</b><span>≥ 1,000 万播放</span></div>
  <div class="card"><b>{P['ge_1e8']:,}</b><span>≥ 1 亿播放</span></div>
</div>

<div class="box">
  <p><b>短剧是彩票，但中奖面比想象中宽：</b>前 10 部拿走全盘 <b>{C['10']}%</b>，前 50 部 {C['50']}%，前 100 部 <b>{C['100']}%</b>，前 500 部 {C['500']}%，前 1% 的剧（{max(1, int(n_play * 0.01)):,} 部）占 {C['top1pct']}%。而中位只有 <b>{fi(P['median'])}</b> 播放——一半的修仙短剧不到一千次播放；<b>{low_p:.0f}% 的剧不到 10 万播放</b>（{P['lt_1e5']:,} / {n_play:,}），均值 {fy(P['mean'])} 全靠头部 420 部「千万级」（≥ 1,000 万）拉起来。最高一部是《{topttitle['name']}》（{fy(topttitle['play'])} 播放，{topttitle['ep']} 集）。</p>
</div>

<h3>十类主类 × 播放量</h3>
{cls_table}

<h3>播放份额（按主类）</h3>
{cls_play_bars}

<div class="box blue">
  <p><b>读出来的三件事：</b>① <b>都市·灵气复苏 M3 是效率之王</b>：{pc(m3['pct'])} 的部数拿走 {pc(m3['play_share'])} 的播放（{eff['M3']} 倍），均值 {fy(m3['play_mean'])} 排十类第 2——「现代背景 + 修仙」是 2026 年最能打的组合，《家有佳人不对劲，她也来自异乡》（{fy(m3['top'][0]['play']) if m3['top'] else '—'}）就长在这里；② <b>系统流是体量最大、但不赚的</b>：{m6['n']:,} 部只换回 {pc(m6['play_share'])} 的播放（{eff['M6']} 倍），均值 {fy(m6['play_mean'])} 低于全盘平均 {fy(P['mean'])}——系统是标配，不是卖点；③ <b>单部均值最高的是 {cls_mean_max['name']}（{fy(cls_mean_max['play_mean'])}，排第 {mean_rank.index(cls_mean_max) + 1}），最低的是 {cls_mean_min['name']}（{fy(cls_mean_min['play_mean'])}）</b>；女频 M5 均值 {fy(m5['play_mean'])} 排第 {m5_mean_rank}、份额 {pc(m5['play_share'])} 高于部数份额 {pc(m5['pct'])}——稳，但不算爆。</p>
</div>

<h3>集数与播放：100 集是分水岭</h3>
{ep_tab}
<p class="muted">50 集以内占了近一半部数，中位播放只有约 {fi(S['ep_buckets'][0]['play_median'])}；跨过 100 集，中位播放跳到 {fi(S['ep_buckets'][2]['play_median'])}；400 集以上不过 {S['ep_buckets'][4]['n'] + S['ep_buckets'][5]['n']} 部，中位 {fi(S['ep_buckets'][5]['play_median'])}。集数就是投流者的信心投票。</p>

<h3>播放量 TOP 20</h3>
{top20_tab}

<h3>观看数量是怎么更新的：一次对账</h3>
<div class="box">
  <p><b>逐部刷新：</b>23,803 部全部走 openhongguo 的 <code>PC.fetch</code>（<code>play_count</code> / <code>heat</code> / <code>follow_count</code>），{M['fetch_start'][5:16]}–{M['fetch_end'][11:16]} 完成，在架可读 {n_play:,} 部（{cov_pct:.1f}%）；其余 <b>{n_err:,} 部（{n_err / n_tot * 100:.1f}%）ohg 返回「no data in response」＝该 sid 已从红果下架</b>——平台不再返回，不补估、不写回原库，但也<b>不从统计里删掉</b>。结果存 <code>修仙短剧_播放量_2026-12-25.json</code>。</p>
  <p><b>和库里旧值对账：</b>2026-12-25 01:xx 那批（{old.get('12-25', {}).get('n', 0):,} 部）与今天几乎一致（合计 {old.get('12-25', {}).get('growth_pct', 0):+.1f}%，中位变化 0%）；2026-10-24 那批（{old.get('10-24', {}).get('n', 0):,} 部）中，{old.get('10-24', {}).get('down_n', 0):,} 部低于旧值、{old.get('10-24', {}).get('up_n', 0):,} 部高于旧值，合计 {old.get('10-24', {}).get('growth_pct', 0):+.1f}%——旧批次疑有重复计数或口径变化，<b>不能拿旧值当增长基线</b>；本报告所有播放量统一采用 12-25 新快照。</p>
  <p><b>补齐缺口：</b>库里原本没有播放量记录的 <b>{miss['n']:,} 部</b>（其中 {miss['recent_oct']:,} 部是 2026 年 10 月后上线的新剧），本次补到 {miss['fetched']:,} 部、合计 <b>{fy(miss['sum'])}</b>（占全盘 {miss['sum'] / P['sum'] * 100:.1f}%），最高一部是《{miss['top'][0]['name'] if miss['top'] else '—'}》（{fy(miss['top'][0]['play']) if miss['top'] else '—'}）。<b>旧库的播放榜如果不刷新，会整段漏掉今年最后两个月的新头部</b>——TOP 20 里有 {sum(1 for x in top20 if not x.get('had_old'))} 部来自这批「库里原本没有播放量」的新剧。</p>
</div>

<h3>那 {err['n']:,} 部「已下架」的剧：访问不到 ≠ 不存在</h3>
<p class="muted">红果只是发行平台之一：同一部短剧下架后，还可能在其它平台上架、被搬运、被合集收录。所以下架只影响「播放量」这一列，不影响「它存在过、它是什么类型」。</p>
{off_tab}
<div class="box blue">
  <p><b>下架群里多的是「老、短、传统修仙」：</b>这 {err['n']:,} 部集中在 758–763 号段（{off_p6:,} 部，{off_p6 / err['n'] * 100:.1f}%），{err['early_2026_pct']:.1f}% 在 2026 年 5 月底前上线，集数中位只有 {err['ep_median']:.0f} 集（在架剧 {err['ok_ep_median']:.0f} 集）——是红果早期上架的短集修仙剧。10-24 旧快照里还有 {err['with_old']:,} 部（{err['with_old'] / err['n'] * 100:.1f}%）留着播放量，合计 {fy(err['old_sum'])}、中位 {fi(err['old_median'])}，其中 {err['old_ge_1e6']} 部超过百万，最高 {off_top}——<b>它们曾上架、曾有量，后来被平台清退</b>。</p>
  <p><b>题材上：</b>主类以 M10 传统修仙（{err['by_class_pct'].get('M10', 0):.1f}%，在架剧 {err['ok_by_class_pct'].get('M10', 0):.1f}%）和「无穿越 / 重生 / 归来标记」的原住民（{err['native_pct']:.1f}%）为主；穿越系下架 {off_cross_n} 部（{err['cross_pct']:.1f}%）绝对数不少，但占比低于在架剧（{err['ok_cross_pct']:.1f}%），系统（{err['tag_compare']['系统']['off']:.1f}% vs {err['tag_compare']['系统']['ok']:.1f}%）、穿书（{err['by_class_pct'].get('M4', 0):.1f}% vs {err['ok_by_class_pct'].get('M4', 0):.1f}%）也偏低——<b>「下架偏爱穿越修仙」在这批快照上不成立</b>，被清退更多的是早期短集的传统修仙剧（也提醒一点：下架群里的穿越系是被「少算」的一方，全盘穿越占比只会被低估）。</p>
  <p><b>处理口径：</b>播放量均值 / 中位 / 份额只按在架的 {n_play:,} 部算（不补估、不拿旧值顶替）；部数、主类、来路、金手指、身份、路数、境界词、标题词等一切计数与占比仍按 <b>{n_tot:,} 部</b>算——标题里的「2.38 万部」就是这 2.38 万部。跨平台口径（其它平台的播放量）留待下一版。</p>
</div>

<h2>三、谁在修仙：来路 <span class="en">ORIGIN · 多标签</span></h2>
<p class="muted">按全部 23,803 部计（含已下架的 {err['n']:,} 部）；一条可命中多个标签（例如「穿越 + 穿书」），合计可大于 100%。</p>
{origin_bars}
<div class="box blue">
  <p><b>穿越是水，不是类型。</b>{pc(ov['pct'])} 的修仙短剧带「穿越 / 魂穿 / 身穿 / 穿成」字样（{ov['n']:,} 部），拿走 {pc(ov['play_share'])} 的播放；原住民（无穿、无重、无穿书、无归来标记）也有 {pc(on['pct'])}（{on['n']:,} 部），占 {pc(on['play_share'])} 的播放、均值 {fy(on['play_mean'])}——<b>不穿越也能活，穿越并不自带溢价</b>。</p>
  <p>真正有溢价的是<b>修仙归来</b>：{og['n']:,} 部（{pc(og['pct'])}）拿走 {pc(og['play_share'])} 的播放、均值 {fy(og['play_mean'])}、中位 {fi(og['play_median'])}——都是四类里最高，《仙缘劫起：十年归尘》《仙界归来家人竟护了我十年肉身》是它的头牌；<b>穿书 / 穿游戏</b> {oc['n']:,} 部（{pc(oc['pct'])}）→ {pc(oc['play_share'])} 播放，是女频与「炮灰自救」的入口；<b>重生</b> {orst['n']:,} 部（{pc(orst['pct'])}）→ 只 {pc(orst['play_share'])} 的播放，是复仇剧的发动机，不是爆款制造机。</p>
</div>

<h2>四、外挂：金手指词频 <span class="en">CHEATS · 多标签</span></h2>
{gold_bars}
<div class="box">
  <p><b>系统是默认配置，不是溢价：</b>「系统」命中 {sysw['n']:,} 部（{pc(sysw['pct'])}）——每三部修仙短剧就有一部开口「叮」。带系统的剧拿走 {pc(sysw['play_share'])} 的播放、中位 {fi(sysw['play_median'])}；不带系统的是 {no_sys['n']:,} 部、{pc(no_sys['play_share'])} 播放、中位 {fi(no_sys['play_median'])}、均值 {fy(no_sys['play_mean'])}——<b>带与不带几乎一模一样</b>：系统已经变成了标配。没系统的那六成半，靠「{lz['label']}」（{lz['n']:,} 部，{pc(lz['pct'])}）和「{xz['label']}」（{xz['n']:,} 部，{pc(xz['pct'])}）顶上。</p>
  <p>书里 7.5 单列的「新外挂」在数据里都还很小：直播 {gf['直播']['n']} 部、签到 {gf['签到']['n']} 部、抽奖 / 抽卡 {gf['抽奖 / 抽卡']['n']} 部、模拟器 {gf['模拟器']['n']} 部、商城 {gf['商城']['n']} 部、聊天群 {gf['聊天群 / 群聊']['n']} 部——<b>它们是被写出来的新花样，还没变成红海</b>；其中抽奖 / 抽卡（中位 {fi(gf['抽奖 / 抽卡']['play_median'])}）与模拟器（中位 {fi(gf['模拟器']['play_median'])}）的中位播放反而高。空间 / 灵田 / 灵泉 {gf['空间 / 灵田 / 灵泉']['n']:,} 部（中位 {fi(gf['空间 / 灵田 / 灵泉']['play_median'])}）、随身老爷爷 / 残魂 / 戒指 {gf['随身老爷爷 / 残魂 / 戒指']['n']:,} 部，是老派外挂的最后阵地。</p>
</div>

<h2>五、起手身份：从哪一格开始爬 <span class="en">STARTING POSITION · 多标签</span></h2>
{ident_bars}
<div class="box blue">
  <p><b>低开是默认写法，高开是变奏。</b>带低开身份（废柴 / 凡人 / 杂役 / 外门 / 散修 / 弃子 / 赘婿）的 {sp_['low']['n']:,} 部（{pc(sp_['low']['pct'])}），拿走 {pc(sp_['low']['play_share'])} 的播放、中位 {fi(sp_['low']['play_median'])}；带高开身份（仙尊 / 仙帝 / 魔尊 / 老祖 / 掌门 / 女帝）的 {sp_['high']['n']:,} 部（{pc(sp_['high']['pct'])}），{pc(sp_['high']['play_share'])} 播放、中位 {fi(sp_['high']['play_median'])}；两者都带的 {sp_['both']['n']:,} 部——那就是「满级大佬装菜鸟」。<b>低开数量最多（{sp_['low']['pct'] / sp_['high']['pct']:.1f} 倍于高开），但换算成播放并不占优</b>。</p>
  <p><b>真正的「中位爆款机」是女频向身份：</b>公主 / 千金 中位 {fi(ident_map.get('公主 / 千金', 0) and next(x['play_median'] for x in ident_l if x['label'] == '公主 / 千金'))}、反派 / 炮灰 / 女配 {fi(next(x['play_median'] for x in ident_l if x['label'] == '反派 / 炮灰 / 女配'))}（{ident_map['反派 / 炮灰 / 女配']:,} 部）、女帝 {fi(next(x['play_median'] for x in ident_l if x['label'] == '女帝'))}、小师妹 {fi(next(x['play_median'] for x in ident_l if x['label'] == '小师妹 / 师妹'))}——都是全盘中位 {fi(P['median'])} 的 2–5 倍；而<b>废柴 {fi(next(x['play_median'] for x in ident_l if x['label'] == '废柴 / 废灵根'))}、凡人 {fi(next(x['play_median'] for x in ident_l if x['label'] == '凡人 / 无灵根'))}、杂役 {fi(next(x['play_median'] for x in ident_l if x['label'] == '杂役 / 扫地'))}、仙尊 {fi(next(x['play_median'] for x in ident_l if x['label'] == '仙尊 / 仙帝 / 仙王'))}</b>全部贴着中位线。<b>写修仙，男人看起手有多低；写女频，观众看身份有多具体。</b></p>
</div>

<h2>六、宗门解剖：修仙界的社会结构 <span class="en">SECT ANATOMY</span></h2>
<p class="muted">简介 + 片名 + 标签中出现的词频（占 23,803 部的比例）：</p>
{sect_bars}
<div class="box">
  <p><b>倒金字塔：</b>杂役 {sect_map['杂役']:,} → 外门 {sect_map['外门']:,} → 内门 {sect_map['内门']:,} → 真传 {sect_map['真传']:,}。<b>越低的位置被写得越多，每往上一格数量接近腰斩</b>——观众要看的不是「真传弟子怎么修炼」，是「扫地的人怎么被看见」。</p>
  <p><b>短剧不写的那一页：</b>「贡献点」只出现 {sect_map['贡献点']:,} 次、「任务堂」{sect_map['任务堂']:,} 次、「坊市」{sect_map['坊市']:,} 次、「洞府」{sect_map['洞府']:,} 次、「拍卖」{sect_map['拍卖']:,} 次。「仙界」{sect_map['仙界']:,} 次高居第一——<b>所有人都在喊顶层，没人写中间的日常</b>。3.3 宗门日常、4.3 坊市拍卖、4.2 洞府灵脉，正是留给这本书的空位。</p>
</div>

<h2>七、修行路数：剑、丹、器、符、阵、兽 <span class="en">PATHS · 多标签</span></h2>
{path_bars}
<div class="box blue">
  <p><b>剑修一家独大：</b>{paths[0]['label']} {paths[0]['n']:,} 部（{pc(paths[0]['pct'])}）——每八个修仙故事就有一个在写剑；丹道 {next(x['n'] for x in paths if x['label'].startswith('丹道')):,} 是第二通用语言，器道 {next(x['n'] for x in paths if x['label'].startswith('器道')):,}、魔修 {next(x['n'] for x in paths if x['label'].startswith('魔修')):,}、御兽 {next(x['n'] for x in paths if x['label'].startswith('御兽')):,} 紧随其后。</p>
  <p><b>「阵」是打架手段，不是职业：</b>阵道命中 {zhendao['n']:,} 部，但「阵师」只 {zhishi.get('阵师', 0)} 部、「阵法师」{zhishi.get('阵法师', 0)} 部；符道 {fudao['n']:,} 部、「符师」{zhishi.get('符师', 0)} 部、「符修」{zhishi.get('符修', 0)} 部；体修 {tiziu['n']:,} 部、「体修」二字出现在 {zhishi.get('体修', 0)} 部；佛修 {foxiu['n']:,} 部（「佛修」{zhishi.get('佛修', 0)} 部）、鬼修 {guixiu['n']:,} 部。书里 5.4、5.5 把符箓、阵法、体修、佛修、鬼修单列，在这份数据里就是「稀缺职业清单」。</p>
  <p><b>而且冷门手艺的中位播放更高：</b>符道 {fi(fudao['play_median'])}、医 {fi(next(x['play_median'] for x in paths if x['label'].startswith('医')))}、体修 {fi(tiziu['play_median'])}、器道 {fi(next(x['play_median'] for x in paths if x['label'].startswith('器道')))}、御兽 {fi(next(x['play_median'] for x in paths if x['label'].startswith('御兽')))}，全部高于剑修的 {fi(paths[0]['play_median'])}——不拥挤，但点开的人不少（样本小、且是单日快照，只作参考）。</p>
</div>

<h2>八、境界词频：喊顶不喊底 <span class="en">REALMS</span></h2>
{realm_bars}
<div class="box">
  <p><b>唯一的底层词是「灵根」：</b>{realm['灵根']:,} 次（{realm['灵根'] / n_tot * 100:.1f}%），是修仙世界真正的入场券；<b>被喊得最多的是顶端的字</b>：飞升 {realm['飞升']:,}、长生 {realm['长生']:,}、仙尊 {realm['仙尊']:,}、仙帝 {realm['仙帝']:,}、天道 {realm['天道']:,}、大道 {realm['大道']:,}。</p>
  <p><b>中段阶梯几乎没人写：</b>{mid_line}——全部加起来还不到「飞升」的一半；而低段 {low_line} 合计 {low_sum:,} 次，是短剧最爱喊的战斗段位。<b>炼虚 30 次、合体 61 次</b>，在 2.38 万部里近乎哑火：短剧的进度条是「炼气 → 筑基 → 金丹 → 元婴 → 化神 → 飞升」，中间那段细的，正是 2.1 境界表要替读者补上的。</p>
</div>

<h2>九、标题里喊出来的话 <span class="en">TITLES</span></h2>
<p class="muted">从 23,803 个剧名里数出的高频词（括号为出现次数，n ≥ 100）：</p>
<div class="chips">
{tw_chips}
</div>
<div class="box">
  <p><b>标题的句法：</b>三段拼起来——<b>「我在 / 我靠 / 开局」+ 数字或反差（苟、摆烂、无敌、杂役、废柴、团宠） + 「修仙 / 仙 / 剑 / 丹 / 宗门」</b>。身份钩子主打<b>师妹 {tw_map.get('师妹', 0):,}、师尊 {tw_map.get('师尊', 0):,}、老祖 {tw_map.get('老祖', 0):,}、女帝 {tw_map.get('女帝', 0):,}、反派 {tw_map.get('反派', 0):,}、团宠 {tw_map.get('团宠', 0):,}、炮灰 {tw_map.get('炮灰', 0):,}</b>；姿态钩子是<b>下山 {tw_map.get('下山', 0):,}、归来 {tw_map.get('归来', 0):,}、开局 {tw_map.get('开局', 0):,}、苟 {tw_map.get('苟', 0):,}、逆袭 {tw_map.get('逆袭', 0):,}</b>。带「第 N 季」的标题有 {M['season_n']:,} 条（第一季 {S['season_seq'].get('一', 0)}、第二季 {S['season_seq'].get('二', 0)}、第三季 {S['season_seq'].get('三', 0)}）——系列化是常态。</p>
</div>

<h2>十、十三种可复用剧本公式 <span class="en">FORMULAS</span></h2>
<p class="muted">从十类主类与多标签交叉里归纳出来的 13 个套路骨架，每一条都指向《修仙指南》的一节；节号按第 0.1 版骨架本的目录。</p>
{formula_tab}

<h2>十一、给《修仙指南》的六条结论 <span class="en">TAKEAWAYS</span></h2>
<div class="box">
  <p><b>1. 电梯理论：先写公共设施，再写门。</b>十类主类只是「卖点」的差别，跨类的公共设施覆盖极广：境界词任一 {pc(fc['realm_word']['pct'])}、宗门系 {pc(fc['sect']['pct'])}、灵根 {pc(fc['gen']['pct'])}、秘境 / 禁地 {pc(fc['mijing']['pct'])}、长老 / 掌门 / 宗主 {pc(fc['zhanglao']['pct'])}、大比 / 考核 / 试炼 {pc(fc['dabi']['pct'])}。所以书的骨架按「电梯的每一层」分卷（落地 → 境界 → 宗门 → 资源 → 手艺 → 斗法 → 外挂 → 道友 → 人间 → 大道），比按「流派」分卷更贴数据——0.1 版的目录是对的。</p>
  <p><b>2. 外挂是电梯的发动机：为什么短剧必须有系统。</b>带至少一种「加速器」（穿越 / 重生 / 归来 / 穿书）的 {boost_n:,} 部（{pc(boost_n / n_tot * 100)}）；「系统」{pc(sysw['pct'])}、「穿越」{pc(ov['pct'])}、「重生」{pc(orst['pct'])}、「归来」{pc(og['pct'])}。短剧只有 10–150 集，要把「苦修几百年」压进几分钟，就必须有一个把时间折叠起来的按钮。卷二「境界」与卷七「外挂」应当互为表里：境界表解释「为什么慢」，外挂解释「为什么能快」。</p>
  <p><b>3. 低开是默认写法，高开是变奏，两种都要写。</b>低开身份 {sp_['low']['n']:,} 部（{pc(sp_['low']['pct'])}）、高开身份 {sp_['high']['n']:,} 部（{pc(sp_['high']['pct'])}）、两者都带的 {sp_['both']['n']:,} 部。写低开时起手越具体越好（杂役 {sect_map['杂役']:,}、废柴 {ident_map['废柴 / 废灵根']:,}、凡人 {ident_map['凡人 / 无灵根']:,} 几乎一样多）；写高开时，要给大佬一个「为什么留在低处」的理由（护家人、隐居、带娃）——这就是 9.2 修仙归来存在的理由，也是「归来」换算效率最高（{eff_o} 倍）的原因。</p>
  <p><b>4. 女频不是修仙的附属，是另一条主赛道。</b>M5 女频团宠 {m5['n']:,} 部（{pc(m5['pct'])}）拿走 {pc(m5['play_share'])} 的播放、均值 {fy(m5['play_mean'])}（十类第 {m5_mean_rank}）；更关键的是中位：小师妹 {fi(next(x['play_median'] for x in ident_l if x['label'] == '小师妹 / 师妹'))}、女帝 {fi(next(x['play_median'] for x in ident_l if x['label'] == '女帝'))}、公主 / 千金 {fi(next(x['play_median'] for x in ident_l if x['label'] == '公主 / 千金'))}、反派 / 炮灰 / 女配 {fi(next(x['play_median'] for x in ident_l if x['label'] == '反派 / 炮灰 / 女配'))}，都是全盘中位（{fi(P['median'])}）的 2–5 倍。它的核心不是「变强」，是「被看见」——团宠、小师妹、师尊、师兄师姐。8.5、8.6 两节应独立成章，把「关系」写到和「境界」一样细；这也是这本书不偏向任一既有修仙体系的底气：男频写梯子，女频写电梯里的人。</p>
  <p><b>5. 稀疏即空位：短剧不写的，正是书要写的。</b>真传 {sect_map['真传']:,} 部、贡献点 {sect_map['贡献点']:,}、任务堂 {sect_map['任务堂']:,}、符师 {zhishi.get('符师', 0)}、阵师 {zhishi.get('阵师', 0)}、鬼修 {guixiu['n']:,}、佛修 {foxiu['n']:,}——短剧里近乎无人区。读者看完短剧，来这里找「外门弟子一年到底几块灵石」「贡献点怎么换丹药」的细节：这就是 3.1、3.3、4.1、4.3、5.4 的立足点。</p>
  <p><b>6. 境界词喊顶不喊底，中段是这本书的独家内容。</b>飞升 {realm['飞升']:,} 次 vs 炼虚 {realm['炼虚']} 次、合体 {realm['合体']} 次、大乘 {realm['大乘']} 次；仙尊 {realm['仙尊']:,}、仙帝 {realm['仙帝']:,}、长生 {realm['长生']:,}、天道 {realm['天道']:,} 全是顶端词。短剧的进度条只认「炼气 / 筑基 / 金丹 / 元婴 / 化神 + 飞升」；2.1 境界表要给出一套「能在一句话里说清」的中段与顶段定义，并且不偏向任何一家小说的叫法——这是《修仙指南》最该原创的一页。</p>
</div>

<h2>十二、口径、偏差与文件 <span class="en">METHOD</span></h2>
{method_tab}

<footer>
  <span>修仙指南 · 修仙短剧类型学报告 · v1.0</span>
  <span>2026-12-25 · 数据：红果短剧 765,325 条 detail · 播放量：openhongguo 2026-12-25 快照</span>
</footer>
</div>
</body>
</html>
"""

OUT.write_text(html, encoding="utf-8")
print("wrote", OUT, len(html), "chars")