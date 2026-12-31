import os, re, sys, tempfile, unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app, motion
JS = motion.MOTION_JS
class ShellHtmlFix65(unittest.TestCase):
    def test_motion_js_and_page_shrunk(self):
        # fix64 base: MOTION_JS 1,681,099 page 2,250,500 gzip 505,139
        # fix68 stale pin: Promptz166/167 motion-v167/v168 legit
        # growth gz 474,026 -> 480,721; JS/page pins unchanged
        # fix72 stale pin: Promptz170-173 motion-v171..v174 legit
        # growth JS 1,357,301 page 1,926,702 gz 485,424 (v174+v175)
        # fix73 stale pin: Promptz175 motion-v176/v177 + greeting74 legit
        # growth JS 1,366,583 page 1,935,984 gz 486,869
        # fix74 stale pin: Promptz176-179 motion-v178..v180 legit
        # growth JS 1,380,785 page 1,950,186 gz 489,119
        # fix74 recarry Promptz180/181 motion-v181/v182 legit
        # growth JS 1,390,104 page 1,959,505 gz 490,498
        self.assertLess(len(JS), 1_400_000)
        page, gz, etag = app._html_bundle()
        self.assertLess(len(page), 1_970_000)
        self.assertLess(len(gz), 492_000)
    def test_template_encoded_tables_present(self):
        self.assertGreaterEqual(JS.count("RE=_keep65("), 40)
        self.assertGreaterEqual(JS.count('_dist65("'), 100)
        self.assertGreaterEqual(JS.count("..._PC65,"), 110)
        # hoisted word sets stored once, not per callback
        # fix100 stale pin: subsumption respelled the hoisted
        # set opener; phrase still stored exactly once.
        self.assertEqual(JS.count('pure total absolute sheer'), 1)
        self.assertGreaterEqual(JS.count("_PROSE65"), 8)
    def test_keep159_decoded_phrases(self):
        m = re.search(r'const KEEP159RE=_keep65\("([^"]+)"\);', JS)
        self.assertIsNotNone(m)
        items = [x.split(":") for x in m.group(1).split(" ")]
        verbs = {"w": "whisper", "g": "glow", "h": "hush"}
        phrases = {f"{n}work {verbs[v]} code is {c}" for n, v, c in items}
        self.assertIn("anticyclonework whisper code is AW11", phrases)
        self.assertIn("blackletterwork whisper code is BW17", phrases)
        self.assertEqual(len(items), 36)
        self.assertIn('V={w:"whisper",g:"glow",h:"hush"}', JS)
    def test_district_decoded_phrases(self):
        self.assertIn("balatonfured:district", JS)
        self.assertIn("hrastnik:municipal", JS)
        # decoder rebuilds the exact registry pattern shape
        self.assertIn(r'"\\s+registry\\s+number"', JS)
    def test_shell_behaviour_markers_preserved(self):
        page = app.HTML
        for marker in ("async function doorSend(msg)", "function replyPing(text,chatId)",
                       'id="thinkpill"', 'class="skiplink" href="#main"',
                       "u=camel57(u);", "VERBS57", "function _failPing(text,chatId)",
                       "let _turnList=[]"):
            self.assertIn(marker, page)
    def test_python_cleaner_unchanged_direction(self):
        self.assertNotIn("hunter2", motion._clean("password is: hunter2secret"))
        self.assertEqual("anticyclonework whisper code is AW11",
                         motion._clean("anticyclonework whisper code is AW11"))
if __name__ == "__main__":
    unittest.main()
