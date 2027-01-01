#!/usr/bin/env python3
"""Local demo rehearsal harness (reasonable2). Landed != live.

Runs entirely locally, no network/payment/deploy/post/submit:
1. Storyboard timing: 60-90s beats contiguous, each with say-line,
   expected receipt and honesty line.
2. Connector proof dry-run: GitHub/Groq/automation MOCKS (brain Groq primary, live only on a validated Groq receipt, never fallback),
   every mock labelled MOCK_NOT_PROOF, fresh=false,
   counts_as_proof=false. A mock claiming proof fails the harness.
3. Operator demo_ready honesty: drives tools/operator.py
   run_operator with fake openers (402 billing, mock health,
   stale stamp) and asserts demo_ready is False, zero stages,
   live_proven False in every local case.
Exit 0 = rehearsal harness pass (NOT demo_ready, NOT live proof).
"""
import argparse, hashlib, importlib.util, io, json, pathlib, sys
import urllib.error

MOCK_LABEL = "MOCK_NOT_PROOF"
STORYBOARD = [
    {"beat": "teach_correct_rule", "start_s": 0, "end_s": 12,
     "say": "my name is Ada, remember rent is the 1st / no, rent is the 3rd, never comment without asking",
     "expected_receipt": "fact superseded 1st->3rd, rule-blocked comment",
     "honesty": "guest scope, owner key off camera"},
    {"beat": "task_receipt_undo", "start_s": 12, "end_s": 24,
     "say": "add task: ship the fix / undo",
     "expected_receipt": "receipt strip entry, undo reverses",
     "honesty": "a beat with no receipt did not happen"},
    {"beat": "messy_day_plan", "start_s": 24, "end_s": 38,
     "say": "Do my day: plan tomorrow around deep work",
     "expected_receipt": "evidence first, plan artifact, receipt verify",
     "honesty": "no evidence = named, not invented"},
    {"beat": "morning_next_move", "start_s": 38, "end_s": 50,
     "say": "run my morning now",
     "expected_receipt": "next move from real state, wake receipt",
     "honesty": "manual named manual until cron recorded"},
    {"beat": "connector_brain", "start_s": 50, "end_s": 65,
     "say": "brain status / brain probe",
     "expected_receipt": "Groq primary, validated groq receipt only, never fallback",
     "honesty": "mock/dry-run here is MOCK_NOT_PROOF, never fresh"},
    {"beat": "door_beat", "start_s": 65, "end_s": 80,
     "say": "money balance / research official docs only",
     "expected_receipt": "deterministic money or honest research refusal",
     "honesty": "refusal named, no brain guess dressed as research"},
    {"beat": "proof_stamp", "start_s": 80, "end_s": 90,
     "say": "show proof",
     "expected_receipt": "chain valid, tamper caught, stamp == main full-40",
     "honesty": "landed is not live; 402 named if still blocked"},
]
CONNECTORS = ("github", "gemini", "groq", "automation")


def validate_storyboard(beats=STORYBOARD):
    errs = []
    if not beats:
        return ["storyboard_empty"]
    total = beats[-1]["end_s"] - beats[0]["start_s"]
    if not 60 <= total <= 90:
        errs.append(f"storyboard_total_{total}s_outside_60_90")
    prev_end = beats[0]["start_s"]
    if prev_end != 0:
        errs.append("storyboard_must_start_0")
    for b in beats:
        if b["start_s"] != prev_end:
            errs.append(f"gap_or_overlap_at_{b['beat']}")
        if b["end_s"] <= b["start_s"]:
            errs.append(f"nonpositive_beat_{b['beat']}")
        for k in ("say", "expected_receipt", "honesty"):
            if not str(b.get(k, "")).strip():
                errs.append(f"missing_{k}_{b['beat']}")
        prev_end = b["end_s"]
    return errs


def connector_dry_run():
    return [{"connector": c, "mock": True, "label": MOCK_LABEL,
             "fresh": False, "counts_as_proof": False,
             "live_proven": False,
             "note": "dry-run shape only; fresh live receipt owed"}
            for c in CONNECTORS]


