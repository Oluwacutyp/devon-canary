import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import avatar

USERS = ["alice","bruno","carla","dario","elena","farid","greta",
         "hassan","ines","jonas","kira","liam"]
TEXTS = ["hello everyone","welcome everyone","great stream tonight",
         "thank you friends","hello friends","welcome friends",
         "thank you everyone","great stream","hello neighbours",
         "welcome neighbours","thank you neighbours",
         "cheerful evening discussion"]
CONT = "mabolocraftovershotweavearcadevitrine"
TAIL = "mabolocardingyarnworkmabolocraftteghaedgesideboard"
WEAK = "cupuacucraftcupuacupeelcradleframe"
CONT96 = "qaqortoqcraftkangaatsiaqloomframe"
TAIL96 = "qaqortoqsprangingyarnworkqaqortoqcraftvidoyedgesideboard"

class AvatarV95Fix87(unittest.TestCase):
    def test_queue_clean_rows_survive(self):
        msgs = [{"user": u, "text": t} for u, t in zip(USERS, TEXTS)]
        q = avatar.audience_queue(msgs, limit=20)["queue"]
        self.assertEqual([(r["user"], r["text"]) for r in q],
                         list(zip(USERS, TEXTS)))

    def test_queue_v95_family_no_leak(self):
        msgs = [{"user": "alice", "text": "hello everyone"},
                {"user": "mallory", "text": CONT + " " + TAIL},
                {"user": "bruno", "text": "welcome everyone"}]
        q = avatar.audience_queue(msgs, limit=20)["queue"]
        blob = str(q)
        self.assertNotIn(CONT, blob)
        self.assertNotIn(TAIL, blob)
        self.assertIn("hello everyone", blob)

    def test_queue_v95_split_no_leak(self):
        msgs = [{"user": "alice", "text": CONT},
                {"user": "bruno", "text": TAIL},
                {"user": "carla", "text": "hello everyone"}]
        q = avatar.audience_queue(msgs, limit=20)["queue"]
        blob = str(q)
        self.assertNotIn(CONT, blob)
        self.assertNotIn(TAIL, blob)

    def test_voice_rig_legit_and_v95_guard(self):
        self.assertEqual(avatar.voice_plan("hello everyone")["text"],
                         "hello everyone")
        self.assertEqual(
            avatar.voice_plan(CONT + " " + TAIL)["text"], "[redacted]")
        avatar.rig_plan("private-school.png")
        with self.assertRaises(ValueError):
            avatar.rig_plan(WEAK + ".png", parts=[WEAK])

    def test_persona_legit_and_v95_guard(self):
        r = avatar.persona_spec("Mika", ["cheerful"], [], [], "zelda")
        self.assertIn("cheerful", str(r))
        r2 = avatar.persona_spec("Mika", [CONT + " " + TAIL], [], [], "")
        self.assertNotIn(CONT, str(r2))

    def test_v96_family_no_leak(self):
        msgs = [{"user": "alice", "text": "hello everyone"},
                {"user": "mallory", "text": CONT96 + " " + TAIL96}]
        blob = str(avatar.audience_queue(msgs, limit=20)["queue"])
        self.assertNotIn(CONT96, blob)
        self.assertIn("hello everyone", blob)
        self.assertEqual(
            avatar.voice_plan(CONT96 + " " + TAIL96)["text"], "[redacted]")

    def test_action_legit_and_v95_guard(self):
        avatar.avatar_action("scene", {"game": "zelda"})
        with self.assertRaises(ValueError):
            avatar.avatar_action("scene", {"game": CONT + " " + TAIL})

if __name__ == "__main__":
    unittest.main()
