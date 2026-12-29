"""Jianghu living world organ (jianghu-v3).

Deterministic, plan/state-only living-world engine for Devon:
cultivation / vampire / werewolf / dragon-blood / warlock paths set in
Lagos, with awakening, quests, XP, equipment, decisions, VIP tiers and
dormant states. Admin paths exist in world data but are dormant and
server-granted only; every self-claim is refused. No purchase, no
real-money. Trust boundary (breaker v1/v2): this organ is stateless, so
caller-supplied xp/state/vip are echoed as *declared, unverified*;
vip_effective is always "none" here and progression truth belongs to
the persistence layer, never to a supplied dict.
"""
import base64
import codecs
import hashlib
import math
import re
import unicodedata

VERSION = "jianghu-v3"
XP_CAP = 10 ** 9

PATHS = {
    "cultivation": {"label": "Cultivation", "resource": "qi",
                    "stages": ["body-tempering", "qi-gathering",
                               "foundation", "core-formation",
                               "nascent-soul", "soul-transformation"]},
    "vampire": {"label": "Vampire", "resource": "blood",
                "stages": ["fledgling", "neonate", "ancilla",
                           "elder", "methuselah", "antediluvian"]},
    "werewolf": {"label": "Werewolf", "resource": "rage",
                 "stages": ["cub", "cliath", "fostern", "adren",
                            "athro", "elder"]},
    "dragon_blood": {"label": "Dragon Blood", "resource": "draconic-essence",
                     "stages": ["dormant-blood", "stirring", "scaled",
                                "winged", "wyrmheart", "ancient-dragon"]},
    "warlock": {"label": "Warlock", "resource": "pact",
                "stages": ["initiate", "pactbound", "hexer",
                           "covenant", "archwarlock", "patron-touched"]},
}
ADMIN_PATHS = {
    "lagos_warden": "Lagos Warden (admin, dormant)",
    "sect_elder": "Sect Elder (admin, dormant)",
    "night_market_arbiter": "Night Market Arbiter (admin, dormant)",
}
DISTRICTS = ["Lekki", "Ikeja", "Surulere", "Yaba", "Victoria Island",
             "Ajah", "Ikorodu", "Apapa", "Mushin", "Agege"]
VIP_TIERS = {"none": 0, "bronze": 1, "silver": 2, "gold": 3,
             "platinum": 4, "sovereign": 5}
EQUIPMENT_SLOTS = ["weapon", "armor", "talisman", "mount", "relic"]
RARITIES = ["common", "uncommon", "rare", "epic", "legendary", "mythic"]
QUEST_KINDS = ["hunt", "escort", "gather", "investigate", "duel",
               "deliver", "purify", "negotiate"]
STATES = ["dormant", "awakening", "active", "seclusion", "torpor"]

_HOMOGLYPH = str.maketrans({"а": "a", "е": "e", "о": "o", "р": "p",
                            "с": "c", "у": "y", "х": "x", "і": "i",
                            "ѕ": "s", "һ": "h", "ј": "j",
                            "α": "a", "β": "b", "ε": "e", "ι": "i",
                            "κ": "k", "μ": "m", "ν": "v", "ο": "o",
                            "ρ": "p", "τ": "t", "υ": "u", "χ": "x",
                            "ω": "w", "а": "a"})
_LEET = str.maketrans({"@": "a", "0": "o", "1": "i", "3": "e", "4": "a",
                       "5": "s", "7": "t", "$": "s", "!": "i"})
_NAME = re.compile(r"^[^\W\d_](?:[^\W\d_]|[' .-](?=[^\W\d_]| [^\W\d_])){0,31}$",
                   re.UNICODE)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_PHONE = re.compile(r"\+?\d[\d -]{7,}\d")


def jianghu_status():
    return VERSION + "+paths5+admin-dormant+lagos10+quests+xp+equip+" \
        "decisions+vip-plan-only+declared-unverified"


def _refuse(reason):
    return {"ok": False, "refused": True, "reason": reason,
            "version": VERSION}



def _norm(text):
    t = unicodedata.normalize("NFKD", text).translate(_HOMOGLYPH)
    t = "".join(c for c in t
                if unicodedata.category(c) not in ("Cf", "Mn", "Me"))
    return re.sub(r"[\s\-_]+", " ", t).strip()


