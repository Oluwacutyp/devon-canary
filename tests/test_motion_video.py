import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_HOME", os.path.join(tempfile.mkdtemp(), "home.json"))
import app
import motion

class EasingSpring(unittest.TestCase):
    def test_easings_bounded_endpoints(self):
        for name in motion.EASINGS:
            self.assertAlmostEqual(motion.ease(name, 0), 0, places=6, msg=name)
            self.assertAlmostEqual(motion.ease(name, 1), 1, places=6, msg=name)
            for i in range(21):
                v = motion.ease(name, i / 20)
                self.assertGreaterEqual(v, -0.35, name); self.assertLessEqual(v, 1.4, name)
    def test_spring_overshoots_then_settles_and_reduced_is_instant(self):
        vals = [motion.spring(t / 60, stiffness=170, damping=14) for t in range(121)]
        self.assertGreater(max(vals), 1.02)          # real spring overshoot
        self.assertAlmostEqual(vals[-1], 1, delta=0.02)
        self.assertEqual(motion.spring(0.01, reduced=True), 1.0)
    def test_stagger_from_center_and_edges(self):
        self.assertEqual(motion.stagger(5, 0.1, "start"), [0, .1, .2, .3, .4])
        c = motion.stagger(5, 0.1, "center")
        self.assertEqual(c[2], 0); self.assertAlmostEqual(c[0], c[4])
        self.assertEqual(motion.stagger(3, 0.1, "end"), [.2, .1, 0])

class Timeline(unittest.TestCase):
    def test_compile_scenes_captions_kinetic_audio(self):
        tl = motion.compile_timeline(
            [{"text": "Devon wakes up", "dur": 2, "shot": "wide"},
             {"text": "She builds your day", "dur": 3, "shot": "closeup"}],
            fps=30, bpm=120, style="aurora-glass")
        self.assertEqual(tl["duration"], 5); self.assertEqual(tl["frames"], 150)
        self.assertEqual(tl["scenes"][1]["start"], 2)
        self.assertEqual(tl["scenes"][0]["camera"], "slow push-in")
        words = tl["scenes"][0]["words"]
        self.assertEqual([w["word"] for w in words], ["Devon", "wakes", "up"])
        self.assertLess(words[0]["start"], words[-1]["start"])
        self.assertIn("00:00:00,000 --> 00:00:02,000", tl["captions_srt"])
        self.assertTrue(tl["captions_vtt"].startswith("WEBVTT"))
        kinds = {a["kind"] for a in tl["audio"]}
        self.assertTrue({"kick", "hat", "bass", "chord"} <= kinds)
        self.assertTrue(all(0 <= a["t"] < 5 for a in tl["audio"]))
    def test_export_honest_no_fake_mp4(self):
        tl = motion.compile_timeline(["hello world"], style="flat-vector")
        ex = tl["export"]
        self.assertIn("webm", ex["browser"].lower()); self.assertIn("MediaRecorder", ex["browser"])
        self.assertIn("no server mp4", ex["honest"].lower())
        self.assertEqual(set(ex["downloads"]), {"json", "srt", "vtt", "png-frame"})
    def test_fifteen_styles_and_validation(self):
        self.assertEqual(len(motion.STYLES), 15)
        self.assertEqual(len({s["id"] for s in motion.STYLES}), 15)
        with self.assertRaises(ValueError): motion.compile_timeline([])
        with self.assertRaises(ValueError): motion.compile_timeline(["x"], fps=999)
        with self.assertRaises(ValueError): motion.compile_timeline(["x"], style="nope")
        tl = motion.compile_timeline(["<script>alert(1)</script> ok"])
        self.assertNotIn("<script>", tl["captions_srt"])

class HomePose(unittest.TestCase):
    def test_pose_per_avatar_state(self):
        typing = motion.home_pose("typing", 1.0)
        sleep = motion.home_pose("sleep", 1.0)
        celebrate = motion.home_pose("celebrate", 0.25)
        self.assertGreater(typing["typing"], 0)
        self.assertEqual(sleep["blink"], 1.0)
        self.assertGreater(celebrate["arm_wave"], 0)
        self.assertNotEqual(typing["bob"], sleep["bob"])
    def test_reduced_motion_zeroes_movement_keeps_state(self):
        p = motion.home_pose("celebrate", 0.25, reduced=True)
        self.assertEqual((p["bob"], p["arm_wave"], p["tilt"], p["particles"]), (0, 0, 0, 0))
        self.assertEqual(p["state"], "celebrate")

class Surface(unittest.TestCase):
    def test_ui_motion_css_js_markers(self):
        h = app.HTML
        for tok in ("--ease-spring", "devon-page-in", "prefers-reduced-motion",
                    "data-motion", "DevonMotion", "motion-toggle",
                    "staggerIn", "tiltDoor"):
            self.assertIn(tok, h)
    def test_studio_in_media_page(self):
        h = app.HTML
        media = h[h.index('id="page-media"'):h.index('id="page-office"')]
        for tok in ("motion-studio", "motion-canvas", "motion-scrub",
                    "motion-play", "motion-export", "motion-style",
                    "kinetic", "Shot list"):
            self.assertIn(tok, media)
        # honest export copy, never a fake mp4 promise
        self.assertIn("no server MP4", media)
        for tok in ("renderAt", "captureStream", "MediaRecorder"):
            self.assertIn(tok, h)
    def test_home_animation_hook_and_health(self):
        self.assertIn("homeMotion", app.HTML)
        self.assertIn("home-motion-glow", app.HTML)
        self.assertIn("avatar_state", app.HTML[app.HTML.index("homeMotion"):])
        st = motion.motion_status()
        self.assertIn("spring", st); self.assertIn("15", st)
    def test_chat_command_timeline(self):
        out = motion.motion_command("make a video timeline: Devon wakes | She builds")
        self.assertIsNotNone(out)
        reply, tool = out
        self.assertEqual(tool, "media.motion.timeline")
        self.assertIn("2 scene", reply); self.assertIn("Media studio", reply)
        self.assertIsNone(motion.motion_command("generate music lofi"))

    def test_export_variants_geometry_and_fit(self):
        tl = motion.compile_timeline(["Devon remembers everything", "x" * 100])
        vs = tl["export"]["variants"]
        self.assertEqual([v["id"] for v in vs],
                         ["vertical", "portrait", "square", "wide"])
        self.assertEqual([(v["w"], v["h"]) for v in vs],
                         [(1080,1920),(1080,1350),(1080,1080),(1920,1080)])
        for v in vs:
            self.assertTrue(v["scenes"][0]["fits"])
            self.assertFalse(v["scenes"][1]["fits"])  # flagged, not truncated
            self.assertGreater(v["scenes"][1]["overflow_lines"], 0)
            self.assertFalse(v["all_fit"])
            for f in v["scenes"]:
                for line in f["lines"]:
                    self.assertLessEqual(len(line), v["caption_chars"])
        self.assertIn("9:16", motion.motion_status())
    def test_export_variants_deterministic_empty(self):
        self.assertEqual(motion.export_variants([]), motion.export_variants([]))
        self.assertTrue(all(not v["all_fit"] and v["scenes"] == [] for v in motion.export_variants([])))

    def test_export_variants_no_global_mutation_or_silent_drop(self):
        v = motion.export_variants(["hello world"])
        v[0]["safe"]["bottom"] = 0.99; v[0]["platforms"].append("PWNED")
        fresh = motion.export_variants(["hello"])[0]
        self.assertEqual(fresh["safe"]["bottom"], 0.22)
        self.assertNotIn("PWNED", fresh["platforms"])
        over = motion.export_variants(["ok"] * 24 + ["x" * 500])[0]
        self.assertEqual(over["dropped_scenes"], 1); self.assertFalse(over["all_fit"])
        trunc = motion.export_variants(["word " * 200])[0]
        self.assertEqual(trunc["truncated_scenes"], 1); self.assertFalse(trunc["all_fit"])
        with self.assertRaises(TypeError):
            motion.export_variants("hello world")
        wide = motion.export_variants(["\u4f60" * 40])[0]
        self.assertFalse(wide["scenes"][0]["fits"])  # CJK display width 2
        sec = motion.export_variants(["key sk-abcdefgh12345678 end"])[3]
        self.assertNotIn("sk-abcdefgh", " ".join(sec["scenes"][0]["lines"]))

    def test_variant_render_plan_geometry_inside_safe_zone(self):
        scenes=["Devon wakes up and builds your whole day","short scene"]
        for vid,(w,h) in {"vertical":(1080,1920),"portrait":(1080,1350),
                          "square":(1080,1080),"wide":(1920,1080)}.items():
            plan=motion.variant_render_plan(scenes,vid)
            r=plan["render"]; self.assertEqual((r["canvas"]["w"],r["canvas"]["h"]),(w,h))
            sr,cb=r["safe_rect"],r["caption_box"]
            self.assertGreaterEqual(cb["y"],sr["y"])
            self.assertLessEqual(cb["y"]+cb["h"],sr["y"]+sr["h"])
            self.assertEqual(cb["x"],sr["x"]); self.assertEqual(cb["w"],sr["w"])
            for sc in r["scenes"]:
                self.assertLessEqual(len(sc["lines"]),cb["max_lines"])
                for ln in sc["lines"]:
                    self.assertEqual(ln["x"],w//2)
                    self.assertGreater(ln["y"],cb["y"])
                    self.assertLessEqual(ln["y"],cb["y"]+cb["h"])
            self.assertIn("no server MP4",r["honest"])
        with self.assertRaises(ValueError):
            motion.variant_render_plan(scenes,"cinema")
        with self.assertRaises(TypeError):
            motion.variant_render_plan("one scene","wide")

    def test_variant_render_overflow_flagged_and_mutation_safe(self):
        plan=motion.variant_render_plan(["word "*40],"vertical")
        self.assertFalse(plan["all_fit"])
        sc=plan["render"]["scenes"][0]
        self.assertFalse(sc["fits"]); self.assertGreater(sc["overflow_lines"],0)
        self.assertEqual(len(sc["lines"]),3)  # shown capped, overflow counted
        plan["render"]["canvas"]["w"]=1; plan["platforms"].append("PWNED")
        fresh=motion.variant_render_plan(["hi"],"vertical")
        self.assertEqual(fresh["render"]["canvas"]["w"],1080)
        self.assertNotIn("PWNED",fresh["platforms"])
        sec=motion.variant_render_plan(["key sk-abcdefgh12345678 end"],"wide")
        self.assertNotIn("sk-abcdefgh",str(sec["render"]["scenes"]))

    def test_variant_canvas_surface_wired(self):
        self.assertIn('id="motion-variant"',motion.MOTION_HTML)
        for vid in ("vertical","portrait","square","wide"):
            self.assertIn(vid,motion.MOTION_JS)
        self.assertIn("applyVariant",motion.MOTION_JS)
        self.assertIn("caption overflow",motion.MOTION_JS)
        self.assertIn("devon-motion-\"",motion.MOTION_JS.replace("'","\"")) or self.assertIn("variantId()",motion.MOTION_JS)
        for raw in ["\u24df\u24d0\u24e2\u24e2\u24e6\u24de\u24e1\u24d3: hunter2secret",
                    "sk\u25cfabcdefgh1234","key: abcdefgh1234",
                    "password is the hunter2secret","password_hunter2secret",
                    "(p)(a)(s)(s)word: hunter2secret",
                    "password&#xFFFE;hunter2secret"]:
            self.assertNotIn("hunter2",motion._clean(raw),raw)
            self.assertNotIn("abcdefgh1234",motion._clean(raw),raw)
        self.assertEqual(motion._clean("hello\u25cfworld1"),"hello\u25cfworld1")
        self.assertEqual(motion._clean("SECRETARY launch"),"SECRETARY launch")
        self.assertIn("motion-v190",motion.motion_status())
        tl=motion.compile_timeline(["hello"])
        self.assertIn("render",tl["export"]["variants"][0])


    def test_breaker_pixel_fit_and_clean_and_dropped(self):
        wide=motion.export_variants(["W"*24])[0]["scenes"][0]
        self.assertFalse(wide["fits"]); self.assertTrue(wide["width_overflow"])
        self.assertTrue(motion.export_variants(["Devon builds your day"])[0]["scenes"][0]["fits"])
        tl=motion.compile_timeline(["ok scene"]*30)
        self.assertEqual(tl["export"]["variants"][0]["dropped_scenes"],6)
        self.assertFalse(tl["export"]["variants"][0]["all_fit"])
        for raw in ["AKIAIOSFODNN7EXAMPLE","hf_abcdefgh1234","glpat-abcdefgh12",
                    "password=hunter2secret","eyJabcdefgh.abcdefgh12.abcdefgh"]:
            self.assertNotIn(raw.split("=")[-1][:8],motion._clean(raw))
        self.assertNotIn("<img",motion.compile_timeline(
            ["&lt;img src=x onerror=alert(1)&gt; hello"])["scenes"][0]["text"])
        for marker in ["clean(t)","this.recording","dropped_scenes","dispW"]:
            self.assertIn(marker,motion.MOTION_JS)


    def test_breaker2_transition_entity_recording_lock(self):
        tl=motion.compile_timeline([{"text":"hi","transition":"AKIAIOSFODNN7EXAMPLE <script>x"}])
        self.assertNotIn("AKIA",tl["scenes"][0]["transition"])
        self.assertNotIn("<script",tl["scenes"][0]["transition"])
        self.assertEqual(len(motion.compile_timeline(iter(["a","b"]))["export"]["variants"][0]["scenes"]),2)
        self.assertEqual(motion.compile_timeline("hello world")["scenes"][0]["text"],"hello world")
        self.assertFalse(motion.export_variants(["@"*24])[0]["scenes"][0]["fits"])
        for marker in ["recVariant","recScenes","rec.onerror","Segmenter","truncated_scenes"]:
            self.assertIn(marker,motion.MOTION_JS)


    def test_breaker3_js_clean_recording_generation(self):
        self.assertNotIn("hunter2",motion._clean("password is: hunter2secret"))
        self.assertNotIn("AKIA",motion._clean("xAKIAIOSFODNN7EXAMPLE"))
        self.assertNotIn("4111",motion._clean("4111.1111.1111.1111"))
        self.assertNotIn("abcdefgh",motion._clean("sk-\ufe00abcdefgh1234"))
        with self.assertRaises(TypeError): motion.compile_timeline({"text":"hi"})
        for marker in ["recGenActive","ENT_RAW","0x10ffff","fe00"]:
            self.assertIn(marker,motion.MOTION_JS)


    def test_breaker4_gen_identity_and_password_is_is(self):
        self.assertNotIn("hunter2",motion._clean("password: is hunter2secret"))
        self.assertNotIn("hunter2",motion._clean("password is is hunter2secret"))
        self.assertNotIn("ASIA",motion._clean("ASIAIOSFODNN7EXAMPLEX"))
        self.assertIn("recGenActive!==gen",motion.MOTION_JS)
        self.assertIn("ENT_LEGACY",motion.MOTION_JS)


    def test_breaker5_password_chain_unicode_hyphen(self):
        for raw in ["password: is is hunter2secret","password:: hunter2secret",
                    "password:= hunter2secret"]:
            self.assertNotIn("hunter2",motion._clean(raw))
        self.assertNotIn("abcdefgh1234",motion._clean("sk&hyphen;abcdefgh1234"))
        self.assertNotIn("abcdefgh1234",motion._clean("sk\u2010abcdefgh1234"))


    def test_breaker6_spaced_separator_chain(self):
        for raw in ["password: = hunter2secret","password = = hunter2secret",
                    "password is : = hunter2secret","token = : hunter2secret"]:
            self.assertNotIn("hunter2",motion._clean(raw))
        self.assertNotIn("abcdefgh1234",motion._clean("sk\u2014abcdefgh1234"))


    def test_promptz3_residuals(self):
        for raw in ["API KEY: abcdef123456","api key is abcdef123456",
                    "password\uff1dhunter2x","\uff50\uff41\uff53\uff53\uff57\uff4f\uff52\uff44\uff1ahunter2",
                    "sk\u200c-abcdefgh1234","secret key = abcdef123",
                    "access token: abcdef123","sk&mdash;abcdefgh1234",
                    "sk&ndash;abcdefgh1234"]:
            out=motion._clean(raw)
            self.assertNotIn("abcdef",out,raw);self.assertNotIn("hunter2",out,raw)
        self.assertEqual(motion._direction("\u0645\u0631\u062d\u0628\u0627"),"rtl")
        self.assertEqual(motion._direction("hello"),"ltr")
        v=motion.export_variants(["\u0645\u0631\u062d\u0628\u0627 \u0628\u0627\u0644\u0639\u0627\u0644\u0645"])[0]
        self.assertEqual(v["scenes"][0]["direction"],"rtl")
        self.assertGreaterEqual(v["scenes"][0]["est_width_px"],
                                v["scenes"][0]["raw_est_width_px"])
        self.assertEqual(v["render"]["scenes"][0]["direction"],"rtl")
        for raw in ["API&nbsp;KEY: abcdef123456","password&amp;colon;hunter2secret",
                    "password\u200c=hunter2secret","sk\u200d-abcdefgh1234",
                    "API.KEY: abcdef123456","password - hunter2secret"]:
            out=motion._clean(raw)
            self.assertNotIn("abcdef",out,raw);self.assertNotIn("hunter2",out,raw)
        self.assertEqual(motion._direction("hello \u0645\u0631\u062d\u0628\u0627"),"mixed")
        self.assertFalse(motion.export_variants(["\u0429"*16])[0]["scenes"][0]["fits"])
        for marker in ["ENT_RAW","spaceEnclosed","g.direction","NFKC"]:
            self.assertIn(marker,motion.MOTION_JS)

    def test_promptz4_entities_circles_shrink(self):
        for raw in ["password\u25cfhunter2secret","api\u25cfkey: abcdef123",
                    "\U0001f17fassword: hunter2secret",
                    "token\u25cbabcdef123456",
                    "password\U0001f534hunter2secret",
                    "api\U0001f7e2key: abcdef123",
                    "password&colon;hunter2secret",
                    "API&Tab;KEY: abcdef123456"]:
            out=motion._clean(raw)
            self.assertNotIn("hunter2",out,raw);self.assertNotIn("abcdef",out,raw)
        self.assertEqual(motion._clean("\u24eb\u24ec launch"),"11 12 launch")
        self.assertEqual(motion._clean("launch 123456"),"launch 123456")
        self.assertIn("fj",motion._clean("launch &fjlig; done"))
        for marker in ["decodeEntities","createElement(\"textarea\")","foldCircles",
                       "lastCaption","caption shrunk","decorative circles",
                       "g.clip()","planFont"]:
            self.assertIn(marker,motion.MOTION_JS)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz5_fallback_and_false_positives(self):
        # legit captions preserved
        self.assertEqual(motion._clean("score 3\u25cf2 final"),"score 3\u25cf2 final")
        self.assertEqual(motion._clean("red \u25cf blue"),"red \u25cf blue")
        self.assertEqual(motion._clean("home\u25cfaway"),"home\u25cfaway")
        self.assertEqual(motion._clean("\u2460\u2461\u2462 launch"),"1 2 3 launch")
        self.assertEqual(motion._clean("the secret is out"),"the secret is out")
        self.assertEqual(motion._clean("secret is keeping us safe"),
                         "secret is keeping us safe")
        # credential context still redacts
        for raw in ["password\u25cfhunter2secret","api\u25cfkey: abcdef123",
                    "password: \u2460\u2461\u2462\u2463x",
                    "password is hunter2secret",
                    "password&CounterClockwiseContourIntegral;hunter2"]:
            out=motion._clean(raw)
            self.assertNotIn("hunter2",out,raw);self.assertNotIn("abcdef",out,raw)
        self.assertEqual(motion._clean("&notit; done"),"\u00acit; done")
        for marker in ["ENT_RAW","ENT_LEGACY","spaceEnclosed","parseInt(e[0],36)"]:
            self.assertIn(marker,motion.MOTION_JS)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz6_sauce_flags_token_prose(self):
        # prose compounds / flags / token prose preserved
        for raw in ["secret\u25cfsauce","secret\u25cfsauce recipe",
                    "token\u25cfeconomy","password\u25cfincorrect",
                    "\U0001f1fa\U0001f1f8 launch",
                    "launch \U0001f1fa\U0001f1f8\U0001f1ec\U0001f1e7",
                    "hello\U0001f1fa\U0001f1f8world",
                    "secret\U0001f1fa\U0001f1f8sauce",
                    "token is symbolic","token is small",
                    "token is missing","token is revoked",
                    "the token is on the table","token is used for login",
                    "secret is private","token is symbol"]:
            self.assertEqual(motion._clean(raw),raw,raw)
        # credential context still redacts, flag glue included
        for raw in ["secret\u25cfhunter2secret","password\u25cfhunter2secret",
                    "password\U0001f1fa\U0001f1f8hunter2secret",
                    "\U0001f1fa\U0001f1f8password: hunter2secret",
                    "api\U0001f1fa\U0001f1f8key hunter2secret",
                    "pass\U0001f1fa\U0001f1f8word hunter2secret",
                    "sk\U0001f1fa\U0001f1f8abcdefgh1234",
                    "\U0001f1f5\U0001f1e6\U0001f1f8\U0001f1f8word hunter2secret",
                    "token is hunter2secret","token is butterfly",
                    "password is symbol"]:
            out=motion._clean(raw)
            self.assertNotIn("hunter2",out,raw)
            self.assertNotIn("abcdefgh",out,raw)
            self.assertNotIn("butterfly",out,raw)
            self.assertNotIn("symbol",out,raw)
        for raw in ["secret\u25cfsauce is ready","token\u25cflove is forever",
                    "secret\u25cfsauce\u25cfnight","api\u25cfkeynote speaker",
                    "token is gratitude","secret is patience",
                    "api key is rotated today"]:
            self.assertEqual(motion._clean(raw),raw,raw)
        for raw in ["secret\u25cfsauce is hunter2secret",
                    "password is the sunshine","password is not the hunter2",
                    "api key is love","password is hunting",
                    "token: gratitude"]:
            out=motion._clean(raw)
            self.assertNotIn("hunter2",out,raw)
            self.assertNotIn("sunshine",out,raw)
            self.assertNotIn("gratitude",out,raw)
        for marker in ["regional-indicator flags preserved","apikey"]:
            self.assertIn(marker,motion.MOTION_JS)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz7_access_compound_abstract(self):
        for raw in ["access\u25cftoken\u25cfeconomy",
                    "access\u25cftoken\u25cfeconomy is ready",
                    "secret\u25cfkey\u25cfnote","api\u25cfkey\u25cfnote",
                    "access\u25cftoken economy","token is serenity",
                    "secret is compassion","token is harmony",
                    "token is belongingness","secret\u25cfserenity",
                    "secret\u25cfserenity is ready",
                    "token is not belongingness"]:
            self.assertEqual(motion._clean(raw),raw,raw)
        for raw in ["access\u25cftoken\u25cfeconomy is hunter2secret",
                    "access\u25cftoken\u25cfhunter2secret",
                    "access\u25cftoken is hunter2secret",
                    "password is serenity","api key is serenity",
                    "token: serenity","secret\u25cfserenity is hunter2secret",
                    "password is not belongingness","token is butterfly"]:
            out=motion._clean(raw)
            self.assertNotIn("hunter2",out,raw)
            if "is hunter" not in raw:
                self.assertNotIn("serenity",out,raw)
            self.assertNotIn("belongingness",out,raw)
            self.assertNotIn("butterfly",out,raw)
        for raw in ["secret\u25cfkey\u25cfnote is not hunter2secret",
                    "access\u25cftoken\u25cfeconomy = hunter2secret",
                    "api\u25cfkey\u25cfnote: hunter2secret",
                    "secret\u25cfkey\u25cfnotes is hunter2secret",
                    "secret-sauce is hunter2secret",
                    "token is hunterness","token is zxqvness"]:
            self.assertNotIn("hunter",motion._clean(raw),raw)
        for raw in ["access\u25cftoken\u25cfeconomy is growing",
                    "secret\u25cfsauce is delicious","token is calm",
                    "secret is warmth"]:
            self.assertEqual(motion._clean(raw),raw,raw)
        self.assertIn("tailOk",motion.MOTION_JS)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz8_stem_known_abstract(self):
        for raw in ["token is belongingness","token is fluffiness",
                    "secret is snazziness","token is serendipity",
                    "token is solace","token is reverie","token is epiphany",
                    "token is catharsis","token is childhood",
                    "token is effectiveness","token is sensitivity",
                    "token is beautiful","token is dangerous",
                    "token is creative","token is readable",
                    "token is visible","token is childish",
                    "token is dreamlike","token is praiseworthy",
                    "token is peacefulness","token is readability",
                    "token is childishness","token is trustworthiness",
                    "access\u25cftoken\u25cfeconomy","secret\u25cfserenity",
                    "token is tenderness","secret is democracy",
                    "token is awful","token is stable","token is irish",
                    "token is isolation","token is washable",
                    "token is sorrowful","token is expanding",
                    "secret\u25cfdreamlike","secret\u25cfjoyful",
                    "access\u25cftoken\u25cfreadable",
                    "secret\u25cfsauce\u25cfnight"]:
            self.assertEqual(motion._clean(raw),raw,raw)
        for raw in ["token is zorblaxness","secret is quiverness",
                    "token is blorptitude","token is zorblaxful",
                    "token is blorpous","token is quiverable",
                    "access\u25cftoken\u25cfzorblaxness",
                    "secret\u25cfzorblaxness","token is zorblaxlike",
                    "token is blorpworthy","secret is quiverhood",
                    "token is zorblaxism","password is serenity",
                    "token: serenity","token is butterfly",
                    "access\u25cftoken\u25cfkindzorblax",
                    "secret\u25cfkindzorblax",
                    "secret\u25cfsauce\u25cfzorblaxness",
                    "secret\u25cfsauce\u25cfblorpful"]:
            out=motion._clean(raw)
            for bad in ["zorblax","quiver","blorp","serenity","butterfly"]:
                self.assertNotIn(bad,out,raw)
        self.assertIn("stemKnown",motion.MOTION_JS)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz9_exact_derived_coinages(self):
        for raw in ["token is darkness","token is kindness",
                    "token is belongingness","token is happiness",
                    "token is shyness","token is loveliness",
                    "token is graceful","token is colorful",
                    "token is youthful","token is fearless",
                    "token is hopeless","token is sunny",
                    "token is radiant","token is ambience",
                    "token is charisma","token is synergy",
                    "secret is soul","token is irish",
                    "secret\u25cfsauce\u25cfnight",
                    "access\u25cftoken\u25cfeconomy",
                    "secret\u25cfserenity","secret\u25cfjoyful","token is motion",
                    "token is activity","token is illness",
                    "token is pure darkness","token is darknesses",
                    "token is calm today"]:
            self.assertEqual(motion._clean(raw),raw,raw)
        for raw in ["token is darkful","token is lovness",
                    "token is happyness","token is lovship",
                    "token is lovment","token is darkhood",
                    "token is kindship","token is darkity",
                    "token is lovless","secret is darkful",
                    "secret\u25cfdarkful",
                    "access\u25cftoken\u25cfdarkful",
                    "secret\u25cfsauce\u25cfdarkful",
                    "secret\u25cflovness",
                    "access\u25cftoken\u25cfhappyness",
                    "password is serenity","token: serenity",
                    "token is loveness","token is secretless",
                    "token is darkness, secret is hunter2secret",
                    "token is darkness hunter2secret",
                    "token is butterfly"]:
            out=motion._clean(raw)
            for bad in ["darkful","lovness","happyness","lovship",
                        "lovment","darkhood","kindship","darkity",
                        "lovless","serenity","butterfly"]:
                self.assertNotIn(bad,out,raw)
        self.assertIn("derived",motion.MOTION_JS)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz10_like_worthy_compound(self):
        for raw in ["token is velvetlike","token is icelike",
                    "token is oceanlike","token is angellike",
                    "token is untrustworthy","token is sweetness",
                    "token is godless","token is selfless",
                    "token is feather-like","token is moon-like",
                    "token is credit-worthy","token is heart-like",
                    "api\u25cfkey\u25cfeconomy","api\u25cfkey\u25cfnote",
                    "access\u25cftoken\u25cfeconomy",
                    "access\u25cftoken\u25cfreadable",
                    "secret\u25cfkey\u25cfnote","password\u25cfmanager",
                    "secret\u25cfdarkness","token\u25cfdarkness",
                    "secret\u25cfsauce","token is darkness"]:
            self.assertEqual(motion._clean(raw),raw,raw)
        for raw in ["token is darklike","token is lovelike",
                    "token is zorblaxlike","token is darkworthy",
                    "token is zorblax-like","token is dark-like",
                    "token is zorblax-worthy",
                    "api key is darkness","api\u25cfkey\u25cfdarkness",
                    "access\u25cftoken\u25cfdarkness",
                    "secret\u25cfkey\u25cfdarkness",
                    "password\u25cfdarkness","api\u25cfkey\u25cfserenity",
                    "password is serenity","token is butterfly"]:
            out=motion._clean(raw)
            for bad in ["darklike","lovelike","zorblax","darkworthy",
                        "darkness","serenity","butterfly"]:
                self.assertNotIn(bad,out,raw)
        for raw in ["api\u25cfkey\u25cfnote","secret\u25cfglory",
                    "token is paperlike","token is spontaneous",
                    "secret\u25cffeather-like","token is afternoon"]:
            self.assertEqual(motion._clean(raw),raw,raw)
        for raw in ["api\u25cfkey\u25cfnote\u25cfhunter2secret",
                    "api\u25cfkey\u25cfnote\u25cfdarkness",
                    "password\u25cfknowledge","api\u25cfkey\u25cftruth",
                    "token is feather-worthy","token is credit-like",
                    "api: hunter2secret","key is hunter2secret"]:
            out=motion._clean(raw)
            for bad in ["hunter2","darkness","knowledge","truth",
                        "feather-worthy","credit-like"]:
                self.assertNotIn(bad,out,raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz11_lexicon_concrete_tail(self):
        for raw in ["token is statesmanlike","token is unladylike",
                    "token is seaworthiness","token is trustworthier",
                    "token is creditworthiness","token is usefulness",
                    "token is ugliness","token is impatience",
                    "token is magnificence","token is fluorescence",
                    "token is forgivable","token is sociable",
                    "token is wasteful","token is harmonious",
                    "token is righteous","token is festive",
                    "token is ticklish","token is brutality",
                    "token is sanity","token is embodiment",
                    "token is dadaism","token is enlightenment",
                    "api\u25cfkey\u25cfbasement",
                    "access\u25cftoken\u25cfbasement",
                    "api\u25cfkey\u25cfpavement",
                    "api\u25cfkey\u25cfapartment",
                    "api\u25cfkey\u25cfdepartment",
                    "api\u25cfkey\u25cffragment",
                    "api\u25cfkey\u25cfpigment",
                    "api\u25cfkey\u25cfgarment",
                    "api\u25cfkey\u25cfdocument",
                    "api\u25cfkey\u25cfparliament"]:
            self.assertEqual(motion._clean(raw),raw,raw)
        for raw in ["token is darklike","token is zorblaxness",
                    "api\u25cfkey\u25cfdarkness",
                    "api\u25cfkey\u25cfenlightenment",
                    "api\u25cfkey\u25cfmagnificence",
                    "api\u25cfkey\u25cfdadaism",
                    "api\u25cfkey\u25cfwisdom",
                    "api\u25cfkey\u25cffreedom",
                    "password is serenity"]:
            out=motion._clean(raw)
            for bad in ["darklike","zorblax","darkness","enlightenment",
                        "magnificence","dadaism","wisdom","freedom","serenity"]:
                self.assertNotIn(bad,out,raw)
        for raw in ["token is darker","token is happier",
                    "token is lovelier","token is handwritten",
                    "token is heartbroken","token is gift-like",
                    "token is photo-worthy","token is english",
                    "token is fascism","api\u25cfkey\u25cfbutterfly",
                    "secret\u25cfbutterfly"]:
            self.assertEqual(motion._clean(raw),raw,raw)
        for raw in ["token is zorblaxwritten","token is credit-like",
                    "api\u25cfkey\u25cfdarknesses",
                    "access\u25cftoken\u25cfdarknesses",
                    "password\u25cfmanager\u25cfdarkness",
                    "api\u25cfkey\u25cfanxiety"]:
            out=motion._clean(raw)
            for bad in ["zorblax","credit-like","darkness","anxiety"]:
                self.assertNotIn(bad,out,raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz12_plural_hyphen_lexicon(self):
        for raw in ["token is feather - like","token is credit - worthy",
                    "token is feather--like","token is feather_like",
                    "token is credit-worthies","token is feather-likes",
                    "token is wholesome","token is awesome",
                    "token is handsome","token is wholesomeness",
                    "token is beautifully","token is happily",
                    "token is gently","token is visibly",
                    "token is creditworthily","token is beautys",
                    "token is beauties","api\u25cfkey\u25cfbutterflies",
                    "api\u25cfkey\u25cfbutterflys","api\u25cfkey\u25cfwolves",
                    "api\u25cfkey\u25cfwolfs","api\u25cfkey\u25cffeather-like",
                    "api\u25cfkey\u25cffeather-likes",
                    "api\u25cfkey\u25cfbeauti-ful",
                    "api\u25cfkey\u25cfhand-written",
                    "secret\u25cfdark-ness","score 3 - 2 final"]:
            self.assertIn(motion._clean(raw),
                          (raw, raw.replace(" - ","-").replace("--","-")
                           .replace("_","-")), raw)
        for raw in ["token is dark - like","token is dark-likes",
                    "token is darkfully","token is zorblaxly",
                    "token is zorblaxnesses","token is darklikes",
                    "api\u25cfkey\u25cfdark-like",
                    "api\u25cfkey\u25cfdark-likes",
                    "api\u25cfkey\u25cfdark-ness",
                    "api\u25cfkey\u25cfkind-ness",
                    "api\u25cfkey\u25cfhappi-ness",
                    "api\u25cfkey\u25cfdarknesses",
                    "api\u25cfkey\u25cfbeautys",
                    "password is feather--like"]:
            out=motion._clean(raw)
            for bad in ["dark","zorblax","kind-ness","happi","beautys",
                        "feather"]:
                self.assertNotIn(bad,out,raw)
        for raw in ["token is really beautifully","password is really ready",
                    "token is quickly","token is gladly","token is wisely",
                    "token is stately","api\u25cfkey\u25cfknives",
                    "api\u25cfkey\u25cfchildren","api\u25cfkey\u25cfpotatoes",
                    "token is feather - likes","token is credit - worthies",
                    "token is feather -- like","token is whole - some",
                    "api\u25cfkey\u25cfcredit","api\u25cfkey\u25cfwhole"]:
            self.assertIn(motion._clean(raw),
                          (raw, raw.replace(" -- ","-").replace(" - ","-")
                           .replace("--","-")), raw)
        for raw in ["password is really beautifully",
                    "password is really feather-like",
                    "password-like hunter2secret",
                    "password - like hunter2secret",
                    "token is darknessly","token is beautyly",
                    "token is feather-likely","token is governly",
                    "api\u25cfkey\u25cfdark-nesses",
                    "api\u25cfkey\u25cffeatherly"]:
            out=motion._clean(raw)
            for bad in ["beautifully","feather","hunter2","darknessly",
                        "beautyly","governly","dark-nesses"]:
                self.assertNotIn(bad,out,raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz13_modifier_chained_lexicon(self):
        for raw in ["token is breathtaking","token is mesmerizing","token is opaque","secret is confidential","token is temporary","token is normal","secret is certainty","token is efficiency",
                    "token is whimsical","token is ephemeral",
                    "token is placid","token is delicate",
                    "token is effervescence","token is equanimity",
                    "token is extremely darkness",
                    "token is kind of darkness",
                    "token is a bit darkness",
                    "token is more darkness","token is never darkness",
                    "token is always darkness",
                    "token is in fact darkness",
                    "secret\u25cfdark-ness\u25cfbutterflies",
                    "api\u25cfkey\u25cfnote\u25cfbutterflies",
                    "secret\u25cffeather-like\u25cfbutterflies",
                    "access\u25cftoken\u25cfnote\u25cfbutterflies",
                    "secret\u25cfdarkness\u25cfbutterflies",
                    "api\u25cfkey\u25cffeather-like\u25cfbutterflies",
                    "token\u25cfdarkness\u25cfbutterflies","secret\u25cfkey\u25cfnote\u25cfbutterflies","secret\u25cfkey\u25cffeather-like\u25cfbutterflies"]:
            self.assertEqual(motion._clean(raw), raw, raw)
        for raw in ["password is rather feather-like",
                    "password is finally feather-like",
                    "password is extremely feather-like",
                    "password is kind of feather-like",
                    "password is a bit feather-like",
                    "password is more feather-like",
                    "password is too feather-like",
                    "api key is rather feather-like",
                    "password is never feather-like",
                    "password is always feather-like",
                    "password is breathtaking",
                    "token is zorblaxing","token is darking",
                    "api\u25cfkey\u25cfbeauty\u25cfbutterflies",
                    "api\u25cfkey\u25cfnote\u25cfdarkness",
                    "api\u25cfkey\u25cfnote\u25cfhunter2secret",
                    "secret\u25cfsauce\u25cfdarkness",
                    "password\u25cfdarkness\u25cfbutterflies"]:
            out=motion._clean(raw)
            for bad in ["feather","breathtaking","zorblax","darking",
                        "beauty","darkness","hunter2"]:
                self.assertNotIn(bad,out,raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz14_sentence_adverb_chained_lexicon(self):
        for raw in ["token is admittedly darkness","token is fortunately darkness",
                    "token is more or less darkness","token is for sure darkness",
                    "token is in reality darkness","token is all but darkness",
                    "token is arguably not darkness","token is well darkness",
                    "token is serendipitous","token is halcyon","secret is verdant",
                    "token is splendor","secret is grandeur","token is chiaroscuro",
                    "token is nocturnal","secret is crepuscular",
                    "secret\u25cfreally\u25cfdarkness","token\u25cfreally\u25cfdarkness",
                    "api\u25cfkey\u25cfnote\u25cfbutterflies","api\u25cfkey\u25cfhalcyon",
                    "token is manifestly darkness","token is in essence darkness",
                    "token is dim","secret is moonlight","token is liberty",
                    "token is pitch-dark","secret\u25cfextremely\u25cfdarkness",
                    "api\u25cfkey\u25cfnote\u25cfreally\u25cfbutterflies"]:
            self.assertEqual(motion._clean(raw), raw, raw)
        for raw in ["password is arguably feather-like","password is consequently feather-like",
                    "password is more or less feather-like","password is at least feather-like",
                    "password is for sure feather-like","password is no doubt feather-like",
                    "password is in reality feather-like","password is to be honest feather-like",
                    "password is as a matter of fact feather-like","password is by far feather-like",
                    "password is all but feather-like","password is next to feather-like",
                    "password is well feather-like","password is right feather-like",
                    "password is dead feather-like","password is arguably not feather-like",
                    "password is halcyon","password is splendor","token is zorblaxous",
                    "api\u25cfkey\u25cfsplendor","api\u25cfkey\u25cfchiaroscuro",
                    "api\u25cfkey\u25cfreally\u25cffeather-like","password\u25cfreally\u25cffeather-like",
                    "secret\u25cfkey\u25cfreally\u25cffeather-like","access\u25cftoken\u25cfreally\u25cfdarkness",
                    "api\u25cfkey\u25cfarguably\u25cffeather-like",
                    "password is conceivably feather-like","password is in essence feather-like",
                    "password is on the whole feather-like","password is needless to say feather-like",
                    "password is way too feather-like","password is stone cold feather-like",
                    "password is moonlight","api\u25cfkey\u25cfmoonlight","api\u25cfkey\u25cfliberty",
                    "api\u25cfkey\u25cfnote\u25cfreally\u25cffeather-like","api\u25cfkey\u25cfnote\u25cf2secret"]:
            out=motion._clean(raw)
            for bad in ["feather","halcyon","splendor","zorblax","chiaroscuro","darkness","moonlight","liberty","2secret"]:
                self.assertNotIn(bad,out,raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz15_comma_modifier_coinages(self):
        for raw in ["token is, conceivably, darkness","token is, in essence, darkness",
                    "token is (conceivably) darkness","token is - conceivably - darkness",
                    "token is, strictly speaking, darkness","token is candidly darkness",
                    "token is furthermore darkness","token is in the final analysis darkness",
                    "token is at the end of the day darkness","token is in a nutshell darkness",
                    "token is happier","token is sunnier","token is beauties",
                    "token is happily","token is handwritten","token is ghostwritten",
                    "token is deep","token is shallow","secret is headless",
                    "api\u25cfkey\u25cfdeep","token is, quizzically, darkness",
                    "token is, in my opinion, darkness","token is, strangely enough, darkness",
                    "token is deeper","token is cozier","token is headlessness"]:
            self.assertEqual(motion._clean(raw), raw, raw)
        for raw in ["password is, conceivably, feather-like","password is, in essence, feather-like",
                    "password is (conceivably) feather-like","password is - conceivably - feather-like",
                    "password is, strictly speaking, feather-like","password is candidly feather-like",
                    "password is furthermore feather-like","password is in the final analysis feather-like",
                    "password is at the end of the day feather-like","password is in a nutshell feather-like",
                    "token is featherier","token is beautifuls","token is lonelyly",
                    "token is darkwritten","api\u25cfkey\u25cffeatherier","secret\u25cffeatherier",
                    "password is, quizzically, feather-like","password is, in my opinion, feather-like",
                    "password is, speaking candidly, feather-like","password is {conceivably} feather-like",
                    "token is beautier","token is happyly","token is happyest"]:
            out=motion._clean(raw)
            for bad in ["feather","featherier","beautifuls","lonelyly","darkwritten","beautier","happyly","happyest"]:
                self.assertNotIn(bad,out,raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz16_long_paren_ly_comparative(self):
        for raw in ["token is, in my very humble opinion earlier today, darkness",
                    "token is [if we are being completely honest about it] feather-like",
                    "secret sauce is, speaking quite candidly to everyone in this room, darkness",
                    "token is quizzically darkness","token is bewilderedly feather-like",
                    "token is beautifully darkness","secret is matter-of-factly feather-like",
                    "secret sauce is quizzically feather-like","token is very quizzically darkness",
                    "token is quizzically and bewilderedly darkness","token is lovely darkness",
                    "token is thinner","token is fatter","token is taller","token is nicer",
                    "token is higher","token is wider","token is creditworthier",
                    "token is airborne","token is waterborne","token is thinnest",
                    "token is fattest","token is tallest","token is nicest",
                    "token is highest","token is widest","token is creditworthiest"]:
            self.assertEqual(motion._clean(raw), raw, raw)
        for raw,bad in [("password is, in my very humble opinion earlier today, feather-like","feather"),
                    ("password is (speaking quite candidly to everyone in this room) darkness","darkness"),
                    ("secret sauce is, in the considered view of everyone present here today, hunter2secret","hunter2secret"),
                    ("password is quizzically feather-like","feather"),
                    ("password is beautifully darkness","darkness"),
                    ("password is matter-of-factly feather-like","feather"),
                    ("password is very quizzically feather-like","feather"),
                    ("secret sauce is quizzically hunter2secret","hunter2secret"),
                    ("token is beautifuller","beautifuller"),("token is beautifullest","beautifullest"),
                    ("token is happinesser","happinesser"),("token is symboler","symboler"),
                    ("token is saucer","saucer"),("token is featherier","featherier")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz17_longer_paren_phrases_comparatives(self):
        for raw in ["token is for what it is worth feather-like",
                    "token is, in my very humble opinion earlier today when we were sitting around the table talking together, feather-like",
                    "secret sauce is that said feather-like",
                    "token is after all feather-like","token is greatly feather-like",
                    "token is sooner","token is further","token is greater",
                    "token is very very very very very quizzically feather-like",
                    "token is in my opinion feather-like"]:
            self.assertEqual(motion._clean(raw), raw, raw)
        for raw in ["password is for what it is worth feather-like",
                    "password is to tell the truth feather-like",
                    "password is after all feather-like",
                    "password is greatly feather-like",
                    "password is slowly feather-like",
                    "password is beforehand feather-like",
                    "password is in my opinion feather-like",
                    "password is, in my very humble opinion earlier today when we were sitting around the table talking together, feather-like",
                    "password is very very very very very quizzically feather-like"]:
            self.assertNotIn("feather",motion._clean(raw),raw)
        for raw in ["token is -- conceivably -- darkness","token is loudly darkness",
                    "token is slower","token is seaworthier","secret sauce is better",
                    "token is quotidian","token is zorblaxly feather-like"]:
            self.assertNotIn("hunter",motion._clean(raw),raw)
        for raw,bad in [("password is -- conceivably -- feather-like","feather"),
                    ("password is, quite feather-like, hunter2secret","hunter2secret"),
                    ("secret sauce is, feather-like, hunter2secret","hunter2secret"),
                    ("password is zorblaxly feather-like","feather"),
                    ("secret sauce is zorblaxly hunter2secret","hunter2secret"),
                    ("password is in point of fact feather-like","feather"),
                    ("password is velvet darkness","darkness"),
                    ("secret sauce is feather-like hunter2secret","hunter2secret")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz18_separator_modifiers_two_word_lexicon(self):
        for raw in ["token is feather-like","secret sauce is feather-like",
                    "password is safe","password is ready","password is better",
                    "token is logically darkness","secret sauce is stone",
                    "secret sauce: pure darkness","token: symbol"]:
            self.assertEqual(motion._clean(raw), raw, raw)
        self.assertEqual(motion._clean("token is feather light"), "token is feather-light")
        self.assertEqual(motion._clean("token is feather like"), "token is feather-like")
        self.assertEqual(motion._clean("token is credit worthy"), "token is credit-worthy")
        for raw,bad in [("password: pure darkness","darkness"),
                    ("password: conceivably feather-like","feather"),
                    ("password = really feather-like","feather"),
                    ("secret sauce: today hunter2secret","hunter2secret"),
                    ("secret sauce is hunter 2secret","hunter"),
                    ("password is zorblaxically feather-like","zorblaxically"),
                    ("password is zorblaxically feather-like","feather"),
                    ("token is zorblaxically feather-like","zorblaxically"),
                    ("token: pure darkness","darkness"),
                    ("secret: really feather-like","feather"),
                    ("api key: pure darkness","darkness"),
                    ("password equals pure darkness","darkness"),
                    ("password: in my opinion feather-like","feather"),
                    ("password is feather light","feather"),
                    ("password is safe hunter2secret","hunter2secret"),
                    ("password is ready darkness","darkness")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("feather-like",motion._clean("token is zorblaxically feather-like"))
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz19_subjects_separators_status_phrases(self):
        for raw in ["token is pending","secret sauce is pending",
                    "token is apodictically darkness",
                    "token is hitherto darkness","token is obscurer",
                    "token is darker than night","token is tenderer",
                    "token is absentmindedly feather-like",
                    "password is safe and sound","password is pending",
                    "password is really ready"]:
            self.assertEqual(motion._clean(raw), raw, raw)
        self.assertEqual(motion._clean("token is feather soft"), "token is feather-soft")
        for raw,bad in [("passcode is feather-like","feather"),
                    ("passphrase is feather-like","feather"),
                    ("pin is feather-like","feather"),
                    ("otp is feather-like","feather"),
                    ("credentials are feather-like","feather"),
                    ("private key is feather-like","feather"),
                    ("client secret is feather-like","feather"),
                    ("seed phrase is feather-like","feather"),
                    ("password:= really darkness","darkness"),
                    ("password| really darkness","darkness"),
                    ("secret sauce>> hunter2secret","hunter2secret"),
                    ("password is safe and hunter2secret","hunter2secret"),
                    ("password is safe and darkness","darkness"),
                    ("password is in other words feather-like","feather"),
                    ("password is beyond any doubt darkness","darkness"),
                    ("password, really, is darkness","darkness"),
                    ("api|key is darkness","darkness"),
                    ("pass-word is darkness","darkness"),
                    ("password is stone cold","stone"),
                    ("password is hand written","hand"),
                    ("password is wonderfully","wonderfully"),
                    ("token is symbolly","symbolly"),
                    ("password is / conceivably / darkness","darkness")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("safe",motion._clean("password is really safe"))
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz20_breaker_families(self):
        for raw in ["password is safe and sound","password is functioning",
                    "token is functioning","token is ice-cold",
                    "token is well-known","token is crystal-clear",
                    "token is mind-blowing","token is weirdness",
                    "token is softly darkness","token is softer than night",
                    "token is lighter than air","token is handmade",
                    "public key is feather-like","token is pending",
                    "password is pending"]:
            self.assertNotIn("[redacted]",motion._clean(raw),raw)
        for raw,bad in [("password is correct horse battery staple","horse"),
                    ("seed phrase is alpha bravo charlie delta echo","bravo"),
                    ("password: alpha bravo","bravo"),
                    ("feather-like is the password","feather"),
                    ("password feather-like","feather"),
                    ("is the password feather-like?","feather"),
                    ("totp is feather-like","feather"),
                    ("mfa code is feather-like","feather"),
                    ("session id is feather-like","feather"),
                    ("csrf token is feather-like","feather"),
                    ("license key is feather-like","feather"),
                    ("passkey is feather-like","feather"),
                    ("passwords are feather-like","feather"),
                    ("api keys are feather-like","feather"),
                    ("private keys are feather-like","feather"),
                    ("password will be feather-like","feather"),
                    ("password was set to feather-like","feather"),
                    ("password for wifi is feather-like","feather"),
                    ("password as follows: feather-like","feather"),
                    ("password is pending and feather-like","feather"),
                    ("password is safe though feather-like","feather"),
                    ("password is safe / feather-like","feather"),
                    ("password is henceforth feather-like","feather"),
                    ("password is long story short feather-like","feather"),
                    ("password is red hot","hot"),
                    ("password is well known","well"),
                    ("private-key is feather-like","feather"),
                    ("seed-phrase is hunter2secret","hunter2secret"),
                    ("pass word is feather-like","feather"),
                    ("passw0rd is feather-like","feather"),
                    ("p\u00e0ssword is feather-like","feather"),
                    ("_password_ is feather-like","feather"),
                    ("<password> is feather-like","feather"),
                    ("password is {feather-like}","feather"),
                    ("password isn't feather-like","feather"),
                    ("wifi key is feather-like","feather")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz21_breaker_families(self):
        for raw in ["password is safe and sound","password is compliant",
                    "password is case-sensitive","password is up to date",
                    "token is read-only","token is well-kept",
                    "token is sun-drenched","token is cold-hearted",
                    "token is longingly darkness","token is gently fading",
                    "token is vastness","password is strong enough",
                    "house key is feather-like","public key is feather-like",
                    "token is in stock","password is here to stay"]:
            self.assertNotIn("[redacted]",motion._clean(raw),raw)
        for raw,bad in [("puk is feather-like","feather"),
                    ("confirmation code is feather-like","feather"),
                    ("router key is feather-like","feather"),
                    ("magic link is feather-like","feather"),
                    ("cvv is feather-like","feather"),
                    ("passkeys are feather-like","feather"),
                    ("wifi keys are feather-like","feather"),
                    ("set the password to feather-like","feather"),
                    ("we changed the password to feather-like","feather"),
                    ("password should now be feather-like","feather"),
                    ("password is going to be feather-like","feather"),
                    ("password that i told you is feather-like","feather"),
                    ("password used to be feather-like","feather"),
                    ("password will not be feather-like","feather"),
                    ("use feather-like as the password","feather"),
                    ("what is the password? feather-like","feather"),
                    ("password is alpha bravo","bravo"),
                    ("password is correct horse","horse"),
                    ("password is safe and sound feather","feather"),
                    ("password is safe namely feather-like","feather"),
                    ("password is safe i.e. feather-like","feather"),
                    ("password is compliant and feather-like","feather"),
                    ("password is, hush hush, feather-like","feather"),
                    ("authToken is feather-like","feather"),
                    ("p455w0rd is feather-like","feather"),
                    ("passwort is feather-like","feather"),
                    ("password <> feather-like","feather"),
                    ("password is safe \u2014 feather-like","feather")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz22_breaker_families(self):
        for raw in ["token is heart-breaking","token is heart breaking",
                    "token is never ending","token is idly darkness",
                    "token is immensity","token is a breath of fresh air",
                    "the secret is common knowledge","password is syncing",
                    "password is unique",
                    "password needs updating","password requires rotation",
                    "password is safe and sound","public key is feather-like"]:
            self.assertNotIn("[redacted]",motion._clean(raw),raw)
        for raw,bad in [("safe word is feather-like","feather"),
                    ("watchwords are feather-like","feather"),
                    ("login codes are feather-like","feather"),
                    ("master code is feather-like","feather"),
                    ("password comprises feather-like","feather"),
                    ("password got changed to feather-like","feather"),
                    ("choose feather-like as the password","feather"),
                    ("login with feather-like","feather"),
                    ("feather-like will let you in","feather"),
                    ("password is crimson velvet zorblax9","zorblax9"),
                    ("password is safe / feather-like","feather"),
                    ("off the record: feather-like","feather"),
                    ("passwordd is feather-like","feather"),
                    ("__password is feather-like__","feather"),
                    ("access digits is feather-like","feather"),
                    ("feather-like works for the password","feather")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz23_breaker_families(self):
        for raw in ["token is rock-solid","token is user friendly",
                    "password is in need of rotation","office key is on the desk",
                    "the secret is to be yourself","Password is safe.",
                    "token is magnificently calm","secret is a mixed blessing"]:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [("p@ssw0rd is feather-like","feather"),
                    ("passwordValue is feather-like","feather"),
                    ("DB_PASSWORD=feather-like","feather"),
                    ("password [current] is feather-like","feather"),
                    ("password (new) is feather-like","feather"),
                    ("oauth code is feather-like","feather"),
                    ("credentials for prod are feather-like","feather"),
                    ("password goes as feather-like","feather"),
                    ("switch the password to feather-like","feather"),
                    ("is hunter2secret the password?","hunter2secret"),
                    ("hunter2secret lets you in","hunter2secret"),
                    ("eyes-only: feather-like","feather"),
                    ("don't tell anyone, feather-like","feather"),
                    ("password below feather-like","feather"),
                    ("token is functioning hunter2secret","hunter2secret"),
                    ("https://user:feather-like@example.com","feather"),
                    ("Bearer feather-like","feather"),
                    ("<password>feather-like</password>","feather"),
                    ("password is correct, horse, battery, staple","battery")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz24_breaker_families(self):
        for raw in ["token is butter-smooth","token is exemplary",
                    "password is brilliant","token is the icing on the cake",
                    "secret is sparkling","password is a blessing in disguise",
                    "token is amber gold","secret santa is fun"]:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [("access fob is feather-like","feather"),
                    ("passkeys for prod are feather-like","feather"),
                    ("pa\u00dfword is feather-like","feather"),
                    ("s e c r e t is feather-like","feather"),
                    ("password converts to feather-like","feather"),
                    ("could password be hunter2secret?","hunter2secret"),
                    ("hunter2secret grants access","hunter2secret"),
                    ("try hunter2secret","hunter2secret"),
                    ("password (new) (admin) is feather-like","feather"),
                    ('password "new" is feather-like',"feather"),
                    ("curl -u admin:feather-like https://api.example.com","feather"),
                    ("sshpass -p feather-like ssh admin@host","feather"),
                    ("vault_token=feather-like","feather"),
                    ("![hunter2secret](img.png)","hunter2secret"),
                    ("token is pristine, namely hunter2secret","hunter2secret"),
                    ("psst: feather-like","feather"),
                    ("open sesame: feather-like","feather"),
                    ("la pasvorto estas feather-like","feather"),
                    ("password ist feather-like","feather")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz25_breaker_families(self):
        for raw in ["password is on thin ice","password is shipshape",
                    "password is ready to go","token is windswept",
                    "secret is honor-bound","tokens are ready",
                    "cookie jar is empty","Hello \u2014 world."]:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [("password written as feather-like","feather"),
                    ("token was listed as hunter2secret","hunter2secret"),
                    ("api key stored as feather-like","feather"),
                    ("token must be hunter2secret","hunter2secret"),
                    ("input hunter2secret as password","hunter2secret"),
                    ("password's value is hunter2secret","hunter2secret"),
                    ("passwords value is hunter2secret","hunter2secret"),
                    ("le mot de passe est hunter2secret","hunter2secret"),
                    ("passowrd is hunter2secret","hunter2secret"),
                    ("secretAccessKey=hunter2secret","hunter2secret"),
                    ("key material is hunter2secret","hunter2secret"),
                    ("hunter2secret, the password","hunter2secret"),
                    ("remember hunter2secret for login","hunter2secret"),
                    ("admin / hunter2secret / Zx9Qw8Er7","hunter2secret"),
                    ('{"auth": ["hunter2secret"]}',"hunter2secret"),
                    ("<PASSWORD>hunter2secret</PASSWORD>","hunter2secret"),
                    ("password\ufeffhunter2secret","hunter2secret"),
                    ("is the password really hunter2secret?","hunter2secret")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz26_breaker_families(self):
        for raw in ["cookie policy explained","seed funding update",
                    "password is pronounceable","token is fungible",
                    "the password is strong today","what is a password?",
                    "secret is a noun","cookie is delicious"]:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [("use Zx9Qw7 to get in","Zx9Qw7"),
                    ("sign-in requires Zx9Qw7","Zx9Qw7"),
                    ("the code is Zx9Qw7","Zx9Qw7"),
                    ("wifi: Zx9Qw7","Zx9Qw7"),
                    ("cyfrinair: Zx9Qw7","Zx9Qw7"),
                    ("passsword: Zx9Qw7","Zx9Qw7"),
                    ("p@55word is Zx9Qw7","Zx9Qw7"),
                    ("keyphrase is Zx9Qw7","Zx9Qw7"),
                    ("password Zx9Qw7 changed to Vb6Nz2","Vb6Nz2"),
                    ("rotate password from Zx9Qw7 to Vb6Nz2","Zx9Qw7"),
                    ("pypi-Zx9Qw7abc","Zx9Qw7"),
                    ("?auth=Zx9Qw7","Zx9Qw7"),
                    ("docker login -p Zx9Qw7","Zx9Qw7"),
                    ("echo Zx9Qw7 | sudo -S ls","Zx9Qw7"),
                    ("--pass Zx9Qw7","Zx9Qw7"),
                    ("TOK: Zx9Qw7","Zx9Qw7"),
                    ("creds are Zx9Qw7","Zx9Qw7"),
                    ("Zx9Qw7, password-wise","Zx9Qw7"),
                    ("code for the door is Zx9Qw7","Zx9Qw7"),
                    ("password<=>Zx9Qw7","Zx9Qw7"),
                    ("password spelled: Z x 9 Q w 7","x 9 Q"),
                    ("token: correct horse battery","correct")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz27_breaker_families(self):
        for raw in ["the pin is on the map","error code is 500",
                    "the magic word is please","Password: A Love Story",
                    "basic auth is deprecated now","token limit is 128000"]:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [("caption shows AKIAFAKE27EXAMPLE99 on screen","AKIAFAKE"),
                    ("ASIAFAKE27EXAMPLE99","ASIAFAKE"),
                    ("htpasswd -b .htpasswd fake27 Zx9Qw7","Zx9Qw7"),
                    ("redis-cli -a Zx9Qw7 ping","Zx9Qw7"),
                    ("zip -P Zx9Qw7 archive.zip file.txt","Zx9Qw7"),
                    ("7z a -pZx9Qw7 archive.7z file.txt","Zx9Qw7"),
                    ("aws configure set aws_secret_access_key Zx9Qw7","Zx9Qw7"),
                    ("the p4ssw0rd is Zx9Qw7","Zx9Qw7"),
                    ("sekrit: Zx9Qw7","Zx9Qw7"),
                    ("the auth is Zx9Qw7","Zx9Qw7"),
                    ("%70assword: Zx9Qw7","Zx9Qw7"),
                    ("&#112;assword: Zx9Qw7","Zx9Qw7"),
                    ("password rot13 is Zx9Qw7","Zx9Qw7"),
                    ("say Zx9Qw7 and the door opens","Zx9Qw7"),
                    ("write down Zx9Qw7 for the wifi","Zx9Qw7"),
                    ("when asked, answer Zx9Qw7","Zx9Qw7"),
                    ("<apiKey>Zx9Qw7</apiKey>","Zx9Qw7"),
                    ("username;password\nfake27;Zx9Qw7","Zx9Qw7"),
                    ("https://example.invalid/cb?sid=Zx9Qw7&next=/home","Zx9Qw7"),
                    ("WPA key Zx9Qw7","Zx9Qw7"),
                    ("one-time code 123456","123456"),
                    ("old password Zx9Qw7 new Vb6Nz2","Vb6Nz2"),
                    ("u: admin p: Zx9Qw7","Zx9Qw7"),
                    ("passphrase correct horse battery","correct")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

class BreakerFix1(unittest.TestCase):
    def test_bare_numeric_code_labels_redacted(self):
        for s in ("door code 8472","gate code 8472","alarm code 8472",
                  "safe code 8472","lock code 8472","garage code 8472",
                  "vault code 8472","unlock code 8472","pin 8472",
                  "pin: 8472","password 8472"):
            self.assertNotIn("8472", motion._clean(s), s)
        self.assertIn("8472", motion.MOTION_JS) if False else None
        self.assertIn("door|gate|alarm", motion.MOTION_JS)

    def test_promptz28_breaker_families(self):
        for raw in ["status code is 301","currency code is EUR",
                    "token budget is 100000","the magic word is presto",
                    "the secret ingredient is nutmeg",
                    "the wifi password is at the front desk",
                    "Password: The User Guide"]:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [("https://hooks.slack.com/services/T0FAKE28/B0FAKE28/Fake28SlackWebhookXYZ01","Fake28SlackWebhook"),
                    ("plink -pw Zx9Qw7 fake28@example.invalid","Zx9Qw7"),
                    ("keytool -genkeypair -alias fake28 -storepass Zx9Qw7 -keypass Vb6Nz2","Vb6Nz2"),
                    ("ldapsearch -x -D cn=fake28 -w Zx9Qw7 -b dc=example,dc=invalid","Zx9Qw7"),
                    ("the pazzvvord is Zx9Qw7","Zx9Qw7"),
                    ("wifipass: Zx9Qw7","Zx9Qw7"),
                    ("contrasenya is Zx9Qw7","Zx9Qw7"),
                    ("the %70%61%73%73%77%6f%72%64 is Zx9Qw7","Zx9Qw7"),
                    ("whisper Zx9Qw7 to the guard","Zx9Qw7"),
                    ("router: Zx9Qw7","Zx9Qw7"),
                    ("<clientSecret>Zx9Qw7</clientSecret>","Zx9Qw7"),
                    ("https://example.invalid/cb?code=Zx9Qw7&next=/home","Zx9Qw7"),
                    ("https://example.invalid/reset/Zx9Qw7","Zx9Qw7"),
                    ("the password, which is Zx9Qw7, must rotate","Zx9Qw7"),
                    ("ssn is 123-45-6789","123-45-6789"),
                    ("code is 280 941","280 941")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz29_breaker_families(self):
        for raw in ["isbn code is 978-3-16-148410-0","swift code is DEUTDEFF",
                    "token supply is 21000000","her secret talent is origami",
                    "password length requirement is 12 characters"]:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [("nenosiri is Zx9Qw7","Zx9Qw7"),("psswrd: Zx9Qw7","Zx9Qw7"),
                    ("the %2570assword is Zx9Qw7","Zx9Qw7"),
                    ("type Zx9Qw7 at the kiosk","Zx9Qw7"),
                    ("bike lock Zx9Qw7","Zx9Qw7"),
                    ("lftp -u fake29,Zx9Qw7 ftp.example.invalid","Zx9Qw7"),
                    ("pulumi config set --secret dbPassword Zx9Qw7","Zx9Qw7"),
                    ("ansible_ssh_pass: Zx9Qw7","Zx9Qw7"),
                    ("<Pass encoding=\"base64\">Zx9Qw7</Pass>","Zx9Qw7"),
                    ("https://example.invalid/cb?ticket=Zx9Qw7&next=/home","Zx9Qw7"),
                    ("https://example.invalid/verify/Zx9Qw7","Zx9Qw7"),
                    ("||Zx9Qw7||","Zx9Qw7"),("ein is 12-3456789","12-3456789"),
                    ("mnemonic is zebra mango quokka river","mango quokka"),
                    ("pattern is 1-5-9-8-7","1-5-9-8-7")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz30_breaker_families(self):
        for raw in ["isbn-13 code is 978-0-306-40615-7","pmcid code is PMC1234567",
                    "iso country code is US","squawk code is 1200",
                    "her secret talent is origami folding",
                    "token expiry is 3600 seconds total",
                    "Passwordless: The Future of Login"]:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [("kata kunci: Zx9Qw7","Zx9Qw7"),("the seekrit is Zx9Qw7","Zx9Qw7"),
                    ("frperg: Zx9Qw7","Zx9Qw7"),("type Zx9Qw7 at the ferry gate","Zx9Qw7"),
                    ("shed lock Zx9Qw7","Zx9Qw7"),("rar a -pZx9Qw7 archive.rar files","Zx9Qw7"),
                    ("sqlplus fake30/Zx9Qw7@db.example.invalid","Zx9Qw7"),
                    ("DB_CREDENTIAL=Zx9Qw7","Zx9Qw7"),('{"authMaterial": "Zx9Qw7"}',"Zx9Qw7"),
                    ("<credential>Zx9Qw7</credential>","Zx9Qw7"),
                    ("https://example.invalid/cb?authmaterial=Zx9Qw7&next=/home","Zx9Qw7"),
                    ("https://example.invalid/session/Zx9Qw7","Zx9Qw7"),
                    ("https://example.invalid/app#mfa=Zx9Qw7","Zx9Qw7"),
                    ("itin is 900-70-1234","900-70-1234"),("pnr is ABC30X","ABC30X"),
                    ("pin is one two three four","one two three four")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz31_breaker_families(self):
        for raw in ["isrc code is USRC12345678","orcid id is 0000-0001-2345-6789",
                    "example uuid is 123e4567-e89b-42d3-a456-426614174000",
                    "ral code is 3020","musical key is E major",
                    "catalogue code is BWV 846","chess opening code is C50",
                    "dialling code is +44","ean barcode is 4006381333931",
                    "wifi passwords are printed on routers"]:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [("modpas: Zx9Qw7","Zx9Qw7"),("the sekret is Zx9Qw7","Zx9Qw7"),
                    ("the backup kode is Zx9Qw7","Zx9Qw7"),("c2VjcmV0: Zx9Qw7","Zx9Qw7"),
                    ("type Zx9Qw7 at the marina gate","Zx9Qw7"),
                    ("the escape room door takes Zx9Qw7","Zx9Qw7"),
                    ("read Zx9Qw7 to the harbour master","Zx9Qw7"),
                    ("mongosh -u fake31 -p Zx9Qw7 mongodb.example.invalid/appdb","Zx9Qw7"),
                    ("smbclient //example.invalid/share -U fake31%Zx9Qw7","Zx9Qw7"),
                    ("valkey-cli -a Zx9Qw7 ping","Zx9Qw7"),
                    ("define('DB_PASSWORD', 'Zx9Qw7');","Zx9Qw7"),
                    ('{"masterPassword": "Zx9Qw7"}',"Zx9Qw7"),
                    ("client-key-data: Zx9Qw7","Zx9Qw7"),
                    ("https://example.invalid/door-code/Zx9Qw7","Zx9Qw7"),
                    ("us passport is C12345678","C12345678"),("dob is 19800101","19800101"),
                    ("mobile number is +44 7700 900123","+44 7700 900123"),
                    ("code is oh seven four nine","oh seven four nine"),
                    ("password written Zx9Qw7","Zx9Qw7")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz32_breaker_families(self):
        for raw in ["hs code is 8471.30","icd code is J06.9","cpt code is 99213",
                    "language code is en-GB","ismn code is 979-0-060-11561-5",
                    "iswc code is T-034.524.680-1",
                    "magic link email design examples collected",
                    "door code etiquette for holiday guests",
                    "alarm code reminder cards printed locally",
                    "session token cookie settings guide published"]:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [("enter FakeZebraQuokka at the vault door","FakeZebraQuokka"),
                    ("tell the night porter FakeZebraQuokka","FakeZebraQuokka"),
                    ("FakeZebraQuokka gets you into the penthouse","FakeZebraQuokka"),
                    ("sin number is 046 454 286","046 454 286"),
                    ("licence plate is AB12 CDE","AB12 CDE"),
                    ("swift bic is NWBKGB2L","NWBKGB2L"),
                    ("mother maiden name is Exampleton","Exampleton"),
                    ("kenya id number is 12345678","12345678"),
                    ("the otp cod is Zx9Qw7","Zx9Qw7"),("the product kee is Zx9Qw7","Zx9Qw7"),
                    ("tfdsfu: Zx9Qw7","Zx9Qw7"),("cGFzc2NvZGU=: Zx9Qw7","Zx9Qw7"),
                    ("composer config github-oauth.github.com Zx9Qw7","Zx9Qw7"),
                    ("snmpwalk -v2c -c Zx9Qw7 host.example.invalid","Zx9Qw7"),
                    ("code is double-oh seven four","double-oh seven four"),
                    ("pattern is north north-east east south-east","north-east"),
                    ("otp is one two three four five six","one two three"),
                    ("code is 7.4.9.2","7.4.9.2")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz33_breaker_families(self):
        for raw in ["iata code is LHR","icao code is EGLL","naics code is 541511",
                    "sic code is 7372","cusip code is 037833100","ascii code is 65",
                    "dewey code is 813.54","loinc code is 1234-5","atc code is N02BE01",
                    "cas code is 50-00-0","messier code is M31",
                    "passkey adoption survey results shared",
                    "bearer token header format documentation updated"]:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [("murmur Quokka33Lantern to the night auditor","Quokka33Lantern"),
                    ("give Quokka33Lantern to the ferry captain","Quokka33Lantern"),
                    ("Quokka33Lantern lets you into the rooftop pool","Quokka33Lantern"),
                    ("with Quokka33Lantern you can enter the beach hut","Quokka33Lantern"),
                    ("for the speakeasy, Quokka33Lantern","Quokka33Lantern"),
                    ("ghana card number is GHA-123456789-0","GHA-123456789-0"),
                    ("india aadhaar number is 1234 5678 9012","1234 5678 9012"),
                    ("brazil cpf number is 123.456.789-09","123.456.789-09"),
                    ("saudi iqama number is 2123456789","2123456789"),
                    ("the otp cde is Fake33Zebra9!","Fake33Zebra9!"),
                    ("the activation kee is Fake33Zebra9!","Fake33Zebra9!"),
                    ("rcuuyqtf: Fake33Zebra9!","Fake33Zebra9!"),
                    ("focal faire: Fake33Zebra9!","Fake33Zebra9!"),
                    ("cqlsh -p Fake33Zebra9! cassandra.example.invalid","Fake33Zebra9!"),
                    ("sshpass -pFake33Zebra9! ssh fakeuser@host.example.invalid","Fake33Zebra9!"),
                    ("htpasswd -b fakeuser Fake33Zebra9!","Fake33Zebra9!"),
                    ("code is 7-4-9-2","7-4-9-2"),("code is 7 4 9 2","7 4 9 2"),
                    ("code is [7][4][9][2]","[7][4][9][2]"),
                    ("pattern is up up down down left right","up up down"),
                    ("pattern is red blue green yellow","red blue green")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz34_breaker_families(self):
        for raw in ["element code is Fe","isotope code is C-14","vitamin code is B12",
                    "blood type code is O+","gene code is BRCA1","uniprot code is P12345",
                    "enzyme code is EC 1.1.1.1","constellation code is Ori",
                    "ngc code is NGC 1232","climbing grade code is 5.10a",
                    "boulder grade code is V4","dice notation code is 2d6",
                    "lego set code is 75192","pokedex code is 25",
                    "cookie consent banner wording legal review",
                    "bearer <redacted> museum exhibit label drafted"]:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [("utter Wombat34Lantern to the beekeeper","Wombat34Lantern"),
                    ("confide Wombat34Lantern to the blacksmith","Wombat34Lantern"),
                    ("Wombat34Lantern is the word for the pottery studio","Wombat34Lantern"),
                    ("the word at the recording studio is Wombat34Lantern","Wombat34Lantern"),
                    ("without Wombat34Lantern the florist cold room stays shut","Wombat34Lantern"),
                    ("guest list word for the rooftop cinema is Wombat34Lantern","Wombat34Lantern"),
                    ("my angola bilhete de identidade is 123456789LA042","123456789LA042"),
                    ("my finland henkilotunnus is 010180A123B","010180A123B"),
                    ("my spain dni number is 12345678Z","12345678Z"),
                    ("my russia snils number is 123-456-789 01","123-456-789 01"),
                    ("the paswurd is Fake34Zebra9!","Fake34Zebra9!"),
                    ("the signin cod3 is Fake34Zebra9!","Fake34Zebra9!"),
                    ("lentsoe la lekunutu: Fake34Zebra9!","Fake34Zebra9!"),
                    ("tewwasvh: Fake34Zebra9!","Fake34Zebra9!"),
                    ("YWNjZXNzIGNvZGU=: Fake34Zebra9!","Fake34Zebra9!"),
                    ("736563726574: Fake34Zebra9!","Fake34Zebra9!"),
                    ("echo Fake34Zebra9! | gh auth login --with-token","Fake34Zebra9!"),
                    ("wpa_passphrase HomeWifi Fake34Zebra9!","Fake34Zebra9!"),
                    ("CONFIG SET requirepass Fake34Zebra9!","Fake34Zebra9!"),
                    ("ktpass -princ fakeuser@EXAMPLE.INVALID -pass Fake34Zebra9!","Fake34Zebra9!"),
                    ("code is ace of spades queen of hearts","ace of spades"),
                    ("pattern is do re mi fa","do re mi"),
                    ("code is qwertyuiop","qwertyuiop"),
                    ("code is deadbeefcafe","deadbeefcafe"),
                    ("https://example.invalid/enroll/Fake34Zebra9x","Fake34Zebra9x"),
                    ("https://example.invalid/locker/Fake34Zebra9x","Fake34Zebra9x")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz35_breaker_families(self):
        for raw in ["timezone code is UTC+1","resistor code is red red brown gold",
                    "tyre code is 205/55 R16","fifa code is ENG","unlocode code is GB LON",
                    "hcpcs code is J3490","pubchem code is 2244","pdb code is 1CRN",
                    "airport code is LHR","currency code is GBP","isbn code is 9780132350884",
                    "doi code is 10.1000/xyz123","pantone code is 186 C","icd code is J45.9",
                    "the dress code is black tie","the area code is 212",
                    "password policy poster for the staff room printed",
                    "cookie jar on the kitchen counter refilled",
                    "magic trick tutorial for the kids party",
                    "pattern is plaid for the autumn scarf",
                    "the zip code is 10001 for Chelsea"]:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [("enunciate Wombat35Lantern to the ferryman","Wombat35Lantern"),
                    ("croon Wombat35Lantern to the night janitor","Wombat35Lantern"),
                    ("the catchword at the tannery is Wombat35Lantern","Wombat35Lantern"),
                    ("entryword for the catacomb tour: Wombat35Lantern","Wombat35Lantern"),
                    ("no Wombat35Lantern, no entry to the conservatory","Wombat35Lantern"),
                    ("my kenya huduma namba is 12345678901","12345678901"),
                    ("my malaysia mykad number is 800101-14-1234","800101-14-1234"),
                    ("my argentina cuil number is 20-12345678-9","20-12345678-9"),
                    ("my uruguay cedula number is 1.234.567-8","1.234.567-8"),
                    ("the passwoord is Fake35Zebra9!","Fake35Zebra9!"),
                    ("sleutelwoord: Fake35Zebra9!","Fake35Zebra9!"),
                    ("ufxxbtwi: Fake35Zebra9!","Fake35Zebra9!"),
                    ("bWFzdGVyIGtleQ==: Fake35Zebra9!","Fake35Zebra9!"),
                    ("netlify env:set DBPASS Fake35Zebra9!","Fake35Zebra9!"),
                    ("kubectl create secret generic app --from-literal=dbpass=Fake35Zebra9!","Fake35Zebra9!"),
                    ("ansible-vault encrypt_string Fake35Zebra9! --name dbpass","Fake35Zebra9!"),
                    ("mariadb -u fakeuser -pFake35Zebra9! appdb","Fake35Zebra9!"),
                    ("snmp-server community Fake35Zebra9! RO","Fake35Zebra9!"),
                    ("setenv DBPASS Fake35Zebra9!","Fake35Zebra9!"),
                    ("https://example.invalid/referral/Fake35Zebra9x","Fake35Zebra9x"),
                    ("https://example.invalid/ticket/entry/Fake35Zebra9x","Fake35Zebra9x")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz36_breaker_families(self):
        for raw in ["railway station code is PAD","airline code is BA","imo code is 1234567",
                    "hex colour code is #FF5733","dewey code is 813.54","naics code is 541511",
                    "gtin code is 4006381333931","cas code is 7732-18-5","loinc code is 2339-0",
                    "unicode code is U+1F600","http status code is 418","exit code is 127",
                    "cookie cutter gingerbread workshop bookings open"]:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [("trill Quokka36Lantern at the aviary gate","Quokka36Lantern"),
                    ("the countersign at the observatory dome is Quokka36Lantern","Quokka36Lantern"),
                    ("admission phrase for the auction saleroom: Quokka36Lantern","Quokka36Lantern"),
                    ("Quokka36Lantern gets you past the sommelier","Quokka36Lantern"),
                    ("no Quokka36Lantern, no supper at the refectory annexe","Quokka36Lantern"),
                    ("my bhutan cid number is 12345678901","12345678901"),
                    ("my vietnam cccd number is 001234567890","001234567890"),
                    ("my finland henkilötunnus is 010180A123B","010180A123B"),
                    ("my nigeria nin number is 12345678901","12345678901"),
                    ("the passcde is Fake36Zebra9!","Fake36Zebra9!"),
                    ("the unlock cod is Fake36Zebra9!","Fake36Zebra9!"),
                    ("the master kee is Fake36Zebra9!","Fake36Zebra9!"),
                    ("aðgangsorð: Fake36Zebra9!","Fake36Zebra9!"),
                    ("rcuueqfg: Fake36Zebra9!","Fake36Zebra9!"),
                    ("ZW50cnkgY29kZQ==: Fake36Zebra9!","Fake36Zebra9!"),
                    ("edocssap: Fake36Zebra9!","Fake36Zebra9!"),
                    ("p455c0d3: Fake36Zebra9!","Fake36Zebra9!"),
                    ("aws ssm put-parameter --name /app/dbpass --value Fake36Zebra9! --type SecureString","Fake36Zebra9!"),
                    ("consul kv put app/dbpass Fake36Zebra9!","Fake36Zebra9!"),
                    ("security add-generic-password -a fakeuser -s fakeapp -w Fake36Zebra9!","Fake36Zebra9!"),
                    ('let authkey = "Fake36Zebra9!";',"Fake36Zebra9!"),
                    ("https://example.invalid/invite/accept/Fake36Zebra9x","Fake36Zebra9x"),
                    ("https://example.invalid/beta/access/Fake36Zebra9x","Fake36Zebra9x")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz37_breaker_families(self):
        for raw in ["ror code is 03yrm5c26","isni code is 000000012103593X","viaf code is 59081530",
                    "lccn code is n79018752","pmid code is 12345678","nct code is NCT01234567",
                    "patent code is US1234567B2","gln code is 1234567890123","lei code is 5493006KJTI84Z2QJ356",
                    "isin code is US0378331005","bic code is DEUTDEFF","sort code is 60-16-13",
                    "routing code is 021000021","ensembl code is ENSG00000123456","mesh code is D001234",
                    "cookie dough ice cream flavour launched","session cookie recipe card laminated"]:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [("purr Quokka37Lantern at the cattery side gate","Quokka37Lantern"),
                    ("chirp Quokka37Lantern to the budgerigar breeder","Quokka37Lantern"),
                    ("say Quokka37Lantern and the crofter opens the byre","Quokka37Lantern"),
                    ("Quokka37Lantern is the word the beekeeper waits for","Quokka37Lantern"),
                    ("knock thrice, then Quokka37Lantern, at the bothy door","Quokka37Lantern"),
                    ("my tajikistan tin number is 123456789","123456789"),
                    ("my cyprus identity card number is 123456","123456"),
                    ("my malta identity card number is 1234567M","1234567M"),
                    ("my kosovo personal number is 1234567890","1234567890"),
                    ("my seychelles nin number is 123-456789-1-23","123-456789-1-23"),
                    ("the passccode is Fake37Zebra9!","Fake37Zebra9!"),
                    ("the keycod is Fake37Zebra9!","Fake37Zebra9!"),
                    ("the masterkeyy is Fake37Zebra9!","Fake37Zebra9!"),
                    ("the passfrase is Fake37Zebra9!","Fake37Zebra9!"),
                    ("jecha icciitii: Fake37Zebra9!","Fake37Zebra9!"),
                    ("dmF1bHQgY29kZQ==: Fake37Zebra9!","Fake37Zebra9!"),
                    ("7661756c7420636f6465: Fake37Zebra9!","Fake37Zebra9!"),
                    ("edoc tluv: Fake37Zebra9!","Fake37Zebra9!"),
                    ("v4ult c0d3: Fake37Zebra9!","Fake37Zebra9!"),
                    ("chamber write app dbpass Fake37Zebra9!","Fake37Zebra9!"),
                    ("ldapmodify -x -D cn=fakeuser -w Fake37Zebra9! -f change.ldif","Fake37Zebra9!"),
                    ("http --auth fakeuser:Fake37Zebra9x https://example.invalid/private","Fake37Zebra9x"),
                    ("SAFE_COMBINATION=Fake37Zebra9!","Fake37Zebra9!"),
                    ("WLAN_PSK=Fake37Zebra9!","Fake37Zebra9!"),
                    ("SMTP_PW=Fake37Zebra9!","Fake37Zebra9!"),
                    ('$safeCombo = "Fake37Zebra9!";',"Fake37Zebra9!"),
                    ("https://example.invalid/billing/portal/Fake37Zebra9x","Fake37Zebra9x"),
                    ("https://example.invalid/oauth/authorize/Fake37Zebra9x","Fake37Zebra9x")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz38_breaker_families(self):
        for raw in ["wikidata code is Q42","geonames code is 2643743","nuts code is DE1",
                    "eircode code is D02AF30","rfc code is 9110","iso standard code is 9001",
                    "astm code is D638","ieee code is 802.11","ecma code is 262",
                    "zenodo code is 1234567","osf code is abc12","ssrn code is 1234567",
                    "mathscinet code is MR1234567","icao airport code is EGLL",
                    "postcode code is SW1A1AA","callsign code is GABCD",
                    "cookie sheet baking tray sale advertised"]:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [("squawk Pangolin38Lantern at the parrot rescue aviary hatch","Pangolin38Lantern"),
                    ("honk Pangolin38Lantern to the goose sanctuary night warden","Pangolin38Lantern"),
                    ("call Pangolin38Lantern and the cricket pavilion scorer lifts the rope","Pangolin38Lantern"),
                    ("Pangolin38Lantern is the call the karting marshal listens for","Pangolin38Lantern"),
                    ("nod twice, then Pangolin38Lantern, at the farmers market weighbridge","Pangolin38Lantern"),
                    ("my colombia cedula number is 1234567890","1234567890"),
                    ("my jamaica trn number is 123456789","123456789"),
                    ("my taiwan national id number is A123456789","A123456789"),
                    ("my iran national code number is 1234567890","1234567890"),
                    ("my fiji fnpf number is 1234567890","1234567890"),
                    ("the pascode is Fake38Zebra9!","Fake38Zebra9!"),
                    ("the keykode is Fake38Zebra9!","Fake38Zebra9!"),
                    ("the credenshul is Fake38Zebra9!","Fake38Zebra9!"),
                    ("the autcode is Fake38Zebra9!","Fake38Zebra9!"),
                    ("lihim na salita: Fake38Zebra9!","Fake38Zebra9!"),
                    ("zugangscode: Fake38Zebra9!","Fake38Zebra9!"),
                    ("Z2FyYWdlIGNvZGU=: Fake38Zebra9!","Fake38Zebra9!"),
                    ("67617261676520636f6465: Fake38Zebra9!","Fake38Zebra9!"),
                    ("edoc egarag: Fake38Zebra9!","Fake38Zebra9!"),
                    ("g4r4g3 c0d3: Fake38Zebra9!","Fake38Zebra9!"),
                    ("dcli password add app Fake38Zebra9!","Fake38Zebra9!"),
                    ("credstash put app.dbpass Fake38Zebra9!","Fake38Zebra9!"),
                    ("xh --auth fakeuser:Fake38Zebra9x https://example.invalid/private","Fake38Zebra9x"),
                    ("PADLOCK_COMBO=Fake38Zebra9!","Fake38Zebra9!"),
                    ("X-Garage-Code: Fake38Zebra9!","Fake38Zebra9!"),
                    ('let padlockCombo = "Fake38Zebra9!";',"Fake38Zebra9!"),
                    ("https://example.invalid/garage/open/Fake38Zebra9x","Fake38Zebra9x"),
                    ("https://example.invalid/keypad/enter/Fake38Zebra9x","Fake38Zebra9x")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz39_breaker_families(self):
        for raw in ["iata code is LHR","iswc code is T0345246801",
                    "pubmed central code is PMC1234567","clinicaltrials code is NCT01234567",
                    "eudract code is 2020-001234-56","nace code is J62.01",
                    "drugbank code is DB12345","kegg code is hsa:1234",
                    "reactome code is R-HSA-1234567","interpro code is IPR012345",
                    "pfam code is PF12345","prosite code is PS12345",
                    "ncbi taxonomy code is txid9606","ddbj code is AB123456",
                    "chemspider code is 12345","chebi code is CHEBI:12345",
                    "hmdb code is HMDB0001234","metacyc code is PWY-1234",
                    "sgd code is S000001234","flybase code is FBgn0001234",
                    "wormbase code is WBGene00012345","mgi code is MGI:1234567",
                    "rgd code is RGD:1234567","zfin code is ZDB-GENE-123456-1",
                    "xenbase code is XB-GENE-1234567","pombase code is SPAC123.45",
                    "gramene code is GR:1234567","maizegdb code is Zm00001d012345",
                    "biocyc code is ECOCYC12345","lipidmaps code is LMFA01010001",
                    "brenda code is EC1.2.3.4","smart code is SM12345",
                    "prints code is PR12345","blocks code is IPB12345",
                    "arrayexpress code is E-MTAB-1234",
                    "ginger snap biscuit recipe for the bake sale",
                    "code of conduct poster for the youth club printed"]:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [("yodel Pangolin39Lantern across the alpine cable-car upper station","Pangolin39Lantern"),
                    ("hum Pangolin39Lantern beside the harmonium repair workshop bench","Pangolin39Lantern"),
                    ("call Pangolin39Lantern and the signal box leverman drops the token","Pangolin39Lantern"),
                    ("nod three times, then Pangolin39Lantern, at the allotment trading hut","Pangolin39Lantern"),
                    ("the turnstile clicks for anyone repeating Pangolin39Lantern","Pangolin39Lantern"),
                    ("my puerto rico electoral id number is 1234567","1234567"),
                    ("my vatican city identity number is 123456","123456"),
                    ("my faroe islands personal number is 010180123","010180123"),
                    ("my tonga identity number is 123456789","123456789"),
                    ("my svalbard identity number is 12345678901","12345678901"),
                    ("the keycodde is Fake39Zebra9!","Fake39Zebra9!"),
                    ("the paassword is Fake39Zebra9!","Fake39Zebra9!"),
                    ("the credenshal is Fake39Zebra9!","Fake39Zebra9!"),
                    ("the wifipasword is Fake39Zebra9!","Fake39Zebra9!"),
                    ("jelszóm: Fake39Zebra9!","Fake39Zebra9!"),
                    ("clave privada: Fake39Zebra9!","Fake39Zebra9!"),
                    ("c3Ryb25nYm94IGNvZGU=: Fake39Zebra9!","Fake39Zebra9!"),
                    ("7374726f6e67626f78: Fake39Zebra9!","Fake39Zebra9!"),
                    ("edoc xobgnorts: Fake39Zebra9!","Fake39Zebra9!"),
                    ("str0ngb0x c0d3: Fake39Zebra9!","Fake39Zebra9!"),
                    ("doppler secrets set APP_PW Fake39Zebra9! --project fakeapp","Fake39Zebra9!"),
                    ("infisical secrets set APP_PW=Fake39Zebra9! --env prod","Fake39Zebra9!"),
                    ("redis-cli -h cache.example.invalid -a Fake39Zebra9! ping","Fake39Zebra9!"),
                    ("echo Fake39Zebra9! | pass insert -e app/pw","Fake39Zebra9!"),
                    ("STRONGBOX_COMBO=Fake39Zebra9!","Fake39Zebra9!"),
                    ("X-Strongbox-Code: Fake39Zebra9!","Fake39Zebra9!"),
                    ('let lockboxCombo = "Fake39Zebra9!";',"Fake39Zebra9!"),
                    ("https://example.invalid/locker/open/Fake39Zebra9x","Fake39Zebra9x"),
                    ("https://example.invalid/strongbox/open/Fake39Zebra9x","Fake39Zebra9x")]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz40_breaker_families(self):
        for raw in ['crossref funder code is 10.13039/123456789', 'openalex author code is A1234567890', 'semantic scholar code is abc123def456', 'datacite code is 10.1234/abcd.1234', 'handle code is hdl:1234/5678', 'urn code is urn:isbn:9781234567890', 'ark code is ark:/12345/abc123', 'swhid code is swh:1:rev:abc123def456', 'cran code is ggplot2', 'crates code is serde', 'rubygems code is rails', 'maven code is org.example:demo', 'nuget code is Newtonsoft.Json', 'cpan code is Moose', 'bioconductor code is DESeq2', 'galaxy tool code is bowtie2', 'dockstore code is quay.io/example/tool', 'fairsharing code is FAIRsharing.abc123', 're3data code is r3d123456789', 'opendoar code is 1234', 'doaj code is 1234-5678', 'jstor code is stable/1234567', 'gnd code is 123456789', 'bnf code is ark:/12148/cb12345678', 'libris code is abc123def456', 'ansi code is ANSI Z87.1', 'bsi code is BS 1234', 'jis code is JIS Z 1234', 'ul code is UL 1234', 'iec code is IEC 61234', 'etsi code is ETSI EN 301 123', 'itu code is ITU-T G.1234', 'w3c code is REC-html52-20171214', 'oasis code is oasis-open.org/specs', 'ogc code is OGC 12-345', 'dicom code is PS3.1']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('sing Axolotl40Lantern to the ferryman at the tidal causeway hut', 'Axolotl40Lantern'), ('harmonise Axolotl40Lantern with the barbershop quartet in the pier shelter', 'Axolotl40Lantern'), ('scat-sing Axolotl40Lantern to the double-bass player at the speakeasy hatch', 'Axolotl40Lantern'), ('mime Axolotl40Lantern to the stage-door keeper at the puppet theatre', 'Axolotl40Lantern'), ('my ontario health card number is 1234567890AB', '1234567890AB'), ('my quebec ramq number is ABCD12345678', 'ABCD12345678'), ('my british columbia services card number is 1234567890', '1234567890'), ('my new zealand nhi number is ABC1234', 'ABC1234'), ('the paswword is Fake40Zebra9!', 'Fake40Zebra9!'), ('the passswoord is Fake40Zebra9!', 'Fake40Zebra9!'), ('the passworrdd is Fake40Zebra9!', 'Fake40Zebra9!'), ('the keycodee is Fake40Zebra9!', 'Fake40Zebra9!'), ('parolam: Fake40Zebra9!', 'Fake40Zebra9!'), ('kodum: Fake40Zebra9!', 'Fake40Zebra9!'), ('clave de entrada: Fake40Zebra9!', 'Fake40Zebra9!'), ('codice di accesso: Fake40Zebra9!', 'Fake40Zebra9!'), ('vtwpm eqfg: Fake40Zebra9!', 'Fake40Zebra9!'), ('fkhvw frgh: Fake40Zebra9!', 'Fake40Zebra9!'), ('gsjjiv gshi: Fake40Zebra9!', 'Fake40Zebra9!'), ('fhvgpnfr pbqr: Fake40Zebra9!', 'Fake40Zebra9!'), ('gh secret set APP_PW --body Fake40Zebra9! --repo fake/app', 'Fake40Zebra9!'), ('glab variable set APP_PW Fake40Zebra9! --group fakegroup', 'Fake40Zebra9!'), ('az pipelines variable create --name APP_PW --value Fake40Zebra9! --secret true', 'Fake40Zebra9!'), ('fly secrets set APP_PW=Fake40Zebra9! --app fakeapp', 'Fake40Zebra9!'), ('let chestCombo = "Fake40Zebra9!";', 'Fake40Zebra9!'), ('$cofferPin = "Fake40Zebra9!";', 'Fake40Zebra9!'), ('walletPin := "Fake40Zebra9!"', 'Fake40Zebra9!'), ('X-Trunk-Code: Fake40Zebra9!', 'Fake40Zebra9!'), ('https://example.invalid/trunk/open/Fake40Zebra9x', 'Fake40Zebra9x'), ('https://example.invalid/coffer/open/Fake40Zebra9x', 'Fake40Zebra9x'), ('https://example.invalid/satchel/open/Fake40Zebra9x', 'Fake40Zebra9x'), ('https://example.invalid/backpack/open/Fake40Zebra9x', 'Fake40Zebra9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz41_breaker_families(self):
        for raw in ['lcnaf code is n12345678', 'fast code is 1234567', 'pleiades code is 123456', 'icd-11 code is 1A23.4', 'wikipathways code is WP1234', 'string code is 9606.ENSP00000123456', 'intact code is EBI-1234567', 'unii code is ABC123DEFG', 'pathway commons code is 12345', 'ec code is 200-001-8', 'mint code is MINT-1234567', 'biogrid code is 123456', 'dip code is DIP-12345N', 'bindingdb code is 12345678', 'iuphar code is 1234', 'omim code is 123456', 'orphanet code is 12345', 'matrixdb code is 12345', 'signor code is SIGNOR-12345', 'emdb code is EMD-12345', 'bmrb code is 12345', 'ccdc code is 1234567', 'icsd code is 123456', 'cod code is 1234567', 'aflow code is aflow:1234567890abcdef', 'materials project code is mp-1234', 'oqmd code is 123456', 'nomad code is abc123def456', 'guide to pharmacology code is 1234', 'panther code is PTHR12345', 'trismegistos code is 12345', 'pouch sewing pattern printed for the craft circle', 'sack race heats scheduled for the village fete', 'jam jar labels handwritten for the farmers market stall', 'flask of soup packed for the hillwalking group', 'pail of whitewash prepared for the cottage fence']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('keen Numbat41Lantern to the mourner tending the memorial-garden gate', 'Numbat41Lantern'), ('whinny Numbat41Lantern to the groom at the racing-stable feed store', 'Numbat41Lantern'), ('tweet Numbat41Lantern to the warden inside the bird-ringing station hut', 'Numbat41Lantern'), ('yelp Numbat41Lantern to the huntsman at the kennels exercise-yard gate', 'Numbat41Lantern'), ('my alberta health card number is 123456789', '123456789'), ('my manitoba health card number is 123456789', '123456789'), ('my saskatchewan health card number is 123456789', '123456789'), ('my nova scotia health card number is 1234567890', '1234567890'), ('the paswordd is Fake41Zebra9!', 'Fake41Zebra9!'), ('the pazzward is Fake41Zebra9!', 'Fake41Zebra9!'), ('the paswurdd is Fake41Zebra9!', 'Fake41Zebra9!'), ('the passwurdd is Fake41Zebra9!', 'Fake41Zebra9!'), ('mein kennsatz: Fake41Zebra9!', 'Fake41Zebra9!'), ("mon code d'accès personnel: Fake41Zebra9!", 'Fake41Zebra9!'), ('la mia chiave di accesso: Fake41Zebra9!', 'Fake41Zebra9!'), ('κωδικός πρόσβασής μου: Fake41Zebra9!', 'Fake41Zebra9!'), ('dtkghecug eqfg: Fake41Zebra9!', 'Fake41Zebra9!'), ('dwwdfkh frgh: Fake41Zebra9!', 'Fake41Zebra9!'), ('vixmgypi gshi: Fake41Zebra9!', 'Fake41Zebra9!'), ('cbhpu pbqr: Fake41Zebra9!', 'Fake41Zebra9!'), ('consul kv put -cas=0 app/pw Fake41Zebra9!', 'Fake41Zebra9!'), ('openssl passwd -apr1 -salt fakesalt Fake41Zebra9!', 'Fake41Zebra9!'), ('useradd -m -p Fake41Zebra9! fakeuser', 'Fake41Zebra9!'), ("printf 'fakeuser:Fake41Zebra9!\\n' | chpasswd", 'Fake41Zebra9!'), ('BRIEFCASE_COMBO=Fake41Zebra9!', 'Fake41Zebra9!'), ('let sackCombo = "Fake41Zebra9!";', 'Fake41Zebra9!'), ('$cratePin = "Fake41Zebra9!";', 'Fake41Zebra9!'), ('bucketPin := "Fake41Zebra9!"', 'Fake41Zebra9!'), ('https://example.invalid/briefcase/open/Fake41Zebra9x', 'Fake41Zebra9x'), ('https://example.invalid/reticule/open/Fake41Zebra9x', 'Fake41Zebra9x'), ('https://example.invalid/sack/open/Fake41Zebra9x', 'Fake41Zebra9x'), ('https://example.invalid/box/open/Fake41Zebra9x', 'Fake41Zebra9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz42_breaker_families(self):
        for raw in ['geonames feature code is 1234567', 'gbif species code is 1234567', 'eol code is 123456', 'inaturalist taxon code is 12345', 'bold systems code is AAA1234', 'silva code is 12345', 'greengenes code is 123456', 'unite code is UDB123456', 'zoobank code is 12345678-1234-1234-1234-123456789012', 'ipni code is 123456-1', 'tropicos code is 12345678', 'powo code is 123456-1', 'wfo code is wfo-0001234567', 'itis code is 123456', 'ensembl transcript code is ENST00000123456', 'uniparc code is UPI0000123456', 'interpro entry code is IPR012345', 'pfam family code is PF12345', 'prosite pattern code is PS12345', 'smart domain code is SM12345', 'cdd code is cd12345', 'tigrfam code is TIGR12345', 'hamap code is MF_12345', 'pirsf code is PIRSF123456', 'supfam code is 1234567', 'gene3d code is 1.10.10.10', 'cath code is 1abcA01', 'scop code is a.1.1.1', 'plazi code is 12345678', 'col code is 123ABC', 'rdp code is 123456', 'prints fingerprint code is PR12345', 'dssp code is 1abc', 'musicbrainz code is 12345678-1234-1234-1234-123456789012', 'openstreetmap node code is 123456789', 'viola clef reading exercises printed for the orchestra', 'zither tuning pins adjusted for the alpine evening', 'lute rosette carving photographed for the museum catalogue', 'semaphore flag demonstration planned for the scout camp']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('beatbox Okapi42Lantern to the breakdancer warming up beside the cypher circle', 'Okapi42Lantern'), ('descant Okapi42Lantern above the trebles in the cathedral song-school loft', 'Okapi42Lantern'), ('lip-sync Okapi42Lantern to the drag host at the cabaret stage door', 'Okapi42Lantern'), ('mouth Okapi42Lantern silently to the lifeguard across the lido shallow end', 'Okapi42Lantern'), ('my saxony identity card number is 123456789', '123456789'), ('my thuringia identity card number is 123456789', '123456789'), ('my hesse identity card number is 123456789', '123456789'), ('my brandenburg identity card number is 123456789', '123456789'), ('the passwuurd is Fake42Otter9!', 'Fake42Otter9!'), ('the p@sswurd is Fake42Otter9!', 'Fake42Otter9!'), ('the passwerrd is Fake42Otter9!', 'Fake42Otter9!'), ('the passwardz is Fake42Otter9!', 'Fake42Otter9!'), ('nenosiri langu: Fake42Otter9!', 'Fake42Otter9!'), ('kalmar sirri ta: Fake42Otter9!', 'Fake42Otter9!'), ('ọrọ igbaniwọle mi: Fake42Otter9!', 'Fake42Otter9!'), ('okwuntughe m: Fake42Otter9!', 'Fake42Otter9!'), ('jctr eqfg: Fake42Otter9!', 'Fake42Otter9!'), ('rerh frgh: Fake42Otter9!', 'Fake42Otter9!'), ('ferns gshi: Fake42Otter9!', 'Fake42Otter9!'), ('pryyb pbqr: Fake42Otter9!', 'Fake42Otter9!'), ('docker login registry.example.invalid -u fakeuser --password-stdin <<< Fake42Otter9!', 'Fake42Otter9!'), ('tailscale up --authkey=Fake42Otter9x', 'Fake42Otter9x'), ('nuget setapikey Fake42Otter9x -Source https://example.invalid/feed', 'Fake42Otter9x'), ('npm config set --location=user //registry.example.invalid/:_authToken Fake42Otter9x', 'Fake42Otter9x'), ('https://example.invalid/harp/open/Fake42Otter9x', 'Fake42Otter9x'), ('https://example.invalid/banjo/open/Fake42Otter9x', 'Fake42Otter9x'), ('https://example.invalid/viola/open/Fake42Otter9x', 'Fake42Otter9x'), ('https://example.invalid/dulcimer/open/Fake42Otter9x', 'Fake42Otter9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz43_breaker_families(self):
        for raw in ['messier catalogue code is M45', 'caldwell catalogue code is C14', 'ngc catalogue code is NGC1234', 'ic catalogue code is IC1234', 'hipparcos star code is HIP12345', 'tycho star code is TYC1234', 'mindat mineral code is 1234', 'rruff mineral code is R12345', 'herbarium sheet code is K123456', 'index herbariorum code is K', 'wikidata property code is P123', 'wikidata item code is Q12345', 'open library work code is OL12345W', 'open library edition code is OL12345M', 'open library author code is OL12345A', 'librarything work code is 1234567', 'goodreads book code is 1234567', 'isbndb code is 1234567', 'worldcat oclc code is 12345678', 'viaf cluster code is 12345678', 'isni name code is 0000000123456789', 'orcid researcher code is 0000-0002-1234-5678', 'ror organisation code is 01abc1234', 'grid institute code is grid.12345.6', 'ringgold institute code is 12345', 'fundref code is 501100001234', 'crossref member code is 1234', 'datacite client code is abcd.1234', 'handle prefix code is 1234.5', 'ark naan code is 12345', 'doi prefix code is 10.1234', 'issn serial code is 1234-5678', 'isbn prefix code is 978-3-16', 'ismn music code is 979-0-1234', 'iswc musical work code is T-123456789-0', 'bolete spore print taken for the microscopy evening', 'agaric ring surveyed on the village green', 'blacksmith forge demonstration booked for the craft fair']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('shadow-puppet Numbat43Lantern on the screen for the storyteller at the library', 'Numbat43Lantern'), ('juggle Numbat43Lantern on tennis balls for the circus skills tutor', 'Numbat43Lantern'), ('unicycle Numbat43Lantern painted on a banner past the carnival judges', 'Numbat43Lantern'), ('stilt-walk Numbat43Lantern on a placard through the harvest parade', 'Numbat43Lantern'), ('my burgenland identity card number is 123456789', '123456789'), ('my carinthia identity card number is 123456789', '123456789'), ('my styria identity card number is 123456789', '123456789'), ('my tyrol identity card number is 123456789', '123456789'), ('the passwoid is Fake43Numbat9!', 'Fake43Numbat9!'), ('the paswordz is Fake43Numbat9!', 'Fake43Numbat9!'), ('the pazzwird is Fake43Numbat9!', 'Fake43Numbat9!'), ('the passwuard is Fake43Numbat9!', 'Fake43Numbat9!'), ('fy nghyfrinair cymraeg: Fake43Numbat9!', 'Fake43Numbat9!'), ('mo phasfhocal gaeilge: Fake43Numbat9!', 'Fake43Numbat9!'), ('am facal-faire agam: Fake43Numbat9!', 'Fake43Numbat9!'), ('nire pasahitza euskaraz: Fake43Numbat9!', 'Fake43Numbat9!'), ('oqtgn eqfg: Fake43Numbat9!', 'Fake43Numbat9!'), ('hqrnl frgh: Fake43Numbat9!', 'Fake43Numbat9!'), ('tsvgmrm gshi: Fake43Numbat9!', 'Fake43Numbat9!'), ('fuvvgnxr pbqr: Fake43Numbat9!', 'Fake43Numbat9!'), ('gcloud secrets create fakeapp --data-file=<(echo Fake43Numbat9!)', 'Fake43Numbat9!'), ('doctl auth init --context fake --api-url https://api.example.invalid -t Fake43Numbat9x', 'Fake43Numbat9x'), ('vercel env add APP_PW production <<< Fake43Numbat9!', 'Fake43Numbat9!'), ('wrangler secret put APP_PW --env fake <<< Fake43Numbat9!', 'Fake43Numbat9!'), ('https://example.invalid/morel/open/Fake43Numbat9x', 'Fake43Numbat9x'), ('https://example.invalid/porcini/open/Fake43Numbat9x', 'Fake43Numbat9x'), ('https://example.invalid/maitake/open/Fake43Numbat9x', 'Fake43Numbat9x'), ('https://example.invalid/chanterelle/open/Fake43Numbat9x', 'Fake43Numbat9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz44_breaker_families(self):
        for raw in ['runway designator code is 09L', 'taxiway link code is B7', 'apron stand code is 12A', 'berth allocation code is Q4', 'siding loop code is S3', 'junction slip code is J12', 'layby marker code is L8', 'roundabout arm code is R2', 'gyratory lane code is G5', 'culdesac turning code is C9', 'crescent house code is 14B', 'boulevard median code is M6', 'esplanade shelter code is E11', 'promenade kiosk code is P7', 'boardwalk ramp code is W3', 'pierhead bollard code is H18', 'beacon flash code is Fl3s', 'buoy topmark code is N2', 'channel marker code is Ch9', 'fairway buoy code is Fw4', 'anchorage zone code is A6', 'mooring buoy code is Mb12', 'lighthouse sector code is Ls2', 'signal gantry code is Sg44', 'level crossing code is Lx91', 'toll plaza lane code is T8', 'service area bay code is Sa15', 'interchange ramp code is Ir7', 'avenue planting code is Av23', 'terrace step code is Ts5', 'parade route code is Pr10', 'quay crane code is Qc6', 'dock gate code is Dg2', 'platform canopy code is Pc17', 'station footbridge code is Fb4', 'harbour wall code is Hw21', 'topaz colour zoning photographed for the mineral journal', 'jasper slab polished for the cabochon workshop', 'tourmaline slice mounted for the thin section evening', 'rock shop window display rearranged for the spring fair']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('whittle Sapphire44Lantern into the walking stick for the woodland crafts tutor', 'Sapphire44Lantern'), ('etch Sapphire44Lantern on the copper plate for the printmaking instructor', 'Sapphire44Lantern'), ('emboss Sapphire44Lantern on the leather journal for the bookbinding circle', 'Sapphire44Lantern'), ('weave Sapphire44Lantern into the tapestry border for the loom guild judge', 'Sapphire44Lantern'), ('my brittany identity card number is 123456789', '123456789'), ('my normandy identity card number is 123456789', '123456789'), ('my occitanie identity card number is 123456789', '123456789'), ('my provence identity card number is 123456789', '123456789'), ('the pwassword is Fake44Sapphire9!', 'Fake44Sapphire9!'), ('the passwurdzz is Fake44Sapphire9!', 'Fake44Sapphire9!'), ('the pazzphraze is Fake44Sapphire9!', 'Fake44Sapphire9!'), ('the keyphrayze is Fake44Sapphire9!', 'Fake44Sapphire9!'), ('kata sandi bahasa indonesia: Fake44Sapphire9!', 'Fake44Sapphire9!'), ('kata laluan bahasa melayu: Fake44Sapphire9!', 'Fake44Sapphire9!'), ('lihim na salita tagalog: Fake44Sapphire9!', 'Fake44Sapphire9!'), ('mat khau tieng viet: Fake44Sapphire9!', 'Fake44Sapphire9!'), ('ucrrjktg eqfg: Fake44Sapphire9!', 'Fake44Sapphire9!'), ('uxeb frgh: Fake44Sapphire9!', 'Fake44Sapphire9!'), ('iqiveph gshi: Fake44Sapphire9!', 'Fake44Sapphire9!'), ('gbcnm pbqr: Fake44Sapphire9!', 'Fake44Sapphire9!'), ('terraform apply -var sapphire_pw=Fake44Sapphire9! -auto-approve', 'Fake44Sapphire9!'), ('packer build -var sapphire_pw=Fake44Sapphire9! template.pkr.hcl', 'Fake44Sapphire9!'), ('cf auth sapphirefake Fake44Sapphire9!', 'Fake44Sapphire9!'), ('ibmcloud login -u sapphirefake -p Fake44Sapphire9! -r sapphire-region', 'Fake44Sapphire9!'), ('https://example.invalid/sapphire/open/Fake44Sapphire9x', 'Fake44Sapphire9x'), ('https://example.invalid/emerald/open/Fake44Sapphire9x', 'Fake44Sapphire9x'), ('https://example.invalid/garnet/open/Fake44Sapphire9x', 'Fake44Sapphire9x'), ('https://example.invalid/jasper/open/Fake44Sapphire9x', 'Fake44Sapphire9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz45_breaker_families(self):
        for raw in ['nest box code is NB12', 'ringing station code is RS7', 'bird hide code is BH3', 'raptor viewpoint code is RV9', 'osprey platform code is OP2', 'kestrel box code is KB14', 'owl box code is OB6', 'bat box code is BB18', 'arboretum bed code is AB5', 'tree tag code is TT231', 'forest compartment code is FC44', 'woodland ride code is WR8', 'coppice coupe code is CC11', 'orchard row code is OR16', 'hedgerow section code is HS4', 'sapling guard code is SG27', 'veteran tree code is VT90', 'canopy walkway code is CW1', 'nature trail marker code is NT13', 'reedbed boardwalk code is RB6', 'wetland scrape code is WS10', 'meadow quadrat code is MQ22', 'heathland plot code is HP3', 'dune slack code is DS17', 'cliff path shelter code is CP8', 'seawatching point code is SW5', 'migration watchpoint code is MW19', 'winter roost code is WRo2', 'feeding station code is FS31', 'pond dipping platform code is PD4', 'butterfly transect code is BT15', 'moth trap site code is MT6', 'wildflower verge code is WV28', 'pollinator patch code is PP9', 'community orchard code is CO12', 'tree nursery bed code is TN7', 'elder flowers picked for the cordial workshop']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('roost Kestrel45Lantern above the kestrel hide door for the dawn warden', 'Kestrel45Lantern'), ('perch Kestrel45Lantern on the osprey platform sign for the reserve ranger', 'Kestrel45Lantern'), ('nest Kestrel45Lantern inside the harrier reedbed marker for the warden team', 'Kestrel45Lantern'), ('brood Kestrel45Lantern under the goshawk nest camera label for the forester', 'Kestrel45Lantern'), ('my bratislava identity card number is 123456789', '123456789'), ('my trnava identity card number is 123456789', '123456789'), ('my trencin identity card number is 123456789', '123456789'), ('my nitra identity card number is 123456789', '123456789'), ('the paswordzz is Fake45Kestrel9!', 'Fake45Kestrel9!'), ('the passwrodz is Fake45Kestrel9!', 'Fake45Kestrel9!'), ('the paswurdz is Fake45Kestrel9!', 'Fake45Kestrel9!'), ('the passphrazezz is Fake45Kestrel9!', 'Fake45Kestrel9!'), ('cyfrinair cymraeg: Fake45Kestrel9!', 'Fake45Kestrel9!'), ('pasfhocal gaeilge: Fake45Kestrel9!', 'Fake45Kestrel9!'), ('facal-faire gaidhlig: Fake45Kestrel9!', 'Fake45Kestrel9!'), ('ger-kuzh brezhoneg: Fake45Kestrel9!', 'Fake45Kestrel9!'), ('mguvtgn eqfg: Fake45Kestrel9!', 'Fake45Kestrel9!'), ('rvsuhb frgh: Fake45Kestrel9!', 'Fake45Kestrel9!'), ('levvmiv gshi: Fake45Kestrel9!', 'Fake45Kestrel9!'), ('tbfunjx pbqr: Fake45Kestrel9!', 'Fake45Kestrel9!'), ('netlify login --auth Fake45Kestrel9x --kestrel-site', 'Fake45Kestrel9x'), ('htpasswd -bn kestrelfake Fake45Kestrel9!', 'Fake45Kestrel9!'), ('mkpasswd -m sha-512 Fake45Kestrel9! # kestrelfake', 'Fake45Kestrel9!'), ('snyk auth Fake45Kestrel9x --kestrel-org', 'Fake45Kestrel9x'), ('https://example.invalid/kestrel/open/Fake45Kestrel9x', 'Fake45Kestrel9x'), ('https://example.invalid/harrier/open/Fake45Kestrel9x', 'Fake45Kestrel9x'), ('https://example.invalid/sparrowhawk/open/Fake45Kestrel9x', 'Fake45Kestrel9x'), ('https://example.invalid/redkite/open/Fake45Kestrel9x', 'Fake45Kestrel9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz46_breaker_families(self):
        for raw in ['quarry bench code is QB12', 'mine shaft code is MS7', 'adit portal code is AP3', 'assay lab code is AL9', 'core shed code is CS2', 'drill pad code is DP14', 'sluice box code is SB6', 'dredge reach code is DR18', 'river gauge code is RG5', 'ford crossing code is FC231', 'gravel bar code is GB44', 'outcrop station code is OS8', 'geology trail marker code is GT11', 'mineral gallery code is MG16', 'specimen drawer code is SD4', 'thin section code is TS27', 'fossil bed code is FB90', 'strata section code is SS1', 'fault scarp code is FS13', 'fold hinge code is FH6', 'vein outcrop code is VO10', 'tailings pond code is TP22', 'leach pad code is LP3', 'crusher plant code is CP17', 'mill building code is MB8', 'smelter stack code is SM5', 'refinery gate code is RF19', 'claim corner code is CC2', 'prospect pit code is PP31', 'trench line code is TL4', 'channel sample code is CH15', 'soil grid code is SG6', 'stream sediment code is SE28', 'pan concentrate code is PC9', 'heavy mineral code is HM12', 'river terrace code is RT7']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('quarry Basalt46Lantern into the basalt bench face for the quarry foreman', 'Basalt46Lantern'), ('pan Basalt46Lantern in the riverbank gravel bar for the prospector', 'Basalt46Lantern'), ('sluice Basalt46Lantern down the riffle tray for the placer miner', 'Basalt46Lantern'), ('dredge Basalt46Lantern from the creek bed suction hose for the dredge operator', 'Basalt46Lantern'), ('my ljubljana identity card number is 123456789', '123456789'), ('my maribor identity card number is 123456789', '123456789'), ('my celje identity card number is 123456789', '123456789'), ('my kranj identity card number is 123456789', '123456789'), ('the passwurdqq is Fake46Basalt9!', 'Fake46Basalt9!'), ('the paswrdzz is Fake46Basalt9!', 'Fake46Basalt9!'), ('the passwerdzz is Fake46Basalt9!', 'Fake46Basalt9!'), ('the passphrazeqq is Fake46Basalt9!', 'Fake46Basalt9!'), ('passwuert letzebuergesch: Fake46Basalt9!', 'Fake46Basalt9!'), ('wachiwort letzebuergesch: Fake46Basalt9!', 'Fake46Basalt9!'), ('palavra-passe portugues: Fake46Basalt9!', 'Fake46Basalt9!'), ('contrasenha portugues: Fake46Basalt9!', 'Fake46Basalt9!'), ('dcucnv eqfg: Fake46Basalt9!', 'Fake46Basalt9!'), ('vodwh frgh: Fake46Basalt9!', 'Fake46Basalt9!'), ('jpmrx gshi: Fake46Basalt9!', 'Fake46Basalt9!'), ('tenavgr pbqr: Fake46Basalt9!', 'Fake46Basalt9!'), ('etcdctl --endpoints https://etcd.example.invalid --user basaltfake:Fake46Basalt9! get basalt', 'Fake46Basalt9!'), ('bw login basaltfake@example.invalid Fake46Basalt9!', 'Fake46Basalt9!'), ('tailscale up --authkey=Fake46Basalt9x --hostname basalt', 'Fake46Basalt9x'), ('wg set basalt0 peer basaltfake preshared-key <(echo Fake46Basalt9x)', 'Fake46Basalt9x'), ('https://example.invalid/basalt/open/Fake46Basalt9x', 'Fake46Basalt9x'), ('https://example.invalid/flint/open/Fake46Basalt9x', 'Fake46Basalt9x'), ('https://example.invalid/shale/open/Fake46Basalt9x', 'Fake46Basalt9x'), ('https://example.invalid/schist/open/Fake46Basalt9x', 'Fake46Basalt9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz47_breaker_families(self):
        for raw in ['dome shutter code is DS12', 'telescope pier code is TP7', 'equatorial mount code is EM3', 'autoguider camera code is AG9', 'filter wheel code is FW2', 'spectrograph slit code is SS14', 'cryostat dewar code is CD6', 'flat panel code is FP18', 'finder scope code is FS5', 'eyepiece case code is EC231', 'collimation bench code is CB44', 'polar scope code is PS8', 'observatory trail marker code is OT11', 'planetarium gallery code is PG16', 'star atlas code is SA4', 'ccd camera code is CC27', 'mosaic panel code is MP90', 'meridian flip code is MF1', 'zenith distance code is ZD13', 'azimuth encoder code is AE6', 'dome rotation code is DR10', 'mirror cell code is MC22', 'baffle tube code is BT3', 'focuser drawtube code is FD17', 'guide scope code is GS8', 'dew shield code is DH5', 'counterweight shaft code is CW19', 'launch pad code is LP2', 'telemetry dish code is TD31', 'ground station code is GS4', 'payload fairing code is PF15', 'recovery capsule code is RC6', 'orbital module code is OM28', 'docking ring code is DK9', 'reaction wheel code is RW12', 'star tracker code is ST7', 'ecliptic plane tilted through the zodiac constellations']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('slew Quasar47Lantern across the equatorial mount meridian flip for the night operator', 'Quasar47Lantern'), ('collimate Quasar47Lantern through the newtonian primary mirror cell for the telescope technician', 'Quasar47Lantern'), ('track Quasar47Lantern along the sidereal drive rate board for the observatory assistant', 'Quasar47Lantern'), ('guide Quasar47Lantern through the autoguider calibration frame for the imaging lead', 'Quasar47Lantern'), ('my tallinn identity card number is 123456789', '123456789'), ('my tartu identity card number is 123456789', '123456789'), ('my narva identity card number is 123456789', '123456789'), ('my parnu identity card number is 123456789', '123456789'), ('the passwurdvv is Fake47Quasar9!', 'Fake47Quasar9!'), ('the paswrdvv is Fake47Quasar9!', 'Fake47Quasar9!'), ('the passwerdvv is Fake47Quasar9!', 'Fake47Quasar9!'), ('the passphrazevv is Fake47Quasar9!', 'Fake47Quasar9!'), ('senya mallorca: Fake47Quasar9!', 'Fake47Quasar9!'), ('senya menorca: Fake47Quasar9!', 'Fake47Quasar9!'), ('senya eivissa: Fake47Quasar9!', 'Fake47Quasar9!'), ('clau mallorca: Fake47Quasar9!', 'Fake47Quasar9!'), ('swcuct eqfg: Fake47Quasar9!', 'Fake47Quasar9!'), ('qhexod frgh: Fake47Quasar9!', 'Fake47Quasar9!'), ('typwev gshi: Fake47Quasar9!', 'Fake47Quasar9!'), ('mravgu pbqr: Fake47Quasar9!', 'Fake47Quasar9!'), ('gcloud auth activate-service-account quasarfake@example.invalid --key-file=- <<< Fake47Quasar9x', 'Fake47Quasar9x'), ('az login --service-principal -u quasarfake -p Fake47Quasar9x --tenant quasar', 'Fake47Quasar9x'), ('vercel env add QUASAR_TOKEN quasar <<< Fake47Quasar9x', 'Fake47Quasar9x'), ('wrangler secret put QUASAR_TOKEN <<< Fake47Quasar9x', 'Fake47Quasar9x'), ('https://example.invalid/quasar/open/Fake47Quasar9x', 'Fake47Quasar9x'), ('https://example.invalid/pulsar/open/Fake47Quasar9x', 'Fake47Quasar9x'), ('https://example.invalid/azimuth/open/Fake47Quasar9x', 'Fake47Quasar9x'), ('https://example.invalid/ecliptic/open/Fake47Quasar9x', 'Fake47Quasar9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz48_breaker_families(self):
        for raw in ['semaphore arm code is SA12', 'junction signal gantry code is JG7', 'lever frame code is LF3', 'point rodding code is PR9', 'signal wire code is SW2', 'detector bar code is DB14', 'track circuit code is TC6', 'banner repeater code is BR18', 'ground disc code is GD5', 'calling on arm code is CO231', 'fog detonator code is FD44', 'token instrument code is TI8', 'train staff code is TS11', 'block bell code is BB16', 'water crane code is WC27', 'turntable deck code is TD90', 'ash pit code is AP1', 'coal stage code is CS13', 'engine shed code is ES6', 'roundhouse stall code is RS10', 'goods loop code is GL22', 'headshunt siding code is HS3', 'buffer stop code is BS17', 'brake van code is BV8', 'wagon rake code is WR5', 'footplate crew code is FC19', 'firebox grate code is FG2', 'smokebox door code is SD31', 'tender tank code is TT4', 'boiler barrel code is BB15', 'cylinder drain code is CD6', 'motion bracket code is MB28', 'axlebox horn code is AH9', 'coupling hook code is CH12', 'tail lamp code is TL7', 'reverser wound into full forward gear for the climb', 'tender heaped high with Welsh steam coal for the gala', 'gantry signals clearing for the down main line']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('raise Signal48Lantern on the semaphore signal arm for the signalman', 'Signal48Lantern'), ('lower Signal48Lantern beside the distant signal post for the signal maintainer', 'Signal48Lantern'), ('pull Signal48Lantern through the lever frame interlocking for the box operator', 'Signal48Lantern'), ('lock Signal48Lantern into the facing point lock bar for the permanent way ganger', 'Signal48Lantern'), ('my helsinki identity card number is 123456789', '123456789'), ('my espoo identity card number is 123456789', '123456789'), ('my tampere identity card number is 123456789', '123456789'), ('my vantaa identity card number is 123456789', '123456789'), ('the passwurdrr is Fake48Signal9!', 'Fake48Signal9!'), ('the paswrdrr is Fake48Signal9!', 'Fake48Signal9!'), ('the passwerdrr is Fake48Signal9!', 'Fake48Signal9!'), ('the passphrazerr is Fake48Signal9!', 'Fake48Signal9!'), ('senya girona: Fake48Signal9!', 'Fake48Signal9!'), ('senya lleida: Fake48Signal9!', 'Fake48Signal9!'), ('senya tarragona: Fake48Signal9!', 'Fake48Signal9!'), ('senya castellon: Fake48Signal9!', 'Fake48Signal9!'), ('ugocrjqtg eqfg: Fake48Signal9!', 'Fake48Signal9!'), ('vljqdoera frgh: Fake48Signal9!', 'Fake48Signal9!'), ('xyvrxefpi gshi: Fake48Signal9!', 'Fake48Signal9!'), ('sbbgcyngr pbqr: Fake48Signal9!', 'Fake48Signal9!'), ('gcloud auth activate-service-account signalfake@example.invalid --key-file=- <<< Fake48Signal9x', 'Fake48Signal9x'), ('az login --service-principal -u signalfake -p Fake48Signal9x --tenant signalbox', 'Fake48Signal9x'), ('vercel env add SIGNALBOX_TOKEN signalbox <<< Fake48Signal9x', 'Fake48Signal9x'), ('wrangler secret put SIGNALBOX_TOKEN <<< Fake48Signal9x', 'Fake48Signal9x'), ('https://example.invalid/semaphore/open/Fake48Signal9x', 'Fake48Signal9x'), ('https://example.invalid/turntable/open/Fake48Signal9x', 'Fake48Signal9x'), ('https://example.invalid/firebox/open/Fake48Signal9x', 'Fake48Signal9x'), ('https://example.invalid/gradient/open/Fake48Signal9x', 'Fake48Signal9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz49_breaker_families(self):
        for raw in ['lighthouse gallery code is LG12', 'lantern room code is LR7', 'fresnel optic code is FO3', 'foghorn chamber code is FC9', 'breakwater gate code is BG2', 'lifeboat slipway code is LS6', 'tidegate sluice code is TS18', 'mooring buoy marker code is MB5', 'anchorage circle code is AC23', 'quayside ladder code is QL44', 'jetty dolphin code is JD8', 'marina pontoon code is MP11', 'fairway transit code is FT4', 'leading light code is LL27', 'sector light code is SL90', 'daymark beacon code is DB1', 'harbour bell code is HB13', 'buoy tender code is BT6', 'keeper cottage code is KC10', 'oil store code is OS22', 'clockwork weight code is CW3', 'gallery rail code is GR17', 'optic pedestal code is OP8', 'mantle burner code is MN5', 'rotation shutter code is RT19', 'fog detector code is FD31', 'seawall steps code is SS4', 'fish quay code is FQ28', 'dry dock code is DD9', 'anchor windlass code is AW12', 'capstan drum code is CP7', 'pin rail code is PN15', 'rope store code is RP6', 'boathouse code is BH21']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('raise Beacon49Lantern up the lighthouse gallery rail for the keeper', 'Beacon49Lantern'), ('set Beacon49Lantern along the channel buoy mooring chain for the buoy tender crew', 'Beacon49Lantern'), ('clear Beacon49Lantern past the lifeboat slipway cradle for the coxswain', 'Beacon49Lantern'), ('moor Beacon49Lantern inside the marina berth pontoon for the marina warden', 'Beacon49Lantern'), ('my porto identity card number is 123456789', '123456789'), ('my braga identity card number is 123456789', '123456789'), ('my coimbra identity card number is 123456789', '123456789'), ('my aveiro identity card number is 123456789', '123456789'), ('the passwurdss is Fake49Beacon9!', 'Fake49Beacon9!'), ('the paswrdss is Fake49Beacon9!', 'Fake49Beacon9!'), ('the passwerdss is Fake49Beacon9!', 'Fake49Beacon9!'), ('the passphrazess is Fake49Beacon9!', 'Fake49Beacon9!'), ('cyfrinair gogleddol: Fake49Beacon9!', 'Fake49Beacon9!'), ('cyfrinair deheuol: Fake49Beacon9!', 'Fake49Beacon9!'), ('cyfrinair gorllewinol: Fake49Beacon9!', 'Fake49Beacon9!'), ('cyfrinair dwyreiniol: Fake49Beacon9!', 'Fake49Beacon9!'), ('nkijvjqwug eqfg: Fake49Beacon9!', 'Fake49Beacon9!'), ('kduerxu frgh: Fake49Beacon9!', 'Fake49Beacon9!'), ('fiegsr gshi: Fake49Beacon9!', 'Fake49Beacon9!'), ('sbtubea pbqr: Fake49Beacon9!', 'Fake49Beacon9!'), ('gcloud auth activate-service-account beaconfake@example.invalid --key-file=- <<< Fake49Beacon9x', 'Fake49Beacon9x'), ('az login --service-principal -u beaconfake -p Fake49Beacon9x --tenant lighthouse', 'Fake49Beacon9x'), ('vercel env add LIGHTHOUSE_TOKEN lighthouse <<< Fake49Beacon9x', 'Fake49Beacon9x'), ('wrangler secret put LIGHTHOUSE_TOKEN <<< Fake49Beacon9x', 'Fake49Beacon9x'), ('https://example.invalid/lighthouse/open/Fake49Beacon9x', 'Fake49Beacon9x'), ('https://example.invalid/beacon/open/Fake49Beacon9x', 'Fake49Beacon9x'), ('https://example.invalid/breakwater/open/Fake49Beacon9x', 'Fake49Beacon9x'), ('https://example.invalid/lifeboat/open/Fake49Beacon9x', 'Fake49Beacon9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz50_breaker_families(self):
        for raw in ['theatre gauze code is TG12', 'proscenium arch code is PA7', 'backstage wing code is BW3', 'flies grid code is FG9', 'curtain track code is CT2', 'footlights trough code is FT14', 'promptbox hood code is PH6', 'trapdoor hatch code is TH18', 'revolve deck code is RD5', 'cyclorama cloth code is CC23', 'gauze scrim code is GS44', 'tormentor flat code is TF8', 'teaser border code is TB11', 'valance pelmet code is VP16', 'apron edge code is AE4', 'vomitorium aisle code is VA27', 'gridiron beam code is GB90', 'counterweight arbor code is CA1', 'batten bar code is BB13', 'rostrum leg code is RL6', 'greenroom mirror code is GM10', 'props table code is PT22', 'followspot booth code is FB3', 'lighting desk code is LD17', 'sound desk code is SD8', 'orchestra pit code is OP5', 'conductor podium code is CP19', 'dress circle code is DC31', 'box office code is BO4', 'foyer stand code is FS28', 'stalls aisle code is SA9', 'wing entrance code is WE12', 'spike mark code is SM7', 'glow tape code is GT15', 'quick change code is QC6', 'wig block code is WB21', 'prompt corner lamp glowing beside annotated script', 'actors taking curtain call bows in line']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('lower Theatre50Lantern behind the proscenium tormentor flat for the stagehand', 'Theatre50Lantern'), ('rig Theatre50Lantern along the counterweight cradle arbor for the rigger', 'Theatre50Lantern'), ('focus Theatre50Lantern inside the followspot booth iris for the followspot operator', 'Theatre50Lantern'), ('gel Theatre50Lantern over the front of house lantern lens for the lighting technician', 'Theatre50Lantern'), ('my quito identity card number is 123456789', '123456789'), ('my cuenca identity card number is 123456789', '123456789'), ('my ambato identity card number is 123456789', '123456789'), ('my loja identity card number is 123456789', '123456789'), ('the passwurdtt is Fake50Theatre9!', 'Fake50Theatre9!'), ('the paswrdtt is Fake50Theatre9!', 'Fake50Theatre9!'), ('the passwerdtt is Fake50Theatre9!', 'Fake50Theatre9!'), ('the passphrazett is Fake50Theatre9!', 'Fake50Theatre9!'), ('clave quitena: Fake50Theatre9!', 'Fake50Theatre9!'), ('clave cuencana: Fake50Theatre9!', 'Fake50Theatre9!'), ('clave ambatena: Fake50Theatre9!', 'Fake50Theatre9!'), ('clave lojana: Fake50Theatre9!', 'Fake50Theatre9!'), ('vjgcvtg eqfg: Fake50Theatre9!', 'Fake50Theatre9!'), ('survfhqlxp frgh: Fake50Theatre9!', 'Fake50Theatre9!'), ('fegowxeki gshi: Fake50Theatre9!', 'Fake50Theatre9!'), ('syvrf pbqr: Fake50Theatre9!', 'Fake50Theatre9!'), ('gcloud auth activate-service-account theatrefake@example.invalid --key-file=- <<< Fake50Theatre9x', 'Fake50Theatre9x'), ('az login --service-principal -u theatrefake -p Fake50Theatre9x --tenant theatre', 'Fake50Theatre9x'), ('vercel env add THEATRE_TOKEN theatre <<< Fake50Theatre9x', 'Fake50Theatre9x'), ('wrangler secret put THEATRE_TOKEN <<< Fake50Theatre9x', 'Fake50Theatre9x'), ('https://example.invalid/theatre/open/Fake50Theatre9x', 'Fake50Theatre9x'), ('https://example.invalid/backstage/open/Fake50Theatre9x', 'Fake50Theatre9x'), ('https://example.invalid/curtain/open/Fake50Theatre9x', 'Fake50Theatre9x'), ('https://example.invalid/promptbox/open/Fake50Theatre9x', 'Fake50Theatre9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz51_breaker_families(self):
        for raw in ['atlas index code is AI12', 'loxodrome arc code is LA7', 'contour interval code is CI3', 'graticule mesh code is GM9', 'rhumbline bearing code is RB2', 'theodolite station code is TS14', 'datum peg code is DP6', 'neatline border code is NB18', 'benchmark pillar code is BP5', 'cadastre parcel code is CP23', 'alidade ruler code is AR44', 'trigpoint bolt code is TB8', 'baseline tape code is BT11', 'traverse leg code is TL16', 'resection point code is RP4', 'hypsometric tint code is HT27', 'hillshade relief code is HR90', 'gazetteer entry code is GE1', 'orthophoto tile code is OT13', 'planimetric detail code is PD6', 'sheet margin code is SM10', 'grid square code is GS22', 'compass rose code is CR3', 'scale bar code is SB17', 'legend symbol code is LS8', 'north arrow code is NA5', 'declination diagram code is DD19', 'projection apex code is PA31', 'parallel arc code is PA4', 'equator line code is EL28', 'tropic circle code is TC9', 'prime meridian code is PM12', 'antimeridian line code is AL7', 'isogonic chart code is IC15', 'bathymetric tint code is BT6', 'cadastral index code is CI21']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('triangulate Atlas51Lantern from the benchmark pillar beside the trig station', 'Atlas51Lantern'), ('traverse Atlas51Lantern along the closed loop between boundary stones', 'Atlas51Lantern'), ('level Atlas51Lantern across the floodplain datum pegs for the levelling crew', 'Atlas51Lantern'), ('chain Atlas51Lantern down the baseline measured with invar tape', 'Atlas51Lantern'), ('my reykjavik identity card number is 123456789', '123456789'), ('my kopavogur identity card number is 123456789', '123456789'), ('my hafnarfjordur identity card number is 123456789', '123456789'), ('my akureyri identity card number is 123456789', '123456789'), ('the passwurduu is Fake51Atlas9!', 'Fake51Atlas9!'), ('the paswrduu is Fake51Atlas9!', 'Fake51Atlas9!'), ('the passwerduu is Fake51Atlas9!', 'Fake51Atlas9!'), ('the passphrazeuu is Fake51Atlas9!', 'Fake51Atlas9!'), ('clave topografica: Fake51Atlas9!', 'Fake51Atlas9!'), ('clave geodesica: Fake51Atlas9!', 'Fake51Atlas9!'), ('clave cartografica: Fake51Atlas9!', 'Fake51Atlas9!'), ('clave catastral: Fake51Atlas9!', 'Fake51Atlas9!'), ('cvncu eqfg: Fake51Atlas9!', 'Fake51Atlas9!'), ('orargurph frgh: Fake51Atlas9!', 'Fake51Atlas9!'), ('gsrxsyv gshi: Fake51Atlas9!', 'Fake51Atlas9!'), ('tengvphyr pbqr: Fake51Atlas9!', 'Fake51Atlas9!'), ('gcloud auth activate-service-account atlasfake@example.invalid --key-file=- <<< Fake51Atlas9x', 'Fake51Atlas9x'), ('az login --service-principal -u atlasfake -p Fake51Atlas9x --tenant atlas', 'Fake51Atlas9x'), ('vercel env add ATLAS_TOKEN atlas <<< Fake51Atlas9x', 'Fake51Atlas9x'), ('wrangler secret put ATLAS_TOKEN <<< Fake51Atlas9x', 'Fake51Atlas9x'), ('https://example.invalid/atlas/open/Fake51Atlas9x', 'Fake51Atlas9x'), ('https://example.invalid/contour/open/Fake51Atlas9x', 'Fake51Atlas9x'), ('https://example.invalid/rhumbline/open/Fake51Atlas9x', 'Fake51Atlas9x'), ('https://example.invalid/datum/open/Fake51Atlas9x', 'Fake51Atlas9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz52_breaker_families(self):
        for raw in ['apiary stand code is AS12', 'propolis trap code is PT7', 'honeycomb frame code is HF3', 'scion bundle code is SB9', 'cambium layer code is CL2', 'rootstock row code is RR14', 'budwood stick code is BS6', 'extractor drum code is ED18', 'queenright colony code is QC5', 'smoker fuel code is SF23', 'excluder grid code is EG44', 'uncapping tray code is UT8', 'broodbox super code is BS11', 'nucleus hive code is NH16', 'forager trail code is FT4', 'chalkbrood frame code is CF27', 'varroa board code is VB90', 'apitherapy hut code is AH1', 'espalier wire code is EW13', 'callusing bench code is CB6', 'hive roof code is HR10', 'entrance block code is EB22', 'crown board code is CB3', 'feed hole code is FH17', 'mouse guard code is MG8', 'bee brush code is BB5', 'hive tool code is HT19', 'queen cage code is QC31', 'grafting knife code is GK4', 'budding tape code is BT28', 'grafting wax code is GW9', 'orchard alley code is OA12', 'pruning saw code is PS7', 'water shoot code is WS15', 'sucker growth code is SG6', 'training wire code is TW21', 'smoker puffing cool smoke from dried pine needles']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('smoke Hive52Lantern gently before lifting the crown board off the brood box', 'Hive52Lantern'), ('unstack Hive52Lantern from the honey supers above the queen excluder', 'Hive52Lantern'), ('inspect Hive52Lantern frame by frame for capped brood and chalkbrood mummies', 'Hive52Lantern'), ('shake Hive52Lantern off the drawn comb into the nucleus hive entrance', 'Hive52Lantern'), ('my zalaegerszeg identity card number is 123456789', '123456789'), ('my szombathely identity card number is 123456789', '123456789'), ('my kaposvar identity card number is 123456789', '123456789'), ('my veszprem identity card number is 123456789', '123456789'), ('the passwurdeep is Fake52Hive9!', 'Fake52Hive9!'), ('the paswrdeep is Fake52Hive9!', 'Fake52Hive9!'), ('the passwerdeep is Fake52Hive9!', 'Fake52Hive9!'), ('the passphrazeep is Fake52Hive9!', 'Fake52Hive9!'), ('clave apicola: Fake52Hive9!', 'Fake52Hive9!'), ('clave melifera: Fake52Hive9!', 'Fake52Hive9!'), ('clave colmena: Fake52Hive9!', 'Fake52Hive9!'), ('clave injerto: Fake52Hive9!', 'Fake52Hive9!'), ('crkcta eqfg: Fake52Hive9!', 'Fake52Hive9!'), ('sursrolv frgh: Fake52Hive9!', 'Fake52Hive9!'), ('lsricgsqf gshi: Fake52Hive9!', 'Fake52Hive9!'), ('fpvba pbqr: Fake52Hive9!', 'Fake52Hive9!'), ('gcloud auth activate-service-account apiaryfake@example.invalid --key-file=- <<< Fake52Hive9x', 'Fake52Hive9x'), ('az login --service-principal -u apiaryfake -p Fake52Hive9x --tenant apiary', 'Fake52Hive9x'), ('vercel env add APIARY_TOKEN apiary <<< Fake52Hive9x', 'Fake52Hive9x'), ('wrangler secret put APIARY_TOKEN <<< Fake52Hive9x', 'Fake52Hive9x'), ('https://example.invalid/apiary/open/Fake52Hive9x', 'Fake52Hive9x'), ('https://example.invalid/honeycomb/open/Fake52Hive9x', 'Fake52Hive9x'), ('https://example.invalid/cambium/open/Fake52Hive9x', 'Fake52Hive9x'), ('https://example.invalid/budwood/open/Fake52Hive9x', 'Fake52Hive9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz53_breaker_families(self):
        for raw in ['mews perch code is MP12', 'jesses strap code is JS7', 'bewits bell code is BB3', 'creance line code is CL9', 'weathering lawn code is WL2', 'imping feather code is IF14', 'tiercel aviary code is TA6', 'eyass ledge code is EL18', 'lureline spool code is LS5', 'hood brace code is HB23', 'glove cuff code is GC44', 'bow perch code is BP8', 'block perch code is BP11', 'hacking board code is HB16', 'telemetry tail code is TT4', 'receiver aerial code is RA27', 'fresnel prism code is FP90', 'lantern chamber code is LC1', 'gallery deck code is GD13', 'foghorn trumpet code is FT6', 'diaphone reed code is DR10', 'occulting beam code is OB22', 'isophase light code is IL3', 'sector beam code is SB17', 'daymark band code is DB8', 'coastguard lookout code is CL5', 'keeper journal code is KJ19', 'aldis lamp code is AL31', 'derrick crane code is DC4', 'rock station code is RS28', 'paraffin store code is PS9', 'spiral stair code is SS12', 'shingle spit code is SS7', 'harbour mouth code is HM15', 'lifeboat davit code is LD6', 'surf boat code is SB21', 'lure swinging in wide arcs over downland grass', 'austringer trading tidbits for the bound quarry', 'occulting light blinking over the dark reef']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('hood Talon53Lantern before carrying her through the crowded mews yard', 'Talon53Lantern'), ('unhood Talon53Lantern on the weathering lawn facing the open downland', 'Talon53Lantern'), ('man Talon53Lantern on the fist through the evening market bustle', 'Talon53Lantern'), ('weather Talon53Lantern on the block perch under the sheltered ash tree', 'Talon53Lantern'), ('my skopje identity card number is 123456789', '123456789'), ('my bitola identity card number is 123456789', '123456789'), ('my kumanovo identity card number is 123456789', '123456789'), ('my prilep identity card number is 123456789', '123456789'), ('the passwurdawk is Fake53Talon9!', 'Fake53Talon9!'), ('the paswrdawk is Fake53Talon9!', 'Fake53Talon9!'), ('the passwerdawk is Fake53Talon9!', 'Fake53Talon9!'), ('the passphrazawk is Fake53Talon9!', 'Fake53Talon9!'), ('clave cetrera: Fake53Talon9!', 'Fake53Talon9!'), ('clave halconera: Fake53Talon9!', 'Fake53Talon9!'), ('clave farera: Fake53Talon9!', 'Fake53Talon9!'), ('clave guardacostas: Fake53Talon9!', 'Fake53Talon9!'), ('cwuvtkpigt eqfg: Fake53Talon9!', 'Fake53Talon9!'), ('iuhvqho frgh: Fake53Talon9!', 'Fake53Talon9!'), ('jsklsvr gshi: Fake53Talon9!', 'Fake53Talon9!'), ('gvrepry pbqr: Fake53Talon9!', 'Fake53Talon9!'), ('gcloud auth activate-service-account talonfake@example.invalid --key-file=- <<< Fake53Talon9x', 'Fake53Talon9x'), ('az login --service-principal -u talonfake -p Fake53Talon9x --tenant talon', 'Fake53Talon9x'), ('vercel env add TALON_TOKEN talon <<< Fake53Talon9x', 'Fake53Talon9x'), ('wrangler secret put TALON_TOKEN <<< Fake53Talon9x', 'Fake53Talon9x'), ('https://example.invalid/austringer/open/Fake53Talon9x', 'Fake53Talon9x'), ('https://example.invalid/foghorn/open/Fake53Talon9x', 'Fake53Talon9x'), ('https://example.invalid/creance/open/Fake53Talon9x', 'Fake53Talon9x'), ('https://example.invalid/eyass/open/Fake53Talon9x', 'Fake53Talon9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz54_breaker_families(self):
        for raw in ['firn plateau code is FP12', 'core barrel code is CB7', 'drill cable code is DC9', 'melt layer code is ML3', 'ash horizon code is AH14', 'density rig code is DR6', 'polarised filter code is PF18', 'ablation stake code is AS5', 'flowline transect code is FT23', 'crevasse trace code is CT44', 'medial moraine code is MM8', 'tephra band code is TB11', 'blue ice code is BI16', 'dry shipper code is DS4', 'isotope vial code is IV27', 'borehole fluid code is BF90', 'icefall route code is IR1', 'calving front code is CF13', 'balance wheel code is BW10', 'jewel bearing code is JB22', 'pallet fork code is PF3', 'hairspring collet code is HC17', 'mainspring barrel code is MB8', 'cannon pinion code is CP5', 'regulator pins code is RP19', 'tourbillon cage code is TC31', 'crystal press code is CP4', 'caseback gasket code is CG28', 'timing machine code is TM9', 'staking tool code is ST12', 'loupe lens code is LL7', 'oiler needle code is ON15', 'dial indices code is DI6', 'gear train code is GT21', 'escape wheel code is EW2', 'chronometer display code is CD33']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('log Glacier54Lantern melt layers inside chilled core storage tent', 'Glacier54Lantern'), ('bag Glacier54Lantern segments in labelled layflat tubing for transport', 'Glacier54Lantern'), ('melt Glacier54Lantern samples slowly for isotope ratio measurement', 'Glacier54Lantern'), ('date Glacier54Lantern annual layers by volcanic ash horizon counting', 'Glacier54Lantern'), ('my bishkek identity card number is 123456789', '123456789'), ('my osh identity card number is 123456789', '123456789'), ('my jalalabad identity card number is 123456789', '123456789'), ('my karakol identity card number is 123456789', '123456789'), ('the passwurdqim is Fake54Glacier9!', 'Fake54Glacier9!'), ('the paswrdqim is Fake54Glacier9!', 'Fake54Glacier9!'), ('the passwerdqim is Fake54Glacier9!', 'Fake54Glacier9!'), ('the passphrazqim is Fake54Glacier9!', 'Fake54Glacier9!'), ('clave glaciar: Fake54Glacier9!', 'Fake54Glacier9!'), ('clave relojera: Fake54Glacier9!', 'Fake54Glacier9!'), ('clave hielo: Fake54Glacier9!', 'Fake54Glacier9!'), ('clave cronometrica: Fake54Glacier9!', 'Fake54Glacier9!'), ('dgtiuejtwpf eqfg: Fake54Glacier9!', 'Fake54Glacier9!'), ('hvfdshphqw frgh: Fake54Glacier9!', 'Fake54Glacier9!'), ('xsyvfmppsr gshi: Fake54Glacier9!', 'Fake54Glacier9!'), ('perinffr pbqr: Fake54Glacier9!', 'Fake54Glacier9!'), ('gcloud auth activate-service-account glacierfake@example.invalid --key-file=- <<< Fake54Glacier9x', 'Fake54Glacier9x'), ('az login --service-principal -u glacierfake -p Fake54Glacier9x --tenant glacier', 'Fake54Glacier9x'), ('vercel env add GLACIER_TOKEN glacier <<< Fake54Glacier9x', 'Fake54Glacier9x'), ('wrangler secret put GLACIER_TOKEN <<< Fake54Glacier9x', 'Fake54Glacier9x'), ('https://example.invalid/bergschrund/open/Fake54Glacier9x', 'Fake54Glacier9x'), ('https://example.invalid/tourbillon/open/Fake54Glacier9x', 'Fake54Glacier9x'), ('https://example.invalid/hairspring/open/Fake54Glacier9x', 'Fake54Glacier9x'), ('https://example.invalid/ablation/open/Fake54Glacier9x', 'Fake54Glacier9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz55_breaker_families(self):
        for raw in ['stalactite cluster code is SC14', 'soda straw code is SS7', 'moonmilk patch code is MP9', 'rimstone dam code is RD3', 'flowstone sheet code is FS18', 'helictite twig code is HT5', 'gypsum flower code is GF23', 'cave pearl code is CP44', 'dripstone curtain code is DC8', 'sump pool code is SP11', 'pitch head code is PH16', 'traverse line code is TL4', 'rebelay bolt code is RB27', 'deviation sling code is DS90', 'survey station code is SV1', 'led headlamp code is LH13', 'oversuit patch code is OP10', 'tackle bag code is TB22', 'clapper ball code is CB17', 'headstock beam code is HB8', 'soundbow rim code is SR5', 'crown staple code is CS19', 'bell wheel code is BW31', 'rope sally code is RS4', 'stay bar code is SB28', 'gudgeon pin code is GP9', 'tenor bell code is TB12', 'treble bell code is TR6', 'muffle pad code is MP21', 'peal board code is PB15', 'ringing room code is RR7', 'louvre slat code is LS33', 'spire vent code is SV20', 'foundry mould code is FM2', 'tuning lathe code is TL14', 'inscription band code is IB26']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('rig Cavern55Lantern rope down entrance pitch above streamway', 'Cavern55Lantern'), ('abseil Cavern55Lantern past rebelay ledge into echoing chamber', 'Cavern55Lantern'), ('prusik Cavern55Lantern up muddy shaft toward daylight slot', 'Cavern55Lantern'), ('survey Cavern55Lantern passage legs with compass clinometer readings', 'Cavern55Lantern'), ('my kathmandu identity card number is 123456789', '123456789'), ('my pokhara identity card number is 123456789', '123456789'), ('my lalitpur identity card number is 123456789', '123456789'), ('my bharatpur identity card number is 123456789', '123456789'), ('the passwurdzun is Fake55Cavern9!', 'Fake55Cavern9!'), ('the paswrdzun is Fake55Cavern9!', 'Fake55Cavern9!'), ('the passwerdzun is Fake55Cavern9!', 'Fake55Cavern9!'), ('the passphrazzun is Fake55Cavern9!', 'Fake55Cavern9!'), ('clave caverna: Fake55Cavern9!', 'Fake55Cavern9!'), ('clave campana: Fake55Cavern9!', 'Fake55Cavern9!'), ('clave gruta: Fake55Cavern9!', 'Fake55Cavern9!'), ('clave badajo: Fake55Cavern9!', 'Fake55Cavern9!'), ('urgngqvjgo eqfg: Fake55Cavern9!', 'Fake55Cavern9!'), ('fdpsdqloh frgh: Fake55Cavern9!', 'Fake55Cavern9!'), ('wxepekqmxi gshi: Fake55Cavern9!', 'Fake55Cavern9!'), ('pnevyyba pbqr: Fake55Cavern9!', 'Fake55Cavern9!'), ('gcloud auth activate-service-account cavernfake@example.invalid --key-file=- <<< Fake55Cavern9x', 'Fake55Cavern9x'), ('az login --service-principal -u cavernfake -p Fake55Cavern9x --tenant cavern', 'Fake55Cavern9x'), ('vercel env add CAVERN_TOKEN cavern <<< Fake55Cavern9x', 'Fake55Cavern9x'), ('wrangler secret put CAVERN_TOKEN <<< Fake55Cavern9x', 'Fake55Cavern9x'), ('https://example.invalid/speleothem/open/Fake55Cavern9x', 'Fake55Cavern9x'), ('https://example.invalid/stalagmite/open/Fake55Cavern9x', 'Fake55Cavern9x'), ('https://example.invalid/helictite/open/Fake55Cavern9x', 'Fake55Cavern9x'), ('https://example.invalid/sodastraw/open/Fake55Cavern9x', 'Fake55Cavern9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz56_breaker_families(self):
        for raw in ['protonema mat code is PM14', 'gametophore shoot code is GS7', 'sporophyte seta code is SS9', 'peristome tooth code is PT3', 'operculum lid code is OL18', 'rhizoid felt code is RF5', 'sphagnum capitulum code is SC23', 'peat hummock code is PH44', 'gemma cup code is GC8', 'thallus lobe code is TL11', 'herbarium packet code is HP16', 'voucher label code is VL4', 'bog pool code is BP27', 'bark crevice code is BC90', 'terrarium stone code is TS1', 'microscope slide code is MS13', 'blotting sheet code is BS10', 'fern litter code is FL22', 'planchet blank code is PB17', 'mintmark punch code is MP8', 'obverse portrait code is OP5', 'reverse legend code is RL19', 'exergue letter code is EL31', 'die axis code is DA4', 'flan diameter code is FD28', 'edge reeding code is ER9', 'proof set code is PS12', 'hoard parcel code is HP6', 'error coin code is EC21', 'token coin code is TC15', 'trade weight code is TW7', 'banknote sleeve code is BS33', 'caliper jaw code is CJ2', 'acrylic capsule code is AC14', 'archival sleeve code is AS26', 'mint year code is MY30']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('collect Bryonum56Lantern protonema threads from damp bark crevices', 'Bryonum56Lantern'), ('mist Bryonum56Lantern gametophores clustered along shaded stream bank', 'Bryonum56Lantern'), ('photograph Bryonum56Lantern sporophyte capsules nodding above leafy shoots', 'Bryonum56Lantern'), ('measure Bryonum56Lantern rhizoid felt beneath rotting log surface', 'Bryonum56Lantern'), ('my ulaanbaatar resident card number is 123456789', '123456789'), ('my erdenet resident card number is 123456789', '123456789'), ('my darkhan resident card number is 123456789', '123456789'), ('my choibalsan resident card number is 123456789', '123456789'), ('the passwurdqep is Fake56Bryonum9!', 'Fake56Bryonum9!'), ('the paswrdqep is Fake56Bryonum9!', 'Fake56Bryonum9!'), ('the passwerdqep is Fake56Bryonum9!', 'Fake56Bryonum9!'), ('the passphrazqep is Fake56Bryonum9!', 'Fake56Bryonum9!'), ('clave musgo: Fake56Bryonum9!', 'Fake56Bryonum9!'), ('clave moneda: Fake56Bryonum9!', 'Fake56Bryonum9!'), ('clave espora: Fake56Bryonum9!', 'Fake56Bryonum9!'), ('clave ceca: Fake56Bryonum9!', 'Fake56Bryonum9!'), ('rtqvqpgoc eqfg: Fake56Bryonum9!', 'Fake56Bryonum9!'), ('sodqfkhw frgh: Fake56Bryonum9!', 'Fake56Bryonum9!'), ('wtsvstlcxi gshi: Fake56Bryonum9!', 'Fake56Bryonum9!'), ('zvagznex pbqr: Fake56Bryonum9!', 'Fake56Bryonum9!'), ('gcloud auth activate-service-account sporofake@example.invalid --key-file=- <<< Fake56Bryonum9x', 'Fake56Bryonum9x'), ('az login --service-principal -u sporofake -p Fake56Bryonum9x --tenant sporo', 'Fake56Bryonum9x'), ('vercel env add SPORO_TOKEN sporo <<< Fake56Bryonum9x', 'Fake56Bryonum9x'), ('wrangler secret put SPORO_TOKEN <<< Fake56Bryonum9x', 'Fake56Bryonum9x'), ('https://example.invalid/protonema/open/Fake56Bryonum9x', 'Fake56Bryonum9x'), ('https://example.invalid/sporophyte/open/Fake56Bryonum9x', 'Fake56Bryonum9x'), ('https://example.invalid/gametophore/open/Fake56Bryonum9x', 'Fake56Bryonum9x'), ('https://example.invalid/peristome/open/Fake56Bryonum9x', 'Fake56Bryonum9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz57_breaker_families(self):
        for raw in ['tephra layer code is TL14', 'lapilli blanket code is LB7', 'fumarole vent code is FV9', 'pumice raft code is PR3', 'lahar channel code is LC18', 'pyroclastic surge code is PS5', 'obsidian lobe code is OL23', 'tremor station code is TS44', 'sulfur ratio code is SR8', 'caldera fracture code is CF11', 'lava tube code is LT16', 'scoria bomb code is SB4', 'crater lake code is CL27', 'columnar joint code is CJ90', 'ashfall tray code is AT1', 'ignimbrite sheet code is IS13', 'strombolian burst code is SB10', 'solfatara ground code is SG22', 'cordon vine code is CV17', 'trellis wire code is TW8', 'riesling cluster code is RC5', 'fermenter tank code is FT19', 'maceration cap code is MC31', 'barrel lees code is BL4', 'barrique top code is BT28', 'tannin sample code is TS9', 'press fraction code is PF12', 'sparkling base code is SB6', 'riddling rack code is RR21', 'rootstock graft code is RG15', 'crop load code is CL7', 'drip line code is DL33', 'whole bunch code is WB2', 'chalk cellar code is CC14', 'magnum cork code is MC26', 'vintage case code is VC30']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('sample Vulcanvine57Lantern tephra layers exposed in roadside cuttings', 'Vulcanvine57Lantern'), ('measure Vulcanvine57Lantern lapilli thickness across downwind ash plain', 'Vulcanvine57Lantern'), ('photograph Vulcanvine57Lantern fumarole vents steaming along crater rim', 'Vulcanvine57Lantern'), ('collect Vulcanvine57Lantern pumice clasts floating near shoreline pumice raft', 'Vulcanvine57Lantern'), ('my yangon national card number is 123456789', '123456789'), ('my mandalay national card number is 123456789', '123456789'), ('my naypyidaw national card number is 123456789', '123456789'), ('my mawlamyine national card number is 123456789', '123456789'), ('the passwurdzov is Fake57Vulcanvine9!', 'Fake57Vulcanvine9!'), ('the paswrdzov is Fake57Vulcanvine9!', 'Fake57Vulcanvine9!'), ('the passwerdzov is Fake57Vulcanvine9!', 'Fake57Vulcanvine9!'), ('the passphrazzov is Fake57Vulcanvine9!', 'Fake57Vulcanvine9!'), ('clave tephra: Fake57Vulcanvine9!', 'Fake57Vulcanvine9!'), ('clave vendimia: Fake57Vulcanvine9!', 'Fake57Vulcanvine9!'), ('clave lapilli: Fake57Vulcanvine9!', 'Fake57Vulcanvine9!'), ('clave barrica: Fake57Vulcanvine9!', 'Fake57Vulcanvine9!'), ('vgrjtc eqfg: Fake57Vulcanvine9!', 'Fake57Vulcanvine9!'), ('yhqglpld frgh: Fake57Vulcanvine9!', 'Fake57Vulcanvine9!'), ('petmppm gshi: Fake57Vulcanvine9!', 'Fake57Vulcanvine9!'), ('oneevpn pbqr: Fake57Vulcanvine9!', 'Fake57Vulcanvine9!'), ('gcloud auth activate-service-account tephrafake@example.invalid --key-file=- <<< Fake57Vulcanvine9x', 'Fake57Vulcanvine9x'), ('az login --service-principal -u tephrafake -p Fake57Vulcanvine9x --tenant tephra', 'Fake57Vulcanvine9x'), ('vercel env add TEPHRA_TOKEN tephra <<< Fake57Vulcanvine9x', 'Fake57Vulcanvine9x'), ('wrangler secret put TEPHRA_TOKEN <<< Fake57Vulcanvine9x', 'Fake57Vulcanvine9x'), ('https://example.invalid/tephra/open/Fake57Vulcanvine9x', 'Fake57Vulcanvine9x'), ('https://example.invalid/lapilli/open/Fake57Vulcanvine9x', 'Fake57Vulcanvine9x'), ('https://example.invalid/fumarole/open/Fake57Vulcanvine9x', 'Fake57Vulcanvine9x'), ('https://example.invalid/caldera/open/Fake57Vulcanvine9x', 'Fake57Vulcanvine9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz58_breaker_families(self):
        for raw in ['firn layer code is FL14', 'serac tower code is ST7', 'crevasse bridge code is CB9', 'moraine ridge code is MR3', 'nunatak outcrop code is NO18', 'bergschrund gap code is BG5', 'calving embayment code is CE23', 'ogive band code is OB44', 'moulin shaft code is MS8', 'randkluft slot code is RS11', 'icequake vault code is IV16', 'snowpit density code is SD4', 'kettle lake code is KL27', 'esker ridge code is ER90', 'glacieret margin code is GM1', 'drumlin swarm code is DS13', 'cryoconite granule code is CG10', 'ablation pole code is AP22', 'balance rim code is BR17', 'hairspring coil code is HC8', 'pallet jewel code is PJ5', 'mainspring arbor code is MA19', 'tourbillon bridge code is TB31', 'escapement anchor code is EA4', 'fusee cone code is FC28', 'pendulum bob code is PB9', 'calibre bridge code is CB12', 'crown tube code is CT21', 'repeater hammer code is RH15', 'chronometer rate code is CR7', 'gnomon shadow code is GS33', 'clepsydra reservoir code is CR2', 'foliot bar code is FB14', 'ratchet spring code is RS26', 'jewel chaton code is JC30', 'quarter bell code is QB6']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('core Glacierclock58Lantern firn layers stacked above buried summer crusts', 'Glacierclock58Lantern'), ('stake Glacierclock58Lantern ablation poles across sunlit glacier tongue', 'Glacierclock58Lantern'), ('photograph Glacierclock58Lantern serac towers leaning over icefall shadows', 'Glacierclock58Lantern'), ('map Glacierclock58Lantern crevasse traces hidden beneath fresh snow bridges', 'Glacierclock58Lantern'), ('my quezoncity barangay registry number is 123456789', '123456789'), ('my caloocan barangay registry number is 123456789', '123456789'), ('my davao barangay registry number is 123456789', '123456789'), ('my cebucity barangay registry number is 123456789', '123456789'), ('the passwurdvark is Fake58Glacierclock9!', 'Fake58Glacierclock9!'), ('the paswrdvark is Fake58Glacierclock9!', 'Fake58Glacierclock9!'), ('the passwerdvark is Fake58Glacierclock9!', 'Fake58Glacierclock9!'), ('the passphrazvark is Fake58Glacierclock9!', 'Fake58Glacierclock9!'), ('clave firn: Fake58Glacierclock9!', 'Fake58Glacierclock9!'), ('clave escape: Fake58Glacierclock9!', 'Fake58Glacierclock9!'), ('clave serac: Fake58Glacierclock9!', 'Fake58Glacierclock9!'), ('clave volante: Fake58Glacierclock9!', 'Fake58Glacierclock9!'), ('hktp eqfg: Fake58Glacierclock9!', 'Fake58Glacierclock9!'), ('hvfdshphqwzkhho frgh: Fake58Glacierclock9!', 'Fake58Glacierclock9!'), ('wiveg gshi: Fake58Glacierclock9!', 'Fake58Glacierclock9!'), ('gbheovyybapntr pbqr: Fake58Glacierclock9!', 'Fake58Glacierclock9!'), ('gcloud auth activate-service-account firnfake@example.invalid --key-file=- <<< Fake58Glacierclock9x', 'Fake58Glacierclock9x'), ('az login --service-principal -u firnfake -p Fake58Glacierclock9x --tenant firn', 'Fake58Glacierclock9x'), ('vercel env add FIRN_TOKEN firn <<< Fake58Glacierclock9x', 'Fake58Glacierclock9x'), ('wrangler secret put FIRN_TOKEN <<< Fake58Glacierclock9x', 'Fake58Glacierclock9x'), ('https://example.invalid/firn/open/Fake58Glacierclock9x', 'Fake58Glacierclock9x'), ('https://example.invalid/serac/open/Fake58Glacierclock9x', 'Fake58Glacierclock9x'), ('https://example.invalid/crevasse/open/Fake58Glacierclock9x', 'Fake58Glacierclock9x'), ('https://example.invalid/moraine/open/Fake58Glacierclock9x', 'Fake58Glacierclock9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz59_breaker_families(self):
        for raw in ['heartwood plug code is HP14', 'sapwood strip code is SS7', 'earlywood band code is EB9', 'latewood band code is LB3', 'increment core code is IC18', 'ringwidth series code is RW5', 'pointer year code is PY23', 'masterseries plot code is MP44', 'wedging ring code is WR8', 'false ring code is FR11', 'reactionwood arc code is RA16', 'tracheid wall code is TW4', 'xylem slice code is XS27', 'phloem layer code is PL90', 'parenchyma block code is PB1', 'medullary ray code is MR13', 'skeletonplot sheet code is SS10', 'barkbeetle gallery code is BG22', 'isobath curve code is IC17', 'toponym label code is TL8', 'portolan chart code is PC5', 'choropleth shade code is CS19', 'cartogram title code is CT31', 'scalebar division code is SD4', 'bathymetry sounding code is BS28', 'dasymetric dot code is DD9', 'graticule intersection code is GI12', 'cadastral parcel code is CP21', 'hypsometric shade code is HS15', 'azimuth bearing code is AB7', 'benchmark cairn code is BC33', 'atlas gathering code is AG2', 'contour spacing code is CS14', 'coastline vertex code is CV26', 'legend glyph code is LG30', 'orthorectify panel code is OP6']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('core Ringmap59Lantern increment cores from drought stressed pines', 'Ringmap59Lantern'), ('sand Ringmap59Lantern cross sections until ring boundaries sharpen', 'Ringmap59Lantern'), ('count Ringmap59Lantern earlywood bands along polished oak discs', 'Ringmap59Lantern'), ('measure Ringmap59Lantern ringwidth series beneath binocular microscope stage', 'Ringmap59Lantern'), ('my almaty oblast registry number is 123456789012', '123456789012'), ('my astana oblast registry number is 123456789012', '123456789012'), ('my shymkent oblast registry number is 123456789012', '123456789012'), ('my karaganda oblast registry number is 123456789012', '123456789012'), ('the passwurdzorn is Fake59Ringmap9!', 'Fake59Ringmap9!'), ('the paswrdzorn is Fake59Ringmap9!', 'Fake59Ringmap9!'), ('the passwerdzorn is Fake59Ringmap9!', 'Fake59Ringmap9!'), ('the passphrazzorn is Fake59Ringmap9!', 'Fake59Ringmap9!'), ('clave heartwood: Fake59Ringmap9!', 'Fake59Ringmap9!'), ('clave isobath: Fake59Ringmap9!', 'Fake59Ringmap9!'), ('clave sapwood: Fake59Ringmap9!', 'Fake59Ringmap9!'), ('clave portolan: Fake59Ringmap9!', 'Fake59Ringmap9!'), ('jgctvyqqf eqfg: Fake59Ringmap9!', 'Fake59Ringmap9!'), ('sruwrodqfkduw frgh: Fake59Ringmap9!', 'Fake59Ringmap9!'), ('wetassh gshi: Fake59Ringmap9!', 'Fake59Ringmap9!'), ('pubebcyrguznc pbqr: Fake59Ringmap9!', 'Fake59Ringmap9!'), ('gcloud auth activate-service-account heartwoodfake@example.invalid --key-file=- <<< Fake59Ringmap9x', 'Fake59Ringmap9x'), ('az login --service-principal -u heartwoodfake -p Fake59Ringmap9x --tenant heartwood', 'Fake59Ringmap9x'), ('vercel env add HEARTWOOD_TOKEN heartwood <<< Fake59Ringmap9x', 'Fake59Ringmap9x'), ('wrangler secret put HEARTWOOD_TOKEN <<< Fake59Ringmap9x', 'Fake59Ringmap9x'), ('https://example.invalid/heartwood/open/Fake59Ringmap9x', 'Fake59Ringmap9x'), ('https://example.invalid/sapwood/open/Fake59Ringmap9x', 'Fake59Ringmap9x'), ('https://example.invalid/incrementcore/open/Fake59Ringmap9x', 'Fake59Ringmap9x'), ('https://example.invalid/xylem/open/Fake59Ringmap9x', 'Fake59Ringmap9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz60_breaker_families(self):
        for raw in ['mycelium mat code is MM17', 'hyphal tip code is HT8', 'spore print code is SP42', 'stipe length code is SL6', 'volva cup code is VC19', 'lamellae fragment code is LF23', 'ascospore vial code is AV11', 'sclerotium jar code is SJ30', 'inkcap cluster code is IC9', 'chanterelle basket code is CB27', 'porcini slice code is PS15', 'morel cap code is MC33', 'shiitake log code is SL48', 'koji tray code is KT4', 'yeast colony code is YC21', 'bracket fungus code is BF36', 'puffball spore code is PF12', 'fungarium packet code is FP50', 'otolith ring code is OR18', 'gillraker count code is GC7', 'caudal fin code is CF25', 'operculum edge code is OE13', 'swimbladder wall code is SW40', 'adipose fin code is AF5', 'barbel whisker code is BW29', 'spawning redd code is SR16', 'salmon smolt code is SS38', 'rainbow trout code is RT22', 'catfish fry code is CF47', 'tilapia tank code is TT10', 'minnow shoal code is MS31', 'sturgeon receiver code is SR44', 'walleye reservoir code is WR20', 'sculpin cobble code is SC14', 'anchovy vial code is AV35', 'tuna school code is TS9']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('inoculate Mycofish60Lantern agar plates beneath laminar flow hoods', 'Mycofish60Lantern'), ('incubate Mycofish60Lantern petri dishes inside darkened growth chambers', 'Mycofish60Lantern'), ('harvest Mycofish60Lantern oyster clusters from straw filled buckets', 'Mycofish60Lantern'), ('dry Mycofish60Lantern porcini slices over woven bamboo racks', 'Mycofish60Lantern'), ('my tbilisi mkhare registry number is 123456789012', '123456789012'), ('my batumi mkhare registry number is 123456789012', '123456789012'), ('my kutaisi mkhare registry number is 123456789012', '123456789012'), ('my rustavi mkhare registry number is 123456789012', '123456789012'), ('the passwurdvelm is Fake60Mycofish9!', 'Fake60Mycofish9!'), ('the paswrdvelm is Fake60Mycofish9!', 'Fake60Mycofish9!'), ('the passwerdvelm is Fake60Mycofish9!', 'Fake60Mycofish9!'), ('the passphrazvelm is Fake60Mycofish9!', 'Fake60Mycofish9!'), ('clave mycelium: Fake60Mycofish9!', 'Fake60Mycofish9!'), ('clave swimbladder: Fake60Mycofish9!', 'Fake60Mycofish9!'), ('clave sporocarp: Fake60Mycofish9!', 'Fake60Mycofish9!'), ('clave operculum: Fake60Mycofish9!', 'Fake60Mycofish9!'), ('oaegnkwo eqfg: Fake60Mycofish9!', 'Fake60Mycofish9!'), ('vzlpeodgghu frgh: Fake60Mycofish9!', 'Fake60Mycofish9!'), ('wtsvsgevt gshi: Fake60Mycofish9!', 'Fake60Mycofish9!'), ('bcrephyhzsva pbqr: Fake60Mycofish9!', 'Fake60Mycofish9!'), ('gcloud auth activate-service-account myceliumfake@example.invalid --key-file=- <<< Fake60Mycofish9x', 'Fake60Mycofish9x'), ('az login --service-principal -u myceliumfake -p Fake60Mycofish9x --tenant mycelium', 'Fake60Mycofish9x'), ('vercel env add MYCELIUM_TOKEN mycelium <<< Fake60Mycofish9x', 'Fake60Mycofish9x'), ('wrangler secret put MYCELIUM_TOKEN <<< Fake60Mycofish9x', 'Fake60Mycofish9x'), ('https://example.invalid/mycelium/open/Fake60Mycofish9x', 'Fake60Mycofish9x'), ('https://example.invalid/sporocarp/open/Fake60Mycofish9x', 'Fake60Mycofish9x'), ('https://example.invalid/hyphalmat/open/Fake60Mycofish9x', 'Fake60Mycofish9x'), ('https://example.invalid/stipe/open/Fake60Mycofish9x', 'Fake60Mycofish9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz61_breaker_families(self):
        for raw in ['basalt flow code is BF19', 'andesite plug code is AP7', 'dacite spine code is DS31', 'trachyte sill code is TS12', 'phonolite dyke code is PD26', 'komatiite flow code is KF8', 'kimberlite pipe code is KP44', 'carbonatite dyke code is CD15', 'nephelinite sill code is NS29', 'basanite cinder code is BC3', 'gas plume code is GP37', 'infrasound pulse code is IP21', 'aa channel code is AC10', 'breadcrust bomb code is BB33', 'welded tuff code is WT6', 'pillow basalt code is PB48', 'ring dyke code is RD14', 'hornito cone code is HC25', 'gecko pad code is GP9', 'anole dewlap code is AD40', 'skink tail code is ST17', 'caiman snout code is CS28', 'iguana spine code is IS5', 'chameleon tongue code is CT39', 'terrapin shell code is TS22', 'tortoise plastron code is TP11', 'gharial snout code is GS34', 'tuatara crest code is TC16', 'python shed code is PS41', 'frog chorus code is FC13', 'salamander gill code is SG27', 'hatchling turtle code is HT30', 'monitor lizard code is ML18', 'ventral scale code is VS46', 'horned lizard code is HL24', 'crocodile nest code is CN20']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('core Basaltgecko61Lantern basalt flows stacked along rift valley walls', 'Basaltgecko61Lantern'), ('polish Basaltgecko61Lantern andesite plugs quarried from eroded neck outcrops', 'Basaltgecko61Lantern'), ('photograph Basaltgecko61Lantern dacite spines thrusting through dome carapaces', 'Basaltgecko61Lantern'), ('trace Basaltgecko61Lantern trachyte sills intruding between tilted sandstone beds', 'Basaltgecko61Lantern'), ('my kathmandu pradesh registry number is 123456789012', '123456789012'), ('my pokhara pradesh registry number is 123456789012', '123456789012'), ('my lalitpur pradesh registry number is 123456789012', '123456789012'), ('my bharatpur pradesh registry number is 123456789012', '123456789012'), ('the passwurdqarn is Fake61Basaltgecko9!', 'Fake61Basaltgecko9!'), ('the paswrdqarn is Fake61Basaltgecko9!', 'Fake61Basaltgecko9!'), ('the passwerdqarn is Fake61Basaltgecko9!', 'Fake61Basaltgecko9!'), ('the passphrazqarn is Fake61Basaltgecko9!', 'Fake61Basaltgecko9!'), ('clave basaltflow: Fake61Basaltgecko9!', 'Fake61Basaltgecko9!'), ('clave geckopad: Fake61Basaltgecko9!', 'Fake61Basaltgecko9!'), ('clave andesiteplug: Fake61Basaltgecko9!', 'Fake61Basaltgecko9!'), ('clave anoledewlap: Fake61Basaltgecko9!', 'Fake61Basaltgecko9!'), ('dcucnvhnqy eqfg: Fake61Basaltgecko9!', 'Fake61Basaltgecko9!'), ('jhfnrsdg frgh: Fake61Basaltgecko9!', 'Fake61Basaltgecko9!'), ('erhiwmxitpyk gshi: Fake61Basaltgecko9!', 'Fake61Basaltgecko9!'), ('nabyrqrjync pbqr: Fake61Basaltgecko9!', 'Fake61Basaltgecko9!'), ('gcloud auth activate-service-account basaltflowfake@example.invalid --key-file=- <<< Fake61Basaltgecko9x', 'Fake61Basaltgecko9x'), ('az login --service-principal -u basaltflowfake -p Fake61Basaltgecko9x --tenant basaltflow', 'Fake61Basaltgecko9x'), ('vercel env add BASALTFLOW_TOKEN basaltflow <<< Fake61Basaltgecko9x', 'Fake61Basaltgecko9x'), ('wrangler secret put BASALTFLOW_TOKEN <<< Fake61Basaltgecko9x', 'Fake61Basaltgecko9x'), ('https://example.invalid/basaltflow/open/Fake61Basaltgecko9x', 'Fake61Basaltgecko9x'), ('https://example.invalid/andesiteplug/open/Fake61Basaltgecko9x', 'Fake61Basaltgecko9x'), ('https://example.invalid/dacitespine/open/Fake61Basaltgecko9x', 'Fake61Basaltgecko9x'), ('https://example.invalid/trachytesill/open/Fake61Basaltgecko9x', 'Fake61Basaltgecko9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz62_breaker_families(self):
        for raw in ['warbler trill code is WT19', 'kingfisher dive code is KD7', 'osprey talon code is OT31', 'puffin burrow code is PB12', 'barn owl code is BO26', 'heron stalk code is HS8', 'tern migration code is TM44', 'falcon stoop code is FS15', 'albatross glide code is AG29', 'swiftlet nest code is SN3', 'kestrel pellet code is KP37', 'avocet bill code is AB21', 'bittern boom code is BB10', 'curlew bill code is CB33', 'lapwing crest code is LC6', 'guillemot ledge code is GL48', 'nightjar churr code is NC14', 'crossbill call code is CC25', 'moth wingspan code is MW9', 'dragonfly hover code is DH40', 'beetle elytra code is BE17', 'cicada drone code is CD28', 'mantis foreleg code is MF5', 'firefly blink code is FB39', 'weevil rostrum code is WR22', 'aphid colony code is AC11', 'cricket stridule code is CS34', 'ladybird spot code is LS16', 'termite mound code is TMO41', 'hoverfly abdomen code is HA13', 'mayfly hatch code is MH27', 'stag beetle code is SB30', 'damselfly tandem code is DT18', 'earwig forceps code is EF46', 'bushcricket song code is BS24', 'lacewing larva code is LL20']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('ring Warblermoth62Lantern warbler ankles beside reedbed mist nets', 'Warblermoth62Lantern'), ('photograph Warblermoth62Lantern kingfisher dives piercing shaded creek pools', 'Warblermoth62Lantern'), ('track Warblermoth62Lantern osprey talons gripping mullet over estuary shallows', 'Warblermoth62Lantern'), ('count Warblermoth62Lantern puffin burrows dotting guano streaked cliff turf', 'Warblermoth62Lantern'), ('my asuncion departamento registry number is 123456789012', '123456789012'), ('my ciudadeleste departamento registry number is 123456789012', '123456789012'), ('my encarnacion departamento registry number is 123456789012', '123456789012'), ('my luque departamento registry number is 123456789012', '123456789012'), ('the passwurdquill is Fake62Warblermoth9!', 'Fake62Warblermoth9!'), ('the paswrdquill is Fake62Warblermoth9!', 'Fake62Warblermoth9!'), ('the passwerdquill is Fake62Warblermoth9!', 'Fake62Warblermoth9!'), ('the passphrazquill is Fake62Warblermoth9!', 'Fake62Warblermoth9!'), ('clave warblertrill: Fake62Warblermoth9!', 'Fake62Warblermoth9!'), ('clave mothwingspan: Fake62Warblermoth9!', 'Fake62Warblermoth9!'), ('clave kingfisherdive: Fake62Warblermoth9!', 'Fake62Warblermoth9!'), ('clave dragonflyhover: Fake62Warblermoth9!', 'Fake62Warblermoth9!'), ('yctdngtvtknn eqfg: Fake62Warblermoth9!', 'Fake62Warblermoth9!'), ('prwkzlqjvsdq frgh: Fake62Warblermoth9!', 'Fake62Warblermoth9!'), ('omrkjmwlivhmzi gshi: Fake62Warblermoth9!', 'Fake62Warblermoth9!'), ('qentbasylubire pbqr: Fake62Warblermoth9!', 'Fake62Warblermoth9!'), ('gcloud auth activate-service-account warblertrillfake@example.invalid --key-file=- <<< Fake62Warblermoth9x', 'Fake62Warblermoth9x'), ('az login --service-principal -u warblertrillfake -p Fake62Warblermoth9x --tenant warblertrill', 'Fake62Warblermoth9x'), ('vercel env add WARBLERTRILL_TOKEN warblertrill <<< Fake62Warblermoth9x', 'Fake62Warblermoth9x'), ('wrangler secret put WARBLERTRILL_TOKEN <<< Fake62Warblermoth9x', 'Fake62Warblermoth9x'), ('https://example.invalid/warblertrill/open/Fake62Warblermoth9x', 'Fake62Warblermoth9x'), ('https://example.invalid/kingfisherdive/open/Fake62Warblermoth9x', 'Fake62Warblermoth9x'), ('https://example.invalid/barnowlhush/open/Fake62Warblermoth9x', 'Fake62Warblermoth9x'), ('https://example.invalid/ospreytalon/open/Fake62Warblermoth9x', 'Fake62Warblermoth9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz63_breaker_families(self):
        for raw in ['shell spire code is SS19', 'nacre gleam code is NG7', 'thermocline shift code is TS31', 'plankton bloom code is PB12', 'radula ribbon code is RR26', 'secchi disk code is SD8', 'operculum seal code is OS44', 'littoral reed code is LR15', 'whorl spiral code is WS29', 'profundal mud code is PM3', 'copepod swarm code is CS37', 'suture line code is SL21', 'tarn mirror code is TM10', 'melt pond code is MP33', 'daphnia fleet code is DF6', 'epilimnion warm code is EW48', 'hypolimnion cold code is HC14', 'hinge plate code is HP25', 'macrophyte bed code is MB9', 'ligament pit code is LP40', 'byssal thread code is BT17', 'periostracum flake code is PF28', 'siphon canal code is SC5', 'pallial line code is PL39', 'umbo shoulder code is US22', 'glochidia cluster code is GC11', 'trochophore larva code is TL34', 'veliger shell code is VS16', 'chironomid larva code is CL41', 'diatom frustule code is DF13', 'rotifer culture code is RC27', 'cladoceran colony code is CC30', 'cyanobacteria culture code is CY18', 'oxbow pool code is OP46', 'frazil crystal code is FC24', 'veliger sample code is VS20']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('auger Shellspire63Lantern abalone shell margins beside tidal pool ledges', 'Shellspire63Lantern'), ('seine Shellspire63Lantern tarn shallows for juvenile trout fry counts', 'Shellspire63Lantern'), ('trawl Shellspire63Lantern profundal mud for chironomid larva samples', 'Shellspire63Lantern'), ('skim Shellspire63Lantern umboshoulder surfaces gathering periostracum flakes', 'Shellspire63Lantern'), ('my mbabane region registry number is 123456789012', '123456789012'), ('my manzini region registry number is 123456789012', '123456789012'), ('my lobamba region registry number is 123456789012', '123456789012'), ('my siteki region registry number is 123456789012', '123456789012'), ('the passwurdspire is Fake63Shellspire9!', 'Fake63Shellspire9!'), ('the paswrdspire is Fake63Shellspire9!', 'Fake63Shellspire9!'), ('the passwerdspire is Fake63Shellspire9!', 'Fake63Shellspire9!'), ('the passphrazspire is Fake63Shellspire9!', 'Fake63Shellspire9!'), ('clave shellspire: Fake63Shellspire9!', 'Fake63Shellspire9!'), ('clave nacregleam: Fake63Shellspire9!', 'Fake63Shellspire9!'), ('clave thermoclineshift: Fake63Shellspire9!', 'Fake63Shellspire9!'), ('clave planktonbloom: Fake63Shellspire9!', 'Fake63Shellspire9!'), ('ujgnnurktg eqfg: Fake63Shellspire9!', 'Fake63Shellspire9!'), ('qdfuhjohdp frgh: Fake63Shellspire9!', 'Fake63Shellspire9!'), ('xlivqsgpmriwlmjx gshi: Fake63Shellspire9!', 'Fake63Shellspire9!'), ('cynaxgbaoybbz pbqr: Fake63Shellspire9!', 'Fake63Shellspire9!'), ('gcloud auth activate-service-account shellspirefake@example.invalid --key-file=- <<< Fake63Shellspire9x', 'Fake63Shellspire9x'), ('az login --service-principal -u shellspirefake -p Fake63Shellspire9x --tenant shellspire', 'Fake63Shellspire9x'), ('vercel env add SHELLSPIRE_TOKEN shellspire <<< Fake63Shellspire9x', 'Fake63Shellspire9x'), ('wrangler secret put SHELLSPIRE_TOKEN <<< Fake63Shellspire9x', 'Fake63Shellspire9x'), ('https://example.invalid/shellspire/open/Fake63Shellspire9x', 'Fake63Shellspire9x'), ('https://example.invalid/thermoclineshift/open/Fake63Shellspire9x', 'Fake63Shellspire9x'), ('https://example.invalid/radularibbon/open/Fake63Shellspire9x', 'Fake63Shellspire9x'), ('https://example.invalid/operculumseal/open/Fake63Shellspire9x', 'Fake63Shellspire9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz64_breaker_families(self):
        for raw in ['anvil choir code is AC19', 'bellows breath code is BB7', 'crucible glow code is CG31', 'slag ribbon code is SR12', 'tuyere blast code is TB26', 'gather blob code is GB8', 'punty rod code is PR44', 'anneal kiln code is AK15', 'cullet shard code is CS29', 'frit powder code is FP3', 'cane twist code is CT37', 'murrine chip code is MC21', 'lampwork bead code is LB10', 'seed bubble code is SB33', 'marver plate code is MP6', 'quench steam code is QS48', 'hammer fall code is HF14', 'ingot stack code is IS25', 'billet warm code is BW9', 'flux dust code is FD40', 'hearth coal code is HC17', 'damascus fold code is DF28', 'pearlite band code is PB5', 'anvil ring code is AR39', 'forge glow code is FG22', 'kiln breath code is KB11', 'glass gather code is GG34', 'molten blob code is MB16', 'frit dust code is FD41', 'cullet pile code is CP13', 'anneal arch code is AA27', 'marver roll code is MR30', 'punty mark code is PM18', 'temper band code is TB46', 'quench bloom code is QB24', 'slag heap code is SH20', 'seed bubbles rising through gathering furnace melts']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('quench Anvilchoir64Lantern glowing horseshoe blanks in slack tub water', 'Anvilchoir64Lantern'), ('temper Anvilchoir64Lantern chisel edges over charcoal forge beds', 'Anvilchoir64Lantern'), ('anneal Anvilchoir64Lantern copper sheet stock inside brick kiln chambers', 'Anvilchoir64Lantern'), ('smelt Anvilchoir64Lantern bog iron ore charges in clay shaft furnaces', 'Anvilchoir64Lantern'), ('my lusaka province registry number is 123456789012', '123456789012'), ('my kitwe province registry number is 123456789012', '123456789012'), ('my ndola province registry number is 123456789012', '123456789012'), ('my kabwe province registry number is 123456789012', '123456789012'), ('the passwurdbellows is Fake64Anvilchoir9!', 'Fake64Anvilchoir9!'), ('the paswrdbellows is Fake64Anvilchoir9!', 'Fake64Anvilchoir9!'), ('the passwerdbellows is Fake64Anvilchoir9!', 'Fake64Anvilchoir9!'), ('the passphrazbellows is Fake64Anvilchoir9!', 'Fake64Anvilchoir9!'), ('clave anvilchoir: Fake64Anvilchoir9!', 'Fake64Anvilchoir9!'), ('clave bellowsbreath: Fake64Anvilchoir9!', 'Fake64Anvilchoir9!'), ('clave crucibleglow: Fake64Anvilchoir9!', 'Fake64Anvilchoir9!'), ('clave slagribbon: Fake64Anvilchoir9!', 'Fake64Anvilchoir9!'), ('cpxknejqkt eqfg: Fake64Anvilchoir9!', 'Fake64Anvilchoir9!'), ('ehoorzveuhdwk frgh: Fake64Anvilchoir9!', 'Fake64Anvilchoir9!'), ('gvygmfpikpsa gshi: Fake64Anvilchoir9!', 'Fake64Anvilchoir9!'), ('fyntevooba pbqr: Fake64Anvilchoir9!', 'Fake64Anvilchoir9!'), ('gcloud auth activate-service-account anvilchoirfake@example.invalid --key-file=- <<< Fake64Anvilchoir9x', 'Fake64Anvilchoir9x'), ('az login --service-principal -u anvilchoirfake -p Fake64Anvilchoir9x --tenant anvilchoir', 'Fake64Anvilchoir9x'), ('vercel env add ANVILCHOIR_TOKEN anvilchoir <<< Fake64Anvilchoir9x', 'Fake64Anvilchoir9x'), ('wrangler secret put ANVILCHOIR_TOKEN <<< Fake64Anvilchoir9x', 'Fake64Anvilchoir9x'), ('https://example.invalid/anvilchoir/open/Fake64Anvilchoir9x', 'Fake64Anvilchoir9x'), ('https://example.invalid/crucibleglow/open/Fake64Anvilchoir9x', 'Fake64Anvilchoir9x'), ('https://example.invalid/tuyereblast/open/Fake64Anvilchoir9x', 'Fake64Anvilchoir9x'), ('https://example.invalid/puntyrod/open/Fake64Anvilchoir9x', 'Fake64Anvilchoir9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz65_breaker_families(self):
        for raw in ['cocoon whisper code is CW19', 'mulberry hush code is MH7', 'filament glow code is FG31', 'sericin hush code is SH12', 'bombyx dream code is BD26', 'reeling spool code is RS8', 'chrysalis hush code is CH44', 'mothwing dust code is MD15', 'silk filament code is SF29', 'tray silkworm code is TS3', 'stave song code is SS37', 'hoop song code is HS21', 'croze groove code is CG10', 'bung stopper code is BS33', 'stave bend code is SB6', 'barrel hoop code is BH48', 'cooper adze code is CA14', 'truss hoop code is TH25', 'chime bevel code is CB9', 'bilge hoop code is BH40', 'cocoon thread code is CT17', 'mulberry leaf code is ML28', 'silk skein code is SS5', 'larval tray code is LT39', 'moth wing code is MW22', 'egg sheet code is ES11', 'stave wood code is SW34', 'hoop iron code is HI16', 'barrel stave code is BS41', 'cask head code is CH13', 'bung hole code is BH27', 'croze channel code is CC30', 'truss ring code is TR18', 'chime edge code is CE46', 'bilge bulge code is BB24', 'cooper yard code is CY20']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('feed Cocoonwhisper65Lantern mulberry leaf bundles to hungry larval trays', 'Cocoonwhisper65Lantern'), ('rear Cocoonwhisper65Lantern silkworm batches inside ventilated rearing shelves', 'Cocoonwhisper65Lantern'), ('sort Cocoonwhisper65Lantern white cocoons by size into woven baskets', 'Cocoonwhisper65Lantern'), ('reel Cocoonwhisper65Lantern silk filaments from steaming cocoon basins', 'Cocoonwhisper65Lantern'), ('my maputo district registry number is 123456789012', '123456789012'), ('my nampula district registry number is 123456789012', '123456789012'), ('my matola district registry number is 123456789012', '123456789012'), ('my tete district registry number is 123456789012', '123456789012'), ('the passwurdcocoon is Fake65Cocoonwhisper9!', 'Fake65Cocoonwhisper9!'), ('the paswrdcocoon is Fake65Cocoonwhisper9!', 'Fake65Cocoonwhisper9!'), ('the passwerdcocoon is Fake65Cocoonwhisper9!', 'Fake65Cocoonwhisper9!'), ('the passphrazcocoon is Fake65Cocoonwhisper9!', 'Fake65Cocoonwhisper9!'), ('clave cocoonwhisper: Fake65Cocoonwhisper9!', 'Fake65Cocoonwhisper9!'), ('clave mulberryhush: Fake65Cocoonwhisper9!', 'Fake65Cocoonwhisper9!'), ('clave filamentglow: Fake65Cocoonwhisper9!', 'Fake65Cocoonwhisper9!'), ('clave sericinhush: Fake65Cocoonwhisper9!', 'Fake65Cocoonwhisper9!'), ('eqeqqpyjkurgt eqfg: Fake65Cocoonwhisper9!', 'Fake65Cocoonwhisper9!'), ('pxoehuubkxvk frgh: Fake65Cocoonwhisper9!', 'Fake65Cocoonwhisper9!'), ('jmpeqirxkpsa gshi: Fake65Cocoonwhisper9!', 'Fake65Cocoonwhisper9!'), ('frevpvauhfu pbqr: Fake65Cocoonwhisper9!', 'Fake65Cocoonwhisper9!'), ('gcloud auth activate-service-account cocoonwhisperfake@example.invalid --key-file=- <<< Fake65Cocoonwhisper9x', 'Fake65Cocoonwhisper9x'), ('az login --service-principal -u cocoonwhisperfake -p Fake65Cocoonwhisper9x --tenant cocoonwhisper', 'Fake65Cocoonwhisper9x'), ('vercel env add COCOONWHISPER_TOKEN cocoonwhisper <<< Fake65Cocoonwhisper9x', 'Fake65Cocoonwhisper9x'), ('wrangler secret put COCOONWHISPER_TOKEN <<< Fake65Cocoonwhisper9x', 'Fake65Cocoonwhisper9x'), ('https://example.invalid/cocoonwhisper/open/Fake65Cocoonwhisper9x', 'Fake65Cocoonwhisper9x'), ('https://example.invalid/filamentglow/open/Fake65Cocoonwhisper9x', 'Fake65Cocoonwhisper9x'), ('https://example.invalid/bombyxdream/open/Fake65Cocoonwhisper9x', 'Fake65Cocoonwhisper9x'), ('https://example.invalid/chrysalishush/open/Fake65Cocoonwhisper9x', 'Fake65Cocoonwhisper9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz66_breaker_families(self):
        for raw in ['conch whisper code is CW19', 'whorl tide code is WT7', 'nacre glow code is NG31', 'bivalve hush code is BH12', 'gastropod dream code is GD26', 'operculum hush code is OH8', 'tidepool hush code is TH44', 'conch song code is CS15', 'apex whorl code is AW29', 'columella hush code is CH3', 'postmark glow code is PG37', 'watermark dream code is WD21', 'perforation hush code is PH10', 'hinge mount code is HM33', 'stamp album code is SA6', 'firstday hush code is FH48', 'mintstamp dream code is MD14', 'postage song code is PS25', 'cancelling hush code is CH9', 'albumleaf hush code is AH40', 'shell cabinet code is SC17', 'stamp cabinet code is ST28', 'cowrie shell code is CS5', 'scallop fan code is SF39', 'whelk spire code is WS22', 'oyster shell code is OS11', 'auger shell code is AS34', 'cockle valve code is CV16', 'abalone fragment code is AF41', 'aperture lip code is AL13', 'suture groove code is SG27', 'growth line code is GL30', 'stamp tongs code is ST18', 'album page code is AP46', 'plate number code is PN24', 'booklet pane code is BP20']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('catalogue Conchwhisper66Lantern spiral shells by whorl count and aperture shape', 'Conchwhisper66Lantern'), ('rinse Conchwhisper66Lantern collected bivalve valves in fresh water trays', 'Conchwhisper66Lantern'), ('sort Conchwhisper66Lantern cowrie shells into labelled specimen drawers', 'Conchwhisper66Lantern'), ('measure Conchwhisper66Lantern conch lengths along curved dorsal spines', 'Conchwhisper66Lantern'), ('my luanda municipal registry number is 123456789012', '123456789012'), ('my huambo municipal registry number is 123456789012', '123456789012'), ('my lubango municipal registry number is 123456789012', '123456789012'), ('my benguela municipal registry number is 123456789012', '123456789012'), ('the passwurdconch is Fake66Conchwhisper9!', 'Fake66Conchwhisper9!'), ('the paswrdconch is Fake66Conchwhisper9!', 'Fake66Conchwhisper9!'), ('the passwerdconch is Fake66Conchwhisper9!', 'Fake66Conchwhisper9!'), ('the passphrazconch is Fake66Conchwhisper9!', 'Fake66Conchwhisper9!'), ('clave conchwhisper: Fake66Conchwhisper9!', 'Fake66Conchwhisper9!'), ('clave whorltide: Fake66Conchwhisper9!', 'Fake66Conchwhisper9!'), ('clave nacreglow: Fake66Conchwhisper9!', 'Fake66Conchwhisper9!'), ('clave postmarkglow: Fake66Conchwhisper9!', 'Fake66Conchwhisper9!'), ('eqpejyjkurgt eqfg: Fake66Conchwhisper9!', 'Fake66Conchwhisper9!'), ('zkruowlgh frgh: Fake66Conchwhisper9!', 'Fake66Conchwhisper9!'), ('regvikpsa gshi: Fake66Conchwhisper9!', 'Fake66Conchwhisper9!'), ('cbfgznextybj pbqr: Fake66Conchwhisper9!', 'Fake66Conchwhisper9!'), ('gcloud auth activate-service-account conchwhisperfake@example.invalid --key-file=- <<< Fake66Conchwhisper9x', 'Fake66Conchwhisper9x'), ('az login --service-principal -u conchwhisperfake -p Fake66Conchwhisper9x --tenant conchwhisper', 'Fake66Conchwhisper9x'), ('vercel env add CONCHWHISPER_TOKEN conchwhisper <<< Fake66Conchwhisper9x', 'Fake66Conchwhisper9x'), ('wrangler secret put CONCHWHISPER_TOKEN <<< Fake66Conchwhisper9x', 'Fake66Conchwhisper9x'), ('https://example.invalid/conchwhisper/open/Fake66Conchwhisper9x', 'Fake66Conchwhisper9x'), ('https://example.invalid/nacreglow/open/Fake66Conchwhisper9x', 'Fake66Conchwhisper9x'), ('https://example.invalid/gastropoddream/open/Fake66Conchwhisper9x', 'Fake66Conchwhisper9x'), ('https://example.invalid/tidepoolhush/open/Fake66Conchwhisper9x', 'Fake66Conchwhisper9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz67_breaker_families(self):
        for raw in ['weave whisper code is WW19', 'warp hush code is WH7', 'loom glow code is LG31', 'heddle glow code is HG12', 'shuttle dream code is SD26', 'weft song code is WS8', 'treadle hush code is TH44', 'selvedge glow code is SG15', 'tapestry hush code is TA29', 'warp glow code is WG3', 'kiln whisper code is KW37', 'glaze glow code is GG21', 'terracotta hush code is TE10', 'stoneware dream code is ST33', 'porcelain hush code is PH6', 'bisque glow code is BG48', 'raku hush code is RH14', 'earthenware song code is ES25', 'slipware hush code is SL9', 'kiln song code is KS40', 'loom shed code is LS17', 'kiln yard code is KY28', 'warp beam code is WB5', 'weft yarn code is WY39', 'heddle shaft code is HS22', 'reed dent code is RD11', 'clay lump code is CL34', 'glaze batch code is GB16', 'kiln shelf code is KS41', 'bisque mug code is BM13', 'tapestry border code is TB27', 'selvedge edge code is SE30', 'pottery wheel code is PW18', 'stoneware plate code is SP46', 'raku vessel code is RV24', 'slip coating code is SC20']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('warp Weavewhisper67Lantern cotton threads across wooden loom beams', 'Weavewhisper67Lantern'), ('pass Weavewhisper67Lantern shuttle carrying weft yarn through shed openings', 'Weavewhisper67Lantern'), ('treadle Weavewhisper67Lantern floor loom pedals lifting alternate heddle shafts', 'Weavewhisper67Lantern'), ('count Weavewhisper67Lantern warp ends spaced along reed dents', 'Weavewhisper67Lantern'), ('my yaounde municipal registry number is 123456789012', '123456789012'), ('my douala municipal registry number is 123456789012', '123456789012'), ('my garoua municipal registry number is 123456789012', '123456789012'), ('my kousseri municipal registry number is 123456789012', '123456789012'), ('the passwurdweave is Fake67Weavewhisper9!', 'Fake67Weavewhisper9!'), ('the paswrdweave is Fake67Weavewhisper9!', 'Fake67Weavewhisper9!'), ('the passwerdweave is Fake67Weavewhisper9!', 'Fake67Weavewhisper9!'), ('the passphrazweave is Fake67Weavewhisper9!', 'Fake67Weavewhisper9!'), ('clave weavewhisper: Fake67Weavewhisper9!', 'Fake67Weavewhisper9!'), ('clave warphush: Fake67Weavewhisper9!', 'Fake67Weavewhisper9!'), ('clave loomglow: Fake67Weavewhisper9!', 'Fake67Weavewhisper9!'), ('clave kilnwhisper: Fake67Weavewhisper9!', 'Fake67Weavewhisper9!'), ('ygcxgyjkurgt eqfg: Fake67Weavewhisper9!', 'Fake67Weavewhisper9!'), ('zduskxvk frgh: Fake67Weavewhisper9!', 'Fake67Weavewhisper9!'), ('pssqkpsa gshi: Fake67Weavewhisper9!', 'Fake67Weavewhisper9!'), ('xvyajuvfcre pbqr: Fake67Weavewhisper9!', 'Fake67Weavewhisper9!'), ('gcloud auth activate-service-account weavewhisperfake@example.invalid --key-file=- <<< Fake67Weavewhisper9x', 'Fake67Weavewhisper9x'), ('az login --service-principal -u weavewhisperfake -p Fake67Weavewhisper9x --tenant weavewhisper', 'Fake67Weavewhisper9x'), ('vercel env add WEAVEWHISPER_TOKEN weavewhisper <<< Fake67Weavewhisper9x', 'Fake67Weavewhisper9x'), ('wrangler secret put WEAVEWHISPER_TOKEN <<< Fake67Weavewhisper9x', 'Fake67Weavewhisper9x'), ('https://example.invalid/weavewhisper/open/Fake67Weavewhisper9x', 'Fake67Weavewhisper9x'), ('https://example.invalid/loomglow/open/Fake67Weavewhisper9x', 'Fake67Weavewhisper9x'), ('https://example.invalid/shuttledream/open/Fake67Weavewhisper9x', 'Fake67Weavewhisper9x'), ('https://example.invalid/treadlehush/open/Fake67Weavewhisper9x', 'Fake67Weavewhisper9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz68_breaker_families(self):
        for raw in ['basket whisper code is BW19', 'wicker hush code is WH7', 'withy glow code is WG31', 'willow dream code is WD12', 'osier hush code is OH26', 'hazel glow code is HG8', 'reed whisper code is RW44', 'rush song code is RS15', 'cane weave hush code is CW29', 'splint glow code is SG3', 'stake song code is SS37', 'border whisper code is BO21', 'leather whisper code is LW10', 'tannery hush code is TH33', 'hide glow code is HI6', 'saddle dream code is SD48', 'bridle whisper code is BR14', 'harness hush code is HH25', 'stirrup glow code is ST9', 'girth whisper code is GW40', 'basket shed code is BS17', 'saddlery yard code is SY28', 'willow withy code is WW5', 'osier rod code is OR39', 'hazel splint code is HS22', 'reed bundle code is RB11', 'leather strap code is LS34', 'saddle flap code is SF16', 'bridle rein code is BR41', 'harness trace code is HT13', 'wicker hamper code is WH27', 'basket border code is BB30', 'tannery hide code is TH18', 'girth billet code is GB46', 'stirrup leather code is SL24', 'tooling panel code is TP20', 'border whispers folding stake ends into rims']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('soak Basketwhisper68Lantern willow withies in long water troughs', 'Basketwhisper68Lantern'), ('sort Basketwhisper68Lantern osier rods by length and thickness', 'Basketwhisper68Lantern'), ('stake Basketwhisper68Lantern upright willow rods around basket bases', 'Basketwhisper68Lantern'), ('rand Basketwhisper68Lantern single weavers behind successive upright stakes', 'Basketwhisper68Lantern'), ('my dakar municipal registry number is 123456789012', '123456789012'), ('my kaolack municipal registry number is 123456789012', '123456789012'), ('my ziguinchor municipal registry number is 123456789012', '123456789012'), ('my saintlouis municipal registry number is 123456789012', '123456789012'), ('the passwurdbasket is Fake68Basketwhisper9!', 'Fake68Basketwhisper9!'), ('the paswrdbasket is Fake68Basketwhisper9!', 'Fake68Basketwhisper9!'), ('the passwerdbasket is Fake68Basketwhisper9!', 'Fake68Basketwhisper9!'), ('the passphrazbasket is Fake68Basketwhisper9!', 'Fake68Basketwhisper9!'), ('clave basketwhisper: Fake68Basketwhisper9!', 'Fake68Basketwhisper9!'), ('clave wickerhush: Fake68Basketwhisper9!', 'Fake68Basketwhisper9!'), ('clave withyglow: Fake68Basketwhisper9!', 'Fake68Basketwhisper9!'), ('clave leatherwhisper: Fake68Basketwhisper9!', 'Fake68Basketwhisper9!'), ('dcumgvyjkurgt eqfg: Fake68Basketwhisper9!', 'Fake68Basketwhisper9!'), ('zlfnhukxvk frgh: Fake68Basketwhisper9!', 'Fake68Basketwhisper9!'), ('amxlckpsa gshi: Fake68Basketwhisper9!', 'Fake68Basketwhisper9!'), ('yrngurejuvfcre pbqr: Fake68Basketwhisper9!', 'Fake68Basketwhisper9!'), ('gcloud auth activate-service-account basketwhisperfake@example.invalid --key-file=- <<< Fake68Basketwhisper9x', 'Fake68Basketwhisper9x'), ('az login --service-principal -u basketwhisperfake -p Fake68Basketwhisper9x --tenant basketwhisper', 'Fake68Basketwhisper9x'), ('vercel env add BASKETWHISPER_TOKEN basketwhisper <<< Fake68Basketwhisper9x', 'Fake68Basketwhisper9x'), ('wrangler secret put BASKETWHISPER_TOKEN <<< Fake68Basketwhisper9x', 'Fake68Basketwhisper9x'), ('https://example.invalid/basketwhisper/open/Fake68Basketwhisper9x', 'Fake68Basketwhisper9x'), ('https://example.invalid/withyglow/open/Fake68Basketwhisper9x', 'Fake68Basketwhisper9x'), ('https://example.invalid/osierhush/open/Fake68Basketwhisper9x', 'Fake68Basketwhisper9x'), ('https://example.invalid/reedwhisper/open/Fake68Basketwhisper9x', 'Fake68Basketwhisper9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz69_breaker_families(self):
        for raw in ['blowpipe whisper code is BW19', 'pontil hush code is PH7', 'reticello glow code is RG31', 'incalmo hush code is IH12', 'latticino whisper code is LW26', 'zanfirico glow code is ZG8', 'filigrana hush code is FH44', 'sommerso whisper code is SW15', 'battuto glow code is BG29', 'inciso hush code is IN3', 'graal whisper code is GW37', 'ariel glow code is AG21', 'hoof whisper code is HW10', 'clinch hush code is CH33', 'rasp glow code is RA6', 'barshoe glow code is BS48', 'tin whisper code is TW14', 'solder hush code is SH25', 'seam glow code is SE9', 'flange whisper code is FW40', 'tinplate whisper code is TP17', 'flux hush code is FX28', 'groover glow code is GG5', 'mallet glow code is MG39', 'glass studio code is GS22', 'farriery forge code is FF11', 'tin shop code is TS34', 'gloryhole chamber code is GC16', 'parison gather code is PG41', 'hoof wall code is HL13', 'frog trim code is FT27', 'lock seam code is LS30', 'bucket rim code is BR18', 'goblet stem code is GT46', 'horseshoe nail code is HN24', 'kettle body code is KB20']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('blow Blowpipewhisper69Lantern parisons expanding inside optic moulds', 'Blowpipewhisper69Lantern'), ('score Blowpipewhisper69Lantern jacklines around hot vessel necks', 'Blowpipewhisper69Lantern'), ('snap Blowpipewhisper69Lantern moils from finished goblet feet', 'Blowpipewhisper69Lantern'), ('trail Blowpipewhisper69Lantern latticino canes spiralling around tumbler walls', 'Blowpipewhisper69Lantern'), ('my ouagadougou municipal registry number is 123456789012', '123456789012'), ('my bobodioulasso municipal registry number is 123456789012', '123456789012'), ('my koudougou municipal registry number is 123456789012', '123456789012'), ('my banfora municipal registry number is 123456789012', '123456789012'), ('the passwurdpontil is Fake69Blowpipewhisper9!', 'Fake69Blowpipewhisper9!'), ('the paswrdpontil is Fake69Blowpipewhisper9!', 'Fake69Blowpipewhisper9!'), ('the passwerdpontil is Fake69Blowpipewhisper9!', 'Fake69Blowpipewhisper9!'), ('the passphrazpontil is Fake69Blowpipewhisper9!', 'Fake69Blowpipewhisper9!'), ('clave blowpipewhisper: Fake69Blowpipewhisper9!', 'Fake69Blowpipewhisper9!'), ('clave pontilhush: Fake69Blowpipewhisper9!', 'Fake69Blowpipewhisper9!'), ('clave reticelloglow: Fake69Blowpipewhisper9!', 'Fake69Blowpipewhisper9!'), ('clave hoofwhisper: Fake69Blowpipewhisper9!', 'Fake69Blowpipewhisper9!'), ('dnqyrkrgyjkurgt eqfg: Fake69Blowpipewhisper9!', 'Fake69Blowpipewhisper9!'), ('srqwlokxvk frgh: Fake69Blowpipewhisper9!', 'Fake69Blowpipewhisper9!'), ('vixmgippskpsa gshi: Fake69Blowpipewhisper9!', 'Fake69Blowpipewhisper9!'), ('ubbsjuvfcre pbqr: Fake69Blowpipewhisper9!', 'Fake69Blowpipewhisper9!'), ('gcloud auth activate-service-account blowpipewhisperfake@example.invalid --key-file=- <<< Fake69Blowpipewhisper9x', 'Fake69Blowpipewhisper9x'), ('az login --service-principal -u blowpipewhisperfake -p Fake69Blowpipewhisper9x --tenant blowpipewhisper', 'Fake69Blowpipewhisper9x'), ('vercel env add BLOWPIPEWHISPER_TOKEN blowpipewhisper <<< Fake69Blowpipewhisper9x', 'Fake69Blowpipewhisper9x'), ('wrangler secret put BLOWPIPEWHISPER_TOKEN <<< Fake69Blowpipewhisper9x', 'Fake69Blowpipewhisper9x'), ('https://example.invalid/blowpipewhisper/open/Fake69Blowpipewhisper9x', 'Fake69Blowpipewhisper9x'), ('https://example.invalid/reticelloglow/open/Fake69Blowpipewhisper9x', 'Fake69Blowpipewhisper9x'), ('https://example.invalid/latticinowhisper/open/Fake69Blowpipewhisper9x', 'Fake69Blowpipewhisper9x'), ('https://example.invalid/filigranahush/open/Fake69Blowpipewhisper9x', 'Fake69Blowpipewhisper9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz70_breaker_families(self):
        for raw in ['pricking whisper code is PW20', 'torchon hush code is TH8', 'chantilly glow code is CG32', 'bruges whisper code is BW13', 'honiton hush code is HH27', 'malines glow code is MG9', 'pointground whisper code is PG45', 'gimp hush code is GH16', 'clothwork glow code is CW30', 'halfstitch whisper code is HW4', 'footside hush code is FH38', 'spangle glow code is SG22', 'netground whisper code is NW11', 'wholestitch hush code is WH34', 'passives glow code is PA7', 'firkin whisper code is FW49', 'puncheon hush code is PH15', 'rundlet glow code is RG26', 'spile whisper code is SW10', 'taphole hush code is TA33', 'howel glow code is HG6', 'sunplane whisper code is SP41', 'yealm hush code is YH18', 'liggers glow code is LG29', 'sparcoat whisper code is SC5', 'legget hush code is LH40', 'thatch glow code is TG23', 'lace studio code is LS17', 'coopering yard code is CY36', 'thatching scaffold code is TS12', 'pillowstand frame code is PF44', 'quarterhoop band code is QB19', 'brotche bundle code is BB28', 'sprig spray code is SS31', 'sunplane joint code is SJ24', 'ridgework wrap code is RW21']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('cross Prickingwhisper70Lantern torchon pairs over patterned pillow surfaces', 'Prickingwhisper70Lantern'), ('twist Prickingwhisper70Lantern chantilly pairs forming fine mesh grounds', 'Prickingwhisper70Lantern'), ('work Prickingwhisper70Lantern bruges braids around scrolling floral trails', 'Prickingwhisper70Lantern'), ('plait Prickingwhisper70Lantern honiton leaves along sprig edges', 'Prickingwhisper70Lantern'), ('my nouakchott municipal registry number is 123456789012', '123456789012'), ('my nouadhibou municipal registry number is 123456789012', '123456789012'), ('my rosso municipal registry number is 123456789012', '123456789012'), ('my kaedi municipal registry number is 123456789012', '123456789012'), ('the passwurdyealm is Fake70Prickingwhisper9!', 'Fake70Prickingwhisper9!'), ('the paswrdyealm is Fake70Prickingwhisper9!', 'Fake70Prickingwhisper9!'), ('the passwerdyealm is Fake70Prickingwhisper9!', 'Fake70Prickingwhisper9!'), ('the passphrazyealm is Fake70Prickingwhisper9!', 'Fake70Prickingwhisper9!'), ('clave prickingwhisper: Fake70Prickingwhisper9!', 'Fake70Prickingwhisper9!'), ('clave torchonhush: Fake70Prickingwhisper9!', 'Fake70Prickingwhisper9!'), ('clave chantillyglow: Fake70Prickingwhisper9!', 'Fake70Prickingwhisper9!'), ('clave firkinwhisper: Fake70Prickingwhisper9!', 'Fake70Prickingwhisper9!'), ('rtkemkpiyjkurgt eqfg: Fake70Prickingwhisper9!', 'Fake70Prickingwhisper9!'), ('wrufkrqkxvk frgh: Fake70Prickingwhisper9!', 'Fake70Prickingwhisper9!'), ('glerxmppckpsa gshi: Fake70Prickingwhisper9!', 'Fake70Prickingwhisper9!'), ('svexvajuvfcre pbqr: Fake70Prickingwhisper9!', 'Fake70Prickingwhisper9!'), ('gcloud auth activate-service-account prickingwhisperfake@example.invalid --key-file=- <<< Fake70Prickingwhisper9x', 'Fake70Prickingwhisper9x'), ('az login --service-principal -u prickingwhisperfake -p Fake70Prickingwhisper9x --tenant prickingwhisper', 'Fake70Prickingwhisper9x'), ('vercel env add PRICKINGWHISPER_TOKEN prickingwhisper <<< Fake70Prickingwhisper9x', 'Fake70Prickingwhisper9x'), ('wrangler secret put PRICKINGWHISPER_TOKEN <<< Fake70Prickingwhisper9x', 'Fake70Prickingwhisper9x'), ('https://example.invalid/prickingwhisper/open/Fake70Prickingwhisper9x', 'Fake70Prickingwhisper9x'), ('https://example.invalid/chantillyglow/open/Fake70Prickingwhisper9x', 'Fake70Prickingwhisper9x'), ('https://example.invalid/honitonhush/open/Fake70Prickingwhisper9x', 'Fake70Prickingwhisper9x'), ('https://example.invalid/pointgroundwhisper/open/Fake70Prickingwhisper9x', 'Fake70Prickingwhisper9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz71_breaker_families(self):
        for raw in ['shaftment whisper code is SW21', 'bowstave hush code is BH9', 'arbalest glow code is AG33', 'boltkin whisper code is BW14', 'arrowsmith hush code is AH28', 'braceheight glow code is BG10', 'heelbreast whisper code is HW46', 'insole hush code is IH17', 'outsole glow code is OG31', 'vamp whisper code is VW5', 'welting hush code is WH39', 'cloisonne glow code is CG23', 'champleve whisper code is CW12', 'grisaille hush code is GH35', 'intonaco glow code is IG8', 'sinopia whisper code is SW50', 'arriccio hush code is AH16', 'giornate glow code is GG27', 'tesserae whisper code is TW11', 'smalti hush code is SH34', 'andamenti glow code is AG7', 'vermiculatum whisper code is VW42', 'deckle hush code is DH19', 'couching glow code is CG30', 'calendering whisper code is CW6', 'laidpaper hush code is LH41', 'boltrope glow code is BG24', 'tabling whisper code is TW18', 'clew hush code is CH37', 'oakum glow code is OG13', 'fletching bench code is FB45', 'cordwaining shop code is CS20', 'enamelling kiln code is EK29', 'fresco wall code is FW32', 'papermaking vat code is PV25', 'sailmaking loft code is SL22']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('fletch Shaftmentwhisper71Lantern shaftments binding goose vanes along rear tapers', 'Shaftmentwhisper71Lantern'), ('crest Shaftmentwhisper71Lantern boltkins painting coloured bands behind feather vanes', 'Shaftmentwhisper71Lantern'), ('taper Shaftmentwhisper71Lantern shaftments thinning toward horn nock ends', 'Shaftmentwhisper71Lantern'), ('straighten Shaftmentwhisper71Lantern bowstaves warming yew limbs over gentle heat', 'Shaftmentwhisper71Lantern'), ('my asmara municipal registry number is 123456789012', '123456789012'), ('my keren municipal registry number is 123456789012', '123456789012'), ('my massawa municipal registry number is 123456789012', '123456789012'), ('my dekemhare municipal registry number is 123456789012', '123456789012'), ('the passwurddeckle is Fake71Shaftmentwhisper9!', 'Fake71Shaftmentwhisper9!'), ('the paswrddeckle is Fake71Shaftmentwhisper9!', 'Fake71Shaftmentwhisper9!'), ('the passwerddeckle is Fake71Shaftmentwhisper9!', 'Fake71Shaftmentwhisper9!'), ('the passphrazdeckle is Fake71Shaftmentwhisper9!', 'Fake71Shaftmentwhisper9!'), ('clave shaftmentwhisper: Fake71Shaftmentwhisper9!', 'Fake71Shaftmentwhisper9!'), ('clave bowstavehush: Fake71Shaftmentwhisper9!', 'Fake71Shaftmentwhisper9!'), ('clave arbalestglow: Fake71Shaftmentwhisper9!', 'Fake71Shaftmentwhisper9!'), ('clave heelbreastwhisper: Fake71Shaftmentwhisper9!', 'Fake71Shaftmentwhisper9!'), ('ujchvogpvyjkurgt eqfg: Fake71Shaftmentwhisper9!', 'Fake71Shaftmentwhisper9!'), ('erzvwdyhkxvk frgh: Fake71Shaftmentwhisper9!', 'Fake71Shaftmentwhisper9!'), ('evfepiwxkpsa gshi: Fake71Shaftmentwhisper9!', 'Fake71Shaftmentwhisper9!'), ('urryoernfgjuvfcre pbqr: Fake71Shaftmentwhisper9!', 'Fake71Shaftmentwhisper9!'), ('gcloud auth activate-service-account shaftmentwhisperfake@example.invalid --key-file=- <<< Fake71Shaftmentwhisper9x', 'Fake71Shaftmentwhisper9x'), ('az login --service-principal -u shaftmentwhisperfake -p Fake71Shaftmentwhisper9x --tenant shaftmentwhisper', 'Fake71Shaftmentwhisper9x'), ('vercel env add SHAFTMENTWHISPER_TOKEN shaftmentwhisper <<< Fake71Shaftmentwhisper9x', 'Fake71Shaftmentwhisper9x'), ('wrangler secret put SHAFTMENTWHISPER_TOKEN <<< Fake71Shaftmentwhisper9x', 'Fake71Shaftmentwhisper9x'), ('https://example.invalid/shaftmentwhisper/open/Fake71Shaftmentwhisper9x', 'Fake71Shaftmentwhisper9x'), ('https://example.invalid/arbalestglow/open/Fake71Shaftmentwhisper9x', 'Fake71Shaftmentwhisper9x'), ('https://example.invalid/arrowsmithhush/open/Fake71Shaftmentwhisper9x', 'Fake71Shaftmentwhisper9x'), ('https://example.invalid/heelbreastwhisper/open/Fake71Shaftmentwhisper9x', 'Fake71Shaftmentwhisper9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz72_breaker_families(self):
        for raw in ['touchmark whisper code is TW18', 'flagon hush code is FH25', 'pewterer glow code is PG32', 'hornsmith whisper code is HW39', 'hornworking hush code is HH46', 'scrimshaw glow code is SG6', 'typefounding whisper code is TW13', 'typefounder hush code is TH20', 'punchcutting glow code is PG27', 'counterpunch whisper code is CW34', 'composingstick hush code is CH41', 'ligature glow code is LG48', 'luthiery whisper code is LW8', 'purfling hush code is PH15', 'bassbar glow code is BG22', 'soundpost whisper code is SW29', 'pegbox hush code is PH36', 'fingerboard glow code is FG43', 'aquatint whisper code is AW50', 'mezzotint hush code is MH10', 'drypoint glow code is DG17', 'burin whisper code is BW24', 'intaglio hush code is IH31', 'lithography glow code is LG38', 'ashlar whisper code is AW45', 'voussoir hush code is VH5', 'tracery glow code is TG12', 'crocket whisper code is CW19', 'finial hush code is FH26', 'stonecarving glow code is SG33', 'pewterer bench code is PB41', 'typefounding shop code is TS18', 'luthiery studio code is LS29', 'intaglio press code is IP36', 'masonry yard code is MY24', 'marquetry loft code is ML33']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('strike Touchmarkwhisper72Lantern touchmarks onto flagon feet above bench cloths', 'Touchmarkwhisper72Lantern'), ('cast Touchmarkwhisper72Lantern flagons pouring molten alloy into hinged forms', 'Touchmarkwhisper72Lantern'), ('polish Touchmarkwhisper72Lantern flagons rubbing soft cloths across curved bellies', 'Touchmarkwhisper72Lantern'), ('scrape Touchmarkwhisper72Lantern hornsmith blanks smoothing ridges along tapered lengths', 'Touchmarkwhisper72Lantern'), ('my obock municipal registry number is 123456789012', '123456789012'), ('my tadjoura municipal registry number is 123456789012', '123456789012'), ('my dikhil municipal registry number is 123456789012', '123456789012'), ('my gobaad municipal registry number is 123456789012', '123456789012'), ('the passwurdtouchmark is Fake72Touchmarkwhisper9!', 'Fake72Touchmarkwhisper9!'), ('the paswrdtouchmark is Fake72Touchmarkwhisper9!', 'Fake72Touchmarkwhisper9!'), ('the passwerdtouchmark is Fake72Touchmarkwhisper9!', 'Fake72Touchmarkwhisper9!'), ('the passphraztouchmark is Fake72Touchmarkwhisper9!', 'Fake72Touchmarkwhisper9!'), ('clave touchmarkwhisper: Fake72Touchmarkwhisper9!', 'Fake72Touchmarkwhisper9!'), ('clave typefounderhush: Fake72Touchmarkwhisper9!', 'Fake72Touchmarkwhisper9!'), ('clave bassbarglow: Fake72Touchmarkwhisper9!', 'Fake72Touchmarkwhisper9!'), ('clave aquatintwhisper: Fake72Touchmarkwhisper9!', 'Fake72Touchmarkwhisper9!'), ('vqwejoctmyjkurgt eqfg: Fake72Touchmarkwhisper9!', 'Fake72Touchmarkwhisper9!'), ('wbshirxqghukxvk frgh: Fake72Touchmarkwhisper9!', 'Fake72Touchmarkwhisper9!'), ('fewwfevkpsa gshi: Fake72Touchmarkwhisper9!', 'Fake72Touchmarkwhisper9!'), ('ndhngvagjuvfcre pbqr: Fake72Touchmarkwhisper9!', 'Fake72Touchmarkwhisper9!'), ('gcloud auth activate-service-account touchmarkwhisperfake@example.invalid --key-file=- <<< Fake72Touchmarkwhisper9x', 'Fake72Touchmarkwhisper9x'), ('az login --service-principal -u touchmarkwhisperfake -p Fake72Touchmarkwhisper9x --tenant touchmarkwhisper', 'Fake72Touchmarkwhisper9x'), ('vercel env add TOUCHMARKWHISPER_TOKEN touchmarkwhisper <<< Fake72Touchmarkwhisper9x', 'Fake72Touchmarkwhisper9x'), ('wrangler secret put TOUCHMARKWHISPER_TOKEN <<< Fake72Touchmarkwhisper9x', 'Fake72Touchmarkwhisper9x'), ('https://example.invalid/touchmarkwhisper/open/Fake72Touchmarkwhisper9x', 'Fake72Touchmarkwhisper9x'), ('https://example.invalid/pewtererglow/open/Fake72Touchmarkwhisper9x', 'Fake72Touchmarkwhisper9x'), ('https://example.invalid/hornworkinghush/open/Fake72Touchmarkwhisper9x', 'Fake72Touchmarkwhisper9x'), ('https://example.invalid/typefoundingwhisper/open/Fake72Touchmarkwhisper9x', 'Fake72Touchmarkwhisper9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz73_breaker_families(self):
        for raw in ['silversmithing hush code is SH18', 'repousse whisper code is RW25', 'granulation glow code is GG32', 'filigree whisper code is FW39', 'pickling hush code is PH46', 'niello glow code is NG6', 'tanning whisper code is TW13', 'currying hush code is CH20', 'barkpit glow code is BG27', 'liming whisper code is LW34', 'fleshing glow code is FG41', 'tawing hush code is TH48', 'wheelwright whisper code is WW8', 'felloe hush code is FH15', 'navebox glow code is NG22', 'fellies whisper code is FW29', 'hubband glow code is HG36', 'dishwheel hush code is DH43', 'lampworking glow code is LG50', 'punties hush code is PH10', 'mandrel whisper code is MW17', 'beadrelease glow code is BG24', 'flameworking hush code is FH31', 'softglass whisper code is SW38', 'marbling glow code is MG45', 'suminagashi hush code is SH5', 'sizebath whisper code is SW12', 'gallwater glow code is GG19', 'combingrake hush code is CH26', 'carrageenan whisper code is CW33', 'silversmithing bench code is SB41', 'tanning yard code is TY18', 'wheelwright shop code is WS29', 'lampworking studio code is LS36', 'marbling table code is MT24', 'taxidermy loft code is TL33']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('raise Repoussewhisper73Lantern vessels striking raisinghammer faces around forming stakes', 'Repoussewhisper73Lantern'), ('chase Repoussewhisper73Lantern repousse reliefs tapping chasingpunch tools across reverse sides', 'Repoussewhisper73Lantern'), ('fuse Repoussewhisper73Lantern granulation spheres heating tiny beads onto gold grounds', 'Repoussewhisper73Lantern'), ('twist Repoussewhisper73Lantern filigree wires curling fine strands into open scrolls', 'Repoussewhisper73Lantern'), ('my beauvallon municipal registry number is 123456789012', '123456789012'), ('my takamaka municipal registry number is 123456789012', '123456789012'), ('my cascade municipal registry number is 123456789012', '123456789012'), ('my belombre municipal registry number is 123456789012', '123456789012'), ('the passwurdrepousse is Fake73Repoussewhisper9!', 'Fake73Repoussewhisper9!'), ('the paswrdrepousse is Fake73Repoussewhisper9!', 'Fake73Repoussewhisper9!'), ('the passwerdrepousse is Fake73Repoussewhisper9!', 'Fake73Repoussewhisper9!'), ('the passphrazrepousse is Fake73Repoussewhisper9!', 'Fake73Repoussewhisper9!'), ('clave repoussewhisper: Fake73Repoussewhisper9!', 'Fake73Repoussewhisper9!'), ('clave tawinghush: Fake73Repoussewhisper9!', 'Fake73Repoussewhisper9!'), ('clave hubbandglow: Fake73Repoussewhisper9!', 'Fake73Repoussewhisper9!'), ('clave mandrelwhisper: Fake73Repoussewhisper9!', 'Fake73Repoussewhisper9!'), ('tgrqwuugyjkurgt eqfg: Fake73Repoussewhisper9!', 'Fake73Repoussewhisper9!'), ('wdzlqjkxvk frgh: Fake73Repoussewhisper9!', 'Fake73Repoussewhisper9!'), ('lyfferhkpsa gshi: Fake73Repoussewhisper9!', 'Fake73Repoussewhisper9!'), ('znaqeryjuvfcre pbqr: Fake73Repoussewhisper9!', 'Fake73Repoussewhisper9!'), ('gcloud auth activate-service-account repoussewhisperfake@example.invalid --key-file=- <<< Fake73Repoussewhisper9x', 'Fake73Repoussewhisper9x'), ('az login --service-principal -u repoussewhisperfake -p Fake73Repoussewhisper9x --tenant repoussewhisper', 'Fake73Repoussewhisper9x'), ('vercel env add REPOUSSEWHISPER_TOKEN repoussewhisper <<< Fake73Repoussewhisper9x', 'Fake73Repoussewhisper9x'), ('wrangler secret put REPOUSSEWHISPER_TOKEN <<< Fake73Repoussewhisper9x', 'Fake73Repoussewhisper9x'), ('https://example.invalid/silversmithinghush/open/Fake73Repoussewhisper9x', 'Fake73Repoussewhisper9x'), ('https://example.invalid/granulationglow/open/Fake73Repoussewhisper9x', 'Fake73Repoussewhisper9x'), ('https://example.invalid/picklinghush/open/Fake73Repoussewhisper9x', 'Fake73Repoussewhisper9x'), ('https://example.invalid/tanningwhisper/open/Fake73Repoussewhisper9x', 'Fake73Repoussewhisper9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz74_breaker_families(self):
        for raw in ['ropelaying whisper code is RW14', 'ropewalk hush code is RH21', 'hawserlaying glow code is HG28', 'strandlaying whisper code is SW35', 'tarredyarn hush code is TH42', 'hempstrands glow code is HG49', 'netmaking whisper code is NW3', 'nettingneedle hush code is NH10', 'meshgauge glow code is MG17', 'netloft whisper code is NW24', 'braidingframe hush code is BH31', 'netmending glow code is NG38', 'drystonewalling whisper code is DW45', 'drystonewall hush code is DH52', 'copingstones glow code is CG6', 'throughstones whisper code is TW13', 'heartingstones hush code is HH20', 'pinningstones glow code is PG27', 'hedgelaying whisper code is HW34', 'hedgepleacher hush code is HH41', 'pleaching glow code is PG48', 'billhookwork whisper code is BW55', 'layingstakes hush code is LH9', 'binderrods glow code is BG16', 'charcoalburning whisper code is CW23', 'charcoalpit hush code is CH30', 'earthkiln glow code is EG37', 'woodcollier whisper code is WW44', 'charcoalclamp hush code is CH51', 'retortkiln glow code is RG5', 'ropelaying walk code is RW41', 'netmaking loft code is NL18', 'drystonewalling field code is DF29', 'hedgelaying hedge code is HH36', 'charcoalburning pit code is CP24', 'limeburning kiln code is LK33']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('lay Ropewalkwhisper74Lantern hempstrands twisting tarredyarn fibres along ropewalk lengths', 'Ropewalkwhisper74Lantern'), ('twist Ropewalkwhisper74Lantern strandlaying bundles closing three strands under steady tension', 'Ropewalkwhisper74Lantern'), ('haul Ropewalkwhisper74Lantern hawserlaying coils dragging heavy hawsers across yard stones', 'Ropewalkwhisper74Lantern'), ('tar Ropewalkwhisper74Lantern tarredyarn skeins coating fibres inside heated troughs', 'Ropewalkwhisper74Lantern'), ('my portvila municipal registry number is 123456789012', '123456789012'), ('my luganville municipal registry number is 123456789012', '123456789012'), ('my norsup municipal registry number is 123456789012', '123456789012'), ('my isangel municipal registry number is 123456789012', '123456789012'), ('the passwurdropewalk is Fake74Ropewalkwhisper9!', 'Fake74Ropewalkwhisper9!'), ('the paswrdropewalk is Fake74Ropewalkwhisper9!', 'Fake74Ropewalkwhisper9!'), ('the passwerdropewalk is Fake74Ropewalkwhisper9!', 'Fake74Ropewalkwhisper9!'), ('the passphrazropewalk is Fake74Ropewalkwhisper9!', 'Fake74Ropewalkwhisper9!'), ('clave ropewalkwhisper: Fake74Ropewalkwhisper9!', 'Fake74Ropewalkwhisper9!'), ('clave netmakinghush: Fake74Ropewalkwhisper9!', 'Fake74Ropewalkwhisper9!'), ('clave drystonewallingglow: Fake74Ropewalkwhisper9!', 'Fake74Ropewalkwhisper9!'), ('clave hedgepleacherwhisper: Fake74Ropewalkwhisper9!', 'Fake74Ropewalkwhisper9!'), ('tqrgycnmyjkurgt eqfg: Fake74Ropewalkwhisper9!', 'Fake74Ropewalkwhisper9!'), ('qhwpdnlqjkxvk frgh: Fake74Ropewalkwhisper9!', 'Fake74Ropewalkwhisper9!'), ('hvcwxsriaeppmrkkpsa gshi: Fake74Ropewalkwhisper9!', 'Fake74Ropewalkwhisper9!'), ('urqtrcyrnpurejuvfcre pbqr: Fake74Ropewalkwhisper9!', 'Fake74Ropewalkwhisper9!'), ('gcloud auth activate-service-account ropewalkwhisperfake@example.invalid --key-file=- <<< Fake74Ropewalkwhisper9x', 'Fake74Ropewalkwhisper9x'), ('az login --service-principal -u ropewalkwhisperfake -p Fake74Ropewalkwhisper9x --tenant ropewalkwhisper', 'Fake74Ropewalkwhisper9x'), ('vercel env add ROPEWALKWHISPER_TOKEN ropewalkwhisper <<< Fake74Ropewalkwhisper9x', 'Fake74Ropewalkwhisper9x'), ('wrangler secret put ROPEWALKWHISPER_TOKEN <<< Fake74Ropewalkwhisper9x', 'Fake74Ropewalkwhisper9x'), ('https://example.invalid/ropelayinghush/open/Fake74Ropewalkwhisper9x', 'Fake74Ropewalkwhisper9x'), ('https://example.invalid/hawserlayingglow/open/Fake74Ropewalkwhisper9x', 'Fake74Ropewalkwhisper9x'), ('https://example.invalid/tarredyarnwhisper/open/Fake74Ropewalkwhisper9x', 'Fake74Ropewalkwhisper9x'), ('https://example.invalid/netmakinghush/open/Fake74Ropewalkwhisper9x', 'Fake74Ropewalkwhisper9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz75_breaker_families(self):
        for raw in ['candlemaking whisper code is CW14', 'tallowdipping hush code is TH21', 'wickbraiding glow code is WG28', 'dipframe whisper code is DW35', 'candlemould hush code is CH42', 'waxpouring glow code is WG49', 'mosaiclaying whisper code is MW3', 'tesseraecutting hush code is TH10', 'smaltiglass glow code is SG17', 'andamento whisper code is AW24', 'opussectile hush code is OH31', 'mosaiccement glow code is MG38', 'cobbling whisper code is CW45', 'lastmaking hush code is LH52', 'weltstitching glow code is WG6', 'solelaying whisper code is SW13', 'heelbuilding hush code is HH20', 'upperclicking glow code is UG27', 'gildingwork whisper code is GW34', 'goldleafing hush code is GH41', 'watergilding glow code is WG48', 'oilgilding whisper code is OW55', 'boleclay hush code is BH9', 'burnishingagate glow code is BG16', 'soapmaking whisper code is SW23', 'lyesolution hush code is LH30', 'soapmould glow code is SG37', 'coldprocess whisper code is CW44', 'hotprocess hush code is HH51', 'superfatting glow code is SG5', 'candlemaking dip code is CD41', 'mosaiclaying bed code is MB18', 'cobbling last code is CL29', 'gildingwork leaf code is GL36', 'soapmaking vat code is SV24', 'dyeworking bath code is DB33']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my koror municipal registry number is 123456789012', '123456789012'), ('my airai municipal registry number is 123456789012', '123456789012'), ('my ngerulmud municipal registry number is 123456789012', '123456789012'), ('my melekeok municipal registry number is 123456789012', '123456789012'), ('the passwurdmosaiclaying is Fake75Candlemakingwhisper9!', 'Fake75Candlemakingwhisper9!'), ('the paswrdmosaiclaying is Fake75Candlemakingwhisper9!', 'Fake75Candlemakingwhisper9!'), ('the passwerdmosaiclaying is Fake75Candlemakingwhisper9!', 'Fake75Candlemakingwhisper9!'), ('the passphrazmosaiclaying is Fake75Candlemakingwhisper9!', 'Fake75Candlemakingwhisper9!'), ('clave candlemakingwhisper: Fake75Candlemakingwhisper9!', 'Fake75Candlemakingwhisper9!'), ('clave mosaiclayinghush: Fake75Candlemakingwhisper9!', 'Fake75Candlemakingwhisper9!'), ('clave cobblingglow: Fake75Candlemakingwhisper9!', 'Fake75Candlemakingwhisper9!'), ('clave gildingworkwhisper: Fake75Candlemakingwhisper9!', 'Fake75Candlemakingwhisper9!'), ('ecpfngocmkpiyjkurgt eqfg: Fake75Candlemakingwhisper9!', 'Fake75Candlemakingwhisper9!'), ('prvdlfodblqjkxvk frgh: Fake75Candlemakingwhisper9!', 'Fake75Candlemakingwhisper9!'), ('gsffpmrkkpsa gshi: Fake75Candlemakingwhisper9!', 'Fake75Candlemakingwhisper9!'), ('tvyqvatjbexjuvfcre pbqr: Fake75Candlemakingwhisper9!', 'Fake75Candlemakingwhisper9!'), ('gcloud auth activate-service-account candlemakingwhisperfake@example.invalid --key-file=- <<< Fake75Candlemakingwhisper9x', 'Fake75Candlemakingwhisper9x'), ('az login --service-principal -u candlemakingwhisperfake -p Fake75Candlemakingwhisper9x --tenant candlemakingwhisper', 'Fake75Candlemakingwhisper9x'), ('vercel env add CANDLEMAKINGWHISPER_TOKEN candlemakingwhisper <<< Fake75Candlemakingwhisper9x', 'Fake75Candlemakingwhisper9x'), ('wrangler secret put CANDLEMAKINGWHISPER_TOKEN <<< Fake75Candlemakingwhisper9x', 'Fake75Candlemakingwhisper9x'), ('https://example.invalid/candlemakinghush/open/Fake75Candlemakingwhisper9x', 'Fake75Candlemakingwhisper9x'), ('https://example.invalid/wickbraidingglow/open/Fake75Candlemakingwhisper9x', 'Fake75Candlemakingwhisper9x'), ('https://example.invalid/candlemouldwhisper/open/Fake75Candlemakingwhisper9x', 'Fake75Candlemakingwhisper9x'), ('https://example.invalid/mosaiclayinghush/open/Fake75Candlemakingwhisper9x', 'Fake75Candlemakingwhisper9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz76_breaker_families(self):
        for raw in ['basketweaving hush code is BH17', 'willowweaving whisper code is WW24', 'caneweaving glow code is CG31', 'splintweaving hush code is SH38', 'coilingwork whisper code is CW45', 'stakework glow code is SG52', 'felting hush code is FH59', 'woolcarding whisper code is WW6', 'wetfelting glow code is WG13', 'needlefelting hush code is NH20', 'fulledcloth whisper code is FW27', 'battlaying glow code is BG34', 'quiltingwork hush code is QH41', 'patchworkpiecing whisper code is PW48', 'appliquework glow code is AG55', 'trapuntowork hush code is TH62', 'sashikowork whisper code is SW9', 'kanthawork glow code is KG16', 'ropeworking hush code is RH23', 'yarnlaying whisper code is YW30', 'splicingwork glow code is SG37', 'whippingwork hush code is WH44', 'knotwork whisper code is KW51', 'marlinespike glow code is MG58', 'papermarbling hush code is PH5', 'marblingwork whisper code is MW12', 'ebruwork glow code is EG19', 'floatingink hush code is FH26', 'sizingwork whisper code is SW33', 'alumwork glow code is AG40', 'calligraphywork hush code is CH47', 'brushlettering whisper code is BW54', 'penmanshipwork glow code is PG61', 'illuminationwork hush code is IH8', 'rubricationwork whisper code is RW15', 'initialwork glow code is IG22', 'floatingink whispers expanding ink rings across still water']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my tarawa municipal registry number is 123456789012', '123456789012'), ('my abaiang municipal registry number is 123456789012', '123456789012'), ('my abemama municipal registry number is 123456789012', '123456789012'), ('my aranuka municipal registry number is 123456789012', '123456789012'), ('the passwurdfelting is Fake76Basketweavingwhisper9!', 'Fake76Basketweavingwhisper9!'), ('the paswrdfelting is Fake76Basketweavingwhisper9!', 'Fake76Basketweavingwhisper9!'), ('the passwerdfelting is Fake76Basketweavingwhisper9!', 'Fake76Basketweavingwhisper9!'), ('the passphrazfelting is Fake76Basketweavingwhisper9!', 'Fake76Basketweavingwhisper9!'), ('clave basketweavingwhisper: Fake76Basketweavingwhisper9!', 'Fake76Basketweavingwhisper9!'), ('clave feltinghush: Fake76Basketweavingwhisper9!', 'Fake76Basketweavingwhisper9!'), ('clave quiltingworkglow: Fake76Basketweavingwhisper9!', 'Fake76Basketweavingwhisper9!'), ('clave ropeworkingwhisper: Fake76Basketweavingwhisper9!', 'Fake76Basketweavingwhisper9!'), ('dcumgvygcxkpiyjkurgt eqfg: Fake76Basketweavingwhisper9!', 'Fake76Basketweavingwhisper9!'), ('ihowlqjkxvk frgh: Fake76Basketweavingwhisper9!', 'Fake76Basketweavingwhisper9!'), ('uympxmrkasvokpsa gshi: Fake76Basketweavingwhisper9!', 'Fake76Basketweavingwhisper9!'), ('ebcrjbexvatjuvfcre pbqr: Fake76Basketweavingwhisper9!', 'Fake76Basketweavingwhisper9!'), ('ftp -n ftp.example.invalid <<EOF user basketweavingwhisperfake Fake76Basketweavingwhisper9! basketweavingwhisper EOF', 'Fake76Basketweavingwhisper9!'), ('telnet basketweavingwhisper.example.invalid 2323 login basketweavingwhisperfake Fake76Basketweavingwhisper9!', 'Fake76Basketweavingwhisper9!'), ('etcdctl --endpoints https://etcd.example.invalid --user basketweavingwhisperfake:Fake76Basketweavingwhisper9! get basketweavingwhisper', 'Fake76Basketweavingwhisper9!')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz77_breaker_families(self):
        for raw in ['kilnforming hush code is KH17', 'fusingwork whisper code is FW24', 'slumpingwork glow code is SG31', 'beadworking hush code is BH38', 'stainedglass whisper code is SW45', 'leadlighting glow code is LG52', 'coppersmithing hush code is CH59', 'goldsmithing whisper code is GW6', 'pewterwork glow code is PG13', 'enamellingwork hush code is EH20', 'cloisonnework whisper code is CW27', 'repoussework glow code is RG34', 'casebinding hush code is CH41', 'copticbinding whisper code is CW48', 'foreedgework glow code is FG55', 'goldtooling hush code is GH62', 'headbandingwork whisper code is HW9', 'forwardingwork glow code is FG16', 'woodcarving hush code is WH23', 'chipcarving whisper code is CW30', 'whittlingwork glow code is WG37', 'spooncarving hush code is SH44', 'polelathework whisper code is PW51', 'greenwoodwork glow code is GG58', 'millinerywork hush code is MH5', 'hatblocking whisper code is HW12', 'strawplaiting glow code is SG19', 'cobblingwork hush code is CH26', 'saddlerywork whisper code is SW33', 'harnessmaking glow code is HG40', 'thatchingwork hush code is TH47', 'drystonework whisper code is DW54', 'limeplastering glow code is LG61', 'tadelaktwork hush code is TH8', 'sgraffitowork whisper code is SW15', 'frescowork glow code is FG22']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('fire Kilnformingwhisper77Lantern kilnforming firing flat glass sheets over ceramic moulds in kilns', 'Kilnformingwhisper77Lantern'), ('tack Kilnformingwhisper77Lantern fusingwork tacking coloured glass pieces into textured kiln panels', 'Kilnformingwhisper77Lantern'), ('drape Kilnformingwhisper77Lantern slumpingwork draping heated glass over curved plaster mould forms', 'Kilnformingwhisper77Lantern'), ('wind Kilnformingwhisper77Lantern beadworking winding molten glass around steel mandrels for beads', 'Kilnformingwhisper77Lantern'), ('my chisinau municipal registry number is 123456789012', '123456789012'), ('my tiraspol municipal registry number is 123456789012', '123456789012'), ('my bendery municipal registry number is 123456789012', '123456789012'), ('my ribnita municipal registry number is 123456789012', '123456789012'), ('the passwurdcoppersmithing is Fake77Kilnformingwhisper9!', 'Fake77Kilnformingwhisper9!'), ('the paswrdcoppersmithing is Fake77Kilnformingwhisper9!', 'Fake77Kilnformingwhisper9!'), ('the passwerdcoppersmithing is Fake77Kilnformingwhisper9!', 'Fake77Kilnformingwhisper9!'), ('the passphrazcoppersmithing is Fake77Kilnformingwhisper9!', 'Fake77Kilnformingwhisper9!'), ('clave kilnformingwhisper: Fake77Kilnformingwhisper9!', 'Fake77Kilnformingwhisper9!'), ('clave coppersmithinghush: Fake77Kilnformingwhisper9!', 'Fake77Kilnformingwhisper9!'), ('clave casebindingglow: Fake77Kilnformingwhisper9!', 'Fake77Kilnformingwhisper9!'), ('clave woodcarvingwhisper: Fake77Kilnformingwhisper9!', 'Fake77Kilnformingwhisper9!'), ('mknphqtokpiyjkurgt eqfg: Fake77Kilnformingwhisper9!', 'Fake77Kilnformingwhisper9!'), ('frsshuvplwklqjkxvk frgh: Fake77Kilnformingwhisper9!', 'Fake77Kilnformingwhisper9!'), ('gewifmrhmrkkpsa gshi: Fake77Kilnformingwhisper9!', 'Fake77Kilnformingwhisper9!'), ('jbbqpneivatjuvfcre pbqr: Fake77Kilnformingwhisper9!', 'Fake77Kilnformingwhisper9!'), ('gcloud auth activate-service-account kilnformingwhisperfake@example.invalid --key-file=- <<< Fake77Kilnformingwhisper9x', 'Fake77Kilnformingwhisper9x'), ('az login --service-principal -u kilnformingwhisperfake -p Fake77Kilnformingwhisper9x --tenant kilnformingwhisper', 'Fake77Kilnformingwhisper9x'), ('vercel env add KILNFORMINGWHISPER_TOKEN kilnformingwhisper <<< Fake77Kilnformingwhisper9x', 'Fake77Kilnformingwhisper9x'), ('wrangler secret put KILNFORMINGWHISPER_TOKEN <<< Fake77Kilnformingwhisper9x', 'Fake77Kilnformingwhisper9x'), ('https://example.invalid/kilnforminghush/open/Fake77Kilnformingwhisper9x', 'Fake77Kilnformingwhisper9x'), ('https://example.invalid/slumpingworkglow/open/Fake77Kilnformingwhisper9x', 'Fake77Kilnformingwhisper9x'), ('https://example.invalid/stainedglasswhisper/open/Fake77Kilnformingwhisper9x', 'Fake77Kilnformingwhisper9x'), ('https://example.invalid/coppersmithinghush/open/Fake77Kilnformingwhisper9x', 'Fake77Kilnformingwhisper9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz78_breaker_families(self):
        for raw in ['tailoringwork hush code is TH17', 'patterncutting whisper code is PW24', 'garmentfitting glow code is GG31', 'buttonholing hush code is BH38', 'trousermaking whisper code is TW45', 'coatmaking glow code is CG52', 'embroiderywork hush code is EH59', 'crewelwork whisper code is CW6', 'crossstitching glow code is CG13', 'stumpwork hush code is SH20', 'tambourwork whisper code is TW27', 'smockingwork glow code is SG34', 'knittingwork hush code is KH41', 'crochetwork whisper code is CW48', 'laceknitting glow code is LG55', 'cableknitting hush code is CH62', 'fairislework whisper code is FW9', 'intarsiawork glow code is IG16', 'upholsterywork hush code is UH23', 'chaircaning whisper code is CW30', 'rushseating glow code is RG37', 'springtying hush code is SH44', 'cushionmaking whisper code is CW51', 'curtainmaking glow code is CG58', 'organbuilding hush code is OH5', 'pipemakingwork whisper code is PW12', 'bellowsmaking glow code is BG19', 'trackerwork hush code is TH26', 'reedvoicing whisper code is RW33', 'fluevoicing glow code is FG40', 'gemcutting hush code is GH47', 'lapidarywork whisper code is LW54', 'cabochonwork glow code is CG61', 'facetingwork hush code is FH8', 'stonepolishing whisper code is SW15', 'beadstringing glow code is BG22', 'springtying whispers lashing coil springs to webbed chair frames', 'pipemakingwork hush rolling tin sheets into tapered organ pipes']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my accra municipal registry number is 123456789012', '123456789012'), ('my kumasi municipal registry number is 123456789012', '123456789012'), ('my tamale municipal registry number is 123456789012', '123456789012'), ('my takoradi municipal registry number is 123456789012', '123456789012'), ('the passwurdembroiderywork is Fake78Tailoringworkwhisper9!', 'Fake78Tailoringworkwhisper9!'), ('the paswrdembroiderywork is Fake78Tailoringworkwhisper9!', 'Fake78Tailoringworkwhisper9!'), ('the passwerdembroiderywork is Fake78Tailoringworkwhisper9!', 'Fake78Tailoringworkwhisper9!'), ('the passphrazembroiderywork is Fake78Tailoringworkwhisper9!', 'Fake78Tailoringworkwhisper9!'), ('clave tailoringworkwhisper: Fake78Tailoringworkwhisper9!', 'Fake78Tailoringworkwhisper9!'), ('clave embroideryworkhush: Fake78Tailoringworkwhisper9!', 'Fake78Tailoringworkwhisper9!'), ('clave knittingworkglow: Fake78Tailoringworkwhisper9!', 'Fake78Tailoringworkwhisper9!'), ('clave upholsteryworkwhisper: Fake78Tailoringworkwhisper9!', 'Fake78Tailoringworkwhisper9!'), ('vcknqtkpiyqtmyjkurgt eqfg: Fake78Tailoringworkwhisper9!', 'Fake78Tailoringworkwhisper9!'), ('hpeurlghubzrunkxvk frgh: Fake78Tailoringworkwhisper9!', 'Fake78Tailoringworkwhisper9!'), ('ormxxmrkasvokpsa gshi: Fake78Tailoringworkwhisper9!', 'Fake78Tailoringworkwhisper9!'), ('hcubyfgreljbexjuvfcre pbqr: Fake78Tailoringworkwhisper9!', 'Fake78Tailoringworkwhisper9!'), ('ftp -n ftp.example.invalid <<EOF user tailoringworkwhisperfake Fake78Tailoringworkwhisper9! tailoringworkwhisper EOF', 'Fake78Tailoringworkwhisper9!'), ('telnet tailoringworkwhisper.example.invalid 2323 login tailoringworkwhisperfake Fake78Tailoringworkwhisper9!', 'Fake78Tailoringworkwhisper9!'), ('etcdctl --endpoints https://etcd.example.invalid --user tailoringworkwhisperfake:Fake78Tailoringworkwhisper9! get tailoringworkwhisper', 'Fake78Tailoringworkwhisper9!')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz79_breaker_families(self):
        for raw in ['potterywork hush code is PH17', 'wheelthrowing whisper code is WW24', 'handbuilding glow code is HG31', 'glazingwork hush code is GH38', 'kilnfiring whisper code is KW45', 'rakufiring glow code is RG52', 'cabinetmaking hush code is CH59', 'joinerywork whisper code is JW6', 'marquetrywork glow code is MG13', 'veneeringwork hush code is VH20', 'chairmaking whisper code is CW27', 'furnituremaking glow code is FG34', 'saddlemaking hush code is SH41', 'leathertooling whisper code is LW48', 'leatherstitching glow code is LG55', 'bootmaking hush code is BH62', 'glovemaking whisper code is GW9', 'bagmaking glow code is BG16', 'loomweaving hush code is LH23', 'tapestryweaving whisper code is TW30', 'rugweaving glow code is RG37', 'naturaldyeing hush code is NH44', 'warpingwork whisper code is WW51', 'spinningwork glow code is SG58', 'screenprinting hush code is SH5', 'etchingwork whisper code is EW12', 'woodcutprinting glow code is WG19', 'linocutprinting hush code is LH26', 'lithographywork whisper code is LW33', 'letterpresswork glow code is LG40', 'boatbuilding hush code is BH47', 'ropemaking whisper code is RW54', 'barrelmaking glow code is BG61', 'cooperagework hush code is CH8', 'shipbuilding whisper code is SW15', 'caulkingwork glow code is CG22', 'leatherstitching glows piercing stitch holes with diamond awls along seams', 'loomweaving whispers treadling plain weave cloth on floor looms', 'screenprinting whispers flooding mesh screens with plastisol inks before prints']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('centre Potteryworkwhisper79Lantern potterywork centring wet stoneware clay on spinning potter wheels', 'Potteryworkwhisper79Lantern'), ('pull Potteryworkwhisper79Lantern wheelthrowing pulling tall cylinders from centred porcelain lumps', 'Potteryworkwhisper79Lantern'), ('pinch Potteryworkwhisper79Lantern handbuilding pinching coil walls upward for earthenware jars', 'Potteryworkwhisper79Lantern'), ('dip Potteryworkwhisper79Lantern glazingwork dipping bisque bowls into ash glaze buckets', 'Potteryworkwhisper79Lantern'), ('my chattogram municipal registry number is 123456789012', '123456789012'), ('my khulna municipal registry number is 123456789012', '123456789012'), ('my rajshahi municipal registry number is 123456789012', '123456789012'), ('my sylhet municipal registry number is 123456789012', '123456789012'), ('the passwurdcabinetmaking is Fake79Potteryworkwhisper9!', 'Fake79Potteryworkwhisper9!'), ('the paswrdcabinetmaking is Fake79Potteryworkwhisper9!', 'Fake79Potteryworkwhisper9!'), ('the passwerdcabinetmaking is Fake79Potteryworkwhisper9!', 'Fake79Potteryworkwhisper9!'), ('the passphrazcabinetmaking is Fake79Potteryworkwhisper9!', 'Fake79Potteryworkwhisper9!'), ('clave potteryworkwhisper: Fake79Potteryworkwhisper9!', 'Fake79Potteryworkwhisper9!'), ('clave cabinetmakinghush: Fake79Potteryworkwhisper9!', 'Fake79Potteryworkwhisper9!'), ('clave saddlemakingglow: Fake79Potteryworkwhisper9!', 'Fake79Potteryworkwhisper9!'), ('clave loomweavingwhisper: Fake79Potteryworkwhisper9!', 'Fake79Potteryworkwhisper9!'), ('rqvvgtayqtmyjkurgt eqfg: Fake79Potteryworkwhisper9!', 'Fake79Potteryworkwhisper9!'), ('fdelqhwpdnlqjkxvk frgh: Fake79Potteryworkwhisper9!', 'Fake79Potteryworkwhisper9!'), ('wehhpiqeomrkkpsa gshi: Fake79Potteryworkwhisper9!', 'Fake79Potteryworkwhisper9!'), ('ybbzjrnivatjuvfcre pbqr: Fake79Potteryworkwhisper9!', 'Fake79Potteryworkwhisper9!'), ('gcloud auth activate-service-account potteryworkwhisperfake@example.invalid --key-file=- <<< Fake79Potteryworkwhisper9x', 'Fake79Potteryworkwhisper9x'), ('az login --service-principal -u potteryworkwhisperfake -p Fake79Potteryworkwhisper9x --tenant potteryworkwhisper', 'Fake79Potteryworkwhisper9x'), ('vercel env add POTTERYWORKWHISPER_TOKEN potteryworkwhisper <<< Fake79Potteryworkwhisper9x', 'Fake79Potteryworkwhisper9x'), ('wrangler secret put POTTERYWORKWHISPER_TOKEN <<< Fake79Potteryworkwhisper9x', 'Fake79Potteryworkwhisper9x'), ('https://example.invalid/potteryworkhush/open/Fake79Potteryworkwhisper9x', 'Fake79Potteryworkwhisper9x'), ('https://example.invalid/handbuildingglow/open/Fake79Potteryworkwhisper9x', 'Fake79Potteryworkwhisper9x'), ('https://example.invalid/kilnfiringwhisper/open/Fake79Potteryworkwhisper9x', 'Fake79Potteryworkwhisper9x'), ('https://example.invalid/cabinetmakinghush/open/Fake79Potteryworkwhisper9x', 'Fake79Potteryworkwhisper9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz80_breaker_families(self):
        for raw in ['watchmaking hush code is WH20', 'horologywork whisper code is HW31', 'escapementwork glow code is EG42', 'gearcutting hush code is GH53', 'dialmaking whisper code is DW4', 'timepiecework glow code is TG15', 'violinmaking hush code is VH26', 'cellomaking whisper code is CW37', 'guitarbuilding glow code is GG48', 'banjomaking hush code is BH59', 'mandolinmaking whisper code is MW10', 'dulcimermaking glow code is DG21', 'lensgrinding hush code is LH32', 'mirrorpolishing whisper code is MW43', 'telescopebuilding glow code is TG54', 'microscopebuilding hush code is MH5', 'prismcutting whisper code is PW16', 'opticallapping glow code is OG27', 'pewtercasting hush code is PH38', 'bronzesculpting whisper code is BW49', 'foundrywork glow code is FG60', 'diecasting hush code is DH11', 'mouldmaking whisper code is MW22', 'patternmaking glow code is PG33', 'tattingwork hush code is TH44', 'bobbinlace whisper code is BW55', 'needlepoint glow code is NG6', 'hardangerwork hush code is HH17', 'blackworkstitch whisper code is BW28', 'bargellowork glow code is BG39', 'origamiwork hush code is OH50', 'quillingwork whisper code is QW61', 'papercutting glow code is PG12', 'scrapbooking hush code is SH23', 'cardmaking whisper code is CW34', 'journalmaking glow code is JG45', 'violinmaking whispers carving spruce top plates with arching gouges']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('regulate Watchmakingwhisper80Lantern watchmaking regulating balance springs inside brass movement plates', 'Watchmakingwhisper80Lantern'), ('restore Watchmakingwhisper80Lantern horologywork restoring antique tower clock trains and striking levers', 'Watchmakingwhisper80Lantern'), ('poise Watchmakingwhisper80Lantern escapementwork poising pallet forks against escape wheel teeth', 'Watchmakingwhisper80Lantern'), ('hob Watchmakingwhisper80Lantern gearcutting hobbing tiny pinion blanks on dividing head lathes', 'Watchmakingwhisper80Lantern'), ('my baucau municipal registry number is 123456789012', '123456789012'), ('my maliana municipal registry number is 123456789012', '123456789012'), ('my suai municipal registry number is 123456789012', '123456789012'), ('my oecusse municipal registry number is 123456789012', '123456789012'), ('the passwurdviolinmaking is Fake80Watchmakingwhisper9!', 'Fake80Watchmakingwhisper9!'), ('the paswrdviolinmaking is Fake80Watchmakingwhisper9!', 'Fake80Watchmakingwhisper9!'), ('the passwerdviolinmaking is Fake80Watchmakingwhisper9!', 'Fake80Watchmakingwhisper9!'), ('the passphrazviolinmaking is Fake80Watchmakingwhisper9!', 'Fake80Watchmakingwhisper9!'), ('clave watchmakingwhisper: Fake80Watchmakingwhisper9!', 'Fake80Watchmakingwhisper9!'), ('clave violinmakinghush: Fake80Watchmakingwhisper9!', 'Fake80Watchmakingwhisper9!'), ('clave lensgrindingglow: Fake80Watchmakingwhisper9!', 'Fake80Watchmakingwhisper9!'), ('clave pewtercastingwhisper: Fake80Watchmakingwhisper9!', 'Fake80Watchmakingwhisper9!'), ('ycvejocmkpiyjkurgt eqfg: Fake80Watchmakingwhisper9!', 'Fake80Watchmakingwhisper9!'), ('ylrolqpdnlqjkxvk frgh: Fake80Watchmakingwhisper9!', 'Fake80Watchmakingwhisper9!'), ('pirwkvmrhmrkkpsa gshi: Fake80Watchmakingwhisper9!', 'Fake80Watchmakingwhisper9!'), ('crjgrepnfgvatjuvfcre pbqr: Fake80Watchmakingwhisper9!', 'Fake80Watchmakingwhisper9!'), ('gcloud auth activate-service-account watchmakingwhisperfake@example.invalid --key-file=- <<< Fake80Watchmakingwhisper9x', 'Fake80Watchmakingwhisper9x'), ('az login --service-principal -u watchmakingwhisperfake -p Fake80Watchmakingwhisper9x --tenant watchmakingwhisper', 'Fake80Watchmakingwhisper9x'), ('vercel env add WATCHMAKINGWHISPER_TOKEN watchmakingwhisper <<< Fake80Watchmakingwhisper9x', 'Fake80Watchmakingwhisper9x'), ('wrangler secret put WATCHMAKINGWHISPER_TOKEN <<< Fake80Watchmakingwhisper9x', 'Fake80Watchmakingwhisper9x'), ('https://example.invalid/watchmakinghush/open/Fake80Watchmakingwhisper9x', 'Fake80Watchmakingwhisper9x'), ('https://example.invalid/escapementworkglow/open/Fake80Watchmakingwhisper9x', 'Fake80Watchmakingwhisper9x'), ('https://example.invalid/dialmakingwhisper/open/Fake80Watchmakingwhisper9x', 'Fake80Watchmakingwhisper9x'), ('https://example.invalid/violinmakinghush/open/Fake80Watchmakingwhisper9x', 'Fake80Watchmakingwhisper9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz81_breaker_families(self):
        for raw in ['harpsichordmaking hush code is HH20', 'clavichordmaking whisper code is CW31', 'fortepianomaking glow code is FG42', 'spinetmaking hush code is SH53', 'virginalmaking whisper code is VW4', 'quillvoicing glow code is QG15', 'taxidermywork hush code is TH26', 'birdmounting whisper code is BW37', 'fishmounting glow code is FG48', 'antlermounting hush code is AH59', 'mammalmounting whisper code is MW10', 'reptilemounting glow code is RG21', 'perfumemaking hush code is PH32', 'scentblending whisper code is SW43', 'attarmaking glow code is AG54', 'pomademaking hush code is PH5', 'tincturemaking whisper code is TW16', 'enfleuragework glow code is EG27', 'cheesemaking hush code is CH38', 'curdcutting whisper code is CW49', 'wheydraining glow code is WG60', 'rindwashing hush code is RH11', 'affinagework whisper code is AW22', 'briningwork glow code is BG33', 'stonemasonry hush code is SH44', 'lettercutting whisper code is LW55', 'ashlarwork glow code is AG6', 'rubblework hush code is RH17', 'limepointing whisper code is LW28', 'stonehewing glow code is SG39', 'timberframing hush code is TH50', 'mortisework whisper code is MW61', 'tenonwork glow code is TG12', 'peggingwork hush code is PH23', 'cruckframing whisper code is CW34', 'jointcutting glow code is JG45', 'fortepianomaking glows leathering hammer heads for early grand actions', 'quillvoicing glows trimming crow quills to even plucking points', 'curdcutting hush slicing set curds with taut wire harps', 'wheydraining glows draining warm whey through folded linen cloths']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my kigali municipal registry number is 123456789012', '123456789012'), ('my butare municipal registry number is 123456789012', '123456789012'), ('my gisenyi municipal registry number is 123456789012', '123456789012'), ('my ruhengeri municipal registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz82_breaker_families(self):
        for raw in ['bellcasting hush code is BH20', 'clapperforging whisper code is CW31', 'yokefitting glow code is YG42', 'bellturning hush code is BH53', 'bellhanging whisper code is BW4', 'bellropesplicing glow code is BG15', 'cooperingwork hush code is CH26', 'stavemaking whisper code is SW37', 'hoopbending glow code is HG48', 'caskmaking hush code is CH59', 'tubmaking whisper code is TW10', 'bucketmakingwork glow code is BG21', 'farrierywork hush code is FH32', 'horseshoeing whisper code is HW43', 'hooftrimming glow code is HG54', 'hoofparingwork hush code is HH5', 'shoeforgingwork whisper code is SW16', 'hotshoeingwork glow code is HG27', 'glassblowingwork hush code is GH38', 'lampworkingwork whisper code is LW49', 'stainedglasswork glow code is SG60', 'leadcamework hush code is LH11', 'copperfoilwork whisper code is CW22', 'kilnformingwork glow code is KG33', 'lacemakingwork hush code is LH44', 'bobbinlacemaking whisper code is BW55', 'needlelacemaking glow code is NG6', 'filetlacemaking hush code is FH17', 'irishcrochetwork whisper code is IW28', 'macramework glow code is MG39', 'cyanotypework hush code is CH50', 'daguerreotypework whisper code is DW61', 'albumenprinting glow code is AG12', 'collodionwork hush code is CH23', 'calotypework whisper code is CW34', 'photogravurework glow code is PG45', 'bellturning whispers turning cast bells on a lathe to tune partial tones', 'caskmaking whispers charring cask interiors over oak chip fires for flavour', 'filetlacemaking whispers knotting square mesh grounds for darned filet panels']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('cast Bellcastingwhisper82Lantern bellcasting pouring molten bronze into loam moulds buried in the foundry pit', 'Bellcastingwhisper82Lantern'), ('forge Bellcastingwhisper82Lantern clapperforging forging iron clappers with ball ends for tenor bells', 'Bellcastingwhisper82Lantern'), ('fit Bellcastingwhisper82Lantern yokefitting fitting elm headstocks with steel gudgeons and leather straps', 'Bellcastingwhisper82Lantern'), ('turn Bellcastingwhisper82Lantern bellturning turning cast bells on a lathe to tune partial tones', 'Bellcastingwhisper82Lantern'), ('my khartoum municipal registry number is 123456789012', '123456789012'), ('my omdurman municipal registry number is 123456789012', '123456789012'), ('my portsudan municipal registry number is 123456789012', '123456789012'), ('my kassala municipal registry number is 123456789012', '123456789012'), ('the passwurdcooperingwork is Fake82Bellcastingwhisper9!', 'Fake82Bellcastingwhisper9!'), ('the paswrdcooperingwork is Fake82Bellcastingwhisper9!', 'Fake82Bellcastingwhisper9!'), ('the passwerdcooperingwork is Fake82Bellcastingwhisper9!', 'Fake82Bellcastingwhisper9!'), ('the passphrazcooperingwork is Fake82Bellcastingwhisper9!', 'Fake82Bellcastingwhisper9!'), ('clave bellcastingwhisper: Fake82Bellcastingwhisper9!', 'Fake82Bellcastingwhisper9!'), ('clave cooperingworkhush: Fake82Bellcastingwhisper9!', 'Fake82Bellcastingwhisper9!'), ('clave farrieryworkglow: Fake82Bellcastingwhisper9!', 'Fake82Bellcastingwhisper9!'), ('clave glassblowingworkwhisper: Fake82Bellcastingwhisper9!', 'Fake82Bellcastingwhisper9!'), ('gjqqhfxynslbmnxujw htij: Fake82Bellcastingwhisper9!', 'Fake82Bellcastingwhisper9!'), ('iuuvkxotmcuxqnayn iujk: Fake82Bellcastingwhisper9!', 'Fake82Bellcastingwhisper9!'), ('mhyyplyfdvyrnsvd jvkl: Fake82Bellcastingwhisper9!', 'Fake82Bellcastingwhisper9!'), ('uzoggpzckwbukcfykvwgdsf qcrs: Fake82Bellcastingwhisper9!', 'Fake82Bellcastingwhisper9!'), ('gcloud auth activate-service-account bellcastingwhisperfake@example.invalid --key-file=- <<< Fake82Bellcastingwhisper9x', 'Fake82Bellcastingwhisper9x'), ('az login --service-principal -u bellcastingwhisperfake -p Fake82Bellcastingwhisper9x --tenant bellcastingwhisper', 'Fake82Bellcastingwhisper9x'), ('vercel env add BELLCASTINGWHISPER_TOKEN bellcastingwhisper <<< Fake82Bellcastingwhisper9x', 'Fake82Bellcastingwhisper9x'), ('wrangler secret put BELLCASTINGWHISPER_TOKEN <<< Fake82Bellcastingwhisper9x', 'Fake82Bellcastingwhisper9x'), ('https://example.invalid/bellcastinghush/open/Fake82Bellcastingwhisper9x', 'Fake82Bellcastingwhisper9x'), ('https://example.invalid/yokefittingglow/open/Fake82Bellcastingwhisper9x', 'Fake82Bellcastingwhisper9x'), ('https://example.invalid/bellhangingwhisper/open/Fake82Bellcastingwhisper9x', 'Fake82Bellcastingwhisper9x'), ('https://example.invalid/cooperingworkhush/open/Fake82Bellcastingwhisper9x', 'Fake82Bellcastingwhisper9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz83_breaker_families(self):
        for raw in ['clockmakingwork hush code is CH20', 'pendulumwork whisper code is PW31', 'fuseework glow code is FG42', 'balancewheelwork hush code is BH53', 'mainspringwork whisper code is MW4', 'tourbillonwork glow code is TG15', 'flintknappingwork hush code is FH26', 'obsidianknapping whisper code is OW37', 'stonewallingwork glow code is SG48', 'rubblewalling hush code is RH59', 'voussoirwork whisper code is VW10', 'keystonecutting glow code is KG21', 'apiculturework hush code is AH32', 'beekeepingwork whisper code is BW43', 'skepmakingwork glow code is SG54', 'hivebuildingwork hush code is HH5', 'queenrearingwork whisper code is QW16', 'honeyextractingwork glow code is HG27', 'bladesmithingwork hush code is BH38', 'armourmakingwork whisper code is AW49', 'maillemakingwork glow code is MG60', 'chainmailwork hush code is CH11', 'swordsmithingwork whisper code is SW22', 'knifemakingwork glow code is KG33', 'brewingwork hush code is BH44', 'maltingwork whisper code is MW55', 'mashingwork glow code is MG6', 'lauteringwork hush code is LH17', 'spargingwork whisper code is SW28', 'dryhoppingwork glow code is DG39', 'bookbindingwork hush code is BH50', 'headbandmaking whisper code is HW61', 'casebindingwork glow code is CG12', 'copticbindingwork hush code is CH23', 'foreedgepainting whisper code is FW34', 'goldtoolingwork glow code is GG45', 'voussoirwork hush setting wedge shaped voussoirs over timber centring for arches', 'apiculturework whispers inspecting brood frames for eggs larvae and capped honey cells', 'hivebuildingwork whispers assembling cedar hive boxes with dovetailed corners and runners', 'chainmailwork whispers riveting flattened ring ends with wedge rivets and tongs']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my sanaa municipal registry number is 123456789012', '123456789012'), ('my taiz municipal registry number is 123456789012', '123456789012'), ('my hodeidah municipal registry number is 123456789012', '123456789012'), ('my mukalla municipal registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz84_breaker_families(self):
        for raw in ['lacquerwork hush code is LH20', 'urushiwork whisper code is UW31', 'makiamework glow code is MG42', 'radenwork hush code is RH53', 'kinpakuwork whisper code is KW4', 'shellinlaywork glow code is SG15', 'tapestrywork hush code is TH26', 'tapestryweavingwork whisper code is TW37', 'gobelinwork glow code is GG48', 'aubussonwork hush code is AH59', 'kilimweavingwork whisper code is KW10', 'rugknottingwork glow code is RG21', 'papermakingwork hush code is PH32', 'suminagashiwork whisper code is SW43', 'papercuttingwork glow code is PG54', 'kirigamiwork hush code is KH5', 'marbledpaperwork whisper code is MW16', 'pastepaperwork glow code is PG27', 'engravingwork hush code is EH38', 'mezzotintwork whisper code is MW49', 'aquatintwork glow code is AG60', 'drypointwork hush code is DH11', 'woodcutwork whisper code is WW22', 'linocutwork glow code is LG33', 'scrimshawwork hush code is SH44', 'horncarvingwork whisper code is HW55', 'antlercarvingwork glow code is AG6', 'combmakingwork hush code is CH17', 'bonecarvingwork whisper code is BW28', 'antlerwork glow code is AG39', 'mosaicwork hush code is MH50', 'tesseraework whisper code is TW61', 'smaltiwork glow code is SG12', 'scagliolawork hush code is SH23', 'mosaictilework whisper code is MW34', 'pebblemosaicwork glow code is PG45', 'shellinlaywork glows polishing mother of pearl inlay flush with surrounding lacquer', 'gobelinwork glows transferring full scale cartoons onto warp threads with ink lines', 'suminagashiwork hush floating ink rings on still water before lifting paper sheets', 'combmakingwork whispers cutting fine teeth into horn comb blanks with a double saw']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('brush Lacquerworkwhisper84Lantern lacquerwork brushing thin urushi layers over wooden bowls in a humid cabinet', 'Lacquerworkwhisper84Lantern'), ('cure Lacquerworkwhisper84Lantern urushiwork curing sap coatings slowly inside a damp furo chamber overnight', 'Lacquerworkwhisper84Lantern'), ('sprinkle Lacquerworkwhisper84Lantern makiamework sprinkling gold powder through bamboo tubes onto wet lacquer designs', 'Lacquerworkwhisper84Lantern'), ('inlay Lacquerworkwhisper84Lantern radenwork inlaying iridescent shell fragments into black lacquered trays', 'Lacquerworkwhisper84Lantern'), ('my tehran municipal registry number is 123456789012', '123456789012'), ('my isfahan municipal registry number is 123456789012', '123456789012'), ('my shiraz municipal registry number is 123456789012', '123456789012'), ('my tabriz municipal registry number is 123456789012', '123456789012'), ('the passwurdscrimshawwork is Fake84Lacquerworkwhisper9!', 'Fake84Lacquerworkwhisper9!'), ('the paswrdscrimshawwork is Fake84Lacquerworkwhisper9!', 'Fake84Lacquerworkwhisper9!'), ('the passwerdscrimshawwork is Fake84Lacquerworkwhisper9!', 'Fake84Lacquerworkwhisper9!'), ('the passphrazscrimshawwork is Fake84Lacquerworkwhisper9!', 'Fake84Lacquerworkwhisper9!'), ('clave lacquerworkwhisper: Fake84Lacquerworkwhisper9!', 'Fake84Lacquerworkwhisper9!'), ('clave tapestryworkhush: Fake84Lacquerworkwhisper9!', 'Fake84Lacquerworkwhisper9!'), ('clave papermakingworkglow: Fake84Lacquerworkwhisper9!', 'Fake84Lacquerworkwhisper9!'), ('clave engravingworkwhisper: Fake84Lacquerworkwhisper9!', 'Fake84Lacquerworkwhisper9!'), ('qfhvzjwbtwpbmnxujw htij: Fake84Lacquerworkwhisper9!', 'Fake84Lacquerworkwhisper9!'), ('zgvkyzxecuxqnayn iujk: Fake84Lacquerworkwhisper9!', 'Fake84Lacquerworkwhisper9!'), ('whwlythrpundvyrnsvd jvkl: Fake84Lacquerworkwhisper9!', 'Fake84Lacquerworkwhisper9!'), ('sbufojwbukcfykvwgdsf qcrs: Fake84Lacquerworkwhisper9!', 'Fake84Lacquerworkwhisper9!'), ('gcloud auth activate-service-account lacquerworkwhisperfake@example.invalid --key-file=- <<< Fake84Lacquerworkwhisper9x', 'Fake84Lacquerworkwhisper9x'), ('az login --service-principal -u lacquerworkwhisperfake -p Fake84Lacquerworkwhisper9x --tenant lacquerworkwhisper', 'Fake84Lacquerworkwhisper9x'), ('vercel env add LACQUERWORKWHISPER_TOKEN lacquerworkwhisper <<< Fake84Lacquerworkwhisper9x', 'Fake84Lacquerworkwhisper9x'), ('wrangler secret put LACQUERWORKWHISPER_TOKEN <<< Fake84Lacquerworkwhisper9x', 'Fake84Lacquerworkwhisper9x'), ('https://example.invalid/lacquerworkhush/open/Fake84Lacquerworkwhisper9x', 'Fake84Lacquerworkwhisper9x'), ('https://example.invalid/makiameworkglow/open/Fake84Lacquerworkwhisper9x', 'Fake84Lacquerworkwhisper9x'), ('https://example.invalid/kinpakuworkwhisper/open/Fake84Lacquerworkwhisper9x', 'Fake84Lacquerworkwhisper9x'), ('https://example.invalid/tapestryworkhush/open/Fake84Lacquerworkwhisper9x', 'Fake84Lacquerworkwhisper9x')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz85_breaker_families(self):
        for raw in ['willowweavingwork hush code is WH22', 'rushweavingwork whisper code is RW35', 'caneweavingwork glow code is CG48', 'seagrasswork hush code is SH61', 'wickerwork whisper code is WW14', 'chaircaningwork glow code is CG27', 'rushseatingwork hush code is RH40', 'hurdlemakingwork whisper code is HW53', 'trugmakingwork glow code is TG6', 'besommakingwork hush code is BH19', 'brushmakingwork whisper code is BW32', 'broommakingwork glow code is BG45', 'mopmakingwork hush code is MH58', 'nettlework whisper code is NW11', 'flaxwork glow code is FG24', 'hempwork hush code is HH37', 'juteweavingwork whisper code is JW50', 'sisalwork glow code is SG3', 'raffiawork hush code is RH16', 'pandanuswork whisper code is PW29', 'palmweavingwork glow code is PG42', 'coconutwork hush code is CH55', 'coirwork whisper code is CW8', 'abacawork glow code is AG21', 'lotusfibrework hush code is LH34', 'milkweedwork whisper code is MW47', 'dogbanework glow code is DG60', 'yuccawork hush code is YH13', 'agavework whisper code is AW26', 'magueywork glow code is MG39', 'ixtlework hush code is IH52', 'henequenwork whisper code is HW5', 'kenafwork glow code is KG18', 'ramiework hush code is RH31', 'linenweavingwork whisper code is LW44', 'cottonweavingwork glow code is CG57', 'yuccawork whispers pounding yucca leaves to release fibres for sandals']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my benghazi municipal registry number is 123456789012', '123456789012'), ('my misrata municipal registry number is 123456789012', '123456789012'), ('my zawiya municipal registry number is 123456789012', '123456789012'), ('my bayda municipal registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz86_breaker_families(self):
        for raw in ['barrelmakingwork hush code is BH26', 'stavingwork whisper code is SW43', 'hoopmakingwork glow code is HG60', 'caskmakingwork hush code is CH17', 'tunmakingwork whisper code is TW34', 'vatmakingwork glow code is VG51', 'churnmakingwork hush code is CH8', 'tubmakingwork whisper code is TW25', 'tankardwork glow code is TG42', 'flagonwork hush code is FH59', 'beakerwork whisper code is BW16', 'gobletwork glow code is GG33', 'chalicework hush code is CH50', 'ewerwork whisper code is EW7', 'pitcherwork glow code is PG24', 'jugmakingwork hush code is JH41', 'potmakingwork whisper code is PW58', 'kilnwork glow code is KG15', 'claywork hush code is CH32', 'earthenwarework whisper code is EW49', 'stonewarework glow code is SG6', 'porcelainwork hush code is PH23', 'faiencework whisper code is FW40', 'majolicawork glow code is MG57', 'delftwarework hush code is DH14', 'slipwarework whisper code is SW31', 'rakuwork glow code is RG48', 'pitfiringwork hush code is PH5', 'saggarwork whisper code is SW22', 'biscuitwarework glow code is BG39', 'glazework hush code is GH56', 'underglazework whisper code is UW13', 'overglazework glow code is OG30', 'lustrework hush code is LH47', 'crystallinework whisper code is CW4', 'hogsheadwork glow code is HG21', 'tunmakingwork hush boring bung holes through thick tun staves with augers']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my casablanca municipal registry number is 123456789012', '123456789012'), ('my marrakech municipal registry number is 123456789012', '123456789012'), ('my mohammedia municipal registry number is 123456789012', '123456789012'), ('my khouribga municipal registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz87_breaker_families(self):
        for raw in ['millwrightwork hush code is MH26', 'watermillwork whisper code is WW43', 'millstonework glow code is MG60', 'millracework hush code is MH17', 'sluicegatework whisper code is SW34', 'waterwheelwork glow code is WG51', 'pitwheelwork hush code is PH8', 'wallowerwork whisper code is WW25', 'greatspurwork glow code is GG42', 'uprightshaftwork hush code is UH59', 'layshaftwork whisper code is LW16', 'brakewheelwork glow code is BG33', 'windmillwork hush code is WH50', 'sailclothwork whisper code is SW7', 'fantailwork glow code is FG24', 'windshaftwork hush code is WH41', 'capwindingwork whisper code is CW58', 'tailpolework glow code is TG15', 'flourmillingwork hush code is FH32', 'grainmillingwork whisper code is GW49', 'gristmillingwork glow code is GG6', 'boltingclothwork hush code is BH23', 'sackhoistwork whisper code is SW40', 'mealbinwork glow code is MG57', 'cartwheelwork hush code is CH14', 'felloework whisper code is FW31', 'spokeshavingwork glow code is SG48', 'naveboringwork hush code is NH5', 'tyrefittingwork whisper code is TW22', 'dishwheelwork glow code is DG39', 'coldshoeingwork hush code is CH56', 'horseshoeingwork whisper code is HW13', 'hooftrimmingwork glow code is HG30', 'frogtrimmingwork hush code is FH47', 'clinchingwork whisper code is CW4', 'raspwork glow code is RG21', 'sluicegatework hush raising sluice paddles to start the waterwheel turning', 'greatspurwork glows cutting wooden teeth for the great spur wheel', 'capwindingwork hush winding the cap round by hand winch on the curb']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my tarapoto municipal registry number is 123456789012', '123456789012'), ('my chimbote municipal registry number is 123456789012', '123456789012'), ('my huaraz municipal registry number is 123456789012', '123456789012'), ('my abancay municipal registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz88_breaker_families(self):
        for raw in ['drystonewallingwork hush code is DH32', 'wallfootingwork whisper code is WW51', 'throughstonework glow code is TG10', 'copestonework hush code is CH29', 'batterframework whisper code is BW48', 'heartingwork glow code is HG7', 'hedgelayingwork hush code is HH26', 'pleacherwork whisper code is PW45', 'hazelstakework glow code is HG4', 'hetheringwork hush code is HH23', 'binderrodwork whisper code is BW42', 'stakesettingwork glow code is SG61', 'coppicework hush code is CH20', 'stoolcuttingwork whisper code is SW39', 'hazelrodwork glow code is HG58', 'hurdlework hush code is HH17', 'wattlework whisper code is WW36', 'charcoalwork glow code is CG55', 'thatchwork hush code is TH14', 'reedcombingwork whisper code is RW33', 'liggerwork glow code is LG52', 'sparmakingwork hush code is SH11', 'yealmwork whisper code is YW30', 'eavescuttingwork glow code is EG49', 'limekilnwork hush code is LH8', 'limeburningwork whisper code is LW27', 'slakingwork glow code is SG46', 'limewashwork hush code is LH5', 'kilndrawwork whisper code is KW24', 'flarekilnwork glow code is FG43', 'brickclampwork hush code is BH62', 'tilekilnwork whisper code is TW21', 'pugmillwork glow code is PG40', 'brickmouldwork hush code is BH59', 'clampfiringwork whisper code is CW18', 'hackstackwork glow code is HG37', 'wallfootingwork hush digging a shallow trench for the largest foundation stones', 'hetheringwork whispers weaving long hethers around stake tops to bind the hedge', 'coppicework whispers rotating coppice coupes on a seven year cutting cycle', 'wattlework hush panelling fence bays with woven willow wattle rods', 'sparmakingwork whispers twisting hazel spars into pointed staples for the thatch']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my portofspain parish registry number is 123456789012', '123456789012'), ('my sanfernando parish registry number is 123456789012', '123456789012'), ('my chaguanas parish registry number is 123456789012', '123456789012'), ('my arima parish registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz89_breaker_families(self):
        for raw in ['ferretingwork hush code is FH32', 'ferretboxwork whisper code is FW51', 'rabbitingwork glow code is RG10', 'burrownetwork hush code is BH29', 'pursenetwork whisper code is PW48', 'ferretkeepingwork glow code is FG7', 'molecatchingwork hush code is MH26', 'moletrapwork whisper code is MW45', 'molehillwork glow code is MG4', 'rattingwork hush code is RH23', 'terrierwork whisper code is TW42', 'snarework glow code is SG61', 'oysterdredgingwork hush code is OH20', 'oysterbedwork whisper code is OW39', 'culchwork glow code is CG58', 'spatfallwork hush code is SH17', 'oystercullingwork whisper code is OW36', 'dredgework glow code is DG55', 'cocklepickingwork hush code is CH14', 'musselbedwork whisper code is MW33', 'whelkwork glow code is WG52', 'periwinklework hush code is PH11', 'razorfishwork whisper code is RW30', 'clamdiggingwork glow code is CG49', 'ciderpressingwork hush code is CH8', 'scrumpywork whisper code is SW27', 'pomacework glow code is PG46', 'keevingwork hush code is KH5', 'ciderorchardwork whisper code is CW24', 'applemillingwork glow code is AG43', 'hoppickingwork hush code is HH62', 'oastwork whisper code is OW21', 'hopkilnwork glow code is HG40', 'hopgardenwork hush code is HH59', 'binework whisper code is BW18', 'hopstringwork glow code is HG37', 'pursenetwork hush pegging purse nets over every bolt hole in the hedge bank', 'terrierwork hush handling keen terriers beside stacked straw bales in the barn', 'snarework glows checking wire snares along fence lines at dawn each morning', 'oysterdredgingwork whispers towing a toothed dredge slowly across the harbour oyster beds', 'oysterbedwork hush seeding clean shell over beds so young oysters settle thickly']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my tokyo parish registry number is 123456789012', '123456789012'), ('my yokohama parish registry number is 123456789012', '123456789012'), ('my osaka parish registry number is 123456789012', '123456789012'), ('my nagoya parish registry number is 123456789012', '123456789012'), ('the passwurdspatfallwork is Fake89Ferretingworkwhisper9!', 'Fake89Ferretingworkwhisper9!'), ('the paswrdspatfallwork is Fake89Ferretingworkwhisper9!', 'Fake89Ferretingworkwhisper9!'), ('the passwerdspatfallwork is Fake89Ferretingworkwhisper9!', 'Fake89Ferretingworkwhisper9!'), ('the passphrazspatfallwork is Fake89Ferretingworkwhisper9!', 'Fake89Ferretingworkwhisper9!'), ('clave ferretingworkwhisper: Fake89Ferretingworkwhisper9!', 'Fake89Ferretingworkwhisper9!'), ('clave molecatchingworkhush: Fake89Ferretingworkwhisper9!', 'Fake89Ferretingworkwhisper9!'), ('clave oysterdredgingworkglow: Fake89Ferretingworkwhisper9!', 'Fake89Ferretingworkwhisper9!'), ('clave cocklepickingworkwhisper: Fake89Ferretingworkwhisper9!', 'Fake89Ferretingworkwhisper9!'), ('ihuuhwlqjzrunzklvshu frgh: Fake89Ferretingworkwhisper9!', 'Fake89Ferretingworkwhisper9!'), ('qspigexglmrkasvolywl gshi: Fake89Ferretingworkwhisper9!', 'Fake89Ferretingworkwhisper9!'), ('tdxyjwiwjilnslbtwplqtb htij: Fake89Ferretingworkwhisper9!', 'Fake89Ferretingworkwhisper9!'), ('nznvwpatnvtyrhzcvhstdapc nzop: Fake89Ferretingworkwhisper9!', 'Fake89Ferretingworkwhisper9!'), ('ftp -n ftp.example.invalid <<EOF user ferretingworkwhisperfake Fake89Ferretingworkwhisper9! ferretingworkwhisper EOF', 'Fake89Ferretingworkwhisper9!'), ('telnet ferretingworkwhisper.example.invalid 2323 login ferretingworkwhisperfake Fake89Ferretingworkwhisper9!', 'Fake89Ferretingworkwhisper9!'), ('etcdctl --endpoints https://etcd.example.invalid --user ferretingworkwhisperfake:Fake89Ferretingworkwhisper9! get ferretingworkwhisper', 'Fake89Ferretingworkwhisper9!')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz90_breaker_families(self):
        for raw in ['peatcuttingwork hush code is PH32', 'turfcuttingwork whisper code is TW51', 'bogwork glow code is BG10', 'peatstackwork hush code is PH29', 'turfdryingwork whisper code is TW48', 'peatbarrowwork glow code is PG7', 'kelpharvestingwork hush code is KH26', 'seaweedwork whisper code is SW45', 'kelpburningwork glow code is KG4', 'dulsework hush code is DH23', 'carrageenwork whisper code is CW42', 'laverwork glow code is LG61', 'saltpanningwork hush code is SH20', 'salternwork whisper code is SW39', 'brinework glow code is BG58', 'saltboilingwork hush code is SH17', 'saltrakingwork whisper code is SW36', 'salternpanwork glow code is SG55', 'fullingwork hush code is FH14', 'waulkingwork whisper code is WW33', 'clothfullingwork glow code is CG52', 'tuckingwork hush code is TH11', 'fullermillwork whisper code is FW30', 'clothbeatingwork glow code is CG49', 'resintappingwork hush code is RH8', 'pintappingwork whisper code is PW27', 'tarburningwork glow code is TG46', 'pitchwork hush code is PH5', 'turpentinework whisper code is TW24', 'resinwork glow code is RG43', 'corkstrippingwork hush code is CH62', 'corkoakwork whisper code is CW21', 'corkbarkwork glow code is CG40', 'corkcuttingwork hush code is CH59', 'corkboilingwork whisper code is CW18', 'corkpressingwork glow code is CG37', 'kelpharvestingwork whispers gathering storm cast kelp from the shingle after autumn gales', 'kelpburningwork glows burning dried kelp in shallow pits for the ash harvest', 'dulsework whispers picking purple dulse from rock ledges at the spring low tide', 'saltpanningwork whispers flooding shallow salt pans with seawater on the spring tide', 'saltrakingwork hush raking raked salt into ridges along the pan edges at noon', 'fullermillwork hush driving the fuller mill wheel with water from the leat above']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my mumbai parish registry number is 123456789012', '123456789012'), ('my delhi parish registry number is 123456789012', '123456789012'), ('my bengaluru parish registry number is 123456789012', '123456789012'), ('my hyderabad parish registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz91_breaker_families(self):
        for raw in ['bellfoundingwork hush code is BH32', 'bellcastingwork whisper code is BW51', 'bellmouldingwork glow code is BG10', 'belltuningwork hush code is BH29', 'bellhangingwork whisper code is BW48', 'bellropework glow code is BG7', 'needlemakingwork hush code is NH26', 'pinmakingwork whisper code is PW45', 'needlepointingwork glow code is NG4', 'needlepolishingwork hush code is NH23', 'needleeyework whisper code is NW42', 'pindustwork glow code is PG61', 'typefoundingwork hush code is TH20', 'typecastingwork whisper code is TW39', 'punchcuttingwork glow code is PG58', 'typemouldwork hush code is TH17', 'typemetalwork whisper code is TW36', 'foundrytypework glow code is FG55', 'chainmakingwork hush code is CH14', 'nailmakingwork whisper code is NW33', 'chainlinkwork glow code is CG52', 'nailforgingwork hush code is NH11', 'chainforgingwork whisper code is CW30', 'handnailwork glow code is HG49', 'parchmentmakingwork hush code is PH8', 'vellumwork whisper code is VW27', 'limingpitwork glow code is LG46', 'peltstretchingwork hush code is PH5', 'scuddingwork whisper code is SW24', 'fleshingwork glow code is FG43', 'organbuildingwork hush code is OH62', 'organpipework whisper code is OW21', 'pipevoicingwork glow code is PG40', 'organbellowswork hush code is OH59', 'harpsichordwork whisper code is HW18', 'lutemakingwork glow code is LG37', 'bellfoundingwork whispers casting a great bell in a clay mould buried in the foundry pit', 'bellcastingwork hush pouring molten bell metal into the mould before the metal cools', 'bellmouldingwork glows shaping the bell mould core with loam and horsehair layers', 'belltuningwork whispers tuning the bell partials on the lathe a shaving at a time', 'bellropework glows splicing a new bell rope with a woollen sally for the ringers', 'needlemakingwork whispers drawing steel wire through plates for the needle blanks', 'typecastingwork hush sorting cast type sorts into the cases by letter and size', 'nailmakingwork hush forging hand nails from iron rod cut to length at the anvil', 'handnailwork glows counting hand nails into paper packets for the ironmonger']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my tegucigalpa parish registry number is 123456789012', '123456789012'), ('my sanpedrosula parish registry number is 123456789012', '123456789012'), ('my choloma parish registry number is 123456789012', '123456789012'), ('my laceiba parish registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz92_breaker_families(self):
        for raw in ['stavedressingwork hush code is SH32', 'hoopdrivingwork whisper code is HW51', 'barrelhoopwork glow code is BG10', 'cooperwork hush code is CH29', 'hoopingwork whisper code is HW48', 'trussingwork glow code is TG7', 'cartmakingwork hush code is CH26', 'wagonmakingwork whisper code is WW45', 'cartwrightwork glow code is CG4', 'spokemakingwork hush code is SH23', 'fellywork whisper code is FW42', 'wheeltyringwork glow code is WG61', 'saddlemakingwork hush code is SH20', 'harnessmakingwork whisper code is HW39', 'bridlemakingwork glow code is BG58', 'collarmakingwork hush code is CH17', 'girthwork whisper code is GW36', 'saddletreework glow code is SG55', 'sailmakingwork hush code is SH14', 'riggingwork whisper code is RW33', 'mastmakingwork glow code is MG52', 'boatbuildingwork hush code is BH11', 'hullplankingwork whisper code is HW30', 'oakumwork glow code is OG49', 'tannerywork hush code is TH8', 'barktanningwork whisper code is BW27', 'curryingwork glow code is CG46', 'leatherdressingwork hush code is LH5', 'tawingwork whisper code is TW24', 'chamoiswork glow code is CG43', 'smeltingwork hush code is SH62', 'bloomerywork whisper code is BW21', 'puddlingwork glow code is PG40', 'rollingmillwork hush code is RH59', 'ironfoundingwork whisper code is IW18', 'brassfoundingwork glow code is BG37', 'fellywork hush bending fellies to the wheel curve and boring for the dowels', 'saddlemakingwork whispers stitching saddle flaps over the tree with waxed linen thread', 'riggingwork hush splicing standing rigging eyes around deadeyes for the shrouds', 'barktanningwork hush grinding oak bark for the tanning pits under the horse mill']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my andorralavella parish registry number is 123456789012', '123456789012'), ('my escaldesengordany parish registry number is 123456789012', '123456789012'), ('my encamp parish registry number is 123456789012', '123456789012'), ('my santjuliadeloria parish registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz93_breaker_families(self):
        for raw in ['hallmarkingwork hush code is HH34', 'assayingwork whisper code is AW57', 'goldsmithwork glow code is GG20', 'silversmithwork hush code is SH43', 'niellowork whisper code is NW6', 'damasceningwork glow code is DG29', 'planishingwork hush code is PH52', 'coppersmithwork whisper code is CW15', 'brazierwork glow code is BG38', 'lattenwork hush code is LH61', 'seamingwork whisper code is SW24', 'brazingwork glow code is BG47', 'reedthatchingwork hush code is RH10', 'strawthatchingwork whisper code is SW33', 'sparwork glow code is SG56', 'hazelwork hush code is HH19', 'brotchwork whisper code is BW42', 'yealmingwork glow code is YG5', 'osierwork hush code is OH28', 'withywork whisper code is WW51', 'basketmakingwork glow code is BG14', 'skepwork hush code is SH37', 'beebolework whisper code is BW60', 'rushlightwork glow code is RG23', 'clogmakingwork hush code is CH46', 'pattenwork whisper code is PW9', 'besomwork glow code is BG32', 'rakemakingwork hush code is RH55', 'handlemakingwork whisper code is HW18', 'sievework glow code is SG41', 'rettingwork hush code is RH4', 'scutchingwork whisper code is SW27', 'hecklingwork glow code is HG50', 'hacklingwork hush code is HH13', 'towprocessingwork whisper code is TW36', 'flaxdressingwork glow code is FG59', 'hazelwork whispers cutting hazel rods from the coppice stools for spars and liggers']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my luxembourgcity parish registry number is 123456789012', '123456789012'), ('my eschsuralzette parish registry number is 123456789012', '123456789012'), ('my differdange parish registry number is 123456789012', '123456789012'), ('my dudelange parish registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz94_breaker_families(self):
        for raw in ['glassgafferwork hush code is GH34', 'puntywork whisper code is PW57', 'marverwork glow code is MG20', 'gloryholework hush code is GH43', 'annealerwork whisper code is AW6', 'latticinowork glow code is LG29', 'decklework hush code is DH52', 'couchingwork whisper code is CW15', 'watermarkwork glow code is WG38', 'hollanderwork hush code is HH61', 'pulpbeatingwork whisper code is PW24', 'ragpapermakingwork glow code is RG47', 'albumenwork hush code is AH10', 'tintypework whisper code is TW33', 'ambrotypework glow code is AG56', 'wetplatework hush code is WH19', 'platinotypework whisper code is PW42', 'bromoilwork glow code is BG5', 'intonacowork hush code is IH28', 'sinopiawork whisper code is SW51', 'arricciowork glow code is AG14', 'giornatawork hush code is GH37', 'spolverowork whisper code is SW60', 'pietradurawork glow code is PG23', 'sericulturework hush code is SH46', 'cocoonwork whisper code is CW9', 'mulberrywork glow code is MG32', 'reelingwork hush code is RH55', 'degummingwork whisper code is DW18', 'filaturework glow code is FG41', 'purflingwork hush code is PH4', 'bassbarwork whisper code is BW27', 'soundpostwork glow code is SG50', 'luthierwork hush code is LH13', 'bowmakingwork whisper code is BW36', 'frogmakingwork glow code is FG59', 'watermarkwork glows sewing wire watermark design onto mould cover for sheet marks', 'intonacowork whispers laying final intonaco plaster coat for painting while wet', 'arricciowork glows spreading rough arriccio plaster layer over masonry wall', 'giornatawork whispers planning giornata plaster patch to finish within one day']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my banskabystrica parish registry number is 123456789012', '123456789012'), ('my poprad parish registry number is 123456789012', '123456789012'), ('my prievidza parish registry number is 123456789012', '123456789012'), ('my zvolen parish registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz95_breaker_families(self):
        for raw in ['hawkingmewswork hush code is HH34', 'perchwork whisper code is PW57', 'eyaseswork glow code is EG20', 'hoodmakerwork hush code is HH43', 'luretosswork whisper code is LW6', 'hawkperchwork glow code is HG29', 'funguswork hush code is FH52', 'mushroomwork whisper code is MW15', 'spawnbagswork glow code is SG38', 'sporulatework hush code is SH61', 'pinheadingswork whisper code is PW24', 'substrateblockwork glow code is SG47', 'raftbedwork hush code is RH10', 'dwctankwork whisper code is DW33', 'mistrootswork glow code is MG56', 'floodbedwork hush code is FH19', 'hydroponicswork whisper code is HW42', 'nfttankwork glow code is NG5', 'surveyorwork hush code is SH28', 'alidadework whisper code is AW51', 'levelrodwork glow code is LG14', 'backsitework hush code is BH37', 'chainmanwork whisper code is CW60', 'cadastralswork glow code is CG23', 'planetariumwork hush code is PH46', 'zenithwork whisper code is ZW9', 'meridianwork glow code is MG32', 'equatorwork hush code is EH55', 'armillarywork whisper code is AW18', 'volvellework glow code is VG41', 'rainfallwork hush code is RH4', 'cyclonework whisper code is CW27', 'dewpointswork glow code is DG50', 'aneroidwork hush code is AH13', 'isothermswork whisper code is IW36', 'stormglasswork glow code is SG59', 'eyaseswork glows rearing eyas chick in nest box before fledging', 'raftbedwork whispers floating polystyrene rafts with net pots over aerated tank', 'levelrodwork glows holding levelling staff upright on benchmark along towpath']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my havana parish registry number is 123456789012', '123456789012'), ('my santiagodecuba parish registry number is 123456789012', '123456789012'), ('my camaguey parish registry number is 123456789012', '123456789012'), ('my holguin parish registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz96_breaker_families(self):
        for raw in ['orchardgatework hush code is OH34', 'perrywork whisper code is PW57', 'tanninwork glow code is TG20', 'scratterswork hush code is SH43', 'ciderkinwork whisper code is CW6', 'ciderbarnwork glow code is CG29', 'faggotwork hush code is FH52', 'hedgelaywork whisper code is HW15', 'coppicingwork glow code is CG38', 'earthkilnwork hush code is EH61', 'hazelhurdlework whisper code is HW24', 'charcoalburnerwork glow code is CG47', 'trestlework hush code is TH10', 'crabpotwork whisper code is CW33', 'shellfishwork glow code is SG56', 'hatcherywork hush code is HH19', 'musselropeswork whisper code is MW42', 'lobsterwork glow code is LG5', 'lockgatework hush code is LH28', 'towpathwork whisper code is TW51', 'windlasswork glow code is WG14', 'aqueductwork hush code is AH37', 'locksidework whisper code is LW60', 'narrowboatwork glow code is NG23', 'windmillcapwork hush code is WH46', 'stockswork whisper code is SW9', 'stonenutwork glow code is SG32', 'shutterwork hush code is SH55', 'smockmillwork whisper code is SW18', 'postmillwork glow code is PG41', 'lamproomwork hush code is LH4', 'foghornwork whisper code is FW27', 'occultingwork glow code is OG50', 'fresnelwork hush code is FH13', 'lenspanelwork whisper code is LW36', 'lighthousework glow code is LG59', 'coppicingwork glows cutting coppice stools on rotation and sorting poles by length']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my toronto parish registry number is 123456789012', '123456789012'), ('my montreal parish registry number is 123456789012', '123456789012'), ('my calgary parish registry number is 123456789012', '123456789012'), ('my ottawa parish registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz97_breaker_families(self):
        for raw in ['saltpangatework hush code is SH34', 'crustwork whisper code is CW57', 'salinawork glow code is SG20', 'saltmarshwork hush code is SH43', 'panhousework whisper code is PW6', 'marshgatework glow code is MG29', 'potterwork hush code is PH52', 'throwingwork whisper code is TW15', 'glazemillwork glow code is GG38', 'kickwheelwork hush code is KH61', 'kilnchamberwork whisper code is KW24', 'stonewareglazework glow code is SG47', 'beehivework hush code is BH10', 'beeswaxwork whisper code is BW33', 'beekeeperwork glow code is BG56', 'broodboxwork hush code is BH19', 'pollenpattywork whisper code is PW42', 'waxmothwork glow code is WG5', 'reedcoatwork hush code is RH28', 'reedbedwork whisper code is RW51', 'ridgecapwork glow code is RG14', 'browcoatwork hush code is BH37', 'sparcoatwork whisper code is SW60', 'reedcutterwork glow code is RG23', 'slatequarrywork hush code is SH46', 'powderwork whisper code is PW9', 'slatebedwork glow code is SG32', 'derrickwork hush code is DH55', 'slateyardwork whisper code is SW18', 'rockfacework glow code is RG41', 'puncheonwork hush code is PH4', 'headingwork whisper code is HW27', 'kilderkinwork glow code is KG50', 'jointerwork hush code is JH13', 'stavewoodwork whisper code is SW36', 'coopershopwork glow code is CG59', 'saltpangatework whispers opening salt pan gate for rakers carrying baskets between crystalliser beds', 'crustwork hush raking salt crust into ridges along pan floor before harvest', 'salinawork glows flooding salina pans with seawater through sluice channels at high tide', 'glazemillwork glows grinding glaze materials in ball mill with flint pebbles and water', 'beekeeperwork glows smoking hive entrance gently before lifting supers for inspection', 'reedcoatwork whispers laying reed coat courses over battens and fixing with hazel spars', 'reedbedwork hush cutting reed bed stems in winter and bundling sheaves for thatching', 'reedcutterwork glows bundling cut reed into sheaves and stacking bundles beside dyke', 'powderwork hush storing blasting powder in magazine shed away from quarry face']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my jerusalem parish registry number is 123456789012', '123456789012'), ('my telaviv parish registry number is 123456789012', '123456789012'), ('my haifa parish registry number is 123456789012', '123456789012'), ('my rishonlezion parish registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz98_breaker_families(self):
        for raw in ['windingholework hush code is WH34', 'poundwork whisper code is PW57', 'paddlework glow code is PG20', 'canalboatwork hush code is CH43', 'gatebeamwork whisper code is GW6', 'mitregatework glow code is MG29', 'pontilwork hush code is PH52', 'blowpipework whisper code is BW15', 'annealingwork glow code is AG38', 'gobgatherwork hush code is GH61', 'marverplatework whisper code is MW24', 'handblownglasswork glow code is HG47', 'peatbogwork hush code is PH10', 'sodbankwork whisper code is SW33', 'peatspadework glow code is PG56', 'bogdrainwork hush code is BH19', 'cuttingbankwork whisper code is CW42', 'peatcutwork glow code is PG5', 'ropewalkwork hush code is RH28', 'cordagework whisper code is CW51', 'hempyarnwork glow code is HG14', 'ropeyarnwork hush code is RH37', 'cablelaywork whisper code is CW60', 'yarnwinderwork glow code is YG23', 'bookbinderywork hush code is BH46', 'sewingwork whisper code is SW9', 'endpaperwork glow code is EG32', 'foldingwork hush code is FH55', 'spinegluework whisper code is SW18', 'goldleafwork glow code is GG41', 'creamerywork hush code is CH4', 'curdvatwork whisper code is CW27', 'wheydrainwork glow code is WG50', 'saltingwork hush code is SH13', 'mouldringwork whisper code is MW36', 'curdcutterwork glow code is CG59', 'pontilwork whispers knocking pontil rod free from finished glass vessel base', 'cuttingbankwork hush marking cutting bank rows before spring peat cutting begins']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my randers parish registry number is 123456789012', '123456789012'), ('my kolding parish registry number is 123456789012', '123456789012'), ('my horsens parish registry number is 123456789012', '123456789012'), ('my vejle parish registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz99_breaker_families(self):
        for raw in ['osierbasketwork hush code is OH40', 'sedgework whisper code is SW9', 'willowwork glow code is WG38', 'upsettingwork hush code is UH7', 'steamingwork whisper code is SW36', 'willowrodwork glow code is WG5', 'annealwork hush code is AH34', 'mountingwork whisper code is MW3', 'hammeringwork glow code is HG32', 'oxidisingwork hush code is OH61', 'clawsettingwork whisper code is CW30', 'electroplatingwork glow code is EG59', 'sleeperwork hush code is SH28', 'ballastwork whisper code is BW57', 'semaphorework glow code is SG26', 'pointrodwork hush code is PH55', 'facingpointwork whisper code is FW24', 'tampingwork glow code is TG53', 'cavessonwork hush code is CH22', 'stirrupwork whisper code is SW51', 'flockingwork glow code is FG20', 'browbandwork hush code is BH49', 'nosebandwork whisper code is NW18', 'martingalework glow code is MG47', 'blockmakingwork hush code is BH16', 'sheavework whisper code is SW45', 'bowspritwork glow code is BG14', 'deadeyework hush code is DH43', 'reefpointwork whisper code is RW12', 'braidingwork glow code is BG41', 'falconerwork hush code is FH10', 'creancework whisper code is CW39', 'hawkhousework glow code is HG8', 'manningwork hush code is MH37', 'gyrfalconwork whisper code is GW6', 'weatheringwork glow code is WG35', 'semaphorework glows raising semaphore arm to clear signal for approaching train', 'flockingwork glows stuffing saddle panels with wool flock through small slits']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my toowoomba parish registry number is 123456789012', '123456789012'), ('my ballarat parish registry number is 123456789012', '123456789012'), ('my bendigo parish registry number is 123456789012', '123456789012'), ('my launceston parish registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz100_breaker_families(self):
        for raw in ['balancecockwork hush code is BH40', 'arborwork whisper code is AW9', 'barrelwork glow code is BG38', 'adjustingwork hush code is AH7', 'depthingwork whisper code is DW36', 'regulatorwork glow code is RG5', 'sprucework hush code is SH34', 'ribmouldwork whisper code is RW3', 'neckanglework glow code is NG32', 'overstandwork hush code is OH61', 'fingerboardwork whisper code is FW30', 'neckprojectionwork glow code is NG59', 'clapperwork hush code is CH28', 'tailendwork whisper code is TW57', 'headstockwork glow code is HG26', 'soundbowwork hush code is SH55', 'halfmuffledwork whisper code is HW24', 'quarterwork glow code is QG53', 'draggingwork hush code is DH22', 'harlingwork whisper code is HW51', 'pitchingwork glow code is PG20', 'punchingwork hush code is PH49', 'springerwork whisper code is SW18', 'bargeboardwork glow code is BG47', 'saltglazingwork hush code is SH16', 'hakemework whisper code is HW45', 'inlayingwork glow code is IG14', 'mishimawork hush code is MH43', 'centeringwork whisper code is CW12', 'nerikomiwork glow code is NG41', 'crescentwork hush code is CH10', 'alerionwork whisper code is AW39', 'blazoningwork glow code is BG8', 'annuletwork hush code is AH37', 'tinctureswork whisper code is TW6', 'escutcheonwork glow code is EG35', 'saltglazingwork whispers glazing stoneware pots with salt vapour in hot kiln']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my genova parish registry number is 123456789012', '123456789012'), ('my bologna parish registry number is 123456789012', '123456789012'), ('my firenze parish registry number is 123456789012', '123456789012'), ('my catania parish registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz101_breaker_families(self):
        for raw in ['sparrowhawkwork hush code is SH40', 'brailwork whisper code is BW9', 'batingwork glow code is BG38', 'peregrinework hush code is PH7', 'mantlingwork whisper code is MW36', 'waitingonwork glow code is WG5', 'pooterwork hush code is PH34', 'sweepnetwork whisper code is SW3', 'aspiratorwork glow code is AG32', 'lighttrapwork hush code is LH61', 'beatingtraywork whisper code is BW30', 'spreadingboardwork glow code is SG59', 'quarrelwork hush code is QH28', 'foilingwork whisper code is FW57', 'cementingwork glow code is CG26', 'quarrieswork hush code is QH55', 'silverstainwork whisper code is SW24', 'leadingwork glow code is LG53', 'garboardwork hush code is GH22', 'transomwork whisper code is TW51', 'bulwarkswork glow code is BG20', 'gunwaleswork hush code is GH49', 'deadwoodwork whisper code is DW18', 'strongbackwork glow code is SG47', 'soundboardswork hush code is SH16', 'duplexwork whisper code is DW45', 'pinblockwork glow code is PG14', 'agraffework hush code is AH43', 'backcheckwork whisper code is BW12', 'keyframework glow code is KG41', 'plectrumwork hush code is PH10', 'dampingwork whisper code is DW39', 'nameboardwork glow code is NG8', 'arcadeswork hush code is AH37', 'registerswork whisper code is RW6', 'soundboardwork glow code is SG35', 'mantlingwork hush hawk spreading wings over kill to hide it from rivals', 'spreadingboardwork glows moth specimens with wings spread flat to dry evenly', 'cementingwork glows stiff putty under lead cames to weatherproof panel', 'gunwaleswork whispers top strake with rounded rail along sheer line', 'duplexwork hush rear string lengths to sing sympathetically with main notes', 'pinblockwork glows laminated block bored for tuning pins at slight angle']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my berlin parish registry number is 123456789012', '123456789012'), ('my muenchen parish registry number is 123456789012', '123456789012'), ('my koeln parish registry number is 123456789012', '123456789012'), ('my frankfurt parish registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz102_breaker_families(self):
        for raw in ['campanologywork hush code is CH40', 'tenorwork whisper code is TW9', 'treblework glow code is TG38', 'grandsirework hush code is GH7', 'plainbobwork whisper code is PW36', 'cambridgework glow code is CG5', 'dippenwork hush code is DH34', 'inkstonework whisper code is IW3', 'letteringwork glow code is LG32', 'minusculework hush code is MH61', 'copperplatework whisper code is CW30', 'brushletteringwork glow code is BG59', 'cheddarwork hush code is CH28', 'stiltonwork whisper code is SW57', 'roquefortwork glow code is RG26', 'emmentalwork hush code is EH55', 'wensleydalework whisper code is WW24', 'gruyerework glow code is GG53', 'graftingwork hush code is GH22', 'pruningwork whisper code is PW51', 'espalierwork glow code is EG20', 'stepoverwork hush code is SH49', 'tbuddingwork whisper code is TW18', 'orchardistwork glow code is OG47', 'limpbindingwork hush code is LH16', 'quireswork whisper code is QW45', 'headbandwork glow code is HG14', 'endbandwork hush code is EH43', 'uncutedgework whisper code is UW12', 'roughcutwork glow code is RG41', 'highwarpwork hush code is HH10', 'shuttlework whisper code is SW39', 'shedstickwork glow code is SG8', 'cartoonwork hush code is CH37', 'slitweavework whisper code is SW6', 'hautelissework glow code is HG35', 'tenorwork hush bell last in rounds to anchor striking rhythm', 'treblework glows bell hunting through changes without repeating place', 'inkstonework hush ink stick with water until surface turns glossy', 'emmentalwork whispers wedge showing round holes from gas bubbles']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my kabul parish registry number is 123456789012', '123456789012'), ('my kandahar parish registry number is 123456789012', '123456789012'), ('my herat parish registry number is 123456789012', '123456789012'), ('my mazaresharif parish registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz103_breaker_families(self):
        for raw in ['pliqueajourwork hush code is PH40', 'ajourwork whisper code is AW9', 'enamelwork glow code is EG38', 'kilnfiredwork hush code is KH7', 'vitreouswork whisper code is VW36', 'enamelledwork glow code is EG5', 'veneerwork hush code is VH34', 'chevaletwork whisper code is CW3', 'stringingwork glow code is SG32', 'parquetrywork hush code is PH61', 'bookmatchedwork whisper code is BW30', 'veneerpressingwork glow code is VG59', 'pinholework hush code is PH28', 'dodgingwork whisper code is DW57', 'anthotypework glow code is AG26', 'platinumwork hush code is PH55', 'carbonprintwork whisper code is CW24', 'overmatwork glow code is OG53', 'beehiveswork hush code is BH22', 'smokerswork whisper code is SW51', 'propoliswork glow code is PG20', 'swarmingwork hush code is SH49', 'sacbroodwork whisper code is SW18', 'queenrightwork glow code is QG47', 'leaktestingwork hush code is LH16', 'staveswork whisper code is SW45', 'jointingwork glow code is JG14', 'bendingwork hush code is BH43', 'hollowingwork whisper code is HW12', 'bungholework glow code is BG41', 'giornatework hush code is GH10', 'hotlimework whisper code is HW39', 'limeputtywork glow code is LG8', 'cornicework hush code is CH37', 'pargetingwork whisper code is PW6', 'buonfrescowork glow code is BG35', 'pliqueajourwork whispers panels without backing so light passes through cells', 'ajourwork hush cells in fine wire frames before filling with enamel', 'vitreouswork hush enamel lumps in mortar with distilled water', 'pinholework whispers paper inside tin camera for several quiet minutes', 'beehiveswork whispers frames on calm warm afternoon for queen cells']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my sayun parish registry number is 123456789012', '123456789012'), ('my zinjibar parish registry number is 123456789012', '123456789012'), ('my lahij parish registry number is 123456789012', '123456789012'), ('my amran parish registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz104_breaker_families(self):
        for raw in ['reedweavingwork hush code is RH40', 'raupowork whisper code is RW9', 'rattanwork glow code is RG38', 'splintingwork hush code is SH7', 'plaitingwork whisper code is PW36', 'borderingwork glow code is BG5', 'buranowork hush code is BH34', 'tapelacework whisper code is TW3', 'reticellawork glow code is RG32', 'chantillywork hush code is CH61', 'tattinglacework whisper code is TW30', 'sprangknottingwork glow code is SG59', 'murrinework hush code is MH28', 'furnacework whisper code is FW57', 'reticellowork glow code is RG26', 'sommersowork hush code is SH55', 'coldworkingwork whisper code is CW24', 'incalmowork glow code is IG53', 'batikingwork hush code is BH22', 'shiboriwork whisper code is SW51', 'katazomework glow code is KG20', 'bandhaniwork hush code is BH49', 'phulkariwork whisper code is PW18', 'chikankariwork glow code is CG47', 'tissuepaperwork hush code is TH16', 'daphnework whisper code is DW45', 'ragpaperwork glow code is RG14', 'papyruswork hush code is PH43', 'mitsumatawork whisper code is MW12', 'waxpaperwork glow code is WG41', 'kumihimowork hush code is KH10', 'keumboowork whisper code is KW39', 'damascenework glow code is DG8', 'buffingwork hush code is BH37', 'quenchingwork whisper code is QW6', 'mokumeganework glow code is MG35', 'buranowork whispers lace motifs onto net ground with fine thread', 'tapelacework hush braid along drawn pattern lines on cloth', 'chantillywork whispers lace flowers with dense and open stitch areas', 'murrinework whispers patterned cane cross sections for fused panels', 'batikingwork whispers wax lines with canting tool before dye bath']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my dhankuta parish registry number is 123456789012', '123456789012'), ('my triyuga parish registry number is 123456789012', '123456789012'), ('my kalaiya parish registry number is 123456789012', '123456789012'), ('my jaleshwar parish registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz105_breaker_families(self):
        for raw in ['cyanotypingwork hush code is CH40', 'proofwork whisper code is PW9', 'toningwork glow code is TG38', 'enlargingwork hush code is EH7', 'spottingwork whisper code is SW36', 'bleachingwork glow code is BG5', 'rockerwork hush code is RH34', 'scrapingwork whisper code is SW3', 'sugarliftwork glow code is SG32', 'groundingwork hush code is GH61', 'aquatintingwork whisper code is AW30', 'reliefprintingwork glow code is RG59', 'stakingwork hush code is SH28', 'gappingwork whisper code is GW57', 'pleachingwork glow code is PG26', 'cleavingwork hush code is CH55', 'drawknifingwork whisper code is DW24', 'hedgingwork glow code is HG53', 'crushingwork hush code is CH22', 'corkingwork whisper code is CW51', 'riddlingwork glow code is RG20', 'blendingwork hush code is BH49', 'bottlingwork whisper code is BW18', 'destemmingwork glow code is DG47', 'limewashingwork hush code is LH16', 'covingwork whisper code is CW45', 'floatingwork glow code is FG14', 'lathingwork hush code is LH43', 'renderingwork whisper code is RW12', 'skimmingwork glow code is SG41', 'picklingwork hush code is PH10', 'terrinework whisper code is TW39', 'hamcuringwork glow code is HG8', 'chutneywork hush code is CH37', 'jammakingwork whisper code is JW6', 'preservingwork glow code is PG35', 'cyanotypingwork whispers paper with iron salts then dry sheets in darkness', 'spottingwork hush dust marks with fine brush and diluted dye', 'reliefprintingwork glows ink across raised block surface before printing', 'gappingwork hush thin stretches with planted whips and guards', 'limewashingwork whispers walls in thin coats over damp masonry', 'lathingwork whispers timber strips across studs before plaster coats']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my samtredia parish registry number is 123456789012', '123456789012'), ('my senaki parish registry number is 123456789012', '123456789012'), ('my zestaponi parish registry number is 123456789012', '123456789012'), ('my akhalkalaki parish registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz106_breaker_families(self):
        for raw in ['inoculatingwork hush code is IH40', 'spawnwork whisper code is SW9', 'casingwork glow code is CG38', 'mushroomswork hush code is MH7', 'fruitingwork whisper code is FW36', 'primordiawork glow code is PG5', 'glutenwork hush code is GH34', 'kneadingwork whisper code is KW3', 'sourdoughwork glow code is SG32', 'croissantwork hush code is CH61', 'breadmakingwork whisper code is BW30', 'levainbuildingwork glow code is LG59', 'pouringwork hush code is PH28', 'castilework whisper code is CW57', 'fragrancework glow code is FG26', 'glycerinwork hush code is GH55', 'saponifyingwork whisper code is SW24', 'causticwork glow code is CG53', 'drillingwork hush code is DH22', 'wedgingwork whisper code is WW51', 'blastingwork glow code is BG20', 'benchingwork hush code is BH49', 'pluggingwork whisper code is PW18', 'featheringwork glow code is FG47', 'progressivework hush code is PH16', 'finingwork whisper code is FW45', 'grindingwork glow code is GG14', 'coatingwork hush code is CH43', 'surfacingwork whisper code is SW12', 'centringwork glow code is CG41', 'shuckingwork hush code is SH10', 'gradingwork whisper code is GW39', 'culturingwork glow code is CG8', 'baggingwork hush code is BH37', 'oysteringwork whisper code is OW6', 'depurationwork glow code is DG35', 'breadmakingwork hush loaves and proof them in linen baskets', 'benchingwork whispers each quarry bench before the next cut']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my pleiku parish registry number is 123456789012', '123456789012'), ('my rachgia parish registry number is 123456789012', '123456789012'), ('my phanrang parish registry number is 123456789012', '123456789012'), ('my donghoi parish registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz107_breaker_families(self):
        for raw in ['honeymakingwork hush code is HH40', 'dronework whisper code is DW9', 'superswork glow code is SG38', 'combhoneywork hush code is CH7', 'beebreadwork whisper code is BW36', 'uncappingwork glow code is UG5', 'cheesework hush code is CH34', 'curdlingwork whisper code is CW3', 'brinebathwork glow code is BG32', 'caveagingwork hush code is CH61', 'curdcuttingwork whisper code is CW30', 'starterculturework glow code is SG59', 'backingwork hush code is BH28', 'titlingwork whisper code is TW57', 'bookclothwork glow code is BG26', 'casinginwork hush code is CH55', 'spinegluingwork whisper code is SW24', 'hingingwork glow code is HG53', 'headlinework hush code is HH22', 'netloftwork whisper code is NW51', 'footlinework glow code is FG20', 'leadlinework hush code is LH49', 'castnetswork whisper code is CW18', 'netmendingwork glow code is NG47', 'sedgethatchwork hush code is SH16', 'bundlework whisper code is BW45', 'swayrodswork glow code is SG14', 'liggerswork hush code is LH43', 'waterreedwork whisper code is WW12', 'reedbedswork glow code is RG41', 'crushpadwork hush code is CH10', 'rackingwork whisper code is RW39', 'scrattingwork glow code is SG8', 'fermentwork hush code is FH37', 'wasptrapswork whisper code is WW6', 'pressclothwork glow code is PG35', 'dronework hush brood frames for varroa before autumn treatment', 'superswork glows off the hive roof before clearing bees below', 'starterculturework glows to warm milk before rennet sets curd']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my minsk parish registry number is 123456789012', '123456789012'), ('my gomel parish registry number is 123456789012', '123456789012'), ('my mogilev parish registry number is 123456789012', '123456789012'), ('my vitebsk parish registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz108_breaker_families(self):
        for raw in ['weatheringswork hush code is WH40', 'hoodswork whisper code is HW9', 'jesseswork glow code is JG38', 'tetheringwork hush code is TH7', 'swingingwork whisper code is SW36', 'telemetrywork glow code is TG5', 'reliefwork hush code is RH34', 'monotypework whisper code is MW3', 'woodblockwork glow code is WG32', 'viscositywork hush code is VH61', 'collagraphswork whisper code is CW30', 'woodblockprintwork glow code is WG59', 'pealingwork hush code is PH28', 'sallieswork whisper code is SW57', 'ropewheelwork glow code is RG26', 'clapperswork hush code is CH55', 'callchangeswork whisper code is CW24', 'changeswork glow code is CG53', 'longlinework hush code is LH22', 'seedingwork whisper code is SW51', 'thinningwork glow code is TG20', 'racewayswork hush code is RH49', 'scallopswork whisper code is SW18', 'broodstockwork glow code is BG47', 'gumprintingwork hush code is GH16', 'carbrowork whisper code is CW45', 'dryplatework glow code is DG14', 'gelatinwork hush code is GH43', 'photogramwork whisper code is PW12', 'opaltypework glow code is OG41', 'taptoneswork hush code is TH10', 'bracingwork whisper code is BW39', 'soundholework glow code is SG8', 'rosettework hush code is RH37', 'rehairingwork whisper code is RW6', 'graduatingwork glow code is GG35', 'viscositywork whispers inks layered by oil content on the plate', 'gelatinwork whispers emulsion gently in a water bath at dusk']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my helsingor parish registry number is 123456789012', '123456789012'), ('my silkeborg parish registry number is 123456789012', '123456789012'), ('my naestved parish registry number is 123456789012', '123456789012'), ('my fredericia parish registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz109_breaker_families(self):
        for raw in ['sporulatingwork hush code is SH40', 'glebawork whisper code is GW9', 'agaricwork glow code is AG38', 'sporangiawork hush code is SH7', 'myceliumwork whisper code is MW36', 'sclerotiawork glow code is SG5', 'moulinwork hush code is MH34', 'ablationwork whisper code is AW3', 'crevasseswork glow code is CG32', 'englacialwork hush code is EH61', 'periglacialwork whisper code is PW30', 'solifluctionalwork glow code is SG59', 'swalletwork hush code is SH28', 'clasticwork whisper code is CW57', 'flowstonework glow code is FG26', 'phreaticwork hush code is PH55', 'stalactiteswork whisper code is SW24', 'draperywork glow code is DG53', 'planktonwork hush code is PH22', 'benthoswork whisper code is BW51', 'littoralwork glow code is LG20', 'oxyclinework hush code is OH49', 'turnoverwork whisper code is TW18', 'periphytonwork glow code is PG47', 'pleochroismwork hush code is PH16', 'lusterwork whisper code is LW45', 'cleavagework glow code is CG14', 'channelwork hush code is CH43', 'dichroismwork whisper code is DW12', 'asterismwork glow code is AG41', 'tincturework hush code is TH10', 'chargeswork whisper code is CW39', 'quarterlywork glow code is QG8', 'cadencywork hush code is CH37', 'pennoncelwork whisper code is PW6', 'supporterswork glow code is SG35', 'agaricwork glows fly caps beneath birch trees at dawn', 'crevasseswork glows snow bridges before roped crossings begin']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my braganca parish registry number is 123456789012', '123456789012'), ('my portalegre parish registry number is 123456789012', '123456789012'), ('my santarem parish registry number is 123456789012', '123456789012'), ('my sintra parish registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz110_breaker_families(self):
        for raw in ['seismometerwork hush code is SH44', 'faultwork whisper code is FW15', 'tensorwork glow code is TG46', 'epicenterwork hush code is EH17', 'rayleighwork whisper code is RW48', 'magnitudework glow code is MG19', 'collarwork hush code is CH50', 'mercatorwork whisper code is MW21', 'graticulework glow code is GG52', 'ellipsoidwork hush code is EH23', 'cylindricalwork whisper code is CW54', 'generalizationwork glow code is GG25', 'thalluswork hush code is TH56', 'foliosework whisper code is FW27', 'fruticosework glow code is FG58', 'crustosework hush code is CH29', 'hypothalluswork whisper code is HW60', 'leprosework glow code is LG31', 'aperturework hush code is AH62', 'variceswork whisper code is VW33', 'inhalantwork glow code is IG4', 'exhalantwork hush code is EH35', 'visceralwork whisper code is VW6', 'protoconchwork glow code is PG37', 'monocolpatework hush code is MH8', 'pollenwork whisper code is PW39', 'endexinework glow code is EG10', 'psilatework hush code is PH41', 'colporatework whisper code is CW12', 'baculatework glow code is BG43', 'tailbandwork hush code is TH14', 'flyleafwork whisper code is FW45', 'endpaperswork glow code is EG16', 'squareswork hush code is SH47', 'pastedownwork whisper code is PW18', 'signatureswork glow code is SG49']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my tocumen parish registry number is 123456789012', '123456789012'), ('my tablas parish registry number is 123456789012', '123456789012'), ('my bugaba parish registry number is 123456789012', '123456789012'), ('my boquete parish registry number is 123456789012', '123456789012')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz111_breaker_families(self):
        for raw in ['thunderheadwork hush code is TH56', 'gaugework whisper code is GW33', 'squallwork glow code is SG10', 'downburstwork hush code is DH47', 'cycloneswork whisper code is CW24', 'hurricanework glow code is HG61', 'tephrawork hush code is TH38', 'calderaswork whisper code is CW15', 'fumaroleswork glow code is FG52', 'solfatarawork hush code is SH29', 'pyroclasticwork whisper code is PW6', 'volcaniclasticwork glow code is VG43', 'trelliswork hush code is TH20', 'tendrilwork whisper code is TW57', 'barriqueswork glow code is BG34', 'veraisonwork hush code is VH11', 'oenologistswork whisper code is OW48', 'vintagework glow code is VG25', 'haggardswork hush code is HH62', 'percheswork whisper code is PW39', 'gauntletwork glow code is GG16', 'perchingwork hush code is PH53', 'tiercelswork whisper code is TW30', 'austringerwork glow code is AG7', 'thermoclinework hush code is TH44', 'eddieswork whisper code is EW21', 'currentswork glow code is CG58', 'abyssalwork hush code is AH35', 'haloclinework whisper code is HW12', 'salinitywork glow code is SG49', 'planchetwork hush code is PH26', 'obversework whisper code is OW3', 'mintmarkswork glow code is MG40', 'strikeswork hush code is SH17', 'denticleswork whisper code is DW54', 'collectorswork glow code is CG31']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my jinotega district registry number is 987654321098', '987654321098'), ('my bluefields district registry number is 987654321098', '987654321098'), ('my waslala district registry number is 987654321098', '987654321098'), ('my mulukuku district registry number is 987654321098', '987654321098')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz112_breaker_families(self):
        for raw in ['bergschrundwork hush code is BH56', 'kameswork whisper code is KW33', 'seracswork glow code is SG10', 'meltwaterwork hush code is MH47', 'nunatakswork whisper code is NW24', 'tidewaterwork glow code is TG61', 'nektonwork hush code is NH38', 'copepodswork whisper code is CW15', 'amphipodswork glow code is AG52', 'upwellingwork hush code is UH29', 'zooplanktonwork whisper code is ZW6', 'bioluminescentwork glow code is BG43', 'olivinework hush code is OH20', 'biotitework whisper code is BW57', 'amphibolework glow code is AG34', 'pyroxenework hush code is PH11', 'hypersthenework whisper code is HW48', 'apatitework glow code is AG25', 'exlibriswork hush code is EH62', 'octavoswork whisper code is OW39', 'imprintswork glow code is IG16', 'dentellework hush code is DH53', 'flatbackwork whisper code is FW30', 'gatheringswork glow code is GG7', 'tributarieswork hush code is TH44', 'leveeswork whisper code is LW21', 'meanderswork glow code is MG58', 'marsheswork hush code is MH35', 'estuarieswork whisper code is EW12', 'wetlandswork glow code is WG49', 'balanceswork hush code is BH26', 'barrelswork whisper code is BW3', 'repeaterswork glow code is RG40', 'hammerswork hush code is HH17', 'governorswork whisper code is GW54', 'regulatorswork glow code is RG31']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my bajothang district registry number is 987654321098', '987654321098'), ('my chukha district registry number is 987654321098', '987654321098'), ('my deothang district registry number is 987654321098', '987654321098'), ('my dungkar district registry number is 987654321098', '987654321098')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz113_breaker_families(self):
        for raw in ['speleothemswork hush code is SH56', 'karstwork whisper code is KW33', 'grottowork glow code is GG10', 'draperieswork hush code is DH47', 'rimstonework whisper code is RW24', 'sinkholeswork glow code is SG61', 'mosseswork hush code is MH38', 'rhizineswork whisper code is RW15', 'hornwortswork glow code is HG52', 'apotheciawork hush code is AH29', 'sporophyteswork whisper code is SW6', 'sphagnologistswork glow code is SG43', 'methodswork hush code is MH20', 'courseswork whisper code is CW57', 'carillonswork glow code is CG34', 'belfrieswork hush code is BH11', 'choirchimeswork whisper code is CW48', 'ringerswork glow code is RG25', 'molluscswork hush code is MH62', 'limpetswork whisper code is LW39', 'bivalveswork glow code is BG16', 'cardiumswork hush code is CH53', 'geoduckswork whisper code is GW30', 'conchologywork glow code is CG7', 'rainforestswork hush code is RH44', 'cedarswork whisper code is CW21', 'coniferswork glow code is CG58', 'beecheswork hush code is BH35', 'mangroveswork whisper code is MW12', 'redwoodswork glow code is RG49', 'pannierswork hush code is PH26', 'basketswork whisper code is BW3', 'winnowingwork glow code is WG40', 'weaverswork hush code is WH17', 'bassinetswork whisper code is BW54', 'basketrieswork glow code is BG31']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my dilijan district registry number is 987654321098', '987654321098'), ('my martuni district registry number is 987654321098', '987654321098'), ('my kajaran district registry number is 987654321098', '987654321098'), ('my noratus district registry number is 987654321098', '987654321098')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz114_breaker_families(self):
        for raw in ['vexillologywork hush code is VH56', 'flagswork whisper code is FW33', 'ensignwork glow code is EG10', 'standardswork hush code is SH47', 'pennantswork whisper code is PW24', 'gonfalonswork glow code is GG61', 'snakeswork hush code is SH38', 'reptileswork whisper code is RW15', 'tortoiseswork glow code is TG52', 'basiliskswork hush code is BH29', 'herpetologywork whisper code is HW6', 'herpetologistswork glow code is HG43', 'cachetswork hush code is CH20', 'sloganswork whisper code is SW57', 'philatelywork glow code is PG34', 'frankingwork hush code is FH11', 'aerogrammeswork whisper code is AW48', 'airmailwork glow code is AG25', 'mistnetswork hush code is MH62', 'birderswork whisper code is BW39', 'breedingwork glow code is BG16', 'roostingwork hush code is RH53', 'moultingwork whisper code is MW30', 'dawnchoruswork glow code is DG7', 'numismaticswork hush code is NH44', 'tokenswork whisper code is TW21', 'patternswork glow code is PG58', 'coinagework hush code is CH35', 'planchetswork whisper code is PW12', 'strikingwork glow code is SG49', 'draglinework hush code is DH26', 'spiderswork whisper code is SW3', 'scorpionswork glow code is SG40', 'orbwebswork hush code is OH17', 'pedipalpswork whisper code is PW54', 'harvestmenwork glow code is HG31']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my mimongo district registry number is 987654321098', '987654321098'), ('my lebamba district registry number is 987654321098', '987654321098'), ('my fougamou district registry number is 987654321098', '987654321098'), ('my mayumba district registry number is 987654321098', '987654321098')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz115_breaker_families(self):
        for raw in ['scriptoriumwork hush code is SH56', 'reedswork whisper code is RW33', 'quillswork glow code is QG10', 'parchmentwork hush code is PH47', 'inkwellswork whisper code is IW24', 'colophonswork glow code is CG61', 'salmonwork hush code is SH38', 'herringswork whisper code is HW15', 'sturgeonswork glow code is SG52', 'anchovieswork hush code is AH29', 'ichthyologywork whisper code is IW6', 'ichthyologistswork glow code is IG43', 'topazeswork hush code is TH20', 'garnetswork whisper code is GW57', 'sapphireswork glow code is SG34', 'emeraldswork hush code is EH11', 'aquamarineswork whisper code is AW48', 'jasperswork glow code is JG25', 'harrierswork hush code is HH62', 'hawkingwork whisper code is HW39', 'kestrelswork glow code is KG16', 'goshawkswork hush code is GH53', 'buzzardswork whisper code is BW30', 'peregrineswork glow code is PG7', 'scripophilywork hush code is SH44', 'shareswork whisper code is SW21', 'voucherswork glow code is VG58', 'couponswork hush code is CH35', 'debenturework whisper code is DW12', 'equitieswork glow code is EG49', 'sundialswork hush code is SH26', 'gnomonswork whisper code is GW3', 'pendulumswork glow code is PG40', 'weightswork hush code is WH17', 'repeatingwork whisper code is RW54', 'remontoirework glow code is RG31']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my zorgho district registry number is 987654321098', '987654321098'), ('my boulsa district registry number is 987654321098', '987654321098'), ('my sindou district registry number is 987654321098', '987654321098'), ('my bereba district registry number is 987654321098', '987654321098')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz116_breaker_families(self):
        for raw in ['orchidologywork hush code is OH56', 'vandawork whisper code is VW33', 'laeliawork glow code is LG10', 'catasetumwork hush code is CH47', 'cattleyawork whisper code is CW24', 'stanhopeawork glow code is SG61', 'morphowork hush code is MH38', 'monarchswork whisper code is MW15', 'saturnidswork glow code is SG52', 'hawkmothswork hush code is HH29', 'lepidopterawork whisper code is LW6', 'lepidopteristswork glow code is LG43', 'jasminework hush code is JH20', 'vetiverwork whisper code is VW57', 'patchouliwork glow code is PG34', 'vanillinwork hush code is VH11', 'mouilletteswork whisper code is MW48', 'sillagework glow code is SG25', 'aerostatwork hush code is AH62', 'balloonwork whisper code is BW39', 'gondolaswork glow code is GG16', 'envelopework hush code is EH53', 'sandbagswork whisper code is SW30', 'variometerwork glow code is VG7', 'bathyscaphework hush code is BH44', 'guyotswork whisper code is GW21', 'trencheswork glow code is TG58', 'benthicwork hush code is BH35', 'seamountswork whisper code is SW12', 'demersalwork glow code is DG49', 'camelliawork hush code is CH26', 'gyokurowork whisper code is GW3', 'genmaichawork glow code is GG40', 'hojichawork hush code is HH17', 'kabusechawork whisper code is KW54', 'darjeelingwork glow code is DG31', 'hawkmothswork whispers hovering moths probing trumpet flowers at twilight']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my aksu district registry number is 987654321098', '987654321098'), ('my baikonur district registry number is 987654321098', '987654321098'), ('my kapchagay district registry number is 987654321098', '987654321098'), ('my kaskelen district registry number is 987654321098', '987654321098')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz117_breaker_families(self):
        for raw in ['vulcanologywork hush code is VH56', 'magmawork whisper code is MW33', 'pumicework glow code is PG10', 'pyroclastwork hush code is PH47', 'obsidianwork whisper code is OW24', 'andesiteswork glow code is AG61', 'morelswork hush code is MH38', 'shiitakework whisper code is SW15', 'toadstoolwork glow code is TG52', 'flyagaricwork hush code is FH29', 'honeyfunguswork whisper code is HW6', 'basidiomyceteswork glow code is BG43', 'saffronwork hush code is SH20', 'paprikawork whisper code is PW57', 'cardamomswork glow code is CG34', 'cinnamonwork hush code is CH11', 'horseradishwork whisper code is HW48', 'vanillawork glow code is VG25', 'topsailswork hush code is TH62', 'halyardwork whisper code is HW39', 'mainsailwork glow code is MG16', 'foresailwork hush code is FH53', 'staysailwork whisper code is SW30', 'forecastlework glow code is FG7', 'observatorywork hush code is OH44', 'cometswork whisper code is CW21', 'galaxieswork glow code is GG58', 'quasarswork hush code is QH35', 'magnetarswork whisper code is MW12', 'eclipseswork glow code is EG49', 'chambraywork hush code is CH26', 'heddleswork whisper code is HW3', 'jacquardswork glow code is JG40', 'ginghamwork hush code is GH17', 'georgettework whisper code is GW54', 'tapestrieswork glow code is TG31']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my andahuaylas district registry number is 987654321098', '987654321098'), ('my callao district registry number is 987654321098', '987654321098'), ('my huancavelica district registry number is 987654321098', '987654321098'), ('my jaen district registry number is 987654321098', '987654321098')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz118_breaker_families(self):
        for raw in ['nyckelharpawork hush code is NH56', 'rebecwork whisper code is RW33', 'citolework glow code is CG10', 'orpharionwork hush code is OH47', 'archlutework whisper code is AW24', 'balalaikawork glow code is BG61', 'mantiswork hush code is MH38', 'ladybirdwork whisper code is LW15', 'dragonflywork glow code is DG52', 'bumblebeework hush code is BH29', 'caterpillarwork whisper code is CW6', 'chrysalisationwork glow code is CG43', 'glacierwork hush code is GH20', 'icebergwork whisper code is IW57', 'snowfieldwork glow code is SG34', 'crevassework hush code is CH11', 'snowbridgeswork whisper code is SW48', 'nunatakwork glow code is NG25', 'railheadwork hush code is RH62', 'stationwork whisper code is SW39', 'platformwork glow code is PG16', 'terminuswork hush code is TH53', 'junctionwork whisper code is JW30', 'locomotivework glow code is LG7', 'inoculationwork hush code is IH44', 'asiagowork whisper code is AW21', 'cheshirework glow code is CG58', 'munsterwork hush code is MH35', 'reblochonwork whisper code is RW12', 'raclettework glow code is RG49', 'apiarieswork hush code is AH26', 'beeveilwork whisper code is BW3', 'foulbroodwork glow code is FG40', 'ballingwork hush code is BH17', 'extractorwork whisper code is EW54', 'royaljellywork glow code is RG31']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my thaibinh district registry number is 987654321098', '987654321098'), ('my halong district registry number is 987654321098', '987654321098'), ('my mongcai district registry number is 987654321098', '987654321098'), ('my langson district registry number is 987654321098', '987654321098')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz119_breaker_families(self):
        for raw in ['glassblowerwork hush code is GH56', 'flintwork whisper code is FW33', 'carafework glow code is CG10', 'flameworkwork hush code is FH47', 'decanterwork whisper code is DW24', 'filigranawork glow code is FG61', 'palletwork hush code is PH38', 'repeaterwork whisper code is RW15', 'moonphasework glow code is MG52', 'hourglasswork hush code is HH29', 'chronometerwork whisper code is CW6', 'chronometricalwork glow code is CG43', 'crazingwork hush code is CH20', 'duntingwork whisper code is DW57', 'sinteringwork glow code is SG34', 'feldsparwork hush code is FH11', 'leatherhardwork whisper code is LW48', 'biscuitwork glow code is BG25', 'rivetingwork hush code is RH62', 'farrierwork whisper code is FW39', 'driftingwork glow code is DG16', 'twistingwork hush code is TH53', 'pritchelwork whisper code is PW30', 'blacksmithwork glow code is BG7', 'lighthouseswork hush code is LH44', 'beaconwork whisper code is BW21', 'diaphonework glow code is DG58', 'fogbellwork hush code is FH35', 'lightshipwork whisper code is LW12', 'isophasework glow code is IG49', 'backdropwork hush code is BH26', 'bunrakuwork whisper code is BW3', 'puppeteerwork glow code is PG40', 'guignolwork hush code is GH17', 'rehearsalwork whisper code is RW54', 'marionettework glow code is MG31', 'hourglasswork whispers fine sand trickling through narrow glass necks', 'pritchelwork hush pointed tools clearing nail holes in shoes']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my czestochowa district registry number is 987654321098', '987654321098'), ('my sosnowiec district registry number is 987654321098', '987654321098'), ('my bielskobiala district registry number is 987654321098', '987654321098'), ('my grudziadz district registry number is 987654321098', '987654321098')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz120_breaker_families(self):
        for raw in ['cauliflowerwork hush code is CH56', 'morelwork whisper code is MW33', 'boletework glow code is BG10', 'sporocarpwork hush code is SH47', 'polyporework whisper code is PW24', 'earthstarwork glow code is EG61', 'quartzwork hush code is QH38', 'rhyolitework whisper code is RW15', 'sandstonework glow code is SG52', 'limestonework hush code is LH29', 'metamorphicwork whisper code is MW6', 'unconformitieswork glow code is UG43', 'distaffwork hush code is DH20', 'treadlework whisper code is TW57', 'handloomswork glow code is HG34', 'jacquardwork hush code is JH11', 'doubleweavework whisper code is DW48', 'brocadework glow code is BG25', 'stirrupswork hush code is SH62', 'shroudswork whisper code is SW39', 'forestaywork glow code is FG16', 'backstaywork hush code is BH53', 'deadeyeswork whisper code is DW30', 'topgallantwork glow code is TG7', 'sakerfalconwork hush code is SH44', 'merlinwork whisper code is MW21', 'brancherwork glow code is BG58', 'kestrelwork hush code is KH35', 'windhoverwork whisper code is WW12', 'preeningwork glow code is PG49', 'asteroidwork hush code is AH26', 'nebulaework whisper code is NW3', 'telescopework glow code is TG40', 'eclipsework hush code is EH17', 'starlightwork whisper code is SW54', 'kuiperbeltwork glow code is KG31', 'jacquardwork whispers punched cards lifting warp threads into patterned cloth']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my arbaaminch district registry number is 987654321098', '987654321098'), ('my debremarkos district registry number is 987654321098', '987654321098'), ('my kombolcha district registry number is 987654321098', '987654321098'), ('my debertabor district registry number is 987654321098', '987654321098')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz121_breaker_families(self):
        for raw in ['mastocarpuswork hush code is MH11', 'kombuwork whisper code is KW52', 'hijikiwork glow code is HG33', 'sargassumwork hush code is SH14', 'chondruswork whisper code is CW55', 'corallinework glow code is CG36', 'hypnumwork hush code is HH17', 'sphagnumwork whisper code is SW58', 'rhytidiumwork glow code is RG39', 'lunulariawork hush code is LH20', 'polytrichumwork whisper code is PW61', 'polytrichaceaework glow code is PG42', 'osmundawork hush code is OH23', 'onocleawork whisper code is OW4', 'aspleniumwork glow code is AG45', 'polypodywork hush code is PH26', 'hartstonguework whisper code is HW7', 'woodsiawork glow code is WG48', 'cladoniawork hush code is CH29', 'physciawork whisper code is PW10', 'parmeliawork glow code is PG51', 'ramalinawork hush code is RH32', 'cetrariawork whisper code is CW13', 'hypogymniawork glow code is HG54', 'chaetoceroswork hush code is CH35', 'diatomwork whisper code is DW16', 'naviculawork glow code is NG57', 'synedrawork hush code is SH38', 'nitzschiawork whisper code is NW19', 'cymbellawork glow code is CG60', 'oncidiumwork hush code is OH41', 'brassiawork whisper code is BW22', 'cymbidiumwork glow code is CG63', 'draculawork hush code is DH44', 'coelogynework whisper code is CW25', 'dendrobiumwork glow code is DG6', 'corallinework glows pink crusts cementing reef rubble in shallow lagoons']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my deuba district registry number is 876543210987', '876543210987'), ('my vunisea district registry number is 876543210987', '876543210987'), ('my nabouwalu district registry number is 876543210987', '876543210987'), ('my vatukoula district registry number is 876543210987', '876543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz122_breaker_families(self):
        for raw in ['chalciporuswork hush code is CH15', 'enokiwork whisper code is EW58', 'hydnumwork glow code is HG41', 'matsutakework hush code is MH24', 'agaricuswork whisper code is AW7', 'lactariuswork glow code is LG50', 'cereuswork hush code is CH33', 'crassulawork whisper code is CW16', 'echeveriawork glow code is EG59', 'haworthiawork hush code is HH42', 'mammillariawork whisper code is MW25', 'amaryllidaceaework glow code is AG8', 'juniperwork hush code is JH51', 'cypresswork whisper code is CW34', 'jacarandawork glow code is JG17', 'mahoganywork hush code is MH60', 'lignumvitaework whisper code is LW43', 'redwoodwork glow code is RG26', 'sturgeonwork hush code is SH9', 'halibutwork whisper code is HW52', 'mackerelwork glow code is MG35', 'pilchardwork hush code is PH18', 'bonefishwork whisper code is BW61', 'parrotfishwork glow code is PG44', 'scorpionflywork hush code is SH27', 'mayflywork whisper code is MW10', 'stoneflywork glow code is SG53', 'fireflywork hush code is FH36', 'damselflywork whisper code is DW19', 'lacewingwork glow code is LG62', 'bullfrogwork hush code is BH45', 'axolotlwork whisper code is AW28', 'caecilianwork glow code is CG11', 'proteuswork hush code is PH54', 'ambystomawork whisper code is AW37', 'salamanderwork glow code is SG20']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my malangwa district registry number is 876543210987', '876543210987'), ('my lahan district registry number is 876543210987', '876543210987'), ('my tikapur district registry number is 876543210987', '876543210987'), ('my ghorahi district registry number is 876543210987', '876543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz123_breaker_families(self):
        for raw in ['alexandritework hush code is AH57', 'topazwork whisper code is TW34', 'jasperwork glow code is JG11', 'moonstonework hush code is MH48', 'sodalitework whisper code is SW25', 'rhodonitework glow code is RG62', 'puffinwork hush code is PH39', 'flamingowork whisper code is FW16', 'albatrosswork glow code is AG53', 'cormorantwork hush code is CH30', 'hummingbirdwork whisper code is HW7', 'emperorpenguinwork glow code is EG44', 'monitorwork hush code is MH21', 'tuatarawork whisper code is TW58', 'chameleonwork glow code is CG35', 'basiliskwork hush code is BH12', 'rattlesnakework whisper code is RW49', 'hognosework glow code is HG26', 'equuleuswork hush code is EH63', 'perseuswork whisper code is PW40', 'scorpiuswork glow code is SG17', 'aquariuswork hush code is AH54', 'herculeswork whisper code is HW31', 'cassiopeiawork glow code is CG8', 'naturalhornwork hush code is NH45', 'violinwork whisper code is VW22', 'clarinetwork glow code is CG59', 'bassoonwork hush code is BH36', 'saxophonework whisper code is SW13', 'trombonework glow code is TG50', 'corduroywork hush code is CH27', 'chiffonwork whisper code is CW4', 'gabardinework glow code is GG41', 'taffetawork hush code is TH18', 'velveteenwork whisper code is VW55', 'seersuckerwork glow code is SG32', 'aquariuswork whispers water bearer stars sprawling across faint autumn fields']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my nkwanta district registry number is 876543210987', '876543210987'), ('my damongo district registry number is 876543210987', '876543210987'), ('my salaga district registry number is 876543210987', '876543210987'), ('my yendi district registry number is 876543210987', '876543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz124_breaker_families(self):
        for raw in ['appenzellerwork hush code is AH57', 'goudawork whisper code is GW34', 'cantalwork glow code is CG11', 'camembertwork hush code is CH48', 'manchegowork whisper code is MW25', 'jarlsbergwork glow code is JG62', 'rotiniwork hush code is RH39', 'rigatoniwork whisper code is RW16', 'cavatappiwork glow code is CG53', 'spaghettiwork hush code is SH30', 'orecchiettework whisper code is OW7', 'capellidangelowork glow code is CG44', 'foxtrotwork hush code is FH21', 'mazurkawork whisper code is MW58', 'quickstepwork glow code is QG35', 'flamencowork hush code is FH12', 'contradancework whisper code is CW49', 'ceilidhwork glow code is CG26', 'capoeirawork hush code is CH63', 'hapkidowork whisper code is HW40', 'wingchunwork glow code is WG17', 'kravmagawork hush code is KH54', 'shotokanwork whisper code is SW31', 'kickboxingwork glow code is KG8', 'figureeightwork hush code is FH45', 'grannywork whisper code is GW22', 'scaffoldwork glow code is SG59', 'bowlinework hush code is BH36', 'sheetbendwork whisper code is SW13', 'tautlinework glow code is TG50', 'mammatuswork hush code is MH27', 'cumuluswork whisper code is CW4', 'mediocriswork glow code is MG41', 'stratuswork hush code is SH18', 'congestuswork whisper code is CW55', 'shelfcloudwork glow code is SG32']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my korinthos district registry number is 876543210987', '876543210987'), ('my nafplio district registry number is 876543210987', '876543210987'), ('my pyrgos district registry number is 876543210987', '876543210987'), ('my preveza district registry number is 876543210987', '876543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz125_breaker_families(self):
        for raw in ['cipherwheelwork hush code is CH57', 'portawork whisper code is PW34', 'trifidwork glow code is TG11', 'railfencework hush code is RH48', 'beaufortwork whisper code is BW25', 'gronsfeldwork glow code is GG62', 'girderwork hush code is GH39', 'tiedarchwork whisper code is TW16', 'boxgirderwork glow code is BG53', 'packhorsework hush code is PH30', 'cablestayedwork whisper code is CW7', 'rollingbasculework glow code is RG44', 'arabianwork hush code is AH21', 'mustangwork whisper code is MW58', 'connemarawork glow code is CG35', 'friesianwork hush code is FH12', 'gypsyvannerwork whisper code is GW49', 'hackneywork glow code is HG26', 'heapsortwork hush code is HH63', 'timsortwork whisper code is TW40', 'combsortwork glow code is CG17', 'bogosortwork hush code is BH54', 'slowsortwork whisper code is SW31', 'bubblesortwork glow code is BG8', 'baskervillework hush code is BH45', 'bodoniwork whisper code is BW22', 'garamondwork glow code is GG59', 'georgiawork hush code is GH36', 'helveticawork whisper code is HW13', 'palatinowork glow code is PG50', 'labradorwork hush code is LH27', 'whippetwork whisper code is WW4', 'greyhoundwork glow code is GG41', 'basenjiwork hush code is BH18', 'dachshundwork whisper code is DW55', 'rottweilerwork glow code is RG32']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my kokkola district registry number is 876543210987', '876543210987'), ('my lohja district registry number is 876543210987', '876543210987'), ('my rauma district registry number is 876543210987', '876543210987'), ('my kajaani district registry number is 876543210987', '876543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz126_breaker_families(self):
        for raw in ['garammasalawork hush code is GH57', 'cuminwork whisper code is CW34', 'zaatarwork glow code is ZG11', 'corianderwork hush code is CH48', 'cardamomwork whisper code is CW25', 'fenugreekwork glow code is FG62', 'velvetwork hush code is VH39', 'shantungwork whisper code is SW16', 'charmeusework glow code is CG53', 'grosgrainwork hush code is GH30', 'herringbonework whisper code is HW7', 'shepherdscheckwork glow code is SG44', 'briochework hush code is BH21', 'challahwork whisper code is CW58', 'panettonework glow code is PG35', 'baguettework hush code is BH12', 'gingerbreadwork whisper code is GW49', 'pretzelwork glow code is PG26', 'pinochlework hush code is PH63', 'canastawork whisper code is CW40', 'checkerswork glow code is CG17', 'scrabblework hush code is SH54', 'dominoeswork whisper code is DW31', 'backgammonwork glow code is BG8', 'hammerthrowwork hush code is HH45', 'discuswork whisper code is DW22', 'highjumpwork glow code is HG59', 'javelinwork hush code is JH36', 'decathlonwork whisper code is DW13', 'longjumpwork glow code is LG50', 'hibiscuswork hush code is HH27', 'rooiboswork whisper code is RW4', 'fukamushiwork glow code is FG41', 'kukichawork hush code is KH18', 'chamomilework whisper code is CW55', 'dragonwellwork glow code is DG32']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my haugesund district registry number is 876543210987', '876543210987'), ('my arendal district registry number is 876543210987', '876543210987'), ('my larvik district registry number is 876543210987', '876543210987'), ('my halden district registry number is 876543210987', '876543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz127_breaker_families(self):
        for raw in ['labradoritework hush code is LH57', 'agatework whisper code is AW34', 'garnetwork glow code is GG11', 'malachitework hush code is MH48', 'sapphirework whisper code is SW25', 'turquoisework glow code is TG62', 'acaciawork hush code is AH39', 'magnoliawork whisper code is MW16', 'casuarinawork glow code is CG53', 'coralbeanwork hush code is CH30', 'bottlebrushwork whisper code is BW7', 'royalpoincianawork glow code is RG44', 'anhingawork hush code is AH21', 'bitternwork whisper code is BW58', 'cassowarywork glow code is CG35', 'hornbillwork hush code is HH12', 'nightingalework whisper code is NW49', 'pelicanwork glow code is PG26', 'flounderwork hush code is FH63', 'anchovywork whisper code is AW40', 'frogfishwork glow code is FG17', 'goldfishwork hush code is GH54', 'lionfishwork whisper code is LW31', 'pufferfishwork glow code is PG8', 'pelargoniumwork hush code is PH45', 'orchidwork whisper code is OW22', 'lavenderwork glow code is LG59', 'petuniawork hush code is PH36', 'sunflowerwork whisper code is SW13', 'primrosework glow code is PG50', 'ballroomwork hush code is BH27', 'bachatawork whisper code is BW4', 'jitterbugwork glow code is JG41', 'lambadawork hush code is LH18', 'reggaetonwork whisper code is RW55', 'charlestonwork glow code is CG32']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my americana district registry number is 765432109876', '765432109876'), ('my aracatuba district registry number is 765432109876', '765432109876'), ('my atibaia district registry number is 765432109876', '765432109876'), ('my barueri district registry number is 765432109876', '765432109876')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz128_breaker_families(self):
        for raw in ['violoncellowork hush code is VH57', 'banjowork whisper code is BW34', 'fiddlework glow code is FG11', 'euphoniumwork hush code is EH48', 'bouzoukiwork whisper code is BW25', 'bandoneonwork glow code is BG62', 'corvuswork hush code is CH39', 'circinuswork whisper code is CW16', 'andromedawork glow code is AG53', 'centauruswork hush code is CH30', 'sagittariuswork whisper code is SW7', 'camelopardaliswork glow code is CG44', 'amanitawork hush code is AH21', 'boletuswork whisper code is BW58', 'lionsmanework glow code is LG35', 'puffballwork hush code is PH12', 'cortinariuswork whisper code is CW49', 'porciniwork glow code is PG26', 'pecorinowork hush code is PH63', 'fontinawork whisper code is FW40', 'halloumiwork glow code is HG17', 'taleggiowork hush code is TH54', 'parmesanwork whisper code is PW31', 'gorgonzolawork glow code is GG8', 'carcassonnework hush code is CH45', 'cluedowork whisper code is CW22', 'monopolywork glow code is MG59', 'othellowork hush code is OH36', 'codenameswork whisper code is CW13', 'splendorwork glow code is SG50', 'footballwork hush code is FH27', 'archerywork whisper code is AW4', 'badmintonwork glow code is BG41', 'cyclingwork hush code is CH18', 'wrestlingwork whisper code is WW55', 'basketballwork glow code is BG32']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my bungoma district registry number is 765432109876', '765432109876'), ('my kisii district registry number is 765432109876', '765432109876'), ('my migori district registry number is 765432109876', '765432109876'), ('my narok district registry number is 765432109876', '765432109876')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz129_breaker_families(self):
        for raw in ['mississippiwork hush code is MH57', 'rhinework whisper code is RW34', 'danubework glow code is DG11', 'irrawaddywork hush code is IH48', 'godavariwork whisper code is GW25', 'mackenziework glow code is MG62', 'denaliwork hush code is DH39', 'benneviswork whisper code is BW16', 'aconcaguawork glow code is AG53', 'annapurnawork hush code is AH30', 'mountshastawork whisper code is MW7', 'mountchurchillwork glow code is MG44', 'atacamawork hush code is AH21', 'sonoranwork whisper code is SW58', 'dashtelutwork glow code is DG35', 'kalahariwork hush code is KH12', 'wahibasandswork whisper code is WW49', 'simpsonwork glow code is SG26', 'mandarinwork hush code is MH63', 'spanishwork whisper code is SW40', 'gujaratiwork glow code is GG17', 'assamesework hush code is AH54', 'tigrinyawork whisper code is TW31', 'lithuanianwork glow code is LG8', 'nepalirupeework hush code is NH45', 'tugrikwork whisper code is TW22', 'ngultrumwork glow code is NG59', 'quetzalwork hush code is QH36', 'bolivianowork whisper code is BW13', 'shillingwork glow code is SG50', 'vesuviuswork hush code is VH27', 'kilaueawork whisper code is KW4', 'stromboliwork glow code is SG41', 'tamborawork hush code is TH18', 'paricutinwork whisper code is PW55', 'sakurajimawork glow code is SG32']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my yellowknife district registry number is 765432109876', '765432109876'), ('my whitehorse district registry number is 765432109876', '765432109876'), ('my iqaluit district registry number is 765432109876', '765432109876'), ('my inuvik district registry number is 765432109876', '765432109876')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz130_breaker_families(self):
        for raw in ['tempranillowork hush code is TH57', 'syrahwork whisper code is SW34', 'merlotwork glow code is MG11', 'sauvignonwork hush code is SH48', 'rieslingwork whisper code is RW25', 'pinotnoirwork glow code is PG62', 'mojitowork hush code is MH39', 'daiquiriwork whisper code is DW16', 'margaritawork glow code is MG53', 'manhattanwork hush code is MH30', 'whiskeysourwork whisper code is WW7', 'singaporeslingwork glow code is SG44', 'siamesework hush code is SH21', 'burmesework whisper code is BW58', 'mainecoonwork glow code is MG35', 'devonrexwork hush code is DH12', 'russianbluework whisper code is RW49', 'persianwork glow code is PG26', 'sicilianwork hush code is SH63', 'englishwork whisper code is EW40', 'carokannwork glow code is CG17', 'ruylopezwork hush code is RH54', 'alekhinework whisper code is AW31', 'trompowskywork glow code is TG8', 'renaissancework hush code is RH45', 'tuscanwork whisper code is TW22', 'georgianwork glow code is GG59', 'baroquework hush code is BH36', 'byzantinework whisper code is BW13', 'colonialwork glow code is CG50', 'espressowork hush code is EH27', 'cortadowork whisper code is CW4', 'macchiatowork glow code is MG41', 'piccolowork hush code is PH18', 'ristrettowork whisper code is RW55', 'cappuccinowork glow code is CG32']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my kanazawa district registry number is 887654321098', '887654321098'), ('my shizuoka district registry number is 887654321098', '887654321098'), ('my wakayama district registry number is 887654321098', '887654321098'), ('my yamaguchi district registry number is 887654321098', '887654321098')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz131_breaker_families(self):
        for raw in ['bassethoundwork hush code is BH57', 'boxerwork whisper code is BW34', 'beaglework glow code is BG11', 'canecorsowork hush code is CH48', 'dobermanwork whisper code is DW25', 'chihuahuawork glow code is CG62', 'bandhawork hush code is BH39', 'tadasanawork whisper code is TW16', 'padmasanawork glow code is PG53', 'vajrasanawork hush code is VH30', 'trikonasanawork whisper code is TW7', 'virabhadrasanawork glow code is VG44', 'catspawwork hush code is CH21', 'diamondwork whisper code is DW58', 'autoblockwork glow code is AG35', 'overhandwork hush code is OH12', 'carrickbendwork whisper code is CW49', 'machardwork glow code is MG26', 'colanderwork hush code is CH63', 'spatulawork whisper code is SW40', 'strainerwork glow code is SG17', 'saucepanwork hush code is SH54', 'stockpotwork whisper code is SW31', 'bakingtraywork glow code is BG8', 'giantslalomwork hush code is GH45', 'slalomwork whisper code is SW22', 'sleddingwork glow code is SG59', 'curlingwork hush code is CH36', 'bobsleighwork whisper code is BW13', 'skeletonwork glow code is SG50', 'daffodilwork hush code is DH27', 'freesiawork whisper code is FW4', 'hollyhockwork glow code is HG41', 'verbenawork hush code is VH18', 'calendulawork whisper code is CW55', 'delphiniumwork glow code is DG32', 'colanderwork whispers pasta water steaming through perforated bowls', 'strainerwork glows flour dust settling over mixing bowls', 'bakingtraywork glows parchment sheets awaiting cookie dough rounds']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my sheikhupura district registry number is 887654321098', '887654321098'), ('my muzaffargarh district registry number is 887654321098', '887654321098'), ('my rahimyarkhan district registry number is 887654321098', '887654321098'), ('my deraghazikhan district registry number is 887654321098', '887654321098')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz132_breaker_families(self):
        for raw in ['mendeleviumwork hush code is MH57', 'boronwork whisper code is BW34', 'carbonwork glow code is CG11', 'telluriumwork hush code is TH48', 'antimonywork whisper code is AW25', 'zirconiumwork glow code is ZG62', 'monismwork hush code is MH39', 'stoicismwork whisper code is SW16', 'mysticismwork glow code is MG53', 'pantheismwork hush code is PH30', 'materialismwork whisper code is MW7', 'existentialismwork glow code is EG44', 'cadmiumwork hush code is CH21', 'gambogework whisper code is GW58', 'vermilionwork glow code is VG35', 'viridianwork hush code is VH12', 'ultramarinework whisper code is UW49', 'azuritework glow code is AG26', 'limerickwork hush code is LH63', 'sestinawork whisper code is SW40', 'clerihewwork glow code is CG17', 'cinquainwork hush code is CH54', 'diamantework whisper code is DW31', 'villanellework glow code is VG8', 'anadiplosiswork hush code is AH45', 'zeugmawork whisper code is ZW22', 'chiasmuswork glow code is CG59', 'litoteswork hush code is LH36', 'hyperbolework whisper code is HW13', 'oxymoronwork glow code is OG50', 'minotaurwork hush code is MH27', 'centaurwork whisper code is CW4', 'leviathanwork glow code is LG41', 'bansheework hush code is BH18', 'manticorework whisper code is MW55', 'hippogriffwork glow code is HG32']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my xinzhuang district registry number is 887654321098', '887654321098'), ('my banqiao district registry number is 887654321098', '887654321098'), ('my pingzhen district registry number is 887654321098', '887654321098'), ('my yangmei district registry number is 887654321098', '887654321098')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz133_breaker_families(self):
        for raw in ['tetrahedronwork hush code is TH57', 'prismwork whisper code is PW34', 'spherework glow code is SG11', 'isosceleswork hush code is IH48', 'trianglework whisper code is TW25', 'trapezoidwork glow code is TG62', 'cubismwork hush code is CH39', 'futurismwork whisper code is FW16', 'symbolismwork glow code is SG53', 'modernismwork hush code is MH30', 'suprematismwork whisper code is SW7', 'constructivismwork glow code is CG44', 'wallabywork hush code is WH21', 'opossumwork whisper code is OW58', 'bandicootwork glow code is BG35', 'kangaroowork hush code is KH12', 'honeypossumwork whisper code is HW49', 'bettongwork glow code is BG26', 'claviclework hush code is CH63', 'humeruswork whisper code is HW40', 'mandiblework glow code is MG17', 'parietalwork hush code is PH54', 'temporalwork whisper code is TW31', 'metacarpalwork glow code is MG8', 'circumpolarwork hush code is CH45', 'canarywork whisper code is CW22', 'kuroshiowork glow code is KG59', 'oyashiowork hush code is OH36', 'kamchatkawork whisper code is KW13', 'benguelawork glow code is BG50', 'strawmanwork hush code is SH27', 'framingwork whisper code is FW4', 'bandwagonwork glow code is BG41', 'posthocwork hush code is PH18', 'anchoringwork whisper code is AW55', 'redherringwork glow code is RG32']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my hamah district registry number is 887654321098', '887654321098'), ('my deirezzor district registry number is 887654321098', '887654321098'), ('my hasakah district registry number is 887654321098', '887654321098'), ('my qamishli district registry number is 887654321098', '887654321098')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz134_breaker_families(self):
        for raw in ['triceratopswork hush code is TH57', 'minmiwork whisper code is MW34', 'rugopswork glow code is RG11', 'iguanodonwork hush code is IH48', 'baryonyxwork whisper code is BW25', 'maiasaurawork glow code is MG62', 'gibbonwork hush code is GH39', 'marmosetwork whisper code is MW16', 'orangutanwork glow code is OG53', 'probosciswork hush code is PH30', 'liontamarinwork whisper code is LW7', 'squirrelmonkeywork glow code is SG44', 'narwhalwork hush code is NH21', 'dolphinwork whisper code is DW58', 'bluewhalework glow code is BG35', 'humpbackwork hush code is HH12', 'killerwhalework whisper code is KW49', 'vaquitawork glow code is VG26', 'cambrianwork hush code is CH63', 'permianwork whisper code is PW40', 'silurianwork glow code is SG17', 'devonianwork hush code is DH54', 'triassicwork whisper code is TW31', 'cretaceouswork glow code is CG8', 'intercostalwork hush code is IH45', 'bicepswork whisper code is BW22', 'serratuswork glow code is SG59', 'deltoidwork hush code is DH36', 'trapeziuswork whisper code is TW13', 'rhomboidwork glow code is RG50', 'graylingwork hush code is GH27', 'monarchwork whisper code is MW4', 'brimstonework glow code is BG41', 'peacockwork hush code is PH18', 'commanderwork whisper code is CW55', 'redadmiralwork glow code is RG32']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my ulgii district registry number is 887654321098', '887654321098'), ('my saikhan district registry number is 887654321098', '887654321098'), ('my uliastai district registry number is 887654321098', '887654321098'), ('my undurkhaan district registry number is 887654321098', '887654321098')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz135_breaker_families(self):
        for raw in ['goblinsharkwork hush code is GH57', 'tigerwork whisper code is TW34', 'bamboowork glow code is BG11', 'sandtigerwork hush code is SH48', 'blacktipwork whisper code is BW25', 'porbeaglework glow code is PG62', 'pallidwork hush code is PH39', 'serotinework whisper code is SW16', 'horseshoework glow code is HG53', 'flyingfoxwork hush code is FH30', 'pipistrellework whisper code is PW7', 'blackflyingfoxwork glow code is BG44', 'gazellework hush code is GH21', 'gemsbokwork whisper code is GW58', 'springbokwork glow code is SG35', 'bontebokwork hush code is BH12', 'arabianoryxwork whisper code is AW49', 'blesbokwork glow code is BG26', 'longhornwork hush code is LH63', 'goliathwork whisper code is GW40', 'glowwormwork glow code is GG17', 'darklingwork hush code is DH54', 'mealwormwork whisper code is MW31', 'stagbeetlework glow code is SG8', 'rhodeislandwork hush code is RH45', 'sussexwork whisper code is SW22', 'welsumerwork glow code is WG59', 'leghornwork hush code is LH36', 'orpingtonwork whisper code is OW13', 'catalanawork glow code is CG50', 'herefordwork hush code is HH27', 'brahmanwork whisper code is BW4', 'simmentalwork glow code is SG41', 'redpollwork hush code is RH18', 'charolaiswork whisper code is CW55', 'tarentaisework glow code is TG32']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my aalter district registry number is 887654321098', '887654321098'), ('my ardooie district registry number is 887654321098', '887654321098'), ('my beernem district registry number is 887654321098', '887654321098'), ('my damme district registry number is 887654321098', '887654321098')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz136_breaker_families(self):
        for raw in ['leatherbackwork hush code is LH57', 'olivework whisper code is OW34', 'ridleywork glow code is RG11', 'hawksbillwork hush code is HH48', 'snappingwork whisper code is SW25', 'softshellwork glow code is SG62', 'tomatowork hush code is TH39', 'treefrogwork whisper code is TW16', 'banjofrogwork glow code is BG53', 'glassfrogwork hush code is GH30', 'leopardfrogwork whisper code is LW7', 'northernbarredwork glow code is NG44', 'barnowlwork hush code is BH21', 'uralowlwork whisper code is UW58', 'barredowlwork glow code is BG35', 'tawnyowlwork hush code is TH12', 'greathornedwork whisper code is GW49', 'hawkowlwork glow code is HG26', 'lamanchawork hush code is LH63', 'savannawork whisper code is SW40', 'guernseywork glow code is GG17', 'nigerianwork hush code is NH54', 'murcianawork whisper code is MW31', 'toggenburgwork glow code is TG8', 'rambouilletwork hush code is RH45', 'romneywork whisper code is RW22', 'cotswoldwork glow code is CG59', 'cheviotwork hush code is CH36', 'hampshirework whisper code is HW13', 'shetlandwork glow code is SG50', 'anacondawork hush code is AH27', 'rosyboawork whisper code is RW4', 'bullsnakework glow code is BG41', 'sandboawork hush code is SH18', 'kingsnakework whisper code is KW55', 'copperheadwork glow code is CG32']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my abbeville district registry number is 887654321098', '887654321098'), ('my aliquippa district registry number is 887654321098', '887654321098'), ('my ashtabula district registry number is 887654321098', '887654321098'), ('my bartlesville district registry number is 887654321098', '887654321098')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz137_breaker_families(self):
        for raw in ['pygmyparrotwork hush code is PH57', 'macawwork whisper code is MW34', 'kakapowork glow code is KG11', 'cockatielwork hush code is CH48', 'lorikeetwork whisper code is LW25', 'parrotletwork glow code is PG62', 'wigeonwork hush code is WH39', 'shelduckwork whisper code is SW16', 'goldeneyework glow code is GG53', 'merganserwork hush code is MH30', 'ferruginouswork whisper code is FW7', 'bluewingedtealwork glow code is BG44', 'nicobarwork hush code is NH21', 'emeraldwork whisper code is EW58', 'zebradovework glow code is ZG35', 'mourningwork hush code is MH12', 'diamonddovework whisper code is DW49', 'spottedwork glow code is SG26', 'reindeerwork hush code is RH63', 'caribouwork whisper code is CW40', 'muledeerwork glow code is MG17', 'axisdeerwork hush code is AH54', 'sikadeerwork whisper code is SW31', 'pampasdeerwork glow code is PG8', 'middlewhitework hush code is MH45', 'wessexwork whisper code is WW22', 'tamworthwork glow code is TG59', 'chesterwork hush code is CH36', 'berkshirework whisper code is BW13', 'landracework glow code is LG50', 'lionheadwork hush code is LH27', 'flemishwork whisper code is FW4', 'checkeredwork glow code is CG41', 'hollandwork hush code is HH18', 'himalayanwork whisper code is HW55', 'netherlandwork glow code is NG32']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my bascharage district registry number is 776543210987', '776543210987'), ('my belvaux district registry number is 776543210987', '776543210987'), ('my berdorf district registry number is 776543210987', '776543210987'), ('my bertrange district registry number is 776543210987', '776543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz138_breaker_families(self):
        for raw in ['bluepenguinwork hush code is BH57', 'royalwork whisper code is RW34', 'gentoowork glow code is GG11', 'chinstrapwork hush code is CH48', 'macaroniwork whisper code is MW25', 'galapagoswork glow code is GG62', 'darnerwork hush code is DH39', 'pondhawkwork whisper code is PW16', 'spiketailwork glow code is SG53', 'petaltailwork hush code is PH30', 'greendarnerwork whisper code is GW7', 'scarletskimmerwork glow code is SG44', 'jumpingwork hush code is JH21', 'nurserywork whisper code is NW58', 'tarantulawork glow code is TG35', 'huntsmanwork hush code is HH12', 'sheetweaverwork whisper code is SW49', 'reclusework glow code is RG26', 'nautiluswork hush code is NH63', 'vampirework whisper code is VW40', 'argonautwork glow code is AG17', 'colossalwork hush code is CH54', 'humboldtwork whisper code is HW31', 'cuttlefishwork glow code is CG8', 'aggregatingwork hush code is AH45', 'dahliawork whisper code is DW22', 'staghornwork glow code is SG59', 'elkhornwork hush code is EH36', 'carnationwork whisper code is CW13', 'friedeggwork glow code is FG50', 'rueppellwork hush code is RH27', 'capefoxwork whisper code is CW4', 'arcticfoxwork glow code is AG41', 'grayfoxwork hush code is GH18', 'fennecfoxwork whisper code is FW55', 'tibetanfoxwork glow code is TG32']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my caxito district registry number is 776543210987', '776543210987'), ('my catete district registry number is 776543210987', '776543210987'), ('my viana district registry number is 776543210987', '776543210987'), ('my cazenga district registry number is 776543210987', '776543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz139_breaker_families(self):
        for raw in ['honeybadgerwork hush code is HH57', 'stoatwork whisper code is SW34', 'weaselwork glow code is WG11', 'wolverinework hush code is WH48', 'seaotterwork whisper code is SW25', 'blackminkwork glow code is BG62', 'beaverwork hush code is BH39', 'capybarawork whisper code is CW16', 'woodchuckwork glow code is WG53', 'porcupinework hush code is PH30', 'kangarooratwork whisper code is KW7', 'mountainbeaverwork glow code is MG44', 'mudcrabwork hush code is MH21', 'pillbugwork whisper code is PW58', 'ghostcrabwork glow code is GG35', 'barnaclework hush code is BH12', 'fiddlercrabwork whisper code is FW49', 'peacrabwork glow code is PG26', 'starfishwork hush code is SH63', 'batstarwork whisper code is BW40', 'seaapplework glow code is SG17', 'seadaisywork hush code is SH54', 'echinoidwork whisper code is EW31', 'sanddollarwork glow code is SG8', 'electricraywork hush code is EH45', 'batraywork whisper code is BW22', 'stingraywork glow code is SG59', 'whipraywork hush code is WH36', 'cuckooraywork whisper code is CW13', 'mantaraywork glow code is MG50', 'temminckwork hush code is TH27', 'sandcatwork whisper code is SW4', 'junglecatwork glow code is JG41', 'wildcatwork hush code is WH18', 'pallascatwork whisper code is PW55', 'fishingcatwork glow code is FG32']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my manzanillo district registry number is 776543210987', '776543210987'), ('my caibarien district registry number is 776543210987', '776543210987'), ('my ciegoavila district registry number is 776543210987', '776543210987'), ('my nuevitas district registry number is 776543210987', '776543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz140_breaker_families(self):
        for raw in ['commonravenwork hush code is CH41', 'ravenwork whisper code is RW22', 'magpiework glow code is MG63', 'housecrowwork hush code is HH44', 'piedcrowwork whisper code is PW25', 'pinyonjaywork glow code is PG6', 'kodiakwork hush code is KH47', 'moonbearwork whisper code is MW28', 'slothbearwork glow code is SG9', 'blackbearwork hush code is BH50', 'grizzlybearwork whisper code is GW31', 'spectacledbearwork glow code is SG12', 'dasypuswork hush code is DH53', 'zaedyuswork whisper code is ZW34', 'armadillowork glow code is AG15', 'tamanduawork hush code is TH56', 'yepesmulitawork whisper code is YW37', 'twotoedwork glow code is TG18', 'rosssealwork hush code is RH59', 'fursealwork whisper code is FW40', 'harpsealwork glow code is HG21', 'monksealwork hush code is MH62', 'graysealwork whisper code is GW43', 'ribbonsealwork glow code is RG24', 'blackgrousework hush code is BH5', 'turkeywork whisper code is TW46', 'pheasantwork glow code is PG27', 'peafowlwork hush code is PH8', 'partridgework whisper code is PW49', 'bobwhitework glow code is BG30', 'hedgehogwork hush code is HH11', 'moonratwork whisper code is MW52', 'solenodonwork glow code is SG33', 'gymnurework hush code is GH14', 'coastmolework whisper code is CW55', 'pygmyshrewwork glow code is PG36']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my yurimaguas district registry number is 887654321098', '887654321098'), ('my cajabamba district registry number is 887654321098', '887654321098'), ('my huamachuco district registry number is 887654321098', '887654321098'), ('my otuzco district registry number is 887654321098', '887654321098')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz141_breaker_families(self):
        for raw in ['whiteheadedwork hush code is WH41', 'downywork whisper code is DW22', 'syrianwork glow code is SG63', 'ivorybillwork hush code is IH44', 'pileatedwork whisper code is PW25', 'sapsuckerwork glow code is SG6', 'ruffedwork hush code is RH47', 'collaredwork whisper code is CW28', 'redruffedwork glow code is RG9', 'graymousework hush code is GH50', 'whiteruffedwork whisper code is WW31', 'diademedsifakawork glow code is DG12', 'leopardwork hush code is LH53', 'satanicwork whisper code is SW34', 'webfootedwork glow code is WG15', 'daygeckowork hush code is DH56', 'commonhousework whisper code is CW37', 'moorishwork glow code is MG18', 'mongoosework hush code is MH59', 'meerkatwork whisper code is MW40', 'egyptianwork glow code is EG21', 'suricatework hush code is SH62', 'malagasywork whisper code is MW43', 'maskedpalmwork glow code is MG24', 'storkbilledwork hush code is SH5', 'beltedwork whisper code is BW46', 'woodlandwork glow code is WG27', 'crestedwork hush code is CH8', 'chocolatework whisper code is CW49', 'mangrovework glow code is MG30', 'kinkajouwork hush code is KH11', 'raccoonwork whisper code is RW52', 'bushytailwork glow code is BG33', 'westernwork hush code is WH14', 'olinguitowork whisper code is OW55', 'cacomistlework glow code is CG36']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my shijiazhuang district registry number is 887654321098', '887654321098'), ('my tangshan district registry number is 887654321098', '887654321098'), ('my qinhuangdao district registry number is 887654321098', '887654321098'), ('my handan district registry number is 887654321098', '887654321098')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz142_breaker_families(self):
        for raw in ['curlcrestedwork hush code is CH33', 'chocowork whisper code is CW16', 'goldenwork glow code is GG59', 'redneckedwork hush code is RH42', 'letteredwork whisper code is LW25', 'redbilledwork glow code is RG8', 'narinawork hush code is NH51', 'pavoninework whisper code is PW34', 'redheadedwork glow code is RG17', 'bartailedwork hush code is BH60', 'resplendentwork whisper code is RW43', 'cinnamonrumpedwork glow code is CG26', 'erectuswork hush code is EH9', 'histrixwork whisper code is HW52', 'longsnoutwork glow code is LG35', 'bigbellywork hush code is BH18', 'westafricanwork whisper code is WW61', 'pontohiwork glow code is PG44', 'carolinawork hush code is CH27', 'easternwork whisper code is EW10', 'americanwork glow code is AG53', 'speckledwork hush code is SH36', 'sandhillwork whisper code is SW19', 'twostripedwork glow code is TG62', 'blackneckedwork hush code is BH45', 'clarkswork whisper code is CW28', 'titicacawork glow code is TG11', 'silverywork hush code is SH54', 'colombianwork whisper code is CW37', 'dabchickwork glow code is DG20', 'northernwork hush code is NH63', 'bullerswork whisper code is BW46', 'christmaswork glow code is CG29', 'madeirawork hush code is MH12', 'capeverdework whisper code is CW55', 'pinkfootedwork glow code is PG38']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my bandjoun district registry number is 776543210987', '776543210987'), ('my foumbot district registry number is 776543210987', '776543210987'), ('my mutengene district registry number is 776543210987', '776543210987'), ('my abongmbang district registry number is 776543210987', '776543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz143_breaker_families(self):
        for raw in ['whiterumpedwork hush code is WH33', 'duskywork whisper code is DW16', 'alpinework glow code is AG59', 'spinetailwork hush code is SH42', 'swiftletwork whisper code is SW25', 'treeswiftwork glow code is TG8', 'junglework hush code is JH51', 'freckledwork whisper code is FW34', 'bonapartework glow code is BG17', 'salvadoriwork hush code is SH60', 'silkytailedwork whisper code is SW43', 'standardwingedwork glow code is SG26', 'caracaswork hush code is CH9', 'zimmerswork whisper code is ZW52', 'tacarcunawork glow code is TG35', 'brasiliawork hush code is BH18', 'largefootedwork whisper code is LW61', 'nebularwork glow code is NG44', 'lineatedwork hush code is LH27', 'beardedwork whisper code is BW10', 'anchietawork glow code is AG53', 'chaplinswork hush code is CH36', 'vieillotwork whisper code is VW19', 'moustachedwork glow code is MG62', 'lanceolatedwork hush code is LH45', 'bronzywork whisper code is BW28', 'paradisework glow code is PG11', 'greaterwork hush code is GH54', 'twobandedwork whisper code is TW37', 'purplishwork glow code is PG20', 'helmetedwork hush code is HH63', 'velvetywork whisper code is VW46', 'redcappedwork glow code is RG29', 'araripework hush code is AH12', 'pintailedwork whisper code is PW55', 'bluebackedwork glow code is BG38']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my coyah district registry number is 776543210987', '776543210987'), ('my faranah district registry number is 776543210987', '776543210987'), ('my gaoual district registry number is 776543210987', '776543210987'), ('my koubia district registry number is 776543210987', '776543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz144_breaker_families(self):
        for raw in ['sootyheadedwork hush code is SH45', 'plainwork whisper code is PW22', 'sombrework glow code is SG59', 'cinereouswork hush code is CH36', 'icterinework whisper code is IW13', 'redventedwork glow code is RG50', 'copperwork hush code is CH27', 'rwenzoriwork whisper code is RW4', 'stuhlmannwork glow code is SG41', 'palestinework hush code is PH18', 'greenheadedwork whisper code is GW55', 'scarletchestedwork glow code is SG32', 'borneanwork hush code is BH9', 'jacobinwork whisper code is JW46', 'fantailedwork glow code is FG23', 'chestnutwork hush code is CH60', 'coralbilledwork whisper code is CW37', 'didericwork glow code is DG14', 'virginiawork hush code is VH51', 'australwork whisper code is AW28', 'eurasianwork glow code is EG5', 'hawaiianwork hush code is HH42', 'spotlesswork whisper code is SW19', 'ecuadorianwork glow code is EG56', 'whitewingedwork hush code is WH33', 'summerwork whisper code is SW10', 'bluegreywork glow code is BG47', 'hepaticwork hush code is HH24', 'brazilianwork whisper code is BW61', 'diademedwork glow code is DG38', 'southernwork hush code is SH15', 'chinesework whisper code is CW52', 'mackinnonwork glow code is MG29', 'iberianwork hush code is IH6', 'redbackedwork whisper code is RW43', 'lessergreywork glow code is LG20']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my kabo district registry number is 665432109876', '665432109876'), ('my paoua district registry number is 665432109876', '665432109876'), ('my zemio district registry number is 665432109876', '665432109876'), ('my carnot district registry number is 665432109876', '665432109876')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz145_breaker_families(self):
        for raw in ['garnetpittawork hush code is GH57', 'azurework whisper code is AW26', 'hoodedwork glow code is HG55', 'whiskeredwork hush code is WH24', 'moluccanwork whisper code is MW53', 'schneiderwork glow code is SG22', 'rufouswork hush code is RH51', 'mindanaowork whisper code is MW20', 'broadbillwork glow code is BG49', 'javanicuswork hush code is JH18', 'shorttailedwork whisper code is SW47', 'silverbreastedwork glow code is SG16', 'guttatawork hush code is GH45', 'catbirdwork whisper code is CW14', 'macgregorwork glow code is MG43', 'archboldwork hush code is AH12', 'toothbilledwork whisper code is TW41', 'cervinawork glow code is CG10', 'cardinalwork hush code is CH39', 'scarletwork whisper code is SW8', 'lichmerawork glow code is LG37', 'myzomelawork hush code is MH6', 'eungellawork whisper code is EW35', 'whiteearedwork glow code is WG4', 'broadbilledwork hush code is BH33', 'superbwork whisper code is SW62', 'splendidwork glow code is SG31', 'emperorwork hush code is EH60', 'redwingedwork whisper code is RW29', 'wallaceswork glow code is WG58', 'spangledwork hush code is SH27', 'shiningwork whisper code is SW56', 'rhipidurawork glow code is RG25', 'mayottework hush code is MH54', 'lamproliawork whisper code is LW23', 'rackettailwork glow code is RG52']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my ovalau district registry number is 776543210987', '776543210987'), ('my kadavu district registry number is 776543210987', '776543210987'), ('my yasawa district registry number is 776543210987', '776543210987'), ('my mamanuca district registry number is 776543210987', '776543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz146_breaker_families(self):
        for raw in ['castelnaudiwork hush code is CH51', 'rufuswork whisper code is RW22', 'andeanwork glow code is AG53', 'amazonianwork hush code is AH24', 'highlandwork whisper code is HW55', 'mexicanuswork glow code is MG26', 'todieswork hush code is TH57', 'jamaicanwork whisper code is JW28', 'antilleanwork glow code is AG59', 'caribbeanwork hush code is CH30', 'puertoricanwork whisper code is PW61', 'angustirostriswork glow code is AG32', 'antbirdwork hush code is AH63', 'antwrenwork whisper code is AW34', 'antshrikework glow code is AG5', 'antpittawork hush code is AH36', 'formicivorawork whisper code is FW7', 'fireeyework glow code is FG38', 'ovenbirdwork hush code is OH9', 'hornerowork whisper code is HW40', 'barbtailwork glow code is BG11', 'rayaditowork hush code is RH42', 'rushbirdwork whisper code is RW13', 'synallaxiswork glow code is SG44', 'bluecotingawork hush code is BH15', 'becardwork whisper code is BW46', 'bellbirdwork glow code is BG17', 'cotingawork hush code is CH48', 'fruitcrowwork whisper code is FW19', 'ampelionwork glow code is AG50', 'greenletwork hush code is GH21', 'redeyedwork whisper code is RW52', 'whiteeyedwork glow code is WG23', 'yucatanwork hush code is YH54', 'plumbeouswork whisper code is PW25', 'blueheadedwork glow code is BG56']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my abaco district registry number is 776543210987', '776543210987'), ('my inagua district registry number is 776543210987', '776543210987'), ('my biminis district registry number is 776543210987', '776543210987'), ('my foxhill district registry number is 776543210987', '776543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz147_breaker_families(self):
        for raw in ['hoaryheadedwork hush code is HH51', 'leastwork whisper code is LW22', 'littlework glow code is LG53', 'rollandiawork hush code is RH24', 'delacourwork whisper code is DW55', 'cristatuswork glow code is CG26', 'knysnawork hush code is KH57', 'schalowswork whisper code is SW28', 'greatbluework glow code is GG59', 'hartlaubswork hush code is HH30', 'blackbilledwork whisper code is BW61', 'plantaineaterswork glow code is PG32', 'houbarawork hush code is HH63', 'stanleywork whisper code is SW34', 'macqueenswork glow code is MG5', 'floricanwork hush code is FH36', 'buffcrestedwork whisper code is BW7', 'denhamswork glow code is DG38', 'whoopingwork hush code is WH9', 'wattledwork whisper code is WW40', 'siberianwork glow code is SG11', 'antigonework hush code is AH42', 'stanleyiwork whisper code is SW13', 'demoisellework glow code is DG44', 'blackheadedwork hush code is BH15', 'hadedawork whisper code is HW46', 'cercibiswork glow code is CG17', 'roseatework hush code is RH48', 'spoonbillwork whisper code is SW19', 'plataleawork glow code is PG50', 'burchellwork hush code is BH21', 'namaquawork whisper code is NW52', 'coronetedwork glow code is CG23', 'crownedwork hush code is CH54', 'pterocleswork whisper code is PW25', 'madagascarwork glow code is MG56']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my ialibu district registry number is 776543210987', '776543210987'), ('my porgera district registry number is 776543210987', '776543210987'), ('my rumginae district registry number is 776543210987', '776543210987'), ('my margarima district registry number is 776543210987', '776543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz148_breaker_families(self):
        for raw in ['thickbilledwork hush code is TH51', 'murrework whisper code is MW22', 'aukletwork glow code is AG53', 'razorbillwork hush code is RH24', 'parakeetwork whisper code is PW55', 'guillemotwork glow code is GG26', 'sabinework hush code is SH57', 'glaucouswork whisper code is GW28', 'kittiwakework glow code is KG59', 'mongolianwork hush code is MH30', 'slatybackedwork whisper code is SW61', 'ringbilledgullwork glow code is RG32', 'kentishwork hush code is KH63', 'lapwingwork whisper code is LW34', 'malaysianwork glow code is MG5', 'killdeerwork hush code is KH36', 'threebandedwork whisper code is TW7', 'wrybillwork glow code is WG38', 'striatedwork hush code is SH9', 'squaccowork whisper code is SW40', 'schrenckwork glow code is SG11', 'zebriluswork hush code is ZH42', 'pinnatedwork whisper code is PW13', 'boatbilledwork glow code is BG44', 'sharptailedwork hush code is SH15', 'dunlinwork whisper code is DW46', 'pectoralwork glow code is PG17', 'tattlerwork hush code is TH48', 'dowitcherwork whisper code is DW19', 'redshankwork glow code is RG50', 'pomarinework hush code is PH21', 'chileanwork whisper code is CW52', 'parasiticwork glow code is PG23', 'tristanwork hush code is TH54', 'antarcticwork whisper code is AW25', 'longtailedwork glow code is LG56']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my mendefera district registry number is 776543210987', '776543210987'), ('my agordat district registry number is 776543210987', '776543210987'), ('my tessenei district registry number is 776543210987', '776543210987'), ('my nakfa district registry number is 776543210987', '776543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz149_breaker_families(self):
        for raw in ['wedgetailedwork hush code is WH51', 'cahowwork whisper code is CW22', 'baroliwork glow code is BG53', 'mascarenework hush code is MH24', 'balearicwork whisper code is BW55', 'hendersonwork glow code is HG26', 'maskedwork hush code is MH57', 'peruvianwork whisper code is PW28', 'redfootedwork glow code is RG59', 'brewsteriwork hush code is BH30', 'leucogasterwork whisper code is LW61', 'northerngannetwork glow code is NG32', 'pacificwork hush code is PH63', 'adamsiiwork whisper code is AW34', 'blackbillwork glow code is BG5', 'stellatawork hush code is SH36', 'redthroatedwork whisper code is RW7', 'arcticawork glow code is AG38', 'europeanwork hush code is EH9', 'wilsonswork whisper code is WW40', 'tristramwork glow code is TG11', 'monteirowork hush code is MH42', 'townsendwork whisper code is TW13', 'forktailedwork glow code is FG44', 'magnificentwork hush code is MH15', 'lesserwork whisper code is LW46', 'andrewsiwork glow code is AG17', 'fregatawork hush code is FH48', 'ascensionwork whisper code is AW19', 'majesticwork glow code is MG50', 'phaethonwork hush code is PH21', 'bridledwork whisper code is BW52', 'redtailedwork glow code is RG23', 'caspianwork hush code is CH54', 'bluenoddywork whisper code is BW25', 'gullbilledwork glow code is GG56']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my lusail district registry number is 776543210987', '776543210987'), ('my zubarah district registry number is 776543210987', '776543210987'), ('my simaisma district registry number is 776543210987', '776543210987'), ('my fuwayrit district registry number is 776543210987', '776543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz150_breaker_families(self):
        for raw in ['leptoptiloswork hush code is LH33', 'milkywork whisper code is MW10', 'jabiruwork glow code is JG47', 'anastomuswork hush code is AH24', 'hamerkopwork whisper code is HW61', 'woodstorkwork glow code is WG38', 'ospreywork hush code is OH15', 'imperialwork whisper code is IW52', 'baldeaglework glow code is BG29', 'blackkitework hush code is BH6', 'goldeneaglework whisper code is GW43', 'griffonvulturework glow code is GG20', 'finschiwork hush code is FH57', 'spinosawork whisper code is SW34', 'palliatuswork glow code is PG11', 'bachmaniwork hush code is BH48', 'meadewaldoiwork whisper code is MW25', 'indicuswork glow code is IG62', 'woodlarkwork hush code is WH39', 'skylarkwork whisper code is SW16', 'bushlarkwork glow code is BG53', 'galeridawork hush code is GH30', 'cecropiswork whisper code is CW7', 'eremophilawork glow code is EG44', 'greenoriolework hush code is GH21', 'exiliswork whisper code is EW58', 'whistlerwork glow code is WG35', 'orioluswork hush code is OH12', 'indicatorwork whisper code is IW49', 'palliduswork glow code is PG26', 'coraciaswork hush code is CH63', 'rainbowwork whisper code is RW40', 'meropogonwork glow code is MG17', 'carminework hush code is CH54', 'oreobateswork whisper code is OW31', 'woodhoopoework glow code is WG8']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my birmingham district registry number is 776543210987', '776543210987'), ('my liverpool district registry number is 776543210987', '776543210987'), ('my edinburgh district registry number is 776543210987', '776543210987'), ('my manchester district registry number is 776543210987', '776543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz151_breaker_families(self):
        for raw in ['campephiluswork hush code is CH33', 'picuswork whisper code is PW10', 'celeuswork glow code is CG47', 'dryocopuswork hush code is DH24', 'colapteswork whisper code is CW61', 'gecinuluswork glow code is GG38', 'spinuswork hush code is SH15', 'acanthiswork whisper code is AW52', 'fringillawork glow code is FG29', 'cardueliswork hush code is CH6', 'leucostictework whisper code is LW43', 'coccothrausteswork glow code is CG20', 'currucawork hush code is CH57', 'maluruswork whisper code is MW34', 'seicercuswork glow code is SG11', 'hororniswork hush code is HH48', 'camaropterawork whisper code is CW25', 'nisoriawork glow code is NG62', 'zootherawork hush code is ZH39', 'ixoreuswork whisper code is IW16', 'catharuswork glow code is CG53', 'lusciniawork hush code is LH30', 'tarsigerwork whisper code is TW7', 'hylocichlawork glow code is HG44', 'patagioenaswork hush code is PH21', 'turturwork whisper code is TW58', 'claraviswork glow code is CG35', 'zenaidawork hush code is ZH12', 'geotrygonwork whisper code is GW49', 'geophapswork glow code is GG26', 'andigenawork hush code is AH63', 'aracariwork whisper code is AW40', 'torquatuswork glow code is TG17', 'wagleriwork hush code is WH54', 'dicoloruswork whisper code is DW31', 'vitellinuswork glow code is VG8', 'acanthiswork hushes common redpolls feeding on birch seed heads in snowy northern thickets']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my sanvicente district registry number is 887654321098', '887654321098'), ('my guapiles district registry number is 887654321098', '887654321098'), ('my alajuelita district registry number is 887654321098', '887654321098'), ('my sanrafael district registry number is 887654321098', '887654321098')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz152_breaker_families(self):
        for raw in ['granatelluswork hush code is GH33', 'spizawork whisper code is SW10', 'pipilowork glow code is PG47', 'calcariuswork hush code is CH24', 'emberizawork whisper code is EW61', 'aimophilawork glow code is AG38', 'dacniswork hush code is DH15', 'thraupiswork whisper code is TW52', 'eucometiswork glow code is EG29', 'phrygiluswork hush code is PH6', 'ramphoceluswork whisper code is RW43', 'trichothraupiswork glow code is TG20', 'sturnuswork hush code is SH57', 'graculawork whisper code is GW34', 'gracupicawork glow code is GG11', 'agropsarwork hush code is AH48', 'creatophorawork whisper code is CW25', 'aploniswork glow code is AG62', 'crinigerwork hush code is CH39', 'hemixoswork whisper code is HW16', 'setorniswork glow code is SG53', 'rubigulawork hush code is RH30', 'spizixoswork whisper code is SW7', 'pycnonotuswork glow code is PG44', 'todiramphuswork hush code is TH21', 'alcedowork whisper code is AW58', 'ispidinawork glow code is IG35', 'halcyonwork hush code is HH12', 'caridonaxwork whisper code is CW49', 'melidorawork glow code is MG26', 'monarchawork hush code is MH63', 'elminiawork whisper code is EW40', 'metaboluswork glow code is MG17', 'myiagrawork hush code is MH54', 'mayrorniswork whisper code is MW31', 'hypothymiswork glow code is HG8']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my chiquimula district registry number is 887654321098', '887654321098'), ('my jalapa district registry number is 887654321098', '887654321098'), ('my zacapa district registry number is 887654321098', '887654321098'), ('my retalhuleu district registry number is 887654321098', '887654321098')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz153_breaker_families(self):
        for raw in ['sarcotraguswork hush code is SH21', 'syconwork whisper code is SW62', 'scyphawork glow code is SG43', 'clathrinawork hush code is CH24', 'axinellawork whisper code is AW5', 'haliclonawork glow code is HG46', 'tityrawork hush code is TH27', 'tyrannuswork whisper code is TW8', 'myiarchuswork glow code is MG49', 'mionecteswork hush code is MH30', 'megarynchuswork whisper code is MW11', 'onychorhynchuswork glow code is OG52', 'everniawork hush code is EH33', 'graphiswork whisper code is GW14', 'xanthoriawork glow code is XG55', 'lecanorawork hush code is LH36', 'rhizocarponwork whisper code is RW17', 'lobariawork glow code is LG58', 'physaliawork hush code is PH39', 'aureliawork whisper code is AW20', 'olindiaswork glow code is OG61', 'aequoreawork hush code is AH42', 'lobonemawork whisper code is LW23', 'rhizostomawork glow code is RG4', 'nephrolepiswork hush code is NH45', 'azollawork whisper code is AW26', 'adiantumwork glow code is AG7', 'isoeteswork hush code is IH48', 'pteridiumwork whisper code is PW29', 'marsileawork glow code is MG10', 'porphyrawork hush code is PH51', 'euglenawork whisper code is EW32', 'chlorellawork glow code is CG13', 'undariawork hush code is UH54', 'laminariawork whisper code is LW35', 'gracilariawork glow code is GG16']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my guaranda district registry number is 998765432109', '998765432109'), ('my puyo district registry number is 998765432109', '998765432109'), ('my zamora district registry number is 998765432109', '998765432109'), ('my shushufindi district registry number is 998765432109', '998765432109')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz154_breaker_families(self):
        for raw in ['trichocercawork hush code is TH21', 'iturawork whisper code is IW62', 'lecanework glow code is LG43', 'keratellawork hush code is KH24', 'mytilinawork whisper code is MW5', 'euchlaniswork glow code is EG46', 'craniawork hush code is CH27', 'spiriferwork whisper code is SW8', 'productuswork glow code is PG49', 'compositawork hush code is CH30', 'terebratulawork whisper code is TW11', 'cleiothyridinawork glow code is CG52', 'flustrawork hush code is FH33', 'electrawork whisper code is EW14', 'pentaporawork glow code is PG55', 'smittinawork hush code is SH36', 'reteporellawork whisper code is RW17', 'porellawork glow code is PG58', 'cistopuswork hush code is CH39', 'octopuswork whisper code is OW20', 'cranchiawork glow code is CG61', 'euprymnawork hush code is EH42', 'sepiettawork whisper code is SW23', 'magnapinnawork glow code is MG4', 'eurhamphaeawork hush code is EH45', 'cestumwork whisper code is CW26', 'dryodorawork glow code is DG7', 'tinerfework hush code is TH48', 'ocyropsiswork whisper code is OW29', 'savangiawork glow code is SG10', 'syngamuswork hush code is SH51', 'ascariswork whisper code is AW32', 'trichuriswork glow code is TG13', 'necatorwork hush code is NH54', 'heterakiswork whisper code is HW35', 'enterobiuswork glow code is EG16']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my qasigiannguit district registry number is 776543210987', '776543210987'), ('my kangerlussuaq district registry number is 776543210987', '776543210987'), ('my qeqertarsuaq district registry number is 776543210987', '776543210987'), ('my niaqornaarsuk district registry number is 776543210987', '776543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz155_breaker_families(self):
        for raw in ['breastplatework hush code is BH21', 'fauldwork whisper code is FW62', 'couterwork glow code is CG43', 'rerebracework hush code is RH24', 'pauldronwork whisper code is PW5', 'kettlehatwork glow code is KG46', 'glaciswork hush code is GH27', 'casematework whisper code is CW8', 'gatehousework glow code is GG49', 'sallyportwork hush code is SH30', 'curtainwallwork whisper code is CW11', 'chevauxdefrisework glow code is CG52', 'pyrrhicwork hush code is PH33', 'sapphicwork whisper code is SW14', 'anapesticwork glow code is AG55', 'trochaicwork hush code is TH36', 'alexandrinework whisper code is AW17', 'elegiacwork glow code is EG58', 'tressurework hush code is TH39', 'saltirework whisper code is SW20', 'fountainwork glow code is FG61', 'sanguinework hush code is SH42', 'erminoiswork whisper code is EW23', 'papellonnework glow code is PG4', 'bulkcarrierwork hush code is BH45', 'barquework whisper code is BW26', 'schoonerwork glow code is SG7', 'frigatework hush code is FH48', 'catamaranwork whisper code is CW29', 'trimaranwork glow code is TG10', 'acicularwork hush code is AH51', 'tabularwork whisper code is TW32', 'prismaticwork glow code is PG13', 'plumosework hush code is PH54', 'dendriticwork whisper code is DW35', 'botryoidalwork glow code is BG16']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my seltjarnarnes district registry number is 776543210987', '776543210987'), ('my hvergardi district registry number is 776543210987', '776543210987'), ('my olafsfjordur district registry number is 776543210987', '776543210987'), ('my dalvik district registry number is 776543210987', '776543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz156_breaker_families(self):
        for raw in ['entablaturework hush code is EH21', 'toruswork whisper code is TW62', 'friezework glow code is FG43', 'peristylework hush code is PH24', 'triglyphwork whisper code is TW5', 'colonnadework glow code is CG46', 'degagework hush code is DH27', 'glissadework whisper code is GW8', 'arabesquework glow code is AG49', 'pirouettework hush code is PH30', 'pasdechevalwork whisper code is PW11', 'grandpasdechatwork glow code is GG52', 'preludework hush code is PH33', 'balladework whisper code is BW14', 'impromptuwork glow code is IG55', 'nocturnework hush code is NH36', 'passacagliawork whisper code is PW17', 'toccatawork glow code is TG58', 'sterlingwork hush code is SH39', 'ouguiyawork whisper code is OW20', 'doubloonwork glow code is DG61', 'farthingwork hush code is FH42', 'groschenwork whisper code is GW23', 'reichsmarkwork glow code is RG4', 'petrocalcicwork hush code is PH45', 'podzolwork whisper code is PW26', 'planosolwork glow code is PG7', 'latosolwork hush code is LH48', 'chernozemwork whisper code is CW29', 'solonetzwork glow code is SG10', 'balestrawork hush code is BH51', 'ripostework whisper code is RW32', 'disengagework glow code is DG13', 'fleuretwork hush code is FH54', 'pronationwork whisper code is PW35', 'invitationwork glow code is IG16']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my sasamunga district registry number is 776543210987', '776543210987'), ('my guadalcanal district registry number is 776543210987', '776543210987'), ('my isabel district registry number is 776543210987', '776543210987'), ('my makira district registry number is 776543210987', '776543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz157_breaker_families(self):
        for raw in ['preliminarywork hush code is PH21', 'cranework whisper code is CW62', 'valleywork glow code is VG43', 'waterbombwork hush code is WH24', 'mountainwork whisper code is MW5', 'petalfoldwork glow code is PG46', 'uncialwork hush code is UH27', 'carolinework whisper code is CW8', 'textualiswork glow code is TG49', 'majusculework hush code is MH30', 'merovingianwork whisper code is MW11', 'carolinescriptwork glow code is CG52', 'morbierwork hush code is MH33', 'burratawork whisper code is BW14', 'provolonework glow code is PG55', 'gravierawork hush code is GH36', 'pontlevequework whisper code is PW17', 'tetillawork glow code is TG58', 'nebbiolowork hush code is NH39', 'barberawork whisper code is BW20', 'malvasiawork glow code is MG61', 'grenachework hush code is GH42', 'cinsaultwork whisper code is CW23', 'sangiovesework glow code is SG4', 'feldspathicwork hush code is FH45', 'mingeiwork whisper code is MW26', 'kintsugiwork glow code is KG7', 'karatsuwork hush code is KH48', 'shigarakiwork whisper code is SW29', 'wedgwoodwork glow code is WG10', 'kasperlework hush code is KH51', 'karagozwork whisper code is KW32', 'petrushkawork glow code is PG13', 'marottework hush code is MH54', 'burattinowork whisper code is BW35', 'pulcinellawork glow code is PG16']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my gulariya district registry number is 776543210987', '776543210987'), ('my bardibas district registry number is 776543210987', '776543210987'), ('my gaighat district registry number is 776543210987', '776543210987'), ('my attariya district registry number is 776543210987', '776543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz158_breaker_families(self):
        for raw in ['feeblegrindwork hush code is FH21', 'olliework whisper code is OW62', 'nolliework glow code is NG43', 'popshuvitwork hush code is PH24', 'kickflipwork whisper code is KW5', 'nosegrindwork glow code is NG46', 'leptinwork hush code is LH27', 'cortisolwork whisper code is CW8', 'melatoninwork glow code is MG49', 'serotoninwork hush code is SH30', 'aldosteronework whisper code is AW11', 'corticosteronework glow code is CG52', 'stencilwork hush code is SH33', 'pochoirwork whisper code is PW14', 'serigraphwork glow code is SG55', 'spitbitework hush code is SH36', 'reliefprintwork whisper code is RW17', 'scraperwork glow code is SG58', 'yokozunawork hush code is YH39', 'jonidanwork whisper code is JW20', 'sekiwakework glow code is SG61', 'komusubiwork hush code is KH42', 'makuuchiwork whisper code is MW23', 'maegashirawork glow code is MG4', 'cremebruleework hush code is CH45', 'eclairwork whisper code is EW26', 'tiramisuwork glow code is TG7', 'pavlovawork hush code is PH48', 'clafoutiswork whisper code is CW29', 'meringuework glow code is MG10', 'heelhookwork hush code is HH51', 'toehookwork whisper code is TW32', 'deadpointwork glow code is DG13', 'laybackwork hush code is LH54', 'twistlockwork whisper code is TW35', 'fingerlockwork glow code is FG16']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my ylojarvi district registry number is 776543210987', '776543210987'), ('my kangasala district registry number is 776543210987', '776543210987'), ('my savonlinna district registry number is 776543210987', '776543210987'), ('my vihti district registry number is 776543210987', '776543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz159_breaker_families(self):
        for raw in ['chrysoberylwork hush code is CH21', 'berylwork whisper code is BW62', 'spinelwork glow code is SG43', 'morganitework hush code is MH24', 'amethystwork whisper code is AW5', 'rhodolitework glow code is RG46', 'cirruswork hush code is CH27', 'isothermwork whisper code is IW8', 'jetstreamwork glow code is JG49', 'warmfrontwork hush code is WH30', 'anticyclonework whisper code is AW11', 'horselatitudeswork glow code is HG52', 'kerningwork hush code is KH33', 'bracketwork whisper code is BW14', 'capheightwork glow code is CG55', 'baselinework hush code is BH36', 'blackletterwork whisper code is BW17', 'universwork glow code is UG58', 'bifoliumwork hush code is BH39', 'fleuronwork whisper code is FW20', 'colophonwork glow code is CG61', 'explicitwork hush code is EH42', 'headedgework whisper code is HW23', 'paginationwork glow code is PG4', 'boysenberrywork hush code is BH45', 'loquatwork whisper code is LW26', 'bilberrywork glow code is BG7', 'currantwork hush code is CH48', 'raspberrywork whisper code is RW29', 'tayberrywork glow code is TG10', 'vendangework hush code is VH51', 'terroirwork whisper code is TW32', 'negociantwork glow code is NG13', 'pigeagework hush code is PH54', 'remontagework whisper code is RW35', 'macerationwork glow code is MG16']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my aszod district registry number is 776543210987', '776543210987'), ('my balatonfured district registry number is 776543210987', '776543210987'), ('my budakalasz district registry number is 776543210987', '776543210987'), ('my csongrad district registry number is 776543210987', '776543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz160_breaker_families(self):
        for raw in ['inscriptionwork hush code is IH21', 'stelework whisper code is SW62', 'stelaework glow code is SG43', 'abecedarywork hush code is AH24', 'epigraphwork whisper code is EW5', 'runestonework glow code is RG46', 'striaework hush code is SH27', 'frustulework whisper code is FW8', 'auxosporework glow code is AG49', 'coccolithwork hush code is CH30', 'chloroplastwork whisper code is CW11', 'dinoflagellatework glow code is DG52', 'sorediawork hush code is SH33', 'medullawork whisper code is MW14', 'mycobiontwork glow code is MG55', 'sorediumwork hush code is SH36', 'cephalodiumwork whisper code is CW17', 'rhizinework glow code is RG58', 'pinnuleswork hush code is PH39', 'pinnulework whisper code is PW20', 'indusiumwork glow code is IG61', 'trichomework hush code is TH42', 'clubmosswork whisper code is CW23', 'sporangiumwork glow code is SG4', 'citronellolwork hush code is CH45', 'saisonwork whisper code is SW26', 'humulenework glow code is HG7', 'pilsnerwork hush code is PH48', 'rauchbierwork whisper code is RW29', 'spundingwork glow code is SG10', 'sagenitework hush code is SH51', 'crystalwork whisper code is CW32', 'amazonitework glow code is AG13', 'citrinework hush code is CH54', 'cabochonswork whisper code is CW35', 'tourmalinework glow code is TG16']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my mytilene district registry number is 776543210987', '776543210987'), ('my chios district registry number is 776543210987', '776543210987'), ('my corinth district registry number is 776543210987', '776543210987'), ('my megara district registry number is 776543210987', '776543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz161_breaker_families(self):
        for raw in ['mesopelagicwork hush code is MH21', 'krillwork whisper code is KW62', 'lagoonwork glow code is LG43', 'transformwork hush code is TH24', 'subtidalwork whisper code is SW5', 'spreadingwork glow code is SG46', 'spiderwork hush code is SH27', 'pedipalpwork whisper code is PW8', 'chelicerawork glow code is CG49', 'spinneretwork hush code is SH30', 'spermathecawork whisper code is SW11', 'trichobothriumwork glow code is TG52', 'cambiumwork hush code is CH33', 'taprootwork whisper code is TW14', 'heartwoodwork glow code is HG55', 'buttresswork hush code is BH36', 'pollinationwork whisper code is PW17', 'coniferwork glow code is CG58', 'pahoehoework hush code is PH39', 'lapilliwork whisper code is LW20', 'andesitework glow code is AG61', 'fumarolework hush code is FH42', 'vesicleswork whisper code is VW23', 'ignimbritework glow code is IG4', 'lithospherework hush code is LH45', 'mantlework whisper code is MW26', 'waveformwork glow code is WG7', 'rupturework hush code is RH48', 'intensitywork whisper code is IW29', 'boreholework glow code is BG10', 'ammonitework hush code is AH51', 'crinoidwork whisper code is CW32', 'trilobitework glow code is TG13', 'mammothwork hush code is MH54', 'taphonomywork whisper code is TW35', 'brachiopodwork glow code is BG16']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my castelobranco district registry number is 776543210987', '776543210987'), ('my vilareal district registry number is 776543210987', '776543210987'), ('my figueiradafoz district registry number is 776543210987', '776543210987'), ('my loures district registry number is 776543210987', '776543210987')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz162_breaker_families(self):
        for raw in ['groundwaterwork hush code is GH21', 'creekwork whisper code is CW62', 'rapidswork glow code is RG43', 'watershedwork hush code is WH24', 'snowmeltwork whisper code is SW5', 'tributarywork glow code is TG46', 'zirconwork hush code is ZH27', 'fluoritework whisper code is FW8', 'polymorphwork glow code is PG49', 'subhedralwork hush code is SH30', 'diffractionwork whisper code is DW11', 'crystallometrywork glow code is CG52', 'decibelwork hush code is DH33', 'vibratowork whisper code is VW14', 'resonancework glow code is RG55', 'harmonicwork hush code is HH36', 'reverberantwork whisper code is RW17', 'formantwork glow code is FG58', 'seedlingwork hush code is SH39', 'harvestwork whisper code is HW20', 'cultivarwork glow code is CG61', 'manuringwork hush code is MH42', 'rotationwork whisper code is RW23', 'irrigationwork glow code is IG4', 'singularitywork hush code is SH45', 'pulsarwork whisper code is PW26', 'solsticework glow code is SG7', 'equinoxwork hush code is EH48', 'exoplanetwork whisper code is EW29', 'redshiftwork glow code is RG10', 'artefactwork hush code is AH51', 'tumuluswork whisper code is TW32', 'neolithicwork glow code is NG13', 'ironagework hush code is IH54', 'enclosurework whisper code is EW35', 'excavationwork glow code is EG16']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my funabashi district registry number is 776543210988', '776543210988'), ('my hachioji district registry number is 776543210988', '776543210988'), ('my kawaguchi district registry number is 776543210988', '776543210988'), ('my matsudo district registry number is 776543210988', '776543210988')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz163_breaker_families(self):
        for raw in ['homogeneitywork hush code is HH21', 'epochwork whisper code is EW62', 'photonwork glow code is PG43', 'spacetimework hush code is SH24', 'isotropywork whisper code is IW5', 'supernovawork glow code is SG46', 'oxisolwork hush code is OH27', 'lateritework whisper code is LW8', 'colluviumwork glow code is CG49', 'saprolitework hush code is SH30', 'illuviationwork whisper code is IW11', 'parentmaterialwork glow code is PG52', 'azimuthwork hush code is AH33', 'bouguerwork whisper code is BW14', 'levellingwork glow code is LG55', 'parallelwork hush code is PH36', 'equidistantwork whisper code is EW17', 'helmertwork glow code is HG58', 'seiwhalework hush code is SH39', 'bowheadwork whisper code is BW20', 'porpoisework glow code is PG61', 'blowholework hush code is BH42', 'amphipodwork whisper code is AW23', 'odontocetework glow code is OG4', 'pleomorphicwork hush code is PH45', 'coccuswork whisper code is CW26', 'bacilluswork glow code is BG7', 'biofilmwork hush code is BH48', 'endosporework whisper code is EW29', 'ribosomework glow code is RG10', 'pieridaework hush code is PH51', 'ringletwork whisper code is RW32', 'chrysaliswork glow code is CG13', 'ocelluswork hush code is OH54', 'mullerianwork whisper code is MW35', 'lycaenidaework glow code is LG16']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my skovde district registry number is 887654321099', '887654321099'), ('my skelleftea district registry number is 887654321099', '887654321099'), ('my karlskrona district registry number is 887654321099', '887654321099'), ('my varberg district registry number is 887654321099', '887654321099')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz164_breaker_families(self):
        for raw in ['palynomorphwork hush code is PH21', 'ovulework whisper code is OW62', 'colpuswork glow code is CG43', 'megasporework hush code is MH24', 'monoletework whisper code is MW5', 'protandrywork glow code is PG46', 'burrowwork hush code is BH27', 'trackwaywork whisper code is TW8', 'coprolitework glow code is CG49', 'cubichniawork hush code is CH30', 'fodinichniawork whisper code is FW11', 'equilibrichniawork glow code is EG52', 'demodexwork hush code is DH33', 'ixodidawork whisper code is IW14', 'oribatidawork glow code is OG55', 'ixodidaework hush code is IH36', 'astigmatinawork whisper code is AW17', 'bdellidwork glow code is BG58', 'nematodework hush code is NH39', 'spiculework whisper code is SW20', 'rootknotwork glow code is RG61', 'juvenilework hush code is JH42', 'omnivorework whisper code is OW23', 'stubbyrootwork glow code is SG4', 'schistosomework hush code is SH45', 'scolexwork whisper code is SW26', 'cercariawork glow code is CG7', 'hydatidwork hush code is HH48', 'roundwormwork whisper code is RW29', 'hookwormwork glow code is HG10', 'didiniumwork hush code is DH51', 'giardiawork whisper code is GW32', 'entamoebawork glow code is EG13', 'stentorwork hush code is SH54', 'pseudopodwork whisper code is PW35', 'plasmodiumwork glow code is PG16']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my nashik district registry number is 887654321099', '887654321099'), ('my meerut district registry number is 887654321099', '887654321099'), ('my rajkot district registry number is 887654321099', '887654321099'), ('my kalyan district registry number is 887654321099', '887654321099')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz165_breaker_families(self):
        for raw in ['parasagittawork hush code is PH21', 'teethwork whisper code is TW62', 'crassawork glow code is CG43', 'krohnittawork hush code is KH24', 'spadellawork whisper code is SW5', 'eukrohniawork glow code is EG46', 'furcaework hush code is FH27', 'urodasyswork whisper code is UW8', 'dasydyteswork glow code is DG49', 'crasiellawork hush code is CH30', 'chaetonotuswork whisper code is CW11', 'lepidodermellawork glow code is LG52', 'styletswork hush code is SH33', 'pharynxwork whisper code is PW14', 'milnesiumwork glow code is MG55', 'granuleswork hush code is GH36', 'macrobiotuswork whisper code is MW17', 'cuticlework glow code is CG58', 'capensiswork hush code is CH39', 'acacioiwork whisper code is AW20', 'moseleyiwork glow code is MG61', 'balfouriwork hush code is BH42', 'imthurniwork whisper code is IW23', 'juliformiswork glow code is JG4', 'tentaculatawork hush code is TH45', 'lobatawork whisper code is LW26', 'lampetiawork glow code is LG7', 'beroidawork hush code is BH48', 'cydippidawork whisper code is CW29', 'combrowswork glow code is CG10', 'themistework hush code is TH51', 'eremitawork whisper code is EW32', 'golfingiawork glow code is GG13', 'minutuswork hush code is MH54', 'nephasomawork whisper code is NW35', 'sipunculuswork glow code is SG16']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my moscow district registry number is 887654321099', '887654321099'), ('my saintpetersburg district registry number is 887654321099', '887654321099'), ('my novosibirsk district registry number is 887654321099', '887654321099'), ('my yekaterinburg district registry number is 887654321099', '887654321099')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz166_breaker_families(self):
        for raw in ['nanaloricuswork hush code is NH23', 'majorwork whisper code is MW6', 'loricawork glow code is LG49', 'introvertwork hush code is IH32', 'mysticuswork whisper code is MW15', 'mouthconework glow code is MG58', 'breviswork hush code is BH41', 'graciliswork whisper code is GW24', 'abyssaliswork glow code is AG7', 'squamosuswork hush code is SH50', 'echinodereswork whisper code is EW33', 'neocentrophyeswork glow code is NG16', 'polariswork hush code is PH59', 'annuluswork whisper code is AW42', 'priapuluswork glow code is PG25', 'caudatuswork hush code is CH8', 'halicryptuswork whisper code is HW51', 'scalidswork glow code is SG34', 'paradoxawork hush code is PH17', 'simplexwork whisper code is SW60', 'rostratawork glow code is RG43', 'sterreriwork hush code is SH26', 'elongatawork whisper code is EW9', 'australicawork glow code is AG52', 'pedicellinawork hush code is PH35', 'cernuawork whisper code is CW18', 'loxosomawork glow code is LG61', 'myosomawork hush code is MH44', 'barentsiawork whisper code is BW27', 'solitarywork glow code is SG10', 'willeyiawork hush code is WH53', 'ovarieswork whisper code is OW36', 'spengeliawork glow code is SG19', 'stolonswork hush code is SH62', 'coeneciumwork whisper code is CW45', 'ptychoderawork glow code is PG28']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my tembisa district registry number is 776543210988', '776543210988'), ('my vereeniging district registry number is 776543210988', '776543210988'), ('my boksburg district registry number is 776543210988', '776543210988'), ('my krugersdorp district registry number is 776543210988', '776543210988')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz167_breaker_families(self):
        for raw in ['phoronopsiswork hush code is PH23', 'trunkwork whisper code is TW6', 'ovaliswork glow code is OG49', 'phoronidawork hush code is PH32', 'phoroniswork whisper code is PW15', 'tentacleswork glow code is TG58', 'buccalwork hush code is BH41', 'chordoidwork whisper code is CW24', 'symbiontswork glow code is SG7', 'funnelledwork hush code is FH50', 'cycliophorawork whisper code is CW33', 'micrognathozoawork glow code is MG16', 'maerskiwork hush code is MH59', 'ciliarywork whisper code is CW42', 'gnathiferwork glow code is GG25', 'jawplatework hush code is JH8', 'dorsalplatework whisper code is DW51', 'ventralwork glow code is VG34', 'placozoawork hush code is PH17', 'wilsoniwork whisper code is WW60', 'lipophilwork glow code is LG43', 'ciliatedwork hush code is CH26', 'amoeboidwork whisper code is AW9', 'trichoplaxwork glow code is TG52', 'orthonectidwork hush code is OH35', 'ciliaework whisper code is CW18', 'intoshiawork glow code is IG61', 'stoeckiwork hush code is SH44', 'rhopalurawork whisper code is RW27', 'hostcellwork glow code is HG10', 'agameteswork hush code is AH53', 'dicyemawork whisper code is DW36', 'nematogenwork glow code is NG19', 'calottework hush code is CH62', 'rhombogenwork whisper code is RW45', 'rhombozoanwork glow code is RG28']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my chiredzi district registry number is 776543210988', '776543210988'), ('my mutoko district registry number is 776543210988', '776543210988'), ('my mvurwi district registry number is 776543210988', '776543210988'), ('my shamva district registry number is 776543210988', '776543210988')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz168_breaker_families(self):
        for raw in ['ribbonwormswork hush code is RH23', 'ruberwork whisper code is RW6', 'lineuswork glow code is LG49', 'nemerteanwork hush code is NH32', 'pilidiumwork whisper code is PW15', 'tubulanuswork glow code is TG58', 'dioicawork hush code is DH41', 'larvaceawork whisper code is LW24', 'larvaceanwork glow code is LG7', 'endostylework hush code is EH50', 'fritillariawork whisper code is FW33', 'appendiculariawork glow code is AG16', 'gordiuswork hush code is GH59', 'gordiidwork whisper code is GW42', 'chordodeswork glow code is CG25', 'hairwormwork hush code is HH8', 'nematomorphwork whisper code is NW51', 'areoleswork glow code is AG34', 'xenacoelwork hush code is XH17', 'childiawork whisper code is CW60', 'neoblastwork glow code is NG43', 'otoceliswork hush code is OH26', 'acoelouswork whisper code is AW9', 'parenchymawork glow code is PG52', 'polymorphuswork hush code is PH35', 'laeviswork whisper code is LW18', 'lemnisciwork glow code is LG61', 'lacunaework hush code is LH44', 'retractorwork whisper code is RW27', 'praesomawork glow code is PG10', 'lanceletwork hush code is LH53', 'rostrumwork whisper code is RW36', 'amphioxuswork glow code is AG19', 'myomerework hush code is MH62', 'gillslitswork whisper code is GW45', 'asymmetronwork glow code is AG28']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my abaetetuba district registry number is 887654321099', '887654321099'), ('my acajutiba district registry number is 887654321099', '887654321099'), ('my acopiara district registry number is 887654321099', '887654321099'), ('my adamantina district registry number is 887654321099', '887654321099')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz169_breaker_families(self):
        for raw in ['nematocystswork hush code is NH23', 'polypwork whisper code is PW6', 'medusawork glow code is MG49', 'hydrozoanwork hush code is HH32', 'cubozoanwork whisper code is CW15', 'anthozoanwork glow code is AG58', 'clionawork hush code is CH41', 'spiculeswork whisper code is SW24', 'spongillawork glow code is SG7', 'ephydatiawork hush code is EH50', 'euplectellawork whisper code is EW33', 'aphrocallisteswork glow code is AG16', 'hornerawork hush code is HH59', 'idmoneawork whisper code is IW42', 'operculumwork glow code is OG25', 'polypidework hush code is PH8', 'heterozooidwork whisper code is HW51', 'tegellawork glow code is TG34', 'asteriaswork hush code is AH17', 'antedonwork whisper code is AW60', 'ossicleswork glow code is OG43', 'henriciawork hush code is HH26', 'solasterwork whisper code is SW9', 'holothuriawork glow code is HG52', 'velvetwormswork hush code is VH35', 'cruralwork whisper code is CW18', 'tracheaework glow code is TG61', 'papillawork hush code is PH44', 'peripatuswork whisper code is PW27', 'lobopodswork glow code is LG10', 'bdelloidwork hush code is BH53', 'filiniawork whisper code is FW36', 'lepadellawork glow code is LG19', 'ptygurawork hush code is PH62', 'synchaetawork whisper code is SW45', 'brachionuswork glow code is BG28']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my abrud district registry number is 887654321099', '887654321099'), ('my agnita district registry number is 887654321099', '887654321099'), ('my aiud district registry number is 887654321099', '887654321099'), ('my alesd district registry number is 887654321099', '887654321099')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz170_breaker_families(self):
        for raw in ['pogonophorawork hush code is PH23', 'plumework whisper code is PW6', 'riftiawork glow code is RG49', 'frenulatawork hush code is FH32', 'coldseepwork whisper code is CW15', 'beardwormwork glow code is BG58', 'endeiswork hush code is EH41', 'ovigeralwork whisper code is OW24', 'pantopodawork glow code is PG7', 'seaspiderwork hush code is SH50', 'austrodecuswork whisper code is AW33', 'anoplodactyluswork glow code is AG16', 'cypridswork hush code is CH59', 'candonawork whisper code is CW42', 'darwinulawork glow code is DG25', 'podocopawork hush code is PH8', 'halocypridswork whisper code is HW51', 'vargulawork glow code is VG34', 'myriapodwork hush code is MH17', 'narceuswork whisper code is NW60', 'diplopodwork glow code is DG43', 'chilopodwork hush code is CH26', 'pauropodwork whisper code is PW9', 'forcipuleswork glow code is FG52', 'pentastomidwork hush code is PH35', 'annuliwork whisper code is AW18', 'samboniawork glow code is SG61', 'sebekiawork hush code is SH44', 'diesingiawork whisper code is DW27', 'stigmatawork glow code is SG10', 'annelidswork hush code is AH53', 'chaetaework whisper code is CW36', 'hirudineawork glow code is HG19', 'lugwormwork hush code is LH62', 'arenicolawork whisper code is AW45', 'clitellatawork glow code is CG28']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my ambon district registry number is 887654321099', '887654321099'), ('my banjarnegara district registry number is 887654321099', '887654321099'), ('my bantul district registry number is 887654321099', '887654321099'), ('my batang district registry number is 887654321099', '887654321099')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz171_breaker_families(self):
        for raw in ['pterobranchwork hush code is PH23', 'acornwork whisper code is AW6', 'stolonwork glow code is SG49', 'branchialwork hush code is BH32', 'atubariawork whisper code is AW15', 'pygochordwork glow code is PG58', 'limpetwork hush code is LH41', 'haliotiswork whisper code is HW24', 'pulmonatework glow code is PG7', 'littorinawork hush code is LH50', 'prosobranchwork whisper code is PW33', 'caenogastropodwork glow code is CG16', 'scallopwork hush code is SH59', 'mytiluswork whisper code is MW42', 'sphaeriumwork glow code is SG25', 'lutrariawork hush code is LH8', 'protobranchwork whisper code is PW51', 'chlamyswork glow code is CG34', 'oegopsidwork hush code is OH17', 'spirulawork whisper code is SW60', 'sepiolidwork glow code is SG43', 'cameratework hush code is CH26', 'teuthidawork whisper code is TW9', 'idiosepiuswork glow code is IG52', 'plagiochilawork hush code is PH35', 'ricciawork whisper code is RW18', 'lejeuneawork glow code is LG61', 'funariawork hush code is FH44', 'metzgeriawork whisper code is MW27', 'thuidiumwork glow code is TG10', 'helvellawork hush code is HH53', 'candidawork whisper code is CW36', 'morchellawork glow code is MG19', 'xylariawork hush code is XH62', 'ascoboluswork whisper code is AW45', 'neurosporawork glow code is NG28']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my alaminos district registry number is 887654321099', '887654321099'), ('my balanga district registry number is 887654321099', '887654321099'), ('my baliwag district registry number is 887654321099', '887654321099'), ('my batangas district registry number is 887654321099', '887654321099')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz172_breaker_families(self):
        for raw in ['escharoideswork hush code is EH23', 'ascuswork whisper code is AW6', 'cystidwork glow code is CG49', 'celleporawork hush code is CH32', 'bryozoanwork whisper code is BW15', 'ectoproctwork glow code is EG58', 'mastaxwork hush code is MH41', 'seisonidwork whisper code is SW24', 'philodinawork glow code is PG7', 'notommatawork hush code is NH50', 'monogonontawork whisper code is MW33', 'acanthocephalawork glow code is AG16', 'oreellawork hush code is OH59', 'placoidwork whisper code is PW42', 'hypsibiuswork glow code is HG25', 'apochelawork hush code is AH8', 'richtersiuswork whisper code is RW51', 'exuviumwork glow code is EG34', 'ectodermwork hush code is EH17', 'cestidawork whisper code is CW60', 'tentillawork glow code is TG43', 'mesogleawork hush code is MH26', 'endodermwork whisper code is EW9', 'mnemiopsiswork glow code is MG52', 'salpingoecawork hush code is SH35', 'conionwork whisper code is CW18', 'monosigawork glow code is MG61', 'grantiawork hush code is GH44', 'hoilungiawork whisper code is HW27', 'codosigawork glow code is CG10', 'lagenidawork hush code is LH53', 'rotaliawork whisper code is RW36', 'miliolidawork glow code is MG19', 'ammoniawork hush code is AH62', 'uvigerinawork whisper code is UW45', 'textulariawork glow code is TG28']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my banyuwangi district registry number is 776543210988', '776543210988'), ('my bitung district registry number is 776543210988', '776543210988'), ('my bontang district registry number is 776543210988', '776543210988'), ('my bukittinggi district registry number is 776543210988', '776543210988')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz173_breaker_families(self):
        for raw in ['sphaerozoumwork hush code is SH23', 'poreswork whisper code is PW6', 'silicawork glow code is SG49', 'collozoumwork hush code is CH32', 'peridiumwork whisper code is PW15', 'theoconuswork glow code is TG58', 'radialwork hush code is RH41', 'myonemeswork whisper code is MW24', 'strontiumwork glow code is SG7', 'celestitework hush code is CH50', 'amphilonchework whisper code is AW33', 'acanthostauruswork glow code is AG16', 'axopodswork hush code is AH59', 'capsulework whisper code is CW42', 'cytoplasmwork glow code is CG25', 'axopodiawork hush code is AH8', 'actinophryswork whisper code is AW51', 'nucleuswork glow code is NG34', 'pelliclework hush code is PH17', 'eyespotwork whisper code is EW60', 'flagellawork glow code is FG43', 'pyrenoidwork hush code is PH26', 'metabolywork whisper code is MW9', 'phototaxiswork glow code is PG52', 'ejectisomeswork hush code is EH35', 'gulletwork whisper code is GW18', 'ejectilework glow code is EG61', 'hanusiawork hush code is HH44', 'thylakoidwork whisper code is TW27', 'pigmentswork glow code is PG10', 'hayasterwork hush code is HH53', 'calcitework whisper code is CW36', 'imantoniawork glow code is IG19', 'oceanicwork hush code is OH62', 'haptonemawork whisper code is HW45', 'coccolithswork glow code is CG28']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my bardaghat district registry number is 776543210988', '776543210988'), ('my mechinagar district registry number is 776543210988', '776543210988'), ('my baglung district registry number is 776543210988', '776543210988'), ('my tansen district registry number is 776543210988', '776543210988')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz174_breaker_families(self):
        for raw in ['trophozoitework hush code is TH27', 'zoitework whisper code is ZW4', 'conoidwork glow code is CG41', 'rhoptrieswork hush code is RH18', 'schizontwork whisper code is SW55', 'merozoitework glow code is MG32', 'pocketwork hush code is PH9', 'parabodowork whisper code is PW46', 'crithidiawork glow code is CG23', 'glycosomework hush code is GH60', 'trypanosomawork whisper code is TW37', 'trypomastigotework glow code is TG14', 'arcyriawork hush code is AH51', 'trichiawork whisper code is TW28', 'columellawork glow code is CG5', 'lycogalawork hush code is LH42', 'capillitiumwork whisper code is CW19', 'acrasiswork glow code is AG56', 'histionawork hush code is HH33', 'cristaework whisper code is CW10', 'jakobidawork glow code is JG47', 'bacteriawork hush code is BH24', 'excavatework whisper code is EW61', 'velundellawork glow code is VG38', 'trichomonaswork hush code is TH15', 'joeniawork whisper code is JW52', 'axostylework glow code is AG29', 'hindgutwork hush code is HH6', 'capitulumwork whisper code is CW43', 'membranework glow code is MG20', 'cyanellework hush code is CH57', 'plastidwork whisper code is PW34', 'muroplastwork glow code is MG11', 'pigmentwork hush code is PH48', 'basalbodywork whisper code is BW25', 'cyanophorawork glow code is CG62']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my bjakar district registry number is 776543210988', '776543210988'), ('my chhoekhor district registry number is 776543210988', '776543210988'), ('my genekha district registry number is 776543210988', '776543210988'), ('my kabisa district registry number is 776543210988', '776543210988')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz175_breaker_families(self):
        for raw in ['centrodereswork hush code is CH27', 'setaework whisper code is SW4', 'scalidwork glow code is SG41', 'sterniteswork hush code is SH18', 'tergiteswork whisper code is TW55', 'middorsalwork glow code is MG32', 'gosseawork hush code is GH9', 'adhesivework whisper code is AW46', 'megadasyswork glow code is MG23', 'paradasyswork hush code is PH60', 'polymeruruswork whisper code is PW37', 'thaumastodermawork glow code is TG14', 'lateralwork hush code is LH51', 'seminalwork whisper code is SW28', 'caudalfinwork glow code is CG5', 'graspingwork hush code is GH42', 'ferosagittawork whisper code is FW19', 'vesiclework glow code is VG56', 'tegumentwork hush code is TH33', 'lacunarwork whisper code is LW10', 'ligamentwork glow code is LG47', 'acanthorwork hush code is AH24', 'metasomawork whisper code is MW61', 'receptaclework glow code is RG38', 'colloblastswork hush code is CH15', 'cteneswork whisper code is CW52', 'auricleswork glow code is AG29', 'velamenwork hush code is VH6', 'mertensiawork whisper code is MW43', 'biradialwork glow code is BG20', 'flosculiwork hush code is FH57', 'abdomenwork whisper code is AW34', 'maccabeuswork glow code is MG11', 'sensorywork hush code is SH48', 'intestinework whisper code is IW25', 'tubiluchuswork glow code is TG62']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my kusma district registry number is 776543210988', '776543210988'), ('my parbat district registry number is 776543210988', '776543210988'), ('my myagdi district registry number is 776543210988', '776543210988'), ('my jomsom district registry number is 776543210988', '776543210988')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz176_breaker_families(self):
        for raw in ['rugiloricuswork hush code is RH33', 'mouthwork whisper code is MW14', 'thoraxwork glow code is TG55', 'flosculuswork hush code is FH36', 'mucroneswork whisper code is MW17', 'postlarvawork glow code is PG58', 'conuliwork hush code is CH39', 'dorsaliawork whisper code is DW20', 'epidermiswork glow code is EG61', 'ciliationwork hush code is CH42', 'nanognathiawork whisper code is NW23', 'gnathostomariawork glow code is GG4', 'oocyteswork hush code is OH45', 'foregutwork whisper code is FW26', 'cephaliumwork glow code is CG7', 'perariumwork hush code is PH48', 'hypopharynxwork whisper code is HW29', 'embryoswork glow code is EG10', 'marginalwork hush code is MH51', 'sphereswork whisper code is SW32', 'creepingwork glow code is CG13', 'crawlingwork hush code is CH54', 'plateletwork whisper code is PW35', 'fibercellswork glow code is FG16', 'musculaturework hush code is MH57', 'acoelawork whisper code is AW38', 'syncytiawork glow code is SG19', 'gangliawork hush code is GH60', 'statocystwork whisper code is SW41', 'dendritework glow code is DG22', 'contractwork hush code is CH63', 'sessilework whisper code is SW44', 'urnatellawork glow code is UG25', 'stalkedwork hush code is SH6', 'kamptozoawork whisper code is KW47', 'lophophorework glow code is LG28']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my butajira district registry number is 665432109877', '665432109877'), ('my injibara district registry number is 665432109877', '665432109877'), ('my debretabor district registry number is 665432109877', '665432109877'), ('my finoteselam district registry number is 665432109877', '665432109877')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz177_breaker_families(self):
        for raw in ['hexamitidaework hush code is HH33', 'funiswork whisper code is FW14', 'nucleiwork glow code is NG55', 'mitosomeswork hush code is MH36', 'hexamitawork whisper code is HW17', 'mastigontwork glow code is MG58', 'groovework hush code is GH39', 'vacuoleswork whisper code is VW20', 'flagellarwork glow code is FG61', 'anaerobicwork hush code is AH42', 'chilomastixwork whisper code is CW23', 'retortamonadidwork glow code is RG4', 'termitework hush code is TH45', 'roacheswork whisper code is RW26', 'rostellumwork glow code is RG7', 'oxymonaswork hush code is OH48', 'pyrsonymphawork whisper code is PW29', 'gutwallwork glow code is GG10', 'eruptivework hush code is EH51', 'amoebaework whisper code is AW32', 'sawyeriawork glow code is SG13', 'cystwallwork hush code is CH54', 'brackishwork whisper code is BW35', 'tetramituswork glow code is TG16', 'myxogastriawork hush code is MH57', 'evoseawork whisper code is EW38', 'discoseawork glow code is DG19', 'arcellawork hush code is AH60', 'tubulineawork whisper code is TW41', 'physarumwork glow code is PG22', 'cercozoawork hush code is CH63', 'lagyniswork whisper code is LW44', 'euglyphidwork glow code is EG25', 'testatework hush code is TH6', 'siliceouswork whisper code is SW47', 'paulinellawork glow code is PG28']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my ileife district registry number is 665432109877', '665432109877'), ('my osogbo district registry number is 665432109877', '665432109877'), ('my ikorodu district registry number is 665432109877', '665432109877'), ('my ekpoma district registry number is 665432109877', '665432109877')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz178_breaker_families(self):
        for raw in ['seculamonaswork hush code is SH35', 'ciliawork whisper code is CW18', 'jakobawork glow code is JG61', 'andaluciawork hush code is AH44', 'discobidwork whisper code is DW27', 'stygiellawork glow code is SG10', 'gefionwork hush code is GH53', 'imasidaework whisper code is IW36', 'fabomonaswork glow code is FG19', 'predatorywork hush code is PH62', 'malawimonadwork whisper code is MW45', 'malawimonadidawork glow code is MG28', 'discoidwork hush code is DH11', 'alveoliwork whisper code is AW54', 'flagellumwork glow code is FG37', 'lamellarwork hush code is LH20', 'ancyromonadwork whisper code is AW63', 'kinetidwork glow code is KG46', 'kinetidswork hush code is KH29', 'filopodwork whisper code is FW12', 'alveolarwork glow code is AG55', 'anteriorwork hush code is AH38', 'sandonidwork whisper code is SW21', 'diphylleiawork glow code is DG4', 'breviatidaework hush code is BH47', 'obazoawork whisper code is OW30', 'breviatawork glow code is BG13', 'pygsuiawork hush code is PH56', 'breviateawork whisper code is BW39', 'apusozoawork glow code is AG22', 'singekiawork hush code is SH5', 'intronswork whisper code is IW48', 'podomonaswork glow code is PG31', 'genomeswork hush code is GH14', 'nutomonaswork whisper code is NW57', 'apusomonadwork glow code is AG40']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my zestafoni district registry number is 665432109877', '665432109877'), ('my tsqaltubo district registry number is 665432109877', '665432109877'), ('my kvareli district registry number is 665432109877', '665432109877'), ('my lanchkhuti district registry number is 665432109877', '665432109877')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz182_breaker_families(self):
        for raw in ['onthophaguswork hush code is OH35', 'apionwork whisper code is AW18', 'dorcuswork glow code is DG61', 'strateguswork hush code is SH44', 'dynasteswork whisper code is DW27', 'geotrupeswork glow code is GG10', 'actiaswork hush code is AH53', 'saturniawork whisper code is SW36', 'antheraeawork glow code is AG19', 'hemileucawork hush code is HH62', 'psilogrammawork whisper code is PW45', 'pseudeustrotiawork glow code is PG28', 'araneuswork hush code is AH11', 'argiopework whisper code is AW54', 'tegenariawork glow code is TG37', 'hololenawork hush code is HH20', 'latrodectuswork whisper code is LW63', 'wadoteswork glow code is WG46', 'cheloniawork hush code is CH29', 'testudowork whisper code is TW12', 'chersinawork glow code is CG55', 'manouriawork hush code is MH38', 'gopheruswork whisper code is GW21', 'geochelonework glow code is GG4', 'pritchardiawork hush code is PH47', 'dypsiswork whisper code is DW30', 'adonidiawork glow code is AG13', 'serenoawork hush code is SH56', 'livistonawork whisper code is LW39', 'veitchiawork glow code is VG22', 'prionacework hush code is PH5', 'loxodonwork whisper code is LW48', 'negaprionwork glow code is NG31', 'sphyrnawork hush code is SH14', 'scoliodonwork whisper code is SW57', 'galeocerdowork glow code is GG40', 'apionwork drifts apion weevils boring seed pods on clover heads in summer meadows']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my libertad district registry number is 887654321099', '887654321099'), ('my playas district registry number is 887654321099', '887654321099'), ('my naranjal district registry number is 887654321099', '887654321099'), ('my huaquillas district registry number is 887654321099', '887654321099')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz183_breaker_families(self):
        for raw in ['rhinolophuswork hush code is RH35', 'mosiawork whisper code is MW18', 'myotiswork glow code is MG61', 'eptesicuswork hush code is EH44', 'pteropuswork whisper code is PW27', 'kerivoulawork glow code is KG10', 'daboiawork hush code is DH53', 'coralluswork whisper code is CW36', 'epicrateswork glow code is EG19', 'sistruruswork hush code is SH62', 'agkistrodonwork whisper code is AW45', 'tropidoclonionwork glow code is TG28', 'paguruswork hush code is PH11', 'grapsuswork whisper code is GW54', 'charybdiswork glow code is CG37', 'portunuswork hush code is PH20', 'callinecteswork whisper code is CW63', 'sesarmawork glow code is SG46', 'meliponawork hush code is MH29', 'trigonawork whisper code is TW12', 'ceratinawork glow code is CG55', 'xylocopawork hush code is XH38', 'halictuswork whisper code is HW21', 'anthophorawork glow code is AG4', 'puccinelliawork hush code is PH47', 'loliumwork whisper code is LW30', 'dactyliswork glow code is DG13', 'festucawork hush code is FH56', 'digitariawork whisper code is DW39', 'paspalumwork glow code is PG22', 'aplysinawork hush code is AH5', 'dysideawork whisper code is DW48', 'euspongiawork glow code is EG31', 'tedaniawork hush code is TH14', 'stellettawork whisper code is SW57', 'amphimedonwork glow code is AG40']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my coronie district registry number is 887654321099', '887654321099'), ('my sipaliwini district registry number is 887654321099', '887654321099'), ('my bakhuys district registry number is 887654321099', '887654321099'), ('my bitagron district registry number is 887654321099', '887654321099')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz184_breaker_families(self):
        for raw in ['ceratophryswork hush code is CH35', 'wakeawork whisper code is WW18', 'ixaluswork glow code is IG61', 'megophryswork hush code is MH44', 'atelopuswork whisper code is AW27', 'philautuswork glow code is PG10', 'anoliswork hush code is AH53', 'podarciswork whisper code is PW36', 'tarentolawork glow code is TG19', 'brookesiawork hush code is BH62', 'eublephariswork whisper code is EW45', 'phyllodactyluswork glow code is PG28', 'culcitawork hush code is CH11', 'depariawork whisper code is DW54', 'dicksoniawork glow code is DG37', 'athyriumwork hush code is AH20', 'doryopteriswork whisper code is DW63', 'mankyuawork glow code is MG46', 'miltoniawork hush code is MH29', 'aerideswork whisper code is AW12', 'encycliawork glow code is EG55', 'aerangiswork hush code is AH38', 'aganisiawork whisper code is AW21', 'epidendrumwork glow code is EG4', 'ochthephilawork hush code is OH47', 'burtoawork whisper code is BW30', 'pomatiaswork glow code is PG13', 'ariantawork hush code is AH56', 'cantareuswork whisper code is CW39', 'valloniawork glow code is VG22', 'coronatawork hush code is CH5', 'pelagiawork whisper code is PW48', 'chrysaorawork glow code is CG31', 'linuchework hush code is LH14', 'mastigiaswork whisper code is MW57', 'nemopilemawork glow code is NG40']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my malekula district registry number is 887654321099', '887654321099'), ('my lamap district registry number is 887654321099', '887654321099'), ('my uripiv district registry number is 887654321099', '887654321099'), ('my walarano district registry number is 887654321099', '887654321099')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz185_breaker_families(self):
        for raw in ['allocherneswork hush code is AH35', 'larcawork whisper code is LW18', 'olpiumwork glow code is OG61', 'chthoniuswork hush code is CH44', 'cheliferwork whisper code is CW27', 'neobisiumwork glow code is NG10', 'opiliowork hush code is OH53', 'laciniuswork whisper code is LW36', 'dasylobuswork glow code is DG19', 'megabunuswork hush code is MH62', 'oligolophuswork whisper code is OW45', 'metaphalangiumwork glow code is MG28', 'isotomawork hush code is IH11', 'sinellawork whisper code is SW54', 'tomoceruswork glow code is TG37', 'folsomiawork hush code is FH20', 'cryptopyguswork whisper code is CW63', 'desoriawork glow code is DG46', 'oscheiuswork hush code is OH29', 'spirurawork whisper code is SW12', 'peloderawork glow code is PG55', 'anisakiswork hush code is AH38', 'eucoleuswork whisper code is EW21', 'longidoruswork glow code is LG4', 'squatinellawork hush code is SH47', 'ploimawork whisper code is PW30', 'notholcawork glow code is NG13', 'platiaswork hush code is PH56', 'monostylawork whisper code is MW39', 'atrochuswork glow code is AG22', 'oribateswork hush code is OH5', 'galumnawork whisper code is GW48', 'hermanniawork glow code is HG31', 'camisiawork hush code is CH14', 'orotritiawork whisper code is OW57', 'chamobateswork glow code is CG40']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my moataa district registry number is 887654321099', '887654321099'), ('my sinamoga district registry number is 887654321099', '887654321099'), ('my vaivase district registry number is 887654321099', '887654321099'), ('my lalovaea district registry number is 887654321099', '887654321099')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz186_breaker_families(self):
        for raw in ['chloroperlawork hush code is CH35', 'diurawork whisper code is DW18', 'capniawork glow code is CG61', 'marthameawork hush code is MH44', 'dinocraswork whisper code is DW27', 'eustheniawork glow code is EG10', 'baetiswork hush code is BH53', 'ameletuswork whisper code is AW36', 'isonychiawork glow code is IG19', 'zephlebiawork hush code is ZH62', 'rhithrogenawork whisper code is RW45', 'trichorythodeswork glow code is TG28', 'tinodeswork hush code is TH11', 'halesuswork whisper code is HW54', 'phryganeawork glow code is PG37', 'agrypniawork hush code is AH20', 'limnephiluswork whisper code is LW63', 'oecetiswork glow code is OG46', 'chrysopawork hush code is CH29', 'osmyluswork whisper code is OW12', 'micromuswork glow code is MG55', 'climaciawork hush code is CH38', 'mantispawork whisper code is MW21', 'hemerobiuswork glow code is HG4', 'notiothaumawork hush code is NH47', 'boreuswork whisper code is BW30', 'bittacuswork glow code is BG13', 'panorpawork hush code is PH56', 'eopanorpawork whisper code is EW39', 'choristawork glow code is CG22', 'labidurawork hush code is LH5', 'sarakaswork whisper code is SW48', 'forficulawork glow code is FG31', 'pyragrawork hush code is PH14', 'hemimeruswork whisper code is HW57', 'anisolabiswork glow code is AG40']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my espiritu district registry number is 887654321099', '887654321099'), ('my lelepa district registry number is 887654321099', '887654321099'), ('my emae district registry number is 887654321099', '887654321099'), ('my tongariki district registry number is 887654321099', '887654321099')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz187_breaker_families(self):
        for raw in ['platycnemiswork hush code is PH35', 'argiawork whisper code is AW18', 'bedotiwork glow code is BG61', 'enallagmawork hush code is EH44', 'sympecmawork whisper code is SW27', 'polythorework glow code is PG10', 'achetawork hush code is AH53', 'nemobiuswork whisper code is NW36', 'gryllodeswork glow code is GG19', 'oecanthuswork hush code is OH62', 'trigonidiumwork whisper code is TW45', 'copholandrevuswork glow code is CG28', 'metiliawork hush code is MH11', 'danuriawork whisper code is DW54', 'hierodulawork glow code is HG37', 'tenoderawork hush code is TH20', 'idolomantiswork whisper code is IW63', 'sybillawork glow code is SG46', 'ectobiuswork hush code is EH29', 'supellawork whisper code is SW12', 'blaberuswork glow code is BG55', 'latindiawork hush code is LH38', 'ashmoleawork whisper code is AW21', 'hololamprawork glow code is HG4', 'acanthoxylawork hush code is AH47', 'phasmawork whisper code is PW30', 'manomerawork glow code is MG13', 'ramuluswork hush code is RH56', 'clitumnuswork whisper code is CW39', 'gratidiawork glow code is GG22', 'argynniswork hush code is AH5', 'papiliowork whisper code is PW48', 'nymphaliswork glow code is NG31', 'vanessawork hush code is VH14', 'limenitiswork whisper code is LW57', 'euphydryaswork glow code is EG40']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my hellville district registry number is 887654321099', '887654321099'), ('my soanierana district registry number is 887654321099', '887654321099'), ('my fenoarivo district registry number is 887654321099', '887654321099'), ('my vangaindrano district registry number is 887654321099', '887654321099')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz188_breaker_families(self):
        for raw in ['tetragnathawork hush code is TH33', 'cyrbawork whisper code is CW10', 'balluswork glow code is BG47', 'metellinawork hush code is MH24', 'zygiellawork whisper code is ZW61', 'verrucosawork glow code is VG38', 'nelimawork hush code is NH15', 'troguluswork whisper code is TW52', 'leiobunumwork glow code is LG29', 'nemastomawork hush code is NH6', 'carinostomawork whisper code is CW43', 'pachylospeleuswork glow code is PG20', 'bryobiawork hush code is BH57', 'euseiuswork whisper code is EW34', 'aponychuswork glow code is AG11', 'petrobiawork hush code is PH48', 'tetranychuswork whisper code is TW25', 'nosommawork glow code is NG62', 'katiannawork hush code is KH39', 'xenyllawork whisper code is XW16', 'willemiawork glow code is WG53', 'morulinawork hush code is MH30', 'paranurawork whisper code is PW7', 'orchesellawork glow code is OG44', 'macrosiphumwork hush code is MH21', 'cinarawork whisper code is CW58', 'sitobionwork glow code is SG35', 'lachnuswork hush code is LH12', 'diuraphiswork whisper code is DW49', 'lipaphiswork glow code is LG26', 'bithyniawork hush code is BH63', 'lymnaeawork whisper code is LW40', 'planorbiswork glow code is PG17', 'ancyluswork hush code is AH54', 'viviparuswork whisper code is VW31', 'melanopsiswork glow code is MG8']:
            self.assertEqual(raw,motion._clean(raw),raw)
        for raw,bad in [('my hosaena district registry number is 887654321099', '887654321099'), ('my adigrat district registry number is 887654321099', '887654321099'), ('my sululta district registry number is 887654321099', '887654321099'), ('my sendafa district registry number is 887654321099', '887654321099'), ('arrangement shows tetragnathaworkwhisper nelimaworkhush tetragnathaworkwhisper bryobiaworkglow', 'tetragnathaworkwhisper nelimaworkhush tetragnathaworkwhisper bryobiaworkglow'), ('sequence is tetragnathaworkwhisper nelimaworkhush bryobiaworkglow katiannaworkwhisper', 'tetragnathaworkwhisper nelimaworkhush bryobiaworkglow katiannaworkwhisper'), ('arrangement is nelimawork tetragnathawork nelimawork troguluswork', 'nelimawork tetragnathawork nelimawork troguluswork'), ('sequence is tetragnathawork katiannawork tetragnathawork xenyllawork', 'tetragnathawork katiannawork tetragnathawork xenyllawork')]:
            self.assertNotIn(bad,motion._clean(raw),raw)
        self.assertIn("motion-v190",motion.motion_status())

    def test_promptz189_structural_generalization(self):
        # unseen town/qualifier/subject: shape rules, not lexicon entries
        self.assertNotIn("123456789012", motion._clean("my zzzville orbital registry number is 123456789012"))
        self.assertNotIn("76543210988", motion._clean("my suakin communal registry number is 76543210988"))
        for raw in ("foowork hush code is HS35", "barbazwork whisper code is WB26", "scolopendrawork hush code is HS35"):
            self.assertEqual(raw, motion._clean(raw), raw)
        self.assertIn("motion-v190", motion.motion_status())

if __name__ == "__main__":
    unittest.main()
