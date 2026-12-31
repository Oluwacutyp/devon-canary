"""Merlin-challenge5: _CORE77/_MULTI78 deleted; honesty-v4.
Unseen phrases only -- no deleted-table entries copied here."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import honesty

class SubsumedAnchor(unittest.TestCase):
    ANCHORS={"los":"Africa/Lagos","los angeles":"America/Los_Angeles",
             "wake":"Pacific/Wake","wake island":"Pacific/Wake",
             "pacific":"America/Los_Angeles"}
    QUAL={"los angeles california":"America/Los_Angeles",
          "wake island pacific":"Pacific/Wake"}
    def zone(self,p):
        return honesty.anchor_zone(p,self.ANCHORS,{},self.QUAL,{},set())
    def test_short_anchor_inside_longer_different_zone_not_counted(self):
        # standalone 'los feliz' plus three 'los angeles': the three
        # subsumed 'los' mentions must not make it Lagos.
        self.assertEqual(self.zone(
            "los feliz village los angeles los angeles california "
            "town los angeles bay california shore"),
            "America/Los_Angeles")
    def test_same_zone_longer_anchor_does_not_subsume(self):
        # 'wake' inside same-zone 'wake island' still counts, so the
        # scenery anchor 'pacific' cannot outscore Wake.
        self.assertEqual(self.zone(
            "wake channel pacific wake island pacific town "
            "wake island wake pacific shore"), "Pacific/Wake")
    def test_standalone_short_anchor_still_resolves(self):
        self.assertEqual(self.zone("los los lagos town los shore"),
                         "Africa/Lagos")

class MultiSegment5(unittest.TestCase):
    def test_subsumed_segment_pair_novel_connector(self):
        anchors={"los":"Africa/Lagos","los angeles":"America/Los_Angeles",
                 "oslo":"Europe/Oslo"}
        qual={"los angeles california":"America/Los_Angeles",
              "oslo norway":"Europe/Oslo"}
        self.assertEqual(honesty.multi_anchor_zones(
            "los feliz los angeles los angeles california town "
            "los angeles shore zanzibared beside oslo oslo norway "
            "fjord town oslo shore", anchors, {}, qual, {}, set()),
            ["America/Los_Angeles","Europe/Oslo"])

if __name__=="__main__":
    unittest.main()
