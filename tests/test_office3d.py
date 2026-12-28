import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_HOME", tempfile.mkdtemp())
import app

class Office3D(unittest.TestCase):
    def test_office_page_and_nav(self):
        self.assertIn('id="page-office"', app.HTML)
        self.assertIn('data-page="office"', app.HTML)
        self.assertIn("office:1", app.HTML)
        self.assertIn("office:\"3D office\"", app.HTML)
    def test_desks_all_agents(self):
        for name in ("Vrede", "Anu", "Merlin", "striker", "Devon"):
            self.assertIn(name, app.HTML)
        self.assertIn("OFFICE_DESKS", app.HTML)
    def test_webgl_walk_and_fallback(self):
        for token in ("getContext(\"webgl\"", "office-joy", "KeyW", "office2d",
                      "WebGL unavailable", "requestAnimationFrame"):
            self.assertIn(token, app.HTML)
    def test_live_status_and_click(self):
        for token in ("officeStatus", "/api/health?lite=1", "lastState",
                      "officePick", "showPage(d.page)"):
            self.assertIn(token, app.HTML)
    def test_no_black_and_health_marker(self):
        self.assertIn("office3d", app.office_status())
        seg = app.HTML[app.HTML.index('id="page-office"'):app.HTML.index('id="page-office"')+2000]
        self.assertNotIn("#000", seg)
        self.assertNotIn("background:black", seg)

    def test_v2_lighting_shadows_glass(self):
        for tok in ("office3d-v2","attribute vec3 n","officeShadow","officeGlass","uniform float alpha","specular","fog"):
            self.assertIn(tok, app.HTML)
        self.assertIn("office3d-v2", app.office_status())
    def test_v2_avatar_props_animation(self):
        for tok in ("officeAvatar","typing","officePlant","pendant","keyboard","mug","bookshelf","wallArt","citySky"):
            self.assertIn(tok, app.HTML)

if __name__ == "__main__":
    unittest.main()
