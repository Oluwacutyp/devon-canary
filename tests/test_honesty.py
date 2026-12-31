"""Merlin-challenge1: delete bytes, ambiguity-as-question,
cold-start honesty. Generic mechanisms, unseen phrases."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import honesty


class AnchorZone(unittest.TestCase):
    ANCHORS = {"kabul": "Asia/Kabul", "cambridge": "Europe/London",
               "lagos": "Africa/Lagos", "istanbul": "Europe/Istanbul"}
    QUAL = {"kabul afghanistan": "Asia/Kabul",
            "cambridge england": "Europe/London",
            "lagos nigeria": "Africa/Lagos"}
    AMBIG = {"cambridge": "Cambridge, England or Massachusetts"}

    def zone(self, place):
        return honesty.anchor_zone(place, self.ANCHORS, self.AMBIG,
                                   self.QUAL, {}, {"canada", "vietnam"})

    def test_derived_home_qualifier_unseen_phrase(self):
        # afghanistan is learned from the registry, not a phrase table.
        self.assertEqual(
            self.zone("kabul babur gardens afghanistan shore airport"),
            "Asia/Kabul")

    def test_wrong_tail_refused(self):
        self.assertEqual(self.zone("lagos canada shore"), "")

    def test_ambiguous_anchor_needs_qualifier(self):
        self.assertEqual(self.zone("the cambridge area"), "")
        self.assertEqual(self.zone("cambridge england town"),
                         "Europe/London")


class AmbiguityQuestion(unittest.TestCase):
    AMBIG = {"cambridge": "Cambridge, England or Massachusetts",
             "halifax": "spans multiple time zones"}

    def test_descriptive_ambiguous_asks(self):
        q = honesty.ambiguity_question("the cambridge area", self.AMBIG)
        self.assertIn("which one?", q)
        self.assertIn("Massachusetts", q)

    def test_qualified_not_reasked(self):
        self.assertEqual(
            honesty.ambiguity_question("cambridge england", self.AMBIG),
            "")

    def test_no_anchor_no_question(self):
        self.assertEqual(
            honesty.ambiguity_question("nowhereville", self.AMBIG), "")


class LocalTailAndCold(unittest.TestCase):
    def test_local_tail(self):
        self.assertTrue(honesty.local_time_tail(
            "what time is it devon some garble"))
        self.assertTrue(honesty.local_time_tail("current time please"))
        self.assertFalse(honesty.local_time_tail("time in lagos"))
        self.assertFalse(honesty.local_time_tail("time at the airport"))

    def test_cold_start_honest(self):
        cold = honesty.cold_start_status(1000.0, False, False, now=1005.0)
        self.assertEqual(cold["state"], "cold")
        self.assertFalse(cold["live"])
        self.assertIn("not live yet", cold["note"])
        warm = honesty.cold_start_status(1000.0, True, False, now=2000.0)
        self.assertEqual(warm["state"], "warm")
        self.assertFalse(warm["live"])  # landed/warm != live proof


if __name__ == "__main__":
    unittest.main()