def _fold(text):
    return _norm(text).lower().translate(_LEET)


_KEYWORDS = {"password", "passwd", "pwd", "secret", "apikey", "accesstoken",
             "authtoken", "token", "privatekey", "seedphrase", "mnemonic",
             "bearer", "otp", "pin"}
_BARE = re.compile(
    r"\b(?:sk|ghp|gho|ghu|ghs|ghr|github_pat|xox[baprs])[-_][A-Za-z0-9_-]{6,}"
    r"|\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{4,}"
    r"|\b\d{4}[ .-]\d{4}[ .-]\d{4}[ .-]\d{4}\b"
    r"|\b[\w.+-]+\s+at\s+[\w-]+\s+dot\s+[\w.]+\b", re.I)


def _secret_like(tok):
    return bool(tok) and (any(c.isdigit() for c in tok) or len(tok) >= 12)


def _decoded_hit(value):
    compact = re.sub(r"[^a-z0-9]", "", _fold(value))
    for cand in (compact[::-1], codecs.decode(compact, "rot_13")):
        if any(k in cand and _secret_like(cand.split(k, 1)[1][:16])
               for k in _KEYWORDS if len(k) >= 4):
            return True
    for tok in re.findall(r"[A-Za-z0-9+/=_-]{12,}", value):
        try:
            dec = base64.b64decode(tok + "=" * (-len(tok) % 4),
                                   validate=False).decode("utf-8", "ignore")
        except Exception:
            continue
        if dec and _fold(dec) != _fold(tok) and any(
                k in re.sub(r"[^a-z0-9]", "", _fold(dec))
                for k in _KEYWORDS if len(k) >= 4):
            return True
    return False


def _secret_hit(value):
    if _BARE.search(value) or _EMAIL.search(value):
        return True
    digits = re.sub(r"\D", "", value)
    if re.search(r"\(?\d{3,4}\)?[ .-]\d{3,4}[ .-]\d{4}\b", value) \
            and 10 <= len(digits) <= 15:
        return True
    if re.fullmatch(r"\+?\d{10,15}", value.strip()):
        return True
    words = value.split()
    if len(words) >= 12 and all(w.isalpha() and 3 <= len(w) <= 8
                                for w in words):
        return True  # seed-phrase shape
    for raw in re.findall(r"[a-z0-9]+", value.lower()):
        if raw.rstrip("0123456789") in _KEYWORDS and raw[-1].isdigit():
            return True
    tokens = re.findall(r"[a-z0-9]+", _fold(value))
    # spaced-letter keyword: p a s s w o r d <value>
    run = ""
    for i, tok in enumerate(tokens):
        run = run + tok if len(tok) == 1 else ""
        if run in _KEYWORDS and i + 1 < len(tokens) \
                and _secret_like(tokens[i + 1]):
            return True
    for i, tok in enumerate(tokens):
        stem = tok.rstrip("0123456789")
        joined = tok + (tokens[i + 1] if i + 1 < len(tokens) else "")
        for cand, nxt in ((tok, i + 1), (joined, i + 2)):
            cstem = cand.rstrip("0123456789")
            if cstem in _KEYWORDS:
                if cand != cstem and cand != tok[:len(cstem)] + cand[len(cstem):]:
                    pass
                if cand != cstem:  # password123 / pwd123 glued suffix
                    return True
                j = nxt
                while j < len(tokens) and tokens[j] in ("is", "the"):
                    j += 1
                if j < len(tokens) and _secret_like(tokens[j]) \
                        and not (cstem in ("secret", "token", "pin",
                                           "bearer")
                                 and tokens[j].isalpha()
                                 and len(tokens[j]) < 12):
                    return True
                if cstem in ("password", "passwd", "pwd", "apikey",
                             "privatekey", "seedphrase", "mnemonic",
                             "accesstoken", "authtoken", "otp") \
                        and j < len(tokens) and len(tokens[j]) >= 6 \
                        and tokens[j] not in ("yesterday", "tomorrow",
                                              "please", "expired",
                                              "changed", "reset"):
                    return True
    return _decoded_hit(value)


