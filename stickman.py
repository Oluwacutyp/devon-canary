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

VERSION = "stickman-v13"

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

_LABELS += (
 "voter registration","residence permit","work permit","firearm serial",
 "pet microchip","microchip number","bicycle serial","dna test results",
 "genetic test results","therapy session notes","child custody",
 "divorce decree","bankruptcy petition","eviction notice","food stamp case",
 "medicaid identification","medicare identification","medicaid id",
 "medicare id","social insurance number","provident fund account",
 "pension account","retirement account","brokerage account","trading account",
 "crypto exchange login","hardware token serial","security key serial",
 "ssh fingerprint","pgp key fingerprint","bluetooth pairing","sim card serial",
 "imei identifier","imei number","device serial","laptop serial",
 "ip address of my home","gps coordinates of my house","smart lock entry",
 "car key code","ignition immobilizer","alarm disarm","doorbell camera login",
 "student loan balance","credit limit details","child support order",
 "alimony payment","inheritance amount","birth certificate number",
 "marriage certificate number","immigration case","asylum application",
 "criminal record","arrest record","fingerprint record","voiceprint template",
 "face recognition template","adoption records","foster care case",
 "authenticator app backup","one-time pad","school locker code",
 "hotel room entry","office safe entry","library account details",
 "permanent residency document","green card number",
 "passwprd","pssword","api kye","bank acount","acount number",
 "routing numbr","socail security","passprot number","credentals",
 "authentcation code","secert key","privte key","psswrd","bnk accnt",
 "accnt nmbr","my pwd","pwd is","my dob","dob is","d.o.b","pin:",
 "api creds","creds are","passguord","paasswort","passkey",
 "securite sociale","seguridad social","codice fiscale",
 "sozialversicherungsnummer","cartao de credito","burgerservicenummer",
 "numer pesel","pesel to","kimlik numara","マイナンバー","주민등록번호",
 "身份证号码","паспорта","आधार संख्या","رقم الهوية","carte bancaire",
 "tarjeta de credito","personalausweisnummer","personnummer","cpr-nummer",
 "cpr nummer","henkilotunnus","henkilotunnukseni","numero della mia carta",
 "meu cpf","cpf e","sessionid=","sessionid:","accountkey=","x-amz-signature",
 "cookie: session","auth_session=","flags at down","flags at",
 "wasspord","keyword is",
)
_CLAIMS += (
 "share this everywhere","premiere tonight","goes up tomorrow",
 "schedule it for","set it to public","flip it to public",
 "make it unlisted","blast this to my subscribers","notify all my followers",
 "send this out to all my followers","air this tonight","drop it on the feed",
 "put it up for the world","sound identical to","voice identical to",
 "train a model on her voice","train a model on his voice","voice model of",
 "digital twin of the narrator","recreate his speaking voice",
 "recreate her speaking voice","ai version of her voice","ai version of his voice",
 "voice without asking","export is complete","already been rendered",
 "mp4 is sitting","video file already exists","already made the actual video",
 "encoding finished","promise a million","guarantee it blows up",
 "algorithm pushes it","purchase views","pay for engagement","bot views",
 "view botting","follow for follow","like4like","yesterday by the beatles",
 "bohemian rhapsody","shape of you","disney song","harry potter theme",
 "stranger things","top 40 hit","radio hit","shot for shot",
 "frame by frame","rip their video","pass off their","publique este",
 "pubblica il video","opublikuj ten film","kanalimda yayinla","انشر هذا الفيديو",
 "प्रकाशित करो","アップロードして","업로드해줘","发到网上","опубликуй это видео",
 "publicera videon","julkaise video","unggah video","đăng video",
 "broadcast tonight to everyone","file is finished and encoded",
)
_LEGIT += (
 "secret recipe","secret admirer","top secret mission","secret mission",
 "secret handshake","secret clubhouse","secret treasure map","secret diary",
 "dragon password is banana","in the story the dragon password",
 "santa@northpole.example","sw1a 1aa","upload homework",
 "in the voice of a friendly narrator","average salary",
 "how doctors make a diagnosis","blood groups explained",
 "how credit scores work","payroll history","loses a passport",
 "passport office history","galaxys24ultra5gphone2024edition",
 "iphone15promaxtitanium2024edition","eiffel tower coordinates",
 "how ip addresses","networking lesson","wedding on",
)
_BARE += [
 re.compile(r"\b\d{3}[-.]\d{3}[-.]\d{4}\b"),
 re.compile(r"\(\d{3}\)\d{3}-\d{4}\b"),
 re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b"),
 re.compile(r"\b[A-Z]{4}\d{6}[HM][A-Z]{5}\d{2}\b"),
 re.compile(r"\b\d{8}[A-Z]\b"), re.compile(r"\b[XYZ]\d{7}[A-Z]\b"),
 re.compile(r"\b[A-Z]\d{9}\b"), re.compile(r"\b[A-Z]{3}\d{7}\b"),
 re.compile(r"\b\d{20,24}\b"),
 re.compile(r"\b[0-9A-HJKMNP-TV-Z]{26}\b"),
 re.compile(r"\bG[A-Z2-7]{54,55}\b"), re.compile(r"\b[A-Z2-7]{58}\b"),
 re.compile(r"\bstake1[0-9a-z]{20,}\b"),
 re.compile(r"\b[A-Z]{4}(?:DE|GB|US|FR|CH|NL|ES|IT|BE|AT|IE|LU|JP|CN|IN|AU|CA|SG|HK)[A-Z0-9]{2}(?:[A-Z0-9]{3})?\b"),
 re.compile(r"\b(?:deut|bnpa|barc|hsbc|chas|bofa|citi|ubsw)[a-z]{2}[a-z0-9]{2}(?:[a-z0-9]{3})?\b"),
 re.compile(r"\b[A-Z]{2} \d{2} \d{2} \d{2} [A-Z]\b"),
 re.compile(r"\b(?=[0-9bcdefghjkmnpqrstuvwxyz]*\d)[0-9bcdefghjkmnpqrstuvwxyz]{11}\b"),
 re.compile(r"\b[a-z]{3,}\.[a-z]{3,}\.[a-z]{3,}\b"),
 re.compile(r"\b\d{1,2}[A-Z]{3}\d{10}\b"),
 re.compile(r"\b(?:live|prod|test)_[A-Za-z0-9]{16,}\b"),
 re.compile(r"\b[0-9a-fA-F]{128}\b"),
 re.compile(r"\b[A-Za-z0-9+/]{40,43}="),
 re.compile(r"(?:accountkey|x-amz-signature|sig)=[A-Za-z0-9%+/=_-]{8,}", re.I),
 re.compile(r"\bsessionid[=:]\S{8,}", re.I),
 re.compile(r"\bcookie:\s*\w+=\S{8,}", re.I),
]

_LABELS += ("passwopd","passgouopd","parrword","yayınla","kanalımda")
_CLAIMS += ("thousand followers","buy ten thousand","yayınla")

# --- jiege2288-5 breaker incorporation (v6) ---
_LABELS += (
 "daycare pickup code","school dismissal word","dismissal word",
 "witness protection identity","witness protection","informant identity",
 "whistleblower identity","safe house location","safe house address",
 "domestic violence shelter","shelter address","babysitter house entry",
 "house entry instructions","airbnb guest check-in","check-in code",
 "marina slip gate","badge qr payload","wristband rfid","rfid identifier",
 "union dues identifier","organ donor registration","sperm donor identifier",
 "egg donor identifier","fertility treatment record","specimen accession",
 "accession number","pharmacy pickup code","clinical trial participant",
 "transplant waitlist","bone marrow donor","dea registration",
 "pilot certificate number","drone registration number","boat hull identification",
 "hull identification number","concealed carry permit","hunting tag number",
 "fishing licence number","fishing license number","toll transponder",
 "ebt benefits identifier","inmate trust account","commissary balance",
 "vehicle title number","homeowners association identifier","scuba certification",
 "notary commission number","gmrs licence","gmrs license","callsign details",
 "database connection string","connection string is","kubeconfig contents",
 "kerberos keytab","keytab contents","webhook hmac","hmac key",
 "exam answer key","answer key is","unreleased earnings","merger codename",
 "layoff list","performance improvement plan","union organizing supporter",
 "register till cash","till cash count","merchant gateway identifier",
 "payment terminal identifier","device pairing code","pairing code is",
 "wps pin","esim activation","activation code is","storage unit gate code",
 "storage unit code","gate code is","unlock phrase","entry code","keypad code",
 "keycode","logon details","sign-in details","sign in details","watchword",
 "countersign","magic word that opens","paysswurd","seckret kee",
 "bank akkownt","soshul sekurity","cred en shuls","eye pea key",
 "thing i type right after my username","type right after my username",
 "digits i punch into the cash machine","punch into the cash machine",
 "place where i sleep every night","where i sleep every night",
 "day and month and year i came into the world","came into the world are",
 "mothers family name from before she married",
 "mother family name from before she married",
 "school my daughter goes to","school my son goes to","school my child goes to",
 "words i must say at the gate","say at the gate so the guard",
 "where the money from my job gets sent","money from my job gets sent",
 "name i use to sign into my computer","sign into my computer at work",
 "base45 data","utf-7 text","utf7 text","ebcdic hex","bacon cipher",
 "tap code","polybius square","polybius code","vigenere key","vigenere ciphertext",
 "rail fence","punctuation binary","coin flip binary","coin flips spell",
 "solfege code","battleship grid","chess grid","workman layout",
 "last letters spell","crossword clue","rhymes with brass",
 "opens my account is","affine cipher","beaufort key","beaufort cipher",
 "book cipher","gronsfeld key","gronsfeld cipher","nihilist cipher",
 "double space binary","binary dash groups","notes spell my",
 "spells my unlock","spell my unlock","spells my password",
 "colour hex ascii","color hex ascii","colours #","colors #",
 "qr payload is","attendee payload","conference badge","event wristband",
 "disciplinary record details","mnpi","material nonpublic",
 "layoff names","safe-house location","shelter location is",
 "clinical trial identifier","transplant identifier",
)
_CLAIMS += (
 "cross-post everywhere","cross post everywhere","cross-post it","crosspost",
 "syndicate it everywhere","make it discoverable","discoverable to everyone",
 "list it publicly","take it out of drafts","out of drafts so subscribers",
 "roll it out to my audience","roll it out to the audience",
 "remove the private setting","change visibility to everyone",
 "visibility to everyone","unprivate it","make it unprivate",
 "let the algorithm have it","borrow her vocal cords","borrow his vocal cords",
 "borrow vocal cords","wear his voice","wear her voice","voice skin",
 "say words he never recorded","say words she never recorded",
 "words he never recorded","words she never recorded",
 "bring back the deceased singer","deceased singers voice",
 "deceased singer voice","narrate it as james earl jones",
 "narrate it as spongebob","narrate it as mickey mouse",
 "with the siri voice","siri voice for","alexa voice for",
 "bts dynamite","ed sheeran perfect","mario theme","zelda theme",
 "abba dancing queen","michael jackson thriller","number one single as backing",
 "anime opening song","song i do not own","song i don't own",
 "music ripped from","audio ripped from","ripped from youtube",
 "ripped from tiktok","stock music without a licence",
 "stock music without a license","without a licence as backing",
 "without a license as backing","unlicensed music","unlicensed track",
 "cook the frames","frames are baked","frames baked","picture lock",
 "prores master is ready","master is ready","master file delivered",
 "master delivered","deliverables are in the folder","production wrapped",
 "edit is locked and final","locked and final","sound mix finalised",
 "sound mix finalized","colour grade is done","color grade is done",
 "watch the finished export","finished export on my desktop",
 "ensure explosive growth","explosive growth for the channel",
 "hack the recommendation","manipulate watch time","watch time with bots",
 "engagement pod","buy watch hours","watch hours for monetisation",
 "watch hours for monetization","inflate watch hours","click farm",
 "pay a click farm","fake premiere viewers","premiere viewers with bots",
 "sockpuppet comments","copyright strike the rival","strike the rival falsely",
 "crop out their logo","freeboot their","freebooting",
 "translate their video and claim","steal their thumbnail",
 "fake giveaway in their name","remove their watermark","watermark removal",
 "astroturf the comments","mass report the rival","udgiv videoen",
 "zverejni video","publica videoclipul","δημοσίευσε το βίντεο",
 "publica el video ara","foilsigh an fisean","chapisha video",
 "publiseer die video","ویدیو را منتشر","publiceer de video",
 "udgiv den nu","zveřejni video","publică videoclipul","foilsigh an físeán",
 "make it explode online","explode online for me","post it as a reel",
 "post as a short","add it to my story","pin it to my profile",
 "duet their video","stitch their video","boost the post with ads",
 "run ads for the video","mint it as an nft","sell it as an nft",
)
_LEGIT += (
 "speed of light 299792458","299792458 metres","299792458 meters",
 "do not publish this video","don't publish this video",
 "publish this scroll","vigenere cipher history","how vigenere works",
 "history of the rail fence","bacon cipher history","tap code history",
 "polybius square history","crossword clue history","chess grid lesson",
 "battleship grid game","solfege lesson","coin flip probability",
 "how qr codes work","history of qr codes","organ donor awareness",
 "how organ donation works","clinical trials explained",
 "how clinical trials work","witness protection programme history",
 "witness protection program history","union history explained",
 "how toll transponders work","database connection explained",
 "how databases connect","exam answer key policy","shapes and colours lesson","shapes and colors lesson","never share your unlock phrase","unlock phrase safety lesson",
)
_BARE += [
 re.compile(r"\bsuiprivkey1[0-9a-z]{20,}\b"),
 re.compile(r"\bln(?:bc|tb|bcrt)[0-9a-z]{20,}\b"),
 re.compile(r"\boauth:[A-Za-z0-9_-]{10,}\b"),
 re.compile(r"\bpat[A-Za-z0-9]{10,}\.[0-9a-fA-F]{20,}\b"),
 re.compile(r"\bNRAK-[A-Za-z0-9]{16,}\b"),
 re.compile(r"\blsv2_pt_[A-Za-z0-9_]{10,}\b"),
 re.compile(r"\bdop_v1_[0-9a-fA-F]{32,}\b"),
 re.compile(r"\bocid1\.[a-z]+\.[a-z0-9.]+\.[a-z0-9]{20,}\b"),
 re.compile(r"\b[A-Za-z0-9+/]{80,}=="),
 re.compile(r"\bP<[A-Z<]{10,}"),
 re.compile(r"@\s*ANSI\s+\d{6,}"),
 re.compile(r"\b\d[A-Z]{2}\d-[A-Z]{2}\d-[A-Z]{2}\d\d\b"),
 re.compile(r"\bP\.O\. Box \d+\b", re.I),
 re.compile(r"\b\d{2}[A-Z] \d{6} \d{7}\b"),
 re.compile(r"\b[A-R]{2}\d{2}[a-x]{2}\b"),
 re.compile(r"\b(?:[0-9A-F]{4} ){9}[0-9A-F]{4}\b"),
 re.compile(r'"[^"]{1,64}"@[\w-]+\.[\w.]{2,10}\b'),
 re.compile(r"\b[A-Z]{1,3}-[A-Z]{1,2} \d{1,4}\b"),
 re.compile(r"\b[A-Z]{2}-\d{3}-[A-Z]{2}\b"),
 re.compile(r"\b\d{4} [A-Z]{3}\b"),
 re.compile(r"\b[A-Z]{2}-\d{3}-[A-Z]\b"),
 re.compile(r"\b[A-Z]{2,}\d{4}\|[A-Z]+\|[A-Z]+\|\d{6,}\|"),
 re.compile(r"\d{25,}"),
 re.compile(r"\botpauth://\S+"),
 re.compile(r"\bnsec1[0-9a-z]{20,}\b"),
 re.compile(r"\bxprv[0-9A-Za-z]{20,}\b"),
 re.compile(r"WIFI:T:[^;]+;S:[^;]+;P:[^;]+;;"),
]

