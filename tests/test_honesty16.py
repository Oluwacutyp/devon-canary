"""merlin-challenge16: _CORE66/_MULTI67 deleted; honesty-v13.

'delta' is a descriptive segment boundary like
'shore'/'plain'/'coast'/'valley': a two-place phrase whose first
segment ends in 'delta' splits into two segments, whatever
connector joins them. A single delta segment alone is not a
multi-place phrase.
"""
import unittest

import honesty


class DeltaBoundary(unittest.TestCase):
    ANCHORS = {"kuching": "Asia/Kuching",
               "saint helier": "Europe/Jersey",
               "sarajevo": "Europe/Sarajevo"}
    QUAL = {"kuching sarawak": "Asia/Kuching",
            "saint helier jersey": "Europe/Jersey",
            "sarajevo bosnia": "Europe/Sarajevo"}
    COUNTRIES = {"jersey", "bosnia"}

    def zones(self, place):
        return honesty.multi_anchor_zones(
            place, self.ANCHORS, {}, self.QUAL, {}, self.COUNTRIES)

    def test_delta_then_shore_pair(self):
        self.assertEqual(
            self.zones(
                "bintulu sarawak town kuching sarawak river delta "
                "bookended against saint peter jersey town saint "
                "helier jersey channel island shore"),
            ["Asia/Kuching", "Europe/Jersey"])

    def test_delta_then_valley_pair_invented_connector(self):
        self.assertEqual(
            self.zones(
                "kuching kuching sarawak river delta inventedjoiner "
                "sarajevo sarajevo bosnia miljacka river valley"),
            ["Asia/Kuching", "Europe/Sarajevo"])

    def test_single_delta_segment_no_multi(self):
        self.assertEqual(
            self.zones("kuching kuching sarawak river delta"), [])


if __name__ == "__main__":
    unittest.main()
