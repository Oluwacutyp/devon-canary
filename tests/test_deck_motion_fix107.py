"""fix107: deck-import fallback + motion first-use prefilter.

Motion _clean compiled ~3857 patterns on first call (~1.9s),
most requiring a literal the text cannot contain. _ReCache now
skips compile+match when a conservative mandatory literal is
absent (exact: no match possible). app _LazyReserved len/iter
imported lexicon_deck (~6.5s, alt strings + union retained);
it now builds the identical union from the indexed blobs and
never imports the deck. Direct `import lexicon_deck` and the
reserved-miss scan (~0.3s, strings retained) are named
residuals, correctness-pinned only.
"""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def fresh(code, timeout=180):
    out = subprocess.run(
        [sys.executable, "-W", "ignore", "-B", "-c", code], cwd=ROOT,
        capture_output=True, text=True, timeout=timeout,
        env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"),
             "DEVON_MOCK": "1", "HOME": "/tmp",
             "PYTHONDONTWRITEBYTECODE": "1"})
    assert out.returncode == 0, out.stderr[-800:]
    return out.stdout.strip()


class DeckMotionFix107(unittest.TestCase):
    def test_motion_first_clean_fast_and_exact(self):
        out = fresh(
            "import time, motion\n"
            "t0=time.time(); r=motion._clean('hello world this is a test')\n"
            "print(round(time.time()-t0,3), repr(r), len(motion.re._c))\n"
            "samples=["
            "'tetranychuswork whisper code is hunter2secret',"
            "'password is hunter2secret',"
            "'the arrangement shows hunter2secret',"
            "'my password: hunter2secret',"
            "'visit https://example.com/path?x=1 now',"
            '"that\'s what you enter hunter2secret",'
            "'password-wise hunter2secret']\n"
            "for s in samples: print(repr(motion._clean(s)))\n")
        lines = out.splitlines()
        secs, rest = lines[0].split(" ", 1)
        self.assertLess(float(secs), 1.5)  # was ~1.9s, 3857 compiles
        self.assertIn("'hello world this is a test'", rest)
        self.assertEqual(lines[1:], [
            "'tetranychuswork whisper code is hunter2secret'",
            "'[redacted]'",  # fix119: fix118 motion semantics, label dropped, secret still redacted (stale pin)
            "'the arrangement shows [redacted]'",
            "'my password: [redacted]'",
            "'visit https://example.com/path?x=1 now'",
            "\"that's what you enter hunter2secret\"",
            "'[redacted]'",
        ])

    def test_prefilter_matches_stdlib_on_traps(self):
        out = fresh(
            "import re as std, motion\n"
            "cache=motion.re\n"
            "cases=["
            "(r'(https?://[^\\s?#]+)', 'see http://x.test/a', 0),"
            "(r'(https?://[^\\s?#]+)', 'see https://x.test/a', 0),"
            "(r'password-?wise\\s+(\\S+)', 'passwordwise hunter2', 0),"
            "(r'password-?wise\\s+(\\S+)', 'password-wise hunter2', 0),"
            "(r\"that'?s what\", \"thats what\", 0),"
            "(r\"that'?s what\", \"that's what\", 0),"
            "(r'(?:alpha|beta)\\s+code\\s+is\\s+(.+)', 'beta code is x', 2),"
            "(r'(?:alpha|beta)\\s+code\\s+is\\s+(.+)', 'gamma code is x', 2),"
            "(r'(?=secret)secret\\s+(\\S+)', 'secret hunter2', 0),"
            "(r'pass\\s*word', 'password', 0),"
            "(r'a+b+c', 'abbc', 0),"
            "(r'colou?r', 'color', 0),"
            "(r'colou?r', 'colour', 0)]\n"
            "for pat,s,fl in cases:\n"
            "    a=cache.search(pat,s,flags=fl); b=std.search(pat,s,fl)\n"
            "    print((a.group(0) if a else None)==(b.group(0) if b else None))\n"
            "    print(cache.sub(pat,'[x]',s,flags=fl)==std.sub(pat,'[x]',s,flags=fl))\n")
        self.assertTrue(all(line == "True" for line in out.splitlines()),
                        out)

    def test_reserved_len_iter_without_deck_import(self):
        out = fresh(
            "import sys, app\n"
            "print(len(app._FACET_RESERVED))\n"
            "print('lexicon_deck' in sys.modules)\n"
            "print('tallage' in app._FACET_RESERVED,"
            " 'prebend' in app._FACET_RESERVED,"
            " 'gala' in app._FACET_RESERVED,"
            " 'definitely-not-reserved-xyz' in app._FACET_RESERVED)\n"
            "print(app._FACET_RESERVED._member('gala'),"
            " 'lexicon_deck' in sys.modules)\n")
        self.assertEqual(out.splitlines(), [
            "9995603", "False", "True True False False", "False False"])


if __name__ == "__main__":
    unittest.main()