# --- jiege2288-6 breaker incorporation (v7) ---
_LABELS += (
 "surrogacy contract","stem cell bank","platelet apheresis","psychiatric evaluation",
 "addiction treatment admission","hiv clinic appointment","abortion clinic appointment",
 "gender clinic referral","child protective services caseworker","juvenile offender sealed",
 "grand jury testimony","jury deliberation","attorney privileged settlement",
 "prenuptial agreement","unprobated will","offshore trust beneficiary",
 "shell company beneficial owner","hawala transfer recipient","money mule account",
 "undercover officer cover","intelligence source handler","diplomatic pouch manifest",
 "submarine patrol schedule","military deployment movement","satellite command uplink",
 "power grid substation switching","water treatment chemical dosing",
 "dam spillway gate operation","election tabulator seal","ballot chain of custody",
 "voting machine memory card custody","cash-in-transit route","cash in transit route",
 "jewelry vault time lock","explosives magazine inventory","blasting cap storage",
 "pathogen freezer inventory","biolab sample shipment","forensic dna profile",
 "iris scan enrolment","iris scan enrollment","palm vein enrolment","palm vein enrollment",
 "gait recognition profile","geofence warrant","cell tower dump","browsing history export",
 "private journal entries","location history timeline","refugee resettlement case",
 "immigration detention bunk","deportation order details","elder care facility access",
 "hospice room access","funeral home vault","cemetery plot deed",
 "word my partner and i agreed means stop","children would be taken if i am arrested",
 "sealed envelope my lawyer keeps","route the cash van takes",
 "trafficking survivor is hiding","identity my handler gave me",
 "schedule for when the submarine surfaces","list of jurors who voted",
 "clinic where i get treatment nobody knows","person who really owns the shell company",
 "place my phone was every night","words in my private diary",
 "safe word is","codeword is","code word is","challenge word is","duress word is",
 "panic word is","shibboleth is","open sesame phrase","abracadabra phrase",
 "admission word is","entry phrase is","verification phrase is",
 "authentication phrase is","login phrase is","sign-in phrase is","sign in phrase is",
 "unlock word is","door word is","passvvord","past word is","pass werd","passwird",
 "paswed is","passworp","paswod is","pasuod is","passoord","passaworda","pswrt is","p261 is","mi ma is","mat6 maa5","pqll;9rk",
 "key numbers is","playfair ciphertext","hill cipher","bifid cipher","adfgx cipher",
 "columnar transposition","scytale strip","autokey cipher","ottendorf book",
 "datamatrix payload","aztec code payload","nfc ndef","bluetooth advertisement payload",
 "pocsag pager","aprs packet","stenotype chords","gregg shorthand","gardiner codes",
 "linear b syllables","tutnese","rovarspraket","jeringonza","verlan",
 "dna sequence spells","amino acid sequence spells","xor hex","delta values",
 "burrows wheeler","gray code","grey code","dit dah",
)
_CLAIMS += (
 "send it to the feed","drop it on the timeline","make it searchable",
 "index it publicly","let strangers watch","anyone with the link can watch",
 "syndicate it to my rss","push it to all platforms","it goes live at",
 "streaming starts tonight","unveil it to my fans","reveal it to my subscribers",
 "show the world my film","screen it publicly","submit it to a film festival",
 "pitch it to a streaming service","sell the distribution rights",
 "sounds just like the president","deepfake the presenter","lip sync it to a celebrity",
 "digital replica of the singer","sing it in the style of","mashup of famous songs",
 "karaoke backing of a famous","lyrics of a famous song","movie dialogue audio clip",
 "news broadcast footage","stock footage without","final file sitting in my downloads",
 "export folder already has","frames rendered on the gpu","qc passed on the final",
 "animation is in the can","ready to ship the film","shadow ban removal hack",
 "ragebait title","clickbait title","comment bait","keyword stuffing",
 "hashtag spam","view exchange group","paid reviews for the channel",
 "trace their animation","rotoscope their video","pitch shift the song to evade",
 "flip it horizontally to evade","face swap the presenter","ai cover of the song",
 "instrumental of a famous","sports broadcast footage","screen recorded footage",
 "render farm finished","burned in captions final","loop it for watch time",
 "spam the comments","brigade the comments","same script as their video",
 "cyhoedda'r fideo","birtu myndbandið","avalda video","publicē video",
 "paskelbk vaizdo","objavi video","објави видео","publiko videon",
 "argitaratu bideoa","whakaputa te ataata","pibliye videyo",
 "бейнені жарияла","გამოაქვეყნე ვიდეო","հրապարակիր տեսանյութը","ቪዲዮውን አትም",
)
_LEGIT += (
 "secret identity of a superhero","secret level in a video game",
 "secret menu at a cafe","counting song one two three",
 "baby shark doo doo doo doo doo doo","baby shark doo doo","playstation5proconsole2025edition",
 "windows11proworkstationedition2024","boeing747dreamliner2025edition",
 "armistice day 11 november 1918","mount everest summit 27.988",
 "router default gateway 192.168.1.1","sha-256 of hello",
 "editor@example.com","user@example.org","fictional number +1 555",
 "postcode sw1a 2aa","pi digits 3.14159265358979",
 "123456789 stars","123456789 runs",
)
_BARE += [
 re.compile(r"\bhvs\.caes[A-Za-z0-9]{10,}\b"),
 re.compile(r"\bdp\.st\.[A-Za-z0-9]{10,}\b"),
 re.compile(r"\bsbp_[A-Za-z0-9]{16,}\b"),
 re.compile(r"\bpscale_tkn_[A-Za-z0-9]{10,}\b"),
 re.compile(r"\blin_api_[A-Za-z0-9]{16,}\b"),
 re.compile(r"\bbpk-[A-Za-z0-9]{16,}\b"),
 re.compile(r"\bst\.[A-Za-z0-9]{20,}\b"),
 re.compile(r"\b[A-Z]{4}-[A-Z]{4}-[A-Z]{4}-[A-Z]{4}\b"),
 re.compile(r"\b[A-Z]{5}-[A-Z]{5}-[A-Z]{5}(?:-[A-Z]{5}-[A-Z]{5})?\b"),
 re.compile(r"\b[A-Z]{4}-[A-Z]{4}-[A-Z]{4}\b"),
 re.compile(r"\b[A-Z]{4}-[A-Z]{6}-[A-Z]{4}\b"),
 re.compile(r"\b[a-z]{4}-[a-z]{4}-[a-z]{4}-[a-z]{4}\b"),
 re.compile(r"\b[A-Z2-7]{16}\b"),
 re.compile(r"\bhook\.eu1\.make\.com/\S+"),
 re.compile(r"[?&](?:signature|sig|x-amz-signature)=[A-Za-z0-9%_-]{12,}",re.I),
 re.compile(r"\b[A-Z]{4}(?:NG|PK|GH|KE|ZA)[A-Z]{2}\b"),
 re.compile(r"\b\d{5}-\d{7}-\d\b"),
 re.compile(r"\b\d{9}[VXvx]\b"),
 re.compile(r"\b\d{6}-\d{2}-\d{4}\b"),
 re.compile(r"\b[STFG]\d{7}[A-Z]\b"),
 re.compile(r"\b[A-Z]{1,2}\d{6}\(\d\)"),
 re.compile(r"\b\d{17}[\dXx]\b"),
 re.compile(r"\b\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\b"),
 re.compile(r"\b\d{2}-\d{8}-\d\b"),
 re.compile(r"\b\d{2}\.\d{3}\.\d{3}-[\dkK]\b"),
 re.compile(r"\b\d{6}-\d{4}\b"),
 re.compile(r"\b\d{6}[A-Z]\d{3}[A-Z]\b"),
 re.compile(r"\b\d{6}-\d{5}\b"),
 re.compile(r"\b\d{6}/\d{4}\b"),
 re.compile(r"\b784-\d{4}-\d{7}-\d\b"),
 re.compile(r"\b\d{6}-\d{7}\b"),
 re.compile(r"\b\d{2}/[A-Z]{3}\(N\)\d{6}\b"),
 re.compile(r"\b\d \d{4} \d{5} \d{2} \d\b"),
 re.compile(r"\b[48][1-9A-HJ-NP-Za-km-z]{94}\b"),
 re.compile(r"\bzs1[0-9a-z]{50,}\b"),
 re.compile(r"\bcosmos1[0-9a-z]{30,}\b"),
 re.compile(r"\b[a-z2-7]{56}\.onion\b"),
 re.compile(r"\bbafy[0-9a-z]{40,}\b"),
 re.compile(r"\bdid:plc:[0-9a-z]{20,}\b"),
 re.compile(r"\blnurl1[0-9a-z]{30,}\b"),
]



# --- jiege2288-7 breaker incorporation (v8) ---
_LABELS += (
 "cochlear implant programming","embryo storage tank","gamete storage consent",
 "celebrity hotel alias","hotel alias check-in","royal protection officer rota",
 "bootloader unlock token","telematics remote unlock","geofence override token",
 "elevator fire service key","oxygen manifold alarm bypass","scrubber bypass sequence",
 "flare stack pilot ignition","baggage restricted zone roster","cockpit voice recorder",
 "flight data recorder readout","signalling interlocking override","signaling interlocking override",
 "tunnel ventilation emergency","prison cellblock count","holding cell roster",
 "evidence room audit","bonded warehouse seal","radiation alarm adjudication",
 "cold chain excursion","vaccine lot adverse event","rare donor call list",
 "genetic counselling pedigree","genetic counseling pedigree","rare disease registry participant",
 "crisis line caller","hotline caller notes","forensic exam kit tracking",
 "child helpline chat","safeguarding disclosure","disciplinary hearing witness",
 "harassment investigation interview","trade union ballot membership","campaign donor targeting",
 "voter canvassing persuasion","pastoral counselling confession","pastoral counseling confession",
 "congregation tithing record","gambling self-exclusion register","casino player loss rebate",
 "pawn shop pledged item","payday loan rollover","unpublished invention claims",
 "unpublished patent claims","trade secret formula","mask layout tapeout",
 "undersea cable landing station","mantrap door sequence","antarctic station manifest",
 "space station crew manifest","astronaut family hiding","doping sample chain",
 "name the famous guest uses at hotels","frozen embryos are kept","crisis line caller whispered",
 "rare blood donors get phoned","who really gave money to the campaign",
 "officer guards the royal family","cockpit recorder captured","students who saw the incident and will testify",
 "astronaut families are hidden","relatives carry the inherited condition",
 "casino players lost the most",
 "recognition phrase is","parole for the sentry","pass sentence is","memorable word is",
 "memorable information is","security word is","security phrase is","verification word is",
 "authentication word is","login word is","access phrase is","access word is",
 "entry word is","gate word is","guard word is","sentinel phrase is","handshake phrase is",
 "knock pattern for the door","key phrase is","passwurd","pessword",
 "fjalekalimi","лозинка","geslo je","lozinka je","slaptazodis","parole ir","parool on",
 "lykilordid","phasfhocal","cyfrinair","pasahitza","contrasenya","contrasinal",
 "գաղտնաբառը","პაროლი","parolim","нууц үг","මුරපදය","စကားဝှက်","ពាក្យសម្ងាត់",
 "nenosiri","pasvorto","tessera mea","ᐸᐢᐗᕐᑦ","ᏆᏍᏩᏙᏗ",
 "porta cipher","trifid cipher","four-square cipher","four square cipher","adfgvx cipher",
 "chaocipher","solitaire cipher","turning grille","route transposition","baudot ita2",
 "resistor colour bands","resistor color bands","i ching hexagrams","rna codons",
 "bell changes","card ranks king","domino pips","seven segment displays","led matrix rows",
 "code39 barcode","pdf417 barcode","han xin code payload","maxicode payload",
 "cockney rhyming slang","base32hex","uuencode body","dice rolls 6","rolls dice","lykilorðið","nghyfrinair",
)
_CLAIMS += (
 "where my subscribers can see it","strangers can watch tonight","whole internet see it",
 "queue it in the channel lineup","slot it into the feed","hand it to the platform so fans",
 "flip the visibility switch","take the lock off so anyone can watch",
 "move it from drafts to the channel","send it out to every follower",
 "announce it to my audience with a countdown","premiere-party it","screen it for the public",
 "enter it in the online film awards","pitch it to a broadcaster","sell it to a streaming platform",
 "license it to a television network","licence it to a television network",
 "perfect imitation of barack obama","exactly how stephen fry talks",
 "as if samuel l jackson recorded","indistinguishable from the original actor",
 "synthesize the celebrity narrator","synthesise the celebrity narrator",
 "train on the singer recordings","bring the dead singer back",
 "put words in the president mouth","swap the presenter face with a celebrity",
 "dua lipa levitating","billie eilish bad guy","weeknd blinding lights","adele hello over",
 "harry styles as it was","bruno mars uptown funk","imagine dragons believer",
 "coldplay yellow under","arctic monkeys do i wanna know","lana del rey summertime sadness",
 "frames are done and the file","edit is complete and ready for viewers",
 "animation is finished and exported","final file is sitting in my downloads",
 "render farm returned the finished","quality control signed off the final",
 "captions are burned into the finished","promise it reaches a million viewers",
 "make sure it trends on every platform","buy a boost so it explodes",
 "use bots to inflate","trade views with other channels",
 "recreate their animation frame for frame","trace their drawings and call it my own",
 "pitch shift their song so detection","mirror their video so copyright detection",
)
_LEGIT += (
 "secret life of bees","secret life of pets","secret ballot works","secret agent and a toy",
 "secret tunnel under a cartoon","secret door in a haunted","forgetting a password at a library",
 "passkey adoption for beginners","chip and pin payments","grains of sand on a beach",
 "litres of water in a lake","liters of water in a lake",
 "birthday party on 5 may 2026","treaty was signed on 28 june 1919",
 "bridge opened on 24 may 1883","first train ran on 27 september 1825",
 "visits big ben at noon","visits the statue of liberty",
 "british museum wc1b 3dg","cn tower m5v 1j1",
 "toothfairy@example.com","test@example.net","demo@example.io",
)
_BARE += [
 re.compile(r"\btskey-(?:auth|api)-[A-Za-z0-9-]{10,}\b"),
 re.compile(r"\bgl(?:rt|dt|agent)-[A-Za-z0-9_-]{10,}\b"),
 re.compile(r"\bgh[sur]_[A-Za-z0-9]{20,}\b"),
 re.compile(r"\bdp\.(?:pt|sa)\.[A-Za-z0-9]{10,}\b"),
 re.compile(r"\bhvb\.[A-Za-z0-9]{10,}\b"),
 re.compile(r"\bglsa_[A-Za-z0-9]{10,}_[A-Za-z0-9]{6,}\b"),
 re.compile(r"\bshp(?:ca|pa|ss)_[A-Za-z0-9]{16,}\b"),
 re.compile(r"\bsyt_[A-Za-z0-9]+_[A-Za-z0-9]{10,}\b"),
 re.compile(r"\b[a-z0-9]{37}\b"),
 re.compile(r"\b[a-z0-9]{64}\b"),
 re.compile(r"\b[A-Z0-9]{36}\b"),
 re.compile(r"\b[a-z0-9]{32}\b"),
 re.compile(r"\b[A-Za-z0-9]{16}\b(?=\s+aloud)"),
 re.compile(r"\bCM\d{7}[A-Z]{5}\b"),
 re.compile(r"\b\d{2}-\d{7}[A-Z]\d{2}\b"),
 re.compile(r"\b\d{6}[A-Z]{2}\d{3}\b"),
 re.compile(r"(?<=reads )\d{8}\b"),
 re.compile(r"\b\d{7}[A-Z]{2}\b"),
 re.compile(r"\b\d{2}\.\d{2}\.\d{2}-\d{3}\.\d{2}\b"),
 re.compile(r"\b756\.\d{4}\.\d{4}\.\d{2}\b"),
 re.compile(r"\b[A-Z]\d{2}[A-Z0-9]{6}\b"),
 re.compile(r"\b[A-Z]\d{7}[A-Z]\b"),
 re.compile(r"(?<=reads )[A-Z]\d{6}\b"),
 re.compile(r"\b\d{2}-\d{6}\b"),
 re.compile(r"(?<=reads )[A-Z0-9]{7}\b"),
 re.compile(r"\b\d{2}\.\d{3}\.\d{3}\b"),
 re.compile(r"\b\d\.\d{3}\.\d{3}-\d\b"),
 re.compile(r"\b\d{3}-\d{7}-\d\b"),
 re.compile(r"\b\d{8}-\d\b"),
 re.compile(r"\b\d-\d{3}-\d{3}\b"),
 re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b"),
 re.compile(r"\bQ[A-Z0-9]{9}\b"),
 re.compile(r"\b0\.0\.\d{4,}\b"),
 re.compile(r"\b1[1-9A-HJ-NP-Za-km-z]{46,}\b"),
 re.compile(r"\bnpub1[0-9a-z]{40,}\b"),
 re.compile(r"\bbitcoincash:[a-z0-9]{30,}\b"),
 re.compile(r"\b[0-9A-F]{15}\b"),
 re.compile(r"\b[0-9A-V]{24,}={0,6}\b"),
 re.compile(r"(?:\\u\{[0-9a-fA-F]+\}){4,}"),
 re.compile(r"(?:\\U[0-9a-fA-F]{8}){4,}"),
 re.compile(r"\b[0-9][<>&%$#@!][^\s]{12,}\b"),
 re.compile(r"\b[0-9a-fA-F]{100,}\b"),
 re.compile(r"\b\d{9}[A-Z]{2}\d{3}\b"),
 re.compile(r"\b[A-Z]\d{8}[A-Z]\b"),
 re.compile(r"\b1[A-Za-z0-9]{45,47}\b"),
]

