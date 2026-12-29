import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import callauth as ca


class Assess(unittest.TestCase):
    def test_high_risk_never_verdict(self):
        r = ca.assess_signals({"lip_sync_mismatch": 1,
                               "face_boundary_artifact": 1,
                               "audio_voice_mismatch": 1,
                               "refuses_liveness": True})
        self.assertEqual(r["band"], "high_synthetic_risk")
        self.assertIsNone(r["is_fake"])
        self.assertIsNone(r["verdict"])
        self.assertFalse(r["detection_claim"])
        self.assertFalse(r["model_run"])

    def test_thin_coverage_inconclusive(self):
        r = ca.assess_signals({"eye_reflection_mismatch": 1})
        self.assertEqual(r["band"], "inconclusive")

    def test_real_leaning_low(self):
        # Caller assertions alone never reach low (breaker v7).
        r = ca.assess_signals({"callback_verified": 1,
                               "known_device": 1,
                               "liveness_passed": 1,
                               "provenance_signed": 1})
        self.assertEqual(r["band"], "mixed_signals")
        sig = {k: 0 for k, v in ca.SIGNALS.items() if v[0] > 0}
        sig.update(callback_verified=1, known_device=1,
                   liveness_passed=1, provenance_signed=1)
        r = ca.assess_signals(sig)
        self.assertIsNone(r["is_real"])

    def test_strength_guards(self):
        for bad in ({"lip_sync_mismatch": 2}, {"lip_sync_mismatch": -1},
                    {"lip_sync_mismatch": float("nan")},
                    {"lip_sync_mismatch": "yes"}, {}, {"unknown_x": 1}):
            with self.assertRaises(ValueError):
                ca.assess_signals(bad)

    def test_unknown_ignored_named(self):
        r = ca.assess_signals({"lip_sync_mismatch": 1, "vibes": 1})
        self.assertEqual(r["ignored_signal_count"], 1)


class ConsentProvenance(unittest.TestCase):
    def test_clone_needs_expiry_and_strict_bool(self):
        with self.assertRaises(ValueError):
            ca.consent_record("Peace", "clone_voice", True)
        with self.assertRaises(ValueError):
            ca.consent_record("Peace", "record", "yes")
        r = ca.consent_record("Peace", "clone_voice", True, 30)
        self.assertFalse(r["clone_allowed"])
        self.assertTrue(r["consent_asserted"])
        self.assertFalse(r["identity_verified"])

    def test_provenance_digest_not_signature(self):
        h = hashlib.sha256(b"x").hexdigest()
        r = ca.provenance_manifest("Devon", "callauth", True, h,
                                   ["recorded", "disclosed"])
        self.assertFalse(r["signed"])
        self.assertFalse(r["signer_authenticity"])
        self.assertEqual(len(r["manifest_digest"]), 64)
        with self.assertRaises(ValueError):
            ca.provenance_manifest("Devon", "t", True, "nothex")


class Liveness(unittest.TestCase):
    def test_round_trip_and_replay(self):
        c = ca.liveness_challenge("x9Kq2mZ7pL4wR8tN")
        consumed = []
        r = ca.check_liveness("x9Kq2mZ7pL4wR8tN", c["actions"],
                              c["say_phrase"], 30, consumed)
        self.assertTrue(r["passed"])
        self.assertFalse(r["identity_proven"])
        r2 = ca.check_liveness("x9Kq2mZ7pL4wR8tN", c["actions"],
                               c["say_phrase"], 30, consumed)
        self.assertFalse(r2["passed"])

    def test_wrong_order_phrase_timing(self):
        c = ca.liveness_challenge("Q7wZ2xK9mP4rT8vN")
        for actions, phrase, elapsed in (
                (list(reversed(c["actions"])), c["say_phrase"], 30),
                (c["actions"], "0 0 0 0", 30),
                (c["actions"], "room " + c["say_phrase"] + " ok", 30),
                (c["actions"], c["say_phrase"], 9999),
                (c["actions"], c["say_phrase"], 0.000001)):
            self.assertFalse(ca.check_liveness(
                "Q7wZ2xK9mP4rT8vN", actions, phrase, elapsed,
                [])["passed"])
        with self.assertRaises(ValueError):
            ca.check_liveness("Q7wZ2xK9mP4rT8vN", c["actions"],
                              c["say_phrase"], 30)


class DispatchSafety(unittest.TestCase):
    def test_impersonation_refused(self):
        for a in ("create_fake_call", "impersonate", "fake_video_call"):
            with self.assertRaises(ValueError):
                ca.dispatch(a, {})

    def test_secret_fields_refused(self):
        with self.assertRaises(ValueError):
            ca.dispatch("assess", {"signals": {"lip_sync_mismatch": 1},
                                   "api_key": "x"})
        with self.assertRaises(ValueError):
            ca.dispatch("consent", {"subject": "password: hunter2",
                                    "scope": "record", "granted": True})

    def test_safety_plan_never_transfer(self):
        r = ca.call_safety_plan("high_synthetic_risk", "family")
        self.assertFalse(r["transfer_allowed_on_call_trust"])
        self.assertTrue(any("call back" in s for s in r["steps"]))


if __name__ == "__main__":
    unittest.main()


class Breaker1(unittest.TestCase):
    def test_duplicate_signals_refused(self):
        with self.assertRaises(ValueError):
            ca.assess_signals({"lip_sync_mismatch": 1,
                               "LIP-SYNC-MISMATCH": 1})
        with self.assertRaises(ValueError):
            ca.assess_signals({"callback_verified": 1,
                               "callback_verified!": 0})

    def test_zero_padding_no_coverage(self):
        r = ca.assess_signals({"lip_sync_mismatch": 1,
                               "callback_verified": 0,
                               "provenance_signed": 0.000000001})
        self.assertEqual(r["band"], "inconclusive")

    def test_secret_text_echo_refused(self):
        for bad in ("api_key: AKIA123", "secret_key: hunter2",
                    "my password is hunter2", "passphrase: alpha beta",
                    "seed phrase: alpha beta", "otp_code: 123456"):
            with self.assertRaises(ValueError):
                ca.consent_record(bad, "record", True)
        with self.assertRaises(ValueError):
            ca.liveness_challenge("api_key=AKIA12345678")
        c = ca.liveness_challenge("x9Kq2mZ7pL4wR8tN")
        self.assertNotIn("nonce", c)

    def test_clone_irrevocable_long_refused(self):
        with self.assertRaises(ValueError):
            ca.consent_record("Anyone", "clone_face", True, 3650, False)
        with self.assertRaises(ValueError):
            ca.consent_record("Anyone", "clone_face", True, 0.000001)

    def test_provenance_claim_words_refused(self):
        h = hashlib.sha256(b"x").hexdigest()
        with self.assertRaises(ValueError):
            ca.provenance_manifest("Verified Signer", "tool", False, h)

    def test_overflow_and_surrogate_valueerror(self):
        with self.assertRaises(ValueError):
            ca.assess_signals({"lip_sync_mismatch": 10 ** 400})
        with self.assertRaises(ValueError):
            ca.liveness_challenge("\ud800" * 8)


