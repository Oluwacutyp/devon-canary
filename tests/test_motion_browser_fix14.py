import unittest
import app
import motion

class Fix14(unittest.TestCase):
    def test_motion_legit_titles(self):
        for raw in ["Password: A Love Story", "Password: The User Guide",
                    "Passwordless: The Future of Login", "token: symbol"]:
            self.assertEqual(motion._clean(raw), raw, raw)
    def test_motion_still_redacts(self):
        for raw, bad in [("password: pure darkness", "darkness"),
                         ("token: correct horse battery", "correct"),
                         ("token: serenity", "serenity"),
                         ("password: alpha bravo", "bravo")]:
            self.assertNotIn(bad, motion._clean(raw), raw)
    def test_browser_legit_preserved(self):
        for s in ["chapter one two three four",
                  "The secret garden is a famous novel for children.",
                  "banana orange purple silver golden today",
                  "banana orange purple silver today",
                  "banana orange purple silver is the secret sauce",
                  "password is incorrect please try again",
                  "name,age,city,country,language",
                  "real content here today now"]:
            self.assertEqual(app._desplit_redact(s), s, s)
    def test_browser_still_redacts(self):
        for s, bad in [("banana orange purple silver", "banana"),
                       ("banana orange purple silver golden", "banana"),
                       ("lantern cobalt marble willow falcon today", "lantern"),
                       ("secret is banana orange purple silver", "banana"),
                       ("marble canyon velvet harbor", "marble")]:
            self.assertNotIn(bad, app._desplit_redact(s), s)
if __name__ == "__main__":
    unittest.main()
