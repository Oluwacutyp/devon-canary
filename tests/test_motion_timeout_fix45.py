import os, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_HOME", os.path.join(tempfile.mkdtemp(), "home.json"))
import motion

class TemplateCacheEquivalence(unittest.TestCase):
    def test_backref_templates_expand_like_stdlib(self):
        cases = [
            (r"(password)\s*[:=]\s*\S+", r"\1 is [redacted]", "password: hunter2 ok"),
            (r"(\w+)@(\w+)", r"\2/\1", "user@example"),
            (r"(?P<k>token)=(\S+)", r"\g<k>=[redacted]", "token=abc123"),
            (r"(a)(b)?", r"[\1][\2]", "a"),
            (r"x", r"\\", "x"),
            (r"(secret)", r"\1 sauce", "secret"),
        ]
        for pat, repl, s in cases:
            import re as stdre
            self.assertEqual(motion.re.sub(pat, repl, s),
                             stdre.sub(pat, repl, s), (pat, repl, s))
    def test_unknown_escape_falls_back_to_stdlib(self):
        import re as stdre
        with self.assertRaises(Exception):
            stdre.sub(r"(a)", r"\q", "a")
        with self.assertRaises(Exception):
            motion.re.sub(r"(a)", r"\q", "a")
    def test_clean_semantics_unchanged_samples(self):
        self.assertEqual(motion._clean("hello world caption text"),
                         "hello world caption text")
        self.assertNotIn("Fake71Shaftmentwhisper9!",
                         motion._clean("the password is Fake71Shaftmentwhisper9! ok"))

class CleanBudget(unittest.TestCase):
    def test_warm_clean_calls_fit_sweep_budget(self):
        s = "springtying whispers lashing coil springs to webbed chair frames"
        motion._clean(s)  # warm pattern+template caches
        t0 = time.time()
        for _ in range(30):
            motion._clean(s)
        # fix45: template re-parse made warm calls ~0.04-0.08s each
        # (30 calls > 1.2s, file total 154.8s > TIMEOUT90).
        self.assertLess(time.time() - t0, 0.9)
