"""fix73: novels honesty -- chapter progress must be a contiguous,
possible history, consequences must not claim effects that did not
happen, and canned template beats must be labelled as canned.
Base defects: forged/noncontiguous stage flags advanced the chapter
count (help:5 alone -> Chapter 2, help:0/2/4 -> Chapter 4), help+
bargain on one stage double-counted trust and debt, repeat withdraw
claimed "regard falls" while regard was unchanged, and the scene
presented six canned beats (identical for every path) with no
content provenance.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import jianghu as J

BASE = {"name": "Adaeze", "path": "cultivation", "district": "Lekki",
        "home_district": "Lekki", "state": "active", "stress": 0}


def scene(**kw):
    r = J.jianghu_action("story", dict(BASE, **kw))
    assert r["ok"], r
    return r["scene"]


class NovelsHonestyFix73(unittest.TestCase):
    def test_future_stage_flag_does_not_advance_chapter(self):
        s = scene(story_flags=["cultivation:help:5"])
        self.assertEqual(s["arc_stage"], 0)
        self.assertEqual(s["chapter"], 1)
        ev = s["npc"]["evaluation"]
        self.assertEqual(ev["chapters_done"], [])
        self.assertEqual(ev["trust"], 0)
        self.assertEqual(ev["ignored_noncontiguous"], [5])

    def test_noncontiguous_flags_count_prefix_only(self):
        s = scene(story_flags=["cultivation:help:0",
                               "cultivation:help:2",
                               "cultivation:help:4"])
        self.assertEqual(s["arc_stage"], 1)
        self.assertEqual(s["chapter"], 2)
        ev = s["npc"]["evaluation"]
        self.assertEqual(ev["chapters_done"], [0])
        self.assertEqual(ev["trust"], 1)
        self.assertEqual(ev["ignored_noncontiguous"], [2, 4])

    def test_both_choices_one_stage_no_double_credit(self):
        s = scene(story_flags=["cultivation:help:0",
                               "cultivation:bargain:0"])
        ev = s["npc"]["evaluation"]
        self.assertEqual(ev["trust"], 0)
        self.assertEqual(ev["debt"], 0)
        self.assertEqual(ev["conflicted_stages"], [0])
        self.assertEqual(s["arc_stage"], 1)

    def test_forged_future_flag_pruned_on_choice(self):
        s = scene(story_flags=["cultivation:help:5"])
        r = J.jianghu_action("story_choice", dict(
            BASE, choice="help", scene_id=s["id"],
            story_flags=["cultivation:help:5"]))
        self.assertTrue(r["ok"], r)
        self.assertNotIn("cultivation:help:5",
                         r["character"]["story_flags"])
        s2 = scene(story_flags=r["character"]["story_flags"])
        self.assertEqual(s2["arc_stage"], 1)
        self.assertEqual(s2["chapter"], 2)

    def test_repeat_withdraw_consequence_honest(self):
        flags = []
        consequences = []
        for _ in range(2):
            s = scene(story_flags=flags)
            r = J.jianghu_action("story_choice", dict(
                BASE, choice="withdraw", scene_id=s["id"],
                story_flags=flags))
            self.assertTrue(r["ok"], r)
            consequences.append(r["consequence"])
            flags = r["character"]["story_flags"]
            self.assertEqual(r["evaluation"]["regard"], -1)
        self.assertIn("regard falls", consequences[0])
        self.assertNotIn("regard falls", consequences[1])
        self.assertIn("already", consequences[1])

    def test_scene_labels_canned_content(self):
        s = scene()
        prov = s["content_provenance"].lower()
        self.assertIn("canned", prov)
        self.assertIn("not generated", prov)
        self.assertIn("declared-unverified",
                      s["npc"]["evaluation"]["provenance"])


if __name__ == "__main__":
    unittest.main()
