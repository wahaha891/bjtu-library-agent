"""Read only published BJTU library pages. Never execute page scripts."""
from datetime import datetime, timezone
from http.client import HTTPException
from html.parser import HTMLParser
import json
import re
from urllib.request import build_opener, HTTPRedirectHandler

HOME = "https://lib.bjtu.edu.cn/"
BASE = HOME + "entry/v2/sub/73cc14d61e334849f2aafc40f49e7907?typeId="
PAGES = {
    "C": ("办证服务", "ad4d2e352ae48111f02a1fd0e9f923bbf745"),
    "R": ("馆内阅览", "b1ea0ee75ae48111f02a1fd7ebb14f289955"),
    "B": ("图书借还", "a3855de97ae48311f01bd9537dd521092f7d"),
    "H": ("开放时间", "5f151ceb2ae49311f0289d7041778434a801"),
    "S": ("座位预约", "f82c5ad35ae48111f0189422b50859365eec"),
}
MISSING = "未能查询到相关信息"


def now():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def read(url):
    if not re.fullmatch(re.escape(HOME) + r"(?:mhssr2/\?[\w=&%-]+|entry/v2/sub/\w+\?typeId=\w+)?", url):
        raise ValueError("Unexpected page")
    with build_opener(NoRedirect).open(url, timeout=12) as response:
        if response.status != 200 or response.geturl() != url:
            raise ValueError("Unexpected response")
        data = response.read(5_000_001)
        if len(data) > 5_000_000:
            raise ValueError("Page too large")
        return data.decode("utf-8")


class Text(HTMLParser):
    def __init__(self, markup):
        super().__init__()
        self.parts = []
        self.hidden = False
        self.feed(markup)
        self.close()
        self.text = " ".join(" ".join(self.parts).replace("\u200b", "").split())

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden = True

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.hidden = False

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def section(page, code):
    title, uid = PAGES[code]
    start = re.search(r"var\s+classifyData\s*=\s*", page)
    if not start:
        raise ValueError("Missing catalogue")
    tree, _ = json.JSONDecoder().raw_decode(page, start.end())
    stack = [tree]
    while stack:
        obj = stack.pop()
        if isinstance(obj, dict):
            if obj.get("publicId") == uid and obj.get("name") == title:
                return Text(obj["introduction"]).text
            stack.extend(obj.values())
        elif isinstance(obj, list):
            stack.extend(obj)
    raise ValueError("Missing section")


def snapshot():
    result = dict(status="unavailable", answer=MISSING, source_url=HOME, title="图书馆首页",
                  fetched_at=None, checked_at=None, observed_at=None, scope="统计范围及校区未知",
                  difference=None, used=None, total=None, entries_today=None, reason="官网读取失败")
    try:
        home = read(HOME)
        path = re.search(r"""var previewUrl\s*=\s*['"](/mhssr2/\?[\w=&%-]+)['"]""", home)
        if not path or not re.fullmatch(r"/mhssr2/\?p=[a-zA-Z0-9-]+&w=[a-zA-Z0-9-]+&v=[a-zA-Z0-9-]+", path[1]):
            raise ValueError
        url = HOME.rstrip("/") + path[1] + "&a=0"
        text = Text(read(url)).text
        result.update(fetched_at=now(), reason="指标标签缺失或数值异常")
        pairs = re.findall(r"当前使用座位\s*([0-9]{1,6})\s*总座位数\s*([0-9]{1,6})(?=\s|今日累计入馆人数|$)", text)
        if len(pairs) == 1 and text.count("当前使用座位") == text.count("总座位数") == 1:
            used, total = map(int, pairs[0])
            if 0 <= used <= total and total > 0:
                counts = re.findall(r"今日累计入馆人数[：:]\s*([0-9]{1,9})(?=\s|$)", text)
                entries = int(counts[0]) if len(counts) == 1 else None
                delta = total - used
                answer = (f"官网首页总座位数 {total} − 当前使用 {used} = {delta}。"
                          "统计范围和统计时间未知，差值不保证可预约。")
                if entries is not None:
                    answer += f"今日累计入馆 {entries} 人。"
                result.update(status="ok", reason=None, used=used, total=total,
                              difference=delta, entries_today=entries, answer=answer)
    except (OSError, ValueError, EOFError, HTTPException, AssertionError):
        pass
    result["checked_at"] = now()
    return result
