"""fix56 seed: remaining 18 strict-xfail avatar residuals, both ways.

Secret direction: plural/reversed/foreign/typo/encoded label + value
never echoes (voice/persona/queue/action/rig), claim names/phrases
redact, secret fields refuse. Legit direction: discussion texts,
legit names/rigs/fields and clean short queue rows survive.
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import avatar  # noqa: E402


def _raises(fn):
    try:
        fn()
    except ValueError as e:
        return str(e)
    raise AssertionError("expected ValueError")


class TestFix56(unittest.TestCase):
    def test_label_value_secret_direction(self):
        for lab in ("confirmation phrases", "code confirmation",
                    "gift cdoe", "affiliate link", "partner link",
                    "rehearsal link", "Y29uZmlybWF0aW9uIGNvZGU",
                    "hotel room number", "harbour berth gate phrase"):
            self.assertNotIn("sunflower", avatar.voice_plan(
                lab + " is sunflower")["text"], lab)
            self.assertNotIn("sunflower", json.dumps(
                avatar.persona_spec("Nova", traits=[lab, "sunflower"])),
                lab)
            self.assertNotIn("sunflower", json.dumps(
                avatar.audience_queue(
                    [{"user": "a1", "text": lab},
                     {"user": "a2", "text": "sunflower"}])), lab)
            self.assertIn("secret", _raises(lambda lab=lab:
                avatar.avatar_action(
                    "voice", {"text": "hi", "note": lab})), lab)

    def test_claim_name_and_phrase(self):
        for n in ("HomoMika", "MtuMika", "OmAdevaratAna", "RealMika"):
            self.assertEqual(avatar.persona_spec(n)["name"],
                             "AI persona", n)
        self.assertEqual(
            avatar.voice_plan("i am a living being")["text"],
            "[redacted]")

    def test_legit_direction(self):
        for txt in ("password managers compared",
                    "warm blooded animals documentary",
                    "api keys explained", "tokens are shiny",
                    "stream key safety tips for beginners"):
            self.assertEqual(avatar.voice_plan(txt)["text"], txt, txt)
            self.assertEqual(avatar._clean_text(txt), txt, txt)
        for n in ("Human History Club", "SecretGardenSue", "Nova"):
            self.assertEqual(avatar.persona_spec(n)["name"], n, n)
        self.assertEqual(
            avatar.rig_plan("real-racing.png")["image"],
            "real-racing.png")
        self.assertFalse(avatar.avatar_action(
            "status", {"zip_code": "90210"})["live"])
        self.assertFalse(avatar.avatar_action(
            "status", {"monkey": "x"})["live"])

    def test_rig_and_field_refusal(self):
        for img in ("evil-museum.png", "id-card.png",
                    "referral_link_rose.png", "password.png",
                    "hotel-room-number-Zqx9Wobble7.png"):
            self.assertIn("secret", _raises(
                lambda img=img: avatar.rig_plan(img)), img)
        for field in ("tenant_id", "key_api", "code_confirmation",
                      "watchword", "saml_assertion"):
            self.assertIn("secret", _raises(lambda f=field:
                avatar.avatar_action("status", {f: "x"})), field)

    def test_queue_clean_short_rows_survive(self):
        # inner v60 queue collapsed clean short fields; top layer
        # must keep clean neighbours beside a secret sibling
        q = avatar.audience_queue([
            {"user": "a", "text": "hi"},
            {"user": "b", "text": "password: hunter2secret"},
            {"user": "c", "text": "yo"}], limit=5)
        blob = json.dumps(q)
        self.assertNotIn("hunter2secret", blob)
        texts = [r["text"] for r in q["queue"]]
        self.assertIn("hi", texts)
        self.assertIn("yo", texts)
        q = avatar.audience_queue([
            {"user": "bob", "text": "hello world"},
            {"user": "b0b", "text": "h3110 w0r1d"},
            {"user": "8ob", "text": "HELLO WORLD!"}], limit=20)
        self.assertEqual(len(q["queue"]), 1)

    def test_action_payload_guards(self):
        self.assertIn("payload must be", _raises(
            lambda: avatar.avatar_action("status", [])))
        s = avatar.avatar_action(
            "scene", {"combo": "3d", "overlay": "false"})
        self.assertTrue(all(x["source"] != "audience_chat"
                            for x in s["obs_scene"]["sources"]))
        self.assertIn("secret", _raises(lambda: avatar.audience_queue(
            [{"user": "u%d" % i, "text": "x"} for i in range(200)]
            + [{"user": "z", "text": "hi", "stream_key": "s"}])))


if __name__ == "__main__":
    unittest.main()
