"""给候选打分、写推荐理由。

有 LLM_API_KEY 时调大模型（任何 OpenAI 兼容接口：DeepSeek / Kimi / 通义 / OpenAI…）；
没有 key 或调用失败时，用规则打分兜底，保证每天都能出简报。
"""
import json
import os

from .http import post_json

MEDIA_CN = {"books": "书", "movies": "电影", "games": "游戏"}
SIGNAL_BONUS = {"系列新作": 32, "改编": 30, "作者新作": 28, "冷门佳作": 22, "即将上映": 10, "即将上线": 10, "打折": 8, "新作": 5}


# ------------------------------------------------------------ 规则兜底
def rule_score(c, cfg):
    tags = set(cfg.get("tags", []))
    creators = set(cfg.get("creators", []))
    hit_tags = [t for t in c["tags"] if any(t in x or x in t for x in tags)]
    hit_creators = [p for p in c["creators"] if p in creators]
    score = 20 + 12 * len(hit_tags) + 25 * len(hit_creators) + SIGNAL_BONUS.get(c["signal"], 0)
    if c.get("rating"):
        score += (c["rating"] - 6) * 4
    if c.get("price") and c["price"].get("discount"):
        score += c["price"]["discount"] / 6
    if c["signal"] == "系列新作":
        reason = f"你在玩的{c['signal_note']}出新作了。"
    elif c["signal"] == "改编":
        reason = c["signal_note"] + "，可以看看换了媒介之后讲法有什么不同。"
    elif hit_creators:
        reason = f"你关注的{hit_creators[0]}的新作品。"
    elif hit_tags:
        reason = f"属于你喜欢的「{'、'.join(hit_tags[:2])}」。"
    elif c["signal"] == "冷门佳作":
        reason = "评分不低但看过的人不多，热门榜上刷不到。"
    else:
        reason = f"{c['signal']}，和你的口味有一点交集，先放这里备选。"
    if c.get("price") and c["price"].get("discount"):
        zhe = (100 - c['price']['discount']) / 10
        reason += f" 现在打 {zhe:g} 折，¥{c['price']['final']:.0f}。"
    return min(round(score), 100), reason


# ------------------------------------------------------------ 大模型
PROMPT = """你是一个懂书、电影和游戏的朋友，帮用户每天从候选里挑出真正值得关注的{media}。

用户口味：
{profile}

用户最近的反馈（感兴趣 / 不感兴趣）：
{feedback}

候选（JSON，每条有 id、标题、类型标签、创作者、评分、出现原因 signal）：
{cands}

要求：
1. 给每条候选打 0–100 分，表示用户会感兴趣的可能性。和口味无关的大众热门要压低分。
2. 只为分数 ≥ 60 的写推荐理由：一句中文，不超过 40 字，要具体到用户喜欢的哪部作品或哪一点，
   例如“和你喜欢的《白夜行》一样，靠结尾反转重读全篇”。不要空话，不要编造候选里没有的信息。
3. 只输出 JSON：{{"picks": [{{"id": "...", "score": 0, "reason": "..."}}]}}"""


def _profile(cfg):
    lines = [f"- 喜欢《{s['title']}》：{s.get('why', '')}" for s in cfg.get("seeds", [])]
    lines += [f"- 不喜欢《{s['title']}》：{s.get('why', '')}" for s in cfg.get("dislikes", [])]
    if cfg.get("wish"):
        lines.append(f"- 想看/想读/想玩（还没看，说明口味方向）：{'、'.join(cfg['wish'])}")
    for k, label in [("tags", "喜欢的类型"), ("creators", "关注的作者/导演/开发商"),
                     ("regions", "常看地区"), ("platforms", "平台")]:
        if cfg.get(k):
            lines.append(f"- {label}：{'、'.join(map(str, cfg[k]))}")
    return "\n".join(lines)


def _compact(c):
    return {"id": c["id"], "title": c["title"], "tags": c["tags"][:5], "creators": c["creators"][:3],
            "rating": c.get("rating"), "signal": c["signal"], "note": c["signal_note"],
            "summary": c["summary"][:80]}


def llm_rank(media, cands, cfg, feedback):
    key = os.environ.get("LLM_API_KEY")
    if not key or not cands:
        return None
    base = (os.environ.get("LLM_BASE_URL") or "https://api.deepseek.com").rstrip("/")
    model = os.environ.get("LLM_MODEL") or "deepseek-chat"
    fb = feedback.get(media, {})
    fb_text = "\n".join([f"- 感兴趣：{t}" for t in fb.get("liked", [])[-10:]] +
                        [f"- 不感兴趣：{t}" for t in fb.get("disliked", [])[-10:]]) or "（暂无）"
    prompt = PROMPT.format(media=MEDIA_CN[media], profile=_profile(cfg), feedback=fb_text,
                           cands=json.dumps([_compact(c) for c in cands], ensure_ascii=False))
    try:
        resp = post_json(f"{base}/chat/completions", {
            "model": model, "temperature": 0.3,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": prompt}],
        }, {"Authorization": f"Bearer {key}"})
        text = resp["choices"][0]["message"]["content"]
        picks = json.loads(text[text.find("{"): text.rfind("}") + 1])["picks"]
        return {p["id"]: (int(p.get("score", 0)), p.get("reason", "")) for p in picks}
    except Exception as e:  # noqa: BLE001
        print(f"[LLM] {media} 调用失败，改用规则打分：{e}")
        return None


def rank(media, cands, cfg, feedback, limit):
    scored = llm_rank(media, cands, cfg, feedback)
    engine = "llm" if scored else "rule"
    for c in cands:
        if scored and c["id"] in scored:
            c["score"], c["reason"] = scored[c["id"]]
        elif scored:
            c["score"], c["reason"] = 0, ""
        else:
            c["score"], c["reason"] = rule_score(c, cfg)
    floor = 60 if engine == "llm" else 40  # 规则分偏保守，门槛低一些
    picked = [c for c in sorted(cands, key=lambda x: -x["score"]) if c["score"] >= floor and c["reason"]]
    # 保证多样性：同一种出现原因最多占一半
    out, per_signal = [], {}
    for c in picked:
        if per_signal.get(c["signal"], 0) >= max(2, limit // 2):
            continue
        per_signal[c["signal"]] = per_signal.get(c["signal"], 0) + 1
        out.append(c)
        if len(out) >= limit:
            break
    return out, engine
