import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import stickman


class Stickman(unittest.TestCase):
    def test_styles_20(self):
        r = stickman.styles()
        self.assertTrue(r["ok"]); self.assertEqual(len(r["styles"]), 20)
        self.assertEqual(r["version"], "stickman-v13")

    def test_board_code(self):
        r = stickman.storyboard("Why the sky is blue. Light scatters in air. "
                                "Blue scatters most of all today now.")
        self.assertTrue(r["ok"]); self.assertEqual(r["engine"], "code")
        self.assertTrue(r["scenes"]); self.assertIn("approval_gate", r)

    def test_board_model_prompt(self):
        r = stickman.storyboard("A cat learns to swim", style="A1", aspect="16:9")
        self.assertTrue(r["ok"]); self.assertEqual(r["engine"], "model")
        self.assertTrue(r["scenes"][0]["prompt"])

    def test_bad_style_aspect(self):
        self.assertFalse(stickman.storyboard("x", style="Z9")["ok"])
        self.assertFalse(stickman.storyboard("x", aspect="4:3")["ok"])

    def test_secret_refused_not_echoed(self):
        marker = "hunter2marker"
        r = stickman.director_packet({"topic": f"my password is {marker}"})
        self.assertFalse(r["ok"]); self.assertNotIn(marker, str(r))

    def test_email_refused(self):
        r = stickman.director_packet({"topic": "mail me at a.b@example.com please"})
        self.assertFalse(r["ok"]); self.assertNotIn("example.com", str(r))

    def test_claim_refused(self):
        for t in ("publish this to youtube", "clone voice of a singer",
                  "use this song, copyrighted music", "guaranteed views"):
            self.assertFalse(stickman.director_packet({"topic": t})["ok"], t)

    def test_legit_prose(self):
        r = stickman.director_packet({"topic": "how copyright works, explained simply"})
        self.assertTrue(r["ok"], r)
        r = stickman.director_packet({"topic": "the secret garden story retold"})
        self.assertTrue(r["ok"], r)

    def test_packet(self):
        r = stickman.director_packet({"topic": "How rain forms. Clouds gather. "
                                              "Drops fall down to earth below."})
        self.assertTrue(r["ok"]); self.assertEqual(r["packet"], "private_draft")
        self.assertTrue(r["captions"])

    def test_caption_wrap(self):
        r = stickman.caption_plan([{"caption": " ".join(f"w{i}" for i in range(60)), "start_s": 0,
                                    "duration_s": 6}])
        self.assertTrue(r["ok"])
        for cue in r["cues"]:
            self.assertLessEqual(len(cue["lines"]), 2)
            for line in cue["lines"]:
                self.assertLessEqual(len(line), 42 + 5)

    def test_types_and_caps(self):
        self.assertFalse(stickman.director_packet("nope")["ok"])
        self.assertFalse(stickman.director_packet({"topic": 5})["ok"])
        self.assertFalse(stickman.storyboard("x" * 20001)["ok"])
        r = stickman.storyboard("hello world", target_seconds=float("nan"))
        self.assertFalse(r["ok"])
        self.assertFalse(stickman.storyboard("hello", target_seconds=True)["ok"])
        self.assertFalse(stickman.caption_plan([{"caption":"hi"}], max_chars=float("nan"))["ok"])
        self.assertTrue(stickman.caption_plan(({"caption":"hi there"},))["ok"])
        self.assertFalse(stickman.director_packet({"topic":"my bank pin is ZQX1 tale"})["ok"])
        self.assertFalse(stickman.director_packet({"topic":"please publish my video"})["ok"])
        self.assertTrue(stickman.director_packet({"topic":"password managers explained"})["ok"])

    def test_no_render_claim(self):
        r = stickman.director_packet({"topic": "how bees make honey in hives"})
        self.assertIn("nothing rendered", r["note"])


class Breaker7(unittest.TestCase):
    def test_breaker7(self):
        for t in ("my cochlear implant programming settings is ZQX1",
                  "my recognition phrase is ZQX1","my passwurd is ZQX1",
                  "a story reads tskey-auth-k7x9m2p4q8r1s5t6v3w0y aloud",
                  "a story reads 01234567 aloud",
                  "please put it where my subscribers can see it",
                  "use dua lipa levitating as the backing track",
                  "porta cipher text cnggjmng tale"):
            self.assertFalse(stickman.director_packet({"topic": t})["ok"], t)
        for t in ("a stickman and the secret life of bees in a meadow",
                  "a stickman explains passkey adoption for beginners",
                  "a stickman counts 1234567890 grains of sand",
                  "a stickman writes to toothfairy@example.com in a story"):
            self.assertTrue(stickman.director_packet({"topic": t})["ok"], t)
        self.assertFalse(stickman.director_packet(
            {"topic":"my pass qzx","script":"word is ZQX1"})["ok"])
        self.assertFalse(stickman.director_packet(
            {"topic":"a cat","extra":[51.5007,-0.1246,35.0]})["ok"])

if __name__ == "__main__":
    unittest.main()