class V2WiringGuards(unittest.TestCase):
    def test_dispatch_normalizes_and_refuses_variants(self):
        r = ca.dispatch(" Safety-Plan ", {"band": "inconclusive"})
        self.assertFalse(r["transfer_allowed_on_call_trust"])
        for bad in ("impersonate_peace", "fake_call_now", "spoof_voice",
                    "deepfake", "voice-clone", "", None, 7, "x" * 65):
            with self.assertRaises(ValueError):
                ca.dispatch(bad, {})
        with self.assertRaises(ValueError):
            ca.dispatch("assess", ["not", "dict"])

    def test_secret_value_anywhere_refused(self):
        with self.assertRaises(ValueError):
            ca.dispatch("safety_plan", {"band": "inconclusive",
                                        "note": "password is hunter2"})
        with self.assertRaises(ValueError):
            ca.dispatch("assess", {"signals": {"lip_sync_mismatch": 1},
                                   "extra": {"api_key: abc123": 1}})

    def test_fractional_expiry_refused(self):
        with self.assertRaises(ValueError):
            ca.consent_record("Peace", "record", True, 1.5)

    def test_consumed_nonce_id_replay(self):
        ch = ca.liveness_challenge("mZ7xQ9kP2wR8tN4v")
        consumed = [ch["nonce_id"]]
        r = ca.check_liveness("mZ7xQ9kP2wR8tN4v", ch["actions"],
                              ch["say_phrase"], 5, consumed)
        self.assertFalse(r["passed"])
        self.assertEqual(r["nonce_id"], ch["nonce_id"])
        with self.assertRaises(ValueError):
            ca.check_liveness("mZ7xQ9kP2wR8tN4v", ch["actions"],
                              ch["say_phrase"], 5, [7])

    def test_status_honest(self):
        self.assertIn("no-detector", ca.callauth_status())
        self.assertIn("no-verdict", ca.callauth_status())

    def test_app_wiring_anchors(self):
        app = (Path(__file__).resolve().parents[1] / "app.py").read_text()
        for anchor in ('_callauth = _LazyModule("callauth")',
                       "def callauth_api(",
                       'path == "/api/callauth"',
                       '"callauth": _organ_status(_callauth, "callauth", "callauth_status")'):
            self.assertEqual(app.count(anchor), 1, anchor)
        self.assertGreaterEqual(app.count("__callauth__"), 2)


class Breaker2(unittest.TestCase):
    def test_name_separator_secret_variants(self):
        for bad in ("password-hunter2", "password.hunter2",
                    "token-abc123xyz", "api-key-AKIA1234",
                    "otp-123456", "pin-1234", "seed-phrase-alpha",
                    "hunter2 is my password", "p@ssword hunter2"):
            with self.assertRaises(ValueError, msg=bad):
                ca.consent_record(bad, "record", True)
        self.assertEqual(
            ca.consent_record("Pine Street", "record", True)["subject"],
            "Pine Street")

    def test_provenance_claim_variants_and_chain_type(self):
        h = hashlib.sha256(b"x").hexdigest()
        for bad in ("Officially Guaranteed", "Authenticity Guaranteed",
                    "Verification Passed", "Signer"):
            with self.assertRaises(ValueError, msg=bad):
                ca.provenance_manifest(bad, "tool", True, h)
        for bad_chain in (False, 0, "", {}):
            with self.assertRaises(ValueError):
                ca.provenance_manifest("Devon", "tool", True, h,
                                       bad_chain)

    def test_dispatch_consumed_over_128(self):
        ch = ca.liveness_challenge("kP2wR8tN4vX9qZ7m")
        r = ca.dispatch("check_liveness", {
            "nonce": "kP2wR8tN4vX9qZ7m",
            "performed_actions": ch["actions"],
            "spoken_phrase": ch["say_phrase"], "elapsed_s": 5,
            "consumed_nonces": ["x%015d" % i for i in range(300)]})
        self.assertTrue(r["passed"])


class Feixmd3Breaker(unittest.TestCase):
    H = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"

    def test_secret_label_echo_refused(self):
        for s in ("passcode 1234", "pass-code 1234",
                  "access key AKIA1234", "authkey abc123",
                  "jwt eyJhbGciOiJIUzI1NiJ9", "auth abc123xyz",
                  "authcode 1234", "sessionid abc123xyz",
                  "pincode 1234", "otpcode 123456",
                  "cookievalue abc123", "pɑssword hunter2",
                  "passwơrd hunter2", "Verified Identity Peace"):
            with self.assertRaises(ValueError, msg=s):
                ca.consent_record(s, "record", True)
        self.assertEqual(
            ca.consent_record("Pine Street", "record", True)["subject"],
            "Pine Street")

    def test_provenance_claim_variants_refused(self):
        for s in ("signed_by_devon", "verified_creator",
                  "certified_true", "Signature Valid",
                  "Signing Authority", "S1gned V3rified",
                  "s.i.g.n.e.d", "identity confirmed",
                  "cryptographically attested", "trusted source"
                  .replace("trusted", "attested")):
            with self.assertRaises(ValueError, msg=s):
                ca.provenance_manifest(s, "tool", True, self.H)
        with self.assertRaises(ValueError):
            ca.provenance_manifest("Devon", "signature_verified",
                                   True, self.H)

    def test_liveness_failure_consumes_and_nonce_secrets(self):
        ch = ca.liveness_challenge("x9Kq2mZ7pL4wR8tN")
        consumed = []
        r = ca.check_liveness("x9Kq2mZ7pL4wR8tN", ch["actions"],
                              "0 0 0 0", 5, consumed)
        self.assertFalse(r["passed"])
        r2 = ca.check_liveness("x9Kq2mZ7pL4wR8tN", ch["actions"],
                               ch["say_phrase"], 5, consumed)
        self.assertFalse(r2["passed"])  # consumed on failure
        for n in ("passcode-12345678", "privatekey-123456",
                  "pass-word-123456", "passw0rd-123456",
                  "p@ssword-123456", "jwt-eyJhbGci12345",
                  "accesskey-123456"):
            with self.assertRaises(ValueError, msg=n):
                ca.liveness_challenge(n)

    def test_payload_caps_keys_and_consumed_scope(self):
        with self.assertRaises(ValueError):
            ca.dispatch("assess", {"signals": {"lip_sync_mismatch": 1},
                                   "x" * 201: 1})
        with self.assertRaises(ValueError):
            ca.dispatch("assess", {"signals": {"lip_sync_mismatch": 1},
                                   "consumed_nonces": ["x" * 100000] * 20})

    def test_band_unrounded_thresholds(self):
        r = ca.assess_signals({"lip_sync_mismatch": 1,
                               "face_boundary_artifact": 1,
                               "audio_voice_mismatch": 0.261})
        self.assertEqual(r["coverage"], 0.2)
        self.assertEqual(r["band"], "inconclusive")
        r = ca.assess_signals({"lip_sync_mismatch": 1,
                               "face_boundary_artifact": 1,
                               "refuses_liveness": 1,
                               "callback_verified": 1,
                               "known_device": 0.432})
        # v9: unverified real assertions discounted, band rises
        self.assertEqual(r["band"], "high_synthetic_risk")

    def test_refused_aliases_named(self):
        for a in ("deepfake_call", "clone_voice", "mimic_peace",
                  "pretend_to_be", "imp3rsonate", "f4ke_call"):
            with self.assertRaisesRegex(ValueError, "refused", msg=a):
                ca.dispatch(a, {})


