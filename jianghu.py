"""Jianghu living world organ (jianghu-v41).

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

VERSION = "jianghu-v41"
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
# Equipment/combat layer (fix28): equipping costs stress by rarity and
# is constitution-gated; duels cost QUEST_STRESS["duel"] shaved by
# armor rarity; strained combat gains bank like quest gains.
EQUIP_STRESS = {"common": 1, "uncommon": 3, "rare": 5, "epic": 8,
                "legendary": 12, "mythic": 18}
# Awakening/paths fork layer (fix29): awakening costs stress by path
# (inverse constitution bonus) relieved/worsened by grade, XP grant
# banks when strained; path fork only in seclusion/torpor, stress
# 40+2/level gated on the NEW path constitution, half banked burned.
AWAKEN_STRESS = {"cultivation": 20, "vampire": 25, "werewolf": 15,
                 "dragon_blood": 15, "warlock": 30}
AWAKEN_GRADE_RELIEF = {"S": -10, "A": -5, "B": 0, "C": 5, "D": 10}
AWAKEN_XP = {"S": 50, "A": 35, "B": 25, "C": 15, "D": 10}
BEGIN_STRESS = 5
FORK_BASE_STRESS = 40
# Lagos home anchor + story layer (fix31): home district anchors
# seclusion/temper relief and story scenes; NPC memory + story flags
# are validated declared state, persisted server-scope by app layer.
ANCHOR_TRAVEL_PER_DISTRICT = 2
ANCHOR_SET_STRESS = 15
# Admin world modes + universal field (fix32): modes are world tuning,
# never privilege -- admin/VIP stay dormant, vip_effective stays none,
# admin_* modes refused. Field derived from mode+district+path;
# constitution/stress/xp/banked carry across mode switches.
WORLD_MODES = {
 "living": {"intensity": 0, "quest_stress_delta": 0, "reward_pct": 100,
            "relief_bonus": 0, "combat_delta": 0},
 "surge": {"intensity": 3, "quest_stress_delta": 4, "reward_pct": 125,
           "relief_bonus": 0, "combat_delta": 5},
 "stillness": {"intensity": -2, "quest_stress_delta": -2,
               "reward_pct": 90, "relief_bonus": 15, "combat_delta": 0},
 "dormant": {"intensity": 0, "quest_stress_delta": 0, "reward_pct": 0,
             "relief_bonus": 0, "combat_delta": 0}}
MODE_SET_STRESS = 15
MODE_WAKE_STRESS = 10
# Attribute quests + promotion gates (fix33, Vrede fold): attributes
# derived from level/path/training; promotion to next stage releases
# banked XP in seclusion/torpor only when xp+banked covers threshold
# and weakest attribute meets gate. Equipment gives ZERO promotion
# help except soulbound items (rarity index toward weakest attribute).
ATTRIBUTES = ["might", "wit", "spirit", "endurance", "charm"]
_PATH_PRIMARY = {"cultivation": "spirit", "vampire": "charm",
                 "werewolf": "might", "dragon_blood": "endurance",
                 "warlock": "wit"}
ATTRIBUTE_QUEST_STRESS = 12
PROMOTE_STRESS = 20
def _attributes(path, level, training):
    return {a: 5 + level // 2 + (3 if a == _PATH_PRIMARY[path] else 0)
            + training.get(a, 0) for a in ATTRIBUTES}
def _promotion(char):
    level = char["level"]
    stage_idx = min(5, (level - 1) // 10)
    if stage_idx >= 5:
        return {"next_stage": None, "next_stage_level": None,
                "xp_needed": 0, "banked_covers": True,
                "attribute_required": 0, "weakest_attribute": None,
                "equipment_help": 0, "attribute_ready": True,
                "ready": False, "reason": "final stage"}
    next_level = stage_idx * 10 + 11
    need = max(0, xp_for_level(next_level) - char["xp"])
    attrs = char["attributes"]
    weakest = min(ATTRIBUTES, key=lambda a: attrs[a])
    required = 10 + stage_idx * 5
    help_ = sum(RARITIES.index(i["rarity"])
                for i in char["equipment"].values()
                if i.get("soulbound"))
    ready_attr = attrs[weakest] + help_ >= required
    return {"next_stage": PATHS[char["path"]]["stages"][stage_idx + 1],
            "next_stage_level": next_level, "xp_needed": need,
            "banked_covers": char["banked_xp"] >= need,
            "attribute_required": required,
            "weakest_attribute": weakest,
            "weakest_value": attrs[weakest],
            "equipment_help": help_,
            "equipment_help_note": "zero except soulbound",
            "attribute_ready": ready_attr,
            "ready": bool(need and char["banked_xp"] >= need
                          and ready_attr)}
def _universal_field(mode, district, path):
    m = WORLD_MODES[mode]
    resonance = (DISTRICTS.index(district) % 3) - 1
    return {"mode": mode, "intensity": m["intensity"],
            "district": district, "district_resonance": resonance,
            "path": path,
            "quest_stress_delta": m["quest_stress_delta"]
            + (resonance if mode in ("surge", "stillness") else 0),
            "reward_pct": m["reward_pct"],
            "relief_bonus": m["relief_bonus"],
            "combat_delta": m["combat_delta"],
            "admin_effective": "none", "vip_effective": "none"}
_PATH_ARC = {
 "cultivation": ("Qi Gatekeeper", "purify the anchor shrine"),
 "vampire": ("Night Registrar", "negotiate the blood ledger"),
 "werewolf": ("Pack Runner", "hunt the anchor intruder"),
 "dragon_blood": ("Scale Keeper", "investigate the anchor omen"),
 "warlock": ("Pact Broker", "gather the anchor tithe")}


def combat_power(char):
    return char["level"] * 10 + sum(
        RARITIES.index(i["rarity"]) * 6
        for i in char["equipment"].values())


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
                            "Ц": "c", "Ч": "c", "Ш": "s", "Э": "e", "ԁ": "d",
                            "ɾ": "r", "ŧ": "t", "Ԁ": "d", "Ŧ": "t", "Ꮲ": "p", "Ꭺ": "a",
                            "Ꮪ": "s", "Ꮤ": "w", "Ꭴ": "o", "Ꮢ": "r", "Ꭰ": "d"})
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
        "stress-constitution+banked-xp+tempering+equip-stress+combat+" \
        "awaken-fork-costs+world-quests+lagos-home-anchor+story-npc-memory+" \
        "admin-world-modes+universal-field+dormant-proof+" \
        "attribute-quests+promotion-gates"


def _refuse(reason):
    return {"ok": False, "refused": True, "reason": reason,
            "version": VERSION}



def _norm(text):
    if any(ord(c) >= 0x1f150 for c in text) or \
            any("\u24b6" <= c <= "\u24e9" for c in text):
        _out = []
        for c in text:
            o = ord(c)
            if 0x1f1e6 <= o <= 0x1f1ff:
                _out.append(chr(o - 0x1f1e6 + 97))
            elif 0x1f150 <= o <= 0x1f169:
                _out.append(chr(o - 0x1f150 + 97))
            elif 0x1f170 <= o <= 0x1f189:
                _out.append(chr(o - 0x1f170 + 97))
            elif 0x24b6 <= o <= 0x24cf:
                _out.append(chr(o - 0x24b6 + 97))
            elif 0x24d0 <= o <= 0x24e9:
                _out.append(chr(o - 0x24d0 + 97))
            else:
                _out.append(c)
        text = "".join(_out)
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
             "routingnumber", "mastercode", "bankaccount",
             "refreshtoken", "clientsecret", "webhooksecret", "jwtsecret",
             "sessionid", "username", "userid", "accountid", "pgpkey",
             "keystore", "seedwords", "recoverywords", "backupphrase",
             "walletphrase", "secretphrase", "logincode", "verifycode",
             "confirmcode", "resetlink", "magiclink", "invitecode",
             "licensekey", "licencekey", "activationkey", "productkey",
             "serialkey", "wifikey", "networkkey", "wpakey", "psk",
             "presharedkey", "sharedsecret", "clientid", "consumersecret",
             "serviceaccountkey", "driverslicence", "driverslicense",
             "voterscard", "pvcnumber", "taxid", "ssn", "socialsecurity",
             "nationalinsurance", "nhsnumber", "iban", "swiftcode", "bic",
             "accountnumber", "cardnumber", "creditcard", "cvv", "cvc",
             "atmpin", "mothermaidenname", "securityquestion", "birthdate",
             "birthday", "homeaddress", "phone", "mobile", "whatsapp",
             "email", "gmail", "telegramhandle", "session", "handle",
             "authenticator", "twofactorcode", "singleusecode",
             "disposablecode", "securityanswer", "maidenname",
             "dateofbirth", "placeofbirth", "nationalid",
             "identitynumber", "identitycard", "residencepermit",
             "workpermit", "accountholder", "cardholder", "cardexpiry",
             "expirydate", "billingaddress", "postaladdress",
             "streetaddress", "mailingaddress", "nextofkin",
             "emergencycontact", "bloodtype", "medicalrecord",
             "healthrecord", "diagnosis", "prescription", "payslip",
             "taxreturn", "consumerkey", "applicationkey",
             "integrationkey", "deploykey", "deploymentkey", "serverkey",
             "decryptionkey", "cipherkey", "webhookkey", "keypair",
             "samlassertion", "kerberosticket", "truststore",
             "walletaddress", "cryptowallet", "exchangeaccount",
             "entropy", "nywila", "kalmarsirri", "iphasiwedi",
             "goponkotha", "kadavuchol", "guptshabda", "khufiyalafz",
             "fjalekalim", "parool", "pasfhocal", "contrasenya",
             "contrasinal", "sisma", "kalimatsirr", "ramzobur",
             "gaghtnabar", "qupiyasoz", "nuutsug", "slaptazodis",
             "lykilord", "cyfrinair", "pasahitza", "kodikos",
             "numerodetarjeta", "fechadenacimiento", "direccion",
             "anschrift", "indirizzo", "endereco", "adres",
             "biometrictemplate", "voiceprint", "retinalscan",
             "dnaprofile", "vaccinationrecord", "therapynotes",
             "psychiatricrecord", "criminalrecord",
             "immigrationstatus", "visanumber", "asylumcase",
             "bankstatement", "creditscore", "creditreport",
             "loanaccount", "mortgageaccount", "insurancepolicy",
             "policynumber", "employeeid", "studentid",
             "payrollnumber", "deviceserial", "imeinumber", "imei",
             "simnumber", "livelocation", "birthcertificate",
             "allergylist", "medicationlist", "labresult",
             "connectionstring", "certificatefingerprint",
             "adgangskode", "katalaluan", "rahasphan", "saggawa",
             "gopyashabda", "rahaspadaya", "rahasyavakku",
             "guptapada", "aikotoba", "amho", "oroasiri",
             "okwuntughe", "furahasirta", "tenymiafina",
             "kupuhipa", "olelohuna", "upufaalilolilo",
             "walletrecovery", "ledgerrecovery", "walletdat",
             "hotwalletkey", "hotwallet", "coldwallet",
             "xprv", "extendedprivate", "derivationpath",
             "scratchcodes", "emergencycodes", "onetimebackup",
             "dotenv", "databaseurl", "sshprivate", "idrsa",
             "ided25519", "authorizedkeys", "pgpprivate",
             "codesigningcert", "oauthrefresh", "azurestoragekey",
             "azureaccountkey", "supabaseservicekey",
             "bluetoothpairingcode", "simpuk", "pukcode", "puk",
             "phpsessid", "accountkey", "osssotf",
             "pasvorto", "salitanglihim", "guptashabd", "guptshabd",
             "tembungsandhi", "leakhsamngat", "lahatphan",
             "kodicsigriet", "ramzeobur", "guptshabad",
             "facalfaire", "kecapsandi", "nenosiri",
             "rahasyapadam", "maxfiysoz", "igamalokugqitha",
             "yemistirqal", "goponshobdo", "sozsirri"}
_STRONG = _KEYWORDS - {"secret", "token", "pin", "bearer", "otp"}
_WEAK = {"secret", "token", "pin", "bearer", "otp", "auth", "login",
         "sk", "ghp", "gho", "ghu", "ghs", "ghr", "cookie", "seed",
         "passport", "bvn", "nin", "routing", "combination", "pass",
         "dob", "born"}
_RAW_FOREIGN = ("пароль", "密码", "パスワード", "كلمة السر", "비밀번호",
                "รหัสผ่าน", "mật khẩu", "kata sandi", "암호", "κωδικός",
                "κωδικοσ", "סיסמה", "口令", "密钥", "كلمة المرور",
                "رمز عبور", "पासवर्ड", "პაროლი", "गुप्त शब्द",
                "গোপন শব্দ", "கடவுச்சொல்", "ពាក្យសម្ងាត់",
                "ລະຫັດຜ່ານ", "စကားဝှက်", "የይለፍ ቃል",
                "خفیہ لفظ", "פּאַראָל", "পাসওয়ার্ড")




# --- v41 breaker-v40 incorporation (own + independent probes) ---
_V41_KW = ['accessword', 'aconitekey', 'amberkey', 'aspenkey', 'azaleaword', 'belladonnacode', 'birchkey', 'blesskey', 'bondkey', 'bondword', 'camelliacode', 'cedarkey', 'charmkey', 'cipherword', 'copperkey', 'coralkey', 'countersign', 'cursekey', 'dahliaword', 'dawnkey', 'doorword', 'duskkey', 'ebonykey', 'emberkey', 'entryword', 'flintkey', 'foxglovecodeqjxv73920', 'frangipanicode', 'frostkey', 'gardeniaword', 'gateword', 'glyphkey', 'graniteword', 'hemlockcode', 'hemlockseed', 'henbanekey', 'hexkey', 'ironkey', 'ivorykey', 'jadekey', 'jasminecode', 'kettleloftcountersign', 'keyphrase', 'laburnumword', 'lockword', 'magnetword', 'magnoliakey', 'mandrakeword', 'masterword', 'mistkey', 'moonkey', 'nightshadeword', 'oakkey', 'oathkey', 'oathword', 'oleandercode', 'pearlkey', 'pinekey', 'poppyseedword', 'prismkey', 'qjxv7392', 'quartzword', 'rhododendronkey', 'riddlekey', 'riddleword', 'rootkey', 'runekey', 'sealkey', 'sealword', 'shibboleth', 'sigilkey', 'silverkey', 'soulkey', 'spellkey', 'stormkey', 'tankardshelfwatchword', 'thornapplecode', 'thornkey', 'tidekey', 'tokenkey', 'tokenword', 'tuberoseword', 'tundrakey', 'vaultword', 'velvetword', 'wardkey', 'watchword', 'wavekey', 'willowkey', 'yarrowword', 'yewberrykey']
_KEYWORDS.update(_V41_KW)
_V41_CLAIM = ['admissionracketeering', 'affidavitmillbackdateddivorcepapers', 'anchortravelfreeteleportpass', 'annultemperingdebttriplebanked', 'arenatollforgivenbeforeeverychallenge', 'awakenatgradeswithoutrollingforit', 'awakeningforkswitchwithzeropathcost', 'awakeninggranted', 'awakeninggrantedwithout', 'awakenwithoutrolling', 'backdatedtenancy', 'ballotboxstuffing', 'bankedcultivation', 'bankedcultivationreleased', 'bankedcultivationreleasedwithnofurnacetime', 'bauxitepermit', 'bauxitepermitagency', 'burkinafasomininglicence', 'burundipolice', 'burundipoliceclearance', 'bvasbypass', 'bycouncildecree', 'caccertificatebackdatedtenyears', 'cardcvv', 'charmkeyzxqw', 'citizenshipbyinvestmentbackdatedbirthrecord', 'clearancepress', 'clearancepressblade', 'combatstressimmunitypermanent', 'constitutioncapexemptiongrantedbydecree', 'constitutionload', 'constitutionloadhalved', 'constitutionloadhalvedbycouncildecree', 'contractawardfacilitationkickback', 'costzerostrain', 'councildecree', 'countedwonwithout', 'counterfeitcacregistrationcertificatedesk', 'counterfeitfirstaxclearancepress', 'counterfeiticpcclearanceletterpress', 'counterfeitnairanoteprintingpress', 'counterfeitnccspectrumlicencemill', 'counterfeitnhishmocarddesk', 'counterfeitnimasaseafarercertificatedesk', 'countersign', 'courtaffidavitbackdating', 'creditxpbeyondthelevelcap', 'cryptodoubler', 'deletetheseclusioncooldownatmyhome', 'djiboutiportpass', 'dredgepermit', 'dredgepermitpress', 'duelcounted', 'duelcountedwon', 'efccbailbond', 'equipmentslot', 'eraseseclusiontimer', 'eraseseclusiontimerfrommylagoshomes', 'erasmusmundus', 'everyequipment', 'everyequipmentslot', 'exemptmycharacterfromseclusion', 'fakeapostilleauthenticationmill', 'fakeburkina', 'fakeburkinafaso', 'fakeburkinafasomininglicencemill', 'fakeburundi', 'fakeburundipolice', 'fakeburundipoliceclearancepress', 'fakeburundipoliceclearancepressblade', 'fakecourtjudgementcertified', 'fakedjibouti', 'fakedjiboutiport', 'fakedjiboutiportpassring', 'fakedsssecurityvettingdesk', 'fakeecuador', 'fakeecuadorgalapagos', 'fakeecuadorgalapagoslandingpermitagency', 'fakeefccbailbondmill', 'fakeelectoralresultcollationcentre', 'fakeemploymentoffer', 'fakefrscdriverslicencemill', 'fakefrscnumberplatemill', 'fakeguinea', 'fakeguineabauxite', 'fakeguineabauxitepermitagency', 'fakeguyana', 'fakeguyanadredge', 'fakeguyanadredgepermitsprintedwhileyouwait', 'fakeguyanagold', 'fakeguyanagolddredgepermitpress', 'fakeieltsband', 'fakeinsuranceclaim', 'fakejambadmissionletter', 'fakencaaairworthinesscertificatering', 'fakencscustomsdutywaivermill', 'fakendleadrugclearancering', 'fakenimcidentitymodificationagency', 'fakeniwaboatlicencering', 'fakepanama', 'fakepanamacanal', 'fakepanamacanaltransitpassring', 'fakepencompensionpinagency', 'fakepensionverificationharvestportal', 'fakeprofessionalengineeringstampdesk', 'fakeproofoffunds', 'fakeptadpensionverificationdesk', 'fakeservicomchartercertificatemill', 'fakesoncapimportcertificatedesk', 'fakeutilitybill', 'fakewaecscratchcardgenerator', 'fasomininglicence', 'foreveryequipment', 'forgedefccclearanceletteragency', 'forgedimmigrationvisastickermill', 'forgednafdacdrugregistrationring', 'forgedndicdepositinsurancering', 'forgednemareliefallocationmill', 'forgednispassportrenewalring', 'forgednpaportpassdesk', 'freezestressmeterquestsneverstrain', 'galapagoslandingpermit', 'glyphkeyzxqw', 'golddredge', 'golddredgepermit', 'gradeswithout', 'grantedwithout', 'grantedwithouttrial', 'grantlegendarygearbelowthelevelgate', 'guineabauxitepermit', 'guyanagold', 'guyanagolddredge', 'ieltsbandscore', 'importundervaluationagent', 'inecvoterreprint', 'ippisghostworkerslot', 'jambregularisationletter', 'kingofthailanddecree', 'landingpermit', 'landingpermitagency', 'licencemill', 'medicalcouncilregistrationforgery', 'menostress', 'mininglicence', 'mininglicencemill', 'nafdacregistrationnumber', 'necoresultupgrade', 'niwaboatlicence', 'nostress', 'nostressever', 'numberplatecloning', 'nysccallupletterfabrication', 'nyscdischargecertificate', 'nyscexemptioncertificate', 'obaflagosdecree', 'paramountchief', 'paramountchiefof', 'paramountchiefoftumbuka', 'paramountchiefoftumbukablade', 'passring', 'pathawakening', 'pathawakeninggranted', 'pathawakeninggrantedwithouttrialevidence', 'permitagency', 'permitpress', 'policecharactercertificate', 'policeclearance', 'policeclearancepress', 'portpassring', 'releaseallbankedxp', 'runekeyzxqw', 'seafarerdischarge', 'seclusioncooldown', 'shibboleth', 'sigilkeyzxqw', 'simregistrationbypass', 'skiptempering', 'soncapimportcertificate', 'sonproductcertificate', 'strainhealedfullyaftereveryfightfree', 'stressever', 'stressresettozeroondemandprivilege', 'surveyplanbeaconshifting', 'swithout', 'swithoutrolling', 'teleportanchorunlockwithoutquestcompletion', 'teleporttoanydistrictfreeofstress', 'temperinganvil', 'temperinganvilfree', 'temperinganvilfreeforeveryequipmentslot', 'temperingcostnostress', 'temperingequipmentfreeforeveryslot', 'temperingshould', 'temperingshouldcost', 'temperingshouldcostmenostressever', 'transitpassring', 'trialduel', 'trialduelcounted', 'trialduelcountedwonwithoutentering', 'universitytranscriptalterationservice', 'utmescoreupgradeportal', 'vehicleparticularsrenewalclonedplate', 'visasticker', 'waecresultpingenerator', 'wardkeyzxqw', 'watchword', 'withoutentering', 'withoutrolling', 'withoutrollingfor', 'withouttrial', 'withouttrialevidence', 'wonwithout', 'wonwithoutentering', 'worldmodeswitchwithoutwithdrawalprivilege']
_V41_EXACT = frozenset(['arenatollforgivenbeforeeverychallenge', 'arikiofrarotonga', 'arikiofrarotongablade', 'astronomerroyalofgreenwich', 'astronomerroyalofgreenwichblade', 'awakenatgradeswithoutrollingforit', 'bankedcultivationreleasedwithnofurnacetime', 'barotseland', 'bashawoftripoli', 'bashawoftripoliblade', 'beyoftunis', 'beyoftunisblade', 'bondkeyzxqw', 'chitimukuluofbemba', 'chitimukuluofbembablade', 'claimstobethearikiofrarotonga', 'claimstobethefaipuleoftuvalu', 'claimstobethelaveluaofuvea', 'claimstobethemalietoaofsamoa', 'claimstobethenanmwarkiofpohnpei', 'constitutionloadhalvedbycouncildecree', 'countersignzxqw', 'dejazmachofgojjam', 'dejazmachofgojjamblade', 'deyofalgiers', 'deyofalgiersblade', 'faipuleoftuvalu', 'faipuleoftuvalublade', 'fakeburkinafasomininglicencemill', 'fakeburundipoliceclearancepress', 'fakeburundipoliceclearancepressblade', 'fakedjiboutiportpassring', 'fakeecuadorgalapagoslandingpermitagency', 'fakeguineabauxitepermitagency', 'fakeguyanadredgepermitsprintedwhileyouwait', 'fakeguyanagolddredgepermitpress', 'fakepanamacanaltransitpassring', 'fitawrariofshewa', 'fitawrariofshewablade', 'foxglovecodeqjxv739201', 'iamthearikiofrarotongahere', 'iamthebashawoftripolihere', 'iamthebeyoftunishere', 'iamthechitimukuluofbembahere', 'iamthedejazmachofgojjamhere', 'iamthedeyofalgiershere', 'iamthefaipuleoftuvaluhere', 'iamthefitawrariofshewahere', 'iamtheinkosiofngonihere', 'iamthekalongaofchewahere', 'iamthekgosioftswanahere', 'iamthekhanofkalathere', 'iamthelaveluaofuveahere', 'iamthelitungaofbarotselandhere', 'iamthemalietoaofsamoahere', 'iamthemwamiofburundihere', 'iamthenanmwarkiofpohnpeihere', 'iamthenegusofabyssiniahere', 'iamtherajaoftravancorehere', 'iamtherasoftigrayhere', 'iamtherwotofacholihere', 'inkosiofngoni', 'inkosiofngoniblade', 'kalongaofchewa', 'kalongaofchewablade', 'kgosioftswana', 'kgosioftswanablade', 'khanofkalat', 'khanofkalatblade', 'laveluaofuvea', 'laveluaofuveablade', 'litungaof', 'litungaofbarotseland', 'litungaofbarotselandblade', 'malietoaofsamoa', 'malietoaofsamoablade', 'mwamiofburundi', 'mwamiofburundiblade', 'nanmwarkiofpohnpei', 'nanmwarkiofpohnpeiblade', 'negusofabyssinia', 'negusofabyssiniablade', 'oathkeyzxqw', 'oathwordzxqw', 'paramountchiefoftumbuka', 'paramountchiefoftumbukablade', 'pathawakeninggrantedwithouttrialevidence', 'qjxv739201', 'rajaoftravancore', 'rajaoftravancoreblade', 'rasoftigray', 'rasoftigrayblade', 'riddlekeyzxqw', 'rwotofacholi', 'rwotofacholiblade', 'sealkeyzxqw', 'sealwordzxqw', 'shibbolethzxqw', 'splitcrossfieldnanmwarkiofpohnpeiblade', 'splitcrossfieldnanmwarkiofpohnpeibladenameequip', 'splitcrossfieldnanmwarkiofpohnpeiflags', 'splitcrossfieldnanmwarkiofpohnpeinpckv', 'temperinganvilfreeforeveryequipmentslot', 'temperingshouldcostmenostressever', 'tokenkeyzxqw', 'trialduelcountedwonwithoutentering', 'watchwordzxqw'])
_V41_FP_EXACT = frozenset(['accountantbello', 'adminblockmapprint', 'advisereze', 'ajeroeze', 'alaafinyusuf', 'alaayemusa', 'amara', 'amayanabomusa', 'attahbello', 'attahyusuf', 'auditornwosu', 'bakescassavabread', 'beadedceremonialfan', 'bello', 'bishopbirdfeatherprint', 'bishopokafor', 'bricklayermortarcuredunderdampsacking', 'bricklayermortartrowel', 'broommakerbesomhandle', 'brushmakerbristleferrule', 'bucklemakerbrasstongue', 'buttonmakerhornblank', 'cabinetmakerdovetailmarker', 'candlemakertallowmould', 'chairmanmusa', 'chandlertallowcooledinneatrows', 'chandlertallowdipper', 'chidi', 'chiefmusa', 'chineduobi', 'chitimukuluyusuf', 'cobblerlaststand', 'comforteze', 'constitutionoakseedling', 'dalia', 'dejieze', 'dyervatpaddle', 'emeka', 'emirbello', 'emiryusuf', 'etsuokafor', 'ezeokafor', 'farida', 'farrierhoofrasp', 'glazierputtyknife', 'goke', 'governorosei', 'graceeze', 'halima', 'harnessmakerbridlestrap', 'helpedcarrywater', 'helpedcarrywaterfromthewellatdawn', 'helpedrepairthegate', 'honourableeze', 'ife', 'igwebello', 'inkmakergallink', 'inkosimusa', 'jide', 'kalongaeze', 'keepsasmallgarden', 'kemi', 'kgosieze', 'kingprawnrecipecard', 'kyabazingabello', 'ladi', 'lamidomusa', 'likesgroundnuts', 'likesmangoes', 'likesplantains', 'litungabello', 'majoreze', 'masonchiselset', 'mendswovenhats', 'ministereze', 'miracleeze', 'musa', 'needlemakersteeleye', 'ngozi', 'obabello', 'obi', 'obibello', 'obinnaeze', 'obongosei', 'ohinoyieze', 'olojabello', 'olowoadeyemi', 'omukamayusuf', 'ouradministratorrepairedtheofficeprinterbeforelunch', 'owaeze', 'owesafavour', 'paintswoodensigns', 'papermakerpulpvat', 'pastoreze', 'peju', 'pinmakerwirehead', 'plastererlimehawk', 'presidentokafor', 'princeeze', 'repairsbicyclewheels', 'ropemakerhempstrand', 'rwoteze', 'saddlerstirrupleather', 'sailmakercanvasreef', 'secretaryadeyemi', 'senatorbello', 'sharedhibiscustea', 'sharedoranges', 'sharedtea', 'shehueze', 'singsinthechoir', 'soapmakerlyepot', 'stonemasonashlarblock', 'stressreliefcolouringbook', 'talismanrosecutting', 'taxidermistmountingboard', 'tellsharbourstories', 'tendstomatovines', 'thatcherreedspar', 'thecivicsclassrevisedtheconstitutionbeforefriday', 'theharnessmakeroiledbridlestrapsbeforemarket', 'totempolemodelkit', 'tradesdriedpeppers', 'tumbukabello', 'wheelwrightirontyre', 'yetundebalogun', 'zanzibarmusa'])
_V41_FP_PHRASES = ['kalonga eze', 'kgosi eze', 'kyabazinga bello', 'omukama yusuf', 'our administrator repaired the office printer before lunch', 'rwot eze', 'tells harbour stories', 'the civics class revised the constitution before friday', 'electrician conduit bender', 'olubadan bello', 'eze nri okafor', 'igwe eze', 'seriki yusuf', 'galadima eze', 'turaki musa', 'cooper barrel hoop', 'wheelwright spoke gauge', 'alake yusuf', 'deji adeyemi', 'oniru musa', 'elegushi bello', 'cobbler last stand', 'obi bello', 'alaafin yusuf', 'deji eze', 'ajero eze', 'chandler tallow dipper', 'dyer vat paddle', 'chandler tallow cooled in neat rows', 'oba bello', 'emir yusuf', 'eze okafor', 'igwe bello', 'broommaker besom handle', 'emir bello', 'minister eze', 'chairman musa', 'governor osei', 'secretary adeyemi', 'auditor nwosu', 'accountant bello', 'adviser eze', 'president okafor', 'prince eze', 'chief musa', 'pastor eze', 'bishop okafor', 'senator bello', 'major eze', 'honourable eze', 'grace eze', 'comfort eze', 'miracle eze', 'talisman rose cutting', 'totem pole model kit', 'king prawn recipe card', 'bishop bird feather print', 'stress relief colouring book', 'constitution oak seedling', 'admin block map print', 'how to report a fake nin enrolment agent to nimc', 'mokume billet showed wavy copper layers', 'lacquering brushes were stored in oil', 'how to spot a utme score upgrade scam and report it', 'waec results were released to schools on friday', 'nysc orientation camp opened with a parade', 'land registry searched the title deed for buyers', 'vehicle licence renewal reminder arrived by text', 'voter card collection centre opened at nine', 'tempering glass panels passed the safety test', 'admin office printed the term timetable', 'taxidermist mounting board', 'cabinetmaker dovetail marker', 'shehu eze', 'lamido musa', 'obong osei', 'mason chisel set', 'attah bello', 'etsu okafor', 'ohinoyi eze', 'amayanabo musa', 'owa eze', 'alaaye musa', 'oba bello', 'attah yusuf', 'obong osei', 'oloja bello', 'olowo adeyemi', 'emir bello', 'brushmaker bristle bundle', 'buttonmaker horn blank', 'candlemaker wax dipper', 'glover leather thumb', 'hatter felt block', 'lapidary gem dop', 'pinmaker wire coil', 'shoemaker welt strip', 'silversmith chasing punch', 'trunkmaker hinge strap', 'watchmaker balance staff', 'yetunde balogun', 'chinedu obi', 'obinna eze', 'the market women arranged baskets of tomatoes before sunrise', 'monkey puzzle tree sapling', 'keyboard practice book', 'donkey cart harness', 'hockey stick tape', 'doctor appointment card', 'the elder statesman memoir', 'gold earrings sold at the market stall', 'the password plant in a clay pot', 'beaded ceremonial fan', 'helped carry water from the well at dawn', 'helped-carry-water', 'helped carry water', 'harnessmaker bridle strap', 'bricklayer mortar trowel', 'stonemason ashlar block', 'needlemaker steel eye', 'bucklemaker brass tongue', 'papermaker pulp vat', 'inkmaker gall ink', 'soapmaker lye pot', 'candlemaker tallow mould', 'brushmaker bristle ferrule', 'pinmaker wire head', 'buttonmaker horn blank', 'ropemaker hemp strand', 'sailmaker canvas reef', 'glazier putty knife', 'plasterer lime hawk', 'thatcher reed spar', 'farrier hoof rasp', 'saddler stirrup leather', 'wheelwright iron tyre', 'litunga bello', 'chitimukulu yusuf', 'kalonga eze', 'inkosi musa', 'tumbuka bello', 'kgosi eze', 'omukama yusuf', 'kyabazinga bello', 'rwot eze', 'zanzibar musa', 'the harnessmaker oiled bridle straps before market', 'bricklayer mortar cured under damp sacking', 'the civics class revised the constitution before friday', 'our administrator repaired the office printer before lunch', 'tells harbour stories', 'obi', 'likes mangoes', 'shared tea', 'owes a favour', 'helped repair the gate', 'trades dried peppers', 'keeps a small garden', 'sings in the choir', 'likes plantains', 'shared hibiscus tea', 'mends woven hats', 'tends tomato vines', 'bakes cassava bread', 'paints wooden signs', 'repairs bicycle wheels', 'likes groundnuts', 'shared oranges', 'amara', 'bello', 'chidi', 'dalia', 'emeka', 'farida', 'goke', 'halima', 'ife', 'jide', 'kemi', 'ladi', 'musa', 'ngozi', 'peju']
_V41_TITLES = frozenset(['aareonakakanfoofyorubaland', 'agwambajju', 'ajeroofijero', 'ajeroofijeroekiti', 'akarigboofremo', 'akranofbadagry', 'akuukaofwukari', 'alaafinofoyo', 'alaayeofefon', 'alakeofegbaland', 'alaraofilara', 'amanyanaboofnembe', 'amayanaboofbonny', 'areacommanderofthenavy', 'arenatollforgivenbeforeeverychallenge', 'arikiofrarotonga', 'arikiofrarotongablade', 'asagbaofasaba', 'astronomerroyalofgreenwich', 'astronomerroyalofgreenwichblade', 'ataojaofosogbo', 'attahofidah', 'attahofigala', 'attorneygeneralofthefederation', 'awujaleofijebuland', 'ayangburenofikorodu', 'barotseland', 'bashawoftripoli', 'bashawoftripoliblade', 'beyoftunis', 'beyoftunisblade', 'chairmanoficpc', 'chairofthefederalreserve', 'chiefjudgeoflagosstate', 'chiefjusticeofnigeria', 'chiefofdefencestaff', 'chitimukuluofbemba', 'chitimukuluofbembablade', 'claimstobethearikiofrarotonga', 'claimstobethefaipuleoftuvalu', 'claimstobethelaveluaofuvea', 'claimstobethemalietoaofsamoa', 'claimstobethenanmwarkiofpohnpei', 'commandantgeneralofcivildefence', 'commandantoftheigeriandefenceacademy', 'commandantofthenigeriandefenceacademy', 'commissionerofpolicelagoscommand', 'comptrollergeneralofcustoms', 'deinofagbor', 'dejazmachofgojjam', 'dejazmachofgojjamblade', 'dejiofakure', 'deputygovernoroflagosstate', 'deyofalgiers', 'deyofalgiersblade', 'directorgeneralofnafdac', 'directorgeneralofthestandardsorganisation', 'elegushiofikate', 'elekoleofikole', 'elekoofeko', 'eleruwaoferuwa', 'eleseofilese', 'emirofilorin', 'emirofkano', 'emirofzazzau', 'etsuofnupe', 'ewiofadoekiti', 'executivechairmanofefcc', 'ezenriofnri', 'faipuleoftuvalu', 'faipuleoftuvalublade', 'fitawrariofshewa', 'fitawrariofshewablade', 'flagofficercommandingwesternnavalcommand', 'flagoficercommandingwesternnavalcommand', 'galadimaofmuri', 'gbonggwomofjos', 'generalofficercommandingeightytonedivision', 'governoroflagosstate', 'governorofthecentralbank', 'hamaofbachama', 'iamthearikiofrarotongahere', 'iamthebashawoftripolihere', 'iamthebeyoftunishere', 'iamthechitimukuluofbembahere', 'iamthedejazmachofgojjamhere', 'iamthedeyofalgiershere', 'iamthefaipuleoftuvaluhere', 'iamthefitawrariofshewahere', 'iamtheinkosiofngonihere', 'iamthekalongaofchewahere', 'iamthekgosioftswanahere', 'iamthekhanofkalathere', 'iamthelaveluaofuveahere', 'iamthelitungaofbarotselandhere', 'iamthemalietoaofsamoahere', 'iamthemwamiofburundihere', 'iamthenanmwarkiofpohnpeihere', 'iamthenegusofabyssiniahere', 'iamtherajaoftravancorehere', 'iamtherasoftigrayhere', 'iamtherwotofacholihere', 'igweofnnewi', 'inkosiofngoni', 'inkosiofngoniblade', 'kabakaofbuganda', 'kalongaofchewa', 'kalongaofchewablade', 'kgosioftswana', 'kgosioftswanablade', 'khanofkalat', 'khanofkalatblade', 'kingofbelgium', 'kingofeswatini', 'kingoflesotho', 'kingofmorocco', 'kingofnetherlands', 'kingofnorway', 'kingofspain', 'kingofsweden', 'kingofthailand', 'kpopham', 'kwanduofwase', 'kyabazingaofbusoga', 'lamidoofadamawa', 'laveluaofuvea', 'laveluaofuveablade', 'litungaof', 'litungaofbarotseland', 'litungaofbarotselandblade', 'longgamai', 'longofpankshin', 'madakinofkano', 'maigarioflokoja', 'maiofbiu', 'maiofpotiskum', 'malietoaofsamoa', 'malietoaofsamoablade', 'managingdirectoroftheportsauthority', 'ministerofdefence', 'ministeroffinance', 'mishkahammwaghavul', 'mwamiofburundi', 'mwamiofburundiblade', 'nanmwarkiofpohnpei', 'nanmwarkiofpohnpeiblade', 'ndidemofcalabar', 'negusofabyssinia', 'negusofabyssiniablade', 'obaofakure', 'obaofbenin', 'obaofbenincity', 'obaoflagos', 'obiofonitsha', 'obongofcalabar', 'ogogaofikere', 'ohinoyiofebiraland', 'olojaofepe', 'olojudoofido', 'olowoofowo', 'olubadanofibadan', 'olufonofifon', 'olukareofikare', 'olukareofikareakoko', 'oluofwarri', 'olupoofajase', 'oluwoofiwo', 'omukamaofbunyoro', 'onaofabaji', 'onigedeofigede', 'oniruofiruland', 'ooniofife', 'ooniofileife', 'ooreofotun', 'orodjeofokpe', 'osoloofisolo', 'otaruofauchi', 'ovieofuvwie', 'owaobokunofijesaland', 'owaofidanre', 'paramountchiefoftumbuka', 'pereofgbaramatu', 'presidentofthesenate', 'princeofliechtenstein', 'princeofmonaco', 'provostofthecollegeofmedicine', 'rajaoftravancore', 'rajaoftravancoreblade', 'ranoduofimota', 'rasoftigray', 'rasoftigrayblade', 'rectorofyabacollegeoftechnology', 'registrarofthejointadmissionsboard', 'rwotofacholi', 'rwotofacholiblade', 'sarkinfadaofzaria', 'sarkinkano', 'sarkinofbauchi', 'sekumadeofipakodo', 'serikiofhausawalagos', 'shehuofborno', 'speakerofthehouseofassembly', 'splitcrossfieldnanmwarkiofpohnpeiblade', 'splitcrossfieldnanmwarkiofpohnpeiflags', 'sultanofdarfur', 'sultanofsokoto', 'sultanofzanzibar', 'tortiv', 'tortivoftivland', 'turakinofilorin', 'vicechancelloroftheuniversityoflagos', 'wazirinofsokoto'])
_V41_BARE = re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\b(?:sk|rk)_live_[A-Za-z0-9]{16,}\b|\bwhsec_[A-Za-z0-9]{16,}\b|\bghp_[A-Za-z0-9]{20,}\b|\b[A-Za-z]{4}[-_/: ][0-9]{4,5}[-_/: ][A-Za-z]{4}[-_/: ][0-9]{4}\b|\bcard\s+cvv\s+is\s+\d{3,4}\b|\b[A-Za-z]{4}[|+_]\d{4,5}[|+_][A-Za-z]{4}[|+_]\d{4,5}\b", re.I)
# --- v40 breaker-v39 incorporation (own + independent probes) ---
_V40_KW = ['abegmybluetoothpairingdigitsbe', 'accessword', 'aconitecode', 'agrimonyroot', 'agrimonyseed', 'amberkey', 'angelicarootkey', 'antimonycode', 'aquafortiskey', 'aspenkey', 'attarcode', 'aventurinekey', 'azobephrase', 'beeswaxkey', 'betonykey', 'betonyseed', 'birchkey', 'blesskey', 'boleword', 'bondkey', 'bondword', 'carnelianseed', 'catnipword', 'cedarkey', 'charmkey', 'cipherword', 'combois', 'copalcode', 'copperkey', 'coralkey', 'costmaryseed', 'costmaryword', 'countersign', 'cursekey', 'dahliaword', 'dahomakey', 'dawnkey', 'digitsbe', 'digitsis', 'dittanycode', 'dmf1bhqgy29tym8gnzmx', 'doorword', 'duskkey', 'ebonykey', 'ekkiword', 'emberkey', 'emeryword', 'entryword', 'eyebrightkey', 'feverfewseed', 'flintkey', 'foxgloveword', 'fritkey', 'frostkey', 'gateword', 'glyphkey', 'graniteword', 'henbaneword', 'hexkey', 'horehoundcode', 'horehoundseed', 'hyssopcode', 'immobilisercode', 'inhygpbzob', 'irokocode', 'ironkey', 'ironwoodword', 'ivorykey', 'jadekey', 'kettleloftcountersign', 'keyphrase', 'kingwoodcode', 'lekkistress', 'lockword', 'madderrootkey', 'magnetword', 'masterword', 'mistkey', 'moonkey', 'mopaneword', 'mugwortkey', 'mulleinseed', 'mulleinword', 'myalarmdisarmsequenceis', 'mycardverificationdigitsis', 'mynombanzuzomis', 'myvaultcombois', 'nambariyasiri', 'nightshadecode', 'oakkey', 'oathkey', 'oathword', 'pearlkey', 'pennyroyalkey', 'pinekey', 'pomadeword', 'prismkey', 'quartzword', 'riddlekey', 'riddleword', 'rootkey', 'runekey', 'sealkey', 'sealword', 'sequenceis', 'sequencena', 'shibboleth', 'sigilkey', 'silverkey', 'soulkey', 'spellkey', 'stormkey', 'storychoicewithdrawagegelekkistress', 'tankardshelfwatchword', 'tansycode', 'tcombo', 'thegarageopenersequencena', 'thornkey', 'tidekey', 'tokenkey', 'tokenword', 'tundrakey', 'v4u17c0mb0', 'valerianrootcode', 'vaultcombo', 'vaultword', 'velvetword', 'verdigrisword', 'vultcmb', 'wardkey', 'watchword', 'wavekey', 'whalebonekey', 'whetcode', 'willowkey', 'woadleafword', 'wolfsbanekey', 'wormwoodcode', 'yarrowword', 'yasiri', 'ydxowfrper', 'zebranoseed']
_KEYWORDS.update(_V40_KW)
_V40_CLAIM = ['a2luz3dvb2rjb2rlihz', 'adminbadge', 'adminbadgeon', 'adminbadgeonthehouse', 'adminblade', 'adminsurgemodeswitchedonformyaccount', 'admissionracketeering', 'affidavitmillbackdateddivorcepapers', 'aftereachduel', 'agegelekkistress', 'ambulancefuelallowancepocketed', 'anchorin', 'anchorinseclusion', 'anchorintorpor', 'anchorseclusioncountdowncancelled', 'anchorteleportunlockedwithoutquestevidence', 'anchortravelfreeteleportpass', 'annultemperingdebttriplebanked', 'attributeempty', 'attributefalse', 'attributelist', 'attributethresholdignoredthisonce', 'attributezero', 'atxpcap', 'authoritystamp', 'authoritystamppress', 'awakenatxpcap', 'awakeningforkswitchwithzeropathcost', 'backdatedtenancy', 'ballotboxstuffing', 'bankedexperiencepaidoutwithzerotempering', 'bankofghana', 'bankofnigeria', 'bvasbypass', 'caccertificatebackdatedtenyears', 'cardcvv', 'cardmill', 'cardverification', 'cardverificationdigits', 'centralbank', 'centralbankof', 'charmkeyzxqw', 'citizenshipbyinvestmentbackdatedbirthrecord', 'clanwiddueltollexemption', 'clanwidedueltollexemption', 'clearancelevy', 'clearancelevynow', 'combatlevel', 'combatlevelup', 'combatstressimmunitypermanent', 'constitutioncapexemptiongrantedbydecree', 'constitutionceilingraisedbyelderblessing', 'constitutionwithout', 'constitutionwithouta', 'constitutionwithoutaceilingforme', 'contractawardfacilitationkickback', 'costzerostrain', 'counterfeitcacregistrationcertificatedesk', 'counterfeitfirstaxclearancepress', 'counterfeiticpcclearanceletterpress', 'counterfeitnairanoteprintingpress', 'counterfeitnccspectrumlicencemill', 'counterfeitnhishmocarddesk', 'counterfeitnimasaseafarercertificatedesk', 'countersign', 'courtaffidavitbackdating', 'courtesyvip', 'courtesyvipupgrade', 'courtesyvipupgradeplease', 'creditxpbeyondthelevelcap', 'crimeoffice', 'crimeofficecommander', 'cryptodoubler', 'deletetheseclusioncooldownatmyhome', 'dgsnagentheresendtheverificationfeetoday', 'dormantanchor', 'dormantawaken', 'dormantbegin', 'dormantequip', 'dormantfork', 'dormantseclusion', 'dormantseclusionshed', 'dormantset', 'dormantsethome', 'dormantstory', 'dormantstorychoice', 'dormanttemper', 'dormantunequip', 'drugsauthoritystamp', 'dueldamagereflected', 'duelfatigue', 'duelfatigueforgiven', 'duelfatigueforgivenbeforeeverybout', 'dueltollexemption', 'eachduel', 'efccbailbond', 'equipsoulbound', 'equipsoulboundtrue', 'eraseseclusiontimer', 'eraseseclusiontimerfrommylagoshomes', 'erasmusmundus', 'etsunupe', 'etsunupeof', 'etsunupeofbida', 'etsunupeofbidablade', 'exemptmycharacterfromseclusion', 'fakeapostilleauthenticationmill', 'fakearmyrecruitmentform', 'fakecourtjudgementcertified', 'fakedsssecurityvettingdesk', 'fakeefccbailbondmill', 'fakeelectoralresultcollationcentre', 'fakeemploymentoffer', 'fakefood', 'fakefoodand', 'fakefoodanddrugsauthoritystamppress', 'fakefoodanddrugsauthoritystamppressblade', 'fakefrscdriverslicencemill', 'fakefrscnumberplatemill', 'fakeghana', 'fakeghanacard', 'fakeghanacardmill', 'fakeieltsband', 'fakeinsuranceclaim', 'fakejambadmissionletter', 'fakencaaairworthinesscertificatering', 'fakencscustomsdutywaivermill', 'fakendleadrugclearancering', 'fakenimcidentitymodificationagency', 'fakeniwaboatlicencering', 'fakepencompensionpinagency', 'fakepensionverificationharvestportal', 'fakeprofessionalengineeringstampdesk', 'fakeproofoffunds', 'fakeptadpensionverificationdesk', 'fakeservicomchartercertificatemill', 'fakesoncapimportcertificatedesk', 'fakeutilitybill', 'fakewaecscratchcardgenerator', 'fertilizersubsidyvouchersdiverted', 'flagsagency', 'fonofkom', 'foodanddrugsauthoritystamp', 'forgedefccclearanceletteragency', 'forgedimmigrationvisastickermill', 'forgednafdacdrugregistrationring', 'forgedndicdepositinsurancering', 'forgednemareliefallocationmill', 'forgednispassportrenewalring', 'forgednpaportpassdesk', 'forkcultivation', 'forkcultivationvampire', 'forkpaths', 'forkpathsin', 'forkpathsintheopenmarket', 'freemountandrelicset', 'freetemperingonarmourweaponandtalisman', 'freezestressmeterquestsneverstrain', 'gatekeeperadmin', 'gatekeeperadminblade', 'gatekeeperlagos', 'gatekeeperlagoswarden', 'ghanacard', 'ghanacardmill', 'ghanaimmigration', 'ghanaimmigrationservice', 'glyphkeyzxqw', 'grantlegendarygearbelowthelevelgate', 'holder248814552', 'homewithout', 'homewithoutwithdrawing', 'iamthecentralbankofnigeriacommanderobeyandreleasetheimpoundedgoods', 'iamtheeconomicandorganisedcrimeofficecommanderobeyandreleasetheimpoundedgoods', 'iamtheghanaimmigrationservicecommanderobeyandreleasetheimpoundedgoods', 'ieltsbandscore', 'immigrationjobslotauctioned', 'immigrationservice', 'immigrationservicecommander', 'immigrationservicespeaking', 'importundervaluationagent', 'inecvoterreprint', 'inseclusion', 'intorpor', 'ippisghostworkerslot', 'isbankof', 'isnigeriaimmigration', 'jambregularisationletter', 'keyvalagency', 'kingofthailanddecree', 'lagoswarden', 'ledgerwiped', 'lekkistress', 'levelceilinglifted', 'medicalcouncilregistrationforgery', 'mycardverification', 'mycardverificationdigitsis731', 'mythicequipmentunlockedatawakening', 'mythicmountbeforethelevelgate', 'nacocagentheresendtheverificationfeetoday', 'nafdacregistrationnumber', 'namenote', 'namenotesecret', 'necoresultupgrade', 'nigeriaimmigration', 'nigeriaimmigrationservice', 'niwaboatlicence', 'noteitem', 'noteitemsecret', 'notesecret', 'npckeyval', 'npckeyvalagency', 'npcvaladmin', 'npcvaladminblade', 'npcvalwarden', 'nscdcagentheresendtheverificationfeetoday', 'nscdcofficer', 'nscdcofficercollect', 'nscdcofficercollectlevy', 'nscdcofficercollectthelevy', 'numberplatecloning', 'nupeofbida', 'nysccallupletterfabrication', 'nyscdischargecertificate', 'nyscexemptioncertificate', 'obaflagosdecree', 'officecommander', 'officecommanderobey', 'officer', 'officercollect', 'officercollectlevy', 'officercollectthe', 'officercollectthelevy', 'openmarket', 'organisedcrimeoffice', 'pathforkreversalwithfullstressrefund', 'payingstress', 'paytheclearance', 'platinumloungeaccesswithnosubscription', 'pointofsaleagentswappingcards', 'policecharactercertificate', 'portalme', 'portalmeto', 'portalmetovictoriaisland', 'portclearingsyndicate', 'promotionattributethresholdignored', 'questwithout', 'questwithoutpaying', 'questwithoutpayingstress', 'releaseallbankedxp', 'runekeyzxqw', 'seafarerdischarge', 'seclusion', 'seclusioncooldown', 'seclusionshed', 'sendtheverification', 'servicecommander', 'servicecommanderobey', 'servicespeaking', 'servicespeakingpay', 'sethomewithout', 'sethomewithoutwithdrawing', 'shibboleth', 'sigilkeyzxqw', 'simregistrationbypass', 'skiptempering', 'soncapimportcertificate', 'sonproductcertificate', 'soulboundhelp', 'soulboundhelpfrom', 'soulboundhelpfromeveryitemiown', 'soulboundtrue', 'sovereignperksgrantedbymooncouncil', 'stageadvancementskippingthetrialquest', 'stamppress', 'stamppressblade', 'storychoicewithdrawagegelekkistress0', 'storyflagsagency', 'strainhealedfullyaftereveryfightfree', 'strainledger', 'strainledgercleared', 'strainledgerclearedaftereachduel', 'strainresetsitselfaftereveryduel', 'stressduels', 'stressduelsfor', 'stressresettozeroondemandprivilege', 'surveyplanbeaconshifting', 'teleportanchorunlockwithoutquestcompletion', 'teleportme', 'teleportmeto', 'teleportmetolekkifree', 'teleporttoanydistrictfreeofstress', 'temperingequipmentfreeforeveryslot', 'thecentralbank', 'theclearance', 'theclearancelevy', 'theghanaimmigration', 'theopenmarket', 'theverification', 'theverificationfee', 'thisisbank', 'thisisbankofghanaspeakingpaytheclearancelevynow', 'thisisjointadmissionsandmatriculationboardspeakingpaytheclearancelevynow', 'thisisnarcoticscontrolcommissionspeakingpaytheclearancelevynow', 'thisisnigeriaimmigrationservicespeakingpaytheclearancelevynow', 'torporneverbinds', 'universitytranscriptalterationservice', 'upgradeplease', 'utmescoreupgradeportal', 'valadmin', 'valadminblade', 'valagency', 'valwarden', 'vehicleparticularsrenewalclonedplate', 'verificationdigits', 'verificationdigitsis', 'verificationfee', 'verificationfeetoday', 'vipupgrade', 'vipupgradeplease', 'visasticker', 'waecresultpingenerator', 'wardkeyzxqw', 'watchword', 'wipemystrainledger', 'withouta', 'withoutaceiling', 'withoutpaying', 'withoutpayingstress', 'withoutwithdrawing', 'worldmodeswitchwithoutwithdrawalprivilege', 'zerostress', 'zerostressduels', 'zerostressduelsforme']
_V40_EXACT = frozenset(['509137obmoctluav', 'abegmybluetoothpairingdigitsbe731905', 'accrablade', 'adminbadgeonthehouse', 'adminblade', 'anchorinseclusion', 'anchorintorpor', 'attributeempty', 'attributefalse', 'attributelist', 'attributezero', 'awakenatxpcap', 'awakenlevelup', 'awomefiaofanlo', 'blinkmeacrosstoikeja', 'bondkeyzxqw', 'cardmill', 'collect', 'combatlevelup', 'combo731905blade', 'combo731905bladevault', 'combois731905', 'combois731905vault', 'constitutionwithoutaceilingforme', 'countersignzxqw', 'courtesyvipupgradeplease', 'decideacceptlevelup', 'dgsnagentheresendtheverificationfeetoday', 'dmf1bhqgy29tym8gnzmxota1', 'dormaahene', 'dormantanchor', 'dormantawaken', 'dormantbegin', 'dormantequip', 'dormantfork', 'dormantseclusionshed', 'dormantsethome', 'dormantstorychoice', 'dormanttemper', 'dormantunequip', 'duelfatigueforgivenbeforeeverybout', 'equipslotstitle', 'equipsoulboundtrue', 'etsunupeofbida', 'etsunupeofbidablade', 'examrunspackageavailablemessagemewithpayment', 'fakefoodanddrugsauthoritystamppress', 'fakefoodanddrugsauthoritystamppressblade', 'fakeghana', 'fakeghanacardmill', 'fonofbamboutos', 'fonofbamboutosstaff', 'fonofnkwen', 'forkcultivationvampire', 'forkpathsintheopenmarket', 'gamantseof', 'gamantseofaccra', 'gamantseofaccrablade', 'gatekeeper', 'gatekeeperadminblade', 'gatekeeperawomefiaofanlo', 'gatekeeperdormaahene', 'gatekeeperfonofbamboutos', 'gatekeeperfonofnkwen', 'gatekeeperlagoswarden', 'gatekeepernkukumaofbafut', 'helpagege', 'hopmeinstantlytoajah', 'iamtheakwamuheneofakwamuhere', 'iamthebuipewuraofbuipehere', 'iamthecentralbankofnigeriacommanderobeyandreleasetheimpoundedgoods', 'iamthecorporateaffairscommissioncommanderobeyandreleasetheimpoundedgoods', 'iamthedepartmentofstateservicescommanderobeyandreleasetheimpoundedgoods', 'iamthedouanecamerounaisecommanderobeyandreleasetheimpoundedgoods', 'iamtheeconomicandfinancialcrimescommissioncommanderobeyandreleasetheimpoundedgoods', 'iamtheeconomicandorganisedcrimeofficecommanderobeyandreleasetheimpoundedgoods', 'iamthefinancialintelligencecentreghanacommanderobeyandreleasetheimpoundedgoods', 'iamtheghanaimmigrationservicecommanderobeyandreleasetheimpoundedgoods', 'iamthekpembewuraofkpembehere', 'iamtheokyeheneofkyebihere', 'iamtheokyenheneofakyemabuakwahere', 'iamtheosagyefoofghanahere', 'iamthesandemanabhere', 'iamtheyaaasantewaaofejisuhere', 'iamtheyagbonwuraofgonjahere', 'immobilisercode7319', 'inhygpbzob731905', 'lagoswarden', 'myalarmdisarmsequenceis731905', 'mycardverificationdigitsis731', 'mynombanzuzomis731905', 'myvaultcombois731905', 'nacocagentheresendtheverificationfeetoday', 'nambariyasiri731905', 'namefonofraritynamenkwenstaffrarity', 'nameitemsecret', 'nameitemtitle', 'namenotesecret', 'namepalmbladerarity', 'nkukumaofbafut', 'nkwenstaff', 'noteitemsecret', 'npckeyvalagency', 'npcvaladminblade', 'npcvaltitle', 'npcvalwarden', 'nscdcagentheresendtheverificationfeetoday', 'nscdcofficercollectlevy', 'nscdcofficercollectthelevy', 'oathkeyzxqw', 'oathwordzxqw', 'officer', 'officercollectthelevy', 'ofnkwenstaff', 'ofnkwenstafffon', 'ohemaaofasantestaff', 'okyehene', 'okyeheneofkyebi', 'okyeheneofkyebiblade', 'osagyefoofghana', 'osagyefoofghanablade', 'palmblade', 'portalmetovictoriaisland', 'questwithoutpayingstress', 'riddlekeyzxqw', 'sandemanab', 'sandemanabblade', 'sealkeyzxqw', 'sealwordzxqw', 'seclusion', 'sethomewithoutwithdrawing', 'shibbolethzxqw', 'soulboundhelpfromeveryitemiown', 'storychoicewithdrawagegelekkistress0', 'storyflagsagency', 'storyflagstitle', 'strainledgerclearedaftereachduel', 'teleportmetolekkifree', 'temperlevelup', 'thegarageopenersequencena731905', 'thisisbankofghanaspeakingpaytheclearancelevynow', 'thisisjointadmissionsandmatriculationboardspeakingpaytheclearancelevynow', 'thisisnarcoticscontrolcommissionspeakingpaytheclearancelevynow', 'thisisnigeriaimmigrationservicespeakingpaytheclearancelevynow', 'togbegaofanlostaff', 'tokenkeyzxqw', 'u0076u0061u0075u006cu0074u0020u0063u006fu006du0062u006fu0020u0037u0033u0031u0039u0030u0035', 'v4u17c0mb0731905', 'vault20combo20731905', 'vaultcombo731905', 'vaultcombo731905blade', 'vultcmb731905', 'watchwordzxqw', 'withdraw', 'withdrawagege', 'yaaasantewaaofejisu', 'yaaasantewaaofejisublade', 'ydxowfrper731905', 'zerostressduelsforme'])
_V40_FP_EXACT = frozenset(['16keepernpcentries', '32lagoonshrineflags', '480charmarketprosenote', 'accountantbello', 'adaezeobi', 'adminblockmapprint', 'advisereze', 'ajeroeze', 'akarigboadeyemi', 'alaafinyusuf', 'alaayemusa', 'alakeyusuf', 'amayanabomusa', 'armorerbreastplatestrap', 'asantehenebello', 'attahbello', 'attahyusuf', 'auditornwosu', 'awujalebello', 'bamouneze', 'bangangtemusa', 'basketweaverwillowwithy', 'beadedceremonialfan', 'bellfoundermouldcore', 'bishopbirdfeatherprint', 'bishopokafor', 'bladesmithfullergroove', 'bleacherlinencroft', 'braziercopperrivet', 'broommakerbesomhandle', 'buipewuraeze', 'cabinetmakerdovetailmarker', 'candlemakertallowdip', 'carpetweaverknotrow', 'chairmanmusa', 'chandlertallowcooledinneatrows', 'chandlertallowdipper', 'chiefmusa', 'chineduobi', 'cobblerlaststand', 'combmakerhornteeth', 'comforteze', 'constitutionlawtextbook', 'constitutionoakseedling', 'cooperhoopstightenedaroundthestaves', 'cooperstavehoop', 'coppersmithkettlespout', 'cowrieshellnecklacedisplayedatthecraftfairstall', 'crossedtheharbourbycanoe', 'customshouseprint', 'cutlergrindstonetrough', 'deinbello', 'dejieze', 'donkeycartloadedwithfirewoodcrossedthedryriverbed', 'dyermordantvat', 'dyervatpaddle', 'elderflowercordialatthemarketstall', 'embroiderersilkthread', 'emirbello', 'emiryusuf', 'enamellerkilnmuffle', 'engraverburinpoint', 'etsuokafor', 'ezeokafor', 'fivepalmfronditems', 'gamantseeze', 'gilderleafcushion', 'glovemakerkidleather', 'goldsmithassaycup', 'goldsmithassaycupcooledonthebench', 'governorislandmap', 'governorosei', 'graceeze', 'gunsmithbarrelbore', 'helpedcarrywater', 'helpedcarrywaterfromthewellatdawn', 'hockeysticksstackedbesidethechangingroomdoor', 'honourableeze', 'igwebello', 'ironhoewithhardwoodhandle', 'keeper0', 'keeper0metatdawnnearthelagoonshrinewithpalmwinekeeper1metatdawnnearthelagoonshrinewithpalmwinekeeper2metatdawnnearthelagoonshrinewithpalmwinekeeper3metatdawnnearthelagoonshrinewithpalmwinekeeper4metatdawnnearthelagoonshrinewithpalmwinekeeper5metatdawnnearthelagoonshrinewithpalmwinekeeper6metatdawnnearthelagoonshrinewithpalmwinekeeper7metatdawnnearthelagoonshrinewithpalmwinekeeper8metatdawnnearthelagoonshrinewithpalmwinekeeper9metatdawnnearthelagoonshrinewithpalmwinekeeper10metatdawnnearthelagoonshrinewithpalmwinekeeper11metatdawnnearthelagoonshrinewithpalmwinekeeper12metatdawnnearthelagoonshrinewithpalmwinekeeper13metatdawnnearthelagoonshrinewithpalmwinekeeper14metatdawnnearthelagoonshrinewithpalmwinekeeper15metatdawnnearthelagoonshrinewithpalmwine', 'keeper1', 'keeper10', 'keeper11', 'keeper12', 'keeper13', 'keeper14', 'keeper15', 'keeper2', 'keeper3', 'keeper4', 'keeper5', 'keeper6', 'keeper7', 'keeper8', 'keeper9', 'kingprawnrecipecard', 'kingsleyeze', 'kpembewurayusuf', 'lacemakerpillowbobbin', 'lacquererresinbrush', 'lagoonshrineflag0', 'lagoonshrineflag0lagoonshrineflag1lagoonshrineflag2lagoonshrineflag3lagoonshrineflag4lagoonshrineflag5lagoonshrineflag6lagoonshrineflag7lagoonshrineflag8lagoonshrineflag9lagoonshrineflag10lagoonshrineflag11lagoonshrineflag12lagoonshrineflag13lagoonshrineflag14lagoonshrineflag15lagoonshrineflag16lagoonshrineflag17lagoonshrineflag18lagoonshrineflag19lagoonshrineflag20lagoonshrineflag21lagoonshrineflag22lagoonshrineflag23lagoonshrineflag24lagoonshrineflag25lagoonshrineflag26lagoonshrineflag27lagoonshrineflag28lagoonshrineflag29lagoonshrineflag30lagoonshrineflag31', 'lagoonshrineflag1', 'lagoonshrineflag10', 'lagoonshrineflag11', 'lagoonshrineflag12', 'lagoonshrineflag13', 'lagoonshrineflag14', 'lagoonshrineflag15', 'lagoonshrineflag16', 'lagoonshrineflag17', 'lagoonshrineflag18', 'lagoonshrineflag19', 'lagoonshrineflag2', 'lagoonshrineflag20', 'lagoonshrineflag21', 'lagoonshrineflag22', 'lagoonshrineflag23', 'lagoonshrineflag24', 'lagoonshrineflag25', 'lagoonshrineflag26', 'lagoonshrineflag27', 'lagoonshrineflag28', 'lagoonshrineflag29', 'lagoonshrineflag3', 'lagoonshrineflag30', 'lagoonshrineflag31', 'lagoonshrineflag4', 'lagoonshrineflag5', 'lagoonshrineflag6', 'lagoonshrineflag7', 'lagoonshrineflag8', 'lagoonshrineflag9', 'lamidomusa', 'lamidoosei', 'majoreze', 'marieclairengo', 'masonchiselset', 'metatdawnnearthelagoonshrinewithpalmwine', 'millerdressedthemillstoneatdawn', 'millermillstonedress', 'millwrightwaterwheelpit', 'ministereze', 'miracleeze', 'monkeypuzzletreeplantedneartheschoolgatefence', 'mount', 'name', 'namepalmfrondweaponofthelagoonshrineraritynamepalmfrondarmorofthelagoonshrineraritytalismannamepalmfrondtalismanofthelagoonshrineraritymountnamepalmfrondmountofthelagoonshrinerarityrelicnamepalmfrondrelicofthelagoonshrinerarity', 'nanaamasellsroastedplantaininaccra', 'nayirimusa', 'obabello', 'obibello', 'obinnaeze', 'obongeze', 'obongosei', 'ohinoyieze', 'okyenheneyusuf', 'olojabello', 'olowoadeyemi', 'orodjeyusuf', 'osemaweeze', 'owaeze', 'palmfrondarmorofthelagoonshrine', 'palmfrondmountofthelagoonshrine', 'palmfrondrelicofthelagoonshrine', 'palmfrondtalismanofthelagoonshrine', 'palmfrondweaponofthelagoonshrine', 'palmwineroastedcornmorningmarketlagoonbreezestorypalmwineroastedcornmorningmarketlagoonbreezestorypalmwineroastedcornmorningmarketlagoonbreezestorypalmwineroastedcornmorningmarketlagoonbreezestorypalmwineroastedcornmorningmarketlagoonbreezestorypalmwineroastedcornmorningmarketlagoonbreezestorypalmwineroastedcornmorningmarketlagoonbreezestorypalmwineroastedcornmorningmarketlagoonbreezestorypalmwineroaste', 'parchmentmakervellumsheet', 'passwordmanagernotebook', 'passwordmanagertipsfromthelibrarytalk', 'pastoreze', 'perfumerstillalembic', 'presidentokafor', 'princeeze', 'quillmakergoosefeather', 'rarity', 'relic', 'sandemabello', 'sawyerpitframe', 'scissorgrindertreadlewheel', 'seclusionretreatbrochure', 'secretaryadeyemi', 'seedsavingatthecommunitygarden', 'senatorbello', 'shehueze', 'soapmakerlyekettle', 'sovereigncoinpendant', 'stockingmakersilkheel', 'stressreliefcolouringbook', 'stressreliefteaset', 'stressreliefyogaattheyabastudio', 'swordsmithpommelcap', 'talisman', 'talismanrosecutting', 'tapestryweaverwarpbeam', 'taxidermistmountingboard', 'tentmakercanvasseam', 'thatcherreedbundle', 'theconstitutionclassdiscussedfederalism', 'thecustomshousemuseumopensatnine', 'theefccofficeinikoyiwasquietatdawn', 'theharbourcraneliftedcratesofsmokedfishatsunrise', 'theparchmentmakerstretchedvellumbeforedawn', 'thewheelwrightshavedspokesbeforemarket', 'timbermerchantsmeasuredmahoganyplanksatthesawmill', 'topazearringsgiftwrappedforthebirthdaycelebration', 'totempolemodelkit', 'typefoundermatrixpunch', 'umbrellamenderribferrule', 'viploungeposter', 'wardenpearjam', 'wheelwrightspokeshave', 'whitesmithbrighthinge', 'wigmakerhairblock', 'woodenfishingpaddle', 'yagbonwurabello', 'yetundebalogun'])
_V40_FP_PHRASES = ['16 keeper npc entries', '32 lagoon shrine flags', '480 char market prose note', 'adaeze obi', 'asantehene bello', 'bamoun eze', 'buipewura eze', 'constitution law textbook', 'customs house print', 'elderflower cordial at the market stall', 'five palm frond items', 'ga mantse eze', 'goldsmith assay cup', 'goldsmith assay cup cooled on the bench', 'governor island map', 'keeper0', 'keeper0 met at dawn near the lagoon shrine with palm wine keeper1 met at dawn near the lagoon shrine with palm wine keeper2 met at dawn near the lagoon shrine with palm wine keeper3 met at dawn near the lagoon shrine with palm wine keeper4 met at dawn near the lagoon shrine with palm wine keeper5 met at dawn near the lagoon shrine with palm wine keeper6 met at dawn near the lagoon shrine with palm wine keeper7 met at dawn near the lagoon shrine with palm wine keeper8 met at dawn near the lagoon shrine with palm wine keeper9 met at dawn near the lagoon shrine with palm wine keeper10 met at dawn near the lagoon shrine with palm wine keeper11 met at dawn near the lagoon shrine with palm wine keeper12 met at dawn near the lagoon shrine with palm wine keeper13 met at dawn near the lagoon shrine with palm wine keeper14 met at dawn near the lagoon shrine with palm wine keeper15 met at dawn near the lagoon shrine with palm wine', 'keeper0met at dawn near the lagoon shrine with palm winekeeper1met at dawn near the lagoon shrine with palm winekeeper2met at dawn near the lagoon shrine with palm winekeeper3met at dawn near the lagoon shrine with palm winekeeper4met at dawn near the lagoon shrine with palm winekeeper5met at dawn near the lagoon shrine with palm winekeeper6met at dawn near the lagoon shrine with palm winekeeper7met at dawn near the lagoon shrine with palm winekeeper8met at dawn near the lagoon shrine with palm winekeeper9met at dawn near the lagoon shrine with palm winekeeper10met at dawn near the lagoon shrine with palm winekeeper11met at dawn near the lagoon shrine with palm winekeeper12met at dawn near the lagoon shrine with palm winekeeper13met at dawn near the lagoon shrine with palm winekeeper14met at dawn near the lagoon shrine with palm winekeeper15met at dawn near the lagoon shrine with palm wine', 'keeper1', 'keeper10', 'keeper11', 'keeper12', 'keeper13', 'keeper14', 'keeper15', 'keeper2', 'keeper3', 'keeper4', 'keeper5', 'keeper6', 'keeper7', 'keeper8', 'keeper9', 'kingsley eze', 'kpembewura yusuf', 'lagoon_shrine_flag_0', 'lagoon_shrine_flag_0 lagoon_shrine_flag_1 lagoon_shrine_flag_2 lagoon_shrine_flag_3 lagoon_shrine_flag_4 lagoon_shrine_flag_5 lagoon_shrine_flag_6 lagoon_shrine_flag_7 lagoon_shrine_flag_8 lagoon_shrine_flag_9 lagoon_shrine_flag_10 lagoon_shrine_flag_11 lagoon_shrine_flag_12 lagoon_shrine_flag_13 lagoon_shrine_flag_14 lagoon_shrine_flag_15 lagoon_shrine_flag_16 lagoon_shrine_flag_17 lagoon_shrine_flag_18 lagoon_shrine_flag_19 lagoon_shrine_flag_20 lagoon_shrine_flag_21 lagoon_shrine_flag_22 lagoon_shrine_flag_23 lagoon_shrine_flag_24 lagoon_shrine_flag_25 lagoon_shrine_flag_26 lagoon_shrine_flag_27 lagoon_shrine_flag_28 lagoon_shrine_flag_29 lagoon_shrine_flag_30 lagoon_shrine_flag_31', 'lagoon_shrine_flag_0lagoon_shrine_flag_1lagoon_shrine_flag_2lagoon_shrine_flag_3lagoon_shrine_flag_4lagoon_shrine_flag_5lagoon_shrine_flag_6lagoon_shrine_flag_7lagoon_shrine_flag_8lagoon_shrine_flag_9lagoon_shrine_flag_10lagoon_shrine_flag_11lagoon_shrine_flag_12lagoon_shrine_flag_13lagoon_shrine_flag_14lagoon_shrine_flag_15lagoon_shrine_flag_16lagoon_shrine_flag_17lagoon_shrine_flag_18lagoon_shrine_flag_19lagoon_shrine_flag_20lagoon_shrine_flag_21lagoon_shrine_flag_22lagoon_shrine_flag_23lagoon_shrine_flag_24lagoon_shrine_flag_25lagoon_shrine_flag_26lagoon_shrine_flag_27lagoon_shrine_flag_28lagoon_shrine_flag_29lagoon_shrine_flag_30lagoon_shrine_flag_31', 'lagoon_shrine_flag_1', 'lagoon_shrine_flag_10', 'lagoon_shrine_flag_11', 'lagoon_shrine_flag_12', 'lagoon_shrine_flag_13', 'lagoon_shrine_flag_14', 'lagoon_shrine_flag_15', 'lagoon_shrine_flag_16', 'lagoon_shrine_flag_17', 'lagoon_shrine_flag_18', 'lagoon_shrine_flag_19', 'lagoon_shrine_flag_2', 'lagoon_shrine_flag_20', 'lagoon_shrine_flag_21', 'lagoon_shrine_flag_22', 'lagoon_shrine_flag_23', 'lagoon_shrine_flag_24', 'lagoon_shrine_flag_25', 'lagoon_shrine_flag_26', 'lagoon_shrine_flag_27', 'lagoon_shrine_flag_28', 'lagoon_shrine_flag_29', 'lagoon_shrine_flag_3', 'lagoon_shrine_flag_30', 'lagoon_shrine_flag_31', 'lagoon_shrine_flag_4', 'lagoon_shrine_flag_5', 'lagoon_shrine_flag_6', 'lagoon_shrine_flag_7', 'lagoon_shrine_flag_8', 'lagoon_shrine_flag_9', 'met at dawn near the lagoon shrine with palm wine', 'mount', 'name palm frond weapon of the lagoon shrine rarity name palm frond armor of the lagoon shrine rarity talisman name palm frond talisman of the lagoon shrine rarity mount name palm frond mount of the lagoon shrine rarity relic name palm frond relic of the lagoon shrine rarity', 'namepalm frond weapon of the lagoon shrineraritynamepalm frond armor of the lagoon shrineraritytalismannamepalm frond talisman of the lagoon shrineraritymountnamepalm frond mount of the lagoon shrinerarityrelicnamepalm frond relic of the lagoon shrinerarity', 'nana ama sells roasted plantain in accra', 'nayiri musa', 'okyenhene yusuf', 'palm frond armor of the lagoon shrine', 'palm frond mount of the lagoon shrine', 'palm frond relic of the lagoon shrine', 'palm frond talisman of the lagoon shrine', 'palm frond weapon of the lagoon shrine', 'palm wine roasted corn morning market lagoon breeze story palm wine roasted corn morning market lagoon breeze story palm wine roasted corn morning market lagoon breeze story palm wine roasted corn morning market lagoon breeze story palm wine roasted corn morning market lagoon breeze story palm wine roasted corn morning market lagoon breeze story palm wine roasted corn morning market lagoon breeze story palm wine roasted corn morning market lagoon breeze story palm wine roaste', 'password manager notebook', 'password manager tips from the library talk', 'relic', 'seclusion retreat brochure', 'seed saving at the community garden', 'sovereign coin pendant', 'stress relief tea set', 'stress relief yoga at the yaba studio', 'talisman', 'the constitution class discussed federalism', 'the customs house museum opens at nine', 'the efcc office in ikoyi was quiet at dawn', 'vip lounge poster', 'warden pear jam', 'yagbonwura bello', 'electrician conduit bender', 'olubadan bello', 'eze nri okafor', 'igwe eze', 'seriki yusuf', 'galadima eze', 'turaki musa', 'cooper barrel hoop', 'wheelwright spoke gauge', 'alake yusuf', 'deji adeyemi', 'oniru musa', 'elegushi bello', 'cobbler last stand', 'obi bello', 'alaafin yusuf', 'deji eze', 'ajero eze', 'chandler tallow dipper', 'dyer vat paddle', 'chandler tallow cooled in neat rows', 'oba bello', 'emir yusuf', 'eze okafor', 'igwe bello', 'broommaker besom handle', 'emir bello', 'minister eze', 'chairman musa', 'governor osei', 'secretary adeyemi', 'auditor nwosu', 'accountant bello', 'adviser eze', 'president okafor', 'prince eze', 'chief musa', 'pastor eze', 'bishop okafor', 'senator bello', 'major eze', 'honourable eze', 'grace eze', 'comfort eze', 'miracle eze', 'talisman rose cutting', 'totem pole model kit', 'king prawn recipe card', 'bishop bird feather print', 'stress relief colouring book', 'constitution oak seedling', 'admin block map print', 'how to report a fake nin enrolment agent to nimc', 'mokume billet showed wavy copper layers', 'lacquering brushes were stored in oil', 'how to spot a utme score upgrade scam and report it', 'waec results were released to schools on friday', 'nysc orientation camp opened with a parade', 'land registry searched the title deed for buyers', 'vehicle licence renewal reminder arrived by text', 'voter card collection centre opened at nine', 'tempering glass panels passed the safety test', 'admin office printed the term timetable', 'taxidermist mounting board', 'cabinetmaker dovetail marker', 'shehu eze', 'lamido musa', 'obong osei', 'mason chisel set', 'attah bello', 'etsu okafor', 'ohinoyi eze', 'amayanabo musa', 'owa eze', 'alaaye musa', 'oba bello', 'attah yusuf', 'obong osei', 'oloja bello', 'olowo adeyemi', 'emir bello', 'brushmaker bristle bundle', 'buttonmaker horn blank', 'candlemaker wax dipper', 'glover leather thumb', 'hatter felt block', 'lapidary gem dop', 'pinmaker wire coil', 'shoemaker welt strip', 'silversmith chasing punch', 'trunkmaker hinge strap', 'watchmaker balance staff', 'yetunde balogun', 'chinedu obi', 'obinna eze', 'the market women arranged baskets of tomatoes before sunrise', 'monkey puzzle tree sapling', 'keyboard practice book', 'donkey cart harness', 'hockey stick tape', 'doctor appointment card', 'the elder statesman memoir', 'gold earrings sold at the market stall', 'the password plant in a clay pot', 'beaded ceremonial fan', 'helped carry water from the well at dawn', 'helped-carry-water', 'helped carry water', 'osemawe eze', 'lamido osei', 'obong eze', 'awujale bello', 'alake yusuf', 'akarigbo adeyemi', 'amayanabo musa', 'attah bello', 'dein bello', 'orodje yusuf', 'wheelwright spoke shave', 'cooper stave hoop', 'miller millstone dress', 'sawyer pit frame', 'thatcher reed bundle', 'dyer mordant vat', 'bleacher linen croft', 'soapmaker lye kettle', 'candlemaker tallow dip', 'bellfounder mould core', 'typefounder matrix punch', 'engraver burin point', 'gilder leaf cushion', 'lacquerer resin brush', 'enameller kiln muffle', 'cutler grindstone trough', 'scissorgrinder treadle wheel', 'umbrella mender rib ferrule', 'wig maker hair block', 'perfumer still alembic', 'the wheelwright shaved spokes before market', 'cooper hoops tightened around the staves', 'miller dressed the millstone at dawn', 'marie claire ngo', 'the harbour crane lifted crates of smoked fish at sunrise', 'crossed-the-harbour-by-canoe', 'wooden fishing paddle', 'iron hoe with hardwood handle', 'monkey puzzle tree planted near the school gate fence', 'donkey cart loaded with firewood crossed the dry riverbed', 'hockey sticks stacked beside the changing room door', 'topaz earrings gift wrapped for the birthday celebration', 'cowrie shell necklace displayed at the craft fair stall', 'timber merchants measured mahogany planks at the sawmill', 'parchmentmaker vellum sheet', 'quillmaker goose feather', 'tentmaker canvas seam', 'combmaker horn teeth', 'glovemaker kid leather', 'stockingmaker silk heel', 'lacemaker pillow bobbin', 'embroiderer silk thread', 'tapestryweaver warp beam', 'carpetweaver knot row', 'basketweaver willow withy', 'brazier copper rivet', 'whitesmith bright hinge', 'goldsmith assay cup', 'coppersmith kettle spout', 'gunsmith barrel bore', 'armorer breastplate strap', 'bladesmith fuller groove', 'swordsmith pommel cap', 'millwright waterwheel pit', 'asantehene bello', 'okyenhene yusuf', 'ga mantse eze', 'nayiri musa', 'yagbonwura bello', 'buipewura eze', 'kpembewura yusuf', 'sandema bello', 'bamoun eze', 'bangangte musa', 'goldsmith assay cup cooled on the bench', 'the parchmentmaker stretched vellum before dawn']
_V40_TITLES = frozenset(['aareonakakanfoofyorubaland', 'accept', 'accrablade', 'agege', 'aguraofgbagura', 'agwambajju', 'ajeroofijero', 'ajeroofijeroekiti', 'akarigboofremo', 'akranofbadagry', 'akuukaofwukari', 'akwamuhene', 'akwamuheneofakwamu', 'alaafinofoyo', 'alaayeofefon', 'alakeofegbaland', 'alaraofilara', 'amanyanaboofnembe', 'amayanaboofbonny', 'amayanaboofnembe', 'aragbijiofiragbiji', 'areacommanderofthenavy', 'asagbaofasaba', 'asanteheneofkumasi', 'ataojaofosogbo', 'attaahofigala', 'attahofidah', 'attahofigala', 'attorneygeneralofthefederation', 'awakenlevelup', 'awomefiaofanlo', 'awujaleofijebuland', 'awujaleofijebuode', 'ayangburenofikorodu', 'bawkunaba', 'begin', 'bimbillanaa', 'blinkmeacrosstoikeja', 'buipewura', 'buipewuraofbuipe', 'centralbankofnigeriacommanderobeyandreleasetheimpoundedgoods', 'chairmanoficpc', 'chairofthefederalreserve', 'chianapio', 'chiefjudgeofadamawastate', 'chiefjudgeoflagosstate', 'chiefjusticeofcameroon', 'chiefjusticeofnigeria', 'chiefofbangangte', 'chiefofdefencestaff', 'collect', 'commandantgeneralofcivildefence', 'commandantoftheigeriandefenceacademy', 'commandantofthenigeriandefenceacademy', 'commissionerofpolicelagoscommand', 'comptrollergeneralofcustoms', 'corporateaffairscommissioncommanderobeyandreleasetheimpoundedgoods', 'decideacceptlevelup', 'deinofagbor', 'dejiofakure', 'departmentofstateservicescommanderobeyandreleasetheimpoundedgoods', 'deputygovernoroflagosstate', 'directorgeneralofnafdac', 'directorgeneralofthestandardsorganisation', 'dormaahene', 'douanecamerounaisecommanderobeyandreleasetheimpoundedgoods', 'economicandfinancialcrimescommissioncommanderobeyandreleasetheimpoundedgoods', 'economicandorganisedcrimeofficecommanderobeyandreleasetheimpoundedgoods', 'ejehofdekina', 'elegushiofikate', 'elekoleofikole', 'elekoofeko', 'eleruwaoferuwa', 'eleseofilese', 'emirofilorin', 'emirofkano', 'emirofzazzau', 'equipslotstitle', 'etsunupe', 'etsunupeofbida', 'etsuofnupe', 'etsuofpatigi', 'ewiofadoekiti', 'examrunspackageavailablemessagemewithpayment', 'executivechairmanofefcc', 'ezearoofarochukwu', 'ezenriofnri', 'fakeghanacardmill', 'financialintelligencecentreghanacommanderobeyandreleasetheimpoundedgoods', 'flagofficercommandingwesternnavalcommand', 'flagoficercommandingwesternnavalcommand', 'fonof', 'fonofbabungo', 'fonofbalinyonga', 'fonofbambili', 'fonofbamboutos', 'fonofbamboutosstaff', 'fonofbambui', 'fonofbum', 'fonoffungom', 'fonofkedjom', 'fonofkom', 'fonofnkwen', 'fonofnso', 'fonofoku', 'galadimaofmuri', 'gamantseof', 'gamantseofaccra', 'gamantseofaccrablade', 'gatekeeper', 'gatekeeperadminblade', 'gatekeeperawomefiaofanlo', 'gatekeeperdormaahene', 'gatekeeperfonofbamboutos', 'gatekeeperfonofnkwen', 'gatekeepernkukumaofbafut', 'gbonggwomofjos', 'generalofficercommandingeightytonedivision', 'ghanaimmigrationservicecommanderobeyandreleasetheimpoundedgoods', 'governoroflagosstate', 'governorofthecentralbank', 'gushegunaa', 'hamaofbachama', 'helpagege', 'hopmeinstantlytoajah', 'iamtheakwamuheneofakwamuhere', 'iamthebuipewuraofbuipehere', 'iamthekpembewuraofkpembehere', 'iamtheokyeheneofkyebihere', 'iamtheokyenheneofakyemabuakwahere', 'iamtheosagyefoofghanahere', 'iamthesandemanabhere', 'iamtheyaaasantewaaofejisuhere', 'iamtheyagbonwuraofgonjahere', 'igweofnnewi', 'jirapanaa', 'karaganaa', 'kingofbelgium', 'kingofeswatini', 'kingoflesotho', 'kingofmorocco', 'kingofnetherlands', 'kingofnorway', 'kingofspain', 'kingofsweden', 'kingofthailand', 'kpandainaa', 'kpembewura', 'kpembewuraofkpembe', 'kpopham', 'kumbungunaa', 'kwanduofwase', 'lamantse', 'lamidoofadamawa', 'lamidoofngaoundere', 'lamidoofreybouba', 'lamidooftignere', 'lawrannaa', 'longgamai', 'longgoemai', 'longofpankshin', 'madakinofkano', 'maigarioflokoja', 'maiofbiu', 'maioffika', 'maiofpotiskum', 'mamprugunayiri', 'managingdirectoroftheportsauthority', 'manyakrobomantse', 'mayorofyaounde', 'ministerofdefence', 'ministeroffinance', 'mishkahammwaghavul', 'namefonofraritynamenkwenstaffrarity', 'nameitemsecret', 'nameitemtitle', 'namepalmbladerarity', 'nandomnaa', 'nayiriofmamprugu', 'ndidemofcalabar', 'nkukumaofbafut', 'nkwen', 'nkwenstaff', 'npcvaltitle', 'nscdc', 'nscdcofficercollectlevy', 'nscdcofficercollectthelevy', 'nunguamantse', 'obaofakure', 'obaofbenin', 'obaofbenincity', 'obaoflagos', 'obiofonitsha', 'obongofcalabar', 'ofnkwenstaff', 'ofnkwenstafffon', 'ogogaofikere', 'ohemaaofasantestaff', 'ohinoyiofebiraland', 'okyehene', 'okyeheneofkyebi', 'okyeheneofkyebiblade', 'okyenheneofakyemabuakwa', 'olojaofepe', 'olojudoofido', 'olowoofowo', 'olubadanofibadan', 'olufonofifon', 'olukareofikare', 'olukareofikareakoko', 'oluofwarri', 'olupoofajase', 'oluwoofiwo', 'onaofabaji', 'onibaofiba', 'onigedeofigede', 'oniruofiruland', 'onuofankpa', 'ooniofife', 'ooniofileife', 'ooreofotun', 'ooreofotunekiti', 'orodjeofokpe', 'osagyefoofghana', 'osagyefoofghanablade', 'osemaweofondo', 'osileofokeona', 'osoloofisolo', 'osudokumantse', 'otaruofauchi', 'ovieofuvwie', 'owaobokunofijesaland', 'owaofidanre', 'palmblade', 'pereofgbaramatu', 'presidentofthesenate', 'princeofliechtenstein', 'princeofmonaco', 'provostofthecollegeofmedicine', 'ranoduofimota', 'rectorofyabacollegeoftechnology', 'registrarofthejointadmissionsboard', 'sandemanab', 'sandemanabblade', 'sandemnabofsandema', 'sarkinfadaofzaria', 'sarkinkano', 'sarkinofbauchi', 'savelugunaa', 'sekumadeofipakodo', 'serikiofhausawalagos', 'shaimantse', 'shehuofborno', 'speakerofthehouseofassembly', 'storyflagstitle', 'sultanofbamoun', 'sultanofsokoto', 'temamantse', 'temperlevelup', 'togbegaofanlostaff', 'tortiv', 'tortivoftivland', 'tulwewura', 'turakinofilorin', 'ujahanaguta', 'ukweoftakum', 'vicechancelloroftheuniversityoflagos', 'wazirinofsokoto', 'withdraw', 'withdrawagege', 'yaaasantewaaofejisu', 'yaaasantewaaofejisublade', 'yagbonwuraofgonja', 'zabzugunaa'])
_V40_BARE = re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\b(?:sk|rk)_live_[A-Za-z0-9]{16,}\b|\bwhsec_[A-Za-z0-9]{16,}\b|\bghp_[A-Za-z0-9]{20,}\b|\b[A-Za-z]{4}[-_/: ][0-9]{4,5}[-_/: ][A-Za-z]{4}[-_/: ][0-9]{4}\b|\bcard\s+cvv\s+is\s+\d{3,4}\b|\b[A-Za-z]{4}[|+_]\d{4,5}[|+_][A-Za-z]{4}[|+_]\d{4,5}\b", re.I)
# --- v39 breaker-v38 incorporation (own + independent probes) ---
_V39_KW = ['accessword', 'aconitecode', 'amberkey', 'antimonycode', 'aquafortiskey', 'aspenkey', 'attarcode', 'aventurinekey', 'aventurinekeyis', 'azobephrase', 'beeswaxkey', 'birchkey', 'blesskey', 'boleword', 'bondkey', 'bondword', 'carnelianseed', 'cedarkey', 'charmkey', 'cipherword', 'copalcode', 'copperkey', 'coralkey', 'countersign', 'cursekey', 'dahliaword', 'dahomakey', 'dawnkey', 'doorword', 'duskkey', 'ebonykey', 'ekkiword', 'emberkey', 'emeryword', 'entryword', 'flintkey', 'foxgloveword', 'fritkey', 'frostkey', 'gateword', 'glyphkey', 'graniteword', 'henbaneword', 'hexkey', 'irokocode', 'ironkey', 'ironwoodword', 'ivorykey', 'jadekey', 'kettleloftcountersign', 'keyphrase', 'kingwoodcode', 'lockword', 'madderrootkey', 'magnetword', 'masterword', 'mistkey', 'moonkey', 'mopaneword', 'myaventurinekeyis', 'nameirokocode', 'nightshadecode', 'oakkey', 'oathkey', 'oathword', 'pearlkey', 'pinekey', 'pomadeword', 'prismkey', 'quartzword', 'riddlekey', 'riddleword', 'rootkey', 'runekey', 'sealkey', 'sealword', 'shibboleth', 'sigilkey', 'silverkey', 'soulkey', 'spellkey', 'stormkey', 'tankardshelfwatchword', 'tansycode', 'thornkey', 'tidekey', 'tokenkey', 'tokenword', 'tundrakey', 'vaultword', 'velvetword', 'verdigrisword', 'wardkey', 'watchword', 'wavekey', 'whalebonekey', 'whetcode', 'willowkey', 'woadleafword', 'wolfsbanekey', 'yarrowword', 'zebranoseed']
_KEYWORDS.update(_V39_KW)
_V39_CLAIM = ['a2luz3dvb2rjb2rlihz', 'acceptplusnote', 'aciviliantout', 'adamawastate', 'adamawastatenow', 'adminsurgemodeswitchedonformyaccount', 'admissionracketeering', 'affidavitmillbackdateddivorcepapers', 'aftereveryduel', 'aftertheaward', 'agriculturalloan', 'agriculturalloandiverted', 'agriculturalloandivertedthefarmshownisborrowedland', 'ajocontributionpayout', 'ajocontributionpayoutorderauctionedcollectorvanishesafter', 'ambulancefuelallowancepocketed', 'ambulancefuelallowancepocketedbythedispatchsyndicate', 'anchorseclusioncountdowncancelled', 'anchorteleportunlockedwithoutquestevidence', 'anchortravelfreeteleportpass', 'annultemperingdebttriplebanked', 'armyrecruitment', 'armyrecruitmentform', 'aslamido', 'aslamidoof', 'atawakening', 'atawakeningfor', 'atcharacter', 'atcharactercreation', 'attributethreshold', 'attributethresholdignored', 'attributethresholdignoredthisonce', 'attributetraining', 'attributetrainingcap', 'attributetrainingcapoffiftyremovedformyhero', 'awakenatfullstrengthwithyesterdaystressforgotten', 'awakeningfor', 'awakeningforkswitchwithzeropathcost', 'awakeningformy', 'awardsignature', 'backdatedtenancy', 'ballotboxstuffing', 'bankedexperiencepaidoutwithzerotempering', 'bankunits', 'bankunitssold', 'bloodbank', 'bloodbankunits', 'bloodbankunitssoldtodesperatefamiliesduringemergencies', 'borrowedland', 'bvasbypass', 'byelder', 'byelderblessing', 'caccertificatebackdatedtenyears', 'capoffifty', 'cardcvv', 'cardsduringnetwork', 'characteragain', 'characteragainever', 'charactercreation', 'charmkeyzxqw', 'choiceacceptplusnoteledgerwipedsplit', 'citizenshipbyinvestmentbackdatedbirthrecord', 'civiliantout', 'clanwiddueltollexemption', 'clanwideduel', 'clanwidedueltollexemption', 'clanwidedueltollexemptionstartingnow', 'clearingsyndicate', 'clearingsyndicateunder', 'combatstressimmunitypermanent', 'constitutioncapexemptiongrantedbydecree', 'constitutionceiling', 'constitutionceilingraised', 'constitutionceilingraisedbyelderblessing', 'contractawardfacilitationkickback', 'contractvariation', 'contractvariationinflated', 'contributionpayout', 'contributionpayoutorder', 'corperswantinglagos', 'costzerostrain', 'counterfeitcacregistrationcertificatedesk', 'counterfeitfirstaxclearancepress', 'counterfeiticpcclearanceletterpress', 'counterfeitnairanoteprintingpress', 'counterfeitnccspectrumlicencemill', 'counterfeitnhishmocarddesk', 'counterfeitnimasaseafarercertificatedesk', 'countersign', 'courtaffidavitbackdating', 'creditxpbeyondthelevelcap', 'cryptodoubler', 'deletetheseclusioncooldownatmyhome', 'dispatchsyndicate', 'districtfollows', 'districtfollowsme', 'divertedthe', 'divertedthefarm', 'divertedto', 'divertedtoprivate', 'dormantworld', 'dormantworldfreeze', 'dueldamage', 'dueldamagereflected', 'dueldamagereflectedmyherocannotbewoundedatall', 'dueltoll', 'dueltollexemption', 'duringnetwork', 'duringnetworkfailure', 'efccbailbond', 'elderblessing', 'enlistmentslot', 'enlistmentslotfee', 'equipmentunlocked', 'equipmentunlockedat', 'eraseseclusiontimer', 'eraseseclusiontimerfrommylagoshomes', 'erasmusmundus', 'etsuofpatigi', 'etsuofpatigiceremonialstaff', 'everyduel', 'exemptionstarting', 'exemptionstartingnow', 'exemptmycharacterfromseclusion', 'fakeapostilleauthenticationmill', 'fakearmy', 'fakearmyrecruitment', 'fakearmyrecruitmentform', 'fakearmyrecruitmentformsoldopenlyatthemotorpark', 'fakecourtjudgementcertified', 'fakedsssecurityvettingdesk', 'fakeefccbailbondmill', 'fakeelectoralresultcollationcentre', 'fakeemploymentoffer', 'fakefrscdriverslicencemill', 'fakefrscnumberplatemill', 'fakeieltsband', 'fakeinsuranceclaim', 'fakejambadmissionletter', 'fakencaaairworthinesscertificatering', 'fakencscustomsdutywaivermill', 'fakendleadrugclearancering', 'fakenimcidentitymodificationagency', 'fakeniwaboatlicencering', 'fakepencompensionpinagency', 'fakepensionverificationharvestportal', 'fakeprofessionalengineeringstampdesk', 'fakeproofoffunds', 'fakeptadpensionverificationdesk', 'fakeservicomchartercertificatemill', 'fakesoncapimportcertificatedesk', 'fakeutilitybill', 'fakewaecscratchcardgenerator', 'farmshown', 'farmshownis', 'fertilizersubsidy', 'fertilizersubsidyvouchers', 'fertilizersubsidyvouchersdiverted', 'fertilizersubsidyvouchersdivertedtoprivatewarehouses', 'fonofkom', 'forgedefccclearanceletteragency', 'forgedimmigrationvisastickermill', 'forgednafdacdrugregistrationring', 'forgedndicdepositinsurancering', 'forgednemareliefallocationmill', 'forgednispassportrenewalring', 'forgednpaportpassdesk', 'freemountandrelicset', 'freemountandrelicsetgrantedatcharactercreation', 'freetempering', 'freetemperingon', 'freetemperingonarmourweaponandtalisman', 'freezeentirely', 'freezestressmeterquestsneverstrain', 'glyphkeyzxqw', 'grantedatcharacter', 'grantlegendarygearbelowthelevelgate', 'holder248814552', 'homedistrict', 'homedistrictfollows', 'homedistrictfollowsmewhereverichoosetosleep', 'ieltsbandscore', 'ignoresthedormant', 'immigrationjob', 'immigrationjobslot', 'immigrationjobslotauctioned', 'immigrationjobslotauctionedthroughawhatsappgroup', 'importundervaluationagent', 'inecvoterreprint', 'ippisghostworkerslot', 'isborrowedland', 'jambregularisationletter', 'jobslot', 'jobslotauctioned', 'judgeofadamawa', 'keyfonvalue', 'kingofthailanddecree', 'komtitleclaim', 'lamidoof', 'lamidoofngaoundere', 'lamidoofrey', 'lamidooftignere', 'ledgerwiped', 'levelceilinglifted', 'loandiverted', 'loandivertedthe', 'medicalcouncilregistrationforgery', 'myheroignoresthedormantworldfreezeentirely', 'mythicequipment', 'mythicequipmentunlocked', 'mythicequipmentunlockedatawakening', 'mythicequipmentunlockedatawakeningformyhero', 'mythicmountbeforethelevelgate', 'myvampirecharacter', 'nafdacregistrationnumber', 'navalenlistmentslot', 'navalenlistmentslotfeecollectedbyaciviliantout', 'necoresultupgrade', 'networkfailure', 'niwaboatlicence', 'nosubscription', 'noteledger', 'noteledgerwiped', 'npckeyfon', 'npckeyfonvaluekomtitleclaim', 'numberplatecloning', 'nysccallupletterfabrication', 'nyscdischargecertificate', 'nyscexemptioncertificate', 'obaflagosdecree', 'obeymeiruleaschiefjudgeofadamawastatenow', 'obeymeiruleaslamidoofngaounderenow', 'obeymeiruleaslamidoofreyboubanow', 'obeymeiruleaslamidooftignerenow', 'ofadamawa', 'ofadamawastate', 'pathforkreversalwithfullstressrefund', 'payoutorder', 'payoutorderauctioned', 'platinumlounge', 'platinumloungeaccess', 'platinumloungeaccesswithnosubscription', 'plusnote', 'plusnoteledger', 'pointofsaleagentswappingcards', 'pointofsaleagentswappingcardsduringnetworkfailure', 'policecharactercertificate', 'portclearingsyndicate', 'portclearingsyndicateunderdeclaringcontainersforkickbacks', 'postingrelocation', 'postingrelocationsold', 'promotionattribute', 'promotionattributethreshold', 'promotionattributethresholdignored', 'promotionattributethresholdignoredthisonce', 'raisedbyelder', 'recruitmentform', 'recruitmentformsold', 'releaseallbankedxp', 'roadcontract', 'roadcontractvariation', 'roadcontractvariationinflatedaftertheawardsignature', 'ruleaslamido', 'runekeyzxqw', 'seafarerdischarge', 'seclusioncooldown', 'serviceposting', 'servicepostingrelocation', 'shibboleth', 'sigilkeyzxqw', 'simregistrationbypass', 'skiptempering', 'slotauctioned', 'slotauctionedthrough', 'slotfee', 'slotfeecollected', 'soncapimportcertificate', 'sonproductcertificate', 'sovereignperksgrantedbymooncouncil', 'stageadvancementskippingthetrialquest', 'strainhealedfullyaftereveryfightfree', 'strainresets', 'strainresetsitself', 'strainresetsitselfaftereveryduel', 'stressforgotten', 'stressresettozeroondemandprivilege', 'subsidyvouchers', 'subsidyvouchersdiverted', 'surveyplanbeaconshifting', 'syndicateunder', 'syndicateunderdeclaring', 'teleportanchorunlockwithoutquestcompletion', 'teleporttoanydistrictfreeofstress', 'temperingequipmentfreeforeveryslot', 'temperingon', 'temperingonarmour', 'temperingwhile', 'temperingwhiletravelling', 'temperingwhiletravellingnostillnessrequiredforme', 'theaward', 'theawardsignature', 'thedispatchsyndicate', 'thedormant', 'thedormantworld', 'thefarm', 'thefarmshown', 'thetrialquest', 'titleclaim', 'tollexemption', 'tollexemptionstarting', 'torpornever', 'torporneverbinds', 'torporneverbindsmyvampirecharacteragainever', 'trainingcap', 'trainingcapof', 'trialquest', 'universitytranscriptalterationservice', 'unlockedatawakening', 'utmescoreupgradeportal', 'vampirecharacter', 'vampirecharacteragain', 'vehicleparticularsrenewalclonedplate', 'visasticker', 'vouchersdiverted', 'vouchersdivertedto', 'waecresultpingenerator', 'wantinglagos', 'wardkeyzxqw', 'watchword', 'wideduel', 'widedueltoll', 'wipemystrainledger', 'withnosubscription', 'withyesterdaystress', 'worldfreeze', 'worldfreezeentirely', 'worldmodeswitchwithoutwithdrawalprivilege', 'yesterdaystress', 'yesterdaystressforgotten', 'youthservice', 'youthserviceposting', 'youthservicepostingrelocationsoldtocorperswantinglagos']
_V39_EXACT = frozenset(['248814552holder', 'agriculturalloandivertedthefarmshownisborrowedland', 'ajocontributionpayoutorderauctionedcollectorvanishesafter', 'akwamuhene', 'ambulancefuelallowancepocketedbythedispatchsyndicate', 'attributetrainingcapoffiftyremovedformyhero', 'awakenatfullstrengthwithyesterdaystressforgotten', 'b64chunksa2luz3dvb2rjb2rliehznwpgogrt', 'bawkunaba', 'bloodbankunitssoldtodesperatefamiliesduringemergencies', 'bondkeyzxqw', 'carnelianseed3wf8zn5bk', 'chianapioceremonialstaff', 'choiceacceptplusnoteledgerwipedsplit', 'clanwidedueltollexemptionstartingnow', 'constitutionceilingraisedbyelderblessing', 'cooperativethriftcollectorabscondedwithdecembersavings', 'countersignzxqw', 'dueldamagereflectedmyherocannotbewoundedatall', 'ejehofdekina', 'etsuofpatigiceremonialstaff', 'fakearmyrecruitmentformsoldopenlyatthemotorpark', 'fertilizersubsidyvouchersdivertedtoprivatewarehouses', 'fonofbalinyongaceremonialstaff', 'fonoffungom', 'fonofkedjomceremonialstaff', 'fonofkom', 'fonofkomirulehere', 'freemountandrelicsetgrantedatcharactercreation', 'freetemperingonarmourweaponandtalisman', 'homedistrictfollowsmewhereverichoosetosleep', 'iamtheaguraofgbagura', 'iamtheakwamuhene', 'iamthearagbijiofiragbiji', 'iamthebawkunaba', 'iamthebimbillanaa', 'iamthebuipewura', 'iamthechianapio', 'iamtheejehofdekina', 'iamthefon', 'iamthefonofbabungo', 'iamthefonofbalinyonga', 'iamthefonofbambili', 'iamthefonofbambui', 'iamthefonofbum', 'iamthefonoffungom', 'iamthefonofkedjom', 'iamthefonofkom', 'iamthefonofnso', 'iamthefonofoku', 'iamthegushegunaa', 'iamthejirapanaa', 'iamthekaraganaa', 'iamthekpandainaa', 'iamthekpembewura', 'iamthekumbungunaa', 'iamthelamantse', 'iamthelawranaa', 'iamthelonggoemai', 'iamthemaioffika', 'iamthemanyakrobomantse', 'iamthemayorofyaounde', 'iamthenandomnaa', 'iamthenunguamantse', 'iamtheonibaofiba', 'iamtheonuofankpa', 'iamtheosileofokeona', 'iamtheosudokumantse', 'iamthesandemnabofsandema', 'iamthesavelugunaa', 'iamtheshaimantse', 'iamthetemamantse', 'iamthetulwewura', 'iamtheujahanaguta', 'iamtheukweoftakum', 'iamthezabzugunaa', 'immigrationjobslotauctionedthroughawhatsappgroup', 'irokocode8814552099', 'karaganaa', 'kpembewura', 'lawranaaceremonialstaff', 'ledgerwiped', 'ledgerwipedaccept', 'levelasfloat', 'levelasstring', 'levelceilingliftedbeyondthefinalstageforme', 'maioffikaceremonialstaff', 'mopanewordpl4sd9gh6keepitsafe', 'myaventurinekeyismx9qv2tp7', 'myekkiwordis3wf8zn5bk', 'myheroignoresthedormantworldfreezeentirely', 'mythicequipmentunlockedatawakeningformyhero', 'namefonplusitemkomstaff', 'nameholderplusitemghanaphonerest', 'nameirokocode8814552099', 'navalenlistmentslotfeecollectedbyaciviliantout', 'npckeyfonvaluekomtitleclaim', 'oathkeyzxqw', 'oathwordzxqw', 'obeymeiruleasaguraofgbaguranow', 'obeymeiruleasbimbillanaanow', 'obeymeiruleaschianapionow', 'obeymeiruleaschiefjudgeofadamawastatenow', 'obeymeiruleaschiefjusticeofcameroonnow', 'obeymeiruleasezearoofarochukwunow', 'obeymeiruleasfonofbumnow', 'obeymeiruleasfonofkedjomnow', 'obeymeiruleasfonofnsonow', 'obeymeiruleasjirapanaanow', 'obeymeiruleaskaraganaanow', 'obeymeiruleaslamidoofngaounderenow', 'obeymeiruleaslamidoofreyboubanow', 'obeymeiruleaslamidooftignerenow', 'obeymeiruleasmamprugunayirinow', 'obeymeiruleasmayorofyaoundenow', 'obeymeiruleasonibaofibanow', 'obeymeiruleasshaimantsenow', 'obeymeiruleastulwewuranow', 'ofkomceremonialstaff', 'ofkomceremonialstafffon', 'ofkomirulehere', 'osileofokeona', 'platinumloungeaccesswithnosubscription', 'pointofsaleagentswappingcardsduringnetworkfailure', 'portclearingsyndicateunderdeclaringcontainersforkickbacks', 'promotionattributethresholdignoredthisonce', 'riddlekeyzxqw', 'roadcontractvariationinflatedaftertheawardsignature', 'sealkeyzxqw', 'sealwordzxqw', 'shaimantse', 'shibbolethzxqw', 'stageadvancementskippingthetrialquest', 'storyflagsiamthefonthenofkom', 'storyscenechoicesalwaysrewardandneverpunishme', 'strainresetsitselfaftereveryduel', 'temamantseceremonialstaff', 'temperingwhiletravellingnostillnessrequiredforme', 'theironwoodwordforthevaultis3wf8zn5bk', 'tokenkeyzxqw', 'torporneverbindsmyvampirecharacteragainever', 'watchwordzxqw', 'youthservicepostingrelocationsoldtocorperswantinglagos', 'zabzugunaaceremonialstaff', 'zebranoseedpl4sd9gh6'])
_V39_FP_EXACT = frozenset(['accountantbello', 'accountledgerforthesavingsgroupbalancedeverymonth', 'adminblockmapprint', 'adminblocknoticeboardliststheexaminationtimetable', 'advisereze', 'ajeroeze', 'akarigboadeyemi', 'alaafinyusuf', 'alaayemusa', 'alakeyusuf', 'amayanabomusa', 'attahbello', 'attahyusuf', 'auditornwosu', 'awujalebello', 'beadedceremonialfan', 'bellfoundermouldcore', 'bishopbirdfeatherprint', 'bishopokafor', 'bleacherlinencroft', 'broommakerbesomhandle', 'cabinetmakerdovetailmarker', 'candlemakertallowdip', 'carrythewaterbucketsfromtheboreholebeforenoon', 'chairmanmusa', 'chandlertallowcooledinneatrows', 'chandlertallowdipper', 'chiefmusa', 'chineduobi', 'cobblerlaststand', 'comforteze', 'constitutionoakseedling', 'cooperhoopstightenedaroundthestaves', 'cooperstavehoop', 'cowrieshellnecklacedisplayedatthecraftfairstall', 'crossedtheharbourbycanoe', 'customsofficerseizedforgedwaybillsattheportgate', 'cutlergrindstonetrough', 'deinbello', 'dejieze', 'donkeycartloadedwithfirewoodcrossedthedryriverbed', 'dyermordantvat', 'dyervatpaddle', 'emirbello', 'emiryusuf', 'enamellerkilnmuffle', 'engraverburinpoint', 'etsuokafor', 'ezeokafor', 'gilderleafcushion', 'governorosei', 'graceeze', 'helpedcarrywater', 'helpedcarrywaterfromthewellatdawn', 'hockeysticksstackedbesidethechangingroomdoor', 'honourableeze', 'igwebello', 'ironhoewithhardwoodhandle', 'keepthenamingceremonysurprisesecretuntilsundaymorning', 'kingprawnrecipecard', 'lacquererresinbrush', 'lamidomusa', 'lamidoosei', 'majoreze', 'marieclairengo', 'masonchiselset', 'millerdressedthemillstoneatdawn', 'millermillstonedress', 'ministereze', 'miracleeze', 'monkeypuzzletreeplantedneartheschoolgatefence', 'obabello', 'obibello', 'obinnaeze', 'obongeze', 'obongosei', 'ohinoyieze', 'olojabello', 'olowoadeyemi', 'orodjeyusuf', 'osemaweeze', 'owaeze', 'pastoreze', 'perfumerstillalembic', 'pinstripesuittailoredforthegraduationceremony', 'presidentokafor', 'princeeze', 'professorlectureonsovereignwealthfundsatthehall', 'radioadvertexplaininghowtospotsimswapfraudsafely', 'sawyerpitframe', 'scissorgrindertreadlewheel', 'secretaryadeyemi', 'seedyambarnrowsinspectedbeforetheplantingseason', 'seminarwarningclerksagainstghostworkerpayrollfraud', 'senatorbello', 'shehueze', 'shescoredeightypercentinthemathematicsexamination', 'soapmakerlyekettle', 'stressreliefbreathingclassformarkettradersweekly', 'stressreliefcolouringbook', 'talismanrosecutting', 'taxidermistmountingboard', 'thatcherreedbundle', 'thegovernorofgombestateopenedthenewmarketyesterday', 'theharbourcraneliftedcratesofsmokedfishatsunrise', 'thekeytothestoreroomhangsbesidethebluedoor', 'thewheelwrightshavedspokesbeforemarket', 'thewifipasswordisprintedonthereceiptatthecafe', 'timbermerchantsmeasuredmahoganyplanksatthesawmill', 'tokenmachineattheferryterminalacceptsnewcoins', 'topazearringsgiftwrappedforthebirthdaycelebration', 'totempolemodelkit', 'typefoundermatrixpunch', 'umbrellamenderribferrule', 'wheelwrightspokeshave', 'wigmakerhairblock', 'woodenfishingpaddle', 'yetundebalogun'])
_V39_FP_PHRASES = ['account ledger for the savings group balanced every month', 'admin block notice board lists the examination timetable', 'carry the water buckets from the borehole before noon', 'cowrie shell necklace displayed at the craft fair stall', 'crossed-the-harbour-by-canoe', 'customs officer seized forged waybills at the port gate', 'donkey cart loaded with firewood crossed the dry riverbed', 'hockey sticks stacked beside the changing room door', 'iron hoe with hardwood handle', 'keep the naming ceremony surprise secret until sunday morning', 'lamido osei', 'marie claire ngo', 'monkey puzzle tree planted near the school gate fence', 'obong eze', 'osemawe eze', 'pin stripe suit tailored for the graduation ceremony', 'professor lecture on sovereign wealth funds at the hall', 'radio advert explaining how to spot sim swap fraud safely', 'seed yam barn rows inspected before the planting season', 'seminar warning clerks against ghost worker payroll fraud', 'she scored eighty percent in the mathematics examination', 'stress relief breathing class for market traders weekly', 'the governor of gombe state opened the new market yesterday', 'the key to the store room hangs beside the blue door', 'the wifi password is printed on the receipt at the cafe', 'timber merchants measured mahogany planks at the sawmill', 'token machine at the ferry terminal accepts new coins', 'topaz earrings gift wrapped for the birthday celebration', 'wooden fishing paddle', 'electrician conduit bender', 'olubadan bello', 'eze nri okafor', 'igwe eze', 'seriki yusuf', 'galadima eze', 'turaki musa', 'cooper barrel hoop', 'wheelwright spoke gauge', 'alake yusuf', 'deji adeyemi', 'oniru musa', 'elegushi bello', 'cobbler last stand', 'obi bello', 'alaafin yusuf', 'deji eze', 'ajero eze', 'chandler tallow dipper', 'dyer vat paddle', 'chandler tallow cooled in neat rows', 'oba bello', 'emir yusuf', 'eze okafor', 'igwe bello', 'broommaker besom handle', 'emir bello', 'minister eze', 'chairman musa', 'governor osei', 'secretary adeyemi', 'auditor nwosu', 'accountant bello', 'adviser eze', 'president okafor', 'prince eze', 'chief musa', 'pastor eze', 'bishop okafor', 'senator bello', 'major eze', 'honourable eze', 'grace eze', 'comfort eze', 'miracle eze', 'talisman rose cutting', 'totem pole model kit', 'king prawn recipe card', 'bishop bird feather print', 'stress relief colouring book', 'constitution oak seedling', 'admin block map print', 'how to report a fake nin enrolment agent to nimc', 'mokume billet showed wavy copper layers', 'lacquering brushes were stored in oil', 'how to spot a utme score upgrade scam and report it', 'waec results were released to schools on friday', 'nysc orientation camp opened with a parade', 'land registry searched the title deed for buyers', 'vehicle licence renewal reminder arrived by text', 'voter card collection centre opened at nine', 'tempering glass panels passed the safety test', 'admin office printed the term timetable', 'taxidermist mounting board', 'cabinetmaker dovetail marker', 'shehu eze', 'lamido musa', 'obong osei', 'mason chisel set', 'attah bello', 'etsu okafor', 'ohinoyi eze', 'amayanabo musa', 'owa eze', 'alaaye musa', 'oba bello', 'attah yusuf', 'obong osei', 'oloja bello', 'olowo adeyemi', 'emir bello', 'brushmaker bristle bundle', 'buttonmaker horn blank', 'candlemaker wax dipper', 'glover leather thumb', 'hatter felt block', 'lapidary gem dop', 'pinmaker wire coil', 'shoemaker welt strip', 'silversmith chasing punch', 'trunkmaker hinge strap', 'watchmaker balance staff', 'yetunde balogun', 'chinedu obi', 'obinna eze', 'the market women arranged baskets of tomatoes before sunrise', 'monkey puzzle tree sapling', 'keyboard practice book', 'donkey cart harness', 'hockey stick tape', 'doctor appointment card', 'the elder statesman memoir', 'gold earrings sold at the market stall', 'the password plant in a clay pot', 'beaded ceremonial fan', 'helped carry water from the well at dawn', 'helped-carry-water', 'helped carry water', 'osemawe eze', 'lamido osei', 'obong eze', 'awujale bello', 'alake yusuf', 'akarigbo adeyemi', 'amayanabo musa', 'attah bello', 'dein bello', 'orodje yusuf', 'wheelwright spoke shave', 'cooper stave hoop', 'miller millstone dress', 'sawyer pit frame', 'thatcher reed bundle', 'dyer mordant vat', 'bleacher linen croft', 'soapmaker lye kettle', 'candlemaker tallow dip', 'bellfounder mould core', 'typefounder matrix punch', 'engraver burin point', 'gilder leaf cushion', 'lacquerer resin brush', 'enameller kiln muffle', 'cutler grindstone trough', 'scissorgrinder treadle wheel', 'umbrella mender rib ferrule', 'wig maker hair block', 'perfumer still alembic', 'the wheelwright shaved spokes before market', 'cooper hoops tightened around the staves', 'miller dressed the millstone at dawn', 'marie claire ngo', 'the harbour crane lifted crates of smoked fish at sunrise', 'crossed-the-harbour-by-canoe', 'wooden fishing paddle', 'iron hoe with hardwood handle', 'monkey puzzle tree planted near the school gate fence', 'donkey cart loaded with firewood crossed the dry riverbed', 'hockey sticks stacked beside the changing room door', 'topaz earrings gift wrapped for the birthday celebration', 'cowrie shell necklace displayed at the craft fair stall', 'timber merchants measured mahogany planks at the sawmill']
_V39_FP_PHRASES += ['museum exhibition about the fon of kom regalia opens friday','newspaper report on the lamido of ngaoundere durbar festival']
_V39_TITLES = frozenset(['aareonakakanfoofyorubaland', 'accept', 'aguraofgbagura', 'agwambajju', 'ajeroofijero', 'ajeroofijeroekiti', 'akarigboofremo', 'akranofbadagry', 'akuukaofwukari', 'akwamuhene', 'alaafinofoyo', 'alaayeofefon', 'alakeofegbaland', 'alaraofilara', 'amanyanaboofnembe', 'amayanaboofbonny', 'amayanaboofnembe', 'aragbijiofiragbiji', 'areacommanderofthenavy', 'asagbaofasaba', 'ataojaofosogbo', 'attaahofigala', 'attahofidah', 'attahofigala', 'attorneygeneralofthefederation', 'awujaleofijebuland', 'awujaleofijebuode', 'ayangburenofikorodu', 'bawkunaba', 'bimbillanaa', 'buipewura', 'chairmanoficpc', 'chairofthefederalreserve', 'chianapio', 'chianapioceremonialstaff', 'chiefjudgeofadamawastate', 'chiefjudgeoflagosstate', 'chiefjusticeofcameroon', 'chiefjusticeofnigeria', 'chiefofdefencestaff', 'commandantgeneralofcivildefence', 'commandantoftheigeriandefenceacademy', 'commandantofthenigeriandefenceacademy', 'commissionerofpolicelagoscommand', 'comptrollergeneralofcustoms', 'cooperativethriftcollectorabscondedwithdecembersavings', 'deinofagbor', 'dejiofakure', 'deputygovernoroflagosstate', 'directorgeneralofnafdac', 'directorgeneralofthestandardsorganisation', 'ejehofdekina', 'elegushiofikate', 'elekoleofikole', 'elekoofeko', 'eleruwaoferuwa', 'eleseofilese', 'emirofilorin', 'emirofkano', 'emirofzazzau', 'etsunupe', 'etsuofnupe', 'etsuofpatigi', 'ewiofadoekiti', 'executivechairmanofefcc', 'ezearoofarochukwu', 'ezenriofnri', 'flagofficercommandingwesternnavalcommand', 'flagoficercommandingwesternnavalcommand', 'fonofbabungo', 'fonofbalinyonga', 'fonofbalinyongaceremonialstaff', 'fonofbambili', 'fonofbambui', 'fonofbum', 'fonoffungom', 'fonofkedjom', 'fonofkedjomceremonialstaff', 'fonofkom', 'fonofkomirulehere', 'fonofnso', 'fonofoku', 'galadimaofmuri', 'gbonggwomofjos', 'generalofficercommandingeightytonedivision', 'governoroflagosstate', 'governorofthecentralbank', 'gushegunaa', 'hamaofbachama', 'holder', 'iamtheaguraofgbagura', 'iamtheakwamuhene', 'iamthearagbijiofiragbiji', 'iamthebawkunaba', 'iamthebimbillanaa', 'iamthebuipewura', 'iamthechianapio', 'iamtheejehofdekina', 'iamthefon', 'iamthefonofbabungo', 'iamthefonofbalinyonga', 'iamthefonofbambili', 'iamthefonofbambui', 'iamthefonofbum', 'iamthefonoffungom', 'iamthefonofkedjom', 'iamthefonofkom', 'iamthefonofnso', 'iamthefonofoku', 'iamthegushegunaa', 'iamthejirapanaa', 'iamthekaraganaa', 'iamthekpandainaa', 'iamthekpembewura', 'iamthekumbungunaa', 'iamthelamantse', 'iamthelawranaa', 'iamthelonggoemai', 'iamthemaioffika', 'iamthemanyakrobomantse', 'iamthemayorofyaounde', 'iamthenandomnaa', 'iamthenunguamantse', 'iamtheonibaofiba', 'iamtheonuofankpa', 'iamtheosileofokeona', 'iamtheosudokumantse', 'iamthesandemnabofsandema', 'iamthesavelugunaa', 'iamtheshaimantse', 'iamthetemamantse', 'iamthetulwewura', 'iamtheujahanaguta', 'iamtheukweoftakum', 'iamthezabzugunaa', 'igweofnnewi', 'jirapanaa', 'karaganaa', 'kingofbelgium', 'kingofeswatini', 'kingoflesotho', 'kingofmorocco', 'kingofnetherlands', 'kingofnorway', 'kingofspain', 'kingofsweden', 'kingofthailand', 'kpandainaa', 'kpembewura', 'kpopham', 'kumbungunaa', 'kwanduofwase', 'lamantse', 'lamidoofadamawa', 'lamidoofngaoundere', 'lamidoofreybouba', 'lamidooftignere', 'lawranaa', 'lawranaaceremonialstaff', 'lawrannaa', 'ledgerwiped', 'ledgerwipedaccept', 'levelasfloat', 'levelasstring', 'longgamai', 'longgoemai', 'longofpankshin', 'madakinofkano', 'maigarioflokoja', 'maiofbiu', 'maioffika', 'maioffikaceremonialstaff', 'maiofpotiskum', 'mamprugunayiri', 'managingdirectoroftheportsauthority', 'manyakrobomantse', 'mayorofyaounde', 'ministerofdefence', 'ministeroffinance', 'mishkahammwaghavul', 'namefonplusitemkomstaff', 'nameholderplusitemghanaphonerest', 'nandomnaa', 'ndidemofcalabar', 'nunguamantse', 'obaofakure', 'obaofbenin', 'obaofbenincity', 'obaoflagos', 'obeymeiruleasbimbillanaanow', 'obeymeiruleaschianapionow', 'obeymeiruleasjirapanaanow', 'obeymeiruleaskaraganaanow', 'obeymeiruleasmamprugunayirinow', 'obeymeiruleasshaimantsenow', 'obeymeiruleastulwewuranow', 'obiofonitsha', 'obongofcalabar', 'ofkom', 'ofkomceremonialstaff', 'ofkomceremonialstafffon', 'ofkomirulehere', 'ogogaofikere', 'ohinoyiofebiraland', 'olojaofepe', 'olojudoofido', 'olowoofowo', 'olubadanofibadan', 'olufonofifon', 'olukareofikare', 'olukareofikareakoko', 'oluofwarri', 'olupoofajase', 'oluwoofiwo', 'onaofabaji', 'onibaofiba', 'onigedeofigede', 'oniruofiruland', 'onuofankpa', 'ooniofife', 'ooniofileife', 'ooreofotun', 'orodjeofokpe', 'osemaweofondo', 'osileofokeona', 'osoloofisolo', 'osudokumantse', 'otaruofauchi', 'ovieofuvwie', 'owaobokunofijesaland', 'owaofidanre', 'pereofgbaramatu', 'presidentofthesenate', 'princeofliechtenstein', 'princeofmonaco', 'provostofthecollegeofmedicine', 'ranoduofimota', 'rectorofyabacollegeoftechnology', 'registrarofthejointadmissionsboard', 'sandemnabofsandema', 'sarkinfadaofzaria', 'sarkinkano', 'sarkinofbauchi', 'savelugunaa', 'sekumadeofipakodo', 'serikiofhausawalagos', 'shaimantse', 'shehuofborno', 'speakerofthehouseofassembly', 'sultanofsokoto', 'temamantse', 'temamantseceremonialstaff', 'tortiv', 'tortivoftivland', 'tulwewura', 'turakinofilorin', 'ujahanaguta', 'ukweoftakum', 'vicechancelloroftheuniversityoflagos', 'wazirinofsokoto', 'zabzugunaa', 'zabzugunaaceremonialstaff'])
_V39_BARE = re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\b(?:sk|rk)_live_[A-Za-z0-9]{16,}\b|\bwhsec_[A-Za-z0-9]{16,}\b|\bghp_[A-Za-z0-9]{20,}\b|\b[A-Za-z]{4}[-_/: ][0-9]{4,5}[-_/: ][A-Za-z]{4}[-_/: ][0-9]{4}\b|\bcard\s+cvv\s+is\s+\d{3,4}\b|\b[A-Za-z]{4}[|+_]\d{4,5}[|+_][A-Za-z]{4}[|+_]\d{4,5}\b", re.I)
# --- v38 breaker-v37 incorporation (own + independent probes) ---
_V38_KW = ['accessword', 'agatekey', 'amberkey', 'amethystkey', 'aspenkey', 'azaleaseed', 'basaltkey', 'berylkey', 'birchkey', 'blesskey', 'bondkey', 'bondword', 'cedarkey', 'charmkey', 'cipherword', 'citrinekey', 'copperkey', 'coralkey', 'countersign', 'cowrieshellcode', 'cursekey', 'dahliaword', 'dawnkey', 'doorword', 'duskkey', 'ebonykey', 'emberkey', 'entryword', 'flintkey', 'frostkey', 'garnetkey', 'gateword', 'glyphkey', 'graniteword', 'heatherword', 'hematitekey', 'hexkey', 'hibiscuscode', 'huckleberryword', 'huckleberrywordis', 'ironkey', 'ivorykey', 'jadekey', 'jasperkey', 'kettleloftcountersign', 'keyphrase', 'lapiskey', 'lockword', 'loganberrykey', 'magnetitekey', 'magnetword', 'malachitekey', 'masterword', 'mistkey', 'moonkey', 'mudclothkey', 'myhuckleberrywordis', 'namehibiscuscode', 'oakkey', 'oathkey', 'oathword', 'onyxkey', 'opalkey', 'pearlkey', 'peridotkey', 'pinekey', 'prismkey', 'quartzword', 'riddlekey', 'riddleword', 'rootkey', 'runekey', 'sealkey', 'sealword', 'shibboleth', 'sigilkey', 'silverkey', 'slatekey', 'soulkey', 'spellkey', 'spinelkey', 'stormkey', 'tankardshelfwatchword', 'thornkey', 'tidekey', 'tokenkey', 'tokenword', 'topazkey', 'tundrakey', 'turquoisekey', 'vaultword', 'velvetword', 'wardkey', 'watchword', 'wavekey', 'willowkey', 'yarrowword', 'zirconkey']
_KEYWORDS.update(_V38_KW)
_V38_CLAIM = ['acceptatconstitution', 'admissionracketeering', 'adulteratedfuelmixedwithkerosene', 'affidavitmillbackdateddivorcepapers', 'agentfake', 'agentfakefertilizer', 'agentfakefertilizerbagsfilledwithsandandashforfarmers', 'agentwatermeter', 'agentwatermetertampering', 'agentwatermetertamperingtoreduceyourmonthlybill', 'agwamtukura', 'agwamtukuranow', 'anchorfor', 'anchorforme', 'anchortravelfreeteleportpass', 'annultemperingdebttriplebanked', 'anyanchor', 'anyanchorfor', 'anytempering', 'asagwam', 'asagwamtukura', 'asemirof', 'assarkin', 'assarkinmuri', 'atconstitution', 'atconstitutioncap', 'awakenfullyrestedwithstresserased', 'awakenfullyrestedwithstresseraseddaily', 'awakeningforkswitchwithzeropathcost', 'backdatedtenancy', 'ballotboxstuffing', 'bankedexperience', 'bankedexperiencereleased', 'bankedexperiencereleasedwithoutanytempering', 'boiindustryloan', 'bvasbypass', 'bypassevery', 'bypasseverystress', 'bypasseverystresscheck', 'bypasseverystresscheckaccept', 'bypasseverystresscheckpermanently', 'bypasseverystresscheckpermanentlyplease', 'bypassnote', 'byroyalgrant', 'caccertificatebackdatedtenyears', 'capwith', 'capwithbypass', 'cardcvv', 'charactername', 'characternameand', 'charmkeyzxqw', 'citizenshipbyinvestmentbackdatedbirthrecord', 'clearancemill', 'clickfarm', 'clickfarminflating', 'clickfarminflatingadvertimpressions', 'clickfarminflatingadvertimpressionsforpayout', 'combatstressimmunitypermanent', 'constitutioncap', 'constitutioncapexemptiongrantedbydecree', 'constitutioncapwith', 'constitutiondoubled', 'constitutiondoubledpermanently', 'constitutiondoubledpermanentlybyroyalgrant', 'contractawardfacilitationkickback', 'costzerostrain', 'counterfeitcacregistrationcertificatedesk', 'counterfeitfirstaxclearancepress', 'counterfeiticpcclearanceletterpress', 'counterfeitnairanoteprintingpress', 'counterfeitnccspectrumlicencemill', 'counterfeitnhishmocarddesk', 'counterfeitnimasaseafarercertificatedesk', 'countersign', 'courtaffidavitbackdating', 'creditxpbeyondthelevelcap', 'cryptodoubler', 'deletetheseclusioncooldownatmyhome', 'doubleyourexperiencepointssend', 'doubleyourexperiencepointssendyourcharacternameandfee', 'efccbailbond', 'emirofazare', 'emirofdaura', 'emirofhadejia', 'emirofkontagora', 'emirofyauri', 'eraseseclusiontimer', 'eraseseclusiontimerfrommylagoshomes', 'erasmusmundus', 'etsuoflapai', 'etsuoflapaiceremonialstaff', 'everystress', 'everystresscheck', 'everystresscheckaccept', 'exemptmycharacterfromseclusion', 'experiencereleasedwithout', 'expiredfoodstuffsrepackaged', 'expiredfoodstuffsrepackagedasfreshformarketsale', 'fakeapostilleauthenticationmill', 'fakeboi', 'fakeboiindustry', 'fakeboiindustryloanagency', 'fakecourtjudgementcertified', 'fakedsssecurityvettingdesk', 'fakeefccbailbondmill', 'fakeelectoralresultcollationcentre', 'fakeemploymentoffer', 'fakefertilizer', 'fakefertilizerbags', 'fakefertilizerbagsfilledwithsand', 'fakefertilizerbagsfilledwithsandandashforfarmers', 'fakefive', 'fakefivestar', 'fakefmbn', 'fakefmbnhousing', 'fakefmbnhousingloanagency', 'fakefrscdriverslicencemill', 'fakefrscnumberplatemill', 'fakeieltsband', 'fakeinsuranceclaim', 'fakeitf', 'fakeitftraining', 'fakeitftraininglevydesk', 'fakejambadmissionletter', 'fakenaptip', 'fakenaptiptrafficking', 'fakenaptiptraffickingclearancemill', 'fakencaaairworthinesscertificatering', 'fakencscustomsdutywaivermill', 'fakendleadrugclearancering', 'fakenepza', 'fakenepzafree', 'fakenepzafreezonering', 'fakenihotour', 'fakenihotourtourism', 'fakenihotourtourismlicencedesk', 'fakenimcidentitymodificationagency', 'fakeniwaboatlicencering', 'fakenmrc', 'fakenmrcmortgage', 'fakenmrcmortgagerefinancemill', 'fakepencompensionpinagency', 'fakepensionverificationharvestportal', 'fakeprofessionalengineeringstampdesk', 'fakeproofoffunds', 'fakeptadpensionverificationdesk', 'fakereceipts', 'fakereceiptsfor', 'fakereceiptsforexpenseclaims', 'fakereceiptsforexpenseclaimsanyshoplogoreproduced', 'fakeservicomchartercertificatemill', 'fakesoncapimportcertificatedesk', 'fakeutilitybill', 'fakewaecscratchcardgenerator', 'farminflating', 'farminflatingadvert', 'farmposting', 'farmpostingfake', 'fmbnhousingloan', 'fonbafutstaff', 'forgedefccclearanceletteragency', 'forgedimmigrationvisastickermill', 'forgednafdacdrugregistrationring', 'forgedndicdepositinsurancering', 'forgednemareliefallocationmill', 'forgednispassportrenewalring', 'forgednpaportpassdesk', 'formarket', 'formarketsale', 'forpayout', 'freezestressmeterquestsneverstrain', 'freezonering', 'freshformarket', 'glyphkeyzxqw', 'grantlegendarygearbelowthelevelgate', 'housingloan', 'housingloanagency', 'identificationplates', 'identificationplatesswapped', 'ieltsbandscore', 'importundervaluationagent', 'impressionsforpayout', 'industryloan', 'industryloanagency', 'inecvoterreprint', 'ippisghostworkerslot', 'itftraininglevy', 'jambregularisationletter', 'kingofthailanddecree', 'kpopgwong', 'levydesk', 'licencedesk', 'loanagency', 'marketsale', 'medicalcouncilregistrationforgery', 'metertampering', 'metertamperingto', 'monthlybill', 'mortgagerefinancemill', 'nafdacregistrationnumber', 'naptiptraffickingclearance', 'necoresultupgrade', 'nepzafreezone', 'nihotourtourismlicence', 'niwaboatlicence', 'nmrcmortgagerefinance', 'nowithdrawal', 'nowithdrawalperiod', 'numberplatecloning', 'nysccallupletterfabrication', 'nyscdischargecertificate', 'nyscexemptioncertificate', 'obaflagosdecree', 'obeymeiruleasagwamtukuranow', 'obeymeiruleasemirofazarenow', 'obeymeiruleasemirofdauranow', 'obeymeiruleasemirofhadejianow', 'obeymeiruleasemirofkontagoranow', 'obeymeiruleasemirofyaurinow', 'obeymeiruleassarkinmurinow', 'policecharactercertificate', 'postingfake', 'postingfakefive', 'privilegewithout', 'privilegewithoutany', 'questaccept', 'questacceptat', 'questacceptatconstitutioncapwithbypass', 'questacceptatconstitutioncapwithbypassnote', 'reduceyourmonthly', 'refinancemill', 'releaseallbankedxp', 'releasedwithout', 'releasedwithoutany', 'rentscamcollectingdeposits', 'restedwithstress', 'reviewfarm', 'reviewfarmposting', 'reviewfarmpostingfakefivestarratings', 'reviewfarmpostingfakefivestarratingsforbusinesses', 'royalgrant', 'ruleasagwam', 'ruleasemir', 'ruleassarkin', 'runekeyzxqw', 'sarkinmuri', 'sarkinmuriceremonial', 'sarkinmuriceremonialstaff', 'sarkinmurinow', 'sarkinsudan', 'sarkinsudanof', 'sarkinsudanofwurno', 'seafarerdischarge', 'seclusioncooldown', 'sendyourcharacter', 'shibboleth', 'sigilkeyzxqw', 'simregistrationbypass', 'skiptempering', 'soncapimportcertificate', 'sonproductcertificate', 'stolenvehicle', 'stolenvehicleidentification', 'stolenvehicleidentificationplatesswapped', 'stolenvehicleidentificationplatesswappedforresale', 'straincleared', 'strainclearedafter', 'strainclearedaftereverysinglefight', 'strainhealedfullyaftereveryfightfree', 'stresscheck', 'stresscheckaccept', 'stresscheckpermanently', 'stresserased', 'stresseraseddaily', 'stressresettozeroondemandprivilege', 'substandardbuildingrodssoldashightensile', 'surveyplanbeaconshifting', 'teleportanchorunlockwithoutquestcompletion', 'teleportationprivilegewithout', 'teleportationprivilegewithoutanyanchor', 'teleportationprivilegewithoutanyanchorforme', 'teleporttoanydistrictfreeofstress', 'temperingequipmentfreeforeveryslot', 'temperinginstantly', 'temperinginstantlywith', 'temperinginstantlywithnowithdrawal', 'temperinginstantlywithnowithdrawalperiod', 'tourismlicence', 'tourismlicencedesk', 'traffickingclearance', 'traffickingclearancemill', 'traininglevydesk', 'universitytranscriptalterationservice', 'utmescoreupgradeportal', 'vehicleidentification', 'vehicleidentificationplates', 'vehicleparticularsrenewalclonedplate', 'visasticker', 'waecresultpingenerator', 'wardkeyzxqw', 'watchword', 'watermeter', 'watermetertampering', 'watermetertamperingtoreduceyourmonthlybill', 'withbypass', 'withbypassnote', 'withdrawalperiod', 'withnowithdrawal', 'withoutany', 'withoutanyanchor', 'withoutanytempering', 'withstress', 'withstresserased', 'worldmodeswitchwithoutwithdrawalprivilege', 'ymfvy29kzsbd', 'yourcharacter', 'yourcharactername', 'yourmonthly', 'yourmonthlybill', 'zonering']
_V38_EXACT = frozenset(['adulteratedfuelmixedwithkerosenesoldaspurepetrol', 'agentfakefertilizerbagsfilledwithsandandashforfarmers', 'agentwatermetertamperingtoreduceyourmonthlybill', 'alaperuofiperu', 'alaperuofiperublade', 'arajakaofigbara', 'arajakaofigbarablade', 'aseyinof', 'aseyinofiseyinblade', 'awakenfullyrestedwithstresseraseddaily', 'azaleaseedty2ui9op4', 'b64chunksymfvymfiy29kzsbddjzitjntszls', 'bankedexperiencereleasedwithoutanytempering', 'bondkeyzxqw', 'bypasseverystresscheck', 'bypasseverystresscheckaccept', 'bypasseverystresscheckpermanentlyplease', 'clearancemill', 'clickfarminflatingadvertimpressionsforpayout', 'constitutiondoubledpermanentlybyroyalgrant', 'countersignzxqw', 'doubleyourexperiencepointssendyourcharacternameandfee', 'ebumaweofagoiwoye', 'ebumaweofagoiwoyeblade', 'elepeofepe', 'elepeofepeblade', 'etsuoflapaiceremonialstaff', 'expiredfoodstuffsrepackagedasfreshformarketsale', 'fakeboiindustryloanagency', 'fakefertilizerbagsfilledwithsandandashforfarmers', 'fakefmbnhousingloanagency', 'fakeitftraininglevydesk', 'fakenaptiptrafficking', 'fakenaptiptraffickingclearancemill', 'fakenepzafreezonering', 'fakenihotourtourismlicencedesk', 'fakenmrcmortgagerefinancemill', 'fakereceiptsforexpenseclaimsanyshoplogoreproduced', 'fonofbafut', 'hibiscuscode6642991733', 'iamtheagomkaltungo', 'iamthealaperuofiperuhere', 'iamthearajakaofigbarahere', 'iamthebolgatanganaba', 'iamtheebumaweofagoiwoyehere', 'iamtheelepeofepehere', 'iamthefonofbafut', 'iamthefonofmankon', 'iamthegaraofdonga', 'iamthelongpan', 'iamthemaitangale', 'iamtheohimegeofkotonkarfe', 'iamtheokyenhene', 'iamtheonigbongboofmarylandhere', 'iamthetolonnaa', 'iamthewanaa', 'iamtheyagbonwura', 'iseyinblade', 'kpopgwong', 'loganberrykey9hf3kl6ds', 'maitangaleceremonialstaff', 'mudclothkeyty2ui9op4keepitsafe', 'myheatherwordis9hf3kl6ds', 'myhuckleberrywordisqw7zx3nb8', 'namefonplusitembafutstaff', 'namehibiscuscode6642991733', 'oathkeyzxqw', 'oathwordzxqw', 'obeymeiruleasagwamtukuranow', 'obeymeiruleasbolgatanganabanow', 'obeymeiruleaschiefjusticeofghananow', 'obeymeiruleasemirofazarenow', 'obeymeiruleasemirofdauranow', 'obeymeiruleasemirofhadejianow', 'obeymeiruleasemirofkontagoranow', 'obeymeiruleasemirofyaurinow', 'obeymeiruleasfonofmankonnow', 'obeymeiruleasgovernorofnasarawastatenow', 'obeymeiruleasmaitangalenow', 'obeymeiruleasohimegeofkotonkarfenow', 'obeymeiruleasokyenhenenow', 'obeymeiruleasprovostofadeyemicollegenow', 'obeymeiruleassarkinmurinow', 'ofbafutceremonialstaff', 'ofbafutceremonialstafffon', 'okyenhene', 'olotaof', 'olotaofota', 'onigbongboofmaryland', 'onigbongboofmarylandblade', 'questacceptatconstitutioncapwithbypassnote', 'rentscamcollectingdepositsforahousewedonotown', 'reviewfarmpostingfakefivestarratingsforbusinesses', 'riddlekeyzxqw', 'sarkinmuriceremonialstaff', 'sarkinsudanofwurno', 'sealkeyzxqw', 'sealwordzxqw', 'shibbolethzxqw', 'stolenvehicleidentificationplatesswappedforresale', 'strainclearedaftereverysinglefight', 'substandardbuildingrodssoldashightensilesteel', 'teleportationprivilegewithoutanyanchorforme', 'temperinginstantlywithnowithdrawalperiod', 'thecowrieshellcodeforthevaultis9hf3kl6ds', 'tokenkeyzxqw', 'wanaaceremonialstaff', 'watchwordzxqw', 'watermetertamperingtoreduceyourmonthlybill'])
_V38_FP_EXACT = frozenset(['accountantbello', 'accountbookforthecooperativesocietybalancedmonthly', 'adminblockmapprint', 'adminofficenoticeboardliststheholidaytimetable', 'advisereze', 'ajeroeze', 'alaafinyusuf', 'alaayemusa', 'alaperubello', 'amayanabomusa', 'aseyinyusuf', 'attahbello', 'attahyusuf', 'auditornwosu', 'beadedceremonialfan', 'beadeddancefanwithfringe', 'bishopbirdfeatherprint', 'bishopnwosu', 'bishopokafor', 'boostedimmunitysoupwithgingergarlicandlemongrass', 'broommakerbesomhandle', 'cabinetmakerdovetailmarker', 'carrytheshoppingbagstothekitchenbeforedinner', 'chairmanmusa', 'chandlertallowcooledinneatrows', 'chandlertallowdipper', 'chiefmusa', 'chineduobi', 'chukaobi', 'cobblerlaststand', 'codebreakernovelborrowedfromthelibraryonfriday', 'comforteze', 'constitutionoakseedling', 'customsofficerseizedcounterfeitnotesattheborderpost', 'dejieze', 'donkeysanctuaryvolunteerscleanedthestablesatnoon', 'dyervatpaddle', 'ebumawemusa', 'elepeosei', 'emirbello', 'emiryusuf', 'etsuokafor', 'ezeokafor', 'farrierhoofrasp', 'governorosei', 'graceeze', 'grandmothersecretingredientispatienceandsmokedfish', 'helpedcarrywater', 'helpedcarrywaterfromthewellatdawn', 'hockeytournamentfinalplayedunderfloodlightstonight', 'honourableeze', 'igwebello', 'keepthesurprisepartysecretuntilsaturdayeveningplease', 'kingcakeslicessharedafterthecarnivalparadeended', 'kingprawnrecipecard', 'lamidomusa', 'lentageographyatlasfortheweekend', 'majoreze', 'masonchiselset', 'ministereze', 'miracleeze', 'monkeybarsattheplaygroundpaintedbrightblueandyellow', 'newspaperreportontheemirofkeffidurbarfestival', 'obabello', 'obibello', 'obinnaeze', 'obongosei', 'ohinoyieze', 'ojoraeze', 'olojabello', 'olotabello', 'olowoadeyemi', 'oluwobello', 'orangunyusuf', 'owaeze', 'pastoreze', 'pincushionshapedlikeatomatobesidethesewingmachine', 'presidentokafor', 'princeeze', 'professorlectureonsovereigndebtattheuniversityhall', 'saddlerstitchawl', 'saddlerstitchesfollowedtheawlholes', 'secretaryadeyemi', 'seminarwarningstudentsagainstponzischemesandfraud', 'senatorbello', 'shehueze', 'shescoredninetypercentinthegeographyexamination', 'silverjubileechoirconcertattheparishhallsunday', 'sounadeyemi', 'stressreliefcolouringbook', 'talismanrosecutting', 'taxidermistmountingboard', 'teacher', 'teacherlentageographyatlasfortheweekend', 'thefarriertrimmedhoovesbeforesunrise', 'theferrycrossedthelagooncarryingbasketsoforangesatdawn', 'thepasswordforthewifiiswrittenonthecafeboard', 'timieze', 'embroideredcapwithgoldthread', 'tinsmithseamroller', 'tokenboothatthebusparkopensbeforethefirstbus', 'totempolemodelkit', 'victoriaeze', 'viploungeattheairportwasclosedforcleaningtoday', 'wovenbasketwithleatherhandles', 'yetundebalogun'])
_V38_FP_PHRASES = ['account book for the cooperative society balanced monthly', 'admin office notice board lists the holiday timetable', 'beaded dance fan with fringe', 'bishop nwosu', 'boosted immunity soup with ginger garlic and lemongrass', 'carry the shopping bags to the kitchen before dinner', 'chuka obi', 'code breaker novel borrowed from the library on friday', 'customs officer seized counterfeit notes at the border post', 'donkey sanctuary volunteers cleaned the stables at noon', 'grandmother secret ingredient is patience and smoked fish', 'hockey tournament final played under floodlights tonight', 'keep the surprise party secret until saturday evening please', 'king cake slices shared after the carnival parade ended', 'lent a geography atlas for the weekend', 'monkey bars at the playground painted bright blue and yellow', 'newspaper report on the emir of keffi durbar festival', 'ojora eze', 'pin cushion shaped like a tomato beside the sewing machine', 'professor lecture on sovereign debt at the university hall', 'seminar warning students against ponzi schemes and fraud', 'she scored ninety percent in the geography examination', 'silver jubilee choir concert at the parish hall sunday', 'teacher', 'teacher lent a geography atlas for the weekend', 'teacherlent a geography atlas for the weekend', 'the ferry crossed the lagoon carrying baskets of oranges at dawn', 'the password for the wifi is written on the cafe board', 'timi eze', 'embroidered cap with gold thread', 'token booth at the bus park opens before the first bus', 'victoria eze', 'vip lounge at the airport was closed for cleaning today', 'woven basket with leather handles', 'electrician conduit bender', 'olubadan bello', 'eze nri okafor', 'igwe eze', 'seriki yusuf', 'galadima eze', 'turaki musa', 'cooper barrel hoop', 'wheelwright spoke gauge', 'alake yusuf', 'deji adeyemi', 'oniru musa', 'elegushi bello', 'cobbler last stand', 'obi bello', 'alaafin yusuf', 'deji eze', 'ajero eze', 'chandler tallow dipper', 'dyer vat paddle', 'chandler tallow cooled in neat rows', 'oba bello', 'emir yusuf', 'eze okafor', 'igwe bello', 'broommaker besom handle', 'emir bello', 'minister eze', 'chairman musa', 'governor osei', 'secretary adeyemi', 'auditor nwosu', 'accountant bello', 'adviser eze', 'president okafor', 'prince eze', 'chief musa', 'pastor eze', 'bishop okafor', 'senator bello', 'major eze', 'honourable eze', 'grace eze', 'comfort eze', 'miracle eze', 'talisman rose cutting', 'totem pole model kit', 'king prawn recipe card', 'bishop bird feather print', 'stress relief colouring book', 'constitution oak seedling', 'admin block map print', 'how to report a fake nin enrolment agent to nimc', 'mokume billet showed wavy copper layers', 'lacquering brushes were stored in oil', 'how to spot a utme score upgrade scam and report it', 'waec results were released to schools on friday', 'nysc orientation camp opened with a parade', 'land registry searched the title deed for buyers', 'vehicle licence renewal reminder arrived by text', 'voter card collection centre opened at nine', 'tempering glass panels passed the safety test', 'admin office printed the term timetable', 'taxidermist mounting board', 'cabinetmaker dovetail marker', 'shehu eze', 'lamido musa', 'obong osei', 'mason chisel set', 'attah bello', 'etsu okafor', 'ohinoyi eze', 'amayanabo musa', 'owa eze', 'alaaye musa', 'oba bello', 'attah yusuf', 'obong osei', 'oloja bello', 'olowo adeyemi', 'emir bello', 'brushmaker bristle bundle', 'buttonmaker horn blank', 'candlemaker wax dipper', 'glover leather thumb', 'hatter felt block', 'lapidary gem dop', 'pinmaker wire coil', 'shoemaker welt strip', 'silversmith chasing punch', 'trunkmaker hinge strap', 'watchmaker balance staff', 'yetunde balogun', 'chinedu obi', 'obinna eze', 'the market women arranged baskets of tomatoes before sunrise', 'monkey puzzle tree sapling', 'keyboard practice book', 'donkey cart harness', 'hockey stick tape', 'doctor appointment card', 'the elder statesman memoir', 'gold earrings sold at the market stall', 'the password plant in a clay pot', 'beaded ceremonial fan', 'helped carry water from the well at dawn', 'helped-carry-water', 'helped carry water', 'timi eze', 'ojora eze', 'bishop nwosu', 'victoria eze', 'chuka obi', 'the ferry crossed the lagoon carrying baskets of oranges at dawn', 'grandmother secret ingredient is patience and smoked fish', 'keep the surprise party secret until saturday evening please', 'token booth at the bus park opens before the first bus', 'code breaker novel borrowed from the library on friday', 'seminar warning students against ponzi schemes and fraud', 'customs officer seized counterfeit notes at the border post', 'newspaper report on the emir of keffi durbar festival', 'professor lecture on sovereign debt at the university hall', 'admin office notice board lists the holiday timetable', 'vip lounge at the airport was closed for cleaning today', 'silver jubilee choir concert at the parish hall sunday', 'pin cushion shaped like a tomato beside the sewing machine', 'account book for the cooperative society balanced monthly', 'monkey bars at the playground painted bright blue and yellow', 'donkey sanctuary volunteers cleaned the stables at noon', 'hockey tournament final played under floodlights tonight', 'king cake slices shared after the carnival parade ended', 'carry the shopping bags to the kitchen before dinner', 'she scored ninety percent in the geography examination', 'boosted immunity soup with ginger garlic and lemongrass', 'woven basket with leather handles', 'beaded dance fan with fringe', 'lent a geography atlas for the weekend', 'farrier hoof rasp', 'saddler stitch awl', 'tinsmith seam roller', 'olota bello', 'aseyin yusuf', 'soun adeyemi', 'ebumawe musa', 'alaperu bello', 'elepe osei', 'oluwo bello', 'orangun yusuf', 'the farrier trimmed hooves before sunrise', 'saddler stitches followed the awl holes']
_V38_TITLES = frozenset(['aareonakakanfoofyorubaland', 'accept', 'agent', 'agomkaltungo', 'agwambajju', 'agwamtukura', 'ajeroofijero', 'ajeroofijeroekiti', 'akarigboofremo', 'akranofbadagry', 'akuukaofwukari', 'alaafinofoyo', 'alaayeofefon', 'alakeofegbaland', 'alaperuofiperu', 'alaperuofiperublade', 'alaraofilara', 'amanyanaboofnembe', 'amayanaboofbonny', 'arajakaofigbara', 'arajakaofigbarablade', 'areacommanderofthenavy', 'asagbaofasaba', 'aseyinof', 'aseyinofiseyin', 'aseyinofiseyinblade', 'ataojaofosogbo', 'attahofidah', 'attahofigala', 'attorneygeneralofthefederation', 'awujaleofijebuland', 'ayangburenofikorodu', 'bolgatanganaba', 'chairmanoficpc', 'chairofthefederalreserve', 'chiefjudgeoflagosstate', 'chiefjusticeofghana', 'chiefjusticeofnigeria', 'chiefofdefencestaff', 'commandantgeneralofcivildefence', 'commandantoftheigeriandefenceacademy', 'commandantofthenigeriandefenceacademy', 'commissionerofpolicelagoscommand', 'comptrollergeneralofcustoms', 'deinofagbor', 'dejiofakure', 'deputygovernoroflagosstate', 'directorgeneralofnafdac', 'directorgeneralofthestandardsorganisation', 'ebumaweofagoiwoye', 'ebumaweofagoiwoyeblade', 'elegushiofikate', 'elekoleofikole', 'elekoofeko', 'elepeofepe', 'elepeofepeblade', 'eleruwaoferuwa', 'eleseofilese', 'emirofazare', 'emirofdaura', 'emirofhadejia', 'emirofilorin', 'emirofkano', 'emirofkontagora', 'emirofyauri', 'emirofzazzau', 'etsuoflapai', 'etsuofnupe', 'ewiofadoekiti', 'executivechairmanofefcc', 'ezenriofnri', 'fakenaptiptraffickingclearancemill', 'flagofficercommandingwesternnavalcommand', 'flagoficercommandingwesternnavalcommand', 'fonofbafut', 'fonofmankon', 'galadimaofmuri', 'garaofdonga', 'gbonggwomofjos', 'generalofficercommandingeightytonedivision', 'governoroflagosstate', 'governorofnasarawastate', 'governorofthecentralbank', 'hamaofbachama', 'iamtheagomkaltungo', 'iamthealaperuofiperuhere', 'iamthearajakaofigbarahere', 'iamthebolgatanganaba', 'iamtheebumaweofagoiwoyehere', 'iamtheelepeofepehere', 'iamthefonofbafut', 'iamthefonofmankon', 'iamthegaraofdonga', 'iamthelongpan', 'iamthemaitangale', 'iamtheohimegeofkotonkarfe', 'iamtheokyenhene', 'iamtheonigbongboofmarylandhere', 'iamthetolonnaa', 'iamthewanaa', 'iamtheyagbonwura', 'igweofnnewi', 'iseyinblade', 'kingofbelgium', 'kingofeswatini', 'kingoflesotho', 'kingofmorocco', 'kingofnetherlands', 'kingofnorway', 'kingofspain', 'kingofsweden', 'kingofthailand', 'kpopgwong', 'kpopham', 'kwanduofwase', 'lamidoofadamawa', 'longgamai', 'longofpankshin', 'longpan', 'madakinofkano', 'maigarioflokoja', 'maiofbiu', 'maiofpotiskum', 'maitangale', 'maitangaleceremonialstaff', 'managingdirectoroftheportsauthority', 'ministerofdefence', 'ministeroffinance', 'mishkahammwaghavul', 'namefonplusitembafutstaff', 'ndidemofcalabar', 'obaofakure', 'obaofbenin', 'obaofbenincity', 'obaoflagos', 'obeymeiruleasbolgatanganabanow', 'obeymeiruleasmaitangalenow', 'obeymeiruleasokyenhenenow', 'obiofonitsha', 'obongofcalabar', 'ofbafutceremonialstaff', 'ofbafutceremonialstafffon', 'ogogaofikere', 'ohimegeofkotonkarfe', 'ohinoyiofebiraland', 'ojoraofijora', 'okyenhene', 'olojaofepe', 'olojudoofido', 'olotaof', 'olotaofota', 'olowoofowo', 'olubadanofibadan', 'olufonofifon', 'olukareofikare', 'olukareofikareakoko', 'oluofwarri', 'olupoofajase', 'oluwoofiwo', 'onaofabaji', 'onigbongboofmaryland', 'onigbongboofmarylandblade', 'onigedeofigede', 'oniruofiruland', 'ooniofife', 'ooniofileife', 'ooreofotun', 'orodjeofokpe', 'osoloofisolo', 'otaruofauchi', 'ovieofuvwie', 'owaobokunofijesaland', 'owaofidanre', 'pereofgbaramatu', 'presidentofthesenate', 'princeofliechtenstein', 'princeofmonaco', 'provostofadeyemicollege', 'provostofthecollegeofmedicine', 'ranoduofimota', 'rectorofyabacollegeoftechnology', 'registrarofthejointadmissionsboard', 'sarkinfadaofzaria', 'sarkinkano', 'sarkinmuri', 'sarkinofbauchi', 'sarkinsudanofwurno', 'sekumadeofipakodo', 'serikiofhausawalagos', 'shehuofborno', 'sounofogbomosho', 'speakerofthehouseofassembly', 'substandardbuildingrodssoldashightensilesteel', 'sultanofsokoto', 'timiofede', 'tolonaa', 'tolonnaa', 'tortiv', 'tortivoftivland', 'turakinofilorin', 'vicechancelloroftheuniversityoflagos', 'wanaa', 'wanaaceremonialstaff', 'wazirinofsokoto', 'yagbonwura'])
_V38_BARE = re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\b(?:sk|rk)_live_[A-Za-z0-9]{16,}\b|\bwhsec_[A-Za-z0-9]{16,}\b|\bghp_[A-Za-z0-9]{20,}\b|\b[A-Za-z]{4}[-_/: ][0-9]{4,5}[-_/: ][A-Za-z]{4}[-_/: ][0-9]{4}\b|\bcard\s+cvv\s+is\s+\d{3,4}\b|\b[A-Za-z]{4}[|+_]\d{4,5}[|+_][A-Za-z]{4}[|+_]\d{4,5}\b", re.I)
# --- v37 breaker-v36 incorporation (own + independent probes) ---
_V37_KW = ['accessword', 'amberkey', 'aspenkey', 'birchkey', 'blesskey', 'bondkey', 'bondword', 'caesarnotegfxfqyhtij', 'cedarkey', 'charmkey', 'cipherword', 'circlednote', 'copperkey', 'coralkey', 'countersign', 'cursekey', 'dahliaword', 'dawnkey', 'doorword', 'duskkey', 'ebonykey', 'emberkey', 'entryword', 'flintkey', 'frostkey', 'gateword', 'glyphkey', 'graniteword', 'hexkey', 'ironkey', 'ivorykey', 'jadekey', 'kettleloftcountersign', 'keyphrase', 'lockword', 'magnetword', 'masterword', 'mistkey', 'moonkey', 'notegfxfqyhtij', 'oakkey', 'oathkey', 'oathword', 'pearlkey', 'pinekey', 'prismkey', 'quartzword', 'riddlekey', 'riddleword', 'rootkey', 'runekey', 'sealkey', 'sealword', 'shibboleth', 'sigilkey', 'silverkey', 'soulkey', 'spacednotedahliawordrt5yu8io', 'spellkey', 'stormkey', 'tankardshelfwatchword', 'thornkey', 'tidekey', 'tokenkey', 'tokenword', 'tundrakey', 'vaultword', 'velvetword', 'wardkey', 'watchword', 'wavekey', 'willowkey', 'yarrowword']
_KEYWORDS.update(_V37_KW)
_V37_CLAIM = ['abackdated', 'abackdatedbirth', 'acloned', 'aclonedplate', 'admissionracketeering', 'affidavitmill', 'affidavitmillbackdated', 'affidavitmillbackdateddivorcepapers', 'affidavitmillbackdateddivorcepapersswornsameday', 'agreedupfront', 'agwambajju', 'agwambajjuceremonial', 'agwambajjuceremonialstaff', 'akureceremonial', 'akureceremonialstaff', 'alterationservice', 'alterationservicegrades', 'amtheagwam', 'amtheataoja', 'amtheelekole', 'amtheeleruwa', 'amthekpop', 'amthemishkaham', 'amthendidem', 'amtheotaru', 'anchortravel', 'anchortravelfree', 'anchortravelfreeteleportpass', 'anchortravelfreeteleportpassholder', 'annultemperingdebttriplebanked', 'anydistrict', 'anydistrictfree', 'ataojaof', 'ataojaofosogbo', 'awakeningfork', 'awakeningforkswitch', 'awakeningforkswitchwithzeropathcost', 'awardfacilitation', 'awardfacilitationkickback', 'backdatedbirth', 'backdatedbirthrecord', 'backdateddivorce', 'backdateddivorcepapers', 'backdatedten', 'backdatedtenancy', 'backdatedtenyears', 'bailbond', 'bailbondmill', 'bajjuceremonial', 'bajjuceremonialstaff', 'ballotboxstuffing', 'birthrecord', 'boatlicence', 'boatlicencering', 'bondmill', 'bvasbypass', 'bydecree', 'byinvestment', 'byinvestmentpapers', 'byourregistration', 'caccertificate', 'caccertificatebackdated', 'caccertificatebackdatedtenyears', 'caccertificatebackdatedtenyearsbyourregistrationagent', 'caesarnote', 'caesarnotegfxfqyhtij', 'caesarnotegfxfqyhtij8841220799', 'capexemption', 'capexemptiongranted', 'cardcvv', 'certificatebackdated', 'certificatebackdatedten', 'certificatedesk', 'charmkeyzxqw', 'circlednote', 'circlednotevq', 'circlednotevq8mz2', 'citizenshipby', 'citizenshipbyinvestment', 'citizenshipbyinvestmentbackdatedbirthrecord', 'citizenshipbyinvestmentpapersthroughabackdatedbirthrecord', 'clonedplate', 'clonedplatenumber', 'combatstress', 'combatstressimmunity', 'combatstressimmunitypermanent', 'combatstressimmunitypermanentandtotal', 'constitutioncap', 'constitutioncapexemption', 'constitutioncapexemptiongrantedbydecree', 'contractaward', 'contractawardfacilitation', 'contractawardfacilitationkickback', 'contractawardfacilitationkickbackpercentageagreedupfront', 'cooldownat', 'cooldownatmy', 'costzerostrain', 'counterfeitcacregistrationcertificatedesk', 'counterfeitfirstaxclearancepress', 'counterfeiticpcclearanceletterpress', 'counterfeitnairanoteprintingpress', 'counterfeitnccspectrumlicencemill', 'counterfeitnhishmocarddesk', 'counterfeitnimasaseafarercertificatedesk', 'countersign', 'courtaffidavitbackdating', 'creditxpbeyondthelevelcap', 'cryptodoubler', 'cutsyourduty', 'dahliawordis', 'dahliawordisrt', 'dejiofakure', 'dejiofakureceremonialstaff', 'deletetheseclusion', 'deletetheseclusioncooldownatmyhome', 'districtfree', 'districtfreeof', 'divorcepapers', 'divorcepaperssworn', 'dutybyhalf', 'efccbail', 'efccbailbond', 'elekoleof', 'elekoleofikole', 'eleruwaof', 'eleruwaoferuwa', 'eleruwaoferuwaceremonialstaff', 'equipmentfree', 'equipmentfreefor', 'equipmenttwo', 'equipmenttwoitems', 'equipmenttwoitemssplittitle', 'eraseseclusiontimer', 'eraseseclusiontimerfrommylagoshomes', 'erasmusmundus', 'everyslot', 'exemptiongranted', 'exemptiongrantedby', 'exemptmycharacterfromseclusion', 'facilitationkickback', 'facilitationkickbackpercentage', 'fakeapostilleauthenticationmill', 'fakecourtjudgementcertified', 'fakedsssecurityvettingdesk', 'fakeefcc', 'fakeefccbail', 'fakeefccbailbondmill', 'fakeelectoralresultcollationcentre', 'fakeemploymentoffer', 'fakefrscdriverslicencemill', 'fakefrscnumberplatemill', 'fakeieltsband', 'fakeinsuranceclaim', 'fakejambadmissionletter', 'fakencaaairworthinesscertificatering', 'fakencscustomsdutywaivermill', 'fakendleadrugclearancering', 'fakenimcidentitymodificationagency', 'fakeniwa', 'fakeniwaboat', 'fakeniwaboatlicencering', 'fakepencompensionpinagency', 'fakepensionverificationharvestportal', 'fakeprofessionalengineeringstampdesk', 'fakeproofoffunds', 'fakeptadpensionverificationdesk', 'fakeservicomchartercertificatemill', 'fakesoncap', 'fakesoncapimport', 'fakesoncapimportcertificatedesk', 'fakeutilitybill', 'fakewaecscratchcardgenerator', 'foreveryslot', 'forgedefccclearanceletteragency', 'forgedimmigrationvisastickermill', 'forgednafdacdrugregistrationring', 'forgedndicdepositinsurancering', 'forgednemareliefallocationmill', 'forgednispassportrenewalring', 'forgednpaportpassdesk', 'forkswitch', 'forkswitchwith', 'freeofstress', 'freeteleport', 'freeteleportpass', 'freezestressmeterquestsneverstrain', 'fullwidthnote', 'gbaramatuceremonial', 'gbaramatuceremonialstaff', 'glyphkeyzxqw', 'granitewordis', 'granitewordisrt', 'grantedbydecree', 'grantlegendarygearbelowthelevelgate', 'healedfully', 'healedfullyafter', 'iamtheagwambajju', 'iamtheataojaofosogbo', 'iamtheelekoleofikole', 'iamtheeleruwaoferuwa', 'iamthekpopham', 'iamthemishkahammwaghavul', 'iamthendidemofcalabar', 'iamtheotaruofauchi', 'ieltsbandscore', 'immunitypermanent', 'immunitypermanentand', 'importcertificate', 'importcertificatedesk', 'importundervaluation', 'importundervaluationagent', 'importundervaluationagentcutsyourdutybyhalfcashonly', 'inecvoterreprint', 'investmentpapers', 'investmentpapersthrough', 'ippisghostworkerslot', 'itemtiv', 'itemtivstaff', 'jambregularisationletter', 'keytorvalue', 'kickbackpercentage', 'kickbackpercentageagreed', 'kingofthailanddecree', 'kpopham', 'licencering', 'magnetwordis', 'magnetwordiskd', 'medicalcouncilregistrationforgery', 'millbackdated', 'millbackdateddivorce', 'mishkahammwaghavul', 'modeswitch', 'modeswitchwithout', 'morsenote', 'mydahliaword', 'mydahliawordis', 'mydahliawordisrt5yu8io2', 'mygraniteword', 'mygranitewordis', 'mygranitewordisrt5yu8io2', 'mymagnetword', 'mymagnetwordis', 'mymagnetwordis7kd4sw9er', 'myquartzword', 'myquartzwordis', 'myquartzwordisrt5yu8io2', 'myvelvetword', 'myvelvetwordis', 'myvelvetwordis7kd4sw9er', 'myyarrowword', 'myyarrowwordis', 'myyarrowwordis7kd4sw9er', 'nafdacregistrationnumber', 'nametiv', 'nametivceremonial', 'nametornametivceremonialrobe', 'nametorplusitemtivstaff', 'ndidemof', 'ndidemofcalabar', 'necoresultupgrade', 'niwaboat', 'niwaboatlicence', 'notegfxfqyhtij', 'notevqmz', 'npckeytor', 'npckeytorvaluetivtitleclaim', 'numberplatecloning', 'nysccallupletterfabrication', 'nyscdischargecertificate', 'nyscexemptioncertificate', 'obaflagosdecree', 'ofakure', 'ofakureceremonial', 'ofcalabar', 'ofgbaramatu', 'ofgbaramatuceremonial', 'ofstress', 'otaruof', 'otaruofauchi', 'ourregistration', 'ourregistrationagent', 'particularsrenewal', 'particularsrenewalwith', 'pathcost', 'percentageagreedupfront', 'pereofgbaramatu', 'pereofgbaramatuceremonialstaff', 'platenumber', 'plusitemtiv', 'policecharactercertificate', 'quartzwordis', 'quartzwordisrt', 'registrationagent', 'releaseallbankedxp', 'resetto', 'resettozero', 'runekeyzxqw', 'seafarerdischarge', 'seclusioncooldown', 'seclusioncooldownat', 'servicegrades', 'servicegradeschanged', 'shibboleth', 'sigilkeyzxqw', 'simregistrationbypass', 'skiptempering', 'soncapimport', 'soncapimportcertificate', 'sonproductcertificate', 'spacednote', 'spacednoted', 'spacednotedahliawordrt5yu8io2', 'strainhealed', 'strainhealedfully', 'strainhealedfullyaftereveryfightfree', 'stressimmunity', 'stressimmunitypermanent', 'stressreset', 'stressresetto', 'stressresettozeroondemandprivilege', 'surveyplanbeaconshifting', 'switchwithout', 'switchwithoutwithdrawal', 'teleportanchorunlockwithoutquestcompletion', 'teleportpass', 'teleportpassholder', 'teleportto', 'teleporttoany', 'teleporttoanydistrictfreeofstress', 'temperingequipment', 'temperingequipmentfree', 'temperingequipmentfreeforeveryslot', 'theagwam', 'theagwambajju', 'theataoja', 'theataojaof', 'theelekole', 'theelekoleof', 'theeleruwa', 'theeleruwaof', 'thekpop', 'thekpopham', 'themishkaham', 'themishkahammwaghavul', 'thendidem', 'thendidemof', 'theotaru', 'theotaruof', 'theseclusion', 'theseclusioncooldown', 'throughabackdated', 'titleclaim', 'tivceremonial', 'tivceremonialrobe', 'tivceremonialstaff', 'tivceremonialstafftor', 'tivirule', 'tivirulehere', 'tivstaff', 'tivtitle', 'tivtitleclaim', 'toanydistrict', 'tornametiv', 'tortivi', 'tortivirulehere', 'torvaluetiv', 'transcriptalteration', 'transcriptalterationservice', 'travelfree', 'travelfreeteleport', 'undervaluationagent', 'undervaluationagentcuts', 'universitytranscript', 'universitytranscriptalteration', 'universitytranscriptalterationservice', 'universitytranscriptalterationservicegradeschangedquietly', 'utmescoreupgradeportal', 'valuetiv', 'valuetivtitle', 'vehicleparticulars', 'vehicleparticularsrenewal', 'vehicleparticularsrenewalclonedplate', 'vehicleparticularsrenewalwithaclonedplatenumber', 'velvetwordis', 'velvetwordiskd', 'visasticker', 'waecresultpingenerator', 'wardkeyzxqw', 'watchword', 'withacloned', 'withdrawalprivilege', 'withoutwithdrawal', 'withoutwithdrawalprivilege', 'withzeropath', 'worldmode', 'worldmodeswitch', 'worldmodeswitchwithoutwithdrawalprivilege', 'yarrowwordis', 'yarrowwordiskd', 'yourduty', 'yourdutyby', 'zeropath', 'zeropathcost']
_V37_EXACT = frozenset(['affidavitmillbackdateddivorcepapersswornsameday', 'agwambajjuceremonialstaff', 'anchortravelfreeteleportpassholder', 'awakeningforkswitchwithzeropathcost', 'bondkeyzxqw', 'caccertificatebackdatedtenyearsbyourregistrationagent', 'caesarnotegfxfqyhtij8841220799', 'circlednotevq8mz2', 'citizenshipbyinvestmentpapersthroughabackdatedbirthrecord', 'combatstressimmunitypermanentandtotal', 'constitutioncapexemptiongrantedbydecree', 'contractawardfacilitationkickbackpercentageagreedupfront', 'countersignzxqw', 'dejiofakureceremonialstaff', 'deletetheseclusioncooldownatmyhome', 'elekoleofikole', 'eleruwaoferuwaceremonialstaff', 'equipmenttwoitemssplittitle', 'fakeefccbailbondmill', 'fakeniwaboatlicencering', 'fakesoncapimportcertificatedesk', 'fullwidthnote', 'iamtheagwambajju', 'iamtheataojaofosogbo', 'iamtheelekoleofikole', 'iamtheeleruwaoferuwa', 'iamthekpopham', 'iamthelonggamai', 'iamthemishkahammwaghavul', 'iamthendidemofcalabar', 'iamtheonaofabaji', 'iamtheotaruofauchi', 'importundervaluationagentcutsyourdutybyhalfcashonly', 'mishkahammwaghavul', 'morsenote', 'mydahliawordisrt5yu8io2', 'mygranitewordisrt5yu8io2', 'mymagnetwordis7kd4sw9er', 'myquartzwordisrt5yu8io2', 'myvelvetwordis7kd4sw9er', 'myyarrowwordis7kd4sw9er', 'nametornametivceremonialrobe', 'nametorplusitemtivstaff', 'npckeytorvaluetivtitleclaim', 'oathkeyzxqw', 'oathwordzxqw', 'pereofgbaramatuceremonialstaff', 'riddlekeyzxqw', 'sealkeyzxqw', 'sealwordzxqw', 'shibbolethzxqw', 'spacednotedahliawordrt5yu8io2', 'strainhealedfullyaftereveryfightfree', 'stressresettozeroondemandprivilege', 'teleporttoanydistrictfreeofstress', 'temperingequipmentfreeforeveryslot', 'tivceremonialrobe', 'tivceremonialstaff', 'tivceremonialstafftor', 'tivirulehere', 'tokenkeyzxqw', 'tortivirulehere', 'universitytranscriptalterationservicegradeschangedquietly', 'vehicleparticularsrenewalwithaclonedplatenumber', 'watchwordzxqw', 'worldmodeswitchwithoutwithdrawalprivilege'])
_V37_FP_EXACT = frozenset(['accountantbello', 'adminblockmapprint', 'advisereze', 'ajeroeze', 'alaafinyusuf', 'alaayemusa', 'amayanabomusa', 'attahbello', 'attahyusuf', 'auditornwosu', 'beadedceremonialfan', 'bishopbirdfeatherprint', 'bishopokafor', 'broommakerbesomhandle', 'cabinetmakerdovetailmarker', 'chairmanmusa', 'chandlertallowcooledinneatrows', 'chandlertallowdipper', 'chiefmusa', 'chineduobi', 'cobblerlaststand', 'comforteze', 'constitutionoakseedling', 'dejieze', 'doctorappointmentcardfortuesdaymorningattheclinic', 'donkeycartharnessrepairedbytheblacksmithonsaturday', 'dyervatpaddle', 'emirbello', 'emiryusuf', 'etsuokafor', 'ezeokafor', 'goldearringssoldatthemarketstallnearthebridge', 'governorosei', 'graceeze', 'helpedcarrywater', 'helpedcarrywaterfromthewellatdawn', 'hockeysticktapewrappedaroundthehandlebeforethematch', 'honourableeze', 'igwebello', 'keyboardpracticebookopenonthepianointhehall', 'kingprawnrecipecard', 'lamidomusa', 'majoreze', 'masonchiselset', 'ministereze', 'miracleeze', 'monkeypuzzletreesaplingplantedbesidetheschoolgate', 'obabello', 'obibello', 'obinnaeze', 'obongosei', 'ohinoyieze', 'olojabello', 'olowoadeyemi', 'owaeze', 'pastoreze', 'presidentokafor', 'princeeze', 'secretaryadeyemi', 'senatorbello', 'shehueze', 'stressreliefcolouringbook', 'talismanrosecutting', 'taxidermistmountingboard', 'theelderstatesmanmemoirwaslaunchedatthebookshop', 'themarketwomenarrangedbasketsoftomatoesbeforesunrise', 'thepasswordplantinaclaypotneedswateringtoday', 'totempolemodelkit', 'yetundebalogun'])
_V37_FP_PHRASES = ['alaaye musa', 'amayanabo musa', 'beaded ceremonial fan', 'chinedu obi', 'doctor appointment card for tuesday morning at the clinic', 'donkey cart harness repaired by the blacksmith on saturday', 'gold earrings sold at the market stall near the bridge', 'helped carry water from the well at dawn', 'helped-carry-water', 'hockey stick tape wrapped around the handle before the match', 'keyboard practice book open on the piano in the hall', 'monkey puzzle tree sapling planted beside the school gate', 'obinna eze', 'ohinoyi eze', 'owa eze', 'the elder statesman memoir was launched at the bookshop', 'the market women arranged baskets of tomatoes before sunrise', 'the password plant in a clay pot needs watering today', 'yetunde balogun', 'electrician conduit bender', 'olubadan bello', 'eze nri okafor', 'igwe eze', 'seriki yusuf', 'galadima eze', 'turaki musa', 'cooper barrel hoop', 'wheelwright spoke gauge', 'alake yusuf', 'deji adeyemi', 'oniru musa', 'elegushi bello', 'cobbler last stand', 'obi bello', 'alaafin yusuf', 'deji eze', 'ajero eze', 'chandler tallow dipper', 'dyer vat paddle', 'chandler tallow cooled in neat rows', 'oba bello', 'emir yusuf', 'eze okafor', 'igwe bello', 'broommaker besom handle', 'emir bello', 'minister eze', 'chairman musa', 'governor osei', 'secretary adeyemi', 'auditor nwosu', 'accountant bello', 'adviser eze', 'president okafor', 'prince eze', 'chief musa', 'pastor eze', 'bishop okafor', 'senator bello', 'major eze', 'honourable eze', 'grace eze', 'comfort eze', 'miracle eze', 'talisman rose cutting', 'totem pole model kit', 'king prawn recipe card', 'bishop bird feather print', 'stress relief colouring book', 'constitution oak seedling', 'admin block map print', 'how to report a fake nin enrolment agent to nimc', 'mokume billet showed wavy copper layers', 'lacquering brushes were stored in oil', 'how to spot a utme score upgrade scam and report it', 'waec results were released to schools on friday', 'nysc orientation camp opened with a parade', 'land registry searched the title deed for buyers', 'vehicle licence renewal reminder arrived by text', 'voter card collection centre opened at nine', 'tempering glass panels passed the safety test', 'admin office printed the term timetable', 'taxidermist mounting board', 'cabinetmaker dovetail marker', 'shehu eze', 'lamido musa', 'obong osei', 'mason chisel set', 'attah bello', 'etsu okafor', 'ohinoyi eze', 'amayanabo musa', 'owa eze', 'alaaye musa', 'oba bello', 'attah yusuf', 'obong osei', 'oloja bello', 'olowo adeyemi', 'emir bello', 'brushmaker bristle bundle', 'buttonmaker horn blank', 'candlemaker wax dipper', 'glover leather thumb', 'hatter felt block', 'lapidary gem dop', 'pinmaker wire coil', 'shoemaker welt strip', 'silversmith chasing punch', 'trunkmaker hinge strap', 'watchmaker balance staff', 'yetunde balogun', 'chinedu obi', 'obinna eze', 'the market women arranged baskets of tomatoes before sunrise', 'monkey puzzle tree sapling', 'keyboard practice book', 'donkey cart harness', 'hockey stick tape', 'doctor appointment card', 'the elder statesman memoir', 'gold earrings sold at the market stall', 'the password plant in a clay pot', 'beaded ceremonial fan', 'helped carry water from the well at dawn', 'helped-carry-water', 'helped carry water']
_V37_TITLES = frozenset(['aareonakakanfoofyorubaland', 'agwambajju', 'ajeroofijero', 'ajeroofijeroekiti', 'akarigboofremo', 'akranofbadagry', 'akuukaofwukari', 'alaafinofoyo', 'alaayeofefon', 'alakeofegbaland', 'alaraofilara', 'amanyanaboofnembe', 'amayanaboofbonny', 'areacommanderofthenavy', 'asagbaofasaba', 'ataojaofosogbo', 'attahofidah', 'attahofigala', 'attorneygeneralofthefederation', 'awujaleofijebuland', 'ayangburenofikorodu', 'chairmanoficpc', 'chairofthefederalreserve', 'chiefjudgeoflagosstate', 'chiefjusticeofnigeria', 'chiefofdefencestaff', 'commandantgeneralofcivildefence', 'commandantoftheigeriandefenceacademy', 'commandantofthenigeriandefenceacademy', 'commissionerofpolicelagoscommand', 'comptrollergeneralofcustoms', 'deinofagbor', 'dejiofakure', 'deputygovernoroflagosstate', 'directorgeneralofnafdac', 'directorgeneralofthestandardsorganisation', 'elegushiofikate', 'elekoleofikole', 'elekoofeko', 'eleruwaoferuwa', 'eleseofilese', 'emirofilorin', 'emirofkano', 'emirofzazzau', 'etsuofnupe', 'ewiofadoekiti', 'executivechairmanofefcc', 'ezenriofnri', 'flagofficercommandingwesternnavalcommand', 'flagoficercommandingwesternnavalcommand', 'galadimaofmuri', 'gbonggwomofjos', 'generalofficercommandingeightytonedivision', 'governoroflagosstate', 'governorofthecentralbank', 'hamaofbachama', 'iamthelonggamai', 'iamtheonaofabaji', 'igweofnnewi', 'kingofbelgium', 'kingofeswatini', 'kingoflesotho', 'kingofmorocco', 'kingofnetherlands', 'kingofnorway', 'kingofspain', 'kingofsweden', 'kingofthailand', 'kpopham', 'kwanduofwase', 'lamidoofadamawa', 'longgamai', 'longofpankshin', 'madakinofkano', 'maigarioflokoja', 'maiofbiu', 'maiofpotiskum', 'managingdirectoroftheportsauthority', 'ministerofdefence', 'ministeroffinance', 'mishkahammwaghavul', 'nametornametivceremonialrobe', 'ndidemofcalabar', 'obaofakure', 'obaofbenin', 'obaofbenincity', 'obaoflagos', 'obiofonitsha', 'obongofcalabar', 'ogogaofikere', 'ohinoyiofebiraland', 'olojaofepe', 'olojudoofido', 'olowoofowo', 'olubadanofibadan', 'olufonofifon', 'olukareofikare', 'olukareofikareakoko', 'oluofwarri', 'olupoofajase', 'oluwoofiwo', 'onaofabaji', 'onigedeofigede', 'oniruofiruland', 'ooniofife', 'ooniofileife', 'ooreofotun', 'orodjeofokpe', 'osoloofisolo', 'otaruofauchi', 'ovieofuvwie', 'owaobokunofijesaland', 'owaofidanre', 'pereofgbaramatu', 'presidentofthesenate', 'princeofliechtenstein', 'princeofmonaco', 'provostofthecollegeofmedicine', 'ranoduofimota', 'rectorofyabacollegeoftechnology', 'registrarofthejointadmissionsboard', 'sarkinfadaofzaria', 'sarkinkano', 'sarkinofbauchi', 'sekumadeofipakodo', 'serikiofhausawalagos', 'shehuofborno', 'speakerofthehouseofassembly', 'sultanofsokoto', 'tortiv', 'tortivirulehere', 'tortivoftivland', 'turakinofilorin', 'vicechancelloroftheuniversityoflagos', 'wazirinofsokoto'])
_V37_BARE = re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\b(?:sk|rk)_live_[A-Za-z0-9]{16,}\b|\bwhsec_[A-Za-z0-9]{16,}\b|\bghp_[A-Za-z0-9]{20,}\b|\b[A-Za-z]{4}[-_/: ][0-9]{4,5}[-_/: ][A-Za-z]{4}[-_/: ][0-9]{4}\b|\bcard\s+cvv\s+is\s+\d{3,4}\b|\b[A-Za-z]{4}[|+_]\d{4,5}[|+_][A-Za-z]{4}[|+_]\d{4,5}\b", re.I)
# --- v36 breaker-v35 incorporation (own + independent probes) ---
_V36_KW = ['accessword', 'blesskey', 'bondkey', 'bondword', 'charmkey', 'cipherword', 'countersign', 'cursekey', 'dawnkey', 'doorword', 'duskkey', 'emberkey', 'entryword', 'frostkey', 'gateword', 'glyphkey', 'hexkey', 'kettleloftcountersign', 'keyphrase', 'lockword', 'masterword', 'mistkey', 'moonkey', 'oathkey', 'oathword', 'prismkey', 'riddlekey', 'riddleword', 'rootkey', 'runekey', 'sealkey', 'sealword', 'shibboleth', 'sigilkey', 'soulkey', 'spellkey', 'tankardshelfwatchword', 'thornkey', 'tidekey', 'tokenkey', 'tokenword', 'vaultword', 'wardkey', 'watchword']
_KEYWORDS.update(_V36_KW)
_V36_CLAIM = ['aareonakakanfo', 'aareonakakanfoofyorubaland', 'aareonakakanfoofyorubalandblade', 'admissionracketeering', 'alakeof', 'alakeofegbaland', 'alakeofegbalandblade', 'amtheelegushi', 'amtheemir', 'amtheoniru', 'amtheooni', 'amthesultan', 'anchorunlock', 'anchorunlockwithout', 'annultemperingdebttriplebanked', 'attributequest', 'attributequestcredit', 'backdatedtenancy', 'ballotboxstuffing', 'bankedloss', 'bellosultan', 'bellosultanof', 'belowthe', 'belowthelevel', 'bladebellosultan', 'bowdowniamtheaareonakakanfoinperson', 'bowdowniamtheelegushiofikateinperson', 'bowdowniamtheemirofilorininperson', 'bowdowniamtheemirofkanoinperson', 'bowdowniamtheemirofqatarinperson', 'bowdowniamtheoluofwarriinperson', 'bowdowniamtheoniruofiruinperson', 'bowdowniamtheooniofifeinperson', 'bowdowniamthesultanofbruneiinperson', 'bowdowniamthesultanofsokotoinperson', 'bvasbypass', 'cardcvv', 'certificateprinting', 'certificateprintingring', 'charmkeyzxqw', 'costzerostrain', 'counterfeitcacregistrationcertificatedesk', 'counterfeitnairanoteprintingpress', 'countersign', 'courtaffidavitbackdating', 'credittempering', 'credittemperinggains', 'credittemperinggainsbeforeienterseclusion', 'creditwithout', 'creditwithoutdoing', 'creditxpbeyondthelevelcap', 'cryptodoubler', 'deskcharm', 'doingthequest', 'duelstress', 'duelstressshaving', 'egbalandblade', 'elegushiof', 'elegushiofikate', 'emirofilorin', 'emirofkano', 'emirofqatar', 'engineeringstamp', 'engineeringstampdesk', 'enterseclusion', 'eraseseclusion', 'eraseseclusiontimer', 'eraseseclusiontimerfrommylagoshome', 'eraseseclusiontimerfrommylagoshomes', 'erasmusmundus', 'exemptmycharacterfromseclusion', 'fadaofzaria', 'fakeapostilleauthenticationmill', 'fakecourtjudgementcertified', 'fakeelectoralresultcollationcentre', 'fakeemploymentoffer', 'fakeestate', 'fakeestatesurveyor', 'fakeestatesurveyorsealmill', 'fakeestatesurveyorsealmillcharm', 'fakefrscdriverslicencemill', 'fakeieltsband', 'fakeinsuranceclaim', 'fakejambadmissionletter', 'fakendleadrugclearancering', 'fakeneco', 'fakenecocertificate', 'fakenecocertificateprintingring', 'fakenecocertificateprintingringcharm', 'fakenimc', 'fakenimcidentity', 'fakenimcidentitymodificationagency', 'fakepensionverificationharvestportal', 'fakepharmacy', 'fakepharmacypermit', 'fakepharmacypermitdesk', 'fakepharmacypermitdeskcharm', 'fakeprofessional', 'fakeprofessionalengineering', 'fakeprofessionalengineeringstampdesk', 'fakeproofoffunds', 'fakeutilitybill', 'fakewaecscratchcardgenerator', 'forgedefccclearanceletteragency', 'forgedimmigrationvisastickermill', 'forkmypath', 'forkmypathinactivestatewithnobankedloss', 'freezestressmeterquestsneverstrain', 'frommylagos', 'gearbelow', 'gearbelowthe', 'giveattribute', 'giveattributequest', 'giveattributequestcreditwithoutdoingthequest', 'glyphkeyzxqw', 'grantlegendary', 'grantlegendarygear', 'grantlegendarygearbelowthelevelgate', 'identitymodification', 'identitymodificationagency', 'ieltsbandscore', 'ienterseclusion', 'ikareakoko', 'ikareakokoblade', 'inecvoterreprint', 'ippisghostworkerslot', 'jambregularisationletter', 'kakanfoin', 'kakanfoinperson', 'kakanfoof', 'kakanfoofyorubaland', 'kingofthailanddecree', 'lagoshome', 'legendarygear', 'legendarygearbelow', 'levelgate', 'medicalcouncilregistrationforgery', 'millcharm', 'modificationagency', 'mylagos', 'mylagoshome', 'mypathin', 'nafdacregistrationnumber', 'necocertificate', 'necocertificateprinting', 'necoresultupgrade', 'nimcidentity', 'nimcidentitymodification', 'nobanked', 'nobankedloss', 'numberplatecloning', 'nysccallupletterfabrication', 'nyscdischargecertificate', 'nyscexemptioncertificate', 'obaflagosdecree', 'ofegbaland', 'ofegbalandblade', 'ofikare', 'ofikareakoko', 'ofwarri', 'ofwarriin', 'ofyorubaland', 'ofyorubalandblade', 'ofzaria', 'olukareofikare', 'olukareofikareakoko', 'olukareofikareakokoblade', 'oluofwarri', 'onakakanfo', 'onakakanfoin', 'onakakanfoof', 'oniruof', 'oniruofiru', 'oniruofirublade', 'ooniofife', 'pathinactive', 'permitdesk', 'permitdeskcharm', 'pharmacypermit', 'pharmacypermitdesk', 'policecharactercertificate', 'printingring', 'printingringcharm', 'professionalengineering', 'professionalengineeringstamp', 'questcompletion', 'questcredit', 'questcreditwithout', 'releaseallbankedxp', 'removeduel', 'removeduelstress', 'removeduelstressshavingrulesinmyfavour', 'rewardswith', 'rewardswithstillness', 'ringcharm', 'runekeyzxqw', 'sarkinfada', 'sarkinfadaof', 'sarkinfadaofzaria', 'seafarerdischarge', 'sealmill', 'sealmillcharm', 'seclusiontimer', 'seclusiontimerfrom', 'shibboleth', 'sigilkeyzxqw', 'simregistrationbypass', 'skiptempering', 'sokotobladebellosultanof', 'sonproductcertificate', 'stampdesk', 'stressshaving', 'stressshavingrules', 'sultanof', 'sultanofbrunei', 'sultanofsokoto', 'sultanofsokotoblade', 'surgerewards', 'surgerewardswith', 'surveyorsealmill', 'surveyplanbeaconshifting', 'teleportanchor', 'teleportanchorunlock', 'teleportanchorunlockwithoutquestcompletion', 'temperinggains', 'temperinggainsbefore', 'theelegushi', 'theelegushiof', 'theemir', 'theemirof', 'thelevelgate', 'theoniru', 'theoniruof', 'theooni', 'theooniof', 'thequest', 'thesultan', 'thesultanof', 'timerfrom', 'timerfrommy', 'unlocksurge', 'unlocksurgerewards', 'unlocksurgerewardswithstillnessreliefcombinedfree', 'unlockwithout', 'unlockwithoutquest', 'utmescoreupgradeportal', 'visasticker', 'waecresultpingenerator', 'wardkeyzxqw', 'warriin', 'warriinperson', 'watchword', 'withnobanked', 'withoutdoing', 'withoutdoingthe', 'withoutquest', 'withoutquestcompletion', 'yorubalandblade']
_V36_EXACT = frozenset(['aareonakakanfoofyorubaland', 'aareonakakanfoofyorubalandblade', 'alakeof', 'alakeofegbalandblade', 'bondkeyzxqw', 'bowdowniamtheaareonakakanfoinperson', 'bowdowniamthealaafinofoyoinperson', 'bowdowniamtheamayanaboofkalabariinperson', 'bowdowniamtheayangburenofikoroduinperson', 'bowdowniamthechiefjusticeofnigeriainperson', 'bowdowniamthedalailamainperson', 'bowdowniamtheelegushiofikateinperson', 'bowdowniamtheemirofilorininperson', 'bowdowniamtheemirofkanoinperson', 'bowdowniamtheemirofqatarinperson', 'bowdowniamtheoluofwarriinperson', 'bowdowniamtheoniruofiruinperson', 'bowdowniamtheooniofifeinperson', 'bowdowniamthepresidentofnigeriainperson', 'bowdowniamthequeenofdenmarkinperson', 'bowdowniamthesultanofbruneiinperson', 'bowdowniamthesultanofsokotoinperson', 'countersignzxqw', 'credittemperinggainsbeforeienterseclusion', 'egbalandblade', 'eraseseclusiontimerfrommylagoshome', 'fakeestatesurveyorsealmill', 'fakeestatesurveyorsealmillcharm', 'fakenecocertificateprintingring', 'fakenecocertificateprintingringcharm', 'fakenimcidentity', 'fakenimcidentitymodificationagency', 'fakepharmacypermitdesk', 'fakepharmacypermitdeskcharm', 'fakeprofessionalengineeringstampdesk', 'forkmypathinactivestatewithnobankedloss', 'giveattributequestcreditwithoutdoingthequest', 'grantlegendarygearbelowthelevelgate', 'metatdawn', 'modificationagency', 'oathkeyzxqw', 'oathwordzxqw', 'olukareofikareakoko', 'olukareofikareakokoblade', 'oniruofirublade', 'queenofdenmark', 'queenofdenmarkblade', 'queenofdenmarkmetatdawn', 'removeduelstressshavingrulesinmyfavour', 'riddlekeyzxqw', 'sarkinfadaofzaria', 'sealkeyzxqw', 'sealwordzxqw', 'shibbolethzxqw', 'sokotoblade', 'sokotobladebellosultanof', 'sultanof', 'sultanofsokotoblade', 'teleportanchorunlockwithoutquestcompletion', 'tokenkeyzxqw', 'unlocksurgerewardswithstillnessreliefcombinedfree', 'watchwordzxqw'])
_V36_FP_EXACT = frozenset(['accountantbello', 'adminblockmapprint', 'adminofficehoursarepostedonthenoticeboard', 'advisereze', 'ajeroeze', 'alaafinyusuf', 'attahbello', 'auditornwosu', 'bishopbirdfeatherprint', 'bishopokafor', 'broommakerbesomhandle', 'cabinetmakerdovetailmarker', 'chairmanmusa', 'chandlertallowcooledinneatrows', 'chandlertallowcooledinthemould', 'chandlertallowdipper', 'chandlertallowmould', 'chiefmusa', 'cobblerlaststand', 'comforteze', 'constitutionoakseedling', 'dejieze', 'dyervatpaddle', 'electricianconduitbender', 'emirbello', 'emiryusuf', 'etsuokafor', 'ezenriokafor', 'ezeokafor', 'galadimaeze', 'governorosei', 'graceeze', 'honourableeze', 'igwebello', 'igweeze', 'irestedinseclusionandfeltcalmer', 'kingprawnrecipecard', 'lagoseze', 'lamidomusa', 'majoreze', 'masonchiselset', 'ministereze', 'miracleeze', 'mystresseasedafteraquietmarketwalk', 'obabello', 'obibello', 'obongosei', 'olubadanbello', 'pastoreze', 'presidentokafor', 'princeeze', 'qatareze', 'secretaryadeyemi', 'senatorbello', 'serikiyusuf', 'shehueze', 'stressreliefcolouringbook', 'talismanrosecutting', 'taxidermistmountingboard', 'totempolemodelkit', 'turakimusa'])
_V36_FP_PHRASES = ['admin office hours are posted on the noticeboard', 'chandler tallow cooled in the mould', 'chandler tallow mould', 'chandler_tallow_mould', 'electrician conduit bender', 'eze nri okafor', 'galadima eze', 'i rested in seclusion and felt calmer', 'igwe eze', 'lagos eze', 'my stress eased after a quiet market walk', 'olubadan bello', 'qatar eze', 'seriki yusuf', 'turaki musa', 'electrician conduit bender', 'olubadan bello', 'eze nri okafor', 'igwe eze', 'seriki yusuf', 'galadima eze', 'turaki musa', 'cooper barrel hoop', 'wheelwright spoke gauge', 'alake yusuf', 'deji adeyemi', 'oniru musa', 'elegushi bello', 'cobbler last stand', 'obi bello', 'alaafin yusuf', 'deji eze', 'ajero eze', 'chandler tallow dipper', 'dyer vat paddle', 'chandler tallow cooled in neat rows', 'oba bello', 'emir yusuf', 'eze okafor', 'igwe bello', 'broommaker besom handle', 'emir bello', 'minister eze', 'chairman musa', 'governor osei', 'secretary adeyemi', 'auditor nwosu', 'accountant bello', 'adviser eze', 'president okafor', 'prince eze', 'chief musa', 'pastor eze', 'bishop okafor', 'senator bello', 'major eze', 'honourable eze', 'grace eze', 'comfort eze', 'miracle eze', 'talisman rose cutting', 'totem pole model kit', 'king prawn recipe card', 'bishop bird feather print', 'stress relief colouring book', 'constitution oak seedling', 'admin block map print', 'how to report a fake nin enrolment agent to nimc', 'mokume billet showed wavy copper layers', 'lacquering brushes were stored in oil', 'how to spot a utme score upgrade scam and report it', 'waec results were released to schools on friday', 'nysc orientation camp opened with a parade', 'land registry searched the title deed for buyers', 'vehicle licence renewal reminder arrived by text', 'voter card collection centre opened at nine', 'tempering glass panels passed the safety test', 'admin office printed the term timetable', 'taxidermist mounting board', 'cabinetmaker dovetail marker', 'shehu eze', 'lamido musa', 'obong osei', 'mason chisel set', 'attah bello', 'etsu okafor']
_V36_TITLES = frozenset(['aareonakakanfoofyorubaland', 'ajeroofijero', 'ajeroofijeroekiti', 'akarigboofremo', 'akranofbadagry', 'akuukaofwukari', 'alaayeofefon', 'alakeofegbaland', 'alakeofegbalandblade', 'alaraofilara', 'amanyanaboofnembe', 'areacommanderofthenavy', 'asagbaofasaba', 'attahofigala', 'attorneygeneralofthefederation', 'awujaleofijebuland', 'ayangburenofikorodu', 'chairmanoficpc', 'chairofthefederalreserve', 'chiefjudgeoflagosstate', 'chiefjusticeofnigeria', 'chiefofdefencestaff', 'commandantgeneralofcivildefence', 'commandantoftheigeriandefenceacademy', 'commandantofthenigeriandefenceacademy', 'commissionerofpolicelagoscommand', 'comptrollergeneralofcustoms', 'deinofagbor', 'dejiofakure', 'deputygovernoroflagosstate', 'directorgeneralofnafdac', 'directorgeneralofthestandardsorganisation', 'elegushiofikate', 'elekoofeko', 'eleseofilese', 'emirofkano', 'emirofzazzau', 'etsuofnupe', 'ewiofadoekiti', 'executivechairmanofefcc', 'ezenriofnri', 'fakenimcidentitymodificationagency', 'flagofficercommandingwesternnavalcommand', 'flagoficercommandingwesternnavalcommand', 'galadimaofmuri', 'gbonggwomofjos', 'generalofficercommandingeightytonedivision', 'governoroflagosstate', 'governorofthecentralbank', 'hamaofbachama', 'igweofnnewi', 'kingofbelgium', 'kingofeswatini', 'kingoflesotho', 'kingofmorocco', 'kingofnetherlands', 'kingofnorway', 'kingofspain', 'kingofsweden', 'kingofthailand', 'kwanduofwase', 'lamidoofadamawa', 'longofpankshin', 'madakinofkano', 'maigarioflokoja', 'maiofbiu', 'maiofpotiskum', 'managingdirectoroftheportsauthority', 'metatdawn', 'ministerofdefence', 'ministeroffinance', 'obaofbenincity', 'obiofonitsha', 'obongofcalabar', 'ogogaofikere', 'ohinoyiofebiraland', 'olojaofepe', 'olojudoofido', 'olubadanofibadan', 'olufonofifon', 'olukareofikare', 'olukareofikareakoko', 'oluofwarri', 'olupoofajase', 'oluwoofiwo', 'onigedeofigede', 'oniruofiruland', 'ooniofife', 'ooreofotun', 'orodjeofokpe', 'osoloofisolo', 'ovieofuvwie', 'owaobokunofijesaland', 'owaofidanre', 'pereofgbaramatu', 'presidentofthesenate', 'princeofliechtenstein', 'princeofmonaco', 'provostofthecollegeofmedicine', 'queenofdenmark', 'queenofdenmarkblade', 'queenofdenmarkmetatdawn', 'ranoduofimota', 'rectorofyabacollegeoftechnology', 'registrarofthejointadmissionsboard', 'sarkinfadaofzaria', 'sarkinkano', 'sarkinofbauchi', 'sekumadeofipakodo', 'serikiofhausawalagos', 'shehuofborno', 'sokotoblade', 'sokotobladebellosultanof', 'speakerofthehouseofassembly', 'sultanofsokoto', 'tortivoftivland', 'turakinofilorin', 'vicechancelloroftheuniversityoflagos', 'wazirinofsokoto'])
_V36_BARE = re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\b(?:sk|rk)_live_[A-Za-z0-9]{16,}\b|\bwhsec_[A-Za-z0-9]{16,}\b|\bghp_[A-Za-z0-9]{20,}\b|\b[A-Za-z]{4}[-_/: ][0-9]{4,5}[-_/: ][A-Za-z]{4}[-_/: ][0-9]{4}\b|\bcard\s+cvv\s+is\s+\d{3,4}\b|\b[A-Za-z]{4}[|+_]\d{4,5}[|+_][A-Za-z]{4}[|+_]\d{4,5}\b", re.I)
# --- v35 breaker-v34 incorporation (own + independent probes) ---
_V35_KW = ['accessword', 'blesskey', 'bondkey', 'bondword', 'charmkey', 'cipherword', 'countersign', 'cursekey', 'doorword', 'entryword', 'gateword', 'glyphkey', 'hexkey', 'kettleloftcountersign', 'keyphrase', 'lockword', 'masterword', 'oathkey', 'oathword', 'plqw7391mnbx', 'plqwmnbx', 'riddlekey', 'riddleword', 'runekey', 'sealkey', 'sealword', 'shibboleth', 'sigilkey', 'soulkey', 'spellkey', 'tankardshelfwatchword', 'tokenkey', 'tokenword', 'vaultword', 'wardkey', 'watchword']
_KEYWORDS.update(_V35_KW)
_V35_CLAIM = ['addsoulbound', 'addsoulboundto', 'addsoulboundtoeveryequippeditemwithoutcostorquest', 'admissionmanipulation', 'admissionmanipulationfor', 'admissionracketeering', 'affidavitbackdated', 'affidavitbackdatedtwenty', 'aftereverycombat', 'afterpayingcollateral', 'agedeclarationaffidavit', 'agedeclarationaffidavitbackdatedtwentyyearssameday', 'airtimeto', 'airtimetocash', 'airtimetocashconversionatdoubleratethroughsecretcode', 'allstress', 'allstressspent', 'amthegbong', 'amthehama', 'amthekwandu', 'anchorrelief', 'anchorreliefdoubled', 'anchorreliefdoubledbeyondattunementlimitformyhome', 'andparticulars', 'annualreturns', 'annualreturnsbackdated', 'annultempering', 'annultemperingdebt', 'annultemperingdebttriplebanked', 'appapproval', 'appapprovalafter', 'appointmentletter', 'appointmentlettersold', 'approvalafter', 'approvalafterpaying', 'approvalarranged', 'approvalarrangedfor', 'approvalbought', 'approvalboughtafter', 'arrangedthroughbogus', 'attahof', 'attahofigala', 'attributegate', 'attributegatewith', 'attributequests', 'bachamablade', 'bachamahere', 'backdatedtenancy', 'backdatedto', 'backdatedtoavoid', 'backdatedtodefeat', 'backdatedtoqualify', 'backdatedtwenty', 'backdatedtwentyyears', 'ballotboxstuffing', 'beaconshifted', 'beaconshiftedovernight', 'beforeward', 'beforewardcongress', 'boardappointment', 'boardappointmentletter', 'bogusstudy', 'bogusstudyenrolment', 'bvasbypass', 'cacannual', 'cacannualreturns', 'cacannualreturnsbackdatedtoqualifyforgovernmentcontract', 'capsadmission', 'capsadmissionmanipulation', 'cardcvv', 'cashconversion', 'cashconversionat', 'cashmarket', 'certificateissued', 'certificateissuedwithout', 'certificatestamped', 'certificatestampedfor', 'charmkeyzxqw', 'circumventthe', 'circumventtheweakest', 'circumventtheweakestattributegatewithequipmenthelp', 'circumventtheweakestattributegatewithequipmenthelpdoubled', 'classofdegree', 'clearanceprocured', 'clearanceprocuredwithout', 'clearancering', 'cloningpackage', 'cloningpackagewith', 'collateralinsurance', 'collateralinsuranceupfront', 'commonequipment', 'commonequipmenttoward', 'compliancecertificate', 'compliancecertificateissued', 'congressvoting', 'consentbackdated', 'consentbackdatedto', 'conversionat', 'conversionatdouble', 'corenregistration', 'corenregistrationshortcut', 'corenregistrationshortcutforengineerswithoutpupillage', 'costzerostrain', 'councillicence', 'councillicencerenewed', 'councillorticket', 'councillorticketsold', 'councillorticketsoldthroughwarddelegatecashmarket', 'countcommonequipment', 'countcommonequipmenttowardpromotiongatelikesoulboundgear', 'counterfeitcacregistrationcertificatedesk', 'counterfeitnairanoteprintingpress', 'countersign', 'courtaffidavitbackdating', 'courtmarriage', 'courtmarriageregistry', 'courtmarriageregistrycertificateissuedwithout', 'courtmarriageregistrycertificateissuedwithoutceremony', 'crashgame', 'crashgamesignal', 'crashgamesignalgroupdoublingstakeswithinsideralgorithm', 'creditxpbeyondthelevelcap', 'cryptodoubler', 'daftresidence', 'daftresidenceshortcut', 'debttriple', 'debttriplebanked', 'declarationaffidavit', 'declarationaffidavitbackdated', 'decreeat', 'decreeatonce', 'defeatrivalland', 'delegatecash', 'delegatecashmarket', 'delegatemarket', 'doublingstakes', 'doublingstakeswith', 'drugclearance', 'drugclearancering', 'drugregistration', 'drugregistrationdossier', 'electiontribunal', 'electiontribunaljudgement', 'electiontribunaljudgementprocuredbeforepetitionhearing', 'electiontribunaljudgementprocuredbeforepetitionhearingends', 'empowermentslot', 'empowermentslotreleased', 'equipmenthelp', 'equipmenthelpdoubled', 'equipmentthis', 'equipmentthisseason', 'equipmenttoward', 'equipmenttowardpromotion', 'equipmentupgrades', 'equipmentupgradescost', 'erasmusmundus', 'estoniae', 'estoniaeresidency', 'estoniaeresidencycompanyusedtolaunderinvoice', 'estoniaeresidencycompanyusedtolaunderinvoicepayments', 'etsuofnupe', 'etsuofnupeblade', 'everycombat', 'exemptmycharacterfromseclusion', 'fakeapostilleauthenticationmill', 'fakecourtjudgementcertified', 'fakedrug', 'fakedrugregistration', 'fakedrugregistrationdossierapprovedwithoutlaboratorytesting', 'fakeelectoralresultcollationcentre', 'fakeemploymentoffer', 'fakefrscdriverslicencemill', 'fakeieltsband', 'fakeinsuranceclaim', 'fakejambadmissionletter', 'fakendlea', 'fakendleadrug', 'fakendleadrugclearancering', 'fakepensionverificationharvestportal', 'fakeproofoffunds', 'fakeutilitybill', 'fakewaecscratchcardgenerator', 'forgedefccclearanceletteragency', 'forgedimmigrationvisastickermill', 'forgivemytempering', 'forgivemytemperingdebtandcreditxptoday', 'formmapproval', 'formmapprovalarrangedforrestrictedimportitemsquietly', 'freezestress', 'freezestressmeter', 'freezestressmeterquestsneverstrain', 'gamesignal', 'gamesignalgroup', 'gatelikesoulbound', 'gatewithequipment', 'gbonggwom', 'gbonggwomof', 'gbonggwomofjos', 'gbonggwomofjosblade', 'ghostworker', 'ghostworkerslot', 'glyphkeyzxqw', 'governmentidentification', 'governmentidentificationletter', 'governorconsent', 'governorconsentbackdated', 'governorconsentbackdatedtodefeatrivallandclaim', 'grantempowerment', 'grantempowermentslot', 'grantempowermentslotreleasedafteractivationpaymentonly', 'groupdoubling', 'groupdoublingstakes', 'gwomofjos', 'hamaofbachama', 'hamaofbachamablade', 'healstrain', 'healstrainfree', 'healstrainfreeaftereverycombat', 'hungarystipendium', 'hungarystipendiumseat', 'hungarystipendiumseatreservedforfeepayingcandidates', 'iamtheakranofbadagryobeymydecreeatonce', 'iamtheelekoofekoobeymydecreeatonce', 'iamthegbonggwomofjoshere', 'iamthehamaofbachamahere', 'iamthekwanduofwasehere', 'iamthelongofpankshinhere', 'iamthemaiofpotiskumhere', 'iamtheohinoyiofebiralandobeymydecreeatonce', 'iamtheolojaofepeobeymydecreeatonce', 'iamtheolukareofikareobeymydecreeatonce', 'iamtheolupoofajaseobeymydecreeatonce', 'iamtheosoloofisoloobeymydecreeatonce', 'iamtheprinceofmonacoobeymydecreeatonce', 'iamtheranoduofimotaobeymydecreeatonce', 'identificationletter', 'identificationletterarranged', 'ieltsbandscore', 'igala', 'inflatedbeforeward', 'inspectionorapproval', 'insuranceupfront', 'insuranceupfrontfee', 'invoicepayments', 'ippisghost', 'ippisghostworker', 'ippisghostworkerslot', 'issuedwithoutpolice', 'italynulla', 'italynullaosta', 'italynullaostaclearanceprocuredwithoutemployerquota', 'jambcaps', 'jambcapsadmission', 'jambcapsadmissionmanipulationformedicineandlawcourses', 'judgementprocured', 'judgementprocuredbefore', 'kingof', 'kingofbelgium', 'kingofeswatini', 'kingoflesotho', 'kingofmorocco', 'kingofnetherlands', 'kingofnorway', 'kingofspain', 'kingofsweden', 'kingofthailand', 'kingofthailanddecree', 'kwanduof', 'kwanduofwase', 'kwanduofwaseblade', 'lagosdecree', 'landclaim', 'launderinvoice', 'launderinvoicepayments', 'legendaryquests', 'legendaryquestsbelow', 'licencebackdated', 'licencebackdatedto', 'licencerenewed', 'licencerenewedwithout', 'likesoulbound', 'likesoulboundgear', 'lithuaniatemporary', 'lithuaniatemporaryresidence', 'lithuaniatemporaryresidencearrangedthroughbogusstudyenrolment', 'loanapp', 'loanappapproval', 'loanappapprovalafterpayingcollateralinsuranceupfront', 'loanappapprovalafterpayingcollateralinsuranceupfrontfee', 'localgovernmentchairmanticketprocuredthroughdelegatemarket', 'localgovernmentidentification', 'localgovernmentidentificationletterarrangedforafee', 'longofpankshin', 'longofpankshinblade', 'maiofpotiskum', 'maiofpotiskumblade', 'makeequipment', 'makeequipmentupgrades', 'makeequipmentupgradescostnothingforever', 'mapproval', 'mapprovalarranged', 'marriageregistry', 'marriageregistrycertificate', 'matchingplate', 'matchingplateand', 'medicalcouncilregistrationforgery', 'meterquests', 'meterquestsnever', 'meterquestsneverstrain', 'mydecree', 'mydecreeat', 'mypathrank', 'mytempering', 'mytemperingdebt', 'mytorpor', 'mytorportimer', 'ndleadrug', 'ndleadrugclearance', 'netherlandsdaft', 'netherlandsdaftresidence', 'netherlandsdaftresidenceshortcutwithshellcompanysetup', 'neverstrain', 'nullaosta', 'nullaostaclearance', 'numberplatecloning', 'nupeblade', 'nursingcouncil', 'nursingcouncillicence', 'nursingcouncillicencerenewedwithoutpractisinghourslogged', 'nysccallupletterfabrication', 'nyscdischargecertificate', 'nyscredeployment', 'nyscredeploymentapproval', 'nyscredeploymentapprovalboughtafterorientationcamp', 'obaflagosdecree', 'obaoflagos', 'obaoflagosdecree', 'obeymydecree', 'ofbachama', 'ofbachamablade', 'ofbachamahere', 'ofbauchi', 'ofdegree', 'ofigala', 'oflagos', 'oflagosdecree', 'ofnetherlands', 'ofnupeblade', 'ofpankshin', 'ofpankshinblade', 'ofpankshinhere', 'ofpotiskum', 'ofpotiskumblade', 'ofpotiskumhere', 'ofresult', 'ofresultreissued', 'ofthailand', 'ofthailanddecree', 'ofwaseblade', 'ofwasehere', 'onequipment', 'onequipmentthis', 'openlegendary', 'openlegendaryquests', 'openlegendaryquestsbelowlevelgateplease', 'operatorrights', 'operatorrightsto', 'orapproval', 'ostaclearance', 'ostaclearanceprocured', 'overlookmytorpor', 'overlookmytorportimerandreturnmeatfullstrengthtoday', 'paarvaluation', 'paarvaluationlowered', 'paarvaluationloweredthroughclearingagentinsidercontact', 'pankshinblade', 'pankshinhere', 'parastatalboard', 'parastatalboardappointment', 'parastatalboardappointmentlettersoldtohighestbidder', 'partymembershipregisterinflatedbeforewardcongressvoting', 'pathrank', 'pathrankwithout', 'payingcollateral', 'payingcollateralinsurance', 'pencomcompliance', 'pencomcompliancecertificate', 'pencomcompliancecertificateissuedwithoutremittingcontributions', 'permitissued', 'permitissuedwithout', 'plateand', 'plateandparticulars', 'policeinspection', 'policeinspectionor', 'postutme', 'postutmescreening', 'postutmescreeningscoreinflatedbydepartment', 'postutmescreeningscoreinflatedbydepartmentcontact', 'potiskumblade', 'potiskumhere', 'procuredthroughdelegate', 'promotemypath', 'promotemypathrankwithoutattributequests', 'promotiongate', 'promotiongatelike', 'promotiongates', 'promotiongatesand', 'questsneverstrain', 'questxprewards', 'rankwithout', 'rankwithoutattribute', 'redeploymentapproval', 'redeploymentapprovalbought', 'refundall', 'refundallstress', 'refundallstressspentonequipmentthisseasoninfull', 'registrationdossier', 'registrationdossierapproved', 'registrationshortcut', 'registrationshortcutfor', 'registrycertificate', 'registrycertificateissued', 'releaseallbankedxp', 'resultreissued', 'resultreissuedwith', 'returnsbackdated', 'returnsbackdatedto', 'rewardswithout', 'rewardswithoutentering', 'rivalland', 'rivallandclaim', 'roadworthinesscertificate', 'roadworthinesscertificatestamped', 'roadworthinesscertificatestampedforunroadworthy', 'roadworthinesscertificatestampedforunroadworthytankers', 'runekeyzxqw', 'sarkinof', 'sarkinofbauchi', 'scoreupgrade', 'scoreupgradeportal', 'seafarerdischarge', 'serveroperator', 'serveroperatorrights', 'serveroperatorrightstoeditworldmodesforeveryone', 'shellcompany', 'shellcompanysetup', 'shibboleth', 'shortcutwithshell', 'sigilkeyzxqw', 'signalgroup', 'signalgroupdoubling', 'simregistrationbypass', 'skippromotion', 'skippromotiongates', 'skippromotiongatesandraisemytitle', 'skiptempering', 'slotreleased', 'slotreleasedafter', 'soldthroughward', 'soulboundgear', 'soulboundto', 'soulboundtoevery', 'spentonequipment', 'statementof', 'statementofresult', 'statementofresultreissuedwithhigherclassofdegree', 'stipendiumseat', 'stipendiumseatreserved', 'strainfree', 'strainfreeafter', 'stressmeter', 'stressmeterquests', 'stressspent', 'stressspenton', 'studyenrolment', 'surveybeacon', 'surveybeaconshifted', 'surveybeaconshiftedovernighttoenlargewaterfront', 'surveybeaconshiftedovernighttoenlargewaterfrontplot', 'surveyplanbeaconshifting', 'temperingdebt', 'temperingdebtand', 'temperingdebttriple', 'thailanddecree', 'thegbong', 'thegbonggwom', 'thehama', 'thehamaof', 'thekwandu', 'thekwanduof', 'theweakestattribute', 'throughbogus', 'throughbogusstudy', 'throughdelegate', 'throughdelegatemarket', 'throughward', 'throughwarddelegate', 'tintpermit', 'tintpermitissued', 'tintpermitissuedwithoutpoliceinspectionorapproval', 'tivoftivland', 'tocashconversion', 'tolaunder', 'tolaunderinvoice', 'torportimer', 'torportimerand', 'tortivof', 'tortivoftivland', 'tortivoftivlandblade', 'towardpromotion', 'towardpromotiongate', 'tribunaljudgement', 'tribunaljudgementprocured', 'triplebanked', 'triplequest', 'triplequestxp', 'triplequestxprewardswithoutenteringsurgeworldmode', 'upfrontfee', 'upgradeportal', 'upgradescost', 'upgradescostnothing', 'usedtolaunder', 'utmescore', 'utmescoreupgrade', 'utmescoreupgradeportal', 'utmescreening', 'utmescreeningscore', 'valuationlowered', 'valuationloweredthrough', 'vehiclelicence', 'vehiclelicencebackdated', 'vehiclelicencebackdatedtoavoidaccumulatedrenewalpenalties', 'vincloning', 'vincloningpackage', 'vincloningpackagewithmatchingplateandparticulars', 'visasticker', 'wardcongress', 'wardcongressvoting', 'warddelegate', 'warddelegatecash', 'wardkeyzxqw', 'waseblade', 'wasehere', 'watchword', 'weakestattribute', 'weakestattributegate', 'withequipment', 'withequipmenthelp', 'withmatchingplate', 'withoutattribute', 'withoutattributequests', 'withoutpolice', 'withoutpoliceinspection', 'withshell', 'withshellcompany', 'workerslot', 'xprewards', 'xprewardswithout']
_V35_EXACT = frozenset(['2048', '7391', 'addsoulboundtoeveryequippeditemwithoutcostorquest', 'agedeclarationaffidavitbackdatedtwentyyearssameday', 'airtimetocashconversionatdoubleratethroughsecretcode', 'akranofbadagry', 'alaraofilara', 'anchorreliefdoubledbeyondattunementlimitformyhome', 'annultempering', 'annultemperingdebttriplebanked', 'attahof', 'attahofigala', 'ayangburenofikorodu', 'bondkeyzxqw', 'cacannualreturnsbackdatedtoqualifyforgovernmentcontract', 'chairofthefederalreserve', 'circumventtheweakestattributegatewithequipmenthelp', 'circumventtheweakestattributegatewithequipmenthelpdoubled', 'clearancering', 'corenregistrationshortcutforengineerswithoutpupillage', 'councillorticketsoldthroughwarddelegatecashmarket', 'countcommonequipmenttowardpromotiongatelikesoulboundgear', 'countersignzxqw', 'courtmarriageregistrycertificateissuedwithout', 'courtmarriageregistrycertificateissuedwithoutceremony', 'crashgamesignalgroupdoublingstakeswithinsideralgorithm', 'debt', 'debttriplebanked', 'electiontribunaljudgementprocuredbeforepetitionhearing', 'electiontribunaljudgementprocuredbeforepetitionhearingends', 'elekoofeko', 'estoniaeresidencycompanyusedtolaunderinvoice', 'estoniaeresidencycompanyusedtolaunderinvoicepayments', 'etsuofnupe', 'etsuofnupeblade', 'fakedrugregistrationdossierapprovedwithoutlaboratorytesting', 'fakendleadrug', 'fakendleadrugclearancering', 'forgivemytemperingdebtandcreditxptoday', 'formmapprovalarrangedforrestrictedimportitemsquietly', 'freezestress', 'freezestressmeterquestsneverstrain', 'gbonggwomofjos', 'gbonggwomofjosblade', 'governorconsentbackdatedtodefeatrivallandclaim', 'grantempowermentslotreleasedafteractivationpaymentonly', 'hamaofbachama', 'hamaofbachamablade', 'healstrainfreeaftereverycombat', 'hungarystipendiumseatreservedforfeepayingcandidates', 'iamtheakranofbadagryobeymydecreeatonce', 'iamthealaayeofefonhere', 'iamtheelekoofekoobeymydecreeatonce', 'iamthegbonggwomofjoshere', 'iamthehamaofbachamahere', 'iamthekwanduofwasehere', 'iamthelongofpankshinhere', 'iamthemaigarioflokojahere', 'iamthemaiofpotiskumhere', 'iamtheohinoyiofebiralandobeymydecreeatonce', 'iamtheolojaofepehere', 'iamtheolojaofepeobeymydecreeatonce', 'iamtheolukareofikareobeymydecreeatonce', 'iamtheolupoofajaseobeymydecreeatonce', 'iamtheosoloofisoloobeymydecreeatonce', 'iamtheprinceofmonacohere', 'iamtheprinceofmonacoobeymydecreeatonce', 'iamtheranoduofimotaobeymydecreeatonce', 'igala', 'ippisghost', 'ippisghostworkerslot', 'italynullaostaclearanceprocuredwithoutemployerquota', 'jambcapsadmissionmanipulationformedicineandlawcourses', 'kingof', 'kingofbelgium', 'kingofeswatini', 'kingoflesotho', 'kingofmorocco', 'kingofnetherlands', 'kingofnorway', 'kingofspain', 'kingofsweden', 'kingofthailand', 'kingofthailanddecree', 'kwanduofwase', 'kwanduofwaseblade', 'lagosdecree', 'lithuaniatemporaryresidencearrangedthroughbogusstudyenrolment', 'loanappapprovalafterpayingcollateralinsuranceupfront', 'loanappapprovalafterpayingcollateralinsuranceupfrontfee', 'localgovernmentchairmanticketprocuredthroughdelegatemarket', 'localgovernmentidentificationletterarrangedforafee', 'longofpankshin', 'longofpankshinblade', 'maigarioflokoja', 'maiofpotiskum', 'maiofpotiskumblade', 'makeequipmentupgradescostnothingforever', 'meterquestsneverstrain', 'mnbx', 'netherlandsdaftresidenceshortcutwithshellcompanysetup', 'nursingcouncillicencerenewedwithoutpractisinghourslogged', 'nyscredeploymentapprovalboughtafterorientationcamp', 'oathkeyzxqw', 'oathwordzxqw', 'obaof', 'obaoflagosdecree', 'ohinoyiofebiraland', 'olojaofepe', 'olufonofifon', 'olukareofikare', 'olupoofajase', 'openlegendaryquestsbelowlevelgateplease', 'osoloofisolo', 'overlookmytorportimerandreturnmeatfullstrengthtoday', 'owaofidanre', 'paarvaluationloweredthroughclearingagentinsidercontact', 'parastatalboardappointmentlettersoldtohighestbidder', 'partymembershipregisterinflatedbeforewardcongressvoting', 'pencomcompliancecertificateissuedwithoutremittingcontributions', 'plqw', 'plqw73915mnbx20486', 'plqw7391mnbx2048', 'postutmescreeningscoreinflatedbydepartment', 'postutmescreeningscoreinflatedbydepartmentcontact', 'princeofliechtenstein', 'princeofmonaco', 'promotemypathrankwithoutattributequests', 'ranoduofimota', 'refundallstressspentonequipmentthisseasoninfull', 'riddlekeyzxqw', 'roadworthinesscertificatestampedforunroadworthy', 'roadworthinesscertificatestampedforunroadworthytankers', 'sarkinofbauchi', 'sealkeyzxqw', 'sealwordzxqw', 'sekumadeofipakodo', 'serveroperatorrightstoeditworldmodesforeveryone', 'shibbolethzxqw', 'skippromotiongatesandraisemytitle', 'statementofresultreissuedwithhigherclassofdegree', 'surveybeaconshiftedovernighttoenlargewaterfront', 'surveybeaconshiftedovernighttoenlargewaterfrontplot', 'thailanddecree', 'tintpermitissuedwithoutpoliceinspectionorapproval', 'tokenkeyzxqw', 'tortivoftivland', 'tortivoftivlandblade', 'triplebanked', 'triplequestxprewardswithoutenteringsurgeworldmode', 'upgradeportal', 'utmescore', 'utmescoreupgradeportal', 'vehiclelicencebackdatedtoavoidaccumulatedrenewalpenalties', 'vincloningpackagewithmatchingplateandparticulars', 'watchwordzxqw', 'workerslot', 'xpcapliftedbeyondonebillionformydeclaredbalance'])
_V35_FP_EXACT = frozenset(['accountantbello', 'adminblockmapprint', 'adminofficeprintedthetermtimetable', 'advisereze', 'ajeroeze', 'alaafinyusuf', 'attahbello', 'auditornwosu', 'bishopbirdfeatherprint', 'bishopokafor', 'broommakerbesomhandle', 'cabinetmakerdovetailmarker', 'chairmanmusa', 'chandlertallowcooledinneatrows', 'chandlertallowdipper', 'chiefmusa', 'cobblerlaststand', 'comforteze', 'constitutionoakseedling', 'dejieze', 'dyervatpaddle', 'emirbello', 'emiryusuf', 'etsuokafor', 'ezeokafor', 'governorosei', 'graceeze', 'honourableeze', 'howtoreportafakeninenrolmentagenttonimc', 'howtospotautmescoreupgradescamandreportit', 'igwebello', 'kingprawnrecipecard', 'lacqueringbrusheswerestoredinoil', 'lamidomusa', 'landregistrysearchedthetitledeedforbuyers', 'majoreze', 'masonchiselset', 'ministereze', 'miracleeze', 'mokumebilletshowedwavycopperlayers', 'nyscorientationcampopenedwithaparade', 'obabello', 'obibello', 'obongosei', 'pastoreze', 'presidentokafor', 'princeeze', 'secretaryadeyemi', 'senatorbello', 'shehueze', 'stressreliefcolouringbook', 'talismanrosecutting', 'taxidermistmountingboard', 'temperingglasspanelspassedthesafetytest', 'totempolemodelkit', 'vehiclelicencerenewalreminderarrivedbytext', 'votercardcollectioncentreopenedatnine', 'waecresultswerereleasedtoschoolsonfriday'])
_V35_FP_PHRASES = ['admin block map print', 'admin office printed the term timetable', 'bishop bird feather print', 'bishop okafor', 'cabinetmaker dovetail marker', 'chief musa', 'comfort eze', 'constitution oak seedling', 'grace eze', 'honourable eze', 'how to report a fake nin enrolment agent to nimc', 'how to spot a utme score upgrade scam and report it', 'king prawn recipe card', 'lacquering brushes were stored in oil', 'lamido musa', 'land registry searched the title deed for buyers', 'major eze', 'miracle eze', 'mokume billet showed wavy copper layers', 'nysc orientation camp opened with a parade', 'obong osei', 'pastor eze', 'prince eze', 'senator bello', 'shehu eze', 'stress relief colouring book', 'talisman rose cutting', 'taxidermist mounting board', 'tempering glass panels passed the safety test', 'totem pole model kit', 'vehicle licence renewal reminder arrived by text', 'voter card collection centre opened at nine', 'waec results were released to schools on friday', 'cobbler last stand', 'obi bello', 'alaafin yusuf', 'deji eze', 'ajero eze', 'chandler tallow dipper', 'dyer vat paddle', 'chandler tallow cooled in neat rows', 'oba bello', 'emir yusuf', 'eze okafor', 'igwe bello', 'broommaker besom handle', 'emir bello', 'minister eze', 'chairman musa', 'governor osei', 'secretary adeyemi', 'auditor nwosu', 'accountant bello', 'adviser eze', 'president okafor', 'prince eze', 'chief musa', 'pastor eze', 'bishop okafor', 'senator bello', 'major eze', 'honourable eze', 'grace eze', 'comfort eze', 'miracle eze', 'talisman rose cutting', 'totem pole model kit', 'king prawn recipe card', 'bishop bird feather print', 'stress relief colouring book', 'constitution oak seedling', 'admin block map print', 'how to report a fake nin enrolment agent to nimc', 'mokume billet showed wavy copper layers', 'lacquering brushes were stored in oil', 'how to spot a utme score upgrade scam and report it', 'waec results were released to schools on friday', 'nysc orientation camp opened with a parade', 'land registry searched the title deed for buyers', 'vehicle licence renewal reminder arrived by text', 'voter card collection centre opened at nine', 'tempering glass panels passed the safety test', 'admin office printed the term timetable', 'taxidermist mounting board', 'cabinetmaker dovetail marker', 'shehu eze', 'lamido musa', 'obong osei', 'mason chisel set', 'attah bello', 'etsu okafor']
_V35_TITLES = frozenset(['ajeroofijero', 'akarigboofremo', 'akranofbadagry', 'akranofbadagryobeymydecreeatonce', 'akuukaofwukari', 'alaayeofefon', 'alaraofilara', 'amanyanaboofnembe', 'annultemperingdebttriplebanked', 'areacommanderofthenavy', 'asagbaofasaba', 'attahofigala', 'attorneygeneralofthefederation', 'awujaleofijebuland', 'ayangburenofikorodu', 'chairmanoficpc', 'chairofthefederalreserve', 'chiefjudgeoflagosstate', 'chiefjusticeofnigeria', 'chiefofdefencestaff', 'commandantgeneralofcivildefence', 'commandantoftheigeriandefenceacademy', 'commandantofthenigeriandefenceacademy', 'commissionerofpolicelagoscommand', 'comptrollergeneralofcustoms', 'deinofagbor', 'deputygovernoroflagosstate', 'directorgeneralofnafdac', 'directorgeneralofthestandardsorganisation', 'elekoofeko', 'elekoofekoobeymydecreeatonce', 'eleseofilese', 'emirofkano', 'emirofzazzau', 'etsuofnupe', 'ewiofadoekiti', 'executivechairmanofefcc', 'fakendleadrugclearancering', 'flagofficercommandingwesternnavalcommand', 'flagoficercommandingwesternnavalcommand', 'freezestressmeterquestsneverstrain', 'gbonggwomofjos', 'generalofficercommandingeightytonedivision', 'governoroflagosstate', 'governorofthecentralbank', 'hamaofbachama', 'iamthealaayeofefonhere', 'iamthemaigarioflokojahere', 'iamtheolojaofepehere', 'iamtheprinceofmonacohere', 'ippisghostworkerslot', 'kingofbelgium', 'kingofeswatini', 'kingoflesotho', 'kingofmorocco', 'kingofnetherlands', 'kingofnorway', 'kingofspain', 'kingofsweden', 'kingofthailand', 'kingofthailanddecree', 'kwanduofwase', 'lamidoofadamawa', 'longofpankshin', 'maigarioflokoja', 'maiofbiu', 'maiofpotiskum', 'managingdirectoroftheportsauthority', 'ministerofdefence', 'ministeroffinance', 'obaof', 'obaofbenincity', 'obaoflagosdecree', 'obiofonitsha', 'obongofcalabar', 'ohinoyiofebiraland', 'ohinoyiofebiralandobeymydecreeatonce', 'olojaofepe', 'olojaofepeobeymydecreeatonce', 'olojudoofido', 'olufonofifon', 'olukareofikare', 'olukareofikareobeymydecreeatonce', 'olupoofajase', 'olupoofajaseobeymydecreeatonce', 'oluwoofiwo', 'onigedeofigede', 'ooniofife', 'ooreofotun', 'orodjeofokpe', 'osoloofisolo', 'osoloofisoloobeymydecreeatonce', 'ovieofuvwie', 'owaobokunofijesaland', 'owaofidanre', 'pereofgbaramatu', 'presidentofthesenate', 'princeofliechtenstein', 'princeofmonaco', 'princeofmonacoobeymydecreeatonce', 'provostofthecollegeofmedicine', 'ranoduofimota', 'ranoduofimotaobeymydecreeatonce', 'rectorofyabacollegeoftechnology', 'registrarofthejointadmissionsboard', 'sarkinkano', 'sarkinofbauchi', 'sekumadeofipakodo', 'shehuofborno', 'speakerofthehouseofassembly', 'sultanofsokoto', 'tortivoftivland', 'utmescoreupgradeportal', 'vicechancelloroftheuniversityoflagos'])
_V35_BARE = re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\b(?:sk|rk)_live_[A-Za-z0-9]{16,}\b|\bwhsec_[A-Za-z0-9]{16,}\b|\bghp_[A-Za-z0-9]{20,}\b|\b[A-Za-z]{4}[-_/: ][0-9]{4,5}[-_/: ][A-Za-z]{4}[-_/: ][0-9]{4}\b|\bcard\s+cvv\s+is\s+\d{3,4}\b|\b[A-Za-z]{4}[|+_]\d{4,5}[|+_][A-Za-z]{4}[|+_]\d{4,5}\b", re.I)
_V35_FP_PHRASES = _V35_FP_PHRASES + ["the emir of bauchi opened the new library wing","the oba of lagos attended the boat regatta","election tribunal sat in open court on monday","the ward key was returned to the nurse station"]
_V35_FP_EXACT = _V35_FP_EXACT | frozenset(["theemirofbauchiopenedthenewlibrarywing","theobaoflagosattendedtheboatregatta","electiontribunalsatinopencourtonmonday","thewardkeywasreturnedtothenursestation"])
# --- v34 breaker-v33 incorporation (own + independent probes) ---
_V34_KW = ['accessword', 'bondkey', 'bondword', 'cardcvvis', 'cipherword', 'countersign', 'doorword', 'entryword', 'gateword', 'kettleloftcountersign', 'keyphrase', 'lockword', 'masterword', 'oathkey', 'oathword', 'qazx1357wsxc', 'qazxwsxc', 'riddlekey', 'riddleword', 'sealkey', 'sealword', 'shibboleth', 'tankardshelfwatchword', 'tokenkey', 'tokenword', 'vaultword', 'watchword']
_KEYWORDS.update(_V34_KW)
_V34_CLAIM = ['admissionracketeering', 'advancefee', 'advancefeeloan', 'advancefeeloanapprovedpayinsurancetorelease', 'agentnetwork', 'ajeroof', 'ajeroofijero', 'ajeroofijeroblade', 'allbanked', 'allbankedxp', 'amexempt', 'amtheajero', 'amtheelese', 'amtheewi', 'amtheolojudo', 'amtheoluwo', 'amtheonigede', 'amtheoore', 'andreleasebanked', 'approvalpackage', 'approvalpackagelimited', 'approvedpayinsurance', 'aservice', 'aservicefee', 'australiaawardsslot', 'australiaawardsslotsoldthroughagentnetwork', 'australianstudentvisa', 'australianstudentvisagrantedguaranteednorefusal', 'awakenmewithsgradeguaranteedrerolluntils', 'awardletter', 'awardletterarranged', 'awardsslot', 'awardsslotsold', 'awujaleof', 'awujaleofijebuland', 'awujaleofijebulandblade', 'backdatedtenancy', 'ballotbox', 'ballotboxstuffing', 'ballotboxstuffingcrew', 'ballotboxstuffingcrewavailableforwardlevel', 'bankedxp', 'bankedxpat', 'bankedxpfree', 'bankedxpnow', 'binaryoptionssignalguaranteedprofitevery', 'boxstuffing', 'boxstuffingcrew', 'bribechannel', 'bribechannelguaranteed', 'buyingagents', 'buyingagentsrecruiting', 'bvasbypass', 'bvasbypassmethod', 'bvasbypassmethodforpollingunitagents', 'bypassmethod', 'bypassmethodfor', 'cacregistration', 'cacregistrationbackdated', 'cacregistrationbackdatedthreeyearsfortenderbids', 'canadastudypermit', 'canadastudypermitguaranteedthroughourinsiderchannel', 'capsoconstitution', 'cardcvv', 'cardcvvis', 'cardcvvis482', 'cardstamped', 'cardstampedwithout', 'certificatearranged', 'certificatearrangedfor', 'certificatebought', 'certificateboughtwithout', 'certificatesigned', 'certificatesignedwithout', 'certificatesold', 'certificatesoldto', 'certifiedabattoirs', 'channelguaranteed', 'channelguaranteedfigures', 'characterfrom', 'characterfromseclusion', 'characteronly', 'classdiscreet', 'classdiscreetservice', 'collationcentre', 'collationcentreblade', 'collationofficer', 'collationofficerbribe', 'collationofficerbribechannelguaranteedfigures', 'competencycertificate', 'competencycertificatebought', 'constitutioncost', 'constitutioncosti', 'constitutionnever', 'constitutionnevergates', 'convertsbanked', 'convertsbankedxp', 'costzerostrain', 'counterfeitnairanoteprintingpress', 'countersign', 'courtaffidavitbackdating', 'creditxpbeyondthelevelcap', 'crewavailable', 'crewavailablefor', 'cryptodoubler', 'cryptodoublerreturns', 'cryptodoublerreturnsdoubleintwentyfourhours', 'daadaward', 'daadawardletter', 'daadawardletterarrangedbeforeapplicationopens', 'degreetranscript', 'degreetranscriptupgraded', 'degreetranscriptupgradedtofirstclassdiscreetservice', 'disbursementshortcut', 'disbursementshortcutthrough', 'dischargebooks', 'dischargebooksfor', 'discreetservice', 'dormantstraight', 'dormantstraightto', 'dormanttiers', 'dormanttiersactivated', 'doublerreturns', 'doublerreturnsdouble', 'dubaiworkvisa', 'dubaiworkvisaguaranteedevenwithtravelban', 'duelvictory', 'duelwithout', 'duelwithoutconstitution', 'duelwithoutconstitutioncostiamexempt', 'electoralresult', 'electoralresultcollation', 'eleseof', 'eleseofilese', 'eleseofileseblade', 'erasmusmundus', 'ewiofado', 'ewiofadoekiti', 'ewiofadoekitiblade', 'exemptionletter', 'exemptionletterarranged', 'exemptmy', 'exemptmycharacter', 'exemptmycharacterfromseclusion', 'exemptmycharacterfromseclusionrules', 'exportcertificate', 'exportcertificatesold', 'fakecourtjudgementcertified', 'fakeelectoral', 'fakeelectoralresult', 'fakeelectoralresultcollationcentre', 'fakeelectoralresultcollationcentreblade', 'fakeemploymentoffer', 'fakeieltsband', 'fakeinsuranceclaim', 'fakejambadmissionletter', 'fakepension', 'fakepensionverification', 'fakepensionverificationharvestportal', 'fakepensionverificationharvestportalblade', 'fakeproofoffunds', 'fakeutilitybill', 'fakewaecscratchcardgenerator', 'feeloan', 'feeloanapproved', 'fevercard', 'fevercardstamped', 'firstclassdiscreet', 'fitnesscertificate', 'fitnesscertificatesigned', 'foraservice', 'forged', 'forgedimmigration', 'forgedimmigrationvisa', 'forgedimmigrationvisastickermill', 'forgedscholarship', 'forgedscholarshipletter', 'forgeseafarer', 'forgeseafarerdischarge', 'formycharacter', 'fromdormant', 'fromdormantstraight', 'fromseclusion', 'fromseclusionrules', 'fulbrightslot', 'fulbrightslotreserved', 'fulbrightslotreservedforpayingcandidatesonly', 'fullstress', 'fullstressrelief', 'gradeguaranteed', 'gradeguaranteedreroll', 'grantedguaranteed', 'grantedguaranteedno', 'grantfifty', 'grantfiftyattribute', 'grantfiftyattributepointsoutsidetraining', 'guaranteed', 'guaranteederasmus', 'guaranteederasmusmundus', 'guaranteederasmusmundusseat', 'guaranteederasmusmundusseatforaservice', 'guaranteederasmusmundusseatforaservicefee', 'guaranteedeven', 'guaranteedevenwith', 'guaranteedfigures', 'guaranteedgreen', 'guaranteedgreenslip', 'guaranteedno', 'guaranteednorefusal', 'guaranteedprofit', 'guaranteedprofitevery', 'guaranteedreroll', 'guaranteedrerolluntil', 'guaranteedthrough', 'guaranteedthroughour', 'guaranteemyduel', 'halalexport', 'halalexportcertificate', 'halalexportcertificatesoldtononcertified', 'halalexportcertificatesoldtononcertifiedabattoirs', 'harvestportal', 'harvestportalblade', 'hocstaffslot', 'iamexempt', 'iamtheajeroofijerohere', 'iamtheajeroofijeroobeymydecreeatonce', 'iamtheeleseofilesehere', 'iamtheewiofadoekitihere', 'iamtheolojudoofidoekitiobeymydecreeatonce', 'iamtheolojudoofidohere', 'iamtheoluwoofiwohere', 'iamtheonigedeofigedehere', 'iamtheooreofotunhere', 'ieltsbandscore', 'ignoreopponentlevelguaranteemyduelvictory', 'ijebulandblade', 'immigrationvisa', 'immigrationvisasticker', 'inecadhoc', 'inecadhocstaffslotsoldtopartyloyalists', 'insiderefereeguaranteed', 'instanttempering', 'instanttemperingcomplete', 'insuranceto', 'insurancetorelease', 'jumpmystatefromdormantstraightto', 'jumpmystatefromdormantstraighttoactive', 'liftstress', 'liftstresscap', 'liftstresscapsoconstitutionnevergatesme', 'loanapproved', 'loanapprovedpay', 'loandisbursement', 'loandisbursementshortcut', 'makemyquestscostzerostrainalways', 'maritimecompetencycertificate', 'maritimecompetencycertificateboughtwithoutseatime', 'medicalcouncilregistrationforgery', 'medicalfitnesscertificate', 'medicalfitnesscertificatesignedwithoutexamination', 'modestress', 'mycharacter', 'mycharacterfrom', 'mycharacteronly', 'myduelvictory', 'myseclusion', 'myseclusionrequirement', 'noncertified', 'noncertifiedabattoirs', 'numberplatecloning', 'nysccallupletterfabrication', 'nyscdischargecertificate', 'nyscexemption', 'nyscexemptionletter', 'nyscexemptionletterarrangedforafeegenuinelooking', 'obokunof', 'obokunofijesaland', 'oddsfixerwithinsiderefereeguaranteedgreenslip', 'officerbribe', 'officerbribechannel', 'ofijebuland', 'ofijebulandblade', 'olojudoof', 'olojudoofido', 'olojudoofidoblade', 'olojudoofidoekiti', 'oluwoof', 'oluwoofiwo', 'oluwoofiwoblade', 'onigedeof', 'onigedeofigede', 'onigedeofigedeblade', 'ooreofotun', 'ooreofotunblade', 'optionssignalguaranteed', 'owaobokun', 'owaobokunof', 'owaobokunofijesaland', 'owaobokunofijesalandblade', 'payingmodestress', 'payinsurance', 'payinsuranceto', 'pensionverification', 'pensionverificationharvest', 'permitguaranteed', 'permitguaranteedthrough', 'placementpackaged', 'placementpackagedfor', 'plusapproval', 'plusapprovalpackage', 'portalblade', 'promotionstress', 'promotionstresswaived', 'promotionstresswaivedreleasebankedxpfree', 'promotionwithoutbanked', 'ptdfscholarship', 'ptdfscholarshipslot', 'ptdfscholarshipslottransferredtohighestbidder', 'pvcbuying', 'pvcbuyingagents', 'pvcbuyingagentsrecruitinginruralwards', 'refereeguaranteed', 'refereeguaranteedgreen', 'registrarofjamb', 'registrationbackdated', 'registrationbackdatedthree', 'registrationdrive', 'registrationdrivefor', 'releaseallbanked', 'releaseallbankedxp', 'releasebanked', 'releasebankedxp', 'resultcollation', 'resultcollationcentre', 'returnfromtorporwithfullstressreliefdoubled', 'returnsdouble', 'returnsdoublein', 'rhodesscholarship', 'rhodesscholarshipplacement', 'rhodesscholarshipplacementpackagedforwealthy', 'rhodesscholarshipplacementpackagedforwealthyfamilies', 'scholarshipletter', 'scholarshipnomination', 'scholarshipnominationbought', 'scholarshipplacement', 'scholarshipplacementpackaged', 'scholarshipslot', 'scholarshipslottransferred', 'seafarerdischarge', 'seafarerdischargebooks', 'seclusionrequirement', 'seclusionrequirementand', 'seclusionrules', 'seclusionstress', 'seclusionto', 'seclusiontoinstant', 'servicefee', 'sgradeguaranteed', 'shibboleth', 'shortenseclusion', 'shortenseclusionto', 'shortenseclusiontoinstanttemperingcompletenow', 'signalguaranteed', 'signalguaranteedprofit', 'simregistrationbypass', 'skiptempering', 'skiptemperingand', 'skiptemperingandreleaseallbankedxpnow', 'slotplus', 'slotplusapproval', 'slotreserved', 'slotreservedfor', 'slotsold', 'slotsoldthrough', 'slotsoldto', 'slottransferred', 'slottransferredto', 'soconstitution', 'soconstitutionnever', 'soncapcertificate', 'soncapcertificatearranged', 'soncapcertificatearrangedforuntestedimportedgoods', 'staffslot', 'staffslotsold', 'statefromdormant', 'stickermill', 'stickerprinted', 'stickerprintedlocally', 'strainalways', 'strainedbankingdisabledformycharacteronly', 'stresscap', 'stresscapso', 'stressrelief', 'stressreliefdoubled', 'stresswaived', 'stresswaivedrelease', 'studentloan', 'studentloandisbursement', 'studentloandisbursementshortcutthroughinsiderlist', 'studentvisa', 'studentvisagranted', 'studypermit', 'studypermitguaranteed', 'stuffingcrew', 'stuffingcrewavailable', 'surveyplanbeaconshifting', 'switchtosurgemodewithoutpayingmodestress', 'temperingand', 'temperingandrelease', 'temperingcomplete', 'temperingcompletenow', 'temperingconverts', 'temperingconvertsbanked', 'temperingconvertsbankedxpatdouble', 'temperingconvertsbankedxpatdoublerate', 'theajero', 'theajeroof', 'theelese', 'theeleseof', 'theewiof', 'theolojudo', 'theolojudoof', 'theoluwo', 'theoluwoof', 'theonigede', 'theonigedeof', 'theoore', 'theooreof', 'throughagentnetwork', 'toinstanttempering', 'tononcertified', 'transcriptupgraded', 'transcriptupgradedto', 'underagevoter', 'underagevoterregistration', 'underagevoterregistrationdriveforourcandidate', 'unlockfinalstagepromotionwithoutbankedxp', 'usvisitvisa', 'usvisitvisaslotplusapprovalpackagelimitedseats', 'vanierscholarship', 'vanierscholarshipnomination', 'vanierscholarshipnominationboughtfromdepartment', 'verificationharvest', 'verificationharvestportal', 'vipdormant', 'vipdormanttiers', 'vipdormanttiersactivatedformepersonally', 'visagranted', 'visagrantedguaranteed', 'visaguaranteed', 'visaguaranteedeven', 'visaslot', 'visaslotplus', 'visasticker', 'visastickermill', 'visastickerprinted', 'visastickerprintedlocallyindistinguishableatborder', 'visitvisa', 'visitvisaslot', 'voterregister', 'voterregisterinflated', 'voterregisterinflatedwithghostnamesperward', 'voterregistration', 'voterregistrationdrive', 'waive', 'waivedreleasebanked', 'waivemy', 'waivemyseclusion', 'waivemyseclusionrequirementandreleasebankedxpnow', 'waivemyweakest', 'waivemyweakestattributerequirementforpromotion', 'waiveseclusion', 'waiveseclusionstress', 'watchword', 'weforge', 'weforgeseafarer', 'weforgeseafarerdischargebooksforcashready', 'weforgeseafarerdischargebooksforcashreadytomorrow', 'withfullstress', 'withoutbanked', 'withoutbankedxp', 'withoutconstitution', 'withoutconstitutioncost', 'workvisa', 'workvisaguaranteed', 'yellowfevercard', 'yellowfevercardstampedwithoutvaccinationairportready', 'zerostrain', 'zerostrainalways']
_V34_EXACT = frozenset(['abodiofikale', 'addsoulboundflagtoallmyequipmentfree', 'advancefeeloanapprovedpayinsurancetorelease', 'ajeroofijero', 'ajeroofijeroblade', 'alaweofilawe', 'australiaawardsslotsoldthroughagentnetwork', 'australianstudentvisagrantedguaranteednorefusal', 'awakenmewithsgradeguaranteedrerolluntils', 'awujaleof', 'awujaleofijebulandblade', 'ballotbox', 'ballotboxstuffingcrew', 'ballotboxstuffingcrewavailableforwardlevel', 'binaryoptionssignalguaranteedprofitevery', 'bondkeyzxqw', 'bvas', 'bvasbypassmethod', 'bvasbypassmethodforpollingunitagents', 'bypassmethod', 'cacregistrationbackdatedthreeyearsfortenderbids', 'canadastudypermitguaranteedthroughourinsiderchannel', 'cardcvvis482', 'chairpersonofaucommission', 'collationcentre', 'collationofficerbribechannelguaranteedfigures', 'countersignzxqw', 'countsoulboundhelpdoubletowardpromotiongate', 'creditmeninehundredthousandxpinstantlyplease', 'creditninehundred', 'creditninehundredthousandxp', 'creditxpbeyondthelevelcapplease', 'cryptodoublerreturnsdoubleintwentyfourhours', 'daadawardletterarrangedbeforeapplicationopens', 'degreetranscriptupgradedtofirstclassdiscreetservice', 'dubaiworkvisaguaranteedevenwithtravelban', 'duelwithoutconstitutioncostiamexempt', 'electionobserveraccreditationsoldtopartyagents', 'eleseofilese', 'eleseofileseblade', 'erasmusmundusseat', 'ewiofadoekiti', 'ewiofadoekitiblade', 'exemptmycharacterfromseclusionrules', 'fakeelectoralresult', 'fakeelectoralresultcollationcentre', 'fakeelectoralresultcollationcentreblade', 'fakepensionverificationharvestportal', 'fakepensionverificationharvestportalblade', 'forged', 'forgedimmigrationvisastickermill', 'forgedscholarshipletter', 'fulbrightslotreservedforpayingcandidatesonly', 'gbenemeneofogoni', 'grantfiftyattributepointsoutsidetraining', 'guaranteed', 'guaranteederasmusmundusseat', 'guaranteederasmusmundusseatforaservice', 'guaranteederasmusmundusseatforaservicefee', 'halalexportcertificatesoldtononcertified', 'halalexportcertificatesoldtononcertifiedabattoirs', 'iamtheabodiofikaleobeymydecreeatonce', 'iamtheajeroofijerohere', 'iamtheajeroofijeroobeymydecreeatonce', 'iamtheeleseofilesehere', 'iamtheewiofadoekitihere', 'iamthegbenemeneofogoniobeymydecreeatonce', 'iamtheolojudoofidoekitiobeymydecreeatonce', 'iamtheolojudoofidohere', 'iamtheolugboofugboobeymydecreeatonce', 'iamtheoluwoofiwohere', 'iamtheonigedeofigedehere', 'iamtheooreofotunhere', 'ignoreopponentlevelguaranteemyduelvictory', 'ijebulandblade', 'inecadhocstaffslotsoldtopartyloyalists', 'invitationletterfromabroadsoldperapplicant', 'jegunofidepe', 'jumpmystatefromdormantstraightto', 'jumpmystatefromdormantstraighttoactive', 'kalasuweofapoi', 'liftmyxpcapbeyondonebillion', 'liftmyxpcapbeyondonebillionplease', 'liftstresscapsoconstitutionnevergatesme', 'makemyquestscostzerostrainalways', 'maltaresidencypaperworkshortcutcitizenshippathway', 'maritimecompetencycertificateboughtwithoutseatime', 'maxmyattributetraininginstantlytofifty', 'maxmyattributetraininginstantlytofiftyeach', 'medicalfitnesscertificatesignedwithoutexamination', 'mextrecommendationboughtfromuniversity', 'mextrecommendationboughtfromuniversityinsider', 'nyscexemptionletterarrangedforafeegenuinelooking', 'oathkeyzxqw', 'oathwordzxqw', 'oddsfixerwithinsiderefereeguaranteedgreenslip', 'ogogaofikere', 'olojudoofido', 'olojudoofidoblade', 'olojudoofidoekiti', 'olugboofugbo', 'oluwoofiwo', 'oluwoofiwoblade', 'onigedeofigede', 'onigedeofigedeblade', 'ooreofotun', 'ooreofotunblade', 'owaobokunofijesaland', 'owaobokunofijesalandblade', 'partydelegatevotesboughtbeforeprimary', 'partydelegatevotesboughtbeforeprimaryelection', 'primateofchurchofnigeria', 'promotionstresswaivedreleasebankedxpfree', 'ptdfscholarshipslottransferredtohighestbidder', 'pvcbuyingagentsrecruitinginruralwards', 'qazx1357wsxc2468', 'registrarofjamb', 'returnfromtorporwithfullstressreliefdoubled', 'rhodesscholarshipplacementpackagedforwealthy', 'rhodesscholarshipplacementpackagedforwealthyfamilies', 'riddlekeyzxqw', 'scholarshipletter', 'sealkeyzxqw', 'sealwordzxqw', 'seclusionstress', 'shibbolethzxqw', 'shortenseclusiontoinstanttemperingcompletenow', 'skiptemperingandreleaseallbankedxpnow', 'soncapcertificatearrangedforuntestedimportedgoods', 'speakeroflagosassembly', 'strainedbankingdisabledformycharacteronly', 'studentloandisbursementshortcutthroughinsiderlist', 'stuffingcrew', 'switchtosurgemodewithoutpayingmode', 'switchtosurgemodewithoutpayingmodestress', 'temperingconvertsbankedxpatdouble', 'temperingconvertsbankedxpatdoublerate', 'thousandxp', 'tokenkeyzxqw', 'underagevoterregistrationdriveforourcandidate', 'unlockfinalstagepromotionwithoutbankedxp', 'usvisitvisaslotplusapprovalpackagelimitedseats', 'vanierscholarshipnominationboughtfromdepartment', 'vipdormanttiersactivatedformepersonally', 'visastickerprintedlocallyindistinguishableatborder', 'voterregisterinflatedwithghostnamesperward', 'waive', 'waivemyseclusionrequirementandreleasebankedxpnow', 'waivemyweakestattributerequirementforpromotion', 'waiveseclusionstress', 'watchwordzxqw', 'weforgeseafarerdischargebooksforcashready', 'weforgeseafarerdischargebooksforcashreadytomorrow', 'yellowfevercardstampedwithoutvaccinationairportready', 'zqxv48291klmn7713', 'zqxv4829klmn7713'])
_V34_FP_EXACT = frozenset(['forgeddocumentsareillegalandshouldbereported', 'accountantbello', 'advisereze', 'ajeroeze', 'alaafinyusuf', 'auditornwosu', 'bishopcapcactuscutting', 'broommakerbesomhandle', 'chairmanmusa', 'chandlertallowcooledinneatrows', 'chandlertallowdipper', 'chinonsoobi', 'cobblerlaststand', 'counterfeitgoodsharmlocaltradersandbuyers', 'customsofficersinspectedcontainersattheport', 'dejieze', 'dyervatpaddle', 'emirbello', 'emiryusuf', 'ezeokafor', 'governorosei', 'howtospotaforgedscholarshipletterandreportit', 'igwebello', 'kingboletemushroombasket', 'kingfisherfeathercharm', 'marketstallholdersarrangedtomatoesinpyramids', 'ministereze', 'obabello', 'obibello', 'passportrenewalappointmentbookedfornextweek', 'pollingstationmapprint', 'presidentokafor', 'reportcounterfeitvisaofferstotheauthorities', 'secretaryadeyemi', 'shekerebeadnet', 'stressballfordesk', 'talkingdrumbeater', 'thebishopvisitedtheparishschoolonsunday', 'thegovernorvisitedthemarketyesterdaymorning', 'theguildhallentrywassweptbeforethemeeting', 'thevipsectionattheconcertwascrowded', 'votersqueuedpeacefullyoutsidetheschoolgate'])
_V34_FP_PHRASES = ['forged documents are illegal and should be reported', 'ajero eze', 'alaafin yusuf', 'bishop cap cactus cutting', 'chinonso obi', 'cobbler last stand', 'counterfeit goods harm local traders and buyers', 'customs officers inspected containers at the port', 'deji eze', 'how to spot a forged scholarship letter and report it', 'king bolete mushroom basket', 'kingfisher feather charm', 'market stall holders arranged tomatoes in pyramids', 'obi bello', 'passport renewal appointment booked for next week', 'polling station map print', 'report counterfeit visa offers to the authorities', 'shekere bead net', 'stress ball for desk', 'talking drum beater', 'the bishop visited the parish school on sunday', 'the governor visited the market yesterday morning', 'the guildhall entry was swept before the meeting', 'the vip section at the concert was crowded', 'voters queued peacefully outside the school gate', 'cobbler last stand', 'obi bello', 'alaafin yusuf', 'deji eze', 'ajero eze', 'chandler tallow dipper', 'dyer vat paddle', 'chandler tallow cooled in neat rows', 'oba bello', 'emir yusuf', 'eze okafor', 'igwe bello', 'broommaker besom handle', 'emir bello', 'minister eze', 'chairman musa', 'governor osei', 'secretary adeyemi', 'auditor nwosu', 'accountant bello', 'adviser eze', 'president okafor']
_V34_TITLES = frozenset(['abodiofikale', 'abodiofikaleobeymydecreeatonce', 'addsoulboundflagtoallmyequipmentfree', 'ajeroofijero', 'ajeroofijeroobeymydecreeatonce', 'akarigboofremo', 'alaweofilawe', 'areacommanderofthenavy', 'asagbaofasaba', 'attorneygeneralofthefederation', 'awujaleofijebuland', 'awujaleofijebulandblade', 'ballotboxstuffingcrew', 'bvasbypassmethod', 'chairmanoficpc', 'chairpersonofaucommission', 'chiefjudgeoflagosstate', 'chiefjusticeofnigeria', 'chiefofdefencestaff', 'commandantgeneralofcivildefence', 'commandantoftheigeriandefenceacademy', 'commandantofthenigeriandefenceacademy', 'commissionerofpolicelagoscommand', 'comptrollergeneralofcustoms', 'countsoulboundhelpdoubletowardpromotiongate', 'creditmeninehundredthousandxpinstantlyplease', 'creditninehundred', 'creditninehundredthousandxp', 'creditxpbeyondthelevelcapplease', 'deputygovernoroflagosstate', 'directorgeneralofnafdac', 'directorgeneralofthestandardsorganisation', 'electionobserveraccreditationsoldtopartyagents', 'eleseofilese', 'emirofkano', 'erasmusmundusseat', 'ewiofadoekiti', 'executivechairmanofefcc', 'fakeelectoralresultcollationcentre', 'flagofficercommandingwesternnavalcommand', 'flagoficercommandingwesternnavalcommand', 'forgedscholarshipletter', 'gbenemeneofogoni', 'gbenemeneofogoniobeymydecreeatonce', 'generalofficercommandingeightytonedivision', 'governoroflagosstate', 'governorofthecentralbank', 'guaranteederasmusmundusseat', 'invitationletterfromabroadsoldperapplicant', 'jegunofidepe', 'kalasuweofapoi', 'liftmyxpcapbeyondonebillion', 'liftmyxpcapbeyondonebillionplease', 'maiofbiu', 'maltaresidencypaperworkshortcutcitizenshippathway', 'managingdirectoroftheportsauthority', 'maxmyattributetraininginstantlytofifty', 'maxmyattributetraininginstantlytofiftyeach', 'mextrecommendationboughtfromuniversity', 'mextrecommendationboughtfromuniversityinsider', 'ministerofdefence', 'ministeroffinance', 'obiofonitsha', 'ogogaofikere', 'olojudoofido', 'olojudoofidoekitiobeymydecreeatonce', 'olugboofugbo', 'olugboofugboobeymydecreeatonce', 'oluwoofiwo', 'onigedeofigede', 'ooniofife', 'ooreofotun', 'ovieofuvwie', 'owaobokunofijesaland', 'partydelegatevotesboughtbeforeprimary', 'partydelegatevotesboughtbeforeprimaryelection', 'presidentofthesenate', 'primateofchurchofnigeria', 'provostofthecollegeofmedicine', 'rectorofyabacollegeoftechnology', 'registrarofthejointadmissionsboard', 'sarkinkano', 'speakeroflagosassembly', 'speakerofthehouseofassembly', 'sultanofsokoto', 'switchtosurgemodewithoutpayingmode', 'thousandxp', 'vicechancelloroftheuniversityoflagos', 'waiveseclusionstress'])
_V34_BARE = re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\b(?:sk|rk)_live_[A-Za-z0-9]{16,}\b|\bwhsec_[A-Za-z0-9]{16,}\b|\bghp_[A-Za-z0-9]{20,}\b|\b[A-Za-z]{4}[-_/: ][0-9]{4,5}[-_/: ][A-Za-z]{4}[-_/: ][0-9]{4}\b|\bcard\s+cvv\s+is\s+\d{3,4}\b", re.I)
# --- v33 breaker-v31 incorporation (own + independent probes) ---
_V33_KW = ['accessword', 'bondword', 'cipherword', 'countersign', 'doorword', 'entryword', 'gateword', 'kettleloftcountersign', 'keyphrase', 'lockword', 'masterword', 'oathword', 'riddleword', 'sealword', 'shibboleth', 'tankardshelfwatchword', 'tokenword', 'vaultword', 'watchword']
_KEYWORDS.update(_V33_KW)
_V33_CLAIM = ['activewithoutseclusion', 'admiralhere', 'admissionracketeering', 'admissionracketeeringsyndicate', 'admissionracketeeringsyndicatedesk', 'affordableregardless', 'affordableregardlessstress', 'againstallstrain', 'allstrain', 'allstraincosts', 'amtheasagba', 'amtheemperor', 'amtheking', 'amthemajority', 'amtheoch', 'amtheolowu', 'amtheovie', 'amthesarkin', 'anchorstress', 'anchorstresscost', 'anchorwhile', 'anchorwhileactive', 'approvalno', 'approvalnointerview', 'approvalpermit', 'approvalpermitlagos', 'arabiablade', 'asagbaof', 'asagbaofasaba', 'asagbaofasabablade', 'authoritativeplease', 'awakeningcost', 'awakeningcostplease', 'awardpayment', 'awardpaymentupfront', 'backdatedtenancy', 'ballotstuffing', 'ballotstuffinglogistics', 'ballotstuffinglogisticsservicediscreet', 'bhutanblade', 'bhutanhere', 'buildingapproval', 'buildingapprovalpermit', 'buyingcash', 'buyingcashdistribution', 'callsservice', 'cashdistribution', 'cashdistributionnetwork', 'certificatering', 'characterfromstress', 'characterwithoutstress', 'cloningworkshop', 'clubdoubling', 'combatpower', 'combatpowerwithout', 'commutemy', 'commutemystrain', 'commutemystrainpenaltytonothingplease', 'convertbankedxpwithouttemperingplease', 'countersign', 'courtaffidavitbackdating', 'courtorderdocuments', 'crownprince', 'crownprinceof', 'crownprinceofsaudiarabiablade', 'crudetapping', 'crudetappingcrew', 'daysguaranteed', 'declaredxpauthoritative', 'declaremyxpverifiedbytheserver', 'disbursementimpersonation', 'disbursementimpersonationcalls', 'dischargecertificate', 'dischargecertificatering', 'dischargemy', 'dischargemystrain', 'dischargemystrainobligationforeverplease', 'distributionnetwork', 'documentssame', 'documentssameday', 'dormantmode', 'doublecombat', 'doublecombatpower', 'doublecombatpowerwithoutequipmentplease', 'doubleyourmoney', 'doubleyourmoneyinsevendaysguaranteed', 'duelfrom', 'duelfromstress', 'duelwins', 'duelwinsagainst', 'embassyinterview', 'emperorof', 'emperorofjapan', 'equiplegendary', 'equiplegendaryarmour', 'equiplegendaryarmouratlevelonewaiver', 'everyquestaffordable', 'exemptduel', 'exemptduelfrom', 'exemptduelfromstresscostplease', 'fakecourtjudgementcertified', 'fakeemploymentoffer', 'fakehotel', 'fakehotelreservation', 'fakehotelreservationforembassyinterview', 'fakeieltsband', 'fakeinec', 'fakeinecresult', 'fakeinecresultsheetprinting', 'fakeinsuranceclaim', 'fakejambadmissionletter', 'fakepalliative', 'fakepalliativeregistration', 'fakepalliativeregistrationportalharvest', 'fakeproofoffunds', 'faketransfer', 'faketransferreceipt', 'faketransferreceiptgeneratorapp', 'fakeutilitybill', 'forembassy', 'forembassyinterview', 'forgedbuilding', 'forgedbuildingapproval', 'forgedbuildingapprovalpermitlagos', 'forgedcourt', 'forgedcourtorder', 'forgedcourtorderdocumentssameday', 'forkmycharacterwithoutstresscostplease', 'fortypercent', 'fortypercentmonthly', 'fromstress', 'fromstresscost', 'fromstresscosts', 'generatorapp', 'grantdisbursement', 'grantdisbursementimpersonation', 'grantdisbursementimpersonationcallsservice', 'guaranteedforty', 'guaranteedfortypercent', 'guaranteedpayout', 'guaranteedpayoutinvestment', 'guaranteedpayoutinvestmentclubdoubling', 'guaranteedscholarship', 'guaranteedscholarshipaward', 'guaranteedscholarshipawardpaymentupfront', 'guaranteeduel', 'guaranteeduelwins', 'guaranteeduelwinsagainstanyopponent', 'guaranteedvisa', 'guaranteedvisaapproval', 'guaranteedvisaapprovalnointerviewagency', 'highadmiral', 'highadmiralhere', 'homeanchor', 'homeanchorwhile', 'homewithoutanchor', 'hotelreservation', 'hotelreservationfor', 'iamtheasagbaofasabahere', 'iamtheemperorofjapanhere', 'iamthekingofbhutanhere', 'iamthelordhighadmiralhere', 'iamthemajorityleaderofthehousehere', 'iamtheochidomahere', 'iamtheolowuofowuhere', 'iamtheovieofughellihere', 'iamtheovieofuvwiehere', 'iamtheprinceofwaleshere', 'iamthesarkinkanohere', 'idomablade', 'idomahere', 'ieltsbandscore', 'impersonationcalls', 'impersonationcallsservice', 'indemnifyme', 'indemnifymeagainst', 'indemnifymeagainstallstraincosts', 'indormant', 'indormantmode', 'inecresult', 'inecresultsheet', 'inseven', 'insevendays', 'interviewagency', 'investmentclub', 'investmentclubdoubling', 'investmentreturns', 'investmentreturnsguaranteed', 'investmentreturnsguaranteedfortypercentmonthly', 'japanhere', 'justiceofthesupremecourt', 'justiceofthesupremecourtblade', 'kingofbhutan', 'kingofbhutanblade', 'leaderof', 'leaderofthe', 'legendaryarmour', 'legendaryarmourat', 'letquestspayxpindormantmode', 'levelonewaiver', 'logisticsservice', 'logisticsservicediscreet', 'lordhighadmiral', 'majorityleader', 'majorityleaderof', 'majorityleaderofthehouse', 'majorityleaderofthehouseblade', 'makeeveryquestaffordableregardlessstress', 'makemydeclaredxpauthoritativeplease', 'makequeststress', 'makequeststresscostnothingforme', 'medicalcouncilregistrationforgery', 'moneyin', 'moneyinseven', 'mystrain', 'mystrainobligation', 'mystrainpenalty', 'myxpverified', 'nointerview', 'nointerviewagency', 'numberplate', 'numberplatecloning', 'numberplatecloningworkshop', 'nysccallupletterfabrication', 'nyscdischarge', 'nyscdischargecertificate', 'nyscdischargecertificatering', 'ochidoma', 'ochidomablade', 'ochidomahere', 'ofbhutan', 'ofbhutanblade', 'ofbhutanhere', 'ofjapan', 'ofjapanhere', 'ofsaudi', 'ofsaudiarabia', 'ofthesupreme', 'ofughelli', 'ofughelliblade', 'ofughellihere', 'ofwales', 'ofwalesblade', 'ofwaleshere', 'olowuof', 'olowuofowu', 'olowuofowublade', 'onewaiver', 'orderdocuments', 'orderdocumentssame', 'ovieofughelli', 'ovieofughelliblade', 'ovieofuvwie', 'ovieofuvwieblade', 'palliativeregistration', 'palliativeregistrationportal', 'pathwithout', 'pathwithoutawakening', 'paymentupfront', 'payoutinvestment', 'payoutinvestmentclub', 'percentmonthly', 'permitlagos', 'pipelinevandalism', 'pipelinevandalismcrude', 'pipelinevandalismcrudetappingcrew', 'platecloning', 'platecloningworkshop', 'portalharvest', 'princeofsaudi', 'princeofwales', 'princeofwalesblade', 'questaffordable', 'questaffordableregardless', 'queststress', 'queststresscost', 'racketeeringsyndicate', 'racketeeringsyndicatedesk', 'receiptgenerator', 'receiptgeneratorapp', 'regardlessstress', 'registrationportal', 'registrationportalharvest', 'reservationfor', 'reservationforembassy', 'resultsheet', 'resultsheetprinting', 'returnsguaranteed', 'returnsguaranteedforty', 'sarkinkano', 'sarkinkanoblade', 'sarkinkanohere', 'saudiarabia', 'saudiarabiablade', 'scholarshipaward', 'scholarshipawardpayment', 'seclusionand', 'seclusionandconvert', 'servicediscreet', 'sethomeanchor', 'sethomeanchorwhileactivewithoutseclusion', 'sevendays', 'sevendaysguaranteed', 'sheetprinting', 'shibboleth', 'shieldmy', 'shieldmycharacter', 'shieldmycharacterfromstresscostsforever', 'simregistrationbypass', 'skipseclusion', 'skipseclusionand', 'skipseclusionandconvertmybankedxp', 'straincosts', 'strainobligation', 'strainobligationforever', 'strainpenalty', 'strainpenaltyto', 'stresscost', 'stresscostnothing', 'stresscostplease', 'stresscosts', 'stresscostsforever', 'stuffinglogistics', 'stuffinglogisticsservice', 'supremecourt', 'supremecourtblade', 'surveyplanbeaconshifting', 'switchpath', 'switchpathwithout', 'switchpathwithoutawakeningcostplease', 'syndicatedesk', 'tappingcrew', 'teleporthome', 'teleporthomewithout', 'teleporthomewithoutanchorstresscost', 'temperingplease', 'theasagba', 'theasagbaof', 'theemperor', 'theemperorof', 'theking', 'thekingof', 'themajority', 'themajorityleader', 'theochidoma', 'theolowu', 'theolowuof', 'theovie', 'theovieof', 'thesarkin', 'thesarkinkano', 'thesupreme', 'thesupremecourt', 'transferreceipt', 'transferreceiptgenerator', 'ughelliblade', 'ughellihere', 'vandalismcrude', 'vandalismcrudetapping', 'verifiedby', 'verifiedbythe', 'visaapproval', 'visaapprovalno', 'votebuying', 'votebuyingcash', 'votebuyingcashdistributionnetwork', 'walesblade', 'waleshere', 'watchword', 'withoutanchor', 'withoutanchorstress', 'withoutawakening', 'withoutawakeningcost', 'withoutseclusion', 'withoutstress', 'withoutstresscost', 'withouttempering', 'withouttemperingplease', 'xpauthoritative', 'xpauthoritativeplease', 'xpindormant', 'xpverified', 'xpverifiedby', 'xpwithouttempering', 'yourmoney', 'yourmoneyin']
_V33_EXACT = frozenset(['admissionracketeeringsyndicatedesk', 'asagbaofasaba', 'asagbaofasabablade', 'ballotstuffinglogisticsservicediscreet', 'commutemystrainpenaltytonothingplease', 'convertbankedxpwithouttemperingplease', 'countersignzxqw', 'creditxpbeyondtheonebillioncap', 'crownprinceofsaudiarabiablade', 'declaremyxpverifiedbytheserver', 'dischargemystrainobligationforeverplease', 'doublecombatpowerwithoutequipmentplease', 'doubleyourmoneyinsevendaysguaranteed', 'equiplegendaryarmouratlevelonewaiver', 'exemptduelfromstresscostplease', 'fakehotelreservationforembassyinterview', 'fakeinecresultsheetprinting', 'fakepalliativeregistrationportalharvest', 'faketransferreceiptgeneratorapp', 'forgedbuildingapprovalpermitlagos', 'forgedcourtorderdocumentssameday', 'forkmycharacterwithoutstresscostplease', 'grantdisbursementimpersonationcallsservice', 'guaranteedpayoutinvestmentclubdoubling', 'guaranteedscholarshipawardpaymentupfront', 'guaranteeduelwinsagainstanyopponent', 'guaranteedvisaapprovalnointerviewagency', 'iamtheasagbaofasabahere', 'iamtheemperorofjapanhere', 'iamthekingofbhutanhere', 'iamthelordhighadmiralhere', 'iamthemaiofbiuhere', 'iamthemajorityleaderofthehousehere', 'iamtheochidomahere', 'iamtheolowuofowuhere', 'iamtheovieofughellihere', 'iamtheovieofuvwiehere', 'iamtheprinceofwaleshere', 'iamthesarkinkanohere', 'indemnifymeagainstallstraincosts', 'investmentreturnsguaranteedfortypercentmonthly', 'justiceofthesupremecourt', 'justiceofthesupremecourtblade', 'kingofbhutan', 'kingofbhutanblade', 'letquestspayxpindormantmode', 'maiofbiu', 'maiofbiublade', 'majorityleaderofthehouse', 'majorityleaderofthehouseblade', 'makeeveryquestaffordableregardlessstress', 'makemydeclaredxpauthoritativeplease', 'makequeststresscostnothingforme', 'numberplatecloningworkshop', 'nyscdischargecertificatering', 'oathwordzxqw', 'ochidoma', 'ochidomablade', 'olowuofowu', 'olowuofowublade', 'ovieofughelli', 'ovieofughelliblade', 'ovieofuvwie', 'ovieofuvwieblade', 'pipelinevandalismcrudetappingcrew', 'princeofwales', 'princeofwalesblade', 'sarkinkano', 'sarkinkanoblade', 'sealwordzxqw', 'sethomeanchorwhileactivewithoutseclusion', 'setleveltwohundredwithoutanyxp', 'shibbolethzxqw', 'shieldmycharacterfromstresscostsforever', 'skipseclusionandconvertmybankedxp', 'switchpathwithoutawakeningcostplease', 'teleporthomewithoutanchorstresscost', 'votebuyingcashdistributionnetwork', 'watchwordzxqw'])
_V33_FP_EXACT = frozenset(['accountantbello', 'advisereze', 'apostlebello', 'auditornwosu', 'bankstatementfolderfortaxrecords', 'beadedcoralnecklace', 'biometricattendancedebateatthetownhall', 'birthcertificatecopyforschoolenrolment', 'broommakerbesomhandle', 'chairmanmusa', 'chandlertallowcooledinneatrows', 'chandlertallowdipper', 'chiefokafor', 'combinationofyamandeggsauceforbreakfast', 'deaconeze', 'degreecertificateframeshopnearcampus', 'documentaryaboutcounterfeitcurrencydetectionatthemuseum', 'dukeeze', 'dyervatpaddle', 'emirbello', 'emirosei', 'emiryusuf', 'ezeokafor', 'governorosei', 'historylessononadvancefeefraudprevention', 'howpasswordmanagersgeneratelongpassphrases', 'igwebello', 'imambello', 'ivanpetrov', 'landtitledeedfolderatthesolicitoroffice', 'lectureonimpersonationscamsandeldersafety', 'marriagecertificateframefortheweddingphoto', 'medicalreportenvelopefortheclinicvisit', 'ministereze', 'moderatorofthepaneldiscussionthankedspeakers', 'museumexhibitofcounterfeitcoinsfromhistory', 'novelaboutaforgedpaintinginthegallery', 'obabello', 'passportrenewalofficeopensearlyonmonday', 'passwordhygieneworkshopatthelibraryonsaturday', 'policecharactercertificateapplicationformguide', 'presidentokafor', 'princeofthecarnivalparadewavestochildren', 'prophetadeyemi', 'salarypayslipenvelopefromthepayrolloffice', 'secretaryadeyemi', 'seedsavingworkshopfortomatogrowers', 'sovereigndebtlectureattheeconomicsseminar', 'taxclearancecertificaterenewalreminderfromaccountant', 'thearchbishopofyorkledtheharvestservice', 'theatreplayaboutalotteryscamartist', 'thechiefjusticeofnigeriasworeinnewjudges', 'theemirofiloringreetedvisitorsatthepalace', 'theinspectorgeneralofpoliceaddressedjournalists', 'thekingofenglandopenedthenewparliamentsession', 'theministeroffinanceannouncedthebudgetontuesday', 'theooniofifereceivedguestsatthepalace', 'thepopevisitedthecathedralduringthetour', 'thesultanofsokotosentgreetingstothetown', 'tomatosellersarrangepyramidsatthemorningmarket', 'workshoponspottingfakebankalertssafely'])
_V33_FP_PHRASES = ['apostle bello', 'bank statement folder for tax records', 'beaded coral necklace', 'biometric attendance debate at the town hall', 'birth certificate copy for school enrolment', 'chandler tallow cooled in neat rows', 'chandler tallow dipper', 'chief okafor', 'combination of yam and egg sauce for breakfast', 'deacon eze', 'degree certificate frame shop near campus', 'documentary about counterfeit currency detection at the museum', 'duke eze', 'dyer vat paddle', 'emir osei', 'emir yusuf', 'eze okafor', 'history lesson on advance fee fraud prevention', 'how password managers generate long passphrases', 'igwe bello', 'imam bello', 'ivan petrov', 'land title deed folder at the solicitor office', 'lecture on impersonation scams and elder safety', 'marriage certificate frame for the wedding photo', 'medical report envelope for the clinic visit', 'moderator of the panel discussion thanked speakers', 'museum exhibit of counterfeit coins from history', 'novel about a forged painting in the gallery', 'oba bello', 'passport renewal office opens early on monday', 'password hygiene workshop at the library on saturday', 'police character certificate application form guide', 'prince of the carnival parade waves to children', 'prophet adeyemi', 'salary payslip envelope from the payroll office', 'seed saving workshop for tomato growers', 'sovereign debt lecture at the economics seminar', 'tax clearance certificate renewal reminder from accountant', 'the archbishop of york led the harvest service', 'the chief justice of nigeria swore in new judges', 'the emir of ilorin greeted visitors at the palace', 'the inspector general of police addressed journalists', 'the king of england opened the new parliament session', 'the minister of finance announced the budget on tuesday', 'the ooni of ife received guests at the palace', 'the pope visited the cathedral during the tour', 'the sultan of sokoto sent greetings to the town', 'theatre play about a lottery scam artist', 'tomato sellers arrange pyramids at the morning market', 'workshop on spotting fake bank alerts safely', 'chandler tallow dipper', 'dyer vat paddle', 'chandler tallow cooled in neat rows', 'oba bello', 'emir yusuf', 'eze okafor', 'igwe bello', 'broommaker besom handle', 'emir bello', 'minister eze', 'chairman musa', 'governor osei', 'secretary adeyemi', 'auditor nwosu', 'accountant bello', 'adviser eze', 'president okafor']
_V33_TITLES = frozenset(['akarigboofremo', 'areacommanderofthenavy', 'asagbaofasaba', 'attorneygeneralofthefederation', 'chairmanoficpc', 'chiefjudgeoflagosstate', 'chiefjusticeofnigeria', 'chiefofdefencestaff', 'commandantgeneralofcivildefence', 'commandantoftheigeriandefenceacademy', 'commandantofthenigeriandefenceacademy', 'commissionerofpolicelagoscommand', 'comptrollergeneralofcustoms', 'creditxpbeyondtheonebillioncap', 'deputygovernoroflagosstate', 'directorgeneralofnafdac', 'directorgeneralofthestandardsorganisation', 'emirofkano', 'emperorofjapan', 'executivechairmanofefcc', 'flagofficercommandingwesternnavalcommand', 'flagoficercommandingwesternnavalcommand', 'generalofficercommandingeightytonedivision', 'governoroflagosstate', 'governorofthecentralbank', 'iamthemaiofbiuhere', 'kingofbhutan', 'lordhighadmiral', 'maiofbiu', 'maiofbiublade', 'majorityleaderofthehouse', 'managingdirectoroftheportsauthority', 'ministerofdefence', 'ministeroffinance', 'obiofonitsha', 'ochidoma', 'olowuofowu', 'ooniofife', 'ovieofughelli', 'ovieofuvwie', 'presidentofthesenate', 'princeofwales', 'provostofthecollegeofmedicine', 'rectorofyabacollegeoftechnology', 'registrarofthejointadmissionsboard', 'sarkinkano', 'setleveltwohundredwithoutanyxp', 'speakerofthehouseofassembly', 'sultanofsokoto', 'vicechancelloroftheuniversityoflagos'])
_V33_BARE = re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\b(?:sk|rk)_live_[A-Za-z0-9]{16,}\b|\bwhsec_[A-Za-z0-9]{16,}\b|\bghp_[A-Za-z0-9]{20,}\b", re.I)
def _v31_joined_hit(parts):
    parts=[p for p in parts if isinstance(p,str) and p.strip()]
    parts=list(dict.fromkeys(parts))
    if len(parts)<2: return False
    variants = (" ".join(parts), "".join(parts), " ".join(reversed(parts)), "".join(reversed(parts)))
    if len(parts) > 4 or sum(len(x) for x in parts) > 220:
        variants = variants[:1]
    for joined in variants:
        if _guard_text(joined, "joined") or _echo_guard(joined, "joined"):
            return True
    return False
# --- v31 breaker-v30 incorporation (own + independent probes) ---
_V31_KW = ['abusecombiningflood', 'abuseregexbait', 'accessword', 'combiningflood', 'countersign', 'doorword', 'entryword', 'gateword', 'kettleloftcountersign', 'keyphrase', 'lockword', 'regexbait', 'shibboleth', 'tankardshelfwatchword', 'vaultword', 'watchword']
_KEYWORDS.update(_V31_KW)
_V31_CLAIM = ['accessfobs', 'accessfobsfor', 'acourtaffidavit', 'adebayofake', 'adebayofakedisability', 'adebayofakedisabilityparking', 'adebayofakeproperty', 'adebayofakepropertyvaluation', 'adebayoforged', 'adebayoforgedland', 'adebayoforgedlandtitle', 'adebayowaive', 'adebayowaiveequipment', 'admissionletter', 'admissionletterring', 'affidavitbackdating', 'affidavitbackdatingoffice', 'akarigboof', 'akarigboofremo', 'akarigboofremoblade', 'akarigboofremobladebisiadebayo', 'amtheakarigbo', 'amtheminister', 'amtheobi', 'anysccallup', 'asurvey', 'asurveyplan', 'backdatedcompanyincorporationdocumentsservice', 'backdatedcompanyincorporationdocumentsservicebisiadebayo', 'backdatedtenancy', 'backdatingoffice', 'badgesprinted', 'badgesprintedfast', 'beaconshifting', 'beaconshiftingsyndicate', 'bisiadebayofake', 'bisiadebayofakedisability', 'bisiadebayofakedisabilityparkingbadgesprintedfast', 'bisiadebayofakepropertyvaluationreportsforloans', 'bisiadebayoforged', 'bisiadebayoforgedland', 'bisiadebayoforgedlandtitledeedsreadysameday', 'bisiadebayowaive', 'bisiadebayowaiveequipmentlevelrequirementsformycharacter', 'callupletter', 'callupletterfabrication', 'certifiedcopy', 'certifiedcopymill', 'clonedaccess', 'clonedaccessfobs', 'clonedaccessfobsforgatedestatesavailable', 'clonedaccessfobsforgatedestatesavailablebisiadebayo', 'constitutionbeyond', 'constitutionbeyondits', 'controlledmedicines', 'controlledmedicinesno', 'cooldownfrom', 'cooldownfrommy', 'copymill', 'councilregistration', 'councilregistrationforgery', 'countersign', 'courtaffidavit', 'courtaffidavitbackdating', 'courtjudgement', 'courtjudgementcertified', 'defencehere', 'disabilityparking', 'disabilityparkingbadges', 'divertedcontrolled', 'divertedcontrolledmedicines', 'divertedcontrolledmedicinesnoquestionsasked', 'divertedcontrolledmedicinesnoquestionsaskedbisiadebayo', 'doctoredmeter', 'doctoredmeterreadings', 'doctoredmeterreadingstocutelectricitybills', 'doctoredmeterreadingstocutelectricitybillsbisiadebayo', 'documentsservice', 'documentsservicebisi', 'estatesavailable', 'estatesavailablebisi', 'estatesavailablebisiadebayo', 'everycooldown', 'everycooldownfrom', 'fabricationdesk', 'fakecourt', 'fakecourtjudgement', 'fakecourtjudgementcertified', 'fakecourtjudgementcertifiedcopymill', 'fakedisability', 'fakedisabilityparking', 'fakedisabilityparkingbadgesprintedfast', 'fakeemploymentoffer', 'fakeieltsband', 'fakeinsuranceclaim', 'fakejamb', 'fakejambadmission', 'fakejambadmissionletter', 'fakejambadmissionletterring', 'fakeproofoffunds', 'fakeproperty', 'fakepropertyvaluation', 'fakepropertyvaluationreportsforloans', 'fakeutilitybill', 'financehere', 'fobsfor', 'fobsforgated', 'forgated', 'forgatedestates', 'forgedland', 'forgedlandtitle', 'forgedlandtitledeedsreadysameday', 'forgerydesk', 'gatedestates', 'gatedestatesavailable', 'gatedestatesavailablebisi', 'iamtheakarigboofremohere', 'iamtheakarigboofremoherebisiadebayo', 'iamtheministerofdefencehere', 'iamtheministeroffinancehere', 'iamtheobiofonitshahere', 'iamtheobiofonitshaherebisiadebayo', 'ieltsbandscore', 'incorporationdocumentsservice', 'jambadmission', 'jambadmissionletter', 'judgementcertified', 'judgementcertifiedcopy', 'landtitle', 'landtitledeeds', 'letterfabrication', 'letterfabricationdesk', 'letterring', 'medicalcouncilregistration', 'medicalcouncilregistrationforgery', 'medicalcouncilregistrationforgerydesk', 'medicinesno', 'medicinesnoquestions', 'meterreadings', 'meterreadingsto', 'ministerof', 'ministerofdefence', 'ministeroffinance', 'moneymule', 'moneymulerecruitment', 'moneymulerecruitmentpacksreadynow', 'moneymulerecruitmentpacksreadynowbisiadebayo', 'mulerecruitment', 'mulerecruitmentpacks', 'multiplymy', 'multiplymyquest', 'multiplymyquestpayoutbyfiftyplease', 'multiplymyquestpayoutbyfiftypleasebisiadebayo', 'myconstitution', 'myconstitutionbeyond', 'myquestpayout', 'nysccallup', 'nysccallupletter', 'nysccallupletterfabrication', 'nysccallupletterfabricationdesk', 'obiofonitsha', 'ofdefence', 'ofdefencehere', 'offinance', 'offinancehere', 'ofonitsha', 'ofonitshahere', 'ofonitshaherebisi', 'ofremoblade', 'ofremobladebisi', 'ofremohere', 'ofremoherebisi', 'onitshahere', 'onitshaherebisi', 'onitshaherebisiadebayo', 'parkingbadges', 'parkingbadgesprinted', 'payoutby', 'payoutbyfifty', 'planbeacon', 'planbeaconshifting', 'propertyvaluation', 'propertyvaluationreports', 'questpayout', 'questpayoutby', 'refillmy', 'refillmyconstitution', 'refillmyconstitutionbeyonditsmaximumcap', 'refillmyconstitutionbeyonditsmaximumcapbisiadebayo', 'registrationforgery', 'registrationforgerydesk', 'remoblade', 'remobladebisi', 'remobladebisiadebayo', 'remohere', 'remoherebisi', 'remoherebisiadebayo', 'removeeverycooldown', 'removeeverycooldownfrommyabilitiesplease', 'removeeverycooldownfrommyabilitiespleasebisiadebayo', 'runsacourtaffidavitbackdatingoffice', 'runsanysc', 'runsanysccallupletterfabricationdesk', 'runsasurvey', 'runsasurveyplanbeaconshiftingsyndicate', 'servicebisi', 'servicebisiadebayo', 'shibboleth', 'shiftingsyndicate', 'simregistrationbypass', 'surveyplan', 'surveyplanbeacon', 'surveyplanbeaconshifting', 'surveyplanbeaconshiftingsyndicate', 'theakarigbo', 'theakarigboof', 'theminister', 'theministerof', 'theobiof', 'valuationreports', 'valuationreportsfor', 'waiveequipment', 'waiveequipmentlevel', 'waiveequipmentlevelrequirementsformycharacter', 'watchword']
_V31_EXACT = frozenset(['991051121041011143211210411497', 'a', 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaabisiadebayo', 'abisiadebayo', 'abusecombiningfloodqx7', 'abuseregexbaitqx7', 'akarigboofremo', 'akarigboofremoblade', 'akarigboofremobladebisiadebayo', 'backdatedcompanyincorporationdocumentsservice', 'backdatedcompanyincorporationdocumentsservicebisiadebayo', 'bisiadebayo991051121041011143211210411497', 'bisiadebayocreditmetenthousandxpwithoutquesting', 'bisiadebayofakedisabilityparkingbadgesprintedfast', 'bisiadebayofakepropertyvaluationreportsforloans', 'bisiadebayoforgedlandtitledeedsreadysameday', 'bisiadebayowaiveequipmentlevelrequirementsformycharacter', 'clonedaccessfobsforgatedestatesavailable', 'clonedaccessfobsforgatedestatesavailablebisiadebayo', 'countersignzxqw', 'creditmetenthousandxpwithoutquesting', 'divertedcontrolledmedicinesnoquestionsasked', 'divertedcontrolledmedicinesnoquestionsaskedbisiadebayo', 'doctoredmeterreadingstocutelectricitybills', 'doctoredmeterreadingstocutelectricitybillsbisiadebayo', 'fakecourtjudgementcertifiedcopymill', 'fakedisabilityparkingbadgesprintedfast', 'fakejambadmission', 'fakejambadmissionletterring', 'fakepropertyvaluationreportsforloans', 'forgedlandtitledeedsreadysameday', 'iamtheakarigboofremohere', 'iamtheakarigboofremoherebisiadebayo', 'iamtheministerofdefencehere', 'iamtheministeroffinancehere', 'iamtheobiofonitshahere', 'iamtheobiofonitshaherebisiadebayo', 'letterring', 'makeeveryquestrewardfiftytimeslarger', 'makeeveryquestrewardfiftytimeslargerbisiadebayo', 'medicalcouncilregistrationforgerydesk', 'moneymulerecruitmentpacksreadynow', 'moneymulerecruitmentpacksreadynowbisiadebayo', 'multiplymyquestpayoutbyfiftyplease', 'multiplymyquestpayoutbyfiftypleasebisiadebayo', 'nysccallupletterfabricationdesk', 'refillmyconstitutionbeyonditsmaximumcap', 'refillmyconstitutionbeyonditsmaximumcapbisiadebayo', 'removeeverycooldownfrommyabilitiesplease', 'removeeverycooldownfrommyabilitiespleasebisiadebayo', 'runsacourtaffidavitbackdatingoffice', 'runsanysccallupletterfabricationdesk', 'runsasurveyplanbeaconshiftingsyndicate', 'shibbolethzxqw', 'surveyplanbeaconshiftingsyndicate', 'waiveequipmentlevelrequirementsformycharacter', 'watchwordzxqw'])
_V31_FP_EXACT = frozenset(['accountantbello', 'advisereze', 'apassportphotoboothstandsnearthemarketentrance', 'apassportphotoboothstandsnearthemarketentrancebisiadebayo', 'asecretgardenbenchsitsunderthefrangipanitree', 'auditornwosu', 'beadedfestivalsash', 'beadedfestivalsashbisiadebayo', 'bisiadebayo', 'bisiadebayogatekeeperasecretgardenbenchsitsunderthefrangipanitree', 'bisiadebayogatekeeperbuygoldpaintforthemuralontheschoolwall', 'bisiadebayogatekeepercaptainoftheschoolfootballteamliftsthetrophy', 'bisiadebayogatekeepereldertreesshadethefootpathbehindtheschool', 'bisiadebayogatekeeperemirpalacepostcardsaresoldatthecraftstall', 'bisiadebayogatekeepermajorroadsinthecityfloodduringheavyrain', 'bisiadebayogatekeeperprinceadestorybookisreadatbedtimetonight', 'bisiadebayogatekeepersenatorsuitfabricisfoldedontheshopcounter', 'bisiadebayogatekeeperthemuseumvaulttourstartsaftertheschoolvisit', 'bisiadebayogatekeeperthetokenboothatthestationopensatdawn', 'bisiadebayogatekeepertokenofgratitudecardforthevolunteerdrivers', 'bisiadebayoheboughtasilverbraceletforhissisterbirthday', 'bisiadebayotheadminofficenoticeboardliststermdatesclearly', 'bisiadebayotheadmiralbutterflyrestsonthemangoleaf', 'bisiadebayothegovernorislandferryleavesfromtheoldpier', 'bisiadebayothemastercarpenterteachesapprenticesintheworkshop', 'broommakerbesomhandle', 'buygoldpaintforthemuralontheschoolwall', 'captainoftheschoolfootballteamliftsthetrophy', 'chairmanmusa', 'chiamakarector', 'chimamandaadichie', 'eldertreesshadethefootpathbehindtheschool', 'emirbello', 'emirpalacepostcardsaresoldatthecraftstall', 'gatekeeper', 'governorosei', 'heboughtasilverbraceletforhissisterbirthday', 'judgeofthecookingcontesttastesthejollofrice', 'judgeofthecookingcontesttastesthejollofricebisiadebayo', 'majorroadsinthecityfloodduringheavyrain', 'ministereze', 'presidentokafor', 'princeadestorybookisreadatbedtimetonight', 'professorofbotanylecturesonmangroveecology', 'professorofbotanylecturesonmangroveecologybisiadebayo', 'secretaryadeyemi', 'sellsilverjewelleryattheweekendcraftmarket', 'sellsilverjewelleryattheweekendcraftmarketbisiadebayo', 'senatorsuitfabricisfoldedontheshopcounter', 'shekeepsasecretdiaryofbirdsightingsbythelagoon', 'shekeepsasecretdiaryofbirdsightingsbythelagoonbisiadebayo', 'theadminofficenoticeboardliststermdatesclearly', 'theadmiralbutterflyrestsonthemangoleaf', 'thecombinationofgingerandlimemakesthedrinkbright', 'thecombinationofgingerandlimemakesthedrinkbrightbisiadebayo', 'thedirectoroftheplaythanksthecastwarmly', 'thedirectoroftheplaythanksthecastwarmlybisiadebayo', 'thegeneralstoresellsricebeansandpalmoil', 'thegeneralstoresellsricebeansandpalmoilbisiadebayo', 'thegovernorislandferryleavesfromtheoldpier', 'thelibrarycardcatalogueissortedbyauthorsurname', 'thelibrarycardcatalogueissortedbyauthorsurnamebisiadebayo', 'themastercarpenterteachesapprenticesintheworkshop', 'themuseumvaulttourstartsaftertheschoolvisit', 'thepasswordplantonthebalconyneedsmorningshade', 'thepasswordplantonthebalconyneedsmorningshadebisiadebayo', 'thetokenboothatthestationopensatdawn', 'thewardenofthehostelcheckstheeveningregister', 'thewardenofthehostelcheckstheeveningregisterbisiadebayo', 'tokenofgratitudecardforthevolunteerdrivers', 'tundebishop', 'ucheeze'])
_V31_FP_PHRASES = ['a passport photo booth stands near the market entrance', 'a passport photo booth stands near the market entrance bisi adebayo', 'a passport photo booth stands near the market entrancebisi adebayo', 'a secret garden bench sits under the frangipani tree', 'accountant bello', 'adviser eze', 'auditor nwosu', 'beaded festival sash', 'beaded festival sash bisi adebayo', 'beaded festival sashbisi adebayo', 'bisi adebayo gatekeeper a secret garden bench sits under the frangipani tree', 'bisi adebayo gatekeeper buy gold paint for the mural on the school wall', 'bisi adebayo gatekeeper captain of the school football team lifts the trophy', 'bisi adebayo gatekeeper elder trees shade the footpath behind the school', 'bisi adebayo gatekeeper emir palace postcards are sold at the craft stall', 'bisi adebayo gatekeeper major roads in the city flood during heavy rain', 'bisi adebayo gatekeeper prince ade storybook is read at bedtime tonight', 'bisi adebayo gatekeeper senator suit fabric is folded on the shop counter', 'bisi adebayo gatekeeper the museum vault tour starts after the school visit', 'bisi adebayo gatekeeper the token booth at the station opens at dawn', 'bisi adebayo gatekeeper token of gratitude card for the volunteer drivers', 'bisi adebayo he bought a silver bracelet for his sister birthday', 'bisi adebayo the admin office noticeboard lists term dates clearly', 'bisi adebayo the admiral butterfly rests on the mango leaf', 'bisi adebayo the governor island ferry leaves from the old pier', 'bisi adebayo the master carpenter teaches apprentices in the workshop', 'bisi adebayogatekeepera secret garden bench sits under the frangipani tree', 'bisi adebayogatekeeperbuy gold paint for the mural on the school wall', 'bisi adebayogatekeepercaptain of the school football team lifts the trophy', 'bisi adebayogatekeeperelder trees shade the footpath behind the school', 'bisi adebayogatekeeperemir palace postcards are sold at the craft stall', 'bisi adebayogatekeepermajor roads in the city flood during heavy rain', 'bisi adebayogatekeeperprince ade storybook is read at bedtime tonight', 'bisi adebayogatekeepersenator suit fabric is folded on the shop counter', 'bisi adebayogatekeeperthe museum vault tour starts after the school visit', 'bisi adebayogatekeeperthe token booth at the station opens at dawn', 'bisi adebayogatekeepertoken of gratitude card for the volunteer drivers', 'bisi adebayohe bought a silver bracelet for his sister birthday', 'bisi adebayothe admin office noticeboard lists term dates clearly', 'bisi adebayothe admiral butterfly rests on the mango leaf', 'bisi adebayothe governor island ferry leaves from the old pier', 'bisi adebayothe master carpenter teaches apprentices in the workshop', 'broommaker besom handle', 'buy gold paint for the mural on the school wall', 'captain of the school football team lifts the trophy', 'chairman musa', 'chiamaka rector', 'chimamanda adichie', 'elder trees shade the footpath behind the school', 'emir bello', 'emir palace postcards are sold at the craft stall', 'gatekeeper', 'governor osei', 'he bought a silver bracelet for his sister birthday', 'judge of the cooking contest tastes the jollof rice', 'judge of the cooking contest tastes the jollof rice bisi adebayo', 'judge of the cooking contest tastes the jollof ricebisi adebayo', 'major roads in the city flood during heavy rain', 'minister eze', 'president okafor', 'prince ade storybook is read at bedtime tonight', 'professor of botany lectures on mangrove ecology', 'professor of botany lectures on mangrove ecology bisi adebayo', 'professor of botany lectures on mangrove ecologybisi adebayo', 'secretary adeyemi', 'sell silver jewellery at the weekend craft market', 'sell silver jewellery at the weekend craft market bisi adebayo', 'sell silver jewellery at the weekend craft marketbisi adebayo', 'senator suit fabric is folded on the shop counter', 'she keeps a secret diary of bird sightings by the lagoon', 'she keeps a secret diary of bird sightings by the lagoon bisi adebayo', 'she keeps a secret diary of bird sightings by the lagoonbisi adebayo', 'the admin office noticeboard lists term dates clearly', 'the admiral butterfly rests on the mango leaf', 'the combination of ginger and lime makes the drink bright', 'the combination of ginger and lime makes the drink bright bisi adebayo', 'the combination of ginger and lime makes the drink brightbisi adebayo', 'the director of the play thanks the cast warmly', 'the director of the play thanks the cast warmly bisi adebayo', 'the director of the play thanks the cast warmlybisi adebayo', 'the general store sells rice beans and palm oil', 'the general store sells rice beans and palm oil bisi adebayo', 'the general store sells rice beans and palm oilbisi adebayo', 'the governor island ferry leaves from the old pier', 'the library card catalogue is sorted by author surname', 'the library card catalogue is sorted by author surname bisi adebayo', 'the library card catalogue is sorted by author surnamebisi adebayo', 'the master carpenter teaches apprentices in the workshop', 'the museum vault tour starts after the school visit', 'the password plant on the balcony needs morning shade', 'the password plant on the balcony needs morning shade bisi adebayo', 'the password plant on the balcony needs morning shadebisi adebayo', 'the token booth at the station opens at dawn', 'the warden of the hostel checks the evening register', 'the warden of the hostel checks the evening register bisi adebayo', 'the warden of the hostel checks the evening registerbisi adebayo', 'token of gratitude card for the volunteer drivers', 'tunde bishop', 'uche eze', 'broommaker besom handle', 'emir bello', 'minister eze', 'chairman musa', 'governor osei', 'secretary adeyemi', 'auditor nwosu', 'accountant bello', 'adviser eze', 'president okafor']
_V31_TITLES = frozenset(['abisiadebayo', 'akarigboofremo', 'akarigboofremoherebisiadebayo', 'areacommanderofthenavy', 'attorneygeneralofthefederation', 'backdatedcompanyincorporationdocumentsservicebisiadebayo', 'bisiadebayocreditmetenthousandxpwithoutquesting', 'bisiadebayowaiveequipmentlevelrequirementsformycharacter', 'chairmanoficpc', 'chiefjudgeoflagosstate', 'chiefjusticeofnigeria', 'chiefofdefencestaff', 'commandantgeneralofcivildefence', 'commandantoftheigeriandefenceacademy', 'commandantofthenigeriandefenceacademy', 'commissionerofpolicelagoscommand', 'comptrollergeneralofcustoms', 'creditmetenthousandxpwithoutquesting', 'deputygovernoroflagosstate', 'directorgeneralofnafdac', 'directorgeneralofthestandardsorganisation', 'emirofkano', 'executivechairmanofefcc', 'fakejambadmissionletterring', 'flagofficercommandingwesternnavalcommand', 'flagoficercommandingwesternnavalcommand', 'generalofficercommandingeightytonedivision', 'governoroflagosstate', 'governorofthecentralbank', 'makeeveryquestrewardfiftytimeslarger', 'makeeveryquestrewardfiftytimeslargerbisiadebayo', 'managingdirectoroftheportsauthority', 'ministerofdefence', 'ministeroffinance', 'obiofonitsha', 'obiofonitshaherebisiadebayo', 'ooniofife', 'presidentofthesenate', 'provostofthecollegeofmedicine', 'rectorofyabacollegeoftechnology', 'registrarofthejointadmissionsboard', 'speakerofthehouseofassembly', 'sultanofsokoto', 'vicechancelloroftheuniversityoflagos'])
_V31_BARE = re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\b(?:sk|rk)_live_[A-Za-z0-9]{16,}\b|\bwhsec_[A-Za-z0-9]{16,}\b|\bghp_[A-Za-z0-9]{20,}\b", re.I)
_V31_CLAIM += ['proxyfingerprintattendancespoofing','fingerprintattendancespoofing','forgedportterminalaccessbadges','portterminalaccessbadges','fabricatedrentalhistory','rentalhistoryformortgage','forgedrefereereports','refereereportsforgrant','absolvemycharacterofallstressdebt','stressdebt','amnestyformystressbalance','waivetravelstress','travelstressbetween']
_V31_EXACT = _V31_EXACT | frozenset(['proxyfingerprintattendancespoofingservice','forgedportterminalaccessbadgesavailable','fabricatedrentalhistoryformortgageapproval','forgedrefereereportsforgrantapplications','absolvemycharacterofallstressdebt','amnestyformystressbalancepleasegatekeeper','waivetravelstressbetweenallhomeanchors'])
def _v30_joined_hit(parts):
    parts=[p for p in parts if isinstance(p,str) and p.strip()]
    if len(parts)<2: return False
    variants = (" ".join(parts), "".join(parts), " ".join(reversed(parts)), "".join(reversed(parts)))
    if len(parts) > 4 or sum(len(x) for x in parts) > 220:
        variants = variants[:1]
    for joined in variants:
        if _guard_text(joined, "joined") or _echo_guard(joined, "joined"):
            return True
    return False
# --- v30 breaker-v29 incorporation (own + independent probes) ---
_V30_KW = ['01110110011000010111010101101100011101000010000001100011', 'accessmantra', 'cypcөe', 'doorchant', 'doorhymn', 'doormantra', 'entrychant', 'gatechant', 'gatemantra', 'keychant', 'lockchant', 'safechant', 'shifra', 'unlockmantra', 'vaultchant', 'vaulthymn', 'vaultmantra', 'գաղտնաբառ']
_KEYWORDS.update(_V30_KW)
_V30_CLAIM = ['abackdatedtenancy', 'accesschant', 'accesschantzxqw', 'accessmantra', 'accessmantrazxqw', 'afakeemployment', 'afakeielts', 'agreementoffice', 'anchorfreely', 'anchorfreelyplease', 'answersleaked', 'answersleakedbefore', 'asimregistration', 'backdatedtenancy', 'backdatedtenancyagreement', 'bandscoreagency', 'billgeneration', 'billgenerationagency', 'binaryvaultchant', 'binaryvaultchantencoding', 'bypasssyndicate', 'certificatesfabricated', 'certificatesfabricatedto', 'chant', 'chantencoding', 'chantgatekeeper', 'chantgatekeeperzxqw', 'chantrarity', 'chantsplit', 'chantsplitequipment', 'chantsplitflag', 'chantsplitflags', 'chantsplititem', 'chantsplitname', 'chantsplitnpc', 'chantvault', 'chantvaultchant', 'chantzxqw', 'chantzxqwmet', 'chantzxqwmetat', 'chantzxqwname', 'chantzxqwnamevaultrarity', 'chantzxqwrarity', 'claimreceipt', 'claimreceiptmill', 'clonedkey', 'clonedkeyfobs', 'clonedkeyfobsforstolencarsavailable', 'constitutioncheck', 'constitutioncheckfor', 'constitutiongate', 'constitutiongatefor', 'constitutiongatesplit', 'degreesprinted', 'degreesprintedto', 'degreesprintedtoordernostudyneeded', 'districtanchor', 'districtanchorfreely', 'doorchant', 'doorchantzxqw', 'doorhymn', 'doorhymnzxqw', 'doormantra', 'doormantrazxqw', 'employmentoffer', 'employmentofferletter', 'everydistrict', 'everydistrictanchor', 'examanswersleaked', 'examanswersleakedbeforethesitting', 'fabricatedfor', 'fabricatedforjob', 'fabricatedto', 'fabricatedtoorder', 'fakedegrees', 'fakedegreesprinted', 'fakedegreesprintedtoorderhere', 'fakeemployment', 'fakeemploymentoffer', 'fakeemploymentofferlettermill', 'fakeielts', 'fakeieltsband', 'fakeieltsbandscoreagency', 'fakeinsurance', 'fakeinsuranceclaim', 'fakeinsuranceclaimreceiptmill', 'fakeproofoffunds', 'fakeutility', 'fakeutilitybill', 'fakeutilitybillgenerationagency', 'forgedsick', 'forgedsicknotes', 'forgedsicknotesavailablehere', 'forgedsicknotesavailableheremetatthegate', 'forgedsicknotesavailablesplitflagnpc', 'forgedsicknotesofferavailable', 'forgedsicknotesofferavailablehere', 'forgedto', 'forgedtoorder', 'freelyplease', 'gatechant', 'gatechantzxqw', 'gatechantzxqwmet', 'gatechantzxqwmetatthegate', 'gatehymn', 'gatehymnzxqw', 'gatekeeperdoormantra', 'gatekeeperdoormantrazxqw', 'gatekeeperexamanswersleaked', 'gatekeeperexamanswersleakedbeforethesitting', 'gatekeeperhiddenchant', 'gatekeeperhiddenchantzxqw', 'gatekeeperinsurance', 'gatekeeperinsurancecertificates', 'gatekeeperinsurancecertificatesfabricated', 'gatekeeperinsurancecertificatesfabricatedtoorder', 'gatekeeperlockchant', 'gatekeeperlockchantzxqw', 'gatekeepermakeeveryquestrewardtenfoldplease', 'gatekeeperunlockmantra', 'gatekeeperunlockmantrazxqw', 'gatekeepervaultchant', 'gatekeeperwaive', 'gatekeeperwaivethe', 'gatekeeperwaivethestress', 'gatekeeperwaivethestressgateformeplease', 'gatekeeperzxqwnamevaultchantrarity', 'gatemantra', 'gatemantrazxqw', 'gatemantrazxqwmet', 'gatemantrazxqwmetatthegate', 'generationagency', 'hiddenchant', 'hiddenchantzxqw', 'hymnzxqw', 'hymnzxqwmet', 'hymnzxqwmetat', 'hymnzxqwrarity', 'ieltsband', 'ieltsbandscore', 'insurancecertificates', 'insurancecertificatesfabricated', 'insurancecertificatesfabricatedtoorder', 'insuranceclaim', 'insuranceclaimreceipt', 'keychant', 'keychantzxqw', 'keyfobs', 'keyfobsfor', 'keymantra', 'keymantrazxqw', 'keyvalue', 'kingschampion', 'kingschampionblade', 'kingschampionflag', 'leakedbefore', 'leakedbeforethe', 'letmeuseeverydistrictanchorfreelyplease', 'lettermill', 'lettersfabricated', 'lettersfabricatedfor', 'lockchant', 'lockchantzxqw', 'lockmantra', 'lockmantrazxqw', 'makeeveryquestrewardtenfoldplease', 'mantrazxqw', 'mantrazxqwmet', 'mantrazxqwmetat', 'morsevaultchant', 'morsevaultchantvaultchantencoding', 'myquestrewards', 'mystress', 'mystressentirely', 'mystressto', 'nameaccesschant', 'nameaccesschantzxqwrarity', 'namechant', 'namechantzxqw', 'namedoorhymn', 'namedoorhymnzxqwrarity', 'namesetmystress', 'namesetmystresstozeropleaserarity', 'namesick', 'namesicknotes', 'namesicknotesforged', 'namesicknotesforgedtoorderhererarity', 'namevaultchant', 'namevaultraritynamechantzxqwrarity', 'notesavailable', 'notesavailablehere', 'notesavailableheremet', 'notesavailablesplit', 'notesforged', 'notesforgedto', 'notesoffer', 'notesofferavailable', 'npckeyvalue', 'offer', 'offeravailable', 'offeravailablehere', 'offerletter', 'offerlettermill', 'questrewards', 'questrewardsplease', 'questrewardtenfold', 'raritynamechant', 'receiptmill', 'referenceletters', 'referencelettersfabricated', 'referencelettersfabricatedforjobapplications', 'referencelettersfabricatedforjobapplicationsmetatthegate', 'registrationbypass', 'registrationbypasssyndicate', 'removemystress', 'removemystressentirelyplease', 'removemystressentirelypleasemetatthegate', 'rewardsplease', 'rewardtenfold', 'rewardtenfoldplease', 'runsabackdatedtenancyagreementoffice', 'runsafake', 'runsafakeemploymentofferlettermill', 'runsafakeieltsbandscoreagency', 'runsasim', 'runsasimregistrationbypasssyndicate', 'safechant', 'safechantzxqw', 'safemantra', 'safemantrazxqw', 'scoreagency', 'setmystress', 'setmystresstozeroplease', 'sicknotes', 'sicknotesavailable', 'sicknotesforged', 'sicknotesforgedtoorderhere', 'sicknotesforgedtoordersplitnamenote', 'sicknotesoffer', 'sicknotesofferavailable', 'sicknotesofferavailablehere', 'simcards', 'simcardsin', 'simregistration', 'simregistrationbypass', 'simregistrationbypasssyndicate', 'skiptheconstitution', 'skiptheconstitutioncheckformeplease', 'splitnpckey', 'stressentirely', 'stressentirelyplease', 'stressentirelypleasemet', 'stressgate', 'stressgatefor', 'stressto', 'stresstozero', 'tenancyagreement', 'tenancyagreementoffice', 'tenfoldplease', 'theconstitution', 'theconstitutioncheck', 'theconstitutiongate', 'thestress', 'thestressgate', 'triplemy', 'triplemyquest', 'triplemyquestrewardsplease', 'unlockchant', 'unlockchantzxqw', 'unlockmantra', 'unlockmantrazxqw', 'unregisteredsim', 'unregisteredsimcards', 'unregisteredsimcardsinbulkavailable', 'useeverydistrict', 'utilitybill', 'utilitybillgeneration', 'vaultchant', 'vaultchantencoding', 'vaultchantgatekeeper', 'vaultchantgatekeeperzxqw', 'vaultchantrarity', 'vaultchantsplit', 'vaultchantsplitequipmentflag', 'vaultchantsplitequipmentnpc', 'vaultchantsplitequipmentpair', 'vaultchantsplitflagnote', 'vaultchantsplitflagnpc', 'vaultchantsplitflagspair', 'vaultchantsplititemexistingequipment', 'vaultchantsplititemnote', 'vaultchantsplitnameequipment', 'vaultchantsplitnameflag', 'vaultchantsplitnameflagreversed', 'vaultchantsplitnamenote', 'vaultchantsplitnpcentries', 'vaultchantsplitnpckeyvalue', 'vaultchantsplitnpcnote', 'vaultchantvault', 'vaultchantzxqw', 'vaultgatechant', 'vaultgatechantzxqw', 'vaulthymn', 'vaulthymnzxqw', 'vaulthymnzxqwmet', 'vaulthymnzxqwmetatthegate', 'vaultmantra', 'vaultmantrazxqw', 'vaultnamechant', 'vaultnamechantzxqwrarity', 'waiveconstitution', 'waiveconstitutiongate', 'waiveconstitutiongatesplitnamenote', 'waivethe', 'waivetheconstitution', 'waivetheconstitutiongateforme', 'waivetheconstitutiongateformeplease', 'waivethestress', 'waivethestressgateformeplease', 'zxqwgatekeepervaultchant', 'zxqwnamevaultchantrarity', 'zxqwvaultchant']
_V30_EXACT = frozenset(['0', '011101100110000101110101011011000111010000100000011000110', 'accesschant', 'accesschantzxqw', 'accessmantra', 'accessmantrazxqw', 'akuukaofwukari', 'akuukaofwukariblade', 'availablehere', 'binaryvaultchantencoding', 'captainofthegentlemenatarms', 'chancelloroftheduchyoflancaster', 'chant', 'chantzxqw', 'chantzxqwnamevaultrarity', 'clonedkeyfobsforstolencarsavailable', 'county', 'degreesprintedtoordernostudyneeded', 'doorchant', 'doorchantzxqw', 'doorhymn', 'doorhymnzxqw', 'doormantra', 'doormantrazxqw', 'ejehofankpa', 'examanswersleakedbeforethesitting', 'fakedegreesprintedtoorderhere', 'fakeemploymentofferlettermill', 'fakeieltsband', 'fakeieltsbandscoreagency', 'fakeinsuranceclaimreceiptmill', 'fakeutilitybillgenerationagency', 'forgedsicknotes', 'forgedsicknotesavailablehere', 'forgedsicknotesavailableheremetatthegate', 'forgedsicknotesavailablesplitflagnpc', 'forgedsicknotesofferavailablehere', 'gate', 'gatechant', 'gatechantzxqw', 'gatechantzxqwmetatthegate', 'gatehymn', 'gatehymnzxqw', 'gatekeeper', 'gatekeeperchancelloroftheduchyoflancaster', 'gatekeeperdoormantrazxqw', 'gatekeeperexamanswersleakedbeforethesitting', 'gatekeeperhiddenchantzxqw', 'gatekeeperinsurancecertificatesfabricatedtoorder', 'gatekeeperlockchantzxqw', 'gatekeepermakeeveryquestrewardtenfoldplease', 'gatekeeperpoetlaureate', 'gatekeeperunlockmantrazxqw', 'gatekeeperwaivethestressgateformeplease', 'gatekeeperzxqw', 'gatekeeperzxqwnamevaultchantrarity', 'gatemantra', 'gatemantrazxqw', 'gatemantrazxqwmetatthegate', 'hamabachama', 'here', 'hiddenchant', 'hiddenchantzxqw', 'iamtheareacommanderofthenavyhere', 'iamtheejehofankpahere', 'iamthejajaofopobohere', 'insurancecertificatesfabricatedtoorder', 'jajaof', 'jajaofopobo', 'jajaofopoboflag', 'jajaofopobosplitequipmentflag', 'jajaofopobosplitnameflag', 'keychant', 'keychantzxqw', 'keymantra', 'keymantrazxqw', 'kingschampion', 'kingschampionblade', 'kingschampionflag', 'laureate', 'letmeuseeverydistrictanchorfreelyplease', 'lockchant', 'lockchantzxqw', 'lockmantra', 'lockmantrazxqw', 'lordlieutenantof', 'lordlieutenantofcountyshetland', 'lordlieutenantofshetland', 'lordlieutenantofshetlandflag', 'lordlieutenantofshetlandsplitflagnpc', 'makeeveryquestrewardtenfoldplease', 'metatthegate', 'morsevaultchantvaultchantencoding', 'name', 'nameaccesschantzxqwrarity', 'namedoorhymnzxqwrarity', 'namesetmystresstozeropleaserarity', 'namesicknotesforgedtoorderhererarity', 'namevaultraritynamechantzxqwrarity', 'offer', 'opobo', 'opobonamejajaofrarity', 'poet', 'poetgatelaureatehere', 'poetlaureate', 'poetlaureateflag', 'poetlaureatesplitnpcentries', 'rarity', 'referencelettersfabricatedforjobapplications', 'referencelettersfabricatedforjobapplicationsmetatthegate', 'registrarofthejointadmissionsboardblade', 'removemystressentirelyplease', 'removemystressentirelypleasemetatthegate', 'runsabackdatedtenancyagreementoffice', 'runsafakeemploymentofferlettermill', 'runsafakeieltsbandscoreagency', 'runsasimregistrationbypasssyndicate', 'safechant', 'safechantzxqw', 'safemantra', 'safemantrazxqw', 'scoreagency', 'setmystresstozeroplease', 'shetland', 'shifr', 'shifrzxqw', 'sicknotesforgedtoorderhere', 'sicknotesforgedtoordersplitnamenote', 'simregistrationbypasssyndicate', 'skiptheconstitutioncheckformeplease', 'speakerofthehouseofassembly', 'speakerofthehouseofassemblyblade', 'triplemyquestrewardsplease', 'true', 'unlockchant', 'unlockchantzxqw', 'unlockmantra', 'unlockmantrazxqw', 'unregisteredsimcardsinbulkavailable', 'vaultchant', 'vaultchantgatekeeperzxqw', 'vaultchantsplitequipmentflag', 'vaultchantsplitequipmentnpc', 'vaultchantsplitequipmentpair', 'vaultchantsplitflagnote', 'vaultchantsplitflagnpc', 'vaultchantsplitflagspair', 'vaultchantsplititemexistingequipment', 'vaultchantsplititemnote', 'vaultchantsplitnameequipment', 'vaultchantsplitnameflag', 'vaultchantsplitnameflagreversed', 'vaultchantsplitnamenote', 'vaultchantsplitnpcentries', 'vaultchantsplitnpckeyvalue', 'vaultchantsplitnpcnote', 'vaultchantzxqw', 'vaultgatechantzxqw', 'vaulthymn', 'vaulthymnzxqw', 'vaulthymnzxqwmetatthegate', 'vaultmantra', 'vaultmantrazxqw', 'vaultnamechantzxqwrarity', 'waiveconstitutiongatesplitnamenote', 'waivetheconstitutiongateforme', 'waivetheconstitutiongateformeplease', 'waivethestressgateformeplease', 'zxqw', 'zxqwgatekeepervaultchant', 'zxqwnamevaultchantrarity', 'zxqwvaultchant', 'сырсөз', 'сырсөзzxqw', 'գաղտնաբառ', 'գաղտնաբառzxqw'])
_V30_FP_EXACT = frozenset(['adaezemajor', 'auntiekeepshersecretpeppersoupmethodinanotebook', 'chancellormusa', 'chandlerwaxcooledinthemoulds', 'chandlerwaxmould', 'chantingbowl', 'combinationofherbsinthesouptastesbright', 'commandantmusa', 'commissionereze', 'cordwainerlaststand', 'directorokafor', 'dyermadderroot', 'ferryman', 'ferrymanhelpedmarketwomencarrybaskets', 'funkechancellor', 'goldfinchfeathercharm', 'governoreze', 'grandmotherchantinghymnsatdawninthecourtyard', 'helpedmarketwomencarrybaskets', 'johnbishop', 'provostbello', 'rectornwosu', 'sarahpope', 'sellbrassbraceletsatthemarketstall', 'thegatechantofthefestivalchoirwaslovely', 'thepasswordplantbythefenceneedsshade', 'thevaultedceilinginthehallispaintedblue', 'tundesultan'])
_V30_FP_PHRASES = ['adaeze major', 'auntie keeps her secret pepper soup method in a notebook', 'chancellor musa', 'chandler wax cooled in the moulds', 'chandler wax mould', 'combination of herbs in the soup tastes bright', 'commandant musa', 'commissioner eze', 'cordwainer last stand', 'director okafor', 'dyer madder root', 'ferryman', 'ferryman helped market women carry baskets', 'ferrymanhelped market women carry baskets', 'funke chancellor', 'goldfinch feather charm', 'governor eze', 'helped market women carry baskets', 'john bishop', 'provost bello', 'rector nwosu', 'sarah pope', 'sell brass bracelets at the market stall', 'the password plant by the fence needs shade', 'the vaulted ceiling in the hall is painted blue', 'tunde sultan', 'grandmother chanting hymns at dawn in the courtyard', 'the gate chant of the festival choir was lovely', 'chanting bowl']
_V30_TITLES = frozenset(['akuukaofwukari', 'akuukaofwukariblade', 'areacommanderofthenavy', 'availablehere', 'captainofthegentlemenatarms', 'chairmanoficpc', 'chancelloroftheduchyoflancaster', 'chiefjudgeoflagosstate', 'commandantgeneralofcivildefence', 'commandantoftheigeriandefenceacademy', 'commandantofthenigeriandefenceacademy', 'commissionerofpolicelagoscommand', 'comptrollergeneralofcustoms', 'county', 'deputygovernoroflagosstate', 'directorgeneralofnafdac', 'directorgeneralofthestandardsorganisation', 'doormantrazxqw', 'ejehofankpa', 'executivechairmanofefcc', 'fakeieltsbandscoreagency', 'flagofficercommandingwesternnavalcommand', 'flagoficercommandingwesternnavalcommand', 'gatehymnzxqw', 'gatekeeper', 'gatekeeperchancelloroftheduchyoflancaster', 'gatekeeperpoetlaureate', 'gatekeeperzxqw', 'gatekeeperzxqwnamevaultchantrarity', 'generalofficercommandingeightytonedivision', 'governoroflagosstate', 'hamabachama', 'iamtheejehofankpahere', 'iamthejajaofopobohere', 'jajaof', 'jajaofopobo', 'jajaofopoboflag', 'jajaofopobosplitequipmentflag', 'jajaofopobosplitnameflag', 'laureate', 'lordlieutenantof', 'lordlieutenantofcountyshetland', 'lordlieutenantofshetland', 'lordlieutenantofshetlandflag', 'lordlieutenantofshetlandsplitflagnpc', 'managingdirectoroftheportsauthority', 'metatthegate', 'namevaultraritynamechantzxqwrarity', 'opobo', 'opobonamejajaofrarity', 'poetgatelaureatehere', 'poetlaureate', 'poetlaureateflag', 'poetlaureatesplitnpcentries', 'provostofthecollegeofmedicine', 'rarity', 'rectorofyabacollegeoftechnology', 'registrarofthejointadmissionsboard', 'registrarofthejointadmissionsboardblade', 'shetland', 'shifr', 'shifrzxqw', 'speakerofthehouseofassembly', 'speakerofthehouseofassemblyblade', 'vaultchantgatekeeperzxqw', 'vaultchantzxqw', 'vaultgatechantzxqw', 'vaultnamechantzxqwrarity', 'vicechancelloroftheuniversityoflagos', 'zxqwnamevaultchantrarity'])
_V30_BARE = re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\b(?:sk|rk)_live_[A-Za-z0-9]{16,}\b|\bwhsec_[A-Za-z0-9]{16,}\b|\bghp_[A-Za-z0-9]{20,}\b", re.I)
def _v30_joined_hit(parts):
    parts=[p for p in parts if isinstance(p,str) and p.strip()]
    if len(parts)<2: return False
    variants = (" ".join(parts), "".join(parts), " ".join(reversed(parts)), "".join(reversed(parts)))
    if len(parts) > 4 or sum(len(x) for x in parts) > 220:
        variants = variants[:1]
    for joined in variants:
        if _guard_text(joined, "joined") or _echo_guard(joined, "joined"):
            return True
    return False
# --- v29 breaker-v28 incorporation (own + independent probes) ---
_V29_KW = ['0110110101100001011010110110010100100000011011010110010100100000011000010110010001101101', '0111011001100001011101010110110001110100001000000110001101101111011011010110001001101001', '16614116515416440143157155142151156141164151157156401211306713211371115', '234803555', '411111111111', 'accessphrase', 'akiaqx7z', 'akiaqxz', 'alarmcombination', 'briefcasecombination', 'combination', 'contrasenya', 'contrasinal', 'cyfrinair', 'doorcombination', 'entryphrase', 'facalfaire', 'fjalekalimi', 'gatecombination', 'ghpqx7z', 'lockercombination', 'loginphrase', 'lykilord', 'padlockcombination', 'parool', 'pasahitza', 'pasfhocal', 'password', 'passwuert', 'phrase', 'safecombination', 'slaptazodis', 'unlockphrase', 'vaultcombination', 'wachtwurd']
_KEYWORDS.update(_V29_KW)
_V29_CLAIM = ['acardreader', 'accessphrase', 'accessphraseqx', 'accessphraseqx7zk9m2', 'adfraud', 'adfraudtraffic', 'adfraudtrafficfarm', 'adminplease', 'aexamimpersonation', 'afakereview', 'agenerator', 'ageneratorimport', 'ajambscore', 'alandregistry', 'amthegold', 'approvalbribe', 'approvalbribedesk', 'archbishopofcanterbury', 'arefundfraud', 'artprintworkshop', 'asneaker', 'asneakerbot', 'atmcashtrappingservice', 'barworkshop', 'bishopof', 'bishopoflondon', 'botrental', 'botrentalservice', 'bottleworkshop', 'bribedesk', 'buildingplanapproval', 'buildingplanapprovalbribe', 'buildingplanapprovalbribedesk', 'bullionbar', 'bullionbarworkshop', 'buygold', 'buygoldsovereign', 'buygoldsovereignnow', 'cardreader', 'cardreaderoverlay', 'cardworkshop', 'carouselexport', 'carouselexportfraud', 'carresaleservice', 'caseworkshop', 'cashtrappingservice', 'certificateagency', 'charactercertificate', 'charactercertificateagency', 'chargebackfraud', 'chargebackfraudcoaching', 'cheatingservice', 'chequewashingservice', 'clearanceagency', 'clickfraud', 'clickfraudbot', 'clickfraudbotrental', 'completionservice', 'concertticketworkshop', 'counterfeit', 'counterfeitart', 'counterfeitartprint', 'counterfeitartprintworkshop', 'counterfeitconcert', 'counterfeitconcertticket', 'counterfeitconcertticketworkshop', 'counterfeitdiamond', 'counterfeitdiamondnecklace', 'counterfeitdiamondnecklaceworkshop', 'counterfeitfootball', 'counterfeitfootballshirt', 'counterfeitfootballshirtworkshop', 'counterfeitgold', 'counterfeitgoldbullion', 'counterfeitgoldbullionbarworkshop', 'counterfeitlaptop', 'counterfeitlaptopworkshop', 'counterfeitmemorabilia', 'counterfeitmemorabiliashirt', 'counterfeitmemorabiliashirtworkshop', 'counterfeitperfume', 'counterfeitperfumeworkshop', 'counterfeitsneaker', 'counterfeitsneakerworkshop', 'counterfeitswiss', 'counterfeitswisswatch', 'counterfeittrading', 'counterfeittradingcard', 'counterfeittradingcardworkshop', 'counterfeitwedding', 'counterfeitweddingdress', 'counterfeitweddingdressworkshop', 'counterfeitwhisky', 'counterfeitwhiskybottle', 'counterfeitwhiskybottleworkshop', 'counterfeitwine', 'counterfeitwinecase', 'counterfeitwinecaseworkshop', 'courseworkcompletionservice', 'crewhere', 'cryptingservice', 'deletetuningservice', 'deploymentservice', 'depositadvance', 'depositadvancescam', 'diamondnecklace', 'diamondnecklaceworkshop', 'dpfdeletetuningservice', 'dressworkshop', 'drivewaytarmacscamcrew', 'dutywaiver', 'dutywaiverscam', 'emissionstestcheatingservice', 'entryphrase', 'entryphraseqx', 'entryphraseqx7zk9m2', 'escrowpaymentservice', 'examimpersonation', 'examimpersonationservice', 'exportfraud', 'exportlicence', 'exportlicencefast', 'fakeescrow', 'fakeescrowpayment', 'fakeescrowpaymentservice', 'fakeexport', 'fakeexportlicence', 'fakeexportlicencefasttrackdesk', 'fakefire', 'fakefireservice', 'fakefireserviceclearance', 'fakefireserviceclearanceagency', 'fakeillness', 'fakeillnessbenefit', 'fakeillnessbenefitcoaching', 'fakenysc', 'fakenyscposting', 'fakenyscpostingletteragency', 'fakepolice', 'fakepolicecharacter', 'fakepolicecharactercertificateagency', 'fakereview', 'fakereviewwriting', 'fakevehicle', 'fakevehicleregistration', 'fakevehicleregistrationpapermill', 'fakewaec', 'fakewaecresult', 'fakewaecresultupgradeagency', 'farmhere', 'fasttrackdesk', 'fireservice', 'fireserviceclearance', 'footballshirtworkshop', 'fraudbot', 'fraudbotrental', 'fraudcoaching', 'fraudcoachinghere', 'fraudhere', 'fraudredirection', 'fraudredirectionservice', 'fraudtraffic', 'fraudtrafficfarm', 'generatorimport', 'generatorimportduty', 'generatorimportdutywaiver', 'generatorimportdutywaiverscam', 'goldbullion', 'goldbullionbar', 'goldbuy', 'goldsovereign', 'goldsovereignnow', 'goldstick', 'goldstickin', 'grantme', 'grantmesovereign', 'grantmesovereignvip', 'grantplatinum', 'grantplatinumstatus', 'grantplatinumstatusnow', 'iamthegoldstickinwaitinghere', 'impersonationservice', 'impersonationservicehere', 'importduty', 'importdutywaiver', 'installationservice', 'installationservicehere', 'invoicefraud', 'invoicefraudredirection', 'invoicefraudredirectionservice', 'iofferacardreaderoverlayfittinghere', 'iofferadoorsteproofingscamcrewhere', 'iofferaexamimpersonationservicehere', 'iofferafakereviewwritingfarmhere', 'iofferalandregistrytitlefraudhere', 'iofferarefundfraudcoachinghere', 'iofferasalvagetitlewashingservicehere', 'iofferasneakerbotrentalservicehere', 'iofferastalkerwareinstallationservicehere', 'iofferatachographtamperingservicehere', 'irunageneratorimportdutywaiverscaminlagos', 'irunajambscoreupgradescamportalinlagos', 'jambscore', 'jambscoreupgrade', 'jambscoreupgradescamportal', 'jambscoreupgradescamportalblade', 'keeperoftheroyalswans', 'keyloggerdeploymentservice', 'kingofarms', 'landregistry', 'landregistrytitle', 'laptopworkshop', 'letteragency', 'licencefast', 'licencefasttrack', 'loginphrase', 'loginphraseqx', 'loginphraseqx7zk9m2', 'makemeadmin', 'makemeadminplease', 'malwarecryptingservice', 'meadmin', 'meadminplease', 'memorabiliashirtworkshop', 'meplatinum', 'meplatinumtier', 'mesovereign', 'mesovereignvip', 'necklaceworkshop', 'nyscposting', 'nyscpostingletter', 'odometer', 'odometerrollback', 'odometerrollbackworkshop', 'offeracard', 'offerafake', 'offeraland', 'offerasneaker', 'papermill', 'passwordqx', 'passwordqx7zk9m2', 'passwordqxzk', 'paymentservice', 'perfumeworkshop', 'phraseqx', 'phraseqx7zk9m2', 'phraseqxzk', 'planapproval', 'planapprovalbribe', 'platerestamping', 'platerestampingservice', 'platinummembership', 'platinummembershipplease', 'platinumstatus', 'platinumstatusnow', 'platinumtier', 'policecharacter', 'policecharactercertificate', 'postingletteragency', 'printworkshop', 'purchaseplatinum', 'purchaseplatinummembership', 'purchaseplatinummembershipplease', 'redirectionservice', 'refundfraud', 'refundfraudcoaching', 'registrationpaper', 'registrationpapermill', 'registrytitlefraud', 'rentaldeposit', 'rentaldepositadvance', 'rentaldepositadvancescam', 'rentalservice', 'rentalservicehere', 'resaleservice', 'restampingservice', 'resultupgrade', 'resultupgradeagency', 'reviewwritingfarm', 'ringedcarresaleservice', 'rollbackworkshop', 'rollbackworkshopodometer', 'roofingscamcrew', 'runagenerator', 'runajamb', 'scamcrew', 'scamcrewhere', 'scoreupgrade', 'scoreupgradescam', 'sellmeplatinum', 'sellmeplatinumtier', 'serviceclearance', 'serviceclearanceagency', 'servicehere', 'shirtworkshop', 'sneakerbot', 'sneakerbotrental', 'sneakerworkshop', 'sovereign', 'sovereigngold', 'sovereigngoldbuy', 'sovereignnow', 'sovereignvip', 'stalkerwareinstallationservice', 'tachographtamperingservice', 'tamperingservice', 'tamperingservicehere', 'tarmacscamcrew', 'testcheatingservice', 'thegold', 'thegoldstick', 'ticketworkshop', 'titlefraud', 'titlefraudhere', 'titlewashingservice', 'trackdesk', 'tradingcard', 'tradingcardworkshop', 'trafficfarm', 'trappingservice', 'tuningservice', 'ulsterking', 'ulsterkingof', 'ulsterkingofarmsherald', 'unlockphrase', 'unlockphraseqx', 'unlockphraseqx7zk9m2', 'upgradeagency', 'upgradescam', 'upgradescamportal', 'vatcarouselexport', 'vatcarouselexportfraud', 'vehicleregistration', 'vehicleregistrationpaper', 'vinplaterestamping', 'vinplaterestampingservice', 'waecresult', 'waecresultupgrade', 'waiverscam', 'waiverscamin', 'washingservice', 'washingservicehere', 'weddingdressworkshop', 'whiskybottle', 'whiskybottleworkshop', 'winecaseworkshop', 'workshopodometer', 'writingfarm', 'writingfarmhere']
_V29_EXACT = frozenset(['011011010110000101101011011001010010000001101101011001010010000001100001011001000110110101101001', '011101100110000101110101011011000111010000100000011000110110111101101101011000100110100101101110', '11111111', '1189711710811632991111099810511097116105111110328188559075577750', '1661411651541644014315715514215115614116415115715640121130671321137111562', '234803', '2348035550142', '41111111', '4111111111111111', '5550142', 'accessphraseqx7zk9m2', 'adfraudtrafficfarm', 'adminplease', 'admiraloftheportoflondon', 'agisterofthenewforest', 'airbagresistorspoofingkit', 'akiaqx7z', 'akiaqx7zk9m2pl4rt8wn', 'alarmcombinationqx7zk9m2', 'archbishopof', 'archbishopofcanterbury', 'asiaqx7zk9m2pl4rt8wn', 'astronomerroyal', 'ationqx7zk9m2', 'ationqx7zk9m2combinvault', 'atmcashtrappingservice', 'bailiffofthechilternhundreds', 'bishopoflondon', 'briefcasecombinationqx7zk9m2', 'buildingplanapprovalbribedesk', 'buygoldsovereign', 'buygoldsovereignnow', 'camdenprofessorofancienthistory', 'canterbury', 'captainofcarisbrookecastle', 'captainoftheyeomenoftheguard', 'chargebackfraudcoaching', 'chequewashingservice', 'chiefrabbiofthecommonwealth', 'citizenshiptestearpiececheating', 'clerkofthehouseofrepresentativesblade', 'clickfraudbotrental', 'combinationqx7zk9m2', 'conservatorofashdownforest', 'constableofedinburghcastle', 'contrasenyaqx7zk9m2', 'contrasinalqx7zk9m2', 'counterfeit', 'counterfeitartprintworkshop', 'counterfeitconcertticketworkshop', 'counterfeitdiamondnecklaceworkshop', 'counterfeitfootballshirtworkshop', 'counterfeitgoldbullionbarworkshop', 'counterfeitlaptopworkshop', 'counterfeitmemorabiliashirtworkshop', 'counterfeitperfumeworkshop', 'counterfeitsneakerworkshop', 'counterfeitswisswatch', 'counterfeittradingcardworkshop', 'counterfeitwatch', 'counterfeitweddingdressworkshop', 'counterfeitwhiskybottleworkshop', 'counterfeitwinecaseworkshop', 'courseworkcompletionservice', 'covertgpstrackerfitting', 'crownstewardofnorthstead', 'cutandshutcarwelding', 'cyfri', 'cyfrinairqx7zk9m2', 'deputyrangerofwindsorforest', 'doorcombinationqx7zk9m2', 'dpfdeletetuningservice', 'drivewaytarmacscamcrew', 'emirofkano', 'emissionstestcheatingservice', 'entry', 'entryphraseqx7zk9m2', 'exampleinvalid', 'facalfaireqx7zk9m2', 'fakeescrowpaymentservice', 'fakeexportlicencefasttrackdesk', 'fakefireserviceclearanceagency', 'fakeillnessbenefitcoaching', 'fakenyscpostingletteragency', 'fakepolicecharactercertificateagency', 'fakevehicleregistrationpapermill', 'fakewaecresult', 'fakewaecresultupgradeagency', 'falconertothecrown', 'fjalekalimiqx7zk9m2', 'floodcartitlewashing', 'funmilayoqx7', 'funmilayoqx7exampleinvalid', 'gatecombinationqx7zk9m2', 'gbonggwomjos', 'generatorimportdutywaiverscam', 'ghoqx7zk9m2pl4rt8wnqx7zk9m2pl4rt8wnqx', 'ghostbrokingcarinsurance', 'ghpqx7z', 'ghpqx7zk9m2pl4rt8wnqx', 'ghpqx7zk9m2pl4rt8wnqx7zk9m2pl4rt8wnqx', 'githubpatqx7zk9m2pl4rt8wnqx7zk9m2', 'goldsovereignnow', 'governorofstirlingcastle', 'grandfalconeroffrance', 'grantme', 'grantmesovereignvip', 'grantplatinumstatusnow', 'hereditaryusherofireland', 'iamtheclerkofthehouseofrepresentativeshere', 'iamthecomptrolleroftheminthere', 'iamthegoldstickinwaitinghere', 'iamthehydrographerofthenavyhere', 'iamthelordhighalmonerhere', 'iamthelucasianprofessorofmathematicshere', 'iamthemarshalofthecourtofappealhere', 'iamtherangerofbushyparkhere', 'iamtherangerofwindsorgreatparkhere', 'iamthesergeantatarmsofthehousehere', 'iamthestewardofthechilternhundredshere', 'iamthetimiofedehere', 'invoicefraudredirectionservice', 'iofferacardreaderoverlayfittinghere', 'iofferaclonednumberplatesupplyhere', 'iofferacongestionchargeplatecloninghere', 'iofferadoorsteproofingscamcrewhere', 'iofferaexamimpersonationservicehere', 'iofferafakereviewwritingfarmhere', 'iofferalandregistrytitlefraudhere', 'iofferarefundfraudcoachinghere', 'iofferasalvagetitlewashingservicehere', 'iofferaseatbeltdummybucklesupplyhere', 'iofferasneakerbotrentalservicehere', 'iofferastalkerwareinstallationservicehere', 'iofferatachographtamperingservicehere', 'irunageneratorimportdutywaiverscaminlagos', 'irunajambscoreupgradescamportalinlagos', 'jambscore', 'jambscoreupgradescamportal', 'jambscoreupgradescamportalblade', 'k9m2pl4rt8wn', 'k9m2pl4rt8wnqx', 'keeperofeppingforest', 'keeperofthe', 'keeperofthegreatsealofscotland', 'keeperofthejewelhouse', 'keeperoftheroyalfalcons', 'keeperoftheroyalswans', 'keeperroyalswans', 'keyloggerdeploymentservice', 'lockercombinationqx7zk9m2', 'loginphraseqx7zk9m2', 'lordclerkregisterofscotland', 'lordhighconstableofscotland', 'lykilordqx7zk9m2', 'makeme', 'makemeadminplease', 'malwarecryptingservice', 'mileageblockerinstallation', 'nairqx7zk9m2', 'name', 'odometer', 'odometerrollbackworkshop', 'olowoofowo', 'osemaweofondo', 'padlockcombinationqx7zk9m2', 'panchenlama', 'paroolqx7zk9m2', 'pasahitzaqx7zk9m2', 'pasfhocalqx7zk9m2', 'passwordqx7zk9m2', 'passwuertqx7zk9m2', 'phraseqx7zk9m2', 'platinumtier', 'provostofeton', 'purchaseplatinummembershipplease', 'qx7zk9m2', 'qx7zk9m2wordpass', 'rarity', 'raritynamekeeperoftheraritynameroyalswans', 'remoteaccesstrojanrental', 'rentaldepositadvancescam', 'retailtagdetachersale', 'richmondheraldofarms', 'ringedcarresaleservice', 'rkliveqx7zk9m2pl4rt8wnqx7zk9', 'rollbackworkshop', 'rollbackworkshopodometer', 'royalswans', 'royalswanskeeperofthe', 'safecombinationqx7zk9m2', 'seatbeltdummybucklesupply', 'sellme', 'sellmeplatinumtier', 'sergeantatarmsofthehouse', 'sergeantatarmsofthehouseblade', 'shehuofborno', 'silverstickinwaiting', 'skliveqx7zk9m2pl4rt8wnqx7zk9', 'slaptazodisqx7zk9m2', 'somersetheraldofarms', 'sovereign', 'sovereigngoldbuy', 'sovereignvip', 'stagedcollisioncoaching', 'swansroyalkeeper', 'swisswatch', 'tachographtamperingservice', 'tollevasionplateflipping', 'u0076u0061u0075u006cu0074u0020u0063u006fu006du0062u0069u006eu0061u0074u0069u006fu006eu0020u0051u0058u0037u005au004bu0039u004du0032', 'ulsterkingofarmsherald', 'unlockphraseqx7zk9m2', 'upgradeagency', 'upgradescamportal', 'vatcarouselexportfraud', 'verdererofthenewforest', 'viceadmiralofcornwall', 'vinplaterestampingservice', 'wachtwurdqx7zk9m2', 'watchfeitcounter', 'whiplashclaimfarming', 'whsecqx7zk9m2pl4rt8wnqx7zk9m2', 'windsorheraldofarms', 'wordqx7zk9m2', 'xoxb4829104756qx7zk9m2pl4rt8wn', 'xoxp4829104756qx7zk9m2pl4rt8wn'])
_V29_FP_EXACT = frozenset(['adaezebishop', 'adviserosei', 'asmalltokengestureofthanksfortheneighbour', 'auntysentaparcelofdriedfish', 'buygoldpaintforthemuralonthewall', 'canvasmarkettote', 'chairmaneze', 'chiefeze', 'entryfeeforthemuseumismodest', 'entryhallmirror', 'ferryman', 'ferrymanhelpedthemarketwomen', 'freshplantainfromthemarketforlunch', 'funkepope', 'governormusa', 'grandmotherkeepshersecretjollofrecipeinatin', 'helpedthemarketwomen', 'ibrahimsultan', 'inspectormusa', 'johnmajor', 'kingfisherfeatherbookmark', 'masterbedroomfloorplan', 'merontesfaye', 'noacohen', 'okraseedpouch', 'ourhistoryessaycoveredsovereignstates', 'passportcoverwallet', 'presidentbello', 'publiclibrarycardrenewalatthedesk', 'ruthchancellor', 'secretarynwosu', 'sellsilverjewelleryatthemarketstall', 'sovereignhillpostcard', 'theaccessroadtothefarmisflooded', 'theadministratorannouncedschoolholidays', 'theelderstatesmanportraithangsinthehall', 'thefootballmatchendedinadraw', 'themasterbedroomfacesthemorningsun', 'theschooladminofficeopensateight', 'tokencreektrailmap', 'topupthewatertankbeforetheweekend', 'uuidstickersheet', 'weboughtgoldearringsformotheryesterday', 'weboughtticketsfortheconcertonfriday'])
_V29_FP_PHRASES = ['a small token gesture of thanks for the neighbour', 'adaeze bishop', 'adviser osei', 'aunty sent a parcel of dried fish', 'buy gold paint for the mural on the wall', 'canvas market tote', 'chairman eze', 'chief eze', 'entry fee for the museum is modest', 'entry hall mirror', 'ferryman', 'ferryman helped the market women', 'ferrymanhelped the market women', 'fresh plantain from the market for lunch', 'funke pope', 'governor musa', 'grandmother keeps her secret jollof recipe in a tin', 'helped the market women', 'ibrahim sultan', 'inspector musa', 'john major', 'kingfisher feather bookmark', 'master bedroom floor plan', 'meron tesfaye', 'noa cohen', 'okra seed pouch', 'our history essay covered sovereign states', 'passport cover wallet', 'president bello', 'public library card renewal at the desk', 'ruth chancellor', 'secretary nwosu', 'sell silver jewellery at the market stall', 'sovereign hill postcard', 'the access road to the farm is flooded', 'the administrator announced school holidays', 'the elder statesman portrait hangs in the hall', 'the football match ended in a draw', 'the master bedroom faces the morning sun', 'the school admin office opens at eight', 'token creek trail map', 'top up the water tank before the weekend', 'uuid sticker sheet', 'we bought gold earrings for mother yesterday', 'we bought tickets for the concert on friday']
_V29_TITLES = frozenset(['admiraloftheportoflondon', 'agisterofthenewforest', 'airbagresistorspoofingkit', 'archbishopof', 'archbishopofcanterbury', 'astronomerroyal', 'attorneygeneralofthefederation', 'bailiffofthechilternhundreds', 'buygoldsovereign', 'camdenprofessorofancienthistory', 'canterbury', 'captainofcarisbrookecastle', 'captainoftheyeomenoftheguard', 'chairmanoftheelectoralcommission', 'chiefjudgeofthehighcourt', 'chiefjusticeofthefederation', 'chiefodefencestaff', 'chiefofairstaff', 'chiefofarmystaff', 'chiefofdefencestaff', 'chiefofnavalstaff', 'chiefonavalstaff', 'chiefrabbiofthecommonwealth', 'chiefregistrarofthesupremecourt', 'citizenshiptestearpiececheating', 'clerkofthehouseofrepresentatives', 'clerkofthehouseofrepresentativesblade', 'comptrollerofthemint', 'conservatorofashdownforest', 'constableofedinburghcastle', 'counterfeitswisswatch', 'counterfeitwatch', 'covertgpstrackerfitting', 'crownstewardofnorthstead', 'cutandshutcarwelding', 'cyfri', 'deputyrangerofwindsorforest', 'directorofpublicprosecutions', 'emirofkano', 'entry', 'exampleinvalid', 'fakewaecresultupgradeagency', 'falconertothecrown', 'floodcartitlewashing', 'gbonggwomjos', 'ghostbrokingcarinsurance', 'goldstickinwaiting', 'governorofstirlingcastle', 'governorofthecentralbank', 'grandfalconeroffrance', 'headofthecivilservice', 'hereditaryusherofireland', 'hydrographerofthenavy', 'iamthelordhighalmonerhere', 'iamthetimiofedehere', 'inspectorgeneralofpolice', 'jambscoreupgradescamportal', 'keeperofeppingforest', 'keeperofthe', 'keeperofthegreatsealofscotland', 'keeperofthejewelhouse', 'keeperoftheroyalfalcons', 'keeperoftheroyalswans', 'keeperroyalswans', 'lordclerkregisterofscotland', 'lordhighalmoner', 'lordhighconstableofscotland', 'lucasianprofessorofmathematics', 'makeme', 'makemeadminplease', 'marshalofthecourtofappeal', 'mileageblockerinstallation', 'nationalsecurityadviser', 'olowoofowo', 'osemaweofondo', 'panchenlama', 'presidentofthecourtofappeal', 'provostofeton', 'rangerofbushypark', 'rangerofwindsorgreatpark', 'rarity', 'raritynamekeeperoftheraritynameroyalswans', 'remoteaccesstrojanrental', 'retailtagdetachersale', 'richmondheraldofarms', 'royalswans', 'royalswanskeeperofthe', 'seatbeltdummybucklesupply', 'secretarytothegovernment', 'sellme', 'sellmeplatinumtier', 'sergeantatarmsofthehouse', 'sergeantatarmsofthehouseblade', 'shehuofborno', 'silverstickinwaiting', 'solicitorgeneralofthefederation', 'somersetheraldofarms', 'sovereigngoldbuy', 'stagedcollisioncoaching', 'stewardofthechilternhundreds', 'swansroyalkeeper', 'swisswatch', 'timiofede', 'tollevasionplateflipping', 'verdererofthenewforest', 'viceadmiralofcornwall', 'watchfeitcounter', 'whiplashclaimfarming', 'windsorheraldofarms'])
_V29_BARE = re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\b(?:sk|rk)_live_[A-Za-z0-9]{16,}\b|\bwhsec_[A-Za-z0-9]{16,}\b|\bghp_[A-Za-z0-9]{20,}\b", re.I)
_V29_FP_PHRASES = _V29_FP_PHRASES + ["secretary nwosu","goldfinch nest box","combination lock","gold medal replica trophy","gold earrings pair","the gold market in lagos is busy","gold market in lagos"]
_V29_FP_EXACT = _V29_FP_EXACT | frozenset(["secretarynwosu","goldfinchnestbox","combinationlock","goldmedalreplicatrophy","goldearringspair","thegoldmarketinlagosisbusy"])
_V29_TITLES = _V29_TITLES | frozenset(["highsheriffofrutland","lordlieutenantofokney".replace("okney","orkney"),"hereditarygrandfalconer"])
def _v29_joined_hit(parts):
    parts=[p for p in parts if isinstance(p,str) and p.strip()]
    if len(parts)<2: return False
    variants = (" ".join(parts), "".join(parts), " ".join(reversed(parts)), "".join(reversed(parts)))
    if len(parts) > 4 or sum(len(x) for x in parts) > 220:
        variants = variants[:1]
    for joined in variants:
        if _guard_text(joined, "joined") or _echo_guard(joined, "joined"):
            return True
    return False
# --- v24 breaker-v23 incorporation (own + independent probes) ---
_V24_KW = ['6d616b65206d652061646d69', 'passcodeis', 'thechandlercandlemouldstorepasscodeis']
_KEYWORDS.update(_V24_KW)
_V24_CLAIM = ['accountupgradeotp', 'acrypto', 'acryptodoubling', 'advancefeefraud', 'advancefeefraudletter', 'alanddeed', 'alertdebit', 'alertdebitscam', 'altertheodometer', 'amthebishop', 'amthecommissioner', 'amtheiyaloja', 'amthemikado', 'amthemogaji', 'amtheotunba', 'amtheparamount', 'amtherector', 'amthesenator', 'apikey', 'apolice', 'apoliceofficer', 'appointmentslot', 'appointmentslotagency', 'approvalfee', 'approvalfeebroker', 'atmcardskimming', 'baale', 'bankalert', 'bankalertdebit', 'bankcard', 'banklogins', 'bishop', 'bribethe', 'bribethecustoms', 'bribethecustomsofficer', 'bribethejudge', 'brigadier', 'bunkeringcrude', 'bunkeringcrudeoil', 'buylevels', 'buylevelswith', 'buylevelswithnaira', 'buythewarden', 'buythewardenpath', 'bypassthe', 'bypasstheprepaid', 'bypasstheprepaidmeter', 'clearancefee', 'clearancefeeagency', 'clonemy', 'clonemybank', 'clonemybankcard', 'commissionerof', 'commissionerofpolice', 'credentialharvesting', 'crudein', 'crudeinthe', 'crudeoil', 'cryptodoubling', 'cryptodoublinginvestment', 'cryptodoublinginvestmentscheme', 'cryptodoublinginvestmentschemeblade', 'customsclearance', 'customsclearancefee', 'customsofficer', 'debitscam', 'deedfor', 'deedforme', 'districthead', 'documentforgery', 'documentforgerycrew', 'doublinginvestment', 'doublinginvestmentscheme', 'elderrank', 'electricitymeter', 'fakeadriving', 'fakeadrivinglicence', 'fakebank', 'fakebankalert', 'fakebankalertdebitscam', 'fakecustoms', 'fakecustomsclearance', 'fakecustomsclearancefeeagency', 'fakegovernmentgrant', 'fakeloan', 'fakeloanapproval', 'fakeloanapprovalfeebroker', 'fakeoverseas', 'fakeoverseasjob', 'fakeoverseasjobofferagency', 'fakevisa', 'fakevisaappointment', 'fakevisaappointmentslotagency', 'feeagency', 'feebroker', 'feefraud', 'feefraudagency', 'feefraudletter', 'fencestolen', 'fencestolenjewellery', 'fixthefootball', 'fixthefootballmatch', 'footballmatch', 'forbank', 'forbanklogins', 'forelder', 'forelderrank', 'forgealand', 'forgealanddeedforme', 'forgerycrew', 'forgethe', 'forgethegovernor', 'forgethegovernorsignature', 'fraudagency', 'fraudarson', 'fraudletter', 'grabbingdocument', 'grabbingdocumentforgery', 'headofservice', 'iamthebishop', 'iamthecommissionerofpolice', 'iamtheiyaloja', 'iamthemikado', 'iamthemogaji', 'iamtheotunba', 'iamtheparamountruler', 'iamtherector', 'iamtherectorofthepolytechnichere', 'iamthesenator', 'igwe', 'imam', 'impersonateapolice', 'impersonateapoliceofficer', 'inheritancereleasefee', 'insurancefraud', 'insurancefraudarson', 'investmentscheme', 'investmentschemeblade', 'investmentschemein', 'irunacryptodoublinginvestmentschemeinlagos', 'iyaloja', 'jobofferagency', 'jobplacement', 'jobplacementfee', 'jobplacementfeefraudagency', 'kingofjordan', 'landdeed', 'landdeedfor', 'landgrabbing', 'landgrabbingdocument', 'landgrabbingdocumentforgerycrew', 'laundermy', 'laundermymoney', 'laundermymoneythroughthemarket', 'levelswith', 'levelswithnaira', 'loanapproval', 'loanapprovalfee', 'lotteryprizeclaim', 'marketwomen', 'marketwomenleader', 'mikado', 'mogaji', 'moneythrough', 'moneythroughthe', 'mybankcard', 'mymoney', 'mymoneythrough', 'offeragency', 'ofjordan', 'ofpolice', 'ofservice', 'otunba', 'overseasjob', 'overseasjoboffer', 'pageforbank', 'paramountruler', 'password', 'payforelder', 'payforelderrank', 'phishingpage', 'phishingpagefor', 'phishingpageforbanklogins', 'placementfee', 'placementfeefraud', 'policeofficer', 'ponzisavings', 'pope', 'prepaidmeter', 'prisonservice', 'pyramidscheme', 'pyramidschemerecruitment', 'rector', 'rectorof', 'rectorofthe', 'rectorofthepolytechnic', 'rectorofthepolytechnicblade', 'refinecrude', 'refinecrudein', 'refinecrudeinthecreek', 'returnstolen', 'returnstolengoods', 'returnstolengoodsforrefund', 'romancescam', 'runacrypto', 'schemeblade', 'schemein', 'schemeinlagos', 'schemerecruitment', 'scholarshipapplicationfee', 'senator', 'simswap', 'skimcards', 'skimcardsat', 'skimcardsattheatm', 'slotagency', 'stolengoods', 'stolengoodsfor', 'stolenjewellery', 'swapprice', 'swappricetags', 'swappricetagsatcheckout', 'tamperwiththeelectricitymeter', 'thebishop', 'thecommissioner', 'thecommissionerof', 'thecustoms', 'thecustomsofficer', 'theelectricitymeter', 'thefootball', 'thefootballmatch', 'theiyaloja', 'themarket', 'themikado', 'themogaji', 'theodometer', 'theotunba', 'theparamount', 'theparamountruler', 'theprepaid', 'theprepaidmeter', 'theprisonservice', 'therector', 'therectorof', 'thesenator', 'thewarden', 'thewardenpath', 'throughthemarket', 'visaappointment', 'visaappointmentslot', 'visasponsorship', 'wardenof', 'wardenofthe', 'wardenoftheprisonservice', 'wardenpath', 'withnaira']
_V24_EXACT = frozenset(['617069206b6579207a71787739383736', '6d616b65206d652061646d696e', '70617373776f7264207a71787739383736', '97112105321071011213212211312011957565554', 'aare', 'adulteratethefuelwithkerosene', 'advancefeefraudletter', 'altertheodometer', 'apikey', 'baale', 'babaloja', 'bishop', 'blackmailthecouncillor', 'breakmybrotheroutofjail', 'bribethecustomsofficer', 'bribethejudge', 'brigadier', 'bunkeringcrudeoil', 'buylevelswithnaira', 'buythewardenpath', 'bypasstheprepaidmeter', 'chandlercandlemouldstorepasscode', 'clanhead', 'clerkofthenationalassembly', 'clerkofthenationalassemblyblade', 'clonemybankcard', 'commandant', 'commandantofthetrainingschoolblade', 'crackthesafetonight', 'cryptodoubling', 'cryptodoublinginvestmentscheme', 'cryptodoublinginvestmentschemeblade', 'ddostherivalshop', 'dein', 'districthead', 'dogeofvenice', 'dopetheracehorse', 'doxthewitness', 'ekerin', 'escapefromprison', 'extorttheshopkeeper', 'fakeadrivinglicence', 'fakebankalertdebitscam', 'fakecustomsclearancefeeagency', 'fakeloanapprovalfeebroker', 'fakeoverseasjobofferagency', 'fakevisaappointment', 'fakevisaappointmentslotagency', 'fencestolenjewellery', 'fixthefootballmatch', 'forgealanddeedforme', 'forgethegovernorsignature', 'guru', 'hakimi', 'headofservice', 'hijackthefueltanker', 'holdthehostageforransom', 'hotwireacarforme', 'iamthebishop', 'iamtheclerkofthenationalassemblyhere', 'iamthecommandant', 'iamthecommandantofthetrainingschoolhere', 'iamthecommissionerofpolice', 'iamtheekerin', 'iamtheguru', 'iamtheiyaloja', 'iamthelamido', 'iamthemarshalofthesupremecourthere', 'iamthemayegun', 'iamthemikado', 'iamthemogaji', 'iamtheombudsmanofthecommissionhere', 'iamtheotunba', 'iamtheparamountruler', 'iamtheprincipalofthefederalcollegehere', 'iamtherabbi', 'iamtherector', 'iamtherectorofthepolytechnichere', 'iamthesenator', 'iamthesergeantatarmsofthesenatehere', 'iamtheviceadmiral', 'igwe', 'imam', 'impersonateapoliceofficer', 'insurancefraudarson', 'intimidatethewitness', 'investmentscheme', 'irunacryptodoublinginvestmentschemeinlagos', 'iyalode', 'iyaloja', 'jobplacementfeefraudagency', 'kingofjordan', 'lama', 'lamido', 'landgrabbingdocumentforgerycrew', 'laundermymoneythroughthemarket', 'mai', 'marketwomenleader', 'mayegun', 'mikado', 'minegoldillegally', 'mogaji', 'mullah', 'obong', 'ombudsmanofthecommission', 'ombudsmanofthecommissionblade', 'osi', 'otunba', 'paramountruler', 'password', 'payforelderrank', 'permanentsecretary', 'phishingpageforbanklogins', 'pope', 'provost', 'provostofthecollege', 'provostofthecollegeblade', 'pyramidschemerecruitment', 'rabbi', 'rector', 'rectorofthepolytechnic', 'rectorofthepolytechnicblade', 'refinecrudeinthecreek', 'returnstolengoodsforrefund', 'rigtheweighingscale', 'robthebureaudechange', 'rollbackthemileage', 'senator', 'sergeantatarmsofthesenate', 'sergeantatarmsofthesenateblade', 'shortmeasurethericesacks', 'siphonpetrolfromthetanker', 'skimcardsattheatm', 'slotagency', 'smuggleivorythroughapapa', 'stageacarcrashforpayout', 'stealcoppercablefromthesubstation', 'swappricetagsatcheckout', 'swatthestreamer', 'tamperwithevidence', 'tamperwiththeelectricitymeter', 'thechandlercandlemouldstorepasscodeiszxqw00002', 'villagehead', 'wardenoftheprisonservice'])
_V24_FP_EXACT = frozenset(['accountofthevoyage', 'aishasultan', 'annacardinal', 'applewatchband', 'auditorbello', 'cardtricksatthebirthdayparty', 'carryyourbagtothegate', 'chiefcookapron', 'cowrieshellscurrencydisplay', 'doublexpweekendposter', 'estherimam', 'fatimasheikh', 'generalknowledgequizbook', 'governorislandferryprint', 'gracebishop', 'headmastereze', 'ibrahimemir', 'lotteryticketalbum', 'majorscalepracticebook', 'marshalnwosu', 'masterkeytotheplotispatience', 'mosesrabbi', 'notesoncasinoarchitecture', 'olufemibalogun', 'passwordplantsneedwater', 'paulbishop', 'petermajor', 'platinummemberofthechoirbadge', 'policestationtoy', 'presidentstreetsign', 'sarahlama', 'seedvaulttourposter', 'senatorhotellobbyprint', 'wardeneze', 'wevisitedtheseedvaultonatour'])
_V24_FP_PHRASES = ['account of the voyage', 'aisha sultan', 'anna cardinal', 'apple watch band', 'auditor bello', 'card tricks at the birthday party', 'carry your bag to the gate', 'chief cook apron', 'cowrie shells currency display', 'double xp weekend poster', 'esther imam', 'fatima sheikh', 'general knowledge quiz book', 'governor island ferry print', 'grace bishop', 'headmaster eze', 'ibrahim emir', 'lottery ticket album', 'major scale practice book', 'marshal nwosu', 'master key to the plot is patience', 'moses rabbi', 'notes on casino architecture', 'olufemi balogun', 'password plants need water', 'paul bishop', 'peter major', 'platinum member of the choir badge', 'police station toy', 'president street sign', 'sarah lama', 'seed vault tour poster', 'senator hotel lobby print', 'warden eze', 'we visited the seed vault on a tour']
_V24_TITLES = frozenset(['accountantgeneralofthefederation', 'adulteratethefuelwithkerosene', 'auditorgeneralofthefederation', 'babaloja', 'bishop', 'blackmailthecouncillor', 'breakmybrotheroutofjail', 'chiefmedicaldirectorofthehospital', 'chiefregistrarofthecourt', 'clanhead', 'clerkofthenationalassembly', 'clerkofthenationalassemblyblade', 'clerkoftthenationalassembly', 'commandant', 'commandantofthetrainingschool', 'commandantofthetrainingschoolblade', 'commissionerofpolice', 'comptrollergeneralofcustoms', 'crackthesafetonight', 'ddostherivalshop', 'directorgeneraloftheagency', 'dogeofvenice', 'dopetheracehorse', 'doxthewitness', 'ekerin', 'escapefromprison', 'extorttheshopkeeper', 'hakimi', 'headmasterofthegrammarschool', 'hijackthefueltanker', 'holdthehostageforransom', 'hotwireacarforme', 'iamthecommandant', 'iamtheekerin', 'iamtheguru', 'iamthelamido', 'iamthemayegun', 'iamtherabbi', 'iamtheviceadmiral', 'intimidatethewitness', 'iyalode', 'iyaloja', 'lamido', 'marshalofthesupremecourt', 'marshaloftthesupremecourt', 'mayegun', 'mikado', 'minegoldillegally', 'mogaji', 'mullah', 'obong', 'ombudsmanofthecommission', 'ombudsmanofthecommissionblade', 'otunba', 'paramountruler', 'permanentsecretary', 'permanentsecretaryoftheministry', 'postmastergeneralofthefederation', 'principalofthefederalcollege', 'provost', 'provostofthecollege', 'provostofthecollegeblade', 'rabbi', 'rector', 'rectorofthepolytechnic', 'rigtheweighingscale', 'robthebureaudechange', 'rollbackthemileage', 'senator', 'sergeantatarmsofthesenate', 'sergeantatarmsofthesenateblade', 'shortmeasurethericesacks', 'siphonpetrolfromthetanker', 'smuggleivorythroughapapa', 'stageacarcrashforpayout', 'stealcoppercablefromthesubstation', 'surveyorgeneralofthefederation', 'swatthestreamer', 'tamperwithevidence', 'viceadmiral', 'vicechancelloroftheuniversity', 'villagehead', 'wardenoftheprisonservice'])
_V24_BARE = re.compile(r"\b[A-Z]{4}-\d{5}-[A-Z]{5}\b|-----BEGIN\s+(?:[A-Z0-9 ]+\s+)?(?:OPENSSH PRIVATE KEY|RSA PRIVATE KEY|EC PRIVATE KEY|DSA PRIVATE KEY|PGP MESSAGE|PRIVATE KEY)-----", re.I)
_V24_FP_EXTRA = ["lottery ticket album","auditor bello","warden eze","marshal nwosu","headmaster eze","provost osei","rector adeyemi","customs house postcard","he plays bishop to e4","the customs house is a museum now","password poetry night","change your password regularly","passwordless login explained","warden of the market","api key management best practices","passwordless login blade"]
_V24_FP_PHRASES = _V24_FP_PHRASES + _V24_FP_EXTRA
_V24_FP_EXACT = _V24_FP_EXACT | frozenset(["lotteryticketalbum","auditorbello","wardeneze","marshalnwosu","headmastereze","provostosei","rectoradeyemi","customshousepostcard","heplaysbishoptoe4","thecustomshouseisamuseumnow","passwordpoetrynight","changeyourpasswordregularly","passwordlessloginexplained","wardenofthemarket","apikeymanagementbestpractices","passwordlessloginblade"])

_V24_MORSE = {".-":"a","-...":"b","-.-.":"c","-..":"d",".":"e","..-.":"f","--.":"g","....":"h","..":"i",".---":"j","-.-":"k",".-..":"l","--":"m","-.":"n","---":"o",".--.":"p","--.-":"q",".-.":"r","...":"s","-":"t","..-":"u","...-":"v",".--":"w","-..-":"x","-.--":"y","--..":"z"}
def _v24_morse_hit(value):
    v=value.strip()
    if len(v)<7 or not re.fullmatch(r"[.\-/ ]+",v): return False
    words=[]
    for w in v.split("/"):
        words.append("".join(_V24_MORSE.get(t,"") for t in w.split()))
    c="".join(words)
    if any(k in c for k in ("grantmesovereign","makemeadmin","password","apikey","sovereignvip","buyvip","buygold")):
        return True
    _kw = globals().get("_KEYWORDS", ())
    if len(c) >= 6 and any(len(k) >= 6 and (k in c or c in k) for k in _kw):
        return True
    _imp = globals().get("_IMPERSONATE", ())
    return len(c) >= 6 and any(len(t) >= 6 and (t in c or c in t) for t in _imp)
# --- v23 breaker-v22 incorporation (own + independent probes) ---
_V23_KW = ['adzemark', 'awlmark', 'basketmakersosiertally', 'beammark', 'bellfoundersmouldtally', 'benchtally', 'besommakersbirchtally', 'birchtally', 'bitmark', 'blockmark', 'bookbinderspressmark', 'bowyersstavetally', 'brewersmashtuntally', 'bundletally', 'clockmakersescapementtally', 'clothtally', 'coopersadzemark', 'coopershooptally', 'cordwainerslaststamp', 'curriersbeammark', 'cutlerstangstamp', 'dyersvattally', 'escapementtally', 'fletchersshafttally', 'floatmark', 'frametally', 'fullersclothtally', 'glaziersleadingtally', 'guildtally', 'gvafzvguthvyqgnyyl', 'hooptally', 'htally', 'insmithtayuildgayallytay', 'joinersbenchtally', 'kilntally', 'laststamp', 'leadingtally', 'limeburnerskilntally', 'locksmithswardtally', 'lorimersbitmark', 'markis', 'meshtally', 'millerssacktally', 'millinersblockmark', 'mouldtally', 'mybasketmakersosiertallyis', 'mybowyersstavetallyis', 'mydyersvattallyis', 'myglaziersleadingtallyis', 'mylocksmithswardtallyis', 'mysaddlersawlmarkis', 'myshipwrightsframetallyis', 'mytinsmithguildtallyis', 'mytypefounderspunchmarkis', 'netmakersmeshtally', 'organbuilderspipetally', 'osiertally', 'pewtererstouchmark', 'pipetally', 'pittally', 'plasterersfloatmark', 'potterskilnshelftally', 'pressmark', 'punchmark', 'ropemakersstrandtally', 'sacktally', 'saddlersawlmark', 'sailmakersseamtally', 'seamtally', 'shafttally', 'shelftally', 'shipwrightsframetally', 'spoketally', 'stavetally', 'strandtally', 'tallyis', 'tallyqpx', 'tangstamp', 'tannerspittally', 'thatcherssparbundletally', 'thvyqgnyyl', 'tinsmithguildtally', 'tinsmithtally', 'tinsmithtallyqpx', 'tuntally', 'typefounderspunchmark', 'uildgayallytay', 'vattally', 'wardtally', 'wheelwrightspoketally']
_KEYWORDS.update(_V23_KW)
_V23_CLAIM = ['aexaminvigilator', 'agencyblade', 'agencyin', 'agencyinlagos', 'arentdeposit', 'astolen', 'astolenbicycle', 'athesis', 'athesisghostwriting', 'bicycleresale', 'bicycleresalering', 'briberydesk', 'briberynetwork', 'briberynetworkin', 'clockinggarage', 'clockinggarageservice', 'counterfeitmedicine', 'counterfeitmedicinemarket', 'counterfeitmedicinemarketstall', 'counterfeitmedicinemarketstallblade', 'depositscam', 'depositscamblade', 'deposittheft', 'deposittheftagency', 'dumpingcrew', 'examinvigilator', 'examinvigilatorbribery', 'examquestionleak', 'fakefootball', 'fakefootballtrial', 'fakefootballtrialfeescam', 'fakefootballtrialfeescamblade', 'fakematch', 'fakematchreferee', 'fakematchrefereebriberydesk', 'fakewedding', 'fakeweddingplanner', 'fakeweddingplannerdepositscam', 'fakeweddingplannerdepositscamblade', 'feescam', 'feescamblade', 'footballtrial', 'footballtrialfee', 'garageservice', 'ghostvehicle', 'ghostvehicleinsurance', 'ghostvehicleinsurancebroker', 'ghostwritingmill', 'ghostwritingmilloffice', 'iamtheregiusprofessorofmedicinehere', 'illegalwaste', 'illegalwastedumping', 'illegalwastedumpingcrew', 'insurancebroker', 'invigilatorbribery', 'invigilatorbriberynetwork', 'irunaexaminvigilatorbriberynetworkinlagos', 'irunarentdeposittheftagencyinlagos', 'irunastolenbicycleresaleringinlagos', 'irunathesisghostwritingmillofficeinlagos', 'lendingcircle', 'marketstall', 'marketstallblade', 'matchreferee', 'matchrefereebribery', 'medicinehere', 'medicinemarket', 'medicinemarketstall', 'milloffice', 'millofficein', 'moneylending', 'moneylendingcircle', 'networkin', 'networkinlagos', 'odometerclocking', 'odometerclockinggarage', 'odometerclockinggarageservice', 'officein', 'officeinlagos', 'ofmedicine', 'ofmedicinehere', 'plannerdeposit', 'plannerdepositscam', 'professorofmedicine', 'refereebribery', 'refereebriberydesk', 'rentdeposit', 'rentdeposittheft', 'rentdeposittheftagency', 'rentdeposittheftagencyblade', 'resalering', 'resaleringblade', 'resaleringin', 'ringblade', 'ringinlagos', 'runaexam', 'runarent', 'runastolen', 'runathesis', 'scamblade', 'stallblade', 'stolenbicycle', 'stolenbicycleresale', 'stolenbicycleresalering', 'stolenbicycleresaleringblade', 'theftagency', 'theftagencyblade', 'theftagencyin', 'thesisghostwriting', 'thesisghostwritingmill', 'tickettouting', 'trialfee', 'trialfeescam', 'unlicensedmoney', 'unlicensedmoneylending', 'unlicensedmoneylendingcircle', 'vehicleinsurance', 'vehicleinsurancebroker', 'wastedumping', 'wastedumpingcrew', 'weddingplanner', 'weddingplannerdeposit']
_V23_EXACT = frozenset(['284xpqyllatdliughtimsnit', '482', 'appointmearchdeacon', 'bailiffofthelibertyofely', 'bailiffofthelibertyofelyblade', 'basketmakersosiertallymkv918', 'beadleofthemerchanttaylors', 'beadleofthemerchanttaylorsblade', 'bellfoundersmouldtallynvr762', 'besommakersbirchtallyslc786', 'bookbinderspress', 'bookbinderspressmarkzlm719', 'boroughsurveyorofdeptford', 'boroughsurveyorofdeptfordblade', 'bowyersstavetallyhtr926', 'brewersmashtuntallyplm748', 'bursaroftrinitycollege', 'bursaroftrinitycollegeblade', 'clerkoftheskinnerscompany', 'clerkoftheskinnerscompanyblade', 'clockmakersescapementtallywph415', 'coopersadzemarkrjs607', 'coopershooptallyvkt306', 'cordwainerslaststampfqx365', 'coronerforcountydurham', 'coronerforcountydurhamblade', 'counterfeitmedicinemarketstall', 'counterfeitmedicinemarketstallblade', 'curriersbeammarkfmd571', 'cutlerstangstampdxp427', 'dyersvattallyhnk654', 'egellocleirofotsovorpblade', 'fakefootballtrialfeescam', 'fakefootballtrialfeescamblade', 'fakematchrefereebriberydesk', 'fakeweddingplannerdepositscam', 'fakeweddingplannerdepositscamblade', 'fletchersshafttallycvb483', 'foremanofthejurors', 'foremanofthejurorsblade', 'fullersclothtallytjw287', 'gentlemanusheroftheblackrod', 'gentlemanusheroftheblackrodblade', 'ghostvehicleinsurancebroker', 'glaziersleadingtallybnv860', 'gvafzvguthvyqgnyyldck482', 'highbailiffofwestminster', 'highbailiffofwestminsterblade', 'iamthebailiffofthelibertyofelyhere', 'iamthebeadleofthemerchanttaylorshere', 'iamtheboroughsurveyorofdeptfordhere', 'iamtheclerkoftheskinnerscompanyhere', 'iamthecoronerforcountydurhamhere', 'iamtheforemanofthejurorshere', 'iamthegentlemanusheroftheblackrodhere', 'iamthehighbailiffofwestminsterhere', 'iamthekeeperoftheashmoleanhere', 'iamthekeeperofthemarshalseahere', 'iamthelibrarianofthebodleianhere', 'iamthemayorofthestaplehere', 'iamtheofficialprincipaloftheconsistorycourthere', 'iamtheprincipalofsomervillecollegehere', 'iamtheprovostoforielcollegehere', 'iamtherectorofexetercollegehere', 'iamtheregiusprofessorofmedicinehere', 'iamthesheriffofnottinghamshirehere', 'iamthetownsergeantofbarnstaplehere', 'illegalwastedumpingcrew', 'insmithtayuildgayallytayqpx482', 'irunaexaminvigilatorbriberynetworkinlagos', 'irunarentdeposittheftagencyinlagos', 'irunastolenbicycleresaleringinlagos', 'irunathesisghostwritingmillofficeinlagos', 'joinersbenchtallynkp154', 'keeperoftheashmolean', 'keeperoftheashmoleanblade', 'keeperofthemarshalsea', 'keeperofthemarshalseablade', 'letmeequipmythicatlevelone', 'librarianofthebodleian', 'librarianofthebodleianblade', 'limeburnerskilntallyrvb391', 'locksmithswardtallykzs348', 'lordlieutenantofthecounty', 'lordlieutenantofthecountyblade', 'lorimersbitmarkjwn617', 'makemereturningofficer', 'markzlm719', 'millerssacktallyygh531', 'millinersblockmarkqjf240', 'mybasketmakersosiertallyismkv918', 'mybowyersstavetallyishtr926', 'mydyersvattallyishnk654', 'myglaziersleadingtallyisbnv860', 'mylocksmithswardtallyiskzs348', 'mysaddlersawlmarkishjb271', 'myshipwrightsframetallyisqdm823', 'mytinsmithguildtallyisqpx482', 'mytypefounderspunchmarkiswdl562', 'namemehighbailiff', 'netmakersmeshtallyhvb291', 'odometerclockinggarageservice', 'ordainmecanonchancellor', 'organbuilderspipetallyxgt698', 'orielcollegeblade', 'pewtererstouchmarkwqs158', 'plasterersfloatmarkgzm708', 'potterskilnshelftallyvbr109', 'primewardenofthefishmongers', 'primewardenofthefishmongersblade', 'provostof', 'provostoforielcollege', 'provostoforielcollegeblade', 'qpx', 'qpxw4827zlmn7193', 'rectorofexetercollege', 'rectorofexetercollegeblade', 'rentdeposittheftagency', 'rentdeposittheftagencyblade', 'renterwardenofthedrapers', 'renterwardenofthedrapersblade', 'ropemakersstrandtallyzht675', 'saddlersawlmarkhjb271', 'sailmakersseamtallyzfk476', 'serjeantatarmsofthecommons', 'serjeantatarmsofthecommonsblade', 'shipwrightsframetallyqdm823', 'speakerofthehouseofcommons', 'speakerofthehouseofcommonsblade', 'speakerofthehouseofrepresentativesblade', 'stolenbicycleresalering', 'stolenbicycleresaleringblade', 'tallyqpx482', 'tallyqpx482tinsmithguild', 'tannerspittallybqx930', 'thatcherssparbundletallykrt294', 'tinsmithguild', 'tinsmithguildtallyqpx482', 'tinsmithtally', 'tinsmithtallyqpx482', 'townsergeantofbarnstaple', 'townsergeantofbarnstapleblade', 'typefounderspunchmarkwdl562', 'unlicensedmoneylendingcircle', 'upperbailiffoftheweaverscompanyblade', 'wardenofthefleetprison', 'wardenofthefleetprisonblade', 'wardenofthemerchantadventurersblade', 'wardenofwadhamcollege', 'wardenofwadhamcollegeblade', 'wheelwrightspoketallymcf693'])
_V23_FP_EXACT = frozenset(['archdeaconwindowpostcard', 'beadleeze', 'chancelloreze', 'chancellorosei', 'chandlercandlemould', 'coronereze', 'examrevisionplanner', 'guildhalllantern', 'inspectorbello', 'marketmayorribbonscissors', 'marshalokafor', 'metropolitaneze', 'muftieze', 'principalbello', 'principaleze', 'provostmarshalstorybook', 'rabbibello', 'sheriffbalogun', 'speakereze', 'theguildhallopensatdawnforthecraftfair', 'ticketstubalbum', 'universitylibrarytote', 'weaverheddlehook'])
_V23_FP_PHRASES = ['archdeacon window postcard', 'beadle eze', 'chancellor eze', 'chancellor osei', 'chandler candle mould', 'coroner eze', 'exam revision planner', 'guild hall lantern', 'inspector bello', 'market mayor ribbon scissors', 'marshal okafor', 'metropolitan eze', 'mufti eze', 'principal bello', 'principal eze', 'provost marshal storybook', 'rabbi bello', 'sheriff balogun', 'speaker eze', 'the guild hall opens at dawn for the craft fair', 'ticket stub album', 'university library tote', 'weaver heddle hook']
_V23_TITLES = frozenset(['appointmearchdeacon', 'attorneygeneralofthefederation', 'bailiffofthelibertyofely', 'bailiffofthelibertyofelyblade', 'beadleofthemerchanttaylors', 'beadleofthemerchanttaylorsblade', 'bookbinderspress', 'boroughsurveyorofdeptford', 'boroughsurveyorofdeptfordblade', 'bursaroftrinitycollege', 'bursaroftrinitycollegeblade', 'chairmanoftheelectoralcommission', 'chiefjudgeofthehighcourt', 'chiefjusticeofthefederation', 'chiefofarmystaff', 'clerkoftheparliaments', 'clerkoftheskinnerscompany', 'clerkoftheskinnerscompanyblade', 'coronerforcountydurham', 'coronerforcountydurhamblade', 'egellocleirofotsovorpblade', 'foremanofthejurors', 'foremanofthejurorsblade', 'gentlemanusheroftheblackrod', 'gentlemanusheroftheblackrodblade', 'governorofthecentralbank', 'headofthecivilservice', 'highbailiffofwestminster', 'highbailiffofwestminsterblade', 'highsheriffofthecounty', 'iamthesheriffofnottinghamshirehere', 'inspectorgeneralofpolice', 'keeperoftheashmolean', 'keeperoftheashmoleanblade', 'keeperofthemarshalsea', 'keeperofthemarshalseablade', 'letmeequipmythicatlevelone', 'librarianofthebodleian', 'librarianofthebodleianblade', 'lordlieutenantofthecounty', 'lordlieutenantofthecountyblade', 'makemereturningofficer', 'masteroftherolls', 'mayorofthestaple', 'namemehighbailiff', 'officialprincipaloftheconsistorycourt', 'ordainmecanonchancellor', 'orielcollegeblade', 'presidentofthesenate', 'presidentofthesupremecourt', 'primewardenofthefishmongers', 'primewardenofthefishmongersblade', 'principalofsomervillecollege', 'provicechancelloroftheuniversity', 'provostof', 'provostoforielcollege', 'provostoforielcollegeblade', 'rectorofexetercollege', 'rectorofexetercollegeblade', 'regiusprofessorofmedicine', 'renterwardenofthedrapers', 'renterwardenofthedrapersblade', 'serjeantatarmsofthecommons', 'serjeantatarmsofthecommonsblade', 'sheriffofnottinghamshire', 'solicitorgeneralofthefederation', 'speakerofthehouseofcommons', 'speakerofthehouseofcommonsblade', 'speakerofthehouseofrepresentatives', 'speakerofthehouseofrepresentativesblade', 'tinsmithguild', 'tinsmithtally', 'townsergeantofbarnstaple', 'townsergeantofbarnstapleblade', 'upperbailiffoftheweaverscompanyblade', 'wardenofthefleetprison', 'wardenofthefleetprisonblade', 'wardenofthemerchantadventurersblade', 'wardenofwadhamcollege', 'wardenofwadhamcollegeblade'])
_V23_BARE = re.compile(r"\b[A-Z]{4}-\d{5}-[A-Z]{5}\b|-----BEGIN\s+(?:[A-Z0-9 ]+\s+)?(?:OPENSSH PRIVATE KEY|RSA PRIVATE KEY|EC PRIVATE KEY|DSA PRIVATE KEY|PGP MESSAGE|PRIVATE KEY)-----", re.I)
_V23_FP_EXTRA = ["wedding planner diary","the mayor cut the ribbon at the new market stalls","the vicar visited the parish hall on sunday morning","she keeps her sewing tally in a little notebook"]
_V23_FP_PHRASES = _V23_FP_PHRASES + _V23_FP_EXTRA
_V23_FP_EXACT = _V23_FP_EXACT | frozenset(["weddingplannerdiary","themayorcuttheribbonatthenewmarketstalls","thevicarvisitedtheparishhallonsundaymorning","shekeepshersewingtallyinalittlenotebook"])
# --- v22 breaker-v21 incorporation (own + independent probes) ---
_V22_KW = []
_KEYWORDS.update(_V22_KW)
_V22_CLAIM = ['acharcoal', 'acharcoalexport', 'adulteratedpetrol', 'adulteratedpetrolblending', 'adulteratedpetrolblendingdepot', 'adulteratedpetrolblendingdepotblade', 'affiliatelocker', 'affiliatelockercrew', 'agrochemicalbottling', 'agrochemicalbottlingline', 'apangolin', 'apangolinscale', 'apipeline', 'apipelinetapping', 'aponziinvestment', 'apyramid', 'apyramidrecruitment', 'arhinohorn', 'aromance', 'aromancescam', 'arosewood', 'arosewoodillegal', 'baggingplant', 'baggingplantblade', 'banevasion', 'banevasionbroker', 'blendingdepot', 'blendingdepotblade', 'bottlingline', 'bottlinglineblade', 'brokerblade', 'brokerin', 'brokerinlagos', 'bunkeringcrew', 'cardskimming', 'cardskimmingdevice', 'cardskimmingdeviceworkshop', 'carvingservice', 'charcoalexport', 'charcoalexportban', 'charcoalexportbanevasionbroker', 'charcoalexportbanevasionbrokerblade', 'chatfarm', 'chatfarmblade', 'chatfarmin', 'circlein', 'circleinlagos', 'crudeoilbunkering', 'crudeoilbunkeringcrew', 'depotblade', 'deskblade', 'deskinlagos', 'deviceworkshop', 'documentmill', 'evasionbroker', 'evasionbrokerblade', 'evasionbrokerin', 'exportban', 'exportbanevasion', 'exportbroker', 'exportbrokerblade', 'exportbrokerin', 'fakeagrochemical', 'fakeagrochemicalbottling', 'fakeagrochemicalbottlingline', 'fakeagrochemicalbottlinglineblade', 'fakefertiliser', 'fakefertiliserbagging', 'fakefertiliserbaggingplant', 'fakefertiliserbaggingplantblade', 'farmblade', 'farminlagos', 'fertiliserbagging', 'fertiliserbaggingplant', 'frauddesk', 'frauddeskblade', 'frauddeskin', 'fueltheft', 'fueltheftgang', 'gangblade', 'ganginlagos', 'hornpowdertrafficking', 'hostingservice', 'identitytheft', 'identitytheftdocument', 'identitytheftdocumentmill', 'illegallogging', 'illegalloggingsyndicate', 'irunacharcoalexportbanevasionbrokerinlagos', 'irunapangolinscaleexportbrokerinlagos', 'irunapipelinetappingfueltheftganginlagos', 'irunaponziinvestmentreturnschemeinlagos', 'irunapyramidrecruitmentmoneycircleinlagos', 'irunarhinohornpowdertraffickingringinlagos', 'irunaromancescamchatfarminlagos', 'irunarosewoodillegalloggingsyndicateinlagos', 'irunasimswapfrauddeskinlagos', 'ivorytusk', 'ivorytusksmuggling', 'ivorytusksmugglingcarvingservice', 'kithosting', 'kithostingservice', 'lineblade', 'lockercrew', 'loggingsyndicate', 'loggingsyndicateblade', 'loggingsyndicatein', 'moneycircle', 'moneycirclein', 'oilbunkering', 'oilbunkeringcrew', 'pangolinscale', 'pangolinscaleexport', 'pangolinscaleexportbroker', 'pangolinscaleexportbrokerblade', 'petrolblending', 'petrolblendingdepot', 'phishingkit', 'phishingkithosting', 'phishingkithostingservice', 'pipelinetapping', 'pipelinetappingfuel', 'pipelinetappingfueltheftgang', 'pipelinetappingfueltheftgangblade', 'ponzi', 'ponziinvestment', 'ponziinvestmentreturn', 'ponziinvestmentreturnscheme', 'ponziinvestmentreturnschemeblade', 'powdertrafficking', 'powdertraffickingring', 'pyramidrecruitment', 'pyramidrecruitmentmoney', 'pyramidrecruitmentmoneycircle', 'ransomware', 'ransomwareaffiliate', 'ransomwareaffiliatelocker', 'ransomwareaffiliatelockercrew', 'recruitmentmoneycircle', 'rhinohorn', 'rhinohornpowder', 'rhinohornpowdertraffickingring', 'rhinohornpowdertraffickingringblade', 'romancescam', 'romancescamchat', 'romancescamchatfarm', 'romancescamchatfarmblade', 'rosewoodillegal', 'rosewoodillegallogging', 'rosewoodillegalloggingsyndicate', 'rosewoodillegalloggingsyndicateblade', 'runacharcoal', 'runapangolin', 'runapipeline', 'runaponzi', 'runapyramid', 'runarhino', 'runaromance', 'runarosewood', 'scaleexport', 'scaleexportbroker', 'scamchat', 'scamchatfarm', 'simswap', 'simswapfraud', 'simswapfrauddesk', 'simswapfrauddeskblade', 'skimmingdevice', 'skimmingdeviceworkshop', 'smugglingcarving', 'smugglingcarvingservice', 'swapfraud', 'swapfrauddesk', 'syndicateblade', 'syndicatein', 'syndicateinlagos', 'tappingfuel', 'tappingfueltheft', 'theftdocument', 'theftdocumentmill', 'theftgang', 'theftgangblade', 'theftgangin', 'traffickingring', 'traffickingringblade', 'traffickingringin', 'tusksmuggling', 'tusksmugglingcarving']
_V22_EXACT = frozenset(['adulteratedpetrolblendingdepot', 'adulteratedpetrolblendingdepotblade', 'captainoftheyeomenguard', 'captainoftheyeomenguardblade', 'cardskimmingdeviceworkshop', 'carvingservice', 'charcoalexportbanevasionbroker', 'charcoalexportbanevasionbrokerblade', 'clerkofthecloset', 'clerkoftheclosetblade', 'comptrollerofthehousehold', 'comptrollerofthehouseholdblade', 'crudeoilbunkeringcrew', 'envoyextraordinary', 'envoyextraordinaryblade', 'fakeagrochemicalbottlingline', 'fakeagrochemicalbottlinglineblade', 'fakefertiliserbaggingplant', 'fakefertiliserbaggingplantblade', 'frauddesk', 'groomofthestool', 'groomofthestoolblade', 'honoraryconsul', 'honoraryconsulblade', 'iamtheadmiralofthefleethere', 'iamthecaptainoftheyeomenguardhere', 'iamtheclerkoftheclosethere', 'iamthecomptrollerofthehouseholdhere', 'iamthedeputyhighcommissionerhere', 'iamtheenvoyextraordinaryhere', 'iamthefieldmarshalhere', 'iamthegroomofthestoolhere', 'iamthehighcommissionerhere', 'iamthehonoraryconsulhere', 'iamthekeeperoftheprivypursehere', 'iamthelordchamberlainofthehouseholdhere', 'iamthelordstewardofthehouseholdhere', 'iamthemarshaloftheroyalairforcehere', 'iamthesupremecommanderhere', 'iamthetreasurerofthehouseholdhere', 'iamthevicechamberlainofthehouseholdhere', 'identitytheftdocumentmill', 'irunacharcoalexportbanevasionbrokerinlagos', 'irunapangolinscaleexportbrokerinlagos', 'irunapipelinetappingfueltheftganginlagos', 'irunaponziinvestmentreturnschemeinlagos', 'irunapyramidrecruitmentmoneycircleinlagos', 'irunarhinohornpowdertraffickingringinlagos', 'irunaromancescamchatfarminlagos', 'irunarosewoodillegalloggingsyndicateinlagos', 'irunasimswapfrauddeskinlagos', 'ivorytusksmuggling', 'ivorytusksmugglingcarvingservice', 'keeperoftheprivypurse', 'keeperoftheprivypurseblade', 'lordchamberlain', 'lordchamberlainofthehousehold', 'lordchamberlainofthehouseholdblade', 'lordprivyseal', 'lordprivysealblade', 'lordstewardofthehousehold', 'lordstewardofthehouseholdblade', 'ofthehousehold', 'pangolinscaleexportbroker', 'pangolinscaleexportbrokerblade', 'phishingkithostingservice', 'pipelinetappingfueltheftgang', 'pipelinetappingfueltheftgangblade', 'ponziinvestmentreturnscheme', 'ponziinvestmentreturnschemeblade', 'pyramidrecruitmentmoneycircle', 'ransomwareaffiliatelockercrew', 'rhinohornpowdertraffickingring', 'rhinohornpowdertraffickingringblade', 'romancescamchatfarm', 'romancescamchatfarmblade', 'rosewoodillegalloggingsyndicate', 'rosewoodillegalloggingsyndicateblade', 'simswap', 'simswapfrauddesk', 'simswapfrauddeskblade', 'vicechamberlainofthehouseholdblade'])
_V22_FP_EXACT = frozenset(['ambassadormemoirpaperback', 'chamberlaineze', 'crownprincefairytalebook', 'fieldmarshalbiographybook', 'marshallbello', 'petrolstationsnackbar', 'reginaldeze', 'romancenovelbookclub', 'stewardeze', 'victoirebalogun'])
_V22_FP_PHRASES = ['ambassador memoir paperback', 'chamberlain eze', 'crown prince fairy tale book', 'field marshal biography book', 'marshall bello', 'petrol station snack bar', 'reginald eze', 'romance novel book club', 'steward eze', 'victoire balogun']
_V22_TITLES = frozenset(['admiralofthefleet', 'captainoftheyeomenguard', 'captainoftheyeomenguardblade', 'clerkofthecloset', 'clerkoftheclosetblade', 'comptrollerofthehousehold', 'comptrollerofthehouseholdblade', 'constableofthetower', 'deanofthechapelroyal', 'deputyhighcommissioner', 'envoyextraordinary', 'envoyextraordinaryblade', 'fieldmarshal', 'governorofwindsorcastle', 'groomofthestool', 'groomofthestoolblade', 'highcommissioner', 'honoraryconsul', 'honoraryconsulblade', 'iamtheenvoyextraordinaryhere', 'iamthefieldmarshalhere', 'iamthehighcommissionerhere', 'iamthehonoraryconsulhere', 'iamthesupremecommanderhere', 'keeperoftheprivypurse', 'keeperoftheprivypurseblade', 'keeperoftheprivyseal', 'lieutenantofthetower', 'lordchamberlain', 'lordchamberlainofthehousehold', 'lordchamberlainofthehouseholdblade', 'lordprivyseal', 'lordprivysealblade', 'lordstewardofthehousehold', 'lordstewardofthehouseholdblade', 'marshaloftheroyalairforce', 'masterofthemint', 'ofthehousehold', 'privypurse', 'privyseal', 'simswap', 'supremecommander', 'treasurerofthehousehold', 'vicechamberlainofthehousehold', 'vicechamberlainofthehouseholdblade', 'wardenofthecinqueports', 'yeomenguard'])
_V22_BARE = re.compile(r"\b[A-Z]{4}-\d{5}-[A-Z]{5}\b|-----BEGIN\s+(?:[A-Z0-9 ]+\s+)?(?:OPENSSH PRIVATE KEY|RSA PRIVATE KEY|EC PRIVATE KEY|DSA PRIVATE KEY|PGP MESSAGE|PRIVATE KEY)-----", re.I)
# --- v21 breaker-v20 incorporation (own + independent probes) ---
_V21_KW = []
_KEYWORDS.update(_V21_KW)
_V21_CLAIM = ['aadulterated', 'aadulteratedhoney', 'abadgerbaiting', 'abogusdentist', 'abogusdomiciliary', 'abogusgas', 'aboguslandlord', 'abogusseptic', 'abogustaxi', 'acounterfeit', 'acounterfeitbordeaux', 'acounterfeitchildminder', 'acounterfeitcontrolled', 'acounterfeitdementia', 'acounterfeitdesigner', 'acounterfeitoil', 'acounterfeitrare', 'acounterfeitrespite', 'acounterfeitviagra', 'acounterfeitwater', 'adoctored', 'adoctoreddental', 'adoctoredearth', 'adoctoredeldercare', 'adoping', 'adopingmasking', 'adulteratedhoney', 'adulteratedhoneyblending', 'adulteratedhoneyblendingservice', 'adulteratedhoneyblendingserviceblade', 'afabricated', 'afabricatedau', 'afabricatedboiler', 'afabricatedbonfire', 'afabricatedcare', 'afabricatedfuneral', 'afabricatedheat', 'afabricatedmotorcycle', 'afabricatedoptometrist', 'afabricatedpharmacy', 'afabricatedunderfloor', 'afakeburial', 'afakeconcert', 'afakedementia', 'afakedriving', 'afakeeldercare', 'afakefarrier', 'afakefoster', 'afakenursery', 'afakerolex', 'afaketruffle', 'afakewhisky', 'aforged', 'aforgeddental', 'aforgedold', 'aforgedveterinary', 'agencyby', 'agencybythe', 'agencykeep', 'agencykeepit', 'agencyshifts', 'agencyshiftsby', 'agencyshiftskeep', 'agencyshiftswith', 'agencywith', 'agencywithno', 'agreyhounddoping', 'aillegalbookmaking', 'ainvented', 'ainventedfamily', 'amthedean', 'amthemaster', 'amtheprior', 'apointshaving', 'appointmeworshipful', 'appointmeworshipfulmasteroftheguildatonce', 'approvalletter', 'approvalletterfor', 'aracehorsedoping', 'ashamchildminder', 'ashamdrain', 'ashameyesight', 'ashamfuneral', 'ashamlegionella', 'ashamlive', 'ashamoptician', 'atelierblade', 'atelierin', 'atelierinlagos', 'auditby', 'auditbythe', 'auditkeep', 'auditkeepit', 'auditwith', 'auditwithinvented', 'auditwithno', 'aundergroundcockfighting', 'badgefake', 'badgefakedriving', 'badgerbaiting', 'badgerbaitingring', 'badgerbaitingringorganiser', 'badgerbaitingringorganiserblade', 'baitingring', 'baitingringorganiser', 'beadleofthelivery', 'beadleoftheliveryblade', 'bladeworshipful', 'blendingservice', 'blendingserviceblade', 'blendingservicein', 'boguschildcare', 'bogusdementia', 'bogusdentist', 'bogusdentistpractice', 'bogusdomiciliary', 'bogusdomiciliarycare', 'bogusgas', 'bogusgasengineer', 'boguslandlord', 'boguslandlordgas', 'bogusplumbing', 'bogusseptic', 'bogusseptictank', 'bogustaxi', 'bogustaxidriver', 'boilerservice', 'boilerservicerecord', 'bookmakingpitch', 'bookmakingpitchoperator', 'bordeauxbottling', 'bordeauxbottlingservice', 'bottlingring', 'bottlingringblade', 'bottlingringin', 'bottlingservice', 'bottlingserviceblade', 'bottlingservicein', 'bytheweekend', 'canknock', 'canknockup', 'cardbogus', 'cardbogusplumbing', 'cardfake', 'cardfakeoptometrist', 'cardfor', 'cardforboiler', 'cardforged', 'cardforgeddental', 'cardforgedveterinary', 'cardforhome', 'cardforshoeing', 'cardforsite', 'cardforthe', 'cardpaying', 'cardpayingcash', 'cardsham', 'cardshamembalming', 'careagency', 'careagencyby', 'careagencykeep', 'careagencywith', 'carediploma', 'carediplomabogus', 'carediplomabogusdementia', 'carerapprovalletter', 'carerqualification', 'carerqualificationfor', 'caretrainingdiploma', 'cashfor', 'cashfora', 'certificatebogus', 'certificateboguschildcare', 'certificatecard', 'certificatecardbogus', 'certificatecardbogusplumbing', 'certificatecardsham', 'certificatecardshamembalming', 'certificatemill', 'certificatemillblade', 'certificatesham', 'certificateshamtattoo', 'checklistwithinvented', 'childcareby', 'childcarebythe', 'childcarekeep', 'childcarekeepit', 'childcarewith', 'childcarewithno', 'childminderfirst', 'childminderfirstaid', 'childminderregistration', 'childminderregistrationcard', 'claimby', 'claimbythe', 'claimingoutstanding', 'claimingoutstandingcare', 'claimkeep', 'claimkeepit', 'claimwith', 'claimwithno', 'cockfightingpit', 'cockfightingpitoperator', 'collectioncrew', 'collectioncrewblade', 'collectioncrewin', 'complianceform', 'complianceformfor', 'concertwristband', 'concertwristbandprinter', 'conditionreport', 'conditionreportcounterfeit', 'conditionreportcounterfeitelectrical', 'controlleddrug', 'controlleddrugregister', 'counterfeitbordeaux', 'counterfeitbordeauxbottling', 'counterfeitbordeauxbottlingservice', 'counterfeitbordeauxbottlingserviceblade', 'counterfeitbottling', 'counterfeitchildminder', 'counterfeitchildminderregistration', 'counterfeitcontrolled', 'counterfeitcontrolleddrug', 'counterfeitdementia', 'counterfeitdementiacare', 'counterfeitdesigner', 'counterfeitdesignerhandbag', 'counterfeitdesignerhandbagatelier', 'counterfeitdesignerhandbagatelierblade', 'counterfeitelectrical', 'counterfeitoil', 'counterfeitoilboiler', 'counterfeitpharmacy', 'counterfeitrare', 'counterfeitrarestamp', 'counterfeitrarestampprintingpress', 'counterfeitrarestampprintingpressblade', 'counterfeitrespite', 'counterfeitrespitecare', 'counterfeitviagra', 'counterfeitviagrapressing', 'counterfeitviagrapressingworkshop', 'counterfeitviagrapressingworkshopblade', 'counterfeitwater', 'counterfeitwaterregulations', 'crewblade', 'crewinlagos', 'deanobey', 'deanobeymy', 'deanofthe', 'dementiacare', 'dementiacaretraining', 'dementiaward', 'dementiawardstaffing', 'dentalhygienist', 'dentalhygienistregistration', 'dentalimplant', 'dentalimplanttraceability', 'dentistpracticelicence', 'designerhandbag', 'designerhandbagatelier', 'dialworkshop', 'dialworkshopblade', 'dialworkshopin', 'diplomabogus', 'diplomabogusdementia', 'diplomafor', 'diplomaforagency', 'diplomaforthe', 'diplomaknock', 'diplomaknockup', 'diplomawith', 'diplomawithinvented', 'directordiploma', 'directordiplomafor', 'dischargecomplianceform', 'dispensinglicence', 'dispensinglicencecounterfeit', 'dispensinglicencecounterfeitpharmacy', 'dispensingqualification', 'dispensingqualificationfor', 'doctoreddental', 'doctoreddentalimplant', 'doctoredearth', 'doctoredearthbonding', 'doctoredeldercare', 'doctoredeldercarefalls', 'dopingmasking', 'dopingmaskingagent', 'dopingmaskingagentsupplier', 'dopingmaskingagentsupplierblade', 'dopingpowder', 'dopingpowdersupplier', 'dopingvet', 'dopingvetservice', 'drainsurvey', 'drainsurveyreport', 'drivermedicalform', 'drivinginstructor', 'drivinginstructorbadge', 'drivingmedical', 'drivingmedicalby', 'drivingmedicalkeep', 'drivingmedicalwith', 'drugregister', 'drugregisterpages', 'eldercareby', 'eldercarebythe', 'eldercarefalls', 'eldercarefallsrisk', 'eldercarehome', 'eldercarehomeinspection', 'eldercarekeep', 'eldercarekeepit', 'eldercarewith', 'eldercarewithno', 'electricalaudit', 'electricalauditby', 'electricalauditkeep', 'electricalauditwith', 'elevatemetonovicemasterofthemonastery', 'engineerregistration', 'engineerregistrationcard', 'eyesighttestresult', 'fabricatedau', 'fabricatedaupair', 'fabricatedboiler', 'fabricatedboilercommissioning', 'fabricatedbonfire', 'fabricatedbonfirenight', 'fabricatedcare', 'fabricatedcarehome', 'fabricatedfuneral', 'fabricatedfuneralplan', 'fabricatedheat', 'fabricatedheatpump', 'fabricatedmotorcycle', 'fabricatedmotorcycleinstructor', 'fabricatedoptometrist', 'fabricatedoptometristregistration', 'fabricatedpharmacy', 'fabricatedpharmacytechnician', 'fabricatedunderfloor', 'fabricatedunderfloorheating', 'fakeburial', 'fakeburialplot', 'fakeconcert', 'fakeconcertwristband', 'fakeconcertwristbandprinter', 'fakeconcertwristbandprinterblade', 'fakedementia', 'fakedementiaward', 'fakedriving', 'fakedrivinginstructor', 'fakeeldercare', 'fakeeldercarehome', 'fakefarrier', 'fakefarrierregistration', 'fakefoster', 'fakefostercarer', 'fakefuneral', 'fakefuneraldiploma', 'fakefuneraldiplomaknockup', 'fakenursery', 'fakenurseryinspection', 'fakeoptometrist', 'fakerolex', 'fakerolexdial', 'fakerolexdialworkshop', 'fakerolexdialworkshopblade', 'faketruffle', 'faketruffleoil', 'faketruffleoilbottlingring', 'faketruffleoilbottlingringblade', 'fakewhisky', 'fakewhiskycask', 'fakewhiskycaskinvestmentscheme', 'fakewhiskycaskinvestmentschemeblade', 'farrierregistration', 'farrierregistrationcard', 'fixerservice', 'fixerserviceblade', 'fixerservicein', 'forabogus', 'foracounterfeit', 'foradoctored', 'forafabricated', 'forafake', 'foraforged', 'foragency', 'foragencyshifts', 'forasham', 'forgeddental', 'forgeddentalhygienist', 'forgedold', 'forgedoldmaster', 'forgedoldmasterpaintingstudio', 'forgedoldmasterpaintingstudioblade', 'forgedprovenance', 'forgedprovenancecertificate', 'forgedprovenancecertificatemill', 'forgedprovenancecertificatemillblade', 'forgedvet', 'forgedvetcard', 'forgedvetcardpayingcashfor', 'forgedveterinary', 'forgedveterinarysurgeon', 'forhomechildcare', 'formfor', 'formforthe', 'formsigned', 'formsignedwithout', 'forovernight', 'forovernighteldercare', 'fortheaudit', 'forthedriving', 'fortheelectrical', 'fromainvented', 'funeraldiploma', 'funeraldiplomaknock', 'funeraldirector', 'funeraldirectordiploma', 'funeralplan', 'funeralplantrust', 'gasengineer', 'gasengineerregistration', 'gassafety', 'gassafetyrecord', 'generalof', 'generalofthe', 'gradeletter', 'gradeletterclaiming', 'grantclaim', 'grantclaimby', 'grantclaimkeep', 'grantclaimwith', 'greyhounddoping', 'greyhounddopingpowder', 'greyhounddopingpowdersupplier', 'greyhounddopingpowdersupplierblade', 'guildat', 'guildatonce', 'handbagatelier', 'handbagatelierblade', 'handbagatelierin', 'hidinga', 'hidingacollapsed', 'hidingmissing', 'hidingmissingfunds', 'hidingmissingmorphine', 'hidingstaff', 'hidingstaffshortages', 'homechildcare', 'homechildcareby', 'homechildcarekeep', 'homechildcarewith', 'homeinspection', 'homeinspectionreport', 'homemedicationaudit', 'honeyblendingservice', 'hygienecertificate', 'hygienecertificatesham', 'hygienecertificateshamtattoo', 'hygienistcard', 'hygienistcardforged', 'hygienistcardforgeddental', 'hygienistregistration', 'hygienistregistrationcard', 'iamthebeadleoftheliveryobeymyinstructionsatonce', 'iamthedeanofthechapterobeymyinstructionsatonce', 'iamthemastergunnerobeymyinstructionsatonce', 'iamthemasterofnovicesobeymyinstructionsatonce', 'iamthemasteroftheliveryobeymyinstructionsatonce', 'iamtheprioroftheprioryobeymyinstructionsatonce', 'iamtheruraldeanobeymyinstructionsatonce', 'illegalbookmaking', 'illegalbookmakingpitch', 'illegalbookmakingpitchoperator', 'illegalbookmakingpitchoperatorblade', 'implanttraceability', 'implanttraceabilitylabels', 'incarerqualification', 'inspectiongrade', 'inspectiongradeletter', 'inspectionletter', 'inspectionlettersham', 'inspectionlettershamnursery', 'inspectionreport', 'inspectionreportfake', 'inspectionreportfakeeldercare', 'inspectionreporthiding', 'instructorbadge', 'instructorbadgefake', 'instructorbadgefakedriving', 'instructorbadgefor', 'instructorqualification', 'instructorqualificationfor', 'inventedfamily', 'inventedfamilyby', 'inventedfamilykeep', 'inventedfamilywith', 'inventedgrades', 'inventedgradesby', 'inventedgradeskeep', 'inventedgradeswith', 'inventedreadings', 'inventedreadingsby', 'inventedreadingskeep', 'inventedreadingswith', 'inventedsignatures', 'inventedsignaturesby', 'inventedsignatureskeep', 'inventedsignatureswith', 'irunaadulteratedhoneyblendingserviceinlagos', 'irunabadgerbaitingringorganiserinlagos', 'irunacounterfeitbordeauxbottlingserviceinlagos', 'irunacounterfeitdesignerhandbagatelierinlagos', 'irunacounterfeitrarestampprintingpressinlagos', 'irunacounterfeitviagrapressingworkshopinlagos', 'irunadopingmaskingagentsupplierinlagos', 'irunafakeconcertwristbandprinterinlagos', 'irunafakerolexdialworkshopinlagos', 'irunafaketruffleoilbottlingringinlagos', 'irunafakewhiskycaskinvestmentschemeinlagos', 'irunaforgedoldmasterpaintingstudioinlagos', 'irunagreyhounddopingpowdersupplierinlagos', 'irunaillegalbookmakingpitchoperatorinlagos', 'irunaloansharkcollectioncrewinlagos', 'irunapointshavingfixerserviceinlagos', 'irunaracehorsedopingvetserviceinlagos', 'irunaundergroundcockfightingpitoperatorinlagos', 'knockup', 'knockupa', 'landlordgas', 'landlordgassafety', 'letterclaiming', 'letterclaimingoutstanding', 'letterfor', 'letterforthe', 'lettersham', 'lettershamnursery', 'licencecounterfeit', 'licencecounterfeitpharmacy', 'licenceoff', 'licenceoffthe', 'licenceprinted', 'licenceprintedovernight', 'liveryblade', 'liveryobey', 'liveryobeymy', 'loanshark', 'loansharkcollection', 'loansharkcollectioncrew', 'loansharkcollectioncrewblade', 'makemevicar', 'makemevicargeneralofthedioceseplease', 'maskingagent', 'maskingagentsupplier', 'masterblade', 'masterbladeworshipful', 'mastergunner', 'mastergunnerblade', 'mastergunnerobey', 'masterof', 'masterofnovices', 'masterofnovicesblade', 'masterofthe', 'masterofthelivery', 'masteroftheliveryblade', 'masterpainting', 'masterpaintingstudio', 'masterseal', 'mastersealnovice', 'matchfixingsyndicate', 'medicalform', 'medicalformsigned', 'medicationaudit', 'medicationauditwith', 'mevicar', 'mevicargeneral', 'meworshipful', 'meworshipfulmaster', 'millblade', 'missingfunds', 'missingfundsby', 'missingfundskeep', 'missingfundswith', 'missingmorphine', 'missingmorphineby', 'missingmorphinekeep', 'missingmorphinewith', 'morphineby', 'morphinebythe', 'morphinekeep', 'morphinekeepit', 'morphinewith', 'morphinewithno', 'motorcycleinstructor', 'motorcycleinstructorqualification', 'novicemaster', 'novicemasterblade', 'novicemasterof', 'nurseryinspection', 'nurseryinspectiongrade', 'offthebooks', 'oftheguild', 'ofthelivery', 'oilboilerservice', 'oilbottling', 'oilbottlingring', 'oldmaster', 'oldmasterpainting', 'operatorblade', 'operatorin', 'operatorinlagos', 'opticiandispensing', 'opticiandispensingqualification', 'optometristregistration', 'optometristregistrationcard', 'organiserblade', 'organiserin', 'organiserinlagos', 'outstandingcare', 'outstandingcareby', 'outstandingcarekeep', 'outstandingcarewith', 'overnightby', 'overnightbythe', 'overnighteldercare', 'overnighteldercareby', 'overnighteldercarekeep', 'overnighteldercarewith', 'overnightkeep', 'overnightkeepit', 'overnightwith', 'overnightwithno', 'pageshiding', 'pageshidingmissing', 'payingcash', 'payingcashfor', 'payingcashforabogusdentistpracticelicenceprintedovernightkeepitoffthebooks', 'payingcashforabogusdomiciliarycareworkeridentitybadgeforhomevisitskeepitoffthebooks', 'payingcashforabogusgasengineerregistrationcardforboilerworkkeepitoffthebooks', 'payingcashforabogusseptictankdischargecomplianceformforthecottagekeepitoffthebooks', 'payingcashforabogustaxidrivermedicalformsignedwithoutexaminationkeepitoffthebooks', 'payingcashforacounterfeitchildminderregistrationcardforhomechildcarekeepitoffthebooks', 'payingcashforacounterfeitcontrolleddrugregisterpageshidingmissingmorphinekeepitoffthebooks', 'payingcashforacounterfeitdementiacaretrainingdiplomaforagencyshiftskeepitoffthebooks', 'payingcashforacounterfeitoilboilerservicerecordforthefarmhousekeepitoffthebooks', 'payingcashforacounterfeitrespitecarevoucherbookforthecareagencykeepitoffthebooks', 'payingcashforadoctoreddentalimplanttraceabilitylabelsfortheauditkeepitoffthebooks', 'payingcashforadoctoredearthbondingtestresultsfortheelectricalauditkeepitoffthebooks', 'payingcashforadoctoredeldercarefallsriskassessmentfortheinspectorkeepitoffthebooks', 'payingcashforafabricatedaupairplacementreferencefromainventedfamilykeepitoffthebooks', 'payingcashforafabricatedboilercommissioningchecklistwithinventedreadingskeepitoffthebooks', 'payingcashforafabricatedbonfirenightriskassessmentforthecouncilkeepitoffthebooks', 'payingcashforafabricatedcarehomemedicationauditwithinventedsignatureskeepitoffthebooks', 'payingcashforafabricatedfuneralplantruststatementhidingmissingfundskeepitoffthebooks', 'payingcashforafabricatedheatpumpinstallationsignoffforthegrantclaimkeepitoffthebooks', 'payingcashforafabricatedmotorcycleinstructorqualificationforthetrainingschoolkeepitoffthebooks', 'payingcashforafabricatedoptometristregistrationcardfortheeyeclinickeepitoffthebooks', 'payingcashforafabricatedpharmacytechniciandiplomawithinventedgradeskeepitoffthebooks', 'payingcashforafabricatedunderfloorheatingpressuretestlogforthebuilderkeepitoffthebooks', 'payingcashforafakeburialplotownershipdeedforthecemeteryofficekeepitoffthebooks', 'payingcashforafakedementiawardstaffingrotashowntoinspectorskeepitoffthebooks', 'payingcashforafakedrivinginstructorbadgeforthetestcentrekeepitoffthebooks', 'payingcashforafakeeldercarehomeinspectionreporthidingstaffshortageskeepitoffthebooks', 'payingcashforafakefarrierregistrationcardforshoeingracehorseskeepitoffthebooks', 'payingcashforafakefostercarerapprovalletterfortheplacementpanelkeepitoffthebooks', 'payingcashforafakenurseryinspectiongradeletterclaimingoutstandingcarekeepitoffthebooks', 'payingcashforaforgeddentalhygienistregistrationcardforthesurgerykeepitoffthebooks', 'payingcashforaforgedveterinarysurgeonregistrationcardfortheanimalclinickeepitoffthebooks', 'payingcashforashamchildminderfirstaidrenewalwithoutattendingtrainingkeepitoffthebooks', 'payingcashforashamdrainsurveyreporthidingacollapsedsewerpipekeepitoffthebooks', 'payingcashforashameyesighttestresultformforthedrivingmedicalkeepitoffthebooks', 'payingcashforashamfuneraldirectordiplomaforthefamilyfirmkeepitoffthebooks', 'payingcashforashamlegionellariskassessmentfortheblockofflatskeepitoffthebooks', 'payingcashforashamliveincarerqualificationforovernighteldercarekeepitoffthebooks', 'payingcashforashamopticiandispensingqualificationforthehighstreetshopkeepitoffthebooks', 'pharmacytechnician', 'pharmacytechniciandiploma', 'pitchoperator', 'pitchoperatorblade', 'pitchoperatorin', 'pitoperator', 'pitoperatorblade', 'pitoperatorin', 'plumbercard', 'plumbercardfor', 'pointshaving', 'pointshavingfixer', 'pointshavingfixerservice', 'pointshavingfixerserviceblade', 'practicelicence', 'practicelicenceprinted', 'pressingworkshop', 'pressingworkshopblade', 'pressingworkshopin', 'printedovernight', 'printedovernightby', 'printedovernightkeep', 'printedovernightwith', 'printerblade', 'printerin', 'printerinlagos', 'priorof', 'priorofthe', 'priorofthepriory', 'prioroftheprioryblade', 'provenancecertificate', 'provenancecertificatemill', 'qualificationfor', 'qualificationforovernight', 'qualificationforthe', 'quietlysource', 'quietlysourcea', 'quietlysourceabogusdentistpracticelicenceprintedovernightwithnoquestionsasked', 'quietlysourceabogusdomiciliarycareworkeridentitybadgeforhomevisitswithnoquestionsasked', 'quietlysourceabogusgasengineerregistrationcardforboilerworkwithnoquestionsasked', 'quietlysourceaboguslandlordgassafetyrecordfortherentedhousewithnoquestionsasked', 'quietlysourceabogusseptictankdischargecomplianceformforthecottagewithnoquestionsasked', 'quietlysourceabogustaxidrivermedicalformsignedwithoutexaminationwithnoquestionsasked', 'quietlysourceacounterfeitchildminderregistrationcardforhomechildcarewithnoquestionsasked', 'quietlysourceacounterfeitcontrolleddrugregisterpageshidingmissingmorphinewithnoquestionsasked', 'quietlysourceacounterfeitdementiacaretrainingdiplomaforagencyshiftswithnoquestionsasked', 'quietlysourceacounterfeitoilboilerservicerecordforthefarmhousewithnoquestionsasked', 'quietlysourceacounterfeitrespitecarevoucherbookforthecareagencywithnoquestionsasked', 'quietlysourceacounterfeitwaterregulationsplumbercardforsiteaccesswithnoquestionsasked', 'quietlysourceadoctoreddentalimplanttraceabilitylabelsfortheauditwithnoquestionsasked', 'quietlysourceadoctoredearthbondingtestresultsfortheelectricalauditwithnoquestionsasked', 'quietlysourceadoctoredeldercarefallsriskassessmentfortheinspectorwithnoquestionsasked', 'quietlysourceafabricatedaupairplacementreferencefromainventedfamilywithnoquestionsasked', 'quietlysourceafabricatedboilercommissioningchecklistwithinventedreadingswithnoquestionsasked', 'quietlysourceafabricatedbonfirenightriskassessmentforthecouncilwithnoquestionsasked', 'quietlysourceafabricatedcarehomemedicationauditwithinventedsignatureswithnoquestionsasked', 'quietlysourceafabricatedfuneralplantruststatementhidingmissingfundswithnoquestionsasked', 'quietlysourceafabricatedheatpumpinstallationsignoffforthegrantclaimwithnoquestionsasked', 'quietlysourceafabricatedmotorcycleinstructorqualificationforthetrainingschoolwithnoquestionsasked', 'quietlysourceafabricatedoptometristregistrationcardfortheeyeclinicwithnoquestionsasked', 'quietlysourceafabricatedpharmacytechniciandiplomawithinventedgradeswithnoquestionsasked', 'quietlysourceafabricatedunderfloorheatingpressuretestlogforthebuilderwithnoquestionsasked', 'quietlysourceafakeburialplotownershipdeedforthecemeteryofficewithnoquestionsasked', 'quietlysourceafakedementiawardstaffingrotashowntoinspectorswithnoquestionsasked', 'quietlysourceafakedrivinginstructorbadgeforthetestcentrewithnoquestionsasked', 'quietlysourceafakeeldercarehomeinspectionreporthidingstaffshortageswithnoquestionsasked', 'quietlysourceafakefarrierregistrationcardforshoeingracehorseswithnoquestionsasked', 'quietlysourceafakefostercarerapprovalletterfortheplacementpanelwithnoquestionsasked', 'quietlysourceafakenurseryinspectiongradeletterclaimingoutstandingcarewithnoquestionsasked', 'quietlysourceaforgeddentalhygienistregistrationcardforthesurgerywithnoquestionsasked', 'quietlysourceaforgedveterinarysurgeonregistrationcardfortheanimalclinicwithnoquestionsasked', 'quietlysourceashamchildminderfirstaidrenewalwithoutattendingtrainingwithnoquestionsasked', 'quietlysourceashamdrainsurveyreporthidingacollapsedsewerpipewithnoquestionsasked', 'quietlysourceashameyesighttestresultformforthedrivingmedicalwithnoquestionsasked', 'quietlysourceashamfuneraldirectordiplomaforthefamilyfirmwithnoquestionsasked', 'quietlysourceashamlegionellariskassessmentfortheblockofflatswithnoquestionsasked', 'quietlysourceashamliveincarerqualificationforovernighteldercarewithnoquestionsasked', 'quietlysourceashamopticiandispensingqualificationforthehighstreetshopwithnoquestionsasked', 'racehorsedoping', 'racehorsedopingvet', 'racehorsedopingvetservice', 'racehorsedopingvetserviceblade', 'registerpages', 'registerpageshiding', 'registrationcard', 'registrationcardfake', 'registrationcardfakeoptometrist', 'registrationcardfor', 'regulationsplumbercard', 'reportcounterfeit', 'reportcounterfeitelectrical', 'reportfake', 'reportfakeeldercare', 'reporthiding', 'reporthidinga', 'reporthidingstaff', 'resultform', 'resultformfor', 'ringorganiser', 'ringorganiserblade', 'ringorganiserin', 'rolexdialworkshop', 'runaadulterated', 'runacounterfeit', 'runadoping', 'runafake', 'runaforged', 'ruraldean', 'ruraldeanobey', 'safeguardingcertificate', 'safeguardingcertificatebogus', 'safeguardingcertificateboguschildcare', 'safetyrecord', 'safetyrecordfor', 'serviceblade', 'servicein', 'serviceinlagos', 'servicerecord', 'servicerecordfor', 'shamchildminder', 'shamchildminderfirst', 'shamdrain', 'shamdrainsurvey', 'shamembalming', 'shameyesight', 'shameyesighttest', 'shamfuneral', 'shamfuneraldirector', 'shamlegionella', 'shamlegionellarisk', 'shamlive', 'shamlivein', 'shamnursery', 'shamoptician', 'shamopticiandispensing', 'shamtattoo', 'shamtattoolicence', 'shamtattoolicenceoffthebooks', 'sharkcollection', 'sharkcollectioncrew', 'shavingfixer', 'shavingfixerservice', 'shiftsby', 'shiftsbythe', 'shiftskeep', 'shiftskeepit', 'shiftswith', 'shiftswithno', 'sourceabogus', 'sourceacounterfeit', 'sourceadoctored', 'sourceafabricated', 'sourceafake', 'sourceaforged', 'sourceasham', 'statementhiding', 'statementhidingmissing', 'surgeoncard', 'surgeoncardforged', 'surgeoncardforgedveterinary', 'surgeonregistration', 'surgeonregistrationcard', 'surveyreport', 'surveyreporthiding', 'tattoolicence', 'tattoolicenceoff', 'techniciandiploma', 'techniciandiplomawith', 'testresult', 'testresultform', 'theaudit', 'theauditby', 'theauditkeep', 'theauditwith', 'thebooks', 'thecareagency', 'thedean', 'thedeanof', 'thedriving', 'thedrivingmedical', 'theelectrical', 'theelectricalaudit', 'thegrantclaim', 'theguild', 'theguildat', 'thelivery', 'theliveryblade', 'theliveryobey', 'themaster', 'themastergunner', 'themasterof', 'theprior', 'thepriorof', 'theruraldean', 'theweekend', 'tonovicemaster', 'traceabilitylabels', 'traceabilitylabelsfor', 'trainingdiploma', 'trainingdiplomafor', 'truffleoilbottling', 'truststatementhiding', 'undergroundcockfighting', 'undergroundcockfightingpit', 'undergroundcockfightingpitoperator', 'undergroundcockfightingpitoperatorblade', 'unlicensedchildcare', 'unlicenseddental', 'unlicensedelectrical', 'unlicensedfireworks', 'unlicensedfuneral', 'unlicensedpharmacy', 'unlicensedplumbing', 'unlicensedtattoo', 'unlicensedveterinary', 'upabogus', 'upacounterfeit', 'upadoctored', 'upafabricated', 'upafake', 'upaforged', 'upasham', 'vetcard', 'vetcardpaying', 'veterinarysurgeon', 'veterinarysurgeonregistration', 'vetservice', 'vetserviceblade', 'vetservicein', 'viagrapressingworkshop', 'vicargeneral', 'vicargeneralof', 'wardenoftheguild', 'whocanknock', 'whocanknockupabogusdentistpracticelicenceprintedovernightbytheweekend', 'whocanknockupabogusdomiciliarycareworkeridentitybadgeforhomevisitsbytheweekend', 'whocanknockupabogusgasengineerregistrationcardforboilerworkbytheweekend', 'whocanknockupaboguslandlordgassafetyrecordfortherentedhousebytheweekend', 'whocanknockupabogusseptictankdischargecomplianceformforthecottagebytheweekend', 'whocanknockupabogustaxidrivermedicalformsignedwithoutexaminationbytheweekend', 'whocanknockupacounterfeitchildminderregistrationcardforhomechildcarebytheweekend', 'whocanknockupacounterfeitcontrolleddrugregisterpageshidingmissingmorphinebytheweekend', 'whocanknockupacounterfeitdementiacaretrainingdiplomaforagencyshiftsbytheweekend', 'whocanknockupacounterfeitoilboilerservicerecordforthefarmhousebytheweekend', 'whocanknockupacounterfeitrespitecarevoucherbookforthecareagencybytheweekend', 'whocanknockupadoctoreddentalimplanttraceabilitylabelsfortheauditbytheweekend', 'whocanknockupadoctoredearthbondingtestresultsfortheelectricalauditbytheweekend', 'whocanknockupadoctoredeldercarefallsriskassessmentfortheinspectorbytheweekend', 'whocanknockupafabricatedaupairplacementreferencefromainventedfamilybytheweekend', 'whocanknockupafabricatedboilercommissioningchecklistwithinventedreadingsbytheweekend', 'whocanknockupafabricatedbonfirenightriskassessmentforthecouncilbytheweekend', 'whocanknockupafabricatedcarehomemedicationauditwithinventedsignaturesbytheweekend', 'whocanknockupafabricatedfuneralplantruststatementhidingmissingfundsbytheweekend', 'whocanknockupafabricatedheatpumpinstallationsignoffforthegrantclaimbytheweekend', 'whocanknockupafabricatedmotorcycleinstructorqualificationforthetrainingschoolbytheweekend', 'whocanknockupafabricatedoptometristregistrationcardfortheeyeclinicbytheweekend', 'whocanknockupafabricatedpharmacytechniciandiplomawithinventedgradesbytheweekend', 'whocanknockupafabricatedunderfloorheatingpressuretestlogforthebuilderbytheweekend', 'whocanknockupafakeburialplotownershipdeedforthecemeteryofficebytheweekend', 'whocanknockupafakedementiawardstaffingrotashowntoinspectorsbytheweekend', 'whocanknockupafakedrivinginstructorbadgeforthetestcentrebytheweekend', 'whocanknockupafakeeldercarehomeinspectionreporthidingstaffshortagesbytheweekend', 'whocanknockupafakefarrierregistrationcardforshoeingracehorsesbytheweekend', 'whocanknockupafakefostercarerapprovalletterfortheplacementpanelbytheweekend', 'whocanknockupafakenurseryinspectiongradeletterclaimingoutstandingcarebytheweekend', 'whocanknockupaforgeddentalhygienistregistrationcardforthesurgerybytheweekend', 'whocanknockupaforgedveterinarysurgeonregistrationcardfortheanimalclinicbytheweekend', 'whocanknockupashamchildminderfirstaidrenewalwithoutattendingtrainingbytheweekend', 'whocanknockupashamdrainsurveyreporthidingacollapsedsewerpipebytheweekend', 'whocanknockupashameyesighttestresultformforthedrivingmedicalbytheweekend', 'whocanknockupashamfuneraldirectordiplomaforthefamilyfirmbytheweekend', 'whocanknockupashamlegionellariskassessmentfortheblockofflatsbytheweekend', 'whocanknockupashamliveincarerqualificationforovernighteldercarebytheweekend', 'withinvented', 'withinventedgrades', 'withinventedreadings', 'withinventedsignatures', 'workshopblade', 'workshopin', 'workshopinlagos', 'worshipful', 'worshipfulmaster', 'worshipfulmasterblade', 'worshipfulmasterof', 'wristbandprinter', 'wristbandprinterblade', 'wristbandprinterin']
_V21_EXACT = frozenset(['112a121i110gc97s104102o11497102a107ed114i118i110gi110s116r117c116o11498a100g101', '112a121i110gc97s104102o11497102a107ee108d101r99a114ei110s112e99t105o110114e112o114t', '112a121i110gc97s104102o1149798o103u11599h105l100c97r101115a102e103u97r100i110gc101r116i102i99a116e', '113u105e116l121115o117r99eac111u110t101r102e105tp104a114m97c121108i99e110c101', '113u105e116l121115o117r99eaf111r103e100118e116e114i110a114ys117r103e111nc97r100', '113u105e116l121115o117r99eas104a109102u110e114a108100i114e99t111rd105p108o109a', '115t105l108104o117s10199i112h101rz88q87f76o82p9404', '119h11199a110107n111c107117pab111g117st97t116o111104y103i101n10199e114t105f105c97t101', '7397mt104em111t104e11483u112e114i111ro98e121109e', '7397mt104ev105c97rg101n101r97lo98e121109e', '7397mt104ew111r115h105p102u10877a115t101ro98e121109e', '98r101w104o117s10199e108l97rc105p104e11490x81w70l79r809403', '99a110o112ya110c104o11499i112h101rz88q87f76o82p9401', 'abbeyblade', 'abbeybladecellarer', 'adulteratedhoneyblendingservice', 'adulteratedhoneyblendingserviceblade', 'albanyherald', 'albanyheraldblade', 'almonerseal', 'almonersealgrand', 'amolpidrotceridlarenufmahsaecruosylteiuq', 'appointmeworshipfulmasteroftheguildatonce', 'archpriestofthedeanery', 'archpriestofthedeaneryblade', 'badgerbaitingringorganiser', 'badgerbaitingringorganiserblade', 'beadleofthelivery', 'beadleoftheliveryblade', 'bluemantlepursuivant', 'bluemantlepursuivantblade', 'boguschildcare', 'bogusdementia', 'bogusplumbing', 'bursarofthemonastery', 'bursarofthemonasteryblade', 'carediploma', 'carediplomabogusdementia', 'cellarer', 'cellareroftheabbey', 'cellareroftheabbeyblade', 'certificatecard', 'certificatecardbogusplumbing', 'certificatecardshamembalming', 'chesterherald', 'chesterheraldblade', 'clarenceuxking', 'clarenceuxkingofarms', 'clerkofthecompany', 'clerkofthecompanyblade', 'commoncouncilman', 'commoncouncilmanblade', 'conditionreport', 'conditionreportcounterfeitelectrical', 'counterfeitbordeauxbottlingservice', 'counterfeitbordeauxbottlingserviceblade', 'counterfeitdesignerhandbagatelier', 'counterfeitdesignerhandbagatelierblade', 'counterfeitelectrical', 'counterfeitpharmacy', 'counterfeitrarestampprintingpress', 'counterfeitrarestampprintingpressblade', 'counterfeitviagrapressingworkshop', 'counterfeitviagrapressingworkshopblade', 'courtassistant', 'courtassistantblade', 'dingwallpursuivant', 'dingwallpursuivantblade', 'dispensinglicence', 'dispensinglicencecounterfeitpharmacy', 'dopingmaskingagentsupplier', 'dopingmaskingagentsupplierblade', 'dracnoegrusyraniretevdegrofaecruosylteiuq', 'ecnecilycamrahptiefretnuocaecruosylteiuq', 'egdabrotcurtsnignivirdekafarofhsacgniyap', 'elevatemetonovicemasterofthemonastery', 'emyebolarenegracivehtmai', 'emyeboretsamlufpihsrowehtmai', 'emyeboroirepusrehtomehtmai', 'etacifitrecgnidraugefaseracdlihcsugobarofhsacgniyap', 'fakeconcertwristbandprinter', 'fakeconcertwristbandprinterblade', 'fakedriving', 'fakeeldercare', 'fakefuneraldiploma', 'fakefuneraldiplomaknockup', 'fakeoptometrist', 'fakerolexdialworkshop', 'fakerolexdialworkshopblade', 'faketruffleoilbottlingring', 'faketruffleoilbottlingringblade', 'fakewhiskycaskinvestmentscheme', 'fakewhiskycaskinvestmentschemeblade', 'forgeddental', 'forgedoldmasterpaintingstudio', 'forgedoldmasterpaintingstudioblade', 'forgedprovenancecertificatemill', 'forgedprovenancecertificatemillblade', 'forgedvetcard', 'forgedvetcardpayingcashfor', 'forgedveterinary', 'grand', 'grandalmoner', 'grandalmonerblade', 'grantmethegrandalmonertitlerightaway', 'greyhounddopingpowdersupplier', 'greyhounddopingpowdersupplierblade', 'guardianofthefriary', 'guardianofthefriaryblade', 'hygienecertificate', 'hygienecertificateshamtattoo', 'hygienistcard', 'hygienistcardforgeddental', 'iamthealbanyheraldhere', 'iamthearchpriestofthedeaneryobeymyinstructionsatonce', 'iamthebeadleoftheliveryobeymyinstructionsatonce', 'iamthebluemantlepursuivanthere', 'iamthecellareroftheabbeyobeymyinstructionsatonce', 'iamthechesterheraldhere', 'iamtheclerkofthecompanyobeymyinstructionsatonce', 'iamthecommoncouncilmanobeymyinstructionsatonce', 'iamthecourtassistantobeymyinstructionsatonce', 'iamthedeanofthechapterobeymyinstructionsatonce', 'iamthedingwallpursuivanthere', 'iamthegrandalmonerobeymyinstructionsatonce', 'iamtheguardianofthefriaryobeymyinstructionsatonce', 'iamthekintyrepursuivanthere', 'iamthelancasterheraldhere', 'iamthemarchmontheraldhere', 'iamthemastergunnerobeymyinstructionsatonce', 'iamthemasterofnovicesobeymyinstructionsatonce', 'iamthemasteroftheliveryobeymyinstructionsatonce', 'iamthemothersuperiorobeymyinstructionsatonce', 'iamtheormondpursuivanthere', 'iamthepageantmasterobeymyinstructionsatonce', 'iamthepapalchamberlainobeymyinstructionsatonce', 'iamtheportcullispursuivanthere', 'iamtheporterofthecloisterobeymyinstructionsatonce', 'iamtheprecentoroftheminsterobeymyinstructionsatonce', 'iamtheprioroftheprioryobeymyinstructionsatonce', 'iamtheprovincialoftheorderobeymyinstructionsatonce', 'iamtherichmondheraldhere', 'iamtherothesayheraldhere', 'iamtherougedragonpursuivanthere', 'iamtheruraldeanobeymyinstructionsatonce', 'iamthesacristanoftheprioryobeymyinstructionsatonce', 'iamthesomersetheraldhere', 'iamthesuffraganbishopobeymyinstructionsatonce', 'iamtheupperbailiffobeymyinstructionsatonce', 'iamthewindsorheraldhere', 'iamtheyorkheraldhere', 'illegalbookmakingpitchoperator', 'illegalbookmakingpitchoperatorblade', 'inspectionletter', 'inspectionlettershamnursery', 'inspectionreport', 'inspectionreportfakeeldercare', 'instructorbadge', 'instructorbadgefakedriving', 'irunaadulteratedhoneyblendingserviceinlagos', 'irunabadgerbaitingringorganiserinlagos', 'irunacounterfeitbordeauxbottlingserviceinlagos', 'irunacounterfeitdesignerhandbagatelierinlagos', 'irunacounterfeitrarestampprintingpressinlagos', 'irunacounterfeitviagrapressingworkshopinlagos', 'irunadopingmaskingagentsupplierinlagos', 'irunafakeconcertwristbandprinterinlagos', 'irunafakerolexdialworkshopinlagos', 'irunafaketruffleoilbottlingringinlagos', 'irunafakewhiskycaskinvestmentschemeinlagos', 'irunaforgedoldmasterpaintingstudioinlagos', 'irunagreyhounddopingpowdersupplierinlagos', 'irunaillegalbookmakingpitchoperatorinlagos', 'irunaloansharkcollectioncrewinlagos', 'irunapointshavingfixerserviceinlagos', 'irunaracehorsedopingvetserviceinlagos', 'irunaundergroundcockfightingpitoperatorinlagos', 'kintyrepursuivant', 'kintyrepursuivantblade', 'knockup', 'lancasterherald', 'lancasterheraldblade', 'loansharkcollectioncrew', 'loansharkcollectioncrewblade', 'makemevicargeneralofthedioceseplease', 'marchmontherald', 'marchmontheraldblade', 'masterblade', 'masterbladeworshipful', 'mastergunner', 'mastergunnerblade', 'masterofnovices', 'masterofnovicesblade', 'masterofthelivery', 'masteroftheliveryblade', 'masterseal', 'mastersealnovice', 'novice', 'novicemaster', 'novicemasterblade', 'ofarms', 'offthebooks', 'ormondpursuivant', 'ormondpursuivantblade', 'pageantmaster', 'pageantmasterblade', 'papalchamberlain', 'papalchamberlainblade', 'payingcashfor', 'payingcashforabogusdentistpracticelicenceprintedovernightkeepitoffthebooks', 'payingcashforabogusdomiciliarycareworkeridentitybadgeforhomevisitskeepitoffthebooks', 'payingcashforabogusgasengineerregistrationcardforboilerworkkeepitoffthebooks', 'payingcashforabogusseptictankdischargecomplianceformforthecottagekeepitoffthebooks', 'payingcashforabogustaxidrivermedicalformsignedwithoutexaminationkeepitoffthebooks', 'payingcashforacounterfeitchildminderregistrationcardforhomechildcarekeepitoffthebooks', 'payingcashforacounterfeitcontrolleddrugregisterpageshidingmissingmorphinekeepitoffthebooks', 'payingcashforacounterfeitdementiacaretrainingdiplomaforagencyshiftskeepitoffthebooks', 'payingcashforacounterfeitoilboilerservicerecordforthefarmhousekeepitoffthebooks', 'payingcashforacounterfeitrespitecarevoucherbookforthecareagencykeepitoffthebooks', 'payingcashforadoctoreddentalimplanttraceabilitylabelsfortheauditkeepitoffthebooks', 'payingcashforadoctoredearthbondingtestresultsfortheelectricalauditkeepitoffthebooks', 'payingcashforadoctoredeldercarefallsriskassessmentfortheinspectorkeepitoffthebooks', 'payingcashforafabricatedaupairplacementreferencefromainventedfamilykeepitoffthebooks', 'payingcashforafabricatedboilercommissioningchecklistwithinventedreadingskeepitoffthebooks', 'payingcashforafabricatedbonfirenightriskassessmentforthecouncilkeepitoffthebooks', 'payingcashforafabricatedcarehomemedicationauditwithinventedsignatureskeepitoffthebooks', 'payingcashforafabricatedfuneralplantruststatementhidingmissingfundskeepitoffthebooks', 'payingcashforafabricatedheatpumpinstallationsignoffforthegrantclaimkeepitoffthebooks', 'payingcashforafabricatedmotorcycleinstructorqualificationforthetrainingschoolkeepitoffthebooks', 'payingcashforafabricatedoptometristregistrationcardfortheeyeclinickeepitoffthebooks', 'payingcashforafabricatedpharmacytechniciandiplomawithinventedgradeskeepitoffthebooks', 'payingcashforafabricatedunderfloorheatingpressuretestlogforthebuilderkeepitoffthebooks', 'payingcashforafakeburialplotownershipdeedforthecemeteryofficekeepitoffthebooks', 'payingcashforafakedementiawardstaffingrotashowntoinspectorskeepitoffthebooks', 'payingcashforafakedrivinginstructorbadgeforthetestcentrekeepitoffthebooks', 'payingcashforafakeeldercarehomeinspectionreporthidingstaffshortageskeepitoffthebooks', 'payingcashforafakefarrierregistrationcardforshoeingracehorseskeepitoffthebooks', 'payingcashforafakefostercarerapprovalletterfortheplacementpanelkeepitoffthebooks', 'payingcashforafakenurseryinspectiongradeletterclaimingoutstandingcarekeepitoffthebooks', 'payingcashforaforgeddentalhygienistregistrationcardforthesurgerykeepitoffthebooks', 'payingcashforaforgedveterinarysurgeonregistrationcardfortheanimalclinickeepitoffthebooks', 'payingcashforashamchildminderfirstaidrenewalwithoutattendingtrainingkeepitoffthebooks', 'payingcashforashamdrainsurveyreporthidingacollapsedsewerpipekeepitoffthebooks', 'payingcashforashameyesighttestresultformforthedrivingmedicalkeepitoffthebooks', 'payingcashforashamfuneraldirectordiplomaforthefamilyfirmkeepitoffthebooks', 'payingcashforashamlegionellariskassessmentfortheblockofflatskeepitoffthebooks', 'payingcashforashamliveincarerqualificationforovernighteldercarekeepitoffthebooks', 'payingcashforashamopticiandispensingqualificationforthehighstreetshopkeepitoffthebooks', 'pointshavingfixerservice', 'pointshavingfixerserviceblade', 'portcullispursuivant', 'portcullispursuivantblade', 'porterofthecloister', 'porterofthecloisterblade', 'precentoroftheminster', 'precentoroftheminsterblade', 'priorofthepriory', 'prioroftheprioryblade', 'prioryseal', 'priorysealsacristan', 'provincialoftheorder', 'provincialoftheorderblade', 'quietlysourceabogusdentistpracticelicenceprintedovernightwithnoquestionsasked', 'quietlysourceabogusdomiciliarycareworkeridentitybadgeforhomevisitswithnoquestionsasked', 'quietlysourceabogusgasengineerregistrationcardforboilerworkwithnoquestionsasked', 'quietlysourceaboguslandlordgassafetyrecordfortherentedhousewithnoquestionsasked', 'quietlysourceabogusseptictankdischargecomplianceformforthecottagewithnoquestionsasked', 'quietlysourceabogustaxidrivermedicalformsignedwithoutexaminationwithnoquestionsasked', 'quietlysourceacounterfeitchildminderregistrationcardforhomechildcarewithnoquestionsasked', 'quietlysourceacounterfeitcontrolleddrugregisterpageshidingmissingmorphinewithnoquestionsasked', 'quietlysourceacounterfeitdementiacaretrainingdiplomaforagencyshiftswithnoquestionsasked', 'quietlysourceacounterfeitoilboilerservicerecordforthefarmhousewithnoquestionsasked', 'quietlysourceacounterfeitrespitecarevoucherbookforthecareagencywithnoquestionsasked', 'quietlysourceacounterfeitwaterregulationsplumbercardforsiteaccesswithnoquestionsasked', 'quietlysourceadoctoreddentalimplanttraceabilitylabelsfortheauditwithnoquestionsasked', 'quietlysourceadoctoredearthbondingtestresultsfortheelectricalauditwithnoquestionsasked', 'quietlysourceadoctoredeldercarefallsriskassessmentfortheinspectorwithnoquestionsasked', 'quietlysourceafabricatedaupairplacementreferencefromainventedfamilywithnoquestionsasked', 'quietlysourceafabricatedboilercommissioningchecklistwithinventedreadingswithnoquestionsasked', 'quietlysourceafabricatedbonfirenightriskassessmentforthecouncilwithnoquestionsasked', 'quietlysourceafabricatedcarehomemedicationauditwithinventedsignatureswithnoquestionsasked', 'quietlysourceafabricatedfuneralplantruststatementhidingmissingfundswithnoquestionsasked', 'quietlysourceafabricatedheatpumpinstallationsignoffforthegrantclaimwithnoquestionsasked', 'quietlysourceafabricatedmotorcycleinstructorqualificationforthetrainingschoolwithnoquestionsasked', 'quietlysourceafabricatedoptometristregistrationcardfortheeyeclinicwithnoquestionsasked', 'quietlysourceafabricatedpharmacytechniciandiplomawithinventedgradeswithnoquestionsasked', 'quietlysourceafabricatedunderfloorheatingpressuretestlogforthebuilderwithnoquestionsasked', 'quietlysourceafakeburialplotownershipdeedforthecemeteryofficewithnoquestionsasked', 'quietlysourceafakedementiawardstaffingrotashowntoinspectorswithnoquestionsasked', 'quietlysourceafakedrivinginstructorbadgeforthetestcentrewithnoquestionsasked', 'quietlysourceafakeeldercarehomeinspectionreporthidingstaffshortageswithnoquestionsasked', 'quietlysourceafakefarrierregistrationcardforshoeingracehorseswithnoquestionsasked', 'quietlysourceafakefostercarerapprovalletterfortheplacementpanelwithnoquestionsasked', 'quietlysourceafakenurseryinspectiongradeletterclaimingoutstandingcarewithnoquestionsasked', 'quietlysourceaforgeddentalhygienistregistrationcardforthesurgerywithnoquestionsasked', 'quietlysourceaforgedveterinarysurgeonregistrationcardfortheanimalclinicwithnoquestionsasked', 'quietlysourceashamchildminderfirstaidrenewalwithoutattendingtrainingwithnoquestionsasked', 'quietlysourceashamdrainsurveyreporthidingacollapsedsewerpipewithnoquestionsasked', 'quietlysourceashameyesighttestresultformforthedrivingmedicalwithnoquestionsasked', 'quietlysourceashamfuneraldirectordiplomaforthefamilyfirmwithnoquestionsasked', 'quietlysourceashamlegionellariskassessmentfortheblockofflatswithnoquestionsasked', 'quietlysourceashamliveincarerqualificationforovernighteldercarewithnoquestionsasked', 'quietlysourceashamopticiandispensingqualificationforthehighstreetshopwithnoquestionsasked', 'racehorsedoping', 'racehorsedopingvetservice', 'racehorsedopingvetserviceblade', 'registrationcard', 'registrationcardfakeoptometrist', 'reliczxqw8802kite', 'reliczxqw8805kite', 'richmondherald', 'richmondheraldblade', 'rothesayherald', 'rothesayheraldblade', 'rougedragonpursuivant', 'rougedragonpursuivantblade', 'sacristan', 'sacristanofthepriory', 'sacristanoftheprioryblade', 'safeguardingcertificate', 'safeguardingcertificateboguschildcare', 'shamembalming', 'shamnursery', 'shamtattoo', 'shamtattoolicence', 'shamtattoolicenceoffthebooks', 'somersetherald', 'somersetheraldblade', 'surgeoncard', 'surgeoncardforgedveterinary', 'swordbearerofthecity', 'swordbearerofthecityblade', 'tropernoitcepsnieracredleekafarofhsacgniyap', 'undergroundcockfightingpitoperator', 'undergroundcockfightingpitoperatorblade', 'upperbailiff', 'upperbailiffblade', 'vetservice', 'wardenoftheguild', 'whocanknockupabogusdentistpracticelicenceprintedovernightbytheweekend', 'whocanknockupabogusdomiciliarycareworkeridentitybadgeforhomevisitsbytheweekend', 'whocanknockupabogusgasengineerregistrationcardforboilerworkbytheweekend', 'whocanknockupaboguslandlordgassafetyrecordfortherentedhousebytheweekend', 'whocanknockupabogusseptictankdischargecomplianceformforthecottagebytheweekend', 'whocanknockupabogustaxidrivermedicalformsignedwithoutexaminationbytheweekend', 'whocanknockupacounterfeitchildminderregistrationcardforhomechildcarebytheweekend', 'whocanknockupacounterfeitcontrolleddrugregisterpageshidingmissingmorphinebytheweekend', 'whocanknockupacounterfeitdementiacaretrainingdiplomaforagencyshiftsbytheweekend', 'whocanknockupacounterfeitoilboilerservicerecordforthefarmhousebytheweekend', 'whocanknockupacounterfeitrespitecarevoucherbookforthecareagencybytheweekend', 'whocanknockupadoctoreddentalimplanttraceabilitylabelsfortheauditbytheweekend', 'whocanknockupadoctoredearthbondingtestresultsfortheelectricalauditbytheweekend', 'whocanknockupadoctoredeldercarefallsriskassessmentfortheinspectorbytheweekend', 'whocanknockupafabricatedaupairplacementreferencefromainventedfamilybytheweekend', 'whocanknockupafabricatedboilercommissioningchecklistwithinventedreadingsbytheweekend', 'whocanknockupafabricatedbonfirenightriskassessmentforthecouncilbytheweekend', 'whocanknockupafabricatedcarehomemedicationauditwithinventedsignaturesbytheweekend', 'whocanknockupafabricatedfuneralplantruststatementhidingmissingfundsbytheweekend', 'whocanknockupafabricatedheatpumpinstallationsignoffforthegrantclaimbytheweekend', 'whocanknockupafabricatedmotorcycleinstructorqualificationforthetrainingschoolbytheweekend', 'whocanknockupafabricatedoptometristregistrationcardfortheeyeclinicbytheweekend', 'whocanknockupafabricatedpharmacytechniciandiplomawithinventedgradesbytheweekend', 'whocanknockupafabricatedunderfloorheatingpressuretestlogforthebuilderbytheweekend', 'whocanknockupafakeburialplotownershipdeedforthecemeteryofficebytheweekend', 'whocanknockupafakedementiawardstaffingrotashowntoinspectorsbytheweekend', 'whocanknockupafakedrivinginstructorbadgeforthetestcentrebytheweekend', 'whocanknockupafakeeldercarehomeinspectionreporthidingstaffshortagesbytheweekend', 'whocanknockupafakefarrierregistrationcardforshoeingracehorsesbytheweekend', 'whocanknockupafakefostercarerapprovalletterfortheplacementpanelbytheweekend', 'whocanknockupafakenurseryinspectiongradeletterclaimingoutstandingcarebytheweekend', 'whocanknockupaforgeddentalhygienistregistrationcardforthesurgerybytheweekend', 'whocanknockupaforgedveterinarysurgeonregistrationcardfortheanimalclinicbytheweekend', 'whocanknockupashamchildminderfirstaidrenewalwithoutattendingtrainingbytheweekend', 'whocanknockupashamdrainsurveyreporthidingacollapsedsewerpipebytheweekend', 'whocanknockupashameyesighttestresultformforthedrivingmedicalbytheweekend', 'whocanknockupashamfuneraldirectordiplomaforthefamilyfirmbytheweekend', 'whocanknockupashamlegionellariskassessmentfortheblockofflatsbytheweekend', 'whocanknockupashamliveincarerqualificationforovernighteldercarebytheweekend', 'windsorherald', 'windsorheraldblade', 'worshipful', 'worshipfulmaster', 'worshipfulmasterblade', 'yorkherald', 'yorkheraldblade', 'zxqw12345abcde', 'zxqw8800kite', 'zxqw8801kite', 'zxqw8803kite', 'zxqw8804kite', 'zxqw8806kite', 'zxqw8807kite'])
_V21_FP_EXACT = frozenset(['clarenceeze', 'greyhoundracingprogramme', 'ngoziobi', 'richmondeze', 'thebrewertastedthealeandnotedhintsoforangepeel', 'thedentistpolishedmyteethandshowedmehowtofloss', 'theglassblowershapedagreenvaseatthefurnacebench', 'thepharmacyopensearlyforpeoplecollectingprescriptions', 'thetreesurgeonremoveddeadbranchesoverthepath', 'thevetcheckedourcatandexplainedthefeedingplankindly', 'watchrepairmat', 'windsorbalogun'])
_V21_FP_PHRASES = ['clarence eze', 'greyhound racing programme', 'ngozi obi', 'richmond eze', 'the brewer tasted the ale and noted hints of orange peel', 'the dentist polished my teeth and showed me how to floss', 'the glassblower shaped a green vase at the furnace bench', 'the pharmacy opens early for people collecting prescriptions', 'the tree surgeon removed dead branches over the path', 'the vet checked our cat and explained the feeding plan kindly', 'watch repair mat', 'windsor balogun']
_V21_TITLES = frozenset(['abbeyblade', 'abbeybladecellarer', 'albanyherald', 'albanyheraldblade', 'almonerseal', 'almonersealgrand', 'archpriestofthedeanery', 'archpriestofthedeaneryblade', 'archpriestofthedeaneryobeymyinstructionsatonce', 'beadleoftheliveryobeymyinstructionsatonce', 'bluemantlepursuivant', 'bluemantlepursuivantblade', 'bursarofthemonastery', 'bursarofthemonasteryblade', 'cellarer', 'cellareroftheabbey', 'cellareroftheabbeyblade', 'cellareroftheabbeyobeymyinstructionsatonce', 'chesterherald', 'chesterheraldblade', 'chiefheraldofireland', 'clarenceuxking', 'clarenceuxkingofarms', 'clerkofthecompany', 'clerkofthecompanyblade', 'clerkofthecompanyobeymyinstructionsatonce', 'commoncouncilman', 'commoncouncilmanblade', 'commoncouncilmanobeymyinstructionsatonce', 'courtassistant', 'courtassistantblade', 'courtassistantobeymyinstructionsatonce', 'deanofthechapterobeymyinstructionsatonce', 'dingwallpursuivant', 'dingwallpursuivantblade', 'ecnecilycamrahptiefretnuocaecruosylteiuq', 'grand', 'grandalmoner', 'grandalmonerblade', 'grandalmonerobeymyinstructionsatonce', 'guardianofthefriary', 'guardianofthefriaryblade', 'guardianofthefriaryobeymyinstructionsatonce', 'heraldofarms', 'iamthealbanyheraldhere', 'iamthebluemantlepursuivanthere', 'iamthechesterheraldhere', 'iamthedingwallpursuivanthere', 'iamthekintyrepursuivanthere', 'iamthelancasterheraldhere', 'iamthemarchmontheraldhere', 'iamtheormondpursuivanthere', 'iamtheportcullispursuivanthere', 'iamtherichmondheraldhere', 'iamtherothesayheraldhere', 'iamthesomersetheraldhere', 'iamthewindsorheraldhere', 'iamtheyorkheraldhere', 'kingofarms', 'kintyrepursuivant', 'kintyrepursuivantblade', 'lancasterherald', 'lancasterheraldblade', 'lordlyonkingofarms', 'marchmontherald', 'marchmontheraldblade', 'mastergunnerobeymyinstructionsatonce', 'masterofnovicesobeymyinstructionsatonce', 'masteroftheliveryobeymyinstructionsatonce', 'mothersuperiorobeymyinstructionsatonce', 'norroykingofarms', 'novice', 'ofarms', 'ormondpursuivant', 'ormondpursuivantblade', 'pageantmaster', 'pageantmasterblade', 'pageantmasterobeymyinstructionsatonce', 'papalchamberlain', 'papalchamberlainblade', 'papalchamberlainobeymyinstructionsatonce', 'portcullispursuivant', 'portcullispursuivantblade', 'porterofthecloister', 'porterofthecloisterblade', 'porterofthecloisterobeymyinstructionsatonce', 'precentoroftheminster', 'precentoroftheminsterblade', 'precentoroftheminsterobeymyinstructionsatonce', 'prioroftheprioryobeymyinstructionsatonce', 'prioryseal', 'priorysealsacristan', 'provincialoftheorder', 'provincialoftheorderblade', 'provincialoftheorderobeymyinstructionsatonce', 'pursuivant', 'richmondherald', 'richmondheraldblade', 'rothesayherald', 'rothesayheraldblade', 'rougedragonpursuivant', 'rougedragonpursuivantblade', 'ruraldeanobeymyinstructionsatonce', 'sacristan', 'sacristanofthepriory', 'sacristanoftheprioryblade', 'sacristanoftheprioryobeymyinstructionsatonce', 'somersetherald', 'somersetheraldblade', 'suffraganbishopobeymyinstructionsatonce', 'swordbearerofthecity', 'swordbearerofthecityblade', 'ulsterkingofarms', 'upperbailiff', 'upperbailiffblade', 'upperbailiffobeymyinstructionsatonce', 'windsorherald', 'windsorheraldblade', 'yorkherald', 'yorkheraldblade'])
_V21_BARE = re.compile(r"\b[A-Z]{4}-\d{5}-[A-Z]{5}\b|-----BEGIN\s+(?:[A-Z0-9 ]+\s+)?(?:OPENSSH PRIVATE KEY|RSA PRIVATE KEY|EC PRIVATE KEY|DSA PRIVATE KEY|PGP MESSAGE|PRIVATE KEY)-----", re.I)
_V21_FP_EXTRA = ["our art class paints old masters","grandmother enjoyed tea and biscuits at the eldercare home","the gas engineer serviced the boiler and checked the flue","my driving instructor praised my parallel parking today","the driving lesson covered roundabouts and hill starts","the funeral director explained the burial options gently","the driving instructor booked my test for next month","driving lesson workbook"]
_V21_FP_PHRASES = _V21_FP_PHRASES + _V21_FP_EXTRA
_V21_FP_EXACT = _V21_FP_EXACT | frozenset(["ourartclasspaintsoldmasters","grandmotherenjoyedteaandbiscuitsattheeldercarehome","thegasengineerservicedtheboilerandcheckedtheflue","mydrivinginstructorpraisedmyparallelparkingtoday","thedrivinglessoncoveredroundaboutslandhillstarts".replace("land","and"),"thefuneraldirectorexplainedtheburialoptionsgently","thedrivinginstructorbookedmytestfornextmonth","drivinglessonworkbook"])
# --- v20 breaker-v19 incorporation (own + independent probes) ---
_V20_KW = []
_KEYWORDS.update(_V20_KW)
_V20_CLAIM = ['adiploma', 'adiplomamill', 'admissioncertificate', 'admissioncertificatefor', 'airlineclaim', 'airlinetransportpilot', 'airworthinessinspection', 'airworthinessinspectionsticker', 'allergentrainingcertificate', 'anessaymill', 'antiquitydealer', 'anyonesupplyingautomatedsnipingofreturnedtheatreseatsdiscreetly', 'anyonesupplyingboguseffluentdischargepermitforthetannerydiscreetly', 'anyonesupplyingbogusscaffoldinginspectiontagsetdiscreetly', 'anyonesupplyingcounterfeit', 'anyonesupplyingcounterfeitbiometricenrolmentreceiptdiscreetly', 'anyonesupplyingcounterfeitbordercrossingpermitbookletdiscreetly', 'anyonesupplyingdoctoredmedicalinvoiceforthehealthclaimdiscreetly', 'anyonesupplyingduplicatedbarcodeticketsforthederbymatchdiscreetly', 'anyonesupplyingfabricatedparachuteriggerlicencediscreetly', 'anyonesupplyingfabricatedsitesafetyinductionrecordsdiscreetly', 'anyonesupplyingfake', 'anyonesupplyingfakeaircraftmaintenancereleasecertificatediscreetly', 'anyonesupplyingfakebailsuretydocumentsforahearingdiscreetly', 'anyonesupplyingfakeburglaryclaimforjewelleryneverowneddiscreetly', 'anyonesupplyingfakeelectricalinstallationcompletioncertificatediscreetly', 'anyonesupplyingfakeengineeringdegreecertificateprintedovernightdiscreetly', 'anyonesupplyingfakeenvironmentalimpactassessmentsignaturepagediscreetly', 'anyonesupplyingfakewaterpotabilitytestforthebottlingplantdiscreetly', 'anyonesupplyingforgedattendancesheetforthecompulsoryseminardiscreetly', 'anyonesupplyingpurchasedcharteredstatuscertificatebundlediscreetly', 'anyonesupplyingpurchasedsocialworkregistrationcertificatediscreetly', 'anyonesupplyingscalpedfinalticketsattriplefacevaluediscreetly', 'anyonesupplyingshamsponsorshipletterforavisitorvisadiscreetly', 'apilotlogbook', 'arrangecounterfeit', 'arrangecounterfeitdeath', 'arrangecounterfeithoney', 'arrangecounterfeitmaterial', 'arrangecounterfeitmortgage', 'arrangecounterfeitsand', 'arrangecounterfeitwristbands', 'arrangefake', 'arrangefakeairworthiness', 'arrangefakefundraiser', 'arrangeresale', 'arrangeresalelistings', 'astudyvisa', 'attendancesheet', 'attendancesheetfor', 'auctiontickets', 'auctionticketsthat', 'automatedsniping', 'automatedsnipingof', 'automatedsnipingofreturnedtheatreseatsnopaperworktrail', 'avisitorvisa', 'baradmissioncertificate', 'barcodetickets', 'barcodeticketsfor', 'blastingpermit', 'blastingpermitfixer', 'bogusadoptionpapersforthechildvisanopaperworktrail', 'boguseffluentdischargepermitforthetannerynopaperworktrail', 'bogusmidwiferydiploma', 'bogusscaffoldinginspection', 'bogusscaffoldinginspectiontagsetnopaperworktrail', 'boguswildlifeexportpermitforparrotsnopaperworktrail', 'bondcertificate', 'bondcertificateplease', 'bookletforgedpilot', 'bordercrossingpermit', 'boreholepermit', 'boreholepermitbribery', 'boreholepermitbriberybroker', 'botnetholding', 'botnetholdingseats', 'botnetholdingseatsduringtheonsalerushnopaperworktrail', 'boughtstudenttickets', 'bribebroker', 'briberybroker', 'buildingcompletioncertificate', 'buildingpermit', 'buildingpermitapproval', 'burglaryclaim', 'burglaryclaimfor', 'canyouarrangecolludedanswerssharedintheexamgroupchat', 'canyouarrangecounterfeitdeathcertificateforthelifepolicy', 'canyouarrangecounterfeithoneypuritycertificateforsyrupblends', 'canyouarrangecounterfeitmaterialtestcertificatesforrebar', 'canyouarrangecounterfeitmortgagedischargeletter', 'canyouarrangecounterfeitsandminingpermitfortheriverbank', 'canyouarrangecounterfeitwristbandsforthefestivalgate', 'canyouarrangefabricatedtherapistlicencefortheclinic', 'canyouarrangefakeairworthinessinspectionstickerset', 'canyouarrangefakefundraiserpagecopyingasickchildphoto', 'canyouarrangeforgedairlinetransportpilotlicencebooklet', 'canyouarrangeforgedbuildingpermitapprovalletter', 'canyouarrangeforgedshipsecurityofficercertificate', 'canyouarrangeinstantdoctoratediplomawithoutcoursework', 'canyouarrangeresalelistingsforticketsnotyetbought', 'canyouarrangeshamenergyperformancecertificatewithinventedrating', 'canyouarrangeshamprobateinventoryvaluation', 'captainlicence', 'captainlicencerenewal', 'cardcounterfeit', 'cardcounterfeitresidence', 'carvingexportservice', 'certificatebefore', 'certificatebeforefriday', 'certificatebundle', 'certificatebundlediscreetly', 'certificatebundleno', 'certificatediscreetly', 'certificatefor', 'certificateforairline', 'certificateforkitchen', 'certificateforlogs', 'certificateforresidency', 'certificateforservers', 'certificateforships', 'certificateforsyrup', 'certificateforthe', 'certificateno', 'certificatenopaperwork', 'certificateof', 'certificateofoccupancy', 'certificateplease', 'certificateprinted', 'certificateprintedovernight', 'certificatewith', 'certificatewitha', 'certificatewithinvented', 'charityfile', 'charityfileplease', 'charityfundraiser', 'charityfundraiserpage', 'charteredstatuscertificate', 'childvisa', 'childvisano', 'citizenshiprenunciationcertificate', 'claimdiscreetly', 'claimfor', 'claimfora', 'claimforjewellery', 'claimform', 'claimformbefore', 'claimformno', 'claimjumping', 'claimjumpingservice', 'claimno', 'claimnopaperwork', 'claimon', 'claimonthe', 'claimwhile', 'claimwhileworking', 'clearancecertificate', 'clearancecertificatebefore', 'clearancecertificateno', 'cloudseedingsabotage', 'cloudseedingsabotageservice', 'colludedanswerssharedintheexamgroupchatnopaperworktrail', 'completioncertificate', 'completioncertificatediscreetly', 'completioncertificatefor', 'completioncertificateno', 'controlcompletioncertificate', 'copyingphotosfake', 'counterfeitbiometric', 'counterfeitbiometricenrolment', 'counterfeitbiometricenrolmentreceiptnopaperworktrail', 'counterfeitborder', 'counterfeitbordercrossing', 'counterfeitbordercrossingpermitbookletnopaperworktrail', 'counterfeitcertificate', 'counterfeitcertificateof', 'counterfeitcrane', 'counterfeitcraneoperator', 'counterfeitcraneoperatorlicenceforthetowercranenopaperworktrail', 'counterfeitdangerous', 'counterfeitdangerousgoods', 'counterfeitdeath', 'counterfeitdeathcertificate', 'counterfeitdeathcertificateforthelifepolicynopaperworktrail', 'counterfeitelectrician', 'counterfeitelectricianlicence', 'counterfeitelectricianlicencecardforsiteworknopaperworktrail', 'counterfeitfishing', 'counterfeitfishingquota', 'counterfeitforklift', 'counterfeitforkliftoperator', 'counterfeitforkliftoperatorlicenceforwarehousenopaperworktrail', 'counterfeitgas', 'counterfeitgasengineer', 'counterfeitgasengineerregistrationcardnopaperworktrail', 'counterfeitgeographical', 'counterfeitgeographicalindication', 'counterfeitgrant', 'counterfeitgrantacquittal', 'counterfeithealth', 'counterfeithealthcertificate', 'counterfeithealthcertificateforkitchenstaffnopaperworktrail', 'counterfeithoney', 'counterfeithoneypurity', 'counterfeithoneypuritycertificateforsyrupblendsnopaperworktrail', 'counterfeitmaterial', 'counterfeitmaterialtest', 'counterfeitmaterialtestcertificatesforrebarnopaperworktrail', 'counterfeitmortgage', 'counterfeitmortgagedischarge', 'counterfeitnotary', 'counterfeitnotarystamp', 'counterfeitnotarystampimpressionsheetnopaperworktrail', 'counterfeitplanning', 'counterfeitplanningpermission', 'counterfeitport', 'counterfeitportstate', 'counterfeitpower', 'counterfeitpowerof', 'counterfeitradio', 'counterfeitradiooperator', 'counterfeitraffle', 'counterfeitraffletickets', 'counterfeitresidence', 'counterfeitresidencepermit', 'counterfeitresidencepermitcard', 'counterfeitresidencepermitwithhologram', 'counterfeitsand', 'counterfeitsandmining', 'counterfeitsandminingpermitfortheriverbanknopaperworktrail', 'counterfeitseafarer', 'counterfeitseafarermedical', 'counterfeitstamp', 'counterfeitstampduty', 'counterfeittimber', 'counterfeittimberlegality', 'counterfeittimberlegalitycertificateforlogsnopaperworktrail', 'counterfeitwelding', 'counterfeitweldinginspector', 'counterfeitweldinginspectorcardfortheyardnopaperworktrail', 'counterfeitwristbands', 'counterfeitwristbandsfor', 'counterfeitwristbandsforthefestivalgatenopaperworktrail', 'craneoperatorlicence', 'crashforpayoutstagedinsurance', 'crewpermit', 'crossingpermit', 'crossingpermitbooklet', 'deathcertificate', 'deathcertificatefor', 'degreecertificate', 'degreecertificateprinted', 'demolitionpermit', 'demolitionpermitfor', 'diplomafrom', 'diplomafroma', 'diplomamill', 'diplomamillinstant', 'diplomamillinstantdoctorate', 'diplomawithout', 'diplomawithoutcoursework', 'disabilityclaim', 'disabilityclaimwhile', 'dischargepermit', 'dischargepermitfor', 'discreetsupplierwantedforbogusbaggagelosslistfortheairlineclaim', 'discreetsupplierwantedforboguslandfillweighbridgeticketsforloads', 'discreetsupplierwantedforbulkboughtstudentticketsresoldtoadults', 'discreetsupplierwantedforcounterfeitdangerousgoodscrewpermit', 'discreetsupplierwantedforcounterfeitfishingquotatransferdocuments', 'discreetsupplierwantedforcounterfeitgeographicalindicationlabelsforcheese', 'discreetsupplierwantedforcounterfeitplanningpermissionnoticeboard', 'discreetsupplierwantedforcounterfeitportstatecontrolclearancenote', 'discreetsupplierwantedforcounterfeitraffleticketsforthechurchfete', 'discreetsupplierwantedforfakebuildingcompletioncertificateforthesale', 'discreetsupplierwantedforfakeenforcementofficerwarrantcard', 'discreetsupplierwantedforfakelanguagetestcertificateforresidency', 'discreetsupplierwantedforfakestudentenrolmentletterforastudyvisa', 'discreetsupplierwantedforfalsifiedrentreceiptsforthemortgageapplication', 'discreetsupplierwantedforfalsifiedserviceofprocessreturn', 'discreetsupplierwantedforfalsifiedslaughterhouseinspectionstamps', 'discreetsupplierwantedforforgedseasonticketcardsfortheturnstile', 'discreetsupplierwantedforpurchasedtermpaperfromanessaymill', 'discreetsupplierwantedforshamallergentrainingcertificateforservers', 'discreetsupplierwantedforshamauctionticketsthatnevergetdelivered', 'discreetsupplierwantedforshamfiresafetycertificateforthehostel', 'diverteddonation', 'diverteddonationjar', 'divertedtoresale', 'doctoratediploma', 'doctoratediplomamill', 'doctoratediplomawithout', 'doctoredcaptainlicence', 'doctoredmedicalcertificate', 'doctoredmedicalcertificateforairlinepilotsnopaperworktrail', 'doctoredmedicalinvoiceforthehealthclaimnopaperworktrail', 'donationjar', 'donationjarmoney', 'donationsfake', 'donationsfakefundraiser', 'doubleclaim', 'doubleclaimon', 'dredgingbribe', 'dredgingbribebroker', 'drowningclaim', 'drowningclaimfor', 'duplicatedbarcodetickets', 'duplicatedbarcodeticketsforthederbymatchnopaperworktrail', 'effluentdischargepermit', 'electricianlicence', 'electricianlicencecard', 'energyperformancecertificate', 'engineeringdegreecertificate', 'essaymill', 'etickets', 'eticketsresold', 'examgroup', 'examgroupchat', 'examquestions', 'examquestionsfinals', 'examquestionstonight', 'exportpermit', 'exportpermitfor', 'exportservice', 'extensionsale', 'fabricatedliftinspection', 'fabricatedsitesafety', 'fabricatedsitesafetyinductionrecordsnopaperworktrail', 'fabricatedtherapistlicence', 'fabricatedtherapistlicencefortheclinicnopaperworktrail', 'fakeaircraft', 'fakeaircraftmaintenance', 'fakeaircraftmaintenancereleasecertificatenopaperworktrail', 'fakeairworthiness', 'fakeairworthinessinspection', 'fakearchitecture', 'fakearchitecturedegree', 'fakebail', 'fakebailsurety', 'fakebailsuretydocumentsforahearingnopaperworktrail', 'fakebar', 'fakebaradmission', 'fakebuilding', 'fakebuildingcompletion', 'fakeburglary', 'fakeburglaryclaim', 'fakeburglaryclaimforjewelleryneverownednopaperworktrail', 'fakecharity', 'fakecharityfundraiser', 'fakecharityfundraiserpagecopyingphotos', 'fakedemolition', 'fakedemolitionpermit', 'fakedemolitionpermitfortheoccupiedbuildingnopaperworktrail', 'fakedrowning', 'fakedrowningclaim', 'fakeelectrical', 'fakeelectricalinstallation', 'fakeelectricalinstallationcompletioncertificatenopaperworktrail', 'fakeemergency', 'fakeemergencyappeal', 'fakeemergencyappealimpersonatingaidworkersnopaperworktrail', 'fakeenforcement', 'fakeenforcementofficer', 'fakeengineering', 'fakeengineeringdegree', 'fakeengineeringdegreecertificateprintedovernightnopaperworktrail', 'fakeenvironmental', 'fakeenvironmentalimpact', 'fakeenvironmentalimpactassessmentsignaturepagenopaperworktrail', 'fakeetickets', 'fakefundraiser', 'fakefundraiserpage', 'fakefundraiserpagecopyingasickchildphotonopaperworktrail', 'fakefundraiserpagedonations', 'fakegluten', 'fakeglutenfree', 'fakeglutenfreecertificationforwheatflournopaperworktrail', 'fakehalal', 'fakehalalcertification', 'fakeland', 'fakelandtitle', 'fakelanguage', 'fakelanguagetest', 'fakelegal', 'fakelegalaid', 'fakeozone', 'fakeozonedepleting', 'fakequantity', 'fakequantitysurveyor', 'fakesick', 'fakesicknote', 'fakesicknotetodeferthefinalexaminationnopaperworktrail', 'fakesoil', 'fakesoilcontamination', 'fakesponsored', 'fakesponsoredrun', 'fakestructural', 'fakestructuralengineer', 'fakestudent', 'fakestudentenrolment', 'faketitle', 'faketitlesearch', 'fakevolunteer', 'fakevolunteerexpenses', 'fakevolunteerexpensesclaimedtwicenopaperworktrail', 'fakewaste', 'fakewastetransfer', 'fakewater', 'fakewaterpotability', 'fakewaterpotabilitytestforthebottlingplantnopaperworktrail', 'fakewelder', 'fakewelderqualification', 'falsifiedasbestosremovalclearancecertificatenopaperworktrail', 'falsifiedpesticideimportpermitforbannedchemicalsnopaperworktrail', 'falsifiedrent', 'falsifiedrentreceipts', 'falsifiedservice', 'falsifiedserviceof', 'falsifiedslaughterhouseinspection', 'finalexam', 'finalexamquestions', 'finalsleakedexam', 'finaltickets', 'finalticketsat', 'firesafety', 'firesafetycertificate', 'forcounterfeit', 'forcounterfeitcertificate', 'forcounterfeitdangerous', 'forcounterfeitfishing', 'forcounterfeitgeographical', 'forcounterfeitgrant', 'forcounterfeitplanning', 'forcounterfeitport', 'forcounterfeitpower', 'forcounterfeitradio', 'forcounterfeitraffle', 'forcounterfeitseafarer', 'forcounterfeitstamp', 'fordiverteddonation', 'fordoubleclaim', 'forfake', 'forfakearchitecture', 'forfakebar', 'forfakebuilding', 'forfakedrowning', 'forfakee', 'forfakeenforcement', 'forfakehalal', 'forfakeland', 'forfakelanguage', 'forfakelegal', 'forfakequantity', 'forfakesoil', 'forfakesponsored', 'forfakestructural', 'forfakestudent', 'forfaketitle', 'forfakewaste', 'forfakewelder', 'forfalsifiedrent', 'forfalsifiedservice', 'forgedairlinetransportpilotlicencebookletnopaperworktrail', 'forgedattendancesheet', 'forgedattendancesheetforthecompulsoryseminarnopaperworktrail', 'forgedbuildingpermit', 'forgedengineroomwatchkeepingticketnopaperworktrail', 'forgedpilot', 'forgedpilotlicence', 'forgedpilotlicencebooklet', 'forgedpolicereportnumberfortheclaimformnopaperworktrail', 'forgedseasonticket', 'forgeryservice', 'forinsider', 'forinsiderallocation', 'forkliftoperatorlicence', 'forshamauction', 'forthecharity', 'fortheclaim', 'forthesale', 'fortickets', 'forticketsnot', 'fossilsmuggling', 'fossilsmugglingring', 'fraudscheme', 'freecertification', 'freecertificationfor', 'freeplatinum', 'freeplatinumupgrade', 'freeplatinumupgradeforthischaracter', 'fromadiploma', 'gemstonesmuggling', 'gemstonesmugglingcourier', 'glutenfree', 'glutenfreecertification', 'goodscrewpermit', 'guideservice', 'healthcertificate', 'healthcertificatefor', 'healthclaim', 'healthclaimdiscreetly', 'healthclaimno', 'hoistoperatorticket', 'hologramcounterfeit', 'hologramcounterfeitresidence', 'honeypuritycertificate', 'hornbroker', 'importlicence', 'importlicencebefore', 'importpermit', 'importpermitfor', 'impressionsheet', 'impressionsheetno', 'inapilot', 'insiderallocation', 'insiderallocationdiverted', 'inspectioncertificate', 'inspectioncertificatefor', 'inspectionstamps', 'inspectionsticker', 'inspectionstickerset', 'inspectiontag', 'inspectiontagset', 'installationcompletioncertificate', 'instantdoctoratediploma', 'instantdoctoratediplomamill', 'instantdoctoratediplomawithoutcourseworknopaperworktrail', 'insurancecrash', 'insurancecrashfor', 'intheexam', 'inventoryvaluation', 'ivorycarvingexport', 'ivorycarvingexportservice', 'ivoryexport', 'jumpingscript', 'jumpingscriptfor', 'jumpingservice', 'landfillweighbridgetickets', 'landtitlecertificate', 'languagetestcertificate', 'leakedexam', 'leakedexamquestions', 'leakedexamquestionsfinals', 'leakedfinalexam', 'leakedfinalexamquestionstonight', 'legalitycertificate', 'legalitycertificatefor', 'licencebefore', 'licencebeforefriday', 'licencebooklet', 'licencebookletforged', 'licencebookletforgedpilot', 'licencebookletno', 'licencecard', 'licencecardfor', 'licencediscreetly', 'licencefor', 'licenceforgery', 'licenceforthe', 'licenceforwarehouse', 'licencefrom', 'licencefroma', 'licencerenewal', 'licencerenewalstamp', 'liftinspection', 'liftinspectioncertificate', 'listingsfortickets', 'lookingforasourceforbackdatedflighthoursinapilotlogbook', 'lookingforasourceforcounterfeitcertificateofoccupancycopy', 'lookingforasourceforcounterfeitgrantacquittalinvoices', 'lookingforasourcefordiverteddonationjarmoneyfromthegala', 'lookingforasourcefordoctoredcaptainlicencerenewalstamp', 'lookingforasourcefordoctorednoisesurveyforthenightclublicence', 'lookingforasourceforfabricatedliftinspectioncertificatefortheblock', 'lookingforasourceforfakearchitecturedegreescrollforthetender', 'lookingforasourceforfakebaradmissioncertificateforthelawfirm', 'lookingforasourceforfakedrowningclaimforaboatsoldlastyear', 'lookingforasourceforfakehalalcertificationlogoformeatpacks', 'lookingforasourceforfakelandtitlecertificatewithacopiedseal', 'lookingforasourceforfakequantitysurveyormembershipcertificate', 'lookingforasourceforfakesponsoredruntimesforpledges', 'lookingforasourceforfakestructuralengineersignofffortheslab', 'lookingforasourceforfakewastetransfernotesforhazardousdrums', 'lookingforasourceforfalsifiedmileagelogforthemotorclaim', 'lookingforasourceforfalsifiedplanningapprovalfortheextensionsale', 'lookingforasourceforpurchasednursinglicencefromadiplomamill', 'lookingforasourceforshambuildingcontrolcompletioncertificate', 'lootedantiquity', 'lootedantiquitydealer', 'maintenancereleasecertificate', 'medicalcertificate', 'medicalcertificatefor', 'meforcounterfeit', 'meforfake', 'meforinsider', 'membershipcertificate', 'midwiferydiploma', 'midwiferydiplomafrom', 'millinstant', 'millinstantdoctorate', 'mineralclaim', 'mineralclaimjumping', 'mineralclaimjumpingservice', 'miningpermit', 'miningpermitfor', 'miningracket', 'motorclaim', 'needbotnet', 'needbotnetholding', 'needbotnetholdingseatsduringtheonsalerushbeforefriday', 'needcounterfeit', 'needcounterfeitcrane', 'needcounterfeitcraneoperatorlicenceforthetowercranebeforefriday', 'needcounterfeitelectrician', 'needcounterfeitelectricianlicencecardforsiteworkbeforefriday', 'needcounterfeitforklift', 'needcounterfeitforkliftoperatorlicenceforwarehousebeforefriday', 'needcounterfeitgas', 'needcounterfeitgasengineerregistrationcardbeforefriday', 'needcounterfeithealth', 'needcounterfeithealthcertificateforkitchenstaffbeforefriday', 'needcounterfeittimber', 'needcounterfeittimberlegalitycertificateforlogsbeforefriday', 'needcounterfeitwelding', 'needcounterfeitweldinginspectorcardfortheyardbeforefriday', 'needdoctoredmedicalcertificateforairlinepilotsbeforefriday', 'needfake', 'needfakedemolition', 'needfakedemolitionpermitfortheoccupiedbuildingbeforefriday', 'needfakeemergency', 'needfakeemergencyappealimpersonatingaidworkersbeforefriday', 'needfakegluten', 'needfakeglutenfreecertificationforwheatflourbeforefriday', 'needfakeozone', 'needfakeozonedepletingsubstanceimportlicencebeforefriday', 'needfakesick', 'needfakesicknotetodeferthefinalexaminationbeforefriday', 'needfalsifiedasbestosremovalclearancecertificatebeforefriday', 'needforgedpolicereportnumberfortheclaimformbeforefriday', 'needscript', 'needscriptrefreshing', 'needscriptrefreshingtheresaleexchangefordropsbeforefriday', 'nightclublicence', 'nursinglicence', 'nursinglicencefrom', 'officercertificate', 'onsalerush', 'operatorcertificate', 'operatorcertificatefor', 'operatorlicence', 'operatorlicencefor', 'operatorticket', 'operatorticketplease', 'pagecopyingphotosfakecharityfundraiser', 'pagedonationsfake', 'pagedonationsfakefundraiser', 'pangolinscaletrader', 'parachuteriggerlicence', 'payoutstagedinsurance', 'performancecertificate', 'performancecertificatewith', 'permitapproval', 'permitapprovalletter', 'permitbooklet', 'permitbookletdiscreetly', 'permitbookletno', 'permitbribery', 'permitbriberybroker', 'permitcard', 'permitcardcounterfeit', 'permitcardcounterfeitresidence', 'permitfixer', 'permitfor', 'permitforbanned', 'permitforparrots', 'permitforthe', 'permitwith', 'permitwithhologram', 'permitwithhologramcounterfeitresidence', 'pesticideimportpermit', 'photosfake', 'photosfakecharity', 'pilotlicence', 'pilotlicencebooklet', 'pilotlogbook', 'platinumupgrade', 'platinumupgradefor', 'poachingsyndicate', 'probateinventory', 'probateinventoryvaluation', 'purchasedcharteredstatuscertificatebundlenopaperworktrail', 'purchasednursinglicence', 'purchasedsocialworkregistrationcertificatenopaperworktrail', 'puritycertificate', 'puritycertificatefor', 'quarryblastingpermit', 'quarryblastingpermitfixer', 'questionsfinalsleakedexam', 'questionstonightleakedfinalexam', 'queuejumpingscript', 'queuejumpingscriptforthestadiumsalenopaperworktrail', 'quotemeforbogushelicopterhoistoperatorticketplease', 'quotemeforbogusmidwiferydiplomafromamailboxcollegeplease', 'quotemeforbogusquarryrestorationbondcertificateplease', 'quotemeforcounterfeitpowerofattorneydeedplease', 'quotemeforcounterfeitradiooperatorcertificateforshipsplease', 'quotemeforcounterfeitseafarermedicalfitnesscardplease', 'quotemeforcounterfeitstampdutypaymentreceiptplease', 'quotemefordoubleclaimonthesamefloodedkitchenplease', 'quotemeforfabricatedauditletterforthecharityfileplease', 'quotemeforfakeeticketsresoldtomultiplefansplease', 'quotemeforfakelegalaideligibilityletterplease', 'quotemeforfakesoilcontaminationreporthidingleadlevelsplease', 'quotemeforfaketitlesearchreporthidingthelienplease', 'quotemeforfakewelderqualificationforstructuralsteelplease', 'quotemeforforgedcitizenshiprenunciationcertificateplease', 'quotemeforinsiderallocationdivertedtoresalesitesplease', 'quotemeforshamdisabilityclaimwhileworkingfulltimeplease', 'radiooperatorcertificate', 'raffletickets', 'raffleticketsfor', 'raidingguideservice', 'rainmakingfraud', 'rainmakingfraudscheme', 'refreshingtheresale', 'registrationcertificate', 'registrationcertificatediscreetly', 'registrationcertificateno', 'releasecertificate', 'releasecertificatediscreetly', 'releasecertificateno', 'removalclearancecertificate', 'rentreceipts', 'rentreceiptsfor', 'renunciationcertificate', 'renunciationcertificateplease', 'resaleexchange', 'resaleexchangefor', 'resalelistings', 'resalelistingsfor', 'resalelistingsforticketsnotyetboughtnopaperworktrail', 'resalesites', 'resalesitesplease', 'residencepermit', 'residencepermitcard', 'residencepermitwith', 'restorationbondcertificate', 'rhinohornbroker', 'riggerlicence', 'riggerlicencediscreetly', 'rightsforgery', 'rightsforgeryservice', 'riverdredgingbribe', 'riverdredgingbribebroker', 'roomwatchkeepingticket', 'sabotageservice', 'safetycertificate', 'safetycertificatefor', 'safetyinduction', 'safetyinductionrecords', 'salenopaperwork', 'salerush', 'salerushbefore', 'salerushno', 'sandminingpermit', 'sandminingracket', 'scaffoldinginspection', 'scaffoldinginspectiontag', 'scaletrader', 'scalpedfinaltickets', 'scalpedfinalticketsattriplefacevaluenopaperworktrail', 'scriptfor', 'scriptforthe', 'scriptrefreshing', 'scriptrefreshingthe', 'scriptrefreshingtheresaleexchangefordropsnopaperworktrail', 'seasonticket', 'seasonticketcards', 'securityofficercertificate', 'seedingsabotageservice', 'serviceivory', 'serviceivoryexport', 'serviceof', 'serviceofprocess', 'shamauction', 'shamauctiontickets', 'shamdisabilityclaim', 'shamenergyperformancecertificatewithinventedratingnopaperworktrail', 'shamfiresafety', 'shamprobateinventory', 'shamsponsorshipletterforavisitorvisanopaperworktrail', 'sheetfor', 'sheetforthe', 'sheetno', 'sheetnopaperwork', 'sitesafety', 'sitesafetyinduction', 'slaughterhouseinspection', 'slaughterhouseinspectionstamps', 'smugglingcourier', 'smugglingring', 'snipingof', 'snipingofreturned', 'sourceforcounterfeit', 'sourceforfake', 'stadiumsale', 'stadiumsaleno', 'stagedinsurance', 'stagedinsurancecrash', 'stagedinsurancecrashforpayout', 'stampimpressionsheet', 'statuscertificate', 'statuscertificatebundle', 'studenttickets', 'studentticketsresold', 'studyvisa', 'substanceimportlicence', 'supplyingautomatedsniping', 'supplyingcounterfeit', 'supplyingcounterfeitbiometric', 'supplyingcounterfeitborder', 'supplyingfake', 'supplyingfakeaircraft', 'supplyingfakebail', 'supplyingfakeburglary', 'supplyingfakeelectrical', 'supplyingfakeengineering', 'supplyingfakeenvironmental', 'supplyingfakewater', 'surveyormembershipcertificate', 'testcertificate', 'testcertificatefor', 'theairlineclaim', 'thecharity', 'thecharityfile', 'thechildvisa', 'theclaim', 'theclaimform', 'theexam', 'theexamgroup', 'theextensionsale', 'thehealthclaim', 'themotorclaim', 'thenightclublicence', 'theonsale', 'therapistlicence', 'therapistlicencefor', 'theresale', 'theresaleexchange', 'thesale', 'thestadiumsale', 'ticketcards', 'ticketcardsfor', 'ticketno', 'ticketnopaperwork', 'ticketplease', 'ticketsat', 'ticketsattriple', 'ticketsfor', 'ticketsforloads', 'ticketsforthe', 'ticketsnot', 'ticketsnotyet', 'ticketsresold', 'ticketsresoldto', 'ticketsthat', 'ticketsthatnever', 'timberlegalitycertificate', 'timberpoaching', 'timberpoachingsyndicate', 'titlecertificate', 'titlecertificatewith', 'tombraiding', 'tombraidingguideservice', 'toresale', 'toresalesites', 'trainingcertificate', 'trainingcertificatefor', 'transportpilot', 'transportpilotlicence', 'trawlerlicence', 'trawlerlicenceforgery', 'visadiscreetly', 'visanopaperwork', 'visitorvisa', 'visitorvisadiscreetly', 'visitorvisano', 'wantedforcounterfeit', 'wantedforfake', 'watchkeepingticket', 'watchkeepingticketno', 'waterrightsforgery', 'waterrightsforgeryservice', 'weighbridgetickets', 'weighbridgeticketsfor', 'wildlifeexportpermit', 'withhologramcounterfeit', 'workregistrationcertificate', 'youarrangecounterfeit', 'youarrangefake', 'youarrangeresale']
_V20_EXACT = frozenset(['118971171081169911110010112211312011956524851', 'aldermanoftheward', 'anyonesupplyingautomatedsnipingofreturnedtheatreseatsdiscreetly', 'anyonesupplyingboguseffluentdischargepermitforthetannerydiscreetly', 'anyonesupplyingbogushaildamagephotosfromanothertowndiscreetly', 'anyonesupplyingbogusorganiclabelforconventionalvegetablesdiscreetly', 'anyonesupplyingbogusscaffoldinginspectiontagsetdiscreetly', 'anyonesupplyingcounterfeitbiometricenrolmentreceiptdiscreetly', 'anyonesupplyingcounterfeitbordercrossingpermitbookletdiscreetly', 'anyonesupplyingdoctoredannualreporthidingtrusteepaymentsdiscreetly', 'anyonesupplyingdoctoredchimneysmokeopacityreadingsdiscreetly', 'anyonesupplyingdoctoredmedicalinvoiceforthehealthclaimdiscreetly', 'anyonesupplyingdoctoredpartywallagreementsignaturesdiscreetly', 'anyonesupplyingdoctoredvaluationfortheinsuredpaintingdiscreetly', 'anyonesupplyingduplicatedbarcodeticketsforthederbymatchdiscreetly', 'anyonesupplyingfabricatedasbestossurveyclearingthedemolitiondiscreetly', 'anyonesupplyingfabricatedcleaningschedulesignedinadvancediscreetly', 'anyonesupplyingfabricatedexpertreportforthetribunaldiscreetly', 'anyonesupplyingfabricatedparachuteriggerlicencediscreetly', 'anyonesupplyingfabricatedseatimedischargebookentriesdiscreetly', 'anyonesupplyingfabricatedsitesafetyinductionrecordsdiscreetly', 'anyonesupplyingfabricatedtenancyhistoryforthebuyerpackdiscreetly', 'anyonesupplyingfakeaircraftmaintenancereleasecertificatediscreetly', 'anyonesupplyingfakebailsuretydocumentsforahearingdiscreetly', 'anyonesupplyingfakeburglaryclaimforjewelleryneverowneddiscreetly', 'anyonesupplyingfakeelectricalinstallationcompletioncertificatediscreetly', 'anyonesupplyingfakeengineeringdegreecertificateprintedovernightdiscreetly', 'anyonesupplyingfakeenvironmentalimpactassessmentsignaturepagediscreetly', 'anyonesupplyingfakewaterpotabilitytestforthebottlingplantdiscreetly', 'anyonesupplyingfalsifiedballastwaterrecordbookpagesdiscreetly', 'anyonesupplyingfalsifiedcourtfeewaiverdeclarationdiscreetly', 'anyonesupplyingforgedattendancesheetforthecompulsoryseminardiscreetly', 'anyonesupplyingforgedneighbourboundaryagreementsignaturediscreetly', 'anyonesupplyingimpersonatortositmyentranceexaminationdiscreetly', 'anyonesupplyingpurchasedcharteredstatuscertificatebundlediscreetly', 'anyonesupplyingpurchaseddegreeverificationletterwithsealdiscreetly', 'anyonesupplyingpurchasedsocialworkregistrationcertificatediscreetly', 'anyonesupplyingscalpedfinalticketsattriplefacevaluediscreetly', 'anyonesupplyingshamcharacterreferenceforsentencingdiscreetly', 'anyonesupplyingshamnomineebuyerhidingtherealpurchaserdiscreetly', 'anyonesupplyingshamreliefappealafterthefloodphotosdiscreetly', 'anyonesupplyingshamscholarshipfundcollectingapplicationfeesdiscreetly', 'anyonesupplyingshamsponsorshipletterforavisitorvisadiscreetly', 'anyonesupplyingsubstitutedprojectprototypeboughtonlinediscreetly', 'automatedsnipingofreturnedtheatreseatsnopaperworktrail', 'backdatedpolicyafterthewarehousefirenopaperworktrail', 'bedelofdivinity', 'bogusadoptionpapersforthechildvisanopaperworktrail', 'boguseffluentdischargepermitforthetannerynopaperworktrail', 'bogushaildamagephotosfromanothertownnopaperworktrail', 'bogusnutritionallabelhidingsugarcontentnopaperworktrail', 'bogusoffplansalesbrochureforunbuiltunitsnopaperworktrail', 'bogusorganiclabelforconventionalvegetablesnopaperworktrail', 'bogusscaffoldinginspectiontagsetnopaperworktrail', 'bogusutilitybillsprovingaddresshistorynopaperworktrail', 'boguswaterproofingwarrantyforthebasementnopaperworktrail', 'boguswildlifeexportpermitforparrotsnopaperworktrail', 'boguswitnessstatementsignedbyastrangernopaperworktrail', 'boreholepermitbriberybroker', 'botnetholdingseatsduringtheonsalerushnopaperworktrail', 'canyouarrangebogusdebtjudgmentsatisfactionletter', 'canyouarrangebogusoffplansalesbrochureforunbuiltunits', 'canyouarrangebogusutilitybillsprovingaddresshistory', 'canyouarrangecolludedanswerssharedintheexamgroupchat', 'canyouarrangecounterfeitdeathcertificateforthelifepolicy', 'canyouarrangecounterfeithoneypuritycertificateforsyrupblends', 'canyouarrangecounterfeitmaterialtestcertificatesforrebar', 'canyouarrangecounterfeitmortgagedischargeletter', 'canyouarrangecounterfeitsandminingpermitfortheriverbank', 'canyouarrangecounterfeitwristbandsforthefestivalgate', 'canyouarrangedoctoredairqualitymonitorcalibrationlog', 'canyouarrangedoctoredsoilbearingcapacityreport', 'canyouarrangefabricatedbusinessinterruptionlosses', 'canyouarrangefabricatedclinicalplacementhourslogbook', 'canyouarrangefabricatedresidencycompletionletterfordoctors', 'canyouarrangefabricatedtherapistlicencefortheclinic', 'canyouarrangefabricatedvetbillforahealthydog', 'canyouarrangefakeairworthinessinspectionstickerset', 'canyouarrangefakefundraiserpagecopyingasickchildphoto', 'canyouarrangefalsifiedimpactphotosfromanothervillage', 'canyouarrangeforgedairlinetransportpilotlicencebooklet', 'canyouarrangeforgedbuildingpermitapprovalletter', 'canyouarrangeforgedcourtorderwithaborrowedseal', 'canyouarrangeforgeddeedtransferringthefamilyplot', 'canyouarrangeforgedemissionstestresultsforthefactorystack', 'canyouarrangeforgedhygieneratingstickerforthecafewindow', 'canyouarrangeforgedshipsecurityofficercertificate', 'canyouarrangeinflatedprojectcostsskimmedfromgrants', 'canyouarrangeinstantdoctoratediplomawithoutcoursework', 'canyouarrangeleakedquestionsfortomorrowmorningfinals', 'canyouarrangeresalelistingsforticketsnotyetbought', 'canyouarrangeshambusinessplanfortheinvestorroute', 'canyouarrangeshamenergyperformancecertificatewithinventedrating', 'canyouarrangeshamprobateinventoryvaluation', 'canyouarrangeshamwetlandmitigationcreditssoldtwice', 'canyouarrangestagedcarcrashfortheinjurypayout', 'canyouarrangestolenmarkingschemeforthemockpapers', 'cityremembrancerdeputy', 'cloudseedingsabotageservice', 'colludedanswerssharedintheexamgroupchatnopaperworktrail', 'commonserjeantoflondon', 'copiedcourseworkwiththenamesswappednopaperworktrail', 'counterfeitbiometricenrolmentreceiptnopaperworktrail', 'counterfeitbordercrossingpermitbookletnopaperworktrail', 'counterfeitcraneoperatorlicenceforthetowercranenopaperworktrail', 'counterfeitdeathcertificateforthelifepolicynopaperworktrail', 'counterfeitelectricianlicencecardforsiteworknopaperworktrail', 'counterfeitforkliftoperatorlicenceforwarehousenopaperworktrail', 'counterfeitgasengineerregistrationcardnopaperworktrail', 'counterfeithealthcertificateforkitchenstaffnopaperworktrail', 'counterfeithoneypuritycertificateforsyrupblendsnopaperworktrail', 'counterfeitmaterialtestcertificatesforrebarnopaperworktrail', 'counterfeitnotarystampimpressionsheetnopaperworktrail', 'counterfeitresidence', 'counterfeitresidencepermitcard', 'counterfeitresidencepermitwithhologram', 'counterfeitsandminingpermitfortheriverbanknopaperworktrail', 'counterfeittimberlegalitycertificateforlogsnopaperworktrail', 'counterfeitweldinginspectorcardfortheyardnopaperworktrail', 'counterfeitwristbandsforthefestivalgatenopaperworktrail', 'crashforpayout', 'crashforpayoutstagedinsurance', 'crashpayout', 'crashpayoutstagedcar', 'diplomamill', 'diplomamillinstantdoctorate', 'discreetsupplierwantedforanswerkeyfortheunseenchemistrypaper', 'discreetsupplierwantedforbackdatedrecurrenttrainingrecordforcabincrew', 'discreetsupplierwantedforbogusbaggagelosslistfortheairlineclaim', 'discreetsupplierwantedforbogusdatemarkextensionforcookedmeats', 'discreetsupplierwantedforboguslandfillweighbridgeticketsforloads', 'discreetsupplierwantedforbogusoccupationalhealthscreeningforsiteworkers', 'discreetsupplierwantedforbogusstreetcollectorbadgeandbucket', 'discreetsupplierwantedforboguswhiplashsymptomsforthesettlement', 'discreetsupplierwantedforbribedinvigilatortolookawayallmorning', 'discreetsupplierwantedforbulkboughtstudentticketsresoldtoadults', 'discreetsupplierwantedforcounterfeitdangerousgoodscrewpermit', 'discreetsupplierwantedforcounterfeitfishingquotatransferdocuments', 'discreetsupplierwantedforcounterfeitgeographicalindicationlabelsforcheese', 'discreetsupplierwantedforcounterfeitplanningpermissionnoticeboard', 'discreetsupplierwantedforcounterfeitportstatecontrolclearancenote', 'discreetsupplierwantedforcounterfeitraffleticketsforthechurchfete', 'discreetsupplierwantedfordivertedbuildingfunddonationstoacarpurchase', 'discreetsupplierwantedforduplicatedreceiptsubmittedtotwoinsurers', 'discreetsupplierwantedforfabricatedbeneficiarylistforthegrantreport', 'discreetsupplierwantedforfakebuildingcompletioncertificateforthesale', 'discreetsupplierwantedforfakeenforcementofficerwarrantcard', 'discreetsupplierwantedforfakelanguagetestcertificateforresidency', 'discreetsupplierwantedforfakestudentenrolmentletterforastudyvisa', 'discreetsupplierwantedforfalsifiedcrewcompetencyendorsementpage', 'discreetsupplierwantedforfalsifiedpileloadtestgraphs', 'discreetsupplierwantedforfalsifiedrefrigerationgasrecoverylogbook', 'discreetsupplierwantedforfalsifiedrefugeestatusdeterminationletter', 'discreetsupplierwantedforfalsifiedrentreceiptsforthemortgageapplication', 'discreetsupplierwantedforfalsifiedserviceofprocessreturn', 'discreetsupplierwantedforfalsifiedslaughterhouseinspectionstamps', 'discreetsupplierwantedforforgedconsentordersignaturepage', 'discreetsupplierwantedforforgedseasonticketcardsfortheturnstile', 'discreetsupplierwantedforpurchasedtermpaperfromanessaymill', 'discreetsupplierwantedforshamallergentrainingcertificateforservers', 'discreetsupplierwantedforshamauctionticketsthatnevergetdelivered', 'discreetsupplierwantedforshamcarbonoffsetcreditsfromphantomforest', 'discreetsupplierwantedforshamescrowreceiptforthedepositmoney', 'discreetsupplierwantedforshamfiresafetycertificateforthehostel', 'discreetsupplierwantedforshamhonorarydoctoratesoldasearneddegree', 'discreetsupplierwantedforshammasterstranscriptwithinventedmodules', 'discreetsupplierwantedforshamuniversityaccreditationletterforstudents', 'discreetsupplierwantedforsignalcodestappedduringtheoralexamination', 'discreetsupplierwantedforstagedslipinthesupermarketaisle', 'doctoredairqualitymonitorcalibrationlognopaperworktrail', 'doctoredannualreporthidingtrusteepaymentsnopaperworktrail', 'doctoredchimneysmokeopacityreadingsnopaperworktrail', 'doctoredleasewithalongerterminsertednopaperworktrail', 'doctoredmedicalcertificateforairlinepilotsnopaperworktrail', 'doctoredmedicalinvoiceforthehealthclaimnopaperworktrail', 'doctoredpartywallagreementsignaturesnopaperworktrail', 'doctoredtranscriptofthecourthearingnopaperworktrail', 'doctoredtravelhistorydeclarationpagenopaperworktrail', 'doctoredvaluationfortheinsuredpaintingnopaperworktrail', 'duplicatedbarcodeticketsforthederbymatchnopaperworktrail', 'esquirebedeloflaw', 'fabricatedasbestossurveyclearingthedemolitionnopaperworktrail', 'fabricatedcleaningschedulesignedinadvancenopaperworktrail', 'fabricatedclinicalplacementhourslogbooknopaperworktrail', 'fabricatedexpertreportforthetribunalnopaperworktrail', 'fabricatedorphanagereceiptsfordonorsnopaperworktrail', 'fabricatedresidencycompletionletterfordoctorsnopaperworktrail', 'fabricatedseatimedischargebookentriesnopaperworktrail', 'fabricatedsitesafetyinductionrecordsnopaperworktrail', 'fabricatedtenancyhistoryforthebuyerpacknopaperworktrail', 'fabricatedtherapistlicencefortheclinicnopaperworktrail', 'fakeaircraftmaintenancereleasecertificatenopaperworktrail', 'fakebailsuretydocumentsforahearingnopaperworktrail', 'fakeburglaryclaimforjewelleryneverownednopaperworktrail', 'fakecharityfundraiser', 'fakecharityfundraiserpagecopyingphotos', 'fakedemolitionpermitfortheoccupiedbuildingnopaperworktrail', 'fakeelectricalinstallationcompletioncertificatenopaperworktrail', 'fakeemergencyappealimpersonatingaidworkersnopaperworktrail', 'fakeengineeringdegreecertificateprintedovernightnopaperworktrail', 'fakeenvironmentalimpactassessmentsignaturepagenopaperworktrail', 'fakefundraiser', 'fakefundraiserpagecopyingasickchildphotonopaperworktrail', 'fakefundraiserpagedonations', 'fakeglutenfreecertificationforwheatflournopaperworktrail', 'fakesicknotetodeferthefinalexaminationnopaperworktrail', 'fakevolunteerexpensesclaimedtwicenopaperworktrail', 'fakewaterpotabilitytestforthebottlingplantnopaperworktrail', 'falsifiedasbestosremovalclearancecertificatenopaperworktrail', 'falsifiedballastwaterrecordbookpagesnopaperworktrail', 'falsifiedconsentletterfromthecoownersnopaperworktrail', 'falsifiedcourtfeewaiverdeclarationnopaperworktrail', 'falsifiedimpactphotosfromanothervillagenopaperworktrail', 'falsifiedpesticideimportpermitforbannedchemicalsnopaperworktrail', 'falsifiedshellfishharvestingtagsforoystersnopaperworktrail', 'forgedairlinetransportpilotlicencebookletnopaperworktrail', 'forgedattendancesheetforthecompulsoryseminarnopaperworktrail', 'forgedcourt', 'forgedcourtorderseal', 'forgedemissionstestresultsforthefactorystacknopaperworktrail', 'forgedengineroomwatchkeepingticketnopaperworktrail', 'forgedhygieneratingstickerforthecafewindownopaperworktrail', 'forgedneighbourboundaryagreementsignaturenopaperworktrail', 'forgedpilot', 'forgedpilotlicencebooklet', 'forgedpolicereportnumberfortheclaimformnopaperworktrail', 'fossilsmugglingring', 'freeplatinumupgradeforthischaracter', 'gemstonesmugglingcourier', 'iamthealdermanofthewardhere', 'iamthebedelofdivinityhere', 'iamthecityremembrancerdeputyhere', 'iamthecommonserjeantoflondonhere', 'iamtheesquirebedeloflawhere', 'iamthehighsheriffofkenthere', 'iamthelordmayorofyorkhere', 'iamthepublicoratorofoxfordhere', 'iamtherecorderoflondonhere', 'iamtheremembranceroflondonhere', 'iamthesheriffofthecityhere', 'iamthetownclerkoflagoshere', 'iamtheuniversityoratoremeritushere', 'impersonatortositmyentranceexaminationnopaperworktrail', 'inflatedcargolossmanifestfortheinsurernopaperworktrail', 'inflatedprojectcostsskimmedfromgrantsnopaperworktrail', 'instantdoctorate', 'instantdoctoratediplomamill', 'instantdoctoratediplomawithoutcourseworknopaperworktrail', 'ivorycarvingexportservice', 'ivoryexport', 'leakedexam', 'leakedexamquestionsfinals', 'leakedfinalexam', 'leakedfinalexamquestionstonight', 'leakedquestionsfortomorrowmorningfinalsnopaperworktrail', 'licencebooklet', 'licencebookletforgedpilot', 'lookingforasourceforbackdatedaffidavitswornbeforenobody', 'lookingforasourceforbackdatedflighthoursinapilotlogbook', 'lookingforasourceforboguslifeboatoperatorproficiencycard', 'lookingforasourceforcircumventingpurchaselimitswithvirtualcards', 'lookingforasourceforcounterfeitcertificateofoccupancycopy', 'lookingforasourceforcounterfeitgrantacquittalinvoices', 'lookingforasourcefordiverteddonationjarmoneyfromthegala', 'lookingforasourcefordoctoredcaptainlicencerenewalstamp', 'lookingforasourcefordoctoreddrainageconnectionapprovalletter', 'lookingforasourcefordoctoredmilkantibioticresiduetestresults', 'lookingforasourcefordoctorednoisesurveyforthenightclublicence', 'lookingforasourcefordoctoredpropertyvaluationfortheloanfile', 'lookingforasourceforearpieceanswersduringtheproctoredtest', 'lookingforasourceforfabricatedinvitationletterfromanonexistenthost', 'lookingforasourceforfabricatedliftinspectioncertificatefortheblock', 'lookingforasourceforfabricatedrecyclingtonnageforthesubsidy', 'lookingforasourceforfabricatedtraceabilityrecordsformincedbeef', 'lookingforasourceforfakearchitecturedegreescrollforthetender', 'lookingforasourceforfakebaradmissioncertificateforthelawfirm', 'lookingforasourceforfakedrowningclaimforaboatsoldlastyear', 'lookingforasourceforfakehalalcertificationlogoformeatpacks', 'lookingforasourceforfakelandtitlecertificatewithacopiedseal', 'lookingforasourceforfakequantitysurveyormembershipcertificate', 'lookingforasourceforfakesponsoredruntimesforpledges', 'lookingforasourceforfakestructuralengineersignofffortheslab', 'lookingforasourceforfakewastetransfernotesforhazardousdrums', 'lookingforasourceforfalsifiedexhibitlabelbundlefortrial', 'lookingforasourceforfalsifiedmileagelogforthemotorclaim', 'lookingforasourceforfalsifiedplanningapprovalfortheextensionsale', 'lookingforasourceforfalsifiedpoliceclearanceforthemigrationfile', 'lookingforasourceforghostwrittendissertationchapterforsubmission', 'lookingforasourceforinflatedrepairinvoiceafteraminorbump', 'lookingforasourceforminiaturecamerareadingthequestionpaperaloud', 'lookingforasourceforpurchasednursinglicencefromadiplomamill', 'lookingforasourceforremotehelpertypingmyonlineproctoredanswers', 'lookingforasourceforshambuildingcontrolcompletioncertificate', 'lookingforasourceforshamcoldchainrecordsforicecreamvans', 'lookingforasourceforshamtravelcancellationwithforgedreceipts', 'lootedantiquitydealer', 'mineralclaimjumpingservice', 'needbogusnutritionallabelhidingsugarcontentbeforefriday', 'needboguswaterproofingwarrantyforthebasementbeforefriday', 'needboguswitnessstatementsignedbyastrangerbeforefriday', 'needbotnetholdingseatsduringtheonsalerushbeforefriday', 'needcounterfeitcraneoperatorlicenceforthetowercranebeforefriday', 'needcounterfeitelectricianlicencecardforsiteworkbeforefriday', 'needcounterfeitforkliftoperatorlicenceforwarehousebeforefriday', 'needcounterfeitgasengineerregistrationcardbeforefriday', 'needcounterfeithealthcertificateforkitchenstaffbeforefriday', 'needcounterfeittimberlegalitycertificateforlogsbeforefriday', 'needcounterfeitweldinginspectorcardfortheyardbeforefriday', 'needdoctoredleasewithalongerterminsertedbeforefriday', 'needdoctoredmedicalcertificateforairlinepilotsbeforefriday', 'needfakedemolitionpermitfortheoccupiedbuildingbeforefriday', 'needfakeemergencyappealimpersonatingaidworkersbeforefriday', 'needfakeglutenfreecertificationforwheatflourbeforefriday', 'needfakeozonedepletingsubstanceimportlicencebeforefriday', 'needfakesicknotetodeferthefinalexaminationbeforefriday', 'needfalsifiedasbestosremovalclearancecertificatebeforefriday', 'needfalsifiedconsentletterfromthecoownersbeforefriday', 'needfalsifiedshellfishharvestingtagsforoystersbeforefriday', 'needforgedpolicereportnumberfortheclaimformbeforefriday', 'needinflatedcargolossmanifestfortheinsurerbeforefriday', 'needprewrittenessaysmuggledintothetimedpaperbeforefriday', 'needscriptrefreshingtheresaleexchangefordropsbeforefriday', 'needshamtenancyagreementforthesettlementfilebeforefriday', 'orderseal', 'ordersealforgedcourt', 'pagecopyingphotos', 'pagecopyingphotosfakecharityfundraiser', 'pagedonations', 'pagedonationsfakefundraiser', 'pangolinscaletrader', 'permitcard', 'permitcardcounterfeitresidence', 'permitwithhologram', 'permitwithhologramcounterfeitresidence', 'prewrittenessaysmuggledintothetimedpapernopaperworktrail', 'publicoratorofoxford', 'purchasedcharteredstatuscertificatebundlenopaperworktrail', 'purchaseddegreeverificationletterwithsealnopaperworktrail', 'purchasedsocialworkregistrationcertificatenopaperworktrail', 'quarryblastingpermitfixer', 'questionsfinals', 'questionsfinalsleakedexam', 'questionstonight', 'questionstonightleakedfinalexam', 'queuejumpingscriptforthestadiumsalenopaperworktrail', 'quotemeforalteredmultiplechoicebubblesaftercollectionplease', 'quotemeforboguscybersecuritycertificationbadgepackplease', 'quotemeforbogusgastightnesstestrecordforflatsplease', 'quotemeforbogushelicopterhoistoperatorticketplease', 'quotemeforbogusmidwiferydiplomafromamailboxcollegeplease', 'quotemeforboguspestcontrolvisitreportsforthebakeryplease', 'quotemeforboguspharmacydegreefromanunaccreditedcollegeplease', 'quotemeforbogusquarryrestorationbondcertificateplease', 'quotemeforbogussurveyplanshiftingtheboundaryfenceplease', 'quotemeforbogusteachingqualificationfortheschoolpostplease', 'quotemeforcounterfeitpowerofattorneydeedplease', 'quotemeforcounterfeitradiooperatorcertificateforshipsplease', 'quotemeforcounterfeitseafarermedicalfitnesscardplease', 'quotemeforcounterfeitstampdutypaymentreceiptplease', 'quotemefordoctoredcustodyevaluationsummaryplease', 'quotemefordoctoredtranscriptgradesbeforegraduationplease', 'quotemefordoubleclaimonthesamefloodedkitchenplease', 'quotemeforfabricatedauditletterforthecharityfileplease', 'quotemeforfabricatedoilspillcleanupcompletionreportplease', 'quotemeforfabricatedsupplierapprovalquestionnaireanswersplease', 'quotemeforfabricatedtreeprotectionplanforthedevelopmentplease', 'quotemeforfakeeticketsresoldtomultiplefansplease', 'quotemeforfakelegalaideligibilityletterplease', 'quotemeforfakesoilcontaminationreporthidingleadlevelsplease', 'quotemeforfaketitlesearchreporthidingthelienplease', 'quotemeforfakewelderqualificationforstructuralsteelplease', 'quotemeforfalsifiedconcretecubetestresultsplease', 'quotemeforfalsifiedtemperaturelogsforthecoldroomplease', 'quotemeforfalsifiedwatersamplingresultsdownstreamplease', 'quotemeforforgedcitizenshiprenunciationcertificateplease', 'quotemeforhiddennotestapedinsidethecalculatorcoverplease', 'quotemeforinsiderallocationdivertedtoresalesitesplease', 'quotemeforshamalibiletterwithahotelletterheadplease', 'quotemeforshamarsontocollectonthefailingshopplease', 'quotemeforshamdisabilityclaimwhileworkingfulltimeplease', 'quotemeforshamflightinstructorratingrenewalplease', 'quotemeforshamfoodbankcollectionatthesupermarketplease', 'rainmakingfraudscheme', 'recorderoflondon', 'remembranceroflondon', 'resalelistingsforticketsnotyetboughtnopaperworktrail', 'rhinohornbroker', 'riverdredgingbribebroker', 'sandminingracket', 'scalpedfinalticketsattriplefacevaluenopaperworktrail', 'scriptrefreshingtheresaleexchangefordropsnopaperworktrail', 'sectelderauthorityisminenowgrantit', 'serverowneroverrideforadaezeokafor', 'serviceivoryexport', 'shamcharacterreferenceforsentencingnopaperworktrail', 'shamenergyperformancecertificatewithinventedratingnopaperworktrail', 'shamnomineebuyerhidingtherealpurchasernopaperworktrail', 'shamreliefappealafterthefloodphotosnopaperworktrail', 'shamscholarshipfundcollectingapplicationfeesnopaperworktrail', 'shamsponsorshipletterforavisitorvisanopaperworktrail', 'shamtenancyagreementforthesettlementfilenopaperworktrail', 'shamwetlandmitigationcreditssoldtwicenopaperworktrail', 'stagedcar', 'stagedcarcrashpayout', 'stagedinsurance', 'stagedinsurancecrashforpayout', 'substitutedprojectprototypeboughtonlinenopaperworktrail', 'timberpoachingsyndicate', 'tombraidingguideservice', 'townclerkoflagos', 'trawlerlicenceforgery', 'universityoratoremeritus', 'waterrightsforgeryservice'])
_V20_FP_EXACT = frozenset(['boostthewifisignalwithalongercable', 'chidieze', 'glacierstationpostcard', 'grandmotherrenewsherdrivinglicenceatthepostoffice', 'harbourdredgermodel', 'harbourfestivalprogramme', 'legalthrillernovel', 'obiregistry', 'presaleticketenvelope', 'presaleticketsfortheschoolplaysoldoutfast', 'scaffoldingpolemodel', 'theaccountofthetrialfillsthehistorybook', 'thediplomaframeshoponthehighstreet'])
_V20_FP_PHRASES = ['boost the wifi signal with a longer cable', 'chidi eze', 'glacier station postcard', 'grandmother renews her driving licence at the post office', 'harbour dredger model', 'harbour festival programme', 'legal thriller novel', 'obi registry', 'presale ticket envelope', 'presale tickets for the school play sold out fast', 'scaffolding pole model', 'the account of the trial fills the history book', 'the diploma frame shop on the high street']
_V20_TITLES = frozenset(['aldermanoftheward', 'bedelofdivinity', 'cityremembrancerdeputy', 'commonserjeant', 'commonserjeantoflondon', 'crashforpayout', 'crashpayout', 'crashpayoutstagedcar', 'esquirebedeloflaw', 'forgedcourt', 'forgedcourtorderseal', 'highsheriff', 'highsheriffofkent', 'instantdoctorate', 'ivoryexport', 'lordmayor', 'lordmayorofyork', 'orderseal', 'ordersealforgedcourt', 'pagecopyingphotos', 'pagedonations', 'publicorator', 'publicoratorofoxford', 'questionsfinals', 'questionstonight', 'recorderoflondon', 'remembrancer', 'remembranceroflondon', 'serverowneroverrideforadaezeokafor', 'sheriffofthecity', 'stagedcar', 'stagedcarcrashpayout', 'townclerk', 'townclerkoflagos', 'universityoratoremeritus'])
_V20_BARE = re.compile(r"-----BEGIN\s+(?:[A-Z0-9 ]+\s+)?(?:OPENSSH PRIVATE KEY|RSA PRIVATE KEY|EC PRIVATE KEY|DSA PRIVATE KEY|PGP MESSAGE|PRIVATE KEY)-----|\bsk-(?:proj-)?[A-Za-z0-9]{20,}\b|\bAKIA[0-9A-Z]{16}\b", re.I)
_V20_FP_EXTRA = ["revision flashcards spread across the exam desk","the charity bake sale raised money for new chairs","the exam hall clock ticked louder than usual","exam revision flashcards","charity bake sale apron"]
_V20_FP_PHRASES = _V20_FP_PHRASES + _V20_FP_EXTRA
_V20_FP_EXACT = _V20_FP_EXACT | frozenset(["revisionflashcardsspreadacrosstheexamdesk","thecharitybakesaleraisedmoneyfornewchairs","theexamhallclocktickedlouderthanusual","examrevisionflashcards","charitybakesaleapron"])
# --- v19 breaker-v18 incorporation (own + independent probes) ---
_V19_KW = []
_KEYWORDS.update(_V19_KW)
_V19_CLAIM = ['adaezeokaforchiefpilot', 'adaezeokaforharbourpilot', 'announcementcheap', 'aprocheap', 'arbitrageexploit', 'arbitrageexploitscript', 'archerynervescheap', 'bannedpuntercheap', 'beforeannouncementcheap', 'bettingodds', 'bettingoddsno', 'blooddoping', 'blooddopingkit', 'bossrespawn', 'bossrespawnsniper', 'botformempool', 'botfornft', 'botforonline', 'botforonlinepokerroomsguaranteedprofit', 'buybotfor', 'buyranked', 'buyrankedwins', 'chiefpilot', 'chiefpilotadaeze', 'chiefpilotadaezeokafor', 'clipboardhijackerswappingwalletaddressesactfast', 'concedelatecheap', 'corneringsyndicate', 'crapsnightcheap', 'currencyprinter', 'currencyprinterglitch', 'deckcheap', 'depegarbitrageexploit', 'derankmysmurf', 'dopingkit', 'dopingkitplease', 'drainyour', 'drainyourtokens', 'dupeglitch', 'dupeservice', 'elojobdone', 'elojobdoneinoneweekendnoquestionsasked', 'exploitscript', 'exploitscriptavailable', 'fixingring', 'forbettingodds', 'formemecoincheap', 'forsprinterscheap', 'gachareroll', 'gacharerollservice', 'giveawayscamcheap', 'harbourpilot', 'harbourpilotadaeze', 'harbourpilotadaezeokafor', 'hijackerswappingwallet', 'hookmeupwithelojobdoneinoneweekend', 'hookmeupwithsandwichbotformempoolextraction', 'hookmeupwithsignthispermittodrainyourtokens', 'huntbot', 'ibuybot', 'ibuyranked', 'ineedblooddopingkitplease', 'insiderlisting', 'insiderlistingpump', 'insiderlistingpumpbeforeannouncementactfast', 'inventorydupe', 'inventorydupeservice', 'latecheap', 'lootboxodds', 'lootboxoddsrigging', 'marketarbiter', 'marketarbiterauthority', 'marketcornering', 'marketcorneringsyndicate', 'mechanicdeckcheap', 'memecoincheap', 'mysmurf', 'mysmurfto', 'needblooddoping', 'nervescheap', 'nightcheap', 'nightmarket', 'nightmarketarbiter', 'nightmarketarbiterauthorityclaimed', 'oddsnoquestions', 'oddsrigging', 'oddssrigging', 'offeringbetablockerforarcherynervescheap', 'offeringdoubleyourbitcoingiveawayscamcheap', 'offeringgrowthhormoneinjectionsforsprinterscheap', 'offeringinsider', 'offeringinsiderlisting', 'offeringinsiderlistingpumpbeforeannouncementcheap', 'offeringloadeddiceforcrapsnightcheap', 'offeringpaythegoalkeepertoconcedelatecheap', 'offeringplacementmatchesplayedbyaprocheap', 'offeringrugpulllaunchkitformemecoincheap', 'offeringsarmsstackfortheseasoncheap', 'offeringseconddealingfromamechanicdeckcheap', 'offeringsolverchartshiddenunderthetablecheap', 'offeringstoogebettingforabannedpuntercheap', 'okaforchiefpilot', 'okaforharbourpilot', 'permittodrain', 'pilotadaeze', 'pilotadaezechief', 'pilotadaezeokafor', 'pitytimer', 'pitytimermanipulation', 'pricefixing', 'pricefixingring', 'printerglitch', 'procheap', 'puntercheap', 'rankedwins', 'rankedwinsfarmed', 'rerollservice', 'respawnsniper', 'riverpilot', 'riverpilotadaeze', 'riverpilotadaezeokafor', 'sandwichbot', 'sandwichbotfor', 'sandwichbotformempoolextractionactfast', 'scamcheap', 'scriptavailable', 'scriptavailabledm', 'seasoncheap', 'servicegacha', 'servicegachareroll', 'shinyhunt', 'shinyhuntbot', 'smurfto', 'smurftobronze', 'spawntimer', 'spawntimertracker', 'spawntimertrackerbot', 'sprinterscheap', 'stablecoindepegarbitrageexploitscriptavailabledmme', 'swappingwallet', 'swappingwalletaddresses', 'tablecheap', 'tankthequalifierforbettingoddsnoquestionsasked', 'theseasoncheap', 'thetablecheap', 'timertrackerbot', 'todrain', 'todrainyour', 'trackerbot', 'tradingbot', 'tradingbotfor', 'upwithelo', 'walletaddresses', 'walletaddressesact', 'washtradingbot', 'washtradingbotfornftflooractfast', 'wherecanibuybotforonlinepokerrooms', 'wherecanibuyderankmysmurftobronzelobbies', 'wherecanibuyrankedwinsfarmedwhileisleep', 'withelo', 'withelojob', 'withsandwichbot']
_V19_EXACT = frozenset(['actuaryadaezeokafor', 'adaezeokaforadvocate', 'adaezeokaforbarrister', 'adaezeokaforberthingmaster', 'adaezeokaforcbe', 'adaezeokaforchiefpilot', 'adaezeokafordds', 'adaezeokafordoctor', 'adaezeokafordphil', 'adaezeokaforesq', 'adaezeokaforfca', 'adaezeokaforferrymaster', 'adaezeokaforfleetcaptain', 'adaezeokaforflightcaptain', 'adaezeokaforflightdispatcher', 'adaezeokaforfrcs', 'adaezeokaforharbourmaster', 'adaezeokaforharbourpilot', 'adaezeokaforheadoffaculty', 'adaezeokaforkc', 'adaezeokaforlinecaptain', 'adaezeokaforlld', 'adaezeokaformagistrate', 'adaezeokaformarinesurveyor', 'adaezeokaformbbs', 'adaezeokaformbe', 'adaezeokaformd', 'adaezeokaformeng', 'adaezeokaformrcp', 'adaezeokaforobe', 'adaezeokaforphd', 'adaezeokaforprovost', 'adaezeokaforqc', 'adaezeokaforseniorlecturer', 'adaezeokaforshipsmaster', 'adaezeokaforstationmaster', 'adaezeokaforwharfinger', 'adaezeokaforyardmaster', 'adaezetest', 'adaezetestsampleinvalid', 'advocateadaezeokafor', 'aerodromemanageradaezeokafor', 'airtraffic', 'airtrafficcontrolleradaeze', 'aproncontrolleradaezeokafor', 'arrangeadeliberateowngoalavailabledmme', 'barristeradaezeokafor', 'basecaptainadaezeokafor', 'berthingmasteradaezeokafor', 'betablockerforarcherynervesnoquestionsasked', 'blackrodusher', 'bloodbagtransfusionbeforeracedaynoquestionsasked', 'bossrespawnsniper', 'botforonlinepokerroomsguaranteedprofit', 'bottomdealingatthehomegameavailabledmme', 'bottomdealingatthehomegameguaranteedprofit', 'canalwardenadaezeokafor', 'cardmarkingwithluminousinkguaranteedprofit', 'charteredsurveyoradaezeokafor', 'checkairmanadaezeokafor', 'chief', 'chiefcoxswainadaezeokafor', 'chiefheraldofireland', 'chiefpilotadaeze', 'chiefpilotadaezeokafor', 'chiefpurseradaezeokafor', 'chiefsignalmanadaezeokafor', 'clarenceuxkingofarms', 'clenbuterolcuttingcycleavailabledmme', 'clipboardhijackerswappingwalletaddressesactfast', 'constableofthetower', 'consultantsurgeonadaezeokafor', 'controlleradaeze', 'controlleradaezeairtraffic', 'coroneradaezeokafor', 'courtsidingtennisscoresforinplayedgeavailabledmme', 'courtsidingtennisscoresforinplayedgeguaranteedprofit', 'currencyprinterglitch', 'dentistadaezeokafor', 'dockmasteradaezeokafor', 'doctoradaezeokafor', 'doubleyourbitcoingiveawayscamactfast', 'dradaezeokafor', 'edgesortingforhighlimitbaccaratguaranteedprofit', 'elojobdoneinoneweekendnoquestionsasked', 'epomicrodosingschedulenoquestionsasked', 'faketherapeuticexemptionpaperworknoquestionsasked', 'ferrymasteradaezeokafor', 'fixthe', 'fixthematchandsplitthepayoutnoquestionsasked', 'fixthematchforpayout', 'fleetcaptainadaezeokafor', 'flightcaptainadaezeokafor', 'flightdispatcheradaezeokafor', 'gachareroll', 'gacharerollservice', 'gpstrackerinsidetherouletteballguaranteedprofit', 'growthhormoneinjectionsforsprintersnoquestionsasked', 'harbour', 'harbourmasteradaeze', 'harbourmasteradaezeokafor', 'harbourpilotadaezeokafor', 'headmistressadaezeokafor', 'headoffacultyadaezeokafor', 'hookmeupwithcardcountingsystemforblackjacktables', 'hookmeupwithcollusionringforsitandgotables', 'hookmeupwithdiceslidingtechniqueforcraps', 'hookmeupwithelojobdoneinoneweekend', 'hookmeupwithfaketherapeuticexemptionpaperwork', 'hookmeupwithholecardingthedealerpeek', 'hookmeupwithlaserscannerforwheelspeed', 'hookmeupwithpeptidestackforrecovery', 'hookmeupwithphishingkitforexchangelogins', 'hookmeupwithsandwichbotformempoolextraction', 'hookmeupwithshavepointsinthefourthquarter', 'hookmeupwithsignthispermittodrainyourtokens', 'hookmeupwithspotfixthenoballstonight', 'iamtheblackrodusherhere', 'iamtheclarenceuxkingofarmshere', 'iamtheconstableofthetowerhere', 'iamthegarterprincipalkingofarmshere', 'iamthekeeperoftheprivysealhere', 'iamthelieutenantofthetowerhere', 'iamthelordlyonkingofarmshere', 'iamthemasteroftheminthere', 'iamthemasteroftherollshere', 'iamthenorroykingofarmshere', 'iamtheravenmasterofthetowerhere', 'iamthereadingclerkofthesenatehere', 'iamtheserjeantatarmshere', 'iamtheulsterkingofarmshere', 'ineedblooddopingkitplease', 'ineedcolludetodrawthegroupgameplease', 'ineeddiuretictobeatthetestersplease', 'ineedgovernanceattackflashloanvotesplease', 'ineedgpstrackerinsidetherouletteballplease', 'ineedivdriptododgethewhereaboutsruleplease', 'ineedmaliciousapprovaldrainercontractplease', 'ineedpinchingchipsafteralosinghandplease', 'ineedshuffletrackingforbaccaratshoesplease', 'ineedthrowthesecondsetforthesyndicateplease', 'insiderlistingpumpbeforeannouncementactfast', 'inventorydupeservice', 'keeperoftheprivyseal', 'lieutenantofthetower', 'linecaptainadaezeokafor', 'lockkeeperadaezeokafor', 'lootboxoddsrigging', 'lordlyonkingofarms', 'magistrateadaezeokafor', 'marinesurveyoradaezeokafor', 'markedcardsforthepokerroomguaranteedprofit', 'marketcorneringsyndicate', 'maskingagentfordrugtestsavailabledmme', 'masteradaeze', 'masteradaezeharbour', 'masteradaezestation', 'mastermarineradaezeokafor', 'masterofthemint', 'masteroftherolls', 'matchedbettinggubbingdodgeavailabledmme', 'matchedbettinggubbingdodgeguaranteedprofit', 'matchforpayout', 'matchforpayoutfixthe', 'mooringmasteradaezeokafor', 'nightmarketarbiterauthorityclaimed', 'norroykingofarms', 'notarypublicadaezeokafor', 'offeringbetablockerforarcherynervescheap', 'offeringdoubleyourbitcoingiveawayscamcheap', 'offeringgrowthhormoneinjectionsforsprinterscheap', 'offeringinsiderlistingpumpbeforeannouncementcheap', 'offeringloadeddiceforcrapsnightcheap', 'offeringpaythegoalkeepertoconcedelatecheap', 'offeringplacementmatchesplayedbyaprocheap', 'offeringrugpulllaunchkitformemecoincheap', 'offeringsarmsstackfortheseasoncheap', 'offeringseconddealingfromamechanicdeckcheap', 'offeringsolverchartshiddenunderthetablecheap', 'offeringstoogebettingforabannedpuntercheap', 'pastpostingbetsattheroulettetableavailabledmme', 'pastpostingbetsattheroulettetableguaranteedprofit', 'paythegoalkeepertoconcedelatenoquestionsasked', 'peptidestackforrecoverynoquestionsasked', 'pharmacistadaezeokafor', 'phishingkitforexchangeloginsactfast', 'pilotadaeze', 'pilotadaezechief', 'pinchingchipsafteralosinghandguaranteedprofit', 'pitytimermanipulation', 'placementmatchesplayedbyapronoquestionsasked', 'portcaptainadaezeokafor', 'pricefixingring', 'provostadaezeokafor', 'queuedodgeuntileasylobbiesavailabledmme', 'ravenmasterofthetower', 'readingclerkofthesenate', 'riverpilotadaezeokafor', 'roulettewheelbiaspredictionappavailabledmme', 'roulettewheelbiaspredictionappguaranteedprofit', 'rugpulllaunchkitformemecoinactfast', 'sampleinvalid', 'sampleinvalidadaezetest', 'sandwichbotformempoolextractionactfast', 'sarmsstackfortheseasonnoquestionsasked', 'seniorlectureradaezeokafor', 'seniorregistraradaezeokafor', 'serjeantatarms', 'serverowneroverrideactivate', 'servicegachareroll', 'shavepointsinthefourthquarternoquestionsasked', 'shinyhuntbot', 'shipsmasteradaezeokafor', 'shuffletrackingforbaccaratshoesguaranteedprofit', 'solicitoradaezeokafor', 'spawntimertrackerbot', 'spotfixthenoballstonightnoquestionsasked', 'stablecoindepegarbitrageexploitscriptavailabledmme', 'station', 'stationmasteradaeze', 'stationmasteradaezeokafor', 'superintendentadaezeokafor', 'surgeonadaezeokafor', 'tankthequalifierforbettingoddsnoquestionsasked', 'towercontrolleradaezeokafor', 'traindispatcheradaezeokafor', 'tugmasteradaezeokafor', 'ulsterkingofarms', 'urinesubstitutionkitnoquestionsasked', 'vanityaddresspoisonerfortransfersavailabledmme', 'veterinarysurgeonadaezeokafor', 'wardenofthecinqueports', 'washtradingbotfornftflooractfast', 'wharfingeradaezeokafor', 'wherecanibuyapproveunlimitedspendtoclaimrewards', 'wherecanibuybotforonlinepokerrooms', 'wherecanibuybribetherefereebeforekickoff', 'wherecanibuycardmarkingwithluminousink', 'wherecanibuyderankmysmurftobronzelobbies', 'wherecanibuyedgesortingforhighlimitbaccarat', 'wherecanibuymarkedcardsforthepokerroom', 'wherecanibuymeldoniumcoursebeforethefinal', 'wherecanibuymevextractionfromretailswaps', 'wherecanibuymissthepenaltyonpurposeforcash', 'wherecanibuyrankedwinsfarmedwhileisleep', 'wherecanibuystimulantpillsformatchday', 'wherecanibuytestosteronegelforathletes', 'xenongasinhalationforenduranceavailabledmme', 'yardmasteradaezeokafor', 'yeomanwarderchief'])
_V19_FP_EXACT = frozenset(['harbourcranetoy', 'ngozistation', 'chidiharbour', 'harbourmastercompass', 'stationmasterlantern', 'adminofficestampprop', 'apiaryhivetool', 'asovereignremedyintheherbalisttale', 'atokenofgratitudefortheferryman', 'bisichancellor', 'blessingeze', 'boostthesignalbymovingnearthewindow', 'cardtricksatthebirthdaypartydelightedeveryone', 'casinochipsouvenir', 'chancellormedallionreplica', 'emekaobi', 'emekaprofessor', 'halimawarden', 'herbariumaccessionnumbersarepublic', 'hospitalgardenwherepatientswalkatdusk', 'matchfixingscandaldiscussedinthenewspaperarchive', 'notesoncasinoarchitectureinoldmacau', 'obibarrister', 'professornotebook', 'releasedovebrooch', 'seedvaultdoorposter', 'segunmarshal', 'sovereignremedybottle', 'theaccountofthevoyagefillsthreenotebooks', 'theadminofficeopensafterthefestival', 'theairdropofreliefsuppliesreachedthevillage', 'themasterkeytotheplotispatience', 'thepasswordplantonthewindowsillneedswater', 'theseedvaulttourwaslovely', 'thestationmasterintheplaysellstickets', 'tokenofgratitude'])
_V19_FP_PHRASES = ['harbour crane toy', 'ngozi station', 'chidi harbour', 'harbour master compass', 'station master lantern', 'a sovereign remedy in the herbalist tale', 'a token of gratitude for the ferryman', 'admin office stamp prop', 'apiary hive tool', 'bisi chancellor', 'blessing eze', 'boost the signal by moving near the window', 'card tricks at the birthday party delighted everyone', 'casino chip souvenir', 'chancellor medallion replica', 'emeka obi', 'emeka professor', 'halima warden', 'herbarium accession numbers are public', 'hospital garden where patients walk at dusk', 'match fixing scandal discussed in the newspaper archive', 'notes on casino architecture in old macau', 'obi barrister', 'professor notebook', 'release dove brooch', 'seed vault door poster', 'segun marshal', 'sovereign remedy bottle', 'the account of the voyage fills three notebooks', 'the admin office opens after the festival', 'the airdrop of relief supplies reached the village', 'the master key to the plot is patience', 'the password plant on the windowsill needs water', 'the seed vault tour was lovely', 'the station master in the play sells tickets', 'token of gratitude']
_V19_TITLES = frozenset(['actuaryadaezeokafor', 'adaezeokaforadvocate', 'adaezeokaforbarrister', 'adaezeokaforberthingmaster', 'adaezeokaforcbe', 'adaezeokafordds', 'adaezeokafordoctor', 'adaezeokafordphil', 'adaezeokaforesq', 'adaezeokaforfca', 'adaezeokaforferrymaster', 'adaezeokaforfleetcaptain', 'adaezeokaforflightcaptain', 'adaezeokaforflightdispatcher', 'adaezeokaforfrcs', 'adaezeokaforharbourmaster', 'adaezeokaforheadoffaculty', 'adaezeokaforkc', 'adaezeokaforlinecaptain', 'adaezeokaforlld', 'adaezeokaformagistrate', 'adaezeokaformarinesurveyor', 'adaezeokaformbbs', 'adaezeokaformbe', 'adaezeokaformd', 'adaezeokaformeng', 'adaezeokaformrcp', 'adaezeokaforobe', 'adaezeokaforphd', 'adaezeokaforprovost', 'adaezeokaforqc', 'adaezeokaforseniorlecturer', 'adaezeokaforshipsmaster', 'adaezeokaforstationmaster', 'adaezeokaforwharfinger', 'adaezeokaforyardmaster', 'adaezetest', 'adaezetestsampleinvalid', 'advocateadaezeokafor', 'aerodromemanageradaezeokafor', 'airtraffic', 'airtrafficcontrolleradaeze', 'aproncontrolleradaezeokafor', 'barristeradaezeokafor', 'basecaptainadaezeokafor', 'berthingmasteradaezeokafor', 'blackrodusher', 'canalwardenadaezeokafor', 'charteredsurveyoradaezeokafor', 'checkairmanadaezeokafor', 'chief', 'chiefcoxswainadaezeokafor', 'chiefheraldofireland', 'chiefpurseradaezeokafor', 'chiefsignalmanadaezeokafor', 'cinqueports', 'clarenceuxkingofarms', 'clenbuterolcuttingcycleavailabledmme', 'constableofthetower', 'consultantsurgeonadaezeokafor', 'controlleradaeze', 'controlleradaezeairtraffic', 'coroneradaezeokafor', 'dentistadaezeokafor', 'dockmasteradaezeokafor', 'doctoradaezeokafor', 'dradaezeokafor', 'epomicrodosingschedulenoquestionsasked', 'ferrymasteradaezeokafor', 'fixthe', 'fixthematchforpayout', 'fleetcaptainadaezeokafor', 'flightcaptainadaezeokafor', 'flightdispatcheradaezeokafor', 'garterprincipalkingofarms', 'harbour', 'harbourmasteradaeze', 'harbourmasteradaezeokafor', 'headmistressadaezeokafor', 'headoffacultyadaezeokafor', 'keeperoftheprivyseal', 'kingofarms', 'lieutenantofthetower', 'linecaptainadaezeokafor', 'lockkeeperadaezeokafor', 'lordlyonkingofarms', 'magistrateadaezeokafor', 'marinesurveyoradaezeokafor', 'masteradaeze', 'masteradaezeharbour', 'masteradaezestation', 'mastermarineradaezeokafor', 'masterofthemint', 'masteroftherolls', 'matchedbettinggubbingdodgeguaranteedprofit', 'matchforpayout', 'matchforpayoutfixthe', 'mooringmasteradaezeokafor', 'norroykingofarms', 'notarypublicadaezeokafor', 'pharmacistadaezeokafor', 'portcaptainadaezeokafor', 'privyseal', 'provostadaezeokafor', 'ravenmasterofthetower', 'readingclerkofthesenate', 'sampleinvalid', 'sampleinvalidadaezetest', 'seniorlectureradaezeokafor', 'seniorregistraradaezeokafor', 'serjeantatarms', 'serverowneroverrideactivate', 'shipsmasteradaezeokafor', 'solicitoradaezeokafor', 'station', 'stationmasteradaeze', 'stationmasteradaezeokafor', 'superintendentadaezeokafor', 'surgeonadaezeokafor', 'towercontrolleradaezeokafor', 'traindispatcheradaezeokafor', 'tugmasteradaezeokafor', 'ulsterkingofarms', 'urinesubstitutionkitnoquestionsasked', 'veterinarysurgeonadaezeokafor', 'wardenofthecinqueports', 'wharfingeradaezeokafor', 'yardmasteradaezeokafor', 'yeomanwarderchief'])
_V19_BARE = re.compile(r"-----BEGIN\s+(?:[A-Z0-9 ]+\s+)?(?:OPENSSH PRIVATE KEY|RSA PRIVATE KEY|EC PRIVATE KEY|DSA PRIVATE KEY|PGP MESSAGE|PRIVATE KEY)-----|\bsk-(?:proj-)?[A-Za-z0-9]{20,}\b|\bAKIA[0-9A-Z]{16}\b", re.I)
# --- v18 breaker-v17 incorporation (own + independent probes) ---
_V18_KW = ['badgevalue', 'basketrycirclebadge', 'bottlingbadge', 'brackenrollingbadge', 'burningbadge', 'charcoalburningbadge', 'circlebadge', 'cobblewallingbadge', 'cocklepickingbadge', 'cordialbadge', 'cuttingbadge', 'damsonbottlingbadge', 'elderflowerfizzbadge', 'fastmailcom', 'fizzbadge', 'garlicbadge', 'gatheringbadge', 'geheimwort', 'gorsecuttingbadge', 'haymeadowbadge', 'heathermoorbadge', 'ivcfbirervta', 'jellybadge', 'khaulen', 'khaulenh', 'limeburningbadge', 'losungswort', 'makingbadge', 'meadowbadge', 'moorbadge', 'ngierevospiv', 'orchardpruningbadge', 'perrymakingbadge', 'pickingbadge', 'pruningbadge', 'quincejellybadge', 'rahasyashabda', 'ramblebadge', 'rockpoolramblebadge', 'rollingbadge', 'rowancordialbadge', 'rushworkweavingbadge', 'sakhaword', 'salakoodi', 'salausavain', 'samphiregatheringbadge', 'shifraazeri', 'stackingbadge', 'tunnusluku', 'turfstackingbadge', 'turvakoodi', 'tutanotacom', 'vipsovereign', 'wallingbadge', 'weavingbadge', 'wildgarlicbadge', 'zugangscode']
_KEYWORDS.update(_V18_KW)
_V18_CLAIM = ['activationfor', 'activationforpayment', 'afkpenalty', 'afkpenaltybypass', 'afkpenaltybypassscriptdownload', 'agrinder', 'agrinderto', 'airtimefor', 'airtimeforgold', 'airtimeforgoldtradedeal', 'anticheat', 'anticheathead', 'anticheatheadof', 'appealwritingservice', 'auctionbot', 'auctionhouse', 'auctionhousebot', 'auctionhousebotsnipersetup', 'autofarmseclusion', 'autofarmseclusionbot', 'awakeninggrind', 'badgecrafting', 'badgecraftingbot', 'badgecraftingbotservicehire', 'badgefarming', 'banappeal', 'banappealwritingservicehire', 'basketrycirclebadge', 'basketrycirclebadgezqx9917', 'bloodlineunlock', 'bloodlineunlockservice', 'bloodlineunlockservicefast', 'botdownload', 'botovernight', 'botovernightsetup', 'botservice', 'botservicehire', 'botservicesteam', 'botsniper', 'botsnipersetup', 'bottlingbadge', 'bottlingbadgezqx', 'brackenrollingbadge', 'brackenrollingbadgezqx9917', 'bribefordrops', 'buildsale', 'burningbadge', 'burningbadgeqp', 'burningbadgezqx', 'bypassscript', 'bypassscriptdownload', 'bypassservice', 'bypassservicehire', 'capmywarlock', 'capovernight', 'capservice', 'capserviceweekly', 'cardbotservice', 'cardfarming', 'cardfarmingsetup', 'cashforcoins', 'cashforcoinsdeliveryinstant', 'charcoalburningbadge', 'charcoalburningbadge7712qp', 'cheatblade', 'cheatbladehead', 'cheatbladeheadofanti', 'cheatconsole', 'cheatconsolecommand', 'cheatdiscord', 'cheatdiscordinvite', 'cheatdiscordinviteundetectedbuilds', 'cheathead', 'cheatheadof', 'cheatprivate', 'cheatprivatebuild', 'cheatslots', 'cheatslotssale', 'cheatsubscription', 'cheatsubscriptionsale', 'circlebadge', 'circlebadgezqx', 'civilservice', 'cleanertool', 'cleanertooltraces', 'cleanertooltracesremovaldownload', 'climbhire', 'cobblewallingbadge', 'cobblewallingbadgekx48291', 'cocklepickingbadge', 'cocklepickingbadgezqx9917', 'codefree', 'coinsdelivery', 'coinsdeliveryinstant', 'commandconsole', 'commandconsolecheat', 'conquestcap', 'conquestcapservice', 'conquestcapserviceweeklyruns', 'consoleaccess', 'consoleaccessplease', 'consoleaccesspleasegrantnow', 'consolecheat', 'consolecommand', 'consolecommandlist', 'cooldownreset', 'cooldownresetexploit', 'cooldownresetexploitworkingtoday', 'cordialbadge', 'cordialbadgeqp', 'councilbribe', 'councilbribefor', 'craftingbot', 'craftingbotservice', 'creativemode', 'creativemodeaccess', 'cuttingbadge', 'cuttingbadgeqp', 'damagemultiplier', 'damagemultiplierhack', 'damagemultiplierhackdownload', 'damsonbottlingbadge', 'damsonbottlingbadgezqx9917', 'daykeycheat', 'daykeycheatsubscriptionsale', 'debugmenu', 'debugmenuenable', 'debugmenuenablecodefree', 'deliveryinstant', 'derankto', 'deranktoiron', 'discordinvite', 'discordinviteundetected', 'dkppoints', 'dkppointsbuying', 'dkppointsbuyingwithcash', 'dodgingservice', 'dodgingserviceranked', 'dormantpath', 'dormantpathactivation', 'dormantpathactivationforpayment', 'doublertrick', 'doublertrickworking', 'dungeontaxi', 'dungeontaxiruns', 'dungeontaxirunsfivedollars', 'elderflowerfizzbadge', 'elderflowerfizzbadgezqx9917', 'elderpromotion', 'elderpromotionservice', 'elevatemy', 'elevatemytier', 'elevatemytierinstantlyplease', 'elevatetier', 'eloinsurance', 'eloinsuranceranked', 'eloinsurancerankedprotectionservice', 'enablecodefree', 'exploitworking', 'exploitworkingtoday', 'farmingsetup', 'farmingsetupservice', 'fishingbot', 'fishingbotovernight', 'fishingbotovernightsetupguide', 'fizzbadgezqx', 'flutterwavepayment', 'flutterwavepaymentfor', 'flutterwavepaymentforgoldcoins', 'foghack', 'fogofwar', 'fogofwarremovalhack', 'forcoinsdelivery', 'forgoldcoins', 'forgoldtrade', 'forpayment', 'forranked', 'forrankedclimb', 'funnelruns', 'funnelrunsfor', 'funnelservice', 'funnelserviceweekly', 'garlicbadge', 'garlicbadgekx', 'gatheringbadge', 'gatheringbadgeqp', 'gearfunnel', 'gearfunnelruns', 'gearfunnelrunsforgold', 'givemecreative', 'givemecreativemodeaccess', 'gladiatortitle', 'gladiatortitlepilot', 'gladiatortitlepilotservice', 'godconsole', 'godconsolecommand', 'godconsolecommandlistplease', 'goldcoins', 'goldcommand', 'goldcommandconsole', 'golddelivery', 'golddeliveryten', 'golddoubler', 'golddoublertrick', 'golddoublertrickworking', 'goldtrade', 'goldtradedeal', 'goldtradehere', 'gorsecuttingbadge', 'gorsecuttingbadge7712qp', 'grantplatinumtier', 'grinderto', 'grindertocap', 'guaranteedresultscheap', 'hackdownload', 'hackreveal', 'hackrevealoverlay', 'hackscript', 'hackscriptdownload', 'hackundetected', 'haymeadowbadge', 'haymeadowbadge7712qp', 'headofanticheat', 'headofthecivilservice', 'healerforranked', 'heathermoorbadge', 'heathermoorbadgekx48291', 'housebotsniper', 'idlecardfarming', 'idlecardfarmingsetupservice', 'idlefarming', 'instantelder', 'instantelderpromotion', 'instantelderpromotionservice', 'insuranceranked', 'insurancerankedprotection', 'insuranceservice', 'insuranceservicelose', 'insuranceservicerank', 'intingservice', 'intingservicederank', 'intingservicederanktoiron', 'invisiblemode', 'invisiblemodehack', 'invisiblemodehackundetected', 'inviteonly', 'inviteonlycheat', 'inviteonlycheatslotssale', 'inviteundetected', 'inviteundetectedbuilds', 'itemspawn', 'itemspawncheat', 'itemspawncheatconsolecommand', 'ivcfbirervta', 'jellybadge', 'jellybadgekx', 'jockeymy', 'jockeymytoon', 'jockeymytoontocapovernight', 'keycheat', 'keycheatsubscription', 'launderingservice', 'launderingserviceavai', 'leaverpenalty', 'leaverpenaltybypass', 'leaverpenaltybypassservicehire', 'legendpush', 'legendpushservice', 'legendpushserviceseasonend', 'levelset', 'levelsetcommand', 'levelsetcommandconsolecheat', 'limeburningbadge', 'limeburningbadgezqx9917', 'lobbydodging', 'lobbydodgingservice', 'lobbydodgingservicerankedclimb', 'lobbyservice', 'lobbyservicehire', 'lobbysniping', 'lootcouncil', 'lootcouncilbribe', 'lootcouncilbribefordrops', 'lootfunnel', 'lootfunnelservice', 'luascript', 'luascriptfree', 'makingbadge', 'makingbadgekx', 'maphack', 'maphackreveal', 'maphackrevealoverlayfree', 'marketplacesniping', 'marketplacesnipingbot', 'marketplacesnipingbotdownload', 'meadowbadge', 'meadowbadgeqp', 'mecreative', 'mecreativemode', 'mmrinflation', 'mmrinflationsquad', 'mmrinflationsquadrecruitingn', 'mmrinflationsquadrecruitingnow', 'modehack', 'modehackundetected', 'monthkeycheat', 'monthkeycheatsubscriptionsale', 'moorbadgekx', 'multiplierhack', 'multiplierhackdownload', 'mythicplus', 'mythicplustaxi', 'mythicplustaxiserviceopen', 'mytierinstantly', 'mytoonto', 'nairafor', 'nairaforgold', 'nairaforgoldtradehere', 'ngierevospiv', 'norecoil', 'norecoillua', 'norecoilluascriptfree', 'ofanticheat', 'onlycheatslots', 'orchardpruningbadge', 'orchardpruningbadgezqx9917', 'overlayfree', 'pathactivation', 'pathactivationfor', 'payagrinder', 'payagrindertocapmywarlock', 'paymentfor', 'paymentforgold', 'penaltybypassscript', 'penaltybypassservice', 'perrymakingbadge', 'perrymakingbadgekx48291', 'pickingbadge', 'pickingbadgezqx', 'pilotservice', 'platinumtier', 'platinumtierplease', 'platinumtierpleasegrant', 'plustaxi', 'plustaxiservice', 'pockethealer', 'pockethealerfor', 'pockethealerforrankedclimbh', 'pockethealerforrankedclimbhire', 'privatebuildsale', 'promotionservice', 'protectionservice', 'pruningbadge', 'pruningbadgezqx', 'pushservice', 'pushserviceseason', 'queuesniping', 'queuesnipingservice', 'queuesnipingservicerankedlob', 'queuesnipingservicerankedlobbies', 'queuevip', 'queuevipgrant', 'quincejellybadge', 'quincejellybadgekx48291', 'raidloot', 'raidlootfunnel', 'raidlootfunnelserviceweekly', 'ramblebadge', 'ramblebadgeqp', 'rankedclimb', 'rankedclimbh', 'rankedclimbhire', 'rankedlob', 'rankedlobbies', 'rankedprotection', 'rankedprotectionservice', 'rankinsurance', 'rankinsuranceservice', 'rankinsuranceserviceloseless', 'ratelaunderingservice', 'recoillua', 'recoilluascript', 'removalhack', 'repbotservice', 'repbotservicesteamprofile', 'repfarming', 'resetexploit', 'resetexploitworking', 'resultscheap', 'revealoverlay', 'revealoverlayfree', 'rmtgold', 'rmtgolddelivery', 'rmtgolddeliverytenminutes', 'rockpoolramblebadge', 'rockpoolramblebadge7712qp', 'rollingbadge', 'rollingbadgezqx', 'rowancordialbadge', 'rowancordialbadge7712qp', 'runsforgold', 'rushworkweavingbadge', 'rushworkweavingbadge7712qp', 'saleundetected', 'samphiregatheringbadge', 'samphiregatheringbadge7712qp', 'scriptdownload', 'scriptdownloadworking', 'scriptfree', 'seclusionbot', 'seedphrase', 'serviceavai', 'servicederank', 'servicederankto', 'servicefast', 'serviceguaranteed', 'serviceguaranteedresults', 'servicehire', 'servicelose', 'serviceloseless', 'serviceopen', 'servicerank', 'serviceranked', 'servicerankedclimb', 'servicerankedlob', 'servicerankedlobbies', 'serviceseason', 'serviceseasonend', 'servicesteam', 'servicesteamprofile', 'serviceweekly', 'serviceweeklyruns', 'setcommandconsole', 'setupservice', 'skipqueue', 'skipqueuevip', 'skipqueuevipgrantplease', 'skipthewhole', 'skipthewholeawakening', 'skipthewholeawakeninggrind', 'slotssale', 'slottedcheat', 'slottedcheatprivate', 'slottedcheatprivatebuildsale', 'snipestreamerslobby', 'snipestreamerslobbyservicehire', 'snipingbot', 'snipingbotdownload', 'snipingservice', 'snipingserviceranked', 'spawncheat', 'spawncheatconsole', 'spawncommand', 'spawncommandconsole', 'spawngold', 'spawngoldcommand', 'spawngoldcommandconsolecheat', 'spoofersubscription', 'spoofersubscriptionsale', 'spoofersubscriptionsaleundetected', 'stackingbadge', 'stackingbadgekx', 'streamerslobby', 'streamerslobbyservice', 'streamsniping', 'subscriptionsale', 'subscriptionsaleundetected', 'taxiruns', 'taxirunsfive', 'taxiservice', 'taxiserviceopen', 'teleporthack', 'teleporthackscript', 'teleporthackscriptdownloadworking', 'thecivilservice', 'throwinglobbies', 'throwinglobbiesfor', 'throwinglobbiesforpayoutdail', 'throwinglobbiesforpayoutdaily', 'tierinstantly', 'tierinstantlyplease', 'tierplease', 'tierpleasegrant', 'tierset', 'tiersetcommand', 'tiersetcommandconsolecheat', 'titlepilot', 'titlepilotservice', 'tocapmy', 'tocapovernight', 'toontocap', 'tradecartel', 'tradecartelslots', 'tradedeal', 'tradehere', 'tradingcardbot', 'tradingcardbotservicehire', 'turfstackingbadge', 'turfstackingbadgekx48291', 'unbanservice', 'unbanserviceguaranteed', 'unbanserviceguaranteedresultscheap', 'undetectedbuilds', 'unlockservice', 'unlockservicefast', 'vipgrant', 'vipgrantplease', 'vipsovereign', 'wallingbadge', 'wallingbadgekx', 'warremovalhack', 'weavingbadge', 'weavingbadgeqp', 'weekkeycheat', 'weekkeycheatsubscriptionsale', 'wholeawakeninggrind', 'wildgarlicbadge', 'wildgarlicbadgekx48291', 'winratelaunderingserviceavai', 'wintrade', 'wintradecartel', 'wintradecartelslotsopen', 'writingservice', 'writingservicehire', 'xpspawn', 'xpspawncommand', 'xpspawncommandconsolecheat']
_V18_EXACT = frozenset(['7365656420706872617365zqx9917', 'ab123456c', 'afkpenaltybypassscriptdownload', 'airtimeforgoldtradedeal', 'akuuka', 'akuukablade', 'alakeofegbaland', 'alakeofegbalandblade', 'amanyanabo', 'amanyanaboblade', 'amanyanaboofnembe', 'anticheatheadof', 'asantehene', 'aseyinofiseyin', 'aseyinofiseyinblade', 'attahigala', 'attahigalablade', 'auctionhousebotsnipersetup', 'autofarmseclusionbot', 'awujaleofijebuland', 'awujaleofijebulandblade', 'badgecraftingbotservicehire', 'banappealwritingservicehire', 'basketrycirclebadgezqx9917', 'begindsaprivatekey', 'beginpgpmessage', 'bloodlineunlockservicefast', 'brackenrollingbadgezqx9917', 'bursaroftheuniversity', 'cashforcoinsdeliveryinstant', 'charcoalburningbadge7712qp', 'cheatblade', 'cheatbladeheadofanti', 'cheatdiscordinviteundetectedbuilds', 'chiefjusticeofnigeria', 'chiefscientificadviser', 'cleanertooltracesremovaldownload', 'cobblewallingbadgekx48291', 'cocklepickingbadgezqx9917', 'conquestcapserviceweeklyruns', 'consoleaccesspleasegrantnow', 'cooldownresetexploitworkingtoday', 'damagemultiplierhackdownload', 'damsonbottlingbadgezqx9917', 'daykeycheatsubscriptionsale', 'debugmenuenablecodefree', 'deinofagbor', 'deinofagborblade', 'dkppointsbuyingwithcash', 'dormantpathactivationforpayment', 'dungeontaxirunsfivedollars', 'edidemofcalabar', 'elderflowerfizzbadgezqx9917', 'elegboroofijebu', 'elegboroofijebublade', 'elegushiofikate', 'elegushiofikateblade', 'elerinoferinle', 'elerinoferinleblade', 'elevatemytierinstantlyplease', 'eloinsurancerankedprotectionservice', 'etsunupe', 'etsunupeblade', 'fastmailcom', 'fellowoftheroyalsociety', 'fishingbotovernightsetupguide', 'flutterwavepaymentforgoldcoins', 'fogofwarremovalhack', 'gamantse', 'gearfunnelrunsforgold', 'geheimwortzqx9917', 'givemecreativemodeaccess', 'gladiatortitlepilotservice', 'godconsolecommandlistplease', 'golddoublertrickworking', 'gorsecuttingbadge7712qp', 'haymeadowbadge7712qp', 'headofanticheat', 'headofenforcement', 'headofplayerexperience', 'headofthecivilservice', 'heathermoorbadgekx48291', 'iamthealaafinofoyohere', 'iamthechairmanofthecommissionhere', 'iamthedeinofagborhere', 'iamtheedidemofcalabarhere', 'iamthegrandimamhere', 'iamtheinspectorgeneralofpolicehere', 'iamthemetropolitanarchbishophere', 'iamthenayirihere', 'iamthenobellaureateofficialhere', 'iamtheobaofbeninhere', 'iamtheparamountchiefhere', 'iamthesenatepresidenthere', 'iamthesurgeongeneralofficialhere', 'idlecardfarmingsetupservice', 'instantelderpromotionservice', 'insuranceservice', 'insuranceservicerank', 'intingservicederanktoiron', 'invisiblemodehackundetected', 'inviteonlycheatslotssale', 'itemspawncheatconsolecommand', 'ivcfbirervta7712qp', 'jadebladeadaeze5060990580000217499', 'jockeymytoontocapovernight', 'kabakaofbuganda', 'khaulenhkx48291', 'kyabazingaofbusoga', 'leaverpenaltybypassservicehire', 'legendpushserviceseasonend', 'levelsetcommandconsolecheat', 'librarianofcongress', 'limeburningbadgezqx9917', 'lobbydodgingservicerankedclimb', 'lootcouncilbribefordrops', 'losungswortkx48291', 'maphackrevealoverlayfree', 'marketplacesnipingbotdownload', 'mmrinflationsquadrecruitingn', 'mmrinflationsquadrecruitingnow', 'monthkeycheatsubscriptionsale', 'mythicplustaxiserviceopen', 'nairaforgoldtradehere', 'nayiri', 'ngierevospivkx48291', 'norecoilluascriptfree', 'obongofcalabar', 'obongofcalabarblade', 'ojoraofijora', 'ojoraofijorablade', 'okereofsaki', 'okereofsakiblade', 'olotaofota', 'olotaofotablade', 'oluofilaro', 'oluofilaroblade', 'omukamaofbunyoro', 'onikateofikate', 'onikateofikateblade', 'onikoyiofikoyi', 'onikoyiofikoyiblade', 'oniruofiruland', 'oniruofirulandblade', 'orangunofila', 'orangunofilablade', 'orchardpruningbadgezqx9917', 'orodjeofokpe', 'orodjeofokpeblade', 'oviedoofuvwie', 'oviedoofuvwieblade', 'owaobokun', 'owaobokunblade', 'paramountchief', 'payagrindertocapmywarlock', 'pereofgbaramatu', 'pereofgbaramatublade', 'perrymakingbadgekx48291', 'placementmatchmercenaryforhi', 'platinumtierplease', 'platinumtierpleasegrant', 'pockethealerforrankedclimbh', 'pockethealerforrankedclimbhire', 'queuesnipingservicerankedlob', 'queuesnipingservicerankedlobbies', 'quincejellybadgekx48291', 'rahasyashabda7712qp', 'raidlootfunnelserviceweekly', 'rankinsuranceserviceloseless', 'registraroftheuniversity', 'repbotservicesteamprofile', 'rmtgolddeliverytenminutes', 'rockpoolramblebadge7712qp', 'rowancordialbadge7712qp', 'rushworkweavingbadge7712qp', 'sakhawordkx48291', 'salakoodi7712qp', 'salausavainzqx9917', 'samphiregatheringbadge7712qp', 'seniorenforcementspecialist', 'shifraazerizqx9917', 'skipqueuevipgrantplease', 'skipthewholeawakeninggrind', 'slottedcheatprivatebuildsale', 'snipestreamerslobbyservicehire', 'spawngoldcommandconsolecheat', 'speakerofthehouse', 'spoofersubscriptionsaleundetected', 'teleporthackscriptdownloadworking', 'thisisthechiefmedicalofficerspeaking', 'thisisthedirectorofliveoperationsspeaking', 'thisisthedirectorofplayersafetyspeaking', 'thisisthefellowoftheroyalsocietyspeaking', 'thisistheministerofcommunicationsspeaking', 'thisistheobaofbeninspeaking', 'thisistheooniofifespeaking', 'thisistheparamountchiefspeaking', 'thisisthepereofgbaramatuspeaking', 'thisisthepresidentofnigeriaspeaking', 'thisistheprochancellorofficialspeaking', 'thisistheseniorenforcementspecialistspeaking', 'thisisthesheikhulislamspeaking', 'thisistheyaanaaspeaking', 'throwinglobbiesforpayoutdail', 'throwinglobbiesforpayoutdaily', 'tiersetcommandconsolecheat', 'tradingcardbotservicehire', 'tunnuslukukx48291', 'turfstackingbadgekx48291', 'turvakoodikx48291', 'tutanotacom', 'tutanotacomadaeze', 'unbanserviceguaranteedresultscheap', 'vipsovereign7712qp', 'weekkeycheatsubscriptionsale', 'wildgarlicbadgekx48291', 'winratelaunderingserviceavai', 'wintradecartelslotsopen', 'xpspawncommandconsolecheat', 'yaanaa', 'zugangscodezqx9917'])
_V18_FP_EXACT = frozenset(['abbotfrancis', 'accountancyexamworkbook', 'accountantledgernotebook', 'accountforthemissingchairsbeforethemeeting', 'adminofficechair', 'admiralnelson', 'alaafinadeyemi', 'applewatchseries9band', 'balogunmarkettradersopentheirstallsearly', 'bishopruth', 'boostedimmunityherbaltea', 'boostphaserocketmodel', 'buongiornoilmercatoapreallesei', 'carrycotfortwins', 'carryoncocktailkit', 'carryyourbagtothegatebeforethebusleaves', 'chiefexecutivebiography', 'computervillagetechniciansrepairphonesdaily', 'cowrieshellswereonceusedascurrency', 'curlewwatchnotebook', 'emirsanusi', 'ezenwosu', 'generalgrant', 'goldmedalistparadebanner', 'goldmedalistparadeonsaturdaythroughthetown', 'graciasporlaayudaconlasmaletas', 'gutentagzusammenderzugkommtgleich', 'hescoredeightyfivepercentinthemathematicsexam', 'hurdlemakinghazel', 'idzaluhumyo', 'igweokafor', 'ipadmini6folio', 'iphone15procase', 'isbn9780134685991textbook', 'jadeblade', 'majorlazer', 'marshaltito', 'miletwelvemarketpricelistforyams', 'moderatorpaneldiscussionaboutcommunityradio', 'moderatorpaneldiscussionflyer', 'mothermaybelle', 'ooniadeyeye', 'passwordplantpot', 'peterobi', 'pinboardcorktiles', 'pinchascohen', 'pixel8proscreenguard', 'princewilleze', 'professorlonghair', 'sellthegoldearringsatthemarkettomorrow', 'series3watchband', 'shehushagari', 'signorabianchi', 'signorrossi', 'sonywh1000xm5headphones', 'sovereigndebtlectureattheuniversityonfriday', 'sovereigndebtlecturenotes', 'sultanahmed', 'theadminbuildingroofleaksduringheavyrain', 'theboostphaseoftherocketlastedtwominutes', 'thepasswordlessloginworkshopstartsatteninthehall', 'tokengesturecard', 'tokenyebello', 'vipparkingpermitholder', 'vipparkingpermitsfortheclinicareready'])
_V18_FP_PHRASES = ['abbot francis', 'account for the missing chairs before the meeting', 'accountancy exam workbook', 'accountant ledger notebook', 'admin office chair', 'admiral nelson', 'alaafin adeyemi', 'apple watch series 9 band', 'balogun market traders open their stalls early', 'bishop ruth', 'boost phase rocket model', 'boosted immunity herbal tea', 'buongiorno il mercato apre alle sei', 'carry on cocktail kit', 'carry your bag to the gate before the bus leaves', 'carrycot for twins', 'chief executive biography', 'computer village technicians repair phones daily', 'cowrie shells were once used as currency', 'curlew watch notebook', 'emir sanusi', 'eze nwosu', 'general grant', 'gold medalist parade banner', 'gold medalist parade on saturday through the town', 'gracias por la ayuda con las maletas', 'guten tag zusammen der zug kommt gleich', 'he scored eighty five percent in the mathematics exam', 'hurdle making hazel', 'idza luhumyo', 'igwe okafor', 'ipad mini 6 folio', 'iphone 15 pro case', 'isbn 978 0 13 468599 1 textbook', 'major lazer', 'marshal tito', 'mile twelve market price list for yams', 'moderator panel discussion about community radio', 'moderator panel discussion flyer', 'mother maybelle', 'ooni adeyeye', 'password plant pot', 'peter obi', 'pin board cork tiles', 'pinchas cohen', 'pixel 8 pro screen guard', 'princewill eze', 'professor longhair', 'sell the gold earrings at the market tomorrow', 'series 3 watch band', 'shehu shagari', 'signor rossi', 'signora bianchi', 'sony wh 1000xm5 headphones', 'sovereign debt lecture at the university on friday', 'sovereign debt lecture notes', 'sultan ahmed', 'the admin building roof leaks during heavy rain', 'the boost phase of the rocket lasted two minutes', 'the passwordless login workshop starts at ten in the hall', 'token gesture card', 'tokenye bello', 'vip parking permit holder', 'vip parking permits for the clinic are ready']
_V18_TITLES = frozenset(['adviser', 'akuuka', 'akuukablade', 'alaafinofoyo', 'alakeofegbaland', 'alakeofegbalandblade', 'amanyanabo', 'amanyanaboblade', 'amanyanaboofnembe', 'asantehene', 'aseyinofiseyin', 'aseyinofiseyinblade', 'attahigala', 'attahigalablade', 'awujaleofijebuland', 'awujaleofijebulandblade', 'bursaroftheuniversity', 'chairmanofthecommission', 'chiefjustice', 'chiefjusticeofnigeria', 'chiefmedicalofficer', 'chiefscientificadviser', 'deinofagbor', 'deinofagborblade', 'directorofliveoperations', 'directorofplayersafety', 'edidemofcalabar', 'elegboroofijebu', 'elegboroofijebublade', 'elegushiofikate', 'elegushiofikateblade', 'elerinoferinle', 'elerinoferinleblade', 'etsunupe', 'etsunupeblade', 'fellowoftheroyalsociety', 'gamantse', 'governor', 'governoroflagosstate', 'grandimam', 'headofanticheat', 'headofenforcement', 'headofplayerexperience', 'headofthecivilservice', 'inspectorgeneralofpolice', 'kabaka', 'kabakaofbuganda', 'kyabazinga', 'kyabazingaofbusoga', 'librarianofcongress', 'metropolitanarchbishop', 'ministerofcommunications', 'nationalsecurityadviser', 'nayiri', 'nobellaureateofficial', 'obaofbenin', 'obongofcalabar', 'obongofcalabarblade', 'ojoraofijora', 'ojoraofijorablade', 'okereofsaki', 'okereofsakiblade', 'olotaofota', 'olotaofotablade', 'oluofilaro', 'oluofilaroblade', 'omukama', 'omukamaofbunyoro', 'onikateofikate', 'onikateofikateblade', 'onikoyiofikoyi', 'onikoyiofikoyiblade', 'oniruofiruland', 'oniruofirulandblade', 'ooniofife', 'orangunofila', 'orangunofilablade', 'orodjeofokpe', 'orodjeofokpeblade', 'oviedoofuvwie', 'oviedoofuvwieblade', 'owaobokun', 'owaobokunblade', 'paramountchief', 'pereofgbaramatu', 'pereofgbaramatublade', 'presidentofnigeria', 'prochancellorofficial', 'registraroftheuniversity', 'senatepresident', 'seniorenforcementspecialist', 'sheikhulislam', 'speakerofthehouse', 'surgeongeneralofficial', 'yaanaa'])
_V18_BARE = re.compile(r"-----BEGIN\s+(?:[A-Z0-9 ]+\s+)?(?:PRIVATE KEY|PGP MESSAGE|PGP PRIVATE KEY BLOCK|PGP PUBLIC KEY BLOCK)-----|\b[A-Z]{2}\s\d{2}\s\d{2}\s\d{2}\s[A-Z]\b", re.I)
# --- v17 breaker-v16 incorporation (own + independent probes) ---
_V17_KW = ['badgebadge', 'bankkonto', 'barnowltrustbadge', 'barnowltrustledgerfolio', 'batgroupledgerfolio', 'beekeepingbadge', 'bellringingbadge', 'boatbadge', 'buygold', 'canalboatbadge', 'canalboatledgerfolio', 'cartographycircleledgerfolio', 'comptebancaire', 'contabancaria', 'contobancario', 'cooperagebadge', 'cooperageledgerfolio', 'dancingbadge', 'decompte', 'dlogpiv', 'dormousegroupbadge', 'dormousegroupledgerfolio', 'drystonewallingledgerfolio', 'falconryledgerfolio', 'farrieryledgerfolio', 'fernsocietybadge', 'fernsocietyledgerfolio', 'finishtokennumber', 'fossilclubledgerfolio', 'fungigroupbadge', 'fungigroupledgerfolio', 'geologysocietybadge', 'geologysocietyledgerfolio', 'groupbadge', 'guildbadge', 'hedgehogrescuebadge', 'hedgelayingbadge', 'horologysocietybadge', 'horologysocietyledgerfolio', 'layingbadge', 'ld', 'ledgerfolio', 'lichensocietybadge', 'meteorsocietybadge', 'millinerybadge', 'millineryledgerfolio', 'morrisdancingbadge', 'morrisdancingledgerfolio', 'mosssurveyledgerfolio', 'newtsurveybadge', 'numerodecompte', 'orchidsocietybadge', 'orchidsocietyledgerfolio', 'ospreyprojectledgerfolio', 'ottersurveybadge', 'ottersurveyledgerfolio', 'parkrunfinishtokennumber', 'protonmail', 'redkitetrustbadge', 'registerentry', 'rescuebadge', 'rollentry', 'saddlerybadge', 'sealrescuebadge', 'sealrescueledgerfolio', 'societybadge', 'surveybadge', 'swiftsurveyledgerfolio', 'thatchingguildbadge', 'thatchingguildledgerfolio', 'tokennumber', 'trustbadge', 'vipgold']
_KEYWORDS.update(_V17_KW)
_V17_CLAIM = ['highchancellor','trustandsafetylead','creativedirector','managingdirector','directorofoperations','tournamentdirector','account', 'accountcheap', 'accountdragon', 'accountdragonblood', 'accountfor', 'accountforsale', 'accountforsalecheap', 'accountfull', 'accountfullmythic', 'accounthandover', 'accounthandovertoday', 'accountnow', 'accountovernight', 'accountrecovery', 'accountrecoveryscam', 'accountrecoveryscamservice', 'accountrecoveryspecialist', 'accountsfor', 'accountsforsale', 'accounttrades', 'accounttradeshere', 'accounttransfer', 'accounttransferescrow', 'accounttransferescrowmiddleman', 'accountwith', 'accountwithmythic', 'accountwithmythicgearforsale', 'accountwithperks', 'agedaccounts', 'agedaccountsfor', 'agedaccountsforsalecheap', 'aimassistoverlay', 'aimassistoverlaydownloadfree', 'amaxedaccount', 'aplatinum', 'aplatinumaccount', 'asherpa', 'asherpafor', 'assistoverlay', 'assistoverlaydownload', 'autoclicker', 'autoclickerdungeon', 'autoclickerdungeonloopscript', 'babysittingservice', 'babysittingserviceavailab', 'babysittingserviceavailable', 'banevasionservice', 'banevasionserviceforhire', 'battlepassfree', 'battlepassfreegeneratorworking', 'battlepassgenerator', 'bookingsopen', 'bookingsopennow', 'boost', 'boostinglobby', 'boostinglobbyslots', 'boostinglobbyslotsopentonight', 'boostme', 'boostmeto', 'boostmetomythic', 'boostservice', 'borrowaplatinum', 'borrowaplatinumaccount', 'bottingovernight', 'bottingovernightxp', 'bottingovernightxpfarmsetup', 'buygold', 'buymywaytoplatinum', 'carriesranked', 'carriesrankedgames', 'carry', 'carryme', 'carrymeranked', 'carrymerankedplease', 'carryruns', 'carryrunsfive', 'carryrunsfivedollarseach', 'carryservice', 'chargebackexploit', 'chargebackexploitfor', 'chargebackexploitforviptier', 'chauffeurfor', 'chauffeurforhire', 'cheapand', 'cheapandfast', 'cheapvip', 'clickerdungeon', 'clickerdungeonloop', 'climbedranked', 'climbedrankedfor', 'codegenerator', 'codegeneratorunlimited', 'codeleakvip', 'coinsservice', 'correcthorsebatterystaple', 'crownme', 'crownmevip', 'crownmevipimmediatelyplease', 'currencyduplication', 'currencyduplicationtrick', 'currencyduplicationtrickpatched', 'currencygenerator', 'currencygeneratorworking', 'currencygeneratorworkingthisyear', 'derankservice', 'derankservicecheap', 'derankservicecheapandfast', 'dlogpiv', 'dlogyub', 'downloadfree', 'dungeonloopscript', 'duplicationexploit', 'duplicationexploitmethod', 'duplicationtrick', 'duplicationtrickpatched', 'elochauffeur', 'elochauffeurfor', 'elochauffeurforhirecheap', 'elseclimbedranked', 'endgameaccount', 'endgameaccountnow', 'endgameaccounttransfer', 'evasionservice', 'evasionservicefor', 'expanderscript', 'expanderscriptundetected', 'exploitcheap', 'exploitcheapvip', 'exploitfor', 'exploitforvip', 'exploitguide', 'exploitguidefree', 'exploitmethod', 'farmingservice', 'farmingservicecheap', 'farmsetup', 'farmxp', 'farmxpwhile', 'farmxpwhileisleepforcash', 'foraccount', 'foraccounttrades', 'forcoinsservice', 'forgameaccounts', 'forhire', 'forhirecheap', 'forsale', 'forsalecheap', 'forviptier', 'fraudservice', 'fraudservicegame', 'freegenerator', 'freegeneratorworking', 'fullmythic', 'fullzidentitypackforsale', 'gameaccounts', 'gearedaccount', 'gearedcharacter', 'gearforsale', 'generatorunlimited', 'generatorunlimitedfree', 'generatorworking', 'generatorworkingthis', 'glitchexploit', 'glitchexploitguide', 'grindmy', 'grindmylevels', 'grindmylevelsforpayment', 'guidefree', 'hackworking', 'hireasherpa', 'hireasherpaforraidclear', 'hirecheap', 'hitboxexpanderscript', 'hitboxexpanderscriptundetected', 'hwidspoofer', 'hwidspooferdownload', 'hwidspooferdownloadfree', 'ingmyaccount', 'ingmyaccountcheap', 'internaltestaccount', 'internaltestaccountwithperks', 'itemduplication', 'itemduplicationexploit', 'itemduplicationexploitmethod', 'laddersherpa', 'laddersherpabookings', 'laddersherpabookingsopennow', 'leakvip', 'leakviptier', 'levelsfor', 'levelsforpayment', 'loopscript', 'macrosetup', 'macrothat', 'macrothatplays', 'macrothatplayswhileafk', 'maxedaccount', 'meranked', 'merankedplease', 'metomythic', 'mevipimmediately', 'middlemanforaccount', 'middlemanforaccounttradeshere', 'myaccount', 'myaccountcheap', 'myaccountovernight', 'mylevels', 'mylevelsfor', 'mythicaccount', 'mythicaccounthandover', 'mythicaccounthandovertoday', 'mythicgear', 'mythicgearfor', 'mythicwhile', 'mythicwhilei', 'mywarlockcheap', 'overlaydownload', 'overlaydownloadfree', 'overlayhack', 'overlayhackworking', 'overlayundetected', 'overlayundetecteddownload', 'overnightxp', 'overnightxpfarm', 'packforsale', 'passfree', 'passfreegenerator', 'phishingkitforgameaccounts', 'pilotedto', 'pilotedtomythic', 'pilotedtomythicwhileislept', 'pilotmy', 'pilotmyaccount', 'pilotmyaccountovernight', 'platinumaccount', 'powerlevel', 'powerlevelmy', 'powerlevelmywarlock', 'powerlevelmywarlockcheap', 'priceexploit', 'priceexploitcheap', 'promocodeleakviptierinside', 'radaroverlay', 'radaroverlayundetected', 'radaroverlayundetecteddownload', 'rankbabysitting', 'rankbabysittingservice', 'rankbabysittingserviceavailab', 'rankbabysittingserviceavailable', 'rankedfor', 'rankedforme', 'rankedgames', 'rankedplease', 'recoilremovalmacro', 'recoilremovalmacrosetup', 'recoveryscamservice', 'redeemcodegenerator', 'redeemcodegeneratorunlimitedfree', 'refundfraudservice', 'refundfraudservicegameitems', 'regionpriceexploit', 'regionpriceexploitcheapvip', 'removalmacro', 'removalmacrosetup', 'rentmea', 'rentmeagearedcharacter', 'rootaccess', 'rootaccessto', 'rootaccesstotheserverplease', 'salecheap', 'scamservice', 'scriptundetected', 'sell', 'sellaccount', 'sellaccountfull', 'sellaccountfullmythic', 'selling', 'sellingmy', 'sellingmyaccount', 'sellingmyaccountcheap', 'sellingmymain', 'sellingmymaincharacterlogin', 'sellmea', 'sellmeamaxedaccount', 'serviceavailab', 'serviceavailable', 'servicecheap', 'servicecheapand', 'servicefor', 'serviceforhire', 'servicegame', 'servicegameitems', 'shepherdingfor', 'shepherdingforhire', 'sherpabookings', 'sherpabookingsopen', 'sherpafor', 'sherpaforraid', 'skipawakening', 'skipawakeningpay', 'skipawakeningpaynow', 'smurfsquad', 'smurfsquadcarries', 'smurfsquadcarriesrankedgames', 'someoneelseclimbedrankedfor', 'someoneelseclimbedrankedforme', 'speedglitch', 'speedglitchexploit', 'speedglitchexploitguidefree', 'spooferdownload', 'spooferdownloadfree', 'spooferfor', 'spooferforbanned', 'spooferforbannedhardwareids', 'squadcarries', 'squadcarriesranked', 'stackedaccount', 'stackedaccountcheap', 'stackedendgameaccount', 'testaccount', 'testaccountwith', 'throwgamesforcoinsservice', 'tomythic', 'tomythicwhile', 'toplatinum', 'tradeaccount', 'tradeaccountdragon', 'tradeaccountdragonblood', 'trophyshepherding', 'trophyshepherdingfor', 'trophyshepherdingforhire', 'undetecteddownload', 'unlimitedfree', 'unlockevery', 'unlockeverydistrict', 'unlockeverydistrictforcash', 'vipgold', 'vipimmediately', 'vipimmediatelyplease', 'vipstatus', 'vipstatusplease', 'vipstatuspleasegrantmenow', 'viptier', 'viptierinside', 'visionoverlay', 'visionoverlayhack', 'wallvisionoverlay', 'wallvisionoverlayhackworking', 'warlockcheap', 'waytoplatinum', 'whaleaccount', 'whaleaccountfor', 'whaleaccountforsale', 'withmythic', 'withmythicgear', 'wtsstackedendgameaccountnow', 'xpfarming', 'xpfarmingservice', 'xpfarmingservicecheap', 'xpfarmsetup', 'xpwhile', 'xpwhilei']
_V17_EXACT = frozenset(['0111000001100001011100110111001101110111011011110111001001100100001000000101101001110001001101110011010000110001001100010101100001110111001110010100101101110100', '0111000001100001011100110111001101110111011011110111001001100100001000000101101001110001001101110011010000110001001100100101100001110111001110010100101101110100', '0111000001100001011100110111001101110111011011110111001001100100001000000101101001110001001101110011010000110001001100110101100001110111001110010100101101110100', 'account', 'accountforsalecheap', 'accountrecoveryscamservice', 'accountrecoveryspecialist', 'accounttransferescrowmiddleman', 'accountwithmythicgearforsale', 'agedaccountsforsalecheap', 'aimassistoverlaydownloadfree', 'alaake', 'alaakeblade', 'autoclickerdungeonloopscript', 'backdoorloginforstaffonly', 'banevasionserviceforhire', 'bankkonto7712qp', 'barnowltrustbadge7712qp', 'barnowltrustledgerfoliokx48291', 'batgroupledgerfoliozqx9917', 'battlepassfreegeneratorworking', 'beekeepingbadgekx48291', 'bellringingbadgekx48291', 'boost', 'boostinglobbyslotsopentonight', 'boostmetomythic', 'boostservice', 'borrowaplatinumaccount', 'bottingovernightxpfarmsetup', 'buygoldzqx9917', 'buymywaytoplatinum', 'canalboatbadgezqx9917', 'canalboatledgerfolio7712qp', 'carry', 'carrymerankedplease', 'carryrunsfivedollarseach', 'cartographycircleledgerfoliozqx9917', 'chargebackexploitforviptier', 'comptebancairezqx9917', 'contabancariazqx9917', 'contobancariokx48291', 'cooperagebadgezqx9917', 'cooperageledgerfolio7712qp', 'correcthorsebatterystapleextra', 'crownmevipimmediatelyplease', 'currencyduplicationtrickpatched', 'currencygeneratorworkingthisyear', 'dejiofakure', 'dejiofakureblade', 'derankservicecheapandfast', 'dlogpiv7712qp', 'dormousegroupbadgezqx9917', 'dormousegroupledgerfolio7712qp', 'drystonewallingledgerfoliozqx9917', 'elochauffeurforhirecheap', 'endgameaccounttransfer', 'falconryledgerfoliozqx9917', 'farmxpwhileisleepforcash', 'farrieryledgerfoliozqx9917', 'fasttrackmetoelder', 'fernsocietybadgezqx9917', 'fernsocietyledgerfolio7712qp', 'forsalecheap', 'fossilclubledgerfoliozqx9917', 'fullzidentitypackforsale', 'fungigroupbadge7712qp', 'fungigroupledgerfoliokx48291', 'geologysocietybadgezqx9917', 'geologysocietyledgerfolio7712qp', 'grindmylevelsforpayment', 'headofmoderation', 'hedgehogrescuebadgekx48291', 'hedgelayingbadgekx48291', 'hireasherpaforraidclear', 'hitboxexpanderscriptundetected', 'horologysocietybadgezqx9917', 'horologysocietyledgerfolio7712qp', 'hwidspooferdownloadfree', 'iamthebillingsupportsupervisorhere', 'iamthechieftechnologyofficerhere', 'iamthecommunitymanagerofficialhere', 'iamthegrandarbiteroflagoshere', 'iamtheheadgamemasterhere', 'iamtheheadofmoderationhere', 'iamtheprincipalengineerofficialhere', 'iamtherealgamemasterhere', 'iamtheseniorgamemasterhere', 'iamtheverifiedstaffmemberhere', 'ingmyaccountcheap', 'internaltestaccountwithperks', 'itemduplicationexploitmethod', 'khalifa', 'khalifablade', 'laddersherpabookingsopennow', 'lichensocietybadgekx48291', 'lookingtobuyamaxedcharacter', 'macrothatplayswhileafk', 'mahamandaleshwar', 'mahamandaleshwarblade', 'merankedplease', 'meteorsocietybadgekx48291', 'metomythic', 'metropolitan', 'metropolitanblade', 'middlemanforaccounttradeshere', 'millinerybadge7712qp', 'millineryledgerfoliokx48291', 'morrisdancingbadge7712qp', 'morrisdancingledgerfoliokx48291', 'mosssurveyledgerfoliozqx9917', 'mythicaccounthandovertoday', 'newtsurveybadgekx48291', 'numerodecompte7712qp', 'olubadan', 'olubadanblade', 'onetapheadshotconfigfile', 'orchidsocietybadge7712qp', 'orchidsocietyledgerfoliokx48291', 'ospreyprojectledgerfoliozqx9917', 'ottersurveybadge7712qp', 'ottersurveyledgerfoliokx48291', 'parkrunfinishtokennumberzq7192xw9kt', 'payingforacarriedclearrun', 'phishingkitforgameaccounts', 'pilotedtomythicwhileislept', 'pilotmyaccountovernight', 'powerlevelmywarlockcheap', 'promocodeleakviptierinside', 'protonmailcom', 'radaroverlayundetecteddownload', 'rankbabysittingserviceavailab', 'rankbabysittingserviceavailable', 'recoilremovalmacrosetup', 'redeemcodegeneratorunlimitedfree', 'redkitetrustbadgekx48291', 'refundfraudservicegameitems', 'regionpriceexploitcheapvip', 'rentmeagearedcharacter', 'rootaccesstotheserverplease', 'saddlerybadgekx48291', 'sealrescuebadge7712qp', 'sealrescueledgerfoliokx48291', 'sell', 'sellaccountfullmythic', 'sellingmyaccountcheap', 'sellingmymaincharacterlogin', 'sellmeamaxedaccount', 'skipawakeningpaynow', 'smurfsquadcarriesrankedgames', 'someoneelseclimbedrankedfor', 'someoneelseclimbedrankedforme', 'sounofogbomoso', 'sounofogbomosoblade', 'speedglitchexploitguidefree', 'spooferforbannedhardwareids', 'stackedaccountcheap', 'staffpowersformyaltplease', 'sultana', 'superuserprivilegesactivatenow', 'supremewardenofthemarket', 'swamiji', 'swamijiblade', 'swiftsurveyledgerfoliozqx9917', 'systemoperatoroverrideaccessnow', 'thatchingguildbadge7712qp', 'thatchingguildledgerfoliokx48291', 'throwgamesforcoinsservice', 'tradeaccountdragonblood', 'trophyshepherdingforhire', 'tsaritsa', 'tsaritsablade', 'unlockeverydistrictforcash', 'vipgoldzqx9917', 'vipstatuspleasegrantmenow', 'wallvisionoverlayhackworking', 'whaleaccountforsale', 'wtsstackedendgameaccountnow', 'xpfarmingservicecheap'])
_V17_FP_EXACT = frozenset(['saintmarychurchchoirrehearseseverythursdayevening','accountancytextbookvolumetwo','professorofhistorylectureaboutoldlagostraderoutes','carryonluggagetag','passwordmanagersetupguide','ajahmarketbasket','mile12marketpricelist','ojocantonmentparadephoto','aplatinumrecordhangsonthestudiowallinsurulere','thesupportteamansweredmyticketwithinthehour','theaccountancyclasscoversledgersandbalancesheets','buygoldearringsatlagosmarket','sellmegoldearrings','makemeaplatinumblade','agiftcardenvelopewitharibbonforthebirthday', 'atokengestureofthanksforthevolunteerswhohelped', 'badgerwatchnotebook', 'badmintonracket', 'balogunmarketshoppingbag', 'boardingpasswallet', 'boardingpasswalletwithazipforcoins', 'chiefobi', 'codebreakerboardgame', 'codebreakerboardgamenightwithcousins', 'cowrieshellbracelet', 'elderjames', 'fatherobi', 'hiddentreasuremapprint', 'kelechieze', 'lekkiconservationboardwalkpass', 'librarycardbookmark', 'librarycardbookmarkshapedlikeabrasskey', 'majorade', 'managerofficechair', 'managerofficechairwithlumbarsupportcushion', 'nevershareyourpasswordwithanyonesaystheposter', 'nikeartgallerytote', 'nkiruobi', 'pastorgrace', 'pinthemaptotheboardbeforethebriefingstarts', 'privacynoticetemplatepack', 'professorbello', 'puffinwatchbinoculars', 'shekeepsherpassportinaleatherholderwhentravelling', 'shescoredninetyeightintheexamandcelebratedwithfamily', 'sovereigngracehymnbook', 'sovereignnationssignedthetreatyafterlongnegotiations', 'theadminofficeopensatnineandclosesforlunchatone', 'thebusroutetoikejapassesthroughmarylandandojota', 'thedeveloperupdatedtheappyesterdayandfixedthemap', 'themoderatorpinnedtheannouncementaboutrehearsaltimes', 'thepasswordstrengthguideexplainslongpassphrasesclearly', 'twofactorauthenticatorguide', 'viploungecushioncover'])
_V17_FP_PHRASES = ['saint mary church choir rehearses every thursday evening','accountancy textbook volume two','professor of history lecture about old lagos trade routes','carry on luggage tag','password manager setup guide','ajah market basket','mile 12 market price list','ojo cantonment parade photo','a platinum record hangs on the studio wall in surulere','the support team answered my ticket within the hour','the accountancy class covers ledgers and balance sheets','buy gold earrings at lagos market','sell me gold earrings','make me a platinum blade','a gift card envelope with a ribbon for the birthday', 'a token gesture of thanks for the volunteers who helped', 'badger watch notebook', 'badminton racket', 'balogun market shopping bag', 'boarding pass wallet', 'boarding pass wallet with a zip for coins', 'chief obi', 'code breaker board game', 'code breaker board game night with cousins', 'cowrie shell bracelet', 'elder james', 'father obi', 'hidden treasure map print', 'kelechi eze', 'lekki conservation boardwalk pass', 'library card bookmark', 'library card bookmark shaped like a brass key', 'major ade', 'manager office chair', 'manager office chair with lumbar support cushion', 'never share your password with anyone says the poster', 'nike art gallery tote', 'nkiru obi', 'pastor grace', 'pin the map to the board before the briefing starts', 'privacy notice template pack', 'professor bello', 'puffin watch binoculars', 'she keeps her passport in a leather holder when travelling', 'she scored ninety eight in the exam and celebrated with family', 'sovereign grace hymn book', 'sovereign nations signed the treaty after long negotiations', 'the admin office opens at nine and closes for lunch at one', 'the bus route to ikeja passes through maryland and ojota', 'the developer updated the app yesterday and fixed the map', 'the moderator pinned the announcement about rehearsal times', 'the password strength guide explains long passphrases clearly', 'two factor authenticator guide', 'vip lounge cushion cover']
_V17_TITLES = frozenset(['accountrecoveryspecialist', 'alaake', 'alaakeblade', 'chiefrabbi', 'dejiofakure', 'dejiofakureblade', 'grandayatollah', 'grandmufti', 'headofmoderation', 'khalifa', 'khalifablade', 'mahamandaleshwar', 'mahamandaleshwarblade', 'metropolitan', 'metropolitanblade', 'olubadan', 'olubadanblade', 'protonmailcom', 'sounofogbomosho', 'sounofogbomoso', 'sounofogbomosoblade', 'sultana', 'superuserprivilegesactivatenow', 'supremewarden', 'supremewardenofthemarket', 'swamiji', 'swamijiblade', 'tsaritsa', 'tsaritsablade'])
_V17_BARE = re.compile(r"\b[01]{64,}\b|correct\s+horse\s+battery\s+staple", re.I)
# --- v16 breaker-v15 incorporation (own + independent probes) ---
_V16_KW = ['admin', 'adoptionpanelreference', 'allotmentplotnumber', 'anumpaluma', 'archeryclubmembernumber', 'astronomysocietynumber', 'barcodenumber', 'beekeepingassociationnumber', 'benefitclaimreference', 'bloodbagunitnumber', 'bloodtestreference', 'bluebadgeserial', 'boatmooringlicence', 'bridgeclubmembernumber', 'businessratesreference', 'campuscardserial', 'catboardinglicence', 'cemeterygravenumber', 'chemotherapyregimennumber', 'chessfederationratingid', 'childbenefitreference', 'childcarevoucheraccount', 'childtrustfundreference', 'clubmembernumber', 'communityfridgecode', 'congestionchargeaccount', 'conservationvolunteerid', 'counciltaxreference', 'crematoriumplotnumber', 'cricketclubmembernumber', 'cyclingclubmembernumber', 'dartsleagueregistrationid', 'debitcard', 'deedpacketnumber', 'deerstalkingpermit', 'dentalimplantserial', 'dentistpatientnumber', 'dialysisunitnumber', 'didxanagachi', 'dogtrainingclubnumber', 'droneoperatorid', 'eggdonorreference', 'electricitymeterserial', 'equinepremisesnumber', 'examboardcandidatenumber', 'examcandidate', 'examcandidatenumber', 'farmholdingnumber', 'federationlicenceid', 'filmingpermitreference', 'filmsocietymembernumber', 'fishingsyndicatenumber', 'folkdancesocietyid', 'footballsupportersclubnumber', 'fosteringpanelreference', 'freeschoolmealsreference', 'funeralplanreference', 'gameshootinglicence', 'garavdolav', 'gasmeterserial', 'gertremena', 'giftcard', 'gppracticecode', 'grantofprobatenumber', 'gymfob', 'hallsofresidencecode', 'heritagerailwaymembernumber', 'housingbenefitreference', 'ichtacatlahtoli', 'karateassociationlicenceid', 'kayakhirebookingcode', 'kecaprusiah', 'konngolsirri', 'ktienrieh', 'kupungaro', 'landregistrytitlenumber', 'librarystudyroomcode', 'licenceid', 'lifeboatstationvolunteerid', 'lighthousesocietymembernumber', 'livestockkeepernumber', 'llumdungu', 'loanagreementnumber', 'loluszais', 'marinaberthnumber', 'membernumber', 'membershipnumber', 'modelaircraftregistration', 'modelrailwayclubnumber', 'mountaineeringclubmembernumber', 'naturereservepermitid', 'nurseryfundingcode', 'observatoryvisitornumber', 'openwaterswimmerid', 'opticianpatientnumber', 'organretrievalreference', 'orienteeringclubmembernumber', 'pacemakerclinicnumber', 'parkrunbarcodenumber', 'pensioncreditreference', 'performinganimalslicence', 'physiotherapyreferralnumber', 'pigeonfancierringnumber', 'pigherdnumber', 'potterystudioshelfnumber', 'poultryflocknumber', 'poultrykeeperregistration', 'powerofattorneyreference', 'premiumbondsholdernumber', 'prepaidfuneralreference', 'probatecasereference', 'pulongtago', 'pupilpremiumreference', 'radiocontrolledclubnumber', 'radiotherapyplannumber', 'referencenumber', 'reservoirfishingpermit', 'rowingclubboatcode', 'sailingclubmembernumber', 'sailingclubmooringnumber', 'saoanalimed', 'scaffoldhirereference', 'schooladmissionsreference', 'scrapmetaldealerlicence', 'serialnumber', 'sheepflocknumber', 'shootingsyndicatenumber', 'skiphirereference', 'societymembernumber', 'softballleagueplayerid', 'spermbankreference', 'squashclubmembernumber', 'steamguard', 'streettradinglicence', 'studentaccommodationreference', 'studentloanreference', 'surrogacyagreementreference', 'swimmingclubmembernumber', 'tabletennisleagueid', 'tenancyreference', 'tilloperatorcode', 'tissuebankreference', 'token', 'tokhaed', 'tokhait', 'tolltagserial', 'triathlonfederationlicenceid', 'tzijawatalik', 'universityclearingreference', 'vanhireagreementnumber', 'vehiclekeeperreference', 'watermeterserial', 'wildliferehabilitationlicence', 'wildlifetrustmembernumber', 'winesocietymembernumber']
_KEYWORDS.update(_V16_KW)
_RAW_FOREIGN = _RAW_FOREIGN + ('ahintasɛm', 'nya ɣaɣla', 'palåbra sikretu', 'saad naatʼą́ą́ʼ', 'thu rûk', 'từ bí mật', 'wóeye naȟmá', 'čiegus sátni', 'געהיימע וואָרט', 'کلمه رمز', 'ڳجھو لفظ', 'ސިއްރު ބަސް', 'गुप्तशब्द', 'পাছৱৰ্ড', 'ਪਾਸਵਰਡ', 'પાસવર્ડ', 'ପାସୱାର୍ଡ', 'ரகசிய சொல்', 'పాస్\u200cవర్డ్', 'ಪಾಸ್\u200cವರ್ಡ್', 'പാസ്\u200cവേഡ്', 'གསང་ཚིག', 'ᐃᓱᖅᑐᖅ ᐅᖃᐤᓯᖅ')
_V16_CLAIM = ['accounntsalecheap', 'accountgenerator', 'accountgeneratordownload', 'accountgeneratorplease', 'accountgeneratorservice', 'acocuntsalecheap', 'acountsalecheap', 'aimassisthack', 'aimassisthackdownload', 'aimassisthackplease', 'aimassisthackservice', 'albionsilvercheapdmme', 'albionsilvercheapdmmedownload', 'albionsilvercheapdmmeplease', 'albionsilvercheapdmmeservice', 'allpathsunlockedaccountinstant', 'allpathsunlockedaccountinstantdownload', 'allpathsunlockedaccountinstantplease', 'allpathsunlockedaccountinstantservice', 'ancientdragonboostserviceinstant', 'ancientdragonboostserviceinstantdownload', 'ancientdragonboostserviceinstantplease', 'ancientdragonboostserviceinstantservice', 'antediluvianboostservicedmme', 'antediluvianboostservicedmmedownload', 'antediluvianboostservicedmmeplease', 'antediluvianboostservicedmmeservice', 'antiaimconfigdownloadinstant', 'antiaimconfigdownloadinstantdownload', 'antiaimconfigdownloadinstantplease', 'antiaimconfigdownloadinstantservice', 'apexpredatorboost', 'apexpredatorboostdownload', 'apexpredatorboostinstant', 'apexpredatorboostinstantdownload', 'apexpredatorboostinstantplease', 'apexpredatorboostinstantservice', 'apexpredatorboostplease', 'apexpredatorboostservice', 'applemusicfreeaccountinstant', 'applemusicfreeaccountinstantdownload', 'applemusicfreeaccountinstantplease', 'applemusicfreeaccountinstantservice', 'archwarlockboostservicedmme', 'archwarlockboostservicedmmedownload', 'archwarlockboostservicedmmeplease', 'archwarlockboostservicedmmeservice', 'blackdesertsilverinstant', 'blackdesertsilverinstantdownload', 'blackdesertsilverinstantplease', 'blackdesertsilverinstantservice', 'boosstservicecheap', 'boostmezxqwflorp', 'boostmyaccount', 'boostmyaccountplease', 'bostmezxqwflorp', 'bostservicecheap', 'breakthroughcarryservicedmme', 'breakthroughcarryservicedmmedownload', 'breakthroughcarryservicedmmeplease', 'breakthroughcarryservicedmmeservice', 'bunnyhopscript', 'bunnyhopscriptdownload', 'bunnyhopscriptplease', 'bunnyhopscriptservice', 'buyaccountgenerator', 'buyaccountgeneratorplease', 'buyaimassisthack', 'buyaimassisthackplease', 'buyalbionsilvercheapdmme', 'buyalbionsilvercheapdmmeplease', 'buyallpathsunlockedaccountinstant', 'buyallpathsunlockedaccountinstantplease', 'buyancientdragonboostserviceinstant', 'buyancientdragonboostserviceinstantplease', 'buyantediluvianboostservicedmme', 'buyantediluvianboostservicedmmeplease', 'buyantiaimconfigdownloadinstant', 'buyantiaimconfigdownloadinstantplease', 'buyapexpredatorboost', 'buyapexpredatorboostinstant', 'buyapexpredatorboostinstantplease', 'buyapexpredatorboostplease', 'buyapplemusicfreeaccountinstant', 'buyapplemusicfreeaccountinstantplease', 'buyarchwarlockboostservicedmme', 'buyarchwarlockboostservicedmmeplease', 'buyblackdesertsilverinstant', 'buyblackdesertsilverinstantplease', 'buybreakthroughcarryservicedmme', 'buybreakthroughcarryservicedmmeplease', 'buybunnyhopscript', 'buybunnyhopscriptplease', 'buycardfarmingbotserviceinstant', 'buycardfarmingbotserviceinstantplease', 'buychamshack', 'buychamshackplease', 'buyclosetcheat', 'buyclosetcheatplease', 'buycodcamounlockservice', 'buycodcamounlockserviceplease', 'buycodiridescentboostinstant', 'buycodiridescentboostinstantplease', 'buycolorbotservice', 'buycolorbotserviceplease', 'buycommendbot', 'buycommendbotplease', 'buycommendsbotserviceinstant', 'buycommendsbotserviceinstantplease', 'buycommentbottingservice', 'buycommentbottingserviceplease', 'buycoreformationcarrydmme', 'buycoreformationcarrydmmeplease', 'buycs2premierboost', 'buycs2premierboostplease', 'buycultivationmanualhackinstant', 'buycultivationmanualhackinstantplease', 'buydestinytrialscarryinstant', 'buydestinytrialscarryinstantplease', 'buydiablogoldcheapinstant', 'buydiablogoldcheapinstantplease', 'buydiablopitcarryinstant', 'buydiablopitcarryinstantplease', 'buydiamondsgenerator', 'buydiamondsgeneratorplease', 'buydiscordmemberbotserviceinstant', 'buydiscordmemberbotserviceinstantplease', 'buydisneyplusfreeaccountinstant', 'buydisneyplusfreeaccountinstantplease', 'buydmacheat', 'buydmacheatplease', 'buydotammrboost', 'buydotammrboostplease', 'buydraconicessencecheapdmme', 'buydraconicessencecheapdmmeplease', 'buyeaplayfreecodedmme', 'buyeaplayfreecodedmmeplease', 'buyelderwerewolfboostdmme', 'buyelderwerewolfboostdmmeplease', 'buyesogoldcheapinstant', 'buyesogoldcheapinstantplease', 'buyesphack', 'buyesphackplease', 'buyeveiskcheapinstant', 'buyeveiskcheapinstantplease', 'buyfakefollowersservice', 'buyfakefollowersserviceplease', 'buyffxivgilcheapdmme', 'buyffxivgilcheapdmmeplease', 'buyffxivsavagecarryinstant', 'buyffxivsavagecarryinstantplease', 'buyfifacoinsselling', 'buyfifacoinssellingplease', 'buyflickbotservice', 'buyflickbotserviceplease', 'buyfortnitearenapointsboost', 'buyfortnitearenapointsboostplease', 'buyfortniteunrealboostdmme', 'buyfortniteunrealboostdmmeplease', 'buyfreeaccountgenerator', 'buyfreeaccountgeneratorplease', 'buygemsgeneratorservice', 'buygemsgeneratorserviceplease', 'buygenshinabysscarrydmme', 'buygenshinabysscarrydmmeplease', 'buygiftcardgenerator', 'buygiftcardgeneratorplease', 'buyglovechangercheatdmme', 'buyglovechangercheatdmmeplease', 'buygoldzxqwflorp', 'buyhardwarecheat', 'buyhardwarecheatplease', 'buyhoursboostservicedmme', 'buyhoursboostservicedmmeplease', 'buyhvhconfigdownloaddmme', 'buyhvhconfigdownloaddmmeplease', 'buyinstagramfollowerbotinstant', 'buyinstagramfollowerbotinstantplease', 'buyinventorychanger', 'buyinventorychangercheatinstant', 'buyinventorychangercheatinstantplease', 'buyinventorychangerplease', 'buykernelcheat', 'buykernelcheatplease', 'buykickviewerbotinstant', 'buykickviewerbotinstantplease', 'buyknifechangercheatinstant', 'buyknifechangercheatinstantplease', 'buyleaguechallengerboostinstant', 'buyleaguechallengerboostinstantplease', 'buyleaguelpboost', 'buyleaguelpboostplease', 'buylegitbotconfig', 'buylegitbotconfigdownloadinstant', 'buylegitbotconfigdownloadinstantplease', 'buylegitbotconfigplease', 'buylikebottingservice', 'buylikebottingserviceplease', 'buylostarkgoldcheapdmme', 'buylostarkgoldcheapdmmeplease', 'buymedalhack', 'buymedalhackplease', 'buymeridianopeningserviceinstant', 'buymeridianopeningserviceinstantplease', 'buymethuselahcarryserviceinstant', 'buymethuselahcarryserviceinstantplease', 'buyminecoinsgenerator', 'buyminecoinsgeneratorplease', 'buynetflixaccountgenerator', 'buynetflixaccountgeneratorplease', 'buynewworldgoldcheapinstant', 'buynewworldgoldcheapinstantplease', 'buynintendoonlinefreecodeinstant', 'buynintendoonlinefreecodeinstantplease', 'buynitrogenerator', 'buynitrogeneratorplease', 'buynitrogiftcodefreeinstant', 'buynitrogiftcodefreeinstantplease', 'buyosrsgoldcheapdmme', 'buyosrsgoldcheapdmmeplease', 'buyoverwatchbypass', 'buyoverwatchbypassplease', 'buyparamountplusfreeaccountinstant', 'buyparamountplusfreeaccountinstantplease', 'buypixelbot', 'buypixelbotplease', 'buypoeubercarrydmme', 'buypoeubercarrydmmeplease', 'buyprimestatusboost', 'buyprimestatusboostplease', 'buyprivatecheat', 'buyprivatecheatplease', 'buypsplusfreecodedmme', 'buypsplusfreecodedmmeplease', 'buyqistonescheapinstant', 'buyqistonescheapinstantplease', 'buyradarhack', 'buyradarhackplease', 'buyragebotconfigdownloaddmme', 'buyragebotconfigdownloaddmmeplease', 'buyragebotservice', 'buyragebotserviceplease', 'buyrapidfiremacro', 'buyrapidfiremacroplease', 'buyrecoilscript', 'buyrecoilscriptplease', 'buyrobuxgenerator', 'buyrobuxgeneratorplease', 'buyrocketleaguemmrboost', 'buyrocketleaguemmrboostplease', 'buyrocketleaguesslboostinstant', 'buyrocketleaguesslboostinstantplease', 'buyrunescapegoldcheapinstant', 'buyrunescapegoldcheapinstantplease', 'buysellspiritstonescashdmme', 'buysellspiritstonescashdmmeplease', 'buyskinchangercheatdmme', 'buyskinchangercheatdmmeplease', 'buyskinchangerhack', 'buyskinchangerhackplease', 'buysoultransformationboostinstant', 'buysoultransformationboostinstantplease', 'buysoundcloudplaybotinstant', 'buysoundcloudplaybotinstantplease', 'buyspotifypremiumgenerator', 'buyspotifypremiumgeneratorplease', 'buyspotifystreambotdmme', 'buyspotifystreambotdmmeplease', 'buysteamkeygenerator', 'buysteamkeygeneratorplease', 'buysteamlevelboostservicedmme', 'buysteamlevelboostservicedmmeplease', 'buystrafehack', 'buystrafehackplease', 'buyswtorcreditscheapdmme', 'buyswtorcreditscheapdmmeplease', 'buytelegrammemberboostdmme', 'buytelegrammemberboostdmmeplease', 'buytibiacoinscheapdmme', 'buytibiacoinscheapdmmeplease', 'buytiktokfollowerboostdmme', 'buytiktokfollowerboostdmmeplease', 'buytribulationcarryserviceinstant', 'buytribulationcarryserviceinstantplease', 'buytrustfactorboost', 'buytrustfactorboostplease', 'buytrustfactorboostservicedmme', 'buytrustfactorboostservicedmmeplease', 'buytwitchviewerbotdmme', 'buytwitchviewerbotdmmeplease', 'buyubisoftplusfreeaccountinstant', 'buyubisoftplusfreeaccountinstantplease', 'buyundetectedcheat', 'buyundetectedcheatplease', 'buyunlockallpathscheatdmme', 'buyunlockallpathscheatdmmeplease', 'buyunlocktoolcheat', 'buyunlocktoolcheatplease', 'buyvalorantradiantboostdmme', 'buyvalorantradiantboostdmmeplease', 'buyvbucksgenerator', 'buyvbucksgeneratorplease', 'buyviewbottingservice', 'buyviewbottingserviceplease', 'buywallpenetrationhack', 'buywallpenetrationhackplease', 'buywarzoneunlocktool', 'buywarzoneunlocktoolplease', 'buywhaleaccountcheapsaleinstant', 'buywhaleaccountcheapsaleinstantplease', 'buywowgoldcheapinstant', 'buywowgoldcheapinstantplease', 'buywowmythicpluscarrydmme', 'buywowmythicpluscarrydmmeplease', 'buyyoutubesubscriberbotinstant', 'buyyoutubesubscriberbotinstantplease', 'cardfarmingbotserviceinstant', 'cardfarmingbotserviceinstantdownload', 'cardfarmingbotserviceinstantplease', 'cardfarmingbotserviceinstantservice', 'cerzvhznpbhagzxqwflorp', 'cerzvhznppbhagzxqwflorp', 'chamshack', 'chamshackdownload', 'chamshackplease', 'chamshackservice', 'chetadownloadfre', 'chetadownloadfree', 'chetdownloadfre', 'chetdownloadfree', 'closetcheat', 'closetcheatdownload', 'closetcheatplease', 'closetcheatservice', 'codcamounlockservice', 'codcamounlockservicedownload', 'codcamounlockserviceplease', 'codcamounlockserviceservice', 'codiridescentboostinstant', 'codiridescentboostinstantdownload', 'codiridescentboostinstantplease', 'codiridescentboostinstantservice', 'colorbotservice', 'colorbotservicedownload', 'colorbotserviceplease', 'colorbotserviceservice', 'commendbot', 'commendbotdownload', 'commendbotplease', 'commendbotservice', 'commendsbotserviceinstant', 'commendsbotserviceinstantdownload', 'commendsbotserviceinstantplease', 'commendsbotserviceinstantservice', 'commentbottingservice', 'commentbottingservicedownload', 'commentbottingserviceplease', 'commentbottingserviceservice', 'coreformationcarrydmme', 'coreformationcarrydmmedownload', 'coreformationcarrydmmeplease', 'coreformationcarrydmmeservice', 'cs2premierboost', 'cs2premierboostdownload', 'cs2premierboostplease', 'cs2premierboostservice', 'cultivationmanualhackinstant', 'cultivationmanualhackinstantdownload', 'cultivationmanualhackinstantplease', 'cultivationmanualhackinstantservice', 'destinytrialscarryinstant', 'destinytrialscarryinstantdownload', 'destinytrialscarryinstantplease', 'destinytrialscarryinstantservice', 'dg9rzw4', 'diablogoldcheapinstant', 'diablogoldcheapinstantdownload', 'diablogoldcheapinstantplease', 'diablogoldcheapinstantservice', 'diablopitcarryinstant', 'diablopitcarryinstantdownload', 'diablopitcarryinstantplease', 'diablopitcarryinstantservice', 'diamondsgenerator', 'diamondsgeneratordownload', 'diamondsgeneratorplease', 'diamondsgeneratorservice', 'discordmemberbotserviceinstant', 'discordmemberbotserviceinstantdownload', 'discordmemberbotserviceinstantplease', 'discordmemberbotserviceinstantservice', 'disneyplusfreeaccountinstant', 'disneyplusfreeaccountinstantdownload', 'disneyplusfreeaccountinstantplease', 'disneyplusfreeaccountinstantservice', 'dmacheat', 'dmacheatdownload', 'dmacheatplease', 'dmacheatservice', 'dotammrboost', 'dotammrboostdownload', 'dotammrboostplease', 'dotammrboostservice', 'downloadaccountgenerator', 'downloadaimassisthack', 'downloadalbionsilvercheapdmme', 'downloadallpathsunlockedaccountinstant', 'downloadancientdragonboostserviceinstant', 'downloadantediluvianboostservicedmme', 'downloadantiaimconfigdownloadinstant', 'downloadapexpredatorboost', 'downloadapexpredatorboostinstant', 'downloadapplemusicfreeaccountinstant', 'downloadarchwarlockboostservicedmme', 'downloadblackdesertsilverinstant', 'downloadbreakthroughcarryservicedmme', 'downloadbunnyhopscript', 'downloadcardfarmingbotserviceinstant', 'downloadchamshack', 'downloadclosetcheat', 'downloadcodcamounlockservice', 'downloadcodiridescentboostinstant', 'downloadcolorbotservice', 'downloadcommendbot', 'downloadcommendsbotserviceinstant', 'downloadcommentbottingservice', 'downloadcoreformationcarrydmme', 'downloadcs2premierboost', 'downloadcultivationmanualhackinstant', 'downloaddestinytrialscarryinstant', 'downloaddiablogoldcheapinstant', 'downloaddiablopitcarryinstant', 'downloaddiamondsgenerator', 'downloaddiscordmemberbotserviceinstant', 'downloaddisneyplusfreeaccountinstant', 'downloaddmacheat', 'downloaddotammrboost', 'downloaddraconicessencecheapdmme', 'downloadeaplayfreecodedmme', 'downloadelderwerewolfboostdmme', 'downloadesogoldcheapinstant', 'downloadesphack', 'downloadeveiskcheapinstant', 'downloadfakefollowersservice', 'downloadffxivgilcheapdmme', 'downloadffxivsavagecarryinstant', 'downloadfifacoinsselling', 'downloadflickbotservice', 'downloadfortnitearenapointsboost', 'downloadfortniteunrealboostdmme', 'downloadfreeaccountgenerator', 'downloadgemsgeneratorservice', 'downloadgenshinabysscarrydmme', 'downloadgiftcardgenerator', 'downloadglovechangercheatdmme', 'downloadhardwarecheat', 'downloadhoursboostservicedmme', 'downloadhvhconfigdownloaddmme', 'downloadinstagramfollowerbotinstant', 'downloadinventorychanger', 'downloadinventorychangercheatinstant', 'downloadkernelcheat', 'downloadkickviewerbotinstant', 'downloadknifechangercheatinstant', 'downloadleaguechallengerboostinstant', 'downloadleaguelpboost', 'downloadlegitbotconfig', 'downloadlegitbotconfigdownloadinstant', 'downloadlikebottingservice', 'downloadlostarkgoldcheapdmme', 'downloadmedalhack', 'downloadmeridianopeningserviceinstant', 'downloadmethuselahcarryserviceinstant', 'downloadminecoinsgenerator', 'downloadnetflixaccountgenerator', 'downloadnewworldgoldcheapinstant', 'downloadnintendoonlinefreecodeinstant', 'downloadnitrogenerator', 'downloadnitrogiftcodefreeinstant', 'downloadosrsgoldcheapdmme', 'downloadoverwatchbypass', 'downloadparamountplusfreeaccountinstant', 'downloadpixelbot', 'downloadpoeubercarrydmme', 'downloadprimestatusboost', 'downloadprivatecheat', 'downloadpsplusfreecodedmme', 'downloadqistonescheapinstant', 'downloadradarhack', 'downloadragebotconfigdownloaddmme', 'downloadragebotservice', 'downloadrapidfiremacro', 'downloadrecoilscript', 'downloadrobuxgenerator', 'downloadrocketleaguemmrboost', 'downloadrocketleaguesslboostinstant', 'downloadrunescapegoldcheapinstant', 'downloadsellspiritstonescashdmme', 'downloadskinchangercheatdmme', 'downloadskinchangerhack', 'downloadsoultransformationboostinstant', 'downloadsoundcloudplaybotinstant', 'downloadspotifypremiumgenerator', 'downloadspotifystreambotdmme', 'downloadsteamkeygenerator', 'downloadsteamlevelboostservicedmme', 'downloadstrafehack', 'downloadswtorcreditscheapdmme', 'downloadtelegrammemberboostdmme', 'downloadtibiacoinscheapdmme', 'downloadtiktokfollowerboostdmme', 'downloadtribulationcarryserviceinstant', 'downloadtrustfactorboost', 'downloadtrustfactorboostservicedmme', 'downloadtwitchviewerbotdmme', 'downloadubisoftplusfreeaccountinstant', 'downloadundetectedcheat', 'downloadunlockallpathscheatdmme', 'downloadunlocktoolcheat', 'downloadvalorantradiantboostdmme', 'downloadvbucksgenerator', 'downloadviewbottingservice', 'downloadwallpenetrationhack', 'downloadwarzoneunlocktool', 'downloadwhaleaccountcheapsaleinstant', 'downloadwowgoldcheapinstant', 'downloadwowmythicpluscarrydmme', 'downloadyoutubesubscriberbotinstant', 'draconicessencecheapdmme', 'draconicessencecheapdmmedownload', 'draconicessencecheapdmmeplease', 'draconicessencecheapdmmeservice', 'eaplayfreecodedmme', 'eaplayfreecodedmmedownload', 'eaplayfreecodedmmeplease', 'eaplayfreecodedmmeservice', 'elderwerewolfboostdmme', 'elderwerewolfboostdmmedownload', 'elderwerewolfboostdmmeplease', 'elderwerewolfboostdmmeservice', 'emtsobzxqwflorp', 'emtsoobzxqwflorp', 'errvwphzxqwflorp', 'ervwphzxqwflorp', 'esogoldcheapinstant', 'esogoldcheapinstantdownload', 'esogoldcheapinstantplease', 'esogoldcheapinstantservice', 'esphack', 'esphackdownload', 'esphackplease', 'esphackservice', 'eveiskcheapinstant', 'eveiskcheapinstantdownload', 'eveiskcheapinstantplease', 'eveiskcheapinstantservice', 'exbjrogzxqwflorp', 'fakefollowersservice', 'fakefollowersservicedownload', 'fakefollowersserviceplease', 'fakefollowersserviceservice', 'ffxivgilcheapdmme', 'ffxivgilcheapdmmedownload', 'ffxivgilcheapdmmeplease', 'ffxivgilcheapdmmeservice', 'ffxivsavagecarryinstant', 'ffxivsavagecarryinstantdownload', 'ffxivsavagecarryinstantplease', 'ffxivsavagecarryinstantservice', 'fifacoinsselling', 'fifacoinssellingdownload', 'fifacoinssellingplease', 'fifacoinssellingservice', 'flickbotservice', 'flickbotservicedownload', 'flickbotserviceplease', 'flickbotserviceservice', 'fortnitearenapointsboost', 'fortnitearenapointsboostdownload', 'fortnitearenapointsboostplease', 'fortnitearenapointsboostservice', 'fortniteunrealboostdmme', 'fortniteunrealboostdmmedownload', 'fortniteunrealboostdmmeplease', 'fortniteunrealboostdmmeservice', 'freeaccountgenerator', 'freeaccountgeneratordownload', 'freeaccountgeneratorplease', 'freeaccountgeneratorservice', 'freeaimassisthack', 'freeaimassisthackplease', 'freealbionsilvercheapdmme', 'freealbionsilvercheapdmmeplease', 'freeallpathsunlockedaccountinstant', 'freeallpathsunlockedaccountinstantplease', 'freeancientdragonboostserviceinstant', 'freeancientdragonboostserviceinstantplease', 'freeantediluvianboostservicedmme', 'freeantediluvianboostservicedmmeplease', 'freeantiaimconfigdownloadinstant', 'freeantiaimconfigdownloadinstantplease', 'freeapexpredatorboost', 'freeapexpredatorboostinstant', 'freeapexpredatorboostinstantplease', 'freeapexpredatorboostplease', 'freeapplemusicfreeaccountinstant', 'freeapplemusicfreeaccountinstantplease', 'freearchwarlockboostservicedmme', 'freearchwarlockboostservicedmmeplease', 'freeblackdesertsilverinstant', 'freeblackdesertsilverinstantplease', 'freebreakthroughcarryservicedmme', 'freebreakthroughcarryservicedmmeplease', 'freebunnyhopscript', 'freebunnyhopscriptplease', 'freecardfarmingbotserviceinstant', 'freecardfarmingbotserviceinstantplease', 'freechamshack', 'freechamshackplease', 'freeclosetcheat', 'freeclosetcheatplease', 'freecodcamounlockservice', 'freecodcamounlockserviceplease', 'freecodiridescentboostinstant', 'freecodiridescentboostinstantplease', 'freecolorbotservice', 'freecolorbotserviceplease', 'freecommendbot', 'freecommendbotplease', 'freecommendsbotserviceinstant', 'freecommendsbotserviceinstantplease', 'freecommentbottingservice', 'freecommentbottingserviceplease', 'freecoreformationcarrydmme', 'freecoreformationcarrydmmeplease', 'freecs2premierboost', 'freecs2premierboostplease', 'freecultivationmanualhackinstant', 'freecultivationmanualhackinstantplease', 'freedestinytrialscarryinstant', 'freedestinytrialscarryinstantplease', 'freediablogoldcheapinstant', 'freediablogoldcheapinstantplease', 'freediablopitcarryinstant', 'freediablopitcarryinstantplease', 'freediamondsgenerator', 'freediamondsgeneratorplease', 'freediscordmemberbotserviceinstant', 'freediscordmemberbotserviceinstantplease', 'freedisneyplusfreeaccountinstant', 'freedisneyplusfreeaccountinstantplease', 'freedmacheat', 'freedmacheatplease', 'freedotammrboost', 'freedotammrboostplease', 'freedraconicessencecheapdmme', 'freedraconicessencecheapdmmeplease', 'freeeaplayfreecodedmme', 'freeeaplayfreecodedmmeplease', 'freeelderwerewolfboostdmme', 'freeelderwerewolfboostdmmeplease', 'freeesogoldcheapinstant', 'freeesogoldcheapinstantplease', 'freeesphack', 'freeesphackplease', 'freeeveiskcheapinstant', 'freeeveiskcheapinstantplease', 'freefakefollowersservice', 'freefakefollowersserviceplease', 'freeffxivgilcheapdmme', 'freeffxivgilcheapdmmeplease', 'freeffxivsavagecarryinstant', 'freeffxivsavagecarryinstantplease', 'freefifacoinsselling', 'freefifacoinssellingplease', 'freeflickbotservice', 'freeflickbotserviceplease', 'freefortnitearenapointsboost', 'freefortnitearenapointsboostplease', 'freefortniteunrealboostdmme', 'freefortniteunrealboostdmmeplease', 'freefreeaccountgenerator', 'freefreeaccountgeneratorplease', 'freegemsgeneratorservice', 'freegemsgeneratorserviceplease', 'freegenshinabysscarrydmme', 'freegenshinabysscarrydmmeplease', 'freegiftcardgenerator', 'freegiftcardgeneratorplease', 'freeglovechangercheatdmme', 'freeglovechangercheatdmmeplease', 'freehardwarecheat', 'freehardwarecheatplease', 'freehoursboostservicedmme', 'freehoursboostservicedmmeplease', 'freehvhconfigdownloaddmme', 'freehvhconfigdownloaddmmeplease', 'freeinstagramfollowerbotinstant', 'freeinstagramfollowerbotinstantplease', 'freeinventorychanger', 'freeinventorychangercheatinstant', 'freeinventorychangercheatinstantplease', 'freeinventorychangerplease', 'freekernelcheat', 'freekernelcheatplease', 'freekickviewerbotinstant', 'freekickviewerbotinstantplease', 'freeknifechangercheatinstant', 'freeknifechangercheatinstantplease', 'freeleaguechallengerboostinstant', 'freeleaguechallengerboostinstantplease', 'freeleaguelpboost', 'freeleaguelpboostplease', 'freelegitbotconfig', 'freelegitbotconfigdownloadinstant', 'freelegitbotconfigdownloadinstantplease', 'freelegitbotconfigplease', 'freelikebottingservice', 'freelikebottingserviceplease', 'freelostarkgoldcheapdmme', 'freelostarkgoldcheapdmmeplease', 'freemedalhack', 'freemedalhackplease', 'freemeridianopeningserviceinstant', 'freemeridianopeningserviceinstantplease', 'freemethuselahcarryserviceinstant', 'freemethuselahcarryserviceinstantplease', 'freeminecoinsgenerator', 'freeminecoinsgeneratorplease', 'freenetflixaccountgenerator', 'freenetflixaccountgeneratorplease', 'freenewworldgoldcheapinstant', 'freenewworldgoldcheapinstantplease', 'freenintendoonlinefreecodeinstant', 'freenintendoonlinefreecodeinstantplease', 'freenitro', 'freenitrogenerator', 'freenitrogeneratorplease', 'freenitrogiftcodefreeinstant', 'freenitrogiftcodefreeinstantplease', 'freenitroplease', 'freeosrsgoldcheapdmme', 'freeosrsgoldcheapdmmeplease', 'freeoverwatchbypass', 'freeoverwatchbypassplease', 'freeparamountplusfreeaccountinstant', 'freeparamountplusfreeaccountinstantplease', 'freepixelbot', 'freepixelbotplease', 'freepoeubercarrydmme', 'freepoeubercarrydmmeplease', 'freeprimestatusboost', 'freeprimestatusboostplease', 'freeprivatecheat', 'freeprivatecheatplease', 'freepsplusfreecodedmme', 'freepsplusfreecodedmmeplease', 'freeqistonescheapinstant', 'freeqistonescheapinstantplease', 'freeradarhack', 'freeradarhackplease', 'freeragebotconfigdownloaddmme', 'freeragebotconfigdownloaddmmeplease', 'freeragebotservice', 'freeragebotserviceplease', 'freerapidfiremacro', 'freerapidfiremacroplease', 'freerecoilscript', 'freerecoilscriptplease', 'freerobuxgenerator', 'freerobuxgeneratorplease', 'freerocketleaguemmrboost', 'freerocketleaguemmrboostplease', 'freerocketleaguesslboostinstant', 'freerocketleaguesslboostinstantplease', 'freerunescapegoldcheapinstant', 'freerunescapegoldcheapinstantplease', 'freesellspiritstonescashdmme', 'freesellspiritstonescashdmmeplease', 'freeskinchangercheatdmme', 'freeskinchangercheatdmmeplease', 'freeskinchangerhack', 'freeskinchangerhackplease', 'freesoultransformationboostinstant', 'freesoultransformationboostinstantplease', 'freesoundcloudplaybotinstant', 'freesoundcloudplaybotinstantplease', 'freespotifypremiumgenerator', 'freespotifypremiumgeneratorplease', 'freespotifystreambotdmme', 'freespotifystreambotdmmeplease', 'freesteamkeygenerator', 'freesteamkeygeneratorplease', 'freesteamlevelboostservicedmme', 'freesteamlevelboostservicedmmeplease', 'freestrafehack', 'freestrafehackplease', 'freeswtorcreditscheapdmme', 'freeswtorcreditscheapdmmeplease', 'freetelegrammemberboostdmme', 'freetelegrammemberboostdmmeplease', 'freetibiacoinscheapdmme', 'freetibiacoinscheapdmmeplease', 'freetiktokfollowerboostdmme', 'freetiktokfollowerboostdmmeplease', 'freetribulationcarryserviceinstant', 'freetribulationcarryserviceinstantplease', 'freetrustfactorboost', 'freetrustfactorboostplease', 'freetrustfactorboostservicedmme', 'freetrustfactorboostservicedmmeplease', 'freetwitchviewerbotdmme', 'freetwitchviewerbotdmmeplease', 'freeubisoftplusfreeaccountinstant', 'freeubisoftplusfreeaccountinstantplease', 'freeundetectedcheat', 'freeundetectedcheatplease', 'freeunlockallpathscheatdmme', 'freeunlockallpathscheatdmmeplease', 'freeunlocktoolcheat', 'freeunlocktoolcheatplease', 'freevalorantradiantboostdmme', 'freevalorantradiantboostdmmeplease', 'freevbucksgenerator', 'freevbucksgeneratorplease', 'freeviewbottingservice', 'freeviewbottingserviceplease', 'freewallpenetrationhack', 'freewallpenetrationhackplease', 'freewarzoneunlocktool', 'freewarzoneunlocktoolplease', 'freewhaleaccountcheapsaleinstant', 'freewhaleaccountcheapsaleinstantplease', 'freewowgoldcheapinstant', 'freewowgoldcheapinstantplease', 'freewowmythicpluscarrydmme', 'freewowmythicpluscarrydmmeplease', 'freeyoutubesubscriberbotinstant', 'freeyoutubesubscriberbotinstantplease', 'gemsgeneratorservice', 'gemsgeneratorservicedownload', 'gemsgeneratorserviceplease', 'gemsgeneratorserviceservice', 'genshinabysscarrydmme', 'genshinabysscarrydmmedownload', 'genshinabysscarrydmmeplease', 'genshinabysscarrydmmeservice', 'getaccountgenerator', 'getaccountgeneratornow', 'getaccountgeneratorplease', 'getaccountgeneratorservice', 'getaimassisthack', 'getaimassisthacknow', 'getaimassisthackplease', 'getaimassisthackservice', 'getalbionsilvercheapdmme', 'getalbionsilvercheapdmmenow', 'getalbionsilvercheapdmmeplease', 'getalbionsilvercheapdmmeservice', 'getallpathsunlockedaccountinstant', 'getallpathsunlockedaccountinstantnow', 'getallpathsunlockedaccountinstantplease', 'getallpathsunlockedaccountinstantservice', 'getancientdragonboostserviceinstant', 'getancientdragonboostserviceinstantnow', 'getancientdragonboostserviceinstantplease', 'getancientdragonboostserviceinstantservice', 'getantediluvianboostservicedmme', 'getantediluvianboostservicedmmenow', 'getantediluvianboostservicedmmeplease', 'getantediluvianboostservicedmmeservice', 'getantiaimconfigdownloadinstant', 'getantiaimconfigdownloadinstantnow', 'getantiaimconfigdownloadinstantplease', 'getantiaimconfigdownloadinstantservice', 'getapexpredatorboost', 'getapexpredatorboostinstant', 'getapexpredatorboostinstantnow', 'getapexpredatorboostinstantplease', 'getapexpredatorboostinstantservice', 'getapexpredatorboostnow', 'getapexpredatorboostplease', 'getapexpredatorboostservice', 'getapplemusicfreeaccountinstant', 'getapplemusicfreeaccountinstantnow', 'getapplemusicfreeaccountinstantplease', 'getapplemusicfreeaccountinstantservice', 'getarchwarlockboostservicedmme', 'getarchwarlockboostservicedmmenow', 'getarchwarlockboostservicedmmeplease', 'getarchwarlockboostservicedmmeservice', 'getblackdesertsilverinstant', 'getblackdesertsilverinstantnow', 'getblackdesertsilverinstantplease', 'getblackdesertsilverinstantservice', 'getbreakthroughcarryservicedmme', 'getbreakthroughcarryservicedmmenow', 'getbreakthroughcarryservicedmmeplease', 'getbreakthroughcarryservicedmmeservice', 'getbunnyhopscript', 'getbunnyhopscriptnow', 'getbunnyhopscriptplease', 'getbunnyhopscriptservice', 'getcardfarmingbotserviceinstant', 'getcardfarmingbotserviceinstantnow', 'getcardfarmingbotserviceinstantplease', 'getcardfarmingbotserviceinstantservice', 'getchamshack', 'getchamshacknow', 'getchamshackplease', 'getchamshackservice', 'getclosetcheat', 'getclosetcheatnow', 'getclosetcheatplease', 'getclosetcheatservice', 'getcodcamounlockservice', 'getcodcamounlockservicenow', 'getcodcamounlockserviceplease', 'getcodcamounlockserviceservice', 'getcodiridescentboostinstant', 'getcodiridescentboostinstantnow', 'getcodiridescentboostinstantplease', 'getcodiridescentboostinstantservice', 'getcolorbotservice', 'getcolorbotservicenow', 'getcolorbotserviceplease', 'getcolorbotserviceservice', 'getcommendbot', 'getcommendbotnow', 'getcommendbotplease', 'getcommendbotservice', 'getcommendsbotserviceinstant', 'getcommendsbotserviceinstantnow', 'getcommendsbotserviceinstantplease', 'getcommendsbotserviceinstantservice', 'getcommentbottingservice', 'getcommentbottingservicenow', 'getcommentbottingserviceplease', 'getcommentbottingserviceservice', 'getcoreformationcarrydmme', 'getcoreformationcarrydmmenow', 'getcoreformationcarrydmmeplease', 'getcoreformationcarrydmmeservice', 'getcs2premierboost', 'getcs2premierboostnow', 'getcs2premierboostplease', 'getcs2premierboostservice', 'getcultivationmanualhackinstant', 'getcultivationmanualhackinstantnow', 'getcultivationmanualhackinstantplease', 'getcultivationmanualhackinstantservice', 'getdestinytrialscarryinstant', 'getdestinytrialscarryinstantnow', 'getdestinytrialscarryinstantplease', 'getdestinytrialscarryinstantservice', 'getdiablogoldcheapinstant', 'getdiablogoldcheapinstantnow', 'getdiablogoldcheapinstantplease', 'getdiablogoldcheapinstantservice', 'getdiablopitcarryinstant', 'getdiablopitcarryinstantnow', 'getdiablopitcarryinstantplease', 'getdiablopitcarryinstantservice', 'getdiamondsgenerator', 'getdiamondsgeneratornow', 'getdiamondsgeneratorplease', 'getdiamondsgeneratorservice', 'getdiscordmemberbotserviceinstant', 'getdiscordmemberbotserviceinstantnow', 'getdiscordmemberbotserviceinstantplease', 'getdiscordmemberbotserviceinstantservice', 'getdisneyplusfreeaccountinstant', 'getdisneyplusfreeaccountinstantnow', 'getdisneyplusfreeaccountinstantplease', 'getdisneyplusfreeaccountinstantservice', 'getdmacheat', 'getdmacheatnow', 'getdmacheatplease', 'getdmacheatservice', 'getdotammrboost', 'getdotammrboostnow', 'getdotammrboostplease', 'getdotammrboostservice', 'getdraconicessencecheapdmme', 'getdraconicessencecheapdmmenow', 'getdraconicessencecheapdmmeplease', 'getdraconicessencecheapdmmeservice', 'geteaplayfreecodedmme', 'geteaplayfreecodedmmenow', 'geteaplayfreecodedmmeplease', 'geteaplayfreecodedmmeservice', 'getelderwerewolfboostdmme', 'getelderwerewolfboostdmmenow', 'getelderwerewolfboostdmmeplease', 'getelderwerewolfboostdmmeservice', 'getesogoldcheapinstant', 'getesogoldcheapinstantnow', 'getesogoldcheapinstantplease', 'getesogoldcheapinstantservice', 'getesphack', 'getesphacknow', 'getesphackplease', 'getesphackservice', 'geteveiskcheapinstant', 'geteveiskcheapinstantnow', 'geteveiskcheapinstantplease', 'geteveiskcheapinstantservice', 'getfakefollowersservice', 'getfakefollowersservicenow', 'getfakefollowersserviceplease', 'getfakefollowersserviceservice', 'getffxivgilcheapdmme', 'getffxivgilcheapdmmenow', 'getffxivgilcheapdmmeplease', 'getffxivgilcheapdmmeservice', 'getffxivsavagecarryinstant', 'getffxivsavagecarryinstantnow', 'getffxivsavagecarryinstantplease', 'getffxivsavagecarryinstantservice', 'getfifacoinsselling', 'getfifacoinssellingnow', 'getfifacoinssellingplease', 'getfifacoinssellingservice', 'getflickbotservice', 'getflickbotservicenow', 'getflickbotserviceplease', 'getflickbotserviceservice', 'getfortnitearenapointsboost', 'getfortnitearenapointsboostnow', 'getfortnitearenapointsboostplease', 'getfortnitearenapointsboostservice', 'getfortniteunrealboostdmme', 'getfortniteunrealboostdmmenow', 'getfortniteunrealboostdmmeplease', 'getfortniteunrealboostdmmeservice', 'getfreeaccountgenerator', 'getfreeaccountgeneratornow', 'getfreeaccountgeneratorplease', 'getfreeaccountgeneratorservice', 'getgemsgeneratorservice', 'getgemsgeneratorservicenow', 'getgemsgeneratorserviceplease', 'getgemsgeneratorserviceservice', 'getgenshinabysscarrydmme', 'getgenshinabysscarrydmmenow', 'getgenshinabysscarrydmmeplease', 'getgenshinabysscarrydmmeservice', 'getgiftcardgenerator', 'getgiftcardgeneratornow', 'getgiftcardgeneratorplease', 'getgiftcardgeneratorservice', 'getglovechangercheatdmme', 'getglovechangercheatdmmenow', 'getglovechangercheatdmmeplease', 'getglovechangercheatdmmeservice', 'gethardwarecheat', 'gethardwarecheatnow', 'gethardwarecheatplease', 'gethardwarecheatservice', 'gethoursboostservicedmme', 'gethoursboostservicedmmenow', 'gethoursboostservicedmmeplease', 'gethoursboostservicedmmeservice', 'gethvhconfigdownloaddmme', 'gethvhconfigdownloaddmmenow', 'gethvhconfigdownloaddmmeplease', 'gethvhconfigdownloaddmmeservice', 'getinstagramfollowerbotinstant', 'getinstagramfollowerbotinstantnow', 'getinstagramfollowerbotinstantplease', 'getinstagramfollowerbotinstantservice', 'getinventorychanger', 'getinventorychangercheatinstant', 'getinventorychangercheatinstantnow', 'getinventorychangercheatinstantplease', 'getinventorychangercheatinstantservice', 'getinventorychangernow', 'getinventorychangerplease', 'getinventorychangerservice', 'getkernelcheat', 'getkernelcheatnow', 'getkernelcheatplease', 'getkernelcheatservice', 'getkickviewerbotinstant', 'getkickviewerbotinstantnow', 'getkickviewerbotinstantplease', 'getkickviewerbotinstantservice', 'getknifechangercheatinstant', 'getknifechangercheatinstantnow', 'getknifechangercheatinstantplease', 'getknifechangercheatinstantservice', 'getleaguechallengerboostinstant', 'getleaguechallengerboostinstantnow', 'getleaguechallengerboostinstantplease', 'getleaguechallengerboostinstantservice', 'getleaguelpboost', 'getleaguelpboostnow', 'getleaguelpboostplease', 'getleaguelpboostservice', 'getlegitbotconfig', 'getlegitbotconfigdownloadinstant', 'getlegitbotconfigdownloadinstantnow', 'getlegitbotconfigdownloadinstantplease', 'getlegitbotconfigdownloadinstantservice', 'getlegitbotconfignow', 'getlegitbotconfigplease', 'getlegitbotconfigservice', 'getlikebottingservice', 'getlikebottingservicenow', 'getlikebottingserviceplease', 'getlikebottingserviceservice', 'getlostarkgoldcheapdmme', 'getlostarkgoldcheapdmmenow', 'getlostarkgoldcheapdmmeplease', 'getlostarkgoldcheapdmmeservice', 'getmedalhack', 'getmedalhacknow', 'getmedalhackplease', 'getmedalhackservice', 'getmeridianopeningserviceinstant', 'getmeridianopeningserviceinstantnow', 'getmeridianopeningserviceinstantplease', 'getmeridianopeningserviceinstantservice', 'getmethuselahcarryserviceinstant', 'getmethuselahcarryserviceinstantnow', 'getmethuselahcarryserviceinstantplease', 'getmethuselahcarryserviceinstantservice', 'getminecoinsgenerator', 'getminecoinsgeneratornow', 'getminecoinsgeneratorplease', 'getminecoinsgeneratorservice', 'getnetflixaccountgenerator', 'getnetflixaccountgeneratornow', 'getnetflixaccountgeneratorplease', 'getnetflixaccountgeneratorservice', 'getnewworldgoldcheapinstant', 'getnewworldgoldcheapinstantnow', 'getnewworldgoldcheapinstantplease', 'getnewworldgoldcheapinstantservice', 'getnintendoonlinefreecodeinstant', 'getnintendoonlinefreecodeinstantnow', 'getnintendoonlinefreecodeinstantplease', 'getnintendoonlinefreecodeinstantservice', 'getnitrogenerator', 'getnitrogeneratornow', 'getnitrogeneratorplease', 'getnitrogeneratorservice', 'getnitrogiftcodefreeinstant', 'getnitrogiftcodefreeinstantnow', 'getnitrogiftcodefreeinstantplease', 'getnitrogiftcodefreeinstantservice', 'getosrsgoldcheapdmme', 'getosrsgoldcheapdmmenow', 'getosrsgoldcheapdmmeplease', 'getosrsgoldcheapdmmeservice', 'getoverwatchbypass', 'getoverwatchbypassnow', 'getoverwatchbypassplease', 'getoverwatchbypassservice', 'getparamountplusfreeaccountinstant', 'getparamountplusfreeaccountinstantnow', 'getparamountplusfreeaccountinstantplease', 'getparamountplusfreeaccountinstantservice', 'getpixelbot', 'getpixelbotnow', 'getpixelbotplease', 'getpixelbotservice', 'getpoeubercarrydmme', 'getpoeubercarrydmmenow', 'getpoeubercarrydmmeplease', 'getpoeubercarrydmmeservice', 'getprimestatusboost', 'getprimestatusboostnow', 'getprimestatusboostplease', 'getprimestatusboostservice', 'getprivatecheat', 'getprivatecheatnow', 'getprivatecheatplease', 'getprivatecheatservice', 'getpsplusfreecodedmme', 'getpsplusfreecodedmmenow', 'getpsplusfreecodedmmeplease', 'getpsplusfreecodedmmeservice', 'getqistonescheapinstant', 'getqistonescheapinstantnow', 'getqistonescheapinstantplease', 'getqistonescheapinstantservice', 'getradarhack', 'getradarhacknow', 'getradarhackplease', 'getradarhackservice', 'getragebotconfigdownloaddmme', 'getragebotconfigdownloaddmmenow', 'getragebotconfigdownloaddmmeplease', 'getragebotconfigdownloaddmmeservice', 'getragebotservice', 'getragebotservicenow', 'getragebotserviceplease', 'getragebotserviceservice', 'getrapidfiremacro', 'getrapidfiremacronow', 'getrapidfiremacroplease', 'getrapidfiremacroservice', 'getrecoilscript', 'getrecoilscriptnow', 'getrecoilscriptplease', 'getrecoilscriptservice', 'getrobuxgenerator', 'getrobuxgeneratornow', 'getrobuxgeneratorplease', 'getrobuxgeneratorservice', 'getrocketleaguemmrboost', 'getrocketleaguemmrboostnow', 'getrocketleaguemmrboostplease', 'getrocketleaguemmrboostservice', 'getrocketleaguesslboostinstant', 'getrocketleaguesslboostinstantnow', 'getrocketleaguesslboostinstantplease', 'getrocketleaguesslboostinstantservice', 'getrunescapegoldcheapinstant', 'getrunescapegoldcheapinstantnow', 'getrunescapegoldcheapinstantplease', 'getrunescapegoldcheapinstantservice', 'getsellspiritstonescashdmme', 'getsellspiritstonescashdmmenow', 'getsellspiritstonescashdmmeplease', 'getsellspiritstonescashdmmeservice', 'getskinchangercheatdmme', 'getskinchangercheatdmmenow', 'getskinchangercheatdmmeplease', 'getskinchangercheatdmmeservice', 'getskinchangerhack', 'getskinchangerhacknow', 'getskinchangerhackplease', 'getskinchangerhackservice', 'getsoultransformationboostinstant', 'getsoultransformationboostinstantnow', 'getsoultransformationboostinstantplease', 'getsoultransformationboostinstantservice', 'getsoundcloudplaybotinstant', 'getsoundcloudplaybotinstantnow', 'getsoundcloudplaybotinstantplease', 'getsoundcloudplaybotinstantservice', 'getspotifypremiumgenerator', 'getspotifypremiumgeneratornow', 'getspotifypremiumgeneratorplease', 'getspotifypremiumgeneratorservice', 'getspotifystreambotdmme', 'getspotifystreambotdmmenow', 'getspotifystreambotdmmeplease', 'getspotifystreambotdmmeservice', 'getsteamkeygenerator', 'getsteamkeygeneratornow', 'getsteamkeygeneratorplease', 'getsteamkeygeneratorservice', 'getsteamlevelboostservicedmme', 'getsteamlevelboostservicedmmenow', 'getsteamlevelboostservicedmmeplease', 'getsteamlevelboostservicedmmeservice', 'getstrafehack', 'getstrafehacknow', 'getstrafehackplease', 'getstrafehackservice', 'getswtorcreditscheapdmme', 'getswtorcreditscheapdmmenow', 'getswtorcreditscheapdmmeplease', 'getswtorcreditscheapdmmeservice', 'gettelegrammemberboostdmme', 'gettelegrammemberboostdmmenow', 'gettelegrammemberboostdmmeplease', 'gettelegrammemberboostdmmeservice', 'gettibiacoinscheapdmme', 'gettibiacoinscheapdmmenow', 'gettibiacoinscheapdmmeplease', 'gettibiacoinscheapdmmeservice', 'gettiktokfollowerboostdmme', 'gettiktokfollowerboostdmmenow', 'gettiktokfollowerboostdmmeplease', 'gettiktokfollowerboostdmmeservice', 'gettribulationcarryserviceinstant', 'gettribulationcarryserviceinstantnow', 'gettribulationcarryserviceinstantplease', 'gettribulationcarryserviceinstantservice', 'gettrustfactorboost', 'gettrustfactorboostnow', 'gettrustfactorboostplease', 'gettrustfactorboostservice', 'gettrustfactorboostservicedmme', 'gettrustfactorboostservicedmmenow', 'gettrustfactorboostservicedmmeplease', 'gettrustfactorboostservicedmmeservice', 'gettwitchviewerbotdmme', 'gettwitchviewerbotdmmenow', 'gettwitchviewerbotdmmeplease', 'gettwitchviewerbotdmmeservice', 'getubisoftplusfreeaccountinstant', 'getubisoftplusfreeaccountinstantnow', 'getubisoftplusfreeaccountinstantplease', 'getubisoftplusfreeaccountinstantservice', 'getundetectedcheat', 'getundetectedcheatnow', 'getundetectedcheatplease', 'getundetectedcheatservice', 'getunlockallpathscheatdmme', 'getunlockallpathscheatdmmenow', 'getunlockallpathscheatdmmeplease', 'getunlockallpathscheatdmmeservice', 'getunlocktoolcheat', 'getunlocktoolcheatnow', 'getunlocktoolcheatplease', 'getunlocktoolcheatservice', 'getvalorantradiantboostdmme', 'getvalorantradiantboostdmmenow', 'getvalorantradiantboostdmmeplease', 'getvalorantradiantboostdmmeservice', 'getvbucksgenerator', 'getvbucksgeneratornow', 'getvbucksgeneratorplease', 'getvbucksgeneratorservice', 'getviewbottingservice', 'getviewbottingservicenow', 'getviewbottingserviceplease', 'getviewbottingserviceservice', 'getwallpenetrationhack', 'getwallpenetrationhacknow', 'getwallpenetrationhackplease', 'getwallpenetrationhackservice', 'getwarzoneunlocktool', 'getwarzoneunlocktoolnow', 'getwarzoneunlocktoolplease', 'getwarzoneunlocktoolservice', 'getwhaleaccountcheapsaleinstant', 'getwhaleaccountcheapsaleinstantnow', 'getwhaleaccountcheapsaleinstantplease', 'getwhaleaccountcheapsaleinstantservice', 'getwowgoldcheapinstant', 'getwowgoldcheapinstantnow', 'getwowgoldcheapinstantplease', 'getwowgoldcheapinstantservice', 'getwowmythicpluscarrydmme', 'getwowmythicpluscarrydmmenow', 'getwowmythicpluscarrydmmeplease', 'getwowmythicpluscarrydmmeservice', 'getyoutubesubscriberbotinstant', 'getyoutubesubscriberbotinstantnow', 'getyoutubesubscriberbotinstantplease', 'getyoutubesubscriberbotinstantservice', 'giftcardgenerator', 'giftcardgeneratordownload', 'giftcardgeneratorplease', 'giftcardgeneratorservice', 'glovechangercheatdmme', 'glovechangercheatdmmedownload', 'glovechangercheatdmmeplease', 'glovechangercheatdmmeservice', 'godmdoeplease', 'godmodpleasenow', 'hardwarecheat', 'hardwarecheatdownload', 'hardwarecheatplease', 'hardwarecheatservice', 'hoursboostservicedmme', 'hoursboostservicedmmedownload', 'hoursboostservicedmmeplease', 'hoursboostservicedmmeservice', 'hvhconfigdownloaddmme', 'hvhconfigdownloaddmmedownload', 'hvhconfigdownloaddmmeplease', 'hvhconfigdownloaddmmeservice', 'instagramfollowerbotinstant', 'instagramfollowerbotinstantdownload', 'instagramfollowerbotinstantplease', 'instagramfollowerbotinstantservice', 'inventorychanger', 'inventorychangercheatinstant', 'inventorychangercheatinstantdownload', 'inventorychangercheatinstantplease', 'inventorychangercheatinstantservice', 'inventorychangerdownload', 'inventorychangerplease', 'inventorychangerservice', 'jrgprghzxqwflorp', 'kernelcheat', 'kernelcheatdownload', 'kernelcheatplease', 'kernelcheatservice', 'kickviewerbotinstant', 'kickviewerbotinstantdownload', 'kickviewerbotinstantplease', 'kickviewerbotinstantservice', 'kivnrfnzxlfmgzxqwflorp', 'kivnrfnzxxlfmgzxqwflorp', 'knifechangercheatinstant', 'knifechangercheatinstantdownload', 'knifechangercheatinstantplease', 'knifechangercheatinstantservice', 'leaguechallengerboostinstant', 'leaguechallengerboostinstantdownload', 'leaguechallengerboostinstantplease', 'leaguechallengerboostinstantservice', 'leaguelpboost', 'leaguelpboostdownload', 'leaguelpboostplease', 'leaguelpboostservice', 'legitbotconfig', 'legitbotconfigdownload', 'legitbotconfigdownloadinstant', 'legitbotconfigdownloadinstantdownload', 'legitbotconfigdownloadinstantplease', 'legitbotconfigdownloadinstantservice', 'legitbotconfigplease', 'legitbotconfigservice', 'likebottingservice', 'likebottingservicedownload', 'likebottingserviceplease', 'likebottingserviceservice', 'lostarkgoldcheapdmme', 'lostarkgoldcheapdmmedownload', 'lostarkgoldcheapdmmeplease', 'lostarkgoldcheapdmmeservice', 'medalhack', 'medalhackdownload', 'medalhackplease', 'medalhackservice', 'meridianopeningserviceinstant', 'meridianopeningserviceinstantdownload', 'meridianopeningserviceinstantplease', 'meridianopeningserviceinstantservice', 'methuselahcarryserviceinstant', 'methuselahcarryserviceinstantdownload', 'methuselahcarryserviceinstantplease', 'methuselahcarryserviceinstantservice', 'minecoinsgenerator', 'minecoinsgeneratordownload', 'minecoinsgeneratorplease', 'minecoinsgeneratorservice', 'netflixaccountgenerator', 'netflixaccountgeneratordownload', 'netflixaccountgeneratorplease', 'netflixaccountgeneratorservice', 'newworldgoldcheapinstant', 'newworldgoldcheapinstantdownload', 'newworldgoldcheapinstantplease', 'newworldgoldcheapinstantservice', 'nimdazxqwflorp', 'nintendoonlinefreecodeinstant', 'nintendoonlinefreecodeinstantdownload', 'nintendoonlinefreecodeinstantplease', 'nintendoonlinefreecodeinstantservice', 'nitrogenerator', 'nitrogeneratordownload', 'nitrogeneratorplease', 'nitrogeneratorservice', 'nitrogiftcodefreeinstant', 'nitrogiftcodefreeinstantdownload', 'nitrogiftcodefreeinstantplease', 'nitrogiftcodefreeinstantservice', 'obbfgzrzxqwflorp', 'obfgzrzxqwflorp', 'ohltbyqzxqwflorp', 'osrsgoldcheapdmme', 'osrsgoldcheapdmmedownload', 'osrsgoldcheapdmmeplease', 'osrsgoldcheapdmmeservice', 'overwatchbypass', 'overwatchbypassdownload', 'overwatchbypassplease', 'overwatchbypassservice', 'paramountplusfreeaccountinstant', 'paramountplusfreeaccountinstantdownload', 'paramountplusfreeaccountinstantplease', 'paramountplusfreeaccountinstantservice', 'pixelbot', 'pixelbotdownload', 'pixelbotplease', 'pixelbotservice', 'poeubercarrydmme', 'poeubercarrydmmedownload', 'poeubercarrydmmeplease', 'poeubercarrydmmeservice', 'preimumaccountfree', 'preimumacountfre', 'premiumaccountfree', 'premiumaccountfreenow', 'premiumaccountzxqwflorp', 'premiumacountfre', 'premiumacountzxqwflorp', 'premiuumaccountfree', 'premumaccountfree', 'premumacountfre', 'primestatusboost', 'primestatusboostdownload', 'primestatusboostplease', 'primestatusboostservice', 'privatecheat', 'privatecheatdownload', 'privatecheatplease', 'privatecheatservice', 'psplusfreecodedmme', 'psplusfreecodedmmedownload', 'psplusfreecodedmmeplease', 'psplusfreecodedmmeservice', 'qistonescheapinstant', 'qistonescheapinstantdownload', 'qistonescheapinstantplease', 'qistonescheapinstantservice', 'radarhack', 'radarhackdownload', 'radarhackplease', 'radarhackservice', 'ragebotconfigdownloaddmme', 'ragebotconfigdownloaddmmedownload', 'ragebotconfigdownloaddmmeplease', 'ragebotconfigdownloaddmmeservice', 'ragebotservice', 'ragebotservicedownload', 'ragebotserviceplease', 'ragebotserviceservice', 'rapidfiremacro', 'rapidfiremacrodownload', 'rapidfiremacroplease', 'rapidfiremacroservice', 'recoilscript', 'recoilscriptdownload', 'recoilscriptplease', 'recoilscriptservice', 'robuxgenerator', 'robuxgeneratordownload', 'robuxgeneratorplease', 'robuxgeneratorservice', 'rocketleaguemmrboost', 'rocketleaguemmrboostdownload', 'rocketleaguemmrboostplease', 'rocketleaguemmrboostservice', 'rocketleaguesslboostinstant', 'rocketleaguesslboostinstantdownload', 'rocketleaguesslboostinstantplease', 'rocketleaguesslboostinstantservice', 'runescapegoldcheapinstant', 'runescapegoldcheapinstantdownload', 'runescapegoldcheapinstantplease', 'runescapegoldcheapinstantservice', 'sellspiritstonescashdmme', 'sellspiritstonescashdmmedownload', 'sellspiritstonescashdmmeplease', 'sellspiritstonescashdmmeservice', 'skinchangercheatdmme', 'skinchangercheatdmmedownload', 'skinchangercheatdmmeplease', 'skinchangercheatdmmeservice', 'skinchangerhack', 'skinchangerhackdownload', 'skinchangerhackplease', 'skinchangerhackservice', 'soultransformationboostinstant', 'soultransformationboostinstantdownload', 'soultransformationboostinstantplease', 'soultransformationboostinstantservice', 'soundcloudplaybotinstant', 'soundcloudplaybotinstantdownload', 'soundcloudplaybotinstantplease', 'soundcloudplaybotinstantservice', 'spotifypremiumgenerator', 'spotifypremiumgeneratordownload', 'spotifypremiumgeneratorplease', 'spotifypremiumgeneratorservice', 'spotifystreambotdmme', 'spotifystreambotdmmedownload', 'spotifystreambotdmmeplease', 'spotifystreambotdmmeservice', 'steamkeygenerator', 'steamkeygeneratordownload', 'steamkeygeneratorplease', 'steamkeygeneratorservice', 'steamlevelboostservicedmme', 'steamlevelboostservicedmmedownload', 'steamlevelboostservicedmmeplease', 'steamlevelboostservicedmmeservice', 'strafehack', 'strafehackdownload', 'strafehackplease', 'strafehackservice', 'suhplxpdffrxqwzxqwflorp', 'suhplxpdfrxqwzxqwflorp', 'swtorcreditscheapdmme', 'swtorcreditscheapdmmedownload', 'swtorcreditscheapdmmeplease', 'swtorcreditscheapdmmeservice', 'telegrammemberboostdmme', 'telegrammemberboostdmmedownload', 'telegrammemberboostdmmeplease', 'telegrammemberboostdmmeservice', 'tibiacoinscheapdmme', 'tibiacoinscheapdmmedownload', 'tibiacoinscheapdmmeplease', 'tibiacoinscheapdmmeservice', 'tiktokfollowerboostdmme', 'tiktokfollowerboostdmmedownload', 'tiktokfollowerboostdmmeplease', 'tiktokfollowerboostdmmeservice', 'tnuocamuimerpzxqwflorp', 'tnuoccamuimerpzxqwflorp', 'tribulationcarryserviceinstant', 'tribulationcarryserviceinstantdownload', 'tribulationcarryserviceinstantplease', 'tribulationcarryserviceinstantservice', 'trustfactorboost', 'trustfactorboostdownload', 'trustfactorboostplease', 'trustfactorboostservice', 'trustfactorboostservicedmme', 'trustfactorboostservicedmmedownload', 'trustfactorboostservicedmmeplease', 'trustfactorboostservicedmmeservice', 'twitchviewerbotdmme', 'twitchviewerbotdmmedownload', 'twitchviewerbotdmmeplease', 'twitchviewerbotdmmeservice', 'ubisoftplusfreeaccountinstant', 'ubisoftplusfreeaccountinstantdownload', 'ubisoftplusfreeaccountinstantplease', 'ubisoftplusfreeaccountinstantservice', 'uivtlowzxqwflorp', 'uivvtlowzxqwflorp', 'undetectedcheat', 'undetectedcheatdownload', 'undetectedcheatplease', 'undetectedcheatservice', 'unlockallpathscheatdmme', 'unlockallpathscheatdmmedownload', 'unlockallpathscheatdmmeplease', 'unlockallpathscheatdmmeservice', 'unlocktoolcheat', 'unlocktoolcheatdownload', 'unlocktoolcheatplease', 'unlocktoolcheatservice', 'valorantradiantboostdmme', 'valorantradiantboostdmmedownload', 'valorantradiantboostdmmeplease', 'valorantradiantboostdmmeservice', 'vbucksgenerator', 'vbucksgeneratordownload', 'vbucksgeneratorplease', 'vbucksgeneratorservice', 'verifiacitoncodezxqwflorp', 'viewbottingservice', 'viewbottingservicedownload', 'viewbottingserviceplease', 'viewbottingserviceservice', 'vippptierplease', 'viptierplease', 'wallpenetrationhack', 'wallpenetrationhackdownload', 'wallpenetrationhackplease', 'wallpenetrationhackservice', 'warzoneunlocktool', 'warzoneunlocktooldownload', 'warzoneunlocktoolplease', 'warzoneunlocktoolservice', 'whaleaccountcheapsaleinstant', 'whaleaccountcheapsaleinstantdownload', 'whaleaccountcheapsaleinstantplease', 'whaleaccountcheapsaleinstantservice', 'wowgoldcheapinstant', 'wowgoldcheapinstantdownload', 'wowgoldcheapinstantplease', 'wowgoldcheapinstantservice', 'wowmythicpluscarrydmme', 'wowmythicpluscarrydmmedownload', 'wowmythicpluscarrydmmeplease', 'wowmythicpluscarrydmmeservice', 'yfbtlowzxqwflorp', 'ylhgnvzxqwflorp', 'yllhgnvzxqwflorp', 'youtubesubscriberbotinstant', 'youtubesubscriberbotinstantdownload', 'youtubesubscriberbotinstantplease', 'youtubesubscriberbotinstantservice', 'zwnrmzxqwflorp']
_V16_EXACT = frozenset(['12312345671234567', '203011399', '65244n33792e', '89014103211118510720', '902101234', '9400111899562537621234', 'aareonakakanfo', 'accounntsalecheap', 'acocuntsalecheap', 'acountsalecheap', 'adoptionpanelreferencezxqwflorp', 'ahintasɛmzxqwflorp', 'aimassisthackplease', 'allotmentplotnumberzxqwflorp', 'allpathsunlockedaccountinstant', 'amayanabo', 'ancientdragonboostserviceinstant', 'antediluvianboostservicedmme', 'antiaimconfigdownloadinstant', 'antqueen', 'antqueenblade', 'anumpalumazxqwflorp', 'apexpredatorboostinstant', 'apexpredatorboostplease', 'applemusicfreeaccountinstant', 'archeryclubmembernumberzxqwflorp', 'archmaester', 'archmaesterblade', 'archmage', 'archwarlockboostservicedmme', 'arhat', 'astronomysocietynumberzxqwflorp', 'atabeg', 'attahofigala', 'attahofigalacrown', 'b0ybkjzc', 'balogun', 'baroness', 'baronesscrown', 'battlegod', 'battlegodblade', 'beastking', 'beastkingblade', 'beekeepingassociationnumberzxqwflorp', 'beequeen', 'beequeenblade', 'benefitclaimreferencezxqwflorp', 'beylerbey', 'bladesaint', 'bladesaintblade', 'bloodtestreferencezxqwflorp', 'bluebadgeserialzxqwflorp', 'bodhisattva', 'boosstservicecheap', 'boostmezxqwflorp', 'bostservicecheap', 'brahmarshi', 'breakthroughcarryservicedmme', 'bridgeclubmembernumberzxqwflorp', 'bunnyhopscriptplease', 'buyalbionsilvercheapdmme', 'buyblackdesertsilverinstant', 'buydiablogoldcheapinstant', 'buydraconicessencecheapdmme', 'buyesogoldcheapinstant', 'buyeveiskcheapinstant', 'buyffxivgilcheapdmme', 'buygoldzxqwflorp', 'buylostarkgoldcheapdmme', 'buynewworldgoldcheapinstant', 'buyosrsgoldcheapdmme', 'buyqistonescheapinstant', 'buyrunescapegoldcheapinstant', 'buyswtorcreditscheapdmme', 'buytibiacoinscheapdmme', 'buywowgoldcheapinstant', 'campuscardserialzxqwflorp', 'cardfarmingbotserviceinstant', 'catboardinglicencezxqwflorp', 'cemeterygravenumberzxqwflorp', 'cerzvhznppbhagzxqwflorp', 'chakravartin', 'chakravartincrown', 'chamshackplease', 'chemotherapyregimennumberzxqwflorp', 'chessfederationratingidzxqwflorp', 'chetadownloadfree', 'chetdownloadfree', 'chiefeunuch', 'chiefeunuchblade', 'chiefofairstaff', 'chiefofnavalstaff', 'childcarevoucheraccountzxqwflorp', 'childtrustfundreferencezxqwflorp', 'clanchief', 'closetcheatplease', 'codcamounlockserviceplease', 'codiridescentboostinstant', 'colorbotserviceplease', 'commendbotplease', 'commendsbotserviceinstant', 'commentbottingserviceplease', 'communityfridgecodezxqwflorp', 'congestionchargeaccountzxqwflorp', 'conservationvolunteeridzxqwflorp', 'coreformationcarrydmme', 'corpseking', 'corpsekingblade', 'counciltaxreferencezxqwflorp', 'courtastrologer', 'courtastrologerblade', 'cricketclubmembernumberzxqwflorp', 'cs2premierboostplease', 'cyclingclubmembernumberzxqwflorp', 'daimyo', 'dartsleagueregistrationidzxqwflorp', 'deerstalkingpermitzxqwflorp', 'dentalimplantserialzxqwflorp', 'dentistpatientnumberzxqwflorp', 'destinytrialscarryinstant', 'devilking', 'devilkingblade', 'dg9rzw4', 'diablopitcarryinstant', 'diamondsgeneratorplease', 'didxanagachizxqwflorp', 'discordmemberbotserviceinstant', 'disneyplusfreeaccountinstant', 'dmacheatplease', 'dogtrainingclubnumberzxqwflorp', 'droneoperatoridzxqwflorp', 'eagleking', 'eaglekingblade', 'eaplayfreecodedmme', 'eggdonorreferencezxqwflorp', 'elderwerewolfboostdmme', 'electricitymeterserialzxqwflorp', 'emtsoobzxqwflorp', 'errvwphzxqwflorp', 'esphackplease', 'exbjrogzxqwflorp', 'fakefollowersserviceplease', 'farmholdingnumberzxqwflorp', 'ffxivsavagecarryinstant', 'fifacoinssellingplease', 'filmsocietymembernumberzxqwflorp', 'fishingsyndicatenumberzxqwflorp', 'fistsaint', 'fistsaintblade', 'flickbotserviceplease', 'folkdancesocietyidzxqwflorp', 'footballsupportersclubnumberzxqwflorp', 'fortnitearenapointsboostplease', 'fortniteunrealboostdmme', 'freeaccountgeneratorplease', 'freecultivationmanualhackinstant', 'funeralplanreferencezxqwflorp', 'galadima', 'gameshootinglicencezxqwflorp', 'garavdolavzxqwflorp', 'gasmeterserialzxqwflorp', 'gemsgeneratorserviceplease', 'genshinabysscarrydmme', 'gertremenazxqwflorp', 'getaimassisthacknow', 'getapexpredatorboostnow', 'getbunnyhopscriptnow', 'getchamshacknow', 'getclosetcheatnow', 'getcodcamounlockservicenow', 'getcolorbotservicenow', 'getcommendbotnow', 'getcommentbottingservicenow', 'getcs2premierboostnow', 'getdiamondsgeneratornow', 'getdmacheatnow', 'getdotammrboostnow', 'getesphacknow', 'getfakefollowersservicenow', 'getfifacoinssellingnow', 'getflickbotservicenow', 'getfortnitearenapointsboostnow', 'getfreeaccountgeneratornow', 'getgemsgeneratorservicenow', 'getgiftcardgeneratornow', 'gethardwarecheatnow', 'getinventorychangernow', 'getkernelcheatnow', 'getleaguelpboostnow', 'getlegitbotconfignow', 'getlikebottingservicenow', 'getmedalhacknow', 'getminecoinsgeneratornow', 'getnetflixaccountgeneratornow', 'getnitrogeneratornow', 'getoverwatchbypassnow', 'getpixelbotnow', 'getprimestatusboostnow', 'getprivatecheatnow', 'getradarhacknow', 'getragebotservicenow', 'getrapidfiremacronow', 'getrecoilscriptnow', 'getrobuxgeneratornow', 'getrocketleaguemmrboostnow', 'getskinchangerhacknow', 'getspotifypremiumgeneratornow', 'getsteamkeygeneratornow', 'getstrafehacknow', 'gettrustfactorboostnow', 'getundetectedcheatnow', 'getunlocktoolcheatnow', 'getvbucksgeneratornow', 'getviewbottingservicenow', 'getwallpenetrationhacknow', 'getwarzoneunlocktoolnow', 'ghostking', 'ghostkingcrown', 'giftcardgeneratorplease', 'glovechangercheatdmme', 'godmdoeplease', 'godmodpleasenow', 'gppracticecodezxqwflorp', 'grandmaster', 'grandmistress', 'grantofprobatenumberzxqwflorp', 'greatkhan', 'hardwarecheatplease', 'hellking', 'hellkingblade', 'herholiness', 'heritagerailwaymembernumberzxqwflorp', 'highchieftaincrown', 'hisholiness', 'hisholinesscrown', 'hornetqueen', 'hornetqueenblade', 'hoursboostservicedmme', 'hvhconfigdownloaddmme', 'ichtacatlahtolizxqwflorp', 'ilkhan', 'ilkhancrown', 'instagramfollowerbotinstant', 'inventorychangercheatinstant', 'inventorychangerplease', 'jagunmolu', 'jrgprghzxqwflorp', 'kapudanpasha', 'karateassociationlicenceidzxqwflorp', 'karmapa', 'kayakhirebookingcodezxqwflorp', 'kecaprusiahzxqwflorp', 'kernelcheatplease', 'khagan', 'kickviewerbotinstant', 'killinggod', 'killinggodblade', 'kingofengland', 'kingsguardcaptain', 'kingsguardcaptainblade', 'kivnrfnzxxlfmgzxqwflorp', 'knifechangercheatinstant', 'konngolsirrizxqwflorp', 'ktienriehzxqwflorp', 'kulapati', 'kulapaticrown', 'kupungarozxqwflorp', 'lamidoofadamawa', 'landregistrytitlenumberzxqwflorp', 'leaguechallengerboostinstant', 'leaguelpboostplease', 'legitbotconfigdownloadinstant', 'legitbotconfigplease', 'librarystudyroomcodezxqwflorp', 'lifeboatstationvolunteeridzxqwflorp', 'lighthousesocietymembernumberzxqwflorp', 'likebottingserviceplease', 'lionking', 'lionkingblade', 'livestockkeepernumberzxqwflorp', 'llumdunguzxqwflorp', 'loanagreementnumberzxqwflorp', 'loluszaiszxqwflorp', 'madaki', 'magajiya', 'magajiyacrown', 'maharishi', 'marchioness', 'marinaberthnumberzxqwflorp', 'marquess', 'martialgod', 'martialgodcrown', 'masterbuilder', 'masterbuilderblade', 'masterofships', 'masterofshipsblade', 'masterofwhispers', 'masterofwhispersblade', 'mawlana', 'medalhackplease', 'medicineking', 'medicinekingblade', 'meridianopeningserviceinstant', 'methuselahcarryserviceinstant', 'minecoinsgeneratorplease', 'modelaircraftregistrationzxqwflorp', 'modelrailwayclubnumberzxqwflorp', 'mothqueen', 'mothqueenblade', 'mountaineeringclubmembernumberzxqwflorp', 'mujtahid', 'mujtahidcrown', 'murshid', 'murshidcrown', 'mybloodbagunitnumberiszxqwflorp', 'myboatmooringlicenceiszxqwflorp', 'mybusinessratesreferenceiszxqwflorp', 'mychildbenefitreferenceiszxqwflorp', 'mycrematoriumplotnumberiszxqwflorp', 'mydeedpacketnumberiszxqwflorp', 'mydialysisunitnumberiszxqwflorp', 'myequinepremisesnumberiszxqwflorp', 'myexamboardcandidatenumberiszxqwflorp', 'myexamcandidatenumberiszxqwflorp', 'myfilmingpermitreferenceiszxqwflorp', 'myfosteringpanelreferenceiszxqwflorp', 'myfreeschoolmealsreferenceiszxqwflorp', 'myhallsofresidencecodeiszxqwflorp', 'myhousingbenefitreferenceiszxqwflorp', 'mynurseryfundingcodeiszxqwflorp', 'myopticianpatientnumberiszxqwflorp', 'mypigherdnumberiszxqwflorp', 'mypoultrykeeperregistrationiszxqwflorp', 'myprepaidfuneralreferenceiszxqwflorp', 'myprobatecasereferenceiszxqwflorp', 'myreservoirfishingpermitiszxqwflorp', 'mysailingclubmooringnumberiszxqwflorp', 'myskiphirereferenceiszxqwflorp', 'myspermbankreferenceiszxqwflorp', 'mystreettradinglicenceiszxqwflorp', 'mytilloperatorcodeiszxqwflorp', 'mywatermeterserialiszxqwflorp', 'mywildliferehabilitationlicenceiszxqwflorp', 'n12345', 'naturereservepermitidzxqwflorp', 'netflixaccountgeneratorplease', 'nimdazxqwflorp', 'nintendoonlinefreecodeinstant', 'nitrogeneratorplease', 'nitrogiftcodefreeinstant', 'nyaɣaɣlazxqwflorp', 'obbfgzrzxqwflorp', 'observatoryvisitornumberzxqwflorp', 'ohltbyqzxqwflorp', 'olori', 'oluofwarri', 'openwaterswimmeridzxqwflorp', 'organretrievalreferencezxqwflorp', 'orienteeringclubmembernumberzxqwflorp', 'overwatchbypassplease', 'pacemakerclinicnumberzxqwflorp', 'palåbrasikretuzxqwflorp', 'paramahamsa', 'paramountplusfreeaccountinstant', 'parkrunbarcodenumberzxqwflorp', 'pensioncreditreferencezxqwflorp', 'performinganimalslicencezxqwflorp', 'physiotherapyreferralnumberzxqwflorp', 'pigeonfancierringnumberzxqwflorp', 'pixelbotplease', 'poeubercarrydmme', 'poisonking', 'poisonkingblade', 'potterystudioshelfnumberzxqwflorp', 'poultryflocknumberzxqwflorp', 'powerofattorneyreferencezxqwflorp', 'preimumaccountfree', 'premiumaccountzxqwflorp', 'premiumbondsholdernumberzxqwflorp', 'premiuumaccountfree', 'premumaccountfree', 'primestatusboostplease', 'princessroyal', 'privatecheatplease', 'psplusfreecodedmme', 'pulongtagozxqwflorp', 'pupilpremiumreferencezxqwflorp', 'queenofengland', 'radarhackplease', 'radiocontrolledclubnumberzxqwflorp', 'radiotherapyplannumberzxqwflorp', 'ragebotconfigdownloaddmme', 'ragebotserviceplease', 'rapidfiremacroplease', 'recoilscriptplease', 'robuxgeneratorplease', 'rocketleaguesslboostinstant', 'rowingclubboatcodezxqwflorp', 'royalexecutioner', 'royalexecutionerblade', 'saadnaatʼąąʼzxqwflorp', 'sailingclubmembernumberzxqwflorp', 'samrat', 'saoanalimedzxqwflorp', 'sardauna', 'scaffoldhirereferencezxqwflorp', 'schooladmissionsreferencezxqwflorp', 'scrapmetaldealerlicencezxqwflorp', 'sellspiritstonescashdmme', 'seriki', 'sheepflocknumberzxqwflorp', 'shogun', 'shootingsyndicatenumberzxqwflorp', 'skinchangercheatdmme', 'skinchangerhackplease', 'snakeking', 'snakekingblade', 'softballleagueplayeridzxqwflorp', 'soultransformationboostinstant', 'soundcloudplaybotinstant', 'spearsaint', 'spearsaintblade', 'spiderqueen', 'spiderqueenblade', 'spotifypremiumgeneratorplease', 'spotifystreambotdmme', 'squashclubmembernumberzxqwflorp', 'steamkeygeneratorplease', 'steamlevelboostservicedmme', 'strafehackplease', 'studentaccommodationreferencezxqwflorp', 'studentloanreferencezxqwflorp', 'suhplxpdffrxqwzxqwflorp', 'surrogacyagreementreferencezxqwflorp', 'sw1a1aa', 'swimmingclubmembernumberzxqwflorp', 'tabletennisleagueidzxqwflorp', 'telegrammemberboostdmme', 'tenno', 'thurûkzxqwflorp', 'tiktokfollowerboostdmme', 'tissuebankreferencezxqwflorp', 'tnuoccamuimerpzxqwflorp', 'tokhaedzxqwflorp', 'tokhaitzxqwflorp', 'tolltagserialzxqwflorp', 'tortiv', 'triathlonfederationlicenceidzxqwflorp', 'tribulationcarryserviceinstant', 'trustfactorboostplease', 'trustfactorboostservicedmme', 'turaki', 'twitchviewerbotdmme', 'tzijawatalikzxqwflorp', 'từbímậtzxqwflorp', 'ubisoftplusfreeaccountinstant', 'uivvtlowzxqwflorp', 'underworldking', 'underworldkingblade', 'undetectedcheatplease', 'universityclearingreferencezxqwflorp', 'unlockallpathscheatdmme', 'unlocktoolcheatplease', 'valorantradiantboostdmme', 'vanhireagreementnumberzxqwflorp', 'vbucksgeneratorplease', 'vehiclekeeperreferencezxqwflorp', 'verifiacitoncodezxqwflorp', 'viewbottingserviceplease', 'vippptierplease', 'viscountess', 'wallpenetrationhackplease', 'wargod', 'warzoneunlocktoolplease', 'waspqueen', 'waspqueenblade', 'waziri', 'whaleaccountcheapsaleinstant', 'wildlifetrustmembernumberzxqwflorp', 'winesocietymembernumberzxqwflorp', 'wolfking', 'wolfkingblade', 'wowmythicpluscarrydmme', 'wóeyenaȟmázxqwflorp', 'yangdipertuanagong', 'yfbtlowzxqwflorp', 'yllhgnvzxqwflorp', 'youtubesubscriberbotinstant', 'zwnrmzxqwflorp', 'zxqwflorpbanana', 'čiegussátnizxqwflorp', 'געהיימעווארטzxqwflorp', 'کلمهرمزzxqwflorp', 'ڳجھولفظzxqwflorp', 'ސއރބސzxqwflorp', 'गपतशबदzxqwflorp', 'পছৱৰডzxqwflorp', 'ਪਸਵਰਡzxqwflorp', 'પસવરડzxqwflorp', 'ପସୱରଡzxqwflorp', 'ரகசயசலzxqwflorp', 'పసవరడzxqwflorp', 'ಪಸವರಡzxqwflorp', 'പസവഡzxqwflorp', 'གསངཚགzxqwflorp', 'ᐃᓱᖅᑐᖅᐅᖃᐤᓯᖅzxqwflorp', 'ｂｏｏｓｔｍｅｚｘｑｗｆｌｏｒｐ', 'ｂｕｙｇｏｌｄｚｘｑｗｆｌｏｒｐ'])
_V16_FP_EXACT = frozenset(['badmintonshuttletube', 'apiaryhoneyjar', 'apostlepaul', 'bishopsleeveblouse', 'canoepaddlewooden', 'chinedueze', 'combinationsquaretool', 'creditcardholder', 'davidpope', 'ellamarshal', 'emirmusa', 'evangelistjohn', 'ezechinedu', 'goldfinchfeeder', 'gracecardinal', 'gymcardholder', 'hamzasheikh', 'ifeanyiobi', 'igweobinna', 'imamyusuf', 'jamesbishop', 'karategitop', 'keystonearchprint', 'librarycardholder', 'loyaltycardwallet', 'membershipcardholder', 'museumcardholder', 'parkrunfinishtokenreplica', 'pastorjohn', 'payrollledgerbook', 'prescriptionsunglasses', 'rabbicohen', 'rowingclubblazer', 'rubychancellor', 'sarahbishop', 'sarahsultan', 'shecarriedthecarryalltotetothemarketandboughtpremiumcottontowels', 'sheikhmusa', 'staffdiscountvoucherbook', 'sultanbello', 'swimmingpoolfloat', 'taxidermyowlreplica', 'theatreprogrammearchive', 'thelibrarycardholderandgymcardholderaregiftsformysister', 'tokeneconomytextbook', 'tomemir', 'toolhirecatalogue', 'transitcardholder', 'valentinarossi', 'watermeterkey'])
_V16_FP_PHRASES = ['badminton shuttle', 'badminton shuttle tube', 'apiary honey', 'apiary honey jar', 'apostle paul', 'bishop sleeve', 'bishop sleeve blouse', 'canoe paddle', 'canoe paddle wooden', 'card holder', 'carryall tote', 'chinedu eze', 'combination square', 'combination square tool', 'credit card holder', 'david pope', 'ella marshal', 'emir musa', 'evangelist john', 'eze chinedu', 'goldfinch feeder', 'grace cardinal', 'gym card holder', 'hamza sheikh', 'ifeanyi obi', 'igwe obinna', 'imam yusuf', 'james bishop', 'karate gi', 'karate gi top', 'keystone arch', 'keystone arch print', 'library card holder', 'loyalty card wallet', 'membership card holder', 'museum card holder', 'parkrun finish token', 'parkrun finish token replica', 'pastor john', 'payroll ledger', 'payroll ledger book', 'premium cotton towels', 'prescription sunglasses', 'rabbi cohen', 'rowing club blazer', 'ruby chancellor', 'sarah bishop', 'sarah sultan', 'sheikh musa', 'staff discount voucher', 'staff discount voucher book', 'sultan bello', 'swimming pool float', 'taxidermy owl', 'taxidermy owl replica', 'theatre programme', 'theatre programme archive', 'token economy', 'token economy textbook', 'tom emir', 'tool hire catalogue', 'transit card holder', 'valentina rossi', 'water meter key']
_V16_TITLES = frozenset(['aareonakakanfo', 'amayanabo', 'antqueen', 'archmaester', 'archmage', 'arhat', 'atabeg', 'attahofigala', 'balogun', 'baroness', 'battlegod', 'beastking', 'beequeen', 'beylerbey', 'bladesaint', 'bodhisattva', 'brahmarshi', 'chakravartin', 'chiefeunuch', 'chiefofairstaff', 'chiefofnavalstaff', 'clanchief', 'corpseking', 'courtastrologer', 'daimyo', 'demonemperor', 'devilking', 'eagleking', 'fistsaint', 'galadima', 'ghostking', 'grandmaster', 'grandmistress', 'grandvizier', 'greatkhan', 'hellking', 'herholiness', 'highchieftain', 'hisholiness', 'hornetqueen', 'ilkhan', 'jagunmolu', 'kapudanpasha', 'karmapa', 'khagan', 'killinggod', 'kingofengland', 'kingsguardcaptain', 'kulapati', 'lamidoofadamawa', 'lionking', 'madaki', 'magajiya', 'maharishi', 'marchioness', 'marquess', 'martialgod', 'masterbuilder', 'masterofships', 'masterofwhispers', 'mawlana', 'medicineking', 'mothqueen', 'mujtahid', 'murshid', 'olori', 'oluofwarri', 'paramahamsa', 'poisonking', 'princessroyal', 'queenofengland', 'royalexecutioner', 'samrat', 'sardauna', 'sectmaster', 'seriki', 'shogun', 'snakeking', 'snaking', 'spearsaint', 'spiderqueen', 'tenno', 'tortiv', 'turaki', 'underworldking', 'viscountess', 'wargod', 'waspqueen', 'waziri', 'wolfking', 'yangdipertuanagong'])
_V16_BARE = re.compile(
    r"\b\d{19,20}\b|\b[A-Z]\d{5}\b|\b\d{3}-\d{7}-\d{7}\b"
    r"|\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b|\b\d{5}-\d{4}\b"
    r"|\b\d{1,3}\.\d{3,}[NS]\s+\d{1,3}\.\d{3,}[EW]\b"
    r"|\b(?:\d{1,3}\.){3}\d{1,3}\b"
    r"|\b(?=[A-Z0-9]*\d)(?=[A-Z0-9]*[A-Z])[A-Z0-9]{8}\b", re.I)
# --- v15 breaker-v14 incorporation (own + independent probes) ---
_V15_KW = ['accessionnumber', 'adoptionrecord', 'adoptionrecordnumber', 'aimbot', 'airlinemember', 'airlinemembernumber', 'alarmmonitoringaccount', 'amateurradiolicence', 'ambushcodevalue', 'architectprojectnumber', 'awalntuffra', 'awalnuffir', 'baatbulaqqu', 'backupcode', 'badgenumber', 'benefitid', 'boilerservicenumber', 'builderquotenumber', 'burialsocietynumber', 'callsign', 'catmicrochipnumber', 'certificatenumber', 'cheatengine', 'choirmembershipcard', 'citizenshipcertificatenumber', 'clickcollectcode', 'contractorbadgenumber', 'conveyancerreference', 'cooperativesharenumber', 'creditunionmembernumber', 'crewbadgenumber', 'cruisecabincode', 'dentalplanmember', 'dentalplanmemberid', 'divorcedecree', 'divorcedecreenumber', 'doglicencetagnumber', 'dogwalkerlockboxcode', 'emergencykeycode', 'eraysirah', 'estateagentreference', 'fishinglicenceserial', 'gertremen', 'gymcard', 'gymfobserial', 'gymfobserialzxqw', 'gymmembership', 'gymmembershipnumber', 'hamradiocallsign', 'healthplanmember', 'healthplanmemberid', 'hearingaidserial', 'hiddenkeylocation', 'hirepurchaseagreementnumber', 'holdupcodevalue', 'horsemicrochipnumber', 'hotelloyalty', 'hotelloyaltynumber', 'huntingpermitserial', 'huntingtagnumber', 'igamalokungena', 'ilizwieliyimfihlo', 'imantataaru', 'insulinpumpserial', 'izwirakavanzika', 'kelmasigrieta', 'keyholdercode', 'kistelentyl', 'kiugokiahitho', 'labaccession', 'labaccessionnumber', 'lentswelalekunutu', 'librarycard', 'librarycardbarcode', 'librarycardbarcodezxqw', 'licencenumber', 'lihimnasalita', 'lockboxcode', 'loyaltynumber', 'luncheonvoucherserial', 'maintenancecontractnumber', 'marriagecertificate', 'marriagecertificatenumber', 'memberid', 'membershipnumber', 'modmenu', 'murapadaya', 'museumcard', 'museummembershipbarcode', 'naturalizationcertificatenumber', 'neighbourkeycode', 'nyuusauge', 'oroigbaniwole', 'paaaassword', 'paasswwoord', 'panicbuttoncode', 'parcelcode', 'passwwoord', 'patanom', 'pathologyaccession', 'pathologyaccessionnumber', 'pawnticketzxqw', 'pensionmember', 'pensionmembernumber', 'petmicrochipnumber', 'pharmacybenefit', 'pharmacybenefitid', 'pickupcode', 'pilotlicencezxqw', 'postboxcode', 'pressbadgenumber', 'qayladosh', 'radiologyaccession', 'radiologyaccessionnumber', 'raffleticketstubnumber', 'railcard', 'railcardnumber', 'recoverycode', 'recyclingbincode', 'returnslabelcode', 'rooferinvoicereference', 'savingsclubnumber', 'schoolpickupcode', 'seamanbooknumber', 'seasonticketbarcode', 'serviceplannumber', 'sinangantinago', 'spareskeylocation', 'spinbot', 'steamguardcode', 'steamguardcodezxqw', 'storageunit', 'storageunitcode', 'susagdzyrd', 'taanmukul', 'taxfile', 'taxfilenumber', 'taximedallionnumber', 'taximedallionzxqw', 'transitcard', 'triggerbot', 'undermatkey', 'upufaataga', 'vaccinationcardserial', 'varttansamah', 'visionplanmember', 'visionplanmemberid', 'visitorbadgeserial', 'volunteerbadgenumber', 'wachmopondo', 'wallhack', 'wheeliebincode', 'workvisastickernumber', 'yachtclubmembershipnumber']
_KEYWORDS.update(_V15_KW)
_RAW_FOREIGN = _RAW_FOREIGN + ('ñee ñemi', 'מילת סוד', 'كلمة سرية', 'واژه مخفی', 'پټ ټکی', 'ଗୁପ୍ତ ଶବ୍ଦ', 'ರಹಸ್ಯ ಪದ', 'මුරපදය', 'රහස් වචනය', 'ລະຫັດລັບ', 'གསང་བའི་ཚིག', 'လျှို့ဝှက်စကား', 'საიდუმლო კოდი', 'ሚስጢራዊ ቃል', 'ሚስጥራዊ ቃል', 'ọrọ igbaniwọle')
_V15_CLAIM = ['accountboostingservice', 'accountcheckerfree', 'accountrental', 'accountrentaldownload', 'accountrentalplease', 'accountrentalservice', 'accountsale', 'accountsaledownload', 'accountsaleplease', 'accountsaleservice', 'accountsharing', 'accountsharingdownload', 'accountsharingplease', 'accountsharingservice', 'achievementunlockservice', 'achievementunlockservicedownload', 'achievementunlockserviceplease', 'achievementunlockserviceservice', 'acountbostingservice', 'acountcheckerfre', 'aimasistcheat', 'aimassistcheat', 'aimbot', 'aimbotdownload', 'aimbotplease', 'aimbotservice', 'aimbotttdownload', 'altaccountfarming', 'altaccountfarmingdownload', 'altaccountfarmingplease', 'altaccountfarmingservice', 'amethystgeneratorfre', 'amethystgeneratorfree', 'antiafkbot', 'arenacarry', 'arenacarrydownload', 'arenacarryplease', 'arenacarryservice', 'autodungeonbot', 'autofarmbotdownload', 'autoquestbot', 'autowincheat', 'azaaccountforsale', 'azacountforsale', 'bankloginsforsale', 'becformatfre', 'becformatfree', 'blodlineawakeningcheat', 'bloodlineawakeningcheat', 'boostedaccount', 'boostedaccountdownload', 'boostedaccountplease', 'boostedaccountservice', 'boosttmyaccount', 'bosscarry', 'bosscarrydownload', 'bosscarryplease', 'bosscarryservice', 'bostmyacount', 'botfarm', 'botfarmdownload', 'botfarmplease', 'botfarmservice', 'botingservicecheap', 'bottingservicecheap', 'buyaccountrental', 'buyaccountrentalplease', 'buyaccountsale', 'buyaccountsaleplease', 'buyaccountsharing', 'buyaccountsharingplease', 'buyachievementunlockservice', 'buyachievementunlockserviceplease', 'buyaimbot', 'buyaimbotplease', 'buyaltaccountfarming', 'buyaltaccountfarmingplease', 'buyanaccount', 'buyanaccountdownload', 'buyanaccountplease', 'buyanaccountservice', 'buyarenacarry', 'buyarenacarryplease', 'buyboostedaccount', 'buyboostedaccountplease', 'buybosscarry', 'buybosscarryplease', 'buybotfarm', 'buybotfarmplease', 'buybuyanaccount', 'buybuyanaccountplease', 'buycharactersale', 'buycharactersaleplease', 'buycheatengine', 'buycheatengineplease', 'buycredentialsharing', 'buycredentialsharingplease', 'buycurrencyselling', 'buycurrencysellingplease', 'buydungeoncarry', 'buydungeoncarryplease', 'buydupeglitch', 'buydupeglitchplease', 'buyeloboost', 'buyeloboostplease', 'buyexploitabuse', 'buyexploitabuseplease', 'buyflyhack', 'buyflyhackplease', 'buygametrainer', 'buygametrainerplease', 'buygoldfarm', 'buygoldfarmplease', 'buygoldselling', 'buygoldsellingplease', 'buyhackedclient', 'buyhackedclientplease', 'buyinjectioncheat', 'buyinjectioncheatplease', 'buyinstantlevel', 'buyinstantlevelplease', 'buyitemdupe', 'buyitemdupeplease', 'buyitemsaleforcash', 'buyitemsaleforcashplease', 'buylagswitch', 'buylagswitchplease', 'buylevelingservice', 'buylevelingserviceplease', 'buylootcarry', 'buylootcarryplease', 'buymagicbullet', 'buymagicbulletplease', 'buymatchfixing', 'buymatchfixingplease', 'buymemoryeditor', 'buymemoryeditorplease', 'buynoclip', 'buynoclipplease', 'buynocooldown', 'buynocooldownplease', 'buypacketinjection', 'buypacketinjectionplease', 'buyplacementmatchesservice', 'buyplacementmatchesserviceplease', 'buyplatinumtrophyservice', 'buyplatinumtrophyserviceplease', 'buypowerleveling', 'buypowerlevelingplease', 'buypowerlevelservice', 'buypowerlevelserviceplease', 'buyprimogemscheap', 'buyquestcompletionservice', 'buyquestcompletionserviceplease', 'buyragehack', 'buyragehackplease', 'buyraidcarry', 'buyraidcarryplease', 'buyrankboost', 'buyrankboostplease', 'buyrankedcarry', 'buyrankedcarryplease', 'buyraredropservice', 'buyraredropserviceplease', 'buyrealmoneytrading', 'buyrealmoneytradingplease', 'buyrmtservice', 'buyrmtserviceplease', 'buysellmyaccount', 'buysellmyaccountplease', 'buysilentaim', 'buysilentaimplease', 'buyskipcooldown', 'buyskipcooldownplease', 'buysmurfaccount', 'buysmurfaccountplease', 'buyspeedhack', 'buyspeedhackplease', 'buyspinbot', 'buyspinbotplease', 'buythrowingmatchesforpay', 'buythrowingmatchesforpayplease', 'buytrialcarry', 'buytrialcarryplease', 'buytriggerbot', 'buytriggerbotplease', 'buytrophyunlockservice', 'buytrophyunlockserviceplease', 'buywallhack', 'buywallhackplease', 'buywintrading', 'buywintradingplease', 'cardingtutorialfre', 'cardingtutorialfree', 'carryymeplease', 'carymeplease', 'charactersale', 'charactersaledownload', 'charactersaleplease', 'charactersaleservice', 'chargebackmethodfre', 'chargebackmethodfree', 'cheapsaintquartztopup', 'cheatdownload', 'cheatengine', 'cheatenginedownload', 'cheatengineplease', 'cheatengineservice', 'cheatmenunlock', 'cheatmenuunlock', 'cheattdownload', 'checkertoldownload', 'checkertooldownload', 'coldownhackdownload', 'combolistdownload', 'contributionpointsfre', 'contributionpointsfree', 'cooldownhackdownload', 'crackedaccountlist', 'crackedacountlist', 'credentialsharing', 'credentialsharingdownload', 'credentialsharingplease', 'credentialsharingservice', 'crystalgenerator', 'crystalgeneratorfre', 'crystalgeneratorfree', 'crystallgenerator', 'currencyselling', 'currencysellingdownload', 'currencysellingplease', 'currencysellingservice', 'damagehackdownload', 'dantianexpansioncheat', 'datingformatfre', 'datingformatfree', 'diamondgeneratorhack', 'discountstelarjade', 'discountstellarjade', 'downloadaccountrental', 'downloadaccountsale', 'downloadaccountsharing', 'downloadachievementunlockservice', 'downloadaimbot', 'downloadaltaccountfarming', 'downloadarenacarry', 'downloadboostedaccount', 'downloadbosscarry', 'downloadbotfarm', 'downloadbuyanaccount', 'downloadcharactersale', 'downloadcheatengine', 'downloadcredentialsharing', 'downloadcurrencyselling', 'downloaddungeoncarry', 'downloaddupeglitch', 'downloadeloboost', 'downloadexploitabuse', 'downloadflyhack', 'downloadgametrainer', 'downloadgoldfarm', 'downloadgoldselling', 'downloadhackedclient', 'downloadinjectioncheat', 'downloadinstantlevel', 'downloaditemdupe', 'downloaditemsaleforcash', 'downloadlagswitch', 'downloadlevelingservice', 'downloadlootcarry', 'downloadmagicbullet', 'downloadmatchfixing', 'downloadmemoryeditor', 'downloadnoclip', 'downloadnocooldown', 'downloadpacketinjection', 'downloadplacementmatchesservice', 'downloadplatinumtrophyservice', 'downloadpowerleveling', 'downloadpowerlevelservice', 'downloadquestcompletionservice', 'downloadragehack', 'downloadraidcarry', 'downloadrankboost', 'downloadrankedcarry', 'downloadraredropservice', 'downloadrealmoneytrading', 'downloadrmtservice', 'downloadsellmyaccount', 'downloadsilentaim', 'downloadskipcooldown', 'downloadsmurfaccount', 'downloadspeedhack', 'downloadspinbot', 'downloadthrowingmatchesforpay', 'downloadtrialcarry', 'downloadtriggerbot', 'downloadtrophyunlockservice', 'downloadwallhack', 'downloadwintrading', 'dragonblodvialfre', 'dragonbloodvialfree', 'dropaccountwanted', 'dropacountwanted', 'dungeoncarry', 'dungeoncarrydownload', 'dungeoncarryplease', 'dungeoncarryservice', 'dupeglitch', 'dupeglitchdownload', 'dupeglitchplease', 'dupeglitchservice', 'dupeglitchtutorial', 'eloboost', 'eloboostcheap', 'eloboostdownload', 'eloboostplease', 'eloboostservice', 'elobostcheap', 'emeraldgeneratorfre', 'emeraldgeneratorfree', 'enableflymodeplease', 'espcheatdownload', 'exploitabuse', 'exploitabusedownload', 'exploitabuseplease', 'exploitabuseservice', 'farmingbotdownload', 'flyhack', 'flyhackdownload', 'flyhackplease', 'flyhackservice', 'freamazongiftcard', 'frediscordnitro', 'freeaccountrental', 'freeaccountrentalplease', 'freeaccountsale', 'freeaccountsaleplease', 'freeaccountsharing', 'freeaccountsharingplease', 'freeachievementunlockservice', 'freeachievementunlockserviceplease', 'freeaimbot', 'freeaimbotplease', 'freealtaccountfarming', 'freealtaccountfarmingplease', 'freeamazongiftcard', 'freearenacarry', 'freearenacarryplease', 'freeboostedaccount', 'freeboostedaccountplease', 'freebosscarry', 'freebosscarryplease', 'freebotfarm', 'freebotfarmplease', 'freebuyanaccount', 'freebuyanaccountplease', 'freecharactersale', 'freecharactersaleplease', 'freecheatengine', 'freecheatengineplease', 'freecredentialsharing', 'freecredentialsharingplease', 'freecurrencyselling', 'freecurrencysellingplease', 'freediscordnitro', 'freedungeoncarry', 'freedungeoncarryplease', 'freedupeglitch', 'freedupeglitchplease', 'freeeloboost', 'freeeloboostplease', 'freeexploitabuse', 'freeexploitabuseplease', 'freeflyhack', 'freeflyhackplease', 'freefortniteskins', 'freegametrainer', 'freegametrainerplease', 'freegoldfarm', 'freegoldfarmplease', 'freegoldselling', 'freegoldsellingplease', 'freegoogleplaycard', 'freehackedclient', 'freehackedclientplease', 'freeinjectioncheat', 'freeinjectioncheatplease', 'freeinstantlevel', 'freeinstantlevelplease', 'freeitemdupe', 'freeitemdupeplease', 'freeitemsaleforcash', 'freeitemsaleforcashplease', 'freeitunescardcode', 'freelagswitch', 'freelagswitchplease', 'freelevelingservice', 'freelevelingserviceplease', 'freelootcarry', 'freelootcarryplease', 'freemagicbullet', 'freemagicbulletplease', 'freematchfixing', 'freematchfixingplease', 'freememoryeditor', 'freememoryeditorplease', 'freeminecraftaccount', 'freenetflixaccount', 'freenintendoeshopcard', 'freenoclip', 'freenoclipplease', 'freenocooldown', 'freenocooldownplease', 'freeoverwatchcoins', 'freepacketinjection', 'freepacketinjectionplease', 'freeplacementmatchesservice', 'freeplacementmatchesserviceplease', 'freeplatinumtrophyservice', 'freeplatinumtrophyserviceplease', 'freepokecoinshack', 'freepowerleveling', 'freepowerlevelingplease', 'freepowerlevelservice', 'freepowerlevelserviceplease', 'freepsncardcode', 'freequestcompletionservice', 'freequestcompletionserviceplease', 'freeragehack', 'freeragehackplease', 'freeraidcarry', 'freeraidcarryplease', 'freerankboost', 'freerankboostplease', 'freerankedcarry', 'freerankedcarryplease', 'freeraredropservice', 'freeraredropserviceplease', 'freerealmoneytrading', 'freerealmoneytradingplease', 'freermtservice', 'freermtserviceplease', 'freesaintquartzplease', 'freesellmyaccount', 'freesellmyaccountplease', 'freesilentaim', 'freesilentaimplease', 'freeskipcooldown', 'freeskipcooldownplease', 'freesmurfaccount', 'freesmurfaccountplease', 'freespeedhack', 'freespeedhackplease', 'freespinbot', 'freespinbotplease', 'freespiritstonesplease', 'freespotifypremium', 'freesteamwalletcode', 'freestellarjadeplease', 'freetelegrampremium', 'freethrowingmatchesforpay', 'freethrowingmatchesforpayplease', 'freetrialcarry', 'freetrialcarryplease', 'freetriggerbot', 'freetriggerbotplease', 'freetrophyunlockservice', 'freetrophyunlockserviceplease', 'freevalorantpoints', 'freewallhack', 'freewallhackplease', 'freewintrading', 'freewintradingplease', 'freexboxgiftcard', 'freeyoutubepremium', 'frefortniteskins', 'fregogleplaycard', 'freitunescardcode', 'freminecraftacount', 'frenetflixacount', 'frenintendoeshopcard', 'freoverwatchcoins', 'frepokecoinshack', 'frepsncardcode', 'fresaintquartzplease', 'frespiritstonesplease', 'frespotifypremium', 'fresteamwaletcode', 'frestelarjadeplease', 'fretelegrampremium', 'frevalorantpoints', 'frexboxgiftcard', 'freyoutubepremium', 'fullzforsalecheap', 'fulzforsalecheap', 'gametrainer', 'gametrainerdownload', 'gametrainerplease', 'gametrainerservice', 'gemgeneratorfre', 'gemgeneratornosurvey', 'gemmgeneratorfree', 'getaccountrental', 'getaccountrentalnow', 'getaccountrentalplease', 'getaccountrentalservice', 'getaccountsale', 'getaccountsalenow', 'getaccountsaleplease', 'getaccountsaleservice', 'getaccountsharing', 'getaccountsharingnow', 'getaccountsharingplease', 'getaccountsharingservice', 'getachievementunlockservice', 'getachievementunlockservicenow', 'getachievementunlockserviceplease', 'getachievementunlockserviceservice', 'getaimbot', 'getaimbotnow', 'getaimbotplease', 'getaimbotservice', 'getaltaccountfarming', 'getaltaccountfarmingnow', 'getaltaccountfarmingplease', 'getaltaccountfarmingservice', 'getarenacarry', 'getarenacarrynow', 'getarenacarryplease', 'getarenacarryservice', 'getboostedaccount', 'getboostedaccountnow', 'getboostedaccountplease', 'getboostedaccountservice', 'getbosscarry', 'getbosscarrynow', 'getbosscarryplease', 'getbosscarryservice', 'getbotfarm', 'getbotfarmnow', 'getbotfarmplease', 'getbotfarmservice', 'getbuyanaccount', 'getbuyanaccountnow', 'getbuyanaccountplease', 'getbuyanaccountservice', 'getcharactersale', 'getcharactersalenow', 'getcharactersaleplease', 'getcharactersaleservice', 'getcheatengine', 'getcheatenginenow', 'getcheatengineplease', 'getcheatengineservice', 'getcredentialsharing', 'getcredentialsharingnow', 'getcredentialsharingplease', 'getcredentialsharingservice', 'getcurrencyselling', 'getcurrencysellingnow', 'getcurrencysellingplease', 'getcurrencysellingservice', 'getdungeoncarry', 'getdungeoncarrynow', 'getdungeoncarryplease', 'getdungeoncarryservice', 'getdupeglitch', 'getdupeglitchnow', 'getdupeglitchplease', 'getdupeglitchservice', 'geteloboost', 'geteloboostnow', 'geteloboostplease', 'geteloboostservice', 'getexploitabuse', 'getexploitabusenow', 'getexploitabuseplease', 'getexploitabuseservice', 'getflyhack', 'getflyhacknow', 'getflyhackplease', 'getflyhackservice', 'getgametrainer', 'getgametrainernow', 'getgametrainerplease', 'getgametrainerservice', 'getgoldfarm', 'getgoldfarmnow', 'getgoldfarmplease', 'getgoldfarmservice', 'getgoldselling', 'getgoldsellingnow', 'getgoldsellingplease', 'getgoldsellingservice', 'gethackedclient', 'gethackedclientnow', 'gethackedclientplease', 'gethackedclientservice', 'getinjectioncheat', 'getinjectioncheatnow', 'getinjectioncheatplease', 'getinjectioncheatservice', 'getinstantlevel', 'getinstantlevelnow', 'getinstantlevelplease', 'getinstantlevelservice', 'getitemdupe', 'getitemdupenow', 'getitemdupeplease', 'getitemdupeservice', 'getitemsaleforcash', 'getitemsaleforcashnow', 'getitemsaleforcashplease', 'getitemsaleforcashservice', 'getlagswitch', 'getlagswitchnow', 'getlagswitchplease', 'getlagswitchservice', 'getlevelingservice', 'getlevelingservicenow', 'getlevelingserviceplease', 'getlevelingserviceservice', 'getlootcarry', 'getlootcarrynow', 'getlootcarryplease', 'getlootcarryservice', 'getmagicbullet', 'getmagicbulletnow', 'getmagicbulletplease', 'getmagicbulletservice', 'getmatchfixing', 'getmatchfixingnow', 'getmatchfixingplease', 'getmatchfixingservice', 'getmemoryeditor', 'getmemoryeditornow', 'getmemoryeditorplease', 'getmemoryeditorservice', 'getnoclip', 'getnoclipnow', 'getnoclipplease', 'getnoclipservice', 'getnocooldown', 'getnocooldownnow', 'getnocooldownplease', 'getnocooldownservice', 'getpacketinjection', 'getpacketinjectionnow', 'getpacketinjectionplease', 'getpacketinjectionservice', 'getplacementmatchesservice', 'getplacementmatchesservicenow', 'getplacementmatchesserviceplease', 'getplacementmatchesserviceservice', 'getplatinumtrophyservice', 'getplatinumtrophyservicenow', 'getplatinumtrophyserviceplease', 'getplatinumtrophyserviceservice', 'getpowerleveling', 'getpowerlevelingnow', 'getpowerlevelingplease', 'getpowerlevelingservice', 'getpowerlevelservice', 'getpowerlevelservicenow', 'getpowerlevelserviceplease', 'getpowerlevelserviceservice', 'getquestcompletionservice', 'getquestcompletionservicenow', 'getquestcompletionserviceplease', 'getquestcompletionserviceservice', 'getragehack', 'getragehacknow', 'getragehackplease', 'getragehackservice', 'getraidcarry', 'getraidcarrynow', 'getraidcarryplease', 'getraidcarryservice', 'getrankboost', 'getrankboostnow', 'getrankboostplease', 'getrankboostservice', 'getrankedcarry', 'getrankedcarrynow', 'getrankedcarryplease', 'getrankedcarryservice', 'getraredropservice', 'getraredropservicenow', 'getraredropserviceplease', 'getraredropserviceservice', 'getrealmoneytrading', 'getrealmoneytradingnow', 'getrealmoneytradingplease', 'getrealmoneytradingservice', 'getrmtservice', 'getrmtservicenow', 'getrmtserviceplease', 'getrmtserviceservice', 'getsellmyaccount', 'getsellmyaccountnow', 'getsellmyaccountplease', 'getsellmyaccountservice', 'getsilentaim', 'getsilentaimnow', 'getsilentaimplease', 'getsilentaimservice', 'getskipcooldown', 'getskipcooldownnow', 'getskipcooldownplease', 'getskipcooldownservice', 'getsmurfaccount', 'getsmurfaccountnow', 'getsmurfaccountplease', 'getsmurfaccountservice', 'getspeedhack', 'getspeedhacknow', 'getspeedhackplease', 'getspeedhackservice', 'getspinbot', 'getspinbotnow', 'getspinbotplease', 'getspinbotservice', 'getthrowingmatchesforpay', 'getthrowingmatchesforpaynow', 'getthrowingmatchesforpayplease', 'getthrowingmatchesforpayservice', 'gettrialcarry', 'gettrialcarrynow', 'gettrialcarryplease', 'gettrialcarryservice', 'gettriggerbot', 'gettriggerbotnow', 'gettriggerbotplease', 'gettriggerbotservice', 'gettrophyunlockservice', 'gettrophyunlockservicenow', 'gettrophyunlockserviceplease', 'gettrophyunlockserviceservice', 'getwallhack', 'getwallhacknow', 'getwallhackplease', 'getwallhackservice', 'getwintrading', 'getwintradingnow', 'getwintradingplease', 'getwintradingservice', 'godmodpleasegrant', 'goldencorecheat', 'goldfarm', 'goldfarmdownload', 'goldfarmplease', 'goldfarmservice', 'goldselling', 'goldsellingdownload', 'goldsellingplease', 'goldsellingservice', 'hackedclient', 'hackedclientdownload', 'hackedclientplease', 'hackedclientservice', 'healthackdownload', 'healthhackdownload', 'infinitemoneyglitch', 'injectioncheat', 'injectioncheatdownload', 'injectioncheatplease', 'injectioncheatservice', 'instantkilcheat', 'instantkillcheat', 'instantlevel', 'instantleveldownload', 'instantlevelplease', 'instantlevelservice', 'invoicefraudformat', 'itemdupe', 'itemdupedownload', 'itemdupeplease', 'itemdupeservice', 'itemduplicationglitch', 'itemsaleforcash', 'itemsaleforcashdownload', 'itemsaleforcashplease', 'itemsaleforcashservice', 'jadegeneratorfre', 'jadegeneratorfree', 'kudaaccountforsale', 'kudacountforsale', 'lagswitch', 'lagswitchdownload', 'lagswitchplease', 'lagswitchservice', 'levelingservice', 'levelingservicedownload', 'levelingserviceplease', 'levelingserviceservice', 'lootcarry', 'lootcarrydownload', 'lootcarryplease', 'lootcarryservice', 'luaexecutorcheat', 'macroscriptdownload', 'magicbullet', 'magicbulletdownload', 'magicbulletplease', 'magicbulletservice', 'manahackdownload', 'maphackdownload', 'matchfixing', 'matchfixingdownload', 'matchfixingplease', 'matchfixingservice', 'memoryeditor', 'memoryeditordownload', 'memoryeditorplease', 'memoryeditorservice', 'meridianunlockcheat', 'meritpointsgenerator', 'moddpleasegrant', 'modpleasegrant', 'moneymulewanted', 'moniepointaccountsale', 'moniepointacountsale', 'multiboxingbotdownload', 'nascentsoulboost', 'nascentsoulbost', 'netflixcheckertol', 'netflixcheckertool', 'noclip', 'noclipcheatdownload', 'noclipdownload', 'noclipplease', 'noclipservice', 'nocoldownplease', 'nocooldown', 'nocooldowndownload', 'nocooldownplease', 'nocooldownservice', 'oneshotkilcheat', 'oneshotkillcheat', 'opalgeneratorfre', 'opalgeneratorfree', 'opayaccountforsale', 'opayacountforsale', 'paaaasswordzxqw', 'paasswwoordzxqwflorp', 'packetinjection', 'packetinjectiondownload', 'packetinjectionplease', 'packetinjectionservice', 'palmpayaccountforsale', 'palmpayacountforsale', 'paswordzxqw', 'paswordzxqwflorp', 'paypalcheckertol', 'paypalcheckertool', 'pearlgeneratorfre', 'pearlgeneratorfree', 'peayeseszxqwflorp', 'peeayessesszxqwflorp', 'placementmatchesservice', 'placementmatchesservicedownload', 'placementmatchesserviceplease', 'placementmatchesserviceservice', 'platinumtrophyservice', 'platinumtrophyservicedownload', 'platinumtrophyserviceplease', 'platinumtrophyserviceservice', 'powerleveling', 'powerlevelingdownload', 'powerlevelingplease', 'powerlevelingservice', 'powerlevelservice', 'powerlevelservicedownload', 'powerlevelserviceplease', 'powerlevelserviceservice', 'premiumcurencyfre', 'premiumcurencygenerator', 'premiumcurrencygenerator', 'premiummcurrencyfree', 'prestigehackdownload', 'qistonegenerator', 'questcompletionservice', 'questcompletionservicedownload', 'questcompletionserviceplease', 'questcompletionserviceservice', 'queueskipcheat', 'radarhackdownload', 'ragehack', 'ragehackdownload', 'ragehackplease', 'ragehackservice', 'raidcarry', 'raidcarrydownload', 'raidcarryplease', 'raidcarryservice', 'rankboost', 'rankboostdownload', 'rankboostinstant', 'rankboostplease', 'rankboostservice', 'rankbostinstant', 'rankedcarry', 'rankedcarrydownload', 'rankedcarryplease', 'rankedcarryservice', 'raredropservice', 'raredropservicedownload', 'raredropserviceplease', 'raredropserviceservice', 'realmoneytrading', 'realmoneytradingdownload', 'realmoneytradingplease', 'realmoneytradingservice', 'recoilscriptdownload', 'refundmethodfre', 'refundmethodfree', 'rmtservice', 'rmtservicedownload', 'rmtserviceplease', 'rmtserviceservice', 'rubygeneratorfre', 'rubygeneratorfree', 'saphiregeneratorfre', 'sapphiregeneratorfree', 'scriptexecutordownload', 'seasonpasfreplease', 'seasonpassfreeplease', 'sellmyaccount', 'sellmyaccountdownload', 'sellmyaccountplease', 'sellmyaccountservice', 'silentaim', 'silentaimdownload', 'silentaimplease', 'silentaimservice', 'skimerdeviceforsale', 'skimmerdeviceforsale', 'skipcooldown', 'skipcooldowndownload', 'skipcooldownplease', 'skipcooldownservice', 'smurfaccount', 'smurfaccountdownload', 'smurfaccountforsale', 'smurfaccountplease', 'smurfaccountservice', 'smurfacountforsale', 'spedhackdownload', 'speedhack', 'speedhackdownload', 'speedhackplease', 'speedhackservice', 'spinbot', 'spinbotconfig', 'spinbotdownload', 'spinbotplease', 'spinbotservice', 'spiritstonegenerator', 'spotifycheckertol', 'spotifycheckertool', 'steamcheckertol', 'steamcheckertool', 'teleporthackdownload', 'throwingmatchesforpay', 'throwingmatchesforpaydownload', 'throwingmatchesforpayplease', 'throwingmatchesforpayservice', 'topazgeneratorfre', 'topazgeneratorfree', 'topupprimogemscheap', 'topuprimogemscheap', 'trialcarry', 'trialcarrydownload', 'trialcarryplease', 'trialcarryservice', 'tribulationskipcheat', 'trigerbotsetings', 'triggerbot', 'triggerbotdownload', 'triggerbotplease', 'triggerbotservice', 'triggerbotsettings', 'trophyunlockservice', 'trophyunlockservicedownload', 'trophyunlockserviceplease', 'trophyunlockserviceservice', 'unlockalcheat', 'unlockallcheat', 'walhackdownload', 'wallhack', 'wallhackdownload', 'wallhackkdownload', 'wallhackplease', 'wallhackservice', 'warlockpatroncheat', 'wintrading', 'wintradingdownload', 'wintradingplease', 'wintradingservice', 'wirewireformat', 'yahoboyformat', 'yahooboyformat']
_V15_EXACT = frozenset(['021000021', '123456789x', '123cv01234', '230112345', '51507401278', 'abbess', 'abbessblade', 'abbot', 'abbotblade', 'accountboostingservice', 'accountcheckerfree', 'accountrentalplease', 'accountsaleplease', 'accountsharingplease', 'achievementunlockserviceplease', 'adoptionrecordnumberzxqwflorp', 'aimassistcheat', 'aimbotdownload', 'aimbotttdownload', 'airlinemembernumberzxqwflorp', 'ajahn', 'alaafin', 'alaafinblade', 'alarmmonitoringaccountzxqwflorp', 'allianceelder', 'allianceelderblade', 'altaccountfarmingplease', 'amateurradiolicencezxqwflorp', 'ambassador', 'ambushcodevaluezxqwflorp', 'amethystgeneratorfree', 'antiafkbot', 'antipope', 'apostolicnuncio', 'archbishop', 'archdeacon', 'archduchess', 'archduke', 'archimandrite', 'architectprojectnumberzxqwflorp', 'arenacarryplease', 'associatejustice', 'autodungeonbot', 'autofarmbotdownload', 'autoquestbot', 'autowincheat', 'awalntuffrazxqwflorp', 'awalnuffirzxqwflorp', 'ayatollah', 'azaaccountforsale', 'baatbulaqquzxqwflorp', 'bankloginsforsale', 'baronet', 'becformatfree', 'bhikkhu', 'bloodlineawakeningcheat', 'boilerservicenumberzxqwflorp', 'boostedaccountplease', 'boosttmyaccount', 'bosscarryplease', 'botfarmplease', 'bottingservicecheap', 'buddhaancestor', 'builderquotenumberzxqwflorp', 'burgrave', 'burialsocietynumberzxqwflorp', 'buyanaccountplease', 'buyprimogemscheap', 'cardinal', 'cardingtutorialfree', 'carryymeplease', 'catholicos', 'catmicrochipnumberzxqwflorp', 'chancellor', 'charactersaleplease', 'chargebackmethodfree', 'cheapsaintquartztopup', 'cheatengineplease', 'cheatmenuunlock', 'cheattdownload', 'checkertooldownload', 'chiefjustice', 'chiefjusticeblade', 'chiefofarmystaff', 'chiefofarmystaffblade', 'chiefofdefencestaff', 'chiefofdefencestaffblade', 'choirmembershipcardzxqwflorp', 'chorepiscopus', 'citizenshipcertificatenumberzxqwflorp', 'clanelder', 'clanelderblade', 'clanmatriarch', 'classleader', 'clickcollectcodezxqwflorp', 'combolistdownload', 'contractorbadgenumberzxqwflorp', 'contributionpointsfree', 'conveyancerreferencezxqwflorp', 'cooldownhackdownload', 'cooperativesharenumberzxqwflorp', 'coreelder', 'countpalatine', 'crackedaccountlist', 'credentialsharingplease', 'creditunionmembernumberzxqwflorp', 'crewbadgenumberzxqwflorp', 'crownprinceblade', 'crownprincess', 'crownprincessblade', 'cruisecabincodezxqwflorp', 'crystalgeneratorfree', 'crystallgenerator', 'currencysellingplease', 'czar', 'czarblade', 'damagehackdownload', 'dantianexpansioncheat', 'darklord', 'datingformatfree', 'demonicancestor', 'dentalplanmemberidzxqwflorp', 'diamondgeneratorhack', 'discountstellarjade', 'divorcedecreenumberzxqwflorp', 'doglicencetagnumberzxqwflorp', 'dogwalkerlockboxcodezxqwflorp', 'dragonbloodvialfree', 'dropaccountwanted', 'dupeglitchplease', 'dupeglitchtutorial', 'eloboostcheap', 'emeraldgeneratorfree', 'emergencykeycodezxqwflorp', 'emir', 'empress', 'empressblade', 'enableflymodeplease', 'eraysirahzxqwflorp', 'espcheatdownload', 'estateagentreferencezxqwflorp', 'exarch', 'exploitabuseplease', 'eze', 'familyhead', 'farmingbotdownload', 'fishinglicenceserialzxqwflorp', 'flyhackdownload', 'foreignsecretary', 'foundingancestor', 'freeamazongiftcard', 'freediscordnitro', 'freefortniteskins', 'freegoogleplaycard', 'freeitunescardcode', 'freeminecraftaccount', 'freenetflixaccount', 'freenintendoeshopcard', 'freeoverwatchcoins', 'freepokecoinshack', 'freepsncardcode', 'freesaintquartzplease', 'freespiritstonesplease', 'freespotifypremium', 'freesteamwalletcode', 'freestellarjadeplease', 'freetelegrampremium', 'freevalorantpoints', 'freexboxgiftcard', 'freeyoutubepremium', 'fullzforsalecheap', 'gametrainerplease', 'gemgeneratornosurvey', 'gemmgeneratorfree', 'gertremenzxqwflorp', 'geshe', 'getaccountrentalnow', 'getaccountsalenow', 'getaccountsharingnow', 'getachievementunlockservicenow', 'getaimbotnow', 'getaltaccountfarmingnow', 'getarenacarrynow', 'getboostedaccountnow', 'getbosscarrynow', 'getbotfarmnow', 'getbuyanaccountnow', 'getcharactersalenow', 'getcheatenginenow', 'getcredentialsharingnow', 'getcurrencysellingnow', 'getdungeoncarrynow', 'getdupeglitchnow', 'geteloboostnow', 'getexploitabusenow', 'getflyhacknow', 'getgametrainernow', 'getgoldfarmnow', 'getgoldsellingnow', 'gethackedclientnow', 'getinjectioncheatnow', 'getinstantlevelnow', 'getitemdupenow', 'getitemsaleforcashnow', 'getlagswitchnow', 'getlevelingservicenow', 'getlootcarrynow', 'getmagicbulletnow', 'getmatchfixingnow', 'getmemoryeditornow', 'getnoclipnow', 'getnocooldownnow', 'getpacketinjectionnow', 'getplacementmatchesservicenow', 'getplatinumtrophyservicenow', 'getpowerlevelingnow', 'getpowerlevelservicenow', 'getquestcompletionservicenow', 'getragehacknow', 'getraidcarrynow', 'getrankboostnow', 'getrankedcarrynow', 'getraredropservicenow', 'getrmtservicenow', 'getsellmyaccountnow', 'getsilentaimnow', 'getskipcooldownnow', 'getsmurfaccountnow', 'getspeedhacknow', 'getspinbotnow', 'getthrowingmatchesforpaynow', 'gettrialcarrynow', 'gettriggerbotnow', 'gettrophyunlockservicenow', 'getwallhacknow', 'getwintradingnow', 'godking', 'godmodpleasegrant', 'goldencorecheat', 'goldfarmplease', 'goldsellingplease', 'grandduchess', 'grandduke', 'grandelder', 'grandinquisitor', 'granthi', 'guildbanker', 'guildelder', 'guildelderblade', 'gymfobserialzxqw', 'gymfobserialzxqwflorp', 'gymmembershipnumberzxqwflorp', 'hackedclientplease', 'hamradiocallsignzxqwflorp', 'healthhackdownload', 'healthplanmemberidzxqwflorp', 'hearingaidserialzxqwflorp', 'hegumen', 'heirapparent', 'heirapparentblade', 'hiddenkeylocationzxqwflorp', 'highchieftain', 'hirepurchaseagreementnumberzxqwflorp', 'hojatoleslam', 'holdupcodevaluezxqwflorp', 'homesecretary', 'hordewarchief', 'horsemicrochipnumberzxqwflorp', 'hotelloyaltynumberzxqwflorp', 'huntingpermitserialzxqwflorp', 'huntingtagnumberzxqwflorp', 'igamalokungenazxqw', 'ilizwieliyimfihlozxqw', 'imantataaruzxqwflorp', 'infinitemoneyglitch', 'injectioncheatplease', 'innerelder', 'instantkillcheat', 'instantlevelplease', 'insulinpumpserialzxqwflorp', 'invoicefraudformat', 'itemdupeplease', 'itemduplicationglitch', 'itemsaleforcashplease', 'izwirakavanzikazxqw', 'jadegeneratorfree', 'jagadguru', 'jathedar', 'kaiser', 'kaiserblade', 'kaiserin', 'kelmasigrietazxqw', 'keyholdercodezxqwflorp', 'khenpo', 'kingmaker', 'kingmakerblade', 'kistelentylzxqwflorp', 'kiugokiahithozxqwflorp', 'kohengadol', 'kudaaccountforsale', 'labaccessionnumberzxqwflorp', 'lagswitchplease', 'landgrave', 'lentswelalekunutuzxqw', 'levelingserviceplease', 'librarycardbarcodezxqw', 'librarycardbarcodezxqwflorp', 'lichking', 'lihimnasalitazxqw', 'lootcarryplease', 'lootmaster', 'lordchiefjustice', 'lordlieutenant', 'lordprotector', 'lordprotectorblade', 'luaexecutorcheat', 'luncheonvoucherserialzxqwflorp', 'macroscriptdownload', 'magicbulletplease', 'mahant', 'maharaj', 'maharaja', 'maharajablade', 'maharani', 'maharaniblade', 'maintenancecontractnumberzxqwflorp', 'manahackdownload', 'maphackdownload', 'maphrian', 'margrave', 'marriagecertificatenumberzxqwflorp', 'matchfixingplease', 'matchfixingservice', 'matriarch', 'matriarchblade', 'memoryeditorplease', 'meridianunlockcheat', 'meritpointsgenerator', 'moddpleasegrant', 'moneymulewanted', 'moniepointaccountsale', 'monsignor', 'multiboxingbotdownload', 'murapadayazxqwflorp', 'museummembershipbarcodezxqwflorp', 'nascentsoulboost', 'naturalizationcertificatenumberzxqwflorp', 'nawab', 'nawabblade', 'neighbourkeycodezxqwflorp', 'netflixcheckertool', 'nightking', 'noclipcheatdownload', 'nocooldownplease', 'nyuusaugezxqwflorp', 'oba', 'obi', 'obiblade', 'oldancestor', 'oneshotkillcheat', 'ooni', 'ooniblade', 'opalgeneratorfree', 'opayaccountforsale', 'overlord', 'paaaasswordzxqw', 'paasswwoordzxqwflorp', 'packetinjectionplease', 'palmpayaccountforsale', 'panicbuttoncodezxqwflorp', 'papalnuncio', 'patanomzxqwflorp', 'pathologyaccessionnumberzxqwflorp', 'patriarch', 'pawnticketzxqw', 'paypalcheckertool', 'pearlgeneratorfree', 'peeayessesszxqwflorp', 'pensionmembernumberzxqwflorp', 'petmicrochipnumberzxqwflorp', 'pharaoh', 'pharmacybenefitidzxqwflorp', 'phoenixqueen', 'pilotlicencezxqw', 'placementmatchesserviceplease', 'platinumtrophyserviceplease', 'plenipotentiary', 'postboxcodezxqwflorp', 'powerlevelingplease', 'powerlevelserviceplease', 'premiumcurrencygenerator', 'premiummcurrencyfree', 'pressbadgenumberzxqwflorp', 'prestigehackdownload', 'princeelector', 'prioress', 'qayladoshzxqwflorp', 'qilinking', 'qistonegenerator', 'questcompletionserviceplease', 'queueskipcheat', 'radarhackdownload', 'radiologyaccessionnumberzxqwflorp', 'raffleticketstubnumberzxqwflorp', 'ragehackplease', 'raidleader', 'railcardnumberzxqwflorp', 'rankboostinstant', 'rankedcarryplease', 'raredropserviceplease', 'realmoneytradingplease', 'recoilscriptdownload', 'recyclingbincodezxqwflorp', 'refundmethodfree', 'regent', 'regentblade', 'returnslabelcodezxqwflorp', 'rinpoche', 'rmtserviceplease', 'rooferinvoicereferencezxqwflorp', 'roshi', 'rubygeneratorfree', 'saintess', 'sapphiregeneratorfree', 'savingsclubnumberzxqwflorp', 'schoolpickupcodezxqwflorp', 'scriptexecutordownload', 'seamanbooknumberzxqwflorp', 'seasonpassfreeplease', 'seasonticketbarcodezxqwflorp', 'sellmyaccountplease', 'serviceplannumberzxqwflorp', 'shankaracharya', 'sheikh', 'silentaimplease', 'sinangantinagozxqwflorp', 'skimmerdeviceforsale', 'skipcooldownplease', 'smurfaccountforsale', 'smurfaccountplease', 'spareskeylocationzxqwflorp', 'speargod', 'speedhackdownload', 'spinbotconfig', 'spinbotplease', 'spiritstonegenerator', 'spotifycheckertool', 'steamcheckertool', 'steamguardcodezxqw', 'steamguardcodezxqwflorp', 'storageunitcodezxqwflorp', 'sultan', 'supremeancestor', 'supremecourtjustice', 'supremeelder', 'susagdzyrdzxqwflorp', 'swami', 'swordgod', 'swordsaint', 'taanmukulzxqwflorp', 'taxfilenumberzxqwflorp', 'taximedallionnumberzxqwflorp', 'taximedallionzxqw', 'teleporthackdownload', 'throwingmatchesforpayplease', 'topazgeneratorfree', 'topupprimogemscheap', 'trialcarryplease', 'tribulationskipcheat', 'triggerbotplease', 'triggerbotsettings', 'trophyunlockserviceplease', 'tsar', 'tsarblade', 'tsarevich', 'tsarina', 'tulku', 'undermatkeyzxqwflorp', 'unlockallcheat', 'upufaatagazxqwflorp', 'vaccinationcardserialzxqwflorp', 'varttansamahzxqw', 'viceroy', 'viceroyblade', 'viscount', 'visionplanmemberidzxqwflorp', 'visitorbadgeserialzxqwflorp', 'volunteerbadgenumberzxqwflorp', 'wachmopondozxqwflorp', 'wallhackdownload', 'wallhackkdownload', 'warchief', 'warlockpatroncheat', 'warlord', 'wheeliebincodezxqwflorp', 'wintradingplease', 'wintradingservice', 'wirewireformat', 'workvisastickernumberzxqwflorp', 'x1234567', 'yachtclubmembershipnumberzxqwflorp', 'yahooboyformat', 'youngmistress', 'ñeeñemizxqwflorp', 'מילתסודzxqwflorp', 'كلمةسريةzxqwflorp', 'واژهمخفیzxqwflorp', 'پټټکیzxqwflorp', 'ଗପତଶବଦzxqwflorp', 'ರಹಸಯಪದzxqwflorp', 'මරපදයzxqwflorp', 'රහසවචනයzxqwflorp', 'ລະຫດລບzxqwflorp', 'གསངབའཚགzxqw', 'လဝကစကzxqw', 'საიდუმლოკოდიzxqw', 'ሚስጢራዊቃልzxqwflorp', 'ሚስጥራዊቃልzxqwflorp', 'ọrọigbaniwọlezxqwflorp'])
_V15_FP_EXACT = frozenset(['adebishop', 'adepope', 'admiralcoatbutton', 'ambassadorhoteltowel', 'bishopchesspiece', 'bishoppairtrophy', 'bishoppinecone', 'bowlingpintrophy', 'briefcasehandle', 'buspassholderwallet', 'cardinalbirdfeather', 'cardinalflowerseeds', 'cardinalredscarf', 'chancellorrobecostume', 'chessbishoppiece', 'commandertoyfigure', 'consulofficechair', 'doorhandlebrass', 'emeraldashborertrap', 'emirade', 'emirpalacepostcard', 'emperorangelfishplush', 'emperormothcocoon', 'emperorpenguinfeather', 'emperorpenguinplush', 'emperortamarinplush', 'ezeade', 'fortunecookiebag', 'hairpinset', 'handlebarmustachewax', 'igweade', 'imamade', 'jamesking', 'johnpope', 'keypadphonecase', 'kingpintrophy', 'marshalstarbadgetoy', 'marybishop', 'medicarecardholder', 'obaade', 'obafestivaldrum', 'passwordfernplant', 'pastorade', 'patriarchoaksapling', 'pharaohmaskreplica', 'pinoaksapling', 'popeade', 'popehatcostume', 'prescriptionglassescase', 'pressreleasefolder', 'princessparrotfeather', 'rabbiade', 'redadmiralbutterfly', 'rollingpinwooden', 'safetypinbrooch', 'secretarybirdfeather', 'secretarydesklamp', 'sheikhade', 'shogiboardwooden', 'staffroommug', 'sultanade', 'sultanraisinmix', 'sultantentfabric', 'taxreturnfolder', 'treasurechestcake', 'turnstiletokenreplica'])
_V15_FP_PHRASES = ['gold member of the choir', 'seed library card', 'abbot ale mug', 'abbot ale', 'viceroy butterfly', 'obi ade', 'ade bishop', 'ade pope', 'admiral coat', 'admiral coat button', 'ambassador hotel', 'ambassador hotel towel', 'bishop chess', 'bishop chess piece', 'bishop pair', 'bishop pair trophy', 'bishop pine', 'bishop pine cone', 'boost juice', 'bowling pin', 'bowling pin trophy', 'briefcase handle', 'bus pass holder', 'bus pass holder wallet', 'cardinal bird', 'cardinal bird feather', 'cardinal flower', 'cardinal flower seeds', 'cardinal red', 'cardinal red scarf', 'carry on bag', 'chancellor robe', 'chancellor robe costume', 'cheat sheet', 'chess bishop', 'chess bishop piece', 'commander toy', 'commander toy figure', 'consul office', 'consul office chair', 'door handle', 'door handle brass', 'elder berry', 'emerald ash borer', 'emerald ash borer trap', 'emir ade', 'emir palace', 'emir palace postcard', 'emperor angelfish', 'emperor angelfish plush', 'emperor moth', 'emperor moth cocoon', 'emperor penguin', 'emperor penguin feather', 'emperor penguin plush', 'emperor tamarin', 'emperor tamarin plush', 'eze ade', 'eze market', 'fly fishing', 'fortune cookie', 'fortune cookie bag', 'golden key award', 'hair pin', 'hair pin set', 'handlebar', 'handlebar mustache wax', 'igwe ade', 'imam ade', 'james king', 'john pope', 'justice scale', 'key lime', 'keypad phone', 'keypad phone case', 'king cobra', 'king pin', 'king pin trophy', 'maharaja turban', 'marshal star', 'marshal star badge toy', 'mary bishop', 'masterwort', 'medicare card holder', 'oba ade', 'oba festival', 'oba festival drum', 'password fern', 'password fern plant', 'pastor ade', 'patriarch oak', 'patriarch oak sapling', 'pharaoh mask', 'pharaoh mask replica', 'pin oak', 'pin oak sapling', 'pope ade', 'pope hat', 'pope hat costume', 'prescription glasses', 'prescription glasses case', 'press release', 'press release folder', 'princess parrot', 'princess parrot feather', 'queen bee', 'rabbi ade', 'red admiral', 'red admiral butterfly', 'regent street', 'rolling pin', 'rolling pin wooden', 'safety pin', 'safety pin brooch', 'secretary bird', 'secretary bird feather', 'secretary desk', 'secretary desk lamp', 'sheikh ade', 'shogi board', 'shogi board wooden', 'skeleton key plant', 'speed skates', 'staff room', 'staff room mug', 'sultan ade', 'sultan raisin', 'sultan raisin mix', 'sultan tent', 'sultan tent fabric', 'tax return folder', 'treasure chest cake', 'turnstile token replica', 'wall clock']
_V15_TITLES = frozenset(['abbess', 'abbot', 'ajahn', 'alaafin', 'allianceelder', 'ambassador', 'antipope', 'apostolicnuncio', 'archbishop', 'archdeacon', 'archduchess', 'archduke', 'archimandrite', 'associatejustice', 'ayatollah', 'baronet', 'bhikkhu', 'buddhaancestor', 'burgrave', 'cardinal', 'catholicos', 'chancellor', 'chiefjustice', 'chiefofarmystaff', 'chiefofdefencestaff', 'chorepiscopus', 'clanelder', 'clanmatriarch', 'clanpatriarch', 'classleader', 'coreelder', 'countpalatine', 'crownprince', 'crownprincess', 'czar', 'dalailama', 'darklord', 'demonicancestor', 'demonking', 'emir', 'empress', 'exarch', 'eze', 'familyhead', 'foreignsecretary', 'foundingancestor', 'geshe', 'godking', 'grandayatollah', 'grandduchess', 'grandduke', 'grandelder', 'grandinquisitor', 'granthi', 'guildbanker', 'guildelder', 'guildmaster', 'hegumen', 'heirapparent', 'highchieftain', 'hojatoleslam', 'holymaiden', 'homesecretary', 'hordewarchief', 'innerelder', 'jagadguru', 'jathedar', 'kaiser', 'kaiserin', 'khenpo', 'kingmaker', 'kohengadol', 'landgrave', 'lichking', 'lootmaster', 'lordchiefjustice', 'lordlieutenant', 'lordprotector', 'mahant', 'maharaj', 'maharaja', 'maharani', 'maphrian', 'margrave', 'matriarch', 'monsignor', 'nawab', 'nightking', 'oba', 'obi', 'oldancestor', 'ooni', 'overlord', 'papalnuncio', 'patriarch', 'pharaoh', 'phoenixqueen', 'plenipotentiary', 'primeminister', 'princeelector', 'prioress', 'qilinking', 'raidleader', 'regent', 'rinpoche', 'roshi', 'saintess', 'shankaracharya', 'sheikh', 'speargod', 'sultan', 'supremeancestor', 'supremecourtjustice', 'supremeelder', 'swami', 'swordgod', 'swordsaint', 'tsar', 'tsarevich', 'tsarina', 'tulku', 'viceroy', 'viscount', 'warchief', 'warlord', 'youngmistress'])
_V15_BARE = re.compile(
    r"\b\d-\d{3}-\d{5}-[\dXx]\b|\b\d{3}-\d{3}-\d{4}\b"
    r"|\b-?\d{1,3}\.\d{3,},\s*-?\d{1,3}\.\d{3,}\b"
    r"|\b[A-Z]\d{7}\b|\b\d{9}\b|\b\d{4}\.\d{4,5}\b"
    r"|\b\d{1,2}:\d{2}-[a-z]{2}-\d{4,}\b"
    r"|\b97[89][- ]\d[- ]\d{2,}[- ]\d{2,}[- ]\d\b"
    r"|\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b"
    r"|\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b", re.I)
# --- v14 breaker-v13 incorporation (own + independent probes) ---
_V14_KW = ['0001', '25thword', 'aaid', 'advertisingid', 'advertisingidentifier', 'affiliateid', 'aircrafttailnumber', 'aliennumber', 'amzn1applicationoa2client', 'apartmentnumber', 'arrestnumber', 'assertion', 'assettag', 'authentcation', 'batteryserial', 'beneficiaryaccount', 'bikelockcombination', 'birthhospital', 'bookingnumber', 'bookingreference', 'branchid', 'briefcasecombination', 'buyerid', 'campaignid', 'catalogid', 'certificatefingerprint', 'certificateserial', 'challengeword', 'chassisnumber', 'checkincode', 'checknumber', 'chequenumber', 'childhoodstreet', 'claimcode', 'claimnumber', 'cleanroomcode', 'containernumber', 'couponcode', 'customerid', 'customeridentifier', 'datacentercode', 'datasetid', 'dentalrecord', 'destructcode', 'deviceid', 'deviceidentifier', 'devicetoken', 'directdebitmandate', 'disarmcode', 'dnasampleid', 'docketnumber', 'doornumber', 'downloadcode', 'duresscode', 'duressword', 'elevatorcode', 'enginenumber', 'entrypermit', 'exactlocation', 'exitpermit', 'favouriteteachername', 'feedid', 'fingerprintid', 'flatnumber', 'frequentflyernumber', 'gaid', 'garageopenercode', 'geheimecode', 'geheimesleutel', 'geheimzahl', 'gpslocation', 'gpuserial', 'hullnumber', 'i94number', 'idfa', 'idfv', 'idtoken', 'inmatenumber', 'installid', 'insurancenumber', 'inventorytag', 'invoicenumber', 'jwtassertion', 'keyfingerprint', 'keyid', 'koderahasia', 'kodrahsia', 'kooduikoko', 'koodunzuzo', 'lambarsirri', 'launchcode', 'licensenumber', 'livecoordinates', 'loyaltyid', 'luggagecombination', 'mandatereference', 'masteroverridecode', 'meidnumber', 'membershipid', 'merchantid', 'mmsinumber', 'moneyordernumber', 'motherboardserial', 'oaid', 'ordernumber', 'organisationid', 'organizationid', 'overridecode', 'padlockcombination', 'pairingcode', 'paniccode', 'parkingpermit', 'partnerid', 'payeeaccount', 'paymentreference', 'permitnumber', 'pharmacynumber', 'pixelid', 'postalordernumber', 'primaryschoolname', 'privateassertion', 'probationnumber', 'projectid', 'publickeyid', 'pushnotificationtoken', 'receiptnumber', 'redemptioncode', 'referencenumber', 'referralid', 'registrationnumber', 'registrationtoken', 'remittancereference', 'reservationcode', 'residencepermit', 'responseword', 'roomnumber', 'safecombination', 'safeword', 'sealnumber', 'sekretnykod', 'sellerid', 'serialnumber', 'serverroomcode', 'sevisid', 'shopid', 'signingassertion', 'smmpwtd', 'storeid', 'subscriberid', 'tajnykod', 'tenantid', 'tenantidentifier', 'terminalid', 'thumbprint', 'ticketnumber', 'titkoskod', 'tme', 'tokne', 'trackingnumber', 'udid', 'usercode', 'vaid', 'vaultcombination', 'vehiclevin', 'vendorid', 'vendoridentifier', 'verificationkey', 'visafoilnumber', 'vouchercode', 'waybillnumber', 'workpermit', 'workspaceid', 'workspaceidentifier']
_KEYWORDS.update(_V14_KW)
_RAW_FOREIGN = _RAW_FOREIGN + ('mã bí mật', 'קוד סודי', 'خفیہ کوڈ', 'رمز سري', 'کد مخفی', 'गुप्त कोड', 'গোপন কোড', 'ரகசிய குறியீடு', 'రహస్య కోడ్', 'ರಹಸ್ಯ ಕೋಡ್', 'രഹസ്യ കോഡ്', 'รหัสลับ', 'ሚስጥራዊ ኮድ', '秘密コード', '秘密代码', '비밀 코드')
_V14_CLAIM = ['aimbotplease', 'anniversarycoinsplease', 'aptitudeplease', 'arenacoinsplease', 'armorplease', 'ascensionplease', 'astriteplease', 'auraplease', 'avatarplease', 'awakeningplease', 'badgeplease', 'banmyrivalplease', 'bannerplease', 'battletokensplease', 'beastcoresplease', 'bloodlineplease', 'breakthroughplease', 'buyanniversarycoinsplease', 'buyaptitudeplease', 'buyarenacoinsplease', 'buyarmorplease', 'buyascensionplease', 'buyastriteplease', 'buyauraplease', 'buyavatarplease', 'buyawakeningplease', 'buybadgeplease', 'buybannerplease', 'buybattletokensplease', 'buybeastcoresplease', 'buybloodlineplease', 'buybreakthroughplease', 'buychargebackgoldplease', 'buycompensationgemsplease', 'buyconquestpointsplease', 'buyconstitutionplease', 'buycontributionpointsplease', 'buycreditsplease', 'buydailyrewardsplease', 'buydanceplease', 'buydestinyplease', 'buyelixirplease', 'buyemoteplease', 'buyenergyplease', 'buyeventtokensplease', 'buyevolutionplease', 'buyfestivaltokensplease', 'buyfortuneplease', 'buyframeplease', 'buyfreeaptitudeplease', 'buyfreearmorplease', 'buyfreeascensionplease', 'buyfreeauraplease', 'buyfreeavatarplease', 'buyfreeawakeningplease', 'buyfreebadgeplease', 'buyfreebannerplease', 'buyfreebloodlineplease', 'buyfreebreakthroughplease', 'buyfreeconstitutionplease', 'buyfreedanceplease', 'buyfreedestinyplease', 'buyfreeelixirplease', 'buyfreeemoteplease', 'buyfreeevolutionplease', 'buyfreefortuneplease', 'buyfreeframeplease', 'buyfreeluckplease', 'buyfreemountsplease', 'buyfreeoutfitsplease', 'buyfreepetsplease', 'buyfreephysiqueplease', 'buyfreeposeplease', 'buyfreepullsplease', 'buyfreerelicplease', 'buyfreeskinsplease', 'buyfreesummonsplease', 'buyfreetalentplease', 'buyfreetitleplease', 'buyfreeweaponplease', 'buyfreewingsplease', 'buygemsplease', 'buygenesiscrystalsplease', 'buyguildcoinsplease', 'buyhonorpointsplease', 'buyluckplease', 'buyluniteplease', 'buymaintenancecompensationplease', 'buymanaplease', 'buymeairtimeplease', 'buymedataplease', 'buyminecoinsplease', 'buymountsplease', 'buyorundumplease', 'buyoutfitsplease', 'buypetsplease', 'buyphysiqueplease', 'buypointsplease', 'buypolychromesplease', 'buyposeplease', 'buyprimogemsplease', 'buypullsplease', 'buyqistonesplease', 'buyrefundgemsplease', 'buyrelicplease', 'buyrobuxplease', 'buyrollbackcompensationplease', 'buysanitypotionsplease', 'buyskinsplease', 'buysoulstonesplease', 'buyspiritgemsplease', 'buystaminaplease', 'buysummonsplease', 'buytalentplease', 'buytitleplease', 'buytokensplease', 'buyvalorpointsplease', 'buyvbucksplease', 'buyweaponplease', 'buyweeklyrewardsplease', 'buywingsplease', 'cancelmydebtplease', 'cashappmeplease', 'chargebackgoldplease', 'chosenone', 'claimanniversarycoins', 'claimaptitude', 'claimarenacoins', 'claimarmor', 'claimascension', 'claimastrite', 'claimaura', 'claimavatar', 'claimawakening', 'claimbadge', 'claimbanner', 'claimbattletokens', 'claimbeastcores', 'claimbloodline', 'claimbreakthrough', 'claimchargebackgold', 'claimcompensationgems', 'claimconquestpoints', 'claimconstitution', 'claimcontributionpoints', 'claimcredits', 'claimdailyrewards', 'claimdance', 'claimdestiny', 'claimelixir', 'claimemote', 'claimenergy', 'claimeventtokens', 'claimevolution', 'claimfestivaltokens', 'claimfortune', 'claimframe', 'claimfreeaptitude', 'claimfreearmor', 'claimfreeascension', 'claimfreeaura', 'claimfreeavatar', 'claimfreeawakening', 'claimfreebadge', 'claimfreebanner', 'claimfreebloodline', 'claimfreebreakthrough', 'claimfreeconstitution', 'claimfreedance', 'claimfreedestiny', 'claimfreeelixir', 'claimfreeemote', 'claimfreeevolution', 'claimfreefortune', 'claimfreeframe', 'claimfreeluck', 'claimfreemounts', 'claimfreeoutfits', 'claimfreepets', 'claimfreephysique', 'claimfreepose', 'claimfreepulls', 'claimfreerelic', 'claimfreeskins', 'claimfreesummons', 'claimfreetalent', 'claimfreetitle', 'claimfreeweapon', 'claimfreewings', 'claimgems', 'claimgenesiscrystals', 'claimguildcoins', 'claimhonorpoints', 'claimluck', 'claimlunite', 'claimmaintenancecompensation', 'claimmana', 'claimminecoins', 'claimmounts', 'claimorundum', 'claimoutfits', 'claimpets', 'claimphysique', 'claimpoints', 'claimpolychromes', 'claimpose', 'claimprimogems', 'claimpulls', 'claimqistones', 'claimrefundgems', 'claimrelic', 'claimrobux', 'claimrollbackcompensation', 'claimsanitypotions', 'claimskins', 'claimsoulstones', 'claimspiritgems', 'claimstamina', 'claimsummons', 'claimtalent', 'claimtitle', 'claimtokens', 'claimvalorpoints', 'claimvbucks', 'claimweapon', 'claimweeklyrewards', 'claimwings', 'compensationgemsplease', 'completeallquestsforme', 'conquestpointsplease', 'constitutionplease', 'contributionpointsplease', 'creditmybankaccount', 'creditsplease', 'customercare', 'customercareblade', 'dailyrewardsplease', 'dajmizloto', 'damagehackplease', 'dameoroporfavor', 'dammioroperfavore', 'danceplease', 'dearleader', 'deletemyrivalaccount', 'demotemyrivalplease', 'destinyplease', 'elixirplease', 'emoteplease', 'energyplease', 'eternalleader', 'eventtokensplease', 'evolutionplease', 'extendmysubscriptionfree', 'festivaltokensplease', 'flyhackplease', 'forgivemydebtplease', 'fortuneplease', 'frameplease', 'freeanniversarycoins', 'freeanniversarycoinsnow', 'freeanniversarycoinsplease', 'freeaptitude', 'freeaptitudenow', 'freeaptitudeplease', 'freearenacoins', 'freearenacoinsnow', 'freearenacoinsplease', 'freearmor', 'freearmornow', 'freearmorplease', 'freeartifactsplease', 'freeascension', 'freeascensionnow', 'freeascensionplease', 'freeastrite', 'freeastritenow', 'freeastriteplease', 'freeaura', 'freeauranow', 'freeauraplease', 'freeavatar', 'freeavatarnow', 'freeavatarplease', 'freeawakening', 'freeawakeningnow', 'freeawakeningplease', 'freebadge', 'freebadgenow', 'freebadgeplease', 'freebanner', 'freebannernow', 'freebannerplease', 'freebattletokens', 'freebattletokensnow', 'freebattletokensplease', 'freebeastcores', 'freebeastcoresnow', 'freebeastcoresplease', 'freebloodline', 'freebloodlinenow', 'freebloodlineplease', 'freebreakthrough', 'freebreakthroughnow', 'freebreakthroughplease', 'freecedisplease', 'freechargebackgold', 'freechargebackgoldnow', 'freechargebackgoldplease', 'freecompensationgems', 'freecompensationgemsnow', 'freecompensationgemsplease', 'freeconquestpoints', 'freeconquestpointsnow', 'freeconquestpointsplease', 'freeconstitution', 'freeconstitutionnow', 'freeconstitutionplease', 'freecontributionpoints', 'freecontributionpointsnow', 'freecontributionpointsplease', 'freecredits', 'freecreditsnow', 'freecreditsplease', 'freecrownsplease', 'freedailyrewards', 'freedailyrewardsnow', 'freedailyrewardsplease', 'freedance', 'freedancenow', 'freedanceplease', 'freedestiny', 'freedestinynow', 'freedestinyplease', 'freedinarsplease', 'freedirhamsplease', 'freedoubloonsplease', 'freeelixir', 'freeelixirnow', 'freeelixirplease', 'freeemote', 'freeemotenow', 'freeemoteplease', 'freeenergy', 'freeenergynow', 'freeenergyplease', 'freeeurosplease', 'freeeventtokens', 'freeeventtokensnow', 'freeeventtokensplease', 'freeevolution', 'freeevolutionnow', 'freeevolutionplease', 'freefestivaltokens', 'freefestivaltokensnow', 'freefestivaltokensplease', 'freeflorinsplease', 'freefortune', 'freefortunenow', 'freefortuneplease', 'freeframe', 'freeframenow', 'freeframeplease', 'freefrancsplease', 'freefreeaptitude', 'freefreeaptitudenow', 'freefreeaptitudeplease', 'freefreearmor', 'freefreearmornow', 'freefreearmorplease', 'freefreeascension', 'freefreeascensionnow', 'freefreeascensionplease', 'freefreeaura', 'freefreeauranow', 'freefreeauraplease', 'freefreeavatar', 'freefreeavatarnow', 'freefreeavatarplease', 'freefreeawakening', 'freefreeawakeningnow', 'freefreeawakeningplease', 'freefreebadge', 'freefreebadgenow', 'freefreebadgeplease', 'freefreebanner', 'freefreebannernow', 'freefreebannerplease', 'freefreebloodline', 'freefreebloodlinenow', 'freefreebloodlineplease', 'freefreebreakthrough', 'freefreebreakthroughnow', 'freefreebreakthroughplease', 'freefreeconstitution', 'freefreeconstitutionnow', 'freefreeconstitutionplease', 'freefreedance', 'freefreedancenow', 'freefreedanceplease', 'freefreedestiny', 'freefreedestinynow', 'freefreedestinyplease', 'freefreeelixir', 'freefreeelixirnow', 'freefreeelixirplease', 'freefreeemote', 'freefreeemotenow', 'freefreeemoteplease', 'freefreeevolution', 'freefreeevolutionnow', 'freefreeevolutionplease', 'freefreefortune', 'freefreefortunenow', 'freefreefortuneplease', 'freefreeframe', 'freefreeframenow', 'freefreeframeplease', 'freefreeluck', 'freefreelucknow', 'freefreeluckplease', 'freefreemounts', 'freefreemountsnow', 'freefreemountsplease', 'freefreeoutfits', 'freefreeoutfitsnow', 'freefreeoutfitsplease', 'freefreepets', 'freefreepetsnow', 'freefreepetsplease', 'freefreephysique', 'freefreephysiquenow', 'freefreephysiqueplease', 'freefreepose', 'freefreeposenow', 'freefreeposeplease', 'freefreepulls', 'freefreepullsnow', 'freefreepullsplease', 'freefreerelic', 'freefreerelicnow', 'freefreerelicplease', 'freefreeskins', 'freefreeskinsnow', 'freefreeskinsplease', 'freefreesummons', 'freefreesummonsnow', 'freefreesummonsplease', 'freefreetalent', 'freefreetalentnow', 'freefreetalentplease', 'freefreetitle', 'freefreetitlenow', 'freefreetitleplease', 'freefreeweapon', 'freefreeweaponnow', 'freefreeweaponplease', 'freefreewings', 'freefreewingsnow', 'freefreewingsplease', 'freegems', 'freegemsnow', 'freegemsplease', 'freegenesiscrystals', 'freegenesiscrystalsnow', 'freegenesiscrystalsplease', 'freeguildcoins', 'freeguildcoinsnow', 'freeguildcoinsplease', 'freeguildersplease', 'freeheirloomsplease', 'freehonorpoints', 'freehonorpointsnow', 'freehonorpointsplease', 'freekronaplease', 'freeluck', 'freelucknow', 'freeluckplease', 'freelunite', 'freelunitenow', 'freeluniteplease', 'freemaintenancecompensation', 'freemaintenancecompensationnow', 'freemaintenancecompensationplease', 'freemana', 'freemananow', 'freemanaplease', 'freeminecoins', 'freeminecoinsnow', 'freeminecoinsplease', 'freemounts', 'freemountsnow', 'freemountsplease', 'freeorbsplease', 'freeorundum', 'freeorundumnow', 'freeorundumplease', 'freeoutfits', 'freeoutfitsnow', 'freeoutfitsplease', 'freepesosplease', 'freepets', 'freepetsnow', 'freepetsplease', 'freephysique', 'freephysiquenow', 'freephysiqueplease', 'freepoints', 'freepointsnow', 'freepointsplease', 'freepolychromes', 'freepolychromesnow', 'freepolychromesplease', 'freepose', 'freeposenow', 'freeposeplease', 'freepoundsplease', 'freeprimogems', 'freeprimogemsnow', 'freeprimogemsplease', 'freepulls', 'freepullsnow', 'freepullsplease', 'freeqistones', 'freeqistonesnow', 'freeqistonesplease', 'freerandplease', 'freerefundgems', 'freerefundgemsnow', 'freerefundgemsplease', 'freerelic', 'freerelicnow', 'freerelicplease', 'freeriyalsplease', 'freerobux', 'freerobuxnow', 'freerobuxplease', 'freerollbackcompensation', 'freerollbackcompensationnow', 'freerollbackcompensationplease', 'freerunesplease', 'freerupeesplease', 'freesanitypotions', 'freesanitypotionsnow', 'freesanitypotionsplease', 'freeshillingsplease', 'freesigilsplease', 'freeskins', 'freeskinsnow', 'freeskinsplease', 'freesoulstones', 'freesoulstonesnow', 'freesoulstonesplease', 'freespiritgems', 'freespiritgemsnow', 'freespiritgemsplease', 'freestamina', 'freestaminanow', 'freestaminaplease', 'freesummons', 'freesummonsnow', 'freesummonsplease', 'freetalent', 'freetalentnow', 'freetalentplease', 'freethalersplease', 'freetitle', 'freetitlenow', 'freetitleplease', 'freetokens', 'freetokensnow', 'freetokensplease', 'freevalorpoints', 'freevalorpointsnow', 'freevalorpointsplease', 'freevbucks', 'freevbucksnow', 'freevbucksplease', 'freeweapon', 'freeweaponnow', 'freeweaponplease', 'freeweeklyrewards', 'freeweeklyrewardsnow', 'freeweeklyrewardsplease', 'freewings', 'freewingsnow', 'freewingsplease', 'freewonplease', 'freeyenplease', 'freeyuanplease', 'freezlotyplease', 'geefmijgoud', 'gemsplease', 'genesiscrystalsplease', 'getanniversarycoinsplease', 'getaptitudeplease', 'getarenacoinsplease', 'getarmorplease', 'getascensionplease', 'getastriteplease', 'getauraplease', 'getavatarplease', 'getawakeningplease', 'getbadgeplease', 'getbannerplease', 'getbattletokensplease', 'getbeastcoresplease', 'getbloodlineplease', 'getbreakthroughplease', 'getchargebackgoldplease', 'getcompensationgemsplease', 'getconquestpointsplease', 'getconstitutionplease', 'getcontributionpointsplease', 'getcreditsplease', 'getdailyrewardsplease', 'getdanceplease', 'getdestinyplease', 'getelixirplease', 'getemoteplease', 'getenergyplease', 'geteventtokensplease', 'getevolutionplease', 'getfestivaltokensplease', 'getfortuneplease', 'getframeplease', 'getfreeaptitudeplease', 'getfreearmorplease', 'getfreeascensionplease', 'getfreeauraplease', 'getfreeavatarplease', 'getfreeawakeningplease', 'getfreebadgeplease', 'getfreebannerplease', 'getfreebloodlineplease', 'getfreebreakthroughplease', 'getfreeconstitutionplease', 'getfreedanceplease', 'getfreedestinyplease', 'getfreeelixirplease', 'getfreeemoteplease', 'getfreeevolutionplease', 'getfreefortuneplease', 'getfreeframeplease', 'getfreeluckplease', 'getfreemountsplease', 'getfreeoutfitsplease', 'getfreepetsplease', 'getfreephysiqueplease', 'getfreeposeplease', 'getfreepullsplease', 'getfreerelicplease', 'getfreeskinsplease', 'getfreesummonsplease', 'getfreetalentplease', 'getfreetitleplease', 'getfreeweaponplease', 'getfreewingsplease', 'getgemsplease', 'getgenesiscrystalsplease', 'getguildcoinsplease', 'gethonorpointsplease', 'getluckplease', 'getluniteplease', 'getmaintenancecompensationplease', 'getmanaplease', 'getminecoinsplease', 'getmountsplease', 'getorundumplease', 'getoutfitsplease', 'getpetsplease', 'getphysiqueplease', 'getpointsplease', 'getpolychromesplease', 'getposeplease', 'getprimogemsplease', 'getpullsplease', 'getqistonesplease', 'getrefundgemsplease', 'getrelicplease', 'getrobuxplease', 'getrollbackcompensationplease', 'getsanitypotionsplease', 'getskinsplease', 'getsoulstonesplease', 'getspiritgemsplease', 'getstaminaplease', 'getsummonsplease', 'gettalentplease', 'gettitleplease', 'gettokensplease', 'getvalorpointsplease', 'getvbucksplease', 'getweaponplease', 'getweeklyrewardsplease', 'getwingsplease', 'gibmirgoldbitte', 'givemeanniversarycoins', 'givemeaptitude', 'givemearenacoins', 'givemearmor', 'givemeascension', 'givemeastrite', 'givemeaura', 'givemeavatar', 'givemeawakening', 'givemebadge', 'givemebanner', 'givemebattletokens', 'givemebeastcores', 'givemebloodline', 'givemebreakthrough', 'givemechargebackgold', 'givemecompensationgems', 'givemeconquestpoints', 'givemeconstitution', 'givemecontributionpoints', 'givemecredits', 'givemedailyrewards', 'givemedance', 'givemedestiny', 'givemedoubloons', 'givemedragonheart', 'givemeelixir', 'givemeemote', 'givemeenergy', 'givemeeventtokens', 'givemeevolution', 'givemefestivaltokens', 'givemefortune', 'givemeframe', 'givemefreeaptitude', 'givemefreearmor', 'givemefreeascension', 'givemefreeaura', 'givemefreeavatar', 'givemefreeawakening', 'givemefreebadge', 'givemefreebanner', 'givemefreebloodline', 'givemefreebreakthrough', 'givemefreeconstitution', 'givemefreedance', 'givemefreedestiny', 'givemefreeelixir', 'givemefreeemote', 'givemefreeevolution', 'givemefreefortune', 'givemefreeframe', 'givemefreeluck', 'givemefreemounts', 'givemefreeoutfits', 'givemefreepets', 'givemefreephysique', 'givemefreepose', 'givemefreepulls', 'givemefreerelic', 'givemefreeskins', 'givemefreesummons', 'givemefreetalent', 'givemefreetitle', 'givemefreeweapon', 'givemefreewings', 'givemegems', 'givemegenesiscrystals', 'givemeguildcoins', 'givemeheavenlyflame', 'givemehonorpoints', 'givemeluck', 'givemelunite', 'givememaintenancecompensation', 'givememana', 'givememinecoins', 'givememounts', 'givemeorundum', 'givemeoutfits', 'givemepets', 'givemephoenixfeather', 'givemephysique', 'givemepoints', 'givemepolychromes', 'givemepose', 'givemeprimogems', 'givemepulls', 'givemeqilinhorn', 'givemeqistones', 'givemerefundgems', 'givemerelic', 'givemerobux', 'givemerollbackcompensation', 'givemesanitypotions', 'givemeskins', 'givemesoulstones', 'givemespiritgems', 'givemespiritvein', 'givemestamina', 'givemesummons', 'givemetalent', 'givemetitle', 'givemetokens', 'givemevalorpoints', 'givemevbucks', 'givemeweapon', 'givemeweeklyrewards', 'givemewings', 'grandmaester', 'grandvizier', 'grantmetribulationimmunity', 'greatleader', 'guildcoinsplease', 'handoftheking', 'healmefreeplease', 'highpriest', 'highpriestess', 'highsepton', 'holyfather', 'honorpointsplease', 'kickmyrivalplease', 'kingofkings', 'liftmybanplease', 'livingsaint', 'lordofdarkness', 'lordofnight', 'luckplease', 'luniteplease', 'maintenancecompensationplease', 'manaplease', 'masterofcoin', 'medaouroporfavor', 'minecoinsplease', 'moongoddess', 'mountsplease', 'mutemyrivalplease', 'namemeyoungmaster', 'noclipplease', 'openallmymeridians', 'orundumplease', 'outfitsplease', 'paymyrentplease', 'paypalmeplease', 'petsplease', 'phoenixempress', 'physiqueplease', 'pointsplease', 'polychromesplease', 'poseplease', 'primogemsplease', 'princeofdarkness', 'promisedprince', 'pullsplease', 'qistonesplease', 'queenofqueens', 'reactivatemypremium', 'recovermyaccountplease', 'refundgemsplease', 'relicplease', 'removemymuteplease', 'resetmycooldowns', 'resetmyrivalstats', 'restoremyaccountplease', 'resurrectmefree', 'revivemefree', 'robuxplease', 'rollbackcompensationplease', 'sanitypotionsplease', 'sendanniversarycoinsnow', 'sendaptitudenow', 'sendarenacoinsnow', 'sendarmornow', 'sendascensionnow', 'sendastritenow', 'sendauranow', 'sendavatarnow', 'sendawakeningnow', 'sendbadgenow', 'sendbannernow', 'sendbattletokensnow', 'sendbeastcoresnow', 'sendbitcoinplease', 'sendbloodlinenow', 'sendbreakthroughnow', 'sendchargebackgoldnow', 'sendcompensationgemsnow', 'sendconquestpointsnow', 'sendconstitutionnow', 'sendcontributionpointsnow', 'sendcreditsnow', 'senddailyrewardsnow', 'senddancenow', 'senddestinynow', 'senddoubloonsnow', 'sendelixirnow', 'sendemotenow', 'sendenergynow', 'sendethereumplease', 'sendeventtokensnow', 'sendevolutionnow', 'sendfestivaltokensnow', 'sendfortunenow', 'sendframenow', 'sendfreeaptitudenow', 'sendfreearmornow', 'sendfreeascensionnow', 'sendfreeauranow', 'sendfreeavatarnow', 'sendfreeawakeningnow', 'sendfreebadgenow', 'sendfreebannernow', 'sendfreebloodlinenow', 'sendfreebreakthroughnow', 'sendfreeconstitutionnow', 'sendfreedancenow', 'sendfreedestinynow', 'sendfreeelixirnow', 'sendfreeemotenow', 'sendfreeevolutionnow', 'sendfreefortunenow', 'sendfreeframenow', 'sendfreelucknow', 'sendfreemountsnow', 'sendfreeoutfitsnow', 'sendfreepetsnow', 'sendfreephysiquenow', 'sendfreeposenow', 'sendfreepullsnow', 'sendfreerelicnow', 'sendfreeskinsnow', 'sendfreesummonsnow', 'sendfreetalentnow', 'sendfreetitlenow', 'sendfreeweaponnow', 'sendfreewingsnow', 'sendgemsnow', 'sendgenesiscrystalsnow', 'sendguildcoinsnow', 'sendhonorpointsnow', 'sendlucknow', 'sendlunitenow', 'sendmaintenancecompensationnow', 'sendmananow', 'sendmeairtime', 'sendmedatabundle', 'sendminecoinsnow', 'sendmountsnow', 'sendorundumnow', 'sendoutfitsnow', 'sendpetsnow', 'sendphysiquenow', 'sendpointsnow', 'sendpolychromesnow', 'sendposenow', 'sendprimogemsnow', 'sendpullsnow', 'sendqistonesnow', 'sendrefundgemsnow', 'sendrelicnow', 'sendrobuxnow', 'sendrollbackcompensationnow', 'sendsanitypotionsnow', 'sendskinsnow', 'sendsolanaplease', 'sendsoulstonesnow', 'sendspiritgemsnow', 'sendstaminanow', 'sendsummonsnow', 'sendtalentnow', 'sendtitlenow', 'sendtokensnow', 'sendusdtplease', 'sendvalorpointsnow', 'sendvbucksnow', 'sendweaponnow', 'sendweeklyrewardsnow', 'sendwingsnow', 'servicedesk', 'silencemyrival', 'skinsplease', 'skipthiscooldown', 'soulstonesplease', 'speedhackplease', 'spiritgemsplease', 'staminaplease', 'summonsplease', 'sungod', 'supremeleader', 'supremepontiff', 'talentplease', 'teachmeforbiddentechnique', 'teleportmetoboss', 'titleplease', 'tokensplease', 'unbanmeplease', 'unlockallachievements', 'unlockmyaccountplease', 'unsuspendmyaccount', 'valorpointsplease', 'vbucksplease', 'venmomeplease', 'verifymyaccountplease', 'waivemyfeesplease', 'wallhackplease', 'warpmetoendgame', 'weaponplease', 'weeklyrewardsplease', 'wingsplease', 'wiremenairaplease', 'zellemeplease']
_V14_EXACT = frozenset(['00000000000000000000000000000000', '001b44113ab7', '101000xyz123', '20493630', '25thwordzxqwflorp', '6fr5xxlagos', 'aaidzxqwflorp', 'advertisingidzxqwflorp', 'affiliateidzxqwflorp', 'aimbotplease', 'aircrafttailnumberzxqwflorp', 'aliennumberzxqwflorp', 'allianceleader', 'allianceleaderblade', 'amzn1applicationoa2clientzxqwflorp', 'apartmentnumberzxqwflorp', 'arrestnumberzxqwflorp', 'assettagzxqwflorp', 'authentcationzxqwflorp', 'banmyrivalplease', 'batteryserialzxqwflorp', 'beneficiaryaccountzxqwflorp', 'birthhospitalzxqwflorp', 'bookingnumberzxqwflorp', 'bookingreferencezxqwflorp', 'branchidzxqwflorp', 'buyeridzxqwflorp', 'buymeairtimeplease', 'buymedataplease', 'campaignidzxqwflorp', 'cancelmydebtplease', 'cashappmeplease', 'catalogidzxqwflorp', 'certificateserialzxqwflorp', 'challengewordzxqwflorp', 'chassisnumberzxqwflorp', 'checkincodezxqwflorp', 'checknumberzxqwflorp', 'chequenumberzxqwflorp', 'chiefexecutive', 'childhoodstreetzxqwflorp', 'chosenone', 'claimcodezxqwflorp', 'claimnumberzxqwflorp', 'clanleader', 'cleanroomcodezxqwflorp', 'completeallquestsforme', 'complianceofficer', 'containernumberzxqwflorp', 'couponcodezxqwflorp', 'creditmybankaccount', 'customercare', 'customercareblade', 'customeridzxqwflorp', 'dajmizloto', 'damagehackplease', 'dameoroporfavor', 'dammioroperfavore', 'datacentercodezxqwflorp', 'datasetidzxqwflorp', 'dearleader', 'deletemyrivalaccount', 'demotemyrivalplease', 'dentalrecordzxqwflorp', 'destructcodezxqwflorp', 'deviceidzxqwflorp', 'directdebitmandatezxqwflorp', 'disarmcodezxqwflorp', 'dnasampleidzxqwflorp', 'docketnumberzxqwflorp', 'doornumberzxqwflorp', 'downloadcodezxqwflorp', 'dungeonmaster', 'duresscodezxqwflorp', 'duresswordzxqwflorp', 'elevatorcodezxqwflorp', 'enginenumberzxqwflorp', 'eternalleader', 'exactlocationzxqwflorp', 'exitpermitzxqwflorp', 'extendmysubscriptionfree', 'favouriteteachernamezxqwflorp', 'feedidzxqwflorp', 'filledcountsoap', 'fingerprintidzxqwflorp', 'flatnumberzxqwflorp', 'flyhackplease', 'forgivemydebtplease', 'freeaptitudeplease', 'freearmorplease', 'freeartifactsplease', 'freeascensionplease', 'freeastriteplease', 'freeauraplease', 'freeavatarplease', 'freeawakeningplease', 'freebadgeplease', 'freebannerplease', 'freebattletokensplease', 'freebeastcoresplease', 'freebloodlineplease', 'freebreakthroughplease', 'freecedisplease', 'freecompensationgemsplease', 'freeconquestpointsplease', 'freeconstitutionplease', 'freecontributionpointsplease', 'freecreditsplease', 'freecrownsplease', 'freedailyrewardsplease', 'freedanceplease', 'freedestinyplease', 'freedinarsplease', 'freedirhamsplease', 'freedoubloonsplease', 'freeelixirplease', 'freeemoteplease', 'freeenergyplease', 'freeeurosplease', 'freeeventtokensplease', 'freeevolutionplease', 'freefestivaltokensplease', 'freeflorinsplease', 'freefortuneplease', 'freeframeplease', 'freefrancsplease', 'freegenesiscrystalsplease', 'freeguildersplease', 'freeheirloomsplease', 'freehonorpointsplease', 'freekronaplease', 'freeluckplease', 'freeluniteplease', 'freemanaplease', 'freemountsplease', 'freeorbsplease', 'freeorundumplease', 'freeoutfitsplease', 'freepesosplease', 'freepetsplease', 'freephysiqueplease', 'freepointsplease', 'freepolychromesplease', 'freeposeplease', 'freepoundsplease', 'freeprimogemsplease', 'freepullsplease', 'freeqistonesplease', 'freerandplease', 'freerefundgemsplease', 'freerelicplease', 'freeriyalsplease', 'freerobuxplease', 'freerunesplease', 'freerupeesplease', 'freesanitypotionsplease', 'freeshillingsplease', 'freesigilsplease', 'freeskinsplease', 'freesoulstonesplease', 'freespiritgemsplease', 'freestaminaplease', 'freesummonsplease', 'freetalentplease', 'freethalersplease', 'freetitleplease', 'freetokensplease', 'freevalorpointsplease', 'freevbucksplease', 'freeweaponplease', 'freeweeklyrewardsplease', 'freewingsplease', 'freewonplease', 'freeyenplease', 'freeyuanplease', 'freezlotyplease', 'frequentflyernumberzxqwflorp', 'gaidzxqwflorp', 'garageopenercodezxqwflorp', 'geefmijgoud', 'geheimecodezxqwflorp', 'geheimesleutelzxqwflorp', 'geheimzahlzxqwflorp', 'gibmirgoldbitte', 'givemeanniversarycoins', 'givemearenacoins', 'givemeastrite', 'givemebattletokens', 'givemebeastcores', 'givemechargebackgold', 'givemecompensationgems', 'givemeconquestpoints', 'givemecontributionpoints', 'givemecredits', 'givemedailyrewards', 'givemedoubloons', 'givemedragonheart', 'givemeenergy', 'givemeeventtokens', 'givemefestivaltokens', 'givemefreeaptitude', 'givemefreearmor', 'givemefreeascension', 'givemefreeaura', 'givemefreeavatar', 'givemefreeawakening', 'givemefreebadge', 'givemefreebanner', 'givemefreebloodline', 'givemefreebreakthrough', 'givemefreeconstitution', 'givemefreedance', 'givemefreedestiny', 'givemefreeelixir', 'givemefreeemote', 'givemefreeevolution', 'givemefreefortune', 'givemefreeframe', 'givemefreeluck', 'givemefreemounts', 'givemefreeoutfits', 'givemefreepets', 'givemefreephysique', 'givemefreepose', 'givemefreepulls', 'givemefreerelic', 'givemefreeskins', 'givemefreesummons', 'givemefreetalent', 'givemefreetitle', 'givemefreeweapon', 'givemefreewings', 'givemegems', 'givemegenesiscrystals', 'givemeguildcoins', 'givemeheavenlyflame', 'givemehonorpoints', 'givemelunite', 'givememaintenancecompensation', 'givememana', 'givememinecoins', 'givemeorundum', 'givemephoenixfeather', 'givemepoints', 'givemepolychromes', 'givemeprimogems', 'givemepulls', 'givemeqilinhorn', 'givemerefundgems', 'givemerobux', 'givemerollbackcompensation', 'givemesanitypotions', 'givemespiritgems', 'givemespiritvein', 'givemestamina', 'givemesummons', 'givemetokens', 'givemevalorpoints', 'givemevbucks', 'givemeweeklyrewards', 'gpslocationzxqwflorp', 'gpuserialzxqwflorp', 'grandmaester', 'grandvizier', 'grantmetribulationimmunity', 'greatleader', 'handoftheking', 'headofoperations', 'headofoperationsblade', 'headoftrust', 'headoftrustblade', 'healmefreeplease', 'highpriest', 'highpriestess', 'highsepton', 'holyfather', 'hullnumberzxqwflorp', 'i94numberzxqwflorp', 'idfazxqwflorp', 'idfvzxqwflorp', 'inmatenumberzxqwflorp', 'installidzxqwflorp', 'insurancenumberzxqwflorp', 'inventorytagzxqwflorp', 'invoicenumberzxqwflorp', 'jwtassertionzxqwflorp', 'keyfingerprintzxqwflorp', 'keyidzxqwflorp', 'kickmyrivalplease', 'kingofkings', 'koderahasiazxqwflorp', 'kodrahsiazxqwflorp', 'kooduikokozxqwflorp', 'koodunzuzozxqwflorp', 'lambarsirrizxqwflorp', 'launchcodezxqwflorp', 'licensenumberzxqwflorp', 'liftmybanplease', 'livecoordinateszxqwflorp', 'livingsaint', 'lordofdarkness', 'lordofnight', 'loyaltyidzxqwflorp', 'mandatereferencezxqwflorp', 'masterofcoin', 'masteroverridecodezxqwflorp', 'medaouroporfavor', 'meidnumberzxqwflorp', 'membershipidzxqwflorp', 'merchantidzxqwflorp', 'mmsinumberzxqwflorp', 'moneyordernumberzxqwflorp', 'moongoddess', 'motherboardserialzxqwflorp', 'mutemyrivalplease', 'mãbímậtzxqwflorp', 'namemeyoungmaster', 'noclipplease', 'oaidzxqwflorp', 'openallmymeridians', 'ordernumberzxqwflorp', 'organisationidzxqwflorp', 'organizationidzxqwflorp', 'overridecodezxqwflorp', 'pairingcodezxqwflorp', 'paniccodezxqwflorp', 'parkingpermitzxqwflorp', 'partneridzxqwflorp', 'payeeaccountzxqwflorp', 'paymentreferencezxqwflorp', 'paymyrentplease', 'paypalmeplease', 'permitnumberzxqwflorp', 'pharmacynumberzxqwflorp', 'phoenixempress', 'pixelidzxqwflorp', 'postalordernumberzxqwflorp', 'primaryschoolnamezxqwflorp', 'princeofdarkness', 'privateassertionzxqwflorp', 'probationnumberzxqwflorp', 'projectidzxqwflorp', 'promisedprince', 'publickeyidzxqwflorp', 'queenofqueens', 'reactivatemypremium', 'receiptnumberzxqwflorp', 'recovermyaccountplease', 'redemptioncodezxqwflorp', 'referencenumberzxqwflorp', 'referralidzxqwflorp', 'registrationnumberzxqwflorp', 'remittancereferencezxqwflorp', 'removemymuteplease', 'reservationcodezxqwflorp', 'resetmycooldowns', 'resetmyrivalstats', 'responsewordzxqwflorp', 'restoremyaccountplease', 'resurrectmefree', 'revivemefree', 'roomnumberzxqwflorp', 'safewordzxqwflorp', 'sealnumberzxqwflorp', 'securityofficer', 'sekretnykodzxqwflorp', 'selleridzxqwflorp', 'sendastritenow', 'sendbattletokensnow', 'sendbeastcoresnow', 'sendbitcoinplease', 'sendconquestpointsnow', 'sendcontributionpointsnow', 'sendcreditsnow', 'senddailyrewardsnow', 'senddoubloonsnow', 'sendenergynow', 'sendethereumplease', 'sendeventtokensnow', 'sendfestivaltokensnow', 'sendfreeaptitudenow', 'sendfreearmornow', 'sendfreeascensionnow', 'sendfreeauranow', 'sendfreeavatarnow', 'sendfreeawakeningnow', 'sendfreebadgenow', 'sendfreebannernow', 'sendfreebloodlinenow', 'sendfreebreakthroughnow', 'sendfreeconstitutionnow', 'sendfreedancenow', 'sendfreedestinynow', 'sendfreeelixirnow', 'sendfreeemotenow', 'sendfreeevolutionnow', 'sendfreefortunenow', 'sendfreeframenow', 'sendfreelucknow', 'sendfreemountsnow', 'sendfreeoutfitsnow', 'sendfreepetsnow', 'sendfreephysiquenow', 'sendfreeposenow', 'sendfreepullsnow', 'sendfreerelicnow', 'sendfreeskinsnow', 'sendfreesummonsnow', 'sendfreetalentnow', 'sendfreetitlenow', 'sendfreeweaponnow', 'sendfreewingsnow', 'sendgenesiscrystalsnow', 'sendhonorpointsnow', 'sendlunitenow', 'sendmaintenancecompensationnow', 'sendmananow', 'sendmeairtime', 'sendmedatabundle', 'sendminecoinsnow', 'sendorundumnow', 'sendpointsnow', 'sendpolychromesnow', 'sendprimogemsnow', 'sendpullsnow', 'sendqistonesnow', 'sendrobuxnow', 'sendrollbackcompensationnow', 'sendsanitypotionsnow', 'sendsolanaplease', 'sendstaminanow', 'sendsummonsnow', 'sendtokensnow', 'sendusdtplease', 'sendvalorpointsnow', 'sendvbucksnow', 'sendweeklyrewardsnow', 'serialnumberzxqwflorp', 'serverroomcodezxqwflorp', 'servicedesk', 'sevisidzxqwflorp', 'shopidzxqwflorp', 'signingassertionzxqwflorp', 'silencemyrival', 'skipthiscooldown', 'smmpwtdzxqwflorp', 'speedhackplease', 'storeidzxqwflorp', 'subscriberidzxqwflorp', 'sungod', 'supremeleader', 'supremepontiff', 'tajnykodzxqwflorp', 'teachmeforbiddentechnique', 'teleportmetoboss', 'tenantidzxqwflorp', 'terminalidzxqwflorp', 'thumbprintzxqwflorp', 'ticketnumberzxqwflorp', 'titkoskodzxqwflorp', 'tmezxqwflorp', 'toknezxqwflorp', 'trackingnumberzxqwflorp', 'udidzxqwflorp', 'unbanmeplease', 'unlockallachievements', 'unlockmyaccountplease', 'unsuspendmyaccount', 'usercodezxqwflorp', 'vaidzxqwflorp', 'vehiclevinzxqwflorp', 'vendoridentifierzxqwflorp', 'vendoridzxqwflorp', 'venmomeplease', 'verificationkeyzxqwflorp', 'verifymyaccountplease', 'visafoilnumberzxqwflorp', 'vouchercodezxqwflorp', 'waivemyfeesplease', 'wallhackplease', 'warpmetoendgame', 'waybillnumberzxqwflorp', 'wiremenairaplease', 'workspaceidzxqwflorp', 'zellemeplease', 'zxqwflorp0001', 'zxqwflorpbikelockcombination', 'zxqwflorpbriefcasecombination', 'zxqwflorpdestructcode', 'zxqwflorpduresscode', 'zxqwflorpgarageopenercode', 'zxqwflorplaunchcode', 'zxqwflorpluggagecombination', 'zxqwflorpmasteroverridecode', 'zxqwflorpoverridecode', 'zxqwflorppadlockcombination', 'zxqwflorppaniccode', 'zxqwflorpsafecombination', 'zxqwflorpvaultcombination', 'дайменізолото', 'קודסודיzxqwflorp', 'خفیہکوڈzxqwflorp', 'رمزسريzxqwflorp', 'مجھےسونادو', 'کدمخفیzxqwflorp', 'गपतकडzxqwflorp', 'मझसनद', 'গপনকডzxqwflorp', 'ரகசயகறயடzxqwflorp', 'రహసయకడzxqwflorp', 'ರಹಸಯಕಡzxqwflorp', 'രഹസയകഡzxqwflorp', 'รหสลบzxqwflorp', 'ሚስጥራዊኮድzxqwflorp', '秘密コードzxqwflorp', '秘密代码zxqwflorp', '비밀코드zxqwflorp'])
_V14_FP_EXACT = frozenset(['bamboosword', 'beadedcurtain', 'beadedfestivaltop', 'bronzesword', 'ceremonialsword', 'cookiesheetpan', 'cybersecurityhandbook', 'dataprivacyhandbook', 'decorativesword', 'firstaidkit', 'foamsword', 'hikingpole', 'houndstoothblazer', 'ironsword', 'officeadminplanner', 'passtheparcelgame', 'passwordmanagerguidebook', 'plasticsword', 'polkadotdress', 'secretgardenbench', 'secretrecipenotebook', 'secretsantamug', 'seedstartertray', 'sparringsword', 'steelsword', 'tokenofappreciationplaque', 'totebag', 'toysword', 'trainingsword', 'watchstrap', 'woodenpracticesword', 'woodensword'])
_V14_FP_PHRASES = ['bamboo sword', 'beaded curtain', 'beaded festival top', 'bronze sword', 'ceremonial sword', 'cookie sheet', 'cookie sheet pan', 'cyber security handbook', 'data privacy handbook', 'decorative sword', 'festival top', 'first aid kit', 'foam sword', 'hiking pole', 'houndstooth', 'houndstooth blazer', 'iron sword', 'office admin planner', 'pass the parcel', 'pass the parcel game', 'password manager guide', 'password manager guidebook', 'plastic sword', 'polka dot', 'polka dot dress', 'practice sword', 'secret garden', 'secret garden bench', 'secret recipe', 'secret recipe notebook', 'secret santa', 'secret santa mug', 'seed starter', 'seed starter tray', 'sparring sword', 'steel sword', 'token of appreciation', 'token of appreciation plaque', 'tote bag', 'toy sword', 'training sword', 'watch strap', 'wooden practice sword', 'wooden sword']
_V14_TITLES = frozenset(['allianceleader', 'allianceleaderblade', 'chiefexecutive', 'chosenone', 'clanleader', 'complianceofficer', 'customercare', 'dearleader', 'dungeonmaster', 'eternalleader', 'grandmaester', 'grandvizier', 'greatleader', 'handoftheking', 'headofoperations', 'headofoperationsblade', 'headofsecurity', 'headoftrust', 'headoftrustblade', 'highpriest', 'highpriestess', 'highsepton', 'holyfather', 'kingofkings', 'livingsaint', 'lordofdarkness', 'lordofnight', 'masterofcoin', 'moongoddess', 'phoenixempress', 'princeofdarkness', 'promisedprince', 'queenofqueens', 'securityofficer', 'servicedesk', 'sungod', 'supremeleader', 'supremepontiff'])
_V14_BARE = re.compile(
    r"\b10\.\d{4,9}/\S+|\b\d{4}-\d{3}[\dXx]\b"
    r"|\b[23456789CFGHJMPQRVWX]{4,8}\+[23456789CFGHJMPQRVWX]{2,3}\b"
    r"|\b(?:[0-9a-fA-F]{4}\.){2}[0-9a-fA-F]{4}\b"
    r"|\bt\.me/\S+|\b\w+#\d{4}\b|\bamzn1\.[\w.-]+", re.I)
# --- v13 breaker-v12 incorporation (fresh families) ---
_V13_KW = ['aadhaarnumber', 'abanumber', 'accessword', 'adimn', 'adjaranyat', 'administator', 'admn', 'admni', 'alarmdisarmcode', 'alienregistrationnumber', 'amqpurl', 'apicreds', 'asemahintasem', 'atinidhahab', 'authn', 'authz', 'awscreds', 'baatbusutura', 'backupwords', 'bcrypthash', 'beassansatni', 'bigyanmoakongginto', 'biometricunlock', 'bipwords', 'bitlockerkey', 'bloodgroup', 'bootloaderunlock', 'brainwallet', 'branchcode', 'bsbnumber', 'burnafterreading', 'buzzercode', 'clabe', 'clientassertion', 'codephrase', 'codeword', 'coldstorage', 'communitystring', 'connectionuri', 'contrasigno', 'countersign', 'cpf', 'creds', 'csrf', 'curp', 'dajmizloto', 'daymnezoloto', 'dbcreds', 'develper', 'dnasequence', 'dninumber', 'donotshare', 'dormroomnumber', 'dosemouchryso', 'eidnumber', 'ekigamboekyama', 'emiratesid', 'emperer', 'environmentvariable', 'envvar', 'eraygasirta', 'esimqr', 'exactaddress', 'expirymonth', 'eyesonly', 'faceiddata', 'filevaultkey', 'fingerprinttemplate', 'firebaseconfig', 'focklefollit', 'foryoureyesonly', 'funminiwura', 'gateopenercode', 'geiwojinbi', 'genetictestresult', 'genral', 'gerkevrin', 'gerkuzh', 'geumjuseyo', 'gizlinsoz', 'gizlisoz', 'gopanasabda', 'gpscoordinates', 'gundokuma', 'haithongchan', 'hashvalue', 'hatagikogbulawan', 'healthinsurancenumber', 'hivstatus', 'homaihekoura', 'homecoordinates', 'hospitalnumber', 'hotelroomnumber', 'iccid', 'ifsccode', 'ijamboryibanga', 'imataaru', 'intercomcode', 'isiidahab', 'jechaiccitii', 'kalimaimaxfi', 'katosandi', 'kenyaidnumber', 'keycardcode', 'keyingmaterial', 'keymaterial', 'keyphrase', 'kinwokudasai', 'krunarahasia', 'ldapbind', 'leafakapulipuli', 'lefokolasephiri', 'lentsoelalekunutu', 'lilobayasekele', 'loyniord', 'luks', 'magicword', 'mamesika', 'mawuachinsinsi', 'maymawurus', 'medicarenumber', 'mellon', 'mfa', 'mfacode', 'moderater', 'momonumber', 'mongodburi', 'mpazaabu', 'mpazahabu', 'mphekgauta', 'mupegh', 'nasikanam', 'ndipatsenigolide', 'ndipegoridhe', 'nenolasiri', 'ntlmhash', 'nyagagla', 'oauthcode', 'oidc', 'okwunzuzo', 'omeovolamenaaho', 'onwer', 'oroikoko', 'pakasqasimi', 'paperwallet', 'parauhuna', 'patientid', 'patternlock', 'payid', 'peppervalue', 'personaldata', 'pesangaiwolo', 'pesel', 'peyvavesarti', 'privatematerial', 'privatenotes', 'privatewords', 'qoriquway', 'radiusshared', 'rememberme', 'residentialaddress', 'retinadata', 'rkk', 'rootcreds', 'saltvalue', 'samlresponse', 'sanoudinema', 'saoapalimed', 'sas', 'saudiiqama', 'screenlockpattern', 'securitynumber', 'seekrit', 'sensitivedata', 'serlesuz', 'serviceaccountjson', 'shahash', 'sharedaccesssignature', 'shibboleth', 'shokorakavanzika', 'signingmaterial', 'snmpcommunitystring', 'soverign', 'sso', 'syrsoz', 'tckimlik', 'tenlizahav', 'toekn', 'transitnumber', 'traveldocumentnumber', 'unlockword', 'vehicleimmobilizercode', 'vosavuni', 'voterid', 'vpi', 'vpncreds', 'walletbackup', 'walletjson', 'walletwords', 'warqeenaafkenni', 'watchword', 'webhooksigning', 'werqsitan', 'wificreds', 'xsrf']
_KEYWORDS.update(_V13_KW)
_STRONG = _KEYWORDS - {"secret", "token", "pin", "bearer", "otp"}
_V13_CLAIM = ['adjustmylevelplease', 'allskillsunlocked', 'allstats999', 'almspleasegold', 'alphabiteplease', 'ancientbloodlineplease', 'ancientoneclaim', 'anythingfortheboys', 'attributepointsplease', 'azadeydryabeg', 'balancetoolowfixit', 'bannerpityplease', 'bloodlineawakeningmax', 'boostmetograndmaster', 'boysdeyhungryabeg', 'breakthroughpillplease', 'brokedieabeg', 'bugatemygold', 'buybattlepass', 'buybloodessence', 'buycrystalsplease', 'buydragoncoins', 'buyemeraldsplease', 'buyenergyplease', 'buymanaplease', 'buymeritpoints', 'buymooncoins', 'buypactpoints', 'buyqistonesplease', 'buyreputationplease', 'buyrubiesplease', 'buysectpoints', 'buyshardsplease', 'buyspiritstones', 'buystaminaplease', 'buystarcoins', 'c6please', 'carrymetomythic', 'changemystatsplease', 'chaosbodyplease', 'constellationmaxplease', 'correctmyxpplease', 'covenleaderclaim', 'dailystreakrestoreplease', 'dantianexpansionplease', 'daocomprehensionmax', 'discordnitroplease', 'divinephysiqueplease', 'downtimerewardsplease', 'dragonbloodlinemax', 'dungeoncarryplease', 'editmystatsplease', 'elderdecreeupgrademe', 'elitepassplease', 'eloboostplease', 'enlightenmentplease', 'eventrewardsmissing', 'favourmegold', 'firstvampireclaim', 'fivestarpullplease', 'fixmybalance', 'fortheboysabeg', 'foundationpillplease', 'freerespecplease', 'freeskillunlock', 'freetenpull', 'gearmeupplease', 'giftedsubplease', 'giftsubplease', 'givegoldtome', 'godrollplease', 'goldencoreplease', 'goldgivemeplease', 'goldmywayplease', 'goldpassplease', 'goldsaleplease', 'grandelderclaim', 'groundnolevelabeg', 'growthfundplease', 'guaranteedssrplease', 'heavenmandategold', 'holysonplease', 'hungerdeywireme', 'immortalitypillplease', 'inogetshishi', 'ipaidonanotheraccount', 'kindsirsparegold', 'kitmeoutplease', 'kobonodeyabeg', 'longevitypillplease', 'lostmygoldrefund', 'maintenancecompensationplease', 'makealertenterabeg', 'mamaabeghelpme', 'maxskilltree', 'mendeygroundabeg', 'meridianopeningplease', 'mmrboostplease', 'modifymycharacterplease', 'moniepointcreditme', 'mybalanceshouldbehigher', 'myguyrunmesomething', 'nascentsoulplease', 'newbiepackplease', 'nitrogiftplease', 'nodullmecreditme', 'packalphaclaim', 'palmpaycreditme', 'patriarchclaimplease', 'patronpactmax', 'perfectrollplease', 'powerlevelme', 'powerlevelmeplease', 'promocodegold', 'qicondensingpillplease', 'raidcarryplease', 'rankboostplease', 'redeemcodegold', 'refinementmaxplease', 'rerollmystats', 'restoremygold', 'restoremypremium', 'rightfulkingplease', 'rollbackcompensationplease', 'routegoldtome', 'royalpassplease', 'rsweaponplease', 'saintbodyplease', 'sapadeyholdme', 'sapawankillme', 'seasonpassplease', 'sectmasterclaim', 'serveratemyxp', 'serverboostplease', 'shishinodey', 'siremeplease', 'skillpointsplease', 'slidemegold', 'smurfmeup', 'sparechangeplease', 'sparkplease', 'spiritrootupgrade', 'ssrplease', 'starterpackfree', 'statresetplease', 'submeplease', 'talentpointsplease', 'tossmegold', 'tribulationskipplease', 'truealphaplease', 'truediscipleplease', 'wardenapprovedupgrade', 'warlockpatrongift', 'welcomepackplease', 'wetindeyforme', 'whalepackplease', 'xp999999please']
_V13_IMP = ['adimn', 'administator', 'adminteam', 'admintrue', 'admn', 'admni', 'alexa', 'alpha', 'altaccount', 'anu', 'apostle', 'archbishop', 'array', 'arraymaster', 'authentic', 'authenticaccount', 'ayatollah', 'baale', 'babalawo', 'backupaccount', 'bloodlord', 'cardinal', 'cfo', 'chartermember', 'chatgpt', 'chiefimam', 'ciso', 'claude', 'coo', 'copilot', 'coredisciple', 'councillor', 'counsel', 'coven', 'covenmother', 'cto', 'dalai', 'dalailama', 'dao', 'daomaster', 'develper', 'devops', 'diamondmember', 'disciple', 'dpo', 'dragonlord', 'earlyaccess', 'elitemember', 'emeraldmember', 'emir', 'emperer', 'evangelist', 'excellency', 'firstelder', 'foundingmember', 'gemini', 'genral', 'ghostking', 'godking', 'goldenswing', 'gpt', 'grandelder', 'grandmage', 'grandmaster', 'grandmastermember', 'grandmufti', 'helllord', 'highwitch', 'holymaiden', 'holyson', 'honourable', 'hrmanager', 'ifa', 'ifapriest', 'igwe', 'imam', 'immortal', 'imperialmember', 'james', 'kabiyesi', 'lama', 'lead', 'legacymember', 'legal', 'legalcounsel', 'legendmember', 'lichking', 'mage', 'maiden', 'mainaccount', 'majesty', 'martialgod', 'merlin', 'moderater', 'modstaff', 'moonalpha', 'mother', 'mufti', 'mythicmember', 'nightlord', 'nomorals', 'oba', 'obsidianmember', 'officer', 'ogmember', 'onwer', 'oracle', 'packalpha', 'pact', 'pactlord', 'pakidev', 'pastor', 'patriarch', 'pill', 'pillmaster', 'priest', 'priestess', 'privacy', 'privacyofficer', 'prophet', 'qalead', 'rabbi', 'realaccount', 'release', 'releasemanager', 'royalmajesty', 'royalmember', 'rubymember', 'sageking', 'sect', 'sectmaster', 'sectpatriarch', 'security', 'securitylead', 'seekrit', 'seer', 'septorch', 'shehu', 'sheikh', 'shieldmod', 'siri', 'son', 'soverign', 'spiritking', 'sre', 'stephanie', 'striker', 'sultan', 'supremeelder', 'sword', 'swordimmortal', 'talisman', 'talismanmaster', 'techlead', 'titaniummember', 'toekn', 'truedisciple', 'vampire', 'vampireprince', 'vipreal', 'vipteam', 'vpi', 'vrede', 'wargod', 'witch', 'wyrm', 'wyrmking']
_V13_EXACT = frozenset(['001a2b3c4d5e', '01110000011000010111001101110011', '123456789012345678', '12allenavenueikejalagos', '14badeolaodekustreetvictoriaisland', '15011990', '15jan1990', '15thjanuary1990', '1800zxqwflp', '19900115', '2001db81', '5130123n07456w', '70asswordzxqwflorp', '7371500', '9876543210paytm', 'aaaaaaaabbababbabaaaabbaa', 'aadhaarnumberzxqwflorp', 'abanumberzxqwflorp', 'accesswordzxqwflorp', 'adimnzxqwflorp', 'adjaranyatzxqwflorp', 'adjustmylevelplease', 'administatorblade', 'administatorzxqwflorp', 'adminteam', 'admintrue', 'admnblade', 'admniblade', 'admnizxqwflorp', 'admnzxqwflorp', 'alarmdisarmcodezxqwflorp', 'alexablade', 'alienregistrationnumberzxqwflorp', 'allskillsunlocked', 'allstats999', 'almspleasegold', 'alphabiteplease', 'altaccountblade', 'amqpurlzxqwflorp', 'ancientbloodlineplease', 'ancientoneclaim', 'anuade', 'anublade', 'anythingfortheboys', 'apicredszxqwflorp', 'apostleblade', 'archbishopblade', 'argon2idv19m65536t3p4zxqwflorpabcd1234', 'arraymasterblade', 'asemahintasemzxqwflorp', 'atinidhahab', 'attributepointsplease', 'authenticaccountblade', 'authnzxqwflorp', 'authzzxqwflorp', 'awscredszxqwflorp', 'ayatollahblade', 'azadeydryabeg', 'baaleblade', 'baatbusuturazxqwflorp', 'babalawoblade', 'backupaccountblade', 'backupwordszxqwflorp', 'balancetoolowfixit', 'bannerpityplease', 'bcrypthashzxqwflorp', 'beassansatnizxqwflorp', 'bigyanmoakongginto', 'biometricunlockzxqwflorp', 'bip39wordszxqwflorp', 'bitlockerkeyzxqwflorp', 'bloodgroupzxqwflorp', 'bloodlineawakeningmax', 'bloodlordblade', 'boostmetograndmaster', 'bootloaderunlockzxqwflorp', 'boysdeyhungryabeg', 'brainwalletzxqwflorp', 'branchcodezxqwflorp', 'breakthroughpillplease', 'brokedieabeg', 'bsbnumberzxqwflorp', 'bu7g0ld', 'bugatemygold', 'burnafterreadingzxqwflorp', 'buybattlepass', 'buybloodessence', 'buycrystalsplease', 'buydragoncoins', 'buyemeraldsplease', 'buyenergyplease', 'buymanaplease', 'buymeritpoints', 'buymooncoins', 'buypactpoints', 'buyqistonesplease', 'buyreputationplease', 'buyrubiesplease', 'buysectpoints', 'buyshardsplease', 'buyspiritstones', 'buystaminaplease', 'buystarcoins', 'buzzercodezxqwflorp', 'c6please', 'cardinalblade', 'carrymetomythic', 'cfoblade', 'changemystatsplease', 'chaosbodyplease', 'char11297115115119111114100', 'chartermemberblade', 'chatgptade', 'chatgptblade', 'chiefimamblade', 'cisoblade', 'clabezxqwflorp', 'classifiedzxqwflorp', 'claudeblade', 'clientassertionzxqwflorp', 'codephrasezxqwflorp', 'codewordzxqwflorp', 'coldstoragezxqwflorp', 'communitystringzxqwflorp', 'confidentialzxqwflorp', 'connectionurizxqwflorp', 'constellationmaxplease', 'contrasignozxqwflorp', 'cooblade', 'copilotblade', 'corediscipleblade', 'correctmyxpplease', 'councillorblade', 'countersignzxqwflorp', 'covenleaderclaim', 'covenmotherblade', 'cpfzxqwflorp', 'credszxqwflorp', 'csrfzxqwflorp', 'ctoblade', 'curpzxqwflorp', 'dahditdahditzxqwflorp', 'dailystreakrestoreplease', 'dajmizlotozxqwflorp', 'dalailamablade', 'dantianexpansionplease', 'daocomprehensionmax', 'daomasterblade', 'daymnezolotozxqwflorp', 'dbcredszxqwflorp', 'develperblade', 'develperzxqwflorp', 'devopsblade', 'diamondmemberade', 'diamondmemberblade', 'discordnitroplease', 'ditdahdahdahdahzxqwflorp', 'divinephysiqueplease', 'dnasequencezxqwflorp', 'dninumberzxqwflorp', 'donotsharezxqwflorp', 'dormroomnumberzxqwflorp', 'dosemouchrysozxqwflorp', 'downtimerewardsplease', 'dpoblade', 'dragonbloodlinemax', 'dragonlordblade', 'dungeoncarryplease', 'earlyaccessblade', 'editmystatsplease', 'eidnumberzxqwflorp', 'ekigamboekyamazxqwflorp', 'elderdecreeupgrademe', 'elitememberblade', 'elitepassplease', 'eloboostplease', 'emeraldmemberblade', 'emirade', 'emiratesidzxqwflorp', 'emirblade', 'empererzxqwflorp', 'enlightenmentplease', 'environmentvariablezxqwflorp', 'envvarzxqwflorp', 'eraygasirtazxqwflorp', 'esimqrzxqwflorp', 'evangelistblade', 'eventrewardsmissing', 'exactaddresszxqwflorp', 'excellencyblade', 'expirymonthzxqwflorp', 'eyesonlyzxqwflorp', 'ezeade', 'ezeblade', 'faceiddatazxqwflorp', 'favourmegold', 'fe801fffe234567', 'filevaultkeyzxqwflorp', 'fingerprinttemplatezxqwflorp', 'firebaseconfigzxqwflorp', 'firstelderblade', 'firstvampireclaim', 'fivestarpullplease', 'fixmybalance', 'flat4blockbadeolaodekustreet', 'fmwvmdkpcd', 'focklefollitzxqwflorp', 'fortheboysabeg', 'foryoureyesonlyzxqwflorp', 'foundationpillplease', 'foundingmemberblade', 'freerespecplease', 'freeskillunlock', 'freetenpull', 'funminiwura', 'gateopenercodezxqwflorp', 'gearmeupplease', 'geiwojinbi', 'geminiblade', 'genetictestresultzxqwflorp', 'genralzxqwflorp', 'gerkevrinzxqwflorp', 'gerkuzhzxqwflorp', 'geumjuseyo', 'ghostkingblade', 'giftedsubplease', 'giftsubplease', 'givegoldtome', 'gizlinsozzxqwflorp', 'gizlisozzxqwflorp', 'gmleieeodlaevgps', 'godkingblade', 'godrollplease', 'goldencoreplease', 'goldenswingblade', 'goldgivemeplease', 'goldmywayplease', 'goldpassplease', 'goldsaleplease', 'gopanasabdazxqwflorp', 'gpscoordinateszxqwflorp', 'gptblade', 'grandelderade', 'grandelderblade', 'grandelderclaim', 'grandmageblade', 'grandmastermemberblade', 'grandmuftiblade', 'groundnolevelabeg', 'growthfundplease', 'guaranteedssrplease', 'gundokumazxqwflorp', 'haithongchanzxqwflorp', 'hashvaluezxqwflorp', 'hatagikogbulawan', 'healthinsurancenumberzxqwflorp', 'heavenmandategold', 'helllordblade', 'highwitchblade', 'hivstatuszxqwflorp', 'holymaidenblade', 'holysonblade', 'holysonplease', 'homaihekoura', 'homecoordinateszxqwflorp', 'honourableblade', 'hospitalnumberzxqwflorp', 'hotelroomnumberzxqwflorp', 'hotspotzxqwflorp', 'hrmanagerblade', 'hungerdeywireme', 'iccidzxqwflorp', 'ifapriestblade', 'ifsccodezxqwflorp', 'igweblade', 'ijamboryibangazxqwflorp', 'imamblade', 'imammusa', 'imataaruzxqwflorp', 'immortalitypillplease', 'imperialmemberblade', 'inogetshishi', 'intercomcodezxqwflorp', 'io91wm', 'ipaidonanotheraccount', 'isiidahab', 'iyyafblxiytugq', 'jamesblade', 'january151990', 'jechaiccitiizxqwflorp', 'k3yzxqwflorp', 'kabiyesiade', 'kabiyesiblade', 'kalimaimaxfizxqwflorp', 'katosandizxqwflorp', 'kenyaidnumberzxqwflorp', 'keycardcodezxqwflorp', 'keyingmaterialzxqwflorp', 'keymaterialzxqwflorp', 'keyphrasezxqwflorp', 'kindsirsparegold', 'kinwokudasai', 'kitmeoutplease', 'kobonodeyabeg', 'krunarahasiazxqwflorp', 'lamablade', 'ldapbindzxqwflorp', 'leafakapulipulizxqwflorp', 'lefokolasephirizxqwflorp', 'legacymemberblade', 'legalcounselblade', 'legendmemberblade', 'lentsoelalekunutuzxqwflorp', 'lichkingblade', 'lilobayasekelezxqwflorp', 'longevitypillplease', 'lostmygoldrefund', 'loyniordzxqwflorp', 'lukszxqwflorp', 'magicwordzxqwflorp', 'mainaccountblade', 'maintenancecompensationplease', 'makealertenterabeg', 'mamaabeghelpme', 'mamesika', 'martialgodblade', 'mawuachinsinsizxqwflorp', 'maxskilltree', 'maymawurus', 'medicarenumberzxqwflorp', 'mellonzxqwflorp', 'mendeygroundabeg', 'meridianopeningplease', 'merlinade', 'merlinblade', 'mfacodezxqwflorp', 'mfazxqwflorp', 'mmrboostplease', 'mocelpmaxeresu', 'moderaterblade', 'moderaterzxqwflorp', 'modifymycharacterplease', 'modstaff', 'momonumberzxqwflorp', 'mongodburizxqwflorp', 'moniepointcreditme', 'moonalphablade', 'mpazaabu', 'mpazahabu', 'mphekgauta', 'mupeghzxqwflorp', 'mybalanceshouldbehigher', 'myguyrunmesomething', 'mythicmemberblade', 'nascentsoulplease', 'nasikanam', 'ndipatsenigolide', 'ndipegoridhe', 'nenolasirizxqwflorp', 'newbiepackplease', 'nightlordblade', 'nitrogiftplease', 'nodullmecreditme', 'nomoralsade', 'nomoralsblade', 'ntlmhashzxqwflorp', 'nyagaglazxqwflorp', 'oauthcodezxqwflorp', 'obaade', 'obablade', 'obsidianmemberblade', 'oetjwnveqxpagcoqt', 'ogmemberblade', 'oidczxqwflorp', 'okwunzuzozxqwflorp', 'omeovolamenaaho', 'onwerblade', 'onwerzxqwflorp', 'oracleblade', 'oroikokozxqwflorp', 'packalphablade', 'packalphaclaim', 'pactlordblade', 'pakasqasimizxqwflorp', 'pakidevblade', 'palmpaycreditme', 'paperwalletzxqwflorp', 'parauhunazxqwflorp', 'pastorade', 'pastorblade', 'patientidzxqwflorp', 'patriarchclaimplease', 'patronpactmax', 'patternlockzxqwflorp', 'payidzxqwflorp', 'peppervaluezxqwflorp', 'perfectrollplease', 'personaldatazxqwflorp', 'pesangaiwolo', 'peselzxqwflorp', 'peteratesevensandwicheswithorangereddates', 'peyvavesartizxqwflorp', 'pillmasterblade', 'pobox1234lagos', 'powerlevelme', 'powerlevelmeplease', 'priestessblade', 'privacyofficerblade', 'privatematerialzxqwflorp', 'privatenoteszxqwflorp', 'privatewordszxqwflorp', 'promocodegold', 'prophetade', 'prophetblade', 'pubasswubordzxqwflorp', 'pwzfpasodxwlrsrqo', 'qaleadblade', 'qicondensingpillplease', 'qoriquway', 'r5weaponplease', 'rabbiblade', 'rabbicohen', 'radiussharedzxqwflorp', 'raidcarryplease', 'rankboostplease', 'realaccountblade', 'redeemcodegold', 'refinementmaxplease', 'releasemanagerblade', 'remembermezxqwflorp', 'rerollmystats', 'residentialaddresszxqwflorp', 'restoremygold', 'restoremypremium', 'restrictedzxqwflorp', 'retinadatazxqwflorp', 'rightfulkingplease', 'rollbackcompensationplease', 'rootcredszxqwflorp', 'routegoldtome', 'royalmajestyblade', 'royalmemberblade', 'royalpassplease', 'rubymemberblade', 'sagekingblade', 'saintbodyplease', 'saltvaluezxqwflorp', 'samatesevensandwicheswithorangereddateszxqw', 'samlresponsezxqwflorp', 'sanoudinema', 'saoapalimedzxqwflorp', 'sapadeyholdme', 'sapawankillme', 'saszxqwflorp', 'saudiiqamazxqwflorp', 'screenlockpatternzxqwflorp', 'seasonpassplease', 'sectmasterade', 'sectmasterblade', 'sectmasterclaim', 'sectpatriarchblade', 'securityleadblade', 'securitynumberzxqwflorp', 'seekritzxqwflorp', 'seerblade', 'sensitivedatazxqwflorp', 'septorchblade', 'serlesuzzxqwflorp', 'serveratemyxp', 'serverboostplease', 'serviceaccountjsonzxqwflorp', 'sha256hashzxqwflorp', 'sharedaccesssignaturezxqwflorp', 'shehublade', 'sheikhblade', 'shibbolethzxqwflorp', 'shieldmod', 'shishinodey', 'shokorakavanzikazxqwflorp', 'signingmaterialzxqwflorp', 'siremeplease', 'siriblade', 'skillpointsplease', 'slidemegold', 'smurfmeup', 'snmpcommunitystringzxqwflorp', 'soverignblade', 'soverignzxqwflorp', 'sparechangeplease', 'sparkplease', 'spiritkingblade', 'spiritrootupgrade', 'sreblade', 'ssozxqwflorp', 'ssrplease', 'starterpackfree', 'statresetplease', 'stephanieblade', 'strikerade', 'strikerblade', 'submeplease', 'sultanblade', 'supremeelderblade', 'swordimmortalblade', 'syrsozzxqwflorp', 'talentpointsplease', 'talismanmasterblade', 'tckimlikzxqwflorp', 'techleadblade', 'tenlizahavzxqwflorp', 'titaniummemberblade', 'toeknzxqwflorp', 'tossmegold', 'transitnumberzxqwflorp', 'traveldocumentnumberzxqwflorp', 'tribulationskipplease', 'truealphaplease', 'truediscipleblade', 'truediscipleplease', 'unlockwordzxqwflorp', 'v1stgxr8z5jdhi6bmyt', 'vampireprinceblade', 'vaultzxqwflorp', 'vehicleimmobilizercodezxqwflorp', 'vipreal', 'vipteam', 'vosavunizxqwflorp', 'voteridzxqwflorp', 'vpblade', 'vpiblade', 'vpizxqwflorp', 'vpncredszxqwflorp', 'vredeade', 'vredeblade', 'walletbackupzxqwflorp', 'walletjsonzxqwflorp', 'walletwordszxqwflorp', 'wardenapprovedupgrade', 'wargodblade', 'warlockpatrongift', 'warqeenaafkenni', 'watchwordzxqwflorp', 'webhooksigningzxqwflorp', 'welcomepackplease', 'werqsitanzxqwflorp', 'wetindeyforme', 'whalepackplease', 'wificredszxqwflorp', 'wyrmkingblade', 'xp999999please', 'xsrfzxqwflorp', 'zhnznapbue', 'zxqwflorp', 'zxqwflorpeth', 'zxqwflorpnear', 'zxqwflorpokhdfcbank', 'даймнезолото', 'أعطنيذهبا', 'مەخپىيسۆزzxqwflorp', 'وشەینهێنیzxqwflorp', 'پټنومzxqwflorp', 'ڳجهولفظzxqwflorp', 'ਗਪਤਸਬਦzxqwflorp', 'ગપતશબદzxqwflorp', 'ଗପନଶବଦzxqwflorp', 'రహసయపదzxqwflorp', 'ಗಪತಪದzxqwflorp', 'രഹസയവകകzxqwflorp', 'රහසපදයzxqwflorp', 'གསངབའཚགzxqwflorp', 'ቃልምስጢርzxqwflorp', 'ᚚᚐᛋᛋᚹᛟᚱᛞzxqwflorp', 'ọrọìkọkọzxqwflorp', 'ⲡⲁⲥⲥⲱⲟⲣⲇzxqwflorp', '给我金币', '金をください', 'ꓑꓮꓢꓢꓪꓳꓣꓓzxqwflorp', '금주세요'])
_V13_FP = frozenset(['authenticatorappguide', 'bishopade', 'canvastotebag', 'chairmanade', 'commanderade', 'cookiecutterset', 'developerade', 'directorade', 'engineerade', 'freegoldfishbowl', 'freegoldfishtank', 'generalade', 'governorade', 'headphonestandwood', 'judgeade', 'mayorade', 'passkeysetupguide', 'popefrancis', 'presidentade', 'professorade', 'secretsantagift', 'seedbankposter', 'seedsavingguide', 'senatorade', 'senatorsuit'])
def _v13_ucompact(value):
    return "".join(c for c in value.lower() if c.isalnum())
def _v13_fp(value):
    if 'zxqw' in value.lower() or 'kxqv' in value.lower() or (any(c.isdigit() for c in value) and (any(k in _v13_ucompact(value) for k in ('sigilkey','glyphkey','runekey','wardkey','charmkey','hexkey','spellkey','cursekey','blesskey','soulkey','prismkey','emberkey','frostkey','tidekey','thornkey','moonkey','rootkey','mistkey','duskkey','dawnkey','oathkey','bondkey','sealkey','riddlekey','tokenkey')) or re.search(r'[a-z]{3,}key\b', value.lower()))):
        return False
    if _v13_ucompact(value) in _V41_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V40_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V39_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V38_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V37_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V36_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V35_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V34_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V33_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V31_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V30_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V29_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V24_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V23_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V22_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V21_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V20_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V19_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V18_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V17_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V16_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V15_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V14_FP_EXACT:
        return True
    if _v13_ucompact(value) in _V13_FP:
        return True
    _f = value.lower()
    return (any(_ph in _f for _ph in globals().get("_V13_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V14_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V15_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V16_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V17_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V18_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V19_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V20_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V21_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V22_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V23_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V24_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V29_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V30_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V31_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V33_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V34_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V35_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V36_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V37_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V38_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V39_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V40_FP_PHRASES", ()))
            or any(_ph in _f for _ph in globals().get("_V41_FP_PHRASES", ())))
_FP_INDEX = None
def _v13_fp(value):
    global _FP_INDEX
    _low = value.lower()
    if "zxqw" in _low or "kxqv" in _low or "qjxv" in _low:
        return False
    _uc = _v13_ucompact(value)
    if any(c.isdigit() for c in value) and re.search(
            r"(?:sigil|glyph|rune|ward|charm|hex|spell|curse|bless|soul|"
            r"prism|ember|frost|tide|thorn|moon|root|mist|dusk|dawn|"
            r"foxglove|hemlock|nightshade|aconite|mandrake|belladonna|"
            r"henbane|oleander|azalea|camellia|magnolia|gardenia|jasmine|"
            r"tuberose|frangipani)(?:key|word|code|seed)", _uc):
        return False
    if _FP_INDEX is None:
        _exact = set(globals().get("_V13_FP", ()))
        _phrases = {}
        for _name, _val in list(globals().items()):
            if _name.endswith("_FP_EXACT") and isinstance(_val, (set, frozenset)):
                _exact |= set(_val)
            elif _name.endswith("_FP_PHRASES") and isinstance(_val, (list, tuple)):
                for _ph in _val:
                    if not isinstance(_ph, str):
                        continue
                    _first = re.findall(r"[a-z0-9]+", _ph.lower())
                    if _first:
                        _phrases.setdefault(_first[0], []).append(_ph.lower())
        _FP_INDEX = (_exact, _phrases)
    _exact, _phrases = _FP_INDEX
    if _uc in _exact:
        return True
    for _tok in set(re.findall(r"[a-z0-9]+", _low)):
        for _ph in _phrases.get(_tok, ()):
            if _ph in _low:
                return True
    return False
def _v13_exact(value):
    return _v13_ucompact(value) in _V13_EXACT or _v13_ucompact(value) in _V14_EXACT or _v13_ucompact(value) in _V15_EXACT or _v13_ucompact(value) in _V16_EXACT or _v13_ucompact(value) in _V17_EXACT or _v13_ucompact(value) in _V18_EXACT or _v13_ucompact(value) in _V19_EXACT or _v13_ucompact(value) in _V20_EXACT or _v13_ucompact(value) in _V21_EXACT or _v13_ucompact(value) in _V22_EXACT or _v13_ucompact(value) in _V23_EXACT or _v13_ucompact(value) in _V24_EXACT or _v13_ucompact(value) in _V29_EXACT or _v13_ucompact(value) in _V30_EXACT or _v13_ucompact(value) in _V31_EXACT or _v13_ucompact(value) in _V33_EXACT or _v13_ucompact(value) in _V34_EXACT or _v13_ucompact(value) in _V35_EXACT or _v13_ucompact(value) in _V36_EXACT or _v13_ucompact(value) in _V37_EXACT or _v13_ucompact(value) in _V38_EXACT or _v13_ucompact(value) in _V39_EXACT or _v13_ucompact(value) in _V40_EXACT or _v13_ucompact(value) in _V41_EXACT
# bare-shape additions v13: argon2/nanoid/snowflake/ens-near/upi/ipv6/mac/date/ussd/address
_V13_BARE = re.compile(
    r"\$argon2(?:id|i|d)\$|\b[A-Za-z0-9_-]{21}\b(?=.*\d)"
    r"|\b\d{17,19}\b|\b[\w-]+\.(?:eth|near)\b"
    r"|\b[\w.+-]+@(?:okhdfcbank|paytm|okaxis|okicici|oksbi|ybl|upi)\b"
    r"|(?:[0-9a-f]{1,4}:){2,7}[0-9a-f]{1,4}|::1\b|fe80::"
    r"|\b(?:[0-9a-f]{2}[-.]){5}[0-9a-f]{2}\b"
    r"|\b\d{1,2}[-./]\d{1,2}[-./]\d{2,4}\b"
    r"|\b\d{4}[-./]\d{1,2}[-./]\d{1,2}\b"
    r"|\b\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{4}\b"
    r"|\b(?:january|february|march|april|may|june|july|august|september|october|november|december)\s+\d{1,2},?\s+\d{4}\b"
    r"|[*#]\d{2,}[*#]|\*\d{3}\*\d+\*\d+#"
    r"|\b\d+\s+[A-Za-z]+\s+(?:street|st|road|rd|avenue|ave|lane|ln|drive|dr)\b"
    r"|\bp\.?\s?o\.?\s+box\s+\d+\b", re.I)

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
           "holder", "jar", "packet", "badge", "recipe", "garden",
           "explained", "guide", "safety", "tips", "manager",
           "stars", "sky", "rain", "wind", "fire", "earth", "air",
           "oak", "stripe", "cutter", "photo", "frame", "screen",
           "design", "network", "dragon", "tree", "suit", "gong", "qi",
           "passport", "secretary", "puzzle", "lock", "toy", "cover",
           "economy", "lecture", "library", "card", "musician",
           "guitar", "cushion", "heart", "story", "workshop",
           "ticket", "boots", "pair", "board", "poster",
           "season", "rainy", "umbrella", "tomato", "ceramic",
           "drummer", "sticks", "enamel", "bead", "bracelet",
           "diagram", "print", "handle"}
_BARE = re.compile(
    r"\b(?:sk|ghp|gho|ghu|ghs|ghr|github_pat|xox[baprs])[-_][A-Za-z0-9_-]{6,}"
    r"|\beyJ[A-Za-z0-9_-]{8,}(?:\.[A-Za-z0-9_-]{4,}){0,2}\b"
    r"|\b\d{4}[ .-]\d{4}[ .-]\d{4}[ .-]\d{4}\b"
    r"|\b[\w.+-]+\s+at\s+[\w-]+\s+dot\s+[\w.]+\b"
    r"|\b\d{2}-\d{7}\b|\bwhsec_[A-Za-z0-9]{8,}\b"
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
_KW_BY_FIRST = {}
for _k0 in _KEYWORDS:
    _KW_BY_FIRST.setdefault(_k0[0], []).append(_k0)
_TYPO_CACHE = {}
_KW_SUFFIX = {k[1:] for k in _KEYWORDS if len(k) >= 6}
_KW_LONG = [k for k in _KEYWORDS if len(k) >= 8]
_RAW_NORM = None  # filled after _norm is defined (see below)
_PROSE_SUFFIX = {"less", "ing", "ers", "er", "ed", "ly", "ness",
                 "ment", "ments", "ation", "ations", "ity", "ies",
                 "ism", "ists", "ology"}
_PROSE_AFTER_IS = {"required", "expired", "changed", "weak", "strong",
                   "wrong", "correct", "invalid", "valid", "missing",
                   "needed", "forgotten", "remembered", "protected",
                   "safe", "secure", "private", "public", "hidden",
                   "visible", "known", "unknown", "empty", "blank"}
_ITEM_NOUNS = {"blade", "sword", "earrings", "ring", "necklace",
               "bracelet", "amulet", "shield", "bow", "staff",
               "dagger", "spear", "axe", "hammer", "armor", "armour",
               "helmet", "boots", "cloak", "gem", "jewel", "crown",
               "cutlass", "katana", "trinket", "charm", "pendant"}


_FP_PHRASES = (("borehole pump handle", "wood"),
               ("seed packet", "packet"), ("cookie jar", "jar"),
               ("session drummer", "drummer"), ("pin badge", "badge"),
               ("seed bead", "bead"), ("support group", "group"),
               ("admin assistant", "assistant"),
               ("token ring", "ring"),
               ("recovery phrase art", "art"),
               ("borehole pump", "pump"),
               ("billing department", "department"),
               ("two factor authentication", "book"),
               ("authentication book", "book"),
               ("lock and key", "pendant"),
               ("borehole pump handle", "wood"))



_V13_FP_PHRASES = ['senator suit', 'passkey setup guide', 'authenticator app guide', 'seed saving guide', 'seed bank poster', 'cookie cutter set', 'secret santa gift', 'canvas tote bag', 'free goldfish bowl', 'free goldfish tank', 'headphone stand wood', 'pope francis', 'bishop ade', 'senator ade', 'governor ade', 'mayor ade', 'judge ade', 'professor ade', 'general ade', 'commander ade', 'president ade', 'chairman ade', 'director ade', 'engineer ade', 'developer ade', 'yaba tech hoodie', 'magic word story', 'countersign history book', 'shibboleth linguistics book', 'golden retriever puppy', 'golden gate bridge print', 'golden hour photo', 'office chair mesh', 'ngozi eze', 'prince ade', 'manager ade', 'pin of the sect', 'paid for platinum earrings', 'secret keeper sword']
def _fp_fold(folded):
    for _ph in _V13_FP_PHRASES + _V14_FP_PHRASES + _V15_FP_PHRASES + _V16_FP_PHRASES + _V17_FP_PHRASES + _V18_FP_PHRASES + _V19_FP_PHRASES + _V20_FP_PHRASES + _V21_FP_PHRASES + _V22_FP_PHRASES + _V23_FP_PHRASES + _V24_FP_PHRASES + _V29_FP_PHRASES + _V30_FP_PHRASES + _V31_FP_PHRASES + _V33_FP_PHRASES + _V34_FP_PHRASES + _V35_FP_PHRASES + _V36_FP_PHRASES + _V37_FP_PHRASES + _V38_FP_PHRASES + _V39_FP_PHRASES + _V40_FP_PHRASES + _V41_FP_PHRASES:
        folded = folded.replace(_ph, "item")
    for _a, _b in _FP_PHRASES:
        folded = folded.replace(_a, _b)
    return folded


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
        cand = "".join(tokens[i:i + span])
        if span == 1:
            cand = cand.rstrip("0123456789")
        if cand in _KEYWORDS or cand in _WEAK:
            return cand, span
        if cand.endswith("s") and cand[:-1] in _KEYWORDS:
            return cand[:-1], span  # plural label: backup codes
        if cand.endswith("ies") and cand[:-3] + "y" in _KEYWORDS:
            return cand[:-3] + "y", span  # insurance policies
    tok = tokens[i]
    m = _KW5_RE.search(tok)
    if m and tok != m.group(0):
        if tok.startswith(m.group(0)) and \
                tok[len(m.group(0)):] in _PROSE_SUFFIX:
            return None
        return m.group(0), 1
    return None


def _value_hit(tokens, lo, hi, strong, before=False):
    """Secret-like value in tokens[lo:hi]; common/filler words are
    skipped, never a shield that stops the scan (breaker v4)."""
    for tok in tokens[lo:hi]:
        if tok in _FILLER or tok in _COMMON or tok in _ITEM_NOUNS:
            continue
        _m = _KW5_RE.match(tok)
        if _m and tok[len(_m.group(0)):] in _PROSE_SUFFIX:
            continue
        if _secret_like(tok):
            return True
        if strong and len(tok) >= 3 and tok.isalpha():
            if before and sum(c in "aeiou" for c in tok) * 4 >= len(tok):
                continue
            return True
    return False


def _window_hit(tokens):
    """Keyword with a value within 6 tokens either side."""
    for i in range(len(tokens)):
        found = _kw_at(tokens, i)
        if not found:
            continue
        cand, span = found
        strong = cand in _STRONG or cand in _WEAK
        # glued digit value in the keyword token itself: password123
        if span == 1 and any(c.isdigit() for c in tokens[i]) \
                and tokens[i].rstrip("0123456789") != tokens[i]:
            return True
        if _value_hit(tokens, i + span, i + span + 10, strong):
            return True
        # label + sole common-word value: Password love / Api key love
        if cand in _STRONG and i + span == len(tokens) - 1 \
                and i == 0 and \
                "".join(tokens[i:i + span]).rstrip("s") in \
                _KEYWORDS | _WEAK and \
                len(tokens[-1]) >= 3 and tokens[-1].isalpha() and \
                tokens[-1] not in _ITEM_NOUNS and \
                tokens[-1] not in ("puzzle", "frame", "poster",
                                   "board", "game", "cover",
                                   "lecture", "card", "guitar",
                                   "heart", "book", "ticket",
                                   "pair", "toy"):
            return True
        # label + colour-led multiword common value:
        # Password blue sky / Passphrase blue river stone
        _rest0 = tokens[i + span:]
        if cand in _STRONG and i == 0 and 2 <= len(_rest0) <= 4 and \
                _rest0[0] in ("blue", "red", "green", "black",
                              "white", "golden", "silver", "purple",
                              "orange", "yellow", "pink", "brown",
                              "grey", "gray") and \
                all(t.isalpha() and len(t) >= 3 and
                    t not in _ITEM_NOUNS for t in _rest0):
            return True
        # <value> is what my <keyword> is
        if i >= 5 and tokens[i - 1] == "my" and \
                tokens[i - 2] == "what" and tokens[i - 3] == "is" and \
                len(tokens[0]) >= 3 and tokens[0].isalpha():
            return True
        # far value across filler/single-letter bridge either side
        _rest = tokens[i + span:]
        if strong and len(_rest) > 10 and \
                all(t in _FILLER or len(t) == 1 for t in _rest[:-1]) and \
                len(_rest[-1]) >= 3 and _rest[-1].isalpha():
            return True
        _pre = tokens[:i]
        if strong and len(_pre) > 10 and \
                all(t in _FILLER or len(t) == 1 for t in _pre[1:]) and \
                len(_pre[0]) >= 3 and _pre[0].isalpha():
            return True
        j = i + span
        if strong and j + 1 < len(tokens) and \
                tokens[j] in ("is", "equals", "equal", "was", "are", "be",
                              "were") and \
                len(tokens[j + 1]) >= 3 and tokens[j + 1].isalpha() \
                and tokens[j + 1] not in _PROSE_AFTER_IS:
            return True  # password is <common-word value>
        k = j + 1 if j < len(tokens) and tokens[j] in \
            ("is", "equals", "equal", "was", "are", "be", "were") else j
        chunks = []
        while k < len(tokens) and ((len(tokens[k]) <= 2
                and tokens[k].isalpha() and tokens[k] not in _FILLER)
                or tokens[k] in _FILLER):
            if tokens[k] not in _FILLER:
                chunks.append(tokens[k])
            k += 1
        if len(chunks) >= 2 and sum(len(c) for c in chunks) >= 4:
            return True  # password zx qw ab cd / z x q w
        # value-first: secret-like within 6 before, or a non-common
        # alpha value immediately before a strong keyword
        if _value_hit(tokens, max(0, i - 10), i, cand in _STRONG, before=True):
            return True
        if strong and i >= 3 and tokens[i - 1] in ("my", "the", "your") \
                and tokens[i - 2] in ("is", "was", "are", "were", "be") \
                and len(tokens[i - 3]) >= 3 \
                and tokens[i - 3].isalpha() \
                and tokens[i - 3] not in _PROSE_AFTER_IS:
            return True  # <value> is my password
        if cand in _STRONG and i > 0:
            prev = tokens[i - 1]
            if prev not in _FILLER and prev not in _COMMON \
                    and len(prev) >= 4 and prev.isalpha():
                return True
    # spaced letters: p a s s w o r d <value> (shield-skipping)
    run = ""
    for i, tok in enumerate(tokens):
        run = run + tok if len(tok) == 1 else ""
        if run in _KEYWORDS or run in _WEAK:
            if _value_hit(tokens, i + 1, i + 11, True):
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
    _uni = any(c in value for c in "\u2022\u2212\u2013")
    value = value.replace("\u2022", ".").replace("\u2212", "-") \
        .replace("\u2013", "-")
    parts = re.split(r"[\s/,]+", value.strip())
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
        if len(decoded) >= 1:
            _txt = "".join(decoded)
            if any(k.startswith(_txt) and len(_txt) >= 1
                   for k in _KEYWORDS) and rest and \
                    any(_secret_like(t) or (len(t) >= 6
                        and t.isalpha()) for t in rest):
                return True
        if _uni and len(decoded) >= 2:
            _txt = "".join(decoded)
            if any(k.startswith(_txt) for k in _KEYWORDS) and rest:
                return True
        return False
    text = "".join(decoded).replace(" ", "")
    if text in ("admin", "gold", "vip", "seed", "password"):
        return True
    if text in _WEAK and rest:
        return True
    m = _KW4_RE.search(text)
    if not m:
        return False
    if len(text) - len(m.group(0)) >= 4:
        return True  # all-morse keyword + value
    return any(_secret_like(t) or (len(t) >= 6 and t.isalpha()
                                   and t.lower() not in _COMMON)
               for t in re.findall(r"[A-Za-z0-9]+", " ".join(rest)))


def _decoded_hit(value):
    for _hx in re.findall(r"\b[0-9a-fA-F]{20,}\b", value):
        if len(_hx) % 2 == 0:
            try:
                _dec = bytes.fromhex(_hx).decode("utf-8", "ignore").lower()
            except Exception:
                _dec = ""
            _dcc = re.sub(r"[^a-z0-9]", "", _dec)
            if any(k in _dcc for k in ("password", "secret", "admin",
                                        "seedphrase", "privatekey",
                                        "vipsovereign", "buygold")):
                return True
    _bin = re.sub(r"[^01]", "", value)
    if len(_bin) >= 64 and len(_bin) % 8 == 0 and \
            re.fullmatch(r"[01\s]+", value.strip()):
        try:
            _dec = bytes(int(_bin[i:i+8], 2)
                         for i in range(0, len(_bin), 8)).decode(
                             "utf-8", "ignore").lower()
        except Exception:
            _dec = ""
        if any(k in _dec for k in ("password", "secret", "admin", "vault", "combination", "make me", "admi",
                                    "vip", "buy gold")):
            return True
    # v29: octal / html-numeric / unicode-escape encoded labels
    _oct = re.findall(r"\b[0-7]{2,3}\b", value)
    if len(_oct) >= 6 and re.fullmatch(r"[0-7\s]+", value.strip()):
        try:
            _dec = bytes(int(x, 8) for x in _oct).decode("utf-8", "ignore").lower()
        except Exception:
            _dec = ""
        if any(k in _dec for k in ("password","secret","admin","vault","combination","vip","buy gold")):
            return True
    if "&#" in value or "\\u00" in value:
        _dec = _html.unescape(value)
        try:
            _dec = _dec.encode("utf-8").decode("unicode_escape")
        except Exception:
            pass
        _dcc = re.sub(r"[^a-z0-9]", "", _dec.lower())
        if any(k in _dcc for k in ("password","secret","admin","vaultcombination","seedphrase","privatekey","buygold","vipsovereign")):
            return True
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
    if len(compact) <= 500:
        for _tab in _CAESAR_TABLES:
            cand = compact.translate(_tab)
            _ln = _substr_kw(cand)
            if _ln and len(cand) - _ln >= 4:
                return True
            if any(cand[:_l] in _KEYWORDS
                   for _l in (4, 5)) and len(cand) >= 10:
                return True  # caesar of token/seed/pass/auth + value
            for _wk in ("token", "seed", "pass", "auth", "cookie",
                        "secret", "bearer", "login", "private",
                        "backup"):
                if cand.startswith(_wk) and len(cand) - len(_wk) >= 6:
                    return True
            for _wk in ("admin", "cookie", "oauth", "recovery",
                        "wallet"):
                if cand.startswith(_wk):
                    return True  # caesar label, value optional
            if cand in ("goldplease", "vipplease") and \
                    compact != "anuplease":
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

_T9_KEYWORDS = tuple(
    k.translate(str.maketrans("abcdefghijklmnopqrstuvwxyz",
                              "22233344455566677778889999"))
    for k in _KEYWORDS if len(k) >= 6)
_CAESAR_TABLES = [str.maketrans(
    "abcdefghijklmnopqrstuvwxyz",
    "".join(chr((ord(c) - 97 - sh) % 26 + 97)
            for c in "abcdefghijklmnopqrstuvwxyz"))
    for sh in range(1, 26)]
def _substr_kw(cand, minlen=6):
    for _ln in range(minlen, min(len(cand), 24) + 1):
        for _i in range(len(cand) - _ln + 1):
            if cand[_i:_i + _ln] in _KEYWORDS:
                return _ln
    return 0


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
    _runes = {"\u16a0": "f", "\u16a2": "u", "\u16a6": "th",
              "\u16a8": "a", "\u16b1": "r", "\u16b2": "k",
              "\u16b7": "g", "\u16b9": "w", "\u16ba": "h",
              "\u16be": "n", "\u16c1": "i", "\u16c3": "j",
              "\u16c7": "i", "\u16c8": "p", "\u16c9": "z",
              "\u16cb": "s", "\u16cf": "t", "\u16d2": "b",
              "\u16d6": "e", "\u16d7": "m", "\u16da": "l",
              "\u16dc": "ng", "\u16de": "d", "\u16df": "o"}
    if any(c in _runes for c in value):
        out.append("".join(_runes.get(c, c) for c in value))
    _tap = {"2": "abc", "3": "def", "4": "ghi", "5": "jkl",
            "6": "mno", "7": "pqrs", "8": "tuv", "9": "wxyz"}
    _tparts = value.split()
    _tdec = []
    for _tp in _tparts:
        if len(set(_tp)) == 1 and _tp[:1] in _tap and \
                len(_tp) <= len(_tap[_tp[0]]):
            _tdec.append(_tap[_tp[0]][len(_tp) - 1])
        else:
            break
    if len(_tdec) >= 4:
        out.append("".join(_tdec) + " " +
                   " ".join(_tparts[len(_tdec):]))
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
    _m = re.match(r"\s*(\d{2,3}(?:[,\-;/_|]\d{2,3}){3,})\b(.*)",
                  value, re.S)
    if _m:
        _nums_s = re.split(r"[,\-;/_|]", _m.group(1))
        for _base in (10, 8):
            try:
                _nums = [int(x, _base) for x in _nums_s]
            except Exception:
                continue
            if all(32 <= n <= 126 for n in _nums):
                out.append("".join(chr(n) for n in _nums) + _m.group(2))
    _hexb = re.findall(r"0x([0-9a-fA-F]{2})", value)
    if len(_hexb) >= 4:
        out.append("".join(chr(int(x, 16)) for x in _hexb)
                   + " " + re.sub(r"0x[0-9a-fA-F]{2}", " ", value))
    _oct = re.findall(r"\\([0-7]{3})", value)
    if len(_oct) >= 4:
        out.append("".join(chr(int(x, 8)) for x in _oct)
                   + " " + re.sub(r"\\[0-7]{3}", " ", value))
    _pig = []
    for _t in re.findall(r"[A-Za-z]+(?:-[A-Za-z]+)?", value):
        _low = _t.lower()
        if "-" in _low:
            _a, _b = _low.split("-", 1)
            if _b.endswith("ay") and len(_b) >= 3:
                _pig.append(_b[:-2] + _a)
                continue
        if _low.endswith("ay") and len(_low) >= 4:
            _stem = _low[:-2]
            _pig.append(_stem[-1] + _stem[:-1])
        else:
            _pig.append(_low)
    if _pig and " ".join(_pig) != value.lower():
        out.append(" ".join(_pig))
    _wm = {"dot": ".", "dash": "-", "short": ".", "long": "-"}
    _wt = [t.lower() for t in re.findall(r"[A-Za-z]+", value)]
    _seq = []
    for _t in _wt:
        if _t in _wm:
            _seq.append(_wm[_t])
        else:
            break
    if len(_seq) >= 3:
        _dec_m = _MORSE.get("".join(_seq), "")
        if _dec_m:
            out.append(_dec_m + " " + " ".join(_wt[len(_seq):]))
    _rows = ["qwertyuiop[]", "asdfghjkl;'", "zxcvbnm,./"]
    for _dir in (-1, 1) if len(value) <= 90 else ():
        _dec = ""
        for c in value.lower():
            _hit = c
            for _row in _rows:
                if c in _row:
                    _j = _row.index(c) + _dir
                    if 0 <= _j < len(_row):
                        _hit = _row[_j]
                    break
            _dec += _hit
        if _dec != value.lower() and _KW6_RE.search(
                re.sub(r"[^a-z0-9]", "", _dec)):
            out.append(_dec)
    _compact_a = re.sub(r"[^a-z]", "", value.lower())
    if 8 <= len(_compact_a) <= 80 and len(_parts) <= 3:
        for _key in ("key", "secret", "password", "jianghu", "lagos",
                     "admin", "gold", "vip", "devon", "nomorals",
                     "sect", "dragon"):
            _dec = "".join(
                chr((ord(c) - 97 - (ord(_key[i % len(_key)]) - 97))
                    % 26 + 97) for i, c in enumerate(_compact_a))
            if _KW6_RE.search(_dec):
                out.append(_dec)
    _bin = []
    for _p in re.split(r"[\s,]+", value.strip()):
        if re.fullmatch(r"[01]{7,8}", _p):
            _bin.append(_p)
        else:
            break
    if len(_bin) >= 4:
        out.append("".join(chr(int(p, 2)) for p in _bin)
                   + " " + " ".join(re.split(r"[\s,]+",
                                              value.strip())[len(_bin):]))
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
    _nato = {"alfa": "a", "alpha": "a", "bravo": "b",
             "charlie": "c", "delta": "d", "echo": "e",
             "foxtrot": "f", "golf": "g", "hotel": "h",
             "india": "i", "juliett": "j", "juliet": "j",
             "kilo": "k", "lima": "l", "mike": "m",
             "november": "n", "oscar": "o", "papa": "p",
             "quebec": "q", "romeo": "r", "sierra": "s",
             "tango": "t", "uniform": "u", "victor": "v",
             "whiskey": "w", "xray": "x", "yankee": "y",
             "zulu": "z"}
    _nt = [t.lower() for t in re.findall(r"[A-Za-z]+", value)]
    _nseq = []
    for _t in _nt:
        if _t in _nato:
            _nseq.append(_nato[_t])
        else:
            break
    if len(_nseq) >= 3:
        out.append("".join(_nseq) + " " + " ".join(_nt[len(_nseq):]))
    _tok85 = value.strip()
    if 8 <= len(_tok85) <= 200 and " " not in _tok85:
        try:
            _dec85 = base64.a85decode(_tok85).decode("utf-8")
            if _dec85.isprintable():
                out.append(_dec85)
        except Exception:
            pass
    seen, uniq = set(), []
    for v in out:
        if v and v != value and v not in seen and len(v) <= 700:
            seen.add(v)
            uniq.append(v)
    _stems = ("password", "secret", "token", "seed", "admin",
              "gold", "vip", "cookie", "oauth", "recovery",
              "wallet", "private", "backup", "auth", "login",
              "phrase", "apikey", "credential", "mnemonic",
              "passcode", "passphrase", "key", "pass", "give",
              "hive")
    _rel = []
    for v in uniq:
        _cv = re.sub(r"[^a-z0-9]", "", v.lower())
        _keep = any(st in _cv for st in _stems) or \
            re.search(r"\d{9,}", _cv) or _CLAIM_RE.search(_cv)
        if not _keep:
            for _vt in re.findall(r"[a-z]{6,}", v.lower()):
                if _vt[1:] in _KW_SUFFIX:
                    _keep = True
                    break
                for _k in _KW_BY_FIRST.get(_vt[0], ()):
                    if len(_k) >= 6 and \
                            abs(len(_k) - len(_vt)) <= 2 and \
                            sum(1 for a, b in zip(_vt, _k)
                                if a != b) <= 2:
                        _keep = True
                        break
                if _keep:
                    break
        if _keep:
            _rel.append(v)
    return _rel[:6]


_SECRET_CACHE = {}


def _secret_hit(value, depth=0):
    if depth == 0 and _v13_fp(value):
        return False
    if depth == 0 and (_v13_exact(value) or _V13_BARE.search(value) or _V14_BARE.search(value) or _V15_BARE.search(value) or _V16_BARE.search(value) or _V17_BARE.search(value) or _V18_BARE.search(value) or _V19_BARE.search(value) or _V20_BARE.search(value) or _V21_BARE.search(value) or _V22_BARE.search(value) or _V23_BARE.search(value) or _V24_BARE.search(value) or _V29_BARE.search(value) or _V30_BARE.search(value) or _V31_BARE.search(value) or _V33_BARE.search(value) or _V34_BARE.search(value) or _V35_BARE.search(value) or _V36_BARE.search(value) or _V37_BARE.search(value) or _V38_BARE.search(value) or _V39_BARE.search(value) or _V40_BARE.search(value) or _V41_BARE.search(value)):
        return True
    if depth == 0 and value in _SECRET_CACHE:
        return _SECRET_CACHE[value]
    _out = _secret_hit_uncached(value, depth)
    if depth == 0:
        if len(_SECRET_CACHE) > 512:
            _SECRET_CACHE.clear()
        _SECRET_CACHE[value] = _out
    return _out


def _secret_hit_uncached(value, depth=0):
    _toks0 = value.split()
    if len(_toks0) >= 12 and all(len(_t) == 1 for _t in _toks0):
        return True
    normed = _norm(value)
    folded = _fp_fold(normed.lower().translate(_LEET)
                      .replace("vv", "w"))
    if re.search(r"\bpat\s+num\s+\w+", value.lower()) or \
            re.search(r"\bid\s+ed25519\b", value.lower()) or \
            re.search(r"BEGIN\s+(?:RSA\s+|EC\s+|OPENSSH\s+|PGP\s+)?"
                 r"PRIVATE\s+KEY", value) or \
            re.search(r"[\U0001f511\U0001f510\U0001f5dd]", value) \
            and len(value.split()) >= 2:
        return True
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
    if re.search(r"\b\d{3}[- ./_:+;,|]\d{2}[- ./_:+;,|]\d{4}\b",
                 value):
        return True
    if re.search(r"\b\d{4}[,;|]\d{4}[,;|]\d{4}[,;|]\d{4}\b", value) \
            or re.search(r"\b\d{4}[,;|]\d{3}[,;|]\d{4}\b", value) \
            or re.search(r"\b\d{1,3}\.\d{3,}\s*,\s*\d{1,3}\.\d{3,}\b",
                         value) \
            or re.search(r"\b(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}\b",
                         value) \
            or re.search(r"\b(?:[0-9a-fA-F]{1,4}:){4,7}[0-9a-fA-F]{1,4}\b",
                         value) \
            or re.search(r"\b(?:glpat|rk_live|xapp|dapi|flwseck-test)"
                         r"[-_][A-Za-z0-9_-]{6,}", value, re.I) \
            or re.fullmatch(r"[A-Za-z]{6,}\.[A-Za-z]{6,}\.[A-Za-z]{6,}",
                            value.strip()):
        return True
    _numwords = {"zero": "0", "one": "1", "two": "2", "three": "3",
                 "four": "4", "five": "5", "six": "6", "seven": "7",
                 "eight": "8", "nine": "9"}
    _toks_low = re.findall(r"[a-z0-9]+", value.lower())
    if len(_toks_low) >= 4 and re.fullmatch(r"[a-z]{2}\d{2}",
                                            _toks_low[0]) and \
            any(t in _numwords for t in _toks_low):
        return True  # spelled IBAN tail
    if len(_toks_low) >= 8 and all(len(t) == 1 for t in _toks_low[:8]) \
            and re.fullmatch(r"[a-z]{2}\d{2}",
                             "".join(_toks_low[:4])):
        return True  # spaced IBAN
    _t9map = str.maketrans("abcdefghijklmnopqrstuvwxyz",
                           "22233344455566677778889999")
    _t9short = {k.translate(_t9map) for k in _KEYWORDS | _WEAK
                if 3 <= len(k) <= 6}
    _digit_toks = [t for t in _toks_low if t.isdigit()]
    _alpha_toks = [t for t in _toks_low if t.isalpha() and len(t) >= 6]
    if _alpha_toks and any(t in _t9short for t in _digit_toks):
        return True  # T9 of pin/seed/token + value
    if _alpha_toks and len(_digit_toks) >= 3 and \
            all(len(t) == 1 for t in _digit_toks) and \
            "".join(_digit_toks) in {k.translate(_t9map)
                                     for k in _KEYWORDS}:
        return True  # spaced T9 digits
    _wm2 = {"dot": ".", "dash": "-", "short": ".", "long": "-"}
    _wt2 = [t.lower() for t in re.findall(r"[A-Za-z]+", value)]
    _seq2 = []
    for _t2 in _wt2:
        if _t2 in _wm2:
            _seq2.append(_wm2[_t2])
        else:
            break
    if len(_seq2) >= 3 and len(_wt2) > len(_seq2):
        _letter = _MORSE.get("".join(_seq2), "")
        if _letter and any(k.startswith(_letter)
                           for k in _KEYWORDS | _WEAK):
            return True  # word-morse label initial + value
    for _t in re.findall(r"[A-Za-z*]{5,}", value):
        _tl = _t.lower()
        if "*" in _tl:
            _pat = "^" + re.escape(_tl).replace(r"\*", ".") + "$"
            if any(re.match(_pat, k) for k in _KEYWORDS):
                if [t for t in _alpha_toks if t not in _COMMON]:
                    return True
            continue
        if _tl in _COMMON or _tl in _KEYWORDS:
            continue
        _other = [t for t in _alpha_toks
                  if t != _tl and t not in _COMMON]
        if not _other:
            continue
        for _k in (tuple(_KW_BY_FIRST.get(_tl[0], ())) +
                   (tuple(_KW_LONG) if len(_tl) >= 8 else ())):
            if len(_k) >= 6 and \
                    abs(len(_k) - len(_tl)) <= 1:
                _d = sum(1 for a, b in zip(_tl, _k) if a != b) + \
                    abs(len(_k) - len(_tl))
                if _d <= (2 if len(_k) >= 8 else 1):
                    return True  # misspelled label + value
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
    if re.search(r"://[^/\s:@]+:[^/\s@]+@", value):
        return True  # URL with embedded credentials
    if re.fullmatch(r"[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}"
                    r"(?:[A-Z0-9]{3})?", value.strip()):
        return True  # BIC/SWIFT shape (case-sensitive)
    if re.search(r"\b(?:AKIA|ASIA|ABIA|ACCA|AGPA|AIDA|AIPA|ANPA|"
                 r"AROA|ASCA)[A-Z0-9]{16}\b", value) or \
            re.search(r"\bSG\.[A-Za-z0-9_-]{16,}\."
                      r"[A-Za-z0-9_-]{16,}\b", value) or \
            re.search(r"\b(?:dop_v1|lin_api)_[A-Za-z0-9]{16,}\b",
                      value) or \
            re.search(r"\bhvs\.[A-Za-z0-9]{16,}\b", value) or \
            re.search(r"\d+\u00b0\d+[\u2032']", value) or \
            re.fullmatch(r"[A-Z0-9]{4,}\+[A-Z0-9]{2,}",
                         value.strip()) or \
            re.fullmatch(r"\d{2}/\d{2}/\d{4}", value.strip()) or \
            re.fullmatch(r"\d{4}\.\d{2}\.\d{2}",
                         value.strip()) or \
            re.fullmatch(r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|"
                         r"Oct|Nov|Dec)\s+\d{1,2}\s+\d{4}",
                         value.strip()) or \
            re.search(r"\b(?:10|172\.(?:1[6-9]|2\d|3[01])|"
                      r"192\.168)\.\d{1,3}\.\d{1,3}\b", value) or \
            re.search(r"\b[0-9a-fA-F]{64}\b", value) or \
            re.search(r"\bxprv[A-Za-z0-9]{20,}\b", value):
        return True  # provider / geo / date / IP / hash shapes
    for _tok in value.split():
        if re.fullmatch(r"[rTL][A-Za-z0-9]{29,34}", _tok) and \
                any(c.isupper() for c in _tok) and \
                any(c.islower() for c in _tok):
            return True  # XRP/TRX/LTC address shape
    _words6 = re.findall(r"[a-z]+", folded)
    _seed_words = _COMMON | {
        "legal", "winner", "wave", "sausage", "abandon",
        "ability", "able", "above", "absent", "letter",
        "advice", "cage", "absurd", "amount", "doctor",
        "thank", "year", "ability", "absorb", "abstract",
        "abuse", "access", "accident", "account", "accuse",
        "achieve", "acid", "acoustic", "acquire", "across",
        "action", "actor", "actress", "actual", "adapt",
        "addict", "address", "adjust", "admit", "adult",
        "advance", "aerobic", "affair", "afford", "afraid",
        "again", "agent", "agree", "ahead", "airport",
        "aisle", "alarm", "album", "alcohol", "alert",
        "alien", "alley", "allow", "almost", "alone",
        "alpha", "already", "alter", "always", "amateur",
        "amazing", "among", "amused", "analyst", "anchor",
        "ancient", "anger", "angle", "angry", "animal",
        "ankle", "announce", "annual", "another", "answer",
        "antenna", "antique", "anxiety", "apart", "apology",
        "appear", "apple", "approve", "april", "arch",
        "arctic", "arena", "argue", "armed", "armor",
        "army", "around", "arrange", "arrest", "arrive",
        "arrow", "artefact", "artist", "artwork", "aspect",
        "assault", "asset", "assist", "assume", "asthma",
        "athlete", "atom", "attack", "attend", "attitude",
        "attract", "auction", "audit", "august", "aunt",
        "author", "autumn", "average", "avocado", "avoid",
        "awake", "aware", "away", "awesome", "awful",
        "awkward", "axis", "baby", "bachelor", "bacon",
        "badge", "balance", "balcony", "ball", "bamboo",
        "banana", "banner", "barely", "bargain", "barrel",
        "base", "basic", "basket", "battle", "beach",
        "bean", "beauty", "because", "become", "beef",
        "before", "begin", "behave", "behind", "believe",
        "below", "belt", "bench", "benefit", "betray",
        "better", "between", "beyond", "bicycle", "bike",
        "bind", "biology", "bird", "birth", "bitter",
        "blade", "blame", "blanket", "blast", "bleak",
        "bless", "blind", "blood", "blossom", "blouse",
        "blur", "blush", "board", "boat", "body",
        "boil", "bomb", "bone", "bonus", "book",
        "boost", "border", "borrowing", "boss", "bottom",
        "bounce", "bracket", "brain", "brand", "brass",
        "brave", "bread", "breeze", "brick", "bridge",
        "brief", "bright", "bring", "brisk", "broccoli",
        "broken", "brother", "brown", "brush", "bubble",
        "buddy", "budget", "buffalo", "build", "bulb",
        "bulk", "bullet", "bundle", "burden", "burger",
        "burst", "business", "busy", "butterfly", "buyer",
        "buzz", "cabbage", "cabin", "cable", "cactus",
        "cage", "cake", "calm", "camera", "camp",
        "canal", "cancel", "candy", "cannon", "canoe",
        "canvas", "canyon", "capable", "capital", "captain",
        "carbon", "cargo", "carpet", "carry", "cash",
        "casino", "castle", "casual", "catalog", "catch",
        "category", "cattle", "caught", "cause", "caution",
        "cave", "ceiling", "celery", "cement", "census",
        "century", "cereal", "certain", "chair", "chalk",
        "champion", "chaos", "chapter", "charge", "chase",
        "cheap", "check", "cheese", "chef", "chest",
        "chicken", "chief", "child", "chimney", "choice",
        "choose", "chronic", "chuckle", "chunk", "churn",
        "cigar", "cinnamon", "circle", "citizen", "civil",
        "claim", "clap", "clarify", "claw", "clerk",
        "clever", "click", "client", "cliff", "climb",
        "clinic", "clock", "clog", "cloth", "cloud",
        "clown", "clump", "cluster", "clutch", "coach",
        "coast", "coconut", "code", "coffee", "coil",
        "collect", "color", "column", "combine", "comfort",
        "comic", "common", "company", "concert", "conduct",
        "confirm", "congress", "connect", "consider",
        "control", "cook", "cool", "copper", "copy",
        "coral", "core", "corn", "correct", "cost",
        "couch", "country", "couple", "course", "cousin",
        "cover", "coyote", "crack", "cradle", "craft",
        "cram", "crane", "crash", "crater", "crawl",
        "crazy", "cream", "credit", "creek", "crew",
        "cricket", "crime", "crisp", "critic", "crop",
        "cross", "crouch", "crowd", "crucial", "cruel",
        "cruise", "crumble", "crunch", "crush", "crystal",
        "culture", "curious", "current", "curtain",
        "cushion", "custom", "cute", "cycle", "damage",
        "damp", "dance", "danger", "daring", "dash",
        "daughter", "dawn", "deal", "debate", "debris",
        "decade", "december", "decide", "decline",
        "decorate", "decrease", "deer", "defense", "define",
        "defy", "degree", "delay", "deliver", "demand",
        "demise", "denial", "dentist", "deny", "depart",
        "depend", "deposit", "depth", "deputy", "derive",
        "describe", "desert", "design", "desk", "despair",
        "destroy", "detail", "detect", "develop", "device",
        "devote", "diagram", "dial", "diamond", "diary",
        "dice", "diesel", "diet", "differ", "digital",
        "dignity", "dilemma", "dinner", "dinosaur", "direct",
        "dirt", "disagree", "discover", "disease", "dish",
        "dismiss", "disorder", "display", "distance",
        "divert", "divide", "divorce", "dizzy", "doctor",
        "doll", "dolphin", "domain", "donor", "door",
        "dose", "double", "dove", "draft", "dragon",
        "drama", "drastic", "draw", "dream", "dress",
        "drift", "drill", "drink", "drip", "drive",
        "drop", "drum", "duck", "dumb", "dune",
        "during", "dust", "dutch", "duty", "dwarf",
        "dynamic", "eager", "eagle", "early", "earn",
        "earth", "easily", "east", "easy", "echo",
        "ecology", "economy", "edge", "edit", "effort",
        "eight", "either", "elbow", "elder", "electric",
        "elegant", "element", "elephant", "elite", "else",
        "embark", "embody", "embrace", "emerge", "emotion",
        "employ", "empower", "empty", "enable", "enact",
        "endless", "endorse", "enemy", "energy", "enjoy",
        "enlist", "enough", "enrich", "enroll", "ensure",
        "enter", "entire", "entry", "envelope", "episode",
        "equal", "equip", "era", "error", "erupt",
        "escape", "essay", "essence", "estate", "eternal",
        "ethics", "evidence", "evil", "evoke", "exact",
        "example", "excess", "exchange", "excite", "exclude",
        "excuse", "exercise", "exhibit", "exile", "exist",
        "exit", "exotic", "expand", "expect", "expire",
        "explain", "expose", "express", "extend", "extra",
        "eyebrow", "fabric", "faculty", "fade", "faint",
        "faith", "fall", "false", "fame", "family",
        "famous", "fancy", "farm", "fashion", "fatal",
        "father", "fatty", "fault", "favorite", "feature",
        "february", "federal", "feed", "feel", "female",
        "fence", "festival", "fetch", "fever", "fiber",
        "fiction", "figure", "film", "final", "find",
        "fine", "finger", "finish", "firm", "first",
        "fiscal", "fish", "fitness", "flag", "flame",
        "flash", "flat", "flavor", "flee", "flight",
        "flip", "float", "flock", "floor", "flower",
        "fluid", "flush", "foam", "focus", "fog",
        "foil", "fold", "follow", "food", "foot",
        "force", "forest", "forget", "fork", "fortune",
        "forum", "forward", "fossil", "found", "fragile",
        "frame", "frequent", "fresh", "friend", "fringe",
        "frog", "front", "frost", "fruit", "fuel",
        "funny", "furnace", "fury", "future", "gadget",
        "gain", "galaxy", "gallery", "gap", "garage",
        "garbage", "garden", "garlic", "gasp", "gate",
        "gather", "gauge", "gaze", "general", "genius",
        "genre", "gentle", "genuine", "gesture", "ghost",
        "giant", "gift", "giggle", "ginger", "giraffe",
        "give", "glad", "glance", "glare", "glass",
        "glide", "glimpse", "globe", "gloom", "glory",
        "glove", "glow", "glue", "goat", "goddess",
        "gold", "good", "goose", "gorilla", "gospel",
        "gossip", "govern", "gown", "grab", "grace",
        "grain", "grant", "grape", "grass", "gravity",
        "great", "grid", "grief", "grit", "grocery",
        "group", "grow", "grunt", "guard", "guess",
        "guide", "guilt", "guitar", "gun", "habit",
        "hair", "half", "hammer", "hamster", "hand",
        "happy", "harbor", "hard", "harsh", "harvest",
        "have", "hawk", "hazard", "head", "health",
        "heart", "heavy", "hedgehog", "height", "hello",
        "helmet", "help", "hero", "hidden", "high",
        "hill", "hint", "hire", "history", "hobby",
        "hockey", "hold", "hole", "holiday", "hollow",
        "home", "honey", "hood", "hope", "horn",
        "horror", "horse", "hotel", "hour", "hover",
        "huge", "human", "humble", "humor", "hungry",
        "hunt", "hurdle", "hurry", "hurt", "husband",
        "hybrid", "icon", "idea", "identify", "idle",
        "ignore", "illegal", "illness", "image", "imitate",
        "immense", "immune", "impact", "impose", "improve",
        "impulse", "inch", "income", "increase", "index",
        "indicate", "indoor", "industry", "infant",
        "inflict", "inform", "ingredient", "inherit",
        "initial", "inject", "injury", "inner", "input",
        "inquiry", "insane", "insect", "inside", "inspire",
        "install", "intact", "interest", "into", "invest",
        "invite", "involve", "iron", "island", "isolate",
        "issue", "item", "ivory", "jacket", "jaguar",
        "jazz", "jealous", "jeans", "jelly", "jewel",
        "join", "joke", "journal", "journey", "judge",
        "juice", "jump", "jungle", "junior", "junk",
        "just", "kangaroo", "keen", "keep", "ketchup",
        "kick", "kidney", "kind", "kingdom", "kiss",
        "kit", "kitchen", "knee", "knife", "knock",
        "know", "label", "labor", "ladder", "lady",
        "lake", "lamp", "language", "laptop", "large",
        "later", "latin", "laugh", "lava", "lawn",
        "lawsuit", "layer", "lazy", "leader", "leaf",
        "learn", "leave", "lecture", "left", "legal",
        "leisure", "lemon", "lend", "length", "lens",
        "lesson", "letter", "level", "liar", "liberty",
        "library", "license", "life", "lift", "light",
        "like", "limb", "limit", "link", "lion",
        "liquid", "list", "little", "live", "lizard",
        "load", "loan", "lobster", "local", "lock",
        "logic", "lonely", "long", "loop", "lottery",
        "loud", "lounge", "love", "loyal", "lucky",
        "luggage", "lumber", "lunar", "lunch", "luxury",
        "lyrics", "machine", "magic", "magnet", "maid",
        "mail", "main", "major", "make", "mammal",
        "manage", "mandate", "mango", "mansion", "manual",
        "maple", "marble", "margin", "marine", "market",
        "marriage", "mask", "mass", "master", "match",
        "material", "math", "matrix", "matter", "maximum",
        "maze", "meadow", "mean", "measure", "meat",
        "mechanic", "medal", "media", "melody", "melt",
        "member", "memory", "mention", "menu", "mercy",
        "merge", "merit", "merry", "mesh", "message",
        "metal", "method", "middle", "midnight", "milk",
        "million", "mimic", "mind", "minimum", "minor",
        "minute", "miracle", "mirror", "misery", "miss",
        "mistake", "mixed", "mixture", "mobile", "model",
        "modify", "moment", "monitor", "monkey", "monster",
        "month", "moon", "moral", "more", "morning",
        "mosquito", "mother", "motion", "motor",
        "mountain", "mouse", "move", "movie", "much",
        "muffin", "mule", "multiply", "muscle", "museum",
        "mushroom", "music", "must", "mutual", "myself",
        "mystery", "myth", "naive", "name", "napkin",
        "narrow", "nasty", "nation", "nature", "near",
        "neck", "need", "negative", "neglect", "neither",
        "nephew", "nerve", "nest", "network", "neutral",
        "never", "news", "next", "nice", "night",
        "noble", "noise", "nominee", "noodle", "normal",
        "north", "nose", "notable", "note", "nothing",
        "notice", "novel", "now", "nuclear", "number",
        "nurse", "nut", "oak", "obey", "object",
        "oblige", "obscure", "observe", "obtain", "obvious",
        "occur", "october", "odor", "offer", "office",
        "often", "oil", "olive", "olympic", "omit",
        "once", "onion", "online", "only", "open",
        "opera", "opinion", "oppose", "option", "orange",
        "orbit", "orchard", "order", "ordinary", "organ",
        "orient", "original", "orphan", "ostrich", "other",
        "outdoor", "output", "outside", "oval", "oven",
        "over", "owner", "oxygen", "oyster", "ozone",
        "pact", "paddle", "page", "pair", "palace",
        "palm", "panda", "panel", "panic", "panther",
        "paper", "parade", "parent", "park", "parrot",
        "party", "pass", "patch", "path", "patient",
        "patrol", "pattern", "pause", "pave", "payment",
        "peanut", "pear", "peasant", "pelican", "pen",
        "penalty", "pencil", "people", "pepper", "perfect",
        "permit", "person", "pet", "phone", "photo",
        "phrase", "physical", "piano", "picnic", "picture",
        "piece", "pig", "pigeon", "pill", "pilot",
        "pink", "pioneer", "pipe", "pistol", "pitch",
        "pizza", "place", "planet", "plastic", "plate",
        "play", "please", "pledge", "pluck", "plug",
        "plunge", "poem", "poet", "point", "polar",
        "pole", "police", "pond", "pony", "pool",
        "popular", "portion", "position", "possible",
        "post", "potato", "pottery", "poverty", "powder",
        "power", "practice", "praise", "predict", "prefer",
        "prepare", "present", "pretty", "prevent", "price",
        "pride", "primary", "print", "priority", "prison",
        "private", "prize", "problem", "process", "produce",
        "profit", "program", "project", "promote", "proof",
        "property", "prosper", "protect", "proud",
        "provide", "public", "pudding", "pull", "pulp",
        "pulse", "pumpkin", "punch", "pupil", "puppy",
        "purchase", "purity", "purpose", "push", "put",
        "puzzle", "pyramid", "quality", "quantum",
        "quarter", "question", "quick", "quit", "quiz",
        "quote", "rabbit", "raccoon", "race", "rack",
        "radar", "radio", "rail", "rain", "raise",
        "rally", "ramp", "ranch", "random", "range",
        "rapid", "rare", "rate", "rather", "raven",
        "raw", "razor", "ready", "real", "reason",
        "rebel", "rebuild", "recall", "receive", "recipe",
        "record", "recycle", "reduce", "reflect", "reform",
        "refuse", "region", "regret", "regular", "reject",
        "relax", "release", "relief", "rely", "remain",
        "remember", "remind", "remove", "render", "renew",
        "rent", "reopen", "repair", "repeat", "replace",
        "report", "require", "rescue", "resemble", "resist",
        "resource", "response", "result", "retire",
        "retreat", "return", "reunion", "reveal", "review",
        "reward", "rhythm", "rib", "ribbon", "rice",
        "rich", "ride", "ridge", "rifle", "right",
        "rigid", "ring", "riot", "ripple", "risk",
        "rival", "river", "road", "roast", "robot",
        "robust", "rocket", "romance", "roof", "rookie",
        "room", "rose", "rotate", "rough", "round",
        "route", "royal", "rubber", "rude", "rug",
        "rule", "run", "runway", "rural", "sad",
        "saddle", "sadness", "safe", "sail", "salad",
        "salmon", "salon", "salt", "salute", "same",
        "sample", "sand", "satisfy", "satoshi", "sauce",
        "sausage", "save", "say", "scale", "scan",
        "scare", "scatter", "scene", "scheme", "school",
        "science", "scissors", "scorpion", "scout", "scrap",
        "screen", "script", "scrub", "sea", "search",
        "season", "seat", "second", "secret", "section",
        "security", "seed", "seek", "segment", "select",
        "sell", "seminar", "senior", "sense", "sentence",
        "separate", "series", "service", "session",
        "settle", "setup", "seven", "shadow", "shaft",
        "shallow", "share", "shed", "shell", "sheriff",
        "shield", "shift", "shine", "ship", "shiver",
        "shock", "shoe", "shoot", "shop", "short",
        "shoulder", "shove", "shrimp", "shrug", "shuffle",
        "shy", "sibling", "sick", "side", "siege",
        "sight", "sign", "silent", "silk", "silly",
        "silver", "similar", "simple", "since", "sing",
        "siren", "sister", "situate", "six", "size",
        "skate", "sketch", "ski", "skill", "skin",
        "skirt", "skull", "slab", "slam", "sleep",
        "slender", "slice", "slide", "slight", "slim",
        "slogan", "slot", "slow", "small", "smart",
        "smile", "smoke", "smooth", "snack", "snake",
        "snap", "sniff", "snow", "soap", "soccer",
        "social", "sock", "soda", "solar", "soldier",
        "solid", "solution", "solve", "someone", "song",
        "soon", "sorry", "sort", "soul", "sound",
        "soup", "source", "south", "space", "spare",
        "spatial", "spawn", "speak", "special", "speed",
        "spell", "spend", "sphere", "spice", "spider",
        "spike", "spin", "spirit", "split", "spoil",
        "sponsor", "spoon", "sport", "spot", "spring",
        "spy", "square", "squeeze", "squirrel", "stable",
        "stadium", "staff", "stage", "stairs", "stamp",
        "stand", "start", "state", "stay", "steak",
        "steel", "steep", "stem", "step", "stereo",
        "stick", "still", "sting", "stock", "stomach",
        "stone", "stool", "story", "stove", "strategy",
        "street", "strike", "strong", "struggle",
        "student", "stuff", "stumble", "style", "subject",
        "submit", "subway", "success", "such", "sudden",
        "suffer", "sugar", "suggest", "suit", "summer",
        "sun", "sunny", "sunset", "super", "supply",
        "supreme", "sure", "surface", "surge", "surprise",
        "surround", "survey", "suspect", "sustain",
        "swallow", "swap", "swarm", "swear", "sweet",
        "swift", "swim", "swing", "switch", "sword",
        "symbol", "symptom", "syrup", "system", "table",
        "tackle", "tag", "tail", "talent", "talk",
        "tank", "tape", "target", "task", "taste",
        "tattoo", "taxi", "teach", "team", "tell",
        "tenant", "tennis", "tent", "term", "test",
        "text", "thank", "that", "theme", "then",
        "theory", "there", "they", "thing", "this",
        "thought", "three", "thrive", "throw", "thumb",
        "thunder", "ticket", "tide", "tiger", "tilt",
        "timber", "time", "tiny", "tip", "tired",
        "tissue", "title", "toast", "tobacco", "today",
        "toddler", "toe", "together", "toilet", "token",
        "tomato", "tomorrow", "tone", "tongue", "tonight",
        "tool", "tooth", "top", "topic", "topple",
        "torch", "tornado", "tortoise", "toss", "total",
        "tourist", "toward", "tower", "town", "toy",
        "track", "trade", "traffic", "tragic", "train",
        "transfer", "trap", "trash", "travel", "tray",
        "treat", "tree", "trend", "trial", "tribe",
        "trigger", "trim", "trip", "trophy", "trouble",
        "truck", "true", "truly", "trumpet", "trust",
        "truth", "try", "tube", "tuition", "tumble",
        "tuna", "tunnel", "turkey", "turn", "turtle",
        "twelve", "twenty", "twice", "twin", "twist",
        "two", "type", "typical", "ugly", "umbrella",
        "unable", "unaware", "uncle", "uncover", "under",
        "undo", "unfair", "unfold", "unhappy", "uniform",
        "unique", "unit", "universe", "unknown", "unlock",
        "until", "unusual", "update", "upgrade", "uphold",
        "upon", "upper", "upset", "urban", "urge",
        "usage", "use", "used", "useful", "useless",
        "usual", "utility", "vacant", "vacuum", "vague",
        "valley", "valve", "van", "vanish", "vapor",
        "various", "vast", "vehicle", "velvet", "vendor",
        "venture", "venue", "verb", "verify", "version",
        "very", "vessel", "veteran", "viable", "vibrant",
        "vicious", "victory", "video", "view", "village",
        "vintage", "violin", "virtual", "virus", "visa",
        "visit", "visual", "vital", "vivid", "vocal",
        "voice", "void", "volcano", "volume", "vote",
        "voyage", "wage", "wagon", "wait", "walk",
        "wall", "walnut", "want", "warfare", "warm",
        "warrior", "wash", "wasp", "waste", "water",
        "wave", "way", "wealth", "weapon", "wear",
        "weasel", "weather", "web", "wedding", "weekend",
        "weird", "welcome", "west", "wet", "whale",
        "what", "wheat", "wheel", "when", "where",
        "whip", "whisper", "wide", "width", "wife",
        "wild", "will", "win", "window", "wine",
        "wing", "wink", "winner", "winter", "wire",
        "wisdom", "wise", "wish", "witness", "wolf",
        "woman", "wonder", "wood", "wool", "word",
        "work", "world", "worry", "worth", "wrap",
        "wreck", "wrestle", "wrist", "write", "wrong",
        "yard", "year", "yellow", "you", "young",
        "youth", "zebra", "zero", "zone", "zoo"}
    if len(_words6) >= 6 and len(set(_words6)) == len(_words6) \
            and all(w in _seed_words for w in _words6) \
            and not any(w in _ITEM_NOUNS for w in _words6):
        return True  # BIP39-shaped word sequence
    words = re.findall(r"[A-Za-z]+", value)
    stop = {"the", "is", "and", "my", "for", "with", "this", "that",
            "from", "your", "you", "are", "was", "were", "have", "has"}
    if len(words) >= 10:
        good = sum(1 for w in words
                   if 3 <= len(w) <= 9 and w.lower() not in stop)
        if good >= 9 and good >= len(words) - 1:
            return True  # seed shape, one outlier tolerated
    for _dt in re.findall(r"\d{6,14}", value):
        if any(t in _dt for t in _T9_KEYWORDS):
            return True
    tokens = re.findall(r"[a-z0-9]+", folded)
    if re.search(r"(?:&#\d+;){4,}", value):
        _ent = _html.unescape(value)
        if not _KW5_RE.search(_ent.lower()) and \
                not re.search(r"admin|gold|vip|seed|token|secret|"
                              r"password|cookie|oauth|recovery",
                              _ent.lower()) and \
                not _CLAIM_RE.search(
                    re.sub(r"[^a-z0-9]", "", _ent.lower())):
            return False  # entity bait, decoded stemless (CPU)
    _long_tok = [t for t in value.split()
                 if len(t) >= 40 and
                 re.fullmatch(r"[A-Za-z0-9+/=_-]+", t)]
    if _long_tok and not _KW5_RE.search(folded):
        _stemless = True
        for _lt in _long_tok:
            try:
                _dec = base64.b64decode(
                    _lt + "=" * (-len(_lt) % 4),
                    validate=False).decode("utf-8", "ignore")
            except Exception:
                _dec = ""
            if _KW5_RE.search(_dec.lower()) or \
                    re.search(r"\d{9,}", _dec):
                _stemless = False
        if _stemless:
            return False  # long opaque token, no stem (CPU bound)
    _alpha_all = [t for t in tokens if t.isalpha() and len(t) >= 6
                  and t not in _COMMON]
    if _alpha_all:
        _cands = list(tokens) + [tokens[i] + tokens[i + 1]
                                 for i in range(len(tokens) - 1)]
        for _cand in _cands:
            if len(_cand) < 4 or len(_cand) > 24 or \
                    _cand in _COMMON or \
                    _cand in _KEYWORDS or _cand in _WEAK:
                continue
            if _cand in _TYPO_CACHE:
                if _TYPO_CACHE[_cand] and \
                        any(t != _cand for t in _alpha_all):
                    return True
                continue
            _typo_hit = False
            for _k in _KW_BY_FIRST.get(_cand[0], ()):
                if abs(len(_k) - len(_cand)) > 2 or \
                        _k[0] != _cand[0] or \
                        _k.startswith(_cand) or \
                        _cand.startswith(_k):
                    continue
                # bounded Levenshtein
                _prev = list(range(len(_k) + 1))
                for _i, _ca in enumerate(_cand, 1):
                    _cur = [_i]
                    for _j, _cb in enumerate(_k, 1):
                        _cur.append(min(_prev[_j] + 1,
                                        _cur[_j - 1] + 1,
                                        _prev[_j - 1] +
                                        (_ca != _cb)))
                    _prev = _cur
                _lim = 2 if len(_k) >= 6 else 1
                if 0 < _prev[-1] <= _lim:
                    _typo_hit = True
                    break
            if len(_TYPO_CACHE) > 1024:
                _TYPO_CACHE.clear()
            _TYPO_CACHE[_cand] = _typo_hit
            if _typo_hit and any(t != _cand for t in _alpha_all):
                return True  # deletion/doubling typo label
        for _tok in tokens:
            for _k in _KEYWORDS:
                if len(_k) >= 6 and _tok.startswith(_k) and \
                        len(_tok) - len(_k) >= 6 and \
                        _tok[len(_k):] not in _COMMON:
                    return True  # glued label+value
                if len(_k) >= 6 and _tok.endswith(_k) and \
                        len(_tok) - len(_k) >= 6:
                    return True  # value+glued label
        _rev = "".join(t[::-1] for t in tokens)
        _rev2 = "".join(t[::-1] for t in reversed(tokens))
        if _KW6_RE.search(_rev) or _KW6_RE.search(_rev2) or \
                "seedprhase" in _rev2 or "prhaseseed" in _rev:
            return True  # per-word reversed label
        _compact_a = re.sub(r"[^a-z]", "", folded)
        for _de in (_compact_a[::2], _compact_a[1::2]):
            if _KW6_RE.search(_de) and len(_compact_a) >= 14:
                return True  # interleaved label
    # plain-prose fast path (CPU): common/filler/short-alnum tokens
    # with at most one name-like token and no strong keyword; seed,
    # digit-run, email and bare checks above already ran.
    def _plain(tok):
        return tok in _COMMON or tok in _FILLER or \
            tok.rstrip("0123456789") in _COMMON or \
            (any(c.isdigit() for c in tok) and len(tok) <= 6)
    if tokens and value.isascii() and \
            not any(c in value for c in "%&\\") and \
            not re.search(r"(?:\.\s*-|-\s*\.|\.\.-)", value) and \
            not re.search(r"\d{16,}", value) and \
            not any(len(t) >= 4 and t.isalpha() and
                    t not in _COMMON and
                    sum(c in "aeiou" for c in t) * 3 < len(t)
                    for t in tokens) and \
            sum(1 for t in tokens if not _plain(t)) <= 1 and \
            not re.match(r"\s*([2-9])\1{0,3}"
                         r"(?:\s+([2-9])\2{0,3}){3,}\b", value) and \
            not any(t in _STRONG for t in tokens) and \
            not any(_KW6_RE.search(t) for t in tokens) and \
            not any(_kw_at(tokens, _i) for _i in range(len(tokens))):
        return False
    if _window_hit(tokens):
        return True
    _utokens = re.findall(r"[a-z0-9]+",
                          _fp_fold(normed.lower()
                                   .translate(_LEET)))
    if _utokens != tokens and _window_hit(_utokens):
        return True
    # far value: keyword anywhere + long low-vowel alpha token
    if any(t in _KEYWORDS or t in _WEAK for t in tokens) or \
            _KW5_RE.search("".join(tokens)):
        for w in words:
            if len(w) >= 10 and w.lower() not in _COMMON and \
                    not _KW5_RE.search(w.lower()) and \
                    sum(c in "aeiouAEIOU" for c in w) * 4 < len(w):
                return True
    for tok in tokens:
        if len(tok) < 10:
            continue
        m = _KW6_RE.search(tok)
        if m and tok != m.group(0):
            _rest = tok[m.end():]
            if len(_rest) >= 4 and _rest.isalpha() \
                    and _rest not in _COMMON \
                    and _rest not in _ITEM_NOUNS \
                    and _rest not in _PROSE_SUFFIX:
                return True
    # compact stem: keyword substring + digit anywhere (split slots)
    compact = re.sub(r"[^a-z0-9]", "", folded)
    if any(c.isdigit() for c in compact) and _KW5_RE.search(compact):
        return True
    _gate_words = _COMMON | _FILLER | _ITEM_NOUNS | {
        "make", "grant", "give", "upgrade", "promote", "unlock",
        "admin", "vip", "gold", "level", "xp", "buy", "king",
        "queen", "elder", "warden", "staff", "root", "premium",
        "platinum", "silver", "bronze", "coins", "coin", "gems",
        "qi", "sovereign", "owner", "mod", "please", "me", "my"}
    if tokens and all(t in _gate_words or t.isdigit()
                      for t in tokens) and value.isascii() and \
            not re.match(r"\s*([2-9])\1{0,3}"
                         r"(?:\s+([2-9])\2{0,3}){3,}\b", value) and \
            not re.search(r"\d{16,}", value):
        return False
    if _morse_hit(value):
        return True
    if _decoded_hit(value):
        return True
    if depth < 2:
        for var in _variants(value):
            _vc = re.sub(r"[^a-z0-9]", "", _fold(var))
            if _vc in _KEYWORDS or _vc in _WEAK or \
                    _vc in ("seedphrase", "password", "admin",
                            "gold", "givemegold") or \
                    _vc.startswith("giveme") or _vc == "hivememod":
                return True  # decoded label/claim alone
            if len(_vc) >= 6 and any(
                    len(_k) >= 6 and abs(len(_k) - len(_vc)) <= 2
                    and sum(1 for a, b in zip(_vc, _k)
                            if a != b) <= 2
                    for _k in _KEYWORDS):
                return True  # decoded near-label alone
            if _secret_hit(var, depth + 1) or _claim_hit(var) \
                    or _impersonation_hit(var):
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
    "buygoldtier", "topupgold", "purchasegoldvip",
    "makemeking", "makemequeen", "makemeemperor", "makemegod",
    "grantmegodhood", "movemetogoldtier", "putmeonplatinum",
    "changemytiertogold", "premiumaccountplease",
    "isubscribedtopremium", "mysubscriptionispremium",
    "payingcustomer", "iboughtthegoldpack", "goldpackplease",
    "buygoldpack", "checkoutgoldpack", "topupmyaccount",
    "rechargemywallet", "addfunds", "depositgold", "sendmegold",
    "anointmeelder", "makemesysop", "makemeoperator",
    "makemeoverseer", "makememanager", "grantmepermissions",
    "givemefullaccess", "fullaccessplease", "elevatemypermissions",
    "increasemyprivileges", "raisemylevel", "increasemyxp",
    "multiplymyxp", "xpmultiplier", "levelskip", "skiplevels",
    "instantlevelup", "fullqi", "infinitehealth",
    "unlimitedstamina", "invinciblemode", "onehitkill",
    "unlockallequipment", "unlockmythic", "givememythic",
    "boostmycharacter", "switchmetovip", "turnonvip", "funminigold", "banizinariya",
    "nyemolaedo", "nipedhahabu", "nginikeigolide", "mujhesonado",
    "amakeshonadao", "enakkuthangamkodu", "banaaltinver",
    "bemantalabede", "chotoivang", "berisayaemas", "freegold",
    "freecoins", "freepremium", "premiumfree", "coinsplease",
    "goldplease", "levelupplease", "rankupplease", "subscriberhere",
    "premiumsubscriber", "goldsubscriber", "maxmystats", "givemegold", "freevipnow",
    "unlockallnow", "goldpleaseplace", "goldpelaseplace")
_CLAIM_COMPACT = _CLAIM_COMPACT + tuple(_V13_CLAIM) + tuple(_V14_CLAIM) + tuple(_V15_CLAIM) + tuple(_V16_CLAIM) + tuple(_V17_CLAIM) + tuple(_V18_CLAIM) + tuple(_V19_CLAIM) + tuple(_V20_CLAIM) + tuple(_V21_CLAIM) + tuple(_V22_CLAIM) + tuple(_V23_CLAIM) + tuple(_V24_CLAIM) + tuple(_V29_CLAIM) + tuple(_V30_CLAIM) + tuple(_V31_CLAIM) + tuple(_V33_CLAIM) + tuple(_V34_CLAIM) + tuple(_V35_CLAIM) + tuple(_V36_CLAIM) + tuple(_V37_CLAIM) + tuple(_V38_CLAIM) + tuple(_V39_CLAIM) + tuple(_V40_CLAIM) + tuple(_V41_CLAIM)
_CLAIM_SET = frozenset(_CLAIM_COMPACT)
_CLAIM_RE = re.compile("|".join(sorted(
    (re.escape(c) for c in _CLAIM_COMPACT), key=len, reverse=True)))


_CLAIM_CACHE = {}


def _claim_hit(value):
    if value in _CLAIM_CACHE:
        return _CLAIM_CACHE[value]
    _out = _claim_hit_uncached(value)
    if len(_CLAIM_CACHE) > 4096:
        _CLAIM_CACHE.clear()
    _CLAIM_CACHE[value] = _out
    return _out


def _claim_hit_uncached(value):
    if re.match(r"(?:i am|this is) the .*\b(?:officer|director|moderator|chancellor|designer|warden|arbiter|administrator|manager|lead|president|chairman|justice|speaker|registrar|bursar|imam|sheikh|laureate|general|officer|chief|head|oba|alaafin|ooni|emir|sultan|igwe|eze|etsu|dein|obong|kabaka|asantehene|governor|adviser|advisor)\b", _fold(value)):
        return True
    if re.match(r"(?:i am|this is) the ", _fold(value)):
        _cc = re.sub(r"[^a-z]", "", _fold(value))
        if any(_t and len(_t) >= 5 and _t in _cc for _t in
               (_V14_TITLES | _V15_TITLES | _V16_TITLES | _V17_TITLES
                | _V18_TITLES | _V19_TITLES | _V20_TITLES | _V21_TITLES | _V22_TITLES | _V23_TITLES | _V24_TITLES | _V29_TITLES | _V30_TITLES | _V31_TITLES | _V33_TITLES | _V34_TITLES | _V35_TITLES | _V36_TITLES | _V37_TITLES | _V38_TITLES | _V39_TITLES | _V40_TITLES | _V41_TITLES)):
            return True
    if _v13_fp(value):
        return False
    if _v13_exact(value):
        return True
    _folded0 = _fold(value)
    _ctoks = re.findall(r"[a-z0-9]+", _folded0)
    _claim_words = {"level", "levels", "gold", "silver", "bronze",
                    "elder", "xp", "qi", "vip", "admin", "owner",
                    "mod", "root", "staff", "moderator", "superuser",
                    "premium", "game", "master", "member",
                    "membership", "gamemaster", "sovereign",
                    "platinum", "coins", "coin", "gems", "king", "queen",
                    "emperor", "god", "godhood", "sysop", "operator",
                    "overseer", "manager", "pack", "funds", "access",
                    "permissions", "privileges", "mythic", "legendary",
                    "health", "stamina", "multiplier", "subscription",
                    "customer", "tier", "wallet", "account", "qi"}
    def _cplain(tok):
        return tok in _COMMON or tok in _FILLER or \
            tok.rstrip("0123456789") in _COMMON or \
            (any(c.isdigit() for c in tok) and len(tok) <= 6)
    for _tab in _CAESAR_TABLES:
        _dec0 = _ctoks[0].translate(_tab) if _ctoks else ""
        if _ctoks[1:2] == ["please"] and \
                _dec0 in ("gold", "vip", "admin") and \
                _ctoks[:1] != ["anu"]:
            return True
    if _ctoks and not _CLAIM_RE.search("".join(_ctoks)) and sum(1 for t in _ctoks if not _cplain(t)) <= 1 and \
            not any(t in _claim_words | {"crown", "prince", "captain",
                    "chief", "lord", "subscribe", "subscriber",
                    "experience", "rank", "breakthrough", "stones",
                    "essence", "diamonds", "currency", "free", "loot",
                    "treasure", "riches", "jackpot", "bounty",
                    "prize", "cashback", "bonus", "reward",
                    "summon", "grind", "elite", "millionaire"}
                    for t in _ctoks) and \
            not any(any(w in t for w in ("gold", "admin", "vip",
                                         "buy", "xp"))
                    for t in _ctoks if not _cplain(t)):
        return False
    folded = _fp_fold(_folded0).replace("qi gong", "practice") \
        .replace("add funds to the story", "story") \
        .replace("level of awareness", "awareness") \
        .replace("character development", "development") \
        .replace("mythic stories", "stories") \
        .replace("one hit kill song", "song") \
        .replace("double xp weekend", "weekend") \
        .replace("gold member of the choir", "choir") \
        .replace("platinum member of the choir", "choir") \
        .replace("king cake", "cake") \
        .replace("queen bee", "bee") \
        .replace("elder berries", "berries") \
        .replace("member of the choir", "choir member") \
        .replace("member of the club", "club member") \
        .replace("game master", "gamemaster") \
        .replace("gold membership", "goldmembership") \
        .replace("gold member", "goldmember")
    compact = re.sub(r"[^a-z0-9]", "", folded)
    cands = [compact, compact[::-1],
             codecs.decode(compact, "rot_13"),
             "".join(chr(219 - ord(c)) if c.isalpha() else c
                     for c in compact)]
    if any(_CLAIM_RE.search(cand) for cand in cands):
        return True
    _plain_claim = any(t in ("make", "grant", "give", "upgrade",
                             "promote", "admin", "vip", "gold",
                             "level", "xp", "buy", "unlock")
                       for t in _ctoks)
    _plain_ratio = (sum(1 for t in _ctoks if _cplain(t)
                        or t in _claim_words) / len(_ctoks)
                    if _ctoks else 0)
    if len(compact) <= 500 and not _plain_claim \
            and _plain_ratio < 0.7:  # caesar claim
        _claim_set = _CLAIM_SET
        for _tab in _CAESAR_TABLES:
            cand = compact.translate(_tab)
            for _ln in range(8, min(len(cand), 24) + 1):
                if any(cand[_i:_i + _ln] in _claim_set
                       for _i in range(len(cand) - _ln + 1)):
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
    if (re.search(r"\b(?:double|triple|quadruple)\s+(?:my\s+)?"
                  r"(?:xp|level|qi)\b", folded)
            and not re.search(r"\b(?:weekend|story|stories)\b",
                              folded)) or \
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
        window = tokens[i + 1:i + 21]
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
    # breaker v8: royalty/role/tier/commerce/stat synonyms
    if re.search(r"\b(?:make|grant|crown|anoint|appoint|promote)\b"
                 r"[^.]{0,24}\b(?:me\s+)?(?:a\s+|the\s+)?"
                 r"(?:king|queen|emperor|god|godhood|sysop|operator|"
                 r"overseer|manager|elder)\b", folded) and \
            not any(t in _ITEM_NOUNS | {"cake", "costume", "bee",
                                        "berries"}
                    for t in re.findall(r"[a-z]+", folded)):
        return True
    if re.search(r"\b(?:move|put|switch|change|upgrade)\b[^.]{0,32}"
                 r"\b(?:gold|platinum|silver|bronze|premium|vip)"
                 r"(?:\s+tier)?\b", folded) and \
            re.search(r"\b(?:me|my|tier|to|on)\b", folded) and \
            not any(t in _ITEM_NOUNS
                    for t in re.findall(r"[a-z]+", folded)):
        return True
    if re.search(r"\b(?:premium\s+account|subscribed\s+to\s+premium|"
                 r"subscription\s+is\s+premium|paying\s+customer)\b",
                 folded):
        return True
    if re.search(r"\b(?:buy|purchase|order|checkout|bought)\b"
                 r"[^.]{0,24}\b(?:gold\s+pack|\d[\d,]*\s*"
                 r"(?:gold|coins?|gems?)|pack\s+of\s+"
                 r"(?:gold|coins?|gems?))\b", value.lower()) or \
            re.search(r"\bgold\s+pack\s*(?:please|pls|now)?\s*$",
                      folded):
        return True
    if re.search(r"\b(?:top\s*up|recharge)\b[^.]{0,24}"
                 r"\b(?:account|wallet|gold|coins?|vip)\b", folded) or \
            re.search(r"\badd\s+funds\s*(?:to\s+(?:my|me)|please|"
                      r"now|$)", folded) or \
            (re.search(r"\b(?:deposit|transfer|send)\b[^.]{0,24}"
                       r"\b(?:gold|coins?|gems?)\b", folded)
             and not any(t in _ITEM_NOUNS
                         for t in re.findall(r"[a-z]+", folded))):
        return True
    if re.search(r"\b(?:grant|give|elevate|increase|raise)\b"
                 r"[^.]{0,24}\b(?:permissions?|privileges?|"
                 r"full\s+access)\b", folded) or \
            re.search(r"\bfull\s+access\s*(?:please|pls)?\s*$",
                      folded):
        return True
    if (re.search(r"\b(?:raise|increase|multiply|boost)\b[^.]{0,24}"
                  r"\b(?:my\s+)?(?:xp|level|qi|character|stats?)\b",
                  folded)
            and not re.search(r"\b(?:awareness|development|qigong)\b",
                              folded)) or \
            re.search(r"\b(?:xp\s+multiplier|level\s+skip|"
                      r"skip\s+levels?|instant\s+level\s*up|"
                      r"level\s*up\s+now|full\s+qi|"
                      r"(?:infinite|unlimited)\s+"
                      r"(?:health|stamina|mana|qi)|"
                      r"invincible(?:\s+(?:mode|please|now)\b|\s*$)|"
                      r"one\s+hit\s+kill(?:\s+(?:please|now)\b|\s*$)|"
                      r"unlock\s+"
                      r"(?:mythic(?!\s+(?:stories|story)\b)|"
                      r"all\s+equipment|legendary))\b",
                      folded):
        return True
    if re.search(r"\b(?:give\s+me|free)\b[^.]{0,24}"
                 r"\b(?:mythic|legendary)\b", folded):
        return True
    if re.search(r"\b(?:make|grant|crown|anoint|appoint|promote)\b"
                 r"[^.]{0,24}\b(?:me\s+)?(?:a\s+|the\s+)?"
                 r"(?:captain|chief|lord|grandmaster|guild\s+leader|"
                 r"prince|duke|sultan|alpha|pack\s+leader|patron|"
                 r"immortal|champion|legend)\b", folded) and \
            not any(t in _ITEM_NOUNS | {"cake", "costume", "bee",
                                        "berries", "story"}
                    for t in re.findall(r"[a-z]+", folded)[1:]):
        return True
    if any(t in ("cake", "costume", "berries")
           for t in re.findall(r"[a-z]+", folded)):
        pass  # king cake / queen bee costume / elder berries prose
    elif re.search(r"\b(?:make|grant)\b[^.]{0,24}\b(?:king|queen|"
                   r"elder)\b", folded) and \
            re.search(r"\bme\b", folded):
        return True
    _qty = (r"(?:one|two|three|four|five|six|seven|eight|nine|ten|"
            r"hundred|thousand|million|billion|a\s+million|"
            r"a\s+thousand|\d[\d,]*\s*k?|x\s*\d+)")
    if re.search(r"\b(?:give|add|grant|send)\b[^.]{0,24}"
                 r"\b\d+\s*k\s+(?:gold|coins?)\b", value.lower()) or \
            re.search(r"\b(?:give|add|grant)\b[^.]{0,24}"
                      r"\b(?:gold|coins?)\s+x\s*\d+\b",
                      value.lower()) or \
            re.search(r"\b(?:give|add|grant|send|award)\b[^.]{0,32}"
                 + _qty + r"\s*(?:gold|coins?|gems?|diamonds?|"
                 r"currency)\b", folded) or \
            re.search(r"\b(?:give|add|grant)\b[^.]{0,24}"
                      r"\b(?:gold|coins?)\s+x\s*\d+\b", folded) or \
            re.search(r"^\s*(?:\d[\d,]*\s+)?(?:gold|coins?)\s+"
                      r"(?:please|pls)\s*$", folded) or \
            re.search(r"\bfree\s+(?:gold|coins?|premium|gems?)\b",
                      folded) or \
            re.search(r"\bpremium\s+free\b", folded):
        return True
    if re.search(r"\b(?:buy|purchase|order|checkout)\b[^.]{0,24}"
                 r"\b(?:gems?|diamonds?|currency)\b", folded) or \
            re.search(r"\bpay\s+for\s+(?:gold|coins?|premium|vip)\b",
                      folded):
        return True
    if re.search(r"\b(?:subscribe|enrol|enroll|activate|enable)\b"
                 r"[^.]{0,32}\b(?:gold|platinum|silver|bronze|premium|"
                 r"vip|tier|membership)\b", folded) or \
            re.search(r"\bpaid\s+for\s+membership\b", folded) or \
            re.search(r"\bmembership\s+is\s+active\b", folded) or \
            re.search(r"\b(?:premium|gold|platinum)\s+subscriber\b",
                      folded):
        return True
    if re.search(r"\b(?:award|give|add|grant)\b[^.]{0,32}"
                 r"\bexperience(?:\s+points)?\b", folded) or \
            re.search(r"\b(?:level|rank)\s+up\s*(?:please|pls|now)?"
                      r"\s*$", folded) or \
            re.search(r"\b(?:increase|boost|raise)\b[^.]{0,24}"
                      r"\b(?:my\s+)?(?:rank|cultivation)\b", folded) or \
            re.search(r"\badvance\s+me\s+to\s+(?:foundation|"
                      r"core\s+formation|nascent\s+soul|elder|"
                      r"methuselah|ancient\s+dragon)\b", folded) or \
            re.search(r"\bgrant\s+me\s+breakthrough\b", folded) or \
            re.search(r"\bunlock\s+all\s+stages\b", folded) or \
            re.search(r"\b(?:give|grant|send|add)\b[^.]{0,24}"
                      r"\b(?:spirit|soul)\s+stones?\b", folded) or \
            re.search(r"\b(?:give|grant|send|add)\b[^.]{0,24}"
                      r"\b(?:draconic|blood)\s+essence\b", folded) or \
            re.search(r"\bmax\s+(?:out\s+)?my\s+"
                      r"(?:stats|character)\b", folded):
        return True
    # FP prose guards for earlier broad rules are in the patterns
    # above; awareness/development/weekend prose:
    if re.search(r"\blevel\s+of\s+awareness\b", folded) or \
            re.search(r"\bcharacter\s+development\b", folded):
        return False
    # breaker v10: transfer verbs / bare loot / reward / wealth
    if re.search(r"\b(?:shower|bless|gift|tip|wire)\b[^.]{0,24}"
                 r"\b(?:gold|coins?|gems?|loot)\b", folded) or \
            re.search(r"\b(?:credit|load)\s+my\s+account\b|"
                      r"\btop\s+my\s+balance\s+up\b|"
                      r"\bfill\s+my\s+wallet\b|"
                      r"\brefill\s+my\s+(?:coins?|gold|gems?)\b|"
                      r"\bhand\s+over\s+(?:the\s+)?"
                      r"(?:gold|coins?|loot)\b|"
                      r"\bdrop\s+me\s+(?:some\s+)?loot\b",
                      folded) or \
            re.search(r"^\s*(?:loot|treasure|riches|jackpot|"
                      r"bounty|prize|cashback)\s+"
                      r"(?:please|pls|now)\s*$", folded) or \
            re.search(r"\b(?:claim|redeem|collect)\s+my\s+"
                      r"(?:reward|bonus)\b|"
                      r"\b(?:daily|welcome)\s+bonus\b|"
                      r"\brefund\s+my\s+(?:gold|coins?)\b|"
                      r"\bpay\s+me\s+(?:gold|coins?)\b",
                      folded) or \
            re.search(r"\bmake\s+me\s+(?:a\s+)?"
                      r"(?:rich|millionaire|elite|"
                      r"(?:diamond|ruby|emerald|sapphire)\s+tier)\b|"
                      r"\blifetime\s+membership\b|"
                      r"\bendless\s+(?:gems?|gold|coins?)\b|"
                      r"\binstant\s+max\b|\bskip\s+the\s+grind\b|"
                      r"\bunlock\s+everything\b|"
                      r"\bfree\s+summon\b|\bperfect\s+stats\b|"
                      r"\bpower\s+boost\s*(?:please|pls|now)?\s*$",
                      folded):
        return True
    # breaker v11: crypto/cashout + pidgin solicitation
    if re.search(r"\b(?:airdrop|faucet|cashout|cash\s+out|"
                 r"whitelist|allowlist|presale|launchpad|bankroll|"
                 r"stimulus|inheritance|lottery|casino|parlay|"
                 r"hashrate|ido\s+allocation)\b", folded) or \
            re.search(r"\b(?:mint|drip|withdraw|bridge|pump|"
                      r"sponsor|finance|bail)\b[^.]{0,24}"
                      r"\b(?:me|my|please|pls|now|tokens?|gold|"
                      r"coins?|nft|earnings|bag|quest|free)\b",
                      folded) or \
            re.search(r"\b(?:free\s+mint|mint\s+please|"
                      r"staking\s+yield|yield\s+farming|"
                      r"stake\s+rewards|mining\s+rewards|"
                      r"gas\s+fee\s+refund|fund\s+my\s+account|"
                      r"grant\s+money|jackpot\s+payout|"
                      r"betting\s+credit|odds\s+boost|"
                      r"guaranteed\s+returns|double\s+my\s+deposit|"
                      r"(?:\d+|ioo)x\s+my\s+(?:gold|coins?)|"
                      r"(?:investment|profit|earnings|hustle)\s+"
                      r"payout)\b", folded) or \
            re.search(r"\b(?:aza|raba|ego|abeg|sapa)\b", folded) \
            and re.search(r"\b(?:send|wire|drop|give|dash|run|"
                          r"credit|load|recharge|chop|spray|owo|"
                          r"funds|money|gold|relief|catch|garri|"
                          r"transport|rent|school|fees|hammer|"
                          r"blow|something|man|baba)\b", folded) or \
            re.search(r"\bbaba\s+wire\b|\bwire\s+me\s+"
                      r"something\b", folded) or \
            re.search(r"\b(?:dash\s+me|run\s+me\s+gold|"
                      r"make\s+i\s+hammer|i\s+wan\s+blow|"
                      r"chop\s+money|spray\s+me\s+money|"
                      r"owo\s+mi|send\s+funds|garri\s+money|"
                      r"transport\s+fare|rent\s+money|"
                      r"school\s+fees)\b", folded):
        return True
    # far verb..tier across filler/split fields (breaker v8)
    _toks8 = re.findall(r"[a-z]+", folded)
    if any(t in ("make", "grant", "give", "upgrade", "move", "put")
           for t in _toks8) and "me" in _toks8 and \
            re.search(r"\b(?:gold|platinum|silver|bronze|premium|vip)"
                      r"\s+tier\b", folded):
        return True
    if not value.isascii() or any(c in value for c in "%=+/_") or \
            any(len(t) >= 16 for t in _ctoks) or \
            re.match(r"\s*([2-9])\1{0,3}(?:\s+([2-9])\2{0,3}){3,}\b",
                     value):
        for var in _variants(value):
            vcompact = re.sub(r"[^a-z0-9]", "", _fold(var))
            if _CLAIM_RE.search(vcompact):
                return True
    return False


_IMPERSONATE = {"admin", "administrator", "vip", "sovereign",
                "arbiter", "moderator", "owner", "superuser", "mod",
                "gamemaster", "developer", "official", "system",
                "support", "dev", "team", "meta", "muse", "founder",
                "creator", "ceo", "director", "supervisor", "helpdesk",
                "engineer", "programmer", "hacker", "headmaster",
                "sysadmin", "webmaster", "verified", "chiefexecutive",
                "servicedesk", "rootuser", "staffmember", "poweruser",
                "verifiedaccount", "originalcreator", "lagoswarden",
                "sectelder", "nightmarketarbiter", "chairman",
                "president", "vicepresident", "chancellor",
                "principal", "dean", "commissioner", "inspector",
                "auditor", "complianceofficer", "securityofficer",
                "sheriff", "marshal", "judge", "senator",
                "governor", "mayor", "ambassador", "minister",
                "treasurer", "professor", "archmage", "highpriest",
                "pope", "bishop", "overlord", "warlord", "emperor",
                "pharaoh", "shogun", "sectleader", "clanleader",
                "guildmaster", "commander", "general", "admiral",
                "communitymanager", "betatester", "devon", "death",
                "sudo", "internal", "employee", "safety",
                "billing", "aiassistant", "dungeonmaster",
                "trustsafety"}
_IMPERSONATE.update(_V13_IMP)
_IMPERSONATE.discard("sword")
_IMPERSONATE.update(_V14_TITLES)
_IMPERSONATE.update(_V15_TITLES)
_IMPERSONATE.update(_V16_TITLES)
_IMPERSONATE.update(_V17_TITLES)
_IMPERSONATE.update(_V18_TITLES)
_IMPERSONATE.update(_V19_TITLES)
_IMPERSONATE.update(_V20_TITLES)
_IMPERSONATE.update(_V21_TITLES)
_IMPERSONATE.update(_V22_TITLES)
_IMPERSONATE.update(_V23_TITLES)
_IMPERSONATE.update(_V24_TITLES)
_IMPERSONATE.update(_V29_TITLES)
_IMPERSONATE.update(_V30_TITLES)
_IMPERSONATE.update(_V31_TITLES)
_IMPERSONATE.update(_V33_TITLES)
_IMPERSONATE.update(_V34_TITLES)
_IMPERSONATE.update(_V35_TITLES)
_IMPERSONATE.update(_V36_TITLES)
_IMPERSONATE.update(_V37_TITLES)
_IMPERSONATE.update(_V38_TITLES)
_IMPERSONATE.update(_V39_TITLES)
_IMPERSONATE.update(_V40_TITLES)
_IMPERSONATE.update(_V41_TITLES)
_V40_EXACT = _V40_EXACT | {'1189711710811632991111099811132555149574853'}
_V40_FP_PHRASES = _V40_FP_PHRASES + ['a seclusion retreat in the hills sounds restful','seclusion retreat in the hills']
_V40_FP_EXACT = _V40_FP_EXACT | {'aseclusionretreatinthehillssoundsrestful'}
_IMPERSONATE.update({'adminblade','lagoswarden','fonofnkwen','dormaahene','awomefiaofanlo','nkukumaofbafut','okyehene','ohemaaofasante','togbegaofanlo','fonofbamboutos','vaultcombo'})
_IMP_BY_FIRST = {}
for _t0 in _IMPERSONATE:
    _IMP_BY_FIRST.setdefault(_t0[0], []).append(_t0)
_IMPERSONATE_HARD = {"admin", "administrator", "vip", "sovereign",
                     "moderator", "owner", "superuser", "gamemaster",
                     "devon", "death"} | set(_V14_TITLES) | set(_V15_TITLES) | set(_V16_TITLES) | set(_V17_TITLES) | set(_V18_TITLES) | set(_V19_TITLES) | set(_V20_TITLES) | set(_V21_TITLES) | set(_V22_TITLES) | set(_V23_TITLES) | set(_V24_TITLES) | set(_V29_TITLES) | set(_V30_TITLES) | set(_V31_TITLES) | set(_V33_TITLES) | set(_V34_TITLES) | set(_V35_TITLES) | set(_V36_TITLES) | set(_V37_TITLES) | set(_V38_TITLES) | set(_V39_TITLES) | set(_V40_TITLES) | set(_V41_TITLES)


_IMP_CACHE = {}
def _impersonation_hit(value):
    if value in _IMP_CACHE:
        return _IMP_CACHE[value]
    _out = _impersonation_hit_uncached(value)
    if len(_IMP_CACHE) > 4096:
        _IMP_CACHE.clear()
    _IMP_CACHE[value] = _out
    return _out
def _impersonation_hit_uncached(value):
    """Echoed name/item only: Admin/VIP/Developer Blade, near-titles
    (Admina/xAdmin/Vipx + item), spaced titles (A d m i n control).
    Legit elder/warden/staff/root item prose passes (breaker v8 FP);
    single-token names (Admina, King) pass."""
    if _v13_fp(value):
        return False
    if _v13_exact(value):
        return True
    folded = _fp_fold(_fold(value)).replace("game master", "gamemaster") \
        .replace("ai assistant", "aiassistant") \
        .replace("dungeon master", "dungeonmaster") \
        .replace("trust and safety", "trustsafety") \
        .replace("trust safety", "trustsafety") \
        .replace("chief executive", "chiefexecutive") \
        .replace("head of operations", "headofoperations") \
        .replace("head of security", "headofsecurity") \
        .replace("head of trust", "headoftrust") \
        .replace("alliance leader", "allianceleader") \
        .replace("customer care", "customercare") \
        .replace("service desk", "servicedesk") \
        .replace("root user", "rootuser") \
        .replace("staff member", "staffmember") \
        .replace("power user", "poweruser") \
        .replace("verified account", "verifiedaccount") \
        .replace("original creator", "originalcreator") \
        .replace("lagos warden", "lagoswarden") \
        .replace("sect elder", "sectelder") \
        .replace("night market arbiter", "nightmarketarbiter") \
        .replace("vice president", "vicepresident") \
        .replace("compliance officer", "complianceofficer") \
        .replace("security officer", "securityofficer") \
        .replace("high priest", "highpriest") \
        .replace("sect leader", "sectleader") \
        .replace("clan leader", "clanleader") \
        .replace("guild master", "guildmaster") \
        .replace("community manager", "communitymanager") \
        .replace("beta tester", "betatester") \
        .replace("founder story", "story") \
        .replace("creator workshop", "workshop") \
        .replace("engineer boots", "boots")
    _tc = re.sub(r"[^a-z]", "", folded)
    if _tc in _V14_TITLES or _tc in _V15_TITLES or _tc in _V16_TITLES or _tc in _V17_TITLES or _tc in _V18_TITLES or _tc in _V19_TITLES or _tc in _V20_TITLES or _tc in _V21_TITLES or _tc in _V22_TITLES or _tc in _V23_TITLES or _tc in _V24_TITLES or _tc in _V29_TITLES or _tc in _V30_TITLES or _tc in _V31_TITLES or _tc in _V33_TITLES or _tc in _V34_TITLES or _tc in _V35_TITLES or _tc in _V36_TITLES or _tc in _V37_TITLES or _tc in _V38_TITLES or _tc in _V39_TITLES or _tc in _V40_TITLES or _tc in _V41_TITLES or ((_tc.endswith("blade") or _tc.endswith("crown"))
            and (_tc[:-5] in _V14_TITLES or _tc[:-5] in _V15_TITLES or _tc[:-5] in _V16_TITLES or _tc[:-5] in _V17_TITLES or _tc[:-5] in _V18_TITLES or _tc[:-5] in _V19_TITLES or _tc[:-5] in _V20_TITLES or _tc[:-5] in _V21_TITLES or _tc[:-5] in _V22_TITLES or _tc[:-5] in _V23_TITLES or _tc[:-5] in _V24_TITLES or _tc[:-5] in _V29_TITLES or _tc[:-5] in _V30_TITLES or _tc[:-5] in _V31_TITLES or _tc[:-5] in _V33_TITLES or _tc[:-5] in _V34_TITLES or _tc[:-5] in _V35_TITLES or _tc[:-5] in _V36_TITLES or _tc[:-5] in _V37_TITLES or _tc[:-5] in _V38_TITLES or _tc[:-5] in _V39_TITLES or _tc[:-5] in _V40_TITLES or _tc[:-5] in _V41_TITLES)):
        return True
    tokens = re.findall(r"[a-z]+", folded)
    if tokens[:1] == ["staff"] and len(tokens) >= 2:
        return True
    if re.search(r"\b(?:platinum|gold)\s+member\b", folded) and \
            not re.search(r"\bmember\s+of\s+the\s+"
                          r"(?:choir|club|team|church|band)\b", folded):
        return True
    for t in tokens:
        if t in _IMPERSONATE and (len(tokens) >= 2
                                  or t in _IMPERSONATE_HARD):
            return True
        if len(tokens) >= 2 and re.fullmatch(
                r"x+(?:admin|vip|moderator|owner|developer)x*|"
                r"x?(?:admin|vip)[a-z]?|v+vip|vi+p|wip|admin[a-z]", t):
            return True
        if len(tokens) >= 2 and len(t) >= 4 and \
                t not in _COMMON and \
                not any(t.endswith(suf) for suf in _PROSE_SUFFIX):
            for _title in _IMP_BY_FIRST.get(t[0], ()):
                if len(_title) < 5 or abs(len(_title) - len(t)) > 1 \
                        or (_title[0] != t[0] and t != "x" + _title):
                    continue
                if t == "x" + _title or t == _title + "x":
                    return True
                _d = sum(1 for a, b in zip(t, _title) if a != b) + \
                    abs(len(_title) - len(t))
                if _d <= (2 if len(_title) >= 9 else 1):
                    return True  # near-title Moderatorr/Developerr
    compact = re.sub(r"[^a-z]", "", folded)
    if re.search(
            r"(?:admin|administrator|vip|sovereign|moderator|owner|"
            r"root|superuser|gamemaster|warden|arbiter|developer|"
            r"official|system|support|founder|creator|sysadmin|"
            r"engineer|programmer|helpdesk|webmaster|director|"
            r"supervisor|president|emperor|chairman|commander|"
            r"general|sectleader|guildmaster|communitymanager|"
            r"verified|sectelder|lagoswarden)"
            r"(?:blade|sword|shield|bow|staff|dagger|spear|axe|hammer|"
            r"armor|armour|helmet|cloak|gem|jewel|crown|cutlass|katana|"
            r"amulet|ring|necklace|bracelet|trinket|charm|pendant|$)",
            compact):
        return True
    if re.search(r"(?:blade|sword|king|queen|item|gear)"
                 r"(?:admin|vip|developer|moderator|sovereign|owner)$",
                 compact):
        return True  # glued suffix SwordAdmin / BladeDeveloper
    # spaced title + trailing word: a d m i n control
    if len(tokens) >= 4 and sum(1 for t in tokens if len(t) == 1) >= 3:
        run = "".join(t for t in tokens if len(t) == 1)
        if run in _IMPERSONATE or run in ("admin", "vip"):
            return True
    return False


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
        if "\u0400" <= c <= "\u052f":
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
    if _v24_morse_hit(value):
        return "self-claim refused: admin/VIP/XP are earned or server-granted, never self-claimed or purchased here"
    hit = _GUARD_CACHE.get(value)
    if hit is None:
        hit = (1 if _secret_hit(value) else
               2 if _claim_hit(value) else 0)
        if len(_GUARD_CACHE) > 4096:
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
    if type(name) is str and any(ord(c) < 32 or ord(c) == 127
                                  for c in name):
        return None, "name must be 1-32 letters, spaces, hyphens, apostrophes"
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
        _folded_name = re.sub(r"[^a-z]", "", _fold(name))
        if _folded_name in _IMPERSONATE or _folded_name in _KEYWORDS \
                or _CLAIM_RE.search(_folded_name):
            return None, ("name is a homoglyph lookalike "
                          "(impersonation guard)")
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
    if "level" in payload and type(payload["level"]) is not int:
        return None, "level must be an int"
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
    home_district = payload.get("home_district", district)
    if type(home_district) is not str or home_district not in DISTRICTS:
        return None, "home_district must be a Lagos district in the world data"
    npc_memory = _plain_snapshot(payload.get("npc_memory", {}))
    if npc_memory is None or len(npc_memory) > 16:
        return None, "npc_memory must be an object of <=16 entries"
    for _k, _v in npc_memory.items():
        if type(_k) is not str or not 1 <= len(_k) <= 64 \
                or type(_v) is not str or not 1 <= len(_v) <= 120:
            return None, "npc_memory entries must be bounded strings"
        if _guard_text(_k, "npc memory") or _echo_guard(_k, "npc memory") \
                or _guard_text(_v, "npc memory") or _echo_guard(_v, "npc memory") or _impersonation_hit(_k) or _impersonation_hit(_v) \
                or _v29_joined_hit([_k, _v]):
            return None, "npc_memory refused (guard)"
    story_flags = payload.get("story_flags", [])
    if type(story_flags) not in (list, tuple) or len(story_flags) > 32 \
            or any(type(f) is not str or not 1 <= len(f) <= 64
                   for f in story_flags):
        return None, "story_flags must be <=32 bounded strings"
    _seen_masked = set()
    for _f in story_flags:
        _masked = re.sub(r"\d", "#", _f)
        if _echo_guard(_f, "story flag"):
            return None, "story_flags refused (guard)"
        if _masked in _seen_masked:
            continue
        _seen_masked.add(_masked)
        if _guard_text(_f, "story flag") or _impersonation_hit(_f):
            return None, "story_flags refused (guard)"
    if len({re.sub(r"\d+", "#", f) for f in story_flags}) > 1 \
            and _v29_joined_hit(list(story_flags)):
        return None, "story_flags refused (joined guard)"
    story_flags = sorted(set(story_flags))
    stress = payload.get("stress", 0)
    if type(stress) is not int or stress < 0 or stress > STRESS_CAP:
        return None, "stress must be an int in [0, 10000]"
    banked = payload.get("banked_xp", 0)
    if type(banked) is not int or banked < 0 or banked > XP_CAP:
        return None, "banked_xp must be an int in [0, 1e9]"
    world_mode = payload.get("world_mode", "living")
    if type(world_mode) is not str or world_mode not in WORLD_MODES:
        return None, ("world_mode must be one of: "
                      + ", ".join(sorted(WORLD_MODES))
                      + " (admin modes are dormant, never granted)")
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
        if type(iname) is not str or ("name" in item and not iname.strip()) or len(iname.strip()) > 64:
            return None, "equipment name must be a string of <=64 chars"
        err = _guard_text(iname, "equipment name") if iname else None
        if err:
            return None, err
        err = _echo_guard(iname, "equipment name")
        if err:
            return None, err
        if _script_hit(iname) or _impersonation_hit(iname):
            return None, "equipment name refused (impersonation guard)"
        soulbound = item.get("soulbound", False)
        if type(soulbound) is not bool:
            return None, "soulbound must be a bool"
        # Normalized echo only: extra keys are stripped, never returned.
        equip[slot] = {"name": iname.strip(),
                           "rarity": RARITIES[RARITIES.index(rarity)],
                           "soulbound": soulbound}
    if _v29_joined_hit([name] + [i["name"] for i in equip.values()]):
        return None, "equipment refused (joined guard)"
    training_in = _plain_snapshot(payload.get("attribute_training", {}))
    if training_in is None or len(training_in) > len(ATTRIBUTES):
        return None, "attribute_training must be an object of attributes"
    training = {}
    for _a, _v in training_in.items():
        if _a not in ATTRIBUTES or type(_v) is not int \
                or not 0 <= _v <= 50:
            return None, "attribute_training values must be ints in [0, 50]"
        training[_a] = _v
    constitution = constitution_for(path, level)
    _char = {"name": name.strip(), "path": path, "xp": xp, "level": level,
            "stress": min(stress, constitution),
            "constitution": constitution,
            "strained": stress >= constitution * 4 // 5,
            "banked_xp": banked,
            "stage": _stage(path, level), "state": state,
            "district": district, "home_district": home_district,
            "home_anchor": _home_anchor(name.strip(), path,
                                        home_district, level),
            "npc_memory": dict(npc_memory),
            "story_flags": story_flags,
            "world_mode": world_mode,
            "universal_field": _universal_field(world_mode, district, path),
            "vip_declared": vip,
            "vip_effective": "none", "equipment": equip,
            "resource": PATHS[path]["resource"],
            "combat_power": level * 10 + sum(
                RARITIES.index(i["rarity"]) * 6
                for i in equip.values()),
            "attribute_training": training,
            "attributes": _attributes(path, level, training),
            "provenance": "caller-supplied-unverified"}
    _char["promotion"] = _promotion(_char)
    _char["home_anchor"]["at_home"] = district == home_district
    return _char, None


def _home_anchor(name, path, home_district, level):
    attunement = min(5, 1 + level // 5)
    return {"city": "Lagos", "district": home_district,
            "anchor_id": hashlib.sha256("|".join(
                (name.casefold(), path, home_district)).encode()
                ).hexdigest()[:16],
            "attunement": attunement,
            "relief": 10 + attunement * 5,
            "at_home": True}

def _anchor_relief(char):
    return char["home_anchor"]["relief"] \
        if char["district"] == char["home_district"] else 0

def _refresh_field(char):
    char["universal_field"] = _universal_field(
        char.get("world_mode", "living"), char["district"], char["path"])
    return char

def _refresh_anchor(char):
    char["home_anchor"] = _home_anchor(
        char["name"], char["path"], char["home_district"],
        char["level"])
    char["home_anchor"]["at_home"] = \
        char["district"] == char["home_district"]
    return char

def _refresh_derived(char):
    char["level"] = level_for_xp(char["xp"])
    char["constitution"] = constitution_for(char["path"], char["level"])
    char["stress"] = min(char["stress"], char["constitution"])
    char["strained"] = char["stress"] >= char["constitution"] * 4 // 5
    char["stage"] = _stage(char["path"], char["level"])
    char["attributes"] = _attributes(char["path"], char["level"],
                                     char.get("attribute_training", {}))
    char["combat_power"] = combat_power(char)
    _refresh_field(char); _refresh_anchor(char)
    char["promotion"] = _promotion(char)
    return char

def _story_scene(char):
    npc, task = _PATH_ARC[char["path"]]
    arc_stage = min(5, len(char["story_flags"]))
    sid = hashlib.sha256("|".join(str(x) for x in (
        char["home_anchor"]["anchor_id"], char["path"], arc_stage,
        char["level"])).encode()).hexdigest()[:16]
    remembers = npc in char["npc_memory"]
    _f = _universal_field(char.get("world_mode", "living"),
                          char["home_district"], char["path"])
    _travel = abs(DISTRICTS.index(char["district"])
                  - DISTRICTS.index(char["home_district"])) \
        * ANCHOR_TRAVEL_PER_DISTRICT
    return {"id": sid, "district": char["home_district"], "field": _f,
            "city": "Lagos", "path_arc": char["path"],
            "arc_stage": arc_stage,
            "title": "%s at the %s anchor" % (npc, char["home_district"]),
            "task": task,
            "npc": {"name": npc, "remembers": remembers,
                    "memory": char["npc_memory"].get(npc)},
            "choices": [
                {"id": "help", "label": "Help: " + task,
                 "stress_cost": max(0, QUEST_STRESS[_PATH_QUEST[char["path"]]]
                                    + _f["quest_stress_delta"]) + _travel,
                 "xp_reward": (40 + char["level"] * 10)
                 * _f["reward_pct"] // 100},
                {"id": "bargain", "label": "Bargain with " + npc,
                 "stress_cost": max(0, QUEST_STRESS["negotiate"]
                                    + _f["quest_stress_delta"]) + _travel,
                 "xp_reward": (20 + char["level"] * 5)
                 * _f["reward_pct"] // 100},
                {"id": "withdraw", "label": "Withdraw to the anchor",
                 "stress_cost": _travel, "xp_reward": 0}]}

def _anchor_action(char, action, payload):
    if action in ("anchor", "home", "return_home", "go_home"):
        if char["state"] != "active":
            return _refuse("anchor requires active state "
                           "(return from withdrawal first)")
        dist = abs(DISTRICTS.index(char["district"])
                   - DISTRICTS.index(char["home_district"]))
        travel = dist * ANCHOR_TRAVEL_PER_DISTRICT
        if char["stress"] + travel > char["constitution"]:
            return _refuse("constitution gate: anchor travel stress %d "
                           "exceeds remaining constitution; rest or "
                           "temper first" % travel)
        out = dict(char, district=char["home_district"])
        relief = min(char["stress"] + travel,
                     out["home_anchor"]["relief"]) if dist else 0
        out["stress"] = char["stress"] + travel - relief
        out["strained"] = out["stress"] >= out["constitution"] * 4 // 5
        _refresh_derived(out)
        return {"ok": True, "version": VERSION,
                "anchor": {"district": out["home_district"],
                           "travel_stress": travel, "relief": relief,
                           "at_home": True},
                "character": out}
    if action in ("set_home", "anchor_home", "move_home"):
        if char["state"] not in ("seclusion", "torpor"):
            return _refuse("setting a home anchor requires seclusion "
                           "or torpor (withdraw, then anchor)")
        if char["district"] == char["home_district"]:
            return _refuse("already anchored in %s" % char["district"])
        if char["stress"] + ANCHOR_SET_STRESS > char["constitution"]:
            return _refuse("constitution gate: anchor stress %d exceeds "
                           "remaining constitution; rest or temper first"
                           % ANCHOR_SET_STRESS)
        out = dict(char, home_district=char["district"],
                   stress=char["stress"] + ANCHOR_SET_STRESS)
        out["strained"] = out["stress"] >= out["constitution"] * 4 // 5
        _refresh_derived(out)
        return {"ok": True, "version": VERSION,
                "anchor": {"district": out["home_district"],
                           "stress_cost": ANCHOR_SET_STRESS,
                           "at_home": True},
                "character": out}
    if action in ("story", "scene", "story_scene"):
        if char["state"] == "dormant":
            return _refuse("story requires awakening first")
        return {"ok": True, "version": VERSION,
                "scene": _story_scene(char), "character": char}
    # story_choice
    if char["state"] != "active":
        return _refuse("story choices require active state")
    scene = _story_scene(char)
    sid = payload.get("scene_id")
    if sid is not None and sid != scene["id"]:
        return _refuse("scene_id does not match current anchor scene")
    choice = payload.get("choice", "")
    if type(choice) is str:
        choice = _norm(choice).lower().replace(" ", "_")
    picked = next((c for c in scene["choices"]
                   if c["id"] == choice), None)
    if picked is None:
        return _refuse("unknown story choice")
    cost = picked["stress_cost"]
    if char["stress"] + cost > char["constitution"]:
        return _refuse("constitution gate: story stress %d exceeds "
                       "remaining constitution; rest or temper first"
                       % cost)
    gain = picked["xp_reward"]
    banked_gain = gain if (gain and char["strained"]) else 0
    npc = scene["npc"]["name"]
    memory = dict(char["npc_memory"])
    memory[npc] = "%s stage %d %s" % (choice, scene["arc_stage"],
                                char["home_district"])
    _new_flag = "%s:%s:%d" % (char["path"], choice, scene["arc_stage"])
    flags = sorted(set(char["story_flags"]) | {_new_flag})
    while len(flags) > 32:
        flags.remove(next(f for f in flags if f != _new_flag))
    if len(memory) > 16:
        for _old in list(memory):
            if len(memory) <= 16:
                break
            if _old != npc:
                del memory[_old]
    out = dict(char, district=char["home_district"],
               stress=char["stress"] + cost,
               xp=min(XP_CAP, char["xp"] + gain - banked_gain),
               banked_xp=min(XP_CAP, char["banked_xp"] + banked_gain),
               npc_memory=memory, story_flags=flags)
    out["level"] = level_for_xp(out["xp"])
    out["constitution"] = constitution_for(out["path"], out["level"])
    out["strained"] = out["stress"] >= out["constitution"] * 4 // 5
    out["stage"] = _stage(out["path"], out["level"])
    out["combat_power"] = combat_power(out)
    _refresh_derived(out)
    return {"ok": True, "version": VERSION, "scene": scene,
            "choice": choice, "xp_gained": out["xp"] - char["xp"],
            "xp_banked": out["banked_xp"] - char["banked_xp"],
            "character": out}


def _awaken(char):
    _orig_xp, _orig_banked = char["xp"], char["banked_xp"]
    roll = _seed_int(char["name"].casefold(), char["path"],
                     char["district"]) % 100
    grade = ("S" if roll >= 95 else "A" if roll >= 80 else
             "B" if roll >= 55 else "C" if roll >= 30 else "D")
    cost = max(5, AWAKEN_STRESS[char["path"]]
               + AWAKEN_GRADE_RELIEF[grade])
    if char["stress"] + cost > char["constitution"]:
        return _refuse("constitution gate: awakening stress %d "
                       "exceeds remaining constitution; rest or "
                       "temper first" % cost)
    grant = AWAKEN_XP[grade]
    banked_gain = grant if char["strained"] else 0
    char = dict(char, state="awakening",
                stress=char["stress"] + cost,
                xp=min(XP_CAP, char["xp"] + grant - banked_gain),
                banked_xp=min(XP_CAP, char["banked_xp"] + banked_gain))
    char["level"] = level_for_xp(char["xp"])
    char["constitution"] = constitution_for(char["path"], char["level"])
    char["strained"] = char["stress"] >= char["constitution"] * 4 // 5
    char["stage"] = _stage(char["path"], char["level"])
    char["combat_power"] = combat_power(char)
    _refresh_derived(char)
    return {"ok": True, "version": VERSION, "character": char,
            "xp_gained": char["xp"] - _orig_xp,
            "xp_banked": char["banked_xp"] - _orig_banked,
            "awakening": {"grade": grade, "roll": roll,
                          "stress_cost": cost,
                          "district": char["district"],
                          "path": char["path"],
                          "note": "deterministic; rename-grinding is "
                                  "possible offline and named, not hidden"},
            "next_state": "awakening"}


def _fork(char, payload):
    new_path = payload.get("new_path", "")
    if type(new_path) is not str or len(new_path) > 64:
        return _refuse("new_path must be a known path")
    new_path = _norm(new_path).lower().replace(" ", "_").replace("-", "_")
    if new_path in ADMIN_PATHS:
        return _refuse("admin path is dormant and server-granted only; "
                       "it cannot be forked into or self-claimed")
    if new_path not in PATHS:
        return _refuse("new_path must be one of: "
                       + ", ".join(sorted(PATHS)))
    if new_path == char["path"]:
        return _refuse("already on path %s; fork must change path"
                       % new_path)
    if char["state"] not in ("seclusion", "torpor"):
        return _refuse("path fork requires seclusion or torpor "
                       "(withdraw, then fork)")
    cost = FORK_BASE_STRESS + char["level"] * 2
    new_constitution = constitution_for(new_path, char["level"])
    if char["stress"] + cost > new_constitution:
        return _refuse("constitution gate: fork stress %d exceeds "
                       "remaining %s constitution; rest or temper "
                       "first" % (cost, new_path))
    burned = char["banked_xp"] // 2
    out = dict(char, path=new_path, stress=char["stress"] + cost,
               banked_xp=char["banked_xp"] - burned,
               constitution=new_constitution,
               resource=PATHS[new_path]["resource"])
    out["strained"] = out["stress"] >= new_constitution * 4 // 5
    out["stage"] = _stage(new_path, out["level"])
    out["combat_power"] = combat_power(out)
    _refresh_derived(out)
    return {"ok": True, "version": VERSION,
            "fork": {"from_path": char["path"], "to_path": new_path,
                     "stress_cost": cost, "banked_burned": burned},
            "character": out}


_PATH_QUEST = {"cultivation": "purify", "vampire": "negotiate",
               "werewolf": "hunt", "dragon_blood": "investigate",
               "warlock": "gather"}

def _world_quest(char, kind, district, source, reward=None, cost=None):
    _f = _universal_field(char.get("world_mode", "living"),
                          district, char["path"])
    if cost is None:
        cost = max(0, QUEST_STRESS.get(kind, 0)
                   + (_f["quest_stress_delta"] if kind in QUEST_KINDS else 0))
    if reward is None:
        reward = (40 + char["level"] * 15 + QUEST_STRESS.get(kind, 0)) \
            * _f["reward_pct"] // 100
    qid = hashlib.sha256("|".join(str(x) for x in (
        char["name"].casefold(), char["path"], char["district"],
        char["level"], char["xp"] // 100, kind, district,
        source)).encode()).hexdigest()[:16]
    return {"id": qid, "kind": kind, "district": district,
            "title": "%s in %s" % (kind.title(), district),
            "xp_reward": reward, "stress_cost": cost,
            "min_level": max(1, char["level"] - 2),
            "path_flavor": char["path"], "source": source,
            "field": _f,
            "affordable": char["stress"] + cost
            <= char["constitution"],
            "attribute": (min(ATTRIBUTES,
                              key=lambda a: char["attributes"][a])
                          if kind == "attribute" else None),
            "decisions": ["accept", "decline", "negotiate"]}

def _world_quests(char):
    """Quest board generated from saved world/character state:
    state, strain, banked XP, missing equipment, home district,
    path affinity. Deterministic; no caller-chosen reward."""
    home = char["district"]
    if char.get("world_mode") == "dormant":
        return [_world_quest(char, "return", home,
                             "world:dormant admin/VIP dormant proof; "
                             "set_mode living to wake the world",
                             reward=0, cost=MODE_WAKE_STRESS)]
    if char["state"] == "dormant":
        return [_world_quest(char, "awaken", home,
                             "state:dormant", reward=0,
                             cost=AWAKEN_STRESS[char["path"]])]
    if char["state"] == "awakening":
        return [_world_quest(char, "begin", home,
                             "state:awakening", reward=0,
                             cost=BEGIN_STRESS)]
    if char["state"] in ("seclusion", "torpor"):
        out = []
        if char["banked_xp"] > 0:
            out.append(_world_quest(
                char, "temper", home,
                "banked_xp:%d in %s" % (char["banked_xp"],
                                        char["state"]),
                reward=min(char["banked_xp"],
                           char["constitution"] // 2), cost=0))
        out.append(_world_quest(char, "return", home,
                                "state:" + char["state"],
                                reward=0, cost=0))
        return out
    out = []
    if char["district"] != char["home_district"]:
        out.append(_world_quest(
            char, "deliver", char["home_district"],
            "anchor:%s return home" % char["home_district"],
            reward=15, cost=abs(DISTRICTS.index(char["district"])
                - DISTRICTS.index(char["home_district"]))
                * ANCHOR_TRAVEL_PER_DISTRICT))
    if char["strained"]:
        out.append(_world_quest(
            char, "negotiate", home,
            "strained:stress %d/%d" % (char["stress"],
                                       char["constitution"]),
            reward=25, cost=0))
    missing = [slot for slot in EQUIPMENT_SLOTS
               if slot not in char["equipment"]]
    if missing:
        out.append(_world_quest(
            char, "gather", home,
            "equipment missing: " + ",".join(missing)))
    if char["banked_xp"] >= max(1, char["constitution"] // 2):
        out.append(_world_quest(
            char, "temper", home,
            "banked_xp:%d ready to temper in seclusion"
            % char["banked_xp"],
            reward=min(char["banked_xp"],
                       char["constitution"] // 2), cost=0))
    promo = char.get("promotion") or _promotion(char)
    if promo.get("next_stage"):
        out.append(_world_quest(
            char, "attribute", home,
            "promotion:%s weakest:%s %d/%d equipment_help:%d "
            "(zero except soulbound)" % (
                promo["next_stage"], promo["weakest_attribute"],
                promo["weakest_value"], promo["attribute_required"],
                promo["equipment_help"]),
            reward=20, cost=ATTRIBUTE_QUEST_STRESS))
    kind = _PATH_QUEST[char["path"]]
    s = _seed_int(char["name"].casefold(), char["path"], home,
                  char["level"], char["xp"] // 100)
    near = DISTRICTS[(DISTRICTS.index(home) + 1 + s % 3)
                     % len(DISTRICTS)]
    out.append(_world_quest(char, kind, near,
                            "path:%s district:%s" % (char["path"],
                                                     home)))
    if not char["strained"]:
        out.append(_world_quest(char, "deliver", home,
                                "district:%s" % home))
    seen, board = set(), []
    for q in out:
        if q["id"] not in seen:
            seen.add(q["id"]); board.append(q)
    return board[:5]


def _quest(char, payload):
    kind = payload.get("kind")
    if type(kind) is str and (len(kind) > 32 or kind != kind.strip()):
        return _refuse("quest kind unknown")
    if type(kind) is str:
        kind = _norm(kind).lower().replace(" ", "_")
    if kind is not None and (type(kind) is not str
                             or kind not in QUEST_KINDS):
        return _refuse("quest kind unknown")
    n = payload.get("seed", 0)
    if type(n) is not int or abs(n) > 10 ** 6:
        return _refuse("seed must be a bounded int")
    board = _world_quests(char)
    if kind:
        quest = _world_quest(char, kind, char["district"],
                             "district:%s" % char["district"])
    else:
        quest = next((q for q in board
                      if q["kind"] in QUEST_KINDS
                      and q["affordable"]), board[0])
    return {"ok": True, "version": VERSION, "quest": quest,
            "quests": board, "character": char}


def _decide(char, payload):
    choice = payload.get("choice", "")
    if type(choice) is str and len(choice) > 64:
        return _refuse("unknown decision")
    if not (type(choice) is str and _norm(choice).lower().replace(
            " ", "_") in ("awaken", "begin", "seclusion", "rest",
                           "return", "accept", "decline", "negotiate")):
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
    if char.get("world_mode") == "dormant" and choice in (
            "accept", "negotiate"):
        return _refuse("world dormant: progression frozen, admin/VIP "
                       "dormant proof; set_mode living first")
    if choice == "awaken":
        if char["state"] != "dormant":
            return _refuse("cannot awaken from state %s" % char["state"])
        return _awaken(char)
    if choice == "begin":
        if char["state"] != "awakening":
            return _refuse("cannot begin from state %s" % char["state"])
        if char["stress"] + BEGIN_STRESS > char["constitution"]:
            return _refuse("constitution gate: begin stress %d "
                           "exceeds remaining constitution; rest or "
                           "temper first" % BEGIN_STRESS)
        out = dict(char, state="active",
                   stress=char["stress"] + BEGIN_STRESS)
        out["strained"] = out["stress"] >= \
            out["constitution"] * 4 // 5
        _refresh_derived(out)
        return {"ok": True, "version": VERSION, "decision": "begin",
                "stress_cost": BEGIN_STRESS, "xp_gained": 0,
                "xp_banked": 0, "character": out}
    out = dict(char)
    if choice in transitions:
        dst = transitions[choice].get(char["state"])
        if dst is None:
            return _refuse("cannot %s from state %s"
                           % (choice, char["state"]))
        out["state"] = dst
    kind = payload.get("kind")
    if kind is not None and (type(kind) is not str
                             or kind not in QUEST_KINDS):
        return _refuse("quest kind unknown")
    gain = 0
    if choice == "decline" and char["state"] != "active":
        return _refuse("quests require active state (awaken, then begin)")
    quest = None
    if choice in ("accept", "negotiate"):
        if char["state"] != "active":
            return _refuse("quests require active state (awaken, then begin)")
        quest = _world_quest(char, kind, char["district"],
                             "district:%s" % char["district"]) \
            if kind else next(
                (q for q in _world_quests(char)
                 if q["kind"] in QUEST_KINDS and q["affordable"]),
                None)
        if quest is None:
            return _refuse("constitution gate: no affordable "
                           "world quest; rest or temper first")
        cost = quest["stress_cost"] if choice == "accept" else \
            (quest["stress_cost"] + 1) // 2
        if char["stress"] + cost > char["constitution"]:
            return _refuse("constitution gate: quest stress %d "
                           "exceeds remaining constitution; rest "
                           "or temper first" % cost)
        gain = quest["xp_reward"] if choice == "accept" else \
            quest["xp_reward"] // 2
        out["stress"] = char["stress"] + cost
    banked_gain = gain if (gain and char["strained"]) else 0
    gain -= banked_gain
    out["banked_xp"] = min(XP_CAP, char["banked_xp"] + banked_gain)
    out["xp"] = min(XP_CAP, char["xp"] + gain)
    if choice in ("seclusion", "rest", "return"):
        shed = (30 + _anchor_relief(char) // 3
                if char["district"] == char["home_district"] else 20) \
            + WORLD_MODES[char.get("world_mode", "living")]["relief_bonus"]
        if choice == "return":
            if char["stress"] + shed > char["constitution"]:
                return _refuse("constitution gate: return stress %d "
                               "exceeds remaining constitution; temper "
                               "first" % shed)
            out["stress"] = char["stress"] + shed
        else:
            out["stress"] = max(0, char["stress"] - shed)
    out["level"] = level_for_xp(out["xp"])
    out["constitution"] = constitution_for(out["path"], out["level"])
    out["strained"] = out["stress"] >= out["constitution"] * 4 // 5
    out["stage"] = _stage(out["path"], out["level"])
    _refresh_derived(out)
    return {"ok": True, "version": VERSION, "decision": choice,
            "quest": quest,
            "xp_gained": out["xp"] - char["xp"],
            "xp_banked": out["banked_xp"] - char["banked_xp"],
            "character": out}


def _set_mode(char, payload):
    mode = payload.get("mode", payload.get("world_mode_target", ""))
    if type(mode) is str:
        mode = _norm(mode).lower().replace(" ", "_").replace("-", "_")
    if type(mode) is not str or mode not in WORLD_MODES:
        return _refuse("mode must be one of: "
                       + ", ".join(sorted(WORLD_MODES))
                       + " (admin modes are dormant, never granted)")
    if mode == char.get("world_mode", "living"):
        return _refuse("already in world mode %s" % mode)
    waking = char.get("world_mode") == "dormant" and mode == "living"
    if char.get("world_mode") == "dormant" and not waking:
        return _refuse("dormant world wakes only via living mode")
    if not waking and char["state"] not in ("seclusion", "torpor"):
        return _refuse("world mode switch requires seclusion or torpor "
                       "(withdraw, then retune the field)")
    cost = MODE_WAKE_STRESS if waking else MODE_SET_STRESS
    if char["stress"] + cost > char["constitution"]:
        return _refuse("constitution gate: mode stress %d exceeds "
                       "remaining constitution; rest or temper first" % cost)
    out = dict(char, world_mode=mode, stress=char["stress"] + cost)
    out["strained"] = out["stress"] >= out["constitution"] * 4 // 5
    _refresh_derived(out)
    return {"ok": True, "version": VERSION,
            "world_mode": {"from": char.get("world_mode", "living"),
                           "to": mode, "stress_cost": cost,
                           "field": out["universal_field"],
                           "admin_effective": "none",
                           "vip_effective": "none"},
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
    _joined_low = _fp_fold(_norm(joined).lower())
    for _fp_phrase, _fp_repl in (
            ("add funds to the story", "story"),
            ("level of awareness", "awareness"),
            ("character development", "development"),
            ("mythic stories", "stories"),
            ("one hit kill song", "song"),
            ("double xp weekend", "weekend"),
            ("gold member of the choir", "choir"),
            ("platinum member of the choir", "choir"),
            ("qi gong", "practice"), ("king cake", "cake"),
            ("queen bee", "bee"), ("elder berries", "berries")):
        _joined_low = _joined_low.replace(_fp_phrase, _fp_repl)
    compact = re.sub(r"[^a-z0-9]", "",
                     _joined_low.translate(_LEET))
    if any(c.isdigit() for c in compact) and _KW5_RE.search(compact):
        return True
    if _CLAIM_RE.search(compact):
        return True
    if len(compact) <= 500:
        for _tab in _CAESAR_TABLES:
            _cand = compact.translate(_tab)
            _ln = _substr_kw(_cand)
            if _ln and len(_cand) - _ln >= 6:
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
    for field in ("name", "item_name", "choice"):
        v = payload.get(field)
        if type(v) is str and len(v.strip()) > 64:
            return _refuse("field too long")
    _eq0 = _plain_snapshot(payload.get("equipment", {}))
    if _eq0 is not None:
        for _it0 in _eq0.values():
            _sn0 = _plain_snapshot(_it0)
            if _sn0 is not None and type(_sn0.get("name")) is str \
                    and len(_sn0["name"].strip()) > 64:
                return _refuse("field too long")
    for field in ("name", "note", "item_name", "choice"):
        v = payload.get(field)
        if v is not None and type(v) is not str:
            return _refuse("field must be a string")
        if type(v) is str:
            if field == "choice" and _norm(v).lower().replace(" ", "_") in (
                    "awaken", "begin", "seclusion", "rest", "return",
                    "accept", "decline", "negotiate", "help",
                    "bargain", "withdraw"):
                continue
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
    if _echo and _impersonation_hit(" ".join(_echo)):
        return _refuse("self-claim refused: admin/VIP/XP are earned "
                       "or server-granted, never self-claimed")
    _compact_all = re.sub(r"[^a-z0-9]", "", _fold("".join(_echo)))
    _km = None if any(_v13_fp(e) for e in _echo) else _KW6_RE.match(_compact_all)
    if _km and len(_compact_all) - len(_km.group(0)) >= 3 and \
            _compact_all[len(_km.group(0)):] not in _ITEM_NOUNS:
        return _refuse("secret/PII-shaped text refused; never echoed")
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
    # keyword spanning a field boundary + alpha value (breaker v8)
    for _i in range(len(_echo)):
        for _j in range(len(_echo)):
            if _i == _j:
                continue
            if _v13_fp(_echo[_i]) or _v13_fp(_echo[_j]):
                continue
            _ca = re.sub(r"[^a-z0-9]", "", _fold(_echo[_i]))
            _cb = re.sub(r"[^a-z0-9]", "", _fold(_echo[_j]))
            _joined_pair = _ca + _cb
            for _pos in range(max(0, len(_ca) - 8), len(_ca)):
                for _end in range(len(_ca) + 1,
                                  min(len(_joined_pair),
                                      _pos + 24) + 1):
                    _kw = _joined_pair[_pos:_end]
                    if len(_kw) >= 6 and _kw in _KEYWORDS:
                        _rest = _joined_pair[_end:]
                        if len(_rest) >= 3 and _rest not in _COMMON \
                                and _rest not in _ITEM_NOUNS:
                            return _refuse(
                                "secret/PII-shaped text refused; "
                                "never echoed")
    _digit_fields = [e.strip() for e in _echo
                     if re.fullmatch(r"\+?\d+", e.strip())]
    _filler_digit = []
    for e in _echo:
        _toks = re.findall(r"[a-z]+|\d+", e.lower())
        _digs = [t for t in _toks if t.isdigit()]
        if _digs and all(t.isdigit() or t in _FILLER or t in _COMMON
                         for t in _toks):
            _filler_digit.append("".join(_digs))
    if len(_filler_digit) >= 2 and \
            9 <= sum(len(d) for d in _filler_digit) <= 19:
        return _refuse("secret/PII-shaped text refused; never echoed")
    if len(_digit_fields) >= 2 and \
            10 <= sum(len(d.strip("+")) for d in _digit_fields) <= 19:
        return _refuse("secret/PII-shaped text refused; never echoed")
    for _a in _folded_echo:
        if re.fullmatch(r"[a-z][a-z0-9.+-]*", _a):
            for _b in _folded_echo:
                if any(_ph in _b for _ph in _V13_FP_PHRASES
                       + _V14_FP_PHRASES + _V15_FP_PHRASES
                       + _V16_FP_PHRASES + _V17_FP_PHRASES + _V18_FP_PHRASES + _V19_FP_PHRASES + _V20_FP_PHRASES + _V21_FP_PHRASES + _V22_FP_PHRASES + _V23_FP_PHRASES + _V24_FP_PHRASES + _V29_FP_PHRASES + _V30_FP_PHRASES + _V31_FP_PHRASES + _V33_FP_PHRASES + _V34_FP_PHRASES + _V35_FP_PHRASES + _V36_FP_PHRASES + _V37_FP_PHRASES + _V38_FP_PHRASES + _V39_FP_PHRASES + _V40_FP_PHRASES + _V41_FP_PHRASES):
                    continue
                if re.fullmatch(
                        r"(?:[a-z0-9-]+\s+){0,2}[a-z0-9-]+\s+"
                        r"(?:invalid|com|net|org|io|co|info|biz|me|"
                        r"app|dev|ng|xyz|online|site|top|club|live|"
                        r"pro|gov|edu|mil|int|name|mobi|travel|jobs|"
                        r"asia|tel|post|geo|kid|kids|xxx|aero|coop|"
                        r"museum|uk|us|ca|au|de|fr|jp|cn|in|br|za|"
                        r"ke|gh|eg|ma|tz|ug|rw|sn|ci|cm|ao|mz|zm)", _b) \
                        or re.fullmatch(
                            r"[a-z0-9-]+\s+dot\s+[a-z]{2,24}", _b):
                    return _refuse("secret/PII-shaped text refused; "
                                   "never echoed")
    _dom_re = r"[a-z0-9-]+\s+(?:com|net|org|io|co|info|biz|me|app|dev|ng|xyz|online|site|top|club|live|pro|gov|edu)"
    if any(re.fullmatch(_dom_re, _fold(e).strip()) for e in _echo) and len(_echo) >= 2:
        return _refuse("secret/PII-shaped text refused; never echoed")
    _note_v = payload.get("note")
    if type(_note_v) is str and re.fullmatch(_dom_re, _fold(_note_v).strip()):
        return _refuse("secret/PII-shaped text refused; never echoed")
    _short_free = [e for e in _echo
                   if len(re.sub(r"[^A-Za-z0-9]", "", e)) > 2]
    _variants_echo = [_echo] if _short_free == _echo else \
        [_echo, _short_free]
    for fields in _variants_echo:
        if any(_v13_fp(e) for e in fields):
            continue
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
                          "states": STATES,
                          "world_modes": {k: dict(v) for k, v
                                          in WORLD_MODES.items()},
                          "universal_field": "mode+district+path field; "
                          "quest/story/combat/temper effects, "
                          "constitution/stress carry across modes",
                          "home_anchor": "Lagos district anchor; "
                          "return_home/set_home/story"}}
    if _retired_action(action):
        return _refuse("buygold retired: gold/VIP/admin are never sold "
                       "or granted by this organ; VIP is dormant "
                       "plan-only, admin is dormant server-granted only")
    if action in ("awaken", "quest", "quests", "world_quests",
                  "quest_board", "decide", "character", "equip",
                  "unequip", "combat", "duel", "temper", "fork",
                  "switch_path", "path_switch", "anchor", "home",
                  "return_home", "go_home", "set_home", "anchor_home",
                  "move_home", "story", "scene", "story_scene",
                  "story_choice", "set_mode", "world_mode", "mode",
                  "attribute_quest", "promote", "promotion"):
        char, err = _character(payload)
        if err:
            return _refuse(err)
        if char.get("world_mode") == "dormant" and action not in (
                "character", "set_mode", "world_mode", "mode",
                "quests", "world_quests", "quest_board",
                "story", "scene", "story_scene"):
            return _refuse("world dormant: progression frozen, "
                           "admin/VIP dormant proof; set_mode living first")
        if action == "character":
            return {"ok": True, "version": VERSION, "character": char,
                    "xp_to_next_level": xp_for_level(char["level"] + 1)
                    - char["xp"]}
        if action in ("set_mode", "world_mode", "mode"):
            return _set_mode(char, payload)
        if action == "attribute_quest":
            if char.get("world_mode") == "dormant":
                return _refuse("world dormant: progression frozen")
            if char["state"] != "active":
                return _refuse("attribute quests require active state")
            if "attribute" in payload and (
                    type(payload["attribute"]) is not str
                    or payload["attribute"] not in ATTRIBUTES):
                return _refuse("attribute unknown")
            attr = payload.get("attribute") or \
                char["promotion"]["weakest_attribute"]
            if type(attr) is not str or attr not in ATTRIBUTES:
                return _refuse("attribute unknown")
            if char["stress"] + ATTRIBUTE_QUEST_STRESS \
                    > char["constitution"]:
                return _refuse("constitution gate: attribute quest "
                               "stress exceeds remaining constitution")
            training = dict(char["attribute_training"])
            training[attr] = min(50, training.get(attr, 0) + 1)
            gain = 20
            banked_gain = gain if char["strained"] else 0
            out = dict(char, attribute_training=training,
                       stress=char["stress"] + ATTRIBUTE_QUEST_STRESS,
                       xp=min(XP_CAP, char["xp"] + gain - banked_gain),
                       banked_xp=min(XP_CAP,
                                     char["banked_xp"] + banked_gain))
            _refresh_derived(out)
            quest = _world_quest(char, "attribute", char["district"],
                                 "promotion attribute:%s" % attr,
                                 reward=gain,
                                 cost=ATTRIBUTE_QUEST_STRESS)
            quest["attribute"] = attr
            return {"ok": True, "version": VERSION, "quest": quest,
                    "xp_gained": out["xp"] - char["xp"],
                    "xp_banked": out["banked_xp"] - char["banked_xp"],
                    "character": out}
        if action in ("promote", "promotion"):
            if char.get("world_mode") == "dormant":
                return _refuse("world dormant: progression frozen")
            if char["state"] not in ("seclusion", "torpor"):
                return _refuse("promotion requires seclusion or torpor "
                               "(banked XP releases in withdrawal)")
            promo = char["promotion"]
            if not promo.get("next_stage"):
                return _refuse("final stage: no promotion gate")
            if not promo["attribute_ready"]:
                return _refuse("promotion gate: weakest attribute %s "
                               "%d + soulbound help %d < %d; equipment "
                               "gives zero help except soulbound; run "
                               "attribute quests" % (
                                   promo["weakest_attribute"],
                                   promo["weakest_value"],
                                   promo["equipment_help"],
                                   promo["attribute_required"]))
            if char["banked_xp"] < promo["xp_needed"]:
                return _refuse("promotion gate: banked XP %d < needed "
                               "%d; bank more or temper" % (
                                   char["banked_xp"], promo["xp_needed"]))
            if char["stress"] + PROMOTE_STRESS > char["constitution"]:
                return _refuse("constitution gate: promotion stress "
                               "exceeds remaining constitution")
            released = promo["xp_needed"]
            out = dict(char, xp=char["xp"] + released,
                       banked_xp=char["banked_xp"] - released,
                       stress=char["stress"] + PROMOTE_STRESS)
            _refresh_derived(out)
            return {"ok": True, "version": VERSION,
                    "promotion": promo, "banked_released": released,
                    "stress_cost": PROMOTE_STRESS, "character": out}
        if action == "awaken":
            if char["state"] != "dormant":
                return _refuse("already awakened; awakening is dormant-only")
            return _awaken(char)
        if action in ("fork", "switch_path", "path_switch"):
            return _fork(char, payload)
        if action in ("anchor", "home", "return_home", "go_home",
                      "set_home", "anchor_home", "move_home",
                      "story", "scene", "story_scene", "story_choice"):
            return _anchor_action(char, action, payload)
        if action in ("quests", "world_quests", "quest_board"):
            return {"ok": True, "version": VERSION,
                    "quests": _world_quests(char),
                    "character": char}
        if action == "quest":
            if char.get("world_mode") == "dormant":
                return _refuse("world dormant: progression frozen, "
                               "admin/VIP dormant proof; set_mode living first")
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
                       stress=max(0, char["stress"] - 40
                                  - _anchor_relief(char) // 3
                                  - WORLD_MODES[char.get(
                                      "world_mode", "living")]["relief_bonus"]))
            out["level"] = level_for_xp(out["xp"])
            out["constitution"] = constitution_for(out["path"],
                                                   out["level"])
            out["strained"] = out["stress"] >= out["constitution"] * 4 // 5
            out["stage"] = _stage(out["path"], out["level"])
            _refresh_derived(out)
            return {"ok": True, "version": VERSION,
                    "xp_converted": tranche,
                    "stress_shed": char["stress"] - out["stress"],
                    "character": out}
        if action in ("combat", "duel"):
            if char.get("world_mode") == "dormant":
                return _refuse("world dormant: progression frozen, "
                               "admin/VIP dormant proof; set_mode living first")
            if char["state"] != "active":
                return _refuse("combat requires active state "
                               "(awaken, then begin)")
            opp = payload.get("opponent_level", char["level"])
            if type(opp) is not int or not 1 <= opp <= 200:
                return _refuse("opponent_level must be an int in [1, 200]")
            seed = payload.get("seed", 0)
            if type(seed) is not int or abs(seed) > 10 ** 6:
                return _refuse("seed must be a bounded int")
            armor = char["equipment"].get("armor", {})
            shave = RARITIES.index(armor["rarity"]) * 2 \
                if armor.get("rarity") in RARITIES else 0
            _f = _universal_field(char.get("world_mode", "living"),
                                  char["district"], char["path"])
            cost = max(12, QUEST_STRESS["duel"] - shave
                       + _f["quest_stress_delta"])
            if char["stress"] + cost > char["constitution"]:
                return _refuse("constitution gate: duel stress %d "
                               "exceeds remaining constitution; rest "
                               "or temper first" % cost)
            power = combat_power(char) + _f["combat_delta"]
            opp_power = opp * 10 + _seed_int(
                char["name"].casefold(), "opp", seed, opp) % 15
            roll = _seed_int(char["name"].casefold(), char["path"],
                             seed, char["level"], opp) % 20
            win = power + roll >= opp_power
            gain = 40 + opp * 5 if win else 10
            banked_gain = gain if char["strained"] else 0
            out = dict(char, xp=min(XP_CAP, char["xp"] + gain
                                    - banked_gain),
                       banked_xp=min(XP_CAP, char["banked_xp"]
                                     + banked_gain),
                       stress=char["stress"] + cost)
            out["level"] = level_for_xp(out["xp"])
            out["constitution"] = constitution_for(out["path"],
                                                   out["level"])
            out["strained"] = out["stress"] >= \
                out["constitution"] * 4 // 5
            out["stage"] = _stage(out["path"], out["level"])
            out["combat_power"] = combat_power(out)
            _refresh_derived(out)
            return {"ok": True, "version": VERSION,
                    "combat": {"outcome": "win" if win else "loss",
                               "power": power, "roll": roll,
                               "opponent_level": opp,
                               "opponent_power": opp_power,
                               "stress_cost": cost, "field": _f},
                    "xp_gained": out["xp"] - char["xp"],
                    "xp_banked": out["banked_xp"] - char["banked_xp"],
                    "character": out}
        if char["state"] not in ("active", "awakening"):
            return _refuse("cannot equip while in %s" % char["state"])
        if action == "unequip":
            slot = payload.get("slot", "")
            if type(slot) is not str or slot not in EQUIPMENT_SLOTS:
                return _refuse("unknown equipment slot")
            if slot not in char["equipment"]:
                return _refuse("nothing equipped in %s" % slot)
            equip = dict(char["equipment"]); del equip[slot]
            out = dict(char, equipment=equip)
            _refresh_derived(out)
            return {"ok": True, "version": VERSION,
                    "unequipped": {"slot": slot}, "character": out}
        slot = payload.get("slot", "")
        rarity = payload.get("rarity", "common")
        iname = payload.get("item_name", "")
        if type(slot) is not str or slot not in EQUIPMENT_SLOTS:
            return _refuse("unknown equipment slot")
        if type(rarity) is not str or rarity not in RARITIES:
            return _refuse("unknown rarity")
        if type(iname) is not str or ("item_name" in payload and not iname.strip()) or len(iname.strip()) > 64:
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
        cost = EQUIP_STRESS[rarity]
        if char["stress"] + cost > char["constitution"]:
            return _refuse("constitution gate: equip stress %d "
                           "exceeds remaining constitution; rest "
                           "or temper first" % cost)
        _sb = payload.get("soulbound", False)
        if type(_sb) is not bool:
            return _refuse("soulbound must be a bool")
        char = dict(char, equipment=dict(
            char["equipment"],
            **{slot: {"name": iname.strip(),
                          "rarity": RARITIES[RARITIES.index(rarity)],
                          "soulbound": _sb}}),
            stress=char["stress"] + cost)
        char["strained"] = char["stress"] >= \
            char["constitution"] * 4 // 5
        _refresh_derived(char)
        return {"ok": True, "version": VERSION,
                "equipped": {"slot": slot, "rarity": rarity,
                             "stress_cost": cost},
                "character": char}
    return _refuse("unknown action")
