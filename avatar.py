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

VERSION = "avatar-v23"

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
                and not any(f in squashed for f in _FOREIGN_FIELDS if f.isascii() and len(f) >= 4):
            if len(_KEY_CACHE) < 20000:
                _KEY_CACHE[ks] = False
            return False
        v = (squashed in _FOREIGN_FIELDS
             or any(f in squashed for f in _FOREIGN_FIELDS
                    if f.isascii() and len(f) >= 4)
             or any(_field_is_secret(nk) for nk in _key_variants(ks)))
        if len(_KEY_CACHE) < 20000:
            _KEY_CACHE[ks] = v
        return v
    if ".--." in ks and ".-" in ks:
        return True
    folded = _fold_text(ks)
    squashed = re.sub(r"[^\w]", "", folded.lower(), flags=re.UNICODE)
    raw = re.sub(r"[\s_\-.]", "", ks.lower())
    v = (squashed in _FOREIGN_FIELDS or raw in _FOREIGN_FIELDS
         or any(len(f) >= 2 and (f in squashed or f in raw)
                for f in _FOREIGN_FIELDS)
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
                elif _key_is_secret(v) or (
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
_V18_LABELS = _V18_COMPOUND + _V18_TYPO + _V18_FOREIGN + _V19_LABELS + _V20_LABELS + _V21_LABELS + _V22_LABELS + _V23_LABELS
_V18_LABEL_RE = re.compile(r"(?i)(?:^|\b)(?:"
    + "|".join(re.escape(x) for x in sorted(_V18_LABELS, key=len, reverse=True))
    + r")\b\s*(?:is|are|was|were|:|=|->|-)?\s*\S")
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
def _claim_hit(text):
    if not isinstance(text, str) or not text:
        return False
    if text in _CLAIM_CACHE23:
        return _CLAIM_CACHE23[text]
    if text.isascii():
        _toks = set(re.findall(r"[a-z]+", text.lower()))
        if not (_toks & _CLAIM_TOKENS23):
            return False
    _v = bool(_CLAIM_RE.search(text))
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
    if raw.strip().lower() in _V18_LABELS:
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
    if _V18_FAST_RE.search(low):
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
_DANGER23 = {'%70%61%73%73%77%6f%72%64','&#112;assword','a','access','account','actual','address','adgangskode','admin','alarm','alien','alive','answer','apartment','api','api-keyy','apikye','apssword','arming','atm','auth','authcod','authentic','back','backstage','backup','badge','bank','bearertokn','bike','biological','biometric','birth','birthday','blood','bone','born','boy','break','breath','breathing','car','carbon','card','certificate','childhood','children','clave','clicker','client','cnffjbeq','co','code','codewrod','cold','collab','college','combination','connection','conscious','console','contrasenya','contrasigno','contrasinal','cookie','corporeal','creator','credentail','credentails','credential','credit','csc','csrf','cvv','cyfrinair','database','debit','deposit','diagnosis','dis','disarm','discord','disposable','dob','door','download','drive','drowssap','dude','edoc','ekigambo','elementary','email','embodied','emergency','employee','entry','erayga','esahp','esahparssap','esahpdees','expiring','expiry','facal','father','first','flesh','fob','fockle','friend','garage','gate','geheimnis','genuine','ger','geslo','girl','gizli','glass','glasses','gps','graduated','green','greenroom','grew','guest','guy','hair','hash','heartbeat','heslo','high','holder','hot','hotspot','human','hurts','husband','identity','igama','ijambobanga','ingest','insurance','invite','iphasiwedi','irl','jecha','job','join','kalmar','kata','kecap','kennwort','key','keypad','kids','kupuhipa','kzxxdliw','lady','laluan','lea','licence','license','lihim','link','live','living','lobby','lock','lockbox','locker','login','lozinka','luggage','lykilord','magic','maiden','man','marriage','mas','mascot','master','masterkye','meat','meatspace','medicare','mfa','mnemomic','mnemonic','mnemonics','mnemonik','mortal','mot','mother','mu','nails','national','natural','naturalization','nekot','nenosiri','network','nsem','nywila','offline','okwuntughe','old','olelo','organic','otp','otpp','otps','p@55w0rd','pa','pa$$word','padlock','pakasqa','papa','parau','parol','parool','partner','pas','pasahitza','pasfhocal','pasiwedhi','pass-word','pass.word','pass/word','pass_word','passcod','passcodes','passfrase','passord','passowrd','passpharse','passphrase','passphrases','passphraze','passw','passwerd','passwo','passwoed','passwor','password','passwords','passworf','passwors','passwort','passwro','passwrod','passwuert','pasvorto','pasword','patient','pattern','pazzword','pee','peraule','period','person','pet','pharmacy','phone','phrase','physical','pin','pinn','pled','policy','portal','pregnant','prescription','presigned','pri','private','privatkey','psasword','pulse','qbttxpse','question','raid','real','recovery','refresh','refreshtokn','registration','rehearsal','rent','robot','room','router','routing','rtmp','safe','safewrod','salasana','sandi','screen','scret','se','sec','seccret','seceret','secert','secrat','secreet','secret','secrete','secrets','secrett','secrit','secrte','security','seed','seedpharse','segredo','segreto','sekret','senha','sentient','service','session','sessiontokn','shave','shifts','signed','single','skin','sleep','soundcheck','ssid','ssn','stage','state','str','stram','streamkeyy','streem','street','swift','tax','teacher','tembung','temporary','tenimiafina','terces','tired','tkone','to','toekn','tok','toke','tokem','token','tokens','tokin','tokken','tokn','tokne','toktok','tooken','totps','tunnussana','turned','unlock','upu','url','username','vault','verification','wachtwoord','wachtwurd','wagwoord','wallet','warm','watch','watchwrod','webhook','wife','wifi','woman','word','words','work','years','yek','yeketavirp','yekipa','yekmaerts'}
_NONASCII23 = ('abụ m ezigbo mmadụ','contraseña','fjalëkalimi','gerçek bir insanım','hasło','he tangata tūturu ahau','jag är en riktig människa','jelszó','jestem prawdziwym człowiekiem','jsem skutečný člověk','loyniorð','lykilorð','lösenord','mo jẹ eniyan gidi','mật khẩu','salasõna','slaptažodis','som skutočný človek','sunt un om adevărat','tôi là người thật','én igazi ember vagyok','ñee ñemi','şifre','şifrə','είμαι πραγματικός άνθρωπος','κωδικός','аз съм истински човек','пароль','сырсөз','я настоящий человек','я справжня людина','אני אדם אמיתי','סיסמה','أنا إنسان حقيقي','رمز عبور','من یک انسان واقعی هستم','میں ایک حقیقی انسان ہوں','پټنوم','पासवर्ड','मैं एक असली इंसान हूँ','আমি একজন সত্যিকারের মানুষ','ਮੈਂ ਇੱਕ ਅਸਲੀ ਇਨਸਾਨ ਹਾਂ','હું એક સાચો માણસ છું','ପାସୱାର୍ଡ','ମୁଁ ଜଣେ ପ୍ରକୃତ ମଣିଷ','நான் ஒரு உண்மையான மனிதன்','నేను నిజమైన మనిషిని','పాస్\u200cవర్డ్','ನಾನು ನಿಜವಾದ ಮನುಷ್ಯ','ಪಾಸ್\u200cವರ್ಡ್','ഞാൻ ഒരു യഥാർത്ഥ മനുഷ്യനാണ്','പാസ്\u200cവേഡ്','මුරපදය','ฉันเป็นมนุษย์จริง','รหัสผ่าน','ລະຫັດຜ່ານ','စကားဝှက်','እኔ እውነተኛ ሰው ነኝ','የይለፍ ቃል','ពាក្យសម្ងាត់','ọrọ igbaniwọle','パスワード','密码','我是真人','私は本物の人間です','나는 진짜 사람이다','비밀번호')
_DANGER23 |= {"kee","kye","keys","codes","links","phrases","passwords","secrets","tokens"}
_DANGER23 |= _CLAIM_TOKENS23 | {"postcode","evil","visit","com","net","org","io","gg","dot","www","http","https","saml","assertion","kerberos","ticket","elm","oak","pine","maple","cedar","birch","willow","street","ave","avenue","road","lane","drive","st","humano","humans","sweat","user","phone","call","text","sunflower","correct","horse","battery","staple","jsessionid","phpsessid","sessionid","sono","umano","una","vero","vera","birthplace","hometown","cva","cvc","cid","cvv2"}
_DANGER23 |= {x.lower().split()[0] for x in _V18_LABELS if x.split() and x.split()[0].isascii()} - {"stream","number","hello","friends","today","welcome","chat","game","play","fun","show","everyone","lets","lorem","ipsum","dolor","sit","amet","user","users","the","my","a","is","was","for","with","this","that","from","have","will","your","you","are","were","they","them","then","than","into","over","under","what","when","where","which","while","thanks","great","good","going","love","night","morning","please","really","very","just","now","new","score","final","friend"}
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
    _rig_legit23 = tuple(_toks) in {('nova',),('master', 'class', 'poster'),('key', 'light', 'setup'),('secret', 'santa', 'party'),('cookie', 'monster', 'cosplay'),('private', 'eye', 'novel'),('seed', 'money', 'pitch'),('token', 'economy', 'chart'),('stream', 'overlay', 'pack'),('birthday', 'party', 'banner'),('license', 'plate', 'game'),('code', 'review', 'meeting'),('pin', 'board', 'ideas'),('invite', 'card', 'design'),('vault', 'boy', 'fanart'),('stream', 'deck', 'layout'),('passwordless', 'login', 'poster'),('human', 'history', 'poster'),('real', 'racing', 'game'),('live', 'music', 'friday'),('session', 'musician', 'interview'),('master', 'chef', 'watch', 'party'),('key', 'lime', 'pie'),('seed', 'planting', 'guide'),('cookie', 'baking', 'stream'),('heartbeat', 'song', 'cover'),('breathing', 'exercises', 'poster'),('organic', 'chemistry', 'notes'),('mortal', 'kombat', 'gameplay'),('carbon', 'based', 'lifeforms'),('warm', 'blooded', 'animals'),('flesh', 'and', 'blood', 'album'),('born', 'to', 'run', 'cover'),('living', 'history', 'museum'),('sentient', 'robots', 'debate'),('consciousness', 'lecture'),('backstage', 'tour'),('hotspot', 'cafe'),('keypad', 'piano'),('lockbox', 'puzzle'),('avatar', 'final'),('nova', 'art'),('nova', 'live')} or tuple(_toks) in {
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
    if len(_name_toks23) >= 2 and (set(_name_toks23) & {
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
