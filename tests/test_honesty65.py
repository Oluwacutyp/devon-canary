"""merlin-challenge65: _MULTI18 deleted (_CORE17 absent);
honesty-v62. No new mechanism needed: bare multi-place lists,
clocks/compare wrappers, airport-code pairs, same-zone dedupe
and qualified-segment resolution already cover the deleted
entries. Parity 12/12 (11 exact, 1 improved: qualified
'london england' resolves instead of asking); no entries
re-added."""
import unittest
import app
import honesty


def reply(q):
    return app._time_reply({}, "Africa/Lagos", q)


class Coverage65(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_bare_and_wrapped_multi(self):
        r = reply("time oslo kabul paris")
        self.assertIn("Europe/Oslo", r)
        self.assertIn("Asia/Kabul", r)
        self.assertIn("Europe/Paris", r)
        for q in ("clocks in oslo and kabul",
                  "compare time in oslo and kabul",
                  "oslo and kabul clocks"):
            r = reply(q)
            self.assertIn("Europe/Oslo", r, q)
            self.assertIn("Asia/Kabul", r, q)

    def test_airport_code_pair_and_dedupe(self):
        r = reply("lhr jfk time")
        self.assertIn("Europe/London", r)
        self.assertIn("America/New_York", r)
        r = reply("time in oslo and oslo norway")
        self.assertEqual(r.count("Europe/Oslo"), 1)

    def test_qualified_segment_resolves(self):
        # Improved over the deleted rewrite, which dropped the
        # qualifier and asked ambiguous.
        self.assertIn(
            "Europe/London",
            reply("time in london and london england"))
        # Bare ambiguous segment still asks; unknown refuses.
        self.assertIn(
            "ambiguous",
            reply("time in cambridge and cambridge england"))
        self.assertIn(
            "don't recognise",
            reply("time in nowhereville and oslo"))


if __name__ == "__main__":
    unittest.main()