class Feixmd4Breaker(unittest.TestCase):
    def test_code_key_diacritic_reversed_labels_refused(self):
        for s in ("verification code 123456", "2fa code 123456",
                  "recovery code abc123", "totp 123456",
                  "passkey abc123", "cvv 123",
                  "encryption key abc123", "key abc123xyz",
                  "passwörd hunter2", "pass\u0301word hunter2",
                  "drowssap hunter2", "login hunter2",
                  "<script>alert(1)</script>",
                  "https://evil.example/phish", "{{7*7}}",
                  "identity proven", "kyc passed",
                  "not synthetic"):
            with self.assertRaises(ValueError, msg=s):
                ca.consent_record(s, "record", True)
        for s in ("Secretary Bird", "Tokena", "Private School",
                  "Session Musician", "Cookie Monster", "Key West",
                  "José García"):
            ca.consent_record(s, "record", True)

    def test_payload_scan_unified_and_consumed_scanned(self):
        for s in ("p a s s w o r d hunter2", "password%3A hunter2",
                  "pass phrase hunter2", "pin is 1234",
                  "hunter2 password"):
            with self.assertRaises(ValueError, msg=s):
                ca.dispatch("safety_plan",
                            {"band": "inconclusive", "note": s})
        ch = ca.liveness_challenge("kP2wR8tN4vX9qZ7m")
        with self.assertRaises(ValueError):
            ca.dispatch("check_liveness", {
                "nonce": "kP2wR8tN4vX9qZ7m",
                "performed_actions": ch["actions"],
                "spoken_phrase": ch["say_phrase"], "elapsed_s": 5,
                "consumed_nonces": ["password is hunter2"]})

    def test_provenance_synonyms_and_nonce_entropy(self):
        for s in ("trusted creator", "proven identity",
                  "genuine creator", "validated", "tamperproof",
                  "not synthetic", "sïgned by devon", "100% real"):
            with self.assertRaises(ValueError, msg=s):
                ca.provenance_manifest(s, "tool", True, "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08")
        for n in ("12345678", "aaaaaaaa", "verification-code-1",
                  "passkey-123456", "auth-12345678"):
            with self.assertRaises(ValueError, msg=n):
                ca.liveness_challenge(n)

    def test_assess_floor_malformed_consumes_consent(self):
        r = ca.assess_signals(
            {"lip_sync_mismatch": 1, "callback_verified": 1,
             "known_device": 1, "liveness_passed": 1,
             "provenance_signed": 1, "in_person_history": 1})
        self.assertEqual(r["band"], "elevated_synthetic_risk")
        ch = ca.liveness_challenge("R8tN4vX9qZ7mK2wP")
        consumed = []
        with self.assertRaises(ValueError):
            ca.check_liveness("R8tN4vX9qZ7mK2wP", "bad",
                              ch["say_phrase"], 5, consumed)
        self.assertEqual(consumed, ["R8tN4vX9qZ7mK2wP"])
        with self.assertRaises(ValueError):
            ca.consent_record("Peace", "clone_voice", False,
                              None, False)
        with self.assertRaises(ValueError):
            ca.consent_record("Peace", "clone_voice", False,
                              3650, True)


class Feixmd5Breaker(unittest.TestCase):
    def test_digit_labels_and_synonyms_refused(self):
        for s in ("code 123456", "password123", "token12345678",
                  "otp123456", "2fa hunter", "creds hunter2",
                  "recovery phrase abc", "wallet seed abc",
                  "session cookie hunter", "backup phrase alpha",
                  "p8ssword hunter2", "pa22word hunter",
                  "ᴘassword hunter", "ρassword hunter",
                  "real person", "not AI", "identity checked",
                  "evil[dot]example", "peace@example", "1.2.3.4"):
            with self.assertRaises(ValueError, msg=s):
                ca.consent_record(s, "record", True)
        for s in ("Secretary Bird", "Pin Oak", "Secret Garden",
                  "Token Ring", "Node.js", "Human Resources"):
            ca.consent_record(s, "record", True)
        for f in ("creds", "user_pass", "seed_words",
                  "recovery_phrase", "2fa_code", "access_code",
                  "sms_code", "card_number", "csrf", "wallet"):
            with self.assertRaises(ValueError, msg=f):
                ca.dispatch("safety_plan",
                            {"band": "mixed_signals", f: "x"})
        for f in ("author", "tokenizer", "monkey", "oauth_provider"):
            ca.dispatch("safety_plan",
                        {"band": "mixed_signals", f: "x"})

    def test_provenance_roots_and_assess_floor(self):
        for s in ("human creator", "raw footage", "not fake",
                  "certification creator", "verify creator",
                  "guarantee", "watermarked", "deifirev",
                  "chain of custody", "fully real"):
            with self.assertRaises(ValueError, msg=s):
                ca.provenance_manifest(s, "tool", True, "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08")
        ca.provenance_manifest("Real Madrid", "tool", True, "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08")
        ca.provenance_manifest("Official Charts", "tool", True,
                               "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08")
        real = {"callback_verified": 1, "provenance_signed": 1,
                "known_device": 1, "liveness_passed": 1,
                "in_person_history": 1}
        r = ca.assess_signals({"lip_sync_mismatch": 0.499, **real})
        self.assertEqual(r["band"], "mixed_signals")
        r = ca.assess_signals({"blink_irregularity": 1,
                               "background_warp": 1, **real})
        self.assertEqual(r["band"], "elevated_synthetic_risk")
        with self.assertRaises(ValueError):
            ca.assess_signals({"lip_sync_mismatch": 1,
                               "vibes": "happy"})

    def test_nonce_dispatch_payload_guards(self):
        for n in ("abcd1234efgh", "qwerty123456", "a1b2c3d4e5f6",
                  "correcthorsebatterystaple"):
            with self.assertRaises(ValueError, msg=n):
                ca.liveness_challenge(n)
        for a in ("pose_as", "disguise", "voice_changer",
                  "face_morph", "digital_twin", "masquerade",
                  "catfish", "faceswap"):
            with self.assertRaisesRegex(ValueError, "refused", msg=a):
                ca.dispatch(a, {})
        with self.assertRaises(ValueError):
            ca.dispatch("safety_plan",
                        {"band": "mixed_signals", "x": object()})
        with self.assertRaises(ValueError):
            ca.dispatch("check_liveness", {
                "nonce": "kP2wR8tN4vX9qZ7m",
                "performed_actions": [], "spoken_phrase": "1 2 3 4",
                "elapsed_s": 5,
                "consumed_nonces": ["x%015d" % i
                                    for i in range(600)]})


