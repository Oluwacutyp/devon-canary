"""frontier-delegate12: bundle anchoring + signature."""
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
def rehash_forge(bundle, summary="forged claim"):
    f = copy.deepcopy(bundle)
    prev = ""
    for e in f["entries"]:
        e["receipt"]["summary"] = summary
        rc = e["receipt"]
        rc["hash"] = app._delegate_receipt_hash_d4(
            rc["prev_hash"], e, rc["outcome"],
            rc["summary"], rc["artifact_id"],
            rc["finished"], rc["executor"],
            rc["external"], rc["proof_ref"])
        e["archive_prev"] = prev
        e["archive_hash"] = app._d10_archive_hash(e)
        prev = e["archive_hash"]
    man = f["manifest"]
    man["prev_hash"] = f["entries"][0]["archive_prev"]
    man["head_hash"] = prev
    man["bundle_hash"] = app._d11_bundle_hash(
        man, f["entries"])
    return f
def artifact_bundle(m, out):
    parts = []
    for aid in out["artifact_ids"]:
        art = next(a for a in m["artifacts"]
                   if a["id"] == aid)
        head, _, chunk = art["content"].partition("\n")
        parts.append((json.loads(head)["part"], chunk))
    return "".join(c for _, c in sorted(parts))
class Anchoring(unittest.TestCase):
    def test_forged_rehashed_not_genuine(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 2)
        out = app.delegate_receipt_archive_export_action(
            m, now=NOW)
        self.assertTrue(out["anchor_recorded"])
        bundle = json.loads(artifact_bundle(m, out))
        key = m["delegate_receipt_archive_signing_key"]
        self.assertNotIn(key, json.dumps(bundle))
        # Genuine with key, with anchors, with external hash.
        for kw in ({"signing_key": key},
                   {"anchors": m[
                       "delegate_receipt_archive_anchors"]},
                   {"expected_bundle_hash":
                    bundle["manifest"]["bundle_hash"]},
                   {"expected_anchor_hash":
                    bundle["manifest"]["anchor_hash"]}):
            v = app.delegate_receipt_archive_verify_export(
                bundle, **kw)
            self.assertTrue(v["valid"], v)
            self.assertTrue(v["genuine"], v)
            self.assertEqual(v["proof_status"],
                             "verified_genuine")
        # Self-consistent alone is not genuine.
        v = app.delegate_receipt_archive_verify_export(
            bundle)
        self.assertTrue(v["valid"])
        self.assertFalse(v["genuine"])
        self.assertEqual(
            v["authenticity"],
            "signed_unverified_key_needed")
        # Fully rehashed forge: self-consistent, not genuine
        # under key, anchors, or expected hashes.
        forged = rehash_forge(bundle)
        v = app.delegate_receipt_archive_verify_export(
            forged)
        self.assertTrue(v["valid"], v)
        self.assertFalse(v["genuine"])
        for kw in ({"signing_key": key},
                   {"anchors": m[
                       "delegate_receipt_archive_anchors"]},
                   {"expected_bundle_hash":
                    bundle["manifest"]["bundle_hash"]}):
            v = app.delegate_receipt_archive_verify_export(
                forged, **kw)
            self.assertFalse(v["genuine"], v)
        v = app.delegate_receipt_archive_verify_export(
            forged, signing_key=key)
        # Delegate13: the rehash also breaks the Ed25519
        # signature, which takes naming precedence.
        self.assertEqual(v["authenticity"],
                         "invalid_asym_signature")
        # Wrong key / forged anchor record never genuine.
        v = app.delegate_receipt_archive_verify_export(
            bundle, signing_key="0" * 64)
        self.assertFalse(v["genuine"])
        bad_anchor = copy.deepcopy(
            m["delegate_receipt_archive_anchors"])
        bad_anchor[0]["bundle_hash"] = "f" * 64
        v = app.delegate_receipt_archive_verify_export(
            bundle, anchors=bad_anchor)
        self.assertFalse(v["genuine"])
    def test_pure_export_no_mutate_unsigned_then_signed(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 1)
        before = copy.deepcopy(m)
        bundle = app.delegate_receipt_archive_export(
            m, now=NOW)
        self.assertEqual(m, before)
        man = bundle["manifest"]
        self.assertEqual(man["signature"], "")
        self.assertFalse(man["anchor_recorded"])
        self.assertTrue(man["anchor_hash"])
        v = app.delegate_receipt_archive_verify_export(
            bundle)
        self.assertFalse(v["genuine"])
        self.assertEqual(
            v["authenticity"],
            "unanchored_self_consistent")
        app.delegate_receipt_archive_export_action(
            m, now=NOW)
        fail_n(m, row["id"], 1)
        bundle2 = app.delegate_receipt_archive_export(
            m, now=NOW)
        self.assertTrue(bundle2["manifest"]["signature"])
        v = app.delegate_receipt_archive_verify_export(
            bundle2,
            signing_key=m[
                "delegate_receipt_archive_signing_key"])
        self.assertTrue(v["genuine"], v)
        self.assertEqual(v["authenticity"], "signed")
    def test_anchor_chain_incremental(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 2)
        out1 = app.delegate_receipt_archive_export_action(
            m, now=NOW)
        fail_n(m, row["id"], 2)
        out2 = app.delegate_receipt_archive_export_action(
            m, now=NOW)
        anchors = m["delegate_receipt_archive_anchors"]
        self.assertEqual(len(anchors), 2)
        self.assertEqual(anchors[1]["prev_anchor_hash"],
                         anchors[0]["anchor_hash"])
        self.assertEqual(
            out2["anchor"]["anchor_hash"],
            anchors[1]["anchor_hash"])
        self.assertEqual(
            out2["export_status"]["anchor_total"], 2)
        self.assertEqual(
            out2["export_status"][
                "anchor_chain_invalid"], 0)
        # Empty export anchors nothing new.
        out3 = app.delegate_receipt_archive_export_action(
            m, now=NOW)
        self.assertEqual(out3["exported"], 0)
        self.assertEqual(
            len(m["delegate_receipt_archive_anchors"]), 2)
        # Tampered anchor dropped by sanitize.
        bad = copy.deepcopy(m)
        bad["delegate_receipt_archive_anchors"][0][
            "bundle_hash"] = "f" * 64
        clean = app._sanitize_me(bad)
        self.assertEqual(
            len(clean["delegate_receipt_archive_anchors"]),
            1)
    def test_key_anchor_sanitize_import_snapshot(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 1)
        app.delegate_receipt_archive_export_action(
            m, now=NOW)
        restored = app._sanitize_me(
            json.loads(json.dumps(m)))
        self.assertEqual(
            restored[
                "delegate_receipt_archive_signing_key"],
            m["delegate_receipt_archive_signing_key"])
        self.assertEqual(
            len(restored[
                "delegate_receipt_archive_anchors"]), 1)
        forged = copy.deepcopy(m)
        forged["delegate_receipt_archive_signing_key"] = \
            "not-a-key"
        clean = app._sanitize_me(forged)
        self.assertNotIn(
            "delegate_receipt_archive_signing_key", clean)
        for k in app._D12_KEYS:
            self.assertIn(k, app._IMPORT_NEVER)
            self.assertNotIn(k, app._export_snapshot(m))
            self.assertNotIn(
                k, app._import_clean(copy.deepcopy(m)))
        self.assertEqual(
            app._blank()[
                "delegate_receipt_archive_anchors"], [])
    def test_surfaces(self):
        m = me()
        row = app.delegate_enqueue(
            m, "Draft the plan", now=NOW)["row"]
        fail_n(m, row["id"], 2)
        out, tool = app.delegate_chat(
            m, "export delegate receipt archive",
            "export delegate receipt archive")
        self.assertEqual(
            tool, "delegate.receipt_archive_export")
        self.assertIn("Signed", out)
        self.assertIn("anchored", out)
        self.assertIn("not genuine", out)
        out, _ = app.delegate_chat(
            m, "delegate receipt archive anchors",
            "delegate receipt archive anchors")
        self.assertIn("1 anchor(s)", out)
        ux = app.delegate_receipts_ux(m)
        self.assertEqual(ux["version"],
                         "delegate-receipts-v6")
        self.assertEqual(ux["counts"]["archive_anchors"], 1)
        st = app.delegate_receipts_status()
        self.assertEqual(st["version"],
                         "delegate-receipts-v6")
        self.assertTrue(st["archive_export_signed"])
        self.assertTrue(st["archive_export_anchored"])
        self.assertFalse(st["live"])
        act = app.delegate_receipt_action(
            m, "", "receipt_archive_anchors")
        self.assertEqual(act["anchor_total"], 1)
        self.assertNotIn(
            m["delegate_receipt_archive_signing_key"],
            json.dumps(act))
        b = app.frontier_brief(m, now=NOW)
        self.assertEqual(
            b["delegate_receipt_archive"]["version"],
            "delegate-receipts-v6")
        self.assertEqual(
            b["delegate_receipt_archive"]["export"]
            ["anchor_total"], 1)
        page, _gz, _etag = app._html_bundle()
        self.assertIn("signed, anchored downloadable", page)
        self.assertIn("anchor_total", page)
if __name__ == "__main__":
    unittest.main()
