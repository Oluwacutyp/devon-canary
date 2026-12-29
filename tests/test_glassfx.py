import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import glassfx as g


class Bezier(unittest.TestCase):
    def test_linear_identity(self):
        for x in (0, .25, .5, .75, 1):
            self.assertAlmostEqual(g.bezier_y(0, 0, 1, 1, x)["y"], x, places=5)

    def test_endpoints_and_monotonic_ease(self):
        s = g.easing_samples("ease-in-out")["samples"]
        self.assertEqual((s[0], s[-1]), (0.0, 1.0))
        self.assertTrue(all(a <= b for a, b in zip(s, s[1:])))

    def test_invalid_x_refused(self):
        self.assertFalse(g.bezier_y(-.2, 0, 1, 1, .5)["ok"])
        self.assertFalse(g.bezier_y(0, 0, 1.4, 1, .5)["ok"])
        self.assertFalse(g.easing_samples("nope")["ok"])


class SpringVariant(unittest.TestCase):
    def test_spring_lands_exact(self):
        r = g.spring_plan(170, 26, 1, 0, 100)
        self.assertTrue(r["ok"]); self.assertEqual(r["frames"][-1], 100)
        self.assertLessEqual(r["duration_ms"], 10000)

    def test_reduced_motion_instant(self):
        r = g.spring_plan(reduced_motion=True)
        self.assertTrue(r["instant"]); self.assertEqual(len(r["frames"]), 1)

    def test_undamped_refused_not_force_landed(self):
        r = g.spring_plan(500, 0, 1, 0, 1)
        self.assertFalse(r["ok"])
        self.assertIn("spring-not-settling", r["errors"])
        self.assertFalse(g.spring_plan(2000, 0, 0.1, 0, 1)["ok"])

    def test_variant_layout_prop_refused(self):
        r = g.variant_plan({"a": {"width": 10}}, ["a"])
        self.assertFalse(r["ok"])
        r = g.variant_plan({"a": {"opacity": 0}, "b": {"opacity": 1}},
                           ["a", "b"])
        self.assertTrue(r["ok"])


class NumberFlow(unittest.TestCase):
    def test_roll_up_grouping_aria(self):
        r = g.number_flow(999, 1000, prefix="$")
        self.assertTrue(r["ok"]); self.assertEqual(r["trend"], 1)
        self.assertEqual(r["aria"], "$1,000")
        self.assertTrue(any(d["roll"] for d in r["digits"]))

    def test_down_and_reduced(self):
        r = g.number_flow(50, 5, reduced_motion=True)
        self.assertEqual(r["trend"], -1)
        self.assertFalse(any(d["roll"] for d in r["digits"]))

    def test_secret_label_refused(self):
        self.assertFalse(g.number_flow(1, 2, label="password: hunter2")["ok"])


class Dnd(unittest.TestCase):
    def test_reorder_announce_keyboard(self):
        r = g.sortable_plan(["a", "b", "c"], "a", "c")
        self.assertEqual(r["order"], ["b", "c", "a"])
        self.assertIn("position 3 of 3", r["announce"])
        self.assertEqual(r["keyboard"]["cancel"], "Escape")

    def test_dupes_and_unknown_refused(self):
        self.assertFalse(g.sortable_plan(["a", "a"], "a", "a")["ok"])
        self.assertFalse(g.sortable_plan(["a"], "x", "a")["ok"])

    def test_collision_closest(self):
        r = g.rect_collision([0, 0, 10, 10],
                             {"near": [12, 0, 10, 10], "far": [200, 0, 10, 10]})
        self.assertEqual(r["over"], "near")


class Glass(unittest.TestCase):
    def test_contrast_floor_or_scrim(self):
        r = g.glass_surface(text_rgb=(255, 255, 255),
                            backdrop_rgb=(240, 240, 240), alpha=0.1)
        self.assertTrue(r["ok"]); self.assertNotEqual(r["scrim"], 0.0)
        self.assertGreaterEqual(r["contrast"], 4.5)

    def test_reduced_transparency_opaque(self):
        r = g.glass_surface(reduced_transparency=True)
        self.assertEqual(r["alpha"], 1.0); self.assertEqual(r["blur_px"], 0.0)


class Recipes(unittest.TestCase):
    def test_split_aria_whole(self):
        r = g.split_text_plan("Hello Devon")
        self.assertEqual(r["aria"], "Hello Devon")
        self.assertTrue(r["aria_hidden_parts"])
        self.assertFalse(g.split_text_plan("token: abcdefghij")["ok"])

    def test_marquee_needs_pause(self):
        self.assertFalse(g.marquee_plan(["x"], pause_control=False)["ok"])
        r = g.marquee_plan(["x", "y"])
        self.assertTrue(r["ok"]); self.assertIn("focus", r["pause_on"])

    def test_unified_and_health(self):
        self.assertTrue(g.plan_animation({"kind": "bezier"})["ok"])
        self.assertFalse(g.plan_animation({"kind": "wat"})["ok"])
        h = g.health()
        self.assertEqual(h["installed"], []); self.assertEqual(h["vendored"], [])


if __name__ == "__main__":
    unittest.main()


