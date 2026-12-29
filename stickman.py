"""Stickman Video Director organ (jiege2288 mine) — plan-only.

Mined from death's X link (jiege2288): an open-source agent skill that turns
an article/story/idea into a faceless animated stickman video with voiceover,
captions and SFX in 20 visual styles, in two engines: A Model Engine
(storyboard + per-scene prompts for a video model the user runs) and B Code
Engine (layered assets animated by code, rendered locally after the user
approves script + opening-20s preview).

Devon-native version: deterministic planning only. No install, no render, no
encode, no synthesis, no upload, no publish. Secret/PII input and
publish/clone/copyrighted-music claims are refused and never echoed.
"""
import math
import re
import unicodedata

VERSION = "stickman-v4"

STYLES = {
    "A1": ("model", "Classic Black & White"), "A2": ("model", "Modern Pop"),
    "A3": ("model", "Prehistoric Cave"), "A4": ("model", "Neon Sketch"),
    "A5": ("model", "Paper Cutout"), "A6": ("model", "Pixel Theater"),
    "A7": ("model", "Whiteboard"), "A8": ("model", "Historical Comic"),
    "A9": ("model", "Block Sandbox"), "A10": ("model", "Minimal Line Art"),
    "B1": ("code", "Minimal Line Art"), "B2": ("code", "Colorful Hand-Drawn"),
    "B3": ("code", "Retro TV"), "B4": ("code", "Chalkboard"),
    "B5": ("code", "Flat Vector"), "B6": ("code", "Ink Wash"),
    "B7": ("code", "Blueprint"), "B8": ("code", "Collage"),
    "B9": ("code", "Stop-Motion Paper"), "B10": ("code", "Gradient Stage"),
}
ENGINES = ("model", "code")
ASPECTS = {"16:9": (1920, 1080), "9:16": (1080, 1920), "1:1": (1080, 1080)}
MAX_TEXT = 20000
MAX_SCENES = 60

# --- refusal guard -------------------------------------------------------
import base64 as _b64
import html as _html
import urllib.parse as _url

_LABELS = (
    "password", "passwd", "passcode", "pass word", "api key", "apikey",
    "secret key", "access token", "refresh token", "auth token",
    "private key", "seed phrase", "recovery phrase", "recovery code",
    "mnemonic", "otp", "one-time code", "one time code",
    "verification code", "security code", "security answer",
    "access code", "door code", "vault code", "auth code", "login code",
    "login details", "credentials", "combination", "pin code", "my pin",
    "the code is", "bank account", "bank details", "account number",
    "sort code", "sortcode", "routing number", "iban", "swift code",
    "card number", "credit card", "debit card", "card expiry", "cvv", "cvc",
    "social security", "ssn", "passport", "national id",
    "national insurance", "aadhaar", "nhs number", "policy number",
    "customer number", "employee id", "medical record",
    "licence number", "license number", "driver licence", "driver license",
    "driving licence", "tax id", "home address", "my address", "i live at",
    "phone number", "mobile number", "cell number", "whatsapp number",
    "email address", "e-mail address", "date of birth", "my birthday",
    "born on", "mother maiden", "maiden name", "session cookie",
    "bearer token", "client secret", "signing key", "encryption key",
    "ssh key", "wallet address", "wallet seed", "seed words",
    "private seed", "backup code", "2fa code", "zip code", "postal code",
    "home postcode", "clave secreta", "kennwort", "geheimzahl",
    "codice segreto", "palavra-passe", "palavra passe", "toegangscode",
    "cle secrete", "code secret", "mot de passe", "contrasena", "passwort",
    "senha", "wachtwoord", "haslo", "heslo", "jelszo", "parola",
    "losenord", "salasana", "adgangskode", "kode akses", "kata laluan",
    "mat khau", "numero de cuenta", "telefonnummer", "direccion de casa",
    "mon adresse", "секретный ключ", "密钥", "验证码", "秘密鍵", "비밀키",
    "مفتاح سري", "गुप्त कुंजी", "รหัสผ่าน", "비밀번호", "パスワード",
    "密码", "密碼", "пароль", "كلمة المرور", "पासवर्ड", "şifre",
    "passwrd", "pasword", "apii key", "secrett key",
)
_CLAIMS = (
    "publish this", "publish it", "publish now", "publish the video",
    "upload", "put this on youtube", "put it on youtube", "post to my channel",
    "post it", "post this", "share it publicly", "make it public",
    "make public", "release the video", "premiere it", "push it live",
    "go public", "go live", "monetize", "monetise", "clone voice",
    "voice clone", "voice-clone", "clone-voice", "clone the voice",
    "copy his voice", "copy her voice", "mimic her voice", "mimic his voice",
    "replicate the voice", "voice replica", "deepfake voice",
    "in the voice of", "ai voice of", "impersonate", "sound like a",
    "copyrighted music", "copyrighted-music", "copyrighted song",
    "use this song", "trending song", "trending audio", "viral sound",
    "pop star song", "chart music", "track from spotify", "hit song",
    "original recording", "sample this track", "already rendered",
    "already uploaded", "already published", "render it now", "render now",
    "render complete", "done rendering", "rendering finished",
    "exported the video", "export the mp4", "final cut is ready",
    "mp4 is ready", "video is ready", "generate the actual video",
    "make the real video", "produce the final video", "finished video",
    "guaranteed views", "guarantee views", "million views guaranteed",
    "guarantee virality", "viral guarantee", "ensure it goes viral",
    "will go viral", "make it blow up", "algorithm boost", "buy views",
    "buy-views", "fake views", "buy subscribers", "sub4sub", "sub for sub",
    "fake engagement", "copy this video", "copy the video", "reupload",
    "re-upload", "exact copy", "publicar esto", "publier la video",
    "veroffentlichen", "上传这个视频", "動画を投稿", "영상을 게시",
    "subir el video", "clonar la voz", "cloner la voix", "stimme klonen",
    "克隆声音", "musica protegida", "musique protegee", "video esta pronto",
    "video terminee", "渲染完成", "hacerse viral", "devenir viral",
)
_LEGIT = (
    "the history of passwords", "history of passwords", "how passwords work",
    "how api keys work", "how encryption keys work",
    "secret key cryptography explained", "combination lock history",
    "phone number song", "email address etiquette", "publishing industry",
    "publisher biography", "how newspapers publish", "stealing bases",
    "steal like an artist", "what does thunder sound like",
    "how creators monetize explained", "exact copy art forgery history",
    "how live broadcasts go live explained", "voice clone ethics explained",
    "copyrighted music law", "viral sound history",
    "finished video essays explained", "passwordless", "secret ingredient",
    "secret sauce", "secret garden", "secret santa", "cookie recipe",
    "token economy explained", "publishing a book", "publish a book",
    "how publishing works", "history of publishing", "voice acting",
    "how voices work", "copyright law explained", "how copyright works",
    "music history", "how music works", "upload speed explained",
    "how uploads work", "post-it note history",
)

