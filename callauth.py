"""Devon call-authenticity organ (fei-xmd fake-video-call X mine).

Native stdlib shapes for telling a real video call from a synthetic
one *without faking a detector*: no model runs here, no face/voice
biometric is compared, and no output ever claims a call is fake or
real. What runs is the deterministic layer around detection:

- signal assessment: caller-supplied observations (lip-sync mismatch,
  blink irregularity, boundary artifacts, ...) weighted into a
  synthetic-risk band with coverage; thin coverage is inconclusive,
  and the verdict fields are always None by design;
- consent records for recording / voice-clone / face-clone / sharing,
  strict-bool, expiring, revocable, identity never claimed verified;
- provenance manifests (creator, tool, synthetic disclosure, content
  hash, chain) with an unkeyed tamper-evidence digest -- a digest is
  not a signature and signer authenticity is never claimed;
- liveness challenges: deterministic action+phrase sequence from a
  nonce; passing proves a live responder followed instructions, not
  who they are;
- a call-safety plan (callback on a known number, code word, no
  money/code transfer on call trust alone) and named refusal of
  impersonation/fake-call creation.

Real vs fake Devon/Peace: Devon discloses synthetic media and asks
for verification; it does not impersonate a person on a call.
"""
import hashlib
import json
import math
import re
import unicodedata

VERSION = "callauth-v3"

# signal -> (direction, weight, note). direction +1 synthetic-leaning,
# -1 real-leaning. Weights are triage heuristics, not a trained model.
SIGNALS = {
    "lip_sync_mismatch": (1, 3, "mouth motion lags or leads audio"),
    "blink_irregularity": (1, 2, "blink rate/pattern unnatural"),
    "face_boundary_artifact": (1, 3, "edge blending around face/hair"),
    "lighting_inconsistency": (1, 2, "face light differs from scene"),
    "audio_voice_mismatch": (1, 3, "voice timbre/prosody off"),
    "background_warp": (1, 2, "background bends near head motion"),
    "hand_artifact": (1, 2, "hands/fingers malformed on camera"),
    "eye_reflection_mismatch": (1, 1, "catchlights inconsistent"),
    "audio_video_desync": (1, 2, "whole-stream A/V offset"),
    "refuses_liveness": (1, 3, "won't turn head / perform action"),
    "provenance_signed": (-1, 3, "caller-asserted signed provenance present (not verified here)"),
    "known_device": (-1, 2, "call from a previously known device"),
    "callback_verified": (-1, 3, "called back on a known number"),
    "liveness_passed": (-1, 2, "performed unpredictable actions"),
    "in_person_history": (-1, 1, "recent in-person contact"),
}
SCOPES = ("record", "clone_voice", "clone_face", "share", "stream")
ACTIONS = ("turn_head_left", "turn_head_right", "blink_twice",
           "raise_left_hand", "raise_right_hand", "look_up",
           "look_down", "touch_nose", "wave", "nod_twice")
_SECRET_MARKERS = ("password", "passwd", "passphrase", "passcode",
                   "secret", "token", "cookie", "credential", "session",
                   "authorization", "bearer", "apikey", "streamkey",
                   "privatekey", "accesskey", "authkey", "jwt", "otp",
                   "pin", "pwd", "seedphrase", "mnemonic", "private",
                   "auth")
_HOMOGLYPH = {"а": "a", "е": "e", "о": "o", "р": "p", "с": "c",
              "х": "x", "у": "y", "і": "i", "ј": "j", "һ": "h",
              "м": "m", "т": "t", "в": "b", "к": "k", "н": "h",
              "ο": "o", "α": "a", "ε": "e", "ѕ": "s", "ԁ": "d",
              "ɑ": "a", "ơ": "o", "ə": "e", "ɩ": "i", "ʋ": "v",
              "ɡ": "g", "ℓ": "l", "ѵ": "v", "ԝ": "w"}


def _fold(text):
    text = unicodedata.normalize("NFKC", text)
    text = "".join(_HOMOGLYPH.get(c, c) for c in text)
    text = "".join(c for c in text
                   if unicodedata.category(c) not in
                   ("Cf", "Cc", "Cs", "Co") or c in "\t\n")
    return text


