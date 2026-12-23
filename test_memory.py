"""Synthetic reader isolation and backend routing tests (no external services)."""
import tempfile
import unittest
from uuid import uuid4
from pathlib import Path
from unittest.mock import MagicMock, patch

import library_bjtu as guide
from reader_store import ReaderStore


class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = ReaderStore(Path(self.tmp.name))
        self.ids = dict(reader=str(uuid4()), tab=str(uuid4()), campus="main")
        self.k = "B13"

    def perform(self, a, **kw):
        args = dict(self.ids, action=a, topic=self.k)
        args.update(kw)
        return self.db.operate(args, guide.COLLECTIONS)

    def test_history_ttl_and_scope(self):
        with patch("reader_store.monotonic", return_value=0):
            self.assertEqual(self.perform("visit")["recent"], [self.k])
            self.assertFalse(self.perform("list",tab=str(uuid4()))["recent"])
            self.assertFalse(self.perform("list",campus="east")["recent"])
        with patch("reader_store.monotonic", return_value=1801):
            self.assertFalse(self.perform("list")["recent"])

    def test_bookmarks_persist_and_isolate(self):
        self.perform("save")
        self.db = ReaderStore(Path(self.tmp.name))
        self.assertEqual(self.perform("list",tab=str(uuid4()))["saved"], [self.k])
        self.assertFalse(self.perform("list",reader=str(uuid4()))["saved"])
        self.assertFalse(self.perform("list",campus="east")["saved"])
        self.assertFalse(self.perform("forget")["saved"])

    def test_reset_and_validation(self):
        self.perform("visit"); self.perform("save")
        self.assertEqual(self.perform("clear")["saved"],[self.k])
        self.assertFalse(self.perform("reset")["saved"])
        for fields in [dict(topic="unverified"),dict(reader="foo"),dict(campus="none"),dict(tab=None)]:
            with self.assertRaises(ValueError):
                self.perform("save", **fields)

    def test_redis_contract(self):
        rc = MagicMock()
        rc.get.return_value = None
        self.db = ReaderStore(Path(self.tmp.name),redis_client=rc)
        self.assertEqual(self.perform("visit")["history_backend"],"redis")
        self.assertEqual(rc.setex.call_args.args[1],1800)
        rc.get.return_value = '["B13"]'
        self.assertEqual(self.perform("list")["recent"],["B13"])
        self.perform("clear")
        rc.delete.assert_called_once()

    def test_semantic_still_requires_verified_source(self):
        idx = MagicMock()
        idx.propose.return_value = "B13"
        with patch("official.read", return_value="changed"):
            self.assertNotEqual(guide.answer("想再拿着那本书一阵子","main",idx)["status"],"ok")
        idx.propose.return_value = None
        with patch("official.read", side_effect=AssertionError("network")):
            self.assertNotEqual(guide.answer("没有收录的事项","main",idx)["status"],"ok")
