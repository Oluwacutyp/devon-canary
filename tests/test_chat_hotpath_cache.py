import os, sys, tempfile, time, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class HotpathCache(unittest.TestCase):
    def test_valid_tz_cached_same_result(self):
        for tz in ("", "Africa/Lagos", "lagos", "not a place xyz", None, 3):
            self.assertEqual(app._valid_tz(tz), app._valid_tz_uncached(tz), tz)
            self.assertEqual(app._valid_tz(tz), app._valid_tz(tz), tz)
        self.assertIn("Africa/Lagos", app._VALID_TZ_CACHE)
    def test_sunset_paths_cached_copy(self):
        a=app._sunset_paths("a"*64, for_read=True)
        b=app._sunset_paths("a"*64, for_read=True)
        self.assertEqual(a,b); self.assertIsNot(a,b)
        a.append("mutated")
        self.assertNotIn("mutated", app._sunset_paths("a"*64, for_read=True))
        self.assertEqual(b, app._sunset_paths_uncached("a"*64, True))
    def test_facet_secret_cached_same_result(self):
        for t in ("acme", "api key is hunter2", "password hunter2", "gala"):
            self.assertEqual(app._facet_secret(t), app._facet_secret_uncached(t), t)
    def test_chat_still_works(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        sid=app.chat("my name is Ada")["state"]["session"]
        self.assertEqual(app.chat("tallage acme 100", sid)["tool"], "doors73.tallage")
        self.assertIn("refused", app.chat("tallage quitrent 100", sid)["tool"])
if __name__=="__main__": unittest.main()
