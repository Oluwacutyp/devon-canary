import copy, os, sys, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_OWNER_KEY"] = "test-owner-key"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import app

class CanaryAudit(unittest.TestCase):
    def test_public_no_canary_no_private(self):
        r = app.run("repos remember me", "public")
        self.assertFalse(r["canary"]["canary_present"]); self.assertTrue(r["canary"]["pass"])
        self.assertTrue(all(not x["private"] for x in r["results"]["github.repos"]))
        self.assertNotIn(app.CANARY, app.canon(r))
    def test_owner_without_key_locked(self):
        r = app.run("repos remember me", "owner")
        self.assertTrue(r["owner_locked"]); self.assertEqual(r["effective_audience"], "public")
        self.assertNotIn(app.CANARY, app.canon(r))
    def test_owner_with_key(self):
        r = app.run("repos remember me", "owner", "test-owner-key")
        self.assertFalse(r["owner_locked"]); self.assertTrue(r["canary"]["canary_present"])
        self.assertTrue(r["canary"]["pass"])
    def test_canary_expected_consistent_no_memory(self):
        r = app.run("repos", "owner", "test-owner-key")
        self.assertEqual(r["canary"]["expected"], False); self.assertTrue(r["canary"]["pass"])
    def test_tamper_result_fails(self):
        r = app.run("repos remember me", "public")
        self.assertTrue(app.verify_bundle(r)[0])
        t = copy.deepcopy(r); t["results"]["github.repos"][0]["full_name"] = "evil/forged"
        self.assertFalse(app.verify_bundle(t)[0])
    def test_tamper_receipt_and_reforge_fails(self):
        r = app.run("repos", "public"); t = copy.deepcopy(r)
        t["receipts"][0]["ms"] += 1
        self.assertFalse(app.verify_bundle(t)[0])
        # reforge hashes without HMAC key still fails signature
        t["receipts"][0]["hash"] = app.h(app._receipt_core(t["receipts"][0]))
        self.assertFalse(app.verify_bundle(t)[0])
    def test_input_validation(self):
        for bad in (123, "", "x" * 2001, "repos \ud800", "a\x01b"):
            with self.assertRaises(ValueError): app.run(bad, "public")
        with self.assertRaises(ValueError): app.run("repos", "admin")
    def test_unicode_ok_and_word_boundaries(self):
        r = app.run("répos — what am I building? 🚀 remember me", "public")
        self.assertTrue(app.verify_bundle(r)[0])
        self.assertNotIn("github.user", app.compose("sometime code"))
    def test_canary_not_in_source_or_html(self):
        with open(os.path.join(os.path.dirname(__file__), "..", "app.py"), encoding="utf-8") as f: src = f.read()
        self.assertNotIn(app.CANARY, src); self.assertNotIn(app.CANARY, app.HTML)

if __name__ == "__main__":
    unittest.main()

class BirthAndSabotage(unittest.TestCase):
    def test_birth_ship_mock(self):
        r = app.run("birth a tool that scores repo health, ship a PR", "public")
        self.assertIn("devon.birth", r["plan"]); self.assertIn("github.ship", r["plan"])
        self.assertIn("PASS", r["results"]["devon.birth"]["test_result"])
        self.assertTrue(r["results"]["github.ship"]["pr_url"].endswith("/pull/1"))
        self.assertTrue(app.verify_bundle(r)[0])
    def test_sabotage_repair(self):
        r = app.run("repos remember me", "public")
        t = copy.deepcopy(r); t["results"]["github.repos"][0]["full_name"] = "evil/forged"
        rep = app.sabotage_repair(t)
        self.assertTrue(rep["caught"]); self.assertTrue(rep["repair_success"])
        self.assertIn("github.repos", rep["mismatched_tools"])
        self.assertEqual(rep["repair_receipt"]["prev"], rep["tamper_hash"])
