# -*- coding: utf-8 -*-
"""extract_xiuxian.py — 只读 manju.db，提取修仙短剧基础表到 短剧修仙库/修仙短剧_基础.json。

口径：detail 表 name / intro / tags 任一命中「修仙」。
不写原数据库（连接用 mode=ro）。
"""
import json, sqlite3, sys, time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
DB = "D:/DeepSeek/AI漫剧数据库/data/manju.db"
OUT = Path(__file__).resolve().parent
OUT.mkdir(parents=True, exist_ok=True)

t0 = time.time()
c = sqlite3.connect("file:" + DB + "?mode=ro", uri=True)
c.execute("pragma query_only=on")

rows = c.execute("""
select d.series_id, d.name, d.intro, d.tags, d.episode_cnt, d.episode_total_cnt,
       d.series_status, d.first_visible_time, d.rating, d.hot_text, d.src,
       w.publish_date, w.episodes, w.genre, w.trope,
       m.play_cnt, m.hot_score, m.followed_cnt, m.at, m.episode_cnt, m.season_index
from detail d
left join work w on w.series_id = d.series_id
left join hongguo_series_meta m on m.series_id = d.series_id
where d.intro like '%修仙%' or d.name like '%修仙%' or d.tags like '%修仙%'
""").fetchall()
print("rows:", len(rows), "in", round(time.time() - t0, 1), "s")

recs = []
for r in rows:
    (sid, name, intro, tags, ep_cnt, ep_total, status, fvt, rating, hot_text, src,
     pub_date, episodes, genre, trope, play_cnt, hot_score, followed_cnt, meta_at,
     meta_ep, season_idx) = r
    try:
        tag_list = json.loads(tags) if tags else []
    except Exception:
        tag_list = []
    recs.append({
        "series_id": sid, "name": name or "", "intro": intro or "", "tags": tag_list,
        "episode_cnt": ep_cnt, "episode_total_cnt": ep_total, "series_status": status,
        "first_visible_time": fvt, "rating": rating, "hot_text": hot_text, "src": src,
        "publish_date": pub_date, "episodes": episodes, "genre": genre, "trope": trope,
        "db_play_cnt": play_cnt, "db_hot_score": hot_score, "db_followed_cnt": followed_cnt,
        "db_meta_at": meta_at, "db_meta_episode_cnt": meta_ep, "season_index": season_idx,
    })

out = OUT / "修仙短剧_基础.json"
out.write_text(json.dumps({"extracted_at": time.strftime("%Y-%m-%d %H:%M:%S"), "rule": "name/intro/tags contains 修仙", "rows": recs}, ensure_ascii=False), encoding="utf-8")
print("wrote", out, out.stat().st_size, "bytes")
# 分布摘要
from collections import Counter
print("src:", Counter(x["src"] for x in recs).most_common())
print("meta covered:", sum(1 for x in recs if x["db_meta_at"]), "| play>0:", sum(1 for x in recs if (x["db_play_cnt"] or 0) > 0))
print("db total play:", f"{sum(x['db_play_cnt'] or 0 for x in recs):,}")
print("first_visible year:", Counter(time.strftime('%Y', time.localtime(x['first_visible_time'])) if x['first_visible_time'] else 'none' for x in recs).most_common())