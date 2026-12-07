"""极简 HTTP 工具：只用标准库，失败时返回 None 而不是让整次运行崩掉。"""
import json
import os
import time
import urllib.parse
import urllib.request

UA = "interest-radar/0.1 (+https://github.com/ziheng-work/interest-radar)"
FIXTURES = os.environ.get("RADAR_FIXTURES")  # 测试时指向本地样例目录，不联网


def _fixture_name(url):
    safe = "".join(c if c.isalnum() else "_" for c in url.split("://", 1)[-1])
    return os.path.join(FIXTURES, safe[:150] + ".json")


def get_json(url, params=None, headers=None, retries=2):
    if params:
        url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    if FIXTURES:
        path = _fixture_name(url)
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        return None
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # noqa: BLE001
            if attempt == retries:
                print(f"[http] 放弃 {url[:90]}: {e}")
                return None
            time.sleep(1.5 * (attempt + 1))


def post_json(url, payload, headers=None):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": UA, **(headers or {})},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode("utf-8"))
