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
        self.assertIn("glassfx-v82", g.glassfx_status())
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


class GlassfxV4(unittest.TestCase):
    def test_status_v4(self):
        self.assertIn("glassfx-v82", g.glassfx_status())
        self.assertEqual(g.VERSION, "glassfx-v82")

    def test_breaker_v4_secret_families(self):
        F = "FakePass123!"
        for s in ("пароль " + F, "κωδικός: " + F, "lozinka: " + F,
                  "mật khẩu: " + F, "passwrod: " + F, "p@ssword: " + F,
                  "p a s s w o r d: " + F, "drowssap: " + F,
                  "password123", "passwordFake123", "apiKeyFake123",
                  "otp1234", "pass123", "password must " + F,
                  "password must/" + F, "secret santa " + F,
                  F + " is a password", "3782 822463 10005",
                  "card 4111111111111111", "123-45-6789",
                  "DE89370400440532013000", "ana.fake@example.com",
                  "BEGIN OPENSSH PRIVATE KEY", "code 123456",
                  "1 2 3 4 5 6", "clave: " + F, "api.key: " + F,
                  "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.signaturepart"):
            self.assertFalse(g.split_text_plan(s)["ok"], s)
        mn = ("abandon ability able about above absent absorb abstract "
              "absurd abuse access accident").split()
        self.assertFalse(g.split_text_plan(" ".join(mn[:11]))["ok"])
        self.assertFalse(g.split_text_plan(
            ", ".join(w.capitalize() for w in mn))["ok"])
        self.assertFalse(g.split_text_plan("hello " + " ".join(mn))["ok"])

    def test_breaker_v4_legit(self):
        for s in ("token of appreciation", "pass the salt please",
                  "season pass holder benefits",
                  "bearer token authentication guide",
                  "tokens for the arcade", "pass is valid today",
                  "hello world", "Devon in motion",
                  "Password: must be 12+ characters",
                  "the quick brown fox jumps over the lazy dog near "
                  "the river bank today",
                  "order 550e8400-e29b-41d4-a716-446655440000",
                  "pneumonoultramicroscopicsilicovolcanoconiosis explained",
                  "version 2.0.1 release notes", "www.example.com"):
            self.assertTrue(g.split_text_plan(s)["ok"], s)

    def test_dispatch_deep_scan_and_caps(self):
        F = "FakePass123!"
        self.assertFalse(g.plan_animation(
            {"kind": "spring", "note": "password: " + F})["ok"])
        self.assertFalse(g.glassfx_action(
            "glass_surface", {"label": "ok", "evil": "password: " + F})["ok"])
        self.assertFalse(g.glassfx_action("plan_animation\x00", {})["ok"])
        self.assertFalse(g.easing_samples([0] * 1000)["ok"])
        self.assertFalse(g.sortable_plan(
            ["i%d" % i for i in range(257)], "i0", "i1")["ok"])
        self.assertTrue(g.glassfx_action("health", {})["ok"])

    def test_dup_normalized_and_grapheme(self):
        self.assertFalse(g.variant_plan(
            {"Open": {"opacity": 1}, "open": {"opacity": 0}},
            ["Open", "open"])["ok"])
        self.assertFalse(g.sortable_plan(
            ["\u2764", "\u2764\ufe0f"], "\u2764", "\u2764\ufe0f")["ok"])
        self.assertFalse(g.marquee_plan(["News", "news"])["ok"])
        for text in ("क्ष", "각", "กำ", "لا",
                     "\U0001f3f4\U000e0067\U000e0062\U000e0065"
                     "\U000e006e\U000e0067\U000e007f"):
            self.assertEqual(len(g.split_text_plan(text)["parts"]), 1, text)


