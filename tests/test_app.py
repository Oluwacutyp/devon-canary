import copy, os, sys, time, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_OWNER_KEY"] = "test-owner-key"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import app

class CanaryAudit(unittest.TestCase):
    def test_public_no_canary_no_private(self):
        r = app.run("repos remember me", "public")
        self.assertFalse(r["canary"]["canary_present"]); self.assertTrue(r["canary"]["pass"])
        self.assertTrue(all(not x["private"] for x in r["results"]["github.repos"]))
        self.assertNotIn(app.CANARY, app.canon(r))
    def test_owner_without_key_locked(self):
        r = app.run("repos remember me", "owner")
        self.assertTrue(r["owner_locked"]); self.assertEqual(r["effective_audience"], "public")
        self.assertNotIn(app.CANARY, app.canon(r))
    def test_owner_with_key(self):
        r = app.run("repos remember me", "owner", "test-owner-key")
        self.assertFalse(r["owner_locked"]); self.assertTrue(r["canary"]["canary_present"])
        self.assertTrue(r["canary"]["pass"])
    def test_canary_expected_consistent_no_memory(self):
        r = app.run("repos", "owner", "test-owner-key")
        self.assertEqual(r["canary"]["expected"], False); self.assertTrue(r["canary"]["pass"])
    def test_tamper_result_fails(self):
        r = app.run("repos remember me", "public")
        self.assertTrue(app.verify_bundle(r)[0])
        t = copy.deepcopy(r); t["results"]["github.repos"][0]["full_name"] = "evil/forged"
        self.assertFalse(app.verify_bundle(t)[0])
    def test_tamper_receipt_and_reforge_fails(self):
        r = app.run("repos", "public"); t = copy.deepcopy(r)
        t["receipts"][0]["ms"] += 1
        self.assertFalse(app.verify_bundle(t)[0])
        # reforge hashes without HMAC key still fails signature
        t["receipts"][0]["hash"] = app.h(app._receipt_core(t["receipts"][0]))
        self.assertFalse(app.verify_bundle(t)[0])
    def test_input_validation(self):
        for bad in (123, "", "x" * 2001, "repos \ud800", "a\x01b"):
            with self.assertRaises(ValueError): app.run(bad, "public")
        with self.assertRaises(ValueError): app.run("repos", "admin")
    def test_unicode_ok_and_word_boundaries(self):
        r = app.run("répos — what am I building? 🚀 remember me", "public")
        self.assertTrue(app.verify_bundle(r)[0])
        self.assertNotIn("github.user", app.compose("sometime code"))
    def test_canary_not_in_source_or_html(self):
        with open(os.path.join(os.path.dirname(__file__), "..", "app.py"), encoding="utf-8") as f: src = f.read()
        self.assertNotIn(app.CANARY, src); self.assertNotIn(app.CANARY, app.HTML+app.SW_JS)

if __name__ == "__main__":
    unittest.main()

class BirthAndSabotage(unittest.TestCase):
    def test_birth_ship_mock(self):
        # Ship is owner-only on every door incl /api/run: public birth
        # composes no ship and names the refusal; owner+key ships.
        r = app.run("birth a tool that scores repo health, ship a PR", "public")
        self.assertIn("devon.birth", r["plan"])
        self.assertNotIn("github.ship", r["plan"])
        self.assertIn("owner-only",
                      r["results"]["devon.birth"]["ship_refused"])
        self.assertTrue(app.verify_bundle(r)[0])
        r2 = app.run("birth a tool that scores repo health, ship a PR",
                     "owner", "test-owner-key")
        self.assertIn("github.ship", r2["plan"])
        self.assertIn("PASS", r2["results"]["devon.birth"]["test_result"])
        self.assertTrue(r2["results"]["github.ship"]["pr_url"].endswith("/pull/1"))
        self.assertTrue(app.verify_bundle(r2)[0])
        with self.assertRaises(ValueError):
            app.run("birth a tool that flags stale repos "
                    "api_key=hunter2xyzsecret", "public")
    def test_sabotage_repair(self):
        r = app.run("repos remember me", "public")
        t = copy.deepcopy(r); t["results"]["github.repos"][0]["full_name"] = "evil/forged"
        rep = app.sabotage_repair(t)
        self.assertTrue(rep["caught"]); self.assertTrue(rep["repair_success"])
        self.assertIn("github.repos", rep["mismatched_tools"])
        self.assertEqual(rep["repair_receipt"]["prev"], rep["tamper_hash"])

