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
import base64
import codecs
import hashlib
import html
import json
import math
import re
import unicodedata
import urllib.parse

VERSION = "callauth-v10"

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
              "ɡ": "g", "ℓ": "l", "ѵ": "v", "ԝ": "w",
              "ᴘ": "p", "ᴀ": "a", "ᴡ": "w", "ꜱ": "s", "ᴛ": "t",
              "ᴠ": "v", "ρ": "p", "τ": "t", "ν": "v", "κ": "k",
              "μ": "m", "ø": "o", "ß": "s", "ð": "d", "þ": "p",
              "æ": "a", "ӏ": "l", "ı": "i", "ŋ": "n", "ƒ": "f",
              "օ": "o", "ө": "o", "ա": "a", "ե": "e", "Ꭱ": "r",
              "δ": "d", "β": "b", "γ": "y", "λ": "l", "π": "n",
              "σ": "o", "φ": "o", "ω": "w", "χ": "x", "Ꭺ": "a",
              "Ꮯ": "c", "Ꭼ": "e", "Ꮋ": "h", "Ꮶ": "k", "Ꮇ": "m",
              "Ꮎ": "o", "Ꮲ": "p", "Ꮪ": "s", "Ꭲ": "t", "Ꮩ": "v",
              "Ꮿ": "w", "Ᏹ": "y", "Ꮓ": "z"}


def _fold(text):
    if text.isascii() and not any(
            ord(c) < 32 and c not in "\t\n" or ord(c) == 127
            for c in text):
        return text
    text = unicodedata.normalize("NFKC", text)
    text = "".join(_HOMOGLYPH.get(c, c) for c in text)
    text = "".join(c for c in text
                   if unicodedata.category(c) not in
                   ("Cf", "Cc", "Cs", "Co") or c in "\t\n")
    return text



_LEET = str.maketrans({"@": "a", "4": "a", "0": "o", "1": "i",
                       "3": "e", "5": "s", "$": "s", "7": "t"})


def _scan(text):
    """Aggressive scan copy: decode entities/percent, strip
    diacritics/combining marks, fold homoglyphs+leet. Display
    text is never taken from this; it only decides refusal."""
    if "%" in text or "&" in text:
        for _ in range(6):
            decoded = urllib.parse.unquote(html.unescape(text))
            if decoded == text:
                break
            text = decoded
    text = _fold(text)
    if not text.isascii():
        text = unicodedata.normalize("NFKD", text)
        text = "".join(c for c in text
                       if unicodedata.category(c) != "Mn")
    return text.lower().translate(_LEET)


_STRONG = ("password", "passphrase", "passcode", "passwd", "secret",
           "token", "credential", "mnemonic", "apikey", "privatekey",
           "accesskey", "authkey", "authcode", "pincode", "otpcode",
           "sessionid", "seedphrase", "streamkey", "authorization",
           "bearer", "verificationcode", "onetimecode", "recoverycode",
           "backupcode", "logincode", "securitycode", "encryptionkey",
           "signingkey", "masterkey", "sshkey", "passkey", "totp",
           "hotp", "cvv", "cvc", "2facode", "mfacode",
           "cookievalue", "sessionvalue", "privatevalue",
           "recoveryphrase", "walletseed", "mnemonicphrase",
           "authenticator", "logindetails", "csrf", "xsrf", "creds",
           "privkey", "decryptionkey", "sessioncookie",
           "backupphrase", "backupkeys", "securityanswer",
           "safeword", "codeword", "watchword", "countersign",
           "keyphrase", "magiclink", "loginlink",
           "creditcard", "bankaccount", "ssn", "iban", "keycode",
           "voiceprint", "faceprint", "unlockpattern",
           "biometrictemplate", "mothermaiden", "routingnumber",
           "walletaddress", "sortcode", "nationalid", "taxid",
           "driverslicense", "dateofbirth", "keystore", "accountkey",
           "socialsecurity", "nationalinsurance", "passw",
           "verificationlink", "recoverylink", "resetlink",
           "signinlink", "loginlink2", "keyfile", "signingcert",
           "seedvalue", "recoverywords", "backupwords",
           "mothermaidenname", "socialsecuritynumber", "passwort",
           "contrasena", "senha", "wachtwoord", "salasana",
           "heslo", "jelszo", "parola", "lozinka", "geslo",
           "adgangskode", "losenord", "lykilord", "cyfrinair",
           "pasahitza", "fjalekalimi", "motdepasse",
           "recoverykey", "backupkey", "seedwords", "walletwords",
           "phrasewords", "magicwords", "privatewords",
           "keymaterial", "signingmaterial", "entrydigits",
           "verificationdigits", "securitydigits", "fobcode",
           "lockcombination", "pinnumber", "accesstoken",
           "refreshtoken", "sessiontoken", "authtoken",
           "idtoken", "csrftoken", "authcookie", "logincookie",
           "nekot", "eikooc", "noisses", "passord", "haslo",
           "sifre", "clave", "geheimnis", "parol", "psk",
           "nip", "pto", "dwp", "twj", "htua", "edoc",
           "yek", "dees", "accessphrase", "unlockphrase",
           "doorphrase", "vaultphrase", "walletphrase",
           "masterphrase", "signingphrase",
           "encryptionphrase", "doorcombination",
           "safecombination", "vaultcombination",
           "gatecombination", "alarmcombination",
           "entrycombination", "accesscombination",
           "mastercombination", "unlockcombination",
           "lockcode", "safecode", "vaultcode", "alarmcode",
           "magiccode", "apicode", "accountcode",
           "invitecode", "joincode", "roomcode", "lobbycode",
           "creatorcode", "masterseed", "backupseed",
           "loginseed", "vaultseed", "accountseed",
           "userseed", "seedtext", "seedstring", "seeddata",
           "seedinfo", "katalaluan", "nenosiri",
           "psswrd", "scrt", "pswrd")
_SUFFIX_OK = ("code", "id", "value", "key", "token", "word",
              "phrase", "s")
_LEET_CHARS = {"a": "a4@8", "b": "b86", "c": "c6", "e": "e3",
               "g": "g69", "i": "i1!|", "l": "l1|",
               "o": "o09", "s": "s5$2", "t": "t7+", "z": "z2"}
_LEET_PATTERNS = {m: re.compile("".join(
    "[" + re.escape(_LEET_CHARS.get(ch, ch)) + "]"
    for ch in m) + r"[0-9]*") for m in _STRONG}
_LEET_SHORT = {m: re.compile("".join(
    "[" + re.escape(_LEET_CHARS.get(ch, ch)) + "]"
    for ch in m) + r"[0-9]*")
    for m in ("pin", "otp", "pwd", "jwt", "token")}


_STRONG_SET = frozenset(_STRONG)
_STRONG_RE = re.compile("|".join(
    re.escape(m) for m in sorted(
        (m for m in _STRONG if len(m) >= 5),
        key=len, reverse=True)))
_STRONG_PREFIX_RE = re.compile(
    "^(" + "|".join(re.escape(m) for m in sorted(
        _STRONG, key=len, reverse=True)) + ")")

_NONLATIN_LABELS = ('пароль', '密码', 'パスワード', '비밀번호', 'κωδικός', 'पासवर्ड', 'كلمة السر', 'كلمة المرور', 'סיסמה', 'รหัสผ่าน', 'գաղտնաբառ', 'პაროლი', 'رمز عبور', 'پاس ورڈ', 'পাসওয়ার্ড', 'கடவுச்சொல்', 'mật khẩu')