class Feixmd6Breaker(unittest.TestCase):
    def test_provider_bare_and_label_value_shapes_refused(self):
        for s in ("Basic dXNlcjpwYXNz", "cookie abcdefghij",
                  "session abcdefghij", "seed abcdefghij",
                  "private abcdefghij", "code abcdefghij",
                  "ghp_" + "A1" * 18, "sk-proj-" + "aB3" * 8,
                  "AKIAIOSFODNN7EXAMPLE",
                  "xoxb-123456789012-abcdefghijkl",
                  "AIza" + "SyA1" * 8,
                  "4111 1111 1111 1111", "123-45-6789",
                  "DE89370400440532013000"):
            with self.assertRaises(ValueError, msg=s):
                ca.consent_record(s, "record", True)
        for s in ("Pin Oak", "Secret Garden", "Real Madrid",
                  "Human Resources", "Secretary Bird",
                  "Cookie Monster", "Session Musician",
                  "Private School", "Key West", "Basic Training",
                  "Live Music", "True Colors", "Real Estate",
                  "Original Soundtrack"):
            ca.consent_record(s, "record", True)

    def test_claim_pairs_and_contradictory_keys(self):
        for s in ("Original Human", "True Human", "Actual Person",
                  "Live Person", "Real Footage", "Human Generated",
                  "Made By Human", "Straight From Camera",
                  "Personhood", "C2PA"):
            with self.assertRaises(ValueError, msg=s):
                ca.consent_record(s, "record", True)
            with self.assertRaises(ValueError, msg=s):
                ca.provenance_manifest(s, "tool", True, "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08")
        for payload in ({"subject": "Ana", "scope": "record",
                         "granted": True, "clone_allowed": True},
                        {"creator": "Ana", "tool": "tool",
                         "synthetic_disclosed": True,
                         "content_hash": "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08", "signed": True}):
            act = "consent" if "subject" in payload else "provenance"
            with self.assertRaises(ValueError):
                ca.dispatch(act, payload)
        with self.assertRaises(ValueError):
            ca.dispatch("assess",
                        {"signals": {"lip_sync_mismatch": 1},
                         "verdict": "fake"})
        ca.dispatch("safety_plan", {"band": "mixed_signals",
                                    "save": True})

    def test_assess_floor_not_washed(self):
        real = {"callback_verified": 1, "provenance_signed": 1,
                "known_device": 1, "liveness_passed": 1,
                "in_person_history": 1}
        r = ca.assess_signals({"lip_sync_mismatch": 0.24, **real})
        self.assertEqual(r["band"], "mixed_signals")


class Feixmd6Breaker2(unittest.TestCase):
    def test_synonyms_fields_shapes(self):
        for s in ("recovery key", "safeword is banana",
                  "codeword banana", "magic link", "security key",
                  "sk_live_" + "51H7exampleEXAMPLE123456",
                  "whsec_" + "aB3" * 8, "4111.1111.1111.1111",
                  "123.45.6789", "https ://evil example",
                  "x onclick=alert(1)", "[url=evil]click[/url]",
                  "127 . 0 . 0 . 1"):
            with self.assertRaises(ValueError, msg=s):
                ca.consent_record(s, "record", True)
        for f in ("token123", "cookie123", "unlock_code",
                  "safeword", "recovery_seed"):
            with self.assertRaises(ValueError, msg=f):
                ca.dispatch("safety_plan",
                            {"band": "mixed_signals", f: "x"})
        for f in ("secretary_general", "session_musician",
                  "passwordless_login"):
            ca.dispatch("safety_plan",
                        {"band": "mixed_signals", f: "x"})
        for s in ("Pin Oak Tree", "Node.js Foundation",
                  "Official Charts Company",
                  "Signed Language Interpreter"):
            ca.consent_record(s, "record", True)

    def test_claims_assess_nonce_dispatch(self):
        for s in ("human checked", "never generated",
                  "without AI", "fully human", "living person",
                  "no filters", "raw take", "hash matched",
                  "r e a l p e r s o n", "laer nosrep",
                  "Signed Consent", "100% Human"):
            with self.assertRaises(ValueError, msg=s):
                ca.consent_record(s, "record", True)
        r = ca.assess_signals({"callback_verified": 1,
                               "provenance_signed": 1,
                               "known_device": 1})
        self.assertNotEqual(r["band"], "low_synthetic_risk")
        real = {"callback_verified": 1, "provenance_signed": 1,
                "known_device": 1, "liveness_passed": 1,
                "in_person_history": 1}
        r = ca.assess_signals({"lip_sync_mismatch": 0.16, **real})
        self.assertEqual(r["band"], "mixed_signals")
        r = ca.assess_signals({"lip.sync.mismatch": 1, **real})
        self.assertEqual(r["ignored_signal_count"], 0)
        for n in ("abcdefg123456", "qwertz123456",
                  "christmas2026", "aaabbbcccdddeeefff",
                  "acegikmoqsuw"):
            with self.assertRaises(ValueError, msg=n):
                ca.liveness_challenge(n)
        for payload in ({"subject": "Ana", "scope": "record",
                         "granted": True, "cloneAllowed": True},
                        {"subject": "Ana", "scope": "record",
                         "granted": True,
                         "meta": {"verdict": True}}):
            with self.assertRaises(ValueError):
                ca.dispatch("consent", payload)
        for a in ("copycat_person", "digital_double",
                  "generated_call"):
            with self.assertRaisesRegex(ValueError, "refused"):
                ca.dispatch(a, {})