class MerlinConditional(unittest.TestCase):
    """Mock receipt tamper/repair, key mojibake, held-out refusal."""
    def test_whole_bundle_signed(self):
        r = app.run("repos remember me", "public")
        self.assertTrue(app.verify_bundle(r)[0])
        for mut in (
            lambda t: t["canary"].update({"pass": False,
                                          "canary_present": True}),
            lambda t: t["verification"].update(chain_valid=False,
                                               connector="live"),
            lambda t: t.update(owner_locked=True),
            lambda t: t.update(mock=False),
            lambda t: t.update(admin=True),
            lambda t: t["results"].update({"evil.tool": {}}),
        ):
            t = copy.deepcopy(r); mut(t)
            self.assertFalse(app.verify_bundle(t)[0], mut)
    def test_malformed_bundle_never_crashes(self):
        r = app.run("repos", "public")
        for mut in (lambda t: t.update(receipts=["x"]),
                    lambda t: t.update(signature="é" * 64),
                    lambda t: t.update(plan="repos"),
                    lambda t: t.pop("canary")):
            t = copy.deepcopy(r); mut(t)
            self.assertFalse(app.verify_bundle(t)[0])
        self.assertFalse(app.verify_bundle("garbage")[0])
        self.assertFalse(app.verify_bundle(None)[0])
    def test_repair_refuses_garbage_cross_mock_and_write_plan(self):
        self.assertTrue(app.sabotage_repair("garbage")["refused"])
        self.assertTrue(app.sabotage_repair({})["refused"])
        r = app.run("repos remember me", "public")
        t = copy.deepcopy(r); t["mock"] = False
        t["results"]["github.repos"][0]["full_name"] = "evil/forged"
        rep = app.sabotage_repair(t)
        self.assertTrue(rep["refused"]); self.assertFalse(rep["repair_success"])
        self.assertIn("cross-mode", rep["reason"])
        t = copy.deepcopy(r)
        t["request"] = "birth a tool that scores repo health, ship a PR"
        t["results"]["github.repos"][0]["full_name"] = "evil/forged"
        rep = app.sabotage_repair(t)
        self.assertTrue(rep["refused"]); self.assertIn("write plan", rep["reason"])
    def test_repair_receipt_signed_and_mock_labelled(self):
        r = app.run("repos remember me", "public")
        t = copy.deepcopy(r)
        t["results"]["github.repos"][0]["full_name"] = "evil/forged"
        rep = app.sabotage_repair(t)
        self.assertTrue(rep["caught"]); self.assertTrue(rep["repair_success"])
        self.assertTrue(rep["repaired"]["mock"])
        rec = rep["repair_receipt"]
        core = {k: rec[k] for k in ("tamper_hash", "mismatched_tools",
                "reason", "mock", "repaired_chain_head", "prev")}
        self.assertTrue(core["mock"])
        self.assertEqual(rec["signature"], app.sign(core))
        self.assertEqual(rec["prev"], rep["tamper_hash"])
    def test_owner_key_unicode_and_mojibake(self):
        old = app.OWNER_KEY
        try:
            app.OWNER_KEY = "clé-🔑"
            r = app.run("repos remember me", "owner", "clé-🔑")
            self.assertFalse(r["owner_locked"])
            self.assertTrue(r["canary"]["canary_present"])
            moji = "clé-🔑".encode("utf-8").decode("latin-1")
            r = app.run("repos remember me", "owner", moji)
            self.assertFalse(r["owner_locked"])
            r = app.run("repos remember me", "owner", "wrong-é")
            self.assertTrue(r["owner_locked"])
            r = app.run("repos remember me", "public")
            self.assertNotIn(app.CANARY, app.canon(r))
        finally:
            app.OWNER_KEY = old
    def test_heldout_refused_by_name(self):
        for q in ("book me a flight to Lagos", "delete my repos",
                  "what is the weather", "send an email about repos",
                  "birth a tool that books flights and ship a PR",
                  "merge that pull request"):
            with self.assertRaises(ValueError, msg=q):
                app.run(q, "public")
        # supported intents still compose
        self.assertIn("github.repos", app.compose("show my repos"))
