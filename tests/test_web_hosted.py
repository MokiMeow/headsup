"""The hosted engine: per-client rate limit, CORS only for allowed origins, bounded requests."""
from __future__ import annotations

import json
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import patch

import pytest

# The handler runs on FakeEngine below, so SelfGraph is only needed to import the module. Stub it, as conftest does,
# so these tests also run in CI, where SelfGraph is not installed.
with patch.dict(sys.modules, {"selfgraph": SimpleNamespace(SelfGraph=object)}):
    from headsup.web import RateLimit, make_handler


def test_rate_limit_per_client_and_window():
    rl = RateLimit(limit=2, window=60)
    assert rl.allow("a", now=0) and rl.allow("a", now=1)
    assert not rl.allow("a", now=2)
    assert rl.allow("b", now=2)  # other clients are not affected
    assert rl.allow("a", now=61)  # the window slides


class FakeEngine:
    status = {"store": "sqlite", "declarations": 1, "changes": 0, "examples": []}

    def __init__(self):
        self.calls = []

    def brief(self, task, max_items=5):
        self.calls.append((task, max_items))
        return {"task": task, "items": [], "max": max_items}


@pytest.fixture
def server():
    eng = FakeEngine()
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(eng, frozenset({"https://site.example"}),
                                                            RateLimit(limit=3, window=60)))
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}", eng
    srv.shutdown()


def call(url, method="GET", body=None, origin=None):
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None)
    req.add_header("Content-Type", "application/json")
    if origin:
        req.add_header("Origin", origin)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def test_cors_only_for_allowed_origin(server):
    base, _ = server
    _, h, _ = call(base + "/api/status", origin="https://site.example")
    assert h.get("Access-Control-Allow-Origin") == "https://site.example"
    _, h, _ = call(base + "/api/status", origin="https://evil.example")
    assert "Access-Control-Allow-Origin" not in h
    code, h, _ = call(base + "/api/brief", method="OPTIONS", origin="https://site.example")
    assert code == 204 and "POST" in h.get("Access-Control-Allow-Methods", "")


def test_brief_clamps_max_and_rate_limits(server):
    base, eng = server
    code, _, body = call(base + "/api/brief", "POST", {"task": "x", "max": 999})
    assert code == 200 and json.loads(body)["max"] == 10
    assert call(base + "/api/brief", "POST", {"task": "y", "max": 0})[0] == 200
    assert eng.calls[-1][1] == 1
    assert call(base + "/api/brief", "POST", {"task": "z"})[0] == 200
    code, _, body = call(base + "/api/brief", "POST", {"task": "w"})
    assert code == 429 and "error" in json.loads(body)
    assert len(eng.calls) == 3


def test_empty_task_rejected(server):
    base, _ = server
    assert call(base + "/api/brief", "POST", {"task": "  "})[0] == 400


def test_query_string_ignored(server):
    base, _ = server
    code, _, body = call(base + "/api/status?nocache=1")
    assert code == 200 and json.loads(body)["store"] == "sqlite"
    assert call(base + "/api/brief?x=1", "POST", {"task": "q"})[0] == 200