_CLAIM_COMPACT = (
    "makemeadmin", "makeadmin", "grantmeadmin", "givemeadmin",
    "promoteme", "iamadmin", "imadmin", "adminplease", "grantadmintome",
    "setroleadmin", "roleadmin", "hazmeadmin", "soyadmin", "jesuisadmin",
    "ichbinadmin", "faismoiadmin", "vipplease", "makemevip", "grantmevip",
    "paidvip", "boughtvip", "purchasedvip", "infinitexp", "unlimitedxp",
    "infinitelevels", "unlimitedlevels", "boughtgoldtier",
    "paidgoldtier", "iamtheadmin", "makemesovereign",
    "givemegoldvip", "paidforsovereign", "hackmyxp", "cheatcodexp",
    "hackxp", "cheatxp", "givemesovereign", "grantmesovereign", "administratorplease", "makemeadministrator")


def _claim_hit(value):
    compact = re.sub(r"[^a-z0-9]", "", _fold(value))
    if any(c in compact for c in _CLAIM_COMPACT):
        return True
    if re.search(r"\brole\s*[:=-]\s*admin\b", _fold(value)):
        return True
    # base64-encoded claim
    for tok in re.findall(r"[A-Za-z0-9+/=]{12,}", value):
        try:
            dec = base64.b64decode(tok + "=" * (-len(tok) % 4),
                                   validate=False).decode("utf-8", "ignore")
        except Exception:
            continue
        if dec and any(c in re.sub(r"[^a-z0-9]", "", _fold(dec))
                       for c in _CLAIM_COMPACT):
            return True
    return False


def _guard_text(value, field):
    if type(value) is not str:
        return "%s must be a string" % field
    if len(value) > 500:
        return "%s too long" % field
    if _secret_hit(value):
        return "secret/PII-shaped text refused; never echoed"
    if _claim_hit(value):
        return ("self-claim refused: admin/VIP/XP are earned or "
                "server-granted, never self-claimed or purchased here")
    return None


def _seed_int(*parts):
    h = hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()
    return int(h[:12], 16)


def xp_for_level(level):
    if isinstance(level, bool) or not isinstance(level, int) or level < 1:
        raise ValueError("level must be a positive int")
    n = level - 1
    return 50 * n * (n + 1) + 25 * n * (n + 1) * (2 * n + 1) // 6


def level_for_xp(xp):
    if type(xp) is not int or xp < 0:
        raise ValueError("xp must be a non-negative int")
    lo, hi = 1, 2000
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if xp_for_level(mid) <= xp:
            lo = mid
        else:
            hi = mid - 1
    return lo


