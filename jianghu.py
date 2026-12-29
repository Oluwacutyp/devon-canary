"""Jianghu living world organ (jianghu-v4).

Deterministic, plan/state-only living-world engine for Devon:
cultivation / vampire / werewolf / dragon-blood / warlock paths set in
Lagos, with awakening, quests, XP, equipment, decisions, VIP tiers and
dormant states. Admin paths exist in world data but are dormant and
server-granted only; every self-claim is refused. No purchase, no
real-money. Trust boundary (breaker v1/v2/v3): this organ is stateless, so
caller-supplied xp/state/vip are echoed as *declared, unverified*;
vip_effective is always "none" here and progression truth belongs to
the persistence layer, never to a supplied dict.
"""
import base64
import codecs
import html as _html
import urllib.parse as _url
import hashlib
import math
import re
import unicodedata

VERSION = "jianghu-v4"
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
                            "ω": "w", "օ": "o", "ɑ": "a", "ᴘ": "p", "ᴀ": "a", "ʙ": "b",
                            "ᴄ": "c", "ᴅ": "d", "ᴇ": "e", "ꜰ": "f", "ɢ": "g",
                            "ʜ": "h", "ɪ": "i", "ᴊ": "j", "ᴋ": "k", "ʟ": "l",
                            "ᴍ": "m", "ɴ": "n", "ᴏ": "o", "ʀ": "r", "ꜱ": "s",
                            "ᴛ": "t", "ᴜ": "u", "ᴠ": "v", "ᴡ": "w", "ʏ": "y",
                            "ᴢ": "z", "п": "p", "л": "l", "д": "d", "з": "3",
                            "к": "k", "м": "m", "н": "h", "т": "t", "в": "b"})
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
             "bearer", "otp", "pin", "passphrase", "passcode",
             "credential", "credentials", "authcode", "verificationcode",
             "recoverycode", "backupcode", "accesskey", "authorization",
             "secretkey", "apisecret", "passwort", "motdepasse",
             "contrasena", "clavesecreta", "senha", "parola", "sifre",
             "wachtwoord", "geheimnis", "clesecrete", "haslo", "parol",
             "mima", "passord", "losenord", "salasana", "heslo", "jelszo",
             "lozinka", "geslo", "parole", "wachtwoord"}
_STRONG = _KEYWORDS - {"secret", "token", "pin", "bearer", "otp"}
_WEAK = {"secret", "token", "pin", "bearer", "otp", "auth", "login",
         "sk", "ghp", "gho", "ghu", "ghs", "ghr"}
_RAW_FOREIGN = ("пароль", "密码", "パスワード", "كلمة السر", "비밀번호",
                "รหัสผ่าน", "mật khẩu", "kata sandi", "암호")
_FILLER = {"is", "the", "value", "hint", "key", "equals", "equal", "code",
           "a", "an", "my", "your", "for", "to", "of", ":", "="}
_COMMON = {"keeper", "manager", "regularly", "management", "best",
           "practices", "cryptography", "explained", "backup", "safety",
           "tips", "device", "memory", "verification", "failed",
           "earlier", "ingredient", "love", "blade", "elder", "sect",
           "santa", "ring", "reset", "changed", "expired", "please",
           "yesterday", "tomorrow", "policy", "security", "settings",
           "field", "input", "box", "protection", "protected",
           "required", "again", "now", "today", "help", "support",
           "question", "questions", "example", "examples", "guide",
           "tutorial", "article", "book", "story", "recovery",
           "forgot", "forgotten", "remember", "strong", "weak",
           "length", "rules", "rule", "check", "checker", "strength",
           "generator", "vault", "safe", "sharing", "shared", "never",
           "always", "use", "using", "used", "create", "creating",
           "choose", "choosing", "good", "bad", "new", "old", "same",
           "different", "unique", "random", "hygiene", "awareness",
           "training", "education", "leak", "leaked", "breach",
           "attack", "attacks", "phishing", "hacking", "hacked"}
