"""fix104 seed: avatar import must not compile 242 regexes eagerly.

Original: import avatar ~11.9s, 9.7s of it re.compile of huge
alternations. Lazy proxies compile on first use; semantics identical.
"""
import os
import re
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import avatar  # noqa: E402


class AvatarImportFix104(unittest.TestCase):
    def test_fresh_import_fast(self):
        code = ("import time,sys;sys.path.insert(0,'src');"
                "t0=time.time();import avatar;"
                "print(round(time.time()-t0,2))")
        root = os.path.join(os.path.dirname(__file__), "..", "..")
        p = subprocess.run([sys.executable, "-c", code], cwd=root,
                           capture_output=True, text=True, timeout=60,
                           env={**os.environ, "DEVON_MOCK": "1"})
        self.assertEqual(p.returncode, 0, p.stderr[-500:])
        self.assertLess(float(p.stdout.strip().splitlines()[-1]), 4.0)

    def test_lazy_equivalence(self):
        samples = ["hello world", "my landlord raised my rent",
                   "landlord phone is 555-0100", "x" * 200]
        for name in ("_CLAIM24_RE", "_GENERIC24_RE", "_V39_CONT_RE",
                     "_V39_GLUED" if hasattr(avatar, "_V39_GLUED")
                     else "_V38_CONT_RE", "_EMAIL_RE", "_SECRET_RE"):
            lazy = getattr(avatar, name)
            for s in samples:
                got = lazy.search(s)
                # equivalence vs a fresh compile of the same pattern+flags
                ref = re.compile(lazy.pattern, lazy.flags).search(s)
                self.assertEqual(bool(got), bool(ref), (name, s[:30]))
                if got and ref:
                    self.assertEqual(got.group(0), ref.group(0), name)

    def test_pattern_and_flags_delegate(self):
        self.assertIsInstance(avatar._EMAIL_RE.pattern, str)
        self.assertIn("@", avatar._EMAIL_RE.pattern)
        self.assertEqual(avatar._CAMEL24_RE.sub(" ", "camelCase"), "camel Case")
        self.assertEqual(avatar._EMAIL_RE.findall("a@b.co c@d.io"),
                         ["a@b.co", "c@d.io"])

    def test_re_compile_restored(self):
        pat = re.compile("a+")
        self.assertIsInstance(pat, re.Pattern)
        self.assertEqual(pat.search("caaab").group(0), "aaa")

    def test_persona_action_smoke(self):
        p = avatar.persona_spec("Mimi", ["cheerful"], ["lets go!"])
        self.assertIsInstance(p, dict)
        self.assertEqual(len(avatar.avatar_action("catalog")["projects"]), 20)


if __name__ == "__main__":
    unittest.main()
