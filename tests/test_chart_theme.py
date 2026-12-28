import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = os.path.join(tempfile.mkdtemp(), "home.json")
import app

class ChartTheme(unittest.TestCase):
    def test_prompt_generates_rich_theme_not_plain(self):
        t = app.chart_theme_from_prompt("sunset lagos neon grid serif")
        self.assertTrue(t["gradient"]["stops"])
        self.assertGreaterEqual(len(t["gradient"]["stops"]), 3)
        self.assertIn(t["pattern"], ("grid", "dots", "waves", "stars", "diagonal", "aurora"))
        self.assertTrue(t["font"])
        self.assertGreaterEqual(len(t["series"]), 4)
        self.assertNotEqual(t["background"], t["series"][0])
    def test_presets_sourced_and_default_not_flat(self):
        presets = app.CHART_PRESETS
        self.assertGreaterEqual(len(presets), 6)
        for p in presets.values():
            self.assertGreaterEqual(len(p["gradient"]["stops"]), 2, p["name"])
            self.assertTrue(p["pattern"])
        self.assertIn("aurora", presets)
    def test_save_per_user_per_chart_and_isolation(self):
        sid = app.personal_state("")["session"]
        a = app.chart_action("theme", session=sid, prompt="ocean waves mono",
                             chart_id="money")
        self.assertTrue(a["ok"]); self.assertEqual(a["chart_id"], "money")
        got = app.chart_action("get", session=sid, chart_id="money")
        self.assertEqual(got["theme"]["prompt"], "ocean waves mono")
        other = app.chart_action("get", session=app.personal_state("")["session"],
                                 chart_id="money")
        self.assertNotEqual(other["theme"].get("prompt"), "ocean waves mono")
        ins = app.chart_action("get", session=sid, chart_id="insights")
        self.assertNotEqual(ins["theme"].get("prompt"), "ocean waves mono")
    def test_datasets_real_sources(self):
        out = app.chart_action("overview", session="chart-data")
        ids = {d["id"] for d in out["datasets"]}
        self.assertTrue({"insights", "money", "game", "artifacts"} <= ids)
        for d in out["datasets"]:
            self.assertTrue(d["labels"]); self.assertEqual(len(d["labels"]), len(d["values"]))
            self.assertIn("theme", d)
    def test_svg_export_contains_gradient_pattern(self):
        out = app.chart_action("export_svg", session="chart-svg",
                               chart_id="game", prompt="golden savanna dots")
        self.assertIn("<svg", out["svg"]); self.assertIn("linearGradient", out["svg"])
        self.assertIn("<pattern", out["svg"])
    def test_page_nav_api_health(self):
        self.assertIn('id="page-charts"', app.HTML)
        self.assertIn('data-page="charts"', app.HTML)
        self.assertIn("charts:1", app.HTML)
        self.assertIn("chart-theme", app.chart_status())
        for tok in ("chart-prompt", "Export PNG", "Export SVG", "/api/charts"):
            self.assertIn(tok, app.HTML)
    def test_chat_command(self):
        sid = app.personal_state("")["session"]
        out = app.chat("chart theme for money: cyberpunk neon stars", session=sid)
        self.assertIn("chart", out["tool"])
        got = app.chart_action("get", session=sid, chart_id="money")
        self.assertIn("cyberpunk", got["theme"]["prompt"])

if __name__ == "__main__":
    unittest.main()
