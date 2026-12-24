import unittest
from unittest.mock import patch
import campus_access as ca
import library_bjtu as kb

class Access(unittest.TestCase):
    @patch("campus_access.read_page",return_value="现藏书82万余册，阅览座位1500余个，周开馆112小时")
    def test_overview(self, read):
        a=kb.answer("实时公开信息","weihai")
        self.assertIn("112",a["answer"]);self.assertTrue(a["fetched_at"])
        self.assertIn("并非",a["evidence_notice"]);read.assert_called_once_with(ca.WH_HOME)
    @patch("campus_access.read_page",side_effect=OSError("TLS error"))
    def test_unreachable(self,read):
        a=kb.answer("实时开放时间","weihai")
        self.assertEqual(a["status"],"unavailable");self.assertIsNone(a["fetched_at"])
        read.assert_called_once_with(ca.WH_HOURS)
    @patch("campus_access.read_page",side_effect=AssertionError("must not fetch"))
    def test_reader_and_unknown_seats(self,read):
        for c in kb.CAMPUSES:
            for q in ("个人借阅","个人预约"):
                a=kb.answer(q,c);self.assertEqual(a["status"],"auth_required");self.assertFalse(a["refs"])
            self.assertNotEqual(kb.answer("我的学号123456 个人借阅",c)["status"],"auth_required")
        self.assertEqual(kb.answer("个人预约","weihai")["source_url"],ca.WH_BOOKING)
        self.assertEqual(kb.answer("公开余座查询","weihai")["status"],"unavailable")
        self.assertEqual(kb.answer("公开余座查询","tangshan")["status"],"unavailable")
        self.assertEqual(kb.answer("公开余座查询","xiongan")["status"],"unavailable")
        read.assert_not_called()
    @patch("official.snapshot",return_value={"status":"ok","fetched_at":"2026-12-24T02:00:00+08:00","answer":"官网差值100，统计范围未知。"})
    def test_no_campus_seat_claim(self,snap):
        for c in ("main","east"):
            a=kb.answer("公开余座查询",c)
            self.assertIn("无法确认所选校区",a["answer"])
            self.assertNotIn("used",a)
    def test_allowlist(self):
        for u in ("https://example.com/","https://127.0.0.1/","https://officalwechat.wh.bjtu.edu.cn:3380/mobile/"):
            with self.assertRaises(ValueError):ca.read_page(u)