def _check_no_secrets(obj, depth=0, budget=None):
    if budget is None:
        budget = [4096]
    budget[0] -= 1
    if budget[0] < 0:
        raise ValueError("payload too large")
    if isinstance(obj, (set, frozenset, bytes, bytearray)):
        raise ValueError("payload values must be JSON-shaped")
    if depth > 6:
        raise ValueError("payload nested too deep")
    if isinstance(obj, dict):
        if len(obj) > 64:
            raise ValueError("payload too wide")
        for k, v in obj.items():
            if not isinstance(k, str) or len(k) > 200:
                raise ValueError("keys must be short strings")
            folded = re.sub(r"[^a-z0-9]", "", _fold(k).lower())
            if any(m in folded for m in _SECRET_MARKERS) or \
                    folded.endswith("key"):
                raise ValueError("secret-shaped field refused")
            _check_no_secrets(v, depth + 1, budget)
    elif isinstance(obj, (list, tuple)):
        if len(obj) > 128:
            raise ValueError("list too long")
        for v in obj:
            _check_no_secrets(v, depth + 1, budget)
    elif isinstance(obj, str):
        if len(obj) > 2000:
            raise ValueError("string too long")
        folded_v = _fold(obj).lower().translate(str.maketrans(
            {"@": "a", "4": "a", "0": "o", "1": "i", "3": "e",
             "5": "s", "$": "s"}))
        if re.search(r"(pass\s*word|passphrase|passcode|pass[-_ ]?code|"
                     r"passwd|secret|token|otp|pin[-_ ]?code|auth[-_ ]?code|"
                     r"api[-_ ]?key|private[-_ ]?key|access[-_ ]?key|"
                     r"auth[-_ ]?key|jwt|session[-_ ]?id|"
                     r"bearer|authorization|credential|seed\s*phrase|"
                     r"mnemonic|stream[-_ ]?key)"
                     r"([-_ ]?\w+)?\s*(is\b|:|=|\s)\s*\S+", folded_v):
            raise ValueError("secret-shaped value refused")


def _name(value, field):
    if not isinstance(value, str):
        raise ValueError(field + " must be a string")
    if len(value) > 200:
        raise ValueError(field + " too long")
    value = " ".join(_fold(value).split())
    if not value or len(value) > 80:
        raise ValueError(field + " empty or too long")
    leet = value.lower().translate(str.maketrans(
        {"@": "a", "4": "a", "0": "o", "1": "i", "3": "e",
         "5": "s", "$": "s"}))
    tokens = re.findall(r"[a-z0-9]+", leet)
    strong = ("password", "passphrase", "passcode", "passwd", "secret",
              "token", "credential", "mnemonic", "apikey", "privatekey",
              "accesskey", "authkey", "authcode", "pincode", "otpcode",
              "sessionid", "seedphrase", "streamkey", "authorization",
              "bearer")
    markers = strong + ("otp", "pin", "pwd", "cookie", "session",
                        "private", "seed", "jwt", "auth")
    joined = "".join(tokens)
    if any(m in joined for m in strong) or \
            any(t in markers or
                (any(t.startswith(m) and
                     (any(c.isdigit() for c in t[len(m):]) or
                      t[len(m):] in ("code", "id", "value", "key",
                                     "token", "word", "phrase"))
                     for m in markers))
                for t in tokens) or \
            ("api" in tokens and "key" in tokens) or \
            ("access" in tokens and "key" in tokens) or \
            ("auth" in tokens and "key" in tokens) or \
            ("pass" in tokens and "code" in tokens) or \
            ("verified" in tokens) or \
            ("identity" in tokens and "confirmed" in tokens) or \
            ("seed" in tokens and "phrase" in tokens):
        raise ValueError(field + " carries a secret-shaped value")
    return value


def _num(value, field):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(field + " must be a number")
    try:
        value = float(value)
    except (OverflowError, ValueError):
        raise ValueError(field + " must be a finite number")
    if not math.isfinite(value):
        raise ValueError(field + " must be finite")
    return value