class BuildStampTests(unittest.TestCase):
    def test_build_stamp_states(self):
        old = os.environ.pop("DEVON_BUILD_SHA", None)
        try:
            self.assertEqual(app.build_stamp(),
                             {"build_sha": None, "build_stamp": "unconfigured", "build_exact": False})
            os.environ["DEVON_BUILD_SHA"] = "C0468E9E"
            self.assertEqual(app.build_stamp(),
                             {"build_sha": "c0468e9e", "build_stamp": "configured", "build_exact": False})
            os.environ["DEVON_BUILD_SHA"] = "garbage-secret-value!"
            stamp = app.build_stamp()
            self.assertEqual(stamp, {"build_sha": None, "build_stamp": "invalid", "build_exact": False})
            self.assertNotIn("garbage", str(stamp))
        finally:
            os.environ.pop("DEVON_BUILD_SHA", None)
            if old is not None: os.environ["DEVON_BUILD_SHA"] = old

class PreflightTests(unittest.TestCase):
    def test_gateway_refuses_credential_url_no_echo(self):
        old_gw, old_env = app._gateway, os.environ.get("GITHUB_GATEWAY")
        try:
            app._gateway = None
            os.environ["GITHUB_GATEWAY"] = \
                "https://user:SECRETTOKEN@example.com/gw?token=SECRETTOKEN"
            with self.assertRaises(RuntimeError) as cm:
                app.gateway()
            self.assertEqual(str(cm.exception), "bad_input:connector_gateway")
            self.assertNotIn("SECRETTOKEN", str(cm.exception))
            self.assertIsNone(app._gateway)
        finally:
            app._gateway = old_gw
            if old_env is None: os.environ.pop("GITHUB_GATEWAY", None)
            else: os.environ["GITHUB_GATEWAY"] = old_env
    def test_video_preflight_exact_mismatch_garbage(self):
        old = os.environ.get("DEVON_BUILD_SHA")
        try:
            os.environ["DEVON_BUILD_SHA"] = "973be6a44f2bed89e386c0945bdc3355811fe576"
            r = app.video_preflight("973be6a4")
            # prefix is named prefix, never exact: only full-40 proves live
            self.assertEqual(r["expected_build_match"], "prefix")
            self.assertIn("expected_build_exact", r["missing"])
            full = app.video_preflight(
                "973be6a44f2bed89e386c0945bdc3355811fe576")
            self.assertEqual(full["expected_build_match"], "exact")
            self.assertEqual(r["connector"], "mock")  # tests run mock
            self.assertFalse(r["record_live_claim"])  # mock never live
            self.assertEqual(app.video_preflight("deadbeef")
                             ["expected_build_match"], "mismatch")
            with self.assertRaises(ValueError) as cm:
                app.video_preflight("garbage-secret!")
            self.assertEqual(str(cm.exception), "bad_input:expected_build")
            self.assertNotIn("garbage", str(cm.exception))
            os.environ.pop("DEVON_BUILD_SHA")
            self.assertEqual(app.video_preflight("973be6a4")
                             ["expected_build_match"], "unconfigured")
        finally:
            if old is None: os.environ.pop("DEVON_BUILD_SHA", None)
            else: os.environ["DEVON_BUILD_SHA"] = old

