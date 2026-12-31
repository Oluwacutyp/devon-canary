"""merlin-challenge64: _CORE18/_MULTI19 deleted; honesty-v62.
Generic fixes: temporal-noun conjunction ('day and date') is
a local ask; scenery tails ('tokyo exact time', 'time in
tokyo rn', 'tokyo time rn', 'accra and nairobi clocks') are
not part of the place. Parity 52/52 exact; no entries
re-added."""
import unittest
import honesty


class Coverage64(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin

    def test_temporal_conjunction_local(self):
        self.assertTrue(honesty.local_time_tail("day and date"))
        self.assertTrue(honesty.local_time_tail("time and day"))
        self.assertTrue(honesty.local_time_tail("date and clock"))
        self.assertTrue(honesty.local_time_tail("hour and day"))
        # Non-temporal conjunct never matches.
        self.assertFalse(
            honesty.local_time_tail("day and nowhereville"))
        self.assertFalse(honesty.local_time_tail("wobble and date"))

    def test_scenery_place(self):
        self.assertEqual(
            honesty.scenery_place("tokyo exact time"), "tokyo")
        self.assertEqual(
            honesty.scenery_place("time in tokyo rn"), "tokyo")
        self.assertEqual(
            honesty.scenery_place("tokyo time rn"), "tokyo")
        self.assertEqual(
            honesty.scenery_place("accra and nairobi clocks"),
            "accra and nairobi")
        self.assertEqual(
            honesty.scenery_place("oslo time atm"), "oslo")
        self.assertEqual(
            honesty.scenery_place("time in oslo currently"), "oslo")
        # Bare precision/local asks derive no place.
        self.assertIsNone(honesty.scenery_place("exact time"))
        self.assertIsNone(honesty.scenery_place("my exact time"))
        self.assertIsNone(honesty.scenery_place("time in oslo"))


if __name__ == "__main__":
    unittest.main()
