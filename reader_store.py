"""Opt-in local reader memory. Store only approved guide IDs, never reader text."""
from collections import OrderedDict
from pathlib import Path
from threading import RLock
from time import monotonic
from uuid import UUID
import json
import sqlite3


class ReaderStore:
    def __init__(self, directory, redis_client=None, chroma_client=None):
        self.dir = Path(directory)
        self.redis = redis_client
        self.favorites = None if chroma_client is None else chroma_client.get_or_create_collection("reader_favorites_v1", embedding_function=None)
        self.active = OrderedDict()
        self.lock = RLock()

    @staticmethod
    def identifier(value):
        if not isinstance(value, str) or len(value) != 36 or str(UUID(value)) != value:
            raise ValueError("invalid local identifier")
        return value

    def operate(self, data, allowed):
        r = self.identifier(data.get("reader"))
        t = self.identifier(data.get("tab"))
        campus = data.get("campus")
        if campus not in allowed:
            raise ValueError("invalid campus")
        k = f"bjtu:recent:{r}:{t}:{campus}"
        prefix = r + ":" + campus + ":"
        action, topic = data.get("action"), data.get("topic")
        if action not in {"list", "visit", "save", "forget", "reset", "clear"}:
            raise ValueError("invalid action")
        if action in {"visit", "save", "forget"} and topic not in allowed[campus]:
            raise ValueError("unknown guide")
        with self.lock:
            now = monotonic()
            while self.active and next(iter(self.active.values()))[0] <= now:
                self.active.popitem(last=False)
            if self.redis is not None:
                recent = json.loads(self.redis.get(k) or "[]")
            else:
                recent = self.active.get(k, (0, []))[1]
            if action == "visit":
                recent = ([topic] + [i for i in recent if i != topic])[:12]
                if self.redis is not None:
                    self.redis.setex(k, 1800, json.dumps(recent))
                else:
                    self.active[k] = (now + 1800, recent)
                    self.active.move_to_end(k)
                    while len(self.active) > 1024:
                        self.active.popitem(last=False)
            if action in {"clear", "reset"}:
                recent = []
                if self.redis is not None:
                    self.redis.delete(k)
                else:
                    self.active.pop(k, None)
            if self.favorites is not None:
                c = self.favorites
                group = {"scope":prefix}
                if action == "save":
                    c.upsert(ids=[prefix+topic], embeddings=[[1.]], metadatas=[{"scope":prefix, "topic":topic}])
                elif action == "forget":
                    c.delete(ids=[prefix+topic])
                elif action == "reset":
                    c.delete(where=group)
                saved = [row["topic"] for row in c.get(where=group,include=["metadatas"])["metadatas"]]
            else:
                self.dir.mkdir(parents=True, exist_ok=True)
                db = sqlite3.connect(self.dir / "reader.sqlite")
                try:
                    with db:
                        db.execute("create table if not exists fav(scope text, topic text, primary key(scope,topic))")
                        if action == "save":
                            db.execute("insert or ignore into fav values (?,?)", (prefix,topic))
                        elif action == "forget":
                            db.execute("delete from fav where scope=? and topic=?", (prefix,topic))
                        elif action == "reset":
                            db.execute("delete from fav where scope=?", (prefix,))
                        saved = [x[0] for x in db.execute("select topic from fav where scope=? order by topic",(prefix,))]
                finally:
                    db.close()
            return {"recent":[i for i in recent if i in allowed[campus]],"saved":sorted(i for i in saved if i in allowed[campus]),
                    "history_backend":"redis" if self.redis is not None else "ram",
                    "favorites_backend":"chroma" if self.favorites is not None else "sqlite"}