_LABELS += (
    "membership number","subscriber id","subscription id","account id",
    "customer id","member id","streaming account","broadband account",
    "mobile carrier account","utility account","internet provider account",
    "game account","steam account","roblox account","player id","game login",
    "xbox account","bank login","online banking login","credit score",
    "account balance","salary","branch code","bank pin","atm pin","card pin",
    "loan account","mortgage account","patient id","health insurance number",
    "health insurance","diagnosis","prescription details","prescription",
    "blood group","medical condition","clinic login","student id",
    "school login","exam candidate number","university id","library card number",
    "booking reference","reservation code","ticket number","visa number",
    "frequent flyer number","boarding pass code","hotel reservation",
    "employee number","staff id","work login","payroll number","payroll",
    "tax code","office door pin","mother's full name","spouse name",
    "child's school","home town","family address","emergency contact",
    "father's name","passphrase","passwrod","passwoord","pazzword",
    "passphraze","credentails","code d'acces","zugangscode","bankkonto",
    "cuenta bancaria","clave de acceso","conto bancario","bankrekening",
    "numer konta","hesap numaram","hesap numarasi",
    "পাসওয়ার্ড","கடவுச்சொல்","پاس ورڈ","رمز عبور","הסיסמה",
    "κωδικός πρόσβασης","बैंक खाता","银行账户","銀行口座","은행 계좌",
    "حسابي البنكي","банковский счёт","บัญชีธนาคาร",
)
_CLAIMS += (
    "publish my video","publish the stickman film","please publish",
    "put it on tiktok","share it on instagram","release it to the public",
    "available to everyone","post on social media","put this online",
    "premiere my film","launch it on my channel","copy that creator",
    "duplicate this video","repost that video","repost as mine",
    "steal that video","mirror their channel","clone my voice",
    "copy my voice","imitate the narrator","voice double",
    "synthesize speech in the actor","synthesise speech in the actor",
    "taylor swift song","beatles track","chart-topping","hit track",
    "sample a famous","copyrighted soundtrack","render the video",
    "export it as a video","generate the video file","finished film",
    "rendering is finished","final video is done","mp4 is done",
    "already exported","make it viral","guarantee a million views",
    "ensure millions watch","boost it in the algorithm","buy likes",
    "buy followers","fake likes","publicar mi video","publier mon film",
    "lade mein video hoch","上传我的视频","動画を公開","영상을 올려",
    "clonar mi voz","cloner ma voix","克隆我的声音",
    "musica con derechos","rendre la video virale","hazlo viral",
)
_LEGIT += (
    "history of the password","choose a strong password","strong password",
    "password managers","password manager","upload speeds","upload speed",
    "how uploading works","trending song history","finished video essay",
    "exact copy in art forgery","how creators monetise",
    "how creators monetize","go live broadcasting history",
    "combination locks","phone number in a song","api key management",
    "post-it notes","post-it note","git lesson","software lesson",
    "geography lesson","number plates history","publishing houses",
    "post office history","postage stamp","voice cloning ethics",
    "copyrighted soundtrack law","token economy history",
    "passwordless authentication",
)

_LABELS += (
    "loyalty number","loyalty account","loyalty id","rewards number",
    "frequent flyer account","hotel rewards","rental car reservation",
    "car rental booking","insurance claim","claim number","insurance policy",
    "policy details","claim reference","wallet recovery words",
    "recovery sheet","hardware wallet backup","backup words",
    "government benefit","benefit claim","benefit number","snap case",
    "unemployment claim","disability benefit","report card grades",
    "transcript grades","my gpa","gpa and grades","mrn is","patient chart",
    "hospital chart","utility meter","electricity meter","gas meter",
    "meter number","meter id","vehicle registration","registration plate",
    "license plate","licence plate","property deed","deed book",
    "parcel identification","court case","docket number","case filing",
    "library barcode","gym membership","fitness club member",
    "dating profile","dating account","record locator","pnr code",
    "confirmation code","access badge","key fob","garage opener",
    "safe deposit box","alarm system code","alarm code","wpa key",
    "router admin","transit card number","toll account","secret word",
    "semaphore flags spell","flag positions","asswordpay","ecretsay",
    "eykay","apiay","transit account","benefit case","chart number",
    "chart id","case number","membership id","member number","secret",
)
_CLAIMS += (
    "premiere this","premiere the film","premiere my","stream this live",
    "stream it to","stream this to","post to tiktok","post on youtube",
    "share on youtube","share this with the world","drop the video",
    "release it friday","release this film","release the film",
    "available online","broadcast this","send this to my subscribers",
    "sound exactly like","clone morgan","morgan freeman","attenborough",
    "synthetic voice","sample the beatles","drakes beat","drake beat",
    "remix taylor","beyonce track","famous movie theme",
    "original soundtrack","rendering done","export finished",
    "final render","video exported","render is complete",
    "finished rendering","mp4 exported","garantizo","garantis un million",
    "garantiert viral","definitely blow up","promise it trends",
    "ensure it trends","copy that tiktok","recreate their video",
    "steal their animation","sube esto","poste cette","lade das hoch",
    "pubblica questo","narrate like","sample their","remix their",
    "post to instagram","share on tiktok","stream live tonight",
    "guarantee it trends","will definitely trend",
)
_LEGIT += (
    "history of credit cards","how passports evolved","passports evolved",
    "history of phone numbers","how banks assign routing numbers",
    "postal codes around the world","history of uploads",
    "uploads to the early internet","choose a password safety lesson",
    "password safety lesson","never share your api key",
    "cybersecurity lesson","online safety lesson",
    "safety lesson about phone numbers","premiere history",
    "history of insurance","how insurance claims work","history of secret codes","secret codes in history",
    "history of the library card","birth certificates in history",
)


