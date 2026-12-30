import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
H=app.HTML
class NavFix47(unittest.TestCase):
    def test_global_thinking_queue_pill(self):
        self.assertIn('id="thinkpill"',H)
        self.assertIn("function _paintThinkPill()",H)
        self.assertIn("function _queuePaint(){_paintThinkPill();",H)
        # pill lives outside chat page (after toast, global shell)
        self.assertGreater(H.index('id="thinkpill"'),H.index('id="toast"'))
        self.assertIn("Queued ",H)
    def test_reply_ping_pointer_events_no_leak(self):
        i=H.index("function toast(")
        self.assertIn('el.style.pointerEvents=""',H[i:i+600])
    def test_hash_route_decode_case_and_bare(self):
        i=H.index("function hashRoute")
        seg=H[i:i+500]
        self.assertIn("decodeURIComponent",seg)
        self.assertIn("toLowerCase()",seg)
        self.assertIn("replace(/^#",seg)
        j=H.index("function _routeTarget")
        self.assertIn("encodeURIComponent(activeChat)",H[j:j+300])
    def test_nav_font_polish_layer(self):
        self.assertIn("nav-ux-fix47",H)
        self.assertIn("#thinkpill{",H)
    def test_back_hidden_on_landing_pin(self):
        self.assertIn('name==="landing"||name==="office"||name==="home"',H)
        self.assertIn('<button class="smallbtn" id="backbtn" type="button" hidden>',H)
if __name__=="__main__": unittest.main()
