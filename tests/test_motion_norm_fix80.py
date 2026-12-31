import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import motion

LEGIT = [
    'the password manager is great for families',
    'the token economy is fascinating to study',
    'the secret garden is popular with visitors',
    'the password policy is excellent for teams',
    'naïve Bayes classifier notes for the study group',
    'teacher notes for the study group',
    'lecture models for the study group',
    'whispers welcome nearby',
    'résumé writing workshop on Tuesday evening',
]
SECRET = [
    ('whispers FakeHeads nearby', 'FakeHeads'),
    ('murmurs hunter2secret nearby', 'hunter2secret'),
    ('recites Fake44Heads within', 'Fake44Heads'),
    ('whisper FakeHeads beside the garden gate', 'FakeHeads'),
    ('password hint is darkness', 'darkness'),
    ('password manager is FakeHeads', 'FakeHeads'),
    ('darkness for the study group', 'darkness'),
    ('classifier FakeHeads for the study group', 'FakeHeads'),
    ('password is hunter2secret', 'hunter2secret'),
]

class Fix80(unittest.TestCase):
    def test_legit_normalization_kept(self):
        for raw in LEGIT:
            self.assertEqual(raw, motion._clean(raw), raw)
    def test_secret_normalization_refused(self):
        for raw, bad in SECRET:
            self.assertNotIn(bad, motion._clean(raw), raw)
    def test_js_mirror_present(self):
        self.assertIn('fix80', motion.MOTION_JS)
        self.assertNotIn('(?-i:', motion.MOTION_JS)

if __name__ == '__main__':
    unittest.main()
