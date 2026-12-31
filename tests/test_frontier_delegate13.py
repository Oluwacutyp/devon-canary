"""frontier-delegate13: asymmetric signing + rotation."""
import copy, json, os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app
NOW = datetime(2026, 12, 31, 9, 0)
def me():
    return {"settings": {"proactive": True,
                         "authority": "prepare"},
            "tasks": [], "reminders": [],
            "delegate_ledger": [], "artifacts": []}
def fail_n(m, rid, n):
    def fail(me_, row_):
        raise ValueError("still failing")
    for _ in range(n):
        app.delegate_run(m, runner=fail, now=NOW)
        app.delegate_transition(m, rid, "retry", now=NOW)
def artifact_bundle(m, out):
    parts = []
    for aid in out["artifact_ids"]:
        art = next(a for a in m["artifacts"]
                   if a["id"] == aid)
        head, _, chunk = art["content"].partition("\n")
        parts.append((json.loads(head)["part"], chunk))
    return json.loads("".join(c for _, c in sorted(parts)))
def export_bundle(m):
    out = app.delegate_receipt_archive_export_action(
        m, now=NOW)
    return out, artifact_bundle(m, out)
class AsymRotation(unittest.TestCase):
    def test_rfc8032_vector(self):
        seed = bytes.fromhex(
            "9d61b19deffd5a60ba844af492ec2cc4"
            "4449c5697b326919703bac031cae7f60")
        pk = app._d13_ed_public(seed)
        self.assertEqual(
            pk.hex(),
            "d75a980182b10ab7d54bfed3c964073a0ee172f3"
            "daa62325af021a68f707511a")
        sig = app._d13_ed_sign(seed, b"")
        self.assertEqual(
            sig.hex(),
            "e5564300c360ac729086e2cc806e828a84877f1"
            "eb8e5d974d873e065224901555fb8821590a33b"
            "acc61e39701cf9b46bd25bf5f0595bbe2465514"
            "1438e7a100b")
        self.assertTrue(app._d13_ed_verify(pk, b"", sig))
        self.assertFalse(
            app._d13_ed_verify(pk, b"x", sig))
    def test_genesis_trusted_only_genuine(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 1)
        # Pure export first: no key, no mutation, unsigned.
        before = copy.deepcopy(m)
        pure = app.delegate_receipt_archive_export(
            m, now=NOW)
        self.assertEqual(m, before)
        self.assertEqual(
            pure["manifest"]["asym_signature"], "")
        out, bundle = export_bundle(m)
        man = bundle["manifest"]
        self.assertEqual(man["asym_generation"], 1)
        self.assertTrue(man["asym_signature"])
        keys = m["delegate_receipt_archive_asym_keys"]
        self.assertEqual(len(keys), 1)
        priv = keys[0]["private_key"]
        self.assertTrue(priv)
        self.assertNotIn(priv, json.dumps(bundle))
        self.assertNotIn(
            m["delegate_receipt_archive_signing_key"],
            json.dumps(bundle))
        pub = man["asym_public_key"]
        # Embedded public key alone is not genuine.
        v = app.delegate_receipt_archive_verify_export(
            bundle)
        self.assertTrue(v["valid"], v)
        self.assertTrue(v["asym_signature_valid"], v)
        self.assertFalse(v["genuine"], v)
        self.assertEqual(
            v["asym_status"],
            "asym_signed_unverified_trusted_key_needed")
        # Genuine via trusted public key / keyring / pins,
        # without sharing any secret.
        for kw in ({"trusted_public_keys": [pub]},
                   {"trusted_public_keys":
                    app.delegate_receipt_archive_keyring(m)},
                   {"expected_public_key": pub},
                   {"expected_key_id": man["asym_key_id"]}):
            v = app.delegate_receipt_archive_verify_export(
                bundle, **kw)
            self.assertTrue(v["genuine"], v)
            self.assertEqual(v["authenticity"],
                             "asym_signed")
            self.assertEqual(v["proof_status"],
                             "verified_genuine")
        # Attacker re-signs a tampered manifest with their
        # own keypair and embeds their public key: valid
        # signature, wrong signer, never genuine trusted.
        atk_seed = bytes(range(32))
        atk_pub = app._d13_ed_public(atk_seed).hex()
        forged = copy.deepcopy(bundle)
        fm = forged["manifest"]
        fm["exported_at"] = "2026-12-31 10:00 UTC"
        fm["asym_public_key"] = atk_pub
        fm["asym_key_id"] = app._d13_key_id(atk_pub)
        fm["asym_signature"] = app._d13_ed_sign(
            atk_seed, app._d13_manifest_msg(fm)).hex()
        v = app.delegate_receipt_archive_verify_export(
            forged)
        self.assertTrue(v["asym_signature_valid"], v)
        self.assertFalse(v["genuine"], v)
        v = app.delegate_receipt_archive_verify_export(
            forged, trusted_public_keys=[pub])
        self.assertFalse(v["genuine"], v)
        self.assertEqual(v["authenticity"],
                         "untrusted_asym_key")
        # Tampered signature never genuine, even anchored.
        bad = copy.deepcopy(bundle)
        bad["manifest"]["asym_signature"] = "00" * 64
        v = app.delegate_receipt_archive_verify_export(
            bad, anchors=m[
                "delegate_receipt_archive_anchors"])
        self.assertFalse(v["genuine"], v)
        self.assertEqual(v["authenticity"],
                         "invalid_asym_signature")
    def test_rotation_old_bundles_still_verify(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 1)
        _out, bundle1 = export_bundle(m)
        pub1 = bundle1["manifest"]["asym_public_key"]
        rot = app.delegate_receipt_archive_rotate_key(
            m, now=NOW)
        self.assertTrue(rot["ok"], rot)
        self.assertEqual(rot["key"]["generation"], 2)
        self.assertEqual(rot["key"]["rotation_kind"],
                         "signed_by_prev")
        self.assertNotIn("private_key", rot["key"])
        keys = m["delegate_receipt_archive_asym_keys"]
        self.assertEqual(keys[0]["status"], "retired")
        self.assertEqual(keys[0]["private_key"], "")
        self.assertTrue(keys[1]["private_key"])
        ring = app.delegate_receipt_archive_keyring(m)
        self.assertEqual(
            ring["counts"]["asym_rotation_chain_invalid"],
            0)
        self.assertNotIn(keys[1]["private_key"],
                         json.dumps(ring))
        # Old bundle genuine under retired trusted key and
        # under the whole keyring; new export is gen 2.
        for kw in ({"trusted_public_keys": [pub1]},
                   {"trusted_public_keys": ring}):
            v = app.delegate_receipt_archive_verify_export(
                bundle1, **kw)
            self.assertTrue(v["genuine"], v)
        fail_n(m, row["id"], 1)
        _out, bundle2 = export_bundle(m)
        self.assertEqual(
            bundle2["manifest"]["asym_generation"], 2)
        v = app.delegate_receipt_archive_verify_export(
            bundle2, trusted_public_keys=ring)
        self.assertTrue(v["genuine"], v)
        # Forged rotation certificate breaks the chain.
        bad = copy.deepcopy(m)
        bad["delegate_receipt_archive_asym_keys"][1][
            "rotation_signature"] = "00" * 64
        st = app._d13_status(bad)
        self.assertEqual(
            st["asym_rotation_chain_invalid"], 1)
    def test_revocation_and_successor(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 1)
        _out, bundle1 = export_bundle(m)
        rev = app.delegate_receipt_archive_revoke_key(
            m, now=NOW)
        self.assertTrue(rev["ok"], rev)
        keys = m["delegate_receipt_archive_asym_keys"]
        self.assertEqual(keys[0]["status"], "revoked")
        self.assertEqual(keys[0]["private_key"], "")
        ring = app.delegate_receipt_archive_keyring(m)
        v = app.delegate_receipt_archive_verify_export(
            bundle1, trusted_public_keys=ring)
        self.assertFalse(v["genuine"], v)
        self.assertEqual(v["authenticity"],
                         "revoked_asym_key")
        # Double revoke / unknown generation refuse.
        self.assertFalse(
            app.delegate_receipt_archive_revoke_key(
                m, generation=1, now=NOW)["ok"])
        self.assertFalse(
            app.delegate_receipt_archive_revoke_key(
                m, generation=99, now=NOW)["ok"])
        # Successor after revocation is unsigned, named.
        rot = app.delegate_receipt_archive_rotate_key(
            m, now=NOW)
        self.assertEqual(
            rot["key"]["rotation_kind"],
            "unsigned_successor_after_revocation")
        self.assertEqual(
            rot["counts"]["asym_unsigned_successors"], 1)
        fail_n(m, row["id"], 1)
        _out, bundle2 = export_bundle(m)
        self.assertEqual(
            bundle2["manifest"]["asym_generation"], 2)
        v = app.delegate_receipt_archive_verify_export(
            bundle2, trusted_public_keys=[
                bundle2["manifest"]["asym_public_key"]])
        self.assertTrue(v["genuine"], v)
    def test_sanitize_import_snapshot(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 1)
        export_bundle(m)
        app.delegate_receipt_archive_rotate_key(m, now=NOW)
        restored = app._sanitize_me(
            json.loads(json.dumps(m)))
        keys = restored[
            "delegate_receipt_archive_asym_keys"]
        self.assertEqual(len(keys), 2)
        self.assertEqual(keys[0]["private_key"], "")
        self.assertEqual(
            keys[1]["private_key"],
            m["delegate_receipt_archive_asym_keys"][1]
            ["private_key"])
        # Forged private seed that does not derive the
        # public key drops the record; retired seed in a
        # forged record is stripped, never kept.
        forged = copy.deepcopy(m)
        forged["delegate_receipt_archive_asym_keys"][1][
            "private_key"] = "11" * 32
        forged["delegate_receipt_archive_asym_keys"][0][
            "private_key"] = "22" * 32
        clean = app._sanitize_me(forged)
        ckeys = clean[
            "delegate_receipt_archive_asym_keys"]
        self.assertEqual(len(ckeys), 1)
        self.assertEqual(ckeys[0]["generation"], 1)
        self.assertEqual(ckeys[0]["private_key"], "")
        for k in app._D13_KEYS:
            self.assertIn(k, app._IMPORT_NEVER)
            self.assertNotIn(k, app._export_snapshot(m))
            self.assertNotIn(
                k, app._import_clean(copy.deepcopy(m)))
        self.assertEqual(
            app._blank()[
                "delegate_receipt_archive_asym_keys"], [])
    def test_surfaces(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 1)
        out, tool = app.delegate_chat(
            m, "export delegate receipt archive",
            "export delegate receipt archive")
        self.assertEqual(
            tool, "delegate.receipt_archive_export")
        self.assertIn("Signed Ed25519 generation 1", out)
        self.assertIn("anchored", out)
        self.assertIn("not genuine", out)
        out, _ = app.delegate_chat(
            m, "delegate receipt archive keys",
            "delegate receipt archive keys")
        self.assertIn("active generation 1", out)
        out, _ = app.delegate_chat(
            m, "rotate delegate receipt archive key",
            "rotate delegate receipt archive key")
        self.assertIn("generation 2 active", out)
        ux = app.delegate_receipts_ux(m)
        self.assertEqual(ux["version"],
                         "delegate-receipts-v6")
        self.assertEqual(
            ux["counts"]["archive_asym_keys"], 2)
        self.assertEqual(
            ux["counts"]
            ["archive_asym_active_generation"], 2)
        st = app.delegate_receipts_status()
        self.assertEqual(st["version"],
                         "delegate-receipts-v6")
        self.assertTrue(st["archive_export_asym_signed"])
        self.assertTrue(st["archive_export_key_rotation"])
        self.assertFalse(st["live"])
        act = app.delegate_receipt_action(
            m, "", "receipt_archive_keys")
        self.assertEqual(len(act["keys"]), 2)
        priv = m["delegate_receipt_archive_asym_keys"][1][
            "private_key"]
        self.assertNotIn(priv, json.dumps(act))
        b = app.frontier_brief(m, now=NOW)
        self.assertEqual(
            b["delegate_receipt_archive"]["version"],
            "delegate-receipts-v6")
        self.assertEqual(
            b["delegate_receipt_archive"]["export"]
            ["asym_active_generation"], 2)
        page, _gz, _etag = app._html_bundle()
        self.assertIn("signed, anchored downloadable",
                      page)
        self.assertIn("Ed25519 generation", page)
        self.assertIn("asym_active_generation", page)
if __name__ == "__main__":
    unittest.main()
