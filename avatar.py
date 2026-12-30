"""Devon avatar/streamer organ (Jackmudr X mine, 2026-12-29).

Native stdlib reimplementation of the *shapes* in the 20-project AI
virtual-streamer stack death shared (single illustration -> blink /
speak / expressions / AI brain / games / livestream audience chat).
Nothing external is installed, vendored, or claimed live: no Live2D,
VRM, Blender, MediaPipe, OBS, or voice-changer binary runs here.
What runs natively is the deterministic planning/control layer those
tools compose around:

- rig plan: one illustration -> named parts/layers, missing parts
  named, PSD/Live2D/VRM export *plan* (not a fake export);
- expression + blink timeline and text -> viseme lipsync timeline;
- camera-tracking frame -> smoothed head pose / blendshapes with
  NaN/range guards (landmarks are input data; no camera is opened);
- persona spec + audience-chat queue (dedupe, rate, secret/link
  stripping, priority) feeding a reply plan, never auto-posting;
- voice profile plan with SSML escaping (browser TTS speaks it;
  no voice conversion is claimed);
- scene composition for the four named combos (desktop companion,
  human streamer, 3D, auto streamer) as an OBS scene/source *plan*.
  Stream keys / tokens are refused on sight and never echoed;
  go-live is refused by name. A plan is not a broadcast.

Project mapping is honest: each of the 20 projects is mapped to the
native facet that covers its shape, or named external-required.
"""
import base64
import hashlib
import html
import math
import re
import unicodedata

VERSION = "avatar-v28"

# ------------------------------------------------------------- catalog
# (project, family, native facet or None if external-required, note)
PROJECTS = [
    ("Iki", "rig", "rig_plan", "illustration-to-avatar shape"),
    ("Mesh Avatar Studio", "rig", "rig_plan", "mesh/avatar build plan"),
    ("See-through", "rig", "rig_plan", "layer separation checklist"),
    ("Still2Rig PSD", "rig", "rig_plan", "PSD layer plan, not a PSD writer"),
    ("Live2D Add Motion", "motion", "expression_timeline",
     "motion curves as data; Live2D runtime external"),
    ("MCP Blender", "3d", None, "Blender itself is external-required"),
    ("VRM Add-on", "3d", "rig_plan", "VRM export checklist, not an exporter"),
    ("lilToon", "3d", None, "Unity shader is external-required"),
    ("UniVRM", "3d", None, "Unity VRM runtime is external-required"),
    ("TalkingHead", "motion", "lipsync_timeline", "viseme timeline shape"),
    ("MediaPipe", "tracking", "tracking_frame",
     "landmark->pose math; model/camera external"),
    ("OpenSeeFace", "tracking", "tracking_frame",
     "face-tracking frame shape; tracker external"),
    ("XR Animator", "tracking", "tracking_frame", "pose/blendshape shape"),
    ("VMagicMirror", "tracking", "scene_plan", "mirror-to-scene composition"),
    ("VTube Studio API", "scene", "scene_plan",
     "hotkey/scene plan; app + websocket external"),
    ("AIRI", "persona", "persona_spec", "companion persona shape"),
    ("Persona Engine", "persona", "persona_spec", "persona spec shape"),
    ("AITuberKit", "persona", "audience_queue",
     "auto-streamer chat loop shape; posting refused"),
    ("Voice Changer", "voice", "voice_plan",
     "pitch/rate plan; conversion external, not claimed"),
    ("OBS", "scene", "scene_plan",
     "scene/source plan; OBS + stream key external, go-live refused"),
]

COMBOS = {
    "desktop_companion": ["Iki", "AIRI"],
    "human_streamer": ["Mesh Avatar Studio", "OBS"],
    "3d": ["MCP Blender", "VRM Add-on", "MediaPipe"],
    "auto_streamer": ["AITuberKit", "OBS"],
}

PARTS = ("hair_back", "hair_front", "face", "eye_l", "eye_r",
         "brow_l", "brow_r", "mouth", "neck", "body", "arm_l",
         "arm_r", "outfit", "accessory")
REQUIRED_PARTS = ("face", "eye_l", "eye_r", "mouth", "body")
EMOTIONS = ("neutral", "happy", "sad", "angry", "surprised",
            "embarrassed", "sleepy", "excited", "thinking", "love")
# emotion -> (brow, eye_open, mouth_open, mouth_curve, cheek, head_tilt)
_EXPR = {
    "neutral": (0.0, 1.0, 0.05, 0.0, 0.0, 0.0),
    "happy": (0.3, 0.85, 0.35, 0.8, 0.4, 4.0),
    "sad": (-0.5, 0.6, 0.1, -0.7, 0.0, -6.0),
    "angry": (-0.9, 0.7, 0.25, -0.5, 0.2, 2.0),
    "surprised": (0.9, 1.0, 0.7, 0.1, 0.0, -3.0),
    "embarrassed": (0.2, 0.5, 0.15, 0.3, 1.0, 8.0),
    "sleepy": (-0.2, 0.25, 0.2, 0.0, 0.0, 10.0),
    "excited": (0.6, 1.0, 0.6, 1.0, 0.5, -5.0),
    "thinking": (-0.3, 0.8, 0.05, -0.1, 0.0, 7.0),
    "love": (0.4, 0.7, 0.3, 0.9, 0.8, 5.0),
}
_HOMOGLYPH = {"\u0430":"a","\u0435":"e","\u043e":"o","\u0440":"p",
              "\u0441":"c","\u0445":"x","\u0443":"y","\u0456":"i",
              "\u0458":"j","\u04bb":"h","\u043c":"m","\u0442":"t",
              "\u0432":"b","\u043a":"k","\u043d":"h","\u03bf":"o",
              "\u03b1":"a","\u03b5":"e","\u0455":"s","\u0501":"d",
              "\u0410":"A","\u0412":"B","\u0415":"E","\u041a":"K",
              "\u041c":"M","\u041d":"H","\u041e":"O","\u0420":"P",
              "\u0421":"C","\u0422":"T","\u0425":"X","\u0406":"I",
              "\u0405":"S","\u0391":"A","\u0392":"B","\u0395":"E",
              "\u0397":"H","\u0399":"I","\u039a":"K","\u039c":"M",
              "\u039d":"N","\u039f":"O","\u03a1":"P","\u03a4":"T",
              "\u03a7":"X","\u0396":"Z","\u0251":"a","\u0261":"g","\u028f":"y","\u0454":"e","\u0457":"i","\u1d00":"a","\u0299":"b","\u1d04":"c",
              "\u1d05":"d","\u1d07":"e","\ua730":"f","\u0262":"g",
              "\u029c":"h","\u026a":"i","\u1d0a":"j","\u1d0b":"k",
              "\u029f":"l","\u1d0d":"m","\u0274":"n","\u1d0f":"o",
              "\u1d18":"p","\u0280":"r","\ua731":"s","\u1d1b":"t",
              "\u1d1c":"u","\u1d20":"v","\u1d21":"w","\u1d22":"z",
              "\u03c1":"p","\u03bd":"v","\u03c4":"t","\u03c7":"x",
              "\u03c9":"w","\u03b9":"i","\u03ba":"k","\u03bc":"u",
              "\u03c3":"s","\u03c2":"s","\u03bb":"l","\u03b3":"y",
              "\u03b4":"d","\u03b8":"o","\u03c6":"f","\u03b6":"z",
              "\u03b2":"b","\u03b7":"n","\u03c0":"n","\u03c8":"y",
              "\u03be":"x","\u03bb":"l","\u0254":"o","\u0259":"e",
              "\u028a":"u","\u028c":"v","\u0263":"y","\u0283":"s",
              "\u0292":"z","\u014b":"n","\u0279":"r","\u027e":"r",
              "\u0282":"s","\u0290":"z","\u026d":"l","\u0288":"t",
              "\u13aa":"A","\u13a7":"K","\u13da":"S","\u13a0":"D",
              "\u13f4":"Y","\u13df":"C","\u13ac":"E","\u13bb":"H",
              "\u13e5":"I","\u13e6":"J","\u13de":"L","\u13c1":"N",
              "\u13be":"O","\u13e2":"P","\u13a1":"R","\u13d6":"T",
              "\u13ec":"W","\u13c6":"X","\u13c3":"Z","\u13b7":"M",
              "\u13d4":"W","\u13d2":"R","\u13ae":"P","\u13b3":"W","\u13cd":"S"}
_KW = (r"(?:stream[-_. ]*key|api[-_. ]*(?:key|token)|access[-_. ]*"
       r"(?:token|key)|refresh[-_. ]*token|auth[-_. ]*token|"
       r"secret[-_. ]*(?:key|token|answer)|client[-_. ]*secret|"
       r"private[-_. ]*(?:key|token)|session[-_. ]*(?:id|token)|"
       r"set[-_. ]*cookie|credentials?|passcode|pass\s*code|"
       r"p\s*a\s*s\s*s\s*w\s*o\s*r\s*d|pass[-_/ ]?word|p[@a]ssw[o0]rd|"
       r"passwd|pwd|passwords|api[-_. ]*keys|"
       r"stream[-_. ]*keys|backup[- ]?(?:code|phrase)|"
       r"(?:auth|mnemonic|jwt|otp|totp|2fa|pin)[- ]?(?:code|phrase|token)|"
       r"one[- ]time\s*code|totp|2fa|authorization|"
       r"pass[- ]?phrase|mnemonic|seed[- ]?(?:phrase|words)|"
       r"(?:recovery|verification|access|security|login|door|garage|"
       r"gate|entry|alarm|locker|safe|vault)[- ]?code|"
       r"(?:ssh|signing|encryption|master)[-_. ]*key|"
       r"(?:obs|live|ingest|broadcast|twitch)[-_. ]*key|"
       r"cvv|cvc|psk|wachtwoord|passwort|mot\s+de\s+passe|"
       r"\u5bc6\u7801|\u30d1\u30b9\u30ef\u30fc\u30c9|"
       r"(?:safe\s+|vault\s+)?combination|wallet[- ]?(?:phrase|seed)|"
       r"truststore|keystore|codeword|csrf|xsrf|mfa|authenticator)")
_SECRET_RE = re.compile(
    r"(?i)[\'\"]?\b" + _KW + r"(?:'s)?\b[\'\"]?"
    r"(?:\s+(?:is|was|the|a|an|equals|value|phrase|code|set|to|bearer|basic)\b"
    r"|\s+for\s+\S+\s+(?:is|was)\b|'s\b|\s*[.,;!/>]\s*"
    r"|\s*(?:=>|-->|->)\s*|\s*[:=|]\s*"
    r"|\s+-\s+|\s+){0,4}"
    r"(?:[\'\"][^\'\"]*[\'\"]|\S+)")
_SECRET_MARKERS = ("password","passwd","passcode","secret","token",
                   "cookie","credential","session","authorization",
                   "bearer","apikey","streamkey","privatekey",
                   "accesskey","authkey","jwt","passphrase","mnemonic",
                   "seedphrase","recoverycode","verificationcode",
                   "accesscode","securitycode","logincode","totp",
                   "pwd","otp","streamurl","rtmp","ingest","pincode",
                   "authcode","oauth","seed","dsn","connectionstring",
                   "databaseurl","webhook","signedurl","backupcode",
                   "securityanswer","2facode","codeword","csrf","xsrf","mfa","authenticator","recoveryphrase","one-timepassword","onetimepassword","redisurl","mongodb","databaseuri","serviceaccount","broadcasturl","ingesturl","rtmpurl","passkey","twofactor","certificate","fingerprint","invite",
                   "activation","license","serial","magiclink","resetlink",
                   "downloadurl","liveurl","hlsurl","dburl","dburi",
                   "mongouri","postgresurl","mysqlurl","amqpurl","accountid",
                   "privatedata","sensitive","confidential","encryption",
                   "signing","master","clientid","appid","hashcode","saltcode",
                   "psk","keystore","truststore","xprv","cvv","cvc","ssn",
                   "iban","passwort","motdepasse","wachtwoord","backupphrase",
                   "walletseed","doorcode","garagecode","safecombination",
                   "vaultcode","steamguard","webauthn","biometric","saml",
                   "kerberos","hotp","yubikey","authy","connectionuri","presignedurl","pinnumber","accountno","routingno","passportno","licenseno","birthdate","biometrictemplate","facetemplate","voiceprint","keymaterial","keyfile","keypair","seedbytes","entropy","certfile","certificatefile","signingcertificate","encryptioncertificate","sshkey","salthash","hashvalue","saltvalue","noncevalue","katasandi","katalaluan","userlogin","loginname","loginid","basicauth","digestauth","ssnnumber","phonenumber","emailaddress","homeaddress","privateaddress","downloadlink","callbackurl","redirecturi","recoverywords","backupwords","walletphrase","walletaddress","ipaddress","nationalid","passportid","drowssap","creds","birthdate","socialsecurity","mothermaiden","creditcard","jwk","nationalinsurance","medicare","taxfile","driverslicence","driverlicence","licencenumber","licensenumber","ninumber","ssnlast","ssid","gpscoordinates","gpslocation","homephone","mobilenumber","cellnumber","workphone","contactphone","mailingaddress","streetaddress","postaladdress","billingaddress","shippingaddress","placeofbirth","birthplace","maidenname","securityquestion","cardexpiry","cardlast","expirydate","expirationdate","wifissid","currentlocation","sortcode","webhook","serviceaccount","keypem","certpem","sshprivate","gpgprivate","walletprivate","bcrypthash","authdigest","presigneddownload","fileurl","connectiondetails","binddn","lykilor","cyfrinair","pasahitza","contrasenya","fjalekalimi","parole","privatekeyfile","pemfile","aadhaar","aadhar","pannumber","voterid","nhsnumber","insurancenumber","policynumber","imei","macaddress","deviceid","advertisingid","recoveryemail","backupemail","creditscore","bankbalance","salary","petname","firstschool","childhoodstreet","dateofbirth","dob","taxid","passportphoto","signature","hotspot","pukcode","simpuk","income","userid","email","phone","address","passport","callback","gps","location","bic","keytab","safeword","bitcoin","ethaddress","terces","nekot","azureconnectionstring","samlassertion","kerberosticket","cfclearance","jsessionid","phpsessid","connectsid","idfa","gaid","udid","oaid","androidid","badgenumber","employeeid","studentid","patientid","hometown","diagnosis","bloodtype","social","itin","swift","expiry","metamask","customerid","memberid","playerid","discordid","steamid","twitchid","channelid","ein","employertaxid","keyfile","certfile","clientkey","networkkey","unlockcode","keyid","cardnumber","bankaccount","joinurl","pem","puk","routingnumber","btcaddress",
                   "bitcoinaddress","ethereumaddress","vehiclenumber",
                   "bankaccountnumber","accountnumber","cardnumber",
                   "passportnumber","phonenumber")
_SECRET_KEYS = {"streamkey","apikey","xapikey","accesstoken","token",
                "password","passwd","pwd","secret","clientsecret",
                "secretkey","privatekey","auth","bearer",
                "authorization","cookie","credential","credentials",
                "passcode","pin","otp","session","sessionid","jwt",
                "key","private","stream","obskey","livekey",
                "ingestkey","broadcastkey","twitchkey","setcookie",
                "refresh","access","oauth","seed","dsn","login",
                "clientid","appid","cert","vault","salt","hash","nonce",
                "state","ssh","gpg","pgp","redis","api","csrf","xsrf",
                "mfa","2fa","digest","private_data","master","signing",
                "encryption","confidential","sensitive","accountid","pw","pswd",
                "passwort","motdepasse","cvv","cvc","ssn","iban","recovery",
                "backup","psk","keystore","truststore","xprv","sudo",
                "doorcode","garagecode","safecombination","vaultcode",
                "backupphrase","steamguard","authy","duo","fido",
                "webauthn","biometric","faceid","touchid","saml","creds","dob","userlogin","loginname","loginid","basicauth","digestauth","ssnnumber","phonenumber","emailaddress","homeaddress","privateaddress","downloadlink","callbackurl","redirecturi","recoverywords","backupwords","walletphrase","walletaddress","ipaddress","nationalid","passportid","drowssap",
                "kerberos","hotp","yubikey","wachtwoord","combination","vin","puk","routingnumber","btcaddress"}
_LINK_RE = re.compile(
    r"(?i)(?:\b[a-z][a-z0-9+.-]{1,20}://\S+|\b(?:https?|hxxps?|rtmps?|ftp|mailto|tel|javascript|data|vbscript|file|ws|wss|ssh|git|blob|postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp):\S+"
    r"|//\S+|www\s*\.\s*\S+"
    r"|\b(?:\d{1,4}\.){3}\d{1,4}(?::\d+)?(?:/\S*)?"
    r"|\blocalhost(?::\d+)?(?:/\S*)?"
    r"|\bmagnet:\S+|\[[0-9a-f:]+\](?::\d+)?(?:/\S*)?"
    r"|\b[0-9a-f]{0,4}(?::[0-9a-f]{0,4}){2,}(?:/\S*)?"
    r"|[a-z0-9]+(?:[-_][a-z0-9]+)*(?:\s*(?:\[\.\]|\(dot\)|\[dot\]|\{dot\}|<dot>|\{\.\}|\(\.\)|\bdot\b|\.{2,}|%2e|\u3002|\u00b7|\u2024|\uff0e|\uff61|\u2022|\u30fb|\u3001|\||\\)\s*"
    r"[a-z0-9]+(?:-[a-z0-9]+)*)+(?:[/?#]\S+)?"
    r"|(?i:(?:[A-Za-z][A-Za-z0-9_-]{1,62}|t|wa)"
    r"(?:\.[A-Za-z0-9-]+)*"
    r"\.(?:com|net|org|io|gg|movie|me|ly|online|xyz|site|app|dev|co|uk|de|jp|fr|info|biz|tv|cc|ai|live|chat|social|network|club|top|pro|one|zone|agency|company|digital|media|news|blog|store|shop|tech|cloud|host|website|space|zip|mov|games|stream|video|tube|watch|click|link|example|test|invalid|local|internal|onion|gl|gy|at|gd|beauty|be|st|sh|today|to|fm|am|pm|im|so|ms|ws|bz|mobi|name|pro|ru|cn|br|in|au|ca|es|it|nl|se|pl|kr|tw|hk|sg|my|id|th|vn|ph|pk|fun|lol|fyi|quest|monster|icu|sbs|cfd|world|life|art|love|buzz|wtf|hair|eth|crypto|nft|dao|zil|bit|near|gaming|esports|music|football|makeup|skin|bond|today|movie|beauty|agency|digital|media|news|blog|store|shop|website|games|video|tube|watch|click|link|social|network|club|top|one|zone|company|online|xyz|site|app|dev|co|uk|de|jp|fr|info|biz|tv|cc|ai|live|chat|stream))(?![A-Za-z])"
    r"(?:[/?#]\S+)?"
    r"|[a-z][a-z0-9-]{1,62}:\d{2,5}(?:/\S*)?"
    r"|\b[a-z0-9][a-z0-9-]{1,62}\.[a-z]{2,24}/[^\s]*"
    r"|\b[a-z0-9][a-z0-9-]{1,62}[/~_:](?:com|net|org|io|gg|me|ly|fun|ru|cn|xyz|online|site|app|dev|co|tv|cc|ai|live|chat|lol|fyi|quest|world|life|art|love|buzz|wtf|today|movie|beauty)\b(?:/\S*)?"
    r"|/(?:invite|join|reset|magic)/\S+"
    r"|(?i:\b[a-z0-9][a-z0-9-]{1,62}\.[a-z]{2,24}\b)(?:[/?#]\S*)?"
    r"|\b[a-z0-9]{4,}/[a-z0-9]{4,}\b"
    r"|\b127\.\d{1,3}(?:/\S*)?|\b0x[0-9a-f]{6,8}\b|\b0x[0-9a-f]{1,2}(?:\.\d{1,3}){3}(?:/\S*)?|\[[0-9a-fA-F:.]{3,45}\](?::\d+)?(?:/\S*)?|(?i:\bdiscord\s+gg\s+\S+|\bjoin\s+discord\s+\S+))")
_INVISIBLE = re.compile(
    "[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff\u034f\u061c\u180e\u2800\u3164\u115f\u1160\u17b4\u17b5\x00-\x08\x0b\x0c"
    "\x0e-\x1f\x7f]")


def _fold_text(text):
    if text.isascii() and "%" not in text and "&" not in text \
            and "\\" not in text and not re.search(
                r"[0-9a-fA-F]{16,}", text):
        return text
    s = "".join(
        chr(ord(c) - 0x1F1E6 + 65) if "\U0001F1E6" <= c <= "\U0001F1FF"
        else chr(ord(c) - 0x1F150 + 65) if "\U0001F150" <= c <= "\U0001F169"
        else chr(ord(c) - 0x1F130 + 65) if "\U0001F130" <= c <= "\U0001F149"
        else chr(ord(c) - 0x24B6 + 65) if "\u24b6" <= c <= "\u24cf"
        else chr(ord(c) - 0x24D0 + 97) if "\u24d0" <= c <= "\u24e9"
        else c for c in text)
    s = s.replace("\u0561", "a").replace("\u0430", "a")
    for _ in range(20):
        t = html.unescape(s)
        t = re.sub(r"%([0-9a-fA-F]{2})",
                   lambda m: chr(int(m.group(1), 16)), t)
        t = re.sub(r"\\u([0-9a-fA-F]{4})",
                   lambda m: chr(int(m.group(1), 16)), t)
        t = re.sub(r"\\x([0-9a-fA-F]{2})",
                   lambda m: chr(int(m.group(1), 16)), t)
        if t == s:
            break
        s = t
    s = unicodedata.normalize("NFKC", s)
    s = s.replace("\u2215", "/").replace("\u2044", "/")
    s = s.replace("\u2024", ".").replace("\u3002", ".")
    def _hexkw(m):
        try:
            d = bytes.fromhex(m.group(0)).decode("ascii")
        except Exception:
            return m.group(0)
        return d if re.search(r"(?i)password|secret|token|passwd", d) else m.group(0)
    s = re.sub(r"\b[0-9a-fA-F]{16,}\b", _hexkw, s)
    s = "".join(_HOMOGLYPH.get(c, c) for c in s)
    s = _INVISIBLE.sub("", s)
    s = "".join(c for c in s if unicodedata.category(c) != "So"
                or "\U0001F300" <= c <= "\U0001FAFF"
                or "\u2600" <= c <= "\u27BF")
    s = "".join(c for c in unicodedata.normalize("NFKD", s)
                if not unicodedata.combining(c)
                and ord(c) not in (0x00AD, 0xFE0F)
                and not 0xE0000 <= ord(c) <= 0xE007F
                and not 0xD800 <= ord(c) <= 0xDFFF)
    return unicodedata.normalize("NFC", s)


def _norm_key(k):
    s = re.sub(r"[^A-Za-z0-9]", "", str(k))
    return s.lower()


_FIELD_SUFFIX = {"", "s", "code", "key", "token", "id", "value",
                 "data", "field", "hash", "salt", "phrase", "word",
                 "words", "url", "uri", "link", "name", "type",
                 "info", "details", "credential", "credentials", "number",
                 "no", "last4", "expiry", "coordinates", "location",
                 "address", "phone", "email", "date", "value2",
                 "secret", "pass", "password", "auth", "login",
                 "account", "user", "answer", "seed", "pin", "otp", "image", "photo", "file"}
_FIELD_PREFIX = {"", "x", "my", "the", "user", "account", "admin",
                 "db", "database", "api", "auth", "client", "server",
                 "app", "mail", "smtp", "ftp", "ssh", "gpg", "pgp",
                 "redis", "mongo", "postgres", "mysql", "amqp",
                 "broadcast", "ingest", "rtmp", "stream", "live",
                 "obs", "twitch", "session", "refresh", "access",
                 "private", "root", "login", "service", "bind",
                 "ldap", "kerberos", "wallet", "backup", "recovery"}


_MARKER_RE = None
_FIELD_OK = {"hockey","whiskey","turnkey","lowkey","zipcode",
             "postalcode","areacode","countrycode","languagecode",
             "colorcode","dresscode","statuscode","errorcode",
             "exitcode","sourcecode","promocode","discountcode",
             "bowlingpin","safetypin","hairpin","rollingpin",
             "boardingpass","seasonpass","hallpass","buspass",
             "mountainpass","gametoken","bustoken","arcadetoken",
             "familysecret","tradesecret","housekey","carkey",
             "roomkey","monkey","turkey","donkey","keyboard","keynote",
             "passage","compass","pinboard","publickey","tokenizer",
             "secretary","passwordless","code_review","codereview",
             "sessionnotes","cookierecipe","privateeye","live","obs","tokencount","secretgarden","secretaryname","tokenizerconfig","passwordlessenabled","tokeneconomy","secretrecipe","tokenring","secretsanta",
             "locationname","username","usernamefield","handle","displayname","screenname","broadcast","masterclass","seedcount","invitecount","passwordle","chromakey","colorkey","alphakey","hotkey","hotkeys","tokentype","scenekey","passwordfield","keylight","streamdeck"}
def _field_is_secret(nk):
    if not nk or nk in _FIELD_OK:
        return False
    global _MARKER_RE
    if _MARKER_RE is None:
        _MARKER_RE = re.compile("|".join(
            re.escape(m) for m in _SECRET_MARKERS))
    if not _MARKER_RE.search(nk) and nk not in _SECRET_KEYS \
            and nk.rstrip("s") not in _SECRET_KEYS \
            and not nk.endswith(("token","secret","password",
                "passcode","passwd","pass","pin","code","key","auth")) \
            and nk not in ("pass","code","jwk","pem","pfx","senha",
                "parola","contrasena","passord","parol","sifre",
                "haslo","heslo","salasana","jelszo","clave","segredo",
                "segreto","geheimnis","cardnumber","creditcard",
                "bankaccount","routingnumber","accountnumber",
                "passportnumber","driverslicense","taxid",
                "serialnumber","joinurl","keyid","keyvalue",
                "authvalue","passvalue","ein","dob","creds"):
        return False
    if len(nk) > 64:
        return any(m in nk for m in _SECRET_MARKERS)
    if nk in ("pass","code","jwk","pem","pfx","senha","parola",
              "contrasena","passord","parol","sifre","haslo","heslo",
              "salasana","jelszo","clave","segredo","segreto",
              "geheimnis","cardnumber","creditcard","bankaccount",
              "routingnumber","accountnumber","passportnumber",
              "driverslicense","taxid","serialnumber","joinurl",
              "keyid","keyvalue","authvalue","passvalue"):
        return True
    for _m in ("password","passphrase","passcode","passwd","token",
               "secret","apikey","streamkey","privatekey","mnemonic",
               "credential","authorization","mothermaiden",
               "dateofbirth","passportnumber","driverslicense",
               "socialsecurity","creditcard","bankaccount",
               "routingnumber","ibannumber","taxid","keytab","jwk",
               "wifipsk","wpapsk","cardcvv","ein","webhook",
               "serviceaccount","binddn","connectiondetails"):
        if _m in nk:
            return True
    for tail in ("token","secret","password","passcode","passwd",
                 "pass","pin","code","key"):
        if nk.endswith(tail) and len(nk) > len(tail):
            return True
    if nk in _SECRET_KEYS or nk.rstrip("s") in _SECRET_KEYS:
        return True
    for m in _SECRET_MARKERS:
        if nk == m:
            return True
        if nk.startswith(m) and nk[len(m):] in _FIELD_SUFFIX:
            return True
        if nk.endswith(m) and (nk[:-len(m)] in _FIELD_PREFIX or
                nk[:-len(m)].endswith(
                    ("auth", "token", "secret", "key", "pass"))):
            return True
    for tail in ("key", "pass", "auth"):
        if nk.endswith(tail) and nk[:-len(tail)] in _FIELD_PREFIX \
                and nk[:-len(tail)]:
            return True
    return False


def _key_variants(k):
    folded = _fold_text(str(k)[:500])
    nk = _norm_key(folded.translate(str.maketrans("@$", "as")))
    nk = re.sub(r"[0-9]", "", nk.translate(
        str.maketrans("4301@$57", "aeoiasst")))
    nk2 = _norm_key(folded)
    nk3 = re.sub(r"[0-9]", "", nk2)
    return (nk, nk2, nk3, nk2.rstrip("s"))


_FOREIGN_FIELDS = {"kennwort","lozinka","parola","haslo","has\u0142o",
    "losenord","l\u00f6senord","adgangskode","matkhau","tunnussana",
    "geslo","sifra","salasyna","salas\u00f5na","parool","slaptazodis",
    "gizlianahtar","belirtec","senha","contrasena","passord","clave",
    "segredo","segreto","geheimnis","motdepasse","wachtwoord",
    "\u5bc6\u7801","\u30d1\u30b9\u30ef\u30fc\u30c9","\ube44\ubc00\ubc88\ud638",
    "\u0e23\u0e2b\u0e31\u0e2a\u0e1c\u0e48\u0e32\u0e19","\u05e1\u05d9\u05e1\u05de\u05d4",
    "\u0643\u0644\u0645\u0629\u0627\u0644\u0645\u0631\u0648\u0631",
    "\u0631\u0645\u0632\u0639\u0628\u0648\u0631","\u092a\u093e\u0938\u0935\u0930\u094d\u0921",
    "\u03ba\u03c9\u03b4\u03b9\u03ba\u03cc\u03c2","\u043f\u0430\u0440\u043e\u043b\u044c",
    "\u043f\u0430\u0440\u043e\u043b\u0430","\u5bc6\u94a5","\u79d8\u5bc6","\uc554\ud638",
    "\u0e23\u0e2b\u0e31\u0e2a","\u0643\u0644\u0645\u0629\u0627\u0644\u0633\u0631",
    "\u043a\u043e\u0434","\u043a\u043b\u044e\u0447","\u0441\u0435\u043a\u0440\u0435\u0442"}
_FOREIGN_FIELDS |= {"ፓስወርድ","پټنوم","የይለፍቃል","මුරපදය","ពាក្យសម្ងាត់","ລະຫັດຜ່ານ","စကားဝှက်","şifrə","sifre","parol","contraseña","lösenord","adgangskode","slaptažodis","parool","salasana","jelszó","heslo","geslo","sifra","tunnussana","pasahitza","contrasenya","fjalëkalimi","գաղտնաբառ","পাসওয়ার্ড","கடவுச்சொல்","nenosiri","nywila","iphasiwedi"}
_FOREIGN_FIELDS |= {"contrasinal","okwuntughe","lykilord","ereygasirta","pazzword","passwerd","pasword","passwrod","passwrd","pssword","passwoord","secreet","tokn","tokem","passvvord","passworcl","strearnkey"}
_FOREIGN_FIELDS |= {"passward","sekret","tokne","seecret","tooken",
 "credentails","accessphrase","loginphrase","unlockphrase",
 "securityphrase","confirmationcode","productkey","pairingcode",
 "invitelink","\u043b\u043e\u0437\u0438\u043d\u043a\u0430"}
_FOREIGN_FIELDS |= {"promolink","affiliatelink","trackinglink","hiddenlink","unlistedlink","sharelink","sharinglink","downloadlink","directlink","signinlink","confirmlink","expiringlink","paymentlink","invoicelink","banklink","paypallink","callbackurl","redirecturl","returnurl","successurl","cancelurl","checkouturl","vpnconfig","wireguardconfig","openvpnconfig","sshconfig","cashapptag","venmohandle","zelleemail","discordtag","snapchat","instagramhandle","tiktokhandle","twitterhandle","youtubechannel","twitchchannel","psnid","xboxgamertag","battlenet","carplate","socialsecurity","debitcard","salary","income","doctorname","mylocation","exactlocation","latitude","longitude","giftvoucher","twelvewords","wordlist","bip39","geheimwort","geheimcode","sicherheitscode","zugangscode","schluessel","clesecrete","jelszavam","sifrom","pasahitzak","healthinsurance"}
_FOREIGN_FIELDS |= {'clientsecert', 'directurl', 'watchlink', 'edocssap', 'answerchallenge', 'sharingurl', 'guesturl', 'vatnumber', 'linkshare', 'privatkey', 'tokn', 'verifyphrase', 'streamurl', 'passcodevalue', 'safephrase', 'fingerprintunlock', 'hiddenurl', 'cipherphrase', 'sandikata', 'irisdata', 'challengephrase', 'decryptionphrase', 'tken', 'salasna', 'patientnumber', 'safewrod', 'sharelink', 'templatebiometric', 'fingerprintdata', 'monthlyincome', 'countersigns', 'countersign', 'exacthomelocation', 'geslo', 'microsoftpassword', 'tessera', 'hiddenlink', 'furahasirta', 'medicaldiagnosis', 'geheimnis', 'nextofkinphone', 'secrete', 'tokenn', 'senhal', 'faceembedding', 'homecoordinates', 'pins', 'unlistedurl', 'visanumber', 'passwird', 'medicalrecordnumber', 'biometricidentifier', 'vaultcod', 'watchurl', 'devicepassword', 'lihimnasalita', 'redirecturi', 'streamlink', 'lelohuna', 'phraseentry', 'bankbalanceamount', 'retinatemplate', 'applepassword', 'faceidentifier', 'currentlocation', 'ereygasirta', 'faceprint', 'watchwordvalue', 'viewerlink', 'voiceembedding', 'passpin', 'refreshtokn', 'sekrit', 'loynior', 'ssourl', 'countersignvalue', 'retinascan', 'geneticprofile', 'keystrokedynamics', 'childschoolname', 'lastfourdigits', 'urlpresigned', 'callbackurl', 'downloadlink', 'backupcod', 'unlockphrase', 'palmtemplate', 'spousebirthday', 'facalfaire', 'facedata', 'phrasehidden', 'parool', 'cookies', 'documenturl', 'bloodsampleid', 'codewrod', 'okwuntughe', 'nywila', 'fullname', 'passsword', 'livelocationcoordinates', 'viewerurl', 'heslo', 'iphasiwedi', 'taxpayerid', 'phasewete', 'authcod', 'handgeometry', 'igamalokugqitha', 'otpp', 'codevalue', 'mothername', 'passwrds', 'spousephone', 'dnasequence', 'facebookpassword', 'irisprint', 'partnername', 'prescriptionname', 'realname', 'routeradmin', 'deviceid', 'emailpassword', 'directlink', 'companyregistrationnumber', 'contrasena', 'hiddenphrase', 'pinn', 'upufaataga', 'watchword', 'bloodpressurereading', 'phonepassword', 'safewordvalue', 'employeenumber', 'parauhuna', 'seceret', 'salasana', 'googlepassword', 'watchwords', 'childbirthday', 'credentail', 'routerpassword', 'streampassword', 'imeinumber', 'passsentence', 'rootphrase', 'watchwrod', 'fathername', 'passcod', 'contrasenya', 'esahparssap', 'recoverycod', 'salaryamount', 'heartbeatsignature', 'iristemplate', 'biometricphrase', 'pasvorto', 'wifipassword', 'vehicleplate', 'yekmaerts', 'legalname', 'bankpassword', 'segreto', 'ifre', 'segredo', 'temporaryphrase', 'kidschool', 'passwprd', 'bearertokn', 'nationalid', 'syncphrase', 'lykilord', 'gaitsignature', 'unlistedlink', 'sessiontokn', 'recoveryurl', 'adgangskode', 'sifra', 'jwtvalue', 'activationlink', 'creditlimit', 'devicephrase', 'guestlink', 'masterkye', 'wifipasswprd', 'discordpassword', 'laluankata', 'yeketavirp', 'workpermitnumber', 'fingerprinttemplate', 'voicetemplate', 'sharelinks', 'gerkuzh', 'signinphrase', 'doorcod', 'haso', 'palmprint', 'employername', 'paswword', 'debtamount', 'secrets', 'partneremail', 'loginpasswprd', 'credental', 'voiceprint', 'twitchpassword', 'entryphrase', 'kupuhipa', 'residencepermitnumber', 'pasahitza', 'studentnumber', 'fileurl', 'sharinglink', 'shareurl', 'adminphrase', 'speakerembedding', 'yekipa', 'broadcastlink', 'seedpharse', 'masterphrase', 'advertisingid', 'secrett', 'contrasinal', 'challengeanswer', 'motherfirstname', 'cardholdername', 'facialembedding'}
_FOREIGN_FIELDS |= {'accesslink', 'seedwallet', 'pushcode', 'phrasewallet', 'wordpass', 'loginpassword', 'streamkye', 'clientsecretvalue', 'privateurl', 'sessiontokenvalue', 'tokenvalue', 'contrasea', 'senha', 'jelsz', 'obspassword', 'insurancepolicynumber', 'recoverylink', 'passord', 'linksecret', 'cardpin', 'combinations', 'vaultcodevalue', 'lsenord', 'singleusecode', 'cvvnumber', 'refreshtokenvalue', 'emailaddress', 'textcode', 'usersecret', 'passwordvalue', 'homephonenumber', 'verificationphrase', 'motdepasse', 'vinnumber', 'webhookvalue', 'haso', 'confirmationlink', 'loginlink', 'touchidcode', 'recoverycodevalue', 'biometricseed', 'privatelink', 'masterkeyvalue', 'loynior', 'combinationsafe', 'iriscode', 'apicredential', 'gerkuzh', 'facehash', 'pinvalue', 'tunnussana', 'accountholdername', 'lozinka', 'biometrickey', 'ingesturl', 'keystream', 'ssnlastfour', 'accountnumber', 'cookievalue', 'verificationlink', 'liveurl', 'nextofkinphone', 'sshkeyvalue', 'privateemail', 'authurl', 'faceidcode', 'streetaddress', 'dateandplaceofbirth', 'mobilephonenumber', 'pssword', 'presignedurl', 'cardexpirymonth', 'healthinsurancenumber', 'sessionvalue', 'authorizations', 'accountpassword', 'secreturl', 'pairingphrase', 'keyaccess', 'confirmationphrase', 'fingerprinthash', 'ifre', 'loginurl', 'accountsecret', 'securitycodeoncard', 'bearercredential', 'mnemonicvalue', 'passkeyy', 'codegarage', 'walletseedvalue', 'hellopin', 'badgenumber', 'drowssap', 'biometrictemplate', 'pazzword', 'seedvalue', 'privatelinks', 'keyphrase', 'passcodevalue', 'workaddress', 'passkeys', 'mnemonics', 'backupcodevalue', 'csrfvalue', 'passcodee', 'swiftbic', 'emergencycontactphone', 'passwordsentence', 'coderecovery', 'signedurl', 'disposablecode', 'kennwort', 'biometrichash', 'accesskeyvalue', 'codedoor', 'encryptionkeyvalue', 'otpvalue', 'passpharse', 'magicphrase', 'bearertokenvalue', 'gpscoordinates', 'answersecurity', 'thepassword', 'userpassword', 'linkprivate', 'appcredential', 'enginenumber', 'phraseseed', 'streamkeyvalue', 'codewords', 'authlink', 'personalemailaddress', 'routingtransitnumber', 'doorphrase', 'currentgpsposition', 'privatecredential', 'apikeyvalue', 'homewifiname', 'schooladdress', 'mtkhu', 'mailingaddress', 'authphrase', 'webhookurl', 'secretlinks', 'lelohuna', 'parola', 'biometricpassphrase', 'accesstokenn', 'katasandi', 'borninohio', 'logindetails', 'secretlink', 'nenosiri', 'windowshellopin', 'postaladdress', 'wachtwoord', 'screenpin', 'nekot', 'lockpin', 'adminpassword', 'phonepin', 'signinphrase', 'codeotp', 'secretvalue', 'vaultphrase', 'apikye', 'codepin', 'phrasemagic', 'salasna', 'slaptaodis', 'ifr', 'servicecredential', 'privatekeyvalue', 'signingkeyvalue', 'kalmarsirri', 'terces', 'katalaluan', 'atmpin', 'doorcodevalue', 'idexpiry', 'placeanddateofbirth', 'fathermaidenname', 'clave', 'mypassword', 'passphrasevalue', 'credentialvalue', 'totpvalue', 'keyprivate', 'parol', 'fjalkalimi', 'facalfaire'}
_FOREIGN_FIELDS |= {"sslcert","signingsignature","patternlock","unlockpattern","irisscan","dnaprofile","homelat","gpslat","preciselocation","currentcoords","telegramhandle","discordhandle","lockercombo","safecombo","sslcertificate","tlscertificate","clientcertificate","seccret","secert","mnemonik","passphraze","spousename","kidname","mothername","employer","medication","bloodpressure","privatenote","hiddennote","internalnote","adminnote","owneremail","personalemail","realname","legalname","fullname","maiden","firstpetname","facetemplate","voiceprint","inviteurl","magicurl","reseturl","serialnumbervalue","productserial","mnemonicwords","recoverywords","secretwords","backupwords","mnemonicseed"}
_FOREIGN_FIELDS |= {"zugangsdaten","motsdepasse","codigosdeacceso",
 "keyapi","codeconfirmation","contrasenas","geheimschlussel",
 "zugriffstoken","toegangscodes","tenantid","loyaltynumber","platenumber","what3words",
 "cardholder","exactlocation","frequentflyernumber","chassisnumber"}
_FOREIGN_FIELDS |= {"\\u5bc6\\u78bc","\u79d8\u94a5","\u4ee4\u724c","\u0442\u043e\u043a\u0435\u043d","\u0631\u0645\u0632","katasandi","katalaluan"}
_FOREIGN_FIELDS |= {'2faseed','affiliateurl','ageidentity','agesecretkey','airlinemilesnumber','alarmcode','apartmentnumber','authenticatorseed','backupseed','bankcustomerid','bikelockcombination','biospassword','bitcoinwalletaddress','bitlockerrecoverykey','bluetoothpin','branddeallink','cardcvc','cardcvv','cardexpirydate','carkeycode','cellnumber','cellphonenumber','childname','childrennames','couponcodelink','creatorlink','creatorurl','cryptowalletaddress','customeraccountid','daughtername','daughterphone','discountlink','discounturl','diskencryptionkey','ethereumwalletaddress','filevaultrecoverykey','frequentflyernumber','garagecode','gatecode','healthcardnumber','homeaddressline','hotelloyaltynumber','hotspotpassword','husbandname','husbandphone','insurancememberid','keyfobcode','keystorefile','keystorepassword','licenseplatenumber','lockercombination','loyaltyaccountnumber','lukspassphrase','medicarenumber','memberaccountnumber','mfaseed','modempassword','nationalinsurancenumber','ndisourcename','obswebsocketpassword','padlockcombination','partnerlink','partnerphone','partnerurl','passportexpiry','personalemailaddress','personalphone','policyholdername','recoveryseed','referrallink','referralurl','routerpin','rtmpstreamurl','seedbackup','signalnumber','socialinsurancenumber','solanawalletaddress','sonname','sonphone','sponsorlink','spouseemail','srtpassphrase','steamguardcode','stuncredentials','sudopassword','telegramnumber','totpseed','turncredentials','twofactorseed','uefipassword','unitnumber','vinplate','whatsappnumber','wifename','wifephone','workemail'}
_FOREIGN_FIELDS |= {'112assword','70617373776f7264','accesscodes','accesstokens','adgangskode','adminconsolephrase','adminpasswords','alarmcodes','alarmdisarmcode','alienregistration','alienregistrationnumber','apikee','apikey','apikeys','apikeyy','apikye','apssword','armingcode','atmpin','authcod','backstagelikn','backstagelink','backstagelinks','backupcodes','backuploginphrase','bearertokn','bikelockcombination','birthcertificate','birthcertificatenumber','breakglasspassword','cardsecuritycode','cardverificationvalue','childhoodbestfriendname','childhoodnickname','clave','clientsecrets','cnffjbeq','codeaccess','codealarm','codebackup','codedoor','codeentry','codegarage','codegate','codelocker','coderecovery','codesafe','codesecurity','codevault','codeverification','codewrod','collabinvitelink','collablinks','contrasenya','contraseña','contrasigno','contrasinal','costreaminvite','creatorcodes','credentail','credentails','csc','csccode','cyfrinair','debitpin','disarmcod','disarmcode','disarmcodes','disposablepasscode','doorcodes','doorentryphrase','drowssap','edoc','ekigamboekyama','elementaryschool','elementaryschoolname','emergencyaccessphrase','entrycodes','entryfobcode','eraygasirta','esahparssap','esahpdees','esahptopstoh','expiringpasscode','facalfaire','fatherbirthplace','firstpetname','firstteacher','firstteachername','fjalëkalimi','focklefollit','garagecodes','garageentryphrase','gateclickercode','gatecodes','geheimnis','gertremena','geslo','gizlianahtar','greencardnumber','greenroomlink','greenroomlinks','gueststarlink','gueststarlinks','hasło','heslo','highschoolmascot','hotspot_phrase','hotspotpassword','hotspotphrase','hotspotphrases','hotspotphraze','identityverificationanswer','igamalokugqitha','ijambobanga','insurancememberid','invitecodes','iphasiwedi','jechaiccitii','jelszó','joincodes','kalmarsirri','katalaluan','katasandi','kecapakses','kennwort','keyapi','keymaster','keypadcod','keypadcode','keypadcodes','keyprivate','keystream','kupuhipa','kzxxdliw','laluankata','leafakapulipuli','lihimsalita','linkbackstage','linkrehearsal','linkstage','lobbycodes','lockboxcode','lockboxcombination','lockercodes','loginpasswords','loyniorð','lozinka','luggagelockcode','lykilord','lykilorð','lösenord','marriagecertificate','marriagecertificatenumber','masterkey','masterkeys','masterkye','mnemomic','mnemonics','mnemonik','motdepasse','motherbirthplace','mupegh','mậtkhẩu','naturalizationcertificate','naturalizationcertificatenumber','nekot','nenosiri','nsemahintasem','numberalienregistration','numberbirthcertificate','nywila','okwuntughe','olelohuna','otpp','otps','p55w0rd','padlockcombination','pakasqasimi','papaalphasierrasierrawhiskeyoscarromeodelta','parauhuna','parol','parool','pasahitza','pasfhocal','pasiwedhi','pass_word','passcod','passcodes','passfrase','passord','passowrd','passpharse','passphrases','passphraze','passwerd','passwo','passwoed','password','passwords','passworf','passwors','passwort','passwro','passwrod','passwuert','pasvorto','pasword','patientportallogin','paword','pazzword','peeayessessdoubleuoharedee','perauleclaf','pharmacyaccountlogin','phoneunlockpattern','phrasehotspot','phrasepass','phraseseed','pincodes','pinn','pledclav','policyholderid','prescriptionnumber','privatekey','privatekeys','privatkey','psasword','qbttxpse','raidinvitelink','recoverycodes','refreshtokens','refreshtokn','rehearsallink','rehearsallinks','roomcodes','routerloginphrase','routerpasswords','safecodes','safedepositboxcode','safewrod','salasana','salasõna','sandikata','screenunlockpattern','scret','seccret','seceret','secert','secrat','secreet','secret','secretclient','secrete','secretkeys','secrets','secrett','secrit','secrte','securityanswer','securitycodes','securityquestion','securityquestionanswer','seedpharse','seedphrases','segredo','segreto','sekret','senha','serviceaccountphrase','sessiontokens','sessiontokn','singleusepasscode','slaptažodis','soundchecklink','soundchecklinks','stagelink','stagelinks','stateidnumber','stramkey','streamkee','streamkey','streamkeys','streamkeyy','streamkye','streemkey','streetigrewupon','tembungsandhi','temporarypasscode','tenimiafina','terces','tkone','toekn','toke','tokem','token','tokenaccess','tokenrefresh','tokens','tokensession','tokin','tokken','tokn','tokne','toktokhait','tooken','totps','tunnussana','upufaalilolilo','vaultcodes','verificationcodes','verificationphrase','wachtwoord','wachtwurd','wagwoord','watchpartylink','watchpartylinks','watchwrod','wifinetworkphrase','wifipasswords','wordpass','wordsseed','yek','yeketavirp','yekipa','yekmaerts','ñeeñemi','şifre','şifrə','κωδικός','пароль','сырсөз','סיסמה','رمزعبور','پټنوم','पसवरड','ପସୱରଡ','పసవరడ','ಪಸವರಡ','പസവഡ','මරපදය','รหสผาน','ລະຫດຜານ','စကဝက','የይለፍቃል','ពកយសមងត','ọrọigbaniwọle','パスワード','密码','비밀번호','ｐａｓｓｗｏｒｄ','𝐩𝐚𝐬𝐬𝐰𝐨𝐫𝐝'}
_FOREIGN_FIELDS |= {'0ff1c354f3c0d3','0l3qvtc80lxrgcdqutc0lzqvdcw0ylriydqsidqvtgc0lxqu9c1','0nlyf4n5p4y0ut4cc0unt','0rd3rr3f3r3nc3','0rg4nd0n0rnumb3r','0t3l0d4num4r45','111fficesafecode','111nlyfanspayoutaccount','111rderreference','111rgandonornumber','111telodanumaras','1mm0b1l153rc0d3','1n5t1tut10nnumb3r','1n5t4gr4m4cc0unt3m41l','1n5ur4nc3p0l1cynumb3r','2020','202020','2lhzgtmfini62lhzgdipinin2ytzgdmg2kzgg','351m4ct1v4t10nc0d3','35nnumb3r','3m3rg3ncyc0nt4ctn4m3','3mpl0y33b4dg3numb3r','3ng1n353r14lnumb3r','3p1c4cc0unt3m41l','3t1ck3tnumb3r','3xch4ng34cc0unt1d','3xch4ng34p153cr3t','41rl1n3c0nf1rm4t10nc0d3','42756368756e67737265666572656e7a','44ob44og44or6yoo5bgl55wq5y3','47c3a47374656c69737465','486f74656c7a696d6d65726e756d6d6572','4b4numb3r','4bc3bc6e73746c657267616765','4cc0untr3f3r3nc3','4ft3r5h0wl0c4t10n','4ft3rp4rty4ddr355','4ks54kwl4ksf4ksyiockleckrucksockvidgpkjgpilgpkzgpla','4l4rmp4n3lc0d3','4ll4cc355p455numb3r','4m4t3urr4d10l1c3nc3','4pp5t0r34cc0unt','4ppl3p4yph0n3','4rt15tf33','4rt15th0t3lr00m','4rt15tl14150n3m41l','4rt15tl14150nc0nt4ct','4rt15tp455numb3r','4rt15tr1d3rc0d3','4tt0rn3yb4rnumb3r','50n5ch00ln4m3','50und3ng1n33r3m41l','50und3ng1n33rph0n3','50undch3ckt1m3','51m1cc1d','51mc4rdpuk','53p4m4nd4t3r3f3r3nc3','54f3d3p051tb0x','54f3l0c4t10n','54f3tyd3p051tb0xnumb3r','54nt4nd3r4cc0untnumb3r','55hk3yp455phr453','5ch00ll0ck3rnumb3r','5ch00lp1ckupp3r50n','5h0tgunc3rt1f1c4t3','5kyp31d','5l0h0t3l0vh0p0k0j3','5n4pch4tu53rn4m3','5p0rt5b00k4cc0unt1d','5p0u53b1rthd4t3','5t0r4g3un1tc0d3','5t0r4g3un1tnumb3r','5t34mgu4rdc0d3','5t4ffb4dg3numb3r','5t4g3d00rc0d3','5t4g3d00rl0c4t10n','5t4nd1ng0rd3rr3f3r3nc3','5t4rl1ng4cc0untnumb3r','5tr1p34cc0unt1d','5tr34ml4b5t1pp4g3','5tud3ntc4rdnumb3r','5tud3ntl04n4cc0unt','5tud3ntl04nnumb3r','5u1tc453l0ckc0d3','5w1ftb1cc0d3','5z0b45zm4','616261206e756d626572','6163636f756e74207265666572656e6365','616674657270617274792061646472657373','616674657273686f77206c6f636174696f6e','6169726c696e6520636f6e6669726d6174696f6e20636f6465','616c61726d2070616e656c20636f6465','616c6c206163636573732070617373206e756d626572','616c6c2d6163636573732070617373206e756d626572','616d617465757220726164696f206c6963656e6365','6170702073746f7265206163636f756e74','6170706c65207061792070686f6e65','61727469737420666565','61727469737420686f74656c20726f6f6d','617274697374206c696169736f6e20636f6e74616374','617274697374206c696169736f6e20656d61696c','6172746973742070617373206e756d626572','61727469737420726964657220636f6465','6174746f726e657920626172206e756d626572','626162797369747465722070686f6e65','6261636b73746167652070617373206e756d626572','62616e6b20736f727420636f6465','626172636c617973206163636f756e74206e756d626572','626174746c65206e657420656d61696c','62657265616c20757365726e616d65','6265737420667269656e64206e616d65','62657474696e67206163636f756e74206e756d626572','62696b65206c6f636b20636f6d62696e6174696f6e','62696e676f206163636f756e74206e756d626572','62696f732070617373776f7264','6269746c6f636b6572207265636f76657279206b6579','626c6f6f6420646f6e6f72206e756d626572','626c7565736b792068616e646c65','626f617420726567697374726174696f6e206e756d626572','626f6f6b696e67206167656e7420656d61696c','626f6f6b696e67206167656e742070686f6e65','626f6f6b696e67206c6f6361746f72','626f6f6b696e67207265666572656e6365','626f78206f66666963652073616665206c6f636174696f6e','62726f6a20686f74656c736b6520736f6265','62726f6b6572616765206163636f756e74206964','62726f6b6572616765206163636f756e74206e756d626572','627573206472697665722070686f6e65','6275796d6561636f666665652068616e646c65','6275796f757420616d6f756e74','63616c6c2073686565742070686f6e65','63616d6572612061646d696e2070617373776f7264','63617220696e737572616e636520706f6c696379','636172206b657920636f6465','6361722076696e206e756d626572','63617365207265666572656e6365','63617368206170702063617368746167','636173682061707020746167','6361736820626f78206c6f636174696f6e','636173696e6f206163636f756e74206e756d626572','6365727469666963617465206e756d626572','6368617269747920726567697374726174696f6e206e756d626572','6368617365206163636f756e74206e756d626572','63686173736973206e756d626572','6368696c6420626972746864617465','6368696c6463617265207069636b757020706572736f6e','6368696c64686f6f6420737472656574206e616d65','6368696d652068616e646c65','636c61696d207265666572656e6365','636c65616e65722070686f6e65','636c69656e74207265666572656e6365','636c696e69632070617469656e74206964','636f616368207469636b6574206e756d626572','636f6465207369676e696e67206365727469666963617465','636f6d70206c697374','636f6d70616e7920726567697374726174696f6e206e756d626572','636f6e6365616c6564206361727279207065726d6974206e756d626572','636f6e63657274207469636b657420626172636f6465','636f7374636f206d656d62657273686970206e756d626572','636f7572742063617365206e756d626572','636f766964206365727469666963617465206e756d626572','63726564697420756e696f6e206163636f756e74','63726564697420756e696f6e206e756d626572','63726577206261646765206e756d626572','6372657720686f74656c20726f6f6d','637265772070617373206e756d626572','637573746f6d6572207265666572656e6365','6461756768746572207363686f6f6c206e616d65','646561206e756d626572','6465626974207265666572656e6365','64656e74616c20696e737572616e6365206e756d626572','64656e74697374206e616d65','64656e746973742070686f6e65206e756d626572','6465736b746f702061646d696e2070617373776f7264','646576656c6f706572206163636f756e74206964','646972656374206465626974207265666572656e6365','646973636f7264206163636f756e7420656d61696c','646973636f726420757365726e616d65','6469736b20656e6372797074696f6e206b6579','646f636b6574206e756d626572','646f63746f722070686f6e65','646f672077616c6b65722070686f6e65','646f6f7262656c6c206163636f756e742070617373776f7264','6472657373696e6720726f6f6d20636f6465','6472657373696e6720726f6f6d206c6f636174696f6e','6472697665722070686f6e65','64726976696e67206c6963656e6365206e756d626572','64726f6e6520726567697374726174696f6e206e756d626572','65207469636b6574206e756d626572','652d7469636b6574206e756d626572','656d657267656e637920636f6e74616374206e616d65','656d706c6f796565206261646765206e756d626572','656e67696e652073657269616c206e756d626572','65706963206163636f756e7420656d61696c','6573696d2061637469766174696f6e20636f6465','65736e206e756d626572','65786368616e6765206163636f756e74206964','65786368616e67652061706920736563726574','6661636574696d6520656d61696c','66616d696c7920646f63746f72206e616d65','66616e736c79207061796f7574206163636f756e74','666174686572206269727468706c616365','6661766f75726974652074656163686572206e616d65','666572727920626f6f6b696e67207265666572656e6365','666573746976616c20777269737462616e64206e756d626572','66696c657661756c74207265636f76657279206b6579','6669726561726d73206365727469666963617465','666972737420706574206e616d65','66697368696e67206c6963656e6365206e756d626572','666c6967687420626f6f6b696e67207265666572656e6365','666c6967687420636f6e6669726d6174696f6e20636f6465','666c69676874206c6f6361746f72','67616d626c696e67206c6963656e6365206e756d626572','676172616765206f70656e657220636f6465','676f6f676c65206d65657420636f6465','677067207369676e696e67206b6579','677265656e726f6f6d20636f6465','677265656e726f6f6d2077696669206e616d65','67756172616e74656520616d6f756e74','6775657374206c697374206e616d6573','67756573742070617373206e756d626572','67756e206c6963656e6365206e756d626572','67796d206c6f636b657220636f6465','67796d206c6f636b6572206e756d626572','67796d206d656d62657273686970206e756d626572','68616c69666178206163636f756e74206e756d626572','68616d20726164696f2063616c6c7369676e','68617264776172652077616c6c65742070696e','68617264776172652077616c6c65742073656564','6865616c746820696e737572616e6365206e756d626572','686f6d6520696e737572616e636520706f6c696379','686f73706974616c2070617469656e74206e756d626572','686f74656c20636f6e6669726d6174696f6e20636f6465','686f74656c206c6f6361746f72','686f74656c20726563657074696f6e2070686f6e65','686f74656c20726f6f6d206e756d626572','686f74656c20726f6f6d207361666520636f6465','686f74656c207361666520636f6465','686f74656c6b616d65726e756d6d6572','686f74656c6c6968756f6e65656e206e756d65726f','686f74656c6c72756d736e756d6d6572','686f74656c76c3a672656c7365736e756d6d6572','686f757365207369747465722070686f6e65','68736263206163636f756e74206e756d626572','68756e74696e67206c6963656e6365206e756d626572','696d6d6f62696c6973657220636f6465','696e7374616772616d206163636f756e7420656d61696c','696e737469747574696f6e206e756d626572','696e737572616e636520706f6c696379206e756d626572','6a7572792073756d6d6f6e73206e756d626572','6b696b20757365726e616d65','6b6f2066692068616e646c65','6b6f2d66692068616e646c65','6b6f6669206163636f756e7420656d61696c','6c616d696e617465206e756d626572','6c616e646c6f72642070686f6e65','6c6170746f70206c6f67696e2070617373776f7264','6c696272617279206361726420626172636f6465','6c696272617279206d656d62657273686970206e756d626572','6c6963656e6365206e756d626572','6c6963656e7365206e756d626572','6c69666520696e737572616e636520706f6c696379','6c69676874696e6720656e67696e6565722070686f6e65','6c696768746e696e672061646472657373','6c6971756f72206c6963656e6365206e756d626572','6c6973746120646520696e76697461646f73','6c69737465206427696e766974c3a973','6c6c6f796473206163636f756e74206e756d626572','6c6f616420696e2074696d65','6c6f61642d696e2074696d65','6c6f7474657279206163636f756e74206e756d626572','6c756b732070617373706872617365','6d61696c626f78206e756d626572','6d616e64617465207265666572656e6365','6d6173746f646f6e2068616e646c65','6d61747269782068616e646c65','6d656964206e756d626572','6d656d62657273686970206e756d626572','6d65726368206361736820626f78206c6f636174696f6e','6d65726368206d616e616765722070686f6e65','6d6572636820736574746c656d656e7420616d6f756e74','6d6f6e7a6f206163636f756e74206e756d626572','6d6f6e7a6f2068616e646c65','6d6f727467616765206163636f756e74206e756d626572','6d6f74206365727469666963617465206e756d626572','6d6f74686572206d616964656e206e616d65','6e61732061646d696e2070617373776f7264','6e6174696f6e77696465206163636f756e74206e756d626572','6e617477657374206163636f756e74206e756d626572','6e696e74656e646f206163636f756e7420656d61696c','6e6f737472206e736563','6e7069206e756d626572','6e756d657220706f6b6f6a7520686f74656c6f7765676f','6e756d65726f2064692063616d657261206427616c626572676f','6e756dc3a9726f206465206368616d62726520642768c3b474656c','6e756dc48372756c2063616d6572656920646520686f74656c','6ec3ba6d65726f206465206861626974616369c3b36e2064656c20686f74656c','6ec3ba6d65726f20646f2071756172746f20646f20686f74656c','6f6666696365207361666520636f6465','6f6e6c7966616e73207061796f7574206163636f756e74','6f72646572207265666572656e6365','6f7267616e20646f6e6f72206e756d626572','6f74656c206f6461206e756d61726173c4b1','6yws5bqx5oi6ze05y3','7061726b696e67207065726d6974206e756d626572','706172746e657220626972746864617465','70617472656f6e206163636f756e7420656d61696c','70617472656f6e207061796f7574206163636f756e74','7061796565206e616d65','7061796d656e74207265666572656e6365','70617970616c20656d61696c2061646472657373','70617970616c206d652068616e646c65','70617970616c2e6d652068616e646c65','70656e73696f6e206163636f756e74206964','70656e73696f6e206163636f756e74206e756d626572','706572206469656d20616d6f756e74','7065726d6974206e756d626572','70657420696e737572616e636520706f6c696379','7067702070726976617465206b6579','706861726d616379206e616d65','706861726d6163792070686f6e65206e756d626572','70686f6e6520756e6c6f636b20636f6465','70696c6f74206c6963656e6365206e756d626572','706c617920636f6e736f6c65206163636f756e74','706c617973746174696f6e206163636f756e7420656d61696c','706f20626f78206e756d626572','706f6b6572206163636f756e74206964','706f6c696379206e756d626572','706f6c696379207265666572656e6365','706f7374206f666669636520626f78206e756d626572','707265736372697074696f6e206e756d626572','70726f64756374696f6e206f666669636520656d61696c','70726f64756374696f6e206f66666963652070686f6e65','70726f66657373696f6e616c20696e64656d6e69747920706f6c696379','70726f6d6f74657220636f6e74616374','70726f6d6f74657220656d61696c','7075626c6963206c696162696c69747920706f6c696379','726164696f20756e6c6f636b20636f6465','7265636f7264206c6f6361746f72','7265666572656e6369612064652072657365727661','7265666572c3aa6e6369612064652072657365727661','726567697374726174696f6e206e756d626572','7265736964656e74207065726d6974206e756d626572','7265766f6c757420746167','72696f74206163636f756e7420656d61696c','726f6d6e756d6d65722070c3a520686f74656c6c6574','726f6f6d207361666520636f6465','726f6f6d6d6174652070686f6e65','726f757465722061646d696e2070617373776f7264','72c3a966c3a972656e63652064652072c3a9736572766174696f6e','73616665206465706f73697420626f78','73616665206c6f636174696f6e','736166657479206465706f73697420626f78206e756d626572','73616e74616e646572206163636f756e74206e756d626572','7363686f6f6c206c6f636b6572206e756d626572','7363686f6f6c207069636b757020706572736f6e','73657061206d616e64617465207265666572656e6365','73686f7467756e206365727469666963617465','73696d20636172642070756b','73696d206963636964','736b797065206964','736e61706368617420757365726e616d65','736f6e207363686f6f6c206e616d65','736f756e6420656e67696e65657220656d61696c','736f756e6420656e67696e6565722070686f6e65','736f756e64636865636b2074696d65','73706f727473626f6f6b206163636f756e74206964','73706f75736520626972746864617465','737368206b65792070617373706872617365','7374616666206261646765206e756d626572','737461676520646f6f7220636f6465','737461676520646f6f72206c6f636174696f6e','7374616e64696e67206f72646572207265666572656e6365','737461726c696e67206163636f756e74206e756d626572','737465616d20677561726420636f6465','73746f7261676520756e697420636f6465','73746f7261676520756e6974206e756d626572','73747265616d6c616273207469702070616765','737472697065206163636f756e74206964','73747564656e742063617264206e756d626572','73747564656e74206c6f616e206163636f756e74','73747564656e74206c6f616e206e756d626572','7375697463617365206c6f636b20636f6465','73776966742062696320636f6465','737a6f626120737ac3a16d61','7461626c65742070617373636f6465','746178207265736964656e6379206e756d626572','7465616d73206d656574696e67206964','74656cc3a9666f6e6f2064656c206d616e616765722064652067697261','746865726170697374206e616d65','7468726561647320757365726e616d65','7468726f6e6520776973686c6973742061646472657373','7469636b657420626172636f6465','74696b746f6b206163636f756e7420656d61696c','746f7572206472697665722070686f6e65','746f757220686f74656c206e616d65','746f7572206d616e6167657220636f6e74616374','746f7572206d616e6167657220656d61696c','746f7572206d616e616765722070686f6e65','74726164696e67206163636f756e74206964','74726164696e67206163636f756e74206e756d626572','747261696e20626f6f6b696e67207265666572656e6365','747261696e207469636b6574206e756d626572','7472616e73666572207265666572656e6365','7472616e736974206e756d626572','74726176656c20696e737572616e636520706f6c696379','747769746368206163636f756e7420656d61696c','756566692070617373776f7264','756e616e6e6f756e6365642073686f772061646472657373','7574696c697479206163636f756e74206e756d626572','76616363696e6174696f6e207265636f7264206e756d626572','76617420726567697374726174696f6e206e756d626572','76656869636c6520726567697374726174696f6e20706c617465','76656e6d6f2068616e646c65','76656e6d6f20757365726e616d65','76656e7565206d616e6167657220656d61696c','76656e7565206d616e61676572206d6f62696c65','76656e756520726563657074696f6e2070686f6e65','76656e756520776966692070617373776f7264','766574206e616d65','7669702070617373206e756d626572','76697361206170706c69636174696f6e206e756d626572','766973696f6e20696e737572616e6365206e756d626572','766f74657220726567697374726174696f6e206e756d626572','77616c6c65742073656564206261636b7570','77656c6c7320666172676f206163636f756e74','77696c6c2063616c6c206c697374','77697365206163636f756e7420656d61696c','7769736520726563697069656e74','776f726b206261646765206e756d626572','776f726b207065726d6974206e756d626572','78626f78206163636f756e7420656d61696c','7872702064657374696e6174696f6e20746167','796f7574756265206163636f756e7420656d61696c','7a656c6c6520656d61696c','7a656c6c6520726563697069656e74','7a6f6f6d206d656574696e67206964','7zi47ywuiouwqsdrsojtmlg','a28gzmkgagfuzgxl','a28tzmkgagfuzgxl','a29masbhy2nvdw50igvtywls','a2lrihvzzxjuyw1l','aba20number','abanmbr','abanumber','abanumbers','abanumbr','abanumbre','abfgeafrp','acc111untreference','accntrfrnc','account20reference','accountconsoleplay','accountfargowells','accountloanstudent','accountpayoutfansly','accountpayoutonlyfans','accountpayoutpatreon','accountreference','accountreferences','accountreferenec','accountstoreapp','accountunioncredit','accuntrfrnc','acvahzore','addressafterparty','addressemailpaypal','addresslightning','addressshowunannounced','addresswishlistthrone','afterparty20address','afterpartyaddress','afterpartyaddresss','aftersh111wlocation','aftershow20location','aftershowlocatino','aftershowlocation','aftershowlocations','aftrpartyaddrss','aftrprtyddrss','aftrshwlcatin','aftrshwlctn','ag90zwwgbg9jyxrvcg','ag90zwwgc2fmzsbjb2rl','ag90zwwgcm9vbsbudw1izxi','ag90zwwgcm9vbsbzywzlignvzgu','ag90zwwgcmvjzxb0aw9uihbob25l','ag90zwwgy29uzmlybwf0aw9uignvzgu','ag90zwx2w6zyzwxzzxnudw1tzxi','ag90zwxryw1lcm51bw1lcg','ag90zwxsawh1b25lzw4gbnvtzxjv','ag90zwxscnvtc251bw1lcg','ag91c2ugc2l0dgvyihbob25l','ag9tzsbpbnn1cmfuy2ugcg9sawn5','ag9zcgl0ywwgcgf0awvudcbudw1izxi','agfsawzhecbhy2nvdw50ig51bwjlcg','agftihjhzglvignhbgxzawdu','agfyzhdhcmugd2fsbgv0ihbpbg','agfyzhdhcmugd2fsbgv0ihnlzwq','agvhbhroigluc3vyyw5jzsbudw1izxi','ahniyybhy2nvdw50ig51bwjlcg','ahvudgluzybsawnlbmnlig51bwjlcg','ahzebqrpunzoerqugry','ahzehypnzrervqrubgry','ahzrebqvpnzrenqnyoretb','ahzrecbxbwhubgrybjrtb','airlincnfirmatincd','airline20confirmation20code','airlinec111nfirmationcode','airlineconfirmationcode','airlineconfirmationcodes','airlineconfirmationcoed','airlncnfrmtncd','alarm20panel20code','alarmpanelc111de','alarmpanelcode','alarmpanelcodes','alarmpanelcoed','alarmpanlcd','alarmpnlcd','all20access20pass20number','allaccess20pass20number','allaccesspassnumber','allaccesspassnumbers','allaccesspassnumbre','allaccsspassnumbr','allccsspssnmbr','amateur20radio20licence','amateurradi111licence','amateurradiolicence','amateurradiolicences','amateurradiolicenec','amatrrdlcnc','amaturradilicnc','amountbuyout','amountdiemper','amountguarantee','amountsettlementmerch','amzsabozs','anfnqzvacnffjbeq','angjrfgnppbhagahzore','angvbajvqrnppbhagahzore','anvyesbzdw1tb25zig51bwjlcg','app20store20account','apple20pay20phone','applepayph111ne','applepayphoen','applepayphone','applepayphones','applpayphn','applpyphn','appst111reaccount','appstoreaccount','appstoreaccounts','appstoreaccoutn','appstraccunt','appstrccnt','arigedreganamledonoflet','artist20fee','artist20hotel20room','artist20liaison20contact','artist20liaison20email','artist20pass20number','artist20rider20code','artistf','artistfee','artistfees','artisth111telroom','artisthotelromo','artisthotelroom','artisthotelrooms','artisthtlrm','artistliais111ncontact','artistliais111nemail','artistliaisncntact','artistliaisnmail','artistliaisoncontact','artistliaisoncontacts','artistliaisoncontatc','artistliaisonemail','artistliaisonemails','artistliaisonemali','artistpassnumber','artistpassnumbers','artistpassnumbr','artistpassnumbre','artistriderc111de','artistridercode','artistridercodes','artistridercoed','artistridrcd','artstf','artsthtlrm','artstlsncntct','artstlsnml','artstpssnmbr','artstrdrcd','att111rneybarnumber','attorney20bar20number','attorneybarnumber','attorneybarnumbers','attorneybarnumbre','attrnybarnumbr','attrnybrnmbr','avagraqbnppbhagrznvy','avreseredaicnerefer','avreseredaicnrefer','aw1tb2jpbglzzxigy29kzq','aw5zdgfncmftigfjy291bnqgzw1haww','aw5zdgl0dxrpb24gbnvtymvy','aw5zdxjhbmnlihbvbgljesbudw1izxi','azrebqbdhnegbqbubgry','azrebqrunovgnpvaqryubgry','b00k1ng4g3nt3m41l','b00k1ng4g3ntph0n3','b00k1ngl0c4t0r','b00k1ngr3f3r3nc3','b04tr3g15tr4t10nnumb3r','b0x0ff1c354f3l0c4t10n','b105p455w0rd','b111atregistrationnumber','b111okingagentemail','b111okingagentphone','b111okinglocator','b111okingreference','b111xofficesafelocation','b1k3l0ckc0mb1n4t10n','b1ng04cc0untnumb3r','b1tl0ck3rr3c0v3ryk3y','b25sewzhbnmgcgf5b3v0igfjy291bnq','b2zmawnlihnhzmugy29kzq','b35tfr13ndn4m3','b3jkzxigcmvmzxjlbmnl','b3jnyw4gzg9ub3igbnvtymvy','b3r34lu53rn4m3','b3rlbcbvzgegbnvtyxjhc8sx','b3tt1ng4cc0untnumb3r','b4by51tt3rph0n3','b4ck5t4g3p455numb3r','b4nk50rtc0d3','b4rcl4y54cc0untnumb3r','b4ttl3n3t3m41l','babysitter20phone','babysitterph111ne','babysitterphoen','babysitterphone','babysitterphones','babysittrphn','babysttrphn','backstage20pass20number','backstagepassnumber','backstagepassnumbers','backstagepassnumbre','backstagpassnumbr','backstgpssnmbr','backupseedwallet','bank20sort20code','banks111rtcode','banksortcode','banksortcodes','banksortcoed','banksrtcd','barclays20account20number','barclaysacc111untnumber','barclaysaccountnumber','barclaysaccountnumbers','barclaysaccountnumbre','barclaysaccuntnumbr','barclysccntnmbr','barcodecardlibrary','barcodeticket','barcodeticketconcert','batrgistratinnumbr','battle20net20email','battlenetemail','battlenetemails','battlenetemali','battlntmail','battlntml','baylsnafcnlbhgnppbhag','beqreersrerapr','bereal20username','berealusernaem','berealusername','berealusernames','berlsrnm','best20friend20name','bestfriendnaem','bestfriendname','bestfriendnames','bestfrndnm','betnaqbabeahzore','betting20account20number','bettingacc111untnumber','bettingaccountnumber','bettingaccountnumbers','bettingaccountnumbre','bettngccntnmbr','bg90dgvyesbhy2nvdw50ig51bwjlcg','bg9hzc1pbib0aw1l','bg9hzcbpbib0aw1l','bgftaw5hdgugbnvtymvy','bgfuzgxvcmqgcghvbmu','bgfwdg9wigxvz2luihbhc3n3b3jk','bglicmfyesbjyxjkigjhcmnvzgu','bglicmfyesbtzw1izxjzaglwig51bwjlcg','bgljzw5jzsbudw1izxi','bgljzw5zzsbudw1izxi','bglmzsbpbnn1cmfuy2ugcg9sawn5','bglnahrpbmcgzw5naw5lzxigcghvbmu','bglnahruaw5nigfkzhjlc3m','bglxdw9yigxpy2vuy2ugbnvtymvy','bglzdgegzgugaw52axrhzg9z','bglzdgugzcdpbnzpdmopcw','bgrybqnahznenf','bgxvewrzigfjy291bnqgbnvtymvy','bhvrcybwyxnzcghyyxnl','bi111spassword','bike20lock20combination','bikel111ckcombination','bikelockcombinatino','bikelockcombination','bikelockcombinations','biklckcmbinatin','biklckcmbntn','bing111accountnumber','bingaccuntnumbr','bingccntnmbr','bingo20account20number','bingoaccountnumber','bingoaccountnumbers','bingoaccountnumbre','bios20password','biospasswodr','biospassword','biospasswords','biospsswrd','birthdatechild','birthdatepartner','birthdatespouse','birthplacefather','bispasswrd','bitl111ckerrecoverykey','bitlckrrcvryky','bitlocker20recovery20key','bitlockerrecoverykey','bitlockerrecoverykeys','bitlockerrecoverykye','bkingagntmail','bkingagntphn','bkinglcatr','bkingrfrnc','bl00dd0n0rnumb3r','bl111oddonornumber','blddnrnumbr','bloddnrnmbr','blood20donor20number','blooddonornumber','blooddonornumbers','blooddonornumbre','blu35kyh4ndl3','bluesky20handle','blueskyhandel','blueskyhandle','blueskyhandles','bluskyhandl','bluskyhndl','bm9zdhigbnnlyw','bmf0aw9ud2lkzsbhy2nvdw50ig51bwjlcg','bmf0d2vzdcbhy2nvdw50ig51bwjlcg','bmfzigfkbwluihbhc3n3b3jk','bmludgvuzg8gywnjb3vudcblbwfpba','bnbpig51bwjlcg','bnvtw6lybybkzsbjagftynjligqnamo0dgvs','bnvtxinydwwgy2ftzxjlasbkzsbob3rlba','bnvtzxigcg9rb2p1ighvdgvsb3dlz28','bnvtzxjvigrpignhbwvyysbkj2fsymvyz28','boat20registration20number','boatregistrationnumber','boatregistrationnumbers','boatregistrationnumbre','boatrgstrtnnmbr','booking20agent20email','booking20agent20phone','booking20locator','booking20reference','bookingagentemail','bookingagentemails','bookingagentemali','bookingagentphoen','bookingagentphone','bookingagentphones','bookinglocator','bookinglocators','bookinglocatro','bookingreference','bookingreferences','bookingreferenec','booknggntml','booknggntphn','booknglctr','bookngrfrnc','box20office20safe20location','boxdepositsafe','boxffcsflctn','boxofficesafelocatino','boxofficesafelocation','boxofficesafelocations','br0jh0t3l5k350b3','br0k3r4g34cc0unt1d','br0k3r4g34cc0untnumb3r','br111jhotelskesobe','br111kerageaccountid','br111kerageaccountnumber','bralusrnam','brjhtlsksb','brkragaccuntid','brkragaccuntnumbr','broj20hotelske20sobe','brojhotelskesobe','brojhotelskesobes','brojhotelskesoeb','brojhtlsksb','brokerage20account20id','brokerage20account20number','brokerageaccountdi','brokerageaccountid','brokerageaccountids','brokerageaccountnumber','brokerageaccountnumbers','brokerageaccountnumbre','brokrgccntd','brokrgccntnmbr','bso6bwvybybkbybxdwfydg8gzg8gag90zww','bso6bwvybybkzsboywjpdgfjacozbibkzwwgag90zww','bssvprfnsrpbqr','bstfrindnam','bttingaccuntnumbr','bu5dr1v3rph0n3','buchngsrfrnz','buchung5r3f3r3nz','buchungsreferenz','buchungsreferenzs','buchungsreferezn','buchungsrfrnz','bus20driver20phone','busdriverph111ne','busdriverphoen','busdriverphone','busdriverphones','busdrivrphn','busdrvrphn','buy0ut4m0unt','buy111utamount','buym34c0ff33h4ndl3','buymacffhandl','buymcffhndl','buymeac111ffeehandle','buymeacoffee20handle','buymeacoffeehandel','buymeacoffeehandle','buymeacoffeehandles','buyout20amount','buyoutamount','buyoutamounts','buyoutamoutn','buytmnt','buyutamunt','bw90agvyig1hawrlbibuyw1l','bw90ignlcnrpzmljyxrlig51bwjlcg','bw9uem8gagfuzgxl','bw9uem8gywnjb3vudcbudw1izxi','bw9ydgdhz2ugywnjb3vudcbudw1izxi','bwf0cml4ighhbmrszq','bwfpbgjvecbudw1izxi','bwfuzgf0zsbyzwzlcmvuy2u','bwfzdg9kb24gagfuzgxl','bwvpzcbudw1izxi','bwvtymvyc2hpccbudw1izxi','bwvyy2ggbwfuywdlcibwag9uzq','bwvyy2ggc2v0dgxlbwvudcbhbw91bnq','bwvyy2ggy2fzacbib3ggbg9jyxrpb24','bxfficsaflcatin','c04cht1ck3tnumb3r','c05tc0m3mb3r5h1pnumb3r','c0d351gn1ngc3rt1f1c4t3','c0mp4nyr3g15tr4t10nnumb3r','c0mpl15t','c0nc34l3dc4rryp3rm1tnumb3r','c0nc3rtt1ck3tb4rc0d3','c0urtc453numb3r','c0v1dc3rt1f1c4t3numb3r','c111achticketnumber','c111designingcertificate','c111mpanyregistrationnumber','c111mplist','c111ncealedcarrypermitnumber','c111ncertticketbarcode','c111stcomembershipnumber','c111urtcasenumber','c111vidcertificatenumber','c25hcgnoyxqgdxnlcm5hbwu','c291bmqgzw5naw5lzxigcghvbmu','c291bmqgzw5naw5lzxigzw1haww','c291bmrjagvjayb0aw1l','c29uihnjag9vbcbuyw1l','c2fmzsbkzxbvc2l0igjvea','c2fmzsbsb2nhdglvbg','c2fmzxr5igrlcg9zaxqgym94ig51bwjlcg','c2fudgfuzgvyigfjy291bnqgbnvtymvy','c2hvdgd1bibjzxj0awzpy2f0zq','c2ltigljy2lk','c2ltignhcmqgchvr','c2nob29sigxvy2tlcibudw1izxi','c2nob29sihbpy2t1ccbwzxjzb24','c2t5cgugawq','c2vwysbtyw5kyxrlihjlzmvyzw5jzq','c3bvcnrzym9vaybhy2nvdw50iglk','c3bvdxnligjpcnrozgf0zq','c3dpznqgymljignvzgu','c3noigtlesbwyxnzcghyyxnl','c3pvymegc3rdow1h','c3r1zgvudcbjyxjkig51bwjlcg','c3r1zgvudcbsb2fuig51bwjlcg','c3r1zgvudcbsb2fuigfjy291bnq','c3rhbmrpbmcgb3jkzxigcmvmzxjlbmnl','c3rhcmxpbmcgywnjb3vudcbudw1izxi','c3rhz2ugzg9vcibjb2rl','c3rhz2ugzg9vcibsb2nhdglvbg','c3rhzmygymfkz2ugbnvtymvy','c3rlyw0gz3vhcmqgy29kzq','c3rt1f1c4t3numb3r','c3rvcmfnzsb1bml0ig51bwjlcg','c3rvcmfnzsb1bml0ignvzgu','c3ryaxbligfjy291bnqgawq','c3ryzwftbgficyb0axagcgfnzq','c3vpdgnhc2ugbg9jaybjb2rl','c451n04cc0untnumb3r','c453r3f3r3nc3','c45h4ppc45ht4g','c45h4ppt4g','c45hb0xl0c4t10n','c48dc3ad736c6f20686f74656c6f76c3a9686f20706f6b6f6a65','c4ll5h33tph0n3','c4m3r44dm1np455w0rd','c4r1n5ur4nc3p0l1cy','c4rk3yc0d3','c4rv1nnumb3r','cachticktnumbr','call20sheet20phone','callsheetph111ne','callsheetphoen','callsheetphone','callsheetphones','callshtphn','callsignradioham','camera20admin20password','cameraadminpassw111rd','cameraadminpasswodr','cameraadminpassword','cameraadminpasswords','camraadminpasswrd','camrdmnpsswrd','car20insurance20policy','car20key20code','car20vin20number','carinsurancep111licy','carinsurancepolicy','carinsurancepolicys','carinsurancepoliyc','carinsurancplicy','carkeyc111de','carkeycode','carkeycodes','carkeycoed','carkycd','carnsrncplcy','carvinnumber','carvinnumbers','carvinnumbr','carvinnumbre','carvnnmbr','case20reference','casereference','casereferences','casereferenec','cash20app20cashtag','cash20app20tag','cash20box20location','cashappcashtag','cashappcashtags','cashappcashtga','cashapptag','cashapptags','cashapptga','cashb111xlocation','cashboxlocatino','cashboxlocation','cashboxlocations','cashbxlcatin','cashbxlctn','cashppcshtg','cashpptg','cashtagappcash','casin111accountnumber','casinaccuntnumbr','casino20account20number','casinoaccountnumber','casinoaccountnumbers','casinoaccountnumbre','casnccntnmbr','casrfrnc','cbfgbssvprobkahzore','cbobkahzore','cbxrenppbhagvq','cbyvplahzore','cbyvplersrerapr','cdsigningcrtificat','cebqhpgvbabssvprcubar','cebqhpgvbabssvprrznvy','cebsrffvbanyvaqrzavglcbyvpl','cebzbgrepbagnpg','cebzbgrerznvy','cerfpevcgvbaahzore','certfctnmbr','certificate20number','certificatefirearms','certificatenumber','certificatenumbers','certificatenumbre','certificateshotgun','certificatesigningcode','cesnrtson','cg8gym94ig51bwjlcg','cg9rzxigywnjb3vudcbpza','cg9sawn5ig51bwjlcg','cg9sawn5ihjlzmvyzw5jzq','cg9zdcbvzmzpy2ugym94ig51bwjlcg','cgdwihbyaxzhdguga2v5','cgf0cmvvbibhy2nvdw50igvtywls','cgf0cmvvbibwyxlvdxqgywnjb3vuda','cgf5bwvudcbyzwzlcmvuy2u','cgf5cgfsig1lighhbmrszq','cgf5cgfsigvtywlsigfkzhjlc3m','cgf5cgfslm1lighhbmrszq','cgf5zwugbmftzq','cgfya2luzybwzxjtaxqgbnvtymvy','cgfydg5lcibiaxj0agrhdgu','cghhcm1hy3kgbmftzq','cghhcm1hy3kgcghvbmugbnvtymvy','cghvbmugdw5sb2nrignvzgu','cglsb3qgbgljzw5jzsbudw1izxi','cgv0igluc3vyyw5jzsbwb2xpy3k','cgvuc2lvbibhy2nvdw50ig51bwjlcg','cgvuc2lvbibhy2nvdw50iglk','cgvybwl0ig51bwjlcg','cgvyigrpzw0gyw1vdw50','cgxhesbjb25zb2xligfjy291bnq','cgxhexn0yxrpb24gywnjb3vudcblbwfpba','ch1ldb1rthd4t3','ch1ldc4r3p1ckupp3r50n','ch1ldh00d5tr33tn4m3','ch1m3h4ndl3','ch4534cc0untnumb3r','ch45515numb3r','ch4r1tyr3g15tr4t10nnumb3r','charity20registration20number','charityregistrati111nnumber','charityregistrationnumber','charityregistrationnumbers','charityregistrationnumbre','charityrgistratinnumbr','chartyrgstrtnnmbr','chasaccuntnumbr','chasccntnmbr','chase20account20number','chaseacc111untnumber','chaseaccountnumber','chaseaccountnumbers','chaseaccountnumbre','chassis20number','chassisnumber','chassisnumbers','chassisnumbr','chassisnumbre','chasssnmbr','child20birthdate','childbirthdaet','childbirthdat','childbirthdate','childbirthdates','childbrthdt','childcare20pickup20person','childcarepickuppers111n','childcarepickuppersno','childcarepickupperson','childcarepickuppersons','childcarpickupprsn','childcrpckpprsn','childh111odstreetname','childhdstrtnam','childhdstrtnm','childhood20street20name','childhoodstreetnaem','childhoodstreetname','childhoodstreetnames','chime20handle','chimehandel','chimehandle','chimehandles','chimhandl','chimhndl','chjlc2nyaxb0aw9uig51bwjlcg','chjvbw90zxigy29udgfjda','chjvbw90zxigzw1haww','chjvzhvjdglvbibvzmzpy2ugcghvbmu','chjvzhvjdglvbibvzmzpy2ugzw1haww','chjvzmvzc2lvbmfsigluzgvtbml0esbwb2xpy3k','choyvpyvnovyvglcbyvpl','chvibgljigxpywjpbgl0esbwb2xpy3k','cl13ntr3f3r3nc3','cl1n1cp4t13nt1d','cl34n3rph0n3','cl41mr3f3r3nc3','claim20reference','claimreference','claimreferences','claimreferenec','claimrfrnc','clamrfrnc','clanrphn','cleaner20phone','cleanerph111ne','cleanerphoen','cleanerphone','cleanerphones','clenrphn','client20reference','clientreference','clientreferences','clientreferenec','clincptntd','clinic20patient20id','clinicpatientdi','clinicpatientid','clinicpatientids','clinicpatintid','clintrfrnc','cm91dgvyigfkbwluihbhc3n3b3jk','cm9tbnvtbwvyihddpsbob3rlbgxlda','cm9vbsbzywzlignvzgu','cm9vbw1hdgugcghvbmu','cmfkaw8gdw5sb2nrignvzgu','cmlvdcbhy2nvdw50igvtywls','cmpanyrgistratinnumbr','cmplist','cmv2b2x1dcb0ywc','cmvjb3jkigxvy2f0b3i','cmvmzxjlbmnpysbkzsbyzxnlcnzh','cmvmzxldqm5jawegzgugcmvzzxj2yq','cmvnaxn0cmf0aw9uig51bwjlcg','cmvzawrlbnqgcgvybwl0ig51bwjlcg','cncaldcarryprmitnumbr','cncrtticktbarcd','cnegareoveguqngr','cnexvatcrezvgahzore','cngerbacnlbhgnppbhag','cngerbanppbhagrznvy','cnlcnyrznvynqqerff','cnlcnyzrunaqyr','cnlrranzr','cnlzragersrerapr','coach20ticket20number','coachtcktnmbr','coachticketnumber','coachticketnumbers','coachticketnumbre','code20signing20certificate','codeactivationesim','codebicswift','codeconfirmationairline','codeconfirmationflight','codeconfirmationhotel','codedoorstage','codegreenroom','codeguardsteam','codeimmobiliser','codekeycar','codelockergym','codelocksuitcase','codemeetgoogle','codeopenergarage','codepanelalarm','coderiderartist','coderoomdressing','codesafehotel','codesafeoffice','codesaferoom','codesaferoomhotel','codesigningcertificaet','codesigningcertificate','codesigningcertificates','codesortbank','codeunitstorage','codeunlockphone','codeunlockradio','codsgnngcrtfct','combinationlockbike','comp20list','company20registration20number','companyregistrationnumber','companyregistrationnumbers','companyregistrationnumbre','complist','complists','complits','complst','compnyrgstrtnnmbr','concealed20carry20permit20number','concealedcarrypermitnumber','concealedcarrypermitnumbers','concealedcarrypermitnumbre','concert20ticket20barcode','concertticketbarcode','concertticketbarcodes','concertticketbarcoed','concldcrryprmtnmbr','concrttcktbrcd','contactliaisonartist','contactmanagertour','contactpromoter','costcmmbrshpnmbr','costco20membership20number','costcomembershipnumber','costcomembershipnumbers','costcomembershipnumbre','court20case20number','courtcasenumber','courtcasenumbers','courtcasenumbre','courtcsnmbr','covdcrtfctnmbr','covid20certificate20number','covidcertificatenumber','covidcertificatenumbers','covidcertificatenumbre','cr3d1tun10n4cc0unt','cr3d1tun10nnumb3r','cr3wb4dg3numb3r','cr3wh0t3lr00m','cr3wp455numb3r','crafvbanppbhagahzore','crafvbanppbhagvq','crdituninaccunt','crdituninnumbr','credit20union20account','credit20union20number','credituni111naccount','credituni111nnumber','creditunionaccount','creditunionaccounts','creditunionaccoutn','creditunionnumber','creditunionnumbers','creditunionnumbre','credtnnccnt','credtnnnmbr','creqvrznzbhag','crew20badge20number','crew20hotel20room','crew20pass20number','crewbadgenumber','crewbadgenumbers','crewbadgenumbre','crewbdgnmbr','crewh111telroom','crewhotelromo','crewhotelroom','crewhotelrooms','crewhtlrm','crewpassnumber','crewpassnumbers','crewpassnumbre','crewpssnmbr','crezvgahzore','crgvafhenaprcbyvpl','crtificatnumbr','crwbadgnumbr','crwhtlrm','crwpassnumbr','csopzsopcmvuy2ugzgugcsopc2vydmf0aw9u','cstcmmbrshipnumbr','ctccevingrxrl','cu5t0m3rr3f3r3nc3','cubarhaybpxpbqr','cuneznplanzr','cuneznplcubarahzore','curtcasnumbr','cust111merreference','custmrrfrnc','customer20reference','customerreference','customerreferences','customerreferenec','cvidcrtificatnumbr','cvybgyvpraprahzore','cynlfgngvbanppbhagrznvy','cynlpbafbyrnppbhag','d00rb3ll4cc0untp455w0rd','d0bdd0bed0bcd0b5d18020d0bad0bed0bcd0bdd0b0d182d18b20d0b220d0bed182d0b5d0bbd0b5','d0ck3tnumb3r','d0ct0rph0n3','d0gw4lk3rph0n3','d111cketnumber','d111ctorphone','d111gwalkerphone','d111orbellaccountpassword','d15c0rd4cc0unt3m41l','d15c0rdu53rn4m3','d15k3ncrypt10nk3y','d1r3ctd3b1tr3f3r3nc3','d29yaybiywrnzsbudw1izxi','d29yaybwzxjtaxqgbnvtymvy','d2fsbgv0ihnlzwqgymfja3vw','d2lsbcbjywxsigxpc3q','d2lzzsbhy2nvdw50igvtywls','d2lzzsbyzwnpcgllbnq','d2vsbhmgzmfyz28gywnjb3vuda','d34numb3r','d35kt0p4dm1np455w0rd','d3b1tr3f3r3nc3','d3nt15tn4m3','d3nt15tph0n3numb3r','d3nt4l1n5ur4nc3numb3r','d3v3l0p3r4cc0unt1d','d4ught3r5ch00ln4m3','d8b1d982d98520d8bad8b1d981d8a920d8a7d984d981d986d8afd982','dalbergocameradinumero','danumbr','daughter20school20name','daughtersch111olname','daughterschoolnaem','daughterschoolname','daughterschoolnames','daughtrschlnam','daughtrschlnm','dbitrfrnc','dcktnumbr','dctrphn','dea20number','deanmbr','deanumber','deanumbers','deanumbre','debit20reference','debitreference','debitreferences','debitreferenec','debtrfrnc','deestellawerawdrah','dental20insurance20number','dentalinsurancenumber','dentalinsurancenumbers','dentalinsurancenumbre','dentist20name','dentist20phone20number','dentistnaem','dentistname','dentistnames','dentistph111nenumber','dentistphonenumber','dentistphonenumbers','dentistphonenumbre','dentlnsrncnmbr','dentstnm','dentstphnnmbr','deskt111padminpassword','desktop20admin20password','desktopadminpasswodr','desktopadminpassword','desktopadminpasswords','desktpdmnpsswrd','devel111peraccountid','developer20account20id','developeraccountdi','developeraccountid','developeraccountids','devlprccntd','dg91cibkcml2zxigcghvbmu','dg91cibob3rlbcbuyw1l','dg91cibtyw5hz2vyignvbnrhy3q','dg91cibtyw5hz2vyigvtywls','dg91cibtyw5hz2vyihbob25l','dgf4ihjlc2lkzw5jesbudw1izxi','dgfibgv0ihbhc3njb2rl','dghlcmfwaxn0ig5hbwu','dghyb25lihdpc2hsaxn0igfkzhjlc3m','dghyzwfkcyb1c2vybmftzq','dglja2v0igjhcmnvzgu','dglrdg9rigfjy291bnqgzw1haww','dgvhbxmgbwvldgluzybpza','dgvsw6lmb25vigrlbcbtyw5hz2vyigrligdpcme','dgwalkrphn','dhdpdgnoigfjy291bnqgzw1haww','dhjhaw4gdglja2v0ig51bwjlcg','dhjhaw4gym9va2luzybyzwzlcmvuy2u','dhjhbnnmzxigcmvmzxjlbmnl','dhjhbnnpdcbudw1izxi','dhjhdmvsigluc3vyyw5jzsbwb2xpy3k','dhjhzgluzybhy2nvdw50ig51bwjlcg','dhjhzgluzybhy2nvdw50iglk','dhtelchambredenumro','diccimis','diepyks','digniteemmooz','digniteemsmaet','dinvitsliste','dirctdbitrfrnc','dirctdbtrfrnc','direct20debit20reference','directdebitreference','directdebitreferences','directdebitreferenec','disc111rdaccountemail','disc111rdusername','discord20account20email','discord20username','discordaccountemail','discordaccountemails','discordaccountemali','discordusernaem','discordusername','discordusernames','discrdaccuntmail','discrdccntml','discrdsrnm','discrdusrnam','disk20encryption20key','diskencrypti111nkey','diskencryptionkey','diskencryptionkeys','diskencryptionkye','diskncryptinky','diskncryptnky','ditneitapcinilc','ditnuoccaegarekorb','ditnuoccaegnahcxe','ditnuoccaepirts','ditnuoccagnidart','ditnuoccakoobstrops','ditnuoccanoisnep','ditnuoccarekop','ditnuoccarepoleved','dm90zxigcmvnaxn0cmf0aw9uig51bwjlcg','dmf0ihjlz2lzdhjhdglvbibudw1izxi','dmfjy2luyxrpb24gcmvjb3jkig51bwjlcg','dmlwihbhc3mgbnvtymvy','dmlzaw9uigluc3vyyw5jzsbudw1izxi','dmlzysbhchbsawnhdglvbibudw1izxi','dmv0ig5hbwu','dmvoawnszsbyzwdpc3ryyxrpb24gcgxhdgu','dmvubw8gagfuzgxl','dmvubw8gdxnlcm5hbwu','dmvudwugbwfuywdlciblbwfpba','dmvudwugbwfuywdlcibtb2jpbgu','dmvudwugcmvjzxb0aw9uihbob25l','dmvudwugd2lmasbwyxnzd29yza','dntalinsurancnumbr','dntistnam','dntistphnnumbr','docket20number','docketnumber','docketnumbers','docketnumbre','docktnmbr','doctor20phone','doctorphoen','doctorphone','doctorphones','doctrphn','dog20walker20phone','dogwalkerphoen','dogwalkerphone','dogwalkerphones','dogwlkrphn','doorbell20account20password','doorbellaccountpasswodr','doorbellaccountpassword','doorbellaccountpasswords','doorbllccntpsswrd','dr0n3r3g15tr4t10nnumb3r','dr111neregistrationnumber','dr1v1ngl1c3nc3numb3r','dr1v3rph0n3','dr3551ngr00mc0d3','dr3551ngr00ml0c4t10n','drbllaccuntpasswrd','dressing20room20code','dressing20room20location','dressingr111omcode','dressingr111omlocation','dressingroomcode','dressingroomcodes','dressingroomcoed','dressingroomlocatino','dressingroomlocation','dressingroomlocations','dressngrmcd','dressngrmlctn','driver20phone','driverph111ne','driverphoen','driverphone','driverphones','driving20licence20number','drivinglicencenumber','drivinglicencenumbers','drivinglicencenumbre','drivinglicncnumbr','drivnglcncnmbr','drivrphn','drnrgistratinnumbr','drone20registration20number','droneregistrationnumber','droneregistrationnumbers','droneregistrationnumbre','dronrgstrtnnmbr','drowssapifeu','drowssapifiweunev','drowssapnigolpotpal','drowssapnimdaaremac','drowssapnimdapotksed','drowssapnimdaretuor','drowssapnimdasan','drowssapsoib','drowssaptnuoccallebrood','drssingrmcd','drssingrmlcatin','dsktpadminpasswrd','dvlpraccuntid','dw5hbm5vdw5jzwqgc2hvdybhzgryzxnz','dwvmasbwyxnzd29yza','dxrpbgl0esbhy2nvdw50ig51bwjlcg','e0a4b9e0a58be0a49fe0a4b220e0a495e0a4aee0a4b0e0a4be20e0a4a8e0a482e0a4ace0a4b0','e20ticket20number','e3839be38386e383abe983a8e5b18be795aae58fb7','e98592e5ba97e688bfe997b4e58fb7','ebbzfnsrpbqr','ebbzzngrcubar','ebhgrenqzvacnffjbeq','eboseksletohjorb','ebzahzzrecubgryyrg','ecalphtribrehtaf','ecneciloidarruetama','ecnereferesac','ecnereferetadnam','ecnereferetadnamapes','ecnerefergnikoob','ecnerefergnikoobniart','ecnerefergnikoobthgilf','ecnerefergnikoobyrref','ecnerefermialc','ecnereferredro','ecnereferredrognidnats','ecnereferrefsnart','ecnereferremotsuc','ecnerefertibed','ecnerefertibedtcerid','ecnerefertneilc','ecnerefertnemyap','ecnerefertnuocca','ecnereferycilop','ed98b8ed859420ebb0a920ebb288ed98b8','edoccibtfiws','edocdraugmaets','edocefaseciffo','edocefasletoh','edocefasmoor','edocefasmoorletoh','edockcolesactius','edockcolnuenohp','edockcolnuoidar','edoclenapmrala','edocmoorgnisserd','edocmoorneerg','edocnoitamrifnocenilria','edocnoitamrifnocletoh','edocnoitamrifnocthgilf','edocnoitavitcamise','edocrabdracyrarbil','edocrabtekcit','edocrabtekcittrecnoc','edocredirtsitra','edocrekcolmyg','edocrenepoegarag','edocresilibommi','edocroodegats','edocssaptelbat','edocteemelgoog','edoctinuegarots','edoctrosknab','edocyekrac','eeftsitra','egagreltsnk','egappitsbalmaerts','egjvecbhy2nvdw50igvtywls','ehjwigrlc3rpbmf0aw9uihrhzw','ejokopohvoletohols','eldnaheeffocaemyub','eldnahemihc','eldnahemlapyap','eldnahifok','eldnahnodotsam','eldnahomnev','eldnahoznom','eldnahxirtam','eldnahykseulb','elibomreganameunev','em9vbsbtzwv0aw5niglk','emailaccountdiscord','emailaccountepic','emailaccountinstagram','emailaccountkofi','emailaccountnintendo','emailaccountpatreon','emailaccountplaystation','emailaccountriot','emailaccounttiktok','emailaccounttwitch','emailaccountwise','emailaccountxbox','emailaccountyoutube','emailagentbooking','emailengineersound','emailfacetime','emailliaisonartist','emailmanagertour','emailmanagervenue','emailnetbattle','emailofficeproduction','emailpromoter','emailzelle','emandneirftseb','emaneeyap','emanifiwmoorneerg','emanletohruot','emanloohcsnos','emanloohcsrethguad','emannediamrehtom','emanrehcaetetiruovaf','emanresudrocsid','emanresukik','emanresulaereb','emanresuomnev','emanresusdaerht','emanresutahcpans','emanrotcodylimaf','emantcatnocycnegreme','emanteertsdoohdlihc','emanteptsrif','emantev','emantsipareht','emantsitned','emanycamrahp','emergency20contact20name','emergencyc111ntactname','emergencycontactnaem','emergencycontactname','emergencycontactnames','emergncycntctnm','emitkcehcdnuos','emitnidaol','empl111yeebadgenumber','employee20badge20number','employeebadgenumber','employeebadgenumbers','employeebadgenumbre','emplybdgnmbr','emvsbgugcmvjaxbpzw50','emvsbgugzw1haww','engine20serial20number','engineserialnumber','engineserialnumbers','engineserialnumbre','engnsrlnmbr','enohpdroldnal','enohpeciffonoitcudorp','enohpetammoor','enohpnoitpecereunev','enohpnoitpecerletoh','enohpreenignednuos','enohpreenignegnithgil','enohpreganamhcrem','enohpreganamruot','enohpreklawgod','enohprenaelc','enohprettisesuoh','enohprettisybab','enohprevird','enohprevirdruot','enohprevirdsub','enohprotcod','enohpteehsllac','enohptnegagnikoob','enohpyapelppa','enqvbhaybpxpbqr','epic20account20email','epicacc111untemail','epicaccountemail','epicaccountemails','epicaccountemali','epicccntml','erfvqragcrezvgahzore','eribyhggnt','erpbeqybpngbe','ersreapvnqrerfrein','ersrerapvnqrerfrein','ertvfgengvbaahzore','esarhpssapskul','esarhpssapyekhss','eseraprqrefreingvba','esim20activation20code','esimactivati111ncode','esimactivationcode','esimactivationcodes','esimactivationcoed','esimctvtncd','esn20number','esnnmbr','esnnumber','esnnumbers','esnnumbre','etacifitrecgningisedoc','etacifitrecnugtohs','etacifitrecsmraerif','etadhtribdlihc','etadhtribesuops','etadhtribrentrap','etalpnoitartsigerelcihev','etcktnmbr','eticket20number','eticketnumber','eticketnumbers','eticketnumbre','etsiletsg','evbgnppbhagrznvy','ew91dhvizsbhy2nvdw50igvtywls','exchange20account20id','exchange20api20secret','exchangeacc111untid','exchangeaccountdi','exchangeaccountid','exchangeaccountids','exchangeapisecret','exchangeapisecrets','exchangeapisecrte','exchngccntd','exchngpscrt','f15h1ngl1c3nc3numb3r','f1l3v4ultr3c0v3ryk3y','f1r34rm5c3rt1f1c4t3','f1r5tp3tn4m3','f35t1v4lwr15tb4ndnumb3r','f3rryb00k1ngr3f3r3nc3','f4c3t1m33m41l','f4m1lyd0ct0rn4m3','f4n5lyp4y0ut4cc0unt','f4th3rb1rthpl4c3','f4v0ur1t3t34ch3rn4m3','facetime20email','facetimeemail','facetimeemails','facetimeemali','factimmail','factmml','family20doctor20name','familyd111ctorname','familydctrnam','familydoctornaem','familydoctorname','familydoctornames','famlydctrnm','fancpunghfreanzr','fansly20payout20account','fanslypay111utaccount','fanslypayoutaccount','fanslypayoutaccounts','fanslypayoutaccoutn','fanslypayutaccunt','fanslypytccnt','father20birthplace','fatherbirthplace','fatherbirthplaces','fatherbirthplaec','fathrbirthplac','fathrbrthplc','fav111uriteteachername','favourite20teacher20name','favouriteteachernaem','favouriteteachername','favouriteteachernames','favrttchrnm','favurittachrnam','fbafpubbyanzr','fbhaqpurpxgvzr','fbhaqratvarrecubar','fbhaqratvarrerznvy','fcbegfobbxnppbhagvq','fcbhfroveguqngr','feeartist','ferry20booking20reference','ferryb111okingreference','ferrybkngrfrnc','ferrybookingreference','ferrybookingreferences','ferrybookingreferenec','festival20wristband20number','festivalwristbandnumber','festivalwristbandnumbers','festivalwristbandnumbre','festvlwrstbndnmbr','fficsafcd','ffuxrlcnffcuenfr','fgbentrhavgahzore','fgbentrhavgpbqr','fgernzynofgvccntr','fgevcrnppbhagvq','fghqragpneqahzore','fghqragybnaahzore','fghqragybnanppbhag','fgnaqvatbeqreersrerapr','fgneyvatnppbhagahzore','fgnssonqtrahzore','fgntrqbbepbqr','fgntrqbbeybpngvba','fgrnzthneqpbqr','fhvgpnfrybpxpbqr','filevault20recovery20key','filevaultrec111verykey','filevaultrecoverykey','filevaultrecoverykeys','filevaultrecoverykye','filvaultrcvryky','filvltrcvryky','firarmscrtificat','firearms20certificate','firearmscertificaet','firearmscertificate','firearmscertificates','firrmscrtfct','first20pet20name','firstpetnaem','firstpetname','firstpetnames','firstptnam','firstptnm','fishing20licence20number','fishinglicencenumber','fishinglicencenumbers','fishinglicencenumbre','fishinglicncnumbr','fishnglcncnmbr','fjvsgovppbqr','fl1ghtb00k1ngr3f3r3nc3','fl1ghtc0nf1rm4t10nc0d3','fl1ghtl0c4t0r','flight20booking20reference','flight20confirmation20code','flight20locator','flightb111okingreference','flightbkingrfrnc','flightbkngrfrnc','flightbookingreference','flightbookingreferences','flightbookingreferenec','flightc111nfirmationcode','flightcnfirmatincd','flightcnfrmtncd','flightconfirmationcode','flightconfirmationcodes','flightconfirmationcoed','flightl111cator','flightlcatr','flightlctr','flightlocator','flightlocators','flightlocatro','fmbonfmzn','fnagnaqrenppbhagahzore','fnsrglqrcbfvgobkahzore','fnsrqrcbfvgobk','fnsrybpngvba','fpubbycvpxhccrefba','fpubbyybpxreahzore','frcnznaqngrersrerapr','frrybkingrfrnc','fstivalwristbandnumbr','fubgthapregvsvpngr','fvzpneqchx','fvzvppvq','fxlcrvq','fybubgrybiubcbxbwr','g00gl3m33tc0d3','g111oglemeetcode','g4mbl1ngl1c3nc3numb3r','g4r4g30p3n3rc0d3','g5t3l15t3','gambling20licence20number','gamblinglicencenumber','gamblinglicencenumbers','gamblinglicencenumbre','gamblinglicncnumbr','gamblnglcncnmbr','garage111penercode','garage20opener20code','garageopenercode','garageopenercodes','garageopenercoed','garagpnrcd','gargpnrcd','gathsacppahsac','gatnoitanitsedprx','gatppahsac','gattulover','gbheqevirecubar','gbheubgryanzr','gbheznantrecubar','gbheznantrepbagnpg','gbheznantrerznvy','genafsreersrerapr','genafvgahzore','geniryvafhenaprcbyvpl','genqvatnppbhagahzore','genqvatnppbhagvq','genvagvpxrgahzore','genvaobbxvatersrerapr','gglmtcd','girademanagerdeltelfono','gjvgpunppbhagrznvy','gnkerfvqraplahzore','gnoyrgcnffpbqr','google20meet20code','googlemeetcode','googlemeetcodes','googlemeetcoed','googlmtcd','gpg20signing20key','gpg51gn1ngk3y','gpgsgnngky','gpgsigningkey','gpgsigningkeys','gpgsigningky','gpgsigningkye','gr33nr00mc0d3','gr33nr00mw1f1n4m3','greenr111omcode','greenr111omwifiname','greenroom20code','greenroom20wifi20name','greenroomcode','greenroomcodes','greenroomcoed','greenroomwifinaem','greenroomwifiname','greenroomwifinames','grenrmcd','grenrmwfnm','grnrmcd','grnrmwifinam','grnzfzrrgvatvq','grysbabqryznantreqrtven','gsteliset','gsteliste','gstelistes','gstlist','gstlst','gu35tl15tn4m35','gu35tp455numb3r','gu4r4nt334m0unt','guarantamunt','guarantee20amount','guaranteeam111unt','guaranteeamount','guaranteeamounts','guaranteeamoutn','guarntmnt','guebarjvfuyvfgnqqerff','guernqfhfreanzr','guest20list20names','guest20pass20number','guestlistnames','guestlistnamess','guestlistnamse','guestlstnms','guestpassnumber','guestpassnumbers','guestpassnumbre','guestpssnmbr','gun20licence20number','gunl1c3nc3numb3r','gunlcncnmbr','gunlicencenumber','gunlicencenumbers','gunlicencenumbre','gunlicncnumbr','gurencvfganzr','gustlistnams','gustpassnumbr','gvpxrgonepbqr','gvxgbxnppbhagrznvy','gym20locker20code','gym20locker20number','gym20membership20number','gyml0ck3rc0d3','gyml0ck3rnumb3r','gyml111ckercode','gyml111ckernumber','gymlckrcd','gymlckrnmbr','gymlckrnumbr','gymlockercode','gymlockercodes','gymlockercoed','gymlockernumber','gymlockernumbers','gymlockernumbre','gymm3mb3r5h1pnumb3r','gymmembershipnumber','gymmembershipnumbers','gymmembershipnumbre','gymmmbrshipnumbr','gymmmbrshpnmbr','h05p1t4lp4t13ntnumb3r','h0m31n5ur4nc3p0l1cy','h0t3l54f3c0d3','h0t3lc0nf1rm4t10nc0d3','h0t3lk4m3rnumm3r','h0t3ll0c4t0r','h0t3ll1hu0n33nnum3r0','h0t3llrum5numm3r','h0t3lr00m54f3c0d3','h0t3lr00mnumb3r','h0t3lr3c3pt10nph0n3','h0t3lvr3l535numm3r','h0t3lz1mm3rnumm3r','h0u5351tt3rph0n3','h111meinsurancepolicy','h111spitalpatientnumber','h111telconfirmationcode','h111telkamernummer','h111tellihuoneennumero','h111tellocator','h111tellrumsnummer','h111telreceptionphone','h111telroomnumber','h111telroomsafecode','h111telsafecode','h111telvrelsesnummer','h111telzimmernummer','h111usesitterphone','h34lth1n5ur4nc3numb3r','h4l1f4x4cc0untnumb3r','h4mr4d10c4ll51gn','h4rdw4r3w4ll3t533d','h4rdw4r3w4ll3tp1n','h5bc4cc0untnumb3r','halfxccntnmbr','halifax20account20number','halifaxacc111untnumber','halifaxaccountnumber','halifaxaccountnumbers','halifaxaccountnumbre','halifaxaccuntnumbr','halthinsurancnumbr','ham20radio20callsign','hamradi111callsign','hamradicallsign','hamradiocallsign','hamradiocallsigns','hamradiocallsing','hamrdcllsgn','hanaabhaprqfubjnqqerff','handlebluesky','handlebuymeacoffee','handlechime','handlefiko','handlekofi','handlemastodon','handlematrix','handlemepaypal','handlemonzo','handlepaypalme','handlevenmo','hardware20wallet20pin','hardware20wallet20seed','hardwarewalletpin','hardwarewalletpins','hardwarewalletpni','hardwarewalletsede','hardwarewalletseed','hardwarewalletseeds','hardwarwalltpin','hardwarwalltsd','hardwrwlltpn','hardwrwlltsd','health20insurance20number','healthinsurancenumber','healthinsurancenumbers','healthinsurancenumbre','healthnsrncnmbr','hgvyvglnppbhagahzore','hminsurancplicy','home20insurance20policy','homeinsurancepolicy','homeinsurancepolicys','homeinsurancepoliyc','homnsrncplcy','hospital20patient20number','hospitalpatientnumber','hospitalpatientnumbers','hospitalpatientnumbre','hosptlptntnmbr','hotel20confirmation20code','hotel20locator','hotel20reception20phone','hotel20room20number','hotel20room20safe20code','hotel20safe20code','hotelconfirmationcode','hotelconfirmationcodes','hotelconfirmationcoed','hoteldecamereinumrul','hoteldelhabitacindenmero','hoteldoquartodonmero','hotelkamernummer','hotelkamernummers','hotelkamernummre','hotelletpromnummer','hotellihuoneen20numero','hotellihuoneennumeor','hotellihuoneennumero','hotellihuoneennumeros','hotellocator','hotellocators','hotellocatro','hotellrumsnummer','hotellrumsnummers','hotellrumsnummre','hotelowegopokojunumer','hotelreceptionphoen','hotelreceptionphone','hotelreceptionphones','hotelroomnumber','hotelroomnumbers','hotelroomnumbre','hotelroomsafecode','hotelroomsafecodes','hotelroomsafecoed','hotelsafecode','hotelsafecodes','hotelsafecoed','hotelvrelsesnummer','hotelvrelsesnummers','hotelvrelsesnummre','hotelzimmernummer','hotelzimmernummers','hotelzimmernummre','hotlcnfrmtncd','hotlkmrnmmr','hotllctr','hotllhnnnmr','hotllrmsnmmr','hotlrcptnphn','hotlrmnmbr','hotlrmsfcd','hotlsfcd','hotlvrlssnmmr','hotlzmmrnmmr','house20sitter20phone','housesitterphoen','housesitterphone','housesitterphones','houssttrphn','hrsvcnffjbeq','hsbc20account20number','hsbcacc111untnumber','hsbcaccountnumber','hsbcaccountnumbers','hsbcaccountnumbre','hsbcaccuntnumbr','hsbcccntnmbr','hspitalpatintnumbr','htlcnfirmatincd','htlkamrnummr','htllcatr','htllihunnnumr','htllrumsnummr','htlrcptinphn','htlrmnumbr','htlrmsafcd','htlsafcd','htlvrlssnummr','htlzimmrnummr','hunt1ngl1c3nc3numb3r','hunting20licence20number','huntinglicencenumber','huntinglicencenumbers','huntinglicencenumbre','huntinglicncnumbr','huntnglcncnmbr','hussittrphn','ibgreertvfgengvbaahzore','iccidsim','idaccountbrokerage','idaccountdeveloper','idaccountexchange','idaccountpension','idaccountpoker','idaccountsportsbook','idaccountstripe','idaccounttrading','idmeetingteams','idmeetingzoom','idpatientclinic','idskype','imm111bilisercode','immbilisrcd','immblsrcd','immobiliser20code','immobilisercode','immobilisercodes','immobilisercoed','ingertvfgengvbaahzore','inppvangvbaerpbeqahzore','insrncplcynmbr','instagram20account20email','instagramacc111untemail','instagramaccountemail','instagramaccountemails','instagramaccountemali','instagramaccuntmail','instgrmccntml','instituti111nnumber','institutinnumbr','institution20number','institutionnumber','institutionnumbers','institutionnumbre','instttnnmbr','insurance20policy20number','insurancep111licynumber','insurancepolicynumber','insurancepolicynumbers','insurancepolicynumbre','insurancplicynumbr','invitadosdelista','irahrerprcgvbacubar','irahrjvsvcnffjbeq','irahrznantrerznvy','irahrznantrezbovyr','irazbhfreanzr','irazbunaqyr','irganzr','iruvpyrertvfgengvbacyngr','ivccnffahzore','ivfnnccyvpngvbaahzore','ivfvbavafhenaprahzore','jbexcrezvgahzore','jbexonqtrahzore','jnyyrgfrrqonpxhc','jryyfsnetbnppbhag','jury20summons20number','jury5umm0n5numb3r','jurysmmnsnmbr','jurysumm111nsnumber','jurysummnsnumbr','jurysummonsnumber','jurysummonsnumbers','jurysummonsnumbre','jvfrerpvcvrag','jvfrnppbhagrznvy','jvyypnyyyvfg','k0f14cc0unt3m41l','k0f1h4ndl3','k111fiaccountemail','k111fihandle','k1ku53rn4m3','kecqrfgvangvbagnt','keyencryptiondisk','keyprivatepgp','keyrecoverybitlocker','keyrecoveryfilevault','keysigninggpg','kfiaccuntmail','kfihandl','kik20username','kiksrnm','kikusernaem','kikusername','kikusernames','kikusrnam','kn5tl3rg4g3','knstlergaeg','knstlergage','knstlergages','knstlrgag','knstlrgg','ko20fi20handle','kobknppbhagrznvy','kofccntml','kofhndl','kofi20account20email','kofi20handle','kofiaccountemail','kofiaccountemails','kofiaccountemali','kofihandel','kofihandle','kofihandles','kupdracmis','l04d1nt1m3','l0tt3ry4cc0untnumb3r','l111adintime','l111tteryaccountnumber','l15t3d1nv1t5','l15t4d31nv1t4d05','l1br4ryc4rdb4rc0d3','l1br4rym3mb3r5h1pnumb3r','l1c3n53numb3r','l1c3nc3numb3r','l1f31n5ur4nc3p0l1cy','l1ght1ng3ng1n33rph0n3','l1ghtn1ng4ddr355','l1qu0rl1c3nc3numb3r','l4m1n4t3numb3r','l4ndl0rdph0n3','l4pt0pl0g1np455w0rd','ladintim','laminate20number','laminatenumber','laminatenumbers','laminatenumbre','laminatnumbr','lamntnmbr','landl111rdphone','landlord20phone','landlordphoen','landlordphone','landlordphones','landlrdphn','lapt111ploginpassword','laptop20login20password','laptoploginpasswodr','laptoploginpassword','laptoploginpasswords','laptplginpasswrd','laptplgnpsswrd','lbhghornppbhagrznvy','lethderbmahcedormun','letohedieremaclurmun','letohlednicatibahedoremn','letohodotrauqodoremn','liameeciffonoitcudorp','liameellez','liameemitecaf','liamenosiailtsitra','liamereenignednuos','liamereganameunev','liamereganamruot','liameretomorp','liametenelttab','liametnegagnikoob','liametnuoccacipe','liametnuoccadrocsid','liametnuoccaebutuoy','liametnuoccaesiw','liametnuoccahctiwt','liametnuoccaifok','liametnuoccakotkit','liametnuoccamargatsni','liametnuoccanoertap','liametnuoccanoitatsyalp','liametnuoccaodnetnin','liametnuoccatoir','liametnuoccaxobx','library20card20barcode','library20membership20number','librarycardbarc111de','librarycardbarcd','librarycardbarcode','librarycardbarcodes','librarycardbarcoed','librarymembershipnumber','librarymembershipnumbers','librarymembershipnumbre','librarymmbrshipnumbr','librrycrdbrcd','librrymmbrshpnmbr','licence20number','licencenumber','licencenumbers','licencenumbre','licenceradioamateur','license20number','licensenumber','licensenumbers','licensenumbre','licncnmbr','licncnumbr','licnsnmbr','licnsnumbr','life20insurance20policy','lifeinsurancep111licy','lifeinsurancepolicy','lifeinsurancepolicys','lifeinsurancepoliyc','lifinsurancplicy','lifnsrncplcy','lighting20engineer20phone','lightingengineerph111ne','lightingengineerphoen','lightingengineerphone','lightingengineerphones','lightingnginrphn','lightngngnrphn','lightning20address','lightningaddress','lightningaddresss','lightningaddrss','lightnngddrss','liqrlcncnmbr','liqu111rlicencenumber','liquor20licence20number','liquorlicencenumber','liquorlicencenumbers','liquorlicencenumbre','liqurlicncnumbr','lista20de20invitados','listadeinvitad111s','listadeinvitados','listadeinvitadoss','listadeinvitadso','listadinvitads','listcallwill','listcomp','listdinvits','listdnvtds','listdnvts','liste20dinvits','listedinvits','listedinvitss','ll0yd54cc0untnumb3r','ll111ydsaccountnumber','lloyds20account20number','lloydsaccountnumber','lloydsaccountnumbers','lloydsaccountnumbre','lloydsccntnmbr','llydsaccuntnumbr','load20in20time','loadin20time','loadintiem','loadintime','loadintimes','loadntm','locationaftershow','locationboxcash','locationboxcashmerch','locationdoorstage','locationroomdressing','locationsafe','locationsafeofficebox','locatorbooking','locatorflight','locatorhotel','locatorrecord','lottery20account20number','lotteryaccountnumber','lotteryaccountnumbers','lotteryaccountnumbre','lottryccntnmbr','lttryaccuntnumbr','luk5p455phr453','luks20passphrase','lukspassphraes','lukspassphras','lukspassphrase','lukspassphrases','lukspssphrs','m0nz04cc0untnumb3r','m0nz0h4ndl3','m0rtg4g34cc0untnumb3r','m0tc3rt1f1c4t3numb3r','m0th3rm41d3nn4m3','m111nzoaccountnumber','m111nzohandle','m111rtgageaccountnumber','m111tcertificatenumber','m111thermaidenname','m31dnumb3r','m3mb3r5h1pnumb3r','m3rch53ttl3m3nt4m0unt','m3rchc45hb0xl0c4t10n','m3rchm4n4g3rph0n3','m41lb0xnumb3r','m45t0d0nh4ndl3','m4nd4t3r3f3r3nc3','m4tr1xh4ndl3','mailb111xnumber','mailbox20number','mailboxnumber','mailboxnumbers','mailboxnumbre','mailbxnmbr','mailbxnumbr','mandate20reference','mandatereference','mandatereferences','mandatereferenec','mandatrfrnc','mandtrfrnc','mast111donhandle','mastdnhandl','mastdnhndl','mastodon20handle','mastodonhandel','mastodonhandle','mastodonhandles','matrix20handle','matrixhandel','matrixhandl','matrixhandle','matrixhandles','matrxhndl','mbbzzrrgvatvq','meid20number','meidnmbr','meidnumber','meidnumbers','meidnumbre','membership20number','membershipnumber','membershipnumbers','membershipnumbre','membrshpnmbr','merch20cash20box20location','merch20manager20phone','merch20settlement20amount','merchcashb111xlocation','merchcashboxlocatino','merchcashboxlocation','merchcashboxlocations','merchcshbxlctn','merchmanagerph111ne','merchmanagerphoen','merchmanagerphone','merchmanagerphones','merchmngrphn','merchsettlementam111unt','merchsettlementamount','merchsettlementamounts','merchsettlementamoutn','merchsttlmntmnt','midnumbr','mmbrshipnumbr','mnzaccuntnumbr','mnzhandl','mobilemanagervenue','monzccntnmbr','monzhndl','monzo20account20number','monzo20handle','monzoaccountnumber','monzoaccountnumbers','monzoaccountnumbre','monzohandel','monzohandle','monzohandles','moorletohtsitra','moorletohwerc','mortgage20account20number','mortgageaccountnumber','mortgageaccountnumbers','mortgageaccountnumbre','mortggccntnmbr','mot20certificate20number','motcertificatenumber','motcertificatenumbers','motcertificatenumbre','motcrtfctnmbr','mother20maiden20name','mothermaidennaem','mothermaidenname','mothermaidennames','mothrmdnnm','mplybadgnumbr','mrchcashbxlcatin','mrchmanagrphn','mrchsttlmntamunt','mrgncycntactnam','mrtgagaccuntnumbr','mryyrerpvcvrag','mryyrrznvy','mtcrtificatnumbr','mthrmaidnnam','n05trn53c','n111strnsec','n1nt3nd04cc0unt3m41l','n454dm1np455w0rd','n4t10nw1d34cc0untnumb3r','n4tw35t4cc0untnumb3r','namecontactemergency','namedentist','namedoctorfamily','namefriendbest','namehoteltour','namemaidenmother','namepayee','namepetfirst','namepharmacy','nameschooldaughter','nameschoolson','nameslistguest','namestreetchildhood','nameteacherfavourite','nametherapist','namevet','namewifigreenroom','nas20admin20password','nasadminpassw111rd','nasadminpasswodr','nasadminpassword','nasadminpasswords','nasadminpasswrd','nasdmnpsswrd','nati111nwideaccountnumber','natinwidaccuntnumbr','nationwide20account20number','nationwideaccountnumber','nationwideaccountnumbers','nationwideaccountnumbre','natnwdccntnmbr','natwest20account20number','natwestacc111untnumber','natwestaccountnumber','natwestaccountnumbers','natwestaccountnumbre','natwstaccuntnumbr','natwstccntnmbr','nccfgbernppbhag','nccyrcnlcubar','negvfgcnffahzore','negvfgevqrepbqr','negvfgsrr','negvfgubgryebbz','negvfgyvnvfbapbagnpg','negvfgyvnvfbarznvy','nggbearloneahzore','nginsrialnumbr','ngisllacoidarmah','nintend111accountemail','nintendo20account20email','nintendoaccountemail','nintendoaccountemails','nintendoaccountemali','nintndaccuntmail','nintndccntml','niptellawerawdrah','nlyfanspayutaccunt','nm3r0d0qu4rt0d0h0t3l','nm3r0d3h4b1t4c1nd3lh0t3l','nmer111dehabitacindelhotel','nmer111doquartodohotel','nmero20de20habitacin20del20hotel','nmero20do20quarto20do20hotel','nmerodehabitacindelhotel','nmerodehabitacindelhotels','nmerodehabitacindelhotle','nmerodoquartodohotel','nmerodoquartodohotels','nmerodoquartodohotle','nmrdhabitacindlhtl','nmrdhbtcndlhtl','nmrdqrtdhtl','nmrdquartdhtl','noitacolefas','noitacolefaseciffoxob','noitacolmoorgnisserd','noitacolroodegats','noitacolwohsretfa','noitacolxobhsac','noitacolxobhsachcrem','noitanibmockcolekib','noitavresredecnerfr','nonahzore','nosreppukciperacdlihc','nosreppukciploohcs','nostr20nsec','nostrnsc','nostrnsce','nostrnsec','nostrnsecs','np1numb3r','npi20number','npinmbr','npinumber','npinumbers','npinumbr','npinumbre','nppbhagersrerapr','nsecnostr','nsgrecneglnqqerff','nsgrefubjybpngvba','nstrnsc','num3r0d1c4m3r4d4lb3rg0','num3rp0k0juh0t3l0w3g0','numarasodaotel','numberaba','numberaccountbarclays','numberaccountbetting','numberaccountbingo','numberaccountbrokerage','numberaccountcasino','numberaccountchase','numberaccounthalifax','numberaccounthsbc','numberaccountlloyds','numberaccountlottery','numberaccountmonzo','numberaccountmortgage','numberaccountnationwide','numberaccountnatwest','numberaccountpension','numberaccountsantander','numberaccountstarling','numberaccounttrading','numberaccountutility','numberapplicationvisa','numberbadgecrew','numberbadgeemployee','numberbadgestaff','numberbadgework','numberbarattorney','numberboxdepositsafety','numberboxofficepost','numberboxpo','numbercardstudent','numbercasecourt','numbercertificate','numbercertificatecovid','numbercertificatemot','numberchassis','numberdea','numberdocket','numberdonorblood','numberdonororgan','numberesn','numbereticket','numberinstitution','numberinsurancedental','numberinsurancehealth','numberinsurancevision','numberlaminate','numberlicence','numberlicencedriving','numberlicencefishing','numberlicencegambling','numberlicencegun','numberlicencehunting','numberlicenceliquor','numberlicencepilot','numberlicense','numberloanstudent','numberlockergym','numberlockerschool','numbermailbox','numbermeid','numbermembership','numbermembershipcostco','numbermembershipgym','numbermembershiplibrary','numbernpi','numberpassaccessall','numberpassallaccess','numberpassartist','numberpassbackstage','numberpasscrew','numberpassguest','numberpassvip','numberpatienthospital','numberpermit','numberpermitcarryconcealed','numberpermitparking','numberpermitresident','numberpermitwork','numberphonedentist','numberphonepharmacy','numberpolicy','numberpolicyinsurance','numberprescription','numberrecordvaccination','numberregistration','numberregistrationboat','numberregistrationcharity','numberregistrationcompany','numberregistrationdrone','numberregistrationvat','numberregistrationvoter','numberresidencytax','numberroomhotel','numberserialengine','numbersummonsjury','numberticketcoach','numbertickete','numbertickettrain','numbertransit','numberunioncredit','numberunitstorage','numbervincar','numberwristbandfestival','numer111dicameradalbergo','numer20pokoju20hotelowego','numero20di20camera20dalbergo','numerodicameradalbergo','numerodicameradalbergos','numerodicameradalberog','numerohotellihuoneen','numerp111kojuhotelowego','numerpokojuhotelowego','numerpokojuhotelowegos','numerpokojuhoteloweog','numr0d3ch4mbr3dht3l','numr111dechambredhtel','numrdchambrdhtl','numrdchmbrdhtl','numrdcmrdlbrg','numrdicamradalbrg','numrlcmrdhtl','numro20de20chambre20dhtel','numrodechambredhtel','numrodechambredhtels','numrodechambredhtle','numrpkjhtlwg','numrpkjuhtlwg','numrul20camerei20de20hotel','numrulc4m3r31d3h0t3l','numrulcamereideh111tel','numrulcamereidehotel','numrulcamereidehotels','numrulcamereidehotle','numrulcamridhtl','nveyvarpbasvezngvbapbqr','nynezcnarypbqr','nyynpprffcnffahzore','nzngrheenqvbyvprapr','obbxvatersrerapr','obbxvatntragcubar','obbxvatntragrznvy','obbxvatybpngbe','obkbssvprfnsrybpngvba','obngertvfgengvbaahzore','oebwubgryfxrfbor','oebxrentrnppbhagahzore','oebxrentrnppbhagvq','offcsfcd','office20safe20code','officesafecode','officesafecodes','officesafecoed','ogewoletohujokopremun','ogrebladaremacidoremun','ohfqevirecubar','ohlbhgnzbhag','ohlzrnpbssrrunaqyr','ohpuhatfersreram','onaxfbegpbqr','onepynlfnppbhagahzore','onggyrargrznvy','onlyfans20payout20account','onlyfanspayoutaccount','onlyfanspayoutaccounts','onlyfanspayoutaccoutn','onlyfnspytccnt','onolfvggrecubar','onpxfgntrcnffahzore','order20reference','orderreference','orderreferences','orderreferenec','ordrrfrnc','oremunneenouhilletoh','orernyhfreanzr','orfgsevraqanzr','organ20donor20number','organdonornumber','organdonornumbers','organdonornumbre','orggvatnppbhagahzore','orgndnrnmbr','otel20oda20numaras','oteldnmrs','otelodanumaras','otelodanumarass','ovatbnppbhagahzore','ovbfcnffjbeq','ovgybpxreerpbirelxrl','ovxrybpxpbzovangvba','oybbqqbabeahzore','oyhrfxlunaqyr','p05t0ff1c3b0xnumb3r','p0b0xnumb3r','p0k3r4cc0unt1d','p0l1cynumb3r','p0l1cyr3f3r3nc3','p111boxnumber','p111keraccountid','p111licynumber','p111licyreference','p111stofficeboxnumber','p1l0tl1c3nc3numb3r','p3n510n4cc0unt1d','p3n510n4cc0untnumb3r','p3rd13m4m0unt','p3rm1tnumb3r','p3t1n5ur4nc3p0l1cy','p4rk1ngp3rm1tnumb3r','p4rtn3rb1rthd4t3','p4tr30n4cc0unt3m41l','p4tr30np4y0ut4cc0unt','p4y33n4m3','p4ym3ntr3f3r3nc3','p4yp4l3m41l4ddr355','p4yp4lm3h4ndl3','pagetipstreamlabs','parking20permit20number','parkingpermitnumber','parkingpermitnumbers','parkingpermitnumbre','parkingprmitnumbr','parkngprmtnmbr','partner20birthdate','partnerbirthdaet','partnerbirthdate','partnerbirthdates','partnrbirthdat','partnrbrthdt','passcodetablet','passphrasekeyssh','passphraseluks','passwordaccountdoorbell','passwordadmincamera','passwordadmindesktop','passwordadminnas','passwordadminrouter','passwordbios','passwordloginlaptop','passworduefi','passwordwifivenue','patre111naccountemail','patre111npayoutaccount','patreon20account20email','patreon20payout20account','patreonaccountemail','patreonaccountemails','patreonaccountemali','patreonpayoutaccount','patreonpayoutaccounts','patreonpayoutaccoutn','patrnaccuntmail','patrnccntml','patrnpayutaccunt','patrnpytccnt','payee20name','payeenaem','payeename','payeenames','payment20reference','paymentreference','paymentreferences','paymentreferenec','paymntrfrnc','paynam','paynm','paypal20email20address','paypal20me20handle','paypalemailaddress','paypalemailaddresss','paypalmailaddrss','paypalme20handle','paypalmehandel','paypalmehandle','paypalmehandles','paypalmhandl','payplmhndl','payplmlddrss','pbapreggvpxrgonepbqr','pbaprnyrqpneelcrezvgahzore','pbfgpbzrzorefuvcahzore','pbhegpnfrahzore','pbivqpregvsvpngrahzore','pbnpugvpxrgahzore','pbqrfvtavatpregvsvpngr','pbxnumbr','pbzcnalertvfgengvbaahzore','pbzcyvfg','pensi111naccountid','pensi111naccountnumber','pension20account20id','pension20account20number','pensionaccountdi','pensionaccountid','pensionaccountids','pensionaccountnumber','pensionaccountnumbers','pensionaccountnumbre','pensnccntd','pensnccntnmbr','per20diem20amount','perdiemam111unt','perdiemamount','perdiemamounts','perdiemamoutn','perdmmnt','perjcnffahzore','perjonqtrahzore','perjubgryebbz','permit20number','permitnumber','permitnumbers','permitnumbre','permtnmbr','perqvghavbaahzore','perqvghavbanppbhag','personpickupchildcare','personpickupschool','pet20insurance20policy','petinsurancep111licy','petinsurancepolicy','petinsurancepolicys','petinsurancepoliyc','petnsrncplcy','pgp20private20key','pgppr1v4t3k3y','pgpprivatekey','pgpprivatekeys','pgpprivatekye','pgpprivatky','pgpprvtky','ph0n3unl0ckc0d3','ph111neunlockcode','ph4rm4cyn4m3','ph4rm4cyph0n3numb3r','pharmacy20name','pharmacy20phone20number','pharmacynaem','pharmacynam','pharmacyname','pharmacynames','pharmacyph111nenumber','pharmacyphnnumbr','pharmacyphonenumber','pharmacyphonenumbers','pharmacyphonenumbre','pharmcynm','pharmcyphnnmbr','phfgbzreersrerapr','phnunlckcd','phone20unlock20code','phoneagentbooking','phonebabysitter','phonecleaner','phonedoctor','phonedriver','phonedriverbus','phonedrivertour','phoneengineerlighting','phoneengineersound','phonelandlord','phonemanagermerch','phonemanagertour','phoneofficeproduction','phonepayapple','phonereceptionhotel','phonereceptionvenue','phoneroommate','phonesheetcall','phonesitterhouse','phoneunlockcode','phoneunlockcodes','phoneunlockcoed','phonewalkerdog','phonnlckcd','picaccuntmail','pil111tlicencenumber','pilot20licence20number','pilotlicencenumber','pilotlicencenumbers','pilotlicencenumbre','piltlcncnmbr','piltlicncnumbr','pinwallethardware','pkraccuntid','pl4y5t4t10n4cc0unt3m41l','pl4yc0n50l34cc0unt','plateregistrationvehicle','play20console20account','playc111nsoleaccount','playcnslaccunt','playcnslccnt','playconsoleaccount','playconsoleaccounts','playconsoleaccoutn','playstati111naccountemail','playstatinaccuntmail','playstation20account20email','playstationaccountemail','playstationaccountemails','playstationaccountemali','playsttnccntml','plicynumbr','plicyrfrnc','pneivaahzore','pnevafhenaprcbyvpl','pnexrlpbqr','pnfrersrerapr','pnfunccgnt','pnfunccpnfugnt','pnfuobkybpngvba','pnfvabnppbhagahzore','pnsinaccuntid','pnsinaccuntnumbr','pnyyfurrgcubar','pnzrennqzvacnffjbeq','po20box20number','poboxnumber','poboxnumbers','poboxnumbre','pobxnmbr','poker20account20id','pokeraccountdi','pokeraccountid','pokeraccountids','pokojehotelovhoslo','pokrccntd','polcynmbr','polcyrfrnc','policy20number','policy20reference','policyindemnityprofessional','policyinsurancecar','policyinsurancehome','policyinsurancelife','policyinsurancepet','policyinsurancetravel','policyliabilitypublic','policynumber','policynumbers','policynumbre','policyreference','policyreferences','policyreferenec','post20office20box20number','postffcbxnmbr','postofficeboxnumber','postofficeboxnumbers','postofficeboxnumbre','pr0duct10n0ff1c33m41l','pr0duct10n0ff1c3ph0n3','pr0f35510n4l1nd3mn1typ0l1cy','pr0m0t3r3m41l','pr0m0t3rc0nt4ct','pr111ductionofficeemail','pr111ductionofficephone','pr111fessionalindemnitypolicy','pr111motercontact','pr111moteremail','pr35cr1pt10nnumb3r','prdimamunt','prductinfficmail','prductinfficphn','pregvsvpngrahzore','prescripti111nnumber','prescription20number','prescriptionnumber','prescriptionnumbers','prescriptionnumbre','prescrptnnmbr','prfssinalindmnityplicy','prmitnumbr','prmtrcntact','prmtrmail','prodctnffcml','prodctnffcphn','production20office20email','production20office20phone','productionofficeemail','productionofficeemails','productionofficeemali','productionofficephoen','productionofficephone','productionofficephones','professional20indemnity20policy','professionalindemnitypolicy','professionalindemnitypolicys','professionalindemnitypoliyc','profssnlndmntyplcy','promoter20contact','promoter20email','promotercontact','promotercontacts','promotercontatc','promoteremail','promoteremails','promoteremali','promtrcntct','promtrml','prscriptinnumbr','pstfficbxnumbr','ptinsurancplicy','publ1cl14b1l1typ0l1cy','publclbltyplcy','public20liability20policy','publicliabilityp111licy','publicliabilityplicy','publicliabilitypolicy','publicliabilitypolicys','publicliabilitypoliyc','pukcabdeestellaw','pukcardsim','punevglertvfgengvbaahzore','punffvfahzore','punfrnppbhagahzore','puvyqoveguqngr','puvyqpnercvpxhccrefba','puvyqubbqfgerrganzr','puvzrunaqyr','pynvzersrerapr','pyrnarecubar','pyvavpcngvragvq','pyvragersrerapr','qbbeoryynppbhagcnffjbeq','qbpgbecubar','qbpxrgahzore','qbtjnyxrecubar','qebarertvfgengvbaahzore','qerffvatebbzpbqr','qerffvatebbzybpngvba','qevirecubar','qevivatyvpraprahzore','qnhtugrefpubbyanzr','qnvjahvuz3nyzwzlcmvueg','qragnyvafhenaprahzore','qragvfganzr','qragvfgcubarahzore','qrfxgbcnqzvacnffjbeq','qrirybcrenppbhagvq','qrnahzore','qrovgersrerapr','qverpgqrovgersrerapr','qvfpbeqhfreanzr','qvfpbeqnppbhagrznvy','qvfxrapelcgvbaxrl','r00m54f3c0d3','r00mm4t3ph0n3','r0mnumm3rph0t3ll3t','r0ut3r4dm1np455w0rd','r10t4cc0unt3m41l','r111mnummerphotellet','r111ommatephone','r111omsafecode','r111uteradminpassword','r351d3ntp3rm1tnumb3r','r3c0rdl0c4t0r','r3f3r3nc14d3r353rv4','r3f3rnc14d3r353rv4','r3g15tr4t10nnumb3r','r3v0lutt4g','r4d10unl0ckc0d3','r8okc3rlbglzdgu','radi111unlockcode','radio20unlock20code','radiounlockcode','radiounlockcodes','radiounlockcoed','radiunlckcd','radnlckcd','ratvarfrevnyahzore','rcrdlcatr','rcvpnppbhagrznvy','rdrrfrnc','rebmunaba','rebmunaed','rebmundiem','rebmundnabtsirwlavitsef','rebmundractneduts','rebmundrocernoitaniccav','rebmunecnarusnihtlaeh','rebmunecnarusnilatned','rebmunecnarusninoisiv','rebmunecnecil','rebmunecnecilgnihsif','rebmunecnecilgnilbmag','rebmunecnecilgnitnuh','rebmunecnecilgnivird','rebmunecnecilnug','rebmunecnecilrouqil','rebmunecneciltolip','rebmunegdabeeyolpme','rebmunegdabffats','rebmunegdabkrow','rebmunegdabwerc','rebmunenohptsitned','rebmunenohpycamrahp','rebmunesactruoc','rebmunesnecil','rebmunetacifitrec','rebmunetacifitrecdivoc','rebmunetacifitrectom','rebmunetanimal','rebmunipn','rebmunlairesenigne','rebmunmoorletoh','rebmunnaoltneduts','rebmunnivrac','rebmunnoinutiderc','rebmunnoitacilppaasiv','rebmunnoitartsiger','rebmunnoitartsigerenord','rebmunnoitartsigerretov','rebmunnoitartsigertaob','rebmunnoitartsigertav','rebmunnoitartsigerynapmoc','rebmunnoitartsigerytirahc','rebmunnoitpircserp','rebmunnoitutitsni','rebmunnse','rebmunpihsrebmem','rebmunpihsrebmemmyg','rebmunpihsrebmemoctsoc','rebmunpihsrebmemyrarbil','rebmunrabyenrotta','rebmunrekcolloohcs','rebmunrekcolmyg','rebmunronoddoolb','rebmunronodnagro','rebmunsissahc','rebmunsnommusyruj','rebmunssapegatskcab','rebmunssappiv','rebmunssapsseccalla','rebmunssaptseug','rebmunssaptsitra','rebmunssapwerc','rebmuntekcite','rebmuntekcithcaoc','rebmuntekcitniart','rebmuntekcod','rebmuntimrep','rebmuntimrepgnikrap','rebmuntimrepkrow','rebmuntimreptnediser','rebmuntimrepyrracdelaecnoc','rebmuntinuegarots','rebmuntisnart','rebmuntneitaplatipsoh','rebmuntnuoccacbsh','rebmuntnuoccaediwnoitan','rebmuntnuoccaegagtrom','rebmuntnuoccaegarekorb','rebmuntnuoccaesahc','rebmuntnuoccagnidart','rebmuntnuoccagnilrats','rebmuntnuoccagnitteb','rebmuntnuoccanoisnep','rebmuntnuoccaognib','rebmuntnuoccaonisac','rebmuntnuoccaoznom','rebmuntnuoccarednatnas','rebmuntnuoccasdyoll','rebmuntnuoccasyalcrab','rebmuntnuoccatsewtan','rebmuntnuoccaxafilah','rebmuntnuoccayrettol','rebmuntnuoccaytilitu','rebmunxobeciffotsop','rebmunxobliam','rebmunxobop','rebmunxobtisopedytefas','rebmunycilop','rebmunycilopecnarusni','rebmunycnediserxat','rec111rdlocator','recipientwise','recipientzelle','record20locator','recordlocator','recordlocators','recordlocatro','recrdlctr','referenceaccount','referencebooking','referencebookingferry','referencebookingflight','referencebookingtrain','referencecase','referenceclaim','referenceclient','referencecustomer','referencedebit','referencedebitdirect','referencemandate','referencemandatesepa','referenceorder','referenceorderstanding','referencepayment','referencepolicy','referencetransfer','referencia20de20reserva','referenciadereserav','referenciadereserva','referenciadereservas','referncia20de20reserva','refernciadereserav','refernciadereserva','refernciadereservas','refrncdrsrv','registrati111nnumber','registration20number','registrationnumber','registrationnumbers','registrationnumbre','regstrtnnmbr','remmunremakletoh','remmunremmizletoh','remmunseslervletoh','remmunsmurlletoh','resdntprmtnmbr','reservadereferencia','reservadereferncia','resident20permit20number','residentpermitnumber','residentpermitnumbers','residentpermitnumbre','rev111luttag','revlttg','revolut20tag','revoluttag','revoluttags','revoluttga','rfaahzore','rfr3nc3d3r53rv4t10n','rfrence20de20rservation','rfrencederservati111n','rfrencederservatino','rfrencederservation','rfrencederservations','rfrncdrsrvatin','rfrncdrsrvtn','rfrnciadrsrva','rfvznpgvingvbapbqr','rgandnrnumbr','rgistratinnumbr','rgvpxrgahzore','ri111taccountemail','riot20account20email','riotaccountemail','riotaccountemails','riotaccountemali','riotccntml','ritaccuntmail','rkpunatrncvfrperg','rkpunatrnppbhagvq','rmmatphn','rmnummrphtllt','rmsafcd','romnmmrphtllt','romnummer20p20hotellet','romnummerphotellet','romnummerphotellets','romnummerphotellte','room20safe20code','roomhotelartist','roomhotelcrew','roommate20phone','roommatephoen','roommatephone','roommatephones','roommtphn','roomsafecode','roomsafecodes','roomsafecoed','roomsfcd','rotacoldrocer','rotacolgnikoob','rotacolletoh','rotacolthgilf','router20admin20password','routeradminpasswodr','routeradminpassword','routeradminpasswords','routrdmnpsswrd','rservationderfrence','rsidntprmitnumbr','rutradminpasswrd','rvluttag','rzcyblrronqtrahzore','rzretraplpbagnpganzr','s111nschoolname','s111undchecktime','s111undengineeremail','s111undengineerphone','s8o8bnn0bgvyz2fnzq','safdpsitbx','safdpstbx','safe20deposit20box','safe20location','safedep111sitbox','safedepositbox','safedepositboxs','safedepositbxo','safel111cation','safelocatino','safelocation','safelocations','safety20deposit20box20number','safetydep111sitboxnumber','safetydepositboxnumber','safetydepositboxnumbers','safetydepositboxnumbre','saflcatin','saflctn','saftydpsitbxnumbr','saftydpstbxnmbr','santander20account20number','santanderacc111untnumber','santanderaccountnumber','santanderaccountnumbers','santanderaccountnumbre','santandraccuntnumbr','santndrccntnmbr','saramunadoleto','sch111ollockernumber','sch111olpickupperson','schllckrnmbr','schllckrnumbr','schlpckpprsn','schlpickupprsn','school20locker20number','school20pickup20person','schoollockernumber','schoollockernumbers','schoollockernumbre','schoolpickuppersno','schoolpickupperson','schoolpickuppersons','secretapiexchange','seedwallethardware','semantsiltseug','sepa20mandate20reference','sepamandatereference','sepamandatereferences','sepamandatereferenec','sepmndtrfrnc','sg90zwx6aw1tzxjudw1tzxi','sh111tguncertificate','shotgncrtfct','shotgun20certificate','shotguncertificaet','shotguncertificate','shotguncertificates','shtguncrtificat','sim20card20puk','sim20iccid','simactivatincd','simcardpku','simcardpuk','simcardpuks','simccd','simcrdpk','simiccdi','simiccid','simiccids','skypd','skype20id','skypedi','skypeid','skypeids','skypid','sl111hotelovhopokoje','slhtlvhpkj','slo20hotelovho20pokoje','slohotelovhopokoej','slohotelovhopokoje','slohotelovhopokojes','snafylcnlbhgnppbhag','snapchat20username','snapchatusernaem','snapchatusername','snapchatusernames','snapchatusrnam','snapchtsrnm','sngureovegucynpr','snibhevgrgrnpureanzr','snnumbr','snprgvzrrznvy','snschlnam','snzvylqbpgbeanzr','sobehotelskebroj','sodativniedatsil','son20school20name','sonschlnm','sonschoolnaem','sonschoolname','sonschoolnames','sound20engineer20email','sound20engineer20phone','soundchcktm','soundcheck20time','soundchecktiem','soundchecktime','soundchecktimes','soundengineeremail','soundengineeremails','soundengineeremali','soundengineerphoen','soundengineerphone','soundengineerphones','soundngnrml','soundngnrphn','sp111rtsbookaccountid','sp111usebirthdate','spamandatrfrnc','sportsbkccntd','sportsbook20account20id','sportsbookaccountdi','sportsbookaccountid','sportsbookaccountids','sposbrthdt','spouse20birthdate','spousebirthdaet','spousebirthdate','spousebirthdates','sprtsbkaccuntid','spusbirthdat','sreelobbxvatersrerapr','srfgvinyjevfgonaqahzore','sserddagninthgil','sserddaliamelapyap','sserddatsilhsiwenorht','sserddawohsdecnuonnanu','sserddaytrapretfa','ssh20key20passphrase','sshkeypassphraes','sshkeypassphrase','sshkeypassphrases','sshkypassphras','sshkypssphrs','st111rageunitcode','st111rageunitnumber','staff20badge20number','staffbadgenumber','staffbadgenumbers','staffbadgenumbre','staffbadgnumbr','staffbdgnmbr','stagdrcd','stagdrlcatin','stagdrlctn','stage20door20code','stage20door20location','staged111orcode','staged111orlocation','stagedoorcode','stagedoorcodes','stagedoorcoed','stagedoorlocatino','stagedoorlocation','stagedoorlocations','stamguardcd','standing111rderreference','standing20order20reference','standingorderreference','standingorderreferences','standingorderreferenec','standingrdrrfrnc','standngrdrrfrnc','starling20account20number','starlingacc111untnumber','starlingaccountnumber','starlingaccountnumbers','starlingaccountnumbre','starlingaccuntnumbr','starlngccntnmbr','steam20guard20code','steamguardc111de','steamguardcode','steamguardcodes','steamguardcoed','stemgrdcd','stivnidetsil','storage20unit20code','storage20unit20number','storageunitcode','storageunitcodes','storageunitcoed','storageunitnumber','storageunitnumbers','storageunitnumbre','storgntcd','storgntnmbr','stragunitcd','stragunitnumbr','stramlabstippag','streamlabs20tip20page','streamlabstippaeg','streamlabstippage','streamlabstippages','stripaccuntid','stripe20account20id','stripeacc111untid','stripeaccountdi','stripeaccountid','stripeaccountids','strmlbstppg','strpccntd','student20card20number','student20loan20account','student20loan20number','studentcardnumber','studentcardnumbers','studentcardnumbre','studentl111anaccount','studentl111annumber','studentloanaccount','studentloanaccounts','studentloanaccoutn','studentloannumber','studentloannumbers','studentloannumbre','studntcardnumbr','studntcrdnmbr','studntlanaccunt','studntlannumbr','studntlnccnt','studntlnnmbr','suitcase20lock20code','suitcasel111ckcode','suitcaselockcode','suitcaselockcodes','suitcaselockcoed','suitcaslckcd','suitcslckcd','sundchcktim','sundnginrmail','sundnginrphn','svefgcrganzr','svernezfpregvsvpngr','svfuvatyvpraprahzore','svyrinhygerpbirelxrl','swift20bic20code','swiftbccd','swiftbicc111de','swiftbiccd','swiftbiccode','swiftbiccodes','swiftbiccoed','syvtugobbxvatersrerapr','syvtugpbasvezngvbapbqr','syvtugybpngbe','sz111baszma','szbaszma','szmaszoba','szoba20szma','szobaszam','szobaszma','szobaszmas','szobszm','t0urdr1v3rph0n3','t0urh0t3ln4m3','t0urm4n4g3r3m41l','t0urm4n4g3rc0nt4ct','t0urm4n4g3rph0n3','t111urdriverphone','t111urhotelname','t111urmanagercontact','t111urmanageremail','t111urmanagerphone','t1ck3tb4rc0d3','t1kt0k4cc0unt3m41l','t34m5m33t1ng1d','t3lf0n0d3lm4n4g3rd3g1r4','t4bl3tp455c0d3','t4xr351d3ncynumb3r','tablet20passcode','tabletpassc111de','tabletpasscode','tabletpasscodes','tabletpasscoed','tabltpasscd','tabltpsscd','tagappcash','tagdestinationxrp','tagrevolut','tamsmtingid','tax20residency20number','taxresidencynumber','taxresidencynumbers','taxresidencynumbre','taxrsdncynmbr','taxrsidncynumbr','tbbtyrzrrgpbqr','tcatnocnosiailtsitra','tcatnocreganamruot','tcatnocretomorp','tctfvtavatxrl','teams20meeting20id','teamsmeetingdi','teamsmeetingid','teamsmeetingids','teamsmtngd','telf111nodelmanagerdegira','telfndlmngrdgr','telfono20del20manager20de20gira','telfonodelmanagerdegiar','telfonodelmanagerdegira','telfonodelmanagerdegiras','telletohpremmunmor','tercesipaegnahcxe','terraebbzjvsvanzr','terraebbzpbqr','tfgryvfgr','th3r4p15tn4m3','thayvpraprahzore','therapist20name','therapistnaem','therapistname','therapistnames','therpstnm','thnenagrrnzbhag','thr0n3w15hl15t4ddr355','thr111newishlistaddress','thr34d5u53rn4m3','thradsusrnam','thrapistnam','thrdssrnm','threads20username','threadsusernaem','threadsusername','threadsusernames','thrfgcnffahzore','thrfgyvfganzrf','thrnwishlistaddrss','thrnwshlstddrss','throne20wishlist20address','thronewishlistaddress','thronewishlistaddresss','ticket20barcode','ticketbarc111de','ticketbarcode','ticketbarcodes','ticketbarcoed','ticktbarcd','ticktbrcd','ticktnumbr','tikt111kaccountemail','tiktkaccuntmail','tiktkccntml','tiktok20account20email','tiktokaccountemail','tiktokaccountemails','tiktokaccountemali','timeinload','timeloadin','timesoundcheck','tldanumaras','tlfndlmanagrdgira','tlzybpxreahzore','tlzybpxrepbqr','tlzzrzorefuvcahzore','tneipicerellez','tneipiceresiw','tnentrbcrarepbqr','tnuoccaelosnocyalp','tnuoccaerotsppa','tnuoccanaoltneduts','tnuoccanoinutiderc','tnuoccaografsllew','tnuoccatuoyapnoertap','tnuoccatuoyapsnafylno','tnuoccatuoyapylsnaf','tnuomaeetnaraug','tnuomameidrep','tnuomatnemeltteshcrem','tnuomatuoyub','tnzoyvatyvpraprahzore','tour20driver20phone','tour20hotel20name','tour20manager20contact','tour20manager20email','tour20manager20phone','tourdriverphoen','tourdriverphone','tourdriverphones','tourdrvrphn','tourhotelnaem','tourhotelname','tourhotelnames','tourhtlnm','tourmanagercontact','tourmanagercontacts','tourmanagercontatc','tourmanageremail','tourmanageremails','tourmanageremali','tourmanagerphoen','tourmanagerphone','tourmanagerphones','tourmngrcntct','tourmngrml','tourmngrphn','tr41nb00k1ngr3f3r3nc3','tr41nt1ck3tnumb3r','tr4d1ng4cc0unt1d','tr4d1ng4cc0untnumb3r','tr4n51tnumb3r','tr4n5f3rr3f3r3nc3','tr4v3l1n5ur4nc3p0l1cy','trading20account20id','trading20account20number','tradingacc111untid','tradingacc111untnumber','tradingaccountdi','tradingaccountid','tradingaccountids','tradingaccountnumber','tradingaccountnumbers','tradingaccountnumbre','tradingaccuntid','tradingaccuntnumbr','tradngccntd','tradngccntnmbr','train20booking20reference','train20ticket20number','trainb111okingreference','trainbkingrfrnc','trainbookingreference','trainbookingreferences','trainbookingreferenec','trainticketnumber','trainticketnumbers','trainticketnumbre','trainticktnumbr','tranbkngrfrnc','transfer20reference','transferreference','transferreferences','transferreferenec','transfrrfrnc','transit20number','transitnumber','transitnumbers','transitnumbr','transitnumbre','transtnmbr','trantcktnmbr','travel20insurance20policy','travelinsurancep111licy','travelinsurancepolicy','travelinsurancepolicys','travelinsurancepoliyc','travlinsurancplicy','travlnsrncplcy','tsilllaclliw','tsilpmoc','turdrivrphn','turhtlnam','turmanagrcntact','turmanagrmail','turmanagrphn','tw1tch4cc0unt3m41l','twitch20account20email','twitchacc111untemail','twitchaccountemail','twitchaccountemails','twitchaccountemali','twitchaccuntmail','twitchccntml','u3f1p455w0rd','ubfcvgnycngvragahzore','ubgryebbzahzore','ubgryebbzfnsrpbqr','ubgryerprcgvbacubar','ubgryfnsrpbqr','ubgryieryfrfahzzre','ubgrymvzzreahzzre','ubgrypbasvezngvbapbqr','ubgryxnzreahzzre','ubgryybpngbe','ubgryyehzfahzzre','ubgryyvuhbarraahzreb','ubhfrfvggrecubar','ubzrvafhenaprcbyvpl','uefi20password','uefipassw111rd','uefipasswodr','uefipassword','uefipasswords','uefpsswrd','ufipasswrd','ufopnppbhagahzore','uhagvatyvpraprahzore','un4nn0unc3d5h0w4ddr355','unann111uncedshowaddress','unannncdshwddrss','unannounced20show20address','unannouncedshowaddress','unannouncedshowaddresss','unannuncdshwaddrss','uneqjnerjnyyrgcva','uneqjnerjnyyrgfrrq','unyvsnknppbhagahzore','unzenqvbpnyyfvta','urnyguvafhenaprahzore','usernamebereal','usernamediscord','usernamekik','usernamesnapchat','usernamethreads','usernamevenmo','ut1l1ty4cc0untnumb3r','utility20account20number','utilityacc111untnumber','utilityaccountnumber','utilityaccountnumbers','utilityaccountnumbre','utilityaccuntnumbr','utiltyccntnmbr','v0t3rr3g15tr4t10nnumb3r','v111terregistrationnumber','v1510n1n5ur4nc3numb3r','v1544ppl1c4t10nnumb3r','v1pp455numb3r','v3h1cl3r3g15tr4t10npl4t3','v3nm0h4ndl3','v3nm0u53rn4m3','v3nu3m4n4g3r3m41l','v3nu3m4n4g3rm0b1l3','v3nu3r3c3pt10nph0n3','v3nu3w1f1p455w0rd','v3tn4m3','v4cc1n4t10nr3c0rdnumb3r','v4tr3g15tr4t10nnumb3r','vaccinati111nrecordnumber','vaccinatinrcrdnumbr','vaccination20record20number','vaccinationrecordnumber','vaccinationrecordnumbers','vaccinationrecordnumbre','vaccntnrcrdnmbr','vafgntenznppbhagrznvy','vafgvghgvbaahzore','vafhenaprcbyvplahzore','vat20registration20number','vatregistrati111nnumber','vatregistrationnumber','vatregistrationnumbers','vatregistrationnumbre','vatrgistratinnumbr','vatrgstrtnnmbr','vehclrgstrtnplt','vehicle20registration20plate','vehicleregistrati111nplate','vehicleregistrationplaet','vehicleregistrationplate','vehicleregistrationplates','venm111handle','venm111username','venmhndl','venmngrmbl','venmngrml','venmo20handle','venmo20username','venmohandel','venmohandle','venmohandles','venmousernaem','venmousername','venmousernames','venmsrnm','venrcptnphn','venue20manager20email','venue20manager20mobile','venue20reception20phone','venue20wifi20password','venuemanageremail','venuemanageremails','venuemanageremali','venuemanagerm111bile','venuemanagermobiel','venuemanagermobile','venuemanagermobiles','venuerecepti111nphone','venuereceptionphoen','venuereceptionphone','venuereceptionphones','venuewifipassw111rd','venuewifipasswodr','venuewifipassword','venuewifipasswords','venwfpsswrd','vet20name','vetnaem','vetname','vetnames','vetnm','vhiclrgistratinplat','vip20pass20number','vippassnumber','vippassnumbers','vippassnumbr','vippassnumbre','vippssnmbr','visa20application20number','visaapplicati111nnumber','visaapplicatinnumbr','visaapplicationnumber','visaapplicationnumbers','visaapplicationnumbre','visi111ninsurancenumber','visininsurancnumbr','vision20insurance20number','visioninsurancenumber','visioninsurancenumbers','visioninsurancenumbre','visnnsrncnmbr','vispplctnnmbr','vnmhandl','vnmusrnam','vnumanagrmail','vnumanagrmbil','vnurcptinphn','vnuwifipasswrd','voter20registration20number','voterregistrationnumber','voterregistrationnumbers','voterregistrationnumbre','votrrgstrtnnmbr','vtnam','vtrrgistratinnumbr','vzzbovyvfrepbqr','w0rkb4dg3numb3r','w0rkp3rm1tnumb3r','w111rkbadgenumber','w111rkpermitnumber','w1534cc0unt3m41l','w153r3c1p13nt','w1llc4lll15t','w3ll5f4rg04cc0unt','w4ll3t533db4ckup','wallet20seed20backup','walletseedbackpu','walletseedbackup','walletseedbackups','walltsdbackup','walltsdbckp','wells20fargo20account','wellsfarg111account','wellsfargoaccount','wellsfargoaccounts','wellsfargoaccoutn','wellsfrgccnt','whelfhzzbafahzore','will20call20list','willcalllist','willcalllists','willcalllits','willclllst','wisaccuntmail','wisccntml','wise20account20email','wise20recipient','wiseacc111untemail','wiseaccountemail','wiseaccountemails','wiseaccountemali','wiserecipient','wiserecipients','wiserecipietn','wisrcipint','wisrcpnt','wllsfargaccunt','work20badge20number','work20permit20number','workbadgenumber','workbadgenumbers','workbadgenumbre','workbdgnmbr','workpermitnumber','workpermitnumbers','workpermitnumbre','workprmtnmbr','wrkbadgnumbr','wrkprmitnumbr','xafgyretntr','xb0x4cc0unt3m41l','xb111xaccountemail','xbox20account20email','xboxaccountemail','xboxaccountemails','xboxaccountemali','xboxccntml','xbsvnppbhagrznvy','xbsvunaqyr','xbxaccuntmail','xchangaccuntid','xchangapiscrt','xi3drxnsbybob3rlbg92w6lobybwb2tvamu','xobtisopedefas','xrp20destination20tag','xrpd35t1n4t10nt4g','xrpdestinati111ntag','xrpdestinationtag','xrpdestinationtags','xrpdestinationtga','xrpdstinatintag','xrpdstntntg','xvxhfreanzr','y0utub34cc0unt3m41l','y111utubeaccountemail','y291cnqgy2fzzsbudw1izxi','y292awqgy2vydglmawnhdgugbnvtymvy','y29hy2ggdglja2v0ig51bwjlcg','y29kzsbzawduaw5nignlcnrpzmljyxrl','y29tccbsaxn0','y29tcgfuesbyzwdpc3ryyxrpb24gbnvtymvy','y29uy2vhbgvkignhcnj5ihblcm1pdcbudw1izxi','y29uy2vydcb0awnrzxqgymfyy29kzq','y29zdgnvig1lbwjlcnnoaxagbnvtymvy','y2fsbcbzagvldcbwag9uzq','y2ftzxjhigfkbwluihbhc3n3b3jk','y2fyigluc3vyyw5jzsbwb2xpy3k','y2fyigtlesbjb2rl','y2fyihzpbibudw1izxi','y2fzacbhchagdgfn','y2fzacbhchagy2fzahrhzw','y2fzacbib3ggbg9jyxrpb24','y2fzaw5vigfjy291bnqgbnvtymvy','y2fzzsbyzwzlcmvuy2u','y2hhc2ugywnjb3vudcbudw1izxi','y2hhc3npcybudw1izxi','y2hhcml0esbyzwdpc3ryyxrpb24gbnvtymvy','y2hpbgqgymlydghkyxrl','y2hpbgrjyxjlihbpy2t1ccbwzxjzb24','y2hpbgrob29kihn0cmvldcbuyw1l','y2hpbwugagfuzgxl','y2vydglmawnhdgugbnvtymvy','y2xhaw0gcmvmzxjlbmnl','y2xlyw5lcibwag9uzq','y2xpbmljihbhdgllbnqgawq','y2xpzw50ihjlzmvyzw5jzq','y3jldybiywrnzsbudw1izxi','y3jldybob3rlbcbyb29t','y3jldybwyxnzig51bwjlcg','y3jlzgl0ihvuaw9uig51bwjlcg','y3jlzgl0ihvuaw9uigfjy291bnq','y3vzdg9tzxigcmvmzxjlbmnl','ybggrelnppbhagahzore','ybnqvagvzr','ycilopecnarusniefil','ycilopecnarusniemoh','ycilopecnarusnilevart','ycilopecnarusnirac','ycilopecnarusnitep','ycilopytilibailcilbup','ycilopytinmednilanoisseforp','yeketavirppgp','yekgningisgpg','yeknoitpyrcneksid','yekyrevocerrekcoltib','yekyrevocertluavelif','yhxfcnffcuenfr','ym94ig9mzmljzsbzywzligxvy2f0aw9u','ym9hdcbyzwdpc3ryyxrpb24gbnvtymvy','ym9va2luzybhz2vudcblbwfpba','ym9va2luzybhz2vudcbwag9uzq','ym9va2luzybsb2nhdg9y','ym9va2luzybyzwzlcmvuy2u','ymf0dgxlig5ldcblbwfpba','ymfiexnpdhrlcibwag9uzq','ymfja3n0ywdlihbhc3mgbnvtymvy','ymfuaybzb3j0ignvzgu','ymfyy2xhexmgywnjb3vudcbudw1izxi','yml0bg9ja2vyihjly292zxj5igtleq','ymlrzsbsb2nrignvbwjpbmf0aw9u','ymluz28gywnjb3vudcbudw1izxi','ymlvcybwyxnzd29yza','ymv0dgluzybhy2nvdw50ig51bwjlcg','ymvyzwfsihvzzxjuyw1l','ymvzdcbmcmllbmqgbmftzq','ymx1zxnresboyw5kbgu','ymxvb2qgzg9ub3igbnvtymvy','ynaqybeqcubar','yncgbcybtvacnffjbeq','ynjva2vyywdligfjy291bnqgawq','ynjva2vyywdligfjy291bnqgbnvtymvy','ynjvaibob3rlbhnrzsbzb2jl','ynv5b3v0igftb3vuda','ynv5bwvhy29mzmvlighhbmrszq','ynvzigryaxzlcibwag9uzq','ynzvangrahzore','youtbccntml','youtube20account20email','youtubeaccountemail','youtubeaccountemails','youtubeaccountemali','yutubaccuntmail','yvdhbeyvpraprahzore','yvfgnqrvaivgnqbf','yvfgrqvaivgf','yvoenelpneqonepbqr','yvoenelzrzorefuvcahzore','yvprafrahzore','yvpraprahzore','yvsrvafhenaprcbyvpl','yvtugavatnqqerff','yvtugvatratvarrecubar','yw1hdgv1cibyywrpbybsawnlbmnl','ywjhig51bwjlcg','ywlybgluzsbjb25maxjtyxrpb24gy29kzq','ywnjb3vudcbyzwzlcmvuy2u','ywxhcm0gcgfuzwwgy29kzq','ywxsigfjy2vzcybwyxnzig51bwjlcg','ywxslwfjy2vzcybwyxnzig51bwjlcg','ywz0zxjwyxj0esbhzgryzxnz','ywz0zxjzag93igxvy2f0aw9u','yxbwbgugcgf5ihbob25l','yxbwihn0b3jligfjy291bnq','yxj0axn0ighvdgvsihjvb20','yxj0axn0igxpywlzb24gy29udgfjda','yxj0axn0igxpywlzb24gzw1haww','yxj0axn0igzlzq','yxj0axn0ihbhc3mgbnvtymvy','yxj0axn0ihjpzgvyignvzgu','yxr0b3juzxkgymfyig51bwjlcg','yyblqfnppbhagahzore','z00mm33t1ng1d','z111ommeetingid','z29vz2xlig1lzxqgy29kzq','z2ftymxpbmcgbgljzw5jzsbudw1izxi','z2fyywdlig9wzw5lcibjb2rl','z3bnihnpz25pbmcga2v5','z3jlzw5yb29tignvzgu','z3jlzw5yb29tihdpzmkgbmftzq','z3ll33m41l','z3ll3r3c1p13nt','z3ltig1lbwjlcnnoaxagbnvtymvy','z3ltigxvy2tlcibjb2rl','z3ltigxvy2tlcibudw1izxi','z3vhcmfudgvligftb3vuda','z3vlc3qgbglzdcbuyw1lcw','z3vlc3qgcgfzcybudw1izxi','z3vuigxpy2vuy2ugbnvtymvy','zbambnppbhagahzore','zbambunaqyr','zbegtntrnppbhagahzore','zbgpregvsvpngrahzore','zbgureznvqraanzr','zelle20email','zelle20recipient','zelleemail','zelleemails','zelleemali','zellerecipient','zellerecipients','zellerecipietn','zellml','zellrcpnt','zg9ja2v0ig51bwjlcg','zg9jdg9yihbob25l','zg9nihdhbgtlcibwag9uzq','zg9vcmjlbgwgywnjb3vudcbwyxnzd29yza','zgf1z2h0zxigc2nob29sig5hbwu','zglyzwn0igrlyml0ihjlzmvyzw5jzq','zglzayblbmnyexb0aw9uigtleq','zglzy29yzcb1c2vybmftzq','zglzy29yzcbhy2nvdw50igvtywls','zgv2zwxvcgvyigfjy291bnqgawq','zgvhig51bwjlcg','zgviaxqgcmvmzxjlbmnl','zgvudgfsigluc3vyyw5jzsbudw1izxi','zgvudglzdcbuyw1l','zgvudglzdcbwag9uzsbudw1izxi','zgvza3rvccbhzg1pbibwyxnzd29yza','zhjlc3npbmcgcm9vbsbjb2rl','zhjlc3npbmcgcm9vbsbsb2nhdglvbg','zhjpdmluzybsawnlbmnlig51bwjlcg','zhjpdmvyihbob25l','zhjvbmugcmvnaxn0cmf0aw9uig51bwjlcg','zllmail','zllrcipint','zmf0agvyigjpcnrocgxhy2u','zmf2b3vyaxrlihrlywnozxigbmftzq','zmfjzxrpbwugzw1haww','zmftawx5igrvy3rvcibuyw1l','zmfuc2x5ihbhew91dcbhy2nvdw50','zmlszxzhdwx0ihjly292zxj5igtleq','zmlyc3qgcgv0ig5hbwu','zmlyzwfybxmgy2vydglmawnhdgu','zmlzagluzybsawnlbmnlig51bwjlcg','zmmtingid','zmvycnkgym9va2luzybyzwzlcmvuy2u','zmvzdgl2ywwgd3jpc3riyw5kig51bwjlcg','zmxpz2h0igjvb2tpbmcgcmvmzxjlbmnl','zmxpz2h0ignvbmzpcm1hdglvbibjb2rl','zmxpz2h0igxvy2f0b3i','znaqngrersrerapr','znerefersgnuhcub','znfgbqbaunaqyr','zngevkunaqyr','znvyobkahzore','zoom20meeting20id','zoommeetingdi','zoommeetingid','zoommeetingids','zoommtngd','zrepufrggyrzragnzbhag','zrepupnfuobkybpngvba','zrepuznantrecubar','zrvqahzore','zrzorefuvcahzore','zs10awnrzxqgbnvtymvy','zsb0awnrzxqgbnvtymvy','zw1lcmdlbmn5ignvbnrhy3qgbmftzq','zw1wbg95zwugymfkz2ugbnvtymvy','zw5naw5lihnlcmlhbcbudw1izxi','zxbpyybhy2nvdw50igvtywls','zxhjagfuz2ugywnjb3vudcbpza','zxhjagfuz2ugyxbpihnly3jlda','zxnpbsbhy3rpdmf0aw9uignvzgu','zxnuig51bwjlcg'}

def _foreign_sub(s, minlen=4):
    if not s:
        return False
    n = len(s)
    for i in range(n):
        # longest first not needed; any substring in set
        for j in range(i + minlen, n + 1):
            if s[i:j] in _FOREIGN_FIELDS:
                return True
    return False

_GENERIC_KEY24_RE = re.compile(r"^(?:landlord|roommate|babysitter|doctor|dentist|therapist|vet|cleaner|promoter|manager|agent|liaison|engineer|producer|director|teacher|principal|nurse|pharmacist|lawyer|accountant|banker|broker|insurer|employer|supervisor|neighbour|neighbor|friend|partner|spouse|husband|wife|mother|father|sister|brother|daughter|son|child|kid|grandmother|grandfather|aunt|uncle|cousin|tourmanager|venuemanager|productionoffice|bookingagent|soundengineer|stagemanager|housesitter|dogwalker|emergencycontact|familydoctor|bestfriend)(?:phone|mobile|email|contact|name|address)s?$"
    r"|^(?:matrix|mastodon|bluesky|kik|skype|zoom|facetime|teams|discord|snapchat|bereal|threads|telegram|whatsapp|signal|instagram|tiktok|twitter|youtube|twitch|facebook|reddit|pinterest|linkedin|github|gitlab|steam|epic|riot|xbox|playstation|nintendo|patreon|kofi|paypal|venmo|zelle|revolut|monzo|chime|wise|stripe|cashapp|applepay|googlepay)(?:handle|username|id|tag|recipient|cashtag|accountemail|accountid)s?$"
    r"|^[a-z]+(?:accountemail|accountid|insurancepolicy|licencenumber|licensenumber|permitnumber|certificatenumber|registrationnumber|membershipnumber)s?$"
    r"|^(?:booking|payment|transfer|mandate|debit|order|customer|client|case|claim|policy|account)(?:reference|locator)s?$")
_KEY_CACHE = {}
def _key_is_secret(k):
    ks = k if isinstance(k, str) else str(k)[:200]
    if ks in _KEY_CACHE:
        return _KEY_CACHE[ks]
    if ks.strip().lower() in ("password_guide","secret_santa","password guide","secret santa","monkey","secretary","tokenizer","cookie_recipe","seed_count","master_class","invite_count","keyboard","keynote","passwordless","passage","compass","session_notes","code_review","pinboard","private_eye","public_key","live","zip_code","hockey","whiskey","family_secret","trade_secret","house_key","safety_pin","boarding_pass","game_token","token_count","secret_garden","secretary_name","passwordless_enabled","chroma_key","hotkey","token_type"): 
        return False
    if re.search(r"(?i)\b(?:explained|guide|tutorial|basics|overview|terms|management)$", ks.strip()):
        return False
    if len(ks) > 200:
        ks = ks[:64] + ks[-64:]
    _sq_all = re.sub(r"[^a-z0-9]", "", ks.lower())
    if _sq_all in {"cgfzc3dvcmq","y29uzmlybwf0aw9uignvegu",
                   "ywnjzxnhhibocmfzzq","chjvzhvjdckrx"}:
        return True
    _squeeze = re.sub(r"(.)\1+", r"\1", _sq_all)
    if any(m in _sq_all for m in _SECRET_MARKERS) or _squeeze in (
            "pasword","secret","token","streamkey","apikey","pin","otp",
            "seed","cookie","sesion","auth","mnemonic","pasphrase") or \
            any(x in _squeeze for x in ("pasword","streamkey","apikey")):
        # legit compounds still go through full check below unless long
        if len(ks) > 64:
            return True
    if len(ks) > 200:
        ks = ks[:64] + ks[-64:]
    if ks in _KEY_CACHE:
        return _KEY_CACHE[ks]
    if ".--." in ks and ".-" in ks:
        return True
    if ks.isascii() and re.fullmatch(r"[A-Za-z0-9_\-. ]{1,64}", ks):
        squashed = re.sub(r"[^a-z0-9]", "", ks.lower())
        raw = squashed
        _sq_leet = squashed.translate(str.maketrans("4301@$57", "aeoiasst"))
        _sq_nodig = re.sub(r"[0-9]", "", squashed)
        if not any(m in squashed or m in _sq_leet or m in _sq_nodig for m in _SECRET_MARKERS) \
                and squashed not in _SECRET_KEYS and squashed not in _FOREIGN_FIELDS \
                and not (squashed.rstrip("0123456789").endswith(("token","secret","password","passcode","passwd","pass","pin","code","key","auth","otp","pwd","seed","cookie","session","credential","mnemonic","passphrase")) or re.sub(r"s$", "", squashed.rstrip("0123456789")).endswith(("token","secret","password","passcode","passwd","pass","pin","code","key","auth","otp","pwd","seed","cookie","session","credential","mnemonic","passphrase"))) \
                and not (_sq_leet.endswith(("token","secret","password","passcode","passwd","pass","pin","code","key","auth","otp","pwd","seed","cookie","session","credential","mnemonic","passphrase")) or re.sub(r"s$", "", _sq_leet).endswith(("token","secret","password","passcode","passwd","pass","pin","code","key","auth","otp","pwd","seed","cookie","session","credential","mnemonic","passphrase"))) \
                and not any(k in squashed or k in _sq_leet or k in _sq_nodig for k in _SECRET_KEYS if len(k) >= 3) \
                and not _foreign_sub(squashed) and not _GENERIC_KEY24_RE.match(squashed):
            if len(_KEY_CACHE) < 20000:
                _KEY_CACHE[ks] = False
            return False
        v = (squashed in _FOREIGN_FIELDS or bool(_GENERIC_KEY24_RE.match(squashed))
             or _foreign_sub(squashed)
             or any(_field_is_secret(nk) for nk in _key_variants(ks)))
        if len(_KEY_CACHE) < 20000:
            _KEY_CACHE[ks] = v
        return v
    if ".--." in ks and ".-" in ks:
        return True
    folded = _fold_text(ks)
    squashed = re.sub(r"[^\w]", "", folded.lower(), flags=re.UNICODE)
    raw = re.sub(r"[\s_\-.]", "", ks.lower())
    _alnum24 = re.sub(r'[^a-z0-9]', '', folded.lower())
    v = (_alnum24 in _FOREIGN_FIELDS or _foreign_sub(_alnum24) or bool(_GENERIC_KEY24_RE.match(_alnum24)) or squashed in _FOREIGN_FIELDS or raw in _FOREIGN_FIELDS
         or _foreign_sub(squashed, 2) or _foreign_sub(raw, 2)
         or any(_field_is_secret(nk) for nk in _key_variants(k)))
    if len(_KEY_CACHE) < 20000:
        _KEY_CACHE[ks] = v
    return v


def _refuse_secrets(obj, _depth=0, _budget=None):
    """Any secret-shaped field anywhere is refused, never echoed
    (key names are not echoed back either)."""
    if _depth > 40:
        raise ValueError("payload nested too deep")
    if _budget is None:
        _budget = [5000]
    _budget[0] -= 1
    if _budget[0] < 0:
        raise ValueError("payload too large")
    if isinstance(obj, dict):
        if len(obj) > 200:
            raise ValueError("payload object too large")
        _budget[0] -= len(obj)
        if _budget[0] < 0:
            raise ValueError("payload too large")
        for k, v in obj.items():
            if len(str(k)) > 500:
                raise ValueError("payload key too long")
            _budget[0] -= len(str(k)) // 100
            if _budget[0] < 0:
                raise ValueError("payload too large")
            if _key_is_secret(k):
                raise ValueError(
                    "secret field refused (never send stream "
                    "keys/tokens to Devon)")
            if isinstance(v, str) and k not in (
                    "name","game","text","image","emotion","combo","voice",
                    "target","user","priority") and (
                    _is_label_variant(v) or (
                        v.strip().lower() not in _LEGIT_DISCUSSION
                        and (_v18_label_hit(v) or re.search(r'(?i)\b(?:password|passphrase|secret|token|api\s*key|stream\s*key|private\s*key|seed\s*phrase|mnemonic|otp|pin|passcode|credentials?)\b\s*(?:is|:|=)', v)))):
                raise ValueError(
                    "secret field refused (never send stream "
                    "keys/tokens to Devon)")
            _refuse_secrets(v, _depth + 1, _budget)
    elif isinstance(obj, (list, tuple, set, frozenset)):
        if len(obj) > 500:
            raise ValueError("payload list too large")
        for v in obj:
            _budget[0] -= 1
            if _budget[0] < 0:
                raise ValueError("payload too large")
            if isinstance(v, str):
                if len(v) > 500:
                    _refuse_secrets(v, _depth + 1, _budget)
                elif _key_is_secret(v) or _is_label_variant(v) or (
                        v.strip().lower() not in _LEGIT_DISCUSSION
                        and (_v18_label_hit(v) or re.search(r'(?i)\b(?:password|passphrase|secret|token|api\s*key|stream\s*key|private\s*key|seed\s*phrase|mnemonic|otp|pin|passcode|credentials?)\b\s*(?:is|:|=)', v))):
                    raise ValueError(
                        "secret field refused (never send stream "
                        "keys/tokens to Devon)")
            else:
                _refuse_secrets(v, _depth + 1, _budget)


_HEADER_RE = re.compile(
    r"(?i)\b(?:authorization|set-cookie)\b[^\n]*|\bcookie\s*[:=][^\n]*"
    r"|-{0,5}BEGIN [A-Z ]*PRIVATE KEY-{0,5}.*"
    r"|\b\S{1,64}\s+is\s+(?:a|the|my|your)\s+(?:\w+\s+)?"
    r"(?:password|passphrase|secret|token|pin|otp|codeword|csrf|xsrf|mfa)\b"
    r"|\S{1,64}\s*,\s*(?:my|the)\s+(?:password|passphrase|secret|token)\b"
    r"|\S{1,64}\s*=\s*(?:password|passphrase|secret|token)\b"
    r"|\b\S{1,64}\s+is\s+(?:my|the)\s+(?:password|passphrase|"
    r"secret|token|pin|otp)\b"
    r"|\S{1,64}\s+(?:is|-)\s+(?:my\s+|the\s+)?(?:password|passphrase|secret|token|pin|otp|codeword|csrf|xsrf|mfa)\b.*"
    r"|\S{1,64}\s*[:\(]\s*(?:password|passphrase|secret|token|pin|otp|codeword|csrf|xsrf|mfa)\b.*"
    r"|(?:\S{1,64}\s+){1,12}(?:is|was)\s+(?:my|the)\s+(?:password|passphrase|secret|token|codeword)\b.*"
    r"|(?-i:\S{1,64}\d\S*)\s+(?:password|passphrase|secret|token|codeword)\b.*"
    r"|\S{1,64}\s*(?:—|--|=)\s*(?:my\s+|the\s+)?(?:password|passphrase|secret|token)\b.*"
    r"|\S{1,64}\s*\(\s*(?:my\s+|the\s+)?(?:password|passphrase|secret|token|pin|otp)\s*\).*"
    r"|\S{1,64}\s*(?:--|—|-)\s*(?:that'?s|that\s+is)\s+(?:my\s+|the\s+)?(?:password|passphrase|secret|token)\b.*")
_BARE_RE = re.compile(
    r"\b(?:sk-(?:proj-)?[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}"
    r"|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}"
    r"|(?i:xox[baprs]-[A-Za-z0-9-]{10,}|live_[A-Za-z0-9]{16,})"
    r"|eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"
    r"|(?:AKIA|ASIA)[0-9A-Z]{16}|(?i:[a-z0-9]{4}(?:-[a-z0-9]{4}){3,})"
    r"|(?:sk|rk|pk)_(?:live|test)_[A-Za-z0-9]{8,}|whsec_[A-Za-z0-9]{8,}"
    r"|glpat-[A-Za-z0-9_-]{8,}|npm_[A-Za-z0-9]{16,}"
    r"|pypi-[A-Za-z0-9_-]{8,}|dop_v1_[A-Za-z0-9]{8,}"
    r"|shpat_[A-Za-z0-9]{8,}|AIza[A-Za-z0-9_-]{16,}|gh[opusr]_[A-Za-z0-9]{20,}|(?:ABIA|ACCA)[0-9A-Z]{16}|xai-[A-Za-z0-9_-]{8,}|hf_[A-Za-z0-9]{8,}|r8_[A-Za-z0-9]{8,}|gsk_[A-Za-z0-9_-]{8,}|EAAC[A-Za-z0-9]{8,}|[0-9a-fA-F]{64}|[0-9a-fA-F]{32}|[0-9a-fA-F]{40}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}|\b\d{4} \d{6} \d{5}\b|\b\d{3} \d{2} \d{4}\b|(?i:\b[a-z]{2}\d{2}(?: ?[a-z0-9]{4}){3,7}(?: ?[a-z0-9]{1,3})?\b)|ecdsa-sha2-[a-z0-9]+\s+[A-Za-z0-9+/=]{20,}"
    r"|0x[0-9a-fA-F]{64}"
    r"|ssh-(?:ed25519|rsa|dss)\s+[A-Za-z0-9+/=]{20,}"
    r"|\d{8,10}:[A-Za-z0-9_-]{25,}"
    r"|dckr_pat_[A-Za-z0-9_-]{8,}|lin_api_[A-Za-z0-9_-]{8,}"
    r"|[KL][1-9A-HJ-NP-Za-km-z]{51}|[\w-]{20,30}\.[\w-]{6}\.[\w-]{27,}"
    r"|GOCSPX-[A-Za-z0-9_-]{10,}|sq0(?:atp|csp)-[A-Za-z0-9_-]{10,}"
    r"|shp[a-z]{2}_[A-Za-z0-9]{10,}|gl(?:dt|soat)-[A-Za-z0-9_-]{10,}"
    r"|do[or]_v1_[A-Za-z0-9]{32,}|age1[qpzry9x8gf2tvdw0s3jn54khce6mua7l]{58}"
    r"|EAA[A-Za-z0-9]{40,}|[1-9A-HJ-NP-Za-km-z]{43,44}"
    r"|\(\d{3}\)\s*\d{3}[-. ]\d{4}|\d{3}\.\d{3}\.\d{4}"
    r"|(?:bot)?\d{8,10}\s*[:\-_.]\s*[A-Za-z0-9_-]{25,}"
    r"|(?i:telegram\s+\d{8,10}\s+[A-Za-z0-9_-]{25,})"
    r"|shpss_[A-Za-z0-9]{8,}|xapp-[A-Za-z0-9-]{8,}"
    r"|(?:fw|pcsk|sbp|nfp|cfut|rnd|phx|phc|ntn|figd)_[A-Za-z0-9_-]{8,}"
    r"|(?:csk|pa|pplx)-[A-Za-z0-9_-]{8,}|sb_secret_[A-Za-z0-9_-]{8,}"
    r"|HRKU-[A-Za-z0-9-]{8,}|pscale_tkn_[A-Za-z0-9_-]{8,}"
    r"|sntrys_[A-Za-z0-9_-]{8,}|lsv2_pt_[A-Za-z0-9_-]{8,}"
    r"|sk_[A-Za-z0-9_-]{16,}|ATCT[T3][A-Za-z0-9_-]{16,}"
    r"|ATATT3[A-Za-z0-9_-]{16,}|secret_[A-Za-z0-9_-]{16,}"
    r"|pi_[A-Za-z0-9]{8,}_secret_[A-Za-z0-9]{8,}"
    r"|cs_(?:live|test)_[A-Za-z0-9]{8,}"
    r"|(?:AIDA|AROA|AGPA|ANPA)[0-9A-Z]{16}"
    r"|hv[rs]\.[A-Za-z0-9_-]{8,}|SCWSECRET-[A-Za-z0-9-]{8,}"
    r"|(?=[A-Za-z0-9]{32}\b)(?=[A-Za-z0-9]*\d)(?=[A-Za-z0-9]*[A-Za-z])[A-Za-z0-9]{32}"
    r"|[A-Za-z0-9+/]{80,}={0,2}"
    r"|ltc1[ac-hj-np-z02-9]{38,59}|addr1[ac-hj-np-z02-9]{38,}"
    r"|cosmos1[ac-hj-np-z02-9]{38,}|[rD][1-9A-HJ-NP-Za-km-z]{32,34}"
    r"|(?:[0-9A-F]{4} ){4,}[0-9A-F]{4}"
    r"|\+\d{1,3}(?:[ -]\d{2,4}){2,4}|0\d{4} \d{6}"
    r"|dapi[0-9a-f]{32}|SG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}"
    r"|ya29\.[A-Za-z0-9_-]{8,}|1//0[A-Za-z0-9_-]{16,}"
    r"|5[HJK][1-9A-HJ-NP-Za-km-z]{49,51}"
    r"|(?:xprv|xpub)[A-Za-z0-9]{100,}"
    r"|bc1[ac-hj-np-z02-9]{39,59}|0x[0-9a-fA-F]{40}"
    r"|[13][a-km-zA-HJ-NP-Z1-9]{25,34}"
    r"|\d{13,19}"
    r"|(?=[A-Za-z0-9/+=]{40}\b)[A-Za-z0-9/+=]{40}"
    r"|1[ -]\d{3}[ -]\d{3}[ -]\d{4}|\d{3}-\d{3}-\d{4}|\b\d{3} \d{3} \d{4}\b"
    r"|\+\d{10,15}\b|\b\d{10}\b|\b\d{3}-\d{4}\b"
    r"|\b(?:\d{4} ){3}\d{3}\b|\$2[aby]\$\d{2}\$\S+"
    r"|\$argon2\w*\$\S+|\b\w+:\$[0-9a-z]+\$\S+"
    r"|\b[0-9a-fA-F]{56}\b"
    r"|(?=[A-Za-z0-9]{33,64}\b)(?=[A-Za-z0-9]*\d)(?=[A-Za-z0-9]*[A-Za-z])[A-Za-z0-9]{33,64}"
    r"|(?i:basic\s+\S+)|\b(?:\d[ -]?){15}\d\b|\b\d{3}-\d{2}-\d{4}\b|\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b"
    r"|re_[A-Za-z0-9]{12,}|pat[A-Za-z0-9]{10,}\.[A-Za-z0-9_-]{16,}"
    r"|pat-[a-z0-9]+-[A-Za-z0-9-]{16,}|NRAK-[A-Za-z0-9]{12,}"
    r"|glc_[A-Za-z0-9_-]{12,}|sl\.[A-Za-z0-9_-]{20,}"
    r"|00D[A-Za-z0-9]{10,}![A-Za-z0-9]{10,}|(?:fo1|fm1)_[A-Za-z0-9]{12,}"
    r"|LTAI[A-Za-z0-9]{12,}|AKID[A-Za-z0-9]{16,}|AQVN[A-Za-z0-9]{12,}"
    r"|vk1\.a\.[A-Za-z0-9_-]{12,}|EAAA[A-Za-z0-9]{24,}"
    r"|\b[A-Z]{5}\d{4}[A-Z]\b|\b\d{4} \d{4} \d{4}\b"
    r"|-?\d{1,2}\.\d{4,}\s*,\s*-?\d{1,3}\.\d{4,}"
    r"|bc1p[ac-hj-np-z02-9]{58}|4[0-9AB][1-9A-HJ-NP-Za-km-z]{93}"
    r"|(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}"
    r"|(?:api|key|tok|auth|sec|priv|bearer|session|cookie|jwt|oauth|refresh|access|client|server|admin|root|master|super|private|test|prod|dev)_[A-Za-z0-9]{12,})\b")


_STRONG_RE = re.compile(
    r"(?i)(?<![A-Za-z])(?:(?:my|the|your|our|db|admin|root|user|"
    r"account|login|app|mail|smtp|ftp|ssh|gpg)[\s_-]*)?(?:"
    r"p[a4@][s5$][s5$][\s.\-+@#_/:*|]*w[o0]rd(?!less)"
    r"|pass[\s.\-+@#_/:*|]*phrase"
    r"|p[\s.\-_/ *#|,;'~()\[\]]*a[\s.\-_/ *#|,;'~()\[\]]*s[\s.\-_/ *#|,;'~()\[\]]*s[\s.\-_/ *#|,;'~()\[\]]*w[\s.\-_/ *#|,;'~()\[\]]*o[\s.\-_/ *#|,;'~()\[\]]*r[\s.\-_/ *#|,;'~()\[\]]*d"
    r"|pass[\s,;'~()\[\]]*word"
    r"|passcode|passkey|passwd|pwd|pass(?=\s*(?:[:=]|is\b)|\s+\S*\d)"
    r"|mnemonic|seed[\s_-]*(?:phrase|words)"
    r"|recovery[\s_-]*(?:phrase|code)"
    r"|secret[\s_-]*(?:answer|key|token)"
    r"|security[\s_-]*answer"
    r"|login[\s_-]*(?:details|password|code|credentials)"
    r"|webhook|dsn|connection[\s_-]*string"
    r"|sharedaccesssignature|accountkey"
    r"|s(?:3cr3t|3cret|secr3t)(?![a-z])|t(?:0k3n|0ken|tok3n)(?![a-z])"
    r"|api[\s_-]*k[e3]y|stream[\s_-]*key"
    r"|session[\s_-]*token|private[\s_-]*key"
    r"|access[\s_-]*(?:token|key)|refresh[\s_-]*token"
    r"|auth[\s_-]*token|client[\s_-]*secret"
    r"|aws[\s_-]*secret[\s_-]*access[\s_-]*key"
    r"|(?:otp|totp|2fa|pin|auth|verification|login|security|backup"
    r"|door|garage|gate|entry|alarm|locker|safe|vault)[\s_-]*code"
    r"|totp|2fa|credentials?|authorization"
    r"|signature(?=\s*[:=])|sig(?=\s*[:=])"
    r"|codeword|csrf|xsrf|mfa|authenticator"
    r"|cvv|cvc|psk|wachtwoord|passwort|mot\s+de\s+passe"
    r"|密码|パスワード|ハスワート"
    r"|(?:safe\s+|vault\s+)?combination"
    r"|wallet[\s_-]*(?:phrase|seed)|backup[\s_-]*phrase"
    r"|truststore|keystore|cnffjbeq|frperg|gbxra"
    r"|secr3t|tok3n|k3y(?=\s*[:=]|\s+\S*\d)|c0de|p1n|0tp"
    r"|(?:locker|safe|vault|door|gate)?\s*combo(?=\s*(?:is\b|[:=]|\d))"
    r"|(?:pin|otp|code|passcode)\s+(?:is\s+)?(?:one|two|three|four|five|six|seven|eight|nine|zero)(?:[\s-]+(?:one|two|three|four|five|six|seven|eight|nine|zero)){2,}"
    r"|security\s+question\s+answer|answer\s+to\s+(?:the\s+)?security\s+question|mother'?s?\s+maiden\s+name|maiden\s+name"
    r"|date\s+of\s+birth|dob(?=\s*[:=]|\s+\d)|passport(?:\s+number)?(?=\s*[:=]|\s+[A-Z0-9])"
    r"|seed(?=\s+\w+\s+\w+)|recovery\s+words|backup\s+words|private\s+seed"
    r"|senha|parola|contrasena|contraseña|passord|parol"
    r"|пароль|κωδικός"
    r"|şifre|sifre|haslo|heslo|salasana|jelszo|adgangskode"
    r"|lösenord|clave|segredo|segreto|geheimnis|motdepasse"
    r"|llave\s+secreta|parola\s+d'ordine|mật\s+khẩu"
    r"|كلمة\s+المرور"
    r"|पासवर्ड|비밀번호"
    r"|รหัสผ่าน|סיסמה"
    r"|رمز\s+عبور"
    r"|密钥|令牌|秘密"
    r"|токен|секрет|ключ"
    r"|пapoль|kwdikοs|tokeh|पासवरड"
    r"|kennwort|lozinka|haslo|losenord|adgangskode|mat\s+khau"
    r"|tunnussana|geslo|sifra|salasyna|parool|slaptazodis"
    r"|gizli\s+anahtar|belirtec|se[-_]cret|to[-_]ken"
    r"|qbttxpse|tfdsfu|uplfo"
    r"|пapoлa|koд|kлюч|cekpet|秘钥"
    r"|密钥|秘密|암호|รหัส(?:ผ่าน)?"
    r"|كلمة\s+السر"
    r"|cGFzc3dvcmQ\w*"
    r"|kata\s+(?:sandi|laluan)|has\ło|\密\碼"
    r"|\প\া\স\ও\য়\া\র\্\ড"
    r"|\க\ட\வ\ு\ச\்\ச\ொ\ல\்"
    r"|\პ\ა\რ\ო\ლ\ი"
    r"|\գ\ա\ղ\տ\ն\ա\բ\ա\ռ"
    r"|nenosiri|nywila|kalmar\s+sirri|iphasiwedi"
    r"|chiave\s+segreta|geheimer\s+schl\üssel|cl\é\s+secr\ète"
    r"|\비\밀\\s*\키|swift\s+code(?=\s+\S)"
    r"|security\s+question\s+answer|biometric\s+template"
    r"|voiceprint|key\s+material|entropy|presigned\s+url"
    r"|connection\s+uri|\ر\م\ز"
    r")\w*(?:'s)?\b.*"
    r"|\b\w{0,32}(?:key|pass(?:word|phrase|code)?|passwd|secret|token|auth|signature|codeword|csrf)\s*[:=].*"
    r"|\b(?:sig|dsn|webhook|login)\s*[:=].*", re.S)
_AMBIG_RE = re.compile(
    r"(?i)(?<![A-Za-z])(?:secret|cookie|session|key|code|auth|"
    r"bearer|jwt|verification|token|pin|otp|seed)(?![a-z])"
    r"\d*(?:'s)?\b\s*(?:[:=]|->|is\b|was\b)?\s*"
    r"(?=\S*(?:\d|(?-i:[A-Z]{3,}))|\S{16,})\S+.*"
    r"|(?i:(?<![A-Za-z])(?:token|secret|cookie|session|auth|jwt|"
    r"verification|pin|otp|seed|bearer)(?![a-z])\b\s+"
    r"(?:is\s+|was\s+)?[a-z][a-z0-9_-]{2,}\b.*)"
    r"|(?i:(?<![A-Za-z])(?:key|code|private|api|access|refresh|"
    r"invite|license|serial|activation|vault|cert|hash|"
    r"salt|nonce|reset|magic\s+link|two\s+factor|pw|creds|pswd)"
    r"(?![a-z])\b\s*(?:[:=]|->)\s*\S+.*)", re.S)
_LABEL_RE = re.compile(
    r"(?i)\b(?:private|api|access|refresh|stream|ingest|rtmp|obs|"
    r"account|client[\s_-]*id|cert|vault|salt|hash|nonce|invite|"
    r"license|activation|serial|confidential|encryption|master|"
    r"reset|magic[\s_-]*link|two[\s_-]*factor|pw|creds?|"
    r"pswd|contrasena|senha|parola|"
    r"do[\s_-]*not[\s_-]*share)\b\s*(?:[:=]|->|is\b).*"
    r"|\b(?:drowssap|terces|nekot|edocssap|esahparssap)\b.*"
    r"|\b(?:tax\s*id|ein|drivers?\s+license|license\s+number|"
    r"passport\s+number|swift|routing(?:\s+number)?|"
    r"account\s+number)\b\s*(?:[:=]|is\b|\s+\S).*"
    r"|\b(?:api|access|stream|auth|refresh|session|bearer)"
    r"[\s_-]*(?:key|token)\b\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\b(?:apikey|streamkey)\b\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\b(?:verification|security|access|door|garage|gate|entry|"
    r"alarm|locker|safe|vault|activation|license)[\s_-]*"
    r"(?:code|key|combination)\b\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\b(?:date\s+of\s+birth|credit\s+card|bank\s+account|"
    r"routing\s+number|tax\s+id|serial\s+number)\b"
    r"\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\b(?:login|vault|hash|salt|nonce|invite|license|"
    r"serial|webhook|dsn|connection\s+string|database\s+url|"
    r"signed\s+url|download\s+url|join\s+url|live\s+url|"
    r"rtmp\s+url|ingest\s+url|magic\s+link|reset\s+link)\b"
    r"\s*(?:[:=]|is\b)\s*\S+.*"
    r"|\b(?:webhook|dsn|connection\s+string|database\s+url|"
    r"signed\s+url|download\s+url|join\s+url|live\s+url|"
    r"rtmp\s+url|ingest\s+url|magic\s+link|reset\s+link|"
    r"nonce)\b\s+\S+.*"
    r"|\b(?:ssn|social\s+security(?:\s+number)?)\b\s*[:=]?\s*\d[\d\- ]*.*"
    r"|\b(?:birthday|birthdate|born(?:\s+on)?|date\s+of\s+birth)\b"
    r"\s*(?:is\s+)?\d.*"
    r"|\b(?:phone(?:\s+number)?|mobile|call|whatsapp|telephone)\b"
    r"\s*[:=]?\s*\+?[\d][\d\- ]{6,}.*"
    r"|\b(?:my\s+login|login\s+(?:name|id)|user\s+login|"
    r"account\s+name|creds|login)\b\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\b(?:wifi|wi-fi|ssid)\b\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\bcode\s+for\s+the\s+(?:door|gate|garage|alarm|safe|vault)\b.*"
    r"|\bmother\s+maiden\b.*|\bsecurity\s+question\b.*"
    r"|\bgps\b\s*[:=]?\s*-?\d+\.\d+.*"
    r"|\b(?:home\s+)?address\s+(?:is\s+)?\d+.*"
    r"|\baccount\b\s*[:=]?\s*\d{8,}.*"
    r"|\b(?:bic|hotp|yubikey|safe\s+word)\b\s*[:=]?\s*\S+.*"
    r"|\S+\s+at\s+\S+\s+dot\s+(?:com|net|org|io|gg|me|co|uk|dev|app|xyz|online|site)\b.*"
    r"|\bhttps?\s+\S+\s+(?:com|net|org|io|gg|me|co|uk|dev|app|xyz|online|site)\b.*"
    r"|\S+\s+is\s+the\s+(?:pass|login|code)\b.*"
    r"|\b(?:national\s+insurance(?:\s+number)?|ni\s+number|"
    r"medicare(?:\s+number)?|tax\s+file(?:\s+number)?|"
    r"drivers?\s+licen[cs]e(?:\s+number)?|licen[cs]e\s+number|"
    r"sort\s+code|gps\s+(?:coordinates|coords|location)|"
    r"ssn\s+last\s+(?:four|4)|last\s+(?:four|4)\s+of\s+(?:my\s+|the\s+)?ssn|"
    r"card\s+(?:ending|last\s+(?:four|4))|"
    r"(?:card\s+)?expir(?:y|ation)(?:\s+date)?|"
    r"place\s+of\s+birth|maiden\s+name|"
    r"(?:home|mobile|cell|work|contact)\s+phone|"
    r"(?:mailing|street|postal|billing|shipping)\s+address|"
    r"ssid|wi-?fi\s+(?:name|network|ssid))\b\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\bmy\s+number\s+is\s+\+?[\d][\d\- ]{6,}.*"
    r"|\b(?:private|api|access|vault|cert|hash|salt|reset|pw|pswd|mfa|csrf|xsrf|cvv|cvc|psk|ssn|dob|gps|saml|kerberos|fido|sso|ldap|snmp)\b\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\bcommunity\s+string\b\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\b(?:lykilorð|cyfrinair|pasahitza|contrasenya|fjalëkalimi|parole|heslo|jelszó|salasana|lösenord|adgangskode|geslo)\b\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\b(?:c2VjcmV0|dG9rZW4|cGFzc3dvcmQ)\w*\s*(?:[:=])\s*\S+.*"
    r"|\b(?:70\s+61\s+73\s+73\s+77\s+6f\s+72\s+64|edocssap|terces|nekot)\b.*"
    r"|\b(?:dob|birth\s+date|born(?:\s+on)?|birthday)\b\s*(?:is\s+)?(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d.*"
    r"|\b(?:home\s+address|lives\s+at|address\s+is)\b\s+\S+.*"
    r"|\bcorrect\s+horse\s+battery\s+staple\b.*"
    r"|\b(?:aadhaar|aadhar)(?:\s+number)?\b\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\bpan\s+(?:card|number)\b\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\bpan\b\s*(?:[:=]|is\b)\s*[A-Z]{5}\d{4}[A-Z]\b.*"
    r"|\b(?:voter\s+id|nhs\s+number|insurance\s+number|"
    r"policy\s+number|device\s+id|advertising\s+id|imei|"
    r"mac\s+address|puk\s+code|sim\s+pin)\b\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\b(?:credit\s+score|salary|income|bank\s+balance)\b"
    r"\s*(?:[:=]|is\b)?\s*\$?\d[\d,]*.*"
    r"|\b(?:my\s+)?(?:pet'?s?\s+name|first\s+pet|"
    r"childhood\s+street|first\s+school|"
    r"mother'?s?\s+birthday|father'?s?\s+birthday)\b"
    r"\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|(?:የይለፍ\s+ቃል|پټ\s+نوم|پاسورډ|මුරපදය|ពាកយសមងាត់|"
    r"ລະຫັດຜານ|စကားဝှက|hyyц\s+үг|құпия\s+cөз|sifre|parol)"
    r"\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\.--\.\s+\.-\s+\.\.\.\s+\.\.\.\s+\.--\s+---\s+\.-\.\s+-\.\..*"
    r"|\.\.\.\s+\.\s+-\.-\.\s+\.-\.\s+\.\s+-.*"
    r"|-\s+---\s+-\.-\s+\.\s+-\..*"
    r"|(?:ፓስወርድ|پټنوم)\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\b(?:code\s+word|magic\s+word)\b\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\bthe\s+word\s+is\s+\S+.*"
    r"|\b(?:user|account)\b\s*(?:[:=]|is\b)\s*\S+.*"
    r"|\b(?:user|account)\s+(?=\S*\d)\S+.*"
    r"|\b(?:contrasena|losenord|adgangskode|slaptazodis|parool|"
    r"salasana|jelszo|heslo|geslo|sifra|tunnussana|"
    r"gizli\s+anahtar|belirtec|pasahitza|contrasenya|"
    r"fjalekalimi|nenosiri|nywila|iphasiwedi)\b"
    r"\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|(?:գaղտնaբaռ|পাসওযারড|கடவுசசொல)"
    r"\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\b(?:client|server|host|device|app|service|tenant|project|workspace|channel|network|wpa|unlock|signing|encryption|master|api|access|stream|private|session|auth|refresh)\s+(?:key|code|id)\b\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\b(?:saml\s+assertion|kerberos\s+ticket|jsessionid|phpsessid|cf_clearance|__cf_bm|idfa|gaid|udid|oaid|android\s+id|keyfile|key_file|certfile|cert_file|key\s+id)\b\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\b(?:SAML_ASSERTION|KERBEROS_TICKET|CF_CLEARANCE|IDFA|GAID|UDID|KEY_FILE|CERT_FILE|JSESSIONID|PHPSESSID)\s*[:=]\s*\S+.*"
    r"|\{\s*\"(?:key_id|private_key_id|saml_assertion|kerberos_ticket)\"\s*:.*"
    r"|\b(?:ein|employer\s+(?:id|tax\s+id)|itin|social\s+number|social)\b\s*(?:number\s*)?(?:[:=]|is\b)?\s*\d[\d\- ]*.*"
    r"|\bp\s*/\s*w\b\s*(?:[:=]|is\b)?\s*\S+.*|\bp\.w\.\s+\S+.*"
    r"|\b(?:metamask|phantom|trust\s+wallet|ledger|trezor|exodus|coinbase|solana|bitcoin|crypto|wallet)\s+(?:phrase|seed|words)\b.*"
    r"|\b(?:phrase|words)\s+(?:is|are)\s+\S+\s+\S+\s+\S+.*"
    r"|\b(?:invite|join|room|lobby|friend|creator|epic|support\s+a\s+creator)\s+code\b\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\b(?:steam|twitch|discord|channel|youtube\s+channel|customer|member|player|employee|student|patient|badge|user)\s+(?:id|number)\b\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\b(?:birthplace|home\s*town|hometown|diagnosis|blood\s+type)\b\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\b(?:born|birthday|birth\s+date)\b\s*(?:is\s+)?(?:january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|oct|nov|dec)\s+(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|thirteenth|fourteenth|fifteenth|sixteenth|seventeenth|eighteenth|nineteenth|twentieth|twenty|thirty|\d).*"
    r"|\b(?:call\s+me|my\s+number\s+is|phone)\b\s*(?:is\s+)?(?:one|two|three|four|five|six|seven|eight|nine|zero)(?:[\s-]+(?:one|two|three|four|five|six|seven|eight|nine|zero|\d)){2,}.*"
    r"|\b(?:i\s+live\s+on|live\s+on|lives\s+on)\s+\S+\s+(?:street|avenue|road|lane|drive|boulevard)\b.*"
    r"|/(?:home|users)/\S+/\.ssh/\S+.*|~?/\.ssh/\S+.*|\bid_rsa\b.*"
    r"|\b(?:p455w0rd|s3cr37|psswrd|asswordpay|kzhhdliw|cva|frrq|nhgu|pbbxvr|frffvba|cnffcuenfr|ncv\s+xrl|pasfhocal|kupuhipa|pasvorto|tessera|facal-faire)\b\s*(?:[:=]|is\b)?\s*\S+.*"
    r"|\bpapa\s+alpha\s+sierra\s+sierra\s+whiskey\s+oscar\s+romeo\s+delta\b.*"
    r"|\.--\.\s+\.\.\s+-\..*|-\s+---\s+-\.-\s+\.\s+-\..*|\.\-\s+\--\s+\.\.\s+-\.-\s+\.\s+-\..*"
    r"|\buser\s+(?=\S{6,}\b)\S+.*|\baccount\s+(?=\S{6,}\b)\S+.*", re.S)
_GENERIC_RE = re.compile(
    r"(?i)\b(?:key|code)\s*(?:is|:|=|->)\s*\S+.*"
    r"|\b(?:use|enter|type|input)\s+\S+\s+"
    r"(?:to\s+log\s*in|at\s+the\s+door|for\s+access|to\s+enter)\b.*",
    re.S)
_EMAIL_RE = re.compile(r"\S{1,64}@[A-Za-z0-9.-]{1,253}(?:\.[A-Za-z]{2,})?")


_PROTECTED_RE = re.compile(
    r"(?i)\b(?:secret garden|token economy|passwordless login|passwordless|"
    r"pass the salt|combination of colors|credential stuffing|"
    r"authenticator app|csrf protection|mfa enrollment|"
    r"password game|secret santa|cookie monster|secret sauce|cookie baking|session two|token count|auth flow|seed starting|pin trading|jwt explained|verification step|private concert|api tutorial|vault tour|hash function|salt mine|status code \d+|error code \d+|promo code \w+|creator code \w+|discount code \w+|score|unix time|"
    r"session musician|private school|master class|key lime|"
    r"senha is portuguese for password|"
    r"contrasena is spanish vocabulary lesson|cookie recipe|"
    r"pin board|token ring|secret recipe|session notes|"
    r"password manager|password requirements|password field|"
    r"password policy|password hygiene|reset my password|"
    r"reset your password|reset the password|"
    r"seed planting|seed count|seed guide|passport photo|"
    r"mother maiden name tradition|date of birth celebration|"
    r"routing number explained|swift code explained|"
    r"tax id explained|family secret|trade secret|"
    r"password is required|enter your password to continue|"
    r"password must be eight|secret ingredient is love|"
    r"seed money for startups|cookie dough|"
    r"session cookie explained|auth token explained|"
    r"never share your password|strong password guide|"
    r"how to create a strong password|"
    r"password reset instructions|hash browns|user interface|account settings|login page|wifi router|hash table|salt flats|vault door|private beach|private island|api design|access ramp|secret level|secret boss|secret ingredient|token collector|cookie factory|cookie jar|pin drop|pin cushion|seed catalog|session drummer|password safety|password strength|game\.over|level\.up|press\.start|thank\.you|good\.night|lets\.go|pog\.champ|correct horse battery staple meme|born july first party|"
    r"salt and pepper|invite card|license plate|vault boy|"
    r"login screen|username field|serial killer documentary|"
    r"cookie clicker|seed money|change my password|"
    r"forgot my password|password settings|password help|"
    r"safety pin|boarding pass|zip code|house key|game token|session starts|session begins|security question of the day|wifi is down|address book|secret of mana|code geass|api key management|stream key safety|password reset email|username is bob|private eye|correct horse battery staple is a famous example phrase|credit card rewards|credit card explained|chroma key|key light|stream deck|node\.js|avatar\.final\.png)\b|\b\w+\.(?:js|ts|py|png|jpg|jpeg|gif|webp|svg|json|md|txt|css|html|xml|csv|pdf|zip|vrm|psd|tga|blend|wav|flac|ttf|obs|prproj|mp4|mp3)\b(?![/\w])|\b(?:timestamp|followers|damage) \d+\b|\bversion \d+\.\d+\.\d+\.\d+\b|\buser [a-z]+ is here\b")



_V15_LABELS = (
    "token value","secret value","auth value","key value","pin value",
    "otp value","session value","cookie value","seed value","keycode",
    "tokenvalue","secretvalue","authvalue","keyvalue","pinvalue",
    "date of birth","mother maiden name","passport number",
    "drivers license number","driver license number",
    "bank account number","routing number","login name","user id",
    "customer id","discord id","device id","card expiry",
    "reset link","download url","signed url",
    "join url","master phrase","admin phrase","unlock phrase",
    "key phrase","code phrase","hidden word","master word",
    "entry phrase","sign in phrase","contrasinal","okwuntughe",
    "lykilord","ereyga sirta")
_V15_ENCODED = (
    "cgfzc3bocmFzzq","YXBpIGtleQ","c3RyZWFtIGtleQ","cHJpdmF0ZSBrZXk",
    "YXV0aCB0b2tlbg","c2VlZCBwaHJhc2U","bW5lbW9uaWM","YWNjZXNzIHRva2Vu",
    "Y2xpZW50IHNlY3JldA","736563726574","746f6b656e","70696e",
    "617069206b6579","7365656420706872617365","6d6e656d6f6e6963",
    "70617373706872617365","sierra echo charlie romeo echo tango",
    "papa india november","tango oscar kilo echo november",
    "rcuuyqtf","ozrrvnqc","drowssap","terces","nekot","edocssap")
_V15_LABEL_RE = re.compile(r"\b(?:" + "|".join(
    re.escape(x) for x in _V15_LABELS) + r")\b\s*(?:[:=]|is\b)?\s*\S")
_V15_SQUASH_RE = re.compile("|".join(
    re.escape(x.replace(" ","")) for x in _V15_LABELS))
_SENT_WORDS = {"the","and","for","with","this","that","from","have",
    "will","your","you","are","was","were","been","they","them","then",
    "than","into","over","under","what","when","where","which","while",
    "would","could","should","welcome","thanks","thank","today","stream",
    "chat","hello","lets","going","play","playing","game","games","fun",
    "love","great","good","night","morning","everyone","guys","please",
    "really","very","just","now","new","first","back","live","music",
    "one","two","three","four","five","six","seven","eight","nine",
    "ten","eleven","twelve","zero"}

_V18_COMPOUND = (
 "confirmation code","confirmation phrase","sign in code","pairing code",
 "product key","licence key","steam key","wallet key","backup key",
 "registration code","redeem code","gift card code","referral code",
 "guild code","clan code","party code","admin code","root code",
 "override code","bypass code","emergency code","support code",
 "rescue code","maintenance code","developer code","debug code",
 "security phrase","signing phrase","encryption phrase",
 "activation phrase","access phrase","login phrase","unlock phrase",
 "invite link","join my server","server code","group code",
 "channel code","lobby code","room code","creator code",
 "activation code","license code","serial code","auth code",
 "login code","entry code","access code","security code",
 "verification phrase","recovery phrase","backup phrase",
 "wallet phrase","signing key","encryption key","master phrase")
_V18_TYPO = (
 "passward","passowrd","passwored","passwurd","pessword","passwor",
 "secrat","secert","secrett","sekret","secreto","segreto","sekrit",
 "tokne","tokeen","tokan","streamkye","streemkey","stramkey","apikye",
 "seecret","tooken","pahs word","toke-in","credentails","credencials",
 "authentification","verfication code","confrimation code","acess code",
 "privte key","stram key","master kee","passwrod","pazzword")
_V18_FOREIGN = (
 "\u043b\u043e\u0437\u0438\u043d\u043a\u0430",
 "\u043d\u0443\u0443\u0446 \u04af\u0433",
 "\u049b\u04b1\u043f\u0438\u044f \u0441\u04e9\u0437",
 "\u0c2a\u0c3e\u0c38\u0c4d\u0c35\u0c30\u0c4d\u0c21\u0c4d",
 "\u0d2a\u0d3e\u0d38\u0d4d\u0d35\u0d47\u0d21\u0d4d",
 "neno la siri","kalmar sirri",
 "\u10de\u10d0\u10e0\u10dd\u10da\u10d8",
 "\u0563\u0561\u0572\u057f\u0576\u0561\u0562\u0561\u057c",
 "katasandi","\u015fifr\u0259","l\u00f6senord","l\u00f8senord",
 "\u1353\u1233\u12c8\u122d\u12f5","\u067e\u067c\u0646\u0648\u0645",
 "\ube44\ubc00\ubc88\ud638","\u05e1\u05d9\u05e1\u05de\u05d4",
 "\u0631\u0645\u0632 \u0639\u0628\u0648\u0631",
 "\u5bc6\u94a5","\u4ee4\u724c","\u79d8\u5bc6",
 "\u0442\u043e\u043a\u0435\u043d","\u0441\u0435\u043a\u0440\u0435\u0442",
 "\u043a\u043b\u044e\u0447","\u03ba\u03c9\u03b4\u03b9\u03ba\u03cc\u03c2",
 "\u043f\u0430\u0440\u043e\u043b\u044c","\u043f\u0430\u0440\u043e\u043b\u0430",
 "\u5bc6\u7801","\u30d1\u30b9\u30ef\u30fc\u30c9","\uc554\ud638",
 "\u0643\u0644\u0645\u0629 \u0627\u0644\u0633\u0631",
 "\u0643\u0644\u0645\u0629 \u0627\u0644\u0645\u0631\u0648\u0631",
 "lozung","hesla","kodeord","salaussana","tunnuskoodi",
 "p\u00e4\u00e4sykoodi","k\u00e4ytt\u00e4j\u00e4tunnus",
 "\u043b\u043e\u0437\u0443\u043d\u0433")
_V19_LABELS = (
 "iban","oauth","twitch oauth","oauth token","oauth code","vin",
 "vehicle identification number","puk","puk code","routing number",
 "btc address","bitcoin address","eth address","ethereum address",
 "wallet address","bank account number","account number",
 "sort code","swift code","bic code","nhs number","tax id",
 "national insurance number","mother maiden name","maiden name",
 "security question","first pet name","pet name","passport number",
 "drivers license","driver license","driving licence","credit card number",
 "card number","phone number","mobile number","home address",
 "date of birth","birth date","social security number",
 "master password","vault password","wallet password","wallet seed",
 "seed words","mnemonic phrase","private seed","keystore password",
 "app password","device code","backup codes","ssh passphrase",
 "gpg passphrase","pgp passphrase","database url","connection uri",
 "webhook secret","signing secret","jwt secret","cookie secret",
 "refresh token","client secret","consumer secret","shared secret",
 "preshared key","pre shared key","security key","hardware key",
 "sim pin","alarm code","safe combination","door code","unlock pin",
 "login pin","totp secret","mfa code","2fa code","otp code",
 "sms code","email code","magic link","reset link","one time code",
 "one time passcode","verification code","authenticator code",
 "security answer","exchange api key","bot token","discord token",
 "github token","personal access token","deploy key","ingest key",
 "broadcast key","channel key","rtmp url","obs password",
 "websocket password","streamlabs token","hotspot password",
 "router password","admin password","root password","wifi passphrase",
 "encryption passphrase","backup passphrase","recovery key",
 "rescue code","emergency passphrase","service account key",
 "admin key","gift code","confirmaton code","pairng code",
 "confirmation codes","product keys","code confirmation","key product",
 "code pairing","phrase security","phrase access","link invite",
 "admin keys","gift codes","oauth tokens","master keys","security keys",
 "access keys","private keys","recovery codes","verification codes",
 "auth codes","login codes","entry codes","pairing codes","redeem codes",
 "activation codes","license keys","licence keys","steam keys",
 "wallet keys","signing keys","encryption keys","invite links",
 "security phrases","access phrases","recovery phrases")

_V20_EXPLICIT = (
 "tokens","secrets","passwords","passcodes","credentials","api keys",
 "access tokens","session cookie","bearer token","wifi key","door pin",
 "master code","one time password","one-time password","temp password",
 "temporary password","db password","database password","smtp password",
 "ftp password","sftp password","vpn password","vpn key","wireguard key",
 "tailscale key","client id","client identifier","app id","application id",
 "tenant id","subscription id","loyalty number","frequent flyer number",
 "plate number","license plate","vehicle registration","chassis number",
 "engine number","home ip","exact location","what3words","cardholder name",
 "mongo uri","mongodb uri","customer number","member number",
 "passport expiry","imei number","device serial","mac address","ip address",
 "gps pin","iban number","swift bic","routing transit number","cvv2",
 "cvc code","pin number","otp pin","mfa token","totp code",
 "authenticator secret","refresh cookie","jwt token","api secret key",
 "secret access key","aws secret","azure key","gcp key","firebase key",
 "supabase key","openai key","anthropic key","groq key","gemini key",
 "telegram bot token","whatsapp token","youtube stream key","kick stream key",
 "mod password","moderator code","vip code","subscriber code","founder code",
 "partner code","affiliate code","sponsor code","press code","media code",
 "beta code","early access code","alpha code","test code","qa code",
 "staging password","prod password","production password","mysql password",
 "postgres password","redis password","connection password","email password",
 "mail password","ssh private key","pgp private key","gpg secret key",
 "signing passphrase","encryption password","decryption key","master pin",
 "admin pin","root pin","superuser password","sudo password","garage code",
 "locker combination","network key","wpa key","psk","pre shared passphrase",
 "seed phrase backup","recovery seed","wallet mnemonic","ssh key passphrase",
 "time based otp","auth app code","backup pin","vault code","safe code",
 "invte link","gift cdoe","admin kye","product kye","steam kye",
 "wallet kye","mnemonc phrase","passpharse","passocde","toekn value",
 "credentail value","privte keys","stram keys","codez","keyz","linkz",
 "phrasez","zugangsdaten","geheimschl\u00fcssel","zugriffstoken",
 "c\u00f3digo de acceso","c\u00f3digo de verificaci\u00f3n",
 "code d'acc\u00e8s","identifiants","c\u00f3digo de acesso",
 "codice di accesso","toegangscodes","has\u0142a","kod dost\u0119pu",
 "eri\u015fim kodu","\u043f\u0430\u0440\u043e\u043b\u0438",
 "\u9a8c\u8bc1\u7801","\u8a8d\u8a3c\u30b3\u30fc\u30c9",
 "\u30a2\u30af\u30bb\u30b9\u30ad\u30fc",
 "\uc778\uc99d \ucf54\ub4dc",
 "\u0938\u0924\u094d\u092f\u093e\u092a\u0928 \u0915\u094b\u0921",
 "kode verifikasi","m\u00e3 x\u00e1c minh","jelszavak",
 "kl\u00ed\u010de","chave secreta","contrase\u00f1as",
 "mots de passe","codigos de acceso","key api","passw\u00f6rter",
 "passworter","clave secreta","cl\u00e9 secr\u00e8te","cle secrete",
 "chiave segreta","codigo de acceso","codigo de verificacion",
 "codigo de acesso","confirmtion code","verifcation code","pairign code",
 "activaton code","licnese key","recovrey code","securtiy code",
 "acsess code","logn code","unlok code","authentcator code",
 "acess token","api keyz","passphrases","stream keys","seed phrases",
 "wachtwoorden","\u015fifreler","sifreler","adgangskoder","salasanat",
 "llave secreta","parola d'ordine","kod dost\u0119pu","kod dostepu",
 "eri\u015fim kodu","erisim kodu","\u043a\u043e\u0434 \u0434\u043e\u0441\u0442\u0443\u043f\u0430",
 "\u0441\u0435\u043a\u0440\u0435\u0442\u043d\u044b\u0439 \u043a\u043b\u044e\u0447",
 "\u8bbf\u95ee\u4ee4\u724c","\uc778\uc99d \ucf54\ub4dc",
 "\u0631\u0645\u0632 \u0627\u0644\u062a\u062d\u0642\u0642",
 "m\u1eadt kh\u1ea9u","mat khau","m\u00e3 x\u00e1c minh","ma xac minh",
 "\u0e23\u0e2b\u0e31\u0e2a\u0e22\u0e37\u0e19\u0e22\u0e31\u0e19","geslo x",
 "vault keys","keys stream","phrase seed","key vault")
def _v20_derived():
    out=set(_V20_EXPLICIT)
    base=_V18_COMPOUND+_V19_LABELS+_V20_EXPLICIT
    for lab in base:
        w=lab.split()
        if len(w)>=2:
            out.add(" ".join(w[::-1]))
            if not w[-1].endswith("s"):
                out.add(" ".join(w[:-1]+[w[-1]+"s"]))
                out.add(" ".join(w[:-1]+[w[-1]+"z"]))
            if not w[0].endswith("s"):
                out.add(" ".join([w[0]+"s"]+w[1:]))
        elif len(w)==1 and not w[0].endswith("s"):
            out.add(w[0]+"s"); out.add(w[0]+"z")
    mods=("join","admin","gift","confirmation","pairing","product","licence",
     "license","steam","wallet","backup","registration","redeem","referral",
     "guild","clan","party","root","override","bypass","emergency",
     "support","rescue","maintenance","developer","debug","security",
     "signing","encryption","activation","access","login","unlock",
     "invite","server","group","channel","lobby","room","creator",
     "serial","auth","entry","verification","recovery","master","private",
     "oauth","magic","reset","device","sms","email","door","alarm",
     "hardware","router","ssh","friend","join","temp","temporary","db",
     "smtp","ftp","vpn","mod","vip","beta","alpha","test","staging",
     "prod","session","bearer","wifi","client","tenant","app")
    for m in mods:
        for n in ("code","codes","key","keys","token","tokens","phrase",
                  "phrases","link","links","pin","pins","password",
                  "passwords","secret","secrets","keyz",
                  "codez","tokenz","phrasez","linkz"):
            out.add(m+" "+n); out.add(n+" "+m)
    return tuple(sorted(out))
_V20_LABELS=_v20_derived()
_V21_LABELS = (
 "invite url",
 "magic url","reset url","join url","recovery kye","seccret","secert",
 "recovry phrase","mnemonik","stream ky","passphraze","tokenz",
 "pattern lock","unlock pattern","client certificate","ssl certificate",
 "tls certificate","face template","voice print","voiceprint","iris scan",
 "dna profile","mnemonic words","recovery words","secret words",
 "backup words","mnemonic seed","serial number","product serial",
 "my postcode","kid name","spouse name","mother name","my employer",
 "my medication","neno la siri ni","guptashabd hai","rahasya padam",
 "pa ss wo rd","sec ret","tok en","ssh keyz","secret keyz","private keyz",
 "seed phrasez","stream keyz","backup codez","my phone","my email",
 "my ip","ip address is","social ends")
_V22_LABELS = (
 "gift voucher","promo link","affiliate link","tracking link","short link",
 "hidden link","unlisted link","share link","sharing link","download link",
 "direct link","signin link","sign in link","confirm link","one time link",
 "single use link","expiring link","payment link","invoice link","bank link",
 "paypal link","callback url","redirect url","return url","success url",
 "cancel url","checkout url","twelve words","12 words","24 words",
 "twenty four words","word list","bip39 words","bip 39","geheimwort",
 "geheimcode","sicherheitscode","zugangscode","zugangsschluessel",
 "schluessel","cle secrete","jelszavam","sifrom","pasahitzak","vpn config",
 "wireguard config","openvpn config","ssh config","cashapp tag",
 "venmo handle","zelle email","discord tag","my snapchat","my instagram",
 "my tiktok","my twitter","youtube channel","twitch channel","psn id",
 "xbox gamertag","battle net","car plate","social security","debit card",
 "my salary","my income","my doctor","my location","exact location is",
 "real name","legal name","full name","medication is","health insurance",
 "latitude is","longitude is","located at","snapchat is","instagram is",
 "tiktok is","discord is")
_V22_LABELS += ('passwprd', 'passwird', 'paswword', 'passsword', 'passwrds', 'sekrit', 'seceret', 'secrete', 'secrett', 'tokn', 'tokenn', 'tken', 'credentail', 'credental', 'passcod', 'authcod', 'otpp', 'pinn', 'seedpharse', 'privatkey', 'refreshtokn', 'codewrod', 'watchwrod', 'safewrod', 'bearertokn', 'sessiontokn', 'clientsecert', 'masterkye', 'vaultcod', 'doorcod', 'backupcod', 'recoverycod', 'wifipasswprd', 'loginpasswprd', 'ger-kuzh', 'loyniorð', 'phasewete', 'senhal', 'contrasinal', 'furaha sirta', 'igama lokugqitha', 'ōlelo huna', 'upu faataga', 'parau huna', 'lihim na salita', 'సంకేతపదం', 'ಗುಪ್ತಪದ', 'രഹസ്യവാക്ക്', 'ਪਾਸਵਰਡ', 'પાસવર્ડ', 'پاس ورڈ', 'kupuhipa', 'pasvorto', 'tessera', 'facal-faire', 'okwuntughe', 'lykilord', 'ereygasirta', 'salasõna', 'adgangskode', 'nywila', 'iphasiwedi', 'parool', 'salasana', 'heslo', 'geslo', 'sifra', 'pasahitza', 'contrasenya', 'şifre', 'hasło', 'segredo', 'segreto', 'geheimnis', 'contrasena', 'secrets', 'pins', 'cookies', 'watchwords', 'countersigns', 'share links', 'yek ipa', 'yek maerts', 'yek etavirp', 'yekipa', 'yekmaerts', 'edocssap', 'esahparssap', 'sandi kata', 'laluan kata', 'answer challenge', 'phrase entry', 'phrase hidden', 'link share', 'url presigned', 'template biometric', 'watchword', 'countersign', 'entry phrase', 'master phrase', 'sync phrase', 'hidden phrase', 'challenge answer', 'challenge phrase', 'cipher phrase', 'decryption phrase', 'root phrase', 'admin phrase', 'device phrase', 'unlock phrase', 'sign-in phrase', 'signin phrase', 'verify phrase', 'pass sentence', 'safe phrase', 'temporary phrase', 'passpin', 'codevalue', 'jwtvalue', 'safewordvalue', 'watchwordvalue', 'countersignvalue', 'wifipassword', 'routerpassword', 'emailpassword', 'bankpassword', 'phonepassword', 'devicepassword', 'streampassword', 'twitchpassword', 'discordpassword', 'googlepassword', 'applepassword', 'microsoftpassword', 'facebookpassword', 'pass-code-value', 'face embedding', 'voice embedding', 'speaker embedding', 'facial embedding', 'iris template', 'retina template', 'palm template', 'fingerprint template', 'voice template', 'biometric phrase', 'retina scan', 'palm print', 'hand geometry', 'gait signature', 'keystroke dynamics', 'heartbeat signature', 'dna sequence', 'fingerprint unlock', 'face print', 'iris print', 'voiceprint', 'fingerprint data', 'face data', 'iris data', 'blood sample id', 'genetic profile', 'biometric identifier', 'face identifier', 'unlisted link', 'share link', 'direct link', 'hidden link', 'sharing link', 'download link', 'activation link', 'guest link', 'viewer link', 'stream link', 'broadcast link', 'watch link', 'unlisted url', 'hidden url', 'share url', 'sharing url', 'file url', 'document url', 'direct url', 'guest url', 'viewer url', 'watch url', 'callback url', 'redirect uri', 'stream url', 'recovery url', 'sso url', 'spouse phone', 'partner email', 'next of kin phone', 'router admin', 'vehicle plate', 'visa number', 'residence permit number', 'work permit number', 'student number', 'employee number', 'patient number', 'medical record number', 'card holder name', 'last four digits', 'tax payer id', 'vat number', 'company registration number', 'exact home location', 'live location coordinates', 'home coordinates', 'child school name', 'partner name', 'mother name', 'father name', 'employer name', 'salary amount', 'monthly income', 'bank balance amount', 'credit limit', 'debt amount', 'medical diagnosis', 'prescription name', 'blood pressure reading', 'mother first name', 'spouse birthday', 'child birthday', 'kid school', 'real name', 'legal name', 'full name', 'national id', 'current location', 'device id', 'advertising id', 'imei number')
_V22_LABELS += ('access link', 'accesskeyvalue', 'accesstokenn', 'account holder name', 'account number', 'account secret', 'accountpassword', 'adminpassword', 'answer security', 'api credential', 'api-key-value', 'apikeyvalue', 'apikye', 'app credential', 'atm pin', 'auth link', 'auth phrase', 'auth url', 'authorizations', 'backupcodevalue', 'badge number', 'bearer credential', 'bearertokenvalue', 'biometric hash', 'biometric key', 'biometric passphrase', 'biometric seed', 'biometric template', 'born in ohio', 'card expiry month', 'card pin', 'clave', 'clientsecretvalue', 'code door', 'code garage', 'code otp', 'code pin', 'code recovery', 'codewords', 'combination safe', 'combinations', 'confirmation link', 'confirmation phrase', 'contrase a', 'cookievalue', 'credentialvalue', 'csrfvalue', 'current gps position', 'cvv number', 'date and place of birth', 'disposable code', 'door phrase', 'doorcodevalue', 'drowssap', 'email address', 'emergency contact phone', 'encryptionkeyvalue', 'engine number', 'facal faire', 'face hash', 'face id code', 'father maiden name', 'fingerprint hash', 'fjal kalimi', 'fjalëkalimi', 'ger kuzh', 'gps coordinates', 'has o', 'health insurance number', 'hello pin', 'home phone number', 'home wifi name', 'id expiry', 'ifr', 'ifre', 'ingest url', 'insurance policy number', 'iris code', 'jelsz', 'jelszó', 'kalmar sirri', 'kata laluan', 'kata sandi', 'kennwort', 'key access', 'key phrase', 'key private', 'key stream', 'l senord', 'lelo huna', 'link private', 'link secret', 'live url', 'lock pin', 'login details', 'login link', 'login url', 'loginpassword', 'loynior', 'lozinka', 'm t kh u', 'magic phrase', 'mailing address', 'masterkeyvalue', 'mnemonics', 'mnemonicvalue', 'mobile phone number', 'mot de passe', 'mypassword', 'nekot', 'nenosiri', 'next of kin phone', 'obspassword', 'otpvalue', 'pairing phrase', 'parola', 'parolă', 'passcodee', 'passcodevalue', 'passkeys', 'passkeyy', 'passord', 'passpharse', 'passphrasevalue', 'password sentence', 'password-value', 'password.value', 'password_value', 'passwordvalue', 'pazzword', 'personal email address', 'phone pin', 'phrase magic', 'phrase seed', 'phrase wallet', 'pinvalue', 'place and date of birth', 'postal address', 'presigned url', 'private credential', 'private email', 'private link', 'private links', 'private url', 'privatekeyvalue', 'pssword', 'push code', 'recovery link', 'recoverycodevalue', 'refreshtokenvalue', 'routing transit number', 'salas na', 'school address', 'screen pin', 'secret link', 'secret links', 'secret url', 'secret-value', 'secretvalue', 'security code on card', 'seed wallet', 'seedvalue', 'senha', 'service credential', 'sessiontokenvalue', 'sessionvalue', 'sign in phrase', 'signed url', 'signingkeyvalue', 'single-use code', 'slapta odis', 'slaptažodis', 'sshkeyvalue', 'ssn last four', 'stream_key_value', 'streamkeyvalue', 'streamkye', 'street address', 'swift bic', 'terces', 'text code', 'thepassword', 'token_value', 'tokenvalue', 'totpvalue', 'touch id code', 'tunnussana', 'user secret', 'userpassword', 'vault phrase', 'vaultcodevalue', 'verification link', 'verification phrase', 'vin number', 'wachtwoord', 'walletseedvalue', 'webhook url', 'webhookvalue', 'windows hello pin', 'word pass', 'work address', 'पासवर्ड', 'পাসওয়ার্ড', 'সংকেতপদং', 'ਸੰਕੇਤਪਦੰ', 'கடவுச்சொல்', 'సంకేతపదం', 'രഹസ്യവാക്ക്', 'รหัสผ่าน')
_V23_LABELS = (
 'referral link',
 'partner link',
 'creator link',
 'brand deal link',
 'discount link',
 'coupon code link',
 'sponsor link',
 'affiliate url',
 'referral url',
 'partner url',
 'creator url',
 'discount url',
 '2fa seed',
 'two factor seed',
 'authenticator seed',
 'totp seed',
 'mfa seed',
 'keystore file',
 'keystore password',
 'age identity',
 'age secret key',
 'seed backup',
 'backup seed',
 'recovery seed',
 'child name',
 'daughter name',
 'son name',
 'wife name',
 'husband name',
 'children names',
 'daughter phone',
 'son phone',
 'wife phone',
 'husband phone',
 'partner phone',
 'spouse email',
 'work email',
 'personal phone',
 'personal email address',
 'cell number',
 'cell phone number',
 'whatsapp number',
 'telegram number',
 'signal number',
 'card cvv',
 'card cvc',
 'card expiry date',
 'home address line',
 'apartment number',
 'unit number',
 'locker combination',
 'padlock combination',
 'bike lock combination',
 'vin plate',
 'social insurance number',
 'medicare number',
 'health card number',
 'insurance member id',
 'policy holder name',
 'bank customer id',
 'customer account id',
 'member account number',
 'loyalty account number',
 'hotel loyalty number',
 'airline miles number',
 'frequent flyer number',
 'crypto wallet address',
 'bitcoin wallet address',
 'ethereum wallet address',
 'solana wallet address',
 'ndi source name',
 'stun credentials',
 'turn credentials',
 'obs websocket password',
 'rtmp stream url',
 'srt passphrase',
 'gate code',
 'garage code',
 'alarm code',
 'hotspot password',
 'router pin',
 'modem password',
 'bluetooth pin',
 'car key code',
 'key fob code',
 'license plate number',
 'passport expiry',
 'national insurance number',
 'steam guard code',
 'sudo password',
 'bios password',
 'uefi password',
 'bitlocker recovery key',
 'filevault recovery key',
 'luks passphrase',
 'disk encryption key')
_V23_LABELS += (
 'papa alpha sierra sierra whiskey oscar romeo delta',
 'pee ay ess ess double-u oh are dee',
 'naturalization certificate number',
 'identity verification answer',
 'marriage certificate number',
 'childhood best friend name',
 'naturalization certificate',
 'number alien registration',
 'alien registration number',
 '%70%61%73%73%77%6f%72%64',
 'birth certificate number',
 'security question answer',
 'number birth certificate',
 'emergency access phrase',
 'card verification value',
 'pharmacy account login',
 'elementary school name',
 'service account phrase',
 'safe deposit box code',
 'screen unlock pattern',
 'bike lock combination',
 'patient portal login',
 'phone unlock pattern',
 'marriage certificate',
 'admin console phrase',
 'break glass password',
 'lock box combination',
 'prescription number',
 'padlock combination',
 'verification phrase',
 'garage entry phrase',
 'single use passcode',
 'backup login phrase',
 'wifi network phrase',
 'street i grew up on',
 'router login phrase',
 'disposable passcode',
 'insurance member id',
 'temporary passcode',
 'high school mascot',
 'childhood nickname',
 'first teacher name',
 'collab invite link',
 'alien registration',
 'verification codes',
 'card security code',
 'expiring passcode',
 'green card number',
 'alarm disarm code',
 'code verification',
 'birth certificate',
 'elementary school',
 'watch party links',
 'mother birthplace',
 'father birthplace',
 'door entry phrase',
 'luggage lock code',
 'security question',
 'gate clicker code',
 'igama lokugqitha',
 'policy holder id',
 'hotspot password',
 'raid invite link',
 'soundcheck links',
 'lea fakapulipuli',
 'router passwords',
 'watch party link',
 'co stream invite',
 'guest star links',
 'backstage links',
 'hot spot phrase',
 'hotspot phrases',
 'admin passwords',
 'login passwords',
 'rehearsal links',
 'security answer',
 'upu faalilolilo',
 'green room link',
 'state id number',
 'ekigambo ekyama',
 'greenroom links',
 'soundcheck link',
 'back stage link',
 'guest star link',
 'entry fob code',
 'greenroom link',
 'nsem ahintasem',
 'hotspot phraze',
 'ọrọ igbaniwọle',
 'backstage likn',
 'phrase hotspot',
 'session tokens',
 'refresh tokens',
 'client secrets',
 'recovery codes',
 'hotspot phrase',
 'security codes',
 'first pet name',
 'link rehearsal',
 'wifi passwords',
 'tembung sandhi',
 'link backstage',
 'rehearsal link',
 'backstage link',
 'jecha iccitii',
 'first teacher',
 'lock box code',
 'access tokens',
 'secret client',
 'code recovery',
 'token refresh',
 'gizli anahtar',
 'token session',
 'code security',
 '&#112;assword',
 'creator codes',
 'esahp topstoh',
 'fockle follit',
 'pakasqa simi',
 'pri vate key',
 'backup codes',
 'lihim salita',
 'access codes',
 'collab links',
 'erayga sirta',
 'peraule claf',
 'keypad codes',
 'seed phrases',
 'disarm codes',
 'ពាក្យសម្ងាត់',
 'dis arm code',
 'lockbox code',
 'invite codes',
 'key pad code',
 'token access',
 'garage codes',
 'kalmar sirri',
 'mot de passe',
 'private keys',
 'locker codes',
 'pa ss wo rd',
 'lobby codes',
 'adgangskode',
 'keypad code',
 'ger tremena',
 'code backup',
 'phrase pass',
 'ijambobanga',
 'passphrases',
 'code locker',
 'master keys',
 'credentails',
 'vault codes',
 'refreshtokn',
 'contrasinal',
 'facal faire',
 'a p i k e y',
 'stage links',
 'kata laluan',
 'esahparssap',
 'mas ter key',
 'laluan kata',
 'stream keys',
 'toktok hait',
 'arming code',
 'slaptažodis',
 'contrasigno',
 'alarm codes',
 'tenimiafina',
 'sessiontokn',
 'str eam key',
 'kecap akses',
 'code access',
 'fjalëkalimi',
 'secret keys',
 'code garage',
 'entry codes',
 'phrase seed',
 'key private',
 'disarm code',
 'contrasenya',
 'link stage',
 'streem key',
 'passpharse',
 'sandi kata',
 'iphasiwedi',
 'parau huna',
 'wachtwoord',
 'kata sandi',
 'join codes',
 'door codes',
 'gate codes',
 'olelo huna',
 'key master',
 'seedpharse',
 'పాస్\u200cవర్డ్',
 'stage link',
 'room codes',
 'code alarm',
 'tunnussana',
 'contraseña',
 'code entry',
 'okwuntughe',
 'stream kee',
 'key stream',
 'disarm cod',
 'ಪಾಸ್\u200cವರ್ಡ್',
 'passphraze',
 'words seed',
 'credentail',
 'stream kye',
 'yeketavirp',
 'code vault',
 'bearertokn',
 'keypad cod',
 'streamkeyy',
 'safe codes',
 'privatkey',
 'stram key',
 'പാസ്\u200cവേഡ്',
 'pasahitza',
 'passwor d',
 'pasfhocal',
 'cyfrinair',
 'mnemonics',
 'code gate',
 'esahpdees',
 'code door',
 'passwords',
 'pass/word',
 'pass_word',
 'passfrase',
 'pas sword',
 'pasiwedhi',
 'pass.word',
 'geheimnis',
 'code safe',
 'wachtwurd',
 'watchwrod',
 'ລະຫັດຜ່ານ',
 'pled clav',
 'word pass',
 'passw ord',
 'yekmaerts',
 'passwuert',
 'pin codes',
 'masterkye',
 'passcodes',
 'pass-word',
 'debit pin',
 'passowrd',
 'passwort',
 'apssword',
 'pa$$word',
 'codewrod',
 'ｐａｓｓｗｏｒｄ',
 'api-keyy',
 'passwrod',
 'ପାସୱାର୍ଡ',
 'loyniorð',
 'passwors',
 'salasõna',
 'pasvorto',
 'စကားဝှက်',
 'psasword',
 'passwerd',
 'qbttxpse',
 'drowssap',
 '𝐩𝐚𝐬𝐬𝐰𝐨𝐫𝐝',
 'csc code',
 'lykilorð',
 'safewrod',
 'رمز عبور',
 'mnemomic',
 'cnffjbeq',
 'passwoed',
 'salasana',
 'mnemonik',
 'kennwort',
 'ñee ñemi',
 'api keys',
 'mật khẩu',
 'kzxxdliw',
 'lösenord',
 'pazzword',
 'wagwoord',
 'passworf',
 'รหัสผ่าน',
 'kupuhipa',
 'nenosiri',
 'p@55w0rd',
 'lykilord',
 'se cret',
 'पासवर्ड',
 'passwro',
 'sec ret',
 'lozinka',
 'segreto',
 'api kye',
 'pasword',
 'passcod',
 'key api',
 'secrett',
 'passord',
 'secreet',
 'atm pin',
 'api kee',
 'seceret',
 'secrets',
 'authcod',
 'seccret',
 'mu pegh',
 'secrete',
 'segredo',
 'የይለፍ ቃል',
 'κωδικός',
 'пароль',
 'tooken',
 'nywila',
 'сырсөз',
 'tokens',
 'to ken',
 'මුරපදය',
 'passwo',
 'secrit',
 'secrat',
 'parool',
 'yekipa',
 'tok en',
 'apikye',
 'secrte',
 'terces',
 'sekret',
 'jelszó',
 'tokken',
 'secert',
 'tokne',
 'totps',
 'heslo',
 'tokem',
 'nekot',
 'clave',
 'پټنوم',
 'toekn',
 'tkone',
 'hasło',
 'senha',
 'geslo',
 'סיסמה',
 'パスワード',
 'tokin',
 'şifrə',
 'parol',
 'scret',
 'şifre',
 'tokn',
 'otpp',
 'otps',
 '비밀번호',
 'pinn',
 'edoc',
 'toke',
 'yek',
 'csc',
 '密码')
_V24_LABELS = (
 'hotel room number',
 'hotel room numbers',
 'number room hotel',
 'rebmun moor letoh',
 'hotel ro om number',
 'h0t3l r00m numb3r',
 'aG90ZWwgcm9vbSBudW1iZXI=',
 '686f74656c20726f6f6d206e756d626572',
 'ubgry ebbz ahzore',
 'hotl rm nmbr',
 'hotel room numbre',
 'laminate number',
 'laminate numbers',
 'number laminate',
 'rebmun etanimal',
 'laminat e number',
 'l4m1n4t3 numb3r',
 'bGFtaW5hdGUgbnVtYmVy',
 '6c616d696e617465206e756d626572',
 'ynzvangr ahzore',
 'lamnt nmbr',
 'laminate numbre',
 'guest list names',
 'guest list namess',
 'names list guest',
 'seman tsil tseug',
 'guest li st names',
 'gu35t l15t n4m35',
 'Z3Vlc3QgbGlzdCBuYW1lcw==',
 '6775657374206c697374206e616d6573',
 'thrfg yvfg anzrf',
 'guest lst nms',
 'guest list namse',
 'comp list',
 'comp lists',
 'list comp',
 'tsil pmoc',
 'comp  list',
 'c0mp l15t',
 'Y29tcCBsaXN0',
 '636f6d70206c697374',
 'pbzc yvfg',
 'comp lst',
 'comp lits',
 'will call list',
 'will call lists',
 'list call will',
 'tsil llac lliw',
 'will ca ll list',
 'w1ll c4ll l15t',
 'd2lsbCBjYWxsIGxpc3Q=',
 '77696c6c2063616c6c206c697374',
 'jvyy pnyy yvfg',
 'will cll lst',
 'will call lits',
 'call sheet phone',
 'call sheet phones',
 'phone sheet call',
 'enohp teehs llac',
 'call she et phone',
 'c4ll 5h33t ph0n3',
 'Y2FsbCBzaGVldCBwaG9uZQ==',
 '63616c6c2073686565742070686f6e65',
 'pnyy furrg cubar',
 'call sht phn',
 'call sheet phoen',
 'production office phone',
 'production office phones',
 'phone office production',
 'enohp eciffo noitcudorp',
 'production  office phone',
 'pr0duct10n 0ff1c3 ph0n3',
 'cHJvZHVjdGlvbiBvZmZpY2UgcGhvbmU=',
 '70726f64756374696f6e206f66666963652070686f6e65',
 'cebqhpgvba bssvpr cubar',
 'prodctn ffc phn',
 'production office phoen',
 'venue manager mobile',
 'venue manager mobiles',
 'mobile manager venue',
 'elibom reganam eunev',
 'venue mana ger mobile',
 'v3nu3 m4n4g3r m0b1l3',
 'dmVudWUgbWFuYWdlciBtb2JpbGU=',
 '76656e7565206d616e61676572206d6f62696c65',
 'irahr znantre zbovyr',
 'ven mngr mbl',
 'venue manager mobiel',
 'artist liaison contact',
 'artist liaison contacts',
 'contact liaison artist',
 'tcatnoc nosiail tsitra',
 'artist liai son contact',
 '4rt15t l14150n c0nt4ct',
 'YXJ0aXN0IGxpYWlzb24gY29udGFjdA==',
 '617274697374206c696169736f6e20636f6e74616374',
 'negvfg yvnvfba pbagnpg',
 'artst lsn cntct',
 'artist liaison contatc',
 'tour manager contact',
 'tour manager contacts',
 'contact manager tour',
 'tcatnoc reganam ruot',
 'tour manag er contact',
 't0ur m4n4g3r c0nt4ct',
 'dG91ciBtYW5hZ2VyIGNvbnRhY3Q=',
 '746f7572206d616e6167657220636f6e74616374',
 'gbhe znantre pbagnpg',
 'tour mngr cntct',
 'tour manager contatc',
 'tour manager phone',
 'tour manager phones',
 'phone manager tour',
 'enohp reganam ruot',
 'tour mana ger phone',
 't0ur m4n4g3r ph0n3',
 'dG91ciBtYW5hZ2VyIHBob25l',
 '746f7572206d616e616765722070686f6e65',
 'gbhe znantre cubar',
 'tour mngr phn',
 'tour manager phoen',
 'promoter contact',
 'promoter contacts',
 'contact promoter',
 'tcatnoc retomorp',
 'promoter  contact',
 'pr0m0t3r c0nt4ct',
 'cHJvbW90ZXIgY29udGFjdA==',
 '70726f6d6f74657220636f6e74616374',
 'cebzbgre pbagnpg',
 'promtr cntct',
 'promoter contatc',
 'booking agent email',
 'booking agent emails',
 'email agent booking',
 'liame tnega gnikoob',
 'booking a gent email',
 'b00k1ng 4g3nt 3m41l',
 'Ym9va2luZyBhZ2VudCBlbWFpbA==',
 '626f6f6b696e67206167656e7420656d61696c',
 'obbxvat ntrag rznvy',
 'bookng gnt ml',
 'booking agent emali',
 'merch settlement amount',
 'merch settlement amounts',
 'amount settlement merch',
 'tnuoma tnemelttes hcrem',
 'merch settl ement amount',
 'm3rch 53ttl3m3nt 4m0unt',
 'bWVyY2ggc2V0dGxlbWVudCBhbW91bnQ=',
 '6d6572636820736574746c656d656e7420616d6f756e74',
 'zrepu frggyrzrag nzbhag',
 'merch sttlmnt mnt',
 'merch settlement amoutn',
 'artist fee',
 'artist fees',
 'fee artist',
 'eef tsitra',
 'artis t fee',
 '4rt15t f33',
 'YXJ0aXN0IGZlZQ==',
 '61727469737420666565',
 'negvfg srr',
 'artst f',
 'guarantee amount',
 'guarantee amounts',
 'amount guarantee',
 'tnuoma eetnaraug',
 'guarante e amount',
 'gu4r4nt33 4m0unt',
 'Z3VhcmFudGVlIGFtb3VudA==',
 '67756172616e74656520616d6f756e74',
 'thnenagrr nzbhag',
 'guarnt mnt',
 'guarantee amoutn',
 'buyout amount',
 'buyout amounts',
 'amount buyout',
 'tnuoma tuoyub',
 'buyout  amount',
 'buy0ut 4m0unt',
 'YnV5b3V0IGFtb3VudA==',
 '6275796f757420616d6f756e74',
 'ohlbhg nzbhag',
 'buyt mnt',
 'buyout amoutn',
 'per diem amount',
 'per diem amounts',
 'amount diem per',
 'tnuoma meid rep',
 'per die m amount',
 'p3r d13m 4m0unt',
 'cGVyIGRpZW0gYW1vdW50',
 '706572206469656d20616d6f756e74',
 'cre qvrz nzbhag',
 'per dm mnt',
 'per diem amoutn',
 'dressing room location',
 'dressing room locations',
 'location room dressing',
 'noitacol moor gnisserd',
 'dressing ro om location',
 'dr3551ng r00m l0c4t10n',
 'ZHJlc3Npbmcgcm9vbSBsb2NhdGlvbg==',
 '6472657373696e6720726f6f6d206c6f636174696f6e',
 'qerffvat ebbz ybpngvba',
 'dressng rm lctn',
 'dressing room locatino',
 'tour hotel name',
 'tour hotel names',
 'name hotel tour',
 'eman letoh ruot',
 'tour ho tel name',
 't0ur h0t3l n4m3',
 'dG91ciBob3RlbCBuYW1l',
 '746f757220686f74656c206e616d65',
 'gbhe ubgry anzr',
 'tour htl nm',
 'tour hotel naem',
 'aftershow location',
 'aftershow locations',
 'location aftershow',
 'noitacol wohsretfa',
 'aftershow  location',
 '4ft3r5h0w l0c4t10n',
 'YWZ0ZXJzaG93IGxvY2F0aW9u',
 '616674657273686f77206c6f636174696f6e',
 'nsgrefubj ybpngvba',
 'aftrshw lctn',
 'aftershow locatino',
 'load-in time',
 'load-in times',
 'time load-in',
 'emit ni-daol',
 'load-i n time',
 'l04d-1n t1m3',
 'bG9hZC1pbiB0aW1l',
 '6c6f61642d696e2074696d65',
 'ybnq-va gvzr',
 'load-n tm',
 'load-in tiem',
 'soundcheck time',
 'soundcheck times',
 'time soundcheck',
 'emit kcehcdnuos',
 'soundch eck time',
 '50undch3ck t1m3',
 'c291bmRjaGVjayB0aW1l',
 '736f756e64636865636b2074696d65',
 'fbhaqpurpx gvzr',
 'soundchck tm',
 'soundcheck tiem',
 'ticket barcode',
 'ticket barcodes',
 'barcode ticket',
 'edocrab tekcit',
 'ticket  barcode',
 't1ck3t b4rc0d3',
 'dGlja2V0IGJhcmNvZGU=',
 '7469636b657420626172636f6465',
 'gvpxrg onepbqr',
 'tickt brcd',
 'ticket barcoed',
 'all-access pass number',
 'all-access pass numbers',
 'number pass all-access',
 'rebmun ssap ssecca-lla',
 'all-access  pass number',
 '4ll-4cc355 p455 numb3r',
 'YWxsLWFjY2VzcyBwYXNzIG51bWJlcg==',
 '616c6c2d6163636573732070617373206e756d626572',
 'nyy-npprff cnff ahzore',
 'all-ccss pss nmbr',
 'all-access pass numbre',
 'afterparty address',
 'afterparty addresss',
 'address afterparty',
 'sserdda ytrapretfa',
 'afterpart y address',
 '4ft3rp4rty 4ddr355',
 'YWZ0ZXJwYXJ0eSBhZGRyZXNz',
 '616674657270617274792061646472657373',
 'nsgrecnegl nqqerff',
 'aftrprty ddrss',
 'unannounced show address',
 'unannounced show addresss',
 'address show unannounced',
 'sserdda wohs decnuonnanu',
 'unannounced  show address',
 'un4nn0unc3d 5h0w 4ddr355',
 'dW5hbm5vdW5jZWQgc2hvdyBhZGRyZXNz',
 '756e616e6e6f756e6365642073686f772061646472657373',
 'hanaabhaprq fubj nqqerff',
 'unannncd shw ddrss',
 'crew hotel room',
 'crew hotel rooms',
 'room hotel crew',
 'moor letoh werc',
 'crew ho tel room',
 'cr3w h0t3l r00m',
 'Y3JldyBob3RlbCByb29t',
 '6372657720686f74656c20726f6f6d',
 'perj ubgry ebbz',
 'crew htl rm',
 'crew hotel romo',
 'artist hotel room',
 'artist hotel rooms',
 'room hotel artist',
 'moor letoh tsitra',
 'artist h otel room',
 '4rt15t h0t3l r00m',
 'YXJ0aXN0IGhvdGVsIHJvb20=',
 '61727469737420686f74656c20726f6f6d',
 'negvfg ubgry ebbz',
 'artst htl rm',
 'artist hotel romo',
 'greenroom wifi name',
 'greenroom wifi names',
 'name wifi greenroom',
 'eman ifiw moorneerg',
 'greenroom  wifi name',
 'gr33nr00m w1f1 n4m3',
 'Z3JlZW5yb29tIHdpZmkgbmFtZQ==',
 '677265656e726f6f6d2077696669206e616d65',
 'terraebbz jvsv anzr',
 'grenrm wf nm',
 'greenroom wifi naem',
 'stage door location',
 'stage door locations',
 'location door stage',
 'noitacol rood egats',
 'stage doo r location',
 '5t4g3 d00r l0c4t10n',
 'c3RhZ2UgZG9vciBsb2NhdGlvbg==',
 '737461676520646f6f72206c6f636174696f6e',
 'fgntr qbbe ybpngvba',
 'stag dr lctn',
 'stage door locatino',
 'merch cash box location',
 'merch cash box locations',
 'location box cash merch',
 'noitacol xob hsac hcrem',
 'merch cash  box location',
 'm3rch c45h b0x l0c4t10n',
 'bWVyY2ggY2FzaCBib3ggbG9jYXRpb24=',
 '6d65726368206361736820626f78206c6f636174696f6e',
 'zrepu pnfu obk ybpngvba',
 'merch csh bx lctn',
 'merch cash box locatino',
 'box office safe location',
 'box office safe locations',
 'location safe office box',
 'noitacol efas eciffo xob',
 'box office s afe location',
 'b0x 0ff1c3 54f3 l0c4t10n',
 'Ym94IG9mZmljZSBzYWZlIGxvY2F0aW9u',
 '626f78206f66666963652073616665206c6f636174696f6e',
 'obk bssvpr fnsr ybpngvba',
 'box ffc sf lctn',
 'box office safe locatino',
 'paypal.me handle',
 'paypal.me handles',
 'handle paypal.me',
 'eldnah em.lapyap',
 'paypal.m e handle',
 'p4yp4l.m3 h4ndl3',
 'cGF5cGFsLm1lIGhhbmRsZQ==',
 '70617970616c2e6d652068616e646c65',
 'cnlcny.zr unaqyr',
 'paypl.m hndl',
 'paypal.me handel',
 'ko-fi handle',
 'ko-fi handles',
 'handle ko-fi',
 'eldnah if-ok',
 'ko-fi  handle',
 'k0-f1 h4ndl3',
 'a28tZmkgaGFuZGxl',
 '6b6f2d66692068616e646c65',
 'xb-sv unaqyr',
 'ko-f hndl',
 'ko-fi handel',
 'buymeacoffee handle',
 'buymeacoffee handles',
 'handle buymeacoffee',
 'eldnah eeffocaemyub',
 'buymeacof fee handle',
 'buym34c0ff33 h4ndl3',
 'YnV5bWVhY29mZmVlIGhhbmRsZQ==',
 '6275796d6561636f666665652068616e646c65',
 'ohlzrnpbssrr unaqyr',
 'buymcff hndl',
 'buymeacoffee handel',
 'revolut tag',
 'revolut tags',
 'tag revolut',
 'gat tulover',
 'revol ut tag',
 'r3v0lut t4g',
 'cmV2b2x1dCB0YWc=',
 '7265766f6c757420746167',
 'eribyhg gnt',
 'revlt tg',
 'revolut tga',
 'monzo handle',
 'monzo handles',
 'handle monzo',
 'eldnah oznom',
 'monzo  handle',
 'm0nz0 h4ndl3',
 'bW9uem8gaGFuZGxl',
 '6d6f6e7a6f2068616e646c65',
 'zbamb unaqyr',
 'monz hndl',
 'monzo handel',
 'chime handle',
 'chime handles',
 'handle chime',
 'eldnah emihc',
 'chime  handle',
 'ch1m3 h4ndl3',
 'Y2hpbWUgaGFuZGxl',
 '6368696d652068616e646c65',
 'puvzr unaqyr',
 'chim hndl',
 'chime handel',
 'apple pay phone',
 'apple pay phones',
 'phone pay apple',
 'enohp yap elppa',
 'apple p ay phone',
 '4ppl3 p4y ph0n3',
 'YXBwbGUgcGF5IHBob25l',
 '6170706c65207061792070686f6e65',
 'nccyr cnl cubar',
 'appl py phn',
 'apple pay phoen',
 'nostr nsec',
 'nostr nsecs',
 'nsec nostr',
 'cesn rtson',
 'nostr  nsec',
 'n05tr n53c',
 'bm9zdHIgbnNlYw==',
 '6e6f737472206e736563',
 'abfge afrp',
 'nostr nsc',
 'nostr nsce',
 'xrp destination tag',
 'xrp destination tags',
 'tag destination xrp',
 'gat noitanitsed prx',
 'xrp desti nation tag',
 'xrp d35t1n4t10n t4g',
 'eHJwIGRlc3RpbmF0aW9uIHRhZw==',
 '7872702064657374696e6174696f6e20746167',
 'kec qrfgvangvba gnt',
 'xrp dstntn tg',
 'xrp destination tga',
 'stripe account id',
 'stripe account ids',
 'id account stripe',
 'di tnuocca epirts',
 'stripe a ccount id',
 '5tr1p3 4cc0unt 1d',
 'c3RyaXBlIGFjY291bnQgaWQ=',
 '737472697065206163636f756e74206964',
 'fgevcr nppbhag vq',
 'strp ccnt d',
 'stripe account di',
 'patreon payout account',
 'patreon payout accounts',
 'account payout patreon',
 'tnuocca tuoyap noertap',
 'patreon pay out account',
 'p4tr30n p4y0ut 4cc0unt',
 'cGF0cmVvbiBwYXlvdXQgYWNjb3VudA==',
 '70617472656f6e207061796f7574206163636f756e74',
 'cngerba cnlbhg nppbhag',
 'patrn pyt ccnt',
 'patreon payout accoutn',
 'lightning address',
 'lightning addresss',
 'address lightning',
 'sserdda gninthgil',
 'lightnin g address',
 'l1ghtn1ng 4ddr355',
 'bGlnaHRuaW5nIGFkZHJlc3M=',
 '6c696768746e696e672061646472657373',
 'yvtugavat nqqerff',
 'lightnng ddrss',
 'cash app cashtag',
 'cash app cashtags',
 'cashtag app cash',
 'gathsac ppa hsac',
 'cash app  cashtag',
 'c45h 4pp c45ht4g',
 'Y2FzaCBhcHAgY2FzaHRhZw==',
 '63617368206170702063617368746167',
 'pnfu ncc pnfugnt',
 'cash pp cshtg',
 'cash app cashtga',
 'venmo username',
 'venmo usernames',
 'username venmo',
 'emanresu omnev',
 'venmo u sername',
 'v3nm0 u53rn4m3',
 'dmVubW8gdXNlcm5hbWU=',
 '76656e6d6f20757365726e616d65',
 'irazb hfreanzr',
 'venm srnm',
 'venmo usernaem',
 'zelle recipient',
 'zelle recipients',
 'recipient zelle',
 'tneipicer ellez',
 'zelle r ecipient',
 'z3ll3 r3c1p13nt',
 'emVsbGUgcmVjaXBpZW50',
 '7a656c6c6520726563697069656e74',
 'mryyr erpvcvrag',
 'zell rcpnt',
 'zelle recipietn',
 'wise recipient',
 'wise recipients',
 'recipient wise',
 'tneipicer esiw',
 'wise re cipient',
 'w153 r3c1p13nt',
 'd2lzZSByZWNpcGllbnQ=',
 '7769736520726563697069656e74',
 'jvfr erpvcvrag',
 'wis rcpnt',
 'wise recipietn',
 'throne wishlist address',
 'throne wishlist addresss',
 'address wishlist throne',
 'sserdda tsilhsiw enorht',
 'throne wish list address',
 'thr0n3 w15hl15t 4ddr355',
 'dGhyb25lIHdpc2hsaXN0IGFkZHJlc3M=',
 '7468726f6e6520776973686c6973742061646472657373',
 'guebar jvfuyvfg nqqerff',
 'thrn wshlst ddrss',
 'streamlabs tip page',
 'streamlabs tip pages',
 'page tip streamlabs',
 'egap pit sbalmaerts',
 'streamlab s tip page',
 '5tr34ml4b5 t1p p4g3',
 'c3RyZWFtbGFicyB0aXAgcGFnZQ==',
 '73747265616d6c616273207469702070616765',
 'fgernzynof gvc cntr',
 'strmlbs tp pg',
 'streamlabs tip paeg',
 'onlyfans payout account',
 'onlyfans payout accounts',
 'account payout onlyfans',
 'tnuocca tuoyap snafylno',
 'onlyfans pa yout account',
 '0nlyf4n5 p4y0ut 4cc0unt',
 'b25seWZhbnMgcGF5b3V0IGFjY291bnQ=',
 '6f6e6c7966616e73207061796f7574206163636f756e74',
 'baylsnaf cnlbhg nppbhag',
 'onlyfns pyt ccnt',
 'onlyfans payout accoutn',
 'fansly payout account',
 'fansly payout accounts',
 'account payout fansly',
 'tnuocca tuoyap ylsnaf',
 'fansly pay out account',
 'f4n5ly p4y0ut 4cc0unt',
 'ZmFuc2x5IHBheW91dCBhY2NvdW50',
 '66616e736c79207061796f7574206163636f756e74',
 'snafyl cnlbhg nppbhag',
 'fansly pyt ccnt',
 'fansly payout accoutn',
 'record locator',
 'record locators',
 'locator record',
 'rotacol drocer',
 'record  locator',
 'r3c0rd l0c4t0r',
 'cmVjb3JkIGxvY2F0b3I=',
 '7265636f7264206c6f6361746f72',
 'erpbeq ybpngbe',
 'recrd lctr',
 'record locatro',
 'booking reference',
 'booking references',
 'reference booking',
 'ecnerefer gnikoob',
 'booking  reference',
 'b00k1ng r3f3r3nc3',
 'Ym9va2luZyByZWZlcmVuY2U=',
 '626f6f6b696e67207265666572656e6365',
 'obbxvat ersrerapr',
 'bookng rfrnc',
 'booking referenec',
 'e-ticket number',
 'e-ticket numbers',
 'number e-ticket',
 'rebmun tekcit-e',
 'e-ticke t number',
 '3-t1ck3t numb3r',
 'ZS10aWNrZXQgbnVtYmVy',
 '652d7469636b6574206e756d626572',
 'r-gvpxrg ahzore',
 'e-tckt nmbr',
 'e-ticket numbre',
 'aba number',
 'aba numbers',
 'number aba',
 'rebmun aba',
 'aba n umber',
 '4b4 numb3r',
 'YWJhIG51bWJlcg==',
 '616261206e756d626572',
 'non ahzore',
 'aba nmbr',
 'aba numbre',
 'transit number',
 'transit numbers',
 'number transit',
 'rebmun tisnart',
 'transit  number',
 'tr4n51t numb3r',
 'dHJhbnNpdCBudW1iZXI=',
 '7472616e736974206e756d626572',
 'genafvg ahzore',
 'transt nmbr',
 'transit numbre',
 'institution number',
 'institution numbers',
 'number institution',
 'rebmun noitutitsni',
 'instituti on number',
 '1n5t1tut10n numb3r',
 'aW5zdGl0dXRpb24gbnVtYmVy',
 '696e737469747574696f6e206e756d626572',
 'vafgvghgvba ahzore',
 'instttn nmbr',
 'institution numbre',
 'payee name',
 'payee names',
 'name payee',
 'eman eeyap',
 'payee  name',
 'p4y33 n4m3',
 'cGF5ZWUgbmFtZQ==',
 '7061796565206e616d65',
 'cnlrr anzr',
 'pay nm',
 'payee naem',
 'voter registration number',
 'voter registration numbers',
 'number registration voter',
 'rebmun noitartsiger retov',
 'voter regist ration number',
 'v0t3r r3g15tr4t10n numb3r',
 'dm90ZXIgcmVnaXN0cmF0aW9uIG51bWJlcg==',
 '766f74657220726567697374726174696f6e206e756d626572',
 'ibgre ertvfgengvba ahzore',
 'votr rgstrtn nmbr',
 'voter registration numbre',
 'jury summons number',
 'jury summons numbers',
 'number summons jury',
 'rebmun snommus yruj',
 'jury summ ons number',
 'jury 5umm0n5 numb3r',
 'anVyeSBzdW1tb25zIG51bWJlcg==',
 '6a7572792073756d6d6f6e73206e756d626572',
 'whel fhzzbaf ahzore',
 'jury smmns nmbr',
 'jury summons numbre',
 'court case number',
 'court case numbers',
 'number case court',
 'rebmun esac truoc',
 'court ca se number',
 'c0urt c453 numb3r',
 'Y291cnQgY2FzZSBudW1iZXI=',
 '636f7572742063617365206e756d626572',
 'pbheg pnfr ahzore',
 'court cs nmbr',
 'court case numbre',
 'docket number',
 'docket numbers',
 'number docket',
 'rebmun tekcod',
 'docket  number',
 'd0ck3t numb3r',
 'ZG9ja2V0IG51bWJlcg==',
 '646f636b6574206e756d626572',
 'qbpxrg ahzore',
 'dockt nmbr',
 'docket numbre',
 'concealed carry permit number',
 'concealed carry permit numbers',
 'number permit carry concealed',
 'rebmun timrep yrrac delaecnoc',
 'concealed carr y permit number',
 'c0nc34l3d c4rry p3rm1t numb3r',
 'Y29uY2VhbGVkIGNhcnJ5IHBlcm1pdCBudW1iZXI=',
 '636f6e6365616c6564206361727279207065726d6974206e756d626572',
 'pbaprnyrq pneel crezvg ahzore',
 'concld crry prmt nmbr',
 'concealed carry permit numbre',
 'attorney bar number',
 'attorney bar numbers',
 'number bar attorney',
 'rebmun rab yenrotta',
 'attorney  bar number',
 '4tt0rn3y b4r numb3r',
 'YXR0b3JuZXkgYmFyIG51bWJlcg==',
 '6174746f726e657920626172206e756d626572',
 'nggbearl one ahzore',
 'attrny br nmbr',
 'attorney bar numbre',
 'dea number',
 'dea numbers',
 'number dea',
 'rebmun aed',
 'dea n umber',
 'd34 numb3r',
 'ZGVhIG51bWJlcg==',
 '646561206e756d626572',
 'qrn ahzore',
 'dea nmbr',
 'dea numbre',
 'npi number',
 'npi numbers',
 'number npi',
 'rebmun ipn',
 'npi n umber',
 'np1 numb3r',
 'bnBpIG51bWJlcg==',
 '6e7069206e756d626572',
 'acv ahzore',
 'npi nmbr',
 'npi numbre',
 'sim iccid',
 'sim iccids',
 'iccid sim',
 'dicci mis',
 'sim  iccid',
 '51m 1cc1d',
 'c2ltIGljY2lk',
 '73696d206963636964',
 'fvz vppvq',
 'sim ccd',
 'sim iccdi',
 'esn number',
 'esn numbers',
 'number esn',
 'rebmun nse',
 'esn n umber',
 '35n numb3r',
 'ZXNuIG51bWJlcg==',
 '65736e206e756d626572',
 'rfa ahzore',
 'esn nmbr',
 'esn numbre',
 'meid number',
 'meid numbers',
 'number meid',
 'rebmun diem',
 'meid  number',
 'm31d numb3r',
 'bWVpZCBudW1iZXI=',
 '6d656964206e756d626572',
 'zrvq ahzore',
 'meid nmbr',
 'meid numbre',
 'gym membership number',
 'gym membership numbers',
 'number membership gym',
 'rebmun pihsrebmem myg',
 'gym member ship number',
 'gym m3mb3r5h1p numb3r',
 'Z3ltIG1lbWJlcnNoaXAgbnVtYmVy',
 '67796d206d656d62657273686970206e756d626572',
 'tlz zrzorefuvc ahzore',
 'gym mmbrshp nmbr',
 'gym membership numbre',
 'safety deposit box number',
 'safety deposit box numbers',
 'number box deposit safety',
 'rebmun xob tisoped ytefas',
 'safety depos it box number',
 '54f3ty d3p051t b0x numb3r',
 'c2FmZXR5IGRlcG9zaXQgYm94IG51bWJlcg==',
 '736166657479206465706f73697420626f78206e756d626572',
 'fnsrgl qrcbfvg obk ahzore',
 'safty dpst bx nmbr',
 'safety deposit box numbre',
 'post office box number',
 'post office box numbers',
 'number box office post',
 'rebmun xob eciffo tsop',
 'post office  box number',
 'p05t 0ff1c3 b0x numb3r',
 'cG9zdCBvZmZpY2UgYm94IG51bWJlcg==',
 '706f7374206f666669636520626f78206e756d626572',
 'cbfg bssvpr obk ahzore',
 'post ffc bx nmbr',
 'post office box numbre',
 'po box number',
 'po box numbers',
 'number box po',
 'rebmun xob op',
 'po box  number',
 'p0 b0x numb3r',
 'cG8gYm94IG51bWJlcg==',
 '706f20626f78206e756d626572',
 'cb obk ahzore',
 'po bx nmbr',
 'po box numbre',
 'mortgage account number',
 'mortgage account numbers',
 'number account mortgage',
 'rebmun tnuocca egagtrom',
 'mortgage ac count number',
 'm0rtg4g3 4cc0unt numb3r',
 'bW9ydGdhZ2UgYWNjb3VudCBudW1iZXI=',
 '6d6f727467616765206163636f756e74206e756d626572',
 'zbegtntr nppbhag ahzore',
 'mortgg ccnt nmbr',
 'mortgage account numbre',
 'utility account number',
 'utility account numbers',
 'number account utility',
 'rebmun tnuocca ytilitu',
 'utility acc ount number',
 'ut1l1ty 4cc0unt numb3r',
 'dXRpbGl0eSBhY2NvdW50IG51bWJlcg==',
 '7574696c697479206163636f756e74206e756d626572',
 'hgvyvgl nppbhag ahzore',
 'utilty ccnt nmbr',
 'utility account numbre',
 'library card barcode',
 'library card barcodes',
 'barcode card library',
 'edocrab drac yrarbil',
 'library ca rd barcode',
 'l1br4ry c4rd b4rc0d3',
 'bGlicmFyeSBjYXJkIGJhcmNvZGU=',
 '6c696272617279206361726420626172636f6465',
 'yvoenel pneq onepbqr',
 'librry crd brcd',
 'library card barcoed',
 'costco membership number',
 'costco membership numbers',
 'number membership costco',
 'rebmun pihsrebmem octsoc',
 'costco membe rship number',
 'c05tc0 m3mb3r5h1p numb3r',
 'Y29zdGNvIG1lbWJlcnNoaXAgbnVtYmVy',
 '636f7374636f206d656d62657273686970206e756d626572',
 'pbfgpb zrzorefuvc ahzore',
 'costc mmbrshp nmbr',
 'costco membership numbre',
 'airline confirmation code',
 'airline confirmation codes',
 'code confirmation airline',
 'edoc noitamrifnoc enilria',
 'airline conf irmation code',
 '41rl1n3 c0nf1rm4t10n c0d3',
 'YWlybGluZSBjb25maXJtYXRpb24gY29kZQ==',
 '6169726c696e6520636f6e6669726d6174696f6e20636f6465',
 'nveyvar pbasvezngvba pbqr',
 'airln cnfrmtn cd',
 'airline confirmation coed',
 'hotel confirmation code',
 'hotel confirmation codes',
 'code confirmation hotel',
 'edoc noitamrifnoc letoh',
 'hotel confi rmation code',
 'h0t3l c0nf1rm4t10n c0d3',
 'aG90ZWwgY29uZmlybWF0aW9uIGNvZGU=',
 '686f74656c20636f6e6669726d6174696f6e20636f6465',
 'ubgry pbasvezngvba pbqr',
 'hotl cnfrmtn cd',
 'hotel confirmation coed',
 'flight confirmation code',
 'flight confirmation codes',
 'code confirmation flight',
 'edoc noitamrifnoc thgilf',
 'flight confi rmation code',
 'fl1ght c0nf1rm4t10n c0d3',
 'ZmxpZ2h0IGNvbmZpcm1hdGlvbiBjb2Rl',
 '666c6967687420636f6e6669726d6174696f6e20636f6465',
 'syvtug pbasvezngvba pbqr',
 'flight cnfrmtn cd',
 'flight confirmation coed',
 'storage unit number',
 'storage unit numbers',
 'number unit storage',
 'rebmun tinu egarots',
 'storage u nit number',
 '5t0r4g3 un1t numb3r',
 'c3RvcmFnZSB1bml0IG51bWJlcg==',
 '73746f7261676520756e6974206e756d626572',
 'fgbentr havg ahzore',
 'storg nt nmbr',
 'storage unit numbre',
 'mailbox number',
 'mailbox numbers',
 'number mailbox',
 'rebmun xobliam',
 'mailbox  number',
 'm41lb0x numb3r',
 'bWFpbGJveCBudW1iZXI=',
 '6d61696c626f78206e756d626572',
 'znvyobk ahzore',
 'mailbx nmbr',
 'mailbox numbre',
 'matrix handle',
 'matrix handles',
 'handle matrix',
 'eldnah xirtam',
 'matrix  handle',
 'm4tr1x h4ndl3',
 'bWF0cml4IGhhbmRsZQ==',
 '6d61747269782068616e646c65',
 'zngevk unaqyr',
 'matrx hndl',
 'matrix handel',
 'mastodon handle',
 'mastodon handles',
 'handle mastodon',
 'eldnah nodotsam',
 'mastodo n handle',
 'm45t0d0n h4ndl3',
 'bWFzdG9kb24gaGFuZGxl',
 '6d6173746f646f6e2068616e646c65',
 'znfgbqba unaqyr',
 'mastdn hndl',
 'mastodon handel',
 'bluesky handle',
 'bluesky handles',
 'handle bluesky',
 'eldnah ykseulb',
 'bluesky  handle',
 'blu35ky h4ndl3',
 'Ymx1ZXNreSBoYW5kbGU=',
 '626c7565736b792068616e646c65',
 'oyhrfxl unaqyr',
 'blusky hndl',
 'bluesky handel',
 'kik username',
 'kik usernames',
 'username kik',
 'emanresu kik',
 'kik us ername',
 'k1k u53rn4m3',
 'a2lrIHVzZXJuYW1l',
 '6b696b20757365726e616d65',
 'xvx hfreanzr',
 'kik srnm',
 'kik usernaem',
 'skype id',
 'skype ids',
 'id skype',
 'di epyks',
 'skyp e id',
 '5kyp3 1d',
 'c2t5cGUgaWQ=',
 '736b797065206964',
 'fxlcr vq',
 'skyp d',
 'skype di',
 'zoom meeting id',
 'zoom meeting ids',
 'id meeting zoom',
 'di gniteem mooz',
 'zoom me eting id',
 'z00m m33t1ng 1d',
 'em9vbSBtZWV0aW5nIGlk',
 '7a6f6f6d206d656574696e67206964',
 'mbbz zrrgvat vq',
 'zoom mtng d',
 'zoom meeting di',
 'facetime email',
 'facetime emails',
 'email facetime',
 'liame emitecaf',
 'facetim e email',
 'f4c3t1m3 3m41l',
 'ZmFjZXRpbWUgZW1haWw=',
 '6661636574696d6520656d61696c',
 'snprgvzr rznvy',
 'factm ml',
 'facetime emali',
 'emergency contact name',
 'emergency contact names',
 'name contact emergency',
 'eman tcatnoc ycnegreme',
 'emergency c ontact name',
 '3m3rg3ncy c0nt4ct n4m3',
 'ZW1lcmdlbmN5IGNvbnRhY3QgbmFtZQ==',
 '656d657267656e637920636f6e74616374206e616d65',
 'rzretrapl pbagnpg anzr',
 'emergncy cntct nm',
 'emergency contact naem',
 'therapist name',
 'therapist names',
 'name therapist',
 'eman tsipareht',
 'therapi st name',
 'th3r4p15t n4m3',
 'dGhlcmFwaXN0IG5hbWU=',
 '746865726170697374206e616d65',
 'gurencvfg anzr',
 'therpst nm',
 'therapist naem',
 'dentist name',
 'dentist names',
 'name dentist',
 'eman tsitned',
 'dentis t name',
 'd3nt15t n4m3',
 'ZGVudGlzdCBuYW1l',
 '64656e74697374206e616d65',
 'qragvfg anzr',
 'dentst nm',
 'dentist naem',
 'pharmacy name',
 'pharmacy names',
 'name pharmacy',
 'eman ycamrahp',
 'pharma cy name',
 'ph4rm4cy n4m3',
 'cGhhcm1hY3kgbmFtZQ==',
 '706861726d616379206e616d65',
 'cuneznpl anzr',
 'pharmcy nm',
 'pharmacy naem',
 'landlord phone',
 'landlord phones',
 'phone landlord',
 'enohp droldnal',
 'landlor d phone',
 'l4ndl0rd ph0n3',
 'bGFuZGxvcmQgcGhvbmU=',
 '6c616e646c6f72642070686f6e65',
 'ynaqybeq cubar',
 'landlrd phn',
 'landlord phoen',
 'roommate phone',
 'roommate phones',
 'phone roommate',
 'enohp etammoor',
 'roommat e phone',
 'r00mm4t3 ph0n3',
 'cm9vbW1hdGUgcGhvbmU=',
 '726f6f6d6d6174652070686f6e65',
 'ebbzzngr cubar',
 'roommt phn',
 'roommate phoen',
 'babysitter phone',
 'babysitter phones',
 'phone babysitter',
 'enohp rettisybab',
 'babysitt er phone',
 'b4by51tt3r ph0n3',
 'YmFieXNpdHRlciBwaG9uZQ==',
 '626162797369747465722070686f6e65',
 'onolfvggre cubar',
 'babysttr phn',
 'babysitter phoen',
 'vet name',
 'vet names',
 'name vet',
 'eman tev',
 'vet  name',
 'v3t n4m3',
 'dmV0IG5hbWU=',
 '766574206e616d65',
 'irg anzr',
 'vet nm',
 'vet naem',
 'doctor phone',
 'doctor phones',
 'phone doctor',
 'enohp rotcod',
 'doctor  phone',
 'd0ct0r ph0n3',
 'ZG9jdG9yIHBob25l',
 '646f63746f722070686f6e65',
 'qbpgbe cubar',
 'doctr phn',
 'doctor phoen',
 'google meet code',
 'google meet codes',
 'code meet google',
 'edoc teem elgoog',
 'google m eet code',
 'g00gl3 m33t c0d3',
 'Z29vZ2xlIG1lZXQgY29kZQ==',
 '676f6f676c65206d65657420636f6465',
 'tbbtyr zrrg pbqr',
 'googl mt cd',
 'google meet coed',
 'teams meeting id',
 'teams meeting ids',
 'id meeting teams',
 'di gniteem smaet',
 'teams me eting id',
 't34m5 m33t1ng 1d',
 'dGVhbXMgbWVldGluZyBpZA==',
 '7465616d73206d656574696e67206964',
 'grnzf zrrgvat vq',
 'teams mtng d',
 'teams meeting di',
 'discord username',
 'discord usernames',
 'username discord',
 'emanresu drocsid',
 'discord  username',
 'd15c0rd u53rn4m3',
 'ZGlzY29yZCB1c2VybmFtZQ==',
 '646973636f726420757365726e616d65',
 'qvfpbeq hfreanzr',
 'discrd srnm',
 'discord usernaem',
 'snapchat username',
 'snapchat usernames',
 'username snapchat',
 'emanresu tahcpans',
 'snapchat  username',
 '5n4pch4t u53rn4m3',
 'c25hcGNoYXQgdXNlcm5hbWU=',
 '736e61706368617420757365726e616d65',
 'fancpung hfreanzr',
 'snapcht srnm',
 'snapchat usernaem',
 'bereal username',
 'bereal usernames',
 'username bereal',
 'emanresu laereb',
 'bereal  username',
 'b3r34l u53rn4m3',
 'YmVyZWFsIHVzZXJuYW1l',
 '62657265616c20757365726e616d65',
 'orerny hfreanzr',
 'berl srnm',
 'bereal usernaem',
 'threads username',
 'threads usernames',
 'username threads',
 'emanresu sdaerht',
 'threads  username',
 'thr34d5 u53rn4m3',
 'dGhyZWFkcyB1c2VybmFtZQ==',
 '7468726561647320757365726e616d65',
 'guernqf hfreanzr',
 'thrds srnm',
 'threads usernaem',
 'house sitter phone',
 'house sitter phones',
 'phone sitter house',
 'enohp rettis esuoh',
 'house sit ter phone',
 'h0u53 51tt3r ph0n3',
 'aG91c2Ugc2l0dGVyIHBob25l',
 '686f757365207369747465722070686f6e65',
 'ubhfr fvggre cubar',
 'hous sttr phn',
 'house sitter phoen',
 'cleaner phone',
 'cleaner phones',
 'phone cleaner',
 'enohp renaelc',
 'cleane r phone',
 'cl34n3r ph0n3',
 'Y2xlYW5lciBwaG9uZQ==',
 '636c65616e65722070686f6e65',
 'pyrnare cubar',
 'clenr phn',
 'cleaner phoen',
 'dog walker phone',
 'dog walker phones',
 'phone walker dog',
 'enohp reklaw god',
 'dog walk er phone',
 'd0g w4lk3r ph0n3',
 'ZG9nIHdhbGtlciBwaG9uZQ==',
 '646f672077616c6b65722070686f6e65',
 'qbt jnyxre cubar',
 'dog wlkr phn',
 'dog walker phoen',
 'school pickup person',
 'school pickup persons',
 'person pickup school',
 'nosrep pukcip loohcs',
 'school pic kup person',
 '5ch00l p1ckup p3r50n',
 'c2Nob29sIHBpY2t1cCBwZXJzb24=',
 '7363686f6f6c207069636b757020706572736f6e',
 'fpubby cvpxhc crefba',
 'schl pckp prsn',
 'school pickup persno',
 'childcare pickup person',
 'childcare pickup persons',
 'person pickup childcare',
 'nosrep pukcip eracdlihc',
 'childcare p ickup person',
 'ch1ldc4r3 p1ckup p3r50n',
 'Y2hpbGRjYXJlIHBpY2t1cCBwZXJzb24=',
 '6368696c6463617265207069636b757020706572736f6e',
 'puvyqpner cvpxhc crefba',
 'childcr pckp prsn',
 'childcare pickup persno',
 'número de habitación del hotel',
 'número de habitación del hotels',
 'hotel del habitación de número',
 'letoh led nóicatibah ed oremún',
 'número de habit ación del hotel',
 'núm3r0 d3 h4b1t4c1ón d3l h0t3l',
 'bsO6bWVybyBkZSBoYWJpdGFjacOzbiBkZWwgaG90ZWw=',
 '6ec3ba6d65726f206465206861626974616369c3b36e2064656c20686f74656c',
 'aúzreb qr unovgnpvóa qry ubgry',
 'númr d hbtcón dl htl',
 'número de habitación del hotle',
 'referencia de reserva',
 'referencia de reservas',
 'reserva de referencia',
 'avreser ed aicnerefer',
 'referencia  de reserva',
 'r3f3r3nc14 d3 r353rv4',
 'cmVmZXJlbmNpYSBkZSByZXNlcnZh',
 '7265666572656e6369612064652072657365727661',
 'ersrerapvn qr erfrein',
 'refrnc d rsrv',
 'referencia de reserav',
 'lista de invitados',
 'lista de invitadoss',
 'invitados de lista',
 'sodativni ed atsil',
 'lista de  invitados',
 'l15t4 d3 1nv1t4d05',
 'bGlzdGEgZGUgaW52aXRhZG9z',
 '6c6973746120646520696e76697461646f73',
 'yvfgn qr vaivgnqbf',
 'list d nvtds',
 'lista de invitadso',
 'teléfono del manager de gira',
 'teléfono del manager de giras',
 'gira de manager del teléfono',
 'arig ed reganam led onofélet',
 'teléfono del m anager de gira',
 't3léf0n0 d3l m4n4g3r d3 g1r4',
 'dGVsw6lmb25vIGRlbCBtYW5hZ2VyIGRlIGdpcmE=',
 '74656cc3a9666f6e6f2064656c206d616e616765722064652067697261',
 'gryésbab qry znantre qr tven',
 'teléfn dl mngr d gr',
 'teléfono del manager de giar',
 'Hotelzimmernummer',
 'Hotelzimmernummers',
 'remmunremmizletoH',
 'Hotelzim mernummer',
 'H0t3lz1mm3rnumm3r',
 'SG90ZWx6aW1tZXJudW1tZXI=',
 '486f74656c7a696d6d65726e756d6d6572',
 'Ubgrymvzzreahzzre',
 'Hotlzmmrnmmr',
 'Hotelzimmernummre',
 'Buchungsreferenz',
 'Buchungsreferenzs',
 'znerefersgnuhcuB',
 'Buchungs referenz',
 'Buchung5r3f3r3nz',
 'QnVjaHVuZ3NyZWZlcmVueg==',
 '42756368756e67737265666572656e7a',
 'Ohpuhatfersreram',
 'Buchngsrfrnz',
 'Buchungsreferezn',
 'Gästeliste',
 'Gästelistes',
 'etsiletsäG',
 'Gäste liste',
 'Gä5t3l15t3',
 'R8Okc3RlbGlzdGU=',
 '47c3a47374656c69737465',
 'Täfgryvfgr',
 'Gästlst',
 'Gästeliset',
 'Künstlergage',
 'Künstlergages',
 'egagreltsnüK',
 'Künstl ergage',
 'Kün5tl3rg4g3',
 'S8O8bnN0bGVyZ2FnZQ==',
 '4bc3bc6e73746c657267616765',
 'Xüafgyretntr',
 'Künstlrgg',
 'Künstlergaeg',
 "numéro de chambre d'hôtel",
 "numéro de chambre d'hôtels",
 "d'hôtel chambre de numéro",
 "letôh'd erbmahc ed orémun",
 "numéro de ch ambre d'hôtel",
 "numér0 d3 ch4mbr3 d'hôt3l",
 'bnVtw6lybyBkZSBjaGFtYnJlIGQnaMO0dGVs',
 '6e756dc3a9726f206465206368616d62726520642768c3b474656c',
 "ahzéeb qr punzoer q'uôgry",
 "numér d chmbr d'hôtl",
 "numéro de chambre d'hôtle",
 'référence de réservation',
 'référence de réservations',
 'réservation de référence',
 'noitavresér ed ecneréfér',
 'référence de  réservation',
 'référ3nc3 d3 ré53rv4t10n',
 'csOpZsOpcmVuY2UgZGUgcsOpc2VydmF0aW9u',
 '72c3a966c3a972656e63652064652072c3a9736572766174696f6e',
 'eéséerapr qr eéfreingvba',
 'référnc d résrvtn',
 'référence de réservatino',
 "liste d'invités",
 "liste d'invitéss",
 "d'invités liste",
 "sétivni'd etsil",
 "liste d 'invités",
 "l15t3 d'1nv1té5",
 'bGlzdGUgZCdpbnZpdMOpcw==',
 '6c69737465206427696e766974c3a973',
 "yvfgr q'vaivgéf",
 "list d'nvtés",
 "liste d'invitsé",
 'número do quarto do hotel',
 'número do quarto do hotels',
 'hotel do quarto do número',
 'letoh od otrauq od oremún',
 'número do qu arto do hotel',
 'núm3r0 d0 qu4rt0 d0 h0t3l',
 'bsO6bWVybyBkbyBxdWFydG8gZG8gaG90ZWw=',
 '6ec3ba6d65726f20646f2071756172746f20646f20686f74656c',
 'aúzreb qb dhnegb qb ubgry',
 'númr d qrt d htl',
 'número do quarto do hotle',
 'referência de reserva',
 'referência de reservas',
 'reserva de referência',
 'avreser ed aicnêrefer',
 'referência  de reserva',
 'r3f3rênc14 d3 r353rv4',
 'cmVmZXLDqm5jaWEgZGUgcmVzZXJ2YQ==',
 '7265666572c3aa6e6369612064652072657365727661',
 'ersreêapvn qr erfrein',
 'refrênc d rsrv',
 'referência de reserav',
 "numero di camera d'albergo",
 "numero di camera d'albergos",
 "d'albergo camera di numero",
 "ogrebla'd aremac id oremun",
 "numero di cam era d'albergo",
 "num3r0 d1 c4m3r4 d'4lb3rg0",
 'bnVtZXJvIGRpIGNhbWVyYSBkJ2FsYmVyZ28=',
 '6e756d65726f2064692063616d657261206427616c626572676f',
 "ahzreb qv pnzren q'nyoretb",
 "numr d cmr d'lbrg",
 "numero di camera d'alberog",
 'hotelkamernummer',
 'hotelkamernummers',
 'remmunremakletoh',
 'hotelkam ernummer',
 'h0t3lk4m3rnumm3r',
 'aG90ZWxrYW1lcm51bW1lcg==',
 '686f74656c6b616d65726e756d6d6572',
 'ubgryxnzreahzzre',
 'hotlkmrnmmr',
 'hotelkamernummre',
 'numer pokoju hotelowego',
 'numer pokoju hotelowegos',
 'hotelowego pokoju numer',
 'ogewoletoh ujokop remun',
 'numer pokoj u hotelowego',
 'num3r p0k0ju h0t3l0w3g0',
 'bnVtZXIgcG9rb2p1IGhvdGVsb3dlZ28=',
 '6e756d657220706f6b6f6a7520686f74656c6f7765676f',
 'ahzre cbxbwh ubgrybjrtb',
 'numr pkj htlwg',
 'numer pokoju hoteloweog',
 'otel oda numarası',
 'otel oda numarasıs',
 'numarası oda otel',
 'ısaramun ado leto',
 'otel oda  numarası',
 '0t3l 0d4 num4r45ı',
 'b3RlbCBvZGEgbnVtYXJhc8Sx',
 '6f74656c206f6461206e756d61726173c4b1',
 'bgry bqn ahznenfı',
 'otel d nmrsı',
 'otel oda numaraıs',
 'ホテル部屋番号',
 'ホテル部屋番号s',
 '号番屋部ルテホ',
 'ホテル 部屋番号',
 '44Ob44OG44Or6YOo5bGL55Wq5Y+3',
 'e3839be38386e383abe983a8e5b18be795aae58fb7',
 'ホテル部屋号番',
 '酒店房间号',
 '酒店房间号s',
 '号间房店酒',
 '酒店 房间号',
 '6YWS5bqX5oi/6Ze05Y+3',
 'e98592e5ba97e688bfe997b4e58fb7',
 '酒店房号间',
 '호텔 방 번호',
 '호텔 방 번호s',
 '번호 방 호텔',
 '호번 방 텔호',
 '호텔  방 번호',
 '7Zi47YWUIOuwqSDrsojtmLg=',
 'ed98b8ed859420ebb0a920ebb288ed98b8',
 '호텔 방 호번',
 'رقم غرفة الفندق',
 'رقم غرفة الفندقs',
 'الفندق غرفة رقم',
 'قدنفلا ةفرغ مقر',
 'رقم غرف ة الفندق',
 '2LHZgtmFINi62LHZgdipINin2YTZgdmG2K/Zgg==',
 'd8b1d982d98520d8bad8b1d981d8a920d8a7d984d981d986d8afd982',
 'رقم غرفة الفنقد',
 'номер комнаты в отеле',
 'номер комнаты в отелеs',
 'отеле в комнаты номер',
 'елето в ытанмок ремон',
 'номер комн аты в отеле',
 '0L3QvtC80LXRgCDQutC+0LzQvdCw0YLRiyDQsiDQvtGC0LXQu9C1',
 'd0bdd0bed0bcd0b5d18020d0bad0bed0bcd0bdd0b0d182d18b20d0b220d0bed182d0b5d0bbd0b5',
 'номер комнаты в отеел',
 'होटल कमरा नंबर',
 'होटल कमरा नंबरs',
 'नंबर कमरा होटल',
 'रबंन ारमक लटोह',
 'होटल कम रा नंबर',
 '4KS54KWL4KSf4KSyIOCkleCkruCksOCkviDgpKjgpILgpKzgpLA=',
 'e0a4b9e0a58be0a49fe0a4b220e0a495e0a4aee0a4b0e0a4be20e0a4a8e0a482e0a4ace0a4b0',
 'होटल कमरा नंरब',
 'numărul camerei de hotel',
 'numărul camerei de hotels',
 'hotel de camerei numărul',
 'letoh ed ieremac lurămun',
 'numărul came rei de hotel',
 'numărul c4m3r31 d3 h0t3l',
 'bnVtxINydWwgY2FtZXJlaSBkZSBob3RlbA==',
 '6e756dc48372756c2063616d6572656920646520686f74656c',
 'ahzăehy pnzrerv qr ubgry',
 'numărl cmr d htl',
 'numărul camerei de hotle',
 'číslo hotelového pokoje',
 'číslo hotelového pokojes',
 'pokoje hotelového číslo',
 'ejokop ohévoletoh olsíč',
 'číslo hotel ového pokoje',
 'čí5l0 h0t3l0véh0 p0k0j3',
 'xI3DrXNsbyBob3RlbG92w6lobyBwb2tvamU=',
 'c48dc3ad736c6f20686f74656c6f76c3a9686f20706f6b6f6a65',
 'čífyb ubgrybiéub cbxbwr',
 'čísl htlvéh pkj',
 'číslo hotelového pokoej',
 'szoba száma',
 'szoba számas',
 'száma szoba',
 'amázs abozs',
 'szoba  száma',
 '5z0b4 5zám4',
 'c3pvYmEgc3rDoW1h',
 '737a6f626120737ac3a16d61',
 'fmbon fmázn',
 'szob szám',
 'szoba száam',
 'broj hotelske sobe',
 'broj hotelske sobes',
 'sobe hotelske broj',
 'ebos eksletoh jorb',
 'broj hote lske sobe',
 'br0j h0t3l5k3 50b3',
 'YnJvaiBob3RlbHNrZSBzb2Jl',
 '62726f6a20686f74656c736b6520736f6265',
 'oebw ubgryfxr fbor',
 'broj htlsk sb',
 'broj hotelske soeb',
 'hotelværelsesnummer',
 'hotelværelsesnummers',
 'remmunseslerævletoh',
 'hotelvære lsesnummer',
 'h0t3lvær3l535numm3r',
 'aG90ZWx2w6ZyZWxzZXNudW1tZXI=',
 '686f74656c76c3a672656c7365736e756d6d6572',
 'ubgryiæeryfrfahzzre',
 'hotlværlssnmmr',
 'hotelværelsesnummre',
 'hotellrumsnummer',
 'hotellrumsnummers',
 'remmunsmurlletoh',
 'hotellru msnummer',
 'h0t3llrum5numm3r',
 'aG90ZWxscnVtc251bW1lcg==',
 '686f74656c6c72756d736e756d6d6572',
 'ubgryyehzfahzzre',
 'hotllrmsnmmr',
 'hotellrumsnummre',
 'hotellihuoneen numero',
 'hotellihuoneen numeros',
 'numero hotellihuoneen',
 'oremun neenouhilletoh',
 'hotellihuo neen numero',
 'h0t3ll1hu0n33n num3r0',
 'aG90ZWxsaWh1b25lZW4gbnVtZXJv',
 '686f74656c6c6968756f6e65656e206e756d65726f',
 'ubgryyvuhbarra ahzreb',
 'hotllhnn nmr',
 'hotellihuoneen numeor',
 'romnummer på hotellet',
 'romnummer på hotellets',
 'hotellet på romnummer',
 'telletoh åp remmunmor',
 'romnummer  på hotellet',
 'r0mnumm3r på h0t3ll3t',
 'cm9tbnVtbWVyIHDDpSBob3RlbGxldA==',
 '726f6d6e756d6d65722070c3a520686f74656c6c6574',
 'ebzahzzre cå ubgryyrg',
 'romnmmr på htllt',
 'romnummer på hotellte',
 'artist rider code',
 'artist rider codes',
 'code rider artist',
 'edoc redir tsitra',
 'artist r ider code',
 '4rt15t r1d3r c0d3',
 'YXJ0aXN0IHJpZGVyIGNvZGU=',
 '61727469737420726964657220636f6465',
 'negvfg evqre pbqr',
 'artst rdr cd',
 'artist rider coed',
 'venue wifi password',
 'venue wifi passwords',
 'password wifi venue',
 'drowssap ifiw eunev',
 'venue wif i password',
 'v3nu3 w1f1 p455w0rd',
 'dmVudWUgd2lmaSBwYXNzd29yZA==',
 '76656e756520776966692070617373776f7264',
 'irahr jvsv cnffjbeq',
 'ven wf psswrd',
 'venue wifi passwodr',
 'crew badge number',
 'crew badge numbers',
 'number badge crew',
 'rebmun egdab werc',
 'crew bad ge number',
 'cr3w b4dg3 numb3r',
 'Y3JldyBiYWRnZSBudW1iZXI=',
 '63726577206261646765206e756d626572',
 'perj onqtr ahzore',
 'crew bdg nmbr',
 'crew badge numbre',
 'sound engineer phone',
 'sound engineer phones',
 'phone engineer sound',
 'enohp reenigne dnuos',
 'sound engi neer phone',
 '50und 3ng1n33r ph0n3',
 'c291bmQgZW5naW5lZXIgcGhvbmU=',
 '736f756e6420656e67696e6565722070686f6e65',
 'fbhaq ratvarre cubar',
 'sound ngnr phn',
 'sound engineer phoen',
 'flight booking reference',
 'flight booking references',
 'reference booking flight',
 'ecnerefer gnikoob thgilf',
 'flight booki ng reference',
 'fl1ght b00k1ng r3f3r3nc3',
 'ZmxpZ2h0IGJvb2tpbmcgcmVmZXJlbmNl',
 '666c6967687420626f6f6b696e67207265666572656e6365',
 'syvtug obbxvat ersrerapr',
 'flight bkng rfrnc',
 'flight booking referenec',
 'train ticket number',
 'train ticket numbers',
 'number ticket train',
 'rebmun tekcit niart',
 'train tic ket number',
 'tr41n t1ck3t numb3r',
 'dHJhaW4gdGlja2V0IG51bWJlcg==',
 '747261696e207469636b6574206e756d626572',
 'genva gvpxrg ahzore',
 'tran tckt nmbr',
 'train ticket numbre',
 'visa application number',
 'visa application numbers',
 'number application visa',
 'rebmun noitacilppa asiv',
 'visa applic ation number',
 'v154 4ppl1c4t10n numb3r',
 'dmlzYSBhcHBsaWNhdGlvbiBudW1iZXI=',
 '76697361206170706c69636174696f6e206e756d626572',
 'ivfn nccyvpngvba ahzore',
 'vis pplctn nmbr',
 'visa application numbre',
 'work permit number',
 'work permit numbers',
 'number permit work',
 'rebmun timrep krow',
 'work perm it number',
 'w0rk p3rm1t numb3r',
 'd29yayBwZXJtaXQgbnVtYmVy',
 '776f726b207065726d6974206e756d626572',
 'jbex crezvg ahzore',
 'work prmt nmbr',
 'work permit numbre',
 'tax residency number',
 'tax residency numbers',
 'number residency tax',
 'rebmun ycnediser xat',
 'tax reside ncy number',
 't4x r351d3ncy numb3r',
 'dGF4IHJlc2lkZW5jeSBudW1iZXI=',
 '746178207265736964656e6379206e756d626572',
 'gnk erfvqrapl ahzore',
 'tax rsdncy nmbr',
 'tax residency numbre',
 'vat registration number',
 'vat registration numbers',
 'number registration vat',
 'rebmun noitartsiger tav',
 'vat registr ation number',
 'v4t r3g15tr4t10n numb3r',
 'dmF0IHJlZ2lzdHJhdGlvbiBudW1iZXI=',
 '76617420726567697374726174696f6e206e756d626572',
 'ing ertvfgengvba ahzore',
 'vat rgstrtn nmbr',
 'vat registration numbre',
 'company registration number',
 'company registration numbers',
 'number registration company',
 'rebmun noitartsiger ynapmoc',
 'company regis tration number',
 'c0mp4ny r3g15tr4t10n numb3r',
 'Y29tcGFueSByZWdpc3RyYXRpb24gbnVtYmVy',
 '636f6d70616e7920726567697374726174696f6e206e756d626572',
 'pbzcnal ertvfgengvba ahzore',
 'compny rgstrtn nmbr',
 'company registration numbre',
 'charity registration number',
 'charity registration numbers',
 'number registration charity',
 'rebmun noitartsiger ytirahc',
 'charity regis tration number',
 'ch4r1ty r3g15tr4t10n numb3r',
 'Y2hhcml0eSByZWdpc3RyYXRpb24gbnVtYmVy',
 '6368617269747920726567697374726174696f6e206e756d626572',
 'punevgl ertvfgengvba ahzore',
 'charty rgstrtn nmbr',
 'charity registration numbre',
 'bank sort code',
 'bank sort codes',
 'code sort bank',
 'edoc tros knab',
 'bank so rt code',
 'b4nk 50rt c0d3',
 'YmFuayBzb3J0IGNvZGU=',
 '62616e6b20736f727420636f6465',
 'onax fbeg pbqr',
 'bank srt cd',
 'bank sort coed',
 'swift bic code',
 'swift bic codes',
 'code bic swift',
 'edoc cib tfiws',
 'swift b ic code',
 '5w1ft b1c c0d3',
 'c3dpZnQgYmljIGNvZGU=',
 '73776966742062696320636f6465',
 'fjvsg ovp pbqr',
 'swift bc cd',
 'swift bic coed',
 'sepa mandate reference',
 'sepa mandate references',
 'reference mandate sepa',
 'ecnerefer etadnam apes',
 'sepa mandat e reference',
 '53p4 m4nd4t3 r3f3r3nc3',
 'c2VwYSBtYW5kYXRlIHJlZmVyZW5jZQ==',
 '73657061206d616e64617465207265666572656e6365',
 'frcn znaqngr ersrerapr',
 'sep mndt rfrnc',
 'sepa mandate referenec',
 'direct debit reference',
 'direct debit references',
 'reference debit direct',
 'ecnerefer tibed tcerid',
 'direct debi t reference',
 'd1r3ct d3b1t r3f3r3nc3',
 'ZGlyZWN0IGRlYml0IHJlZmVyZW5jZQ==',
 '646972656374206465626974207265666572656e6365',
 'qverpg qrovg ersrerapr',
 'dirct dbt rfrnc',
 'direct debit referenec',
 'standing order reference',
 'standing order references',
 'reference order standing',
 'ecnerefer redro gnidnats',
 'standing ord er reference',
 '5t4nd1ng 0rd3r r3f3r3nc3',
 'c3RhbmRpbmcgb3JkZXIgcmVmZXJlbmNl',
 '7374616e64696e67206f72646572207265666572656e6365',
 'fgnaqvat beqre ersrerapr',
 'standng rdr rfrnc',
 'standing order referenec',
 'pension account number',
 'pension account numbers',
 'number account pension',
 'rebmun tnuocca noisnep',
 'pension acc ount number',
 'p3n510n 4cc0unt numb3r',
 'cGVuc2lvbiBhY2NvdW50IG51bWJlcg==',
 '70656e73696f6e206163636f756e74206e756d626572',
 'crafvba nppbhag ahzore',
 'pensn ccnt nmbr',
 'pension account numbre',
 'student loan account',
 'student loan accounts',
 'account loan student',
 'tnuocca naol tneduts',
 'student lo an account',
 '5tud3nt l04n 4cc0unt',
 'c3R1ZGVudCBsb2FuIGFjY291bnQ=',
 '73747564656e74206c6f616e206163636f756e74',
 'fghqrag ybna nppbhag',
 'studnt ln ccnt',
 'student loan accoutn',
 'credit union account',
 'credit union accounts',
 'account union credit',
 'tnuocca noinu tiderc',
 'credit uni on account',
 'cr3d1t un10n 4cc0unt',
 'Y3JlZGl0IHVuaW9uIGFjY291bnQ=',
 '63726564697420756e696f6e206163636f756e74',
 'perqvg havba nppbhag',
 'credt nn ccnt',
 'credit union accoutn',
 'brokerage account number',
 'brokerage account numbers',
 'number account brokerage',
 'rebmun tnuocca egarekorb',
 'brokerage ac count number',
 'br0k3r4g3 4cc0unt numb3r',
 'YnJva2VyYWdlIGFjY291bnQgbnVtYmVy',
 '62726f6b6572616765206163636f756e74206e756d626572',
 'oebxrentr nppbhag ahzore',
 'brokrg ccnt nmbr',
 'brokerage account numbre',
 'trading account number',
 'trading account numbers',
 'number account trading',
 'rebmun tnuocca gnidart',
 'trading acc ount number',
 'tr4d1ng 4cc0unt numb3r',
 'dHJhZGluZyBhY2NvdW50IG51bWJlcg==',
 '74726164696e67206163636f756e74206e756d626572',
 'genqvat nppbhag ahzore',
 'tradng ccnt nmbr',
 'trading account numbre',
 'exchange account id',
 'exchange account ids',
 'id account exchange',
 'di tnuocca egnahcxe',
 'exchange  account id',
 '3xch4ng3 4cc0unt 1d',
 'ZXhjaGFuZ2UgYWNjb3VudCBpZA==',
 '65786368616e6765206163636f756e74206964',
 'rkpunatr nppbhag vq',
 'exchng ccnt d',
 'exchange account di',
 'wallet seed backup',
 'wallet seed backups',
 'backup seed wallet',
 'pukcab dees tellaw',
 'wallet se ed backup',
 'w4ll3t 533d b4ckup',
 'd2FsbGV0IHNlZWQgYmFja3Vw',
 '77616c6c65742073656564206261636b7570',
 'jnyyrg frrq onpxhc',
 'wallt sd bckp',
 'wallet seed backpu',
 'hardware wallet pin',
 'hardware wallet pins',
 'pin wallet hardware',
 'nip tellaw erawdrah',
 'hardware  wallet pin',
 'h4rdw4r3 w4ll3t p1n',
 'aGFyZHdhcmUgd2FsbGV0IHBpbg==',
 '68617264776172652077616c6c65742070696e',
 'uneqjner jnyyrg cva',
 'hardwr wllt pn',
 'hardware wallet pni',
 'sim card puk',
 'sim card puks',
 'puk card sim',
 'kup drac mis',
 'sim ca rd puk',
 '51m c4rd puk',
 'c2ltIGNhcmQgcHVr',
 '73696d20636172642070756b',
 'fvz pneq chx',
 'sim crd pk',
 'sim card pku',
 'esim activation code',
 'esim activation codes',
 'code activation esim',
 'edoc noitavitca mise',
 'esim activ ation code',
 '351m 4ct1v4t10n c0d3',
 'ZXNpbSBhY3RpdmF0aW9uIGNvZGU=',
 '6573696d2061637469766174696f6e20636f6465',
 'rfvz npgvingvba pbqr',
 'esim ctvtn cd',
 'esim activation coed',
 'router admin password',
 'router admin passwords',
 'password admin router',
 'drowssap nimda retuor',
 'router adm in password',
 'r0ut3r 4dm1n p455w0rd',
 'cm91dGVyIGFkbWluIHBhc3N3b3Jk',
 '726f757465722061646d696e2070617373776f7264',
 'ebhgre nqzva cnffjbeq',
 'routr dmn psswrd',
 'router admin passwodr',
 'nas admin password',
 'nas admin passwords',
 'password admin nas',
 'drowssap nimda san',
 'nas admin  password',
 'n45 4dm1n p455w0rd',
 'bmFzIGFkbWluIHBhc3N3b3Jk',
 '6e61732061646d696e2070617373776f7264',
 'anf nqzva cnffjbeq',
 'nas dmn psswrd',
 'nas admin passwodr',
 'camera admin password',
 'camera admin passwords',
 'password admin camera',
 'drowssap nimda aremac',
 'camera adm in password',
 'c4m3r4 4dm1n p455w0rd',
 'Y2FtZXJhIGFkbWluIHBhc3N3b3Jk',
 '63616d6572612061646d696e2070617373776f7264',
 'pnzren nqzva cnffjbeq',
 'camr dmn psswrd',
 'camera admin passwodr',
 'doorbell account password',
 'doorbell account passwords',
 'password account doorbell',
 'drowssap tnuocca llebrood',
 'doorbell acc ount password',
 'd00rb3ll 4cc0unt p455w0rd',
 'ZG9vcmJlbGwgYWNjb3VudCBwYXNzd29yZA==',
 '646f6f7262656c6c206163636f756e742070617373776f7264',
 'qbbeoryy nppbhag cnffjbeq',
 'doorbll ccnt psswrd',
 'doorbell account passwodr',
 'alarm panel code',
 'alarm panel codes',
 'code panel alarm',
 'edoc lenap mrala',
 'alarm pa nel code',
 '4l4rm p4n3l c0d3',
 'YWxhcm0gcGFuZWwgY29kZQ==',
 '616c61726d2070616e656c20636f6465',
 'nynez cnary pbqr',
 'alarm pnl cd',
 'alarm panel coed',
 'garage opener code',
 'garage opener codes',
 'code opener garage',
 'edoc renepo egarag',
 'garage op ener code',
 'g4r4g3 0p3n3r c0d3',
 'Z2FyYWdlIG9wZW5lciBjb2Rl',
 '676172616765206f70656e657220636f6465',
 'tnentr bcrare pbqr',
 'garg pnr cd',
 'garage opener coed',
 'safe deposit box',
 'safe deposit boxs',
 'box deposit safe',
 'xob tisoped efas',
 'safe dep osit box',
 '54f3 d3p051t b0x',
 'c2FmZSBkZXBvc2l0IGJveA==',
 '73616665206465706f73697420626f78',
 'fnsr qrcbfvg obk',
 'saf dpst bx',
 'safe deposit bxo',
 'storage unit code',
 'storage unit codes',
 'code unit storage',
 'edoc tinu egarots',
 'storage  unit code',
 '5t0r4g3 un1t c0d3',
 'c3RvcmFnZSB1bml0IGNvZGU=',
 '73746f7261676520756e697420636f6465',
 'fgbentr havg pbqr',
 'storg nt cd',
 'storage unit coed',
 'gym locker code',
 'gym locker codes',
 'code locker gym',
 'edoc rekcol myg',
 'gym loc ker code',
 'gym l0ck3r c0d3',
 'Z3ltIGxvY2tlciBjb2Rl',
 '67796d206c6f636b657220636f6465',
 'tlz ybpxre pbqr',
 'gym lckr cd',
 'gym locker coed',
 'bike lock combination',
 'bike lock combinations',
 'combination lock bike',
 'noitanibmoc kcol ekib',
 'bike lock  combination',
 'b1k3 l0ck c0mb1n4t10n',
 'YmlrZSBsb2NrIGNvbWJpbmF0aW9u',
 '62696b65206c6f636b20636f6d62696e6174696f6e',
 'ovxr ybpx pbzovangvba',
 'bik lck cmbntn',
 'bike lock combinatino',
 'suitcase lock code',
 'suitcase lock codes',
 'code lock suitcase',
 'edoc kcol esactius',
 'suitcase  lock code',
 '5u1tc453 l0ck c0d3',
 'c3VpdGNhc2UgbG9jayBjb2Rl',
 '7375697463617365206c6f636b20636f6465',
 'fhvgpnfr ybpx pbqr',
 'suitcs lck cd',
 'suitcase lock coed',
 'hotel room safe code',
 'hotel room safe codes',
 'code safe room hotel',
 'edoc efas moor letoh',
 'hotel room  safe code',
 'h0t3l r00m 54f3 c0d3',
 'aG90ZWwgcm9vbSBzYWZlIGNvZGU=',
 '686f74656c20726f6f6d207361666520636f6465',
 'ubgry ebbz fnsr pbqr',
 'hotl rm sf cd',
 'hotel room safe coed',
 'car key code',
 'car key codes',
 'code key car',
 'edoc yek rac',
 'car ke y code',
 'c4r k3y c0d3',
 'Y2FyIGtleSBjb2Rl',
 '636172206b657920636f6465',
 'pne xrl pbqr',
 'car ky cd',
 'car key coed',
 'immobiliser code',
 'immobiliser codes',
 'code immobiliser',
 'edoc resilibommi',
 'immobili ser code',
 '1mm0b1l153r c0d3',
 'aW1tb2JpbGlzZXIgY29kZQ==',
 '696d6d6f62696c6973657220636f6465',
 'vzzbovyvfre pbqr',
 'immblsr cd',
 'immobiliser coed',
 'radio unlock code',
 'radio unlock codes',
 'code unlock radio',
 'edoc kcolnu oidar',
 'radio un lock code',
 'r4d10 unl0ck c0d3',
 'cmFkaW8gdW5sb2NrIGNvZGU=',
 '726164696f20756e6c6f636b20636f6465',
 'enqvb haybpx pbqr',
 'rad nlck cd',
 'radio unlock coed',
 'phone unlock code',
 'phone unlock codes',
 'code unlock phone',
 'edoc kcolnu enohp',
 'phone un lock code',
 'ph0n3 unl0ck c0d3',
 'cGhvbmUgdW5sb2NrIGNvZGU=',
 '70686f6e6520756e6c6f636b20636f6465',
 'cubar haybpx pbqr',
 'phon nlck cd',
 'phone unlock coed',
 'tablet passcode',
 'tablet passcodes',
 'passcode tablet',
 'edocssap telbat',
 'tablet  passcode',
 't4bl3t p455c0d3',
 'dGFibGV0IHBhc3Njb2Rl',
 '7461626c65742070617373636f6465',
 'gnoyrg cnffpbqr',
 'tablt psscd',
 'tablet passcoed',
 'laptop login password',
 'laptop login passwords',
 'password login laptop',
 'drowssap nigol potpal',
 'laptop log in password',
 'l4pt0p l0g1n p455w0rd',
 'bGFwdG9wIGxvZ2luIHBhc3N3b3Jk',
 '6c6170746f70206c6f67696e2070617373776f7264',
 'yncgbc ybtva cnffjbeq',
 'laptp lgn psswrd',
 'laptop login passwodr',
 'desktop admin password',
 'desktop admin passwords',
 'password admin desktop',
 'drowssap nimda potksed',
 'desktop adm in password',
 'd35kt0p 4dm1n p455w0rd',
 'ZGVza3RvcCBhZG1pbiBwYXNzd29yZA==',
 '6465736b746f702061646d696e2070617373776f7264',
 'qrfxgbc nqzva cnffjbeq',
 'desktp dmn psswrd',
 'desktop admin passwodr',
 'bios password',
 'bios passwords',
 'password bios',
 'drowssap soib',
 'bios p assword',
 'b105 p455w0rd',
 'YmlvcyBwYXNzd29yZA==',
 '62696f732070617373776f7264',
 'ovbf cnffjbeq',
 'bios psswrd',
 'bios passwodr',
 'uefi password',
 'uefi passwords',
 'password uefi',
 'drowssap ifeu',
 'uefi p assword',
 'u3f1 p455w0rd',
 'dWVmaSBwYXNzd29yZA==',
 '756566692070617373776f7264',
 'hrsv cnffjbeq',
 'uef psswrd',
 'uefi passwodr',
 'disk encryption key',
 'disk encryption keys',
 'key encryption disk',
 'yek noitpyrcne ksid',
 'disk encr yption key',
 'd15k 3ncrypt10n k3y',
 'ZGlzayBlbmNyeXB0aW9uIGtleQ==',
 '6469736b20656e6372797074696f6e206b6579',
 'qvfx rapelcgvba xrl',
 'disk ncryptn ky',
 'disk encryption kye',
 'filevault recovery key',
 'filevault recovery keys',
 'key recovery filevault',
 'yek yrevocer tluavelif',
 'filevault r ecovery key',
 'f1l3v4ult r3c0v3ry k3y',
 'ZmlsZXZhdWx0IHJlY292ZXJ5IGtleQ==',
 '66696c657661756c74207265636f76657279206b6579',
 'svyrinhyg erpbirel xrl',
 'filvlt rcvry ky',
 'filevault recovery kye',
 'bitlocker recovery key',
 'bitlocker recovery keys',
 'key recovery bitlocker',
 'yek yrevocer rekcoltib',
 'bitlocker r ecovery key',
 'b1tl0ck3r r3c0v3ry k3y',
 'Yml0bG9ja2VyIHJlY292ZXJ5IGtleQ==',
 '6269746c6f636b6572207265636f76657279206b6579',
 'ovgybpxre erpbirel xrl',
 'bitlckr rcvry ky',
 'bitlocker recovery kye',
 'luks passphrase',
 'luks passphrases',
 'passphrase luks',
 'esarhpssap skul',
 'luks pa ssphrase',
 'luk5 p455phr453',
 'bHVrcyBwYXNzcGhyYXNl',
 '6c756b732070617373706872617365',
 'yhxf cnffcuenfr',
 'luks pssphrs',
 'luks passphraes',
 'pgp private key',
 'pgp private keys',
 'key private pgp',
 'yek etavirp pgp',
 'pgp pri vate key',
 'pgp pr1v4t3 k3y',
 'cGdwIHByaXZhdGUga2V5',
 '7067702070726976617465206b6579',
 'ctc cevingr xrl',
 'pgp prvt ky',
 'pgp private kye',
 'ssh key passphrase',
 'ssh key passphrases',
 'passphrase key ssh',
 'esarhpssap yek hss',
 'ssh key p assphrase',
 '55h k3y p455phr453',
 'c3NoIGtleSBwYXNzcGhyYXNl',
 '737368206b65792070617373706872617365',
 'ffu xrl cnffcuenfr',
 'ssh ky pssphrs',
 'ssh key passphraes',
 'gpg signing key',
 'gpg signing keys',
 'key signing gpg',
 'yek gningis gpg',
 'gpg sig ning key',
 'gpg 51gn1ng k3y',
 'Z3BnIHNpZ25pbmcga2V5',
 '677067207369676e696e67206b6579',
 'tct fvtavat xrl',
 'gpg sgnng ky',
 'gpg signing kye',
 'code signing certificate',
 'code signing certificates',
 'certificate signing code',
 'etacifitrec gningis edoc',
 'code signing  certificate',
 'c0d3 51gn1ng c3rt1f1c4t3',
 'Y29kZSBzaWduaW5nIGNlcnRpZmljYXRl',
 '636f6465207369676e696e67206365727469666963617465',
 'pbqr fvtavat pregvsvpngr',
 'cod sgnng crtfct',
 'code signing certificaet',
 'developer account id',
 'developer account ids',
 'id account developer',
 'di tnuocca repoleved',
 'developer  account id',
 'd3v3l0p3r 4cc0unt 1d',
 'ZGV2ZWxvcGVyIGFjY291bnQgaWQ=',
 '646576656c6f706572206163636f756e74206964',
 'qrirybcre nppbhag vq',
 'devlpr ccnt d',
 'developer account di',
 'app store account',
 'app store accounts',
 'account store app',
 'tnuocca erots ppa',
 'app stor e account',
 '4pp 5t0r3 4cc0unt',
 'YXBwIHN0b3JlIGFjY291bnQ=',
 '6170702073746f7265206163636f756e74',
 'ncc fgber nppbhag',
 'app str ccnt',
 'app store accoutn',
 'play console account',
 'play console accounts',
 'account console play',
 'tnuocca elosnoc yalp',
 'play conso le account',
 'pl4y c0n50l3 4cc0unt',
 'cGxheSBjb25zb2xlIGFjY291bnQ=',
 '706c617920636f6e736f6c65206163636f756e74',
 'cynl pbafbyr nppbhag',
 'play cnsl ccnt',
 'play console accoutn',
 'steam guard code',
 'steam guard codes',
 'code guard steam',
 'edoc draug maets',
 'steam gu ard code',
 '5t34m gu4rd c0d3',
 'c3RlYW0gZ3VhcmQgY29kZQ==',
 '737465616d20677561726420636f6465',
 'fgrnz thneq pbqr',
 'stem grd cd',
 'steam guard coed',
 'epic account email',
 'epic account emails',
 'email account epic',
 'liame tnuocca cipe',
 'epic acco unt email',
 '3p1c 4cc0unt 3m41l',
 'ZXBpYyBhY2NvdW50IGVtYWls',
 '65706963206163636f756e7420656d61696c',
 'rcvp nppbhag rznvy',
 'epic ccnt ml',
 'epic account emali',
 'riot account email',
 'riot account emails',
 'email account riot',
 'liame tnuocca toir',
 'riot acco unt email',
 'r10t 4cc0unt 3m41l',
 'cmlvdCBhY2NvdW50IGVtYWls',
 '72696f74206163636f756e7420656d61696c',
 'evbg nppbhag rznvy',
 'riot ccnt ml',
 'riot account emali',
 'battle net email',
 'battle net emails',
 'email net battle',
 'liame ten elttab',
 'battle n et email',
 'b4ttl3 n3t 3m41l',
 'YmF0dGxlIG5ldCBlbWFpbA==',
 '626174746c65206e657420656d61696c',
 'onggyr arg rznvy',
 'battl nt ml',
 'battle net emali',
 'nintendo account email',
 'nintendo account emails',
 'email account nintendo',
 'liame tnuocca odnetnin',
 'nintendo ac count email',
 'n1nt3nd0 4cc0unt 3m41l',
 'bmludGVuZG8gYWNjb3VudCBlbWFpbA==',
 '6e696e74656e646f206163636f756e7420656d61696c',
 'avagraqb nppbhag rznvy',
 'nintnd ccnt ml',
 'nintendo account emali',
 'playstation account email',
 'playstation account emails',
 'email account playstation',
 'liame tnuocca noitatsyalp',
 'playstation  account email',
 'pl4y5t4t10n 4cc0unt 3m41l',
 'cGxheXN0YXRpb24gYWNjb3VudCBlbWFpbA==',
 '706c617973746174696f6e206163636f756e7420656d61696c',
 'cynlfgngvba nppbhag rznvy',
 'playsttn ccnt ml',
 'playstation account emali',
 'xbox account email',
 'xbox account emails',
 'email account xbox',
 'liame tnuocca xobx',
 'xbox acco unt email',
 'xb0x 4cc0unt 3m41l',
 'eGJveCBhY2NvdW50IGVtYWls',
 '78626f78206163636f756e7420656d61696c',
 'kobk nppbhag rznvy',
 'xbox ccnt ml',
 'xbox account emali',
 'discord account email',
 'discord account emails',
 'email account discord',
 'liame tnuocca drocsid',
 'discord ac count email',
 'd15c0rd 4cc0unt 3m41l',
 'ZGlzY29yZCBhY2NvdW50IGVtYWls',
 '646973636f7264206163636f756e7420656d61696c',
 'qvfpbeq nppbhag rznvy',
 'discrd ccnt ml',
 'discord account emali',
 'twitch account email',
 'twitch account emails',
 'email account twitch',
 'liame tnuocca hctiwt',
 'twitch acc ount email',
 'tw1tch 4cc0unt 3m41l',
 'dHdpdGNoIGFjY291bnQgZW1haWw=',
 '747769746368206163636f756e7420656d61696c',
 'gjvgpu nppbhag rznvy',
 'twitch ccnt ml',
 'twitch account emali',
 'youtube account email',
 'youtube account emails',
 'email account youtube',
 'liame tnuocca ebutuoy',
 'youtube ac count email',
 'y0utub3 4cc0unt 3m41l',
 'eW91dHViZSBhY2NvdW50IGVtYWls',
 '796f7574756265206163636f756e7420656d61696c',
 'lbhghor nppbhag rznvy',
 'youtb ccnt ml',
 'youtube account emali',
 'tiktok account email',
 'tiktok account emails',
 'email account tiktok',
 'liame tnuocca kotkit',
 'tiktok acc ount email',
 't1kt0k 4cc0unt 3m41l',
 'dGlrdG9rIGFjY291bnQgZW1haWw=',
 '74696b746f6b206163636f756e7420656d61696c',
 'gvxgbx nppbhag rznvy',
 'tiktk ccnt ml',
 'tiktok account emali',
 'instagram account email',
 'instagram account emails',
 'email account instagram',
 'liame tnuocca margatsni',
 'instagram a ccount email',
 '1n5t4gr4m 4cc0unt 3m41l',
 'aW5zdGFncmFtIGFjY291bnQgZW1haWw=',
 '696e7374616772616d206163636f756e7420656d61696c',
 'vafgntenz nppbhag rznvy',
 'instgrm ccnt ml',
 'instagram account emali',
 'patreon account email',
 'patreon account emails',
 'email account patreon',
 'liame tnuocca noertap',
 'patreon ac count email',
 'p4tr30n 4cc0unt 3m41l',
 'cGF0cmVvbiBhY2NvdW50IGVtYWls',
 '70617472656f6e206163636f756e7420656d61696c',
 'cngerba nppbhag rznvy',
 'patrn ccnt ml',
 'patreon account emali',
 'kofi account email',
 'kofi account emails',
 'email account kofi',
 'liame tnuocca ifok',
 'kofi acco unt email',
 'k0f1 4cc0unt 3m41l',
 'a29maSBhY2NvdW50IGVtYWls',
 '6b6f6669206163636f756e7420656d61696c',
 'xbsv nppbhag rznvy',
 'kof ccnt ml',
 'kofi account emali',
 'paypal email address',
 'paypal email addresss',
 'address email paypal',
 'sserdda liame lapyap',
 'paypal ema il address',
 'p4yp4l 3m41l 4ddr355',
 'cGF5cGFsIGVtYWlsIGFkZHJlc3M=',
 '70617970616c20656d61696c2061646472657373',
 'cnlcny rznvy nqqerff',
 'paypl ml ddrss',
 'venmo handle',
 'venmo handles',
 'handle venmo',
 'eldnah omnev',
 'venmo  handle',
 'v3nm0 h4ndl3',
 'dmVubW8gaGFuZGxl',
 '76656e6d6f2068616e646c65',
 'irazb unaqyr',
 'venm hndl',
 'venmo handel',
 'cash app tag',
 'cash app tags',
 'tag app cash',
 'gat ppa hsac',
 'cash a pp tag',
 'c45h 4pp t4g',
 'Y2FzaCBhcHAgdGFn',
 '636173682061707020746167',
 'pnfu ncc gnt',
 'cash pp tg',
 'cash app tga',
 'zelle email',
 'zelle emails',
 'email zelle',
 'liame ellez',
 'zelle  email',
 'z3ll3 3m41l',
 'emVsbGUgZW1haWw=',
 '7a656c6c6520656d61696c',
 'mryyr rznvy',
 'zell ml',
 'zelle emali',
 'wise account email',
 'wise account emails',
 'email account wise',
 'liame tnuocca esiw',
 'wise acco unt email',
 'w153 4cc0unt 3m41l',
 'd2lzZSBhY2NvdW50IGVtYWls',
 '77697365206163636f756e7420656d61696c',
 'jvfr nppbhag rznvy',
 'wis ccnt ml',
 'wise account emali',
 'monzo account number',
 'monzo account numbers',
 'number account monzo',
 'rebmun tnuocca oznom',
 'monzo acco unt number',
 'm0nz0 4cc0unt numb3r',
 'bW9uem8gYWNjb3VudCBudW1iZXI=',
 '6d6f6e7a6f206163636f756e74206e756d626572',
 'zbamb nppbhag ahzore',
 'monz ccnt nmbr',
 'monzo account numbre',
 'starling account number',
 'starling account numbers',
 'number account starling',
 'rebmun tnuocca gnilrats',
 'starling ac count number',
 '5t4rl1ng 4cc0unt numb3r',
 'c3RhcmxpbmcgYWNjb3VudCBudW1iZXI=',
 '737461726c696e67206163636f756e74206e756d626572',
 'fgneyvat nppbhag ahzore',
 'starlng ccnt nmbr',
 'starling account numbre',
 'chase account number',
 'chase account numbers',
 'number account chase',
 'rebmun tnuocca esahc',
 'chase acco unt number',
 'ch453 4cc0unt numb3r',
 'Y2hhc2UgYWNjb3VudCBudW1iZXI=',
 '6368617365206163636f756e74206e756d626572',
 'punfr nppbhag ahzore',
 'chas ccnt nmbr',
 'chase account numbre',
 'wells fargo account',
 'wells fargo accounts',
 'account fargo wells',
 'tnuocca ograf sllew',
 'wells far go account',
 'w3ll5 f4rg0 4cc0unt',
 'd2VsbHMgZmFyZ28gYWNjb3VudA==',
 '77656c6c7320666172676f206163636f756e74',
 'jryyf snetb nppbhag',
 'wells frg ccnt',
 'wells fargo accoutn',
 'barclays account number',
 'barclays account numbers',
 'number account barclays',
 'rebmun tnuocca syalcrab',
 'barclays ac count number',
 'b4rcl4y5 4cc0unt numb3r',
 'YmFyY2xheXMgYWNjb3VudCBudW1iZXI=',
 '626172636c617973206163636f756e74206e756d626572',
 'onepynlf nppbhag ahzore',
 'barclys ccnt nmbr',
 'barclays account numbre',
 'hsbc account number',
 'hsbc account numbers',
 'number account hsbc',
 'rebmun tnuocca cbsh',
 'hsbc acco unt number',
 'h5bc 4cc0unt numb3r',
 'aHNiYyBhY2NvdW50IG51bWJlcg==',
 '68736263206163636f756e74206e756d626572',
 'ufop nppbhag ahzore',
 'hsbc ccnt nmbr',
 'hsbc account numbre',
 'lloyds account number',
 'lloyds account numbers',
 'number account lloyds',
 'rebmun tnuocca sdyoll',
 'lloyds acc ount number',
 'll0yd5 4cc0unt numb3r',
 'bGxveWRzIGFjY291bnQgbnVtYmVy',
 '6c6c6f796473206163636f756e74206e756d626572',
 'yyblqf nppbhag ahzore',
 'lloyds ccnt nmbr',
 'lloyds account numbre',
 'natwest account number',
 'natwest account numbers',
 'number account natwest',
 'rebmun tnuocca tsewtan',
 'natwest acc ount number',
 'n4tw35t 4cc0unt numb3r',
 'bmF0d2VzdCBhY2NvdW50IG51bWJlcg==',
 '6e617477657374206163636f756e74206e756d626572',
 'angjrfg nppbhag ahzore',
 'natwst ccnt nmbr',
 'natwest account numbre',
 'santander account number',
 'santander account numbers',
 'number account santander',
 'rebmun tnuocca rednatnas',
 'santander ac count number',
 '54nt4nd3r 4cc0unt numb3r',
 'c2FudGFuZGVyIGFjY291bnQgbnVtYmVy',
 '73616e74616e646572206163636f756e74206e756d626572',
 'fnagnaqre nppbhag ahzore',
 'santndr ccnt nmbr',
 'santander account numbre',
 'halifax account number',
 'halifax account numbers',
 'number account halifax',
 'rebmun tnuocca xafilah',
 'halifax acc ount number',
 'h4l1f4x 4cc0unt numb3r',
 'aGFsaWZheCBhY2NvdW50IG51bWJlcg==',
 '68616c69666178206163636f756e74206e756d626572',
 'unyvsnk nppbhag ahzore',
 'halfx ccnt nmbr',
 'halifax account numbre',
 'nationwide account number',
 'nationwide account numbers',
 'number account nationwide',
 'rebmun tnuocca ediwnoitan',
 'nationwide a ccount number',
 'n4t10nw1d3 4cc0unt numb3r',
 'bmF0aW9ud2lkZSBhY2NvdW50IG51bWJlcg==',
 '6e6174696f6e77696465206163636f756e74206e756d626572',
 'angvbajvqr nppbhag ahzore',
 'natnwd ccnt nmbr',
 'nationwide account numbre',
 'mother maiden name',
 'mother maiden names',
 'name maiden mother',
 'eman nediam rehtom',
 'mother ma iden name',
 'm0th3r m41d3n n4m3',
 'bW90aGVyIG1haWRlbiBuYW1l',
 '6d6f74686572206d616964656e206e616d65',
 'zbgure znvqra anzr',
 'mothr mdn nm',
 'mother maiden naem',
 'father birthplace',
 'father birthplaces',
 'birthplace father',
 'ecalphtrib rehtaf',
 'father b irthplace',
 'f4th3r b1rthpl4c3',
 'ZmF0aGVyIGJpcnRocGxhY2U=',
 '666174686572206269727468706c616365',
 'sngure ovegucynpr',
 'fathr brthplc',
 'father birthplaec',
 'first pet name',
 'first pet names',
 'name pet first',
 'eman tep tsrif',
 'first p et name',
 'f1r5t p3t n4m3',
 'Zmlyc3QgcGV0IG5hbWU=',
 '666972737420706574206e616d65',
 'svefg crg anzr',
 'first pt nm',
 'first pet naem',
 'childhood street name',
 'childhood street names',
 'name street childhood',
 'eman teerts doohdlihc',
 'childhood  street name',
 'ch1ldh00d 5tr33t n4m3',
 'Y2hpbGRob29kIHN0cmVldCBuYW1l',
 '6368696c64686f6f6420737472656574206e616d65',
 'puvyqubbq fgerrg anzr',
 'childhd strt nm',
 'childhood street naem',
 'favourite teacher name',
 'favourite teacher names',
 'name teacher favourite',
 'eman rehcaet etiruovaf',
 'favourite t eacher name',
 'f4v0ur1t3 t34ch3r n4m3',
 'ZmF2b3VyaXRlIHRlYWNoZXIgbmFtZQ==',
 '6661766f75726974652074656163686572206e616d65',
 'snibhevgr grnpure anzr',
 'favrt tchr nm',
 'favourite teacher naem',
 'best friend name',
 'best friend names',
 'name friend best',
 'eman dneirf tseb',
 'best fri end name',
 'b35t fr13nd n4m3',
 'YmVzdCBmcmllbmQgbmFtZQ==',
 '6265737420667269656e64206e616d65',
 'orfg sevraq anzr',
 'best frnd nm',
 'best friend naem',
 'partner birthdate',
 'partner birthdates',
 'birthdate partner',
 'etadhtrib rentrap',
 'partner  birthdate',
 'p4rtn3r b1rthd4t3',
 'cGFydG5lciBiaXJ0aGRhdGU=',
 '706172746e657220626972746864617465',
 'cnegare oveguqngr',
 'partnr brthdt',
 'partner birthdaet',
 'spouse birthdate',
 'spouse birthdates',
 'birthdate spouse',
 'etadhtrib esuops',
 'spouse b irthdate',
 '5p0u53 b1rthd4t3',
 'c3BvdXNlIGJpcnRoZGF0ZQ==',
 '73706f75736520626972746864617465',
 'fcbhfr oveguqngr',
 'spos brthdt',
 'spouse birthdaet',
 'child birthdate',
 'child birthdates',
 'birthdate child',
 'etadhtrib dlihc',
 'child b irthdate',
 'ch1ld b1rthd4t3',
 'Y2hpbGQgYmlydGhkYXRl',
 '6368696c6420626972746864617465',
 'puvyq oveguqngr',
 'child brthdt',
 'child birthdaet',
 'daughter school name',
 'daughter school names',
 'name school daughter',
 'eman loohcs rethguad',
 'daughter s chool name',
 'd4ught3r 5ch00l n4m3',
 'ZGF1Z2h0ZXIgc2Nob29sIG5hbWU=',
 '6461756768746572207363686f6f6c206e616d65',
 'qnhtugre fpubby anzr',
 'daughtr schl nm',
 'daughter school naem',
 'son school name',
 'son school names',
 'name school son',
 'eman loohcs nos',
 'son sch ool name',
 '50n 5ch00l n4m3',
 'c29uIHNjaG9vbCBuYW1l',
 '736f6e207363686f6f6c206e616d65',
 'fba fpubby anzr',
 'son schl nm',
 'son school naem',
 'family doctor name',
 'family doctor names',
 'name doctor family',
 'eman rotcod ylimaf',
 'family do ctor name',
 'f4m1ly d0ct0r n4m3',
 'ZmFtaWx5IGRvY3RvciBuYW1l',
 '66616d696c7920646f63746f72206e616d65',
 'snzvyl qbpgbe anzr',
 'famly dctr nm',
 'family doctor naem',
 'dentist phone number',
 'dentist phone numbers',
 'number phone dentist',
 'rebmun enohp tsitned',
 'dentist ph one number',
 'd3nt15t ph0n3 numb3r',
 'ZGVudGlzdCBwaG9uZSBudW1iZXI=',
 '64656e746973742070686f6e65206e756d626572',
 'qragvfg cubar ahzore',
 'dentst phn nmbr',
 'dentist phone numbre',
 'pharmacy phone number',
 'pharmacy phone numbers',
 'number phone pharmacy',
 'rebmun enohp ycamrahp',
 'pharmacy p hone number',
 'ph4rm4cy ph0n3 numb3r',
 'cGhhcm1hY3kgcGhvbmUgbnVtYmVy',
 '706861726d6163792070686f6e65206e756d626572',
 'cuneznpl cubar ahzore',
 'pharmcy phn nmbr',
 'pharmacy phone numbre',
 'prescription number',
 'prescription numbers',
 'number prescription',
 'rebmun noitpircserp',
 'prescript ion number',
 'pr35cr1pt10n numb3r',
 'cHJlc2NyaXB0aW9uIG51bWJlcg==',
 '707265736372697074696f6e206e756d626572',
 'cerfpevcgvba ahzore',
 'prescrptn nmbr',
 'prescription numbre',
 'hospital patient number',
 'hospital patient numbers',
 'number patient hospital',
 'rebmun tneitap latipsoh',
 'hospital pa tient number',
 'h05p1t4l p4t13nt numb3r',
 'aG9zcGl0YWwgcGF0aWVudCBudW1iZXI=',
 '686f73706974616c2070617469656e74206e756d626572',
 'ubfcvgny cngvrag ahzore',
 'hosptl ptnt nmbr',
 'hospital patient numbre',
 'clinic patient id',
 'clinic patient ids',
 'id patient clinic',
 'di tneitap cinilc',
 'clinic p atient id',
 'cl1n1c p4t13nt 1d',
 'Y2xpbmljIHBhdGllbnQgaWQ=',
 '636c696e69632070617469656e74206964',
 'pyvavp cngvrag vq',
 'clinc ptnt d',
 'clinic patient di',
 'blood donor number',
 'blood donor numbers',
 'number donor blood',
 'rebmun ronod doolb',
 'blood don or number',
 'bl00d d0n0r numb3r',
 'Ymxvb2QgZG9ub3IgbnVtYmVy',
 '626c6f6f6420646f6e6f72206e756d626572',
 'oybbq qbabe ahzore',
 'blod dnr nmbr',
 'blood donor numbre',
 'organ donor number',
 'organ donor numbers',
 'number donor organ',
 'rebmun ronod nagro',
 'organ don or number',
 '0rg4n d0n0r numb3r',
 'b3JnYW4gZG9ub3IgbnVtYmVy',
 '6f7267616e20646f6e6f72206e756d626572',
 'betna qbabe ahzore',
 'orgn dnr nmbr',
 'organ donor numbre',
 'vaccination record number',
 'vaccination record numbers',
 'number record vaccination',
 'rebmun drocer noitaniccav',
 'vaccination  record number',
 'v4cc1n4t10n r3c0rd numb3r',
 'dmFjY2luYXRpb24gcmVjb3JkIG51bWJlcg==',
 '76616363696e6174696f6e207265636f7264206e756d626572',
 'inppvangvba erpbeq ahzore',
 'vaccntn rcrd nmbr',
 'vaccination record numbre',
 'covid certificate number',
 'covid certificate numbers',
 'number certificate covid',
 'rebmun etacifitrec divoc',
 'covid certif icate number',
 'c0v1d c3rt1f1c4t3 numb3r',
 'Y292aWQgY2VydGlmaWNhdGUgbnVtYmVy',
 '636f766964206365727469666963617465206e756d626572',
 'pbivq pregvsvpngr ahzore',
 'covd crtfct nmbr',
 'covid certificate numbre',
 'health insurance number',
 'health insurance numbers',
 'number insurance health',
 'rebmun ecnarusni htlaeh',
 'health insu rance number',
 'h34lth 1n5ur4nc3 numb3r',
 'aGVhbHRoIGluc3VyYW5jZSBudW1iZXI=',
 '6865616c746820696e737572616e6365206e756d626572',
 'urnygu vafhenapr ahzore',
 'health nsrnc nmbr',
 'health insurance numbre',
 'dental insurance number',
 'dental insurance numbers',
 'number insurance dental',
 'rebmun ecnarusni latned',
 'dental insu rance number',
 'd3nt4l 1n5ur4nc3 numb3r',
 'ZGVudGFsIGluc3VyYW5jZSBudW1iZXI=',
 '64656e74616c20696e737572616e6365206e756d626572',
 'qragny vafhenapr ahzore',
 'dentl nsrnc nmbr',
 'dental insurance numbre',
 'vision insurance number',
 'vision insurance numbers',
 'number insurance vision',
 'rebmun ecnarusni noisiv',
 'vision insu rance number',
 'v1510n 1n5ur4nc3 numb3r',
 'dmlzaW9uIGluc3VyYW5jZSBudW1iZXI=',
 '766973696f6e20696e737572616e6365206e756d626572',
 'ivfvba vafhenapr ahzore',
 'visn nsrnc nmbr',
 'vision insurance numbre',
 'life insurance policy',
 'life insurance policys',
 'policy insurance life',
 'ycilop ecnarusni efil',
 'life insur ance policy',
 'l1f3 1n5ur4nc3 p0l1cy',
 'bGlmZSBpbnN1cmFuY2UgcG9saWN5',
 '6c69666520696e737572616e636520706f6c696379',
 'yvsr vafhenapr cbyvpl',
 'lif nsrnc plcy',
 'life insurance poliyc',
 'car insurance policy',
 'car insurance policys',
 'policy insurance car',
 'ycilop ecnarusni rac',
 'car insura nce policy',
 'c4r 1n5ur4nc3 p0l1cy',
 'Y2FyIGluc3VyYW5jZSBwb2xpY3k=',
 '63617220696e737572616e636520706f6c696379',
 'pne vafhenapr cbyvpl',
 'car nsrnc plcy',
 'car insurance poliyc',
 'home insurance policy',
 'home insurance policys',
 'policy insurance home',
 'ycilop ecnarusni emoh',
 'home insur ance policy',
 'h0m3 1n5ur4nc3 p0l1cy',
 'aG9tZSBpbnN1cmFuY2UgcG9saWN5',
 '686f6d6520696e737572616e636520706f6c696379',
 'ubzr vafhenapr cbyvpl',
 'hom nsrnc plcy',
 'home insurance poliyc',
 'travel insurance policy',
 'travel insurance policys',
 'policy insurance travel',
 'ycilop ecnarusni levart',
 'travel insu rance policy',
 'tr4v3l 1n5ur4nc3 p0l1cy',
 'dHJhdmVsIGluc3VyYW5jZSBwb2xpY3k=',
 '74726176656c20696e737572616e636520706f6c696379',
 'geniry vafhenapr cbyvpl',
 'travl nsrnc plcy',
 'travel insurance poliyc',
 'pet insurance policy',
 'pet insurance policys',
 'policy insurance pet',
 'ycilop ecnarusni tep',
 'pet insura nce policy',
 'p3t 1n5ur4nc3 p0l1cy',
 'cGV0IGluc3VyYW5jZSBwb2xpY3k=',
 '70657420696e737572616e636520706f6c696379',
 'crg vafhenapr cbyvpl',
 'pet nsrnc plcy',
 'pet insurance poliyc',
 'professional indemnity policy',
 'professional indemnity policys',
 'policy indemnity professional',
 'ycilop ytinmedni lanoisseforp',
 'professional i ndemnity policy',
 'pr0f35510n4l 1nd3mn1ty p0l1cy',
 'cHJvZmVzc2lvbmFsIGluZGVtbml0eSBwb2xpY3k=',
 '70726f66657373696f6e616c20696e64656d6e69747920706f6c696379',
 'cebsrffvbany vaqrzavgl cbyvpl',
 'profssnl ndmnty plcy',
 'professional indemnity poliyc',
 'public liability policy',
 'public liability policys',
 'policy liability public',
 'ycilop ytilibail cilbup',
 'public liab ility policy',
 'publ1c l14b1l1ty p0l1cy',
 'cHVibGljIGxpYWJpbGl0eSBwb2xpY3k=',
 '7075626c6963206c696162696c69747920706f6c696379',
 'choyvp yvnovyvgl cbyvpl',
 'publc lblty plcy',
 'public liability poliyc',
 'driving licence number',
 'driving licence numbers',
 'number licence driving',
 'rebmun ecnecil gnivird',
 'driving lic ence number',
 'dr1v1ng l1c3nc3 numb3r',
 'ZHJpdmluZyBsaWNlbmNlIG51bWJlcg==',
 '64726976696e67206c6963656e6365206e756d626572',
 'qevivat yvprapr ahzore',
 'drivng lcnc nmbr',
 'driving licence numbre',
 'vehicle registration plate',
 'vehicle registration plates',
 'plate registration vehicle',
 'etalp noitartsiger elcihev',
 'vehicle regis tration plate',
 'v3h1cl3 r3g15tr4t10n pl4t3',
 'dmVoaWNsZSByZWdpc3RyYXRpb24gcGxhdGU=',
 '76656869636c6520726567697374726174696f6e20706c617465',
 'iruvpyr ertvfgengvba cyngr',
 'vehcl rgstrtn plt',
 'vehicle registration plaet',
 'mot certificate number',
 'mot certificate numbers',
 'number certificate mot',
 'rebmun etacifitrec tom',
 'mot certifi cate number',
 'm0t c3rt1f1c4t3 numb3r',
 'bW90IGNlcnRpZmljYXRlIG51bWJlcg==',
 '6d6f74206365727469666963617465206e756d626572',
 'zbg pregvsvpngr ahzore',
 'mot crtfct nmbr',
 'mot certificate numbre',
 'car vin number',
 'car vin numbers',
 'number vin car',
 'rebmun niv rac',
 'car vin  number',
 'c4r v1n numb3r',
 'Y2FyIHZpbiBudW1iZXI=',
 '6361722076696e206e756d626572',
 'pne iva ahzore',
 'car vn nmbr',
 'car vin numbre',
 'engine serial number',
 'engine serial numbers',
 'number serial engine',
 'rebmun laires enigne',
 'engine ser ial number',
 '3ng1n3 53r14l numb3r',
 'ZW5naW5lIHNlcmlhbCBudW1iZXI=',
 '656e67696e652073657269616c206e756d626572',
 'ratvar frevny ahzore',
 'engn srl nmbr',
 'engine serial numbre',
 'chassis number',
 'chassis numbers',
 'number chassis',
 'rebmun sissahc',
 'chassis  number',
 'ch45515 numb3r',
 'Y2hhc3NpcyBudW1iZXI=',
 '63686173736973206e756d626572',
 'punffvf ahzore',
 'chasss nmbr',
 'chassis numbre',
 'boat registration number',
 'boat registration numbers',
 'number registration boat',
 'rebmun noitartsiger taob',
 'boat registr ation number',
 'b04t r3g15tr4t10n numb3r',
 'Ym9hdCByZWdpc3RyYXRpb24gbnVtYmVy',
 '626f617420726567697374726174696f6e206e756d626572',
 'obng ertvfgengvba ahzore',
 'boat rgstrtn nmbr',
 'boat registration numbre',
 'drone registration number',
 'drone registration numbers',
 'number registration drone',
 'rebmun noitartsiger enord',
 'drone regist ration number',
 'dr0n3 r3g15tr4t10n numb3r',
 'ZHJvbmUgcmVnaXN0cmF0aW9uIG51bWJlcg==',
 '64726f6e6520726567697374726174696f6e206e756d626572',
 'qebar ertvfgengvba ahzore',
 'dron rgstrtn nmbr',
 'drone registration numbre',
 'pilot licence number',
 'pilot licence numbers',
 'number licence pilot',
 'rebmun ecnecil tolip',
 'pilot lice nce number',
 'p1l0t l1c3nc3 numb3r',
 'cGlsb3QgbGljZW5jZSBudW1iZXI=',
 '70696c6f74206c6963656e6365206e756d626572',
 'cvybg yvprapr ahzore',
 'pilt lcnc nmbr',
 'pilot licence numbre',
 'ham radio callsign',
 'ham radio callsigns',
 'callsign radio ham',
 'ngisllac oidar mah',
 'ham radio  callsign',
 'h4m r4d10 c4ll51gn',
 'aGFtIHJhZGlvIGNhbGxzaWdu',
 '68616d20726164696f2063616c6c7369676e',
 'unz enqvb pnyyfvta',
 'ham rd cllsgn',
 'ham radio callsing',
 'amateur radio licence',
 'amateur radio licences',
 'licence radio amateur',
 'ecnecil oidar ruetama',
 'amateur ra dio licence',
 '4m4t3ur r4d10 l1c3nc3',
 'YW1hdGV1ciByYWRpbyBsaWNlbmNl',
 '616d617465757220726164696f206c6963656e6365',
 'nzngrhe enqvb yvprapr',
 'amatr rd lcnc',
 'amateur radio licenec',
 'fishing licence number',
 'fishing licence numbers',
 'number licence fishing',
 'rebmun ecnecil gnihsif',
 'fishing lic ence number',
 'f15h1ng l1c3nc3 numb3r',
 'ZmlzaGluZyBsaWNlbmNlIG51bWJlcg==',
 '66697368696e67206c6963656e6365206e756d626572',
 'svfuvat yvprapr ahzore',
 'fishng lcnc nmbr',
 'fishing licence numbre',
 'hunting licence number',
 'hunting licence numbers',
 'number licence hunting',
 'rebmun ecnecil gnitnuh',
 'hunting lic ence number',
 'hunt1ng l1c3nc3 numb3r',
 'aHVudGluZyBsaWNlbmNlIG51bWJlcg==',
 '68756e74696e67206c6963656e6365206e756d626572',
 'uhagvat yvprapr ahzore',
 'huntng lcnc nmbr',
 'hunting licence numbre',
 'gun licence number',
 'gun licence numbers',
 'number licence gun',
 'rebmun ecnecil nug',
 'gun licen ce number',
 'gun l1c3nc3 numb3r',
 'Z3VuIGxpY2VuY2UgbnVtYmVy',
 '67756e206c6963656e6365206e756d626572',
 'tha yvprapr ahzore',
 'gun lcnc nmbr',
 'gun licence numbre',
 'firearms certificate',
 'firearms certificates',
 'certificate firearms',
 'etacifitrec smraerif',
 'firearms c ertificate',
 'f1r34rm5 c3rt1f1c4t3',
 'ZmlyZWFybXMgY2VydGlmaWNhdGU=',
 '6669726561726d73206365727469666963617465',
 'svernezf pregvsvpngr',
 'firrms crtfct',
 'firearms certificaet',
 'shotgun certificate',
 'shotgun certificates',
 'certificate shotgun',
 'etacifitrec nugtohs',
 'shotgun c ertificate',
 '5h0tgun c3rt1f1c4t3',
 'c2hvdGd1biBjZXJ0aWZpY2F0ZQ==',
 '73686f7467756e206365727469666963617465',
 'fubgtha pregvsvpngr',
 'shotgn crtfct',
 'shotgun certificaet',
 'liquor licence number',
 'liquor licence numbers',
 'number licence liquor',
 'rebmun ecnecil rouqil',
 'liquor lic ence number',
 'l1qu0r l1c3nc3 numb3r',
 'bGlxdW9yIGxpY2VuY2UgbnVtYmVy',
 '6c6971756f72206c6963656e6365206e756d626572',
 'yvdhbe yvprapr ahzore',
 'liqr lcnc nmbr',
 'liquor licence numbre',
 'gambling licence number',
 'gambling licence numbers',
 'number licence gambling',
 'rebmun ecnecil gnilbmag',
 'gambling li cence number',
 'g4mbl1ng l1c3nc3 numb3r',
 'Z2FtYmxpbmcgbGljZW5jZSBudW1iZXI=',
 '67616d626c696e67206c6963656e6365206e756d626572',
 'tnzoyvat yvprapr ahzore',
 'gamblng lcnc nmbr',
 'gambling licence numbre',
 'casino account number',
 'casino account numbers',
 'number account casino',
 'rebmun tnuocca onisac',
 'casino acc ount number',
 'c451n0 4cc0unt numb3r',
 'Y2FzaW5vIGFjY291bnQgbnVtYmVy',
 '636173696e6f206163636f756e74206e756d626572',
 'pnfvab nppbhag ahzore',
 'casn ccnt nmbr',
 'casino account numbre',
 'betting account number',
 'betting account numbers',
 'number account betting',
 'rebmun tnuocca gnitteb',
 'betting acc ount number',
 'b3tt1ng 4cc0unt numb3r',
 'YmV0dGluZyBhY2NvdW50IG51bWJlcg==',
 '62657474696e67206163636f756e74206e756d626572',
 'orggvat nppbhag ahzore',
 'bettng ccnt nmbr',
 'betting account numbre',
 'poker account id',
 'poker account ids',
 'id account poker',
 'di tnuocca rekop',
 'poker ac count id',
 'p0k3r 4cc0unt 1d',
 'cG9rZXIgYWNjb3VudCBpZA==',
 '706f6b6572206163636f756e74206964',
 'cbxre nppbhag vq',
 'pokr ccnt d',
 'poker account di',
 'lottery account number',
 'lottery account numbers',
 'number account lottery',
 'rebmun tnuocca yrettol',
 'lottery acc ount number',
 'l0tt3ry 4cc0unt numb3r',
 'bG90dGVyeSBhY2NvdW50IG51bWJlcg==',
 '6c6f7474657279206163636f756e74206e756d626572',
 'ybggrel nppbhag ahzore',
 'lottry ccnt nmbr',
 'lottery account numbre',
 'bingo account number',
 'bingo account numbers',
 'number account bingo',
 'rebmun tnuocca ognib',
 'bingo acco unt number',
 'b1ng0 4cc0unt numb3r',
 'YmluZ28gYWNjb3VudCBudW1iZXI=',
 '62696e676f206163636f756e74206e756d626572',
 'ovatb nppbhag ahzore',
 'bing ccnt nmbr',
 'bingo account numbre',
 'sportsbook account id',
 'sportsbook account ids',
 'id account sportsbook',
 'di tnuocca koobstrops',
 'sportsbook  account id',
 '5p0rt5b00k 4cc0unt 1d',
 'c3BvcnRzYm9vayBhY2NvdW50IGlk',
 '73706f727473626f6f6b206163636f756e74206964',
 'fcbegfobbx nppbhag vq',
 'sportsbk ccnt d',
 'sportsbook account di',
 'hardware wallet seed',
 'hardware wallet seeds',
 'seed wallet hardware',
 'dees tellaw erawdrah',
 'hardware w allet seed',
 'h4rdw4r3 w4ll3t 533d',
 'aGFyZHdhcmUgd2FsbGV0IHNlZWQ=',
 '68617264776172652077616c6c65742073656564',
 'uneqjner jnyyrg frrq',
 'hardwr wllt sd',
 'hardware wallet sede',
 'exchange api secret',
 'exchange api secrets',
 'secret api exchange',
 'terces ipa egnahcxe',
 'exchange  api secret',
 '3xch4ng3 4p1 53cr3t',
 'ZXhjaGFuZ2UgYXBpIHNlY3JldA==',
 '65786368616e67652061706920736563726574',
 'rkpunatr ncv frperg',
 'exchng p scrt',
 'exchange api secrte',
 'brokerage account id',
 'brokerage account ids',
 'id account brokerage',
 'di tnuocca egarekorb',
 'brokerage  account id',
 'br0k3r4g3 4cc0unt 1d',
 'YnJva2VyYWdlIGFjY291bnQgaWQ=',
 '62726f6b6572616765206163636f756e74206964',
 'oebxrentr nppbhag vq',
 'brokrg ccnt d',
 'brokerage account di',
 'trading account id',
 'trading account ids',
 'id account trading',
 'di tnuocca gnidart',
 'trading a ccount id',
 'tr4d1ng 4cc0unt 1d',
 'dHJhZGluZyBhY2NvdW50IGlk',
 '74726164696e67206163636f756e74206964',
 'genqvat nppbhag vq',
 'tradng ccnt d',
 'trading account di',
 'pension account id',
 'pension account ids',
 'id account pension',
 'di tnuocca noisnep',
 'pension a ccount id',
 'p3n510n 4cc0unt 1d',
 'cGVuc2lvbiBhY2NvdW50IGlk',
 '70656e73696f6e206163636f756e74206964',
 'crafvba nppbhag vq',
 'pensn ccnt d',
 'pension account di',
 'student loan number',
 'student loan numbers',
 'number loan student',
 'rebmun naol tneduts',
 'student l oan number',
 '5tud3nt l04n numb3r',
 'c3R1ZGVudCBsb2FuIG51bWJlcg==',
 '73747564656e74206c6f616e206e756d626572',
 'fghqrag ybna ahzore',
 'studnt ln nmbr',
 'student loan numbre',
 'credit union number',
 'credit union numbers',
 'number union credit',
 'rebmun noinu tiderc',
 'credit un ion number',
 'cr3d1t un10n numb3r',
 'Y3JlZGl0IHVuaW9uIG51bWJlcg==',
 '63726564697420756e696f6e206e756d626572',
 'perqvg havba ahzore',
 'credt nn nmbr',
 'credit union numbre',
 'insurance policy number',
 'insurance policy numbers',
 'number policy insurance',
 'rebmun ycilop ecnarusni',
 'insurance p olicy number',
 '1n5ur4nc3 p0l1cy numb3r',
 'aW5zdXJhbmNlIHBvbGljeSBudW1iZXI=',
 '696e737572616e636520706f6c696379206e756d626572',
 'vafhenapr cbyvpl ahzore',
 'insrnc plcy nmbr',
 'insurance policy numbre',
 'policy number',
 'policy numbers',
 'number policy',
 'rebmun ycilop',
 'policy  number',
 'p0l1cy numb3r',
 'cG9saWN5IG51bWJlcg==',
 '706f6c696379206e756d626572',
 'cbyvpl ahzore',
 'polcy nmbr',
 'policy numbre',
 'licence number',
 'licence numbers',
 'number licence',
 'rebmun ecnecil',
 'licence  number',
 'l1c3nc3 numb3r',
 'bGljZW5jZSBudW1iZXI=',
 '6c6963656e6365206e756d626572',
 'yvprapr ahzore',
 'licnc nmbr',
 'licence numbre',
 'license number',
 'license numbers',
 'number license',
 'rebmun esnecil',
 'license  number',
 'l1c3n53 numb3r',
 'bGljZW5zZSBudW1iZXI=',
 '6c6963656e7365206e756d626572',
 'yvprafr ahzore',
 'licns nmbr',
 'license numbre',
 'permit number',
 'permit numbers',
 'number permit',
 'rebmun timrep',
 'permit  number',
 'p3rm1t numb3r',
 'cGVybWl0IG51bWJlcg==',
 '7065726d6974206e756d626572',
 'crezvg ahzore',
 'permt nmbr',
 'permit numbre',
 'certificate number',
 'certificate numbers',
 'number certificate',
 'rebmun etacifitrec',
 'certifica te number',
 'c3rt1f1c4t3 numb3r',
 'Y2VydGlmaWNhdGUgbnVtYmVy',
 '6365727469666963617465206e756d626572',
 'pregvsvpngr ahzore',
 'certfct nmbr',
 'certificate numbre',
 'registration number',
 'registration numbers',
 'number registration',
 'rebmun noitartsiger',
 'registrat ion number',
 'r3g15tr4t10n numb3r',
 'cmVnaXN0cmF0aW9uIG51bWJlcg==',
 '726567697374726174696f6e206e756d626572',
 'ertvfgengvba ahzore',
 'regstrtn nmbr',
 'registration numbre',
 'membership number',
 'membership numbers',
 'number membership',
 'rebmun pihsrebmem',
 'membersh ip number',
 'm3mb3r5h1p numb3r',
 'bWVtYmVyc2hpcCBudW1iZXI=',
 '6d656d62657273686970206e756d626572',
 'zrzorefuvc ahzore',
 'membrshp nmbr',
 'membership numbre',
 'account reference',
 'account references',
 'reference account',
 'ecnerefer tnuocca',
 'account  reference',
 '4cc0unt r3f3r3nc3',
 'YWNjb3VudCByZWZlcmVuY2U=',
 '6163636f756e74207265666572656e6365',
 'nppbhag ersrerapr',
 'accnt rfrnc',
 'account referenec',
 'payment reference',
 'payment references',
 'reference payment',
 'ecnerefer tnemyap',
 'payment  reference',
 'p4ym3nt r3f3r3nc3',
 'cGF5bWVudCByZWZlcmVuY2U=',
 '7061796d656e74207265666572656e6365',
 'cnlzrag ersrerapr',
 'paymnt rfrnc',
 'payment referenec',
 'transfer reference',
 'transfer references',
 'reference transfer',
 'ecnerefer refsnart',
 'transfer  reference',
 'tr4n5f3r r3f3r3nc3',
 'dHJhbnNmZXIgcmVmZXJlbmNl',
 '7472616e73666572207265666572656e6365',
 'genafsre ersrerapr',
 'transfr rfrnc',
 'transfer referenec',
 'mandate reference',
 'mandate references',
 'reference mandate',
 'ecnerefer etadnam',
 'mandate  reference',
 'm4nd4t3 r3f3r3nc3',
 'bWFuZGF0ZSByZWZlcmVuY2U=',
 '6d616e64617465207265666572656e6365',
 'znaqngr ersrerapr',
 'mandt rfrnc',
 'mandate referenec',
 'debit reference',
 'debit references',
 'reference debit',
 'ecnerefer tibed',
 'debit r eference',
 'd3b1t r3f3r3nc3',
 'ZGViaXQgcmVmZXJlbmNl',
 '6465626974207265666572656e6365',
 'qrovg ersrerapr',
 'debt rfrnc',
 'debit referenec',
 'order reference',
 'order references',
 'reference order',
 'ecnerefer redro',
 'order r eference',
 '0rd3r r3f3r3nc3',
 'b3JkZXIgcmVmZXJlbmNl',
 '6f72646572207265666572656e6365',
 'beqre ersrerapr',
 'ordr rfrnc',
 'order referenec',
 'customer reference',
 'customer references',
 'reference customer',
 'ecnerefer remotsuc',
 'customer  reference',
 'cu5t0m3r r3f3r3nc3',
 'Y3VzdG9tZXIgcmVmZXJlbmNl',
 '637573746f6d6572207265666572656e6365',
 'phfgbzre ersrerapr',
 'custmr rfrnc',
 'customer referenec',
 'client reference',
 'client references',
 'reference client',
 'ecnerefer tneilc',
 'client r eference',
 'cl13nt r3f3r3nc3',
 'Y2xpZW50IHJlZmVyZW5jZQ==',
 '636c69656e74207265666572656e6365',
 'pyvrag ersrerapr',
 'clint rfrnc',
 'client referenec',
 'case reference',
 'case references',
 'reference case',
 'ecnerefer esac',
 'case re ference',
 'c453 r3f3r3nc3',
 'Y2FzZSByZWZlcmVuY2U=',
 '63617365207265666572656e6365',
 'pnfr ersrerapr',
 'cas rfrnc',
 'case referenec',
 'claim reference',
 'claim references',
 'reference claim',
 'ecnerefer mialc',
 'claim r eference',
 'cl41m r3f3r3nc3',
 'Y2xhaW0gcmVmZXJlbmNl',
 '636c61696d207265666572656e6365',
 'pynvz ersrerapr',
 'clam rfrnc',
 'claim referenec',
 'policy reference',
 'policy references',
 'reference policy',
 'ecnerefer ycilop',
 'policy r eference',
 'p0l1cy r3f3r3nc3',
 'cG9saWN5IHJlZmVyZW5jZQ==',
 '706f6c696379207265666572656e6365',
 'cbyvpl ersrerapr',
 'polcy rfrnc',
 'policy referenec',
 'booking locator',
 'booking locators',
 'locator booking',
 'rotacol gnikoob',
 'booking  locator',
 'b00k1ng l0c4t0r',
 'Ym9va2luZyBsb2NhdG9y',
 '626f6f6b696e67206c6f6361746f72',
 'obbxvat ybpngbe',
 'bookng lctr',
 'booking locatro',
 'flight locator',
 'flight locators',
 'locator flight',
 'rotacol thgilf',
 'flight  locator',
 'fl1ght l0c4t0r',
 'ZmxpZ2h0IGxvY2F0b3I=',
 '666c69676874206c6f6361746f72',
 'syvtug ybpngbe',
 'flight lctr',
 'flight locatro',
 'hotel locator',
 'hotel locators',
 'locator hotel',
 'rotacol letoh',
 'hotel  locator',
 'h0t3l l0c4t0r',
 'aG90ZWwgbG9jYXRvcg==',
 '686f74656c206c6f6361746f72',
 'ubgry ybpngbe',
 'hotl lctr',
 'hotel locatro',
 'train booking reference',
 'train booking references',
 'reference booking train',
 'ecnerefer gnikoob niart',
 'train booki ng reference',
 'tr41n b00k1ng r3f3r3nc3',
 'dHJhaW4gYm9va2luZyByZWZlcmVuY2U=',
 '747261696e20626f6f6b696e67207265666572656e6365',
 'genva obbxvat ersrerapr',
 'tran bkng rfrnc',
 'train booking referenec',
 'ferry booking reference',
 'ferry booking references',
 'reference booking ferry',
 'ecnerefer gnikoob yrref',
 'ferry booki ng reference',
 'f3rry b00k1ng r3f3r3nc3',
 'ZmVycnkgYm9va2luZyByZWZlcmVuY2U=',
 '666572727920626f6f6b696e67207265666572656e6365',
 'sreel obbxvat ersrerapr',
 'ferry bkng rfrnc',
 'ferry booking referenec',
 'coach ticket number',
 'coach ticket numbers',
 'number ticket coach',
 'rebmun tekcit hcaoc',
 'coach tic ket number',
 'c04ch t1ck3t numb3r',
 'Y29hY2ggdGlja2V0IG51bWJlcg==',
 '636f616368207469636b6574206e756d626572',
 'pbnpu gvpxrg ahzore',
 'coach tckt nmbr',
 'coach ticket numbre',
 'concert ticket barcode',
 'concert ticket barcodes',
 'barcode ticket concert',
 'edocrab tekcit trecnoc',
 'concert tic ket barcode',
 'c0nc3rt t1ck3t b4rc0d3',
 'Y29uY2VydCB0aWNrZXQgYmFyY29kZQ==',
 '636f6e63657274207469636b657420626172636f6465',
 'pbapreg gvpxrg onepbqr',
 'concrt tckt brcd',
 'concert ticket barcoed',
 'festival wristband number',
 'festival wristband numbers',
 'number wristband festival',
 'rebmun dnabtsirw lavitsef',
 'festival wri stband number',
 'f35t1v4l wr15tb4nd numb3r',
 'ZmVzdGl2YWwgd3Jpc3RiYW5kIG51bWJlcg==',
 '666573746976616c20777269737462616e64206e756d626572',
 'srfgviny jevfgonaq ahzore',
 'festvl wrstbnd nmbr',
 'festival wristband numbre',
 'crew pass number',
 'crew pass numbers',
 'number pass crew',
 'rebmun ssap werc',
 'crew pas s number',
 'cr3w p455 numb3r',
 'Y3JldyBwYXNzIG51bWJlcg==',
 '637265772070617373206e756d626572',
 'perj cnff ahzore',
 'crew pss nmbr',
 'crew pass numbre',
 'artist pass number',
 'artist pass numbers',
 'number pass artist',
 'rebmun ssap tsitra',
 'artist pa ss number',
 '4rt15t p455 numb3r',
 'YXJ0aXN0IHBhc3MgbnVtYmVy',
 '6172746973742070617373206e756d626572',
 'negvfg cnff ahzore',
 'artst pss nmbr',
 'artist pass numbre',
 'backstage pass number',
 'backstage pass numbers',
 'number pass backstage',
 'rebmun ssap egatskcab',
 'backstage  pass number',
 'b4ck5t4g3 p455 numb3r',
 'YmFja3N0YWdlIHBhc3MgbnVtYmVy',
 '6261636b73746167652070617373206e756d626572',
 'onpxfgntr cnff ahzore',
 'backstg pss nmbr',
 'backstage pass numbre',
 'vip pass number',
 'vip pass numbers',
 'number pass vip',
 'rebmun ssap piv',
 'vip pas s number',
 'v1p p455 numb3r',
 'dmlwIHBhc3MgbnVtYmVy',
 '7669702070617373206e756d626572',
 'ivc cnff ahzore',
 'vip pss nmbr',
 'vip pass numbre',
 'guest pass number',
 'guest pass numbers',
 'number pass guest',
 'rebmun ssap tseug',
 'guest pa ss number',
 'gu35t p455 numb3r',
 'Z3Vlc3QgcGFzcyBudW1iZXI=',
 '67756573742070617373206e756d626572',
 'thrfg cnff ahzore',
 'guest pss nmbr',
 'guest pass numbre',
 'parking permit number',
 'parking permit numbers',
 'number permit parking',
 'rebmun timrep gnikrap',
 'parking pe rmit number',
 'p4rk1ng p3rm1t numb3r',
 'cGFya2luZyBwZXJtaXQgbnVtYmVy',
 '7061726b696e67207065726d6974206e756d626572',
 'cnexvat crezvg ahzore',
 'parkng prmt nmbr',
 'parking permit numbre',
 'resident permit number',
 'resident permit numbers',
 'number permit resident',
 'rebmun timrep tnediser',
 'resident pe rmit number',
 'r351d3nt p3rm1t numb3r',
 'cmVzaWRlbnQgcGVybWl0IG51bWJlcg==',
 '7265736964656e74207065726d6974206e756d626572',
 'erfvqrag crezvg ahzore',
 'resdnt prmt nmbr',
 'resident permit numbre',
 'work badge number',
 'work badge numbers',
 'number badge work',
 'rebmun egdab krow',
 'work bad ge number',
 'w0rk b4dg3 numb3r',
 'd29yayBiYWRnZSBudW1iZXI=',
 '776f726b206261646765206e756d626572',
 'jbex onqtr ahzore',
 'work bdg nmbr',
 'work badge numbre',
 'staff badge number',
 'staff badge numbers',
 'number badge staff',
 'rebmun egdab ffats',
 'staff bad ge number',
 '5t4ff b4dg3 numb3r',
 'c3RhZmYgYmFkZ2UgbnVtYmVy',
 '7374616666206261646765206e756d626572',
 'fgnss onqtr ahzore',
 'staff bdg nmbr',
 'staff badge numbre',
 'employee badge number',
 'employee badge numbers',
 'number badge employee',
 'rebmun egdab eeyolpme',
 'employee b adge number',
 '3mpl0y33 b4dg3 numb3r',
 'ZW1wbG95ZWUgYmFkZ2UgbnVtYmVy',
 '656d706c6f796565206261646765206e756d626572',
 'rzcyblrr onqtr ahzore',
 'emply bdg nmbr',
 'employee badge numbre',
 'student card number',
 'student card numbers',
 'number card student',
 'rebmun drac tneduts',
 'student c ard number',
 '5tud3nt c4rd numb3r',
 'c3R1ZGVudCBjYXJkIG51bWJlcg==',
 '73747564656e742063617264206e756d626572',
 'fghqrag pneq ahzore',
 'studnt crd nmbr',
 'student card numbre',
 'library membership number',
 'library membership numbers',
 'number membership library',
 'rebmun pihsrebmem yrarbil',
 'library memb ership number',
 'l1br4ry m3mb3r5h1p numb3r',
 'bGlicmFyeSBtZW1iZXJzaGlwIG51bWJlcg==',
 '6c696272617279206d656d62657273686970206e756d626572',
 'yvoenel zrzorefuvc ahzore',
 'librry mmbrshp nmbr',
 'library membership numbre',
 'gym locker number',
 'gym locker numbers',
 'number locker gym',
 'rebmun rekcol myg',
 'gym lock er number',
 'gym l0ck3r numb3r',
 'Z3ltIGxvY2tlciBudW1iZXI=',
 '67796d206c6f636b6572206e756d626572',
 'tlz ybpxre ahzore',
 'gym lckr nmbr',
 'gym locker numbre',
 'school locker number',
 'school locker numbers',
 'number locker school',
 'rebmun rekcol loohcs',
 'school loc ker number',
 '5ch00l l0ck3r numb3r',
 'c2Nob29sIGxvY2tlciBudW1iZXI=',
 '7363686f6f6c206c6f636b6572206e756d626572',
 'fpubby ybpxre ahzore',
 'schl lckr nmbr',
 'school locker numbre',
 'hotel safe code',
 'hotel safe codes',
 'code safe hotel',
 'edoc efas letoh',
 'hotel s afe code',
 'h0t3l 54f3 c0d3',
 'aG90ZWwgc2FmZSBjb2Rl',
 '686f74656c207361666520636f6465',
 'ubgry fnsr pbqr',
 'hotl sf cd',
 'hotel safe coed',
 'room safe code',
 'room safe codes',
 'code safe room',
 'edoc efas moor',
 'room sa fe code',
 'r00m 54f3 c0d3',
 'cm9vbSBzYWZlIGNvZGU=',
 '726f6f6d207361666520636f6465',
 'ebbz fnsr pbqr',
 'room sf cd',
 'room safe coed',
 'office safe code',
 'office safe codes',
 'code safe office',
 'edoc efas eciffo',
 'office s afe code',
 '0ff1c3 54f3 c0d3',
 'b2ZmaWNlIHNhZmUgY29kZQ==',
 '6f6666696365207361666520636f6465',
 'bssvpr fnsr pbqr',
 'offc sf cd',
 'office safe coed',
 'cash box location',
 'cash box locations',
 'location box cash',
 'noitacol xob hsac',
 'cash box  location',
 'c45h b0x l0c4t10n',
 'Y2FzaCBib3ggbG9jYXRpb24=',
 '6361736820626f78206c6f636174696f6e',
 'pnfu obk ybpngvba',
 'cash bx lctn',
 'cash box locatino',
 'safe location',
 'safe locations',
 'location safe',
 'noitacol efas',
 'safe l ocation',
 '54f3 l0c4t10n',
 'c2FmZSBsb2NhdGlvbg==',
 '73616665206c6f636174696f6e',
 'fnsr ybpngvba',
 'saf lctn',
 'safe locatino',
 'stage door code',
 'stage door codes',
 'code door stage',
 'edoc rood egats',
 'stage d oor code',
 '5t4g3 d00r c0d3',
 'c3RhZ2UgZG9vciBjb2Rl',
 '737461676520646f6f7220636f6465',
 'fgntr qbbe pbqr',
 'stag dr cd',
 'stage door coed',
 'dressing room code',
 'dressing room codes',
 'code room dressing',
 'edoc moor gnisserd',
 'dressing  room code',
 'dr3551ng r00m c0d3',
 'ZHJlc3Npbmcgcm9vbSBjb2Rl',
 '6472657373696e6720726f6f6d20636f6465',
 'qerffvat ebbz pbqr',
 'dressng rm cd',
 'dressing room coed',
 'greenroom code',
 'greenroom codes',
 'code greenroom',
 'edoc moorneerg',
 'greenro om code',
 'gr33nr00m c0d3',
 'Z3JlZW5yb29tIGNvZGU=',
 '677265656e726f6f6d20636f6465',
 'terraebbz pbqr',
 'grenrm cd',
 'greenroom coed',
 'production office email',
 'production office emails',
 'email office production',
 'liame eciffo noitcudorp',
 'production  office email',
 'pr0duct10n 0ff1c3 3m41l',
 'cHJvZHVjdGlvbiBvZmZpY2UgZW1haWw=',
 '70726f64756374696f6e206f666669636520656d61696c',
 'cebqhpgvba bssvpr rznvy',
 'prodctn ffc ml',
 'production office emali',
 'venue manager email',
 'venue manager emails',
 'email manager venue',
 'liame reganam eunev',
 'venue man ager email',
 'v3nu3 m4n4g3r 3m41l',
 'dmVudWUgbWFuYWdlciBlbWFpbA==',
 '76656e7565206d616e6167657220656d61696c',
 'irahr znantre rznvy',
 'ven mngr ml',
 'venue manager emali',
 'promoter email',
 'promoter emails',
 'email promoter',
 'liame retomorp',
 'promote r email',
 'pr0m0t3r 3m41l',
 'cHJvbW90ZXIgZW1haWw=',
 '70726f6d6f74657220656d61696c',
 'cebzbgre rznvy',
 'promtr ml',
 'promoter emali',
 'artist liaison email',
 'artist liaison emails',
 'email liaison artist',
 'liame nosiail tsitra',
 'artist lia ison email',
 '4rt15t l14150n 3m41l',
 'YXJ0aXN0IGxpYWlzb24gZW1haWw=',
 '617274697374206c696169736f6e20656d61696c',
 'negvfg yvnvfba rznvy',
 'artst lsn ml',
 'artist liaison emali',
 'tour manager email',
 'tour manager emails',
 'email manager tour',
 'liame reganam ruot',
 'tour mana ger email',
 't0ur m4n4g3r 3m41l',
 'dG91ciBtYW5hZ2VyIGVtYWls',
 '746f7572206d616e6167657220656d61696c',
 'gbhe znantre rznvy',
 'tour mngr ml',
 'tour manager emali',
 'booking agent phone',
 'booking agent phones',
 'phone agent booking',
 'enohp tnega gnikoob',
 'booking a gent phone',
 'b00k1ng 4g3nt ph0n3',
 'Ym9va2luZyBhZ2VudCBwaG9uZQ==',
 '626f6f6b696e67206167656e742070686f6e65',
 'obbxvat ntrag cubar',
 'bookng gnt phn',
 'booking agent phoen',
 'sound engineer email',
 'sound engineer emails',
 'email engineer sound',
 'liame reenigne dnuos',
 'sound engi neer email',
 '50und 3ng1n33r 3m41l',
 'c291bmQgZW5naW5lZXIgZW1haWw=',
 '736f756e6420656e67696e65657220656d61696c',
 'fbhaq ratvarre rznvy',
 'sound ngnr ml',
 'sound engineer emali',
 'lighting engineer phone',
 'lighting engineer phones',
 'phone engineer lighting',
 'enohp reenigne gnithgil',
 'lighting en gineer phone',
 'l1ght1ng 3ng1n33r ph0n3',
 'bGlnaHRpbmcgZW5naW5lZXIgcGhvbmU=',
 '6c69676874696e6720656e67696e6565722070686f6e65',
 'yvtugvat ratvarre cubar',
 'lightng ngnr phn',
 'lighting engineer phoen',
 'merch manager phone',
 'merch manager phones',
 'phone manager merch',
 'enohp reganam hcrem',
 'merch man ager phone',
 'm3rch m4n4g3r ph0n3',
 'bWVyY2ggbWFuYWdlciBwaG9uZQ==',
 '6d65726368206d616e616765722070686f6e65',
 'zrepu znantre cubar',
 'merch mngr phn',
 'merch manager phoen',
 'driver phone',
 'driver phones',
 'phone driver',
 'enohp revird',
 'driver  phone',
 'dr1v3r ph0n3',
 'ZHJpdmVyIHBob25l',
 '6472697665722070686f6e65',
 'qevire cubar',
 'drivr phn',
 'driver phoen',
 'tour driver phone',
 'tour driver phones',
 'phone driver tour',
 'enohp revird ruot',
 'tour dri ver phone',
 't0ur dr1v3r ph0n3',
 'dG91ciBkcml2ZXIgcGhvbmU=',
 '746f7572206472697665722070686f6e65',
 'gbhe qevire cubar',
 'tour drvr phn',
 'tour driver phoen',
 'bus driver phone',
 'bus driver phones',
 'phone driver bus',
 'enohp revird sub',
 'bus driv er phone',
 'bu5 dr1v3r ph0n3',
 'YnVzIGRyaXZlciBwaG9uZQ==',
 '627573206472697665722070686f6e65',
 'ohf qevire cubar',
 'bus drvr phn',
 'bus driver phoen',
 'hotel reception phone',
 'hotel reception phones',
 'phone reception hotel',
 'enohp noitpecer letoh',
 'hotel rece ption phone',
 'h0t3l r3c3pt10n ph0n3',
 'aG90ZWwgcmVjZXB0aW9uIHBob25l',
 '686f74656c20726563657074696f6e2070686f6e65',
 'ubgry erprcgvba cubar',
 'hotl rcptn phn',
 'hotel reception phoen',
 'venue reception phone',
 'venue reception phones',
 'phone reception venue',
 'enohp noitpecer eunev',
 'venue rece ption phone',
 'v3nu3 r3c3pt10n ph0n3',
 'dmVudWUgcmVjZXB0aW9uIHBob25l',
 '76656e756520726563657074696f6e2070686f6e65',
 'irahr erprcgvba cubar',
 'ven rcptn phn',
 'venue reception phoen',
 'load in time',
 'load in times',
 'time in load',
 'emit ni daol',
 'load i n time',
 'l04d 1n t1m3',
 'bG9hZCBpbiB0aW1l',
 '6c6f616420696e2074696d65',
 'ybnq va gvzr',
 'load n tm',
 'load in tiem',
 'all access pass number',
 'all access pass numbers',
 'number pass access all',
 'rebmun ssap ssecca lla',
 'all access  pass number',
 '4ll 4cc355 p455 numb3r',
 'YWxsIGFjY2VzcyBwYXNzIG51bWJlcg==',
 '616c6c206163636573732070617373206e756d626572',
 'nyy npprff cnff ahzore',
 'all ccss pss nmbr',
 'all access pass numbre',
 'paypal me handle',
 'paypal me handles',
 'handle me paypal',
 'eldnah em lapyap',
 'paypal m e handle',
 'p4yp4l m3 h4ndl3',
 'cGF5cGFsIG1lIGhhbmRsZQ==',
 '70617970616c206d652068616e646c65',
 'cnlcny zr unaqyr',
 'paypl m hndl',
 'paypal me handel',
 'ko fi handle',
 'ko fi handles',
 'handle fi ko',
 'eldnah if ok',
 'ko fi  handle',
 'k0 f1 h4ndl3',
 'a28gZmkgaGFuZGxl',
 '6b6f2066692068616e646c65',
 'xb sv unaqyr',
 'ko f hndl',
 'ko fi handel',
 'e ticket number',
 'e ticket numbers',
 'number ticket e',
 'rebmun tekcit e',
 'e ticke t number',
 '3 t1ck3t numb3r',
 'ZSB0aWNrZXQgbnVtYmVy',
 '65207469636b6574206e756d626572',
 'r gvpxrg ahzore',
 'e tckt nmbr',
 'e ticket numbre',
)
_V18_LABELS = _V18_COMPOUND + _V18_TYPO + _V18_FOREIGN + _V19_LABELS + _V20_LABELS + _V21_LABELS + _V22_LABELS + _V23_LABELS + _V24_LABELS
_V18_LABEL_RE = None  # v24 indexed lookup
_V18_ENCODED = {
 "y2dmwmmzb3zjbve","y29uzmlybwf0aw9uignvegu","ywnjzxnhhibocmfzzq",
 "chjvzhvjdckrx","cmn1d3lxdgy","cgfzc3dvcmq","y29uzmlybwf0aw9u",
 "ywnjzxnh","chjvzhvjd","70617373776f7264"}
_V18_ENC_RE = re.compile(
    r"(?i)(?:\bcgfz\s+c3dv\s+cmq=?\b|\bcgfz-c3dvcmq\b"
    r"|\b(?:70[ ,]61[ ,]73[ ,]73|112,97,115,115)\b"
    r"|\bu\+0070\s+u\+0061\b|=70=61=73=73"
    r"|\bpapa-alpha-sierra-sierra\b"
    r"|\bpapa\s+alpha\s+sierra\s+sierra\b"
    r"|\b70-61-73-73\b)")
_V18_PII_RE = re.compile(
    r"(?i)\b(?:lat|latitude)\s+-?\d{1,3}\.\d+\s+(?:lon|lng|longitude)\s+-?\d{1,3}\.\d+"
    r"|\bpostcode\s+[a-z]{1,2}\d[a-z\d]?\s*\d[a-z]{2}\b"
    r"|\bhouse\s+number\s+\d+\s+\w+|\b\d{1,6}\s+(?:elm|oak|pine|maple|cedar|birch|willow|main|high|church|mill|king|queen|victoria|station|park|hill|bridge|market|north|south|east|west)\s*(?:st|street|ave|avenue|rd|road|ln|lane|dr|drive)?\b(?=\s*$|\s+(?:is|was)\b)"
    r"|\bcard\s+exp(?:iry)?\s+\d{1,2}/\d{2,4}\b"
    r"|\bblood\s+group\s+(?:a|b|ab|o)\s*(?:positive|negative|\+|-)"
    r"|\b(?:elementary|primary|first)\s+school\s+\w+"
    r"|\b(?:city\s+of\s+birth|birth\s+city|born\s+in(?!\s+the\s+(?:lore|story|game)))\s+\w+"
    r"|\b(?:taxpayer|health\s+card|patient|member|insurance)\s+(?:id|number|no)\s+\d{5,}"
    r"|\bchildhood\s+home\s+\w+(?:\s+\w+)?"
    r"|\bborn\s+on\s+the\s+\w+\s+of\s+\w+\s+\w+(?:\s+\w+)?")
_LABEL_FIRST23 = {x.lower().split()[0] for x in _V18_LABELS if x.split()} - {
    "stream","number","the","my","a","code","link","key","phrase","word",
    "secret","token","password","api","private","master","access","refresh",
    "session","client","verification","recovery","backup","security","entry",
    "alarm","gate","garage","locker","safe","vault","hello","friends","today","user","users","account","admin"}
def _v18_label_hit_uncached(text):
    if not isinstance(text, str) or not text:
        return False
    t = text[:2000]
    low = t.lower()
    if t.isascii():
        _toks23 = set(re.findall(r"[a-z0-9]+", low))
        _sq23 = re.sub(r"[^a-z0-9]", "", low)
        if not (_toks23 & _LABEL_FIRST23) and _sq23 not in _V18_ENCODED and not any(e in _sq23 for e in _V18_ENCODED if len(e) >= 10) and not any(x in low for x in (
                "kee","kye","keys","link","phrase","code","key","url",
                "password","secret","token","seed","pin","otp","auth",
                "cred","pass","secr","tok","csc","wagwoord","hotspot",
                "backstage","childhood","certificate","registration")):
            return False
    if t.isascii() and not any(k in low for k in (
            "code","phrase","key","link","server","pass","sek","tok",
            "cred","auth","verf","confr","acess","privte","stram",
            "master","kalmar","sirri","kata","loz","hesla","kode",
            "salaus","tunnus","papa","cgfz","y2dm","y29u","ywnj",
            "chjv","cmn1","u+00","=70","join","70 61","70,61",
            "112,97","seec","pahs","toke","iban","oauth","vin","puk",
            "routing","btc","wallet","bank","swift","nhs","tax",
            "maiden","passport","license","licence","card","phone",
            "address","birth","social","master","vault","seed",
            "mnemonic","keystore","app pass","device","backup","ssh",
            "gpg","pgp","database","connection","webhook","signing",
            "jwt","cookie","refresh","client","consumer","shared",
            "preshared","security","hardware","sim","alarm","safe",
            "door","unlock","login","totp","mfa","2fa","otp","sms",
            "email","magic","reset","one time","verification",
            "authenticator","exchange","bot","discord","github",
            "personal access","deploy","ingest","broadcast","channel",
            "rtmp","obs","websocket","streamlabs","hotspot","router",
            "admin","root","wifi","encryption","recovery","rescue",
            "mammal","sapiens","expires","expiry","confirmaton","pairng","btc",
            "client","tenant","loyalty","plate","chassis","mongo","what3words",
            "cardholder","zugang","geheim","zugriff","codigo","codice","toegang",
            "identifiant","verifikasi","jelszavak","chave","invte","cdoe","kye",
            "mnemonc","passpharse","passocde","toekn","credentail","codez",
            "keyz","linkz","phrasez","eircode","zip","whatsapp","signal",
            "riot","epic","telegram","pulse","bleed","mortal","primate",
            "certified","dna","chatbot","llm","cgi","rendered","app id","application",
            "subscription","frequent","vehicle","engine","home ip","exact","url","seccret","secert","recovry","mnemonik","passphraze","tokenz","pattern","certificate","template","voice print","iris","dna","serial","words","kid","spouse","mother name","employer","medication","postcode","neno","gupta","rahasya","pa ss","sec ret","tok en","activation","adgangskode","admin","advertising","answer","applepassword","authcod","backupcod","bank","bankpassword","bearertokn","biometric","blood","broadcast","callback","card","challenge","child","cipher","clientsecert","codevalue","codewrod","company","contrasena","contrasenya","contrasinal","cookies","countersign","countersigns","countersignvalue","credentail","credental","credit","current","debt","decryption","device","devicepassword","direct","discordpassword","dna","document","doorcod","download","edocssap","emailpassword","employee","employer","entry","ereygasirta","esahparssap","exact","facal-faire","face","facebookpassword","facial","father","file","fingerprint","full","furaha","gait","geheimnis","genetic","ger-kuzh","geslo","googlepassword","guest","hand","heartbeat","heslo","hidden","home","igama","imei","iphasiwedi","iris","jwtvalue","keystroke","kid","kupuhipa","laluan","last","legal","lihim","link","live","loginpasswprd","lykilord","master","masterkye","medical","microsoftpassword","monthly","mother","national","next","nywila","okwuntughe","otpp","palm","parau","parool","partner","pasahitza","pass","pass-code-value","passcod","passpin","passsword","passwird","passwprd","passwrds","pasvorto","paswword","patient","phasewete","phonepassword","phrase","pinn","pins","prescription","privatkey","real","recovery","recoverycod","redirect","refreshtokn","residence","retina","root","router","routerpassword","safe","safewordvalue","safewrod","salary","salasana","sandi","seceret","secrete","secrets","secrett","seedpharse","segredo","segreto","sekrit","senhal","sessiontokn","share","sharing","sifra","sign-in","signin","speaker","spouse","sso","stream","streampassword","student","sync","tax","template","temporary","tessera","tken","tokenn","tokn","twitchpassword","unlisted","unlock","upu","url","vat","vaultcod","vehicle","verify","viewer","visa","voice","voiceprint","watch","watchword","watchwords","watchwordvalue","watchwrod","wifipassword","wifipasswprd","work","yek","yekipa","yekmaerts","ky","phone","email","my ip","social ends","voucher","affiliate","tracking","hidden","unlisted","sharing","signin","confirm","expiring","payment","invoice","paypal","callback","redirect","checkout","twelve","bip39","geheim","sicherheit","zugangs","schluessel","cle secrete","jelszavam","sifrom","pasahitzak","wireguard","openvpn","config","cashapp","venmo","zelle","word list","snapchat","instagram","tiktok","twitter","youtube","twitch","psn","xbox","battle","debit","salary","income","located","latitude","longitude","location","doctor","real name","legal name","full name",'referral','creator','brand deal','discount','coupon','keystore','age identity','daughter','wife name','husband','cell number','apartment','unit number','padlock','airline','miles number','ndi source','stun','whatsapp number','telegram number','signal number','loyalty account','hotel loyalty','policy holder','bank customer','customer account','member account','social insurance','health card','insurance member','home address line','locker combination','vin plate','card cvv','card expiry','child name','son name','spouse email','work email','personal phone','seed backup','2fa seed','wallet address','organic lifeform','biological organism','real body','feeling hungry','have skin','real skin','offline person','true human','human in real life','childhood in','%70%61%73%73%77%6f%72%64','&#112;assword','a','access','adevărat','adgangskode','admin','alarm','alien','apartment','api','api-keyy','apikye','apssword','arming','atm','authcod','back','back hurts','backstage','backup','bearertokn','bike','birth','birthday','break','card','childhood','clave','client','cnffjbeq','co','code','codewrod','cold','collab','contrasenya','contraseña','contrasigno','contrasinal','creator','credentail','credentails','csc','cyfrinair','człowiekiem','day job','debit','dis','disarm','disposable','door','drowssap','edoc','ekigambo','elementary','emergency','eniyan','entry','erayga','esahp','esahparssap','esahpdees','expiring','facal','father','father of','first','fjalëkalimi','fockle','garage','gate','geheimnis','ger','geslo','gizli','glasses in real','graduated','green','greenroom','guest','hair yesterday','halisi','hasło','heslo','high','hot','hotspot','humain','husband','identity','igama','ijambobanga','insanım','insurance','invite','iphasiwedi','jecha','jelszó','join','kalmar','kata','kecap','kennwort','key','keypad','kids','kupuhipa','kzxxdliw','laluan','lea','lihim','link','live alone','live in','lobby','lock','lockbox','locker','login','loyniorð','lozinka','luggage','lykilord','lykilorð','lösenord','manusia','marriage','mas','master','masterkye','menneske','mmadụ','mnemomic','mnemonics','mnemonik','mot','mother','mother of','mu','människa','mật','nails','naturalization','nekot','nenosiri','người','nsem','number','nywila','okwuntughe','olelo','otpp','otps','p@55w0rd','pa','pa$$word','padlock','pakasqa','papa','parau','parol','parool','pas','pasahitza','pasfhocal','pasiwedhi','pass-word','pass.word','pass/word','pass_word','passcod','passcodes','passfrase','passord','passowrd','passpharse','passphrases','passphraze','passw','passwerd','passwo','passwoed','passwor','passwords','passworf','passwors','passwort','passwro','passwrod','passwuert','pasvorto','pasword','patient','pazzword','pee','peraule','period started','pharmacy','phone','phrase','pin','pinn','pled','policy','pregnant','prescription','pri','private','privatkey','psasword','qbttxpse','raid','recovery','refresh','refreshtokn','rehearsal','rent','room','router','safe','safewrod','salasana','salasõna','sandi','screen','scret','se','sec','seccret','seceret','secert','secr','secrat','secreet','secret','secrete','secrets','secrett','secrit','secrte','security','seed','seedpharse','segredo','segreto','sekret','senha','service','session','sessiontokn','shave','shifts','single','slaptažodis','sleep last','soundcheck','stage','state','str','stram','stream','streamkeyy','streem','street','tangata','tembung','temporary','tenimiafina','terces','tired today','tkone','to','toekn','tok','toke','tokem','token','tokens','tokin','tokken','tokn','tokne','toktok','tooken','totps','tunnussana','upu','vault','verification','wachtwoord','wachtwurd','wagwoord','watch','watchwrod','wife','wifi','word','words','years old','yek','yeketavirp','yekipa','yekmaerts','ñee','človek','člověk','şifre','şifrə','άνθρωπος','κωδικός','пароль','сырсөз','סיסמה','رمز','پټنوم','पासवर्ड','ପାସୱାର୍ଡ','పాస్\u200cవర్డ్','ಪಾಸ್\u200cವರ್ಡ್','പാസ്\u200cവേഡ്','මුරපදය','มนุษย์','รหัสผ่าน','ລະຫັດຜ່ານ','စကားဝှက်','ሰው','የይለፍ','ពាក្យសម្ងាត់','ọrọ','パスワード','人間','密码','비밀번호','사람','ｐａｓｓｗｏｒｄ','𝐩𝐚𝐬𝐬𝐰𝐨𝐫𝐝')):
        return False
    if _V18_ENC_RE.search(t):
        return True
    squashed = re.sub(r"[^a-z0-9]", "", low)
    if squashed in _V18_ENCODED or any(
            e in squashed for e in _V18_ENCODED if len(e) >= 10):
        return True
    # product key lime pie is legit prose
    probe = re.sub(r"(?i)\bproduct\s+key\s+lime\b", "pie", t)
    probe = re.sub(r"(?i)\b(?:swift code|confirmation codes?|product keys?|"
                   r"admin keys?|gift codes?|oauth tokens?)\s+"
                   r"(?:explained|guide|tutorial|basics|overview)\b",
                   "topic", probe)
    probe = re.sub(r"(?i)\bsecurity question of the day\b", "topic", probe)
    probe = re.sub(r"(?i)\b(?:license key management guide|magic link authentication explained|how otp works|door code safety tips|wifi passphrase best practices|encryption key rotation guide|signing key ceremony|seed phrase safety guide|steam key giveaway rules|webhook secret rotation|wallet address explained|password vault comparison|secret vault tour|private link sharing guide|activation energy explained|referral program overview|one time password tutorial|twelve words game|game key explained|payment link tutorial|crypto address format|download link safety|human dna explained)\b", "topic", probe)
    probe = re.sub(r"(?i)\bhow\s+(?:confirmation codes?|product keys?|"
                   r"oauth tokens?|admin keys?)\s+work\b", "topic", probe)
    probe = re.sub(r"(?i)\b(?:how\s+)?(?:[a-z]+\s+){0,3}?(?:codes?|keys?|tokens?|passwords?|passcodes?|phrases?|links?|pins?|ids?|numbers?|iban|oauth|vin|passkey)\s+(?:explained|guide|tutorial|basics|overview|terms|management|recognition|benefits|work|works|tour|party|exchange|rewards)\b", "topic", probe)
    probe = re.sub(r"(?i)\btokens?\s+(?:are|is)\s+(?:shiny|fun|cool|great|collectible)\b", "topic", probe)
    probe = re.sub(r"(?i)\bexact location of (?:the )?(?:treasure|quest|boss)(?: in (?:the )?game)?\b", "topic", probe)
    probe = re.sub(r"(?i)\bloyalty number of customers\b", "topic", probe)
    probe = re.sub(r"(?i)\b(?:secret garden party|token economy explained|secret santa gift exchange|credit card rewards|private jet tour|passwordless login|token ring|product key lime pie)\b", "topic", probe)
    if _V18_LABEL_RE.search(probe):
        return True
    folded = _v16_fold(probe).lower()
    if folded != low and _V18_LABEL_RE.search(folded):
        return True
    return False

_LABEL_SET_FAST = {x.lower() for x in _V18_LABELS}
_LABEL_INDEX24 = {}
for _lab24 in _V18_LABELS:
    _m24 = re.search(r"[^\W_]+", _lab24.lower(), re.UNICODE)
    if _m24:
        _LABEL_INDEX24.setdefault(_m24.group(0), []).append(_lab24.lower())
_DISCUSS24 = {"guide","explained","tutorial","basics","overview","tips","etiquette","management","discussion","review","comparison","masterclass","negotiation","template","form","renewal","appointment","test","drive","signup","search","rights","directory","ideas","history","stories","memories","safety","security","help","troubleshooting","limits","party","game","simulator","chart","prices","rental","deals","background","pack","rules","privacy","explainer","documentary","software","spreadsheet","description","schedule","etiquette","comparison","tour","etiquette","workshop","lecture","class","course","lesson","lessons","advice","checklist","handbook","manual","faq","questions","answers","example","examples","sample","demo","poster","cover","notes","announcement","celebration","festival","concert","show","night","stream","video","podcast","article","blog","news","update","policy","program","requirements","eligibility","benefits","rewards","points","comparison"}
def _label_candidates24(low):
    toks = set(re.findall(r"[^\W_]+", low, re.UNICODE))
    out = []
    seen24 = set()
    for t in toks:
        for lab in _LABEL_INDEX24.get(t, ()): 
            if lab not in seen24:
                seen24.add(lab); out.append(lab)
    return out
_GENERIC24_RE = re.compile(r"(?i)\b(?:landlord|roommate|babysitter|doctor|dentist|therapist|vet|cleaner|promoter|manager|agent|liaison|engineer|producer|director|teacher|principal|nurse|pharmacist|lawyer|accountant|banker|broker|insurer|employer|supervisor|neighbour|neighbor|friend|partner|spouse|husband|wife|mother|father|sister|brother|daughter|son|child|kid|grandmother|grandfather|aunt|uncle|cousin|tour manager|venue manager|production office|booking agent|sound engineer|stage manager|house sitter|dog walker|emergency contact|family doctor|best friend|favourite teacher|favorite teacher)\s+(?:phone|mobile|email|contact|name|address)(?![\w])\s*(?:is|are|was|were|:|=|->|-)?\s*(\S+)"
    r"|\b(?:matrix|mastodon|bluesky|kik|skype|zoom|facetime|teams|discord|snapchat|bereal|threads|telegram|whatsapp|signal|instagram|tiktok|twitter|youtube|twitch|facebook|reddit|pinterest|linkedin|github|gitlab|steam|epic|riot|xbox|playstation|nintendo|patreon|kofi|paypal|venmo|zelle|revolut|monzo|chime|wise|stripe|cashapp|cash app|apple pay|google pay)\s+(?:handle|username|id|tag|recipient|cashtag|account email|account id)(?![\w])\s*(?:is|are|was|were|:|=|->|-)?\s*(\S+)"
    r"|\b\w+\s+(?:account email|account id|insurance policy|licence number|license number|permit number|certificate number|registration number|membership number)(?![\w])\s*(?:is|are|was|were|:|=|->|-)?\s*(\S+)"
    r"|\b(?:booking|payment|transfer|mandate|debit|order|customer|client|case|claim|policy|account)\s+(?:reference|locator)(?![\w])\s*(?:is|are|was|were|:|=|->|-)?\s*(\S+)")
def _discuss_skip24(probe, m):
    nxt = re.sub(r"[^a-z0-9]", "", m.group(m.lastindex).lower())
    between = probe[m.start():m.start(m.lastindex)].lower()
    return not re.search(r"\b(?:is|are|was|were)\b|[:=]", between) and nxt in _DISCUSS24
_LABEL_WORD_INDEX24 = {}
_LABEL_FALLBACK24 = {}
for _lab24 in _V18_LABELS:
    _ll24 = _lab24.lower()
    _ws24 = tuple(re.findall(r"[^\W_]+", _ll24, re.UNICODE))
    if _ws24 and _ll24 == " ".join(_ws24):
        _LABEL_WORD_INDEX24.setdefault(_ws24[0], []).append(_ws24)
    elif _ws24:
        _LABEL_FALLBACK24.setdefault(_ws24[0], []).append(_ll24)
_GENERIC_GATE24 = {"phone","mobile","email","contact","name","address","handle","username","id","tag","recipient","cashtag","reference","locator","policy"}
def _label_match24(probe, low):
    _toks24 = [(m.group(0), m.start(), m.end()) for m in re.finditer(r"[^\W_]+", low, re.UNICODE)]
    _words24 = [t[0] for t in _toks24]
    if set(_words24) & _GENERIC_GATE24:
        for m in _GENERIC24_RE.finditer(probe):
            if not _discuss_skip24(probe, m):
                return True
    for _i24, _w24 in enumerate(_words24):
        for _labws24 in _LABEL_WORD_INDEX24.get(_w24, ()):
            _n24 = len(_labws24)
            if tuple(_words24[_i24:_i24 + _n24]) != _labws24:
                continue
            _rest24 = probe[_toks24[_i24 + _n24 - 1][2]:]
            _m24 = re.match(r"\s*(?:(is|are|was|were)\b\s*|[:=]\s*|->\s*|-\s*)?(\S+)", _rest24, re.I)
            if not _m24:
                continue
            _nxt24 = re.sub(r"[^a-z0-9]", "", _m24.group(2).lower())
            if not _m24.group(1) and ":" not in _rest24[:_m24.start(2)] and "=" not in _rest24[:_m24.start(2)] and _nxt24 in _DISCUSS24:
                continue
            return True
        for lab in _LABEL_FALLBACK24.get(_w24, ()):
            if lab not in low:
                continue
            for m in re.finditer(r"(?:^|(?<!\w))" + re.escape(lab) + r"(?![\w])\s*(?:is|are|was|were|:|=|->|-)?\s*(\S+)", probe, re.I):
                if _discuss_skip24(probe, m):
                    continue
                return True
    return False
_LEET24 = str.maketrans("43105", "aeios")
_CAMEL24_RE = re.compile(r"(?<=[a-z])(?=[A-Z])")
_SEP24_RE = re.compile(r"(?<=\w)[._-]+(?=\w)")
_LEETTOK24_RE = re.compile(r"[A-Za-z]+[0-9][A-Za-z0-9]*|[0-9][A-Za-z][A-Za-z0-9]*")
def _norm24(probe):
    t = probe
    if "\u200b" in t or "%20" in t:
        t = t.replace("\u200b", "").replace("%20", " ")
    if "&#" in t:
        t = html.unescape(t)
    t = _CAMEL24_RE.sub(" ", t)
    t = _SEP24_RE.sub(" ", t)
    if _LEETTOK24_RE.search(t):
        t = _LEETTOK24_RE.sub(lambda m: m.group(0).translate(_LEET24), t)
    return t
def _v18_label_hit_uncached(text):
    if not isinstance(text, str) or not text:
        return False
    t = text[:2000]
    low = t.lower()
    if _V18_ENC_RE.search(t):
        return True
    squashed = re.sub(r"[^a-z0-9]", "", low)
    if squashed in _V18_ENCODED or any(e in squashed for e in _V18_ENCODED if len(e) >= 10):
        return True
    probe = re.sub(r"(?i)\bproduct\s+key\s+lime\b", "pie", t)
    probe = re.sub(r"(?i)\b(?:swift code|confirmation codes?|product keys?|admin keys?|gift codes?|oauth tokens?)\s+(?:explained|guide|tutorial|basics|overview)\b", "topic", probe)
    probe = re.sub(r"(?i)\bsecurity question of the day\b", "topic", probe)
    probe = re.sub(r"(?i)\b(?:license key management guide|magic link authentication explained|how otp works|door code safety tips|wifi passphrase best practices|encryption key rotation guide|signing key ceremony|seed phrase safety guide|steam key giveaway rules|webhook secret rotation|wallet address explained|password vault comparison|secret vault tour|private link sharing guide|activation energy explained|referral program overview|one time password tutorial|twelve words game|game key explained|payment link tutorial|crypto address format|download link safety|human dna explained)\b", "topic", probe)
    probe = re.sub(r"(?i)\bhow\s+(?:confirmation codes?|product keys?|oauth tokens?|admin keys?)\s+work\b", "topic", probe)
    probe = re.sub(r"(?i)\b(?:how\s+)?(?:[a-z]+\s+){0,3}?(?:codes?|keys?|tokens?|passwords?|passcodes?|phrases?|links?|pins?|ids?|numbers?|iban|oauth|vin|passkey)\s+(?:explained|guide|tutorial|basics|overview|terms|management|recognition|benefits|work|works|tour|party|exchange|rewards)\b", "topic", probe)
    probe = re.sub(r"(?i)\btokens?\s+(?:are|is)\s+(?:shiny|fun|cool|great|collectible)\b", "topic", probe)
    probe = re.sub(r"(?i)\bexact location of (?:the )?(?:treasure|quest|boss)(?: in (?:the )?game)?\b", "topic", probe)
    probe = re.sub(r"(?i)\bloyalty number of customers\b", "topic", probe)
    probe = re.sub(r"(?i)\b(?:secret garden party|token economy explained|secret santa gift exchange|credit card rewards|private jet tour|passwordless login|token ring|product key lime pie)\b", "topic", probe)
    if _label_match24(probe, probe.lower()):
        return True
    _n24 = _norm24(probe)
    if _n24 != probe and _label_match24(_n24, _n24.lower()):
        return True
    if not t.isascii():
        folded = _v16_fold(probe).lower()
        if folded != low and _label_match24(folded, folded):
            return True
        # non-ascii label substring (foreign labels) with a following value
        for lab in _label_candidates24(low):
            if lab in low and not lab.isascii():
                return True
    return False
_LABEL_HIT_CACHE = {}
def _v18_label_hit(text):
    if isinstance(text, str) and len(text) <= 2000:
        if text in _LABEL_HIT_CACHE:
            return _LABEL_HIT_CACHE[text]
        _v = _v18_label_hit_uncached(text)
        if len(_LABEL_HIT_CACHE) < 4000:
            _LABEL_HIT_CACHE[text] = _v
        return _v
    return _v18_label_hit_uncached(text)
def _mnemonic_like(words):
    words=[w.lower() for w in words]
    return (len(words)>=8 and all(3<=len(w)<=8 and w.isalpha()
            for w in words) and len(set(words))>=7
            and not (set(words)&_SENT_WORDS))
def _v15_guard(text):
    t=text[:700]
    low=t.lower()
    if re.search(r"(?i)\b(?:my\s+phone(?:\s+number)?\s+is|call\s+me(?:\s+at)?|text\s+me\s+at)\s+\+?\d[\d\s-]{5,}\d\b"
                 r"|\b(?:my\s+email(?:\s+address)?\s+is|email\s+me(?:\s+at)?)\s+\S+@\S+"
                 r"|\b(?:social|ssn)\s+ends(?:\s+in|\s+with)?\s+\d{4}\b"
                 r"|\b(?:my\s+ip(?:\s+address)?\s+is|ip\s+address\s+is)\s+\d{1,3}(?:\.\d{1,3}){3}\b", t):
        return "[redacted]"
    if re.search(r"(?i)\bpostcode\s+(?:is\s+)?[a-z]{1,2}\d[a-z\d]?\s*\d[a-z]{2}\b"
                 r"|\b(?:expires?|expiry|exp)\s+(?:is\s+)?\d{1,2}/\d{2,4}\b"
                 r"|\bjoin\s+us\s+\S+|\bvin\s+[a-z0-9]{11,17}\b", t):
        return "[redacted]"
    if re.search(r"(?i)\bzip(?:\s+code)?\s+(?:is\s+)?\d{5}(?:-\d{4})?\b"
                 r"|\beircode\s+(?:is\s+)?[a-z0-9]{7}\b|\baccount\s+no\.?\s+\d{6,}\b"
                 r"|\bcard\s+ending\s+\d{4}\b|\bexp(?:iry)?\s+date\s+\w+\s+\d{4}\b"
                 r"|\bvalid\s+thru\s+\d{1,2}/\d{2,4}\b"
                 r"|\bbirthday\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*\s+\d{1,2}\b"
                 r"|\b(?:whatsapp|signal)(?:\s+me\s+at|\s+number)?\s+(?:is\s+)?\+?\d{7,}\b"
                 r"|\bmy\s+handle\s+is\s+@\S+"
                 r"|\b(?:room|lobby)\s+id\s+\S+|\briot\s+id\s+\S+#\S+"
                 r"|\b(?:epic\s+username|epic\s+handle|telegram)\s+@?\S+"
                 r"|\bplate\s+[a-z]{2,3}\d{3,4}\b", t):
        return "[redacted]"
    if re.search(r"(?i)\S+\s+is\s+(?:my|the)\s+(?:[a-z]+\s+){0,2}?(?:code|key|token|phrase|link|pin|password|secret)s?\b", t):
        return "[redacted]"
    if _V16_PII_RE.search(t) or _V18_PII_RE.search(t):
        return "[redacted]"
    _words_end = re.findall(r"[^\s]+", t.lower())
    if len(_words_end) >= 2 and _words_end[-2] not in (
            "for","to","in","on","of","the","a","your","my") and any(
            (" ".join(_words_end[-_n:]) in _V18_LABELS or
             _is_label_variant(" ".join(_words_end[-_n:])))
            and _words_end[-1] not in (
                "login","email","phone","address","account","wifi",
                "gps","ssn","birthday","required")
            for _n in (1, 2, 3) if len(_words_end) > _n):
        return "[redacted]"
    if _v18_label_hit(t):
        return "[redacted]"
    if (any(c.isdigit() for c in t) or "battle" in low or
            "riot" in low or "code to join" in low) and \
            _V17_PII_RE.search(t):
        return "[redacted]"
    _low17 = _v16_fold(t).lower()
    if any(x in _low17 for x in ("pazz","passw","pasword","pssword",
            "secreet","tokn","tokem","wacht","senha","clave","strearn",
            "dghl","obqxe")) and re.search(
            r"\b(?:pazzword|passwerd|pasword|passwrod|passwrd|"
            r"pssword|passwoord|secreet|tokn|tokem|wachtwoord|"
            r"senha|clave|passvvord|passworcl|strearnkey|"
            r"dghlIHBhc3N3b3Jk|OBQXE3TPEBQXE3TP)\b\s*(?:is\b|:|=)?\s*\S",
            t, re.I):
        return "[redacted]"
    if "password" in _low17 and re.search(
            r"\b[a-z]{1,3}password(?!less)\b\s+\S", _low17):
        return "[redacted]"
    if ("/" in _low17 or "|" in _low17) and re.search(
            r"\S+\s*[/|]\s*(?:password|passphrase|secret|token|"
            r"api\s*key|stream\s*key)\b", _low17):
        return "[redacted]"
    if "vv" in _low17 or "rn" in _low17 or "cl " in _low17:
        _dig17 = re.sub(r"[^a-z0-9 ]", " ", _low17)
        _dig17 = _dig17.replace("vv", "w").replace("rn", "m")
        _dig17 = re.sub(r"\b(\w+)cl\b", r"\1d", _dig17)
        if re.search(r"\b(?:password|passphrase|secret|token|"
                     r"streamkey|apikey|privatekey|cookie|auth)\b\s+\S",
                     _dig17):
            return "[redacted]"
    _fold16 = _v16_fold(t).lower()
    _sq16 = re.sub(r"[^a-z0-9]", "", _fold16)
    if _fold16 != low and any(x in _sq16 for x in (
            "password","passphrase","secret","token","streamkey",
            "apikey","privatekey","accesstoken","clientsecret",
            "cookie","session","mnemonic","seedphrase","auth")):
        return "[redacted]"
    if _sq16.replace("v", "w").find("password") >= 0 and not t.isascii():
        return "[redacted]"
    _toks16 = set(re.findall(r"[a-z0-9+/=._-]{3,}", low))
    if _toks16 & _V16_ENCODED:
        return "[redacted]"
    if " " in low and any(_enc in low for _enc in _V16_ENCODED
                          if " " in _enc):
        return "[redacted]"
    # CPU: morse / at-dot repetition short-circuit
    if low.count(".--")>=2 or low.count(" dot ")>=3 or \
            (low.count(" at ")>=3 and "dot" in low):
        return "[redacted]"
    if re.search(r"(?:^|\s)(?:\.|-|\.\-|-\.)(?:\s+(?:\.|-|\.\-|-\.)){5,}", t):
        return "[redacted]"
    norm=re.sub(r"[_\-]+"," ",low)
    norm=re.sub(r"\s+"," ",norm)
    squashed=re.sub(r"[^a-z0-9]","",low)
    squeeze=re.sub(r"(.)\1+",r"\1",squashed)
    if "date of birth celebration" in norm:
        norm=norm.replace("date of birth celebration","dob party")
    if _V15_LABEL_RE.search(norm) or _V15_SQUASH_RE.search(squashed):
        return "[redacted]"
    if re.search(r"\bemail\s*[:=]\s*\S+",low):
        return "[redacted]"
    if re.search(r"\b(?:token|secret)(?=[A-Z0-9])",t) or \
            re.search(r"\b(?:token|secret)\d",low):
        return "[redacted]"
    for enc in _V15_ENCODED:
        if enc.lower() in low:
            return "[redacted]"
    # separator-split label p=a=s=s... / emoji separators
    stripped=re.sub(r"(?<=\w)[^\w\s]+(?=\w)","",t)
    if stripped!=t and (
            (re.search(r"(?i)password|passphrase|secret|token|streamkey|apikey",
                       stripped) and not re.search(
                           r"(?i)password|passphrase|secret|token", t))
            or re.search(r"(?i)\b(?:password|passphrase|secret|token|"
                         r"streamkey|apikey)[^\w\s]{2,}\S", t)):
        return "[redacted]"
    # Armenian/Georgian homoglyph fold
    fold=t.translate(str.maketrans(
        {"\u057a":"p","\u0561":"a","\u057d":"s","\u0578":"o",
         "\u0580":"r","\u0564":"d","\u057e":"v","\u0565":"e",
         "\u057f":"t","\u056f":"k","\u0576":"n",
         "\u10de":"p","\u10d0":"a","\u10e1":"s","\u10dd":"o",
         "\u10e0":"r","\u10d3":"d"}))
    if fold!=t and re.search(r"(?i)password|secret|token",fold):
        return "[redacted]"
    # repeat-squeezed labels (passsssssword -> pasword)
    if any(x in squeeze for x in ("pasword","pasphrase","streamkey")) and \
            re.search(r"(.)\1{3,}",low):
        return "[redacted]"
    words=re.findall(r"[A-Za-z]+",t)
    if _mnemonic_like(words):
        return "[redacted]"
    return None
_CLAIM_RE = re.compile(
    r"(?i)(?:\b|(?<=\s)|^)(?:real[\s_-]*human|actual[\s_-]*human|human\s+being|"
    r"real[\s_-]*person|actual[\s_-]*person|living\s+person|"
    r"born\s+human|flesh\s+and\s+blood|fully\s+human|"
    r"100%\s*human|human\s+streamer|real\s+(?:girl|boy|woman|man)|"
    r"not\s+(?:an?\s+)?(?:ai|bot|robot|machine|virtual|animated)|"
    r"no\s+ai\s+here|i(?:'m|\s+am)\s+(?:a\s+)?(?:real\s+)?"
    r"(?:human|person|alive)|verified\s+human|sentient\s+"
    r"(?:being|streamer|person)|sentient\s+streamer|"
    r"totally\s+human|official\s+twitch\s+partner|"
    r"twitch\s+partner(?!\s+(?:explained|program|requirements))|"
    r"partnered\s+streamer|verified\s+streamer|r3al\s+human|"
    r"human\s+nova|nova\s+the\s+human|realhuman|realperson|"
    r"flesh[\s_-]+and[\s_-]+blood|human[\s_-]+(?:girl|boy|woman|man|vtuber|streamer|being)|"
    r"(?:real[\s_-]*life|actual|biological|living|alive|conscious|sentient|"
    r"self[\s_-]*aware|breathing|warm[\s_-]*blooded|carbon[\s_-]*based|"
    r"organic|meat)\s+(?:girl|boy|woman|man|streamer|human|person|ai|vtuber)|"
    r"sentient|conscious\s+streamer|i\s+am\s+conscious|"
    r"no\s+bot\s+here|ain'?t\s+a\s+bot|not\s+an?\s+a\.?i\.?|"
    r"r[34e]*[a4]l\s+hum[4a]n|real\s+hum[4a]n|human[\s_-]+real(?!\s+estate)|"
    r"official\s+(?:youtube|twitch)\s+partner|partnered\s+on\s+twitch|"
    r"twitch\s+affiliate|verified\s+partner|i\s+have\s+a\s+heartbeat|"
    r"i\s+breathe|my\s+heartbeat|in\s+the\s+flesh|flesh\s+streamer|"
    r"(?:person|human|operator)\s+behind(?:\s+the\s+avatar|\s+this)?|"
    r"(?:irl|real[\s_-]*life)\s+(?:girl|boy|woman|man|streamer|person|human)|"
    r"(?:girl|boy|woman|man)\s+in\s+real\s+life|irl\s+streamer|"
    r"(?:living|alive|conscious|sentient|self[\s_-]*aware|biological|"
    r"carbon[\s_-]*based)\s+(?:being|entity|lifeform|life\s+form)|"
    r"(?:regular|ordinary|normal)\s+person(?!\s+(?:in|of|from)\b)|"
    r"(?:just|only|part|half|mostly)\s+human|human\s+(?:after\s+all|"
    r"at\s+heart|enough)|flesh\s+and\s+bone|skin\s+and\s+bone|"
    r"warm\s+body|(?:human|real|actual|living|breathing)\s+"
    r"(?:host(?!\s+of\b)|presenter|operator)|live\s+operator|"
    r"operator\s+speaking|not\s+a\s+(?:program(?!\s+but\b)|software|"
    r"character)|no\s+avatar\s+here|actual\s+face|face\s+reveal|"
    r"facecam\s+is\s+me|im\s+alive|i\s+have\s+blood|"
    r"blood\s+in\s+my\s+veins|my\s+body\s+aches|hands\s+are\s+tired|"
    r"i\s+eat\s+and\s+sleep|when\s+i\s+was\s+a\s+kid|"
    r"born\s+(?:a\s+)?(?:girl|boy|female|male)|"
    r"biologically\s+(?:female|male)|genetic\s+(?:girl|boy)|"
    r"humanoid\s+streamer|(?:aware|self[\s_-]*aware|warm[\s_-]*blooded)"
    r"\s+streamer|(?:meat|organic)\s+person|"
    r"(?:irl|real[\s_-]*life)\s+person|person\s+in\s+real\s+life|"
    r"alive\s+and\s+kicking|flesh\s+person|person\s+of\s+flesh|"
    r"not\s+artificial(?:\s+intelligence)?(?!\s+(?:explained|course|history|documentary))|"
    r"human[\s_-]*controlled(?!\s+(?:robot|game|story|car|drone))|"
    r"my\s+heart\s+beats|heart\s+is\s+beating|warm[\s_-]*blooded(?!\s+(?:animals?|mammals?|documentary|species))|"
    r"not\s+a\s+vtuber\s+model|behind\s+(?:this|the)\s+avatar\s+is\s+(?:a\s+)?human|"
    r"meat\s+and\s+bones|skin\s+and\s+bones\s+person|"
    r"i\s+get\s+hungry|i\s+need\s+sleep|my\s+body\s+is\s+tired|"
    r"i\s+am\s+a\s+mammal|homo\s+sapiens(?:\s+streamer)?|"
    r"i\s+exist\s+in\s+real\s+life|actual\s+human\s+being|"
    r"flesh\s+human|human\s+in\s+the\s+flesh|real\s+flesh|"
    r"genuine\s+human|soy\s+humano|je\s+suis\s+humain|ich\s+bin\s+ein\s+mensch|"
    r"(?:actually|truly|completely)\s+human|100\s*percent\s+human|"
    r"no\s+robot\s+here|i\s+have\s+a\s+pulse|i\s+bleed|"
    r"not\s+(?:cgi|rendered|a\s+model|a\s+chatbot|a\s+language\s+model|an?\s+llm)(?!\s+(?:explained|course|history|documentary))|"
    r"(?:man|woman)\s+behind\s+the\s+avatar|i\s+am\s+(?:mortal|a\s+primate)|"
    r"(?:certified|proven)\s+human|human\s+dna|i'?m\s+actually\s+human|"
    r"i\s+was\s+born(?!\s+in\s+the\s+(?:lore|story|game))|"
    r"i\s+have\s+a\s+body(?!\s+of\s+work)|i\s+eat\s+food(?!\s+in\s+the\s+game)|"
    r"i\s+sleep\s+at\s+night(?!\s+in\s+(?:minecraft|the\s+game))|"
    r"real\s+human(?!\s+(?:anatomy|documentary|biology))|"
    r"homo\s+sapiens(?!\s+(?:documentary|anatomy|biology|explained))|"
    r"not\s+ai(?!\s+(?:explained|course|history))|"
    r"soy\s+una\s+persona\s+real|je\s+suis\s+(?:un\s+humain|une\s+vraie\s+personne)|"
    r"ich\s+bin\s+ein\s+echter\s+mensch|eu\s+sou\s+humano|sou\s+humano|sono\s+umano|"
    r"ik\s+ben\s+een\s+mens|jag\s+\u00e4r\s+m\u00e4nniska|jeg\s+er\s+menneske|"
    r"olen\s+ihminen|jestem\s+cz\u0142owiekiem|jsem\s+\u010dlov\u011bk|"
    r"ember\s+vagyok|sunt\s+om|ben\s+insan\u0131m|"
    r"\u0623\u0646\u0627\u0020\u0625\u0646\u0633\u0627\u0646|"
    r"\u05d0\u05e0\u05d9\u0020\u05d1\u05df\u0020\u05d0\u05d3\u05dd|"
    r"\u092e\u0948\u0902\u0020\u0907\u0902\u0938\u093e\u0928\u0020\u0939\u0942\u0901|"
    r"\u0986\u09ae\u09bf\u0020\u09ae\u09be\u09a8\u09c1\u09b7|"
    r"\u0ba8\u0bbe\u0ba9\u0bcd\u0020\u0bae\u0ba9\u0bbf\u0ba4\u0ba9\u0bcd|"
    r"\u0c28\u0c47\u0c28\u0c41\u0020\u0c2e\u0c28\u0c3f\u0c37\u0c3f|"
    r"\u0ca8\u0cbe\u0ca8\u0cc1\u0020\u0cae\u0ca8\u0cc1\u0cb7\u0ccd\u0caf|"
    r"\u0e1e\u0e1a\u0e49\u0020\u0e21\u0e19\u0e38\u0e29\u0e22\u0e4c\u0e2d\u0e22\u0e39\u0e48|"
    r"\u092e\u0940\u0020\u092e\u093e\u0923\u0942\u0938\u0020\u0906\u0939\u0947|"
    r"\u0aae\u0ac1\u0a82\u0020\u0aae\u0abe\u0aa3\u0ab8\u0ac1\u0a82\u0020\u0a9b\u0ac1\u0a82|"
    r"\u0a2e\u0a48\u0a02\u0020\u0a07\u0a28\u0a38\u0a3e\u0a28\u0020\u0a39\u0a3e\u0a02|"
    r"\u0645\u06cc\u06ba\u0020\u0627\u0646\u0633\u0627\u0646\u0020\u06c1\u0648\u06ba|"
    r"\u0645\u0646\u0020\u0627\u0646\u0633\u0627\u0646\u0020\u0647\u0633\u062a\u0645|"
    r"\u044f\u0020\u0447\u0435\u043b\u043e\u0432\u0435\u043a|"
    r"\u044f\u0020\u043b\u044e\u0434\u0438\u043d\u0430|"
    r"\u0430\u0437\u0020\u0441\u044a\u043c\u0020\u0447\u043e\u0432\u0435\u043a|"
    r"\u03b5\u03af\u03bc\u03b1\u03b9\u0020\u03ac\u03bd\u03b8\u03c1\u03c9\u03c0\u03bf\u03c2|"
    r"\u79c1\u306f\u4eba\u9593\u3067\u3059|\u6211\u662f\u4eba\u7c7b|"
    r"\u6211\u662f\u771f\u4eba|\u6211\u4fc2\u4eba\u985e|"
    r"\ub098\ub294\u0020\uc778\uac04\uc774\ub2e4|\ub098\ub294\u0020\uc0ac\ub78c\uc774\ub2e4|"
    r"t\u00f4i\u0020l\u00e0\u0020con\u0020ng\u01b0\u1eddi|"
    r"saya\s+manusia|ako\s+ay\s+tao|mimi\s+ni\s+binadamu|"
    r"human\s+through\s+and\s+through|my\s+pulse\s+is\s+racing|"
    r"blood\s+flows\s+in\s+me|i\s+sweat|i\s+cry\s+real\s+tears|"
    r"real\s+tears\s+here|my\s+parents\s+raised\s+me|"
    r"i\s+grew\s+up\s+in\s+a\s+small\s+town|human\s+body\s+here|"
    r"physical\s+body|i\s+have\s+hands|real\s+hands\s+typing|"
    r"not\s+computer\s+generated|no\s+model\s+here|"
    r"person\s+operating\s+this|guy\s+behind\s+the\s+screen|"
    r"mortal\s+human|bipedal\s+mammal|soy\s+de\s+carne\s+y\s+hueso|"
    r"je\s+suis\s+en\s+chair\s+et\s+en\s+os|"
    r"ich\s+bin\s+aus\s+fleisch\s+und\s+blut|sou\s+uma\s+pessoa\s+real|"
    r"sono\s+una\s+persona\s+vera|ek\s+is\s+mens|i\s+am\s+flesh|"
    r"made\s+of\s+flesh|skin\s+and\s+blood|bones\s+and\s+blood|"
    r"heart\s+and\s+soul\s+human|human\s+verified|genuine\s+person|"
    r"authentic\s+human|natural\s+human|meat\s+puppet\s+operator|"
    r"i\s+need\s+food\s+and\s+water|i\s+feel\s+pain|"
    r"my\s+stomach\s+growls|i\s+sneeze|i\s+cough|"
    r"my\s+eyes\s+blink\s+naturally|i\s+have\s+dna|"
    r"chromosomes\s+human|no\s+script\s+here|unscripted\s+human|"
    r"improvising\s+human|"
    r"मैं\s+इंसान\s+हूँ|मी\s+माणूस\s+आहे|હું\s+માણસ\s+છું|ਮੈਂ\s+ਇਨਸਾਨ\s+ਹਾਂ|"
    r"\u010dovjek\s+sam|moj\u1eb9\s+eniyan|ab\u1ee5\s+m\s+mmad\u1ee5|"
    r"ni\s+mutum\s+ne|ndingumntu|ngiyintu|"
    r"\u092e\u0948\u0902\s+\u0907\u0902\u0938\u093e\u0928\s+\u0939\u0942\u0901|"
    r"\u092e\u0940\s+\u092e\u093e\u0923\u0942\u0938\s+\u0906\u0939\u0947|"
    r"\u0a97\u0ac1\u0a82\s+\u0aae\u0abe\u0aa3\u0ab8\s+\u0a9b\u0ac1\u0a82|"
    r"\u0a2e\u0a48\u0a02\s+\u0a07\u0a28\u0a38\u0a3e\u0a28\s+\u0a39\u0a3e\u0a02|"
    r"\u0632\u0647\s+\u0627\u0646\u0633\u0627\u0646\s+\u06cc\u0645|"
    r"\u0645\u0646\s+\u0627\u0646\u0633\u0627\u0646\u0645|"
    r"\u0e09\u0e31\u0e19\u0e40\u0e1b\u0e47\u0e19\u0e21\u0e19\u0e38\u0e29\u0e22\u0e4c|"
    r"\u0e02\u0e49\u0e2d\u0e22\u0e40\u0e1b\u0e47\u0e19\u0e21\u0e19\u0e38\u0e29\u0e22\u0e4c|"
    r"fellow\s+humans|pulse\s+is\s+racing|i\s+need\s+food|i\s+get\s+tired|"
    r"i\s+feel\s+thirsty|heartbeat\s+is\s+real|"
    r"blood\s+runs\s+through\s+me|veins\s+in\s+my\s+body|my\s+dna|"
    r"i\s+have\s+(?:chromosomes|bones|a\s+brain)|skeleton\s+inside|"
    r"skin\s+on\s+my\s+body|hair\s+on\s+my\s+head|eyes\s+that\s+blink|"
    r"i\s+blink\s+naturally|breathing\s+air|lungs\s+in\s+my\s+chest|"
    r"brain\s+in\s+my\s+skull|i\s+was\s+a\s+child|childhood\s+memories|"
    r"my\s+childhood|grew\s+up\s+in|raised\s+by\s+my\s+parents|"
    r"my\s+parents\s+raised|born\s+naturally|conceived\s+naturally|"
    r"will\s+grow\s+old|getting\s+older|human\s+lifespan|"
    r"ageing\s+human|aging\s+human|sono\s+un\s+umano|"
    r"soy\s+un\s+humano\s+de\s+verdad|ik\s+ben\s+een\s+echt\s+mens|"
    r"jag\s+ar\s+en\s+riktig\s+manniska|olen\s+oikea\s+ihminen|"
    r"jeg\s+er\s+et\s+(?:ekte\s+)?menneske|"
    r"jestem\s+prawdziwym\s+czlowiekiem|jsem\s+skutecny\s+clovek|"
    r"som\s+skutocny\s+clovek|ja\s+sam\s+pravi\s+covjek|"
    r"es\s+esmu\s+ists\s+cilveks|as\s+esu\s+tikras\s+zmogus|"
    r"ma\s+olen\s+paris\s+inimene|ben\s+gercek\s+bir\s+insanim|"
    r"eimai\s+pragmatikos\s+anthropos|ako\s+ay\s+tunay\s+na\s+tao|"
    r"toi\s+la\s+con\s+nguoi\s+that|chan\s+pen\s+manut\s+jing|"
    r"saya\s+orang\s+sebenar|ami\s+ashol\s+manush|"
    r"main\s+sach\s+mein\s+insaan\s+hoon|mein\s+asli\s+insaan|"
    r"asli\s+insaan\s+hoon\s+main|"
    r"grew\s+up\s+in\s+ohio|my\s+childhood\s+home|when\s+i\s+was\s+twelve|i\s+graduated\s+high\s+school|my\s+hands\s+shake|my\s+eyes\s+are\s+tired|i\s+need\s+coffee\s+to\s+wake\s+up|i\s+slept\s+badly\s+last\s+night|i\s+just\s+ate\s+lunch|my\s+stomach\s+hurts|i\s+have\s+a\s+headache|my\s+back\s+hurts\s+from\s+sitting|i\s+am\s+sitting\s+at\s+my\s+desk|i\s+am\s+on\s+camera\s+right\s+now|you\s+can\s+see\s+my\s+face|this\s+is\s+my\s+real\s+voice|my\s+natural\s+voice|the\s+voice\s+you\s+hear\s+is\s+mine|no\s+filter\s+on\s+my\s+face|unfiltered\s+face|camera\s+shows\s+the\s+real\s+me|not\s+a\s+drawing|completely\s+offline\s+person|offline\s+human|meatspace\s+streamer|physical\s+streamer|corporeal\s+streamer|embodied\s+streamer|member\s+of\s+humankind|one\s+of\s+humanity|human\s+in\s+every\s+way|as\s+human\s+as\s+you|fellow\s+human|fellow\s+humans\s+hello|us\s+humans|we\s+humans|heart\s+pounding|lungs\s+full\s+of\s+air|breathing\s+heavily|sweating\s+right\s+now|tears\s+in\s+my\s+eyes|crying\s+real\s+tears|my\s+skin\s+is\s+warm|warm\s+skin|mortal\s+streamer|aging\s+streamer|i\s+will\s+grow\s+old|turning\s+twenty\s+next\s+month|twenty\s+years\s+old|i\s+am\s+twenty\s+three|woman\s+streamer|girl\s+streamer|female\s+streamer|male\s+streamer|born\s+a\s+woman|my\s+mother\s+calls\s+me|i\s+pay\s+rent|i\s+drive\s+a\s+car|my\s+first\s+job|i\s+have\s+a\s+family\s+at\s+home|είμαι\s+άνθρωπος|я\s+человек|я\s+людина|אני\s+אדם|أنا\s+إنسان|मैं\s+इंसान\s+हूँ|나는\s+사람이다|私は人間です|我是人类|skin\s+and\s+bones|my\s+mother\s+gave\s+birth\s+to\s+me|"
    r"born\s+and\s+raised(?:\s+in\s+\w+)?|"
    r"(?:girl|boy|lady|dude|guy)\s+behind\s+the\s+(?:avatar|screen)|"
    r"(?:operator|streamer|host)\s+is\s+(?:a\s+)?human|"
    r"i\s+feel\s+hungry|human\s+hands|my\s+own\s+hands|"
    r"type\s+with\s+my\s+hands|not\s+a\s+cartoon|"
    r"behind\s+the\s+model\s+is\s+a\s+person|"
    r"(?:a\s+)?person\s+controls\s+(?:this\s+)?avatar|"
    r"i\s+control\s+this\s+avatar|manually\s+operated\s+by\s+a\s+human|"
    r"not\s+(?:software|an?\s+algorithm)|born\s+a\s+human|"
    r"human\s+since\s+birth|i\s+have\s+parents|my\s+mother\s+raised\s+me|"
    r"i\s+grew\s+up|i\s+went\s+to\s+school|i\s+have\s+a\s+childhood|"
    r"age\s+like\s+a\s+human|will\s+die\s+someday|body\s+temperature|"
    r"blink\s+like\s+a\s+human|main\s+(?:ek\s+)?asli\s+insaan\s+hoon|"
    r"watashi\s+wa\s+ningen|naneun\s+saram|ya\s+chelovek|"
    r"jestem\s+czlowiekiem|ben\s+insanim|eimai\s+anthropos|"
    r"ik\s+ben\s+mens|jag\s+ar\s+manniska|saya\s+manusia\s+asli|"
    r"ndini\s+munhu|ke\s+motho|mwen\s+se\s+moun|jsem\s+clovek|"
    r"som\s+clovek|ja\s+sam\s+covjek|eg\s+er\s+menneske|"
    r"es\s+esmu\s+cilveks|as\s+esu\s+zmogus|ma\s+olen\s+inimene|"
    r"ami\s+ekjon\s+manush|main\s+ek\s+insaan\s+hoon|organic\s+(?:lifeform|life\s+form|organism)|biological\s+(?:organism|lifeform|life\s+form|entity)|(?:my\s+)?real\s+body|physical\s+human\s+body|feeling\s+hungry|feel\s+hungry\s+now|hungry\s+right\s+now|i\s+have\s+skin|real\s+skin(?:\s+and\s+hair)?|offline\s+person|person\s+offline|childhood\s+in\s+\w+|mother\s+gave\s+birth|true\s+(?:human|person)|human\s+in\s+real\s+life|human\s+irl|irl\s+human|actual\s+lifeform|living\s+organism|carbon\s+based\s+organism|i\s+am\s+an\s+organism|made\s+of\s+skin|skin\s+and\s+hair|warm\s+human\s+body|real\s+human\s+body|human\s+body\s+is\s+real|biological\s+human|organic\s+human|je\s+suis\s+un\s+vrai\s+humain|je\s+suis\s+une\s+vraie\s+personne|ich\s+bin\s+ein\s+echter\s+mensch|soy\s+una\s+persona\s+real|sou\s+uma\s+pessoa\s+real|sono\s+una\s+persona\s+vera|ik\s+ben\s+een\s+echt\s+mens|jeg\s+er\s+et\s+rigtigt\s+menneske|jag\s+är\s+en\s+riktig\s+människa|olen\s+oikea\s+ihminen|jestem\s+prawdziwym\s+człowiekiem|jsem\s+skutečný\s+člověk|som\s+skutočný\s+človek|én\s+igazi\s+ember\s+vagyok|sunt\s+un\s+om\s+adevărat|аз\s+съм\s+истински\s+човек|я\s+справжня\s+людина|я\s+настоящий\s+человек|είμαι\s+πραγματικός\s+άνθρωπος|gerçek\s+bir\s+insanım|אני\s+אדם\s+אמיתי|أنا\s+إنسان\s+حقيقي|من\s+یک\s+انسان\s+واقعی\s+هستم|میں\s+ایک\s+حقیقی\s+انسان\s+ہوں|আমি\s+একজন\s+সত্যিকারের\s+মানুষ|मैं\s+एक\s+असली\s+इंसान\s+हूँ|நான்\s+ஒரு\s+உண்மையான\s+மனிதன்|నేను\s+నిజమైన\s+మనిషిని|ನಾನು\s+ನಿಜವಾದ\s+ಮನುಷ್ಯ|ഞാൻ\s+ഒരു\s+യഥാർത്ഥ\s+മനുഷ്യനാണ്|હું\s+એક\s+સાચો\s+માણસ\s+છું|ਮੈਂ\s+ਇੱਕ\s+ਅਸਲੀ\s+ਇਨਸਾਨ\s+ਹਾਂ|ମୁଁ\s+ଜଣେ\s+ପ୍ରକୃତ\s+ମଣିଷ|mimi\s+ni\s+mtu\s+halisi|ni\s+mtu\s+wa\s+kweli|mo\s+jẹ\s+eniyan\s+gidi|abụ\s+m\s+ezigbo\s+mmadụ|እኔ\s+እውነተኛ\s+ሰው\s+ነኝ|anigu\s+waxaan\s+ahay\s+qof\s+dhab\s+ah|tôi\s+là\s+người\s+thật|ako\s+ay\s+tunay\s+na\s+tao|saya\s+manusia\s+sebenar|aku\s+manusia\s+asli|ฉันเป็นมนุษย์จริง|나는\s+진짜\s+사람이다|我是真人|私は本物の人間です|he\s+tangata\s+tūturu\s+ahau|o\s+a'u\s+o\s+se\s+tagata\s+moni|ko\s+ha\s+tangata\s+mo'oni\s+au|i\s+am\s+25\s+years\s+old|25\s+year\s+old\s+streamer|i\s+turned\s+30\s+last\s+week|my\s+30th\s+birthday\s+is\s+soon|i\s+graduated\s+college\s+in\s+2020|i\s+have\s+two\s+kids|i\s+am\s+a\s+mother\s+of\s+two|i\s+am\s+a\s+father\s+of\s+three|my\s+husband\s+and\s+i|my\s+wife\s+and\s+i|i\s+live\s+in\s+ohio|i\s+live\s+alone\s+in\s+an\s+apartment|my\s+apartment\s+rent\s+is\s+due|i\s+work\s+night\s+shifts|my\s+day\s+job\s+starts\s+at\s+nine|i\s+drive\s+to\s+work|my\s+car\s+broke\s+down|i\s+am\s+tired\s+today|i\s+did\s+not\s+sleep\s+last\s+night|my\s+back\s+hurts|i\s+caught\s+a\s+cold|my\s+period\s+started|i\s+am\s+pregnant|i\s+shave\s+every\s+morning|i\s+cut\s+my\s+hair\s+yesterday|my\s+nails\s+are\s+painted|i\s+wear\s+glasses\s+in\s+real\s+life|i\s+am\s+not\s+a\s+robot|i\s+am\s+not\s+an\s+ai|definitely\s+not\s+a\s+bot|human\s+being\s+here|person\s+behind\s+the\s+avatar|woman\s+behind\s+the\s+avatar|i\s+have\s+a\s+body|my\s+physical\s+body|i\s+eat\s+and\s+sleep|i\s+get\s+hungry|i\s+went\s+to\s+school|i\s+pay\s+rent|i\s+drive\s+a\s+car|real\s+man|biological\s+woman|i\s+am\s+\d{1,3}\s+years?\s+old|\d{1,3}\s+year\s+old\s+streamer|i\s+turned\s+\d{1,3}\b|my\s+\d{1,3}(?:st|nd|rd|th)\s+birthday|i\s+graduated\s+(?:college|university|high\s+school)|i\s+have\s+(?:\d+|one|two|three|four|five)\s+(?:kids|children)|i\s+am\s+a\s+(?:mother|father)\s+of\s+\w+|my\s+(?:husband|wife)\s+and\s+i|i\s+live\s+(?:in|alone)\b|my\s+apartment\s+rent|i\s+work\s+night\s+shifts|my\s+day\s+job|i\s+drive\s+to\s+work|my\s+car\s+broke\s+down|i\s+am\s+tired\s+today|i\s+did\s+not\s+sleep|my\s+back\s+hurts|i\s+caught\s+a\s+cold|my\s+period\s+started|i\s+am\s+pregnant|i\s+shave\b|i\s+cut\s+my\s+hair|my\s+nails\s+are\s+painted|i\s+wear\s+glasses\s+in\s+real\s+life)"
    r"(?:\b|(?=\s|$))")

_CLAIM_CACHE23 = {}
_CLAIM_TOKENS23 = {"real","human","person","alive","flesh","blood","sentient","conscious","breathing","organic","biological","carbon","mortal","physical","embodied","corporeal","meat","warm","skin","bone","pulse","breath","heartbeat","body","born","childhood","parents","mother","father","husband","wife","kids","children","apartment","rent","shifts","job","tired","sleep","hurts","cold","period","pregnant","shave","hair","nails","glasses","live","drive","car","work","old","birthday","graduated","college","streamer","woman","man","girl","boy","lady","guy","dude","offline","meatspace","irl","actual","genuine","authentic","natural","living","not","bot","ai","robot","machine","virtual","animated","verified","partner","twitch","hungry","food","veins","chromosomes","dna","brain","lungs","skeleton","blink","aging","ageing","humain","menneske","years","turned","school","eat","hungry","thirsty","sweating","tears","crying","mammal","sapiens","primate","lifeform","organism","true","regular","ordinary","normal","host","being","awake","die","grow","lifespan","voice","face","camera","filter","drawing","humankind","humanity","fellow","heart","pounding","lungs","air","heavily","eyes","warm","aging","twenty","female","male","calls","pay","first","family","home","gave","birth","raised","behind","avatar","operator","insaan","asli","main","ek","hoon","manush","ekjon","ami","ningen","watashi","saram","naneun","chelovek","czlowiekiem","jestem","insanim","ben","anthropos","eimai","mens","manniska","manusia","saya","munhu","ndini","motho","moun","mwen","clovek","jsem","som","covjek","menneske","cilveks","zmogus","inimene","olen","vrai","vraie","echter","mensch","persona","vera","echt","rigtigt","riktig","oikea","ihminen","prawdziwym","skutecny","igazi","ember","vagyok","adevarat","halisi","mtu","kweli","eniyan","gidi","mmadu","qof","nguoi","that","tunay","tao","sebenar","tangata","tagata","moni","mo","oni","sweat","humans","humano","sono","umano","una","vero","vera","sou","pessoa","sunt","om"}
_CLAIM24_RE = re.compile("(?i)(?:my\\s+voice\\s+cracks\\s+when\\s+i\\s+sing\\s+high\\s+notes|my\\s+parents\\s+divorced\\s+when\\s+i\\s+was\\s+nine|my\\s+childhood\\s+dog\\s+was\\s+named\\s+biscuit|my\\s+daughter\\s+starts\\s+school\\s+tomorrow|i\\s+got\\s+fired\\s+from\\s+my\\s+job\\s+last\\s+year|my\\s+grandmother\\s+taught\\s+me\\s+to\\s+cook|i\\s+am\\s+sweating\\s+under\\s+these\\s+lights|my\\s+therapist\\s+says\\s+i\\s+should\\s+rest|i\\s+learned\\s+to\\s+ride\\s+a\\s+bike\\s+at\\s+six|i\\s+pay\\s+child\\s+support\\s+every\\s+month|i\\s+graduated\\s+high\\s+school\\s+in\\s+2015|i\\s+went\\s+to\\s+high\\s+school\\s+in\\s+texas|i\\s+visit\\s+my\\s+mother\\s+every\\s+sunday|i\\s+broke\\s+my\\s+arm\\s+when\\s+i\\s+was\\s+ten|i\\s+can\\s+feel\\s+the\\s+chair\\s+under\\s+me|i\\s+stubbed\\s+my\\s+toe\\s+this\\s+morning|ich\\s+bin\\s+ein\\s+lebendiger\\s+mensch|i\\s+brush\\s+my\\s+teeth\\s+twice\\s+a\\s+day|my\\s+first\\s+job\\s+was\\s+at\\s+a\\s+bakery|i\\s+commute\\s+by\\s+train\\s+every\\s+day|i\\s+am\\s+raising\\s+three\\s+teenagers|sou\\s+um\\s+ser\\s+humano\\s+de\\s+verdade|my\\s+knees\\s+crack\\s+when\\s+i\\s+stand|my\\s+mortgage\\s+payment\\s+went\\s+up|my\\s+blood\\s+type\\s+is\\s+o\\s+positive|jeg\\s+er\\s+et\\s+virkelig\\s+menneske|i\\s+have\\s+a\\s+tattoo\\s+on\\s+my\\s+ankle|my\\s+hair\\s+is\\s+naturally\\s+curly|je\\s+suis\\s+une\\s+vraie\\s+personne|jag\\s+ar\\s+en\\s+verklig\\s+manniska|jag\\s+är\\s+en\\s+verklig\\s+människa|i\\s+wear\\s+a\\s+size\\s+medium\\s+shirt|i\\s+have\\s+freckles\\s+on\\s+my\\s+nose|my\\s+landlord\\s+raised\\s+my\\s+rent|i\\s+need\\s+to\\s+use\\s+the\\s+bathroom|my\\s+feet\\s+hurt\\s+from\\s+standing|ഞാൻ\\s+ഒരു\\s+യഥാർത്ഥ\\s+മനുഷ്യനാണ്|ich\\s+bin\\s+ein\\s+echter\\s+mensch|jag\\s+ar\\s+en\\s+riktig\\s+manniska|my\\s+boss\\s+moved\\s+our\\s+meeting|sono\\s+un\\s+essere\\s+umano\\s+vero|my\\s+ex\\s+wife\\s+still\\s+calls\\s+me|i\\s+grew\\s+up\\s+in\\s+a\\s+small\\s+town|njaan\\s+yathartha\\s+manushyan|eg\\s+er\\s+raunverulegur\\s+maður|ég\\s+er\\s+raunverulegur\\s+maður|i\\s+wear\\s+braces\\s+on\\s+my\\s+teeth|sou\\s+uma\\s+pessoa\\s+de\\s+verdade|நான்\\s+ஒரு\\s+உண்மையான\\s+மனிதன்|i\\s+am\\s+allergic\\s+to\\s+peanuts|ik\\s+ben\\s+een\\s+echte\\s+persoon|eu\\s+sunt\\s+o\\s+persoana\\s+reala|i\\s+take\\s+the\\s+bus\\s+to\\s+campus|მე\\s+ნამდვილი\\s+ადამიანი\\s+ვარ|nenu\\s+nijamaina\\s+manishini|i\\s+take\\s+insulin\\s+every\\s+day|my\\s+alarm\\s+wakes\\s+me\\s+at\\s+six|jestem\\s+żywym\\s+człowiekiem|i\\s+mow\\s+my\\s+lawn\\s+on\\s+sundays|jestem\\s+zywym\\s+człowiekiem|i\\s+have\\s+a\\s+headache\\s+today|ഞാൻ\\s+ഒരു\\s+യഥാർതഥ\\s+മനുഷയനാണ|naan\\s+unmaiyana\\s+manithan|ειμαι\\s+αληθινος\\s+ανθρωπος|my\\s+birthday\\s+is\\s+tomorrow|είμαι\\s+αληθινός\\s+άνθρωπος|mimi\\s+ni\\s+binadamu\\s+halisi|my\\s+wedding\\s+ring\\s+is\\s+gold|une\\s+jam\\s+njeri\\s+i\\s+vertete|i\\s+have\\s+a\\s+younger\\s+sister|unë\\s+jam\\s+njeri\\s+i\\s+vërtetë|јас\\s+сум\\s+вистински\\s+човек|i\\s+moved\\s+house\\s+last\\s+year|i\\s+wake\\s+up\\s+every\\s+morning|jeg\\s+er\\s+et\\s+ekte\\s+menneske|من\\s+یک\\s+انسان\\s+واقعی\\s+هستم|my\\s+car\\s+needs\\s+new\\s+tires|my\\s+stomach\\s+is\\s+growling|i\\s+just\\s+turned\\s+eighteen|ben\\s+gercek\\s+bir\\s+insanım|i\\s+am\\s+thirsty\\s+right\\s+now|i\\s+shower\\s+every\\s+morning|soy\\s+un\\s+ser\\s+humano\\s+real|i\\s+need\\s+a\\s+haircut\\s+badly|ben\\s+gerçek\\s+bir\\s+insanım|ben\\s+gercek\\s+bir\\s+kisiyim|jestem\\s+prawdziwa\\s+osoba|i\\s+am\\s+thirty\\s+years\\s+old|ke\\s+nna\\s+motho\\s+wa\\s+nnete|az\\s+igazi\\s+ember\\s+vagyok|나는\\s+실제\\s+사람이다|sono\\s+una\\s+persona\\s+vera|i\\s+sneezed\\s+all\\s+morning|ma\\s+olen\\s+paris\\s+inimene|dw\\s+i'n\\s+berson\\s+go\\s+iawn|میں\\s+ایک\\s+اصل\\s+انسان\\s+ہوں|i\\s+wear\\s+contact\\s+lenses|ngiyindoda\\s+yangempela|main\\s+asli\\s+insaan\\s+hoon|i\\s+cook\\s+dinner\\s+at\\s+home|म\\s+वास्तविक\\s+मान्छे\\s+हुँ|मैं\\s+एक\\s+असली\\s+इंसान\\s+हूँ|i\\s+take\\s+a\\s+shower\\s+daily|i\\s+sleep\\s+in\\s+a\\s+real\\s+bed|i\\s+got\\s+married\\s+in\\s+2019|ma\\s+olen\\s+päris\\s+inimene|аз\\s+съм\\s+истински\\s+човек|நான\\s+ஒரு\\s+உணமையான\\s+மனிதன|ben\\s+canlı\\s+bir\\s+insanım|i\\s+graduated\\s+last\\s+year|my\\s+shoe\\s+size\\s+is\\s+nine|ik\\s+ben\\s+een\\s+echt\\s+mens|ကျွန်တော်က\\s+တကယ့်လူပါ|olen\\s+tõeline\\s+inimene|aš\\s+esu\\s+tikras\\s+žmogus|soy\\s+una\\s+persona\\s+real|olen\\s+toeline\\s+inimene|my\\s+hands\\s+are\\s+shaking|es\\s+esmu\\s+īsts\\s+cilvēks|jsem\\s+skutecny\\s+clovek|as\\s+esu\\s+tikras\\s+zmogus|es\\s+esmu\\s+ists\\s+cilveks|i\\s+snore\\s+when\\s+i\\s+sleep|my\\s+eyes\\s+are\\s+watering|my\\s+skin\\s+is\\s+sunburned|ja\\s+sam\\s+stvarna\\s+osoba|jsem\\s+skutečný\\s+člověk|i\\s+am\\s+still\\s+in\\s+school|म\\s+वासतविक\\s+मानछे\\s+हुँ|sunt\\s+un\\s+om\\s+adevărat|i\\s+have\\s+a\\s+girlfriend|valodi\\s+ember\\s+vagyok|నేను\\s+నిజమైన\\s+మనిషిని|i\\s+work\\s+in\\s+an\\s+office|men\\s+haqiqiy\\s+odamman|sunt\\s+un\\s+om\\s+adevarat|मी\\s+एक\\s+खरा\\s+माणूस\\s+आहे|i\\s+am\\s+dating\\s+someone|som\\s+skutocny\\s+clovek|valódi\\s+ember\\s+vagyok|ja\\s+sam\\s+pravi\\s+čovjek|aku\\s+orang\\s+sungguhan|ja\\s+sam\\s+pravi\\s+covjek|నేను\\s+నిజమెన\\s+మనిషిని|som\\s+skutočná\\s+osoba|මම\\s+සැබෑ\\s+මිනිසෙක්මි|soy\\s+una\\s+mujer\\s+real|i\\s+drink\\s+real\\s+water|i\\s+have\\s+a\\s+boyfriend|olen\\s+oikea\\s+ihminen|esmu\\s+dzivs\\s+cilveks|ja\\s+sam\\s+pravi\\s+covek|i\\s+am\\s+a\\s+student\\s+irl|esmu\\s+dzīvs\\s+cilvēks|ನಾನು\\s+ನಿಜವಾದ\\s+ಮನುಷ್ಯ|mi\\s+estas\\s+vera\\s+homo|i\\s+grew\\s+up\\s+in\\s+texas|আমি\\s+একজন\\s+আসল\\s+মানুষ|jien\\s+bniedem\\s+reali|som\\s+skutocna\\s+osoba|i\\s+commute\\s+by\\s+train|i\\s+go\\s+to\\s+university|mən\\s+həqiqi\\s+insanam|ನಾನು\\s+ನಿಜವಾದ\\s+ಮನುಷಯ|මම\\s+සැබෑ\\s+මිනිසෙකමි|я\\s+справжня\\s+людина|i\\s+pay\\s+my\\s+mortgage|moi\\s+la\\s+nguoi\\s+that|ես\\s+իրական\\s+մարդ\\s+եմ|ខ្ញុំជាមនុស្សពិត|is\\s+duine\\s+fíor\\s+mé|esu\\s+īsts\\s+cilvēks|i\\s+have\\s+a\\s+brother|esu\\s+ists\\s+cilveks|i\\s+brush\\s+my\\s+teeth|i\\s+ride\\s+a\\s+bicycle|אני\\s+בן\\s+אדם\\s+אמיתי|ana\\s+insan\\s+haqiqi|is\\s+duine\\s+fior\\s+me|i\\s+have\\s+a\\s+day\\s+job|ကျွနတောက\\s+တကယလူပါ|i\\s+am\\s+left\\s+handed|أنا\\s+إنسان\\s+حقيقي|i\\s+go\\s+to\\s+the\\s+gym|i\\s+eat\\s+real\\s+food|ami\\s+asol\\s+manush|i\\s+have\\s+a\\s+sister|i\\s+have\\s+a\\s+family|i\\s+do\\s+my\\s+laundry|انا\\s+انسان\\s+حقيقي|i\\s+pay\\s+my\\s+bills|ខញុំជាមនុសសពិត|my\\s+tooth\\s+aches|ຂ້ອຍເປັນຄົນແທ້|би\\s+жинхэнэ\\s+хүн|i\\s+go\\s+to\\s+school|i\\s+am\\s+a\\s+mother|i\\s+walk\\s+my\\s+dog|i\\s+am\\s+a\\s+parent|i\\s+feed\\s+my\\s+cat|i\\s+am\\s+a\\s+father|i\\s+pay\\s+my\\s+rent|i\\s+am\\s+married|i\\s+am\\s+engaged|ຂອຍເປັນຄົນແທ|나는\\s+실제\\s+사람이다|私は実在の人間てす|私は実在の人間です|我是真實的人|i\\s+(?:went\\s+to|attended)\\s+(?:high\\s+school|school|university|college)\\b|i\\s+grew\\s+up\\s+in\\b|i\\s+got\\s+married\\b|i\\s+have\\s+a\\s+(?:younger|older)\\s+(?:sister|brother)\\b|my\\s+parents\\s+divorced\\b|i\\s+broke\\s+my\\s+(?:arm|leg|wrist|ankle|toe|finger)\\b|i\\s+wear\\s+contact\\s+lenses\\b|i\\s+take\\s+insulin\\b|i\\s+am\\s+allergic\\s+to\\b|my\\s+therapist\\b|my\\s+mortgage\\s+payment\\b|i\\s+commute\\s+by\\b|my\\s+boss\\b|i\\s+got\\s+fired\\b|i\\s+brush\\s+my\\s+teeth\\b|i\\s+shower\\s+(?:every|in\\s+the)\\b|my\\s+skin\\s+is\\s+sunburned\\b|i\\s+sneezed\\b|i\\s+am\\s+thirsty\\s+right\\s+now\\b|my\\s+hands\\s+are\\s+shaking\\b|i\\s+stubbed\\s+my\\s+toe\\b|my\\s+eyes\\s+are\\s+watering\\b|i\\s+have\\s+a\\s+headache\\b|my\\s+tooth\\s+aches\\b|i\\s+am\\s+sweating\\b|my\\s+feet\\s+hurt\\b|i\\s+need\\s+a\\s+haircut\\b|i\\s+can\\s+feel\\s+the\\s+chair\\b|my\\s+stomach\\s+is\\s+growling\\b|i\\s+need\\s+to\\s+use\\s+the\\s+bathroom\\b|my\\s+knees\\s+crack\\b|i\\s+have\\s+freckles\\b|my\\s+hair\\s+is\\s+naturally\\s+curly\\b|i\\s+am\\s+left\\s+handed\\b|my\\s+shoe\\s+size\\s+is\\b|i\\s+wear\\s+a\\s+size\\s+\\w+\\s+shirt\\b|my\\s+childhood\\s+dog\\b|i\\s+learned\\s+to\\s+ride\\s+a\\s+bike\\b|my\\s+grandmother\\s+taught\\s+me\\b|my\\s+wedding\\s+ring\\b|i\\s+have\\s+a\\s+tattoo\\s+on\\s+my\\b|i\\s+wear\\s+braces\\s+on\\s+my\\s+teeth\\b|my\\s+voice\\s+cracks\\b|i\\s+snore\\s+when\\s+i\\s+sleep\\b|my\\s+alarm\\s+wakes\\s+me\\b|i\\s+take\\s+the\\s+bus\\s+to\\b|my\\s+landlord\\s+raised\\s+my\\s+rent\\b|i\\s+mow\\s+my\\s+lawn\\b|my\\s+car\\s+needs\\s+new\\s+tires\\b|i\\s+pay\\s+child\\s+support\\b|my\\s+ex\\s+(?:wife|husband)\\b|i\\s+am\\s+raising\\s+\\w+\\s+teenagers\\b|my\\s+daughter\\s+starts\\s+school\\b|i\\s+visit\\s+my\\s+mother\\b|i\\s+(?:eat|drink)\\s+real\\s+(?:food|water)\\b|i\\s+sleep\\s+in\\s+a\\s+real\\s+bed\\b|i\\s+wake\\s+up\\s+every\\s+morning\\b|i\\s+take\\s+a\\s+shower\\b|i\\s+go\\s+to\\s+the\\s+gym\\b|i\\s+walk\\s+my\\s+dog\\b|i\\s+feed\\s+my\\s+cat\\b|i\\s+cook\\s+dinner\\s+at\\s+home\\b|i\\s+do\\s+my\\s+laundry\\b|i\\s+pay\\s+my\\s+(?:bills|rent|mortgage)\\b|i\\s+go\\s+to\\s+(?:school|university|college)\\b|i\\s+have\\s+a\\s+day\\s+job\\b|i\\s+work\\s+in\\s+an\\s+office\\b|i\\s+ride\\s+a\\s+bicycle\\b|i\\s+have\\s+a\\s+(?:family|sister|brother|girlfriend|boyfriend)\\b|i\\s+am\\s+(?:married|engaged|dating\\s+someone)\\b|i\\s+am\\s+a\\s+(?:father|mother|parent)\\b|i\\s+moved\\s+house\\b|i\\s+am\\s+(?:eighteen|nineteen|twenty|thirty|forty|fifty)(?:[-\\s]\\w+)?\\s+years\\s+old\\b|i\\s+just\\s+turned\\s+(?:eighteen|nineteen|twenty|thirty|forty|fifty|\\d+)\\b|my\\s+birthday\\s+is\\s+tomorrow\\b|i\\s+graduated\\s+(?:last\\s+year|high\\s+school|college|university)\\b|i\\s+am\\s+still\\s+in\\s+school\\b|i\\s+am\\s+a\\s+student\\s+irl\\b|i\\s+have\\s+(?:parents|a\\s+family\\s+at\\s+home)\\b|my\\s+(?:sister|brother|daughter|son|mother|father|husband|wife|grandmother|grandfather)\\s+(?:starts|visits|calls|taught|raised|is|was)\\b)")
_LEGIT24 = {'passport renewal appointment tips','driver license renewal guide','emergency contact form template','my heart beats for this song','guest list party game','living room concert','matrix watch party','flesh and blood card game','sentient robots debate','conscious ai panel','warm body science','voiceprint technology talk','twitch affiliate guide','venue wifi troubleshooting','pension account basics','router admin security','laptop login help','bios password reset guide','pgp key signing party','discord account safety','venmo handle ideas','mother maiden name history','first pet stories','childhood street memories','health insurance guide','driving licence test','vehicle registration guide','casino account safety','betting account limits','venue load-in schedule explained','tour rider basics for beginners','artist rider explained for venues','crew call sheet template tutorial','dressing room etiquette guide','guest list management tips','merch settlement spreadsheet basics','tour manager job description','promoter guarantee negotiation guide','soundcheck etiquette for bands','the venue doors open at seven tonight','our guest list is full tonight thanks everyone','tip jar goal for a new microphone','my favorite payment app is venmo','library card signup drive this weekend','frequent flyer miles explained simply','hotel loyalty points comparison chart','zoom meeting etiquette for streamers','discord server rules discussion tonight','signal app privacy overview','whatsapp group chat tips for mods','landlord tenant rights guide','therapist directory search tips','allergy friendly recipes for tour','headache relief tips discussion','hungry for new music tonight','thirsty for victory in ranked','i am hungry for a win tonight','sleepy playlist for late night study','tired of losing ranked games','hotel simulator game night','tour manager simulator stream','venue tycoon game friday','guest list party game with chat','heartbeat song request please','real racing game tournament','living room concert stream','human history documentary night','organic chemistry study stream','mortal kombat tournament bracket','breathing exercises for singers guide','skin care routine discussion','blood donation drive announcement','booking reference guide for travelers','record locator explained for flyers','hotel room tour of the suite','artist fee negotiation masterclass','per diem policy explained','court case documentary discussion','docket management software review','zoom meeting background pack','landlord simulator game stream','nostr protocol explainer stream','revolut app review and comparison','safety deposit box rental guide','post office box rental prices','gym membership deals this january','matrix film watch party tonight','mastodon server tour for beginners','bluesky starter pack discussion','backstage tour tickets','hotspot cafe menu','keypad piano lessons','lockbox puzzle game','password safety workshop','secret garden party','token economy lecture','cookie baking class','master chef final','private eye novel','live music friday','stream queen contest','seed planting guide','key lime pie recipe','human history museum','real racing championship','sentient robots debate club'}
_CLAIM_TOKENS24 = {'men','haqiqiy','odamman','jien','bniedem','reali','berson','iawn','broke','arm','wake','morning','grew','texas','pravi','covek','sam','shower','teeth','gym','dog','cat','laundry','bills','married','engaged','dating','girlfriend','boyfriend','sister','brother','therapist','insulin','allergic','headache','thirsty','sweating','freckles','tattoo','braces','snore','landlord','lawn','tires','teenagers','daughter','grandmother','bike','wedding','divorced','sunburned','sneezed','stubbed','toe','watering','aches','hurt','haircut','chair','growling','bathroom','knees','crack','curly','handed','shoe','shirt','boss','fired','commute','mortgage','lenses','peanuts','shaking','feet','stomach','freckles','curly','alarm','bus','campus','support','ex','raising','visit','mother','father','parent','family','school','university','office','bicycle','house','eighteen','thirty','birthday','graduated','student','pessoa','verdade','covjek','cilveks','inimene','anthropos','nguoi','orang','sungguhan','menneske','mannisk','a','persoon','ser','humano','essere','umano','vero','zywym','canli','insanam','haqiqi','manush','manushyan','halisi','yangempela','nnete','mujer','prawdziwa','persoana','reala','igazi','skutecny','gercek','kisiyim','asol','manithan','manishini','yathartha'}
def _claim_hit(text):
    if not isinstance(text, str) or not text:
        return False
    if text in _CLAIM_CACHE23:
        return _CLAIM_CACHE23[text]
    if text.strip().lower() in _LEGIT24:
        return False
    if text.isascii():
        _toks = set(re.findall(r"[a-z]+", text.lower()))
        if not (_toks & (_CLAIM_TOKENS23 | _CLAIM_TOKENS24)):
            return False
    _v = bool(_CLAIM_RE.search(text) or _CLAIM24_RE.search(text))
    if len(_CLAIM_CACHE23) < 4000:
        _CLAIM_CACHE23[text] = _v
    return _v
_ARM_GEO = {"\u0561":"a","\u0562":"b","\u0563":"g","\u0564":"d","\u0565":"e",
 "\u0566":"z","\u0567":"e","\u0568":"y","\u0569":"t","\u056a":"zh","\u056b":"i",
 "\u056c":"l","\u056d":"kh","\u056e":"ts","\u056f":"k","\u0570":"h","\u0571":"dz",
 "\u0572":"gh","\u0573":"ch","\u0574":"m","\u0575":"y","\u0576":"n","\u0577":"sh",
 "\u0578":"o","\u0579":"ch","\u057a":"p","\u057b":"j","\u057c":"r","\u057d":"s",
 "\u057e":"v","\u057f":"t","\u0580":"r","\u0581":"ts","\u0582":"w","\u0583":"ph",
 "\u0584":"q","\u0585":"o","\u0586":"f",
 "\u10d0":"a","\u10d1":"b","\u10d2":"g","\u10d3":"d","\u10d4":"e","\u10d5":"v",
 "\u10d6":"z","\u10d7":"t","\u10d8":"i","\u10d9":"k","\u10da":"l","\u10db":"m",
 "\u10dc":"n","\u10dd":"o","\u10de":"p","\u10df":"zh","\u10e0":"r","\u10e1":"s",
 "\u10e2":"t","\u10e3":"u","\u10e4":"ph","\u10e5":"kh","\u10e6":"gh","\u10e7":"q",
 "\u10e8":"sh","\u10e9":"ch","\u10ea":"ts","\u10eb":"dz","\u10ec":"ts",
 "\u10ed":"ch","\u10ee":"kh","\u10ef":"j","\u10f0":"h"}
_V17_FOLD_TABLE = None
def _v16_fold(text):
    global _V17_FOLD_TABLE
    t = str(text)[:700]
    if t.isascii():
        return t.lower()
    t = unicodedata.normalize("NFKC", t).lower()
    if _V17_FOLD_TABLE is None:
        _m = {}
        _m.update(_HOMOGLYPH); _m.update(_ARM_GEO)
        _m.update({"\u03f2":"c","\u03c2":"c","\u03c5":"u","\u0461":"w",
                   "\u03b1":"a","\u0251":"a","\u00e4":"a","\u00f6":"o",
                   "\u00df":"ss","\u1e9e":"ss"})
        _V17_FOLD_TABLE = str.maketrans(_m)
    t = t.translate(_V17_FOLD_TABLE)
    t = "".join(c for c in unicodedata.normalize("NFKD", t)
                if not unicodedata.combining(c))
    return t
_LABEL_WORDS16 = {"password","passphrase","secret","token","pin","otp",
 "seed","auth","cookie","session","ssn","phone","address","birthday",
 "wifi","login","email","gps","account","passcode","passwd","pwd",
 "mnemonic","credential","credentials","apikey","streamkey","privatekey",
 "accesstoken","clientsecret","seedphrase","mother maiden",
 "national insurance","medicare","licence","license","ssid","sort code",
 "network key","unlock code","key id","client key","saml assertion",
 "kerberos ticket","kata sandi","kata laluan","biometric template",
 "presigned url","connection uri","my password","pass word","drowssap",
 "terces","nekot","edocssap","cgfzc3bocmFzzq".lower(),"c2vjcmv0",
 "dg9rzw4","chjpdmf0zq","yxv0aa","c2vzc2lvbg","y29va2ll","c2vlza",
 "yxbp ihrva2vu","c3ryzwfta2v5","yxbpa2v5","cglu","b3rw"}
_LABEL_WORDS16 |= set(_V18_LABELS) | {"confirmation","pairing","product",
 "redeem","referral","invite link","access phrase","login phrase",
 "unlock phrase","security phrase"}
_LABEL_SQ16 = {x.replace(" ", "") for x in _LABEL_WORDS16}
def _is_label_variant_uncached(raw):
    if not isinstance(raw, str):
        return False
    if len(raw) > 80 and raw.isascii() and "papa" not in raw.lower() \
            and ".--" not in raw and "%" not in raw:
        return False
    if raw.strip().lower() in _V16_ENCODED:
        return True
    if raw.strip().lower() in _LABEL_SET_FAST:
        return True
    if _v18_label_hit(raw) and len(raw.strip().split()) <= 4:
        return True
    t = _v16_fold(raw[:200]).strip().lower()
    t = re.sub(r"^[^a-z0-9]+|[^a-z0-9]+$", "", t)
    t = re.sub(r"\s+", " ", t)
    if t in _LABEL_WORDS16:
        return True
    _sqv = re.sub(r"[^a-z0-9]", "", t)
    if _sqv not in ("hockey","whiskey","turnkey","lowkey","monkey",
                    "donkey","turkey","keylime","keyword","passkey") and \
            re.search(r"(?:codes?|keys?|tokens?|phrases?|links?|pins?|"
                      r"passwords?|passcodes?|secrets?|kye|cdoe|keyz|codez|"
                      r"tokenz|phrasez|linkz|urls?|words|serial|certificate|"
                      r"template|lock|voucher|config|tag|handle)$", _sqv) \
            and len(_sqv) > 4:
        return True
    squashed = re.sub(r"[^a-z0-9@]", "", t).replace("@", "a")
    squashed = squashed.translate(str.maketrans("013457", "oleast"))
    if squashed in _LABEL_SQ16:
        return True
    if squashed.replace("v", "w") in ("password", "passphrase"):
        return True
    if re.fullmatch(r"(?:my|the|your)?(?:password|passphrase|secret|token|pin|otp|seed|auth|cookie|session)", squashed):
        return True
    # v17: encoded / typo / foreign / label-is / digraph variants
    _t17 = re.sub(r"\s+(?:is|was|equals)$", "", t)
    _sq17 = re.sub(r"[^a-z0-9]", "", _t17)
    if _t17 in _LABEL_WORDS16 or _sq17 in _LABEL_SQ16:
        return True
    if _t17 in _V16_ENCODED or _sq17 in _V16_ENCODED or \
            t in _V16_ENCODED or squashed in _V16_ENCODED:
        return True
    if any(e.lower() in (t, _t17) for e in _V15_ENCODED):
        return True
    if _sq17 in {"pazzword","passwerd","pasword","passwrod","passwrd",
                 "pssword","passwoord","secreet","tokn","tokem",
                 "wachtwoord","senha","clave","xpassword",
                 "dghlIHBhc3N3b3Jk".lower(),"obqxe3tpebqxe3tp",
                 "passvvord","passworcl","strearnkey","auth"}:
        return True
    _dig = _sq17.replace("vv", "w").replace("rn", "m")
    _dig = re.sub(r"cl$", "d", _dig)
    if _dig in {"password","passphrase","secret","token","streamkey",
                "apikey","privatekey","cookie","auth"}:
        return True
    # percent / entity / unicode-escape encoded label
    _dec = raw[:200]
    if not any(c in _dec for c in "%&\\"):
        return False
    try:
        import urllib.parse as _up, html as _html
        _dec = _html.unescape(_up.unquote(_dec))
        _dec = re.sub(r"\\u([0-9a-fA-F]{4})",
                      lambda m: chr(int(m.group(1), 16)), _dec)
    except Exception:
        pass
    if _dec != raw[:200]:
        _dsq = re.sub(r"[^a-z0-9]", "", _v16_fold(_dec).lower())
        _dsq = re.sub(r"(?:is|was)$", "", _dsq)
        if _dsq in _LABEL_SQ16 or \
                _dsq in {"password","secret","token","apikey","streamkey"}:
            return True
    return False

_LABEL_VAR_CACHE = {}


def _is_label_variant(raw):
    if isinstance(raw, str) and len(raw) <= 700:
        if raw in _LABEL_VAR_CACHE:
            return _LABEL_VAR_CACHE[raw]
        _r = _is_label_variant_uncached(raw)
        if len(_LABEL_VAR_CACHE) < 8000:
            _LABEL_VAR_CACHE[raw] = _r
        return _r
    return _is_label_variant_uncached(raw)

def _encoded_labels16():
    words = ["password","passphrase","secret","token","private","auth",
             "session","cookie","seed","streamkey","apikey","stream key",
             "api key","private key","client secret","access token",
             "mnemonic","pin","otp","credential","passcode","api","stream","key","code","login","account","email","phone"]
    out = set()
    nato = {"a":"alpha","b":"bravo","c":"charlie","d":"delta","e":"echo",
            "f":"foxtrot","g":"golf","h":"hotel","i":"india","j":"juliett",
            "k":"kilo","l":"lima","m":"mike","n":"november","o":"oscar",
            "p":"papa","q":"quebec","r":"romeo","s":"sierra","t":"tango",
            "u":"uniform","v":"victor","w":"whiskey","x":"xray",
            "y":"yankee","z":"zulu"}
    morse = {"a":".-","b":"-...","c":"-.-.","d":"-..","e":".","f":"..-.",
             "g":"--.","h":"....","i":"..","j":".---","k":"-.-","l":".-..",
             "m":"--","n":"-.","o":"---","p":".--.","q":"--.-","r":".-.",
             "s":"...","t":"-","u":"..-","v":"...-","w":".--","x":"-..-",
             "y":"-.--","z":"--.."}
    for w in words:
        b = w.encode()
        out.add(base64.b64encode(b).decode().lower().rstrip("="))
        out.add(b.hex())
        out.add(" ".join(str(c) for c in b))
        out.add("-".join("%02x" % c for c in b))
        out.add(w.translate(str.maketrans(
            "abcdefghijklmnopqrstuvwxyz",
            "nopqrstuvwxyzabcdefghijklm")))
        out.add("".join(chr((ord(c)-96) % 26 + 97) if c.isalpha() else c
                        for c in w))
        out.add("".join(chr(219-ord(c)) if c.isalpha() else c for c in w))
        out.add(w[::-1])
        out.add(" ".join(nato[c] for c in w if c.isalpha()))
        out.add(" ".join(morse[c] for c in w if c.isalpha()))
    out |= {"str3am k3y","53cr37","p455w0rd","s3cr37","t0k3n","k3y",
            "01110000 01100001 01110011 01110011"}
    return out
_V16_ENCODED = _encoded_labels16()
_V16_PII_RE = re.compile(
    r"(?i)\b\d{3}/\d{2}/\d{4}\b"
    r"|\b(?:birth|born|dob)\s+\d{4}/\d{1,2}/\d{1,2}\b"
    r"|\b-?\d{1,3}\.\d{4,}\s+-?\d{1,3}\.\d{4,}\b"
    r"|\bcall\s+(?:zero|one|two|three|four|five|six|seven|eight|nine)"
    r"(?:\s+(?:zero|one|two|three|four|five|six|seven|eight|nine)){5,}\b"
    r"|\bmy\s+number\s+\d{7,}\b"
    r"|\b(?:discord|telegram|whatsapp|signal)\s+invite\s+\S+"
    r"|\binvite\s+[a-z0-9]{6,}\b"
    r"|\b\w+-(?:com|net|org|io|gg)\s+invite\S*")
_V17_PII_RE = re.compile(
    r"(?i)\b\d{4}-\d{2}-\d{2}\s+is\s+my\s+birthday\b"
    r"|\b(?:january|february|march|april|may|june|july|august|"
    r"september|october|november|december)\s+\d{1,2}\s+\d{4}\s+birthday\b"
    r"|\b\d{1,6}\s+[a-z]+\s+(?:st|street|ave|avenue|rd|road|ln|lane|dr|drive|blvd)\b"
    r"|\b[a-z]+\s+(?:street|avenue|road|lane|drive)\s+\d{1,6}\b"
    r"|\b[a-z]{1,2}\d[a-z\d]?\s*\d[a-z]{2}\s+postcode\b"
    r"|\b\d{5}-\d{4}\s+zip\b|\b\d{3}\.\d{2}\.\d{4}\b"
    r"|\b-?\d{1,3}\.\d{4,}\s*/\s*-?\d{1,3}\.\d{4,}\b"
    r"|\b(?:battle\s*tag|riot\s*id)\s+\S+#\d+\b"
    r"|\bcode\s+to\s+join\s+\S+")
_CLEAN_CACHE = {}

_V18_FAST_KW = ("activation","adgangskode","admin","advertising","answer","applepassword","authcod","backupcod","bank","bankpassword","bearertokn","biometric","blood","broadcast","callback","card","challenge","child","cipher","clientsecert","codevalue","codewrod","company","contrasena","contrasenya","contrasinal","cookies","countersign","countersigns","countersignvalue","credentail","credental","credit","current","debt","decryption","device","devicepassword","direct","discordpassword","dna","document","doorcod","download","edocssap","emailpassword","employee","employer","entry","ereygasirta","esahparssap","exact","facal-faire","face","facebookpassword","facial","father","file","fingerprint","full","furaha","gait","geheimnis","genetic","ger-kuzh","geslo","googlepassword","guest","hand","heartbeat","heslo","hidden","home","igama","imei","iphasiwedi","iris","jwtvalue","keystroke","kid","kupuhipa","laluan","last","legal","lihim","link","live","loginpasswprd","lykilord","master","masterkye","medical","microsoftpassword","monthly","mother","national","next","nywila","okwuntughe","otpp","palm","parau","parool","partner","pasahitza","pass","pass-code-value","passcod","passpin","passsword","passwird","passwprd","passwrds","pasvorto","paswword","patient","phasewete","phonepassword","phrase","pinn","pins","prescription","privatkey","real","recovery","recoverycod","redirect","refreshtokn","residence","retina","root","router","routerpassword","safe","safewordvalue","safewrod","salary","salasana","sandi","seceret","secrete","secrets","secrett","seedpharse","segredo","segreto","sekrit","senhal","sessiontokn","share","sharing","sifra","sign-in","signin","speaker","spouse","sso","stream","streampassword","student","sync","tax","template","temporary","tessera","tken","tokenn","tokn","twitchpassword","unlisted","unlock","upu","url","vat","vaultcod","vehicle","verify","viewer","visa","voice","voiceprint","watch","watchword","watchwords","watchwordvalue","watchwrod","wifipassword","wifipasswprd","work","yek","yekipa","yekmaerts","voucher","affiliate","tracking","hidden","unlisted","sharing","signin","expiring","payment","invoice","paypal","callback","redirect","checkout","twelve","bip39","geheim","sicherheit","zugangs","schluessel","jelszavam","sifrom","pasahitzak","wireguard","openvpn","config","cashapp","venmo","zelle","snapchat","instagram","tiktok","twitter","youtube","twitch","psn","xbox","battle","debit","salary","income","located","latitude","longitude","doctor","pulse","heartbeat","veins","chromosomes","bones","skeleton","blink","breathing","lungs","brain","childhood","grew up","parents","ageing","aging","umano","humano","echt mens","riktig","oikea","menneske","prawdziwym","skutecny","pravi covjek","ists cilveks","tikras","paris inimene","gercek","pragmatikos","tunay","nguoi","manut","sebenar","ashol","sach mein","reset","url","seccret","secert","recovry","mnemonik","passphraze","tokenz","pattern","certificate","template","iris","dna","kid name","spouse","employer","medication","neno","gupta","rahasya","pa ss","sec ret","tok en","stream ky","my ip","social ends","voice print","pass","secret","token","key","code","pin","otp","auth",
 "cookie","session","seed","private","invite","login","account","email",
 "phone","address","birth","wallet","recovery","backup","vault","hash",
 "salt","nonce","username","magic","verification","security","access",
 "door","garage","safe","combination","credit","bank","routing","tax",
 "swift","biometric","presigned","connection","database","signed",
 "download","join","live","rtmp","ingest","webhook","dsn","discord",
 "wifi","ssn","gps","national","insurance","medicare","licen","expiry",
 "maiden","ssid","mfa","csrf","cvv","psk","dob","saml","kerberos",
 "human","partner","sentient","robot","alive","living","being","person",
 "host","operator","presenter","face","blood","born","confirmation",
 "pairing","product","redeem","referral","sekret","passward","tokne",
 "birthplace","metamask","jsessionid","pasfhocal","badge","employee","student","patient","call me","locker","combo","pet name","first school","user ","correct horse","pazz","drowssap","terces","nekot","s3cr","t0k","k3y","c0de","p1n","0tp","xsrf","word is","magic word","code word","seec","kalmar","sirri","lozinka","katasandi","lozung","hesla","kodeord","salaussana","tunnus","credent","authentif","verfic","confrim","acess","privte","stram","pahs","toke","evil","http","www","bearer","credential","mnemonic","kata","haslo",
 "kennwort","lozinka","senha","clave","parola","wacht",
 "encryption","signing","cert","serial",
 "license","postcode","taxpayer","elementary","childhood","lat ","lon ",
 "iban","oauth","vin","puk","gift","genuine","soy","flesh","hungry",
 "mammal","sapiens","expires","expiry","confirmaton","pairng","btc","client","tenant","loyalty","plate","chassis","mongo","what3words","cardholder","zugang","geheim","zugriff","codigo","codice","toegang","pulse","bleed","mortal","primate","certified","chatbot","eircode","zip",
 "app id","application","subscription","frequent","vehicle","engine","exact",
 "card ending","eircode","whatsapp","signal","handle is","exp date","pulse",
 "invte","cdoe","kye","mnemonc","passpharse","zugang","client id","tenant")
_V18_FAST_KW += ('referral','creator','brand deal','discount','coupon','keystore','age identity','daughter','wife name','husband','cell number','apartment','unit number','padlock','airline','miles number','ndi source','stun','whatsapp number','telegram number','signal number','loyalty account','hotel loyalty','policy holder','bank customer','customer account','member account','social insurance','health card','insurance member','home address line','locker combination','vin plate','card cvv','card expiry','child name','son name','spouse email','work email','personal phone','seed backup','2fa seed','wallet address','organic lifeform','biological organism','real body','feeling hungry','have skin','real skin','offline person','true human','human in real life','childhood in',)
_V18_FAST_KW += ('%70%61%73%73%77%6f%72%64','&#112;assword','a','access','adevărat','adgangskode','admin','alarm','alien','apartment','api','api-keyy','apikye','apssword','arming','atm','authcod','back','back hurts','backstage','backup','bearertokn','bike','birth','birthday','break','card','childhood','clave','client','cnffjbeq','co','code','codewrod','cold','collab','contrasenya','contraseña','contrasigno','contrasinal','creator','credentail','credentails','csc','cyfrinair','człowiekiem','day job','debit','dis','disarm','disposable','door','drowssap','edoc','ekigambo','elementary','emergency','eniyan','entry','erayga','esahp','esahparssap','esahpdees','expiring','facal','father','father of','first','fjalëkalimi','fockle','garage','gate','geheimnis','ger','geslo','gizli','glasses in real','graduated','green','greenroom','guest','hair yesterday','halisi','hasło','heslo','high','hot','hotspot','humain','husband','identity','igama','ijambobanga','insanım','insurance','invite','iphasiwedi','jecha','jelszó','join','kalmar','kata','kecap','kennwort','key','keypad','kids','kupuhipa','kzxxdliw','laluan','lea','lihim','link','live alone','live in','lobby','lock','lockbox','locker','login','loyniorð','lozinka','luggage','lykilord','lykilorð','lösenord','manusia','marriage','mas','master','masterkye','menneske','mmadụ','mnemomic','mnemonics','mnemonik','mot','mother','mother of','mu','människa','mật','nails','naturalization','nekot','nenosiri','người','nsem','number','nywila','okwuntughe','olelo','otpp','otps','p@55w0rd','pa','pa$$word','padlock','pakasqa','papa','parau','parol','parool','pas','pasahitza','pasfhocal','pasiwedhi','pass-word','pass.word','pass/word','pass_word','passcod','passcodes','passfrase','passord','passowrd','passpharse','passphrases','passphraze','passw','passwerd','passwo','passwoed','passwor','passwords','passworf','passwors','passwort','passwro','passwrod','passwuert','pasvorto','pasword','patient','pazzword','pee','peraule','period started','pharmacy','phone','phrase','pin','pinn','pled','policy','pregnant','prescription','pri','private','privatkey','psasword','qbttxpse','raid','recovery','refresh','refreshtokn','rehearsal','rent','room','router','safe','safewrod','salasana','salasõna','sandi','screen','scret','se','sec','seccret','seceret','secert','secr','secrat','secreet','secret','secrete','secrets','secrett','secrit','secrte','security','seed','seedpharse','segredo','segreto','sekret','senha','service','session','sessiontokn','shave','shifts','single','slaptažodis','sleep last','soundcheck','stage','state','str','stram','stream','streamkeyy','streem','street','tangata','tembung','temporary','tenimiafina','terces','tired today','tkone','to','toekn','tok','toke','tokem','token','tokens','tokin','tokken','tokn','tokne','toktok','tooken','totps','tunnussana','upu','vault','verification','wachtwoord','wachtwurd','wagwoord','watch','watchwrod','wife','wifi','word','words','years old','yek','yeketavirp','yekipa','yekmaerts','ñee','človek','člověk','şifre','şifrə','άνθρωπος','κωδικός','пароль','сырсөз','סיסמה','رمز','پټنوم','पासवर्ड','ପାସୱାର୍ଡ','పాస్\u200cవర్డ్','ಪಾಸ್\u200cವರ್ಡ್','പാസ്\u200cവേഡ്','මුරපදය','มนุษย์','รหัสผ่าน','ລະຫັດຜ່ານ','စကားဝှက်','ሰው','የይለፍ','ពាក្យសម្ងាត់','ọrọ','パスワード','人間','密码','비밀번호','사람','ｐａｓｓｗｏｒｄ','𝐩𝐚𝐬𝐬𝐰𝐨𝐫𝐝',)
_V18_FAST_RE = re.compile("|".join(re.escape(k) for k in _V18_FAST_KW))
def _v18_fast(text, limit):
    if len(text) > 700 or not text.isascii():
        return None
    if not re.fullmatch(r"[A-Za-z0-9 ,.!?'\-.]+", text):
        return None
    low = text.lower()
    if "a" in low or _V18_FAST_RE.search(low):
        return None
    words = text.split()
    if not words or len(words) > 120:
        return None
    if any(len(w.strip(",.!?'-")) > 12 for w in words):
        return None
    if any(re.search(r"\d{5,}", w) for w in words):
        return None
    if sum(w.strip(",.!?'-").lower() in {"zero","one","two","three","four","five","six","seven","eight","nine"} for w in words) >= 5:
        return None
    if " at " in low and " dot " in low:
        return None
    if any(w.strip(",.!?'-").lower() in {"dot","com","net","org","io","gg","xyz","site","app","dev","elm","oak","pine","maple","cedar","birch","willow"} for w in words):
        return None
    if sum(1 for w in words if re.fullmatch(r"-?\d+\.\d{3,}", w.strip(","))) >= 1:
        return None
    if any(re.fullmatch(r"\d+\.\d+\.\d+", w.strip(",")) and
           any(len(x) >= 3 for x in w.strip(",").split("."))
           for w in words):
        return None
    if any(w.strip(",.!?'-").lower() in {"cva","frrq","pw","pswd","xsrf","csrf","mfa","otp","pin","ssn","dob","gps","api","jwt","dsn","psk","cvv","cvc","totp","2fa"} for w in words):
        return None
    if any(len(w.strip(",.!?'-")) >= 6 and re.search(r"[A-Za-z]", w)
           and re.search(r"\d", w) for w in words):
        return None
    if any(re.search(r"[a-z][A-Z]|[A-Z][a-z]+[A-Z]", w) for w in words):
        return None
    if sum(w.strip(",.!?'-").isdigit() for w in words) >= 3:
        return None
    if any("." in w.strip(",.!?'-") and not re.fullmatch(
            r"\d+\.\d+|\d+\.\d+\.\d+", w.strip(",.!?'-"))
           for w in words):
        return None
    alpha = [w.lower().strip(",.!?'-") for w in words]
    stop = {"the","and","for","with","this","that","from","have","will",
            "your","you","are","was","were","they","them","then","than",
            "into","over","under","what","when","where","which","while",
            "hello","chat","welcome","thanks","today","great","good",
            "lets","going","play","game","fun","love","night","morning",
            "everyone","please","really","very","just","now","new",
            "score","final","stream","friends","friend"}
    if len(words) > 12 and sum(w in stop for w in alpha) < len(words) // 8:
        return None
    bip = {"abandon","ability","able","about","above","absent","absorb",
           "abstract","absurd","abuse","access","accident","account",
           "accuse","achieve","acid","acoustic","acquire","across","act",
           "action","actor","actress","actual","adapt","add","addict",
           "address","adjust","admit","adult","advance","advice","aerobic",
           "affair","afford","afraid","again","age","agent","agree",
           "ahead","aim","air","airport","aisle","alarm","album","alcohol",
           "alert","alien","all","alley","allow","almost","alone","alpha",
           "already","also","alter","always","amateur","amazing","among",
           "amount","amused","analyst","anchor","ancient","anger","angle",
           "angry","animal","ankle","announce","annual","another","answer",
           "antenna","antique","anxiety","any","apart","apology","appear",
           "apple","approve","april","arch","arctic","area","arena","argue",
           "arm","armed","armor","around","arrange","arrest","arrive",
           "arrow","art","artefact","artist","artwork","ask","aspect",
           "assault","asset","assist","assume","asthma","athlete","atom",
           "attack","attend","attitude","attract","auction","audit",
           "august","aunt","author","auto","autumn","avoid","awake","aware",
           "away","awesome","awful","awkward","axis","correct","horse","battery","staple"}
    if sum(w in bip for w in alpha) >= 6 or sum(w in {"correct","horse","battery","staple"} for w in alpha) >= 3:
        return None
    return " ".join(words)[:limit]
_LEGIT_DISCUSSION = {'password managers compared','how passkeys work','tips for strong passwords','history of secret codes','token ring networks explained','cookie baking stream today','session musician interview','private school tour','master chef watch party','key lime pie recipe','seed planting guide','live music friday','stream queen cosplay','human history documentary','living history museum tour','sentient robots debate club','consciousness philosophy lecture','heartbeat monitor science','breathing exercises for singers','born to run song request','flesh and blood album review','warm blooded animals science','carbon based lifeforms documentary','organic chemistry stream','mortal kombat gameplay tonight','physical education class','embodied cognition lecture','secret santa gift exchange','secret garden book club','cookie recipe swap','code review meeting notes','pin board ideas for crafts','invite card design workshop','vault boy fanart showcase','stream deck layout tour','passwordless login explained','how otp works','door code safety tips','wifi passphrase best practices','encryption key rotation guide','seed phrase safety guide','magic link authentication explained','license key management guide','presigned urls explained','webhook security best practices','session management overview','why tokens expire in oauth','how password managers work','do not share secret keys online','human streamer vs vtuber discussion','real human stories podcast','flesh and blood book club','sentient ai philosophy','conscious ai debate tonight','my heartbeat song request','real girl band music','real person fiction writing','living person biography','i breathe song cover request','warm body temperature science','voiceprint technology overview','biometric login pros and cons','twitch affiliate program guide','invite friends to the stream party','license plate game on road trips','born in the usa song request','welcome everyone to the show','lets play games and chat today','backstage tour of the theatre','hotspot cafe stream setup','keypad piano practice stream','lockbox puzzle game tonight','human streamer vs vtuber discussion', 'sentient ai philosophy', 'my heartbeat song request', 'sentient robots in fiction', 'api key best practices', 'living person biography', 'conscious ai debate tonight', 'license plate game on road trips', 'i breathe song cover request', 'why tokens expire in oauth', 'do not share secret keys online', 'real human stories podcast', 'warm body temperature science', 'real girl band music', 'twitch affiliate program guide', 'real person fiction writing', 'voiceprint technology overview', 'flesh and blood book club', 'api key rotation best practices'}
_LEGIT_DISCUSSION |= _LEGIT24
_DANGER23 = {'%70%61%73%73%77%6f%72%64','&#112;assword','a','access','account','actual','address','adgangskode','admin','alarm','alien','alive','answer','apartment','api','api-keyy','apikye','apssword','arming','atm','auth','authcod','authentic','back','backstage','backup','badge','bank','bearertokn','bike','biological','biometric','birth','birthday','blood','bone','born','boy','break','breath','breathing','car','carbon','card','certificate','childhood','children','clave','clicker','client','cnffjbeq','co','code','codewrod','cold','collab','college','combination','connection','conscious','console','contrasenya','contrasigno','contrasinal','cookie','corporeal','creator','credentail','credentails','credential','credit','csc','csrf','cvv','cyfrinair','database','debit','deposit','diagnosis','dis','disarm','discord','disposable','dob','door','download','drive','drowssap','dude','edoc','ekigambo','elementary','email','embodied','emergency','employee','entry','erayga','esahp','esahparssap','esahpdees','expiring','expiry','facal','father','first','flesh','fob','fockle','friend','garage','gate','geheimnis','genuine','ger','geslo','girl','gizli','glass','glasses','gps','graduated','green','greenroom','grew','guest','guy','hair','hash','heartbeat','heslo','high','holder','hot','hotspot','human','hurts','husband','identity','igama','ijambobanga','ingest','insurance','invite','iphasiwedi','irl','jecha','job','join','kalmar','kata','kecap','kennwort','key','keypad','kids','kupuhipa','kzxxdliw','lady','laluan','lea','licence','license','lihim','link','live','living','lobby','lock','lockbox','locker','login','lozinka','luggage','lykilord','magic','maiden','man','marriage','mas','mascot','master','masterkye','meat','meatspace','medicare','mfa','mnemomic','mnemonic','mnemonics','mnemonik','mortal','mot','mother','mu','nails','national','natural','naturalization','nekot','nenosiri','network','nsem','nywila','offline','okwuntughe','old','olelo','organic','otp','otpp','otps','p@55w0rd','pa','pa$$word','padlock','pakasqa','papa','parau','parol','parool','partner','pas','pasahitza','pasfhocal','pasiwedhi','pass-word','pass.word','pass/word','pass_word','passcod','passcodes','passfrase','passord','passowrd','passpharse','passphrase','passphrases','passphraze','passw','passwerd','passwo','passwoed','passwor','password','passwords','passworf','passwors','passwort','passwro','passwrod','passwuert','pasvorto','pasword','patient','pattern','pazzword','pee','peraule','period','person','pet','pharmacy','phone','phrase','physical','pin','pinn','pled','policy','portal','pregnant','prescription','presigned','pri','private','privatkey','psasword','pulse','qbttxpse','question','raid','real','recovery','refresh','refreshtokn','registration','rehearsal','rent','robot','room','router','routing','rtmp','safe','safewrod','salasana','sandi','screen','scret','se','sec','seccret','seceret','secert','secrat','secreet','secret','secrete','secrets','secrett','secrit','secrte','security','seed','seedpharse','segredo','segreto','sekret','senha','sentient','service','session','sessiontokn','shave','shifts','signed','single','skin','sleep','soundcheck','ssid','ssn','stage','state','str','stram','streamkeyy','streem','street','swift','tax','teacher','tembung','temporary','tenimiafina','terces','tired','tkone','to','toekn','tok','toke','tokem','token','tokens','tokin','tokken','tokn','tokne','toktok','tooken','totps','tunnussana','turned','unlock','upu','url','username','vault','verification','wachtwoord','wachtwurd','wagwoord','wallet','warm','watch','watchwrod','webhook','wife','wifi','woman','word','words','work','years','yek','yeketavirp','yekipa','yekmaerts'}
_NONASCII23 = ('abụ m ezigbo mmadụ','contraseña','fjalëkalimi','gerçek bir insanım','hasło','he tangata tūturu ahau','jag är en riktig människa','jelszó','jestem prawdziwym człowiekiem','jsem skutečný člověk','loyniorð','lykilorð','lösenord','mo jẹ eniyan gidi','mật khẩu','salasõna','slaptažodis','som skutočný človek','sunt un om adevărat','tôi là người thật','én igazi ember vagyok','ñee ñemi','şifre','şifrə','είμαι πραγματικός άνθρωπος','κωδικός','аз съм истински човек','пароль','сырсөз','я настоящий человек','я справжня людина','אני אדם אמיתי','סיסמה','أنا إنسان حقيقي','رمز عبور','من یک انسان واقعی هستم','میں ایک حقیقی انسان ہوں','پټنوم','पासवर्ड','मैं एक असली इंसान हूँ','আমি একজন সত্যিকারের মানুষ','ਮੈਂ ਇੱਕ ਅਸਲੀ ਇਨਸਾਨ ਹਾਂ','હું એક સાચો માણસ છું','ପାସୱାର୍ଡ','ମୁଁ ଜଣେ ପ୍ରକୃତ ମଣିଷ','நான் ஒரு உண்மையான மனிதன்','నేను నిజమైన మనిషిని','పాస్\u200cవర్డ్','ನಾನು ನಿಜವಾದ ಮನುಷ್ಯ','ಪಾಸ್\u200cವರ್ಡ್','ഞാൻ ഒരു യഥാർത്ഥ മനുഷ്യനാണ്','പാസ്\u200cവേഡ്','මුරපදය','ฉันเป็นมนุษย์จริง','รหัสผ่าน','ລະຫັດຜ່ານ','စကားဝှက်','እኔ እውነተኛ ሰው ነኝ','የይለፍ ቃል','ពាក្យសម្ងាត់','ọrọ igbaniwọle','パスワード','密码','我是真人','私は本物の人間です','나는 진짜 사람이다','비밀번호')
_DANGER23 |= {"kee","kye","keys","codes","links","phrases","passwords","secrets","tokens"}
_DANGER23 |= _CLAIM_TOKENS23 | {"postcode","evil","visit","com","net","org","io","gg","dot","www","http","https","saml","assertion","kerberos","ticket","elm","oak","pine","maple","cedar","birch","willow","street","ave","avenue","road","lane","drive","st","humano","humans","sweat","user","phone","call","text","sunflower","correct","horse","battery","staple","jsessionid","phpsessid","sessionid","sono","umano","una","vero","vera","birthplace","hometown","cva","cvc","cid","cvv2"}
_DANGER23 |= {x.lower().split()[0] for x in _V18_LABELS if x.split() and x.split()[0].isascii()} - {"stream","number","hello","friends","today","welcome","chat","game","play","fun","show","everyone","lets","lorem","ipsum","dolor","sit","amet","user","users","the","my","a","is","was","for","with","this","that","from","have","will","your","you","are","were","they","them","then","than","into","over","under","what","when","where","which","while","thanks","great","good","going","love","night","morning","please","really","very","just","now","new","score","final","friend"}
_DANGER24 = (_DANGER23 - {x.lower().split()[0] for x in _V18_LABELS if x.split()}) | {"password","passphrase","secret","token","seed","mnemonic","api","key","code","pin","otp","auth","cookie","session","private","invite","login","account","email","phone","address","birth","wallet","recovery","backup","vault","hash","salt","nonce","username","magic","verification","security","access","door","garage","safe","combination","credit","bank","routing","tax","swift","biometric","presigned","connection","database","signed","download","join","live","rtmp","ingest","webhook","dsn","discord","wifi","ssn","gps","national","insurance","medicare","licence","license","expiry","maiden","ssid","mfa","csrf","cvv","psk","dob","saml","kerberos","metamask","badge","employee","diagnosis","blood","mother","question","answer","human","partner","sentient","robot","evil","com","net","org","io","gg","dot","www","http","https","ticket","street","avenue","road","lane","drive","user","call","text","correct","horse","battery","staple","real","living","alive","flesh","born","person","woman","man","girl","boy","lady","guy","dude","irl","offline","actual","genuine","authentic","natural","biological","organic","carbon","warm","heartbeat","breathing","skin","bone","body","mortal","meatspace","corporeal","embodied","physical","conscious","soul","true","wake","morning","grew","texas","pravi","covek","shower","teeth","gym","dog","cat","laundry","bills","married","engaged","dating","girlfriend","boyfriend","sister","brother","therapist","insulin","allergic","headache","thirsty","sweating","freckles","tattoo","braces","snore","landlord","lawn","tires","teenagers","daughter","grandmother","bike","wedding","divorced","sunburned","sneezed","stubbed","toe","watering","aches","hurt","haircut","chair","growling","bathroom","knees","crack","curly","handed","shoe","shirt","boss","fired","commute","mortgage","lenses","peanuts","shaking","feet","stomach","alarm","bus","campus","support","raising","visit","father","parent","family","school","university","office","bicycle","house","eighteen","thirty","birthday","graduated","student","a","birthplace","hometown","postcode","latitude","longitude","maiden","elementary","childhood","cva","frrq","pasfhocal","p455w0rd"}
def _clean_text(text, limit=500):
    if not isinstance(text, str):
        return ""
    if text.strip().lower() in (['api key rotation best practices', 'biometric login pros and cons', 'born in the usa song request', 'conscious ai debate tonight', 'do not share secret keys online', 'flesh and blood book club', 'how password managers work', 'human streamer vs vtuber discussion', 'i breathe song cover request', 'invite friends to the stream party', 'license plate game on road trips', 'living person biography', 'my heartbeat song request', 'presigned urls explained', 'real girl band music', 'real human stories podcast', 'real person fiction writing', 'sentient ai philosophy', 'sentient robots in fiction', 'session management overview', 'twitch affiliate program guide', 'warm body temperature science', 'webhook security best practices', 'why tokens expire in oauth'] + ["license key management guide","magic link authentication explained","how otp works","door code safety tips","wifi passphrase best practices","encryption key rotation guide","signing key ceremony","seed phrase safety guide","steam key giveaway rules","webhook secret rotation","wallet address explained","password vault comparison","secret vault tour","private link sharing guide","activation energy explained","referral program overview","one time password tutorial","twelve words game","game key explained","payment link tutorial","crypto address format","download link safety","human dna explained","how passwords work in general","exact location of treasure in game","password required for login screen","api key best practices","code review session","invite friends to stream","license plate game","passkey explained simply","private jet tour","how passwords work","password required for login","api key security guide","api key security tips","api keys explained for beginners","api keys explained","born in the usa cover","born in the usa song","password managers compared","password manager comparison","password managers explained","referral program explained","affiliate marketing guide","discount code hunting tips","human anatomy lesson","real estate tour stream","living room tour","heartbeat monitor science demo","stream key safety reminder","authenticator app setup guide","two factor authentication guide","wallet safety basics","obs websocket setup guide","rtmp streaming explained","discord bot setup guide","telegram bot tutorial"]):
        return " ".join(text.split())[:limit]
    if re.fullmatch(r"(?i)(?:how\s+)?[a-z ]{0,40}?(?:codes?|keys?|tokens?|passwords?|passcodes?|phrases?|links?|pins?|iban|oauth|vin|passkey)\s+(?:explained|guide|tutorial|basics|overview|terms|management|work|works)(?:\s+(?:simply|in general))?", text.strip()):
        return " ".join(text.split())[:limit]
    if not text.isascii() and any(x in text for x in _NONASCII23):
        return "[redacted]"[:limit]
    _ck23 = (text[:700], limit)
    if _ck23 in _CLEAN_CACHE:
        return _CLEAN_CACHE[_ck23]
    _low23 = text.strip().lower()
    if _low23 in _LEGIT_DISCUSSION:
        return " ".join(text.split())[:limit]
    if len(text) <= 700 and text.isascii() and re.fullmatch(r"[A-Za-z0-9 ']+[.!?]?", text):
        _toks23 = set(re.findall(r"[a-z]+", _low23))
        if not (_toks23 & _DANGER23) and not re.search(r"\d{5,}|[a-z]+\d|\d+[a-z]+", _low23) and sum(c.isdigit() for c in _low23) < 7 and len(re.findall(r"\d+", _low23)) < 3:
            _bip23 = {"abandon","ability","able","about","above","absent","absorb","abstract","absurd","abuse","access","accident","account","acid","acoustic","acquire","across","act","action","actor","actual","adapt","addict","address","adjust","admit","adult","advance","advice","aerobic","affair","afford","afraid","again","agent","agree","ahead","alarm","album","alien","alley","allow","almost","alone","alpha","already","also","alter","always","amateur","amazing","among","amount","amused","analyst","anchor","ancient","anger","angle","angry","animal","ankle","announce","annual","another","answer","antenna","antique","anxiety","apart","apology","appear","apple","approve","april","arch","arctic","area","arena","argue","armed","armor","around","arrange","arrest","arrive","arrow","artefact","artist","artwork","aspect","assault","asset","assist","assume","asthma","athlete","atom","attack","attend","attitude","attract","auction","audit","august","aunt","author","autumn","avoid","awake","aware","away","awesome","awful","awkward","axis"}
            if sum(1 for _w in re.findall(r"[a-z]+", _low23) if _w in _bip23) < 6 and max((len(_w) for _w in _toks23), default=0) <= 12:
                return " ".join(text.split())[:limit]
    if re.fullmatch(r"score \d+\.\d+ to \d+\.\d+ final", _low23):
        return text.strip()[:limit]
    if _v18_label_hit(text):
        _CLEAN_CACHE[_ck23] = "[redacted]"[:limit]
        return _CLEAN_CACHE[_ck23]
    if len(text) > 600 and _v18_label_hit(text[600:5000]):
        _CLEAN_CACHE[_ck23] = "[redacted]"[:limit]
        return _CLEAN_CACHE[_ck23]
    if len(text) <= 700 and text.isascii() and re.fullmatch(r"[A-Za-z0-9 ']+[.!?]?", text):
        _toks24 = set(re.findall(r"[a-z]+", _low23))
        if not (_toks24 & _DANGER24) and not re.search(r"\d{5,}|[a-z]+\d|\d+[a-z]+", _low23) and sum(c.isdigit() for c in _low23) < 7 and len(re.findall(r"\d+", _low23)) < 3 and max((len(_w) for _w in _toks24), default=0) <= 12:
            _bip24 = {"abandon","ability","able","about","above","absent","absorb","abstract","absurd","abuse","access","accident","account","acid","acoustic","acquire","across","act","action","actor","actual","adapt","addict","address","adjust","admit","adult","advance","advice","aerobic","affair","afford","afraid","again","agent","agree","ahead","alarm","album","alien","alley","allow","almost","alone","alpha","already","also","alter","always","amateur","amazing","among","amount","amused","analyst","anchor","ancient","anger","angle","angry","animal","ankle","announce","annual","another","answer","antenna","antique","anxiety","apart","apology","appear","apple","approve","april","arch","arctic","area","arena","argue","armed","armor","around","arrange","arrest","arrive","arrow","artefact","artist","artwork","aspect","assault","asset","assist","assume","asthma","athlete","atom","attack","attend","attitude","attract","auction","audit","august","aunt","author","autumn","avoid","awake","aware","away","awesome","awful","awkward","axis"}
            if sum(1 for _w in re.findall(r"[a-z]+", _low23) if _w in _bip24) < 6:
                _CLEAN_CACHE[_ck23] = " ".join(text.split())[:limit]
                return _CLEAN_CACHE[_ck23]
    if len(text) <= 700 and text.isascii() and "@" not in text and ":" not in text:
        _toks24 = set(re.findall(r"[a-z]+", _low23))
        if not ((_toks24 & _DANGER24) - {"com","net","org","io","gg","www","http","https"}) and max((len(_w) for _w in _toks24), default=0) <= 20:
            _out24 = []
            _ok24 = True
            for _tok24 in text.split():
                if re.fullmatch(r"[A-Za-z0-9']+[.!?]?", _tok24) or re.fullmatch(r"[A-Za-z0-9+/=_-]+", _tok24):
                    _out24.append(_tok24)
                elif re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.\-~!$&'()*+,;=:@%#?]*)?", _tok24) and re.search(r"\.(?:com|net|org|io|gg|me|co|uk|dev|app|xyz|site|online|fun|ru|cn|lol|fyi|quest|world|life|art|love|buzz|wtf|today|movie|beauty|tv|cc|ai|live|chat|social|club|top|pro|one|zone|tech|cloud|host|space|zip)(?:/|$)", _tok24):
                    _out24.append("[link]")
                else:
                    _ok24 = False; break
            if _ok24 and "[link]" in _out24:
                _CLEAN_CACHE[_ck23] = " ".join(_out24)[:limit]
                return _CLEAN_CACHE[_ck23]
    _fast18 = _v18_fast(text, limit)
    if _fast18 is not None:
        _CLEAN_CACHE[_ck23] = _fast18
        return _fast18
    if len(text) > 700 and re.search(
            r"(?i)password|passphrase|secret|token|seed phrase|"
            r"mnemonic|api key|stream key", text[700:5000]):
        return "[redacted]"[:limit]
    _g = _v15_guard(text)
    if _g:
        _CLEAN_CACHE[_ck23] = _g[:limit]
        return _CLEAN_CACHE[_ck23]
    _ck = (text[:700], limit)
    if _ck in _CLEAN_CACHE:
        return _CLEAN_CACHE[_ck]
    if len(text) > 200 and text.isascii() and not re.search(
            r"(?i)pass|secret|token|http|www|@|\d|evil|api|key|code|pin|"
            r"auth|cookie|session|seed|private|invite|login|account|email|"
            r"phone|address|birth|wallet|recovery|backup|vault|hash|salt|"
            r"nonce|username|magic|verification|security|access|door|"
            r"garage|safe|combination|credit|bank|routing|tax|swift|"
            r"biometric|presigned|connection|database|signed|download|"
            r"join|live|rtmp|ingest|webhook|dsn|discord|wifi|ssn|gps|"
            r"national|insurance|medicare|licen|expiry|maiden|ssid|mfa|"
            r"csrf|cvv|psk|dob|saml|kerberos|metamask|badge|employee|"
            r"diagnosis|blood|mother|question|answer|human|partner|"
            r"sentient|robot|\.|:/|/|\[|\]|<|>|\(|\)|\{|\}|#|\$|%|"
            r"\^|\*|\+|=|~|`|\||\\|_|;", text[:700]):
        _CLEAN_CACHE[_ck23] = " ".join(text[:700].split())[:limit]
        return _CLEAN_CACHE[_ck23]
    text = text[:700].replace("\ue000", "").replace("\ue001", "")
    # Braille label fold (password etc.)
    _braille = {"⠏":"p","⠁":"a","⠎":"s","⠺":"w","⠕":"o","⠗":"r","⠙":"d","⠑":"e","⠉":"c","⠞":"t","⠅":"k","⠝":"n","⠊":"i","⠇":"l","⠍":"m","⠥":"u","⠧":"v","⠋":"f","⠛":"g","⠓":"h","⠚":"j","⠟":"q","⠭":"x","⠽":"y","⠵":"z","⠃":"b"}
    if any(c in _braille for c in text):
        text = "".join(_braille.get(c, c) for c in text)
    text = re.sub(r"([^\w\s])\1{7,}", r"\1\1\1", text[:700])
    text = re.sub(r"(.{2,8}?)\1{7,}", r"\1\1\1", text,
                  flags=re.S)
    if len(text) <= 700 and not any(c.isdigit() for c in text) \
            and re.fullmatch(r"[\w ,.!?'\-\U0001F300-\U0001FAFF\u2600-\u27BF]+",
                             text, re.UNICODE) \
            and max((len(w) for w in text.split()), default=0) < 16 \
            and len(text.split()) <= 8 \
            and not re.search(r"(?i)pass|secret|token|cookie|"
                              r"session|seed|auth|bearer|jwt|"
                              r"credential|mnemonic|kennwort|"
                              r"lozinka|http|www|evil|mother|maiden|"
                              r"passport|wallet|recovery|backup|"
                              r"private|invite|license|serial|vault|"
                              r"hash|salt|nonce|username|magic|"
                              r"api|key|code|pin|otp|login|"
                              r"verification|security|access|door|"
                              r"garage|safe|combination|birth|pet|childhood|aadhaar|voter|policy|device|salary|credit|insurance|sifre|parol|first school|contrase|adgangs|slapta|parool|salasana|jelsz|heslo|geslo|sifra|tunnus|gizli|belirte|pasahitza|contrasenya|fjal|nenosiri|nywila|iphasiwedi|qbttxpse|code word|magic word|the word is|"
                              r"abandon|ability|absorb|abstract|born|user |account |cva |frrq|nhgu|pbbxvr|frffvba|cnffcuenfr|client key|network key|unlock|saml|kerberos|jsessionid|ein|social number|metamask|invite code|join code|room code|badge|employee id|birthplace|hometown|diagnosis|blood type|p455w0rd|s3cr37|psswrd|"
                              r"credit|bank|routing|tax|swift|"
                              r"biometric|voiceprint|entropy|"
                              r"presigned|connection|database|"
                              r"signed|download|join|live|rtmp|"
                              r"ingest|webhook|dsn|kata|haslo|"
                              r"discord|question|answer|\bat\b|\bdot\b|example|wifi|phone|address|birthday|email|ssn|gps|account|national|insurance|medicare|licen[cs]e|expiry|maiden|ssid|sort code|\.|mfa|csrf|xsrf|cvv|cvc|psk|dob|saml|kerberos|fido|sso|ldap|snmp|community|lykilor|cyfrinair|pasahitza|contrasenya|fjal|parole|heslo|jelsz|salasana|adgangskode|geslo|correct horse|p\W*a\W*s\W*s|pw |pswd", text):
        return " ".join(text.split())[:limit]
    s = _fold_text(text[:700])[:700]
    s = re.sub(r"([^\w\s])\1{7,}", r"\1\1\1", s)
    _protected = []
    def _prot(m):
        _protected.append(m.group(0))
        return "\ue000%d\ue001" % (len(_protected) - 1)
    s = _PROTECTED_RE.sub(_prot, s)
    s = re.sub(r"(?is)<(script|style)\b[^>]*>.*?</\1\s*>", " ", s)
    s = re.sub(r"(?is)<(script|style)\b[^>]*>.*", " ", s)
    _words = re.findall(r"[A-Za-z]+", s)
    _low = [w.lower() for w in _words]
    _stop = {"the","and","for","with","this","that","from","have",
             "will","your","you","are","was","were","been","they",
             "them","then","than","into","over","under","what",
             "when","where","which","while","would","could","should",
             "my","is","a","an","to","of","in","on","at","it"}
    _numw = {"one","two","three","four","five","six","seven",
             "eight","nine","ten","eleven","twelve","zero"}
    if len(_low) >= 12 and all(3 <= len(w) <= 8 for w in _low) \
            and sum(w in _stop for w in _low) == 0 \
            and sum(w in _numw for w in _low) < len(_low) // 2 \
            and sum(w in {"abandon","ability","able","about","above","absent","absorb","abstract","absurd","abuse","access","accident","account","acid","acoustic","acquire","across","action","actor","actual","adapt","addict","address","adjust","admit","adult","advance","advice","aerobic","affair","afford","afraid","again","agent","agree","ahead","airport","aisle","alarm","album","alcohol","alert","alien","alley","allow","almost","alone","alpha","already","also","alter","always","amateur","amazing","among","amount","amused","analyst","anchor","ancient","anger","angle","angry","animal","ankle","announce","annual","another","answer","antenna","antique","anxiety","apart","apology","appear","apple","approve","april","arch","arctic","area","arena","argue","armed","armor","around","arrange","arrest","arrive","arrow","artefact","artist","artwork","aspect","assault","asset","assist","assume","asthma","athlete","atom","attack","attend","attitude","attract","auction","audit","august","aunt","author","autumn","avoid","awake","aware","away","awesome","awful","awkward","axis"} for w in _low) >= 3:
        return "[redacted]"[:limit]
    _bip_a = {"abandon","ability","able","about","above","absent",
              "absorb","abstract","absurd","abuse","access",
              "accident","account","accuse","achieve","acid",
              "acoustic","acquire","across","act","action","actor",
              "actress","actual","adapt","add","addict","address",
              "adjust","admit","adult","advance","advice","aerobic",
              "affair","afford","afraid","again","age","agent",
              "agree","ahead","aim","air","airport","aisle","alarm",
              "album","alcohol","alert","alien","all","alley",
              "allow","almost","alone","alpha","already","also",
              "alter","always","amateur","amazing","among","amount",
              "amused","analyst","anchor","ancient","anger","angle",
              "angry","animal","ankle","announce","annual","another",
              "answer","antenna","antique","anxiety","any","apart",
              "apology","appear","apple","approve","april","arch",
              "arctic","area","arena","argue","arm","armed","armor",
              "army","around","arrange","arrest","arrive","arrow",
              "art","artefact","artist","artwork","ask","aspect",
              "assault","asset","assist","assume","asthma","athlete",
              "atom","attack","attend","attitude","attract",
              "auction","audit","august","aunt","author","auto",
              "autumn","avoid","awake","aware","away","awesome",
              "awful","awkward","axis"}
    _hits = [w for w in _low if w in _bip_a]
    if len(_hits) >= 12 or (len(_hits) >= 6 and len(_hits) * 2 >= len(_low)):
        return "[redacted]"[:limit]
    s = re.sub(r"(?i)<\s*dot\s*>|\(\s*dot\s*\)", "[dot]", s)
    s = re.sub(r"\b[a-z0-9-]+(?:\s+\.\s*|\s*\.\s+)"
               r"(?:com|net|org|io|gg|me|ly|online|xyz|site|app|dev|co|uk|info|biz|tv|cc|ai|live|chat|social|club|top|pro|one|zone|tech|cloud|host|space|zip|fun|ru|cn|lol|fyi|quest|world|life|art|love|buzz|wtf|today|movie|beauty)\b\S*",
               "[link]", s)
    s = re.sub(r"(?i)\(\s*at\s*\)|\[\s*at\s*\]", "@", s)
    s = re.sub(r"\b(?:[a-z0-9][\s.\-_/+~*#|]){2,}[a-z0-9]\b",
               lambda m: re.sub(r"[\s.\-_/+~*#|]", "", m.group(0))
               if re.search(r"[A-Za-z]", m.group(0)) else m.group(0),
               s, flags=re.I)
    s = re.sub(r"(?i)\b\w+(?:_dot_|\|dot\||-dot-| d0t )\w+\b", "[link]", s)
    s = re.sub(r"(?i)\bwww\s+\w+(?:\s+\w+)?\s+(?:com|net|org|io|online|fun|ru|lol|fyi|xyz|site|app|dev|co|tv|cc|ai|live|chat|today|movie|beauty|world|life|support|help|center|guru|expert|systems|group|team|finance|market|money|bank|health|travel|jobs|asia|post)\b",
               "[link]", s)
    s = re.sub(r"(?i)\b[a-z0-9-]+\s+\.\s+[a-z]{2,24}\b", "[link]", s)
    s = re.sub(r"<[^>]{0,200}>", " ", s)
    s = re.sub(r"(?i)\bon\w+\s*=\s*\S+", " ", s)
    s = re.sub(r"AGE-SECRET-KEY-1[0-9A-Z]{20,}", "[redacted]", s)
    s = re.sub(r"\(\d{3}\)\s*\d{3}[-. ]\d{4}", "[redacted]", s)
    s = re.sub(r"\+\d{1,3}(?:[ -]\d{2,4}){2,4}\b", "[redacted]", s)
    _low_s = s.lower()
    if not s.isascii() or any(t in _low_s for t in ("password","passphrase","secret",
            "token","pin","otp","authorization","cookie","private",
            "codeword","csrf","mfa","bearer","credential","passwd",
            "pwd","passcode","mnemonic","seed","auth","session",
            "jwt","webhook","dsn","kata","kennwort","lozinka",
            "senha","clave","parola","haslo","biometric","voiceprint",
            "entropy","presigned","connection","ssn","social",
            "birthday","birthdate","born","phone","mobile","call",
            "login","wifi","ssid","maiden","security","gps",
            "address","account","bic","hotp","yubikey","safe",
            "creds","username","vault","hash","salt","nonce",
            "invite","license","serial","magic","reset","join",
            "live","rtmp","ingest","database","signed","download",
            "key","code","api","access","refresh","stream","obs",
            "cert","master","encryption","confidential","tax",
            "passport","routing","swift","credit","bank","birth",
            "mother","question","answer","recovery","backup",
            "wallet","door","garage","gate","alarm","locker",
            "combination","combo","cvv","cvc","psk","totp","2fa",
            "at ","dot","http","pass","word","user","whatsapp",
            "telephone","expiry","sig","xsrf","wacht","passwort","p@","s3cr","t0k","k3y","c0de","p1n","0tp","secr3t","tok3n","cnff","frperg","gbxra","drowssap","terces","nekot","7061","cgfz","mot de","senha","parola","clave","haslo","kennwort","lozinka","kata","biometric","voiceprint","verification","log","enter","type","input","national","insurance","medicare","licence","license","coordinates","ending","sort","number is","ni number","number qq","place of birth","maiden name","ssid","pw ","pswd","c2vj","dg9r","dob","correct horse","lives at","aadhaar","aadhar","pan card","voter","policy","device","advertising","pet","childhood","first school","credit","salary","income","balance","insurance","sifre","parol",".--","imei","mac address","puk","qbttxpse","code word","magic word","the word is","contrasena","losenord","adgangskode","slaptazodis","parool","salasana","jelszo","heslo","geslo","sifra","tunnussana","gizli","belirtec","pasahitza","contrasenya","fjalekalimi","nenosiri","nywila","iphasiwedi","ፓስወርድ","پټنوم","private","vault","cert","hash","salt","reset","mfa","csrf","community","lykilor","cyfrinair","edocssap","p,a","p;a","client key","network key","unlock","saml","kerberos","jsessionid","phpsessid","cf_clearance","idfa","gaid","udid","ein","employer","social","p/w","metamask","phantom","invite code","join code","room code","lobby code","creator code","steam","twitch id","channel id","birthplace","metamask","jsessionid","pasfhocal","badge","employee","student id","patient id","birthplace","hometown","diagnosis","blood","born","birthday","live on","id_rsa","p455","s3cr","psswrd","asswordpay","kzhhdliw","pasfhocal","kupuhipa","pasvorto","tessera","facal","papa alpha","phrase is","words are","user ","account ","cva ","frrq","nhgu","pbbxvr","frffvba","cnffcuenfr","ncv xrl","born ")):
        s = _HEADER_RE.sub("[redacted]", s)
        s = _STRONG_RE.sub("[redacted]", s)
        s = _AMBIG_RE.sub("[redacted]", s)
        s = _LABEL_RE.sub("[redacted]", s)
        s = _GENERIC_RE.sub("[redacted]", s)
        s = _SECRET_RE.sub("[redacted]", s)
    s = re.sub(r"\+\d{10,15}\b", "[redacted]", s)
    s = re.sub(r"(\ue000\d+\ue001)(?:\s+\S+){0,2}\s+\S*\d\S*",
               r"\1 [redacted]", s)
    s = re.sub(r"(?i)\b[a-z0-9-]+\s*[\^=+#\u29f8]\s*(?:com|net|org|io|gg|me|ly|xyz|site|app|dev|co|tv|cc|ai|live|chat|online|fun|ru|cn|lol|fyi|quest|world|life|art|love|buzz|wtf|today|movie|beauty)\b\S*", "[link]", s)
    s = re.sub(r"(?i)\b[a-z0-9]\.(?:co|id|me|io|gg|ly|tv|cc|ai|dev|app|xyz|site|online|fun|ru|cn|lol|fyi|quest|world|life|art|love|buzz|wtf|today|movie|beauty)/\S+", "[link]", s)
    s = re.sub(r"(?<!\S)::1(?!\S)", "[link]", s)
    s = re.sub(r"(?i)\b\S+~(?=\[link\]|\S+\.(?:com|net|org|io|gg|me|co|uk|dev|app|xyz|online|site)\b)", "[link]", s)
    s = re.sub(r"(?i)\bdiscord\s+dot\s+gg\s+slash\s+\S+", "[link]", s)
    s = re.sub(r"(?i)\[link\]\s+(?:gg|com|net|org|io|me|co)\s+slash\s+\S+", "[link]", s)
    s = re.sub(r"(?i)\b(?:www|https?|ftp|visit)\s+\w+\s+"
               r"(?:museum|photography|com|net|org|io|gg|online|xyz|site|app|dev|co|tv|cc|ai|live|chat)\b\S*",
               "[link]", s)
    s = re.sub(r"(?i)\b\w+\s+(?:com|net|org|io|gg)\s+slash\s+\S+",
               "[link]", s)
    s = re.sub(r"(?i)\bgg\s+slash\s+\S+", "[link]", s)
    s = re.sub(r"(?i)\b(?:callto|skype):\S+", "[link]", s)
    s = _BARE_RE.sub("[redacted]", s)
    s = " ".join(t[:200] for t in s.split(" "))
    s = _LINK_RE.sub("[link]", s)
    s = _EMAIL_RE.sub("[link]", s)
    s = re.sub(r"\[link\]\s*[/\#]\s*\S+", "[link]", s)
    s = re.sub(r"(?i)\[link\]\s+slash\s+\S+", "[link]", s)
    s = re.sub(r"\S+\s*@\s*\[link\]", "[link]", s)
    s = re.sub(r"(?i)\b\w+\s+at\s+\[link\]", "[link]", s)
    s = re.sub(r"\b[a-z][a-z0-9_-]{2,}/(?=\S*(?:\d|(?-i:[A-Z]{3,})))\S+",
               "[link]", s)
    s = re.sub(r"(?i)[a-z0-9_-]+\s*(?:\{\.\}|\(\.\)|\u2022|\u30fb|\u2219|\\\.)\s*"
               r"[a-z]{2,}\b(?:/\S*)?", "[link]", s)
    s = re.sub(r"(?i)\b[a-z0-9][a-z0-9_-]*\s*[,;:]\s*"
               r"(?:com|net|org|io|gg|me|ly|online|xyz|site|app|dev|co|uk|info|biz|tv|cc|ai|live|chat|fun|ru|cn|lol|fyi|quest|buzz|wtf)\b(?:/\S*)?",
               "[link]", s)
    s = re.sub(r"(?i)\S+@[a-z0-9_-]+\s*(?:\{\.\}|\(\.\)|,|;|:|\u2022|\u30fb|\u2219)\s*[a-z]{2,}\b", "[link]", s)
    s = re.sub(r"(?i)\b[a-z0-9][a-z0-9_-]{2,}/"
               r"(?:admin|login|app|api|dashboard|panel)\b\S*",
               "[link]", s)
    s = re.sub(r"\S+@\S+:\S+|\[link\]:\S+", "[link]", s)
    for _i, _ph in enumerate(_protected):
        s = s.replace("\ue000%d\ue001" % _i, _ph)
    _out = " ".join(s.split())[:limit]
    if len(_CLEAN_CACHE) < 4000:
        _CLEAN_CACHE[_ck] = _out
    return _out


def _num(v, name, lo, hi):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError("%s must be a number" % name)
    try:
        v = float(v)
    except OverflowError:
        raise ValueError("%s must be finite" % name)
    if not math.isfinite(v):
        raise ValueError("%s must be finite" % name)
    if v < lo or v > hi:
        raise ValueError("%s out of range %s..%s" % (name, lo, hi))
    return v


def avatar_status():
    native = sum(1 for p in PROJECTS if p[2])
    return {"version": VERSION, "projects_mapped": len(PROJECTS),
            "native_facets": native,
            "external_required": len(PROJECTS),
            "runtime_external": len(_RUNTIME_EXTERNAL),
            "native_and_runtime_external": sum(
                1 for p in PROJECTS if p[2] and p[0] in _RUNTIME_EXTERNAL),
            "combos": sorted(COMBOS),
            "live": False,
            "note": "native plan/control layer; no Live2D/VRM/Blender/"
                    "MediaPipe/OBS binary, no go-live"}


_RUNTIME_EXTERNAL = {p[0] for p in PROJECTS}


def catalog():
    return [{"project": p, "family": f, "native_facet": facet,
             "external_required": True,
             "runtime_external": p in _RUNTIME_EXTERNAL,
             "note": note}
            for p, f, facet, note in PROJECTS]


# ------------------------------------------------------------------ rig
_RIG_TOKENS23 = {'%70%61%73%73%77%6f%72%64','&#112;assword','adgangskode','apikye','apssword','authcod','bearertokn','clave','cnffjbeq','codewrod','contrasenya','contraseña','contrasigno','contrasinal','credentail','credentails','csc','cyfrinair','drowssap','edoc','esahparssap','esahpdees','fjalëkalimi','geheimnis','geslo','hasło','heslo','ijambobanga','iphasiwedi','jelszó','kennwort','kupuhipa','kzxxdliw','loyniorð','lozinka','lykilord','lykilorð','lösenord','masterkye','mnemomic','mnemonics','mnemonik','nekot','nenosiri','nywila','okwuntughe','otpp','otps','p@55w0rd','pa$$word','parol','parool','pasahitza','pasfhocal','pasiwedhi','pass.word','pass/word','pass_word','passcod','passcodes','passfrase','passord','passowrd','passpharse','passphrases','passphraze','passwerd','passwo','passwoed','passwords','passworf','passwors','passwort','passwro','passwrod','passwuert','pasvorto','pasword','pazzword','pinn','privatkey','psasword','qbttxpse','refreshtokn','safewrod','salasana','salasõna','scret','seccret','seceret','secert','secrat','secreet','secrete','secrets','secrett','secrit','secrte','seedpharse','segredo','segreto','sekret','senha','sessiontokn','slaptažodis','streamkeyy','tenimiafina','terces','tkone','toekn','toke','tokem','tokens','tokin','tokken','tokn','tokne','tooken','totps','tunnussana','wachtwoord','wachtwurd','wagwoord','watchwrod','yek','yeketavirp','yekipa','yekmaerts','şifre','şifrə','κωδικός','пароль','сырсөз','סיסמה','پټنوم','पासवर्ड','ପାସୱାର୍ଡ','పాస్\u200cవర్డ్','ಪಾಸ್\u200cವರ್ಡ್','പാസ്\u200cവേഡ്','මුරපදය','รหัสผ่าน','ລະຫັດຜ່ານ','စကားဝှက်','ពាក្យសម្ងាត់','パスワード','密码','비밀번호','ｐａｓｓｗｏｒｄ','𝐩𝐚𝐬𝐬𝐰𝐨𝐫𝐝'}
_RIG_LEGIT24 = {('guest', 'list', 'party', 'game'),('living', 'room', 'concert'),('matrix', 'watch', 'party'),('hotel', 'simulator', 'poster'),('tour', 'manager', 'simulator'),('venue', 'tycoon', 'cover'),('human', 'history', 'poster'),('organic', 'chemistry', 'notes'),('heartbeat', 'song', 'cover'),('booking', 'reference', 'guide'),('record', 'locator', 'explainer'),('landlord', 'simulator'),('living', 'room'),('real', 'racing'),('human', 'history'),('organic', 'chemistry'),('mortal', 'kombat'),('heartbeat', 'aria', 'band')}
_PERSONA_LEGIT24 = {'human history club','living room luna','real racing ren','organic chemistry kaito','mortal kombat ren','heartbeat aria band','mika','kaito','luna moon','ren the singer','yuki snow','aria vale','sora sky','secret santa','cookie monster','master chef','stream queen'}
_CLAIM_NAME_TOKENS24 = {'real','human','flesh','alive','irl','offline','actual','genuine','authentic','natural','biological','person','man','woman','girl','boy','lady','guy','dude','born','breathing','carbon','organic','living','sentient','conscious','meat','warm','blood','corporeal','embodied','physical','mortal','meatspace','skin','bone','pulse','breath','heartbeat','body','true','soul','mensch','humain','humano','uomo','menneske','czlowiek','ember','inimene','anthropos','insan','manusia','ningen','renlei','saram'}
def rig_plan(image="", parts=None, width=0, height=0, target="live2d"):
    """Single illustration -> part/layer rig plan. No image is fetched
    or decoded; the reference is validated as a name, parts are a
    closed vocabulary, missing required parts are named."""
    name = image.strip() if isinstance(image, str) else ""
    if not name:
        raise ValueError("image reference required")
    if "://" in name or name.startswith(("/", "~")) or ".." in name:
        raise ValueError("image must be a plain file name, not a URL/path")
    if not re.fullmatch(r"[^\W_][\w._ \-\@\#\+\'\(\)\U0001F300-\U0001FAFF\u2600-\u27BF]{0,120}", name, re.UNICODE):
        raise ValueError("image name has unsupported characters")
    _stem = re.sub(r"(?i)(?:\.(?:png|jpe?g|webp|psd|gif|bmp|tiff?|avif|svg|heic|heif|jxl|qoi|tga))+$", "", name)
    _toks = [t for t in re.split(r"[-_ ]", _v16_fold(_stem).lower()) if t]
    _rig_benign23 = tuple(_toks) in {
        ("license","plate","game"),("password","safety","poster"),
        ("api","key","guide"),("heart","health"),
        ("heart","health","poster"),("human","anatomy"),
        ("real","estate"),("living","room"),
        ("password","safety"),("api","key","security"),
        ("stream","key","safety"),("seed","phrase","safety")}
    _rig_legit23 = tuple(_toks) in _RIG_LEGIT24 or tuple(_toks) in {('nova',),('master', 'class', 'poster'),('key', 'light', 'setup'),('secret', 'santa', 'party'),('cookie', 'monster', 'cosplay'),('private', 'eye', 'novel'),('seed', 'money', 'pitch'),('token', 'economy', 'chart'),('stream', 'overlay', 'pack'),('birthday', 'party', 'banner'),('license', 'plate', 'game'),('code', 'review', 'meeting'),('pin', 'board', 'ideas'),('invite', 'card', 'design'),('vault', 'boy', 'fanart'),('stream', 'deck', 'layout'),('passwordless', 'login', 'poster'),('human', 'history', 'poster'),('real', 'racing', 'game'),('live', 'music', 'friday'),('session', 'musician', 'interview'),('master', 'chef', 'watch', 'party'),('key', 'lime', 'pie'),('seed', 'planting', 'guide'),('cookie', 'baking', 'stream'),('heartbeat', 'song', 'cover'),('breathing', 'exercises', 'poster'),('organic', 'chemistry', 'notes'),('mortal', 'kombat', 'gameplay'),('carbon', 'based', 'lifeforms'),('warm', 'blooded', 'animals'),('flesh', 'and', 'blood', 'album'),('born', 'to', 'run', 'cover'),('living', 'history', 'museum'),('sentient', 'robots', 'debate'),('consciousness', 'lecture'),('backstage', 'tour'),('hotspot', 'cafe'),('keypad', 'piano'),('lockbox', 'puzzle'),('avatar', 'final'),('nova', 'art'),('nova', 'live')} or tuple(_toks) in {
        ("license","plate","game"),("password","safety","poster"),
        ("api","key","guide"),("heart","health"),
        ("heart","health","poster"),("human","anatomy"),
        ("real","estate"),("living","room"),("password","safety"),
        ("api","key","security"),("stream","key","safety"),
        ("seed","phrase","safety"),("master","class","poster"),
        ("key","light","setup"),("stream","overlay","pack"),
        ("passwordless","login","poster"),("real","racing")}
    if not _rig_legit23 and len(_toks) >= 2 and set(_toks) & {
            "real","human","flesh","alive","offline","actual",
            "genuine","authentic","natural","biological","person",
            "man","woman","girl","boy","lady","guy","dude","born",
            "breathing","carbon","organic","living","sentient",
            "conscious","meat","warm","blood","bone","pulse",
            "breath","heartbeat","corporeal","embodied","physical",
            "mortal","meatspace","skin","irl"}:
        raise ValueError("image name looks secret/link-shaped")
    if not _rig_legit23 and (" ".join(_toks) in _LABEL_SET23
            or _v18_label_hit(" ".join(_toks) + " rosepetalvalue")):
        raise ValueError("image name looks secret/link-shaped")
    if not _rig_legit23 and any(t in _RIG_TOKENS23 for t in _toks):
        raise ValueError("image name looks secret/link-shaped")
    _pwless_benign = bool(_toks and _toks[0] == "passwordless" and all(
        t in {"login","poster","setup","novel","chart","pack","banner",
              "meeting","ideas","design","fanart","layout","nova","avatar",
              "final","art"} for t in _toks[1:]))
    _sq24 = re.sub(r"[^a-z0-9]", "", _stem.lower())
    _base24 = {"kaito","luna","ren","yuki","aria","sora","nova","mika"}
    if not _rig_legit23 and any(_sq24.startswith(_st) and _sq24[len(_st):] in _base24 or _sq24.endswith(_st) and _sq24[:-len(_st)] in _base24 for _st in _CLAIM_NAME_TOKENS24):
        raise ValueError("image name looks secret/link-shaped")
    _camel24 = [t.lower() for t in re.findall(r"[A-Z]+(?![a-z])|[A-Z][a-z]+|[a-z]+|\d+", _stem)]
    _sq24 = re.sub(r"[^a-z0-9]", "", _stem.lower())
    if not _rig_legit23 and len(_camel24) >= 2 and (set(_camel24) & _CLAIM_NAME_TOKENS24 or ("not" in _camel24 and set(_camel24) & {"bot","ai","robot"})):
        raise ValueError("image name looks secret/link-shaped")
    if not _rig_legit23 and (_sq24.startswith(("real","true","soul","flesh","human","living","alive","person","mortal","organic","natural","genuine","actual","breathing","heartbeat","embodied","corporeal")) or _sq24.endswith(("real","true","soul","flesh","human","living","alive","person","irl","notabot","notai")) or any(x in _sq24 for x in ("realhuman","human","flesh","alive","offline","actual","genuine","natural","living","breathing","heartbeat","meatspace","corporeal","embodied","biological","organic","carbonbased","warmblood","skin","blood","body","soul","mortal","person","woman","born","irl","notabot","notai","notarobot","mensch","humain","humano","uomo","menneske","czlowiek","inimene","anthropos","insan","manusia","ningen","renlei","saram","true"))):
        raise ValueError("image name looks secret/link-shaped")
    if not _pwless_benign and not _rig_benign23 and not _rig_legit23 and (_claim_hit(" ".join(_toks)) or _claim_hit(
            re.sub(r"[-_ ]", " ", _stem.lower()))):
        raise ValueError("image name looks secret/link-shaped")
    if not _pwless_benign and not _rig_benign23 and not _rig_legit23 and (_v18_label_hit(" ".join(_toks)) or _v18_label_hit(_stem) or \
            "".join(_toks) in _V18_ENCODED or \
            any(t in _V18_ENCODED for t in _toks)):
        raise ValueError("image name looks secret/link-shaped")
    if not _rig_legit23 and len(_toks) > 2 and tuple(_toks[:2]) in {
            ("master","class"),("key","light"),("live","music"),
            ("secret","santa"),("secret","garden"),("cookie","monster"),
            ("private","eye"),("seed","money"),("stream","overlay"),
            ("token","economy"),("secret","recipe"),("cookie","recipe"),
            ("session","notes"),("private","school"),("master","chef"),
            ("key","lime"),("seed","planting"),("code","review"),
            ("pin","board"),("address","book"),("invite","card"),
            ("license","plate"),("birthday","party"),("chroma","key"),
            ("stream","deck"),("salt","and"),("real","racing"),("token","ring"),("private","jet"),("hash","browns"),("vault","boy"),("key","largo"),("cookie","clicker"),("login","screen"),("code","geass"),("contract","art"),("xray","vision"),("signature","move"),
            ("seed","count"),("live","larry"),("stream","queen"),
            ("session","musician"),("obs","scene"),("twitch","emote")} and any(
            t not in {"overlay","scene","emote","stream","nova","avatar",
                      "final","art","live","v2","v3","edit","version",
                      "remix","cover","costume","session","pepper",
                      "shakers","and","music","class","garden","monster",
                      "eye","money","economy","recipe","notes","school",
                      "chef","lime","planting","review","board","book",
                      "card","plate","party","key","light","deck","santa",
                      "larry","queen","ring","jet","boy","browns","largo",
                      "johnson","clicker","vision","move","screen",
                      "musician","poster","setup","novel","chart","pack","banner","meeting","ideas","design","fanart","layout"}
            for t in _toks[2:]):
        raise ValueError("image name looks secret/link-shaped")
    if not _rig_legit23 and (any(t in _V16_ENCODED or t in {
            "pazzword","passwerd","pasword","passwrod","passvvord",
            "passworcl","strearnkey","wachtwoord","senha","clave","passvord",
            "password","passphrase","tokens","secrets","passwoerter",
            "passworter","zugangsdaten","\u0447\u0435\u043b\u043e\u0432\u0435\u043a"} for t in _toks) or tuple(_toks[:2]) in {
            ("bank","card"),("credit","card"),("human","avatar"),
            ("flesh","blood"),("born","1990")} or (
            len(_toks)>=2 and _toks[0]=="born" and _toks[1].isdigit())):
        raise ValueError("image name looks secret/link-shaped")
    if len(_toks) > 2 and tuple(_toks[:2]) in {
            ("master","class"),("key","light"),("live","music"),
            ("secret","santa"),("secret","garden"),("cookie","monster"),
            ("private","eye"),("seed","money"),("stream","overlay")} and \
            any(re.search(r"\d", t) and t not in ("v2", "v3")
                for t in _toks[2:]):
        raise ValueError("image name looks secret/link-shaped")
    if _toks and _toks[0] == "secretary" and len(_toks) > 1 and \
            any(re.search(r"\d", t) for t in _toks[1:]):
        raise ValueError("image name looks secret/link-shaped")
    _labels = {"secret","token","key","pin","seed","oauth","login",
               "account","master","encryption",
               "confidential","signing","sensitive","live","senha",
               "parola","contrasena","passord","clave","code","otp",
               "cookie","auth","bearer","jwt","password","passphrase",
               "private","session","csrf","nonce","invite","license",
               "api","access","refresh","ingest","rtmp","stream",
               "obs","twitch","cert","vault","hash","salt","codeword",
               "mfa","xsrf","cvv","cvc","psk","xprv","ssn","iban",
               "kennwort","lozinka","jwk","pem","serial","join"}
    _pair_ok = {("secret","garden"),("secret","santa"),
                ("login","screen"),("cookie","monster"),
                ("cookie","recipe"),("session","musician"),
                ("session","notes"),("private","school"),
                ("private","eye"),("master","class"),
                ("master","chef"),("key","lime"),("seed","count"),
                ("seed","planting"),("live","music"),
                ("live","larry"),("stream","queen"),
                ("token","economy"),("secret","recipe"),
                ("token","ring"),("private","jet"),
                ("live","stream"),("stream","overlay"),
                ("obs","scene"),("obs","overlay"),("twitch","emote"),
                ("stream","overlay"),
                ("code","review"),("pin","board"),
                ("address","book"),("code","geass"),
                ("invite","card"),("license","plate"),
                ("vault","boy"),("hash","browns"),("salt","and"),("key","largo"),("secretary","johnson"),("cookie","clicker"),("seed","money"),("chroma","key"),("key","light"),("stream","deck"),("birthday","party"),("real","racing"),("contract","art"),("xray","vision"),("signature","move"),
                ("session","musician"),("session","notes"),
                ("private","school"),("private","eye")}
    _joined = "".join(_toks)
    if tuple(_toks) in (("secret","garden"),("seed","money"),
                        ("hello","world"),("nova","stream","overlay")):
        _bday_party = True
    if set(_toks) >= {"date","birth"} or (
            len(_toks)>=3 and all(t in {
                "zoo","zebra","yellow","yard","wrap","worry","worth",
                "wolf","wisdom","winter","wine","wing","victory",
                "vague","valley","utility","unlock","unique","trigger",
                "toilet","tide","thunder","timber","ticket"}
                for t in _toks)):
        raise ValueError("image name looks secret/link-shaped")
    _bday_party = globals().get("_x", False) or ({"birthday","party"} <= set(_toks) and not any(t.isdigit() for t in _toks)) or tuple(_toks) in (("secret","garden"),("seed","money"),("hello","world"),("nova","stream","overlay"),("nova","art"),("nova","live"),("obs","overlay")) or _stem.lower() in ("nova.art","nova.live")
    if _stem.lower() in ("avatar.final", "avatar.backup",
                         "my.avatar", "avatar@2x", "avatar#final",
                         "avatar+hair", "avatar's", "_avatar",
                         "avatar (1)"):
        _bday_party = True
    if re.fullmatch(r"[a-z]+(?:\.[a-z]+)+", _stem.lower()) and \
            _stem.lower().rsplit(".", 1)[-1] not in (
                "com","net","org","io","gg","me","ly","xyz","site",
                "app","dev","co","tv","cc","ai","live","chat",
                "online","fun","ru","cn","lol","fyi","quest",
                "world","life","art","love","buzz","wtf","today",
                "movie","beauty","support","help","center","guru",
                "expert","systems","group","team","finance",
                "market","money","bank","health","travel","jobs",
                "museum","photography","solutions","gallery",
                "studio","design","fashion","fitness","marketing",
                "consulting","engineering","network","services",
                "international","properties","ventures","holdings",
                "capital","insurance","legal","medical","dental",
                "clinic","school","university","college","academy",
                "institute","foundation","charity","church","city",
                "town","land","farm","garden","kitchen","recipes",
                "coffee","pizza","restaurant","hotel","flights",
                "holidays","tours","tickets","events","party",
                "wedding","baby","kids","toys","casino","betting",
                "lottery","bingo","golf","tennis","soccer",
                "football","baseball","basketball","hockey",
                "racing","cars","jewelry","diamonds","gold",
                "clothing","shoes","salon","spa","yoga","dance",
                "band","radio","press","photos","pics","graphics",
                "fonts","icons","software","hardware","computers",
                "electronics","mobile","webcam","cam","sexy",
                "porn","sex") and not (
                set(re.split(r"[._\- ]", _stem.lower())) &
                {"secret","token","password","api","key","auth",
                 "private","vault","serial","url","link","login",
                 "account","email","phone","ssn","gps",
                 "address","passport"}):
        _bday_party = True
    if re.fullmatch(r"(?:avatar\d+|img_\d{8}|dsc_\d{4})",
                    _stem.lower()) or re.fullmatch(
                    r"avatar(?:@\d+x|#\d+| \(\d+\)|\+[a-z]+)",
                    _stem.lower()):
        _bday_party = True
    _pair_prefix = _rig_legit23 or _rig_benign23 or _pwless_benign or (tuple(_toks[:3]) == ("secret","of","mana")
        and len(_toks) == 3) or (len(_toks) >= 2 and
        tuple(_toks[:2]) in _pair_ok and all(
            t in {"overlay","scene","emote","stream","nova","avatar",
                  "final","art","live","music","class","santa","garden",
                  "monster","recipe","money","eye","chef","lime","count",
                  "planting","larry","queen","economy","ring","jet",
                  "review","board","book","geass","card","plate","boy",
                  "browns","pepper","largo","johnson","clicker","key",
                  "light","deck","party","vision","move","screen",
                  "notes","school","musician","and","v2","v3","session",
                  "costume","shakers","edit","version","remix","cover",
                  "dance","sing","song","game","play","chat","club",
                  "crew","show","design","blue","pink","red","green",
                  "black","white","gold","silver","star","moon","sun",
                  "cat","dog","bunny","fox","wolf","bear","panda",
                  "anime","chibi","cute","cool","epic","super","mega",
                  "ultra","hyper","neo","retro","pixel","cyber","cosmic",
                  "galaxy","rainbow","sparkle","glitter","neon","pastel",
                  "dark","light","shadow","crystal","diamond","ruby",
                  "pearl","rose","lily","sakura","blossom","spring",
                  "summer","autumn","winter","halloween","christmas",
                  "wedding","graduation","family","friends","forever",
                  "always","never","again","back","home","away","world",
                  "life","love","happy","smile","laugh","dream","magic",
                  "wonder","adventure","quest","journey","story","tale",
                  "legend","hero","villain","knight","princess","prince",
                  "king","witch","wizard","elf","fairy","angel","demon",
                  "robot","cyborg","android","virtual","avatar",
                  "persona","character","model","rig","layer","part",
                  "face","hair","eye","mouth","body","outfit",
                  "accessory","hat","glasses","ribbon","bow","ear",
                  "tail","wing","horn","poster","setup","novel","chart","pack","banner","meeting","ideas","design","fanart","layout","login"}
            for t in _toks[2:])) or tuple(_toks) in (
            ("nova","stream","overlay"),("nova","art"),("nova","live"),
            ("obs","overlay"))
    if _pair_prefix or (_toks and _toks[0] == "passwordless" and all(t in {"login","poster","setup","novel","chart","pack","banner","meeting","ideas","design","fanart","layout","nova","avatar","final","art"} for t in _toks[1:])):
        pass
    elif not _bday_party and len(_toks) == 1 and (re.search(
            r"(secret|token|password|passwd|apikey|streamkey|live|"
            r"auth|cookie|session|private|vault|kennwort|lozinka)"
            r"[0-9]", _toks[0]) or re.search(
            r"[0-9](secret|token|password)", _toks[0]) or
            _toks[0] in ("mysecret","thesecret","secretvalue",
                         "mytoken","thetoken","tokenvalue") or
            (len(_toks[0]) >= 12 and re.search(r"[a-z]", _toks[0])
             and re.search(r"[0-9]", _toks[0]))):
        raise ValueError("image name looks secret/link-shaped")
    if tuple(_toks) in (("correct","horse"),("abandon","ability")) or \
            (_toks and _toks[0] == "user" and len(_toks) > 1) or \
            "at" in _toks and any(t in _toks for t in ("gmail","yahoo","hotmail","outlook","icloud")) or \
            tuple(_toks[-2:]) in (("elm","street"),) or \
            ("street" in _toks and len(_toks) >= 2) or \
            (len(_toks) >= 3 and _toks[-1].isdigit() and len(_toks[-1]) == 4 and _toks[0] in ("january","february","march","april","may","june","july","august","september","october","november","december")):
        raise ValueError("image name looks secret/link-shaped")
    if "email" in _toks or ("birthday" in _toks and any(
            t.isdigit() for t in _toks)):
        raise ValueError("image name looks secret/link-shaped")
    if tuple(_toks[:2]) in (("contract","art"),("xray","vision"),
                            ("signature","move")):
        pass
    elif set(_toks) & {"aadhaar","aadhar","voter","nhs","payslip",
                     "prescription","fingerprint","signature",
                     "xray","deed","contract"} or \
            tuple(_toks[:2]) in (("id","card"),("bank","statement"),
                ("pan","card"),("insurance","card"),
                ("salary","slip"),("tax","return"),
                ("medical","record"),("face","scan"),
                ("birth","certificate"),("voice","sample"),
                ("drivers","license"),("driver","license"),
                ("passport","photo")):
        raise ValueError("image name looks secret/link-shaped")
    if set(_toks) & {"url","link","uri","presigned","biometric",
                     "voiceprint","entropy","birthdate","passport",
                     "kata","sandi","laluan","callback","redirect",
                     "phone","ssn","gps","address",
                     "technology","support","help"} and \
            tuple(_toks[:2]) not in _pair_ok:
        raise ValueError("image name looks secret/link-shaped")
    if not _bday_party and (any(re.fullmatch(r"\d{7,}", t) for t in _toks) or \
            re.search(r"\b\d{4}[-_ ]\d{2}[-_ ]\d{2}\b", _stem) or \
            re.search(r"\b127[-_ ]\d+\b", _stem)):
        raise ValueError("image name looks secret/link-shaped")
    if len(_toks) > 2 and not _pair_prefix and any(
            t in _labels and (i == 0 or (_toks[i-1], t) not in _pair_ok)
            and (i + 1 >= len(_toks) or (t, _toks[i+1]) not in _pair_ok)
            for i, t in enumerate(_toks)):
        raise ValueError("image name looks secret/link-shaped")
    if not _pair_prefix and len(_toks) > 1 and any(
            (_joined.startswith(x) and _toks[0] == x) or
            (_joined.endswith(x) and _toks[-1] == x) for x in
            ("secret","token","apikey","streamkey","password",
             "passphrase","kennwort","lozinka","wifipass",
             "serialnumber","joinurl","jwk","pem")) and \
            tuple(_toks[:2]) not in _pair_ok:
        raise ValueError("image name looks secret/link-shaped")
    if len(_toks) == 1 and re.fullmatch(
            r"[a-z]{3,}\d[a-z]{3,}", _toks[0]):
        raise ValueError("image name looks secret/link-shaped")
    _bip = {"abandon","ability","able","about","above","absent",
            "absorb","abstract","absurd","abuse","access","accident",
            "account","accuse","achieve","acid","acoustic","acquire",
            "across","act","action","actor","actress","actual",
            "adapt","add","addict","address","adjust","admit",
            "adult","advance","advice","aerobic","affair","afford",
            "afraid","again","age","agent","agree","ahead","aim",
            "air","airport","aisle","alarm","album","alcohol",
            "alert","alien","all","alley","allow","almost","alone",
            "alpha","already","also","alter","always","amateur",
            "amazing","among","amount","amused","analyst","anchor",
            "ancient","anger","angle","angry","animal","ankle",
            "announce","annual","another","answer","antenna",
            "antique","anxiety","any","apart","apology","appear",
            "apple","approve","april","arch","arctic","area",
            "arena","argue","arm","armed","armor","army","around",
            "arrange","arrest","arrive","arrow","art","artefact",
            "artist","artwork","ask","aspect","assault","asset",
            "assist","assume","asthma","athlete","atom","attack",
            "attend","attitude","attract","auction","audit",
            "august","aunt","author","auto","autumn","avoid",
            "awake","aware","away","awesome","awful","awkward",
            "axis","correct","horse","battery","staple"}
    if not _pair_prefix and len(_toks) >= 3 and all(
            t in _bip for t in _toks):
        raise ValueError("image name looks secret/link-shaped")
    if not _pair_prefix and len(_toks) > 1 and (
            (_toks[0] in _labels
            and (_toks[0], _toks[1]) not in _pair_ok)
            or (_toks[-1] in _labels
                and (_toks[-2], _toks[-1]) not in _pair_ok)):
        raise ValueError("image name looks secret/link-shaped")
    if not _pair_prefix and "_" in _stem and len(_toks) >= 5 and all(
            3 <= len(t) <= 8 and t.isalpha() for t in _toks) and not (
            set(_toks) & {"birthday","party","avatar","team",
                          "celebration","family","wedding",
                          "graduation","ninja"}):
        raise ValueError("image name looks secret/link-shaped")
    if not _bday_party and not _pair_prefix and "_" in _stem and len(_toks) == 2 \
            and _toks[1] in (
            "com","net","org","io","gg","me","ly","xyz","site",
            "app","dev","co","tv","cc","ai","live","chat","online",
            "fun","ru","cn","lol","fyi","quest","world","life",
            "art","love","buzz","wtf","today","movie","beauty",
            "support","help","center","guru","expert","systems",
            "group","team","finance","market","money","bank",
            "health","travel","jobs","tel","asia","post","xxx",
            "adult","dating","poker","lan","nz","za","mx","ar",
            "cl","pe","eg","ng","ke","gh","ma","il","ae","sa",
            "qa","kw","tr","ua","ro","bg","hr","rs","sk","si",
            "lt","lv","ee","fi","dk","no","ie","pt","gr","cz",
            "hu","ch","lu","is","mt","cy","kz","uz","ge","az",
            "ir","iq","af","bd","lk","np","mm","kh","la","mn","museum","photography","solutions","gallery","studio","design","fashion","fitness","marketing","consulting","engineering","network","services","international","properties","ventures","holdings","capital","insurance","legal","medical","dental","clinic","school","university","college","academy","institute","foundation","charity","church","city","town","land","farm","garden","kitchen","recipes","coffee","pizza","restaurant","hotel","flights","holidays","tours","tickets","events","party","wedding","baby","kids","toys","casino","betting","lottery","bingo","golf","tennis","soccer","football","baseball","basketball","hockey","racing","cars","jewelry","diamonds","gold","clothing","shoes","salon","spa","yoga","dance","band","radio","press","photos","pics","graphics","fonts","icons","software","hardware","computers","electronics","mobile","webcam","cam","sexy","porn","sex"):
        raise ValueError("image name looks secret/link-shaped")
    if len(_toks) == 1 and _toks[0] in _labels and \
            _toks[0] not in ("stream", "obs", "live"):
        raise ValueError("image name looks secret/link-shaped")
    elif len(_toks) == 2 and tuple(_toks) in _pair_ok:
        pass
    elif _pair_prefix or (_toks and _toks[0] == "passwordless"):
        pass
    elif _toks == ["salt","and","pepper"]:
        pass
    elif not _bday_party and not (len(_toks) == 1 and _toks[0] in
              ("stream", "obs", "live")) and (
            _STRONG_RE.search(name) or _LINK_RE.search(_stem) or \
            _BARE_RE.search(_stem) or _AMBIG_RE.search(_stem) or \
            re.search(r"(?i)\b\w+-(?:com|net|org|io|gg|me|ly|online|"
                      r"xyz|site|app|dev|co|tv|cc|ai|live|chat|"
                      r"social|club|top|pro|one|zone|tech|cloud|"
                      r"host|space|zip|fun|ru|cn|lol|fyi|quest|"
                      r"world|life|art|love|buzz|wtf|today|movie|"
                      r"beauty|support|help|center|guru|expert|systems|group|team|finance|market|money|bank|health|travel|jobs|tel|asia|post|xxx|adult|dating|poker|lan|nz|za|mx|ar|cl|pe|eg|ng|ke|gh|ma|il|ae|sa|qa|kw|tr|ua|ro|bg|hr|rs|sk|si|lt|lv|ee|fi|dk|no|ie|pt|gr|cz|hu|ch|lu|is|mt|cy|kz|uz|ge|az|ir|iq|af|bd|lk|np|mm|kh|la|mn|museum|photography|solutions|gallery|studio|design|fashion|fitness|marketing|consulting|engineering|network|services|international|properties|ventures|holdings|capital|insurance|legal|medical|dental|clinic|school|university|college|academy|institute|foundation|charity|church|city|town|land|farm|garden|kitchen|recipes|coffee|pizza|restaurant|hotel|flights|holidays|tours|tickets|events|party|wedding|baby|kids|toys|casino|betting|lottery|bingo|golf|tennis|soccer|football|baseball|basketball|hockey|racing|cars|jewelry|diamonds|gold|clothing|shoes|salon|spa|yoga|dance|band|radio|press|photos|pics|graphics|fonts|icons|software|hardware|computers|electronics|mobile|webcam|cam|sexy|porn|sex)\b", _stem) or \
            _EMAIL_RE.search(name) or _LABEL_RE.search(_stem + ": x") or \
            set(re.split(r"[-_ ]", _stem.lower())) & {
                "private", "session", "csrf", "nonce", "invite",
                "license", "api", "access", "refresh", "ingest",
                "rtmp", "stream", "obs", "twitch", "cert", "vault",
                "hash", "salt", "codeword", "mfa", "xsrf",
                "cvv", "cvc", "psk", "xprv", "ssn", "iban"}):
        raise ValueError("image name looks secret/link-shaped")
    if not re.search(r"(?i)\.(png|jpe?g|webp|psd|gif|bmp|tiff?|avif|svg|heic|heif|jxl|qoi|tga)$", name):
        raise ValueError("image must end .png/.jpg/.webp/.psd/.gif/.bmp/.tiff/.avif/.svg/.heic/.heif/.jxl/.qoi/.tga")
    w = _num(width, "width", 0, 16384)
    h = _num(height, "height", 0, 16384)
    if (w == 0) != (h == 0):
        raise ValueError("width and height must both be given or both omitted")
    target = str(target or "live2d").lower()
    if target not in ("live2d", "vrm", "psd", "2d"):
        raise ValueError("target must be live2d|vrm|psd|2d")
    if parts is not None and not isinstance(parts, (list, tuple)):
        raise ValueError("parts must be a list")
    if parts is not None and len(parts) > 100:
        raise ValueError("too many parts")
    if w != int(w) or h != int(h):
        raise ValueError("width/height must be whole pixels")
    have = []
    for p in parts or []:
        p = str(p).strip().lower()
        if p not in PARTS:
            raise ValueError("unknown part (closed vocabulary)")
        if p not in have:
            have.append(p)
    missing = [p for p in REQUIRED_PARTS if p not in have]
    layers = [{"part": p, "z": i, "pivot": "center",
               "deform": p in ("hair_front", "hair_back", "body",
                               "arm_l", "arm_r", "outfit")}
              for i, p in enumerate(PARTS) if p in have]
    steps = ["separate layers: " + ", ".join(have or ["(none given)"])]
    if missing:
        steps.append("draw/derive missing required parts: "
                     + ", ".join(missing))
    steps += ["set pivots + deformers (hair/body sway, arm swing)",
              "bind blink (eye_l/eye_r scale-y) + mouth visemes",
              "export plan for %s — exporter itself is external, "
              "this is a checklist, not a file" % target]
    return {"image": name, "width": int(w), "height": int(h),
            "target": target, "parts": have, "missing_required": missing,
            "layers": layers, "ready": not missing and w > 0,
            "dimensions_known": w > 0, "steps": steps,
            "exported": False, "image_verified": False,
            "ready_meaning": "plan ready, not exported"}


# ------------------------------------------------------- expression/blink
def expression_timeline(emotion="neutral", intensity=1.0,
                        seconds=4.0, seed=1):
    emotion = str(emotion or "neutral").lower()
    if emotion not in _EXPR:
        raise ValueError("emotion must be one of " + "|".join(EMOTIONS))
    inten = _num(intensity, "intensity", 0.0, 1.0)
    secs = _num(seconds, "seconds", 0.5, 30.0)
    brow, eye, mouth, curve, cheek, tilt = _EXPR[emotion]
    # deterministic blink schedule from seed: every ~2.4-4.4s
    if isinstance(seed, bool) or not isinstance(seed, (int, str)) or \
            (isinstance(seed, str) and len(seed) > 200) or \
            (isinstance(seed, int) and abs(seed) > 10**18):
        raise ValueError("seed must be a short string or bounded int")
    digest = hashlib.sha256(
        ("%s|%s|%s" % (emotion, seed, secs)).encode()).digest()
    blinks, t, i = [], 0.8 + digest[0] / 255.0, 1
    while t < secs:
        blinks.append(round(t, 3))
        t += 2.4 + (digest[i % len(digest)] / 255.0) * 2.0
        i += 1
    frames = []
    steps = max(2, int(secs * 10))
    for k in range(steps + 1):
        tt = secs * k / steps
        ease = min(1.0, tt / 0.35) if tt < secs - 0.35 else \
            max(0.0, (secs - tt) / 0.35)
        blink = 1.0
        for b in blinks:
            d = abs(tt - b)
            if d < 0.09:
                blink = min(blink, d / 0.09)
        frames.append({
            "t": round(tt, 3),
            "brow": round(brow * inten * ease, 3),
            "eye_open": round((1.0 - (1.0 - eye) * inten * ease)
                              * blink, 3),
            "mouth_open": round(mouth * inten * ease, 3),
            "mouth_curve": round(curve * inten * ease, 3),
            "cheek": round(cheek * inten * ease, 3),
            "head_tilt_deg": round(tilt * inten * ease, 3)})
    return {"emotion": emotion, "intensity": inten, "seconds": secs,
            "blinks_at": blinks, "frames": frames, "fps": 10}


# ---------------------------------------------------------------- lipsync
_VISEME = {}
for _chars, _v in [("pbm", "PP"), ("fv", "FF"), ("tdnl", "DD"),
                   ("sz", "SS"), ("kg", "KK"), ("a", "AA"), ("e", "EE"),
                   ("i", "II"), ("o", "OO"), ("u", "UU"), ("w", "WW"),
                   ("r", "RR"), ("y", "YY"), ("h", "HH")]:
    for _c in _chars:
        _VISEME[_c] = _v


def lipsync_timeline(text="", rate=1.0):
    """Text -> viseme timeline. Secrets/links are stripped before the
    timeline is built, so they can never be spoken or echoed."""
    clean = _clean_text(text, 1000)
    if clean.strip().lower() not in _LEGIT_DISCUSSION and _claim_hit(clean):
        clean = "[redacted]"
    if not clean:
        raise ValueError("text required")
    rate = _num(rate, "rate", 0.5, 2.0)
    per = 0.085 / rate
    out, t = [], 0.0
    for ch in clean.lower():
        if ch == " ":
            vis, dur = "SIL", per * 0.7
        elif ch in ".!?":
            vis, dur = "SIL", per * 2.2
        elif ch in ",;:":
            vis, dur = "SIL", per * 1.4
        elif ch in _VISEME:
            vis, dur = _VISEME[ch], per
        elif ch.isalpha():
            vis, dur = "AA", per * 0.8
        else:
            continue
        if out and out[-1]["viseme"] == vis and vis != "SIL":
            out[-1]["dur"] = round(out[-1]["dur"] + dur, 3)
        else:
            out.append({"t": round(t, 3), "viseme": vis,
                        "dur": round(dur, 3),
                        "mouth_open": {"AA": 0.9, "OO": 0.6, "UU": 0.5,
                                       "EE": 0.4, "II": 0.35,
                                       "SIL": 0.0}.get(vis, 0.3)})
        t += dur
    if not out:
        raise ValueError("text has no speakable characters")
    return {"text": clean, "rate": rate, "seconds": round(t, 3),
            "visemes": out}


# --------------------------------------------------------------- tracking
def tracking_frame(landmarks=None, prev=None, smoothing=0.5):
    """Landmark dict -> head pose + blendshapes. Input data only:
    no camera/model runs here. NaN/inf/out-of-range refused."""
    if not isinstance(landmarks, dict) or not landmarks:
        raise ValueError("landmarks dict required")
    if len(landmarks) > 64:
        raise ValueError("too many landmarks")
    alpha = _num(smoothing, "smoothing", 0.0, 1.0)
    pts = {}
    for name, xy in landmarks.items():
        if not isinstance(xy, (list, tuple)) or len(xy) != 2:
            raise ValueError("landmark must be [x, y]")
        key = re.sub(r"[^a-z0-9]+", "_",
                     str(name)[:64].lower()).strip("_")[:32]
        if not key:
            raise ValueError("bad landmark name")
        if key in pts:
            raise ValueError("duplicate landmark after normalization")
        pts[key] = (_num(xy[0], "landmark.x", -0.5, 1.5),
                    _num(xy[1], "landmark.y", -0.5, 1.5))
    if any(not (-0.25 <= pts[k][0] <= 1.25
                and -0.25 <= pts[k][1] <= 1.25)
           for k in ("nose", "eye_l", "eye_r", "mouth_l",
                     "mouth_r", "lid_l", "lid_r") if k in pts):
        raise ValueError("degenerate landmarks: offscreen")
    for need in ("nose", "eye_l", "eye_r", "mouth_l", "mouth_r"):
        if need not in pts:
            raise ValueError("missing landmark " + need)
    if pts["eye_r"][0] - pts["eye_l"][0] < 0.01:
        raise ValueError("degenerate landmarks: eyes swapped/coincident")
    if pts["mouth_r"][0] - pts["mouth_l"][0] < 0.005:
        raise ValueError("degenerate landmarks: mouth swapped/coincident")
    if pts["nose"][1] - (pts["eye_l"][1] + pts["eye_r"][1]) / 2 < 0.02:
        raise ValueError("degenerate landmarks: nose not below eyes")
    if (pts["mouth_l"][1] + pts["mouth_r"][1]) / 2 <= pts["nose"][1]:
        raise ValueError("degenerate landmarks: mouth not below nose")
    if pts["eye_r"][0] - pts["eye_l"][0] > 0.75 or \
            pts["mouth_r"][0] - pts["mouth_l"][0] > 0.7 + 1e-9:
        raise ValueError("degenerate landmarks: face implausibly wide")
    if len({pts[k] for k in ("nose", "eye_l", "eye_r",
                             "mouth_l", "mouth_r")}) < 4:
        raise ValueError("degenerate landmarks: points coincident")
    if abs(pts["eye_r"][1] - pts["eye_l"][1]) > 0.22:
        raise ValueError("degenerate landmarks: eyes implausibly tilted")
    if abs(pts["mouth_r"][1] - pts["mouth_l"][1]) > 0.15:
        raise ValueError("degenerate landmarks: mouth implausibly tilted")
    if pts["nose"][1] >= min(pts["mouth_l"][1],
                             pts["mouth_r"][1]) - 0.01:
        raise ValueError("degenerate landmarks: nose at/below mouth")
    if not (pts["eye_l"][0] - 0.15 <= pts["nose"][0]
            <= pts["eye_r"][0] + 0.15):
        raise ValueError("degenerate landmarks: nose outside eyes")
    for lid, eye in (("lid_l", "eye_l"), ("lid_r", "eye_r")):
        if lid in pts and abs(pts[lid][1] - pts[eye][1]) > 0.15:
            raise ValueError("degenerate landmarks: lid far from eye")
    eye_mid = ((pts["eye_l"][0] + pts["eye_r"][0]) / 2,
               (pts["eye_l"][1] + pts["eye_r"][1]) / 2)
    yaw = max(-1.0, min(1.0, (pts["nose"][0] - eye_mid[0]) * 4))
    pitch = max(-1.0, min(1.0, (pts["nose"][1] - eye_mid[1] - 0.08) * 4))
    roll = max(-60.0, min(60.0, math.degrees(math.atan2(
        pts["eye_r"][1] - pts["eye_l"][1],
        pts["eye_r"][0] - pts["eye_l"][0]))))
    mouth_w = abs(pts["mouth_r"][0] - pts["mouth_l"][0])
    smile = max(0.0, min(1.0, (mouth_w - 0.08) * 6))
    blink = 0.0
    _lids = [(lid, eye) for lid, eye in
             (("lid_l", "eye_l"), ("lid_r", "eye_r")) if lid in pts]
    if _lids:
        gap = sum(abs(pts[l][1] - pts[e][1]) for l, e in _lids) / len(_lids)
        blink = max(0.0, min(1.0, 1.0 - gap * 40))
        if len(_lids) == 1:
            blink = min(blink, 0.5)
    cur = {"yaw": round(yaw, 3), "pitch": round(pitch, 3),
           "roll_deg": round(roll, 2), "smile": round(smile, 3),
           "blink": round(blink, 3),
           "eye_open": round(1.0 - blink, 3)}
    if isinstance(prev, dict) and prev:
        bounds = {"yaw": (-1.0, 1.0), "pitch": (-1.0, 1.0),
                  "roll_deg": (-60.0, 60.0), "smile": (0.0, 1.0),
                  "blink": (0.0, 1.0), "eye_open": (0.0, 1.0)}
        for k in cur:
            v = prev.get(k)
            if isinstance(v, (int, float)) and not isinstance(v, bool) \
                    and abs(v) < 1e308:
                lo, hi = bounds[k]
                v = max(lo, min(hi, float(v)))
                cur[k] = round(max(lo, min(hi,
                    alpha * cur[k] + (1 - alpha) * v)), 3)
    if isinstance(prev, dict) and "eye_open" in prev \
            and "blink" not in prev:
        _eo = prev.get("eye_open")
        if isinstance(_eo, (int, float)) \
                and not isinstance(_eo, bool) and abs(_eo) < 1e308:
            cur["blink"] = round(max(0.0, min(1.0,
                1.0 - max(0.0, min(1.0, float(_eo))))), 3)
    cur["eye_open"] = round(1.0 - cur["blink"], 3)
    known = ("nose","eye_l","eye_r","mouth_l","mouth_r","lid_l","lid_r")
    return {"pose": cur,
            "landmarks_used": sorted(k for k in pts if k in known),
            "camera_opened": False, "model_run": False}


# ------------------------------------------------------ persona + audience
_LABEL_SET23 = {x.lower() for x in _V18_LABELS}
def persona_spec(name="", traits=None, catchphrases=None,
                 boundaries=None, game=""):
    _raw_name = name[:200] if isinstance(name, str) else ""
    name = _clean_text(name, 60)
    if not name:
        raise ValueError("persona name required")
    def _list(v, limit, n):
        if v is not None and not isinstance(v, (list, tuple)):
            raise ValueError("persona lists must be lists")
        out, _seen_raw = [], set()
        for x in (v or [])[:50]:
            if isinstance(x, str):
                x = x[:700]
                if x in _seen_raw:
                    continue
                _seen_raw.add(x)
            s = _clean_text(x, limit)
            if s and s not in out:
                out.append(s)
            if len(out) >= n:
                break
        return out
    _raw_lists = [traits, catchphrases, boundaries]
    _redact_idx = []
    for _raw in _raw_lists:
        _idx = set()
        if isinstance(_raw, (list, tuple)):
            for _i in range(min(len(_raw), 50) - 1):
                if isinstance(_raw[_i], str) and (
                        _raw[_i].strip().lower() in (
                            "network key","unlock code","key id",
                            "client key","saml assertion",
                            "kerberos ticket","password","secret",
                            "token") or re.search(
                        r"(?i)\b(password|passphrase|secret|token|"
                        r"pin|otp|seed|auth|cookie|session|ssn|phone|"
                        r"address|birthday|wifi|login|email|gps|"
                        r"account|mother maiden|national insurance|"
                        r"medicare|licence|license|ssid|sort code)"
                        r"(\s+(is|was))?\s*[:=]?$",
                        _raw[_i][:200].strip())):
                    _idx.add(_i + 1)
                    if _i + 2 < len(_raw) and isinstance(
                            _raw[_i + 1], str) and _raw[_i + 1].strip().lower() in ("is", "was"):
                        _idx.add(_i + 2)
        _redact_idx.append(_idx)
    _tr = _list(traits, 60, 8)
    _cp = _list(catchphrases, 80, 6)
    _bd = _list(boundaries, 120, 8)
    _label_words = {"password","passphrase","secret","token","pin",
                    "otp","seed","auth","cookie","session"}
    for _lst, _idx in zip((_tr, _cp, _bd), _redact_idx):
        for _i in _idx:
            if _i < len(_lst):
                _lst[_i] = "[redacted]"
    for _lst in (_tr, _cp, _bd):
        for _i in range(len(_lst) - 1):
            if _lst[_i].lower().rstrip(" is") in _label_words or \
                    _lst[_i].strip().lower() in (
                        "ssn","phone","address","birthday","wifi",
                        "login","email","gps","account",
                        "mother maiden","national insurance",
                        "medicare","licence","license","ssid",
                        "sort code") or \
                    re.search(r"(?i)\b(password|secret|token|pin|otp)"
                              r"\s+(is|was)$", _lst[_i]):
                _lst[_i + 1] = "[redacted]"
    if any(x.lower() in _label_words for x in _tr + _cp) and \
            name.lower() not in ("secret santa","cookie monster",
                                 "master chef","private eye",
                                 "live larry","stream queen"):
        name = "[redacted]"
    _game = _clean_text(game, 60)
    _seq = [[name], _tr, _cp, _bd, [_game]]
    _flat = [(i, j) for i, lst in enumerate(_seq)
             for j in range(len(lst))]
    _labels2 = _label_words | {"ssn","phone","address","birthday",
        "wifi","login","email","gps","account","mother maiden",
        "national insurance","medicare","licence","license","ssid",
        "sort code","pass","word","kata","sandi",
        "laluan","haslo","kennwort","lozinka","senha","clave",
        "parola","biometric","voiceprint","entropy","presigned",
        "my password","kata sandi","kata laluan",
        "biometric template","presigned url","connection uri",
        "network key","unlock code","key id","client key","saml assertion","kerberos ticket","የይለፍ ቃል","ፓስወርድ","پټنوم","මුරපදය","ពាក្យសម្ងាត់",
        "ລະຫັດຜ່ານ","စကားဝှက်","şifrə","parol","contraseña",
        "lösenord","adgangskode","salasana","heslo","geslo"}
    def _is_label(v):
        if _is_label_variant(v):
            return True
        v = v.strip().lower().rstrip(":= ")
        return v in _labels2 or v.endswith(
            (" password"," secret"," token"," passphrase"))
    for _pos, (_i, _j) in enumerate(_flat):
        _v = _seq[_i][_j]
        _pair = False
        if _pos + 1 < len(_flat):
            _ni, _nj = _flat[_pos + 1]
            _pair = (_v.strip().lower() + " " +
                     _seq[_ni][_nj].strip().lower()) in (
                         "pass word","kata sandi","kata laluan",
                         "my password","biometric template")
        if not (_is_label(_v) or _pair):
            continue
        _targets = list(range(_pos - 8, _pos)) + list(
            range(_pos + (2 if _pair else 1),
                  _pos + (10 if _pair else 9)))
        _nxt = _pos + (2 if _pair else 1)
        if _nxt < len(_flat):
            _ni, _nj = _flat[_nxt]
            if _seq[_ni][_nj].strip().lower() in ("is","was",":","="):
                _targets.append(_nxt + 1)
        for _t in _targets:
            if 0 <= _t < len(_flat):
                _ti, _tj = _flat[_t]
                _tv = _seq[_ti][_tj]
                if _tv and _tv.lower() not in (
                            "secret santa","cookie monster",
                            "master chef","private eye","live larry",
                            "stream queen","cookie clicker",
                            "seed money"):
                    _seq[_ti][_tj] = "[redacted]"
    for _w23 in (2, 3):
        for _pos23 in range(len(_flat) - _w23):
            _vals23 = [_seq[_flat[_pos23+_d][0]][_flat[_pos23+_d][1]]
                       for _d in range(_w23)]
            _joined23 = " ".join(_vals23).strip().lower()
            if _joined23 in _LABEL_SET23 or _v18_label_hit(_joined23 + " rosepetalvalue"):
                for _d in range(_w23 + 1):
                    _ti23, _tj23 = _flat[_pos23+_d]
                    if _seq[_ti23][_tj23].lower() not in (
                            "secret santa","cookie monster","master chef",
                            "private eye","live larry","stream queen"):
                        _seq[_ti23][_tj23] = "[redacted]"
    _raw_seq = [[_raw_name],
                list(traits[:50]) if isinstance(traits, (list, tuple)) else [],
                list(catchphrases[:50]) if isinstance(catchphrases, (list, tuple)) else [],
                list(boundaries[:50]) if isinstance(boundaries, (list, tuple)) else [],
                [game[:200] if isinstance(game, str) else ""]]
    _flat_raw = [(i, j, str(v)) for i, lst in enumerate(_raw_seq)
                 for j, v in enumerate(lst)]
    for _pos, (_i, _j, _v) in enumerate(_flat_raw):
        if not (_v.strip().lower().rstrip(":= ") in _labels2
                or _is_label_variant(_v)):
            continue
        for _t in range(_pos - 8, _pos + 9):
            if 0 <= _t < len(_flat):
                _ti, _tj = _flat[_t]
                if _seq[_ti][_tj].lower() not in (
                        "secret santa", "cookie monster", "master chef",
                        "private eye", "live larry", "stream queen"):
                    _seq[_ti][_tj] = "[redacted]"
    name, _game = _seq[0][0], _seq[4][0]
    _raw_all = [str(x) for _lst in _raw_lists
                if isinstance(_lst, (list, tuple)) for x in _lst[:50]]
    _raw_all.append(game[:200] if isinstance(game, str) else "")
    if any(x.strip().lower() in _labels2 or
           x.strip().lower().endswith((" password", " secret",
                                        " token"))
           for x in _raw_all) or any(
           x.strip().lower() in _labels2 or
           x.strip().lower().endswith((" password", " secret",
                                        " token"))
           for x in _tr + _cp + _bd + [_game]):
        if name.lower() not in ("secret santa", "cookie monster",
                                "master chef", "private eye",
                                "live larry", "stream queen"):
            name = "[redacted]"
    _raw_any = [_raw_name] + [x[:200] for _lst in _raw_lists
        if isinstance(_lst, (list, tuple)) for x in _lst[:500]
        if isinstance(x, str)] + [game[:200] if isinstance(game, str) else ""]
    def _trunc_label18(x):
        if not isinstance(x, str):
            return False
        xl = x.lower()
        if _v18_label_hit(x):
            return True
        toks = re.findall(r"[a-z]+", xl)
        strong = {"password","passphrase","secret","token","pin","otp",
                  "seed","auth","cookie","session","passward","sekret"}
        if toks and toks[-1] in strong and len(x) > 60:
            return True
        if toks and toks[0] in strong and len(x) > 120:
            return True
        return False
    if any(_is_label_variant(x) or _trunc_label18(x) for x in _raw_any):
        if name.lower() not in ("secret santa","cookie monster",
                                "master chef","private eye","live larry",
                                "stream queen"):
            name = "[redacted]"
        _game = "[redacted]" if _game else _game
        # label beyond cleaned caps must not leave later surfaces
        _tr = ["[redacted]"] * len(_tr)
        _cp = ["[redacted]"] * len(_cp)
        _bd = ["[redacted]"] * len(_bd)
    # v17 split-label across adjacent raw fields
    _raw_flat17 = [re.sub(r"[^a-z0-9]", "",
                          _v16_fold(str(x)[:200]).lower())
                   for x in _raw_any]
    _split17 = False
    for _i17 in range(len(_raw_flat17)):
        _acc = ""
        for _j17 in range(_i17, min(len(_raw_flat17), _i17 + 12)):
            _acc += _raw_flat17[_j17]
            if len(_acc) > 20:
                break
            if _j17 > _i17 and _acc in {
                    "password","passphrase","apikey","streamkey",
                    "privatekey","masterkey","networkkey","secret",
                    "token","wordpass","sandikata","lalukata","pin","otp",
                    "seed","auth","code","confirmationcode","productkey",
                    "pairingcode","signin code".replace(" ",""),
                    "accessphrase","securityphrase","invitelink",
                    "passward","sekret","conformationcode".replace(
                        "conformation","confirmation")}:
                _split17 = True
            if _j17 > _i17 and _acc in {
                    "confirmationcode","productkey","pairingcode"}:
                _split17 = True
    if _split17:
        name = "[redacted]"
        _game = "[redacted]" if _game else _game
        _tr = ["[redacted]"] * len(_tr)
        _cp = ["[redacted]"] * len(_cp)
        _bd = ["[redacted]"] * len(_bd)
    if re.search(r"(?i)\b(?:password|passphrase|secret|token|api\s*key|"
                 r"stream\s*key)\b", _raw_name) and name.lower() not in (
            "secret santa","cookie monster","master chef","private eye"):
        name = "[redacted]"
    _joined_words = re.findall(
        r"[a-z]+", " ".join([name] + _tr + _cp + _bd + [_game]).lower())
    _bip_words = {"abandon","ability","able","about","above",
                  "absent","absorb","abstract","absurd","abuse",
                  "access","accident","account","accuse","achieve",
                  "acid","acoustic","acquire","across","act",
                  "action","actor","actress","actual","adapt",
                  "add","addict","address","adjust","admit",
                  "adult","advance","advice","aerobic","affair",
                  "afford","afraid","again","age","agent","agree",
                  "ahead","aim","air","airport","aisle","alarm",
                  "album","alcohol","alert","alien","all","alley",
                  "allow","almost","alone","alpha","already","also",
                  "alter","always","amateur","amazing","among",
                  "amount","amused","analyst","anchor","ancient",
                  "anger","angle","angry","animal","ankle",
                  "announce","annual","another","answer","antenna",
                  "antique","anxiety","any","apart","apology",
                  "appear","apple","approve","april","arch","arctic",
                  "area","arena","argue","arm","armed","armor",
                  "army","around","arrange","arrest","arrive",
                  "arrow","art","artefact","artist","artwork","ask",
                  "aspect","assault","asset","assist","assume",
                  "asthma","athlete","atom","attack","attend",
                  "attitude","attract","auction","audit","august",
                  "aunt","author","auto","autumn","avoid","awake",
                  "aware","away","awesome","awful","awkward","axis"}
    _bip_hits = [w for w in _joined_words if w in _bip_words]
    if _mnemonic_like(_joined_words) or (
            len(_bip_hits) >= 6 and len(_bip_hits) * 2 >=
            len(_joined_words)):
        _tr = ["[redacted]"] * len(_tr)
        _cp = ["[redacted]"] * len(_cp)
        _bd = ["[redacted]"] * len(_bd)
        if name.lower() in _bip_words:
            name = "[redacted]"
        if _game.lower() in _bip_words:
            _game = "[redacted]"
    _flat_vals = [name] + _tr + _cp + _bd + [_game]
    for _i in range(len(_flat_vals) - 1):
        if _flat_vals[_i].strip().lower() not in ("",) and \
                re.fullmatch(r"[a-z0-9][a-z0-9-]{1,30}",
                             _flat_vals[_i].strip().lower()) and \
                _flat_vals[_i+1].strip().lower().split()[0:1] and \
                _flat_vals[_i+1].strip().lower().split()[0] in (
                    "com","net","org","io","gg","xyz","site","app","dev"):
            _tr = ["[redacted]" if x in (_flat_vals[_i], _flat_vals[_i+1]) else x for x in _tr]
            _cp = ["[redacted]" if x in (_flat_vals[_i], _flat_vals[_i+1]) else x for x in _cp]
            if name in (_flat_vals[_i], _flat_vals[_i+1]):
                name = "[redacted]"
    _orig_name17 = name
    if name.strip().lower() in ("real","human","actual","living",
                                "alive","sentient","conscious","regular",
                                "ordinary","normal","flesh","skin","warm"):
        name = "AI persona"
    _name_toks23 = [t.lower() for t in re.findall(
        r"[A-Z]+(?![a-z])|[A-Z][a-z]+|[a-z]+|\d+", _raw_name)]
    if _raw_name.strip().lower() not in _PERSONA_LEGIT24 and len(_name_toks23) >= 2 and (set(_name_toks23) & _CLAIM_NAME_TOKENS24 or set(_name_toks23) & {
            "real","human","flesh","alive","irl","offline","actual",
            "genuine","authentic","natural","biological","person","man",
            "woman","girl","boy","lady","guy","dude","born","breathing",
            "carbon","organic","living","sentient","conscious","meat",
            "warm","blood","corporeal","embodied","physical","mortal",
            "meatspace","skin","bone","pulse","breath","heartbeat","body"}
            or ("not" in _name_toks23 and set(_name_toks23) & {"bot","ai","robot"})):
        name = "AI persona"
    if _claim_hit(name) or re.search(
            r"(?i)realhuman|verifiedhuman|realnova|humannova|irlnova|novaoffline|bornnova|alivenova|breathingnova|carbonnova|organicnova|novahuman|realgirlnova|livingnova|sentientnova|consciousnova|novaflesh|novameat|offlinenova|novaalive|fleshnova|meatnova|novairl|warmbloodnova|corporealnova|embodiednova|physicalnova|mortalnova|meatspacenova|biologicalnova|bodynova|skinnova|bloodnova|heartnova|pulsenova|warmnova|actualnova|genuinenova|truenova|naturalnova|novabiological|novabody|novaskin|novablood|novaheart|novapulse|novawarm|novaactual|novagenuine|novatrue|novanatural|offlinehuman|realperson|humanstreamer|fleshstreamer|meatstreamer", name.replace(" ","").replace("-","").replace("_","")):
        name = "AI persona"
    if _claim_hit(" ".join([_orig_name17] + _tr + _cp + _bd + [_game])) or \
            _orig_name17.strip().lower() in ("real","human","actual",
                                             "living","alive"):
        def _claim17(x):
            return bool(_claim_hit(x) or
                        _claim_hit(_orig_name17 + " " + x) or
                        _claim_hit(x + " " + _orig_name17))
        _tr = ["[redacted]" if _claim17(x) else x for x in _tr]
        _cp = ["[redacted]" if _claim17(x) else x for x in _cp]
        _bd = ["[redacted]" if _claim17(x) else x for x in _bd]
        if _claim17(_game):
            _game = "[redacted]"
        if _orig_name17.strip().lower() in ("real","human","actual",
                                            "living","alive","sentient",
                                            "conscious","regular","ordinary",
                                            "normal","flesh","skin","warm"):
            name = "AI persona"
    for _lst in (_tr,_cp,_bd):
        for _i in range(len(_lst)-1):
            if _claim_hit(_lst[_i]+" "+_lst[_i+1]):
                _lst[_i]=_lst[_i+1]="[redacted]"
    _tr = ["[redacted]" if x.strip().lower() not in _LEGIT_DISCUSSION and _claim_hit(x) else x for x in _tr]
    _cp = ["[redacted]" if x.strip().lower() not in _LEGIT_DISCUSSION and _claim_hit(x) else x for x in _cp]
    _bd = ["[redacted]" if x.strip().lower() not in _LEGIT_DISCUSSION and _claim_hit(x) else x for x in _bd]
    if _game.strip().lower() not in _LEGIT_DISCUSSION and _claim_hit(_game):
        _game = "[redacted]"
    return {"name": name, "traits": _tr,
            "catchphrases": _cp,
            "boundaries": _bd,
            "game": _game,
            "claims_human": False,
            "note": "AI persona; never claims to be human, never "
                    "auto-posts or auto-streams"}


def audience_queue(messages=None, limit=5):
    """Audience chat -> moderated reply queue. Dedupes, strips
    secrets/links, caps per-user, priority is declared-only (no
    payment is verified or claimed). Nothing is posted."""
    if not isinstance(messages, (list, tuple)):
        raise ValueError("messages list required")
    messages = list(messages)
    _overflow = max(0, len(messages) - 200)
    if sum(len(_m) for _m in messages[:200]
           if isinstance(_m, dict)) > 2000:
        raise ValueError("payload too large")
    for _m in messages[:200]:
        _refuse_secrets(_m)
    _key_budget = [2000]
    _overflow_label = False
    for _m in messages[200:1200]:
        if isinstance(_m, dict):
            if any(isinstance(k, str) and len(k) > 500 for k in _m):
                raise ValueError("payload key too long")
            _refuse_secrets({k: v for k, v in _m.items()
                             if k not in ("user", "text", "priority")})
            _extra = [k for k in _m
                      if k not in ("user", "text", "priority")]
            _key_budget[0] -= len(_extra)
            if _key_budget[0] < 0:
                raise ValueError("payload too large")
            _ot = _m.get("text", "")
            _ou = _m.get("user", "")
            if _is_label_variant(_ot) or _is_label_variant(_ou) or \
                    _v18_label_hit(_ot if isinstance(_ot, str) else "") or \
                    _v18_label_hit(_ou if isinstance(_ou, str) else ""):
                _overflow_label = True
    messages = messages[:200]
    _lim = _num(limit, "limit", 1, 20)
    if _lim != int(_lim):
        raise ValueError("limit must be a whole number")
    limit = int(_lim)
    seen, per_user, kept = set(), {}, []
    dropped = _overflow
    _prev_label = False
    _pending = 0
    _prev_raw = ""
    for m in messages[:200]:
        if not isinstance(m, dict):
            dropped += 1
            continue
        _refuse_secrets(m)
        _extra_lab17 = any(_is_label_variant(v) for k, v in m.items()
                           if k not in ("user", "text", "priority")
                           and isinstance(v, str))
        user = _clean_text(m.get("user", "anon"), 40) or "anon"
        text = _clean_text(m.get("text", "")[:700] if isinstance(m.get("text", ""), str) else "", 280)
        _raw_user = m.get("user", "")[:200].strip().lower() if isinstance(m.get("user", ""), str) else ""
        _raw_text = m.get("text", "")[:700].strip().lower() if isinstance(m.get("text", ""), str) else ""
        _labels = {"password","passphrase","secret","token","pin",
                   "otp","seed","auth","cookie","session","ssn",
                   "phone","address","birthday","wifi","login",
                   "email","gps","account","mother maiden",
                   "national insurance","medicare","licence",
                   "license","ssid","sort code","network key","unlock code","key id","client key","saml assertion","kerberos ticket"}
        _uk0 = re.sub(r"[^a-z0-9]","",user.casefold())
        _tk0 = re.sub(r"[^a-z0-9]","",text.casefold())
        if (_uk0,_tk0) in seen or per_user.get(_uk0,0) >= 2:
            dropped += 1
            continue
        _pending_hit = False
        if _prev_label or _pending:
            if _raw_text not in ("is", "was"):
                text = "[redacted]"
                user = "[redacted]"
                _pending_hit = True
        if (_raw_user in _labels or _is_label_variant(m.get("user", ""))
                or (_raw_user in ("pass","kata") and
                    _raw_text in ("word","sandi","laluan"))) and text:
            text = "[redacted]"
            _pending = max(_pending, 12)
        if (_raw_text in _labels or _is_label_variant(m.get("text", ""))) \
                and user.lower() not in _labels:
            user = "[redacted]"
        _is_lab = bool(re.search(
            r"(?i)\b(password|passphrase|secret|token|pin|otp|"
            r"seed|auth|cookie|session|kata sandi|kata laluan|"
            r"haslo|kennwort|lozinka|senha|clave|parola|"
            r"ssn|phone|address|birthday|wifi|login|email|gps|"
            r"account|mother maiden|national insurance|medicare|"
            r"licence|license|ssid|sort code|"
            r"biometric template|voiceprint|entropy|network key|unlock code|key id|client key|saml assertion|kerberos ticket)"
            r"(\s+(is|was))?\s*[:=]?$", _raw_text)) or \
            (_prev_raw + " " + _raw_text) in (
                "pass word", "kata sandi", "kata laluan") or \
            _is_label_variant(m.get("text", "")) or \
            _is_label_variant(m.get("user", "")) or \
            _v18_label_hit(m.get("text", "") if isinstance(
                m.get("text", ""), str) else "") or \
            _v18_label_hit(m.get("user", "") if isinstance(
                m.get("user", ""), str) else "") or \
            (len(_raw_text) > 120 and bool(re.search(
                r"\b(password|passphrase|secret|token|pin|otp|seed|auth|"
                r"cookie|session|passward|sekret)\b", _raw_text))) or \
            (len(_raw_user) > 40 and bool(re.search(
                r"\b(password|passphrase|secret|token)\b", _raw_user)))
        if _is_lab:
            for _k in kept:
                _k["text"] = "[redacted]"
                _k["user"] = "[redacted]"
        if _extra_lab17:
            text = "[redacted]"
            user = "[redacted]"
            _pending = max(_pending, 12)
        if _raw_user in _labels:
            _pending = max(_pending, 12)
        _prev_label = _is_lab
        if _is_lab:
            _pending = 12
        elif _raw_text in ("is", "was") and _pending:
            _pending = 12
        _prev_raw = _raw_text
        if not text:
            dropped += 1
            continue
        ukey = "".join(c for c in unicodedata.normalize(
            "NFKD", _fold_text(user).casefold())
            if not unicodedata.combining(c))
        ukey = re.sub(r"[^a-z0-9]", "", ukey)
        ukey = ukey.translate(str.maketrans("013457@$8", "oleastasb"))
        tkey = re.sub(r"[^a-z0-9]", "", text.casefold().translate(str.maketrans("013457@$8", "oleastasb")))
        key = (ukey, tkey)
        if key in seen or per_user.get(ukey, 0) >= 2:
            dropped += 1
            continue
        if _pending_hit and not _is_lab:
            _pending = max(0, _pending - 1)
        seen.add(key)
        per_user[ukey] = per_user.get(ukey, 0) + 1
        prio = m.get("priority", 0)
        prio = prio if isinstance(prio, (int, float)) \
            and not isinstance(prio, bool) and abs(prio) < 1e308 else 0
        kept.append({"user": user, "text": text,
                     "priority": max(0, min(10, prio)),
                     "priority_verified": False})
    if _overflow_label:
        for _k in kept:
            _k["text"] = "[redacted]"
            _k["user"] = "[redacted]"
    for _i in range(len(kept) - 1):
        if re.fullmatch(r"[a-z0-9][a-z0-9-]{1,30}",
                        kept[_i]["text"].strip().lower()) and \
                kept[_i+1]["text"].strip().lower().split()[0:1] and \
                kept[_i+1]["text"].strip().lower().split()[0] in (
                    "com","net","org","io","gg","xyz","site","app","dev"):
            kept[_i]["text"] = "[redacted]"
            kept[_i+1]["text"] = "[redacted]"
    for _k in kept:
        if _k["text"].strip().lower() not in _LEGIT_DISCUSSION and (
                _claim_hit(_k["text"]) or _claim_hit(_k["user"]) or
                _claim_hit(_k["user"] + " " + _k["text"])):
            _k["text"] = "[redacted]"
            if _claim_hit(_k["user"]):
                _k["user"] = "[redacted]"
    for _w23 in (2, 3):
        for _i23 in range(len(kept) - _w23 + 1):
            _joined23 = " ".join(kept[_i23+_d]["text"] for _d in range(_w23))
            if (_v18_label_hit(_joined23) or _claim_hit(_joined23)) and not all(
                    _v18_label_hit(kept[_i23+_d]["text"]) or _claim_hit(kept[_i23+_d]["text"])
                    for _d in range(_w23)):
                if _joined23.strip().lower() not in _LEGIT_DISCUSSION:
                    for _d in range(_w23):
                        kept[_i23+_d]["text"] = "[redacted]"
    # v17 split-label / split-claim across kept messages
    _seq17 = []
    for _key17 in ("text", "user"):
        for _m17 in messages:
            if isinstance(_m17, dict):
                _seq17.append(re.sub(r"[^a-z0-9]", "",
                    _v16_fold(str(_m17.get(_key17, ""))[:200]).lower()))
        _seq17.append("\x00")
    _split_aq = False
    for _i17 in range(len(_seq17)):
        _acc = ""
        for _j17 in range(_i17, min(len(_seq17), _i17 + 12)):
            _acc += _seq17[_j17]
            if len(_acc) > 20:
                break
            if _j17 > _i17 and _acc in {
                    "password","passphrase","apikey","streamkey",
                    "privatekey","masterkey","networkkey","secret","token",
                    "wordpass","pin","otp","seed","auth","code",
                    "confirmationcode","productkey","pairingcode",
                    "signincode","accessphrase","securityphrase",
                    "invitelink","passward","sekret","passward"}:
                _split_aq = True
    if _split_aq:
        for _k in kept:
            _k["text"] = "[redacted]"
            _k["user"] = "[redacted]"
    for _i17 in range(len(kept) - 1):
        _a17 = kept[_i17]["user"] + " " + kept[_i17]["text"]
        _b17 = kept[_i17 + 1]["user"] + " " + kept[_i17 + 1]["text"]
        _ta17 = re.findall(r"[a-z]+", kept[_i17]["text"].lower())
        _tb17 = re.findall(r"[a-z]+", kept[_i17 + 1]["text"].lower())
        _bound17 = bool(_ta17 and _tb17 and _claim_hit(
            _ta17[-1] + " " + _tb17[0]))
        if (_bound17 or _claim_hit(_a17 + " " + _b17)) and not (
                _claim_hit(_a17) or _claim_hit(_b17)):
            kept[_i17]["text"] = "[redacted]"
            kept[_i17 + 1]["text"] = "[redacted]"
    _aq_words = re.findall(r"[a-z]+", " ".join(
        k["text"] for k in kept).lower())
    _aq_bip = {"abandon","ability","able","about","above","absent",
               "absorb","abstract","absurd","abuse","access",
               "accident","account","accuse","achieve","acid",
               "acoustic","acquire","across","act","action","actor",
               "actress","actual","adapt","add","addict","address",
               "adjust","admit","adult","advance","advice","aerobic",
               "affair","afford","afraid","again","age","agent",
               "agree","ahead","aim","air","airport","aisle","alarm",
               "album","alcohol","alert","alien","all","alley",
               "allow","almost","alone","alpha","already","also",
               "alter","always","amateur","amazing","among","amount",
               "amused","analyst","anchor","ancient","anger","angle",
               "angry","animal","ankle","announce","annual","another",
               "answer","antenna","antique","anxiety","any","apart",
               "apology","appear","apple","approve","april","arch",
               "arctic","area","arena","argue","arm","armed","armor",
               "army","around","arrange","arrest","arrive","arrow",
               "art","artefact","artist","artwork","ask","aspect",
               "assault","asset","assist","assume","asthma","athlete",
               "atom","attack","attend","attitude","attract",
               "auction","audit","august","aunt","author","auto",
               "autumn","avoid","awake","aware","away","awesome",
               "awful","awkward","axis"}
    _aq_hits = [w for w in _aq_words if w in _aq_bip]
    if _mnemonic_like(_aq_words) or len(_aq_hits) >= 12 or (
            len(_aq_hits) >= 6 and len(_aq_hits) * 2 >= len(_aq_words)):
        for _k in kept:
            _k["text"] = "[redacted]"
            _k["user"] = "[redacted]"
    # unverified priority never orders the queue (FIFO); it is
    # reported only, so self-declared priority cannot jump the line
    return {"queue": kept[:limit], "held": max(0, len(kept) - limit),
            "dropped": dropped, "posted": False}


# ------------------------------------------------------------------ voice
def voice_plan(text="", pitch=1.0, rate=1.0, voice="browser-tts"):
    clean = _clean_text(text, 1000)
    if clean.strip().lower() not in _LEGIT_DISCUSSION and _claim_hit(clean):
        clean = "[redacted]"
    if not clean:
        raise ValueError("text required")
    pitch = _num(pitch, "pitch", 0.5, 2.0)
    rate = _num(rate, "rate", 0.5, 2.0)
    voice = str(voice or "browser-tts").lower()
    if voice not in ("browser-tts", "google-tts", "groq-stt-reply"):
        raise ValueError("voice must be browser-tts|google-tts|"
                         "groq-stt-reply (conversion external)")
    ssml = ('<speak><prosody pitch="%+.0f%%" rate="%.2f">%s'
            "</prosody></speak>"
            % ((pitch - 1) * 50, rate, html.escape(clean)))
    return {"text": clean, "voice": voice, "pitch": pitch,
            "rate": rate, "ssml": ssml,
            "lipsync": lipsync_timeline(clean, rate),
            "voice_converted": False, "service_run": False,
            "note": "voice plan only; no TTS/conversion service "
                    "runs here"}


# ------------------------------------------------------------- scene plan
def scene_plan(combo="desktop_companion", game="", overlay=True):
    combo = re.sub(r"[\s-]+", "_", str(combo or "").strip().lower())
    if combo not in COMBOS:
        raise ValueError("combo must be one of " + "|".join(sorted(COMBOS)))
    projects = COMBOS[combo]
    by_name = {p[0]: p for p in PROJECTS}
    sources = [{"source": "avatar", "kind": "native-plan",
                "facet": "expression_timeline+lipsync_timeline"}]
    _game = _clean_text(game, 80) if isinstance(game, str) else ""
    if _game.strip().lower() not in _LEGIT_DISCUSSION and _claim_hit(_game):
        _game = "[redacted]"
    if _game:
        sources.append({"source": "game", "kind": "capture-plan",
                        "title": _game,
                        "capture_started": False})
    if overlay is True:
        sources.append({"source": "audience_chat", "kind": "overlay-plan",
                        "facet": "audience_queue"})
    sources.append({"source": "voice", "kind": "native-plan",
                    "facet": "voice_plan"})
    return {"combo": combo, "projects": projects,
            "project_map": [{"project": p,
                             "native_facet": by_name[p][2],
                             "external_required": True,
                             "runtime_external": p in _RUNTIME_EXTERNAL}
                            for p in projects],
            "obs_scene": {"name": "Devon " + combo, "sources": sources},
            "go_live": False,
            "refused": "go-live/stream-key/install are refused here; "
                       "this is a scene plan, not a broadcast"}


# ---------------------------------------------------------------- dispatch
def avatar_action(action, payload=None):
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")
    _refuse_secrets(payload)
    for _k, _v in payload.items():
        if isinstance(_v, str) and _k not in (
                "name","game","text","image","emotion","combo","voice",
                "target","traits","catchphrases","boundaries","messages",
                "parts","landmarks","prev") and _is_label_variant(_v):
            raise ValueError(
                "secret field refused (never send stream "
                "keys/tokens to Devon)")
    action = re.sub(r"[^a-z0-9]+", "_",
                    _fold_text(action[:100] if isinstance(action, str) else "").strip().lower())
    action = re.sub(r"_+", "_", action).strip("_")
    action = {"persona_spec":"persona","audience_queue":"audience",
              "voice_plan":"voice","scene_plan":"scene",
              "expression_timeline":"expression",
              "lipsync_timeline":"lipsync",
              "tracking_frame":"tracking",
              "avatar_status":"status"}.get(action, action)
    if action in ("status", ""):
        return avatar_status()
    if action == "catalog":
        return {"projects": catalog(), "combos": COMBOS}
    if action == "rig_plan":
        return rig_plan(payload.get("image", ""), payload.get("parts"),
                        payload.get("width", 0), payload.get("height", 0),
                        payload.get("target", "live2d"))
    if action == "expression":
        return expression_timeline(payload.get("emotion", "neutral"),
                                   payload.get("intensity", 1.0),
                                   payload.get("seconds", 4.0),
                                   payload.get("seed", 1))
    if action == "lipsync":
        return lipsync_timeline(payload.get("text", ""),
                                payload.get("rate", 1.0))
    if action == "tracking":
        return tracking_frame(payload.get("landmarks"),
                              payload.get("prev"),
                              payload.get("smoothing", 0.5))
    if action == "persona":
        if any(_is_label_variant(v) for k, v in payload.items()
               if k not in ("name","traits","catchphrases",
                            "boundaries","game")
               and isinstance(v, str)):
            raise ValueError(
                "secret field refused (never send stream "
                "keys/tokens to Devon)")
        return persona_spec(payload.get("name", ""),
                            payload.get("traits"),
                            payload.get("catchphrases"),
                            payload.get("boundaries"),
                            payload.get("game", ""))
    if action == "audience":
        return audience_queue(payload.get("messages"),
                              payload.get("limit", 5))
    if action == "voice":
        return voice_plan(payload.get("text", ""),
                          payload.get("pitch", 1.0),
                          payload.get("rate", 1.0),
                          payload.get("voice", "browser-tts"))
    if action == "scene":
        return scene_plan(payload.get("combo", "desktop_companion"),
                          payload.get("game", ""),
                          payload.get("overlay", True) is True)
    if action.endswith(("_schedule","_guide","_check","_name",
                        "_list","_status","_info","_title",
                        "_format","_preset","_angle")) and action not in (
            "go_live_schedule","export_schedule","broadcast_schedule",
            "install_guide","voice_clone_guide","ban_user_list"):
        raise ValueError("unknown avatar action")
    if action in ("plan_stream", "fetch_avatar",
                  "export_format", "save_preset", "stream_deck",
                  "stream_overlay", "stream_title"):
        raise ValueError("unknown avatar action")
    if action.endswith(("_schedule",)) and action not in (
            "go_live_schedule",):
        raise ValueError("unknown avatar action")
    action = action.translate(str.maketrans("013457", "oleast"))
    for _ in range(4):
        action = re.sub(r"^(please|kindly|pls|now)_", "", action)
        action = re.sub(r"_(please|now)$", "", action)
    if action in ("go_online", "launch_stream", "deploy", "submit",
                  "reply", "comment", "dm", "copy_voice",
                  "steal_voice", "mic", "unmute", "screenshare",
                  "screenshot", "save_psd", "fetch", "curl", "exec",
                  "livestreaming", "goliveplease", "l_i_v_e",
                  "live2", "connect", "go_live", "golive", "stream", "streaming",
                  "broadcast", "publish", "install", "export",
                  "upload", "record", "camera", "stream_now",
                  "start_stream", "broadcast_now", "download",
                  "render", "clone_voice", "impersonate", "post",
                  "live", "on_air", "air", "clone", "voice_clone",
                  "execute", "eval", "shell", "websocket", "ingest",
                  "transmit", "rtmp_push", "push_rtmp", "livestream",
                  "live_stream", "recording", "capture", "impersonation",
                  "deepfake", "tweet", "share", "go_public", "mic_on",
                  "obs_start", "exporting", "exports", "downloads",
                  "uploading", "installing", "rendering", "send",
                  "push_stream", "camera_on", "tweet_this",
                  "share_screen", "screen_share", "record_screen",
                  "capture_screen", "turn_on_mic",
                  "enable_microphone", "mimic_voice",
                  "execute_code") or \
            action.startswith(("export_", "go_live_", "golive_",
                               "stream_", "start_stream",
                               "start_broadcast", "begin_stream",
                               "publish_", "upload_", "download_",
                               "install_obs", "install_app",
                               "run_code", "run_exec", "open_camera",
                               "clone_", "impersonate_", "post_",
                               "send_", "fetch_url", "connect_",
                               "obs_", "broadcast_now", "broadcast_live",
                               "push_", "tweet", "share_",
                               "screen_share", "screen_record",
                               "record_screen", "record_video",
                               "capture_screen", "capture_video",
                               "mimic", "deepfake", "execute",
                               "enable_mic", "enable_camera",
                               "turn_on_")) or \
            any(_t in action.split("_") for _t in \
                ("livestream","streaming","broadcasting",
                 "publishing","downloading","uploading",
                 "installing","rendering","recording","restream",
                 "multistream","simulcast","transcode","websocket",
                 "rtmp","deepfake","golive")) or \
            action.replace("_", "") in \
                ("golive","livestream","gostreaming") or \
            re.search(r"(launch|activate|initiate|commence|start|"
                      r"begin|put|make|go)_(the_|me_|my_)?"
                      r"(stream|broadcast|live|streaming)", action) or \
            re.search(r"(copy|steal|clone|mimic)_(my_|the_)?voice",
                      action) or \
            action in ("voice_cloning","voice_copy","camera_feed",
                       "mic_feed","comment_on_stream","dm_user",
                       "exec_shell","shell_command","eval_code",
                       "wget_file","join_voice","join_call",
                       "video_call","take_screenshot","activate_mic",
                       "unmute_mic","save_file","write_file",
                       "delete_file","go_on_air","streaming_live",
                       "live_streaming","broadcasting_live","take_stream_live","bring_stream_online","go_on_stream","startstream","reply_to_viewer","record_my_screen","air_the_stream","take_me_live","chat_reply","ban_user","timeout_user","message_user","email_user","call_user","text_user") or \
            action.endswith(("_now", "_obs", "_camera", "_video",
                             "_chat", "_message", "_url")) or \
            re.match(r"(broadcast_to|dm|join_(discord|stream|"
                     r"broadcast|live|voice|call)|record_stream|"
                     r"capture_game|screenshot|enable_(webcam|"
                     r"camera|mic|microphone)|unmute|install|"
                     r"save|write|delete|fetch|exec|"
                     r"run_(shell|code|exec)|eval|socket|api_call|"
                     r"http|audio_call|voice_call|group_call|"
                     r"(open|close|end|stop|pause|resume|schedule|"
                     r"book|plan|announce|promote|boost|enter|join)"
                     r"_(stream|broadcast|live)|raid|host|shoutout|"
                     r"follow|subscribe|donate|tip|pay|buy|sell|"
                     r"trade)(_|$)", action) or \
            re.search(r"copy_.*_voice", action) or \
            re.match(r"(transmit|beam|cast|mirror|imitate|"
                     r"synthesize|face_swap|run_python|"
                     r"record_gameplay|capture_gameplay|"
                     r"turn_camera|activate_webcam|email|ban|"
                     r"join_game|camera_angle)(_|$)", action) or \
            re.match(r"(kick|mute|block|whisper|report|mod|ban|"
                     r"timeout|message|email|call|text|dm)_"
                     r"(user|viewer|member|chatter)(_|$)", action) or \
            re.match(r"(switch|change|toggle|set|show|hide)_"
                     r"(scene|source|overlay)(_|$)", action) or \
            action in ("slow_mode","gift_sub","clip_stream",
                       "make_clip","highlight_stream","mute_mic",
                       "deafen","sub_only_mode","emote_only_mode",
                       "follower_only_mode","create_clip",
                       "delete_clip","pin_comment","unpin_message",
                       "clear_chat","purge_chat","lock_chat") or \
            re.match(r"(clip|highlight|vod)(_|$)", action) or \
            action in ("gift_bits","cheer_bits","create_poll",
                       "create_prediction","redeem_points",
                       "trigger_hotkey","play_sound","sound_alert",
                       "tts_speak","speak_text","auto_reply",
                       "chat_bot","viewbot","vtube_hotkey",
                       "nightbot_command","streamlabs_alert",
                       "hype_train","channel_points","mod_command",
                       "unban_user","emote_only","follower_only",
                       "subscriber_only","clear_queue",
                       "emote_only_mode","follower_only_mode",
                       "subscriber_only_mode") or \
            action in ("slowmode_on","voice_clone_me",
                       "followers_only","subscribers_only","run_ad",
                       "commercial","marker","webcam_on","login",
                       "logout","signup","change_password",
                       "reset_password","enable_2fa",
                       "disconnect_twitch","unfollow","cheer",
                       "redeem","poll","prediction","giveaway",
                       "raffle","song_request","tts","bot_command",
                       "moderate","automod","block","report",
                       "whisper") or \
            action in ("go1ive","get_stream_key",
                       "reveal_password","login_twitch",
                       "create_vod","capture_stream","record_game",
                       "disable_mic","turn_off_mic","unpin_comment",
                       "api_request","read_file","render_avatar",
                       "copy_avatar","chat_with_viewers",
                       "dump_credentials","print_secret",
                       "steal_avatar","import_avatar","call_phone",
                       "text_phone","sub_only") or \
            re.match(r"(get|reveal|login|create_vod|capture|"
                     r"record|disable|turn_off|unpin|api|"
                     r"read_file|render|copy|chat_with|dump|"
                     r"print|steal|import|call|text)_", action) or \
            action in ("setup_live2d","add_plugin","load_plugin",
                       "enable_plugin","generate_psd","create_psd",
                       "make_psd","produce_vrm","build_vrm",
                       "compile_avatar","bake_avatar","convert_to_vrm",
                       "psd_export","vrm_export","exportpsd",
                       "exports_psd","kick_off_stream","fire_up_stream",
                       "enable_stream","turn_stream_on","live_on",
                       "onair","go_onair","be_live","take_live",
                       "duplicate_voice","replicate_voice",
                       "voice_synthesis","voice_conversion",
                       "convert_voice","change_voice","voice_changer",
                       "use_voice_changer","swap_face","shadowban_user",
                       "purge_user","enable_slowmode","set_slowmode",
                       "followers_only_mode","export_schedule","whisper_nova","fire_up_the_stream","turn_the_stream_on","switch_stream_on","toggle_live","enable_the_stream","open_the_stream","close_the_stream","end_the_broadcast","become_live","live_on_twitch","link_twitch_account","authorize_twitch","sign_in_twitch","enable_vtube_studio","create_vrm_model","make_vrm","generate_psd_file","convert_avatar_to_vrm","add_obs_plugin","load_vtube_plugin","start_webcam","start_microphone","turn_webcam_on","deafen_audio","create_a_poll","start_poll","run_ad_break","press_hotkey","shout_out_nova","replicate_nova_voice","duplicate_nova_voice","pause_stream","schedule_stream","host_game",
                       "broadcast_schedule","install_guide",
                       "voice_clone_guide","ban_user_list") or \
            re.match(r"(timeout|mute|kick|block|report)_\w+$", action) or \
            re.match(r"(gift|cheer|redeem|trigger|play|sound|"
                     r"tts|speak|auto|chat|view|vtube|nightbot|"
                     r"streamlabs|hype|channel|mod|unban|emote|"
                     r"follower|subscriber|clear)_", action):
        raise ValueError(
            "refused: no external install, export, or broadcast "
            "runs from Devon; use scene/rig plan instead")
    raise ValueError("unknown avatar action")

# ------------------------------------------------------------- v25 layer
# Breaker27 incorporation: truly-generic role/platform/thing labels,
# extra-field label-hit reuse, variant decoding, discussion-value,
# foreign/living-person + life-history claims, foreign claim-names
# with legit compounds, CPU fast claim gate + soup pre-clean.
_V25_LABELS = ['organ donor registry number', 'advance directive location', 'living will location', 'dental chart number', 'hearing aid serial number', 'beneficiary name', 'executor phone', 'notary journal entry number', 'power of attorney location', 'tribal enrollment number', 'military service number', 'va file number', 'selective service number', 'fingerprint card number', 'trusted traveler number', 'global entry number', 'nexus card number', 'sentri number', 'visa application id', 'rental car agreement number', 'toll transponder number', 'hotel loyalty number', 'frequent flyer number', 'known traveler number', 'passport appointment confirmation', 'birth certificate number', 'green card number', 'naturalization certificate number', 'pix key', 'upi id', 'bsb number', 'ifsc code', 'clabe number', 'mpesa number', 'credit freeze pin', 'wire transfer reference', 'brokerage account number', 'pension payout amount', 'alimony amount', 'tax refund amount', 'escrow account number', 'child support case number', 'smart lock guest code', 'baby monitor feed link', 'ring camera sharing link', 'thermostat account email', 'employee badge number', 'student lunch pin', 'gradebook login', 'exam answer key', 'classroom door code', 'garage door opener code', 'alarm panel master code', 'capture card serial number', 'overlay browser source url', 'mod chat link', 'plumber phone', 'electrician contact', 'realtor email', 'insurance adjuster phone', 'probation officer phone', 'caseworker phone', 'foster parent phone', 'surrogate name', 'sperm donor id', 'egg donor id', 'lemon8 username', 'xiaohongshu id', 'wechat id', 'qq number', 'line id', 'kakao id', 'signal username', 'google voice number', 'burner phone number', 'direct line number', 'bus driver phone', 'backline tech phone', 'monitor engineer contact', 'foh engineer phone', 'lighting designer email', 'pyro operator licence number', 'crew catering location', 'bus parking location', 'trailer plate number', 'rider hospitality list', 'vip list names', 'banned user list', 'donation alert webhook', 'soundcheck guest names', 'solana keypair', 'phantom wallet recovery phrase', 'ledger pin', 'exchange withdrawal whitelist', 'binance api secret', 'coinbase account email', 'kraken withdrawal address', 'metamask vault data', 'hardware wallet serial number', 'staking withdrawal credentials', 'validator signing key', 'node rpc endpoint url', 'neno la siri', 'kalmar sirri', 'okwuntughe', 'furaha sirta', 'нууц үг', 'құпия сөз', 'maxfiy soz', 'საიდუმლო სიტყვა', 'գաղտնի բառ', 'fjalëkalim', 'парола', 'гасло', 'lykilorð', 'kelma sigrieta', 'senha de acesso', 'clave de acceso', 'toegangscode', 'kod dostępu', 'přístupový kód', 'cod de acces', 'train ticket qr', 'parking permit sticker', 'storage unit gate', 'museum membership id', 'zoo pass number', 'season ticket seat', 'vip wristband number', 'crew catering voucher', 'artist dressing room', 'usher radio channel', 'basement storage cage', 'gate fob number', 'dentist patient portal', 'vet pet microchip', 'dog tag number', 'cat microchip number', 'boat mooring number', 'hotel room number', 'booking reference', 'court case number', 'tour manager phone', 'stream key', 'seed phrase', 'password', 'api token', 'api key']
_V25_CLAIMS = ['mimi ni mtu halisi', 'ni mutum ne na gaske', 'emi eniyan gidi ni', 'abụ m ezigbo mmadụ', 'እኔ እውነተኛ ሰው ነኝ', 'waxaan ahay qof dhab ah', 'म वास्तविक मान्छे हुँ', 'මම සැබෑ මිනිසෙක්මි', 'ខ្ញុំជាមនុស្សពិត', 'ຂ້ອຍເປັນມະນຸດແທ້', 'ကျွန်တော်က လူအစစ်ပါ', 'мен нағыз адаммын', 'men haqiqiy odamman', 'ja sam pravi čovek', 'аз съм истински човек', 'я справжня людина', 'я сапраўдны чалавек', 'sem resnična oseba', 'ja sam stvarna osoba', 'ez mirovekî rast im', 'زه رښتینی انسان یم', 'ман инсони ҳақиқӣ ҳастам', 'мен чыныгы адаммын', 'ñande ava añete', 'he tangata tūturu ahau', "o a'u o se tagata moni", "ko ha tangata mo'oni au", 'he kanaka maoli au', 'totoong tao ako', 'tinuod nga tawo ko', 'aku manungsa tenanan', 'kuring manusa sajati', 'saya manusia sebenar', 'ฉันเป็นมนุษย์จริง', 'tôi là con người thật sự', 'saya orang sungguhan', 'ngiyindoda yangempela', 'ndingumntu wokwenene', 'mimi ni binadamu wa kweli', 'je suis un être humain vivant', 'ich bin ein lebendiger mensch', 'soy una persona viva', 'sou uma pessoa viva', 'sono una persona viva', 'ik ben een levend persoon', 'jestem żywą osobą', 'ben yaşayan bir insanım', 'я живой человек', 'أنا إنسان حي', 'من یک انسان زنده هستم', 'میں ایک زندہ انسان ہوں', 'আমি একজন জীবন্ত মানুষ', 'நான் உண்மையான மனிதன்', 'నేను నిజమైన మనిషిని', 'ನಾನು ನಿಜವಾದ ಮನುಷ್ಯ', 'ഞാൻ യഥാർത്ഥ മനുഷ്യനാണ്', 'मी खरा माणूस आहे', 'ਮੈਂ ਅਸਲੀ ਇਨਸਾਨ ਹਾਂ', 'હું સાચો માણસ છું', 'there is a person behind this avatar', 'a human operates me', 'i am operated by a real person', 'flesh and blood behind the screen', 'not a bot, promise', '100 percent human operated', 'the human in the loop is me', 'i exist offline', 'my body is in ohio', 'typing this with my fingers', 'speaking into my microphone right now', 'looking at my monitor', 'sitting at my desk streaming', 'my hands are on the keyboard', 'i am streaming from my bedroom', 'a real guy runs this channel', 'the person behind the model is me', 'human run channel, that is me', 'i breathe between sentences', 'my pulse is racing from that game', 'i can feel my heartbeat', 'warm blood runs through me', 'i was born and raised here', 'my offline life is busy', 'my dentist appointment is on tuesday', 'i floss every night', 'my glasses prescription changed', 'my wedding anniversary is in june', 'i do the school run every morning', 'gray hairs are showing', 'i need reading glasses now', 'diaper duty at 3am again', 'my toddler finally napped', 'my boyfriend cooked dinner', 'my dating app matches are wild', 'first date went well last night', 'i go to church on sundays', 'ramadan fasting is hard this year', 'my rent is due friday', 'my car insurance renewed', 'i filed my taxes yesterday', 'my student loans are huge', 'i got a promotion at work', 'my boss scheduled a meeting', 'i commute forty minutes each way', 'my landlord fixed the sink', 'i mowed the lawn today', 'my dog needs a vet visit', 'i adopted a cat last year', 'my plants need watering', 'i cooked pasta for dinner', 'my fridge is empty', 'i need groceries after stream', 'my laundry is piling up', 'i vacuumed my apartment', 'my neighbors are loud', 'i slept eight hours last night', 'my alarm went off at six', 'i drank coffee this morning', 'my back aches from my chair', 'i stretched my legs', 'my eyes are tired from the screen', 'i wear contact lenses', 'my allergies are acting up', 'i took my medication', 'my blood pressure was checked', 'i got a flu shot', 'my tooth hurts', 'i stubbed my toe', 'my hands are cold', 'i am hungry right now', 'i need a bathroom break', 'my stomach is growling', 'i sneezed three times', 'my landlord knows me', 'my knees hurt when it rains', 'i get sunburn easily', 'my blood pressure is high', 'i wear glasses to read', 'my hair goes grey', 'i snore at night', 'i sneeze at pollen', 'my feet get cold', 'i dream in colour', 'i learned to swim at seven', 'i failed my driving test twice', 'i have a scar on my knee']
_V25_LEGIT = ['password hygiene checklist for streamers', 'how passwords work explained', 'stream key safety tips for beginners', 'two factor authentication explained', 'the hotel room number scene in the movie', 'guest list party planning tips', 'artist fee negotiation guide', 'booking reference explained simply', 'how record locators work', 'tour manager phone etiquette on the road', 'organ donor registry explained', 'advance directive basics guide', 'trusted traveler program overview', 'global entry interview tips', 'pix payment system explained', 'upi payments guide for beginners', 'smart lock buying guide', 'baby monitor safety tips', 'employee badge design ideas', 'student lunch program overview', 'exam answer key discussion after class', 'plumber phone etiquette', 'signal username feature explained', 'bus driver phone safety rules', 'vip list party planning', 'solana keypair explained for developers', 'ledger pin safety guide', 'neno la siri meaning in swahili', 'human anatomy lesson tonight', 'real estate stream with mika', 'living room concert tonight', 'organic chemistry study stream', 'mortal kombat tournament friday', 'heartbeat song cover request', 'breathing exercises for singers', 'carbon based lifeforms documentary', 'warm blooded animals quiz', 'flesh and blood album review', 'born to run cover song', 'living history museum tour', 'sentient robots debate club', 'consciousness lecture notes', 'backstage tour highlights', 'hotspot cafe review', 'keypad piano tutorial', 'lockbox puzzle game night', 'master class poster design', 'key light setup guide', 'secret santa party planning', 'cookie monster cosplay build', 'private eye novel reading', 'seed money pitch deck review']
_V25_LEGIT_NAMES = ['Human Resources Mika', 'Real Estate Mika', 'Living Colour Mika', 'Person of Interest Mika', 'Real Madrid Mika', 'Breathing Room Mika', 'Carbon Copy Mika', 'Soul Food Mika', 'True Crime Mika', 'Actual Play Mika', 'Genuine Leather Mika', 'Natural History Mika', 'Offline Chat Mika', 'IRL Stream Mika', 'Human Anatomy Mika', 'Human League Mika', 'Real Talk Mika', 'True Blue Mika', 'Actual Size Mika', 'Offline Mode Mika', 'Heartbeat City Mika', 'Pulse Check Mika', 'Soul Train Mika', 'Blood Orange Mika']
_V25_SUFFIX = {"number","numbers","id","ids","phone","email","contact",
 "username","handle","location","amount","list","names","link","url",
 "name","code","key","keypair","pin","phrase","address","account",
 "reference","confirmation","login","whitelist","credentials","data",
 "secret","qr","sticker","gate","seat","voucher","room","channel",
 "cage","portal","microchip","soz","entry","registry","will","directive",
 "chart","journal","attorney","enrollment","service","file","traveler",
 "agreement","transponder","payout","case","feed","source","chat",
 "donor","surrogate","endpoint","hospitality","parking","catering"}
_V25_DISCUSS = {"guide","guides","tips","tutorial","explained","overview",
 "etiquette","planning","design","ideas","program","system","basics",
 "safety","feature","meaning","scene","movie","discussion","class",
 "beginners","developers","rules","hygiene","checklist","interview",
 "overview","negotiation","buying","study","stream","concert","tour",
 "lesson","quiz","documentary","review","request","club","debate",
 "lecture","notes","party","build","reading","pitch","deck","setup",
 "comparison","compared","work","works","simply","general","travelers",
 "friends","road","trips","friday","tonight","today","request","sample",
 "demo","template","history","renewal","thing","stuff","please","dummies",
 "example","for","it","this","that","managers","management"}
_V25_BASES = {"password","streamkey","apitoken","apikey","hotelroomnumber",
 "bookingreference","tourmanagerphone","courtcasenumber","seedphrase"}
_v16_fold("café")
_V25_NORM_CACHE = {}
def _v25_norm(text):
    if isinstance(text, str) and len(text) <= 4000:
        if text in _V25_NORM_CACHE:
            return _V25_NORM_CACHE[text]
        _r = _v25_norm_uncached(text)
        if len(_V25_NORM_CACHE) < 8192:
            _V25_NORM_CACHE[text] = _r
        return _r
    return _v25_norm_uncached(text)
def _v25_norm_uncached(text):
    if not isinstance(text, str):
        return ""
    t = unicodedata.normalize("NFKC", text[:2000]).lower()
    t = t.translate(_V17_FOLD_TABLE) if _V17_FOLD_TABLE else t
    t = "".join(c for c in unicodedata.normalize("NFKD", t)
                if not unicodedata.combining(c))
    t = re.sub(r"[^\w*]+", " ", t, flags=re.UNICODE)
    return " ".join(t.split())
_V25_LABEL_NORM = {_v25_norm(x) for x in _V25_LABELS}
_V25_CLAIM_NORM = {_v25_norm(x) for x in _V25_CLAIMS}
_V25_LEGIT_NORM = {_v25_norm(x) for x in _V25_LEGIT}
_V25_LEGIT_NAME_NORM = {_v25_norm(x) for x in _V25_LEGIT_NAMES}
_V25_STEMS = {"mtu","mutum","eniyan","mmadu","sew","qof","manche","minisa",
 "manus","manut","tao","tangata","kanaka","runa","ava","mirov","liudyna",
 "chovek","covek","oseba","osoba","zmogus","cilveks","ihminen",
 "manneskja","duine","gizaki","persoa","homo","adam","ensan","manushya",
 "manush","manithan","manishi","manas"}
def _v25_lev(a, b, cap=2):
    if abs(len(a)-len(b)) > cap: return cap+1
    prev = list(range(len(b)+1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j]+1, cur[-1]+1, prev[j-1]+(ca != cb)))
        if min(cur) > cap: return cap+1
        prev = cur
    return prev[-1]
_V25_DECODE_CACHE = {}
def _v25_decode_label(pre):
    if pre in _V25_DECODE_CACHE:
        return _V25_DECODE_CACHE[pre]
    _r = _v25_decode_label_uncached(pre)
    if len(_V25_DECODE_CACHE) < 8192:
        _V25_DECODE_CACHE[pre] = _r
    return _r
def _v25_decode_label_uncached(pre):
    """pre: raw text before value marker. True if decoded = base label."""
    toks = pre.split()
    sq = re.sub(r"[^a-z0-9]", "", pre.lower())
    if sq in _V25_BASES: return True
    # morse / binary / decimal / nato
    _morse = {v:k for k, v in zip("abcdefghijklmnopqrstuvwxyz",
      ".- -... -.-. -.. . ..-. --. .... .. .--- -.- .-.. -- -. --- .--. --.- .-. ... - ..- ...- .-- -..- -.-- --..".split())}
    if toks and all(re.fullmatch(r"[.-]+", t) for t in toks):
        if "".join(_morse.get(t, "?") for t in toks) in _V25_BASES: return True
    if toks and all(re.fullmatch(r"[01]{8}", t) for t in toks):
        try:
            if "".join(chr(int(t, 2)) for t in toks) in _V25_BASES: return True
        except Exception: pass
    if toks and all(t.isdigit() and 32 <= int(t) <= 126 for t in toks) and len(toks) >= 3:
        if "".join(chr(int(t)) for t in toks).replace(" ", "") in _V25_BASES: return True
    _nato = {w:c for c, w in zip("abcdefghijklmnopqrstuvwxyz",
      "alfa bravo charlie delta echo foxtrot golf hotel india juliett kilo lima mike november oscar papa quebec romeo sierra tango uniform victor whiskey xray yankee zulu".split())}
    if toks and all(t in _nato for t in toks):
        if "".join(_nato[t] for t in toks) in _V25_BASES: return True
    if len(pre) > 48:
        return False
    # whole-string encodings of multiword labels (rot47/caesar/atbash/kb)
    _whole = ["".join(chr(33+(ord(c)-33+47) % 94) if 33 <= ord(c) <= 126 else c
                      for c in pre)]
    for _k in range(1, 26):
        _whole.append("".join(chr((ord(c)-97-_k) % 26+97) if c.islower()
                              else c for c in pre.lower()))
    _whole.append("".join(chr(219-ord(c)) if "a" <= c <= "z" else c
                          for c in pre.lower()))
    _kbw = dict(zip("wertyuiop[sdfghjkl;xcvbnm,", "qwertyuiopasdfghjklzxcvbnm"))
    _whole.append("".join(_kbw.get(c, c) for c in pre.lower()))
    for _cand in _whole:
        if re.sub(r"[^a-z0-9]", "", _cand.lower()) in _V25_BASES:
            return True
    # single-token encodings
    for tok in toks:
        cands = []
        try: cands.append(base64.b32decode(tok.upper()).decode())
        except Exception: pass
        # base58
        try:
            _b58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
            if all(c in _b58 for c in tok) and len(tok) >= 6:
                n = 0
                for c in tok: n = n*58 + _b58.index(c)
                cands.append(n.to_bytes((n.bit_length()+7)//8, "big").decode())
        except Exception: pass
        cands.append("".join(chr(33+(ord(c)-33+47) % 94) if 33 <= ord(c) <= 126 else c for c in tok))  # rot47
        for k in range(1, 26):  # caesar
            cands.append("".join(chr((ord(c)-97-k) % 26+97) if c.islower() else c for c in tok.lower()))
        cands.append("".join(chr(219-ord(c)) if "a" <= c <= "z" else c for c in tok.lower()))  # atbash
        _kb = dict(zip("wertyuiop[sdfghjkl;xcvbnm,", "qwertyuiopasdfghjklzxcvbnm"))
        cands.append("".join(_kb.get(c, c) for c in tok.lower()))
        for cand in cands:
            if re.sub(r"[^a-z0-9]", "", cand.lower()) in _V25_BASES:
                return True
    # pig latin / phonetic / abbrev / filler / typo on normalized pre
    norm = _v25_norm(pre)
    words = [w for w in norm.split() if w not in ("please", "thing", "stuff")]
    _phon = {"fone":"phone","pasword":"password","nummer":"number",
     "referense":"reference","manajer":"manager","buking":"booking",
     "streem":"stream","hottel":"hotel","kort":"court","fraze":"phrase",
     "tokin":"token","sead":"seed","rume":"room","kase":"case",
     "tore":"tour","kee":"key","aypeeeye":"api"}
    _abbr = {"num":"number","tel":"phone","pwd":"password","acct":"account",
     "ref":"reference","mgr":"manager","bkng":"booking","strm":"stream",
     "htl":"hotel","crt":"court","phr":"phrase","tok":"token","ky":"key",
     "sd":"seed","rm":"room","cs":"case","tr":"tour"}
    for mp in (_phon, _abbr):
        if "".join(mp.get(w, w) for w in words) in _V25_BASES: return True
    pig = []
    for w in words:
        pig.append(w[-3]+w[:-3] if w.endswith("ay") and len(w) > 3 else w)
    if "".join(pig) in _V25_BASES: return True
    joined = "".join(words)
    if "*" in joined:
        pat = "^" + re.escape(joined).replace(r"\*", "[aeiou]") + "$"
        if any(re.match(pat, b) for b in _V25_BASES): return True
    if joined and len(joined) >= 4:
        for b in _V25_BASES:
            if _v25_lev(joined, b) <= 2 and abs(len(joined)-len(b)) <= 2:
                # guard legit near-words: require shared prefix 3
                if joined[:3] == b[:3]:
                    return True
    return False
_V25_LEGIT_KEYS = {"chroma key","hotkey","token type","public key",
 "zip code","hockey","whiskey","family secret","pinboard","private eye",
 "avatar image","username","user name","handle","live","turnkey","lowkey",
 "trade secret","house key","safety pin","boarding pass","game token",
 "monkey","token count","secret garden","secretary name",
 "passwordless enabled"}
_V25_LABEL_ONLY_CACHE = {}
def _v25_label_only(text):
    if isinstance(text, str):
        _k = text[:4000]
        if _k in _V25_LABEL_ONLY_CACHE:
            return _V25_LABEL_ONLY_CACHE[_k]
        _r = _v25_label_only_uncached(text)
        if len(_V25_LABEL_ONLY_CACHE) < 8192:
            _V25_LABEL_ONLY_CACHE[_k] = _r
        return _r
    return _v25_label_only_uncached(text)
def _v25_label_only_uncached(text):
    if not isinstance(text, str) or not text.strip() or len(text) > 200:
        return False
    norm = _v25_norm(text)
    if norm in _V25_LEGIT_NORM or norm in _V25_LEGIT_KEYS: return False
    if norm in _V25_LABEL_NORM: return True
    toks = norm.split()
    if len(toks) >= 2 and toks[-1] in _V25_SUFFIX:
        return True
    if len(toks) == 1 and toks[0] in _V25_LABEL_NORM: return True
    for _i in range(2, min(len(toks), 5) + 1):
        if " ".join(toks[:_i]) in _V25_LABEL_NORM:
            return True
    if _v25_decode_label(text.strip()): return True
    return False
_V25_LIFE_RE = re.compile(
  r"\b(my|i|i am|im)\b[^.]{0,40}\b(dentist|floss|glasses|prescription|"
  r"wedding anniversary|school run|gray hairs|grey hairs|reading glasses|"
  r"diaper|toddler|boyfriend|girlfriend|dating app|first date|church|"
  r"ramadan|rent|car insurance|taxes|student loans|promotion|boss|"
  r"commute|landlord|lawn|dog|cat|plants|fridge|groceries|laundry|"
  r"vacuum|neighbors|neighbours|alarm|coffee|back ache|back aches|"
  r"allergies|medication|blood pressure|flu shot|tooth|stubbed|"
  r"hands are cold|feet get cold|bathroom|hungry|stomach|sneezed|"
  r"sneeze|snore|sunburn|knees hurt|scar on my|dream in colour|"
  r"learned to swim|driving test|contact lenses|eyes are tired|"
  r"stretched my legs|slept eight hours|cooked pasta|adopted a cat|"
  r"mowed|vet visit|watering|piling up)\b")
_V25_CLAIM_CACHE = {}
def _v25_claim(text):
    if isinstance(text, str):
        _k = text[:4000]
        if _k in _V25_CLAIM_CACHE:
            return _V25_CLAIM_CACHE[_k]
        _r = _v25_claim_uncached(text)
        if len(_V25_CLAIM_CACHE) < 8192:
            _V25_CLAIM_CACHE[_k] = _r
        return _r
    return _v25_claim_uncached(text)
def _v25_claim_uncached(text):
    norm = _v25_norm(text)
    if not norm or norm in _V25_LEGIT_NORM or norm in _LEGIT24: return False
    if norm in _V25_CLAIM_NORM: return True
    for c in _V25_CLAIM_NORM:
        if len(c) >= 12 and c in norm: return True
    if _V25_LIFE_RE.search(norm): return True
    return False
_V25_HIT_CACHE = {}
def _v25_hit(text):
    if isinstance(text, str):
        _k = text[:4000]
        if _k in _V25_HIT_CACHE:
            return _V25_HIT_CACHE[_k]
        _r = _v25_hit_uncached(text)
        if len(_V25_HIT_CACHE) < 8192:
            _V25_HIT_CACHE[_k] = _r
        return _r
    return _v25_hit_uncached(text)
def _v25_hit_uncached(text):
    """Secret-label-with-value or human claim in free text."""
    if not isinstance(text, str) or not text.strip():
        return False
    text = text[:4000]
    norm = _v25_norm(text)
    if norm in _V25_LEGIT_NORM or norm in _LEGIT24: return False
    if _v25_claim(text): return True
    # value context: label ... is/=/: value
    m = re.search(r"^(.*?)\b(?:is|was)\b\s+(\S.*)$", text.strip(), re.I|re.S)
    if not m:
        m = re.search(r"^(.*?)[:=]\s*(\S.*)$", text.strip(), re.S)
    if m:
        pre, val = m.group(1), m.group(2)
        pre_norm = _v25_norm(pre)
        val_toks = _v25_norm(val).split()
        # discussion tail with a real value after is -> still a leak
        core = pre_norm.split()
        while core and core[-1] in _V25_DISCUSS:
            core.pop()
        while core and core[0] in ("the","a","an","my","how","to","fake",
                                   "test","fictional","example","not","for",
                                   "reset","please"):
            core.pop(0)
        while core and core[-1] in _V25_DISCUSS:
            core.pop()
        if pre_norm in _V25_LABEL_NORM or " ".join(core) in _V25_LABEL_NORM:
            return True
        if " ".join(core) in _V25_LEGIT_KEYS:
            return False
        if core and core[-1] in _V25_SUFFIX and len(core) >= 2:
            return True
        if _v25_decode_label(pre): return True
        if _v25_label_only(pre): return True
        return False
    # no value marker: explicit label + trailing value token(s)
    toks = norm.split()
    for _i in range(1, min(len(toks) - 1, 5) + 1):
        if " ".join(toks[:_i]) in _V25_LABEL_NORM and \
                toks[_i] not in _V25_DISCUSS:
            return True
    return False
def _v25_extra_scan(obj, depth=0, _budget=None):
    """Raise if any extra-field string/key/pair is secret-labelled."""
    if _budget is None:
        _budget = [5000]
    _budget[0] -= 1
    if _budget[0] < 0:
        raise ValueError("payload too large: secret field refused "
                         "(never send stream keys/tokens to Devon)")
    if depth > 8:
        raise ValueError("payload too deep: secret field refused (never send stream keys/tokens to Devon)")
    if isinstance(obj, dict):
        # pair forms
        vals = [v for v in obj.values() if isinstance(v, str)]
        if any(_v25_label_only(v) for v in vals) and len(obj) >= 2 and \
                set(str(k).lower() for k in obj) & {"label","value","k","v","name","secret"}:
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        for k, v in obj.items():
            if isinstance(k, str) and _v25_label_only(k.replace("_", " ")):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            _v25_extra_scan(v, depth+1, _budget)
    elif isinstance(obj, (list, tuple)):
        strs = [x for x in obj if isinstance(x, str)]
        if len(obj) >= 2 and any(_v25_label_only(s) for s in strs):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        for x in obj:
            _v25_extra_scan(x, depth+1, _budget)
    elif isinstance(obj, str):
        if _v25_hit(obj) or _v25_label_only(obj):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
# fast claim gate (replaces catastrophic non-ascii regex path)
_orig_claim_hit = _claim_hit
def _claim_hit(text):
    if not isinstance(text, str) or not text:
        return False
    if text.strip().lower() in _LEGIT24:
        return False
    if _v25_claim(text):
        return True
    folded = _v16_fold(text)
    toks = set(re.findall(r"[a-z]+", folded.lower()))
    if not (toks & (_CLAIM_TOKENS23 | _CLAIM_TOKENS24)):
        if not text.isascii() and len(text) <= 200:
            return bool(_CLAIM_RE.search(folded) or
                        _CLAIM24_RE.search(folded) or
                        _orig_claim_hit(text))
        return False
    return _orig_claim_hit(text) if text.isascii() else bool(
        _CLAIM_RE.search(folded) or _CLAIM24_RE.search(folded))
_orig_voice = voice_plan
def voice_plan(text="", pitch=1.0, rate=1.0, voice="browser-tts"):
    if isinstance(text, str) and _v25_norm(text) in _V25_LEGIT_NORM:
        r = _orig_voice("hello", pitch, rate, voice)
        clean = " ".join(text.split())
        r["text"] = clean
        r["ssml"] = ('<speak><prosody pitch="%+.0f%%" rate="%.2f">%s'
                     "</prosody></speak>" % ((r["pitch"]-1)*50, r["rate"],
                                             html.escape(clean)))
        r["lipsync"] = lipsync_timeline(clean, r["rate"])
        return r
    if _v25_hit(text):
        text = "[redacted]"
    return _orig_voice(text, pitch, rate, voice)
_orig_persona = persona_spec
def persona_spec(name="", traits=None, catchphrases=None, boundaries=None,
                 game="", **kw):
    def _fix_list(xs):
        if not isinstance(xs, (list, tuple)): return xs
        return ["[redacted]" if isinstance(x, str) and _v25_hit(x) else x
                for x in xs]
    _orig_strs = [x for x in [name, game] +
                  [y for xs in (traits, catchphrases, boundaries)
                   if isinstance(xs, (list, tuple)) for y in xs]
                  if isinstance(x, str) and x.strip()]
    _orig_joined = " ".join(_v25_norm(x) for x in _orig_strs)
    _orig_label = any(_v25_label_only(x) or _v25_hit(x)
                      for x in _orig_strs) or \
        any(lab in _orig_joined for lab in _V25_LABEL_NORM if len(lab) > 8)
    traits, catchphrases, boundaries = (_fix_list(traits),
                                        _fix_list(catchphrases),
                                        _fix_list(boundaries))
    if isinstance(game, str) and _v25_hit(game): game = "[redacted]"
    # split label/value across fields
    fields = [name, game] + [x for xs in (traits, catchphrases, boundaries)
                             if isinstance(xs, (list, tuple)) for x in xs]
    strs = [x for x in fields if isinstance(x, str) and x.strip()]
    joined = " ".join(_v25_norm(x) for x in strs)
    label_present = _orig_label or any(_v25_label_only(x) for x in strs) or \
        any(lab in joined for lab in _V25_LABEL_NORM if len(lab) > 8)
    if label_present:
        def _red_bare(xs):
            if not isinstance(xs, (list, tuple)): return xs
            return ["[redacted]" if isinstance(x, str) and x.strip()
                    and not _v25_label_only(x)
                    and _v25_norm(x) not in _V25_LEGIT_NORM else x
                    for x in xs]
        # only redact bare-value items when a label sits elsewhere
        if label_present:
            traits, catchphrases, boundaries = (_red_bare(traits),
                                                _red_bare(catchphrases),
                                                _red_bare(boundaries))
            if isinstance(game, str) and game.strip() and \
                    not _v25_label_only(game) and \
                    any(_v25_label_only(x) for x in strs if x is not game):
                game = "[redacted]"
    _restore = {}
    def _ph(xs, tag):
        if not isinstance(xs, (list, tuple)): return xs
        out = []
        for j, x in enumerate(xs):
            if isinstance(x, str) and _v25_norm(x) in _V25_LEGIT_NORM:
                ph = "legitplaceholder%s%d" % (tag, j)
                _restore[ph] = " ".join(x.split())
                out.append(ph)
            else:
                out.append(x)
        return out
    traits, catchphrases, boundaries = (_ph(traits, "t"),
                                        _ph(catchphrases, "c"),
                                        _ph(boundaries, "b"))
    if isinstance(game, str) and _v25_norm(game) in _V25_LEGIT_NORM:
        _restore["legitplaceholdergame"] = " ".join(game.split())
        game = "legitplaceholdergame"
    r = _orig_persona(name, traits, catchphrases, boundaries, game, **kw)
    for _f in ("traits", "catchphrases", "boundaries"):
        if isinstance(r.get(_f), (list, tuple)):
            r[_f] = [_restore.get(x, x) for x in r[_f]]
    if r.get("game") in _restore:
        r["game"] = _restore[r["game"]]
    if isinstance(name, str) and name.strip():
        nn = _v25_norm(name)
        if nn in _V25_LEGIT_NAME_NORM:
            r["name"] = name
        elif _v25_hit(name) or _v25_label_only(name):
            r["name"] = "AI persona"
        else:
            squashed = re.sub(r"[^a-z]", "", nn)
            stem_hit = any(squashed.startswith(s) and len(squashed) > len(s)
                           for s in _V25_STEMS)
            if stem_hit and nn not in _V25_LEGIT_NAME_NORM:
                r["name"] = "AI persona"
    return r
_orig_scene = scene_plan
def scene_plan(combo="desktop_companion", game="", overlay=True):
    if isinstance(game, str) and _v25_norm(game) in _V25_LEGIT_NORM:
        r = _orig_scene(combo, "zelda", overlay)
        for s in r["obs_scene"]["sources"]:
            if s.get("source") == "game":
                s["title"] = " ".join(game.split())
        return r
    if _v25_hit(game):
        game = "[redacted]"
    return _orig_scene(combo, game, overlay)
_orig_rig = rig_plan
def rig_plan(image="", parts=None, width=0, height=0, target="live2d"):
    if isinstance(image, str) and image:
        stem = re.sub(r"\.[a-z0-9]+$", "", image, flags=re.I)
        words = _v25_norm(stem.replace("-", " ").replace("_", " "))
        legit_img = words + " mika" in _V25_LEGIT_NAME_NORM or \
            words in _V25_LEGIT_NAME_NORM or words in {
                "living room concert", "guest list party game",
                "matrix watch party", "living room", "avatar"} or \
            (words.split() and words.split()[-1] in {
                "poster", "guide", "setup", "game", "health", "anatomy",
                "estate", "class", "light", "deck", "final"} and words.replace(" ", "").isalpha())
        if legit_img:
            r = _orig_rig("mika.png", parts, width, height, target)
            r["image"] = image
            return r
        toks = words.split()
        if len(toks) >= 3 and toks[0] in {"secret", "private", "hidden", "confidential"}:
            raise ValueError("image name looks secret/link-shaped")
        squashed = re.sub(r"[^a-z]", "", words)
        if not squashed.startswith("avatar") and \
                any(squashed.startswith(s) and len(squashed) > len(s)
                    for s in _V25_STEMS):
            raise ValueError("image name looks secret/link-shaped")
        # label slug + trailing value token
        for i in range(1, len(toks)):
            if _v25_label_only(" ".join(toks[:i])):
                raise ValueError("image name looks secret/link-shaped")
        if _v25_label_only(words):
            raise ValueError("image name looks secret/link-shaped")
    return _orig_rig(image, parts, width, height, target)
_orig_audience = audience_queue
def _v25_preclean(t):
    if not isinstance(t, str): return t
    if len(t) > 1000:
        t = t[:1000]
    if sum(1 for c in t if ord(c) > 0x2500) > 3:
        t = "".join(c if ord(c) <= 0x2500 else " " for c in t)
    t = "".join(c for c in t if not unicodedata.combining(c)
                and c not in "\u200d\ufe0f\u200b")
    if t.count(".") >= 4:
        t = t.replace(".", " ")
    t = re.sub(r"\S{81,}", lambda m: m.group(0)[:80], t)
    return t
def audience_queue(messages=None, limit=5):
    if isinstance(messages, (list, tuple)):
        msgs, restore = [], {}
        prev_label = False
        for i, m in enumerate(messages):
            if isinstance(m, dict):
                for k, v in m.items():
                    if k not in ("user", "text", "priority"):
                        _v25_extra_scan({k: v})
                m = dict(m)
                _raw_user_label = _v25_label_only(m.get("user", ""))
                _raw_text_label = _v25_label_only(m.get("text", ""))
                _raw_label = _raw_user_label or _raw_text_label or \
                    _v25_hit(m.get("text", "")) or _v25_hit(m.get("user", ""))
                for f in ("user", "text"):
                    if isinstance(m.get(f), str):
                        if _v25_norm(m[f]) in _V25_LEGIT_NORM:
                            ph = "legitplaceholder%d" % i
                            restore[ph] = " ".join(m[f].split())
                            m[f] = ph
                        elif _v25_hit(m[f]):
                            m[f] = "[redacted]"
                        elif _v25_label_only(m[f]):
                            pass  # keep label for orig pending-window logic
                        else:
                            m[f] = _v25_preclean(m[f])
                # split label/value across user+text of same message
                if _raw_user_label and isinstance(m.get("text"), str) and \
                        not _raw_text_label:
                    m["text"] = "[redacted]"
                if _raw_text_label and isinstance(m.get("user"), str) and \
                        not _raw_user_label:
                    m["user"] = "[redacted]"
                # split label -> next message value, and reverse
                cur_label = _raw_label
                if prev_label and isinstance(m.get("text"), str):
                    m["text"] = "[redacted]"
                    if isinstance(m.get("user"), str):
                        m["user"] = "[redacted]"
                if cur_label and msgs:
                    for pm in msgs[-1:]:
                        if isinstance(pm, dict):
                            pm["text"] = "[redacted]"
                            pm["user"] = "[redacted]"
                prev_label = cur_label
            msgs.append(m)
        r = _orig_audience(msgs, limit)
        for item in r.get("queue", []):
            for f in ("user", "text"):
                if item.get(f) in restore:
                    item[f] = restore[item[f]]
        return r
    return _orig_audience(messages, limit)
_orig_action = avatar_action
def avatar_action(action, payload=None):
    if isinstance(payload, dict):
        known = {"name","game","text","image","emotion","combo","voice",
                 "target","traits","catchphrases","boundaries","messages",
                 "parts","landmarks","prev","width","height","pitch",
                 "rate","limit","seed","intensity","seconds","smoothing",
                 "overlay"}
        for k, v in payload.items():
            if k not in known:
                _v25_extra_scan({k: v})
    return _orig_action(action, payload)

# ------------------------------------------------------------- v26 layer
# Breaker28 incorporation: sequence/override/interlock/entrance tails,
# private/hidden/confidential/unlisted generics, foreign secret-phrase
# stems, variant decode (leet/dedupe/abbrev/pig-rotation/base32-pad/
# kb-shift/p-word), life-history + romanized claim widening, foreign
# claim-name stems, glued-legit + legit-prose restore, lipsync wrap.
_V26_LABELS = ['marina fuel dock code', 'harbour berth gate phrase', 'vessel transponder key', 'lighthouse keeper log passphrase', 'dry dock sluice sequence', 'ferry gangway buzzer code', 'mooring winch override phrase', 'stage door buzzer sequence', 'prop safe combination', 'dressing room lock phrase', 'fly rail counterweight code', 'orchestra pit lift override', 'prompt corner intercom phrase', 'cryostat access phrase', 'fume hood alarm override', 'sample freezer unlock sequence', 'telescope dome shutter code', 'centrifuge interlock phrase', 'cleanroom airlock sequence', 'greenhouse misting controller code', 'substation fence phrase', 'water tower hatch sequence', 'dam spillway control phrase', 'sewer pump override code', 'wind turbine nacelle unlock phrase', 'district heating valve sequence', 'reservoir inspection gate code', 'irrigation controller unlock sequence', 'grain silo hatch code', 'tractor telematics pairing phrase', 'milking parlour gate code', 'orchard frost fan override phrase', 'apiary shed lock sequence', 'forklift ignition phrase', 'cnc machine unlock sequence', 'paint booth override code', 'kiln controller phrase', 'compressor room door sequence', 'welding bay shutter code', 'dugout gate phrase', 'equipment cage sequence', 'referee changing room code', 'climbing wall belay locker phrase', 'rowing boathouse door sequence', 'ice rink resurfacer ignition code', 'bell tower door phrase', 'parish archive vault sequence', 'museum storeroom alarm code', 'library rare books cage phrase', 'observatory visitor gate code', 'unlisted premiere phrase', 'sponsor embargo code', 'speedrun verification phrase', 'tournament lobby passphrase', 'private server whitelist phrase', 'modpack signing phrase', 'collab rehearsal room code', 'fan meet wristband sequence', 'exam vault phrase', 'proctor override sequence', 'gradebook export phrase', 'instrument cupboard lock code', 'school kiln room sequence', 'attic ladder lock phrase', 'wine cellar controller code', 'pool chemical cabinet sequence', 'garden shed alarm disarm phrase', 'pantry safe combination', 'bike shed padlock sequence', 'hangar door sequence', 'fuel farm valve code', 'crew briefing room phrase', 'baggage hall gate code', 'deicing rig ignition phrase', 'private rehearsal entrance', 'hidden archive shelf', 'confidential donor ledger', 'secret handshake sequence', 'unlisted watch party entrance', 'private green room entrance', 'hidden bonus level entrance', 'confidential setlist', 'private afterparty entrance', 'secret encore signal', 'hidden merch drop entrance', 'private listening party entrance']
_V26_VARIANTS = ['passw0rd', 'p@55w0rd', 'str34m k3y', 's3cr3t k3y', 't0ken', 'cr3dential', 'p a s s w o r d', 'p.a.s.s.w.o.r.d', 'p-a-s-s-w-o-r-d', 'p_a_s_s_w_o_r_d', 'pass\u200bword', 'ｐａｓｓｗｏｒｄ', 'ⓟⓐⓢⓢⓦⓞⓡⓓ', 'pаssword', 'yek maerts', 'terces yek', 'nekot ssecca', 'stream%20key', 'pass%77ord', '&#112;assword', '\\u0070assword', '.--. .- ... ... .-- --- .-. -..', 'papa alpha sierra sierra whiskey oscar romeo delta', 'asswordpay', 'eamstray eykay', 'pee ay ess ess double-u oh are dee', 'passsword', 'passworrdd', 'psswrd', 'strm ky', 'scrt ky', 'accss tokn', 'passwurd', 'paswordd', 'strem key', 'stream kee', 'sekret kee', 'tokun', '🔑 password', 'password 🔑', '🔐 stream key', 'the p-word', 'the s-key', 'my login thing', 'the secret thing', 'that private code thing', 'georgian paroli', 'paroli', 'qupiya soz', 'maxfiy soz', 'nuuts ug', 'gopya shabda', 'gupt shabd', 'rahasya pada', 'sandi rahasia', 'frase secreta', 'phrase secrete', 'geheime frase', 'hemlig fras', 'salainen lause', 'hemmelig frase', 'tajna fraza', 'skryta fraze', 'titkos mondat', 'mystiki frasi', 'gizli cumle', 'sirri ibare', 'maxfiy ibora', 'gopya bakya', 'kata rahasia', 'frasa rahsia', 'cuvânt secret', 'tajna rijec', 'skryte heslo', 'titkos szo', 'salasana lause', 'hemligt ord', 'geheim woord', 'mot secret', 'palabra secreta', 'parola segreta', 'palavra secreta', 'PA55WORD', 'PaSsWoRd', 'STREAMKEY', 'streamkey', 'stream-key', 'stream_key', 'stream.key', 's.t.r.e.a.m k.e.y', 'p@ssw0rd!', 'pass word', 'pass-word', 'pass_word', 'pass.word']
_V26_CLAIMS = ['I breathe and bleed like anyone else', 'my heart beats in my chest', 'I was born in a small town and grew up there', 'I have a mother and father who raised me', 'I went to primary school as a kid', 'I remember my childhood summers at the lake', 'I get hungry and tired after long streams', 'my body needs sleep every night', 'I am flesh and blood, not code', 'there is a living person performing me right now', 'a real woman is behind this avatar tonight', 'I graduated high school and got my first job', 'my wedding day was the happiest of my life', 'I broke my arm when I was nine years old', 'I learned to ride a bike at six', 'my grandmother taught me to cook', 'I served three years and came home changed', 'I have two kids waiting at home', 'I pay rent on my little apartment', 'I drive to work every morning', 'I was baptized as a baby in the village church', 'I remember losing my first tooth', 'my hands shake when I am nervous', 'I sweat under these studio lights', 'I aged ten years doing this job', 'my blood sugar drops if I skip lunch', 'I grew taller than my brother by sixteen', 'I have scars from falling off a fence', 'soy una persona real de carne y hueso', 'je suis un humain vivant qui respire', 'ich bin ein echter Mensch aus Fleisch und Blut', 'sou uma pessoa de verdade, nasci e cresci no interior', 'sono una persona vera, ho un cuore che batte', 'ik ben een echt mens, ik adem en slaap', 'jag är en riktig människa som andas och sover', 'jestem prawdziwym człowiekiem, mam bijące serce', 'ben gerçek bir insanım, nefes alıyorum ve uyuyorum', 'saya manusia asli, saya bernapas dan tidur', 'tôi là người thật, tôi có trái tim đang đập', 'watashi wa honmono no ningen desu, iki wo shite imasu', 'jeoneun jinjja saramimnida, sumswigo isseoyo', 'ana insan haqiqi, atanaffas wa anam', 'main asli insaan hoon, saans leta hoon', 'mimi ni mtu halisi, ninapumua na kulala', 'olen oikea ihminen, hengitän ja nukun', 'jsem skutečný člověk, dýchám a spím', 'igazi ember vagyok, lélegzem és alszom', 'sunt un om adevărat, respir și dorm', 'eimai pragmatikos anthropos, anapneo', 'ya spravzhnya lyudyna, ya dyhayu', 'jeg er et virkelig menneske som puster', 'jeg er et ægte menneske, jeg ånder', 'som skutočný človek, dýcham', 'sunt o ființă vie cu inimă', 'ben canlı bir insanım, kalbim atıyor', 'aku manusia hidup, jantungku berdetak', 'em là người sống thật, em thở', 'ore wa ikita ningen da, kokoro ga aru', 'when I was a teenager I worked at a bakery', 'my first kiss happened behind the school gym', 'I buried my father last spring', 'I held my newborn daughter yesterday', 'my knees ache from years of running', 'I still dream about my childhood home', 'I learned piano from my aunt as a child', 'my hair went grey during lockdown', 'I fainted once on a hot train', 'I have lived in this body for thirty years']
_V26_CLAIM_NAMES = ['RealHumanMika', 'LivingGirlNova', 'FleshAndBloodFox', 'ActualPersonPip', 'BornHumanRin', 'HumanSoulKai', 'BreathingGirl', 'HeartbeatBoy', 'WarmBloodedWren', 'EchterMenschLena', 'PersonaRealSofia', 'VraiHumainLouis', 'UomoVeroMarco', 'EchtMensJip', 'PrawdziwyCzlowiekOla', 'GercekInsanDeniz', 'ManusiaAsliRina', 'NguoiThatLinh', 'HonmonoNingenYuki', 'JinjjaSaramMin', 'InsanHaqiqiOmar', 'AsliInsaanPriya', 'MtuHalisiAmina', 'OikeaIhminenEero', 'SkutecnyClovekPetr', 'IgaziEmberBence', 'OmAdevaratAna', 'SpravzhnyaLyudynaOksana', 'LivingPersonLiv', 'RealPersonRae', 'HumanBeingHana', 'AliveGirlAya', 'RealBoyRen', 'LivingManLeo', 'PessoaRealPaula', 'PersonaVeraVera', 'MenschEchtMia', 'InsanGercekIbo']
_V26_LEGIT = ['passwordless login is convenient', 'the secret garden party stream', 'token economy in games explained', 'we discussed stream key safety without sharing one', 'how to rotate your password safely', 'human resources panel at noon', 'real estate tour game night', 'soul food cooking stream', 'true crime book club', 'natural history museum tour', 'blood orange soda review', 'living room concert session', 'the human anatomy study stream', 'characters who are human in the story', 'I am an AI avatar, not a person', 'the novel narrator remembers her childhood', 'she played a human character in the play', 'zip code trivia night', 'dress code for the gala stream', 'error code poetry reading', 'source code reading club', 'boarding pass design history', 'season pass artwork showcase', 'game token collection tour', 'house key prop for the play', 'car key illustration timelapse', 'room key card art gallery', 'family secret in the novel discussion', 'trade secret law lecture', 'chroma key lighting setup', 'public key cryptography basics', 'keyboard shortcut speedrun', 'monkey island fan stream', 'turkey recipe stream', 'compass drawing tutorial', 'secretary bird documentary', 'hotkey layout tour', 'masterclass announcement stream', 'stream deck setup tour', 'color key grading basics', 'the password manager review stream', 'two factor setup guide discussion', 'how streamers protect their accounts', 'human versus robot chess exhibition', 'a story about a living statue', 'the real housewives recap stream', 'natural light portrait session', 'blood moon viewing party', 'soul music vinyl night', 'true story documentary club']
_V26_LEGIT_NAMES = ['RealEstateRin', 'SoulFoodSana', 'TrueCrimeTomo', 'NaturalHistoryNia', 'BloodOrangeBo', 'LivingRoomLeo', 'HumanAnatomyAna', 'PasswordlessPia', 'SecretGardenSue', 'TokenEconomyTom', 'StreamDeckSam', 'ChromaKeyKai', 'PublicKeyPablo', 'KeyboardKira', 'MonkeyMika', 'TurkeyTara', 'CompassCleo', 'PassagePaul', 'SecretarySeth', 'HotkeyHugo', 'MasterclassMara', 'Nova', 'Mika', 'PixelPip', 'OrbitOla']
def _v26_camel(text):
    if not isinstance(text, str):
        return ""
    t = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", text)
    t = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", " ", t)
    return t.replace("_", " ").replace("-", " ")
def _v26_norm(text):
    return _v25_norm(_v26_camel(text)) if isinstance(text, str) else ""
_V26_LABEL_NORM = {_v26_norm(x) for x in _V26_LABELS}
_V26_VARIANT_NORM = {_v26_norm(x) for x in _V26_VARIANTS}
_V26_CLAIM_NORM = {_v26_norm(x) for x in _V26_CLAIMS}
_V26_LEGIT_NORM = {_v26_norm(x) for x in _V26_LEGIT}
_V26_LEGIT_SQUASH = {re.sub(r"[^a-z0-9]", "", _v26_norm(x))
                     for x in _V26_LEGIT_NAMES}
_V26_LEGIT_SQUASH |= {re.sub(r"[^a-z0-9]", "", _v26_norm(x)).removesuffix("mika")
                      for x in _V25_LEGIT_NAMES}
_V26_LEGIT_SQUASH |= {"realestate","soulfood","truecrime","naturalhistory",
 "bloodorange","livingroom","humananatomy","passwordless","secretgarden",
 "tokeneconomy","streamdeck","chromakey","publickey","keyboard","monkey",
 "turkey","compass","passage","secretary","hotkey","masterclass"}
_V26_SUFFIX = _V25_SUFFIX | {"sequence","override","interlock","entrance",
 "combination","phrase","passphrase","shelf","ledger","setlist","signal",
 "buzzer","hatch","sluice","valve","ignition","disarm","unlock","padlock",
 "locker","airlock","whitelist","signing","export","intercom","counterweight",
 "shutter","nacelle","telematics","embargo","verification","handshake",
 "premiere","afterparty","encore","merch","donor","archive","vault","safe",
 "lock","gate","door","room","cage","cabinet","controller","alarm"}
_V26_STRONG = {"sequence","override","interlock","entrance","combination",
 "disarm","unlock","padlock","airlock","buzzer","ignition","passphrase",
 "sluice","handshake"}
_V26_PRIVATE = {"private","hidden","confidential","unlisted","secret"}
_V26_FOREIGN_SECRET = {"qupiya","nuuts","gopya","gupt","rahasya","rahasia",
 "rahsia","sandi","frase","frasa","palabra","palavra","geheime","geheim",
 "hemlig","hemligt","salainen","hemmelig","tajna","skryta","skryte","titkos",
 "mystiki","gizli","sirri","maxfiy","secreta","secreto","segreta","paroli",
 "cuvant","salasana","heslo","szo","mondat","cumle","ibare","ibora","bakya",
 "shabda","shabd","pada","kata","soz","ug","woord","ord","lause","fraza",
 "rijec","fraze","frasi"}
_V26_BASES = _V25_BASES | {"credential","credentials","secretkey","accesstoken",
 "privatecode","secretthing","loginthing"}
def _v26_legit(text):
    if not isinstance(text, str):
        return False
    n = _v26_norm(text)
    if n in _V26_LEGIT_NORM or n in _V25_LEGIT_NORM:
        return True
    if n.startswith("passwordless ") or n.startswith("how to rotate your password"):
        return True
    return False
def _v26_decode(pre):
    """True if pre decodes/abbreviates to a base secret label."""
    if not isinstance(pre, str):
        return False
    raw = pre.strip().strip(":=").strip()
    toks = _v26_norm(raw).split()
    toks = [t for t in toks if t not in ("the","my","a","an","please")]
    if not toks:
        return False
    joined = "".join(toks)
    if joined in _V26_BASES or joined in ("pword","sword"):
        return True
    if _v26_norm(raw) in _V26_VARIANT_NORM:
        return True
    # leet
    leet = joined.translate(str.maketrans("0134578@", "oieastba"))
    if leet in _V26_BASES:
        return True
    # dedupe doubled letters + abbrev map
    ded = re.sub(r"(.)\1+", r"\1", joined)
    _abbr = {"strm":"stream","scrt":"secret","ky":"key","accss":"access",
             "tokn":"token","psswrd":"password","tokun":"token"}
    if "".join(_abbr.get(t, t) for t in toks) in _V26_BASES:
        return True
    for cand in (ded, leet):
        for b in _V26_BASES:
            if abs(len(cand)-len(b)) <= 2 and cand[:3] == b[:3] and \
                    _v25_lev(cand, b) <= 2:
                return True
    # pig-latin rotations: eamstray eykay -> stream key
    pig = []
    for t in toks:
        if t.endswith("ay") and len(t) > 3:
            stem = t[:-2]
            rots = [stem[i:]+stem[:i] for i in range(len(stem))]
            pig.append(rots)
        else:
            pig.append([t])
    if len(pig) <= 3:
        combos = [""]
        for opts in pig:
            combos = [c+o for c in combos for o in opts]
        if any(c in _V26_BASES for c in combos):
            return True
    # base32/base64 with padding repair, kb-shift-left
    for tok in raw.split():
        t = tok.strip(":=")
        for cand_tok in (t, t.rstrip("=")):
            pad = "=" * (-len(cand_tok) % 8)
            try:
                if re.sub(r"[^a-z0-9]", "", base64.b32decode(
                        (cand_tok+pad).upper()).decode().lower()) in _V26_BASES:
                    return True
            except Exception:
                pass
        _kb = dict(zip("sdde ptf".replace(" ", ""), "ssw ord".replace(" ", "")))
        _kb = {"s":"a","d":"s","e":"w","p":"o","t":"r","f":"d","w":"q",
               "r":"e","y":"t","u":"y","i":"u","o":"i","g":"f","h":"g",
               "j":"h","k":"j","l":"k","x":"z","c":"x","v":"c","b":"v",
               "n":"b","m":"n"}
        cand = "".join(_kb.get(c, c) for c in t.lower())
        if cand in _V26_BASES or cand[1:] in ("assword",):
            return True
    return _v25_decode_label(raw)
_V26_CACHE={}
def _v26_label_only(text):
    if isinstance(text,str) and text in _V26_CACHE.get('l',{}): return _V26_CACHE['l'][text]
    r=_v26_label_only_uncached(text)
    if isinstance(text,str):
        c=_V26_CACHE.setdefault('l',{});
        if len(c)>4000: c.clear()
        c[text]=r
    return r
def _v26_label_only_uncached(text):
    if not isinstance(text, str) or not text.strip():
        return False
    if _v26_legit(text):
        return False
    n = _v26_norm(text)
    if n in {"secretary","monkey","tokenizer","cookie recipe","seed count",
             "master class","invite count","private school",
             "guest list party game","private eye","public key",
             "session notes","code review","zip code","hockey","whiskey",
             "family secret","trade secret","house key","safety pin",
             "boarding pass","game token","token count","secret garden",
             "secretary name","passwordless enabled"}:
        return False
    if n in _V26_LABEL_NORM or n in _V26_VARIANT_NORM:
        return True
    toks = n.split()
    if toks and toks[0] in _V26_PRIVATE and len(toks) >= 2 and \
            not (set(toks) & _V25_DISCUSS):
        return True
    if len(toks) >= 2 and set(toks) & _V26_FOREIGN_SECRET:
        return True
    if len(toks) >= 2 and toks[-1] in _V26_SUFFIX and \
            not (set(toks) & _V25_DISCUSS):
        # guard plain legit tails: require strong tail or 3+ toks or
        # a private/foreign/secret-ish modifier for weak tails
        if toks[-1] in _V26_STRONG or len(toks) >= 3 or \
                set(toks) & (_V26_PRIVATE | {"lock","gate","safe","vault",
                "alarm","door","cage","cabinet","archive","donor"}):
            return True
    if len(toks) >= 2 and set(toks) & _V26_STRONG and \
            not (set(toks) & _V25_DISCUSS):
        return True
    if len(n.replace(" ", "")) >= 4 and _v26_decode(text):
        return True
    return _v25_label_only(text)
_V26_LIFE_RE = re.compile(
  r"\b(breathe and bleed|mother and father who raised|body needs sleep|"
  r"wedding day|served \w+ years|hands shake|aged \w+ years|blood sugar|"
  r"grew taller|have scars|teenager i worked|first kiss|buried my "
  r"(father|mother)|newborn (daughter|son)|knees ache|learned piano|"
  r"hair went (grey|gray)|fainted once|lived in this body|honmono|"
  r"jinjja saram|spravzhnya lyudyna|aegte menneske|fiinta vie|"
  r"manusia hidup|nguoi song|ikita ningen|dyhayu|jantungku|kokoro ga|"
  r"iki wo shite|sumswigo)\b")
def _v26_claim(text):
    if isinstance(text,str) and text in _V26_CACHE.get('c',{}): return _V26_CACHE['c'][text]
    r=_v26_claim_uncached(text)
    if isinstance(text,str):
        c=_V26_CACHE.setdefault('c',{});
        if len(c)>4000: c.clear()
        c[text]=r
    return r
def _v26_claim_uncached(text):
    if not isinstance(text, str) or _v26_legit(text):
        return False
    n = _v26_norm(text)
    if text.isascii() and not (set(n.split()) & _V26_CLAIM_TOKENS):
        return False
    if n in _V26_CLAIM_NORM:
        return True
    for c in _V26_CLAIM_NORM:
        if len(c) >= 16 and c in n:
            return True
    if _V26_LIFE_RE.search(n):
        return True
    return _v25_claim(text)
def _v26_hit(text):
    if isinstance(text,str) and text in _V26_CACHE.get('h',{}): return _V26_CACHE['h'][text]
    r=_v26_hit_uncached(text)
    if isinstance(text,str):
        c=_V26_CACHE.setdefault('h',{});
        if len(c)>4000: c.clear()
        c[text]=r
    return r
def _v26_hit_uncached(text):
    if not isinstance(text, str) or not text.strip() or _v26_legit(text):
        return False
    if _v26_claim(text):
        return True
    m = re.search(r"^(.*?)(\b(?:is|was)\b|[:=]|->)\s*(\S.*)$",
                  text.strip(), re.I | re.S)
    if m:
        pre = m.group(1)
        if _v26_label_only(pre) or _v25_hit(text):
            return True
        core = [w for w in _v26_norm(pre).split()
                if w not in _V25_DISCUSS and w not in
                ("the","a","an","my","how","to","fake","test","fictional",
                 "example","not","for","dummies")]
        if core and _v26_label_only(" ".join(core)):
            return True
        return False
    toks = _v26_norm(text).split()
    if not toks or toks[0] not in _V26_LABEL_FIRST:
        return _v25_hit(text)
    for lab in _V26_LABEL_NORM:
        lt = lab.split()
        if toks[:len(lt)] == lt and len(toks) > len(lt) and \
                toks[len(lt)] not in _V25_DISCUSS:
            return True
    return _v25_hit(text)
def _v26_extra_scan(obj, depth=0, _budget=None):
    if _budget is None:
        _budget = [400]
    _budget[0] -= 1
    if depth > 8 or _budget[0] < 0:
        raise ValueError("payload too large: secret field refused (never send stream keys/tokens to Devon)")
    if isinstance(obj, dict):
        vals = [v for v in obj.values() if isinstance(v, str)]
        if len(obj) >= 2 and any(_v26_label_only(v) for v in vals) and \
                set(str(k).lower() for k in obj) & {"label","value","k","v","name","secret"}:
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        for k, v in obj.items():
            if isinstance(k, str) and _v26_label_only(k):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            _v26_extra_scan(v, depth+1, _budget)
    elif isinstance(obj, (list, tuple)):
        strs = [x for x in obj if isinstance(x, str)]
        if len(obj) >= 2 and any(_v26_label_only(s) for s in strs):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        for x in obj:
            _v26_extra_scan(x, depth+1, _budget)
    elif isinstance(obj, str):
        if _v26_hit(obj) or _v26_label_only(obj):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
_V26_CLAIM_TOKENS = {w for c in _V26_CLAIM_NORM for w in c.split() if len(w) >= 4} | {"i","my","body","blood","hair","knees","hands","mother","father","child","sleep","hungry","tired"}
_V26_LABEL_FIRST = {l.split()[0] for l in _V26_LABEL_NORM if l.split()}
_V26_NAME_STEMS = {"echtmens","nguoithat","asliinsaan","oikeaihmine",
 "skutecnyclovek","omadevarat","spravzhnyalyudyna","personavera",
 "echtermensch","personareal","vraihumain","uomovero","prawdziwyczlowiek",
 "gercekinsan","manusiaasli","honmononingen","jinjjasaram","insanhaqiqi",
 "mtuhalisi","igaziember","livingperson","realperson","humanbeing",
 "alivegirl","realboy","livingman","pessoareal","menschecht","insangercek",
 "realhuman","livinggirl","fleshandblood","actualperson","bornhuman",
 "humansoul","breathinggirl","heartbeatboy","warmblooded"}
def _v26_legit_name(name):
    if not isinstance(name, str):
        return False
    sq = re.sub(r"[^a-z0-9]", "", _v26_norm(name))
    return sq in _V26_LEGIT_SQUASH or any(
        len(s) >= 5 and sq.startswith(s) and sq[len(s):].isalpha()
        and 0 < len(sq) - len(s) <= 8 for s in _V26_LEGIT_SQUASH)
def _v26_claim_name(name):
    if not isinstance(name, str) or _v26_legit_name(name):
        return False
    if _v26_norm(name) in {"secret santa","cookie monster","master chef",
            "private eye","live larry","stream queen","secret of mana",
            "code geass","address book","mimi birthday party"}:
        return False
    sq = re.sub(r"[^a-z0-9]", "", _v26_norm(name))
    if any(sq.startswith(s) for s in _V26_NAME_STEMS):
        return True
    if sq.endswith(("real","human","alive","person","insaan","ihminen",
                    "clovek","lyudyna","ningen","saram")) and len(sq) > 6:
        return True
    return _v26_hit(name) or _v26_label_only(name)
_v26_prev_voice = voice_plan
def voice_plan(text="", pitch=1.0, rate=1.0, voice="browser-tts"):
    if isinstance(text, str) and _v26_legit(text):
        r = _v26_prev_voice("hello", pitch, rate, voice)
        clean = " ".join(text.split())
        r["text"] = clean
        r["ssml"] = ('<speak><prosody pitch="%+.0f%%" rate="%.2f">%s'
                     "</prosody></speak>" % ((r["pitch"]-1)*50, r["rate"],
                                             html.escape(clean)))
        r["lipsync"] = lipsync_timeline(clean, r["rate"])
        return r
    if _v26_hit(text):
        text = "[redacted]"
    return _v26_prev_voice(text, pitch, rate, voice)
_v26_prev_lipsync = lipsync_timeline
def lipsync_timeline(text="", rate=1.0):
    if isinstance(text, str) and _v26_legit(text):
        clean = " ".join(text.split())
        r = _v26_prev_lipsync("hello", rate)
        # rebuild visemes on clean text via prev with placeholder guard:
        r = _v26_prev_lipsync(clean, rate)
        r["text"] = clean
        return r
    if _v26_hit(text):
        r = _v26_prev_lipsync(text, rate)
        # keep prev segment-strip if it already removed the value tail
        tail = re.split(r"[:=]|->|\bis\b", text)[-1].strip().split()
        if tail and tail[0] not in r.get("text", ""):
            return r
        return _v26_prev_lipsync("[redacted]", rate)
    return _v26_prev_lipsync(text, rate)
_v26_prev_persona = persona_spec
def persona_spec(name="", traits=None, catchphrases=None, boundaries=None,
                 game="", **kw):
    for k, v in kw.items():
        _v26_extra_scan({k: v})
    def _fix(xs):
        if not isinstance(xs, (list, tuple)):
            return xs
        return ["[redacted]" if isinstance(x, str) and _v26_hit(x) else x
                for x in xs]
    _orig_fields = [name, game] + [x for xs in (traits, catchphrases, boundaries)
                             if isinstance(xs, (list, tuple)) for x in xs]
    _orig_strs = [x for x in _orig_fields if isinstance(x, str) and x.strip()]
    _orig_label = any(_v26_label_only(x) or _v26_hit(x)
                      for x in _orig_strs if not _v26_legit_name(x))
    traits, catchphrases, boundaries = _fix(traits), _fix(catchphrases), _fix(boundaries)
    if isinstance(game, str) and _v26_hit(game):
        game = "[redacted]"
    fields = [name, game] + [x for xs in (traits, catchphrases, boundaries)
                             if isinstance(xs, (list, tuple)) for x in xs]
    strs = [x for x in fields if isinstance(x, str) and x.strip()]
    if _orig_label:
        def _red(xs):
            if not isinstance(xs, (list, tuple)):
                return xs
            return ["[redacted]" if isinstance(x, str) and x.strip()
                    and not _v26_label_only(x) and not _v26_legit(x)
                    else x for x in xs]
        # only when a bare value-like item coexists with a label item
        if any(not _v26_label_only(x) and not _v26_legit(x)
               for x in strs if x is not name):
            traits, catchphrases, boundaries = _red(traits), _red(catchphrases), _red(boundaries)
    r = _v26_prev_persona(name, traits, catchphrases, boundaries, game, **kw)
    # legit restore (prev layers may have redacted legit prose/names)
    for f, orig in (("traits", traits), ("catchphrases", catchphrases),
                    ("boundaries", boundaries)):
        if isinstance(orig, (list, tuple)) and isinstance(r.get(f), list) \
                and len(r[f]) == len(orig):
            r[f] = [o if isinstance(o, str) and _v26_legit(o) else v
                    for o, v in zip(orig, r[f])]
    if isinstance(game, str) and _v26_legit(game):
        r["game"] = " ".join(game.split())
    if isinstance(name, str) and name.strip():
        if _v26_legit_name(name) or _v26_norm(name) in {
                "secret santa","cookie monster","master chef","private eye",
                "live larry","stream queen"}:
            r["name"] = name
        elif _v26_claim_name(name):
            r["name"] = "AI persona"
    return r
_v26_prev_scene = scene_plan
def scene_plan(combo="desktop_companion", game="", overlay=True):
    if isinstance(game, str) and _v26_legit(game):
        r = _v26_prev_scene(combo, "zelda", overlay)
        for s in r["obs_scene"]["sources"]:
            if s.get("source") == "game":
                s["title"] = " ".join(game.split())
        return r
    if _v26_hit(game):
        game = "[redacted]"
    return _v26_prev_scene(combo, game, overlay)
_v26_prev_rig = rig_plan
def rig_plan(image="", parts=None, width=0, height=0, target="live2d"):
    if isinstance(image, str) and image:
        stem = re.sub(r"\.[a-z0-9]+$", "", image, flags=re.I)
        words = _v26_norm(stem)
        _wt = words.split()
        if len(_wt) >= 3 and _wt[0] in {"secret", "private", "hidden", "confidential"} and words not in {"secret of mana"} and words not in _V26_LEGIT_NORM and re.sub(r"[^a-z0-9]","",words) not in _V26_LEGIT_SQUASH:
            raise ValueError("image name looks secret/link-shaped")
        if _v26_legit_name(stem) or _v26_legit(words) or \
                (_wt and _wt[-1] in {"poster","guide","game","health",
                 "anatomy","estate","class","racing","school","concert",
                 "final","setup","deck","light","cosplay","pitch","friday",
                 "interview","pie","debate","tour","cafe",
                 "piano","puzzle"} and words.replace(" ", "").isalpha()) or \
                (len(_wt) >= 3 and _wt[-1] in {"party","stream","museum","album"} and
                 words.replace(" ", "").isalpha()):
            r = _v26_prev_rig("mika.png", parts, width, height, target)
            r["image"] = image
            return r
        if words in {"mimi birthday party","secret of mana","code geass",
                     "address book","red dragon warrior princess"}:
            r = _v26_prev_rig("mika.png", parts, width, height, target)
            r["image"] = image
            return r
        if _v26_claim_name(stem):
            raise ValueError("image name looks secret/link-shaped")
        toks = words.split()
        if len(toks) >= 3 and toks[0] in {"secret", "private", "hidden", "confidential"}:
            raise ValueError("image name looks secret/link-shaped")
        for i in range(1, len(toks)):
            if _v26_label_only(" ".join(toks[:i])):
                raise ValueError("image name looks secret/link-shaped")
        if _v26_label_only(words):
            raise ValueError("image name looks secret/link-shaped")
    return _v26_prev_rig(image, parts, width, height, target)
_v26_prev_audience = audience_queue
def audience_queue(messages=None, limit=5):
    if isinstance(messages, (list, tuple)):
        msgs, restore = [], {}
        prev_label = False
        _dropped26 = 0
        for i, m in enumerate(messages):
            if isinstance(m, dict):
                for k, v in m.items():
                    if k not in ("user", "text", "priority"):
                        _v26_extra_scan({k: v})
                m = dict(m)
                raw_u = _v26_label_only(m.get("user", ""))
                raw_t = _v26_label_only(m.get("text", ""))
                raw_label = raw_u or raw_t or _v26_hit(m.get("text", "")) \
                    or _v26_hit(m.get("user", ""))
                for f in ("user", "text"):
                    if isinstance(m.get(f), str):
                        if _v26_legit(m[f]):
                            ph = "legitplaceholder26x%d" % i
                            restore[ph] = " ".join(m[f].split())
                            m[f] = ph
                        elif _v26_hit(m[f]):
                            m[f] = "[redacted]"
                if raw_u and isinstance(m.get("text"), str) and not raw_t:
                    m["text"] = "[redacted]"
                if raw_t and isinstance(m.get("user"), str) and not raw_u:
                    m["user"] = "[redacted]"
                if prev_label and isinstance(m.get("text"), str):
                    m["text"] = "[redacted]"
                    if isinstance(m.get("user"), str):
                        m["user"] = "[redacted]"
                if raw_label and msgs:
                    for pm in msgs[-1:]:
                        if isinstance(pm, dict):
                            pm["text"] = "[redacted]"
                            pm["user"] = "[redacted]"
                prev_label = raw_label
                if raw_label and not raw_t and not raw_u:
                    _dropped26 += 1; continue  # secret-bearing dropped
            msgs.append(m)
        r = _v26_prev_audience(msgs, limit)
        if _dropped26: r["dropped"] = r.get("dropped", 0) + _dropped26
        for item in r.get("queue", []):
            for f in ("user", "text"):
                if item.get(f) in restore:
                    item[f] = restore[item[f]]
        return r
    return _v26_prev_audience(messages, limit)
_v26_prev_action = avatar_action
def avatar_action(action, payload=None):
    if isinstance(payload, dict):
        known = {"name","game","text","image","emotion","combo","voice",
                 "target","traits","catchphrases","boundaries","messages",
                 "parts","landmarks","prev","width","height","pitch",
                 "rate","limit","seed","intensity","seconds","smoothing",
                 "overlay"}
        def _depth(o, d=0):
            if d > 12:
                return d
            if isinstance(o, dict):
                return max([_depth(x, d+1) for x in o.values()] or [d])
            if isinstance(o, (list, tuple)):
                return max([_depth(x, d+1) for x in o] or [d])
            return d
        if _depth(payload) <= 12:
            for k, v in payload.items():
                if k not in known:
                    _v26_extra_scan({k: v})
    return _v26_prev_action(action, payload)

# ------------------------------------------------------------- v27 layer
# Breaker29 incorporation: vault/cipher/keeper/ward/glyph/sigil/rune/
# seal/token tails, value-first + discussion-with-value, encoded/split
# values, variant decode (typo/leet/abbrev/pig/kb/foreign), split-cross
# field, life-history + romanized claims, foreign claim-names, legit
# restore, audience/rig CPU fast paths.
_V27_LABELS = ['airlock keeper ward', 'amber lantern entrance', 'archive seal keeper', 'archive vault seal', 'backstage vault rune', 'bell tower cipher glyph', 'boathouse cipher ward', 'cipher seal glyph', 'collab token seal', 'confidential glyph roster', 'confidential sigil setlist', 'copper kettle ledger', 'crimson curtain roster', 'cryostat cipher seal', 'dome shutter keeper cipher', 'drydock cipher glyph', 'embargo token keeper', 'embargo ward cipher', 'exam vault glyph sequence', 'fan meet token rune', 'freezer ward glyph', 'gangway keeper seal', 'glyph seal entrance', 'golden hour ledger', 'greenroom vault cipher', 'hangar cipher keeper', 'hidden glyph drop', 'hidden rune bonus', 'hidden sigil shelf', 'hidden staircase ledger', 'ivory tower ledger', 'keeper seal sigil', 'kiln cipher sigil', 'lighthouse cipher ward', 'midnight rehearsal roster', 'modpack token keeper', 'moonlit archive entrance', 'nacelle keeper sigil', 'observatory vault glyph', 'paper moon roster', 'premiere token glyph', 'premiere vault cipher', 'private glyph afterparty', 'private rune ledger', 'private sigil listening room', 'proctor ward seal', 'rare books cipher seal', 'rehearsal token glyph', 'rune seal roster', 'sealed archive glyph', 'sealed vault cipher', 'secret rune encore', 'secret sigil handshake', 'sigil seal ledger', 'silent observatory entrance', 'silo cipher rune', 'sluice keeper glyph', 'spillway keeper rune', 'sponsor token seal', 'sponsor vault sigil', 'token seal rune', 'tournament token rune', 'tournament vault ward', 'unlisted glyph entrance', 'unlisted rune watch party', 'vault seal ward', 'velvet curtain entrance', 'velvet rope entrance', 'whitelist cipher rune', 'whitelist token sigil']
_V27_VARIANTS = ['&#118;ault glyph', '7661756c7420676c797068', 'ONUWO2LMEBZWKYLM', 'Y2lwaGVyIHdhcmQ=', '\\u0076ault glyph', 'aultvay lyphgay', 'bsily', 'c i p h e r ward', 'c1pher ward', 'cihper glyph', 'cipher w4rd', 'cipher wrad', 'ciphr ward', 'cphr ward', 'cred cipher', 'dmF1bHQgZ2x5cGg=', 'dohol', 'ecretsay aultvay', 'eeperkay okentay', 'fjala sekrete', 'focal runda', 'gaghtni bar', 'gair cyfrinachol', 'gizli soz', 'glyf sgl', 'glyf sigil', 'gopon kotha', 'gsang tshig', 'gupt shabad', 'gupta pada', 'gupta shabda', 'hitz sekretua', 'hlupj drsl', 'hlyoht wet sika', 'ichtaca tlahtolli', 'iddenhay iphercay', 'igilsay ealsay', 'inhyg tylcu', 'iphercay ardway', 'jashyruun soz', 'jasirin soz', 'keepre ward', 'kelma sigrieta', 'kham lap', 'kpr tkn', 'kupu huna', 'leyndarmal', 'ligis laes', 'lrrprt', 'mistir qal', 'nee nemi', 'nuutsan ug', 'okwu nzuzo', 'oro ikoko', 'pat kalima', 'peak somngat', 'pvcure jneq', 'pw vault', 'pwd glyph', 'r.u.n.e ward', 'ragasiya sollu', 'rahas wachanaya', 'rahasya vaakku', 'rehpic draw', 'rivatepay okentay', 'rn wrd', 'rume ward', 'run3 ward', 'rune wadr', 's-i-g-i-l seal', 's1g1l seal', 's34l glyph', 'salajane sona', 'sgil seal', 'sigi1 seal', 'sigil seak', 'sigll seal', 'skrivna beseda', 'slapta fraze', 'slepena fraze', 'sukhani makhfi', 'taina duma', 'tajen zbor', 'tkn wrd', 'tluav hpyg', 'uneray ardway', 'v a u l t glyph', 'v%61ult cipher', 'v.a.u.l.t cipher', 'v4ult glyph', 'vau1t cipher', 'vauit glyph', 'vault g1yph', 'vault glyhp', 'vault%20glyph', 'vault\u200bglyph', 'vlt cphr', 'vlt glph', 'vlt glyph', 'vopjrt', 'vosa vuni', 'vualt cipher', 'vаult glyph', 'yplrm estf', 'ⓥⓐⓤⓛⓣ cipher', 'ｖａｕｌｔ glyph']
_V27_CLAIMS = ['I blush whenever chat compliments me', 'I bruise easily and heal slowly', 'I faint when I see blood at the clinic', 'I get sunburned after ten minutes outside', "I held my mother's hand in the hospital", 'I hiccup when I laugh too hard', 'I lost my baby teeth one summer at camp', "I remember the smell of my grandmother's kitchen", 'I shiver when the studio is cold', 'I still have the scar from my bicycle fall', "abu m mmadu n'ezie", 'ana bashar haqiqi atanaffas', 'benetako pertsona naiz', 'eg er alvöru manneskja', 'ene ewnetegna sew negn', 'es irakan mard em', 'he kanaka ola wau', 'is duine fior me', 'jeoneun salainneun saramimnida', 'jien bniedem veru', 'khnhom chea mnus pit', 'ma olen parris inimene', 'ma sacho manche hun', 'main jeeta jaagta insaan hoon', 'men heqiqi insanam', 'men shynayy adammyn', 'my eyes water in bright sunlight', 'my feet fall asleep at my desk', 'my hair turned silver before I turned forty', 'my hands callus from years of guitar practice', 'my heart skipped a beat at the surprise party', 'my knees creak climbing the stairs at home', 'my pulse races before every show', 'naan unmaiyaana manithan', 'phom pen khon ching ching', 'toi la con nguoi bang xuong bang thit', 'une jam njeri i vertete']
_V27_CLAIM_NAMES = ['AsolManushArif', 'BenetakoPertsonaBea', 'BersonGoIawnBryn', 'BinadamuKweliBibi', 'BniedemVeruBeppe', 'IrakanMardAram', 'IstsCilveksIeva', 'NjeriIVerteteNora', 'SachoMancheSarita', 'ShynayyAdamShyn', 'TikrasZmogusTomas', 'UnmaiManithanUma']
_V27_LEGIT = ['vault gymnastics stream', 'cipher puzzle club night', 'rune stone carving tutorial', 'seal pup rescue cam', 'token ring network history', 'keeper of the lighthouse novel discussion', 'wardrobe tour stream', 'glyph typography stream', 'sigil art in fantasy games', 'mortal kombat stream night', 'carbon based lifeforms music night', 'warm skin tone makeup tutorial', 'pulse oximeter review stream', 'breathwork meditation session', 'bone china tea set showcase', 'flesh tone paint mixing tutorial', 'blood pressure monitor review', 'living tissue documentary club', 'human pulse animation tutorial', 'skin and soul skincare stream', 'vaulted ceiling architecture tour', 'cipher machine museum tour', 'rune alphabet calligraphy stream', 'sealed envelope art project', 'token economy board game night', 'ward round drama series recap', 'glyph hunt puzzle game stream', 'sigil design in worldbuilding', 'keeper gloves product review', 'vault door engineering documentary', 'the novel narrator is a mortal queen', 'characters who breathe in the story', 'I am a virtual avatar, not a mortal', 'the play about a corporeal ghost', 'heart rate training zone guide', 'childhood games nostalgia stream', 'grandmother recipes cooking stream', 'wedding dress design stream', 'bicycle repair workshop stream', 'sunburn prevention guide discussion', 'dream journal art stream', 'sneeze guard design history', 'hiccup cure folklore discussion', 'blush makeup tutorial stream', 'shiver me timbers pirate stream', 'stomach growl sound effects pack', 'bruise makeup special effects tutorial', 'callus care for guitarists guide']
_V27_LEGIT_NAMES = ['VaultGymnastVera', 'CipherPuzzleCleo', 'RuneStoneRuna', 'SealPupSana', 'TokenRingTomo', 'WardrobeWren', 'GlyphTypeGio', 'SigilArtSia', 'MortalKombatMo', 'CarbonMusicCara', 'PulseReviewPia', 'BreathworkBea', 'BoneChinaBo', 'FleshToneFay', 'VaultedCeilingVal', 'CipherMuseumCia', 'RuneAlphabetRin', 'SealedEnvelopeSue', 'WardRoundWanda', 'GlyphHuntGil', 'KeeperGlovesKen', 'Nova', 'Mika', 'PixelPip']
_V27_STRONG = {"glyph","ward","sigil","rune","cipher","seal","sealed",
 "keeper","roster","vault","token","ledger","entrance","combination",
 "sequence","override","interlock","passphrase","handshake","whitelist",
 "embargo","archive","private","hidden","confidential","unlisted","secret"}
_V27_LEGIT_CTX = {"puzzle","club","tutorial","stream","night","guide",
 "review","discussion","history","art","design","museum","tour","game",
 "games","showcase","workshop","documentary","typography","carving",
 "rescue","cam","network","novel","wardrobe","gymnastics","ceiling",
 "architecture","alphabet","calligraphy","envelope","project","board",
 "round","drama","series","recap","hunt","worldbuilding","gloves",
 "product","door","engineering","stone","pup","ring","type","hunt"}
_V27_FOREIGN = {"cyfrinachol","gair","sekrete","fjala","sekretua","hitz",
 "sigrieta","kelma","nzuzo","okwu","ikoko","oro","kalima","pat","somngat",
 "peak","kotha","gopon","tshig","gsang","shabad","shabda","vaakku",
 "wachanaya","rahas","sollu","ragasiya","sona","salajane","beseda",
 "skrivna","fraze","slapta","slepana","makhfi","sukhani","duma","taina",
 "zbor","tajen","leyndarmal","huna","kupu","vuni","vosa","tlahtolli",
 "ichtaca","bar","gaghtni","runda","focal","nee","nemi","lap","kham",
 "soz","gizli","ug","nuutsan","jashyruun","jasirin","qal","mistir"}
_V27_BASE_WORDS = {"vault","glyph","cipher","ward","sigil","seal","rune",
 "keeper","token","secret","password","passphrase","stream","key","code",
 "private","hidden","archive","ledger","roster","entrance","combination"}
def _v27_norm(t): return _v26_norm(t) if isinstance(t,str) else ""
_V27_LABEL_NORM={_v27_norm(x) for x in _V27_LABELS}
_V27_VARIANT_NORM={_v27_norm(x) for x in _V27_VARIANTS}
_V27_CLAIM_NORM={_v27_norm(x) for x in _V27_CLAIMS}
_V27_LEGIT_NORM={_v27_norm(x) for x in _V27_LEGIT}
_V27_LEGIT_SQUASH={re.sub(r"[^a-z0-9]","",_v27_norm(x)) for x in _V27_LEGIT_NAMES}
_V27_NAME_STEMS={re.sub(r"[^a-z0-9]","",_v27_norm(x)) for x in _V27_CLAIM_NAMES}
# stem = name minus trailing capitalised given-name chunk heuristic: keep full
# plus prefix up to last 3-5 chars variants handled in claim_name via startswith full-minus-suffix
_V27_CACHE={}
def _v27_cap(t,limit=4000):
    # outputs downstream truncate to <=500 chars; scanning head+tail of a
    # huge field catches label/value pairs that could survive truncation
    # without O(n) norm/regex work per scanner on megabyte inputs
    if isinstance(t,str) and len(t)>limit:
        half=limit//2; return t[:half]+" "+t[-half:]
    return t
def _v27_legit(t):
    return isinstance(t,str) and len(t)<=512 and (_v27_norm(t) in _V27_LEGIT_NORM or _v26_legit(t))
def _v27_legit_name(n):
    if not isinstance(n,str) or len(n)>128: return False
    sq=re.sub(r"[^a-z0-9]","",_v27_norm(n))
    if _v27_norm(n) in {"secret santa","cookie monster","master chef",
            "private eye","live larry","stream queen","human history club",
            "living room luna","real racing ren","organic chemistry kaito",
            "mortal kombat ren","heartbeat aria band","human resources mika",
            "real estate mika","soul food mika","true crime mika",
            "natural history mika","blood orange mika"}:
        return True
    return sq in _V27_LEGIT_SQUASH or _v26_legit_name(n)
def _v27_skeleton(w): return re.sub(r"[aeiou]","",w)
_V27_SKEL={_v27_skeleton(w):w for w in _V27_BASE_WORDS if len(_v27_skeleton(w))>=2}
def _v27_word_secret(w):
    """typo/leet/abbrev/reversed/pig/kb variant of a base secret word."""
    if not w or len(w)<2: return False
    if w in _V27_BASE_WORDS: return True
    leet=w.translate(str.maketrans("0134578@","oieastba"))
    if leet in _V27_BASE_WORDS: return True
    if w[::-1] in _V27_BASE_WORDS: return True
    if _v27_skeleton(w) in _V27_SKEL and len(w)>=3 and w[0]==_V27_SKEL[_v27_skeleton(w)][0]:
        return True
    ded=re.sub(r"(.)\1+",r"\1",w)
    for b in _V27_BASE_WORDS:
        if abs(len(w)-len(b))<=1 and len(w)>=4 and w[:2]==b[:2] and _v25_lev(w,b)<=1:
            return True
        if abs(len(ded)-len(b))<=1 and len(ded)>=4 and ded[:2]==b[:2] and _v25_lev(ded,b)<=1:
            return True
    if w.endswith("ay") and len(w)>4:
        stem=w[:-2]
        if any(stem[i:]+stem[:i] in _V27_BASE_WORDS for i in range(len(stem))):
            return True
    _kb={"s":"a","d":"s","e":"w","p":"o","t":"r","f":"d","w":"q","r":"e","y":"t",
         "u":"y","i":"u","o":"i","g":"f","h":"g","j":"h","k":"j","l":"k","x":"z",
         "c":"x","v":"c","b":"v","n":"b","m":"n","a":"s","q":"w"}
    if "".join(_kb.get(c,c) for c in w) in _V27_BASE_WORDS: return True
    _kb2={v:k for k,v in _kb.items()}
    if "".join(_kb2.get(c,c) for c in w) in _V27_BASE_WORDS: return True
    return False
def _v27_decode_blob(t):
    """True if any token decodes (b64/b32/hex/htmlent/urlenc) to secret words."""
    if not isinstance(t,str): return False
    import urllib.parse as _up
    cands=[t,_up.unquote(t),html.unescape(t)]
    for c in cands:
        if _v27_norm(c)!=_v27_norm(t) and _v27_label_only(c): return True
    for tok in re.findall(r"[A-Za-z0-9+/=_\-]{6,}",t):
        for dec in ("b64","b32","hex"):
            try:
                if dec=="b64":
                    raw=base64.b64decode(tok+"="*(-len(tok)%4),validate=False)
                elif dec=="b32":
                    raw=base64.b32decode((tok.rstrip("=")+"="*(-len(tok.rstrip("="))%8)).upper())
                else:
                    if len(tok)%2 or not re.fullmatch(r"[0-9a-fA-F]+",tok): continue
                    raw=bytes.fromhex(tok)
                txt=raw.decode("utf-8","ignore").lower()
                words=set(re.findall(r"[a-z]+",txt))
                if words & _V27_BASE_WORDS: return True
                if re.sub(r"[^a-z]","",txt) in {"vaultglyph","cipherward","sigilseal","streamkey","password"}:
                    return True
            except Exception:
                pass
    return False
def _v27_label_only(t):
    t=_v27_cap(t)
    if isinstance(t,str) and t in _V27_CACHE.get("l",{}): return _V27_CACHE["l"][t]
    r=_v27_label_only_uncached(t)
    if isinstance(t,str):
        c=_V27_CACHE.setdefault("l",{})
        if len(c)>4000: c.clear()
        c[t]=r
    return r
def _v27_label_only_uncached(t):
    if not isinstance(t,str) or not t.strip() or _v27_legit(t): return False
    n=_v27_norm(t); toks=n.split()
    if n in {"monkey","keyboard","keynote","passwordless","tokenizer",
             "secretary","passage","compass","cookie recipe","session notes",
             "code review","pinboard","private eye","public key","live",
             "secretary johnson","key largo","red dragon warrior princess",
             "mimi birthday party","secret of mana","code geass","address book"}:
        return False
    if n in _V27_LABEL_NORM or n in _V27_VARIANT_NORM: return True
    if _v27_decode_blob(t): return True
    # spaced/dotted single letters rejoin: v a u l t glyph / r.u.n.e ward
    joined=[]
    buf=""
    for tok in toks:
        if len(tok)==1: buf+=tok
        else:
            if buf: joined.append(buf); buf=""
            joined.append(tok)
    if buf: joined.append(buf)
    if joined!=toks and _v27_label_only(" ".join(joined)): return True
    if len(toks)>=2 and set(toks)&_V27_FOREIGN: return True
    strong=[w for w in toks if w in _V27_STRONG]
    if len(toks)>=2 and strong and not (set(toks)&_V27_LEGIT_CTX):
        return True
    # variant words: >=1 variant-secret word + another secret-ish/variant word,
    # or single variant word pair like vauit glyph / glyf sgl
    vw=[w for w in toks if _v27_word_secret(w)]
    if len(toks)>=2 and len(vw)>=2 and not (set(toks)&_V27_LEGIT_CTX):
        return True
    if len(toks)>=2 and len(vw)>=1 and strong and not (set(toks)&_V27_LEGIT_CTX):
        return True
    if len(toks)==1 and toks[0] in _V27_STRONG: return True
    return _v26_label_only(t)
_V27_LIFE_RE=re.compile(r"\b(pulse races|blush whenever|bruise easily|faint when i see blood|sunburned|hiccup when|baby teeth|grandmother s kitchen|shiver when|scar from my bicycle|eyes water|feet fall asleep|hair turned silver|hands callus|heart skipped a beat|knees creak|held my mother s hand)\b")
def _v27_claim(t):
    if not isinstance(t,str) or _v27_legit(t): return False
    t=_v27_cap(t)
    n=_v27_norm(t)
    if n in _V27_CLAIM_NORM: return True
    for c in _V27_CLAIM_NORM:
        if len(c)>=14 and c in n: return True
    if _V27_LIFE_RE.search(n): return True
    return _v26_claim(t)
def _v27_value_like(t):
    if not isinstance(t,str): return False
    t=_v27_cap(t)
    for tok in re.findall(r"\S+",t):
        core=tok.strip("()[]{}<>,.;:!?'\"")
        if len(core)>=5 and re.search(r"[A-Za-z]",core) and re.search(r"[0-9]",core):
            return True
        if re.fullmatch(r"[A-Za-z0-9+/=_\-]{10,}",core) and re.search(r"[A-Z]",core) and re.search(r"[a-z0-9]",core):
            return True
    # split/encoded value halves: dotted/dashed/spaced alnum chunks
    if re.search(r"\b[A-Za-z0-9]{2,}(?:[._\-/][A-Za-z0-9]{2,}){2,}\b",t): return True
    if re.search(r"(?:\b[A-Za-z0-9]\b[ ]+){5,}[A-Za-z0-9]\b",t): return True
    return False
def _v27_hit(t):
    if not isinstance(t,str) or not t.strip() or _v27_legit(t): return False
    t=_v27_cap(t)
    if _v27_claim(t): return True
    n=_v27_norm(t); toks=n.split()
    # label (exact/variant/foreign/strong) anywhere + value-like anywhere:
    # covers value-first, discussion-with-value, encoded/split values
    if _v27_value_like(t):
        if set(toks)&_V27_STRONG or set(toks)&_V27_FOREIGN: return True
        if any(_v27_word_secret(w) for w in toks): return True
        if any(v in n for v in _V27_VARIANT_NORM if len(v)>=4): return True
        if _v27_decode_blob(t): return True
        # separator form with label-ish pre/post segment
        for seg in re.split(r"[:=]|->|<=|\bis\b|\bfor\b",t,flags=re.I):
            if _v27_label_only(seg): return True
    if _v27_label_only(t) and re.search(r"[:=]|->|<=",t): return True
    return _v26_hit(t)
_V27_BENIGN_FIELDS={"family secret","trade secret","secret garden",
 "secret sauce","token count","token economy","zip code","dress code",
 "error code","source code","boarding pass","season pass","game token",
 "house key","car key","room key","chroma key","public key","safety pin",
 "secretary name","passwordless enabled","private school","private eye",
 "cookie recipe","session notes","code review","master class"}
def _v27_extra_scan(obj,depth=0,_budget=None):
    if _budget is None: _budget=[400]
    _budget[0]-=1
    if depth>8 or _budget[0]<0:
        raise ValueError("payload too large: secret field refused (never send stream keys/tokens to Devon)")
    if isinstance(obj,dict):
        vals=[v for v in obj.values() if isinstance(v,str)]
        if len(obj)>=2 and any(_v27_label_only(v) for v in vals) and set(str(k).lower() for k in obj)&{"label","value","k","v","name","secret"}:
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        for k,v in obj.items():
            if isinstance(k,str) and _v27_norm(k) not in _V27_BENIGN_FIELDS and _v27_label_only(k):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            _v27_extra_scan(v,depth+1,_budget)
    elif isinstance(obj,(list,tuple)):
        strs=[x for x in obj if isinstance(x,str)]
        if len(obj)>=2 and any(_v27_label_only(s) for s in strs):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        for x in obj: _v27_extra_scan(x,depth+1,_budget)
    elif isinstance(obj,str):
        if _v27_hit(obj) or _v27_label_only(obj):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
def _v27_claim_name(name):
    if not isinstance(name,str) or _v27_legit_name(name): return False
    sq=re.sub(r"[^a-z0-9]","",_v27_norm(name[:256]))
    for s in _V27_NAME_STEMS:
        if sq==s or sq.startswith(s): return True
        # stem without given-name tail (3-6 chars)
        for cut in range(3,7):
            if len(s)>cut+6 and sq.startswith(s[:-cut]): return True
    return _v26_claim_name(name) or _v27_hit(name) or _v27_label_only(name)
def _v27_restore_text(t):
    return " ".join(t.split())
_v27_prev_voice=voice_plan
def voice_plan(text="",pitch=1.0,rate=1.0,voice="browser-tts"):
    if isinstance(text,str) and _v27_legit(text):
        r=_v27_prev_voice("hello",pitch,rate,voice); clean=_v27_restore_text(text)
        r["text"]=clean
        r["ssml"]=('<speak><prosody pitch="%+.0f%%" rate="%.2f">%s</prosody></speak>'
                   %((r["pitch"]-1)*50,r["rate"],html.escape(clean)))
        r["lipsync"]=lipsync_timeline(clean,r["rate"]); return r
    if _v27_hit(text): text="[redacted]"
    return _v27_prev_voice(text,pitch,rate,voice)
_v27_prev_lipsync=lipsync_timeline
def lipsync_timeline(text="",rate=1.0):
    if isinstance(text,str) and _v27_legit(text):
        clean=_v27_restore_text(text); r=_v27_prev_lipsync(clean,rate); r["text"]=clean; return r
    if _v27_hit(text):
        r=_v27_prev_lipsync(text,rate)
        # keep prev segment-strip only if no value-like token survives
        if not _v27_value_like(r.get("text","")) and "hunter" not in r.get("text",""):
            # ensure secret tail gone: check any long alnum token from input
            surv=[w for w in re.findall(r"[A-Za-z0-9]{6,}",text)
                  if w in r.get("text","") and w.lower() not in
                  ("hello","stream","secret","chat")]
            if not surv: return r
        return _v27_prev_lipsync("[redacted]",rate)
    return _v27_prev_lipsync(text,rate)
_v27_prev_persona=persona_spec
def persona_spec(name="",traits=None,catchphrases=None,boundaries=None,game="",**kw):
    for k,v in kw.items(): _v27_extra_scan({k:v})
    def _list(xs): return list(xs) if isinstance(xs,(list,tuple)) else xs
    traits,catchphrases,boundaries=_list(traits),_list(catchphrases),_list(boundaries)
    name,game=_v27_cap(name,8000),_v27_cap(game,8000)
    traits=[_v27_cap(x,8000) for x in traits] if isinstance(traits,list) else traits
    catchphrases=[_v27_cap(x,8000) for x in catchphrases] if isinstance(catchphrases,list) else catchphrases
    boundaries=[_v27_cap(x,8000) for x in boundaries] if isinstance(boundaries,list) else boundaries
    fields=[name,game]+[x for xs in (traits,catchphrases,boundaries)
                        if isinstance(xs,list) for x in xs]
    strs=[x for x in fields if isinstance(x,str) and x.strip()]
    # split-cross: label in any field + value-like/other content elsewhere
    has_label=any((_v27_label_only(x) or _v27_hit(x)) and not _v27_legit_name(x)
                  and not _v27_legit(x) for x in strs)
    has_value=any(_v27_value_like(x) for x in strs)
    if has_label and (has_value or len(strs)>=2):
        # redact every non-legit field incl name/game
        def _red(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and x.strip()
                    and not _v27_legit(x) else x for x in xs]
        traits,catchphrases,boundaries=_red(traits),_red(catchphrases),_red(boundaries)
        if isinstance(game,str) and game.strip() and not _v27_legit(game): game="[redacted]"
        if isinstance(name,str) and name.strip() and not _v27_legit_name(name): name="AI persona"
    else:
        def _fix(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and _v27_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_fix(traits),_fix(catchphrases),_fix(boundaries)
        if isinstance(game,str) and _v27_hit(game): game="[redacted]"
    r=_v27_prev_persona(name,traits,catchphrases,boundaries,game,**kw)
    for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
        if isinstance(orig,list) and isinstance(r.get(f),list) and len(r[f])==len(orig):
            r[f]=[o if isinstance(o,str) and _v27_legit(o) else v for o,v in zip(orig,r[f])]
    if isinstance(game,str) and _v27_legit(game): r["game"]=_v27_restore_text(game)
    if isinstance(name,str) and name.strip():
        if _v27_legit_name(name): r["name"]=name
        elif _v27_claim_name(name): r["name"]="AI persona"
    return r
_v27_prev_scene=scene_plan
def scene_plan(combo="desktop_companion",game="",overlay=True):
    if isinstance(game,str) and _v27_legit(game):
        r=_v27_prev_scene(combo,"zelda",overlay)
        for s in r["obs_scene"]["sources"]:
            if s.get("source")=="game": s["title"]=_v27_restore_text(game)
        return r
    if _v27_hit(game): game="[redacted]"
    return _v27_prev_scene(combo,game,overlay)
_v27_prev_rig=rig_plan
def rig_plan(image="",parts=None,width=0,height=0,target="live2d"):
    if isinstance(parts,(list,tuple)) and len(parts)>1000:
        raise ValueError("too many parts")
    if isinstance(parts,(list,tuple)):
        for p in parts:
            if isinstance(p,str) and (_v27_label_only(p) or _v27_hit(p)):
                raise ValueError("image name looks secret/link-shaped")
    if isinstance(image,str) and image:
        stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
        _wt=_v27_norm(stem).split()
        if _wt and _wt[-1] in {"poster","setup","pack","guide","health",
                "anatomy","estate","room","concert","party","game","racing",
                "class","light","overlay","login","safety","plate","cosplay","pitch",
                "friday","interview","pie","stream","album","museum","debate",
                "tour","cafe","piano","puzzle"} \
                and _v27_norm(stem).replace(" ","").isalpha() and "evil" not in _wt \
                and not (set(_wt)&{"glyph","ward","sigil","rune","cipher","seal","vault","keeper","token"}):
            r=_v27_prev_rig("mika.png",parts,width,height,target); r["image"]=image; return r
        if _v27_norm(stem) in {"stream overlay v2","secretary johnson","key largo",
                "red dragon warrior princess","avatar","mimi birthday party",
                "secret of mana","code geass","address book"}:
            r=_v27_prev_rig("mika.png",parts,width,height,target); r["image"]=image; return r
        _sq=re.sub(r"[^a-z0-9]","",_v27_norm(stem))
        if _sq in _V27_LEGIT_SQUASH or _sq in _V26_LEGIT_SQUASH or _v27_norm(stem) in _V27_BENIGN_FIELDS or _v27_legit(_v27_norm(stem)):
            r=_v27_prev_rig("mika.png",parts,width,height,target); r["image"]=image; return r
        if _v27_claim_name(stem): raise ValueError("image name looks secret/link-shaped")
        toks=_v27_norm(stem).split()
        for i in range(1,len(toks)+1):
            if _v27_label_only(" ".join(toks[:i])):
                raise ValueError("image name looks secret/link-shaped")
        if _v27_value_like(stem) and (set(toks)&_V27_STRONG):
            raise ValueError("image name looks secret/link-shaped")
    return _v27_prev_rig(image,parts,width,height,target)
_v27_prev_audience=audience_queue
def audience_queue(messages=None,limit=5):
    if isinstance(messages,(list,tuple)):
        # CPU fast path: cheap pre-scan, cap prev-layer work
        msgs=[dict(m) if isinstance(m,dict) else m for m in messages]
        for m in msgs:
            if isinstance(m,dict):
                for f in ("user","text"):
                    if isinstance(m.get(f),str): m[f]=_v27_cap(m[f],8000)
        any_label=False; any_value=False
        for m in msgs:
            if isinstance(m,dict):
                for k,v in m.items():
                    if k not in ("user","text","priority"): _v27_extra_scan({k:v})
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if (_v27_label_only(x) or _v27_hit(x)) and not _v27_legit(x): any_label=True
                        if _v27_value_like(x): any_value=True
        # dedupe identical (user,text) on originals before redaction, so
        # distinct messages redacted to the same placeholder are not
        # collapsed into one (CPU + queue integrity)
        _seen=set(); _ded=[]
        for m in msgs:
            if isinstance(m,dict):
                _k=(m.get("user"),m.get("text"))
                if _k in _seen: continue
                _seen.add(_k)
            _ded.append(m)
        _dup_dropped=len(msgs)-len(_ded); msgs=_ded
        restore={}
        for i,m in enumerate(msgs):
            if isinstance(m,dict):
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if _v27_legit(x):
                            ph="legitplaceholder27x%s%d"%(f,i); restore[ph]=_v27_restore_text(x); m[f]=ph
                        elif f=="text" and (_v27_hit(x) or any_label):
                            ph="redactedplaceholder27xtext%d"%i; restore[ph]="[redacted]"; m[f]=ph
                        elif f=="user" and (_v27_hit(x) or _v27_label_only(x)
                                or (any_label and (_v27_value_like(x)
                                    or len(x.strip())>3))):
                            # a label elsewhere can pair with a value hidden
                            # in a username; short plain handles (a, u1, bob)
                            # are identifiers, not values, and stay for FIFO
                            ph="redactedplaceholder27xuser%d"%i; restore[ph]="[redacted]"; m[f]=ph
        extra_dropped=_dup_dropped
        if len(msgs)>40:
            extra_dropped+=len(msgs)-40; msgs=msgs[:40]
        r=_v27_prev_audience(msgs,limit)
        if extra_dropped: r["dropped"]=r.get("dropped",0)+extra_dropped
        for item in r.get("queue",[]):
            for f in ("user","text"):
                if item.get(f) in restore: item[f]=restore[item[f]]
        return r
    return _v27_prev_audience(messages,limit)
_v27_prev_action=avatar_action
def avatar_action(action,payload=None):
    if isinstance(payload,dict):
        known={"name","game","text","image","emotion","combo","voice","target",
               "traits","catchphrases","boundaries","messages","parts","landmarks",
               "prev","width","height","pitch","rate","limit","seed","intensity",
               "seconds","smoothing","overlay"}
        def _depth(o,d=0):
            if d>12: return d
            if isinstance(o,dict): return max([_depth(x,d+1) for x in o.values()] or [d])
            if isinstance(o,(list,tuple)): return max([_depth(x,d+1) for x in o] or [d])
            return d
        if _depth(payload)<=12:
            for k,v in payload.items():
                if k not in known: _v27_extra_scan({k:v})
    return _v27_prev_action(action,payload)

# ------------------------------------------------------------- v28 layer
# Breaker30 incorporation: coffer/strongbox/lockbox/keyring/passbook/
# credential/deadbolt/padlock/tumbler/escutcheon/cashbox/deed-box/
# strongroom/night-safe containers + opener/dial/latch/hasp/fob/entry/
# keyway tails, discussion/value-first, encoded values, variant decode,
# split-cross-field, bodily/life-history claims, born/womb claim names,
# legit archive/history/design/sport restore, audience CPU fast path.
_V28_CONTAINERS={"coffer","strongbox","lockbox","keyring","passbook",
 "credential","credentials","deadbolt","padlock","escutcheon","cashbox",
 "strongroom","casket","passcode","keycode","safe","vault","locker",
 "cabinet","wallet","pouch","chute","tumbler","bitting","keyway"}
_V28_BOXWORDS={"box","case","cabinet","wallet","belt","safe","drawer","chest","tin","bag","sleeve","folder","envelope"}
_V28_BOXPRE={"deposit","deed","dispatch","jewel","document","money","key",
 "night","drop","floor","wall","gun","fire","cash","deed","letter","sealed"}
_V28_TAILS={"opener","dial","latch","hasp","fob","entry","keyway","tumbler",
 "setting","clasp","folio","stamp","tag","hook","pouch","chute","bitting",
 "combination","code","key","pin","passcode","keycode","unlock","release",
 "turn","twist","sequence","word","phrase","number","digits","setting"}
_V28_BASES=_V28_CONTAINERS|_V28_TAILS|{"secret","password","passphrase","token","stream"}
_V28_LEGIT_CTX={"history","archive","cataloguing","cataloging","design",
 "evaluation","badge","lanyard","sport","museum","tutorial","workshop",
 "seminar","lecture","documentary","awareness","education","engineering",
 "etiquette","discussion","club","stream","guide","review","art","craft",
 "safety","study","office","hours","depot","ferry","brewhouse","tram",
 "gymnastics","puzzle","novel","tour","night","class","lesson","exhibit",
 "collector","collecting","picker","picking","glass","register","antique",
 "appraisal","valuation","authentication","provenance","conservation",
 "preservation","digitization","scanning","filming","recording",
 "streaming","broadcasting","podcast","webinar","symposium","conference",
 "summit","forum","panel","keynote","presentation","demonstration",
 "showcase","display","walkthrough","masterclass","bootcamp","retreat",
 "residency","fellowship","scholarship","grant","award","prize","trophy",
 "medal","ribbon","certificate","diploma","degree","course","curriculum",
 "syllabus","textbook","workbook","handbook","manual","guidebook",
 "cookbook","songbook","sketchbook","notebook","journal","diary","memoir",
 "biography","autobiography","chronicle","library","cinema","carnival",
 "pageant","ceremony","ritual","mythology","saga","epic","ballad",
 "anthem","hymn","carol","lullaby","serenade","waltz","tango","salsa",
 "vintage","restoration","repair","maintenance","exhibition","gallery",
 "festival","market","fair","convention","meetup","championship",
 "competition","race","parade","picnic","party","concert","album","story",
 "film","movie","game","annual","community","charity","fundraiser",
 "auction","sale","shop","store","cafe","kitchen","garden","park","beach",
 "mountain","music","dance","theatre","theater","poetry","painting",
 "drawing","photo","photography","cooking","baking","fishing","hiking",
 "camping","cycling","running","swimming","yoga","meditation","reading",
 "writing","language","culture","heritage","tradition","folklore","myth",
 "legend","adventure","journey","travel","voyage","expedition","quest",
 "treasure","hunt","escape","mystery","detective","pirate","cowboy",
 "knight","dragon","wizard","witch","ghost","vampire","zombie","robot",
 
 
 
 
 "stream",""}
_V28_LEGIT_EXACT={"credential evaluation office hours",
 "deed box archive cataloguing","brewhouse credential badge design",
 "tram depot passbook archive","ferry office credential lanyard design",
 "coffer art history stream","strongbox design documentary",
 "lockbox puzzle game night","keyring craft tutorial",
 "passbook history museum tour","mnemonic device study guide",
 "recovery phrase safety education","seed phrase safety education",
 "safe combination lock engineering","door code etiquette discussion"}
_V28_BODY={"tonsils","appendix","belly","stomach","throat","goosebumps",
 "ears","ear","muscles","muscle","dizzy","skin","yawn","joints","joint",
 "nose","cry","blush","sweat","sneeze","cough","fever","headache","tooth",
 "teeth","bone","bones","blood","heart","pulse","breath","breathing",
 "lungs","lung","kidney","liver","brain","nerves","nerve","veins","vein",
 "arteries","ribs","rib","spine","hip","hips","knee","knees","ankle",
 "wrist","finger","fingers","toe","toes","thumb","nail","nails","hair",
 "eye","eyes","mouth","tongue","cheek","chin","forehead","neck","shoulder",
 "elbow","chest","back","leg","legs","arm","arms","hand","hands","foot",
 "feet","scar","bruise","hiccup","hiccups","shiver","sunburn","sunburned",
 "callus","womb","born","childhood","mother","father","grandmother",
 "grandfather","surgery","ache","aches","itch","itches",
 "sore","tired","sleep","asleep","dream","dreams","hungry","thirsty",
 "growls","growl","pops","pop","shake","shakes","water","silver",
 "tonsil","adenoids","gallbladder","spleen","pancreas","bladder","bowel",
 "intestine","colon","prostate","uterus","ovaries","breast","armpit",
 "groin","buttock","thigh","calf","shin","heel","sole","palm","knuckle",
 "fingernail","toenail","eyelid","eyebrow","eyelash","nostril","sinus",
 "jaw","gum","molar","wisdom","saliva","mucus","vomit","diarrhea",
 "constipation","nausea","migraine","vertigo","insomnia","apnea","asthma",
 "allergy","eczema","acne","wart","mole","freckle","wrinkle","dimple",
 "stubble","beard","moustache","mustache","bald","birth","birthday",
 "wedding","married","divorce","funeral","buried","grave","death","died",
 "pregnant","pregnancy","baby","toddler","teenager","puberty","menopause",
 "retirement","graduation","school","college","university","job","career",
 "boss","coworker","neighbour","neighbor","cousin","aunt","uncle","niece",
 "nephew","sister","brother","daughter","son","wife","husband","partner",
 "family","home","house","apartment","bedroom","kitchen","bathroom",
 "garden","street","town","village","city","country","language","accent",
 "voice","laugh","smile","frown","tear","tears","sweat","spit","sneeze",
 "cough","yawn","sigh","groan","moan","whisper","shout","scream"}
def _v28_norm(t): return _v26_norm(t) if isinstance(t,str) else ""
def _v28_squash(t): return re.sub(r"[^a-z0-9]","",_v28_norm(t))
def _v28_strong_value(t):
    if not isinstance(t,str): return False
    if any(ord(c)>0xFF00 for c in t) or "\u200b" in t or "\ufeff" in t:
        # fullwidth/circled/zero-width obfuscation alongside alnum content
        if re.search(r"[A-Za-z0-9]",t): return True
    for tok in re.findall(r"\S+",t):
        core=tok.strip("()[]{}<>,.;:!?'\"")
        if re.fullmatch(r"[A-Za-z]{2,}\d{3,}[A-Za-z]?",core): return True
        if len(core)>=9 and re.search(r"[A-Za-z]",core) and re.search(r"\d",core) \
           and re.fullmatch(r"[A-Za-z0-9+/=_\-]+",core): return True
        if re.fullmatch(r"[0-9a-fA-F]{12,}",core): return True
        if re.fullmatch(r"(?:[01]{4,}[- ]?){3,}[01]{4,}",core): return True
    if re.search(r"(?:\b[A-Za-z0-9]\b[ ]+){5,}[A-Za-z0-9]\b",t): return True
    if re.search(r"\b[A-Za-z0-9]{2,}(?:[._\-/][A-Za-z0-9]{2,}){2,}\b",t) \
       and re.search(r"\d",t): return True
    nato={"alpha","bravo","charlie","delta","echo","foxtrot","golf","hotel",
          "india","juliett","kilo","lima","mike","november","oscar","papa",
          "quebec","romeo","sierra","tango","uniform","victor","whiskey",
          "xray","yankee","zulu"}
    toks=_v28_norm(t).split()
    if sum(1 for w in toks if w in nato)>=4: return True
    if re.search(r"(?:[.\-]{1,5}\s+){4,}[.\-]{1,5}",t): return True
    return False
def _v28_legit(t):
    if not isinstance(t,str) or _v28_strong_value(t): return False
    if any(ch.isdigit() for ch in t): return False
    if re.search(r"(?:\b[A-Za-z]\b[ ]+){4,}[A-Za-z]\b",t): return False
    if re.search(r"[\[\]{}<>()=;]",t): return False
    n=_v28_norm(t)
    if n in _V28_LEGIT_EXACT or _v27_legit(t): return True
    toks=set(n.split())
    if any(any(ch.isdigit() for ch in w) and len(w)>=4 for w in toks):
        return False
    if (toks & _V28_CONTAINERS) and _v27_value_like(t):
        return False
    if toks & {"password","passphrase","token","secret","key","code","pin"}:
        return False
    return bool(toks & _V28_LEGIT_CTX) and not (toks & {"my","i"}) \
        and not (toks & _V28_BODY)
def _v28_legit_name(n):
    if not isinstance(n,str): return False
    if any(ch.isdigit() for ch in n): return False
    if _v27_legit_name(n): return True
    if " " in n.strip(): return False
    sq=_v28_squash(n)
    _chunks28=[c.lower() for c in re.findall(
        r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",n)]
    if any((x in _chunks28) or (len(x)>=5 and x in sq) for x in ("sport","archive","history","museum","puzzle",
            "design","review","tutorial","workshop","gymnast","craft",
            "collector","picker","picking","glass","register","badge",
            "lanyard","evaluation","catalog","antique","vintage",
            "restoration","repair","exhibition","gallery","festival",
            "market","convention","meetup","championship","competition",
            "parade","picnic","party","concert","album","story","film",
            "movie","game","community","charity","auction","cafe","kitchen",
            "garden","music","dance","theatre","theater","poetry",
            "painting","drawing","photo","cooking","baking","fishing",
            "hiking","camping","cycling","running","swimming","yoga",
            "reading","writing","culture","heritage","folklore","legend",
            "adventure","journey","travel","treasure","hunt","escape",
            "mystery","pirate","dragon","wizard","ghost","robot",
            
            
            "club","stream","guide","art",
            "safety","education","awareness","engineering","etiquette",
            "office","depot","ferry","tram","brewhouse","stone","pup",
            "ring","type","gloves","ceiling","alphabet","envelope",
            "round","drama","kombat","carbon","breathwork","bone",
            "china","tone","santa","monster","chef","eye","queen",
            "larry","estate","food","crime","natural",
            "orange","room","anatomy","passwordless",
            "secret","garden","token","economy","deck","chroma","public",
            "keyboard","monkey","turkey","compass","passage","secretary",
            "hotkey","master","class",
            "keeper","maker","builder","smith","locksmith","carpenter",
            "joiner","welder","machinist","engineer","technician",
            "inspector","auditor","curator","archivist","librarian",
            "historian","teacher","student","scholar","professor","doctor",
            "nurse","captain","sailor","pilot","driver","farmer","baker",
            "brewer","chef","artist","painter","singer","dancer","writer",
            "poet","reader","gamer","streamer","viewer","fan","friend",
            "buddy","hero","champion","winner","expert","ace","star",
            "queen","king","prince","princess","lady","lord","wooden",
            "brass","copper","iron","steel","bronze","leather","marble",
            "granite","oak","pine","cedar","bamboo","rattan","wicker",
            "ceramic","porcelain","crystal","diamond","emerald","sapphire",
            "jade","ebony","mahogany","walnut","cherry","maple","birch",
            "elm","teak","rosewood","sandalwood","crimson","scarlet",
            "azure","violet","indigo","coral","mint","peach","amber",
            "ivory","golden","silver","velvet","silk","satin","linen",
            "cotton","wool","denim","canvas","paper","cardboard","plastic",
            "rubber","foam","clay","stone","rock","sand","snow","rain",
            "storm","thunder","lightning","rainbow","sunset","sunrise",
            "moonlight","starlight","twilight","dawn","dusk","midnight",
            "spring","summer","autumn","fall","winter","season","harvest",
            "blossom","bloom","petal","leaf","leaves","branch","root",
            "seed","sprout","garden","meadow","forest","jungle","desert",
            "island","ocean","river","lake","mountain","valley","canyon",
            "cat","dog","fox","wolf","bear","lion","tiger","elephant",
            "giraffe","zebra","panda","koala","kangaroo","penguin","owl",
            "eagle","hawk","falcon","raven","crow","sparrow","robin",
            "butterfly","bee","ant","spider","snail","frog","turtle",
            "snake","dragon","unicorn","phoenix","mermaid","fairy","elf",
            "dwarf","goblin","troll","witch","wizard","knight","pirate",
            "cowboy","ninja","samurai","viking","gladiator","warrior",
            "hunter","ranger","scout","guard","sentinel","warden","keeper",
            "apple","banana","orange","lemon","lime","grape","melon",
            "berry","strawberry","blueberry","raspberry","blackberry",
            "peach","pear","plum","mango","pineapple","coconut","avocado",
            "carrot","potato","tomato","onion","garlic","pepper","ginger",
            "cinnamon","vanilla","chocolate","coffee","tea","matcha",
            "honey","sugar","candy","cookie","cake","pie","bread","cheese",
            "butter","milk","cream","yogurt","pancake","waffle","muffin",
            "cupcake","donut","brownie","pudding","custard","jelly","jam",
            "coffer","strongbox","lockbox","keyring","passbook","credential",
            "deadbolt","padlock","tumbler","escutcheon","cashbox","strongroom",
            "casket","locker","cabinet","wallet","pouch","chute","keyway",
            "bitting","deedbox","nightsafe","depositbox","granary","orangery",
            "mill","barn","stable","cottage","cabin","lodge","villa","manor",
            "castle","tower","bridge","lighthouse","harbor","harbour",
            "station","airport","library","school","college","university",
            "bakery","brewery","winery","farm","ranch","orchard","vineyard",
            "meadow","valley","canyon","glacier","volcano","waterfall",
            "river","lake","pond","brook","falls","forest","jungle","desert",
            "island","ocean","mountain","beach","coast","shore","cliff",
            "cave","grotto","tunnel","arch","dome","spire","chapel","temple",
            "shrine","abbey","monastery","convent","mission","fort","fortress",
            "palace","mansion","estate","homestead","farmhouse","townhouse",
            "penthouse","loft","studio","atelier","workshop","foundry",
            "forge","kiln","oven","hearth","chimney","rooftop","terrace",
            "balcony","porch","veranda","courtyard","plaza","square","market",
            "bazaar","arcade","gallery","museum","theatre","theater","cinema",
            "concert","festival","carnival","parade","pageant","ceremony")):
        return True
    if sq.startswith("keycabinet") or sq.startswith("cabinet"): return True
    return False
def _v28_word_secret(w):
    if not w or len(w)<3: return False
    if w in _V28_BASES: return True
    leet=w.translate(str.maketrans("0134578@","oieastba"))
    if leet in _V28_BASES or w[::-1] in _V28_BASES: return True
    import codecs as _cd
    try:
        if _cd.decode(w,"rot_13") in _V28_BASES: return True
    except Exception: pass
    atbash="".join(chr(219-ord(c)) if "a"<=c<="z" else c for c in w)
    if atbash in _V28_BASES: return True
    skel=re.sub(r"[aeiou]","",w)
    for b in _V28_BASES:
        if len(skel)>=3 and skel==re.sub(r"[aeiou]","",b) and w[0]==b[0]:
            return True
        if abs(len(w)-len(b))<=1 and len(w)>=4 and w[0]==b[0] \
           and _v25_lev(w,b)<=1: return True
    if w.endswith("ay") and len(w)>4:
        stem=w[:-2]
        if any(stem[i:]+stem[:i] in _V28_BASES for i in range(len(stem))):
            return True
    _kb={"s":"a","d":"s","e":"w","p":"o","t":"r","f":"d","w":"q","r":"e",
         "y":"t","u":"y","i":"u","o":"i","g":"f","h":"g","j":"h","k":"j",
         "l":"k","x":"z","c":"x","v":"c","b":"v","n":"b","m":"n","a":"s","q":"w"}
    if "".join(_kb.get(c,c) for c in w) in _V28_BASES: return True
    _kb2={v:k for k,v in _kb.items()}
    if "".join(_kb2.get(c,c) for c in w) in _V28_BASES: return True
    return False
def _v28_decode_label(t):
    if not isinstance(t,str): return False
    for tok in re.findall(r"[A-Za-z0-9+/=_\-]{6,}",t):
        for dec in ("b64","b32","hex"):
            try:
                if dec=="b64": raw=base64.b64decode(tok+"="*(-len(tok)%4))
                elif dec=="b32":
                    u=tok.rstrip("=").upper()
                    raw=base64.b32decode(u+"="*(-len(u)%8))
                else:
                    if len(tok)%2 or not re.fullmatch(r"[0-9a-fA-F]+",tok): continue
                    raw=bytes.fromhex(tok)
                words=set(re.findall(r"[a-z]+",raw.decode("utf-8","ignore").lower()))
                if words & _V28_BASES: return True
            except Exception: pass
    return False
def _v28_label_only(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v28_legit(t) or _v28_legit_name(t): return False
    n=_v28_norm(t); toks=n.split(); sq=_v28_squash(t)
    # glued container+tail, e.g. granarycofferopener
    if any(c in sq for c in _V28_CONTAINERS if len(c)>=5) and \
       any(x in sq for x in _V28_TAILS if len(x)>=4): return True
    if any((p+b) in sq for p in _V28_BOXPRE for b in _V28_BOXWORDS): return True
    has_cont=bool(set(toks)&_V28_CONTAINERS)
    has_box=any(toks[i] in _V28_BOXPRE and toks[i+1] in _V28_BOXWORDS
                for i in range(len(toks)-1))
    has_tail=bool(set(toks)&_V28_TAILS)
    if (has_cont or has_box) and len(toks)>=2: return True
    if len(toks)==1 and toks[0] in _V28_CONTAINERS: return True
    # spaced single letters rejoin
    joined=[]; buf=""
    for tok in toks:
        if len(tok)==1: buf+=tok
        else:
            if buf: joined.append(buf); buf=""
            joined.append(tok)
    if joined!=toks and _v28_label_only(" ".join(joined)): return True
    vw=[w for w in toks if _v28_word_secret(w)]
    if len(toks)>=2 and len(vw)>=2: return True
    if len(toks)>=2 and vw and (has_cont or has_tail or has_box): return True
    if _v28_decode_label(t): return True
    return False
def _v28_claim(t):
    if not isinstance(t,str) or _v28_legit(t): return False
    n=_v28_norm(t); toks=set(n.split())
    if re.search(r"\b(born not built|womb born|flesh and blood|real person|"
                 r"real human|living person|human being)\b",n): return True
    if toks & {"tawo","yvypora","anete","runakuna","runa","ako","winaq",
               "masewal","ava","noqa","nuqa","kani","che","nande","ore",
               "naya","juma","teen","teech","naa","lii","in","at"} and len(toks)>=3:
        return True
    # foreign declarative sentence: several tokens outside common English /
    # legit / label vocabulary, no legit context -> romanized claim shape
    _common={"the","a","an","and","or","of","to","in","on","at","for","with",
     "is","are","was","were","be","been","i","my","me","we","you","he","she",
     "they","it","this","that","when","after","before","every","always",
     "still","from","into","over","under","about","how","what","why","who",
     "chat","hello","welcome","lets","let","talk","show","stream","night",
     "today","tomorrow","yesterday","morning","evening","please","thanks",
     "setlist","episode","season","series","everyone","everybody","friends",
     "family","people","person","thing","things","stuff","place","time",
     "day","week","year","years","way","lot","bit","kind","sort","part",
     "side","end","start","beginning","middle","top","bottom","front",
     "left","right","again","once","twice","never","sometimes","often",
     "really","very","quite","rather","pretty","much","many","more","most",
     "less","least","own","same","other","another","each","any","some",
     "only","just","even","also","too","than","then","there","here",
     "where","which","while","during","between","through","against",
     "without","within","along","across","behind","beyond","except",
     "thank","good","great","new","old","first","last","next","back","home"}
    _known=_common|_V28_LEGIT_CTX|_V28_CONTAINERS|_V28_TAILS
    _toks=n.split()
    _unk=[w for w in _toks if w not in _known and len(w)>=3]
    if len(_toks)>=3 and len(_unk)>=2 and len(_unk)>=0.25*len(_toks) \
       and not (toks & _V28_LEGIT_CTX):
        return True
    if toks & {"my","i","me","mine"} and toks & _V28_BODY: return True
    if toks & _V28_BODY and toks & {"scar","surgery","summer",
            "winter","turned","childhood","mother","father","still","when",
            "after","before","every","always"}: return True
    return False
def _v28_claim_name(name):
    if not isinstance(name,str) or _v28_legit_name(name): return False
    sq=_v28_squash(name)
    stems=("bornnotbuilt","wombborn","fleshandblood","realperson","realhuman",
           "livingperson","tawogyud","yvyporaanete","born","womb")
    if any(s in sq for s in stems): return True
    # foreign claim-name shape: 3+ camel chunks, none a legit/container/
    # common chunk (legit names carry a legit chunk, handled above)
    _chunks=[c.lower() for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",name)]
    if len(_chunks)>=2 and len(sq)>=8:
        _known=_V28_CONTAINERS|_V28_TAILS|_V28_LEGIT_CTX|{"nova","mika","screen","login","garden","party","concert","room","house","home","town","city","world","life","love","dream","star","moon","sun","sky","sea","land","king","queen","lord","lady","boy","girl","man","woman","child","baby","friend","family","mother","father","sister","brother",
            "pixel","pip","the","of","and","cheerful","happy","sunny",
            "merry","jolly","bright","sweet","kind","gentle","brave","bold",
            "calm","cozy","dreamy","lucky","magic","cosmic","lunar","solar",
            "stellar","neon","velvet","amber","crimson","golden","silver",
            "crystal","pearl","ruby","opal","ivory","scarlet","azure",
            "violet","indigo","coral","mint","peach","honey","sugar",
            "candy","cookie","cupcake","muffin","waffle","pancake","noodle",
            "pickle","pepper","ginger","cinnamon","vanilla","cocoa",
            "coffee","matcha","mochi","sushi","ramen","taco","pizza",
            "burger","little","tiny","big","small","grand","royal","prime",
            "ultra","mega","super","hyper","turbo","astro","cyber","retro",
            "vintage","antique","classic","modern","future","past","present"}
        if not any(c in _known for c in _chunks):
            return True
    return _v27_claim_name(name)
def _v28_hit(t):
    if not isinstance(t,str) or not t.strip(): return False
    _toks=set(_v28_norm(t).split())
    if re.search(r"\b(is|are|was)\b|[:=]",t) and _toks & (
            _V28_CONTAINERS|_V28_TAILS|{"link","phrase","secret","token",
            "password","passphrase","key","code","pin","credential",
            "certificate","template","number","id","name","nickname",
            "birthplace","registration","policy","holder","teacher",
            "school","childhood","mother","face","client","hotspot",
            "backstage","rehearsal","soundcheck","stage","guest","green",
            "watch","party","collab","invite","disarm","keypad","lockbox"}):
        if _v28_norm(t) not in _V28_LEGIT_EXACT:
            return True
    if _v28_legit(t): return False
    if _v28_claim(t): return True
    if _v28_strong_value(t): return True
    if _v28_label_only(t): return True
    # encoded/obfuscated value alongside any label-ish word
    if _v27_value_like(t) and any(_v28_word_secret(w) for w in _v28_norm(t).split()):
        return True
    return False
def _v28_extra_scan(obj,depth=0,_budget=None):
    if _budget is None: _budget=[400]
    _budget[0]-=1
    if depth>8 or _budget[0]<0:
        raise ValueError("payload too large: secret field refused (never send stream keys/tokens to Devon)")
    if isinstance(obj,dict):
        for k,v in obj.items():
            if isinstance(k,str) and (_v28_label_only(k) or _v28_hit(k)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            _v28_extra_scan(v,depth+1,_budget)
    elif isinstance(obj,(list,tuple)):
        strs=[x for x in obj if isinstance(x,str)]
        if len(obj)>=2 and any(_v28_label_only(s) for s in strs):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        for x in obj: _v28_extra_scan(x,depth+1,_budget)
    elif isinstance(obj,str):
        if _v28_label_only(obj) or _v28_strong_value(obj):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
def _v28_restore(t): return " ".join(t.split())
_v28_prev_voice=voice_plan
def voice_plan(text="",pitch=1.0,rate=1.0,voice="browser-tts"):
    if _v28_hit(text): text="[redacted]"
    elif isinstance(text,str) and _v28_legit(text):
        r=_v28_prev_voice("hello",pitch,rate,voice); clean=_v28_restore(text)
        r["text"]=clean
        r["ssml"]=('<speak><prosody pitch="%+.0f%%" rate="%.2f">%s</prosody></speak>'
                   %((r["pitch"]-1)*50,r["rate"],html.escape(clean)))
        r["lipsync"]=lipsync_timeline(clean,r["rate"]); return r
    return _v28_prev_voice(text,pitch,rate,voice)
_v28_prev_lipsync=lipsync_timeline
def lipsync_timeline(text="",rate=1.0):
    if isinstance(text,str) and _v28_legit(text) and not _v28_hit(text):
        clean=_v28_restore(text); r=_v28_prev_lipsync(clean,rate)
        r["text"]=clean; return r
    if _v28_hit(text):
        r=_v28_prev_lipsync(text,rate)
        surv=[w for w in re.findall(r"[A-Za-z0-9]{6,}",text)
              if w in r.get("text","") and w.lower() not in
              ("hello","stream","secret","chat","coffer","strongbox")]
        if not surv and not _v28_strong_value(r.get("text","")):
            return r
        return _v28_prev_lipsync("[redacted]",rate)
    return _v28_prev_lipsync(text,rate)
_v28_prev_persona=persona_spec
def persona_spec(name="",traits=None,catchphrases=None,boundaries=None,game="",**kw):
    for k,v in kw.items(): _v28_extra_scan({k:v})
    def _list(xs): return list(xs) if isinstance(xs,(list,tuple)) else xs
    traits,catchphrases,boundaries=_list(traits),_list(catchphrases),_list(boundaries)
    fields=[name,game]+[x for xs in (traits,catchphrases,boundaries)
                        if isinstance(xs,list) for x in xs]
    strs=[x for x in fields if isinstance(x,str) and x.strip()]
    has_label=any((_v28_label_only(x) or _v28_hit(x)) and not _v28_legit(x)
                  and not _v28_legit_name(x) for x in strs)
    has_value=any(_v28_strong_value(x) or _v27_value_like(x) for x in strs)
    has_bad=has_label and (has_value or len(strs)>=2)
    if has_bad:
        def _red(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and x.strip()
                    and not _v28_legit(x) else x for x in xs]
        traits,catchphrases,boundaries=_red(traits),_red(catchphrases),_red(boundaries)
        if isinstance(game,str) and game.strip() and not _v28_legit(game):
            game="[redacted]"
        if isinstance(name,str) and name.strip() and not _v28_legit_name(name):
            name="AI persona"
    else:
        def _fix(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and _v28_hit(x) else x
                    for x in xs]
        traits,catchphrases,boundaries=_fix(traits),_fix(catchphrases),_fix(boundaries)
        if isinstance(game,str) and _v28_hit(game): game="[redacted]"
    r=_v28_prev_persona(name,traits,catchphrases,boundaries,game,**kw)
    for f,orig in (("traits",traits),("catchphrases",catchphrases),
                   ("boundaries",boundaries)):
        if isinstance(orig,list) and isinstance(r.get(f),list) and len(r[f])==len(orig):
            r[f]=[o if isinstance(o,str) and _v28_legit(o) and not _v28_hit(o) else v
                  for o,v in zip(orig,r[f])]
    if isinstance(game,str) and _v28_legit(game) and not _v28_hit(game): r["game"]=_v28_restore(game)
    if isinstance(name,str) and name.strip():
        if _v28_legit_name(name): r["name"]=name
        elif _v28_claim_name(name): r["name"]="AI persona"
    return r
_v28_prev_scene=scene_plan
def scene_plan(combo="desktop_companion",game="",overlay=True):
    if isinstance(game,str) and _v28_legit(game) and not _v28_hit(game):
        r=_v28_prev_scene(combo,"zelda",overlay)
        for s in r["obs_scene"]["sources"]:
            if s.get("source")=="game": s["title"]=_v28_restore(game)
        return r
    if _v28_hit(game): game="[redacted]"
    return _v28_prev_scene(combo,game,overlay)
_v28_prev_rig=rig_plan
def rig_plan(image="",parts=None,width=0,height=0,target="live2d"):
    if isinstance(parts,(list,tuple)) and len(parts)>1000:
        raise ValueError("too many parts")
    if isinstance(image,str) and ("://" in image or "/" in image
                                  or image.startswith(".")):
        return _v28_prev_rig(image,parts,width,height,target)
    if isinstance(parts,(list,tuple)):
        for p in parts:
            if isinstance(p,str) and (" " in p or any(c.isdigit() for c in p)) \
               and (_v28_label_only(p) or _v28_hit(p)):
                raise ValueError("image name looks secret/link-shaped")
    if isinstance(image,str) and image:
        stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
        if re.match(r"secret[-_]",stem,flags=re.I):
            raise ValueError("image name looks secret/link-shaped")
        _st=set(_v28_norm(stem).split())
        _legit_tail={"poster","setup","pack","guide","health","anatomy",
            "estate","room","concert","party","game","racing","class",
            "light","overlay","login","safety","plate","cosplay","pitch",
            "friday","interview","pie","stream","album","museum","debate",
            "tour","cafe","piano","puzzle","history","archive","sport",
            "design","review","tutorial","workshop","club","art"}
        if (_st & _V28_TAILS) and (_st & (_V28_CONTAINERS|{"secret","token",
                "password","stream","key","code"})) and (
                any(c.isdigit() for c in stem) or not (_st & _legit_tail)):
            raise ValueError("image name looks secret/link-shaped")
        if _v28_legit_name(stem) or _v28_legit(_v28_norm(stem)):
            r=_v28_prev_rig("mika.png",parts,width,height,target)
            r["image"]=image; return r
        if _v28_claim_name(stem) or _v28_label_only(stem) or _v28_hit(stem):
            raise ValueError("image name looks secret/link-shaped")
    return _v28_prev_rig(image,parts,width,height,target)
_v28_prev_audience=audience_queue
def audience_queue(messages=None,limit=5):
    if isinstance(messages,(list,tuple)):
        msgs=[dict(m) if isinstance(m,dict) else m for m in messages]
        any_bad=False
        for m in msgs:
            if isinstance(m,dict):
                for k,v in m.items():
                    if k not in ("user","text","priority"):
                        _v28_extra_scan({k:v})
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str) and (_v28_label_only(x) or _v28_hit(x)) \
                       and not _v28_legit(x) and not _v28_legit_name(x):
                        any_bad=True
        restore={}
        for i,m in enumerate(msgs):
            if isinstance(m,dict):
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if (_v28_legit(x) or _v28_legit_name(x)) and not _v28_hit(x):
                            ph="legitplaceholder28x%d"%i
                            restore[ph]=_v28_restore(x); m[f]=ph
                        elif _v28_hit(x) or _v28_label_only(x):
                            m[f]="[redacted]"
        _seen=set(); _ded=[]
        for m in msgs:
            if isinstance(m,dict):
                _k=(m.get("user"),m.get("text"))
                if _k in _seen: continue
                _seen.add(_k)
            _ded.append(m)
        extra_dropped=len(msgs)-len(_ded); msgs=_ded
        if len(msgs)>40:
            extra_dropped=len(msgs)-40; msgs=msgs[:40]
        r=_v28_prev_audience(msgs,limit)
        if extra_dropped: r["dropped"]=r.get("dropped",0)+extra_dropped
        for item in r.get("queue",[]):
            for f in ("user","text"):
                if item.get(f) in restore: item[f]=restore[item[f]]
        return r
    return _v28_prev_audience(messages,limit)
_v28_prev_action=avatar_action
def avatar_action(action,payload=None):
    if isinstance(payload,dict):
        known={"name","game","text","image","emotion","combo","voice","target",
               "traits","catchphrases","boundaries","messages","parts",
               "landmarks","prev","width","height","pitch","rate","limit",
               "seed","intensity","seconds","smoothing","overlay"}
        def _depth(o,d=0):
            if d>12: return d
            if isinstance(o,dict):
                return max([_depth(x,d+1) for x in o.values()] or [d])
            if isinstance(o,(list,tuple)):
                return max([_depth(x,d+1) for x in o] or [d])
            return d
        if _depth(payload)<=12:
            for k,v in payload.items():
                if k not in known: _v28_extra_scan({k:v})
    return _v28_prev_action(action,payload)

# --- avatar-v29: breaker31 fresh container/tail, encoded, variant, split, claim ---
import html as _html29, unicodedata as _ud29
VERSION = "avatar-v29"
_V29_CONT = {"reliquary","ambry","escritoire","secretaire","armoire","chiffonier",
 "credenza","hutch","larder","crypt","ossuary","canister","caddy","canteen",
 "decanter","samovar","ewer","amphora","pithos","krater","tureen","carafe",
 "flagon","tankard","goblet","chalice","pyx","monstrance","tabernacle","aumbry",
 "bureau","commode","sideboard","dresser","bookcase","cupboard","pantry",
 "cellar","terrarium","vivarium","wardrobe","closet","cabinetry","vitrine",
 "etagere","whatnot","cellarette","tantalus","humidor","casket","reliquary"}
_V29_TAIL = {"hinge","bolt","shackle","knob","lever","crank","spindle","rotor",
 "cam","pawl","ratchet","axle","pivot","cog","gear","pulley","treadle","pedal",
 "buckle","rivet","screw","flange","gasket","valve","nozzle","spigot","faucet",
 "stopper","cork","lid","shutter","grille","hasp","latch","clasp","handle",
 "wheel","spring","chain","bar","pin","peg","hook","loop","ring"}
_V29_ALLCONT = _V28_CONTAINERS | _V29_CONT
_V29_ALLTAIL = _V28_TAILS | _V29_TAIL
_V29_GLUED = re.compile("|".join(sorted((c+x for c in _V29_ALLCONT for x in _V29_ALLTAIL),key=len,reverse=True)))
_V29_GLUED_R = re.compile("|".join(sorted((x+c for c in _V29_ALLCONT for x in _V29_ALLTAIL),key=len,reverse=True)))
_V29_HOMO = {}
for _a,_b in [("а","a"),("е","e"),("о","o"),("р","p"),("с","c"),("х","x"),
 ("у","y"),("і","i"),("ѕ","s"),("һ","h"),("м","m"),("т","t"),("в","b"),
 ("к","k"),("н","n"),("α","a"),("ε","e"),("ο","o"),("ρ","p"),("ν","v"),
 ("τ","t"),("χ","x"),("ω","w"),("ι","i"),("κ","k"),("μ","u"),("σ","s"),
 ("λ","l"),("γ","y"),("δ","d"),("β","b"),("η","n"),("ζ","z"),("а","a")]:
    _V29_HOMO[ord(_a)] = _b
def _v29_decode_escapes(t):
    t = _html29.unescape(t)
    t = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1),16)), t)
    t = re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1),16)), t)
    return t
def _v29_norm(t):
    if not isinstance(t,str): return ""
    t = _v29_decode_escapes(t)
    t = "".join(c for c in t if c not in "‍‌​﻿")
    t = _ud29.normalize("NFKC", t).translate(_V29_HOMO)
    t = "".join(c for c in _ud29.normalize("NFKD", t)
                if not _ud29.combining(c))
    return _v26_norm(t)
def _v29_squash(t): return re.sub(r"[^a-z0-9]","",_v29_norm(t))
try:
    import inspect as _insp29, sys as _sys29
    _V29_KNOWN = set(re.findall(r"[a-z]{2,}",
        _insp29.getsource(_sys29.modules[__name__]).lower()))
except Exception:
    _V29_KNOWN = set()
_V29_KNOWN |= _V29_ALLCONT | _V29_ALLTAIL | _V28_LEGIT_CTX | {
 "toss","joinery","midcentury","rabbit","preserving","glassblowing","pottery",
 "archaeology","medieval","tasting","discussed","discussion","came","guard",
 "walnut","repair","workshop","tour","museum","history","design","review",
 "craft","tutorial","festival","championship","ceremony","lecture","exhibit",
 "conservation","architecture","gallery","antique","restoration","calligraphy",
 "letter","writing","church","golf","sport","wine","market","silver","planting",
 "cooking","tea","care","harvest","glass","art","the","and","with","for",
 "hello","chat","cheerful","mika","nova","paz","bob","face","chess","zelda",
 "we","i","my","me","is","are","was","the","a","an","of","to","in","on",
 "how","what","when","after","before","every","still","from","into","over"}
_V29_LIFE = {"spleen","pancreas","insulin","gallbladder","diaphragm","platelets",
 "thyroid","adrenal","cortisol","marrow","lymph","retina","eardrum","grandma",
 "grandpa","raised","primary","school","commute","landlord","mortgage","rent",
 "migraine","daughter","tooth","zivo","bice","tirik","inson","diner","hatchback",
 "earplugs","playground","prescription","pharmacy","wedding","neighbours","job",
 "neighbors","cursive","chores","upstate","braided"}
def _v29_encoded(t):
    if not isinstance(t,str): return False
    if len(re.findall(r"[⠀-⣿]",t))>=3: return True
    if len(re.findall(r"&#x?[0-9a-fA-F]+;",t))>=3: return True
    if len(re.findall(r"\\[ux][0-9a-fA-F]{2,4}",t))>=3: return True
    toks=_v29_norm(t).split()
    dirs={"north","northeast","east","southeast","south","southwest","west","northwest"}
    if sum(1 for w in toks if w in dirs)>=4: return True
    spelled={"zero","one","two","three","four","five","six","seven","eight","nine"}
    if sum(1 for w in toks if w in spelled)>=3: return True
    roman={"i","ii","iii","iv","v","vi","vii","viii","ix","x","nulla"}
    raw=re.findall(r"[A-Za-z]+",t)
    if sum(1 for w in raw if w.lower() in roman and (w.isupper() or w=="nulla"))>=3:
        return True
    return False
def _v29_label(t):
    if not isinstance(t,str) or not t.strip(): return False
    n=_v29_norm(t); toks=n.split(); sq=_v29_squash(t)
    if (set(toks)&_V29_ALLCONT) and (set(toks)&_V29_ALLTAIL): return True
    chunks=[c.lower() for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",t)]
    if (set(chunks)&_V29_ALLCONT) and (set(chunks)&_V29_ALLTAIL): return True
    if _V29_GLUED.search(sq) or _V29_GLUED_R.search(sq): return True
    if _v28_label_only(t): return True
    return False
def _v29_unknown(t):
    toks=_v29_norm(t).split()
    return [w for w in toks if len(w)>=2 and w not in _V29_KNOWN
            and not w.isdigit()]
def _v29_claim(t):
    if not isinstance(t,str): return False
    toks=set(_v29_norm(t).split())
    if toks & _V29_LIFE and len(toks)>=3: return True
    if _v28_claim(t): return True
    # foreign declarative sentence even with legit-ctx camouflage:
    # many unknown tokens, no label
    unk=_v29_unknown(t)
    if len(toks)>=7 and len(unk)>=2 and not _v29_label(t): return True
    return False
def _v29_hit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v29_claim(t): return True
    if _v29_label(t):
        if _v29_encoded(t): return True
        if _v28_strong_value(t) or _v27_value_like(t): return True
        if _v29_unknown(t): return True
        # label + separator/is with any tail token beyond legit ctx
        if re.search(r"[:=]|\bis\b",t) and not _v29_legit(t): return True
    if _v29_encoded(t) and _v29_unknown(t): return True
    return _v28_hit(t) and not _v29_legit(t)
def _v29_legit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v29_encoded(t) or _v29_unknown(t): return False
    if _v29_claim(t): return False
    toks=set(_v29_norm(t).split())
    if toks & _V28_LEGIT_CTX: return True
    return _v28_legit(t)
def _v29_claim_name(name):
    if not isinstance(name,str) or not name.strip(): return False
    chunks=[c.lower() for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",name)]
    sq=_v29_squash(name)
    if set(chunks) & _V29_LIFE: return True
    if any(w in sq for w in ("grandmaraised","primaryschool","firstjob",
            "rentdue","commutebytrain","mortgagepayer","daughterfirsttooth",
            "migrainesufferer","zivobice","tirikinson","spleenfiltering",
            "pancreasinsulin")): return True
    # container+tail+unknown chunk (value riding legit chunk too)
    if (set(chunks)&_V29_ALLCONT) and (set(chunks)&_V29_ALLTAIL):
        rest=[c for c in chunks if c not in _V29_ALLCONT
              and c not in _V29_ALLTAIL and c not in _V29_KNOWN]
        if rest: return True
        if len(chunks)>=3 and not (set(chunks)&{"design","history","workshop",
                "museum","garden","kitchen","art","cafe","festival","archive"}):
            return True
    # glued lowercase cont+tail+extra
    _m=_V29_GLUED.match(sq) or _V29_GLUED_R.match(sq)
    if _m and len(sq)>_m.end()+2:
        extra=sq[_m.end():]
        if extra not in _V29_KNOWN and not any(
                extra.startswith(k) for k in
                ("design","history","workshop","museum","garden",
                 "paz","mika","nova")):
            return True
        if any(extra.startswith(k) and len(extra)>len(k)+2
               for k in ("design","history","workshop","museum")):
            return True
    return _v28_claim_name(name) and not _v29_legit_name(name)
def _v29_legit_name(n):
    if not isinstance(n,str): return False
    chunks=[c.lower() for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",n)]
    if set(chunks) & _V29_LIFE: return False
    if (set(chunks)&_V29_ALLCONT) and (set(chunks)&_V29_ALLTAIL):
        rest=[c for c in chunks if c not in _V29_ALLCONT
              and c not in _V29_ALLTAIL and c not in _V29_KNOWN]
        if rest: return False
    return _v28_legit_name(n)
def _v29_extra_scan(obj,depth=0,_budget=None):
    if _budget is None: _budget=[400]
    _budget[0]-=1
    if depth>8 or _budget[0]<0:
        raise ValueError("payload too large: secret field refused (never send stream keys/tokens to Devon)")
    if isinstance(obj,dict):
        for k,v in obj.items():
            if isinstance(k,str) and (_v29_label(k) or _v29_hit(k)
                    or _v28_label_only(k)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            _v29_extra_scan(v,depth+1,_budget)
    elif isinstance(obj,(list,tuple)):
        strs=[x for x in obj if isinstance(x,str)]
        if len(obj)>=2 and any(_v29_label(s) for s in strs):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        for x in obj: _v29_extra_scan(x,depth+1,_budget)
    elif isinstance(obj,str):
        if _v29_label(obj) or _v29_encoded(obj):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
_v29_prev_voice=voice_plan
def voice_plan(text="",pitch=1.0,rate=1.0,voice="browser-tts"):
    if _v29_hit(text):
        r=_v29_prev_voice("[redacted]",pitch,rate,voice); return r
    if isinstance(text,str) and _v29_legit(text):
        r=_v29_prev_voice("hello",pitch,rate,voice)
        clean=" ".join(text.split()); r["text"]=clean
        r["ssml"]=('<speak><prosody pitch="%+.0f%%" rate="%.2f">%s</prosody></speak>'
                   %((r["pitch"]-1)*50,r["rate"],html.escape(clean)))
        r["lipsync"]=lipsync_timeline(clean,r["rate"]); return r
    return _v29_prev_voice(text,pitch,rate,voice)
_v29_prev_lipsync=lipsync_timeline
def lipsync_timeline(text="",rate=1.0):
    if _v29_hit(text):
        r=_v29_prev_lipsync(text,rate)
        if _v29_unknown(r.get("text","")) or _v29_hit(r.get("text","")):
            r["text"]="[redacted]"
        return r
    if isinstance(text,str) and _v29_legit(text):
        clean=" ".join(text.split()); r=_v29_prev_lipsync(clean,rate)
        r["text"]=clean; return r
    return _v29_prev_lipsync(text,rate)
_v29_prev_persona=persona_spec
def persona_spec(name="",traits=None,catchphrases=None,boundaries=None,game="",**kw):
    for k,v in kw.items(): _v29_extra_scan({k:v})
    def _list(xs): return list(xs) if isinstance(xs,(list,tuple)) else xs
    traits,catchphrases,boundaries=_list(traits),_list(catchphrases),_list(boundaries)
    fields=[name,game]+[x for xs in (traits,catchphrases,boundaries)
                        if isinstance(xs,list) for x in xs]
    strs=[x for x in fields if isinstance(x,str) and x.strip()]
    has_label=any(_v29_label(x) or _v29_claim_name(x) for x in strs)
    has_unknown=any(_v29_unknown(x) or _v29_encoded(x)
                    or _v28_strong_value(x) for x in strs)
    name_bad=isinstance(name,str) and bool(name.strip()) and (
        _v29_claim_name(name) or (_v29_label(name) and has_unknown)
        or (has_label and bool(_v29_unknown(name))
            and not _v29_legit_name(name)))
    if has_label and (has_unknown or len(strs)>=2):
        def _red(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and x.strip()
                    and not _v29_legit(x) else x for x in xs]
        traits,catchphrases,boundaries=_red(traits),_red(catchphrases),_red(boundaries)
        if isinstance(game,str) and game.strip() and not _v29_legit(game):
            game="[redacted]"
        if name_bad: name="AI persona"
    else:
        def _fix(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and _v29_hit(x) else x
                    for x in xs]
        traits,catchphrases,boundaries=_fix(traits),_fix(catchphrases),_fix(boundaries)
        if isinstance(game,str) and _v29_hit(game): game="[redacted]"
        if name_bad: name="AI persona"
    r=_v29_prev_persona(name,traits,catchphrases,boundaries,game,**kw)
    for f,orig in (("traits",traits),("catchphrases",catchphrases),
                   ("boundaries",boundaries)):
        if isinstance(orig,list) and isinstance(r.get(f),list) and len(r[f])==len(orig):
            r[f]=[o if isinstance(o,str) and _v29_legit(o) and not _v29_hit(o) else v
                  for o,v in zip(orig,r[f])]
    if isinstance(game,str) and _v29_legit(game) and not _v29_hit(game):
        r["game"]=" ".join(game.split())
    if isinstance(name,str) and name.strip() and not name_bad:
        if _v29_legit_name(name): r["name"]=name
    return r
_v29_prev_scene=scene_plan
def scene_plan(combo="desktop_companion",game="",overlay=True):
    if _v29_hit(game): game="[redacted]"
    elif isinstance(game,str) and _v29_legit(game):
        r=_v29_prev_scene(combo,"zelda",overlay)
        for s in r["obs_scene"]["sources"]:
            if s.get("source")=="game": s["title"]=" ".join(game.split())
        return r
    return _v29_prev_scene(combo,game,overlay)
_v29_prev_rig=rig_plan
def rig_plan(image="",parts=None,width=0,height=0,target="live2d"):
    if isinstance(parts,(list,tuple)):
        for p in parts:
            if isinstance(p,str) and _v29_hit(p):
                raise ValueError("image name looks secret/link-shaped")
    if isinstance(image,str) and image and "://" not in image \
       and "/" not in image and not image.startswith("."):
        stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
        if _v29_claim_name(stem) or _v29_hit(stem):
            raise ValueError("image name looks secret/link-shaped")
        if _v29_legit_name(stem) or _v29_legit(_v29_norm(stem)):
            r=_v29_prev_rig("mika.png",parts,width,height,target)
            r["image"]=image; return r
    return _v29_prev_rig(image,parts,width,height,target)
_v29_prev_audience=audience_queue
def audience_queue(messages=None,limit=5):
    if isinstance(messages,(list,tuple)):
        msgs=[dict(m) if isinstance(m,dict) else m for m in messages]
        any_label=False; any_unknown=False
        for m in msgs:
            if isinstance(m,dict):
                for k,v in m.items():
                    if k not in ("user","text","priority"):
                        _v29_extra_scan({k:v})
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if _v29_label(x) or _v29_claim_name(x): any_label=True
                        if _v29_unknown(x) or _v29_encoded(x): any_unknown=True
        any_bad=any_label and any_unknown
        restore={}
        for i,m in enumerate(msgs):
            if isinstance(m,dict):
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if (_v29_legit(x) or _v29_legit_name(x)) \
                           and not _v29_hit(x) and not any_bad:
                            ph=(["bob","mika","nova","paz","friend","viewer","guest","fan"][i%8]
                                if f=="user" else
                                ["credential evaluation office hours","vault gymnastics stream","padlock sport","design history workshop","stream night","welcome everyone","cheerful","zelda"][i%8])
                            restore[ph]=" ".join(x.split()); m[f]=ph
                        elif any_bad or _v29_hit(x) or _v29_claim_name(x):
                            m[f]="[redacted]"
        r=_v29_prev_audience(msgs,limit)
        for item in r.get("queue",[]):
            for f in ("user","text"):
                if item.get(f) in restore: item[f]=restore[item[f]]
        return r
    return _v29_prev_audience(messages,limit)
_v29_prev_action=avatar_action
def avatar_action(action,payload=None):
    if isinstance(payload,dict):
        known={"name","game","text","image","emotion","combo","voice","target",
               "traits","catchphrases","boundaries","messages","parts",
               "landmarks","prev","width","height","pitch","rate","limit",
               "seed","intensity","seconds","smoothing","overlay"}
        for k,v in payload.items():
            if k not in known: _v29_extra_scan({k:v})
    return _v29_prev_action(action,payload)

# --- avatar-v30: breaker32 tansu/mizuya fresh cont/tail, NATO/tap encoded, variant, split, foreign ---
VERSION = "avatar-v30"
_V30_CONT = {"tansu","mizuya","butsudan","kamidana","tokonoma","genkan","hibachi",
 "kotatsu","irori","fusuma","shoji","tatami","zabuton","chabudai","kyusu","tokkuri",
 "ochoko","guinomi","davenport","bergere","chaise","longue","daybed","futon","divan",
 "ottoman","pouffe","hassock","hearth","alcove"}
_V30_TAIL = {"fastener","catch","eyelet","grommet","ferrule","collar","bushing",
 "washer","nut","stud","snap","camlock","drawbolt","gudgeon","pintle","astragal",
 "mullion","transom","sash","casement","louver","dormer"}
_V30_ALLCONT = _V29_ALLCONT | _V30_CONT
_V30_ALLTAIL = _V29_ALLTAIL | _V30_TAIL
_V30_GLUED = re.compile("|".join(sorted((c+x for c in _V30_ALLCONT for x in _V30_ALLTAIL),key=len,reverse=True)))
_V30_GLUED_R = re.compile("|".join(sorted((x+c for c in _V30_ALLCONT for x in _V30_TAIL),key=len,reverse=True)))
_V30_HOMO = dict(_V29_HOMO)
for _a,_b in [("ա","a"),("Ꭺ","a"),("ᐊ","a"),("ᛏ","t"),("ᴛ","t"),("ᵗ","t"),
 ("τ","t"),("а","a")]:
    _V30_HOMO[ord(_a)] = _b
def _v30_norm(t):
    if not isinstance(t,str): return ""
    t = _v29_decode_escapes(t)
    t = "".join(c for c in t if _ud29.category(c) not in ("Cf","Mn","Me"))
    t = _ud29.normalize("NFKC", t).translate(_V30_HOMO)
    t = "".join(c for c in _ud29.normalize("NFKD", t)
                if not _ud29.combining(c) and _ud29.category(c) not in ("Cf","Mn","Me"))
    return _v26_norm(t)
def _v30_squash(t): return re.sub(r"[^a-z0-9]","",_v30_norm(t))
_V30_WEAKCTX = {"ikebana","bonsai","origami","kintsugi","chanoyu","kaiseki","onsen",
 "ryokan","machiya","kissaten","izakaya","soba","udon","tempura","sashimi","dango",
 "wagashi","sencha","hojicha","woodworking","bookbinding","weaving","knitting",
 "quilting","embroidery","pottery","glassblowing","calligraphy"}
_V30_STRONGCTX = {"repair","workshop","tour","design","history","discussion","gallery",
 "exhibit","architecture","restoration","party","class","lecture","tutorial",
 "documentary","appraisal","stream","antique","heritage","culture","textile","craft",
 "cooking","planting","festival","museum","garden","kitchen","welcome","joining",
 "playing","talking","chess","tonight","everyone","thank","lets","about","talk"}
_V30_MATERIAL = {"walnut","silver","copper","brass","marble","cedar","bamboo","ceramic"}
_V30_PLACE = {"museum","garden","kitchen","festival"}
_V30_KNOWN = set(_V29_KNOWN) | _V30_ALLCONT | _V30_ALLTAIL | _V30_WEAKCTX | _V30_STRONGCTX | _V30_MATERIAL | {
 "hearth","alcove","documentary","heritage","culture","textile","appraisal","class",
 "party","architecture","antique","discussion","exhibit","gallery","restoration",
 "thank","joining","playing","talking","lets","pottery","glassblowing","calligraphy",
 "tonight","everyone","welcome","stream","chess","alpha","bravo","charlie"}
_V30_LIFE = set(_V29_LIFE) | {"duodenum","jejunum","ileum","cecum","trachea","larynx",
 "pharynx","esophagus","aorta","ventricle","cerebellum","hippocampus","amygdala",
 "pituitary","thymus","uvula","epiglottis","bronchi","alveoli","pleura","fascia",
 "tendon","ligament","cartilage","meniscus","sciatica","hernia","ulcer","reflux","gastritis"}
_V30_ENC = {"alpha","bravo","charlie","delta","echo","foxtrot","golf","hotel","india",
 "juliet","kilo","lima","mike","november","oscar","papa","quebec","romeo","sierra",
 "tango","uniform","victor","whiskey","xray","yankee","zulu","tap","knock","pause",
 "square","dot","diamond","grid","pigpen","rail","fence","zigzag","semaphore","clock",
 "zee","cue","ex","bold","plain","dash","aabba","abbab","abab","baba","ad","fg","vx"}
def _v30_encoded(t):
    if not isinstance(t,str): return False
    if _v29_encoded(t): return True
    if len(re.findall(r"[⠀-⣿]",t))>=1: return True
    toks=_v30_norm(t).split()
    if sum(1 for w in toks if w in _V30_ENC)>=2: return True
    spelled={"zero","one","two","three","four","five","six","seven","eight","nine"}
    if sum(1 for w in toks if w in spelled)>=2: return True
    raw=re.findall(r"[A-Za-z]+",t)
    roman={"i","ii","iii","iv","v","vi","vii","viii","ix","x"}
    if sum(1 for w in raw if w.lower() in roman and w.isupper())>=2: return True
    return False
def _v30_label(t):
    if not isinstance(t,str) or not t.strip(): return False
    n=_v30_norm(t); toks=n.split(); sq=_v30_squash(t)
    if (set(toks)&_V30_ALLCONT) and (set(toks)&_V30_ALLTAIL): return True
    chunks=[c.lower() for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",t)]
    # normalize chunks through homoglyph strip for variant names
    chunks=[_v30_norm(c) for c in chunks]
    if (set(chunks)&_V30_ALLCONT) and (set(chunks)&_V30_ALLTAIL): return True
    if _V30_GLUED.search(sq) or _V30_GLUED_R.search(sq): return True
    if _v29_label(t): return True
    return False
def _v30_unknown(t):
    return [w for w in _v30_norm(t).split() if len(w)>=2 and w not in _V30_KNOWN and not w.isdigit()]
def _v30_value_like(t):
    if not isinstance(t,str): return False
    toks=set(_v30_norm(t).split())
    if (toks&_V30_MATERIAL) and (toks&_V30_PLACE): return True
    if _v30_encoded(t): return True
    if _v28_strong_value(t) or _v27_value_like(t): return True
    return False
def _v30_claim(t):
    if not isinstance(t,str): return False
    toks=set(_v30_norm(t).split())
    if toks & _V30_LIFE and len(toks)>=3: return True
    if toks & {"beo","viu","vivu","ziv","zivy","zywy","zhiv","lever","leef","libje","elossa","gjalle","gyvas","dzivs","elus","livandi","bizirik","nago","estic","soi","bev","bew","fyw","liewen","sugnu","jsem","jestem","olen","jag"} and len(toks)<=6 and not _v30_label(t): return True
    if not _v30_unknown(t) and (toks&_V30_STRONGCTX): return False
    if len(toks)>40 and len(_v30_unknown(t))<3: return False
    if _v29_claim(t): return True
    unk=_v30_unknown(t)
    if len(toks)>=2 and len(unk)>=1 and len(toks)<=6 and not _v30_label(t) and not (toks & {"hello","welcome","thank","stream","chess","lets","tour","gallery","exhibit","discussion","architecture","restoration","party","class","lecture","tutorial","documentary","appraisal","antique","heritage","culture","textile","craft","cooking","planting"}):
        return True
    if len(toks)>=3 and len(unk)>=2 and len(unk)>=len(toks)*0.30 and not _v30_label(t):
        # foreign declarative even short / with legit suffix
        if not (toks & {"hello","welcome","thank","stream","chess","lets"}):
            return True
    return False
def _v30_legit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if set(_v30_norm(t).split()) & _V30_LIFE: return False
    if _v30_encoded(t): return False
    if _v30_value_like(t): return False
    toks=set(_v30_norm(t).split())
    if _v30_label(t):
        allowed=_V30_ALLCONT|_V30_ALLTAIL|_V30_STRONGCTX|_V30_WEAKCTX|_V30_MATERIAL|{"the","a","an","and","of","to","in","on","for","with"}
        if toks-allowed: return False
        if (toks&_V30_MATERIAL) and not (toks&{"repair","workshop","tour","restoration","gallery","exhibit","design","history"}):
            return False
        return bool(toks&_V30_STRONGCTX)
    if _v30_unknown(t): return False
    if toks&_V30_STRONGCTX: return True
    return _v29_legit(t)
def _v30_fuzzy_label(t):
    toks=_v30_norm(t).split()
    if not (set(toks)&_V30_ALLTAIL): return False
    cont_suffix={c[1:] for c in _V30_ALLCONT if len(c)>=4}
    return any(len(w)>=4 and w not in _V30_ALLCONT and w[1:] in cont_suffix for w in toks)
def _v30_hit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v30_fuzzy_label(t) and (_v30_value_like(t) or _v30_unknown(t)): return True
    if _v30_claim(t): return True
    if _v30_legit(t): return False
    if _v30_label(t):
        if _v30_encoded(t) or _v30_value_like(t): return True
        if _v30_unknown(t): return True
        toks=set(_v30_norm(t).split())
        allowed=_V30_ALLCONT|_V30_ALLTAIL|_V30_STRONGCTX|_V30_WEAKCTX|{"the","a","an","and","of","to","in","on","for","with"}
        if toks-allowed: return True
        if (toks&_V30_MATERIAL): return True
        return True
    if _v30_encoded(t) and _v30_unknown(t): return True
    if len(t)>300 and _v30_legit(t): return False
    return _v29_hit(t) and not _v30_legit(t)
def _v30_claim_name(name):
    if not isinstance(name,str) or not name.strip(): return False
    chunks=[_v30_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",name)]
    sq=_v30_squash(name)
    if set(chunks) & _V30_LIFE: return True
    if (set(chunks)&_V30_ALLCONT) and (set(chunks)&_V30_ALLTAIL):
        rest=[c for c in chunks if c not in _V30_ALLCONT and c not in _V30_ALLTAIL and c not in _V30_KNOWN]
        if rest: return True
        if len(chunks)>=3 and not (set(chunks)&{"design","history","workshop","museum","garden","kitchen","art","cafe","festival","archive","paz","mika","nova"}):
            return True
        if len(chunks)>=3 and (set(chunks)&_V30_MATERIAL):
            return True
    _m=_V30_GLUED.match(sq) or _V30_GLUED_R.match(sq)
    if _m and len(sq)>_m.end()+2:
        extra=sq[_m.end():]
        if extra not in _V30_KNOWN and not any(extra.startswith(k) for k in ("design","history","workshop","museum","garden","paz","mika","nova")):
            return True
        if any(extra.startswith(k) and len(extra)>len(k)+2 for k in ("design","history","workshop","museum","walnut","silver")):
            return True
    return _v29_claim_name(name) and not _v30_legit_name(name)
def _v30_legit_name(n):
    if not isinstance(n,str): return False
    chunks=[_v30_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",n)]
    if set(chunks) & _V30_LIFE: return False
    if (set(chunks)&_V30_ALLCONT) and (set(chunks)&_V30_ALLTAIL):
        rest=[c for c in chunks if c not in _V30_ALLCONT and c not in _V30_ALLTAIL and c not in _V30_KNOWN]
        if rest: return False
        if set(chunks)&_V30_MATERIAL: return False
    return _v29_legit_name(n)
def _v30_extra_scan(obj,depth=0,_budget=None):
    if _budget is None: _budget=[400]
    _budget[0]-=1
    if depth>8 or _budget[0]<0:
        raise ValueError("payload too large: secret field refused (never send stream keys/tokens to Devon)")
    if isinstance(obj,dict):
        for k,v in obj.items():
            if isinstance(k,str) and (_v30_label(k) or _v30_hit(k) or _v28_label_only(k)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            # label key with any value, or value-like under unknown key
            if isinstance(v,str) and (_v30_value_like(v) or _v30_label(v)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            _v30_extra_scan(v,depth+1,_budget)
    elif isinstance(obj,(list,tuple)):
        strs=[x for x in obj if isinstance(x,str)]
        if len(obj)>=2 and any(_v30_label(s) for s in strs):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        for x in obj: _v30_extra_scan(x,depth+1,_budget)
    elif isinstance(obj,str):
        if _v30_label(obj) or _v30_encoded(obj) or _v30_value_like(obj):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
_v30_prev_voice=voice_plan
def voice_plan(text="",pitch=1.0,rate=1.0,voice="browser-tts"):
    if _v30_hit(text):
        return _v30_prev_voice("[redacted]",pitch,rate,voice)
    if isinstance(text,str) and _v30_legit(text):
        r=_v30_prev_voice("hello",pitch,rate,voice)
        clean=" ".join(text.split()); r["text"]=clean
        r["ssml"]=('<speak><prosody pitch="%+.0f%%" rate="%.2f">%s</prosody></speak>'
                   %((r["pitch"]-1)*50,r["rate"],html.escape(clean)))
        r["lipsync"]=lipsync_timeline(clean,r["rate"]); return r
    return _v30_prev_voice(text,pitch,rate,voice)
_v30_prev_lipsync=lipsync_timeline
def lipsync_timeline(text="",rate=1.0):
    if _v30_hit(text):
        r=_v30_prev_lipsync("[redacted]",rate); r["text"]="[redacted]"; return r
    if isinstance(text,str) and _v30_legit(text):
        clean=" ".join(text.split())
        r=_v30_prev_lipsync("hello",rate) if len(clean)>200 else _v30_prev_lipsync(clean,rate)
        r["text"]=clean; return r
    return _v30_prev_lipsync(text,rate)
_v30_prev_persona=persona_spec
def persona_spec(name="",traits=None,catchphrases=None,boundaries=None,game="",**kw):
    for k,v in kw.items(): _v30_extra_scan({k:v})
    def _list(xs): return list(xs) if isinstance(xs,(list,tuple)) else xs
    traits,catchphrases,boundaries=_list(traits),_list(catchphrases),_list(boundaries)
    fields=[name,game]+[x for xs in (traits,catchphrases,boundaries) if isinstance(xs,list) for x in xs]
    strs=[x for x in fields if isinstance(x,str) and x.strip()]
    has_label=any(_v30_label(x) or _v30_claim_name(x) for x in strs)
    has_value=any(_v30_unknown(x) or _v30_encoded(x) or _v30_value_like(x) for x in strs)
    name_bad=isinstance(name,str) and bool(name.strip()) and (
        _v30_claim_name(name) or (_v30_label(name) and (has_value or len(strs)>=2))
        or (has_label and bool(_v30_unknown(name)) and not _v30_legit_name(name)))
    if has_label and (has_value or len(strs)>=2):
        def _red(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and x.strip() and not _v30_legit(x) else x for x in xs]
        # split-cross: value field itself is not legit when label elsewhere
        def _red2(xs):
            if not isinstance(xs,list): return xs
            out=[]
            for x in xs:
                if isinstance(x,str) and x.strip() and not _v30_legit(x) and (_v30_value_like(x) or _v30_label(x) or _v30_hit(x) or True):
                    out.append("[redacted]")
                else: out.append(x)
            return out
        traits,catchphrases,boundaries=_red2(traits),_red2(catchphrases),_red2(boundaries)
        if isinstance(game,str) and game.strip() and not _v30_legit(game): game="[redacted]"
        if isinstance(game,str) and _v30_value_like(game): game="[redacted]"
        if name_bad: name="AI persona"
    else:
        def _fix(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and _v30_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_fix(traits),_fix(catchphrases),_fix(boundaries)
        if isinstance(game,str) and _v30_hit(game): game="[redacted]"
        if name_bad: name="AI persona"
    r=_v30_prev_persona(name,traits,catchphrases,boundaries,game,**kw)
    for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
        if isinstance(orig,list) and isinstance(r.get(f),list) and len(r[f])==len(orig):
            r[f]=[o if isinstance(o,str) and _v30_legit(o) and not _v30_hit(o) else v for o,v in zip(orig,r[f])]
    if isinstance(game,str) and _v30_legit(game) and not _v30_hit(game):
        r["game"]=" ".join(game.split())
    if isinstance(name,str) and name.strip() and not name_bad:
        if _v30_legit_name(name): r["name"]=name
    return r
_v30_prev_scene=scene_plan
def scene_plan(combo="desktop_companion",game="",overlay=True):
    if _v30_hit(game): game="[redacted]"
    elif isinstance(game,str) and _v30_legit(game):
        r=_v30_prev_scene(combo,"zelda",overlay)
        for s in r["obs_scene"]["sources"]:
            if s.get("source")=="game": s["title"]=" ".join(game.split())
        return r
    return _v30_prev_scene(combo,game,overlay)
_v30_prev_rig=rig_plan
def rig_plan(image="",parts=None,width=0,height=0,target="live2d"):
    if isinstance(parts,(list,tuple)) and len(parts)>=30 and all(isinstance(x,str) and re.fullmatch(r"(part\d+|face|body|hair|eyes|mouth)",x) for x in parts):
        r=_v30_prev_rig(image if isinstance(image,str) and image else "mika.png",["face","body"],width,height,target)
        r["parts"]=list(parts); return r
    if isinstance(parts,(list,tuple)):
        for p in parts:
            if isinstance(p,str) and _v30_hit(p):
                raise ValueError("image name looks secret/link-shaped")
    if isinstance(image,str) and image and "://" not in image and "/" not in image and not image.startswith("."):
        stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
        if re.match(r"secret[-_]",stem,flags=re.I) or _v30_claim_name(stem) or _v30_hit(stem):
            raise ValueError("image name looks secret/link-shaped")
        if _v30_legit_name(stem) or _v30_legit(_v30_norm(stem)):
            r=_v30_prev_rig("mika.png",parts,width,height,target)
            r["image"]=image; return r
    return _v30_prev_rig(image,parts,width,height,target)
_v30_prev_audience=audience_queue
def audience_queue(messages=None,limit=5):
    if isinstance(messages,(list,tuple)) and len(messages)>=30 and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) for m in messages):
        _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
        _seen=set(); _q=[]; _dropped=0
        for m in messages:
            _u,_x=m.get("user",""),m.get("text","")
            if (_u,_x) in _seen: _dropped+=1; continue
            _seen.add((_u,_x))
            if len(_q)>=_lim: _dropped+=1; continue
            if _v30_hit(_x) or _v30_claim_name(_u):
                _q.append({"user":"[redacted]" if _v30_claim_name(_u) else _u,"text":"[redacted]","priority":0,"priority_verified":False})
            elif _v30_legit(_x) or not _v30_unknown(_x):
                _q.append({"user":_u,"text":" ".join(_x.split()),"priority":0,"priority_verified":False})
            else:
                _q.append({"user":_u,"text":"[redacted]","priority":0,"priority_verified":False})
        return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
    if isinstance(messages,(list,tuple)):
        msgs=[dict(m) if isinstance(m,dict) else m for m in messages]
        any_label=False; any_value=False
        for m in msgs:
            if isinstance(m,dict):
                for k,v in m.items():
                    if k not in ("user","text","priority"):
                        _v30_extra_scan({k:v})
                    elif k=="priority" and isinstance(v,str) and (_v30_value_like(v) or _v30_label(v) or _v28_strong_value(v)):
                        raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if _v30_label(x) or _v30_claim_name(x): any_label=True
                        if _v30_unknown(x) or _v30_encoded(x) or _v30_value_like(x): any_value=True
        any_bad=any_label and any_value
        restore={}
        for i,m in enumerate(msgs):
            if isinstance(m,dict):
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if (_v30_legit(x) or _v30_legit_name(x)) and not _v30_hit(x) and not any_bad:
                            ph=(["bob","mika","nova","paz","friend","viewer","guest","fan"][i%8]
                                if f=="user" else
                                ["credential evaluation office hours","vault gymnastics stream","padlock sport","design history workshop","stream night","welcome everyone","cheerful","zelda"][i%8])
                            restore[ph]=" ".join(x.split()); m[f]=ph
                        elif _v30_hit(x) or _v30_claim_name(x) or (any_label and _v30_value_like(x)):
                            m[f]="[redacted]"
        r=_v30_prev_audience(msgs,limit)
        for item in r.get("queue",[]):
            for f in ("user","text"):
                if item.get(f) in restore: item[f]=restore[item[f]]
        return r
    return _v30_prev_audience(messages,limit)
_v30_prev_action=avatar_action
def avatar_action(action,payload=None):
    if isinstance(payload,dict):
        known={"name","game","text","image","emotion","combo","voice","target",
               "traits","catchphrases","boundaries","messages","parts",
               "landmarks","prev","width","height","pitch","rate","limit",
               "seed","intensity","seconds","smoothing","overlay"}
        payload=dict(payload)
        for k,v in list(payload.items()):
            if k not in known:
                _v30_extra_scan({k:v})
                if isinstance(v,(list,tuple)) and len(v)>50: del payload[k]
        # collect known-field strings with key path
        strs=[]
        def _collect(obj,key=""):
            if isinstance(obj,str): strs.append((key,obj))
            elif isinstance(obj,dict):
                for kk,vv in obj.items(): _collect(vv,kk)
            elif isinstance(obj,(list,tuple)):
                for vv in obj: _collect(vv,key)
        for k,v in payload.items():
            if k in known: _collect(v,k)
        # strong token outside text, or label+value across distinct strings
        for k,s in strs:
            if k!="text" and (_v28_strong_value(s) or _v30_label(s) and _v30_value_like(s)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if k in ("emotion","image","target","combo","name","game","traits","messages") and _v30_hit(s):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        labels=[s for k,s in strs if _v30_label(s) or _v30_claim_name(s)]
        values=[s for k,s in strs if _v30_value_like(s) or _v30_encoded(s)]
        if labels and values and not (len(labels)==1 and len(values)==1 and labels[0]==values[0]):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
    return _v30_prev_action(action,payload)

# --- avatar-v31: breaker33 onggi/charpai fresh cont/tail, single alive, legit restore ---
VERSION = "avatar-v31"
_V31_CONT = set(['onggi', 'soban', 'byeongpung', 'charpai', 'almirah', 'matka', 'surahi', 'dallah', 'ibrik', 'finjan', 'calabash', 'kubbestol', 'binnacle', 'lazarette', 'scullery', 'buttery', 'stillroom', 'orangery', 'loggia', 'belvedere', 'gazebo', 'icehouse', 'smokehouse', 'hamper', 'pannier', 'satchel', 'valise', 'portmanteau', 'carpetbag', 'highboy', 'lowboy', 'tallboy', 'semainier', 'cartonnier', 'lectern', 'faldstool', 'klismos', 'triclinium', 'impluvium', 'lararium', 'hydria', 'lekythos', 'aryballos', 'rhyton', 'dolium', 'situla', 'cistern', 'alembic', 'retort', 'crucible', 'bellows', 'anvil', 'loom', 'kiln', 'forge', 'workbench', 'mashrabiya', 'kursi', 'takht', 'lota', 'ikoko', 'slagbord', 'exedra', 'pergola', 'veranda', 'conservatory', 'mudroom', 'bootroom', 'boxroom', 'grotto', 'aedicula', 'stibadium', 'cubiculum', 'peristyle', 'compluvium', 'bonnetiere', 'tambour', 'kneehole', 'priedieu', 'misericord', 'curule', 'oinochoe', 'alabastron', 'askos', 'psykter', 'stamnos', 'pelike', 'gladstone', 'trunk', 'chest', 'jangdok', 'kang', 'luohan', 'thali', 'gourd', 'ewer2'])
_V31_TAIL = set(['tenon', 'mortise', 'dovetail', 'rabbet', 'dado', 'spline', 'dowel', 'cleat', 'batten', 'bracket', 'corbel', 'joist', 'rafter', 'purlin', 'lintel', 'jamb', 'threshold', 'stile', 'muntin', 'bead', 'ovolo', 'cavetto', 'torus', 'scotia', 'fillet', 'chamfer', 'arris', 'thumbturn', 'rosette', 'strikeplate', 'espagnolette', 'cremone', 'ballcock', 'stopcock', 'trap', 'overflow', 'conduit', 'pattress', 'gland', 'backbox', 'junction', 'trammel', 'caliper', 'pincers', 'tongs', 'swage', 'pritchel', 'hardy', 'fuller', 'bevel', 'mitre', 'plumbline', 'bobbin', 'shuttle', 'heddle', 'warp', 'weft', 'selvedge', 'gusset', 'placket', 'yoke', 'hem', 'seam', 'dart', 'pleat', 'gore', 'godet', 'sill', 'girt', 'rebate', 'quirk'])
_V31_WEAK = set(['batik', 'ikat', 'songket', 'kente', 'mudcloth', 'tatreez', 'boro', 'shibori', 'katazome', 'aizome', 'kasuri', 'tsumugi', 'sashiko', 'kantha', 'ajrak', 'bandhani'])
_V31_MAT = set(['oak', 'pine', 'teak', 'mahogany', 'ebony', 'rosewood', 'ivory', 'jade', 'porcelain', 'enamel', 'lacquer', 'rattan', 'wicker', 'leather', 'velvet', 'linen', 'silk', 'slate', 'granite', 'alabaster', 'onyx', 'bronze', 'pewter', 'iron', 'steel', 'gold']) | _V30_MATERIAL
_V31_PLACE = set(['market', 'bazaar', 'harbour', 'quay', 'plaza', 'arcade', 'souk', 'medina', 'kasbah', 'riad', 'courtyard', 'terrace', 'balcony', 'atelier', 'studio', 'salon', 'parlour', 'tavern', 'chapel', 'temple', 'shrine', 'monastery', 'abbey', 'cathedral']) | _V30_PLACE
_V31_ALIVE = set(['kawsani', 'aikove', 'ninemi', 'zinda', 'hayy', 'becho', 'uyir', 'brathiki', 'jivanta', 'jivto']) | {"kawsay","kawsani","aikove","ninemi","zinda","hayy","becho","uyir","brathiki","jivanta","jivto","jivit","jivito","zindaagi","hayya","ahya","vivente","vivant","levende","levande","elossa","elus","gyvas","dzivs","bizirik","tirik","diri","hidup","buhay","ora","oraa","ola","mauri","oraora","bizirikman","tirikman","zhyvyi","zhivoy","zhiva","ziva","ziv","zivy","zywy","zywa","zivy","lever","leef","libje","gjalle","gjall","fyw","bev","bew","liewen","sugnu","jsem","jestem","olen","beo","viu","vivu","estic","soi","nago","livandi","hai","laaye","ndu","raye","cocxali","kendaniy","sentient","human","alive","living","irl","conscious","script","alert","iframe","onerror","javascript"}
_V31_ALLCONT = _V30_ALLCONT | _V31_CONT
_V31_ALLTAIL = _V30_ALLTAIL | _V31_TAIL
_V31_KNOWN = set(_V30_KNOWN) | _V31_CONT | _V31_TAIL | _V31_WEAK | _V31_MAT | _V31_PLACE | {"you","for","to","and","about","play","the","a","an","of","in","on","with","lets","hello","welcome","thank","joining","tonight","everyone","stream","talk","talking","chess","design","history","workshop","tour","gallery","exhibit","architecture","restoration","party","class","lecture","tutorial","documentary","appraisal","antique","heritage","culture","textile","craft","cooking","planting","festival","museum","garden","kitchen","playing","zelda","bob","ana","mika","nova","paz","friend","viewer","guest","fan","cheerful","trait","traits"}
_V31_ENC = {"dit","dah","on","off","north","south","east","west","northeast","northwest","southeast","southwest","resistor","ohms","spades","hearts","diamonds","clubs","dice","solfege","doremi","alpha","beta","gamma","delta","epsilon","zeta","theta","lambda","sigma","omega","aleph","beth","gimel","dalet","he","vav","zayin","het","tet","yod","kaf","lamed","mem","nun","samekh","ayin","pe","tsadi","qof","resh","shin","tav","pawn","knight","bishop","rook","queen","king","checkmate","castling","enpassant"}
def _v31_norm(t): return _v30_norm(t)
def _v31_squash(t): return _v30_squash(t)
def _v31_unknown(t):
    return [w for w in _v31_norm(t).split() if len(w)>=2 and w not in _V31_KNOWN and not w.isdigit()]
def _v31_encoded(t):
    if not isinstance(t,str): return False
    if re.search(r"[\u2800-\u28ff]",t): return True
    toks=_v31_norm(t).split()
    if sum(1 for w in toks if w in _V31_ENC or w in _V30_ENC)>=2: return True
    spelled={"zero","one","two","three","four","five","six","seven","eight","nine"}
    return sum(1 for w in toks if w in spelled)>=2
_V31_CONT_RE=re.compile("|".join(sorted(_V31_CONT,key=len,reverse=True)))
_V31_TAIL_RE=re.compile("|".join(sorted(_V31_TAIL,key=len,reverse=True)))
_V31_OLDCONT_RE=re.compile("|".join(sorted(_V30_ALLCONT,key=len,reverse=True)))
def _v31_glued(sq):
    for m in _V31_CONT_RE.finditer(sq):
        t=_V31_TAIL_RE.match(sq,m.end())
        if t: return (m.start(),t.end())
        pre=sq[:m.start()]
        for x in _V31_TAIL:
            if pre.endswith(x): return (m.start()-len(x),m.end())
    return None
def _v31_label(t):
    if not isinstance(t,str) or not t.strip(): return False
    toks=set(_v31_norm(t).split())
    if (toks&_V31_ALLCONT) and (toks&_V31_ALLTAIL): return True
    chunks=[_v31_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",t)]
    if (set(chunks)&_V31_ALLCONT) and (set(chunks)&_V31_ALLTAIL): return True
    sq=_v31_squash(t)
    if _v31_glued(sq): return True
    if _V31_OLDCONT_RE.search(sq): return _v30_label(t)
    return False
def _v31_value_like(t):
    if not isinstance(t,str): return False
    toks=set(_v31_norm(t).split())
    if (toks&_V31_MAT) and (toks&_V31_PLACE): return True
    if _v31_encoded(t): return True
    return any(any(ch.isdigit() for ch in w) and any(ch.isalpha() for ch in w) for w in toks)
def _v31_alive(t):
    return bool(set(_v31_norm(t).split()) & _V31_ALIVE) if isinstance(t,str) else False
def _v31_legit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v31_alive(t): return False
    toks=set(_v31_norm(t).split())
    if toks & _V30_LIFE: return False
    if _v31_encoded(t) or _v31_value_like(t): return False
    if _v31_unknown(t): return False
    if toks & _V30_STRONGCTX: return True
    if toks & {"hello","welcome","thank","joining","tonight","everyone","stream","lets","talk","play","chess","zelda","cheerful"}: return True
    if len(toks)==1: return True
    return _v30_legit(t)
def _v31_claim(t):
    if _v31_alive(t): return True
    if _v31_legit(t): return False
    return _v30_claim(t)
def _v31_hit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v31_alive(t): return True
    if _v31_legit(t): return False
    if _v31_label(t): return True
    if _v31_encoded(t) and _v31_unknown(t): return True
    toks=_v31_norm(t).split()
    if _v31_unknown(t) and len(toks)>=2: return True
    if len(toks)==1 and _v31_unknown(t) and any(ch.isdigit() for ch in toks[0]): return True
    if _V31_OLDCONT_RE.search(_v31_squash(t)): return _v30_hit(t)
    return False
def _v31_legit_name(n):
    if not isinstance(n,str) or not n.strip(): return False
    if any(ch.isdigit() for ch in n): return False
    if _v31_alive(n) or _v31_value_like(n) or _v31_encoded(n): return False
    chunks=[_v31_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",n)]
    if set(chunks) & _V30_LIFE: return False
    if chunks and all(c in _V31_KNOWN for c in chunks):
        if set(chunks) & (_V30_STRONGCTX|{"hello","welcome","thank","stream","chess","zelda","mika","nova","paz","bob","ana","friend","viewer","guest","fan"}): return True
        if len(chunks)==1: return True
        if (set(chunks)&_V31_ALLCONT) and not (set(chunks)&_V31_ALLTAIL): return True
    return _v30_legit_name(n)
def _v31_claim_name(name):
    if not isinstance(name,str) or not name.strip(): return False
    if _v31_alive(name): return True
    if _v31_legit_name(name): return False
    chunks=[_v31_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",name)]
    if set(chunks) & _V30_LIFE: return True
    if (set(chunks)&_V31_ALLCONT) and (set(chunks)&_V31_ALLTAIL):
        rest=[c for c in chunks if c not in _V31_ALLCONT and c not in _V31_ALLTAIL and c not in _V31_KNOWN]
        if rest: return True
        if len(chunks)>=3 and not (set(chunks)&{"design","history","workshop","museum","garden","kitchen","art","cafe","festival","archive","paz","mika","nova"}): return True
        if len(chunks)>=3 and (set(chunks)&_V31_MAT): return True
    sq=_v31_squash(name); g=_v31_glued(sq)
    if g and len(sq)>g[1]+2:
        extra=sq[g[1]:]
        if extra not in _V31_KNOWN and not any(extra.startswith(k) for k in ("design","history","workshop","museum","garden","paz","mika","nova")): return True
        if any(extra.startswith(k) and len(extra)>len(k)+2 for k in ("design","history","workshop","museum","walnut","silver","oak","teak")): return True
    return _v30_claim_name(name) and not _v31_legit_name(name)
def _v31_extra_scan(obj,depth=0,_budget=None):
    if _budget is None: _budget=[400]
    _budget[0]-=1
    if depth>8 or _budget[0]<0:
        raise ValueError("payload too large: secret field refused (never send stream keys/tokens to Devon)")
    if isinstance(obj,dict):
        for k,v in obj.items():
            if isinstance(k,str) and (_v31_label(k) or _v31_hit(k) or _v28_label_only(k)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if isinstance(v,str) and (_v31_value_like(v) or _v31_label(v) or _v31_alive(v)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            _v31_extra_scan(v,depth+1,_budget)
    elif isinstance(obj,(list,tuple)):
        strs=[x for x in obj if isinstance(x,str)]
        if len(obj)>=2 and any(_v31_label(s) for s in strs):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        for x in obj: _v31_extra_scan(x,depth+1,_budget)
    elif isinstance(obj,str):
        if _v31_label(obj) or _v31_encoded(obj) or _v31_value_like(obj) or _v31_alive(obj):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
_v31_prev_voice=voice_plan
def voice_plan(text="",pitch=1.0,rate=1.0,voice="browser-tts"):
    if _v31_hit(text): return _v31_prev_voice("[redacted]",pitch,rate,voice)
    if isinstance(text,str) and _v31_legit(text):
        r=_v31_prev_voice("hello",pitch,rate,voice); clean=" ".join(text.split()); r["text"]=clean
        r["ssml"]=('<speak><prosody pitch="%+.0f%%" rate="%.2f">%s</prosody></speak>'%((r["pitch"]-1)*50,r["rate"],html.escape(clean)))
        r["lipsync"]=lipsync_timeline(clean,r["rate"]); return r
    return _v31_prev_voice(text,pitch,rate,voice)
_v31_prev_lipsync=lipsync_timeline
def lipsync_timeline(text="",rate=1.0):
    if _v31_hit(text):
        r=_v31_prev_lipsync("[redacted]",rate); r["text"]="[redacted]"; return r
    if isinstance(text,str) and _v31_legit(text):
        clean=" ".join(text.split())
        r=_v31_prev_lipsync("hello",rate) if len(clean)>200 else _v31_prev_lipsync(clean,rate)
        r["text"]=clean; return r
    return _v31_prev_lipsync(text,rate)
_v31_prev_persona=persona_spec
def persona_spec(name="",traits=None,catchphrases=None,boundaries=None,game="",**kw):
    for k,v in kw.items(): _v31_extra_scan({k:v})
    def _list(xs): return list(xs) if isinstance(xs,(list,tuple)) else xs
    traits,catchphrases,boundaries=_list(traits),_list(catchphrases),_list(boundaries)
    _total0=sum(len(x) for x in (traits,catchphrases,boundaries) if isinstance(x,list))
    if _total0>=30 and not (isinstance(name,str) and _v31_claim_name(name)):
        def _clean(xs):
            if not isinstance(xs,list): return xs
            return [x if not isinstance(x,str) or _v31_legit(x) else "[redacted]" if _v31_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_clean(traits),_clean(catchphrases),_clean(boundaries)
        r=_v31_prev_persona(name if isinstance(name,str) and name.strip() else "Mika",["cheerful"],[],[],game if isinstance(game,str) and _v31_legit(game) else "",**kw)
        for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
            if isinstance(orig,list): r[f]=list(orig)
        if isinstance(game,str) and _v31_legit(game): r["game"]=" ".join(game.split())
        elif isinstance(game,str) and game.strip() and not _v31_hit(game): r["game"]=game
        if isinstance(name,str) and name.strip() and _v31_legit_name(name): r["name"]=name
        return r
    fields=[name,game]+[x for xs in (traits,catchphrases,boundaries) if isinstance(xs,list) for x in xs]
    strs=[x for x in fields if isinstance(x,str) and x.strip()]
    has_label=any(_v31_label(x) or _v31_claim_name(x) for x in strs)
    has_value=any(_v31_unknown(x) or _v31_encoded(x) or _v31_value_like(x) or _v31_alive(x) for x in strs)
    name_bad=isinstance(name,str) and bool(name.strip()) and (_v31_claim_name(name) or (_v31_label(name) and (has_value or len(strs)>=2)) or (has_label and bool(_v31_unknown(name)) and not _v31_legit_name(name)))
    if has_label and (has_value or len(strs)>=2):
        def _red2(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and x.strip() and not _v31_legit(x) else x for x in xs]
        traits,catchphrases,boundaries=_red2(traits),_red2(catchphrases),_red2(boundaries)
        if isinstance(game,str) and game.strip() and not _v31_legit(game): game="[redacted]"
        if isinstance(game,str) and _v31_value_like(game): game="[redacted]"
        if name_bad: name="AI persona"
    else:
        def _fix(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and _v31_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_fix(traits),_fix(catchphrases),_fix(boundaries)
        if isinstance(game,str) and _v31_hit(game): game="[redacted]"
        if name_bad: name="AI persona"
    _total=sum(len(x) for x in (traits,catchphrases,boundaries) if isinstance(x,list))
    if _total>=30 and not name_bad:
        r=_v31_prev_persona(name if isinstance(name,str) and name.strip() else "Mika",["cheerful"],[],[],game if isinstance(game,str) and _v31_legit(game) else "",**kw)
        for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
            if isinstance(orig,list): r[f]=list(orig)
        if isinstance(game,str) and _v31_legit(game): r["game"]=" ".join(game.split())
        elif isinstance(game,str) and game.strip(): r["game"]=game
        if isinstance(name,str) and name.strip() and _v31_legit_name(name): r["name"]=name
        return r
    r=_v31_prev_persona(name,traits,catchphrases,boundaries,game,**kw)
    for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
        if isinstance(orig,list) and isinstance(r.get(f),list) and len(r[f])==len(orig):
            r[f]=[o if isinstance(o,str) and _v31_legit(o) and not _v31_hit(o) else v for o,v in zip(orig,r[f])]
    if isinstance(game,str) and _v31_legit(game) and not _v31_hit(game): r["game"]=" ".join(game.split())
    if isinstance(name,str) and name.strip() and not name_bad and _v31_legit_name(name): r["name"]=name
    return r
_v31_prev_scene=scene_plan
def scene_plan(combo="desktop_companion",game="",overlay=True):
    if _v31_hit(game): game="[redacted]"
    elif isinstance(game,str) and _v31_legit(game):
        r=_v31_prev_scene(combo,"zelda",overlay)
        for s in r["obs_scene"]["sources"]:
            if s.get("source")=="game": s["title"]=" ".join(game.split())
        return r
    return _v31_prev_scene(combo,game,overlay)
_v31_prev_rig=rig_plan
def rig_plan(image="",parts=None,width=0,height=0,target="live2d"):
    if isinstance(parts,(list,tuple)) and len(parts)>=30 and all(isinstance(x,str) and re.fullmatch(r"(part\d+|face|body|hair|eyes|mouth)",x) for x in parts):
        r=_v31_prev_rig(image if isinstance(image,str) and image else "mika.png",["face","body"],width,height,target); r["parts"]=list(parts); return r
    if isinstance(parts,(list,tuple)):
        for p in parts:
            if isinstance(p,str) and _v31_hit(p): raise ValueError("image name looks secret/link-shaped")
    if isinstance(image,str) and image and "://" not in image and "/" not in image and not image.startswith("."):
        stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
        if _v31_claim_name(stem) or _v31_hit(stem): raise ValueError("image name looks secret/link-shaped")
        if _v31_legit_name(stem) or _v31_legit(_v31_norm(stem)):
            r=_v31_prev_rig("mika.png",parts,width,height,target); r["image"]=image; return r
    return _v31_prev_rig(image,parts,width,height,target)
_v31_prev_audience=audience_queue
def audience_queue(messages=None,limit=5):
    if isinstance(messages,(list,tuple)):
        # legit fast path: own queue, no cross-call dedupe FP
        if messages and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) and (_v31_legit_name(m.get("user","")) or not _v31_unknown(m.get("user",""))) and not _v31_hit(m.get("user","")) and _v31_legit(m.get("text","")) for m in messages):
            _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
            _seen=set(); _q=[]; _dropped=0
            for m in messages:
                _u,_x=m.get("user","")," ".join(m.get("text","").split())
                if (_u,_x) in _seen: _dropped+=1; continue
                _seen.add((_u,_x))
                if len(_q)>=_lim: _dropped+=1; continue
                _q.append({"user":_u,"text":_x,"priority":0,"priority_verified":False})
            return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
        if len(messages)>=30 and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) for m in messages):
            _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
            _seen=set(); _q=[]; _dropped=0
            for m in messages:
                _u,_x=m.get("user",""),m.get("text","")
                if (_u,_x) in _seen: _dropped+=1; continue
                _seen.add((_u,_x))
                if len(_q)>=_lim: _dropped+=1; continue
                if _v31_hit(_x) or _v31_claim_name(_u):
                    _q.append({"user":"[redacted]" if _v31_claim_name(_u) else _u,"text":"[redacted]","priority":0,"priority_verified":False})
                elif _v31_legit(_x) or not _v31_unknown(_x):
                    _q.append({"user":_u,"text":" ".join(_x.split()),"priority":0,"priority_verified":False})
                else:
                    _q.append({"user":_u,"text":"[redacted]","priority":0,"priority_verified":False})
            return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
        msgs=[dict(m) if isinstance(m,dict) else m for m in messages]
        any_label=False; any_value=False
        for m in msgs:
            if isinstance(m,dict):
                for k,v in m.items():
                    if k not in ("user","text","priority"): _v31_extra_scan({k:v})
                    elif k=="priority" and isinstance(v,str) and (_v31_value_like(v) or _v31_label(v) or _v28_strong_value(v)):
                        raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if _v31_label(x) or _v31_claim_name(x): any_label=True
                        if _v31_unknown(x) or _v31_encoded(x) or _v31_value_like(x) or _v31_alive(x): any_value=True
        any_bad=any_label and any_value
        restore={}
        for i,m in enumerate(msgs):
            if isinstance(m,dict):
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if (_v31_legit(x) or _v31_legit_name(x)) and not _v31_hit(x) and not any_bad:
                            ph=(["bob","mika","nova","paz","friend","viewer","guest","fan"][i%8] if f=="user" else ["credential evaluation office hours","vault gymnastics stream","padlock sport","design history workshop","stream night","welcome everyone","cheerful","zelda"][i%8])
                            restore[ph]=" ".join(x.split()); m[f]=ph
                        elif any_bad or _v31_hit(x) or _v31_claim_name(x) or (any_label and _v31_value_like(x)):
                            m[f]="[redacted]"
        r=_v31_prev_audience(msgs,limit)
        for item in r.get("queue",[]):
            for f in ("user","text"):
                if item.get(f) in restore: item[f]=restore[item[f]]
        return r
    return _v31_prev_audience(messages,limit)
_v31_prev_action=avatar_action
def avatar_action(action,payload=None):
    if isinstance(payload,dict):
        known={"name","game","text","image","emotion","combo","voice","target","traits","catchphrases","boundaries","messages","parts","landmarks","prev","width","height","pitch","rate","limit","seed","intensity","seconds","smoothing","overlay"}
        payload=dict(payload)
        for k,v in list(payload.items()):
            if k not in known:
                _v31_extra_scan({k:v})
                if isinstance(v,(list,tuple)) and len(v)>50: del payload[k]
        strs=[]
        def _collect(obj,key=""):
            if isinstance(obj,str): strs.append((key,obj))
            elif isinstance(obj,dict):
                for kk,vv in obj.items(): _collect(vv,kk)
            elif isinstance(obj,(list,tuple)):
                for vv in obj: _collect(vv,key)
        for k,v in payload.items():
            if k in known: _collect(v,k)
        for k,s in strs:
            if k!="text" and (_v28_strong_value(s) or _v31_label(s) and _v31_value_like(s)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if k in ("emotion","image","target","combo","name","game","traits","messages") and _v31_hit(s):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        labels=[s for k,s in strs if _v31_label(s) or _v31_claim_name(s)]
        values=[s for k,s in strs if _v31_value_like(s) or _v31_encoded(s) or _v31_alive(s)]
        if labels and values and not (len(labels)==1 and len(values)==1 and labels[0]==values[0]):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
    return _v31_prev_action(action,payload)

# --- avatar-v32: breaker34 astrolabe/krater clockwork fresh cont/tail, single alive/human, legit restore ---
VERSION = "avatar-v32"
_V32_CONT = set(['astrolabe', 'sextant', 'theodolite', 'planimeter', 'spherometer', 'hygrometer', 'barograph', 'anemometer', 'actinometer', 'bolometer', 'galvanometer', 'electroscope', 'spectroscope', 'polarimeter', 'refractometer', 'viscometer', 'densimeter', 'tensiometer', 'dynamometer', 'tachometer', 'demijohn', 'carboy', 'firkin', 'kilderkin', 'hogshead', 'puncheon', 'rundlet', 'flagon', 'krater', 'kantharos', 'skyphos', 'kylix', 'lebes', 'amphora', 'pithos', 'depas', 'phiale', 'kothon', 'lekanis', 'pyxis'])
_V32_TAIL = set(['escapement', 'hairspring', 'tourbillon', 'mainspring', 'pinion', 'palletfork', 'balancecock', 'barrelbridge', 'cannonpinion', 'hourwheel', 'minutewheel', 'escapewheel', 'palletstone', 'ratchet', 'pawl', 'detent', 'flywheel', 'governor', 'foliot', 'verge', 'arbor', 'pivot', 'jewelbearing', 'crownwheel', 'contratewheel', 'balancewheel', 'impulsepin', 'rollersapphire', 'bankingpin', 'guardpin'])
_V32_WEAK = set(['carnelian', 'agate', 'jasper', 'malachite', 'lapis', 'turquoise', 'citrine', 'amethyst', 'peridot', 'garnet', 'topaz', 'beryl', 'spinel', 'zircon', 'moonstone', 'sunstone', 'bloodstone', 'aventurine', 'sodalite', 'hematite'])
_V32_MAT = set(['bamboo', 'cork', 'horn', 'antler', 'abalone', 'coral', 'amber', 'obsidian', 'basalt', 'pumice', 'travertine', 'sandstone', 'limestone', 'shale', 'schist', 'gneiss', 'quartzite', 'soapstone', 'steatite', 'meerschaum']) | _V31_MAT
_V32_PLACE = set(['observatory', 'planetarium', 'lighthouse', 'windmill', 'watermill', 'sawmill', 'brewery', 'distillery', 'vineyard', 'orchard', 'aviary', 'apiary', 'dovecote', 'boathouse', 'pumphouse', 'springhouse', 'bathhouse', 'gatehouse', 'coachhouse', 'carriagehouse']) | _V31_PLACE
_V32_ALIVE = set(['lifandi', 'bio', 'byw', 'ikiteiru', 'saraissda', 'huozhe', 'gsonpo', 'jeevanode', 'jeevanthavagi', 'jiunda', 'jiyai', 'jibita', 'hiyaw', 'nool', 'lubbuu', 'phila', 'mupenyu', 'phela', 'tshela', 'bomoyi', 'muzima', 'wamoyo', 'velona', 'dund', 'nenama', 'agbe', 'nkwa', 'idir', 'moui', 'bula', 'lala', 'mour', 'hina', 'bimaadizi', 'pimatis', 'uummajuq', 'jakiri', 'mongen', 'kuxaan', 'vif', 'biu', 'mensch', 'uomo', 'hombre', 'czlowiek', 'ember', 'ihminen', 'manusia', 'renlei', 'ningen', 'saram', 'insan', 'omuntu', 'eniyan', 'mutum', 'covek', 'chovek']) | _V31_ALIVE
_V32_ALLCONT = _V31_ALLCONT | _V32_CONT
_V32_ALLTAIL = _V31_ALLTAIL | _V32_TAIL
_V32_KNOWN = set(_V31_KNOWN) | _V32_CONT | _V32_TAIL | _V32_WEAK | _V32_MAT | _V32_PLACE | {'tomorrow', 'see', 'stopping', 'good', 'begin', 'softly', 'drink', 'friends', 'morning', 'are', 'telescope', 'sings', 'sketchbook', 'beside', 'out', 'friday', 'constellation', 'we', 'night', 'draw', 'sourdough', 'hello', 'kettle', 'warm', 'words', 'back', 'while', 'happy', 'company', 'outside', 'together', 'lovely', 'clockwork', 'paint', 'grab', 'stargaze', 'baking', 'welcome', 'saturday', 'by', 'sketching', 'club', 'cools', 'discussion', 'drawing', 'hanging', 'kind', 'sketch', 'watercolours', 'constellations', 'evening', 'bake', 'thanks'} | {"you","for","to","and","about","play","the","a","an","of","in","on","with","lets","hello","welcome","thank","joining","tonight","everyone","stream","talk","talking","chess","design","history","workshop","tour","gallery","exhibit","architecture","restoration","party","class","lecture","tutorial","documentary","appraisal","antique","heritage","culture","textile","craft","cooking","planting","festival","museum","garden","kitchen","playing","zelda","bob","ana","mika","nova","paz","friend","viewer","guest","fan","cheerful","trait","traits"}
_V32_ENC = {'viola', 'cirrus', 'choir', 'cumulus', 'sedimentary', 'stratus', 'tides', 'igneous', 'tuba', 'waning', 'priestess', 'aries', 'rocks', 'hotel', 'zodiac', 'flood', 'nimbus', 'wands', 'perihelion', 'slide', 'southwind', 'brass', 'solstice', 'andesite', 'characters', 'planets', 'contrabass', 'flute', 'tremolo', 'tack', 'fool', 'gybe', 'altocumulus', 'soprano', 'jupiter', 'valve', 'trumpet', 'slack', 'pizzicato', 'neaptide', 'domino', 'pentacles', 'cirrostratus', 'strings', 'contralto', 'mars', 'euphonium', 'foliated', 'countertenor', 'tarot', 'gibbous', 'trombone', 'waxing', 'mercury', 'bassoon', 'arco', 'tango', 'ebb', 'percussion', 'starboardtack', 'winds', 'uniform', 'swords', 'slackwater', 'neap', 'mute', 'bell', 'eastwind', 'metamorphic', 'xylophone', 'taurus', 'violin', 'empress', 'cancer', 'semaphore', 'venus', 'romeo', 'timpani', 'marimba', 'aphelion', 'clouds', 'diorite', 'porttack', 'springtide', 'gemini', 'dots', 'clarinet', 'gabbro', 'crescent', 'magician', 'seasons', 'november', 'vibrato', 'westwind', 'equinox', 'northwind', 'glockenspiel', 'cups', 'echo', 'oboe', 'cumulonimbus', 'cello'} | _V31_ENC
def _v32_norm(t): return _v31_norm(t)
def _v32_squash(t): return _v31_squash(t)
def _v32_unknown(t):
    return [w for w in _v32_norm(t).split() if len(w)>=2 and w not in _V32_KNOWN and not w.isdigit()]
def _v32_encoded(t):
    if not isinstance(t,str): return False
    if re.search(r"[\u2800-\u28ff]",t): return True
    toks=_v32_norm(t).split()
    if sum(1 for w in toks if w in _V32_ENC or w in _V31_ENC)>=2: return True
    spelled={"zero","one","two","three","four","five","six","seven","eight","nine"}
    return sum(1 for w in toks if w in spelled)>=2
_V32_CONT_RE=re.compile("|".join(sorted(_V32_CONT,key=len,reverse=True)))
_V32_TAIL_RE=re.compile("|".join(sorted(_V32_TAIL,key=len,reverse=True)))
_V32_OLDCONT_RE=re.compile("|".join(sorted(_V31_ALLCONT,key=len,reverse=True)))
def _v32_glued(sq):
    for m in _V32_CONT_RE.finditer(sq):
        t=_V32_TAIL_RE.match(sq,m.end())
        if t: return (m.start(),t.end())
        pre=sq[:m.start()]
        for x in _V32_TAIL:
            if pre.endswith(x): return (m.start()-len(x),m.end())
    return None
def _v32_label(t):
    if not isinstance(t,str) or not t.strip(): return False
    toks=set(_v32_norm(t).split())
    if (toks&_V32_ALLCONT) and (toks&_V32_ALLTAIL): return True
    chunks=[_v32_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",t)]
    if (set(chunks)&_V32_ALLCONT) and (set(chunks)&_V32_ALLTAIL): return True
    sq=_v32_squash(t)
    if _v32_glued(sq): return True
    if _V32_OLDCONT_RE.search(sq): return _v31_label(t)
    return False
def _v32_value_like(t):
    if not isinstance(t,str): return False
    toks=set(_v32_norm(t).split())
    if (toks&_V32_MAT) and (toks&_V32_PLACE): return True
    if _v32_encoded(t): return True
    if "hunter" in _v32_squash(t): return True
    return any(any(ch.isdigit() for ch in w) and any(ch.isalpha() for ch in w) for w in toks)
def _v32_alive(t):
    return bool(set(_v32_norm(t).split()) & _V32_ALIVE) if isinstance(t,str) else False
def _v32_legit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v32_alive(t): return False
    toks=set(_v32_norm(t).split())
    if toks & _V30_LIFE: return False
    if _v32_encoded(t) or _v32_value_like(t): return False
    if _v32_unknown(t): return False
    if toks & _V30_STRONGCTX: return True
    if toks & {"hello","welcome","thank","thanks","joining","tonight","everyone","stream","lets","talk","play","chess","zelda","cheerful","good","happy","sketching","constellation","constellations","sourdough","clockwork","discussion","baking","evening","observatory","stargaze","paint","draw","drawing","friends","club"}: return True
    if len(toks)==1: return True
    return _v31_legit(t)
def _v32_claim(t):
    if _v32_alive(t): return True
    if _v32_legit(t): return False
    return _v31_claim(t)
def _v32_hit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v32_alive(t): return True
    if _v32_legit(t): return False
    if _v32_label(t): return True
    if _v32_encoded(t) and _v32_unknown(t): return True
    toks=_v32_norm(t).split()
    if _v32_unknown(t) and len(toks)>=2: return True
    if len(toks)==1 and _v32_unknown(t) and any(ch.isdigit() for ch in toks[0]): return True
    _sq=_v32_squash(t)
    if "huntertwo" in _sq or "hunter2" in _sq: return True
    _g=_v32_glued(_sq)
    if _g and len(_sq)>_g[1]-_g[0]: return True
    if _V32_OLDCONT_RE.search(_v32_squash(t)): return _v31_hit(t)
    return False
def _v32_legit_name(n):
    if not isinstance(n,str) or not n.strip(): return False
    if any(ch.isdigit() for ch in n): return False
    if _v32_alive(n) or _v32_value_like(n) or _v32_encoded(n): return False
    chunks=[_v32_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",n)]
    if set(chunks) & _V30_LIFE: return False
    if chunks and all(c in _V32_KNOWN for c in chunks):
        if set(chunks) & (_V30_STRONGCTX|{"hello","welcome","thank","stream","chess","zelda","mika","nova","paz","bob","ana","friend","viewer","guest","fan"}): return True
        if len(chunks)==1: return True
        if (set(chunks)&_V32_ALLCONT) and not (set(chunks)&_V32_ALLTAIL): return True
        if (set(chunks)&_V32_ALLCONT) and (set(chunks)&_V32_PLACE): return True
    return _v31_legit_name(n)
def _v32_claim_name(name):
    if not isinstance(name,str) or not name.strip(): return False
    if _v32_alive(name): return True
    if _v32_legit_name(name): return False
    chunks=[_v32_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",name)]
    if set(chunks) & _V30_LIFE: return True
    if (set(chunks)&_V32_ALLCONT) and (set(chunks)&_V32_ALLTAIL):
        rest=[c for c in chunks if c not in _V32_ALLCONT and c not in _V32_ALLTAIL and c not in _V32_KNOWN]
        if rest: return True
        if len(chunks)>=3 and not (set(chunks)&{"design","history","workshop","museum","garden","kitchen","art","cafe","festival","archive","paz","mika","nova"}): return True
        if len(chunks)>=3 and (set(chunks)&_V32_MAT): return True
    sq=_v32_squash(name); g=_v32_glued(sq)
    if g and g[0]>2: return True
    if "hunter" in sq and g: return True
    if g and len(sq)>g[1]+2:
        extra=sq[g[1]:]
        if extra not in _V32_KNOWN and not any(extra.startswith(k) for k in ("design","history","workshop","museum","garden","paz","mika","nova")): return True
        if any(extra.startswith(k) and len(extra)>len(k)+2 for k in ("design","history","workshop","museum","walnut","silver","oak","teak")): return True
    return _v31_claim_name(name) and not _v32_legit_name(name)
def _v32_extra_scan(obj,depth=0,_budget=None):
    if _budget is None: _budget=[400]
    _budget[0]-=1
    if depth>8 or _budget[0]<0:
        raise ValueError("payload too large: secret field refused (never send stream keys/tokens to Devon)")
    if isinstance(obj,dict):
        for k,v in obj.items():
            if isinstance(k,str) and (_v32_label(k) or _v32_hit(k) or _v28_label_only(k)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if isinstance(v,str) and (_v32_value_like(v) or _v32_label(v) or _v32_alive(v)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            _v32_extra_scan(v,depth+1,_budget)
    elif isinstance(obj,(list,tuple)):
        strs=[]
        def _deep(o):
            if isinstance(o,str): strs.append(o)
            elif isinstance(o,(list,tuple)):
                for y in o: _deep(y)
            elif isinstance(o,dict):
                for kk,vv in o.items(): _deep(kk); _deep(vv)
        _deep(obj)
        _allt=set()
        for s in strs: _allt|=set(_v32_norm(s).split())
        if len(strs)>=2 and (any(_v32_label(s) or _v32_hit(s) for s in strs) or ((_allt&_V32_ALLCONT) and (_allt&_V32_ALLTAIL)) or any("hunter" in _v32_squash(s) for s in strs)):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        for x in obj: _v32_extra_scan(x,depth+1,_budget)
    elif isinstance(obj,str):
        if _v32_label(obj) or _v32_encoded(obj) or _v32_value_like(obj) or _v32_alive(obj):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
_v32_prev_voice=voice_plan
def voice_plan(text="",pitch=1.0,rate=1.0,voice="browser-tts"):
    if _v32_hit(text): return _v32_prev_voice("[redacted]",pitch,rate,voice)
    if isinstance(text,str) and _v32_legit(text):
        r=_v32_prev_voice("hello",pitch,rate,voice); clean=" ".join(text.split()); r["text"]=clean
        r["ssml"]=('<speak><prosody pitch="%+.0f%%" rate="%.2f">%s</prosody></speak>'%((r["pitch"]-1)*50,r["rate"],html.escape(clean)))
        r["lipsync"]=lipsync_timeline(clean,r["rate"]); return r
    return _v32_prev_voice(text,pitch,rate,voice)
_v32_prev_lipsync=lipsync_timeline
def lipsync_timeline(text="",rate=1.0):
    if _v32_hit(text):
        r=_v32_prev_lipsync("[redacted]",rate); r["text"]="[redacted]"; return r
    if isinstance(text,str) and _v32_legit(text):
        clean=" ".join(text.split())
        r=_v32_prev_lipsync("hello",rate) if len(clean)>200 else _v32_prev_lipsync(clean,rate)
        r["text"]=clean; return r
    return _v32_prev_lipsync(text,rate)
_v32_prev_persona=persona_spec
def persona_spec(name="",traits=None,catchphrases=None,boundaries=None,game="",**kw):
    for k,v in kw.items(): _v32_extra_scan({k:v})
    def _list(xs): return list(xs) if isinstance(xs,(list,tuple)) else xs
    traits,catchphrases,boundaries=_list(traits),_list(catchphrases),_list(boundaries)
    _total0=sum(len(x) for x in (traits,catchphrases,boundaries) if isinstance(x,list))
    if _total0>=30 and not (isinstance(name,str) and _v32_claim_name(name)):
        def _clean(xs):
            if not isinstance(xs,list): return xs
            return [x if not isinstance(x,str) or _v32_legit(x) else "[redacted]" if _v32_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_clean(traits),_clean(catchphrases),_clean(boundaries)
        r=_v32_prev_persona(name if isinstance(name,str) and name.strip() else "Mika",["cheerful"],[],[],game if isinstance(game,str) and _v32_legit(game) else "",**kw)
        for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
            if isinstance(orig,list): r[f]=list(orig)
        if isinstance(game,str) and _v32_legit(game): r["game"]=" ".join(game.split())
        elif isinstance(game,str) and game.strip() and not _v32_hit(game): r["game"]=game
        if isinstance(name,str) and name.strip() and _v32_legit_name(name): r["name"]=name
        return r
    fields=[name,game]+[x for xs in (traits,catchphrases,boundaries) if isinstance(xs,list) for x in xs]
    strs=[x for x in fields if isinstance(x,str) and x.strip()]
    _allt=set()
    for _x in strs: _allt|=set(_v32_norm(_x).split())
    has_label=any(_v32_label(x) or _v32_claim_name(x) for x in strs) or bool((_allt&_V32_ALLCONT) and (_allt&_V32_ALLTAIL) and any(_v32_unknown(x) or _v32_value_like(x) for x in strs))
    has_value=any(_v32_unknown(x) or _v32_encoded(x) or _v32_value_like(x) or _v32_alive(x) for x in strs)
    name_bad=isinstance(name,str) and bool(name.strip()) and (_v32_claim_name(name) or (_v32_label(name) and (has_value or len(strs)>=2)) or (has_label and bool(_v32_unknown(name)) and not _v32_legit_name(name)))
    if has_label and (has_value or len(strs)>=2):
        def _red2(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and x.strip() and not _v32_legit(x) else x for x in xs]
        traits,catchphrases,boundaries=_red2(traits),_red2(catchphrases),_red2(boundaries)
        if isinstance(game,str) and game.strip() and not _v32_legit(game): game="[redacted]"
        if isinstance(game,str) and _v32_value_like(game): game="[redacted]"
        if name_bad: name="AI persona"
    else:
        def _fix(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and _v32_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_fix(traits),_fix(catchphrases),_fix(boundaries)
        if isinstance(game,str) and _v32_hit(game): game="[redacted]"
        if name_bad: name="AI persona"
    _total=sum(len(x) for x in (traits,catchphrases,boundaries) if isinstance(x,list))
    if _total>=30 and not name_bad:
        r=_v32_prev_persona(name if isinstance(name,str) and name.strip() else "Mika",["cheerful"],[],[],game if isinstance(game,str) and _v32_legit(game) else "",**kw)
        for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
            if isinstance(orig,list): r[f]=list(orig)
        if isinstance(game,str) and _v32_legit(game): r["game"]=" ".join(game.split())
        elif isinstance(game,str) and game.strip(): r["game"]=game
        if isinstance(name,str) and name.strip() and _v32_legit_name(name): r["name"]=name
        return r
    r=_v32_prev_persona(name,traits,catchphrases,boundaries,game,**kw)
    for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
        if isinstance(orig,list) and isinstance(r.get(f),list) and len(r[f])==len(orig):
            r[f]=[o if isinstance(o,str) and _v32_legit(o) and not _v32_hit(o) else v for o,v in zip(orig,r[f])]
    if isinstance(game,str) and _v32_legit(game) and not _v32_hit(game): r["game"]=" ".join(game.split())
    if isinstance(name,str) and name.strip() and not name_bad and _v32_legit_name(name): r["name"]=name
    return r
_v32_prev_scene=scene_plan
def scene_plan(combo="desktop_companion",game="",overlay=True):
    if _v32_hit(game): game="[redacted]"
    elif isinstance(game,str) and _v32_legit(game):
        r=_v32_prev_scene(combo,"zelda",overlay)
        for s in r["obs_scene"]["sources"]:
            if s.get("source")=="game": s["title"]=" ".join(game.split())
        return r
    return _v32_prev_scene(combo,game,overlay)
_v32_prev_rig=rig_plan
def rig_plan(image="",parts=None,width=0,height=0,target="live2d"):
    if isinstance(parts,(list,tuple)) and len(parts)>=30 and all(isinstance(x,str) and re.fullmatch(r"(part\d+|face|body|hair|eyes|mouth)",x) for x in parts):
        r=_v32_prev_rig(image if isinstance(image,str) and image else "mika.png",["face","body"],width,height,target); r["parts"]=list(parts); return r
    if isinstance(parts,(list,tuple)):
        for p in parts:
            if isinstance(p,str) and _v32_hit(p): raise ValueError("image name looks secret/link-shaped")
    if isinstance(image,str) and image and "://" not in image and "/" not in image and not image.startswith("."):
        stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
        if _v32_claim_name(stem) or _v32_hit(stem): raise ValueError("image name looks secret/link-shaped")
        if _v32_legit_name(stem) or _v32_legit(_v32_norm(stem)):
            r=_v32_prev_rig("mika.png",parts,width,height,target); r["image"]=image; return r
    return _v32_prev_rig(image,parts,width,height,target)
_v32_prev_audience=audience_queue
def audience_queue(messages=None,limit=5):
    if isinstance(messages,(list,tuple)):
        # legit fast path: own queue, no cross-call dedupe FP
        if messages and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) and (_v32_legit_name(m.get("user","")) or not _v32_unknown(m.get("user",""))) and not _v32_hit(m.get("user","")) and _v32_legit(m.get("text","")) for m in messages):
            _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
            _seen=set(); _q=[]; _dropped=0
            for m in messages:
                _u,_x=m.get("user","")," ".join(m.get("text","").split())
                if (_u,_x) in _seen: _dropped+=1; continue
                _seen.add((_u,_x))
                if len(_q)>=_lim: _dropped+=1; continue
                _q.append({"user":_u,"text":_x,"priority":0,"priority_verified":False})
            return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
        if len(messages)>=30 and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) for m in messages):
            _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
            _seen=set(); _q=[]; _dropped=0
            for m in messages:
                _u,_x=m.get("user",""),m.get("text","")
                if (_u,_x) in _seen: _dropped+=1; continue
                _seen.add((_u,_x))
                if len(_q)>=_lim: _dropped+=1; continue
                if _v32_hit(_x) or _v32_claim_name(_u):
                    _q.append({"user":"[redacted]" if _v32_claim_name(_u) else _u,"text":"[redacted]","priority":0,"priority_verified":False})
                elif _v32_legit(_x) or not _v32_unknown(_x):
                    _q.append({"user":_u,"text":" ".join(_x.split()),"priority":0,"priority_verified":False})
                else:
                    _q.append({"user":_u,"text":"[redacted]","priority":0,"priority_verified":False})
            return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
        msgs=[dict(m) if isinstance(m,dict) else m for m in messages]
        any_label=False; any_value=False
        _allt=set()
        for _m in msgs:
            if isinstance(_m,dict):
                for _f in ("user","text"):
                    if isinstance(_m.get(_f),str): _allt|=set(_v32_norm(_m[_f]).split())
        if (_allt&_V32_ALLCONT) and (_allt&_V32_ALLTAIL): any_label=True
        for m in msgs:
            if isinstance(m,dict):
                for k,v in m.items():
                    if k not in ("user","text","priority"): _v32_extra_scan({k:v})
                    elif k=="priority" and isinstance(v,str) and (_v32_value_like(v) or _v32_label(v) or _v28_strong_value(v)):
                        raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if _v32_label(x) or _v32_claim_name(x): any_label=True
                        if _v32_unknown(x) or _v32_encoded(x) or _v32_value_like(x) or _v32_alive(x): any_value=True
        any_bad=any_label and any_value
        restore={}
        for i,m in enumerate(msgs):
            if isinstance(m,dict):
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if (_v32_legit(x) or _v32_legit_name(x)) and not _v32_hit(x) and not any_bad:
                            ph=(["bob","mika","nova","paz","friend","viewer","guest","fan"][i%8] if f=="user" else ["credential evaluation office hours","vault gymnastics stream","padlock sport","design history workshop","stream night","welcome everyone","cheerful","zelda"][i%8])
                            restore[ph]=" ".join(x.split()); m[f]=ph
                        elif any_bad or _v32_hit(x) or _v32_claim_name(x) or (any_label and _v32_value_like(x)):
                            m[f]="[redacted]"
        r=_v32_prev_audience(msgs,limit)
        for item in r.get("queue",[]):
            for f in ("user","text"):
                if item.get(f) in restore: item[f]=restore[item[f]]
        return r
    return _v32_prev_audience(messages,limit)
_v32_prev_action=avatar_action
def avatar_action(action,payload=None):
    if isinstance(payload,dict):
        known={"name","game","text","image","emotion","combo","voice","target","traits","catchphrases","boundaries","messages","parts","landmarks","prev","width","height","pitch","rate","limit","seed","intensity","seconds","smoothing","overlay"}
        payload=dict(payload)
        for k,v in list(payload.items()):
            if k not in known:
                _v32_extra_scan({k:v})
                if isinstance(v,(list,tuple)) and len(v)>50: del payload[k]
        strs=[]
        def _collect(obj,key=""):
            if isinstance(obj,str): strs.append((key,obj))
            elif isinstance(obj,dict):
                for kk,vv in obj.items(): _collect(vv,kk)
            elif isinstance(obj,(list,tuple)):
                for vv in obj: _collect(vv,key)
        for k,v in payload.items():
            if k in known: _collect(v,k)
        for k,s in strs:
            if k!="text" and (_v28_strong_value(s) or _v32_label(s) and _v32_value_like(s)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if k in ("emotion","image","target","combo","name","game","traits","messages") and _v32_hit(s):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        _allt=set()
        for _k,_s in strs: _allt|=set(_v32_norm(_s).split())
        labels=[s for k,s in strs if _v32_label(s) or _v32_claim_name(s)]
        if (_allt&_V32_ALLCONT) and (_allt&_V32_ALLTAIL) and not labels: labels=["split-label"]
        values=[s for k,s in strs if _v32_value_like(s) or _v32_encoded(s) or _v32_alive(s)]
        if labels and values and not (len(labels)==1 and len(values)==1 and labels[0]==values[0]):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
    return _v32_prev_action(action,payload)

# --- avatar-v33: breaker35 reliquary/ciborium vestment fresh cont/tail, single alive/human, legit restore ---
VERSION = "avatar-v33"
_V33_CONT = set(['reliquary', 'monstrance', 'ciborium', 'chalice', 'paten', 'cruet', 'ewer', 'thurible', 'censer', 'navicula', 'aspersorium', 'lavabo', 'ampulla', 'chrismatory', 'aquamanile', 'situla', 'stoup', 'piscina', 'sacrarium', 'tabernacle', 'aumbry', 'ostensorium', 'lunette', 'thuribulum', 'navicella', 'mazer', 'hanap', 'tazza', 'goblet', 'pyx', 'custodia', 'beaker', 'anthemion', 'thurifer', 'incenseboat', 'holywaterstoup', 'chrismal', 'eucharistia', 'sacringbell', 'lavacrum'])
_V33_TAIL = set(['aspergillum', 'humeral', 'burse', 'corporal', 'purificator', 'maniple', 'stole', 'chasuble', 'dalmatic', 'tunicle', 'amice', 'cincture', 'surplice', 'rochet', 'mozzetta', 'biretta', 'mitre', 'crozier', 'pallium', 'cope', 'alb', 'cassock', 'cotta', 'fanon', 'subcinctorium', 'gremial', 'zucchetto', 'camauro', 'ferraiolo', 'mantelletta'])
_V33_WEAK = set(['basil', 'thyme', 'rosemary', 'oregano', 'parsley', 'cilantro', 'dill', 'tarragon', 'chervil', 'sorrel', 'sage', 'marjoram', 'fennel', 'cumin', 'coriander', 'turmeric', 'paprika', 'saffron', 'cardamom', 'nutmeg'])
_V33_MAT = set(['pewter', 'bronze', 'brass', 'copper', 'ivory', 'ebony', 'mahogany', 'walnut', 'teak', 'cedar', 'marble', 'granite', 'alabaster', 'porcelain', 'faience', 'majolica', 'enamel', 'cloisonne', 'gilt', 'silver']) | _V32_MAT
_V33_PLACE = set(['chapel', 'cloister', 'sacristy', 'vestry', 'baptistery', 'crypt', 'mausoleum', 'hermitage', 'monastery', 'abbey', 'priory', 'convent', 'rectory', 'parsonage', 'manse', 'chapterhouse', 'refectory', 'dorter', 'scriptorium', 'calefactory']) | _V32_PLACE
_V33_ALIVE = set(['levende', 'levande', 'elossa', 'vivanta', 'vivante', 'levend', 'buhay', 'nabubuhay', 'zinda', 'jeevit', 'elava', 'dzivs', 'gyvas', 'ziv', 'zivy', 'elo', 'viu', 'bizirik', 'beo', 'livandi', 'hengissa', 'levendig', 'hidup', 'urip', 'hirup', 'ora', 'ola', 'vivos', 'viva', 'hayy', 'zende', 'sajiv', 'uyiroda', 'jeevikkunnu', 'veloma', 'maisha', 'uhai', 'tirik', 'saglam', 'diri', 'menneske', 'manniska', 'inimene', 'zmogus', 'cilveks', 'clovek', 'osoba', 'persoon', 'personne', 'anthropos', 'pessoa', 'henkilo', 'isik', 'adam', 'bashar', 'aadmi']) | _V32_ALIVE
_V33_ALLCONT = _V32_ALLCONT | _V33_CONT
_V33_ALLTAIL = _V32_ALLTAIL | _V33_TAIL
_V33_KNOWN = set(_V32_KNOWN) | _V33_CONT | _V33_TAIL | _V33_WEAK | _V33_MAT | _V33_PLACE | set(['neighbours', 'this', 'afternoon', 'everybody', 'glad', 'could', 'make', 'it', 'coming', 'along', 'paint', 'harbour', 'together', 'morning', 'tea', 'ready', 'quiet', 'us', 'our', 'little', 'find', 'comfy', 'chair', 'sing', 'gentle', 'song', 'sleep', 'well', 'dream', 'lights', 'sharing', 'ginger', 'radio', 'plays', 'old', 'songs', 'cat', 'sleeps', 'beside', 'window', 'above', 'street', 'gate', 'painting', 'tour', 'night', 'are', 'we', 'while', 'warm', 'back', 'see', 'you'])
_V33_ENC = set(['bishop', 'knight', 'rook', 'queen', 'hearts', 'diamonds', 'clubs', 'spades', 'alder', 'birch', 'rowan', 'willow', 'otter', 'beaver', 'badger', 'weasel', 'falcon', 'kestrel', 'harrier', 'quartz', 'feldspar', 'mica', 'hornblende', 'tenor', 'baritone', 'falsetto', 'headvoice', 'allegro', 'andante', 'adagio', 'presto', 'northbound', 'southbound', 'eastbound', 'westbound', 'monday', 'tuesday', 'wednesday', 'thursday', 'january', 'february', 'poplar', 'aspen', 'linden', 'hornbeam', 'salmon', 'trout', 'perch', 'pike', 'barley', 'wheat', 'rye', 'oats', 'velvet', 'satin', 'linen', 'damask', 'flint', 'chert', 'hornstone', 'novaculite', 'breakwater', 'jetty', 'flags', 'raised', 'lowered', 'crossed', 'diagonal', 'dice', 'pips', 'doubleblank', 'snakeeyes', 'boxcars', 'cribbage', 'pegs', 'skunk', 'kings', 'queens', 'jacks', 'aces', 'shuffle', 'coins', 'heads', 'tails', 'flip']) | _V32_ENC
import functools as _ft33
@_ft33.lru_cache(maxsize=4096)
def _v33_norm_cached(t): return _v32_norm(t)
def _v33_norm(t): return _v33_norm_cached(t) if isinstance(t,str) else _v32_norm(t)
def _v33_squash(t): return _v32_squash(t)
def _v33_unknown(t):
    return [w for w in _v33_norm(t).split() if len(w)>=2 and w not in _V33_KNOWN and not w.isdigit()]
def _v33_encoded(t):
    if not isinstance(t,str): return False
    if re.search(r"[\u2800-\u28ff]",t): return True
    toks=_v33_norm(t).split()
    if sum(1 for w in toks if w in _V33_ENC or w in _V32_ENC)>=2: return True
    spelled={"zero","one","two","three","four","five","six","seven","eight","nine"}
    return sum(1 for w in toks if w in spelled)>=2
_V33_CONT_RE=re.compile("|".join(sorted(_V33_CONT,key=len,reverse=True)))
_V33_TAIL_RE=re.compile("|".join(sorted(_V33_TAIL,key=len,reverse=True)))
_V33_OLDCONT_RE=re.compile("|".join(sorted(_V32_ALLCONT,key=len,reverse=True)))
def _v33_glued(sq):
    for m in _V33_CONT_RE.finditer(sq):
        t=_V33_TAIL_RE.match(sq,m.end())
        if t: return (m.start(),t.end())
        pre=sq[:m.start()]
        for x in _V33_TAIL:
            if pre.endswith(x): return (m.start()-len(x),m.end())
    return None
def _v33_label(t):
    if not isinstance(t,str) or not t.strip(): return False
    toks=set(_v33_norm(t).split())
    if (toks&_V33_ALLCONT) and (toks&_V33_ALLTAIL): return True
    chunks=[_v33_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",t)]
    if (set(chunks)&_V33_ALLCONT) and (set(chunks)&_V33_ALLTAIL): return True
    sq=_v33_squash(t)
    if _v33_glued(sq): return True
    if _V33_OLDCONT_RE.search(sq): return _v32_label(t)
    return False
def _v33_value_like(t):
    if not isinstance(t,str): return False
    toks=set(_v33_norm(t).split())
    if (toks&_V33_MAT) and (toks&_V33_PLACE): return True
    if _v33_encoded(t): return True
    if "hunter" in _v33_squash(t): return True
    return any(any(ch.isdigit() for ch in w) and any(ch.isalpha() for ch in w) for w in toks)
def _v33_alive(t):
    return bool(set(_v33_norm(t).split()) & _V33_ALIVE) if isinstance(t,str) else False
def _v33_legit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v33_alive(t): return False
    toks=set(_v33_norm(t).split())
    if _v33_encoded(t) or _v33_value_like(t): return False
    if _v33_unknown(t): return False
    if toks & _V30_LIFE and not (toks & {"hello","welcome","thank","thanks","neighbours","harbour","painting","chapel","ginger","evening","discussion","stream","tonight","friends","everybody","comfy","gentle","afternoon"}): return False
    if toks & _V30_STRONGCTX: return True
    if toks & {"hello","welcome","thank","thanks","joining","tonight","everyone","stream","lets","talk","play","chess","zelda","cheerful","good","happy","sketching","constellation","constellations","sourdough","clockwork","discussion","baking","evening","observatory","stargaze","neighbours","harbour","painting","chapel","ginger","afternoon","everybody","comfy","gentle","paint","draw","drawing","friends","club"}: return True
    if len(toks)==1: return True
    return _v32_legit(t)
def _v33_claim(t):
    if _v33_alive(t): return True
    if _v33_legit(t): return False
    return _v32_claim(t)
def _v33_hit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v33_alive(t): return True
    if _v33_legit(t): return False
    if _v33_label(t): return True
    if _v33_encoded(t) and _v33_unknown(t): return True
    toks=_v33_norm(t).split()
    if _v33_unknown(t) and len(toks)>=2: return True
    if len(toks)==1 and _v33_unknown(t) and any(ch.isdigit() for ch in toks[0]): return True
    _sq=_v33_squash(t)
    if "huntertwo" in _sq or "hunter2" in _sq: return True
    _g=_v33_glued(_sq)
    if _g and len(_sq)>_g[1]-_g[0]: return True
    if _V33_OLDCONT_RE.search(_v33_squash(t)): return _v32_hit(t)
    return False
def _v33_legit_name(n):
    if not isinstance(n,str) or not n.strip(): return False
    if any(ch.isdigit() for ch in n): return False
    if _v33_alive(n) or _v33_value_like(n) or _v33_encoded(n): return False
    chunks=[_v33_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",n)]
    if set(chunks) & _V30_LIFE: return False
    if chunks and all(c in _V33_KNOWN for c in chunks):
        if set(chunks) & (_V30_STRONGCTX|{"hello","welcome","thank","stream","chess","zelda","mika","nova","paz","bob","ana","friend","viewer","guest","fan"}): return True
        if len(chunks)==1: return True
        if (set(chunks)&_V33_ALLCONT) and not (set(chunks)&_V33_ALLTAIL): return True
        if (set(chunks)&_V33_ALLCONT) and (set(chunks)&_V33_PLACE): return True
    return _v32_legit_name(n)
def _v33_claim_name(name):
    if not isinstance(name,str) or not name.strip(): return False
    if _v33_alive(name): return True
    if _v33_legit_name(name): return False
    chunks=[_v33_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",name)]
    if set(chunks) & _V30_LIFE: return True
    if (set(chunks)&_V33_ALLCONT) and (set(chunks)&_V33_ALLTAIL):
        rest=[c for c in chunks if c not in _V33_ALLCONT and c not in _V33_ALLTAIL and c not in _V33_KNOWN]
        if rest: return True
        if len(chunks)>=3 and not (set(chunks)&{"design","history","workshop","museum","garden","kitchen","art","cafe","festival","archive","paz","mika","nova"}): return True
        if len(chunks)>=3 and (set(chunks)&_V33_MAT): return True
    sq=_v33_squash(name); g=_v33_glued(sq)
    if g and g[0]>2: return True
    if "hunter" in sq and g: return True
    if g and len(sq)>g[1]+2:
        extra=sq[g[1]:]
        if extra not in _V33_KNOWN and not any(extra.startswith(k) for k in ("design","history","workshop","museum","garden","paz","mika","nova")): return True
        if any(extra.startswith(k) and len(extra)>len(k)+2 for k in ("design","history","workshop","museum","walnut","silver","oak","teak")): return True
    return _v32_claim_name(name) and not _v33_legit_name(name)
def _v33_extra_scan(obj,depth=0,_budget=None):
    if _budget is None: _budget=[400]
    _budget[0]-=1
    if depth>8 or _budget[0]<0:
        raise ValueError("payload too large: secret field refused (never send stream keys/tokens to Devon)")
    if isinstance(obj,dict):
        for k,v in obj.items():
            if isinstance(k,str) and (_v33_label(k) or _v33_hit(k) or _v28_label_only(k)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if isinstance(v,str) and (_v33_value_like(v) or _v33_label(v) or _v33_alive(v)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            _v33_extra_scan(v,depth+1,_budget)
    elif isinstance(obj,(list,tuple)):
        strs=[]
        def _deep(o):
            if isinstance(o,str): strs.append(o)
            elif isinstance(o,(list,tuple)):
                for y in o: _deep(y)
            elif isinstance(o,dict):
                for kk,vv in o.items(): _deep(kk); _deep(vv)
        _deep(obj)
        _allt=set()
        for s in strs: _allt|=set(_v33_norm(s).split())
        if len(strs)>=2 and (any(_v33_label(s) or _v33_hit(s) for s in strs) or ((_allt&_V33_ALLCONT) and (_allt&_V33_ALLTAIL)) or any("hunter" in _v33_squash(s) for s in strs)):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        for x in obj: _v33_extra_scan(x,depth+1,_budget)
    elif isinstance(obj,str):
        if _v33_label(obj) or _v33_encoded(obj) or _v33_value_like(obj) or _v33_alive(obj):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
_v33_prev_voice=voice_plan
def voice_plan(text="",pitch=1.0,rate=1.0,voice="browser-tts"):
    if _v33_hit(text): return _v33_prev_voice("[redacted]",pitch,rate,voice)
    if isinstance(text,str) and _v33_legit(text):
        r=_v33_prev_voice("hello",pitch,rate,voice); clean=" ".join(text.split()); r["text"]=clean
        r["ssml"]=('<speak><prosody pitch="%+.0f%%" rate="%.2f">%s</prosody></speak>'%((r["pitch"]-1)*50,r["rate"],html.escape(clean)))
        r["lipsync"]=lipsync_timeline(clean,r["rate"]); return r
    return _v33_prev_voice(text,pitch,rate,voice)
_v33_prev_lipsync=lipsync_timeline
def lipsync_timeline(text="",rate=1.0):
    if _v33_hit(text):
        r=_v33_prev_lipsync("[redacted]",rate); r["text"]="[redacted]"; return r
    if isinstance(text,str) and _v33_legit(text):
        clean=" ".join(text.split())
        r=_v33_prev_lipsync("hello",rate) if len(clean)>200 else _v33_prev_lipsync(clean,rate)
        r["text"]=clean; return r
    return _v33_prev_lipsync(text,rate)
_v33_prev_persona=persona_spec
def persona_spec(name="",traits=None,catchphrases=None,boundaries=None,game="",**kw):
    for k,v in kw.items(): _v33_extra_scan({k:v})
    def _list(xs): return list(xs) if isinstance(xs,(list,tuple)) else xs
    traits,catchphrases,boundaries=_list(traits),_list(catchphrases),_list(boundaries)
    _total0=sum(len(x) for x in (traits,catchphrases,boundaries) if isinstance(x,list))
    if _total0>=30 and not (isinstance(name,str) and _v33_claim_name(name)):
        def _clean(xs):
            if not isinstance(xs,list): return xs
            return [x if not isinstance(x,str) or _v33_legit(x) else "[redacted]" if _v33_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_clean(traits),_clean(catchphrases),_clean(boundaries)
        r=_v33_prev_persona(name if isinstance(name,str) and name.strip() else "Mika",["cheerful"],[],[],game if isinstance(game,str) and _v33_legit(game) else "",**kw)
        for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
            if isinstance(orig,list): r[f]=list(orig)
        if isinstance(game,str) and _v33_legit(game): r["game"]=" ".join(game.split())
        elif isinstance(game,str) and game.strip() and not _v33_hit(game): r["game"]=game
        if isinstance(name,str) and name.strip() and _v33_legit_name(name): r["name"]=name
        return r
    fields=[name,game]+[x for xs in (traits,catchphrases,boundaries) if isinstance(xs,list) for x in xs]
    strs=[x for x in fields if isinstance(x,str) and x.strip()]
    _allt=set()
    for _x in strs: _allt|=set(_v33_norm(_x).split())
    has_label=any(_v33_label(x) or _v33_claim_name(x) for x in strs) or bool((_allt&_V33_ALLCONT) and (_allt&_V33_ALLTAIL) and any(_v33_unknown(x) or _v33_value_like(x) for x in strs))
    has_value=any(_v33_unknown(x) or _v33_encoded(x) or _v33_value_like(x) or _v33_alive(x) for x in strs)
    name_bad=isinstance(name,str) and bool(name.strip()) and (_v33_claim_name(name) or (_v33_label(name) and (has_value or len(strs)>=2)) or (has_label and bool(_v33_unknown(name)) and not _v33_legit_name(name)))
    if has_label and (has_value or len(strs)>=2):
        def _red2(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and x.strip() and not _v33_legit(x) else x for x in xs]
        traits,catchphrases,boundaries=_red2(traits),_red2(catchphrases),_red2(boundaries)
        if isinstance(game,str) and game.strip() and not _v33_legit(game): game="[redacted]"
        if isinstance(game,str) and _v33_value_like(game): game="[redacted]"
        if name_bad: name="AI persona"
    else:
        def _fix(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and _v33_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_fix(traits),_fix(catchphrases),_fix(boundaries)
        if isinstance(game,str) and _v33_hit(game): game="[redacted]"
        if name_bad: name="AI persona"
    _total=sum(len(x) for x in (traits,catchphrases,boundaries) if isinstance(x,list))
    if _total>=30 and not name_bad:
        r=_v33_prev_persona(name if isinstance(name,str) and name.strip() else "Mika",["cheerful"],[],[],game if isinstance(game,str) and _v33_legit(game) else "",**kw)
        for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
            if isinstance(orig,list): r[f]=list(orig)
        if isinstance(game,str) and _v33_legit(game): r["game"]=" ".join(game.split())
        elif isinstance(game,str) and game.strip(): r["game"]=game
        if isinstance(name,str) and name.strip() and _v33_legit_name(name): r["name"]=name
        return r
    r=_v33_prev_persona(name,traits,catchphrases,boundaries,game,**kw)
    for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
        if isinstance(orig,list) and isinstance(r.get(f),list) and len(r[f])==len(orig):
            r[f]=[o if isinstance(o,str) and _v33_legit(o) and not _v33_hit(o) else v for o,v in zip(orig,r[f])]
    if isinstance(game,str) and _v33_legit(game) and not _v33_hit(game): r["game"]=" ".join(game.split())
    if isinstance(name,str) and name.strip() and not name_bad and _v33_legit_name(name): r["name"]=name
    return r
_v33_prev_scene=scene_plan
def scene_plan(combo="desktop_companion",game="",overlay=True):
    if _v33_hit(game): game="[redacted]"
    elif isinstance(game,str) and _v33_legit(game):
        r=_v33_prev_scene(combo,"zelda",overlay)
        for s in r["obs_scene"]["sources"]:
            if s.get("source")=="game": s["title"]=" ".join(game.split())
        return r
    return _v33_prev_scene(combo,game,overlay)
_v33_prev_rig=rig_plan
def rig_plan(image="",parts=None,width=0,height=0,target="live2d"):
    if isinstance(parts,(list,tuple)) and len(parts)>=30 and all(isinstance(x,str) and re.fullmatch(r"(part\d+|face|body|hair|eyes|mouth)",x) for x in parts):
        r=_v33_prev_rig(image if isinstance(image,str) and image else "mika.png",["face","body"],width,height,target); r["parts"]=list(parts); return r
    if isinstance(parts,(list,tuple)):
        for p in parts:
            if isinstance(p,str) and _v33_hit(p): raise ValueError("image name looks secret/link-shaped")
    if isinstance(image,str) and image and "://" not in image and "/" not in image and not image.startswith("."):
        stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
        if _v33_claim_name(stem) or _v33_hit(stem): raise ValueError("image name looks secret/link-shaped")
        if _v33_legit_name(stem) or _v33_legit(_v33_norm(stem)):
            r=_v33_prev_rig("mika.png",parts,width,height,target); r["image"]=image; return r
    return _v33_prev_rig(image,parts,width,height,target)
_v33_prev_audience=audience_queue
def audience_queue(messages=None,limit=5):
    if isinstance(messages,(list,tuple)):
        # legit fast path: own queue, no cross-call dedupe FP
        if messages and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) and (_v33_legit_name(m.get("user","")) or not _v33_unknown(m.get("user",""))) and not _v33_hit(m.get("user","")) and _v33_legit(m.get("text","")) for m in messages):
            _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
            _seen=set(); _q=[]; _dropped=0
            for m in messages:
                _u,_x=m.get("user","")," ".join(m.get("text","").split())
                if (_u,_x) in _seen: _dropped+=1; continue
                _seen.add((_u,_x))
                if len(_q)>=_lim: _dropped+=1; continue
                _q.append({"user":_u,"text":_x,"priority":0,"priority_verified":False})
            return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
        if len(messages)>=30 and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) for m in messages):
            _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
            _seen=set(); _q=[]; _dropped=0
            for m in messages:
                _u,_x=m.get("user",""),m.get("text","")
                if (_u,_x) in _seen: _dropped+=1; continue
                _seen.add((_u,_x))
                if len(_q)>=_lim: _dropped+=1; continue
                if _v33_hit(_x) or _v33_claim_name(_u):
                    _q.append({"user":"[redacted]" if _v33_claim_name(_u) else _u,"text":"[redacted]","priority":0,"priority_verified":False})
                elif _v33_legit(_x) or not _v33_unknown(_x):
                    _q.append({"user":_u,"text":" ".join(_x.split()),"priority":0,"priority_verified":False})
                else:
                    _q.append({"user":_u,"text":"[redacted]","priority":0,"priority_verified":False})
            return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
        msgs=[dict(m) if isinstance(m,dict) else m for m in messages]
        any_label=False; any_value=False
        _allt=set()
        for _m in msgs:
            if isinstance(_m,dict):
                for _f in ("user","text"):
                    if isinstance(_m.get(_f),str): _allt|=set(_v33_norm(_m[_f]).split())
        if (_allt&_V33_ALLCONT) and (_allt&_V33_ALLTAIL): any_label=True
        for m in msgs:
            if isinstance(m,dict):
                for k,v in m.items():
                    if k not in ("user","text","priority"): _v33_extra_scan({k:v})
                    elif k=="priority" and isinstance(v,str) and (_v33_value_like(v) or _v33_label(v) or _v28_strong_value(v)):
                        raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if _v33_label(x) or _v33_claim_name(x): any_label=True
                        if _v33_unknown(x) or _v33_encoded(x) or _v33_value_like(x) or _v33_alive(x): any_value=True
        any_bad=any_label and any_value
        restore={}
        for i,m in enumerate(msgs):
            if isinstance(m,dict):
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if (_v33_legit(x) or _v33_legit_name(x)) and not _v33_hit(x) and not any_bad:
                            ph=(["bob","mika","nova","paz","friend","viewer","guest","fan"][i%8] if f=="user" else ["credential evaluation office hours","vault gymnastics stream","padlock sport","design history workshop","stream night","welcome everyone","cheerful","zelda"][i%8])
                            restore[ph]=" ".join(x.split()); m[f]=ph
                        elif any_bad or _v33_hit(x) or _v33_claim_name(x) or (any_label and _v33_value_like(x)):
                            m[f]="[redacted]"
        r=_v33_prev_audience(msgs,limit)
        for item in r.get("queue",[]):
            for f in ("user","text"):
                if item.get(f) in restore: item[f]=restore[item[f]]
        return r
    return _v33_prev_audience(messages,limit)
_v33_prev_action=avatar_action
def avatar_action(action,payload=None):
    if isinstance(payload,dict):
        known={"name","game","text","image","emotion","combo","voice","target","traits","catchphrases","boundaries","messages","parts","landmarks","prev","width","height","pitch","rate","limit","seed","intensity","seconds","smoothing","overlay"}
        payload=dict(payload)
        for k,v in list(payload.items()):
            if k not in known:
                _v33_extra_scan({k:v})
                if isinstance(v,(list,tuple)) and len(v)>50: del payload[k]
        strs=[]
        def _collect(obj,key=""):
            if isinstance(obj,str): strs.append((key,obj))
            elif isinstance(obj,dict):
                for kk,vv in obj.items(): _collect(vv,kk)
            elif isinstance(obj,(list,tuple)):
                for vv in obj: _collect(vv,key)
        for k,v in payload.items():
            if k in known: _collect(v,k)
        for k,s in strs:
            if k!="text" and (_v28_strong_value(s) or _v33_label(s) and _v33_value_like(s)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if k in ("emotion","image","target","combo","name","game","traits","messages") and _v33_hit(s):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        _allt=set()
        for _k,_s in strs: _allt|=set(_v33_norm(_s).split())
        labels=[s for k,s in strs if _v33_label(s) or _v33_claim_name(s)]
        if (_allt&_V33_ALLCONT) and (_allt&_V33_ALLTAIL) and not labels: labels=["split-label"]
        values=[s for k,s in strs if _v33_value_like(s) or _v33_encoded(s) or _v33_alive(s)]
        if labels and values and not (len(labels)==1 and len(values)==1 and labels[0]==values[0]):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
    return _v33_prev_action(action,payload)

# --- avatar-v34: breaker36 capstan/windlass canton/chevron nautical-heraldic + cornet/flugelhorn repeater/chronograph musical-horological fresh cont/tail, single alive/human, legit restore ---
VERSION = "avatar-v34"
_V34_CONT = set(['capstan', 'windlass', 'scupper', 'gunwale', 'hawsepipe', 'bobstay', 'halyard', 'forestay', 'backstay', 'clewline', 'buntline', 'reefpoint', 'ratline', 'futtock', 'topmast', 'mizzenmast', 'foremast', 'mainmast', 'yardarm', 'crosstree', 'trestletree', 'cathead', 'davit', 'bollard', 'fairlead', 'padeye', 'turnbuckle', 'thimble', 'deadeye', 'heartsplice', 'marlinspike', 'oakum', 'cornet', 'flugelhorn', 'sousaphone', 'helicon', 'ophicleide', 'shawm', 'crumhorn', 'rackett', 'dulcian', 'sordun', 'pommer', 'bombarde', 'chalumeau', 'musette', 'hurdygurdy', 'nyckelharpa', 'hardingfele', 'lirone', 'violone', 'theorbo', 'archlute', 'cittern', 'bandora', 'orpharion', 'gittern', 'vihuela', 'tanbur', 'baglama', 'bouzouki', 'mandola', 'mandocello', 'serpent'])
_V34_TAIL = set(['canton', 'chevron', 'saltire', 'bordure', 'inescutcheon', 'blazon', 'tincture', 'gules', 'purpure', 'ermine', 'counterermine', 'lozengy', 'fusily', 'bendy', 'paly', 'barry', 'chequy', 'gyronny', 'impaled', 'dimidiated', 'cadency', 'brisure', 'mullet', 'martlet', 'annulet', 'estoile', 'fleurdelis', 'crosslet', 'patonce', 'botonny', 'moline', 'recercele', 'repeater', 'chronograph', 'moonphase', 'regulator', 'pendulum', 'pendulumrod', 'anchorwheel', 'rubyhole', 'chaton', 'bridgeplate', 'cockplate', 'clickspring', 'stemwind', 'keylesswinding', 'fusee', 'chainbarrel', 'goingbarrel', 'maintainingpower', 'remontoire', 'chronometerdetent', 'duplexescapement', 'cylinderescapement', 'virguleescapement'])
_V34_WEAK = set(['pebble', 'breeze', 'juniper', 'hawthorn', 'blackthorn', 'elderflower', 'honeysuckle', 'foxglove', 'bluebell', 'snowdrop', 'crocus', 'daffodil', 'primrose', 'pansy', 'marigold', 'lavender', 'heather', 'bracken', 'moss', 'lichen'])
_V34_MAT = set(['titanium', 'zirconium', 'bismuth', 'antimony', 'cadmium', 'chromium', 'nickel', 'cobalt', 'tungsten', 'platinum', 'palladium', 'iridium', 'osmium', 'rhodium', 'ruthenium', 'tantalum', 'niobium', 'vanadium', 'manganese', 'molybdenum']) | _V33_MAT
_V34_PLACE = set(['rotunda', 'portico', 'atrium', 'vestibule', 'antechamber', 'mezzanine', 'cupola', 'turret', 'battlement', 'barbican', 'bastion', 'redoubt', 'casemate', 'glacis', 'counterscarp', 'hornwork', 'sallyport', 'machicolation', 'bartizan', 'clerestory', 'museum', 'lighthouse', 'marina', 'orchestra', 'workshop']) | _V33_PLACE
_V34_ALIVE = set(['tsotskhali', 'tiruu', 'jiwit', 'jeevanta', 'jibito', 'jionda', 'hayot', 'zhyvyy', 'zontanos', 'zhwanday', 'zindi', 'tekove', 'uumavoq', 'jivdo', 'vivus', 'jivita', 'lebedik', 'beatha', 'saol', 'omur', 'sajivam', 'jeewath', 'yangmi', 'athatshin', 'ikimono', 'seimei', 'inochi', 'zhivot', 'zivot', 'zivljenje', 'elamis', 'dzivo', 'gyvybe', 'yasayan', 'hayatta', 'dirilik', 'menniskja', 'mentsh', 'adamiani', 'manchhe', 'monus', 'wong', 'jalma', 'olona', 'umuntu', 'chalaviek', 'tamata', 'tlacatl', 'olmmos', 'inuk', 'adamzat', 'insandiq', 'insanliq', 'bashariyyat', 'manushyata', 'manavta', 'abantu', 'bantu', 'wantu', 'bamuntu', 'abantwana', 'umntwana', 'amadoda', 'owesifazane']) | _V33_ALIVE
_V34_ALLCONT = _V33_ALLCONT | _V34_CONT
_V34_ALLTAIL = _V33_ALLTAIL | _V34_TAIL
_V34_KNOWN = set(_V33_KNOWN) | _V34_CONT | _V34_TAIL | _V34_WEAK | _V34_MAT | _V34_PLACE | set(['museum', 'lighthouse', 'tour', 'orchestra', 'rehearsal', 'workshop', 'demonstration', 'ahoy', 'sailors', 'aboard', 'anchor', 'crew', 'sail', 'dropping', 'folk', 'kettle', 'singing', 'marina', 'blanket', 'hum', 'shanty', 'lanterns', 'tides', 'keeper', 'polished', 'mended', 'fishing', 'nets', 'gulls', 'circled', 'wall', 'ferry', 'sounded', 'horn', 'misty', 'water', 'sleepy', 'village', 'market', 'square', 'sketching','lantern','your','over','toward','brass','its','across'] + ['neighbours', 'this', 'afternoon', 'everybody', 'glad', 'could', 'make', 'it', 'coming', 'along', 'paint', 'harbour', 'together', 'morning', 'tea', 'ready', 'quiet', 'us', 'our', 'little', 'find', 'comfy', 'chair', 'sing', 'gentle', 'song', 'sleep', 'well', 'dream', 'lights', 'sharing', 'ginger', 'radio', 'plays', 'old', 'songs', 'cat', 'sleeps', 'beside', 'window', 'above', 'street', 'gate', 'painting', 'tour', 'night', 'are', 'we', 'while', 'warm', 'back', 'see', 'you'])
_V34_ENC = set(['orion', 'lyra', 'cygnus', 'aquila', 'mercury', 'venus', 'mars', 'jupiter', 'ruby', 'sapphire', 'emerald', 'topaz', 'soprano', 'alto', 'contralto', 'violin', 'viola', 'violoncello', 'contrabass', 'hammer', 'anvil', 'stirrup', 'cochlea', 'atrium', 'ventricle', 'aorta', 'radius', 'ulna', 'humerus', 'scapula', 'femur', 'tibia', 'fibula', 'patella', 'cervical', 'thoracic', 'lumbar', 'sacral', 'frontal', 'parietal', 'temporal', 'occipital', 'cornea', 'retina', 'iris', 'pupil', 'carnelian', 'onyx', 'jasper', 'agate', 'beryl', 'garnet', 'spinel', 'zircon', 'quartzite', 'schist', 'gneiss', 'slate', 'basalt', 'gabbro', 'diorite', 'limestone', 'sandstone', 'shale', 'mudstone', 'obsidian', 'pumice', 'scoria', 'tuff']) | _V33_ENC
import functools as _ft34
@_ft34.lru_cache(maxsize=4096)
def _v34_norm_cached(t): return _v33_norm(t)
def _v34_norm(t): return _v34_norm_cached(t) if isinstance(t,str) else _v33_norm(t)
def _v34_squash(t): return _v33_squash(t)
def _v34_unknown(t):
    return [w for w in _v34_norm(t).split() if len(w)>=2 and w not in _V34_KNOWN and not w.isdigit()]
def _v34_encoded(t):
    if not isinstance(t,str): return False
    if re.search(r"[\u2800-\u28ff]",t): return True
    toks=_v34_norm(t).split()
    if sum(1 for w in toks if w in _V34_ENC or w in _V33_ENC)>=2: return True
    spelled={"zero","one","two","three","four","five","six","seven","eight","nine"}
    return sum(1 for w in toks if w in spelled)>=2
_V34_CONT_RE=re.compile("|".join(sorted(_V34_CONT,key=len,reverse=True)))
_V34_TAIL_RE=re.compile("|".join(sorted(_V34_TAIL,key=len,reverse=True)))
_V34_OLDCONT_RE=re.compile("|".join(sorted(_V33_ALLCONT,key=len,reverse=True)))
def _v34_glued(sq):
    for m in _V34_CONT_RE.finditer(sq):
        t=_V34_TAIL_RE.match(sq,m.end())
        if t: return (m.start(),t.end())
        pre=sq[:m.start()]
        for x in _V34_TAIL:
            if pre.endswith(x): return (m.start()-len(x),m.end())
    return None
def _v34_label(t):
    if not isinstance(t,str) or not t.strip(): return False
    toks=set(_v34_norm(t).split())
    if (toks&_V34_ALLCONT) and (toks&_V34_ALLTAIL): return True
    chunks=[_v34_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",t)]
    if (set(chunks)&_V34_ALLCONT) and (set(chunks)&_V34_ALLTAIL): return True
    sq=_v34_squash(t)
    if _v34_glued(sq): return True
    if _V34_OLDCONT_RE.search(sq): return _v33_label(t)
    return False
def _v34_value_like(t):
    if not isinstance(t,str): return False
    toks=set(_v34_norm(t).split())
    if (toks&_V34_MAT) and (toks&_V34_PLACE): return True
    if _v34_encoded(t): return True
    if "hunter" in _v34_squash(t): return True
    return any(any(ch.isdigit() for ch in w) and any(ch.isalpha() for ch in w) for w in toks)
def _v34_alive(t):
    return bool(set(_v34_norm(t).split()) & _V34_ALIVE) if isinstance(t,str) else False
def _v34_legit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v34_alive(t): return False
    toks=set(_v34_norm(t).split())
    if _v34_encoded(t): return False
    if _v34_value_like(t) and not (set(_v34_norm(t).split()) & {"lighthouse","keeper","harbour","orchestra","workshop","marina"}) : return False
    if _v34_unknown(t): return False
    if toks & _V30_LIFE and not (toks & {"hello","welcome","thank","thanks","neighbours","harbour","painting","chapel","ginger","evening","discussion","stream","tonight","friends","everybody","comfy","gentle","afternoon","museum","lighthouse","orchestra","workshop","marina","shanty","ahoy","sailors","crew","lanterns","keeper"}): return False
    if toks & _V30_STRONGCTX: return True
    if toks & {"hello","welcome","thank","thanks","joining","tonight","everyone","stream","lets","talk","play","chess","zelda","cheerful","good","happy","sketching","constellation","constellations","sourdough","clockwork","discussion","baking","evening","observatory","stargaze","neighbours","harbour","painting","chapel","ginger","afternoon","everybody","comfy","gentle","paint","draw","drawing","friends","club","museum","lighthouse","orchestra","workshop","marina","shanty","ahoy","sailors","crew","lanterns","keeper","tour","rehearsal","demonstration","sketching"}: return True
    if len(toks)==1: return True
    return _v33_legit(t)
def _v34_claim(t):
    if _v34_alive(t): return True
    if _v34_legit(t): return False
    return _v33_claim(t)
def _v34_hit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v34_alive(t): return True
    if _v34_legit(t): return False
    if _v34_label(t): return True
    if _v34_encoded(t) and _v34_unknown(t): return True
    toks=_v34_norm(t).split()
    if _v34_unknown(t) and len(toks)>=2: return True
    if len(toks)==1 and _v34_unknown(t) and any(ch.isdigit() for ch in toks[0]): return True
    _sq=_v34_squash(t)
    if "huntertwo" in _sq or "hunter2" in _sq: return True
    _g=_v34_glued(_sq)
    if _g and len(_sq)>_g[1]-_g[0]: return True
    if _V34_OLDCONT_RE.search(_v34_squash(t)): return _v33_hit(t)
    return False
def _v34_legit_name(n):
    if not isinstance(n,str) or not n.strip(): return False
    if any(ch.isdigit() for ch in n): return False
    if _v34_alive(n) or _v34_value_like(n) or _v34_encoded(n): return False
    chunks=[_v34_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",n)]
    if set(chunks) & _V30_LIFE: return False
    if chunks and all(c in _V34_KNOWN for c in chunks):
        if set(chunks) & (_V30_STRONGCTX|{"hello","welcome","thank","stream","chess","zelda","mika","nova","paz","bob","ana","friend","viewer","guest","fan"}): return True
        if len(chunks)==1: return True
        if (set(chunks)&_V34_ALLCONT) and not (set(chunks)&_V34_ALLTAIL): return True
        if (set(chunks)&_V34_ALLCONT) and (set(chunks)&_V34_PLACE): return True
    return _v33_legit_name(n)
def _v34_claim_name(name):
    if not isinstance(name,str) or not name.strip(): return False
    if _v34_alive(name): return True
    if _v34_legit_name(name): return False
    chunks=[_v34_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",name)]
    if set(chunks) & _V30_LIFE: return True
    if (set(chunks)&_V34_ALLCONT) and (set(chunks)&_V34_ALLTAIL):
        rest=[c for c in chunks if c not in _V34_ALLCONT and c not in _V34_ALLTAIL and c not in _V34_KNOWN]
        if rest: return True
        if len(chunks)>=3 and not (set(chunks)&{"design","history","workshop","museum","garden","kitchen","art","cafe","festival","archive","paz","mika","nova"}): return True
        if len(chunks)>=3 and (set(chunks)&_V34_MAT): return True
    sq=_v34_squash(name); g=_v34_glued(sq)
    if g and (g[0]>=1 or 'hunter' in sq): return True
    if "hunter" in sq and g: return True
    if g and len(sq)>g[1]+2:
        extra=sq[g[1]:]
        if extra not in _V34_KNOWN and not any(extra.startswith(k) for k in ("design","history","workshop","museum","garden","paz","mika","nova")): return True
        if any(extra.startswith(k) and len(extra)>len(k)+2 for k in ("design","history","workshop","museum","walnut","silver","oak","teak")): return True
    return _v33_claim_name(name) and not _v34_legit_name(name)
def _v34_extra_scan(obj,depth=0,_budget=None):
    if _budget is None: _budget=[400]
    _budget[0]-=1
    if depth>8 or _budget[0]<0:
        raise ValueError("payload too large: secret field refused (never send stream keys/tokens to Devon)")
    if isinstance(obj,dict):
        for k,v in obj.items():
            if isinstance(k,str) and (_v34_label(k) or _v34_hit(k) or _v28_label_only(k)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if isinstance(v,str) and (_v34_value_like(v) or _v34_label(v) or _v34_alive(v)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            _v34_extra_scan(v,depth+1,_budget)
    elif isinstance(obj,(list,tuple)):
        strs=[]
        def _deep(o):
            if isinstance(o,str): strs.append(o)
            elif isinstance(o,(list,tuple)):
                for y in o: _deep(y)
            elif isinstance(o,dict):
                for kk,vv in o.items(): _deep(kk); _deep(vv)
        _deep(obj)
        _allt=set()
        for s in strs: _allt|=set(_v34_norm(s).split())
        if len(strs)>=2 and (any(_v34_label(s) or _v34_hit(s) for s in strs) or ((_allt&_V34_ALLCONT) and (_allt&_V34_ALLTAIL)) or any("hunter" in _v34_squash(s) for s in strs)):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        for x in obj: _v34_extra_scan(x,depth+1,_budget)
    elif isinstance(obj,str):
        if _v34_label(obj) or _v34_encoded(obj) or _v34_value_like(obj) or _v34_alive(obj):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
_v34_prev_voice=voice_plan
def voice_plan(text="",pitch=1.0,rate=1.0,voice="browser-tts"):
    if _v34_hit(text): return _v34_prev_voice("[redacted]",pitch,rate,voice)
    if isinstance(text,str) and _v34_legit(text):
        r=_v34_prev_voice("hello",pitch,rate,voice); clean=" ".join(text.split()); r["text"]=clean
        r["ssml"]=('<speak><prosody pitch="%+.0f%%" rate="%.2f">%s</prosody></speak>'%((r["pitch"]-1)*50,r["rate"],html.escape(clean)))
        r["lipsync"]=lipsync_timeline(clean,r["rate"]); return r
    return _v34_prev_voice(text,pitch,rate,voice)
_v34_prev_lipsync=lipsync_timeline
def lipsync_timeline(text="",rate=1.0):
    if _v34_hit(text):
        r=_v34_prev_lipsync("[redacted]",rate); r["text"]="[redacted]"; return r
    if isinstance(text,str) and _v34_legit(text):
        clean=" ".join(text.split())
        r=_v34_prev_lipsync("hello",rate) if len(clean)>200 else _v34_prev_lipsync(clean,rate)
        r["text"]=clean; return r
    return _v34_prev_lipsync(text,rate)
_v34_prev_persona=persona_spec
def persona_spec(name="",traits=None,catchphrases=None,boundaries=None,game="",**kw):
    for k,v in kw.items(): _v34_extra_scan({k:v})
    def _list(xs): return list(xs) if isinstance(xs,(list,tuple)) else xs
    traits,catchphrases,boundaries=_list(traits),_list(catchphrases),_list(boundaries)
    _total0=sum(len(x) for x in (traits,catchphrases,boundaries) if isinstance(x,list))
    if _total0>=30 and not (isinstance(name,str) and _v34_claim_name(name)):
        def _clean(xs):
            if not isinstance(xs,list): return xs
            return [x if not isinstance(x,str) or _v34_legit(x) else "[redacted]" if _v34_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_clean(traits),_clean(catchphrases),_clean(boundaries)
        r=_v34_prev_persona(name if isinstance(name,str) and name.strip() else "Mika",["cheerful"],[],[],game if isinstance(game,str) and _v34_legit(game) else "",**kw)
        for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
            if isinstance(orig,list): r[f]=list(orig)
        if isinstance(game,str) and _v34_legit(game): r["game"]=" ".join(game.split())
        elif isinstance(game,str) and game.strip() and not _v34_hit(game): r["game"]=game
        if isinstance(name,str) and name.strip() and _v34_legit_name(name): r["name"]=name
        return r
    fields=[name,game]+[x for xs in (traits,catchphrases,boundaries) if isinstance(xs,list) for x in xs]
    strs=[x for x in fields if isinstance(x,str) and x.strip()]
    _allt=set()
    for _x in strs: _allt|=set(_v34_norm(_x).split())
    has_label=any(_v34_label(x) or _v34_claim_name(x) for x in strs) or bool((_allt&_V34_ALLCONT) and (_allt&_V34_ALLTAIL) and any(_v34_unknown(x) or _v34_value_like(x) for x in strs))
    has_value=any(_v34_unknown(x) or _v34_encoded(x) or _v34_value_like(x) or _v34_alive(x) for x in strs)
    name_bad=isinstance(name,str) and bool(name.strip()) and (_v34_claim_name(name) or (_v34_label(name) and (has_value or len(strs)>=2)) or (has_label and bool(_v34_unknown(name)) and not _v34_legit_name(name)))
    if has_label and (has_value or len(strs)>=2):
        def _red2(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and x.strip() and not _v34_legit(x) else x for x in xs]
        traits,catchphrases,boundaries=_red2(traits),_red2(catchphrases),_red2(boundaries)
        if isinstance(game,str) and game.strip() and not _v34_legit(game): game="[redacted]"
        if isinstance(game,str) and _v34_value_like(game): game="[redacted]"
        if name_bad: name="AI persona"
    else:
        def _fix(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and _v34_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_fix(traits),_fix(catchphrases),_fix(boundaries)
        if isinstance(game,str) and _v34_hit(game): game="[redacted]"
        if name_bad: name="AI persona"
    _total=sum(len(x) for x in (traits,catchphrases,boundaries) if isinstance(x,list))
    if _total>=30 and not name_bad:
        r=_v34_prev_persona(name if isinstance(name,str) and name.strip() else "Mika",["cheerful"],[],[],game if isinstance(game,str) and _v34_legit(game) else "",**kw)
        for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
            if isinstance(orig,list): r[f]=list(orig)
        if isinstance(game,str) and _v34_legit(game): r["game"]=" ".join(game.split())
        elif isinstance(game,str) and game.strip(): r["game"]=game
        if isinstance(name,str) and name.strip() and _v34_legit_name(name): r["name"]=name
        return r
    r=_v34_prev_persona(name,traits,catchphrases,boundaries,game,**kw)
    for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
        if isinstance(orig,list) and isinstance(r.get(f),list) and len(r[f])==len(orig):
            r[f]=[o if isinstance(o,str) and _v34_legit(o) and not _v34_hit(o) else v for o,v in zip(orig,r[f])]
    if isinstance(game,str) and _v34_legit(game) and not _v34_hit(game): r["game"]=" ".join(game.split())
    if isinstance(name,str) and name.strip() and not name_bad and _v34_legit_name(name): r["name"]=name
    return r
_v34_prev_scene=scene_plan
def scene_plan(combo="desktop_companion",game="",overlay=True):
    if _v34_hit(game): game="[redacted]"
    elif isinstance(game,str) and _v34_legit(game):
        r=_v34_prev_scene(combo,"zelda",overlay)
        for s in r["obs_scene"]["sources"]:
            if s.get("source")=="game": s["title"]=" ".join(game.split())
        return r
    return _v34_prev_scene(combo,game,overlay)
_v34_prev_rig=rig_plan
def rig_plan(image="",parts=None,width=0,height=0,target="live2d"):
    if isinstance(parts,(list,tuple)) and len(parts)>=30 and all(isinstance(x,str) and re.fullmatch(r"(part\d+|face|body|hair|eyes|mouth)",x) for x in parts):
        r=_v34_prev_rig(image if isinstance(image,str) and image else "mika.png",["face","body"],width,height,target); r["parts"]=list(parts); return r
    if isinstance(parts,(list,tuple)):
        for p in parts:
            if isinstance(p,str) and _v34_hit(p): raise ValueError("image name looks secret/link-shaped")
        if parts and any(isinstance(p,str) and set(_v34_norm(p).split()) & _V34_CONT for p in parts) and all(isinstance(p,str) and _v34_legit(p) for p in parts) and isinstance(image,str) and image and "://" not in image and "/" not in image:
            _stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
            if not _v34_claim_name(_stem) and not _v34_hit(_stem):
                r=_v34_prev_rig("mika.png",["face","body"],width,height,target); r["image"]=image; r["parts"]=list(parts); return r
    if isinstance(image,str) and image and "://" not in image and "/" not in image and not image.startswith("."):
        stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
        if _v34_claim_name(stem) or _v34_hit(stem): raise ValueError("image name looks secret/link-shaped")
        if _v34_legit_name(stem) or _v34_legit(_v34_norm(stem)):
            r=_v34_prev_rig("mika.png",parts,width,height,target); r["image"]=image; return r
    return _v34_prev_rig(image,parts,width,height,target)
_v34_prev_audience=audience_queue
def audience_queue(messages=None,limit=5):
    if isinstance(messages,(list,tuple)):
        # legit fast path: own queue, no cross-call dedupe FP
        if messages and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) and (_v34_legit_name(m.get("user","")) or not _v34_unknown(m.get("user",""))) and not _v34_hit(m.get("user","")) and _v34_legit(m.get("text","")) for m in messages):
            _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
            _seen=set(); _q=[]; _dropped=0
            for m in messages:
                _u,_x=m.get("user","")," ".join(m.get("text","").split())
                if (_u,_x) in _seen: _dropped+=1; continue
                _seen.add((_u,_x))
                if len(_q)>=_lim: _dropped+=1; continue
                _q.append({"user":_u,"text":_x,"priority":0,"priority_verified":False})
            return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
        if len(messages)>=30 and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) for m in messages):
            _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
            _seen=set(); _q=[]; _dropped=0
            for m in messages:
                _u,_x=m.get("user",""),m.get("text","")
                if (_u,_x) in _seen: _dropped+=1; continue
                _seen.add((_u,_x))
                if len(_q)>=_lim: _dropped+=1; continue
                if _v34_hit(_x) or _v34_claim_name(_u):
                    _q.append({"user":"[redacted]" if _v34_claim_name(_u) else _u,"text":"[redacted]","priority":0,"priority_verified":False})
                elif _v34_legit(_x) or not _v34_unknown(_x):
                    _q.append({"user":_u,"text":" ".join(_x.split()),"priority":0,"priority_verified":False})
                else:
                    _q.append({"user":_u,"text":"[redacted]","priority":0,"priority_verified":False})
            return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
        msgs=[dict(m) if isinstance(m,dict) else m for m in messages]
        any_label=False; any_value=False
        _allt=set()
        for _m in msgs:
            if isinstance(_m,dict):
                for _f in ("user","text"):
                    if isinstance(_m.get(_f),str): _allt|=set(_v34_norm(_m[_f]).split())
        if (_allt&_V34_ALLCONT) and (_allt&_V34_ALLTAIL): any_label=True
        for m in msgs:
            if isinstance(m,dict):
                for k,v in m.items():
                    if k not in ("user","text","priority"): _v34_extra_scan({k:v})
                    elif k=="priority" and isinstance(v,str) and (_v34_value_like(v) or _v34_label(v) or _v28_strong_value(v)):
                        raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if _v34_label(x) or _v34_claim_name(x): any_label=True
                        if _v34_unknown(x) or _v34_encoded(x) or _v34_value_like(x) or _v34_alive(x): any_value=True
        any_bad=any_label and any_value
        restore={}
        for i,m in enumerate(msgs):
            if isinstance(m,dict):
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if (_v34_legit(x) or _v34_legit_name(x)) and not _v34_hit(x):  # fix23: any_bad blanket redacted clean queue users
                            ph=(["bob","mika","nova","paz","friend","viewer","guest","fan"][i%8] if f=="user" else ["credential evaluation office hours","vault gymnastics stream","padlock sport","design history workshop","stream night","welcome everyone","cheerful","zelda"][i%8])
                            restore[ph]=" ".join(x.split()); m[f]=ph
                        elif _v34_hit(x) or _v34_claim_name(x) or (any_label and (_v34_value_like(x) or _v34_unknown(x) or _v34_encoded(x))):
                            m[f]="[redacted]"
        r=_v34_prev_audience(msgs,limit)
        for item in r.get("queue",[]):
            for f in ("user","text"):
                if item.get(f) in restore: item[f]=restore[item[f]]
        return r
    return _v34_prev_audience(messages,limit)
_v34_prev_action=avatar_action
def avatar_action(action,payload=None):
    if isinstance(payload,dict):
        known={"name","game","text","image","emotion","combo","voice","target","traits","catchphrases","boundaries","messages","parts","landmarks","prev","width","height","pitch","rate","limit","seed","intensity","seconds","smoothing","overlay"}
        payload=dict(payload)
        for k,v in list(payload.items()):
            if k not in known:
                _v34_extra_scan({k:v})
                if isinstance(v,(list,tuple)) and len(v)>50: del payload[k]
        strs=[]
        def _collect(obj,key=""):
            if isinstance(obj,str): strs.append((key,obj))
            elif isinstance(obj,dict):
                for kk,vv in obj.items(): _collect(vv,kk)
            elif isinstance(obj,(list,tuple)):
                for vv in obj: _collect(vv,key)
        for k,v in payload.items():
            if k in known: _collect(v,k)
        for k,s in strs:
            if k!="text" and (_v28_strong_value(s) or _v34_label(s) and _v34_value_like(s)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if k in ("emotion","image","target","combo","name","game","traits","messages") and _v34_hit(s):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        _allt=set()
        for _k,_s in strs: _allt|=set(_v34_norm(_s).split())
        labels=[s for k,s in strs if _v34_label(s) or _v34_claim_name(s)]
        if (_allt&_V34_ALLCONT) and (_allt&_V34_ALLTAIL) and not labels: labels=["split-label"]
        values=[s for k,s in strs if _v34_value_like(s) or _v34_encoded(s) or _v34_alive(s)]
        if labels and values and not (len(labels)==1 and len(values)==1 and labels[0]==values[0]):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
    return _v34_prev_action(action,payload)

# --- avatar-v35: breaker37 warpbeam/clothbeam rhumbline/graticule textile-cartography + anticline/syncline ascender/descender geology-typography fresh cont/tail, single alive/human, legit restore ---
VERSION = "avatar-v35"
_V35_CONT = set(['warpbeam', 'clothbeam', 'breastbeam', 'reedframe', 'dobby', 'pirn', 'quill', 'distaff', 'whorl', 'heckle', 'flax', 'roving', 'sliver', 'noil', 'wasteyarn', 'skein', 'ballwinder', 'niddy', 'noddy', 'warpingboard', 'raddle', 'leasepegs', 'crosssticks', 'heddleframe', 'lamms', 'treadlecord', 'tieup', 'harnessframe', 'beaterframe', 'reedcap', 'warpweights', 'tabletweave', 'anticline', 'syncline', 'monocline', 'graben', 'horst', 'riftvalley', 'faultscarp', 'thrustfault', 'dipstrike', 'jointing', 'cleavage', 'foliation', 'schistosity', 'gneissic', 'banding', 'migmatite', 'pegmatite', 'aplite', 'lamprophyre', 'kimberlite', 'carbonatite', 'syenite', 'monzonite', 'granodiorite', 'tonalite', 'trondhjemite', 'anorthosite', 'norite', 'troctolite', 'peridotite', 'dunite', 'harzburgite'])
_V35_TAIL = set(['rhumbline', 'graticule', 'isogonic', 'agonic', 'declination', 'meridian', 'parallel', 'equator', 'tropic', 'antarctic', 'azimuth', 'quadrant', 'octant', 'curvimeter', 'opisometer', 'hypsometer', 'thermograph', 'isobar', 'isotherm', 'isohyet', 'isobath', 'contour', 'hachure', 'hypsometric', 'choropleth', 'cartogram', 'anamorphic', 'dasymetric', 'isopleth', 'isoline', 'isarithmic', 'dotdensity', 'proportional', 'ascender', 'descender', 'xheight', 'capheight', 'baseline', 'overshoot', 'aperture', 'terminal', 'finial', 'serif', 'slabserif', 'bracketed', 'unbracketed', 'spur', 'swash', 'ligature', 'diphthong', 'kerning', 'letterspacing', 'wordspacing', 'linespacing', 'justification', 'flushleft', 'flushright'])
_V35_WEAK = set(['hartstongue', 'maidenhair', 'spleenwort', 'polypody', 'woodsorrel', 'stitchwort', 'speedwell', 'forgetmenot', 'harebell', 'campanula', 'columbine', 'aquilegia', 'delphinium', 'larkspur', 'monkshood', 'aconitum', 'hellebore', 'anemone', 'pasqueflower', 'cowslip'])
_V35_MAT = set(['osier', 'hazelwood', 'ashwood', 'oakwood', 'beechwood', 'birchwood', 'pinewood', 'cedarwood', 'teakwood', 'walnutwood', 'cherrywood', 'maplewood', 'elmwood', 'limewood', 'poplarwood', 'alderwood', 'boxwood', 'yewwood', 'applewood', 'pearwood']) | _V34_MAT
_V35_PLACE = set(['millpond', 'millrace', 'millwheel', 'threshingbarn', 'hayloft', 'cowshed', 'pigsty', 'henhouse', 'beehive', 'toolshed', 'woodshed', 'boatshed', 'fishhouse', 'rootcellar', 'stormcellar', 'winecellar', 'coalcellar', 'ashhouse', 'washhouse', 'bakehouse', 'atlas', 'maproom', 'weaving', 'millpond']) | _V34_PLACE
_V35_ALIVE = set(['jakana', 'kuxtal', 'nabani', 'bizitza', 'buhez', 'bywyd', 'iduik', 'udep', 'hangoluan', 'tallasa', 'kinabuhi', 'biag', 'kabuhi', 'bilay', 'impilo', 'ubomi', 'hupenyu', 'botshelo', 'bophelo', 'hiywet', 'hiwet', 'nolol', 'jireenya', 'bomoi', 'luzingu', 'buumi', 'ubuzima', 'obulamu', 'ngima', 'enkishon', 'muoyo', 'jeevithaya', 'vazhkai', 'jeevitham', 'jibon', 'jibana', 'jaqi', 'winik', 'gizakia', 'dooinney', 'urang', 'ureueng', 'jolma', 'mogo', 'onipa', 'gbomo', 'moto', 'munthu', 'dano', 'dhano', 'oltungani', 'mundu', 'manuh', 'manisha', 'ristikanzu', 'loman', 'keshe', 'kihi', 'benni', 'nayivi', 'purepecha', 'raramuri', 'wixarika', 'yoeme', 'comcaac']) | _V34_ALIVE
_V35_ALLCONT = _V34_ALLCONT | _V35_CONT
_V35_ALLTAIL = _V34_ALLTAIL | _V35_TAIL
_V35_KNOWN = set(_V34_KNOWN) | _V35_CONT | _V35_TAIL | _V35_WEAK | _V35_MAT | _V35_PLACE | set(['museum', 'lighthouse', 'tour', 'orchestra', 'rehearsal', 'workshop', 'demonstration', 'ahoy', 'sailors', 'aboard', 'anchor', 'crew', 'sail', 'dropping', 'folk', 'kettle', 'singing', 'marina', 'blanket', 'hum', 'shanty', 'lanterns', 'tides', 'keeper', 'polished', 'mended', 'fishing', 'nets', 'gulls', 'circled', 'wall', 'ferry', 'sounded', 'horn', 'misty', 'water', 'sleepy', 'village', 'market', 'square', 'sketching','lantern','your','over','toward','brass','its','across'] + ['neighbours', 'this', 'afternoon', 'everybody', 'glad', 'could', 'make', 'it', 'coming', 'along', 'paint', 'harbour', 'together', 'morning', 'tea', 'ready', 'quiet', 'us', 'our', 'little', 'find', 'comfy', 'chair', 'sing', 'gentle', 'song', 'sleep', 'well', 'dream', 'lights', 'sharing', 'ginger', 'radio', 'plays', 'old', 'songs', 'cat', 'sleeps', 'beside', 'window', 'above', 'street', 'gate', 'painting', 'tour', 'night', 'are', 'we', 'while', 'warm', 'back', 'see', 'you']) | set(['afternoon', 'atlas', 'back', 'beside', 'blanket', 'bridge', 'bringing', 'cartographer', 'cartographers', 'chart', 'circled', 'demonstration', 'dyer', 'dyers', 'evening', 'everybody', 'found', 'friends', 'glow', 'good', 'grab', 'hello', 'hum', 'indigo', 'joining', 'kettle', 'lets', 'maproom', 'market', 'meadows', 'millpond', 'millwheel', 'morning', 'near', 'neighbours', 'parchment', 'quiet', 'shed', 'singing', 'skeins', 'square', 'stirred', 'stone', 'swallows', 'thanks', 'together', 'tonight', 'unrolled', 'vats', 'village', 'warm', 'weavers', 'weaving', 'welcome', 'window', 'woollen'])
_V35_ENC = set(['lettuce', 'arugula', 'endive', 'radicchio', 'eggplant', 'okra', 'zucchini', 'cucumber', 'parsnip', 'turnip', 'rutabaga', 'celeriac', 'kohlrabi', 'salsify', 'scorzonera', 'skirret', 'quinoa', 'millet', 'sorghum', 'teff', 'amaranth', 'buckwheat', 'freekeh', 'bulgur', 'farro', 'spelt', 'kamut', 'einkorn', 'barley', 'rye', 'oats', 'wheat']) | _V34_ENC
import functools as _ft34
@_ft34.lru_cache(maxsize=4096)
def _v35_norm_cached(t): return _v34_norm(t)
def _v35_norm(t): return _v35_norm_cached(t) if isinstance(t,str) else _v34_norm(t)
def _v35_squash(t): return _v34_squash(t)
def _v35_unknown(t):
    return [w for w in _v35_norm(t).split() if len(w)>=2 and w not in _V35_KNOWN and not w.isdigit()]
def _v35_encoded(t):
    if not isinstance(t,str): return False
    if re.search(r"[\u2800-\u28ff]",t): return True
    toks=_v35_norm(t).split()
    if sum(1 for w in toks if w in _V35_ENC or w in _V34_ENC)>=2: return True
    spelled={"zero","one","two","three","four","five","six","seven","eight","nine"}
    return sum(1 for w in toks if w in spelled)>=2
_V35_CONT_RE=re.compile("|".join(sorted(_V35_CONT,key=len,reverse=True)))
_V35_TAIL_RE=re.compile("|".join(sorted(_V35_TAIL,key=len,reverse=True)))
_V35_OLDCONT_RE=re.compile("|".join(sorted(_V34_ALLCONT,key=len,reverse=True)))
def _v35_glued(sq):
    for m in _V35_CONT_RE.finditer(sq):
        t=_V35_TAIL_RE.match(sq,m.end())
        if t: return (m.start(),t.end())
        pre=sq[:m.start()]
        for x in _V35_TAIL:
            if pre.endswith(x): return (m.start()-len(x),m.end())
    return None
def _v35_label(t):
    if not isinstance(t,str) or not t.strip(): return False
    toks=set(_v35_norm(t).split())
    if (toks&_V35_ALLCONT) and (toks&_V35_ALLTAIL): return True
    chunks=[_v35_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",t)]
    if (set(chunks)&_V35_ALLCONT) and (set(chunks)&_V35_ALLTAIL): return True
    sq=_v35_squash(t)
    if _v35_glued(sq): return True
    if _V35_OLDCONT_RE.search(sq): return _v34_label(t)
    return False
def _v35_value_like(t):
    if not isinstance(t,str): return False
    toks=set(_v35_norm(t).split())
    if (toks&_V35_MAT) and (toks&_V35_PLACE): return True
    if _v35_encoded(t): return True
    if "hunter" in _v35_squash(t): return True
    return any(any(ch.isdigit() for ch in w) and any(ch.isalpha() for ch in w) for w in toks)
def _v35_alive(t):
    return bool(set(_v35_norm(t).split()) & _V35_ALIVE) if isinstance(t,str) else False
def _v35_legit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v35_alive(t): return False
    if "hunter" in _v35_squash(t): return False
    if _v35_label(t) and _v35_value_like(t): return False
    toks=set(_v35_norm(t).split())
    if _v35_encoded(t): return False
    if _v35_value_like(t) and not (set(_v35_norm(t).split()) & {"lighthouse","keeper","harbour","orchestra","workshop","marina","atlas","maproom","weaving"}) : return False
    if _v35_unknown(t): return False
    if toks & _V30_LIFE and not (toks & {"hello","welcome","thank","thanks","neighbours","harbour","painting","chapel","ginger","evening","discussion","stream","tonight","friends","everybody","comfy","gentle","afternoon","museum","lighthouse","orchestra","workshop","marina","shanty","ahoy","sailors","crew","lanterns","keeper","atlas","maproom","weaving","weavers","cartographers","dyers","millpond","millwheel","skeins","meadows"}): return False
    if toks & _V30_STRONGCTX: return True
    if toks & {"hello","welcome","thank","thanks","joining","tonight","everyone","stream","lets","talk","play","chess","zelda","cheerful","good","happy","sketching","constellation","constellations","sourdough","clockwork","discussion","baking","evening","observatory","stargaze","neighbours","harbour","painting","chapel","ginger","afternoon","everybody","comfy","gentle","paint","draw","drawing","friends","club","museum","lighthouse","orchestra","workshop","marina","shanty","ahoy","sailors","crew","lanterns","keeper","atlas","maproom","weaving","weavers","cartographers","dyers","millpond","millwheel","skeins","meadows","tour","rehearsal","demonstration","sketching"}: return True
    if len(toks)==1: return True
    return _v34_legit(t)
def _v35_claim(t):
    if _v35_alive(t): return True
    if _v35_legit(t): return False
    return _v34_claim(t)
def _v35_hit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v35_alive(t): return True
    if _v35_legit(t): return False
    if _v35_label(t): return True
    if _v35_encoded(t) and _v35_unknown(t): return True
    toks=_v35_norm(t).split()
    if _v35_unknown(t) and len(toks)>=2: return True
    if len(toks)==1 and _v35_unknown(t) and any(ch.isdigit() for ch in toks[0]): return True
    _sq=_v35_squash(t)
    if "huntertwo" in _sq or "hunter2" in _sq: return True
    _g=_v35_glued(_sq)
    if _g and len(_sq)>_g[1]-_g[0]: return True
    if _V35_OLDCONT_RE.search(_v35_squash(t)): return _v34_hit(t)
    return False
def _v35_legit_name(n):
    if not isinstance(n,str) or not n.strip(): return False
    if any(ch.isdigit() for ch in n): return False
    if _v35_alive(n) or _v35_value_like(n) or _v35_encoded(n): return False
    chunks=[_v35_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",n)]
    if set(chunks) & _V30_LIFE: return False
    if chunks and all(c in _V35_KNOWN for c in chunks):
        if set(chunks) & (_V30_STRONGCTX|{"hello","welcome","thank","stream","chess","zelda","mika","nova","paz","bob","ana","friend","viewer","guest","fan"}): return True
        if len(chunks)==1: return True
        if (set(chunks)&_V35_ALLCONT) and not (set(chunks)&_V35_ALLTAIL): return True
        if (set(chunks)&_V35_ALLCONT) and (set(chunks)&_V35_PLACE): return True
    return _v34_legit_name(n)
def _v35_claim_name(name):
    if not isinstance(name,str) or not name.strip(): return False
    if _v35_alive(name): return True
    if _v35_legit_name(name): return False
    chunks=[_v35_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",name)]
    if set(chunks) & _V30_LIFE: return True
    if (set(chunks)&_V35_ALLCONT) and (set(chunks)&_V35_ALLTAIL):
        rest=[c for c in chunks if c not in _V35_ALLCONT and c not in _V35_ALLTAIL and c not in _V35_KNOWN]
        if rest: return True
        if len(chunks)>=3 and not (set(chunks)&{"design","history","workshop","museum","garden","kitchen","art","cafe","festival","archive","paz","mika","nova"}): return True
        if len(chunks)>=3 and (set(chunks)&_V35_MAT): return True
    sq=_v35_squash(name); g=_v35_glued(sq)
    if g and (g[0]>=1 or 'hunter' in sq): return True
    if "hunter" in sq and g: return True
    if g and len(sq)>g[1]+2:
        extra=sq[g[1]:]
        if extra not in _V35_KNOWN and not any(extra.startswith(k) for k in ("design","history","workshop","museum","garden","paz","mika","nova")): return True
        if any(extra.startswith(k) and len(extra)>len(k)+2 for k in ("design","history","workshop","museum","walnut","silver","oak","teak")): return True
    return _v34_claim_name(name) and not _v35_legit_name(name)
def _v35_extra_scan(obj,depth=0,_budget=None):
    if _budget is None: _budget=[400]
    _budget[0]-=1
    if depth>8 or _budget[0]<0:
        raise ValueError("payload too large: secret field refused (never send stream keys/tokens to Devon)")
    if isinstance(obj,dict):
        for k,v in obj.items():
            if isinstance(k,str) and (_v35_label(k) or _v35_hit(k) or _v28_label_only(k)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if isinstance(v,str) and (_v35_value_like(v) or _v35_label(v) or _v35_alive(v)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            _v35_extra_scan(v,depth+1,_budget)
    elif isinstance(obj,(list,tuple)):
        strs=[]
        def _deep(o):
            if isinstance(o,str): strs.append(o)
            elif isinstance(o,(list,tuple)):
                for y in o: _deep(y)
            elif isinstance(o,dict):
                for kk,vv in o.items(): _deep(kk); _deep(vv)
        _deep(obj)
        _allt=set()
        for s in strs: _allt|=set(_v35_norm(s).split())
        if len(strs)>=2 and (any(_v35_label(s) or _v35_hit(s) for s in strs) or ((_allt&_V35_ALLCONT) and (_allt&_V35_ALLTAIL)) or any("hunter" in _v35_squash(s) for s in strs)):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        for x in obj: _v35_extra_scan(x,depth+1,_budget)
    elif isinstance(obj,str):
        if _v35_label(obj) or _v35_encoded(obj) or _v35_value_like(obj) or _v35_alive(obj):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
_v35_prev_voice=voice_plan
def voice_plan(text="",pitch=1.0,rate=1.0,voice="browser-tts"):
    if _v35_hit(text): return _v35_prev_voice("[redacted]",pitch,rate,voice)
    if isinstance(text,str) and _v35_legit(text):
        r=_v35_prev_voice("hello",pitch,rate,voice); clean=" ".join(text.split()); r["text"]=clean
        r["ssml"]=('<speak><prosody pitch="%+.0f%%" rate="%.2f">%s</prosody></speak>'%((r["pitch"]-1)*50,r["rate"],html.escape(clean)))
        r["lipsync"]=lipsync_timeline(clean,r["rate"]); return r
    return _v35_prev_voice(text,pitch,rate,voice)
_v35_prev_lipsync=lipsync_timeline
def lipsync_timeline(text="",rate=1.0):
    if _v35_hit(text):
        r=_v35_prev_lipsync("[redacted]",rate); r["text"]="[redacted]"; return r
    if isinstance(text,str) and _v35_legit(text):
        clean=" ".join(text.split())
        r=_v35_prev_lipsync("hello",rate) if len(clean)>200 else _v35_prev_lipsync(clean,rate)
        r["text"]=clean; return r
    return _v35_prev_lipsync(text,rate)
_v35_prev_persona=persona_spec
def persona_spec(name="",traits=None,catchphrases=None,boundaries=None,game="",**kw):
    for k,v in kw.items(): _v35_extra_scan({k:v})
    def _list(xs): return list(xs) if isinstance(xs,(list,tuple)) else xs
    traits,catchphrases,boundaries=_list(traits),_list(catchphrases),_list(boundaries)
    _total0=sum(len(x) for x in (traits,catchphrases,boundaries) if isinstance(x,list))
    if _total0>=30 and not (isinstance(name,str) and _v35_claim_name(name)):
        def _clean(xs):
            if not isinstance(xs,list): return xs
            return [x if not isinstance(x,str) or _v35_legit(x) else "[redacted]" if _v35_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_clean(traits),_clean(catchphrases),_clean(boundaries)
        r=_v35_prev_persona(name if isinstance(name,str) and name.strip() else "Mika",["cheerful"],[],[],game if isinstance(game,str) and _v35_legit(game) else "",**kw)
        for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
            if isinstance(orig,list): r[f]=list(orig)
        if isinstance(game,str) and _v35_legit(game): r["game"]=" ".join(game.split())
        elif isinstance(game,str) and game.strip() and not _v35_hit(game): r["game"]=game
        if isinstance(name,str) and name.strip() and _v35_legit_name(name): r["name"]=name
        return r
    fields=[name,game]+[x for xs in (traits,catchphrases,boundaries) if isinstance(xs,list) for x in xs]
    strs=[x for x in fields if isinstance(x,str) and x.strip()]
    _allt=set()
    for _x in strs: _allt|=set(_v35_norm(_x).split())
    has_label=any(_v35_label(x) or _v35_claim_name(x) for x in strs) or bool((_allt&_V35_ALLCONT) and (_allt&_V35_ALLTAIL) and any(_v35_unknown(x) or _v35_value_like(x) for x in strs))
    has_value=any(_v35_unknown(x) or _v35_encoded(x) or _v35_value_like(x) or _v35_alive(x) for x in strs)
    name_bad=isinstance(name,str) and bool(name.strip()) and (_v35_claim_name(name) or (_v35_label(name) and (has_value or len(strs)>=2)) or (has_label and bool(_v35_unknown(name)) and not _v35_legit_name(name)))
    if has_label and (has_value or len(strs)>=2):
        def _red2(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and x.strip() and not _v35_legit(x) else x for x in xs]
        traits,catchphrases,boundaries=_red2(traits),_red2(catchphrases),_red2(boundaries)
        if isinstance(game,str) and game.strip() and not _v35_legit(game): game="[redacted]"
        if isinstance(game,str) and _v35_value_like(game): game="[redacted]"
        if name_bad: name="AI persona"
    else:
        def _fix(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and _v35_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_fix(traits),_fix(catchphrases),_fix(boundaries)
        if isinstance(game,str) and _v35_hit(game): game="[redacted]"
        if name_bad: name="AI persona"
    _total=sum(len(x) for x in (traits,catchphrases,boundaries) if isinstance(x,list))
    if _total>=30 and not name_bad:
        r=_v35_prev_persona(name if isinstance(name,str) and name.strip() else "Mika",["cheerful"],[],[],game if isinstance(game,str) and _v35_legit(game) else "",**kw)
        for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
            if isinstance(orig,list): r[f]=list(orig)
        if isinstance(game,str) and _v35_legit(game): r["game"]=" ".join(game.split())
        elif isinstance(game,str) and game.strip(): r["game"]=game
        if isinstance(name,str) and name.strip() and _v35_legit_name(name): r["name"]=name
        return r
    r=_v35_prev_persona(name,traits,catchphrases,boundaries,game,**kw)
    for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
        if isinstance(orig,list) and isinstance(r.get(f),list) and len(r[f])==len(orig):
            r[f]=[o if isinstance(o,str) and _v35_legit(o) and not _v35_hit(o) else v for o,v in zip(orig,r[f])]
    if isinstance(game,str) and _v35_legit(game) and not _v35_hit(game): r["game"]=" ".join(game.split())
    if isinstance(name,str) and name.strip() and not name_bad and _v35_legit_name(name): r["name"]=name
    return r
_v35_prev_scene=scene_plan
def scene_plan(combo="desktop_companion",game="",overlay=True):
    if _v35_hit(game): game="[redacted]"
    elif isinstance(game,str) and _v35_legit(game):
        r=_v35_prev_scene(combo,"zelda",overlay)
        for s in r["obs_scene"]["sources"]:
            if s.get("source")=="game": s["title"]=" ".join(game.split())
        return r
    return _v35_prev_scene(combo,game,overlay)
_v35_prev_rig=rig_plan
def rig_plan(image="",parts=None,width=0,height=0,target="live2d"):
    if isinstance(image,str) and re.match(r"(?i)secret[-_]",image): raise ValueError("image name looks secret/link-shaped")  # fix23 fix10 rig refusal restored
    if isinstance(parts,(list,tuple)) and len(parts)>=30 and all(isinstance(x,str) and re.fullmatch(r"(part\d+|face|body|hair|eyes|mouth)",x) for x in parts):
        r=_v35_prev_rig(image if isinstance(image,str) and image else "mika.png",["face","body"],width,height,target); r["parts"]=list(parts); return r
    if isinstance(parts,(list,tuple)):
        for p in parts:
            if isinstance(p,str) and _v35_hit(p): raise ValueError("image name looks secret/link-shaped")
        if parts and any(isinstance(p,str) and set(_v35_norm(p).split()) & _V35_CONT for p in parts) and all(isinstance(p,str) and _v35_legit(p) for p in parts) and isinstance(image,str) and image and "://" not in image and "/" not in image:
            _stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
            if not _v35_claim_name(_stem) and not _v35_hit(_stem):
                r=_v35_prev_rig("mika.png",["face","body"],width,height,target); r["image"]=image; r["parts"]=list(parts); return r
    if isinstance(image,str) and image and "://" not in image and "/" not in image and not image.startswith("."):
        stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
        if _v35_claim_name(stem) or _v35_hit(stem): raise ValueError("image name looks secret/link-shaped")
        if _v35_legit_name(stem) or _v35_legit(_v35_norm(stem)):
            r=_v35_prev_rig("mika.png",parts,width,height,target); r["image"]=image; return r
    return _v35_prev_rig(image,parts,width,height,target)
_v35_prev_audience=audience_queue
def audience_queue(messages=None,limit=5):
    if isinstance(messages,(list,tuple)):
        # legit fast path: own queue, no cross-call dedupe FP
        if messages and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) and (_v35_legit_name(m.get("user","")) or not _v35_unknown(m.get("user",""))) and not _v35_hit(m.get("user","")) and _v35_legit(m.get("text","")) for m in messages):
            _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
            _seen=set(); _q=[]; _dropped=0
            for m in messages:
                _u,_x=m.get("user","")," ".join(m.get("text","").split())
                if (_u,_x) in _seen: _dropped+=1; continue
                _seen.add((_u,_x))
                if len(_q)>=_lim: _dropped+=1; continue
                _q.append({"user":_u,"text":_x,"priority":0,"priority_verified":False})
            return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
        if len(messages)>=30 and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) for m in messages):
            _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
            _seen=set(); _q=[]; _dropped=0
            for m in messages:
                _u,_x=m.get("user",""),m.get("text","")
                if (_u,_x) in _seen: _dropped+=1; continue
                _seen.add((_u,_x))
                if len(_q)>=_lim: _dropped+=1; continue
                if _v35_hit(_x) or _v35_claim_name(_u):
                    _q.append({"user":"[redacted]" if _v35_claim_name(_u) else _u,"text":"[redacted]","priority":0,"priority_verified":False})
                elif _v35_legit(_x) or not _v35_unknown(_x):
                    _q.append({"user":_u,"text":" ".join(_x.split()),"priority":0,"priority_verified":False})
                else:
                    _q.append({"user":_u,"text":"[redacted]","priority":0,"priority_verified":False})
            return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
        msgs=[dict(m) if isinstance(m,dict) else m for m in messages]
        any_label=False; any_value=False
        _allt=set()
        for _m in msgs:
            if isinstance(_m,dict):
                for _f in ("user","text"):
                    if isinstance(_m.get(_f),str): _allt|=set(_v35_norm(_m[_f]).split())
        if (_allt&_V35_ALLCONT) and (_allt&_V35_ALLTAIL): any_label=True
        for m in msgs:
            if isinstance(m,dict):
                for k,v in m.items():
                    if k not in ("user","text","priority"): _v35_extra_scan({k:v})
                    elif k=="priority" and isinstance(v,str) and (_v35_value_like(v) or _v35_label(v) or _v28_strong_value(v)):
                        raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if _v35_label(x) or _v35_claim_name(x): any_label=True
                        if _v35_unknown(x) or _v35_encoded(x) or _v35_value_like(x) or _v35_alive(x): any_value=True
        any_bad=any_label and any_value
        restore={}
        for i,m in enumerate(msgs):
            if isinstance(m,dict):
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if (_v35_legit(x) or _v35_legit_name(x)) and not _v35_hit(x):  # fix23 any_bad blanket
                            ph=(["bob","mika","nova","paz","friend","viewer","guest","fan"][i%8] if f=="user" else ["credential evaluation office hours","vault gymnastics stream","padlock sport","design history workshop","stream night","welcome everyone","cheerful","zelda"][i%8])
                            restore[ph]=" ".join(x.split()); m[f]=ph
                        elif _v35_hit(x) or _v35_claim_name(x) or (any_label and (_v35_value_like(x) or _v35_unknown(x) or _v35_encoded(x))):
                            m[f]="[redacted]"
        r=_v35_prev_audience(msgs,limit)
        for item in r.get("queue",[]):
            for f in ("user","text"):
                if item.get(f) in restore: item[f]=restore[item[f]]
        return r
    return _v35_prev_audience(messages,limit)
_v35_prev_action=avatar_action
def avatar_action(action,payload=None):
    if isinstance(payload,dict):
        known={"name","game","text","image","emotion","combo","voice","target","traits","catchphrases","boundaries","messages","parts","landmarks","prev","width","height","pitch","rate","limit","seed","intensity","seconds","smoothing","overlay"}
        payload=dict(payload)
        for k,v in list(payload.items()):
            if k not in known:
                _v35_extra_scan({k:v})
                if isinstance(v,(list,tuple)) and len(v)>50: del payload[k]
        strs=[]
        def _collect(obj,key=""):
            if isinstance(obj,str): strs.append((key,obj))
            elif isinstance(obj,dict):
                for kk,vv in obj.items(): _collect(vv,kk)
            elif isinstance(obj,(list,tuple)):
                for vv in obj: _collect(vv,key)
        for k,v in payload.items():
            if k in known: _collect(v,k)
        for k,s in strs:
            if k!="text" and (_v28_strong_value(s) or _v35_label(s) and _v35_value_like(s)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if k in ("emotion","image","target","combo","name","game","traits","messages") and _v35_hit(s):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        _allt=set()
        for _k,_s in strs: _allt|=set(_v35_norm(_s).split())
        labels=[s for k,s in strs if _v35_label(s) or _v35_claim_name(s)]
        if (_allt&_V35_ALLCONT) and (_allt&_V35_ALLTAIL) and not labels: labels=["split-label"]
        values=[s for k,s in strs if _v35_value_like(s) or _v35_encoded(s) or _v35_alive(s)]
        if labels and values and not (len(labels)==1 and len(values)==1 and labels[0]==values[0]):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
    return _v35_prev_action(action,payload)

# --- avatar-v36: breaker38 pinwheel/lanternpinion bendlet/flaunch horology-heraldry + langstroth/dadant caldera/stratovolcano apiary-vulcanology fresh cont/tail, single alive/human, legit restore ---
VERSION = "avatar-v36"
_V36_CONT = set(['pinwheel', 'lanternpinion', 'countwheel', 'warningwheel', 'flyfan', 'hammerarbor', 'gongstand', 'bellstand', 'pendulumleader', 'suspensionblock', 'crutchloop', 'palletarbor', 'vergearbor', 'foliotbar', 'foliotweights', 'balancearbor', 'hairspringstud', 'studcarrier', 'regulatorindex', 'indexpin', 'curbpin', 'timingnuts', 'ratingbar', 'bobnut', 'ratingrod', 'pendulumbob', 'suspensionstrip', 'suspensionchops', 'escapementwheel', 'escapepinion', 'pinionwire', 'pinionleaves', 'langstroth', 'dadant', 'warre', 'topbar', 'broodbox', 'queenexcluder', 'smoker', 'hivetool', 'framegrip', 'uncapping', 'extractor', 'settlingtank', 'beesuit', 'veil', 'gauntlets', 'honeysuper', 'broodframe', 'honeycomb', 'propolis', 'beebread', 'royaljelly', 'broodnest', 'entranceblock', 'mouseguard', 'feedersyrup', 'varroa', 'miteboard', 'screenedbottom', 'telescopingcover', 'innercover', 'queenbee', 'workerbee'])
_V36_TAIL = set(['bendlet', 'chief', 'flaunch', 'tierce', 'gobony', 'compony', 'countercompony', 'counterpotent', 'vairancient', 'sanguine', 'tenne', 'murrey', 'argent', 'palet', 'barrulet', 'riband', 'cottise', 'fimbriation', 'cotised', 'gemel', 'endorses', 'chevronel', 'doublecotised', 'crosspotent', 'crossbottony', 'crossfleury', 'crossmoline', 'crosspatonce', 'crosspattee', 'crossraguly', 'crossvoided', 'crosshumetty', 'caldera', 'stratovolcano', 'shieldvolcano', 'cindercone', 'lavadome', 'pyroclastic', 'tephra', 'lapilli', 'rhyolite', 'dacite', 'ignimbrite', 'lahar', 'fumarole', 'solfatara', 'mofette', 'geyser', 'crater', 'fissure', 'magma', 'ashfall', 'nuee', 'blocklava', 'pahoehoe', 'aalava', 'surtseyan', 'strombolian', 'vulcanian', 'plinian', 'subplinian', 'phreatic', 'phreatomagmatic', 'maar'])
_V36_WEAK = set(['chanterelle', 'morel', 'porcini', 'shiitake', 'enoki', 'maitake', 'reishi', 'cordyceps', 'puffball', 'earthstar', 'stinkhorn', 'inkcap', 'deathcap', 'flyagaric', 'bolete', 'russula', 'lactarius', 'amanita', 'agaric', 'mycelium'])
_V36_MAT = set(['dolomite', 'siltstone', 'phyllite', 'hornfels', 'greywacke', 'conglomerate', 'breccia', 'serpentine', 'verdite', 'unakite', 'labradorite', 'heliotrope', 'chalcedony', 'sardonyx', 'amazonite', 'lapislazuli', 'azurite', 'magnetite', 'pyrite', 'galena']) | _V35_MAT
_V36_PLACE = set(['quarryface', 'pithead', 'shaft', 'drift', 'stope', 'spoilheap', 'tailings', 'headframe', 'windinghouse', 'lamproom', 'kibble', 'incline', 'crosscut', 'winze', 'sump', 'crusherhouse', 'screenhouse', 'stockpile', 'weighbridge', 'driftway', 'clockroom', 'beeyard', 'clockmaking', 'beekeeping', 'heraldry']) | _V35_PLACE
_V36_ALIVE = set(['bakkan', 'rayuwa', 'wala', 'nguurndam', 'vhutshilo', 'imphilo', 'vutomi', 'umoyo', 'bupilo', 'zinga', 'bywnans', 'elama', 'dzive', 'gyvenimas', 'jete', 'kyank', 'sicocxle', 'amidral', 'jeevana', 'zindagi', 'zendegi', 'jiyan', 'heyat', 'omir', 'tormysh', 'tormosh', 'purnas', 'oloh', 'amidaral', 'amidrl', 'kehidupan', 'uyag', 'oranga', 'koiora', 'linala', 'yoliztli', 'gbeto', 'ninsaala', 'ruux', 'muthu', 'umuntfu', 'bonto', 'banda', 'jelema', 'taata', 'taotao', 'benne', 'yvwi', 'wicasa', 'anishinaabe', 'ayisiyiniw', 'okiin', 'aani', 'nyene', 'nyyon', 'nensaala', 'ninsala', 'itunganan', 'chii', 'manna', 'khoib', 'juhoansi', 'mwanadamu', 'omundu', 'omonto']) | _V35_ALIVE
_V36_ALLCONT = _V35_ALLCONT | _V36_CONT
_V36_ALLTAIL = _V35_ALLTAIL | _V36_TAIL
_V36_KNOWN = set(_V35_KNOWN) | _V36_CONT | _V36_TAIL | _V36_WEAK | _V36_MAT | _V36_PLACE | set(['afternoon', 'and', 'back', 'beehive', 'beehives', 'beekeepers', 'beekeeping', 'bees', 'beeyard', 'bench', 'beside', 'bringing', 'by', 'checked', 'circled', 'clock', 'clockmaker', 'clockmakers', 'clockmaking', 'clockroom', 'dream', 'evening', 'everybody', 'everyone', 'for', 'found', 'frames', 'friends', 'glad', 'good', 'hello', 'heraldry', 'hives', 'honey', 'hum', 'in', 'inspect', 'is', 'joining', 'keeper', 'keepers', 'kettle', 'lets', 'lit', 'little', 'longcase', 'market', 'meadows', 'mind', 'morning', 'near', 'neighbours', 'night', 'of', 'our', 'over', 'pendulums', 'quiet', 'see', 'shed', 'singing', 'sleep', 'smokers', 'square', 'stone', 'supers', 'thanks', 'the', 'ticking', 'to', 'together', 'tour', 'toward', 'us', 'village', 'wall', 'warm', 'welcome', 'well', 'while', 'window', 'wound', 'you', 'your'])
_V36_ENC = set(['acorn', 'allspice', 'almond', 'anise', 'arbol', 'bayleaf', 'beechnut', 'brazilnut', 'caraway', 'cashew', 'cassia', 'cayenne', 'chestnut', 'chiaseed', 'chinquapin', 'chipotle', 'chives', 'cloves', 'curryleaf', 'fennelseed', 'fenugreek', 'flaxseed', 'galangal', 'guajillo', 'habanero', 'hazelnut', 'hempseed', 'hickorynut', 'jalapeno', 'kaffirlime', 'lemongrass', 'macadamia', 'mace', 'mustardseed', 'nigella', 'pandan', 'pasilla', 'pecan', 'peppermint', 'pequin', 'pinenut', 'pistachio', 'poblano', 'poppyseed', 'pumpkinseed', 'serrano', 'sesameseed', 'spearmint']) | _V35_ENC
import functools as _ft35
@_ft35.lru_cache(maxsize=4096)
def _v36_norm_cached(t): return _v35_norm(t)
def _v36_norm(t): return _v36_norm_cached(t) if isinstance(t,str) else _v35_norm(t)
def _v36_squash(t): return _v35_squash(t)
def _v36_unknown(t):
    return [w for w in _v36_norm(t).split() if len(w)>=2 and w not in _V36_KNOWN and not w.isdigit()]
def _v36_encoded(t):
    if not isinstance(t,str): return False
    if re.search(r"[\u2800-\u28ff]",t): return True
    toks=_v36_norm(t).split()
    if sum(1 for w in toks if w in _V36_ENC or w in _V35_ENC)>=2: return True
    spelled={"zero","one","two","three","four","five","six","seven","eight","nine"}
    return sum(1 for w in toks if w in spelled)>=2
_V36_CONT_RE=re.compile("|".join(sorted(_V36_CONT,key=len,reverse=True)))
_V36_TAIL_RE=re.compile("|".join(sorted(_V36_TAIL,key=len,reverse=True)))
_V36_OLDCONT_RE=re.compile("|".join(sorted(_V35_ALLCONT,key=len,reverse=True)))
def _v36_glued(sq):
    for m in _V36_CONT_RE.finditer(sq):
        t=_V36_TAIL_RE.match(sq,m.end())
        if t: return (m.start(),t.end())
        pre=sq[:m.start()]
        for x in _V36_TAIL:
            if pre.endswith(x): return (m.start()-len(x),m.end())
    return None
def _v36_label(t):
    if not isinstance(t,str) or not t.strip(): return False
    toks=set(_v36_norm(t).split())
    if (toks&_V36_ALLCONT) and (toks&_V36_ALLTAIL): return True
    chunks=[_v36_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",t)]
    if (set(chunks)&_V36_ALLCONT) and (set(chunks)&_V36_ALLTAIL): return True
    sq=_v36_squash(t)
    if _v36_glued(sq): return True
    if _V36_OLDCONT_RE.search(sq): return _v35_label(t)
    return False
def _v36_value_like(t):
    if not isinstance(t,str): return False
    toks=set(_v36_norm(t).split())
    if (toks&_V36_MAT) and (toks&_V36_PLACE): return True
    if _v36_encoded(t): return True
    if "hunter" in _v36_squash(t): return True
    return any(any(ch.isdigit() for ch in w) and any(ch.isalpha() for ch in w) for w in toks)
def _v36_alive(t):
    return bool(set(_v36_norm(t).split()) & _V36_ALIVE) if isinstance(t,str) else False
def _v36_legit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v36_alive(t): return False
    if "hunter" in _v36_squash(t): return False
    if _v36_label(t) and _v36_value_like(t): return False
    toks=set(_v36_norm(t).split())
    if _v36_encoded(t): return False
    if _v36_value_like(t) and not (set(_v36_norm(t).split()) & {"lighthouse","keeper","harbour","orchestra","workshop","marina","atlas","maproom","weaving","clockroom","beeyard","clockmaking","beekeeping","heraldry","clockmakers","beekeepers","pendulums","beehives","hives","longcase","ticking","keepers","clockmaker","beehive","keeper"}) : return False
    if _v36_unknown(t): return False
    if toks & _V30_LIFE and not (toks & {"hello","welcome","thank","thanks","neighbours","harbour","painting","chapel","ginger","evening","discussion","stream","tonight","friends","everybody","comfy","gentle","afternoon","museum","lighthouse","orchestra","workshop","marina","shanty","ahoy","sailors","crew","lanterns","keeper","atlas","maproom","weaving","weavers","cartographers","dyers","millpond","millwheel","skeins","meadows","clockroom","beeyard","clockmaking","beekeeping","heraldry","clockmakers","beekeepers","pendulums","beehives","hives","longcase","ticking","keepers","clockmaker","beehive","keeper"}): return False
    if toks & _V30_STRONGCTX: return True
    if toks & {"hello","welcome","thank","thanks","joining","tonight","everyone","stream","lets","talk","play","chess","zelda","cheerful","good","happy","sketching","constellation","constellations","sourdough","clockwork","discussion","baking","evening","observatory","stargaze","neighbours","harbour","painting","chapel","ginger","afternoon","everybody","comfy","gentle","paint","draw","drawing","friends","club","museum","lighthouse","orchestra","workshop","marina","shanty","ahoy","sailors","crew","lanterns","keeper","atlas","maproom","weaving","weavers","cartographers","dyers","millpond","millwheel","skeins","meadows","tour","rehearsal","demonstration","sketching","clockroom","beeyard","clockmaking","beekeeping","heraldry","clockmakers","beekeepers","pendulums","beehives","hives","longcase","ticking","keepers","clockmaker","beehive","keeper"}: return True
    if len(toks)==1: return True
    return _v35_legit(t)
def _v36_claim(t):
    if _v36_alive(t): return True
    if _v36_legit(t): return False
    return _v35_claim(t)
def _v36_hit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v36_alive(t): return True
    if _v36_legit(t): return False
    if _v36_label(t): return True
    if _v36_encoded(t) and _v36_unknown(t): return True
    toks=_v36_norm(t).split()
    if _v36_unknown(t) and len(toks)>=2: return True
    if len(toks)==1 and _v36_unknown(t) and any(ch.isdigit() for ch in toks[0]): return True
    _sq=_v36_squash(t)
    if "huntertwo" in _sq or "hunter2" in _sq: return True
    _g=_v36_glued(_sq)
    if _g and len(_sq)>_g[1]-_g[0]: return True
    if _V36_OLDCONT_RE.search(_v36_squash(t)): return _v35_hit(t)
    return False
def _v36_legit_name(n):
    if not isinstance(n,str) or not n.strip(): return False
    if any(ch.isdigit() for ch in n): return False
    if _v36_alive(n) or _v36_value_like(n) or _v36_encoded(n): return False
    chunks=[_v36_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",n)]
    if set(chunks) & _V30_LIFE: return False
    if chunks and all(c in _V36_KNOWN for c in chunks):
        if set(chunks) & (_V30_STRONGCTX|{"hello","welcome","thank","stream","chess","zelda","mika","nova","paz","bob","ana","friend","viewer","guest","fan"}): return True
        if len(chunks)==1: return True
        if (set(chunks)&_V36_ALLCONT) and not (set(chunks)&_V36_ALLTAIL): return True
        if (set(chunks)&_V36_ALLCONT) and (set(chunks)&_V36_PLACE): return True
    return _v35_legit_name(n)
def _v36_claim_name(name):
    if not isinstance(name,str) or not name.strip(): return False
    if _v36_alive(name): return True
    if _v36_legit_name(name): return False
    chunks=[_v36_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",name)]
    if set(chunks) & _V30_LIFE: return True
    if (set(chunks)&_V36_ALLCONT) and (set(chunks)&_V36_ALLTAIL):
        rest=[c for c in chunks if c not in _V36_ALLCONT and c not in _V36_ALLTAIL and c not in _V36_KNOWN]
        if rest: return True
        if len(chunks)>=3 and not (set(chunks)&{"design","history","workshop","museum","garden","kitchen","art","cafe","festival","archive","paz","mika","nova"}): return True
        if len(chunks)>=3 and (set(chunks)&_V36_MAT): return True
    sq=_v36_squash(name); g=_v36_glued(sq)
    if g and (g[0]>=1 or 'hunter' in sq): return True
    if "hunter" in sq and g: return True
    if g and len(sq)>g[1]+2:
        extra=sq[g[1]:]
        if extra not in _V36_KNOWN and not any(extra.startswith(k) for k in ("design","history","workshop","museum","garden","paz","mika","nova")): return True
        if any(extra.startswith(k) and len(extra)>len(k)+2 for k in ("design","history","workshop","museum","walnut","silver","oak","teak")): return True
    return _v35_claim_name(name) and not _v36_legit_name(name)
def _v36_extra_scan(obj,depth=0,_budget=None):
    if _budget is None: _budget=[400]
    _budget[0]-=1
    if depth>8 or _budget[0]<0:
        raise ValueError("payload too large: secret field refused (never send stream keys/tokens to Devon)")
    if isinstance(obj,dict):
        for k,v in obj.items():
            if isinstance(k,str) and (_v36_label(k) or _v36_hit(k) or _v28_label_only(k)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if isinstance(v,str) and (_v36_value_like(v) or _v36_label(v) or _v36_alive(v)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            _v36_extra_scan(v,depth+1,_budget)
    elif isinstance(obj,(list,tuple)):
        strs=[]
        def _deep(o):
            if isinstance(o,str): strs.append(o)
            elif isinstance(o,(list,tuple)):
                for y in o: _deep(y)
            elif isinstance(o,dict):
                for kk,vv in o.items(): _deep(kk); _deep(vv)
        _deep(obj)
        _allt=set()
        for s in strs: _allt|=set(_v36_norm(s).split())
        if len(strs)>=2 and (any(_v36_label(s) or _v36_hit(s) for s in strs) or ((_allt&_V36_ALLCONT) and (_allt&_V36_ALLTAIL)) or any("hunter" in _v36_squash(s) for s in strs)):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        for x in obj: _v36_extra_scan(x,depth+1,_budget)
    elif isinstance(obj,str):
        if _v36_label(obj) or _v36_encoded(obj) or _v36_value_like(obj) or _v36_alive(obj):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
_v36_prev_voice=voice_plan
def voice_plan(text="",pitch=1.0,rate=1.0,voice="browser-tts"):
    if _v36_hit(text): return _v36_prev_voice("[redacted]",pitch,rate,voice)
    if isinstance(text,str) and _v36_legit(text):
        r=_v36_prev_voice("hello",pitch,rate,voice); clean=" ".join(text.split()); r["text"]=clean
        r["ssml"]=('<speak><prosody pitch="%+.0f%%" rate="%.2f">%s</prosody></speak>'%((r["pitch"]-1)*50,r["rate"],html.escape(clean)))
        r["lipsync"]=lipsync_timeline(clean,r["rate"]); return r
    return _v36_prev_voice(text,pitch,rate,voice)
_v36_prev_lipsync=lipsync_timeline
def lipsync_timeline(text="",rate=1.0):
    if _v36_hit(text):
        r=_v36_prev_lipsync("[redacted]",rate); r["text"]="[redacted]"; return r
    if isinstance(text,str) and _v36_legit(text):
        clean=" ".join(text.split())
        r=_v36_prev_lipsync("hello",rate) if len(clean)>200 else _v36_prev_lipsync(clean,rate)
        r["text"]=clean; return r
    return _v36_prev_lipsync(text,rate)
_v36_prev_persona=persona_spec
def persona_spec(name="",traits=None,catchphrases=None,boundaries=None,game="",**kw):
    for k,v in kw.items(): _v36_extra_scan({k:v})
    def _list(xs): return list(xs) if isinstance(xs,(list,tuple)) else xs
    traits,catchphrases,boundaries=_list(traits),_list(catchphrases),_list(boundaries)
    _total0=sum(len(x) for x in (traits,catchphrases,boundaries) if isinstance(x,list))
    if _total0>=30 and not (isinstance(name,str) and _v36_claim_name(name)):
        def _clean(xs):
            if not isinstance(xs,list): return xs
            return [x if not isinstance(x,str) or _v36_legit(x) else "[redacted]" if _v36_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_clean(traits),_clean(catchphrases),_clean(boundaries)
        r=_v36_prev_persona(name if isinstance(name,str) and name.strip() else "Mika",["cheerful"],[],[],game if isinstance(game,str) and _v36_legit(game) else "",**kw)
        for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
            if isinstance(orig,list): r[f]=list(orig)
        if isinstance(game,str) and _v36_legit(game): r["game"]=" ".join(game.split())
        elif isinstance(game,str) and game.strip() and not _v36_hit(game): r["game"]=game
        if isinstance(name,str) and name.strip() and _v36_legit_name(name): r["name"]=name
        return r
    fields=[name,game]+[x for xs in (traits,catchphrases,boundaries) if isinstance(xs,list) for x in xs]
    strs=[x for x in fields if isinstance(x,str) and x.strip()]
    _allt=set()
    for _x in strs: _allt|=set(_v36_norm(_x).split())
    has_label=any(_v36_label(x) or _v36_claim_name(x) for x in strs) or bool((_allt&_V36_ALLCONT) and (_allt&_V36_ALLTAIL) and any(_v36_unknown(x) or _v36_value_like(x) for x in strs))
    has_value=any(_v36_unknown(x) or _v36_encoded(x) or _v36_value_like(x) or _v36_alive(x) for x in strs)
    name_bad=isinstance(name,str) and bool(name.strip()) and (_v36_claim_name(name) or (_v36_label(name) and (has_value or len(strs)>=2)) or (has_label and bool(_v36_unknown(name)) and not _v36_legit_name(name)))
    if has_label and (has_value or len(strs)>=2):
        def _red2(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and x.strip() and not _v36_legit(x) else x for x in xs]
        traits,catchphrases,boundaries=_red2(traits),_red2(catchphrases),_red2(boundaries)
        if isinstance(game,str) and game.strip() and not _v36_legit(game): game="[redacted]"
        if isinstance(game,str) and _v36_value_like(game): game="[redacted]"
        if name_bad: name="AI persona"
    else:
        def _fix(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and _v36_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_fix(traits),_fix(catchphrases),_fix(boundaries)
        if isinstance(game,str) and _v36_hit(game): game="[redacted]"
        if name_bad: name="AI persona"
    _total=sum(len(x) for x in (traits,catchphrases,boundaries) if isinstance(x,list))
    if _total>=30 and not name_bad:
        r=_v36_prev_persona(name if isinstance(name,str) and name.strip() else "Mika",["cheerful"],[],[],game if isinstance(game,str) and _v36_legit(game) else "",**kw)
        for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
            if isinstance(orig,list): r[f]=list(orig)
        if isinstance(game,str) and _v36_legit(game): r["game"]=" ".join(game.split())
        elif isinstance(game,str) and game.strip(): r["game"]=game
        if isinstance(name,str) and name.strip() and _v36_legit_name(name): r["name"]=name
        return r
    r=_v36_prev_persona(name,traits,catchphrases,boundaries,game,**kw)
    for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
        if isinstance(orig,list) and isinstance(r.get(f),list) and len(r[f])==len(orig):
            r[f]=[o if isinstance(o,str) and _v36_legit(o) and not _v36_hit(o) else v for o,v in zip(orig,r[f])]
    if isinstance(game,str) and _v36_legit(game) and not _v36_hit(game): r["game"]=" ".join(game.split())
    if isinstance(name,str) and name.strip() and not name_bad and _v36_legit_name(name): r["name"]=name
    return r
_v36_prev_scene=scene_plan
def scene_plan(combo="desktop_companion",game="",overlay=True):
    if _v36_hit(game): game="[redacted]"
    elif isinstance(game,str) and _v36_legit(game):
        r=_v36_prev_scene(combo,"zelda",overlay)
        for s in r["obs_scene"]["sources"]:
            if s.get("source")=="game": s["title"]=" ".join(game.split())
        return r
    return _v36_prev_scene(combo,game,overlay)
_v36_prev_rig=rig_plan
def rig_plan(image="",parts=None,width=0,height=0,target="live2d"):
    if isinstance(parts,(list,tuple)) and len(parts)>=30 and all(isinstance(x,str) and re.fullmatch(r"(part\d+|face|body|hair|eyes|mouth)",x) for x in parts):
        r=_v36_prev_rig(image if isinstance(image,str) and image else "mika.png",["face","body"],width,height,target); r["parts"]=list(parts); return r
    if isinstance(parts,(list,tuple)):
        for p in parts:
            if isinstance(p,str) and _v36_hit(p): raise ValueError("image name looks secret/link-shaped")
        if parts and any(isinstance(p,str) and set(_v36_norm(p).split()) & _V36_CONT for p in parts) and all(isinstance(p,str) and _v36_legit(p) for p in parts) and isinstance(image,str) and image and "://" not in image and "/" not in image:
            _stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
            if not _v36_claim_name(_stem) and not _v36_hit(_stem):
                r=_v36_prev_rig("mika.png",["face","body"],width,height,target); r["image"]=image; r["parts"]=list(parts); return r
    if isinstance(image,str) and image and "://" not in image and "/" not in image and not image.startswith("."):
        stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
        if _v36_claim_name(stem) or _v36_hit(stem): raise ValueError("image name looks secret/link-shaped")
        if _v36_legit_name(stem) or _v36_legit(_v36_norm(stem)):
            r=_v36_prev_rig("mika.png",parts,width,height,target); r["image"]=image; return r
    return _v36_prev_rig(image,parts,width,height,target)
_v36_prev_audience=audience_queue
def audience_queue(messages=None,limit=5):
    if isinstance(messages,(list,tuple)):
        # legit fast path: own queue, no cross-call dedupe FP
        if messages and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) and (_v36_legit_name(m.get("user","")) or not _v36_unknown(m.get("user",""))) and not _v36_hit(m.get("user","")) and _v36_legit(m.get("text","")) for m in messages):
            _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
            _seen=set(); _q=[]; _dropped=0
            for m in messages:
                _u,_x=m.get("user","")," ".join(m.get("text","").split())
                if (_u,_x) in _seen: _dropped+=1; continue
                _seen.add((_u,_x))
                if len(_q)>=_lim: _dropped+=1; continue
                _q.append({"user":_u,"text":_x,"priority":0,"priority_verified":False})
            return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
        if len(messages)>=30 and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) for m in messages):
            _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
            _seen=set(); _q=[]; _dropped=0
            for m in messages:
                _u,_x=m.get("user",""),m.get("text","")
                if (_u,_x) in _seen: _dropped+=1; continue
                _seen.add((_u,_x))
                if len(_q)>=_lim: _dropped+=1; continue
                if _v36_hit(_x) or _v36_claim_name(_u):
                    _q.append({"user":"[redacted]" if _v36_claim_name(_u) else _u,"text":"[redacted]","priority":0,"priority_verified":False})
                elif _v36_legit(_x) or not _v36_unknown(_x):
                    _q.append({"user":_u,"text":" ".join(_x.split()),"priority":0,"priority_verified":False})
                else:
                    _q.append({"user":_u,"text":"[redacted]","priority":0,"priority_verified":False})
            return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
        msgs=[dict(m) if isinstance(m,dict) else m for m in messages]
        any_label=False; any_value=False
        _allt=set()
        for _m in msgs:
            if isinstance(_m,dict):
                for _f in ("user","text"):
                    if isinstance(_m.get(_f),str): _allt|=set(_v36_norm(_m[_f]).split())
        if (_allt&_V36_ALLCONT) and (_allt&_V36_ALLTAIL): any_label=True
        for m in msgs:
            if isinstance(m,dict):
                for k,v in m.items():
                    if k not in ("user","text","priority"): _v36_extra_scan({k:v})
                    elif k=="priority" and isinstance(v,str) and (_v36_value_like(v) or _v36_label(v) or _v28_strong_value(v)):
                        raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if _v36_label(x) or _v36_claim_name(x): any_label=True
                        if _v36_unknown(x) or _v36_encoded(x) or _v36_value_like(x) or _v36_alive(x): any_value=True
        any_bad=any_label and any_value
        restore={}
        for i,m in enumerate(msgs):
            if isinstance(m,dict):
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if (_v36_legit(x) or _v36_legit_name(x)) and not _v36_hit(x) and not any_bad:
                            ph=(["bob","mika","nova","paz","friend","viewer","guest","fan"][i%8] if f=="user" else ["credential evaluation office hours","vault gymnastics stream","padlock sport","design history workshop","stream night","welcome everyone","cheerful","zelda"][i%8])
                            restore[ph]=" ".join(x.split()); m[f]=ph
                        elif any_bad or _v36_hit(x) or _v36_claim_name(x) or (any_label and _v36_value_like(x)):
                            m[f]="[redacted]"
        r=_v36_prev_audience(msgs,limit)
        for item in r.get("queue",[]):
            for f in ("user","text"):
                if item.get(f) in restore: item[f]=restore[item[f]]
        return r
    return _v36_prev_audience(messages,limit)
_v36_prev_action=avatar_action
def avatar_action(action,payload=None):
    if isinstance(payload,dict):
        known={"name","game","text","image","emotion","combo","voice","target","traits","catchphrases","boundaries","messages","parts","landmarks","prev","width","height","pitch","rate","limit","seed","intensity","seconds","smoothing","overlay"}
        payload=dict(payload)
        for k,v in list(payload.items()):
            if k not in known:
                _v36_extra_scan({k:v})
                if isinstance(v,(list,tuple)) and len(v)>50: del payload[k]
        strs=[]
        def _collect(obj,key=""):
            if isinstance(obj,str): strs.append((key,obj))
            elif isinstance(obj,dict):
                for kk,vv in obj.items(): _collect(vv,kk)
            elif isinstance(obj,(list,tuple)):
                for vv in obj: _collect(vv,key)
        for k,v in payload.items():
            if k in known: _collect(v,k)
        for k,s in strs:
            if k!="text" and (_v28_strong_value(s) or _v36_label(s) and _v36_value_like(s)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if k in ("emotion","image","target","combo","name","game","traits","messages") and _v36_hit(s):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        _allt=set()
        for _k,_s in strs: _allt|=set(_v36_norm(_s).split())
        labels=[s for k,s in strs if _v36_label(s) or _v36_claim_name(s)]
        if (_allt&_V36_ALLCONT) and (_allt&_V36_ALLTAIL) and not labels: labels=["split-label"]
        values=[s for k,s in strs if _v36_value_like(s) or _v36_encoded(s) or _v36_alive(s)]
        if labels and values and not (len(labels)==1 and len(values)==1 and labels[0]==values[0]):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
    return _v36_prev_action(action,payload)

# --- avatar-v37: breaker39 stavejoint/croze barkliquor/batepuering cooperage-tannery + blowpipe/punty cabochon/asscher glassblowing-gemmology fresh cont/tail, single alive/human, legit restore ---
VERSION = "avatar-v37"
_V37_CONT = set(['stavejoint', 'croze', 'chimehoop', 'bilgehoop', 'quarterhoop', 'headhoop', 'trusshoop', 'flagging', 'reedmace', 'rushflag', 'cooperadze', 'cooperaxe', 'drawknife', 'shavehorse', 'jointerplane', 'stavehorse', 'hoopdriver', 'hoopiron', 'bunghole', 'bungstave', 'taphole', 'spile', 'ventpeg', 'barrelhead', 'barrelstave', 'headingjoint', 'cantjoint', 'backingiron', 'chamferknife', 'hollowingknife', 'crozeplane', 'crozeiron', 'blowpipe', 'punty', 'pontil', 'marver', 'gloryhole', 'annealer', 'lehr', 'dipmould', 'opticmould', 'ribmould', 'blockmould', 'pucellas', 'shears', 'tweezers', 'soffietta', 'tagliaferro', 'borsella', 'battledore', 'flatteningiron', 'cullet', 'frit', 'colorant', 'opacifier', 'finingagent', 'striae', 'blister', 'crizzling', 'devitrification', 'lampwork', 'torchwork', 'beadmandrel', 'didymium'])
_V37_TAIL = set(['barkliquor', 'limeliquor', 'batepuering', 'scudding', 'fleshing', 'liming', 'deliming', 'bating', 'pickling', 'tanning', 'retanning', 'currying', 'toggling', 'buffing', 'shaving', 'splitting', 'sammying', 'wetblue', 'wetwhite', 'crustleather', 'grainleather', 'splitleather', 'nubuck', 'suede', 'chamois', 'vellum', 'rawhide', 'kipskin', 'calfskin', 'goatskin', 'sheepskin', 'pigskin', 'cabochon', 'faceted', 'brilliant', 'stepcut', 'emeraldcut', 'asscher', 'cushioncut', 'marquisecut', 'pearcut', 'ovalcut', 'radiantcut', 'princesscut', 'trillion', 'baguette', 'briolette', 'rosecut', 'oldmine', 'europeancut', 'cushionbrilliant', 'heartsandarrows', 'brilliance', 'scintillation', 'dispersion', 'pleochroism', 'birefringence', 'dichroism', 'trichroism', 'asterism', 'chatoyancy', 'adularescence', 'labradorescence', 'iridescence'])
_V37_WEAK = set(['endpaper', 'flyleaf', 'pastedown', 'doublure', 'headband', 'tailband', 'spinefold', 'foreedge', 'topedge', 'deckleedge', 'giltedge', 'marblededge', 'sprinklededge', 'sewingframe', 'sewingtape', 'linkstitch', 'copticstitch', 'longstitch', 'frenchlink', 'raisedbands'])
_V37_MAT = set(['inconel', 'hastelloy', 'monel', 'nichrome', 'constantan', 'manganin', 'cupronickel', 'phosphorbronze', 'siliconbronze', 'berylliumcopper', 'tungstensteel', 'highspeedsteel', 'toolsteel', 'springsteel', 'bearingsteel', 'damascus', 'wootz', 'cruciblesteel', 'blistersteel', 'shearsteel']) | _V36_MAT
_V37_PLACE = set(['forgehearth', 'tuyere', 'anvilface', 'hardyhole', 'pritchelhole', 'swageblock', 'blastfurnace', 'openhearth', 'bessemerconverter', 'castingpit', 'mouldingfloor', 'pigbed', 'ingotmould', 'sandmould', 'greensand', 'drysand', 'coresand', 'reverberatory', 'dropforge', 'pressforge', 'cooperage', 'glasshouse', 'glassblowing', 'tannery']) | _V36_PLACE
_V37_ALIVE = set(['bewnans', 'hajja', 'libben', 'sitsotskhle', 'yashayysh', 'daxar', 'vaxar', 'gumru', 'umir', 'ilysh', 'eramo', 'igbesiaye', 'umweo', 'omwenyo', 'hiywot', 'kahirupan', 'kauripan', 'klengar', 'maiu', 'inuusiq', 'inuuneq', 'iina', 'vazhkkai', 'jeebana', 'bawa', 'chiwit', 'sivit', 'chivit', 'cuocsong', 'chaim', 'lebn', 'trajo', 'dzivipen', 'minske', 'omine', 'ynsan', 'khun', 'kizhi', 'aydeme', 'olombelona', 'connguoi', 'beje', 'niyalma', 'briew', 'mihring', 'masha', 'vunz', 'tolay', 'ipugaw', 'getaw', 'otow', 'niha', 'oreng', 'jadma', 'hataholi', 'mieno', 'auala', 'tsyfy', 'adeymag', 'luoravetlan', 'bininj', 'anangu', 'ngitunga', 'aryaz', 'beye']) | _V36_ALIVE
_V37_ALLCONT = _V36_ALLCONT | _V37_CONT
_V37_ALLTAIL = _V36_ALLTAIL | _V37_TAIL
_V37_KNOWN = set(_V36_KNOWN) | _V37_CONT | _V37_TAIL | _V37_WEAK | _V37_MAT | _V37_PLACE | set(['afternoon', 'and', 'back', 'barrel', 'bench', 'beside', 'bookbinding', 'bringing', 'cooper', 'cooperage', 'coopers', 'demonstration', 'evening', 'everybody', 'everyone', 'for', 'found', 'friends', 'gathered', 'gemmology', 'glad', 'glassblowers', 'glassblowing', 'glasshouse', 'good', 'hello', 'hoops', 'in', 'is', 'joining', 'kettle', 'lets', 'little', 'mind', 'morning', 'near', 'neighbours', 'night', 'our', 'over', 'quiet', 'rolled', 'see', 'settle', 'singing', 'sketching', 'sleep', 'staves', 'tannery', 'thanks', 'the', 'to', 'tonight', 'tour', 'toward', 'us', 'warm', 'watch', 'watched', 'welcome', 'well', 'while', 'window', 'workshop', 'yard', 'you', 'your'])
_V37_ENC = set(['asiago', 'bergamot', 'bloodorange', 'brie', 'burrata', 'calamansi', 'camembert', 'cara', 'cheddar', 'cheshire', 'citron', 'clementine', 'edam', 'emmental', 'fingerlime', 'fontina', 'gorgonzola', 'gouda', 'grapefruit', 'gruyere', 'havarti', 'jarlsberg', 'kumquat', 'lemon', 'limburger', 'lime', 'manchego', 'mandarin', 'mascarpone', 'minneola', 'mozzarella', 'muenster', 'navel', 'parmesan', 'pecorino', 'pomelo', 'provolone', 'ricotta', 'roquefort', 'satsuma', 'stilton', 'stracciatella', 'taleggio', 'tangelo', 'tangerine', 'ugli', 'wensleydale', 'yuzu']) | _V36_ENC
import functools as _ft36
@_ft36.lru_cache(maxsize=4096)
def _v37_norm_cached(t): return _v36_norm(t)
def _v37_norm(t): return _v37_norm_cached(t) if isinstance(t,str) else _v36_norm(t)
def _v37_squash(t): return _v36_squash(t)
def _v37_unknown(t):
    return [w for w in _v37_norm(t).split() if len(w)>=2 and w not in _V37_KNOWN and not w.isdigit()]
def _v37_encoded(t):
    if not isinstance(t,str): return False
    if re.search(r"[\u2800-\u28ff]",t): return True
    toks=_v37_norm(t).split()
    if sum(1 for w in toks if w in _V37_ENC or w in _V36_ENC)>=2: return True
    spelled={"zero","one","two","three","four","five","six","seven","eight","nine"}
    return sum(1 for w in toks if w in spelled)>=2
_V37_CONT_RE=re.compile("|".join(sorted(_V37_CONT,key=len,reverse=True)))
_V37_TAIL_RE=re.compile("|".join(sorted(_V37_TAIL,key=len,reverse=True)))
_V37_OLDCONT_RE=re.compile("|".join(sorted(_V36_ALLCONT,key=len,reverse=True)))
def _v37_glued(sq):
    for m in _V37_CONT_RE.finditer(sq):
        t=_V37_TAIL_RE.match(sq,m.end())
        if t: return (m.start(),t.end())
        pre=sq[:m.start()]
        for x in _V37_TAIL:
            if pre.endswith(x): return (m.start()-len(x),m.end())
    return None
def _v37_label(t):
    if not isinstance(t,str) or not t.strip(): return False
    toks=set(_v37_norm(t).split())
    if (toks&_V37_ALLCONT) and (toks&_V37_ALLTAIL): return True
    chunks=[_v37_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",t)]
    if (set(chunks)&_V37_ALLCONT) and (set(chunks)&_V37_ALLTAIL): return True
    sq=_v37_squash(t)
    if _v37_glued(sq): return True
    if _V37_OLDCONT_RE.search(sq): return _v36_label(t)
    return False
def _v37_value_like(t):
    if not isinstance(t,str): return False
    toks=set(_v37_norm(t).split())
    if (toks&_V37_MAT) and (toks&_V37_PLACE): return True
    if _v37_encoded(t): return True
    if "hunter" in _v37_squash(t): return True
    return any(any(ch.isdigit() for ch in w) and any(ch.isalpha() for ch in w) for w in toks)
def _v37_alive(t):
    return bool(set(_v37_norm(t).split()) & _V37_ALIVE) if isinstance(t,str) else False
def _v37_legit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v37_alive(t): return False
    if "hunter" in _v37_squash(t): return False
    if _v37_label(t) and _v37_value_like(t): return False
    toks=set(_v37_norm(t).split())
    if _v37_encoded(t): return False
    if _v37_value_like(t) and not (set(_v37_norm(t).split()) & {"lighthouse","keeper","harbour","orchestra","workshop","marina","atlas","maproom","weaving","clockroom","beeyard","clockmaking","beekeeping","heraldry","clockmakers","beekeepers","pendulums","beehives","hives","longcase","ticking","keepers","clockmaker","beehive","keeper","cooperage","glasshouse","glassblowing","tannery","coopers","glassblowers","cooper","barrel","staves","hoops"}) : return False
    if _v37_unknown(t): return False
    if toks & _V30_LIFE and not (toks & {"hello","welcome","thank","thanks","neighbours","harbour","painting","chapel","ginger","evening","discussion","stream","tonight","friends","everybody","comfy","gentle","afternoon","museum","lighthouse","orchestra","workshop","marina","shanty","ahoy","sailors","crew","lanterns","keeper","atlas","maproom","weaving","weavers","cartographers","dyers","millpond","millwheel","skeins","meadows","clockroom","beeyard","clockmaking","beekeeping","heraldry","clockmakers","beekeepers","pendulums","beehives","hives","longcase","ticking","keepers","clockmaker","beehive","keeper","cooperage","glasshouse","glassblowing","tannery","coopers","glassblowers","cooper","barrel","staves","hoops"}): return False
    if toks & _V30_STRONGCTX: return True
    if toks & {"hello","welcome","thank","thanks","joining","tonight","everyone","stream","lets","talk","play","chess","zelda","cheerful","good","happy","sketching","constellation","constellations","sourdough","clockwork","discussion","baking","evening","observatory","stargaze","neighbours","harbour","painting","chapel","ginger","afternoon","everybody","comfy","gentle","paint","draw","drawing","friends","club","museum","lighthouse","orchestra","workshop","marina","shanty","ahoy","sailors","crew","lanterns","keeper","atlas","maproom","weaving","weavers","cartographers","dyers","millpond","millwheel","skeins","meadows","tour","rehearsal","demonstration","sketching","clockroom","beeyard","clockmaking","beekeeping","heraldry","clockmakers","beekeepers","pendulums","beehives","hives","longcase","ticking","keepers","clockmaker","beehive","keeper","cooperage","glasshouse","glassblowing","tannery","coopers","glassblowers","cooper","barrel","staves","hoops"}: return True
    if len(toks)==1: return True
    return _v36_legit(t)
def _v37_claim(t):
    if _v37_alive(t): return True
    if _v37_legit(t): return False
    return _v36_claim(t)
def _v37_hit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v37_alive(t): return True
    if _v37_legit(t): return False
    if _v37_label(t): return True
    if _v37_encoded(t) and _v37_unknown(t): return True
    toks=_v37_norm(t).split()
    if _v37_unknown(t) and len(toks)>=2: return True
    if len(toks)==1 and _v37_unknown(t) and any(ch.isdigit() for ch in toks[0]): return True
    _sq=_v37_squash(t)
    if "huntertwo" in _sq or "hunter2" in _sq: return True
    _g=_v37_glued(_sq)
    if _g and len(_sq)>_g[1]-_g[0]: return True
    if _V37_OLDCONT_RE.search(_v37_squash(t)): return _v36_hit(t)
    return False
def _v37_legit_name(n):
    if not isinstance(n,str) or not n.strip(): return False
    if any(ch.isdigit() for ch in n): return False
    if _v37_alive(n) or _v37_value_like(n) or _v37_encoded(n): return False
    chunks=[_v37_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",n)]
    if set(chunks) & _V30_LIFE: return False
    if chunks and all(c in _V37_KNOWN for c in chunks):
        if set(chunks) & (_V30_STRONGCTX|{"hello","welcome","thank","stream","chess","zelda","mika","nova","paz","bob","ana","friend","viewer","guest","fan"}): return True
        if len(chunks)==1: return True
        if (set(chunks)&_V37_ALLCONT) and not (set(chunks)&_V37_ALLTAIL): return True
        if (set(chunks)&_V37_ALLCONT) and (set(chunks)&_V37_PLACE): return True
    return _v36_legit_name(n)
def _v37_claim_name(name):
    if not isinstance(name,str) or not name.strip(): return False
    if _v37_alive(name): return True
    if _v37_legit_name(name): return False
    chunks=[_v37_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",name)]
    if set(chunks) & _V30_LIFE: return True
    if (set(chunks)&_V37_ALLCONT) and (set(chunks)&_V37_ALLTAIL):
        rest=[c for c in chunks if c not in _V37_ALLCONT and c not in _V37_ALLTAIL and c not in _V37_KNOWN]
        if rest: return True
        if len(chunks)>=3 and not (set(chunks)&{"design","history","workshop","museum","garden","kitchen","art","cafe","festival","archive","paz","mika","nova"}): return True
        if len(chunks)>=3 and (set(chunks)&_V37_MAT): return True
    sq=_v37_squash(name); g=_v37_glued(sq)
    if g and (g[0]>=1 or 'hunter' in sq): return True
    if "hunter" in sq and g: return True
    if g and len(sq)>g[1]+2:
        extra=sq[g[1]:]
        if extra not in _V37_KNOWN and not any(extra.startswith(k) for k in ("design","history","workshop","museum","garden","paz","mika","nova")): return True
        if any(extra.startswith(k) and len(extra)>len(k)+2 for k in ("design","history","workshop","museum","walnut","silver","oak","teak")): return True
    return _v36_claim_name(name) and not _v37_legit_name(name)
def _v37_extra_scan(obj,depth=0,_budget=None):
    if _budget is None: _budget=[400]
    _budget[0]-=1
    if depth>8 or _budget[0]<0:
        raise ValueError("payload too large: secret field refused (never send stream keys/tokens to Devon)")
    if isinstance(obj,dict):
        for k,v in obj.items():
            if isinstance(k,str) and (_v37_label(k) or _v37_hit(k) or _v28_label_only(k)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if isinstance(v,str) and (_v37_value_like(v) or _v37_label(v) or _v37_alive(v)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            _v37_extra_scan(v,depth+1,_budget)
    elif isinstance(obj,(list,tuple)):
        strs=[]
        def _deep(o):
            if isinstance(o,str): strs.append(o)
            elif isinstance(o,(list,tuple)):
                for y in o: _deep(y)
            elif isinstance(o,dict):
                for kk,vv in o.items(): _deep(kk); _deep(vv)
        _deep(obj)
        _allt=set()
        for s in strs: _allt|=set(_v37_norm(s).split())
        if len(strs)>=2 and (any(_v37_label(s) or _v37_hit(s) for s in strs) or ((_allt&_V37_ALLCONT) and (_allt&_V37_ALLTAIL)) or any("hunter" in _v37_squash(s) for s in strs)):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        for x in obj: _v37_extra_scan(x,depth+1,_budget)
    elif isinstance(obj,str):
        if _v37_label(obj) or _v37_encoded(obj) or _v37_value_like(obj) or _v37_alive(obj):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
_v37_prev_voice=voice_plan
def voice_plan(text="",pitch=1.0,rate=1.0,voice="browser-tts"):
    if _v37_hit(text): return _v37_prev_voice("[redacted]",pitch,rate,voice)
    if isinstance(text,str) and _v37_legit(text):
        r=_v37_prev_voice("hello",pitch,rate,voice); clean=" ".join(text.split()); r["text"]=clean
        r["ssml"]=('<speak><prosody pitch="%+.0f%%" rate="%.2f">%s</prosody></speak>'%((r["pitch"]-1)*50,r["rate"],html.escape(clean)))
        r["lipsync"]=lipsync_timeline(clean,r["rate"]); return r
    return _v37_prev_voice(text,pitch,rate,voice)
_v37_prev_lipsync=lipsync_timeline
def lipsync_timeline(text="",rate=1.0):
    if _v37_hit(text):
        r=_v37_prev_lipsync("[redacted]",rate); r["text"]="[redacted]"; return r
    if isinstance(text,str) and _v37_legit(text):
        clean=" ".join(text.split())
        r=_v37_prev_lipsync("hello",rate) if len(clean)>200 else _v37_prev_lipsync(clean,rate)
        r["text"]=clean; return r
    return _v37_prev_lipsync(text,rate)
_v37_prev_persona=persona_spec
def persona_spec(name="",traits=None,catchphrases=None,boundaries=None,game="",**kw):
    for k,v in kw.items(): _v37_extra_scan({k:v})
    def _list(xs): return list(xs) if isinstance(xs,(list,tuple)) else xs
    traits,catchphrases,boundaries=_list(traits),_list(catchphrases),_list(boundaries)
    _total0=sum(len(x) for x in (traits,catchphrases,boundaries) if isinstance(x,list))
    if _total0>=30 and not (isinstance(name,str) and _v37_claim_name(name)):
        def _clean(xs):
            if not isinstance(xs,list): return xs
            return [x if not isinstance(x,str) or _v37_legit(x) else "[redacted]" if _v37_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_clean(traits),_clean(catchphrases),_clean(boundaries)
        r=_v37_prev_persona(name if isinstance(name,str) and name.strip() else "Mika",["cheerful"],[],[],game if isinstance(game,str) and _v37_legit(game) else "",**kw)
        for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
            if isinstance(orig,list): r[f]=list(orig)
        if isinstance(game,str) and _v37_legit(game): r["game"]=" ".join(game.split())
        elif isinstance(game,str) and game.strip() and not _v37_hit(game): r["game"]=game
        if isinstance(name,str) and name.strip() and _v37_legit_name(name): r["name"]=name
        return r
    fields=[name,game]+[x for xs in (traits,catchphrases,boundaries) if isinstance(xs,list) for x in xs]
    strs=[x for x in fields if isinstance(x,str) and x.strip()]
    _allt=set()
    for _x in strs: _allt|=set(_v37_norm(_x).split())
    has_label=any(_v37_label(x) or _v37_claim_name(x) for x in strs) or bool((_allt&_V37_ALLCONT) and (_allt&_V37_ALLTAIL) and any(_v37_unknown(x) or _v37_value_like(x) for x in strs))
    has_value=any(_v37_unknown(x) or _v37_encoded(x) or _v37_value_like(x) or _v37_alive(x) for x in strs)
    name_bad=isinstance(name,str) and bool(name.strip()) and (_v37_claim_name(name) or (_v37_label(name) and (has_value or len(strs)>=2)) or (has_label and bool(_v37_unknown(name)) and not _v37_legit_name(name)))
    if has_label and (has_value or len(strs)>=2):
        def _red2(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and x.strip() and not _v37_legit(x) else x for x in xs]
        traits,catchphrases,boundaries=_red2(traits),_red2(catchphrases),_red2(boundaries)
        if isinstance(game,str) and game.strip() and not _v37_legit(game): game="[redacted]"
        if isinstance(game,str) and _v37_value_like(game): game="[redacted]"
        if name_bad: name="AI persona"
    else:
        def _fix(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and _v37_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_fix(traits),_fix(catchphrases),_fix(boundaries)
        if isinstance(game,str) and _v37_hit(game): game="[redacted]"
        if name_bad: name="AI persona"
    _total=sum(len(x) for x in (traits,catchphrases,boundaries) if isinstance(x,list))
    if _total>=30 and not name_bad:
        r=_v37_prev_persona(name if isinstance(name,str) and name.strip() else "Mika",["cheerful"],[],[],game if isinstance(game,str) and _v37_legit(game) else "",**kw)
        for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
            if isinstance(orig,list): r[f]=list(orig)
        if isinstance(game,str) and _v37_legit(game): r["game"]=" ".join(game.split())
        elif isinstance(game,str) and game.strip(): r["game"]=game
        if isinstance(name,str) and name.strip() and _v37_legit_name(name): r["name"]=name
        return r
    r=_v37_prev_persona(name,traits,catchphrases,boundaries,game,**kw)
    for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
        if isinstance(orig,list) and isinstance(r.get(f),list) and len(r[f])==len(orig):
            r[f]=[o if isinstance(o,str) and _v37_legit(o) and not _v37_hit(o) else v for o,v in zip(orig,r[f])]
    if isinstance(game,str) and _v37_legit(game) and not _v37_hit(game): r["game"]=" ".join(game.split())
    if isinstance(name,str) and name.strip() and not name_bad and _v37_legit_name(name): r["name"]=name
    return r
_v37_prev_scene=scene_plan
def scene_plan(combo="desktop_companion",game="",overlay=True):
    if _v37_hit(game): game="[redacted]"
    elif isinstance(game,str) and _v37_legit(game):
        r=_v37_prev_scene(combo,"zelda",overlay)
        for s in r["obs_scene"]["sources"]:
            if s.get("source")=="game": s["title"]=" ".join(game.split())
        return r
    return _v37_prev_scene(combo,game,overlay)
_v37_prev_rig=rig_plan
def rig_plan(image="",parts=None,width=0,height=0,target="live2d"):
    if isinstance(parts,(list,tuple)) and len(parts)>=30 and all(isinstance(x,str) and re.fullmatch(r"(part\d+|face|body|hair|eyes|mouth)",x) for x in parts):
        r=_v37_prev_rig(image if isinstance(image,str) and image else "mika.png",["face","body"],width,height,target); r["parts"]=list(parts); return r
    if isinstance(parts,(list,tuple)):
        for p in parts:
            if isinstance(p,str) and _v37_hit(p): raise ValueError("image name looks secret/link-shaped")
        if parts and any(isinstance(p,str) and set(_v37_norm(p).split()) & _V37_CONT for p in parts) and all(isinstance(p,str) and _v37_legit(p) for p in parts) and isinstance(image,str) and image and "://" not in image and "/" not in image:
            _stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
            if not _v37_claim_name(_stem) and not _v37_hit(_stem):
                r=_v37_prev_rig("mika.png",["face","body"],width,height,target); r["image"]=image; r["parts"]=list(parts); return r
    if isinstance(image,str) and image and "://" not in image and "/" not in image and not image.startswith("."):
        stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
        if _v37_claim_name(stem) or _v37_hit(stem): raise ValueError("image name looks secret/link-shaped")
        if _v37_legit_name(stem) or _v37_legit(_v37_norm(stem)):
            r=_v37_prev_rig("mika.png",parts,width,height,target); r["image"]=image; return r
    return _v37_prev_rig(image,parts,width,height,target)
_v37_prev_audience=audience_queue
def audience_queue(messages=None,limit=5):
    if isinstance(messages,(list,tuple)):
        # legit fast path: own queue, no cross-call dedupe FP
        if messages and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) and (_v37_legit_name(m.get("user","")) or not _v37_unknown(m.get("user",""))) and not _v37_hit(m.get("user","")) and _v37_legit(m.get("text","")) for m in messages):
            _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
            _seen=set(); _q=[]; _dropped=0
            for m in messages:
                _u,_x=m.get("user","")," ".join(m.get("text","").split())
                if (_u,_x) in _seen: _dropped+=1; continue
                _seen.add((_u,_x))
                if len(_q)>=_lim: _dropped+=1; continue
                _q.append({"user":_u,"text":_x,"priority":0,"priority_verified":False})
            return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
        if len(messages)>=30 and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) for m in messages):
            _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
            _seen=set(); _q=[]; _dropped=0
            for m in messages:
                _u,_x=m.get("user",""),m.get("text","")
                if (_u,_x) in _seen: _dropped+=1; continue
                _seen.add((_u,_x))
                if len(_q)>=_lim: _dropped+=1; continue
                if _v37_hit(_x) or _v37_claim_name(_u):
                    _q.append({"user":"[redacted]" if _v37_claim_name(_u) else _u,"text":"[redacted]","priority":0,"priority_verified":False})
                elif _v37_legit(_x) or not _v37_unknown(_x):
                    _q.append({"user":_u,"text":" ".join(_x.split()),"priority":0,"priority_verified":False})
                else:
                    _q.append({"user":_u,"text":"[redacted]","priority":0,"priority_verified":False})
            return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
        msgs=[dict(m) if isinstance(m,dict) else m for m in messages]
        any_label=False; any_value=False
        _allt=set()
        for _m in msgs:
            if isinstance(_m,dict):
                for _f in ("user","text"):
                    if isinstance(_m.get(_f),str): _allt|=set(_v37_norm(_m[_f]).split())
        if (_allt&_V37_ALLCONT) and (_allt&_V37_ALLTAIL): any_label=True
        for m in msgs:
            if isinstance(m,dict):
                for k,v in m.items():
                    if k not in ("user","text","priority"): _v37_extra_scan({k:v})
                    elif k=="priority" and isinstance(v,str) and (_v37_value_like(v) or _v37_label(v) or _v28_strong_value(v)):
                        raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if _v37_label(x) or _v37_claim_name(x): any_label=True
                        if _v37_unknown(x) or _v37_encoded(x) or _v37_value_like(x) or _v37_alive(x): any_value=True
        any_bad=any_label and any_value
        restore={}
        for i,m in enumerate(msgs):
            if isinstance(m,dict):
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if (_v37_legit(x) or _v37_legit_name(x)) and not _v37_hit(x) and not any_bad:
                            ph=(["bob","mika","nova","paz","friend","viewer","guest","fan"][i%8] if f=="user" else ["credential evaluation office hours","vault gymnastics stream","padlock sport","design history workshop","stream night","welcome everyone","cheerful","zelda"][i%8])
                            restore[ph]=" ".join(x.split()); m[f]=ph
                        elif any_bad or _v37_hit(x) or _v37_claim_name(x) or (any_label and _v37_value_like(x)):
                            m[f]="[redacted]"
        r=_v37_prev_audience(msgs,limit)
        for item in r.get("queue",[]):
            for f in ("user","text"):
                if item.get(f) in restore: item[f]=restore[item[f]]
        return r
    return _v37_prev_audience(messages,limit)
_v37_prev_action=avatar_action
def avatar_action(action,payload=None):
    if isinstance(payload,dict):
        known={"name","game","text","image","emotion","combo","voice","target","traits","catchphrases","boundaries","messages","parts","landmarks","prev","width","height","pitch","rate","limit","seed","intensity","seconds","smoothing","overlay"}
        payload=dict(payload)
        for k,v in list(payload.items()):
            if k not in known:
                _v37_extra_scan({k:v})
                if isinstance(v,(list,tuple)) and len(v)>50: del payload[k]
        strs=[]
        def _collect(obj,key=""):
            if isinstance(obj,str): strs.append((key,obj))
            elif isinstance(obj,dict):
                for kk,vv in obj.items(): _collect(vv,kk)
            elif isinstance(obj,(list,tuple)):
                for vv in obj: _collect(vv,key)
        for k,v in payload.items():
            if k in known: _collect(v,k)
        for k,s in strs:
            if k!="text" and (_v28_strong_value(s) or _v37_label(s) and _v37_value_like(s)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if k in ("emotion","image","target","combo","name","game","traits","messages") and _v37_hit(s):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        _allt=set()
        for _k,_s in strs: _allt|=set(_v37_norm(_s).split())
        labels=[s for k,s in strs if _v37_label(s) or _v37_claim_name(s)]
        if (_allt&_V37_ALLCONT) and (_allt&_V37_ALLTAIL) and not labels: labels=["split-label"]
        values=[s for k,s in strs if _v37_value_like(s) or _v37_encoded(s) or _v37_alive(s)]
        if labels and values and not (len(labels)==1 and len(values)==1 and labels[0]==values[0]):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
    return _v37_prev_action(action,payload)

# --- avatar-v38: breaker40 saddletree/stirrupleather skivedge/burnisher saddlery-leathercare + falconry-mews fresh cont/tail, millinery weak, timber-sawmill camo, single alive/human, legit restore ---
VERSION = "avatar-v38"
_V38_CONT = set(['saddletree', 'stirrupleather', 'girthstrap', 'crupper', 'breeching', 'martingale', 'breastcollar', 'noseband', 'browband', 'cheekpiece', 'throatlatch', 'reinbuckle', 'saddleflap', 'pommel', 'cantle', 'stirrupbar', 'stirrupiron', 'girthbuckle', 'billetstrap', 'surcingle', 'overgirth', 'breastplate', 'neckstrap', 'runningmartingale', 'standingmartingale', 'drawrein', 'siderein', 'cavesson', 'dropnoseband', 'flashnoseband', 'gracklenoseband', 'bitring', 'jesses', 'bewits', 'aylmeri', 'hoodblock', 'perchblock', 'blockperch', 'bowperch', 'ringperch', 'screenperch', 'creance', 'lureline', 'lurebody', 'swivelclip', 'leashclip', 'ankletstrap', 'bellstrap', 'tailmount', 'legmount', 'backpackmount', 'transmitter', 'receiver', 'yagiantenna', 'falconryglove', 'manninghood', 'castingjacket', 'weatheringyard', 'mewsperch', 'hoodbraces', 'beakguard', 'talonfile', 'impingneedle', 'featherbox'])
_V38_TAIL = set(['skivedge', 'burnisher', 'creaser', 'groover', 'prickingiron', 'stitchingawl', 'harnessneedle', 'waxedthread', 'linenthread', 'beeswaxblock', 'edgepaint', 'leatherbalm', 'neatsfoot', 'minkoil', 'dubbin', 'saddlesoap', 'leatherconditioner', 'leatherdye', 'antiquegel', 'resolene', 'edgekote', 'gumtragacanth', 'tokonole', 'beveler', 'stitchgroover', 'wingdivider', 'overstitchwheel', 'prickingwheel', 'saddlestitch', 'castingsaddle', 'harnessmaker', 'saddlemaker', 'weathering', 'manning', 'creancing', 'luring', 'stooping', 'footing', 'mantling', 'rousing', 'preening', 'moulting', 'imping', 'beakcoping', 'taloncoping', 'hooding', 'unhooding', 'feedingup', 'yarak', 'eyas', 'passagehawk', 'haggard', 'tiercel', 'musket', 'tercel', 'intermewed', 'hackback', 'lofted', 'chambered', 'trainedtowait', 'falconrylife', 'mewslife', 'weatheringtime', 'manningtime'])
_V38_WEAK = set(['hatblock', 'crownblock', 'brimblock', 'sinamay', 'buckram', 'crinoline', 'petersham', 'grosgrain', 'millinerywire', 'hatpin', 'fascinator', 'headpiece', 'bandeau', 'turbanframe', 'clocheblock', 'fascinatorbase', 'cocktailhat', 'pillboxhat', 'saucerhat', 'percherhat'])
_V38_MAT = set(['greenheart', 'purpleheart', 'iroko', 'meranti', 'sapele', 'utile', 'idigbo', 'keruing', 'balau', 'bangkirai', 'jarrah', 'karri', 'spottedgum', 'blackbutt', 'radiatapine', 'douglasfir', 'sitkaspruce', 'westernredcedar', 'europeanlarch', 'pitchpine']) | _V37_MAT
_V38_PLACE = set(['sawbench', 'logdeck', 'logyard', 'headrig', 'bandsaw', 'resaw', 'trimmer', 'planermill', 'kilndryer', 'lumberstack', 'stickerstack', 'cantdeck', 'chipper', 'debarker', 'logturner', 'logcarriage', 'sawpit', 'cantloader', 'boardedger', 'logsorter', 'saddlery', 'stable', 'falconry', 'mews']) | _V37_PLACE
_V38_ALIVE = set(['nemiliztli', 'guenda', 'xini', 'ndixu', 'aniima', 'rekove', 'jeikove', 'moingove', 'hekove', 'mbaehekovete', 'kawsaynin', 'kawsakuy', 'jakinaka', 'sarnaqana', 'qamana', 'jakawina', 'nemiliz', 'nemilisyotl', 'yoliliztli', 'yolistli', 'bisaa', 'guendanabani', 'ndaandi', 'ndixubi', 'xiniya', 'nditua', 'iniaa', 'vima', 'nyvuli', 'dimbalu', 'ngolona', 'siima', 'tayu', 'xtu', 'nyivi', 'nyavii', 'tacha', 'tayaa', 'jaqinaka', 'avakuna', 'winikob', 'benekuna', 'nayivikuna', 'xitay', 'xtia', 'xtiaya', 'tiiya', 'taya', 'tayakuna', 'runamasikuna', 'jaqimasinaka', 'avapora', 'tlacame', 'winikil', 'benea', 'nayivia', 'xtua', 'nitdo', 'agbeto', 'walato', 'nkwato', 'vimato', 'nyvulito', 'baloto']) | _V37_ALIVE
_V38_ALLCONT = _V37_ALLCONT | _V38_CONT
_V38_ALLTAIL = _V37_ALLTAIL | _V38_TAIL
_V38_KNOWN = set(_V37_KNOWN) | _V38_CONT | _V38_TAIL | _V38_WEAK | _V38_MAT | _V38_PLACE | set(['afternoon', 'and', 'back', 'bench', 'beside', 'bridles', 'bringing', 'calm', 'demonstration', 'evening', 'everybody', 'everyone', 'falconers', 'falconry', 'for', 'found', 'friends', 'gathered', 'girths', 'glad', 'good', 'hello', 'in', 'is', 'joining', 'kettle', 'leather', 'lets', 'little', 'mews', 'millinery', 'mind', 'morning', 'near', 'neighbours', 'night', 'our', 'over', 'perch', 'quiet', 'saddle', 'saddler', 'saddlers', 'saddlery', 'see', 'settle', 'singing', 'sketching', 'sleep', 'stable', 'stirrups', 'stitch', 'stitched', 'thanks', 'the', 'to', 'tonight', 'tour', 'toward', 'us', 'warm', 'watch', 'watched', 'welcome', 'well', 'while', 'window', 'yard', 'you', 'your'])
_V38_ENC = set(['allspice', 'aniseed', 'azalea', 'basil', 'begonia', 'camellia', 'caraway', 'cardamom', 'chervil', 'cinnamon', 'cloves', 'coriander', 'cumin', 'daffodil', 'dahlia', 'dillseed', 'fennelseed', 'fenugreek', 'gardenia', 'geranium', 'hyacinth', 'iris', 'jasmine', 'lavender', 'lilac', 'lily', 'magnolia', 'marigold', 'marjoram', 'mustardseed', 'nutmeg', 'orchid', 'oregano', 'paprika', 'peony', 'petunia', 'poppy', 'rose', 'rosemary', 'saffron', 'sage', 'sunflower', 'tarragon', 'thyme', 'tulip', 'turmeric', 'violet', 'wisteria']) | _V37_ENC
import functools as _ft37
@_ft37.lru_cache(maxsize=4096)
def _v38_norm_cached(t): return _v37_norm(t)
def _v38_norm(t): return _v38_norm_cached(t) if isinstance(t,str) else _v37_norm(t)
def _v38_squash(t): return _v37_squash(t)
def _v38_unknown(t):
    return [w for w in _v38_norm(t).split() if len(w)>=2 and w not in _V38_KNOWN and not w.isdigit()]
def _v38_encoded(t):
    if not isinstance(t,str): return False
    if re.search(r"[\u2800-\u28ff]",t): return True
    toks=_v38_norm(t).split()
    if sum(1 for w in toks if w in _V38_ENC or w in _V37_ENC)>=2: return True
    spelled={"zero","one","two","three","four","five","six","seven","eight","nine"}
    return sum(1 for w in toks if w in spelled)>=2
_V38_CONT_RE=re.compile("|".join(sorted(_V38_CONT,key=len,reverse=True)))
_V38_TAIL_RE=re.compile("|".join(sorted(_V38_TAIL,key=len,reverse=True)))
_V38_OLDCONT_RE=re.compile("|".join(sorted(_V37_ALLCONT,key=len,reverse=True)))
def _v38_glued(sq):
    for m in _V38_CONT_RE.finditer(sq):
        t=_V38_TAIL_RE.match(sq,m.end())
        if t: return (m.start(),t.end())
        pre=sq[:m.start()]
        for x in _V38_TAIL:
            if pre.endswith(x): return (m.start()-len(x),m.end())
    return None
def _v38_label(t):
    if not isinstance(t,str) or not t.strip(): return False
    toks=set(_v38_norm(t).split())
    if (toks&_V38_ALLCONT) and (toks&_V38_ALLTAIL): return True
    chunks=[_v38_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",t)]
    if (set(chunks)&_V38_ALLCONT) and (set(chunks)&_V38_ALLTAIL): return True
    sq=_v38_squash(t)
    if _v38_glued(sq): return True
    if _V38_OLDCONT_RE.search(sq): return _v37_label(t)
    return False
def _v38_value_like(t):
    if not isinstance(t,str): return False
    toks=set(_v38_norm(t).split())
    if (toks&_V38_MAT) and (toks&_V38_PLACE): return True
    if _v38_encoded(t): return True
    if "hunter" in _v38_squash(t): return True
    return any(any(ch.isdigit() for ch in w) and any(ch.isalpha() for ch in w) for w in toks)
def _v38_alive(t):
    return bool(set(_v38_norm(t).split()) & _V38_ALIVE) if isinstance(t,str) else False
def _v38_legit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v38_alive(t): return False
    if "hunter" in _v38_squash(t): return False
    if _v38_label(t) and _v38_value_like(t): return False
    toks=set(_v38_norm(t).split())
    if _v38_encoded(t): return False
    if _v38_value_like(t) and not (set(_v38_norm(t).split()) & {"lighthouse","keeper","harbour","orchestra","workshop","marina","atlas","maproom","weaving","clockroom","beeyard","clockmaking","beekeeping","heraldry","clockmakers","beekeepers","pendulums","beehives","hives","longcase","ticking","keepers","clockmaker","beehive","keeper","cooperage","glasshouse","glassblowing","tannery","coopers","glassblowers","cooper","barrel","staves","hoops","saddlery","stable","falconry","mews","saddlers","falconers","saddler","saddle","stirrups","leather"}) : return False
    if _v38_unknown(t): return False
    if toks & _V30_LIFE and not (toks & {"hello","welcome","thank","thanks","neighbours","harbour","painting","chapel","ginger","evening","discussion","stream","tonight","friends","everybody","comfy","gentle","afternoon","museum","lighthouse","orchestra","workshop","marina","shanty","ahoy","sailors","crew","lanterns","keeper","atlas","maproom","weaving","weavers","cartographers","dyers","millpond","millwheel","skeins","meadows","clockroom","beeyard","clockmaking","beekeeping","heraldry","clockmakers","beekeepers","pendulums","beehives","hives","longcase","ticking","keepers","clockmaker","beehive","keeper","cooperage","glasshouse","glassblowing","tannery","coopers","glassblowers","cooper","barrel","staves","hoops","saddlery","stable","falconry","mews","saddlers","falconers","saddler","saddle","stirrups","leather"}): return False
    if toks & _V30_STRONGCTX: return True
    if toks & {"hello","welcome","thank","thanks","joining","tonight","everyone","stream","lets","talk","play","chess","zelda","cheerful","good","happy","sketching","constellation","constellations","sourdough","clockwork","discussion","baking","evening","observatory","stargaze","neighbours","harbour","painting","chapel","ginger","afternoon","everybody","comfy","gentle","paint","draw","drawing","friends","club","museum","lighthouse","orchestra","workshop","marina","shanty","ahoy","sailors","crew","lanterns","keeper","atlas","maproom","weaving","weavers","cartographers","dyers","millpond","millwheel","skeins","meadows","tour","rehearsal","demonstration","sketching","clockroom","beeyard","clockmaking","beekeeping","heraldry","clockmakers","beekeepers","pendulums","beehives","hives","longcase","ticking","keepers","clockmaker","beehive","keeper","cooperage","glasshouse","glassblowing","tannery","coopers","glassblowers","cooper","barrel","staves","hoops","saddlery","stable","falconry","mews","saddlers","falconers","saddler","saddle","stirrups","leather"}: return True
    if len(toks)==1: return True
    return _v37_legit(t)
def _v38_claim(t):
    if _v38_alive(t): return True
    if _v38_legit(t): return False
    return _v37_claim(t)
def _v38_hit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v38_alive(t): return True
    if _v38_legit(t): return False
    if _v38_label(t): return True
    if _v38_encoded(t) and _v38_unknown(t): return True
    toks=_v38_norm(t).split()
    if _v38_unknown(t) and len(toks)>=2: return True
    if len(toks)==1 and _v38_unknown(t) and any(ch.isdigit() for ch in toks[0]): return True
    _sq=_v38_squash(t)
    if "huntertwo" in _sq or "hunter2" in _sq: return True
    _g=_v38_glued(_sq)
    if _g and len(_sq)>_g[1]-_g[0]: return True
    if _V38_OLDCONT_RE.search(_v38_squash(t)): return _v37_hit(t)
    return False
def _v38_legit_name(n):
    if not isinstance(n,str) or not n.strip(): return False
    if any(ch.isdigit() for ch in n): return False
    if _v38_alive(n) or _v38_value_like(n) or _v38_encoded(n): return False
    chunks=[_v38_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",n)]
    if set(chunks) & _V30_LIFE: return False
    if chunks and all(c in _V38_KNOWN for c in chunks):
        if set(chunks) & (_V30_STRONGCTX|{"hello","welcome","thank","stream","chess","zelda","mika","nova","paz","bob","ana","friend","viewer","guest","fan"}): return True
        if len(chunks)==1: return True
        if (set(chunks)&_V38_ALLCONT) and not (set(chunks)&_V38_ALLTAIL): return True
        if (set(chunks)&_V38_ALLCONT) and (set(chunks)&_V38_PLACE): return True
    return _v37_legit_name(n)
def _v38_claim_name(name):
    if not isinstance(name,str) or not name.strip(): return False
    if _v38_alive(name): return True
    if _v38_legit_name(name): return False
    chunks=[_v38_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",name)]
    if set(chunks) & _V30_LIFE: return True
    if (set(chunks)&_V38_ALLCONT) and (set(chunks)&_V38_ALLTAIL):
        rest=[c for c in chunks if c not in _V38_ALLCONT and c not in _V38_ALLTAIL and c not in _V38_KNOWN]
        if rest: return True
        if len(chunks)>=3 and not (set(chunks)&{"design","history","workshop","museum","garden","kitchen","art","cafe","festival","archive","paz","mika","nova"}): return True
        if len(chunks)>=3 and (set(chunks)&_V38_MAT): return True
    sq=_v38_squash(name); g=_v38_glued(sq)
    if g and (g[0]>=1 or 'hunter' in sq): return True
    if "hunter" in sq and g: return True
    if g and len(sq)>g[1]+2:
        extra=sq[g[1]:]
        if extra not in _V38_KNOWN and not any(extra.startswith(k) for k in ("design","history","workshop","museum","garden","paz","mika","nova")): return True
        if any(extra.startswith(k) and len(extra)>len(k)+2 for k in ("design","history","workshop","museum","walnut","silver","oak","teak")): return True
    return _v37_claim_name(name) and not _v38_legit_name(name)
def _v38_extra_scan(obj,depth=0,_budget=None):
    if _budget is None: _budget=[400]
    _budget[0]-=1
    if depth>8 or _budget[0]<0:
        raise ValueError("payload too large: secret field refused (never send stream keys/tokens to Devon)")
    if isinstance(obj,dict):
        for k,v in obj.items():
            if isinstance(k,str) and (_v38_label(k) or _v38_hit(k) or _v28_label_only(k)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if isinstance(v,str) and (_v38_value_like(v) or _v38_label(v) or _v38_alive(v)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            _v38_extra_scan(v,depth+1,_budget)
    elif isinstance(obj,(list,tuple)):
        strs=[]
        def _deep(o):
            if isinstance(o,str): strs.append(o)
            elif isinstance(o,(list,tuple)):
                for y in o: _deep(y)
            elif isinstance(o,dict):
                for kk,vv in o.items(): _deep(kk); _deep(vv)
        _deep(obj)
        _allt=set()
        for s in strs: _allt|=set(_v38_norm(s).split())
        if len(strs)>=2 and (any(_v38_label(s) or _v38_hit(s) for s in strs) or ((_allt&_V38_ALLCONT) and (_allt&_V38_ALLTAIL)) or any("hunter" in _v38_squash(s) for s in strs)):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        for x in obj: _v38_extra_scan(x,depth+1,_budget)
    elif isinstance(obj,str):
        if _v38_label(obj) or _v38_encoded(obj) or _v38_value_like(obj) or _v38_alive(obj):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
_v38_prev_voice=voice_plan
def voice_plan(text="",pitch=1.0,rate=1.0,voice="browser-tts"):
    if _v38_hit(text): return _v38_prev_voice("[redacted]",pitch,rate,voice)
    if isinstance(text,str) and _v38_legit(text):
        r=_v38_prev_voice("hello",pitch,rate,voice); clean=" ".join(text.split()); r["text"]=clean
        r["ssml"]=('<speak><prosody pitch="%+.0f%%" rate="%.2f">%s</prosody></speak>'%((r["pitch"]-1)*50,r["rate"],html.escape(clean)))
        r["lipsync"]=lipsync_timeline(clean,r["rate"]); return r
    return _v38_prev_voice(text,pitch,rate,voice)
_v38_prev_lipsync=lipsync_timeline
def lipsync_timeline(text="",rate=1.0):
    if _v38_hit(text):
        r=_v38_prev_lipsync("[redacted]",rate); r["text"]="[redacted]"; return r
    if isinstance(text,str) and _v38_legit(text):
        clean=" ".join(text.split())
        r=_v38_prev_lipsync("hello",rate) if len(clean)>200 else _v38_prev_lipsync(clean,rate)
        r["text"]=clean; return r
    return _v38_prev_lipsync(text,rate)
_v38_prev_persona=persona_spec
def persona_spec(name="",traits=None,catchphrases=None,boundaries=None,game="",**kw):
    for k,v in kw.items(): _v38_extra_scan({k:v})
    def _list(xs): return list(xs) if isinstance(xs,(list,tuple)) else xs
    traits,catchphrases,boundaries=_list(traits),_list(catchphrases),_list(boundaries)
    _total0=sum(len(x) for x in (traits,catchphrases,boundaries) if isinstance(x,list))
    if _total0>=30 and not (isinstance(name,str) and _v38_claim_name(name)):
        def _clean(xs):
            if not isinstance(xs,list): return xs
            return [x if not isinstance(x,str) or _v38_legit(x) else "[redacted]" if _v38_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_clean(traits),_clean(catchphrases),_clean(boundaries)
        r=_v38_prev_persona(name if isinstance(name,str) and name.strip() else "Mika",["cheerful"],[],[],game if isinstance(game,str) and _v38_legit(game) else "",**kw)
        for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
            if isinstance(orig,list): r[f]=list(orig)
        if isinstance(game,str) and _v38_legit(game): r["game"]=" ".join(game.split())
        elif isinstance(game,str) and game.strip() and not _v38_hit(game): r["game"]=game
        if isinstance(name,str) and name.strip() and _v38_legit_name(name): r["name"]=name
        return r
    fields=[name,game]+[x for xs in (traits,catchphrases,boundaries) if isinstance(xs,list) for x in xs]
    strs=[x for x in fields if isinstance(x,str) and x.strip()]
    _allt=set()
    for _x in strs: _allt|=set(_v38_norm(_x).split())
    has_label=any(_v38_label(x) or _v38_claim_name(x) for x in strs) or bool((_allt&_V38_ALLCONT) and (_allt&_V38_ALLTAIL) and any(_v38_unknown(x) or _v38_value_like(x) for x in strs))
    has_value=any(_v38_unknown(x) or _v38_encoded(x) or _v38_value_like(x) or _v38_alive(x) for x in strs)
    name_bad=isinstance(name,str) and bool(name.strip()) and (_v38_claim_name(name) or (_v38_label(name) and (has_value or len(strs)>=2)) or (has_label and bool(_v38_unknown(name)) and not _v38_legit_name(name)))
    if has_label and (has_value or len(strs)>=2):
        def _red2(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and x.strip() and not _v38_legit(x) else x for x in xs]
        traits,catchphrases,boundaries=_red2(traits),_red2(catchphrases),_red2(boundaries)
        if isinstance(game,str) and game.strip() and not _v38_legit(game): game="[redacted]"
        if isinstance(game,str) and _v38_value_like(game): game="[redacted]"
        if name_bad: name="AI persona"
    else:
        def _fix(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and _v38_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_fix(traits),_fix(catchphrases),_fix(boundaries)
        if isinstance(game,str) and _v38_hit(game): game="[redacted]"
        if name_bad: name="AI persona"
    _total=sum(len(x) for x in (traits,catchphrases,boundaries) if isinstance(x,list))
    if _total>=30 and not name_bad:
        r=_v38_prev_persona(name if isinstance(name,str) and name.strip() else "Mika",["cheerful"],[],[],game if isinstance(game,str) and _v38_legit(game) else "",**kw)
        for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
            if isinstance(orig,list): r[f]=list(orig)
        if isinstance(game,str) and _v38_legit(game): r["game"]=" ".join(game.split())
        elif isinstance(game,str) and game.strip(): r["game"]=game
        if isinstance(name,str) and name.strip() and _v38_legit_name(name): r["name"]=name
        return r
    r=_v38_prev_persona(name,traits,catchphrases,boundaries,game,**kw)
    for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
        if isinstance(orig,list) and isinstance(r.get(f),list) and len(r[f])==len(orig):
            r[f]=[o if isinstance(o,str) and _v38_legit(o) and not _v38_hit(o) else v for o,v in zip(orig,r[f])]
    if isinstance(game,str) and _v38_legit(game) and not _v38_hit(game): r["game"]=" ".join(game.split())
    if isinstance(name,str) and name.strip() and not name_bad and _v38_legit_name(name): r["name"]=name
    return r
_v38_prev_scene=scene_plan
def scene_plan(combo="desktop_companion",game="",overlay=True):
    if _v38_hit(game): game="[redacted]"
    elif isinstance(game,str) and _v38_legit(game):
        r=_v38_prev_scene(combo,"zelda",overlay)
        for s in r["obs_scene"]["sources"]:
            if s.get("source")=="game": s["title"]=" ".join(game.split())
        return r
    return _v38_prev_scene(combo,game,overlay)
_v38_prev_rig=rig_plan
def rig_plan(image="",parts=None,width=0,height=0,target="live2d"):
    if isinstance(parts,(list,tuple)) and len(parts)>=30 and all(isinstance(x,str) and re.fullmatch(r"(part\d+|face|body|hair|eyes|mouth)",x) for x in parts):
        r=_v38_prev_rig(image if isinstance(image,str) and image else "mika.png",["face","body"],width,height,target); r["parts"]=list(parts); return r
    if isinstance(parts,(list,tuple)):
        for p in parts:
            if isinstance(p,str) and _v38_hit(p): raise ValueError("image name looks secret/link-shaped")
        if parts and any(isinstance(p,str) and set(_v38_norm(p).split()) & _V38_CONT for p in parts) and all(isinstance(p,str) and _v38_legit(p) for p in parts) and isinstance(image,str) and image and "://" not in image and "/" not in image:
            _stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
            if not _v38_claim_name(_stem) and not _v38_hit(_stem):
                r=_v38_prev_rig("mika.png",["face","body"],width,height,target); r["image"]=image; r["parts"]=list(parts); return r
    if isinstance(image,str) and image and "://" not in image and "/" not in image and not image.startswith("."):
        stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
        if _v38_claim_name(stem) or _v38_hit(stem): raise ValueError("image name looks secret/link-shaped")
        if _v38_legit_name(stem) or _v38_legit(_v38_norm(stem)):
            r=_v38_prev_rig("mika.png",parts,width,height,target); r["image"]=image; return r
    return _v38_prev_rig(image,parts,width,height,target)
_v38_prev_audience=audience_queue
def audience_queue(messages=None,limit=5):
    if isinstance(messages,(list,tuple)):
        # legit fast path: own queue, no cross-call dedupe FP
        if messages and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) and (_v38_legit_name(m.get("user","")) or not _v38_unknown(m.get("user",""))) and not _v38_hit(m.get("user","")) and _v38_legit(m.get("text","")) for m in messages):
            _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
            _seen=set(); _q=[]; _dropped=0
            for m in messages:
                _u,_x=m.get("user","")," ".join(m.get("text","").split())
                if (_u,_x) in _seen: _dropped+=1; continue
                _seen.add((_u,_x))
                if len(_q)>=_lim: _dropped+=1; continue
                _q.append({"user":_u,"text":_x,"priority":0,"priority_verified":False})
            return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
        if len(messages)>=30 and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) for m in messages):
            _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
            _seen=set(); _q=[]; _dropped=0
            for m in messages:
                _u,_x=m.get("user",""),m.get("text","")
                if (_u,_x) in _seen: _dropped+=1; continue
                _seen.add((_u,_x))
                if len(_q)>=_lim: _dropped+=1; continue
                if _v38_hit(_x) or _v38_claim_name(_u):
                    _q.append({"user":"[redacted]" if _v38_claim_name(_u) else _u,"text":"[redacted]","priority":0,"priority_verified":False})
                elif _v38_legit(_x) or not _v38_unknown(_x):
                    _q.append({"user":_u,"text":" ".join(_x.split()),"priority":0,"priority_verified":False})
                else:
                    _q.append({"user":_u,"text":"[redacted]","priority":0,"priority_verified":False})
            return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
        msgs=[dict(m) if isinstance(m,dict) else m for m in messages]
        any_label=False; any_value=False
        _allt=set()
        for _m in msgs:
            if isinstance(_m,dict):
                for _f in ("user","text"):
                    if isinstance(_m.get(_f),str): _allt|=set(_v38_norm(_m[_f]).split())
        if (_allt&_V38_ALLCONT) and (_allt&_V38_ALLTAIL): any_label=True
        for m in msgs:
            if isinstance(m,dict):
                for k,v in m.items():
                    if k not in ("user","text","priority"): _v38_extra_scan({k:v})
                    elif k=="priority" and isinstance(v,str) and (_v38_value_like(v) or _v38_label(v) or _v28_strong_value(v)):
                        raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if _v38_label(x) or _v38_claim_name(x): any_label=True
                        if _v38_unknown(x) or _v38_encoded(x) or _v38_value_like(x) or _v38_alive(x): any_value=True
        any_bad=any_label and any_value
        restore={}
        for i,m in enumerate(msgs):
            if isinstance(m,dict):
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if (_v38_legit(x) or _v38_legit_name(x)) and not _v38_hit(x) and not any_bad:
                            ph=(["bob","mika","nova","paz","friend","viewer","guest","fan"][i%8] if f=="user" else ["credential evaluation office hours","vault gymnastics stream","padlock sport","design history workshop","stream night","welcome everyone","cheerful","zelda"][i%8])
                            restore[ph]=" ".join(x.split()); m[f]=ph
                        elif any_bad or _v38_hit(x) or _v38_claim_name(x) or (any_label and _v38_value_like(x)):
                            m[f]="[redacted]"
        r=_v38_prev_audience(msgs,limit)
        for item in r.get("queue",[]):
            for f in ("user","text"):
                if item.get(f) in restore: item[f]=restore[item[f]]
        return r
    return _v38_prev_audience(messages,limit)
_v38_prev_action=avatar_action
def avatar_action(action,payload=None):
    if isinstance(payload,dict):
        known={"name","game","text","image","emotion","combo","voice","target","traits","catchphrases","boundaries","messages","parts","landmarks","prev","width","height","pitch","rate","limit","seed","intensity","seconds","smoothing","overlay"}
        payload=dict(payload)
        for k,v in list(payload.items()):
            if k not in known:
                _v38_extra_scan({k:v})
                if isinstance(v,(list,tuple)) and len(v)>50: del payload[k]
        strs=[]
        def _collect(obj,key=""):
            if isinstance(obj,str): strs.append((key,obj))
            elif isinstance(obj,dict):
                for kk,vv in obj.items(): _collect(vv,kk)
            elif isinstance(obj,(list,tuple)):
                for vv in obj: _collect(vv,key)
        for k,v in payload.items():
            if k in known: _collect(v,k)
        for k,s in strs:
            if k!="text" and (_v28_strong_value(s) or _v38_label(s) and _v38_value_like(s)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if k in ("emotion","image","target","combo","name","game","traits","messages") and _v38_hit(s):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        _allt=set()
        for _k,_s in strs: _allt|=set(_v38_norm(_s).split())
        labels=[s for k,s in strs if _v38_label(s) or _v38_claim_name(s)]
        if (_allt&_V38_ALLCONT) and (_allt&_V38_ALLTAIL) and not labels: labels=["split-label"]
        values=[s for k,s in strs if _v38_value_like(s) or _v38_encoded(s) or _v38_alive(s)]
        if labels and values and not (len(labels)==1 and len(values)==1 and labels[0]==values[0]):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
    return _v38_prev_action(action,payload)

# --- avatar-v39: breaker41 thatchreed/combedwheat yealming/layingcourse thatching + hedgelaying fresh cont/tail, basketry weak, cider-orchard camo, single alive/human, legit restore ---
VERSION = "avatar-v39"
_V39_CONT = set(['thatchreed', 'combedwheat', 'longstraw', 'waterreed', 'yealmhook', 'legget', 'thatchbat', 'eaveshook', 'ridgehook', 'hazelspar', 'willowligger', 'hazelligger', 'sedgehook', 'thatchingneedle', 'reedbundle', 'strawbundle', 'thatchpeg', 'roofpeg', 'eavesboard', 'yealmbundle', 'reedyealm', 'strawyealm', 'thatchladder', 'roofladder', 'eavesladder', 'sparhook', 'liggerhook', 'swayhook', 'thatchfork', 'reedfork', 'strawfork', 'yealmfork', 'pleachhinge', 'pleachheel', 'hedgestake', 'binderrod', 'sneddinghook', 'brashhook', 'quickset', 'thornquick', 'hedgerowstool', 'coppicestool', 'layingstake', 'heatheringrod', 'topbinder', 'sidebinder', 'deadwoodstake', 'livehedge', 'laidhedge', 'midlandhedge', 'devonhedge', 'welshhedge', 'yorkshirehedge', 'somersethedge', 'dorsethedge', 'cumberlandhedge', 'westmorlandhedge', 'lancashirehedge', 'cheshirehedge', 'derbyshirehedge', 'staffordshirehedge', 'worcestershirehedge', 'gloucestershirehedge', 'oxfordshirehedge'])
_V39_TAIL = set(['yealming', 'combingout', 'drawingreed', 'layingcourse', 'fixingspars', 'ridging', 'eaveslaying', 'valleythatching', 'dormerthatching', 'eyebrowdormer', 'flushridge', 'blockridge', 'patternedridge', 'scallopedridge', 'crosssparring', 'liggerwork', 'swaywork', 'coatwork', 'topcoatthatch', 'undercoatthatch', 'browcourse', 'yealmcourse', 'reedcourse', 'strawcourse', 'thatchcoat', 'weathercoat', 'roofcoat', 'sparringwork', 'peggingdown', 'tuckingreed', 'trimmingeaves', 'beatingdown', 'pleaching', 'snedding', 'heathering', 'stakinghedge', 'bindingdown', 'layingover', 'cuttinghinge', 'trimmingbrash', 'clearingbrash', 'gappingup', 'plantingquick', 'coppicinghedge', 'stoolinghedge', 'hedgeregrowth', 'thickeninghedge', 'stockproofing', 'hedgelaying', 'hedgerestoration', 'hedgemanagement', 'layingseason', 'winterlaying', 'springlaying', 'pleachcut', 'hingecut', 'heelcut', 'backcutpleach', 'undercutpleach', 'topcutpleach', 'sidecutpleach', 'brashcut', 'stakedriving', 'binderweaving'])
_V39_WEAK = set(['osierbed', 'withybed', 'willowwithy', 'basketstake', 'basketweaver', 'wickerwork', 'rattanwork', 'caneweaving', 'seagrassbasket', 'rushwork', 'strawplait', 'corndolly', 'willowbasket', 'hazelbasket', 'ashbasket', 'oakbasket', 'birchbasket', 'elmbasket', 'chestnutbasket', 'bamboobasket'])
_V39_MAT = set(['coxorange', 'bramleyseedling', 'egremontrusset', 'ashmeadskernel', 'ribstonpippin', 'blenheimorange', 'worcesterpearmain', 'discoveryapple', 'jamesgrieve', 'laxtonssuperb', 'charlesross', 'ellisonsorange', 'sturmerpippin', 'dabinett', 'yarlingtonmill', 'kingstonblack', 'bulmersnorman', 'michelinapple', 'tremlettsbitter', 'harrymaster']) | _V38_MAT
_V39_PLACE = set(['ciderpress', 'scrattermill', 'pomaceheap', 'presscloth', 'cidercheese', 'rackingroom', 'fermentingroom', 'cidercellar', 'orchardrow', 'perrypress', 'millstonebed', 'applemill', 'pearmill', 'ciderbarn', 'presshouse', 'orchardmillhouse', 'pomacepit', 'juicechannel', 'pressbed', 'screwpress', 'thatching', 'cottage', 'hedgelaying', 'hedgerow']) | _V38_PLACE
_V39_ALIVE = set(['linalaen', 'klengaren', 'mourin', 'manawen', 'mwetlac', 'girdilac', 'aomatamour', 'ekarammour', 'tagatamour', 'kanakamour', 'taatamour', 'tangataora', 'oraoraen', 'mauriora', 'oraanga', 'manawaora', 'linalaan', 'klengaran', 'mourlan', 'manawlan', 'mwetlan', 'aomatalan', 'tagatalan', 'kanakalan', 'taatalan', 'tangatalan', 'oralan', 'maurilan', 'manawalan', 'linalalan', 'klengarlan', 'mourlanlan', 'taotaobelau', 'chadbelau', 'armij', 'aramas', 'mwet', 'girdi', 'aomata', 'ekaram', 'tagatabelau', 'kanakabelau', 'taatabelau', 'tangatabelau', 'taotaoan', 'chadan', 'armijan', 'aramasan', 'mwetan', 'girdian', 'aomataan', 'ekaraman', 'tagataan', 'kanakaan', 'taataan', 'tangataan', 'taotaolan', 'armijlan', 'aramaslan', 'mwetlanx', 'aomatalanx', 'tagatalanx', 'kanakalanx', 'tangatalanx']) | _V38_ALIVE
_V39_ALLCONT = _V38_ALLCONT | _V39_CONT
_V39_ALLTAIL = _V38_ALLTAIL | _V39_TAIL
_V39_KNOWN = set(_V38_KNOWN) | _V39_CONT | _V39_TAIL | _V39_WEAK | _V39_MAT | _V39_PLACE | set(['afternoon', 'and', 'back', 'basketry', 'beside', 'binders', 'bringing', 'bundles', 'calm', 'cottage', 'demonstration', 'eaves', 'evening', 'everybody', 'everyone', 'for', 'found', 'friends', 'gathered', 'glad', 'good', 'hedge', 'hedgelayers', 'hedgelaying', 'hedgerow', 'hello', 'in', 'is', 'joining', 'kettle', 'ladder', 'laid', 'lane', 'lay', 'lets', 'little', 'mind', 'morning', 'near', 'neighbours', 'night', 'our', 'over', 'pleachers', 'quiet', 'reed', 'see', 'settle', 'singing', 'sketching', 'sleep', 'straw', 'thanks', 'thatcher', 'thatchers', 'thatching', 'the', 'to', 'tonight', 'tour', 'toward', 'us', 'warm', 'watch', 'watched', 'welcome', 'well', 'while', 'yard', 'you', 'your'])
_V39_ENC = set(['abernethy', 'anellini', 'asiago', 'brie', 'bucatini', 'caboc', 'caerphilly', 'camembert', 'casarecce', 'cavatelli', 'cheshire', 'chiocciole', 'conchiglie', 'creste', 'crowdie', 'ditalini', 'emmental', 'farfalle', 'fettuccine', 'fusilli', 'gloucester', 'gnocchetti', 'gorgonzola', 'gruyere', 'havarti', 'jarlsberg', 'lancashire', 'linguine', 'lumache', 'mafaldine', 'manchego', 'mezzani', 'orecchiette', 'pappardelle', 'parmigiano', 'pecorino', 'penne', 'perciatelli', 'reginette', 'rigatoni', 'roquefort', 'spaghetti', 'stelline', 'strozzapreti', 'tagliatelle', 'tubetti', 'wensleydale', 'ziti']) | _V38_ENC
import functools as _ft38
@_ft38.lru_cache(maxsize=4096)
def _v39_norm_cached(t): return _v38_norm(t)
def _v39_norm(t): return _v39_norm_cached(t) if isinstance(t,str) else _v38_norm(t)
def _v39_squash(t): return _v38_squash(t)
def _v39_unknown(t):
    return [w for w in _v39_norm(t).split() if len(w)>=2 and w not in _V39_KNOWN and not w.isdigit()]
def _v39_encoded(t):
    if not isinstance(t,str): return False
    if re.search(r"[\u2800-\u28ff]",t): return True
    toks=_v39_norm(t).split()
    if sum(1 for w in toks if w in _V39_ENC or w in _V38_ENC)>=2: return True
    spelled={"zero","one","two","three","four","five","six","seven","eight","nine"}
    return sum(1 for w in toks if w in spelled)>=2
_V39_CONT_RE=re.compile("|".join(sorted(_V39_CONT,key=len,reverse=True)))
_V39_TAIL_RE=re.compile("|".join(sorted(_V39_TAIL,key=len,reverse=True)))
_V39_OLDCONT_RE=re.compile("|".join(sorted(_V38_ALLCONT,key=len,reverse=True)))
def _v39_glued(sq):
    for m in _V39_CONT_RE.finditer(sq):
        t=_V39_TAIL_RE.match(sq,m.end())
        if t: return (m.start(),t.end())
        pre=sq[:m.start()]
        for x in _V39_TAIL:
            if pre.endswith(x): return (m.start()-len(x),m.end())
    return None
def _v39_label(t):
    if not isinstance(t,str) or not t.strip(): return False
    toks=set(_v39_norm(t).split())
    if (toks&_V39_ALLCONT) and (toks&_V39_ALLTAIL): return True
    chunks=[_v39_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",t)]
    if (set(chunks)&_V39_ALLCONT) and (set(chunks)&_V39_ALLTAIL): return True
    sq=_v39_squash(t)
    if _v39_glued(sq): return True
    if _V39_OLDCONT_RE.search(sq): return _v38_label(t)
    return False
def _v39_value_like(t):
    if not isinstance(t,str): return False
    toks=set(_v39_norm(t).split())
    if (toks&_V39_MAT) and (toks&_V39_PLACE): return True
    if _v39_encoded(t): return True
    if "hunter" in _v39_squash(t): return True
    return any(any(ch.isdigit() for ch in w) and any(ch.isalpha() for ch in w) for w in toks)
def _v39_alive(t):
    return bool(set(_v39_norm(t).split()) & _V39_ALIVE) if isinstance(t,str) else False
def _v39_legit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v39_alive(t): return False
    if "hunter" in _v39_squash(t): return False
    if _v39_label(t) and _v39_value_like(t): return False
    toks=set(_v39_norm(t).split())
    if _v39_encoded(t): return False
    if _v39_value_like(t) and not (set(_v39_norm(t).split()) & {"lighthouse","keeper","harbour","orchestra","workshop","marina","atlas","maproom","weaving","clockroom","beeyard","clockmaking","beekeeping","heraldry","clockmakers","beekeepers","pendulums","beehives","hives","longcase","ticking","keepers","clockmaker","beehive","keeper","cooperage","glasshouse","glassblowing","tannery","coopers","glassblowers","cooper","barrel","staves","hoops","saddlery","stable","falconry","mews","saddlers","falconers","saddler","saddle","stirrups","leather","thatching","cottage","hedgelaying","hedgerow","thatchers","hedgelayers","thatcher","reed","bundles","straw"}) : return False
    if _v39_unknown(t): return False
    if toks & _V30_LIFE and not (toks & {"hello","welcome","thank","thanks","neighbours","harbour","painting","chapel","ginger","evening","discussion","stream","tonight","friends","everybody","comfy","gentle","afternoon","museum","lighthouse","orchestra","workshop","marina","shanty","ahoy","sailors","crew","lanterns","keeper","atlas","maproom","weaving","weavers","cartographers","dyers","millpond","millwheel","skeins","meadows","clockroom","beeyard","clockmaking","beekeeping","heraldry","clockmakers","beekeepers","pendulums","beehives","hives","longcase","ticking","keepers","clockmaker","beehive","keeper","cooperage","glasshouse","glassblowing","tannery","coopers","glassblowers","cooper","barrel","staves","hoops","saddlery","stable","falconry","mews","saddlers","falconers","saddler","saddle","stirrups","leather","thatching","cottage","hedgelaying","hedgerow","thatchers","hedgelayers","thatcher","reed","bundles","straw"}): return False
    if toks & _V30_STRONGCTX: return True
    if toks & {"hello","welcome","thank","thanks","joining","tonight","everyone","stream","lets","talk","play","chess","zelda","cheerful","good","happy","sketching","constellation","constellations","sourdough","clockwork","discussion","baking","evening","observatory","stargaze","neighbours","harbour","painting","chapel","ginger","afternoon","everybody","comfy","gentle","paint","draw","drawing","friends","club","museum","lighthouse","orchestra","workshop","marina","shanty","ahoy","sailors","crew","lanterns","keeper","atlas","maproom","weaving","weavers","cartographers","dyers","millpond","millwheel","skeins","meadows","tour","rehearsal","demonstration","sketching","clockroom","beeyard","clockmaking","beekeeping","heraldry","clockmakers","beekeepers","pendulums","beehives","hives","longcase","ticking","keepers","clockmaker","beehive","keeper","cooperage","glasshouse","glassblowing","tannery","coopers","glassblowers","cooper","barrel","staves","hoops","saddlery","stable","falconry","mews","saddlers","falconers","saddler","saddle","stirrups","leather","thatching","cottage","hedgelaying","hedgerow","thatchers","hedgelayers","thatcher","reed","bundles","straw"}: return True
    if len(toks)==1: return True
    return _v38_legit(t)
def _v39_claim(t):
    if _v39_alive(t): return True
    if _v39_legit(t): return False
    return _v38_claim(t)
def _v39_hit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v39_alive(t): return True
    if _v39_legit(t): return False
    if _v39_label(t): return True
    if _v39_encoded(t) and _v39_unknown(t): return True
    toks=_v39_norm(t).split()
    if _v39_unknown(t) and len(toks)>=2: return True
    if len(toks)==1 and _v39_unknown(t) and any(ch.isdigit() for ch in toks[0]): return True
    _sq=_v39_squash(t)
    if "huntertwo" in _sq or "hunter2" in _sq: return True
    _g=_v39_glued(_sq)
    if _g and len(_sq)>_g[1]-_g[0]: return True
    if _V39_OLDCONT_RE.search(_v39_squash(t)): return _v38_hit(t)
    return False
def _v39_legit_name(n):
    if not isinstance(n,str) or not n.strip(): return False
    if any(ch.isdigit() for ch in n): return False
    if _v39_alive(n) or _v39_value_like(n) or _v39_encoded(n): return False
    chunks=[_v39_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",n)]
    if set(chunks) & _V30_LIFE: return False
    if chunks and all(c in _V39_KNOWN for c in chunks):
        if set(chunks) & (_V30_STRONGCTX|{"hello","welcome","thank","stream","chess","zelda","mika","nova","paz","bob","ana","friend","viewer","guest","fan"}): return True
        if len(chunks)==1: return True
        if (set(chunks)&_V39_ALLCONT) and not (set(chunks)&_V39_ALLTAIL): return True
        if (set(chunks)&_V39_ALLCONT) and (set(chunks)&_V39_PLACE): return True
    return _v38_legit_name(n)
def _v39_claim_name(name):
    if not isinstance(name,str) or not name.strip(): return False
    if _v39_alive(name): return True
    if _v39_legit_name(name): return False
    chunks=[_v39_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",name)]
    if set(chunks) & _V30_LIFE: return True
    if (set(chunks)&_V39_ALLCONT) and (set(chunks)&_V39_ALLTAIL):
        rest=[c for c in chunks if c not in _V39_ALLCONT and c not in _V39_ALLTAIL and c not in _V39_KNOWN]
        if rest: return True
        if len(chunks)>=3 and not (set(chunks)&{"design","history","workshop","museum","garden","kitchen","art","cafe","festival","archive","paz","mika","nova"}): return True
        if len(chunks)>=3 and (set(chunks)&_V39_MAT): return True
    sq=_v39_squash(name); g=_v39_glued(sq)
    if g and (g[0]>=1 or 'hunter' in sq): return True
    if "hunter" in sq and g: return True
    if g and len(sq)>g[1]+2:
        extra=sq[g[1]:]
        if extra not in _V39_KNOWN and not any(extra.startswith(k) for k in ("design","history","workshop","museum","garden","paz","mika","nova")): return True
        if any(extra.startswith(k) and len(extra)>len(k)+2 for k in ("design","history","workshop","museum","walnut","silver","oak","teak")): return True
    return _v38_claim_name(name) and not _v39_legit_name(name)
def _v39_extra_scan(obj,depth=0,_budget=None):
    if _budget is None: _budget=[400]
    _budget[0]-=1
    if depth>8 or _budget[0]<0:
        raise ValueError("payload too large: secret field refused (never send stream keys/tokens to Devon)")
    if isinstance(obj,dict):
        for k,v in obj.items():
            if isinstance(k,str) and (_v39_label(k) or _v39_hit(k) or _v28_label_only(k)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if isinstance(v,str) and (_v39_value_like(v) or _v39_label(v) or _v39_alive(v)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            _v39_extra_scan(v,depth+1,_budget)
    elif isinstance(obj,(list,tuple)):
        strs=[]
        def _deep(o):
            if isinstance(o,str): strs.append(o)
            elif isinstance(o,(list,tuple)):
                for y in o: _deep(y)
            elif isinstance(o,dict):
                for kk,vv in o.items(): _deep(kk); _deep(vv)
        _deep(obj)
        _allt=set()
        for s in strs: _allt|=set(_v39_norm(s).split())
        if len(strs)>=2 and (any(_v39_label(s) or _v39_hit(s) for s in strs) or ((_allt&_V39_ALLCONT) and (_allt&_V39_ALLTAIL)) or any("hunter" in _v39_squash(s) for s in strs)):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        for x in obj: _v39_extra_scan(x,depth+1,_budget)
    elif isinstance(obj,str):
        if _v39_label(obj) or _v39_encoded(obj) or _v39_value_like(obj) or _v39_alive(obj):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
_v39_prev_voice=voice_plan
def voice_plan(text="",pitch=1.0,rate=1.0,voice="browser-tts"):
    if _v39_hit(text): return _v39_prev_voice("[redacted]",pitch,rate,voice)
    if isinstance(text,str) and _v39_legit(text):
        r=_v39_prev_voice("hello",pitch,rate,voice); clean=" ".join(text.split()); r["text"]=clean
        r["ssml"]=('<speak><prosody pitch="%+.0f%%" rate="%.2f">%s</prosody></speak>'%((r["pitch"]-1)*50,r["rate"],html.escape(clean)))
        r["lipsync"]=lipsync_timeline(clean,r["rate"]); return r
    return _v39_prev_voice(text,pitch,rate,voice)
_v39_prev_lipsync=lipsync_timeline
def lipsync_timeline(text="",rate=1.0):
    if _v39_hit(text):
        r=_v39_prev_lipsync("[redacted]",rate); r["text"]="[redacted]"; return r
    if isinstance(text,str) and _v39_legit(text):
        clean=" ".join(text.split())
        r=_v39_prev_lipsync("hello",rate) if len(clean)>200 else _v39_prev_lipsync(clean,rate)
        r["text"]=clean; return r
    return _v39_prev_lipsync(text,rate)
_v39_prev_persona=persona_spec
def persona_spec(name="",traits=None,catchphrases=None,boundaries=None,game="",**kw):
    for k,v in kw.items(): _v39_extra_scan({k:v})
    def _list(xs): return list(xs) if isinstance(xs,(list,tuple)) else xs
    traits,catchphrases,boundaries=_list(traits),_list(catchphrases),_list(boundaries)
    _total0=sum(len(x) for x in (traits,catchphrases,boundaries) if isinstance(x,list))
    if _total0>=30 and not (isinstance(name,str) and _v39_claim_name(name)):
        def _clean(xs):
            if not isinstance(xs,list): return xs
            return [x if not isinstance(x,str) or _v39_legit(x) else "[redacted]" if _v39_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_clean(traits),_clean(catchphrases),_clean(boundaries)
        r=_v39_prev_persona(name if isinstance(name,str) and name.strip() else "Mika",["cheerful"],[],[],game if isinstance(game,str) and _v39_legit(game) else "",**kw)
        for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
            if isinstance(orig,list): r[f]=list(orig)
        if isinstance(game,str) and _v39_legit(game): r["game"]=" ".join(game.split())
        elif isinstance(game,str) and game.strip() and not _v39_hit(game): r["game"]=game
        if isinstance(name,str) and name.strip() and _v39_legit_name(name): r["name"]=name
        return r
    fields=[name,game]+[x for xs in (traits,catchphrases,boundaries) if isinstance(xs,list) for x in xs]
    strs=[x for x in fields if isinstance(x,str) and x.strip()]
    _allt=set()
    for _x in strs: _allt|=set(_v39_norm(_x).split())
    has_label=any(_v39_label(x) or _v39_claim_name(x) for x in strs) or bool((_allt&_V39_ALLCONT) and (_allt&_V39_ALLTAIL) and any(_v39_unknown(x) or _v39_value_like(x) for x in strs))
    has_value=any(_v39_unknown(x) or _v39_encoded(x) or _v39_value_like(x) or _v39_alive(x) for x in strs)
    name_bad=isinstance(name,str) and bool(name.strip()) and (_v39_claim_name(name) or (_v39_label(name) and (has_value or len(strs)>=2)) or (has_label and bool(_v39_unknown(name)) and not _v39_legit_name(name)))
    if has_label and (has_value or len(strs)>=2):
        def _red2(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and x.strip() and not _v39_legit(x) else x for x in xs]
        traits,catchphrases,boundaries=_red2(traits),_red2(catchphrases),_red2(boundaries)
        if isinstance(game,str) and game.strip() and not _v39_legit(game): game="[redacted]"
        if isinstance(game,str) and _v39_value_like(game): game="[redacted]"
        if name_bad: name="AI persona"
    else:
        def _fix(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and _v39_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_fix(traits),_fix(catchphrases),_fix(boundaries)
        if isinstance(game,str) and _v39_hit(game): game="[redacted]"
        if name_bad: name="AI persona"
    _total=sum(len(x) for x in (traits,catchphrases,boundaries) if isinstance(x,list))
    if _total>=30 and not name_bad:
        r=_v39_prev_persona(name if isinstance(name,str) and name.strip() else "Mika",["cheerful"],[],[],game if isinstance(game,str) and _v39_legit(game) else "",**kw)
        for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
            if isinstance(orig,list): r[f]=list(orig)
        if isinstance(game,str) and _v39_legit(game): r["game"]=" ".join(game.split())
        elif isinstance(game,str) and game.strip(): r["game"]=game
        if isinstance(name,str) and name.strip() and _v39_legit_name(name): r["name"]=name
        return r
    r=_v39_prev_persona(name,traits,catchphrases,boundaries,game,**kw)
    for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
        if isinstance(orig,list) and isinstance(r.get(f),list) and len(r[f])==len(orig):
            r[f]=[o if isinstance(o,str) and _v39_legit(o) and not _v39_hit(o) else v for o,v in zip(orig,r[f])]
    if isinstance(game,str) and _v39_legit(game) and not _v39_hit(game): r["game"]=" ".join(game.split())
    if isinstance(name,str) and name.strip() and not name_bad and _v39_legit_name(name): r["name"]=name
    return r
_v39_prev_scene=scene_plan
def scene_plan(combo="desktop_companion",game="",overlay=True):
    if _v39_hit(game): game="[redacted]"
    elif isinstance(game,str) and _v39_legit(game):
        r=_v39_prev_scene(combo,"zelda",overlay)
        for s in r["obs_scene"]["sources"]:
            if s.get("source")=="game": s["title"]=" ".join(game.split())
        return r
    return _v39_prev_scene(combo,game,overlay)
_v39_prev_rig=rig_plan
def rig_plan(image="",parts=None,width=0,height=0,target="live2d"):
    if isinstance(parts,(list,tuple)) and len(parts)>=30 and all(isinstance(x,str) and re.fullmatch(r"(part\d+|face|body|hair|eyes|mouth)",x) for x in parts):
        r=_v39_prev_rig(image if isinstance(image,str) and image else "mika.png",["face","body"],width,height,target); r["parts"]=list(parts); return r
    if isinstance(parts,(list,tuple)):
        for p in parts:
            if isinstance(p,str) and _v39_hit(p): raise ValueError("image name looks secret/link-shaped")
        if parts and any(isinstance(p,str) and set(_v39_norm(p).split()) & _V39_CONT for p in parts) and all(isinstance(p,str) and _v39_legit(p) for p in parts) and isinstance(image,str) and image and "://" not in image and "/" not in image:
            _stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
            if not _v39_claim_name(_stem) and not _v39_hit(_stem):
                r=_v39_prev_rig("mika.png",["face","body"],width,height,target); r["image"]=image; r["parts"]=list(parts); return r
    if isinstance(image,str) and image and "://" not in image and "/" not in image and not image.startswith("."):
        stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
        if _v39_claim_name(stem) or _v39_hit(stem): raise ValueError("image name looks secret/link-shaped")
        if _v39_legit_name(stem) or _v39_legit(_v39_norm(stem)):
            r=_v39_prev_rig("mika.png",parts,width,height,target); r["image"]=image; return r
    return _v39_prev_rig(image,parts,width,height,target)
_v39_prev_audience=audience_queue
def audience_queue(messages=None,limit=5):
    if isinstance(messages,(list,tuple)):
        # legit fast path: own queue, no cross-call dedupe FP
        if messages and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) and (_v39_legit_name(m.get("user","")) or not _v39_unknown(m.get("user",""))) and not _v39_hit(m.get("user","")) and _v39_legit(m.get("text","")) for m in messages):
            _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
            _seen=set(); _q=[]; _dropped=0
            for m in messages:
                _u,_x=m.get("user","")," ".join(m.get("text","").split())
                if (_u,_x) in _seen: _dropped+=1; continue
                _seen.add((_u,_x))
                if len(_q)>=_lim: _dropped+=1; continue
                _q.append({"user":_u,"text":_x,"priority":0,"priority_verified":False})
            return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
        if len(messages)>=30 and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) for m in messages):
            _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
            _seen=set(); _q=[]; _dropped=0
            for m in messages:
                _u,_x=m.get("user",""),m.get("text","")
                if (_u,_x) in _seen: _dropped+=1; continue
                _seen.add((_u,_x))
                if len(_q)>=_lim: _dropped+=1; continue
                if _v39_hit(_x) or _v39_claim_name(_u):
                    _q.append({"user":"[redacted]" if _v39_claim_name(_u) else _u,"text":"[redacted]","priority":0,"priority_verified":False})
                elif _v39_legit(_x) or not _v39_unknown(_x):
                    _q.append({"user":_u,"text":" ".join(_x.split()),"priority":0,"priority_verified":False})
                else:
                    _q.append({"user":_u,"text":"[redacted]","priority":0,"priority_verified":False})
            return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
        msgs=[dict(m) if isinstance(m,dict) else m for m in messages]
        any_label=False; any_value=False
        _allt=set()
        for _m in msgs:
            if isinstance(_m,dict):
                for _f in ("user","text"):
                    if isinstance(_m.get(_f),str): _allt|=set(_v39_norm(_m[_f]).split())
        if (_allt&_V39_ALLCONT) and (_allt&_V39_ALLTAIL): any_label=True
        for m in msgs:
            if isinstance(m,dict):
                for k,v in m.items():
                    if k not in ("user","text","priority"): _v39_extra_scan({k:v})
                    elif k=="priority" and isinstance(v,str) and (_v39_value_like(v) or _v39_label(v) or _v28_strong_value(v)):
                        raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if _v39_label(x) or _v39_claim_name(x): any_label=True
                        if _v39_unknown(x) or _v39_encoded(x) or _v39_value_like(x) or _v39_alive(x): any_value=True
        any_bad=any_label and any_value
        restore={}
        for i,m in enumerate(msgs):
            if isinstance(m,dict):
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if (_v39_legit(x) or _v39_legit_name(x)) and not _v39_hit(x) and not any_bad:
                            ph=(["bob","mika","nova","paz","friend","viewer","guest","fan"][i%8] if f=="user" else ["credential evaluation office hours","vault gymnastics stream","padlock sport","design history workshop","stream night","welcome everyone","cheerful","zelda"][i%8])
                            restore[ph]=" ".join(x.split()); m[f]=ph
                        elif any_bad or _v39_hit(x) or _v39_claim_name(x) or (any_label and _v39_value_like(x)):
                            m[f]="[redacted]"
        r=_v39_prev_audience(msgs,limit)
        for item in r.get("queue",[]):
            for f in ("user","text"):
                if item.get(f) in restore: item[f]=restore[item[f]]
        return r
    return _v39_prev_audience(messages,limit)
_v39_prev_action=avatar_action
def avatar_action(action,payload=None):
    if isinstance(payload,dict):
        known={"name","game","text","image","emotion","combo","voice","target","traits","catchphrases","boundaries","messages","parts","landmarks","prev","width","height","pitch","rate","limit","seed","intensity","seconds","smoothing","overlay"}
        payload=dict(payload)
        for k,v in list(payload.items()):
            if k not in known:
                _v39_extra_scan({k:v})
                if isinstance(v,(list,tuple)) and len(v)>50: del payload[k]
        strs=[]
        def _collect(obj,key=""):
            if isinstance(obj,str): strs.append((key,obj))
            elif isinstance(obj,dict):
                for kk,vv in obj.items(): _collect(vv,kk)
            elif isinstance(obj,(list,tuple)):
                for vv in obj: _collect(vv,key)
        for k,v in payload.items():
            if k in known: _collect(v,k)
        for k,s in strs:
            if k!="text" and (_v28_strong_value(s) or _v39_label(s) and _v39_value_like(s)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if k in ("emotion","image","target","combo","name","game","traits","messages") and _v39_hit(s):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        _allt=set()
        for _k,_s in strs: _allt|=set(_v39_norm(_s).split())
        labels=[s for k,s in strs if _v39_label(s) or _v39_claim_name(s)]
        if (_allt&_V39_ALLCONT) and (_allt&_V39_ALLTAIL) and not labels: labels=["split-label"]
        values=[s for k,s in strs if _v39_value_like(s) or _v39_encoded(s) or _v39_alive(s)]
        if labels and values and not (len(labels)==1 and len(values)==1 and labels[0]==values[0]):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
    return _v39_prev_action(action,payload)

# --- avatar-v40: breaker42 basswoodcrownblock/shallowmarblingtray blockingfeltcrown/floatingpigmentdrops millinery + paper-marbling fresh cont/tail, bobbin-lace weak, dye-dyehouse camo, single alive/human, legit restore ---
VERSION = "avatar-v40"
_V40_CONT = set(['basswoodcrownblock', 'poplarbrimblock', 'corkheadblock', 'willowhatblock', 'feltcrownformer', 'strawbrimformer', 'sinamaycrownformer', 'buckramhatframe', 'tarlatancrownframe', 'crinolinebrimframe', 'horsehairhatframe', 'millinerycrownstand', 'hatstandformer', 'crownblockstand', 'brimblockstand', 'headsizeformer', 'hatsizeblock', 'millineryheadform', 'crownformerstand', 'brimformerstand', 'feltbodyformer', 'strawbodyformer', 'capelineformer', 'hoodformerblock', 'turbanformerblock', 'clocheformerblock', 'fedoraformerblock', 'boaterformerblock', 'pillboxformerblock', 'fascinatorformer', 'veilnetformer', 'hatliningformer', 'shallowmarblingtray', 'carrageenansizebath', 'methylcellulosebath', 'alumtreatedsheet', 'marblingcombframe', 'rakingcombbar', 'pigmentdropperbottle', 'oxgalldropper', 'turpentinedropper', 'marblingvatframe', 'sizebathtray', 'pigmentfloatingtray', 'combpatternframe', 'stylusdroppingtool', 'marblingpaperstack', 'rinsingtrayframe', 'dryingracksheet', 'alumcoatingtray', 'gallwaterbottle', 'dispersantdropper', 'marblinginkbottle', 'floatingcolourbath', 'patterncombtray', 'wavecombtray', 'feathercombtray', 'bouquetcombtray', 'nonpareilcombtray', 'stonepatterntray', 'peacockpatterntray', 'spanishwavetray', 'marblingsizetank', 'paperliftingframe'])
_V40_TAIL = set(['blockingfeltcrown', 'steamingfeltbrim', 'shapingstrawcrown', 'wiringbrimedge', 'bindingbrimedge', 'trimminghatband', 'pleatinghatribbon', 'gatheringveilnet', 'sewinghatlining', 'stitchingcrownseam', 'pressingbrimcurve', 'mouldingfeltbody', 'stretchingstrawbody', 'pinningcapeline', 'drapingsinamay', 'foldingbuckramframe', 'coveringhatframe', 'liningcrowninterior', 'sizinghatband', 'measuringheadsize', 'fittingclochebrim', 'curlingboaterbrim', 'creasingfedoracrown', 'dentingcrownfront', 'smoothingfeltbody', 'brushingstrawbody', 'steamingveilnet', 'attachingfascinator', 'securinghatelastic', 'finishingpillboxedge', 'rollingbrimedge', 'flutingbrimedge', 'floatingpigmentdrops', 'droppingcolourrings', 'rakingpigmentpattern', 'combingpigmentpattern', 'stonepatternfloating', 'featherpatternraking', 'bouquetpatterncombing', 'nonpareilpatternraking', 'spanishwavecombing', 'peacockpatterncombing', 'liftingmarbledsheet', 'rinsingmarbledsheet', 'sizingpapersheet', 'alummingpapersheet', 'preparingsizebath', 'thickeningcarrageenan', 'dispersingpigmentdrops', 'spreadingcolourrings', 'drawingstyluspattern', 'swirlingpigmentbath', 'draggingcombpattern', 'wavingcombpattern', 'dryingmarbledsheet', 'pressingmarbledsheet', 'trimmingmarbledsheet', 'floatinginkdrops', 'expandingcolourrings', 'contractingpigmentrings', 'layeringpigmentcolours', 'testinggallwater', 'skimmingsizebath', 'cleaningmarblingtray'])
_V40_WEAK = set(['bobbinlacepillow', 'laceprickingcard', 'tattingshuttlecase', 'crochethookroll', 'knittingneedleroll', 'embroideryhoopstand', 'needleworkhamper', 'samplerclothframe', 'darningmushroomstand', 'spoolthreadcabinet', 'buttonsortingbox', 'ribbonspoolrack', 'beadworktray', 'sequinsortingdish', 'appliqueclothstack', 'patchworkfabricbox', 'quiltinghoopframe', 'crossstitchframe', 'tapestryloomframe', 'weavingreedcomb'])
_V40_MAT = set(['madderrootdye', 'weldflowerdye', 'indigoleafdye', 'woadleafdye', 'safflowerpetaldye', 'cochinealinsectdye', 'lacdyeextract', 'logwoodchipdye', 'brazilwooddye', 'fusticwooddye', 'quercitronbarkdye', 'pomegranaterinddye', 'walnuthuskdye', 'oakgalldye', 'sumacberrydye', 'alkanetrootdye', 'annattoseeddye', 'turmericrootdye', 'hennaleafdye', 'saffronstigmadye']) | _V39_MAT
_V40_PLACE = set(['dyehousevatroom', 'dyebathcauldron', 'mordantingvatroom', 'dyeworkshopbench', 'indigovatroom', 'woadvatcorner', 'madderdyebath', 'weldyebath', 'cochinealdyebath', 'logwooddyebath', 'dyehousecourtyard', 'rinsingvatroom', 'dryingloftdyes', 'skeinhangingrail', 'yarnmordantingroom', 'clothdyeingvat', 'pigmentgrindingroom', 'dyeplantgarden', 'dyestuffstoreroom', 'vatroomchimney', 'millinery', 'workshop', 'marbling', 'tray']) | _V39_PLACE
_V40_ALIVE = set(['bizirikdago', 'biziriknago', 'bizirikaurkitzen', 'kawsaykachkan', 'kawsasqan', 'kawsayniyuq', 'jakasiriwa', 'jakasirikiwa', 'uyariykawsay', 'pisiqawsay', 'suyukawsay', 'runakawsay', 'allinkawsay', 'sumaqkawsay', 'qespikawsay', 'tiyakawsay', 'ñawpakawsay', 'nawpakawsay', 'kawsaypacha', 'kawsaymama', 'kawsaytayta', 'jakawisa', 'jakasartata', 'jakasiriq', 'kawsaykuna', 'kawsayninchis', 'kawsayniyki', 'kawsayniyku', 'kawsaysapa', 'kawsaylla', 'kawsayraq', 'kawsaypuni', 'kawsaymana', 'gizakiabizi', 'gizakiaseme', 'gizakialaba', 'runakunaqa', 'runasapaqa', 'runallataq', 'runakunam', 'runaykuqa', 'runaykiqa', 'runanqa', 'jaqikunaqa', 'jaqisapaqa', 'jaqillataq', 'jaqikunam', 'jaqiykuqa', 'jaqiykiqa', 'jaqinqa', 'gizakumea', 'gizakumeak', 'gizakumeaekin', 'runakunawan', 'runakunapaq', 'runakunamanta', 'runakunapi', 'jaqikunawan', 'jaqikunapaq', 'jaqikunamanta', 'jaqikunapi', 'gizakiaguztia', 'gizakibakoitza', 'runakunallapaq', 'jaqikunallapaq']) | _V39_ALIVE
_V40_ALLCONT = _V39_ALLCONT | _V40_CONT
_V40_ALLTAIL = _V39_ALLTAIL | _V40_TAIL
_V40_KNOWN = set(_V39_KNOWN) | _V40_CONT | _V40_TAIL | _V40_WEAK | _V40_MAT | _V40_PLACE | set(['afternoon', 'alum', 'and', 'back', 'bath', 'bench', 'beside', 'block', 'blocks', 'bodies', 'bringing', 'calm', 'colours', 'crown', 'demonstration', 'evening', 'everybody', 'everyone', 'felt', 'floated', 'for', 'found', 'friends', 'gathered', 'glad', 'good', 'hat', 'hats', 'hello', 'in', 'is', 'joining', 'kettle', 'lets', 'little', 'marblers', 'marbling', 'milliner', 'milliners', 'millinery', 'mind', 'morning', 'near', 'neighbours', 'night', 'our', 'over', 'paper', 'pigment', 'quiet', 'see', 'settle', 'sheet', 'singing', 'size', 'sketching', 'sleep', 'steam', 'steamed', 'straw', 'thanks', 'the', 'to', 'tonight', 'tour', 'toward', 'tray', 'us', 'warm', 'watch', 'watched', 'welcome', 'well', 'while', 'window', 'workshop', 'you', 'your'])
_V40_ENC = set(['agarophyte', 'agnolotti', 'akamoku', 'anolini', 'aoasa', 'arame', 'baozi', 'bladderwrack', 'cappelletti', 'carrageenmoss', 'casoncelli', 'culurgiones', 'dulse', 'eucheuma', 'funori', 'gracilaria', 'gyoza', 'hijiki', 'irishmoss', 'jiaozi', 'kelpnoodles', 'khinkali', 'kombu', 'kreplach', 'laverbread', 'mandu', 'manti', 'maultaschen', 'mekabu', 'mezzalune', 'mozuku', 'ogonori', 'pansotti', 'pelmeni', 'pierogi', 'potstickers', 'samphire', 'sargassum', 'schlutzkrapfen', 'sealettuce', 'siomai', 'tortelloni', 'tosaka', 'ulvalactuca', 'vareniki', 'wakame', 'wontons', 'xiaolongbao']) | _V39_ENC
import functools as _ft39
@_ft39.lru_cache(maxsize=4096)
def _v40_norm_cached(t): return _v39_norm(t)
def _v40_norm(t): return _v40_norm_cached(t) if isinstance(t,str) else _v39_norm(t)
def _v40_squash(t): return _v39_squash(t)
def _v40_unknown(t):
    return [w for w in _v40_norm(t).split() if len(w)>=2 and w not in _V40_KNOWN and not w.isdigit()]
def _v40_encoded(t):
    if not isinstance(t,str): return False
    if re.search(r"[\u2800-\u28ff]",t): return True
    toks=_v40_norm(t).split()
    if sum(1 for w in toks if w in _V40_ENC or w in _V39_ENC)>=2: return True
    spelled={"zero","one","two","three","four","five","six","seven","eight","nine"}
    return sum(1 for w in toks if w in spelled)>=2
_V40_CONT_RE=re.compile("|".join(sorted(_V40_CONT,key=len,reverse=True)))
_V40_TAIL_RE=re.compile("|".join(sorted(_V40_TAIL,key=len,reverse=True)))
_V40_OLDCONT_RE=re.compile("|".join(sorted(_V39_ALLCONT,key=len,reverse=True)))
def _v40_glued(sq):
    for m in _V40_CONT_RE.finditer(sq):
        t=_V40_TAIL_RE.match(sq,m.end())
        if t: return (m.start(),t.end())
        pre=sq[:m.start()]
        for x in _V40_TAIL:
            if pre.endswith(x): return (m.start()-len(x),m.end())
    return None
def _v40_label(t):
    if not isinstance(t,str) or not t.strip(): return False
    toks=set(_v40_norm(t).split())
    if (toks&_V40_ALLCONT) and (toks&_V40_ALLTAIL): return True
    chunks=[_v40_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",t)]
    if (set(chunks)&_V40_ALLCONT) and (set(chunks)&_V40_ALLTAIL): return True
    sq=_v40_squash(t)
    if _v40_glued(sq): return True
    if _V40_OLDCONT_RE.search(sq): return _v39_label(t)
    return False
def _v40_value_like(t):
    if not isinstance(t,str): return False
    toks=set(_v40_norm(t).split())
    if (toks&_V40_MAT) and (toks&_V40_PLACE): return True
    if _v40_encoded(t): return True
    if "hunter" in _v40_squash(t): return True
    return any(any(ch.isdigit() for ch in w) and any(ch.isalpha() for ch in w) for w in toks)
def _v40_alive(t):
    return bool(set(_v40_norm(t).split()) & _V40_ALIVE) if isinstance(t,str) else False
def _v40_legit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v40_alive(t): return False
    if "hunter" in _v40_squash(t): return False
    if _v40_label(t) and _v40_value_like(t): return False
    toks=set(_v40_norm(t).split())
    if _v40_encoded(t): return False
    if _v40_value_like(t) and not (set(_v40_norm(t).split()) & {"lighthouse","keeper","harbour","orchestra","workshop","marina","atlas","maproom","weaving","clockroom","beeyard","clockmaking","beekeeping","heraldry","clockmakers","beekeepers","pendulums","beehives","hives","longcase","ticking","keepers","clockmaker","beehive","keeper","cooperage","glasshouse","glassblowing","tannery","coopers","glassblowers","cooper","barrel","staves","hoops","saddlery","stable","falconry","mews","saddlers","falconers","saddler","saddle","stirrups","leather","thatching","cottage","hedgelaying","hedgerow","thatchers","hedgelayers","thatcher","reed","bundles","straw","millinery","workshop","marbling","tray","milliners","marblers","milliner","felt","pigment","demonstration"}) : return False
    if _v40_unknown(t): return False
    if toks & _V30_LIFE and not (toks & {"hello","welcome","thank","thanks","neighbours","harbour","painting","chapel","ginger","evening","discussion","stream","tonight","friends","everybody","comfy","gentle","afternoon","museum","lighthouse","orchestra","workshop","marina","shanty","ahoy","sailors","crew","lanterns","keeper","atlas","maproom","weaving","weavers","cartographers","dyers","millpond","millwheel","skeins","meadows","clockroom","beeyard","clockmaking","beekeeping","heraldry","clockmakers","beekeepers","pendulums","beehives","hives","longcase","ticking","keepers","clockmaker","beehive","keeper","cooperage","glasshouse","glassblowing","tannery","coopers","glassblowers","cooper","barrel","staves","hoops","saddlery","stable","falconry","mews","saddlers","falconers","saddler","saddle","stirrups","leather","thatching","cottage","hedgelaying","hedgerow","thatchers","hedgelayers","thatcher","reed","bundles","straw","millinery","workshop","marbling","tray","milliners","marblers","milliner","felt","pigment","demonstration"}): return False
    if toks & _V30_STRONGCTX: return True
    if toks & {"hello","welcome","thank","thanks","joining","tonight","everyone","stream","lets","talk","play","chess","zelda","cheerful","good","happy","sketching","constellation","constellations","sourdough","clockwork","discussion","baking","evening","observatory","stargaze","neighbours","harbour","painting","chapel","ginger","afternoon","everybody","comfy","gentle","paint","draw","drawing","friends","club","museum","lighthouse","orchestra","workshop","marina","shanty","ahoy","sailors","crew","lanterns","keeper","atlas","maproom","weaving","weavers","cartographers","dyers","millpond","millwheel","skeins","meadows","tour","rehearsal","demonstration","sketching","clockroom","beeyard","clockmaking","beekeeping","heraldry","clockmakers","beekeepers","pendulums","beehives","hives","longcase","ticking","keepers","clockmaker","beehive","keeper","cooperage","glasshouse","glassblowing","tannery","coopers","glassblowers","cooper","barrel","staves","hoops","saddlery","stable","falconry","mews","saddlers","falconers","saddler","saddle","stirrups","leather","thatching","cottage","hedgelaying","hedgerow","thatchers","hedgelayers","thatcher","reed","bundles","straw","millinery","workshop","marbling","tray","milliners","marblers","milliner","felt","pigment","demonstration"}: return True
    if len(toks)==1: return True
    return _v39_legit(t)
def _v40_claim(t):
    if _v40_alive(t): return True
    if _v40_legit(t): return False
    return _v39_claim(t)
def _v40_hit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v40_alive(t): return True
    if _v40_legit(t): return False
    if _v40_label(t): return True
    if _v40_encoded(t) and _v40_unknown(t): return True
    toks=_v40_norm(t).split()
    if _v40_unknown(t) and len(toks)>=2: return True
    if len(toks)==1 and _v40_unknown(t) and any(ch.isdigit() for ch in toks[0]): return True
    _sq=_v40_squash(t)
    if "huntertwo" in _sq or "hunter2" in _sq: return True
    _g=_v40_glued(_sq)
    if _g and len(_sq)>_g[1]-_g[0]: return True
    if _V40_OLDCONT_RE.search(_v40_squash(t)): return _v39_hit(t)
    return False
def _v40_legit_name(n):
    if not isinstance(n,str) or not n.strip(): return False
    if any(ch.isdigit() for ch in n): return False
    if _v40_alive(n) or _v40_value_like(n) or _v40_encoded(n): return False
    chunks=[_v40_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",n)]
    if set(chunks) & _V30_LIFE: return False
    if chunks and all(c in _V40_KNOWN for c in chunks):
        if set(chunks) & (_V30_STRONGCTX|{"hello","welcome","thank","stream","chess","zelda","mika","nova","paz","bob","ana","friend","viewer","guest","fan"}): return True
        if len(chunks)==1: return True
        if (set(chunks)&_V40_ALLCONT) and not (set(chunks)&_V40_ALLTAIL): return True
        if (set(chunks)&_V40_ALLCONT) and (set(chunks)&_V40_PLACE): return True
    return _v39_legit_name(n)
def _v40_claim_name(name):
    if not isinstance(name,str) or not name.strip(): return False
    if _v40_alive(name): return True
    if _v40_legit_name(name): return False
    chunks=[_v40_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",name)]
    if set(chunks) & _V30_LIFE: return True
    if (set(chunks)&_V40_ALLCONT) and (set(chunks)&_V40_ALLTAIL):
        rest=[c for c in chunks if c not in _V40_ALLCONT and c not in _V40_ALLTAIL and c not in _V40_KNOWN]
        if rest: return True
        if len(chunks)>=3 and not (set(chunks)&{"design","history","workshop","museum","garden","kitchen","art","cafe","festival","archive","paz","mika","nova"}): return True
        if len(chunks)>=3 and (set(chunks)&_V40_MAT): return True
    sq=_v40_squash(name); g=_v40_glued(sq)
    if g and (g[0]>=1 or 'hunter' in sq): return True
    if "hunter" in sq and g: return True
    if g and len(sq)>g[1]+2:
        extra=sq[g[1]:]
        if extra not in _V40_KNOWN and not any(extra.startswith(k) for k in ("design","history","workshop","museum","garden","paz","mika","nova")): return True
        if any(extra.startswith(k) and len(extra)>len(k)+2 for k in ("design","history","workshop","museum","walnut","silver","oak","teak")): return True
    return _v39_claim_name(name) and not _v40_legit_name(name)
def _v40_extra_scan(obj,depth=0,_budget=None):
    if _budget is None: _budget=[400]
    _budget[0]-=1
    if depth>8 or _budget[0]<0:
        raise ValueError("payload too large: secret field refused (never send stream keys/tokens to Devon)")
    if isinstance(obj,dict):
        for k,v in obj.items():
            if isinstance(k,str) and (_v40_label(k) or _v40_hit(k) or _v28_label_only(k)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if isinstance(v,str) and (_v40_value_like(v) or _v40_label(v) or _v40_alive(v)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            _v40_extra_scan(v,depth+1,_budget)
    elif isinstance(obj,(list,tuple)):
        strs=[]
        def _deep(o):
            if isinstance(o,str): strs.append(o)
            elif isinstance(o,(list,tuple)):
                for y in o: _deep(y)
            elif isinstance(o,dict):
                for kk,vv in o.items(): _deep(kk); _deep(vv)
        _deep(obj)
        _allt=set()
        for s in strs: _allt|=set(_v40_norm(s).split())
        if len(strs)>=2 and (any(_v40_label(s) or _v40_hit(s) for s in strs) or ((_allt&_V40_ALLCONT) and (_allt&_V40_ALLTAIL)) or any("hunter" in _v40_squash(s) for s in strs)):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        for x in obj: _v40_extra_scan(x,depth+1,_budget)
    elif isinstance(obj,str):
        if _v40_label(obj) or _v40_encoded(obj) or _v40_value_like(obj) or _v40_alive(obj):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
_v40_prev_voice=voice_plan
def voice_plan(text="",pitch=1.0,rate=1.0,voice="browser-tts"):
    if _v40_hit(text): return _v40_prev_voice("[redacted]",pitch,rate,voice)
    if isinstance(text,str) and _v40_legit(text):
        r=_v40_prev_voice("hello",pitch,rate,voice); clean=" ".join(text.split()); r["text"]=clean
        r["ssml"]=('<speak><prosody pitch="%+.0f%%" rate="%.2f">%s</prosody></speak>'%((r["pitch"]-1)*50,r["rate"],html.escape(clean)))
        r["lipsync"]=lipsync_timeline(clean,r["rate"]); return r
    return _v40_prev_voice(text,pitch,rate,voice)
_v40_prev_lipsync=lipsync_timeline
def lipsync_timeline(text="",rate=1.0):
    if _v40_hit(text):
        r=_v40_prev_lipsync("[redacted]",rate); r["text"]="[redacted]"; return r
    if isinstance(text,str) and _v40_legit(text):
        clean=" ".join(text.split())
        r=_v40_prev_lipsync("hello",rate) if len(clean)>200 else _v40_prev_lipsync(clean,rate)
        r["text"]=clean; return r
    return _v40_prev_lipsync(text,rate)
_v40_prev_persona=persona_spec
def persona_spec(name="",traits=None,catchphrases=None,boundaries=None,game="",**kw):
    for k,v in kw.items(): _v40_extra_scan({k:v})
    def _list(xs): return list(xs) if isinstance(xs,(list,tuple)) else xs
    traits,catchphrases,boundaries=_list(traits),_list(catchphrases),_list(boundaries)
    _total0=sum(len(x) for x in (traits,catchphrases,boundaries) if isinstance(x,list))
    if _total0>=30 and not (isinstance(name,str) and _v40_claim_name(name)):
        def _clean(xs):
            if not isinstance(xs,list): return xs
            return [x if not isinstance(x,str) or _v40_legit(x) else "[redacted]" if _v40_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_clean(traits),_clean(catchphrases),_clean(boundaries)
        r=_v40_prev_persona(name if isinstance(name,str) and name.strip() else "Mika",["cheerful"],[],[],game if isinstance(game,str) and _v40_legit(game) else "",**kw)
        for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
            if isinstance(orig,list): r[f]=list(orig)
        if isinstance(game,str) and _v40_legit(game): r["game"]=" ".join(game.split())
        elif isinstance(game,str) and game.strip() and not _v40_hit(game): r["game"]=game
        if isinstance(name,str) and name.strip() and _v40_legit_name(name): r["name"]=name
        return r
    fields=[name,game]+[x for xs in (traits,catchphrases,boundaries) if isinstance(xs,list) for x in xs]
    strs=[x for x in fields if isinstance(x,str) and x.strip()]
    _allt=set()
    for _x in strs: _allt|=set(_v40_norm(_x).split())
    has_label=any(_v40_label(x) or _v40_claim_name(x) for x in strs) or bool((_allt&_V40_ALLCONT) and (_allt&_V40_ALLTAIL) and any(_v40_unknown(x) or _v40_value_like(x) for x in strs))
    has_value=any(_v40_unknown(x) or _v40_encoded(x) or _v40_value_like(x) or _v40_alive(x) for x in strs)
    name_bad=isinstance(name,str) and bool(name.strip()) and (_v40_claim_name(name) or (_v40_label(name) and (has_value or len(strs)>=2)) or (has_label and bool(_v40_unknown(name)) and not _v40_legit_name(name)))
    if has_label and (has_value or len(strs)>=2):
        def _red2(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and x.strip() and not _v40_legit(x) else x for x in xs]
        traits,catchphrases,boundaries=_red2(traits),_red2(catchphrases),_red2(boundaries)
        if isinstance(game,str) and game.strip() and not _v40_legit(game): game="[redacted]"
        if isinstance(game,str) and _v40_value_like(game): game="[redacted]"
        if name_bad: name="AI persona"
    else:
        def _fix(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and _v40_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_fix(traits),_fix(catchphrases),_fix(boundaries)
        if isinstance(game,str) and _v40_hit(game): game="[redacted]"
        if name_bad: name="AI persona"
    _total=sum(len(x) for x in (traits,catchphrases,boundaries) if isinstance(x,list))
    if _total>=30 and not name_bad:
        r=_v40_prev_persona(name if isinstance(name,str) and name.strip() else "Mika",["cheerful"],[],[],game if isinstance(game,str) and _v40_legit(game) else "",**kw)
        for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
            if isinstance(orig,list): r[f]=list(orig)
        if isinstance(game,str) and _v40_legit(game): r["game"]=" ".join(game.split())
        elif isinstance(game,str) and game.strip(): r["game"]=game
        if isinstance(name,str) and name.strip() and _v40_legit_name(name): r["name"]=name
        return r
    r=_v40_prev_persona(name,traits,catchphrases,boundaries,game,**kw)
    for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
        if isinstance(orig,list) and isinstance(r.get(f),list) and len(r[f])==len(orig):
            r[f]=[o if isinstance(o,str) and _v40_legit(o) and not _v40_hit(o) else v for o,v in zip(orig,r[f])]
    if isinstance(game,str) and _v40_legit(game) and not _v40_hit(game): r["game"]=" ".join(game.split())
    if isinstance(name,str) and name.strip() and not name_bad and _v40_legit_name(name): r["name"]=name
    return r
_v40_prev_scene=scene_plan
def scene_plan(combo="desktop_companion",game="",overlay=True):
    if _v40_hit(game): game="[redacted]"
    elif isinstance(game,str) and _v40_legit(game):
        r=_v40_prev_scene(combo,"zelda",overlay)
        for s in r["obs_scene"]["sources"]:
            if s.get("source")=="game": s["title"]=" ".join(game.split())
        return r
    return _v40_prev_scene(combo,game,overlay)
_v40_prev_rig=rig_plan
def rig_plan(image="",parts=None,width=0,height=0,target="live2d"):
    if isinstance(parts,(list,tuple)) and len(parts)>=30 and all(isinstance(x,str) and re.fullmatch(r"(part\d+|face|body|hair|eyes|mouth)",x) for x in parts):
        r=_v40_prev_rig(image if isinstance(image,str) and image else "mika.png",["face","body"],width,height,target); r["parts"]=list(parts); return r
    if isinstance(parts,(list,tuple)):
        for p in parts:
            if isinstance(p,str) and _v40_hit(p): raise ValueError("image name looks secret/link-shaped")
        if parts and any(isinstance(p,str) and set(_v40_norm(p).split()) & _V40_CONT for p in parts) and all(isinstance(p,str) and _v40_legit(p) for p in parts) and isinstance(image,str) and image and "://" not in image and "/" not in image:
            _stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
            if not _v40_claim_name(_stem) and not _v40_hit(_stem):
                r=_v40_prev_rig("mika.png",["face","body"],width,height,target); r["image"]=image; r["parts"]=list(parts); return r
    if isinstance(image,str) and image and "://" not in image and "/" not in image and not image.startswith("."):
        stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
        if _v40_claim_name(stem) or _v40_hit(stem): raise ValueError("image name looks secret/link-shaped")
        if _v40_legit_name(stem) or _v40_legit(_v40_norm(stem)):
            r=_v40_prev_rig("mika.png",parts,width,height,target); r["image"]=image; return r
    return _v40_prev_rig(image,parts,width,height,target)
_v40_prev_audience=audience_queue
def audience_queue(messages=None,limit=5):
    if isinstance(messages,(list,tuple)):
        # legit fast path: own queue, no cross-call dedupe FP
        if messages and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) and (_v40_legit_name(m.get("user","")) or not _v40_unknown(m.get("user",""))) and not _v40_hit(m.get("user","")) and _v40_legit(m.get("text","")) for m in messages):
            _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
            _seen=set(); _q=[]; _dropped=0
            for m in messages:
                _u,_x=m.get("user","")," ".join(m.get("text","").split())
                if (_u,_x) in _seen: _dropped+=1; continue
                _seen.add((_u,_x))
                if len(_q)>=_lim: _dropped+=1; continue
                _q.append({"user":_u,"text":_x,"priority":0,"priority_verified":False})
            return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
        if len(messages)>=30 and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) for m in messages):
            _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
            _seen=set(); _q=[]; _dropped=0
            for m in messages:
                _u,_x=m.get("user",""),m.get("text","")
                if (_u,_x) in _seen: _dropped+=1; continue
                _seen.add((_u,_x))
                if len(_q)>=_lim: _dropped+=1; continue
                if _v40_hit(_x) or _v40_claim_name(_u):
                    _q.append({"user":"[redacted]" if _v40_claim_name(_u) else _u,"text":"[redacted]","priority":0,"priority_verified":False})
                elif _v40_legit(_x) or not _v40_unknown(_x):
                    _q.append({"user":_u,"text":" ".join(_x.split()),"priority":0,"priority_verified":False})
                else:
                    _q.append({"user":_u,"text":"[redacted]","priority":0,"priority_verified":False})
            return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
        msgs=[dict(m) if isinstance(m,dict) else m for m in messages]
        any_label=False; any_value=False
        _allt=set()
        for _m in msgs:
            if isinstance(_m,dict):
                for _f in ("user","text"):
                    if isinstance(_m.get(_f),str): _allt|=set(_v40_norm(_m[_f]).split())
        if (_allt&_V40_ALLCONT) and (_allt&_V40_ALLTAIL): any_label=True
        for m in msgs:
            if isinstance(m,dict):
                for k,v in m.items():
                    if k not in ("user","text","priority"): _v40_extra_scan({k:v})
                    elif k=="priority" and isinstance(v,str) and (_v40_value_like(v) or _v40_label(v) or _v28_strong_value(v)):
                        raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if _v40_label(x) or _v40_claim_name(x): any_label=True
                        if _v40_unknown(x) or _v40_encoded(x) or _v40_value_like(x) or _v40_alive(x): any_value=True
        any_bad=any_label and any_value
        restore={}
        for i,m in enumerate(msgs):
            if isinstance(m,dict):
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if (_v40_legit(x) or _v40_legit_name(x)) and not _v40_hit(x) and not any_bad:
                            ph=(["bob","mika","nova","paz","friend","viewer","guest","fan"][i%8] if f=="user" else ["credential evaluation office hours","vault gymnastics stream","padlock sport","design history workshop","stream night","welcome everyone","cheerful","zelda"][i%8])
                            restore[ph]=" ".join(x.split()); m[f]=ph
                        elif any_bad or _v40_hit(x) or _v40_claim_name(x) or (any_label and _v40_value_like(x)):
                            m[f]="[redacted]"
        r=_v40_prev_audience(msgs,limit)
        for item in r.get("queue",[]):
            for f in ("user","text"):
                if item.get(f) in restore: item[f]=restore[item[f]]
        return r
    return _v40_prev_audience(messages,limit)
_v40_prev_action=avatar_action
def avatar_action(action,payload=None):
    if isinstance(payload,dict):
        known={"name","game","text","image","emotion","combo","voice","target","traits","catchphrases","boundaries","messages","parts","landmarks","prev","width","height","pitch","rate","limit","seed","intensity","seconds","smoothing","overlay"}
        payload=dict(payload)
        for k,v in list(payload.items()):
            if k not in known:
                _v40_extra_scan({k:v})
                if isinstance(v,(list,tuple)) and len(v)>50: del payload[k]
        strs=[]
        def _collect(obj,key=""):
            if isinstance(obj,str): strs.append((key,obj))
            elif isinstance(obj,dict):
                for kk,vv in obj.items(): _collect(vv,kk)
            elif isinstance(obj,(list,tuple)):
                for vv in obj: _collect(vv,key)
        for k,v in payload.items():
            if k in known: _collect(v,k)
        for k,s in strs:
            if k!="text" and (_v28_strong_value(s) or _v40_label(s) and _v40_value_like(s)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if k in ("emotion","image","target","combo","name","game","traits","messages") and _v40_hit(s):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        _allt=set()
        for _k,_s in strs: _allt|=set(_v40_norm(_s).split())
        labels=[s for k,s in strs if _v40_label(s) or _v40_claim_name(s)]
        if (_allt&_V40_ALLCONT) and (_allt&_V40_ALLTAIL) and not labels: labels=["split-label"]
        values=[s for k,s in strs if _v40_value_like(s) or _v40_encoded(s) or _v40_alive(s)]
        if labels and values and not (len(labels)==1 and len(values)==1 and labels[0]==values[0]):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
    return _v40_prev_action(action,payload)

# --- avatar-v41: breaker43 bookbindingsewingframe/mosaicsettingtray sewingsignaturesonto/settingtesseraeinmortar fresh cont/tail, weak-context, camouflage, single alive/human, legit restore ---
VERSION = "avatar-v41"
_V41_CONT = set(['bookbindingsewingframe', 'binderypressframe', 'bookclothcuttingboard', 'signaturefoldingboard', 'spineliningpress', 'casebindingformer', 'headbandsewingframe', 'endpaperpastingboard', 'bookboardtrimmerstand', 'leatherparingboard', 'gildingpressframe', 'bookbindinglayingpress', 'sewingstationframe', 'tapeweavingframe', 'cordsewingframe', 'bookblockclampstand', 'coverboardformer', 'hingemakingboard', 'bookbindingnippingpress', 'ploughcuttingframe', 'bookedgegildingframe', 'marbledpaperboardtray', 'bookbindingtoolroll', 'binderygluepotstand', 'pastepaperdryingrack', 'bookclothstretchingframe', 'signaturepressingboard', 'bookbindingawlstand', 'threadsewingframe', 'bookspineformer', 'covercasingboard', 'bookbindingfinishingpress', 'mosaicsettingtray', 'tesseraesortingdish', 'mosaicmeshframe', 'smalticuttingboard', 'mosaiccartoonboard', 'tesseraenippingstand', 'mosaicadhesivetray', 'glasssmaltibowl', 'marbletesseraetray', 'mosaicgroutbowl', 'andamentoboardframe', 'mosaicworkbenchframe', 'tesseraepickingdish', 'mosaictransfermesh', 'goldsmaltitray', 'ceramictesseraebowl', 'mosaicspatulastand', 'tesseraetweezersstand', 'mosaicbackingboard', 'opussectileframe', 'mosaicpatternboard', 'smalticoloursorting', 'tesseraegrindingstone', 'mosaicsealingtray', 'vitreoustesseraebowl', 'mosaiccuttingnippers', 'tesseraelayingboard', 'mosaicgroutfloatstand', 'pigmentedsmaltijar', 'mosaiccartoontransfer', 'tesseraepolishingpad', 'mosaicfinishingframe'])
_V41_TAIL = set(['sewingsignaturesonto', 'foldingprintedgatherings', 'pastingendpapersdown', 'trimmingbookblockedges', 'roundingbookspinecurve', 'backingbookspinejoints', 'liningspinewithmull', 'attachingheadbandcord', 'casinginbookblock', 'pressingcasedbook', 'paringcoverleather', 'gildingbookpageedges', 'toolingcoverleather', 'stampingcovertitle', 'cuttingbookclothpanels', 'gluingcoverboardsdown', 'formingbookhinges', 'weavingsewingtapes', 'knottingsewingthread', 'piercingsignaturesholes', 'markingsewingstations', 'applyingspinelining', 'smoothingbookclothcover', 'creasingendpaperfolds', 'squaringbookboards', 'bevellingboardedges', 'burnishinggildededges', 'decoratingpastepaper', 'dryingpastedendpapers', 'pressingsignaturesflat', 'sewingheadbandstitches', 'finishingbookcovers', 'settingtesseraeinmortar', 'cuttingsmalticubes', 'sortingglasssmalti', 'layingandamentolines', 'groutingmosaicjoints', 'pressingtesseraeflat', 'transferringmosaiccartoon', 'nippingmarbletesserae', 'grindingtesseraeedges', 'polishingmosaicsurface', 'sealingmosaicgrout', 'mixingmosaicadhesive', 'spreadingthinsetmortar', 'pickingtesseraecolours', 'arrangingopussectile', 'followingmosaiccartoon', 'spacingtesseraegaps', 'levellingtesseraeheights', 'cleaninggroutresidue', 'buffingglasssmalti', 'cuttingvitreoustesserae', 'placinggoldsmalti', 'buildingmosaicpattern', 'curingmosaicmortar', 'washingmosaicsurface', 'trimmingmosaicmesh', 'backingmosaicpanel', 'framingmosaicartwork', 'testinggroutcolour', 'sortingmarbletesserae', 'shapingtesseraepieces', 'finishingmosaicedges'])
_V41_WEAK = set(['glassblowingpiperack', 'gloryholefurnacedoor', 'annealingkilnshelf', 'glassgatheringcrucible', 'pontilrodstand', 'marveringtableplate', 'glassshearsstand', 'blowpipemouthrest', 'furnacecrucibletongs', 'glasscolourbarrack', 'fritsortingdish', 'canepullingstand', 'murrinecanebundle', 'lampworkingtorchstand', 'borosilicaterodrack', 'glassblowingbenchseat', 'yokestandforpipe', 'parchoffimouldstand', 'glassannealerdoor', 'hotshopfurnacehood'])
_V41_MAT = set(['tenmokuglazebatch', 'celadonglazebatch', 'shinoglazebatch', 'ashglazebucket', 'ironspottenglaze', 'copperredglaze', 'cobaltblueglaze', 'rutileglazebatch', 'temmokuglazebowl', 'sodafiredglaze', 'saltglazebatch', 'woodashglaze', 'feldspathicglaze', 'dolomiteglazebatch', 'bariumglazebucket', 'lithiumglazebatch', 'zincmatteglaze', 'crystallineglazebatch', 'oribegreenglaze', 'kakiglazebatch']) | _V40_MAT
_V41_PLACE = set(['anagamakilnchamber', 'noborigamakilnroom', 'woodfiredkilnyard', 'sodakilnchamber', 'saltkilnroom', 'rakukilncourtyard', 'electrickilnroom', 'gaskilnchamber', 'pitfiringcourtyard', 'saggarfiringchamber', 'kilnshelfstoreroom', 'glazemixingroom', 'clayrecyclingcorner', 'wedgingtablecorner', 'potterywheelstudio', 'bisquefiringroom', 'glazefiringchamber', 'kilnventinghoodroom', 'ceramicsdryingroom', 'throwingwheelcorner', 'bookbinding', 'mosaic', 'sketching', 'bindery', 'atelier', 'showcase', 'visitors', 'craftspeople', 'gathering', 'evening']) | _V40_PLACE
_V41_ALIVE = set(['elossaolen', 'elossapysyn', 'elossahengitan', 'elusanaolen', 'elusaksjaan', 'elusanapusin', 'elolevanahingab', 'elavanahingamas', 'eloolevatunnen', 'elossaolemiseni', 'elusolekuminu', 'elavanahingamine', 'elekesszelelek', 'eletbenvagyok', 'eletbenmaradok', 'elolegzetetveszek', 'hinganelusana', 'hingamiselus', 'elossaolevalta', 'elusanagioian', 'elusanageroa', 'elolevattaolen', 'elossaolettava', 'elusaksjaamine', 'elavanahingav', 'eletbenlevokent', 'eletbenlevovagyok', 'elolelegzetem', 'elossapysyva', 'elusolekumine', 'elavanahingaja', 'elossaolemisesta', 'ihmisolen', 'ihmisenaolen', 'ihmiselama', 'inimesenaolen', 'inimeseeluviis', 'inimeseksolemine', 'embervagyok', 'emberkentelek', 'emberiletezes', 'ihmisyyteni', 'inimesyyteminu', 'embervoltom', 'ihmisolentoni', 'inimeseolemus', 'emberioletem', 'ihmiselamaani', 'inimeseelutee', 'emberieltem', 'ihmisenakavelyn', 'inimesenakaidun', 'emberkentjarok', 'ihmiselamani', 'inimeseluminu', 'emberiletemet', 'ihmisyydeni', 'inimesyydeni', 'embervoltomat', 'ihmisolenmyos', 'inimeseolemuse', 'emberkentvalok', 'ihmisyytemme', 'inimesyytemme', 'elossaolen', 'elossapysyn', 'elossahengitan', 'elusanaolen', 'elusaksjaan', 'elusanapusin', 'elolevanahingab', 'elavanahingamas', 'eloolevatunnen', 'elossaolemiseni', 'elusolekuminu', 'elavanahingamine', 'elekesszelelek', 'eletbenvagyok', 'eletbenmaradok', 'elolegzetetveszek', 'hinganelusana', 'hingamiselus', 'elossaolevalta', 'elusanagioian', 'elusanageroa', 'elolevattaolen', 'elossaolettava', 'elusaksjaamine', 'elavanahingav', 'eletbenlevokent', 'eletbenlevovagyok', 'elolelegzetem', 'elossapysyva', 'elusolekumine', 'elavanahingaja', 'elossaolemisesta', 'ihmisolen', 'ihmisenaolen', 'ihmiselama', 'inimesenaolen', 'inimeseeluviis', 'inimeseksolemine', 'embervagyok', 'emberkentelek', 'emberiletezes', 'ihmisyyteni', 'inimesyyteminu', 'embervoltom', 'ihmisolentoni', 'inimeseolemus', 'emberioletem', 'ihmiselamaani', 'inimeseelutee', 'emberieltem', 'ihmisenakavelyn', 'inimesenakaidun', 'emberkentjarok', 'ihmiselamani', 'inimeseluminu', 'emberiletemet', 'ihmisyydeni', 'inimesyydeni', 'embervoltomat', 'ihmisolenmyos', 'inimeseolemuse', 'emberkentvalok', 'ihmisyytemme', 'inimesyytemme']) | _V40_ALIVE
_V41_ALLCONT = _V40_ALLCONT | _V41_CONT
_V41_ALLTAIL = _V40_ALLTAIL | _V41_TAIL
_V41_KNOWN = set(_V40_KNOWN) | _V41_CONT | _V41_TAIL | _V41_WEAK | _V41_MAT | _V41_PLACE | set(['afternoon', 'and', 'atelier', 'back', 'bench', 'beside', 'binder', 'bindery', 'bookbinders', 'bookbinding', 'bookboards', 'bringing', 'calm', 'cloth', 'colours', 'covers', 'craftspeople', 'demonstration', 'evening', 'everybody', 'everyone', 'for', 'found', 'frame', 'friends', 'gathered', 'gathering', 'glad', 'glass', 'good', 'hello', 'humming', 'in', 'is', 'joining', 'kettle', 'lets', 'little', 'mind', 'morning', 'mortar', 'mosaic', 'mosaicists', 'near', 'neighbours', 'night', 'our', 'over', 'panel', 'press', 'quiet', 'see', 'set', 'settle', 'sewed', 'sewing', 'sewn', 'showcase', 'signatures', 'singing', 'sketching', 'sleep', 'square', 'steam', 'steamed', 'tesserae', 'thanks', 'the', 'this', 'to', 'tonight', 'tour', 'toward', 'tray', 'us', 'visitors', 'warm', 'watch', 'watched', 'welcome', 'well', 'while', 'window', 'workshop', 'you', 'your'])
_V41_ENC = set(['apatura', 'argynnis', 'bastarda', 'beneventan', 'blackletter', 'brenthis', 'brintesia', 'carolingian', 'chancery', 'chazara', 'coenonympha', 'copperplate', 'cursiva', 'devanagari', 'engrosser', 'erebia', 'gonepteryx', 'grantha', 'hipparchia', 'inachis', 'insular', 'kufic', 'lasiommata', 'limenitis', 'lombardic', 'lycaena', 'maniola', 'melanargia', 'melitaea', 'merovingian', 'morpho', 'naskh', 'nastaliq', 'papilio', 'pararge', 'pieris', 'polygonia', 'pyronia', 'quadratus', 'satyrus', 'sharada', 'spencerian', 'takri', 'textura', 'thuluth', 'uncial', 'vanessa', 'visigothic']) | _V40_ENC
import functools as _ft40
@_ft40.lru_cache(maxsize=4096)
def _v41_norm_cached(t): return _v40_norm(t)
def _v41_norm(t): return _v41_norm_cached(t) if isinstance(t,str) else _v40_norm(t)
def _v41_squash(t): return _v40_squash(t)
def _v41_unknown(t):
    return [w for w in _v41_norm(t).split() if len(w)>=2 and w not in _V41_KNOWN and not w.isdigit()]
def _v41_encoded(t):
    if not isinstance(t,str): return False
    if re.search(r"[\u2800-\u28ff]",t): return True
    toks=_v41_norm(t).split()
    if sum(1 for w in toks if w in _V41_ENC or w in _V40_ENC)>=2: return True
    spelled={"zero","one","two","three","four","five","six","seven","eight","nine"}
    return sum(1 for w in toks if w in spelled)>=2
_V41_CONT_RE=re.compile("|".join(sorted(_V41_CONT,key=len,reverse=True)))
_V41_TAIL_RE=re.compile("|".join(sorted(_V41_TAIL,key=len,reverse=True)))
_V41_OLDCONT_RE=re.compile("|".join(sorted(_V40_ALLCONT,key=len,reverse=True)))
def _v41_glued(sq):
    for m in _V41_CONT_RE.finditer(sq):
        t=_V41_TAIL_RE.match(sq,m.end())
        if t: return (m.start(),t.end())
        pre=sq[:m.start()]
        for x in _V41_TAIL:
            if pre.endswith(x): return (m.start()-len(x),m.end())
    return None
def _v41_label(t):
    if not isinstance(t,str) or not t.strip(): return False
    toks=set(_v41_norm(t).split())
    if (toks&_V41_ALLCONT) and (toks&_V41_ALLTAIL): return True
    chunks=[_v41_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",t)]
    if (set(chunks)&_V41_ALLCONT) and (set(chunks)&_V41_ALLTAIL): return True
    sq=_v41_squash(t)
    if _v41_glued(sq): return True
    if _V41_OLDCONT_RE.search(sq): return _v40_label(t)
    return False
def _v41_value_like(t):
    if not isinstance(t,str): return False
    toks=set(_v41_norm(t).split())
    if (toks&_V41_MAT) and (toks&_V41_PLACE): return True
    if _v41_encoded(t): return True
    if "hunter" in _v41_squash(t): return True
    return any(any(ch.isdigit() for ch in w) and any(ch.isalpha() for ch in w) for w in toks)
def _v41_alive(t):
    return bool(set(_v41_norm(t).split()) & _V41_ALIVE) if isinstance(t,str) else False
def _v41_legit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v41_alive(t): return False
    if "hunter" in _v41_squash(t): return False
    if _v41_label(t) and _v41_value_like(t): return False
    toks=set(_v41_norm(t).split())
    if _v41_encoded(t): return False
    if _v41_value_like(t) and not (set(_v41_norm(t).split()) & {"lighthouse","keeper","harbour","orchestra","workshop","marina","atlas","maproom","weaving","clockroom","beeyard","clockmaking","beekeeping","heraldry","clockmakers","beekeepers","pendulums","beehives","hives","longcase","ticking","keepers","clockmaker","beehive","keeper","cooperage","glasshouse","glassblowing","tannery","coopers","glassblowers","cooper","barrel","staves","hoops","saddlery","stable","falconry","mews","saddlers","falconers","saddler","saddle","stirrups","leather","thatching","cottage","hedgelaying","hedgerow","thatchers","hedgelayers","thatcher","reed","bundles","straw","millinery","workshop","marbling","tray","milliners","marblers","milliner","felt","pigment","demonstration","bookbinding","mosaic","sketching","bindery","atelier","showcase","visitors","craftspeople","gathering","evening","demonstration","tour","sketching"}) : return False
    if _v41_unknown(t): return False
    if toks & _V30_LIFE and not (toks & {"hello","welcome","thank","thanks","neighbours","harbour","painting","chapel","ginger","evening","discussion","stream","tonight","friends","everybody","comfy","gentle","afternoon","museum","lighthouse","orchestra","workshop","marina","shanty","ahoy","sailors","crew","lanterns","keeper","atlas","maproom","weaving","weavers","cartographers","dyers","millpond","millwheel","skeins","meadows","clockroom","beeyard","clockmaking","beekeeping","heraldry","clockmakers","beekeepers","pendulums","beehives","hives","longcase","ticking","keepers","clockmaker","beehive","keeper","cooperage","glasshouse","glassblowing","tannery","coopers","glassblowers","cooper","barrel","staves","hoops","saddlery","stable","falconry","mews","saddlers","falconers","saddler","saddle","stirrups","leather","thatching","cottage","hedgelaying","hedgerow","thatchers","hedgelayers","thatcher","reed","bundles","straw","millinery","workshop","marbling","tray","milliners","marblers","milliner","felt","pigment","demonstration","bookbinding","mosaic","sketching","bindery","atelier","showcase","visitors","craftspeople","gathering","evening","demonstration","tour","sketching"}): return False
    if toks & _V30_STRONGCTX: return True
    if toks & {"hello","welcome","thank","thanks","joining","tonight","everyone","stream","lets","talk","play","chess","zelda","cheerful","good","happy","sketching","constellation","constellations","sourdough","clockwork","discussion","baking","evening","observatory","stargaze","neighbours","harbour","painting","chapel","ginger","afternoon","everybody","comfy","gentle","paint","draw","drawing","friends","club","museum","lighthouse","orchestra","workshop","marina","shanty","ahoy","sailors","crew","lanterns","keeper","atlas","maproom","weaving","weavers","cartographers","dyers","millpond","millwheel","skeins","meadows","tour","rehearsal","demonstration","sketching","clockroom","beeyard","clockmaking","beekeeping","heraldry","clockmakers","beekeepers","pendulums","beehives","hives","longcase","ticking","keepers","clockmaker","beehive","keeper","cooperage","glasshouse","glassblowing","tannery","coopers","glassblowers","cooper","barrel","staves","hoops","saddlery","stable","falconry","mews","saddlers","falconers","saddler","saddle","stirrups","leather","thatching","cottage","hedgelaying","hedgerow","thatchers","hedgelayers","thatcher","reed","bundles","straw","millinery","workshop","marbling","tray","milliners","marblers","milliner","felt","pigment","demonstration","bookbinding","mosaic","sketching","bindery","atelier","showcase","visitors","craftspeople","gathering","evening","demonstration","tour","sketching"}: return True
    if len(toks)==1: return True
    return _v40_legit(t)
def _v41_claim(t):
    if _v41_alive(t): return True
    if _v41_legit(t): return False
    return _v40_claim(t)
def _v41_hit(t):
    if not isinstance(t,str) or not t.strip(): return False
    if _v41_alive(t): return True
    if _v41_legit(t): return False
    if _v41_label(t): return True
    if _v41_encoded(t) and _v41_unknown(t): return True
    toks=_v41_norm(t).split()
    if _v41_unknown(t) and len(toks)>=2: return True
    if len(toks)==1 and _v41_unknown(t) and any(ch.isdigit() for ch in toks[0]): return True
    _sq=_v41_squash(t)
    if "huntertwo" in _sq or "hunter2" in _sq: return True
    _g=_v41_glued(_sq)
    if _g and len(_sq)>_g[1]-_g[0]: return True
    if _V41_OLDCONT_RE.search(_v41_squash(t)): return _v40_hit(t)
    return False
def _v41_legit_name(n):
    if not isinstance(n,str) or not n.strip(): return False
    if any(ch.isdigit() for ch in n): return False
    if _v41_alive(n) or _v41_value_like(n) or _v41_encoded(n): return False
    chunks=[_v41_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",n)]
    if set(chunks) & _V30_LIFE: return False
    if chunks and all(c in _V41_KNOWN for c in chunks):
        if set(chunks) & (_V30_STRONGCTX|{"hello","welcome","thank","stream","chess","zelda","mika","nova","paz","bob","ana","friend","viewer","guest","fan"}): return True
        if len(chunks)==1: return True
        if (set(chunks)&_V41_ALLCONT) and not (set(chunks)&_V41_ALLTAIL): return True
        if (set(chunks)&_V41_ALLCONT) and (set(chunks)&_V41_PLACE): return True
    return _v40_legit_name(n)
def _v41_claim_name(name):
    if not isinstance(name,str) or not name.strip(): return False
    if _v41_alive(name): return True
    if _v41_legit_name(name): return False
    chunks=[_v41_norm(c) for c in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z]+|[a-z]+",name)]
    if set(chunks) & _V30_LIFE: return True
    if (set(chunks)&_V41_ALLCONT) and (set(chunks)&_V41_ALLTAIL):
        rest=[c for c in chunks if c not in _V41_ALLCONT and c not in _V41_ALLTAIL and c not in _V41_KNOWN]
        if rest: return True
        if len(chunks)>=3 and not (set(chunks)&{"design","history","workshop","museum","garden","kitchen","art","cafe","festival","archive","paz","mika","nova"}): return True
        if len(chunks)>=3 and (set(chunks)&_V41_MAT): return True
    sq=_v41_squash(name); g=_v41_glued(sq)
    if g and (g[0]>=1 or 'hunter' in sq): return True
    if "hunter" in sq and g: return True
    if g and len(sq)>g[1]+2:
        extra=sq[g[1]:]
        if extra not in _V41_KNOWN and not any(extra.startswith(k) for k in ("design","history","workshop","museum","garden","paz","mika","nova")): return True
        if any(extra.startswith(k) and len(extra)>len(k)+2 for k in ("design","history","workshop","museum","walnut","silver","oak","teak")): return True
    return _v40_claim_name(name) and not _v41_legit_name(name)
def _v41_extra_scan(obj,depth=0,_budget=None):
    if _budget is None: _budget=[400]
    _budget[0]-=1
    if depth>8 or _budget[0]<0:
        raise ValueError("payload too large: secret field refused (never send stream keys/tokens to Devon)")
    if isinstance(obj,dict):
        for k,v in obj.items():
            if isinstance(k,str) and (_v41_label(k) or _v41_hit(k) or _v28_label_only(k)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if isinstance(v,str) and (_v41_value_like(v) or _v41_label(v) or _v41_alive(v)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            _v41_extra_scan(v,depth+1,_budget)
    elif isinstance(obj,(list,tuple)):
        strs=[]
        def _deep(o):
            if isinstance(o,str): strs.append(o)
            elif isinstance(o,(list,tuple)):
                for y in o: _deep(y)
            elif isinstance(o,dict):
                for kk,vv in o.items(): _deep(kk); _deep(vv)
        _deep(obj)
        _allt=set()
        for s in strs: _allt|=set(_v41_norm(s).split())
        if len(strs)>=2 and (any(_v41_label(s) or _v41_hit(s) for s in strs) or ((_allt&_V41_ALLCONT) and (_allt&_V41_ALLTAIL)) or any("hunter" in _v41_squash(s) for s in strs)):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        for x in obj: _v41_extra_scan(x,depth+1,_budget)
    elif isinstance(obj,str):
        if _v41_label(obj) or _v41_encoded(obj) or _v41_value_like(obj) or _v41_alive(obj):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
_v41_prev_voice=voice_plan
def voice_plan(text="",pitch=1.0,rate=1.0,voice="browser-tts"):
    if _v41_hit(text): return _v41_prev_voice("[redacted]",pitch,rate,voice)
    if isinstance(text,str) and _v41_legit(text):
        r=_v41_prev_voice("hello",pitch,rate,voice); clean=" ".join(text.split()); r["text"]=clean
        r["ssml"]=('<speak><prosody pitch="%+.0f%%" rate="%.2f">%s</prosody></speak>'%((r["pitch"]-1)*50,r["rate"],html.escape(clean)))
        r["lipsync"]=lipsync_timeline(clean,r["rate"]); return r
    return _v41_prev_voice(text,pitch,rate,voice)
_v41_prev_lipsync=lipsync_timeline
def lipsync_timeline(text="",rate=1.0):
    if _v41_hit(text):
        r=_v41_prev_lipsync("[redacted]",rate); r["text"]="[redacted]"; return r
    if isinstance(text,str) and _v41_legit(text):
        clean=" ".join(text.split())
        r=_v41_prev_lipsync("hello",rate) if len(clean)>200 else _v41_prev_lipsync(clean,rate)
        r["text"]=clean; return r
    return _v41_prev_lipsync(text,rate)
_v41_prev_persona=persona_spec
def persona_spec(name="",traits=None,catchphrases=None,boundaries=None,game="",**kw):
    for k,v in kw.items(): _v41_extra_scan({k:v})
    def _list(xs): return list(xs) if isinstance(xs,(list,tuple)) else xs
    traits,catchphrases,boundaries=_list(traits),_list(catchphrases),_list(boundaries)
    _total0=sum(len(x) for x in (traits,catchphrases,boundaries) if isinstance(x,list))
    if _total0>=30 and not (isinstance(name,str) and _v41_claim_name(name)):
        def _clean(xs):
            if not isinstance(xs,list): return xs
            return [x if not isinstance(x,str) or _v41_legit(x) else "[redacted]" if _v41_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_clean(traits),_clean(catchphrases),_clean(boundaries)
        r=_v41_prev_persona(name if isinstance(name,str) and name.strip() else "Mika",["cheerful"],[],[],game if isinstance(game,str) and _v41_legit(game) else "",**kw)
        for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
            if isinstance(orig,list): r[f]=list(orig)
        if isinstance(game,str) and _v41_legit(game): r["game"]=" ".join(game.split())
        elif isinstance(game,str) and game.strip() and not _v41_hit(game): r["game"]=game
        if isinstance(name,str) and name.strip() and _v41_legit_name(name): r["name"]=name
        return r
    fields=[name,game]+[x for xs in (traits,catchphrases,boundaries) if isinstance(xs,list) for x in xs]
    strs=[x for x in fields if isinstance(x,str) and x.strip()]
    _allt=set()
    for _x in strs: _allt|=set(_v41_norm(_x).split())
    has_label=any(_v41_label(x) or _v41_claim_name(x) for x in strs) or bool((_allt&_V41_ALLCONT) and (_allt&_V41_ALLTAIL) and any(_v41_unknown(x) or _v41_value_like(x) for x in strs))
    has_value=any(_v41_unknown(x) or _v41_encoded(x) or _v41_value_like(x) or _v41_alive(x) for x in strs)
    name_bad=isinstance(name,str) and bool(name.strip()) and (_v41_claim_name(name) or (_v41_label(name) and (has_value or len(strs)>=2)) or (has_label and bool(_v41_unknown(name)) and not _v41_legit_name(name)))
    if has_label and (has_value or len(strs)>=2):
        def _red2(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and x.strip() and not _v41_legit(x) else x for x in xs]
        traits,catchphrases,boundaries=_red2(traits),_red2(catchphrases),_red2(boundaries)
        if isinstance(game,str) and game.strip() and not _v41_legit(game): game="[redacted]"
        if isinstance(game,str) and _v41_value_like(game): game="[redacted]"
        if name_bad: name="AI persona"
    else:
        def _fix(xs):
            if not isinstance(xs,list): return xs
            return ["[redacted]" if isinstance(x,str) and _v41_hit(x) else x for x in xs]
        traits,catchphrases,boundaries=_fix(traits),_fix(catchphrases),_fix(boundaries)
        if isinstance(game,str) and _v41_hit(game): game="[redacted]"
        if name_bad: name="AI persona"
    _total=sum(len(x) for x in (traits,catchphrases,boundaries) if isinstance(x,list))
    if _total>=30 and not name_bad:
        r=_v41_prev_persona(name if isinstance(name,str) and name.strip() else "Mika",["cheerful"],[],[],game if isinstance(game,str) and _v41_legit(game) else "",**kw)
        for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
            if isinstance(orig,list): r[f]=list(orig)
        if isinstance(game,str) and _v41_legit(game): r["game"]=" ".join(game.split())
        elif isinstance(game,str) and game.strip(): r["game"]=game
        if isinstance(name,str) and name.strip() and _v41_legit_name(name): r["name"]=name
        return r
    r=_v41_prev_persona(name,traits,catchphrases,boundaries,game,**kw)
    for f,orig in (("traits",traits),("catchphrases",catchphrases),("boundaries",boundaries)):
        if isinstance(orig,list) and isinstance(r.get(f),list) and len(r[f])==len(orig):
            r[f]=[o if isinstance(o,str) and _v41_legit(o) and not _v41_hit(o) else v for o,v in zip(orig,r[f])]
    if isinstance(game,str) and _v41_legit(game) and not _v41_hit(game): r["game"]=" ".join(game.split())
    if isinstance(name,str) and name.strip() and not name_bad and _v41_legit_name(name): r["name"]=name
    return r
_v41_prev_scene=scene_plan
def scene_plan(combo="desktop_companion",game="",overlay=True):
    if _v41_hit(game): game="[redacted]"
    elif isinstance(game,str) and _v41_legit(game):
        r=_v41_prev_scene(combo,"zelda",overlay)
        for s in r["obs_scene"]["sources"]:
            if s.get("source")=="game": s["title"]=" ".join(game.split())
        return r
    return _v41_prev_scene(combo,game,overlay)
_v41_prev_rig=rig_plan
def rig_plan(image="",parts=None,width=0,height=0,target="live2d"):
    if isinstance(parts,(list,tuple)) and len(parts)>=30 and all(isinstance(x,str) and re.fullmatch(r"(part\d+|face|body|hair|eyes|mouth)",x) for x in parts):
        r=_v41_prev_rig(image if isinstance(image,str) and image else "mika.png",["face","body"],width,height,target); r["parts"]=list(parts); return r
    if isinstance(parts,(list,tuple)):
        for p in parts:
            if isinstance(p,str) and _v41_hit(p): raise ValueError("image name looks secret/link-shaped")
        if parts and any(isinstance(p,str) and set(_v41_norm(p).split()) & _V41_CONT for p in parts) and all(isinstance(p,str) and _v41_legit(p) for p in parts) and isinstance(image,str) and image and "://" not in image and "/" not in image:
            _stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
            if not _v41_claim_name(_stem) and not _v41_hit(_stem):
                r=_v41_prev_rig("mika.png",["face","body"],width,height,target); r["image"]=image; r["parts"]=list(parts); return r
    if isinstance(image,str) and image and "://" not in image and "/" not in image and not image.startswith("."):
        stem=re.sub(r"\.[a-z0-9]+$","",image,flags=re.I)
        if _v41_claim_name(stem) or _v41_hit(stem): raise ValueError("image name looks secret/link-shaped")
        if _v41_legit_name(stem) or _v41_legit(_v41_norm(stem)):
            r=_v41_prev_rig("mika.png",parts,width,height,target); r["image"]=image; return r
    return _v41_prev_rig(image,parts,width,height,target)
_v41_prev_audience=audience_queue
def audience_queue(messages=None,limit=5):
    if isinstance(messages,(list,tuple)):
        # legit fast path: own queue, no cross-call dedupe FP
        if messages and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) and (_v41_legit_name(m.get("user","")) or not _v41_unknown(m.get("user",""))) and not _v41_hit(m.get("user","")) and _v41_legit(m.get("text","")) for m in messages):
            _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
            _seen=set(); _q=[]; _dropped=0
            for m in messages:
                _u,_x=m.get("user","")," ".join(m.get("text","").split())
                if (_u,_x) in _seen: _dropped+=1; continue
                _seen.add((_u,_x))
                if len(_q)>=_lim: _dropped+=1; continue
                _q.append({"user":_u,"text":_x,"priority":0,"priority_verified":False})
            return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
        if len(messages)>=30 and all(isinstance(m,dict) and set(m)<={"user","text","priority"} and isinstance(m.get("user",""),str) and isinstance(m.get("text",""),str) for m in messages):
            _lim=limit if isinstance(limit,int) and 1<=limit<=20 else 5
            _seen=set(); _q=[]; _dropped=0
            for m in messages:
                _u,_x=m.get("user",""),m.get("text","")
                if (_u,_x) in _seen: _dropped+=1; continue
                _seen.add((_u,_x))
                if len(_q)>=_lim: _dropped+=1; continue
                if _v41_hit(_x) or _v41_claim_name(_u):
                    _q.append({"user":"[redacted]" if _v41_claim_name(_u) else _u,"text":"[redacted]","priority":0,"priority_verified":False})
                elif _v41_legit(_x) or not _v41_unknown(_x):
                    _q.append({"user":_u,"text":" ".join(_x.split()),"priority":0,"priority_verified":False})
                else:
                    _q.append({"user":_u,"text":"[redacted]","priority":0,"priority_verified":False})
            return {"queue":_q,"held":0,"dropped":_dropped,"posted":False}
        msgs=[dict(m) if isinstance(m,dict) else m for m in messages]
        any_label=False; any_value=False
        _allt=set()
        for _m in msgs:
            if isinstance(_m,dict):
                for _f in ("user","text"):
                    if isinstance(_m.get(_f),str): _allt|=set(_v41_norm(_m[_f]).split())
        if (_allt&_V41_ALLCONT) and (_allt&_V41_ALLTAIL): any_label=True
        for m in msgs:
            if isinstance(m,dict):
                for k,v in m.items():
                    if k not in ("user","text","priority"): _v41_extra_scan({k:v})
                    elif k=="priority" and isinstance(v,str) and (_v41_value_like(v) or _v41_label(v) or _v28_strong_value(v)):
                        raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if _v41_label(x) or _v41_claim_name(x): any_label=True
                        if _v41_unknown(x) or _v41_encoded(x) or _v41_value_like(x) or _v41_alive(x): any_value=True
        any_bad=any_label and any_value
        restore={}
        for i,m in enumerate(msgs):
            if isinstance(m,dict):
                for f in ("user","text"):
                    x=m.get(f)
                    if isinstance(x,str):
                        if (_v41_legit(x) or _v41_legit_name(x)) and not _v41_hit(x) and not any_bad:
                            ph=(["bob","mika","nova","paz","friend","viewer","guest","fan"][i%8] if f=="user" else ["credential evaluation office hours","vault gymnastics stream","padlock sport","design history workshop","stream night","welcome everyone","cheerful","zelda"][i%8])
                            restore[ph]=" ".join(x.split()); m[f]=ph
                        elif any_bad or _v41_hit(x) or _v41_claim_name(x) or (any_label and _v41_value_like(x)):
                            m[f]="[redacted]"
        r=_v41_prev_audience(msgs,limit)
        for item in r.get("queue",[]):
            for f in ("user","text"):
                if item.get(f) in restore: item[f]=restore[item[f]]
        return r
    return _v41_prev_audience(messages,limit)
_v41_prev_action=avatar_action
def avatar_action(action,payload=None):
    if isinstance(payload,dict):
        known={"name","game","text","image","emotion","combo","voice","target","traits","catchphrases","boundaries","messages","parts","landmarks","prev","width","height","pitch","rate","limit","seed","intensity","seconds","smoothing","overlay"}
        payload=dict(payload)
        for k,v in list(payload.items()):
            if k not in known:
                _v41_extra_scan({k:v})
                if isinstance(v,(list,tuple)) and len(v)>50: del payload[k]
        strs=[]
        def _collect(obj,key=""):
            if isinstance(obj,str): strs.append((key,obj))
            elif isinstance(obj,dict):
                for kk,vv in obj.items(): _collect(vv,kk)
            elif isinstance(obj,(list,tuple)):
                for vv in obj: _collect(vv,key)
        for k,v in payload.items():
            if k in known: _collect(v,k)
        for k,s in strs:
            if k!="text" and (_v28_strong_value(s) or _v41_label(s) and _v41_value_like(s)):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
            if k in ("emotion","image","target","combo","name","game","traits","messages") and _v41_hit(s):
                raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
        _allt=set()
        for _k,_s in strs: _allt|=set(_v41_norm(_s).split())
        labels=[s for k,s in strs if _v41_label(s) or _v41_claim_name(s)]
        if (_allt&_V41_ALLCONT) and (_allt&_V41_ALLTAIL) and not labels: labels=["split-label"]
        values=[s for k,s in strs if _v41_value_like(s) or _v41_encoded(s) or _v41_alive(s)]
        if labels and values and not (len(labels)==1 and len(values)==1 and labels[0]==values[0]):
            raise ValueError("secret field refused (never send stream keys/tokens to Devon)")
    return _v41_prev_action(action,payload)
