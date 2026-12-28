import gzip, json, os, sys, threading, urllib.request, urllib.error
os.environ.setdefault("DEVON_MOCK", "1")
os.environ.setdefault("DEVON_HOME", "/tmp/devon-perf-test-home.json")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import app
from http.server import ThreadingHTTPServer

def _serve():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), app.H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"

def test_gzip_etag_304_and_cache():
    srv, base = _serve()
    try:
        req = urllib.request.Request(base + "/", headers={"Accept-Encoding": "gzip"})
        r = urllib.request.urlopen(req); body = r.read()
        assert r.headers.get("Content-Encoding") == "gzip"
        assert len(body) < len(app.HTML.encode()) * 0.45
        assert gzip.decompress(body).decode() == app.HTML
        etag = r.headers.get("ETag"); assert etag
        assert "no-cache" in r.headers.get("Cache-Control", "")
        req2 = urllib.request.Request(base + "/", headers={"If-None-Match": etag, "Accept-Encoding": "gzip"})
        try:
            urllib.request.urlopen(req2); assert False, "expected 304"
        except urllib.error.HTTPError as e:
            assert e.code == 304 and e.read() == b""
    finally: srv.shutdown()

def test_keepalive_and_lite_health_and_perf_stats():
    assert app.H.protocol_version == "HTTP/1.1"
    srv, base = _serve()
    try:
        r = urllib.request.urlopen(base + "/api/health?lite=1")
        d = json.loads(r.read())
        assert d["ok"] and d["perf"] == "gzip+etag+keepalive+lite-health-v1"
        assert len(json.dumps(d)) < 600
        assert r.headers.get("Cache-Control") == "no-store"
        d2 = json.loads(urllib.request.urlopen(base + "/api/health").read())
        assert d2["perf_stats"]["requests"] >= 1
        assert "p95_ms" in d2["perf_stats"] and "uptime_s" in d2["perf_stats"]
    finally: srv.shutdown()

def test_backup_restore_drill():
    out = app.backup_drill()
    assert out["ok"] and out["restored_scopes"] >= 0 and out["sha256"]
    assert "secret" not in json.dumps(out).lower()
