"""merlin-challenge14: _CORE68/_MULTI69 deleted; honesty-v11.

'coast' is a descriptive segment boundary like 'shore'/'plain':
a two-place phrase whose first segment ends in 'coast' splits
into two segments, whatever connector joins them. A single
coast segment alone is still not a multi-place phrase.
"""
import unittest

import honesty


class CoastBoundary(unittest.TestCase):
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

    def test_coast_then_plain_pair(self):
        self.assertEqual(
            self.zones(
                "mountain village western alaska town nome bering "
                "sea coast aligned opposite danilovka volgograd "
                "oblast town volgograd volga river steppe plain"),
            ["America/Nome", "Europe/Volgograd"])

    def test_coast_then_shore_pair(self):
        self.assertEqual(
            self.zones(
                "nome nome alaska bering sea coast inventedjoiner "
                "punta arenas punta arenas chile magellan shore"),
            ["America/Nome", "America/Punta_Arenas"])

    def test_coast_then_coast_pair(self):
        self.assertEqual(
            self.zones(
                "nome nome alaska bering sea coast wobbled beside "
                "punta arenas punta arenas chile magellan coast"),
            ["America/Nome", "America/Punta_Arenas"])

    def test_single_coast_segment_no_multi(self):
        self.assertEqual(
            self.zones("nome nome alaska bering sea coast"), [])


if __name__ == "__main__":
    unittest.main()