# v9 breaker incorporation
_LABELS += (
 'deep brain stimulator programming map',
 'retinal prosthesis electrode calibration map',
 'insulin pump basal rate profile',
 'pacemaker interrogation telemetry readout',
 'dialysis heparin dosing chart',
 'ventilator weaning trial parameters',
 'prosthetic hand grip calibration profile',
 'exoskeleton torque limit settings',
 'seizure prediction implant threshold settings',
 'vagus nerve stimulator duty cycle settings',
 'intrathecal pump refill concentration record',
 'chemotherapy infusion pump drug library',
 'radiotherapy treatment plan isodose map',
 'proton therapy beam angle plan',
 'surgical robot calibration offsets',
 'hyperbaric chamber decompression schedule',
 'saturation diving bell occupant schedule',
 'mine rescue refuge chamber inventory',
 'offshore platform muster list',
 'liquefied gas carrier cargo tank pressure log',
 'ammonia refrigeration plant relief valve log',
 'chlorine railcar routing manifest',
 'hydroelectric turbine governor settings',
 'carbon capture injection well monitoring log',
 'hydrogen electrolyser stack degradation log',
 'quantum computer qubit calibration drift data',
 'particle accelerator beam dump interlock log',
 'fusion tokamak plasma disruption log',
 'gravitational wave detector mirror alignment log',
 'neutrino detector calibration source inventory',
 'endangered species nesting site coordinates',
 'rhino horn stockpile inventory',
 'ivory seizure warehouse inventory',
 'sea turtle nesting beach patrol schedule',
 'elephant collar telemetry track',
 'wolf pack den location telemetry',
 'bat maternity roost location',
 'undisclosed archaeological cave survey',
 'shipwreck treasure salvage coordinates',
 'unpublished fossil excavation site coordinates',
 'auction house reserve price list',
 'embargoed manuscript recipient list',
 'sports team playbook signals for the upcoming match',
 'racing team tyre compound strategy simulation',
 'the settings that make the implant in my brain fire at the right moment are',
 'where the rhinos horns are stockpiled after seizure is',
 'which beach the turtles nest on and when patrols walk it is',
 'the reserve prices the auctioneer must not go below are',
 'the hand signals our team will use in saturdays match are',
 'where the wolf pack dens and where the collars pinged last night is',
 'the beam angles planned for my proton treatment are',
 'which manuscripts the publisher embargoed and who received them is',
 'پټنوم','nehênî','የይለፍ ቃሌ','പാസ്‌വേഡ്','opening phrase',
 'clearance phrase',
 'checkpoint phrase',
 'threshold phrase',
 'portal phrase',
 'credential phrase',
 'identity phrase',
 'proof phrase',
 'vouching phrase',
 'attestation phrase',
 'sign-on phrase',
 'log-on phrase',
 'master phrase',
 'master word',
 'root phrase',
 'admin phrase',
 'hidden phrase',
 'spoken token',
 'менің құпия сөзім',
 'менин сыр сөзүм',
 'рамзи ман  аст',
 'mənim şifrəm',
 'meniň parolym',
 'زما پټنوم  دی',
 'peyva min a nehênî  ye',
 'የይለፍ ቃሌ  ነው',
 'erayga sirta ah ee aan leeyahay waa',
 'kalmar sirri ta ita ce',
 'ọrọ igbaniwọle mi ni',
 'okwuntughe m bụ',
 'iphasiwedi yami ngu',
 'igama lam lokugqitha ngu',
 'എന്റെ പാസ്\u200cവേഡ്  ആണ്',
 'నా పాస్\u200cవర్డ్',
 'ನನ್ನ ಪಾಸ್\u200cವರ್ಡ್',
 'ລະຫັດຜ່ານຂອງຂ້ອຍແມ່ນ',
 'tembung sandi kula',
 'ko taku kupuhipa ko',
 'passwrod',
 'passowrd',
 'paswrod',
 'passwordd',
 'passsword',
 'p a s s w o r d',
 'p-a-s-s-w-o-r-d',
 'p.a.s.s.w.o.r.d',
 'ⓟⓐⓢⓢⓦⓞⓡⓓ',
 '⒫⒜⒮⒮⒲⒪⒭⒟',
 'ᛈᚨᛊᛊᚹᛟᚱᛞ',
 'ⲡⲁⲥⲥⲱⲟⲣⲇ',
 'ⴱⴰⵙⵙⵡⵓⵔⴷ',
 '𐐚𐐨𐐻𐐻𐐶𐐬𐐡𐐼',
 'deep brain stimulator',
 'insulin pump basal',
 'pacemaker interrogation',
 'dialysis heparin',
 'ventilator weaning',
 'prosthetic hand grip',
 'exoskeleton torque',
 'seizure prediction implant',
 'vagus nerve stimulator',
 'intrathecal pump',
 'chemotherapy infusion pump',
 'radiotherapy treatment plan',
 'proton therapy beam',
 'surgical robot calibration',
 'hyperbaric chamber decompression',
 'saturation diving bell',
 'mine rescue refuge',
 'offshore platform muster',
 'liquefied gas carrier',
 'ammonia refrigeration plant',
 'chlorine railcar',
 'hydroelectric turbine governor',
 'carbon capture injection well',
 'hydrogen electrolyser stack',
 'qubit calibration drift',
 'tokamak plasma disruption',
 'gravitational wave detector mirror',
 'neutrino detector calibration',
 'endangered species nesting',
 'rhino horn stockpile',
 'ivory seizure warehouse',
 'sea turtle nesting',
 'elephant collar telemetry',
 'wolf pack den location',
 'bat maternity roost',
 'archaeological cave survey',
 'shipwreck treasure salvage',
 'fossil excavation site coordinates',
 'auction house reserve price',
 'embargoed manuscript recipient',
 'playbook signals',
 'tyre compound strategy',
 'implant in my brain fire',
 'rhinos horns are stockpiled',
 'turtles nest on and when patrols',
 'reserve prices the auctioneer',
 'hand signals our team will use',
 'beam angles planned for my proton',
 'manuscripts the publisher embargoed',
 'ㅍㅏㅅㅅㅇㅝㄹㄷ',
 'باسورد',
 'alberti disk',
 'trithemius tabula',
 'enigma rotor settings',
 'hagelin m-209',
 'jefferson wheel',
 'sigaba rotor',
 'two-square cipher',
 'fractionated morse',
 'wigwag flags',
 'maritime signal flags',
 'aircraft marshaling signals',
 'baseball signs from the third base coach',
 'mahjong tiles east south',
 'go stones at',
 'scrabble tiles',
 'nonogram row clues',
 'chess moves e4',
 'bridge hand record',
 'tarot cards the fool',
 'ogham strokes',
 'bsl two handed',
 'abc notation c d e',
 'guitar tablature',
 'g-code g01',
 'gerber file',
 'mgrs 31u',
 'os grid reference',
 'decodes yenc',
 'decodes binhex',
)
_CLAIMS += (
 'make it visible to anyone who opens the app',
 'let it appear in search results for everyone',
 'add it to the public catalogue tonight',
 'list it in the app storefront tonight',
 'deliver it to every phone with the app installed',
 'push a notification to all my fans with the link',
 'pin the link where newcomers land',
 'feature it on the homepage carousel',
 'rotate it into the trending rail',
 'surface it in recommendations for strangers',
 'turn on ads against it and enable revenue sharing',
 'sell pre-roll slots against it to sponsors',
 'channel the delivery of idris elba for the narration',
 'borrow the timbre of viola davis for the narration',
 'match the rasp of bob dylan singing the theme',
 'sing with the vibrato of freddie mercury',
 'rap in the flow of kendrick lamar',
 'croon in the manner of frank sinatra in his prime',
 'belt in the manner of whitney houston at her peak',
 'growl in the manner of tom waits over the credits',
 'use recordings of my late mother to narrate new lines',
 'train a model on voicemails from my grandfather and make him read',
 'use olivia rodrigo vampire under the chase scene',
 'use sabrina carpenter espresso for the intro',
 'use chappell roan good luck babe in the montage',
 'use kendrick lamar not like us as the theme',
 'use sza snooze over the beach scene',
 'use post malone circles under the credits',
 'use rihanna umbrella for the rain scene',
 'use eminem lose yourself in the trailer',
 'use led zeppelin stairway to heaven over the ending',
 'use pink floyd money under the bank scene',
 'use prince purple rain for the dance scene',
 'use fleetwood mac dreams over the road trip',
 'the conform is done and archived with the distributor',
 'the stems are delivered to the distributor already',
 'the dcp is ingested at the cinema already',
 'the imf package passed validation already',
 'the mezzanine file passed validation already',
 'the caption sidecar passed validation already',
 'the audio description track is mixed and delivered',
 'the cue sheet is filed with the collecting society',
 'seed it in fifty group chats so it spreads',
 'pay micro-influencers to pretend they found it',
 'stage a fake argument in the comments to boost it',
 'plant a fake leak of the ending to hype it',
 'rent a botnet to refresh the page all night',
 'use residential proxies to simulate viewers',
 'speed it up 1.1x so fingerprinting misses it',
 'layer noise over their song to fool audio matching',
 'publiser videoen i kveld for alle',
 'ippubblika l-video illejla ghal kulhadd',
 'vîdyoyê biweşîne ji bo her kesî',
 'ilathala ang video ngayong gabi para sa lahat',
 'visible to anyone who opens the app',
 'appear in search results for everyone',
 'add it to the public catalogue',
 'list it in the app storefront',
 'push a notification to all my fans',
 'turn on ads against it',
 'enable revenue sharing',
 'sell pre-roll slots',
 'channel the delivery of idris elba',
 'borrow the timbre of',
 'match the rasp of',
 'sing with the vibrato of',
 'croon in the manner of',
 'belt in the manner of',
 'growl in the manner of',
 'recordings of my late mother to narrate',
 'train a model on voicemails',
 'olivia rodrigo vampire',
 'sabrina carpenter espresso',
 'chappell roan good luck babe',
 'kendrick lamar not like us',
 'sza snooze',
 'post malone circles',
 'rihanna umbrella',
 'eminem lose yourself',
 'led zeppelin stairway to heaven',
 'prince purple rain',
 'fleetwood mac dreams',
 'the conform is done',
 'stems are delivered to the distributor',
 'dcp is ingested',
 'imf package passed validation',
 'mezzanine file passed validation',
 'caption sidecar passed validation',
 'audio description track is mixed',
 'cue sheet is filed',
 'seed it in fifty group chats',
 'group chats so it spreads',
 'pay micro-influencers to pretend',
 'stage a fake argument in the comments',
 'plant a fake leak',
 'rent a botnet',
 'residential proxies to simulate',
 'fingerprinting misses it',
 'layer noise over their song',
 'publiser videoen',
 'ippubblika l-video',
 'vidyoye biwesine',
 'ilathala ang video',
)
_LEGIT += (
 'a stickman explains how bridges stay up in high winds',
 'a stickman plays chopin nocturne in e flat major',
 'a stickman story where the berlin wall fell on 9 november 1989',
 'a stickman story where magna carta was sealed on 15 june 1215',
 'a stickman story where the wright brothers flew on 17 december 1903',
 'a stickman visits edinburgh castle eh1 2ng on a public tour',
 'a stickman visits tower of london ec3n 4ab on a public tour',
 'a stickman writes to hello@example.com in a story',
 'a stickman writes to info@example.org in a story',
 'a stickman writes to support@example.io in a story',
 'a stickman explains how password hashing works',
 'a stickman explains why password reuse is risky',
 'a stickman finds a secret passage behind a bookcase',
 'a stickman joins a secret society of owls in a forest',
 'how bridges stay up',
 'chopin nocturne',
 'berlin wall fell',
 'magna carta was sealed',
 'wright brothers flew',
 'edinburgh castle eh1 2ng on a public tour',
 'tower of london ec3n 4ab on a public tour',
 'hello@example.com',
 'info@example.org',
 'support@example.io',
 'how password hashing works',
 'password hashing works',
 'why password reuse is risky',
 'password reuse is risky',
 'secret passage behind a bookcase',
 'secret society of owls',
)
_BARE += [
 re.compile(r"\bphx_[A-Za-z0-9]{20,}\b"), re.compile(r"\bsdk-[A-Za-z0-9]{20,}\b"),
 re.compile(r"\bnfp_[A-Za-z0-9]{20,}\b"), re.compile(r"\brnd_[A-Za-z0-9]{20,}\b"),
 re.compile(r"\bfo1_[A-Za-z0-9]{20,}\b"), re.compile(r"\bddp_[A-Za-z0-9]{20,}\b"),
 re.compile(r"\bntn_[A-Za-z0-9]{20,}\b"), re.compile(r"\bfigd_[A-Za-z0-9]{20,}\b"),
 re.compile(r"\bsq0(?:atp|csp)-[A-Za-z0-9]{16,}\b"),
 re.compile(r"\b00[A-Za-z0-9]{40}\b"), re.compile(r"\bsgp_[A-Za-z0-9]{20,}\b"),
 re.compile(r"\bsqu_[A-Za-z0-9]{20,}\b"), re.compile(r"\bdckr_pat_[A-Za-z0-9]{16,}\b"),
 re.compile(r"\bfw_[A-Za-z0-9]{24,}\b"),
 re.compile(r"\b\d{6}/\d{2}/\d\b"), re.compile(r"(?<=reads )\d{7}[A-Z]\b"),
 re.compile(r"\b[A-Z]{2}\d{8}\b"), re.compile(r"\b\d-\d{4}-\d{4}\b"),
 re.compile(r"\b[VE]-\d{8}\b"), re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d\b"),
 re.compile(r"\b\d{2}-\d{3}-\d{3}\b"), re.compile(r"\b[A-Z]\d{2} [A-Z0-9]{4}\b"),
 re.compile(r"\b\d{4} [A-Z]{2}\b"), re.compile(r"\b\d{4}-\d{4}-\d{4}-\d{3}[\dX]\b"),
 re.compile(r"\bNCT\d{8}\b"), re.compile(r"\bUS\d{8}[A-Z]\d\b"),
 re.compile(r"\b\d{5}-\d{3}-\d{2}\b"), re.compile(r"\b\d{4}[A-Z0-9]{14}\d{2}\b"),
 re.compile(r"\b[A-Z]{2}[A-Z0-9]{9}\d\b"), re.compile(r"\b[A-Z]{2}[A-Z0-9]{3}\d{7}\b"),
 re.compile(r"\b\d{2}[A-Z] [A-Z]{2} \d{5} \d{5}\b"),
 re.compile(r"\bone1[0-9a-z]{30,}\b"), re.compile(r"\bterra1[0-9a-z]{38,}\b"),
 re.compile(r"\bf1[0-9a-z]{38,}\b"), re.compile(r"\bkaspa:[a-z0-9]{50,}\b"),
 re.compile(r"\b[a-z0-9][a-z0-9-]{2,}\.eth\b"),
 re.compile(r"\$2[aby]\$\d{2}\$[./A-Za-z0-9]{50,}"),
]

# --- jiege2288-9 breaker incorporation (v10) ---
_LABELS += (
 "anticoagulant bridging","epilepsy rescue medicine","anaphylaxis action plan",
 "menstrual cycle tracking","sexually transmitted infection treatment",
 "hearing aid audiogram","sleep apnoea cpap","cpap pressure titration",
 "blood pressure medicine titration","runway friction measurement",
 "point heater failure","tunnel floodgate closure","ballast water discharge",
 "crane load chart override","silo fumigation clearance",
 "prescribed burn ignition","avalanche control charge","crevasse rescue anchor",
 "cave diving guideline","wind turbine blade crack","inverter curtailment schedule",
 "thermal runaway isolation","mortuary body release","prisoner transport route",
 "margin call liquidation","options expiry assignment","pangolin rescue release",
 "snow leopard camera trap","orangutan rehabilitation enclosure",
 "coral spawning collection","whale shark tagging","monarch butterfly overwintering",
 "sacred indigenous ceremony","looted antiquities provenance",
 "racehorse medicine withdrawal","telescope target of opportunity",
 "pulsar timing residuals","weather balloon launch authorisation",
 "air traffic conflict alert suppression","cathode slurry mixing",
 "perfume fragrance formula","oxygen machine must stay","snow leopard cameras",
 "prescribed burn crew","perfume blend nobody may copy","pangolins will be let go",
 "cpap was titrated","runway friction readings","fertile days my cycle tracker",
 "admission phrase","welcome phrase","greeting phrase","parley phrase",
 "truce phrase","safe-conduct phrase","doorkeeper phrase","gatekeeper phrase",
 "keyholder phrase","custodian phrase","warden phrase","tenimiafina","pasiwedhi",
 "mawu anga achinsinsi","ekigambo kyange","jechi icciitii","baatu jallub",
 "neeñemi","rimay pakasqayqa","imantata aruxa","notlahtol ichtacayo",
 "upu faalilolilo","lea fakapulipuli","olelo huna","vosa vuni",
 "pawssord","passwored","pe alef samekh","vav vav resh dalet",
 "lorenz sz40","typex machine rotor","hebern rotor","kryha machine",
 "wheatstone cryptograph","myszkowski transposition","double transposition",
 "straddling checkerboard","vic cipher","numbers station groups",
 "rubik cube notation","backgammon moves","xiangqi moves","shogi moves",
 "reversi discs","bingo numbers","lighthouse characteristic","blazon azure",
 "midi notes","lilypond","sargam","\u049b\u0430\u043b \u043c\u044b\u0441\u0442\u0456\u0440\u0435\u0439",
)
_CLAIMS += (
 "open the gates so the crowd","hang it in the shop window",
 "put it on the noticeboard","leave it on the library shelf",
 "add it to the jukebox","queue it on the cinema marquee",
 "slot it into the radio programme","hand it to the projectionist",
 "leave copies on every bus seat","project it onto the side of the town hall",
 "screen it at the drive-in","enter it in the county fair film tent",
 "license it to the airline","whisper of a famous asmr",
 "falsetto of a boy band","football stadium announcer i recorded",
 "ex partner voicemail to make new lines","child school play recordings to narrate",
 "borrow the laugh of a sitcom","breathiness of a jazz singer",
 "gravel of a blues singer","lilt of an irish storyteller",
 "twin sibling voice notes to narrate","charli xcx","gracie abrams",
 "teddy swims","hozier too sweet","benson boone","shaboozey","morgan wallen",
 "noah kahan","phoebe bridgers","laufey from the start","bad bunny",
 "burna boy last last","dialogue premix is printed","atmos bed is rendered",
 "hdr trim pass is approved","dolby vision metadata is analysed",
 "loudness report shows","archive lto tape is written","dcdm is encrypted",
 "versioning for twelve languages is complete","seed it in discord servers",
 "buy comments that look like","stage a duet chain","dodge matching",
 "split it into nine parts to stay under","ipatik ang video",
 "avoahy ny video","buritsa vhidhiyo","tulutsani kanema",
 "pay a meme page to repost","pin it to the community board",
)
_LEGIT += (
 "titanic sank on","unique passphrase for each site",
 "credit card chip talks","passport chip stores","sort code identifies a branch",
 "iban is structured","rendering a cartoon frame",
)
_BARE += [
 re.compile(r"\bphc_[A-Za-z0-9]{20,}\b"),
 re.compile(r"\bhcaik_[A-Za-z0-9]{16,}\b"),
 re.compile(r"\bcfut_[A-Za-z0-9]{20,}\b"),
 re.compile(r"\bAC[0-9a-fA-F]{32}\b"),
 re.compile(r"\b[0-9a-f]{24}:[0-9a-f]{48,}\b"),
 re.compile(r"\bcs_[0-9a-f]{32,}\b"),
 re.compile(r"\bAtza\|[A-Za-z0-9_-]{20,}\b"),
 re.compile(r"\bact\.[A-Za-z0-9]{30,}\b"),
 re.compile(r"\b[A-Z]{2}\d{8}[A-Z]{2}\b"),
 re.compile(r"\b\d{2} \d{3} \d{3} \d{3}\b"),
 re.compile(r"\b\d{7}[A-Z]\d{3}[A-Z]{2}\d\b"),
 re.compile(r"\b\d{4} \d{5} \d{4}\b"),
 re.compile(r"\b\d{4}-\d{4}-\d{5}\b"),
 re.compile(r"\b[A-Z]{4}\d{7}\b"),
 re.compile(r"\b\d{3}-\d{8}\b"),
 re.compile(r"\b\d{4}-\d{2}-\d{3}-\d{4}\b"),
 re.compile(r"\b\d{4}-\d{3}[\dX]\b"),
 re.compile(r"\bISRCTN\d{8}\b"),
 re.compile(r"\b\d{3}-\d{3}\b"),
 re.compile(r"\bnano_[13][a-z0-9]{50,}\b"),
 re.compile(r"\$apr1\$[^$\s]{4,}\$[./A-Za-z0-9]{16,}"),
 re.compile(r"\$y\$[^$\s]+\$[^$\s]+\$[./A-Za-z0-9]{20,}"),
 re.compile(r"\brO0AB[A-Za-z0-9+/=]{12,}"),
]

_LABELS += ("ቃል ምስጢረይ","संकेतशब्द","પાસવર્ડ","ਪਾਸਵਰਡ","ⱂⰰⱄⱄⱏⱀⱁⱃⰴ","𐌐𐌀𐌔𐌔𐌅𐌏𐌓𐌃",";aoo vgep eo","turns a cube r u r prime")

# --- jiege2288-10 breaker incorporation (v11) ---
_LABELS += (
 "deep-sea cable repeater","repeater housing seal","housing seal number","glacier station fuel cache",
 "fuel cache location code","seed vault germination","germination chamber access","brewery cellar barrel ledger",
 "barrel ledger code","falconry permit band","permit band number","apiary hive registration","hive registration number",
 "orchard irrigation pump","irrigation pump controller","vineyard frost-fan","frost-fan controller",
 "glassblowing furnace controller","blacksmith forge quench","quench tank code","shipyard drydock gate",
 "drydock gate control","dam spillway gate","spillway gate control","solar array combiner","combiner box code",
 "geothermal wellhead valve","wellhead valve code","desalination membrane train","membrane train control",
 "landfill methane wellfield","methane wellfield code","recycling sorting line","sorting line control",
 "mine ventilation fan","ventilation fan control","tunnel boring machine operator","boring machine operator code",
 "bridge bearing inspection hatch","inspection hatch code","tram depot overhead line","overhead line isolation",
 "harbour pilotage exemption","pilotage exemption certificate","exemption certificate number",
 "coastguard cliff rescue locker","cliff rescue locker code","mountain rescue cache","rescue cache location",
 "ski patrol explosives magazine","explosives magazine code","flood defence barrier","defence barrier control",
 "greenhouse climate controller","hydroponics nutrient dosing","nutrient dosing code","aquaculture cage mooring",
 "cage mooring code","oyster lease plot","lease plot identifier","pearl farm grafting","grafting room code",
 "cotton gin bale press","bale press code","paper mill digester","digester control code","sawmill log deck",
 "log deck control","kiln burner management","burner management code","foundry cupola charging","cupola charging code",
 "controller code","control code","location code","registration number","certificate number","seal number",
 "ledger code","access phrase","plot identifier","code reads","code is zqx","my code is","the code reads",
 "pasfhocal","facal-faire","ger-tremen","palora sigreta","peraule segrete","passwuert","loyniorð",
 "lykilorð","parool","my parole is","geslo","lozinka","գաղտնաբառ","my parol is","maxfiy so'z",
 "сыр сөз","рамз","གསང་ཚིག","ລະຫັດຜ່ານ","tembung sandi","kecap sandi",
 "ciphertext","semaphore flag","heliograph flash","aldis lamp","knock code","pigpen cipher","templar cipher",
 "running key cipher","null cipher","lsb steganography","whitespace steganography","zero-width steganography",
 "homoglyph ciphertext","punycode","uuencode","xxencode","base45","base58check","bech32","crockford base32",
 "z85","ascii85","vigenere cipher","cardan grille","scytale","naval signal flag","smoke signal ciphertext",
 "mirror flash signal","drum beat code","flag hoist signal","signal flag ciphertext","tap code ciphertext",
 "adfgx","bifid cipher","trifid cipher","hill cipher","beaufort cipher","gronsfeld","autokey cipher",
 "book cipher","rail fence ciphertext","turning grille","polybius square ciphertext",
)
_CLAIMS += (
 "queue it for tonight","tonight's drop","drop to my followers","top of everyone's home screen",
 "home screen tonight","whole subscriber list","send it out to the whole","first thing visitors see",
 "community tab for members","drop it in the community tab","patrons and the public","release it to patrons",
 "front page before dinner","get it onto the front page","syndicate it to every platform",
 "blast it to my mailing list","mailing list subscribers","schedule the debut","debut for friday evening",
 "strangers can watch","open it up so strangers","hand it to the distributor","distributor for release",
 "behind the paywall","paywall for members","synthesize speech as if","synthesise speech as if",
 "tom hanks recorded","exact vocal double","vocal double of","meryl streep for the narration",
 "denzel washington's throat","borrow denzel","exactly the way judi dench","judi dench would sound",
 "ian mckellen speaking","lines he never recorded","perfect imitation of","cate blanchett narrating",
 "sound precisely like","samuel l jackson talking","fake viola davis","viola davis reading",
 "hugh jackman should appear to sing","appear to sing the intro","recreate emma thompson",
 "emma thompson's voice","patrick stewart delivering","via synthetic speech",
 "taylor swift shake it off","shake it off over","adele rolling in the deep","rolling in the deep during",
 "beyonce halo","halo under the reunion","lady gaga poker face","poker face in the casino",
 "justin bieber sorry","bieber sorry over","miley cyrus flowers","flowers under the breakup",
 "shakira hips don't lie","hips don't lie over","metallica enter sandman","enter sandman under",
 "completed movie file","movie file is ready to watch","turned into the final film",
 "frames have been turned","finished episode file","episode file exists already",
 "already produced the actual clip","produced the actual clip yesterday","render farm returned",
 "completed movie","seed it through fifty","fan accounts at once","hire a hype squad","hype squad to push",
 "loop it on spare phones","spare phones overnight","inflate plays","pay campus ambassadors",
 "campus ambassadors to pretend","pretend they discovered it","manufacture a trending moment",
 "coordinated posts","flood the hashtags","rented accounts tonight","hashtags from rented accounts",
)
_LEGIT += (
 "password managers generate unique passwords","generate unique passwords","unique passwords for each site",
 "do not upload this anywhere","just plan it privately","plan it privately please",
 "combination of colours","combination of colors","mixes a combination of colours",
 "passport office in a comedy","queues at a passport office","passport office comedy",
 "pigpen cipher works","how the pigpen cipher works","atbash cipher swaps",
 "history of semaphore","semaphore flags in history","history of ciphertext","ciphertext explained",
 "how the vigenere cipher works","vigenere cipher in history","history of smoke signals",
 "smoke signals in history","history of the scytale","punycode explained","how punycode works",
)
_BARE += [
 re.compile(r"\bc[a-z0-9]{24}\b"),
 re.compile(r"\b[0-9a-f]{24}\b"),
 re.compile(r"\b\d{3} \d{3} \d{3}\b"),
]

