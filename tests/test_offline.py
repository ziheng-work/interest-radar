"""离线测试：用和真实接口同结构的假数据跑通整条流程，不联网、不调大模型。

python -m tests.test_offline
"""
import json
import os
import shutil
import tempfile
from unittest import mock

import radar.build as build
import radar.sources as sources

FAKE = {
    "featuredcategories": {
        "specials": {"items": [
            {"id": 1174180, "name": "Red Dead Redemption 2", "discount_percent": 75, "original_price": 27900,
             "final_price": 6975, "header_image": "https://example.com/rdr2.jpg"},
            {"id": 111, "name": "某休闲消除游戏", "discount_percent": 20, "original_price": 1800,
             "final_price": 1440, "header_image": ""}]},
        "new_releases": {"items": [{"id": 222, "name": "末日列车", "final_price": 6800, "original_price": 6800}]},
        "coming_soon": {"items": [{"id": 2590240, "name": "地铁2039", "final_price": 29800, "original_price": 29800}]},
    },
    "storesearch:地铁": {"items": [
        {"id": 2590240, "name": "地铁2039 ", "price": {"initial": 29800, "final": 29800}},
        {"id": 286690, "name": "地铁2033 回归", "price": {"initial": 6800, "final": 6800}},
        {"id": 444, "name": "幽灵地铁", "price": {"initial": 2200, "final": 2200}},
        {"id": 555, "name": "地铁永不停歇", "price": {"initial": 5000, "final": 5000}},
        {"id": 412020, "name": "地铁：离乡", "price": {"initial": 9800, "final": 9800}}]},
    "storesearch:Apex": {"items": [
        {"id": 666, "name": "Apex Legends 2", "price": {"initial": 0, "final": 0}},
        {"id": 1172470, "name": "Apex Legends™", "price": {"initial": 0, "final": 0}},
        {"id": 2638250, "name": "Apex Rush", "price": {"initial": 3800, "final": 3800}}]},
    "appdetails:2638250": {"genres": [{"description": "竞速"}], "developers": ["Thunderboom Studios"],
                           "release_date": {"coming_soon": True, "date": "2027 年"}},
    "appdetails:666": {"genres": [{"description": "射击"}], "developers": ["Respawn"],
                       "release_date": {"coming_soon": True, "date": "2027 年"}},
    "appdetails:1172470": {"genres": [{"description": "射击"}], "developers": ["Respawn"],
                           "release_date": {"coming_soon": False, "date": "2020 年 11 月 5 日"}},
    "storesearch:迷宫饭": {"items": [{"id": 333, "name": "迷宫饭 DELICIOUS IN DUNGEON", "price": {"initial": 9800, "final": 9800}}]},
    "appdetails:2590240": {"genres": [{"description": "动作"}, {"description": "冒险"}], "developers": ["4A Games"],
                           "release_date": {"coming_soon": True, "date": "2027 年 2 月 4 日"},
                           "short_description": "后末日之下，踏上一场直抵莫斯科黑暗腹地的苦痛之旅"},
    "appdetails:286690": {"genres": [{"description": "动作"}], "developers": ["4A Games"],
                          "release_date": {"coming_soon": False, "date": "2014 年 8 月 25 日"}},
    "appdetails:555": {"genres": [{"description": "模拟"}], "developers": ["ArcoDev"],
                       "release_date": {"coming_soon": True, "date": "2027 年"}},
    "appdetails:412020": {"genres": [{"description": "射击"}], "developers": ["4A Games"],
                          "release_date": {"coming_soon": False, "date": "2019 年 2 月 15 日"}},
    "appdetails:222": {"genres": [{"description": "射击"}, {"description": "生存"}], "developers": ["Indie"],
                       "release_date": {"coming_soon": False, "date": "2026 年 11 月 20 日"}},
    "genre/movie/list": {"genres": [{"id": 18, "name": "剧情"}, {"id": 10751, "name": "家庭"}, {"id": 16, "name": "动画"}]},
    "movie/upcoming": {"results": [{"id": 9001, "title": "某超级英雄续集", "genre_ids": [28], "vote_count": 0,
                                    "release_date": "2026-12-20"}]},
    "discover/movie": {"results": [{"id": 9002, "title": "海边的夏天", "original_title": "海辺の夏", "genre_ids": [18, 10751],
                                    "vote_average": 7.8, "vote_count": 120, "release_date": "2026-10-01",
                                    "overview": "三姐妹回到海边老家整理父亲遗物。"}]},
    "search/person:是枝裕和": {"results": [{"id": 77}]},
    "person/77/movie_credits": {"crew": [{"id": 9003, "job": "Director", "title": "是枝裕和新片", "genre_ids": [18],
                                          "release_date": "2027-05-01", "vote_count": 0}]},
    "search/movie:迷宫饭": {"results": []},
    "volumes:inauthor:\"严歌苓\"": {"items": [{"id": "b1", "volumeInfo": {"title": "严歌苓新长篇", "authors": ["严歌苓"],
                                                                         "publishedDate": "2026-08", "categories": ["Fiction"]}}]},
}


