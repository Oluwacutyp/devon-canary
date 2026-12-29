import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_HOME", os.path.join(tempfile.mkdtemp(), "home.json"))
import app

# #/office is kept as a route alias; the page itself is Devon Home:
# ONE Devon avatar in her home, no team desks (owner 2026-12-28).
class OfficeAliasHome(unittest.TestCase):
    def test_home_page_and_nav(self):
        self.assertIn('id="page-office"', app.HTML)
        self.assertIn('data-page="office"', app.HTML)
        self.assertIn("office:1", app.HTML)
        self.assertIn("home:1", app.HTML)
        self.assertIn('office:"Devon Home"', app.HTML)
    def test_single_avatar_rooms_not_team(self):
        seg = app.HTML[app.HTML.index("// --- Devon Home"):]
        seg = seg[:seg.index("/* reactive-v1")]
        for name in ("Vrede", "Anu", "Merlin", "striker", "OFFICE_DESKS"):
            self.assertNotIn(name, seg)
        self.assertIn("HOME_ROOMS", seg)
        self.assertIn("homeAvatar", seg)
    def test_webgl_walk_and_fallback(self):
        for token in ('getContext("webgl"', "office-joy", "KeyW", "home2d",
                      "WebGL unavailable", "requestAnimationFrame"):
            self.assertIn(token, app.HTML)
    def test_live_status_and_click(self):
        for token in ("homePoll", "/api/home", "homeState",
                      "homePick", "showPage(r.page)"):
            self.assertIn(token, app.HTML)
    def test_no_black_and_health_marker(self):
        self.assertIn("devon-home3d", app.office_status())
        seg = app.HTML[app.HTML.index('id="page-office"'):app.HTML.index('id="page-office"')+2000]
        self.assertNotIn("#000", seg)
        self.assertNotIn("background:black", seg)

if __name__ == "__main__":
    unittest.main()
