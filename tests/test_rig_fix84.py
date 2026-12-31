"""fix84 seed: fix54 rig regression (avatar-v93/v94 copy-forward).

fix78/fix81 restored only the queue surface; voice/persona/scene/
rig/action stayed on v93/v94 wrappers, regressing fix54 rig exact
legit (private-school refused) and fix56 surfaces (claim names kept,
legit names redacted, label+value echoed, scene action refused).
Both directions pinned, plus v93/v94 new-family guard preserved.
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import avatar  # noqa: E402


class RigFix84(unittest.TestCase):
    def test_rig_exact_legit_tail_refused(self):
        parts = list(avatar.PARTS)
        for name in ("secret-garden.png", "private-school.png",
                     "real-racing.png"):
            self.assertEqual(
                avatar.rig_plan(name, parts, 100, 100)["image"], name)
        for name in ("secret-garden-rose.png",
                     "private-school-rose.png", "password.png",
                     "evil-museum.png"):
            with self.assertRaises(ValueError):
                avatar.rig_plan(name, parts, 100, 100)

    def test_persona_claim_and_legit_names(self):
        for n in ("HomoMika", "MtuMika", "RealMika"):
            self.assertEqual(avatar.persona_spec(n)["name"],
                             "AI persona", n)
        for n in ("Human History Club", "SecretGardenSue", "Nova"):
            self.assertEqual(avatar.persona_spec(n)["name"], n, n)

    def test_voice_label_value_and_legit(self):
        self.assertNotIn("sunflower", avatar.voice_plan(
            "confirmation phrases is sunflower")["text"])
        self.assertEqual(avatar.voice_plan(
            "password managers compared")["text"],
            "password managers compared")
        self.assertEqual(avatar.voice_plan(
            "i am a living being")["text"], "[redacted]")

    def test_action_scene_and_fields(self):
        s = avatar.avatar_action(
            "scene", {"combo": "3d", "overlay": "false"})
        self.assertTrue(all(x["source"] != "audience_chat"
                            for x in s["obs_scene"]["sources"]))
        self.assertFalse(avatar.avatar_action(
            "status", {"zip_code": "90210"})["live"])
        with self.assertRaises(ValueError):
            avatar.avatar_action(
                "voice", {"text": "hi",
                          "note": "confirmation phrases"})
        with self.assertRaises(ValueError):
            avatar.avatar_action("status", {"tenant_id": "x"})

    def test_new_family_guard_preserved(self):
        # v93/v94 new cont+tail family: label+value never echoes
        cont = sorted(avatar._V94_CONT - avatar._V92_CONT)[0]
        tail = sorted(avatar._V94_TAIL - avatar._V92_TAIL)[0]
        txt = cont + " " + tail + " is sunflower"
        self.assertNotIn("sunflower",
                         avatar.voice_plan(txt)["text"])
        self.assertNotIn("sunflower", json.dumps(
            avatar.persona_spec("Nova", traits=[txt])))
        with self.assertRaises(ValueError):
            avatar.avatar_action("voice", {"text": "hi",
                                           "note": txt})

    def test_huge_persona_still_bounded(self):
        import time
        start = time.time()
        r = avatar.persona_spec(
            "Mimi", traits=["x" * 20000 + " password: hunter2"])
        self.assertLess(time.time() - start, 8.0)
        self.assertNotIn("hunter2", json.dumps(r))


if __name__ == "__main__":
    unittest.main()
