"""Local retrieval with an online evidence check before every answer."""
from collections import Counter
from hashlib import sha256
from math import log, sqrt
import json
from pathlib import Path
import re

import official
import campus_access

CAMPUSES = {"main": "主校区", "east": "东校区", "weihai": "威海校区", "tangshan": "唐山研究院", "xiongan": "雄安建设信息"}
GUIDES = json.loads(Path(__file__).with_name("guides.json").read_text(encoding="utf8"))
ROWS = [(key, g["scope"], g["terms"], g["summary"]) for key, g in GUIDES.items()]
# The topic dictionary is small. Index literal phrases by service area.
SCOPE = {"all": {"main", "east", "weihai"}, "both": {"main", "east"}}
COLLECTIONS = {
    campus: {key: phrases.split("|") for key, area, phrases, _ in ROWS
             if campus in SCOPE.get(area, {area})}
    for campus in CAMPUSES
}


def pairs(text):
    return Counter(text[pos:pos + 2] for pos in range(len(text) - 1))


# Sparse TF-IDF vectors of the release summaries, built entirely in memory.
WORDS = {key: pairs(guide["summary"]) for key, guide in GUIDES.items()}
FREQUENCY = Counter(term for counts in WORDS.values() for term in counts)
IDF = {term: 1 + log((1 + len(WORDS)) / (1 + freq)) for term, freq in FREQUENCY.items()}


def normalized(counts):
    vector = {term: count * IDF[term] for term, count in counts.items() if term in IDF}
    length = sqrt(sum(value ** 2 for value in vector.values()))
    return {term: value / length for term, value in vector.items()} if length else {}


VECTORS = {key: normalized(counts) for key, counts in WORDS.items()}


def choose_topic(question, candidates):
    """Limit retrieval to matched phrases, then resolve ties by cosine similarity."""
    longest = max(map(len, candidates.values()))
    tied = [key for key, phrase in candidates.items() if len(phrase) == longest]
    if len(tied) == 1:
        return tied[0]
    query = normalized(pairs(question))
    scores = {key: sum(weight * VECTORS[key].get(term, 0) for term, weight in query.items())
              for key in tied}
    best = max(scores.values())
    winners = [key for key in tied if scores[key] == best]
    return winners[0] if len(winners) == 1 else None


def matches(body, guide):
    """Match a reviewed passage without distributing its text."""
    n = guide["length"]
    return any(sha256(body[i:i+n].encode()).hexdigest() == guide["sha256"]
               for i in range(len(body) - n + 1))


def source(key):
    guide = GUIDES[key]
    if "notice" in guide:
        return dict(title=guide["title"], url=guide["url"], checked=guide["reviewed_on"])
    title, uid = official.PAGES[key[0]]
    return dict(title=title, url=official.BASE + uid, checked=guide["reviewed_on"])


def missing(reason, status="no_result", **fields):
    result = dict(status=status, answer=official.MISSING, reason=reason, source_url=None,
                  fetched_at=None, checked_at=official.now(), refs={}, keywords=[])
    result.update(fields)
    return result


