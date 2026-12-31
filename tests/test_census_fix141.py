import os, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("DEVON_HOME", tempfile.mktemp(suffix="-fix141.json"))
sys.path.insert(0, str(ROOT))
import app  # noqa: E402
sys.path.insert(0, str(ROOT / "tests"))
import conftest  # noqa: E402
import test_pytest_style_fix26 as agg  # noqa: E402

SURF = {"brain": "demo.brain", "operator": "demo.operator",
        "submission": "demo.submission", "entry": "demo.entry",
        "evidence": "demo.evidence", "rehearsal": "demo.rehearsal",
        "demo": "demo.script", "automation": "automation.status"}
ZERO30 = {
    "test_accounts_chats", "test_avatar_streamer",
    "test_avatar_v27_regressions", "test_capability_real23",
    "test_chatux_p0", "test_compact_chat", "test_css_leak_p0",
    "test_design_system", "test_design_system_v2",
    "test_design_tokens_v3", "test_dx_di", "test_grid_proportions",
    "test_light_aurora", "test_mainnav_back", "test_mainnav_owners",
    "test_mined_repos", "test_mobile_density", "test_nav_telegram",
    "test_p0stress_v1", "test_perf_reliability", "test_reactive_live",
    "test_reply_ping_nav", "test_route_pane", "test_secret_scan",
    "test_shotwalk_p0", "test_suggestions", "test_ui_forms_gradients",
    "test_ux_real1", "test_visible_queue", "test_voice"}

class Fix141(unittest.TestCase):
    def test_zero30_aggregator_exact(self):
        # fix141: census zero-file 30 audit; aggregator wired
        # only 28, capability_real23 + ux_real1 never ran.
        self.assertEqual(set(agg.MODULES), ZERO30)
        self.assertEqual(len(agg.MODULES), 30)
        suite = agg.load_tests(unittest.TestLoader(), None, None)
        ids = [t.id() for t in suite]
        self.assertEqual(suite.countTestCases(), 302)
        for m in ("test_capability_real23", "test_ux_real1"):
            self.assertEqual(
                sum(1 for i in ids if i.startswith(m + ".")), 2, m)
    def test_exact_state_info_doors(self):
        for suf in ("state", "info"):
            for s, tool in SURF.items():
                q = f"{s} {suf}"
                r = app.chat(q, session="fix141a")
                self.assertEqual(r["tool"], tool, q)
                self.assertTrue(
                    "live=false" in r["reply"] or
                    "live=False" in r["reply"] or
                    "recorded_signed_receipt=False" in r["reply"], q)
    def test_exact_details_overview_doors(self):
        for suf in ("details", "overview"):
            for s, tool in SURF.items():
                q = f"{s} {suf}"
                r = app.chat(q, session="fix141b")
                self.assertEqual(r["tool"], tool, q)
    def test_brain_state_groq_never_fallback(self):
        r = app.chat("brain state", session="fix141c")
        self.assertIn("Groq primary", r["reply"])
        self.assertIn("never by fallback", r["reply"])
    def test_suffixed_not_hijacked(self):
        for q, tool in (("brain state please", "demo.brain"),
                        ("operator info of my rent task",
                         "demo.operator"),
                        ("demo overview of my rent task",
                         "demo.script")):
            self.assertNotEqual(
                app.chat(q, session="fix141d")["tool"], tool, q)
    def test_registry17_exact(self):
        ids = [i for v in conftest.RESIDUALS.values() for i in v]
        self.assertEqual(len(ids), 17)
        self.assertEqual(len(conftest.RESIDUALS), 4)

if __name__ == "__main__":
    unittest.main()