def fake_get_json(url, params=None, headers=None, retries=2):
    p = params or {}
    if "featuredcategories" in url:
        return FAKE["featuredcategories"]
    if "storesearch" in url:
        return FAKE.get(f"storesearch:{p.get('term')}", {"items": []})
    if "appdetails" in url:
        d = FAKE.get(f"appdetails:{p['appids']}")
        return {p["appids"]: {"data": d}} if d else {}
    if "themoviedb" in url:
        path = url.split("/3/", 1)[1]
        key = f"{path}:{p.get('query')}" if "search" in path else path
        return FAKE.get(key, {"results": []})
    if "googleapis" in url:
        return FAKE.get(f"volumes:{p['q']}", {"items": []})
    return None


def main():
    tmp = tempfile.mkdtemp()
    shutil.copytree(build.ROOT, os.path.join(tmp, "repo"), ignore=shutil.ignore_patterns(".git", "data"))
    root = os.path.join(tmp, "repo")
    os.environ["TMDB_API_KEY"] = "test"
    os.environ.pop("LLM_API_KEY", None)
    with mock.patch.object(sources, "get_json", fake_get_json), \
            mock.patch.object(build, "ROOT", root), \
            mock.patch.object(build, "DATA", os.path.join(root, "docs", "data")):
        build.main()
        with open(os.path.join(root, "docs", "data", "latest.json"), encoding="utf-8") as f:
            report = json.load(f)
    titles = {c["title"].strip(): c for c in report["items"]}
    for c in report["items"]:
        print(f"  [{c['media']}] {c['title']} · {c['signal']} · {c['score']} · {c['reason']}")

    assert "地铁2039" in titles and titles["地铁2039"]["signal"] == "系列新作", "系列新作应识别"
    assert "地铁2033 回归" not in titles, "老系列作品不该推"
    assert "幽灵地铁" not in titles, "名字里带“地铁”但不是同系列"
    assert "Apex Legends 2" in titles, "另一个系列（不同开发商）不该被地铁的开发商误伤"
    assert "Apex Rush" not in titles, "Steam 名字带 ™ 时也要认出你在玩的那款，才能按开发商过滤"
    assert "地铁永不停歇" not in titles, "名字以“地铁”开头但开发商不同，不是同系列"
    assert "地铁：离乡" not in titles, "自己在玩的游戏不该被推"
    assert "Red Dead Redemption 2" not in titles, "只是打折、和口味无关的不该推"
    assert "是枝裕和新片" in titles, "关注导演的新片应推"
    assert "严歌苓新长篇" in titles, "关注作者的新书应推"
    assert all(c["reason"] for c in report["items"])
    print("全部通过 ✔")
    shutil.rmtree(tmp)


if __name__ == "__main__":
    main()
