"""merlin-challenge15: _CORE67/_MULTI68 deleted; honesty-v12.

'valley' is a descriptive segment boundary like
'shore'/'plain'/'coast': a two-place phrase whose first segment
ends in 'valley' splits into two segments, whatever connector
joins them. Exact qualified-registry descriptive keys may end
at 'coast'/'delta'/'valley' (airport tail stripped); contained
but not exact keys never resolve.
"""
import unittest

import honesty


class ValleyBoundary(unittest.TestCase):
    ANCHORS = {"nome": "America/Nome",
               "volgograd": "Europe/Volgograd",
               "punta arenas": "America/Punta_Arenas"}
    QUAL = {"nome alaska": "America/Nome",
            "volgograd russia": "Europe/Volgograd",
            "punta arenas chile": "America/Punta_Arenas"}
    COUNTRIES = {"russia", "chile"}

    def zones(self, place):
        return honesty.multi_anchor_zones(
            place, self.ANCHORS, {}, self.QUAL, {}, self.COUNTRIES)

    def test_valley_then_coast_pair(self):
        self.assertEqual(
            self.zones(
                "mountain village western alaska town nome yukon "
                "river valley aligned opposite danilovka volgograd "
                "oblast town volgograd volga river coast"),
            ["America/Nome", "Europe/Volgograd"])

    def test_valley_then_shore_pair(self):
        self.assertEqual(
            self.zones(
                "nome nome alaska yukon river valley inventedjoiner "
                "punta arenas punta arenas chile magellan shore"),
            ["America/Nome", "America/Punta_Arenas"])

    def test_single_valley_segment_no_multi(self):
        self.assertEqual(
            self.zones("nome nome alaska yukon river valley"), [])


class QualifiedLandformKeys(unittest.TestCase):
    QUAL = {"salvador bahia atlantic coast": "America/Bahia",
            "kuching sarawak river delta": "Asia/Kuching",
            "nome yukon river valley": "America/Nome"}

    def test_coast_key_airport_tail(self):
        self.assertEqual(
            honesty.qualified_zone(
                "salvador bahia atlantic coast airport", self.QUAL),
            "America/Bahia")

    def test_delta_key_airport_tail(self):
        self.assertEqual(
            honesty.qualified_zone(
                "kuching sarawak river delta airport", self.QUAL),
            "Asia/Kuching")

    def test_valley_key(self):
        self.assertEqual(
            honesty.qualified_zone(
                "nome yukon river valley", self.QUAL),
            "America/Nome")

    def test_contained_not_exact_never_resolves(self):
        self.assertEqual(
            honesty.qualified_zone(
                "wibble salvador bahia atlantic coast", self.QUAL),
            "")
        self.assertEqual(
            honesty.qualified_zone(
                "salvador bahia atlantic coast canada", self.QUAL),
            "")


if __name__ == "__main__":
    unittest.main()
