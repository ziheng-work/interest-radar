"""每日入口：python -m radar.build

读口味库和反馈 → 三个数据源拉候选 → 去重过滤 → 打分写理由 → 写 docs/data/ 给网页用。
"""
import datetime as dt
import glob
import json
import os

import yaml

from . import sources
from .rank import rank, MEDIA_CN, _profile
from .sources import _norm

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "docs", "data")
NOUN = {"books": "书", "movies": "影视", "games": "游戏"}
VERB = {"books": "读", "movies": "看", "games": "玩"}
FETCHERS = {"books": sources.fetch_books, "movies": sources.fetch_movies, "games": sources.fetch_games}


def load_feedback():
    """合并 feedback/ 目录下所有从网页导出的反馈文件。"""
    items = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "feedback", "*.json"))):
        with open(path, encoding="utf-8") as f:
            items.update(json.load(f).get("items", {}))
    by_media = {}
    for _id, v in items.items():
        m = by_media.setdefault(v.get("media", ""), {"liked": [], "disliked": []})
        m["liked" if v.get("vote") == "like" else "disliked"].append(v.get("title", ""))
    return items, by_media


def recent_ids(days=14):
    """最近两周推过的不再重复推。"""
    ids, cutoff = set(), (dt.date.today() - dt.timedelta(days=days)).isoformat()
    for path in glob.glob(os.path.join(DATA, "20*.json")):
        if os.path.basename(path)[:10] >= cutoff and os.path.basename(path)[:10] != dt.date.today().isoformat():
            with open(path, encoding="utf-8") as f:
                ids |= {c["id"] for c in json.load(f).get("items", [])}
    return ids


def main():
    with open(os.path.join(ROOT, "taste.yaml"), encoding="utf-8") as f:
        taste = yaml.safe_load(f)
    fb_items, fb_by_media = load_feedback()
    skip = recent_ids() | set(fb_items)
    limits = taste.get("daily_limit", {})

    all_seeds = [dict(s, media=m, media_cn="你喜欢的" + NOUN[m]) for m in FETCHERS for s in taste.get(m, {}).get("seeds", [])]
    # 想看的作品也拿去找改编（比如想看的动画有没有出游戏）
    all_seeds += [{"title": t, "media": m, "media_cn": "你想" + VERB[m] + "的" + NOUN[m]}
                  for m in FETCHERS for t in taste.get(m, {}).get("wish", [])]
    # 已经看过 / 想看 / 不喜欢的作品本身不再推
    seed_titles = {_norm(s["title"]) for s in all_seeds}
    for m in FETCHERS:
        seed_titles |= {_norm(t) for t in taste.get(m, {}).get("wish", [])}
        seed_titles |= {_norm(s["title"]) for s in taste.get(m, {}).get("dislikes", [])}

    items, stats, all_cands = [], {}, {}
    for media, fetch in FETCHERS.items():
        cfg = taste.get(media, {})
        cross = [s for s in all_seeds if s["media"] != media]  # 拿别的媒介的种子去找改编
        raw = fetch(taste, cross)
        seen, cands = set(), []
        for c in raw:
            n = _norm(c["title"])
            # 豆瓣标题常带原名（“地铁：离乡 Metro Exodus”），所以候选名是种子名的开头也算同一部
            known = n in seed_titles or (len(n) >= 2 and any(s.startswith(n) for s in seed_titles))
            if c["id"] in seen or c["id"] in skip or known or not c["title"]:
                continue
            if media == "movies" and c.get("rating") and (c.get("rating_count") or 0) >= 20 \
                    and c["rating"] < cfg.get("min_rating", 0):
                continue
            seen.add(c["id"])
            cands.append(c)
        picks, engine = rank(media, cands, cfg, fb_by_media, limits.get(media, 5))
        items += picks
        all_cands[media] = cands  # 没选上的也留着：网页上可以用访客自己的大模型 key 重新挑
        stats[media] = {"fetched": len(raw), "candidates": len(cands), "picked": len(picks), "engine": engine}
        print(f"[{MEDIA_CN[media]}] 拉到 {len(raw)} 条，去重过滤后 {len(cands)} 条，推荐 {len(picks)} 条（{engine}）")

    today = dt.date.today().isoformat()
    report = {"date": today, "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
              "stats": stats, "items": items,
              # 给网页“用自己的 key 重新挑”用：全部候选 + 口味描述 + 每类上限
              "candidates": all_cands,
              "profile": {m: _profile(taste.get(m, {})) for m in FETCHERS},
              "limits": {m: limits.get(m, 5) for m in FETCHERS}}
    os.makedirs(DATA, exist_ok=True)
    for name in (f"{today}.json", "latest.json"):
        with open(os.path.join(DATA, name), "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
    dates = sorted({os.path.basename(p)[:10] for p in glob.glob(os.path.join(DATA, "20*.json"))}, reverse=True)
    with open(os.path.join(DATA, "index.json"), "w", encoding="utf-8") as f:
        json.dump({"dates": dates}, f)
    print(f"写入 docs/data/{today}.json，共 {len(items)} 条")


if __name__ == "__main__":
    main()
