"""Silent Tech vCard + businessInteractionPills organ (silenttech-v1).

Native: RFC6350-subset vCard build/parse/validate, business
interaction pill planning (call/message/email/web/directions/book/
save/share) with allowlisted deep links, and honest verify/fallback
routing. Nothing is sent, dialled, paid, booked or verified here:
verification is self-asserted unless an external proof is named, and
fallback never upgrades an unverified channel to "verified".
"""
import re, unicodedata
from urllib.parse import quote

VERSION = "silenttech-v1"
MAX = 500
_SECRET_WORDS = ("password","passwd","passcode","secret","token","api_key",
 "apikey","private_key","credential","cookie","session","otp","pin_code",
 "authorization","bearer","client_secret","refresh_token","access_token")
_BAD = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069\ufeff\u200b-\u200f\u00ad\u2028\u2029\ud800-\udfff]")
_HOMO = str.maketrans({"а":"a","е":"e","о":"o","р":"p","с":"c","у":"y","х":"x","і":"i","ѕ":"s","А":"A","В":"B","Е":"E","К":"K","М":"M","Н":"H","О":"O","Р":"P","С":"C","Т":"T","Х":"X"})
_EMAIL = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?(\.[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?)+$")
_HOST = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?(\.[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?)+$")
_PHONE = re.compile(r"^\+[1-9]\d{6,14}$")
_URL = re.compile(r"^https://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(:\d{1,5})?(/[^\s]*)?$")
_ACTIONS = ("catalog","vcard_build","vcard_parse","vcard_validate",
 "interaction_pills","verify_fallback")
_REFUSED = ("send","dial","call_now","pay","book_now","message_now",
 "verify_identity","import_contacts","export_contacts","scrape","upload")
_PILLS = {
 "call": ("tel", "Voice call"),
 "message": ("sms", "Text message"),
 "whatsapp": ("https://wa.me/", "WhatsApp chat"),
 "email": ("mailto", "Email"),
 "website": ("https", "Website"),
 "directions": ("https://www.google.com/maps/search/?api=1&query=", "Directions"),
 "book": ("https", "Book appointment"),
 "save_contact": ("vcard", "Save contact"),
 "share": ("share", "Share card"),
}
# fallback chains: preferred -> honest substitutes, never silent upgrade
_FALLBACK = {
 "whatsapp": ["message","call","email"],
 "message": ["call","email"],
 "call": ["message","email"],
 "book": ["website","call","email"],
 "directions": ["website"],
 "email": ["message","call"],
 "website": ["email","call"],
}

def silenttech_status():
    return {"version": VERSION, "actions": list(_ACTIONS),
            "pills": sorted(_PILLS), "sends": False, "verifies": False}

def _clean(v, field, cap=MAX):
    if not isinstance(v, str):
        raise ValueError(field + " must be text")
    v = unicodedata.normalize("NFKC", v)
    v = _BAD.sub("", v).strip()
    if len(v) > cap:
        raise ValueError(field + " too long")
    v = v.replace("\t", " ")
    low = v.translate(_HOMO).lower()
    squashed = re.sub(r"[^a-z0-9]", "", low)
    labels = ("password","passwd","passcode","apikey","privatekey","secret",
              "token","credential","cookie","session","otp","pin","pwd")
    for w in labels:
        if re.search(r"(?<![a-z])" + w + r"(?![a-z])\s*(is\s+|[:=]\s*|\s+)[\"']?\S{3,}", low.replace("-","").replace("_","")):
            raise ValueError(field + " looks like a secret; refused")
    if re.search(r"\b(bearer|basic)\s+[A-Za-z0-9._+/=-]{8,}", low):
        raise ValueError(field + " looks like a secret; refused")
    if re.search(r"(-----begin|eyJ[A-Za-z0-9_-]{8,}\.|\bsk-[A-Za-z0-9_-]{8,}|\bghp_[A-Za-z0-9]{8,}|\bgithub_pat_[A-Za-z0-9_]{8,})", v, re.I):
        raise ValueError(field + " looks like a secret; refused")
    return v

_ALIASES = {"pass","pwd","jwt","creds","auth","private","passwd","passcode"}
def _guard_payload(p, depth=0):
    if depth > 4:
        raise ValueError("payload nested too deep")
    if isinstance(p, dict):
        if len(p) > 40:
            raise ValueError("too many fields")
        for k, v in p.items():
            if not isinstance(k, str) or len(k) > 64:
                raise ValueError("bad field name")
            kl = re.sub(r"[^a-z0-9]", "", k.translate(_HOMO).lower()
                        .replace("@","a").replace("0","o").replace("3","e").replace("1","i"))
            if kl in _ALIASES or any(re.sub(r"[^a-z]","",w) in kl for w in _SECRET_WORDS):
                raise ValueError("secret-shaped field refused")
            _guard_payload(v, depth+1)
    elif isinstance(p, list):
        if len(p) > 50:
            raise ValueError("list too long")
        for v in p:
            _guard_payload(v, depth+1)
    elif isinstance(p, str):
        if len(p) > 20000:
            raise ValueError("field too large")
        _clean(p, "field", 20000) if len(p) <= 500 else None
        if len(p) > 500 and re.search(r"(password|api[-_ ]?key|private[-_ ]?key)\s*[:=]", p, re.I):
            raise ValueError("secret-shaped text refused")
    elif p is not None and not isinstance(p, (int, float, bool)):
        raise ValueError("bad field type")

def _phone(v, field="phone"):
    v = _clean(v, field, 32)
    v = re.sub(r"[\s().-]", "", v)
    if v.startswith("00"):
        v = "+" + v[2:]
    if not v.isascii() or not _PHONE.match(v):
        raise ValueError(field + " must be E.164 (+countrycode...)")
    return v

def _email(v):
    v = _clean(v, "email", 254).lower()
    if not v.isascii() or ".." in v or not _EMAIL.match(v):
        raise ValueError("bad email")
    return v

def _url(v, field="url"):
    v = _clean(v, field, 500)
    if not v.isascii() or not _URL.match(v) or "@" in v.split("/")[2] or \
       any(c in v for c in '<>"`\\${} '):
        raise ValueError(field + " must be a plain https URL")
    hostport = v.split("/")[2]
    host, _, port = hostport.partition(":")
    if not _HOST.match(host) or (port and not (port.isdigit() and 1 <= int(port) <= 65535)):
        raise ValueError(field + " must be a plain https URL")
    return v

def _esc(v):
    return v.replace("\\","\\\\").replace("\n","\\n").replace(",","\\,").replace(";","\\;")

def _fold(line):
    out, cur = [], ""
    for ch in line:
        if len((cur+ch).encode()) > 73:
            out.append(cur); cur = " " + ch
        else:
            cur += ch
    out.append(cur)
    return "\r\n".join(out)

def _card_fields(p):
    name = _clean(p.get("name",""), "name", 120)
    if not name:
        raise ValueError("name required")
    f = {"name": name}
    for k, cap in (("org",120),("title",120),("note",300),("address",200)):
        if p.get(k):
            f[k] = _clean(p[k], k, cap)
    if p.get("phone"):
        f["phone"] = _phone(p["phone"])
    if p.get("email"):
        f["email"] = _email(p["email"])
    if p.get("url"):
        f["url"] = _url(p["url"])
    return f

def _vcard_build(p):
    f = _card_fields(p)
    lines = ["BEGIN:VCARD","VERSION:4.0","FN:"+_esc(f["name"])]
    if f.get("org"): lines.append("ORG:"+_esc(f["org"]))
    if f.get("title"): lines.append("TITLE:"+_esc(f["title"]))
    if f.get("phone"): lines.append("TEL;VALUE=uri:tel:"+f["phone"])
    if f.get("email"): lines.append("EMAIL:"+f["email"])
    if f.get("url"): lines.append("URL:"+f["url"])
    if f.get("address"): lines.append("ADR:;;"+_esc(f["address"])+";;;;")
    if f.get("note"): lines.append("NOTE:"+_esc(f["note"]))
    lines.append("END:VCARD")
    text = "\r\n".join(_fold(l) for l in lines) + "\r\n"
    return {"vcard": text, "fields": sorted(f), "bytes": len(text.encode()),
            "exported": False, "note": "text only; saving/sharing is the client action"}

def _unescape(val):
    out, i = [], 0
    while i < len(val):
        if val[i] == "\\" and i+1 < len(val):
            n = val[i+1]
            out.append({"n":" ","N":" ",",":",",";":";","\\":"\\"}.get(n, n)); i += 2
        else:
            out.append(val[i]); i += 1
    return "".join(out)

def _vcard_parse(p):
    raw = p.get("vcard","")
    if not isinstance(raw, str) or len(raw) > 20000:
        raise ValueError("vcard text required (<=20000 chars)")
    raw = unicodedata.normalize("NFKC", raw)
    lines = re.sub(r"\r\n[ \t]|\n[ \t]", "", raw).split("\r\n")
    if len(lines) == 1:
        lines = raw.split("\n")
    lines = [l.strip() for l in lines if l.strip()]
    if not lines or lines[0].upper() != "BEGIN:VCARD" or lines[-1].upper() != "END:VCARD":
        raise ValueError("not a vCard (BEGIN/END missing)")
    out, seen = {}, []
    for l in lines[1:-1]:
        if ":" not in l:
            raise ValueError("malformed vCard line")
        key, val = l.split(":",1)
        key = key.split(";")[0].upper()
        if "." in key:
            key = key.split(".",1)[1]
        if not re.fullmatch(r"[A-Z0-9-]{1,32}", key):
            raise ValueError("bad vCard property name")
        kn = re.sub(r"[^a-z]","",key.lower())
        if kn in ("key","xkey","xapikey","xprivatekey","xauth") or \
           any(re.sub(r"[^a-z]","",w) in kn for w in _SECRET_WORDS):
            raise ValueError("secret-shaped vCard property refused")
        if key in ("BEGIN","END"):
            raise ValueError("nested/concatenated vCard refused")
        if key in seen and key in ("FN","TEL","EMAIL","URL","VERSION"):
            raise ValueError("duplicate vCard property refused")
        seen.append(key)
        if key == "VERSION":
            if val.strip() not in ("3.0","4.0"):
                raise ValueError("unsupported vCard VERSION")
            continue
        raw_val = val
        val = _clean(_unescape(val), key.lower(), 500)
        if key == "FN": out["name"] = val
        elif key == "ORG": out["org"] = val
        elif key == "TITLE": out["title"] = val
        elif key == "TEL":
            out["phone"] = _phone(val[4:] if val.lower().startswith("tel:") else val)
        elif key == "EMAIL": out["email"] = _email(val)
        elif key == "URL": out["url"] = _url(val)
        elif key == "ADR":
            parts = [x for x in (_unescape(x) for x in raw_val.split(";")) if x.strip()]
            if parts: out["address"] = _clean(", ".join(parts), "address", 200)
        elif key == "NOTE": out["note"] = val
    if "VERSION" not in seen:
        raise ValueError("vCard VERSION missing")
    if not out.get("name"):
        raise ValueError("vCard FN missing")
    return {"card": out, "properties": seen, "imported": False}

def _pill(kind, f, p):
    scheme, label = _PILLS[kind]
    href, needs = None, None
    if kind == "call" and f.get("phone"): href = "tel:"+f["phone"]
    elif kind == "message" and f.get("phone"): href = "sms:"+f["phone"]
    elif kind == "whatsapp" and f.get("phone"): href = "https://wa.me/"+f["phone"][1:]
    elif kind == "email" and f.get("email"): href = "mailto:"+f["email"]
    elif kind in ("website","book") and f.get("url"): href = f["url"]
    elif kind == "directions" and f.get("address"):
        href = scheme + quote(f["address"])
    elif kind == "save_contact": href = "data:text/vcard;charset=utf-8," + quote(_vcard_build(p)["vcard"])
    elif kind == "share": href, needs = None, "share_sheet"
    else:
        needs = {"call":"phone","message":"phone","whatsapp":"phone",
                 "email":"email","website":"url","book":"url",
                 "directions":"address","share":"share_sheet"}.get(kind)
    return {"kind": kind, "label": label, "href": href,
            "enabled": href is not None,
            "needs": needs, "executes": False}

def _pills(p):
    f = _card_fields(p)
    want = p["pills"] if "pills" in p else ["call","message","whatsapp","email","website",
                              "directions","book","save_contact","share"]
    if not isinstance(want, list) or len(want) > len(_PILLS):
        raise ValueError("pills must be a list of known kinds")
    pills, seen = [], set()
    for k in want:
        if not isinstance(k, str) or k not in _PILLS:
            raise ValueError("unknown pill")
        if k in seen:
            continue
        seen.add(k); pills.append(_pill(k, f, p))
    return {"business": f["name"], "pills": pills,
            "note": "plan only; tapping/sending is the client action"}

def _verify_fallback(p):
    """Honest routing: a channel is usable only as claimed; verified
    requires named external proof, which we do not perform."""
    chans = p.get("channels")
    if not isinstance(chans, list) or not chans or len(chans) > 9:
        raise ValueError("channels list required")
    by = {}
    for c in chans:
        if not isinstance(c, dict):
            raise ValueError("channel must be an object")
        _guard_payload(c)
        kind = c.get("kind")
        if not isinstance(kind, str) or kind not in _PILLS:
            raise ValueError("unknown channel kind")
        status = c.get("status","unverified")
        if status not in ("verified","self_asserted","unverified","unavailable"):
            raise ValueError("bad channel status")
        if kind in by:
            raise ValueError("duplicate channel refused")
        proof = c.get("proof")
        proof_ok = isinstance(proof, dict) and \
            proof.get("method") in ("carrier_lookup","domain_dns","otp_challenge","registry") and \
            isinstance(proof.get("reference"), str) and len(proof["reference"].strip()) >= 8
        if status == "verified" and not proof_ok:
            status = "self_asserted"  # downgrade: claim without structured proof
        by[kind] = {"kind": kind, "status": status,
                    "proof_named": bool(proof_ok), "verified_by_us": False}
    prefer = p.get("prefer") or next(iter(by))
    if not isinstance(prefer, str) or prefer not in _PILLS:
        raise ValueError("bad prefer")
    order = [prefer] + _FALLBACK.get(prefer, [])
    chosen, tried = None, []
    for k in order:
        c = by.get(k)
        if not c:
            tried.append({"kind":k,"result":"not_offered"}); continue
        if c["status"] == "unavailable":
            tried.append({"kind":k,"result":"unavailable"}); continue
        chosen = c; tried.append({"kind":k,"result":"chosen"}); break
    return {"prefer": prefer, "chosen": chosen, "tried": tried,
            "fallback_used": bool(chosen and chosen["kind"] != prefer),
            "trust_downgrade": bool(chosen and prefer in by and
                {"verified":3,"self_asserted":2,"unverified":1,"unavailable":0}[chosen["status"]] <
                {"verified":3,"self_asserted":2,"unverified":1,"unavailable":0}[by[prefer]["status"]]),
            "honest_note": "verified means proof was named by caller; "
                           "we did not verify identity or channel ownership"}

def silenttech_action(action, payload=None):
    action = str(action or "").lower().strip()
    p = payload or {}
    _guard_payload(p)
    if action in _REFUSED:
        raise ValueError(action + " refused: plan/guard only, no execution")
    if action == "catalog":
        return {"version": VERSION, "pills": {k: v[1] for k,v in _PILLS.items()},
                "fallback": _FALLBACK, "external": "identity/channel verification",
                "caution": "Silent Tech lead is a claim, not proof; native subset only"}
    if action == "vcard_build": return _vcard_build(p)
    if action == "vcard_parse": return _vcard_parse(p)
    if action == "vcard_validate":
        r = _vcard_parse(p)
        return {"valid": True, "properties": r["properties"],
                "has_contact": any(k in r["card"] for k in ("phone","email","url"))}
    if action == "interaction_pills": return _pills(p)
    if action == "verify_fallback": return _verify_fallback(p)
    raise ValueError("unknown action")
