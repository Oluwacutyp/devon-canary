import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class DoorsReservedFix11(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE):
            os.remove(app.HOME_FILE)
        self.sid = app.chat("my name is Ada")["state"]["session"]
    def c(self, m):
        return app.chat(m, self.sid)
    def test_premium_payout_lifecycle_sanitize_cap(self):
        for kind in ("premium", "payout"):
            r = self.c(f"{kind} acme 4000")
            self.assertIn("not cash", r["reply"], kind)
            self.assertIn("partial", self.c(f"received {kind} acme 1500")["reply"], kind)
            self.assertIn("Fully in", self.c(f"received {kind} acme 2500")["reply"], kind)
        me = app._blank()
        me["facets"] = {"premiums": [{"label": "ok2", "amount": 100, "received": 500}],
                        "payouts": [{"label": "ok2", "amount": 100, "received": 500}]}
        f = app._facets(me)
        self.assertEqual([r["label"] for r in f["premiums"]], ["ok2"])
        self.assertEqual([r["label"] for r in f["payouts"]], ["ok2"])
        self.assertEqual(f["premiums"][0]["received"], 100)
    def test_variant_forms_refused_not_hijacked(self):
        for m in ("research hermeneutic literal", "research teleologies purposeful",
                  "research cosmologies expanding", "research linguistic descriptive",
                  "research semiotic denotative", "research sample systematic",
                  "research cite apa", "research taxonomic hierarchical",
                  "sample systematic", "cite apa", "taxonomic hierarchical",
                  "taxonomist hierarchical", "momenta rising",
                  "velocities accelerating", "trajectories ascending",
                  "clear velocities", "clear trajectories", "clear crossroad",
                  "clear pilgrim", "crossroad choosing", "pilgrim journeying",
                  "odysseus roaming", "pragmatist synchronic",
                  "presuppositionally deictic", "pelvic 18cm", "pelvic 98cm",
                  "forget humeri", "forget femora",
                  "remember the sample systematic", "remember the samples systematic",
                  "remember the cite apa", "remember the taxonomic hierarchical",
                  "remember the taxonomies hierarchical",
                  "note: citing password hunter2", "note: taxonomic password hunter2",
                  "note: crossroading password hunter2",
                  "note: pilgrimaging password hunter2",
                  "note: odysseusaging password hunter2",
                  "research axiologies intrinsic", "research rhetorical ethos",
                  "research heuristic availability",
                  "note: stancing password hunter2", "remember ribcaging 92cm", "presupposer deictic",
                  "sternal 15cm", "remember clavicling 15cm"):
            r = self.c(m)
            self.assertIn("refused", r["tool"], m)
    def test_canonical_research_still_declares(self):
        r = self.c("research palaeography caroline")
        self.assertEqual(r["state"]["facets"]["palaeography"], "caroline")
        r = self.c("research hermeneutics literal")
        self.assertEqual(r["state"]["facets"]["hermeneutics"], "literal")
    def test_newcastle_ambiguous_qualified_resolves(self):
        self.assertEqual(app._valid_tz("newcastle"), "")
        self.assertEqual(app._valid_tz("newcastle australia"),
                         "Australia/Sydney")
        self.assertEqual(app._valid_tz("newcastle england"),
                         "Europe/London")
    def test_bare_text_blocks_not_fake_mnemonic(self):
        md = app._page_markdown(
            "https://e.example/",
            "<main>INTRO text here<p>para one is here</p>"
            "MIDDLE text<p>para two</p>TAIL text</main>")
        for t in ("INTRO", "MIDDLE", "TAIL"):
            self.assertIn(t, md)
    def test_parse_page_linear(self):
        import time
        t0 = time.time()
        app._parse_page("https://e.example/", "<a href='/x'>" * 3000)
        app._parse_page("https://e.example/", "<form>" * 3000)
        self.assertLess(time.time() - t0, 10)
    def test_reactive_delete_not_blocked_by_inflight(self):
        chats = app.HTML.split("chatsGo(action,chatId,title){")[1].split(
            "async function selectChat")[0]
        self.assertIn("optimisticChat", app.HTML)
        self.assertNotIn("inflight", chats)

if __name__ == "__main__":
    unittest.main()