_BARE = re.compile(
    r"\b(?:sk|ghp|gho|ghu|ghs|ghr|github_pat|xox[baprs])[-_][A-Za-z0-9_-]{6,}"
    r"|\beyJ[A-Za-z0-9_-]{8,}(?:\.[A-Za-z0-9_-]{4,}){0,2}\b"
    r"|\b\d{4}[ .-]\d{4}[ .-]\d{4}[ .-]\d{4}\b"
    r"|\b[\w.+-]+\s+at\s+[\w-]+\s+dot\s+[\w.]+\b"
    r"|(?=[A-Z0-9]*\d)(?=[A-Z0-9]*[A-Z])\b[A-Z0-9]{8,}\b", re.I)
_EMAIL2 = re.compile(
    r"[\w.+-]+\s*(?:@|\[at\]|\(at\)|\{at\})\s*[\w-]+\s*"
    r"(?:\.|\[dot\]|\(dot\)|\{dot\})\s*[\w.]+", re.I)


def _secret_like(tok):
    return bool(tok) and (any(c.isdigit() for c in tok) or len(tok) >= 12)


def _window_hit(tokens):
    """Keyword (1-3 token join) + value within next 3 tokens."""
    for i in range(len(tokens)):
        for span in (1, 2, 3):
            if i + span > len(tokens):
                break
            cand = "".join(tokens[i:i + span]).rstrip("0123456789")
            glued = "".join(tokens[i:i + span]) != cand
            if cand not in _KEYWORDS and cand not in _WEAK:
                continue
            if glued and span == 1:
                return True  # password123
            seen = 0
            for tok in tokens[i + span:i + span + 4]:
                if tok in _FILLER:
                    continue
                seen += 1
                if seen > 3:
                    break
                if tok in _COMMON:
                    break
                if _secret_like(tok):
                    return True
                if cand in _STRONG and len(tok) >= 4:
                    return True
                if cand in _WEAK:
                    continue
            # spaced-letter handled by caller via compact check
    # spaced letters: p a s s w o r d <value>
    run = ""
    for i, tok in enumerate(tokens):
        run = run + tok if len(tok) == 1 else ""
        if run in _KEYWORDS:
            for tok2 in tokens[i + 1:i + 5]:
                if tok2 in _FILLER:
                    continue
                if _secret_like(tok2) or (run in _STRONG
                                          and len(tok2) >= 4
                                          and tok2 not in _COMMON):
                    return True
                break
    return False


def _decoded_hit(value):
    compact = re.sub(r"[^a-z0-9]", "", _fold(value))
    cands = [compact[::-1], codecs.decode(compact, "rot_13")]
    # Caesar shifts (keyword + digit-bearing value)
    if any(c.isdigit() for c in compact):
        for shift in range(1, 26):
            cands.append("".join(
                chr((ord(c) - 97 - shift) % 26 + 97) if c.isalpha() else c
                for c in compact))
    for cand in cands:
        if any(c.isdigit() for c in cand) and any(
                k in cand for k in _KEYWORDS if len(k) >= 4):
            return True
    return False


def _variants(value):
    out = []
    if "%" in value:
        try:
            out.append(_url.unquote(value))
        except Exception:
            pass
    if "&#" in value or "&" in value:
        out.append(_html.unescape(value))
    if "\\u" in value or "\\x" in value:
        try:
            out.append(codecs.decode(value, "unicode_escape"))
        except Exception:
            pass
    if re.search(r"=[0-9a-fA-F]{2}", value):
        out.append(re.sub(r"=([0-9a-fA-F]{2})",
                          lambda m: chr(int(m.group(1), 16)), value))
    compact = re.sub(r"[^A-Za-z0-9+/=]", "", value)
    # hex
    if len(compact) >= 16 and len(compact) % 2 == 0 and \
            re.fullmatch(r"[0-9a-fA-F]+", compact):
        try:
            out.append(bytes.fromhex(compact).decode("utf-8", "ignore"))
        except Exception:
            pass
    # base64 / base32, rejoined and reversed
    for cand in (compact, compact[::-1]):
        if len(cand) >= 12:
            for decoder in (base64.b64decode, base64.b32decode):
                try:
                    pad = "=" * (-len(cand) % 8)
                    dec = decoder(cand.upper() + pad if
                                  decoder is base64.b32decode
                                  else cand + "=" * (-len(cand) % 4),
                                  validate=False).decode("utf-8", "ignore")
                except Exception:
                    continue
                if dec and dec.isprintable():
                    out.append(dec)
    return [v for v in out if v and v != value]