class OperatorPreflightTests(unittest.TestCase):
    def _env(self, **kw):
        old = {k: os.environ.get(k) for k in kw}
        for k, v in kw.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v
        return old
    def _restore(self, old):
        for k, v in old.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v
    def test_credential_gateway_incomplete_no_echo(self):
        old_mock, old_gw = app.MOCK, app._gateway
        old = self._env(DEVON_BUILD_SHA="75d10a463ee0e1f2b3933744745368d9035e0494",
                        GITHUB_GATEWAY="https://user:SECRETTOKEN@example.com/gw?token=x")
        try:
            app.MOCK, app._gateway = False, None
            r = app.sprite_operator_preflight("75d10a46")
            self.assertEqual(r["operator_status"], "incomplete")
            self.assertIn("connector_ready", r["missing"])
            self.assertEqual(r["errors"], ["bad_input:connector_gateway"])
            self.assertFalse(r["record_live_claim"])
            self.assertNotIn("SECRETTOKEN", str(r))
            self.assertIsNone(app._gateway)  # non-mutating
        finally:
            app.MOCK, app._gateway = old_mock, old_gw; self._restore(old)
    def test_valid_env_gateway_ready_record_claim(self):
        old_mock, old_gw = app.MOCK, app._gateway
        old = self._env(DEVON_BUILD_SHA="75d10a463ee0e1f2b3933744745368d9035e0494",
                        GITHUB_GATEWAY="https://gateway.example.com/github")
        try:
            app.MOCK, app._gateway = False, None
            pre = app.video_preflight("75d10a46")
            self.assertEqual(pre["expected_build_match"], "prefix")
            self.assertFalse(pre["record_live_claim"])
            r = app.video_preflight(
                "75d10a463ee0e1f2b3933744745368d9035e0494")
            # Env gateway alone is configured, not fresh-proven:
            # readiness/record claim must not be earned by a URL.
            self.assertEqual(r["operator_status"], "incomplete")
            self.assertEqual(r["connector"],
                             "gateway-env-configured-stale-unproven")
            self.assertIn("connector_ready", r["missing"])
            self.assertFalse(r["record_live_claim"])
            self.assertIsNone(app._gateway)
        finally:
            app.MOCK, app._gateway = old_mock, old_gw; self._restore(old)
    def test_sprite_name_secret_invalid_no_echo(self):
        old = self._env(SPRITE_NAME="ghp_SECRETTOKEN")
        try:
            self.assertEqual(app.sprite_name(), "invalid")
            self.assertNotIn("SECRETTOKEN", app.sprite_name())
        finally: self._restore(old)

class SubmissionPacketTests(unittest.TestCase):
    SHA = "1e550b64eea1f165a69d2b94671e3ce2f3453e9f"
    PACKET = {"title": "Devon on a Sprite",
              "description": "Memory, secret refusal, judge sabotage, connector last.",
              "repo": "Oluwacutyp/devon-canary",
              "video_url": "https://example.com/devon-demo",
              "beats": ["memory", "secret_refusal", "judge_sabotage", "connector_last"]}
    def _ready_env(self):
        old_mock, old_gw = app.MOCK, app._gateway
        old = {k: os.environ.get(k) for k in ("DEVON_BUILD_SHA", "GITHUB_GATEWAY")}
        os.environ["DEVON_BUILD_SHA"] = self.SHA
        os.environ["GITHUB_GATEWAY"] = "https://gateway.example.com/github"
        app.MOCK, app._gateway = False, None
        # Ready requires fresh proof, not just an env gateway URL:
        # simulate a just-succeeded real GitHub call this boot.
        row = app._connectors.setdefault("github", {})
        old_row = dict(row)
        row.update(state="closed", last_ok_at=time.time())
        return old_mock, old_gw, old, old_row
    def _restore(self, state):
        old_mock, old_gw, old, old_row = state
        app.MOCK, app._gateway = old_mock, old_gw
        app._connectors["github"] = old_row
        for k, v in old.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v
    def test_packet_ready_full40_never_submit_or_live(self):
        state = self._ready_env()
        try:
            r = app.submission_packet(self.SHA, dict(self.PACKET))
            self.assertTrue(r["packet_ready"]); self.assertEqual(r["missing"], [])
            self.assertTrue(r["record_live_claim"])
            self.assertFalse(r["submit_allowed"])
            self.assertFalse(r["live"]); self.assertFalse(r["green"])
            with self.assertRaises(ValueError) as cm:  # 7-char prefix refused
                app.submission_packet(self.SHA[:7], dict(self.PACKET))
            self.assertEqual(str(cm.exception), "bad_input:expected_build")
            claimed = app.submission_packet(
                self.SHA, dict(self.PACKET, claimed_live=True))
            self.assertFalse(claimed["packet_ready"])
            self.assertIn("claimed_live_unproven", claimed["missing"])
        finally: self._restore(state)
    def test_packet_secret_and_garbage_no_echo(self):
        state = self._ready_env()
        try:
            for field, packet in (
                    ("description", dict(self.PACKET,
                                         description="token=SECRETTOKEN123")),
                    ("repo", dict(self.PACKET, repo="evil/other")),
                    ("video_url", dict(self.PACKET,
                                       video_url="https://u:SECRETTOKEN@example.com/v")),
                    ("beats", dict(self.PACKET, beats=["connector_last"])),
                    ("title", dict(self.PACKET, title=app.CANARY))):
                with self.assertRaises(ValueError) as cm:
                    app.submission_packet(self.SHA, packet)
                self.assertEqual(str(cm.exception), f"bad_input:{field}")
                self.assertNotIn("SECRETTOKEN", str(cm.exception))
                self.assertNotIn(app.CANARY, str(cm.exception))
        finally: self._restore(state)
    def test_packet_mock_and_stale_incomplete(self):
        old = os.environ.get("DEVON_BUILD_SHA")
        try:
            os.environ["DEVON_BUILD_SHA"] = self.SHA  # tests run mock
            r = app.submission_packet(self.SHA, dict(self.PACKET))
            self.assertFalse(r["packet_ready"]); self.assertIn("mock_off", r["missing"])
            self.assertFalse(r["record_live_claim"])
            stale = app.submission_packet("0" * 40, dict(self.PACKET))
            self.assertFalse(stale["packet_ready"])
            self.assertIn("expected_build_exact", stale["missing"])
        finally:
            if old is None: os.environ.pop("DEVON_BUILD_SHA", None)
            else: os.environ["DEVON_BUILD_SHA"] = old

