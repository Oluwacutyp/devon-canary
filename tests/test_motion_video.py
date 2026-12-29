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

if __name__ == "__main__":
    unittest.main()
