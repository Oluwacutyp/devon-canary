"""Merlin-challenge2: _CORE80/_MULTI81 deleted; generic honesty v2.
Unseen phrases only -- no deleted-table entries copied here."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import honesty


class FoldAndExact(unittest.TestCase):
    QUAL = {"rath maoinis": "Europe/Dublin",
            "naeroy": "Europe/Oslo", "orland": "Europe/Oslo"}

    def test_fold_diacritics(self):
        self.assertEqual(honesty.fold("ráth maoinis"), "rath maoinis")
        self.assertEqual(honesty.fold("nærøy"), "naeroy")
        self.assertEqual(honesty.fold("ørland"), "orland")
        self.assertEqual(honesty.fold("straße"), "strasse")

    def test_exact_zone_accented_unseen(self):
        self.assertEqual(
            honesty.exact_zone("ráth maoinis", {}, self.QUAL),
            "Europe/Dublin")
        self.assertEqual(
            honesty.exact_zone("nowhereville", {}, self.QUAL), "")

    def test_qualified_wins_over_anchor(self):
        self.assertEqual(
            honesty.exact_zone("naeroy", {"naeroy": "UTC"}, self.QUAL),
            "Europe/Oslo")


class MultiAnchor(unittest.TestCase):
    ANCHORS = {"kabul": "Asia/Kabul", "oslo": "Europe/Oslo",
               "lagos": "Africa/Lagos"}
    QUAL = {"kabul afghanistan": "Asia/Kabul",
            "oslo norway": "Europe/Oslo", "lagos nigeria": "Africa/Lagos"}

    def zones(self, place):
        return honesty.multi_anchor_zones(
            place, self.ANCHORS, {}, self.QUAL, {}, set())

    def test_two_descriptive_segments_any_connector(self):
        # Connector words are invented here; shore boundaries split.
        self.assertEqual(
            self.zones("kabul kabul afghanistan gardens shore "
                       "wobbled beside oslo oslo norway fjord shore"),
            ["Asia/Kabul", "Europe/Oslo"])

    def test_single_segment_not_multi(self):
        self.assertEqual(
            self.zones("kabul kabul afghanistan gardens shore"), [])

    def test_unresolved_segment_dropped_not_guessed(self):
        self.assertEqual(
            self.zones("nowhereville nowhere shore "
                       "oslo oslo norway fjord shore"), [])


class LocalTail2(unittest.TestCase):
    def test_wider_prefixes(self):
        for q in ("got the time devon some garble",
                  "tell me the time devon some garble",
                  "clock check devon some garble",
                  "whats the time devon some garble"):
            self.assertTrue(honesty.local_time_tail(q), q)

    def test_place_asks_not_local(self):
        self.assertFalse(honesty.local_time_tail("time in kabul"))
        self.assertFalse(honesty.local_time_tail(
            "got the time in kabul please"))


if __name__ == "__main__":
    unittest.main()