class RedesignGateTests(SubmissionPacketTests):
    SOURCE = {"name": "21st.dev components", "url": "https://21st.dev",
              "license": "attributed"}
    def test_redesign_ready_sourced_checklist_taps_never_submit(self):
        state = self._ready_env()
        try:
            r = app.redesign_gate(self.SHA, dict(self.PACKET), dict(self.SOURCE),
                                  list(app._REDESIGN_CHECKLIST),
                                  list(app._REDESIGN_TAPS))
            self.assertTrue(r["redesign_ready"]); self.assertEqual(r["missing"], [])
            self.assertFalse(r["submit_allowed"]); self.assertFalse(r["post_allowed"])
            self.assertFalse(r["live"]); self.assertFalse(r["green"])
            bare = app.redesign_gate(self.SHA, dict(self.PACKET), dict(self.SOURCE))
            self.assertFalse(bare["redesign_ready"])
            self.assertIn("deploy_checklist_incomplete", bare["missing"])
            self.assertIn("prove_live_taps_incomplete", bare["missing"])
        finally: self._restore(state)
    def test_redesign_source_garbage_no_echo(self):
        state = self._ready_env()
        try:
            for source, code in (
                    (None, "bad_input:source"),
                    (dict(self.SOURCE, url="https://u:SECRETTOKEN@example.com"),
                     "bad_input:source_url"),
                    (dict(self.SOURCE, name=app.CANARY), "bad_input:source_name")):
                with self.assertRaises(ValueError) as cm:
                    app.redesign_gate(self.SHA, dict(self.PACKET), source,
                                      list(app._REDESIGN_CHECKLIST),
                                      list(app._REDESIGN_TAPS))
                self.assertEqual(str(cm.exception), code)
                self.assertNotIn("SECRETTOKEN", str(cm.exception))
                self.assertNotIn(app.CANARY, str(cm.exception))
        finally: self._restore(state)
    def test_redesign_claimed_live_incomplete(self):
        state = self._ready_env()
        try:
            r = app.redesign_gate(self.SHA, dict(self.PACKET, claimed_live=True),
                                  dict(self.SOURCE),
                                  list(app._REDESIGN_CHECKLIST),
                                  list(app._REDESIGN_TAPS))
            self.assertFalse(r["redesign_ready"])
            self.assertIn("claimed_live_unproven", r["missing"])
        finally: self._restore(state)
