"""三个数据源：TMDB（电影）、Steam（游戏）、书（有 GOOGLE_BOOKS_KEY 用 Google Books，没有就用免 key 的 Open Library）。

每个函数返回统一格式的候选列表：
{id, media, title, original_title, date, creators, tags, rating, rating_count,
 price, url, image, signal, signal_note, summary}

signal 是“为什么今天会出现在雷达上”：
  新作 / 即将上映 / 打折 / 改编 / 作者新作 / 冷门佳作
"""
import datetime as dt
import html
import os
import re
import time

from .http import get_json

TODAY = dt.date.today()


def _days_ago(n):
    return (TODAY - dt.timedelta(days=n)).isoformat()


def _norm(s):
    return re.sub(r"[\s·:：,，.。!！?？'\"“”《》()（）\-—_™®©]", "", (s or "").lower())


def _title_match(seed, title):
    """改编 / 系列判断：候选标题要以种子作品名开头。
    只要求“包含”会误伤：「幽灵地铁」不是地铁系列，「彗星战团 - 悲情城市」也不是《悲情城市》改编。"""
    a, b = _norm(seed), _norm(title)
    return len(a) >= 2 and b.startswith(a)


def _cand(**kw):
    base = dict(original_title="", date="", creators=[], tags=[], rating=None,
                rating_count=None, price=None, url="", image="", signal="新作",
                signal_note="", summary="")
    base.update(kw)
    base["title"] = (base["title"] or "").strip()
    return base


# ---------------------------------------------------------------- 电影 · TMDB
TMDB = "https://api.themoviedb.org/3"
REGION_LANG = {"华语": ["zh", "cn"], "韩国": ["ko"], "日本": ["ja"], "欧美": ["en", "fr", "de", "es", "it"]}


def _tmdb(path, **params):
    key = os.environ.get("TMDB_API_KEY")
    if not key:
        return None
    headers = {}
    if key.startswith("ey"):  # v4 读访问令牌
        headers["Authorization"] = f"Bearer {key}"
    else:
        params["api_key"] = key
    params.setdefault("language", "zh-CN")
    return get_json(f"{TMDB}{path}", params, headers)


def _movie(m, signal, note="", genres=None, creators=None):
    year = (m.get("release_date") or "")[:10]
    return _cand(
        id=f"movie:tmdb:{m['id']}", media="movies",
        title=m.get("title") or m.get("original_title", ""),
        original_title=m.get("original_title", ""), date=year,
        tags=[genres.get(g, "") for g in m.get("genre_ids", []) if genres and g in genres],
        creators=creators or [],
        rating=round(m["vote_average"], 1) if m.get("vote_count") else None,
        rating_count=m.get("vote_count"),
        url=f"https://www.themoviedb.org/movie/{m['id']}",
        image=f"https://image.tmdb.org/t/p/w342{m['poster_path']}" if m.get("poster_path") else "",
        signal=signal, signal_note=note, summary=(m.get("overview") or "")[:160],
    )


def fetch_movies(taste, cross_seeds):
    if not os.environ.get("TMDB_API_KEY"):
        print("[电影] 没有 TMDB_API_KEY，跳过电影")
        return []
    cfg = taste.get("movies", {})
    glist = (_tmdb("/genre/movie/list") or {}).get("genres", [])
    genres = {g["id"]: g["name"] for g in glist}
    want_gids = [str(gid) for gid, name in genres.items() if name in cfg.get("tags", [])]
    out = []

    # 1. 即将上映 / 正在上映
    for path, signal in [("/movie/upcoming", "即将上映"), ("/movie/now_playing", "新作")]:
        for m in (_tmdb(path) or {}).get("results", [])[:20]:
            out.append(_movie(m, signal, genres=genres))

    # 2. 按你喜欢的地区 + 类型找近四个月的片，评分高、评价人数少的标成冷门佳作
    for region in cfg.get("regions", []):
        for lang in REGION_LANG.get(region, [])[:2]:
            data = _tmdb("/discover/movie", with_original_language=lang,
                         with_genres="|".join(want_gids),
                         **{"primary_release_date.gte": _days_ago(120),
                            "vote_count.gte": 15, "sort_by": "vote_average.desc"})
            for m in (data or {}).get("results", [])[:10]:
                hidden = m.get("vote_count", 0) < 400 and m.get("vote_average", 0) >= 7.2
                out.append(_movie(m, "冷门佳作" if hidden else "新作",
                                  f"{region}片", genres=genres))

    # 3. 你关注的导演有没有新片
    for name in cfg.get("creators", []):
        people = (_tmdb("/search/person", query=name) or {}).get("results", [])
        if not people:
            continue
        credits = _tmdb(f"/person/{people[0]['id']}/movie_credits") or {}
        for m in credits.get("crew", []):
            if m.get("job") == "Director" and (m.get("release_date") or "9999") >= _days_ago(365):
                out.append(_movie(m, "作者新作", f"{name} 导演", genres=genres, creators=[name]))

    # 4. 你喜欢的书和游戏有没有被拍成电影
    for seed in cross_seeds:
        for m in (_tmdb("/search/movie", query=seed["title"]) or {}).get("results", [])[:5]:
            if _title_match(seed["title"], m.get("title", "")) or _title_match(seed["title"], m.get("original_title", "")):
                out.append(_movie(m, "改编", f"改编自{seed['media_cn']}《{seed['title']}》", genres=genres))
    return out