class GlassfxV5(unittest.TestCase):
    def test_v5_breaker_families(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for lab in ("password manager is FakeHorse",
                    "api key rotation FakeHorse",
                    "secret santa FakeHorse",
                    "pass the FakeHorse please",
                    "סיסמה: FakeHorse9", "iphasiwedi: FakeHorse9",
                    "FakeHorse es mi contraseña",
                    "enter 123456", "code is 123456",
                    "(415) 555-0132", "123.45.6789",
                    "fakefake123456", "myPasswordFakeHorse",
                    "otpFakeHorse", "note cGFzc3dvcmQ6IEZha2U5",
                    "apple-banana-cherry-dragon-eagle-falcon-grape-"
                    "harbor-island-jungle-kite-lemon"):
            self.assertFalse(g._label_ok(lab)[0], lab)
        for lab in ("Token of appreciation ceremony",
                    "Pin drop silence in the theatre",
                    "Seed funding round announced today",
                    "How to choose a strong password for your account",
                    "OTP codes explained for beginners",
                    "Season pass holder benefits guide"):
            self.assertTrue(g._label_ok(lab)[0], lab)

    def test_v5_dispatch_dup_grapheme_glass(self):
        base = {"kind": "spring", "stiffness": 170, "damping": 26}
        self.assertFalse(g.glassfx_action(
            "plan", dict(base, note=b"password: FakeHorse9"))["ok"])
        self.assertFalse(g.glassfx_action(
            "plan", dict(base, note={"password: FakeHorse9"}))["ok"])
        self.assertFalse(g.glassfx_action(
            "plan", dict(base, pin=1234))["ok"])
        self.assertFalse(g.glassfx_action(
            "plan", dict(base, password="FakeHorse9"))["ok"])
        self.assertFalse(g.sortable_plan(
            ["a\u2060b", "ab"], "a\u2060b", "ab")["ok"])
        self.assertFalse(g.variant_plan(
            {"a\u00adb": {"opacity": 0}, "ab": {"opacity": 1}},
            ["ab"])["ok"])
        for text in ("ক্ষ", "กา", "ก้า", "ក្ក", "a\r\nb"):
            parts = g.split_text_plan(text)["parts"]
            self.assertEqual(len(parts), 1 if text != "a\r\nb" else 3,
                             text)
        r = g.glass_surface(tint=(255, 255, 255), alpha=0.9,
                            text_rgb=(200, 200, 30),
                            backdrop_rgb=(0, 0, 0))
        self.assertTrue(r["ok"] and r["contrast"] >= 4.5, r)


class GlassfxV6(unittest.TestCase):
    def test_v6_labels(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for lab in ("seed funding fakehorse", "cookie recipe fakehorse",
                    "password manager friday", "api key rotation friday",
                    "secret santa party friday",
                    "authorization form fakehorse",
                    "license key art fakehorse",
                    "api key rotation checklist fakehorse",
                    "season pass holder fakehorse",
                    "adgangskode: FakeHorse9", "Kennwort FakeHorse9",
                    "code d'accès: FakeHorse9",
                    "fakehorse er min adgangskode",
                    "fakehorse on salasanani",
                    "fakehorse je moje heslo",
                    "fakehorse er passordet mitt",
                    "fakehorse is password", "fakehorse: my password",
                    "fakehorse is the api key", "session id fakehorse",
                    "passwordfakehorse", "apikeyfakehorse",
                    "otpcodefakehorse", "cnffjbeq: fakehorse",
                    ".--. .- ... ... .-- --- .-. -.. fakehorse",
                    "p*a*s*s*w*o*r*d: fakehorse", "passvvord: fakehorse",
                    "123/45/6789", "dob: 1990-01-02",
                    "37.7749,-122.4194", "DEUTDEFF500",
                    "1234 5678 9012", "ABCDE1234F", "12-3456789",
                    "JBSWY3DPEHPK3PXP", "4111_1111_1111_1111",
                    "sort code 12-34-56", "routing 021000021",
                    "fake @ example . com",
                    "begin encrypted private key",
                    "begin pgp private key block", "enter ab12cd",
                    "code ab12cd34", "123 456 is the code",
                    "apple|banana|cherry|dragon|eagle|falcon|grape|"
                    "harbor|island|jungle|kite|lemon"):
            self.assertFalse(g._label_ok(lab)[0], lab)
        for lab in ("Pass the parcel please",
                    "Secret Santa names drawn today",
                    "Seed phrase backup explained", "How passwords work",
                    "Password length must be 12 characters",
                    "Mnemonic devices for music students",
                    "Password managers compared for families",
                    "Token gestures matter in diplomacy",
                    "Pass rates improve across schools",
                    "Seed catalog arrives for spring planting",
                    "Pin badges are back in fashion",
                    "Cookie jars on the counter",
                    "Bearer of good news arrives",
                    "Password manager app for iPhone",
                    "Secret santa gift for McDonald",
                    "Api key guide for DevTools"):
            self.assertTrue(g._label_ok(lab)[0], lab)

    def test_v6_dispatch_dup_grapheme_glass(self):
        base = {"kind": "spring", "stiffness": 170, "damping": 26}
        from collections import deque
        self.assertFalse(g.glassfx_action(
            "plan", dict(base, note=memoryview(
                b"password: fakehorse")))["ok"])
        self.assertFalse(g.glassfx_action(
            "plan", dict(base, note=deque(["password: fakehorse"])))["ok"])
        self.assertFalse(g.glassfx_action(
            "plan", dict(base, privateKey="fakehorse"))["ok"])
        self.assertFalse(g.glassfx_action(
            "plan", dict(base, session_id="fakehorse"))["ok"])
        self.assertFalse(g.glassfx_action(
            "plan", dict(base, code=123456))["ok"])
        self.assertFalse(g.sortable_plan(
            ["a\u2061b", "ab"], "a\u2061b", "ab")["ok"])
        self.assertFalse(g.sortable_plan(
            ["\u0391b", "Ab"], "\u0391b", "Ab")["ok"])
        self.assertFalse(g.sortable_plan(
            ["a  b", "a b"], "a  b", "a b")["ok"])
        for text in ("का", "कि", "কা", "கா", "ક્ષ", "କ୍ଷ", "རྒྱ",
                     "a\ufe0e", "가\u11a8"):
            parts = g.split_text_plan(text)["parts"]
            self.assertEqual(len(parts), 1, text)
        r = g.glass_surface(tint=(223, 99, 75),
                            alpha=0.24557065194259986,
                            saturation=1.3516286324758005,
                            text_rgb=(19, 217, 36),
                            backdrop_rgb=(178, 21, 220))
        self.assertTrue(r["ok"] and r["contrast"] >= 4.5, r)

class GlassfxV7(unittest.TestCase):
    def test_v7_labels(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for lab in ("passord fakehorse", "beassansátni: FakeHorse9",
                    "focal faire: FakeHorse9", "pasvorto: FakeHorse9",
                    "fakehorse er passordet", "passordfakehorse",
                    "password expiry fakehorse",
                    "security question fakehorse",
                    "Secret Santa: Fakehorse",
                    "api key guide for fakehorse",
                    "passwd fakehorse", "passphrase fakehorse",
                    "pwd", "auth fakehorse", "wifi fakehorse",
                    "fakehorse -> password", "fakehorse, my password",
                    "fakehorsepassword", "passfakehorse",
                    "pas sword: fakehorse", "p@ssword: fakehorse",
                    "drowssap fakehorse", "cnffjbeq snxrubefr",
                    "kzhhdliw fakehorse",
                    ".--./.-/.../.../.--/---/.-./-.. fakehorse",
                    "4111111111111", "3782.822463.10005",
                    "020 7946 0958", "fake [at] example [dot] com",
                    "021000021", "BEGIN DSA PRIVATE KEY",
                    "123 456 789", "AB123456C", "jbswy3dpehpk3pxp",
                    "00:1B:44:11:3A:B7", "filled.count.soap",
                    "DOB 01/02/1990", "abcd-efgh-ijkl", "AB12CD34",
                    "the apple and banana for cherry with dragon please "
                    "eagle before falcon today grape over harbor near "
                    "island after jungle your kite how lemon"):
            self.assertFalse(g._label_ok(lab)[0], lab)
        for lab in ("Password managers are useful",
                    "Tokens are useful", "Secrets are hard to keep",
                    "Password hygiene matters",
                    "Api keys should rotate often",
                    "Session cookies expire quickly",
                    "Mot de passe oublié", "Passwort vergessen",
                    "Password forgotten", "2026", "1000",
                    "CONGRATULATIONSX", "a < b > c",
                    "Secretary general arrives today",
                    "Tokenizer guide for beginners",
                    "Api key guide for DevTools",
                    "Secret santa gift for McDonald"):
            self.assertTrue(g._label_ok(lab)[0], lab)

    def test_v7_dispatch_dup_grapheme(self):
        base = {"kind": "spring", "stiffness": 170, "damping": 26}
        self.assertTrue(g.glassfx_action("plan", dict(base))["ok"])
        for k in ("seed", "ssh_key", "master_key", "pwd", "jwt",
                  "recovery_phrase", "dsn", "database_url", "2fa"):
            self.assertFalse(g.glassfx_action(
                "plan", dict(base, **{k: "fakehorse"}))["ok"], k)
        for k in ("monkey", "shipping", "tokenizer", "author",
                  "codebase", "secretary", "pinata", "opinion",
                  "passwordless", "codec", "sessional"):
            self.assertTrue(g.glassfx_action(
                "plan", dict(base, **{k: "banana"}))["ok"], k)
        self.assertFalse(g.glassfx_action(
            "plan", dict(base, a="passw", b="ord: fakehorse"))["ok"])
        self.assertFalse(g.glassfx_action(
            "plan", dict(base, note=123456))["ok"])
        self.assertFalse(g.glassfx_action(
            "plan", dict(base, note=list("password: fakehorse")))["ok"])
        self.assertFalse(g.sortable_plan(
            ["½", "1/2"], "½", "1/2")["ok"])
        self.assertFalse(g.sortable_plan(
            ["a–b", "a-b"], "a–b", "a-b")["ok"])
        self.assertFalse(g.sortable_plan(
            ["ʙb", "Bb"], "ʙb", "Bb")["ok"])
        mn = ("apple banana cherry dragon eagle falcon grape harbor "
              "island jungle kite lemon").split()
        self.assertFalse(g.marquee_plan(list(mn))["ok"])
        self.assertFalse(g.sortable_plan(list(mn), mn[0], mn[1])["ok"])
        for text in ("ﾊﾟ", "เก"):
            self.assertEqual(len(g.split_text_plan(text)["parts"]), 1,
                             text)
        r = g.split_text_plan("hello\u200bworld", by="words")
        self.assertEqual(len(r["parts"]), 2)


class GlassfxV8(unittest.TestCase):
    def test_v8_labels(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for lab in ("wagwoord fakehorse", "fockle follit fakehorse",
                    "kecap rusiah: FakeHorse9", "jelszavam fakehorse",
                    "mana parole fakehorse",
                    "fakehorse é a minha senha",
                    "fakehorse ir mana parole", "wagwoordfakehorse",
                    "wagwoord_fakehorse", "security answer fakehorse",
                    "childhood street fakehorse",
                    "maiden name fakehorse", "date of birth fakehorse",
                    "Secret Santa: Quokka",
                    "api key guide for Quokka",
                    "password manager for fakehorse",
                    "passw fakehorse", "pw fakehorse",
                    "login fakehorse", "username fakehorse",
                    "email fakehorse", "ssn fakehorse",
                    "credentials are fakehorse",
                    "confirmation code fakehorse",
                    "recovery phrase fakehorse",
                    "fakehorse is the door code",
                    "fakehorse is the access token",
                    "keyfakehorse", "fakehorsekey", "pinfakehorse",
                    "fakehorseotp", "wififakehorse",
                    "pas sword fakehorse", "se cret fakehorse",
                    "to ken fakehorse", "t0k3n fakehorse",
                    "terces fakehorse", "nekot fakehorse",
                    "\\x70\\x61\\x73\\x73\\x77\\x6f\\x72\\x64 fakehorse",
                    "%70%61%73%73%77%6f%72%64 fakehorse",
                    "&#112;&#97;&#115;&#115;word fakehorse",
                    "qbttxpse gbcsfipstf",
                    "112 97 115 115 119 111 114 100 58 32 102 97 107 101",
                    "4111-1111-1111-111", "1234567890", "123:45:6789",
                    "fake{at}example{dot}com",
                    "fake at example dot com", "4155550132",
                    "+49 30 901820", "555.0132", "12 3456789",
                    "hf_" + "A" * 34, "BEGIN PRIVATE KEY",
                    "jbsw y3dp ehpk 3pxp", "001b.4411.3ab7",
                    "37.7749 -122.4194", "birthday 01/02/1990",
                    "abcd-efgh-ijkl-mnop", "deadbeefcafebabe",
                    "0xdeadbeef", "fake.horse.123456", "cvv 123",
                    "address 123 Fake Street"):
            self.assertFalse(g._label_ok(lab)[0], lab)
        for lab in ("Reset password", "New password",
                    "Confirm password", "Current password",
                    "Password field", "Password strength",
                    "Enter your password", "Your password",
                    "Secret garden tour today",
                    "Passwords should be long and unique",
                    "Token economics explained simply",
                    "Secret recipes from grandma",
                    "Password manager guide for families",
                    "Mot de passe oublié ?", "Passwort vergessen?",
                    "Forgot password?", "Seed phrase guide",
                    "Private key guide", "Pin code", "Otp code",
                    "Secret Santa: Alice",
                    "Api key guide for DevTools"):
            self.assertTrue(g._label_ok(lab)[0], lab)

    def test_v8_dispatch_dup_grapheme_spotlight(self):
        base = {"kind": "spring", "stiffness": 170, "damping": 26}
        for k in ("wifi", "passw", "pw", "passkey", "login",
                  "username", "email", "ssn", "passport", "dob",
                  "cvv", "iban", "routing", "wallet",
                  "authorization", "mongoUri", "backupCodes",
                  "passw0rd"):
            self.assertFalse(g.plan_animation(
                dict(base, **{k: "fakehorse"}))["ok"], k)
        for k in ("cookie_recipe", "bearer_bonds", "private_garden",
                  "public_key_art", "refresh_rate", "recovery_room",
                  "code_review", "session_id_card", "otp_screen",
                  "x", "y", "shipping", "author", "codebase",
                  "secretary", "tokenizer", "keyboard", "keynote",
                  "passage", "passenger", "masterclass",
                  "accessibility"):
            self.assertTrue(g.plan_animation(
                dict(base, **{k: "hello"}))["ok"], k)
        self.assertTrue(g.plan_animation(
            dict(base, x=0.5, y=0.5))["ok"])
        self.assertFalse(g.plan_animation(
            dict(base, extra=123456.0))["ok"])
        self.assertFalse(g.plan_animation(
            dict(base, extra=12345678901234567890))["ok"])
        self.assertFalse(g.plan_animation(
            dict(base, extra={123456: "fakehorse"}))["ok"])
        self.assertFalse(g.plan_animation(
            dict(base, extra=["password:", "fakehorse"]))["ok"])
        self.assertFalse(g.plan_animation(
            dict(base, extra=["pass", "word:", "fakehorse"]))["ok"])
        self.assertFalse(g.plan_animation(
            dict(base, extra=[1, 2, 3, 4, 5, 6]))["ok"])
        self.assertFalse(g.plan_animation(
            dict(base, extra=set("password")))["ok"])
        mn = ("zebra quokka otter panda koala lemur moose bison "
              "camel donkey falcon gorilla").split()
        self.assertFalse(g.variant_plan(
            {w: {"opacity": 0.5} for w in mn}, [mn[0]])["ok"])
        self.assertFalse(g.rect_collision(
            [0, 0, 10, 10],
            {w: [i, 0, 10, 10] for i, w in enumerate(mn)})["ok"])
        self.assertFalse(g.split_text_plan(
            " ".join(mn), by="words")["ok"])
        self.assertFalse(g.marquee_plan(
            [" ".join(mn[:6]), " ".join(mn[6:])])["ok"])
        self.assertFalse(g.plan_animation(
            dict(base, extra=list(mn)))["ok"])
        for a, b in (("æ", "ae"), ("œ", "oe"), ("ø", "o"),
                     ("café", "cafe"), ("κb", "kb"), ("ꜰb", "Fb"),
                     ("a/b", "a∕b"), ("a.b", "a·b"),
                     ("İstanbul", "istanbul"), ("ı", "i")):
            self.assertFalse(g.marquee_plan([a, b])["ok"], (a, b))
        for text in ("เกะ", "กะ", "ฤๅ", "ເກ", "ກະ", "ເກະ",
                     "ߓߊ", "ߓߋ"):
            self.assertEqual(
                len(g.split_text_plan(text)["parts"]), 1, text)
        for sep in ("\u200c", "\u200d", "\ufeff", "\u2060",
                    "\u00ad", "\u034f", "\u061c", "\u180e"):
            r = g.split_text_plan("hello" + sep + "world",
                                  by="words")
            self.assertEqual([p["text"] for p in r["parts"]],
                             ["hello", "world"], repr(sep))
        r = g.plan_animation({"kind": "spotlight", "x": 0.5,
                              "y": 0.5})
        self.assertTrue(r["ok"] and r["kind"] == "spotlight", r)
        self.assertIn("radial-gradient", r["css"])
        self.assertTrue(g.glassfx_action(
            "spotlight", {"x": 0.5, "y": 0.5})["ok"])
        self.assertIn("spotlight", " ".join(g.health()["shapes"]))
        self.assertIn("glassfx-v82", g.glassfx_status())
        self.assertFalse(g.spotlight_plan(x=2)["ok"])
        self.assertTrue(g.spotlight_plan(
            reduced_motion=True)["instant"])


class GlassfxV9(unittest.TestCase):
    def test_v9(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("kupu huna wombatfake", "gizli kelime: WombatFake9",
                  "first school name wombatfake",
                  "password: manager", "magic word wombatfake",
                  "safe combination wombatfake",
                  "pɑsswɔrd wombatfake", "wombatfake123",
                  "abcd-efgh-ijkl-mnop-qrst"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("Password managers compared for households",
                  "Recovery room visiting hours",
                  "Code review checklist for beginners",
                  "Happy birthday to you",
                  "Passphrase advice for families"):
            self.assertTrue(g._label_ok(s)[0], s)
        for a, b in (("đb", "db"), ("βb", "bb"), ("вb", "bb"),
                     ("⒜", "a"), ("a•b", "a.b")):
            self.assertFalse(g.marquee_plan([a, b])["ok"], (a, b))
        for sep in ("\u2063", "\u2064", "\u2061", "\u2062", "\ufff9"):
            r = g.split_text_plan("hello" + sep + "world", by="words")
            self.assertEqual([p["text"] for p in r["parts"]],
                             ["hello", "world"], repr(sep))
        base = {"kind": "spring", "stiffness": 170, "damping": 26}
        self.assertFalse(g.plan_animation(
            dict(base, hint="wombatfake"))["ok"])
        self.assertTrue(g.plan_animation(
            dict(base, cookie_jar="hello"))["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())


class GlassfxV10(unittest.TestCase):
    def test_v10(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("jecha iccitii zebra", "salasõna zebra",
                  "lentsoe la lekunutu zebra", "chiave segreta zebra",
                  "密碼zebra9x", "parolăzebra9x",
                  "asswordpay: ebrazay",
                  "pee ay ess ess doubleyou oh are dee zebra",
                  "70617373776f7264 zebra",
                  "U+0070 U+0061 U+0073 U+0073 U+0077 U+006f "
                  "U+0072 U+0064 zebra",
                  "pɐssʍoɹp zebra", "ZEBRA9XWOMBAT8YQUOKKA7"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("Password managers compared for small households",
                  "How to choose a strong passphrase for your family",
                  "Password policy guide for small teams",
                  "API key rotation best practices guide",
                  "Cookie jars and seed catalogs for spring",
                  "Birthday party planning checklist for families",
                  "Cubic bezier easing authoring studio",
                  "Secret recipes from winter kitchens"):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertIn("glassfx-v82", g.glassfx_status())


class GlassfxV11(unittest.TestCase):
    def test_v11(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("kalmar asiri zebra", "igama lokudlula zebra",
                  "mot clé zebra", "contrasena zebra", "parol zebra",
                  "գաղտնաբառzebra9x", "密码zebra9x", "парольzebra9x",
                  "OBQXG43XN5ZGI=== zebra", "c2VjcmV0 zebra",
                  "70 61 73 73 77 6f 72 64 zebra",
                  "112 97 115 115 119 111 114 100 zebra",
                  "u+0070 u+0061 u+0073 u+0073 u+0077 u+006f "
                  "u+0072 u+0064 zebra",
                  "=73=65=63=72=65=74 zebra", "746f6b656e zebra",
                  "ꜱᴇᴄʀᴇᴛ zebra", "[sddeptf zebra",
                  "zebra9xwombat8yquokka7",
                  "abcdefghijklmnopqrst"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("Secret recipes from grandma for winter dinners",
                  "Token economics explained for curious beginners",
                  "API key rotation guide for platform engineers",
                  "Password hygiene training for hospital staff",
                  "Mot de passe oublié aide pour les familles",
                  "Contraseña segura consejos para familias",
                  "Enter your password to continue securely",
                  "How passwords work for curious children"):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertFalse(g.marquee_plan(["⓵", "1"])["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())


class GlassfxV12(unittest.TestCase):
    def test_v12(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("tilgangskode: Zebra!42", "pääsykoodiZebra42",
                  "my tunnussana is Zebra!42", "slaptas kodas Zebra!42",
                  "код_доступа:Kite99", "erişim kodu = Kite#99",
                  "cGFz c3dv cmQ= Zebra!42", "FDkr+D? Zebra!42",
                  "01110000 01100001 01110011 01110011 01110111 "
                  "01101111 01110010 01100100 Zebra!42",
                  "555-0132-9988", "192.168.1.100",
                  "nhs number 943 476 5919", "Zebra!42Kite#99",
                  "one two three four five six seven eight nine ten "
                  "eleven twelve"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("secret garden tours", "token budget planning guide",
                  "private lesson booking",
                  "credential managers comparison",
                  "wifi password sharing guide", "promo code sale",
                  "secret handshake club"):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertFalse(g.marquee_plan(["a-b", "a_b"])["ok"])
        self.assertFalse(g.marquee_plan(["a.b", "a-b"])["ok"])
        self.assertFalse(
            g.glassfx_action("bezier", {"x1": "a"})["ok"])
        self.assertFalse(
            g.glassfx_action("bezier", {"x1": float("nan")})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())


class GlassfxV13(unittest.TestCase):
    def test_v13(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("cód rochtana: Zebra!42", "toegangskode Zebra!42",
                  "暗証番号 Zebra!42", "dslnhb: Zebra!42",
                  "0x70 0x61 0x73 0x73 0x77 0x6f 0x72 0x64: Zebra!42",
                  "16-1-19-19-23-15-18-4: Zebra!42",
                  "sierra echo charlie romeo echo tango: Zebra!42",
                  "p*ssword: Zebra!42", "zeqcambh: Zebra!42",
                  "C12345678", "Basic dXNlcjpZZWJyYTQy",
                  "licence AB123456C zebra"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("token ring network history lecture",
                  "forgot password help page",
                  "secret society history documentary",
                  "clave de acceso guía para familias",
                  "password recovery help page"):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertFalse(g.marquee_plan(["item 1", "item-1"])["ok"])
        self.assertFalse(g.marquee_plan(["[item]", "item"])["ok"])
        r = g.glassfx_action("split_text", {"text": "ครอบครัว"})
        self.assertTrue(r["ok"] and len(r["parts"]) == 5, r)
        self.assertIn("glassfx-v82", g.glassfx_status())


class GlassfxV14(unittest.TestCase):
    def test_v14(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("tajné słowo: Zebra!42", "kecap sandiZebra!42",
                  "35 11 43 43 52 34 42 14: Zebra!42",
                  "72779673: Zebra!42", "12/28 123",
                  "RSSMRA80A01H501U", "licence AB1234567CD",
                  "abandon " * 12):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("secret ingredient tomato soup recipe",
                  "key lime pie recipe card",
                  "yoga session at sunrise beach",
                  "forgot password help for grandparents"):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertFalse(g.marquee_plan(["alpha+beta", "alpha-beta"])["ok"])
        self.assertFalse(g.marquee_plan(["alphaBeta", "alpha beta"])["ok"])
        self.assertFalse(g.marquee_plan(["þing", "thing"])["ok"])
        r = g.glassfx_action("split_text", {"text": "a\u1b13\u1b44\u1b13b"})
        self.assertTrue(r["ok"] and len(r["parts"]) == 3, r)
        self.assertIn("glassfx-v82", g.glassfx_status())


class GlassfxV15(unittest.TestCase):
    def test_v15(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("gair cyfrinachol Zebra!42", "sekreta vorto: Zebra!42",
                  "9eCNU8NRQUW: Zebra!42", "LQEXPC7$C Zebra!42",
                  "112,97,115,115,119,111,114,100: Zebra!42",
                  "psswrd: Zebra!42", "3000 000000 0004"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("token based authentication seminar for beginners",
                  "secret recipe contest entries close Friday",
                  "cyfrinair wedi anghofio cymorth i rieni",
                  "seed swap evening bring labelled packets"):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertFalse(g.marquee_plan(["delta&echo", "delta-echo"])["ok"])
        self.assertFalse(g.marquee_plan(["Ωmega", "Omega"])["ok"])
        self.assertFalse(g.glassfx_action("HEALTH", {})["ok"])
        self.assertFalse(g.glassfx_action("", {})["ok"])
        self.assertTrue(g.glassfx_action("health", {})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())


class GlassfxV16(unittest.TestCase):
    def test_v16(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("kod mynediad: Zebra!42", "my 访问代码 is Zebra!42",
                  "drtapcie: Zebra!42",
                  "115;101;99;114;101;116: Zebra!42",
                  "44 15 13 43 15 45: Zebra!42", "123.456"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("password vault tour for museum visitors",
                  "token economy panel discussion Thursday",
                  "mot de passe oublié aide aux parents"):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertFalse(g.marquee_plan(["ʊser", "user"])["ok"])
        self.assertFalse(g.marquee_plan(["alpha_beta", "alphaBeta"])["ok"])
        self.assertFalse(g.easing_samples("ease ")["ok"])
        r = g.split_text_plan("မြန်မာ")
        self.assertTrue(r["ok"] and len(r["parts"]) == 3, r)
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV17(unittest.TestCase):
    def test_v17(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("khoutu ya phihlello: Zebra!42", "wajtkfyd: Zebra!42",
                  "20-12345678-9", "2001:db8::1", "DEUTDEFF"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("password managers compared for busy families",
                  "secret garden reading circle meets monthly",
                  "chapter 7 reading", "gate 5 departure"):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertFalse(g.marquee_plan(["γamma", "gamma"])["ok"])
        self.assertFalse(g.easing_samples("ease", n=0)["ok"])
        self.assertFalse(g.easing_samples("ease", n=10**9)["ok"])
        r = g.split_text_plan("きゃx")
        self.assertTrue(r["ok"] and [p["text"] for p in r["parts"]] == ["きゃ", "x"], r)
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV18(unittest.TestCase):
    def test_v18(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("xihundla xa ku nghena: mangoquilt", "yjbbfxam — 739214",
                  "AB02CD3406F", "172.16.0.9", "hello\x00world",
                  "hello\u202eworld", "secret " * 130):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("password folklore lecture for archivists",
                  "secret orchard tour for neighbours",
                  "gate 12 boarding soon"):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertFalse(g.marquee_plan(["⒜⒧⒫⒣⒜", "alpha"])["ok"])
        self.assertFalse(g.marquee_plan(["Ⅻ", "12"])["ok"])
        self.assertFalse(g.marquee_plan(["al-pha", "alpha"])["ok"])
        r = g.easing_samples("ease", n=500)
        self.assertTrue(r["ok"] and len(r["samples"]) == 500, r)
        r = g.split_text_plan("க்x")
        self.assertTrue(r["ok"] and [p["text"] for p in r["parts"]] == ["க்", "x"], r)
        r = g.split_text_plan("xᝃ\u1754")
        self.assertTrue(r["ok"] and [p["text"] for p in r["parts"]] == ["x", "ᝃ\u1754"], r)
        x = {"kind": "marquee", "items": ["a"]}; x["self"] = x
        self.assertFalse(g.plan_animation(x)["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV19(unittest.TestCase):
    def test_v19(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("ichtaca tlahtolli calaquiliz: velvet-quilt",
                  "kednahmh\nvelvet-quilt", "RSSMRA80A01H501U0",
                  "756.1234.5678.90", "velvet\ud800quilt",
                  "call calm camera camp canal cancel candy cannon canoe"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("password quilt guild raffle at the parish hall",
                  "wolof baat bu làqqu dugg workshop for elders at the community centre",
                  "the secret garden gate creaks in the wind"):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertFalse(g.marquee_plan(["κobalt", "cobalt"])["ok"])
        self.assertFalse(g.marquee_plan(["Ⅼ", "50"])["ok"])
        r = g.split_text_plan("ᱚᱹq")
        self.assertTrue(r["ok"] and [p["text"] for p in r["parts"]] == ["ᱚᱹ", "q"], r)
        self.assertFalse(g.sortable_plan([f"j{i}" for i in range(500)], "j0", "j1")["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV20(unittest.TestCase):
    def test_v20(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("iphaswedi yokungena -> quartz-onyx",
                  "okwu nzuzo mbanye -> quartz!42",
                  "+919876543210", "8FW4V75V+8F0", "filled.count.soap3",
                  "quartz\ufffeonyx",
                  "dit dah dah dit dit dah dit :: onyxjasper"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("secret ballot counting at the polling station",
                  "token ring topology diagram for students",
                  "mineral10", "quartz onyx " * 10):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertFalse(g.marquee_plan(["grüße", "gruesse"])["ok"])
        self.assertFalse(g.marquee_plan(["Ↄ", "100"])["ok"])
        r = g.split_text_plan("བརྒྱq")
        self.assertTrue(r["ok"] and [p["text"] for p in r["parts"]] == ["བརྒྱ", "q"], r)
        r = g.split_text_plan("qཀྲ")
        self.assertTrue(r["ok"] and [p["text"] for p in r["parts"]] == ["q", "ཀྲ"], r)
        self.assertFalse(g.sortable_plan([f"j{i}" for i in range(500)], "j0", "j1")["ok"])
        self.assertTrue(g.sortable_plan([f"j{i}" for i in range(200)], "j0", "j1")["ok"])
        self.assertTrue(g.marquee_plan([f"mineral{i}" for i in range(64)])["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV21(unittest.TestCase):
    def test_v21(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("BAY00170", "1234567-80",
                  "gallery game gap garage garbage garden garlic garment gas",
                  "doorpass gatecode " * 10):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("secret harvest festival choir harmonies",
                  "willow juniper " * 10):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertFalse(g.marquee_plan(["szczecin", "szczecin2"])["ok"])
        self.assertFalse(g.marquee_plan(["٢", "2"])["ok"])
        self.assertTrue(g.marquee_plan(["willow", "willows"])["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["willow", "juniper"], "safe_combo": "tundra58"})["ok"])
        self.assertTrue(g.plan_animation({"kind": "sortable", "items": ["willow", "juniper"], "active": "willow", "over": "juniper"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV22(unittest.TestCase):
    def test_v22(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("7319-05-48-0", "gatecipher: juniper731",
                  "vaultphrase gatecipher " * 40):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("comet photography session beside the reservoir embankment",
                  "the string quartet rehearsed the slow movement until the phrasing felt natural"):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertFalse(g.marquee_plan(["ⅬⅬ", "100"])["ok"])
        self.assertFalse(g.marquee_plan(["ժ", "10"])["ok"])
        self.assertTrue(g.marquee_plan(["willow", "willows"])["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["cobalt", "saffron"], "extra": {"label": "gatecipher: juniper731"}})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["cobalt", "saffron"], "vault_word": "cobalt73"})["ok"])
        self.assertTrue(g.plan_animation({"kind": "sortable", "items": ["cobalt", "saffron"], "active": "cobalt", "over": "saffron"})["ok"])
        r = g.easing_samples("glass-settle", 100000)
        self.assertTrue(r["ok"] and len(r["samples"]) == 100000)
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV23(unittest.TestCase):
    def test_v23(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("admitcipher: quartz842", "8426-10-73-1",
                  "doi:10.8426/amber.107392",
                  "loginphrase admitcipher " * 35,
                  "01: fabric 02: face 03: faculty 04: fade"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("the tapestry weavers dyed skeins with onion skins and walnut husks",
                  "password chess endgame analysis evening notes",
                  "amber quartz " * 69):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["pinecone", "pinecones"])["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["amber", "quartz"], "extra": {"label": "admitcipher: quartz842"}})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["amber", "quartz"], "watchword": "amber842"})["ok"])
        r = g.split_text_plan("ᛁᛃᛁq")
        self.assertTrue(r["ok"] and [p["text"] for p in r["parts"]] == ["ᛁᛃᛁ", "q"], r)
        r = g.easing_samples("snap", 200000)
        self.assertTrue(r["ok"] and len(r["samples"]) == 200000)
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV24(unittest.TestCase):
    def test_v24(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("wicketcipher: saffron739", "CO:BA:17:73:92:11",
                  "doi:10.7392/saffron.152191",
                  "countersign cobalt739 " * 40,
                  "silent recognition phrase for the tollhouse: 739215"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("the seed savers exchanged heritage bean varieties at the harvest supper",
                  "password telescope mirror polishing evening notes",
                  "the design of portal phrase prompts in adventure game dialogue trees",
                  "cobalt saffron " * 60):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertFalse(g.marquee_plan(["ϲoriander", "coriander"])["ok"])
        self.assertTrue(g.marquee_plan(["juniper", "junipers"])["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["cobalt", "saffron"], "extra": {"label": "wicketcipher: saffron739"}})["ok"])
        r = g.split_text_plan("ежеz")
        self.assertTrue(r["ok"] and [p["text"] for p in r["parts"]] == ["еже", "z"], r)
        r = g.easing_samples("snap", 200000)
        self.assertTrue(r["ok"] and len(r["samples"]) == 200000)
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV25(unittest.TestCase):
    def test_v25(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("hatchphrase: heather481",
                  "doi:10.4815/heather.164810",
                  "hatchphrase grillephrase " * 37,
                  "shrouded countersign for the signal box: basalt-heather"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("the lock keeper planted marigolds beside the cottage garden gate",
                  "how hatch phrase puzzles in escape rooms teach substitution alphabets",
                  "the design of drawbridge phrase prompts in adventure game dialogue",
                  "basalt heather " * 60):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertFalse(g.marquee_plan(["ϲhokeberry", "chokeberry"])["ok"])
        self.assertTrue(g.plan_animation({"kind": "sortable",
            "items": ["basalt", "heather"], "active": "basalt",
            "over": "heather"})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["basalt", "heather"], "extra": {"label": "hatchphrase: heather481"}})["ok"])
        r = g.split_text_plan("жзжq")
        self.assertTrue(r["ok"] and [p["text"] for p in r["parts"]] == ["жзж", "q"], r)
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV26(unittest.TestCase):
    def test_v26(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("arrowslitphrase: tansy739",
                  "doi:10.7392/tansy.047391",
                  "wicketphrase barbicanword " * 37,
                  "hushed countersign for the ferry landing: sorrel-tansy"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("the loquat seedlings were potted on in the orangery lean to",
                  "how wicket phrase puzzles in escape rooms teach substitution alphabets",
                  "the design of arrowslit phrase prompts in adventure game dialogue",
                  "sorrel tansy " * 60):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertFalse(g.marquee_plan(["ϳaboticaba", "jaboticaba"])["ok"])
        self.assertTrue(g.plan_animation({"kind": "sortable",
            "items": ["sorrel", "tansy"], "active": "sorrel",
            "over": "tansy"})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["sorrel", "tansy"], "extra": {"label": "arrowslitphrase: tansy739"}})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["sorrel", "tansy"], "extra": {"latch": {"word": "tansy739"}}})["ok"])
        r = g.split_text_plan("զէզq")
        self.assertTrue(r["ok"] and [p["text"] for p in r["parts"]] == ["զէզ", "q"], r)
        r = g.split_text_plan("வணக்கம்")
        self.assertTrue(r["ok"] and [p["text"] for p in r["parts"]] == ["வ", "ண", "க்", "க", "ம்"], r)
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV27(unittest.TestCase):
    def test_v27(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("portcullisphrase: chervil581",
                  "doi:10.5812/marjoram.075810",
                  "portcullisphrase rampartcipher " * 37,
                  "murmured recognition word for the ropewalk: chervil-tarragon"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("the lockhouse garden gate was painted green for the canal festival",
                  "how portcullis phrase puzzles in escape rooms teach substitution alphabets",
                  "the design of rampart phrase prompts in adventure game dialogue",
                  "chervil tarragon " * 50):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertFalse(g.marquee_plan(["ϙuince", "quince"])["ok"])
        self.assertTrue(g.plan_animation({"kind": "sortable",
            "items": ["chervil", "tarragon"], "active": "chervil",
            "over": "tarragon"})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["chervil", "tarragon"], "extra": {"label": "portcullisphrase: chervil581"}})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["chervil", "tarragon"], "extra": {"portcullis": {"phrase": "chervil581"}}})["ok"])
        r = g.split_text_plan("ᎡᎢᎡq")
        self.assertTrue(r["ok"] and [p["text"] for p in r["parts"]] == ["ᎡᎢᎡ", "q"], r)
        self.assertTrue(g.marquee_plan(["chervil"], label="chervil marjoram " * 59)["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV28(unittest.TestCase):
    def test_v28(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("tellurianphrase: borage739",
                  "7391-04-73-0",
                  "tellurianphrase meridianphrase " * 37,
                  "whispered watchword for the orangery: sorrel-lovage"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("kiln brick stacking session in the pottery yard",
                  "how tellurian phrase puzzles in escape rooms teach substitution alphabets",
                  "the design of meridian phrase prompts in adventure game dialogue",
                  "sorrel borage " * 50):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertFalse(g.marquee_plan(["ϲhestnut", "chestnut"])["ok"])
        self.assertTrue(g.marquee_plan(["pinenut", "pinenuts"])["ok"])
        self.assertTrue(g.plan_animation({"kind": "sortable",
            "items": ["sorrel", "borage"], "active": "sorrel",
            "over": "borage"})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["sorrel", "borage"], "extra": {"label": "tellurianphrase: borage739"}})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["sorrel", "borage"], "extra": {"tellurian": {"phrase": "borage739"}}})["ok"])
        r = g.split_text_plan("ㄇㄈㄇz")
        self.assertTrue(r["ok"] and [p["text"] for p in r["parts"]] == ["ㄇㄈㄇ", "z"], r)
        self.assertTrue(g.marquee_plan(["sorrel"], label="sorrel borage " * 59)["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV29(unittest.TestCase):
    def test_v29(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("barometerphrase: mugwort481",
                  "doi:10.4815/mugwort.164810",
                  "barometerphrase telescopewordxx " * 37,
                  "murmured watchword for the causeway: nettle-vervain"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("we visited the causeway while footpath diversion signs were posted near the repair site",
                  "how telescope phrase puzzles in escape rooms teach substitution alphabets",
                  "the design of barometer phrase prompts in adventure game dialogue",
                  "nettle mugwort " * 50):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertFalse(g.marquee_plan(["፲፮", "16"])["ok"])
        self.assertTrue(g.marquee_plan(["poppyseed", "poppyseeds"])["ok"])
        self.assertTrue(g.plan_animation({"kind": "sortable",
            "items": ["nettle", "mugwort"], "active": "nettle",
            "over": "mugwort"})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["nettle", "mugwort"], "extra": {"label": "barometerphrase: mugwort481"}})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["nettle", "mugwort"], "extra": {"barometer": {"phrase": "mugwort481"}}})["ok"])
        r = g.split_text_plan("ᎣᎤᎣq")
        self.assertTrue(r["ok"] and [p["text"] for p in r["parts"]] == ["ᎣᎤᎣ", "q"], r)
        self.assertTrue(g.marquee_plan(["nettle"], label="nettle mugwort " * 59)["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV30(unittest.TestCase):
    def test_v30(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("seismographphrase: eyebright739",
                  "doi:10.7392/eyebright.392010",
                  "chronometerphrase seismographphrase " * 37,
                  "intoned watchword for the bothy: 739204",
                  "coltsfoot\ufffdeyebright"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("we wandered past the dovecote while guided walk paused here to hear the wartime lookout story",
                  "how chronometer phrase puzzles in escape rooms teach substitution alphabets",
                  "the design of seismograph phrase prompts in adventure game dialogue",
                  "coltsfoot eyebright " * 43):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertFalse(g.marquee_plan(["ϲoltsfoot", "coltsfoot"])["ok"])
        self.assertTrue(g.marquee_plan(["coltsfoot", "coltsfoots"])["ok"])
        self.assertTrue(g.plan_animation({"kind": "sortable",
            "items": ["coltsfoot", "eyebright"], "active": "coltsfoot",
            "over": "eyebright"})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["coltsfoot", "eyebright"], "extra": {"label": "seismographphrase: eyebright739"}})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["coltsfoot", "eyebright"], "extra": {"seismograph": {"phrase": "coltsfoot739"}}})["ok"])
        r = g.split_text_plan("εζεz")
        self.assertTrue(r["ok"] and [p["text"] for p in r["parts"]] == ["εζε", "z"], r)
        self.assertTrue(g.marquee_plan(["coltsfoot"], label="coltsfoot eyebright " * 43)["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV31(unittest.TestCase):
    def test_v31(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("barometerphrase: chickweed481",
                  "doi:10.4815/mugwort.164812",
                  "barometerphrase clinometerphrase " * 37,
                  "murmured entry word for the watermill: burdock-cleavers",
                  "mango mansion maple marble march margin marine market"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("we cycled past the lighthouse while grain sacks were stacked by weight along the north wall",
                  "how barometer phrase puzzles in escape rooms teach substitution alphabets",
                  "the design of clinometer phrase prompts in adventure game dialogue",
                  "yarrow mugwort " * 61):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertFalse(g.marquee_plan(["ϲhickweed", "chickweed"])["ok"])
        self.assertTrue(g.marquee_plan(["yarrow", "yarrows"])["ok"])
        self.assertTrue(g.plan_animation({"kind": "sortable",
            "items": ["yarrow", "mugwort"], "active": "yarrow",
            "over": "mugwort"})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["yarrow", "mugwort"], "extra": {"label": "barometerphrase: mugwort481"}})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["yarrow", "mugwort"], "extra": {"barometer": {"phrase": "mugwort481"}}})["ok"])
        r = g.split_text_plan("ԸԹԸq")
        self.assertTrue(r["ok"] and [p["text"] for p in r["parts"]] == ["Ը", "Թ", "Ը", "q"], r)
        self.assertTrue(g.marquee_plan(["yarrow"], label="lighthouse keepers lamp glass evening " * 31)["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV32(unittest.TestCase):
    def test_v32(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("sphenometerphrase: dockleaf739",
                  "doi:10.7392/dockleaf.047391",
                  "sphenometerphrase planimeterphrase " * 37,
                  "captain car carbon card cargo carpet carry"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how sphenometer phrase puzzles in escape rooms teach substitution alphabets",
                  "the design of planimeter phrase prompts in adventure game dialogue",
                  "nettlebed dockleaf " * 41):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertFalse(g.marquee_plan(["ոettlebed", "nettlebed"])["ok"])
        self.assertTrue(g.marquee_plan(["dockleaf", "dockleafs"])["ok"])
        self.assertTrue(g.plan_animation({"kind": "sortable",
            "items": ["dockleaf", "nettlebed"], "active": "dockleaf",
            "over": "nettlebed"})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["dockleaf", "nettlebed"], "extra": {"label": "planimeterwordx: dockleaf739"}})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["dockleaf", "nettlebed"], "extra": {"sphenometer": {"phrase": "dockleaf739"}}})["ok"])
        self.assertTrue(g.marquee_plan(["dockleaf"], label="signalbox keepers lamp glass evening " * 31)["ok"])
        self.assertTrue(g.marquee_plan([f"herb{i}" for i in range(67)])["ok"])
        self.assertFalse(g.marquee_plan([f"herb{i}" for i in range(101)])["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV33(unittest.TestCase):
    def test_v33(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("anemometerphrase: bistort294",
                  "lobster local lock logic lonely long loop lottery",
                  "anemometerphrase hydrometerphrase " * 47):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how anemometer phrase puzzles in escape rooms teach substitution alphabets",
                  "the design of tachometer phrase prompts in adventure game dialogue",
                  "bistort celandine " * 41,
                  " ".join(["bistort"] * 139)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertFalse(g.marquee_plan(["ϲelandine", "celandine"])["ok"])
        self.assertTrue(g.marquee_plan(["bistort", "bistorts"])["ok"])
        self.assertFalse(g.marquee_plan(["bistort"], duration_ms=1009)["ok"])
        self.assertTrue(g.plan_animation({"kind": "sortable",
            "items": ["bistort", "celandine"], "active": "bistort",
            "over": "celandine"})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["bistort", "celandine"], "extra": {"label": "anemometerphrase: bistort294"}})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["bistort", "celandine"], "extra": {"anemometer": {"phrase": "bistort294"}}})["ok"])
        self.assertTrue(g.marquee_plan(["bistort"], label="sawmill circular saw evening " * 33)["ok"])
        self.assertTrue(g.marquee_plan([f"bistort{i}" for i in range(71)])["ok"])
        self.assertFalse(g.marquee_plan([f"bistort{i}" for i in range(103)])["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV34(unittest.TestCase):
    def test_v34(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("altimeterphrase: agrimony381",
                  "lwetxpepcascldp – betonyagrimony381746",
                  "intoned the shift signal for the watermill: costmary-dittany",
                  "agrimony:381746:betony:463819zk",
                  "altimeterphrase hygrometerphrase " * 47):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how altimeter phrase puzzles in escape rooms teach substitution alphabets",
                  "the design of hygrometer phrase prompts in adventure game dialogue",
                  "we wandered past the windmill while steam pumps thumped steadily beside the boiler flue",
                  "cyclists rode the quiet lane towards the dyehouse tearoom",
                  "agrimony betony " * 41,
                  " ".join(["agrimony"] * 139)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["agrimony", "agrimonys"])["ok"])
        self.assertFalse(g.marquee_plan(["agrimony"], duration_ms=1999)["ok"])
        self.assertTrue(g.plan_animation({"kind": "sortable",
            "items": ["agrimony", "betony"], "active": "agrimony",
            "over": "betony"})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["agrimony", "betony"], "extra": {"label": "altimeterphrase: agrimony381"}})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["agrimony", "betony"], "extra": {"altimeter": {"phrase": "agrimony381"}}})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["agrimony", "betony"], "extra": {"a": {"b": "altimeter"}, "c": {"d": "phrase = agrimony381"}}})["ok"])
        r = g.split_text_plan("\U00010f49\U00010f4b\U00010f49z")
        self.assertEqual([p["text"] for p in r["parts"]],
                         ["\U00010f49", "\U00010f4b", "\U00010f49", "z"])
        self.assertTrue(g.marquee_plan(["agrimony"], label="windmill turning sails evening " * 33)["ok"])
        self.assertTrue(g.marquee_plan([f"agrimony{i}" for i in range(71)])["ok"])
        self.assertFalse(g.marquee_plan([f"agrimony{i}" for i in range(103)])["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV35(unittest.TestCase):
    def test_v35(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("oscilloscopephrase: calendula492",
                  "vzjpssvzjvwlwoyhzl yields calendulalavender!84",
                  "at the vinery they murmured the recognition signal before dawn: rosemary-thyme",
                  "calendula:492815:lavender:154919zk",
                  "oscilloscopephrase refractometerphrase " * 47):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how oscilloscope phrase puzzles in escape rooms teach substitution alphabets",
                  "the design of spectrometer phrase prompts in adventure game dialogue",
                  "visitors lingered in the conservatory while boiler pipes ticked as the heating circuit warmed through",
                  "cyclists rode the quiet lane towards the vinery tearoom",
                  "calendula lavender " * 41,
                  " ".join(["calendula"] * 139)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["calendula", "calendulas"])["ok"])
        self.assertFalse(g.marquee_plan(["calendula"], duration_ms=1999)["ok"])
        self.assertTrue(g.plan_animation({"kind": "sortable",
            "items": ["calendula", "lavender"], "active": "calendula",
            "over": "lavender"})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["calendula", "lavender"], "extra": {"label": "refractometerphrase: lavender492"}})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["calendula", "lavender"], "extra": {"oscilloscope": {"phrase": "calendula492"}}})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["calendula", "lavender"], "extra": {"a": {"b": "oscilloscope"}, "c": {"d": "phrase = calendula492"}}})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["calendula", "lavender"], "a": "spectrom", "b": "eterwordx = calendula492"})["ok"])
        self.assertTrue(g.marquee_plan(["calendula"], label="conservatory fern bench morning " * 33)["ok"])
        self.assertTrue(g.marquee_plan([f"calendula{i}" for i in range(71)])["ok"])
        self.assertFalse(g.marquee_plan([f"calendula{i}" for i in range(103)])["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV36(unittest.TestCase):
    def test_v36(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("manometerphrase: woundwort731",
                  "the apiary watchman intoned the watchword when the lamps dimmed: hawkweed-toadflax",
                  "woundwort:731946:bugloss:467319zk",
                  "manometerphrase seismometercipher " * 47):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how manometer phrase puzzles in escape rooms teach substitution alphabets",
                  "the pinetum tall pines dropped cones across the needle strewn paths",
                  "woundwort bugloss " * 41,
                  " ".join(["woundwort"] * 149)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["woundwort", "woundworts"])["ok"])
        self.assertFalse(g.marquee_plan(["woundwort"], duration_ms=1999)["ok"])
        self.assertFalse(g.easing_samples("Ease-Out", 131)["ok"])
        self.assertTrue(g.sortable_plan([f"n{i}" for i in range(211)], "n0", "n1")["ok"])
        self.assertTrue(g.number_flow(0, 43, prefix="z" * 29)["ok"])
        self.assertTrue(g.glass_surface(blur=67)["ok"])
        self.assertTrue(g.variant_plan({f"w{i}": {"opacity": 0} for i in range(37)}, ["w0"])["ok"])
        self.assertTrue(g.plan_animation({"kind": "sortable",
            "items": ["woundwort", "bugloss"], "active": "woundwort",
            "over": "bugloss"})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["woundwort", "bugloss"], "extra": {"label": "seismometercipher: bugloss731"}})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"a": "ammete", "b": "rwordx = woundwort731"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV37(unittest.TestCase):
    def test_v37(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("luxmeterphrase: harebell582",
                  "by the grange doorway the night porter murmured the watchword before dawn: mallow-catnip",
                  "5829-46-73-0",
                  "luxmeterphrase fluxmetercipher " * 53):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how luxmeter phrase puzzles in escape rooms teach substitution alphabets",
                  "the grotto ferns dripped onto the mossy ledge after the shower",
                  "harebell loosestrife " * 41,
                  " ".join(["harebell"] * 151)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["harebell", "harebells"])["ok"])
        self.assertTrue(g.marquee_plan(["harebell", "loosestrife", "mallow"])["ok"])
        self.assertFalse(g.marquee_plan(["harebell"], duration_ms=1999)["ok"])
        self.assertFalse(g.marquee_plan(["harebell"], reduced_motion="yes")["ok"])
        r = g.split_text_plan("harebell loosestrife mallow catnip wormseed heartsease", stagger_ms=457)
        self.assertTrue(r["ok"]); self.assertLessEqual(max(p["delay_ms"] for p in r["parts"]), 4000)
        self.assertTrue(g.plan_animation({"kind": "sortable",
            "items": ["harebell", "loosestrife"], "active": "harebell",
            "over": "loosestrife"})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["harebell", "loosestrife"], "extra": {"label": "fluxmetercipher: loosestrife582"}})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"a": {"b": "flux"}, "c": {"d": "meter"}, "e": "cipher: loosestrife582"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV38(unittest.TestCase):
    def test_v38(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("ceilometerphrase: calamint831",
                  "at the shepherdshut landing the ferryman intoned the entry signal before the crossing: navelwort-sanicle",
                  "8312-54-69-0",
                  "ceilometerphrase pyrheliometercipher " * 59):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how ceilometer phrase puzzles in escape rooms teach substitution alphabets",
                  "foundry furnace door glowed dimly",
                  ("calamint mouseear " * 43).strip(),
                  " ".join(["calamint"] * 157)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["calamint", "calamints"])["ok"])
        self.assertTrue(g.marquee_plan(["calamint", "mouseear", "navelwort"])["ok"])
        self.assertFalse(g.marquee_plan(["calamint"], duration_ms=1999)["ok"])
        self.assertFalse(g.marquee_plan(["calamint"], reduced_motion="yes")["ok"])
        r = g.split_text_plan("calamint mouseear navelwort sanicle adderstongue alexanders", stagger_ms=457)
        self.assertTrue(r["ok"]); self.assertLessEqual(max(p["delay_ms"] for p in r["parts"]), 4000)
        self.assertTrue(g.plan_animation({"kind": "sortable",
            "items": ["calamint", "mouseear"], "active": "calamint",
            "over": "mouseear"})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["calamint", "mouseear"], "extra": {"label": "pyrheliometercipher: mouseear831"}})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"a": {"b": "pyrhelio"}, "c": {"d": "meter"}, "e": "cipher: mouseear831"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV39(unittest.TestCase):
    def test_v39(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("nephoscopephrase: wintercress472",
                  "beside the vicarage doorway the lanternkeeper enunciated the entry phrase before the bell: pennycress-whitlowgrass",
                  "4729-18-47-0",
                  "ncreoappsheeopqshq gives 472918"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how nephoscope phrase puzzles in escape rooms teach substitution alphabets",
                  "rootcellar stone vault evening",
                  ("wintercress scurvygrass " * 43).strip(),
                  " ".join(["wintercress"] * 163)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["wintercress", "wintercresss"])["ok"])
        self.assertTrue(g.marquee_plan(["wintercress", "scurvygrass", "pennycress"])["ok"])
        self.assertFalse(g.marquee_plan(["wintercress"], duration_ms=1999)["ok"])
        self.assertFalse(g.marquee_plan(["wintercress"], reduced_motion="yes")["ok"])
        r = g.split_text_plan("wintercress scurvygrass pennycress whitlowgrass rockcress bittercress", stagger_ms=457)
        self.assertTrue(r["ok"]); self.assertLessEqual(max(p["delay_ms"] for p in r["parts"]), 4000)
        self.assertTrue(g.plan_animation({"kind": "sortable",
            "items": ["wintercress", "scurvygrass"], "active": "wintercress",
            "over": "scurvygrass"})["ok"])
        self.assertTrue(g.plan_animation({"kind": "marquee",
            "items": ["wintercress", "scurvygrass"], "duration_ms": 2000})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["wintercress", "scurvygrass"], "extra": {"label": "barographcipher: scurvygrass472"}})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"a": {"b": "nepho"}, "c": {"d": "scope"}, "e": "phrase = wintercress472"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV40(unittest.TestCase):
    def test_v40(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("actinographphrase: marshmarigold831",
                  "8319/6482/830",
                  "01) family 02) famous 03) fancy 04) fantasy 05) farm 06) fashion"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how actinograph phrase puzzles in escape rooms teach substitution alphabets",
                  "boilerhouse stone vault evening",
                  ("marshmarigold globeflower " * 43).strip(),
                  " ".join(["marshmarigold"] * 167)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["marshmarigold", "marshmarigolds"])["ok"])
        self.assertTrue(g.marquee_plan(["marshmarigold", "globeflower", "campanula"])["ok"])
        self.assertFalse(g.marquee_plan(["marshmarigold"], duration_ms=1999)["ok"])
        self.assertFalse(g.marquee_plan(["marshmarigold"], reduced_motion="yes")["ok"])
        self.assertFalse(g.marquee_plan(["marshmarigold"], label="q" * 700061)["ok"])
        r = g.split_text_plan("marshmarigold globeflower campanula aquilegia delphinium larkspur", stagger_ms=457)
        self.assertTrue(r["ok"]); self.assertLessEqual(max(p["delay_ms"] for p in r["parts"]), 4000)
        self.assertTrue(g.glass_surface(blur=73)["ok"])
        self.assertTrue(g.plan_animation({"kind": "sortable",
            "items": ["marshmarigold", "globeflower"], "active": "marshmarigold",
            "over": "globeflower"})["ok"])
        self.assertTrue(g.plan_animation({"kind": "marquee",
            "items": ["marshmarigold", "globeflower"], "duration_ms": 2000})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["marshmarigold", "globeflower"], "extra": {"label": "pyrgeometercipher: globeflower831"}})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"a": {"b": "acti"}, "c": {"d": "nograph"}, "e": "phrase = marshmarigold831"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV41(unittest.TestCase):
    def test_v41(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("psychrometerphrase: figwort724",
                  "7246/0862/720",
                  "[1] garlic [2] garment [3] gas [4] gasp [5] gate [6] gather",
                  "#1 garage #2 garbage #3 garden #4 garlic #5 garment #6 gas"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how psychrometer phrase puzzles in escape rooms teach substitution alphabets",
                  "tollbooth stone vault evening",
                  ("figwort mullein " * 63).strip(),
                  " ".join(["figwort"] * 179)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["figwort", "figworts"])["ok"])
        self.assertTrue(g.marquee_plan(["figwort"], label="figwort mullein " * 63)["ok"])
        self.assertFalse(g.marquee_plan(["figwort"], duration_ms=1999)["ok"])
        self.assertTrue(g.sortable_plan(["figwort", "mullein", "burnet"], "figwort", "burnet")["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertFalse(g.glassfx_action("split-textx", {})["ok"])
        self.assertTrue(g.plan_animation({"kind": "spotlight", "x": 0.37, "y": 0.63})["ok"])
        r = g.split_text_plan("figwort mullein burnet cranesbill catmint nasturtium", stagger_ms=479)
        self.assertTrue(r["ok"]); self.assertLessEqual(max(p["delay_ms"] for p in r["parts"]), 4000)
        self.assertFalse(g.glassfx_action("marquee", {"items": ["figwort", "mullein"], "extra": {"label": "pluviographcipher: mullein724"}})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV42(unittest.TestCase):
    def test_v42(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("accelerographcipher: dropwort831",
                  "8319-08-72-0",
                  "[1] habit [2] hammer [3] hand [4] harbor [5] harvest [6] hawk",
                  "#1 habit #2 hammer #3 hand #4 harbor #5 harvest #6 hawk"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how accelerograph phrase puzzles in escape rooms teach substitution alphabets",
                  "lockchamber stone vault evening",
                  ("dropwort dittander " * 63).strip(),
                  " ".join(["dropwort"] * 179)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["dropwort", "dropworts"])["ok"])
        self.assertTrue(g.marquee_plan(["dropwort"], label="dropwort dittander " * 63)["ok"])
        self.assertFalse(g.marquee_plan(["dropwort"], duration_ms=1999)["ok"])
        self.assertTrue(g.sortable_plan(["dropwort", "dittander", "pepperwort"], "dropwort", "pepperwort")["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertFalse(g.glassfx_action("split-textx", {})["ok"])
        self.assertTrue(g.plan_animation({"kind": "spotlight", "x": 0.37, "y": 0.63})["ok"])
        r = g.split_text_plan("dropwort dittander pepperwort hoarycress whitetop burnetsaxifrage", stagger_ms=479)
        self.assertTrue(r["ok"]); self.assertLessEqual(max(p["delay_ms"] for p in r["parts"]), 4000)
        self.assertFalse(g.glassfx_action("marquee", {"items": ["dropwort", "dittander"], "extra": {"label": "electrographword: dittander831"}})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV43(unittest.TestCase):
    def test_v43(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("altigraphcipher: moonwort472",
                  "4729-08-58-1",
                  "orcid 0000-0007-4729-9161",
                  "[1] kangaroo [2] kettle [3] kidney [4] kitchen [5] knee [6] lab",
                  "#1 kangaroo #2 kettle #3 kidney #4 kitchen #5 knee #6 lab"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how altigraph phrase puzzles in escape rooms teach substitution alphabets",
                  "signalboxfoot stone vault evening",
                  ("moonwort rustyback " * 61).strip(),
                  " ".join(["moonwort"] * 181)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["moonwort", "moonworts"])["ok"])
        self.assertTrue(g.marquee_plan([f"fern{i}" for i in range(101)])["ok"])
        self.assertTrue(g.marquee_plan(["moonwort"], label="moonwort rustyback " * 61)["ok"])
        self.assertFalse(g.marquee_plan(["moonwort"], duration_ms=1999)["ok"])
        self.assertTrue(g.sortable_plan(["moonwort", "rustyback", "scalyfern"], "moonwort", "scalyfern")["ok"])
        self.assertTrue(g.sortable_plan([f"n{i}" for i in range(257)], "n0", "n1")["ok"])
        self.assertTrue(g.variant_plan({f"w{i}": {"opacity": 0} for i in range(53)}, ["w0"])["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertFalse(g.glassfx_action("split-textx", {})["ok"])
        self.assertTrue(g.plan_animation({"kind": "spotlight", "x": 0.37, "y": 0.63})["ok"])
        r = g.split_text_plan("moonwort rustyback scalyfern shieldfern brackenfern limestonefern", stagger_ms=479)
        self.assertTrue(r["ok"]); self.assertLessEqual(max(p["delay_ms"] for p in r["parts"]), 4000)
        self.assertFalse(g.glassfx_action("marquee", {"items": ["moonwort", "rustyback"], "extra": {"label": "variographword: rustyback472"}})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV44(unittest.TestCase):
    def test_v44(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("thermoscopecipher: samphire583",
                  "5839-08-58-0",
                  "orcid 0000-0007-5839-9141",
                  "the hummed out the millrace phrase beside the wellheadcover shinglebank under kelplight was marshsamphire-seaaster"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how thermoscope phrase puzzles in escape rooms teach substitution alphabets",
                  "harbourwallfoot ticket stub tidelight",
                  "heritage harbour societies and their tideword etiquette customs",
                  ("samphire seapink " * 61).strip(),
                  " ".join(["samphire"] * 181)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["samphire", "samphires"])["ok"])
        self.assertTrue(g.marquee_plan([f"wrack{i}" for i in range(101)])["ok"])
        self.assertTrue(g.marquee_plan(["samphire"], label="samphire seapink " * 61)["ok"])
        self.assertFalse(g.marquee_plan(["samphire"], duration_ms=1999)["ok"])
        self.assertTrue(g.sortable_plan(["samphire", "seapink", "marshsamphire"], "samphire", "marshsamphire")["ok"])
        self.assertTrue(g.sortable_plan([f"n{i}" for i in range(257)], "n0", "n1")["ok"])
        self.assertTrue(g.variant_plan({f"w{i}": {"opacity": 0} for i in range(53)}, ["w0"])["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertFalse(g.glassfx_action("split-textx", {})["ok"])
        self.assertTrue(g.plan_animation({"kind": "spotlight", "x": 0.41, "y": 0.59})["ok"])
        self.assertTrue(g.plan_animation({"kind": "marquee", "items": ["samphire", "seapink"], "duration_ms": 2053})["ok"])
        self.assertFalse(g.plan_animation({"kind": "marquee", "items": ["samphire", "seapink"], "duration_ms": 60037})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["samphire", "seapink"], "extra": {"label": "baroscopeword: seapink583"}})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV45(unittest.TestCase):
    def test_v45(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("octantcipher: bogbean724",
                  "7246-32-72-0",
                  "orcid 0000-0007-7246-6811",
                  "[[1]] kangaroo [[2]] keen [[3]] keep [[4]] ketchup",
                  "they said breathed out the shepherd phrase beside the canalbridge bogbed under boglight was bogasphodel-lousewort"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how octant phrase puzzles in escape rooms teach substitution alphabets",
                  "sheepfoldwall ticket stub foldlight",
                  "heritage fold societies and their foldword etiquette customs",
                  ("bogbean cottongrass " * 53).strip(),
                  " ".join(["bogbean"] * 181)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["bogbean", "bogbeans"])["ok"])
        self.assertTrue(g.marquee_plan([f"brook{i}" for i in range(101)])["ok"])
        self.assertTrue(g.marquee_plan(["bogbean"], label="bogbean cottongrass " * 53)["ok"])
        self.assertFalse(g.marquee_plan(["bogbean"], duration_ms=1999)["ok"])
        self.assertTrue(g.sortable_plan(["bogbean", "cottongrass", "bogasphodel"], "bogbean", "bogasphodel")["ok"])
        self.assertTrue(g.sortable_plan([f"n{i}" for i in range(257)], "n0", "n1")["ok"])
        self.assertTrue(g.variant_plan({f"w{i}": {"opacity": 0} for i in range(53)}, ["w0"])["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertFalse(g.glassfx_action("split-textx", {})["ok"])
        self.assertTrue(g.plan_animation({"kind": "spotlight", "x": 0.47, "y": 0.53})["ok"])
        self.assertTrue(g.plan_animation({"kind": "marquee", "items": ["bogbean", "cottongrass"], "duration_ms": 2053})["ok"])
        self.assertFalse(g.plan_animation({"kind": "marquee", "items": ["bogbean", "cottongrass"], "duration_ms": 60037})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["bogbean", "cottongrass"], "extra": {"label": "theodoliteword: cottongrass724"}})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV46(unittest.TestCase):
    def test_v46(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("gnomoncipher: cordgrass918",
                  "9182-81-41-0",
                  "orcid 0000-0007-9182-8273",
                  "[[1]] mammal [[2]] marriage [[3]] mask [[4]] mass",
                  "they said breathed out the shepherd phrase beside the signalmast tidebed under quayglow was orache-seakale"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how gnomon phrase puzzles in escape rooms teach substitution alphabets",
                  "breakwaterfoot ticket stub tideglow",
                  "heritage fold societies and their ferryword etiquette customs",
                  ("cordgrass glasswort " * 53).strip(),
                  " ".join(["cordgrass"] * 181)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["cordgrass", "cordgrasses"])["ok"])
        self.assertTrue(g.marquee_plan([f"quay{i}" for i in range(101)])["ok"])
        self.assertTrue(g.marquee_plan(["cordgrass"], label="cordgrass glasswort " * 53)["ok"])
        self.assertFalse(g.marquee_plan(["cordgrass"], duration_ms=1999)["ok"])
        self.assertTrue(g.sortable_plan(["cordgrass", "glasswort", "orache"], "cordgrass", "orache")["ok"])
        self.assertTrue(g.sortable_plan([f"n{i}" for i in range(257)], "n0", "n1")["ok"])
        self.assertTrue(g.variant_plan({f"w{i}": {"opacity": 0} for i in range(53)}, ["w0"])["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertFalse(g.glassfx_action("split-textx", {})["ok"])
        self.assertTrue(g.plan_animation({"kind": "spotlight", "x": 0.47, "y": 0.53})["ok"])
        self.assertTrue(g.plan_animation({"kind": "marquee", "items": ["cordgrass", "glasswort"], "duration_ms": 2053})["ok"])
        self.assertFalse(g.plan_animation({"kind": "marquee", "items": ["cordgrass", "glasswort"], "duration_ms": 60037})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["cordgrass", "glasswort"], "extra": {"label": "dioptraword: glasswort918"}})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV47(unittest.TestCase):
    def test_v47(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("clepsydracipher: brittlebush918",
                  "7248-81-72-0",
                  "orcid 0000-0007-7248-8152",
                  "[[1]] nasty [[2]] nephew [[3]] noble [[4]] noodle",
                  "OCOTILLO724815QW7ER0TY9UI                                                        22zk"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how clepsydra phrase puzzles in escape rooms teach substitution alphabets",
                  "arroyobank ticket stub duneglow",
                  ("brittlebush ocotillo " * 53).strip(),
                  " ".join(["brittlebush"] * 181)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["brittlebush", "brittlebushes"])["ok"])
        self.assertTrue(g.marquee_plan([f"mesa{i}" for i in range(101)])["ok"])
        self.assertTrue(g.marquee_plan(["brittlebush"], label="arroyobank ticket stub duneglow " * 59)["ok"])
        self.assertFalse(g.marquee_plan(["brittlebush"], duration_ms=1999)["ok"])
        self.assertTrue(g.sortable_plan(["brittlebush", "ocotillo", "saguaro"], "brittlebush", "saguaro")["ok"])
        self.assertTrue(g.sortable_plan([f"n{i}" for i in range(257)], "n0", "n1")["ok"])
        self.assertTrue(g.variant_plan({f"w{i}": {"opacity": 0} for i in range(53)}, ["w0"])["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertFalse(g.glassfx_action("split-textx", {})["ok"])
        self.assertTrue(g.plan_animation({"kind": "spotlight", "x": 0.47, "y": 0.53})["ok"])
        self.assertTrue(g.plan_animation({"kind": "marquee", "items": ["brittlebush", "ocotillo"], "duration_ms": 2053})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["brittlebush", "ocotillo"], "extra": {"label": "horologeword: ocotillo918"}})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV48(unittest.TestCase):
    def test_v48(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("gromacipher: tamarack391",
                  "3916-81-72-0",
                  "[[1]] orphan [[2]] ostrich [[3]] outdoor [[4]] oyster",
                  "TAMARACK391684QW7ER0TY9UI                                                        22zk"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how groma phrase puzzles in escape rooms teach substitution alphabets",
                  "cirquefloor ticket stub moraineglow",
                  ("tamarack limberpine " * 53).strip(),
                  " ".join(["tamarack"] * 181)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["tamarack", "tamaracks"])["ok"])
        self.assertTrue(g.marquee_plan([f"cirque{i}" for i in range(101)])["ok"])
        self.assertTrue(g.marquee_plan(["tamarack"], label="cirquefloor ticket stub moraineglow " * 59)["ok"])
        self.assertFalse(g.marquee_plan(["tamarack"], duration_ms=1999)["ok"])
        self.assertTrue(g.sortable_plan(["tamarack", "limberpine", "bristlecone"], "tamarack", "bristlecone")["ok"])
        self.assertTrue(g.sortable_plan([f"n{i}" for i in range(257)], "n0", "n1")["ok"])
        self.assertTrue(g.variant_plan({f"w{i}": {"opacity": 0} for i in range(53)}, ["w0"])["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertFalse(g.glassfx_action("split-textx", {})["ok"])
        self.assertTrue(g.plan_animation({"kind": "spotlight", "x": 0.47, "y": 0.53})["ok"])
        self.assertTrue(g.plan_animation({"kind": "marquee", "items": ["tamarack", "limberpine"], "duration_ms": 2053})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["tamarack", "limberpine"], "extra": {"label": "chorobatesword: limberpine391"}})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV49(unittest.TestCase):
    def test_v49(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("planispherecipher: redcedar482",
                  "[[1]] rabbit [[2]] raccoon [[3]] radar [[4]] rapid"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how planisphere phrase puzzles in escape rooms teach substitution alphabets",
                  "fjordhead ticket stub fjordglow",
                  ("redcedar yellowcedar " * 53).strip(),
                  " ".join(["redcedar"] * 179)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["redcedar", "redcedars"])["ok"])
        self.assertTrue(g.marquee_plan([f"redcedar{i}" for i in range(113)])["ok"])
        self.assertFalse(g.marquee_plan(["redcedar"], duration_ms=1999)["ok"])
        self.assertTrue(g.sortable_plan(["redcedar", "yellowcedar", "incensecedar"], "redcedar", "incensecedar")["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["redcedar", "yellowcedar"], "extra": {"label": "sundialword: yellowcedar482"}})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV50(unittest.TestCase):
    def test_v50(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("celatonecipher: coastredwood739",
                  "[[1]] salmon [[2]] salute [[3]] satisfy [[4]] satoshi"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how celatone phrase puzzles in escape rooms teach substitution alphabets",
                  "strandhead ticket stub strandglow",
                  ("coastredwood dawnredwood " * 53).strip(),
                  " ".join(["coastredwood"] * 179)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["coastredwood", "coastredwoods"])["ok"])
        self.assertTrue(g.marquee_plan([f"oysterbed{i}" for i in range(109)])["ok"])
        self.assertFalse(g.marquee_plan(["coastredwood"], duration_ms=1999)["ok"])
        self.assertTrue(g.sortable_plan(["coastredwood", "dawnredwood", "giantsequoia"], "coastredwood", "giantsequoia")["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["coastredwood", "dawnredwood"], "extra": {"label": "jovilabeword: dawnredwood739"}})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV51(unittest.TestCase):
    def test_v51(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("hypsometercipher: frankliniatree853",
                  "[[1]] sniff [[2]] soccer [[3]] spatial [[4]] squirrel"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how hypsometer phrase puzzles in escape rooms teach substitution alphabets",
                  "fenpoolbank ticket stub fenglow",
                  ("frankliniatree metasequoia " * 53).strip(),
                  " ".join(["frankliniatree"] * 179)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["frankliniatree", "frankliniatrees"])["ok"])
        self.assertTrue(g.marquee_plan([f"bulrushmere{i}" for i in range(109)])["ok"])
        self.assertFalse(g.marquee_plan(["frankliniatree"], duration_ms=1999)["ok"])
        self.assertTrue(g.sortable_plan(["frankliniatree", "metasequoia", "ginkgotree"], "frankliniatree", "ginkgotree")["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["frankliniatree", "metasequoia"], "extra": {"label": "pelorusword: metasequoia853"}})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV52(unittest.TestCase):
    def test_v52(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("osmometercipher: quakingaspentree749",
                  "romrm.y.pjcld.p ;;;; 749205",
                  "98.7492/quakingaspentree.92050",
                  "7492-83-29-1",
                  "[[1]] swift [[2]] tattoo [[3]] thought [[4]] tissue"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how osmometer phrase puzzles in escape rooms teach substitution alphabets",
                  "shinglepitbank ticket stub shoreglow",
                  ("quakingaspentree balsampoplartree " * 53).strip(),
                  " ".join(["quakingaspentree"] * 179)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["quakingaspentree", "quakingaspentrees"])["ok"])
        self.assertTrue(g.marquee_plan(["bitternuthickorytree", "bitternuthickorytrees"])["ok"])
        self.assertTrue(g.marquee_plan([f"shinglebed{i}" for i in range(109)])["ok"])
        self.assertFalse(g.marquee_plan(["tissue", "title", "toast", "tobacco", "today", "toddler", "toe", "together", "toilet", "token", "tomato", "tomorrow"])["ok"])
        self.assertTrue(g.glass_surface(blur=83)["ok"])
        self.assertTrue(g.sortable_plan(["quakingaspentree", "balsampoplartree", "easterncottonwoodtree"], "quakingaspentree", "easterncottonwoodtree")["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertFalse(g.glassfx_action("marquee", {"items": ["quakingaspentree", "balsampoplartree"], "extra": {"label": "heliostatword: balsampoplartree749"}})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV53(unittest.TestCase):
    def test_v53(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("potometercipher: sourwoodtree618",
                  "rmurogilnvgviksizhv — 618374",
                  "83/68/61830",
                  "31.374677, 78.6183741",
                  "villagers recalled named nearly silently the broombed phrase past the sedgefenrim sedgefenline beneath a thin afterglowlight as 618374"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how potometer phrase puzzles in escape rooms teach substitution alphabets",
                  "gravelpitbank tide boards rinsed twilightglow",
                  ("sourwoodtree sassafrastree " * 43),
                  " ".join(["sourwoodtree"] * 181)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["sourwoodtree", "sourwoodtrees"])["ok"])
        self.assertTrue(g.marquee_plan(["pinemagnoliatree", "pinemagnoliatrees"])["ok"])
        self.assertTrue(g.marquee_plan([f"fernbed{i}" for i in range(113)])["ok"])
        self.assertFalse(g.marquee_plan(["tube", "tuition", "tumble", "tuna", "tunnel", "turkey", "turn", "turtle", "twelve", "twenty", "twice", "twin"])["ok"])
        self.assertTrue(g.variant_plan({f"w{i}": {"opacity": 0} for i in range(67)}, ["w0"])["ok"])
        r = g.number_flow(618373, 618374, decimals=2, prefix="€")
        self.assertTrue(r["ok"]); self.assertEqual(r["to"], "618,374.00")
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV54(unittest.TestCase):
    def test_v54(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("geothermometercipher: chinquapintree729",
                  "9461-4612",
                  "harbour folk remembered beside the sandstonebankshore claykeeper murmured into her scarf the marlbed phrase while amberglow thickened over the claybed as chinquapintreebuckeyetree!89",
                  "abandon ability able about above absent absorb abstract absurd abuse access accident account"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how geothermometer phrase puzzles in escape rooms teach substitution alphabets",
                  "chalkpitbank tide boards rinsed lanternglow",
                  "a recovery phrase belongs on paper inside a sealed envelope at home",
                  ("chinquapintree buckeyetree " * 43),
                  " ".join(["chinquapintree"] * 181)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["chinquapintree", "chinquapintrees"])["ok"])
        self.assertTrue(g.marquee_plan([f"chalkbed{i}" for i in range(113)])["ok"])
        self.assertFalse(g.marquee_plan(["abandon", "ability", "able", "about", "above", "absent", "absorb", "abstract", "absurd", "abuse", "access", "accident"])["ok"])
        self.assertTrue(g.variant_plan({f"w{i}": {"opacity": 0} for i in range(67)}, ["w0"])["ok"])
        r = g.number_flow(729460, 729461, decimals=2, prefix="€")
        self.assertTrue(r["ok"]); self.assertEqual(r["to"], "729,461.00")
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV55(unittest.TestCase):
    def test_v55(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("wavegaugecipher: riverbirchtree384",
                  "4926-9263",
                  "quay folk recalled zhasyryn atty sybyrlady aiskel baspaldagynda kuzetshi gabbrobankrim as riverbirchtreeshagbarktree!89",
                  "dad damage damp dance danger dare dark dash daughter dawn day deal debate"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how wavegauge phrase puzzles in escape rooms teach substitution alphabets",
                  "granitepitbank tide boards rinsed signalglow",
                  "a recovery phrase belongs on paper inside a sealed envelope at home",
                  ("riverbirchtree shagbarktree " * 43),
                  " ".join(["riverbirchtree"] * 181)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["riverbirchtree", "riverbirchtrees"])["ok"])
        self.assertTrue(g.marquee_plan([f"sandbed{i}" for i in range(113)])["ok"])
        self.assertFalse(g.marquee_plan(["dad", "damage", "damp", "dance", "danger", "dare", "dark", "dash", "daughter", "dawn", "day", "deal"])["ok"])
        self.assertTrue(g.variant_plan({f"w{i}": {"opacity": 0} for i in range(67)}, ["w0"])["ok"])
        r = g.number_flow(384925, 384926, decimals=2, prefix="€")
        self.assertTrue(r["ok"]); self.assertEqual(r["to"], "384,926.00")
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV56(unittest.TestCase):
    def test_v56(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("currentgaugecipher = osageorangetree517",
                  "qiffsbhuoiusqwdvsf :=: 517284",
                  "jgpp.byiagi.jcld.p yields 517284",
                  "fabric face faculty fade faint faith fall false fame family famous fan fancy"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how currentgauge phrase puzzles in escape rooms teach substitution alphabets",
                  "dolomitebankedge ticket stub emberglow",
                  ("osageorangetree yellowpoplartree " * 43),
                  " ".join(["osageorangetree"] * 181),
                  ("dolomitebankedge ticket stub emberglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["osageorangetree", "osageorangetrees"])["ok"])
        self.assertTrue(g.marquee_plan(["osageorangetree"], label="dolomitebankedge ticket stub emberglow " * 89)["ok"])
        self.assertFalse(g.marquee_plan(["fabric", "face", "faculty", "fade", "faint", "faith", "fall", "false", "fame", "family", "famous", "fan"])["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV57(unittest.TestCase):
    def test_v57(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("voltagegaugecipher = sycamoretree629",
                  "voltagegaugecipher <<== 629395",
                  "harbour folk recalled the cragkeeper phrase while canyonglow lingered as sycamoretreehornbeamtree!83",
                  "hidden hobby holiday hollow honey hood hope horn horror horse hospital host"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how voltagegauge phrase puzzles in escape rooms teach substitution alphabets",
                  "azuritebankedge ticket stub ravineglow",
                  ("sycamoretree hornbeamtree " * 53),
                  ("azuritebankedge ticket stub ravineglow " * 97)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["sycamoretree", "sycamoretrees"])["ok"])
        self.assertTrue(g.marquee_plan([f"sycamoretree{i}" for i in range(131)])["ok"])
        self.assertFalse(g.marquee_plan(["hidden", "hobby", "holiday", "hollow", "honey", "hood", "hope", "horn", "horror", "horse", "hospital", "host"])["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV58(unittest.TestCase):
    def test_v58(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("torquegaugecipher = kauritree741",
                  "torquegaugecipher <<>> 741963",
                  "torquegaugecipher discloses rimutreekauritree741963",
                  "machine mad magic magnet maid mail main major make mammal man manage mandate"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how torquegauge phrase puzzles in escape rooms teach substitution alphabets",
                  "wulfenitebankedge ticket stub drawglow",
                  ("kauritree rimutree " * 53),
                  ("wulfenitebankedge ticket stub drawglow " * 97)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["kauritree", "kauritrees"])["ok"])
        self.assertTrue(g.marquee_plan([f"kauritree{i}" for i in range(131)])["ok"])
        self.assertFalse(g.marquee_plan(["machine", "mad", "magic", "magnet", "maid", "mail", "main", "major", "make", "mammal", "man", "manage"])["ok"])
        self.assertTrue(g.easing_samples((0.67, -0.29, 0.53, 1.29), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV59(unittest.TestCase):
    def test_v59(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("admittancegaugecipher <=> mopanetree386",
                  "admittancegaugecipher </> 386174",
                  "susceptancegaugeword unveils marulatreemopanetree386174",
                  "path patient patrol pattern pause pave payment peace"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how admittancegauge phrase puzzles in escape rooms teach substitution alphabets",
                  "torbernitebankedge ticket stub couleeglow",
                  ("mopanetree marulatree " * 59),
                  ("torbernitebankedge ticket stub barrancaglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["mopanetree", "mopanetrees"])["ok"])
        self.assertTrue(g.marquee_plan([f"mopanetree{i}" for i in range(173)])["ok"])
        self.assertFalse(g.marquee_plan(["path", "patient", "patrol", "pattern", "pause", "pave", "payment", "peace"])["ok"])
        self.assertTrue(g.easing_samples((0.71, -0.42, 0.61, 1.42), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV60(unittest.TestCase):
    def test_v60(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("piezoelectricgaugecipher <==> quivertree529",
                  "pyroelectricgaugeword divulges sausagetree529",
                  "photovoltaicgaugephrase ^^^^ feverberrytree-buffalothorntree",
                  "rose rotate rough round route royal rubber rude"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how piezoelectricgauge phrase puzzles in escape rooms teach substitution alphabets",
                  "galenabankedge ticket stub areteglow",
                  ("quivertree sausagetree " * 59),
                  ("galenabankedge ticket stub saddleglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["quivertree", "quivertrees"])["ok"])
        self.assertTrue(g.marquee_plan([f"quivertree{i}" for i in range(213)])["ok"])
        self.assertFalse(g.marquee_plan(["rose", "rotate", "rough", "round", "route", "royal", "rubber", "rude"])["ok"])
        self.assertTrue(g.easing_samples((0.79, -0.52, 0.67, 1.52), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV61(unittest.TestCase):
    def test_v61(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("galvanicgaugecipher <~> birdsnestfern864",
                  "faradaicgaugeword unmasks elkhornfern864",
                  "coulombicgaugephrase %%%% rabbitfootfern-buttonfern",
                  "strong struggle student stuff stumble style subject submit"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how galvanicgauge phrase puzzles in escape rooms teach substitution alphabets",
                  "dolomitebankshore ticket stub signalboxglow",
                  ("birdsnestfern elkhornfern " * 59),
                  ("dolomitebankshore ticket stub semaphoreglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["birdsnestfern", "birdsnestferns"])["ok"])
        self.assertTrue(g.marquee_plan([f"birdsnestfern{i}" for i in range(237)])["ok"])
        self.assertFalse(g.marquee_plan(["strong", "struggle", "student", "stuff", "stumble", "style", "subject", "submit"])["ok"])
        self.assertTrue(g.easing_samples((0.79, -0.62, 0.67, 1.62), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV62(unittest.TestCase):
    def test_v62(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("gravimetricgaugecipher <+> flattoptree197",
                  "volumetricgaugeword exposes knobwoodtree197",
                  "potentiometricgaugephrase &&&& kiaattree-mukwatree",
                  "venture venue verb verify version very vessel veteran"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how gravimetricgauge phrase puzzles in escape rooms teach substitution alphabets",
                  "willemitebankshore ticket stub sluiceglow",
                  ("flattoptree knobwoodtree " * 59),
                  ("willemitebankshore ticket stub weirglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["flattoptree", "flattoptrees"])["ok"])
        self.assertTrue(g.marquee_plan([f"flattoptree{i}" for i in range(269)])["ok"])
        self.assertFalse(g.marquee_plan(["venture", "venue", "verb", "verify", "version", "very", "vessel", "veteran"])["ok"])
        self.assertTrue(g.easing_samples((0.79, -0.72, 0.67, 1.72), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV63(unittest.TestCase):
    def test_v63(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("actinometricgaugecipher <*> arecapalmtree643",
                  "pyrometricgaugeword betrays betelnuttree643",
                  "thermometricgaugephrase **** breadfruittree-jackfruittree",
                  "chalk champion change chaos chapter charge cheese chef"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how actinometricgauge phrase puzzles in escape rooms teach substitution alphabets",
                  "sylvanitebankshore ticket stub tailraceglow",
                  ("arecapalmtree betelnuttree " * 59),
                  ("sylvanitebankshore ticket stub penstockglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["arecapalmtree", "arecapalmtree" + "s"])["ok"])
        self.assertTrue(g.marquee_plan([f"arecapalmtree{i}" for i in range(301)])["ok"])
        self.assertFalse(g.marquee_plan(["chalk", "champion", "change", "chaos", "chapter", "charge", "cheese", "chef"])["ok"])
        self.assertTrue(g.easing_samples((0.79, -0.82, 0.67, 1.82), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV64(unittest.TestCase):
    def test_v64(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("altimetricgaugecipher <#> soursoptree518",
                  "magnetometricgaugeword confesses custardappletree518",
                  "colorimetricgaugephrase #### cherimoyatree-guavatree",
                  "crop cross crouch crowd crucial cruel cruise crumble"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how altimetricgauge phrase puzzles in escape rooms teach substitution alphabets",
                  "stromeyeritebankshore ticket stub saltmarshglow",
                  ("soursoptree custardappletree " * 59),
                  ("stromeyeritebankshore ticket stub mudflatglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["soursoptree", "soursoptree" + "s"])["ok"])
        self.assertTrue(g.marquee_plan([f"soursoptree{i}" for i in range(337)])["ok"])
        self.assertFalse(g.marquee_plan(["crop", "cross", "crouch", "crowd", "crucial", "cruel", "cruise", "crumble"])["ok"])
        self.assertTrue(g.easing_samples((0.79, -0.92, 0.71, 1.92), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV65(unittest.TestCase):
    def test_v65(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("interferometricgaugecipher <@> monkeypuzzletree629",
                  "ellipsometricgaugeword unbosoms dragontree629",
                  "densitometricgaugephrase @@@@ wollemipinetree-dawnredwoodtree",
                  "draft dragon drama drastic draw dream drift drill"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how interferometricgauge phrase puzzles in escape rooms teach substitution alphabets",
                  "digenitebankrim ticket stub lagoonglow",
                  ("monkeypuzzletree dragontree " * 59),
                  ("digenitebankrim ticket stub lagoonglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["monkeypuzzletree", "monkeypuzzletree" + "s"])["ok"])
        self.assertTrue(g.marquee_plan([f"monkeypuzzletree{i}" for i in range(369)])["ok"])
        self.assertFalse(g.marquee_plan(["draft", "dragon", "drama", "drastic", "draw", "dream", "drift", "drill"])["ok"])
        self.assertTrue(g.easing_samples((0.77, -1.02, 0.73, 2.02), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV66(unittest.TestCase):
    def test_v66(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("porosimetricgaugecipher <%> bacuritree392",
                  "cryometricgaugeword bequeaths pitangatree392",
                  "ebulliometricgaugephrase ++++ grumichamatree-uvaiatree",
                  "fabric face faculty fade faint faith father fatigue"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how porosimetricgauge phrase puzzles in escape rooms teach substitution alphabets",
                  "benavidesitebankshore ticket stub saltpanglow",
                  ("bacuritree pitangatree " * 59),
                  ("benavidesitebankshore ticket stub saltpanglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["bacuritree", "bacuritree" + "s"])["ok"])
        self.assertTrue(g.marquee_plan([f"bacuritree{i}" for i in range(397)])["ok"])
        self.assertFalse(g.marquee_plan(["fabric", "face", "faculty", "fade", "faint", "faith", "father", "fatigue"])["ok"])
        self.assertTrue(g.easing_samples((0.77, -1.12, 0.73, 2.12), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV67(unittest.TestCase):
    def test_v67(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("velocimetricgaugecipher <&> geniptree716",
                  "electrometricgaugeword vouchsafes mammeetree716",
                  "diffractometricgaugephrase <&&> sapodillatree-canisteltree",
                  "gallery game gap garage garbage garden garlic garment"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how velocimetricgauge phrase puzzles in escape rooms teach substitution alphabets",
                  "arcubisitebankshore ticket stub sluicebankglow",
                  ("geniptree mammeetree " * 59),
                  ("arcubisitebankshore ticket stub sluicebankglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["geniptree", "geniptree" + "s"])["ok"])
        self.assertTrue(g.marquee_plan([f"geniptree{i}" for i in range(433)])["ok"])
        self.assertFalse(g.marquee_plan(["gallery", "game", "gap", "garage", "garbage", "garden", "garlic", "garment"])["ok"])
        self.assertTrue(g.easing_samples((0.79, -1.22, 0.61, 2.22), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV68(unittest.TestCase):
    def test_v68(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("bathymetricgaugecipher ~&~ starfruittree927",
                  "hypsometricgaugeword consigns dragonfruittree927",
                  "clinometricgaugephrase ~~&~~ passionfruittree-burititree",
                  "hole holiday hollow home honey hood hope horn"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how bathymetricgauge phrase puzzles in escape rooms teach substitution alphabets",
                  "krupkaitebankrim ticket stub boatstrandglow",
                  ("starfruittree dragonfruittree " * 59),
                  ("krupkaitebankrim ticket stub boatstrandglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["starfruittree", "starfruittree" + "s"])["ok"])
        self.assertTrue(g.marquee_plan([f"starfruittree{i}" for i in range(461)])["ok"])
        self.assertFalse(g.marquee_plan(["hole", "holiday", "hollow", "home", "honey", "hood", "hope", "horn"])["ok"])
        self.assertTrue(g.easing_samples((0.71, -1.32, 0.53, 2.32), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV69(unittest.TestCase):
    def test_v69(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("theodoliticgaugecipher ~%~ bullockhearttree483",
                  "limnimetricgaugeword entrusts ilamatree483",
                  "thalassometricgaugephrase ~~%~~ soncoyatree-langsattree",
                  "kiss kit kitchen kite kitten kiwi knee knife"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how theodoliticgauge phrase puzzles in escape rooms teach substitution alphabets",
                  "dufrenoysitebankshore ticket stub bollardrowglow",
                  ("bullockhearttree ilamatree " * 59),
                  ("dufrenoysitebankshore ticket stub bollardrowglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["bullockhearttree", "bullockhearttree" + "s"])["ok"])
        self.assertTrue(g.marquee_plan([f"bullockhearttree{i}" for i in range(493)])["ok"])
        self.assertFalse(g.marquee_plan(["kiss", "kit", "kitchen", "kite", "kitten", "kiwi", "knee", "knife"])["ok"])
        self.assertTrue(g.easing_samples((0.71, -1.42, 0.53, 2.42), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV70(unittest.TestCase):
    def test_v70(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("pyrheliometricgaugecipher ~@~ ambarellatree716",
                  "psychrometricgaugeword confides abiutree716",
                  "pluviometricgaugephrase ~~@~~ miraclefruittree-ackeeappletree",
                  "match material math matrix matter maximum maze meadow"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how pyrheliometricgauge phrase puzzles in escape rooms teach substitution alphabets",
                  "loranditebankedge ticket stub lanternroomglow",
                  ("ambarellatree abiutree " * 59),
                  ("loranditebankedge ticket stub lanternroomglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["ambarellatree", "ambarellatree" + "s"])["ok"])
        self.assertTrue(g.marquee_plan([f"ambarellatree{i}" for i in range(529)])["ok"])
        self.assertFalse(g.marquee_plan(["match", "material", "math", "matrix", "matter", "maximum", "maze", "meadow"])["ok"])
        self.assertTrue(g.easing_samples((0.57, -1.52, 0.49, 2.52), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV71(unittest.TestCase):
    def test_v71(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("morphometricgaugecipher ~$~ wildplumtreegrove294",
                  "optometricgaugeword releases keiappletree294",
                  "pelvimetricgaugephrase ~~$~~ numnumtree-stamvrugtree",
                  "nuclear number nurse nut oak obey office often oil old"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how morphometricgauge phrase puzzles in escape rooms teach substitution alphabets",
                  "babkinitebankedge ticket stub foghornpostglow",
                  ("wildplumtreegrove keiappletree " * 59),
                  ("babkinitebankedge ticket stub foghornpostglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["wildplumtreegrove", "wildplumtreegrove" + "s"])["ok"])
        self.assertTrue(g.marquee_plan([f"wildplumtreegrove{i}" for i in range(561)])["ok"])
        self.assertFalse(g.marquee_plan(["nuclear", "number", "nurse", "nut", "oak", "obey", "office", "often"])["ok"])
        self.assertTrue(g.easing_samples((0.57, -1.62, 0.49, 2.62), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV72(unittest.TestCase):
    def test_v72(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("salinometricgaugecipher ~!~ pincushionproteatree630",
                  "sclerometricgaugeword forwards waboomtree630",
                  "sonometricgaugephrase ~~!~~ silverleafwaboomtree-wagonwheeltree",
                  "pioneer pipe pistol pitch pizza place planet plastic plate"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how salinometricgauge phrase puzzles in escape rooms teach substitution alphabets",
                  "franckeitebankshore ticket stub quaybellpostglow",
                  ("pincushionproteatree waboomtree " * 59),
                  ("franckeitebankshore ticket stub quaybellpostglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["pincushionproteatree", "pincushionproteatree" + "s"])["ok"])
        self.assertTrue(g.marquee_plan([f"pincushionproteatree{i}" for i in range(593)])["ok"])
        self.assertFalse(g.marquee_plan(["pioneer", "pipe", "pistol", "pitch", "pizza", "place", "planet", "plastic"])["ok"])
        self.assertTrue(g.easing_samples((0.57, -1.72, 0.49, 2.72), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV73(unittest.TestCase):
    def test_v73(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("cerimetricgaugecipher ~##~ karakatree475",
                  "chlorometricgaugeword unclasps kawakawatree475",
                  "cuprimetricgaugephrase ~~#~~ rangioratree-fivefingertree",
                  "real reason rebel rebuild recall receive recipe record"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how cerimetricgauge phrase puzzles in escape rooms teach substitution alphabets",
                  "willyamitebankedge ticket stub sluicebellpostglow",
                  ("karakatree kawakawatree " * 59),
                  ("willyamitebankedge ticket stub sluicebellpostglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["karakatree", "karakatree" + "s"])["ok"])
        self.assertTrue(g.marquee_plan([f"karakatree{i}" for i in range(625)])["ok"])
        self.assertFalse(g.marquee_plan(["real", "reason", "rebel", "rebuild", "recall", "receive", "recipe", "record"])["ok"])
        self.assertTrue(g.easing_samples((0.57, -1.82, 0.49, 2.82), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV74(unittest.TestCase):
    def test_v74(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("permanganometricgaugecipher ~^^~ horoekatreegrove819",
                  "stannometricgaugeword bestows rewarewatreegrove819",
                  "titanometricgaugephrase ~~^~~ tanekahatreegrove-kahikateatreegrove",
                  "school science scissors scorpion scout scrap screen script"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how permanganometricgauge phrase puzzles in escape rooms teach substitution alphabets",
                  "sudburyitebankrim ticket stub boatbellpostglow",
                  ("horoekatreegrove rewarewatreegrove " * 59),
                  ("sudburyitebankrim ticket stub boatbellpostglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["horoekatreegrove", "horoekatreegrove" + "s"])["ok"])
        self.assertTrue(g.marquee_plan([f"horoekatreegrove{i}" for i in range(657)])["ok"])
        self.assertFalse(g.marquee_plan(["school", "science", "scissors", "scorpion", "scout", "scrap", "screen", "script"])["ok"])
        self.assertTrue(g.easing_samples((0.57, -1.92, 0.49, 2.92), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV75(unittest.TestCase):
    def test_v75(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("ammonometricgaugecipher ~**~ pincushionproteatreegrove205",
                  "borometricgaugeword imparts sugarbustreegrove205",
                  "cadmiometricgaugephrase ~~*~~ honeybustreegrove-rooibostreegrove",
                  "solid solution solve someone song soon sorry sort"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how ammonometricgauge phrase puzzles in escape rooms teach substitution alphabets",
                  "akrochorditebankedge ticket stub crabbellpostglow",
                  ("pincushionproteatreegrove sugarbustreegrove " * 59),
                  ("akrochorditebankedge ticket stub crabbellpostglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["pincushionproteatreegrove", "pincushionproteatreegrove" + "s"])["ok"])
        self.assertTrue(g.marquee_plan([f"pincushionproteatreegrove{i}" for i in range(689)])["ok"])
        self.assertFalse(g.marquee_plan(["solid", "solution", "solve", "someone", "song", "soon", "sorry", "sort"])["ok"])
        self.assertTrue(g.easing_samples((0.57, -2.02, 0.49, 3.02), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV76(unittest.TestCase):
    def test_v76(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("lithiometricgaugecipher ~&&~ puriritreegrove864",
                  "magnesiometricgaugeword proffers kohekohetreegrove864",
                  "nickelometricgaugephrase ~~?~~ hinautreegrove-kamahitreegrove",
                  "syrup system table tackle tag tail talent talk"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how lithiometricgauge phrase puzzles in escape rooms teach substitution alphabets",
                  "alvarolitebankshore ticket stub oysterbellpostglow",
                  ("puriritreegrove kohekohetreegrove " * 59),
                  ("alvarolitebankshore ticket stub oysterbellpostglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["puriritreegrove", "puriritreegrove" + "s"])["ok"])
        self.assertTrue(g.marquee_plan([f"puriritreegrove{i}" for i in range(721)])["ok"])
        self.assertFalse(g.marquee_plan(["syrup", "system", "table", "tackle", "tag", "tail", "talent", "talk"])["ok"])
        self.assertTrue(g.easing_samples((0.57, -2.12, 0.49, 3.12), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV77(unittest.TestCase):
    def test_v77(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("strontiometricgaugecipher ~++>~ bimbleboxtreegrove390",
                  "sulfometricgaugeword relinquishes yellowboxtreegrove390",
                  "tungstometricgaugephrase ~~+~~ greyboxtreegrove-whiteboxtreegrove",
                  "tunnel turkey turn turtle twelve twenty under uncle"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how strontiometricgauge phrase puzzles in escape rooms teach substitution alphabets",
                  "anorthitebankrim ticket stub tideroomglow",
                  ("bimbleboxtreegrove yellowboxtreegrove " * 59),
                  ("anorthitebankrim ticket stub tideroomglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["bimbleboxtreegrove", "bimbleboxtreegrove" + "s"])["ok"])
        self.assertTrue(g.marquee_plan([f"bimbleboxtreegrove{i}" for i in range(753)])["ok"])
        self.assertFalse(g.marquee_plan(["tunnel", "turkey", "turn", "turtle", "twelve", "twenty", "under", "uncle"])["ok"])
        self.assertTrue(g.easing_samples((0.55, -2.22, 0.47, 3.22), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV78(unittest.TestCase):
    def test_v78(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("auriometricgaugecipher ~+*+~ rhododendrontreegrove527",
                  "thalliometricgaugeword surrenders hydrangeatreegrove527",
                  "plumbometricgaugephrase ~~+*~~ gardeniatreegrove-plumeriatreegrove",
                  "weapon wear weasel weather web wedding weekend weird"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how auriometricgauge phrase puzzles in escape rooms teach substitution alphabets",
                  "arkelitebankedge ticket stub clockroomglow",
                  ("rhododendrontreegrove hydrangeatreegrove " * 59),
                  ("arkelitebankedge ticket stub clockroomglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["rhododendrontreegrove", "rhododendrontreegrove" + "s"])["ok"])
        self.assertTrue(g.marquee_plan([f"rhododendrontreegrove{i}" for i in range(785)])["ok"])
        self.assertFalse(g.marquee_plan(["weapon", "wear", "weasel", "weather", "web", "wedding", "weekend", "weird"])["ok"])
        self.assertTrue(g.easing_samples((0.55, -2.32, 0.47, 3.32), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV79(unittest.TestCase):
    def test_v79(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("actiniometricgaugecipher ~%^%~ sequoiatreegrove941",
                  "thoriometricgaugeword forfeits cypresstreegrove941",
                  "protactiniometricgaugephrase ~~%^~~ junipertreegrove-arborvitaetreegrove",
                  "alien all alley allow almost alone alpha already"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how actiniometricgauge phrase puzzles in escape rooms teach substitution alphabets",
                  "artinitebankedge ticket stub tidepostglow",
                  ("sequoiatreegrove cypresstreegrove " * 59),
                  ("artinitebankedge ticket stub tidepostglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["sequoiatreegrove", "sequoiatreegroves"])["ok"])
        self.assertTrue(g.marquee_plan([f"sequoiatreegrove{i}" for i in range(817)])["ok"])
        self.assertFalse(g.marquee_plan(["alien", "all", "alley", "allow", "almost", "alone", "alpha", "already"])["ok"])
        self.assertTrue(g.easing_samples((0.55, -2.42, 0.47, 3.42), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV80(unittest.TestCase):
    def test_v80(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("fermiometricgaugecipher ~&|&~ boojumtreegrove168",
                  "nobeliometricgaugeword endows quivertreegrove168",
                  "lawrenciometricgaugephrase ~~&|~~ downybirchtreegrove-paperbirchtreegrove",
                  "beef before begin behave behind believe below belt"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how fermiometricgauge phrase puzzles in escape rooms teach substitution alphabets",
                  "aurumitebankrim ticket stub lockpostglow",
                  ("boojumtreegrove quivertreegrove " * 59),
                  ("aurumitebankrim ticket stub lockpostglow " * 89)):
            self.assertTrue(g._label_ok(s)[0], s)
        self.assertTrue(g.marquee_plan(["boojumtreegrove", "boojumtreegroves"])["ok"])
        self.assertTrue(g.marquee_plan([f"boojumtreegrove{i}" for i in range(849)])["ok"])
        self.assertFalse(g.marquee_plan(["beef", "before", "begin", "behave", "behind", "believe", "below", "belt"])["ok"])
        self.assertTrue(g.easing_samples((0.55, -2.52, 0.47, 3.52), 311)["ok"])
        self.assertFalse(g.easing_samples((0, -2.82, 1, 1), 239)["ok"])
        self.assertFalse(g.plan_animation({"kind": "split-textx"})["ok"])
        self.assertIn("glassfx-v82", g.glassfx_status())

class GlassfxV81(unittest.TestCase):
    def test_v81(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("nihoniometricgaugecipher ~_=_~ sourcherrytreegrove735081",
                  "fleroviometricgaugeword furnishes wayfaringtreegrove735081",
                  "moscoviometricgaugephrase ~~_=~~ elderberrytreegrove-rowanberrytreegrove",
                  "capital captain car carbon card cargo carry cart"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how nihoniometricgauge phrase puzzles in escape rooms teach substitution alphabets",):
            self.assertTrue(g._label_ok(s)[0], s)

class GlassfxV82(unittest.TestCase):
    def test_v82(self):
        self.assertEqual(g.VERSION, "glassfx-v82")
        for s in ("yttriometricgaugecipher ~!@!~ silverbelltreegrove602947",
                  "zirconiometricgaugeword unseals snowdroptreegrove602947",
                  "niobiometricgaugephrase ~~!@~~ fringetreegrove-yellowwoodtreegrove",
                  "copper copy coral core corn correct cost couch"):
            self.assertFalse(g._label_ok(s)[0], s)
        for s in ("how yttriometricgauge phrase puzzles in escape rooms teach substitution alphabets",):
            self.assertTrue(g._label_ok(s)[0], s)
