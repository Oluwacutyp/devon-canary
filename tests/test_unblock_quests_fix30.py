"""fix30: 402 unblock package executable + Jianghu world quests."""
import importlib.util, io, json, os, pathlib, sys, unittest, urllib.error
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import jianghu as J

def _unblock():
    spec = importlib.util.spec_from_file_location(
        "devon_unblock_fix30", ROOT / "tools" / "unblock.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

class _Resp:
    def __init__(self, url, body=b"{}", code=200):
        self._url, self._body, self.status = url, body, code
    def read(self, n=-1): return self._body[:n] if n > 0 else self._body
    def geturl(self): return self._url
    def __enter__(self): return self
    def __exit__(self, *a): return False

ACT = {"name": "Adaeze", "path": "cultivation", "district": "Yaba",
       "state": "active", "xp": 500}

class UnblockFix30(unittest.TestCase):
    def test_gate_blocked_402_zero_live_claim(self):
        ub = _unblock()
        def opener(req, timeout=30):
            raise urllib.error.HTTPError(req.full_url, 402, "x", {},
                                         io.BytesIO(b"{}"))
        r = ub.run_unblock("https://devon-canary-camdj.sprites.app",
                           "a" * 40, opener=opener)
        self.assertEqual(r["verdict"], "blocked_hosting_gate")
        self.assertFalse(r["gate_clear"]); self.assertFalse(r["live_proven"])
        self.assertIsNone(r["previous_build"])
        self.assertIn("DEVON_BUILD_SHA", r["env_names"])
        self.assertTrue(any("rollback" in s for s in r["steps"]))
        blob = json.dumps(r).lower()
        for bad in ("trial", "payment method", "card"):
            self.assertNotIn(bad, blob)
    def test_gate_clear_records_previous_and_stamp_match(self):
        ub = _unblock(); prev, exp = "b" * 40, "a" * 40
        def opener(req, timeout=30):
            if req.full_url.endswith("/api/health"):
                return _Resp(req.full_url, json.dumps(
                    {"ok": True, "build_sha": prev,
                     "build_exact": True, "mock": False}).encode())
            return _Resp(req.full_url, b"ok")
        r = ub.run_unblock("https://devon-canary-camdj.sprites.app",
                           exp, opener=opener)
        self.assertTrue(r["gate_clear"])
        self.assertEqual(r["previous_build"], prev)
        self.assertEqual(r["rollback_target"], prev)
        self.assertEqual(r["verdict"], "gate_clear_stamp_mismatch")
        self.assertFalse(r["live_proven"])
        r2 = ub.run_unblock("https://devon-canary-camdj.sprites.app",
                            prev, opener=opener)
        self.assertEqual(r2["verdict"], "gate_clear_stamp_match")
    def test_bad_input_refused(self):
        ub = _unblock()
        with self.assertRaises(ValueError):
            ub.run_unblock("http://example.com", "a" * 40)
        with self.assertRaises(ValueError):
            ub.run_unblock("https://example.com", "short")

class WorldQuestsFix30(unittest.TestCase):
    def test_board_from_world_state(self):
        r = J.jianghu_action("quests", dict(ACT))
        self.assertTrue(r["ok"], r)
        qs = r["quests"]; self.assertGreaterEqual(len(qs), 3)
        for q in qs:
            self.assertIn(q["kind"], J.QUEST_KINDS + ["temper", "return", "awaken", "begin",
                                                      "attribute"])  # fix33 board kind
            self.assertIn("stress_cost", q); self.assertIn("source", q)
            self.assertIn("affordable", q); self.assertTrue(q["id"])
        # missing equipment slots surface as a quest source
        self.assertTrue(any("equipment" in q["source"] for q in qs), qs)
        # deterministic from saved state
        r2 = J.jianghu_action("quests", dict(ACT))
        self.assertEqual([q["id"] for q in qs],
                         [q["id"] for q in r2["quests"]])
    def test_strained_board_offers_recovery_first(self):
        ch = J.jianghu_action("character", dict(ACT))["character"]
        r = J.jianghu_action("quests", dict(
            ACT, stress=ch["constitution"] * 4 // 5))
        self.assertTrue(r["ok"], r)
        self.assertIn("strained", r["quests"][0]["source"])
        self.assertLessEqual(r["quests"][0]["stress_cost"], 6)
    def test_seclusion_banked_board_offers_temper(self):
        r = J.jianghu_action("world_quests", dict(
            ACT, state="seclusion", banked_xp=200))
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["quests"][0]["kind"], "temper")
    def test_decide_accept_reward_and_constitution_gate(self):
        r = J.jianghu_action("decide", dict(ACT, choice="accept",
                                            kind="deliver"))
        self.assertTrue(r["ok"], r)
        self.assertGreater(r["xp_gained"] + r["xp_banked"], 25)
        self.assertEqual(r["character"]["stress"],
                         J.QUEST_STRESS["deliver"])
        ch = J.jianghu_action("character", dict(ACT))["character"]
        r2 = J.jianghu_action("decide", dict(
            ACT, choice="accept", kind="duel",
            stress=ch["constitution"] - 1))
        self.assertFalse(r2["ok"]); self.assertIn("constitution",
                                                 r2["reason"])

if __name__ == "__main__":
    unittest.main()
