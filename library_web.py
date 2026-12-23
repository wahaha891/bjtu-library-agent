"""Loopback-only HTTP adapter for the public guide and statistics APIs."""
import argparse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from reader_store import ReaderStore
from pathlib import Path
import webbrowser

import library_bjtu as guides
import official
from local_answer import LocalAnswer, enrich

BIND = ("127.0.0.1", 8764)
HOST = "{}:{}".format(*BIND)
URL = f"http://{HOST}"
PAGE = Path(__file__).with_name("library.html").read_bytes()
POLICY = ("default-src 'none'; connect-src 'self'; style-src 'unsafe-inline'; "
          "script-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")


def query(path, payload, model=None, semantic=None):
    if not isinstance(payload, dict) or payload.get("consent") is not True:
        return HTTPStatus.FORBIDDEN, guides.missing("请先同意本次官网访问。", "consent_required")
    if path == "/api/metrics":
        return HTTPStatus.OK, official.snapshot()
    question = payload.get("question")
    location = payload.get("campus")
    if not isinstance(location, str) or location not in guides.CAMPUSES:
        raise ValueError("campus")
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 200:
        raise ValueError("question")
    verified = (guides.answer(question.strip(), location) if semantic is None else guides.answer(question.strip(), location, semantic))
    return HTTPStatus.OK, enrich(verified, model)


class Library(BaseHTTPRequestHandler):
    def log_message(self, *args):
        # Never persist request paths, headers or reader text.
        return

    def reply(self, status, content):
        if isinstance(content, bytes):
            mime, raw = "text/html", content
        else:
            mime = "application/json"
            raw = json.dumps(content, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        headers = {
            "Content-Type": f"{mime}; charset=utf-8",
            "Content-Length": str(len(raw)),
            "Cache-Control": "no-store",
            "Content-Security-Policy": POLICY,
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
        }
        for name, value in headers.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.headers.get_all("Host") != [HOST]:
            self.send_error(HTTPStatus.FORBIDDEN)
        elif self.path != "/":
            self.send_error(HTTPStatus.NOT_FOUND)
        else:
            self.reply(HTTPStatus.OK, PAGE)

    def do_POST(self):
        valid = (
            self.path in {"/api/metrics", "/api/search", "/ask", "/memory"}
            and self.headers.get_all("Host") == [HOST]
            and self.headers.get_all("Origin") == [URL]
            and self.headers.get_content_type() == "application/json"
        )
        if not valid:
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        try:
            sizes = self.headers.get_all("Content-Length", [])
            if len(sizes) != 1 or "Transfer-Encoding" in self.headers:
                raise ValueError("body framing")
            count = int(sizes[0])
            if count < 1 or count > 4096:
                raise ValueError("length")
            payload = json.loads(self.rfile.read(count).decode("utf-8"))
            if self.path == "/memory":
                if not isinstance(payload, dict) or payload.get("consent") is not True:
                    result = (HTTPStatus.FORBIDDEN, {"error":"consent required"})
                else:
                    store = getattr(self.server, "memory", None)
                    if store is None:
                        result = (HTTPStatus.SERVICE_UNAVAILABLE, {"error":"memory unavailable"})
                    else:
                        try:
                            state = store.operate(payload, guides.COLLECTIONS)
                            items = set(state["saved"] + state["recent"])
                            state["topics"] = {k:guides.GUIDES[k]["terms"].split("|")[0] for k in items}
                            result = (HTTPStatus.OK,state)
                        except (ValueError, TypeError, KeyError):
                            raise ValueError("memory request")
                        except Exception:
                            result = (HTTPStatus.SERVICE_UNAVAILABLE, {"error":"local memory unavailable"})
            else:
                result = query(self.path, payload, getattr(self.server, "model", None), getattr(self.server, "semantic", None))
        except (ValueError, RecursionError):
            result = HTTPStatus.BAD_REQUEST, guides.missing("请检查校区、问题和请求格式。", "invalid")
        self.reply(*result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-open", action="store_true", help="Skip browser launch")
    parser.add_argument("--model", metavar="FILE.gguf", help="Optional local GGUF for sentence selection")
    parser.add_argument("--redis", action="store_true", help="Store 30-minute sessions in local Redis (127.0.0.1:6379)")
    parser.add_argument("--chroma", action="store_true", help="Store bookmarks in a separate local Chroma collection")
    parser.add_argument("--bge", metavar="LOCAL_DIR", help="Enable BGE ONNX retrieval using your local files and Chroma")
    options = parser.parse_args()
    data = Path(os.getenv("LOCALAPPDATA") or Path.home()/".local"/"share") / "BJTU-Library-Agent-Release"
    rc = cc = index = None
    if options.redis:
        import redis
        rc = redis.Redis(host="127.0.0.1", port=6379, socket_connect_timeout=2, socket_timeout=2)
        rc.ping()
    if options.chroma or options.bge:
        import chromadb
        from chromadb.config import Settings
        cc = chromadb.PersistentClient(path=str(data/"chroma"),settings=Settings(anonymized_telemetry=False))
    if options.bge:
        from semantic import Semantic
        index = Semantic(options.bge, cc, guides.GUIDES, guides.COLLECTIONS)
    with ThreadingHTTPServer(BIND, Library) as service:
        service.semantic = index
        service.memory = ReaderStore(data, rc, cc if options.chroma else None)
        service.model = None
        if options.model:
            try:
                service.model = LocalAnswer(options.model)
            except Exception as exc:
                print("未启用模型，使用检索摘要。", type(exc).__name__, flush=True)
        print(URL, flush=True)
        if not options.no_open:
            webbrowser.open_new_tab(URL)
        service.serve_forever()


if __name__ == "__main__":
    main()