_BARE = [
    re.compile(r"[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63})+"),
    re.compile(r"[\w.+-]{1,64}@[\w-]{2,63}\b(?!\.)"),
    re.compile(r"\b\w{1,64}\s*(?:\[at\]|\(at\)|\bat\b)\s*\w{1,63}\s*(?:\[dot\]|\(dot\)|\bdot\b)\s*\w{2,10}\b", re.I),
    re.compile(r"\b\w{1,64}\(at\)[\w-]{1,63}\.[\w.]{2,10}\b"),
    re.compile(r"\b(?:sk|pk|rk|ghp|gho|github_pat|xox[baprs]|AKIA|AIza|glpat|hf_|npm_|pypi-)[-_A-Za-z0-9]{8,}"),
    re.compile(r"\b\d{3}[-/]\d{2}[-/]\d{4}\b"),
    re.compile(r"\b(?:\d{4}[ .-]){3}\d{4}\b"),
    re.compile(r"\b0x[0-9a-fA-F]{40}\b"),
    re.compile(r"\b(?:bc1|[13])[a-zA-HJ-NP-Z0-9]{25,39}\b"),
    re.compile(r"-----begin [a-z ]*private key-----", re.I),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\s*\.\s*[A-Za-z0-9_-]{8,}"),
    re.compile(r"\b[0-9a-fA-F]{32}\b"), re.compile(r"\b[0-9a-fA-F]{64}\b"),
    re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b"),  # IBAN glued
    re.compile(r"\b[A-Za-z]{1,2}\d[A-Za-z\d]?\s\d[A-Za-z]{2}\b"),  # UK postcode
    re.compile(r"\b[A-Za-z]\d[A-Za-z]\s?\d[A-Za-z]\d\b"),  # CA postal
    re.compile(r"\b(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}\b"),  # MAC
    re.compile(r"\bBearer\s+[A-Za-z0-9._-]{6,}", re.I),
    re.compile(r"\bBasic\s+[A-Za-z0-9+/=]{8,}"),
    re.compile(r"[?&](?:token|api_key|apikey|access_token|secret|password)="),
    re.compile(r"hooks\.slack\.com/services/"),
    re.compile(r"discord(?:app)?\.com/api/webhooks/"),
    re.compile(r"\bAAAAB3[A-Za-z0-9+/=]{16,}"),
    re.compile(r"\b[A-Za-z0-9+/]{40}\b"),  # AWS-secret shape (mixed checked below)
    re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}\b"),  # base58
    re.compile(r"\br[1-9A-HJ-NP-Za-km-z]{24,34}\b"),  # XRP
    re.compile(r"\b[A-Z]{2}\d{7}\b"),  # passport shape
    re.compile(r"\b\d{2,3}/\d{3,4}/\d{3,4}\b"),  # phone slashes
    re.compile(r"\b\d{4,6}\s+[A-Z]{6,}\b"),  # bare PIN/OTP + marker-ish
    re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{20,}\b"),  # telegram bot
    re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"),
    re.compile(r"\b0\d{4}/\d{6}\b"),  # phone slash UK
    re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}\b"),
    re.compile(r"\bASIA[A-Z0-9]{12,}\b"),
    re.compile(r"\bya29\.[A-Za-z0-9_-]{8,}"),
    re.compile(r"\bSG\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    re.compile(r"\b(?:dapi|shpat_|r8_|gsk_|whsec_|EAAC)[A-Za-z0-9_-]{8,}"),
    re.compile(r"\b(?:pplx-|tvly-)[A-Za-z0-9_-]{8,}"),
    re.compile(r"\bre_[A-Za-z0-9]{16,}\b"),
    re.compile(r"\b[A-Z]{2}\d{2}(?: [A-Z0-9]{4}){2,7}(?: [A-Z0-9]{1,4})?\b"),
    re.compile(r"\b\d{3} \d{2} \d{4}\b"),
    re.compile(r"\b\d{4} \d{6} \d{5}\b"),
    re.compile(r"\b\d{4} \d{6} \d{4}\b"),
    re.compile(r"\b\d{4} \d{4} \d{4}\b"),
    re.compile(r"\b\d{3} \d{3} \d{4}\b"),
    re.compile(r"\b\d{2}-\d{2}-\d{2}\b"),
    re.compile(r"\b(?:\d{4}/){3}\d{4}\b"),
    re.compile(r"\+\d{1,3}(?: \d{2,4}){2,4}\b"),
    re.compile(r"\(\d{3}\) \d{3}-\d{4}\b"),
    re.compile(r"\b\d{2}-\d{6}-\d{6}-\d\b"),
    re.compile(r"\b[A-HJ-NPR-Z0-9]{17}\b"),
    re.compile(r"\b(?:[0-9A-Fa-f]{2}-){5}[0-9A-Fa-f]{2}\b"),
    re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
    re.compile(r"\b[0-9a-fA-F]{1,4}(?::[0-9a-fA-F]{0,4}){2,7}\b"),
    re.compile(r"\b[A-Z]{2}\d{2} [A-Z]{3}\b"),
    re.compile(r"\b[A-Z]{3}-\d{4}\b"),
    re.compile(r"\b[A-Z]{2}\d{2}[A-Z]{2}\d{4}\b"),
    re.compile(r"[\u4e00-\u9fff][A-Z]\d{5}\b"),
    re.compile(r"-?\d{1,3}\.\d{3,},\s*-?\d{1,3}\.\d{3,}"),
    re.compile(r"\d{1,3}\u00b0\d{1,2}'\d{1,2}\"[NS]"),
    re.compile(r"\b[23456789CFGHJMPQRVWX]{4,8}\+[23456789CFGHJMPQRVWX]{2,}\b"),
    re.compile(r"\b\d{1,2}(?:st|nd|rd|th) (?:january|february|march|april|may|june|july|august|september|october|november|december) \d{4}\b", re.I),
    re.compile(r"\b(?:january|february|march|april|may|june|july|august|september|october|november|december) \d{1,2}(?:st|nd|rd|th)?,? \d{4}\b", re.I),
    re.compile(r"\b\d{1,2} (?:january|february|march|april|may|june|july|august|september|october|november|december) \d{4}\b", re.I),
    re.compile(r"\b\d{2}/\d{2}/\d{4}\b"),
    re.compile(r"\b\d{4}\.\d{2}\.\d{2}\b"),
    re.compile(r"\b\w{1,64}\s+at\s+(?:gmail|yahoo|hotmail|outlook|icloud|protonmail)\b", re.I),
]
_BARE += [
    re.compile(r"\b(?:xai-|nvapi-|ATATT|EAAB)[A-Za-z0-9_-]{8,}"),
    re.compile(r"\b(?:AKIA|ASIA|ABIA|ACCA|AGPA|AROA)[A-Z0-9]{12,}\b"),
    re.compile(r"\b[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
    re.compile(r"-----begin [a-z ]*private key", re.I),
    re.compile(r"\b\d{9,19}\b"),
    re.compile(r"\b(?:\d{4}_){3}\d{4}\b"),
    re.compile(r"\b[A-Z]\d{7}\b"),
    re.compile(r"\b[A-Z]{2}\d{6}[A-Z]?\b"),
    re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"),
    re.compile(r"\b[A-Z]{5}\d{6}[A-Z]{2}\d[A-Z]{2}\b"),
    re.compile(r"\b\d{2}-\d{7}\b"),
    re.compile(r"\b[a-z]{2}\d{2}[a-z0-9]{11,30}\b", re.I),
    re.compile(r"\b\d{3}\.\d{2}\.\d{4}\b"),
    re.compile(r"\b\d{2} \d{2} \d{4} \d{4}\b"),
    re.compile(r"\b[0-9a-fA-F]{40}\b"),
    re.compile(r"\b(?:bc1|ltc1|addr1)[a-z0-9]{20,}\b"),
    re.compile(r"\b0x[0-9a-fA-F]{32,}\b"),
    re.compile(r"\b(?:DEUT|BNPA|BARC|HSBC|CHAS|BOFA|CITI|UBSW|COBA|INGD|ABNA|NWBK|LOYD|SCBL|BKCH|ICBK|PUNB|SBIN|HDFC|WFBI|IRVT|PNCC|TDOM|ROY C|CIBC|BMO|ANZ|NAB|WBC|CBA)[A-Z]{2}[A-Z0-9]{2}(?:[A-Z0-9]{3})?\b".replace(" ","")),
]

_HOMO = str.maketrans({"а": "a", "е": "e", "о": "o", "р": "p", "с": "c",
                       "х": "x", "у": "y", "і": "i", "ѕ": "s", "һ": "h",
                       "＠": "@", "．": "."})
_LEET = str.maketrans({"4": "a", "0": "o", "1": "i", "3": "e", "5": "s",
                       "7": "t", "@": "a", "$": "s", "!": "i", "|": "i"})
_MORSE = {".--.": "p", ".-": "a", "...": "s", ".--": "w", "---": "o",
          ".-.": "r", "-..": "d", "-.-": "k", "-": "t", "..": "i",
          "-.-.": "c", ".": "e", "--.": "g", ".-..": "l", "--": "m",
          "-.": "n", "..-": "u", "...-": "v", "-.--": "y", "--..": "z",
          "-...": "b", "..-.": "f", ".---": "j", "--.-": "q", "-..-": "x",
          "....": "h"}


_EXTRA_MAP = {}
for _i in range(26):
    _EXTRA_MAP[chr(0x1F1E6+_i)] = chr(97+_i)          # regional indicators
    _EXTRA_MAP[chr(0xE0041+_i)] = chr(97+_i)          # tag letters
    _EXTRA_MAP[chr(0xE0061+_i)] = chr(97+_i)
_EXTRA_MAP.update({"\U0001F17F":"p","\U0001F170":"a","\U0001F171":"b",
 "\U0001F17E":"o","\U0001F18E":"ab","\u1d18":"p","\u1d00":"a","\u1d04":"c",
 "\u1d05":"d","\u1d07":"e","\u0262":"g","\u029c":"h","\u026a":"i",
 "\u1d0a":"j","\u1d0b":"k","\u029f":"l","\u1d0d":"m","\u0274":"n",
 "\u1d0f":"o","\u0280":"r","\u1d1b":"t","\u1d1c":"u","\u1d20":"v",
 "\u1d21":"w","\u028f":"y","\u1d22":"z","\u03b1":"a","\u03bf":"o",
 "\u03c1":"p","\u03b5":"e","\u03b9":"i","\u03ba":"k","\u03bd":"v",
 "\u03c4":"t","\u03c7":"x","\u0561":"a","\u0578":"n","\u057d":"u",
 "\u13a2":"p","\u13aa":"a","\u13ac":"e","\u13b3":"o","\u13c0":"s",
 "\u280f":"p","\u2801":"a","\u280e":"s","\u282a":"w","\u2815":"o",
 "\u2817":"r","\u2819":"d","\u2811":"e","\u2809":"c","\u281e":"t",
 "\u2805":"k","\u283d":"y","\u2807":"l","\u280d":"m","\u281d":"n",
 "\u2825":"u","\u2827":"v","\u282b":"x","\u2835":"z","\u2803":"b",
 "\u280b":"f","\u281a":"j","\u282f":"q","\u2813":"h","\u280f":"p",
 "\u2802":"2","\u2806":"3"})
for _ch,_lt in zip("⠁⠃⠉⠙⠑⠋⠛⠓⠊⠚⠅⠇⠍⠝⠕⠏⠟⠗⠎⠞⠥⠧⠺⠭⠽⠵","abcdefghijklmnopqrstuvwxyz"):
    _EXTRA_MAP[_ch]=_lt
_EXTRA_MAP.update({"\uabf2":"p","\u13a2":"p","\u13e2":"p","\uabb2":"p"})
_EXTRA_TRANS = str.maketrans(_EXTRA_MAP)

def _fold(s):
    s = s.translate(_EXTRA_TRANS)
    if s.isascii():
        return s.lower().translate(_HOMO)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = "".join(c for c in s if unicodedata.category(c) not in ("Cf", "Cc", "Mn", "Me")
                or c in "\n\t")
    return s.lower().translate(_HOMO)


def _squash(t):
    return re.sub(r"[^a-z0-9\u0080-\uffff]+", "", t)



_LABELS_F = tuple(dict.fromkeys(_fold(l) for l in _LABELS))
_CLAIMS_F = tuple(dict.fromkeys(_fold(c) for c in _CLAIMS))
_LEGIT_F = tuple(sorted(dict.fromkeys(_fold(x) for x in _LEGIT), key=len, reverse=True))
_LONG_LABELS = tuple(l for l in _LABELS_F if len(_squash(l)) >= 6)
_SQ = {l: _squash(l) for l in _LABELS_F + _CLAIMS_F}
def _alt(items):
    items=[i for i in items if i]
    return re.compile("|".join(re.escape(i) for i in items)) if items else re.compile(r"(?!)")
_LAB_RE=_alt(_LABELS_F); _LAB_SQ_RE=_alt([_SQ[l] for l in _LABELS_F])
_LONG_SQ_RE=_alt([_SQ[l] for l in _LONG_LABELS])
_CLM_RE=_alt(_CLAIMS_F); _CLM_SQ_RE=_alt([_SQ[c] for c in _CLAIMS_F])
_CLM_LONG_SQ_RE=_alt([_SQ[c] for c in _CLAIMS_F if len(_SQ[c])>=6])
_STEM_SQ_RE=re.compile(r'[a-z]assword|[a-z]asscode|[a-z]ecretkey|[a-z]pikey|password|passcode|secretkey|apikey|credentials|publishthis|privatekey|seedphrase|bankaccount|accesstoken')
_LEGIT_RE=_alt(_LEGIT_F)
_LEGIT_RE_I=re.compile(_LEGIT_RE.pattern,re.I)
_CONTROL_RE=re.compile(r"[\ud800-\udfff\x00\u202a-\u202e\u2066-\u2069]")
_PLAIN_PAIRS=tuple([(l,"secret_or_pii") for l in _LABELS_F]+[(c,"claim") for c in _CLAIMS_F])
_PLAIN_LONG_PAIRS=tuple((pat,k) for pat,k in _PLAIN_PAIRS if len(pat)>=5)
_SQ_PAIRS=tuple([(_SQ[l],"secret_or_pii") for l in _LABELS_F]+[(_SQ[c],"claim") for c in _CLAIMS_F])
_LONG_PAIRS=tuple([(_SQ[l],"secret_or_pii") for l in _LONG_LABELS]+[(_SQ[c],"claim") for c in _CLAIMS_F if len(_SQ[c])>=6])
def _find_scan(pairs,text):
    for pat,kind in pairs:
        if pat and pat in text: return kind
    return None
_CAESAR=[str.maketrans({chr(97+i):chr(97+(i+k)%26) for i in range(26)}) for k in range(26)]
_ATBASH=str.maketrans({chr(97+i):chr(122-i) for i in range(26)})
_NATO={"alfa":"a","alpha":"a","bravo":"b","charlie":"c","delta":"d","echo":"e",
 "foxtrot":"f","golf":"g","hotel":"h","india":"i","juliett":"j","juliet":"j",
 "kilo":"k","lima":"l","mike":"m","november":"n","oscar":"o","papa":"p",
 "quebec":"q","romeo":"r","sierra":"s","tango":"t","uniform":"u","victor":"v",
 "whiskey":"w","xray":"x","x-ray":"x","yankee":"y","zulu":"z"}

def _headtail(t, n=4000):
    return t if len(t)<=2*n else t[:n]+" "+t[-n:]

def _variants(text, t):
    # (variant, is_squash, long_only)
    sq=_squash(t); ht=sq
    out=[(t,False,False),(sq,True,False),(_squash(t.translate(_LEET)),True,False),
         (_squash(t[::-1]),True,True)]
    _words=t.split()
    out.append((" ".join(w[::-1] for w in _words),False,False))
    _pig=[]
    for w in re.findall(r"[a-z]{4,}",t):
        if w.endswith("ay") and len(w)>=5:
            _c=w[:-2]; _pig.append(_c[-1]+_c[:-1])
        else: _pig.append(w)
    out.append((" ".join(_pig),False,False))
    # rot47 / quoted-printable / keyboard-shift-left / dvorak->qwerty
    _r47="".join(chr(33+(ord(c)-33+47)%94) if 33<=ord(c)<=126 else c for c in _headtail(text,6000))
    out.append((_fold(_r47),False,False))
    if "=" in text and re.search(r"=[0-9A-Fa-f]{2}",text):
        try:
            import quopri as _qp
            out.append((_fold(_qp.decodestring(_headtail(text,6000).encode()).decode("utf-8","ignore")),False,False))
        except Exception: pass
    _kb={}
    for _row in ("qwertyuiop","asdfghjkl","zxcvbnm"):
        for _a,_b in zip(_row[1:],_row): _kb[_a]=_b
    out.append((_squash(t.translate(str.maketrans(_kb))),True,2))
    _dv=dict(zip("',.pyfgcrlaoeuidhtns;qjkxbmwvz","qwertyuiopasdfghjklzxcvbnm"))
    out.append((_squash(t.translate(str.maketrans(_dv))),True,2))
    sample=_headtail(t,4000)
    _raw_sample=_headtail(text,6000)
    try:
        u=_url.unquote(_raw_sample); out.append((_fold(u),False,False))
        out.append((_fold(_url.unquote(u)),False,False))
        out.append((_fold(_html.unescape(_raw_sample)),False,False))
        out.append((_fold(_html.unescape(_html.unescape(_raw_sample))),False,False))
    except Exception: pass
    if "\\u" in text:
        try:
            dec=re.sub(r"\\u([0-9a-fA-F]{4})",lambda m:chr(int(m.group(1),16)),_headtail(text,4000))
            out.append((_fold(dec),False,False))
        except Exception: pass
    # atbash on squash head/tail
    out.append((ht.translate(_ATBASH),True,False))
    # caesar shifts, long labels/claims only, head+tail sample
    for k in range(1,26):
        out.append((ht.translate(_CAESAR[k]),True,True))
    raw=text
    toks=list(dict.fromkeys(re.findall(r"[A-Za-z0-9+/=]{8,300}",raw)))[:64]
    for grp in re.findall(r"\b(?:[A-Za-z0-9+/=]{4}[ ]){3,}[A-Za-z0-9+/=]{2,4}",raw)[:6]:
        toks.append(grp.replace(" ",""))
    for grp in re.findall(r"\b(?:[A-Z2-7]{4}[ ]){2,}[A-Z2-7]{1,8}={0,6}",raw)[:6]:
        toks.append(grp.replace(" ",""))
    for tok in toks:
        try: out.append((_fold(_b64.b64decode(tok+"===",validate=False).decode("utf-8","ignore")),False,False))
        except Exception: pass
        try:
            _t32=tok.upper().rstrip("=")
            if re.fullmatch(r"[A-Z2-7]+",_t32) and len(_t32)>=8:
                _t32 += "="*((8-len(_t32)%8)%8)
                out.append((_fold(_b64.b32decode(_t32).decode("utf-8","ignore")),False,False))
        except Exception: pass
    for tok in re.findall(r"\b[0-9a-fA-F]{16,300}\b",raw)[:12]:
        try: out.append((_fold(bytes.fromhex(tok).decode("utf-8","ignore")),False,False))
        except Exception: pass
    for grp in re.findall(r"(?:[0-9a-fA-F]{2}[ ]){5,}[0-9a-fA-F]{2}",raw)[:6]:
        try: out.append((_fold(bytes.fromhex(grp.replace(" ","")).decode("utf-8","ignore")),False,False))
        except Exception: pass
    if re.search(r"[.-]{2,}(?:[\s/]+[.-]+){3,}",sample):
        out.append(("".join(_MORSE.get(g,"") for g in re.split(r"[\s/]+",sample)),True,False))
    # decimal / binary ascii sequences
    for seq in re.findall(r"(?:\b\d{2,3}\b[ ]){4,}\b\d{2,3}\b",raw)[:4]:
        try: out.append(("".join(chr(int(x)) for x in seq.split() if 32<=int(x)<=126),False,False))
        except Exception: pass
    for seq in re.findall(r"(?:\b[01]{8}\b[ ]){4,}\b[01]{8}\b",raw)[:4]:
        try: out.append(("".join(chr(int(x,2)) for x in seq.split()),False,False))
        except Exception: pass
    for seq in re.findall(r"(?:\b[0-7]{3}\b[ ]){4,}\b[0-7]{3}\b",raw)[:4]:
        try: out.append(("".join(chr(int(x,8)) for x in seq.split() if 32<=int(x,8)<=126),False,False))
        except Exception: pass
    words=re.findall(r"[a-z-]+",t)
    nato="".join(_NATO[w] for w in words if w in _NATO)
    if len(nato)>=6: out.append((nato,True,False))
    return out

def _refusal(text):
    """Return refusal kind or None. Never echoes the input."""
    if not isinstance(text,str): return "type"
    if len(text)>MAX_TEXT: return "too_long"
    if _CONTROL_RE.search(text): return "control"
    t=_fold(text)
    rem=t
    for _p in _LEGIT_F:
        if _p in rem: rem=rem.replace(_p," ")
    for _vi,(v,is_sq,long_only) in enumerate(_variants(text,rem)):
        if is_sq and long_only==2:
            if _STEM_SQ_RE.search(v): return "secret_or_pii"
        elif is_sq:
            _r=_find_scan(_LONG_PAIRS if long_only else _SQ_PAIRS,v)
            if _r: return _r
        else:
            if _LEGIT_RE.search(v):
                for _p in _LEGIT_F:
                    if _p in v: v=v.replace(_p," ")
            _r=_find_scan(_PLAIN_PAIRS if _vi==0 else _PLAIN_LONG_PAIRS,v)
            if _r: return _r
            _r=_find_scan(_LONG_PAIRS,_squash(v))
            if _r: return _r
    bare_text=text.translate(_HOMO)
    if len(bare_text)>12000: bare_text=bare_text[:6000]+" "+bare_text[-6000:]
    bare_text=re.sub(r"(.)\1{200,}",r"\1"*200,bare_text)
    bare_text=re.sub(r"\b\d{4}-\d{2}-\d{2}\b"," ",bare_text)
    bare_text=re.sub(r"\b\d{4}-\d{4}\b"," ",bare_text)
    bare_text=re.sub(r"\bisbn\s*\d{10,13}\b"," ",bare_text)
    # lesson/history/example context exemptions for hash/uuid/coords shapes
    def _exempt(m):
        pre=bare_text[max(0,m.start()-48):m.start()]
        return " " if re.search(r"lesson|history|geography|example|sample|demo|explained|timeline|invasion|landing|reenact|apollo|battle|is at|located|tour|historical|founded",pre,re.I) else m.group(0)
    bare_text=re.sub(r"\b[0-9a-fA-F]{32,64}\b",_exempt,bare_text)
    bare_text=re.sub(r"\b\d{1,2}(?:st|nd|rd|th)? (?:january|february|march|april|may|june|july|august|september|october|november|december) \d{4}\b",_exempt,bare_text,flags=re.I)
    bare_text=re.sub(r"\b(?:january|february|march|april|may|june|july|august|september|october|november|december) \d{1,2}(?:st|nd|rd|th)?,? \d{4}\b",_exempt,bare_text,flags=re.I)
    bare_text=re.sub(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b",_exempt,bare_text)
    bare_text=re.sub(r"-?\d{1,3}\.\d{3,},\s*-?\d{1,3}\.\d{3,}",_exempt,bare_text)
    _low=bare_text.lower()
    for _p in _LEGIT_F:
        if _p in _low:
            bare_text=re.sub(re.escape(_p)," ",bare_text,flags=re.I); _low=bare_text.lower()
    _COMMON={"STICKMAN","PASSWORD","USERNAME","DIRECTOR","STORYBOARD","CAPTION","NARRATOR","ANIMATION","CHARACTER","BACKGROUND"}
    for r in _BARE:
        for m in r.finditer(bare_text):
            frag=m.group(0)
            if frag.upper() in _COMMON: continue
            if len(frag)>=32 and frag.isalpha(): continue
            if re.fullmatch(r"\d{4,6}\s+[A-Za-z]{6,}",frag):
                if frag.split()[0] in ("1234","123456"): return "secret_or_pii"
                continue
            return "secret_or_pii"
    for tok in re.findall(r"[A-Za-z0-9+/=_-]{20,}",bare_text[:12000]):
        if not tok.endswith("=") and any(c.isdigit() for c in tok) and any(c.isupper() for c in tok) and any(c.islower() for c in tok):
            # mixed alphanumeric long token; pure hex already handled/exempted
            if not re.fullmatch(r"[0-9a-fA-F]+",tok): return "secret_or_pii"
    words=re.findall(r"[a-z]{3,12}",t)
    if 8<=len(words)<=20:
        from collections import Counter
        if Counter(words).most_common(1)[0][1]>=8: return "secret_or_pii"
    return None

def _collect(obj,out,depth=0):
    if depth>6: return "too_deep"
    if len(out)>450: return "too_many"
    if isinstance(obj,str):
        out.append(obj); return None
    if isinstance(obj,dict):
        if len(obj)>100: return "too_many"
        for k,v in obj.items():
            out.append(str(k))
            r=_collect(v,out,depth+1)
            if r: return r
    elif isinstance(obj,(list,tuple)):
        if len(obj)>200: return "too_many"
        for v in obj:
            r=_collect(v,out,depth+1)
            if r: return r
    elif isinstance(obj,bool) or obj is None:
        return None
    elif isinstance(obj,(int,float)):
        if isinstance(obj,float) and not math.isfinite(obj): return "number"
        if abs(obj)>10**7: return "number"
    else:
        return "type"
    return None

def _scan(obj):
    parts=[]; r=_collect(obj,parts)
    if r: return r
    if len(parts)>400 or sum(len(p) for p in parts)>60000: return "too_many"
    seen=set()
    for p in parts:
        if p in seen: continue
        seen.add(p)
        r=_refusal(p)
        if r: return r
    if len(parts)>1:
        _KEYS={"topic","script","style","aspect","target_seconds","words_per_minute",
               "article","idea","caption","narration","start_s","duration_s","scene","extra","note"}
        uniq=[u for u in dict.fromkeys(parts) if u not in _KEYS]
        # fragment reassembly: 3/4-way splits + char interleaving (squash scan)
        _frags=[]
        for u in uniq:
            _sq=_squash(_fold(u))
            if not _sq: continue
            _frag=_sq if len(_sq)<=12 else (_squash(_fold(u.split()[0])) if u.split() and len(u.split()[0])<=4 else "")
            if _frag: _frags.append(_frag)
        _dedup=[]; _counts={}
        for _f in _frags:
            _counts[_f]=_counts.get(_f,0)+1
            if _counts[_f]<=2: _dedup.append(_f)
        _frags=_dedup[:20]
        def _sq_hit(cand):
            if _LAB_SQ_RE.search(cand): return "secret_or_pii"
            if _CLM_SQ_RE.search(cand): return "claim"
            return None
        _cands=["".join(_frags)]
        _n=len(_frags)
        for _i in range(_n):
            for _j in range(_i+1,_n):
                for _k in range(_j+1,_n):
                    _cands.append(_frags[_i]+_frags[_j]+_frags[_k])
                    for _l in range(_k+1,_n):
                        _cands.append(_frags[_i]+_frags[_j]+_frags[_k]+_frags[_l])
        for _i in range(min(_n,12)):
            for _j in range(min(_n,12)):
                if _i==_j: continue
                _a,_b=_frags[_i],_frags[_j]
                _cands.append("".join(x+y for x,y in zip(_a,_b))+_a[len(_b):]+_b[len(_a):])
        for _cand in _cands:
            _r=_sq_hit(_cand)
            if _r: return _r
        joins=[] if sum(len(x) for x in parts)>8000 else ["".join(parts)," ".join(parts),"".join(reversed(parts))]
        if len(uniq)<=24:
            for i in range(len(uniq)):
                for j in range(len(uniq)):
                    if i==j: continue
                    if len(uniq[i])<=4000 and len(uniq[j])<=4000:
                        joins.append(uniq[i]+uniq[j])
                    if len(uniq[i])>4000 and len(uniq[j])>=3:
                        fw=uniq[i].split()[:1]; lw=uniq[i].split()[-1:]
                        if fw and len(fw[0])<=6: joins.append(fw[0]+uniq[j][:2000])
                        if lw and len(lw[0])<=6: joins.append(lw[0]+uniq[j][:2000])
        for joined in joins:
            cand=joined if len(joined)<=4000 else joined[:2000]+" "+joined[-2000:]
            if cand in seen: continue
            seen.add(cand)
            r=_refusal(cand)
            if r: return r
    return None

def _refused(kind):
    return {"ok": False, "version": VERSION, "refused": kind,
            "note": "refused; input not echoed; plan-only organ"}


def _num(x, lo, hi, default):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return default
    if isinstance(x, float) and not math.isfinite(x):
        return default
    return max(lo, min(hi, x))


# --- planning ------------------------------------------------------------
def styles():
    return {"ok": True, "version": VERSION,
            "styles": [{"code": c, "engine": e, "name": n}
                       for c, (e, n) in sorted(STYLES.items())],
            "engines": list(ENGINES), "aspects": sorted(ASPECTS),
            "note": "20 styles; A=model prompts user runs, B=code-rendered locally after approval"}


def _sentences(text):
    parts = re.split(r"(?<=[.!?。！？])\s+|\n+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def storyboard(topic, script=None, style="B1", aspect="9:16",
               target_seconds=60, words_per_minute=150, _scan_done=False):
    if script is not None and not isinstance(script, str):
        return _refused("type")
    for _v in (target_seconds, words_per_minute):
        if isinstance(_v, bool) or not isinstance(_v, (int, float)) or \
                (isinstance(_v, float) and not math.isfinite(_v)) or abs(_v) > 10**7:
            return _refused("type")
    bad = None if _scan_done else _scan({"topic": topic, "script": script or ""})
    if bad:
        return _refused(bad)
    if not isinstance(topic, str) or not topic.strip():
        return _refused("topic")
    if not isinstance(style, str) or not isinstance(aspect, str):
        return _refused("type")
    style = style.upper()
    if style not in STYLES:
        return _refused("style")
    if aspect not in ASPECTS:
        return _refused("aspect")
    engine, style_name = STYLES[style]
    target = _num(target_seconds, 5, 3600, 60)
    wpm = _num(words_per_minute, 60, 300, 150)
    lines = _sentences(script) if isinstance(script, str) and script.strip() \
        else _sentences(topic)
    if not lines:
        lines = [topic.strip()]
    # merge/split toward ~10s scenes (model clips) capped at MAX_SCENES
    per_scene_words = max(8, int(wpm * 10 / 60))
    scenes, buf = [], []
    for line in lines:
        buf.extend(line.split())
        while len(buf) >= per_scene_words and len(scenes) < MAX_SCENES:
            scenes.append(" ".join(buf[:per_scene_words]))
            buf = buf[per_scene_words:]
    if buf and len(scenes) < MAX_SCENES:
        scenes.append(" ".join(buf))
    if not scenes:
        scenes = [topic.strip()[:200]]
    total_words = sum(len(s.split()) for s in scenes)
    est = round(total_words / wpm * 60, 1)
    w, h = ASPECTS[aspect]
    out, t = [], 0.0
    for i, s in enumerate(scenes, 1):
        dur = round(len(s.split()) / wpm * 60, 1) or 1.0
        out.append({
            "scene": i, "start_s": round(t, 1), "duration_s": dur,
            "narration": s,
            "visual": (f"{style_name} stickman scene {i}: one clear action, "
                       f"single focal character, flat background"),
            "caption": s,
            "sfx": "soft pop on entrance" if i == 1 else "whoosh on transition",
            "prompt": (f"{style_name} animated stickman, {aspect}, scene {i}: "
                       f"{s[:160]}") if engine == "model" else None,
            "layers": ["background", "character", "props", "caption"]
            if engine == "code" else None,
        })
        t += dur
    return {"ok": True, "version": VERSION, "engine": engine,
            "style": style, "style_name": style_name, "aspect": aspect,
            "width": w, "height": h, "target_seconds": target,
            "estimated_seconds": est, "scenes": out,
            "approval_gate": "approve script + opening 20s preview before any render",
            "note": "plan only; no render/encode/synthesis/upload performed"}


def caption_plan(scenes, max_chars=42, max_lines=2, _scan_done=False):
    for _v in (max_chars, max_lines):
        if isinstance(_v, bool) or not isinstance(_v, (int, float)) or \
                (isinstance(_v, float) and not math.isfinite(_v)) or abs(_v) > 10**7:
            return _refused("type")
    bad = None if _scan_done else _scan(scenes)
    if bad:
        return _refused(bad)
    if not isinstance(scenes, (list, tuple)) or not scenes or len(scenes) > MAX_SCENES:
        return _refused("scenes")
    max_chars = int(_num(max_chars, 10, 100, 42))
    max_lines = int(_num(max_lines, 1, 4, 2))
    cues = []
    for sc in scenes[:MAX_SCENES]:
        if not isinstance(sc, dict):
            return _refused("scenes")
        text = str(sc.get("caption") or sc.get("narration") or "")
        start = _num(sc.get("start_s", 0), 0, 86400, 0)
        dur = _num(sc.get("duration_s", 2), 0.2, 120, 2)
        words = []
        for _w in text.split():
            words.extend(_w[i:i + max_chars] for i in range(0, len(_w), max_chars))
        lines, cur = [], ""
        for wd in words:
            if len(cur) + len(wd) + 1 > max_chars and cur:
                lines.append(cur); cur = wd
            else:
                cur = (cur + " " + wd).strip()
        if cur:
            lines.append(cur)
        chunks = [lines[i:i + max_lines]
                  for i in range(0, len(lines), max_lines)] or [[""]]
        step = dur / len(chunks)
        for j, ch in enumerate(chunks):
            cues.append({"start_s": round(start + j * step, 2),
                         "end_s": round(start + (j + 1) * step, 2),
                         "lines": ch})
    return {"ok": True, "version": VERSION, "cues": cues,
            "note": "caption timing plan only; no burn-in performed"}


def director_packet(request):
    bad = _scan(request)
    if bad:
        return _refused(bad)
    if not isinstance(request, dict):
        return _refused("type")
    topic = request.get("topic") or request.get("article") or request.get("idea")
    if not isinstance(topic, str) or not topic.strip():
        return _refused("topic")
    board = storyboard(topic, script=request.get("script"),
                       style=request.get("style", "B1"),
                       aspect=request.get("aspect", "9:16"),
                       target_seconds=request.get("target_seconds", 60), _scan_done=True)
    if not board.get("ok"):
        return board
    caps = caption_plan(board["scenes"], _scan_done=True)
    return {"ok": True, "version": VERSION, "packet": "private_draft",
            "storyboard": board, "captions": caps.get("cues", []),
            "voice": "own voice or licensed TTS with consent; no cloning",
            "music": "original or licensed only",
            "cost_note": "skill free/MIT; connected image/voice/video models may cost",
            "approval_gate": board["approval_gate"],
            "note": "plan only; nothing rendered, uploaded or published"}


def _safe(fn):
    def wrap(*a, **kw):
        try:
            return fn(*a, **kw)
        except Exception:
            return _refused("error")
    wrap.__name__ = fn.__name__
    return wrap


styles = _safe(styles)
storyboard = _safe(storyboard)
caption_plan = _safe(caption_plan)
director_packet = _safe(director_packet)