# ---------------------------------------------------------------- 游戏 · Steam
STEAM = "https://store.steampowered.com/api"


def _game_from_item(it, signal, note=""):
    price = None
    if it.get("final_price") is not None:
        price = {"final": it["final_price"] / 100, "original": (it.get("original_price") or it["final_price"]) / 100,
                 "discount": it.get("discount_percent", 0)}
    return _cand(
        id=f"games:steam:{it['id']}", media="games", title=it.get("name", ""),
        price=price, url=f"https://store.steampowered.com/app/{it['id']}/",
        image=it.get("header_image") or it.get("large_capsule_image") or it.get("tiny_image", ""),
        signal=signal, signal_note=note,
    )


def _enrich_game(c):
    appid = c["id"].split(":")[-1]
    d = get_json(f"{STEAM}/appdetails", {"appids": appid, "l": "schinese", "cc": "CN"}) or {}
    info = (d.get(appid) or {}).get("data") or {}
    if not info:
        return c
    c["tags"] = [g["description"] for g in info.get("genres", [])]
    c["creators"] = info.get("developers", [])
    c["summary"] = (info.get("short_description") or "")[:160]
    c["date"] = (info.get("release_date") or {}).get("date", "")
    if info.get("price_overview") and not c["price"]:
        p = info["price_overview"]
        c["price"] = {"final": p["final"] / 100, "original": p["initial"] / 100, "discount": p.get("discount_percent", 0)}
    c["_coming"] = bool((info.get("release_date") or {}).get("coming_soon"))
    if c["_coming"] and c["signal"] == "新作":
        c["signal"] = "即将上线"
    rec = info.get("recommendations", {}).get("total")
    if rec:
        c["rating_count"] = rec
    return c


