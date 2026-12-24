"""Allowlisted public page checks and reader self-service handoff. No login client."""
import re
from urllib.request import build_opener
from urllib.error import URLError
import official

WH_HOME = "https://wh.bjtu.edu.cn/xqgk/adminservices/library/index.htm"
WH_HOURS = "https://lib.wh.bjtu.edu.cn/bggk/kgsj/index.htm"
WH_LIBRARY = "https://lib.wh.bjtu.edu.cn/"
WH_BOOKING = "https://officalwechat.wh.bjtu.edu.cn:3380/mobile/#/"
TS_NOTICE = "http://tangshan.bjtu.edu.cn/tsg/1813.jhtml"
TS_NEWS = "http://tangshan.bjtu.edu.cn/tsg/index.jhtml"
XA_NEWS = "https://news.bjtu.edu.cn/info/1044/51634.htm"
PUBLIC_PAGES = frozenset({WH_HOME, WH_HOURS, TS_NOTICE, XA_NEWS})

def read_page(url):
    if url not in PUBLIC_PAGES:
        raise ValueError("not allowlisted")
    # HTTP is only used for the published Tangshan notice: no credential,
    # no reader data, and no transport-authenticated or live status claim.
    with build_opener(official.NoRedirect).open(url, timeout=8) as response:
        if response.status != 200 or response.geturl() != url:
            raise ValueError("unexpected response")
        raw = response.read(2_000_001)
        if len(raw)>2_000_000:
            raise ValueError("page too large")
        return official.Text(raw.decode("utf8")).text

def output(campus, answer, url, title, *, mode="public_page", status="ok", fetched=None, notice="", reason=None):
    return dict(campus=campus, mode=mode, status=status, answer=answer,
                reason=reason, source_url=url, title=title, fetched_at=fetched,
                checked_at=official.now() if mode=="public_page" else None,
                evidence_notice=notice, refs={}, keywords=["公开资料"] if mode=="public_page" else [])

def reader_access(campus, booking):
    if campus in ("main","east"):
        msg = ("请从图书馆官网进入座位预约，由本人登录核对预约记录。" if booking else
               "请在图书馆官网选择“我的图书馆”→“我的借阅”，由本人登录查看与续借。")
        url,title=official.HOME,"北交大图书馆官网"
    elif campus=="weihai":
        if booking:
            msg,url,title=("该校区资源预约系统要求本人账号、密码和验证码，也可通过企业微信统一资源预约查询。请在馆方系统自行登录。",
                           WH_BOOKING,"威海资源预约系统")
        else:
            msg,url,title=("馆方主页设“我的图书馆”入口。威海图书馆旧域名的 HTTPS 证书曾无法验证，请从学校威海校区官网进入并确保连接安全；无法确认本助手可取得个人借阅记录。",
                           WH_HOME,"威海校区官网图书馆介绍")
    elif campus=="tangshan":
        msg,url,title=("未确认唐山研究院提供联网个人借阅或预约记录系统；二层阅览室按到场选座规则。请查看研究院通知或联系馆员。",
                       TS_NEWS,"唐山研究院通知")
    else:
        msg,url,title=("雄安综合图书馆开放及个人业务系统尚未核实。无法提供个人借阅或预约。",
                       XA_NEWS,"雄安校区建设报道")
    return output(campus,msg,url,title,mode="reader_handoff",status="auth_required",
                  reason="个人业务 · 官网办理",
                  notice="本站不收集密码、验证码、学号或馆务账号，不代登录，也不接收个人借阅和预约数据。当前没有已核实的第三方读者授权接口。")

