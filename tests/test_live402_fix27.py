"""fix27: live 402 root-cause closure (code-side).

Live evidence 2026-12-30: GET / and /health on the pinned Sprite
host both HTTP 402 billing_blocked / payment_method_required /
billing_status TRIAL_ENDED (Fly $1 trial used up; org admin must
add a card). That gate is a hand step, never code. Code-side
defects fixed here: operator gate dressed 402 as generic
blocked_build_stamp, /health probe 404ed, garbage PORT crashed
boot, README claimed "Live demo" while billing-blocked.
"""
import importlib.util
import io
import os
import pathlib
import sys
import unittest
import urllib.error

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import app  # noqa: E402


def _operator():
    spec = importlib.util.spec_from_file_location(
        "devon_operator_fix27", ROOT / "tools" / "operator.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Live402Fix27(unittest.TestCase):
    def test_operator_402_named_billing_blocked_zero_stages(self):
        op = _operator()

        def opener(req, timeout=30):
            raise urllib.error.HTTPError(
                req.full_url, 402, "Payment Required", {},
                io.BytesIO(b'{"error":"billing_blocked"}'))

        r = op.run_operator(
            "https://devon-canary-camdj.sprites.app",
            "a" * 40, opener=opener)
        self.assertEqual(r["verdict"], "blocked_billing")
        self.assertIn("billing_blocked", r["demo_blockers"])
        self.assertTrue(all(s["verdict"] == "not_run"
                            for s in r["stages"]))
        self.assertFalse(r["demo_ready"])
        self.assertFalse(r["live_proven"])

    def test_health_alias_and_port_guard(self):
        src = (ROOT / "app.py").read_text()
        self.assertIn('path in ("/health", "/healthz")', src)
        self.assertEqual(app._port("8080"), 8080)
        self.assertEqual(app._port("garbage"), 8080)
        self.assertEqual(app._port("0"), 8080)
        self.assertEqual(app._port("99999"), 8080)
        self.assertEqual(app._port(""), 8080)
        self.assertEqual(app._port(None), 8080)

    def test_readme_live_claim_honest_while_billing_blocked(self):
        readme = (ROOT / "README.md").read_text()
        head = "\n".join(readme.splitlines()[:8])
        self.assertNotIn("**Live demo:**", head)
        self.assertIn("hosting-gate blocked", head)  # fix30 generic gate wording
        self.assertIn("402", head)


if __name__ == "__main__":
    unittest.main()