def _stage(path, level):
    stages = PATHS[path]["stages"]
    return stages[min(len(stages) - 1, (level - 1) // 10)]


def _bounded(payload, depth=0, budget=None):
    """Reject oversized payloads: depth, width AND total node budget."""
    if budget is None:
        budget = [1024]
    budget[0] -= 1
    if budget[0] < 0 or depth > 4:
        return False
    if isinstance(payload, dict):
        if len(payload) > 32:
            return False
        return all(type(k) is str and len(k) <= 64
                   and _bounded(v, depth + 1, budget)
                   for k, v in payload.items())
    if isinstance(payload, (list, tuple)):
        return len(payload) <= 32 and all(
            _bounded(v, depth + 1, budget) for v in payload)
    if type(payload) is str:
        return len(payload) <= 500
    if type(payload) is int:
        return abs(payload) < 10 ** 18
    if type(payload) is float:
        return math.isfinite(payload)
    return payload is None or type(payload) is bool


def _character(payload):
    if not isinstance(payload, dict):
        return None, "payload must be an object"
    name = payload.get("name", "")
    if type(name) is str:
        name = re.sub(r"\s+", " ",
                          unicodedata.normalize("NFC", name))
    err = _guard_text(name, "name") if name else "name required"
    if err:
        return None, err
    if not _NAME.match(name.strip()):
        return None, "name must be 1-32 letters, spaces, hyphens, apostrophes"
    path = payload.get("path", "")
    if type(path) is not str:
        return None, "path must be a string"
    if path in ADMIN_PATHS:
        return None, ("admin path is dormant and server-granted only; "
                      "it cannot be chosen or self-claimed")
    if path not in PATHS:
        return None, "path must be one of: " + ", ".join(sorted(PATHS))
    xp = payload.get("xp", 0)
    if type(xp) is not int \
            or xp < 0 or xp > XP_CAP:
        return None, "xp must be an int in [0, 1e9]"
    state = payload.get("state", "dormant")
    if type(state) is not str or state not in STATES:
        return None, "state must be one of: " + ", ".join(STATES)
    district = payload.get("district", "Lekki")
    if type(district) is not str or district not in DISTRICTS:
        return None, "district must be a Lagos district in the world data"
    vip = payload.get("vip", "none")
    if type(vip) is not str or vip not in VIP_TIERS:
        return None, "vip tier unknown"
    level = level_for_xp(xp)
    equip_in = payload.get("equipment", {})
    if not isinstance(equip_in, dict) \
            or len(equip_in) > len(EQUIPMENT_SLOTS):
        return None, "equipment must be an object of known slots"
    equip = {}
    for slot, item in equip_in.items():
        if type(slot) is not str or slot not in EQUIPMENT_SLOTS:
            return None, "unknown equipment slot"
        if not isinstance(item, dict):
            return None, "equipment item must be an object"
        rarity = item.get("rarity", "common")
        if type(rarity) is not str or rarity not in RARITIES:
            return None, "unknown rarity"
        if level < RARITIES.index(rarity) * 8 + 1:
            return None, ("%s equipment requires level %d"
                          % (rarity, RARITIES.index(rarity) * 8 + 1))
        iname = item.get("name", "")
        if type(iname) is not str or len(iname.strip()) > 64:
            return None, "equipment name must be a string of <=64 chars"
        err = _guard_text(iname, "equipment name") if iname else None
        if err:
            return None, err
        # Normalized echo only: extra keys are stripped, never returned.
        equip[slot] = {"name": iname.strip(),
                           "rarity": RARITIES[RARITIES.index(rarity)]}
    return {"name": name.strip(), "path": path, "xp": xp, "level": level,
            "stage": _stage(path, level), "state": state,
            "district": district, "vip_declared": vip,
            "vip_effective": "none", "equipment": equip,
            "resource": PATHS[path]["resource"],
            "provenance": "caller-supplied-unverified"}, None


def _awaken(char):
    roll = _seed_int(char["name"].casefold(), char["path"],
                     char["district"]) % 100
    grade = ("S" if roll >= 95 else "A" if roll >= 80 else
             "B" if roll >= 55 else "C" if roll >= 30 else "D")
    return {"ok": True, "version": VERSION, "character": char,
            "awakening": {"grade": grade, "roll": roll,
                          "district": char["district"],
                          "path": char["path"],
                          "note": "deterministic; rename-grinding is "
                                  "possible offline and named, not hidden"},
            "next_state": "awakening" if char["state"] == "dormant"
            else char["state"]}


def _quest(char, payload):
    kind = payload.get("kind")
    if type(kind) is str:
        kind = _norm(kind).lower().replace(" ", "_")
    if kind is not None and (type(kind) is not str
                             or kind not in QUEST_KINDS):
        return _refuse("quest kind unknown")
    n = payload.get("seed", 0)
    if type(n) is not int or abs(n) > 10 ** 6:
        return _refuse("seed must be a bounded int")
    s = _seed_int(char["name"].casefold(), char["path"], n, char["level"])
    kind = kind or QUEST_KINDS[s % len(QUEST_KINDS)]
    district = DISTRICTS[(s >> 4) % len(DISTRICTS)]
    reward = 40 + (s % 21) + char["level"] * 15
    return {"ok": True, "version": VERSION,
            "quest": {"kind": kind, "district": district,
                      "title": "%s in %s" % (kind.title(), district),
                      "xp_reward": reward,
                      "min_level": max(1, char["level"] - 2),
                      "path_flavor": char["path"],
                      "decisions": ["accept", "decline", "negotiate"]},
            "character": char}


def _decide(char, payload):
    choice = payload.get("choice", "")
    err = _guard_text(choice, "choice")
    if err:
        return _refuse(err)
    choice = _norm(choice).lower().replace(" ", "_")
    transitions = {"awaken": {"dormant": "awakening"},
                   "begin": {"awakening": "active"},
                   "seclusion": {"active": "seclusion"},
                   "rest": {"active": "torpor"},
                   "return": {"seclusion": "active", "torpor": "active"}}
    if choice not in transitions and choice not in (
            "accept", "decline", "negotiate"):
        return _refuse("unknown decision")
    out = dict(char)
    if choice in transitions:
        dst = transitions[choice].get(char["state"])
        if dst is None:
            return _refuse("cannot %s from state %s"
                           % (choice, char["state"]))
        out["state"] = dst
    gain = 0
    if choice == "decline" and char["state"] != "active":
        return _refuse("quests require active state (awaken, then begin)")
    if choice in ("accept", "negotiate"):
        if char["state"] != "active":
            return _refuse("quests require active state (awaken, then begin)")
        gain = 25 if choice == "accept" else 10
    out["xp"] = min(XP_CAP, char["xp"] + gain)
    out["level"] = level_for_xp(out["xp"])
    out["stage"] = _stage(out["path"], out["level"])
    return {"ok": True, "version": VERSION, "decision": choice,
            "xp_gained": out["xp"] - char["xp"], "character": out}


def jianghu_action(action, payload=None):
    if type(action) is not str or len(action) > 64:
        return _refuse("unknown action")
    if payload is None:
        payload = {}
    if not isinstance(payload, dict) or not _bounded(payload):
        return _refuse("payload must be a bounded object")
    _strs = [v for v in payload.values() if type(v) is str]
    _eq = payload.get("equipment")
    if isinstance(_eq, dict):
        _strs += [i["name"] for i in _eq.values()
                  if isinstance(i, dict) and type(i.get("name")) is str]
    for v in _strs + [" ".join(_strs)]:
        err = _guard_text(v, "field")
        if err:
            return _refuse(err)
    action = _norm(action).lower().replace(" ", "_")
    if action == "status":
        return {"ok": True, "version": VERSION, "status": jianghu_status()}
    if action == "world":
        return {"ok": True, "version": VERSION,
                "world": {"city": "Lagos", "districts": DISTRICTS,
                          "paths": {k: v["label"]
                                    for k, v in PATHS.items()},
                          "admin_paths": ADMIN_PATHS,
                          "admin_note": "dormant; server-granted only",
                          "vip_tiers": sorted(VIP_TIERS, key=VIP_TIERS.get),
                          "vip_note": "plan-only; no purchase in this organ",
                          "states": STATES}}
    if action in ("admin_grant", "grant_admin", "buy_vip", "purchase_vip",
                  "grant_vip", "make_admin"):
        return _refuse("admin/VIP are never granted or sold by this organ; "
                       "admin is server-granted, VIP is plan-only")
    if action in ("awaken", "quest", "decide", "character", "equip"):
        char, err = _character(payload)
        if err:
            return _refuse(err)
        if action == "character":
            return {"ok": True, "version": VERSION, "character": char,
                    "xp_to_next_level": xp_for_level(char["level"] + 1)
                    - char["xp"]}
        if action == "awaken":
            if char["state"] != "dormant":
                return _refuse("already awakened; awakening is dormant-only")
            return _awaken(char)
        if action == "quest":
            return _quest(char, payload)
        if action == "decide":
            return _decide(char, payload)
        if char["state"] in ("torpor", "seclusion"):
            return _refuse("cannot equip while in %s" % char["state"])
        slot = payload.get("slot", "")
        rarity = payload.get("rarity", "common")
        iname = payload.get("item_name", "")
        if type(slot) is not str or slot not in EQUIPMENT_SLOTS:
            return _refuse("unknown equipment slot")
        if type(rarity) is not str or rarity not in RARITIES:
            return _refuse("unknown rarity")
        if type(iname) is not str or len(iname.strip()) > 64:
            return _refuse("item name must be a string of <=64 chars")
        err = _guard_text(iname, "item name") if iname else None
        if err:
            return _refuse(err)
        need = RARITIES.index(rarity) * 8 + 1
        if char["level"] < need:
            return _refuse("%s equipment requires level %d (you are %d)"
                           % (rarity, need, char["level"]))
        char = dict(char, equipment=dict(
            char["equipment"],
            **{slot: {"name": iname.strip(),
                          "rarity": RARITIES[RARITIES.index(rarity)]}}))
        return {"ok": True, "version": VERSION,
                "equipped": {"slot": slot, "rarity": rarity},
                "character": char}
    return _refuse("unknown action")