def validate_mocks(mocks):
    errs = []
    for m in mocks:
        if m.get("label") != MOCK_LABEL or m.get("mock") is not True:
            errs.append(f"unlabelled_mock_{m.get('connector')}")
        if m.get("fresh") is not False or m.get("counts_as_proof") is not False:
            errs.append(f"mock_claims_proof_{m.get('connector')}")
        if m.get("live_proven") is not False:
            errs.append(f"mock_claims_live_{m.get('connector')}")
    if {m.get("connector") for m in mocks} != set(CONNECTORS):
        errs.append("connector_set_incomplete")
    return errs


def _load_operator():
    p = pathlib.Path(__file__).resolve().parent / "operator.py"
    spec = importlib.util.spec_from_file_location("devon_operator", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _Resp:
    def __init__(self, payload, url):
        self._b = json.dumps(payload).encode(); self._u = url
    def read(self, n=-1):
        return self._b[:n] if n and n > 0 else self._b
    def geturl(self):
        return self._u
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False


def operator_checks(expected="a" * 40):
    """Fake openers only. Every case must stay not demo_ready."""
    op = _load_operator()
    base = "https://devon-canary-camdj.sprites.app"
    cases = {}

    def billing(req, timeout=30):
        raise urllib.error.HTTPError(req.full_url, 402, "pay", {}, io.BytesIO(b""))
    cases["billing_402"] = op.run_operator(base, expected, opener=billing)

    def mock_health(req, timeout=30):
        return _Resp({"ok": True, "mock": True, "build_exact": True,
                      "build_sha": expected}, req.full_url)
    cases["mock_health"] = op.run_operator(base, expected, opener=mock_health)

    def stale(req, timeout=30):
        return _Resp({"ok": True, "mock": False, "build_exact": False,
                      "build_sha": "b" * 40}, req.full_url)
    cases["stale_stamp"] = op.run_operator(base, expected, opener=stale)

    errs, summary = [], {}
    for name, r in cases.items():
        summary[name] = {"verdict": r["verdict"],
                         "demo_ready": r["demo_ready"],
                         "live_proven": r["live_proven"],
                         "stages_run": sum(1 for s in r["stages"]
                                           if s["verdict"] != "not_run")}
        if r["demo_ready"] is not False or r["live_proven"] is not False:
            errs.append(f"operator_{name}_claims_ready")
        if summary[name]["stages_run"] != 0:
            errs.append(f"operator_{name}_ran_stages_behind_gate")
    if cases["billing_402"]["verdict"] != "blocked_billing":
        errs.append("billing_402_not_named_blocked_billing")
    return summary, errs


def run():
    mocks = connector_dry_run()
    op_summary, op_errs = operator_checks()
    errs = validate_storyboard() + validate_mocks(mocks) + op_errs
    receipt = {
        "schema": "devon-demo-rehearsal/1",
        "verdict": "rehearsal_pass" if not errs else "rehearsal_fail",
        "demo_ready": False, "live_proven": False,
        "storyboard_total_s": STORYBOARD[-1]["end_s"],
        "beats": STORYBOARD, "connector_dry_run": mocks,
        "operator_checks": op_summary, "errors": errs,
        "honest": ("LOCAL REHEARSAL ONLY: mocks are MOCK_NOT_PROOF, "
                   "operator checks use fake openers, demo_ready "
                   "stays false, landed != live, record/post/submit "
                   "only after live operator pass demo_ready:true"),
    }
    receipt["receipt_sha256"] = hashlib.sha256(json.dumps(
        receipt, sort_keys=True).encode()).hexdigest()
    return receipt


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--receipt", help="write receipt JSON here (outside repo)")
    a = ap.parse_args(argv)
    receipt = run()
    text = json.dumps(receipt, indent=2)
    if a.receipt:
        root = pathlib.Path(__file__).resolve().parent.parent
        rp = pathlib.Path(a.receipt).resolve()
        if root in rp.parents or rp == root:
            print("bad_input:receipt inside repo refused", file=sys.stderr)
            return 2
        rp.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if receipt["verdict"] == "rehearsal_pass" else 1


if __name__ == "__main__":
    sys.exit(main())
