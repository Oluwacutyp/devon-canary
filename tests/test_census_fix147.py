import os, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix147.json"))
os.environ["DEVON_MOCK"] = "1"
sys.path.insert(0, str(ROOT))
import app  # noqa: E402
sys.path.insert(0, str(ROOT / "tests"))
import conftest  # noqa: E402

EIGHT = ("Do my day", "Life ops", "Research desk", "Money desk",
         "Health & study", "Create studio", "Repo rescue",
         "Memory vault")

class Fix147(unittest.TestCase):
    def test_money_judge_beat(self):
        r0 = app.chat("money balance 120000")
        sid = r0["state"]["session"]
        self.assertGreaterEqual(len(r0["state"]["receipts"]), 1)
        self.assertEqual(r0["state"]["receipts"][-1]["action"],
                         "money.balance")
        r = app.chat("bill rent 80000 due 3rd", sid)
        self.assertEqual(r["tool"], "money.bill")
        r = app.chat("money floor 50000", sid)
        self.assertEqual(r["tool"], "money.floor")
        r = app.chat("can I buy the keyboard 45000 without "
                     "dipping under 50k", sid)
        self.assertEqual(r["tool"], "money.check")
        for s in ("120,000", "80,000", "50,000", "45,000",
                  "play seed excluded", "no bank"):
            self.assertIn(s, r["reply"])
        self.assertIn("Not safely", r["reply"])  # 120-80-45=-5k
        d = r["state"]["doors"]["money"]
        self.assertEqual(d["current"], 120000)
        self.assertEqual(d["floor"], 50000)
        self.assertGreaterEqual(d["entries"], 3)
        self.assertEqual(r["state"]["wallet"], 2500)
        u = app.chat("undo money", sid)
        self.assertIn("Undone: money.check", u["reply"])
        m = app.chat("my money", sid)
        self.assertEqual(m["tool"], "money.show")
        self.assertIn("120,000", m["reply"])

    def test_money_no_balance_never_invents(self):
        r = app.chat("can I afford keyboard 45000",
                     session="fix147-nobal")
        self.assertEqual(r["tool"], "money.insufficient-data")
        self.assertIn("won't invent", r["reply"])
        self.assertIsNone(
            r["state"]["doors"]["money"]["current"])

    def test_health_judge_beat(self):
        sid = app.chat(
            "slept 5 hours, knee hurts, adjust today and "
            "remind me physio Thursday")["state"]["session"]
        st = app.personal_state(sid)
        d = st["doors"]["health"]
        self.assertTrue(d["lighten_today"])
        self.assertTrue(d["tracking_not_diagnosis"])
        self.assertEqual(d["entries"], 3)
        self.assertTrue(any("physio" in r["text"]
                            for r in st["reminders"]))
        m = app.chat("my health", sid)
        self.assertEqual(m["tool"], "health.show")
        dg = app.chat("diagnose my knee", sid)
        self.assertEqual(dg["tool"],
                         "health.tracking-not-diagnosis")
        self.assertIn("don't diagnose", dg["reply"])
        dg2 = app.chat("what's wrong with my knee, diagnose it",
                       sid)
        self.assertEqual(dg2["tool"],
                         "health.tracking-not-diagnosis")
        u = app.chat("undo health", sid)
        self.assertIn("Undone: health.appointment", u["reply"])

    def test_research_judge_beat(self):
        sid = app.chat("my name is Ada")["state"]["session"]
        before = len(app.personal_state(sid)["facts"])
        r = app.chat("research fly sprites connectors only "
                     "official docs", sid)
        self.assertEqual(r["tool"], "research.unavailable")
        self.assertIn("research_unavailable_no_source_door",
                      r["reply"])
        d = r["state"]["doors"]["research"]
        self.assertFalse(d["available"])
        self.assertEqual(d["sourced"], 0)
        self.assertEqual(d["logged"], 1)
        self.assertEqual(len(r["state"]["facts"]), before)
        u = app.chat("undo research", sid)
        self.assertIn("Undone: research.unavailable",
                      u["reply"])
        self.assertEqual(
            u["state"]["doors"]["research"]["logged"], 0)

    def test_doors_index_nav(self):
        for q in ("show doors", "list doors", "eight doors",
                  "open doors", "door status", "doors"):
            r = app.chat(q, session="fix147-nav")
            self.assertEqual(r["tool"], "doors.show", q)
            for name in EIGHT:
                self.assertIn(name, r["reply"], q)
            self.assertIn("Coding entries", r["reply"], q)
            self.assertIn("design entries", r["reply"], q)

    def test_brain_copy_groq_primary(self):
        for rel in ("SUBMISSION-PACKET.md", "JUDGE-DEMO.md",
                    "docs/SUBMISSION-PACKET.md",
                    "docs/JUDGE-DEMO.md"):
            # historical refresh audits keep their wording;
            # live copy above them must be groq-primary
            text = (ROOT / rel).read_text().split(
                "## Refresh audit")[0]
            self.assertNotIn("Gemini primary", text, rel)
            self.assertNotIn("Gemini-primary", text, rel)
            self.assertNotIn("both legs", text, rel)
            self.assertIn("Groq primary", text, rel)
        story = (ROOT / "tools/demo_rehearsal.py").read_text()
        self.assertNotIn("[gemini] then [gemini, groq]", story)
        self.assertIn("groq", story.lower())

    def test_forget_purges_judge_doors(self):
        sid = app.chat("money balance 90000")["state"]["session"]
        app.chat("slept 5 hours", sid)
        app.chat("research fly sprites connectors only "
                 "official docs", sid)
        f = app.chat("forget everything about me", sid)
        d = f["state"]["doors"]
        self.assertEqual(d["money"]["entries"], 0)
        self.assertEqual(d["health"]["entries"], 0)
        self.assertEqual(d["research"]["logged"], 0)
        self.assertEqual(d["money"]["floor"], 0)

    def test_registry_unchanged(self):
        ids = [i for v in conftest.RESIDUALS.values() for i in v]
        self.assertEqual(len(ids), 17)
        self.assertEqual(len(conftest.RESIDUALS), 4)

if __name__ == "__main__":
    unittest.main()