def public_lookup(campus, kind):
    if kind=="seats":
        if campus in ("main","east"):
            v=official.snapshot()
            if v["status"]=="ok":
                return output(campus,"无法确认所选校区的可预约余座。"+v["answer"],
                              official.HOME,"图书馆首页公开统计",fetched=v["fetched_at"],
                              notice="这是来源页面的总量和差值，不是该校区余座或预约名额；官网统计时间和校区范围未注明。")
            return output(campus,"官网公开统计暂不可读，无法确认校区余座。",
                          official.HOME,"图书馆首页",status="unavailable",reason="公开数据暂不可用",
                          fetched=v.get("fetched_at"))
        url,title={"weihai":(WH_BOOKING,"威海资源预约入口"),"tangshan":(TS_NEWS,"唐山研究院通知"),"xiongan":(XA_NEWS,"雄安建设报道")}[campus]
        return output(campus,"尚无已核实的匿名公开实时余座数据，不能给出数值。",url,title,status="unavailable",
                      reason="该校区无公开余座来源",notice="如有个人预约请在馆方系统自行登录。")
    if campus in ("main","east"):
        # The caller performs the existing live source fingerprint check.
        raise ValueError("use reviewed main/east opening route")
    url,title={"weihai":(WH_HOURS,"威海开馆时间"),"tangshan":(TS_NOTICE,"唐山阅览室开放通知"),"xiongan":(XA_NEWS,"雄安校区建设报道")}[campus]
    if campus=="weihai" and kind=="overview":
        url,title=WH_HOME,"威海校区官网图书馆介绍"
    try:
        body=read_page(url)
        fetched=official.now()
        if campus=="weihai" and kind=="overview":
            week=re.search(r"周开馆\s*(\d{1,3})\s*小时",body)
            seats=re.search(r"阅览座位\s*(\d{1,5})\s*余个",body)
            if not week or not seats or int(week[1])>168 or not 1<=int(seats[1])<=20000:
                raise ValueError("overview evidence missing")
            summary=f"威海校区官网馆情介绍列出的周开馆总时长为 {week[1]} 小时、阅览座位约 {seats[1]} 余个。"
            note="为本次读取的公开馆情介绍，并非当前在馆人数、可预约余座或今日开闭馆状态。"
        elif campus=="weihai":
            flat=re.sub(r"\s+","",body)
            if not all(s in flat for s in ("自习室","104室","7:00-22:00","服务台","8:00-22:00","法定节假日另行通知")):
                raise ValueError("opening evidence changed")
            summary="本次读取的公开时间表列：104室自习区7:00–22:00，服务台8:00–22:00。节假日另行通知。"
            note="这是公布的常规安排，不保证今日实际开门；临时调整以馆方公告为准。"
        elif campus=="tangshan":
            flat=re.sub(r"\s+","",body)
            if not all(s in flat for s in ("2025-10-29","全天24小时开放","节假日及寒暑假开放时间另行通知","图书馆二层阅览室","仅供本院师生")):
                raise ValueError("notice evidence changed")
            summary="本次读到2025年10月29日的公告：唐山研究院二层阅览室常规24小时开放，仅本院师生，假期另发通知。"
            note="公开 HTTP 通知为非加密来源，仅供参考；不是当前开门状态，也不保证当日有效。"
        else:
            if not all(s in body for s in ("2026-04-13","第三组团","综合图书馆")):
                raise ValueError("construction evidence changed")
            summary="本次核对的2026年4月13日学校报道说明，综合图书馆属于雄安一期第三组团建设项目；不是开放通知。"
            note="学校建设报道并不代表开馆，当前开放时间、借阅、预约和余座无可核验来源。"
        return output(campus,summary,url,title,fetched=fetched,notice=note)
    except (OSError, ValueError, UnicodeError, official.HTTPException):
        fallback={"weihai":"已有公开索引资料，但开馆页此前证书域名不匹配。未关闭证书校验，不能断言实时开放。请通过学校官网向馆方核实。",
                  "tangshan":"此前读到二层阅览室在常规安排下全天开放；本次未能核实通知，不保证今日开放。",
                  "xiongan":"雄安仅有建设报道的已发布资料，本次未能核实页面，也无开放时间数据。"}[campus]
        return output(campus,fallback,url,title,status="unavailable",reason="实时页面未核实",
                      notice="历史依据请用校区普通馆务查询查看；不提供推测的实时数值。")
