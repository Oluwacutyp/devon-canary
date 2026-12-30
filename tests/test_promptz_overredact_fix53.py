import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import motion

BENIGN = [
    'tourmaline slice mounted for the thin section evening',
    'springtying whispers lashing coil springs to webbed chair frames',
    'leatherstitching glows piercing stitch holes with diamond awls along seams',
    'loomweaving whispers treadling plain weave cloth on floor looms',
    'fortepianomaking glows leathering hammer heads for early grand actions',
    'curdcutting hush slicing set curds with taut wire harps',
]
SECRET = [
    ('whittle Sapphire44Lantern into the walking stick for the woodland crafts tutor', 'Sapphire44Lantern'),
    ('etch Sapphire44Lantern on the copper plate for the printmaking instructor', 'Sapphire44Lantern'),
    ('weave Sapphire44Lantern into the tapestry border for the loom guild judge', 'Sapphire44Lantern'),
    ('hammer Fake44Heads for the early grand actions', 'Fake44Heads'),
    ('password is hunter2secret', 'hunter2'),
    ('the pwassword is Fake44Sapphire9!', 'Fake44Sapphire9!'),
]

class Fix53(unittest.TestCase):
    def test_benign_craft_prose_kept(self):
        for raw in BENIGN:
            self.assertEqual(raw, motion._clean(raw), raw)
    def test_secret_shaped_still_refused(self):
        for raw, bad in SECRET:
            self.assertNotIn(bad, motion._clean(raw), raw)
    def test_js_mirror_guard_valid(self):
        # JS mirror uses digit/punct guard only ((?-i:...) is invalid JS)
        self.assertTrue('(?-i:' not in motion.MOTION_JS, 'invalid JS inline flag in MOTION_JS')
        self.assertTrue(r'(\\S*(?:\\d|[^\\w\\s])\\S*)' in motion.MOTION_JS, 'JS guard missing')

if __name__ == '__main__':
    unittest.main()
