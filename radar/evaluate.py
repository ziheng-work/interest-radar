"""推荐效果评测：python -m radar.evaluate

命中率 = 标“感兴趣”的条数 / 有反馈的条数。按媒介、按出现原因（signal）分开算，
用来回答“哪类推荐最准、哪类该砍掉”。结果写到 docs/data/eval.json，网页上会显示。
"""
import json
import os
from collections import defaultdict

from .build import DATA, load_feedback
from .rank import MEDIA_CN


def main():
    items, _ = load_feedback()
    groups = defaultdict(lambda: [0, 0])  # key -> [like, total]
    shown = 0
    for path in os.listdir(DATA):
        if path.startswith("20"):
            with open(os.path.join(DATA, path), encoding="utf-8") as f:
                shown += len(json.load(f).get("items", []))
    for v in items.values():
        like = 1 if v.get("vote") == "like" else 0
        for key in ("全部", MEDIA_CN.get(v.get("media"), "?"), f"原因：{v.get('signal', '?')}"):
            groups[key][0] += like
            groups[key][1] += 1
    rows = [{"group": k, "liked": a, "rated": b, "hit_rate": round(a / b, 3) if b else None}
            for k, (a, b) in sorted(groups.items(), key=lambda kv: (kv[0] != "全部", kv[0]))]
    result = {"shown": shown, "rated": len(items),
              "coverage": round(len(items) / shown, 3) if shown else None, "rows": rows}
    with open(os.path.join(DATA, "eval.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print(f"共推荐 {shown} 条，有反馈 {len(items)} 条")
    print("| 分组 | 感兴趣 | 有反馈 | 命中率 |\n|---|---|---|---|")
    for r in rows:
        hr = f"{r['hit_rate']:.0%}" if r["hit_rate"] is not None else "-"
        print(f"| {r['group']} | {r['liked']} | {r['rated']} | {hr} |")


if __name__ == "__main__":
    main()
