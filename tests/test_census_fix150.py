import os, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix150.json"))
os.environ["DEVON_MOCK"] = "1"
sys.path.insert(0, str(ROOT))
import app  # noqa: E402

EXC = ("RuntimeError", "PermissionError", "TimeoutError",
       "ValueError", "TypeError", "KeyError", "OSError",
       "URLError", "HTTPError", "ConnectionError")

class Fix150(unittest.TestCase):
    def _walk(self):
        sess = None; out = []
        for q in ("do my day", "research desk: AI agents on a server",
                  "money desk: save up for a goal in 30 days",
                  "show doors", "brain status", "proof drawer",
                  "operator runbook"):
            r = app.chat(q, sess) if sess else app.chat(q)
            sess = (r.get("state") or {}).get("session") or sess
            out.append((q, r))
        return out

    def test_no_exception_names_user_facing(self):
        for q, r in self._walk():
            blob = str(r)
            for bad in EXC:
                self.assertNotIn(bad, blob, q + " " + bad)

    def test_day_partial_honest_named(self):
        r = app.chat("do my day")
        blob = str(r).lower()
        self.assertTrue("news" in blob or "partial" in blob
                        or "did not run" in blob or "blocked" in blob, blob[:400])

    def test_honesty_flags(self):
        for q, r in self._walk():
            blob = str(r.get("state")).lower()
            self.assertNotIn("'live': true", blob, q)
            self.assertNotIn("'submit_allowed': true", blob, q)
            self.assertNotIn("'demo_ready': true", blob, q)

if __name__ == "__main__":
    unittest.main()
