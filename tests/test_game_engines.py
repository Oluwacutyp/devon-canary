"""Lane H game engines: Orb Drop physics arcade (mined shapes, original code).

Server-authoritative deterministic physics: seed + drop position in,
trajectory + bin + payout out. Client only animates what the server ran.
"""
import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
import gamefx


class PhysicsCore(unittest.TestCase):
    def test_deterministic_same_seed_same_run(self):
        a = gamefx.simulate_orb(seed=12345, drop_x=0.5)
        b = gamefx.simulate_orb(seed=12345, drop_x=0.5)
        self.assertEqual(a, b)
        c = gamefx.simulate_orb(seed=999, drop_x=0.5)
        self.assertNotEqual(a["trajectory"], c["trajectory"])

    def test_orb_lands_in_a_bin_with_trajectory_and_peg_hits(self):
        for seed in range(20):
            r = gamefx.simulate_orb(seed=seed, drop_x=0.1 + 0.04 * seed)
            self.assertIn(r["bin"], range(gamefx.BINS))
            self.assertEqual(r["mult"], gamefx.BIN_MULTS[r["bin"]])
            self.assertGreater(len(r["trajectory"]), 30)
            self.assertLess(len(r["trajectory"]), 900)
            self.assertGreaterEqual(len(r["hits"]), 3, "orb must bounce off pegs")
            for x, y in r["trajectory"]:
                self.assertGreaterEqual(x, 0); self.assertLessEqual(x, gamefx.W)
                self.assertGreaterEqual(y, 0); self.assertLessEqual(y, gamefx.H)
            # final point sits in the claimed bin
            fx = r["trajectory"][-1][0]
            self.assertEqual(int(fx // (gamefx.W / gamefx.BINS)), r["bin"])

    def test_drop_position_matters_and_is_clamped(self):
        left = [gamefx.simulate_orb(seed=s, drop_x=0.02)["bin"] for s in range(30)]
        right = [gamefx.simulate_orb(seed=s, drop_x=0.98)["bin"] for s in range(30)]
        self.assertLess(sum(left) / len(left), sum(right) / len(right))
        r = gamefx.simulate_orb(seed=1, drop_x=5.0)  # clamped, never crashes
        self.assertIn(r["bin"], range(gamefx.BINS))

    def test_honest_rtp_below_one_above_floor(self):
        rtp = gamefx.empirical_rtp(samples=400)
        self.assertGreater(rtp, 0.70)
        self.assertLess(rtp, 1.0, "house edge must be real, not a coin fountain")

    def test_board_spec_for_client(self):
        spec = gamefx.board_spec()
        self.assertEqual(spec["bins"], gamefx.BINS)
        self.assertEqual(len(spec["mults"]), gamefx.BINS)
        self.assertGreater(len(spec["pegs"]), 20)
        self.assertEqual(spec["mults"], list(reversed(spec["mults"])),
                         "paytable symmetric")


class OrbWalletFlow(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE):
            os.remove(app.HOME_FILE)
        # deterministic route only: chat("hi") takes the brain path (~3min)
        self.sid = app.chat("/game")["state"]["session"]

    def test_drop_via_api_moves_wallet_exactly_and_persists(self):
        before = app.personal_state(self.sid)["wallet"]
        r = app.game_action("orb_drop", self.sid, bet=100, num=50)
        orb = r["state"]["game"]["orb"]
        self.assertEqual(orb["bet"], 100)
        self.assertIn(orb["bin"], range(gamefx.BINS))
        self.assertEqual(orb["win"], int(100 * orb["mult"]))
        self.assertEqual(r["state"]["wallet"], before - 100 + orb["win"])
        self.assertGreater(len(orb["trajectory"]), 30)
        st = app.personal_state(self.sid)
        self.assertEqual(st["game"]["orb"]["bin"], orb["bin"])

    def test_drop_refuses_over_cap_and_over_wallet(self):
        r = app.game_action("orb_drop", self.sid, bet=10 ** 9, num=50)
        self.assertIn("cap", r["reply"].lower() + "wallet")

    def test_chat_command_orb(self):
        r = app.chat("orb 50", self.sid)
        self.assertIn("Orb", r["reply"])
        self.assertIn("bin", r["reply"].lower())

    def test_hub_lists_orb(self):
        r = app.chat("/game", self.sid)
        self.assertIn("Orb", r["reply"])


class Surface(unittest.TestCase):
    def test_arcade_canvas_sound_particles_glow_markers(self):
        html = app.HTML
        for marker in ("orb-canvas", "orb-drop", "orb-bet", "orb-mute",
                       "gamefx-v1", "requestAnimationFrame",
                       "prefers-reduced-motion"):
            self.assertIn(marker, html, marker)

    def test_no_heavy_engine_deps_vendored(self):
        html = app.HTML.lower()
        for dep in ("three.js", "babylon", "pixijs", "phaser", "matter-js",
                    "rapier", "howler", "tone.js", "cdn."):
            self.assertNotIn(dep, html, dep)

    def test_status_marker(self):
        self.assertIn("orb", gamefx.gamefx_status())


if __name__ == "__main__":
    unittest.main()
