"""Change Radar: a local web UI over the HeadsUp briefing.

  python -m headsup.web [--store sqlite|hydradb] [--port 8765]
  python -m headsup.web --export ui/replay.json     # bake example briefings for the no-backend replay
  python -m headsup.web --host 0.0.0.0 --allow-origin https://headsup-graph.vercel.app   # hosted engine

GET /                 the page
GET /api/status       store, graph counts, change-pool size
POST /api/brief       {"task": "...", "max": 5} -> briefing JSON
GET /api/results      benchmark summaries from eval/

Hosted, the server is read-only: it answers briefings from the saved graph and never writes to it. Requests from
the origins passed with --allow-origin get CORS headers, and each client address is limited to a few briefings a
minute so one visitor cannot starve the others.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .brief import Briefing, brief
from .changes import graph_pool, stale_pool
from .codegraph import CodeGraph
from .store import ROOT, open_graph

UI = ROOT / "ui"
EXAMPLES = [
    "Add a `text_preview(html, n)` helper in django/utils/html.py that returns the first n characters of the "
    "tag-free text, reusing strip_tags.",
    "Show a confirmation count on the admin delete_selected action page for inline formsets.",
    "Make QuerySet.bulk_create() return primary keys on SQLite when update_conflicts is used.",
    "Change how Paginator.get_elided_page_range handles very small page counts.",
    "Make the template include tag name the missing template in its TemplateDoesNotExist error.",
    "Change how JSONField key transforms build their SQL on PostgreSQL.",
    "Make the auth password validators report every failure instead of stopping at the first.",
    "Change how the migration autodetector orders AddField and AlterField operations.",
    "Add a timeout option to EmailMessage.send() in django/core/mail/message.py.",
]


def to_json(b: Briefing, store: str) -> dict:
    tier_text = {0: "edits a symbol your task names", 1: "edits code within 2 calls of your task", 2: "weaker match"}
    return {
        "task": b.task, "store": store, "seconds": round(b.seconds, 2),
        "seeds": len(b.seeds), "unresolved": b.unresolved,
        "items": [{
            "key": it.change.key, "title": it.change.title, "team": it.change.team, "state": it.change.state,
            "score": round(it.score, 2), "tier": it.tier, "tier_text": it.label or tier_text[it.tier],
            "files": it.files[:6], "symbols": it.symbols[:8], "why": it.why,
        } for it in b.items],
        "suppressed": len(b.suppressed),
    }


def load_results() -> dict:
    out: dict = {}
    for name in ("layer1_sqlite", "layer1_sqlite_v2fix", "layer1_hydradb", "layer6_cceval"):
        p = ROOT / "eval" / "results" / f"{name}.json"
        if p.exists():
            out[name] = json.loads(p.read_text(encoding="utf-8"))
    p = ROOT / "eval" / "layer2" / "summary.json"
    if p.exists():
        out["layer2"] = json.loads(p.read_text(encoding="utf-8"))
    return out


class Engine:
    """Owns one event loop and one graph connection; requests run on it one at a time."""

    def __init__(self, store: str, counts: bool = True, **graph_args):
        """counts=False skips the full node count (about a minute on the Django graph); the hosted engine
        leaves it out so a cold start answers in seconds. Briefings are the same either way."""
        self.store = store
        self.loop = asyncio.new_event_loop()
        self.lock = threading.Lock()
        self.graph = open_graph(store, **graph_args)
        from .snapshot import prepared

        self.cg, cached_pool, _ = self.run(prepared(self.graph, self.graph._headsup_label, graph_pool))
        self.pool = cached_pool or stale_pool()
        self.status = {"store": store, "changes": len(self.pool), "declarations": len(self.cg.names),
                       "examples": EXAMPLES}
        if counts:
            c = self.run(self.graph.readiness()).counts
            self.status["counts"] = c if isinstance(c, dict) else str(c)

    def run(self, coro):
        with self.lock:
            return self.loop.run_until_complete(coro)

    def brief(self, task: str, max_items: int = 5) -> dict:
        return to_json(self.run(brief(self.cg, task, self.pool, max_items=max_items)), self.store)


class RateLimit:
    """At most `limit` requests per `window` seconds for each client address."""

    def __init__(self, limit: int = 20, window: float = 60.0):
        self.limit, self.window = limit, window
        self.hits: dict[str, deque] = {}
        self.lock = threading.Lock()

    def allow(self, client: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        with self.lock:
            q = self.hits.setdefault(client, deque())
            while q and now - q[0] >= self.window:
                q.popleft()
            if len(q) >= self.limit:
                return False
            q.append(now)
            if len(self.hits) > 10000:  # forget idle clients so the table stays small
                for k in [k for k, v in self.hits.items() if not v or now - v[-1] >= self.window]:
                    del self.hits[k]
            return True


def make_handler(engine: Engine, allow_origins: frozenset[str] = frozenset(), limiter: RateLimit | None = None):
    limiter = limiter or RateLimit()

    class H(BaseHTTPRequestHandler):
        def _cors(self) -> None:
            origin = self.headers.get("Origin", "")
            if origin and origin in allow_origins:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self._cors()
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, code: int = 200) -> None:
            self._send(code, json.dumps(obj).encode("utf-8"), "application/json")

        def _client(self) -> str:
            fwd = self.headers.get("X-Forwarded-For", "")
            return fwd.split(",")[0].strip() if fwd else self.client_address[0]

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            self._cors()
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Max-Age", "600")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path == "/api/status":
                return self._json(engine.status)
            if path == "/api/results":
                return self._json(load_results())
            name = "index.html" if path in ("/", "/index.html") else path.lstrip("/")
            f = (UI / name).resolve()
            if UI.resolve() not in f.parents or not f.is_file():
                return self._send(404, b"not found", "text/plain")
            ctype = {"html": "text/html", "js": "text/javascript", "css": "text/css", "json": "application/json",
                     "svg": "image/svg+xml"}.get(f.suffix.lstrip("."), "application/octet-stream")
            self._send(200, f.read_bytes(), ctype + "; charset=utf-8")

        def do_POST(self) -> None:
            if self.path.split("?", 1)[0] != "/api/brief":
                return self._send(404, b"not found", "text/plain")
            if not limiter.allow(self._client()):
                return self._json({"error": "Too many briefings from this address. Wait a minute and try again."}, 429)
            n = int(self.headers.get("Content-Length") or 0)
            if n > 20000:
                return self._json({"error": "task too long"}, 413)
            try:
                req = json.loads(self.rfile.read(n) or b"{}")
                task = str(req.get("task", "")).strip()[:4000]
                if not task:
                    return self._json({"error": "empty task"}, 400)
                self._json(engine.brief(task, max(1, min(10, int(req.get("max", 5))))))
            except Exception as exc:  # show the real error, never a fake result
                self._json({"error": f"{type(exc).__name__}: {exc}"}, 500)

        def log_message(self, *args) -> None:
            pass

    return H


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", default="sqlite", choices=["sqlite", "hydradb"])
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8765)))
    ap.add_argument("--host", default=os.environ.get("HEADSUP_HOST", "127.0.0.1"))
    ap.add_argument("--allow-origin", action="append", default=[],
                    help="origin allowed to call the API from a browser (repeatable)")
    ap.add_argument("--export")
    ap.add_argument("--prepare", action="store_true", help="build the startup snapshot, then exit")
    a = ap.parse_args()
    engine = Engine(a.store)
    if a.prepare:
        print(f"prepared: {engine.status['declarations']} declarations, {engine.status['changes']} changes")
        return
    if a.export:
        data = {"status": engine.status, "results": load_results(),
                "briefings": [engine.brief(t) for t in EXAMPLES]}
        Path(a.export).write_text(json.dumps(data, indent=1), encoding="utf-8")
        print(f"wrote {a.export}")
        return
    origins = frozenset(a.allow_origin + [o for o in os.environ.get("HEADSUP_ALLOW_ORIGINS", "").split(",") if o])
    srv = ThreadingHTTPServer((a.host, a.port), make_handler(engine, origins))
    print(f"Change Radar on http://{a.host}:{a.port}  (store={a.store})", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