class BreakerV2(unittest.TestCase):
    def test_secret_families(self):
        for t in ["password hunter2", "hunter2 is my password",
                  "passw0rd: hunter2", "contraseña: hunter2",
                  "mot de passe: hunter2", "pwd: hunter2",
                  "bearer abcdefghij", "myPassword: hunter2"]:
            self.assertFalse(g.split_text_plan(t)["ok"], t)
        for t in ["Password: must be 12+ characters",
                  "Token: usage this month", "hello devon"]:
            self.assertTrue(g.split_text_plan(t)["ok"], t)

    def test_contrast_grid(self):
        for tv in (0, 64, 128, 192, 255):
            for bv in (0, 128, 255):
                r = g.glass_surface(text_rgb=(tv, tv, tv),
                                    backdrop_rgb=(bv, bv, bv), alpha=0.3)
                self.assertTrue(r["ok"], (tv, bv, r))
                self.assertGreaterEqual(r["contrast"], 4.5)
                if r["scrim"]:
                    self.assertIn("linear-gradient", r["css"])

    def test_strict_numerics(self):
        self.assertFalse(g.spring_plan(stiffness="170")["ok"])
        self.assertFalse(g.spring_plan(stiffness=True)["ok"])
        self.assertFalse(g.spring_plan(stiffness=10 ** 400)["ok"])
        self.assertFalse(g.glass_surface(tint="255")["ok"])
        self.assertFalse(g.number_flow(1, 2, prefix=None)["ok"])
        self.assertFalse(g.plan_animation(
            {"kind": "marquee", "items": ["x"],
             "pause_control": "false"})["ok"])

    def test_caps_and_unicode(self):
        r = g.split_text_plan("ab " * 100, stagger_ms=500)
        self.assertLessEqual(r["parts"][-1]["delay_ms"], 4000)
        self.assertFalse(g.sortable_plan(
            ["café", "café"], "café", "café")["ok"])
        self.assertFalse(g.split_text_plan("safe\u202egnp")["ok"])
        self.assertFalse(g.marquee_plan([{"password": "x"}])["ok"])


class GlassfxV3Wired(unittest.TestCase):
    def test_action_dispatch_and_status(self):
        self.assertIn("glassfx-v3", g.glassfx_status())
        r = g.glassfx_action("plan_animation",
                             {"spec": {"kind": "glass", "label": "hi"}})
        self.assertTrue(r["ok"]); self.assertGreaterEqual(r["contrast"], 4.5)
        self.assertTrue(g.glassfx_action("health", {})["ok"])
        self.assertFalse(g.glassfx_action("nope", {})["ok"])
        self.assertFalse(g.glassfx_action("split_text",
                                          {"text": "apikey: hunter2"})["ok"])
        self.assertFalse(g.glassfx_action("plan_animation", "x")["ok"])

    def test_ui_constants_textcontent_only(self):
        self.assertIn("glassfx-plan", g.GLASSFX_HTML)
        self.assertIn("textContent", g.GLASSFX_JS)
        self.assertNotIn("innerHTML", g.GLASSFX_JS)
        self.assertIn("prefers-reduced-motion", g.GLASSFX_JS + g.GLASSFX_CSS)
        self.assertIn("/api/glassfx", g.GLASSFX_JS)

    def test_breaker_v3_secret_families(self):
        for s in ("apikey: hunter2", "api-key: hunter2",
                  "password: must-hunter2", "pαssword: hunter2",
                  "pässword: hunter2", "p455word: hunter2",
                  "пароль: hunter2", "123456",
                  "<svg onload=alert(1)>", "seedphrase: abandon",
                  "aws_secret_access_key: hunter2", "password_hunter2",
                  "abcd1234:efgh5678:ijkl9012:mnop3456"):
            self.assertFalse(g.split_text_plan(s)["ok"], s)
        for s in ("Secret Santa: Alice", "secret recipe: soup",
                  "season pass holder", "bearer token", "tokens",
                  "Password:", "password manager", "Devon in motion",
                  "Password: must be 12+ characters"):
            self.assertTrue(g.split_text_plan(s)["ok"], s)

    def test_breaker_v3_nits(self):
        self.assertEqual(g.variant_plan(
            {"a": {"password: hunter2": 1}}, ["a"])["errors"],
            ["layout-prop-refused"])
        self.assertFalse(g.variant_plan(
            {"a": {"opacity": 0}}, ["a"] * 5000)["ok"])
        parts = [p["text"] for p in g.split_text_plan("🇺🇸👍🏽1️⃣")["parts"]]
        self.assertEqual(parts, ["🇺🇸", "👍🏽", "1️⃣"])
        self.assertEqual(g.number_flow(0, -0.0, decimals=2)["display"],
                         "0.00")
        self.assertFalse(g.marquee_plan([""])["ok"])
        r = g.glass_surface(tint=(0, 0, 0), backdrop_rgb=(255, 0, 255),
                            text_rgb=(0, 0, 0), alpha=0.18, saturation=0.5)
        self.assertTrue(r["ok"]); self.assertGreaterEqual(r["contrast"], 4.5)

class BreakerFix1(unittest.TestCase):
    def test_pin_code_seed_key_labels_refused(self):
        for s in ("pin: 8472","my pin is 8472","login code 847291",
                  "door code 8472","gate code is 847291",
                  "verification code 847291","2fa code 847291",
                  "recovery code hunter2x","seed: hunter2x",
                  "wifi key hunter2x","network key hunter2x",
                  "psk: hunter2x","cookie: hunter2x",
                  "authorization: hunter2x","pass_word hunter2x"):
            self.assertFalse(g.split_text_plan(s)["ok"], s)
        for s in ("Secret Santa party","password policy","tokens",
                  "Score: 3-2 final","Hello world"):
            self.assertTrue(g.split_text_plan(s)["ok"], s)