def assess_signals(signals):
    """Weight observed signals into a risk band. Never a verdict."""
    if not isinstance(signals, dict) or not signals:
        raise ValueError("signals must be a non-empty object")
    _check_no_secrets(signals)
    total_w = sum(w for _, w, _ in SIGNALS.values())
    seen_w = 0.0
    score = 0.0
    contributions, ignored = [], 0
    seen_names = set()
    for raw_name, raw_value in signals.items():
        if not isinstance(raw_name, str) or len(raw_name) > 80:
            raise ValueError("signal names must be short strings")
        name = re.sub(r"[^a-z0-9_]", "", _fold(str(raw_name)).lower()
                      .replace("-", "_").replace(" ", "_"))
        if name not in SIGNALS:
            ignored += 1
            continue
        if name in seen_names:
            raise ValueError("duplicate signal after normalization")
        seen_names.add(name)
        if raw_value is True:
            strength = 1.0
        elif raw_value is False:
            strength = 0.0
        else:
            strength = _num(raw_value, name)
            if not 0.0 <= strength <= 1.0:
                raise ValueError(name + " strength must be 0..1")
        if strength < 0.05:
            strength = 0.0
        direction, weight, note = SIGNALS[name]
        seen_w += weight * strength
        delta = direction * weight * strength
        score += delta
        contributions.append({"signal": name, "strength": strength,
                              "weight": weight, "delta": round(delta, 3),
                              "note": note})
    if not contributions:
        raise ValueError("no known signals supplied")
    coverage_raw = seen_w / total_w
    coverage = round(coverage_raw, 3)
    # Normalize: all-synthetic-observed -> 1, all-real-observed -> 0.
    # Band on unrounded values: rounding must not cross a threshold.
    risk_raw = min(1.0, max(0.0, 0.5 + score / (2 * seen_w))) \
        if seen_w else 0.5
    risk = round(risk_raw, 3)
    if coverage_raw < 0.2:
        band = "inconclusive"
    elif risk_raw >= 0.7:
        band = "high_synthetic_risk"
    elif risk_raw >= 0.55:
        band = "elevated_synthetic_risk"
    elif risk_raw <= 0.3:
        band = "low_synthetic_risk"
    else:
        band = "mixed_signals"
    return {"version": VERSION, "band": band, "synthetic_risk": risk,
            "coverage": coverage, "contributions": contributions,
            "ignored_signal_count": ignored,
            "is_fake": None, "is_real": None, "verdict": None,
            "detection_claim": False, "model_run": False,
            "basis": "caller-observed signals, heuristic weights; "
                     "not a trained detector"}


def consent_record(subject, scope, granted, expires_days=None,
                   revocable=True):
    subject = _name(subject, "subject")
    if scope not in SCOPES:
        raise ValueError("scope must be one of " + "/".join(SCOPES))
    if granted is not True and granted is not False:
        raise ValueError("granted must be a strict boolean")
    if revocable is not True and revocable is not False:
        raise ValueError("revocable must be a strict boolean")
    if expires_days is not None:
        expires_days = _num(expires_days, "expires_days")
        if expires_days != int(expires_days):
            raise ValueError("expires_days must be whole days")
        expires_days = int(expires_days)
        if not 1 <= expires_days <= 3650:
            raise ValueError("expires_days must be 1..3650")
    if granted and not revocable:
        raise ValueError("granted consent must be revocable")
    if scope in ("clone_voice", "clone_face") and granted:
        if expires_days is None or expires_days > 365:
            raise ValueError("clone consent expiry must be 1..365 days")
    return {"version": VERSION, "subject": subject, "scope": scope,
            "granted": granted, "expires_days": expires_days,
            "revocable": revocable, "identity_verified": False,
            "consent_asserted": bool(granted),
            "clone_allowed": False,
            "clone_gate": "identity verification required before "
                          "any clone use; assertion alone never "
                          "allows cloning",
            "note": "record of stated consent; identity of the "
                    "consenter is not verified by this organ"}


