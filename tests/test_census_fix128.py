import pathlib, unittest

TESTS = pathlib.Path(__file__).resolve().parent
BROKEN = 'sw=SRC[SRC.index("const C='


class CensusFix128(unittest.TestCase):
    """Constitution SW-extraction cluster (fix128).

    Capability-real13 factored SW_JS into generated joins, so
    slicing raw app.py text for the service worker yields Python
    fragments (triple-quote literals) and node --check fails on
    garbage, not on the real SW. fix102 repaired constitution
    77-99 to parse the resolved SWGEN; 34-76 and 100-106 kept
    the broken extraction (50 files, census fail cluster).
    """

    def _constitution(self):
        return sorted(TESTS.glob('test_web_constitution*.py'))

    def test_no_broken_sw_extraction(self):
        bad = [f.name for f in self._constitution()
               if BROKEN in f.read_text(errors='replace')]
        self.assertEqual(bad, [])

    def test_no_raw_src_slice_or_count(self):
        # SRC is raw app.py + resolved shell + SW appended, so
        # slicing/counting SRC hits factored Python fragments
        # and doubles shell strings. Resolved SHELLGEN only.
        bad = [f.name for f in self._constitution()
               if 'SRC.index(' in f.read_text(errors='replace')
               or 'SRC.count(' in f.read_text(errors='replace')]
        self.assertEqual(bad, [])

    def test_swgen_resolved_where_sw_parsed(self):
        missing = []
        for f in self._constitution():
            text = f.read_text(errors='replace')
            if 'sw=SWGEN' in text and 'SWGEN=' not in text:
                missing.append(f.name)
        self.assertEqual(missing, [])
        users = [f.name for f in self._constitution()
                 if 'sw=SWGEN' in f.read_text(errors='replace')]
        # 23 repaired by fix102 + 50 repaired by fix128
        self.assertGreaterEqual(len(users), 73)


if __name__ == '__main__':
    unittest.main()
