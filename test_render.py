"""WSGI application tests with synthetic data and no public network requests."""
from io import BytesIO
from unittest import TestCase, mock
import json

from render_app import PublicApp
import library_bjtu as guides
from test_release import page


class CloudTests(TestCase):
    def setUp(self):
        self.host = "preview-example.onrender.com"
        self.app = PublicApp(self.host)

    def call(self,path="/",method="GET",data=None,**kw):
        raw=json.dumps(data).encode()
        env={"PATH_INFO":path,"REQUEST_METHOD":method,"HTTP_HOST":self.host,
             "HTTP_ORIGIN":"https://"+self.host,"CONTENT_TYPE":"application/json",
             "wsgi.input":BytesIO(raw),"CONTENT_LENGTH":str(len(raw))}
        env.update(kw)
        result={}
        def start(status,headers):
            result.update(status=int(status.split()[0]), headers=dict(headers))
        body=b"".join(self.app(env,start))
        return result["status"],body

    def test_page_and_health(self):
        code,body=self.call()
        self.assertEqual(code,200)
        self.assertIn("发送到本项目的 Render 云服务".encode(),body)
        self.assertNotIn(b"fetch('/memory'",body)
        self.assertNotIn("问题仅在本机处理".encode(),body)
        self.assertEqual(self.call("/healthz")[0],200)
        self.assertEqual(self.call(method="HEAD")[1],b"")

    def test_guardrails(self):
        self.assertEqual(self.call("/memory","POST",{})[0],404)
        self.assertEqual(self.call(HTTP_HOST="elsewhere")[0],403)
        self.assertEqual(self.call("/ask","POST",{},HTTP_ORIGIN="https://elsewhere")[0],403)
        self.assertEqual(self.call("/ask","POST",{})[0],403)
        self.assertEqual(self.call("/ask","POST",{},CONTENT_LENGTH="5000")[0],413)

    def test_limited_and_uncovered(self):
        self.app=PublicApp(self.host,limit=1)
        args=dict(question="火星",campus="main",consent=True)
        with mock.patch("official.read",side_effect=AssertionError("unexpected network")):
            code,body=self.call("/ask","POST",args)
            self.assertEqual(code,200);self.assertNotEqual(json.loads(body)["status"],"ok")
            self.assertEqual(self.call("/ask","POST",args)[0],429)

    def test_live_path_with_synthetic_source(self):
        g=guides.GUIDES["B13"]
        fingerprint=guides.sha256(g["summary"].encode()).hexdigest()
        with mock.patch.dict(g,length=len(g["summary"]),sha256=fingerprint),mock.patch("official.read",return_value=page("B13")):
            code,body=self.call("/api/search","POST",dict(question="图书如何续借？",campus="main",consent=True))
        self.assertEqual(code,200)
        self.assertEqual(json.loads(body)["topic"],"B13")

    def test_unconfigured_host_fails_closed(self):
        with self.assertRaises(ValueError):
            PublicApp("localhost")