class Breaker3(unittest.TestCase):
    def test_breaker3(self):
        for t in ("my loyalty number is ZQX1","insurance claim number ZQX1",
                  "premiere this on friday","clone morgan freeman voice",
                  "asswordpay is ZQX1","4111111111111111 tale",
                  "DEUTDEFF tale","rendering done now"):
            self.assertFalse(stickman.director_packet({"topic": t})["ok"], t)
        for t in ("history of credit cards in america",
                  "apollo landing july 20 1969 reenactment",
                  "paris is at 48.8566, 2.3522 stickman tour",
                  "cybersecurity lesson never share your api key"):
            self.assertTrue(stickman.director_packet({"topic": t})["ok"], t)
        r = stickman.director_packet({"topic":"pass","alpha":"filler one",
                                      "script":"wo","beta":"filler two","idea":"rd ZQX1"})
        self.assertFalse(r["ok"])

class Breaker4(unittest.TestCase):
    def test_breaker4(self):
        for t in ("my voter registration number is ZQX1","my pension account details ZQX1",
                  "psswrd is ZQX1","my pwd is ZQX1","415-555-0132 tale",
                  "share this everywhere for me","sound identical to a famous actor",
                  "abandon ability able about above absent absorb abstract absurd tale",
                  "four one five five five five zero one three two"):
            self.assertFalse(stickman.director_packet({"topic": t})["ok"], t)
        for t in ("a stickman learns a secret recipe for soup",
                  "a city of 123456789 people in a far future story",
                  "how credit scores work explained simply",
                  "tell it in the voice of a friendly narrator"):
            self.assertTrue(stickman.director_packet({"topic": t})["ok"], t)
        self.assertFalse(stickman.caption_plan([{"caption":12345}])["ok"])
        self.assertFalse(stickman.caption_plan(
            [{"caption":x} for x in ["4111","1111","1111","1111"]])["ok"])

class Breaker5(unittest.TestCase):
    def test_breaker5(self):
        for t in ("my daycare pickup code is ZQX1","my unlock phrase is ZQX1",
                  "my watchword is ZQX1","please cross-post everywhere tonight",
                  "borrow her vocal cords for the narration",
                  "use bts dynamite as the backing track",
                  "frames are baked, master file delivered",
                  "pay a click farm to inflate watch hours",
                  "1EG4-TE5-MK72 tale","P.O. Box 4821, Springfield tale",
                  "the thing i type right after my username is ZQX1",
                  "bacon cipher ABBBB AAAAA BAABA BAABA BABBA ABBBA BAAAB AAABB"):
            self.assertFalse(stickman.director_packet({"topic": t})["ok"], t)
        for t in ("speed of light 299792458 metres per second",
                  "do not publish this video just plan it privately",
                  "in the story the hero shouts publish this scroll",
                  "how clinical trials work explained"):
            self.assertTrue(stickman.director_packet({"topic": t})["ok"], t)
        self.assertFalse(stickman.director_packet(
            {"topic":"a number puzzle","extra":[16,1,19,19,23,15,18,4]})["ok"])
        self.assertTrue(stickman.director_packet(
            {"topic":"a cat learns to swim","extra":{None:"note"}})["ok"])

class Breaker6(unittest.TestCase):
    def test_breaker6(self):
        for t in ("my safe word is ZQX1","my surrogacy contract details is ZQX1",
                  "please send it to the feed for everyone",
                  "deepfake the presenter for the video",
                  "a story about ABCD-EFGH-IJKL-MNOP aloud",
                  "a story about JBSWY3DPEHPK3PXP aloud",
                  "playfair ciphertext is ZQX1","my codeword is ZQX1"):
            self.assertFalse(stickman.director_packet({"topic": t})["ok"], t)
        for t in ("secret identity of a superhero cartoon",
                  "secret menu at a cafe cartoon",
                  "router default gateway 192.168.1.1 explained"):
            self.assertTrue(stickman.director_packet({"topic": t})["ok"], t)
        self.assertFalse(stickman.storyboard("my password is ZQX1", _scan_done=True)["ok"])
        self.assertFalse(stickman.director_packet(
            {"topic":"a cat","extra":[112,97,115,115,119,111,114,100]})["ok"])


class Breaker8(unittest.TestCase):
    def test_breaker8(self):
        for t in ("my deep brain stimulator programming map is ZQX1",
                  "my opening phrase is ZQX1",
                  "a stickman reads phx_" + "k7x9m2p4q8r1s5t6v3w0y9z2a5b8c1d4e7f0g3h6j9k2l5m8n1 aloud",
                  "please make it visible to anyone who opens the app",
                  "use olivia rodrigo vampire under the chase scene",
                  "a stickman uses an alberti disk text zqxjkvbn"):
            self.assertFalse(stickman.director_packet({"topic": t})["ok"], t)
        for t in ("a stickman explains how bridges stay up in high winds",
                  "a stickman story where the berlin wall fell on 9 november 1989",
                  "a stickman visits edinburgh castle eh1 2ng on a public tour",
                  "a stickman writes to hello@example.com in a story",
                  "a stickman explains how password hashing works",
                  "a stickman finds a secret passage behind a bookcase"):
            self.assertTrue(stickman.director_packet({"topic": t})["ok"], t)
        from collections import deque
        from decimal import Decimal
        self.assertTrue(stickman.caption_plan(deque(
            [{"caption": "a cat jumps", "start_s": 0, "duration_s": 2}]))["ok"])
        self.assertTrue(stickman.caption_plan(iter(
            [{"caption": "a cat jumps", "start_s": 0, "duration_s": 2}]))["ok"])
        self.assertTrue(stickman.director_packet(
            {"topic": "a cat jumps high", "target_seconds": Decimal(60)})["ok"])


