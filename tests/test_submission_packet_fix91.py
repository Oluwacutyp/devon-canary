import pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
class PacketHonesty(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packet = (ROOT/'docs/SUBMISSION-PACKET.md').read_text()
        cls.recorded = (ROOT/'docs/RECORDED-DEMO.md').read_text()
    def test_submit_gate_false(self):
        self.assertIn('submit_allowed: false', self.packet)
        self.assertIn('live: false', self.packet)
    def test_fill_placeholders_kept(self):
        self.assertIn('<FILL:exact-landed-main-full-40>', self.packet)
    def test_refresh_audit_present(self):
        self.assertIn('Refresh audit (fix91', self.packet)
        self.assertIn('2b7ec125c56f678c20107528bb50e22a6f814e25', self.packet)
    def test_gap_recomputed_named(self):
        self.assertIn('10 commits ahead', self.packet)
        self.assertIn('live gap unmeasurable', self.packet)
    def test_no_live_or_submitted_claim(self):
        for bad in ('live-proven at', 'has been submitted'):
            self.assertNotIn(bad, self.packet)
        self.assertIn('NOT LIVE / NOT SUBMITTED', self.recorded)
    def test_fixes_landed_not_live(self):
        self.assertIn('fix90', self.packet)
        self.assertIn('Landed ≠ live', self.packet)
if __name__ == '__main__':
    unittest.main()
