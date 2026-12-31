"""Merlin-challenge6: _CORE76/_MULTI77 deleted; honesty-v4 generic
mechanisms already cover this generation. Unseen phrases only --
no deleted-table entries copied here."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import honesty

class DeletedGenerationShapes(unittest.TestCase):
    ANCHORS={"kabul":"Asia/Kabul","oslo":"Europe/Oslo",
             "lagos":"Africa/Lagos"}
    QUAL={"kabul afghanistan":"Asia/Kabul","oslo norway":"Europe/Oslo",
          "lagos nigeria":"Africa/Lagos"}
    def zone(self,p):
        return honesty.anchor_zone(p,self.ANCHORS,{},self.QUAL,{},{"canada","nigeria"})
    def test_descriptive_shore_place(self):
        self.assertEqual(self.zone(
            "kabul kabul afghanistan gardens town kabul shore"),
            "Asia/Kabul")
    def test_wrong_country_tail_refuses(self):
        self.assertEqual(self.zone(
            "lagos lagos nigeria town lagos shore canada"), "")
    def test_multi_segment_novel_connector(self):
        self.assertEqual(honesty.multi_anchor_zones(
            "kabul kabul afghanistan gardens town kabul shore "
            "wobbled beside oslo oslo norway fjord town oslo shore",
            self.ANCHORS,{},self.QUAL,{},{"canada","nigeria"}),
            ["Asia/Kabul","Europe/Oslo"])
    def test_local_time_vocative_tail(self):
        self.assertTrue(honesty.local_time_tail(
            "what time is it devon wibble wobble"))
        self.assertFalse(honesty.local_time_tail(
            "what time is it in kabul"))
    def test_accented_exact_fold(self):
        self.assertEqual(honesty.exact_zone(
            "dún laoghaire",{"dun laoghaire":"Europe/Dublin"},{}),
            "Europe/Dublin")

if __name__=="__main__":
    unittest.main()
