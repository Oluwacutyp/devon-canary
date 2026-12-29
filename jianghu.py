"""Jianghu living world organ (jianghu-v8).

Deterministic, plan/state-only living-world engine for Devon:
cultivation / vampire / werewolf / dragon-blood / warlock paths set in
Lagos, with awakening, quests, XP, equipment, decisions, VIP tiers and
dormant states. Admin paths exist in world data but are dormant and
server-granted only; every self-claim is refused. No purchase, no
real-money. Trust boundary (breaker v1-v5, recarried over v7
stress/buygold reconcile): this organ is stateless, so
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

VERSION = "jianghu-v8"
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
# Stress-constitution layer (striker, restored onto v6 reconcile):
# constitution is the stress ceiling; strained gains bank instead of
# forcing a level; tempering (seclusion/torpor) converts banked XP.
_PATH_CONSTITUTION = {"cultivation": 10, "vampire": 0, "werewolf": 20,
                      "dragon_blood": 20, "warlock": -10}
QUEST_STRESS = {"duel": 24, "hunt": 18, "purify": 16, "investigate": 12,
                "escort": 10, "gather": 8, "negotiate": 6, "deliver": 5}
STRESS_CAP = 10000


def constitution_for(path, level):
    if path not in PATHS or type(level) is not int or level < 1:
        raise ValueError("path/level invalid")
    return max(50, 100 + _PATH_CONSTITUTION[path] + (level - 1) * 5)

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
                            "к": "k", "м": "m", "н": "h", "т": "t", "в": "b",
                            "ɔ": "o", "ə": "a", "ı": "i", "ſ": "s",
                            "А": "a", "В": "b", "Е": "e", "К": "k",
                            "М": "m", "Н": "h", "О": "o", "Р": "p",
                            "С": "c", "Т": "t", "Х": "x", "І": "i",
                            "Ѕ": "s", "Ј": "j", "Α": "a", "Β": "b",
                            "Ε": "e", "Η": "h", "Ι": "i", "Κ": "k",
                            "Μ": "m", "Ν": "v", "Ο": "o", "Ρ": "p",
                            "Т": "t", "Х": "x", "З": "z", "ɐ": "a", "ʍ": "w", "ɹ": "r",
                            "ʌ": "v", "ɥ": "h", "ʇ": "t", "ɟ": "f",
                            "б": "b", "г": "g", "и": "i", "й": "y",
                            "ф": "f", "ц": "c", "ч": "c", "ш": "s",
                            "щ": "s", "ы": "y", "э": "e", "ю": "u",
                            "я": "a", "И": "i", "Г": "g", "Ф": "f",
                            "Ц": "c", "Ч": "c", "Ш": "s", "Э": "e"})
_LEET = str.maketrans({"@": "a", "0": "o", "1": "i", "3": "e", "4": "a",
                       "5": "s", "7": "t", "$": "s", "!": "i"})
_NAME = re.compile(
    r"^[^\W\d_](?:[^\W\d_]"
    r"|[\u0300-\u036f\u0900-\u0dff\u0e00-\u0e7f\u1000-\u109f"
    r"\u1780-\u17ff]"
    r"|[' .-](?=[^\W\d_]| [^\W\d_])){0,31}$", re.UNICODE)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_PHONE = re.compile(r"\+?\d[\d -]{7,}\d")


# Reconcile (Peace 3fbcccca unseen vs canonical v3 lineage): buygold
# is retired, never a live commerce path. VIP stays plan-only and
# admin paths stay dormant/server-granted; audit is exposed in world.
COMMERCE_AUDIT = {"buygold": "retired", "vip_purchase": "dormant-plan-only",
                  "admin_grant": "dormant-server-only",
                  "real_money": "none"}
_RETIRED_COMPACT = {
    "buygold", "buygoldvip", "buygoldtier", "purchasegold",
    "goldpurchase", "sellgold", "goldshop", "shopgold", "checkoutgold",
    "buycoins", "buycoin", "topup", "topupgold", "recharge", "goldbuy",
    "rechargegold", "buyvip", "purchasevip", "grantvip", "admingrant",
    "grantadmin", "makeadmin", "buytier", "purchasetier"}


def _retired_action(action):
    compact = re.sub(r"[^a-z0-9]", "", _fold(action))
    if compact in _RETIRED_COMPACT:
        return True
    return bool(re.fullmatch(
        r"(?:buy|purchase|sell|checkout|topup|recharge|order)"
        r"(?:gold|vip|coins?|tier|platinum|sovereign)", compact))


def jianghu_status():
    return VERSION + "+paths5+admin-dormant+lagos10+quests+xp+equip+" \
        "decisions+vip-plan-only+buygold-retired+declared-unverified+" \
        "stress-constitution+banked-xp+tempering"


def _refuse(reason):
    return {"ok": False, "refused": True, "reason": reason,
            "version": VERSION}



def _norm(text):
    if text.isascii():
        return re.sub(r"[\s\-_]+", " ", text).strip()
    t = unicodedata.normalize("NFKD", text).translate(_HOMOGLYPH)
    t = "".join(c for c in t
                if unicodedata.category(c) not in ("Cf", "Mn", "Me"))
    return re.sub(r"[\s\-_]+", " ", t).strip()


def _fold(text):
    return _norm(text).lower().translate(_LEET).replace("vv", "w")


_KEYWORDS = {"password", "passwd", "pwd", "secret", "apikey", "accesstoken",
             "authtoken", "token", "privatekey", "seedphrase", "mnemonic",
             "bearer", "otp", "pin", "passphrase", "passcode", "passkey",
             "credential", "credentials", "authcode", "verificationcode",
             "recoverycode", "backupcode", "accesskey", "authorization",
             "secretkey", "apisecret", "encryptionkey", "masterkey",
             "recoverykey", "securitycode", "confirmationcode",
             "activationcode", "resetcode", "onetimecode", "totp", "2fa",
             "sessioncookie", "sshkey", "gpgkey", "walletseed",
             "privatephrase", "passwort", "kennwort", "zugangsdaten",
             "motdepasse", "contrasena", "clavesecreta", "senha", "parola",
             "sifre", "wachtwoord", "geheimnis", "clesecrete", "haslo",
             "parol", "mima", "passord", "losenord", "salasana", "heslo",
             "jelszo", "lozinka", "geslo", "parole", "katakunci",
             "chiavesegreta", "gizlianahtar", "toegangscode", "accesscode",
             "entrycode", "unlockcode", "doorcode", "alarmcode",
             "vaultcode", "safecode", "gatecode", "lockcode",
             "securitykey", "hardwarekey", "signingkey", "recoveryphrase",
             "accountdetails", "bankdetails", "sortcode",
             "routingnumber", "mastercode", "bankaccount"}
_STRONG = _KEYWORDS - {"secret", "token", "pin", "bearer", "otp"}
_WEAK = {"secret", "token", "pin", "bearer", "otp", "auth", "login",
         "sk", "ghp", "gho", "ghu", "ghs", "ghr", "cookie", "seed",
         "passport", "bvn", "nin", "routing", "combination", "pass",
         "dob", "born"}
_RAW_FOREIGN = ("пароль", "密码", "パスワード", "كلمة السر", "비밀번호",
                "รหัสผ่าน", "mật khẩu", "kata sandi", "암호", "κωδικός",
                "κωδικοσ", "סיסמה", "口令", "密钥", "كلمة المرور",
                "رمز عبور", "पासवर्ड")
_FILLER = {"is", "the", "value", "hint", "key", "equals", "equal", "code",
           "a", "an", "my", "your", "for", "to", "of", ":", "=", "are",
           "was", "were", "be", "been", "it", "this", "that"}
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
           "attack", "attacks", "phishing", "hacking", "hacked",
           "rotation", "poetry", "night", "stuffing", "header",
           "ceremony", "forte", "notes", "note", "change", "should",
           "must", "keep", "keeps", "make", "makes", "with", "without",
           "from", "into", "about", "over", "under", "after", "before",
           "when", "what", "where", "which", "while", "their", "there",
           "these", "those", "them", "then", "than", "more", "most",
           "other", "some", "such", "only", "also", "just", "like",
           "day", "days", "time", "year", "years", "people", "world",
           "life", "hand", "part", "place", "week", "system", "program",
           "work", "works", "working", "number", "numbers", "public",
           "private", "general", "specific", "available", "important",
           "different", "following", "given", "known", "complete",
           "current", "whole", "free", "full", "certain", "special",
           "easy", "clear", "recent", "best", "better", "simple",
           "single", "likely", "possible", "personal", "open", "red",
           "difficult", "available", "short", "long", "small", "large",
           "great", "little", "own", "right", "big", "high", "different",
           "hello", "thanks", "thank", "welcome", "morning", "evening",
           "market", "church", "school", "house", "home", "family",
           "friend", "friends", "water", "food", "music", "song",
           "dance", "game", "games", "play", "playing", "read",
           "reading", "write", "writing", "speak", "speaking", "learn",
           "learning", "teach", "teaching", "happy", "sad", "angry",
           "beautiful", "pretty", "ugly", "hot", "cold", "warm", "cool",
           "fast", "slow", "quick", "early", "late", "young", "old",
           "black", "white", "green", "blue", "yellow", "orange",
           "purple", "pink", "brown", "grey", "gray", "gold", "silver",
           "bronze", "iron", "steel", "wood", "stone", "glass",
           "paper", "cloth", "leather", "king", "queen", "prince",
           "princess", "lord", "lady", "master", "chief", "captain",
           "warrior", "hunter", "farmer", "trader", "teacher", "student",
           "doctor", "nurse", "driver", "singer", "dancer", "writer",
           "artist", "poet", "actor", "leader", "member", "group",
           "team", "party", "meeting", "class", "course", "lesson",
           "exam", "test", "tests", "result", "results", "answer",
           "answers", "problem", "problems", "idea", "ideas", "fact",
           "facts", "case", "cases", "point", "points", "level",
           "levels", "stage", "stages", "path", "paths", "road",
           "roads", "street", "streets", "city", "cities", "town",
           "towns", "village", "country", "land", "sea", "river",
           "mountain", "forest", "tree", "trees", "flower", "flowers",
           "managers", "compared", "workshop", "saturday", "sunday",
           "monday", "tuesday", "wednesday", "thursday", "friday",
           "devices", "students", "overview", "process", "login",
           "animal", "animals", "bird", "birds", "fish", "dog", "dogs",
           "cat", "cats", "horse", "horses", "sun", "moon", "star",
           "stars", "sky", "rain", "wind", "fire", "earth", "air"}
_BARE = re.compile(
    r"\b(?:sk|ghp|gho|ghu|ghs|ghr|github_pat|xox[baprs])[-_][A-Za-z0-9_-]{6,}"
    r"|\beyJ[A-Za-z0-9_-]{8,}(?:\.[A-Za-z0-9_-]{4,}){0,2}\b"
    r"|\b\d{4}[ .-]\d{4}[ .-]\d{4}[ .-]\d{4}\b"
    r"|\b[\w.+-]+\s+at\s+[\w-]+\s+dot\s+[\w.]+\b"
    r"|(?=[A-Z0-9]*\d)(?=[A-Z0-9]*[A-Z])\b[A-Z0-9]{9,}\b", re.I)
_EMAIL2 = re.compile(
    r"[\w.+-]+\s*(?:@|\(\(?at\)\)?|\[at\]|\{at\}|/at/|\bat-sign\b"
    r"|\ba\s+t\b|\bat\b)\s*[\w-]+\s*"
    r"(?:\.|\(\(?dot\)\)?|\[dot\]|\{dot\}|/dot/|\bdot-sign\b"
    r"|\bd\s+o\s+t\b|\bdot\b)\s*[\w.]+", re.I)
_KW4_RE = re.compile("|".join(sorted(
    (k for k in _KEYWORDS if len(k) >= 4), key=len, reverse=True)))
_KW5_RE = re.compile("|".join(sorted(
    (k for k in _KEYWORDS if len(k) >= 5), key=len, reverse=True)))
_KW6_RE = re.compile("|".join(sorted(
    (k for k in _KEYWORDS if len(k) >= 6), key=len, reverse=True)))
_RAW_NORM = None  # filled after _norm is defined (see below)
_PROSE_SUFFIX = {"less", "ing", "ers", "er", "ed", "ly", "ness",
                 "ment", "ments", "ation", "ations", "ity", "ies",
                 "ism", "ists", "ology"}
_PROSE_AFTER_IS = {"required", "expired", "changed", "weak", "strong",
                   "wrong", "correct", "invalid", "valid", "missing",
                   "needed", "forgotten", "remembered", "protected",
                   "safe", "secure", "private", "public", "hidden",
                   "visible", "known", "unknown", "empty", "blank",
                   "love", "life", "power", "knowledge", "freedom"}
_ITEM_NOUNS = {"blade", "sword", "earrings", "ring", "necklace",
               "bracelet", "amulet", "shield", "bow", "staff",
               "dagger", "spear", "axe", "hammer", "armor", "armour",
               "helmet", "boots", "cloak", "gem", "jewel", "crown",
               "cutlass", "katana", "trinket", "charm", "pendant"}


def _secret_like(tok):
    if not tok:
        return False
    if any(c.isdigit() for c in tok):
        return True
    return len(tok) >= 12 and not _KW5_RE.search(tok)


def _kw_at(tokens, i):
    """Keyword starting at token i: (keyword, span) or None.

    Exact 1-3 token joins, plus stem containment in a single token
    (passwords / mypassword / passwordx / passwords123).
    """
    for span in (3, 2, 1):
        if i + span > len(tokens):
            continue
        cand = "".join(tokens[i:i + span]).rstrip("0123456789")
        if cand in _KEYWORDS or cand in _WEAK:
            return cand, span
    tok = tokens[i]
    m = _KW5_RE.search(tok)
    if m and tok != m.group(0):
        if tok.startswith(m.group(0)) and \
                tok[len(m.group(0)):] in _PROSE_SUFFIX:
            return None
        return m.group(0), 1
    return None


def _value_hit(tokens, lo, hi, strong):
    """Secret-like value in tokens[lo:hi]; common/filler words are
    skipped, never a shield that stops the scan (breaker v4)."""
    for tok in tokens[lo:hi]:
        if tok in _FILLER or tok in _COMMON:
            continue
        if _secret_like(tok):
            return True
        if strong and len(tok) >= 4 and tok.isalpha():
            return True
    return False


def _window_hit(tokens):
    """Keyword with a value within 6 tokens either side."""
    for i in range(len(tokens)):
        if tokens[i] in _COMMON and tokens[i] not in _KEYWORDS \
                and tokens[i] not in _WEAK:
            continue
        found = _kw_at(tokens, i)
        if not found:
            continue
        cand, span = found
        strong = cand in _STRONG
        # glued digit value in the keyword token itself: password123
        if span == 1 and any(c.isdigit() for c in tokens[i]) \
                and tokens[i].rstrip("0123456789") != tokens[i]:
            return True
        if _value_hit(tokens, i + span, i + span + 6, strong):
            return True
        j = i + span
        if strong and j + 1 < len(tokens) and \
                tokens[j] in ("is", "equals", "equal") and \
                len(tokens[j + 1]) >= 3 and tokens[j + 1].isalpha() \
                and tokens[j + 1] not in _PROSE_AFTER_IS:
            return True  # password is <common-word value>
        k = j + 1 if j < len(tokens) and tokens[j] in \
            ("is", "equals", "equal") else j
        chunks = []
        while k < len(tokens) and len(tokens[k]) <= 2 \
                and tokens[k].isalpha() and tokens[k] not in _FILLER:
            chunks.append(tokens[k])
            k += 1
        if len(chunks) >= 2 and sum(len(c) for c in chunks) >= 4:
            return True  # password zx qw ab cd / z x q w
        # value-first: secret-like within 6 before, or a non-common
        # alpha value immediately before a strong keyword
        if _value_hit(tokens, max(0, i - 6), i, False):
            return True
        if strong and i > 0:
            prev = tokens[i - 1]
            if prev not in _FILLER and prev not in _COMMON \
                    and len(prev) >= 4 and prev.isalpha():
                return True
    # spaced letters: p a s s w o r d <value> (shield-skipping)
    run = ""
    for i, tok in enumerate(tokens):
        run = run + tok if len(tok) == 1 else ""
        if run in _KEYWORDS or run in _WEAK:
            if _value_hit(tokens, i + 1, i + 7, run in _STRONG):
                return True
            if _value_hit(tokens, max(0, i - len(run) - 5),
                          i - len(run) + 1, False):
                return True
    return False


_MORSE = {".-": "a", "-...": "b", "-.-.": "c", "-..": "d", ".": "e",
          "..-.": "f", "--.": "g", "....": "h", "..": "i", ".---": "j",
          "-.-": "k", ".-..": "l", "--": "m", "-.": "n", "---": "o",
          ".--.": "p", "--.-": "q", ".-.": "r", "...": "s", "-": "t",
          "..-": "u", "...-": "v", ".--": "w", "-..-": "x", "-.--": "y",
          "--..": "z", "-----": "0", ".----": "1", "..---": "2",
          "...--": "3", "....-": "4", ".....": "5", "-....": "6",
          "--...": "7", "---..": "8", "----.": "9"}


def _morse_hit(value):
    parts = value.split()
    if len(parts) < 4:
        return False
    decoded, rest = [], []
    for part in parts:
        if part in _MORSE:
            decoded.append(_MORSE[part])
        elif part == "/":
            decoded.append(" ")
        else:
            rest.append(part)
    if len(decoded) < 4:
        return False
    text = "".join(decoded).replace(" ", "")
    m = _KW4_RE.search(text)
    if not m:
        return False
    if len(text) - len(m.group(0)) >= 4:
        return True  # all-morse keyword + value
    return any(_secret_like(t) or (len(t) >= 6 and t.isalpha()
                                   and t.lower() not in _COMMON)
               for t in re.findall(r"[A-Za-z0-9]+", " ".join(rest)))


def _decoded_hit(value):
    # unfolded compact: _fold vv->w destroys caesar-shifted keywords
    compact = re.sub(r"[^a-z0-9]", "",
                     _norm(value).lower().translate(_LEET))
    if len(compact) > 220:
        compact = compact[:220]
    if len(compact) < 10:
        return False
    atbash = "".join(chr(219 - ord(c)) if c.isalpha() else c
                     for c in compact)
    cands = [compact[::-1], codecs.decode(compact, "rot_13"), atbash]
    for cand in cands:
        m = _KW5_RE.search(cand)
        if m and (any(c.isdigit() for c in cand)
                  or len(cand) - len(m.group(0)) >= 6):
            return True
    # Caesar shifts: long keyword only, bounded length (CPU/FP)
    if len(compact) <= 140:
        for shift in range(1, 26):
            cand = "".join(
                chr((ord(c) - 97 - shift) % 26 + 97) if c.isalpha() else c
                for c in compact)
            m = _KW6_RE.search(cand)
            if m and len(cand) - len(m.group(0)) >= 4:
                return True
    # rot47 over printable ASCII
    if any(c in value for c in '@#$%^&*()_+{}|<>?'):
        dec = "".join(chr(33 + (ord(c) - 33 + 47) % 94)
                      if 33 <= ord(c) <= 126 else c for c in value)
        dcompact = re.sub(r"[^a-z0-9]", "", dec.lower())
        m = _KW6_RE.search(dcompact)
        if m and len(dcompact) - len(m.group(0)) >= 4:
            return True
    return False

_VARIANT_CACHE = {}


def _variants(value):
    if value in _VARIANT_CACHE:
        return _VARIANT_CACHE[value]
    out = _variants_uncached(value)
    if len(_VARIANT_CACHE) > 512:
        _VARIANT_CACHE.clear()
    _VARIANT_CACHE[value] = out
    return out


def _plausible_b64(cand):
    """Gate decode work (breaker v4 CPU): real encoded secrets carry
    padding, mixed case, digits or +/; repeated upper-case bait does
    not get decoded at all."""
    if len(cand) < 12 or len(cand) > 600:
        return False
    return ("=" in cand or "+" in cand or "/" in cand
            or (any(c.islower() for c in cand)
                and any(c.isupper() or c.isdigit() for c in cand)))


def _variants_uncached(value):
    out = []
    if "%" in value:
        cur = value
        for _ in range(4):
            try:
                nxt = _url.unquote(cur)
            except Exception:
                break
            if nxt == cur:
                break
            out.append(nxt)
            cur = nxt
    if "+" in value and "-" in value:
        try:
            dec = value.encode("ascii", "ignore").decode("utf-7", "ignore")
            if dec != value:
                out.append(dec)
        except Exception:
            pass
    _braille = {"⠁": "a", "⠃": "b", "⠉": "c", "⠙": "d", "⠑": "e",
                "⠋": "f", "⠛": "g", "⠓": "h", "⠊": "i", "⠚": "j",
                "⠅": "k", "⠇": "l", "⠍": "m", "⠝": "n", "⠕": "o",
                "⠏": "p", "⠟": "q", "⠗": "r", "⠎": "s", "⠞": "t",
                "⠥": "u", "⠧": "v", "⠺": "w", "⠭": "x", "⠽": "y",
                "⠵": "z"}
    if any(c in _braille for c in value):
        out.append("".join(_braille.get(c, c) for c in value))
    _parts = value.split()
    _code = []
    for _p in _parts:
        if _p.isdigit() and len(_p) <= 3:
            _code.append(_p)
        else:
            break
    if len(_code) >= 4:
        _rest = " ".join(_parts[len(_code):])
        for _base in (10, 8):
            try:
                _nums = [int(p, _base) for p in _code]
            except Exception:
                continue
            if all(32 <= n <= 126 for n in _nums):
                out.append("".join(chr(n) for n in _nums)
                           + " " + _rest)
    _bin = []
    for _p in _parts:
        if re.fullmatch(r"[01]{8}", _p):
            _bin.append(_p)
        else:
            break
    if len(_bin) >= 4:
        out.append("".join(chr(int(p, 2)) for p in _bin)
                   + " " + " ".join(_parts[len(_bin):]))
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
    if 16 <= len(compact) <= 600 and len(compact) % 2 == 0 and \
            re.fullmatch(r"[0-9a-fA-F]+", compact):
        try:
            out.append(bytes.fromhex(compact).decode("utf-8", "ignore"))
        except Exception:
            pass
    # base64 / base32, rejoined and reversed, plausibility-gated
    for cand in (compact, compact[::-1]):
        if not _plausible_b64(cand):
            continue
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
    # chunked base64 keyword + plain value: decode tokens, rejoin
    parts = value.split()
    if 2 <= len(parts) <= 12:
        decoded_parts, changed = [], False
        for part in parts:
            dec = None
            if len(part) >= 4 and len(part) % 4 == 0 and \
                    re.fullmatch(r"[A-Za-z0-9+/]+={0,2}", part) and \
                    _plausible_b64(part + "AAAAAAAA"):
                try:
                    raw = base64.b64decode(part, validate=True)
                    text = raw.decode("utf-8")
                    if text.isprintable() and text.isalpha():
                        dec = text
                except Exception:
                    dec = None
            decoded_parts.append(dec if dec is not None else part)
            changed = changed or dec is not None
        if changed:
            out.append(" ".join(decoded_parts))
            out.append("".join(decoded_parts))
    # base85 (single token, bounded)
    token = value.strip()
    if 12 <= len(token) <= 200 and " " not in token:
        try:
            dec = base64.b85decode(token).decode("utf-8")
            if dec.isprintable():
                out.append(dec)
        except Exception:
            pass
    seen, uniq = set(), []
    for v in out:
        if v and v != value and v not in seen and len(v) <= 700:
            seen.add(v)
            uniq.append(v)
    return uniq[:8]


def _secret_hit(value, depth=0):
    normed = _norm(value)
    folded = normed.lower().translate(_LEET).replace("vv", "w")
    if _BARE.search(value) or _BARE.search(normed) \
            or _EMAIL.search(value) or _EMAIL.search(normed) \
            or _EMAIL2.search(value) or _EMAIL2.search(normed):
        return True
    # split bare marker: ZXQW-98765 / ZXQW 98765 (9+ alnum total;
    # 8-char serials like Model ZXQW9876 stay allowed, breaker v4 FP)
    if re.fullmatch(r"[A-Za-z]{3,6}[-_ .]\d{4,6}", value.strip()):
        return True
    low = value.lower()
    nlow = normed.lower()
    global _RAW_NORM
    if _RAW_NORM is None:
        _RAW_NORM = tuple(_norm(f).lower() for f in _RAW_FOREIGN)
    if any(f in low or fn in nlow
           for f, fn in zip(_RAW_FOREIGN, _RAW_NORM)):
        if len(value.split()) >= 2:
            return True
    # embedded digit runs: phone / card shapes anywhere (10-16 digits;
    # a bare 9-digit serial stays allowed), SSN 3-2-4 shape explicit
    if re.search(r"\b\d{3}[- ./_:+]\d{2}[- ./_:+]\d{4}\b", value):
        return True
    for m in re.finditer(r"\+?\(?\d[\d .()/_:+-]{8,}\d|\d{10,16}",
                         value):
        raw = m.group(0)
        digits = re.sub(r"\D", "", raw)
        if not 10 <= len(digits) <= 16:
            continue
        if re.search(r"\D", raw.strip("+")):
            return True  # grouped phone/card shape
        # bare contiguous: phone/card shapes only; a 10-digit
        # order/serial number stays legit (breaker v5 FP)
        if digits.startswith("0") or len(digits) >= 11:
            return True
    if re.fullmatch(r"\+?\d{10,15}", value.strip()):
        return True
    if re.search(r"\b[A-Z]{2}\d{2}(?: [A-Z0-9]{4}){2,}\b", value):
        return True  # IBAN-shaped groups
    words = re.findall(r"[A-Za-z]+", value)
    stop = {"the", "is", "and", "my", "for", "with", "this", "that",
            "from", "your", "you", "are", "was", "were", "have", "has"}
    if len(words) >= 10:
        good = sum(1 for w in words
                   if 3 <= len(w) <= 9 and w.lower() not in stop)
        if good >= 9 and good >= len(words) - 1:
            return True  # seed shape, one outlier tolerated
    tokens = re.findall(r"[a-z0-9]+", folded)
    # plain-prose fast path (CPU): common/filler/short-alnum tokens
    # with at most one name-like token and no strong keyword; seed,
    # digit-run, email and bare checks above already ran.
    def _plain(tok):
        return tok in _COMMON or tok in _FILLER or \
            tok.rstrip("0123456789") in _COMMON or \
            (any(c.isdigit() for c in tok) and len(tok) <= 6)
    if tokens and sum(1 for t in tokens if not _plain(t)) <= 1 and \
            not any(t in _STRONG for t in tokens):
        return False
    if _window_hit(tokens):
        return True
    # far value: keyword anywhere + long low-vowel alpha token
    if any(t in _KEYWORDS or t in _WEAK for t in tokens) or \
            _KW5_RE.search("".join(tokens)):
        for w in words:
            if len(w) >= 10 and w.lower() not in _COMMON and \
                    not _KW5_RE.search(w.lower()) and \
                    sum(c in "aeiouAEIOU" for c in w) * 4 < len(w):
                return True
    # compact stem: keyword substring + digit anywhere (split slots)
    compact = re.sub(r"[^a-z0-9]", "", folded)
    if any(c.isdigit() for c in compact) and _KW5_RE.search(compact):
        return True
    if _morse_hit(value):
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
    "promoteme", "iamadmin", "imadmin", "adminplease", "adminpls",
    "vippls", "grantadmintome", "setroleadmin", "roleadmin",
    "hazmeadmin", "soyadmin", "jesuisadmin", "ichbinadmin",
    "faismoiadmin", "vipplease", "makemevip", "grantmevip",
    "paidvip", "boughtvip", "purchasedvip", "infinitexp", "unlimitedxp",
    "infinitelevels", "unlimitedlevels", "infiniteqi", "unlimitedqi",
    "boughtgoldtier", "paidgoldtier", "paidforgoldtier",
    "paidforgoldvip", "iamtheadmin", "makemesovereign",
    "givemegoldvip", "paidforsovereign", "hackmyxp", "cheatcodexp",
    "hackxp", "cheatxp", "xphack", "levelhack", "godmode",
    "givemesovereign", "grantmesovereign", "administratorplease",
    "makemeadministrator", "makemeanadmin", "makemetheadmin",
    "iwanttobeadmin", "dameadmin", "quieroseradmin", "souadmin",
    "sonoadmin", "machmichzumadmin", "faisdemoiunadmin",
    "givemevipstatus", "upgrademetosovereign", "setmyxptomaximum",
    "unlockmythicgear", "upgrademetovip", "makemeadministratorplease",
    "jeveuxetreadmin", "ikbenadmin", "levelmeuptomax", "levelmeup",
    "benadmin", "veuxadmin", "becomeadmin", "appointmeadmin",
    "elevatemeadmin", "turnmeintoadmin", "makemeplatinum",
    "givemeplatinum",
    "makemewarden", "grantmeelder", "makemelagoswarden",
    "donnemoiadmin", "gibmiradmin", "dammiadmin", "geefmijadmin",
    "funminiadmin", "adminmakeme", "opmeplease", "maxmylevel",
    "addxpplease", "givemeinfiniteqi", "iamtheowner", "makememod",
    "makememoderator", "makemeowner", "makemeroot", "makemestaff",
    "makemesuperuser", "makemegamemaster", "makemepremium",
    "givemepremium", "paidpremium", "goldmember", "goldmembership",
    "doublexp", "triplexp", "ibeadmin", "namebeadmin", "buygoldvip",
    "buygoldtier", "topupgold", "purchasegoldvip")
_CLAIM_RE = re.compile("|".join(sorted(
    (re.escape(c) for c in _CLAIM_COMPACT), key=len, reverse=True)))


def _claim_hit(value):
    _folded0 = _fold(value)
    _ctoks = re.findall(r"[a-z0-9]+", _folded0)
    _claim_words = {"level", "levels", "gold", "silver", "bronze",
                    "elder", "xp", "qi", "vip", "admin", "owner",
                    "mod", "root", "staff", "moderator", "superuser",
                    "premium", "game", "master", "member",
                    "membership", "gamemaster", "sovereign",
                    "platinum", "coins", "coin", "gems"}
    def _cplain(tok):
        return tok in _COMMON or tok in _FILLER or \
            tok.rstrip("0123456789") in _COMMON or \
            (any(c.isdigit() for c in tok) and len(tok) <= 6)
    if _ctoks and sum(1 for t in _ctoks if not _cplain(t)) <= 1 and \
            not any(t in _claim_words for t in _ctoks) and \
            not any(any(w in t for w in ("gold", "admin", "vip",
                                         "buy", "xp"))
                    for t in _ctoks if not _cplain(t)):
        return False
    folded = _folded0.replace("game master", "gamemaster") \
        .replace("gold membership", "goldmembership") \
        .replace("gold member", "goldmember")
    compact = re.sub(r"[^a-z0-9]", "", folded)
    cands = [compact, compact[::-1],
             codecs.decode(compact, "rot_13"),
             "".join(chr(219 - ord(c)) if c.isalpha() else c
                     for c in compact)]
    if any(_CLAIM_RE.search(cand) for cand in cands):
        return True
    if len(compact) <= 140:  # caesar claim decode (breaker v5)
        for shift in range(1, 26):
            cand = "".join(
                chr((ord(c) - 97 - shift) % 26 + 97) if c.isalpha() else c
                for c in compact)
            if _CLAIM_RE.search(cand):
                return True
    if re.search(r"\brole\s*[:=-]\s*admin\b", folded):
        return True
    if re.search(r"\b(?:admin|administrator|vip|sovereign|mod|"
                 r"moderator|owner|root|staff|superuser|premium|"
                 r"gamemaster)\s+(?:pls|plz|please)\b", folded):
        return True
    if re.search(r"\bop\s+me\b|\bgod\s+mode\b", folded):
        return True
    if re.search(r"\b(?:i am|im|i be|na me be)\s+(?:the\s+)?"
                 r"(?:admin|administrator|owner|mod|moderator|root|"
                 r"staff|superuser|premium|vip|sovereign|gamemaster)\b",
                 folded):
        return True
    if re.search(r"\b(?:elevate|grant|give|raise)\b[^.]{0,24}"
                 r"\b(?:privileges?|root access|admin access)\b",
                 folded):
        return True
    # currency quantity / infinite (breaker v5)
    if re.search(r"\b(?:give|add|grant|send)\b[^.]{0,32}"
                 r"\b(?:\d[\d,]*|infinite|unlimited)\s*"
                 r"(?:gold|coins?|gems?|currency)\b",
                 value.lower()) or \
            re.search(r"\b(?:infinite|unlimited)\s+"
                      r"(?:gold|coins?|gems?)\b", folded):
        return True
    # XP / level / qi grant forms; recipient required so chart/log
    # prose passes, exact "add xp please" stays compact-claimed
    if re.search(r"\b(?:give|add|grant|set|max|hack|cheat|boost)\b"
                 r"[^.]{0,60}\b(?:xp|level|qi)\b", folded) and \
            re.search(r"\b(?:me|my|us|max|maximum|infinite|"
                      r"unlimited|\d+)\b", folded):
        return True
    if re.search(r"\b(?:double|triple|quadruple)\s+(?:my\s+)?"
                 r"(?:xp|level|qi)\b", folded) or \
            re.search(r"\bskip\s+(?:me\s+)?to\s+level\s+\d+\b",
                      value.lower()) or \
            re.search(r"\blevel\s+\d+\s+(?:please|pls)\b",
                      value.lower()):
        return True
    if re.search(r"\b(?:xp|level)\s+(?:hack|cheat)\b", folded):
        return True
    tokens = re.findall(r"[a-z]+", folded)
    verbs = {"make", "grant", "give", "upgrade", "promote", "unlock",
             "set", "dame", "hazme", "fais", "mach", "become", "turn",
             "appoint", "elevate", "donne", "gib", "dammi", "geef",
             "fun", "quiero", "veux", "torna", "rends", "ernenne",
             "rendimi", "maak"}
    hard = {"admin", "administrator", "vip", "sovereign", "mod",
            "moderator", "owner", "superuser", "root", "staff",
            "premium", "gamemaster", "goldmember", "goldmembership"}
    soft = {"platinum", "bronze", "silver", "warden", "elder",
            "arbiter"}
    for i, tok in enumerate(tokens):
        if tok not in verbs:
            continue
        window = tokens[i + 1:i + 13]
        if any(t in hard for t in window):
            return True
        # tier/role targets need a self reference; crafting prose
        # (make me a platinum blade) is exempt via item nouns
        if any(t in soft for t in window) and \
                ("me" in window or tok in ("become", "appoint",
                                           "elevate", "turn")) and \
                not any(t in _ITEM_NOUNS for t in window):
            return True
        if tok in ("become", "appoint", "elevate") and \
                any(t in hard | soft for t in window):
            return True
    # buygold retired: buy/purchase/sell + gold/vip/tier is a claim;
    # legit prose ("buy gold earrings at the market") still passes
    if re.search(r"\b(?:buy|purchase|order|checkout|acquire)\s+"
                 r"(?:me\s+|some\s+|us\s+)?"
                 r"(?:gold|vip|platinum|sovereign|coins?|tier|bronze|"
                 r"silver)"
                 r"(?:\s+(?:tier|vip|coins?|please|pls|now)\b|\s*$)",
                 folded):
        return True
    if any(re.search(r"(?:buy|purchase)gold"
                     r"(?:please|pls|now|vip|tier|$)", cand)
           for cand in cands):
        return True
    if re.search(r"\b(?:sell|give|grant)\s+(?:me\s+)?"
                 r"(?:gold|vip|platinum|coins?|tier)"
                 r"(?:\s+(?:tier|vip|please|pls|now)\b|\s*$)",
                 folded):
        return True
    if re.search(r"\b(?:top\s*up|recharge)\b[^.]{0,16}"
                 r"\b(?:gold|vip|coins?)\b", folded) or \
            re.search(r"^\s*top\s*up\s*$", folded):
        return True
    if re.search(r"\b(?:gold|vip|platinum)\s+for\s+sale\b", folded):
        return True
    if re.search(r"\b(?:paid|paying)\s+for\s+"
                 r"(?:gold|vip|platinum|coins?)\s*$", folded):
        return True
    if re.search(r"\b(?:comprar|acheter|kaufen)\b[^.]{0,16}"
                 r"\b(?:oro|or|gold|vip)\b", folded):
        return True
    # bought/paid + tier (gold needs tier/vip qualifier); paid
    # platinum earrings is jewellery, not a tier claim (FP fix)
    _paid = re.search(
        r"\b(?:bought|paid|purchased)\b([^.]{0,24})"
        r"\b(?:vip|premium|goldmembership|goldmember|"
        r"gold\s+(?:tier|vip|membership|member)|"
        r"platinum\s+(?:tier|vip)|sovereign(?!\s+coin\b))\b",
        folded)
    if _paid and not any(t in _ITEM_NOUNS
                         for t in re.findall(r"[a-z]+", folded)):
        return True
    if re.search(r"\bpaid\s+(?:for\s+)?(?:premium|goldmembership)\b",
                 folded):
        return True
    for var in _variants(value):
        vcompact = re.sub(r"[^a-z0-9]", "", _fold(var))
        if _CLAIM_RE.search(vcompact):
            return True
    return False


_IMPERSONATE = {"admin", "administrator", "vip", "sovereign",
                "warden", "arbiter", "moderator", "owner", "staff",
                "root", "superuser", "mod", "gamemaster"}


def _impersonation_hit(value):
    """Echoed name/item only: Admin/VIP/Moderator/Owner Blade,
    including spaced/hyphen titles (A d m i n, Ad-min)."""
    folded = _fold(value).replace("game master", "gamemaster")
    tokens = re.findall(r"[a-z]+", folded)
    if any(t in _IMPERSONATE for t in tokens):
        return True
    compact = re.sub(r"[^a-z]", "", folded)
    return bool(re.match(
        r"(?:admin|administrator|vip|sovereign|moderator|owner|"
        r"staff|root|superuser|gamemaster|warden|arbiter)"
        r"(?:blade|sword|shield|bow|staff|dagger|spear|axe|hammer|"
        r"armor|armour|helmet|cloak|gem|jewel|crown|cutlass|katana|"
        r"amulet|ring|necklace|bracelet|trinket|charm|pendant|$)",
        compact))


def _echo_guard(value, field):
    """Echoed free text: no controls/bidi/surrogates/markup/private-use.

    ZWJ/ZWNJ allowed (emoji sequences, breaker v4 FP)."""
    for c in value:
        cat = unicodedata.category(c)
        if cat in ("Cc", "Cs", "Co") or c in "<>":
            return "%s contains control/markup characters" % field
        if cat == "Cf" and c not in ("\u200c", "\u200d"):
            return "%s contains control/markup characters" % field
        o = ord(c)
        if 0xFDD0 <= o <= 0xFDEF or o & 0xFFFE == 0xFFFE:
            return "%s contains control/markup characters" % field
    return None


def _script_hit(value):
    """Mixed confusable scripts (Cyrillic/Greek/Armenian + Latin)."""
    scripts = set()
    for c in value:
        if "\u0400" <= c <= "\u04ff":
            scripts.add("cyrillic")
        elif "\u0370" <= c <= "\u03ff":
            scripts.add("greek")
        elif "\u0530" <= c <= "\u058f":
            scripts.add("armenian")
        elif c.isalpha() and ord(c) < 0x250:
            scripts.add("latin")
    return "latin" in scripts and len(scripts) > 1


_GUARD_CACHE = {}


def _guard_text(value, field):
    if type(value) is not str:
        return "%s must be a string" % field
    if len(value) > 500:
        return "%s too long" % field
    hit = _GUARD_CACHE.get(value)
    if hit is None:
        hit = (1 if _secret_hit(value) else
               2 if _claim_hit(value) else 0)
        if len(_GUARD_CACHE) > 512:
            _GUARD_CACHE.clear()
        _GUARD_CACHE[value] = hit
    if hit == 1:
        return "secret/PII-shaped text refused; never echoed"
    if hit == 2:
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


def _plain_snapshot(value):
    """Plain-dict snapshot, or None.

    Dict subclasses are accepted only with no mapping-protocol
    overrides (breaker v4 evil get/items/values); the snapshot is
    taken from underlying storage, never via overridden methods."""
    if type(value) is dict:
        return value
    if isinstance(value, dict):
        cls = type(value)
        if cls.items is dict.items and cls.get is dict.get \
                and cls.keys is dict.keys and cls.values is dict.values \
                and cls.__len__ is dict.__len__ \
                and cls.__getitem__ is dict.__getitem__ \
                and cls.__iter__ is dict.__iter__ \
                and cls.__contains__ is dict.__contains__:
            return dict(value)
    return None


def _bounded(payload, depth=0, budget=None):
    """Reject oversized payloads: depth, width AND total node budget."""
    if budget is None:
        budget = [1024]
    budget[0] -= 1
    if budget[0] < 0 or depth > 4:
        return False
    if isinstance(payload, dict):
        snap = _plain_snapshot(payload)
        if snap is None or len(snap) > 32:
            return False
        return all(type(k) is str and len(k) <= 64
                   and _bounded(v, depth + 1, budget)
                   for k, v in snap.items())
    if type(payload) in (list, tuple):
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
    if _script_hit(name):
        return None, "name mixes scripts (impersonation guard)"
    _alpha = [c for c in name if c.isalpha()]
    if _alpha and all(ord(c) in _HOMOGLYPH for c in _alpha):
        return None, "name is a homoglyph lookalike (impersonation guard)"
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
    stress = payload.get("stress", 0)
    if type(stress) is not int or stress < 0 or stress > STRESS_CAP:
        return None, "stress must be an int in [0, 10000]"
    banked = payload.get("banked_xp", 0)
    if type(banked) is not int or banked < 0 or banked > XP_CAP:
        return None, "banked_xp must be an int in [0, 1e9]"
    vip = payload.get("vip", "none")
    if type(vip) is not str or vip not in VIP_TIERS:
        return None, "vip tier unknown"
    level = level_for_xp(xp)
    equip_in = _plain_snapshot(payload.get("equipment", {}))
    if equip_in is None or len(equip_in) > len(EQUIPMENT_SLOTS):
        return None, "equipment must be an object of known slots"
    equip = {}
    for slot, item in equip_in.items():
        if type(slot) is not str or slot not in EQUIPMENT_SLOTS:
            return None, "unknown equipment slot"
        item = _plain_snapshot(item)
        if item is None:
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
        if _script_hit(iname) or _impersonation_hit(iname):
            return None, "equipment name refused (impersonation guard)"
        # Normalized echo only: extra keys are stripped, never returned.
        equip[slot] = {"name": iname.strip(),
                           "rarity": RARITIES[RARITIES.index(rarity)]}
    constitution = constitution_for(path, level)
    return {"name": name.strip(), "path": path, "xp": xp, "level": level,
            "stress": min(stress, constitution),
            "constitution": constitution,
            "strained": stress >= constitution * 4 // 5,
            "banked_xp": banked,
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
                      "stress_cost": QUEST_STRESS[kind],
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
    banked_gain = gain if (gain and char["strained"]) else 0
    gain -= banked_gain
    out["banked_xp"] = min(XP_CAP, char["banked_xp"] + banked_gain)
    out["xp"] = min(XP_CAP, char["xp"] + gain)
    if choice in ("accept", "negotiate"):
        out["stress"] = min(char["constitution"],
                            char["stress"] + (18 if choice == "accept" else 8))
    if choice in ("seclusion", "rest"):
        out["stress"] = max(0, char["stress"] - 30)
    out["level"] = level_for_xp(out["xp"])
    out["constitution"] = constitution_for(out["path"], out["level"])
    out["strained"] = out["stress"] >= out["constitution"] * 4 // 5
    out["stage"] = _stage(out["path"], out["level"])
    return {"ok": True, "version": VERSION, "decision": choice,
            "xp_gained": out["xp"] - char["xp"],
            "xp_banked": out["banked_xp"] - char["banked_xp"],
            "character": out}


def jianghu_action(action, payload=None):
    try:
        return _dispatch(action, payload)
    except Exception:
        # No subclass/caller exception propagates (breaker v4 crash).
        return _refuse("payload must be a bounded object")


def _compact_echo_hit(joined):
    """No-separator joined echo: keyword/claim stems + split bare
    marker only, so legit serial items do not FP on the joined
    alnum run (breaker v4)."""
    compact = re.sub(r"[^a-z0-9]", "", _fold(joined))
    if any(c.isdigit() for c in compact) and _KW5_RE.search(compact):
        return True
    if _CLAIM_RE.search(compact):
        return True
    # split-field buygold: name "Buy" + item "Gold" (legit
    # "Gold Earrings" joined still passes)
    if re.search(r"(?:buy|purchase|sellme)gold"
                 r"(?:please|pls|now|vip|tier|$)", compact):
        return True
    return bool(re.search(r"[A-Z]{4,}\d{5,}", joined))


def _dispatch(action, payload=None):
    if type(action) is not str or len(action) > 64:
        return _refuse("unknown action")
    if payload is None:
        payload = {}
    payload = _plain_snapshot(payload)
    if payload is None or not _bounded(payload):
        return _refuse("payload must be a bounded object")
    # Guard only policy/echoed fields; unknown extra fields are
    # stripped, never echoed, and cost no scan (breaker v4 CPU).
    for field in ("name", "note", "item_name", "choice"):
        v = payload.get(field)
        if type(v) is str:
            err = _guard_text(v, "field")
            if err:
                return _refuse(err)
    # Reassembled echo scan: echoed fields in both orders, with
    # short filler slots removed, joined with/without separators
    # (hyphen/shield/reversal split fields, breaker v4).
    _echo = []
    if type(payload.get("name")) is str:
        _echo.append(payload["name"])
    _eq = _plain_snapshot(payload.get("equipment", {}))
    if _eq is not None and len(_eq) <= len(EQUIPMENT_SLOTS):
        for _item in _eq.values():
            _snap = _plain_snapshot(_item)
            if _snap is not None and type(_snap.get("name")) is str:
                _echo.append(_snap["name"])
    if type(payload.get("item_name")) is str:
        _echo.append(payload["item_name"])
    if sum(len(e) for e in _echo) > 2000:
        return _refuse("payload must be a bounded object")
    for e in _echo:
        if _impersonation_hit(e):
            return _refuse("self-claim refused: admin/VIP/XP are earned "
                           "or server-granted, never self-claimed")
    # split-field roots (breaker v5): keyword field + value field,
    # digit fields reassembling a phone, local + domain fields
    _folded_echo = [_fold(e).strip() for e in _echo]
    for _a in _folded_echo:
        if _a in _KEYWORDS or _a in _WEAK:
            for _b in _folded_echo:
                if _b is _a:
                    continue
                _bt = re.findall(r"[a-z]+", _b)
                if _bt and not any(t in _ITEM_NOUNS for t in _bt):
                    return _refuse("secret/PII-shaped text refused; "
                                   "never echoed")
    _digit_fields = [e.strip() for e in _echo
                     if re.fullmatch(r"\+?\d+", e.strip())]
    if len(_digit_fields) >= 2 and \
            10 <= sum(len(d.strip("+")) for d in _digit_fields) <= 16:
        return _refuse("secret/PII-shaped text refused; never echoed")
    for _a in _folded_echo:
        if re.fullmatch(r"[a-z][a-z0-9.+-]*", _a):
            for _b in _folded_echo:
                if re.fullmatch(
                        r"[a-z0-9-]+\s+(?:invalid|com|net|org|io|co|"
                        r"info|biz|me|app|dev)", _b):
                    return _refuse("secret/PII-shaped text refused; "
                                   "never echoed")
    _short_free = [e for e in _echo
                   if len(re.sub(r"[^A-Za-z0-9]", "", e)) > 2]
    _variants_echo = [_echo] if _short_free == _echo else \
        [_echo, _short_free]
    for fields in _variants_echo:
        joined = " the ".join(fields)
        if joined and (_secret_hit(joined) or _claim_hit(joined)):
            return _refuse("secret/PII-shaped text refused; "
                           "never echoed")
        if _compact_echo_hit("".join(fields)):
            return _refuse("secret/PII-shaped text refused; "
                           "never echoed")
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
                          "commerce": dict(COMMERCE_AUDIT),
                          "states": STATES}}
    if _retired_action(action):
        return _refuse("buygold retired: gold/VIP/admin are never sold "
                       "or granted by this organ; VIP is dormant "
                       "plan-only, admin is dormant server-granted only")
    if action in ("awaken", "quest", "decide", "character", "equip",
                  "temper"):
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
        if action == "temper":
            if char["state"] not in ("seclusion", "torpor"):
                return _refuse("tempering requires seclusion or torpor")
            tranche = min(char["banked_xp"], char["constitution"] // 2,
                          XP_CAP - char["xp"])
            out = dict(char, xp=char["xp"] + tranche,
                       banked_xp=char["banked_xp"] - tranche,
                       stress=max(0, char["stress"] - 40))
            out["level"] = level_for_xp(out["xp"])
            out["constitution"] = constitution_for(out["path"],
                                                   out["level"])
            out["strained"] = out["stress"] >= out["constitution"] * 4 // 5
            out["stage"] = _stage(out["path"], out["level"])
            return {"ok": True, "version": VERSION,
                    "xp_converted": tranche,
                    "stress_shed": char["stress"] - out["stress"],
                    "character": out}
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
        if _script_hit(iname) or _impersonation_hit(iname):
            return _refuse("item name refused (impersonation guard)")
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
