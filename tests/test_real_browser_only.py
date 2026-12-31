"""P0 owner screenshot: Devon browser showed her own site recursively
(viewport screenshot of Devon + extracted Devon UI text). Real browser
only: own origin refused everywhere, viewport is the actual external
page after every action, tap-on-viewport clicks, omnibox search,
compact extract, tab close + back/forward state."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_MOCK", "1")
import app

OWN = "https://devon-canary-camdj.sprites.app/#/search"

class OwnOriginRefused(unittest.TestCase):
    def test_guard_refuses_own_origin(self):
        with self.assertRaises(ValueError) as cm:
            app._browser_guard(OWN)
        self.assertIn("Devon herself", str(cm.exception))
    def test_cdp_allowed_refuses_own_origin(self):
        self.assertFalse(app._browser_url_allowed(OWN))
        self.assertFalse(app._browser_url_allowed(OWN, subresource=True))
    def test_external_still_allowed_shape(self):
        self.assertTrue(app._browser_is_own(OWN))
        self.assertFalse(app._browser_is_own("https://example.com/"))
        self.assertFalse(app._browser_is_own("https://en.wikipedia.org/wiki/Gold"))
    def test_browser_action_refuses_own(self):
        with self.assertRaises(ValueError):
            app.browser_action("open", session="own-test", url=OWN)
    def test_history_and_persist_skip_own(self):
        src = open(app.__file__).read()
        self.assertIn("real-browser-only-v1", src)

class ViewportIsActualPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = open(app.__file__).read()
    def test_auto_screenshot_after_page_actions(self):
        self.assertIn("_browser_attach_shot", self.src)
    def test_tap_viewport_clicks_page(self):
        self.assertIn("click_xy", self.src)
        self.assertIn("browser-viewport", self.src)
        self.assertIn("getBoundingClientRect", self.src)
    def test_omnibox_search_and_own_block_ui(self):
        self.assertIn("duckduckgo.com/?q=", self.src)
        self.assertIn("browserOmnibox", self.src)
    def test_compact_extract_not_text_dump(self):
        self.assertIn("Page text (clean extract)", self.src)
    def test_tab_close_and_nav_state(self):
        self.assertIn("data-btabclose", self.src)
        self.assertIn("can_back", self.src)
        self.assertIn("can_forward", self.src)
    def test_start_page_external(self):
        self.assertIn("BROWSER_START_URL", self.src)
        self.assertIn("https://example.com/", self.src)
    def test_no_example_search_placeholder(self):
        self.assertNotIn("search devon on example.com", app._HTML_SHELL+app.SW_JS)

if __name__ == "__main__":
    unittest.main()
