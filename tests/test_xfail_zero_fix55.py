"""fix55 seed: registry cluster both directions + ZERO wiring."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import avatar  # noqa: E402


class Fix55(unittest.TestCase):
    def test_benign_exact_fields_and_rig_legit(self):
        for f in ("zip_code", "house_key"):
            self.assertIs(
                avatar.avatar_action("status", {f: "x"})["live"], False)
        for img in ("obs-overlay.png", "café-avatar.png",
                    "avatar.final.png", "key-light.png"):
            self.assertEqual(avatar.rig_plan(img, ["face"], 10, 10)["image"],
                             img)

    def test_secret_directions_stay_refused(self):
        for f in ("my_password_hash", "totp_secret_value", "pin_number"):
            with self.assertRaises(ValueError):
                avatar.avatar_action("status", {f: "x"})
        for img in ("secret-garden-rose.png", "mysecret.png",
                    "abandon_ability_able_about.png"):
            with self.assertRaises(ValueError):
                avatar.rig_plan(img, ["face"], 10, 10)
        # benign field name does not launder a secret-shaped value
        with self.assertRaises(ValueError):
            avatar.avatar_action("status", {"zip_code": "hunter2secret"})

    def test_split_label_value_redacted(self):
        p = avatar.persona_spec("Sunflower", ["password"])
        self.assertNotIn("Sunflower", json.dumps(p))
        p = avatar.persona_spec("Mimi", traits=["phone", "5551234567"])
        self.assertNotIn("5551234567", json.dumps(p))
        q = avatar.audience_queue(
            [{"user": "a", "text": "my password is"},
             {"user": "b", "text": "hunter2secret"}])
        self.assertNotIn("hunter2secret", json.dumps(q))
        self.assertEqual(
            avatar.voice_plan("confirmation code sunflower")["text"],
            "[redacted]")

    def test_legit_restore_and_encoded_redaction(self):
        self.assertIn("walnut armoire knob repair workshop",
                      repr(avatar.voice_plan(
                          "the walnut armoire knob repair workshop")))
        self.assertNotIn("alpha bravo", repr(avatar.voice_plan(
            "mizuya catch design alpha bravo")))
        r = avatar.lipsync_timeline(
            "hello chat, stream key: hunter2secret see https://x.example/a")
        self.assertNotIn("hunter2secret", json.dumps(r))
        self.assertEqual(r["visemes"][0]["viseme"], "HH")

    def test_queue_canonical_user_cap_and_clean_text(self):
        q = avatar.audience_queue(
            [{"user": u, "text": "msg%d" % i, "priority": 10}
             for i, u in enumerate(
                 ["Alice", "alice", "ALICE", "Alice ", "alice"])],
            limit=20)
        self.assertEqual(len(q["queue"]), 2)
        self.assertEqual(q["queue"][0]["text"], "msg0")

    def test_zero_modules_wired_and_registry_retired(self):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import test_pytest_style_fix26 as agg
        self.assertIn("test_mainnav_back", agg.MODULES)
        self.assertIn("test_mainnav_owners", agg.MODULES)
        self.assertEqual(len(agg.MODULES), 30)  # fix141 zero30 audit
        # fix56 retired the remaining 18; registry empty
        self.assertEqual(len(agg.EXPECTED_FAIL), 0)
        for gone in ("test_breaker8_regressions",
                     "test_lipsync_strips_secrets_and_links",
                     "test_benign_compound_fields_not_refused"):
            self.assertFalse(any(k[1] == gone
                                 for k in agg.EXPECTED_FAIL), gone)


if __name__ == "__main__":
    unittest.main()