def answer(question, campus, semantic=None):
    q = re.sub(r"\s+", "", question)
    if re.search(r"密码|验证码|身份证|学号|手机号|账号|@|\d{6}|https?://", q, re.I):
        return missing("请移除身份信息，只询问公共服务规则。")
    if re.search(r"第四|第4|南馆|北馆|西校区|南校区|北校区|沙河|虚构|测试馆", q):
        return missing("借还指南仅列主校区、东校区和威海校区。")
    named = [c for c, alias in (("main", "主校区|主区馆|主馆"), ("east", "东校区|东区|东馆"),
                                ("weihai", "威海"), ("tangshan", "唐山"), ("xiongan", "雄安")) if re.search(alias, q)]
    if (named and campus not in named) or (len(named) > 1 and (
            set(named) - {"main", "east"} or not re.search("通借|通还|跨馆|跨校区", q))):
        return missing("请切换到问题对应的校区。")
    if re.search("个人借阅|个人预约|我的借阅|我的预约|我的欠费|我借了|我借的书|我预约的|我是否预约|查询本人|本人借阅|本人预约",q):
        return campus_access.reader_access(campus, bool(re.search("预约|座位|研讨",q)))
    if re.search("公开余座查询|公开座位查询|实时余座查询|实时座位查询",q):
        return campus_access.public_lookup(campus,"seats")
    if re.search("实时公开信息|实时公开馆务|实时开放时间|公开开放时间|公开馆务查询",q):
        if campus in ("main","east"):
            result=answer("自习室开放时间" if campus=="main" else "几点开门",campus,semantic)
            result["evidence_notice"]="本次核验官网公布的常规时间；不是当前开门状态。主校区不同区域时段可能不同，以公告为准。"
            return result
        return campus_access.public_lookup(campus,"overview" if re.search("公开信息|公开馆务",q) else "hours")
    if campus in ("weihai", "tangshan", "xiongan"):
        if re.search("实时|当前余|余座|空座|空位|入馆人|现在|今天|明天|剩余座|借期|续借|逾期|罚款|借几天|通借|通还|跨馆|跨校区|预约成功|借阅记录", q):
            return missing("该校区没有已核实的实时数据、个人业务或相应最新细则。", source_url=GUIDES[{"weihai":"W16", "tangshan":"T05", "xiongan":"X01"}[campus]]["url"], title="该校区公开入口或通知")
        if campus == "weihai" and re.search("节假日|假期|寒假|暑假|春节|国庆",q):
            return missing("假期时段未核实，以威海最新公告为准。",source_url="https://lib.wh.bjtu.edu.cn/zxxx/gg/index.htm",title="威海公告")
        if campus == "xiongan" and re.search("开放|开馆|借|预约|座位|自习|几点|启用|入馆|对外|开学|迎新",q):
            key="X03"
        else:
            hits={key:max((phrase for phrase in phrases if phrase in q), key=len, default="")
                  for key, phrases in COLLECTIONS[campus].items() if "notice" in GUIDES[key]}
            hits={k:v for k,v in hits.items() if v}
            key=choose_topic(q,hits) if hits else None
        if key:
            guide=GUIDES[key]
            return dict(status="ok", mode="published_guide", answer=guide["summary"], refs={key:guide["summary"]},
                checked_at=None, fetched_at=None, reviewed_on=guide["reviewed_on"], campus=campus,
                retrieval="phrase_tfidf", topic=key, source_url=guide["url"], title=guide["title"],
                keywords=[guide["terms"].split("|")[0]], evidence_notice=guide["notice"])
        if campus != "weihai":
            return missing("当前校区公开资料未覆盖该问题。")

    if re.search("空座|余座|剩座|空位|有座|差值|空余|入馆人|累计入馆|入馆量|入馆多少|可用座|有位置|有位子|座位数|多少个?座位|座位(占用|使用|情况|统计|总|还剩)|使用座位|实时座位|剩余座位|在用座位|^座位[？?]?$", q) and not re.search(
            "暂离|签到|监督|回签|违规|取消|规则|座位优先|占座|如何预约|怎么预约", q):
        if campus == "weihai" or named:
            return missing("威海未接入实时数据，首页统计范围未知，无法分校区查询。",
                           source_url=official.HOME, title="图书馆首页")
        data = official.snapshot()
        if "入馆" in q and data["status"] == "ok" and data["entries_today"] is None:
            return missing("未读取到累计入馆人数。", source_url=official.HOME,
                           title="图书馆首页", fetched_at=data["fetched_at"])
        return dict(data, keywords=["首页统计"], refs={})
    if re.search("在馆人数|放假|假期|寒假|暑假|节假日|国庆|春节|实时|今天|明天|临时闭馆|研讨|食堂|打印|停车|咖啡|无线网|校外|访客", q):
        return missing("没有匹配的专项公告或服务指南。")
    if re.search("自习室|阅览室|办证处|特藏|查新|短借", q) and campus == "east":
        return missing("东校区仅核实分馆开放时段，未核实该服务点。")
    if "自习室" in q and not re.search("几点|开|闭|关|在哪|位置|楼|层|时间|期末|时段|多久|暂离|签到|违规", q):
        return missing("没有匹配的自习室服务细则。")
    hits = {}
    for key, phrases in COLLECTIONS[campus].items():
        phrase = max((word for word in phrases if word in q), key=len, default=None)
        if phrase:
            hits[key] = phrase
    method = "phrase_tfidf"
    if not hits and semantic is not None:
        try:
            key = semantic.propose(q, campus)
        except Exception:
            return missing("本地语义检索不可用，基础检索未命中。", "unavailable")
        if key in COLLECTIONS[campus]:
            hits = {key: COLLECTIONS[campus][key][0]}
            method = "local_bge"
    if not hits:
        return missing("当前校区的已核验资料未覆盖该问题。")
    # Do not let a generic borrowing rule override a more specific service.
    if "B02" in hits:
        hits = {"B02": hits["B02"]}
    if "H01" in hits and any(k.startswith("H") and k != "H01" for k in hits):
        hits.pop("H01")
    if any(k.startswith("S") for k in hits):
        hits = {k: v for k, v in hits.items() if k.startswith("S")}
    if "续借" in q and "B13" in hits:
        hits = {k: v for k, v in hits.items() if k in ("B13", "B14", "B21")}
    if re.search("短借|短期外借|短期借阅", q):
        hits = {k: v for k, v in hits.items() if k.startswith("R")}
        if re.search("罚|逾期|超期", q) and campus == "main":
            hits = {"R03": "短借逾期"}
    if not hits:
        return missing("未找到该校区的细则。")
    keywords = sorted(set(hits.values()))
    key = choose_topic(q, hits)
    if key is None:
        return missing("有多个同等匹配的主题，请一次只问一项服务。")
    src = source(key)
    info = dict(retrieval=method, topic=key, source_url=src["url"], title=src["title"], keywords=keywords, campus=campus,
                reviewed_on=src["checked"])
    try:
        page = official.read(src["url"])
        info["fetched_at"] = official.now()
        body = official.section(page, key[0])
    except (OSError, ValueError, KeyError, TypeError, EOFError, official.HTTPException, RecursionError):
        return missing("官网读取失败或栏目无法确认。", "unavailable", **info)
    guide = GUIDES[key]
    if guide["url"] != src["url"] or not matches(body, guide):
        return missing("官网依据发生变化，待重新核验。", **info)
    summary = guide["summary"]
    return dict(status="ok", mode="retrieval", answer=summary, refs={key: summary}, checked_at=official.now(), **info)
