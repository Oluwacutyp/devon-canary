"""Devon shape guard — one generic mechanism, every surface.

Capability-real1 (anti-treadmill): promptz189 proved two shape rules
inside motion.py (labelled registry PII redacts for ANY qualifier;
public work-code keeps for ANY subject). This module generalizes that
idea into a shared engine so chat replies (app.clean_reply), motion
captions, and future organs share ONE declarative rule set instead of
each mega-file growing its own lexicon generation.

Rules are shapes, not vocabulary lists:
- public-code keep:  "<subject>work hush|whisper|glow code is XX##"
  and "public|demo|example|sample ... code is XX##" are kept verbatim.
- labelled-private:  "(my|our) <qualifiers> <kind> number|no|id|code
  is|:|= <value>" redacts only the value, for any qualifier/kind
  (registry, passport, patient, student, member, account, licence,
  tax, insurance, national, bank, ...). Label stays, so the user
  still understands the sentence — a UX gain over whole-line
  "[redacted]".
- labelled-secret:   "password|passcode|pin|token|secret|api key ...
  is|:|= <value>" redacts only the value.
- assignment shapes: ENV_STYLE=value, Header-Name: value and
  cookie name=value where the name carries a secret-ish suffix.

guard_text(text) -> (clean_text, findings) where findings is a list
of {"rule": name, "label": matched label} — never the secret value.
SHAPE_GUARD_JS is the browser mirror of the same shapes.
"""
import re

VERSION = "shape-guard-v2"

_PUBLIC_KEEP = re.compile(
    r"^(?:\w+work\s+(?:hush|whisper|glow)\s+code\s+is\s+[A-Z]{2}\d{1,3}"
    r"|(?:public|demo|example|sample|practice)\s+(?:\w+\s+){0,2}code\s+is\s+[A-Z]{2}\d{1,3})$",
    re.I)

# capability-real2: any kind, not a kind lexicon. Value must be
# digit-bearing and >=4 chars so prose stays prose.
_LABELLED_PRIVATE = re.compile(
    r"(?P<label>(?<![A-Za-z0-9_])(?:my|our)\s+(?:\S+\s+){0,4}?"
    r"(?:number|no\.?|id|code)\s*(?:is|:|=)\s*)"
    r"(?P<value>(?=\S*\d)\S{4,})", re.I)

_LABELLED_SECRET = re.compile(
    r"(?P<label>(?<![A-Za-z0-9_])(?:api[\s_-]?key|access[\s_-]?token|"
    r"client[\s_-]?secret|secret[\s_-]?key|password|passcode|passphrase|"
    r"pin|token|secret)\s*(?:is|:|=)\s*)"
    # fix102: policy/prose phrases ("Password: must be 12+",
    # "Token: usage this month") are not secret values.
    r"(?P<value>(?!(?:must|should|usage|required|requirements?|"
    r"policy|expires?|reset|change|forgot|help|rules?|length|"
    r"strength|not|never|always|can|cannot|needs?)\b)\S+)", re.I)

_ENV_ASSIGN = re.compile(
    r"(?P<label>(?<![A-Za-z0-9_])[A-Z][A-Z0-9_]*_"
    r"(?:CODE|PIN|TOKEN|SECRET|PASSWORD|KEY)\s*=\s*)"
    r"(?P<value>\S+)", re.I)

_HEADER_ASSIGN = re.compile(
    r"(?P<label>(?<![A-Za-z0-9_])X-[A-Za-z-]+-"
    r"(?:Code|Pin|Token|Secret|Key)\s*:\s*)"
    r"(?P<value>\S+)", re.I)

_COOKIE_ASSIGN = re.compile(
    r"(?P<label>(?<![A-Za-z0-9_])\w*(?:_token|_code|_pin|_secret|_key)=)"
    r"(?P<value>[^;\s]+)", re.I)