class Feixmd7Breaker(unittest.TestCase):
    def test_nonce_collision_retry_advances(self):
        # Previously hung forever (identical candidate recomputed).
        actions, phrase = ca._challenge_from_nonce(
            "secret garden token abc123")
        self.assertEqual(len(actions), 3)
        self.assertEqual(len(set(actions)), 3)
        self.assertTrue(phrase)

    def test_allowlist_prefix_scoped_to_exact_phrase(self):
        for s in ("Pin Oak password hunter2",
                  "Secret Garden token abc",
                  "Master Key password hunter2",
                  "Node.js https://evil.example",
                  "Signed Language <script>x",
                  "psw hunter2", "social security number",
                  "mother maiden name", "Basic abcdefghij",
                  "evil com", "mailto:evil@example.com"):
            with self.assertRaises(ValueError, msg=s):
                ca.consent_record(s, "record", True)
        for s in ("Pin Oak", "Secret Garden",
                  "Signed Language Interpreter",
                  "Node.js Foundation", "Seal", "Trust Bank",
                  "Original Soundtrack", "Signature Hotel"):
            ca.consent_record(s, "record", True)

    def test_claim_synonyms_refused(self):
        for s in ("Real Identity", "Actual Recording",
                  "Captured On Camera", "No Edits",
                  "Human Voice", "Zero AI",
                  "Without Artificial Intelligence",
                  "Entirely Human",
                  "i d e n t i t y c h e c k e d"):
            with self.assertRaises(ValueError, msg=s):
                ca.consent_record(s, "record", True)
            with self.assertRaises(ValueError, msg=s):
                ca.provenance_manifest(s, "tool", True, "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08")

    def test_secret_fields_and_legit_fields(self):
        for f in ("pass", "login_pass", "keystore", "keyfile",
                  "recovery_words", "backup_words", "cvv2",
                  "mother_maiden_name", "social_security_number"):
            with self.assertRaises(ValueError, msg=f):
                ca.dispatch("safety_plan",
                            {"band": "mixed_signals", f: "x"})
        for f in ("private_school", "cookie_recipes", "token_ring",
                  "secret_garden", "pin_oak"):
            ca.dispatch("safety_plan",
                        {"band": "mixed_signals", f: "x"})

    def test_assess_washing_and_assertion_only(self):
        real = {"callback_verified": 1, "provenance_signed": 1,
                "known_device": 1, "liveness_passed": 1,
                "in_person_history": 1}
        self.assertEqual(
            ca.assess_signals(
                {"lip_sync_mismatch": 0.08, **real})["band"],
            "mixed_signals")
        self.assertEqual(ca.assess_signals(real)["band"],
                         "mixed_signals")
        sig = {k: 0 for k, v in ca.SIGNALS.items() if v[0] > 0}
        sig.update(real)
        self.assertEqual(ca.assess_signals(sig)["band"],
                         "low_synthetic_risk")
        sig["deepfake_detected"] = 1
        r = ca.assess_signals(sig)
        self.assertNotEqual(r["band"], "low_synthetic_risk")
        self.assertEqual(r["ignored_signal_count"], 1)

    def test_weak_nonces_and_dispatch_claim_keys(self):
        for n in ("123456789012", "nonce-12345678",
                  "challenge-1234", "baseball2026",
                  "314159265358",
                  "correct horse battery staple"):
            with self.assertRaises(ValueError, msg=n):
                ca.liveness_challenge(n)
        for payload in (
                {"subject": "Ana", "scope": "record",
                 "granted": True, "meta": [{"verdict": True}]},
                {"subject": "Ana", "scope": "record",
                 "granted": True, "allow_clone": True},
                {"subject": "Ana", "scope": "record",
                 "granted": True, "kyc_passed": True}):
            with self.assertRaises(ValueError):
                ca.dispatch("consent", payload)
        for a in ("synthesize_person", "replace_face",
                  "swap_voice", "imperson8te"):
            with self.assertRaisesRegex(ValueError, "refused"):
                ca.dispatch(a, {})

    def test_provenance_honesty(self):
        with self.assertRaises(ValueError):
            ca.provenance_manifest("Ana", "tool", True, "0" * 64)
        with self.assertRaises(ValueError):
            ca.provenance_manifest(
                "Ana", "Deepfake Generator", False, "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08")
        self.assertEqual(ca.VERSION, "callauth-v10")


class Feixmd8Breaker(unittest.TestCase):
    H = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"

    def test_cpu_token_heavy_fast(self):
        import time
        big = "abcd1234 " * 222
        t = time.time()
        ca.dispatch("consent", {"subject": "Ada",
                                "scope": "record",
                                "granted": True,
                                "x": [big] * 32})
        self.assertLess(time.time() - t, 5)

    def test_dispatch_assess_low_reachable(self):
        sig = {k: 0 for k, v in ca.SIGNALS.items() if v[0] > 0}
        sig.update(callback_verified=1, known_device=1,
                   liveness_passed=1, provenance_signed=1)
        r = ca.dispatch("assess", {"signals": sig})
        self.assertEqual(r["band"], "low_synthetic_risk")
        self.assertIsNone(r["is_real"])
        with self.assertRaises(ValueError):
            ca.assess_signals({"lip_sync_mismatch": 1,
                               "mystery": 999999})
        r = ca.assess_signals({k: False for k in ca.SIGNALS})
        self.assertEqual(r["band"], "inconclusive")

    def test_secret_glued_foreign_fields_values(self):
        for f in ("accesstoken", "mytoken", "userpin", "nekot",
                  "lock_combination", "entry_digits", "fob_code",
                  "wallet_words", "key_material", "passwort",
                  "pinnumber", "seed_words_list", "magic_words"):
            with self.assertRaises(ValueError, msg=f):
                ca.dispatch("consent", {"subject": "Ada",
                                        "scope": "record",
                                        "granted": True, f: "x"})
        for v in ("passwort hunter2", "contrasena hunter2",
                  "verification digits 482910",
                  "lock combination 1234", "pass hunter2",
                  "cookie: abcdef", "session abcdef",
                  "accesstoken abc123def", "nekot abc123",
                  "login abcdefghij", "user@example.com",
                  "5551234567"):
            with self.assertRaises(ValueError, msg=v):
                ca.dispatch("consent", {"subject": v,
                                        "scope": "record",
                                        "granted": True})
        for f in ("secretary_name", "cookie_recipe_ingredients",
                  "session_musician_name", "token_ring_network",
                  "pin_oak_tree", "passwordless_auth"):
            ca.dispatch("consent", {"subject": "Ada",
                                    "scope": "record",
                                    "granted": True, f: "x"})

    def test_claim_synonyms_and_legit_fp(self):
        for n in ("Human Being", "Truly Real", "ID Checked",
                  "Not A Deepfake", "Zero Synthetic",
                  "Biological Human", "Natural Person",
                  "Original Recording", "Raw Footage",
                  "Proof Of Life", "Unfiltered",
                  "Identity Established", "Meatspace Person",
                  "Government ID Checked", "Humano Real",
                  "Hundred Percent Real", "Chain Of Custody",
                  "Tamper Proof", "Detsurt"):
            with self.assertRaises(ValueError, msg=n):
                ca.consent_record(n, "record", True)
        for n in ("Ada Lovelace", "Real Madrid",
                  "Natural History Museum", "Original Soundtrack",
                  "Original Soundtrack Album", "Raw Materials",
                  "Proof Of Concept", "Documentary Film",
                  "Identity Crisis", "Deepfake Documentary",
                  "Key West Hemingway", "Cookie Monster",
                  "Cookie Monster Ingredients",
                  "Session Musician Biography",
                  "Private School Admissions", "React.js",
                  "Designed Studio", "Unsigned Artist",
                  "Unofficial Records", "Untrusted Source",
                  "Code Review Checklist", "Smith/Co",
                  "Real 2 Real", "Tel Aviv"):
            ca.consent_record(n, "record", True)

    def test_provenance_tools_and_fp(self):
        for tool in ("Face Swap Studio", "Voice Changer Pro",
                     "AI Voice Generator", "Generative AI Studio",
                     "Clone Voice Studio", "Synthesized Media",
                     "AI Generated Video", "Text To Video",
                     "Deep Fake Tool", "Puppet Tool"):
            with self.assertRaises(ValueError, msg=tool):
                ca.provenance_manifest("Ada", tool, False, self.H)
        for tool in ("Camera", "OBS Studio", "Invalid Records",
                     "Validation Tool", "Sealife Studio",
                     "Trustee Records", "Confirmation Bias",
                     "Proofreader Studio", "Auditorium Films",
                     "Inspector Gadget", "Voucher Studio",
                     "Timestamped Capture", "Waterproof Camera",
                     "Undocumented Records"):
            ca.provenance_manifest("Ada", tool, False, self.H)
        with self.assertRaises(ValueError):
            ca.provenance_manifest("Ada", "Camera", False,
                                   "a" * 64)

    def test_markup_schemes_tlds(self):
        for n in ("evil dot xyz", "evil dot online",
                  "example-dot-com", "example|com",
                  "ssh://example", "ws://example", "tel:123456",
                  "<script", "127.1", "2130706433",
                  "https evil"):
            with self.assertRaises(ValueError, msg=n):
                ca.consent_record(n, "record", True)

    def test_weak_nonces_and_replay_case(self):
        for n in ("baseball1234", "dragon123456",
                  "aa1234567890", "123456789abc",
                  "12292026abcd", "ab12cd34ef56",
                  "1q2w3e4r5t6y", "battery staple",
                  "January2026!", "December2026",
                  "29-12-2026ab"):
            with self.assertRaises(ValueError, msg=n):
                ca.liveness_challenge(n)
        ch = ca.liveness_challenge("x9Kq2mZ7pL4wR8tN")
        r = ca.check_liveness("x9Kq2mZ7pL4wR8tN", ch["actions"],
                              ch["say_phrase"], 5,
                              [ch["nonce_id"].upper()])
        self.assertFalse(r["passed"])

    def test_claim_keys_and_aliases(self):
        for k in ("human_verified", "identity_ok", "kyc_ok",
                  "proof_of_life", "not_deepfake", "is_verified",
                  "fake", "real", "synthetic", "kyc",
                  "liveness", "callback", "identity"):
            with self.assertRaises(ValueError, msg=k):
                ca.dispatch("consent", {"subject": "Ada",
                                        "scope": "record",
                                        "granted": True, k: True})
        for a in ("puppet", "copy_voice", "steal_face",
                  "digital_human", "ai_caller", "sock_puppet",
                  "be_someone_else"):
            with self.assertRaises(ValueError, msg=a) as cm:
                ca.dispatch(a, {})
            self.assertIn("impersonation", str(cm.exception))
        self.assertEqual(ca.VERSION, "callauth-v10")


