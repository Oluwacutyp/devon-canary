"""fix97: consolidated Breaker re-verdict residuals.

1. Arena72 split-claim: fix93 quest sanitiser rebuilt item
   dicts on every _game access, detaching held item refs --
   split claims after the first paid nothing (325 != 625).
   Sanitise must mutate in place, forged caps intact.
2. Delegate4 registry-clear order pollution: its tearDown
   restored only a stale local-export, dropping local-import
   and browser-delegate for later suites in one process.
"""
import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app

def fresh(bal=0):
    me = {"wallet": {"balance": bal, "history": []}}
    return me, app._game(me)

class ConsolidatedFix97(unittest.TestCase):
    def test_split_claims_pay_all_rewards_bonus_once(self):
        me, g = fresh(0)
        g["streak"] = 8
        q = app._quests(me, g)
        rewards = sum(it["reward"] for it in q["items"])
        for it in q["items"]:
            it["have"] = 0
        for it in q["items"]:
            it["have"] = it["need"]
            app._game_command(me, "claim quests", "claim quests")
        self.assertEqual(me["wallet"]["balance"], rewards + 200)

    def test_quest_item_identity_survives_sanitise(self):
        me, g = fresh(0)
        q = app._quests(me, g)
        items = q["items"]
        app._game(me); app._quests(me, g)
        self.assertIs(g["quests"]["items"], items)
        for before, after in zip(items, g["quests"]["items"]):
            self.assertIs(before, after)

    def test_forged_quest_still_capped(self):
        me, g = fresh(0)
        g["quests"] = {"date": app._local_now(me)[0].strftime("%Y-%m-%d"), "claimed": [],
                       "items": [{"id": "play3", "label": "x", "need": 3,
                                  "have": 99, "reward": 10 ** 12},
                                 {"id": "bogus", "have": 1, "reward": 5}]}
        q = app._quests(me, g)
        self.assertEqual([it["id"] for it in q["items"]], ["play3"])
        self.assertLessEqual(q["items"][0]["reward"], 100000)
        self.assertLessEqual(q["items"][0]["have"], 3)

    def test_delegate4_suite_restores_registry(self):
        import test_frontier_delegate4 as d4
        before = dict(app._DELEGATE_EXECUTORS)
        self.assertIn("local-import", before)
        suite = unittest.defaultTestLoader.loadTestsFromModule(d4)
        result = unittest.TextTestRunner(verbosity=0).run(suite)
        self.assertTrue(result.wasSuccessful())
        self.assertEqual(set(app._DELEGATE_EXECUTORS), set(before))
        for name, row in before.items():
            self.assertIs(app._DELEGATE_EXECUTORS[name]["handler"],
                          row["handler"], name)

if __name__ == "__main__":
    unittest.main()
