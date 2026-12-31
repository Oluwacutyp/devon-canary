"""merlin-challenge55: _CORE27/_MULTI28 deleted; honesty-v62.

'not to <verb>' ('not to mention', invented 'not to wobble')
and bare accompaniment 'in tandem/parallel/concert/unison/
combination' (no trailing 'with') are generic connector
shapes in multi_anchor_zones. Both segments must resolve;
whole-phrase exact places never split; unresolved segments
fall through.
Parity 183/183 (_CORE27 138 + _MULTI28 45); no entries re-added.
"""
import unittest

import honesty


class Coverage55(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_not_to_and_bare_accompaniment_generic(self):
        anchors = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo"}
        qualified = {"kabul afghanistan": "Asia/Kabul",
                     "oslo norway": "Europe/Oslo"}
        for connector in ("not to mention", "not to wobble",
                          "in tandem", "in parallel", "in concert",
                          "in unison", "in combination"):
            self.assertEqual(
                honesty.multi_anchor_zones(
                    f"kabul afghanistan {connector} oslo norway",
                    anchors, {}, qualified, {}, ()),
                ["Asia/Kabul", "Europe/Oslo"], connector)

    def test_unresolved_segment_falls_through(self):
        self.assertEqual(
            honesty.multi_anchor_zones(
                "kabul afghanistan not to mention nowhereville",
                {"kabul": "Asia/Kabul"}, {},
                {"kabul afghanistan": "Asia/Kabul"}, {}, ()),
            [])


if __name__ == "__main__":
    unittest.main()