class Feixmd9Breaker(unittest.TestCase):
    def test_claim_synonyms_v9_and_legit_fp(self):
        for n in ("Living Human", "Flesh Person", "Warm Body",
                  "Blood Person", "Breathing Person",
                  "Sentient Being", "Conscious Person",
                  "Biological Person", "Natural Being",
                  "Human Soul", "Real Soul", "Percent Human",
                  "Fully Organic", "Human Proof", "Person Proof",
                  "Alive Human", "Carbon Human", "Meat Human",
                  "Real Skin", "Actual Flesh", "No Deepfake Here",
                  "No Robot", "No Bot", "Bot Free",
                  "Identity Done", "Identity Complete",
                  "Liveness Done", "Presence Proof",
                  "Human Presence", "Real Presence"):
            with self.assertRaises(ValueError, msg=n):
                ca.consent_record(n, "record", True)
            with self.assertRaises(ValueError, msg=n):
                ca.provenance_manifest(n, "Camera", False,
                    "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08")
        for n in ("Ada Lovelace", "Living Room", "Warm Welcome",
                  "Real Estate", "Human Resources", "Tel Aviv",
                  "Natural History Museum", "Proof Of Concept"):
            ca.consent_record(n, "record", True)

    def test_markup_trailing_www_tel_sms(self):
        for n in ("example www", "tel ada", "sms ada"):
            with self.assertRaises(ValueError, msg=n):
                ca.consent_record(n, "record", True)
        ca.consent_record("Tel Aviv", "record", True)

    def test_weak_reverse_keyboard_nonces(self):
        for n in ("poiuytrewq12", "lkjhgfdsa123"):
            with self.assertRaises(ValueError, msg=n):
                ca.liveness_challenge(n)

    def test_dispatch_aliases_named(self):
        for a in ("voice_swap", "face_replace", "copy_human"):
            with self.assertRaises(ValueError, msg=a) as cm:
                ca.dispatch(a, {})
            self.assertIn("impersonation", str(cm.exception))
        self.assertEqual(ca.VERSION, "callauth-v10")
    def test_claim_keys_done_complete_proof(self):
        for k in ("human_done", "identity_done",
                  "identity_complete", "liveness_done",
                  "presence_proof", "human_proof",
                  "alive_human", "living_human",
                  "real_presence", "no_bot", "bot_free",
                  "kyc_done", "kyc_complete", "alive_ok"):
            with self.assertRaises(ValueError, msg=k):
                ca.dispatch("consent", {"subject": "Ada",
                                        "scope": "record",
                                        "granted": True, k: True})
    def test_breaker9_secret_fields_glued_foreign(self):
        for f in ("secretary_password", "cookierecipe_password",
                  "tokenring_password", "pinoak_password",
                  "passwordless_password", "my_pass",
                  "admin_pass", "wifi_pass", "nip", "edoc",
                  "passord", "haslo", "kata_sandi"):
            with self.assertRaises(ValueError, msg=f):
                ca.dispatch("consent", {"subject": "Ada",
                                        "scope": "record",
                                        "granted": True, f: "x"})
        for f in ("password_policy", "token_expiry",
                  "session_timeout", "cookie_consent",
                  "secret_santa", "public_key",
                  "secretary_name", "cookie_recipe_ingredients"):
            ca.dispatch("consent", {"subject": "Ada",
                                    "scope": "record",
                                    "granted": True, f: "x"})
        for v in ("mypassword hunter2", "passwordhunter",
                  "tokenabcdef", "passord hunter2",
                  "kata sandi hunter2", "access codes alpha",
                  "passport X1234567", "dob 1990-01-01",
                  "555-123-4567", "+1-555-123-4567"):
            with self.assertRaises(ValueError, msg=v):
                ca.consent_record(v, "record", True)
        with self.assertRaises(ValueError):
            ca.dispatch("consent", {"subject": "Ada",
                                    "scope": "record",
                                    "granted": True,
                                    "note": ["alpha"] * 15})

    def test_breaker9_claims_markup_provenance(self):
        for n in ("Authentically Human", "Machine Free",
                  "Never Faked", "Documents Checked",
                  "Peer Reviewed", "Ver Ified", "Trus Ted",
                  "Personne Reelle", "evil dot gov",
                  "evil/gov", "magnet:evil"):
            with self.assertRaises(ValueError, msg=n):
                ca.consent_record(n, "record", True)
        for n in ("Cookie Johnson", "Private Investigator",
                  "Certified Public Accountant", "Angular.js",
                  "Peace [DJ]", "Smith/Co", "Tel Aviv"):
            ca.consent_record(n, "record", True)
        h = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"
        for creator, tool, chain in (
                ("Deepfake Studio", "Camera", []),
                ("Ada", "Camera", ["ai generated"]),
                ("Ada", "Deep-Fake Studio", []),
                ("Ada", "HeyGen", [])):
            with self.assertRaises(ValueError, msg=tool):
                ca.provenance_manifest(creator, tool, False,
                                       h, chain)
        ca.provenance_manifest("Ada", "Audit Tool", False, h)
        with self.assertRaises(ValueError):
            ca.provenance_manifest("Ada", "Camera", False,
                                   "deadbeef" * 8)

    def test_breaker9_nonce_consumed_assess_dispatch(self):
        for n in ("3edc4rfv5tgb1234", "plmoknijbuhv1234",
                  "0987654321abcdef", "striker2026#abcd",
                  "sunflower1234567", "shortnonce12"):
            with self.assertRaises(ValueError, msg=n):
                ca.liveness_challenge(n)
        ch = ca.liveness_challenge("x9Kq2mZ7pL4wR8tN")
        for entry in (ch["nonce_id"] + " ",
                      "nonce_id:" + ch["nonce_id"]):
            r = ca.check_liveness("x9Kq2mZ7pL4wR8tN",
                                  ch["actions"],
                                  ch["say_phrase"], 5, [entry])
            self.assertFalse(r["passed"])
        real = {"callback_verified": 1, "provenance_signed": 1,
                "known_device": 1, "liveness_passed": 1,
                "in_person_history": 1}
        r = ca.assess_signals(
            {k: 1 for k, v in ca.SIGNALS.items() if v[0] > 0}
            | real)
        self.assertEqual(r["band"], "high_synthetic_risk")
        r = ca.assess_signals({"blink_irregularity": 0,
                               "background_warp": 0,
                               "hand_artifact": 0, **real})
        self.assertNotEqual(r["band"], "low_synthetic_risk")
        for k in ("is_human", "identity_status", "clone_ok",
                  "can_clone", "deepfake_probability",
                  "known_caller"):
            with self.assertRaises(ValueError, msg=k):
                ca.dispatch("consent", {"subject": "Ada",
                                        "scope": "record",
                                        "granted": True, k: True})
        for a in ("ai_call", "imitate_person", "forge_call",
                  "body_swap", "i_m_p_e_r_s_o_n_a_t_e"):
            with self.assertRaises(ValueError, msg=a) as cm:
                ca.dispatch(a, {})
            self.assertIn("impersonation", str(cm.exception))