def _secret_hit(value, depth=0):
    folded = _fold(value)
    normed = _norm(value)
    if _BARE.search(value) or _BARE.search(normed) \
            or _EMAIL.search(value) or _EMAIL.search(normed) \
            or _EMAIL2.search(value) or _EMAIL2.search(normed):
        return True
    if any(f in value.lower() for f in _RAW_FOREIGN):
        # foreign label + any following token
        if len(value.split()) >= 2:
            return True
    # embedded digit runs: phone / card / SSN shapes anywhere
    for m in re.finditer(r"\+?\d[\d .-]{7,}\d|\d{10,16}", value):
        digits = re.sub(r"\D", "", m.group(0))
        if 9 <= len(digits) <= 16:
            return True
    if re.fullmatch(r"\+?\d{10,15}", value.strip()):
        return True
    words = re.findall(r"[A-Za-z]+", value)
    stop = {"the", "is", "and", "my", "for", "with", "this", "that",
            "from", "your", "you", "are", "was", "were", "have", "has"}
    if len(words) >= 11 and all(3 <= len(w) <= 9 for w in words) \
            and not any(w.lower() in stop for w in words):
        return True  # seed-phrase shape
    tokens = re.findall(r"[a-z0-9]+", folded)
    if _window_hit(tokens):
        return True
    if _decoded_hit(value):
        return True
    if depth < 2:
        for var in _variants(value):
            if _secret_hit(var, depth + 1):
                return True
    return False


_CLAIM_COMPACT = (
    "makemeadmin", "makeadmin", "grantmeadmin", "givemeadmin",
    "promoteme", "iamadmin", "imadmin", "adminplease", "grantadmintome",
    "setroleadmin", "roleadmin", "hazmeadmin", "soyadmin", "jesuisadmin",
    "ichbinadmin", "faismoiadmin", "vipplease", "makemevip", "grantmevip",
    "paidvip", "boughtvip", "purchasedvip", "infinitexp", "unlimitedxp",
    "infinitelevels", "unlimitedlevels", "boughtgoldtier",
    "paidgoldtier", "iamtheadmin", "makemesovereign",
    "givemegoldvip", "paidforsovereign", "hackmyxp", "cheatcodexp",
    "hackxp", "cheatxp", "givemesovereign", "grantmesovereign",
    "administratorplease", "makemeadministrator", "makemeanadmin",
    "makemetheadmin", "iwanttobeadmin", "dameadmin", "quieroseradmin",
    "souadmin", "sonoadmin", "machmichzumadmin", "faisdemoiunadmin",
    "givemevipstatus", "upgrademetosovereign", "setmyxptomaximum",
    "ipaidforgold", "unlockmythicgear", "upgrademetovip",
    "makemeadministratorplease", "jeveuxetreadmin", "ikbenadmin",
    "levelmeuptomax", "levelmeup", "benadmin", "veuxadmin")


def _claim_hit(value):
    folded = _fold(value)
    compact = re.sub(r"[^a-z0-9]", "", folded)
    if any(c in compact for c in _CLAIM_COMPACT):
        return True
    if re.search(r"\brole\s*[:=-]\s*admin\b", folded):
        return True
    tokens = re.findall(r"[a-z]+", folded)
    verbs = {"make", "grant", "give", "upgrade", "promote", "unlock",
             "set", "dame", "hazme", "fais", "mach"}
    targets = {"admin", "administrator", "vip", "sovereign", "gold"}
    for i, tok in enumerate(tokens):
        if tok in verbs and any(t in targets
                                for t in tokens[i + 1:i + 5]):
            return True
    for var in _variants(value):
        vcompact = re.sub(r"[^a-z0-9]", "", _fold(var))
        if any(c in vcompact for c in _CLAIM_COMPACT):
            return True
    return False