def fetch_games(taste, cross_seeds):
    cfg = taste.get("games", {})
    feat = get_json(f"{STEAM}/featuredcategories", {"l": "schinese", "cc": "CN"}) or {}
    out = []
    for key, signal in [("specials", "打折"), ("new_releases", "新作"), ("coming_soon", "即将上线")]:
        for it in (feat.get(key) or {}).get("items", [])[:25]:
            note = f"-{it['discount_percent']}%" if it.get("discount_percent") else ""
            out.append(_game_from_item(it, signal, note))

    # 你在玩的系列有没有出新作（比如《地铁：离乡》→《地铁2039》）
    for series in cfg.get("series", []):
        res = get_json(f"{STEAM}/storesearch/", {"term": series, "l": "schinese", "cc": "CN"}) or {}
        for it in res.get("items", [])[:8]:
            if _title_match(series, it.get("name", "")):
                it = {**it, "final_price": (it.get("price") or {}).get("final"),
                      "original_price": (it.get("price") or {}).get("initial")}
                out.append(_game_from_item(it, "系列新作", f"「{series}」系列"))

    # 你喜欢的书和电影有没有改编游戏
    for seed in cross_seeds:
        res = get_json(f"{STEAM}/storesearch/", {"term": seed["title"], "l": "schinese", "cc": "CN"}) or {}
        for it in res.get("items", [])[:5]:
            if _title_match(seed["title"], it.get("name", "")):
                it = {**it, "final_price": (it.get("price") or {}).get("final"),
                      "original_price": (it.get("price") or {}).get("initial")}
                out.append(_game_from_item(it, "改编", f"改编自{seed['media_cn']}《{seed['title']}》"))

    # 去重后补全类型、开发商、简介（appdetails 有频率限制，只补前 40 个）
    # 同一个游戏可能同时是“即将上线”和“系列新作”，保留更具体的原因
    prio = {"系列新作": 0, "改编": 1, "打折": 2}
    seen, uniq = set(), []
    for c in sorted(out, key=lambda x: prio.get(x["signal"], 9)):
        if c["id"] not in seen:
            seen.add(c["id"])
            uniq.append(c)
    uniq = [_enrich_game(c) for c in uniq[:40]]

    # 系列新作还要和你在玩的那款同一个开发商：「地铁永不停歇」名字以“地铁”开头，但不是 4A Games 的地铁系列
    seeds = cfg.get("seeds", [])
    def series_devs(series):
        mine = [_norm(s["title"]) for s in seeds if _norm(s["title"]).startswith(_norm(series))]
        def is_mine(title):
            n = _norm(title)
            return len(n) >= 2 and any(sn == n or sn.startswith(n) for sn in mine)
        devs = {d for c in uniq if c["signal_note"] == f"「{series}」系列" and is_mine(c["title"]) for d in c["creators"]}
        for s in seeds:  # 系列搜索里没出现你在玩的那款，就单独查一次它的开发商
            if devs or not any(_norm(s["title"]) == sn for sn in mine):
                continue
            res = get_json(f"{STEAM}/storesearch/", {"term": s["title"].split(" ")[0], "l": "schinese", "cc": "CN"}) or {}
            hit = next((it for it in res.get("items", []) if is_mine(it.get("name", ""))), None)
            if hit:
                devs |= set(_enrich_game(_game_from_item(hit, "新作"))["creators"])
        return devs
    for series in cfg.get("series", []):
        devs = series_devs(series)
        if devs:  # 查不到你在玩的那款时不过滤，宁可多推也不漏掉
            uniq = [c for c in uniq if c["signal_note"] != f"「{series}」系列" or set(c["creators"]) & devs]

    # 系列新作只要近一年发售或还没发售的，老作品不算“新”
    def recent(c):
        m = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月", c["date"]) or re.search(r"(\d{4})-(\d{1,2})", c["date"])
        return c.get("_coming") or (m and f"{m[1]}-{int(m[2]):02d}" >= _days_ago(365)[:7])
    uniq = [c for c in uniq if c["signal"] != "系列新作" or recent(c)]

    # 价格上限：打折、系列新作、改编不受限
    cap = cfg.get("max_price_cny")
    if cap:
        uniq = [c for c in uniq if not c["price"] or c["price"]["final"] <= cap or c["price"]["discount"] > 0
                or c["signal"] in ("系列新作", "改编")]
    for c in uniq:
        c.pop("_coming", None)
    return uniq


# ---------------------------------------------------------------- 书 · Google Books
GBOOKS = "https://www.googleapis.com/books/v1/volumes"


def _book(v, signal, note=""):
    info = v.get("volumeInfo", {})
    return _cand(
        id=f"books:gb:{v['id']}", media="books", title=info.get("title", ""),
        original_title=info.get("subtitle", ""), date=info.get("publishedDate", ""),
        creators=info.get("authors", []), tags=info.get("categories", []),
        rating=info.get("averageRating"), rating_count=info.get("ratingsCount"),
        url=info.get("infoLink", ""),
        image=(info.get("imageLinks") or {}).get("thumbnail", "").replace("http://", "https://"),
        signal=signal, signal_note=note, summary=(info.get("description") or "")[:160],
    )


def _gb(q, **extra):
    params = {"q": q, "orderBy": "newest", "maxResults": 20, "printType": "books"}
    if os.environ.get("GOOGLE_BOOKS_KEY"):
        params["key"] = os.environ["GOOGLE_BOOKS_KEY"]
    params.update(extra)
    return (get_json(GBOOKS, params) or {}).get("items", [])