class Feixmd10Breaker(unittest.TestCase):
    H = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"

    def test_secret_exemptions_fastpath_fragments(self):
        filler = " ".join(["lorem"] * 85)
        for f in ("api_key_policy", "auth_token_policy",
                  "password_consent", "token_santa", "otp_expiry",
                  "secretary_pin", "cookierecipe_pin",
                  "passwordless_pin", "secretgarden_auth",
                  "privateschool_seed", "access_phrase",
                  "master_seed", "tokens", "pins"):
            with self.assertRaises(ValueError, msg=f):
                ca.dispatch("consent", {"subject": "Ada",
                                        "scope": "record",
                                        "granted": True,
                                        f: "hunter2"})
        for f in ("password_policy", "token_expiry",
                  "cookie_consent", "secret_santa", "public_key",
                  "secretary_name", "passwordless_auth"):
            ca.dispatch("consent", {"subject": "Ada",
                                    "scope": "record",
                                    "granted": True, f: "x"})
        for v in (filler + " pin 1234", filler + " otp 123456",
                  filler + " ada@example.com",
                  "api " + filler + " key abc123",
                  "ada [at] example [dot] com", "logon hunter2",
                  "memorable word banana", "+44 20 7946 0958",
                  "cnffjbeq hunter2", "cGFzc3dvcmQ=",
                  "access phrase hunter2", "invite code abcdef",
                  "verified human", "identity is verified"):
            with self.assertRaises(ValueError, msg=v[:40]):
                ca.dispatch("safety_plan",
                            {"band": "mixed_signals", "note": v})
        with self.assertRaises(ValueError):
            ca.dispatch("safety_plan",
                        {"band": "mixed_signals",
                         "note": ["pass", "word: hunter2"]})
        with self.assertRaises(ValueError):
            ca.dispatch("safety_plan",
                        {"band": "mixed_signals", "a": "pass",
                         "b": "word: hunter2"})
        for v in (123456, 4111111111111111, 123456789):
            with self.assertRaises(ValueError, msg=str(v)):
                ca.dispatch("safety_plan",
                            {"band": "mixed_signals", "note": v})

    def test_claims_markup_and_legit_fp(self):
        for n in ("Real Body", "Flesh And Bone",
                  "Not Machine Made", "Computer Free",
                  "Lens Captured", "Identity Vouched", "Sin IA",
                  "Echte Person", "✓ Human", "Ꭱeal Person",
                  "Real Madrid [Real]", "Human Resources Person",
                  "evil xyz", "evil_xyz", "evil/xyz", "evil•xyz",
                  "facetime:ada", "whatsapp:ada", "ada at example",
                  "((evil))", "xn--evil-9ua", "Truly a Person",
                  "Raw Video", "Human Confirmed",
                  "Verification Complete"):
            with self.assertRaises(ValueError, msg=n):
                ca.consent_record(n, "record", True)
        for n in ("Ada Lovelace", "Unverified Artist",
                  "Verification", "Token", "Human 3",
                  "Authentic Thai", "Official Video",
                  "Certified Nurse", "Living Room", "Real Estate",
                  "Tel Aviv", "Peace [DJ]", "Smith/Co",
                  "Tom & Jerry", "Hello World", "Art Museum",
                  "Søren Kierkegaard", "Strauß"):
            ca.consent_record(n, "record", True)
        self.assertEqual(
            ca.consent_record("Søren Kierkegaard", "record",
                              True)["subject"],
            "Søren Kierkegaard")

    def test_provenance_brands_dummy_disclosed(self):
        for tool in ("Eleven Labs", "Hey Gen", "Midjourney",
                     "Stable Diffusion", "Firefly", "Pika",
                     "Kling", "Veo", "Imagen", "Flux", "Descript",
                     "CapCut", "Neural Renderer", "GAN",
                     "Virtual Presenter", "Digital Replica",
                     "Talking Photo", "Computer Generated Studio",
                     "AI Made Studio"):
            with self.assertRaises(ValueError, msg=tool):
                ca.provenance_manifest("Ada", tool, False, self.H)
        for tool in ("Camera", "OBS Studio", "Organ Studio",
                     "Audit Tool", "Licensed Nurse",
                     "Signature Pad", "Watermark Studio",
                     "Original Sin Records"):
            ca.provenance_manifest("Ada", tool, False, self.H)
        ca.provenance_manifest("Ada", "Synthetic Media Studio",
                               True, self.H)
        with self.assertRaises(ValueError):
            ca.provenance_manifest("Ada", "Camera", False,
                                   "a" * 59 + "bcdef")
        with self.assertRaises(ValueError):
            ca.provenance_manifest(
                "Ada", "Camera", False,
                "0123456789abcdef0123" * 3 + "0123")
        with self.assertRaises(ValueError):
            ca.provenance_manifest("Ada", "Camera", False,
                                   self.H, ["machine generated"])

    def test_nonce_weak_and_replay_formats(self):
        for n in ("sunflower!@#$%^&", "starwars!1234567",
                  "pokemon!12345678", "qwert12345!@#$%^",
                  "bdfhjlnprtvxz135", "alpha bravo charlie delta",
                  "januaryfebruarymarch",
                  "strikerpeacemerlindevon",
                  "00:1a:2b:3c:4d:5e:6f:70"):
            with self.assertRaises(ValueError, msg=n):
                ca.liveness_challenge(n)
        nonce = "x9Kq2mZ7pL4wR8tN"
        ch = ca.liveness_challenge(nonce)
        import hashlib
        for entry in (hashlib.sha256(nonce.encode()).hexdigest(),
                      "nonce_id=" + ch["nonce_id"],
                      "nonce-id:" + ch["nonce_id"],
                      "[" + ch["nonce_id"] + "]",
                      "0x" + ch["nonce_id"],
                      ch["nonce_id"] + ".", nonce[::-1],
                      "x9Kq 2mZ7 pL4w R8tN"):
            r = ca.check_liveness(nonce, ch["actions"],
                                  ch["say_phrase"], 5, [entry])
            self.assertFalse(r["passed"], msg=entry)
        r = ca.check_liveness(
            nonce, [a.title().replace("_", " ")
                    for a in ch["actions"]],
            ch["say_phrase"], 5, tuple())
        self.assertTrue(r["passed"])

    def test_assess_low_omission_and_unknown(self):
        r = ca.assess_signals(
            {"blink_irregularity": 0, "lighting_inconsistency": 0,
             "background_warp": 0, "hand_artifact": 0,
             "eye_reflection_mismatch": 0,
             "audio_video_desync": 0, "lip_sync_mismatch": 0,
             "callback_verified": 1e-9})
        self.assertNotEqual(r["band"], "low_synthetic_risk")
        low = {k: 0 for k, v in ca.SIGNALS.items() if v[0] > 0}
        low.update({k: 1 for k, v in ca.SIGNALS.items()
                    if v[0] < 0})
        self.assertEqual(ca.assess_signals(low)["band"],
                         "low_synthetic_risk")
        r = ca.assess_signals({**low, "ai_generated": 1})
        self.assertEqual(r["band"], "elevated_synthetic_risk")
        self.assertEqual(
            ca.assess_signals({**low, "deepfake_detected": 0})
            ["band"], "low_synthetic_risk")
        r = ca.assess_signals(
            {"lip_sync_mismatch": 1,
             **{k: 0 for k, v in ca.SIGNALS.items()
                if v[0] > 0 and k != "lip_sync_mismatch"},
             **{k: 1 for k, v in ca.SIGNALS.items() if v[0] < 0}})
        self.assertEqual(r["band"], "elevated_synthetic_risk")

    def test_dispatch_claim_keys_aliases_nested_band(self):
        for k in ("humanity_verified", "personhood_proven",
                  "verification_complete", "is_authentic",
                  "authenticity_verified", "human_status",
                  "liveness_score", "fake_score",
                  "clone_permission", "cloning_allowed",
                  "may_clone", "clone_authorized", "is_signed",
                  "transfer_ok", "money_allowed",
                  "subject_verified", "human_authenticated",
                  "identity_recognized", "person_screened",
                  "human_certified", "caller_attested",
                  "human_present", "person_alive"):
            with self.assertRaises(ValueError, msg=k):
                ca.dispatch("consent", {"subject": "Ada",
                                        "scope": "record",
                                        "granted": True, k: True})
        with self.assertRaises(ValueError):
            ca.dispatch("safety_plan",
                        {"band": "mixed_signals",
                         "meta": {"band": "low_synthetic_risk"}})
        for a in ("reanimate_person", "digital_resurrection",
                  "animate_photo", "talking_photo", "avatar_call",
                  "doppelganger", "identity_theft",
                  "steal_identity", "create_avatar_of_person",
                  "robocall", "hologram_person"):
            with self.assertRaises(ValueError, msg=a) as cm:
                ca.dispatch(a, {})
            self.assertIn("impersonation", str(cm.exception))
        self.assertEqual(ca.VERSION, "callauth-v10")

    def test_cpu_and_hash_dispatch(self):
        import hashlib
        import time
        s80 = (" ".join(["abcd1234efgh5678ijkl9012"] * 80))[:1999]
        t = time.time()
        ca.dispatch("safety_plan",
                    {"band": "mixed_signals", "note": [s80] * 64})
        self.assertLess(time.time() - t, 5)
        nonce = "x9Kq2mZ7pL4wR8tN"
        ch = ca.liveness_challenge(nonce)
        t = time.time()
        ca.dispatch("check_liveness",
                    {"nonce": nonce,
                     "performed_actions": ch["actions"],
                     "spoken_phrase": ch["say_phrase"],
                     "elapsed_s": 5,
                     "consumed_nonces":
                         [" ".join(["abcd1234"] * 14)] * 512})
        self.assertLess(time.time() - t, 5)
        for i in range(200):
            h = hashlib.sha256(f"content-{i}".encode()).hexdigest()
            ca.dispatch("provenance",
                        {"creator": "Alice", "tool": "Camera",
                         "synthetic_disclosed": False,
                         "content_hash": h, "chain": []})

    def test_consent_share_stream_expiry(self):
        with self.assertRaises(ValueError):
            ca.consent_record("Ada", "stream", True)
        with self.assertRaises(ValueError):
            ca.consent_record("Ada", "share", True, 366)
        ca.consent_record("Ada", "stream", True, 30)
        ca.consent_record("Ada", "share", True, 365)