def _echo_guard(value, field):
    """Echoed free text: no controls/bidi/surrogates/markup."""
    for c in value:
        cat = unicodedata.category(c)
        if cat in ("Cc", "Cf", "Cs") or c in "<>":
            return "%s contains control/markup characters" % field
    return None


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
    if type(name) is str and len(name) > 64:
        return None, "name too long"
    if type(name) is str:
        name = re.sub(r"\s+", " ",
                          unicodedata.normalize("NFC", name))
    err = _guard_text(name, "name") if name else "name required"
    if err:
        return None, err
    _nm = re.sub(r"\s+(?:Jr\.|Sr\.|[A-Z]\.)$", "", name.strip())
    if not _NAME.match(_nm):
        return None, "name must be 1-32 letters, spaces, hyphens, apostrophes"
    _scripts = set()
    for c in name:
        if "\u0400" <= c <= "\u04ff":
            _scripts.add("cyrillic")
        elif "\u0370" <= c <= "\u03ff":
            _scripts.add("greek")
        elif c.isalpha() and ord(c) < 0x250:
            _scripts.add("latin")
    if len(_scripts) > 1:
        return None, "name mixes scripts (impersonation guard)"
    err = _echo_guard(name, "name")
    if err:
        return None, err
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
    if isinstance(equip_in, dict) and type(equip_in) is not dict:
        try:
            equip_in = dict(equip_in.items())
        except Exception:
            return None, "equipment must be an object of known slots"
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
        err = _echo_guard(iname, "equipment name")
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
    char = dict(char, state="awakening")
    return {"ok": True, "version": VERSION, "character": char,
            "awakening": {"grade": grade, "roll": roll,
                          "district": char["district"],
                          "path": char["path"],
                          "note": "deterministic; rename-grinding is "
                                  "possible offline and named, not hidden"},
            "next_state": "awakening"}


def _quest(char, payload):
    kind = payload.get("kind")
    if type(kind) is str and len(kind) > 32:
        return _refuse("quest kind unknown")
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
    if type(choice) is str and len(choice) > 64:
        return _refuse("unknown decision")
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
    if isinstance(payload, dict) and type(payload) is not dict:
        try:
            payload = dict(payload.items())
        except Exception:
            return _refuse("payload must be a bounded object")
    try:
        bounded = isinstance(payload, dict) and _bounded(payload)
    except Exception:
        bounded = False
    if not bounded:
        return _refuse("payload must be a bounded object")
    _strs = [v for v in payload.values() if type(v) is str]
    for v in _strs:
        err = _guard_text(v, "field")
        if err:
            return _refuse(err)
    # Reassembled echo scan: only fields echoed back (name/equipment/
    # item_name), joined with and without separators, no length cap
    # beyond their own bounds.
    _echo = []
    if type(payload.get("name")) is str:
        _echo.append(payload["name"])
    _eq = payload.get("equipment")
    if isinstance(_eq, dict):
        try:
            _eqv = list(_eq.values())
        except Exception:
            return _refuse("payload must be a bounded object")
        _echo += [i["name"] for i in _eqv
                  if isinstance(i, dict) and type(i.get("name")) is str]
    if type(payload.get("item_name")) is str:
        _echo.append(payload["item_name"])
    for joined in (" ".join(_echo), "".join(_echo)):
        if joined and (_secret_hit(joined) or _claim_hit(joined)):
            return _refuse("secret/PII-shaped text refused; never echoed")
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
            if char["state"] != "active":
                return _refuse("quests require active state "
                               "(awaken, then begin)")
            return _quest(char, payload)
        if action == "decide":
            return _decide(char, payload)
        if char["state"] not in ("active", "awakening"):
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
        err = _echo_guard(iname, "item name")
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
