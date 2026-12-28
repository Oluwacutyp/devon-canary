"""Navigation architecture: rail, bottom bar, palette, wayfinding.

Sourced patterns: 21st chat-sidebar (pinned/day groups, collapsed rail),
Uiverse glass controls, assistant three-band header/content/composer.
Owner law: landing first, chat on start, back to landing, no decoration.
"""
import os, re, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_MOCK", "1")
import app

HTML = app.HTML
SCRIPT = HTML.split("<script>", 1)[1].split("</script>", 1)[0]
BODY = HTML.split("<script>", 1)[0]

class Navigation(unittest.TestCase):
    def test_mobile_bottom_tab_bar_functional(self):
        self.assertIn('id="tabbar"', BODY)
        for page in ("landing", "chat", "search", "tasks"):
            self.assertIn(f'data-tab="{page}"', BODY)
        self.assertIn('id="tab-more"', BODY)
        self.assertIn('querySelectorAll("[data-tab]")', SCRIPT)
        self.assertIn("safe-area-inset-bottom", HTML)

    def test_collapsible_rail_persisted(self):
        self.assertIn('id="railbtn"', BODY)
        self.assertIn("body.rail", HTML)
        self.assertIn('localStorage.getItem("devon-rail")', SCRIPT)
        self.assertIn('localStorage.setItem("devon-rail"', SCRIPT)

    def test_drawer_scrim_escape_focus(self):
        self.assertIn('id="scrim"', BODY)
        self.assertIn('getElementById("scrim").onclick', SCRIPT)
        self.assertIn('e.key==="Escape"', SCRIPT)
        self.assertIn("aria-expanded", BODY)
        self.assertIn("lastFocus", SCRIPT)

    def test_wayfinding_breadcrumb_aria_current(self):
        self.assertIn('id="crumb"', BODY)
        self.assertIn("PAGE_TITLES", SCRIPT)
        self.assertIn('setAttribute("aria-current","page")', SCRIPT)
        self.assertIn('removeAttribute("aria-current")', SCRIPT)

    def test_command_palette_reuses_search(self):
        self.assertIn('id="palette"', BODY)
        self.assertIn('id="paletteq"', BODY)
        self.assertIn('id="palettehits"', BODY)
        self.assertIn("openPalette", SCRIPT)
        self.assertIn("/api/search", SCRIPT)

    def test_sidebar_information_architecture(self):
        # chats are primary navigation: above doors/home, grouped pinned/recent
        self.assertLess(BODY.index('id="chatside"'), BODY.index("Doors — tap to run"))
        self.assertIn("Pinned", SCRIPT)
        self.assertIn("Recent", SCRIPT)
        self.assertIn('id="navfoot"', BODY)

    def test_design_tokens_and_focus(self):
        for token in ("--surface", "--line", "--radius", "--shadow"):
            self.assertIn(token, HTML)
        self.assertIn(":focus-visible", HTML)
        self.assertIn("prefers-reduced-motion", HTML)

    def test_no_new_unwired_static_buttons(self):
        for m in re.finditer(r"<button([^>]*)>", BODY):
            attrs = m.group(1)
            idm = re.search(r'id="([^"]+)"', attrs)
            wired = ("onclick=" in attrs or "data-door=" in attrs
                     or "data-page=" in attrs or "data-tab=" in attrs
                     or (idm and idm.group(1) in SCRIPT))
            self.assertTrue(wired, f"unwired button: {attrs[:90]}")

if __name__ == "__main__":
    unittest.main()

class NavigationAuditFixes(unittest.TestCase):
    def test_audit_p1_fixes(self):
        self.assertIn("viewport-fit=cover", HTML)
        self.assertIn('id="paletteclose"', BODY)
        self.assertIn("paletteSeq", SCRIPT)
        self.assertIn("query.length<2", SCRIPT)
        self.assertIn("#sidebar [data-page],#tabbar [data-tab]", SCRIPT)
        self.assertIn("wasOpen", SCRIPT)
        self.assertIn("window.innerWidth<=900", SCRIPT)
        self.assertEqual(HTML.count("@keyframes pulse"), 1)
        self.assertIn("body.light .navbtn", HTML)
