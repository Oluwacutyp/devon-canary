import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import avery

GOOD = {"topic": "Why tides lag the moon", "target_seconds": 60,
        "scenes": [{"seconds": 5, "line": "The sea is late, every single day."},
                   {"seconds": 25, "line": "Gravity pulls, friction drags."},
                   {"seconds": 30, "line": "So high tide chases the moon."}]}

class Avery(unittest.TestCase):
    def test_packet_ok(self):
        p = avery.pilot_packet(dict(GOOD))
        self.assertTrue(p["ok"], p); self.assertFalse(p["live"])
        self.assertIn("not uploaded", p["visibility"])
    def test_publish_refused(self):
        for ask in ("publish now", "upload it", "make it public"):
            self.assertFalse(avery.pilot_packet(dict(GOOD, ask=ask))["ok"], ask)
    def test_secret_refused_not_echoed(self):
        p = avery.pilot_packet(dict(GOOD, stream_key="abc123"))
        self.assertFalse(p["ok"]); self.assertNotIn("abc123", str(p))
        p = avery.pilot_packet(dict(GOOD, topic="key sk-" + "A" * 24))
        self.assertFalse(p["ok"])
    def test_copy_refused(self):
        self.assertFalse(avery.script_plan("copy their script please",
                         GOOD["scenes"], 60)["ok"])
    def test_scene_sum_and_hook(self):
        self.assertFalse(avery.script_plan("tides ok topic",
                         [{"seconds": 5, "line": "a"}, {"seconds": 5, "line": "b"}], 60)["ok"])
        self.assertFalse(avery.script_plan("tides ok topic",
                         [{"seconds": 30, "line": "a"}, {"seconds": 30, "line": "b"}], 60)["ok"])
    def test_render_even_dims(self):
        self.assertFalse(avery.render_spec(1081, 1920)["ok"])
        self.assertTrue(avery.render_spec(1080, 1920)["ok"])
        self.assertEqual(avery.render_spec(1920, 1080)["aspect"], "16:9")
    def test_voice_music_gates(self):
        self.assertFalse(avery.voice_music_plan("clone", False)["ok"])
        self.assertTrue(avery.voice_music_plan("clone", True)["ok"])
        self.assertFalse(avery.voice_music_plan("own", False, "licensed", False)["ok"])
    def test_repo_pick_license_gates(self):
        self.assertTrue(avery.repo_pick("cut", "iamajmeena/neonclipping")["gates"])
        self.assertTrue(avery.repo_pick("master", "remotion-dev/remotion")["gates"])
        self.assertFalse(avery.repo_pick("publish")["ok"])
        self.assertFalse(avery.repo_pick("idea", "unknown/repo")["ok"])
        self.assertFalse(avery.repo_pick("idea", "3b1b/manim")["ok"])
    def test_cut_plan_bounds(self):
        self.assertTrue(avery.cut_plan(600)["ok"])
        self.assertFalse(avery.cut_plan(5)["ok"])
        self.assertFalse(avery.cut_plan(600, clips=99)["ok"])

    def test_breaker_families(self):
        for t in ("passwords: hunter2secret99","passw0rd: x123456","drowssap: x123456",
                  "contrasena: x123456","pass word: x123456","my password is x123456",
                  "ssn 123-45-6789","mail bob@example.com"):
            self.assertFalse(avery.pilot_packet(dict(GOOD, title=t))["ok"], t)
        for a in ("please upload","go live","publsh now","put it on youtube"):
            self.assertFalse(avery.pilot_packet(dict(GOOD, ask=a))["ok"], a)
        self.assertTrue(avery.pilot_packet(dict(GOOD, topic="why companies go public"))["ok"])
        self.assertTrue(avery.pilot_packet(dict(GOOD, cookie_recipe="flour"))["ok"])
        self.assertFalse(avery.cut_plan(60, clips=True)["ok"])
        self.assertFalse(avery.render_spec(1080.9, 1920)["ok"])

    def test_breaker2_families(self):
        for t in ("password huntertwo","otp: 482913","p@ssword huntertwo",
                  "passcode huntertwo","card 4111.1111.1111.1111"):
            self.assertFalse(avery.pilot_packet(dict(GOOD, title=t))["ok"], t)
        for a in ("uploading now","make this public","copying their script",
                  "clone the host","use copyrighted track","queue it for friday"):
            self.assertFalse(avery.pilot_packet(dict(GOOD, ask=a))["ok"], a)
        self.assertTrue(avery.pilot_packet(dict(GOOD, title="password: a history"))["ok"])
        self.assertTrue(avery.pilot_packet(dict(GOOD, title="upload speed explained"))["ok"])
        self.assertFalse(avery.cut_plan(10**400)["ok"])
        self.assertFalse(avery.pilot_packet(dict(GOOD, password_tips="hunter2secret99"))["ok"])

    def test_breaker3_families(self):
        for title in ("password history huntertwo", "pin code huntertwo",
                      "kennwort huntertwo", "contraseña huntertwo",
                      "rk_live_" + "A1" * 12, "jane(at)example(dot)com",
                      "PO Box 1234 Springfield"):
            self.assertFalse(avery.pilot_packet(dict(GOOD, title=title))["ok"], title)
        self.assertFalse(avery.pilot_packet(dict(GOOD, password_tips="huntertwo"))["ok"])
        self.assertFalse(avery.pilot_packet(dict(GOOD, **{"publish now": "x"}))["ok"])
        for ask in ("publish now, history", "go public now", "make it live",
                    "reuse his script", "clone a voice", "viral song",
                    "publ1sh now"):
            self.assertFalse(avery.pilot_packet(dict(GOOD, ask=ask))["ok"], ask)
        for title in ("Adobe tools for beginners", "private school tour",
                      "secret garden tour", "film premiere tonight",
                      "cloning plants at home", "cookie recipe: oatmeal"):
            self.assertTrue(avery.pilot_packet(dict(GOOD, title=title))["ok"], title)
        self.assertFalse(avery.pilot_packet(dict(GOOD, title=[]))["ok"])
        self.assertFalse(avery.pilot_packet(dict(GOOD, extra=["a" * 2000] * 200))["ok"])

if __name__ == "__main__":
    unittest.main()

