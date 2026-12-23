"""Public HTTP entry point for an isolated Render instance (not the desktop server)."""
from collections import deque
from http import HTTPStatus
from pathlib import Path
from threading import BoundedSemaphore, Lock
import json
import os
import re
import time

import library_bjtu as guides
from library_web import PAGE, POLICY, query

ROOT = Path(__file__).resolve().parent


def public_page():
    page = PAGE.decode("utf8")
    labels = {site: {k: guides.GUIDES[k]["terms"].split("|")[0] for k in items}
              for site,items in guides.COLLECTIONS.items()}
    js = (ROOT/"render_memory.js").read_text(encoding="utf8")
    js = js.replace("/*GUIDE_LABELS*/{}",json.dumps(labels,ensure_ascii=True).replace("<","\\u003c"))
    redirects = [
        ("同意本次读取官网公开首页，官网可见网络地址。", "同意由云服务读取官网公开首页；官网看到云服务的网络地址。"),
        ("问题仅在本机处理，请勿输入姓名、学号或密码。官网可见网络地址和所查栏目。", "问题将发送到本项目的 Render 云服务处理。请勿输入个人信息。官网只收到云服务对公开栏目的访问，不会收到提问原文。"),
        ("启用本机记忆（只保存馆务主题，不保存问题原文）", "启用此浏览器记忆（不发往云端，只保存馆务主题，不保存问题原文）"),
        (",reader:identity(localStorage,'wyq-reader-v1'),tab:identity(sessionStorage,'wyq-tab-v1')", ""),
        (" const r=await fetch('/memory',", " const r=await browserMemory("),
        ("</script>", js+"\n</script>"),
        ("本地服务不可用或请求超时", "云服务不可用或请求超时"),
    ]
    for src,dst in redirects:
        if page.count(src) != 1:
            raise RuntimeError("Public view template changed; review privacy notice and memory integration")
        page = page.replace(src,dst)
    return page.encode("utf8")


PUBLIC_PAGE = public_page()


class PublicApp:
    def __init__(self, hostname, limit=30):
        if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.onrender\.com",hostname):
            raise ValueError("Expected an assigned Render hostname")
        self.host = hostname
        self.times = deque()
        self.lock = Lock()
        self.gate = BoundedSemaphore(2)
        self.limit = limit

    def __call__(self,e,start):
        def reply(code,data,extra=()):
            html = isinstance(data,bytes)
            body = data if html else json.dumps(data,ensure_ascii=False).encode("utf8")
            headers=[("Content-Type",("text/html" if html else "application/json")+"; charset=utf-8"),
                     ("Content-Length",str(len(body))),("Cache-Control","no-store"),
                     ("Content-Security-Policy",POLICY),("Referrer-Policy","no-referrer"),
                     ("X-Frame-Options","DENY"),("X-Content-Type-Options","nosniff")]
            start(str(code)+" "+HTTPStatus(code).phrase,headers+list(extra))
            return [b"" if e["REQUEST_METHOD"]=="HEAD" else body]
        method,path=e["REQUEST_METHOD"],e["PATH_INFO"]
        if path=="/healthz" and method in ("GET","HEAD"):
            return reply(200,{"status":"ok"})
        if e.get("HTTP_HOST","").lower()!=self.host:
            return reply(403,{"error":"unexpected host"})
        if path=="/" and method in ("GET","HEAD"):
            return reply(200,PUBLIC_PAGE)
        if path not in ("/ask","/api/search","/api/metrics"):
            return reply(404,{"error":"not found"})
        if method!="POST":
            return reply(405,{"error":"POST required"},[("Allow","POST")])
        if e.get("HTTP_ORIGIN")!="https://"+self.host or e.get("CONTENT_TYPE","").partition(";")[0].strip()!="application/json":
            return reply(403,{"error":"same origin and JSON required"})
        try:
            n=int(e.get("CONTENT_LENGTH") or 0)
            if n<1 or n>4096:
                return reply(413,{"error":"invalid body length"})
            body=json.loads(e["wsgi.input"].read(n).decode("utf8"))
            if not isinstance(body,dict) or body.get("consent") is not True:
                return reply(403,{"error":"visitor consent required"})
        except (TypeError,ValueError,RecursionError):
            return reply(400,{"error":"invalid request"})
        def busy():
            return reply(429,{"status":"unavailable","answer":"服务忙，请稍后再试。","reason":"限流"},[("Retry-After","60")])
        with self.lock:
            now=time.monotonic()
            while self.times and self.times[0]<=now-60:
                self.times.popleft()
            if len(self.times)>=self.limit or not self.gate.acquire(blocking=False):
                return busy()
            self.times.append(now)
        try:
            code,result=query(path,body)
            return reply(int(code),result)
        except (ValueError,TypeError,RecursionError):
            return reply(400,{"error":"invalid request"})
        finally:
            self.gate.release()


def create_app():
    return PublicApp(os.environ["RENDER_EXTERNAL_HOSTNAME"])
