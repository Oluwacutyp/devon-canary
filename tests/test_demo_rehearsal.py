import copy, importlib.util, pathlib, unittest

P = pathlib.Path(__file__).resolve().parent.parent / "tools" / "demo_rehearsal.py"
spec = importlib.util.spec_from_file_location("demo_rehearsal", P)
dr = importlib.util.module_from_spec(spec); spec.loader.exec_module(dr)


class DemoRehearsal(unittest.TestCase):
    def test_run_passes_but_never_ready_or_live(self):
        r = dr.run()
        self.assertEqual(r["verdict"], "rehearsal_pass")
        self.assertIs(r["demo_ready"], False)
        self.assertIs(r["live_proven"], False)
        self.assertTrue(60 <= r["storyboard_total_s"] <= 90)

    def test_storyboard_gap_caught(self):
        beats = copy.deepcopy(dr.STORYBOARD); beats[1]["start_s"] += 5
        self.assertTrue(dr.validate_storyboard(beats))

    def test_storyboard_overrun_caught(self):
        beats = copy.deepcopy(dr.STORYBOARD); beats[-1]["end_s"] = 120
        self.assertTrue(any("outside_60_90" in e
                            for e in dr.validate_storyboard(beats)))

    def test_mock_claiming_proof_caught(self):
        mocks = dr.connector_dry_run(); mocks[0]["counts_as_proof"] = True
        self.assertTrue(dr.validate_mocks(mocks))
        mocks = dr.connector_dry_run(); mocks[1]["label"] = "fresh"
        self.assertTrue(dr.validate_mocks(mocks))

    def test_operator_gate_cases(self):
        summary, errs = dr.operator_checks()
        self.assertEqual(errs, [])
        self.assertEqual(summary["billing_402"]["verdict"], "blocked_billing")
        for s in summary.values():
            self.assertIs(s["demo_ready"], False)
            self.assertEqual(s["stages_run"], 0)


if __name__ == "__main__":
    unittest.main()