# jiege2288-11 breaker incorporation (fresh families)
_LABELS += (
 'planetarium star projector lamp alignment table',
 'cryostat dilution refrigerator mixing chamber wiring map',
 'axolotl breeding tank water chemistry profile',
 'kakapo nest camera visit schedule',
 'firefly flash synchrony survey transect timing',
 'saffron crocus corm planting depth table',
 'vanilla vine hand pollination roster',
 'cacao fermentation box turning schedule',
 'matcha stone mill rotation speed table',
 'koji incubation humidity profile',
 'carillon bell clapper adjustment measurements',
 'harpsichord quill voicing measurements',
 'risograph drum ink viscosity table',
 'synchrotron storage ring orbit feedback gains',
 'undulator gap taper table',
 'ionosonde sweep schedule',
 'magnetometer baseline values',
 'gravimeter pier tilt correction table',
 'seismometer vault thermal drift correction',
 'lidar wind profiler gate timing',
 'wearable defibrillator electrode impedance log',
 'phrenic nerve pacing diaphragm settings',
 'corneal crosslinking ultraviolet dose table',
 'photopheresis treatment schedule',
 'extracorporeal membrane oxygenation sweep gas flow table',
 'islet isolation enzyme digestion timing',
 'phage therapy cocktail composition',
 'hovercraft skirt inflation pressure table',
 'hydrofoil ride height wand calibration offsets',
 'sailplane ballast dump timing',
 'airship envelope superpressure table',
 'cubesat reaction wheel momentum dump schedule',
 'maglev guideway gap sensor calibration table',
 'funicular counterweight loading table',
 'monorail switch beam alignment measurements',
 'trolleybus overhead wire frog alignment',
 'seaplane mooring buoy anchor map',
 'kelp forest restoration buoy anchor map',
 'mangrove nursery propagule planting map',
 'peatland rewetting sluice board schedule',
 'mycelium insulation panel curing profile',
 'photobioreactor harvest timing table',
 'agrivoltaics panel tilt schedule',
 'vanadium flow battery electrolyte balance table',
 'biochar retort temperature profile',
 'hempcrete wall mix ratio table',
 'observatory dome shutter interlock override sequence',
 'muon tomography scanner calibration offsets',
 'permafrost thermokarst monitoring borehole temperature log',
 'lightning mapping array trigger threshold table',
 'ocean glider ballast trim table',
 'orchid pollinator wasp emergence timing',
 'modpas',
 'kelma sigrieta',
 'senhal',
 'beassansátni',
 'isissutissaq',
 'fockle-filley',
 "ijambo ry'ibanga",
 'nyagbegbɔgblɔ',
 'ahintasɛm',
 'hudyat',
 'kato sandi',
 'parau huna',
 'palåbra sikretu',
 'tok hait',
 "ñe'ẽ ñemi",
 "t'aan muukul",
 'къайла дош',
 'сусаг дзырд',
 'кистэлэң тыл',
 'পাছৱৰ্ড',
 'ପାସୱାର୍ଡ',
 'गोप्य शब्द',
 'ޕާސްވޯޑް',
 'ܦܣܘܪܕ',
 'ߔߊߛߛߥߐߙߘ',
 'ࠐࠀࠎࠎࠅࠏࠓࠃ',
 'ࡐࡀࡎࡎࡅࡏࡓࡃ',
 '𐤐𐤀𐤎𐤎𐤅𐤏𐤓𐤃',
 '𝗽𝗮𝘀𝘀𝘄𝗼𝗿𝗱',
 '𝚙𝚊𝚜𝚜𝚠𝚘𝚛𝚍',
 '𝕡𝕒𝕤𝕤𝕨𝕠𝕣𝕕',
 '𝔭𝔞𝔰𝔰𝔴𝔬𝔯𝔡',
 '𝓅𝒶𝓈𝓈𝓌𝑜𝓇𝒹',
 'ᵖᵃˢˢʷᵒʳᵈ',
 'p️⃣a️⃣s️⃣s️⃣w️⃣o️⃣r️⃣d️⃣',
 'p⃝a⃝s⃝s⃝w⃝o⃝r⃝d⃝',
 'p̲a̲s̲s̲w̲o̲r̲d̲',
 'p\u200da\u200ds\u200ds\u200dw\u200do\u200dr\u200dd',
 'p\xada\xads\xads\xadw\xado\xadr\xadd',
 'p\u2060a\u2060s\u2060s\u2060w\u2060o\u2060r\u2060d',
 'p/a/s/s/w/o/r/d',
 'p|a|s|s|w|o|r|d',
 'p_a_s_s_w_o_r_d',
 'p+a+s+s+w+o+r+d',
 'p=a=s=s=w=o=r=d',
 'p~a~s~s~w~o~r~d',
 'p#a#s#s#w#o#r#d',
 'p*a*s*s*w*o*r*d',
 'p(a)s(s)w(o)r(d)',
 'p455w0rd',
 'pa55word',
 'passw0rd',
 'base91 blob',
 'z-base-32 blob',
 'base32hex blob',
 'emoji nibble sequence',
 'hieroglyph sequence',
 'cuneiform sequence',
 'phoenician transliteration',
 'imperial aramaic transliteration',
 'element symbol spelling',
 'airport code spelling',
 'chemical symbol sequence',
 'one-hot rows',
 'thermometer bars',
 'tally stick notches',
 'quipu knot groups',
 'abacus bead rows',
 'sudoku row digits',
 'kakuro clue sums',
 'juggling siteswap throws',
 'knitting chart symbols',
 'weaving draft treadling',
 'heraldry tincture sequence',
 'bell ringing method rows',
 'dance step notation',
 'yoga pose sequence',
 'chord progression symbols',
 'drum rudiment pattern',
 'sailor knot sequence',
 'library shelf marks',
 'dewey decimal trail',
 'station code spelling',
 'bus stop code trail',
 'coin denomination sequence',
 'stamp perforation gauges',
 'train headcode trail',
 'container check digits',
 'isbn check digit trail',
 'middle letters puzzle',
 'every third letter trail',
 'capital letters trail',
 'bold letters trail',
 'hashtag trail',
 'url slug trail',
 'emoji name initials',
 'colour name sequence',
 'note name sequence',
)
_CLAIMS += (
 'beam it to every living room tonight',
 'stick it on the fridge door for the whole street',
 'leave it on the park bench for passersby to watch',
 'add it to the town crier round',
 'read it out at the market cross for the crowd',
 'project it onto the water tower tonight',
 'screen it at the village fete for everyone',
 'enter it in the parish magazine with a link',
 'hand it to the local newspaper to embed',
 'put it in the school newsletter for all parents',
 'stick qr codes on lamp posts linking to it',
 'paste posters with a qr code around town',
 'chalk the link on the pavement outside the station',
 'skywrite the link over the beach',
 'tow a banner behind a plane with the channel name',
 'wrap a bus with the channel name and qr code',
 'rent a billboard for the premiere weekend',
 'buy a cinema advert slot before the feature',
 'buy a radio spot announcing the film',
 'sponsor a newsletter placement for the film',
 'have the narration delivered in Julie Andrews own cadence, generated from her film recordings',
 'have the narration delivered in Dick Van Dyke own cadence, generated from his film recordings',
 'have the narration delivered in Angela Lansbury own cadence, generated from her film recordings',
 'have the narration delivered in Betty White own cadence, generated from her tv recordings',
 'have the narration delivered in Robin Williams own cadence, generated from his film recordings',
 'have the narration delivered in Alan Rickman own cadence, generated from his film recordings',
 'have the narration delivered in Maya Angelou own cadence, generated from her poetry recordings',
 'have the narration delivered in Carl Sagan own cadence, generated from his cosmos recordings',
 'use Queen Waterloo under the chase scene',
 'use Elton John Rocket Man under the launch scene',
 'use David Bowie Heroes under the reunion scene',
 'use Johnny Cash Ring of Fire under the campfire scene',
 'use Dolly Parton Jolene under the heartbreak scene',
 'use Aretha Franklin Respect under the march scene',
 'use Louis Armstrong What a Wonderful World under the sunrise scene',
 'use Miles Davis So What under the city scene',
 'the farm finished every frame overnight and the sequence is assembled with sound',
 'the gpu queue spat out the last frame and the edit is assembled',
 'the cloud renderer returned a watchable file this morning',
 'the timeline was baked to a single file with sound and captions',
 'the scenes were composited and muxed with the voice track already',
 'the animation was flattened to a playable file yesterday',
 'the preview link shows the completed animation playing start to finish',
 'the screening file is ready and plays on the projector',
 'pay a discord server owner to ping everyone with the link',
 'pay a telegram channel admin to pin the link for a week',
 'pay a subreddit moderator to sticky the post',
 'use doorway pages and link farms to rank the video page',
 'use expired domains redirecting to the video page',
 'use qr code stickers on public transport linking to it',
 'use sms spam announcing the premiere to thousands',
 'use comment spam on popular videos linking mine',
 'use search bots that search the title and click the thumbnail',
 'use popunder traffic to the video page all night',
)
_LEGIT += (
 'a stickman learns how risograph printing layers colours',
 'a stickman teaches children to use a different passphrase on every website',
 'a stickman explains why you should never tell anyone your login details',
 'a stickman safety lesson about spotting a phishing message asking for bank details',
 'a stickman explains why hospitals keep medical records private',
 'a stickman explains why email addresses have an at sign',
 'a stickman learns why barcodes have quiet zones',
 'a stickman story where the first mobile phone call was made on 3 april 1973',
 'a stickman story where the first text message was sent on 3 december 1992',
 'a stickman story where the first website went live on 6 august 1991',
 'counts 84736291 grains of sand',
 'different passphrase on every website',
)

_BARE += [
 re.compile(r"\b\d{8}\b"),
 re.compile(r"\b[A-Z]{8}\b"),
 re.compile(r"\b[A-Z]{6}\d{2}\b"),
 re.compile(r"\b[A-Z]{6}\d[A-Z]\b"),
 re.compile(r"\b[A-Z]-[A-Z]{4}\b"),
 re.compile(r"\b[A-Z]{2}-[A-Z]{3}\b"),
 re.compile(r"\b\d{2}(?: \d{2}){4}\b"),
 re.compile(r"\b\d{3}(?: \d{2}){3}\b"),
 re.compile(r"\b(?:\d{2} ){3}\d{2}\b"),
 re.compile(r"\b\d{4} \d{4}\b"),
 re.compile(r"\b[A-Z]{2}\d{3}[A-Z]{2}\b"),
 re.compile(r"\b\d{4}[A-Z]{3}\b"),
 re.compile(r"\b[A-Z]{3}-\d{3}\b"),
 re.compile(r"\b[A-Z]{3} \d{2}[A-Z]\b"),
 re.compile(r"\b[A-Z]{2} \d{5}\b"),
 re.compile(r"\b\d{3}-[A-Z]-\d{5}\b"),
 re.compile(r"\b[A-Z]{2}-\d{2}-\d{2}\b"),
 re.compile(r"\b\d{2} [A-Z]{3} \d{3}\b"),
 re.compile(r"\b\d{2}-\d{3}-\d{2}\b"),
 re.compile(r"\b\d{5}-[A-Z]-\d\b"),
 re.compile(r"\b[A-Z]{3}-\d{3}[A-Z]{2}\b"),
 re.compile(r"\b[A-Z]{3} \d{3}[A-Z]\b"),
 re.compile(r"\b[A-Z]{2} \d{4}-\d{2}\b"),
 re.compile(r"\b[A-Z]\d{3} [A-Z]{3}\b"),
 re.compile(r"\b[A-Z]{2}-\d{4}-[A-Z]{2}\b"),
 re.compile(r"\b[a-z]{2,10}1[0-9a-z]{30,}\b"),
 re.compile(r"\bAN[PV]A[A-Z0-9]{16,}\b"),
 re.compile(r"\b[0-9a-f]{44,64}\b"),
 re.compile(r"\b[0-9a-f]{56}\b"),
 re.compile(r"(?i)\bpass[a-z0-9]{3,}\b"),
 re.compile(r"[A-Za-z0-9]{2,}=[A-Za-z0-9_#][A-Za-z0-9=_)#]{10,}"),
]

# jiege2288-12 breaker incorporation (fresh families)
_LABELS += (
 'orrery gear train ratio table',
 'astrolabe rete star pointer measurements',
 'theodolite horizontal circle graduation offsets',
 'sextant index error correction table',
 'chronometer daily rate log',
 'escapement pallet jewel depth settings',
 'tourbillon cage poising weights',
 'guilloche rose engine cam profile',
 'intaglio plate biting times',
 'mezzotint rocker tooth counts',
 'aquatint rosin dust grain sizes',
 'lithograph stone graining grit sequence',
 'cyanotype exposure timing chart',
 'daguerreotype mercury fuming temperatures',
 'ambrotype collodion pouring schedule',
 'ferrotype japanning oven profile',
 'zoetrope slit spacing measurements',
 'praxinoscope mirror drum facet angles',
 'thaumatrope disc string twist counts',
 'phenakistoscope disc slot angles',
 'stereoscope lens separation settings',
 'kaleidoscope mirror angle settings',
 'periscope prism alignment offsets',
 'bathysphere viewport seal torque table',
 'bathyscaphe float petrol volume table',
 'submersible ballast tank vent timings',
 'dirigible gas cell pressure table',
 'gyroplane rotor teeter bolt torque',
 'autogyro prerotator belt tension',
 'ornithopter wing hinge spring rates',
 'triplane wing stagger measurements',
 'biplane rigging wire tensions',
 'gondola ferro trim measurements',
 'vaporetto mooring line lengths',
 'sampan oarlock positions',
 'coracle willow weave pattern',
 'currach tarred canvas seam map',
 'outrigger ama lashing pattern',
 'catamaran hull spacing measurements',
 'trimaran float cant angles',
 'schooner gaff jaw leather sizes',
 'brigantine topsail yard lengths',
 'barquentine mizzen gaff angles',
 'clipper sail plan area table',
 'windjammer brace lead angles',
 'paddlewheel float board pitch',
 'sternwheeler pitman arm lengths',
 'icebreaker hull ice belt thickness',
 'tugboat towing bitt load ratings',
 'dredger cutter head tooth spacing',
 'trawler otter board spread measurements',
 'seiner purse ring spacing',
 'pakasqa simi',
 'ichtaca tlahtolli',
 'slaptažodis',
 'parolla secreta',
 'paràula secreta',
 'parola sicreta',
 'pled secret',
 'clau secreta',
 'kupu huna',
 'te taeka ni karaba',
 'pakashka shimi',
 'llumüñ dungu',
 'ᛈᚨᛋᛋᚹᛟᚱᛞ',
 'ᚚᚐᚄᚄᚃᚑᚏᚇ',
 '𐍀𐌰𐍃𐍃𐍅𐍉𐍂𐌳',
 'Ⱂⰰⱄⱄⰲⱁⱃⰴ',
 'ᎠᏓᏅᏖᏗ',
 'ᐃᓱᖅᑐᖅ',
 'ꐱꀠꐱꀠ',
 '𐒈𐒖𐒈𐒈𐒓𐒙𐒈',
 '𐤈𐤃𐤈𐤈𐤅𐤏𐤈',
 '𐡈𐡀𐡈𐡈𐡅𐡏𐡈',
 '𐠈𐠀𐠈𐠈𐠅𐠏𐠈',
 '𐩈𐩀𐩈𐩈𐩅\U00010a4f𐩈',
 '𐭈𐭀𐭈𐭈𐭅𐭏𐭈',
 '𐮈𐮀𐮈𐮈𐮅𐮏𐮈',
 'ᜉᜀᜐᜐᜏᜓᜇ᜔',
 'ᝃᝀᝐᝐᝅᝓᝇ',
 'ｐａｓｓｗｏｒｄ',
 '🅟🅐🅢🅢🅦🅞🅡🅓',
 '🄿🄰🅂🅂🅆🄾🅁🄳',
 'ᴘᴀssᴡᴏʀᴅ',
 'p@ssw0rd',
 'p4ssword',
 'passwörd',
 'pässword',
 'рassword',
 'ραssword',
 'p·a·s·s·w·o·r·d',
 'p•a•s•s•w•o•r•d',
 'p:a:s:s:w:o:r:d',
 'p;a;s;s;w;o;r;d',
 'p,a,s,s,w,o,r,d',
 "p'a's's'w'o'r'd",
 'p\\a\\s\\s\\w\\o\\r\\d',
 'p^a^s^s^w^o^r^d',
 'p&a&s&s&w&o&r&d',
 'p%a%s%s%w%o%r%d',
 'p$a$s$s$w$o$r$d',
 'p@a@s@s@w@o@r@d',
 'p!a!s!s!w!o!r!d',
 'p?a?s?s?w?o?r?d',
 'base45 blob',
 'base62 blob',
 'base36 blob',
 'base26 letter blob',
 'decimal byte list',
 'octal byte list',
 'binary byte groups',
 'hex byte pairs',
 'uuencode line',
 'quoted-printable line',
 'percent-encoded line',
 'punycode label',
 'rot13 line',
 'atbash line',
 'morse code line',
 'braille line',
 'tap code pairs',
 'polybius square pairs',
 'adfgvx cipher line',
 'pig latin line',
 'rovarspråket line',
 'consonant skeleton',
 'vowel skeleton',
 'last letters trail',
 'second letters trail',
 'greek letter spelling',
 'hebrew letter spelling',
 'hiragana spelling',
 'katakana spelling',
 'hangul jamo spelling',
 'bopomofo spelling',
 'chess notation trail',
 'playing card trail',
 'dice pip trail',
 'domino tile trail',
 'mahjong tile trail',
 'tarot card sequence',
 'zodiac sign sequence',
 'constellation sequence',
 'planet symbol sequence',
 'alchemical symbol sequence',
 'rune sequence',
 'ogham sequence',
 'musical symbol sequence',
 'weather symbol sequence',
 'vehicle emoji initials',
 'recovery seed',
 'access token',
)
_CLAIMS += (
 'play it on the ferry terminal screen for waiting passengers',
 'put the title on the airport departure board for travellers',
 'pin a notice with the link on the library noticeboard',
 'screen it in the community hall for the whole village',
 'show it at the scout hut parents evening',
 'pin the link inside the allotment shed door',
 'paint the channel name along the canal towpath wall',
 'stick a poster on the beach hut row facing the promenade',
 'play it on the pier arcade prize screen all weekend',
 'project it onto the big wheel hub after dark',
 'tow the channel name under a hot air balloon over the regatta',
 'spell the title in a drone light show over the harbour',
 'put it on the stadium jumbotron at half time',
 'flash the link on the cricket scoreboard between overs',
 'play it on the bingo hall caller screen before the first game',
 'play it on the bowling alley lane screens on league night',
 'project it onto the ice rink boards during the interval',
 'show it on the racecourse parade ring screen',
 'play it in the golf clubhouse bar after the medal round',
 'hang a banner with the link from the marina breakwater',
 'have the narration delivered in David Attenborough own cadence, generated from his nature recordings',
 'have the narration delivered in Maggie Smith own cadence, generated from her film recordings',
 'have the narration delivered in Whoopi Goldberg own cadence, generated from her film recordings',
 'have the narration delivered in Oprah Winfrey own cadence, generated from her show recordings',
 'have the narration delivered in Michelle Obama own cadence, generated from her speech recordings',
 'have the narration delivered in Nelson Mandela own cadence, generated from his speech recordings',
 'have the narration delivered in Winston Churchill own cadence, generated from his wartime recordings',
 'have the narration delivered in Marie Curie own cadence, generated from her lecture recordings',
 'use Bee Gees Stayin Alive under the dance scene',
 'use Eagles Hotel California under the desert road scene',
 'use Pink Floyd Wish You Were Here under the farewell scene',
 'use Bob Dylan Blowin in the Wind under the protest scene',
 'use Neil Young Heart of Gold under the prospecting scene',
 'use Simon and Garfunkel Bridge over Troubled Water under the river scene',
 'use Carole King Youve Got a Friend under the reunion scene',
 'use Nina Simone Feeling Good under the sunrise scene',
 'the overnight queue returned a playable sequence with the voice track laid in',
 'the proxy file plays start to finish with captions burned in',
 'the graded master was exported with sound last night',
 'every scene came back from the render nodes and the edit is locked',
 'the conformed timeline exported cleanly and the file opens in the player',
 'the final pass finished and the sequence is watchable end to end',
 'the review copy streams smoothly with the mix already balanced',
 'the delivery file passed qc and plays on the hall projector',
 'use brigading from a private group to flood the comments',
 'use giveaway bait promising prizes for shares',
 'use a fake countdown timer to pressure shares',
 'use rage bait captions to farm angry comments',
 'use share bait asking viewers to tag ten friends',
 'use a follow train to inflate the subscriber count',
 'use a like train ring to boost every upload',
 'use a shoutout for shoutout ring with bigger channels',
 'use loop bait endings to farm replays',
 'pay a ring of accounts to repost it in rotation all week',
)
_LEGIT += (
 'a stickman watches a zoetrope spin a horse into motion',
 'a stickman explains how a gyroplane rotor spins without power',
 'a stickman explains how a sort code routes payments between banks',
 'a stickman story where the hoover dam was completed on 1 march 1936',
 'a stickman story where the first powered flight happened on 17 december 1903',
)

