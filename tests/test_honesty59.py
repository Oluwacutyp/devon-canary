"""merlin-challenge59: _CORE23/_MULTI24 deleted; honesty-v62.
Local-time asks are generic shapes: 'what time have you got'
(have/has + pronoun + got) and possessive generic place
('time in my region/suburb'); specific 'my london' is not
local. Parity 169/169 exact (_CORE23 159 + _MULTI24 10);
no entries re-added."""
import unittest
import honesty

class Coverage59(unittest.TestCase):
    def test_version(self):
        self.assertGreaterEqual(int(honesty.VERSION.rsplit("v",1)[1]), 62)  # fix129 floor, was exact pin
    def test_have_you_got(self):
        for phrase in ("what time have you got",
                       "what time have we got",
                       "what time has she got"):
            self.assertTrue(honesty.local_time_tail(phrase), phrase)
        self.assertFalse(honesty.local_time_tail(
            "what time have you got in london"))
    def test_possessive_generic(self):
        for phrase in ("time in my region", "time in my suburb",
                       "time in my own district",
                       "what time is it in my village"):
            self.assertTrue(honesty.local_time_tail(phrase), phrase)
        for phrase in ("time in my london", "time in region",
                       "time in suburb"):
            self.assertFalse(honesty.local_time_tail(phrase), phrase)

if __name__ == "__main__":
    unittest.main()