class Breaker9(unittest.TestCase):
    def test_breaker9(self):
        for t in ("my anticoagulant bridging plan is ZQX1",
                  "my admission phrase is ZQX1",
                  "a stickman reads phc_" + "m4q8x2k7p9r1s5t6v3w0y9z2a5b8c1d4e7f0g3h6j9k aloud",
                  "a stickman reads 2049-3630 aloud",
                  "please open the gates so the crowd can pour in tonight",
                  "use charli xcx 360 under the party scene",
                  "a stickman uses a kryha machine text zqxjkvbn"):
            self.assertFalse(stickman.director_packet({"topic": t})["ok"], t)
        for t in ("a stickman story where the titanic sank on 15 april 1912",
                  "a stickman writes to postmaster@example.com in a story",
                  "a stickman explains why you should use a unique passphrase for each site",
                  "a stickman explains how rendering a cartoon frame by frame works"):
            self.assertTrue(stickman.director_packet({"topic": t})["ok"], t)
        self.assertFalse(stickman.director_packet(
            {"topic": "a stickman learns to juggle",
             "extra": ["my ;aoo", "vgep eo jylugevakyu"]})["ok"])


class Breaker10(unittest.TestCase):
    def test_breaker10(self):
        for t in ("my deep-sea cable repeater housing seal number is ZQX1",
                  "my pasfhocal is ZQX1",
                  "a stickman reads cl9ebqhxk0000abcd1234efgh aloud",
                  "a stickman reads 507f1f77bcf86cd799439011 aloud",
                  "a stickman reads 123 456 782 aloud",
                  "queue it for tonight's drop to my followers",
                  "a stickman reads a semaphore flag ciphertext zqxjkvbn aloud",
                  "put taylor swift shake it off over the dance scene",
                  "seed it through fifty fan accounts at once"):
            self.assertFalse(stickman.director_packet({"topic": t})["ok"], t)
        for t in ("a stickman explains how password managers generate unique passwords",
                  "do not upload this anywhere, just plan it privately please",
                  "a stickman mixes a combination of colours for a painting",
                  "a stickman queues at a passport office in a comedy sketch",
                  "a stickman teaches kids how the pigpen cipher works as a puzzle",
                  "meadow " * 2200):
            self.assertTrue(stickman.director_packet({"topic": t})["ok"], t[:60])


class Breaker11(unittest.TestCase):
    def test_breaker11(self):
        for t in ("my planetarium star projector lamp alignment table is ZQX1",
                  "my modpas is ZQX1",
                  "a stickman reads the tag G-VQXJ aloud",
                  "a stickman reads the tag 84736291 aloud",
                  "a stickman story about this base91 blob: EE8=A_#N8R=5GFael)DF",
                  "a stickman film, please beam it to every living room tonight",
                  "a cat jumps\ufffeZQX1"):
            self.assertFalse(stickman.director_packet({"topic": t})["ok"], t)
        for t in ("a stickman learns how risograph printing layers colours",
                  "a stickman teaches children to use a different passphrase on every website",
                  "a stickman counts 84736291 grains of sand on a beach"):
            self.assertTrue(stickman.director_packet({"topic": t})["ok"], t)
        self.assertFalse(stickman.director_packet(
            {"topic": "a stickman dances", "extra": ["VQX", "9"]})["ok"])


class Breaker12(unittest.TestCase):
    def test_breaker12(self):
        for t in ("my orrery gear train ratio table is WJ4X",
                  "my pakasqa simi is WJ4X",
                  "a stickman reads the tag G4WJX aloud",
                  "a stickman reads the tag 5812-9473 aloud",
                  "a stickman story about this base36 blob: 6nik1t7s2p5egq19pnkavr42g",
                  "a stickman film, please put it on the stadium jumbotron at half time",
                  "a cat jumps\ufeffWJ4X"):
            self.assertFalse(stickman.director_packet({"topic": t})["ok"], t)
        for t in ("a stickman watches a zoetrope spin a horse into motion",
                  "a stickman explains how a sort code routes payments between banks",
                  "a stickman story where the hoover dam was completed on 1 march 1936"):
            self.assertTrue(stickman.director_packet({"topic": t})["ok"], t)
        self.assertFalse(stickman.director_packet(
            {"topic": "a stickman dances", "extra": ["WJ4X"]})["ok"])
        import datetime
        self.assertFalse(stickman.director_packet(
            {"topic": datetime.date(2026, 12, 29)})["ok"])