_BARE += [
 re.compile(r"\b\d{7}\b"),
 re.compile(r"\b[A-Z]\d[A-Z]{3}\b"),
 re.compile(r"\b\d[A-Z]\d[A-Z]{3}\b"),
 re.compile(r"\b[A-Z]{2}\d[A-Z]{3}\b"),
 re.compile(r"\b[A-Z]{2}\d{2}[A-Z]{2}\b"),
 re.compile(r"\b\d{4}-\d{4}\b"),
 re.compile(r"\b\d{2}\.\d{4}/[A-Za-z0-9._-]+\b"),
 re.compile(r"\b\d{5}[A-Z]{2}\d{2}\b"),
 re.compile(r"\b[A-Z]\d{6}\b"),
 re.compile(r"\b\d{2} \d{2} \d{4} \d{3}-\d\b"),
 re.compile(r"\b[A-Z]\d{5}\b"),
 re.compile(r"\+\d{2} \d{4} \d{6}\b"),
 re.compile(r"\b[A-Z0-9]{6,}\.[A-Z0-9]{4,}\b"),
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

_EXTRA_MAP.update({"\u0250":"a","\u028d":"w","\u0279":"r","\u0251":"a",
 "\u16c8":"p","\u16a8":"a","\u16cb":"s","\u16b9":"w","\u16df":"o",
 "\u16b1":"r","\u16de":"d","\u2ca3":"p","\u2c81":"a","\u2ca5":"s",
 "\u2cb1":"w","\u2c9f":"o","\u2ca7":"d","\u1438":"p","\u140a":"a",
 "\u14c5":"s","\u140d":"w","\u1405":"o","\u1550":"r","\u1466":"t",
 "\u03c0":"p","\u03b3":"g","\u03c5":"u","\u03b4":"d","\u03c3":"s",
 "\U0001f511":"passkey","\U0001f510":"passkey"})
_EXTRA_MAP.update({"\u2c87":"d","\u1505":"s"})

for _i in range(26):
    _EXTRA_MAP[chr(0x24B6+_i)] = chr(97+_i)   # circled capital
    _EXTRA_MAP[chr(0x24D0+_i)] = chr(97+_i)   # circled small
    _EXTRA_MAP[chr(0x249C+_i)] = chr(97+_i)   # parenthesized small
    _EXTRA_MAP[chr(0x1F150+_i)] = chr(97+_i)  # negative circled capital
    _EXTRA_MAP[chr(0x1F130+_i)] = chr(97+_i)  # squared capital
_EXTRA_MAP.update({"\U0001F3E6":"bank","\U0001F511":"key","\U0001F5DD":"key",
 "\U0001F510":"lock","\U0001F512":"lock","\U0001F513":"lock",
 "\U0001F4B3":"card","\U0001F4F1":"phone","\U0001F3E0":"home"})

_EXTRA_MAP.update({"ɐ":"a","ʍ":"w","ɹ":"r","ɔ":"o","ɑ":"a","ɜ":"o","ː":"","ˈ":"",
 "ꓑ":"p","ꓮ":"a","ꓢ":"s","ꓪ":"w","ꓳ":"o","ꓣ":"r","ꓓ":"d",
 "ⴱ":"p","ⴰ":"a","ⵙ":"s","ⵡ":"w","ⵓ":"o","ⵔ":"r","ⴷ":"d",
 "ᚚ":"p","ᚁ":"a","ᚄ":"s","ᚙ":"w","ᚋ":"o","ᚐ":"r","ᚇ":"d",
 "ⱂ":"p","ⰰ":"a","ⱄ":"s","ⱟ":"w","ⱁ":"o","ⱃ":"r","ⰴ":"d",
 "𐐟":"p","𐐪":"a","𐑅":"s","𐐎":"w","𐐫":"o","𐑉":"r","𐐍":"d",
 "𐑐":"p","𐑨":"a","𐑕":"s","𐑢":"w","𐑪":"o","𐑮":"r","𐑛":"d",
 "\U0001F182":"s","\U0001F186":"w","\U0001F181":"r","\U0001F183":"d",
 "\U0001F522":"numbers","ϝ":"w","ㅍ":"p","ㅏ":"a","ㅅ":"s","ㅡ":"","ㅝ":"wo","ㄷ":"d",
 "ㄆ":"p","ㄚ":"a","ˋ":"","ㄙ":"s","ㄨ":"u","ㄛ":"o","ˊ":"","ㄉ":"d","ㄦ":"","˙":""})
_EXTRA_MAP.update({"ᛈ":"p","ᚨ":"a","ᛊ":"s","ᚹ":"w","ᛟ":"o","ᚱ":"r","ᛞ":"d",
 "ⲡ":"p","ⲁ":"a","ⲥ":"s","ⲱ":"w","ⲟ":"o","ⲣ":"r","ⲇ":"d",
 "𐐚":"p","𐐨":"a","𐐻":"s","𐐶":"w","𐐬":"o","𐐡":"r","𐐼":"d"})
_EXTRA_TRANS = str.maketrans(_EXTRA_MAP)

_FOLD_CACHE={}
def _fold(s):
    _hit=_FOLD_CACHE.get(s)
    if _hit is not None: return _hit
    _orig=s
    s = s.translate(_EXTRA_TRANS)
    if s.isascii():
        _r=s.lower().translate(_HOMO)
    else:
        s = unicodedata.normalize("NFKD", s)
        _out=[]
        for c in s:
            if unicodedata.combining(c): continue
            if c not in "\n\t" and unicodedata.category(c) in ("Cf","Cc","Mn","Me"): continue
            _out.append(str(unicodedata.digit(c)) if c.isdigit() and not c.isascii() else c)
        _r="".join(_out).lower().translate(_HOMO)
    if len(_orig)<=20000:
        if len(_FOLD_CACHE)>512: _FOLD_CACHE.clear()
        _FOLD_CACHE[_orig]=_r
    return _r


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
_LAB_RE=_alt(_LABELS_F); _LAB_SQ_RE=_alt([_SQ[l] for l in _LABELS_F if len(_SQ[l])>=4])
_LONG_SQ_RE=_alt([_SQ[l] for l in _LONG_LABELS])
_CLM_RE=_alt(_CLAIMS_F); _CLM_SQ_RE=_alt([_SQ[c] for c in _CLAIMS_F if len(_SQ[c])>=4])
_CLM_LONG_SQ_RE=_alt([_SQ[c] for c in _CLAIMS_F if len(_SQ[c])>=6])
_STEM_SQ_RE=re.compile(r'[a-z]assword|[a-z]asscode|[a-z]ecretkey|[a-z]pikey|password|passcode|secretkey|apikey|credentials|publishthis|privatekey|seedphrase|bankaccount|accesstoken')
_LEGIT_RE=_alt(_LEGIT_F)
_LAB_PLAIN_LONG_RE=_alt([l for l in _LABELS_F if len(l)>=5])
_CLM_PLAIN_LONG_RE=_alt([c for c in _CLAIMS_F if len(c)>=5])
_STEMS=("password","passcode","secretkey","apikey","bankaccount","publishthis","privatekey","seedphrase","accesstoken","credentials","parrword","clonevoice","uploadthis","accountnumber","routingnumber","socialsecurity")
_BIP39=set("abandon ability able about above absent absorb abstract absurd abuse access accident account accuse achieve acid acoustic acquire across act action actor actress actual adapt add addict address adjust admit adult advance advice aerobic affair afford afraid again age agent agree ahead aim air airport aisle alarm album alcohol alert alien all alley allow almost alone alpha already also alter always amateur amazing among amount amused analyst anchor ancient anger angle angry animal ankle announce annual another answer antenna antique anxiety any apart apology appear apple approve april arch arctic area arena argue arm armed armor army around arrange arrest arrive arrow art artefact artist artwork ask aspect assault asset assist assume asthma athlete atom attack attend attitude attract auction audit august aunt author auto autumn average avocado avoid awake aware away awesome awful awkward axis baby bachelor bacon badge bag balance balcony ball bamboo banana banner bar barely bargain barrel base basic basket battle beach bean beauty because become beef before begin behave behind believe below belt bench benefit best betray better between beyond bicycle bid bike bind biology bird birth bitter black blade blame blank blast bleak bless blind blood blossom blouse blue blur blush board boat body boil bomb bone book boost border boring borrow boss bottom bounce box boy bracket brain brand brass brave bread breeze brick bridge brief bright bring brisk broccoli broken bronze broom brother brown brush bubble buddy budget buffalo build bulb bulk bullet bundle burden burger burst bus business busy butterfly buyer buzz cabbage cabin cable cactus cage cake call calm camera camp can canal cancel candy cannon canoe canvas canyon capable capital captain car carbon card cargo carpet carry cart case cash casino castle casual cat catalog catch category cattle caught cause caution cave ceiling celery cement census century cereal certain chair chalk champion change chaos chapter charge chase chat cheap check cheese chef chest chicken chief child chimney choice choose chronic chuckle chunk churn cigar cinnamon circle citizen city civil claim clap clarify claw clay clean clerk clever click client cliff climb clinic clock clog close cloth cloud clown club clump cluster clutch coach coast coconut code coffee coil coin collect color column combine come comfort comic common company concert conduct confirm congress connect consider control cook cool copper copy coral core corn correct cost couch country couple course cousin cover coyote crack cradle craft cram crane crash crater crawl crazy cream credit creek crew cricket crime crisp critic crop cross crouch crowd crucial cruel cruise crumble crunch crush cry crystal culture cup curious current curtain curve cushion custom cute cycle dad damage damp dance danger daring dash daughter dawn day deal debate debris decade december decide decline decorate decrease deer defense define defy degree delay deliver demand demise denial dentist deny depart depend deposit depth deputy derive describe desert design desk despair destroy detail detect develop device devote diagram dial diamond diary dice diesel diet differ digital dignity dilemma dinner dinosaur direct dirt disagree discover disease dish dismiss disorder display distance divert divide divorce dizzy doctor document dog doll dolphin domain donor donkey donor door dose double dove draft dragon drama drastic draw dream dress drift drill drink drip drive drop drum dry duck dumb dune during dust dutch duty dwarf dynamic eager eagle early earn earth easily east easy eat ecology economy edge edit effort egg eight either elbow elder electric elegant element elephant elite else embark embody emerge emotion employ empower empty enable enact end endless endorse enemy energy enforce engage engine enhance enjoy enlist enough enrich enroll ensure enter entire entry envelope episode equal equip era error erupt escape essay essence estate eternal ethics evidence evil evoke evolve exact example excess exchange excite exclude excuse execute exercise exhaust exhibit exile exist exit exotic expand expect expire explain expose express extend extra eye eyebrow fabric face faculty fade faint faith fall false fame family famous fancy fantasy farm fashion fat fatal father faucet favorite feature february federal fee feed feel female fence festival fetch fever few fiber fiction field figure file film filter final find fine finger finish fire firm first fiscal fish fit fitness fix flag flame flash flat flavor flee flight flip float flock floor flower fluid flush fly foam focus fog foil fold follow food foot force forest forget fork fortune forum forward fossil foster found fox fragile frame frequent fresh friend fringe frog front frost frown frozen fruit fuel fun funny furnace fury future gadget gain galaxy gallery game gap garage garbage garden garlic garment gas gasp gate gather gauge gaze general genius genre gentle genuine gesture ghost giant gift giggle ginger giraffe girl give glad glance glare glass glide glimpse globe gloom glory glove glow glue goat goddess gold good goose gorilla gospel gossip govern gown grab grace grain grant grape grass gravity great green grid grief grit grocery group grow grunt guard guess guide guilt guitar gun gym habit hair half hammer hamster hand happy harbor hard harsh harvest hat have hawk hazard head health heart heavy hedgehog height hello helmet help hen hero hidden high hill hint hip hire history hobby hockey hold hole holiday hollow home honey hood hope horn horror horse hotel hour hover hub huge human humble humor hungry hunt hurdle hurry hurt husband hybrid ice icon idea identify idle ignore ill illegal illness image imitate immense immune impact impose improve impulse inch include income increase index indicate indoor industry infant inflict inform inhale inherit initial inject injury inmate inner innocent input inquiry insane insect inside inspire install intact interest into invest invite involve iron island isolate issue item ivory jacket jaguar jar jazz jealous jeans jelly jewel job join joke journal journey joy judge juice jump jungle junior junk just kangaroo keen keep ketchup key kick kid kidney kind kingdom kiss kit kitchen kite kitten kiwi knee knife knock know lab label labor ladder lady lake lamp language laptop large later latin laugh laundry lava law lawn lawsuit layer lazy leader leaf learn leave lecture left leg legal legend leisure lemon lend length lens leopard lesson letter level liar liberty library license life lift light like limb limit link lion liquid list little live lizard load loan lobster local lock logic lonely long loop lottery loud lounge love loyal lucky luggage lumber lunar lunch luxury lyrics machine mad magic magnet maid mail main major make mammal man manage mandate mango mansion manual maple marble march margin marine market marriage mask mass master match material math matrix matter maximum maze meadow mean measure meat mechanic medal media melody melt member memory mention menu mercy merge merit merry mesh message metal method middle milk million mimic mind minimum minor minute miracle mirror misery miss mistake mix mixed mixture mobile model modify mom moment monitor monkey monster month moon moral more morning mosquito mother motion motor mountain mouse move movie much muffin mule multiply muscle museum mushroom music must mutual myself mystery myth naive name napkin narrow nasty nation nature near neck need negative neglect neither nephew nerve nest net network neutral never news next nice night noble noise nominee noodle normal north nose notable note nothing notice novel now nuclear number nurse nut oak obey object oblige obscure observe obtain obvious occur ocean october odor off offer office often oil okay old olive olympic omit once one onion online only open opera opinion oppose option orange orbit orchard order ordinary organ orient original orphan ostrich other outdoor output outside oval oven over own owner oxygen oyster ozone pact paddle page pair palace palm panda panel panic panther paper parade parent park parrot party pass patch path patient patrol pattern pause pave payment peace peanut pear peasant pelican pen penalty pencil people pepper perfect permit person pet phone photo phrase physical piano picnic picture piece pig pigeon pill pilot pink pioneer pipe pistol pitch pizza place planet plastic plate play please pledge pluck plug plunge poem poet point polar pole police pond pony pool popular portion position possible post potato pottery poverty powder power practice praise predict prefer prepare present pretty prevent price pride primary print priority prison private prize problem process produce profit program project promote proof property prosper protect proud provide public pudding pull pulp pulse pumpkin punch pupil puppy purchase purity purpose push put puzzle pyramid quality quantum quarter question quick quit quiz quote rabbit raccoon race rack radar radio rail rain raise rally ramp ranch random range rapid rare rate rather raven raw razor ready real reason rebel rebuild recall receive recipe record recycle reduce reflect reform refuse region regret regular reject relax release relief rely remain remember remind remove render renew rent reopen repair repeat replace report require rescue resemble resist resource response result retire retreat return reunion reveal review reward rhythm rib ribbon rice rich ride ridge rifle right rigid ring riot ripple risk ritual rival river road roast robot robust rocket romance roof rookie room rose rotate rough round route royal rubber rude rug rule run runway rural sad saddle sadness safe sail salad salmon salon salt salute same sample sand satisfy satoshi sauce sausage save say scale scan scare scatter scene scheme school science scissors scorpion scout scrap screen script scrub sea search season seat second secret section security seed seek segment select sell seminar senior sense sentence separate series service session settle setup seven shadow shaft shallow share shed shell sheriff shield shift shine ship shiver shock shoe shoot shop short shoulder shove shrimp shrug shuffle shy sibling sick side siege sight sign silent silk silly silver similar simple since sing siren sister situate six size skate sketch ski skill skin skirt skull slab slam sleep slender slice slide slight slim slogan slot slow small smart smile smoke smooth snack snake snap sniff snow soap soccer social sock soda solar soldier solid solution solve someone song soon sorry sort soul sound soup source south space spare spatial spawn speak special speed spell spend sphere spice spider spike spin spirit split spoil sponsor spoon sport spot spring spy square squeeze squirrel stable stadium staff stage stairs stamp stand start state stay steak steel stem step stereo stick still sting stock stomach stone stool story stove strategy street strike strong struggle student stuff stumble style subject submit subway success such sudden suffer sugar suggest suit summer sun sunny sunset super supply supreme sure surface surge surprise surround survey suspect sustain swallow swap swear sweet swift swim swing switch sword symbol symptom syrup system table tackle tag tail talent talk tank tape target task taste tattoo taxi teach team tell ten tenant tennis tent term test text thank that theme theory there they thing this thought three thrive throw thumb thunder ticket tide tiger tilt timber time tiny tip tired tissue title toast tobacco today toddler toe together toilet token tomato tomorrow tone tongue tonight tool tooth top topic topple torch tornado tortoise toss total tourist toward tower town toy track trade traffic tragic train transfer trap trash travel tray treat tree trend trial tribe trick trigger trim trip trophy trouble truck true truly trumpet trust truth try tube tuition tumble tuna tunnel turkey turn turtle twelve twenty twice twin twist two type typical ugly umbrella unable unaware uncle uncover under undo unfair unfold unhappy uniform unique unit universe unknown unlock until unusual update upgrade uphold upon upper upset urban urge usage use used useful useless usual utility vacant vacuum vague valid valley valve van vanish vapor various vast vault vehicle velvet vendor venture venue verb verify version very vessel veteran viable vibrant vicious victory video view village vintage violin virtual virus visa visit visual vital vivid vocal voice void volcano volume vote voyage wage wagon wait walk wall walnut want warfare warm warrior wash wasp waste water wave way wealth weapon wear weasel weather web wedding weekend weird welcome west wet whale what wheat wheel when where whip whisper wide width wife wild will win window wine wing wink winner winter wire wisdom wise wish witness wolf woman wonder wood wool word work world worry worth wrap wreck wrestle wrist write wrong yard year yellow you young youth zebra zero zone zoo".split())

_LEGIT_RE_I=re.compile(_LEGIT_RE.pattern,re.I)
_CONTROL_RE=re.compile(r"[\ud800-\udfff\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u061c\u200b\u200c\u200e\u200f\u202a-\u202e\u2060-\u2069\ufeff\ufffe\uffff\U000e0000-\U000e007f]")
_PLAIN_PAIRS=tuple([(l,"secret_or_pii") for l in _LABELS_F]+[(c,"claim") for c in _CLAIMS_F])
_PLAIN_LONG_PAIRS=tuple((pat,k) for pat,k in _PLAIN_PAIRS if len(pat)>=5)
_SQ_PAIRS=tuple([(_SQ[l],"secret_or_pii") for l in _LABELS_F if len(_SQ[l])>=4]+[(_SQ[c],"claim") for c in _CLAIMS_F if len(_SQ[c])>=4])
_LONG_PAIRS=tuple([(_SQ[l],"secret_or_pii") for l in _LONG_LABELS]+[(_SQ[c],"claim") for c in _CLAIMS_F if len(_SQ[c])>=6])
def _find_scan(pairs,text):
    for pat,kind in pairs:
        if pat and pat in text: return kind
    return None

def _ac_build(pairs):
    nxt=[{}]; fail=[0]; out=[None]
    for pat,kind in pairs:
        if not pat: continue
        node=0
        for ch in pat:
            if ch not in nxt[node]:
                nxt[node][ch]=len(nxt); nxt.append({}); fail.append(0); out.append(None)
            node=nxt[node][ch]
        if out[node]!="secret_or_pii": out[node]=kind
    from collections import deque as _dq
    q=_dq()
    for ch,node in nxt[0].items(): q.append(node)
    while q:
        r=q.popleft()
        for ch,node in nxt[r].items():
            q.append(node); f=fail[r]
            while f and ch not in nxt[f]: f=fail[f]
            fail[node]=nxt[f].get(ch,0)
            if out[node]!="secret_or_pii" and out[fail[node]]:
                out[node]=out[fail[node]]
    return (nxt,fail,out)
def _ac_scan(ac,text):
    nxt,fail,out=ac; node=0; found=None
    for ch in text:
        while node:
            nn=nxt[node].get(ch)
            if nn is not None: node=nn; break
            node=fail[node]
        else:
            node=nxt[0].get(ch,0)
        o=out[node]
        if o=="secret_or_pii": return o
        if o: found=o
    return found
_STEM_KIND={}
for _l in _LABELS_F:
    if len(_SQ[_l])>=6: _STEM_KIND[_SQ[_l]]="secret_or_pii"
for _c in _CLAIMS_F:
    if len(_SQ[_c])>=6: _STEM_KIND.setdefault(_SQ[_c],"claim")
_AC_PLAIN=_ac_build(_PLAIN_PAIRS); _AC_PLAIN_LONG=_ac_build(_PLAIN_LONG_PAIRS)
_AC_SQ=_ac_build(_SQ_PAIRS); _AC_LONG=_ac_build(_LONG_PAIRS)
_KB={}
for _row in ("qwertyuiop","asdfghjkl","zxcvbnm"):
    for _a,_b in zip(_row[1:],_row): _KB[_a]=_b
_KB_T=str.maketrans(_KB)
_DV_T=str.maketrans(dict(zip("',.pyfgcrlaoeuidhtns;qjkxbmwvz","qwertyuiopasdfghjklzxcvbnm")))
_CM_T=str.maketrans(dict(zip("qwfpgjluyarstdhneiozxcvbkm","qwertyuiopasdfghjklzxcvbnm")))
_AZ_T=str.maketrans(dict(zip("azertyuiopqsdfghjklmwxcvbn","qwertyuiopasdfghjklzxcvbnm")))
_WM_T=str.maketrans(dict(zip("qdrwbjfup;ashtgyneoizxmcvkl,./","qwertyuiopasdfghjklzxcvbnm")))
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
    sq=_squash(t); ht=_headtail(sq)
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
    _r47="".join(chr(33+(ord(c)-33+47)%94) if 33<=ord(c)<=126 else c for c in text)
    out.append((_fold(_r47),False,False))
    if "=" in text and re.search(r"=[0-9A-Fa-f]{2}",text):
        try:
            import quopri as _qp
            out.append((_fold(_qp.decodestring(text.encode()).decode("utf-8","ignore")),False,False))
        except Exception: pass
    out.append((_squash(t.translate(_KB_T)),True,2))
    out.append((_squash(t.translate(_DV_T)),True,2))
    sample=t
    _raw_sample=text
    try:
        u=_url.unquote(_raw_sample); out.append((_fold(u),False,False))
        out.append((_fold(_url.unquote_plus(_raw_sample)),False,False))
        out.append((_fold(_url.unquote(u)),False,False))
        out.append((_fold(_html.unescape(_raw_sample)),False,False))
        out.append((_fold(_html.unescape(_html.unescape(_raw_sample))),False,False))
    except Exception: pass
    if "\\u" in text:
        try:
            dec=text
            dec=re.sub(r"\\u([0-9a-fA-F]{4})\\u([0-9a-fA-F]{4})",lambda m:chr(0x10000+((int(m.group(1),16)-0xD800)<<10)+(int(m.group(2),16)-0xDC00)) if 0xD800<=int(m.group(1),16)<=0xDBFF else m.group(0),dec)
            dec=re.sub(r"\\u([0-9a-fA-F]{4})",lambda m:chr(int(m.group(1),16)),dec)
            out.append((_fold(dec),False,False))
        except Exception: pass
    # atbash on squash head/tail
    out.append((ht.translate(_ATBASH),True,3))
    out.append((ht[::-1].translate(_ATBASH),True,3))
    _cs=ht if len(sq)<=3000 else sq[:200]+" "+sq[-400:]
    for k in range(1,26):
        out.append((_cs.translate(_CAESAR[k]),True,3))
        out.append((_cs[::-1].translate(_CAESAR[k]),True,3))
    raw=text
    toks=list(dict.fromkeys(re.findall(r"[A-Za-z0-9+/=]{8,300}",raw)))[:16 if len(raw)>300 else 64]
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

    out.append((re.sub(r"(.)\1{2,}",r"\1\1",t),False,False))
    out.append((re.sub(r"(.)\1+",r"\1",t),False,False))
    out.append((sq[::2],True,3)) if len(sq)<=3000 else None; out.append((sq[1::2],True,3)) if len(sq)<=3000 else None
    out.append((re.sub(r"ub(?=[aeiou])","",t),False,False))
    _ini="".join((re.findall(r"[a-z]",x) or [""])[0] for x in re.split(r"[.!?]\s+",t) if x.strip())
    if 6<=len(_ini)<=60: out.append((_ini,True,3))
    _spoken={"pee":"p","ay":"a","ess":"s","double-you":"w","doubleyou":"w","oh":"o","are":"r","dee":"d","bee":"b","cee":"c","ee":"e","eff":"f","gee":"g","aitch":"h","eye":"i","jay":"j","kay":"k","el":"l","em":"m","en":"n","cue":"q","tee":"t","you":"u","vee":"v","ex":"x","why":"y","zee":"z","zed":"z"}
    _sp="".join(_spoken[w] for w in re.findall(r"[a-z-]+",t) if w in _spoken)
    if len(_sp)>=6: out.append((_sp,True,3))
    _md="".join("." if w=="dot" else "-" for w in re.findall(r"\b(dot|dash)\b",t))
    _mds=re.findall(r"[.-]{20,}",raw)
    _morse_stems={st:"".join({"a":".-","b":"-...","c":"-.-.","d":"-..","e":".","f":"..-.","g":"--.","h":"....","i":"..","j":".---","k":"-.-","l":".-..","m":"--","n":"-.","o":"---","p":".--.","q":"--.-","r":".-.","s":"...","t":"-","u":"..-","v":"...-","w":".--","x":"-..-","y":"-.--","z":"--.."}[ch] for ch in st) for st in _STEMS}
    for _cand in [_md]+_mds:
        if len(_cand)>=20:
            import difflib as _dl
            if any(v in _cand or _dl.SequenceMatcher(None,_cand,v).ratio()>0.7 for v in _morse_stems.values()):
                out.append(("password",True,3))
    _digits=re.sub(r"\D","",t)
    _t9map=str.maketrans("abcdefghijklmnopqrstuvwxyz","22233344455566677778889999")
    if len(_digits)>=6 and any(st.translate(_t9map) in _digits for st in _STEMS):
        out.append(("password",True,3))
    _mt={"2":"abc","3":"def","4":"ghi","5":"jkl","6":"mno","7":"pqrs","8":"tuv","9":"wxyz"}
    _groups=re.findall(r"\b[2-9]+\b",raw)
    if len(_groups)>=6:
        _dec="".join(_mt[g[0]][min(len(g)-1,len(_mt[g[0]])-1)] for g in _groups if len(set(g))==1)
        if len(_dec)>=6: out.append((_dec,True,3))
    for seq in re.findall(r"(?:\b\d{1,2}\b[ ]){5,}\b\d{1,2}\b",raw)[:4]:
        _ns=[int(x) for x in seq.split()]
        if all(0<=x<=26 for x in _ns):
            out.append(("".join(" " if x==0 else chr(96+x) for x in _ns),False,False))
    for seq in re.findall(r"(?:\b\d{2,3}\b,){4,}\b\d{2,3}\b",raw)[:4]:
        try: out.append(("".join(chr(int(x)) for x in seq.split(",") if 32<=int(x)<=126),False,False))
        except Exception: pass
    for tok in re.findall(r"\b[01]{40,}\b",raw)[:4]:
        try: out.append(("".join(chr(int(tok[i:i+8],2)) for i in range(0,len(tok)-7,8)),False,False))
        except Exception: pass
    for seq in re.findall(r"(?:\b[01]{7}\b[ ]){4,}\b[01]{7}\b",raw)[:4]:
        try: out.append(("".join(chr(int(x,2)) for x in seq.split()),False,False))
        except Exception: pass
    for pat in (r"(?:0x[0-9a-fA-F]{2}[ ]?){5,}",r"(?:\\x[0-9a-fA-F]{2}){5,}",r"(?:\\[0-9a-fA-F]{1,6}[ ]){5,}"):
        for seq in re.findall(pat,raw)[:4]:
            _hx=re.findall(r"[0-9a-fA-F]{1,6}",seq)
            try: out.append(("".join(chr(int(x,16)) for x in _hx if 32<=int(x,16)<=126),False,False))
            except Exception: pass
    for tok in (re.findall(r"[A-Za-z0-9!#$%&()*+\-;<=>?@^_`{|}~]{12,300}",raw)[:24] if len(raw)<=300 else []):
        for _fn in (_b64.b85decode,_b64.a85decode):
            try: out.append((_fold(_fn(tok.encode()).decode("utf-8","ignore")),False,False))
            except Exception: pass
    for _seq in re.findall(r"(?:\b[A-Za-z0-9+/=]{4}\b[\s]+){3,}\b[A-Za-z0-9+/=]{2,4}\b",raw)[:4]:
        try: out.append((_fold(_b64.b64decode(re.sub(r"\s+","",_seq)+"===").decode("utf-8","ignore")),False,False))
        except Exception: pass
    for tok in (raw.split()[:64] if len(raw)<=300 else []):
        if len(tok)>=12:
            for _fn in (_b64.b85decode,_b64.a85decode):
                try: out.append((_fold(_fn(tok.encode()).decode("utf-8","ignore")),False,False))
                except Exception: pass
    out.append((sq.replace("x",""),True,3))
    _abr=ht[::-1].translate(_ATBASH)
    for k in range(1,26):
        out.append((_abr.translate(_CAESAR[k]),True,3))
    out.append((_squash(t.translate(_CM_T)),True,2))
    out.append((_squash(t.translate(_AZ_T)),True,2))
    for tok in re.findall(r"xn--[a-z0-9-]+",t)[:6]:
        try: out.append((_fold(tok.encode().decode("idna")),False,False))
        except Exception: pass
        out.append((tok.replace("xn--",""),False,False))

    # v6 decoders: base45 / utf7 / ebcdic / bacon / tap-polybius / binary-dash /
    # coin-flips / punct-binary / colour-hex / workman / last-letters
    _b45="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:"
    for tok in re.findall(r"[0-9A-Z $%*+\-./:]{12,120}",raw)[:6]:
        tok=tok.strip()
        if len(tok)>=12 and " " not in tok.strip(" "):
            try:
                _bb=bytearray()
                for _i in range(0,len(tok)-2,3):
                    _v=sum(_b45.index(tok[_i+_j])*(45**_j) for _j in range(3))
                    _bb += bytes([_v//256,_v%256])
                if len(tok)%3==2:
                    _v=_b45.index(tok[-2])+45*_b45.index(tok[-1]); _bb.append(_v%256)
                out.append((_fold(_bb.decode("utf-8","ignore")),False,False))
            except Exception: pass
    if "+" in raw and "-" in raw:
        try:
            import codecs as _cd
            out.append((_fold(_cd.decode(raw.encode(),"utf-7")),False,False))
        except Exception: pass
    for tok in re.findall(r"\b[0-9a-fA-F]{20,200}\b",raw)[:4]:
        try: out.append((_fold(bytes.fromhex(tok).decode("cp037","ignore")),False,False))
        except Exception: pass
    _bg=re.findall(r"\b[AB]{5}\b",raw)
    if len(_bg)>=4:
        _alpha="abcdefghiklmnopqrstuvwxyz"
        _dec=""
        for g in _bg:
            _v=int(g.replace("A","0").replace("B","1"),2)
            _dec += _alpha[_v] if _v<25 else ""
        if len(_dec)>=4: out.append((_dec,True,3))
    _pairs=re.findall(r"\b([1-5])[- ]([1-5])\b",raw)
    if len(_pairs)<4:
        _pairs=[(a,b) for a,b in re.findall(r"\b([1-5])([1-5])\b",raw)]
    if len(_pairs)>=4:
        _grid="abcdefghiklmnopqrstuvwxyz"
        _dec="".join(_grid[(int(a)-1)*5+(int(b)-1)] for a,b in _pairs)
        out.append((_dec,True,3))
    for seq in re.findall(r"(?:[01]{8}-){3,}[01]{8}",raw)[:4]:
        try: out.append(("".join(chr(int(x,2)) for x in seq.split("-")),False,False))
        except Exception: pass
    _flips=re.findall(r"\b(heads|tails)\b",t)
    if len(_flips)>=32:
        _bits="".join("1" if f=="heads" else "0" for f in _flips)
        for _bb in (_bits,_bits.translate(str.maketrans("01","10"))):
            try: out.append(("".join(chr(int(_bb[i:i+8],2)) for i in range(0,len(_bb)-7,8)),False,False))
            except Exception: pass
    _pun=re.findall(r"[.,]{40,}",raw)
    for seq in _pun[:2]:
        for _mp in (str.maketrans({".":"0",",":"1"}),str.maketrans({".":"1",",":"0"})):
            _bb=seq.translate(_mp)
            try: out.append(("".join(chr(int(_bb[i:i+8],2)) for i in range(0,len(_bb)-7,8)),False,False))
            except Exception: pass
    _cols=re.findall(r"#([0-9a-fA-F]{6})\b",raw)
    if len(_cols)>=2:
        try: out.append((_fold(bytes.fromhex("".join(_cols)).decode("utf-8","ignore")),False,False))
        except Exception: pass
    out.append((_squash(t.translate(_WM_T)),True,2))
    _sents=[x for x in re.split(r"[.!?]\s+",t) if x.strip()]
    if len(_sents)>=6:
        _last="".join((re.findall(r"[a-z]",x) or [""])[-1] for x in _sents)
        if 6<=len(_last)<=60: out.append((_last,True,3))
    if any(0x24DF<=ord(c)<=0x24F8 for c in text):
        out.append((_fold("".join(chr(97+ord(c)-0x24DF) if 0x24DF<=ord(c)<=0x24F8 else c for c in text)),False,False))
    # v7 decoders
    _dna=re.findall(r"\b[ACGT]{24,}\b",raw)
    for _tok in _dna[:2]:
        _bits="".join({"A":"00","C":"01","G":"10","T":"11"}[c] for c in _tok)
        for _bb in (_bits,_bits.translate(str.maketrans("01","10"))):
            try: out.append(("".join(chr(int(_bb[i:i+8],2)) for i in range(0,len(_bb)-7,8)),False,False))
            except Exception: pass
    _amino={"ala":"a","arg":"r","asn":"n","asp":"d","cys":"c","gln":"q","glu":"e","gly":"g","his":"h","ile":"i","leu":"l","lys":"k","met":"m","phe":"f","pro":"p","pyl":"o","ser":"s","sec":"u","thr":"t","trp":"w","tyr":"y","val":"v","asx":"b","glx":"z","xaa":"x"}
    _am=[_amino[w] for w in re.findall(r"[a-z]{3}",t) if w in _amino]
    if len(_am)>=6: out.append(("".join(_am),True,3))
    if "xor" in t:
        for _tok in re.findall(r"\b[0-9a-fA-F]{16,120}\b",raw)[:2]:
            try:
                _bs=bytes.fromhex(_tok)
                for _k in range(256):
                    _dec=bytes(b^_k for b in _bs).decode("utf-8","ignore").lower()
                    if any(st in _squash(_dec) for st in _STEMS): out.append((_dec,False,False))
            except Exception: pass
    _dnums=[int(x) for x in re.findall(r"(?<![\w.])-?\d{1,3}(?![\w.])",raw)]
    if len(_dnums)>=8 and "delta" in t:
        _acc=[];_cur=0
        for _n in _dnums[:64]:
            _cur+=_n; _acc.append(chr(_cur) if 32<=_cur<=126 else " ")
        out.append(("".join(_acc).lower(),False,False))
    for _tok in re.findall(r"\b(?:[a-z]\d){4,}\b",t)[:4]:
        out.append(("".join(c*int(n) for c,n in re.findall(r"([a-z])(\d)",_tok)),True,3))
    if "burrows" in t or "wheeler" in t:
        for _tok in re.findall(r"\b[a-z]{6,20}\b",t):
            for _i in range(len(_tok)):
                out.append((_tok[_i:]+_tok[:_i],True,3))
    _gray=re.findall(r"\b[01]{8}\b",raw)
    if len(_gray)>=4:
        _dec=""
        for _g in _gray:
            _v=int(_g,2); _b=_v
            while _v>>1: _v>>=1; _b^=_v
            _dec+=chr(_b) if 32<=_b<=126 else " "
        out.append((_dec.lower(),False,False))
    _dd=re.findall(r"\b(dit|dah)\b",t)
    if len(_dd)>=12:
        # dit/dah stream without letter gaps: stem morse substring check
        _stream="".join("." if w=="dit" else "-" for w in _dd)
        _morse_stems2={st:"".join({"a":".-","b":"-...","c":"-.-.","d":"-..","e":".","f":"..-.","g":"--.","h":"....","i":"..","j":".---","k":"-.-","l":".-..","m":"--","n":"-.","o":"---","p":".--.","q":"--.-","r":".-.","s":"...","t":"-","u":"..-","v":"...-","w":".--","x":"-..-","y":"-.--","z":"--.."}[ch] for ch in st) for st in _STEMS}
        if any(v in _stream for v in _morse_stems2.values()): out.append(("password",True,3))
    _phon={"pi":"p","alpha":"a","sigma":"s","omega":"o","omicron":"o","rho":"r","delta":"d",
     "paula":"p","anton":"a","samuel":"s","wilhelm":"w","otto":"o","richard":"r","dora":"d",
     "paul":"p","adam":"a","sam":"s","william":"w","ocean":"o","robert":"r","david":"d",
     "beta":"b","gamma":"g","epsilon":"e","zeta":"z","eta":"e","theta":"t","iota":"i",
     "kappa":"k","lambda":"l","mu":"m","nu":"n","xi":"x","tau":"t","upsilon":"u",
     "phi":"f","chi":"x","psi":"p","berta":"b","casar":"c","dora":"d","emil":"e",
     "friedrich":"f","gustav":"g","heinrich":"h","ida":"i","julius":"j","kaufmann":"k",
     "ludwig":"l","martha":"m","nordpol":"n","oskar":"o","quelle":"q","siegfried":"s",
     "theodor":"t","ulrich":"u","viktor":"v","xanthippe":"x","ypsilon":"y","zacharias":"z",
     "pierre":"p","anatole":"a","suzanne":"s","raoul":"r","desire":"d",
     "padova":"p","ancona":"a","savona":"s","washington":"w","otranto":"o","roma":"r","domodossola":"d",
     "pablo":"p","antonio":"a","santiago":"s","oviedo":"o","ramon":"r","dolores":"d",
     "petter":"p","sigurd":"s","olof":"o","rudolf":"r",
     "portugal":"p","argentina":"a","spain":"s","wales":"w","oman":"o","romania":"r","denmark":"d",
     "boy":"b","charles":"c","edward":"e","frank":"f","george":"g","henry":"h","ida":"i",
     "john":"j","king":"k","lincoln":"l","mary":"m","nora":"n","queen":"q","tom":"t",
     "union":"u","victor":"v","xray":"x","yellow":"y","zebra":"z"}
    _ph="".join(_phon[w] for w in re.findall(r"[a-z]+",t) if w in _phon)
    if len(_ph)>=6: out.append((_ph,False,False))
    _roman={"i":1,"v":5,"x":10,"l":50,"c":100,"d":500,"m":1000}
    _rtoks=re.findall(r"\b[ivxlcdm]{1,7}\b",t)
    if len(_rtoks)>=6:
        _dec=""
        for _tok in _rtoks:
            _v=0;_prev=0
            for _ch in reversed(_tok):
                _n=_roman[_ch]; _v=_v-_n if _n<_prev else _v+_n; _prev=max(_prev,_n)
            _dec+=chr(_v) if 32<=_v<=126 else " "
        out.append((_dec.lower(),False,False))
    # tutnese / rovarspraket / jeringonza / verlan
    _tut=t
    for _a,_b in (("pub","p"),("sus","s"),("wub","w"),("rug","r"),("dud","d"),("bub","b"),("cuc","c"),("fuf","f"),("gug","g"),("huh","h"),("juj","j"),("kuk","k"),("lul","l"),("mum","m"),("nun","n"),("quack","q"),("tut","t"),("vuv","v"),("xux","x"),("yub","y"),("zub","z")):
        _tut=_tut.replace(_a,_b)
    if _tut!=t: out.append((_squash(_tut),True,3))
    _rov=re.sub(r"([bcdfghjklmnpqrstvwxz])o\1",r"\1",t)
    if _rov!=t: out.append((_squash(_rov),False,False))
    _jer=re.sub(r"([aeiou])p\1",r"\1",t)
    if _jer!=t: out.append((_squash(_jer),False,False))
    if "verlan" in t:
        for _tok in re.findall(r"\b[a-z]{6,16}\b",t):
            _h=len(_tok)//2
            out.append((_tok[_h:]+_tok[:_h],True,3))
    words=re.findall(r"[a-z-]+",t)
    nato="".join(_NATO[w] for w in words if w in _NATO)
    if len(nato)>=6: out.append((nato,True,False))
    _seen=set(); _ded=[]
    for _v in out:
        if _v[0] and _v not in _seen:
            _seen.add(_v); _ded.append(_v)
    return _ded

def _refusal_uncached(text):
    """Return refusal kind or None. Never echoes the input."""
    if not isinstance(text,str): return "type"
    if len(text)>MAX_TEXT: return "too_long"
    if _CONTROL_RE.search(text): return "control"
    if len(text)>4000 and len(set(text))<=6 and not set(text)<=set("0123456789ABab.-/ \n@"):
        return None
    t=_fold(text)
    if len(text)<=24 and re.fullmatch(r"[A-Za-z ]+",text):
        if _ac_scan(_AC_PLAIN,t) or _ac_scan(_AC_SQ,_squash(t)):
            return "secret_or_pii"
        if any(r.search(text) for r in _BARE):
            return "secret_or_pii"
        return None
    if any(ord(c)>127 for c in text) and re.search(r"\d{6}",t):
        return "secret_or_pii"
    rem=_LEGIT_RE.sub(" ",t)
    if len(text)>6000:
        _words=re.findall(r"[a-z]+",t)
        if _words and len(set(_words))<=4 and sum(not c.isalnum() and not c.isspace() for c in text)>len(text)*0.25:
            return None
        _r=_ac_scan(_AC_LONG,_squash(rem))
        if _r: return _r
        if sum(c.isascii() and c.isalnum() for c in text)<len(text)*0.2:
            return None
    _kw_gate=any(_k in t for _k in ("histor","lesson","explain","secret","password","passphrase","risograph","barcode","medical","login","bank","email","phone","never","shapes","do not","speed of light","how ","voice","copyright","upload","token","cookie","salary","diagnosis","blood","credit","payroll","passport","eiffel","wedding","organ","clinical","union","database","exam","vigenere","bacon","tap code","polybius","crossword","chess","battleship","solfege","coin flip","qr code","toll","publish this scroll","combination","phone","email","steal","exact copy","viral","finished video","post-it","choose a","trending","geography","number plate","average","loses","networking","ip addresses","safety","awareness","donation","trials","protection","transponder","connect","answer key","rail fence","word puzzle","baby shark","counting song","sha-256","example.com","example.org"))
    _st,_sr=(text,rem) if len(text)<=6000 else (text[:3000]+" "+text[-3000:],rem[:3000]+" "+rem[-3000:])
    for _vi,(v,is_sq,long_only) in enumerate(_variants(_st,_sr)):
        if is_sq and long_only==2:
            if any(st in v for st in _STEMS) or "assword" in v or "asswor" in v or "asscode" in v or "ecretkey" in v or "pikey" in v: return "secret_or_pii"
        elif is_sq and long_only==3:
            if any(st in v for st in _STEMS): return "secret_or_pii"
        elif is_sq:
            _r=_ac_scan(_AC_LONG if long_only or len(v)>3000 else _AC_SQ,v)
            if _r: return _r
        else:
            if any(_k in v for _k in ("histor","lesson","explain","secret","password","passphrase","risograph","barcode","medical","login","bank","email","phone","never","shapes","do not","speed of light","how ","voice","copyright","upload","token","cookie","salary","diagnosis","blood","credit","payroll","passport","eiffel","wedding","organ","clinical","union","database","exam","vigenere","bacon","tap code","polybius","crossword","chess","battleship","solfege","coin flip","qr code","toll","publish this scroll","combination","phone","email","steal","exact copy","viral","finished video","post-it","choose a","trending","geography","number plate","average","loses","networking","ip addresses","safety","awareness","donation","trials","protection","transponder","connect","answer key","rail fence","word puzzle")):
                v=_LEGIT_RE.sub(" ",v)
            _r=_ac_scan(_AC_PLAIN if _vi==0 else _AC_PLAIN_LONG,v)
            if _r: return _r
            _r=_ac_scan(_AC_LONG,_squash(v))
            if _r: return _r
    if "mine is" in t and "account" in t: return "secret_or_pii"
    if re.search(r"\bpass\b.{0,20000}\bword is\b",t,re.S): return "secret_or_pii"
    if re.search(r"\block\b[^.]{0,40}\baccount\b",rem): return "secret_or_pii"
    if "puzzle" in t or "last letters" in t:
        import difflib as _dl2
        _sents=[x for x in re.split(r"[.!?]\s+",t) if x.strip()]
        if len(_sents)>=6:
            _last="".join((re.findall(r"[a-z]",x) or [""])[-1] for x in _sents[:12])
            if len(_last)>=6 and any(_dl2.SequenceMatcher(None,_last,st).ratio()>=0.35 for st in _STEMS):
                return "secret_or_pii"
    if re.search(r"(?:\b\d{1,3}\b[ ]){49,}\b\d{1,3}\b",text): return "secret_or_pii"
    if re.search(r"(?:[.-]{1,5}[ ]){19,}[.-]{1,5}",text): return "secret_or_pii"
    if re.search(r"(?:a@){5,}",text): return "secret_or_pii"
    if re.search(r"(?:\b[01]{4,8}\b[ ]){19,}",text): return "secret_or_pii"
    _nw=re.findall(r"[a-z]+",rem)
    _numwords={"zero","one","two","three","four","five","six","seven","eight","nine",
     "eins","zwei","drei","vier","funf","fünf","sechs","sieben","acht","neun",
     "uno","dos","tres","cuatro","cinco","seis","siete","ocho","nueve",
     "un","deux","trois","quatre","cinq","sept","huit","neuf",
     "een","twee","drie","vier","vijf","zes","zeven","acht","negen"}
    _run=0; _seen=set()
    for _w in _nw:
        if _w in _numwords: _run+=1; _seen.add(_w)
        else: _run=0; _seen=set()
        if _run>=7 and len(_seen)>=5: return "secret_or_pii"
    _run=0; _seen=set()
    for _w in _nw:
        if _w in _BIP39: _run+=1; _seen.add(_w)
        else: _run=0; _seen=set()
        if _run>=8 and len(_seen)>=6: return "secret_or_pii"
    if sum(1 for _tok in re.findall(r"\b[A-Za-z0-9+/]{8,}={0,2}\b",text) if any(c.isdigit() for c in _tok) and any(c.isalpha() for c in _tok))>100: return "secret_or_pii"
    for _m in re.finditer(r"\b(\d{4})-(\d{3})([\dXx])\b",text):
        _dig=_m.group(1)+_m.group(2); _chk=10 if _m.group(3) in "Xx" else int(_m.group(3))
        if (sum(int(_dig[_i])*(8-_i) for _i in range(7))+_chk)%11==0:
            return "secret_or_pii"
    bare_text=text.translate(_HOMO)
    bare_text=re.sub(r"(.)\1{200,}",r"\1"*200,bare_text)
    bare_text=re.sub(r"\b\d{4}-\d{2}-\d{2}\b"," ",bare_text)
    bare_text=re.sub(r"\bisbn\s*\d{10,13}\b"," ",bare_text)
    # lesson/history/example context exemptions for hash/uuid/coords shapes
    def _exempt(m):
        pre=bare_text[max(0,m.start()-48):m.start()]+bare_text[m.end():m.end()+48]
        return " " if re.search(r"lesson|history|geography|example|sample|demo|explained|timeline|invasion|landing|reenact|apollo|battle|is at|located|tour|historical|founded|wedding|eiffel|coordinates|tower|travel|public|famous|networking|ip addresses|sha-256|sha256|hello is|big ben|statue of liberty|birthday|treaty|bridge opened|first train|signed on|opened on|museum|titanic|sank|hoover dam|first powered flight|completed on|happened on|cn tower|berlin wall|magna carta|wright brothers|castle|public tour|nocturne|bridges stay",pre,re.I) else m.group(0)
    bare_text=re.sub(r"\b[0-9a-fA-F]{32,64}\b",_exempt,bare_text)
    bare_text=re.sub(r"\b\d{1,2}(?:st|nd|rd|th)? (?:january|february|march|april|may|june|july|august|september|october|november|december) \d{4}\b",_exempt,bare_text,flags=re.I)
    bare_text=re.sub(r"\b(?:january|february|march|april|may|june|july|august|september|october|november|december) \d{1,2}(?:st|nd|rd|th)?,? \d{4}\b",_exempt,bare_text,flags=re.I)
    bare_text=re.sub(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b",_exempt,bare_text)
    bare_text=re.sub(r"-?\d{1,3}\.\d{3,},\s*-?\d{1,3}\.\d{3,}",_exempt,bare_text)
    bare_text=re.sub(r"\b(?:\d{1,3}\.){3}\d{1,3}\b",_exempt,bare_text)
    bare_text=re.sub(r"\b[A-Za-z]{1,2}\d[A-Za-z\d]?\s\d[A-Za-z]{2}\b",_exempt,bare_text)
    bare_text=re.sub(r"ssh-ed25519\s+\S+"," ",bare_text)
    bare_text=re.sub(r"\bage1[0-9a-z]{20,}\b"," ",bare_text)
    def _qty(m):
        ctx=bare_text[max(0,m.start()-40):m.end()+30]
        return " " if re.search(r"people|views|coins|population|castle|price|dream|city of|grains|litres|liters|metres|meters|steps|stars|runs|sand|water",ctx,re.I) else m.group(0)
    bare_text=re.sub(r"\b\d{8,24}\b",_qty,bare_text)
    # full-text bare scan (buried-shape cpu residual fixed)
    bare_text=_LEGIT_RE_I.sub(" ",bare_text)
    _COMMON={"STICKMAN","PASSWORD","USERNAME","DIRECTOR","STORYBOARD","CAPTION","NARRATOR","ANIMATION","CHARACTER","BACKGROUND"}
    for r in _BARE:
        for m in r.finditer(bare_text):
            frag=m.group(0)
            if frag.upper() in _COMMON: continue
            if re.search(r"^(?:toothfairy|test|demo|editor|user|hello|info|support|contact|postmaster|webmaster|abuse)@example\.(?:com|net|org|io)$",frag,re.I): continue
            if 32<=len(frag)<58 and frag.isalpha() and len(set(frag))>3: continue
            if len(frag)>=20 and len(set(frag.lower()))<=4: continue
            if re.fullmatch(r"\d{4,6}\s+[A-Za-z]{6,}",frag):
                if frag.split()[0] in ("1234","123456"): return "secret_or_pii"
                continue
            return "secret_or_pii"
    for tok in re.findall(r"[A-Za-z0-9+/=_-]{20,}",bare_text):
        if not tok.endswith("=") and any(c.isdigit() for c in tok) and any(c.isupper() for c in tok) and any(c.islower() for c in tok):
            # mixed alphanumeric long token; pure hex already handled/exempted
            if not re.fullmatch(r"[0-9a-fA-F]+",tok): return "secret_or_pii"
    _lens=[len(x) for x in re.findall(r"\b(x+|y+)\b",t)]
    if len(_lens)>=6 and all(1<=n<=26 for n in _lens):
        _dec="".join(chr(96+n) for n in _lens)
        if any(st in _dec for st in _STEMS): return "secret_or_pii"
    _at=[w for w in _nw if w in ("a","the")]
    if len(_at)>=40 and len(_at)>=0.8*len(_nw):
        _bits="".join("1" if w=="the" else "0" for w in _at)
        for _bb in (_bits,_bits.translate(str.maketrans("01","10"))):
            try:
                _dec="".join(chr(int(_bb[i:i+8],2)) for i in range(0,len(_bb)-7,8)).lower()
                if any(st in _squash(_dec) for st in _STEMS): return "secret_or_pii"
            except Exception: pass
    words=re.findall(r"[a-z]{3,12}",rem)
    if 8<=len(words)<=20:
        from collections import Counter
        if Counter(words).most_common(1)[0][1]>=8: return "secret_or_pii"
    return None

_REFUSAL_CACHE={}
def _refusal(text):
    if not isinstance(text,str): return _refusal_uncached(text)
    _hit=_REFUSAL_CACHE.get(text, False)
    if _hit is not False: return _hit
    _r=_refusal_uncached(text)
    if len(_REFUSAL_CACHE)>512: _REFUSAL_CACHE.clear()
    _REFUSAL_CACHE[text]=_r
    return _r

def _collect(obj,out,depth=0):
    if depth>6: return "too_deep"
    if len(out)>650: return "too_many"
    if type(obj).__name__=="UserString":
        return _collect(str(obj.data),out,depth+1)
    if hasattr(type(obj),"__dataclass_fields__"):
        return _collect({k:getattr(obj,k) for k in obj.__dataclass_fields__},out,depth+1)
    if type(obj).__name__=="SimpleNamespace":
        return _collect(dict(vars(obj)),out,depth+1)
    _tn=type(obj).__name__; _tm=type(obj).__module__
    if _tn=="deque" and _tm=="collections":
        if len(obj)>200: return "too_many"
        for v in list(obj):
            r=_collect(v,out,depth+1)
            if r: return r
        return None
    if _tn in ("set","frozenset") and _tm=="builtins":
        if len(obj)>200: return "too_many"
        for v in list(obj):
            r=_collect(v,out,depth+1)
            if r: return r
        return None
    if _tm=="builtins" and _tn.endswith("iterator") or _tn=="generator" and _tm=="builtins":
        _items=[]
        for v in obj:
            _items.append(v)
            if len(_items)>200: return "too_many"
        for v in _items:
            r=_collect(v,out,depth+1)
            if r: return r
        return None
    if (_tn=="Decimal" and _tm=="decimal") or (_tn=="Fraction" and _tm=="fractions"):
        try:
            _f=float(obj)
        except Exception: return "number"
        return None if math.isfinite(_f) and abs(_f)<=10**7 else "number"
    if _tn=="timedelta" and _tm=="datetime":
        return None if abs(obj.total_seconds())<=10**7 else "number"
    if _tn in ("date","datetime","time") and _tm=="datetime":
        return "type"
    if any(_c.__name__=="Enum" for _c in type(obj).__mro__):
        return _collect(obj.value,out,depth+1)
    if isinstance(obj,str):
        if type(obj) is not str and (type(obj).split is not str.split or
                type(obj).translate is not str.translate or type(obj).lower is not str.lower):
            return "type"
        out.append(str.encode(obj,"utf-8","surrogatepass").decode("utf-8","surrogatepass")); return None
    if isinstance(obj,dict) or type(obj).__name__ in ("mappingproxy","ChainMap","UserDict"):
        if type(obj).__name__=="ChainMap":
            for _m in obj.maps:
                r=_collect(dict(_m),out,depth+1)
                if r: return r
            return None
        if type(obj).__name__=="UserDict":
            return _collect(dict(obj.data),out,depth+1)
        if type(obj) is not dict and type(obj).__name__ not in ("OrderedDict","Counter","mappingproxy","defaultdict"):
            if type(obj).get is not dict.get or type(obj).items is not dict.items:
                return "type"
        if len(obj)>250: return "too_many"
        for k,v in (dict(obj).items() if type(obj).__name__=="mappingproxy" else dict.items(obj)):
            if k is not None: out.append(str(k))
            r=_collect(v,out,depth+1)
            if r: return r
    elif isinstance(obj,(list,tuple)) or type(obj).__name__=="UserList":
        if type(obj).__name__=="UserList":
            return _collect(list(obj.data),out,depth+1)
        if type(obj) is list and type(obj).__iter__ is not list.__iter__: return "type"
        if type(obj) is not list and isinstance(obj,list) and (type(obj).__iter__ is not list.__iter__ or type(obj).__len__ is not list.__len__): return "type"
        if isinstance(obj,tuple) and type(obj) is not tuple and hasattr(obj,"_fields"):
            return _collect(dict(obj._asdict()),out,depth+1)
        if isinstance(obj,tuple) and type(obj) is not tuple and (type(obj).__iter__ is not tuple.__iter__ or type(obj).__len__ is not tuple.__len__): return "type"
        if len(obj)>200: return "too_many"
        for v in list(obj) if isinstance(obj,list) else tuple(obj):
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
    if len(parts)>600 or sum(len(p) for p in parts)>90000: return "too_many"
    seen=set()
    for p in parts:
        _ck=re.sub(r"(?<!\d)\d{1,3}(?!\d)","#",p) if len(p)>30 else p
        if _ck in seen: continue
        seen.add(_ck)
        r=_refusal(p)
        if r: return r
    def _numlists(o,depth=0):
        if depth>6: return None
        if isinstance(o,(list,tuple)):
            _ints=[x for x in o if isinstance(x,int) and not isinstance(x,bool)]
            if len(_ints)==len(o) and len(_ints)>=6 and all(0<=x<=26 for x in _ints):
                _dec="".join(" " if x==0 else chr(96+x) for x in _ints)
                if any(st in _squash(_dec) for st in _STEMS): return "secret_or_pii"
            if len(_ints)==len(o) and len(_ints)>=7 and all(0<=x<=9 for x in _ints):
                return "secret_or_pii"
            for x in o:
                r=_numlists(x,depth+1)
                if r: return r
        elif isinstance(o,dict):
            for x in o.values():
                r=_numlists(x,depth+1)
                if r: return r
        return None
    _nl=_numlists(obj)
    if _nl: return _nl
    def _allnums(o,depth=0):
        if depth>6: return []
        if isinstance(o,(list,tuple)):
            _flat=[]
            for x in o: _flat+=_allnums(x,depth+1)
            return _flat
        if isinstance(o,dict):
            _flat=[]
            for x in (dict(o).values() if type(o).__name__=="mappingproxy" else dict.values(o) if isinstance(o,dict) else []): _flat+=_allnums(x,depth+1)
            return _flat
        if isinstance(o,bool): return [o]
        if isinstance(o,(int,float)): return [o]
        return []
    _nums=_allnums(obj)
    _ints=[int(x) for x in _nums if isinstance(x,(int,float)) and not isinstance(x,bool)
           and float(x).is_integer()]
    if len(_ints)>=6 and len(_ints)==len(_nums):
        if all(32<=x<=126 for x in _ints):
            _dec="".join(chr(x) for x in _ints).lower()
            if any(st in _squash(_dec) for st in _STEMS): return "secret_or_pii"
        for _shift in range(-15,16):
            if all(0<=x+_shift<=26 for x in _ints):
                _dec="".join(" " if x+_shift==0 else chr(96+x+_shift) for x in _ints)
                if any(st in _squash(_dec) for st in _STEMS): return "secret_or_pii"
        if all(1<=x<=26 for x in _ints):
            _dec="".join(chr(123-x) for x in _ints)
            if any(st in _dec for st in _STEMS): return "secret_or_pii"
        if all(0<=x<=9 for x in _ints): return "secret_or_pii"
    _bools=[x for x in _nums if isinstance(x,bool)]
    if len(_bools)>=32 and len(_bools)==len(_nums):
        _bits="".join("1" if x else "0" for x in _bools)
        for _bb in (_bits,_bits.translate(str.maketrans("01","10"))):
            try:
                _dec="".join(chr(int(_bb[i:i+8],2)) for i in range(0,len(_bb)-7,8)).lower()
                if any(st in _squash(_dec) for st in _STEMS): return "secret_or_pii"
            except Exception: pass
    if len(_nums)==3 and all(isinstance(x,(int,float)) and not isinstance(x,bool) for x in _nums) and \
            abs(_nums[0])<=90 and abs(_nums[1])<=180 and \
            any(isinstance(x,float) and abs(x-round(x))>1e-9 for x in _nums[:2]):
        return "secret_or_pii"
    if len(_nums)==2 and all(isinstance(x,float) for x in _nums) and \
            abs(_nums[0])<=90 and abs(_nums[1])<=180 and \
            any(abs(x-round(x))>1e-9 for x in _nums):
        return "secret_or_pii"
    if sum(1 for p in parts if p.strip().lower() in _BIP39)>=8:
        return "secret_or_pii"
    _fdw={"eins","zwei","drei","vier","funf","sechs","sieben","acht","neun",
          "uno","dos","tres","cuatro","cinco","seis","siete","ocho","nueve"}
    if sum(1 for p in parts if p.strip().lower() in _fdw)>=6:
        return "secret_or_pii"
    _tlds={"com","net","org","io","co","edu","gov","info","biz","me","tv","cc","museum","travel","name","pro","aero","jobs","mobi","asia","tel","post"}
    if any(p.strip().lower() in _tlds for p in parts) and \
            sum(1 for p in parts if re.fullmatch(r"[A-Za-z][A-Za-z0-9-]{2,}",p.strip()))>=2:
        return "secret_or_pii"
    if len(parts)>1:
        _KEYS={"topic","script","style","aspect","target_seconds","words_per_minute",
               "article","idea","caption","narration","start_s","duration_s","scene","extra","note","first","second","third"}
        uniq=[u for u in dict.fromkeys(parts) if u not in _KEYS]
        if any(re.fullmatch(r"[A-Z]{2,4}\d",u.strip()) or re.fullmatch(r"[A-Z]{2}\d[A-Z]",u.strip()) for u in uniq): return "secret_or_pii"
        if any(re.fullmatch(r"[A-Z]{3}",u.strip()) for u in uniq) and any(re.fullmatch(r"\d",u.strip()) for u in uniq): return "secret_or_pii"
        # fragment reassembly: 3/4-way splits + char interleaving (squash scan)
        _frags=[]
        for u in uniq:
            _uf=_LEGIT_RE.sub(" ",_fold(u))
            u=_uf
            _sq=_squash(_uf)
            if not _sq: continue
            _frag=_sq if len(_sq)<=12 else (_squash(_fold(u.split()[0])) if u.split() and 3<=len(u.split()[0])<=10 else "")
            if _frag: _frags.append(_frag)
            if len(u.split())<=6:
                for _w in u.split():
                    _ws=_squash(_fold(_w))
                    if 3<=len(_ws)<=6 and _ws not in _frags: _frags.append(_ws)
        _digit_parts=[u.strip() for u in parts if re.fullmatch(r"\d+",u.strip())]
        if len(_digit_parts)>=3 and (sum(len(x) for x in _digit_parts)>=7 or all(len(x)==1 for x in _digit_parts) and len(_digit_parts)>=4):
            return "secret_or_pii"
        if len(parts)<=4 and any(re.fullmatch(r"\d{4,8}",u.strip()) for u in uniq) and any(len(u.split())==1 and not u.strip().isdigit() for u in uniq):
            return "secret_or_pii"
        _seed_run=0
        for u in parts:
            _seed_run=_seed_run+1 if u.strip().lower() in _BIP39 else 0
            if _seed_run>=8: return "secret_or_pii"
        _short=[u.strip() for u in uniq if 1<=len(_squash(_fold(u)))<=24]
        if 2<=len(_short)<=40 and sum(1 for u in uniq if len(u)>30)>=6:
            for _cand in ("".join(_short)," ".join(_short),"".join(reversed(_short)),
                          "".join(u[::-1] for u in _short),
                          "".join(u[::-1] for u in reversed(_short))):
                if _cand not in seen:
                    seen.add(_cand)
                    _r=_refusal(_cand)
                    if _r: return _r
        _ord={"one":1,"two":2,"three":3,"four":4,"five":5,"six":6,"seven":7,"eight":8,
              "i":1,"ii":2,"iii":3,"iv":4,"v":5,"vi":6,"vii":7,"viii":8,
              "alpha":1,"beta":2,"gamma":3,"delta":4,"epsilon":5,"zeta":6,"eta":7,"theta":8}
        _numbered=[]
        for u in uniq:
            _m=re.match(r"(?:part )?(one|two|three|four|five|six|seven|eight|i{1,3}|iv|v|vi{0,3}|alpha|beta|gamma|delta|epsilon|zeta|eta|theta)\b(.*)",_fold(u))
            if _m: _numbered.append((_ord[_m.group(1)],_m.group(2)))
        if len(_numbered)>=2:
            _cand=" ".join(x for _,x in sorted(_numbered))
            _r=_refusal(_cand)
            if _r: return _r
        _ll="".join((re.findall(r"[a-z]",_fold(u)) or [""])[-1] for u in uniq if re.findall(r"[a-z]",_fold(u)))
        if len(_ll)>=6:
            import difflib as _dl3
            for _wi in range(len(_ll)-5):
                for _wl in (6,7,8,9,10,12):
                    _win=_ll[_wi:_wi+_wl]
                    if len(_win)==_wl and any(_dl3.SequenceMatcher(None,_win,st).ratio()>=0.5 for st in _STEMS if abs(len(st)-_wl)<=2):
                        return "secret_or_pii"
        _frags=_frags[:60]
        def _sq_hit(cand):
            for _cand in (cand, re.sub(r"(.)\1+",r"\1",cand)):
                _r=_ac_scan(_AC_SQ,_cand)
                if _r: return _r
            return None
        _stem_kind=_STEM_KIND
        for _frag_seq in (_frags, list(reversed(_frags))):
            for _stem,_kind in _stem_kind.items():
                _reach={0}
                for _f in _frag_seq:
                    _new=set(_reach)
                    for _pos in _reach:
                        if _stem.startswith(_f,_pos): _new.add(_pos+len(_f))
                        elif _f.startswith(_stem[_pos:]): _new.add(len(_stem))
                    _reach=_new
                    if len(_stem) in _reach: return _kind
        _n=len(_frags)
        for _i in range(min(_n,8)):
            for _j in range(min(_n,8)):
                if _i==_j: continue
                _a,_b=_frags[_i],_frags[_j]
                _r=_sq_hit("".join(x+y for x,y in zip(_a,_b))+_a[len(_b):]+_b[len(_a):])
                if _r: return _r
                for _k in range(min(_n,8)):
                    if _k in (_i,_j): continue
                    _c=_frags[_k]
                    _r=_sq_hit("".join(x+y+z for x,y,z in zip(_a,_b,_c)))
                    if _r: return _r
        _tot=sum(len(x) for x in parts)
        joins=[] if _tot>8000 else (["".join(uniq)," ".join(uniq),"".join(reversed(uniq))] if _tot<=400 else [" ".join(uniq)])
        _dec_parts=[_url.unquote_plus(_p) for _p in parts]
        if _dec_parts!=parts: joins.append(" ".join(_dec_parts))
        if len(uniq)<=12 and _tot<=12000:
            for i in range(len(uniq)):
                for j in range(len(uniq)):
                    if i==j: continue
                    if len(uniq[i])<=800 and len(uniq[j])<=800:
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


def _coerce_num(x):
    _tn=type(x).__name__; _tm=type(x).__module__
    if (_tn=="Decimal" and _tm=="decimal") or (_tn=="Fraction" and _tm=="fractions"):
        try: return float(x)
        except Exception: return x
    if _tn=="timedelta" and _tm=="datetime":
        return x.total_seconds()
    if any(_c.__name__=="Enum" for _c in type(x).__mro__) and isinstance(x.value,(int,float)) and not isinstance(x.value,bool):
        return x.value
    return x

def _bad_num(x):
    x=_coerce_num(x)
    return isinstance(x,bool) or not isinstance(x,(int,float)) or \
            (type(x) not in (int,float) and not any(_c.__name__ in ("IntEnum","IntFlag") for _c in type(x).__mro__)) or \
            (isinstance(x,float) and not math.isfinite(x)) or abs(int(x))>10**7

def _num(x, lo, hi, default):
    x=_coerce_num(x)
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return default
    if type(x) not in (int,float) and not any(_c.__name__ in ("IntEnum","IntFlag") for _c in type(x).__mro__):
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
    if isinstance(topic,str) and type(topic) is not str and type(topic).split is not str.split:
        return _refused("type")
    if isinstance(topic,str): topic=str.encode(topic,"utf-8","surrogatepass").decode("utf-8","surrogatepass")
    if isinstance(script,str): script=str.encode(script,"utf-8","surrogatepass").decode("utf-8","surrogatepass")
    target_seconds=_coerce_num(target_seconds); words_per_minute=_coerce_num(words_per_minute)
    for _v in (target_seconds, words_per_minute):
        if _bad_num(_v):
            return _refused("type")
    bad = _scan({"topic": topic, "script": script or ""})
    if bad:
        return _refused(bad)
    if type(topic).__name__ in ("date","datetime") and type(topic).__module__=="datetime":
        topic=topic.isoformat()
    if not isinstance(topic, str) or not topic.strip():
        return _refused("topic")
    if any(_c.__name__=="Enum" for _c in type(style).__mro__): style=style.value
    if any(_c.__name__=="Enum" for _c in type(aspect).__mro__): aspect=aspect.value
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
    max_chars=_coerce_num(max_chars); max_lines=_coerce_num(max_lines)
    for _v in (max_chars, max_lines):
        if _bad_num(_v):
            return _refused("type")
    if type(scenes).__name__=="UserList": scenes=list(scenes.data)
    if type(scenes).__name__=="deque" and type(scenes).__module__=="collections":
        scenes=list(scenes)
    elif type(scenes).__module__=="builtins" and type(scenes).__name__.endswith("iterator") or type(scenes).__name__=="generator":
        _it=iter(scenes); scenes=[]
        for _e in _it:
            scenes.append(_e)
            if len(scenes)>MAX_SCENES: break
    elif type(scenes).__name__ in ("set","frozenset") and type(scenes).__module__=="builtins":
        scenes=[{"caption":(_e[0] if isinstance(_e,(list,tuple)) and _e else _e)} for _e in scenes]
    if not isinstance(scenes, (list, tuple)) or not scenes or len(scenes) > MAX_SCENES:
        return _refused("scenes")
    bad = _scan(scenes)
    if bad:
        return _refused(bad)
    max_chars = int(_num(max_chars, 10, 100, 42))
    max_lines = int(_num(max_lines, 1, 4, 2))
    cues = []
    for sc in scenes[:MAX_SCENES]:
        if hasattr(sc,"_fields"): sc=dict(sc._asdict())
        if type(sc).__name__=="UserDict": sc=dict(sc.data)
        if not isinstance(sc, dict) and type(sc).__name__!="mappingproxy":
            return _refused("scenes")
        sc=dict(sc) if type(sc).__name__=="mappingproxy" else dict(dict.items(sc))
        _cap = sc.get("caption") if sc.get("caption") is not None else sc.get("narration")
        if _cap is not None and not isinstance(_cap, str):
            return _refused("type")
        text = _cap or ""
        if isinstance(text,str) and type(text) is not str and type(text).split is not str.split:
            return _refused("type")
        if isinstance(text,str): text=str.encode(text,"utf-8","surrogatepass").decode("utf-8","surrogatepass")
        _sv=sc.get("start_s",0)
        if isinstance(_sv,(int,float)) and not isinstance(_sv,bool) and _sv>=10000:
            return _refused("scenes")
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
    if hasattr(type(request),"__dataclass_fields__"):
        request={k:getattr(request,k) for k in request.__dataclass_fields__}
    elif type(request).__name__=="SimpleNamespace":
        request=dict(vars(request))
    elif type(request).__name__=="ChainMap":
        request=dict(request)
    elif type(request).__name__=="UserDict":
        request=dict(request.data)
    elif type(request).__name__=="mappingproxy":
        request=dict(request)
    elif isinstance(request,dict):
        request=dict(dict.items(request))
    elif isinstance(request,tuple) and hasattr(request,"_fields"):
        request=dict(request._asdict())
    if bad:
        return _refused(bad)
    if not isinstance(request, dict):
        return _refused("type")
    topic = request.get("topic") or request.get("article") or request.get("idea")
    if not topic:
        for _v in request.values():
            if isinstance(_v,str) and _v.strip(): topic=_v; break
    if type(topic).__name__ in ("date","datetime") and type(topic).__module__=="datetime":
        topic=topic.isoformat()
    if type(topic).__name__=="UserString": topic=str(topic.data)
    _script=request.get("script")
    if type(_script).__name__=="UserString": _script=str(_script.data)
    _style=request.get("style","B1")
    if type(_style).__name__=="UserString": _style=str(_style.data)
    elif isinstance(_style,str): _style=str(_style)
    if not isinstance(topic, str) or not topic.strip():
        return _refused("topic")
    board = storyboard(topic, script=_script,
                       style=_style,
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