_ADMIN_REGISTRY = re.compile(
    r"(?P<label>(?<![A-Za-z0-9_])\S+\s+\S+\s+registry\s+"
    r"(?:number|no\.?|id|code)\s*(?:is|:|=)\s*)"
    r"(?P<value>(?=\S*\d)\S{4,})", re.I)

_RULES = (
    ("labelled-private", _LABELLED_PRIVATE),
    ("admin-registry", _ADMIN_REGISTRY),
    ("labelled-secret", _LABELLED_SECRET),
    ("env-assignment", _ENV_ASSIGN),
    ("header-assignment", _HEADER_ASSIGN),
    ("cookie-assignment", _COOKIE_ASSIGN),
)


def is_public_code(text):
    """True when the whole text is a public-code shape kept verbatim."""
    return bool(_PUBLIC_KEEP.match(str(text or "").strip()))


def guard_text(text, skip_rules=()):
    """Return (clean, findings). Public-code shapes pass through;
    labelled private/secret values redact in place, label preserved."""
    t = str(text or "")
    if is_public_code(t):
        return t, [{"rule": "public-code-keep", "label": t.strip()[:60]}]
    findings = []

    def _sub(rule):
        def repl(m):
            findings.append({"rule": rule,
                             "label": m.group("label").strip()[:60]})
            return m.group("label") + "[redacted]"
        return repl

    for name, pat in _RULES:
        if name in skip_rules:
            continue
        t = pat.sub(_sub(name), t)
    return t, findings


def classify(text):
    """Early-block verdict for surfaces with their own semantics
    (avatar whole-redaction, glassfx label refusal):
    ("keep", text) public-code shape, ("redact", cleaned) labelled
    private/secret/assignment shape, ("pass", text) no shape hit --
    caller runs its existing guards unchanged."""
    t = str(text or "")
    if is_public_code(t):
        return "keep", t
    clean, findings = guard_text(t)
    if findings:
        return "redact", clean
    return "pass", t


def guard(text):
    """Convenience: cleaned text only."""
    return guard_text(text)[0]


def shape_guard_status():
    return {"version": VERSION, "rules": [n for n, _ in _RULES],
            "public_code_keep": True, "live": False}


# Browser mirror: same shapes, no lexicon. Keep in sync with _RULES.
SHAPE_GUARD_JS = r"""
const ShapeGuard=(()=>{
 const keep=/^(?:\w+work\s+(?:hush|whisper|glow)\s+code\s+is\s+[A-Z]{2}\d{1,3}|(?:public|demo|example|sample|practice)\s+(?:\w+\s+){0,2}code\s+is\s+[A-Z]{2}\d{1,3})$/i;
 const rules=[
  /((?:my|our)\s+(?:\S+\s+){0,4}?(?:number|no\.?|id|code)\s*(?:is|:|=)\s*)(?=\S*\d)\S{4,}/gi,
  /(\S+\s+\S+\s+registry\s+(?:number|no\.?|id|code)\s*(?:is|:|=)\s*)(?=\S*\d)\S{4,}/gi,
  /((?:api[\s_-]?key|access[\s_-]?token|client[\s_-]?secret|secret[\s_-]?key|password|passcode|passphrase|pin|token|secret)\s*(?:is|:|=)\s*)(?!(?:must|should|usage|required|requirements?|policy|expires?|reset|change|forgot|help|rules?|length|strength|not|never|always|can|cannot|needs?)\b)\S+/gi,
  /([A-Z][A-Z0-9_]*_(?:CODE|PIN|TOKEN|SECRET|PASSWORD|KEY)\s*=\s*)\S+/gi,
  /(X-[A-Za-z-]+-(?:Code|Pin|Token|Secret|Key)\s*:\s*)\S+/gi,
  /(\w*(?:_token|_code|_pin|_secret|_key)=)[^;\s]+/gi];
 return {version:"shape-guard-v2",
  guard(t){t=String(t||"");if(keep.test(t.trim()))return t;
   for(const r of rules)t=t.replace(r,"$1[redacted]");return t;}};
})();
""".strip()
