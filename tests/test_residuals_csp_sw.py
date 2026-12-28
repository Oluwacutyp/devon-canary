import os, sys, tempfile, threading, unittest, urllib.request
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
from http.server import ThreadingHTTPServer

class CspSw(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), app.H)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
    def get(self, path):
        with urllib.request.urlopen(
                f"http://127.0.0.1:{self.port}{path}", timeout=10) as r:
            return r.status, dict(r.headers), r.read().decode()
    def test_csp_allows_service_worker(self):
        code, headers, _ = self.get("/")
        self.assertEqual(code, 200)
        csp = headers.get("content-security-policy", "")
        # script-src without 'self' blocked /sw.js registration in
        # Chrome even with worker-src present; both must allow self.
        self.assertIn("script-src 'self'", csp)
        self.assertIn("worker-src 'self'", csp)
    def test_no_conflict_markers_in_html(self):
        self.assertNotIn(">>>>>>>", app.HTML)
        self.assertNotIn("<<<<<<<", app.HTML)
    def test_sw_js_served_as_javascript(self):
        code, headers, body = self.get("/sw.js")
        self.assertEqual(code, 200)
        self.assertIn("javascript", headers.get("content-type", ""))
        self.assertIn("addEventListener('push'", body.replace('"', "'"))

if __name__ == "__main__":
    unittest.main()
