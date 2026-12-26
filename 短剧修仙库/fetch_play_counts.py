# -*- coding: utf-8 -*-
"""fetch_play_counts.py — 用 openhongguo(ohg.exe) 批量拉取修仙短剧最新播放量。

只读原库、只写本目录：结果追加到 修仙短剧_播放量_2026-12-25.jsonl（可断点续跑）。
不调用 update_play_db / update_db，不写 manju.db。
"""
import json, sys, time, subprocess
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"D:\DeepSeek\AI漫剧数据库\tools")
import hg_play_count as PC

HERE = Path(__file__).resolve().parent
BASE = HERE / "修仙短剧_基础.json"
OUT = HERE / "修仙短剧_播放量_2026-12-25.jsonl"
BATCH = 200

base = json.loads(BASE.read_text(encoding="utf-8"))["rows"]
sids = [r["series_id"] for r in base]
done = set()
err_sids = set()
if OUT.exists():
    for line in OUT.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            j = json.loads(line)
        except Exception:
            continue
        done.update(j.get("results", {}).keys())
        err_sids.update(e["sid"] for e in j.get("errors", []) if isinstance(e, dict) and "sid" in e)

todo = [s for s in sids if s not in done and s not in err_sids]
print(f"total={len(sids)} done={len(done)} err={len(err_sids)} todo={len(todo)}", flush=True)
t0 = time.time()
n_ok = 0
n_err = 0
f = OUT.open("a", encoding="utf-8")
for i in range(0, len(todo), BATCH):
    chunk = todo[i:i + BATCH]
    try:
        r = PC.fetch(chunk, batch_size=len(chunk))
        results, errors = r.get("results", {}), r.get("errors", [])
    except Exception as e:  # 整批异常：记录，不中断
        results, errors = {}, [{"sid": s, "err": f"batch exception: {e}"} for s in chunk]
    f.write(json.dumps({"t": time.strftime("%Y-%m-%d %H:%M:%S"), "results": results, "errors": errors}, ensure_ascii=False) + "\n")
    f.flush()
    n_ok += len(results); n_err += len(errors)
    el = time.time() - t0
    speed = (n_ok + n_err) / el if el else 0
    eta = (len(todo) - i - len(chunk)) / speed if speed else 0
    if (i // BATCH) % 5 == 0 or i + BATCH >= len(todo):
        print(f"[{i + len(chunk)}/{len(todo)}] ok={n_ok} err={n_err} speed={speed:.1f}/s elapsed={el:.0f}s eta={eta:.0f}s", flush=True)
f.close()
print(f"DONE ok={n_ok} err={n_err} elapsed={time.time() - t0:.0f}s", flush=True)