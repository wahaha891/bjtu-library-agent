import unittest
from unittest.mock import patch
import library_bjtu as kb
class Campuses(unittest.TestCase):
    @patch("official.read",side_effect=AssertionError("unexpected live read"))
    def test_reviewed(self, read):
        for c,q,k in [("weihai","威海开放时间","W01"),("weihai","移动图书馆入口","W16"),("weihai","黄标外借","W07"),("tangshan","开放时间","T01"),("tangshan","占座","T03"),("tangshan","借书带出","T04"),("xiongan","建设进度","X01"),("xiongan","能预约座位吗","X03")]:
            a=kb.answer(q,c)
            self.assertEqual(a.get("topic"),k,a)
            self.assertEqual(a["mode"],"published_guide")
            self.assertIsNone(a["fetched_at"])
            self.assertTrue(a["evidence_notice"])
        for c,q in [("weihai","续借多少天"),("tangshan","实时空座"),("main","唐山开放时间"),("weihai","主校区开放"),("weihai","威海跟北京跨馆通还")]:
            self.assertNotEqual(kb.answer(q,c)["status"],"ok")
