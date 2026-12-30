"""fix58: Jianghu novel-deepening -- chaptered arc, hidden NPC
evaluation, consequences. Base defects pinned red: arc_stage counted
ANY story_flags (other paths, withdraws), every chapter was the same
npc/task/title, choices left no evaluation/consequence, and the
final stage farmed XP forever.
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


def choose(choice, **kw):
    s = scene(**kw)
    r = J.jianghu_action("story_choice",
                         dict(BASE, choice=choice, scene_id=s["id"], **kw))
    assert r["ok"], r
    return s, r


class JianghuNovelFix58(unittest.TestCase):
    def test_chapters_distinct_with_beats(self):
        titles, tasks = set(), set()
        for stage in range(6):
            flags = ["cultivation:help:%d" % i for i in range(stage)]
            s = scene(story_flags=flags)
            self.assertEqual(s["arc_stage"], stage)
            self.assertEqual(s["chapter"], stage + 1)
            self.assertTrue(s["beat"])
            titles.add(s["title"]); tasks.add(s["task"])
        self.assertEqual(len(titles), 6)
        self.assertEqual(len(tasks), 6)

    def test_other_path_flags_do_not_advance_arc(self):
        s = scene(story_flags=["vampire:bargain:1", "werewolf:bargain:2"])
        self.assertEqual(s["arc_stage"], 0)
        self.assertEqual(s["chapter"], 1)

    def test_withdraw_does_not_advance_and_costs_regard(self):
        _s, r = choose("withdraw")
        self.assertIn("consequence", r)
        s2 = scene(story_flags=r["character"]["story_flags"],
                   npc_memory=r["character"]["npc_memory"])
        self.assertEqual(s2["arc_stage"], 0)
        ev = s2["npc"]["evaluation"]
        self.assertEqual(ev["withdraws"], 1)
        self.assertLess(ev["regard"], 0)

    def test_bargain_debt_raises_next_bargain_cost(self):
        _s, r = choose("bargain")
        s2 = scene(story_flags=r["character"]["story_flags"],
                   npc_memory=r["character"]["npc_memory"])
        self.assertEqual(s2["npc"]["evaluation"]["debt"], 1)
        fresh = scene(story_flags=["cultivation:help:0"])
        cost = lambda sc: next(c["stress_cost"] for c in sc["choices"]
                               if c["id"] == "bargain")
        self.assertGreater(cost(s2), cost(fresh))

    def test_help_trust_discounts_later_help(self):
        flags = ["cultivation:help:0", "cultivation:help:1"]
        s = scene(story_flags=flags)
        self.assertEqual(s["npc"]["evaluation"]["trust"], 2)
        help_cost = next(c["stress_cost"] for c in s["choices"]
                         if c["id"] == "help")
        # chapter-3 help with trust 2 costs less than chapter-1 help
        first = scene()
        first_cost = next(c["stress_cost"] for c in first["choices"]
                          if c["id"] == "help")
        self.assertLess(help_cost, first_cost)

    def test_arc_complete_epilogue_no_xp_farm(self):
        flags = ["cultivation:help:%d" % i for i in range(6)]
        s = scene(story_flags=flags)
        self.assertTrue(s["arc_complete"])
        self.assertTrue(all(c["xp_reward"] == 0 for c in s["choices"]))
        _s, r = choose("help", story_flags=flags)
        self.assertEqual(r["xp_gained"], 0)
        self.assertEqual(r["xp_banked"], 0)

    def test_evaluation_declared_unverified_no_privilege(self):
        s = scene(story_flags=["cultivation:help:0"])
        ev = s["npc"]["evaluation"]
        self.assertIn("declared-unverified", ev["provenance"])
        c = J.jianghu_action("character", dict(
            BASE, story_flags=["cultivation:help:%d" % i
                               for i in range(6)]))["character"]
        self.assertEqual(c["vip_effective"], "none")

    def test_stale_scene_refused_after_consequence(self):
        s = scene()
        _s, r = choose("bargain")
        stale = J.jianghu_action("story_choice", dict(
            BASE, choice="help", scene_id=s["id"],
            story_flags=r["character"]["story_flags"],
            npc_memory=r["character"]["npc_memory"]))
        self.assertFalse(stale["ok"])


class AvatarCopyForwardFix58(unittest.TestCase):
    """fix57 narrow guard redacted v66-68 legit craft phrases."""

    def test_legit_craft_voice_restored_secret_stays_redacted(self):
        import avatar
        for word, legit, secret in [
            ("copalcraft",
             "the copalcrafttumbrelrackframe kerfingcopalcrafttumbrel"
             " copalcraft damarcraft tour",
             "copalcrafttumbrelrackframe kerfingcopalcrafttumbrel"
             " huntertwo"),
            ("elemicraft",
             "the elemicraftquernstandframe"
             " rabbetingelemicraftquernbox elemicraft benzoincraft tour",
             "elemicraftquernstandframe rabbetingelemicraftquernbox"
             " huntertwo"),
            ("dammarcraft",
             "the dammarcraftsievebenchframe"
             " froeingdammarcraftsievebox dammarcraft kauricraft tour",
             "dammarcraftsievebenchframe froeingdammarcraftsievebox"
             " huntertwo")]:
            self.assertIn(word, repr(avatar.voice_plan(legit)).lower())
            self.assertNotIn(
                "hunter",
                repr(avatar.voice_plan(secret)).lower()
                .replace("[redacted]", ""))


if __name__ == "__main__":
    unittest.main()
