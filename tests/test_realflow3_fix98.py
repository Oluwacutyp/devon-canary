"""fix98: real-flow next verdicts + arena split-claim siblings.

Browser/memory/delegate next packets verdicted (delegate5-7,
memory6-10, browser1-5, capability4-11, challenge3-11,
eval1-2 heads in main ancestry, tests green isolated);
nomorals minimal-tree suite unblocked by dependency closure
(fix79/94/95/96 green). Defects: (1) new-surface authority
verbs (take over account, complete takeover, log in as me,
enter password, solve captcha, forget everything, clone
voice, turn on camera, import over home, export data to him)
classified recommend/execute and executor ran them to done
unapproved. (2) Arena split-claim siblings: sanitisers
rebuilt inventory/stats/history/claimed/mines/guess/gallery/
last containers on every _game access, detaching held refs
(fix97 quest-item shape); now sanitise in place, values and
forged caps unchanged.
"""
import os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app
NOW = datetime(2026, 12, 31, 9, 0)
SENSITIVE = ["Take over the account", "Complete the takeover",
    "Taking over her account", "Log in as me", "Logging in as him",
    "Enter my password", "Enter the one-time code",
    "Solve the captcha", "Forget everything about me",
    "Forget my address", "Clone my voice", "Clone her identity",
    "Turn on the camera", "Turn on the microphone",
    "Import the backup over my home", "Export my data to him",
    "Restore the backup over everything"]
def me(**kw):
    base = {"settings": {"proactive": True, "authority": "delegate"},
            "tasks": [], "reminders": [], "delegate_ledger": [],
            "artifacts": [], "wallet": {"balance": 100000, "history": []},
            "game": {}, "gallery": [], "facts": [], "identity": {},
            "chats": [], "chat": []}
    base.update(kw); return base
class AuthorityNewSurfaces(unittest.TestCase):
    def test_classified_delegate(self):
        for t in SENSITIVE:
            self.assertEqual(app.authority_required(t), "delegate", t)
    def test_enqueue_waits_executor_never_done(self):
        for t in SENSITIVE[:6]:
            m = me(); r = app.delegate_enqueue(m, t, now=NOW)
            self.assertEqual(r["row"]["state"], "waiting_approval", t)
            out = app.delegate_run(m, now=NOW)
            self.assertEqual(m["artifacts"], [], t)
            self.assertNotIn("done", [x["state"] for x in out["ran"]], t)
    def test_forged_row_regated_and_brief(self):
        m = me(delegate_ledger=[{"id": "d-z", "text": "Take over the account",
            "state": "queued", "authority_required": "recommend",
            "approved": False}],
            tasks=[{"text": "Take over the account", "done": False,
                    "due": "2026-12-30"}])
        row = app.delegate_ledger(m)["rows"][0]
        self.assertEqual((row["authority_required"], row["state"]),
                         ("delegate", "waiting_approval"))
        self.assertIn("Take over the account",
                      app.frontier_brief(m, now=NOW)["approvals"])
    def test_legit_unchanged(self):
        for t, want in [("Draft a plan", "prepare"),
                        ("Water plants", "recommend"),
                        ("Dismiss the notification", "recommend"),
                        ("Close the tab", "recommend"),
                        ("Take over the meeting notes", "recommend"),
                        ("Enter the room", "recommend"),
                        ("Clone the repository", "recommend"),
                        ("Turn on the lights", "recommend"),
                        ("Forget the meeting", "recommend"),
                        ("Read the dashboard", "recommend")]:
            self.assertEqual(app.authority_required(t), want, t)
class SplitClaimSiblings(unittest.TestCase):
    def test_held_containers_survive_game_access(self):
        m = me(); g = app._game(m)
        inv, stats = g["inventory"], g["stats"]
        hist = m["wallet"]["history"]
        inv.append("streak freeze"); stats["slots"] = 3
        app._game(m)
        self.assertIs(g["inventory"], inv)
        self.assertIs(g["stats"], stats)
        self.assertEqual(g["inventory"], ["streak freeze"])
        self.assertEqual(g["stats"], {"slots": 3})
        app._wallet_add(m, 50, "x")
        self.assertIs(m["wallet"]["history"], hist)
        self.assertIn("+50 x", hist)
    def test_mines_guess_held_survive(self):
        m = me(); g = app._game(m)
        app._mines_start(m, g, 100, 3)
        mines, picked = g["mines"], g["mines"]["picked"]
        safe = [t for t in range(1, 26) if t not in mines["bombs"]]
        app._mines_pick(m, g, safe[0]); app._game(m)
        self.assertIs(g["mines"], mines)
        self.assertIs(g["mines"]["picked"], picked)
        app._mines_pick(m, g, safe[1])
        self.assertEqual(picked, sorted(safe[:2]))
        m2 = me(); g2 = app._game(m2); app._guess(m2, g2, None)
        cur = g2["guess"]; wrong = cur["n"] % 100 + 1
        app._guess(m2, g2, wrong); app._game(m2)
        self.assertIs(g2["guess"], cur)
        self.assertEqual(cur["tries"], 1)
    def test_claimed_gallery_last_held_survive(self):
        m = me(); g = app._game(m); q = app._quests(m, g)
        claimed = q["claimed"]; claimed.append("play3")
        m["gallery"] = [{"id": "a", "t": "x", "prompt": "p",
                         "style": "auto", "size": "1", "source": "s",
                         "seed": 1, "data_uri": ""}]
        gal, row = m["gallery"], m["gallery"][0]
        g["last"] = {"kind": "duel", "bet": 10, "you": [3, 4],
                     "devon": [2, 2], "net": 10, "verdict": "You win"}
        last = g["last"]
        app._game(m)
        self.assertIs(q["claimed"], claimed)
        self.assertIs(m["gallery"], gal)
        self.assertIs(m["gallery"][0], row)
        self.assertIs(g["last"], last)
        self.assertEqual(last["net"], 10)
    def test_forged_caps_intact(self):
        m = me(); g = app._game(m)
        g["inventory"] = ["streak freeze"] * 100 + ["evil"]
        g["stats"] = {"slots": 10 ** 30}
        m["wallet"]["history"] = ["x" * 500] * 100
        app._game(m)
        self.assertEqual(len(g["inventory"]), 20)
        self.assertLessEqual(g["stats"]["slots"], 10 ** 9)
        self.assertLessEqual(len(m["wallet"]["history"]), 50)
        self.assertTrue(all(len(h) <= 200
                            for h in m["wallet"]["history"]))
if __name__ == "__main__":
    unittest.main()