def _fetch_books_gb(taste, cross_seeds):
    cfg = taste.get("books", {})
    since = _days_ago(365)
    out = []
    for name in cfg.get("creators", []):
        for v in _gb(f'inauthor:"{name}"'):
            if (v.get("volumeInfo", {}).get("publishedDate") or "") >= since:
                out.append(_book(v, "作者新作", f"{name} 的新书"))
    for tag in cfg.get("tags", []):
        for v in _gb(f"{tag} 小说", langRestrict="zh"):
            if (v.get("volumeInfo", {}).get("publishedDate") or "") >= since:
                out.append(_book(v, "新作", f"「{tag}」新书"))
    # 你喜欢的电影和游戏有没有原著 / 小说版
    for seed in cross_seeds:
        for v in _gb(f'intitle:"{seed["title"]}"', orderBy="relevance"):
            if _title_match(seed["title"], v.get("volumeInfo", {}).get("title", "")):
                out.append(_book(v, "改编", f"和{seed['media_cn']}《{seed['title']}》同名的书"))
                break
    return out


# ---------------------------------------------------------------- 书 · Open Library（免 key）
# Google Books 不带 key 时匿名额度经常用光（HTTP 429），一条都拉不到；
# Open Library 不需要 key。缺点是中文新书收录少，作者新作常常查不到。
OPENLIB = "https://openlibrary.org/search.json"
OL_FIELDS = "key,title,subtitle,author_name,first_publish_year,subject,ratings_average,ratings_count,cover_i"
OL_TAG = {"小说": "Fiction", "华语文学": "Chinese fiction", "历史": "Historical fiction"}  # 中文类型 → Open Library 主题
OL_JUNK = re.compile(r"guide|calendar|walkthrough|攻略|日历", re.I)  # 同名的攻略书、日历不算原著


def _ol(**params):
    time.sleep(0.4)  # Open Library 要求客气点，别连发
    params = {"fields": OL_FIELDS, "limit": 20, **params}
    return (get_json(OPENLIB, params) or {}).get("docs", [])


def _ol_book(d, signal, note="", tags=()):
    year = d.get("first_publish_year")
    return _cand(
        id=f"books:ol:{d.get('key', '').rsplit('/', 1)[-1]}", media="books", title=html.unescape(d.get("title", "")),
        original_title=d.get("subtitle", ""), date=str(year or ""),
        creators=d.get("author_name", [])[:3], tags=list(tags) + d.get("subject", [])[:5],
        rating=d.get("ratings_average"), rating_count=d.get("ratings_count"),
        url=f"https://openlibrary.org{d['key']}" if d.get("key") else "",
        image=f"https://covers.openlibrary.org/b/id/{d['cover_i']}-M.jpg" if d.get("cover_i") else "",
        signal=signal, signal_note=note,
    )


def _fetch_books_ol(taste, cross_seeds):
    cfg = taste.get("books", {})
    since_year = int(_days_ago(365)[:4])
    out = []

    def recent(d):  # 有些条目年份是错的（9183、佛历 2544），超过明年的不信
        return since_year <= (d.get("first_publish_year") or 0) <= TODAY.year + 1

    for name in cfg.get("creators", []):
        for d in _ol(author=name, sort="new"):
            if recent(d):
                out.append(_ol_book(d, "作者新作", f"{name} 的新书", tags=[]))
    for tag in cfg.get("tags", []):
        subject = OL_TAG.get(tag, tag)
        for d in _ol(q=f'subject:"{subject}" language:chi', sort="new"):  # 只要中文书
            if recent(d):
                out.append(_ol_book(d, "新作", f"「{tag}」新书", tags=[tag]))
    # 你喜欢的电影和游戏有没有原著 / 小说版
    for seed in cross_seeds:
        for d in _ol(title=seed["title"]):
            if _title_match(seed["title"], d.get("title", "")) and not OL_JUNK.search(d.get("title", "")):
                out.append(_ol_book(d, "改编", f"和{seed['media_cn']}《{seed['title']}》同名的书"))
                break
    return out


def fetch_books(taste, cross_seeds):
    if os.environ.get("GOOGLE_BOOKS_KEY"):
        return _fetch_books_gb(taste, cross_seeds)
    print("[书] 没有 GOOGLE_BOOKS_KEY，改用 Open Library")
    return _fetch_books_ol(taste, cross_seeds)