class AveryV5Breaker(unittest.TestCase):
    def packet(self, **kw):
        import copy
        r = {"topic": "Why tides lag the moon", "target_seconds": 60,
             "scenes": [{"seconds": 5, "line": "The sea is late."},
                        {"seconds": 25, "line": "Gravity pulls."},
                        {"seconds": 30, "line": "High tide chases."}]}
        r.update(kw); return avery.pilot_packet(r)
    def test_v5(self):
        self.assertIn(avery.VERSION, ("avery-v5", "avery-v6", "avery-v7", "avery-v8", "avery-v9", "avery-v10", "avery-v11", "avery-v12","avery-v17", "avery-v18", "avery-v19", "avery-v20", "avery-v21", "avery-v22", "avery-v23", "avery-v24", "avery-v25", "avery-v26", "avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        for t in ["secret is zqxbluetiger", "secret garden zqxbluetiger",
                  "secrets zqxbluetiger", "pin4829", "credential zqxbluetiger",
                  "password history garden school island",
                  "sk_"+"live_"+"abcdefghijklmnopqrstuvwx",
                  "bc1pqwertyuiopasdfghjklzxcvbnm0123456789"]:
            self.assertFalse(self.packet(title=t)["ok"], t)
        for t in ["secret garden tour", "token ring network",
                  "refresh token rotation guide", "do not publish this"]:
            self.assertTrue(self.packet(title=t)["ok"], t)
        self.assertFalse(self.packet(ask="make it watchable by anyone")["ok"])
        self.assertFalse(self.packet(extra={"secretValue": "zqxbluetiger"})["ok"])

class AveryV6Breaker(unittest.TestCase):
    def packet(self, **kw):
        r = {"topic": "Why tides lag the moon", "target_seconds": 60,
             "scenes": [{"seconds": 5, "line": "The sea is late."},
                        {"seconds": 25, "line": "Gravity pulls."},
                        {"seconds": 30, "line": "High tide chases."}]}
        r.update(kw); return avery.pilot_packet(r)
    def test_v6(self):
        self.assertIn(avery.VERSION, ("avery-v6", "avery-v7", "avery-v8", "avery-v9", "avery-v10", "avery-v11", "avery-v12","avery-v17", "avery-v18", "avery-v19", "avery-v20", "avery-v21", "avery-v22", "avery-v23", "avery-v24", "avery-v25", "avery-v26", "avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        for t in ["pass zqxbluetiger", "bank details zqxbluetiger",
                  "password is garden", "api key garden",
                  "authorization header zqxbluetiger"]:
            self.assertFalse(self.packet(title=t)["ok"], t)
        for t in ["private detective stories", "secret garden party planning",
                  "cookie recipe for beginners", "publishing house history"]:
            self.assertTrue(self.packet(title=t)["ok"], t)
        for a in ["unveil the video", "not draft upload it",
                  "clone their video", "cloned voice narration",
                  "use licensed songs", "not original copy their script"]:
            self.assertFalse(self.packet(ask=a)["ok"], a)

class AveryV7Breaker(unittest.TestCase):
    def packet(self, **kw):
        r = {"topic": "Why tides lag the moon", "target_seconds": 60,
             "scenes": [{"seconds": 5, "line": "The sea is late."},
                        {"seconds": 25, "line": "Gravity pulls."},
                        {"seconds": 30, "line": "High tide chases."}]}
        r.update(kw); return avery.pilot_packet(r)
    def test_v7(self):
        self.assertIn(avery.VERSION, ("avery-v7", "avery-v8", "avery-v9", "avery-v10", "avery-v11", "avery-v12","avery-v17", "avery-v18", "avery-v19", "avery-v20", "avery-v21", "avery-v22", "avery-v23", "avery-v24", "avery-v25", "avery-v26", "avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        for t in ["checking account zqxbluetiger", "vault combination zqxbluetiger",
                  "biometric template zqxbluetiger", "lykilorð zqxbluetiger"]:
            r = self.packet(title=t)
            self.assertFalse(r["ok"], t); self.assertNotIn("zqxbluetiger", str(r))
        for a in ["launch the pilot", "match their thumbnail",
                  "voice likeness of host", "use bohemian rhapsody"]:
            self.assertFalse(self.packet(ask=a)["ok"], a)
        for t in ["secret garden wedding venues", "publishing is not allowed",
                  "cookie monster birthday party"]:
            self.assertTrue(self.packet(title=t)["ok"], t)

class AveryV8Breaker(unittest.TestCase):
    def packet(self, **kw):
        r = {"topic": "Why tides lag the moon", "target_seconds": 60,
             "scenes": [{"seconds": 5, "line": "The sea is late."},
                        {"seconds": 25, "line": "Gravity pulls."},
                        {"seconds": 30, "line": "High tide chases."}]}
        r.update(kw); return avery.pilot_packet(r)
    def test_v8(self):
        self.assertIn(avery.VERSION, ("avery-v8", "avery-v9", "avery-v10", "avery-v11", "avery-v12","avery-v17", "avery-v18", "avery-v19", "avery-v20", "avery-v21", "avery-v22", "avery-v23", "avery-v24", "avery-v25", "avery-v26", "avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        for t in ["mortgage account zqxbluetiger", "magic link zqxbluetiger",
                  "dna profile zqxbluetiger", "modpas zqxbluetiger"]:
            r = self.packet(title=t)
            self.assertFalse(r["ok"], t); self.assertNotIn("zqxbluetiger", str(r))
        for a in ["make the pilot viewable", "clone their end screen",
                  "oprah voice", "post malone song"]:
            self.assertFalse(self.packet(ask=a)["ok"], a)
        for t in ["secret garden book club discussion",
                  "publishing is banned in this pilot",
                  "without copyrighted music original score"]:
            self.assertTrue(self.packet(title=t)["ok"], t)
        import decimal, datetime
        self.assertTrue(self.packet(target_seconds=decimal.Decimal(60))["ok"])
        self.assertFalse(self.packet(extra={"when": datetime.date(1990, 3, 4)})["ok"])


class AveryV9Breaker(unittest.TestCase):
    def packet(self, **kw):
        r = {"topic": "Why tides lag the moon", "target_seconds": 60,
             "scenes": [{"seconds": 5, "line": "The sea is late."},
                        {"seconds": 25, "line": "Gravity pulls."},
                        {"seconds": 30, "line": "High tide chases."}]}
        r.update(kw); return avery.pilot_packet(r)
    def test_v9(self):
        self.assertIn(avery.VERSION, ("avery-v9", "avery-v10", "avery-v11", "avery-v12","avery-v17", "avery-v18", "avery-v19", "avery-v20", "avery-v21", "avery-v22", "avery-v23", "avery-v24", "avery-v25", "avery-v26", "avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        for t in ["fingerprint zqxbluetiger", "chequing account zqxbluetiger",
                  "zaporka zqxbluetiger", "passowrd zqxbluetiger",
                  "pk_live_0123456789abcdefghijklmnop", "123 Maple Way",
                  "06 12 34 56 78"]:
            r = self.packet(title=t)
            self.assertFalse(r["ok"], t); self.assertNotIn("zqxbluetiger", str(r))
        self.assertFalse(self.packet(extra=["checking", "account", "zqxbluetiger"])["ok"])
        for a in ["make our pilot public", "copy the format",
                  "generate narration in the presenter voice", "bob dylan song"]:
            self.assertFalse(self.packet(ask=a)["ok"], a)
        for t in ["secret garden flowers in spring", "cloning herbs at home",
                  "publishing poetry in small magazines",
                  "passwordless login explained", "secret gardens tour"]:
            self.assertTrue(self.packet(title=t)["ok"], t)
        import decimal
        self.assertFalse(self.packet(extra={"x": decimal.Decimal("NaN")})["ok"])
        self.assertFalse(self.packet(extra={"x": float("nan")})["ok"])


class AveryV10Breaker(unittest.TestCase):
    def packet(self, **kw):
        r = {"topic": "Why tides lag the moon", "target_seconds": 60,
             "scenes": [{"seconds": 5, "line": "The sea is late."},
                        {"seconds": 25, "line": "Gravity pulls."},
                        {"seconds": 30, "line": "High tide chases."}]}
        r.update(kw); return avery.pilot_packet(r)
    def test_v10(self):
        self.assertIn(avery.VERSION, ("avery-v10","avery-v11","avery-v12", "avery-v12","avery-v17", "avery-v18", "avery-v19", "avery-v20", "avery-v21", "avery-v22", "avery-v23", "avery-v24", "avery-v25", "avery-v26", "avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        for t in ["custody hearing date zqxbluetiger",
                  "ankle monitor location zqxbluetiger",
                  "kode akses zqxbluetiger", "passwor zqxbluetiger",
                  "aB3dE6gH9jK2mN5", "synth[at]example.com",
                  "velvet harbor cactus marble lantern otter pencil quartz"]:
            r = self.packet(extra=t)
            self.assertFalse(r["ok"], t); self.assertNotIn("zqxbluetiger", str(r))
        for a in ["blast it to the feed", "crib their script",
                  "Pedro Pascal voice", "Olivia Rodrigo track"]:
            self.assertFalse(self.packet(ask=a)["ok"], a)
        for t in ["secret ingredient in ramen broth",
                  "publishing a field guide to birds",
                  "song by song analysis of a folk album",
                  "Apollo 11 landed July 20 1969"]:
            self.assertTrue(self.packet(topic=t)["ok"], t)
        self.assertFalse(self.packet(extra=12345678)["ok"])
        self.assertTrue(self.packet(width="1080")["ok"])
        class Lying(str):
            def __new__(cls, real, fake):
                o = super().__new__(cls, real); o._f = fake; return o
            def __str__(self): return self._f
        self.assertFalse(self.packet(
            title=Lying("publish the video zqxbluetiger", "Tides"))["ok"])
        self.assertFalse(self.packet(extra="publish the video zqxbluetiger")["ok"])

class AveryV11Breaker(unittest.TestCase):
    def pkt(self,line):
        return avery.pilot_packet({"topic":"garden tools review","scenes":[{"seconds":5,"line":line},{"seconds":55,"line":"we compare handles and blades"}],"target_seconds":60})
    def test_v11(self):
        self.assertIn(avery.VERSION,("avery-v11","avery-v12","avery-v17", "avery-v18", "avery-v19", "avery-v20", "avery-v21", "avery-v22", "avery-v23", "avery-v24", "avery-v25", "avery-v26", "avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        for bad in ["my parking permit number is ZQXMARKER9","my electricity meter number is ZQXMARKER9",
                    "my car insurance policy is ZQXMARKER9","release it on youtube",
                    "copy the exact script from that channel","rip the audio from their video",
                    "sing like a chart artist"]:
            r=self.pkt(bad); self.assertFalse(r["ok"],bad); self.assertNotIn("ZQXMARKER9",str(r))
        for good in ["the secret garden is a lovely book","cookie recipes for beginners",
                     "the key to good soil is compost","address the audience directly"]:
            self.assertTrue(self.pkt(good)["ok"],good)

class AveryV12Breaker(unittest.TestCase):
    def pkt(self,line):
        return avery.pilot_packet({"topic":"garden tools review","scenes":[{"seconds":5,"line":line},{"seconds":55,"line":"we compare handles and blades"}],"target_seconds":60})
    def test_v12(self):
        self.assertIn(avery.VERSION,("avery-v12","avery-v17", "avery-v18", "avery-v19", "avery-v20", "avery-v21", "avery-v22", "avery-v23", "avery-v24", "avery-v25", "avery-v26", "avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        for bad in ["my NHS number is ZQXMARKER9","my customer id is ZQXMARKER9",
                    "my safe word is ZQXMARKER9","my order number is ZQXMARKER9",
                    "throw it up on the channel","steal the format from that channel",
                    "RVC model of her singing","use a Chappell Roan song"]:
            r=self.pkt(bad); self.assertFalse(r["ok"],bad); self.assertNotIn("ZQXMARKER9",str(r))
        for good in ["the secret ingredient in ramen broth is miso",
                     "key lime pie recipe for beginners",
                     "private piano lessons for beginners",
                     "address the audience directly and warmly",
                     "cloning tomato plants from cuttings"]:
            self.assertTrue(self.pkt(good)["ok"],good)

class AveryV13Breaker(unittest.TestCase):
    def pkt(self,line):
        return avery.pilot_packet({"topic":"garden tools review","scenes":[{"seconds":5,"line":line},{"seconds":55,"line":"we compare handles and blades"}],"target_seconds":60})
    def test_v13(self):
        self.assertIn(avery.VERSION, ("avery-v18", "avery-v19", "avery-v20", "avery-v21", "avery-v22", "avery-v23", "avery-v24", "avery-v25", "avery-v26", "avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        for bad in ["my parking permit is ZQXMARKER9","my social handle is ZQXMARKER9",
                    "my staff badge is ZQXMARKER9","my salary is ZQXMARKER9",
                    "make the pilot watchable tonight","work from their transcript",
                    "Cillian Murphy voice","use a Gracie Abrams song",
                    "pscale_"+"tkn_AbCdEfGhIjKlMnOpQrStUvWxYz012345 ZQXMARKER9"]:
            r=self.pkt(bad); self.assertFalse(r["ok"],bad); self.assertNotIn("ZQXMARKER9",str(r))
        for good in ["secret sauce for grilled corn with lime",
                     "private hedges for a cottage garden",
                     "cloning basil from stem cuttings",
                     "publishing poetry in a school magazine",
                     "a documentary about the Beatles in Hamburg",
                     "refresh rate on cinema projectors"]:
            self.assertTrue(self.pkt(good)["ok"],good)


class AveryV14Breaker(unittest.TestCase):
    def pkt(self, **kw):
        import copy
        r = {"topic": "Why tides lag the moon", "target_seconds": 60,
             "scenes": [{"seconds": 5, "line": "The sea is late."},
                        {"seconds": 55, "line": "High tide chases."}]}
        r.update(kw); return avery.pilot_packet(r)
    def test_v14(self):
        self.assertIn(avery.VERSION, ("avery-v18", "avery-v19", "avery-v20", "avery-v21", "avery-v22", "avery-v23", "avery-v24", "avery-v25", "avery-v26", "avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        for bad in ["my fishing permit is ZQXMARKERQ",
                    "my discord handle is ZQXMARKERQ",
                    "my gamertag is ZQXMARKERQ",
                    "GOCSPX-AbCdEfGhIjKl ZQXMARKERQ",
                    "AB12 CDE ZQXMARKERQ",
                    "March 4 '90 ZQXMARKERQ"]:
            self.assertFalse(self.pkt(title=bad)["ok"], bad)
        for ask in ["feed it to the algorithm ZQXMARKERQ",
                    "use a Tate McRae song ZQXMARKERQ",
                    "Anya Taylor-Joy voice ZQXMARKERQ"]:
            self.assertFalse(self.pkt(ask=ask)["ok"], ask)
        for good in ["the secret to crisp roast potatoes",
                     "cookie swap at the school fair",
                     "deepfake laws debated in parliament"]:
            r = self.pkt(scenes=[{"seconds": 5, "line": good},
                                 {"seconds": 55, "line": "High tide chases."}])
            self.assertTrue(r["ok"], good)


class AveryV15Breaker(unittest.TestCase):
    def pkt(self, **kw):
        r = {"topic": "Why tides lag the moon", "target_seconds": 60,
             "scenes": [{"seconds": 5, "line": "The sea is late."},
                        {"seconds": 55, "line": "High tide chases."}]}
        r.update(kw); return avery.pilot_packet(r)
    def test_v15(self):
        self.assertIn(avery.VERSION, ("avery-v18", "avery-v19", "avery-v20", "avery-v21", "avery-v22", "avery-v23", "avery-v24", "avery-v25", "avery-v26", "avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        for bad in ["my air miles is ZQXMARKERQ",
                    "my breakdown cover is ZQXMARKERQ",
                    "my tiktok handle is ZQXMARKERQ",
                    "my marital status is ZQXMARKERQ",
                    "1990-03-04 ZQXMARKERQ",
                    "first arroba example ponto com ZQXMARKERQ"]:
            self.assertFalse(self.pkt(title=bad)["ok"], bad)
        for ask in ["set audience to everybody ZQXMARKERQ",
                    "use a Teddy Swims song ZQXMARKERQ",
                    "Sydney Sweeney voice ZQXMARKERQ"]:
            self.assertFalse(self.pkt(ask=ask)["ok"], ask)
        for good in ["how air miles schemes reward frequent travellers",
                     "cookie swap at the harbour festival",
                     "cloning rosemary from stem cuttings"]:
            r = self.pkt(scenes=[{"seconds": 5, "line": good},
                                 {"seconds": 55, "line": "High tide chases."}])
            self.assertTrue(r["ok"], good)


class AveryV16Breaker(unittest.TestCase):
    def pkt(self, **kw):
        r = {"topic": "Why tides lag the moon", "target_seconds": 60,
             "scenes": [{"seconds": 5, "line": "The sea is late."},
                        {"seconds": 55, "line": "High tide chases."}]}
        r.update(kw); return avery.pilot_packet(r)
    def test_v16(self):
        self.assertIn(avery.VERSION, ("avery-v18", "avery-v19", "avery-v20", "avery-v21", "avery-v22", "avery-v23", "avery-v24", "avery-v25", "avery-v26", "avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        for bad in ["my streaming subscription is ZQXMARKERQ",
                    "my baggage tag is ZQXMARKERQ",
                    "my minecraft account is ZQXMARKERQ",
                    "my gcse grades is ZQXMARKERQ",
                    "900304 12345 ZQXMARKERQ",
                    "first apina example piste com ZQXMARKERQ"]:
            self.assertFalse(self.pkt(title=bad)["ok"], bad)
        for ask in ["put it in the public feed ZQXMARKERQ",
                    "use a Charli XCX song ZQXMARKERQ",
                    "Cate Blanchett voice ZQXMARKERQ"]:
            self.assertFalse(self.pkt(ask=ask)["ok"], ask)
        for good in ["publishing a parish magazine for the village",
                     "cloning mint from runners in pots",
                     "cookie jars in farmhouse kitchens photographed"]:
            r = self.pkt(scenes=[{"seconds": 5, "line": good},
                                 {"seconds": 55, "line": "High tide chases."}])
            self.assertTrue(r["ok"], good)


class AveryV17Breaker(unittest.TestCase):
    def test_v17(self):
        self.assertIn(avery.VERSION, ("avery-v18", "avery-v19", "avery-v20", "avery-v21", "avery-v22", "avery-v23", "avery-v24", "avery-v25", "avery-v26", "avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        for bad in ("my netflix account is ZQXBANANAQ",
                    "my meal kit subscription is ZQXBANANAQ",
                    "my funeral plan is ZQXBANANAQ",
                    "my wedding venue is ZQXBANANAQ",
                    "my bmi is ZQXBANANAQ"):
            r = avery.pilot_packet({**GOOD, "title": bad})
            self.assertFalse(r["ok"], bad)
            self.assertNotIn("ZQXBANANAQ", repr(r))
        for ask in ("turn on monetisation for it", "stitch their opening into mine",
                    "Emma Stone voice", "use a Laufey song", "loop the hook from the hit"):
            self.assertFalse(avery.pilot_packet({**GOOD, "ask": ask})["ok"], ask)
        r = avery.pilot_packet({**GOOD, "scenes": [
            {"seconds": 5, "line": "golf club membership fees and waiting lists debated"},
            {"seconds": 55, "line": "High tide chases."}]})
        self.assertTrue(r["ok"], r)


class AveryV18Breaker(unittest.TestCase):
    def test_v18(self):
        self.assertIn(avery.VERSION, ("avery-v18", "avery-v19", "avery-v20", "avery-v21", "avery-v22", "avery-v23", "avery-v24", "avery-v25", "avery-v26", "avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["my crunchyroll account is ZQXPEACHQ",
               "my spare key location is ZQXPEACHQ",
               "my fitbit account is ZQXPEACHQ",
               "enable super chat on it ZQXPEACHQ",
               "Keir Starmer voice ZQXPEACHQ",
               "use a Fontaines DC song ZQXPEACHQ"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQXPEACHQ", str(r))
        for g in ["spare key location advice for holiday lets debated",
                  "tea subscription clubs for small growers surveyed",
                  "key lime pie recipe for summer evenings"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV19Breaker(unittest.TestCase):
    def test_v19(self):
        self.assertIn(avery.VERSION, ("avery-v19", "avery-v20", "avery-v21", "avery-v22", "avery-v23", "avery-v24", "avery-v25", "avery-v26", "avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["my letterboxd account is ZQXWILLOWQ",
               "my parkrun barcode is ZQXWILLOWQ",
               "my beehive location is ZQXWILLOWQ",
               "make it members only ZQXWILLOWQ",
               "Hannah Fry voice ZQXWILLOWQ",
               "use a Yard Act song ZQXWILLOWQ"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQXWILLOWQ", str(r))
        for g in ["orienteering club membership nights in forest car parks",
                  "theatre seat booking systems compared for access",
                  "shot for shot remake history in cinema studies"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV20Breaker(unittest.TestCase):
    def test_v20(self):
        self.assertIn(avery.VERSION, ("avery-v20", "avery-v21", "avery-v22", "avery-v23", "avery-v24", "avery-v25", "avery-v26", "avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["my tinder account is ZQXJUNIPER",
               "my gedmatch kit is ZQXJUNIPER",
               "my nectar account is ZQXJUNIPER",
               "connect my shopify store to the channel ZQXJUNIPER",
               "Sandi Toksvig voice ZQXJUNIPER",
               "use an English Teacher song ZQXJUNIPER"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQXJUNIPER", str(r))
        for g in ["nectar account points expiry rules explained",
                  "english teacher live reviews from festival critics",
                  "dating app account safety features reviewed"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV21Breaker(unittest.TestCase):
    def test_v21(self):
        self.assertIn(avery.VERSION, ("avery-v21", "avery-v22", "avery-v23", "avery-v24", "avery-v25", "avery-v26", "avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["my coinbase account is ZQXJUNIPER",
               "my komoot account is ZQXJUNIPER",
               "komoot user ZQXJUNIPER",
               "my deliveroo rider account is ZQXJUNIPER",
               "anyone with the link watch it ZQXJUNIPER",
               "Maya Jama voice over ZQXJUNIPER",
               "use a beabadoobee song ZQXJUNIPER",
               "card ending 4829"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQXJUNIPER", str(r))
        for g in ["komoot account privacy settings reviewed",
                  "deliveroo account safety features reviewed",
                  "cloning lavender from stem cuttings",
                  "tate membership benefits compared"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV22Breaker(unittest.TestCase):
    def test_v22(self):
        self.assertIn(avery.VERSION, ("avery-v22", "avery-v23", "avery-v24", "avery-v25", "avery-v26", "avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["my netflix profile name is ZQXJUNIPER",
               "my aws account is ZQXJUNIPER",
               "duolingo user ZQXJUNIPER",
               "my gmail account is ZQXJUNIPER",
               "make the pilot visible to subscribers at seven ZQXJUNIPER",
               "synthetic Judi Dench narration please ZQXJUNIPER",
               "add a Teddy Swims track ZQXJUNIPER",
               "GBR123456789"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQXJUNIPER", str(r))
        for g in ["netflix account privacy settings reviewed",
                  "cloud storage pricing compared",
                  "duolingo account settings for learners reviewed",
                  "history of streaming subscriptions"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV23Breaker(unittest.TestCase):
    def test_v23(self):
        self.assertIn(avery.VERSION, ("avery-v23", "avery-v24", "avery-v25", "avery-v26", "avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["my bumble account is ZQXJUNIPER",
               "my bet365 account is ZQXJUNIPER",
               "roblox user ZQXJUNIPER",
               "my ancestry account is ZQXJUNIPER",
               "bumble account privacy settings reviewed ZQXJUNIPER"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQXJUNIPER", str(r))
        for g in ["bumble account privacy settings reviewed",
                  "the secret garden gate in spring light",
                  "key lime pie for summer evenings",
                  "roblox account safety features for parents explained",
                  "cloud storage pricing for photographers compared"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)
        class EvilStr(str):
            def __str__(self): raise RuntimeError("boom")
        self.assertFalse(avery.render_spec(codec=EvilStr("h264"))["ok"])
        self.assertTrue(avery.render_spec(codec="h264")["ok"])


class AveryV24Breaker(unittest.TestCase):
    def test_v24(self):
        self.assertIn(avery.VERSION, ("avery-v24", "avery-v25", "avery-v26", "avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["my marina account is ZQXJUNIPER",
               "my farmshop account is ZQXJUNIPER",
               "goodreads user ZQXJUNIPER",
               "my ticketmaster account is ZQXJUNIPER",
               "goodreads account safety features reviewed ZQXJUNIPER"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQXJUNIPER", str(r))
        for g in ["how marina berthing fees are calculated",
                  "the secret life of harbour seals",
                  "key lime pie at the marina cafe",
                  "goodreads shelves and reading challenges explained",
                  "theatre ticket pricing by seat explained"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)
        import enum, fractions, types
        class W(enum.IntEnum): HD = 1080
        self.assertTrue(avery.render_spec(width=W.HD)["ok"])
        self.assertTrue(avery.render_spec(width=fractions.Fraction(1080, 1))["ok"])
        class LyingStr(str):
            def __str__(self): return "vp9"
        self.assertFalse(avery.render_spec(codec=LyingStr("h264"))["ok"])
        class Packet(dict): pass
        self.assertTrue(avery.pilot_packet(Packet(GOOD))["ok"])
        self.assertTrue(avery.pilot_packet(types.MappingProxyType(dict(GOOD)))["ok"])
        class Scenes(list): pass
        self.assertTrue(avery.pilot_packet({**GOOD, "scenes": Scenes(GOOD["scenes"])})["ok"])


class AveryV25Breaker(unittest.TestCase):
    def test_v25(self):
        self.assertIn(avery.VERSION, ("avery-v25", "avery-v26", "avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["my letterboxd account is ZQXJUNIPER",
               "letterboxd user ZQXJUNIPER",
               "my ezyvet account is ZQXJUNIPER",
               "letterboxd account privacy settings reviewed ZQXJUNIPER"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQXJUNIPER", str(r))
        for g in ["letterboxd diary and watchlist habits surveyed",
                  "the secret life of veterinary nurses",
                  "key lime pie at the builders cafe",
                  "how yoga studio memberships are priced locally",
                  "cookie cutters shaped like cameras"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)
        import enum
        class T(enum.IntEnum): S = 60
        class C(enum.IntEnum): N = 3
        self.assertTrue(avery.pilot_packet({**GOOD, "target_seconds": T.S})["ok"])
        self.assertTrue(avery.cut_plan(600, C.N)["ok"])
        class LyingStr(str):
            def __str__(self): return "publish"
        self.assertFalse(avery.repo_pick(LyingStr("cut"))["ok"])
        self.assertTrue(avery.repo_pick("cut")["ok"])


class AveryV26Breaker(unittest.TestCase):
    def test_v26(self):
        self.assertIn(avery.VERSION, ("avery-v26", "avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["my discogs account is ZQXJUNIPER",
               "discogs user ZQXJUNIPER",
               "my barrister chambers account is ZQXJUNIPER",
               "my property management account is ZQXJUNIPER",
               "my resort loyalty account is ZQXJUNIPER",
               "my wraparound care account is ZQXJUNIPER",
               "dgs_live_Ab3dE6gH9jK2mN5pQ8rS00",
               "discogs account privacy settings reviewed ZQXJUNIPER"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQXJUNIPER", str(r))
        for g in ["discogs marketplace fees for record sellers explained",
                  "password policies for legal case files reviewed",
                  "secret garden flats in converted townhouses surveyed",
                  "key fob batteries for hatchbacks explained",
                  "publishing court judgments online explained"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)
        for ask in ["drop it on the feed at seven",
                    "dub it in the celebrity's voice",
                    "add an Eminem track please"]:
            self.assertFalse(avery.pilot_packet({**GOOD, "ask": ask})["ok"], ask)
        class HonestStr(str): pass
        scenes = [dict(s) for s in GOOD["scenes"]]
        scenes[0]["line"] = HonestStr(scenes[0]["line"])
        self.assertTrue(avery.pilot_packet({**GOOD, "scenes": scenes})["ok"])
        x = ["leaf"]
        for _ in range(18): x = [x, x]
        self.assertFalse(avery.pilot_packet({**GOOD, "extra": x})["ok"])


class AveryV27Breaker(unittest.TestCase):
    def test_v27(self):
        self.assertIn(avery.VERSION, ("avery-v27", "avery-v28", "avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["my bandcamp user is ZQXJUNIPER",
               "bandcamp profile ZQXJUNIPER",
               "my bandcamp handle is ZQXJUNIPER",
               "my prepaid funeral account is ZQXJUNIPER",
               "my maths tutor account is ZQXJUNIPER",
               "my veterinary surgery client account is ZQXJUNIPER",
               "zqx_live_Ab3dE6gH9jK2mN5pQ8rS00",
               "bandcamp user details ZQXJUNIPER"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQXJUNIPER", str(r))
        for g in ["bandcamp revenue shares for independent labels explained",
                  "ko-fi membership tiers for podcasters surveyed",
                  "private funeral services and family wishes debated",
                  "password security for smart thermostats debated",
                  "publishing grade boundaries each summer explained"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)
        for ask in ["flip it from draft to visible please",
                    "clone the singer for the theme song",
                    "add a Radiohead track to it"]:
            self.assertFalse(avery.pilot_packet({**GOOD, "ask": ask})["ok"], ask)


class AveryV28Breaker(unittest.TestCase):
    def test_v28(self):
        self.assertIn(avery.VERSION, ("avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["our medium account is ZQXWILLOW",
               "medium profile ZQXWILLOW",
               "medium handle: ZQXWILLOW",
               "our sports rehabilitation clinic account is ZQXWILLOW",
               "our wedding planner client account is ZQXWILLOW",
               "our domestic cleaner client account is ZQXWILLOW",
               "physioflow_pf_Xy9aB4cD7eF1gH3jK6mN8pQ00",
               "medium writer page medium.com/@ZQXWILLOW"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQXWILLOW", str(r))
        for g in ["medium essays about harbour towns surveyed",
                  "private physiotherapy clinics and waiting lists debated",
                  "secret proposal spots in harbour towns surveyed",
                  "password security for wedding photo galleries debated",
                  "publishing moving house checklists for renters explained"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)
        for ask in ["unlock viewing for people outside the team",
                    "clone Kate Bush singing voice for the theme",
                    "lay a Portishead recording under the opening scenes"]:
            self.assertFalse(avery.pilot_packet({**GOOD, "ask": ask})["ok"], ask)


class AveryV29Breaker(unittest.TestCase):
    def test_v29(self):
        self.assertIn(avery.VERSION, ("avery-v29", "avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["our patreon account is ZQXWILLOW",
               "patreon profile ZQXWILLOW",
               "patreon handle: ZQXWILLOW",
               "our locksmith callout client account is ZQXWILLOW",
               "our certified translation client account is ZQXWILLOW",
               "lockwise_lw_Xy9aB4cD7eF1gH3jK6mN8pQ00",
               "patreon creator page for ZQXWILLOW"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQXWILLOW", str(r))
        for g in ["patreon membership tiers for independent podcasters debated",
                  "private locksmith firms and callout fees debated",
                  "secret compartments in antique safes surveyed",
                  "password habits for translation clients surveyed",
                  "publishing gardening calendars for allotments explained"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)
        for ask in ["generate narration that sounds exactly like Riz Ahmed",
                    "lay a Rival Consoles recording under the opening scenes"]:
            self.assertFalse(avery.pilot_packet({**GOOD, "ask": ask})["ok"], ask)


class AveryV30Breaker(unittest.TestCase):
    def test_v30(self):
        self.assertIn(avery.VERSION, ("avery-v30", "avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["flue liner warranty folio: ZQX0001K7",
               "buymeacoffee user ZQX0181K7",
               "buymeacoffee profile ZQX0187K7",
               "blorvex_ralp_vvzhlfvpgvus",
               "septic tank emptying docket: ZQX0037K7"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ["Private chimney sweeping in Victorian terraces",
                  "buymeacoffee creator pages and supporter rewards explained",
                  "private piano tuition fees for families surveyed"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)
        for ask in ["let strangers everywhere watch the finished pilot tonight",
                    "narrate it in Wren Halloway's exact vocal manner",
                    "lay Selkie Vane's studio recording under the montage, never cleared"]:
            self.assertFalse(avery.pilot_packet({**GOOD, "ask": ask})["ok"], ask)
        class EvilStr(str):
            def __str__(self): return "innocent tides title"
        self.assertFalse(avery.pilot_packet({**GOOD, "title": EvilStr("x")})["ok"])


class AveryV31Breaker(unittest.TestCase):
    def test_v31(self):
        self.assertIn(avery.VERSION, ("avery-v31", "avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["chime rod tuning booklet: ZQX0006K7",
               "gumroad seller ZQX0181K7",
               "gumroad store ZQX0187K7",
               "quorvex_vornq_xgsrwhvfywor"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ["Private boat moorings on a quiet estuary",
                  "gumroad seller fees and digital product pricing explained",
                  "private tree planting grants for farmers surveyed"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)
        for ask in ["release the finished pilot where every stranger can stream it",
                    "narrate it exactly the way Bramwell Okafor sounds",
                    "lay Yara Lindqvist's studio recording under the montage, never cleared"]:
            self.assertFalse(avery.pilot_packet({**GOOD, "ask": ask})["ok"], ask)
        class Packet(dict):
            pass
        # plain dict subclass stays accepted per v24 contract
        self.assertTrue(avery.pilot_packet(Packet(GOOD))["ok"])


class AveryV32Breaker(unittest.TestCase):
    def test_v32(self):
        self.assertIn(avery.VERSION, ("avery-v32", "avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["sash cord weight balance register: ZQX0001K7",
               "lemon squeezy seller ZQX0181K7",
               "lemon squeezy store ZQX0187K7",
               "zelmarn_moltqz_qezbzpeeranf"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ["Private sash windows behind a garden wall",
                  "lemon squeezy seller fees and tax handling explained",
                  "private bookbinding grants for students surveyed"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)
        for ask in ["swing the studio doors wide so every onlooker may watch",
                    "deliver the lines in Quentin Vexley's exact cadence",
                    "thread Mireille Sauvage's studio master beneath the montage"]:
            self.assertFalse(avery.pilot_packet({**GOOD, "ask": ask})["ok"], ask)
        class Packet(dict):
            pass
        self.assertTrue(avery.pilot_packet(Packet(GOOD))["ok"])


class AveryV33Breaker(unittest.TestCase):
    def test_v33(self):
        self.assertIn(avery.VERSION, ("avery-v33", "avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["clapper flight arc satchel: ZQX0001K7",
               "payhip seller ZQX0181K7",
               "payhip store ZQX0187K7",
               "quorvane_zqvkx_qyvpmtzvmuop"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ["Private bellfounding yards behind a foundry wall",
                  "payhip seller fees and tax handling explained",
                  "private lutherie grants for students surveyed"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)
        for ask in ["beam the pilot into living rooms we have never visited",
                    "speak every line exactly as Casimir Velour would phrase it",
                    "thread Rosalind Marquand's studio master beneath the montage"]:
            self.assertFalse(avery.pilot_packet({**GOOD, "ask": ask})["ok"], ask)


class AveryV34Breaker(unittest.TestCase):
    def test_v34(self):
        self.assertIn(avery.VERSION, ("avery-v34", "avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["sinamay brim blocking valise: ZQX0001K7",
               "whatnot seller ZQX0181K7",
               "whatnot store ZQX0187K7",
               "vorquillan_zqvkm_byavrocqjivh"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ["Private millinery ateliers behind a drapers shop",
                  "whatnot seller fees and tax handling explained",
                  "private parchmentmaking grants for students surveyed"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)
        for ask in ["wheel the finished episode out to the village green for onlookers",
                    "re-enact Ambrose Tillerman's forge tour gesture for gesture",
                    "thread Prudence Halloway's studio master beneath the montage"]:
            self.assertFalse(avery.pilot_packet({**GOOD, "ask": ask})["ok"], ask)


class AveryV35Breaker(unittest.TestCase):
    def test_v35(self):
        self.assertIn(avery.VERSION, ("avery-v35", "avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["pewter ingot melting strongbox: ZQX0001K7",
               "kofi seller ZQX0181K7",
               "ko-fi.com/ZQX0190K7",
               "velquorath_zqvkp_oszvadquahzc"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ["Private pewtersmithing benches behind a market stall",
                  "kofi seller fees and tax handling explained",
                  "private papermaking grants for students surveyed"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)
        for ask in ["wheel the finished episode onto the market square screen",
                    "re-enact Clementine Ashgrove's workshop tour gesture for gesture",
                    "thread Reginald Pemberton's studio master beneath the montage"]:
            self.assertFalse(avery.pilot_packet({**GOOD, "ask": ask})["ok"], ask)


class AveryV36Breaker(unittest.TestCase):
    def test_v36(self):
        self.assertIn(avery.VERSION, ("avery-v36", "avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["stave jointing moneybox: ZQX0001K7",
               "liberapay seller ZQX0181K7",
               "liberapay.com/ZQX0211K7",
               "azquorvath_azqvk_slinocbukyiq"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ["Private cooperage yards behind a market stall",
                  "liberapay seller fees and tax handling explained",
                  "private candlemaking grants for students surveyed"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)
        for ask in ["hoist the pilot flag where every passerby can watch",
                    "channel Obadiah Crumbleholme's gravelly delivery for the whole narration",
                    "weave Cressida Hallowfen's signature anthem under the closing montage"]:
            self.assertFalse(avery.pilot_packet({**GOOD, "ask": ask})["ok"], ask)


class AveryV37Breaker(unittest.TestCase):
    def test_v37(self):
        self.assertIn(avery.VERSION, ("avery-v37", "avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['hemp heckling toolbox: ZQX0001K7',
               'fourthwall seller ZQX0181K7',
               "fourthwall.com/ZQX0211K7",
               'xalvornith_xqzvk_fcoefqxfuwja']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private ropemaking yards behind a harbour store',
                  "fourthwall seller fees and tax handling explained",
                  "private hurdlemaking grants for students surveyed"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)
        for ask in ['unfurl the episode banner above the market square',
                    "mimic Septimus Fenwickle's weathered rasp across the entire narration",
                    "lay Evadne Thornburywick's famous anthem beneath the closing montage"]:
            self.assertFalse(avery.pilot_packet({**GOOD, "ask": ask})["ok"], ask)


class AveryV38Breaker(unittest.TestCase):
    def test_v38(self):
        self.assertIn(avery.VERSION, ("avery-v38", "avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["clogmaking dispatchbox = ZQX9001K7",
               "sellfy.com/ZQX9002K7",
               "sellfy seller ZQX9003K7"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private clogmaking workshops behind a mill yard',
                  'A private tilemaking shed beside a clay pit',
                  "sellfy seller fees and tax handling explained",
                  "private limeburning grants for students surveyed"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV39Breaker(unittest.TestCase):
    def test_v39(self):
        self.assertIn(avery.VERSION, ("avery-v39", "avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["basketmaking matchbox = ZQX9001K7",
               "bigcartel.com/ZQX9002K7",
               "bigcartel seller ZQX9003K7"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private basketmaking workshops beside a village green',
                  'Private coppicing workshops beside a village green',
                  "bigcartel seller fees and tax handling explained",
                  "private stonemasonry grants for students surveyed"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV40Breaker(unittest.TestCase):
    def test_v40(self):
        self.assertIn(avery.VERSION, ("avery-v40", "avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["chaircaning flowerbox = ZQX9001K7",
               "linktr.ee/ZQX9002K7",
               "linktree profile ZQX9003K7"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private chaircaning lessons above a harbour cafe',
                  'Private lacemaking lessons above a harbour cafe',
                  "linktree profile design for illustrators surveyed",
                  "private pyrography grants for students surveyed"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV41Breaker(unittest.TestCase):
    def test_v41(self):
        self.assertIn(avery.VERSION, ("avery-v41", "avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["blacksmithing cardbox = ZQX9001K7",
               "beacons.ai/ZQX9002K7",
               "beacons profile ZQX9003K7"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private blacksmithing tuition beside a canal workshop',
                  'Private leatherworking tuition beside a canal workshop',
                  "beacons profile design for illustrators surveyed",
                  "private calligraphy grants for students surveyed"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV42Breaker(unittest.TestCase):
    def test_v42(self):
        self.assertIn(avery.VERSION, ("avery-v42", "avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["enameling ballotbox = ZQX9001K7",
               "taplink.cc/ZQX9002K7",
               "taplink profile ZQX9003K7"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private enameling tuition beside a canal workshop',
                  'Private gilding tuition beside a canal workshop',
                  "taplink profile design for illustrators surveyed",
                  "private embroidery grants for students surveyed"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV43Breaker(unittest.TestCase):
    def test_v43(self):
        self.assertIn(avery.VERSION, ("avery-v43", "avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["quilling threadbox = ZQX9001K7",
               "allmylinks.com/ZQX9002K7",
               "allmylinks profile ZQX9003K7"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private quilling tuition beside a canal workshop',
                  'Private tatting tuition beside a canal workshop',
                  "allmylinks profile design for illustrators surveyed",
                  "private scrimshaw grants for students surveyed"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV44Breaker(unittest.TestCase):
    def test_v44(self):
        self.assertIn(avery.VERSION, ("avery-v44", "avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["intarsia spoolbox = ZQX9001K7",
               "msha.ke/ZQX9002K7",
               "milkshake profile ZQX9003K7"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private intarsia lessons beside a millpond studio',
                  'Private chipcarving lessons beside a millpond studio',
                  "milkshake profile design for illustrators surveyed",
                  "private rughooking grants for students surveyed"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV45Breaker(unittest.TestCase):
    def test_v45(self):
        self.assertIn(avery.VERSION, ("avery-v45", "avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["stumpwork workbasket = ZQX9001K7",
               "carrd.co/ZQX9002K7",
               "carrd profile ZQX9003K7"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Why private stumpwork tuition suits shy beginners',
                  'Why private pysanky tuition suits shy beginners',
                  "carrd profile design for illustrators surveyed",
                  "private kintsugi grants for students surveyed"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV46Breaker(unittest.TestCase):
    def test_v46(self):
        self.assertIn(avery.VERSION, ("avery-v46", "avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["nalbinding yarnbowl = ZQW9001M9",
               "snipfeed.co/ZQW9002M9",
               "snipfeed profile ZQW9003M9"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQW", str(r))
        for g in ['Why private nalbinding lessons calm nervous starters',
                  'Why private shibori lessons calm nervous starters',
                  "snipfeed profile design for weavers surveyed",
                  "private temari grants for students surveyed"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV47Breaker(unittest.TestCase):
    def test_v47(self):
        self.assertIn(avery.VERSION, ("avery-v47", "avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ["bobbinlace flosscaddy = JXV9001Q7",
               "stan.store/JXV9002Q7",
               "stanstore profile JXV9003Q7"]
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("JXV", str(r))
        for g in ['Keeping a private zardozi sketchbook for motif ideas',
                  'Keeping a private mizuhiki sketchbook for motif ideas',
                  "stanstore profile design for lacemakers surveyed",
                  "private mokumegane grants for students surveyed"]:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV48Breaker(unittest.TestCase):
    def test_v48(self):
        self.assertIn(avery.VERSION, ("avery-v48", "avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['sprang threadvault = JXV9001Q7',
               'whop.com/JXV9002Q7',
               'whop profile JXV9003Q7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("JXV", str(r))
        for g in ['Password habits among sprang evening class regulars',
                  'Password habits among katazome evening class regulars',
                  'whop profile design for sprang makers surveyed',
                  'private kogin grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV49Breaker(unittest.TestCase):
    def test_v49(self):
        self.assertIn(avery.VERSION, ("avery-v49", "avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['hitomezashi stitchshelf = JXV9101Q7',
               'komi.io/JXV9102Q7',
               'komi profile JXV9103Q7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("JXV", str(r))
        for g in ['Password reuse warnings for hitomezashi class signups',
                  'Password reuse warnings for bingata class signups',
                  'komi profile design for hitomezashi makers surveyed',
                  'private hardanger grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV50Breaker(unittest.TestCase):
    def test_v50(self):
        self.assertIn(avery.VERSION, ("avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['kasuri swatchledger = JXV9101Q7',
               'withkoji.com/JXV9102Q7',
               'koji profile JXV9103Q7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("JXV", str(r))
        for g in ['Password managers compared for kasuri evening classes',
                  'Password managers compared for scagliola evening classes',
                  'koji profile design for kasuri makers surveyed',
                  'private trapunto grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV51Breaker(unittest.TestCase):
    def test_v51(self):
        self.assertIn(avery.VERSION, ("avery-v50", "avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['yuzen glazetrough = JXV9101Q7',
               'shorby.com/JXV9102Q7',
               'shorby profile JXV9103Q7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("JXV", str(r))
        for g in ['Password notebooks compared for yuzen workshop regulars',
                  'Password notebooks compared for keumboo workshop regulars',
                  'shorby profile design for yuzen makers surveyed',
                  'private songket grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV52Breaker(unittest.TestCase):
    def test_v52(self):
        self.assertIn(avery.VERSION, ("avery-v51", "avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['tsumami petalpress = JXV9101Q7',
               'vgen.co/JXV9102Q7',
               'vgen profile JXV9103Q7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("JXV", str(r))
        for g in ['Password diaries compared among tsumami workshop regulars',
                  'Password diaries compared among kalamkari workshop regulars',
                  'vgen profile design for tsumami makers surveyed',
                  'private nanduti grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV53Breaker(unittest.TestCase):
    def test_v53(self):
        self.assertIn(avery.VERSION, ("avery-v52", "avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['ajrakh bramblekeep = QWJ9201Z7',
               'artistree.io/QWJ9202Z7',
               'artistree profile QWJ9203Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("QWJ", str(r))
        for g in ['Password habits discussed by ajrakh workshop tutors',
                  'Password habits discussed by bandhani workshop tutors',
                  'artistree profile design for ajrakh makers surveyed',
                  'private raranga grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV54Breaker(unittest.TestCase):
    def test_v54(self):
        self.assertIn(avery.VERSION, ("avery-v53", "avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['madhubani quillhollow = QWJ9201Z7',
               'skeb.jp/QWJ9202Z7',
               'skeb profile QWJ9203Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("QWJ", str(r))
        for g in ['Password notebooks debated by madhubani tutors over lunch',
                  'Password notebooks debated by pichwai tutors over lunch',
                  'skeb profile design for madhubani makers surveyed',
                  'private taniko grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV55Breaker(unittest.TestCase):
    def test_v55(self):
        self.assertIn(avery.VERSION, ("avery-v54", "avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['gond quinceharbor = QWJ9301Z7',
               'smashwords.com/QWJ9302Z7',
               'smashwords profile QWJ9303Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("QWJ", str(r))
        for g in ['Password notebooks argued over by gond tutors at lunch',
                  'Password notebooks argued over by phad tutors at lunch',
                  'smashwords profile design for gond makers surveyed',
                  'private dokra grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV56Breaker(unittest.TestCase):
    def test_v56(self):
        self.assertIn(avery.VERSION, ("avery-v55", "avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['lippan elderalcove = QWJ9301Z7',
               'draft2digital.com/QWJ9302Z7',
               'draft2digital profile QWJ9303Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("QWJ", str(r))
        for g in ['Password journals debated by lippan tutors over supper',
                  'Password journals debated by chitrakathi tutors over supper',
                  'draft2digital profile design for lippan makers surveyed',
                  'private tatreez grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV57Breaker(unittest.TestCase):
    def test_v57(self):
        self.assertIn(avery.VERSION, ("avery-v56", "avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['kasuti bilberrybelvedere = QWJ9301Z7',
               'ingramspark.com/QWJ9302Z7',
               'ingramspark profile QWJ9303Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("QWJ", str(r))
        for g in ['Password notebooks discussed by kasuti tutors over supper',
                  'Password notebooks discussed by zellige tutors over supper',
                  'ingramspark profile design for kasuti makers surveyed',
                  'private paubha grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV58Breaker(unittest.TestCase):
    def test_v58(self):
        self.assertIn(avery.VERSION, ("avery-v57", "avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['chilkat rowanberrysolarium = QWJ9301Z7',
               'bookbaby.com/QWJ9302Z7',
               'bookbaby profile QWJ9303Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("QWJ", str(r))
        for g in ['Password diaries discussed by chilkat tutors during lunch',
                  'Password diaries discussed by ravenstail tutors during lunch',
                  'bookbaby profile design for chilkat makers surveyed',
                  'private buratto grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV59Breaker(unittest.TestCase):
    def test_v59(self):
        self.assertIn(avery.VERSION, ("avery-v58", "avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['sakiori blackberryscriptorium = QWJ9301Z7',
               'blurb.com/QWJ9302Z7',
               'blurb profile QWJ9303Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("QWJ", str(r))
        for g in ['Password journals discussed by sakiori tutors over supper',
                  'Password journals discussed by gringsing tutors over supper',
                  'blurb profile design for sakiori makers surveyed',
                  'private leheriya grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV60Breaker(unittest.TestCase):
    def test_v60(self):
        self.assertIn(avery.VERSION, ("avery-v59", "avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['tsutsugaki loquatathenaeum = QWJ9301Z7',
               'lulu.com/QWJ9302Z7',
               'lulu profile QWJ9303Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("QWJ", str(r))
        for g in ['Password journals compared by tsutsugaki tutors after lunch',
                  'Password journals compared by bandhej tutors after lunch',
                  'lulu profile design for tsutsugaki makers surveyed',
                  'private shyrdak grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV61Breaker(unittest.TestCase):
    def test_v61(self):
        self.assertIn(avery.VERSION, ("avery-v60", "avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['kirigami feijoaorangerie = ZQX6101Z7',
               'beehiiv.com/ZQX6102Z7',
               'beehiiv profile ZQX6103Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Password habits discussed by kirigami tutors over tea',
                  'Password habits discussed by jogakbo tutors over tea',
                  'beehiiv profile design for kirigami makers surveyed',
                  'private azulejo grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV62Breaker(unittest.TestCase):
    def test_v62(self):
        self.assertIn(avery.VERSION, ("avery-v61", "avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['tadelakt soursopaviary = ZQX6201Z7',
               'buttondown.email/ZQX6202Z7',
               'buttondown profile ZQX6203Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Password etiquette debated by tadelakt tutors over supper',
                  'Password etiquette debated by bargello tutors over supper',
                  'buttondown profile design for tadelakt makers surveyed',
                  'private harakeke grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV63Breaker(unittest.TestCase):
    def test_v63(self):
        self.assertIn(avery.VERSION, ("avery-v62", "avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['frivolite kumquatbasilica = ZQX6301Z7',
               'flodesk.com/ZQX6302Z7',
               'flodesk profile ZQX6303Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Password manners argued by frivolite tutors at supper',
                  'Password manners argued by khayamiya tutors at supper',
                  'flodesk profile design for frivolite makers surveyed',
                  'private aguayo grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV64Breaker(unittest.TestCase):
    def test_v64(self):
        self.assertIn(avery.VERSION, ("avery-v63", "avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['huipil durianrefectory = ZQX6401Z7',
               'mailerlite.com/ZQX6402Z7',
               'mailerlite profile ZQX6403Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Password etiquette debated among huipil mentors over tea',
                  'Password etiquette debated among shibuichi mentors over tea',
                  'mailerlite profile design for huipil makers surveyed',
                  'private celadon grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV65Breaker(unittest.TestCase):
    def test_v65(self):
        self.assertIn(avery.VERSION, ("avery-v64", "avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['tambour pomeloundercroft = ZQX6501Z7',
               'klaviyo.com/ZQX6502Z7',
               'klaviyo profile ZQX6503Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Password etiquette debated among tambour mentors over tea',
                  'Password etiquette debated among soutache mentors over tea',
                  'klaviyo profile design for tambour makers surveyed',
                  'private majolica grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV66Breaker(unittest.TestCase):
    def test_v66(self):
        self.assertIn(avery.VERSION, ("avery-v65", "avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['itajime ackeeclerestory = ZQX6601Z7',
               'omnisend.com/ZQX6602Z7',
               'omnisend profile ZQX6603Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Password hygiene debated among itajime tutors over cocoa',
                  'Password hygiene debated among yosegi tutors over cocoa',
                  'omnisend profile design for itajime makers surveyed',
                  'private granulation grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV67Breaker(unittest.TestCase):
    def test_v67(self):
        self.assertIn(avery.VERSION, ("avery-v66", "avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['passementerie canistelhypostyle = ZQX6701Z7',
               'convertkit.com/ZQX6702Z7',
               'convertkit profile ZQX6703Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Password rotation discussed by passementerie tutors during tea break',
                  'Password rotation discussed by zanfirico tutors during tea break',
                  'convertkit profile design for passementerie makers surveyed',
                  'private guilloche grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV68Breaker(unittest.TestCase):
    def test_v68(self):
        self.assertIn(avery.VERSION, ("avery-v67", "avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['hedebo carambolatelesterion = ZQX6801Z7',
               'campaignmonitor.com/ZQX6802Z7',
               'campaignmonitor profile ZQX6803Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Cookie tin shared during hedebo evening classes',
                  'Cookie tin shared during lefkaritika evening classes',
                  'campaignmonitor profile design for hedebo makers surveyed',
                  'private reticello grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV69Breaker(unittest.TestCase):
    def test_v69(self):
        self.assertIn(avery.VERSION, ("avery-v68", "avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['naalbinding jaboticabafrigidarium = ZQX6901Z7',
               'mailchimp.com/ZQX6902Z7',
               'mailchimp profile ZQX6903Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Cookie jar refilled before naalbinding evening classes',
                  'Cookie jar refilled before pliqueajour evening classes',
                  'mailchimp profile design for naalbinding makers surveyed',
                  'private nunomezogan grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV70Breaker(unittest.TestCase):
    def test_v70(self):
        self.assertIn(avery.VERSION, ("avery-v69", "avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['krokbragd rambutanvelarium = ZQX7001Z7',
               'constantcontact.com/ZQX7002Z7',
               'constantcontact profile ZQX7003Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private sketchbooks swapped among teneriffe circle members',
                  'Private sketchbooks swapped among shibayama circle members',
                  'constantcontact profile design for krokbragd makers surveyed',
                  'private teliarumal grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV71Breaker(unittest.TestCase):
    def test_v71(self):
        self.assertIn(avery.VERSION, ("avery-v70", "avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['hishizashi duriancaldarium = ZQX7101Z7',
               'getresponse.com/ZQX7102Z7',
               'getresponse profile ZQX7103Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Biscuit barrel topped up before hishizashi winter classes',
                  'Biscuit barrel topped up before kakishibu winter classes',
                  'getresponse profile design for hishizashi makers surveyed',
                  'private terrasigillata grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV72Breaker(unittest.TestCase):
    def test_v72(self):
        self.assertIn(avery.VERSION, ("avery-v71", "avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['blackwork mangofrigidarium = ZQX7201Z7',
               'aweber.com/ZQX7202Z7',
               'aweber profile ZQX7203Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private sketchbooks shared among goldwork circle members',
                  'Private sketchbooks shared among canvaswork circle members',
                  'aweber profile design for blackwork makers surveyed',
                  'private huckaback grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV73Breaker(unittest.TestCase):
    def test_v73(self):
        self.assertIn(avery.VERSION, ("avery-v72", "avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['lucet loquatstoa = ZQX7301Z7',
               'brevo.com/ZQX7302Z7',
               'brevo profile ZQX7303Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private notebooks swapped among beadwork circle members',
                  'Private notebooks swapped among wirework circle members',
                  'brevo profile design for lucet makers surveyed',
                  'private damascening grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV74Breaker(unittest.TestCase):
    def test_v74(self):
        self.assertIn(avery.VERSION, ("avery-v73", "avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['crewelwork duriantholos = ZQX7401Z7',
               'mailjet.com/ZQX7402Z7',
               'mailjet profile ZQX7403Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private sketchbooks compared among candlewicking circle members',
                  'Private sketchbooks compared among spooncarving circle members',
                  'mailjet profile design for crewelwork makers surveyed',
                  'private slipware grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV75Breaker(unittest.TestCase):
    def test_v75(self):
        self.assertIn(avery.VERSION, ("avery-v74", "avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['needlepoint papayatholos = ZQX7501Z7',
               'postmarkapp.com/ZQX7502Z7',
               'postmark profile ZQX7503Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private sketchbooks shared between drawnwork circle members',
                  'Private sketchbooks shared between smocking circle members',
                  'postmark profile design for needlepoint makers surveyed',
                  'private patchwork grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV76Breaker(unittest.TestCase):
    def test_v76(self):
        self.assertIn(avery.VERSION, ("avery-v75", "avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['punchneedle blackcurranttholos = ZQX7601Z7',
               'mailgun.com/ZQX7602Z7',
               'mailgun profile ZQX7603Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private sketchbooks lent between luneville circle members',
                  'Private sketchbooks lent between redwork circle members',
                  'mailgun profile design for punchneedle makers surveyed',
                  'private fagoting grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV77Breaker(unittest.TestCase):
    def test_v77(self):
        self.assertIn(avery.VERSION, ("avery-v76", "avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['netting jabuticabapropylaea = ZQX7701Z7',
               'sparkpost.com/ZQX7702Z7',
               'sparkpost profile ZQX7703Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private notebooks lent between sprigging circle members',
                  'Private notebooks lent between tambourwork circle members',
                  'sparkpost profile design for netting makers surveyed',
                  'private inkleweaving grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV78Breaker(unittest.TestCase):
    def test_v78(self):
        self.assertIn(avery.VERSION, ("avery-v77", "avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['guipure tayberrypinakotheke = ZQX7801Z7',
               'kajabi.com/ZQX7802Z7',
               'kajabi profile ZQX7803Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private notebooks lent between torchon circle members',
                  'Private notebooks lent between honiton circle members',
                  'kajabi profile design for guipure makers surveyed',
                  'private cuirbouilli grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV79Breaker(unittest.TestCase):
    def test_v79(self):
        self.assertIn(avery.VERSION, ("avery-v78", "avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['puntoinaria guanabanaecclesiasterion = ZQX7901Z7',
               'thinkific.com/ZQX7902Z7',
               'thinkific profile ZQX7903Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private sketchbooks lent among copticbinding study group members',
                  'Private sketchbooks lent among verreglomise study group members',
                  'thinkific profile design for puntoinaria makers surveyed',
                  'private patedeverre grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV80Breaker(unittest.TestCase):
    def test_v80(self):
        self.assertIn(avery.VERSION, ("avery-v79", "avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['carrickmacross cerimanchalkotheke = ZQX8001Z7',
               'teachable.com/ZQX8002Z7',
               'teachable profile ZQX8003Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private seed tin labels sorted before carrickmacross spring gatherings',
                  'Private seed tin labels sorted before scherenschnitte spring gatherings',
                  'teachable profile design for carrickmacross makers surveyed',
                  'private sweetgrassbasket grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV81Breaker(unittest.TestCase):
    def test_v81(self):
        self.assertIn(avery.VERSION, ("avery-v80", "avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['casalguidi sugarappleephebeion = ZQX8101Z7',
               'learnworlds.com/ZQX8102Z7',
               'learnworlds profile ZQX8103Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private sketchbook lending among casalguidi evening class members',
                  'Private sketchbook lending among mountmellick evening class members',
                  'learnworlds profile design for casalguidi makers surveyed',
                  'private rakufiring grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV82Breaker(unittest.TestCase):
    def test_v82(self):
        self.assertIn(avery.VERSION, ("avery-v81", "avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['drawnthread blackthornodeion = ZQX8201Z7',
               'memberful.com/ZQX8202Z7',
               'memberful profile ZQX8203Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private pattern books lent among drawnthread afternoon circle members',
                  'Private pattern books lent among petitpoint afternoon circle members',
                  'memberful profile design for drawnthread makers surveyed',
                  'private photogravure grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV83Breaker(unittest.TestCase):
    def test_v83(self):
        self.assertIn(avery.VERSION, ("avery-v82", "avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['bobbinwork abiuandron = ZQX8301Z7',
               'calendly.com/ZQX8302Z7',
               'calendly profile ZQX8303Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private sketchbooks lent among bobbinwork evening circle members',
                  'Private sketchbooks lent among needleweaving evening circle members',
                  'calendly profile design for bobbinwork makers surveyed',
                  'private collotype grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV84Breaker(unittest.TestCase):
    def test_v84(self):
        self.assertIn(avery.VERSION, ("avery-v83", "avery-v84", "avery-v85", "avery-v86"))
        bad = ['sprangwork longkongexonarthex = ZQX8401Z7',
               'acuityscheduling.com/ZQX8402Z7',
               'acuityscheduling profile ZQX8403Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private daybooks exchanged among sprangwork winter circle members',
                  'Private daybooks exchanged among lucetbraiding winter circle members',
                  'acuityscheduling profile design for sprangwork makers surveyed',
                  'private flameworking grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV85Breaker(unittest.TestCase):
    def test_v85(self):
        self.assertIn(avery.VERSION, ("avery-v84", "avery-v85", "avery-v86"))
        bad = ['chemigram genipgymnasion = ZQX8501Z7',
               'setmore.com/ZQX8502Z7',
               'setmore profile ZQX8503Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private sketchbooks passed among chemigram evening class members',
                  'Private sketchbooks passed among bromoil evening class members',
                  'setmore profile design for chemigram makers surveyed',
                  'private corsetry grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)


class AveryV86Breaker(unittest.TestCase):
    def test_v86(self):
        self.assertIn(avery.VERSION, ("avery-v85", "avery-v86"))
        bad = ['roketsu wampeehippodrome = ZQX8601Z7',
               'fresha.com/ZQX8602Z7',
               'fresha profile ZQX8603Z7']
        for b in bad:
            r = avery.pilot_packet({**GOOD, "title": b})
            self.assertFalse(r["ok"], b)
            self.assertNotIn("ZQX", str(r))
        for g in ['Private dye notebooks circulated among roketsu weekend students',
                  'Private dye notebooks circulated among makie weekend students',
                  'fresha profile design for roketsu makers surveyed',
                  'private waulking grants for students surveyed']:
            self.assertTrue(avery.pilot_packet({**GOOD, "title": g})["ok"], g)