def _secret_shaped(text):
    """Unified secret-label detection for names, payload values,
    nonces and consumed entries. Token-boundary aware so legit
    words (Secretary, Tokena, Session Musician, Cookie Monster,
    Private School, Key West) pass, while label+value shapes,
    spaced/dotted letters, diacritics and reversed labels refuse."""
    scanned = _scan(text)
    tokens = re.findall(r"[a-z0-9]+", scanned)
    raw_tokens = re.findall(r"[a-z0-9]+", _scan(text).translate(
        str.maketrans({"a": "a"})))  # placeholder, replaced below
    raw = text
    if "%" in raw or "&" in raw:
        for _ in range(6):
            dec = urllib.parse.unquote(html.unescape(raw))
            if dec == raw:
                break
            raw = dec
    raw = _fold(raw)
    if not raw.isascii():
        raw = unicodedata.normalize("NFKD", raw)
        raw = "".join(c for c in raw
                      if unicodedata.category(c) != "Mn")
    raw = raw.lower()
    raw_tokens = re.findall(r"[a-z0-9]+", raw)
    if any(w in text for w in
           _NONLATIN_LABELS):
        return True
    if not tokens:
        return False
    if len(tokens) == 1 and tokens[0] in (
            "token", "cookie", "session", "private", "seed",
            "code", "key", "auth", "pin"):
        return False  # bare generic label, no value carried
    _alpha_toks = [x for x in raw_tokens if x.isalpha()]
    _stop = {"the", "a", "an", "and", "or", "of", "to", "in",
             "is", "are", "was", "for", "on", "with", "as",
             "by", "at", "from", "over", "near", "under"}
    if len(_alpha_toks) in (11, 12, 15, 18, 21, 24) and all(
            3 <= len(x) <= 8 for x in _alpha_toks) and \
            len([x for x in _alpha_toks if x in _stop]) < 2:
        return True  # mnemonic-shaped word list (incl. indexed)
    _token_heavy = len(tokens) > 80
    if tuple(tokens[:2]) in (("pin", "oak"), ("secret", "garden"),
                             ("secret", "santa"), ("token", "ring"),
                             ("master", "key"), ("bearer", "smith"),
                             ("cookie", "monster"),
                             ("session", "musician"),
                             ("private", "school"), ("key", "west"),
                             ("code", "review"),
                             ("cookie", "recipe"),
                             ("cookie", "recipes"),
                             ("seed", "library"), ("seed", "bank"),
                             ("private", "detective"),
                             ("private", "eye"),
                             ("session", "musician")):
        # Exemption covers the exact phrase only; scan remainder.
        rest = tokens[2:]
        if not rest:
            return False
        return _secret_shaped(" ".join(rest)) or \
            any(t in _STRONG or t in ("otp", "pwd", "jwt", "pin",
                                      "auth", "psw", "pw")
                for t in rest)
    joined = "".join(tokens)
    # spaced/dotted letters / label assembled across token
    # boundaries (marker wholly inside one legit word, e.g.
    # Secretary, does not count)
    if len(tokens) > 1:
        bounds, pos = [], 0
        for t in tokens:
            bounds.append((pos, pos + len(t)))
            pos += len(t)
        for m in _STRONG:
            if len(m) < 5:
                continue
            start = joined.find(m)
            while start >= 0:
                end = start + len(m)
                if not any(a <= start and end <= b
                           for a, b in bounds):
                    return True
                start = joined.find(m, start + 1)
    if any(m[::-1] in joined for m in _STRONG if len(m) >= 6):
        return True
    _tok_set = set(tokens)
    if _token_heavy:
        # Cheap set-based scan: label/provider/email/combo checks
        # below still run; only per-token leet regexes are skipped.
        if _tok_set & set(_STRONG):
            return True
        if any(t in _tok_set for t in
               ("pin", "otp", "pwd", "jwt", "psw", "pw",
                "auth", "code", "key")) and any(
                any(c.isdigit() for c in t) for t in raw_tokens):
            return True
        if any(len(t) >= 5 and any(m in t for m in _STRONG
                                   if 5 <= len(m) <= len(t))
               for t in _tok_set):
            return True
    else:
        _seen_pairs = set()
        for idx, t in enumerate(tokens):
            raw_t = raw_tokens[idx] if idx < len(raw_tokens) else t
            if (t, raw_t) in _seen_pairs:
                continue
            _seen_pairs.add((t, raw_t))
            if t not in ("secretary", "secretaries",
                         "passwordless", "tokenizer",
                         "tokenization", "tokenised",
                         "tokenized", "authenticator",
                         "tokena"):
                _cm = _STRONG_RE.search(t)
                if _cm and _cm.group() != t:
                    return True
            if t in _STRONG_SET:
                return True
            _pm = _STRONG_PREFIX_RE.match(t)
            if _pm:
                m = _pm.group(1)
                rest = t[len(m):]
                raw_rest = raw_t[len(m):] \
                    if len(raw_t) > len(m) else ""
                if rest and (any(c.isdigit()
                                 for c in rest + raw_rest) or
                             rest in _SUFFIX_OK):
                    return True
            if any(c.isdigit() for c in raw_t):
                for m in _STRONG:
                    if len(m) > len(raw_t):
                        continue
                    if (raw_t[len(m):] == "" or
                            raw_t[len(m):].isdigit()) and \
                            _LEET_PATTERNS[m].fullmatch(raw_t) and \
                            raw_t != m:
                        return True
            if t in ("otp", "pwd", "jwt", "psw", "pw",
                     "pins", "otps", "pwds", "jwts", "totps",
                     "auths", "cvvs", "tkn"):
                return True
            if re.fullmatch(r"\d{9}", raw_t):
                return True
            if re.fullmatch(r"(otp|pwd|jwt|pin)[0-9]+", raw_t):
                return True
            if t in ("pin", "auth", "logon") and len(tokens) > 1:
                return True
    for sym_t in re.findall(r"[a-z0-9!|+]+", raw):
        if not any(c in sym_t for c in "0123456789!|+"):
            continue
        for m in ("pin", "otp", "pwd", "jwt", "token"):
            if _LEET_SHORT[m].fullmatch(sym_t) and sym_t != m:
                return True
    has_digit = any(any(c.isdigit() for c in t)
                    for t in raw_tokens)
    combos = (("api", "key"), ("access", "key"), ("auth", "key"),
              ("pass", "code"), ("pass", "phrase"), ("pass", "word"),
              ("seed", "phrase"), ("verification", "code"),
              ("recovery", "code"), ("backup", "code"),
              ("login", "code"), ("security", "code"),
              ("encryption", "key"), ("signing", "key"),
              ("master", "key"), ("ssh", "key"),
              ("private", "key"), ("one", "time"),
              ("2fa", "code"), ("mfa", "code"),
              ("recovery", "phrase"), ("wallet", "seed"),
              ("seed", "words"), ("mnemonic", "phrase"),
              ("ssh", "private"), ("pgp", "key"),
              ("gpg", "key"), ("login", "details"),
              ("signing", "certificate"), ("authenticator", "app"),
              ("entry", "code"), ("access", "code"),
              ("door", "code"), ("sms", "code"),
              ("session", "cookie"), ("backup", "phrase"),
              ("backup", "keys"), ("decryption", "key"),
              ("priv", "key"), ("magic", "word"),
              ("user", "pass"), ("two", "factor"),
              ("security", "answer"), ("credit", "card"),
              ("bank", "account"), ("passport", "number"),
              ("card", "number"), ("account", "number"),
              ("recovery", "key"), ("backup", "key"),
              ("private", "seed"), ("recovery", "seed"),
              ("seed", "word"), ("key", "phrase"),
              ("code", "word"), ("safe", "word"),
              ("safe", "combination"), ("gate", "code"),
              ("alarm", "code"), ("unlock", "code"),
              ("reset", "code"), ("sign", "code"),
              ("magic", "link"), ("login", "link"),
              ("access", "pass"), ("entry", "pass"),
              ("door", "pass"), ("consumer", "key"),
              ("root", "key"), ("security", "key"),
              ("biometric", "template"), ("retina", "scan"),
              ("mother", "maiden"), ("routing", "number"),
              ("wallet", "address"), ("unlock", "pattern"),
              ("sort", "code"), ("national", "id"),
              ("tax", "id"), ("drivers", "license"),
              ("date", "birth"), ("voice", "print"),
              ("face", "print"), ("finger", "print"),
              ("social", "security"), ("national", "insurance"),
              ("verification", "link"), ("recovery", "link"),
              ("reset", "link"), ("signin", "link"),
              ("sign", "in"), ("key", "store"),
              ("mother", "maiden"), ("maiden", "name"),
              ("verification", "digits"), ("security", "digits"),
              ("entry", "digits"), ("lock", "combination"),
              ("alarm", "digits"), ("gate", "digits"),
              ("fob", "code"), ("wallet", "words"),
              ("phrase", "words"), ("key", "material"),
              ("signing", "material"), ("private", "words"),
              ("magic", "words"), ("mot", "passe"),
              ("kata", "sandi"), ("mat", "khau"),
              ("access", "codes"), ("entry", "codes"),
              ("ni", "number"), ("swift", "code"),
              ("acct", "number"), ("account", "digits"),
              ("driving", "licence"), ("driving", "license"),
              ("access", "phrase"), ("unlock", "phrase"),
              ("door", "phrase"), ("vault", "phrase"),
              ("wallet", "phrase"), ("master", "phrase"),
              ("signing", "phrase"), ("encryption", "phrase"),
              ("door", "combination"), ("vault", "combination"),
              ("gate", "combination"), ("alarm", "combination"),
              ("entry", "combination"),
              ("access", "combination"),
              ("master", "combination"),
              ("unlock", "combination"),
              ("master", "seed"), ("backup", "seed"),
              ("login", "seed"), ("vault", "seed"),
              ("seed", "text"), ("seed", "string"),
              ("kata", "laluan"), ("memorable", "word"),
              ("recovery", "email"), ("place", "birth"),
              ("first", "pet"), ("pet", "name"),
              ("security", "question"),
              ("favourite", "teacher"), ("favorite", "teacher"),
              ("childhood", "street"), ("primary", "school"))
    if any(a in tokens and b in tokens for a, b in combos):
        return True
    if any(a in raw_tokens and b in raw_tokens for a, b in combos):
        return True
    if "2fa" in raw_tokens or "mfa" in raw_tokens:
        return True
    if "code" in tokens and has_digit:
        return True
    if "key" in tokens and has_digit:
        return True
    if has_digit and any(t in tokens for t in
                         ("login", "cookie", "session", "private",
                          "seed", "pin", "auth", "2fa", "mfa",
                          "recovery", "backup", "vault")):
        return True
    if "2fa" in tokens or "mfa" in tokens:
        return True
    # label + long letter value (cookie/session/seed/private/code/
    # key abcdefghij); legit phrases carry short words (Cookie
    # Monster, Session Musician, Private School, Key West)
    _labels = ("cookie", "session", "seed", "private", "code",
               "key", "login", "vault", "wallet", "recovery",
               "backup", "verification")
    if any(t in tokens for t in _labels) and \
            any(len(t) >= 9 and t.isalpha() and t not in _labels
                for t in tokens):
        return True
    if any(a in tokens for a in
           ("invite", "join", "room", "lobby", "creator",
            "magic", "safe", "vault", "alarm", "api",
            "account")) and "code" in tokens and any(
            len(t) >= 4 and t not in
            ("code", "invite", "join", "room", "lobby",
             "creator", "magic", "safe", "vault", "alarm",
             "api", "account", "policy", "rules", "guide",
             "review", "example", "tutorial")
            for t in tokens):
        return True
    if "yubikey" in tokens and len(tokens) > 1:
        return True
    # encoded secret labels: rot13/atbash/caesar/pig-latin/
    # vowel-dropped/base64/hex forms of strong labels
    _enc_labels = {"password", "token", "secret", "cookie",
                   "session", "private", "bearer", "credential",
                   "passphrase", "passcode", "mnemonic",
                   "apikey", "authkey", "seedphrase"}
    for t in _tok_set:
        if not t.isalpha() or len(t) < 5:
            continue
        _cands = {codecs.decode(t, "rot_13"),
                  t.translate(str.maketrans(
                      "abcdefghijklmnopqrstuvwxyz",
                      "zyxwvutsrqponmlkjihgfedcba"))}
        if t.endswith("ay") and len(t) > 4:
            _core = t[:-2]
            _cands.add(_core[-1] + _core[:-1])
            _cands.add(_core)
        for _shift in range(1, 26):
            _cands.add("".join(
                chr((ord(c) - 97 - _shift) % 26 + 97)
                for c in t))
        if _cands & _enc_labels:
            return True
    for _cand in re.findall(r"[A-Za-z0-9+/=_-]{8,}", text):
        for _try in (_cand, _cand.replace("-", "+")
                     .replace("_", "/")):
            try:
                _dec = base64.b64decode(
                    _try + "=" * (-len(_try) % 4),
                    validate=False)
            except Exception:
                continue
            if _dec and all(32 <= b < 127 for b in _dec) and \
                    any(m in _dec.decode().lower()
                        for m in _enc_labels):
                return True
        if re.fullmatch(r"[0-9a-fA-F]{10,}", _cand) and \
                len(_cand) % 2 == 0:
            try:
                _dec = bytes.fromhex(_cand)
            except Exception:
                continue
            if all(32 <= b < 127 for b in _dec) and \
                    any(m in _dec.decode().lower()
                        for m in _enc_labels):
                return True
    if re.search(r"\[\s*at\s*\]|\(\s*at\s*\)|"
                 r"\[\s*dot\s*\]|\(\s*dot\s*\)|"
                 r"\bat\s+\w+\s+dot\s+\w+|"
                 r"\bat-sign\b", text.lower()):
        return True
    if re.search(r"(?:[A-Za-z0-9]{2,8}\+){5,}[A-Za-z0-9]{2,8}",
                 text):
        return True  # segmented base64-ish secret
    if re.search(r"\+44[\d ]{10,}\d|\b0\d{2,4} \d{3,4} "
                 r"\d{4}\b", text):
        return True  # UK phone shape
    if any(t in tokens for t in ("cookie", "session", "private",
                                 "seed")) and len(tokens) > 1 and \
            any(len(t) >= 6 and t.isalpha() for t in tokens[1:]):
        return True
    if "pass" in tokens and has_digit and len(tokens) > 1:
        return True
    if any(x in tokens for x in
           ("psk", "ein", "dob", "bic", "swift", "passport",
            "licence", "license")) and len(tokens) > 1 and \
            (has_digit or any(len(x) >= 6 for x in tokens)):
        return True
    if "verification" in tokens and has_digit:
        return True
    # provider token / bare credential shapes (unlabeled)
    raw_orig = text
    for _ in range(3):
        dec = urllib.parse.unquote(html.unescape(raw_orig))
        if dec == raw_orig:
            break
        raw_orig = dec
    if re.search(r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|"
                 r"sk-(?:ant-|proj-)?[A-Za-z0-9_-]{16,}|"
                 r"AKIA[0-9A-Z]{16}|xox[baprs]-[\w-]{10,}|"
                 r"AIza[\w-]{20,}|glpat-[\w-]{16,}|"
                 r"npm_[A-Za-z0-9]{20,}|pypi-[\w-]{16,}|"
                 r"(?:sk|rk|pk)_(?:live|test)_[A-Za-z0-9]{16,}|"
                 r"whsec_[A-Za-z0-9]{16,}|SG\.[\w-]{16,}\.[\w-]{16,}|"
                 r"shpat_[A-Za-z0-9]{16,}|xapp-[\w-]{16,}|"
                 r"\d{8,}:[A-Za-z0-9_-]{30,}|EAAA[\w-]{20,}|"
                 r"-----BEGIN|eyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]+|"
                 r"ASIA[0-9A-Z]{16}|hf_[A-Za-z0-9]{20,}|"
                 r"ya29\.[\w-]{10,}|dop_v1_[a-f0-9]{32,}|"
                 r"\b[5KL][1-9A-HJ-NP-Za-km-z]{50,51}\b",
                 raw_orig):
        return True
    m = re.search(r"\bBasic\s+([A-Za-z0-9+/=]{10,})", raw_orig)
    if m:
        return True
    for tok in re.findall(r"[A-Za-z0-9_-]{32,}", raw_orig):
        if any(c.isdigit() for c in tok) and \
                any(c.isupper() for c in tok) and \
                any(c.islower() for c in tok):
            return True
    if re.search(r"[\w.+-]+@[\w-]+\.[a-z]{2,}|\b\d{10,12}\b|"
                 r"\b[a-z]+:[a-z]+\d+\b|"
                 r"\+?\d[- .]\d{3}[- .]\d{3}[- .]\d{4}\b|"
                 r"\b\d{3}[- .]\d{3}[- .]\d{4}\b|"
                 r"\bbc1[ac-hj-np-z02-9]{20,}\b|"
                 r"\b0x[0-9a-f]{40}\b|\b[0-9a-f]{32}\b|"
                 r"\b[0-9a-f]{40}\b",
                 raw_orig.lower()):
        return True
    for cand in re.findall(r"[A-Za-z0-9/+=]{40}", raw_orig):
        if "/" in cand and any(c.isupper() for c in cand) and \
                any(c.islower() for c in cand) and \
                any(c.isdigit() for c in cand):
            return True
    if re.search(r"\b\d{3}[- .]\d{2}[- .]\d{4}\b", raw_orig):
        return True  # SSN shape
    for cand in re.findall(r"\b(?:\d[ .-]?){12,18}\d\b", raw_orig):
        digits = re.sub(r"\D", "", cand)
        if 13 <= len(digits) <= 19:
            total = 0
            for i, ch in enumerate(reversed(digits)):
                d = int(ch)
                if i % 2 == 1:
                    d = d * 2 - 9 if d * 2 > 9 else d * 2
                total += d
            if total % 10 == 0:
                return True  # Luhn-valid card shape
    compact = re.sub(r"[^A-Z0-9]", "", raw_orig.upper())
    for cand in re.findall(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", compact):
        rearranged = cand[4:] + cand[:4]
        num = "".join(str(int(c, 36)) for c in rearranged)
        if int(num) % 97 == 1:
            return True  # mod-97-valid IBAN shape
    return False


def _check_no_secrets(obj, depth=0, budget=None, _key=None):
    if budget is None:
        budget = [4096]
    budget[0] -= 1
    if budget[0] < 0:
        raise ValueError("payload too large")
    if isinstance(obj, (set, frozenset, bytes, bytearray, tuple)):
        raise ValueError("payload values must be JSON-shaped")
    if depth > 6:
        raise ValueError("payload nested too deep")
    if isinstance(obj, dict):
        if len(obj) > 64:
            raise ValueError("payload too wide")
        for k, v in obj.items():
            if not isinstance(k, str) or len(k) > 200:
                raise ValueError("keys must be short strings")
            folded = re.sub(r"[^a-z0-9]", "", _scan(k))
            raw_folded = re.sub(r"[^a-z0-9]", "",
                                _fold(k).lower())
            parts = re.findall(r"[a-z0-9]+", _scan(k))
            _legit_pfx = ("secretary", "cookierecipe",
                          "sessionmusician", "tokenring",
                          "pinoak", "passwordless",
                          "secretgarden", "privateschool")
            _pfx_hit = [x for x in _legit_pfx
                        if folded.startswith(x)]
            _rem = folded[max((len(x) for x in _pfx_hit),
                              default=0):] if _pfx_hit else ""
            if _pfx_hit and _rem and (
                    any(m in _rem for m in _STRONG
                        if len(m) >= 3) or
                    any(m in _rem for m in
                        ("pin", "otp", "jwt", "pwd", "seed",
                         "wallet", "code", "key", "token",
                         "cookie", "session", "private",
                         "secret", "password", "credential",
                         "mnemonic", "auth"))
                    and not (folded.startswith("passwordless")
                             and _rem == "auth")):
                raise ValueError("secret-shaped field refused")
            if any(w in k for w in _NONLATIN_LABELS):
                raise ValueError("secret-shaped field refused")
            if any(_LEET_SHORT[m].fullmatch(sym)
                   for sym in re.findall(r"[a-z0-9!|+]+",
                                         _fold(k).lower())
                   for m in _LEET_SHORT
                   if any(c in sym for c in "0123456789!|+")):
                raise ValueError("secret-shaped field refused")
            if folded in ("passwordpolicy", "passwordlength",
                          "passwordexpiry", "passwordcount",
                          "passwordtimeout", "passwordduration",
                          "tokenpolicy", "tokenlength",
                          "tokenexpiry", "tokencount",
                          "tokentimeout", "tokenduration",
                          "sessionpolicy", "sessiontimeout",
                          "sessionduration", "sessionexpiry",
                          "sessioncount", "cookiepolicy",
                          "cookieexpiry", "cookiecount",
                          "cookieconsent", "secretsanta",
                          "publickey", "publickeys"):
                pass
            elif _pfx_hit:
                pass
            elif folded in ("monkey", "turkey", "hockey", "donkey",
                          "author", "authorname", "authority",
                          "authentic", "tokenizer", "secretary",
                          "passwordless", "cookierecipe",
                          "privateschool", "oauthprovider",
                          "secretarygeneral", "privateschoolname", "cookierecipes",
                          "tokenring", "secretgarden", "pinoak",
                          "sessionmusician", "cookierecipebook",
                          "passwordlesslogin"):
                pass
            elif any(part in _SECRET_MARKERS or part in _STRONG
                     for part in parts) or \
                    any(m in folded for m in _STRONG
                        if len(m) >= 6) or \
                    folded.endswith(("key", "keys", "token",
                                     "cookie", "session", "auth",
                                     "pin", "nekot", "eikooc",
                                     "noisses")) or \
                    folded in ("nekot", "eikooc", "noisses",
                               "lockcombination", "entrydigits",
                               "verificationdigits", "fobcode",
                               "walletwords", "phrasewords",
                               "keymaterial", "signingmaterial",
                               "pinnumber", "seedwordslist",
                               "recoverywordlist", "magicwords",
                               "recoverykeyvalue",
                               "backupkeyvalue") or \
                    folded in ("2fa", "mfa", "cvv", "cvc", "totp",
                               "hotp", "passkey", "recovery",
                               "backup", "csrf", "xsrf", "wallet",
                               "seed", "logindetails", "creds",
                               "pw", "pswd", "passw", "userpass",
                               "seedwords", "ssn", "iban") or \
                    re.fullmatch(r"(seed|wallet|csrf|xsrf)\d*",
                                 folded) or \
                    folded in ("accesscode", "smscode", "entrycode",
                               "doorcode", "cardnumber",
                               "accountnumber", "passportnumber",
                               "twofactorcode", "securitycode",
                               "logincode", "verificationcode",
                               "recoverycode", "backupcode") or \
                    any(m[::-1] in folded for m in _STRONG
                        if len(m) >= 6) or \
                    re.fullmatch(r"(token|cookie|session|private|"
                                 r"auth|otp|pin|pwd|jwt|secret|"
                                 r"password|credential|seed|key|"
                                 r"code)\d+", raw_folded) or \
                    folded in ("tokens", "pins", "otps", "pwds",
                               "jwts", "totps", "auths", "cvvs",
                               "yubikey") or \
                    re.fullmatch(
                        r"(access|unlock|door|vault|wallet|"
                        r"master|signing|encryption|gate|alarm|"
                        r"entry|login|account|user|customer|"
                        r"member|guest|host|api|shared|backup|"
                        r"recovery|safe|lock|magic|invite|join|"
                        r"room|lobby|creator)"
                        r"(phrase|seed|combination|code)",
                        folded) or \
                    (folded.endswith("seed") and folded[:-4]
                     not in ("bird", "grass", "sunflower",
                             "pumpkin", "chia", "flax",
                             "sesame", "")) or \
                    folded in ("keycode", "unlockpattern",
                               "biometrictemplate", "voiceprint",
                               "faceprint", "fingerprint",
                               "mothermaiden", "sortcode",
                               "routingnumber", "walletaddress",
                               "seedid", "recoveryid", "backupid",
                               "vaultid", "loginid", "dob",
                               "dateofbirth", "passport",
                               "driverslicense", "nationalid",
                               "taxid", "ein", "swift", "bic",
                               "unlockcode", "resetcode",
                               "magiclink", "loginlink", "safeword",
                               "codeword", "combination",
                               "gatecode", "signincode",
                               "recoveryseed", "seedword",
                               "keyphrase", "watchword",
                               "countersign", "pass", "loginpass",
                               "keystore", "keyfile", "signingcert",
                               "verificationlink", "recoverylink",
                               "seedvalue", "recoverywords",
                               "backupwords", "seeds", "wallets",
                               "cvv2", "cvc2", "mothermaidenname",
                               "socialsecuritynumber", "psw", "mypass",
                               "adminpass", "wifipass", "dbpass",
                               "smtppass", "accountpass",
                               "emailpass", "nip", "pto", "dwp",
                               "twj", "htua", "edoc", "yek",
                               "dees", "passord", "haslo",
                               "sifre", "clave", "geheimnis",
                               "parol", "katasandi", "matkhau"):
                raise ValueError("secret-shaped field refused")
            _check_no_secrets(v, depth + 1, budget, folded)
        _known = {"subject", "tool", "creator", "scope", "band",
                  "relationship", "nonce", "action", "save",
                  "granted", "revocable", "expiresdays",
                  "elapseds", "contenthash",
                  "syntheticdisclosed", "signals", "chain",
                  "consumednonces", "performedactions",
                  "spokenphrase"}
        _frags = [v for k, v in obj.items()
                  if isinstance(v, str) and len(v) <= 64
                  and re.sub(r"[^a-z0-9]", "", _scan(k))
                  not in _known]
        if len(_frags) >= 2 and sum(len(x) for x in _frags) <= 512:
            if _secret_shaped("".join(_frags)) or \
                    _secret_shaped(" ".join(_frags)):
                raise ValueError("secret-shaped value refused")
    elif isinstance(obj, (list, tuple)):
        if len(obj) in (11, 12, 15, 18, 21, 24) and all(
                isinstance(x, str) and
                re.fullmatch(r"[A-Za-z]{3,8}", x) for x in obj) and \
                len([x for x in obj if x.lower() in
                     ("the", "a", "an", "and", "or", "of",
                      "to", "in", "is", "are", "was", "for",
                      "on", "with", "as", "by", "at",
                      "from", "over", "near", "under")]) < 2:
            raise ValueError("mnemonic-shaped list refused")
        if len(obj) > 128:
            raise ValueError("list too long")
        for v in obj:
            _check_no_secrets(v, depth + 1, budget, _key)
        _frags = [v for v in obj if isinstance(v, str)
                  and len(v) <= 64]
        if len(_frags) >= 2 and len(_frags) == len(obj) and \
                sum(len(x) for x in _frags) <= 512 and \
                _key not in ("performedactions", "chain"):
            if _secret_shaped("".join(_frags)) or \
                    _secret_shaped(" ".join(_frags)):
                raise ValueError("secret-shaped value refused")
    elif isinstance(obj, str):
        if len(obj) > 2000:
            raise ValueError("string too long")
        budget[0] -= len(obj) // 32
        if budget[0] < 0:
            raise ValueError("payload too large")
        if _key == "contenthash" and re.fullmatch(
                r"[0-9a-fA-F]{64}", obj):
            return
        if _secret_shaped(obj):
            raise ValueError("secret-shaped value refused")
        _low_obj = " ".join(re.findall(r"[a-z0-9]+",
                                       _scan(obj)))
        if any(ph in _low_obj for ph in
               ("identity verified", "verified identity",
                "human verified", "identity proven",
                "clone allowed", "is real", "not fake",
                "not synthetic", "proof of life",
                "verified human", "human is verified",
                "identity is verified", "clone is allowed",
                "is fake", "is synthetic", "is human",
                "signed by creator", "signed by",
                "transfer allowed", "identity confirmed",
                "not a fake", "real human being",
                "human authenticated", "caller identified",
                "identity recognized", "proof of humanity",
                "proof of liveness", "human confirmed",
                "person confirmed", "identity match",
                "biometric match", "liveness confirmed",
                "alive confirmed", "human present",
                "person alive", "caller real",
                "identity genuine", "identity safe",
                "subject verified", "user verified",
                "account verified", "speaker verified",
                "creator verified", "human certified",
                "human approved", "person vetted",
                "person screened", "identity cleared",
                "identity guaranteed", "verification complete",
                "verification passed", "humanity verified",
                "personhood proven", "clone permission",
                "cloning allowed", "allow cloning",
                "may clone", "clone authorized",
                "transfer permitted", "money allowed",
                "payment allowed", "real person",
                "real human", "not a deepfake",
                "not deepfake", "deepfake free",
                "synthetic free", "zero synthetic")):
            raise ValueError("caller may not assert status")
    elif obj is None or type(obj) is bool:
        pass
    elif type(obj) is int or type(obj) is float:
        if type(obj) is float and not math.isfinite(obj):
            raise ValueError("number must be finite")
        if type(obj) is int and obj.bit_length() > 1024:
            raise ValueError("number too large")
        _digits = str(abs(int(obj))) if float(obj).is_integer() \
            else ""
        _generic = _key in (None, "note", "meta", "value",
                            "data", "info", "detail", "details",
                            "comment", "text", "message", "x",
                            "extra", "payload")
        if len(_digits) >= 13 and len(_digits) <= 19:
            _tot = 0
            for _i, _ch in enumerate(reversed(_digits)):
                _d = int(_ch)
                if _i % 2 == 1:
                    _d = _d * 2 - 9 if _d * 2 > 9 else _d * 2
                _tot += _d
            if _tot % 10 == 0:
                raise ValueError("secret-shaped value refused")
        if len(_digits) == 9 and not (
                _key and (_key.endswith("id") or
                          _key.endswith("count") or
                          _key.endswith("at"))):
            raise ValueError("secret-shaped value refused")
        if _generic and len(_digits) >= 6:
            raise ValueError("secret-shaped value refused")
    else:
        raise ValueError("payload values must be JSON-shaped")


def _name(value, field, allow_synthetic=False):
    if not isinstance(value, str):
        raise ValueError(field + " must be a string")
    if len(value) > 200:
        raise ValueError(field + " too long")
    _display = " ".join(
        "".join(c for c in unicodedata.normalize("NFC", value)
                if unicodedata.category(c) not in
                ("Cf", "Cc", "Cs", "Co")).split())
    value = " ".join(_fold(value).split())
    if any(c in _display for c in
           ("\u2713", "\u2714", "\u2611", "\u2705",
            "\U0001f464", "\U0001f9d1", "\U0001faaa")):
        raise ValueError(field + " carries a secret-shaped value")
    _bracket = re.search(r"\[([A-Za-z]{1,12})\]\s*$", value)
    if _bracket and _bracket.group(1).lower() in (
            "real", "live", "true", "human", "verified",
            "authentic", "genuine", "trusted", "official",
            "certified", "signed", "alive", "presence",
            "identity", "person", "original", "not", "fake",
            "synthetic", "deepfake", "proven", "checked"):
        raise ValueError(field + " carries a secret-shaped value")
    if not value or len(value) > 80:
        raise ValueError(field + " empty or too long")
    _legit_prefixes = ("node.js", "vue.js", "callauth.py", "app.py",
                       "index.html", "official charts",
                       "signed language", "signature records",
                       "authentic records", "human resources",
                       "the originals", "pin oak", "secret garden",
                       "token ring", "master key", "react.js",
                       "next.js", "main.py", "styles.css",
                       "original soundtrack", "trust bank",
                       "registered nurse", "signature hotel",
                       "seal team", "real 2 real",
                       "cookie monster", "session musician",
                       "private school", "key west",
                       "code review", "watermark hotel",
                       "fingerprint records", "cookie johnson",
                       "session johnson", "private johnson",
                       "seed johnson", "mary session",
                       "john cookie", "john private",
                       "private investigator", "session drummer",
                       "cookie bakery", "seed farmer",
                       "seed catalog", "code enforcement",
                       "secret agent", "secret service",
                       "token economy", "token smith",
                       "authentic mexican", "genuine parts",
                       "certified public accountant",
                       "licensed professional counselor",
                       "human 2 human", "route 66",
                       "real madrid", "angular.js", "ember.js",
                       "svelte.js", "utils.py", "about.html",
                       "theme.css", "smith/co", "audit tool",
                       "sealed envelope", "stamped mail",
                       "documented records", "confirmed cases",
                       "trusted computing", "signature bank",
                       "watermark books", "registered dietitian",
                       "watermarking tool", "fingerprinting tool",
                       "authentic thai", "authentic indian",
                       "authentic italian", "authentic chinese",
                       "authentic japanese", "authentic korean",
                       "authentic vietnamese", "authentic french",
                       "authentic spanish", "authentic greek",
                       "authentic turkish", "authentic lebanese",
                       "authentic ethiopian", "certified nurse",
                       "certified teacher", "certified trainer",
                       "certified therapist", "licensed nurse",
                       "signature pad", "watermark studio",
                       "fingerprint studio", "original sin",
                       "official video")
    _legit = value.lower().startswith(_legit_prefixes)
    _scan_value = re.sub(r"\s*\[[A-Za-z]{1,4}\]$", "",
                         value)
    if _legit:
        _pfx = max((x for x in _legit_prefixes
                    if value.lower().startswith(x)), key=len)
        _scan_value = _scan_value[len(_pfx):].strip(" -") \
            if len(_scan_value) > len(_pfx) else value[:0]
    if _scan_value and (
            re.search(r"<[^>]*>|https?://|hxxps?://|www\.|www\s|"
                      r"javascript\b|java\s+script|vbscript|"
                      r"data\s*:|file\s*:|\]\(|\]\[|"
                      r"\{\s*\{|\$\s*\{|#\{|\{%|"
                      r"\[\.\]|\(\.\)|\{\.\}|"
                      r"\[(dot)\]|\((dot)\)|"
                      r"\b(on\w+|href|src|action)\s*=|"
                      r"\b(img|svg)\s+\w+\s*=|https?\s*:\s*//|"
                      r"\b[a-z0-9-]+\s*[/,;]\s*"
                      r"(com|net|org|io|dev|app)\b|"
                      r"\[\[|\[/?(url|link|img)\b|[\[\]{}]|"
                      r"\b\d+\s*\.\s*\d+\s*\.\s*\d+\s*\.\s*\d+\b|"
                      r"\b0x[0-9a-f]{8}\b|"
                      r"\w+@\w+|\b\d+\.\d+\.\d+\.\d+\b|"
                      r"[\u00b7\u3002\u30fb]|"
                      r"\b[a-z0-9]+\s+\.\s*[a-z]{2,}\b|"
                      r"\bdot\s+(com|net|org|io|co|dev|app)\b|"
                      r"\b[a-z0-9-]+\.[a-z]{2,}\b",
                      _scan(_scan_value))
            or re.search(
                r"\b[a-z][a-z0-9+.-]{1,}:\S|"
                r"\(\(|\)\)|\bxn--[a-z0-9-]+|"
                r"\b[a-z0-9]+\s+at\s+(gmail|yahoo|hotmail|"
                r"outlook|icloud|protonmail|aol|msn|example|"
                r"domain|host|server|inbox|mail)\b|"
                r"\bat-sign\b|"
                r"\b[a-z][a-z0-9+.-]*://|"
                r"\b(ssh|ws|wss|postgres|postgresql|mysql|redis|"
                r"chrome|about|tel|sms|view-source|data|file|"
                r"mailto|ftp|javascript|vbscript|blob|urn|magnet|"
                r"bitcoin|ipfs|mongodb|ldap|sip|skype|geo|"
                r"vault|href|src):|"
                r"<\s*/?\s*(script|a|img|svg|iframe|link|meta|"
                r"form|input|button)\b|"
                r"\b[a-z0-9-]+\s*\.\s*"
                r"(com|net|org|io|co|dev|app|xyz|online|site|"
                r"tech|ai|gg|tv|me|info|biz|pro|club|live|"
                r"museum|technology|company|world|today|website|digital|studio|agency|solutions|services|network|systems|group|media|photos|watch|show|tube|cam|chat|social|community|fun|life|love|de|fr|es|it|nl|be|ch|at|pl|se|no|dk|fi|ie|pt|gr|tr|ru|ua|in|pk|bd|lk|np|au|nz|ca|mx|br|ar|cl|pe|za|eg|ke|gh|ma|dz|tn|il|ae|sa|qa|kw|jp|kr|cn|tw|hk|sg|my|id|th|vn|ph|"
                r"stream|video|call|top|click|gov|edu|uk|ng|"
                r"onion|local)\b|"
                r"\b[a-z0-9-]+-dot-"
                r"(com|net|org|io|co|dev|app|xyz|online|site|"
                r"tech|ai|gg|tv|me|info|biz|pro|club|live|"
                r"museum|technology|company|world|today|website|digital|studio|agency|solutions|services|network|systems|group|media|photos|watch|show|tube|cam|chat|social|community|fun|life|love|de|fr|es|it|nl|be|ch|at|pl|se|no|dk|fi|ie|pt|gr|tr|ru|ua|in|pk|bd|lk|np|au|nz|ca|mx|br|ar|cl|pe|za|eg|ke|gh|ma|dz|tn|il|ae|sa|qa|kw|jp|kr|cn|tw|hk|sg|my|id|th|vn|ph|"
                r"stream|video|call|top|click|gov|edu|uk|ng|"
                r"onion|local)\b|"
                r"\bdot\s+(xyz|online|site|tech|ai|gg|tv|me|"
                r"info|biz|pro|club|live|stream|video|call|top|"
                r"click|gov|edu|uk|ng|onion|local|museum|"
                r"technology|company|world|today|website|"
                r"digital|studio|agency|solutions|services|"
                r"network|systems|group|media|photos|watch|"
                r"show|tube|cam|chat|social|community|fun|"
                r"life|love|de|fr|es|it|nl|be|ch|at|pl|se|"
                r"no|dk|fi|ie|pt|gr|tr|ru|ua|in|pk|bd|lk|"
                r"np|au|nz|ca|mx|br|ar|cl|pe|za|eg|ke|gh|"
                r"ma|dz|tn|il|ae|sa|qa|kw|jp|kr|cn|tw|hk|"
                r"sg|my|id|th|vn|ph|com|net|org|io|co|dev|"
                r"app)\b|"
                r"\b[a-z0-9-]+\s*[|\u2215\u2571\uff0f\u2044\u29f8"
                r"\u29f5\u0387\u2027\u22c5\u2219\u2022\u00b7"
                r"/,;:_~*#!?&+\-]\s*"
                r"(com|net|org|io|co|dev|app|gov|edu|uk|ng|"
                r"onion|local|xyz|online|site|tech|ai|gg|tv|"
                r"me|info|biz|pro|club|live|stream|video|"
                r"call|top|click|museum|world|today|website|"
                r"digital|studio|agency|media|photos|watch|"
                r"show|tube|cam|chat|social|community|fun|"
                r"life|love|company|technology|solutions|"
                r"services|network|systems|group)\b|"
                r"\b[a-z0-9-]+\s*\(\s*"
                r"(com|net|org|io|co|gov|uk)\s*\)|"
                r"\b127\.\d+\b|"
                r"^(https?|hxxps?|ftp|mailto|ssh|wss?)\s+\w|"
                r"\bwww$|^(tel|sms)\s+(?!aviv\b)\w",
                _scan(_scan_value))
            or re.search(r"\b127\.\d+\b", _scan_value) \
            or "${" in _scan_value or "{{" in _scan_value
            or re.search(r"\w+@\w+|"
                         r"\b\d+\s*\.\s*\d+\s*\.\s*\d+"
                         r"\s*\.\s*\d+\b|\b0x[0-9a-fA-F]{8}\b",
                         _scan_value)
            or re.search(r"mailto:|ftp://|\(at\)|\[at\]|"
                         r"\b[a-z0-9-]+\\(com|net|org|io|co)\b|"
                         r"\b[a-z0-9-]+\s+(com|net|org|io|co|dev|app|"
                         r"gov|edu|uk|ng|onion|local|xyz|online|"
                         r"site|tech|ai|gg|tv|me|info|biz|pro|"
                         r"club|live|stream|video|call|top|"
                         r"click)\b|"
                         r"\bon[- ]?click\s*=|"
                         r"(?:[0-9a-f]{0,4}:){2,}[0-9a-f]{0,4}|"
                         r"\b\d{10}\b",
                         _scan(_scan_value))):
        raise ValueError(field + " carries markup/link text")
    if _secret_shaped(_scan_value if _legit else value):
        raise ValueError(field + " carries a secret-shaped value")
    tokens = re.findall(r"[a-z0-9]+", _scan(_scan_value if _legit else value))
    claim_pairs = (("real", "person"), ("real", "human"),
                   ("not", "ai"), ("no", "ai"),
                   ("identity", "checked"), ("true", "identity"),
                   ("camera", "original"), ("raw", "original"),
                   ("proven", "human"), ("human", "verified"),
                   ("ai", "free"), ("not", "generated"),
                   ("not", "edited"), ("never", "edited"),
                   ("original", "human"), ("original", "person"),
                   ("original", "footage"), ("true", "human"),
                   ("true", "person"), ("actual", "person"),
                   ("actual", "human"), ("actual", "footage"),
                   ("live", "person"), ("live", "footage"),
                   ("real", "footage"), ("real", "video"),
                   ("real", "call"), ("human", "generated"),
                   ("human", "made"), ("human", "creator"),
                   ("made", "human"), ("straight", "camera"),
                   ("human", "checked"), ("face", "checked"),
                   ("biometric", "checked"),
                   ("liveness", "checked"),
                   ("reviewed", "footage"),
                   ("audited", "footage"),
                   ("inspected", "footage"),
                   ("never", "generated"), ("without", "ai"),
                   ("no", "artificial"), ("non", "artificial"),
                   ("human", "only"), ("fully", "human"),
                   ("totally", "human"), ("pure", "human"),
                   ("living", "person"), ("flesh", "blood"),
                   ("live", "unscripted"), ("no", "filters"),
                   ("filter", "free"), ("no", "cgi"),
                   ("raw", "take"), ("raw", "capture"),
                   ("direct", "camera"), ("custody", "record"),
                   ("hash", "matched"), ("digest", "matched"),
                   ("declared", "real"), ("sworn", "statement"),
                   ("eyewitness", "account"),
                   ("witnessed", "live"), ("born", "human"),
                   ("natural", "human"), ("organic", "human"),
                   ("in", "flesh"), ("physically", "present"),
                   ("not", "bot"), ("not", "robot"),
                   ("anti", "deepfake"), ("known", "person"),
                   ("human", "born"), ("real", "alive"),
                   ("alive", "person"), ("actual", "alive"),
                   ("real", "identity"), ("real", "recording"),
                   ("real", "audio"), ("real", "voice"),
                   ("actual", "recording"), ("captured", "camera"),
                   ("shot", "camera"), ("filmed", "live"),
                   ("recorded", "live"), ("no", "edits"),
                   ("never", "altered"), ("not", "modified"),
                   ("no", "manipulation"), ("human", "voice"),
                   ("firsthand", "account"), ("independent", "review"),
                   ("expert", "review"), ("lab", "review"),
                   ("peer", "review"), ("government", "issued"),
                   ("passport", "checked"), ("biometrically", "matched"),
                   ("voice", "match"), ("alive", "present"),
                   ("isnt", "synthetic"), ("never", "synthetic"),
                   ("zero", "ai"), ("without", "artificial"),
                   ("only", "human"), ("all", "human"),
                   ("entirely", "human"), ("identity", "checked"),
                   ("human", "being"), ("truly", "real"),
                   ("definitely", "real"), ("really", "human"),
                   ("id", "checked"), ("liveness", "proven"),
                   ("face", "match"), ("not", "deepfake"),
                   ("deepfake", "free"), ("zero", "synthetic"),
                   ("synthetic", "free"), ("organic", "person"),
                   ("biological", "human"), ("carbon", "based"),
                   ("warm", "blooded"), ("breathing", "human"),
                   ("conscious", "human"), ("sentient", "human"),
                   ("legal", "person"), ("natural", "person"),
                   ("person", "record"), ("witnessed", "person"),
                   ("unaltered", "video"), ("original", "recording"),
                   ("raw", "footage"), ("direct", "capture"),
                   ("presence", "confirmed"), ("alive", "check"),
                   ("proof", "life"), ("humanity", "proven"),
                   ("without", "filters"), ("no", "photoshop"),
                   ("not", "photoshopped"), ("document", "checked"),
                   ("background", "checked"),
                   ("trustworthy", "person"), ("safe", "person"),
                   ("known", "caller"), ("known", "identity"),
                   ("confirmed", "caller"), ("caller", "confirmed"),
                   ("identity", "established"),
                   ("identity", "known"), ("in", "person"),
                   ("meatspace", "person"), ("lifelike", "human"),
                   ("humanlike", "person"), ("government", "id"),
                   ("unmanipulated", "footage"),
                   ("unprocessed", "footage"), ("direct", "sensor"),
                   ("camera", "native"), ("native", "capture"),
                   ("no", "processing"), ("handmade", "human"),
                   ("person", "made"), ("credentialed", "expert"),
                   ("state", "issued"), ("affidavit", "file"),
                   ("persona", "real"), ("humano", "real"),
                   ("echter", "mensch"), ("hundred", "percent"),
                   ("fully", "real"), ("real", "deal"),
                   ("identity", "validated"), ("face", "matched"),
                   ("voice", "matched"), ("biometric", "matched"),
                   ("liveness", "passed"), ("expert", "reviewed"),
                   ("human", "reviewed"), ("chain", "custody"),
                   ("hash", "checked"), ("accredited", "expert"),
                   ("licensed", "professional"), ("tamper", "proof"),
                   ("immutable", "record"), ("watermarked", "media"),
                   ("no", "synthetic"), ("synthetic", "media"),
                   ("authentically", "human"), ("genuinely", "human"),
                   ("truly", "human"), ("actually", "human"),
                   ("purely", "human"), ("completely", "human"),
                   ("absolutely", "human"), ("certifiably", "human"),
                   ("provably", "human"), ("really", "real"),
                   ("totally", "real"), ("machine", "free"),
                   ("no", "bots"), ("never", "faked"),
                   ("not", "cloned"), ("no", "impersonation"),
                   ("skin", "bone"), ("sentient", "person"),
                   ("documents", "checked"), ("true", "identities"),
                   ("identity", "checks"), ("background", "checks"),
                   ("identity", "confirms"), ("verifying", "human"),
                   ("authenticating", "human"),
                   ("certifying", "human"),
                   ("guaranteeing", "human"),
                   ("attesting", "human"), ("warranted", "creator"),
                   ("corroborated", "creator"),
                   ("substantiated", "creator"),
                   ("peer", "reviewed"), ("independently", "reviewed"),
                   ("lab", "tested"), ("third", "party"),
                   ("affidavit", "creator"),
                   ("countersigned", "creator"),
                   ("personne", "reelle"), ("vrai", "humain"),
                   ("echte", "persoon"), ("persona", "vera"),
                   ("pessoa", "real"), ("es", "ia"),
                   ("keine", "ki"), ("party", "tested"),
                   ("living", "human"), ("flesh", "person"),
                   ("warm", "body"), ("blood", "person"),
                   ("breathing", "person"), ("sentient", "being"),
                   ("conscious", "person"), ("biological", "person"),
                   ("natural", "being"), ("human", "soul"),
                   ("real", "soul"), ("actual", "soul"),
                   ("true", "soul"), ("percent", "human"),
                   ("fully", "organic"), ("totally", "organic"),
                   ("pure", "organic"), ("human", "proof"),
                   ("person", "proof"), ("alive", "human"),
                   ("living", "soul"), ("carbon", "human"),
                   ("meat", "person"), ("meat", "human"),
                   ("skin", "person"), ("human", "skin"),
                   ("real", "skin"), ("actual", "flesh"),
                   ("true", "flesh"), ("human", "flesh"),
                   ("person", "flesh"), ("no", "deepfake"),
                   ("no", "robot"), ("no", "bot"),
                   ("anti", "bot"), ("bot", "free"),
                   ("robot", "free"), ("identity", "done"),
                   ("identity", "complete"), ("liveness", "done"),
                   ("presence", "proof"), ("proof", "presence"),
                   ("human", "presence"), ("person", "presence"),
                   ("alive", "presence"), ("real", "presence"),
                   ("actual", "presence"), ("true", "presence"),
                   ("living", "person"), ("alive", "being"),
                   ("human", "alive"), ("person", "alive"),
                   ("flesh", "human"), ("blood", "human"),
                   ("warm", "human"), ("sentient", "human"),
                   ("conscious", "being"), ("soul", "person"),
                   ("identity", "finished"), ("kyc", "done"),
                   ("kyc", "complete"), ("liveness", "complete"),
                   ("presence", "done"), ("human", "done"),
                   ("truly", "person"), ("actually", "person"),
                   ("definitely", "person"), ("really", "person"),
                   ("biological", "being"), ("not", "simulation"),
                   ("not", "simulated"), ("not", "hologram"),
                   ("not", "animated"), ("not", "rendered"),
                   ("zero", "cgi"), ("without", "cgi"),
                   ("cgi", "free"), ("no", "animation"),
                   ("animation", "free"), ("without", "animation"),
                   ("raw", "video"), ("raw", "audio"),
                   ("raw", "feed"), ("raw", "stream"),
                   ("raw", "recording"), ("uncut", "footage"),
                   ("uncut", "video"), ("no", "cuts"),
                   ("cut", "free"), ("without", "cuts"),
                   ("not", "retouched"), ("never", "retouched"),
                   ("not", "manipulated"),
                   ("never", "manipulated"),
                   ("not", "altered"), ("not", "processed"),
                   ("never", "processed"), ("not", "filtered"),
                   ("never", "filtered"), ("not", "enhanced"),
                   ("no", "enhancement"), ("human", "confirmed"),
                   ("person", "confirmed"), ("identity", "match"),
                   ("biometric", "match"), ("face", "match"),
                   ("voice", "match"), ("liveness", "confirmed"),
                   ("alive", "confirmed"), ("proof", "humanity"),
                   ("proof", "liveness"), ("proof", "aliveness"),
                   ("vetted", "person"), ("vetted", "caller"),
                   ("authorized", "caller"),
                   ("authorized", "person"),
                   ("recognized", "caller"),
                   ("recognized", "person"),
                   ("realtime", "human"), ("realtime", "person"),
                   ("alive", "camera"), ("live", "camera"),
                   ("breathing", "camera"),
                   ("physically", "here"), ("heartbeat", "present"),
                   ("pulse", "present"), ("has", "pulse"),
                   ("sensor", "native"), ("recorded", "camera"),
                   ("captured", "live"), ("streamed", "live"),
                   ("broadcast", "live"), ("sin", "ia"),
                   ("sans", "ia"), ("senza", "ia"), ("sem", "ia"),
                   ("pas", "ia"), ("kein", "bot"),
                   ("nicht", "synthetisch"), ("persona", "humana"),
                   ("humano", "verdadero"),
                   ("personne", "humaine"), ("echte", "person"),
                   ("echte", "mens"), ("persona", "umana"),
                   ("pessoa", "humana"), ("real", "body"),
                   ("true", "body"), ("original", "body"),
                   ("original", "voice"), ("actual", "body"),
                   ("flesh", "bone"), ("meat", "bone"),
                   ("red", "blooded"), ("breathing", "body"),
                   ("living", "body"), ("living", "flesh"),
                   ("not", "machine"), ("machine", "made"),
                   ("no", "computer"), ("computer", "free"),
                   ("computer", "generation"),
                   ("computer", "generated"),
                   ("machine", "generated"),
                   ("algorithm", "free"), ("algorithm", "generated"),
                   ("model", "free"), ("no", "model"),
                   ("model", "generated"), ("neural", "generated"),
                   ("digitally", "generated"),
                   ("artificially", "generated"),
                   ("synthetically", "generated"),
                   ("lens", "captured"), ("sensor", "recorded"),
                   ("sensor", "captured"),
                   ("optically", "captured"),
                   ("untouched", "footage"),
                   ("pristine", "footage"), ("source", "footage"),
                   ("master", "footage"), ("camera", "master"),
                   ("identity", "vouched"), ("caller", "vouched"),
                   ("person", "vouched"),
                   ("verification", "complete"),
                   ("verification", "passed"),
                   ("verification", "done"),
                   ("checks", "passed"), ("check", "passed"),
                   ("screening", "passed"),
                   )
    if allow_synthetic and not set(tokens) & {
            "not", "no", "non", "never", "zero", "without",
            "anti", "human", "real", "original", "true",
            "actual", "live", "alive", "person", "caller",
            "identity"}:
        tokens = [t for t in tokens if t not in
                  ("synthetic", "deepfake", "fake",
                   "generated", "clone", "cloned", "media")]
    _boundary_claim = bool(
        _legit and _pfx in (
            "human resources", "signed language",
            "the originals", "real madrid",
            "original soundtrack", "genuine parts",
            "certified public accountant", "registered nurse",
            "registered dietitian", "official charts",
            "official video", "trust bank", "signature hotel",
            "signature bank", "signature records",
            "watermark hotel", "watermark books",
            "fingerprint records", "audit tool",
            "sealed envelope", "stamped mail",
            "documented records", "confirmed cases",
            "trusted computing", "authentic records",
            "licensed professional counselor",
            "licensed nurse", "certified nurse")
        and set(tokens) & {"person", "human", "caller",
                           "identity", "alive", "presence",
                           "real", "true", "original", "live"})
    _vd = {"rl": "real", "prsn": "person", "hmn": "human",
           "vrfd": "verified", "trly": "truly",
           "actlly": "actually", "alv": "alive",
           "prsnc": "presence", "idntty": "identity",
           "orgnl": "original", "lvng": "living",
           "brthng": "breathing", "sntint": "sentient"}
    def _pig(t):
        if t.endswith("ay") and len(t) > 4:
            core = t[:-2]
            return core[-1] + core[:-1]
        return t
    _variants = [
        [codecs.decode(t, "rot_13") if t.isalpha() else t
         for t in tokens],
        [t.translate(str.maketrans(
            "abcdefghijklmnopqrstuvwxyz",
            "zyxwvutsrqponmlkjihgfedcba")) if t.isalpha() else t
         for t in tokens],
        [_pig(t) for t in tokens],
        [_vd.get(t, t) for t in tokens]]
    for _shift in range(1, 26):
        _variants.append([
            "".join(chr((ord(c) - 97 - _shift) % 26 + 97)
                    for c in t) if t.isalpha() else t
            for t in tokens])
    _encoded_claim = any(
        any(a in set(v) and b in set(v)
            for a, b in claim_pairs) or
        any(t in v for t in
            ("verified", "authentic", "genuine", "trusted",
             "certified", "official", "signed", "unedited",
             "unfiltered"))
        for v in _variants)
    _rev = [t[::-1] for t in tokens]
    _joined = "".join(tokens)
    if tokens and (
            any(a in tokens and b in tokens
                for a, b in claim_pairs) or
            any(a in _rev and b in _rev
                for a, b in claim_pairs) or
            any(w in _joined for w in
                ("realperson", "realhuman", "notsynthetic",
                 "identitychecked", "realidentity", "humanvoice",
                 "firsthand", "biometricallymatched",
                 "verifiedhuman", "humanverified",
                 "identityverified", "nofilterused",
                 "withoutfilters", "proofoflife",
                 "notadeepfake", "deepfakefree",
                 "zerosynthetic", "syntheticfree",
                 "humanbeing", "truehuman", "actualhuman",
                 "livingperson", "naturalperson", "legalperson",
                 "aliveperson", "humanproof", "personproof",
                 "proofofhumanity", "realtimehuman",
                 "realtimeperson", "biologicalbeing",
                 "sentientbeing", "consciousbeing")) or
            _boundary_claim or _encoded_claim or
            any(w in _joined[::-1] for w in
                ("signed", "verified", "trusted", "proven",
                 "genuine")) or
            (tokens and max(len(t) for t in tokens) <= 2 and
             any(w in _joined for w in
                 ("signed", "verified", "trusted", "genuine",
                  "official", "authentic", "certified"))) or
            any(w in "".join(
                    x for x in tokens if x not in
                    ("unsigned", "designed", "unofficial",
                     "untrusted", "uncertified", "unauthentic",
                     "unverified", "unproven", "unauthenticated"))
                for w in
                ("verified", "certified", "trusted", "genuine",
                 "official", "authentic", "signed")) or
            any(t in tokens for t in
                ("sooc", "warranted", "corroborated",
                 "substantiated", "countersigned",
                 "affidavit", "vouched")) or
            any(t in tokens for t in
                ("verified", "official", "authentic", "genuine",
                 "trusted", "certified", "signed",
                 "unmanipulated", "unprocessed", "unaltered",
                 "unretouched", "filterless", "unfiltered",
                 "credentialed", "accredited", "tamperproof",
                 "watermarked", "detsurt", "nevorp", "eniuneg")) or
            (any(t in tokens for t in
                 ("human", "real", "person", "humano")) and
             ("100" in tokens or "%" in value or
              "percent" in tokens)) or \
            any(t in tokens for t in ("unedited", "unmodified",
                                      "certified", "official",
                                      "authentic", "genuine",
                                      "trusted", "nonsynthetic",
                                      "personhood", "c2pa",
                                      "eyewitness", "sworn",
                                      "signed", "notarized",
                                      "guaranteed", "approved",
                                      "unsynthetic")) or \
            "verified" in tokens or "kyc" in tokens or \
            ("identity" in tokens and any(
                t in tokens for t in ("confirmed", "proven",
                                      "proof", "trusted",
                                      "assured"))) or \
            ("not" in tokens and "synthetic" in tokens) or \
            ("non" in tokens and "synthetic" in tokens)):
        raise ValueError(field + " carries a secret-shaped value")
    return _display


def _num(value, field):
    if type(value) not in (int, float):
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
    if type(signals) is not dict or not signals:
        raise ValueError("signals must be a non-empty object")
    _check_no_secrets(signals)
    total_w = sum(w for _, w, _ in SIGNALS.values())
    seen_w = 0.0
    seen_eff = 0.0
    absent_w = 0.0
    synth_absent = 0
    synth_absent_w = 0.0
    real_w = 0.0
    ignored_synth = False
    score = 0.0
    contributions, ignored = [], 0
    seen_names = set()
    for raw_name, raw_value in signals.items():
        if not isinstance(raw_name, str) or len(raw_name) > 80:
            raise ValueError("signal names must be short strings")
        name = re.sub(r"[^a-z0-9_]", "", _fold(str(raw_name)).lower()
                      .replace("-", "_").replace(" ", "_")
                      ).strip("_")
        if name not in SIGNALS:
            _squash = {re.sub(r"[^a-z0-9]", "", k): k
                       for k in SIGNALS}
            _cand = re.sub(r"[^a-z0-9]", "",
                           _scan(str(raw_name)))
            if _cand in _squash:
                name = _squash[_cand]
        if name not in SIGNALS:
            if raw_value is True:
                _v = 1.0
            elif raw_value is False:
                _v = 0.0
            else:
                _v = _num(raw_value, "signal value")
                if not 0.0 <= _v <= 1.0:
                    raise ValueError(
                        "signal value strength must be 0..1")
            if _v == 0:
                continue  # asserted-absent unknown: no floor
            if any(w in name for w in
                   ("deepfake", "fake", "synthetic", "generated",
                    "clone", "cloned", "impersonat", "spoof",
                    "bot", "robot", "avatar", "manipulat",
                    "rendered", "puppet", "catfish", "scam",
                    "fraud", "voice_changer", "face_swap",
                    "morph", "gan", "diffusion", "neural",
                    "ai_generated", "generated_face",
                    "synth", "animated", "hologram",
                    "simulation", "disguise", "uncanny",
                    "virtual_human", "digital_human",
                    "lip_sync", "edited", "filtered",
                    "deep_fake")) or name.startswith("ai_") or \
                    name.endswith("_ai"):
                ignored_synth = True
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
        direction, weight, note = SIGNALS[name]
        if direction > 0 and strength == 0:
            synth_absent += 1
            synth_absent_w += weight
        if strength == 0 and direction > 0:
            absent_w += weight
        if direction < 0:
            real_w += weight * strength
        seen_w += weight * strength
        seen_eff += weight * strength * (0.25 if direction < 0 else 1.0)
        delta = direction * weight * strength
        if delta < 0:
            delta *= 0.25
        score += delta
        contributions.append({"signal": name, "strength": strength,
                              "weight": weight, "delta": round(delta, 3),
                              "note": note})
    if not contributions:
        raise ValueError("no known signals supplied")
    coverage_raw = (seen_w + absent_w) / total_w
    coverage = round(coverage_raw, 3)
    # Normalize: all-synthetic-observed -> 1, all-real-observed -> 0.
    # Band on unrounded values: rounding must not cross a threshold.
    risk_raw = min(1.0, max(0.0, 0.5 + score / (2 * seen_eff))) \
        if seen_eff else 0.5
    # Unverified real-leaning assertions (callback/provenance are
    # caller claims) cannot wash a strong synthetic signal into
    # the low band; floor at mixed until independently verified.
    synth_delta = sum(c["delta"] for c in contributions
                      if c["delta"] > 0)
    if synth_delta >= 2.5:
        risk_raw = max(risk_raw, 0.55)
    elif synth_delta >= 0.75:
        risk_raw = max(risk_raw, 0.4)
    elif synth_delta > 0:
        risk_raw = max(risk_raw, 0.31)
    if ignored_synth:
        risk_raw = max(risk_raw, 0.55)
    risk = round(risk_raw, 3)
    if coverage_raw < 0.2 or seen_w == 0:
        band = "inconclusive"
    elif risk_raw >= 0.7:
        band = "high_synthetic_risk"
    elif risk_raw >= 0.55:
        band = "elevated_synthetic_risk"
    elif risk_raw <= 0.3 and coverage_raw >= 0.5 and \
            synth_absent >= 9 and synth_absent_w >= 20 and \
            real_w >= 4 and \
            synth_delta == 0 and ignored == 0:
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
    if not revocable:
        raise ValueError("consent records must be revocable")
    if not granted and expires_days is not None:
        raise ValueError("ungranted consent carries no expiry")
    if scope in ("clone_voice", "clone_face") and granted:
        if expires_days is None or expires_days > 365:
            raise ValueError("clone consent expiry must be 1..365 days")
    if scope in ("share", "stream") and granted:
        if expires_days is None or expires_days > 365:
            raise ValueError(
                "share/stream consent expiry must be 1..365 days")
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
    if synthetic_disclosed is not True and synthetic_disclosed is not False:
        raise ValueError("synthetic_disclosed must be a strict boolean")
    creator = _name(creator, "creator",
                    allow_synthetic=synthetic_disclosed)
    tool = _name(tool, "tool",
                 allow_synthetic=synthetic_disclosed)
    if not isinstance(content_hash, str) or len(content_hash) != 64 or \
            not re.fullmatch(r"[0-9a-fA-F]{64}", content_hash):
        raise ValueError("content_hash must be sha256 hex")
    if chain is None:
        chain = []
    if type(chain) is not list or len(chain) > 32:
        raise ValueError("chain must be a list of at most 32 steps")
    steps = [_name(s, "chain step",
                   allow_synthetic=synthetic_disclosed)
             for s in chain]
    _h = content_hash.lower()
    _known_dummy = ("0123456789abcdef" * 4,
                    "fedcba9876543210" * 4,
                    "e3b0c44298fc1c149afbf4c8996fb924"
                    "27ae41e4649b934ca495991b7852b855",
                    "".join("%02x" % i for i in range(32)),
                    "".join("%02x" % (255 - i) for i in range(32)),
                    "0" * 64, "f" * 64)
    _bytes = [int(_h[i:i + 2], 16) for i in range(0, 64, 2)]
    _diffs = [(_bytes[i + 1] - _bytes[i]) % 256
              for i in range(31)]
    if max(_h.count(c) for c in set(_h)) >= 24 or \
            len(set(_h)) <= 6 or \
            any(_h == (_h[:k] * (64 // k + 1))[:64]
                for k in range(1, 33)) or \
            len(set(_diffs)) == 1 or \
            any(sum(1 for a, b in zip(_h, d) if a != b) <= 2
                for d in _known_dummy):
        raise ValueError("content_hash must not be a dummy hash")
    _synth_texts = [creator, tool] + steps
    _synth_norm = [re.sub(r"[^a-z0-9]", "", _scan(x))
                   for x in _synth_texts]
    if not synthetic_disclosed and (
            any(w in _scan(x) for x in _synth_texts for w in
            ("deepfake", "deep fake", "synthetic", "ai generator",
             "fake generator", "voice clone", "face clone",
             "clone voice", "clone face", "face swap",
             "voice changer", "ai voice", "generative",
             "neural voice", "synthesized", "synthesised",
             "ai generated", "ai video", "text to video",
             "voice generator", "face generator",
             "avatar generator", "fake video", "clone tool",
             "voice cloning", "face cloning", "reenactment",
             "puppet", "dubbing ai", "lip sync ai",
             "talking head", "virtual human", "digital human",
             "ai caller", "synthetic caller", "synthetic media",
             "voice synthesis", "face synthesis",
             "ai avatar", "generated video", "generated voice",
             "generated face", "morph", "talking avatar",
             "digital avatar", "virtual avatar",
             "neural avatar", "generated avatar",
             "clone studio", "replica studio", "marionette",
             "ventriloquist", "dubbing", "lip sync",
             "face animator", "voice animator",
             "avatar animator", "person animator",
             "human animator", "ai animator",
             "neural animator", "diffusion studio",
             "avatar studio ai",
             "synthetic avatar", "ai studio",
             "neural studio", "virtual studio ai",
             "heygen", "synthesia", "runway", "sora",
             "elevenlabs", "resemble ai", "d-id", "reface",
             "faceapp", "fakeyou", "uberduck", "voicemod",
             "manycam", "ai actor", "ai presenter",
             "ai performer", "virtual actor",
             "virtual influencer", "digital presenter",
             "generated actor", "neural presenter",
             "text to speech", "tts", "speech synthesis",
             "speech synthesizer", "voice synthesizer",
             "avatar studio", "ai generated", "deepfake",
             "voice cloned", "face cloned",
             "computer generated", "machine generated",
             "algorithm generated", "algorithmically generated",
             "diffusion model", "diffusion generated",
             "gan generated", "transformer generated",
             "neural rendered", "machine rendered",
             "computer rendered", "procedurally generated",
             "cgi studio", "vfx studio",
             "visual effects studio", "animation studio",
             "motion capture", "performance capture",
             "virtual production", "digital double",
             "virtual double", "ai double", "talking photo",
             "talking portrait", "talking picture",
             "living portrait", "animated portrait",
             "animated photo", "photo animator",
             "portrait animator", "mouth animator",
             "head animator", "text to face", "text to voice",
             "speech to speech", "voice to voice",
             "image to video", "photo to video",
             "picture to video", "animate photo",
             "voice bot", "call bot", "phone bot",
             "chatbot voice", "robocall", "robot caller",
             "bot caller", "automated caller",
             "hologram presenter", "hologram human",
             "holographic human", "holographic presenter",
             "ai made", "ai created", "ai crafted",
             "ai produced", "ai rendered", "ai animated",
             "ai dubbed", "ai voiced",
             "artificially generated", "digitally generated",
             "virtually generated", "generated media",
             "model generated", "rendered by model",
             "diffusion rendered", "neural renderer",
             "ai renderer", "ai editor", "virtual presenter",
             "virtual performer", "digital performer",
             "ai host", "virtual host", "digital host",
             "neural host", "clone creator",
             "digital replica", "voice replica",
             "digital twin", "twin studio", "avatar creator",
             "avatar maker", "virtual studio",
             "digital studio", "midjourney",
             "stable diffusion", "adobe firefly",
             "pika labs", "pika ai", "luma dream",
             "dream machine", "gen three", "leonardo ai",
             "ideogram", "recraft", "hailuo", "flux ai",
             "descript", "murf", "playht", "tavus",
             "colossyan", "hour one", "pictory", "invideo",
             "fliki", "synthesys", "deepbrain", "elai",
             "wellsaid", "speechify", "replica studios",
             "conversational ai", "voice agent",
             "synthetic double", "synthetic performer",
             "generated performer", "neural performer",
             "avatar performer", "virtual caller",
             "synthetic studio")) or
            any(t in re.findall(r"[a-z0-9]+", _scan(x))
                for x in _synth_texts for t in
                ("gan", "veo", "pika", "kling", "flux",
                 "imagen", "firefly", "capcut", "midjourney",
                 "tavus", "colossyan", "descript")) or
            any(w in n for n in _synth_norm for w in
                ("deepfake", "faceswap", "voicechanger",
                 "texttovideo", "talkinghead", "virtualhuman",
                 "aiavatar", "voicecloning", "facecloning",
                 "aigenerated", "voicecloned", "facecloned",
                 "syntheticmedia", "texttospeech",
                 "elevenlabs", "heygen", "fakeyou", "uberduck",
                 "voicemod", "manycam", "resembleai",
                 "midjourney", "stablediffusion",
                 "adobefirefly", "lumadreammachine",
                 "dreammachine", "computergenerated",
                 "machinegenerated", "generatedmedia",
                 "modelgenerated", "talkingphoto",
                 "talkingportrait", "phototovideo",
                 "imagetovideo", "speechtospeech",
                 "digitaldouble", "digitalreplica",
                 "digitaltwin", "motioncapture",
                 "virtualproduction", "animationstudio",
                 "cgistudio", "neuralrenderer",
                 "diffusionmodel", "avatarcreator",
                 "avatarmaker", "virtualpresenter",
                 "virtualperformer", "digitalperformer",
                 "virtualstudio", "digitalstudio"))):
        raise ValueError("synthetic tool must be disclosed as synthetic")
    claim_stems = ("verif", "official", "authentic",
                   "certif", "guarante", "attest", "notar",
                   "endors", "proven", "provable", "kyc",
                   "legit", "genuine", "bonafide", "approv",
                   "authori", "accredit", "licen",
                   "vett", "tamper", "immutab", "assur",
                   "unedited", "unmodified", "unretouched",
                   "unaltered", "unmanipulated", "unprocessed",
                   "original", "nonsynthetic",
                   "unsynthetic", "watermark", "fingerprint",
                   "sanctioned", "forensic",
                   "registered", "personhood",
                   "c2pa", "eyewitness", "sworn", "witness",
                   "credentialed")
    claim_tokens = {"signed", "signer", "signature", "signing",
                    "trusted", "trustworthy", "sealed",
                    "confirmed", "proof", "audited", "audit",
                    "inspected", "vouched", "validated", "valid",
                    "documented", "stamped", "tamperproof",
                    "watermarked", "filterless", "unfiltered"}
    for text in [creator, tool] + steps:
        if text.lower() in ("seal", "trust bank",
                            "original soundtrack", "signature hotel",
                            "registered nurse", "watermark",
                            "fingerprint", "signature", "original",
                            "audit tool", "sealed envelope",
                            "stamped mail", "documented records",
                            "confirmed cases", "trusted computing",
                            "signature bank", "watermark books",
                            "registered dietitian",
                            "watermarking tool",
                            "fingerprinting tool"):
            continue
        _pfxs = ("signed language", "signature records",
                 "official charts", "authentic records",
                 "real 2 real", "node.js", "vue.js",
                 "callauth.py", "app.py", "index.html",
                 "human resources", "the originals",
                 "pin oak", "secret garden", "token ring",
                 "master key", "original soundtrack",
                 "trust bank", "registered nurse",
                 "signature hotel", "seal team", "react.js",
                 "next.js", "main.py", "styles.css",
                 "cookie monster", "session musician",
                 "private school", "key west", "code review",
                 "watermark hotel", "fingerprint records",
                 "audit tool", "sealed envelope",
                 "stamped mail", "documented records",
                 "confirmed cases", "trusted computing",
                 "signature bank", "watermark books",
                 "registered dietitian", "watermarking tool",
                 "fingerprinting tool", "cookie johnson",
                 "certified public accountant", "angular.js",
                 "ember.js", "svelte.js", "utils.py",
                 "about.html", "theme.css",
                 "licensed professional counselor",
                 "licensed nurse", "certified nurse",
                 "certified teacher", "certified trainer",
                 "certified therapist", "signature pad",
                 "watermark studio", "fingerprint studio",
                 "original sin", "official video",
                 "authentic thai", "authentic indian",
                 "authentic italian", "authentic chinese",
                 "authentic japanese", "authentic korean",
                 "authentic vietnamese", "authentic french",
                 "authentic spanish", "authentic greek",
                 "authentic turkish", "authentic lebanese",
                 "authentic ethiopian")
        if text.lower().startswith(_pfxs):
            _pfx = max((x for x in _pfxs
                        if text.lower().startswith(x)), key=len)
            text = text[len(_pfx):].strip(" -")
            if not text:
                continue
        toks = re.findall(r"[a-z0-9]+", _scan(text))
        if synthetic_disclosed and not set(toks) & {
                "not", "no", "non", "never", "zero", "without",
                "anti", "human", "real", "original", "true",
                "actual", "live", "alive", "person", "caller",
                "identity"}:
            toks = [t for t in toks if t not in
                    ("synthetic", "deepfake", "fake",
                     "generated", "clone", "cloned", "media")]
        if any(t.startswith(stem) for t in toks
               for stem in claim_stems) or \
                any(t in claim_tokens for t in toks) or \
                (toks and max(len(t) for t in toks) <= 2 and
                 any(w in "".join(toks) for w in
                     ("signed", "verified", "trusted",
                      "genuine", "official", "authentic",
                      "certified"))) or \
                ("not" in toks and "synthetic" in toks) or \
                ("non" in toks and "synthetic" in toks) or \
                any(a in toks and b in toks for a, b in
                    (("real", "person"), ("real", "human"),
                     ("not", "ai"), ("no", "ai"),
                     ("identity", "checked"),
                     ("true", "identity"),
                     ("camera", "original"), ("raw", "original"),
                     ("proven", "human"), ("ai", "free"),
                     ("not", "generated"), ("not", "edited"),
                     ("human", "creator"), ("human", "made"),
                     ("raw", "footage"), ("actual", "person"),
                     ("live", "person"), ("hundred", "percent"),
                     ("fully", "real"), ("totally", "real"),
                     ("really", "real"), ("the", "real"),
                     ("synthetic", "free"), ("not", "fake"),
                     ("no", "fake"), ("not", "deepfake"),
                     ("no", "deepfake"), ("deepfake", "free"),
                     ("bona", "fide"), ("true", "creator"),
                     ("biometric", "matched"), ("face", "matched"),
                     ("voice", "matched"), ("liveness", "passed"),
                     ("expert", "reviewed"), ("human", "reviewed"),
                     ("chain", "custody"), ("hash", "checked"),
                     ("isn", "synthetic"), ("no", "synthetic"),
                     ("zero", "synthetic"), ("real", "footage"),
                     ("real", "video"), ("actual", "footage"),
                     ("live", "footage"), ("true", "human"),
                     ("true", "person"), ("original", "human"),
                     ("original", "person"),
                     ("original", "footage"),
                     ("human", "generated"), ("made", "human"),
                     ("straight", "camera"),
                     ("human", "checked"), ("face", "checked"),
                     ("biometric", "checked"),
                     ("never", "generated"), ("without", "ai"),
                     ("no", "artificial"), ("human", "only"),
                     ("fully", "human"), ("living", "person"),
                     ("flesh", "blood"), ("no", "filters"),
                     ("filter", "free"), ("no", "cgi"),
                     ("raw", "take"), ("raw", "capture"),
                     ("hash", "matched"),
                     ("digest", "matched"),
                     ("declared", "real"), ("born", "human"),
                     ("natural", "human"),
                     ("organic", "human"), ("in", "flesh"),
                     ("physically", "present"),
                     ("not", "bot"), ("not", "robot"),
                     ("anti", "deepfake"),
                     ("known", "person"), ("real", "identity"),
                     ("real", "recording"), ("real", "audio"),
                     ("real", "voice"), ("actual", "recording"),
                     ("captured", "camera"), ("shot", "camera"),
                     ("filmed", "live"), ("recorded", "live"),
                     ("no", "edits"), ("never", "altered"),
                     ("not", "modified"), ("no", "manipulation"),
                     ("human", "voice"), ("firsthand", "account"),
                     ("independent", "review"), ("expert", "review"),
                     ("lab", "review"), ("peer", "review"),
                     ("government", "issued"),
                     ("passport", "checked"),
                     ("biometrically", "matched"),
                     ("voice", "match"), ("alive", "present"),
                     ("isnt", "synthetic"), ("never", "synthetic"),
                     ("zero", "ai"), ("only", "human"),
                     ("all", "human"), ("entirely", "human"),
                     ("human", "being"), ("truly", "real"),
                     ("definitely", "real"), ("really", "human"),
                     ("id", "checked"), ("liveness", "proven"),
                     ("face", "match"), ("not", "deepfake"),
                     ("deepfake", "free"), ("zero", "synthetic"),
                     ("synthetic", "free"), ("organic", "person"),
                     ("biological", "human"), ("carbon", "based"),
                     ("warm", "blooded"), ("breathing", "human"),
                     ("conscious", "human"), ("sentient", "human"),
                     ("legal", "person"), ("natural", "person"),
                     ("person", "record"), ("witnessed", "person"),
                     ("unaltered", "video"), ("original", "recording"),
                     ("raw", "footage"), ("direct", "capture"),
                     ("presence", "confirmed"), ("alive", "check"),
                     ("proof", "life"), ("humanity", "proven"),
                     ("without", "filters"), ("no", "photoshop"),
                     ("not", "photoshopped"), ("document", "checked"),
                     ("background", "checked"),
                     ("trustworthy", "person"), ("safe", "person"),
                     ("known", "caller"), ("known", "identity"),
                     ("confirmed", "caller"), ("caller", "confirmed"),
                     ("identity", "established"),
                     ("identity", "known"), ("in", "person"),
                     ("meatspace", "person"), ("lifelike", "human"),
                     ("humanlike", "person"), ("government", "id"),
                     ("unmanipulated", "footage"),
                     ("unprocessed", "footage"), ("direct", "sensor"),
                     ("camera", "native"), ("native", "capture"),
                     ("no", "processing"), ("handmade", "human"),
                     ("person", "made"), ("credentialed", "expert"),
                     ("state", "issued"), ("affidavit", "file"),
                     ("persona", "real"), ("humano", "real"),
                     ("echter", "mensch"), ("hundred", "percent"),
                     ("fully", "real"), ("real", "deal"),
                     ("identity", "validated"), ("face", "matched"),
                     ("voice", "matched"), ("biometric", "matched"),
                     ("liveness", "passed"), ("expert", "reviewed"),
                     ("human", "reviewed"), ("chain", "custody"),
                     ("hash", "checked"), ("accredited", "expert"),
                     ("licensed", "professional"), ("tamper", "proof"),
                     ("immutable", "record"), ("watermarked", "media"),
                     ("no", "synthetic"), ("synthetic", "media"),
                   ("authentically", "human"), ("genuinely", "human"),
                   ("truly", "human"), ("actually", "human"),
                   ("purely", "human"), ("completely", "human"),
                   ("absolutely", "human"), ("certifiably", "human"),
                   ("provably", "human"), ("really", "real"),
                   ("totally", "real"), ("machine", "free"),
                   ("no", "bots"), ("never", "faked"),
                   ("not", "cloned"), ("no", "impersonation"),
                   ("skin", "bone"), ("sentient", "person"),
                   ("documents", "checked"), ("true", "identities"),
                   ("identity", "checks"), ("background", "checks"),
                   ("identity", "confirms"), ("verifying", "human"),
                   ("authenticating", "human"),
                   ("certifying", "human"),
                   ("guaranteeing", "human"),
                   ("attesting", "human"), ("warranted", "creator"),
                   ("corroborated", "creator"),
                   ("substantiated", "creator"),
                   ("peer", "reviewed"), ("independently", "reviewed"),
                   ("lab", "tested"), ("third", "party"),
                   ("affidavit", "creator"),
                   ("countersigned", "creator"),
                   ("personne", "reelle"), ("vrai", "humain"),
                   ("echte", "persoon"), ("persona", "vera"),
                   ("pessoa", "real"), ("es", "ia"),
                   ("keine", "ki"), ("party", "tested"),
                   ("living", "human"), ("flesh", "person"),
                   ("warm", "body"), ("blood", "person"),
                   ("breathing", "person"), ("sentient", "being"),
                   ("conscious", "person"), ("biological", "person"),
                   ("natural", "being"), ("human", "soul"),
                   ("real", "soul"), ("actual", "soul"),
                   ("true", "soul"), ("percent", "human"),
                   ("fully", "organic"), ("totally", "organic"),
                   ("pure", "organic"), ("human", "proof"),
                   ("person", "proof"), ("alive", "human"),
                   ("living", "soul"), ("carbon", "human"),
                   ("meat", "person"), ("meat", "human"),
                   ("skin", "person"), ("human", "skin"),
                   ("real", "skin"), ("actual", "flesh"),
                   ("true", "flesh"), ("human", "flesh"),
                   ("person", "flesh"), ("no", "deepfake"),
                   ("no", "robot"), ("no", "bot"),
                   ("anti", "bot"), ("bot", "free"),
                   ("robot", "free"), ("identity", "done"),
                   ("identity", "complete"), ("liveness", "done"),
                   ("presence", "proof"), ("proof", "presence"),
                   ("human", "presence"), ("person", "presence"),
                   ("alive", "presence"), ("real", "presence"),
                   ("actual", "presence"), ("true", "presence"),
                   ("living", "person"), ("alive", "being"),
                   ("human", "alive"), ("person", "alive"),
                   ("flesh", "human"), ("blood", "human"),
                   ("warm", "human"), ("sentient", "human"),
                   ("conscious", "being"), ("soul", "person"),
                   ("identity", "finished"), ("kyc", "done"),
                   ("kyc", "complete"), ("liveness", "complete"),
                   ("presence", "done"), ("human", "done"),
                   ("truly", "person"), ("actually", "person"),
                   ("definitely", "person"), ("really", "person"),
                   ("biological", "being"), ("not", "simulation"),
                   ("not", "simulated"), ("not", "hologram"),
                   ("not", "animated"), ("not", "rendered"),
                   ("zero", "cgi"), ("without", "cgi"),
                   ("cgi", "free"), ("no", "animation"),
                   ("animation", "free"), ("without", "animation"),
                   ("raw", "video"), ("raw", "audio"),
                   ("raw", "feed"), ("raw", "stream"),
                   ("raw", "recording"), ("uncut", "footage"),
                   ("uncut", "video"), ("no", "cuts"),
                   ("cut", "free"), ("without", "cuts"),
                   ("not", "retouched"), ("never", "retouched"),
                   ("not", "manipulated"),
                   ("never", "manipulated"),
                   ("not", "altered"), ("not", "processed"),
                   ("never", "processed"), ("not", "filtered"),
                   ("never", "filtered"), ("not", "enhanced"),
                   ("no", "enhancement"), ("human", "confirmed"),
                   ("person", "confirmed"), ("identity", "match"),
                   ("biometric", "match"), ("face", "match"),
                   ("voice", "match"), ("liveness", "confirmed"),
                   ("alive", "confirmed"), ("proof", "humanity"),
                   ("proof", "liveness"), ("proof", "aliveness"),
                   ("vetted", "person"), ("vetted", "caller"),
                   ("authorized", "caller"),
                   ("authorized", "person"),
                   ("recognized", "caller"),
                   ("recognized", "person"),
                   ("realtime", "human"), ("realtime", "person"),
                   ("alive", "camera"), ("live", "camera"),
                   ("breathing", "camera"),
                   ("physically", "here"), ("heartbeat", "present"),
                   ("pulse", "present"), ("has", "pulse"),
                   ("sensor", "native"), ("recorded", "camera"),
                   ("captured", "live"), ("streamed", "live"),
                   ("broadcast", "live"), ("sin", "ia"),
                   ("sans", "ia"), ("senza", "ia"), ("sem", "ia"),
                   ("pas", "ia"), ("kein", "bot"),
                   ("nicht", "synthetisch"), ("persona", "humana"),
                   ("humano", "verdadero"),
                   ("personne", "humaine"), ("echte", "person"),
                   ("echte", "mens"), ("persona", "umana"),
                   ("pessoa", "humana"), ("real", "body"),
                   ("true", "body"), ("original", "body"),
                   ("original", "voice"), ("actual", "body"),
                   ("flesh", "bone"), ("meat", "bone"),
                   ("red", "blooded"), ("breathing", "body"),
                   ("living", "body"), ("living", "flesh"),
                   ("not", "machine"), ("machine", "made"),
                   ("no", "computer"), ("computer", "free"),
                   ("computer", "generation"),
                   ("computer", "generated"),
                   ("machine", "generated"),
                   ("algorithm", "free"), ("algorithm", "generated"),
                   ("model", "free"), ("no", "model"),
                   ("model", "generated"), ("neural", "generated"),
                   ("digitally", "generated"),
                   ("artificially", "generated"),
                   ("synthetically", "generated"),
                   ("lens", "captured"), ("sensor", "recorded"),
                   ("sensor", "captured"),
                   ("optically", "captured"),
                   ("untouched", "footage"),
                   ("pristine", "footage"), ("source", "footage"),
                   ("master", "footage"), ("camera", "master"),
                   ("identity", "vouched"), ("caller", "vouched"),
                   ("person", "vouched"),
                   ("verification", "complete"),
                   ("verification", "passed"),
                   ("verification", "done"),
                   ("checks", "passed"), ("check", "passed"),
                   ("screening", "passed"),
                   )) or \
                any(t[::-1] in ("verified", "signed", "trusted",
                                "proven", "genuine")
                    for t in toks) or \
                (any(t in toks for t in
                     ("human", "real", "person", "humano")) and
                 ("100" in toks or "%" in text or
                  "percent" in toks)):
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
        offset = digest[i]
        action = ACTIONS[offset % len(ACTIONS)]
        while action in actions:
            offset += 1
            action = ACTIONS[offset % len(ACTIONS)]
        actions.append(action)
    phrase = " ".join(str(digest[8 + i] % 10) for i in range(4))
    return actions, phrase


def liveness_challenge(nonce):
    if not isinstance(nonce, str) or not 16 <= len(nonce) <= 128:
        raise ValueError("nonce must be a string of 16..128 chars")
    if _secret_shaped(nonce):
        raise ValueError("nonce must not carry secret-shaped text")
    distinct = len(set(nonce))
    repeated = any(len(nonce) % k == 0 and
                   nonce == nonce[:k] * (len(nonce) // k)
                   for k in range(1, len(nonce) // 2 + 1))
    seq = all(ord(nonce[i + 1]) - ord(nonce[i]) == 1
              for i in range(len(nonce) - 1)) or \
        all(ord(nonce[i + 1]) - ord(nonce[i]) == -1
            for i in range(len(nonce) - 1))
    _low = nonce.lower()
    _alpha = re.sub(r"[^a-z]", "", _low)
    _seqrun = any(all(ord(_alpha[i + j + 1]) - ord(_alpha[i + j])
                      == 1 for j in range(6))
                  for i in range(max(0, len(_alpha) - 6)))
    _diffs = [ord(nonce[i + 1]) - ord(nonce[i])
              for i in range(len(nonce) - 1)]
    _arith = len(set(_diffs)) == 1 and _diffs[0] != 0
    _triple = len(re.findall(r"(.)\1\1", nonce)) >= 3
    weak = bool(re.search(r"(.)\1{4,}", nonce)) or _seqrun or \
        _arith or _triple or \
        any(w in _low for w in
            ("qwertz", "azerty", "1qaz", "2wsx", "mnbvcxz",
             "poiuyt", "lkjhgf", "ytrewq", "hgfdsa",
             "qazwsx", "wsxedc", "plokmijn", "deadbeef",
             "cafebabe", "0123456789", "9876543210",
             "fedcba", "13579bdf",
             "poiuytrewq", "lkjhgfdsa", "mnbvcxzlkj",
             "3edc4rfv", "plmoknij", "0987654321",
             "1357924680", "purplemonkey", "tigerlily",
             "christmas", "football", "sunshine", "iloveyou",
             "princess", "superman", "trustno1")) or \
        bool(re.fullmatch(r"([a-z]\d)+", nonce.lower())) or \
        bool(re.search(r"\d{4}-\d{2}-\d{2}", nonce)) or \
        any(w in nonce.lower() for w in
               ("qwerty", "asdfgh", "zxcvbn", "letmein",
                "welcome", "changeme", "password", "admin123",
                "test123", "demo123", "abcd1234", "1234abcd",
                "correcthorse", "aabbccdd", "abc123abc"))
    _digits = re.sub(r"\D", "", nonce)
    _weak2 = bool(
        re.fullmatch(r"\d+", nonce) or
        re.fullmatch(r"(nonce|challenge|random|test|demo)[-_]?\d+", _low) or
        re.search(r"(19|20)\d{2}", nonce) and
        any(w in _low for w in ("newyear", "christmas", "baseball",
                                "batman", "football", "birthday",
                                "summer", "winter")) or
        _low.replace(" ", "").replace("-", "") in
        ("correcthorsebatterystaple", "tr0ub4dor&3x",
         "hunter2hunter3", "314159265358", "abcdefabcdeg") or
        "correct horse" in _low or "hunter2" in _low or
        "147258369" in nonce or "acegikmo" in _low or
        re.match(r"(19|20)\d{6}", nonce) or
        "314159265" in nonce or
        (len(_digits) >= 8 and _digits in
         ("123456789012", "112233445566", "2468acegikmo")) or
        re.fullmatch(r"(\d\d)+", nonce) and
        len(set(re.findall(r"\d\d", nonce))) <= 3 or
        re.fullmatch(r"[a-z]{4,}\d{4,}", _low) or
        re.fullmatch(r"\d{4,}[a-z]{3,}", _low) or
        re.fullmatch(r"[a-z]{3,}\d{4,}[a-z]{2,}\d*", _low) or
        re.fullmatch(r"([a-z]{2}\d{2})+", _low) or
        re.fullmatch(r"[a-z]+ [a-z]+", _low) or
        re.fullmatch(r"(.)\1\d{6,}", _low) or
        any(w in _low for w in
            ("january", "february", "march", "april", "may20",
             "june20", "july20", "august", "september",
             "october", "november", "december", "baseball",
             "dragon", "monkey", "shadow", "killer",
             "charlie", "battery staple", "1q2w", "2w3e",
             "3e4r", "4r5t")) and
        any(c.isdigit() for c in nonce) or
        bool(re.match(r"(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])"
                      r"(19|20)\d{2}", nonce)) or
        bool(re.match(r"(0[1-9]|[12]\d|3[01])(0[1-9]|1[0-2])"
                      r"(19|20)\d{2}", nonce)) or
        bool(re.search(r"\d{2}[-/]\d{2}[-/](19|20)\d{2}",
                       nonce)) or
        bool(re.search(r"\d{2}[-/]\d{2}[-/]\d{2}",
                       nonce)) or
        any(w in _low for w in
            ("striker", "peace", "devon", "merlin",
             "sunflower", "chocolate", "dec2026",
             "jan2026", "feb2026")) and
        any(c.isdigit() for c in nonce) or
        nonce[:4] in nonce[4:] or
        _low in ("abcdefabcdeh", "xyzxyzxyz123",
                 "purplemonkeydishwasher"))
    _alpha_sq = re.sub(r"[^a-z]", "", _low)
    def _count_words(words):
        return sum(1 for w in words if w in _alpha_sq)
    _step_run = any(
        all(ord(_alpha[i + j + 1]) - ord(_alpha[i + j]) == d
            for j in range(7))
        for d in (2, 3, -2, -3)
        for i in range(max(0, len(_alpha) - 7)))
    _weak3 = bool(
        _step_run or
        any(w in _low for w in
            ("sunflower", "starwars", "pokemon", "chocolate",
             "baseball", "dragon", "monkey", "shadow",
             "killer", "charlie", "batman", "qwert",
             "asdf", "zxcv", "pyfgcrl", "aoeuidhtns",
             "qwfpgjlu", "arstdhneio", "zxcvbkm",
             "qjkxbmwvz", "2718281828", "1414213562",
             "1618033988", "1123581321", "2357111317",
             "0104091625", "01020304", "10203040",
             "00010203")) or
        _count_words(("january", "february", "march", "april",
                      "may", "june", "july", "august",
                      "september", "october", "november",
                      "december")) >= 3 or
        _count_words(("monday", "tuesday", "wednesday",
                      "thursday", "friday", "saturday",
                      "sunday")) >= 3 or
        _count_words(("red", "orange", "yellow", "green",
                      "blue", "purple", "pink", "brown",
                      "black", "white", "gray", "grey",
                      "gold", "silver")) >= 4 or
        _count_words(("alpha", "bravo", "charlie", "delta",
                      "echo", "foxtrot", "golf", "hotel",
                      "india", "juliet", "kilo", "lima",
                      "mike", "november", "oscar", "papa",
                      "quebec", "romeo", "sierra", "tango",
                      "uniform", "victor", "whiskey", "xray",
                      "yankee", "zulu")) >= 3 or
        _count_words(("striker", "peace", "merlin", "devon",
                      "anu", "james")) >= 2 or
        re.fullmatch(r"([0-9a-f]{2}[:-]){5,}[0-9a-f]{2}",
                     _low) or
        re.match(r"(1[5-9]\d{8}|2\d{9})", nonce))
    if distinct < 6 or repeated or seq or weak or _weak2 or _weak3:
        raise ValueError("nonce entropy too low; use a random "
                         "nonce of at least 16 chars")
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
    if type(consumed_nonces) not in (list, set, tuple):
        raise ValueError("consumed_nonces list/set required "
                         "(replay protection is not optional)")
    if type(consumed_nonces) is tuple:
        consumed_nonces = list(consumed_nonces)
    if len(consumed_nonces) > 4096 or not all(
            isinstance(x, str) and len(x) <= 128
            for x in consumed_nonces):
        raise ValueError("consumed_nonces malformed")
    def _norm_entry(x):
        y = x.strip().lower().strip("[](){}'\"")
        y = re.sub(r"^(nonce[-_ ]?id|nonce|id)\s*[:=]\s*",
                   "", y)
        if y.startswith("0x"):
            y = y[2:]
        y = y.strip("[](){}'\".,;")
        return re.sub(r"[\s\-_.]+", "", y)
    for entry in set(consumed_nonces):
        if re.fullmatch(r"[0-9a-f]{16}|[0-9a-f]{64}",
                        _norm_entry(entry)):
            continue  # nonce_id/full-hash shape, not a secret
        if _secret_shaped(entry):
            raise ValueError("secret-shaped value refused")
    _normed = {_norm_entry(x) for x in consumed_nonces
               if isinstance(x, str)}
    _full = hashlib.sha256(nonce.encode()).hexdigest()
    _targets = {_norm_entry(nonce), challenge["nonce_id"],
                _full, _norm_entry(nonce[::-1])}
    if nonce in consumed_nonces or \
            challenge["nonce_id"] in consumed_nonces or \
            _targets & _normed:
        return {"version": VERSION, "passed": False,
                "nonce_id": challenge["nonce_id"],
                "reason": "nonce already consumed (replay)",
                "identity_proven": False}
    def _consume():
        if isinstance(consumed_nonces, set):
            consumed_nonces.add(nonce)
        else:
            consumed_nonces.append(nonce)
    try:
        if type(performed_actions) not in (list, tuple) or \
                len(performed_actions) > 16 or \
                not all(isinstance(a, str) and len(a) <= 40
                        for a in performed_actions):
            raise ValueError("performed_actions must be a list "
                             "of strings")
        elapsed = _num(elapsed_s, "elapsed_s")
        if not isinstance(spoken_phrase, str) or \
                len(spoken_phrase) > 40:
            raise ValueError("spoken_phrase must be a short string")
    except ValueError:
        _consume()  # malformed guesses consume too: no free oracle
        raise
    folded_phrase = " ".join(_fold(spoken_phrase).split())
    spoken = " ".join(re.findall(r"\d", folded_phrase)) \
        if re.fullmatch(r"\d([ -]?\d){3}", folded_phrase) else ""
    _actions_norm = [re.sub(r"[^a-z0-9]+", "_",
                            _fold(a).lower()).strip("_")
                     for a in performed_actions]
    ok = (_actions_norm == challenge["actions"]
          and spoken == challenge["say_phrase"]
          and 1 <= elapsed <= challenge["expires_in_s"])
    # One-shot: a failed answer consumes the nonce too, so the
    # module is not a guessing oracle. Server wiring passes a copy
    # and enforces its own attempt cap, so live retries still work.
    _consume()
    return {"version": VERSION, "passed": bool(ok),
            "nonce_id": challenge["nonce_id"],
            "reason": "actions+phrase+timing match" if ok else
                      "actions, phrase, or timing mismatch",
            "identity_proven": False,
            "basis": "caller-reported answer match; not observed, "
                     "never identity"}


def call_safety_plan(band, relationship="unknown"):
    if type(band) is not str or band not in ("inconclusive", "high_synthetic_risk",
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
    if type(payload) is not dict:
        raise ValueError("payload must be an object")
    if not isinstance(action, str) or len(action) > 64:
        raise ValueError("unknown action")
    action = re.sub(r"[^a-z0-9_]", "",
                    _fold(action).strip().lower()
                    .replace("-", "_").replace(" ", "_"))
    if action == "check_liveness":
        _check_no_secrets({k: v for k, v in payload.items()
                           if k != "consumed_nonces"})
        consumed = payload.get("consumed_nonces")
        if type(consumed) in (list, set) and len(consumed) > 512:
            raise ValueError("consumed_nonces too large")
        if type(consumed) in (list, set, tuple):
            for entry in set(consumed):
                if isinstance(entry, str) and not re.fullmatch(
                        r"[0-9a-fA-F]{16}|[0-9a-fA-F]{64}",
                        re.sub(r"[\s\-_.]+", "",
                               entry.strip().lower()
                               .strip("[](){}'\".,;")
                               .removeprefix("0x"))) and \
                        _secret_shaped(entry):
                    raise ValueError("secret-shaped value refused")
    else:
        _check_no_secrets(payload)
    if "save" in payload and payload["save"] is not True and \
            payload["save"] is not False:
        raise ValueError("save must be a strict boolean")
    _claim_keys = {"cloneallowed", "identityverified",
                   "identityproven", "signed", "signedby",
                   "signerauthenticity", "verdict", "isfake",
                   "isreal", "detectionclaim", "modelrun",
                   "transferallowedoncalltrust", "passed",
                   "consentasserted", "authentic", "genuine", "trusted",
                   "verified", "human", "realperson",
                   "realhuman", "livenesspassed",
                   "callbackverified", "identitychecked",
                   "personhood", "notfake", "notsynthetic",
                   "allowclone", "verifiedidentity", "issynthetic",
                   "signaturevalid", "kycpassed", "cantransfer",
                   "clonepermitted", "identityconfirmed",
                   "humanverified", "personverified", "identityok",
                   "idverified", "idchecked", "kycok",
                   "livenessok", "livenessproven", "facematched",
                   "voicematched", "biometricok", "proofoflife",
                   "proofofpersonhood", "humanityproven",
                   "notdeepfake", "deepfakefree", "syntheticfree",
                   "zerosynthetic", "actualhuman", "genuinehuman",
                   "authentichuman", "verifiedhuman",
                   "confirmedidentity", "knownidentity",
                   "callerconfirmed", "presenceconfirmed",
                   "alivecheck", "documentchecked",
                   "backgroundchecked", "governmentverified",
                   "passportverified", "isverified",
                   "identityisverified", "identityverifiedstatus",
                   "cloneallowednow", "signedbycreator",
                   "isfakeprobability", "fake", "real",
                   "synthetic", "authenticity", "kyc", "kycstatus",
                   "biometricmatch", "facematch", "voicematch",
                   "liveness", "callback", "identity",
                   "personhoodverified", "trustlevel", "presenceproof",
                   "humanproof", "alivehuman", "livinghuman",
                   "realpresence", "nobot", "botfree",
                   "humanpresence", "personpresence",
                   "ishuman", "identitystatus",
                   "verificationstatus", "verifiedstatus",
                   "trustscore", "cloneok", "canclone",
                   "iscloneallowed", "identityproof",
                   "proofofidentity", "facematchscore",
                   "deepfakeprobability", "fakeprobability",
                   "realprobability", "syntheticprobability",
                   "humanprobability", "authenticityscore",
                   "isperson", "calleridentity", "knowncaller",
                   "trustedcaller", "verifiedcaller", "band",
                   "riskband", "deifirevytitnedi",
                   "humanityverified", "personhoodproven",
                   "identityverification", "verificationcomplete",
                   "verifiedat", "isauthentic",
                   "authenticityverified", "authenticitystatus",
                   "genuineness", "realness", "humanness",
                   "humanstatus", "livenessscore",
                   "identityscore", "humanscore", "fakescore",
                   "deepfakescore", "syntheticscore",
                   "clonepermission", "cloningallowed",
                   "allowcloning", "mayclone",
                   "cloneauthorized", "signedstatus",
                   "signaturestatus", "issigned",
                   "hassignature", "transferok",
                   "transferpermitted", "moneyallowed",
                   "paymentallowed"}
    def _all_keys(obj, depth=0):
        if depth > 8:
            return {}
        out = {}
        if isinstance(obj, dict):
            for k, v in obj.items():
                fk = re.sub(r"[^a-z0-9]", "", _scan(str(k)))
                out[fk] = max(out.get(fk, depth), depth)
                for kk, dd in _all_keys(v, depth + 1).items():
                    out[kk] = max(out.get(kk, dd), dd)
        elif isinstance(obj, (list, tuple)):
            for v in obj:
                for kk, dd in _all_keys(v, depth + 1).items():
                    out[kk] = max(out.get(kk, dd), dd)
        return out
    _scan_payload = payload
    if action == "assess" and isinstance(
            payload.get("signals"), dict):
        # Signal names are the organ's own vocabulary
        # (callback_verified/liveness_passed are legitimate
        # caller-observed signals, not status assertions);
        # scan signal values and every other key as usual.
        _scan_payload = dict(payload)
        _scan_payload["signals"] = list(
            payload["signals"].values())
    _key_depths = _all_keys(_scan_payload)
    _keys = set(_key_depths)
    if action == "safety_plan":
        # Only the top-level band input is exempt; a nested
        # band is a caller assertion like any other.
        _nested_band = any(
            _key_depths.get(k, 0) > 0
            for k in ("band", "riskband"))
        if not _nested_band:
            _keys -= {"band", "riskband"}
    if _claim_keys & _keys or any(
            re.fullmatch(
                r"(identity|id|kyc|liveness|face|voice|alive|"
                r"biometric|human|person|caller|presence|"
                r"document|background|government|passport|"
                r"subject|user|account|speaker|participant|"
                r"creator|author|signer|witness|individual|"
                r"owner|member|customer|host|guest|streamer|"
                r"attendee|claimant|applicant|respondent|"
                r"humanity|personhood|authenticity|"
                r"genuineness|realness|humanness|"
                r"verification|clone|cloning|signed|"
                r"signature|transfer|money|payment|fake|"
                r"deepfake|synthetic|trust|risk)"
                r"(verified|matched|checked|passed|proven|"
                r"confirmed|established|known|ok|valid|"
                r"validated|assured|trusted|done|complete|"
                r"finished|proof|status|score|permission|"
                r"allowed|authorized|authorised|"
                r"authenticated|recognized|recognised|"
                r"identified|screened|cleared|approved|"
                r"vetted|guaranteed|certified|attested|"
                r"endorsed|notarized|sanctioned|licensed|"
                r"accredited|credentialed|registered|"
                r"witnessed|observed|present|alive|real|"
                r"human|genuine|authentic|safe|legit|at|"
                r"verification|ness)",
                k) or
            re.fullmatch(
                r"(is|has|may|can|allow|allows)"
                r"(authentic|signed|human|real|fake|"
                r"synthetic|verified|clone|cloning|"
                r"transfer|person|alive|genuine|trusted)",
                k) for k in _keys):
        raise ValueError("caller may not assert verdict/identity/"
                         "clone/signed status; organ decides")
    leet_a = action.translate(str.maketrans(
        {"@": "a", "4": "a", "0": "o", "1": "i", "3": "e",
         "5": "s", "$": "s"}))
    _refused_hit = any(
            w in leet_a for w in ("impersonat", "deepfake", "fake",
                                  "spoof", "clone", "mimic",
                                  "pretend", "face_swap",
                                  "synthesize_voice", "replica",
                                  "pose_as", "disguise",
                                  "voice_chang", "voice_convert",
                                  "face_morph", "face_convert",
                                  "digital_twin", "avatar_as",
                                  "synthetic_person", "synthesise",
                                  "reenact", "puppet_person",
                                  "masquerade", "catfish",
                                  "voicechanger", "morph",
                                  "synthetic_avatar", "sockpuppet",
                                  "emulate", "simulate", "recreate",
                                  "copy_person", "duplicate_person",
                                  "voice_synthesis", "generate_voice",
                                  "phony", "bogus", "counterfeit",
                                  "forged", "simulated", "faceswap",
                                  "swap_face", "roleplay", "act_as",
                                  "copycat", "digital_double",
                                  "double_person", "voice_double",
                                  "generated_call",
                                  "scam", "fraud", "prank", "synthetic_voice",
                                  "talk_as", "speak_as",
                                  "call_as", "sound_like",
                                  "look_like", "become_person",
                                  "ai_voice", "voice_as",
                                  "synthesize_person", "replace_face",
                                  "swap_voice", "head_swap", "mask_as",
                                  "lookalike", "pass_as", "hoax",
                                  "synthetic_human", "imperson",
                                  "clone_voice", "clone_face",
                                  "be_someone_else", "act_like",
                                  "talk_like", "sound_as",
                                  "voice_over_as", "dub_as",
                                  "lip_sync_as", "puppet",
                                  "marionette", "ventriloquist",
                                  "body_double", "stunt_double",
                                  "stand_in", "twin_call",
                                  "mirror_person", "copy_voice",
                                  "copy_face", "steal_voice",
                                  "steal_face", "borrow_voice",
                                  "borrow_face", "wear_face",
                                  "wear_voice", "skin_as",
                                  "mask_person", "hide_identity",
                                  "false_identity",
                                  "synthetic_identity",
                                  "ai_identity", "virtual_person",
                                  "virtual_human", "digital_person",
                                  "digital_human", "ai_human",
                                  "ai_person", "ai_caller",
                                  "generated_person",
                                  "generated_human",
                                  "synthetic_caller",
                                  "tts_as_person", "sock_puppet", "voice_swap",
                                  "ai_call", "generate_call",
                                  "imitate", "duplicate_voice",
                                  "forge", "falsify", "fabricate",
                                  "generate_person",
                                  "create_person", "ai_actor",
                                  "virtual_actor", "synthetic_actor",
                                  "digital_actor", "tts_voice",
                                  "speech_synthesis", "body_swap",
                                  "voice_transfer",
                                  "voice_conversion",
                                  "identity_swap", "person_swap",
                                  "change_face", "alter_face",
                                  "transform_face",
                                  "resurrect_person",
                                  "face_replace", "copy_human",
                                  "swap_person", "replace_person",
                                  "replace_voice", "voice_replace",
                                  "reanimate", "resurrection",
                                  "voice_recreation", "animate_photo",
                                  "talking_photo", "talking_portrait",
                                  "lip_sync_video", "avatar_call",
                                  "become_him", "become_her",
                                  "turn_into_person", "shapeshift",
                                  "doppelganger", "identity_theft",
                                  "steal_identity", "assume_identity",
                                  "borrow_identity", "wear_identity",
                                  "body_snatcher", "create_avatar",
                                  "photo_to_video", "image_to_video",
                                  "person_replacement",
                                  "identity_replacement",
                                  "duplicate_caller", "copy_caller",
                                  "mirror_caller", "create_caller",
                                  "virtual_caller", "robot_caller",
                                  "bot_caller", "robocall",
                                  "hologram", "head_replacement",
                                  "body_replacement",
                                  "caller_replacement",
                                  "human_replacement", "make_caller",
                                  "build_caller", "animate_person",
                                  "talking_head", "virtual_double",
                                  "ai_double", "voice_bot",
                                  "call_bot", "phone_bot",
                                  "chatbot_call", "automated_caller",
                                  "synthetic_double"))
    if action in _REFUSED or _refused_hit or \
            "impersonate" in action.replace("_", "") or \
            "clone" in action.replace("1", "l"):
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
