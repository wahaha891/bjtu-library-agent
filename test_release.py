"""Offline regression tests. No public network calls."""
import http.client
import json
import threading
import unittest
from unittest.mock import Mock, patch
import local_answer

import library_bjtu as kb
import library_web as web
import official


def page(key):
    title, uid = official.PAGES[key[0]]
    return "var classifyData = " + json.dumps({
        "name": title, "publicId": uid, "introduction": kb.GUIDES[key]["summary"]})


class Release(unittest.TestCase):
    def setUp(self):
        # Use synthetic document bodies, never a saved copy of the official pages.
        fake = {k: dict(g, length=len(g["summary"]), sha256=kb.sha256(g["summary"].encode()).hexdigest())
                for k, g in kb.GUIDES.items() if "notice" not in g}
        fake.update({k:g for k,g in kb.GUIDES.items() if "notice" in g})
        guides = patch.object(kb, "GUIDES", fake)
        guides.start()
        self.addCleanup(guides.stop)
        self.original_read = official.read
        mock = patch("official.read", side_effect=AssertionError("unexpected read"))
        self.read = mock.start()
        self.addCleanup(mock.stop)

    def test_quotes_and_scopes(self):
        self.assertEqual(len(kb.ROWS), 74)
        for key, area, terms, quote in kb.ROWS:
            with self.subTest(key=key):
                if "notice" in kb.GUIDES[key]:
                    continue
                self.assertEqual(official.section(page(key), key[0]), quote)
                self.assertIn(key[0], official.PAGES)
                self.assertNotIn("北馆", quote)
                self.assertNotIn("南馆", quote)
        self.assertEqual(len(kb.COLLECTIONS["weihai"]), 17)

    def test_queries(self):
        for campus, question, key in [
            ("main", "图书如何续借？", "B13"), ("main", "主校区自习室开放时间", "H01"),
            ("main", "座位暂离多久", "S03"), ("east", "东校区几点开门", "H02"),
            ("main", "阅览室短借逾期费", "R03"), ("main", "第一阅览室开放时间", "H03"),
            ("weihai", "威海校区主要面向哪些人？", "B01"), ("main", "图书馆有几个馆", "B01"),
            ("east", "主校区与东校区可以通还吗", "B02"), ("main", "本科生可以借几本", "B07"),
        ]:
            with self.subTest(question=question):
                self.read.side_effect = [page(key)]
                result = kb.answer(question, campus)
                self.assertEqual(result["status"], "ok", result)
                self.assertEqual(result["refs"], {key: kb.GUIDES[key]["summary"]})
                self.assertTrue(result["fetched_at"] and result["checked_at"])
                self.assertEqual(self.read.call_args.args, (kb.source(key)["url"],))

    def test_abstention(self):
        for campus, q in [("main", "第四馆几点开"), ("east", "主校区开放时间"),
                          ("weihai", "空座还有多少"), ("main", "我的学号123456，怎么续借"),
                          ("main", "北馆几点关门"),
                          ("main", "主校区实时座位数"), ("main", "火星"), ("main", "座位收费多少"),
                          ("east", "东校区自习室开放时间"), ("main", "南馆借期")]:
            self.assertEqual(kb.answer(q, campus)["answer"], official.MISSING)
        self.read.assert_not_called()

    def test_changed_or_unreachable(self):
        for response in [TimeoutError(), OSError(), "<html>login</html>", page("H01"), page("B15")]:
            self.read.side_effect = [response]
            result = kb.answer("续借", "main")
            self.assertEqual(result["answer"], official.MISSING)
            self.assertFalse(result["refs"])

    def test_metrics(self):
        shell = "var previewUrl = '/mhssr2/?p=abc&w=def&v=ghi'"
        text = "当前使用座位 945 总座位数 1041 今日累计入馆人数： 4868"
        self.read.side_effect = [shell, text]
        result = kb.answer("当前使用座位数", "main")
        self.assertEqual((result["used"], result["total"], result["entries_today"]), (945, 1041, 4868))
        self.assertIsNone(result["observed_at"])
        self.assertEqual(result["difference"], 96)
        self.assertIn("不保证可预约", result["answer"])
        self.assertTrue(result["fetched_at"])
        self.assertEqual(result["source_url"], official.HOME)
        for used in (0, 1041):
            self.read.side_effect = [shell, f"当前使用座位 {used} 总座位数 1041"]
            result = kb.answer("还有空座吗", "main")
            self.assertEqual(result["difference"], 1041-used)
            self.assertIsNone(result["entries_today"])
        for bad in ["945 / 1041 4868", text + " " + text, text.replace("1041", "0"),
                    text.replace("1041", "1041.5"), text.replace("945", "-1"), text.replace("945", "1200"), text.replace("使用", "空闲"), TimeoutError()]:
            self.read.side_effect = [shell, bad]
            result = official.snapshot()
            self.assertIsNone(result["used"])
            self.assertIsNone(result["difference"])
            self.assertEqual(result["answer"], official.MISSING)

    def test_source_integrity(self):
        for key, guide in kb.GUIDES.items():
            self.assertEqual(guide["url"], kb.source(key)["url"])
            self.assertIn(guide["reviewed_on"], ("2026-12-23","2026-12-24"))
        self.read.side_effect = [page("B13").replace("30", "31")]
        self.assertEqual(kb.answer("续借", "main")["answer"], official.MISSING)

    def test_url_policy(self):
        for bad in ["http://lib.bjtu.edu.cn/", "https://lib.wh.bjtu.edu.cn/",
                    "https://lib.bjtu.edu.cn.evil.invalid/", official.HOME + "login"]:
            with self.assertRaises(ValueError):
                self.original_read(bad)
        self.assertIsNone(official.NoRedirect().redirect_request())
        self.read.side_effect = ["var previewUrl = '/mhssr2/?p=a&w=b&v=c&unexpected=x'"]
        self.assertEqual(official.snapshot()["status"], "unavailable")
        self.read.assert_called_once_with(official.HOME)

    def test_ranking(self):
        self.assertEqual(kb.choose_topic("续借顺延，操作日", {"B13": "续借", "H01": "时间"}), "B13")
        self.assertIsNone(kb.choose_topic("?", {"B13": "续借", "H01": "时间"}))

    def test_local_model_contract(self):
        self.read.side_effect = [page("B13")]
        payload = {"question": "请帮我查一下图书续借", "campus": "main", "consent": True}
        summary = kb.GUIDES["B13"]["summary"]
        excerpt = summary.split("。")[0] + "。"
        model = Mock(return_value=excerpt)
        status, data = web.query("/ask", payload, model)
        self.assertEqual(status, 200)
        self.assertEqual(data["mode"], "model_extract")
        self.assertEqual(data["answer"], excerpt)
        self.assertEqual(data["refs"], {"B13": summary})
        self.assertEqual(data["source_url"], kb.source("B13")["url"])
        model.assert_called_once_with(["续借"], summary)

    def test_model_fallback(self):
        self.read.side_effect = [page("B13")]
        data = kb.answer("如何续借", "main")
        for model in (None, Mock(return_value="凭空添加的说法。"), Mock(side_effect=RuntimeError())):
            reply = local_answer.enrich(data, model)
            self.assertEqual(reply["mode"], "retrieval")
            self.assertEqual(reply["answer"], kb.GUIDES["B13"]["summary"])
        with self.assertRaises(ValueError):
            local_answer.LocalAnswer("nonexistent-file.gguf")

    def test_model_needs_evidence(self):
        model = Mock()
        self.read.side_effect = [TimeoutError()]
        payload = {"consent": True, "campus": "main", "question": "如何续借"}
        self.assertEqual(web.query("/ask", payload, model)[1]["answer"], official.MISSING)
        self.assertEqual(web.query("/ask", {}, model)[0], 403)
        model.assert_not_called()

    def test_semantic_failure_is_not_an_answer(self):
        encoder = Mock()
        encoder.propose.side_effect = RuntimeError()
        data = kb.answer("抽象未知问题", "main", encoder)
        self.assertEqual(data["answer"], official.MISSING)
        self.assertEqual(data["status"], "unavailable")
        self.read.assert_not_called()

    def test_optional_models_do_not_block_startup(self):
        with patch.dict("sys.modules", {"chromadb": None}), patch.object(web, "ThreadingHTTPServer") as server, \
             patch("sys.argv", ["library_web.py", "--no-open", "--bge", "absent", "--model", "absent.gguf"]):
            web.main()
            instance = server.return_value.__enter__.return_value
            instance.serve_forever.assert_called_once()
            self.assertIsNone(instance.semantic)
            self.assertIsNone(instance.model)

    def test_api(self):
        with web.ThreadingHTTPServer(("127.0.0.1", 0), web.Library) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            def post(payload, endpoint="/api/search"):
                conn = http.client.HTTPConnection(*server.server_address, timeout=4)
                conn.request("POST", endpoint, json.dumps(payload),
                             {"Origin": web.URL, "Host": web.HOST, "Content-Type": "application/json"})
                r = conn.getresponse()
                result = r.status, json.loads(r.read())
                conn.close()
                return result
            try:
                data = dict(campus="main", question="图书续借")
                for path in ("/api/search", "/ask", "/api/metrics"):
                    self.assertEqual(post(data, path)[0], 403)
                self.assertEqual(post(dict(data, campus="demo", consent=True))[0], 400)
                self.read.assert_not_called()
                self.read.side_effect = [page("B13"), TimeoutError()]
                data["consent"] = True
                self.assertEqual(post(data)[1]["refs"]["B13"], kb.GUIDES["B13"]["summary"])
                self.assertEqual(post(data, "/ask")[1]["status"], "unavailable")
            finally:
                server.shutdown()


if __name__ == "__main__":
    unittest.main()
