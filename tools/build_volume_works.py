#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_volume_works.py — 为卷十一至卷十四生成本卷提到的作品页。

设计：
- 不把作品卡塞进正文；每卷末尾新增「本卷提到的作品」页。
- 卷十一、十二：重点作品用大卡（有二维码放二维码，没有则放印章），其余做成按章速查的紧凑小卡网格。
- 卷十三：重点放在第 78 章《现代职业修仙》，10 张大卡全部从该章挑出（按本章播放量排序）。
- 卷十四：只列头部作品的 Title + Introduction，不提供作品链接、二维码或观看入口。
- 只收正文里用《》提到的作品；同一作品多章出现时归到首次出现章节。
"""
from __future__ import annotations

import html
import json
import os
import re
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
BOOK = ROOT / "book"
QR_DIR = ROOT / "assets" / "qr"
DB = Path(r"D:\DeepSeek\AI漫剧数据库\data\manju.db")
TARGET_VOLUMES = ("短剧平台与大盘", "短剧题材：主流类型", "短剧写法与制作")
FOCUS_N = 10

# 正文里出现的简称/异名，归并到统一检索词
ALIASES = {
    "凡人": "凡人修仙传",
    "凡人仙葫": "凡人仙葫第一季",
    "快穿": "快穿之肆意人生",
    "遮天": "遮天：第一季",
    "哪吒2": "哪吒之魔童闹海",
    "封神2": "封神第二部：战火西岐",
    "浪浪山": "浪浪山小妖怪",
    "逆天萌兽": "逆天萌兽：绝世妖女倾天下了第二季",
    "一梦青玄": "一梦青玄，团宠小师妹一剑毁天灭地",
    "穿越七零": "穿越七零：家主是修仙者",
    "公路求生": "公路求生：我的载具是飞剑",
    "八十才修仙": "八十才修仙：圣女上门赐仙缘",
    "凡人鼠鼠修仙传": "凡人鼠鼠修仙传第一季",
    "凡人鼠鼠": "凡人鼠鼠修仙传第一季",
    "乱改功法": "乱改功法：无灵根也能修仙第一季",
    "无灵证道": "谁说没灵根不能修仙的？之无灵证道",
    "糯糯下山": "糯糯下山，师兄们都慌了",
    "仙缘劫起：红尘归来": "仙缘劫起之红尘归来",
    "杨二驴被迫修仙": "杨二驴被迫修仙第一季",
    "两万年修仙满级回现代我让全家横着走": "两万年修仙满级回现代我让全家横着走第一季",
    "星尘归途1…75": "星尘归途1",
    "一颗凤凰蛋": "一颗凤凰蛋，助我扶摇上青云",
    "归墟": "归墟第一季",
    "灵葫仙缘": "灵葫仙缘：凡夫问道",
    "凡人修仙之一罐灵草到道祖第一季": "凡人修仙之一罐灵草到道祖",
    "我合成了全世界第1季": "我合成了全世界",
    "皓首问道": "皓首问道之百岁登仙路",
    "浩首问道": "皓首问道之百岁登仙路",
}
SKIP_EXACT = {
    "找爹娘/寻亲", "2025 年度中国网络文学发展报告", "2024 中国网络文学蓝皮书",
    "浩然正气诀", "轮回诀", "引气诀", "屠妖录",  # 后四个是书内功法/道具名，不是独立作品
    "微短剧发展管理办法", "高光智剪-短剧", "AI短剧：注意力经济新兴市场，AI赋能工业化生产",
    "短剧凶猛，三次洗牌", "短剧宣发怎么做才有效？", "抖音短剧创作者中心上线真人短剧素材上传功能",
    "一个片段，百万播放，比剧播放还高?", "短剧编剧教程", "关于持续深化短剧广告违规问题治理的公告",
    "让4亿用户上头，红果为什么这么红?", "短剧钩子结构：开场三秒与结尾悬念",
}
EXTERNAL_KIND = {
    "哪吒之魔童闹海": "电影", "哪吒之魔童降世": "电影", "阿凡达3": "电影", "阿凡达": "电影",
    "流浪地球2": "电影", "熊出没·重启未来": "电影", "封神第二部：战火西岐": "电影",
    "浪浪山小妖怪": "电影", "侏罗纪世界：重生": "电影", "哥斯拉大战金刚2：帝国崛起": "电影",
    "我的世界大电影": "电影", "新驯龙高手": "电影", "星球大战": "电影", "星际宝贝史迪奇": "电影",
    "沙丘": "电影", "疯狂动物城2": "电影", "超人": "电影", "鬼灭之刃": "动画",
    "三体": "小说/剧集", "斗破苍穹": "小说/动画", "凡人修仙传：风起天南": "动画",
    "胖灵的饭馆": "红果/其他", "小胖灵日常": "红果/其他", "胎珠传": "红果/其他",
}

CN_NUM = "零一二三四五六七八九"


def cn_num(n: int) -> str:
    if n < 10:
        return CN_NUM[n]
    tens, ones = divmod(n, 10)
    return ("" if tens == 1 else CN_NUM[tens]) + "十" + (CN_NUM[ones] if ones else "")


def norm(s: str) -> str:
    s = (s or "").strip().lower()
    s = re.sub(r"[\s《》·：:！!？?，,。.\-—–…（）()【】\[\]「」\"'“”‘’]", "", s)
    s = s.replace("第一季", "1季").replace("第二季", "2季").replace("第三季", "3季")
    s = re.sub(r"第(\d+)季", r"\1季", s)
    return s


def strip_season(s: str) -> str:
    return re.sub(r"(第?[0-9一二三四五六七八九十]+季)$", "", norm(s))


def load_works():
    con = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows = con.execute(
        """SELECT d.series_id, d.name, d.intro, d.tags, d.episode_cnt,
                  m.play_cnt, m.episode_cnt AS meta_eps, m.status,
                  w.ai_class
           FROM detail d
           LEFT JOIN hongguo_series_meta m ON m.series_id=d.series_id
           LEFT JOIN (
             SELECT series_id,
               CASE
                 WHEN djb_label='AI短剧' OR human_verdict='AI短剧' OR class3='AI短剧' OR channel='AI剧' THEN 'AI'
                 WHEN djb_label='真人短剧' OR human_verdict='真人短剧' OR class3='真人短剧' THEN '真人'
                 ELSE '未知' END AS ai_class
             FROM work
           ) w ON w.series_id=d.series_id"""
    ).fetchall()
    con.close()
    exact, by_norm, list_all = {}, defaultdict(list), []
    for r in rows:
        if not r["name"]:
            continue
        item = dict(r)
        item["episode_cnt"] = r["episode_cnt"] or r["meta_eps"]
        try:
            item["tags"] = json.loads(r["tags"] or "[]")
        except Exception:  # noqa: BLE001
            item["tags"] = []
        exact.setdefault(r["name"], []).append(item)
        by_norm[norm(r["name"])].append(item)
        list_all.append(item)
    return exact, by_norm, list_all


def resolve_work(title: str, exact: dict, by_norm: dict):
    q = ALIASES.get(title, title).strip()
    cand = []
    if q in exact:
        cand = exact[q]
    elif norm(q) in by_norm:
        cand = by_norm[norm(q)]
    else:
        nq = norm(q)
        base = strip_season(q)
        # 前缀/包含匹配（长标题简称），取唯一或播放量最高的
        for k, v in by_norm.items():
            if len(nq) >= 4 and (k.startswith(nq) or (len(base) >= 4 and k.startswith(base)) or nq in k):
                cand.extend(v)
    if not cand:
        return None
    qr_dir = QR_DIR
    def score(it):
        sid = str(it["series_id"])
        return (
            1 if (qr_dir / f"{sid}.svg").exists() else 0,
            it.get("play_cnt") or 0,
            1 if it.get("name") == q else 0,
        )
    # 去重
    seen, uniq = set(), []
    for it in cand:
        sid = str(it["series_id"])
        if sid not in seen:
            seen.add(sid)
            uniq.append(it)
    uniq.sort(key=score, reverse=True)
    return uniq[0]


def extract_mentions(vol: dict, chapter_meta: dict):
    """返回 {canonical_title: {'count', 'chapters': [(no,title,id)], 'raw': set}}"""
    mentions = {}
    for entry in vol["chapters"]:
        cid = entry["id"]
        ch = chapter_meta[cid]
        raw = (BOOK / entry["file"]).read_text(encoding="utf-8")
        soup = BeautifulSoup(raw, "html.parser")
        src = soup.select_one("section.chapter-source")
        text = src.get_text(" ") if src else soup.get_text(" ")
        for m in re.finditer(r"《([^》]{1,60})》", text):
            t = m.group(1).strip()
            if not t or len(t) < 2 or t in SKIP_EXACT or "/" in t or "报告" in t or "蓝皮书" in t:
                continue
            t = ALIASES.get(t, t)
            rec = mentions.setdefault(t, {"canonical": t, "raw": set(), "chapters": [], "count": 0})
            rec["raw"].add(m.group(1).strip())
            rec["count"] += 1
            # 同一作品在每章只记一次章节
            if cid not in [c[2] for c in rec["chapters"]]:
                rec["chapters"].append((ch["no"], ch["title"], cid))
    return mentions


def fmt_play(n):
    if n is None:
        return ""
    n = int(n)
    if n >= 100000000:
        return f"{n / 100000000:.1f} 亿"
    if n >= 10000:
        return f"{n / 10000:.1f} 万"
    return str(n)


def trim_intro(s: str, limit: int = 96) -> str:
    s = re.sub(r"\s+", " ", (s or "").strip())
    if len(s) <= limit:
        return s
    return s[:limit].rstrip("，。； ") + "…"


def render_big_card(rec: dict) -> str:
    w = rec["work"]
    sid = str(w["series_id"]) if w else ""
    title = rec.get("display_title") or (w["name"] if w else rec["canonical"])
    tags = [t for t in (w.get("tags") or []) if isinstance(t, str)][:3] if w else []
    tag_line = " · ".join(tags) if tags else ("红果短剧" if w else "书内提到的作品")
    if w and w.get("ai_class") and w["ai_class"] != "未知":
        tag_line = f"{tag_line} · {w['ai_class']}"
    eps = (w or {}).get("episode_cnt")
    play = (w or {}).get("play_cnt")
    meta_bits = []
    if eps:
        meta_bits.append(f"<b>{int(eps)}</b> 集")
    if rec.get("play_text"):
        meta_bits.append(f"播放 {rec['play_text']}")
    elif play is not None:
        meta_bits.append(f"播放 {fmt_play(play)}")
    if not meta_bits and w:
        meta_bits.append("红果站内可搜")
    meta_html = " · ".join(meta_bits) if meta_bits else "本卷对照案例"
    intro = trim_intro((w or {}).get("intro") or "") if w else ""
    if not intro:
        intro = "本卷提到的作品；尚未匹配到红果条目，不强行补数据。"
    qr_path = QR_DIR / f"{sid}.svg" if sid else None
    if qr_path and qr_path.exists():
        qr_alt = rec.get("qr_alt") or f"《{title}》红果免费短剧扫码观看二维码"
        qr_note = rec.get("qr_note_html") or "红果免费短剧 App<br>扫码观看"
        right = (
            f'<div class="pick-qr"><img alt="{html.escape(qr_alt, quote=True)}" '
            f'src="assets/qr/{sid}.svg"/><p>{qr_note}</p></div>'
        )
    elif w:
        right = (
            '<div class="pick-qr"><div class="qr-seal"><b>红</b><span>红果短剧</span></div>'
            '<p>红果免费短剧 App<br>站内搜索剧名</p></div>'
        )
    else:
        right = (
            '<div class="pick-qr"><div class="qr-seal qr-seal-grey"><b>阅</b><span>书内对照</span></div>'
            '<p>非红果条目<br>不强行配二维码</p></div>'
        )
    chs = "、".join(f"第{c[0]}章" for c in rec["chapters"])
    return f'''
<div class="pick{'' if w else ' pick-ext'}" id="work-{html.escape(sid or norm(title))}">
<div class="pick-body">
<div class="pick-tag">{html.escape(tag_line)}</div>
<h4>{html.escape(title)}</h4>
<p class="pick-meta">{meta_html}</p>
<p class="pick-intro">{html.escape(intro)}</p>
<p class="pick-why">本卷提到：{chs} · 提及 {rec['count']} 次</p>
</div>
{right}
</div>'''


def render_mini_card(rec: dict) -> str:
    w = rec["work"]
    title = w["name"] if w else rec["canonical"]
    sid = str(w["series_id"]) if w else ""
    kind = "红果" if w else EXTERNAL_KIND.get(title, "其他")
    if w and w.get("ai_class") and w["ai_class"] != "未知":
        kind += f" · {w['ai_class']}"
    bits = []
    if w:
        eps = w.get("episode_cnt")
        if eps:
            bits.append(f"{int(eps)} 集")
        if w.get("play_cnt") is not None:
            bits.append(f"播放 {fmt_play(w['play_cnt'])}")
    if not bits:
        bits = ["书内对照 · 未匹配红果数据"]
    tags = [t for t in ((w or {}).get("tags") or []) if isinstance(t, str)][:2]
    tags_html = f'<p class="wm-tags">{html.escape(" / ".join(tags))}</p>' if tags else ""
    more = ""
    if len(rec["chapters"]) > 1:
        more = f'<p class="wm-ch">另见 ' + "、".join(f"第{c[0]}章" for c in rec["chapters"][1:]) + "</p>"
    qr = ' <span class="wm-qr">可扫码</span>' if (sid and (QR_DIR / f"{sid}.svg").exists()) else ""
    return f'''
<div class="work-mini" id="work-{html.escape(sid or norm(title))}">
<div class="wm-top"><h4>{html.escape(title)}</h4><span class="wm-kind">{html.escape(kind)}{qr}</span></div>
<p class="wm-meta">{html.escape(" · ".join(bits))}</p>
{tags_html}{more}
</div>'''


def build_volume(vol: dict, vi: int, chapter_meta: dict, exact: dict, by_norm: dict) -> dict:
    mentions = extract_mentions(vol, chapter_meta)
    # 归并到 DB 条目（或保留外部作品）
    merged = {}
    for title, m in mentions.items():
        w = resolve_work(title, exact, by_norm)
        key = str(w["series_id"]) if w else ("ext:" + norm(title))
        if key in merged:
            merged[key]["count"] += m["count"]
            merged[key]["raw"] |= m["raw"]
            for ch in m["chapters"]:
                if ch[2] not in [x[2] for x in merged[key]["chapters"]]:
                    merged[key]["chapters"].append(ch)
        else:
            merged[key] = {"canonical": (w["name"] if w else title), "work": w,
                           "count": m["count"], "raw": set(m["raw"]),
                           "chapters": list(m["chapters"])}
    recs = list(merged.values())
    for r in recs:
        r["chapters"].sort(key=lambda c: c[0])
    # 重点：有红果条目优先；按提及次数、播放量、二维码
    focus_pool = [r for r in recs if r["work"]]
    focus_pool.sort(key=lambda r: (
        -r["count"],
        -(r["work"].get("play_cnt") or 0),
        -len(r["chapters"]),
    ))
    focus = focus_pool[:FOCUS_N]
    focus_keys = {id(r) for r in focus}
    rest = [r for r in recs if id(r) not in focus_keys]
    # 按首次出现章节分组
    groups = defaultdict(list)
    for r in rest:
        groups[r["chapters"][0][0]].append(r)
    for g in groups.values():
        g.sort(key=lambda r: (-r["count"], r["canonical"]))
    total = len(recs)
    red = sum(1 for r in recs if r["work"])
    qr = sum(1 for r in recs if r["work"] and (QR_DIR / f"{r['work']['series_id']}.svg").exists())

    parts = []
    parts.append('<div class="works-page">')
    parts.append(f'''
<div class="works-head">
<p class="eyebrow">卷{cn_num(vi)} · 本卷提到的作品</p>
<h2 class="title">本卷提到的作品</h2>
<p class="works-lead">正文里用书名号提到的作品，统一收在这里。重点作品放在前面做成大卡；其余作品按首次出现的章节排成小卡，方便顺着章节回查，也不打断正文的阅读节奏。</p>
<div class="works-stats"><span>共 <b>{total}</b> 部</span><span>可对应红果条目 <b>{red}</b> 部</span><span>有二维码 <b>{qr}</b> 部</span><span>重点卡 <b>{len(focus)}</b> 部</span></div>
</div>''')
    parts.append('<h3 class="sub-h">先看重点 <span>按提及频次与书内作用挑出 ' + str(len(focus)) + ' 部</span></h3>')
    parts.append('<div class="drama-cards works-focus">')
    for r in focus:
        parts.append(render_big_card(r))
    parts.append('</div>')
    parts.append('<h3 class="sub-h">按章速查 <span>其余 ' + str(len(rest)) + ' 部；同一条目只在首次出现章节列一次</span></h3>')
    for ch_no in sorted(groups):
        ch_title = chapter_meta[vol["chapters"][0]["id"]]["title"]
        for e in vol["chapters"]:
            if chapter_meta[e["id"]]["no"] == ch_no:
                ch_title = chapter_meta[e["id"]]["title"]
                break
        parts.append(f'<div class="works-group"><div class="works-group-head"><b>第 {ch_no} 章</b><span>{html.escape(ch_title)}</span><em>{len(groups[ch_no])} 部</em></div><div class="works-grid">')
        for r in groups[ch_no]:
            parts.append(render_mini_card(r))
        parts.append('</div></div>')
    parts.append('''
<p class="works-foot">说明：这里只整理正文里用书名号提到的作品，不是完整片单；未匹配到红果条目的电影、动画或其他来源作品保留标题与“书内对照”标记，不猜集数、不补播放量。二维码仅对应红果免费短剧。</p>
</div>''')
    html_text = "\n".join(parts)
    out_name = f"{vol['id']}-works.html"
    (BOOK / "volumes" / out_name).write_text(html_text, encoding="utf-8")
    extra = {
        "id": f"volworks-{vol['id'][:8]}",
        "file": f"volumes/{out_name}",
        "nav_title": "本卷提到的作品",
        "badge": f"{total} 部",
    }
    return {"extra": extra, "total": total, "red": red, "qr": qr, "focus": len(focus), "rest": len(rest)}


# 卷十三重点：第 78 章列出的播放量（用于从该章挑 10 张重点大卡，按本章播放量从高到低）
CH78_FOCUS_PLAY = {
    "修仙五十年归来，我成了一家之主": ("561.9 万", 561.9),
    "修仙归来，我的未婚妻藏不住了": ("427.8 万", 427.8),
    "我被关了一亿年": ("395.5 万", 395.5),
    "我在动物园当御兽师": ("372.5 万", 372.5),
    "两万年修仙满级回现代我让全家横着走": ("369.7 万", 369.7),
    "轮回：别惹这个外卖员他活了一万年": ("302.5 万", 302.5),
    "杨二驴被迫修仙": ("287.3 万", 287.3),
    "修仙两万年，归来先护家": ("226.7 万", 226.7),
    "下山即巅峰：神级未婚妻藏不住了": ("148.3 万", 148.3),
    "我的宗门火力不足": ("108.1 万", 108.1),
}

# 第 78 章重点大卡的作品页链接（用户指定的本地作品库地址）
CH78_WORK_LINKS = {
    "修仙归来，我的未婚妻藏不住了": "http://127.0.0.1:8787/id/7699404840157334552.html",
    "我在动物园当御兽师": "http://127.0.0.1:8787/id/7695826946726317080.html",
    "杨二驴被迫修仙": "http://127.0.0.1:8787/id/7707456727234382910.html",
    "下山即巅峰：神级未婚妻藏不住了": "http://127.0.0.1:8787/id/7634494818386709529.html",
    "我的宗门火力不足": "http://127.0.0.1:8787/id/7706430947247262745.html",
}


def merge_mentions(vol: dict, chapter_meta: dict, exact: dict, by_norm: dict):
    mentions = extract_mentions(vol, chapter_meta)
    merged = {}
    for title, m in mentions.items():
        w = resolve_work(title, exact, by_norm)
        key = str(w["series_id"]) if w else ("ext:" + norm(title))
        if key in merged:
            merged[key]["count"] += m["count"]
            merged[key]["raw"] |= m["raw"]
            for ch in m["chapters"]:
                if ch[2] not in [x[2] for x in merged[key]["chapters"]]:
                    merged[key]["chapters"].append(ch)
        else:
            merged[key] = {"canonical": (w["name"] if w else title), "work": w,
                           "count": m["count"], "raw": set(m["raw"]),
                           "chapters": list(m["chapters"])}
    recs = list(merged.values())
    for r in recs:
        r["chapters"].sort(key=lambda c: c[0])
    return recs


def build_research_volume(vol: dict, vi: int, chapter_meta: dict, exact: dict, by_norm: dict) -> dict:
    """研究专题：作品页重点放在《现代职业修仙》这一章。"""
    recs = merge_mentions(vol, chapter_meta, exact, by_norm)
    focus_entry = next(e for e in vol["chapters"] if "现代职业修仙" in chapter_meta[e["id"]]["title"])
    focus_no = chapter_meta[focus_entry["id"]]["no"]
    focus_title = chapter_meta[focus_entry["id"]]["nav_title"]
    focus = []
    for r in recs:
        hit = next((t for t in CH78_FOCUS_PLAY if t in r["raw"]), None)
        if hit:
            r["display_title"] = hit
            r["play_text"], r["play_num"] = CH78_FOCUS_PLAY[hit]
            if hit in CH78_WORK_LINKS:
                r["qr_note_html"] = "扫码打开<br>作品页"
                r["qr_alt"] = f"《{hit}》作品页二维码"
            focus.append(r)
    focus.sort(key=lambda r: r["play_num"], reverse=True)
    focus_keys = {id(r) for r in focus}
    rest = [r for r in recs if id(r) not in focus_keys]
    groups = defaultdict(list)
    for r in rest:
        groups[r["chapters"][0][0]].append(r)
    for g in groups.values():
        g.sort(key=lambda r: (-r["count"], r["canonical"]))
    total = len(recs)
    red = sum(1 for r in recs if r["work"])
    qr = sum(1 for r in recs if r["work"] and (QR_DIR / f"{r['work']['series_id']}.svg").exists())
    vol_titles = {chapter_meta[e["id"]]["no"]: chapter_meta[e["id"]]["title"] for e in vol["chapters"]}

    parts = ['<div class="works-page">']
    parts.append(f'''
<div class="works-head">
<p class="eyebrow">卷{cn_num(vi)} · 本卷提到的作品</p>
<h2 class="title">本卷提到的作品</h2>
<p class="works-lead">正文里用书名号提到的作品，统一收在这里。这一卷的重点放在第 {focus_no} 章《{focus_title}》：十张重点大卡全部从这一章挑出，按该章列出的播放量排序；其余作品按首次出现章节排成小卡，方便顺着章节回查。</p>
<div class="works-stats"><span>共 <b>{total}</b> 部</span><span>可对应红果条目 <b>{red}</b> 部</span><span>有二维码 <b>{qr}</b> 部</span><span>第 {focus_no} 章重点卡 <b>{len(focus)}</b> 部</span></div>
</div>''')
    parts.append(f'<h3 class="sub-h">第 {focus_no} 章重点 · {focus_title} <span>按本章列出的播放量挑出 {len(focus)} 部</span></h3>')
    parts.append('<div class="drama-cards works-focus">')
    for r in focus:
        parts.append(render_big_card(r))
    parts.append('</div>')
    parts.append(f'<h3 class="sub-h">按章速查 <span>其余 {len(rest)} 部；同一条目只在首次出现章节列一次</span></h3>')
    for ch_no in sorted(groups):
        ch_title = vol_titles.get(ch_no, "")
        parts.append(f'<div class="works-group"><div class="works-group-head"><b>第 {ch_no} 章</b><span>{html.escape(ch_title)}</span><em>{len(groups[ch_no])} 部</em></div><div class="works-grid">')
        for r in groups[ch_no]:
            parts.append(render_mini_card(r))
        parts.append('</div></div>')
    parts.append(f'''
<p class="works-foot">说明：这里只整理卷{cn_num(vi)}正文里用书名号提到的作品，不是完整片单。十部重点全部来自第 {focus_no} 章，按该章列出的播放量排序；其余作品按首次出现章节列成小卡。未匹配到红果条目的作品保留标题与“书内对照”标记，不猜集数、不补播放量；二维码仅对应红果免费短剧。</p>
</div>''')
    html_text = "\n".join(parts)
    out_name = f"{vol['id']}-works.html"
    (BOOK / "volumes" / out_name).write_text(html_text, encoding="utf-8")
    extra = {
        "id": f"volworks-{vol['id'][:8]}",
        "file": f"volumes/{out_name}",
        "nav_title": "本卷提到的作品",
        "badge": f"{total} 部",
    }
    return {"extra": extra, "total": total, "red": red, "qr": qr, "focus": len(focus), "rest": len(rest)}


# 卷十四只列头部作品：Title + Introduction（不提供作品链接、二维码或观看入口）
OVERSEAS_HEAD_WORKS = [
    ("Fated To My Forbidden Alpha",
     "被当成透明人养大的赛琳娜，在血月狼族做了十八年没有自己狼形的孤女。她唯一的愿望，是满十八岁就逃离这个把她当财产使唤的族群。十八岁生日那天，她却发现命运给她绑定的伴侣（mate），正是最恨的血月首领杰克逊；而另一位首领亚历山大，也声称她是自己的命定之人。"),
    ("Never Divorce a Secret Billionaire Heiress",
     "和特里斯坦结婚三年，乔伊斯一直是他随叫随到的“移动血库”。她终于提出离婚。特里斯坦一直以为乔伊斯只是个图钱的女人，不知道她其实是隐姓埋名的亿万富翁继承人。他会追回乔伊斯，还是她会爱上更年轻的威廉·波普？"),
    ("The Queen Bee Strikes Back",
     "贝拉是富有的沃尔顿家族的继承人，早已厌倦只惦记她家世的富家子弟。高大胖胖的马克似乎不一样，她隐藏身份和他恋爱，还帮他进了哈佛橄榄球队。直到她发现马克一边和她交往、一边和长期嘲笑她身材的同学杰西偷情，甚至冒用她的身份，在学校里自称沃尔顿继承人。贝拉决定分手、蜕变，再夺回属于自己的一切。"),
    ("Breaking the Ice",
     "卡洛琳和初恋伊斯顿年少相爱，八年后，已是冰球明星的伊斯顿重新雇用了她。卡洛琳从未告诉他，两人的孩子是他的——重逢之后，她会在一切来不及之前说出真相吗？"),
    ("凡人修仙传",
     "出身普通山村的韩立，为给母亲治病踏入七玄门，偶然得到一只可以催熟灵药的神秘小瓶。他发现师父墨大夫收自己为徒另有图谋，凭谨慎和算计反杀对方，从此带着一只小瓶、一副凡人的资质，在尔虞我诈的修仙界步步为营，走上一条靠隐忍与算计活到最后的修仙路。"),
    ("斗破苍穹",
     "天才少年萧炎十一岁便成为斗者，此后三年功力却不断倒退，被家族冷落，被未婚妻登门退婚。戒指中沉睡的药老灵魂苏醒后，萧炎拜其为师，修习炼药术与焚诀，靠吞噬异火一路变强，最终从“废柴”成长为斗帝。"),
    ("斗罗大陆",
     "唐门外门弟子唐三跳崖后，转生到以武魂为尊的斗罗大陆，在圣魂村觉醒蓝银草与昊天锤双生武魂，拜玉小刚为师，结识小舞与史莱克七怪。从诺丁学院到魂师大赛、海神岛，他一步步从魂士修炼成神，也把唐门的暗器与荣耀带到了这片大陆。"),
    ("千年修真者 / Thousand-Year Cultivator",
     "他是一名活了千年的修真者，拥有强大力量，修为却卡在最低的炼气期。挚爱被敌对门派杀害后，他踏上复仇之路。千年之后，那个门派在现代都市重现踪迹；他顺着各大世家追查线索，却发现其中一位家族之女，正是逝去挚爱的转世。"),
    ("左手封神榜右手美娇娘，我叫林凡我最狂 / I Am the Celestial Emperor",
     "林凡本性善良乐天，是上古天帝转世，自小拥有一身强横实力却浑然不觉。爷爷林鹤为助他重归帝位，与修仙世家苏家联姻；苏云霜捡到林凡丢出的封神榜后上门退婚。四大长生家族之首白家嫡女白灵也带着婚约而来，并提前看出林凡的真正实力。封神大典的序幕由此拉开，天帝之位的争夺才刚刚开始。"),
    ("糯糯下山，师兄们都慌了第二季 / Little Nora, Brothers Panic S2",
     "六岁那年，云糯糯被师父派下山历练，顺便寻找失散多年的五位师兄。她原以为师兄们只是普通修士、日子过得不太好；一路找去才发现，大师兄是镇压天下的九天仙尊，二师兄是统御九幽的魔界帝君，三师兄是丹道圣人。小奶娃背着一柄破旧黑铁巨剑，带着上古异兽闯荡修仙界，把五位绝世大佬师兄逐一喊回了家。"),
    ("北荒砸铁二十年，出世既无敌 / The Invincible Forgemaster",
     "北荒二十年，陈无极自认只会砸废料炼低阶灵器，却被魏天命藉口红尘因果扔进中州万象阁。初到便救下走火入魔的南域宗主，并认出对方是恩人血脉。九龙品器大典上，他惹怒黑市大枭阎九鼎；杀局之中，魏天命悍然来援，陈无极掀起一场肃清修真界造假权贵的铁血风暴。"),
    ("换灵 / The Immortal's Gambit",
     "武清风以“家有妻室、情比金坚”为由，拒绝元帅千金蒋娇娇的告白；蒋娇娇转头以私通罪名将苏如梦乱棍打死。武清风回来见到妻子遗体，却答应入赘元帅府。化作灵体的苏如梦不得不跟在他身边，眼睁睁看他与杀妻凶手亲近暧昧，认定他是攀权负心的薄情郎。但她没想到，武清风真正的身份是活了上千年的不死法师；他假意顺从，是为了替死去的妻子换灵复活。"),
]


def build_overseas_volume(vol: dict, vi: int, chapter_meta: dict) -> dict:
    """卷十四《短剧出海》：只提供头部作品的 Title + Introduction，不放作品链接。"""
    parts = ['<div class="works-page">']
    parts.append(f'''
<div class="works-head">
<p class="eyebrow">卷{cn_num(vi)} · 本卷提到的作品</p>
<h2 class="title">本卷提到的作品</h2>
<p class="works-lead">这一卷只收头部作品，只提供 Title 与 Introduction。简介整理自 ReelShort 官方简介、作品公开资料、公开报道与 TikTok 公开短剧目录（中文译文）；不提供作品链接、二维码或观看入口，查不到可靠简介的作品不强行补写。</p>
<div class="works-stats"><span>头部作品 <b>{len(OVERSEAS_HEAD_WORKS)}</b> 部</span><span>只列 Title + Introduction</span><span>不提供作品链接</span></div>
</div>''')
    parts.append(f'<h3 class="sub-h">本卷头部作品 <span>收 {len(OVERSEAS_HEAD_WORKS)} 部；只列 Title 与 Introduction</span></h3>')
    parts.append('<div class="drama-cards works-focus">')
    for i, (title, intro) in enumerate(OVERSEAS_HEAD_WORKS, start=1):
        parts.append(f'''
<div class="pick" id="work-ov-{i}">
<div class="pick-body">
<h4>{html.escape(title)}</h4>
<p class="pick-intro">{html.escape(intro)}</p>
</div>
</div>''')
    parts.append('</div>')
    parts.append(f'''
<p class="works-foot">说明：本页只列卷{cn_num(vi)}正文提到的头部作品，只提供 Title 与 Introduction，不提供作品链接、二维码或观看入口。简介为公开资料的整理转述，不是平台官方中文文案；TikTok 条目简介由目录中文译文繁转简并略作整理。</p>
</div>''')
    html_text = "\n".join(parts)
    out_name = f"{vol['id']}-works.html"
    (BOOK / "volumes" / out_name).write_text(html_text, encoding="utf-8")
    extra = {
        "id": f"volworks-{vol['id'][:8]}",
        "file": f"volumes/{out_name}",
        "nav_title": "本卷提到的作品",
        "badge": f"{len(OVERSEAS_HEAD_WORKS)} 部",
    }
    return {"extra": extra, "total": len(OVERSEAS_HEAD_WORKS), "red": 0, "qr": 0, "focus": len(OVERSEAS_HEAD_WORKS), "rest": 0}


def main():
    manifest_path = BOOK / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    exact, by_norm, _ = load_works()
    chapter_meta = {}
    no = 0
    for vol in manifest["volumes"]:
        for e in vol["chapters"]:
            soup = BeautifulSoup((BOOK / e["file"]).read_text(encoding="utf-8"), "html.parser")
            src = soup.select_one("section.chapter-source")
            if src is None:
                raise ValueError(f"missing chapter source: {e['file']}")
            no += 1
            chapter_meta[e["id"]] = {
                "no": no,
                "title": (src.get("data-title") or src.get("data-nav-title") or "").strip(),
                "nav_title": (src.get("data-nav-title") or src.get("data-title") or "").strip(),
            }
    for vi, vol in enumerate(manifest["volumes"], start=1):
        if vol.get("name") in TARGET_VOLUMES:
            res = build_volume(vol, vi, chapter_meta, exact, by_norm)
        elif vol.get("name") == "短剧题材：人群与垂类":
            res = build_research_volume(vol, vi, chapter_meta, exact, by_norm)
        elif vol.get("name") == "短剧出海":
            res = build_overseas_volume(vol, vi, chapter_meta)
        else:
            continue
        vol["extras"] = [res["extra"]]
        print(json.dumps({"volume": vi, "name": vol["name"], **{k: v for k, v in res.items() if k != "extra"}}, ensure_ascii=False))
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()