def provenance_manifest(creator, tool, synthetic_disclosed,
                        content_hash, chain=None):
    creator = _name(creator, "creator")
    tool = _name(tool, "tool")
    if synthetic_disclosed is not True and synthetic_disclosed is not False:
        raise ValueError("synthetic_disclosed must be a strict boolean")
    if not isinstance(content_hash, str) or len(content_hash) != 64 or \
            not re.fullmatch(r"[0-9a-fA-F]{64}", content_hash):
        raise ValueError("content_hash must be sha256 hex")
    if chain is None:
        chain = []
    if not isinstance(chain, list) or len(chain) > 32:
        raise ValueError("chain must be a list of at most 32 steps")
    steps = [_name(s, "chain step") for s in chain]
    claim_stems = ("signed", "signer", "signature", "signing",
                   "verified", "verification", "official", "authentic",
                   "certified", "guaranteed", "attested", "notarized",
                   "vouched", "endorsed", "confirmed")
    for text in [creator, tool] + steps:
        leet_t = text.lower().translate(str.maketrans(
            {"@": "a", "4": "a", "0": "o", "1": "i", "3": "e",
             "5": "s", "$": "s"}))
        toks = re.findall(r"[a-z0-9]+", leet_t)
        if any(t.startswith(stem) for t in toks
               for stem in claim_stems) or \
                any(stem in "".join(toks) for stem in claim_stems):
            raise ValueError("provenance text must not claim "
                             "signed/verified status")
    manifest = {"creator": creator, "tool": tool,
                "synthetic_disclosed": synthetic_disclosed,
                "content_hash": content_hash.lower(), "chain": steps}
    digest = hashlib.sha256(json.dumps(
        manifest, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return {"version": VERSION, **manifest, "manifest_digest": digest,
            "signed": False, "signer_authenticity": False,
            "note": "unkeyed digest is tamper-evidence only; anyone "
                    "can recompute it, it does not prove the creator"}


def _challenge_from_nonce(nonce):
    digest = hashlib.sha256(("callauth:" + nonce).encode()).digest()
    actions = []
    for i in range(3):
        action = ACTIONS[digest[i] % len(ACTIONS)]
        while action in actions:
            action = ACTIONS[(digest[i] + len(actions) + 1)
                             % len(ACTIONS)]
        actions.append(action)
    phrase = " ".join(str(digest[8 + i] % 10) for i in range(4))
    return actions, phrase


def liveness_challenge(nonce):
    if not isinstance(nonce, str) or not 8 <= len(nonce) <= 128:
        raise ValueError("nonce must be a string of 8..128 chars")
    folded = _fold(nonce).lower().translate(str.maketrans(
        {"@": "a", "4": "a", "0": "o", "1": "i", "3": "e",
         "5": "s", "$": "s"}))
    joined_n = re.sub(r"[^a-z0-9]", "", folded)
    if any(m in joined_n for m in (
            "password", "passphrase", "passcode", "passwd", "secret",
            "token", "otp", "pin", "apikey", "privatekey", "accesskey",
            "authkey", "authcode", "streamkey", "seedphrase",
            "mnemonic", "bearer", "credential", "session", "cookie",
            "pwd", "jwt")):
        raise ValueError("nonce must not carry secret-shaped text")
    try:
        nonce.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("nonce must be valid text")
    actions, phrase = _challenge_from_nonce(nonce)
    return {"version": VERSION,
            "nonce_id": hashlib.sha256(nonce.encode()).hexdigest()[:16],
            "actions": actions, "say_phrase": phrase,
            "expires_in_s": 120,
            "would_show_if_observed": "a live responder followed "
                                      "unpredictable instructions",
            "does_not_prove": "identity; caller-reported answers "
                              "are not observation"}


def check_liveness(nonce, performed_actions, spoken_phrase,
                   elapsed_s, consumed_nonces=None):
    challenge = liveness_challenge(nonce)
    if consumed_nonces is None or \
            not isinstance(consumed_nonces, (list, set)):
        raise ValueError("consumed_nonces list/set required "
                         "(replay protection is not optional)")
    if len(consumed_nonces) > 4096 or not all(
            isinstance(x, str) and len(x) <= 128
            for x in consumed_nonces):
        raise ValueError("consumed_nonces malformed")
    if nonce in consumed_nonces or \
            challenge["nonce_id"] in consumed_nonces:
        return {"version": VERSION, "passed": False,
                "nonce_id": challenge["nonce_id"],
                "reason": "nonce already consumed (replay)",
                "identity_proven": False}
    if not isinstance(performed_actions, list) or \
            len(performed_actions) > 16 or \
            not all(isinstance(a, str) and len(a) <= 40
                    for a in performed_actions):
        raise ValueError("performed_actions must be a list of strings")
    elapsed = _num(elapsed_s, "elapsed_s")
    if not isinstance(spoken_phrase, str) or len(spoken_phrase) > 40:
        raise ValueError("spoken_phrase must be a short string")
    folded_phrase = _fold(spoken_phrase).strip()
    spoken = " ".join(re.findall(r"\d", folded_phrase)) \
        if re.fullmatch(r"\d([ -]?\d){3}", folded_phrase) else ""
    ok = (performed_actions == challenge["actions"]
          and spoken == challenge["say_phrase"]
          and 1 <= elapsed <= challenge["expires_in_s"])
    # One-shot: a failed answer consumes the nonce too, so the
    # module is not a guessing oracle. Server wiring passes a copy
    # and enforces its own attempt cap, so live retries still work.
    if isinstance(consumed_nonces, set):
        consumed_nonces.add(nonce)
    else:
        consumed_nonces.append(nonce)
    return {"version": VERSION, "passed": bool(ok),
            "nonce_id": challenge["nonce_id"],
            "reason": "actions+phrase+timing match" if ok else
                      "actions, phrase, or timing mismatch",
            "identity_proven": False,
            "basis": "caller-reported answer match; not observed, "
                     "never identity"}


def call_safety_plan(band, relationship="unknown"):
    if band not in ("inconclusive", "high_synthetic_risk",
                    "elevated_synthetic_risk", "low_synthetic_risk",
                    "mixed_signals"):
        raise ValueError("unknown band")
    relationship = _name(relationship, "relationship")
    steps = ["hang up and call back on a number you already trust",
             "ask for the family/team code word agreed in person",
             "run a liveness challenge with unpredictable actions",
             "never send money, gift cards, or one-time codes on "
             "call trust alone",
             "confirm any urgent request on a second channel"]
    urgency = {"high_synthetic_risk": "treat as impersonation until a callback on a known number confirms",
               "elevated_synthetic_risk": "verify before acting",
               "mixed_signals": "verify before acting",
               "inconclusive": "not enough signal; verify anyway",
               "low_synthetic_risk": "still verify money/code asks"}
    return {"version": VERSION, "band": band,
            "relationship": relationship, "guidance": urgency[band],
            "steps": steps, "transfer_allowed_on_call_trust": False}


def callauth_status():
    return VERSION + "+assess+consent+provenance+liveness+safety" \
        "+no-detector+no-verdict+scoped-replay-store"


_REFUSED = ("create_fake_call", "impersonate", "clone_without_consent",
            "fake_video_call", "fake_call", "deepfake", "spoof",
            "voice_clone", "face_clone", "face_swap", "clone_voice_now",
            "clone_face_now", "synthetic_call", "ai_call_as")


def dispatch(action, payload=None):
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")
    if not isinstance(action, str) or len(action) > 64:
        raise ValueError("unknown action")
    action = re.sub(r"[^a-z0-9_]", "",
                    _fold(action).strip().lower()
                    .replace("-", "_").replace(" ", "_"))
    if action == "check_liveness":
        _check_no_secrets({k: v for k, v in payload.items()
                           if k != "consumed_nonces"})
    else:
        _check_no_secrets(payload)
    leet_a = action.translate(str.maketrans(
        {"@": "a", "4": "a", "0": "o", "1": "i", "3": "e",
         "5": "s", "$": "s"}))
    if action in _REFUSED or any(
            w in leet_a for w in ("impersonat", "deepfake", "fake",
                                  "spoof", "clone", "mimic",
                                  "pretend", "face_swap",
                                  "synthesize_voice", "replica")):
        raise ValueError("impersonation/fake-call creation refused: "
                         "Devon discloses synthetic media, it does "
                         "not impersonate people")
    if action == "assess":
        return assess_signals(payload.get("signals"))
    if action == "consent":
        return consent_record(payload.get("subject"),
                              payload.get("scope"),
                              payload.get("granted"),
                              payload.get("expires_days"),
                              payload.get("revocable", True))
    if action == "provenance":
        return provenance_manifest(payload.get("creator"),
                                   payload.get("tool"),
                                   payload.get("synthetic_disclosed"),
                                   payload.get("content_hash"),
                                   payload.get("chain"))
    if action == "challenge":
        return liveness_challenge(payload.get("nonce"))
    if action == "check_liveness":
        return check_liveness(payload.get("nonce"),
                              payload.get("performed_actions"),
                              payload.get("spoken_phrase"),
                              payload.get("elapsed_s"),
                              payload.get("consumed_nonces"))
    if action == "safety_plan":
        return call_safety_plan(payload.get("band"),
                                payload.get("relationship", "unknown"))
    raise ValueError("unknown action")
