"""fix39: Pages mirror must carry the current shell, sanitized shim."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
MIRROR = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")


class PagesMirrorFix39(unittest.TestCase):
    def test_current_shell_markers(self):
        for marker in ('id="stopbtn"', 'id="queuebar"', 'id="datepill"',
                       "doorSend(", 'data-mirror-shim',
                       'href="manifest.webmanifest"', 'href="icon.svg"',
                       "(free mirror)"):
            self.assertIn(marker, MIRROR)

    def test_shim_sanitized(self):
        self.assertIn('"session": "mirror-local"', MIRROR)
        # no billing wording / session-shaped seed value in the shim
        shim = MIRROR[MIRROR.find("data-mirror-shim"):]
        shim = shim[:shim.find("</script>")]
        self.assertNotIn("billing", shim.lower())
        self.assertIsNone(re.search(r'"session": "[A-Za-z0-9_-]{16,}\.', shim))


if __name__ == "__main__":
    unittest.main()
