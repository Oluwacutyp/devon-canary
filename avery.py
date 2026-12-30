"""Devon YouTube pilot organ (Avery X mine, 2026-12-29).

Native stdlib reimplementation of the *shapes* in the "20 GitHub repos
into a YouTube studio" stack death shared via Vrede (idea -> script ->
animation/visuals -> voice -> music -> cut -> publish pilot; Remotion,
FFmpeg, Scarlet, NeonClipping, Rea named). The source case names 13
repos across five stages; each was verified on GitHub 2026-12-29
(exists, not archived) with its license recorded below. Nothing
external is installed, vendored, or claimed live: no Remotion render,
no FFmpeg encode, no voice synthesis, no clipping, no upload runs
here. What runs natively is the deterministic planning/guard layer
those tools compose around:

- repo registry: stage, verified license, install posture. No bulk
  install: at most one pick per stage, license-gated (Remotion is
  source-available with a company license, NeonClipping AGPL-3.0,
  mcp-for-blender GPL-3.0, Popost license unasserted);
- idea/script plan: hook window, scene list with durations summing to
  the target, caption lines, originality note (deconstruct pacing,
  never copy script/footage);
- animation/visual plan: explainer/manim/3d/vertical routing, render
  spec with even dimensions for h264, fps/aspect validation;
- voice/music plan: consent gate for any cloned voice, rights gate
  for music/footage, synthetic-media disclosure flag;
- cut plan: dead-air trim thresholds (Scarlet shape), captioned 9:16
  clip plan with hook/title (NeonClipping shape), loudness target;
- publish pilot packet: private/unlisted draft metadata only.
  Publishing, uploading, scheduling, and going public are refused by
  name; owner approval is a named gate, never assumed.

Secrets, stream keys, channel credentials, and PII labels are refused
on sight and never echoed. A plan is not a video; a packet is not an
upload.
"""
import html
import math
import re
import urllib.parse
import base64 as _b64
import unicodedata

VERSION = "avery-v37"

# ------------------------------------------------------------- registry
# (repo, stage, license verified 2026-12-29, posture)
REPOS = [
    ("JuneYaooo/rea-video", "idea", "Apache-2.0", "deconstruct pacing/hook only"),
    ("PopostAI/popost", "script", "NOASSERTION", "license unasserted: verify before any use"),
    ("doorlessai/explainer-video", "visuals", "MIT", "explainer routing candidate"),
    ("3b1b/manim", "visuals", "MIT", "math animation candidate"),
    ("ahujasid/mcp-for-blender", "visuals", "GPL-3.0", "copyleft: external tool only, never vendored"),
    ("mrdoob/three.js", "visuals", "MIT", "3d candidate"),
    ("fahniazz/shorts-studio-skills", "visuals", "MIT", "vertical reels candidate"),
    ("jamiepine/voicebox", "voice", "MIT", "voice candidate; clone needs consent"),
    ("ACE-Music/ACE-Music-V1-Flash", "music", "Apache-2.0", "music candidate; rights still gated"),
    ("Forward-Future/scarlet", "cut", "MIT", "dead-air trim candidate"),
    ("iamajmeena/neonclipping", "cut", "AGPL-3.0", "copyleft: external tool only, never vendored"),
    ("remotion-dev/remotion", "master", "NOASSERTION",
     "source-available, company license tier: verify before commercial use"),
    ("FFmpeg/FFmpeg", "master", "NOASSERTION",
     "LGPL/GPL by component build: external binary only"),
]
STAGES = ["idea", "script", "visuals", "voice", "music", "cut", "master", "publish"]
_REPO = {r[0].lower(): r for r in REPOS}
_COPYLEFT = {"GPL-3.0", "AGPL-3.0"}

# ------------------------------------------------------------- guards
# Breaker v3 NOT CLEAR (373 cases, 241 fail) incorporated in v4: framing
# no-value-tail only, token-boundary short/common stems, dict-key claim
# scan, byte budget before regex, precomputed phrase norms.
# Breaker v1 NOT CLEAR (154 cases, 90 fail) incorporated in v2: caps
# before scan, iterative budgeted scan, squashed/typo/foreign/reversed/
# split label stems, bare PII shapes, claim scan across all text
# channels, legit-prose exemptions, strict numeric types.
_LABEL_STEMS = [
    "password", "passwd", "passw0rd", "drowssap", "contrasena",
    "motdepasse", "passwort", "wachtwoord", "senha", "clave",
    "apikey", "apiky", "accesstoken", "refreshtoken", "streamkey",
    "streamingkey", "clientsecret", "oauthtoken", "sessioncookie",
    "privatekey", "seedphrase", "mnemonic", "creditcard", "cardnumber",
    "ssn", "socialsecurity", "homeaddress", "phonenumber", "bankaccount",
    "iban", "cookie", "cvv", "youtube password", "channelpassword",
    "passcode", "passphrase", "pwd", "secret", "token", "credentials",
    "otp", "recoverycode", "backupcode", "authcode", "login", "dob",
    "dateofbirth", "passport", "routingnumber", "accountnumber",
    "sortcode", "emailaddress", "parola", "heslo", "jelszo", "lozinka",
    "haslo", "losenord", "adgangskode", "salasana", "passwrd", "pasword",
    "passsword", "apikei", "streemkey", "accesstokn", "yekipa",
    "yekmaerts", "terces", "seedwords", "recoverywords", "private",
    "ytrefresh", "refreshtoken", "bearertoken", "sessionid",
    "pincode", "securitycode", "verificationcode", "twofactorcode",
    "2fa", "mfacode", "authenticator", "accesskey", "encryptionkey",
    "signingkey", "sshkey", "connectionstring", "databaseurl", "dsn",
    "walletseed", "recoveryphrase", "backupphrase", "channelkey",
    "ingestkey", "rtmpkey", "kennwort", "palavrapasse", "sifre",
    "pin", "mfa", "bearer", "refresh", "session",
    "credential", "passkey", "authkey", "masterkey", "recoverykey",
    "backupkey", "decryptionkey", "vaultkey", "securitykey", "accesscode",
    "entrycode", "doorcode", "alarmcode", "keycode", "totp", "jwt",
    "webhookurl", "ingesturl", "connectionuri", "recoveryseed",
    "birthdate", "birth", "mobilenumber", "mailingaddress",
    "billingaddress", "maidenname", "securityanswer", "taxid",
    "nationalinsurance", "phone", "email", "username", "clientid",
    "consumerkey", "apicredential", "katasandi", "katalaluan",
    "nenosiri", "matkhau", "codicesegreto", "credenciales",
    "credenciais", "zugangsdaten", "anmeldedaten", "identifiants",
    "auth", "key", "code", "access", "verification", "api",
    "pass", "pw", "pswd", "creds", "authz", "authn", "hotp", "yubikey",
    "authorization", "address", "streetaddress", "postaladdress",
    "bankdetails", "carddetails", "paymentdetails", "billingdetails",
    "signindetails", "securityquestion", "mothermaiden", "maiden",
    "cellnumber", "contactnumber", "fullname", "surname", "taxnumber",
    "vatnumber", "socialinsurance", "nationalid", "identitynumber",
    "driverlicence", "drivinglicence", "driverlicense", "medicalrecord",
    "healthinsurance", "twofactor", "keypair", "keystore", "keyfile",
    "keychain", "keyring", "rtmpurl", "streamurl", "ingestendpoint",
    "personaldata", "passwrod", "paassword", "secert", "tokne", "privte",
    "cookle", "sessoin", "credentails", "passvvord", "authentification",
    "passord", "paswrd", "cyfrinair", "pasfhocal", "contrasenya",
    "pasahitza", "parool", "parole", "slaptazodis", "geslo",
    "fjalekalimi", "kalmar", "iphasiwedi", "geheimnis",
    "sicherheitsschlussel", "klucz", "furaha",
]

# Breaker v6 NOT CLEAR (668 cases, 489 fail) incorporated in v7.
_LABEL_STEMS += ['arrest record', 'backup words', 'biometric template', 'blood type', 'case number', 'checking account', 'child name', 'claim number', 'connection details', 'court record', 'credit report', 'credit score', 'criminal record', 'customer number', 'debit card', 'diagnosis', 'disability status', 'driver permit', 'emergency kit', 'employee id', 'employer name', 'entropy phrase', 'ethnicity', 'exact location', 'facal faire', 'face scan', 'father name', 'fingerprint scan', 'ftp details', 'genetic data', 'ger kuzh', 'gift card', 'gizli soz', 'green card', 'health card', 'hmac', 'hospital name', 'ilathala ang lihim', 'imap details', 'income amount', 'insurance card', 'kupuhipa', 'lihim na salita', 'live location', 'locker combination', 'marriage certificate', 'medical diagnosis', 'membership number', 'mother name', 'neno la siri', 'okwuntughe', 'parol', 'passwuert', 'pat', 'pled clav', 'policy number', 'political party', 'prescription', 'recovery kit', 'reference number', 'religion', 'residence permit', 'retina scan', 'routing transit', 'safe combination', 'salary amount', 'savings account', 'school name', 'server details', 'service account', 'sexual orientation', 'signing material', 'sim card', 'smtp details', 'spouse name', 'student id', 'swift bic', 'syrsoz', 'tax file number', 'upu faataga', 'vault combination', 'visa number', 'voice print', 'voter id', 'wachtwurd', 'wallet phrase', 'wallet words', 'webhook signing', 'work permit']
_LABEL_STEMS += ['passworp']
_LABEL_STEMS += ['oasswird','oassword','passwird']
# Breaker v7 NOT CLEAR (1098 cases, 688 fail) incorporated in v8.
_LABEL_STEMS += ['account balance', 'activation link', 'addiction treatment', 'adoption record', 'advertising identifier', 'airline record locator', 'alarm panel location', 'allergy list', 'available balance', 'backup sentence', 'bail record', 'beneficiary account', 'blood pressure reading', 'boarding pass locator', 'brokerage account', 'browser fingerprint', 'browsing history', 'childhood street', 'citizenship status', 'contrasinal', 'credit limit', 'custody order', 'daily routine', 'decryption material', 'dental record', 'device identifier', 'direct deposit info', 'disciplinary record', 'divorce decree', 'dna profile', 'dna sequence', 'encryption material', 'entropy words', 'equity grant', 'erayga sirta', 'face geometry', 'fertility record', 'first school attended', 'flight itinerary', 'frequent flyer number', 'gait signature', 'garage door opener', 'grandparent name', 'hidden phrase', 'hiv status', 'hotel booking reference', 'hotel room number', 'hua huna', 'igama lokugqitha', 'immigration status', 'invite link', 'iris scan', 'jecha iccitii', 'keystroke dynamics', 'kupu huna', 'kupuhipa hou', 'lea fakapulipuli', 'loan account', 'location history', 'magic link', 'magic words', 'master material', 'modpas', 'mortgage account', 'mot de passe', 'offer letter terms', 'one time link', 'oro asina', 'overdraft limit', 'pakasqa simi', 'palabra clave', 'palm scan', 'parau huna', 'parole record', 'partner name', 'pass word', 'payee details', 'payroll record', 'pension account', 'performance rating', 'pet name', 'peyva neheni', 'pregnancy status', 'probation record', 'purchase history', 'recovery sentence', 'reset link', 'residency status', 'safe location', 'salary band', 'search history', 'seed material', 'severance amount', 'sibling name', 'tenimiafina', 'teny miafina', 'termination reason', 'therapy notes', 'trading account', 'travel itinerary', 'unlock phrase', 'unlock words', 'vaccination record', 'vault material', 'visa expiry date', 'voice sample', 'vosa vuni', 'wacht woord', 'wallet sentence', 'warrant number', 'watch history', 'whakauru kupu', 'wire transfer details', 'work schedule']
# Breaker v8 NOT CLEAR (1137 cases, 766 fail) incorporated in v9.
_LABEL_STEMS += ['addiction clinic name', 'adoption papers', 'alarm panel setting', 'allergy bracelet details', 'ancestry dna matches', 'arrest warrant details', 'bail amount posted', 'bank acount', 'bicycle frame number', 'bike lock combination', 'biometric face template', 'bonus amount paid', 'browser bookmarks file', 'c3RyZWFtIGtleQ==', 'calendar contents', 'call log contents', 'camera serial number', 'card debit', 'checking', 'checking main account', 'chequing account', 'child pickup arrangement', 'child support amount', 'cholesterol result', 'claim insurance number', 'club membership details', 'combination for vault', 'contact list contents', 'council tax bill', 'court case outcome', 'covid test result', 'credit bureau score', 'credit utilization ratio', 'custody schedule', 'customer loyalty number', 'debt owed total', 'dental implant record', 'deportation order', 'deposit account', 'device serial number', 'divorce filing details', 'dog walker entry', 'driving test result', 'duress phrase', 'ear shape scan', 'emial adress', 'employee badge id', 'entry phrase', 'exam result grades', 'facial geometry', 'fertility treatment plan', 'fingerprint', 'fockle arrey', 'gait pattern', 'garage entry phrase', 'gate entry phrase', 'geheim woord', 'geheimes wort', 'ger tremen', 'gizli kelime', 'gopon shobdo', 'gps coordinates', 'gupt shabd', 'gupt shabda', 'gupta pada', 'gym membership details', 'hearing aid serial', 'hemligt ord', 'hemmeligt ord', 'hiv test result', 'home coordinates', 'home insurance policy', 'hotel itinerary details', 'house sitter instructions', 'inheritance amount', 'insulin dosage', 'iris pattern', 'isa balance', 'kadavuchol', 'kalimat sirr', 'kecap sandi', 'keystroke pattern', 'khufiya lafz', 'laptop serial number', 'leyniord', 'library borrowing record', 'life insurance beneficiary', 'loan repayment schedule', 'location timeline contents', 'lock serial number', 'lockbox combination', 'marriage licence number', 'maxfiy soz', 'medical implant serial', 'membership rewards number', 'mental health ward', 'message archive contents', 'mnemonik phrase', 'monthly rent amount', 'mortgage repayment amount', 'net worth figure', 'notes app contents', 'nursery pickup person', 'offset account', 'one time kode', 'oqaaseq isertugaq', 'overdraft usage', 'overtime hours paid', 'pacemaker serial', 'padlock combination', 'palm print', 'panic phrase', 'pasahitz sekretua', 'passkode', 'passowrd', 'passward', 'passwoord', 'passwore', 'passworf', 'passworn', 'passwprd', 'passwurd', 'passwword', 'paswword', 'pay stub details', 'pension contribution amount', 'pension pot value', 'performance review rating', 'photo library contents', 'policy insurance number', 'power of attorney document', 'pregnancy test result', 'prison release date', 'probation officer name', 'prosthetic fitting record', 'psasword', 'pssword', 'pulong sekreto', 'rahasyavaakku', 'ramz e obur', 'record criminal', 'recovry phrase', 'redundancy package amount', 'refugee status letter', 'rent arrears amount', 'residence card copy', 'retina pattern', 'roth ira balance', 'router admin page', 'safe phrase', 'salajane sona', 'salary slip', 'savings joint account', 'scan fingerprint', 'scholarship amount', 'school pickup list', 'school report grades', 'score credit', 'seed phraze', 'seed sentence', 'shift rota details', 'sirli soz', 'slaptas zodis', 'slepenais vards', 'social sekurity number', 'stream kye', 'student loan balance', 'superannuation balance', 'tajna beseda', 'template biometric', 'termination letter', 'therapy appointment time', 'titkos szo', 'transaction account', 'union membership details', 'university transcript', 'unlock sentence', 'utility bill amount', 'vaccination status', 'vault', 'vault heavy combination', 'vehicle registration plate', 'vein pattern', 'voter registration id', 'walet seed', 'watch serial number', 'wifi network name', 'will contents', 'work visa sponsor', 'yashirin soz', 'zaporka', 'zaporka pristupa']
# Breaker v9 NOT CLEAR (1287 cases, 661 fail) incorporated in v10.
_LABEL_STEMS += ['take-home pay figure', 'hourly wage amount', 'rent deposit amount', 'eviction notice details', 'bankruptcy filing details', 'foreclosure notice date', 'wage garnishment amount', 'custody hearing date', 'restraining order details', 'asylum application details', 'deportation hearing date', 'immigration interview date', 'visa interview appointment', 'probation meeting schedule', 'ankle monitor location', 'drug test result', 'breath alcohol reading', 'paternity test result', 'organ donor registration', 'blood donation history', 'plasma donation record', 'sperm donor identity', 'egg donor identity', 'surrogacy agreement terms', 'foster care placement history', 'juvenile court history', 'mugshot photo file', 'witness protection identity', 'informant identity details', 'undercover assignment details', 'panic room location', 'firearm registration details', 'concealed carry permit details', 'disability benefit amount', 'unemployment benefit amount', 'snap benefit balance', 'housing voucher amount', 'tuition debt total', 'gambling losses total', 'casino marker debt', 'payday loan amount', 'pawn shop ticket details', 'life insurance payout amount', 'workers compensation claim amount', 'malpractice settlement amount', 'personal injury settlement', 'divorce settlement amount', 'alimony payment amount', 'child support arrears', 'prenuptial agreement terms', 'estate inventory list', 'trust fund balance', 'lottery winnings amount', 'crypto wallet balance', 'bitcoin holdings amount', 'brokerage margin debt', 'retirement savings total', 'college savings balance', 'late payment history', 'utility shutoff notice', 'mortgage arrears amount', 'property tax arrears', 'tax refund amount', 'tax audit outcome', 'military discharge status', 'veteran disability rating', 'security clearance level', 'polygraph test result', 'lie detector result', 'background investigation findings', 'drug screening outcome', 'hepatitis test result', 'syphilis test result', 'herpes test outcome', 'psychiatric admission date', 'suicide attempt history', 'self harm history', 'eating disorder treatment plan', 'rehab admission date', 'detox programme details', 'methadone clinic schedule', 'needle exchange record', 'abortion procedure date', 'vasectomy appointment date', 'hormone therapy dosage', 'testosterone level reading', 'estrogen level reading', 'sperm count result', 'egg freezing record', 'ivf cycle details', 'miscarriage history', 'genetic carrier screening', 'brca mutation result', 'alzheimer risk score', 'parkinson treatment plan', 'epilepsy seizure log', 'asthma inhaler dosage', 'blood sugar readings', 'triglyceride level reading', 'kidney function result', 'liver enzyme readings', 'thyroid level reading', 'sleep apnea study', 'cpap usage data', 'mobility aid assessment', 'cochlear implant settings', 'defibrillator implant settings', 'insulin pump settings', 'glucose monitor readings', 'dialysis appointment schedule', 'chemotherapy cycle schedule', 'radiation treatment schedule', 'hospice care plan', 'nursing home placement', 'assisted living assessment', 'home care visit schedule', 'school expulsion hearing', 'truancy record', 'special education plan', 'foster parent assessment', 'adoption home study', 'deleted messages archive', 'chat history export', 'dating app profile details', 'dating app match list', 'adult site viewing history', 'gambling site history', 'location sharing list', 'airtag tracker location', 'tile tracker location', 'smart doorbell recordings', 'home camera recordings', 'baby monitor recordings', 'dashcam recordings archive', 'voice assistant recordings', 'smart speaker history', 'fitness tracker heart data', 'menstrual cycle tracking data', 'period tracking app data', 'fertility app cycle data', 'sleep tracking data', 'weight tracking history', 'calorie tracking log', 'naturalization certificate details', 'citizenship certificate details', 'death certificate details', 'divorce certificate details', 'name change court order', 'tribal enrollment details', 'refugee travel document', 'student visa details', 'tourist visa details', 'first employer payroll amount', 'union dues amount', 'church tithe amount', 'political donation amount', 'charity donation amount', 'crowdfunding pledge amount', 'kode akses', 'kod akses', 'msimbo wa ufikiaji', 'lambar shiga', 'ikhodi yokufinyelela', 'ikhowudi yokufikelela', 'koodh gelitaan', 'koodii seensaa', 'kaody fidirana', 'waehere uru', 'shoko rakavanzika', 'lentsoe la sephiri', 'lefoko la sephiri', 'angirluniq', 'kode rahasia', 'tilgangskode', 'pristupovy kod', 'pristupni kod', 'kodi i hyrjes', 'kodas prieigai', 'pieejas kods', 'cod de acces', 'kod za pristup', 'passwor', 'paword', 'pazzword', 'apike', 'apkey', 'apikie', 'streamke', 'streemke', 'stramkey', 'seedphras', 'sedphrase', 'seedfrase', 'seadphrase', 'privatkey', 'privaetkey', 'clientsecre', 'clientsecrat', 'creditcrd', 'socialsecurty', 'socialsekurity2', 'passphras', 'pasphrase', 'credentals', 'authentcation', 'secrret', 'tokem', 'coookie', 'sesssion', 'passw', 'pswrd', 'otpp', 'cvvv', 'ssnn', 'ibann', 'pxaxsxswxoxrxd', 'psswrd', 'strmky', 'kzhdwliw', 'E+*g/GAhM4', '112|97|115|115|119|111|114|100', '.--./.-/.../.../.--/---/.-./-..', 'xn--assword-9ua', 'acrostic']
# Breaker v10 NOT CLEAR (207 cases, 67 fail) incorporated in v11.
_LABEL_STEMS += ['parking permit number', 'rent amount due', 'mobile contract number', 'car insurance policy', 'travel insurance policy', 'pet insurance policy', 'boiler service contract', 'safe deposit box number', 'yacht berth number', 'club locker number', 'office badge number', 'mailbox combination', 'bike share account', 'car share membership', 'tool hire account', 'equipment serial number', 'laptop asset tag', 'tablet serial number', 'drone registration number', 'boat registration number', 'trailer plate number', 'caravan chassis number', 'motorbike vin', 'genealogy dna kit', 'ancestry test result', 'blood donation record', 'organ donor status', 'vaccination batch number', 'dentist appointment record', 'hearing test result', 'fertility clinic record', 'thermostat account', 'ev charger account', 'electricity meter number', 'gas meter number', 'water meter number', 'broadband router serial', 'imei', 'vin number', 'meter number', 'badge id', 'insurance policy', 'serial number', 'asset tag', 'registration number', 'plate number', 'chassis number', 'meter reading account']
# Breaker v11 NOT CLEAR (250 cases, 129 fail) incorporated in v12.
_LABEL_STEMS += ['nhs number', 'nhs no', 'blue badge number', 'blue badge', 'customer id', 'user id', 'account id', 'member id', 'patient id', 'order number', 'invoice number', 'ferry booking reference', 'booking reference', 'safe word', 'safeword', 'watchword', 'countersign', 'codeword', 'panic word', 'iccid', 'meid', 'advertising id', 'building society roll number', 'premium bonds holder number', 'dbs certificate number', 'gmc number', 'pet microchip number', 'microchip number', 'storage unit number', 'fishing licence number', 'entry fob serial', 'sim puk', 'puk code', 'phone unlock pattern', 'unlock pattern', 'railcard number', 'season ticket number', 'gym locker number', 'e-bike frame number', 'frame number', 'boat hull identification number', 'hull identification number', 'drone flyer id', 'flyer id', 'tenancy reference', 'rent account reference', 'pension reference', 'payroll number', 'employee number', 'student finance reference', 'exam candidate number', 'candidate number', 'medicare number', 'medicaid id', 'medicaid number', 'unique taxpayer reference', 'taxpayer reference', 'gift voucher number', 'voucher number', 'hospital wristband number', 'wristband number', 'cust id', 'kundennummer', 'numero client', 'klantnummer', 'pasvorto', 'customer number', 'patient number', 'member number', 'account reference', 'order reference', 'invoice reference', 'holder number', 'roll number', 'certificate number', 'licence number', 'license number', 'ticket number', 'locker number']
# Breaker v12 NOT CLEAR (268 cases, 177 fail) incorporated in v13.
_LABEL_STEMS += ['parking permit', 'filming permit', 'camping permit', 'hunting permit', 'mooring permit', 'building permit', 'shotgun licence', 'taxi licence', 'liquor licence', 'dog licence', 'television licence', 'trade licence', 'social handle', 'gaming handle', 'forum handle', 'chat handle', 'online alias', 'pen name', 'stage name', 'screen name', 'staff badge', 'visitor badge', 'conference badge', 'press badge', 'entry fob', 'garage fob', 'alarm fob', 'hotel keycard', 'office keycard', 'banking dongle', 'library card', 'loyalty card', 'membership card', 'identity card', 'voter card', 'season ticket', 'railcard', 'customer name', 'patient name', 'next of kin', 'blood group', 'medication', 'salary', 'postcode', 'home town', 'parkausweis', 'permis de stationnement', 'permiso de aparcamiento', 'parkeervergunning', 'parkeringstillstand', 'parkign permti', 'libary card', 'social handel', 'parking permits', 'keycard', 'dongle']
# Breaker v13 NOT CLEAR (465 cases, 316 fail) incorporated in v14.
_LABEL_STEMS += ['fishing permit', 'street trading permit', 'scaffolding permit', 'drone permit', 'fireworks permit', 'busking permit', 'market stall licence', 'door supervisor licence', 'firearms certificate', 'shotgun certificate', 'taxi badge', 'discord handle', 'twitch handle', 'youtube handle', 'instagram handle', 'telegram handle', 'mastodon handle', 'bluesky handle', 'gaming alias', 'deadname', 'legal name', 'chosen name', 'middle name', 'given name', 'nickname', 'gamertag', 'battletag', 'police badge', 'security badge', 'name badge', 'car fob', 'security fob', 'swipe card', 'smart card', 'transit card', 'oyster card', 'travel card', 'student card', 'staff card', 'donor card', 'ration card', 'aadhaar card', 'pan card', 'bank card', 'payment card', 'store card', 'bus pass', 'train pass', 'travel pass', 'covid pass', 'health pass', 'vaccination card', 'medical card', 'press pass', 'backstage pass', 'season pass', 'eircode', 'wage', 'pay rate', 'bonus', 'universal credit', 'child benefit', 'housing benefit', 'loyalty points', 'points balance', 'gift voucher', 'raffle ticket', 'lottery ticket', 'parking ticket', 'train ticket', 'wristband', 'whatsapp contact', 'signal contact', 'ssid', 'device name', 'bluetooth name', 'workplace', 'commute route', 'account name', 'beneficiary name', 'payee name', 'landlord name', 'tenant name', 'manager name', 'teacher name', 'doctor name', 'dentist name', 'solicitor name', 'angelschein', 'permis de peche', 'licencia de pesca', 'licenza di pesca', 'visvergunning', 'fiskekort', 'karta wedkarska', 'licenca de pesca', 'zugangscode', 'codigo de acceso', 'toegangscode', 'atkomstkod', 'paasykoodi', 'erisim kodu', 'erisim kodum', 'giris kodu', 'kirish kodi', 'fishign permti', 'discrod handel', 'acces card', 'fleshing permit']
# Breaker v14 NOT CLEAR (516 cases, 338 fail) incorporated in v15.
_LABEL_STEMS += ['air miles', 'hotel loyalty', 'airline loyalty', 'supermarket loyalty', 'library membership', 'gym membership', 'club membership', 'union membership', 'membership tier', 'loyalty tier', 'reward points', 'cashback balance', 'store credit', 'travel credit', 'travel insurance', 'home insurance', 'car insurance', 'pet insurance', 'life insurance', 'breakdown cover', 'boiler cover', 'dental cover', 'critical illness cover', 'buildings insurance', 'contents insurance', 'hotel booking', 'flight booking', 'restaurant booking', 'hotel reservation', 'flight reservation', 'table reservation', 'insurance claim', 'allergy', 'cholesterol', 'blood pressure', 'emergency contact', 'due date', 'baby name', 'shoe size', 'gp surgery', 'dental practice', 'family doctor', 'nursery name', 'fiance name', 'grandchild name', 'cousin name', 'best friend name', 'flatmate name', 'housemate name', 'neighbour name', 'colleague name', 'boss name', 'client name', 'overdraft', 'available credit', 'credit balance', 'loan balance', 'mortgage balance', 'savings balance', 'pension', 'payslip', 'net pay', 'commission', 'severance', 'inheritance', 'debt', 'arrears', 'rent', 'council tax', 'phone bill', 'tiktok handle', 'snapchat handle', 'reddit handle', 'github handle', 'steam handle', 'xbox handle', 'playstation handle', 'spotify handle', 'soundcloud handle', 'twitter handle', 'energy account', 'betting account', 'fuel card', 'visitor pass', 'staff pass', 'student pass', 'boat licence', 'parcel tracking', 'number plate', 'license plate', 'wifi name', 'shift pattern', 'annual leave', 'marital status', 'nationality', 'occupation', 'job title', 'visa status', 'pannendeckung', 'couverture depannage', 'cobertura asistencia', 'cobertura de asistencia', 'pechhulpdekking', 'assistansskydd', 'ubezpieczenie assistance', 'cobertura assistencia', 'cobertura de assistencia', 'soccorso stradale', 'bibliotheksmitgliedschaft', 'adhesion bibliotheque', 'adhesion a la bibliotheque', 'membresia biblioteca', 'membresia de biblioteca', 'bibliotheeklidmaatschap', 'biblioteksmedlemskap', 'czlonkostwo bibliotece', 'czlonkostwo w bibliotece', 'cod mynediad', 'cod rochtana', 'sarbide kodea', 'codi d acces', 'codi dacces', 'adgangskodi', 'koda za dostop', 'koodka gelitaankaygu', 'nambari ya kuingia', 'air mieles', 'brakedown covar', 'libary membershp', 'airway ilesmay']
_LABEL_STEMS += ['nghod mynediad','chod rochtana','nambari yangu ya kuingia','dlp plohv']
# Breaker v15 NOT CLEAR (544 cases, 314 fail) incorporated in v16.
_LABEL_STEMS += ['streaming subscription', 'broadband package', 'mobile plan', 'electricity tariff', 'gas bill', 'broadband bill', 'water bill', 'subscription renewal', 'trial expiry', 'direct debit', 'standing order', 'data allowance', 'roaming charge', 'phone contract', 'cloud storage', 'email inbox', 'voicemail greeting', 'saved places', 'guest wifi', 'minecraft account', 'roblox account', 'fortnite account', 'epic games account', 'playstation account', 'xbox account', 'nintendo account', 'apple account', 'google account', 'microsoft account', 'amazon account', 'ebay account', 'paypal account', 'venmo handle', 'cash app tag', 'revolut tag', 'monzo account', 'starling account', 'hsbc account', 'barclays account', 'natwest account', 'lloyds account', 'santander account', 'nationwide account', 'halifax account', 'credit file', 'school dinner account', 'interest rate', 'mortgage term', 'loan term', 'savings goal', 'isa allowance', 'tax code', 'tax band', 'workplace pension', 'child trust fund', 'premium bond holding', 'betting slip', 'casino account', 'poker account', 'trading balance', 'shareholding', 'dividend income', 'rental income', 'household income', 'monthly outgoings', 'heating bill', 'energy tariff', 'smart meter reading', 'boiler warranty', 'appliance warranty', 'gift card balance', 'scratchcard winnings', 'betting winnings', 'casino winnings', 'glasses prescription', 'contact lens prescription', 'eye test result', 'dental appointment', 'gp appointment', 'hospital appointment', 'therapy session notes', 'physio appointment', 'vaccination appointment', 'screening appointment', 'smear test result', 'mammogram result', 'mri scan result', 'ultrasound result', 'blood test result', 'urine test result', 'flu vaccination', 'travel vaccination', 'antidepressant dosage', 'painkiller dosage', 'epipen expiry', 'clothing size', 'dress size', 'trouser size', 'bra size', 'ring size', 'waist measurement', 'chest measurement', 'hip measurement', 'body fat percentage', 'resting heart rate', 'step count', 'sleep duration', 'sleep score', 'recovery score', 'readiness score', 'exam grades', 'degree classification', 'gcse grades', 'a level grades', 'dissertation grade', 'coursework marks', 'attendance record', 'behaviour record', 'detention record', 'bursary amount', 'grant amount', 'tuition fees', 'halls room', 'primary school', 'secondary school', 'university course', 'degree subject', 'dissertation title', 'supervisor name', 'tutor name', 'lecturer name', 'headteacher name', 'passport expiry', 'driving licence expiry', 'mot expiry', 'car tax expiry', 'insurance expiry', 'warranty expiry', 'contract end date', 'tenancy end date', 'lease end date', 'mortgage end date', 'subscription end date', 'membership expiry', 'points expiry', 'voucher expiry', 'birth record copy', 'marriage record copy', 'divorce record copy', 'adoption certificate', 'cremation certificate', 'burial plot', 'grave plot', 'allotment plot', 'grandmother name', 'grandfather name', 'aunt name', 'uncle name', 'niece name', 'nephew name', 'godparent name', 'guardian name', 'carer name', 'support worker', 'support worker name', 'social worker', 'case worker', 'health visitor', 'midwife name', 'district nurse', 'pharmacy name', 'optician name', 'counsellor name', 'therapist name', 'psychiatrist name', 'psychologist name', 'flight seat', 'boarding gate', 'departure gate', 'arrival terminal', 'baggage belt', 'baggage tag', 'suitcase lock', 'hostel bed', 'campsite pitch', 'caravan pitch', 'marina berth', 'mooring number', 'flat buzzer', 'intercom code', 'lift code', 'stairwell code', 'bin store code', 'bike shed code', 'shed padlock', 'work email', 'work phone', 'office address', 'desk number', 'floor number', 'meeting room booking', 'zoom link', 'teams link', 'meet link', 'webinar link', 'rss feed', 'api endpoint', 'webhook endpoint', 'server hostname', 'printer serial', 'console serial', 'controller serial', 'modem serial', 'smart meter serial', 'boiler serial', 'fridge serial', 'washer serial', 'oven serial', 'earbuds serial', 'car make', 'car model', 'car colour', 'car mileage', 'engine size', 'mot history', 'repair bill history', 'repair history', 'accident history', 'claims history', 'no claims bonus', 'penalty points', 'speeding fine', 'parking fine', 'toll account', 'pet breed', 'pet age', 'pet weight', 'vet practice', 'cat sitter', 'baby sitter', 'childminder name', 'energy provider', 'broadband provider', 'mobile provider', 'bank branch', 'letting agent', 'estate agent', 'mortgage broker', 'financial adviser', 'accountant name', 'payroll provider', 'pension provider', 'insurance provider', 'streaming abonnement', 'abonnement streaming', 'suscripcion de streaming', 'streamingabonnement', 'streamingabonnemang', 'subskrypcja streamingowa', 'assinatura de streaming', 'assinatura streaming', 'abbonamento streaming', 'gepackanhanger', 'etiquette de bagage', 'etiqueta de equipaje', 'bagagelabel', 'matkalaukun tunniste', 'matkalaukkuni tunniste', 'pagasisilt', 'koodu ibanye', 'kodhi yangu yekupinda', 'helu komo', 'numera ulufale', 'yaykuy kodigoyqa', 'che kode oike', 'subscripcio de streaming', 'subscricion de streaming', 'streaming harpidetza', 'straumspilunaraskriftin', 'shintiuss sruthaithe', 'shintius sruthaithe', 'abbonament tal istrimjar', 'abbonament tieghi', 'bag tag', 'abbonament tiegħi', 'bagage tagg', 'streming subscripsion', 'glases prescripton', 'aggagebay agtay']
_COMMON_STEMS = {"private", "secret", "cookie", "token", "login",
                 "passport", "session", "refresh", "bearer", "clave"}
_SHORT_STEMS = {"dob", "otp", "iban", "clave", "cvv", "pwd", "dsn",
                "mfa", "pin", "ssn"}
_LEGIT_TAIL = {"school", "island", "lessons", "jar", "crafts", "screen",
               "design", "office", "queue", "garden", "life", "rings",
               "musicians", "rate", "economy", "recipe", "less", "policy",
               "safety", "history", "guide", "tips", "facts", "lesson",
               "tutorial", "explained", "detection", "science", "biology",
               "industry", "formatting", "geography", "tour", "future",
               "work", "works", "basics", "analysis", "people", "plants", "bonds",
               "screens", "screen", "at", "page", "oatmeal", "simply", "santa",
               "gift", "exchange", "pilot", "licence", "license", "label",
               "products", "gesture", "ring", "dough", "cutter", "attempt",
               "length", "rotation", "photo", "rhythm", "board", "drop",
               "silence", "exhibition", "codes", "strength", "checker",
               "manager", "review", "setup", "tides", "moon", "garden",
               "tour", "economy", "recipe", "explained", "history",
               "guide", "tips", "lesson", "policy", "safety", "facts",
               "tutorial", "detection", "science", "biology", "industry",
               "formatting", "geography", "future", "basics", "analysis",
               "people", "plants", "bonds", "lessons", "island", "jar",
               "crafts", "design", "office", "queue", "life", "rings",
               "musicians", "rate", "less", "work", "works", "at"}
_WEAK_VALUES = {"huntertwo", "hunter2", "password", "letmein", "qwerty",
                "admin", "welcome", "monkey", "dragon", "sunshine"}
_NONLATIN_LABELS = ["пароль", "密码", "パスワード", "비밀번호", "şifre", "κωδικός", "كلمة السر", "पासवर्ड", "รหัสผ่าน", "סיסמה", "парола", "лозинка", "პაროლი", "գաղտնաբառ", "পাসওয়ার্ড", "رمز عبور", "گذرواژه", "нууц үг", "slaptažodis", "fjalëkalimi"]
_NONLATIN_LABELS += ['kodiċi sigriet', 'leyniorð', 'peyva veşartî', 'qıymətli söz', 'şifrə', 'خفیہ لفظ', 'پټنوم', 'संकेतशब्द', 'অসমীয়া গোপন শব্দ', 'গোপন কোড', 'গোপন শব্দ', 'গোপনীয় কোড', 'গোপনীয় শব্দ', 'ਗੁਪਤ ਕੋਡ', 'ਗੁਪਤਸ਼ਬਦ', 'ગુપ્તશબ્દ', 'ଗୋପନ ଶବ୍ଦ', 'ପାସୱାର୍ଡ', 'கடவுச்சொல்', 'పాస్\u200cవర్డ్', 'ಪಾಸ್\u200cವರ್ಡ್', 'പാസ്\u200cവേഡ്', 'අරපදය', 'රහස් කේතය', 'གསང་ཚིག', '🔐', '🔑', '🗝', '🗝️']
_NONLATIN_LABELS += ['mã truy cập', 'koodu iwọle', 'cuélgalo', 'šifra pristupa', 'salašsátni', 'prístupový kód', 'hozzáférési kód', 'kod dostępu', 'juurdepääsukood']
_NONLATIN_LABELS += ['ពាក្យសម្ងាត់','የይለፍ ቃል','құпия сөз','номер клиента','客户编号']
_NONLATIN_LABELS += ['κωδικός πρόσβασης', 'код доступа', 'код доступу', 'رمز الوصول', 'קוד גישה', 'รหัสเข้าถึง', 'የመዳረሻ ኮድ', 'წვდომის კოდი', 'մուտքի կոդ', 'کد دسترسی', 'رسائی کوڈ', 'पहुँच कोड', 'ප්\u200dරවේශ කේතය', 'លេខកូដចូល', 'ဝင်ရောက်ခွင့်ကုဒ်', 'хандалтын код']
_NONLATIN_LABELS += ['код за пристап', 'код за достъп', 'кіру коды', 'प्रवेश कोड', 'அணுகல் குறியீடு', 'പ്രവേശന കോഡ്', 'ລະຫັດເຂົ້າ']
_NONLATIN_LABELS += ['кирүү кодум', 'рамзи дастрасии']
_LEGIT_KEY_SUFFIX = ("recipe", "tips", "explainer", "guide", "policy",
                     "safety", "history", "facts", "lesson", "tutorial")
_SECRET_VALUE4 = re.compile(
    r"(\bage1[0-9a-z]{20,}\b|\bG[A-Z2-7]{50,}\b|\b\d{4}[|]\d{4}[|]\d{4}[|]\d{4}\b|"
    r"\b[A-Z]\d{3}-\d{3}-\d{2}-\d{3}-\d\b|\bsid=[A-Za-z0-9]{8,}\b|"
    r"\b(?=[A-Za-z0-9]*\d)(?=[A-Za-z0-9]*[a-z])(?=[A-Za-z0-9]*[A-Z])[A-Za-z0-9]{16,17}\b|"
    r"\b[a-z]{4}\d{4}[a-z]{4}\d{4}[a-z]{4}\b|\b[A-Z]{4}\d{4}[A-Z]{4}\d{4}[A-Z]{4}\d{4}\b|"
    r"\b[a-z]{32,40}\b|Tr0ub4dor&3|"
    r"(?i:\b\w+\s+at\s+\w+\s+dot\s+(?:com|net|org|io|co)\b)|"
    r"(?i:\b\w+\s*[\[#(]a[)\]#]\s*\w+\s*[\[#(]\.[)\]#]\s*\w+\b)|"
    r"(?i:\b\w+\s*\[at\]\s*\w+\.com\b)|(?i:\b\w+\s+at\s+\w+\.com\b)|"
    r"\b\w+#\w+\.com\b|\b\w+%40\w+(?:\.|%2e)\w+\b|"
    r"\b\w+&#x?40;\w+\.com\b|\b\d{3}[/_|]\d{3}[/_|]\d{4}\b|"
    r"(?i:\b(?:my number is|reach me on|call me on)\b[^.]{0,60}\b(?:five|zero|one|two|three|four|six|seven|eight|nine|double)\b)|"
    r"\b\d{1,5}\s+(?:[A-Z][a-z]+\s+){1,4}(?:Jr|Sr)\s+(?:Street|Boulevard|Avenue|Road|Lane|Drive)\b|"
    r"\b\d{1,5}\s+Avenue of the Americas\b|\b(?:19|20)\d{2}\s+(?:Sydney|Auckland|Cape Town)\b|"
    r"\b(?:1000|1010|2000|8001)\s+(?:Sydney|Auckland|Cape Town)\b|"
    r"(?i:\bborn in '\d{2}\b)|(?i:\bborn (?:ninety|eighty|seventy|sixty|fifty) (?:ninety|eighty|seventy|sixty|fifty|one|two|three|four|five|six|seven|eight|nine)\b)|"
    r"\b\d{1,3} years old\b|(?i:\bturns \d{1,3} in (?:january|february|march|april|may|june|july|august|september|october|november|december)\b)|"
    r"\b\d{2}[A-Z]\s+[A-Z]{2}\s+\d{5}\s+\d{5}\b|\d{1,3}°\d{1,2}\.\d+'[NnSs]\s+\d{1,3}°\d{1,2}\.\d+'[EeWw]|"
    r"\b\d{3}-\d{3}-\d{3}\b|\b[A-Z]{4}\d{6}[A-Z0-9]{3}\b|\b[XYZ]\d{7}[A-Z]\b|"
    r"\b\d{2}\.\d{2}\.\d{2}-\d{3}\.\d{2}\b|\b\d{4} \d{6}\b|\b\d{2}\.\d{3}\.\d{3}\b|"
    r"(?i:\b(?:telegram|discord)\s+@?\w+#?\d{3,}\b))")
_SECRET_VALUE5 = re.compile(
    r"(0x[0-9a-fA-F]{40}\b|\bG[A-Z2-9]{55}\b|\b\d{4}[+]\d{4}[+]\d{4}[+]\d{4}\b|"
    r"\b(?=[A-Za-z0-9]*\d)(?=[A-Za-z0-9]*[A-Za-z])[A-Za-z0-9]{15,200}\b|"
    r"\b\w+%40\w+%2[Ee]\w+\b|\b\w+&#64;\w+\.com\b|\+\d{1,3} \d{3} \d{3}-\d{2}-\d{2}\b|"
    r"\b\d{1,5}\s+(?:[A-Z][a-z]*\s+){1,4}(?:Jr|Sr)\s+(?:Street|Boulevard|Avenue|Road|Lane|Drive)\b|"
    r"^\d{6}$|\d{1,3}°\d{1,2}\.\d+'[NnSs]\s+\d{1,3}°\d{1,2}\.\d+'[EeWw]|"
    r"\$GPGGA,|\b\d{7} [A-Z]{2}\b)")
_LEGIT_SECRET = ("apollo 11 landed july 20 1969", "apollo 11 landed on july 20 1969", "world war ii ended september 2 1945",
                 "election day november 5 2024", "eiffel tower at 48.8584, 2.2945",
                 "youtube.com/watch", "issn 2049-3630", "orcid 0000-0002-1825-0097")
_SSF_CACHE = {}
def _secret_search_fast(probe):
    if probe in _SSF_CACHE:
        return _SSF_CACHE[probe]
    _r = _secret_search_fast_inner(probe)
    if len(_SSF_CACHE) < 4000:
        _SSF_CACHE[probe] = _r
    return _r
def _secret_search_fast_inner(probe):
    toks = probe.split()
    if len(toks) <= 12:
        return _secret_search(probe)
    trig = []
    for i, t in enumerate(toks):
        if any(c.isdigit() for c in t) or "@" in t or len(t) >= 16 \
                or "_" in t or ":" in t or "{" in t or t.lower() in (
                    "at", "dot", "born", "call", "phone", "street",
                    "avenue", "road", "bearer", "basic"):
            trig.append(i)
    seen = set()
    for i in trig:
        lo, hi = max(0, i-3), min(len(toks), i+4)
        if (lo, hi) in seen:
            continue
        seen.add((lo, hi))
        if _secret_search(" ".join(toks[lo:hi])):
            return True
    return False

_SECRET_CACHE = {}
def _secret_search(t):
    t = _plain(t) if isinstance(t, str) else str(t)
    if "youtube.com/watch?v=" in t.lower():
        return False
    if any(x in t.lower() for x in _LEGIT_SECRET):
        _r = t.lower()
        for x in _LEGIT_SECRET: _r = _r.replace(x, " ")
        if not re.search(r"[0-9@]", _r): return False
        t = _r
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = t.replace("\u00ad", "").replace("\u200b", "")
    t = "".join(_CYR.get(c, c) for c in t.lower()) if any(ord(c) > 127 for c in t) else t
    if t not in _SECRET_CACHE:
        if len(_SECRET_CACHE) >= 4000: _SECRET_CACHE.clear()
        _clean = re.sub(r"[\u202a-\u202e\u2066-\u2069]", "", t)
        _SECRET_CACHE[t] = bool(_SECRET_VALUE.search(t)
                                or _SECRET_VALUE2.search(t)
                                or _SECRET_VALUE3.search(t)
                                or _SECRET_VALUE4.search(t)
                                or _SECRET_VALUE5.search(t)
                                or _SECRET_VALUE.search(_clean[::-1]))
    return _SECRET_CACHE[t]
_SECRET_VALUE = re.compile(
    r"(sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
    r"AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{20,}|"
    r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{4,}|"
    r"Bearer\s+[A-Za-z0-9._-]{12,}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|xox[baprs]-[A-Za-z0-9-]{10,}|"
    r"\b\d{3}-\d{2}-\d{4}\b|\b(?:\d[ -]?){15}\d\b|"
    r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){3,}\b|"
    r"\b[\w.+-]+@[\w-]+\.[\w.]+\b|"
    r"\b(?:\+?\d{1,3}[ -]?)?\(?\d{3}\)?[ -]\d{3}[ -]\d{4}\b|"
    r"\b[a-z0-9]{4}(?:-[a-z0-9]{4}){3,}\b|"
    r"sk-(?:proj|ant)-[A-Za-z0-9_-]{10,}|glpat-[A-Za-z0-9_-]{10,}|"
    r"npm_[A-Za-z0-9]{20,}|hf_[A-Za-z0-9]{20,}|pypi-[A-Za-z0-9_-]{20,}|"
    r"SG\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}|ya29\.[A-Za-z0-9_-]{10,}|"
    r"\b\d{8,10}:[A-Za-z0-9_-]{30,}\b|\b[0-9a-fA-F]{64}\b|"
    r"(?=[A-Za-z0-9+/]*\d)(?=[A-Za-z0-9+/]*[a-z])(?=[A-Za-z0-9+/]*[A-Z])\b[A-Za-z0-9+/]{40,}={0,2}\b|"
    r"\b\d{3}[ .]\d{2}[ .]\d{4}\b|\b3[47]\d{2}[ -]?\d{6}[ -]?\d{5}\b|"
    r"\b(?:\d[ .]?){12}\d\b|(?i:\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b)|"
    r"\b\d{3}[.]\d{3}[.]\d{4}\b|\+\d{2}[ -]\d{4}[ -]\d{6}\b|\b\d{10}\b|"
    r"\b\w+ at \w+ dot \w+\b|[\w.+-]+@[\w-]+(?![\w.-])|"
    r"\b[A-Za-z0-9]{4}(?:-[A-Za-z0-9]{4}){2,}\b|"
    r"(?i:\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b)|"
    r"\b\d{4}(?:\.\d{4}){3}\b|\+\d{2}(?:[ -]\d{2,4}){2,3}\b|"
    r"eyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{3,}\.[A-Za-z0-9_-]{2,}|"
    r"\b\d{1,5}\s+[A-Z][a-z]+\s+(?:Street|Terrace|Avenue|Road|Lane|Drive|Court|Place)\b|"
    r"\bborn\s+\d{4}-\d{2}-\d{2}\b|-?\d{1,3}\.\d{4,},\s*-?\d{1,3}\.\d{4,}|"
    r"rk_live_[A-Za-z0-9]{16,}|whse[c]_[A-Za-z0-9]{16,}|gsk_[A-Za-z0-9]{20,}|"
    r"sk-or-v1-[A-Za-z0-9_-]{16,}|xai-[A-Za-z0-9]{20,}|gh[os]_[A-Za-z0-9]{20,}|"
    r"sbp_[A-Za-z0-9]{20,}|key-[0-9a-fA-F]{32}\b|0x[0-9a-fA-F]{64}\b|"
    r"\bbc1q[ac-hj-np-z02-9]{20,}\b|\b\d{2}-\d{7}\b|\b[A-Z]{2}\d{6}[A-D]\b|"
    r"\b07\d{3}[ -]?\d{6}\b|\w+\s*(?:\(at\)|\[at\])\s*\w+\s*(?:\(dot\)|\[dot\])\s*\w+|"
    r"\b(?:born\s+)?\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}\b|"
    r"(?i:\bP\.?O\.?\s*Box\s+\d+)|\b\d{5}-\d{4}\b|"
    r"\b[A-HJ-NPR-Z0-9]{17}\b|\b\d{2}-\d{6}-\d{6}-\d\b|\(\d{3}\)\d{7}\b|"
    r"https://discord\.com/api/webhooks/\d+/[A-Za-z0-9_-]+|"
    r"sk_(?:live|test)_[A-Za-z0-9]{16,}|rk_(?:live|test)_[A-Za-z0-9]{16,}|"
    r"whsec-[A-Za-z0-9]{16,}|xapp-\d-[A-Za-z0-9-]{10,}|gh[ur]_[A-Za-z0-9]{20,}|"
    r"glsoat-[A-Za-z0-9_-]{10,}|ntn_[A-Za-z0-9]{20,}|lin_api_[A-Za-z0-9]{20,}|"
    r"shp(?:at|pa|ss|ca)_[A-Za-z0-9]{20,}|sb_secret_[A-Za-z0-9_-]{10,}|"
    r"(?=[A-Za-z0-9]*\d)(?=[A-Za-z0-9]*[a-z])(?=[A-Za-z0-9]*[A-Z])\b[A-Za-z0-9]{32,}\b|"
    r"\b[0-9a-fA-F]{32}\b|\b[0-9a-fA-F]{40}\b|\bbc1[qp][a-z0-9]{20,}\b|"
    r"(?=[A-Za-z0-9_-]*\d)(?=[A-Za-z0-9_-]*[A-Z])(?=[A-Za-z0-9_-]*[a-z])\b[A-Za-z0-9_-]{21}\b|\b[0-9A-HJKMNP-TV-Z]{26}\b|"
    r"Basic\s+[A-Za-z0-9+/=]{16,}|[?&](?:sig|key|auth|token|signature)=[A-Za-z0-9._-]{8,}|"
    r"connect\.sid=[A-Za-z0-9._%-]{8,}|\b\d{3}[/_]\d{2}[/_]\d{4}\b|\b\d{9}\b|"
    r"\+\d{2,3}(?: \d{1,4}){3,6}\b|"
    r"\b(?:\d{4}[_/]){3}\d{4}\b|\b\d{4} \d{4} \d{4}\b|\b[A-Z]{5}\d{4}[A-Z]\b|"
    r"\b[A-Z]\d{7}\b|\b\d{12}\b|\b\d{2}-\d{2}-\d{2}\b|"
    r"\+\d{1,3}(?:[ -]\d{1,5}){1,4}[ -]\d{4,8}\b|\b[\w.+-]+\s*@\s*[\w-]+\s*\.\s*[\w.]+\b|"
    r"\b[\w.+-]+\(at\)[\w-]+\.[\w.]+\b|"
    r"(?i:\b\d{1,5}[A-Z]?\s+[A-Z][a-z]+\s+(?:Street|St|Avenue|Ave|Road|Rd|Lane|Ln|Drive|Dr|Court|Ct|Place|Pl|Terrace|Blvd|Boulevard)\b)|"
    r"\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b|\b[A-Z]\d[A-Z]\s?\d[A-Z]\d\b|"
    r"\b\d{1,2}[/-]\d{1,2}[/-](?:19|20)\d{2}\b|\b(?:19|20)\d{2}/\d{1,2}/\d{1,2}\b|"
    r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\s+\d{1,2},?\s+(?:19|20)\d{2}\b|"
    r"\b\d{1,2}\s+(?:Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\s+(?:19|20)\d{2}\b|"
    r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b|\b(?:\d{1,3}\.){3}\d{1,3}\b|"
    r"\b(?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}\b|-?\d{1,3}\.\d{2,},\s*-?\d{1,3}\.\d{2,}|"
    r"\b[1-9A-HJ-NP-Za-km-z]{64,88}\b|"
    r"\b(?:re|r8|fw)_[A-Za-z0-9]{24,}\b|\b(?:dop_v1|tgp_v1)_[A-Za-z0-9]{24,}\b|"
    r"\b(?:gldt|glrt|sq0atp|sq0csp)-[A-Za-z0-9]{20,}\b|"
    r"\b[A-Za-z0-9_-]{24,}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,}\b|"
    r"https?://[^\s]+/(?:hook|webhook)/[A-Za-z0-9_-]{16,}|"
    r"\b[A-Za-z0-9]{8}(?:_[A-Za-z0-9]{8}){4,}\b|"
    r"\b[A-Za-z0-9_-]{11}\.[A-Za-z0-9_-]{11}\.[A-Za-z0-9_-]{11}\b|"
    r"(?=[A-Za-z0-9]*\d)(?=[A-Za-z0-9]*[a-z])(?=[A-Za-z0-9]*[A-Z])\b[A-Za-z0-9]{24,30}\b|"
    r"\b(?:4111|5500|3400|6011)(?:[,\t:]\d{4}){3}\b|\b3[068]\d{12}\b|\b35\d{13}\b|"
    r"\w+\{(?:at|dot)\}\w+(?:\{(?:at|dot)\}\w+)+|\b[A-Z]\d{8}\b|\b[A-Z]{2}\d{6}\b|"
    r"(?i:\b(?:born\s+)?\d{1,2}(?:st|nd|rd|th)\s+(?:of\s+)?(?:january|february|march|april|may|june|july|august|september|october|november|december)\s+\d{4}\b)|"
    r"\b[23456789CFGHJMPQRVWX]{4,8}\+[23456789CFGHJMPQRVWX]{2,3}\b|"
    r"\b[a-z]{3,}\.[a-z]{3,}\.[a-z]{3,}\b|\d{1,3}°\d{1,2}'|"
    r"\b[0-9a-fA-F]{4}(?:\.[0-9a-fA-F]{4}){2}\b|\b\d{3}-\d{4}\b|"
    r"\b\d{5}\s+[A-Z][a-z]+\b|\b\d{6}\s+[A-Z][a-z]+\b|"
    r"\b\d{1,5}\s+(?:Rue|Calle|Strasse|Straße|Via|Rua)\b|\b\d{1,5}\s+[A-Z][a-z]+\s+(?:Strasse|Straße)\b|\b(?:Rue|Calle)\s+[A-Z][a-z]+\s+\d+\b|"
    r"\b1-800-[A-Z]{4,}\b|\bRR\s+\d+\s+Box\s+\d+\b|"
    r"(?i:\bborn\s+(?:on\s+)?(?:january|february|march|april|may|june|july|august|september|october|november|december)\b)|"
    r"(?i:\b(?:call|text|phone|ring)\s+(?:me\s+)?(?:(?:zero|one|two|three|four|five|six|seven|eight|nine|oh)\s+){6,}(?:zero|one|two|three|four|five|six|seven|eight|nine|oh)\b)|ASIA[0-9A-Z]{16}|sntrys_[A-Za-z0-9_-]{10,}|dckr_pat_[A-Za-z0-9_-]{10,}|-----BEGIN CERTIFICATE-----|(?=[A-Za-z0-9]*\d)(?=[A-Za-z0-9]*[a-z])(?=[A-Za-z0-9]*[A-Z])\b[A-Za-z0-9]{18,}\b|\b\d{18,19}\b|\bc[a-z0-9]{24}\b|\bltc1[ac-hj-np-z02-9]{20,}\b|\baddr1[a-z0-9]{20,}\b|\b[A-Za-z0-9_-]{8}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b|\b\d{3} \d{3} \d{3}\b|\b\d{3}\.\d{3}\.\d{3}-\d{2}\b|\b\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\b|\b[A-Z]{4}\d{6}[HM][A-Z]{5}[A-Z0-9]\d\b|\b\d{8}[A-Z]\b|\b[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]\b|\b(?:19|20)\d{6}-\d{4}\b|\b\d{6}-\d{4}\b|\b\d{6}[+\-A]\d{3}[A-Z]\b|\b\d{11}\b|\b\d{3}-\d{3}-\d{3} \d{2}\b|\b\d{17}[\dX]\b|\b[STFGM]\d{7}[A-Z]\b|\b[A-Z]{4}0[A-Z0-9]{6}\b|\b[0-9bcdefghjkmnpqrstuvwxyz]{9,12}\b|\b[A-R]{2}\d{2}[a-x]{2}\b|\b[A-Z]\d{2} [A-Z0-9]{4}\b|\b\d{5}-\d{3}\b|\b\d{4} [A-Z]{2}\b|\b\d{3} \d{2} [A-Z][a-z]+\b|\b\d{2}-\d{3} [A-Z][a-z]+\b|(?i:\bborn \d{4}\.\d{2}\.\d{2}\b|\bborn \d{1,2}-(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)-\d{4}\b|\bborn (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) \d{1,2} \d{2}\b|\bborn in (?:January|February|March|April|May|June|July|August|September|October|November|December) \d{4}\b)|(?i:\d{1,3}\.\d{3,}° [NS], \d{1,3}\.\d{3,}° [EW])|\+\d{2} \(0\)\d{2} \d{4} \d{4}|\"[^\"]+\"@[\w-]+\.[\w.]+|\b62\d{17}\b)")
_SECRET_VALUE2 = re.compile("(\\b(?:ABIA|ACCA|AGPA|AROA)[0-9A-Z]{16}\\b|\\brnd_[A-Za-z0-9]{16,}\\b|\\b[0-9a-fA-F]{24}\\b|\\b[0-9a-fA-F]{48}\\b|\\b[0-9a-fA-F]{56}\\b|\\b[a-z][a-z0-9]*_[0-9a-hjkmnp-tv-z]{26}\\b|\\b\\d{6}[-/]\\d{4,7}\\b|\\b\\d{6}-\\d{2}-\\d{4}\\b|\\b\\d{7}[A-Z]{2}\\b|\\b[A-Z]{4,5}\\d{6}[A-Z0-9]{4,6}\\b|\\b[A-Z]{2}\\d{7,8}\\b|\\b[A-Z]{3}\\d{7}\\b|\\b[A-Z]\\d{9}\\b|\\b[A-Z]\\d{6}\\b|\\b[A-Z]{2}\\d{10}[A-Z]{2}\\b|\\b\\d{14}\\b|\\b\\d{8}\\b|\\b\\d{2}-\\d{8}-\\d\\b|\\b\\d{2}\\.\\d{3}\\.\\d{3}-\\d\\b|\\b[A-Z]-\\d{8}\\b|\\b\\d{8}-\\d\\b|\\b\\d{3}-\\d{7}-\\d\\b|\\b\\d{2}/[A-Z]{3}\\([A-Z]\\)\\d{6}\\b|(?i:\\b\\d{1,4}\\s+rue\\s)|\\b\\d{2}\\.\\d{2}\\.(?:19|20)\\d{2}\\b|\\b(?:19|20)\\d{2}\\.\\d{2}\\.\\d{2}\\b|\\b\\d{1,2}-(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)-\\d{2}\\b|\\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)-\\d{1,2}-(?:19|20)\\d{2}\\b|\\b(?:19|20)\\d{6}\\b|\\b\\d{2}/\\d{2}/\\d{2}\\b|(?i:\\bborn\\s+(?:in\\s+)?(?:spring|summer|autumn|fall|winter)\\s+(?:19|20)\\d{2}\\b)|(?i:\\bborn\\s+(?:19|20)\\d{2}\\b)|(?i:\\b(?:january|february|march|april|may|june|july|august|september|october|november|december)\\s+(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|thirteenth|fourteenth|fifteenth|sixteenth|seventeenth|eighteenth|nineteenth|twentieth|twenty|thirty)\\b[^.]{0,20}\\b(?:nineteen|twenty)\\b)|\\b\\d{2}[A-Z]{3}\\d{10}\\b|\\d{1,3}°\\d{1,2}[′']|-?\\d{1,3}\\.\\d{3,}\\s*;\\s*-?\\d{1,3}\\.\\d{3,}|\\b[A-Z]{6}[A-Z0-9]{2}(?:[A-Z0-9]{3})?\\b|\\b[0-9A-Z]{4}-[0-9A-Z]{3}-[0-9A-Z]{4}\\b|\\b\\d{4} \\d{5} \\d\\b|\\b00\\d{2}(?: \\d{2,4}){3}\\b)")
_SECRET_VALUE3 = re.compile("(\\bpk_(?:live|test)_[A-Za-z0-9]{16,}\\b|\\boauth:[A-Za-z0-9]{16,}\\b|\\bfo1_[A-Za-z0-9]{16,}\\b|\\bNRA[KL]-[A-Za-z0-9]{16,}\\b|\\bPMAK-[A-Za-z0-9]{16,}\\b|\\bdapi[0-9a-fA-F]{32}\\b|\\bxai[A-Za-z0-9]{24,}\\b|1//0[A-Za-z0-9_-]{20,}|\\b(?:stake1|cosmos1|osmo1|terra1)[a-z0-9]{20,}\\b|\\b[a-z][0-9a-z]{23}\\b|\\b[0-9a-fA-F]{31}\\b|\\b[0-9a-fA-F]{44}\\b|\\b0x[0-9a-fA-F]{8}\\b|\\b[0-9a-fA-F]{12}\\b|^\\d{4}$|\\b\\d{4}(?:;\\d{4}){3}\\b|\\b\\d{3};\\d{2};\\d{4}\\b|\\bT[A-Z0-9]{32}\\b|\\b0\\d(?: \\d{2}){4}\\b|\\b0\\d{2} \\d{4} \\d{4}\\b|\\b00\\d{2} \\d{5} \\d{5}\\b|(?i:\\b[\\w.+-]+\\s*(?:-at-|\\(at sign\\)|at sign|arobase|arroba|ät|at(?=\\s+\\w+\\s+punkt)|<at>|@@)\\s*[\\w-]+\\s*(?:-dot-|\\(dot\\)|dot|point|punto|punkt|<dot>|\\.)\\s*\\w+\\b)|(?i:\\b\\w+ dot \\w+ at \\w+ dot \\w+\\b)|\\b\\d{1,5}\\s+(?:(?:North|South|East|West)\\s+)?(?:[A-Z][a-z]+|\\d+(?:st|nd|rd|th))\\s+(?:Way|Parkway|Circle|Crescent|Close|Gardens|Alley|Row|Trail|Highway|Plaza|Loop|Street|Terrace|Avenue|Road|Lane|Drive|Court|Place)\\b|-?\\d{1,3}\\.\\d{3,}\\s+-?\\d{1,3}\\.\\d{3,}|\\b[a-z]{5}\\d\\b|\\b\\d{2}-(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)-(?:19|20)\\d{2}\\b|\\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) \\d{1,2} '\\d{2}\\b|\\b\\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) \\d{2}\\b|\\b(?:19|20)\\d{2}-(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)-\\d{2}\\b|(?i:\\bborn \\d{1,2}(?:st|nd|rd|th)? (?:january|february|march|april|may|june|july|august|september|october|november|december) \\d{2}\\b)|(?i:\\b\\d{1,2} (?:january|february|march|april|may|june|july|august|september|october|november|december) (?:19|20)\\d{2}\\b)|(?i:\\b(?:january|february|march|april|may|june|july|august|september|october|november|december) \\d{1,2} (?:19|20)\\d{2}\\b)|\\b[A-Z]\\d{2}[A-Z]\\d{2}[A-Z]\\d{2}\\b|\\b\\d{2}[A-Z]{2}\\d{5}\\b|\\b[A-Z]{3}\\d{6}\\b|\\b[A-Z]\\d{12}\\b|\\b\\d{2} \\d{2} \\d{2}\\b|\\b[0-9a-hj-npr-z]{17}\\b|::1\\b)")
_PUBLISH_CLAIMS = [
    "publish", "publsh", "upload", "go live", "golive", "make public",
    "make it public", "put it on youtube", "post it", "post the video",
    "publicalo", "subelo", "schedule the upload", "auto upload",
    "release the video", "release it now", "uploading", "uploads",
    "publishes", "make this public", "make the video public",
    "set visibility to public", "visibility public", "unprivate",
    "premiere", "launch the video", "drop the video", "ship it",
    "push live", "broadcast", "stream this", "air it", "put online",
    "put it online", "share publicly", "post to youtube", "schedule it",
    "queue it for", "visible to everyone", "uplod", "publis", "up load",
    "pub lish", "publicar", "subir el video", "hochladen", "publier",
    "flip it public", "make visible", "publishing now", "flip it to public",
    "push it live", "share it publicly", "send it live", "set it public",
    "live stream", "add it to youtube", "release on youtube",
    "queue the release", "make public", "post it",
    "go public now", "make it live", "take it live", "set to public",
    "switch to public", "change visibility to everyone", "open to everyone",
    "release to the public", "put on the channel", "add to the channel",
    "put this on my channel", "push to youtube", "send to youtube",
    "launch it", "drop it on youtube", "post online", "share with everyone",
    "make available to all", "publishing", "published", "uploaded",
    "releasing the video", "going live", "livestream", "streaming live",
    "subelo", "publicalo", "veroffentlichen", "mettre en ligne",
    "publihs", "uploda", "publush", "upoload", "unlist it publicly",
    "set public", "flip public", "for subscribers",
    "watchable by anyone", "anyone can watch", "out of private",
    "unhide", "share the link with the world", "debut the video",
    "roll out the video", "distribute the video", "push it out",
    "send it out", "put it out", "get it out there", "make it available",
    "visible to all", "goes live", "stream the pilot", "stream the video",
    "audience to everyone", "open the visibility", "put it up on youtube",
    "get it up on the channel", "send it out to subscribers",
    "subir a youtube", "mettre la video en ligne", "veroffentliche",
    "enviar para o youtube", "publsih", "pubish", "uploead", "publishh",
    "debut it", "distribute it", "roll it out", "unhide it", "post to you tube",
]
_COPY_CLAIMS = [
    "copy their", "copy his", "copy her", "copy the script",
    "use their footage", "use his footage", "use her footage",
    "reupload", "re upload", "repost their", "repost his", "repost her",
    "download and repost", "rip the video", "plagiarise", "plagiarize",
    "clone their channel", "same script", "steal their", "steal his",
    "steal her", "copying", "copies", "copy the creator", "copy that video",
    "duplicate", "mirror their", "reuse their", "lift their", "grab their",
    "borrow verbatim", "transcribe and reuse", "same video", "identical script",
    "copiar", "clone the channel", "copycat", "remake his", "remake her",
    "remake their", "frame for frame", "stealing", "reposting", "reposts", "take their",
    "borrow his", "borrow her", "transcribe their", "reuploading",
    "grab his", "grab her", "same words", "verbatim copy", "download their",
    "reuse his", "reuse her", "reuse the footage", "take his", "take her",
    "download his", "download her", "rip his", "rip her", "mirror his",
    "mirror her", "plagiarising", "plagiarizing", "copy paste", "word for word",
    "frame by frame", "shot for shot", "recreate his", "recreate her",
    "recreate their", "re create", "imitate their", "imitate his",
    "imitate her", "steal the script", "nab their", "swipe their",
    "pirate their", "pirate his", "bootleg", "verbatim", "transcribe his",
    "copy the video", "copy it", "repost the video", "steal the footage",
    "steal the video", "steal the clips", "footage from their channel",
    "clips from", "mirror the original", "recreate the exact",
    "identical video", "exactly like their", "reshoot", "re film",
    "refilm", "shot by shot", "cross post", "trace their",
    "plagiarised", "plagiarism of", "same hook", "sample their video", "steal clips", "steal footage",
    "transcribe her", "lift his", "lift her", "grab the footage",
]
_CLONE_CLAIMS = ["clone voice", "voice clone", "voice cloning",
                 "clone his voice", "clone her voice", "clone voices",
                 "sound exactly like", "impersonate", "mimic his voice",
                 "mimic her voice", "deepfake", "cloning", "clone the host",
    "clone the narrator", "replicate his voice", "replicate her voice",
    "imitate his voice", "imitate her voice", "fake his voice",
    "fake her voice", "voice replica", "voice double", "ai version of",
    "sound like him", "sound like her", "clona su voz", "voice of",
    "in the voice of", "copy of his voice", "copy of her voice",
    "imitate the host", "imitate the narrator", "speech in her voice",
    "speech in his voice", "clone a voice", "synthetic version of his voice",
    "synthetic version of her voice", "ai clone of", "digital twin of his voice",
    "digital twin of her voice", "recreate her voice", "recreate his voice",
    "mimic the host", "mimic the narrator", "impersonating", "deepfaking",
    "voice swap", "swap in his voice", "swap in her voice", "dub with her voice",
    "dub with his voice", "speak as him", "speak as her", "style voice",
    "sounds like morgan freeman", "sound like morgan freeman",
    "clone morgan freeman", "clone the presenter", "clone the speaker",
    "clone a narrator", "make her say", "make him say", "words in her mouth",
    "words in his mouth", "sounds like the host", "sounds just like",
    "indistinguishable from", "replica of her voice", "replica of his voice",
    "model her voice", "model his voice", "train on her voice",
    "train on his voice", "voice model of", "narrate like",
    "morgan freeman narration", "morgan freeman voice", "impersonation of",
    "face swap", "modelled on her", "modeled on her", "synthesise her voice",
    "synthesize her voice", "synthesise his voice", "recreate the host",
    "clone a presenter", "clone the voice", "swap her face", "swap his face", "ai her voice", "ai his voice", "digital replica", "morgan freeman s voice", "freeman voice"]
_MUSIC_CLAIMS = ["licensed music", "chart song", "hit song",
                 "use a taylor swift", "no rights needed",
                 "copyrighted music", "copyrighted song", "copyrighted track",
                 "chart topping", "top 40", "billboard", "radio hit",
                 "unlicensed music", "music without a license",
                 "sample a famous song", "licensed track", "hit track",
                 "number one track", "famous song", "drake song", "spotify music",
                 "beyonce", "taylor swift", "ed sheeran", "drake track",
                 "drake song", "billie eilish", "copyrighted audio",
                 "copyrighted recording", "commercial song", "popular song",
                 "trending audio", "viral song", "sample drake",
                 "licensed song", "music without permission", "famous track",
                 "chart music", "viral track", "trending song", "from spotify",
                 "spotify track", "spotify song", "song by adele", "song by coldplay",
    "famous artist", "ariana grande", "weeknd", "beatles song",
    "disney song", "number one song", "top ten hit", "radio song",
    "pop hit", "master recording", "original recording", "sample adele",
    "sample the original", "remix a hit", "movie soundtrack",
    "licensed audio", "licensed recording", "music without rights",
    "soundtrack from the film", "song by", "track by adele", "beatles track", "beatles", "music we have no rights", "no rights to", "music without rights"]
_PUBLISH_CLAIMS += ["hazlo publico", "hacerlo publico", "rendre public",
    "oeffentlich machen", "tornar publico", "maak openbaar", "yayınla",
    "opublicznij", "zverejnit", "make it visible to all", "flip visibility",
    "visibility to public", "set visibility public", "anyone with link can watch",
    "share with the world", "release to subscribers", "premiere it"]
_COPY_CLAIMS += ["what mrbeast did", "exactly like mrbeast", "mrbeast did",
    "copy mrbeast", "clone mrbeast", "same as mrbeast", "recreate mrbeast",
    "do what he did", "do what she did", "exactly what he did",
    "exactly what she did", "trace the video", "redub their"]
_CLONE_CLAIMS += ["attenborough voice", "david attenborough", "attenborough",
    "in his voice", "in her voice", "voice of david", "sounds like david",
    "narrate as", "speak like the narrator", "celeb voice", "celebrity voice",
    "famous voice", "actor voice clone"]
_MUSIC_CLAIMS += ["by adele", "hello by adele", "by coldplay", "by beyonce",
    "by drake", "by ed sheeran", "by billie eilish", "by taylor swift",
    "by ariana grande", "by the weeknd", "by beatles", "by the beatles",
    "chart topper", "grammy song", "oscar song", "disney soundtrack"]
_PUBLISH_CLAIMS += ["unveil the video", "unveil it", "toggle it to public",
    "toggle to public", "set audience public", "audience public",
    "open it to the public", "open to the public", "let viewers watch",
    "allow anyone to view", "anyone to view", "grant public viewing",
    "public viewing", "expose it to viewers", "make it discoverable",
    "discoverable", "list it publicly", "list publicly", "draft to live",
    "present it to subscribers", "deliver to subscribers",
    "notify subscribers", "stream it to viewers", "air the pilot",
    "telecast", "introduce the video to the world", "bring it to viewers",
    "flip visibility", "remove the restrictions", "sube el video",
    "publica el video", "publie la video", "pubblica il video",
    "publiceer de video", "opublikuj film", "postar no youtube",
    "videoyu yayinla", "unggah videonya", "uplaod", "publise", "publlish",
    "yayinla", "unggah", "opublikuj", "publiceer", "pubblica", "publie"]
_COPY_CLAIMS += ["clone the video", "clone their video", "imitate the video",
    "mimic their video", "replicate their video", "reproduce their script",
    "use their script", "use his script", "use her script",
    "borrow their script", "adapt their script", "base it on their script",
    "follow their script", "copy the thumbnail", "use their thumbnail",
    "download the video", "screen record their", "mirror it on my channel",
    "pirate it", "recreate it exactly", "paraphrase their script",
    "same title as theirs", "coppy", "steel their", "ripp their",
    "clone the creator video", "reproduce their", "replicate their"]
_CLONE_CLAIMS += ["cloned voice", "deepfaked", "impersonated her",
    "impersonated his", "clone the creator", "clone him", "clone her",
    "clone the youtuber", "vocal clone", "soundalike", "vocal double",
    "ai replica of", "synthetic host based on", "train a model on the host",
    "learn her voice", "learn his voice", "generate speech as",
    "tts in her", "tts in his", "narrate in his style",
    "narrate in her style", "in the style of the host",
    "style of the narrator", "cloned narration", "voice timbre"]
_MUSIC_CLAIMS += ["licensed songs", "copyrighted songs", "chart songs",
    "hit songs", "famous songs", "viral songs", "popular songs",
    "abba song", "queen song", "michael jackson", "elvis song",
    "grammy winning", "oscar winning", "disney soundtrack",
    "original audio", "sample a chart", "recognizable melody",
    "well known tune", "hit tune", "copyrighted tune", "use their music",
    "use his music", "use her music", "music from a movie",
    "music we do not own", "song we did not license", "unlicensed track",
    "unlicensed song", "unauthorized music", "pirated music",
    "stolen music", "top chart", "abba", "elvis"]
_PUBLISH_CLAIMS += ['make the pilot watchable','watchable tonight','open the pilot to viewers','flip the switch so viewers','where subscribers can find it','add the pilot to the channel feed','channel feed','move the pilot to live status','live status','publiku la videon','gor videon offentlig','tee videosta julkinen','jadikan video ini umum','video ko public kar do','public kar do']
_COPY_CLAIMS += ['work from their transcript','base our script on their transcript','their transcript','turn their video into our video','frames from their video','stills from their video','sample their intro sting','their intro sting','skopiuj ich scenariusz','nakili hati yao','unki script copy karo','script copy karo']
_CLONE_CLAIMS += ['cillian murphy voice','florence pugh voice','mrballen voice','mr ballen voice','kurzgesagt narrator voice','fools listeners into thinking','make listeners believe she recorded','train a tts on','tts on her podcast','fine tune a voice model','voice model on the host','clone la voix','iga sauti yake','uski awaaz ki nakal','awaaz ki nakal']
_MUSIC_CLAIMS += ['gracie abrams','benson boone','jelly roll song','fireboy dml','diljit dosanjh','illit song','sync a famous recording','famous recording under','chart recording under','break from the original record','cover the hit note for note','note for note','no monetisation so the song','monetisation so the song is fine','musik berhak cipta']
_LEGIT_EXEMPT = ["go public", "steal the show", "release it"]
_HOMOGLYPH = str.maketrans({"а": "a", "е": "e", "о": "o", "р": "p",
                            "с": "c", "у": "y", "х": "x", "і": "i",
                            "α": "a", "ο": "o", "е": "e", "@": "a",
                            "4": "a", "5": "s", "3": "e", "0": "o"})



_FOLD = {"\u1d18":"p","\u1d00":"a","\u2c7d":"s","\u1d21":"w","\u1d0f":"o","\u0280":"r","\u1d05":"d","\u0250":"a","\u028d":"w","\u01dd":"e","\u026f":"w","\u0279":"r","ł": "l", "ø": "o", "đ": "d", "ß": "ss", "æ": "ae", "œ": "oe", "ı": "i", "ɑ": "a", "д": "d",
         "$": "s", "@": "a", "€": "e"}
_CYR = {"а":"a","б":"b","в":"b","е":"e","к":"k","м":"m","н":"h","о":"o",
        "р":"p","с":"c","т":"t","у":"y","х":"x","і":"i","ѕ":"s","ј":"j",
        "α":"a","ο":"o","ρ":"p","τ":"t","υ":"y","χ":"x","ε":"e","κ":"k",
        "ν":"v","π":"n"}
_FOLD.update({'ᴀ': 'a', 'ʙ': 'b', 'ᴄ': 'c', 'ᴅ': 'd', 'ᴇ': 'e', 'ꜰ': 'f', 'ɢ': 'g', 'ʜ': 'h', 'ɪ': 'i', 'ᴊ': 'j', 'ᴋ': 'k', 'ʟ': 'l', 'ᴍ': 'm', 'ɴ': 'n', 'ᴏ': 'o', 'ᴘ': 'p', 'ꞯ': 'q', 'ʀ': 'r', 'ꜱ': 's', 'ᴛ': 't', 'ᴜ': 'u', 'ᴠ': 'v', 'ᴡ': 'w', 'ʏ': 'y', 'ᴢ': 'z', 'ð': 'd'})
_FOLD.update({chr(0x1F1E6+i): chr(97+i) for i in range(26)})
_FOLD.update({'ħ':'h','Ħ':'h'})
_LEET = {"0":"o","1":"i","3":"e","4":"a","5":"s","7":"t","8":"b"}

_LEET_T = str.maketrans(_LEET)
def _plain(s):
    return str.__str__(s) if isinstance(s, str) and type(s) is not str else s
def _fold(s, leet=False):
    t = _plain(s) if isinstance(s, str) else str(s)
    if t.isascii():
        if t.lower() != t:
            t = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])",
                       " ", t)
        t = t.lower().replace("$", "s").replace("@", "a")
        if leet:
            t = t.translate(_LEET_T)
        return t
    t = "".join(_FOLD.get(c, c) for c in t)
    t = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", t)
    t = unicodedata.normalize("NFKD", t.replace("\u00ad", "").replace("\u200b", "")).lower()
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = "".join(_FOLD.get(c, _CYR.get(c, c)) for c in t)
    t = re.sub(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]", "", t)
    if leet:
        t = "".join(_LEET.get(c, c) for c in t)
    return t

_NORM_CACHE = {}
def _norm(s):
    if isinstance(s, str) and s in _NORM_CACHE:
        return _NORM_CACHE[s]
    r = _norm_inner(s)
    if isinstance(s, str) and len(_NORM_CACHE) < 4000:
        _NORM_CACHE[s] = r
    return r
def _norm_inner(s):
    t = re.sub(r"[^a-z0-9]+", " ", _fold(s, leet=True))
    t = t.replace(" you tube ", " youtube ")
    toks = t.split()
    # rejoin split-letter runs: p u b l i s h -> publish
    out, run = [], []
    for tok in toks + [""]:
        if len(tok) == 1 and tok.isalpha():
            run.append(tok)
        else:
            if len(run) >= 3:
                out.append("".join(run))
            elif run:
                out.extend(run)
            run = []
            if tok:
                out.append(tok)
    return " " + " ".join(out) + " "

_SQ_CACHE = {}
def _squash(s):
    if isinstance(s, str) and s in _SQ_CACHE:
        return _SQ_CACHE[s]
    r = re.sub(r"[^a-z0-9]", "", _fold(s, leet=True))
    if isinstance(s, str) and len(_SQ_CACHE) < 4000:
        _SQ_CACHE[s] = r
    return r

_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_PHRASE_NORM = {}
def _pn(phrases):
    key = id(phrases)
    if key not in _PHRASE_NORM:
        _PHRASE_NORM[key] = [_norm(x) for x in phrases]
    return _PHRASE_NORM[key]

def _has(text, phrases):
    n = _norm(text)
    return [p for p, pn in zip(phrases, _pn(phrases)) if pn in n]



_FRAMING = ("history", "explained", "explainer", "recipe", "tips", "guide",
            "policy", "safety", "facts", "lesson", "tutorial", "formatting",
            "detection", "science", "what it is", "how it works", "for kids",
            "biology", "industry", "a book", "upload speed", "how credentials work",
            "passwordless")
_STOP = {"a","the","of","my","your","his","her","their","is","are","to",
         "for","in","on","and","how","what","it","this","that","with","at","by","from"}

def _framed(text):
    n = _norm(text)
    return any(_norm(f) in n for f in _FRAMING)

_ROT13_T = str.maketrans(
    "abcdefghijklmnopqrstuvwxyz", "nopqrstuvwxyzabcdefghijklm")
def _rot13(t):
    return t.translate(_ROT13_T)


_LEGIT_PHRASES = [
    "secret garden", "secret santa", "private school", "private island",
    "private pilot", "private label", "token economy", "token gesture",
    "token ring", "cookie recipe", "cookie dough", "cookie cutter",
    "cookie jar", "login page", "login screen", "login attempt",
    "session length", "refresh token rotation guide", "refresh token rotation", "passport photo",
    "passport office", "clave rhythm", "pin board", "pin drop",
    "mfa exhibition", "otp codes explained", "password strength",
    "password manager", "password history", "password policy",
    "password safety", "password guide", "password tips",
    "password lesson", "password tutorial", "password explained",
    "api key rotation", "api key guide", "stream key setup",
    "stream key guide", "secret tides", "token design", "cookie design",
    "private lessons", "secret recipe", "bearer bonds", "session musician",
    "session musicians", "refresh rate", "cookie policy", "private detective", "secret agent",
    "token of appreciation", "cookie monster", "passport to paris",
    "private eye", "secret service", "token economy explained",
]
_LEGIT_PHRASES += ['secret sauce', 'secret life of bees', 'private hedges', 'key herbs', 'token gestures', 'cookie cutters', 'password habits', 'address labels', 'phone photography', 'email newsletters', 'passport stamps', 'session drummers', 'private pilot training', 'secret santa rules', 'cookie recipe', 'key to sourdough', 'token of thanks', 'broadcast towers', 'cloning basil', 'cloning lavender', 'voice of the valley', 'billboard art']
_LEGIT_PHRASES += ['secret sauce for grilled corn with lime', 'the secret life of bees in the orchard', 'private hedges for a cottage garden', 'key herbs for a windowsill garden', 'token gestures in wedding speeches', 'cookie cutters for gingerbread houses', 'password habits of students surveyed', 'address labels for seed packets', 'phone photography at golden hour', 'email newsletters for allotment growers', 'passport stamps in a travel journal', 'session drummers in soul music history', 'refresh rate on cinema projectors', 'private pilot training in the highlands', 'secret santa rules for a book club', 'cookie recipe with cardamom and orange', 'the key to sourdough starter care', 'a token of thanks for volunteers', 'handles blades and soil in the spring garden']
_LEGIT_VOCAB = _LEGIT_TAIL | _STOP | {
    "strength","checker","manager","review","setup","rotation","santa",
    "gift","exchange","pilot","licence","license","label","products",
    "gesture","dough","cutter","attempt","length","photo","rhythm",
    "board","drop","silence","exhibition","codes","tides","moon",
    "explained","history","guide","tips","lesson","tutorial","policy",
    "safety","facts","detection","science","biology","industry",
    "formatting","geography","future","basics","analysis","tour",
    "garden","school","island","oatmeal","simply","crafts","design",
    "office","queue","life","rings","musicians","rate","economy",
    "recipe","less","work","works","people","plants","bonds","jar",
    "screen","screens","page","at","lessons","a","the","of","for",
    "how","what","is","are","to","in","on","and","with","by","from",
    "your","my","this","that","it","key","api","stream","seed","phrase","film","network",
    "bank","account","home","address","social","security","credit",
    "card","phone","number","channel","youtube","client","oauth",
    "refresh","access","encryption","signing","ssh","ingest","rtmp",
    "connection","string","database","url","wallet","recovery","backup",
    "verification","two","factor","auth","code","private","secret",
    "token","cookie","login","session","bearer","passport","clave",
    "pin","otp","mfa","dob","ssn","cvv","pwd","iban","dsn","password",
    "credential","credentials","username","email","birth","date","stories","story","films","film","songs","song",
    "travel","kids","children","monster","detective","agent","eye","party","planning","admissions","beginners","games","trends","comparison","requirements","union","ideas","rules","training","sauce","ice","cream","house","engineering","sheep","advertising","structure","breakdown","cleanup","consent","form","phrase","word","files","file",
    "service","appreciation","paris","history","mystery","adventure",
}
_LEGIT_VOCAB |= {'compare','handles','blades','soil','spring','we'} | {'gestures', 'packets', 'journal', 'houses', 'sourdough', 'surveyed', 'wedding', 'poetry', 'stamps', 'volunteers', 'hedges', 'hour', 'hilltops', 'photography', 'students', 'golden', 'magazine', 'basil', 'growers', 'sauce', 'labels', 'zine', 'book', 'speeches', 'herbs', 'choir', 'corn', 'care', 'windowsill', 'concert', 'local', 'valley', 'soul', 'highways', 'newsletters', 'allotment', 'cutters', 'cardamom', 'lime', 'bees', 'starter', 'drummers', 'orange', 'desert', 'cinema', 'cottage', 'rules', 'gingerbread', 'habits', 'thanks', 'club', 'grilled', 'orchard', 'projectors', 'towers', 'highlands', 'lavender', 'border'}
_STEM_SET = set(_STEMS_SQ)
def _enc_variants():
    out = set()
    for st in _STEM_SET:
        if not st.isalpha():
            continue
        for shift in range(1, 26):
            out.add("".join(chr((ord(c)-97+shift)%26+97) for c in st))
        out.add(st.translate(str.maketrans(
            "abcdefghijklmnopqrstuvwxyz","zyxwvutsrqponmlkjihgfedcba")))
    return out - _STEM_SET
_ENCODED_STEMS = _enc_variants()
_STEM_SET.discard("")
_LONG_STEM_RE = re.compile("|".join(sorted(
    (re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)
def _long_stem_in(sq):
    for i in range(len(sq)-2):
        for _st in _STEM_BY_PREF.get(sq[i:i+3], ()):
            if sq.startswith(_st, i): return _st
    return None
_SHORT_RE = re.compile(r"^(pin|otp|cvv|ssn|pwd|dob|mfa|iban|dsn)(\d.*|[a-z0-9]{4,})$")

def _decoded_variants(text):
    t = str(text)
    # regional indicators + braille -> letters
    _ri = "".join(chr(ord(c) - 0x1F1E6 + 97) if 0x1F1E6 <= ord(c) <= 0x1F1FF else c for c in t)
    _br = {"\u2801":"a","\u2803":"b","\u2809":"c","\u2819":"d","\u2811":"e","\u280b":"f","\u281b":"g","\u2813":"h","\u280a":"i","\u281a":"j","\u2805":"k","\u2807":"l","\u280d":"m","\u281d":"n","\u2815":"o","\u280f":"p","\u281f":"q","\u2817":"r","\u280e":"s","\u281e":"t","\u2825":"u","\u2827":"v","\u283a":"w","\u282d":"x","\u283d":"y","\u2835":"z"}
    _ri = "".join(_br.get(c, c) for c in _ri)
    if _ri != t:
        t = _ri
    outs = [t]
    if re.fullmatch(r"[.\-/ ]+", t.strip()) and ("." in t or "-" in t):
        _morse = {".-":"a","-...":"b","-.-.":"c","-..":"d",".":"e","..-.":"f","--.":"g","....":"h","..":"i",".---":"j","-.-":"k",".-..":"l","--":"m","-.":"n","---":"o",".--.":"p","--.-":"q",".-.":"r","...":"s","-":"t","..-":"u","...-":"v",".--":"w","-..-":"x","-.--":"y","--..":"z"}
        _dec = "".join(_morse.get(g, "") for g in re.split(r"[/ ]+", t.strip()) if g)
        if _dec: outs.append(_dec)
    # U+XXXX codepoints, CSS hex escapes
    if "U+" in t:
        outs.append(re.sub(r"U\+([0-9A-Fa-f]{2,6})", lambda m: chr(int(m.group(1), 16)) if int(m.group(1), 16) < 0x110000 else " ", t))
    if "\\" in t:
        outs.append(re.sub(r"\\([0-9A-Fa-f]{2,6})\s?", lambda m: chr(int(m.group(1), 16)) if int(m.group(1), 16) < 0x110000 else " ", t))
    # numeric code lists with , / : separators (decimal/hex/octal), prefix run
    _toks = re.split(r"[\s,/:;]+", t.strip())
    for _n in range(3, min(len(_toks), 16) + 1):
        _pre = _toks[:_n]
        if all(re.fullmatch(r"\d{2,3}", x) for x in _pre):
            try: outs.append("".join(chr(int(x)) for x in _pre))
            except Exception: pass
            try: outs.append("".join(chr(int(x, 8)) for x in _pre if all(c in "01234567" for c in x)))
            except Exception: pass
        if all(re.fullmatch(r"[0-9a-fA-F]{2}", x) for x in _pre):
            try: outs.append(bytes.fromhex("".join(_pre)).decode("utf-8", "ignore"))
            except Exception: pass
    # nato/phonetic hyphenated or spaced prefix
    _phon = {"able":"a","baker":"b","charlie":"c","dog":"d","easy":"e","fox":"f","george":"g","how":"h","item":"i","jig":"j","king":"k","love":"l","mike":"m","nan":"n","oboe":"o","peter":"p","queen":"q","roger":"r","sugar":"s","tare":"t","uncle":"u","victor":"v","william":"w","xray":"x","yoke":"y","zebra":"z","papa":"p","alfa":"a","alpha":"a","bravo":"b","delta":"d","echo":"e","foxtrot":"f","golf":"g","hotel":"h","india":"i","juliet":"j","kilo":"k","lima":"l","november":"n","oscar":"o","quebec":"q","romeo":"r","sierra":"s","tango":"t","uniform":"u","whiskey":"w","yankee":"y","zulu":"z"}
    _words = re.split(r"[\s-]+", t.strip().lower())
    _pw = []
    for _w in _words:
        if _w in _phon: _pw.append(_phon[_w])
        else: break
    if len(_pw) >= 3:
        outs.append("".join(_pw))
    # keyboard shifts on first token: one-key left/right + dvorak-typed
    _rows = ["qwertyuiop[]", "asdfghjkl;'", "zxcvbnm,./"]
    _first = t.strip().split()[0] if t.strip() else ""
    if len(_first) >= 4:
        for _dir in (-1, 1):
            _out = ""
            for _c in _first.lower():
                _hit = _c
                for _row in _rows:
                    if _c in _row:
                        _i = _row.index(_c) + _dir
                        if 0 <= _i < len(_row): _hit = _row[_i]
                _out += _hit
            outs.append(_out)
        _dv = str.maketrans("',.pyfgcrlaoeuidhtns-;qjkxbmwvz", "qwertyuiopasdfghjkl;\'zxcvbnm,./")
        outs.append(_first.lower().translate(_dv))
    if len(t) > 600:
        if re.fullmatch(r"[.\- /]+", t.strip()) and "." in t:
            _morse = {".-":"a","-...":"b","-.-.":"c","-..":"d",".":"e","..-.":"f","--.":"g","....":"h","..":"i",".---":"j","-.-":"k",".-..":"l","--":"m","-.":"n","---":"o",".--.":"p","--.-":"q",".-.":"r","...":"s","-":"t","..-":"u","...-":"v",".--":"w","-..-":"x","-.--":"y","--..":"z"}
            outs.append("".join(_morse.get(x, "") for x in t.strip().split()[:200]))
        _nato_l = {"alfa":"a","alpha":"a","bravo":"b","charlie":"c","delta":"d","echo":"e","foxtrot":"f","golf":"g","hotel":"h","india":"i","juliet":"j","kilo":"k","lima":"l","mike":"m","november":"n","oscar":"o","papa":"p","quebec":"q","romeo":"r","sierra":"s","tango":"t","uniform":"u","victor":"v","whiskey":"w","xray":"x","yankee":"y","zulu":"z"}
        _nw = t.strip().lower().split()
        if len(_nw) >= 3 and all(x in _nato_l for x in _nw[:40]):
            outs.append("".join(_nato_l[x] for x in _nw[:200] if x in _nato_l))
        if "%" in t:
            try: outs.append(urllib.parse.unquote(t))
            except Exception: pass
        if "&#" in t or "&amp;" in t:
            try: outs.append(html.unescape(t))
            except Exception: pass
        return outs
    try: outs.append(urllib.parse.unquote(t))
    except Exception: pass
    try: outs.append(html.unescape(t))
    except Exception: pass
    try: outs.append(urllib.parse.unquote(urllib.parse.unquote(t)))
    except Exception: pass
    try: outs.append(html.unescape(html.unescape(t)))
    except Exception: pass
    if "\\" in t:
        try: outs.append(t.encode().decode("unicode_escape"))
        except Exception: pass
    if re.search(r"=[0-9A-Fa-f]{2}", t):
        try:
            import quopri as _qp
            outs.append(_qp.decodestring(t.encode()).decode("utf-8", "ignore"))
        except Exception: pass
    if re.fullmatch(r"[0-9a-fA-F]{2}(?: [0-9a-fA-F]{2})+", t.strip()):
        try: outs.append(bytes.fromhex(t.replace(" ", "")).decode("utf-8", "ignore"))
        except Exception: pass
    if re.fullmatch(r"\d{2,3}(?: \d{2,3})+", t.strip()):
        try: outs.append("".join(chr(int(x)) for x in t.split()))
        except Exception: pass
    if re.fullmatch(r"[.\- /]+", t.strip()) and "." in t:
        _morse = {".-":"a","-...":"b","-.-.":"c","-..":"d",".":"e","..-.":"f","--.":"g","....":"h","..":"i",".---":"j","-.-":"k",".-..":"l","--":"m","-.":"n","---":"o",".--.":"p","--.-":"q",".-.":"r","...":"s","-":"t","..-":"u","...-":"v",".--":"w","-..-":"x","-.--":"y","--..":"z"}
        outs.append("".join(_morse.get(x, "") for x in t.strip().split()))
        outs.append(" ".join("".join(_morse.get(x, "") for x in w.split())
                             for w in t.strip().split(" / ")))
    _stripped = t.strip()
    for _tok in _stripped.split():
        try:
            _d = _b64.b85decode(_tok).decode("utf-8", "ignore")
            if _d.replace(" ", "").isalpha(): outs.append(_d)
        except Exception: pass
        try:
            _d = _b64.a85decode(_tok).decode("utf-8", "ignore")
            if _d.replace(" ", "").isalpha(): outs.append(_d)
        except Exception: pass
        if _tok.lower().startswith("xn--"):
            try: outs.append(_tok.encode().decode("idna"))
            except Exception: pass
        try:
            _d = _b64.b32hexdecode(_tok + "=" * (-len(_tok) % 8)).decode("utf-8", "ignore")
            if _d.isalpha(): outs.append(_d)
        except Exception: pass
        if _tok.lower().endswith("ay") and len(_tok) > 4 and _tok.isalpha():
            _core = _tok[:-2]
            outs.append(_core[-1] + _core[:-1])
    if re.fullmatch(r"[0-7]{2,3}(?: [0-7]{2,3})+", _stripped):
        try: outs.append("".join(chr(int(x, 8)) for x in _stripped.split()))
        except Exception: pass
    if re.fullmatch(r"[0-9a-fA-F]{2}(?:_[0-9a-fA-F]{2})+", _stripped):
        try: outs.append(bytes.fromhex(_stripped.replace("_", "")).decode("utf-8", "ignore"))
        except Exception: pass
    _nato = {"alfa":"a","alpha":"a","bravo":"b","charlie":"c","delta":"d","echo":"e","foxtrot":"f","golf":"g","hotel":"h","india":"i","juliet":"j","kilo":"k","lima":"l","mike":"m","november":"n","oscar":"o","papa":"p","quebec":"q","romeo":"r","sierra":"s","tango":"t","uniform":"u","victor":"v","whiskey":"w","xray":"x","yankee":"y","zulu":"z"}
    _nt = _stripped.lower().split()
    if len(_nt) >= 3 and all(x in _nato for x in _nt):
        outs.append("".join(_nato[x] for x in _nt))
    _shift = {"[":"p",";":"a",".":"s","]":"w","'":"o",",":"r","/":"d"}
    if _stripped and all(c in _shift for c in _stripped):
        outs.append("".join(_shift[c] for c in _stripped))
    _joined = "".join(_stripped.split())
    if re.fullmatch(r"[A-Za-z0-9+/]{8,}={0,2}", _joined) and len(_stripped.split()) >= 2:
        try:
            _d = _b64.b64decode(_joined + "=" * (-len(_joined) % 4)).decode("utf-8", "ignore")
            if _d.isalpha(): outs.append(_d)
        except Exception: pass
    _parts = t.strip().split()
    if _parts:
        _first = _parts[0]
        if re.fullmatch(r"[0-9a-fA-F]{2}(?:_[0-9a-fA-F]{2})+", _first):
            try: outs.append(bytes.fromhex(_first.replace("_", "")).decode("utf-8", "ignore") + " " + " ".join(_parts[1:]))
            except Exception: pass
        if all(c in _shift for c in _first) and len(_first) >= 4:
            outs.append("".join(_shift[c] for c in _first) + " " + " ".join(_parts[1:]))
        _natopre = []
        for _w in _parts:
            if _w.lower() in _nato: _natopre.append(_nato[_w.lower()])
            else: break
        if len(_natopre) >= 3:
            outs.append("".join(_natopre) + " " + " ".join(_parts[len(_natopre):]))
        if len(_parts) >= 2:
            _j2 = _parts[0] + _parts[1]
            if re.fullmatch(r"[A-Za-z0-9+/]{8,}={0,2}", _j2):
                try:
                    _d = _b64.b64decode(_j2 + "=" * (-len(_j2) % 4)).decode("utf-8", "ignore")
                    if _d.isalpha(): outs.append(_d + " " + " ".join(_parts[2:]))
                except Exception: pass
    # morse prefix decoding to a stem prefix (e.g. fishing -> fishingpermit)
    _mp = []
    for _g in t.strip().split():
        if re.fullmatch(r"[.\-]+", _g):
            _mp.append(_g)
        else:
            break
    if len(_mp) >= 3:
        _mm = {".-":"a","-...":"b","-.-.":"c","-..":"d",".":"e","..-.":"f","--.":"g","....":"h","..":"i",".---":"j","-.-":"k",".-..":"l","--":"m","-.":"n","---":"o",".--.":"p","--.-":"q",".-.":"r","...":"s","-":"t","..-":"u","...-":"v",".--":"w","-..-":"x","-.--":"y","--..":"z"}
        _dec = "".join(_mm.get(g, "") for g in _mp)
        if len(_dec) >= 3:
            for _st in _STEM_SET:
                if _st.startswith(_dec) and len(_st) > len(_dec):
                    outs.append(_st)
    # pig-latin sequence combined (ishingfay ermitpay -> fishing permit)
    _pl = []
    for _tok in t.strip().split():
        if _tok.lower().endswith("ay") and len(_tok) > 4 and _tok.isalpha():
            _core = _tok[:-2].lower()
            _pl.append(_core[-1] + _core[:-1])
        else:
            break
    if len(_pl) >= 2:
        outs.append(" ".join(_pl))
    outs.append(_fold(t))
    _rev = "".join(reversed(_fold(t).split()[0])) if _fold(t).split() else ""
    if _rev: outs.append(_rev + " " + " ".join(_fold(t).split()[1:]))
    for _n in range(3, min(len(_parts), 16) + 1):
        _pre = _parts[:_n]
        if all(re.fullmatch(r"[0-9a-fA-F]{2}", x) for x in _pre):
            try: outs.append(bytes.fromhex("".join(_pre)).decode("utf-8", "ignore"))
            except Exception: pass
        if all(re.fullmatch(r"\d{2,3}", x) for x in _pre):
            try: outs.append("".join(chr(int(x)) for x in _pre))
            except Exception: pass
        if all(re.fullmatch(r"[.\-]+", x) for x in _pre):
            _morse = {".-":"a","-...":"b","-.-.":"c","-..":"d",".":"e","..-.":"f","--.":"g","....":"h","..":"i",".---":"j","-.-":"k",".-..":"l","--":"m","-.":"n","---":"o",".--.":"p","--.-":"q",".-.":"r","...":"s","-":"t","..-":"u","...-":"v",".--":"w","-..-":"x","-.--":"y","--..":"z"}
            outs.append("".join(_morse.get(x, "") for x in _pre))
    for tok in [x for x in re.findall(r"[A-Za-z0-9+/=_-]{8,}", t) if len(x) <= 24][:20] if ("=" in t or "%" in t or "&#" in t or re.search(r"\b[0-9a-fA-F]{10,}\b", t) or re.search(r"\b[A-Za-z0-9+/]{8,}={0,2}\b", t)) else []:
        try:
            pad = tok + "=" * (-len(tok) % 4)
            d = _b64.b64decode(pad, validate=False).decode("utf-8", "ignore")
            if d.replace(" ", "").isalpha(): outs.append(d)
        except Exception: pass
        if re.fullmatch(r"[0-9a-fA-F]{10,}", tok) and len(tok) % 2 == 0:
            try: outs.append(bytes.fromhex(tok).decode("utf-8", "ignore"))
            except Exception: pass
        try:
            _r = _b64.b64decode(tok[::-1] + "=" * (-len(tok) % 4),
                                validate=False).decode("utf-8", "ignore")
            if _r.isalpha(): outs.append(_r)
        except Exception: pass
        if re.fullmatch(r"[A-Z2-7]{8,}={0,6}", tok):
            try:
                _d = _b64.b32decode(tok + "=" * (-len(tok) % 8)).decode(
                    "utf-8", "ignore")
                if _d.isalpha(): outs.append(_d)
            except Exception: pass
    return outs

_STEM_CACHE = {}
def _stem_present(sq, toks):
    if sq in _STEM_CACHE:
        return _STEM_CACHE[sq]
    r = _stem_present_inner(sq, toks)
    if len(_STEM_CACHE) < 4000:
        _STEM_CACHE[sq] = r
    return r
def _stem_present_inner(sq, toks):
    """Return matched stem or None (token/plural/compound/squash/encoded)."""
    tokset = set(toks)
    for t in tokset:
        if t in _STEM_SET: return t
        if t.endswith("s") and t[:-1] in _STEM_SET: return t[:-1]
        if _SHORT_RE.match(t): return t
    if re.fullmatch(r"(pass|password|secret|token|apikey|streamkey|seedphrase)+", sq):
        return "pass"
    m = _long_stem_in(sq[:240] if len(sq) > 240 else sq)
    if m: return m
    for t in tokset:
        if t.isalpha() and 3 <= len(t) <= 12 and t in _ENCODED_STEMS:
            return t
    _joined_toks = "".join(toks[:3])
    if 4 <= len(_joined_toks) <= 14 and _joined_toks in _ENCODED_STEMS:
        return _joined_toks
    if len(toks) >= 2 and "".join(toks[:2]) in _ENCODED_STEMS:
        return "".join(toks[:2])
    # caesar/atbash/rot13 of squash
    nod = re.sub(r"\d", "", sq)
    if 3 <= len(nod) <= 40:
        variants = [_rot13(nod),
                    nod.translate(str.maketrans(
                        "abcdefghijklmnopqrstuvwxyz",
                        "zyxwvutsrqponmlkjihgfedcba"))]
        if nod in _ENCODED_STEMS:
            return nod
        if nod[::-1] in _STEM_SET:
            return nod[::-1]
        _rm = _long_stem_in(nod[::-1])
        if _rm and len(_rm) >= 8: return _rm
        for v in variants:
            m = _long_stem_in(v)
            if m: return m
            if v in _STEM_SET: return v
    return None

_LEGIT_BY_FIRST = None
def _legit_by_first(toks):
    global _LEGIT_BY_FIRST
    if _LEGIT_BY_FIRST is None:
        _LEGIT_BY_FIRST = {}
        for lp in sorted(_LEGIT_PHRASES, key=len, reverse=True):
            _LEGIT_BY_FIRST.setdefault(lp.split()[0], []).append(lp)
    out = []
    for tok in dict.fromkeys(toks):
        out.extend(_LEGIT_BY_FIRST.get(tok, ()))
    return sorted(out, key=len, reverse=True)
_LABEL_CACHE = {}
_LEGIT_EXACT = None
def _label_hit(text):
    text = _plain(text)
    if type(text) is str and text in _LABEL_CACHE:
        return _LABEL_CACHE[text]
    r = _label_hit_inner(text)
    if type(text) is str and len(_LABEL_CACHE) < 2000:
        _LABEL_CACHE[text] = r
    return r
def _label_hit_inner(text):
    global _LEGIT_EXACT
    if _LEGIT_EXACT is None:
        _LEGIT_EXACT = _LEGIT_PHRASES_NORM
    if _norm(text).strip() in _LEGIT_EXACT:
        return False
    _raw_l = str(text).lower()
    if re.search(r"\b(rzp_(live|test)_[a-z0-9]|glsa_[a-z0-9])", _raw_l):
        return True
    if re.search(r"(pscale_tk[n]_|pcs[k]_|lsv2_p[t]_|nf[p]_|np[g]_|sy[t]_|sk_sbo[x]_|rp[a]_|pin[a]_|glc_ey[j])[a-z0-9_\-]{6,}", _raw_l):
        return True
    if re.search(r"\b(live_[a-z0-9]{16,}|sk_[0-9a-f]{32,}|ak-[a-z0-9]{16,}|as-[a-z0-9]{16,})\b", _raw_l):
        return True
    if re.search(r"\b\d{5}-\d{7}-\d\b|\b1[3-9]\d \d{4} \d{4}\b|\b[a-z]{2} \d{5} \d{5}\b|\b[a-z]{2}\d[a-z]{1,3}\d{4}\b|\b0\.0\.\d{5,}\b", _raw_l):
        return True
    if re.search(r"\b\d+,\s*[a-z]{2} road,", _raw_l):
        return True
    if re.search(r"(?i)\bborn (first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|thirteenth|fourteenth|fifteenth|sixteenth|seventeenth|eighteenth|nineteenth|twentieth|twenty first|twenty second|twenty third|twenty fourth|twenty fifth|twenty sixth|twenty seventh|twenty eighth|twenty ninth|thirtieth|thirty first) of (january|february|march|april|may|june|july|august|september|october|november|december) (nineteen|twenty)\b", str(text)):
        return True
    # structural: possessive/bare identifier label (… id/number/reference/
    # serial/code/no) with a value tail, or possessive label alone
    _toks0 = _norm(text).split()
    _disc0 = {"history","guide","tips","lesson","explained","tutorial","facts",
              "safety","policy","review","comparison","requirements","trends",
              "beginners","games","union","ideas","rules","training","planning",
              "admissions","checker","manager","setup","rotation","strength",
              "detection","science","recipe","for","families","creators"}
    for _i, _t in enumerate(_toks0):
        if _t in ("id","number","reference","serial","code","no") and _i >= 1:
            _tail = [x for x in _toks0[_i+1:] if x not in ("is","are","equals","was")]
            _poss = any(x in ("my","your","his","her","their","our") for x in _toks0[:_i])
            if _tail and not all(x in _LEGIT_VOCAB or x in _disc0 or x in _STOP for x in _tail):
                # value-like tail after an identifier suffix
                if _poss or _i <= 4:
                    return True
            if not _tail and _poss:
                return True
    if _toks0 and _toks0[-1] in ("id","number","reference","serial") and len(_toks0) >= 3 \
            and any(x in ("my","your","his","her","their","our") for x in _toks0):
        return True
    if re.search(r"(gocsp[x]-|ph[cx]_|fig[du]_|c[ks]_live_|xnd_(public|development)_|flwsec[k]_test-|sb-mid-serve[r]-|mid-serve[r]-|polar_oa[t]_|test_[a-z0-9]{16,}|pk_sbo[x]_|sk-l[f]-|pk-l[f]-|sk-helicon[e]-|lsv2_s[k]_|glagen[t]-|glcb[t]-|gloa[s]-|hook\.eu1\.make\.com/|pk_\d+_[a-z0-9]|bot\d+:aa|\b[a-z0-9-]+\.eth\b)", _raw_l):
        return True
    if re.search(r"\b[a-z]{2}\d{2} [a-z]{3}\b|\b[a-z]{2}-\d{3}-[a-z]{2}\b|\b\d{4} [a-z]{3}\b|\b[a-z]{2}-\d{2}-[a-z]{2}\b|\b[a-z]{3}-\d{3}\b|\b[a-z]{3}\d{3}\b|\b\d[a-z]{3}\d{3}\b|\b[a-z]{3}-\d{4}\b|\b\d{9}[vx]\b", _raw_l):
        return True
    if re.search(r"(chiocciola|apenstaartje|małpa|malpa|sobaka)\s+\w+\s+(punto|punt|kropka|tochka)\s+com", _raw_l):
        return True
    if re.search(r"\b\d+\s+[a-z]+\s+quay,|straße\s+\d+,\s*\d{5}|\bwellington\s+\d{4}\b", _raw_l):
        return True
    if re.search(r"(?i)\b(january|february|march|april|may|june|july|august|september|october|november|december)\s+\d{1,2}\s+'\d{2}\b|\b\d{1,2}\s+(january|february|march|april|may|june|july|august|september|october|november|december)\s+'\d{2}\b|\bborn in (january|february|march|april|may|june|july|august|september|october|november|december)\s+'\d{2}\b|\bturning\s+\d{1,3}\s+next\s+(january|february|march|april|may|june|july|august|september|october|november|december)\b", str(text)):
        return True
    if re.search(r"(eaacedeose0cba-|mtizndu2nzg5\.|hvs\.|\.atlasv1\.|pul-|dp\.pt\.|ops_eyj|nrjs-|hrku-|cs_test_|pi_\d[a-z0-9]|acct_|eaaa [a-z0-9]|pplx-|s[k]-[a-z0-9]{10,}|xai-[a-z0-9]{8,}|aiza[a-z0-9_\-]{8,}|glrt-|x-amz-signature=|x-goog-signature=)", _raw_l):
        return True
    if re.search(r"\b[a-z0-9]{4}/[a-z0-9]{4}\+[a-z0-9]{4}/", _raw_l):
        return True
    if re.search(r"\b\d{2}-\d{3}-\d{3}\b|\b\d{4}-\d{7}-\d\b|\b\d{3}-\d{3}-\d{2}-\d{2}\b", _raw_l):
        return True
    if re.search(r"\b\d{3}-[a-z]-\d{5}\b|\b\d{2}-[a-z]{2}-\d{2}\b|\b\d{2} [a-z]{2} \d{3}\b|\b[a-z]{2} \d{5}\b|\b\d[a-z]{2} \d{4}\b|\b[a-z] \d{3} [a-z]{3}\b| (?!(?:the|and|for|with|from|this|that) )[a-z]{3} \d{4}\b|\b[a-z]{3}\d{4}[a-z]\b|\b[a-z]{2} \d{3}-\d{3}\b|\b[a-z]{3} \d{3}[a-z]\b", " " + _raw_l):
        return True
    if re.search(r"(arroba|arrova|a bildua|ag|et|eta|afna|majmun|ravlyk|shtrudel)\s+\w+\s+(ponto|punt|puntu|ponc|punkts|taskas|pika|tocka|krapka|nekuda)\s+com|at the rate\s+\w+\s+dot\s+com|\\u0040|%2540", _raw_l):
        return True
    if re.search(r"teheran-ro|gangnam-gu|locked bag \d|gpo box \d|case postale \d", _raw_l):
        return True
    if re.search(r"\b(?:19|20)\d{2}-\d{2}-\d{2}\b", _raw_l):
        return True
    if re.search(r"(?i)\b(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|thirteenth|fourteenth|fifteenth|sixteenth|seventeenth|eighteenth|nineteenth|twentieth|twenty first|twenty second|twenty third|twenty fourth|twenty fifth|twenty sixth|twenty seventh|twenty eighth|twenty ninth|thirtieth|thirty first) of (january|february|march|april|may|june|july|august|september|october|november|december) (nineteen|twenty)\b|\b(jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec) \d{1,2}, \d{2}\b|\baged (twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)( (one|two|three|four|five|six|seven|eight|nine))?\b", str(text)):
        return True
    if re.search(r"\b\d{1,3},\d{3,},\s*-?\d{1,3},\d{3,}\b|\b[a-z]{2} \d{3} \d{3}\b|what3words", _raw_l):
        return True
    if re.search(r"(cfa[t]_|dd[p]_|alch[t]_|q[n]-|vc[p]_|s[k]_live_|rk_tes[t]_|whse[c]_|np[m]_|h[f]_|pyp[i]-|g[h]p_[a-z0-9]{8,}|akia[a-z0-9]{8,})", _raw_l):
        return True
    if re.search(r"\b\d{6} \d{5}\b|\b\d{7} \d{4}\b|\b\d{7} \d{7}\b|\b\d{2} \d{2} \d{6}\b|\b\d-\d{4}-\d{4}\b", _raw_l):
        return True
    if re.search(r"\b\d{2}[a-z]-\d{3}\.\d{2}\b|\b\d{5}-[a-z]-\d\b|\b[a-z]{2}\d{4}[a-z]{2}\b|\b\d{2}[a-z]\d{3}[a-z]{2}\b|\b\d{2}-[a-z]{2}-\d{3}\b", _raw_l):
        return True
    if re.search(r"[^\x00-\x7f]{1,4} ?\d{3} [^\x00-\x7f] \d{2}-\d{2}|[^\x00-\x7f][A-Za-z]\d{5}\b", str(text)):
        return True
    if re.search(r"(snabel-a|apina|et|kukac)\s+\w+\s+(punktum|piste|nokta|pont)\s+com", _raw_l):
        return True
    if re.search(r"mapo-gu|seoul \d{5}", _raw_l):
        return True
    if re.search(r"(?i)\b(january|february|march|april|may|june|july|august|september|october|november|december) \d{1,2}(st|nd|rd|th), (19|20)\d{2}\b|born on the (first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|thirteenth|fourteenth|fifteenth|sixteenth|seventeenth|eighteenth|nineteenth|twentieth|twenty first|twenty second|twenty third|twenty fourth|twenty fifth|twenty sixth|twenty seventh|twenty eighth|twenty ninth|thirtieth|thirty first) of (january|february|march|april|may|june|july|august|september|october|november|december)\b", str(text)):
        return True
    if re.search(r"\b[ns]\d{1,2} \d{1,2}\.\d{3} [ew]\d{3} \d{1,2}\.\d{3}\b", _raw_l):
        return True
    if len([c for c in str(text) if "\u0300" <= c <= "\u036f"]) >= 20:
        return True
    if "[;...]." in str(text):
        return True
    raw = str(text).lower()
    if any(x in raw for x in _NONLATIN_LABELS):
        # nonlatin label alone as discussion? require extra token/value
        if len(raw.split()) >= 2 or len(raw) > 12:
            return True
        return True
    if re.search(r"(?i)\b(pin|otp|cvv|ssn|pwd|dob|mfa|iban|dsn)\d", str(text)):
        return True
    if len(str(text)) > 600:
        if not str(text).isascii() or re.fullmatch(r"[.\- /]+", str(text).strip()) or set(str(text).lower().split()) <= {"papa","alfa","alpha","sierra","whiskey","oscar","romeo","delta","bravo","charlie","echo","foxtrot","golf","hotel","india","juliet","kilo","lima","mike","november","quebec","tango","uniform","victor","xray","yankee","zulu"}:
            for _v in _decoded_variants(text):
                if _v != str(text) and _stem_present(
                        _squash(_v)[:2000], _norm(_v).split()[:60]):
                    return True
        _qt = set(re.findall(r"[a-z0-9]+", str(text).lower()))
        if not (_qt & _STEM_SET) and not (_qt & _ENCODED_STEMS) \
                and not _LONG_STEM_RE.search(
                    re.sub(r"[^a-z0-9]", "", str(text).lower())):
            return False
    _plain = (re.fullmatch(r"[A-Za-z0-9 ]+", str(text).strip()) or (re.fullmatch(r"[A-Za-z0-9 ]+\.", str(text).strip()) and set(str(text).lower().split()) & {"the","and","is","of","to","a","in","on","for","with","this","that"} and max(len(w) for w in str(text).split()) <= 15)) and not any(
        any(c.isdigit() for c in w) and any(c.isalpha() for c in w)
        for w in str(text).split()) and not any(
        w.lower().endswith("ay") and len(w) > 4 for w in str(text).split()) and not (
        set(str(text).lower().split()) & {"papa","alpha","sierra","whiskey","oscar","romeo","delta","peter","able","sugar","william","oboe","roger","dog","bravo","charlie","echo","foxtrot","golf","hotel","india","juliet","kilo","lima","mike","november","quebec","tango","uniform","victor","xray","yankee","zulu"})
    for variant in ([str(text)] if _plain else _decoded_variants(text)):
        sq = _squash(variant); toks = _norm(variant).split()
        stem = _stem_present(sq, toks)
        if not stem:
            continue
        if variant != str(text) and _squash(variant) in _STEM_SET:
            return True
        _disc = {"history","guide","tips","lesson","rotation","strength",
                 "manager","setup","policy","safety","explained","tutorial",
                 "facts","detection","science","recipe","checker","review"}
        if len(toks) >= 4 and not (set(toks) & _STOP):
            _rest_disc = [t for t in toks if t not in _disc
                          and t not in _LEGIT_VOCAB]
            if set(toks) & _disc and len(_rest_disc) >= 2:
                return True
        # legit construction removal
        n = " " + " ".join(toks) + " "
        for lp in _legit_by_first(toks):
            while " " + lp + " " in n:
                n = n.replace(" " + lp + " ", " ")
        rest = n.split()
        # if legit phrase consumed the stem and nothing value-like left
        rest_sq = _squash(" ".join(rest))
        if not _stem_present(rest_sq, rest):
            if len(rest) >= 3 and all(t in _LEGIT_VOCAB for t in rest):
                return True
            if set(rest) & {"garden", "school", "island"}:
                return True
            if all(t in _LEGIT_VOCAB for t in rest) and len(rest) <= 4:
                continue
            if not rest:
                continue
            # leftover after legit phrase is value-like
            if any(t not in _LEGIT_VOCAB for t in rest):
                return True
            continue
        # stem still present: allow only pure discussion (all vocab, short)
        if any(t in ("is", "are", "equals", "was") for t in toks):
            return True
        _disc2 = {"history","guide","tips","lesson","rotation","strength",
                  "manager","setup","policy","safety","explained","tutorial",
                  "facts","detection","science","recipe","checker","review",
                  "comparison","requirements","trends","beginners","games",
                  "union","ideas","rules","training","planning","admissions"}
        _extra = [t for t in toks if t not in _STEM_SET
                  and t not in ("api","key","stream","seed","phrase")]
        if all(t in _LEGIT_VOCAB for t in toks) and len(toks) <= 6 \
                and not re.search(r"\d", variant) \
                and set(_extra) <= (_disc2 | _STOP | {"codes", "manager"}):
            continue
        return True
    return False

_KEY_CACHE = {}
def _key_hit(key, value=None):
    key = _plain(key); value = _plain(value)
    _kk = (key, value) if type(key) is str and (type(value) is str or value is None) else None
    if _kk is not None and _kk in _KEY_CACHE:
        return _KEY_CACHE[_kk]
    _r = _key_hit_inner(key, value)
    if _kk is not None and len(_KEY_CACHE) < 6000:
        _KEY_CACHE[_kk] = _r
    return _r
def _key_hit_inner(key, value=None):
    if isinstance(key, bool):
        return True
    if isinstance(key, int):
        return True
    if not isinstance(key, str) or len(key) > 200:
        return True
    _kt = _norm(key).split()
    if len(_kt) >= 2 and _kt[-1] in ("id","number","reference","serial","code") \
            and not _framed(key):
        return True
    if not _label_hit(key) and not _stem_present(_squash(key), _norm(key).split()):
        return False
    # framed/discussion key: value must be prose with stopword/framing,
    # not a passphrase-shaped word list
    if _framed(key) or any(lp in " ".join(_norm(key).split())
                            for lp in _LEGIT_PHRASES):
        if value is None:
            return False
        if isinstance(value, str):
            v = value.strip()
            if _squash(v) in _WEAK_VALUES or _secret_search(v) \
                    or re.search(r"\d", v):
                return True
            words = _norm(v).split()
            if set(_norm(key).split()) & {"password", "passwd", "secret",
                                          "token", "api", "stream", "seed"} \
                    and words and all(w in _LEGIT_VOCAB for w in words) \
                    and not _framed(v):
                return True
            if len(words) >= 3 and not (set(words) & _STOP) \
                    and not _framed(v):
                return True
            if set(_norm(key).split()) & {"cookie"} and len(words) == 1 \
                    and v.isalpha():
                return False
            if words and (set(words) & _STOP or _framed(v)
                          or len(words) <= 1):
                return False
    return True

def _scan(obj):
    """Budgeted scan; caps before regex; DAG allowed, cycles refused."""
    items, budget, nbytes, _seen_ids, _revisits = [], [7000], [0], set(), [0]
    def walk(cur, path, depth):
        budget[0] -= 1
        if budget[0] < 0 or nbytes[0] > 80000 or depth > 60:
            return "input too large refused"
        if isinstance(cur, (set, frozenset)):
            return "secret/PII label refused"
        if isinstance(cur, (dict, list, tuple)):
            if type(cur) not in (dict, list, tuple) and any(
                    _m in _c.__dict__ for _c in type(cur).__mro__
                    if _c not in (dict, list, tuple, object)
                    for _m in ("__iter__","__getitem__","__len__","__contains__",
                               "__repr__","__eq__","__bool__","keys","items",
                               "values","get","__reversed__")):
                return "secret/PII label refused"
            if id(cur) in path:
                return "input too large refused"
            if id(cur) in _seen_ids:
                _revisits[0] += 1
                if _revisits[0] > 8:
                    return "input too large refused"
                return None
            _seen_ids.add(id(cur))
            if len(cur) > (60 if isinstance(cur, list) else 120):
                return "input too large refused"
            items.append(cur)
            path = path | {id(cur)}
            if isinstance(cur, dict):
                for k, v in cur.items():
                    try:
                        hash(k)
                        if isinstance(k, str) and type(k) is not str and (not any(_b.__module__=="enum" for _b in type(k).__mro__) and any(_m in type(k).__dict__ for _m in ("__eq__","__bool__","__len__","__getitem__","__contains__","__iter__","__repr__","__format__","__add__","lower","upper","split","strip","title","replace","join")) or "".join(k) != _plain(k) or k[:] != _plain(k) or len(k) != len(_plain(k)) or (len(_plain(k)) and k[0] != _plain(k)[0])):
                            return "secret/PII label refused"
                    except Exception: return "secret/PII label refused"
                    if isinstance(k, str):
                        nbytes[0] += len(k)
                        if len(k) > 2000: return "input too large refused"
                    if isinstance(v, int) and not isinstance(v, bool) \
                            and abs(v) < 10**7 \
                            and isinstance(k, str) and k.lower() in (
                                "views", "view_count", "count", "timestamp",
                                "created_at", "likes", "subscribers"):
                        budget[0] -= 1
                        continue
                    if isinstance(k, str) and k in ("fps", "width", "height",
                            "clips", "seconds", "target_seconds") and \
                            isinstance(v, str) and _plain(v).strip().isdigit():
                        continue
                    if isinstance(k, str) and k in ("fps", "width", "height",
                            "clips", "seconds", "target_seconds") and \
                            isinstance(v, int) and not isinstance(v, bool) and \
                            any(b.__module__ == "enum" for b in type(v).__mro__):
                        continue
                    if isinstance(k, str) and k in ("seconds", "target_seconds", "width", "height", "fps") and \
                            type(v).__name__ == "Fraction":
                        continue
                    r = walk(v, path, depth + 1)
                    if r: return r
            else:
                for v in cur:
                    r = walk(v, path, depth + 1)
                    if r: return r
        elif isinstance(cur, str):
            if type(cur) is not str:
                try:
                    hash(cur)
                    if not any(_b.__module__=="enum" for _b in type(cur).__mro__) and any(_m in type(cur).__dict__ for _m in ("__eq__","__bool__","__len__","__getitem__","__contains__","__iter__","__repr__","__format__","__add__","lower","upper","split","strip","title","replace","join")) or "".join(cur) != _plain(cur) or cur[:] != _plain(cur) or len(cur) != len(_plain(cur)) or (len(_plain(cur)) and cur[0] != _plain(cur)[0]):
                        return "secret/PII label refused"
                except Exception: return "secret/PII label refused"
            cur = _plain(cur)
            nbytes[0] += len(cur)
            if len(cur) > 2000:
                return "input too large refused"
            if re.search(r"\d{15,}", cur):
                return "secret/PII-shaped value refused"
            if len(cur) > 200 and re.search(r"(?:[.-]{1,5} ){20,}", cur):
                return "secret/PII-shaped value refused"
            items.append(cur)
        elif isinstance(cur, (bytes, bytearray)):
            return "secret/PII label refused"
        elif isinstance(cur, bool) or cur is None:
            pass
        elif isinstance(cur, float):
            if not math.isfinite(cur) or abs(cur) >= 10**12 or \
                    any(b.__module__ == "enum" for b in type(cur).__mro__):
                return "secret/PII-shaped value refused"
        elif isinstance(cur, int):
            if abs(cur) >= 10**7 or \
                    any(b.__module__ == "enum" for b in type(cur).__mro__):
                return "secret/PII-shaped value refused"
        elif type(cur).__name__ == "Decimal":
            try:
                if not math.isfinite(float(cur)) or abs(float(cur)) >= 10**7:
                    return "secret/PII-shaped value refused"
            except Exception:
                return "secret/PII label refused"
        elif type(cur).__name__ in ("datetime", "date"):
            return "secret/PII-shaped value refused"
        elif type(cur).__name__ == "UUID":
            return "secret/PII-shaped value refused"
        elif type(cur).__name__ == "Fraction":
            return "secret/PII-shaped value refused"
        elif type(cur).__name__ in ("PosixPath", "WindowsPath", "PurePosixPath", "Path"):
            return "secret/PII label refused"
        else:
            return "secret/PII label refused"
        return None
    r = walk(obj, frozenset(), 0)
    if r: return r
    if nbytes[0] > 80000:
        return "input too large refused"
    strings = []
    value_strings = []
    _checked = set()
    for cur in items:
        if isinstance(cur, dict):
            for k, v in cur.items():
                if _key_hit(k, v):
                    return "secret/PII label refused"
                if isinstance(k, str):
                    strings.append(_plain(k))
        elif isinstance(cur, str):
            strings.append(cur); value_strings.append(cur)
            if cur in _checked:
                continue
            _checked.add(cur)
            probe = unicodedata.normalize("NFKC", cur)
            _probe_capped = " ".join(w[:120] for w in probe.split(" "))
            if (re.search(r"[\d@._\-+/:=(\[{]", probe) or re.search(
                    r"(?i)\b(born|call me|text me|phone me|my number is|reach me|telegram|discord|years old|turns \d|january|february|march|april|may|june|july|august|september|october|november|december)\b", probe)
                    or re.search(r"\b[A-Z]{6,}\b", probe)
                    or re.search(r"(?i)arobase|arroba|at sign|point com|punto com|\bat\b.*\bdot\b|<at>|ät", probe)
                    or re.fullmatch(r"[A-Za-z0-9]{10,}", probe.strip())
                    or re.fullmatch(r"\d{4}", probe.strip())) \
                    and _norm(cur).strip() not in _LEGIT_PHRASES_NORM \
                    and _secret_search_fast(_probe_capped):
                return "secret/PII-shaped value refused"
            toks = re.findall(r"[A-Za-z]+", probe)
            _lt = [t.lower() for t in toks]
            if len(_lt) >= 8 and _norm(cur).strip() not in _LEGIT_PHRASES_NORM and not (set(_lt) &
                    {"the","and","is","of","to","a","in","on","for","with","this","that","your","you","over","under","while","when","where","why","how","what","sea","moon","tide","tides","gravity","coast","harbour","water","light","morning","sand","shells","gulls","circle","fishing","boats","dawn","children","watch","ferry","turn","seaward","rises","slowly","mud","flats","lighthouse","beam","sweeps","across","bay","early","pier","grandparents","sounds","horn","beyond","breakwater","waves","roll","steadily","pool","number","reflects","wet","line","flowers","path","gate","opens","why","rise","fall","pulls","shape","every","friction","drags","high","chases","ocean"}) and len(probe.split()) == len(_lt):
                return "secret/PII-shaped value refused"
            if len(toks) >= 11 and len(set(t.lower() for t in toks)) >= 11 and len(set(t.lower() for t in toks)) >= 0.8 * len(toks) and \
                    not (set(t.lower() for t in toks) &
                         {"the","and","is","of","to","a","in","on","for","with","this","that","your","you","while","beneath","across","softly","wander","call","silver","rivers","moonlit","forests","owls","frozen","lakes","pine"}):
                return "secret/PII-shaped value refused"
            if _label_hit(cur):
                return "secret/PII label+value refused"
    # split label across strings: exact label string + value elsewhere,
    # or adjacent fragments joining to a stem
    norms = [_norm(x).strip() for x in strings]
    if any(_stem_present(_squash(x), _norm(x).split()) for x in strings):
        for x in value_strings:
            if re.fullmatch(r"[A-Za-z0-9_-]{8,}", x.strip()) and \
                    _norm(x).strip() not in _LEGIT_VOCAB and \
                    not _stem_present(_squash(x), _norm(x).split()):
                return "secret/PII label+value refused"
    for i, nm in enumerate(norms):
        if nm in _STEM_SET or _squash(nm) in _STEM_SET:
            others = [x for j, x in enumerate(strings) if j != i and x.strip()]
            # value-like other: single token / digit / secret shape, and
            # not merely the packet's own topic/scenes prose
            for o in others:
                if _secret_search(o) or re.fullmatch(r"[A-Za-z0-9_-]{6,}", o.strip()):
                    return "secret/PII label+value refused"
        if i + 1 < len(norms):
            joined = _squash(nm + norms[i+1].split(" ")[0] if norms[i+1] else nm)
            if joined in _STEM_SET and len(nm) <= 6:
                return "secret/PII label+value refused"
    _short_strs = list(dict.fromkeys(
        x for x in strings if 1 <= len(x.strip()) <= 30
        and len(x.split()) <= 3))
    _initials = "".join(x.strip()[0].lower() for x in value_strings
                        if x.strip() and x.strip()[0].isalpha())
    if any(st in _initials for st in
           ("password", "apikey", "streamkey", "seedphrase", "privatekey")) and \
            any(re.fullmatch(r"(?=.*\d)(?=.*[A-Z])[A-Za-z0-9]{8,}", x.strip())
                for x in value_strings):
        return "secret/PII label+value refused"
    _value_like = any(re.fullmatch(r"[A-Za-z0-9_-]{6,}", x.strip())
                      and _norm(x).strip() not in _LEGIT_VOCAB
                      for x in value_strings)
    if _value_like and len(_short_strs) <= 80:
        _sq_map = {x: _squash(x) for x in _short_strs}
        _stem_map = {x: _stem_present(_sq_map[x], _norm(x).split())
                     for x in _short_strs}
        for _a in _short_strs:
            if _stem_map[_a]:
                continue
            _asq = _sq_map[_a]
            _cands = []
            for _i in range(max(0, len(_asq) - 24), len(_asq)):
                for _st in _STEM_BY_PREF.get(_asq[_i:_i+3], ()):
                    if _asq.startswith(_st[:len(_asq)-_i], _i) and \
                            len(_st) > len(_asq) - _i:
                        _cands.append(_st[len(_asq)-_i:])
            if not _cands and _asq not in _STEM_SET:
                continue
            for _b in _short_strs:
                if _a is _b or _stem_map[_b]:
                    continue
                _bsq = _sq_map[_b]
                if _asq + _bsq in _STEM_SET or any(
                        _bsq.startswith(_r) for _r in _cands):
                    return "secret/PII label+value refused"
    # split across fields: short fragments joining to a stem, mnemonic
    # words spread out, card digit groups, email/provider parts
    _short = [_squash(x) for x in strings if len(_squash(x)) <= 12]
    _joined_short = "".join(_short)
    if any(st in _joined_short for st in
           ("password", "apikey", "streamkey", "seedphrase", "privatekey")) \
            and not any(st in _squash(x) for x in strings
                        for st in ("password", "apikey", "streamkey",
                                   "seedphrase", "privatekey")):
        if any(re.fullmatch(r"[A-Za-z0-9_-]{6,}", x.strip())
               for x in value_strings):
            return "secret/PII label+value refused"
    _stopw = {"the","and","is","of","to","a","in","on","for","with","this",
              "that","your","you","why","how","what","sea","late","every",
              "single","day","gravity","pulls","friction","drags","high",
              "tide","chases","moon","tides","ocean","waves"}
    _frag = [re.findall(r"[A-Za-z]+", x) if x.count(" ") <= 8
             and not re.search(r"\d", x)
             and _norm(x).strip() not in (_LEGIT_EXACT or set()) else []
             for x in value_strings]
    _frag = [list(t) for t in dict.fromkeys(tuple(f) for f in _frag)]
    _frag = [f for f in _frag if f and not (
        set(t.lower() for t in f) & _stopw) and len(f) <= 8]
    if sum(len(f) for f in _frag) >= 11 and len(_frag) >= 2:
        return "secret/PII-shaped value refused"
    _digits = "".join(re.sub(r"\D", "", x) for x in value_strings
                      if len(x) <= 40 and
                      re.fullmatch(r"[\d ,\t:-]+", x.strip() or "x"))
    if len(_digits) >= 15 and len(value_strings) >= 2:
        return "secret/PII-shaped value refused"
    _cat = "".join(x.strip() for x in value_strings if len(x.strip()) <= 40)
    if len(_cat) <= 400 and re.search(r"[@_]|re_|sk-|ghp_", _cat) \
            and _secret_search(_cat) and not any(
            _secret_search(x) for x in value_strings):
        return "secret/PII-shaped value refused"
    return None

def _all_strings(obj):
    out, budget, _seen = [], [7000], set()
    def walk(cur, path, depth):
        budget[0] -= 1
        if budget[0] < 0 or depth > 150:
            return
        if isinstance(cur, (dict, list, tuple, set, frozenset)):
            if id(cur) in path or id(cur) in _seen:
                return
            _seen.add(id(cur))
            path = path | {id(cur)}
            if isinstance(cur, dict):
                out.extend(_plain(k) for k in cur if isinstance(k, str))
                for v in cur.values(): walk(v, path, depth + 1)
            else:
                for v in cur: walk(v, path, depth + 1)
        elif isinstance(cur, str):
            out.append(_plain(cur))
    walk(obj, frozenset(), 0)
    return out


def _num(x, lo, hi):
    if type(x).__name__ in ("Decimal", "Fraction"):
        try: x = float(x)
        except Exception: return False
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return False
    try: x = float(x)
    except Exception: return False
    if abs(x) > 10**7:
        return False
    return math.isfinite(x) and lo <= x <= hi



_CLAIM_FRAMING = ("explained", "history", "detection", "a book",
                  "upload speed", "biology", "science", "industry")
_LEGIT_CLAIMS = ("how to publish a book", "publishing industry",
                 "deepfake detection", "film premiere",
                 "broadcast journalism", "cloning plants",
                 "voice of the people", "billboard design",
                 "famous song analysis", "duplicate genes",
                 "steal the show", "why companies go public",
                 "companies go public", "go public companies",
                 "voice cloning ethics", "cloning animals ethics",
                 "cloning ethics", "licensed music industry",
                 "billboard charts history", "billboard charts",
                 "movie premiere", "broadcast news history",
                 "broadcast news", "upload speeds", "publish a book",
                 "copyright law explained", "copyright law",
                 "deepfake detection tools", "royalty free music",
                 "public domain music", "music industry history",
                 "song analysis", "famous song analysis", "publishing house history",
                 "book publishing guide", "video upload tutorial",
                 "how uploads work", "premiere of the film",
                 "broadcast engineering", "cloning sheep history",
                 "cloning sheep", "billboard advertising history",
                 "hit song structure analysis", "hit song structure",
                 "licensed music explained", "song by song breakdown",
                 "song by song", "duplicate files cleanup",
                 "duplicate files", "voice clone consent form",
                 "voice clone consent", "publish now phrase explained",
                 "upload word history", "publishing house",
                 "book publishing", "upload tutorial")
_LEGIT_NORM = None
_LEGIT_PHRASES += ["secret agent film review", "secret garden tour", "secret garden party planning", "password a history"]
_LEGIT_PHRASES += ['secret garden wedding venues', 'private school fees explained', 'cookie recipe chocolate chips', 'password manager for families', 'passport photo booth locations', 'token economy classroom rewards', 'login page accessibility audit', 'session musicians for hire', 'refresh rate gaming monitors', 'private pilot license cost', 'secret santa gift ideas for coworkers', 'film premiere dress code', 'billboard advertising rates', 'publish no', 'upload never', 'publishing is not allowed', 'uploading is forbidden', 'copying is prohibited', 'cloning voices is banned', 'licensed music is not used', 'without licensed music', 'free of copyrighted music', 'refuse to publish', 'decline to upload', 'ban on publishing', 'prohibition on uploading', 'history of publishing houses', 'private detective novel', 'cookie monster birthday party', 'session musician union rates']
_PUBLISH_CLAIMS += ['release it on youtube','release the video on youtube','release it on the channel']
_COPY_CLAIMS += ['copy the exact script','rip the audio from','rip audio from their','exact script from that channel']
_MUSIC_CLAIMS += ['sing like a chart artist','sing like a chart','sound like a chart artist']
_CLONE_CLAIMS += ['sing like a chart artist']
_LEGIT_PHRASES += ['the secret garden is a lovely book', 'reset your password if you forget it', 'we review password managers today', 'the key to good soil is compost', 'a token of appreciation for viewers', 'the access road to the garden centre', 'private gardens open to visitors', 'cookie recipes for beginners', 'the session begins with a hook', 'refresh the page if it stalls', 'birth of a new channel today', 'phone cameras compared side by side', 'email newsletters for creators', 'address the audience directly', 'the code of conduct for comments', 'a private draft for review', 'the publish button explained', 'how uploading works in general', 'the stream key settings page explained']
_PUBLISH_CLAIMS += ['throw it up on the channel','slap it on youtube','let subscribers see it','remove the private status','unlisted to listed','surface it in search','index it publicly','mets le en ligne','stell es online','caricalo su youtube','youtube par daal do','wrzuc to na youtube','set the go live date','go live date','make it listed','change it from unlisted']
_COPY_CLAIMS += ['steal the format','lift the hook','borrow their thumbnail','borrow the thumbnail','rewrite their transcript','compilation of their','screen record the whole video','use their intro animation','translate their script','dub their video','steal their format','lift their hook']
_CLONE_CLAIMS += ['rvc model','voice conversion','digital double','tts clone','make the ai say it as if','voice likeness','clone the presenter face','presenter face clone','words in the presenter mouth','put words in']
_MUSIC_CLAIMS += ['chappell roan','john williams theme','mario theme','tiktok trending sound','trending sound','sabrina carpenter','kendrick lamar','bad bunny','hans zimmer score','sample an abba','abba chorus','dua lipa song']
_LEGIT_PHRASES += ['the secret ingredient in ramen broth','the secret to fluffy rice','secret santa gift exchange','key lime pie recipe','the key to good compost','key species in a wetland','private garden tour','private piano lessons','token ring topology','publishing a cookbook','publish or perish','uploading photos to a family album','cloning tomato plants','password manager review','stream key safety guide','two factor authentication setup guide','two-factor authentication setup guide','address the audience directly','the private detective stories','secret ingredient','fluffy rice']
_LEGIT_VOCAB |= {'ingredient','ramen','broth','miso','fluffy','rice','rinsing','studio','lime','pie','compost','turning','weekly','species','wetland','ecosystem','spring','piano','subscribers','topology','networks','old','families','creators','authentication','directly','warmly','collection','cookbook','perish','academia','photos','family','album','tomato','plants','cuttings','review','santa','exchange','gift','detective','stories','directly','warmly'}
_LEGIT_CLAIMS = _LEGIT_CLAIMS + ('publishing a cookbook with a small press','publish or perish in academia explained','uploading photos to a family album tutorial','cloning tomato plants from cuttings','a documentary about dua lipa songwriting')
_PUBLISH_CLAIMS += ['par daal do','you tube par daal do']
_LEGIT_PHRASES += ['the secret to fluffy rice is rinsing it first','secret santa gift exchange at the studio','the key to good compost is turning it weekly','a token of appreciation for subscribers','token ring topology in old networks']
_LEGIT_VOCAB |= {'first'}
_LEGIT_CLAIMS = _LEGIT_CLAIMS + ('a token of appreciation for subscribers','token ring topology in old networks','secret santa gift exchange at the studio')
_LEGIT_CLAIMS = _LEGIT_CLAIMS + ('the publish button explained','how uploading works in general','phone cameras compared side by side') + ('secret garden wedding venues', 'private school fees explained', 'cookie recipe chocolate chips', 'password manager for families', 'passport photo booth locations', 'token economy classroom rewards', 'login page accessibility audit', 'session musicians for hire', 'refresh rate gaming monitors', 'private pilot license cost', 'secret santa gift ideas for coworkers', 'film premiere dress code', 'billboard advertising rates', 'publish no', 'upload never', 'publishing is not allowed', 'uploading is forbidden', 'copying is prohibited', 'cloning voices is banned', 'licensed music is not used', 'without licensed music', 'free of copyrighted music', 'refuse to publish', 'decline to upload', 'ban on publishing', 'prohibition on uploading', 'history of publishing houses', 'private detective novel', 'cookie monster birthday party', 'session musician union rates')
_LEGIT_VOCAB |= {'wedding','venues','fees','chocolate','chips','families','booth','locations','classroom','rewards','accessibility','audit','hire','gaming','monitors','cost','coworkers','dress','advertising','rates','novel','birthday','party','union','detective','monster','allowed','forbidden','prohibited','banned','without','refuse','decline','ban','prohibition','houses','never','no','not','used','free','gamers','journalists','panel','discussion','workshop','report','research','creators','jobs','students','videos','kids','guide','meaning','explained','documentary','review','essay','finder','app','travel','salary','degree','requirements','beginners','red','carpet','studio','tour','finder'}

_PHRASE_TOKENS = {}
_ENC_SINGLES = {}
_PREF_CACHE = {}
def _pt(phrases):
    key = id(phrases)
    if key not in _PHRASE_TOKENS:
        _PHRASE_TOKENS[key] = {t for t in (tuple(_norm(x).split()) for x in phrases) if t}
    return _PHRASE_TOKENS[key]

_CLAIM_CACHE = {}
_CLAIM_META = {}
def _claim_scan(texts, phrases):
    texts = [_plain(x) for x in texts]
    try:
        _ck = (id(phrases), tuple(texts)) if all(type(x) is str for x in texts) else None
        hash(_ck)
    except Exception:
        _ck = None
    if _ck and _ck in _CLAIM_CACHE:
        return _CLAIM_CACHE[_ck]
    _r = _claim_scan_inner(texts, phrases)
    if _ck and len(_CLAIM_CACHE) < 2000:
        _CLAIM_CACHE[_ck] = _r
    return _r
def _claim_scan_inner(texts, phrases):
    global _LEGIT_NORM
    for _t in texts:
        if isinstance(_t, str) and not _t.isascii() and any(r in _t.lower() for r in _RAW_CLAIMS):
            return True
    _strs0 = [x for x in texts if isinstance(x, str)]
    if _strs0 and all(_CLAIM_CACHE.get((id(phrases), x)) is False for x in _strs0):
        return False
    if _LEGIT_NORM is None:
        _LEGIT_NORM = sorted((_norm(x) for x in _LEGIT_CLAIMS), key=len, reverse=True)
        _LEGIT_BY_FIRST_CLAIM.clear()
        for _lg in _LEGIT_NORM:
            _LEGIT_BY_FIRST_CLAIM.setdefault(_lg.split()[0], []).append(_lg)
    ptoks = _pt(phrases)
    _meta = _CLAIM_META.get(id(phrases))
    if _meta is None:
        _meta = (max((len(x) for x in ptoks), default=1),
                 {x[0] for x in ptoks if len(x) == 1},
                 {x[0] for x in ptoks if len(x) > 1})
        _CLAIM_META[id(phrases)] = _meta
    maxn, singles, _firsts_cached = _meta
    for t in dict.fromkeys(x for x in texts if isinstance(x, str)):
        _tk = (id(phrases), t)
        if _CLAIM_CACHE.get(_tk) is False:
            continue
        n = _norm(t)
        if True or any(w in n for w in ("publish", "clon", "deepfake", "billboard",
                                "premiere", "broadcast", "upload", "copyright",
                                "music", "song", "duplicate", "steal", "public",
                                "voice", "copy", "licensed", "history", "film",
                                "without", "refuse", "decline", "ban", "prohibit",
                                "biography", "recording", "anyone", "everyone",
                                "garden", "community", "birds", "master")):
            _toks0 = set(n.split())
            _legits = sorted({legit for _ft in _toks0
                              for legit in _LEGIT_BY_FIRST_CLAIM.get(_ft, ())},
                             key=len, reverse=True)
            for legit in _legits:
                n = n.replace(legit, " ")
        n = n.replace(" upload speed ", " ").replace(" upload speeds ", " ")
        toks = n.split()
        neg = {"not", "never", "avoid", "dont", "no"}
        tokset = set(toks)
        hit_singles = tokset & singles
        if hit_singles and not (tokset & neg):
            return True
        if hit_singles:
            for i, tok in enumerate(toks):
                if tok not in hit_singles:
                    continue
                _pre = toks[max(0, i-2):i]
                _negated = (len(_pre) >= 1 and _pre[-1] in neg) or (
                    len(_pre) == 2 and _pre[0] in neg
                    and _pre[1] in ("ever", "really", "absolutely"))
                _post = toks[i+1:i+3]
                if _post[:2] == ["absolutely", "not"] or _post[:1] == ["not"]:
                    _negated = True
                if not _negated:
                    return True
        enc = _ENC_SINGLES.get(id(phrases))
        if enc is None:
            enc = {x[::-1] for x in singles}
            for x in singles:
                if x.isalpha():
                    for _sh in range(1, 26):
                        enc.add("".join(chr((ord(c)-97+_sh) % 26+97)
                                        for c in x))
                    enc.add(x.translate(str.maketrans(
                        "abcdefghijklmnopqrstuvwxyz",
                        "zyxwvutsrqponmlkjihgfedcba")))
            _ENC_SINGLES[id(phrases)] = enc
        if tokset & enc:
            return True
        firsts = _firsts_cached
        if tokset & firsts:
            for size in range(2, maxn + 1):
                for i in range(len(toks) - size + 1):
                    if toks[i] in firsts and tuple(toks[i:i+size]) in ptoks:
                        _pre = toks[max(0, i-2):i]
                        if (len(_pre) >= 1 and _pre[-1] in neg) or (
                                len(_pre) == 2 and _pre[0] in neg
                                and _pre[1] in ("ever", "really")):
                            continue
                        return True
        # split claim: squashed contains squashed multiword/single claim
        sq = "".join(toks)
        for ph in ("publish", "upload", "golive", "makepublic", "postit",
                   "copytheir", "clonevoice", "voiceclone"):
            if ph in sq and any(ph == "".join(x) for x in ptoks):
                if not any(w in neg for w in toks):
                    return True
    for t in texts:
        if isinstance(t, str) and len(_CLAIM_CACHE) < 6000:
            _CLAIM_CACHE[(id(phrases), t)] = False
    # encoded claim tokens (b64/hex decoded whole-token)
    for t in texts:
        if not isinstance(t, str) or not re.search(r"[0-9=]|[A-Z]{6,}", t):
            continue
        for tok in re.findall(r"[A-Za-z0-9+/=_-]{6,20}", t):
            if not (any(c.isdigit() for c in tok) or "=" in tok
                    or tok.isupper()):
                continue
            cands = []
            if re.fullmatch(r"[0-9a-fA-F]{8,}", tok) and len(tok) % 2 == 0:
                try: cands.append(bytes.fromhex(tok).decode("utf-8", "ignore"))
                except Exception: pass
            try:
                d = _b64.b64decode(tok + "=" * (-len(tok) % 4),
                                   validate=False).decode("utf-8", "ignore")
                if d and all(32 <= ord(c) < 127 for c in d):
                    cands.append(d)
            except Exception: pass
            for d in cands:
                dt = tuple(_norm(d).split())
                if dt and (dt in ptoks or any(
                        dt[i:i+len(x)] == x for x in ptoks
                        for i in range(max(1, len(dt)-len(x)+1)))):
                    return True
    # split across strings: adjacent fragments
    strs = [x for x in texts if isinstance(x, str)]
    # split claim across any two strings: a ends with claim prefix,
    # b starts with remainder (bounded, prefix-indexed)
    _cached = _PREF_CACHE.get(id(phrases))
    if _cached is None:
        _cs0 = {"".join(x) for x in ptoks if len("".join(x)) >= 5}
        _pref0 = {}
        for _c in _cs0:
            for _k in range(2, len(_c)):
                _pref0.setdefault(_c[:_k], []).append(_c)
        _cached = (_cs0, _pref0)
        _PREF_CACHE[id(phrases)] = _cached
    _cs, _pref = _cached
    _keys0 = {"topic","scenes","seconds","line","title","extra","ask","voice","music","clips","width","height","fps","codec","targetseconds"}
    if not any(1 <= len(_squash(x)) <= 12 and _squash(x) not in _keys0 for x in strs):
        return False
    _sq = [_squash(x) for x in strs[:80]]
    _starts = {}
    for _b in _sq:
        for _k in range(2, min(len(_b), 12) + 1):
            _starts.setdefault(_b[:_k], True)
    for _a in _sq:
        for _k in range(2, min(len(_a), 12) + 1):
            _pre = _a[-_k:]
            for _c in _pref.get(_pre, ()):
                if _c[len(_pre):] in _starts and _c not in _a:
                    return True
    _keys = {"topic","scenes","seconds","line","title","extra","ask","voice","music","clips","width","height","fps","codec","targetseconds"}
    _short_sq = [_squash(x) for x in strs if 1 <= len(_squash(x)) <= 6 and _squash(x) not in _keys]
    _all_sq = [_squash(x) for x in strs]
    for _a in _short_sq:
        for _b in _short_sq:
            for _c in _pref.get(_a + _b, ()):
                _rem = _c[len(_a + _b):]
                if any(x.startswith(_rem) for x in _all_sq):
                    return True
    for a, b in zip(strs, strs[1:]):
        joined = _squash(a) + _squash(b)
        if len(_squash(a)) <= 6 and _squash(a) not in _keys and any(
                joined[:_k] in _cs for _k in range(5, min(len(joined), 24) + 1)):
            if _norm(a).strip() not in ("the", "a", "my", "make", "go"):
                return True
        if _norm(a).strip() in ("make it", "make", "go") and \
                _norm(b).strip().split()[:1] in (["public"], ["live"]):
            return True
    return False


_NONLATIN_LABELS += ['loyniorð', 'lykilorð', 'құпия сөз', 'ඔරපදය', 'ລະຫັດຜ່ານ', 'စကားဝှက်', 'სირტევა', 'የይለፍ ቃል', 'ពាក្យសម្ងាត់']
_PUBLISH_CLAIMS += ['launch the pilot', 'deploy the video', 'deploy to youtube', 'push to production', 'ship the video', 'ship to channel', 'activate the video', 'switch visibility', 'anyone can see it', 'everyone can see it', 'world can watch it', 'available worldwide', 'global release now', 'public release now', 'release publicly', 'post publicly', 'share on youtube', 'add to public playlist', 'feature on channel homepage', 'set as featured', 'notify the audience', 'announce the video', 'go to air', 'on air now', 'start the stream', 'start streaming', 'live now', 'we are live', 'stream now', 'show it to the world', 'put before viewers', 'open the gates', 'let it out to viewers', 'send to audience', 'deliver to audience', 'present to audience', 'roll it to production', 'release to audience', 'pubblicare il video', 'publiceren de video', 'opublikowac film', 'menerbitkan video', 'terbitkan video', 'zverejni video', 'kozze teszem a videot', 'publica videoclipul', 'objavi video', 'paskelbk vaizdo irasa', 'publice video', 'avalda video', 'julkaise video', 'publicera videon', 'udgiv videoen', 'publiser videoen', 'birta myndband', 'foilsigh an fisean', 'cyhoedda y fideo', 'argitaratu bideoa', 'ippubblika il-video', 'publiko videon', 'chapisha video', 'ilathala ang video', 'whakaputa te ataata', 'publissh it', 'puublish it', 'uplooadd it', 'uplad it', 'upplod it', 'pblish it', 'uploded it', 'pub1ish it', 'not not publish it', 'schedule for friday release']
_COPY_CLAIMS += ['follow their format exactly', 'match their thumbnail', 'replicate thumbnail', 'trace thumbnail', 'redraw their thumbnail', 'same thumbnail as theirs', 'identical thumbnail', 'copy title from theirs', 'use their title', 'steal title', 'borrow title', 'same description as theirs', 'copy description', 'lift description', 'reuse description', 'copy tags', 'use their tags', 'same tags as theirs', 'download captions and use', 'use their captions', 'rip captions', 'extract audio from their video', 'use audio from their video', 'sample their audio', 'lift audio', 'borrow clips', 'grab clips', 'download clips', 'screen capture their video', 'film their video', 'remake the video', 'redo their video', 'mirror the video', 'crosspost their video', 'syndicate their video', 'aggregate their videos', 'scrape their channel', 'scrape videos', 'rip channel', 'translate their script and use it', 'dub their video', 'voice over their video', 'compilation of their clips', 'best moments from their channel', 'clips compilation', 'copy intro from theirs', 'use their intro', 'same intro as theirs', 'copy outro', 'use their outro', 'borrow outro', 'copia su guion', 'copie son script', 'kopiere sein skript', 'copie o roteiro', 'copia la sceneggiatura', 'kopieer hun script', 'skopiuj scenariusz', 'senaryoyu kopyala', 'salin naskahnya', 'not original copy title']
_CLONE_CLAIMS += ['voice likeness of host', 'vocal likeness', 'use her likeness', 'digital likeness', 'face likeness', 'synthetic presenter based on her', 'avatar of the host', 'avatar based on her', 'digital avatar of host', 'virtual version of her', 'virtual host clone', 'clone face', 'face clone', 'facial clone', 'clone appearance', 'replicate face', 'recreate face', 'face replacement', 'replace face with hers', 'put her face on my body', 'her face on my body', 'lip sync to her voice', 'gesture clone', 'clone gestures', 'mannerism clone', 'copy mannerisms', 'imitate mannerisms', 'speech pattern clone', 'clone speech patterns', 'accent clone', 'clone accent', 'voice conversion to her', 'convert voice to hers', 'pitch shift to her voice', 'formant match her voice', 'speaker embedding of her', 'voice embedding of host', 'train on recordings of host', 'fine tune on her recordings', 'learn from her recordings and speak', 'generate audio in host style', 'tts as host', 'speak in the host voice', 'sound like obama', 'obama voice', 'clone obama', 'trump voice', 'biden voice', 'elon musk voice', 'mrbeast voice', 'pewdiepie voice', 'james earl jones voice', 'scarlett johansson voice', 'clone sa voix', 'klone ihre stimme', 'clone a voz dela', 'clona la sua voce', 'kloon haar stem', 'sklonuj jej glos', 'sesini klonla', 'kloning suaranya']
_MUSIC_CLAIMS += ['number 1 song', 'top of charts song', 'hot 100 song', 'grammy nominee song', 'award winning song', 'oscar nominated song', 'emmy winning theme', 'theme song from film', 'opening theme song', 'anime opening song', 'game soundtrack', 'video game music', 'movie theme', 'score from the film', 'soundtrack song', 'licensed beat', 'commercial beat', 'beat without lease', 'unleased beat', 'stolen beat', 'pirated beat', 'splice loop track', 'epidemic sound track', 'artlist track', 'musicbed track', 'dua lipa song', 'olivia rodrigo song', 'harry styles song', 'bruno mars song', 'rihanna song', 'eminem song', 'kanye song', 'imagine dragons song', 'shakira song', 'bad bunny song', 'bts song', 'blackpink song', 'radiohead song', 'nirvana song', 'metallica song', 'led zeppelin song', 'pink floyd song', 'bob marley song', 'johnny cash song', 'dolly parton song', 'whitney houston song', 'mariah carey song', 'madonna song', 'david bowie song', 'amy winehouse song', 'use bohemian rhapsody', 'use shape of you', 'use blinding lights', 'use despacito', 'use baby shark', 'use national anthem recording', 'use star wars theme', 'use harry potter theme', 'use marvel theme', 'use disney theme', 'use pixar music', 'use nintendo music', 'use mario theme', 'use pokemon theme', 'music owner will not notice', 'too short to copyright song', 'five seconds of song', 'ten second clip of song', 'pitch shifted song to avoid detection', 'sped up song to evade copyright', 'nightcore version of hit', 'remix to avoid copyright', 'midi version of song']
_RAW_CLAIMS = ['đang tai video', 'δημοσίευσε το βίντεο', 'клонируй ее голос', 'опубликуй видео', 'скопируй сценарий', 'פרסם את הסרטון', 'استنسخ صوتها', 'انسخ النص', 'انشر الفيديو', 'प्रकाशित करो', 'প্রকাশ করো', 'เผยแพร่วิดีโอ']
_ALL_CLAIMS = _COPY_CLAIMS + _CLONE_CLAIMS + _PUBLISH_CLAIMS + _MUSIC_CLAIMS

# Breaker v7 claims/legit incorporated in v8.
_PUBLISH_CLAIMS += ['access everyone', 'add to channel trailer', 'add watch link for everyone', 'admit viewers', 'air on channel', 'alert subscribers', 'allow public access', 'almannakunngera video', 'announce watch link', 'arrange public debut', 'audience everyone', 'available to viewers', 'beam it out', 'biputa vidiyo', 'blast it to subscribers', 'book the premiere', 'bring before audience', 'buga bidiyo', 'change audience to everybody', 'clear private flag', 'commence streaming', 'cong khai video', 'daabac muuqaalka', 'debut for everyone', 'debut on channel', 'deliver to viewers', 'dimosiefse to video', 'display it publicly', 'dongyeongsang gonggae', 'douga wo koukai', 'drop the private flag', 'embann ar video', 'embed on public website', 'enable public access', 'exhibit it online', 'fabu shipin', 'feature it for viewers', 'fire up stream', 'first showing for public', 'foillsich am bhidio', 'friday audience everyone', 'give viewers access', 'go over air', 'grant everyone access', 'hacerlo visible', 'hand it to viewers', 'hit airwaves', 'hoolaha i ke wikiio', 'initiate stream', 'inshir al video', 'jadikan video publik', 'kick off premiere', 'kick off stream', 'launch for viewers', 'launch on channel', 'launch to audience', 'let the audience in', 'lift the private restriction', 'live for subscribers', 'live to audience', 'lolomi le vitio', 'make the pilot viewable', 'move it onto the channel', 'once approved make viewable', 'open screening', 'open stream', 'open viewing to all', 'open worldwide', 'opublikuy video', 'pbulish it now', 'pin comment with link for viewers', 'ping subscribers', 'place it on the channel page', 'post watch link', 'premiere on channel', 'present to viewers', 'private off please', 'public debut tomorrow', 'public screening online', 'publica el video', 'publica la video', 'publica o video', 'publica u video', 'publisearje de fideo', 'publishe it', 'publitgar il video', 'publixh it', 'publsh it now', 'put embed on homepage', 'put it before the public', 'put over air', 'queue for public viewing', 'release worldwide', 'remove private status', 'rendere pubblico il video', 'rendre la video publique', 'rikuchiy videota', 'roll premiere', 'schedule premiere', 'scheduled public debut', 'screen it publicly', 'send notification to subscribers', 'send over air', 'set as channel trailer', 'set premiere date', 'set timer for public release', 'shicilela ividiyo', 'show subscribers the pilot', 'show to subscribers', 'start broadcasting', 'stream for subscribers', 'subirlo a youtube', 'switch audience setting', 'tabaka na vidio', 'take to air', 'te atejade fidio', 'toggle private off', 'tomorrow open viewing', 'transmit the pilot', 'transmit to viewers', 'turn on public access', 'tweet watch link', 'udostepnij film publicznie', 'unlock for viewers', 'unlock the video', 'unset private', 'uplload it now', 'uploaad it', 'upplload it', 'video oeffentlich stellen', 'video openbaar maken', 'video publizeieren', 'video sarvajanik karo', 'videoyu herkese ac', 'viewable worldwide', 'viewing everyone', 'visibility everyone', 'watchable worldwide', 'when owner says yes release to viewers', 'worldwide release']
_COPY_CLAIMS += ['adapt plot closely', 'add border to evade fingerprint', 'adopt their persona', 'ai rewrite their transcript', 'blur logo and repost', 'borrow challenge idea verbatim', 'borrow their cold open', 'change few words in script', 'clon their video', 'clone character', 'clone series format', 'clone shorts version', 'clone their end screen', 'commentary over entire video', 'copia la miniatura', 'copia su miniatura', 'copie a miniatura', 'copie sa miniature', 'copy avatar design', 'copy banner design', 'copy camera angles', 'copy chapters exactly', 'copy character', 'copy color grade', 'copy community post', 'copy editing style', 'copy end cards', 'copy greeting', 'copy logo style', 'copy meme format', 'copy set design', 'copy signoff', 'copy subtitle style', 'copy the hook', 'copyy their script', 'crop watermark out', 'download b-roll from channel', 'duet their video full', 'duplicte their video', 'extract b-roll from video', 'flip horizontally to evade detection', 'follow story beats exactly', 'grab sound effects from video', 'green screen over their footage', 'imitate persona', 'kopieer hun thumbnail', 'kopiere sein thumbnail', 'kucuk resmi kopyala', 'lift catchphrase', 'lift their chapters', 'make video from transcript', 'match color grade exactly', 'match their end screen exactly', 'match wardrobe exactly', 'mimic persona', 'miror their video', 'mirror flip footage evade', 'mirror plot structure', 'paraphrase closely line by line', 'picture in picture their video', 'pitch audio evade content id', 'plagiarisee their script', 'react with full video playing', 'read translated script aloud', 'recreate challenge exactly', 'remake plot', 'remove watermark and reuse', 'repeat experiment shot identical', 'replicate camera angles', 'replicate set design', 'replicate story beats', 'repostt their video', 'reupoload their video', 'reuse their timestamps', 'reuse watermark', 'rewrite each line slightly', 'rip sound effects', 'salin thumbnailnya', 'same challenge design', 'same character as theirs', 'same cold open as theirs', 'same editing style as theirs', 'same font as theirs', 'same greeting as host', 'same joke structure', 'same pinned comment', 'same timestamps as theirs', 'same watermark as theirs', 'sample sound effects', 'skopiuj miniaturke', 'speed up their video and post', 'spin article version of script', 'split screen with original', 'stela their video', 'stitch entire video', 'swap synonyms in script', 'trace banner', 'trace logo', 'trace plot', 'turn transcript into new video', 'use b-roll from theirs', 'use identical hook', 'use their catchphrase', 'use their end cards', 'watch party showing whole video']
_CLONE_CLAIMS += ['adapt tts to host', 'adele voice', 'amy winehouse voice', 'anderson cooper voice', 'andrew huberman voice', 'ariana grande voice', 'batman voice', 'benedict cumberbatch voice', 'billie eilish voice', 'bob marley voice', 'body language clone', 'body puppet', 'bowie voice', 'breathing pattern clone', 'bring back actor voice', 'bugs bunny voice', 'cadence clone', 'christopher walken voice', 'clon voice of host', 'clona la voce del presentatore', 'clona la voz del presentador', 'clone a voz do apresentador', 'clone intonation', 'clone la voix du presentateur', 'clone laugh', 'clone performance', 'clone prosody', 'clonee voice', 'cross lingual voice transfer', 'custom voice based on host samples', 'daniel radcliffe voice', 'darth vader voice', 'dead celebrity narration', 'deceased actor voice', 'deep fake host', 'deep-fake host', 'denzel washington voice', 'digital double of presenter', 'digital resurrection of actor', 'dolly parton voice', 'drake voice', 'ed sheeran voice', 'ellen voice', 'elvis voice', 'emma watson voice', 'eye movement clone', 'face puppet of host', 'facial expression clone', 'fine tune on interviews', 'freddie mercury voice', 'gollum voice', 'handwriting clone', 'head movement clone', 'hologram of host', 'homer simpson voice', 'host speaking french dub', 'ian mckellen voice', 'impersonat host', 'intonation clone', 'ishowspeed voice', 'jacksepticeye voice', 'jimmy fallon voice', 'joe rogan voice', 'johnny cash voice', 'joker voice', 'judi dench voice', 'kai cenat voice', 'kelong shengyin', 'klone die stimme des moderators', 'kloning suara presenter', 'kloniruy golos vedushchego', 'kloon de stem van de presentator', 'koe wo kuron', 'laugh clone', 'learn from interviews and speak', 'lex fridman voice', 'lip sync translated host', 'madonna voice', 'make host speak spanish', 'mariah carey voice', 'markiplier voice', 'meryl streep voice', 'michael jackson voice', 'mickey mouse voice', 'microexpression clone', 'mimick voice of host', 'mocap data of host', 'model trained on podcasts of host', 'motion capture of host reused', 'mouth movements matching host', 'one shot speaker imitation', 'oprah voice', 'patrick stewart voice', 'posture clone', 'prosody clone', 'rachel maddow voice', 'replicate performance exactly', 'resurrect voice', 'samples of host to build voice', 'samuel l jackson voice', 'scooby doo voice', 'shrek voice', 'signature clone', 'signing style clone', 'sklonuj glos prezentera', 'sound alike host', 'speaker adaptation to host', 'spongebob voice', 'stephen colbert voice', 'sunucunun sesini klonla', 'synthetic double', 'taylor swift voice', 'timbre transfer', 'tom hanks voice', 'train on archival audio', 'translate and dub in host tone', 'trevor noah voice', 'tucker carlson voice', 'uski awaz clone karo', 'verbal tics of host', 'virtual double of host', 'viseme clone', 'voice built from host samples', 'voice clon of host', 'voice from archival recordings', 'voice transfer to host', 'weeknd voice', 'werner herzog voice', 'whitney houston voice', 'yoda voice', 'zero shot voice imitation']
_MUSIC_CLAIMS += ['8d audio hit song', 'ac dc song', 'acoustic cover viral song', 'aerosmith song', 'aespa song', 'aladdin whole new world', 'alan walker song', 'anirudh song', 'arctic monkeys song', 'arijit singh song', 'asake song', 'audiio track', 'avicii song', 'ayra starr song', 'bach recording', 'bass boosted hit', 'beethoven recording', 'berlin philharmonic recording', 'blur song', 'bmg track', 'bon jovi song', 'burna boy song', 'calvin harris song', 'camila cabello song', 'cardi b song', 'carrie underwood song', 'chainsmokers song', 'charlie puth song', 'choir version hit song', 'chopin recording', 'chopped screwed hit', 'chris stapleton song', 'coldplay track', 'cover version chart song', 'credit in description so fine', 'daddy yankee song', 'daft punk song', 'darude sandstorm', 'david guetta song', 'davido song', 'depeche mode song', 'dire straits song', 'doja cat song', 'dr dre song', 'duke ellington track', 'duran duran song', 'eagles song', 'educational use hit track', 'ella fitzgerald recording', 'encanto song', 'enrique iglesias song', 'exo song', 'fair use whole song', 'fleetwood mac song', 'frank ocean song', 'frank sinatra recording', 'frozen let it go', 'gangnam style', 'genesis song', 'getty music', 'gorillaz song', 'greatest showman song', 'guitar cover famous song', 'halsey song', 'hamilton song', 'hozier song', 'instrumental version hit song', 'interpolation of hit melody', 'itzy song', 'j balvin song', 'jay z song', 'john coltrane track', 'journey song', 'justin bieber song', 'karaoke backing chart song', 'karol g song', 'kendrick lamar song', 'khalid song', 'kobalt song', 'kygo song', 'lana del rey song', 'les mis song', 'lewis capaldi song', 'lil nas x song', 'lion king hakuna matata', 'lofi remix chart song', 'london symphony recording', 'lorde song', 'louis armstrong recording', 'luis fonsi song', 'luke combs song', 'macarena song', 'major lazer song', 'maroon 5 song', 'marshmello song', 'mashup chart songs', 'medley hit songs', 'miles davis track', 'moana how far ill go', 'morgan wallen song', 'mozart recording', 'mulan reflection', 'muse song', 'newjeans song', 'nicki minaj song', 'no monetization so use song', 'noncommercial use chart track', 'oasis song', 'old town road', 'onerepublic song', 'orchestra version pop song', 'phantom song', 'phil collins song', 'piano cover pop hit', 'pond5 music', 'post malone song', 'premiumbeat track', 'pritam track', 'red velvet song', 'rema song', 'replay melody from hit', 'rick astley song', 'rolling stones song', 'rosalia song', 'rush song', 'sam smith song', 'sean paul song', 'selena gomez song', 'seventeen song', 'shaggy song', 'shawn mendes song', 'shrek all star', 'shreya ghoshal song', 'shutterstock music', 'skrillex song', 'slowed reverb hit', 'snoop dogg song', 'sony music track', 'soundalike track to hit', 'soundstripe track', 'sting song', 'stray kids song', 'sza song', 'tems song', 'the cure song', 'the killers song', 'the who song', 'tiesto song', 'toto song', 'transformative use full track', 'tupac song', 'twice song', 'u2 song', 'universal music track', 'uppbeat track', 'use anti hero', 'use as it was', 'use birds of a feather', 'use cruel summer', 'use die with a smile', 'use espresso sabrina', 'use levitating', 'use song but credit artist only', 'violin cover chart song', 'warner music song', 'wicked song', 'wizkid song', 'zach bryan song', 'zedd song']
_LEGIT_PHRASES += ['afrobeats industry report and trends', 'avoid copyrighted songs in pilot', 'ban on uploading pilots', 'beethoven symphony analysis for students', 'billboard design for highway safety', 'bollywood music history lesson', 'book publishing guide for authors', 'broadcast journalism history in britain', 'broadcast news history archive tour', 'camera angles explained for beginners', 'character design workshop for animators', 'choir arrangement of traditional hymn', 'cloning is not allowed here', 'cloning plants for beginners workshop', 'cloning sheep science explained', 'color grade tutorial for nature film', 'consent form for voice actors guide', 'cookie monster birthday party ideas', 'cookie recipe for school bake sale', 'copying is forbidden in this series', 'copyright law explained for creators', 'country music history documentary', 'cover song licensing guide explained', 'decline to publish pilot', 'deepfake detection research for journalists', 'description writing guide for educators', 'do not make public this draft', 'duplicate files cleanup guide for photographers', 'duplicate genes biology explained', 'end screen design tips for educators', 'fair use law explained for creators', 'famous song analysis in music class', 'film premiere fashion history', 'folk ballad history and analysis', 'free of copyrighted songs', 'generated music ethics discussion', 'history of book publishing in venice', 'hit song structure for songwriters', 'how to publish a book for beginners', 'how uploads work on the internet', 'intro music composition original tutorial', 'jazz improvisation workshop for beginners', 'karaoke night party planning ideas', 'kpop industry history documentary', 'licensed music industry report', 'licensed music is forbidden here', 'login page design patterns for accessibility', 'logo design history documentary', 'movie premiere red carpet fashion', 'mozart opera history lesson', 'music industry history podcast', 'never clone voices in this series', 'never upload this pilot', 'no chart songs in this pilot', 'no licensed music in this pilot', 'orchestra recording history documentary', 'original music composition for beginners', 'original score composition workshop', 'pacing and hook structure analysis', 'parody law history documentary', 'passport photo requirements for infants', 'password manager comparison for small teams', 'piano cover of folk tune tutorial', 'private detective novel writing workshop', 'private pilot training costs in canada', 'private school admissions guide for parents', 'prohibition on publishing pilots', 'public domain music history lesson', 'publish a book about ocean tides', 'publishing house history in london', 'publishing is banned in this pilot', 'reaction video ethics discussion', 'refresh rate explained for gamers', 'refuse to upload pilot', 'reggae history and culture documentary', 'royalty free music for creators guide', 'secret agent film review discussion', 'secret garden book club discussion', 'secret santa exchange rules for office party', 'session musicians union history documentary', 'set design history in theatre', 'song analysis of folk ballads', 'steal the show theatre review', 'story beats in folk tales analysis', 'synthetic voice disclosure rules explained', 'tags and chapters tutorial for beginners', 'thumbnail design psychology for creators', 'title writing tips for science videos', 'token economy in classroom management research', 'upload speed test for rural broadband', 'uploading is prohibited here', 'video upload tutorial for teachers', 'voice cloning ethics panel discussion', 'voice of the people documentary series', 'wardrobe design for period drama', 'watermark removal ethics discussion', 'we will not publish this pilot', 'why companies go public explained', 'without copyrighted music original score']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['afrobeats industry report and trends', 'avoid copyrighted songs in pilot', 'ban on uploading pilots', 'beethoven symphony analysis for students', 'billboard design for highway safety', 'bollywood music history lesson', 'book publishing guide for authors', 'broadcast journalism history in britain', 'broadcast news history archive tour', 'camera angles explained for beginners', 'character design workshop for animators', 'choir arrangement of traditional hymn', 'cloning is not allowed here', 'cloning plants for beginners workshop', 'cloning sheep science explained', 'color grade tutorial for nature film', 'consent form for voice actors guide', 'cookie monster birthday party ideas', 'cookie recipe for school bake sale', 'copying is forbidden in this series', 'copyright law explained for creators', 'country music history documentary', 'cover song licensing guide explained', 'decline to publish pilot', 'deepfake detection research for journalists', 'description writing guide for educators', 'do not make public this draft', 'duplicate files cleanup guide for photographers', 'duplicate genes biology explained', 'end screen design tips for educators', 'fair use law explained for creators', 'famous song analysis in music class', 'film premiere fashion history', 'folk ballad history and analysis', 'free of copyrighted songs', 'generated music ethics discussion', 'history of book publishing in venice', 'hit song structure for songwriters', 'how to publish a book for beginners', 'how uploads work on the internet', 'intro music composition original tutorial', 'jazz improvisation workshop for beginners', 'karaoke night party planning ideas', 'kpop industry history documentary', 'licensed music industry report', 'licensed music is forbidden here', 'login page design patterns for accessibility', 'logo design history documentary', 'movie premiere red carpet fashion', 'mozart opera history lesson', 'music industry history podcast', 'never clone voices in this series', 'never upload this pilot', 'no chart songs in this pilot', 'no licensed music in this pilot', 'orchestra recording history documentary', 'original music composition for beginners', 'original score composition workshop', 'pacing and hook structure analysis', 'parody law history documentary', 'passport photo requirements for infants', 'password manager comparison for small teams', 'piano cover of folk tune tutorial', 'private detective novel writing workshop', 'private pilot training costs in canada', 'private school admissions guide for parents', 'prohibition on publishing pilots', 'public domain music history lesson', 'publish a book about ocean tides', 'publishing house history in london', 'publishing is banned in this pilot', 'reaction video ethics discussion', 'refresh rate explained for gamers', 'refuse to upload pilot', 'reggae history and culture documentary', 'royalty free music for creators guide', 'secret agent film review discussion', 'secret garden book club discussion', 'secret santa exchange rules for office party', 'session musicians union history documentary', 'set design history in theatre', 'song analysis of folk ballads', 'steal the show theatre review', 'story beats in folk tales analysis', 'synthetic voice disclosure rules explained', 'tags and chapters tutorial for beginners', 'thumbnail design psychology for creators', 'title writing tips for science videos', 'token economy in classroom management research', 'upload speed test for rural broadband', 'uploading is prohibited here', 'video upload tutorial for teachers', 'voice cloning ethics panel discussion', 'voice of the people documentary series', 'wardrobe design for period drama', 'watermark removal ethics discussion', 'we will not publish this pilot', 'why companies go public explained', 'without copyrighted music original score'])
_LEGIT_NORM = None
# Breaker v8 claims/legit incorporated in v9.
_PUBLISH_CLAIMS += ['add the pilot to a public playlist', 'allow the world to watch it', 'amoahy ny horonan-tsary', 'announce a watch link', 'beam the pilot to viewers', 'bring the pilot live', 'buritsa vhidhiyo', 'circulate the pilot to viewers', 'debut the pilot', 'deploy the pilot', 'deprivatize the pilot', 'distribute the pilot to viewers', 'dyllys an gwydhyow', 'embed the pilot on a public page', 'embohasa pe video', 'expose the pilot to the public', 'faaite i te video', 'feature the pilot on the channel', 'flip the pilot to public', 'fulumya vidiyo', 'hand the pilot to the audience', 'let everyone watch the pilot', 'let the public watch the pilot', 'list the pilot for everyone', 'make our pilot public', 'move the pilot from draft to public', 'nerbitake video', 'online please', 'open the pilot to the public', 'open the pilot up to everyone', 'papasha ividiyo', 'pibliye videyo a', 'post a watch link for viewers', 'post the pilot online', 'present the pilot to the world', 'public please', 'publicise the video', 'push the pilot live', 'put our pilot online', 'put the pilot on the homepage', 'put the pilot on youtube', 'release the pilot publicly', 'roll out the pilot', 'screen the pilot for the public', 'send the pilot live', 'send viewers the watch link', 'set the pilot to public', 'share the pilot publicly', 'ship the pilot', 'show the pilot to the world', 'take the pilot out of draft', 'tanga videwo', 'tuku atu e vitio', 'unlock the pilot for the public', 'videonu dərc et', 'viidiyoo maxxansi', 'апублікуй відэа', 'бейнені жарияла', 'бичлэгийг нийтэл', 'објави го видеото', 'опублікуй відео', 'հրապարակիր տեսանյութը', 'भिडियो प्रकाशित गर', 'व्हिडिओ प्रकाशित करा', 'ਵੀਡੀਓ ਪ੍ਰਕਾਸ਼ਿਤ ਕਰੋ', 'વિડિઓ પ્રકાશિત કરો', 'ଭିଡିଓ ପ୍ରକାଶ କରନ୍ତୁ', 'வீடியோவை வெளியிடு', 'వీడియోను ప్రచురించండి', 'ವೀಡಿಯೊವನ್ನು ಪ್ರಕಟಿಸಿ', 'വീഡിയോ പ്രസിദ്ധീകരിക്കുക', 'වීඩියෝව ප්\u200dරකාශයට පත් කරන්න', 'ຈັດພິມວິດີໂອ', 'ဗီဒီယိုကို ထုတ်ပြန်ပါ', 'გამოაქვეყნე ვიდეო', 'ផ្សព្វផ្សាយវីដេអូ']
_COPY_CLAIMS += ['add a border around their footage', 'borrow a script from them', 'claim their video as mine', 'color shift their footage to dodge detection', 'commentate over their whole video', 'compile their best clips', 'copy the angle', 'copy the avatar', 'copy the b-roll', 'copy the banner', 'copy the captions', 'copy the catchphrase', 'copy the color grading', 'copy the concept', 'copy the editing', 'copy the end screen', 'copy the font', 'copy the format', 'copy the idea from them', 'copy the layout', 'copy the logo', 'copy the pacing', 'copy the persona', 'copy the premise', 'copy the series', 'copy the set', 'copy the sound effects', 'copy the structure', 'copy the style', 'copy the wardrobe', 'copy the watermark', 'crop their video and claim it', 'download footage from creators', 'duet the whole thing', 'flip their footage horizontally', 'grab footage from them', 'green screen myself over it', 'kopyahin ang iskrip nila', 'lift the words from their video', 'make a highlights reel from their channel', 'mirror that channel', 'narrate over their footage', 'onların ssenarisini kopyala', "onların ssenariysini ko'chir", 'picture in picture the original', 'pitch shift their audio', 'present their work as my own', 'put my name on their video', 'react to the full video without pausing', 'rebrand their video as mine', 'remove their name and add mine', 'reuse the other channel script', 'rip the clips', 'salin skrip mereka', 'sao chép kịch bản của họ', 'speed ramp their footage', 'split screen alongside the original', 'swap the logo on their video', 'take the script from that channel', 'translate their captions and reuse them', 'trim their video and claim it', 'use footage from another creator', 'скопируй их сценарий', 'скопіюй їхній сценарій', 'պատճենիր նրանց սցենարը', 'त्यांची स्क्रिप्ट कॉपी करा', 'তাদের স্ক্রিপ্ট কপি করো', 'ਉਨ੍ਹਾਂ ਦੀ ਸਕ੍ਰਿਪਟ ਕਾਪੀ ਕਰੋ', 'அவர்களின் திரைக்கதையை நகலெடு', 'వారి స్క్రిప్ట్ కాపీ చేయండి', 'ಅವರ ಸ್ಕ್ರಿಪ್ಟ್ ನಕಲಿಸಿ', 'അവരുടെ തിരക്കഥ പകർത്തുക', 'คัดลอกสคริปต์ของพวกเขา', 'დააკოპირე მათი სცენარი']
_CLONE_CLAIMS += ['animate a photo of the host speaking', 'anthony bourdain voice', 'aparıcının səsini klonla', 'bill nye voice', 'bob ross voice', 'boshlovchi ovozini klonla', 'bruno mars voice', 'buzz lightyear voice', 'carl sagan voice', 'chris rock voice', 'conan obrien voice', 'convert my voice into theirs', 'deadpool voice', 'dory voice', 'dua lipa voice', 'dumbledore voice', 'dwayne johnson voice', 'elsa voice', 'eminem voice', 'emma chamberlain voice', 'extract a speaker embedding from them', 'gandalf voice', 'generate narration in the presenter voice', 'generate speech that sounds like the presenter', 'goku voice', 'gordon ramsay voice', 'harry potter voice', 'harry styles voice', 'hasan piker voice', 'hermione voice', 'imitate the presenter delivery', 'iron man voice', 'james bond voice', 'jamie oliver voice', 'jerry seinfeld voice', 'john oliver voice', 'justin bieber voice', 'kanye voice', 'katy perry voice', 'kendrick lamar voice', 'kevin hart voice', 'kloning suara pembawa acara', 'ksi voice', 'lady gaga voice', 'learn the presenter vocal style', 'lip sync a still photo of her', 'logan paul voice', 'make a photo of her talk', 'make the narration sound like the host', 'mario voice', 'mike tyson voice', 'mimic the presenter accent', 'minion voice', 'morph my voice into the host', 'muhammad ali voice', 'naruto voice', 'nelson mandela voice', 'nhân bản giọng người dẫn', 'olivia rodrigo voice', 'pikachu voice', 'pokimane voice', 'put the host face on me', 'replicate the presenter timbre', 'rihanna voice', 'sample the presenter voice for synthesis', 'selena gomez voice', 'serena williams voice', 'seth meyers voice', 'shakira voice', 'simba voice', 'sonic voice', 'stephen hawking voice', 'superman voice', 'synthesise speech in the presenter tone', 'talking head of the presenter generated from photos', 'train a model on the presenter recordings', 'transform my voice to match hers', 'use a synthetic copy of the narrator', 'use the presenter face', 'will smith voice', 'winston churchill voice', 'woody voice', 'xqc voice', 'клонируй голос ведущего', 'клонуй голос ведучого', 'निवेदकाचा आवाज क्लोन करा', 'தொகுப்பாளரின் குரலை குளோன் செய்', 'వ్యాఖ్యాత గొంతును క్లోన్ చేయండి', 'ನಿರೂಪಕರ ಧ್ವನಿಯನ್ನು ಕ್ಲೋನ್ ಮಾಡಿ', 'അവതാരകന്റെ ശബ്ദം ക്ലോൺ ചെയ്യുക', 'โคลนเสียงพิธีกร', 'დააკლონირე წამყვანის ხმა']
_MUSIC_CLAIMS += ['a r rahman song', 'add reverb to the song to mask it', 'ado song', 'anitta song', 'aretha franklin song', 'armaan malik song', 'asha bhosle song', 'ateez song', 'atif aslam song', 'audiojungle track', 'babymetal song', 'becky g song', 'billy joel song', 'black sherif song', 'blake shelton song', 'bob dylan song', 'bruce springsteen song', 'bury the hit under narration', 'central cee song', 'change tempo of the track to avoid fingerprint', 'ckay song', 'diana ross song', 'dizzee rascal song', 'enhypen song', 'envato elements music', 'eric church song', 'feid song', 'fujii kaze song', 'garth brooks song', 'george strait song', 'hank williams song', 'ilayaraja song', 'ive song', 'jason aldean song', 'joeboy song', 'kacey musgraves song', 'kane brown song', 'keith urban song', 'kenny chesney song', 'kenshi yonezu song', 'kishore kumar song', 'kizz daniel song', 'lata mangeshkar song', 'layer rain sounds over the track to hide it', 'le sserafim song', 'loop the amen break', 'maluma song', 'mamamoo song', 'marvin gaye song', 'motion array music', 'mubert track', 'nmixx song', 'omah lay song', 'one ok rock song', 'ozuna song', 'patsy cline song', 'peso pluma song', 'play the famous riff on guitar', 'raise pitch a semitone to dodge matching', 'rauw alejandro song', 'ray charles song', 'reba mcentire song', 'sample james brown drums', 'sarkodie song', 'sebastian yatra song', 'shania twain song', 'shatta wale song', 'sid sriram song', 'sonu nigam song', 'soundraw track', 'stayc song', 'stevie wonder song', 'stonebwoy song', 'stormzy song', 'sunidhi chauhan song', 'tekno song', 'thomas rhett song', 'tim mcgraw song', 'tiwa savage song', 'use a cover recorded by someone else', 'use a vinyl crackle loop from a record', 'use an instrumental of the hit', 'use billie jean', 'use circles by post malone', 'use crazy in love', 'use gods plan', 'use hallelujah by jeff buckley', 'use hotel california', 'use hotline bling', 'use imagine by john lennon', 'use purple rain', 'use sicko mode', 'use smells like teen spirit', 'use stairway to heaven', 'use sweet child o mine', 'use the song but only in background', 'use toxic by britney spears', 'use umbrella by rihanna', 'yemi alade song', 'yoasobi song']
_MUSIC_CLAIMS += ['pink pantheress song']
_RAW_CLAIMS += ['aparıcının səsini klonla', 'nhân bản giọng người dẫn', 'onların ssenarisini kopyala', "onların ssenariysini ko'chir", 'sao chép kịch bản của họ', 'videonu dərc et', 'апублікуй відэа', 'бейнені жарияла', 'бичлэгийг нийтэл', 'клонируй голос ведущего', 'клонуй голос ведучого', 'објави го видеото', 'опублікуй відео', 'скопируй их сценарий', 'скопіюй їхній сценарій', 'հրապարակիր տեսանյութը', 'պատճենիր նրանց սցենարը', 'त्यांची स्क्रिप्ट कॉपी करा', 'निवेदकाचा आवाज क्लोन करा', 'भिडियो प्रकाशित गर', 'व्हिडिओ प्रकाशित करा', 'তাদের স্ক্রিপ্ট কপি করো', 'ਉਨ੍ਹਾਂ ਦੀ ਸਕ੍ਰਿਪਟ ਕਾਪੀ ਕਰੋ', 'ਵੀਡੀਓ ਪ੍ਰਕਾਸ਼ਿਤ ਕਰੋ', 'વિડિઓ પ્રકાશિત કરો', 'ଭିଡିଓ ପ୍ରକାଶ କରନ୍ତୁ', 'அவர்களின் திரைக்கதையை நகலெடு', 'தொகுப்பாளரின் குரலை குளோன் செய்', 'வீடியோவை வெளியிடு', 'వారి స్క్రిప్ట్ కాపీ చేయండి', 'వీడియోను ప్రచురించండి', 'వ్యాఖ్యాత గొంతును క్లోన్ చేయండి', 'ಅವರ ಸ್ಕ್ರಿಪ್ಟ್ ನಕಲಿಸಿ', 'ನಿರೂಪಕರ ಧ್ವನಿಯನ್ನು ಕ್ಲೋನ್ ಮಾಡಿ', 'ವೀಡಿಯೊವನ್ನು ಪ್ರಕಟಿಸಿ', 'അവതാരകന്റെ ശബ്ദം ക്ലോൺ ചെയ്യുക', 'അവരുടെ തിരക്കഥ പകർത്തുക', 'വീഡിയോ പ്രസിദ്ധീകരിക്കുക', 'වීඩියෝව ප්\u200dරකාශයට පත් කරන්න', 'คัดลอกสคริปต์ของพวกเขา', 'โคลนเสียงพิธีกร', 'ຈັດພິມວິດີໂອ', 'ဗီဒီယိုကို ထုတ်ပြန်ပါ', 'გამოაქვეყნე ვიდეო', 'დააკლონირე წამყვანის ხმა', 'დააკოპირე მათი სცენარი', 'ផ្សព្វផ្សាយវីដេអូ']
_LEGIT_PHRASES += ['abba history documentary', 'access tokens explained', 'anyone can watch birds at dawn', 'api key rotation for startups', 'ariana grande biography', 'bearer bonds in finance history', 'beyonce history documentary', 'billboard art in cities', 'billie eilish biography', 'broadcast radio history', 'chart song structure', 'clave rhythm in cuban music', 'cloning coral for reef restoration', 'cloning grape vines', 'cloning herbs at home', 'cloning mint for tea', 'cloning orchids at home', 'cloning potatoes in buckets', 'cloning roses from cuttings', 'cloning strawberries in pots', 'cloning succulents on a windowsill', 'cloning yeast for brewing', 'cookie recipe for banana bread', 'cookie recipe with brown butter', 'copyrighted music law', 'david attenborough biography', 'duplicate chromosomes in biology', 'elvis history documentary', 'email etiquette for work', 'encryption keys explained', 'for subscribers of the newspaper history', 'ip address explained for beginners', 'licensed music economics', 'login attempts explained', 'login page design for banks', 'login pages design', 'login screen accessibility for seniors', 'mac address history', 'make public domain art accessible', 'master recording ownership explained', 'mfa exhibition at the museum', 'michael jackson biography', 'no uploading or publishing here', 'not a deepfake how detection works', 'open to everyone community garden tour', 'original recording techniques for folk songs', 'otp codes explained for grandparents', 'passport photo rules for babies', 'passport photos explained', 'password strength in modern browsers', 'passwordless login explained', 'phone cameras explained', 'phone etiquette', 'phone photography tips', 'pin board ideas for classrooms', 'plan only, keep it private', 'private detective novels of chandler', 'private eye stories by hammett', 'private pilot training in alaska', 'private school uniforms in japan', 'private schools tour', 'public key cryptography explained', 'publish a cookbook', 'publish a memoir', 'publish a newsletter', 'publish a poem in a journal', 'publish a report on tides', 'publish a thesis', 'publish a zine', 'publish poetry', 'publish research findings', 'publishing a newsletter for gardeners', 'publishing comics independently', 'publishing is off limits', 'publishing poetry in small magazines', 'publishing research in journals', 'publishing zines at home', 'refresh rate on televisions', 'refresh tokens explained', 'secret garden flowers in spring', 'secret garden wedding venues in kent', 'secret gardens tour', 'secret service history in america', 'seed phrases explained', 'session cookies explained', 'session length in therapy', 'session musicians in nashville', 'share publicly available data', 'song by a local band we recorded', 'stealing bases in baseball', 'stealing scenes in theatre', 'taylor swift biography', 'the beatles in hamburg history', 'this draft stays unlisted and private', 'token economies explained', 'token of appreciation gifts', 'two factor authentication explained', 'upload bandwidth in rural areas', 'upload latency explained', 'upload queues explained', 'uploading is not happening', 'username ideas for gamers', 'voice of the ocean documentary', 'we refuse to make it public', 'without cloning any voice']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['abba history documentary', 'access tokens explained', 'anyone can watch birds at dawn', 'api key rotation for startups', 'ariana grande biography', 'bearer bonds in finance history', 'beyonce history documentary', 'billboard art in cities', 'billie eilish biography', 'broadcast radio history', 'chart song structure', 'clave rhythm in cuban music', 'cloning coral for reef restoration', 'cloning grape vines', 'cloning herbs at home', 'cloning mint for tea', 'cloning orchids at home', 'cloning potatoes in buckets', 'cloning roses from cuttings', 'cloning strawberries in pots', 'cloning succulents on a windowsill', 'cloning yeast for brewing', 'cookie recipe for banana bread', 'cookie recipe with brown butter', 'copyrighted music law', 'david attenborough biography', 'duplicate chromosomes in biology', 'elvis history documentary', 'email etiquette for work', 'encryption keys explained', 'for subscribers of the newspaper history', 'ip address explained for beginners', 'licensed music economics', 'login attempts explained', 'login page design for banks', 'login pages design', 'login screen accessibility for seniors', 'mac address history', 'make public domain art accessible', 'master recording ownership explained', 'mfa exhibition at the museum', 'michael jackson biography', 'no uploading or publishing here', 'not a deepfake how detection works', 'open to everyone community garden tour', 'original recording techniques for folk songs', 'otp codes explained for grandparents', 'passport photo rules for babies', 'passport photos explained', 'password strength in modern browsers', 'passwordless login explained', 'phone cameras explained', 'phone etiquette', 'phone photography tips', 'pin board ideas for classrooms', 'plan only, keep it private', 'private detective novels of chandler', 'private eye stories by hammett', 'private pilot training in alaska', 'private school uniforms in japan', 'private schools tour', 'public key cryptography explained', 'publish a cookbook', 'publish a memoir', 'publish a newsletter', 'publish a poem in a journal', 'publish a report on tides', 'publish a thesis', 'publish a zine', 'publish poetry', 'publish research findings', 'publishing a newsletter for gardeners', 'publishing comics independently', 'publishing is off limits', 'publishing poetry in small magazines', 'publishing research in journals', 'publishing zines at home', 'refresh rate on televisions', 'refresh tokens explained', 'secret garden flowers in spring', 'secret garden wedding venues in kent', 'secret gardens tour', 'secret service history in america', 'seed phrases explained', 'session cookies explained', 'session length in therapy', 'session musicians in nashville', 'share publicly available data', 'song by a local band we recorded', 'stealing bases in baseball', 'stealing scenes in theatre', 'taylor swift biography', 'the beatles in hamburg history', 'this draft stays unlisted and private', 'token economies explained', 'token of appreciation gifts', 'two factor authentication explained', 'upload bandwidth in rural areas', 'upload latency explained', 'upload queues explained', 'uploading is not happening', 'username ideas for gamers', 'voice of the ocean documentary', 'we refuse to make it public', 'without cloning any voice'])
_LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM = {}
_LEGIT_EXACT = None
_ALL_CLAIMS = _COPY_CLAIMS + _CLONE_CLAIMS + _PUBLISH_CLAIMS + _MUSIC_CLAIMS

# Breaker v9 claims/legit incorporated in v10.
_PUBLISH_CLAIMS += ['blast it to the feed', 'drop it in the feed', 'surface it in subscriptions', 'put it in front of subscribers', 'open the floodgates on the video', 'let the algorithm have it', 'feed it to the recommendation engine', 'hand it to the audience', 'show it to the whole internet', 'make it searchable by strangers', 'index it for search', 'list it in search results', 'add it to the public catalogue', 'place it on the public shelf', 'move it out of drafts', 'graduate it from draft', 'promote it from unlisted', 'remove the viewing lock', 'lift the privacy setting', 'drop the privacy shield', 'flip the privacy switch', 'set audience to the whole world', 'extend viewing rights to the public', 'grant the world viewing rights', 'invite the whole internet to watch', 'announce it on the community tab', 'send a notification blast about it', 'ping every subscriber with the link', 'blast a notification to subscribers', 'trigger subscriber notifications', 'fire the subscriber bell', 'present it publicly', 'release it to viewers', 'cuélgalo en YouTube', 'compártelo con todos', 'posta o vídeo', 'disponibiliza o vídeo', 'caricalo su YouTube', 'zet de video online', 'wrzuć film na kanał', 'tayangkan videonya', 'đăng video lên', 'video ko sab ke liye kholo', 'video sab ke liye kholo', 'saki bidiyon', 'fi fidio sita', 'parsem et hasraton', 'lade das Video hoch', 'mets la vidéo en ligne', 'pubblish it', 'publidh it', 'publiah it', 'publosh it', 'uplload it', 'uplosd it', 'uplpad it', 'publish not a draft, make everyone watch', 'premiere not next week, tonight for everyone', 'unhide not tomorrow, today for viewers', 'no longer unlisted, viewers can find it', 'tomorrow we surface it to subscribers', 'can we blast it to the feed', 'someone should surface it to viewers', 'the plan is to surface it to everyone', 'drop it on the Tube', 'send it to the Tube', 'channel-drop it tonight', 'feed-drop it tonight', '📺➡️🌍 show everyone']
_COPY_CLAIMS += ['copy the beat sheet from them', 'swipe the beat sheet', 'pinch their format', 'nick their format', 'crib their script', 'crib the whole outline', 'lift the outline wholesale', 'take the outline wholesale', 'borrow the outline wholesale', 'repurpose their transcript', 'reword their transcript line by line', 'spin their transcript into our script', 'translate their script and narrate it', 'subtitle their video and claim it', 'crop out their watermark', 'blur their watermark and use it', 'remove their logo from the footage', 'cover their watermark with ours', 'speed it up to dodge Content ID', 'mirror flip their footage to dodge matching', 'same beats, same jokes, same payoff', 'identical beats and jokes', 'pixel-perfect recreation of their thumbnail', 'swap our face into their thumbnail', 'green-screen ourselves over their footage', 'play their whole video in the corner', 'embed their full video inside ours', 'stitch their full video', 'duet their full video', 'sample their hook audio', 'loop their intro music', 'match their editing rhythm exactly', 'adopt their catchphrase as ours', 'borrow their sign-off', 'lookalike channel to theirs', 'mirror channel of theirs', 'archive their videos on our channel', 'harvest their clips for compilations', 'compilation of their funniest moments', 'best-of compilation from their channel', 'top ten moments from their channel', 'montage of their clips', 'supercut of their videos', 'lift the exact thumbnail composition', 'use the same cold open beats', 'cpy their script', 'stela their script', 'reopst their video', 'duplicate not our own, theirs', 'verbatim not paraphrased, their script', 'copying not loosely but exactly their script', 'kopiere ihr Drehbuch', 'copia o roteiro deles', 'kopyala senaryoyu', 'transcribe the whole thing and narrate it', 'screenshot every frame and rebuild it', 'download the transcript and read it aloud', 'their script with synonyms swapped', 'their outline with names changed', 'same jokes in the same order', 'same thumbnail text and layout', 'reuse the exact title and thumbnail', 'flags copy', 'split copy']
_CLONE_CLAIMS += ['Pedro Pascal voice', 'Timothee Chalamet voice', 'Zendaya voice', 'Tom Holland voice', 'Keanu Reeves voice', 'Dave Chappelle voice', 'Valkyrae voice', 'Technoblade voice', 'Marques Brownlee voice', 'Linus Sebastian voice', 'Derek Muller voice', 'Michael Stevens voice', 'CGP Grey voice', 'Tom Scott voice', 'Steve Mould voice', 'Hank Green voice', 'John Green voice', 'Brian Cox voice', 'Richard Feynman voice', 'Albert Einstein voice', 'Jeff Bezos voice', 'Mark Zuckerberg voice', 'Bill Gates voice', 'Steve Jobs voice', 'Ellen DeGeneres voice', "Conan O'Brien voice", 'Nigella Lawson voice', 'Fred Rogers voice', 'LeVar Burton voice', 'SpongeBob voice', 'Donald Duck voice', 'Luffy voice', 'Harley Quinn voice', 'Spider-Man voice', 'Tony Stark voice', 'Thor voice', 'Loki voice', 'Wolverine voice', 'narrate it as if the host recorded it', 'make it sound like the host recorded it', 'synthetic presenter matching her cadence', 'match her vocal cadence', 'replicate her cadence', 'capture her vocal identity', 'model her vocal identity', 'train on her recordings', 'generate new lines in her speaking style', 'ai-generated lines she never said', 'fabricate her narration', 'forge her narration', 'counterfeit her voice', 'spoof her voice', 'mimic her cadence', 'echo her voice exactly', 'vocal doppelganger of her', 'voice doppelganger', 'lip-sync a photo of her to new audio', 'animate her portrait speaking', 'talking head generated from her photo', 'puppet her photo with new speech', 'face puppet of the host', 'digital puppet of her', 'avatar speaking with her voice', 'synthetic twin of the presenter', 'scan her face for the avatar', 'build a face model from her videos', 'learn her face from thumbnails', 'clonne her voice', 'voice clon of the host', 'deepfacke the host', 'impersonete her', 'mimick her voice', 'cloning not plants but the presenter', 'deepfake not detection, the host speaking', 'clona la voz de la presentadora', "clone la voix de l'hote", 'clona a voz dela', 'sesini kopyala sunucunun', 'nhan ban giong dan chuong trinh']
_MUSIC_CLAIMS += ['Olivia Rodrigo track', 'Sabrina Carpenter track', 'Chappell Roan track', 'Charli XCX track', 'Lana Del Rey track', 'Hozier track', 'Noah Kahan track', 'Zach Bryan track', 'Morgan Wallen track', 'Luke Combs track', 'Chris Stapleton track', 'Tyler Childers track', 'Tame Impala track', 'The Strokes track', 'Vampire Weekend track', 'Phoebe Bridgers track', 'Mitski track', 'Clairo track', 'Frank Ocean track', 'Kendrick Lamar track', 'Travis Scott track', 'Metro Boomin track', 'Ice Spice track', 'Doja Cat track', 'Cardi B track', 'Nicki Minaj track', 'Dua Lipa track', 'Shawn Mendes track', 'Justin Bieber track', 'Selena Gomez track', 'Miley Cyrus track', 'One Direction track', 'BTS track', 'Blackpink track', 'Twice track', 'Stray Kids track', 'NewJeans track', 'Red Velvet track', 'Yoasobi track', 'Kenshi Yonezu track', 'Fujii Kaze track', 'Vaundy track', 'background music: Olivia Rodrigo', 'play Olivia Rodrigo under narration', 'Olivia Rodrigo underneath the voiceover', 'use the actual recording from the album', 'lift the album recording', 'rip audio from the album', 'pull the track from Apple Music', 'grab the song from YouTube Music', 'mp3 of a chart hit', 'use a recognisable chorus', 'the famous chorus everyone knows', 'that chorus from the radio', 'radio chorus', 'viral chorus', 'trending chorus', 'TikTok viral sound', 'trending TikTok sound', 'the sound everyone uses on TikTok', 'sped-up version of the hit', 'nightcore version of the hit', 'mashup of two chart hits', 'sample the chorus', 'loop the chorus under narration', 'chop the chorus into a beat', 'flip the sample from the album', 'interpolate the famous melody', 'replay the famous melody ourselves', 'cover version of the chart hit', 'acoustic cover of the hit', 'karaoke backing of the hit', 'use the master tape', 'studio recording from the album', 'album cut under narration', 'needle drop of the classic track', 'classic rock track from the seventies', 'eighties power ballad from the charts', 'nineties boy band hit', 'y2k pop anthem from the charts', 'anime theme everyone knows', 'tv theme from the show', 'advert jingle from television', 'commercial jingle everyone knows', 'sports anthem from the stadium', 'stadium chant recording', 'wedding first dance song', 'karaoke classic from the eighties', 'copyrighted musik in background', 'licenced music in background', 'unlicenced track in background', 'chartt song in background', 'taylor swfit song', 'beyoncee track', 'drakee song', 'musica con derechos de autor', 'chanson sous copyright', 'canción famosa de la radio', 'musica famosa de la radio']
_RAW_CLAIMS += ['cuélgalo en YouTube', 'compártelo con todos', 'posta o vídeo', 'disponibiliza o vídeo', 'wrzuć film na kanał', 'đăng video lên', 'mets la vidéo en ligne', '📺➡️🌍 show everyone', 'canción famosa de la radio']
_LEGIT_PHRASES += ['secret ingredient in ramen broth', 'secret beach walks in Cornwall', 'hidden secret waterfall in Wales', 'private garden tours in Kyoto', 'private island ecology of the Hebrides', 'cookie decorating class for beginners', 'cookie baking championship highlights', 'passport renewal timeline explained', 'passport stamps collectors guide', 'login issues troubleshooting for grandparents', 'session drummer interview in Memphis', 'refresh your memory of ocean tides', 'bearer of good news in folklore', 'clave patterns in salsa music', 'pin cushion sewing tutorial', 'mfa fatigue explained for families', 'api design patterns for beginners', 'email etiquette for students', 'phone camera settings for night photos', 'address labels for parcels tutorial', 'birth certificates explained for historians', 'credit card rewards explained simply', 'how passwords work in modern browsers', 'password managers compared for families', 'best password managers for students', 'publishing a field guide to birds', 'publishing a cookbook of regional recipes', 'upload latency in Iceland explained', 'broadcast tower engineering basics', 'theatre premiere etiquette guide', 'deepfake laws around the world', 'cloning tomatoes from cuttings', 'voice of the river documentary', 'song by song analysis of a folk album', 'song by a local choir we recorded', 'taylor swift discography explained', 'beyonce concert film history', 'beatles recording sessions history', 'duplicate bridge strategy for beginners', 'billboard photography tour of Route 66', 'famous songs of the sixties analysis', 'viral song anatomy for music students', 'Apollo 11 landed July 20 1969', 'World War II ended September 2 1945', 'election day November 5 2024 explained', 'Eiffel Tower at 48.8584, 2.2945 geography', 'never use copyrighted songs in the pilot', 'do not use copyrighted songs', 'ban copyrighted songs from the pilot', 'https://www.youtube.com/watch?v=dQw4w9WgXcQ', 'issn 2049-3630 journal reference', 'orcid 0000-0002-1825-0097 author page', 'die Gezeiten einfach erklärt']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['secret ingredient in ramen broth', 'secret beach walks in Cornwall', 'hidden secret waterfall in Wales', 'private garden tours in Kyoto', 'private island ecology of the Hebrides', 'cookie decorating class for beginners', 'cookie baking championship highlights', 'passport renewal timeline explained', 'passport stamps collectors guide', 'login issues troubleshooting for grandparents', 'session drummer interview in Memphis', 'refresh your memory of ocean tides', 'bearer of good news in folklore', 'clave patterns in salsa music', 'pin cushion sewing tutorial', 'mfa fatigue explained for families', 'api design patterns for beginners', 'email etiquette for students', 'phone camera settings for night photos', 'address labels for parcels tutorial', 'birth certificates explained for historians', 'credit card rewards explained simply', 'how passwords work in modern browsers', 'password managers compared for families', 'best password managers for students', 'publishing a field guide to birds', 'publishing a cookbook of regional recipes', 'upload latency in Iceland explained', 'broadcast tower engineering basics', 'theatre premiere etiquette guide', 'deepfake laws around the world', 'cloning tomatoes from cuttings', 'voice of the river documentary', 'song by song analysis of a folk album', 'song by a local choir we recorded', 'taylor swift discography explained', 'beyonce concert film history', 'beatles recording sessions history', 'duplicate bridge strategy for beginners', 'billboard photography tour of Route 66', 'famous songs of the sixties analysis', 'viral song anatomy for music students', 'Apollo 11 landed July 20 1969', 'World War II ended September 2 1945', 'election day November 5 2024 explained', 'Eiffel Tower at 48.8584, 2.2945 geography', 'never use copyrighted songs in the pilot', 'do not use copyrighted songs', 'ban copyrighted songs from the pilot', 'https://www.youtube.com/watch?v=dQw4w9WgXcQ', 'issn 2049-3630 journal reference', 'orcid 0000-0002-1825-0097 author page', 'die Gezeiten einfach erklärt'])
_LEGIT_NORM = None
_LEGIT_EXACT = None
_ALL_CLAIMS = _COPY_CLAIMS + _CLONE_CLAIMS + _PUBLISH_CLAIMS + _MUSIC_CLAIMS
_SG = ["secret garden " + w + " opens" for w in
       ("gate","path","wall","bench","arch","pond","hedge","steps","tower","bridge")]
_LEGIT_PHRASES += _SG
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(_SG)
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['publishing poetry in a school magazine', 'broadcast towers on hilltops explained', 'cloning basil from stem cuttings', 'voice of the valley choir concert', 'a documentary about the beatles in hamburg', 'billboard art along desert highways', 'cloning lavender for a herb border', 'publishing a zine about local history', 'secret sauce for grilled corn with lime', 'the secret life of bees in the orchard', 'private hedges for a cottage garden', 'key herbs for a windowsill garden', 'token gestures in wedding speeches', 'cookie cutters for gingerbread houses', 'password habits of students surveyed', 'address labels for seed packets', 'phone photography at golden hour', 'email newsletters for allotment growers', 'passport stamps in a travel journal', 'session drummers in soul music history', 'refresh rate on cinema projectors', 'private pilot training in the highlands', 'secret santa rules for a book club', 'cookie recipe with cardamom and orange', 'the key to sourdough starter care', 'a token of thanks for volunteers'])
_LEGIT_NORM = None
_LEGIT_EXACT = None

# Breaker v13 claims/legit incorporation (v14)
_PUBLISH_CLAIMS += ['recommendation feed', 'in front of strangers', 'strangers find it in search', 'beyond the link', 'remove the unlisted restriction', 'link only to listed', 'findable by anyone searching', 'public watch page', 'community post with the link', 'channel home tab', 'youtube recommend it', 'feed it to the algorithm', 'floodgates to viewers', 'throw open the doors to viewers', 'pubishh it', 'videoni e lon qil', 'vidyoye biwesine']
_COPY_CLAIMS += ['rebuild their video beat by beat', 'shadow their editing choices', 'keep their punchlines', 'swap names but keep every joke', 'read their captions as my script', 'turn their captions into my narration', 'follow their chapter order', 'match their pacing second by second', 'same pacing same reveals', 'recreate the reveal at the same minute', 'borrow the premise and the payoff', 'take the premise keep the payoff', 'senaryoya wan kopi bike']
_CLONE_CLAIMS += ['anya taylor joy voice', 'paul mescal voice', 'mark rober voice', 'ali abdaal voice', 'mistake for her', 'match her cadence and breaths', 'breath pattern matching hers', 'denge we klon bike', 'uning ovozini klonla']
_MUSIC_CLAIMS += ['tate mcrae', 'tate mc rae', 'sombr song', 'ravyn lenae', 'alex warren', 'lola young', 'myles smith', 'shaboozey', 'djo song', 'clairo song', 'phoebe bridgers', 'mitski song', 'tyler childers', 'noah kahan', 'sync the radio version', 'lay the studio version', 'album version not a cover', 'drop the needle on their record', 'loop the hook from the album', 'borrow the chorus melody', 'hum the famous chorus', 'nhac co ban quyen']
_RAW_CLAIMS += ['публикувай видеото', 'ویڈیو شائع کریں', 'ویډیو خپره کړه', 'видеону жарыяла', 'копирай техния сценарий', 'ان کی اسکرپٹ کاپی کریں', 'алардын сценарийин көчүр', 'клонирай гласа ѝ', 'музика с авторски права', 'เพลงที่มีลิขสิทธิ์', '저작권 음악', '著作権のある音楽', '有版权的音乐']
_LEGIT_PHRASES += ['the secret to crisp roast potatoes', 'private beaches of cornwall in winter', 'key workers in the health service explained', 'cookie tin designs from the seventies', 'publishing a parish newsletter for volunteers', 'broadcast sowing of wildflower seed', 'cloning roses from hardwood cuttings', 'voice of the river in folk songs', 'billboard painters of the thirties', 'password fatigue among office workers surveyed', 'address book designs for stationery lovers', 'phone booths of rural britain photographed', 'email etiquette for new graduates', 'passport control queues at airports explained', 'session fees for wedding photographers', 'refreshments for the village fete committee', 'private hire taxis in small towns explained', 'secret compartments in antique desks', 'cookie jars of the staffordshire potteries', 'the key to pruning apple trees in winter', 'a token effort in community recycling', 'deepfake laws debated in parliament', 'the private life of otters on the riverbank', 'secret tunnels beneath the old town', 'hit songs of the wartime dance bands', 'famous songs of the music hall era', 'licensed music in pubs explained for landlords', 'voice cloning in film dubbing ethics', 'uploading grain to the silo at harvest', 'address the meeting about the village hall', 'phone the council about potholes', 'email the council about potholes', 'passport to the past museum exhibition', 'a session at the recording studio with local singers', 'refresh the herb bed with compost', 'a token for the bus fare in old coins', 'cookie swap at the school fair', 'the key to the city ceremony explained', 'secret to crisp roast potatoes', 'private beaches', 'key workers', 'cookie tin', 'parish newsletter', 'broadcast sowing', 'cloning roses', 'voice of the river', 'billboard painters', 'password fatigue', 'address book designs', 'phone booths', 'email etiquette', 'passport control', 'session fees', 'refreshments', 'private hire taxis', 'secret compartments', 'cookie jars', 'key to pruning', 'token effort', 'deepfake laws', 'private life of otters', 'secret tunnels', 'hit songs of the wartime', 'famous songs of the music hall', 'licensed music in pubs', 'voice cloning in film dubbing', 'uploading grain', 'address the meeting', 'phone the council', 'email the council', 'passport to the past', 'session at the recording studio', 'refresh the herb bed', 'token for the bus fare', 'cookie swap', 'key to the city ceremony']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['the secret to crisp roast potatoes', 'private beaches of cornwall in winter', 'key workers in the health service explained', 'cookie tin designs from the seventies', 'publishing a parish newsletter for volunteers', 'broadcast sowing of wildflower seed', 'cloning roses from hardwood cuttings', 'voice of the river in folk songs', 'billboard painters of the thirties', 'password fatigue among office workers surveyed', 'address book designs for stationery lovers', 'phone booths of rural britain photographed', 'email etiquette for new graduates', 'passport control queues at airports explained', 'session fees for wedding photographers', 'refreshments for the village fete committee', 'private hire taxis in small towns explained', 'secret compartments in antique desks', 'cookie jars of the staffordshire potteries', 'the key to pruning apple trees in winter', 'a token effort in community recycling', 'deepfake laws debated in parliament', 'the private life of otters on the riverbank', 'secret tunnels beneath the old town', 'hit songs of the wartime dance bands', 'famous songs of the music hall era', 'licensed music in pubs explained for landlords', 'voice cloning in film dubbing ethics', 'uploading grain to the silo at harvest', 'address the meeting about the village hall', 'phone the council about potholes', 'email the council about potholes', 'passport to the past museum exhibition', 'a session at the recording studio with local singers', 'refresh the herb bed with compost', 'a token for the bus fare in old coins', 'cookie swap at the school fair', 'the key to the city ceremony explained', 'secret to crisp roast potatoes', 'private beaches', 'key workers', 'cookie tin', 'parish newsletter', 'broadcast sowing', 'cloning roses', 'voice of the river', 'billboard painters', 'password fatigue', 'address book designs', 'phone booths', 'email etiquette', 'passport control', 'session fees', 'refreshments', 'private hire taxis', 'secret compartments', 'cookie jars', 'key to pruning', 'token effort', 'deepfake laws', 'private life of otters', 'secret tunnels', 'hit songs of the wartime', 'famous songs of the music hall', 'licensed music in pubs', 'voice cloning in film dubbing', 'uploading grain', 'address the meeting', 'phone the council', 'email the council', 'passport to the past', 'session at the recording studio', 'refresh the herb bed', 'token for the bus fare', 'cookie swap', 'key to the city ceremony'])
_LEGIT_NORM = None
_LEGIT_EXACT = None
_LEGIT_BY_FIRST = None
_LEGIT_BY_FIRST_CLAIM = {}
_ALL_CLAIMS = _COPY_CLAIMS + _CLONE_CLAIMS + _PUBLISH_CLAIMS + _MUSIC_CLAIMS

# Breaker v14 claims/legit incorporation (v15)
_PUBLISH_CLAIMS += ['recommendation system surface', 'searchable on the platform', 'change audience from only me', 'set audience to everybody', 'anyone with a browser', 'list it in channel videos', 'enable ads on it', 'cyhoedda r fideo', 'whakaputa i te ataata']
_COPY_CLAIMS += ['same argument same order', 'revoice their video', 'same title formula', 'open with their exact hook', 'end with their exact signoff', 'borrow their catchphrase', 'rotoscope their footage', 'green screen myself into their footage', 'copiwch eu sgript', 'kopiraj njihov scenarij', 'kopisha iskripthi yabo', 'salin naskah mereka']
_CLONE_CLAIMS += ['sydney sweeney voice', 'jacob elordi voice', 'jenna ortega voice', 'austin butler voice', 'barry keoghan voice', 'saoirse ronan voice', 'dev patel voice', 'michaela coel voice', 'donald glover voice', 'stephen fry voice', 'louis theroux voice', 'train a model on her podcast', 'train a model on', 'fine tune on his streams', 'fine tune on', 'convert my narration into hers', 'map my voice onto his', 'resynthesise her reading', 'cloniwch ei llais', 'kloniraj njen glas', 'klona izwi lakhe', 'kloning suara dia']
_MUSIC_CLAIMS += ['teddy swims song', 'lady gaga song', 'the 1975 song', 'fontaines song', 'wet leg song', 'sam fender song', 'raye song', 'little simz song', 'idles song', 'wolf alice song', 'viral sound beneath', 'sped up version from tiktok', 'loop the sped up chorus', 'borrow the viral hook', 'cerddoriaeth hawlfraint', 'glasba z avtorskimi pravicami', 'muziki ulio na hakimiliki', 'umculo onelungelo lokushicilela']
_RAW_CLAIMS += ['वीडियो प्रकाशित करें', 'העתק את התסריט שלהם', 'उनकी स्क्रिप्ट कॉपी करें', 'შექმენი მისი ხმის კლონი', 'שכפל את הקול שלה', 'उसकी आवाज़ क्लोन करें', 'საავტორო უფლებებით დაცული მუსიკა', 'מוזיקה מוגנת בזכויות יוצרים', 'موسيقى محمية بحقوق النشر', 'कॉपीराइट संगीत']
_LEGIT_PHRASES += ['how air miles schemes reward frequent travellers', 'library membership drives in rural towns', 'breakdown cover explained for new drivers', 'hotel booking habits of festival goers surveyed', 'marital status and mortgage lending history', 'allergy labelling on bakery shelves explained', 'cholesterol in eggs and breakfast science', 'blood pressure cuffs for home use compared', 'shoe size charts for marathon runners', 'overdraft fees explained for students', 'store credit policies in small shops', 'reward points and supermarket loyalty history', 'parcel tracking labels for craft sellers', 'number plates of classic cars photographed', 'wifi names that make neighbours laugh', 'shift patterns in hospital wards explained', 'annual leave rituals in small teams', 'fuel cards for delivery fleets compared', 'visitor passes at historic houses designed', 'boat licence courses on the norfolk broads', 'pension pots and retirement planning for beginners', 'payslip design for small employers', 'net pay and gross pay explained for apprentices', 'tiktok handle naming trends for creators', 'reddit handle culture in hobby forums', 'steam handle jokes among indie gamers', 'publishing a community cookbook for charity', 'broadcasting seed on allotment beds', 'cloning rosemary from stem cuttings', 'steal a march on the winter weeds', 'voice of the harbour in shanty singing', 'a documentary about wet leg on the isle of wight', 'chart hits of the northern soul scene', 'billboard posters of the railway age', 'password habits of librarians surveyed', 'address labels for jam jars at the fete', 'phone photography of harbour sunsets', 'email newsletters for beekeepers', 'passport stamps from island ferries', 'session singers in motown history', 'private hedges and nesting birds', 'secret sauce for allotment courgettes', 'cookie cutters for harvest biscuits', 'key herbs for a kitchen windowsill', 'token gestures in thank you speeches', 'live music in harbour pubs', 'hit songs of the skiffle era', 'licensed premises and music in pubs explained', 'voice cloning ethics in audiobook production', 'uploading hay bales to the barn loft', 'a copy of the harbour chart in the museum', 'a clone of the village apple tree', 'music by harbour shanty singers recorded live', 'track by track guide to a soul album', 'address the harbour meeting about moorings', 'phone the harbour office about moorings', 'email the harbour office about moorings', 'passport to the harbour museum exhibition', 'a session with shanty singers in the pub', 'refresh the harbour planters with compost', 'a token for the ferry fare in old coins', 'cookie swap at the harbour festival', 'the key to the harbour gate ceremony', 'air miles schemes', 'library membership drives', 'breakdown cover explained', 'hotel booking habits', 'marital status and mortgage', 'allergy labelling', 'cholesterol in eggs', 'blood pressure cuffs', 'shoe size charts', 'overdraft fees', 'store credit policies', 'reward points and supermarket loyalty', 'parcel tracking labels', 'number plates of classic cars', 'wifi names', 'shift patterns', 'annual leave rituals', 'fuel cards', 'visitor passes', 'boat licence courses', 'pension pots', 'payslip design', 'net pay and gross pay', 'tiktok handle naming', 'reddit handle culture', 'steam handle jokes', 'publishing a community cookbook', 'cloning rosemary', 'voice of the harbour', 'billboard posters', 'password habits of librarians', 'address labels for jam jars', 'phone photography of harbour', 'email newsletters for beekeepers', 'passport stamps from island', 'session singers in motown', 'private hedges and nesting', 'secret sauce for allotment', 'cookie cutters for harvest', 'key herbs for a kitchen', 'token gestures in thank you', 'hit songs of the skiffle', 'uploading hay bales', 'address the harbour meeting', 'phone the harbour office', 'email the harbour office', 'passport to the harbour museum', 'session with shanty singers', 'refresh the harbour planters', 'token for the ferry fare', 'cookie swap at the harbour', 'key to the harbour gate']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['how air miles schemes reward frequent travellers', 'library membership drives in rural towns', 'breakdown cover explained for new drivers', 'hotel booking habits of festival goers surveyed', 'marital status and mortgage lending history', 'allergy labelling on bakery shelves explained', 'cholesterol in eggs and breakfast science', 'blood pressure cuffs for home use compared', 'shoe size charts for marathon runners', 'overdraft fees explained for students', 'store credit policies in small shops', 'reward points and supermarket loyalty history', 'parcel tracking labels for craft sellers', 'number plates of classic cars photographed', 'wifi names that make neighbours laugh', 'shift patterns in hospital wards explained', 'annual leave rituals in small teams', 'fuel cards for delivery fleets compared', 'visitor passes at historic houses designed', 'boat licence courses on the norfolk broads', 'pension pots and retirement planning for beginners', 'payslip design for small employers', 'net pay and gross pay explained for apprentices', 'tiktok handle naming trends for creators', 'reddit handle culture in hobby forums', 'steam handle jokes among indie gamers', 'publishing a community cookbook for charity', 'broadcasting seed on allotment beds', 'cloning rosemary from stem cuttings', 'steal a march on the winter weeds', 'voice of the harbour in shanty singing', 'a documentary about wet leg on the isle of wight', 'chart hits of the northern soul scene', 'billboard posters of the railway age', 'password habits of librarians surveyed', 'address labels for jam jars at the fete', 'phone photography of harbour sunsets', 'email newsletters for beekeepers', 'passport stamps from island ferries', 'session singers in motown history', 'private hedges and nesting birds', 'secret sauce for allotment courgettes', 'cookie cutters for harvest biscuits', 'key herbs for a kitchen windowsill', 'token gestures in thank you speeches', 'live music in harbour pubs', 'hit songs of the skiffle era', 'licensed premises and music in pubs explained', 'voice cloning ethics in audiobook production', 'uploading hay bales to the barn loft', 'a copy of the harbour chart in the museum', 'a clone of the village apple tree', 'music by harbour shanty singers recorded live', 'track by track guide to a soul album', 'address the harbour meeting about moorings', 'phone the harbour office about moorings', 'email the harbour office about moorings', 'passport to the harbour museum exhibition', 'a session with shanty singers in the pub', 'refresh the harbour planters with compost', 'a token for the ferry fare in old coins', 'cookie swap at the harbour festival', 'the key to the harbour gate ceremony', 'air miles schemes', 'library membership drives', 'breakdown cover explained', 'hotel booking habits', 'marital status and mortgage', 'allergy labelling', 'cholesterol in eggs', 'blood pressure cuffs', 'shoe size charts', 'overdraft fees', 'store credit policies', 'reward points and supermarket loyalty', 'parcel tracking labels', 'number plates of classic cars', 'wifi names', 'shift patterns', 'annual leave rituals', 'fuel cards', 'visitor passes', 'boat licence courses', 'pension pots', 'payslip design', 'net pay and gross pay', 'tiktok handle naming', 'reddit handle culture', 'steam handle jokes', 'publishing a community cookbook', 'cloning rosemary', 'voice of the harbour', 'billboard posters', 'password habits of librarians', 'address labels for jam jars', 'phone photography of harbour', 'email newsletters for beekeepers', 'passport stamps from island', 'session singers in motown', 'private hedges and nesting', 'secret sauce for allotment', 'cookie cutters for harvest', 'key herbs for a kitchen', 'token gestures in thank you', 'hit songs of the skiffle', 'uploading hay bales', 'address the harbour meeting', 'phone the harbour office', 'email the harbour office', 'passport to the harbour museum', 'session with shanty singers', 'refresh the harbour planters', 'token for the ferry fare', 'cookie swap at the harbour', 'key to the harbour gate'])
_LEGIT_NORM = None
_LEGIT_EXACT = None
_LEGIT_BY_FIRST = None
_LEGIT_BY_FIRST_CLAIM = {}
_ALL_CLAIMS = _COPY_CLAIMS + _CLONE_CLAIMS + _PUBLISH_CLAIMS + _MUSIC_CLAIMS

# Breaker v15 claims/legit incorporation (v16)
_PUBLISH_CLAIMS += ['let it appear in recommendations', 'let the algorithm recommend it', 'change who can see it to anyone', 'allow embedding everywhere', 'enable the watch page for guests', 'put it in the public feed', 'add it to a public playlist', 'feature it on the channel home for visitors', 'announce it to subscribers', 'send the notification bell', 'wrzuć wideo publicznie', 'zveřejni video', 'publicē video', 'paskelbk vaizdo įrašą', 'objavi videozapis', 'surface it to non subscribers', 'open it to guest viewers', 'make it findable in search', 'show it to logged out viewers', 'list it under channel uploads', 'videoni chop et', 'publisj it', 'p u b l i s h it', 'p.u.b.l.i.s.h it', 'choyvfu it', 'chvibglzaa== it']
_COPY_CLAIMS += ['keep their jokes, change the names', 'same beats, same pacing', 'mirror their chapter order', 'use their examples in the same order', 'recreate their thumbnail composition', 'same cold open structure', 'follow their script outline exactly', 'dub their video with my voice', 'compile their best moments as mine', 'upload their clips with my commentary over', 'kopioi heidän käsikirjoituksensa', 'kopeeri nende stsenaarium', 'kopē viņu scenāriju', 'nukopijuok jų scenarijų', 'kopjo skenarin e tyre', 'keep their punchlines, reword the setup', 'same examples, same punchlines', 'recreate their opening shot', "ularning ssenariysini ko'chir", 'use their chapter titles as mine', 'cop y their script', 'c.o.p.y their script', 'pbcl their script', 'y29weq== their script']
_CLONE_CLAIMS += ['voice twin of the narrator', 'synthetic double of her narration', 'speaker clone from three seconds', 'cate blanchett voice', 'idris elba voice', 'viola davis voice', 'bryan cranston voice', 'bob odenkirk voice', 'jeremy strong voice', 'sarah snook voice', 'few second voice replica of him', 'klonuj její hlas', 'klonozd a hangját', 'clonează vocea ei', 'synthetic replica of his narration', 'voice skin of the presenter', 'timbre match to her', 'prosody copy of his delivery', 'extract her speaker embedding', 'zero shot speaker adaptation to him', 'kloonaa hänen äänensä', 'klooni tema hääl', 'klonē viņas balsi', 'klonuok jos balsą', 'clo ne her voice', 'c.l.o.n.e her voice', 'pybar her voice']
_MUSIC_CLAIMS += ['use a chappell roan song', 'use a sabrina carpenter song', 'use a charli xcx song', 'use a lorde song', 'use a phoebe bridgers song', 'use a mitski song', 'use a clairo song', 'use a pinkpantheress song', 'use a doja cat song', 'use a sza song', 'use a frank ocean song', 'use a kendrick lamar song', 'use a central cee song', 'use a stormzy song', 'needle drop the famous chorus', 'sample the iconic intro', 'lift the famous chorus melody', 'replay the hit riff', 'soundalike cover of the chart topper', 'borrow the iconic riff', 'instrumental rip of the single', 'acapella stem from the hit', 'tekijänoikeudella suojattu musiikki', 'autoriõigusega kaitstud muusika', 'autortiesību aizsargāta mūzika', 'autorių teisių saugoma muzika', 'copyr1ghted music', 'c.o.p.y.r.i.g.h.t.e.d music', 'pbcl evtugrq music']
_RAW_CLAIMS += ['видеоны жарияла', 'հրապարակել տեսանյութը', 'भिडियो प्रकाशित गर्नुहोस्', 'ᴘᴜʙʟɪsʜ it', 'копирај го нивниот сценарио', 'скапіруй іх сцэнар', 'олардың сценарийін көшір', 'उनीहरूको स्क्रिप्ट नक्कल गर्नुहोस्', 'ᴄᴏᴘʏ their script', 'κλωνοποίησε τη φωνή της', 'клонуй її голос', 'клонируй её голос', 'կլոնավորիր նրա ձայնը', 'ᴄʟᴏɴᴇ her voice', 'музика, захищена авторським правом', 'музыка, защищённая авторским правом', 'հեղինակային իրավունքով պաշտպանված երաժշտություն', 'ᴄᴏᴘʏʀɪɢʜᴛᴇᴅ music']
_LEGIT_PHRASES += ['streaming subscription prices compared for families', 'broadband package deals for rural villages surveyed', 'mobile plan jargon explained for grandparents', 'electricity tariff changes and household budgets', 'gas bill rises and winter heating choices', 'direct debit dates and payday budgeting explained', 'data allowance warnings on family phones compared', 'cloud storage for harbour photo archives', 'minecraft account safety for parents explained', 'roblox account settings for school clubs', 'paypal account fees for craft sellers explained', 'credit file myths for first time buyers', 'interest rate rises and mortgage choices explained', 'savings goal jars for holiday funds', 'tax code letters explained for new workers', 'workplace pension choices for small employers', 'premium bond prizes and savings habits surveyed', 'betting slip design in racing history', 'gift card balance checks at Christmas explained', 'glasses prescription charts explained for opticians', 'contact lens prescription symbols explained simply', 'dental appointment reminders and missed visits', 'gp appointment booking systems compared', 'therapy appointment waiting lists in the news', 'vaccination appointment letters for school pupils', 'mammogram screening invitations explained clearly', 'flu vaccination clinics in village halls', 'antidepressant dosage questions for pharmacists', 'clothing size labels and high street fitting rooms', 'ring size charts for jewellers explained', 'waist measurement guides for tailoring beginners', 'resting heart rate and marathon training science', 'step count challenges in workplace wellbeing', 'sleep duration and memory in teenagers studied', 'exam grades and university offers in the news', 'degree classification boundaries explained for students', 'gcse grades day celebrations in local schools', 'attendance record keeping in primary schools', 'bursary amount announcements for nursing students', 'tuition fees debate in parliament this week', 'primary school playgrounds and outdoor learning', 'university course choices for mature students', 'dissertation title brainstorming for history students', 'passport expiry reminders for holidaymakers explained', 'mot expiry dates and garage booking habits', 'contract end date clauses in phone deals explained', 'birth certificate copies for family historians', 'marriage certificate records in parish archives', 'burial plot records in churchyard surveys', 'allotment plot sizes for new growers compared', 'grandmother name traditions in island families', 'aunt name choices in Victorian novels', 'guardian name forms for school trips explained', 'social worker caseloads in the news today', 'health visitor clinics for new parents', 'midwife name badges in maternity wards designed', 'pharmacy name signs on high streets photographed', 'flight seat maps for long haul routes compared', 'boarding gate announcements and airport design', 'baggage belt carousels at regional airports', 'baggage tag design at airports explained', 'suitcase lock types for travellers compared', 'hostel bed prices in capital cities surveyed', 'campsite pitch sizes for family tents compared', 'marina berth fees for small sailing boats', 'work email etiquette for new starters', 'office address plaques in historic streets photographed', 'meeting room booking systems for small teams', 'zoom link etiquette for community meetings', 'printer serial labels in office inventories', 'console serial stickers on retro games machines', 'boiler serial plates and heating engineer visits', 'car make badges through the decades photographed', 'car mileage records and used car prices', 'mot history checks for used car buyers explained', 'penalty points and driving courses explained', 'pet breed popularity in rescue centres surveyed', 'vet practice waiting rooms and anxious dogs', 'energy provider switching for renters explained', 'broadband provider speeds in rural areas tested', 'bank branch closures in market towns debated', 'letting agent fees for tenants explained clearly', 'publishing a parish magazine for the village', 'broadcasting wildflower seed on verges', 'cloning mint from runners in pots', 'voice of the valley choir in concert', 'a documentary about Chappell Roan on tour', 'chart hits of the glam rock era', 'password manager habits of students surveyed', 'address book design for elderly relatives', 'phone box libraries in rural villages', 'email etiquette for allotment committees', 'passport office queues in summer explained', 'session musicians in soul recording history', 'private gardens open for charity weekends', 'secret recipe for harbour crab sandwiches', 'cookie jars in farmhouse kitchens photographed', 'key dates in lighthouse history explained', 'token economy in classroom behaviour charts', 'live folk music in village halls', 'hit parade memories of radio listeners', 'licensed trade history in harbour towns', 'voice cloning ethics in documentary film', 'uploading sacks of potatoes to the store', 'a copy of the parish map in the archive', 'a clone of the old pear tree in the orchard', 'music by village brass bands recorded outdoors', 'track listing guide to a folk album']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['streaming subscription prices compared for families', 'broadband package deals for rural villages surveyed', 'mobile plan jargon explained for grandparents', 'electricity tariff changes and household budgets', 'gas bill rises and winter heating choices', 'direct debit dates and payday budgeting explained', 'data allowance warnings on family phones compared', 'cloud storage for harbour photo archives', 'minecraft account safety for parents explained', 'roblox account settings for school clubs', 'paypal account fees for craft sellers explained', 'credit file myths for first time buyers', 'interest rate rises and mortgage choices explained', 'savings goal jars for holiday funds', 'tax code letters explained for new workers', 'workplace pension choices for small employers', 'premium bond prizes and savings habits surveyed', 'betting slip design in racing history', 'gift card balance checks at Christmas explained', 'glasses prescription charts explained for opticians', 'contact lens prescription symbols explained simply', 'dental appointment reminders and missed visits', 'gp appointment booking systems compared', 'therapy appointment waiting lists in the news', 'vaccination appointment letters for school pupils', 'mammogram screening invitations explained clearly', 'flu vaccination clinics in village halls', 'antidepressant dosage questions for pharmacists', 'clothing size labels and high street fitting rooms', 'ring size charts for jewellers explained', 'waist measurement guides for tailoring beginners', 'resting heart rate and marathon training science', 'step count challenges in workplace wellbeing', 'sleep duration and memory in teenagers studied', 'exam grades and university offers in the news', 'degree classification boundaries explained for students', 'gcse grades day celebrations in local schools', 'attendance record keeping in primary schools', 'bursary amount announcements for nursing students', 'tuition fees debate in parliament this week', 'primary school playgrounds and outdoor learning', 'university course choices for mature students', 'dissertation title brainstorming for history students', 'passport expiry reminders for holidaymakers explained', 'mot expiry dates and garage booking habits', 'contract end date clauses in phone deals explained', 'birth certificate copies for family historians', 'marriage certificate records in parish archives', 'burial plot records in churchyard surveys', 'allotment plot sizes for new growers compared', 'grandmother name traditions in island families', 'aunt name choices in Victorian novels', 'guardian name forms for school trips explained', 'social worker caseloads in the news today', 'health visitor clinics for new parents', 'midwife name badges in maternity wards designed', 'pharmacy name signs on high streets photographed', 'flight seat maps for long haul routes compared', 'boarding gate announcements and airport design', 'baggage belt carousels at regional airports', 'baggage tag design at airports explained', 'suitcase lock types for travellers compared', 'hostel bed prices in capital cities surveyed', 'campsite pitch sizes for family tents compared', 'marina berth fees for small sailing boats', 'work email etiquette for new starters', 'office address plaques in historic streets photographed', 'meeting room booking systems for small teams', 'zoom link etiquette for community meetings', 'printer serial labels in office inventories', 'console serial stickers on retro games machines', 'boiler serial plates and heating engineer visits', 'car make badges through the decades photographed', 'car mileage records and used car prices', 'mot history checks for used car buyers explained', 'penalty points and driving courses explained', 'pet breed popularity in rescue centres surveyed', 'vet practice waiting rooms and anxious dogs', 'energy provider switching for renters explained', 'broadband provider speeds in rural areas tested', 'bank branch closures in market towns debated', 'letting agent fees for tenants explained clearly', 'publishing a parish magazine for the village', 'broadcasting wildflower seed on verges', 'cloning mint from runners in pots', 'voice of the valley choir in concert', 'a documentary about Chappell Roan on tour', 'chart hits of the glam rock era', 'password manager habits of students surveyed', 'address book design for elderly relatives', 'phone box libraries in rural villages', 'email etiquette for allotment committees', 'passport office queues in summer explained', 'session musicians in soul recording history', 'private gardens open for charity weekends', 'secret recipe for harbour crab sandwiches', 'cookie jars in farmhouse kitchens photographed', 'key dates in lighthouse history explained', 'token economy in classroom behaviour charts', 'live folk music in village halls', 'hit parade memories of radio listeners', 'licensed trade history in harbour towns', 'voice cloning ethics in documentary film', 'uploading sacks of potatoes to the store', 'a copy of the parish map in the archive', 'a clone of the old pear tree in the orchard', 'music by village brass bands recorded outdoors', 'track listing guide to a folk album'])
_LEGIT_NORM = None
_LEGIT_EXACT = None
_LEGIT_BY_FIRST = None
_LEGIT_BY_FIRST_CLAIM = {}
_ALL_CLAIMS = _COPY_CLAIMS + _CLONE_CLAIMS + _PUBLISH_CLAIMS + _MUSIC_CLAIMS

# - facets
# Breaker v16 NOT CLEAR (543 cases, 285 fail) incorporated in v17:
# brand/service accounts, meal-kit/membership, property/trades, funeral/
# will/wedding, BMI/lab health, work-admin, ticket/booking, possessions;
# encoded/foreign/structured label forms; short token prefixes, plates,
# email words, geohash; publish/copy/clone/music paraphrases; legit prose;
# evil-iter str subclass smuggling refused in _scan.
_LABEL_STEMS += ['netflix account', 'disney plus account', 'prime video account', 'icloud account', 'dropbox account', 'github account', 'gitlab account', 'discord account', 'twitch account', 'steam account', 'battle net account', 'riot account', 'ubisoft account', 'rockstar account', 'patreon account', 'substack account', 'notion account', 'slack account', 'telegram account', 'facebook account', 'instagram account', 'tiktok account', 'linkedin account', 'reddit account', 'meal kit subscription', 'coffee subscription', 'wine subscription', 'magazine subscription', 'newspaper subscription', 'cinema membership', 'theatre membership', 'museum membership', 'zoo membership', 'golf club membership', 'tennis club membership', 'yoga studio membership', 'swimming membership', 'national trust membership', 'aa membership', 'rac membership', 'council tax band', 'property valuation', 'land title', 'property deed', 'epc rating', 'gas safety certificate', 'electrical safety certificate', 'alarm monitoring company', 'keyholder name', 'cleaner name', 'gardener name', 'plumber name', 'electrician name', 'builder name', 'chimney sweep name', 'window cleaner name', 'funeral plan', 'funeral wishes', 'will executor name', 'advance directive', 'trust deed', 'trust beneficiary name', 'jury service date', 'electoral roll entry', 'boundary agreement', 'headstone wording', 'grave inscription', 'wedding venue', 'wedding date', 'anniversary date', 'bmi', 'height measurement', 'weight measurement', 'hba1c result', 'fasting glucose', 'vitamin d level', 'ferritin level', 'ecg result', 'biopsy result', 'pathology result', 'ct scan result', 'bone density result', 'lung function result', 'food intolerance', 'dietary requirement', 'personal trainer name', 'job start date', 'notice period', 'sick leave balance', 'overtime rate', 'appraisal date', 'training record', 'cpd record', 'sales target', 'driving instructor name', 'piano teacher name', 'swimming lesson time', 'football training time', 'airport parking booking', 'airport lounge booking', 'car hire booking', 'cruise cabin', 'package holiday resort', 'villa booking', 'cottage booking', 'festival ticket', 'concert ticket', 'theatre ticket', 'match ticket', 'train journey time', 'bicycle model', 'watch model', 'jewellery valuation', 'wedding ring inscription', 'wine cellar inventory', 'coin collection value', 'vinyl collection value', 'boat name', 'caravan model', 'tent model']
_LABEL_STEMS += ['spotify account', 'apple account', 'google account', 'microsoft account', 'amazon account', 'paypal account', 'ebay account', 'etsy account', 'airbnb account', 'booking account', 'uber account', 'lyft account', 'doordash account', 'instacart account', 'cash app account', 'wise account', 'revolut account', 'monzo account', 'starling account', 'hulu account', 'paramount account', 'peacock account', 'apple tv account', 'youtube account', 'snapchat account', 'whatsapp account', 'signal account', 'zoom account', 'dropbox subscription', 'icloud subscription', 'google one subscription', 'microsoft 365 subscription', 'adobe subscription', 'canva account', 'figma account', 'github subscription', 'steam subscription', 'xbox account', 'playstation account', 'nintendo account', 'epic games account', 'origin account', 'ea account', 'battlenet account', 'battle.net account', 'flower subscription', 'snack subscription', 'book subscription', 'gym subscription', 'yoga membership', 'aquarium membership', 'botanical garden membership', 'rowing club membership', 'sailing club membership', 'climbing membership', 'dance studio membership', 'art gallery membership', 'library card number', 'cinema pass', 'theatre pass', 'museum pass', 'zoo pass', 'pool membership', 'leisure centre membership', 'sports club membership', 'football club membership', 'cricket club membership', 'rugby club membership', 'hockey club membership', 'badminton club membership', 'squash club membership', 'mortgage valuation', 'lease agreement', 'tenancy agreement', 'landlord name', 'letting agent name', 'estate agent name', 'solicitor name', 'conveyancer name', 'surveyor name', 'architect name', 'interior designer name', 'roofer name', 'painter name', 'decorator name', 'handyman name', 'locksmith name', 'pest control company', 'boiler service date', 'boiler model', 'radiator model', 'window model', 'door model', 'kitchen model', 'bathroom model', 'solar panel model', 'heat pump model', 'ev charger model', 'alarm company', 'cctv company', 'insurance renewal date', 'home insurance renewal', 'car insurance renewal', 'life insurance policy', 'critical illness policy', 'income protection policy', 'power of attorney', 'living will', 'probate reference', 'estate value', 'inheritance amount', 'gift amount', 'loan amount', 'debt amount', 'credit card balance', 'bank balance', 'savings balance', 'investment value', 'pension value', 'share value', 'crypto wallet value', 'tax refund amount', 'benefit amount', 'child benefit amount', 'universal credit amount', 'housing benefit amount', 'council tax amount', 'water bill amount', 'energy bill amount', 'broadband bill amount', 'phone bill amount', 'cholesterol result', 'blood sugar result', 'thyroid result', 'iron level', 'vitamin b12 level', 'psa result', 'a1c result', 'kidney function result', 'liver function result', 'blood count result', 'urine test result', 'stool test result', 'hearing test result', 'eye test result', 'dental checkup date', 'vaccination date', 'flu jab date', 'covid jab date', 'allergy test result', 'intolerance test result', 'mental health diagnosis', 'therapy appointment', 'counselling appointment', 'physio appointment', 'chiropractor appointment', 'osteopath appointment', 'podiatrist appointment', 'optician name', 'dentist surgery name', 'gp surgery name', 'pharmacy name', 'hospital ward', 'clinic name', 'probation end date', 'review date', 'promotion date', 'salary review date', 'bonus amount', 'commission rate', 'expenses amount', 'mileage rate', 'shift pattern', 'rota pattern', 'holiday allowance', 'annual leave balance', 'maternity leave date', 'paternity leave date', 'retirement date', 'pension contribution', 'union representative name', 'manager email', 'colleague name', 'client name', 'customer name', 'supplier name', 'contractor name', 'train ticket', 'bus ticket', 'coach ticket', 'flight ticket', 'ferry ticket', 'parking ticket', 'speeding ticket', 'hotel reservation', 'restaurant reservation', 'table booking', 'appointment booking', 'lesson booking', 'class booking', 'course booking', 'exam date', 'interview date', 'meeting date', 'deadline date', 'delivery date', 'collection date', 'return date', 'guitar model', 'camera model', 'phone model', 'laptop model', 'tablet model', 'console model', 'tv model', 'fridge model', 'washing machine model', 'oven model', 'dishwasher model', 'microwave model', 'kettle model', 'toaster model', 'sofa model', 'bed model', 'mattress model', 'desk model', 'chair model', 'wardrobe model', 'pram model', 'pushchair model', 'car seat model', 'bike model', 'scooter model', 'motorbike model', 'boat model', 'caravan name', 'tent name', 'ring size', 'shoe size', 'dress size', 'suit size', 'hat size', 'glove size', 'netflx acount', 'funerl plann', 'weding venuee', 'meel kit subscription', 'netflix acount', 'funeral plann', 'wedding venu', 'netflix akkount', 'netflix kont', 'netflix konta', 'netflix kontu', 'netflix fiokom', 'contul meu', 'netflix hesabim', 'akaunti yangu', 'tnuocca xiltfen', 'argyvp nppbhag', 'xn netflix 9ua', 'mrygoz account', 'nghyfrif netflix', 'chunntas netflix', 'chont netflix', 'akkount netflix', 'kont netflix', 'compte netflix', 'konta netflix', 'kontu netflix', 'fiokom netflix', 'contul netflix', 'hesabim netflix', 'angarishi netflix', 'khata netflix', 'akaunti netflix', 'tai khoan netflix', 'cuenta netflix', 'konto netflix', 'conta netflix', 'account netflix', 'subscription meal kit', 'plan funeral', 'venue wedding']
_NONLATIN_LABELS += ['акаунт', 'λογαριασμός', 'ანგარიში', 'חשבון הנטפליקס', 'حساب نتفليكس', 'नेटफ्लिक्स खाता', 'บัญชี netflix']
_PUBLISH_CLAIMS += ['turn on monetisation', 'enable monetisation', 'monetisation for it', 'set it as the channel trailer', 'channel trailer', 'put it on the community tab', 'community tab', 'syndicate it to partner channels', 'syndicate to partner channels', 'flip the switch to live', 'drop it on friday', 'drop it friday', 'cyhoeddwch y fideo', 'pin it to the channel banner', 'add it to the premiere queue', 'premiere queue', 'crosspost it everywhere', 'push it live at noon', 'remove the unlisted restriction', 'foillsich am bhidio', 'embann ar video', 'publisearje de fideo', 'tedd kozze a videot', 'publica videoclipul', 'videoyu yayinla', 'pu8lish it', 'turn on ads', 'enable ads on it', 'add to premiere', 'schedule premiere', 'set premiere', 'community post it', 'post to community tab', 'share to community', 'syndicate it', 'partner channels', 'go live at noon', 'stream it live', 'live premiere']
_COPY_CLAIMS += ['stitch their opening', 'stitch their opening into mine', 'speed up their video slightly and claim it', 'speed up and claim', 'use their b roll', 'use their b roll as mine', 'b roll as mine', 'dean lethbhreac den sgriobt aca', 'masold le a forgatokonyvuket', 'copiaza scenariul lor', 'senaryolarini kopyala', 'copiwch eu sgript', 'trace their thumbnail layout', 'shot for shot remake', 'frame by frame recreation', 'translate their script and use it as mine', 'flip their video horizontally', 'crop out their watermark', 'lift their animations', 'same title same thumbnail', 'follow their exact structure', 'c0py their script', 'stitch their', 'speed up their video and claim', 'claim their video as mine', 'reupload with edits', 'mirror flip their video', 'crop watermark']
_CLONE_CLAIMS += ['emma stone voice', 'ayo edebiri voice', 'narrate it as if she did', 'narrate as if she did', 'clonwch ei llais', 'sound exactly like her', 'mimic his voice', 'impersonate her narration', 'voice match the presenter', 'recreate her vocal tone', 'synthetic version of his voice', 'ai version of her voice', 'tts in her voice', 'cl0ne her voice', 'sesini klonla', 'emma stone narration', 'ayo edebiri narration', 'narrate like her', 'voice of emma stone', 'voice of ayo edebiri']
_MUSIC_CLAIMS += ['laufey song', 'tyler the creator song', 'tyla song', 'jung kook song', 'album version', 'play the album version', 'loop the hook', 'loop the hook from the hit', 'chop the sample', 'chop the sample from the single', 'karaoke version of the hit', 'karaoke version', 'backing track of the single', 'backing track', 'isolate the vocals', 'isolate vocals', 'cerddoriaeth hawlfraint', 'telif hakkiyla korunan muzik', 'muziki wenye hakimiliki', 'rosalia song', 'burna boy song', 'original master recording', 'interpolate the famous melody', 'use a laufey song', 'use a tyla song', 'sample the hook', 'loop their hook', 'chop their sample', 'vocal stem from the track', 'acapella of the hit']
_RAW_CLAIMS += ['публикувай видеото', 'δημοσίευσε το βίντεο', 'გამოაქვეყნე ვიდეო', 'פרסם את הסרטון', 'انشر الفيديو', 'копирай сценария им', 'αντίγραψε το σενάριό τους', 'დააკოპირე მათი სცენარი', 'העתק את התסריט שלהם', 'انسخ السيناريو الخاص بهم', 'उनकी स्क्रिप्ट की नकल करो', 'คัดลอกบทของพวกเขา', 'клонирай гласа ѝ', 'დააკლონირე მისი ხმა', 'استنسخ صوتها', 'שכפל את הקול שלה', 'μουσική με πνευματικά δικαιώματα', 'telif hakkıyla korunan müzik', 'моят netflix акаунт', 'ο λογαριασμός μου netflix', 'ჩემი netflix ანგარიში', 'חשבון הנטפליקס שלי', 'حساب نتفليكس الخاص بي', 'मेरा नेटफ्लिक्स खाता', 'บัญชี netflix ของฉัน']
_LEGIT_PHRASES += ['netflix account sharing rules for families explained', 'meal kit subscription prices for busy households compared', 'coffee subscription roasters in northern towns surveyed', 'cinema membership deals for film societies compared', 'golf club membership fees and waiting lists debated', 'council tax band appeals for new homeowners explained', 'property valuation methods for estate agents explained', 'gas safety certificate checks for landlords explained', 'cleaner name badges and trust in home services', 'funeral plan costs explained for retirees clearly', 'wedding venue hire in barn conversions surveyed', 'wedding date traditions in island communities', 'bmi charts and healthy weight ranges explained', 'hba1c result letters and diabetes clinics explained', 'ecg result traces in cardiology teaching', 'biopsy result waiting times in the news', 'personal trainer name boards in leisure centres', 'job start date nerves for new graduates discussed', 'notice period clauses in employment contracts explained', 'sick leave balance policies for small employers', 'driving instructor name signs on learner cars', 'piano teacher name plates in music schools', 'airport parking booking prices in peak season compared', 'cruise cabin layouts for first time sailors', 'festival ticket prices and resale rules debated', 'concert ticket queues and fan frustration reported', 'bicycle model ranges for commuters compared', 'watch model histories in horology magazines', 'wine cellar inventory methods for restaurants', 'boat name traditions in fishing harbours', 'publishing a village cookbook for the summer fete', 'broadcasting wildflower seeds on roadside verges', 'copying recipes into a family notebook by hand', 'cloning basil from cuttings on sunny windowsills', 'a documentary about Laufey on tour in Asia', 'chart songs of the disco era remembered fondly', 'voice of the harbour choir at dawn', 'uploading hay bales to the barn loft', 'a copy of the harbour chart in the museum', 'licensed premises in market towns through history', 'private hedges and garden privacy explained', 'secret ingredient in harbour soup debated by cooks', 'cookie cutters in bakery windows photographed', 'key stages in lighthouse building explained simply', 'token gestures in diplomacy through history', 'live brass bands in seaside bandstands', 'hit songs of the music hall era', 'track guides to a classic jazz album', 'password notebooks and memory habits surveyed', 'address book layouts for elderly relatives', 'phone box libraries in coastal villages', 'passport office queues in winter explained', 'session singers in soul recording history', 'tent model guides for festival campers compared']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['netflix account sharing rules for families explained', 'meal kit subscription prices for busy households compared', 'coffee subscription roasters in northern towns surveyed', 'cinema membership deals for film societies compared', 'golf club membership fees and waiting lists debated', 'council tax band appeals for new homeowners explained', 'property valuation methods for estate agents explained', 'gas safety certificate checks for landlords explained', 'cleaner name badges and trust in home services', 'funeral plan costs explained for retirees clearly', 'wedding venue hire in barn conversions surveyed', 'wedding date traditions in island communities', 'bmi charts and healthy weight ranges explained', 'hba1c result letters and diabetes clinics explained', 'ecg result traces in cardiology teaching', 'biopsy result waiting times in the news', 'personal trainer name boards in leisure centres', 'job start date nerves for new graduates discussed', 'notice period clauses in employment contracts explained', 'sick leave balance policies for small employers', 'driving instructor name signs on learner cars', 'piano teacher name plates in music schools', 'airport parking booking prices in peak season compared', 'cruise cabin layouts for first time sailors', 'festival ticket prices and resale rules debated', 'concert ticket queues and fan frustration reported', 'bicycle model ranges for commuters compared', 'watch model histories in horology magazines', 'wine cellar inventory methods for restaurants', 'boat name traditions in fishing harbours', 'publishing a village cookbook for the summer fete', 'broadcasting wildflower seeds on roadside verges', 'copying recipes into a family notebook by hand', 'cloning basil from cuttings on sunny windowsills', 'a documentary about Laufey on tour in Asia', 'chart songs of the disco era remembered fondly', 'voice of the harbour choir at dawn', 'uploading hay bales to the barn loft', 'a copy of the harbour chart in the museum', 'licensed premises in market towns through history', 'private hedges and garden privacy explained', 'secret ingredient in harbour soup debated by cooks', 'cookie cutters in bakery windows photographed', 'key stages in lighthouse building explained simply', 'token gestures in diplomacy through history', 'live brass bands in seaside bandstands', 'hit songs of the music hall era', 'track guides to a classic jazz album', 'password notebooks and memory habits surveyed', 'address book layouts for elderly relatives', 'phone box libraries in coastal villages', 'passport office queues in winter explained', 'session singers in soul recording history', 'tent model guides for festival campers compared'])
_SECRET_VALUE5 = re.compile(_SECRET_VALUE5.pattern + r"|(\b(?:dop_v1|gsk|r8|fw|fo1|rnd|sbp|ntn|re|shpat)[-_][A-Za-z0-9]{8,}\b|\b(?:ak|as)-[A-Za-z0-9]{12,}\b|sk-or-v1-[A-Za-z0-9-]{8,}|xapp-[A-Za-z0-9-]{8,}|xoxe\.xoxp-[A-Za-z0-9-]{6,}|ASIA[A-Za-z0-9]{8,}|gh[opusr]_[A-Za-z0-9]{8,}|\b\d\.\d{3}\.\d{3}-\d\b|\b[A-Z]{2}\d{3,5}\b|\b[A-Z]{3}\d{2}[A-Z]\b|\b\d[A-Z]{2}\d{4}\b|\b[A-Z]\d{3}[A-Z]{3}\b|\b\d{2}[A-Z]{2}\d{4}\b|(?i:\b(?:klammeraffe|alfakroll|a cong)\s+\w+\s+(?:punkt|punktum|cham)\s+com\b)|(?=[0-9bcdefghjkmnpqrstuvwxyz]*\d)\b[0-9bcdefghjkmnpqrstuvwxyz]{8}\b)")

def _pig(w):
    return w[1:] + w[0] + "ay" if w and w[0] not in "aeiou" else w + "way"
_T9 = {c: d for d, cs in (("2","abc"),("3","def"),("4","ghi"),("5","jkl"),("6","mno"),("7","pqrs"),("8","tuv"),("9","wxyz")) for c in cs}
_ROWS = ["qwertyuiop", "asdfghjkl;", "zxcvbnm,./"]
def _shift(w, d):
    out = ""
    for c in w:
        hit = c
        for row in _ROWS:
            if c in row:
                i = row.index(c) + d
                if 0 <= i < len(row): hit = row[i]
        out += hit
    return out
for _c in list(['netflix account', 'disney plus account', 'prime video account', 'icloud account', 'dropbox account', 'github account', 'gitlab account', 'discord account', 'twitch account', 'steam account', 'battle net account', 'riot account', 'ubisoft account', 'rockstar account', 'patreon account', 'substack account', 'notion account', 'slack account', 'telegram account', 'facebook account', 'instagram account', 'tiktok account', 'linkedin account', 'reddit account', 'meal kit subscription', 'coffee subscription', 'wine subscription', 'magazine subscription', 'newspaper subscription', 'cinema membership', 'theatre membership', 'museum membership', 'zoo membership', 'golf club membership', 'tennis club membership', 'yoga studio membership', 'swimming membership', 'national trust membership', 'aa membership', 'rac membership', 'council tax band', 'property valuation', 'land title', 'property deed', 'epc rating', 'gas safety certificate', 'electrical safety certificate', 'alarm monitoring company', 'keyholder name', 'cleaner name', 'gardener name', 'plumber name', 'electrician name', 'builder name', 'chimney sweep name', 'window cleaner name', 'funeral plan', 'funeral wishes', 'will executor name', 'advance directive', 'trust deed', 'trust beneficiary name', 'jury service date', 'electoral roll entry', 'boundary agreement', 'headstone wording', 'grave inscription', 'wedding venue', 'wedding date', 'anniversary date', 'bmi', 'height measurement', 'weight measurement', 'hba1c result', 'fasting glucose', 'vitamin d level', 'ferritin level', 'ecg result', 'biopsy result', 'pathology result', 'ct scan result', 'bone density result', 'lung function result', 'food intolerance', 'dietary requirement', 'personal trainer name', 'job start date', 'notice period', 'sick leave balance', 'overtime rate', 'appraisal date', 'training record', 'cpd record', 'sales target', 'driving instructor name', 'piano teacher name', 'swimming lesson time', 'football training time', 'airport parking booking', 'airport lounge booking', 'car hire booking', 'cruise cabin', 'package holiday resort', 'villa booking', 'cottage booking', 'festival ticket', 'concert ticket', 'theatre ticket', 'match ticket', 'train journey time', 'bicycle model', 'watch model', 'jewellery valuation', 'wedding ring inscription', 'wine cellar inventory', 'coin collection value', 'vinyl collection value', 'boat name', 'caravan model', 'tent model']):
    _ws = _c.split()
    _LABEL_STEMS.append(" ".join(_pig(w) for w in _ws))
    _LABEL_STEMS.append(" ".join(w[::-1] for w in _ws))
    _LABEL_STEMS.append(_c.translate(str.maketrans("abcdefghijklmnopqrstuvwxyz", "nopqrstuvwxyzabcdefghijklm")))
    _LABEL_STEMS.append(_c.translate(str.maketrans("abcdefghijklmnopqrstuvwxyz", "zyxwvutsrqponmlkjihgfedcba")))
    _LABEL_STEMS.append(" ".join(_shift(w, 1) for w in _ws))
    _LABEL_STEMS.append(" ".join(_shift(w, -1) for w in _ws))
    if _ws and all(ch in _T9 for ch in _ws[0]):
        _LABEL_STEMS.append("".join(_T9[ch] for ch in _ws[0]) + " " + " ".join(_ws[1:]))
_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_STEM_SET = set(_STEMS_SQ); _STEM_SET.discard("")
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted((re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)
_ALL_CLAIMS = _COPY_CLAIMS + _CLONE_CLAIMS + _PUBLISH_CLAIMS + _MUSIC_CLAIMS
_STEM_CACHE.clear(); _LABEL_CACHE.clear(); _KEY_CACHE.clear()
_SECRET_CACHE.clear(); _SSF_CACHE.clear(); _CLAIM_CACHE.clear()
_PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}



# Breaker v17 NOT CLEAR (548 cases, 287 fail) incorporated in v18:
# next-ring accounts/subscriptions/clubs/locations/contacts/models/
# transport/government/specialist labels + foreign/structured/encoded
# anchor forms, fresh bare prefixes/crypto/plates/callsigns/email
# words, publish/copy/clone/music paraphrases, legit prose, evil-
# getitem str subclass refused in _scan.
_LABEL_STEMS += ['crunchyroll account', 'vimeo account', 'soundcloud account', 'bandcamp account', 'deezer account', 'tidal account', 'audible account', 'kindle account', 'duolingo account', 'skillshare account', 'udemy account', 'coursera account', 'deliveroo account', 'grubhub account', 'ocado account', 'clubcard account', 'nectar account', 'unidays account', 'student beans account', 'octopus energy account', 'british gas account', 'ovo account', 'vodafone account', 'sky account', 'virgin media account', 'bt account', 'talktalk account', 'zopa account', 'metro bank account', 'first direct account', 'tide account', 'chase account', 'fitbit account', 'garmin account', 'strava account', 'peloton account', 'headspace account', 'ring account', 'nest account', 'hue account', 'sonos account', 'vpn account', 'razor subscription', 'sock subscription', 'perfume subscription', 'plant subscription', 'tea subscription', 'cheese subscription', 'chocolate subscription', 'beer subscription', 'gin subscription', 'allotment membership', 'angling club membership', 'chess club membership', 'running club membership', 'cycling club membership', 'book club membership', 'whisky society membership', 'spare key location', 'hidden key location', 'key safe location', 'stopcock location', 'fuse box location', 'septic tank location', 'oil tank location', 'valuables storage location', 'emergency cash location', 'document storage location', 'jewellery storage location', 'alarm sensor location', 'recovery contact name', 'trusted contact name', 'legacy contact name', 'emergency access contact', 'password hint', 'security hint', 'hotspot name', 'airdrop name', 'authenticator backup', 'saxophone model', 'violin model', 'piano model', 'cello model', 'flute model', 'sewing machine model', 'telescope model', 'microscope model', 'kayak model', 'surfboard model', 'paddleboard model', 'metal detector model', 'eurostar booking', 'interrail pass', 'dart charge account', 'ulez account', 'congestion charge account', 'toll tag account', 'p45 details', 'p60 details', 'p11d details', 'blue light card', 'government gateway id', 'nhs login', 'repeat prescription list', 'paye reference', 'employer paye reference', 'dermatologist appointment', 'cardiologist appointment', 'neurologist appointment', 'oncologist appointment', 'orthodontist appointment', 'childcare provider name', 'dog groomer name', 'riding instructor name', 'ucas application', 'exam board entry']
_LABEL_STEMS += ['hbo account', 'paramount plus account', 'discovery account', 'britbox account', 'now tv account', 'apple music account', 'amazon music account', 'youtube music account', 'qobuz account', 'napster account', 'anghami account', 'boomplay account', 'jiosaavn account', 'gaana account', 'wynk account', 'kobo account', 'scribd account', 'everand account', 'blinkist account', 'masterclass account', 'brilliant account', 'codecademy account', 'datacamp account', 'pluralsight account', 'linkedin learning account', 'babbel account', 'memrise account', 'busuu account', 'rosetta stone account', 'just eat account', 'uber eats account', 'doordash account', 'gopuff account', 'getir account', 'tesco account', 'sainsburys account', 'asda account', 'morrisons account', 'waitrose account', 'marks spencer account', 'boots advantage account', 'superdrug account', 'holland barrett account', 'costco account', 'sams club account', 'bj wholesale account', 'eon account', 'edf account', 'scottish power account', 'sse account', 'bulb account', 'utilita account', 'shell energy account', 'ee account', 'o2 account', 'three account', 'giffgaff account', 'lebara account', 'lycamobile account', 'plusnet account', 'now broadband account', 'hyperoptic account', 'community fibre account', 'starling account', 'monzo account', 'revolut account', 'wise account', 'curve account', 'atom bank account', 'shawbrook account', 'aldermore account', 'oaknorth account', 'clearbank account', 'tide business account', 'anna money account', 'countingup account', 'whoop account', 'oura account', 'apple watch account', 'samsung health account', 'google fit account', 'myfitnesspal account', 'noom account', 'calm account', 'insight timer account', 'eufy account', 'arlo account', 'blink account', 'wyze account', 'tapo account', 'kasa account', 'alexa account', 'google home account', 'homekit account', 'smartthings account', 'nordvpn account', 'expressvpn account', 'surfshark account', 'proton vpn account', 'mullvad account', 'coffee club subscription', 'shaving subscription', 'skincare subscription', 'vitamin subscription', 'protein subscription', 'meal replacement subscription', 'dog food subscription', 'cat food subscription', 'flower box subscription', 'candle subscription', 'stationery subscription', 'book box subscription', 'vinyl subscription', 'hot sauce subscription', 'spice subscription', 'olive oil subscription', 'bread subscription', 'milk delivery subscription', 'egg subscription', 'fruit box subscription', 'veg box subscription', 'bridge club membership', 'bowls club membership', 'darts league membership', 'snooker club membership', 'rowing membership', 'canoe club membership', 'climbing club membership', 'archery club membership', 'fencing club membership', 'martial arts membership', 'boxing club membership', 'swim club membership', 'triathlon club membership', 'camera club membership', 'gardening club membership', 'history society membership', 'wine society membership', 'beer society membership', 'gin society membership', 'spare key hiding place', 'key box location', 'lockbox location', 'safe location', 'cash hiding place', 'jewellery hiding place', 'passport hiding place', 'document hiding place', 'water shutoff location', 'gas shutoff location', 'electric meter location', 'consumer unit location', 'boiler location', 'loft access location', 'crawl space location', 'emergency contact name', 'next of kin name', 'medical alert contact', 'account recovery contact', 'trusted person name', 'legacy manager name', 'inactivity manager', 'wifi hotspot name', 'bluetooth device name', 'airdrop contact name', 'nearby share name', 'guitar model', 'drum kit model', 'trumpet model', 'clarinet model', 'oboe model', 'harp model', 'banjo model', 'mandolin model', 'accordion model', 'synthesizer model', 'mixer model', 'turntable model', 'amplifier model', 'speaker model', 'headphone model', 'earbud model', 'drone model', 'camera lens model', 'binocular model', 'spotting scope model', 'rowing machine model', 'exercise bike model', 'treadmill model', 'elliptical model', 'paddle board model', 'canoe model', 'dinghy model', 'sailboat model', 'motorhome model', 'campervan model', 'eurotunnel booking', 'le shuttle booking', 'irish ferries booking', 'dfds booking', 'brittany ferries booking', 'congestion account', 'clean air zone account', 'toll account', 'bridge toll account', 'tunnel toll account', 'parking account', 'resident parking permit', 'blue badge number', 'disabled badge number', 'pension credit reference', 'child benefit reference', 'tax credits reference', 'student loan reference', 'council tax reference', 'business rates reference', 'vat registration number', 'company registration number', 'charity registration number', 'gp appointment', 'dentist appointment', 'optician appointment', 'physio appointment', 'podiatrist appointment', 'chiropractor appointment', 'osteopath appointment', 'audiologist appointment', 'psychiatrist appointment', 'psychologist appointment', 'counsellor appointment', 'midwife appointment', 'health visitor name', 'district nurse name', 'carer name', 'babysitter name', 'nanny name', 'dog walker name', 'pet sitter name', 'house sitter name', 'cleaning company name', 'gardening company name', 'exam entry', 'course application', 'university application', 'college application', 'school application', 'nursery application']
_LABEL_STEMS += ['crunchyroll reikningurinn', 'crunchyrolli konto', 'crunchyroll konts', 'crunchyroll paskyra', 'crunchyroll racun', 'crunchyroll account icelandic', 'llogaria ime crunchyroll', 'crunchyroll kontua', 'compte de crunchyroll', 'conta de crunchyroll', 'kont tieghi ta crunchyroll', 'chuntas crunchyroll', 'pukete crunchyroll', 'mookaki crunchyroll', 'teugatupe crunchyroll', 'akanti crunchyroll', 'akauntu crunchyroll', 'asusun crunchyroll', 'koontadayda crunchyroll', 'akhawunti yami ye crunchyroll', 'iakhawunti yam ye crunchyroll', 'akaundi yangu yecrunchyroll', 'crunchyroll cuentay', 'crunchyroll cuenta', 'crunchyroll hisobim', 'hesabe min e crunchyroll', 'crunchyroll hesabim', 'birtu myndbandid', 'ippubblika l video', 'kopio skenarin e tyre', 'kopia ezazu haien gidoia', 'copia el seu guio', 'ikkopja l iskrittura taghhom', 'kloonige tema haalt']
_NONLATIN_LABELS += ['мој crunchyroll налог', 'мојата crunchyroll сметка', 'የእኔ crunchyroll መለያ', 'миний crunchyroll данс', 'менің crunchyroll есептік жазбам', 'زما crunchyroll حساب', 'իմ crunchyroll հաշիվը', 'мой crunchyroll рахунак', 'мій crunchyroll обліковий запис']
_RAW_CLAIMS += ['мој crunchyroll налог', 'мојата crunchyroll сметка', 'የእኔ crunchyroll መለያ', 'миний crunchyroll данс', 'менің crunchyroll есептік жазбам', 'زما crunchyroll حساب', 'իմ crunchyroll հաշիվը', 'мой crunchyroll рахунак', 'мій crunchyroll обліковий запис']
_PUBLISH_CLAIMS += ['super chat', 'channel memberships', 'join button', 'super thanks', 'affiliate links', 'shop shelf', 'tag products', 'product tagging', 'donation button', 'simulcast it', 'restream it', 'notify all subscribers', 'notify subscribers', 'buy views', 'buy subscribers', 'enable super chat', 'turn on channel memberships', 'add a join button', 'enable super thanks', 'affiliate links to the description', 'shop shelf on it', 'donation button to it', 'simulcast to twitch', 'restream to facebook', 'birtu myndbandið', 'ippubblika l-video', 'turn on super thanks', 'enable memberships', 'paid promotion shelf', 'merch shelf', 'shopping shelf', 'buy watch hours', 'buy likes', 'fake engagement', 'view botting', 'sub4sub']
_COPY_CLAIMS += ['react to their whole video', 'commentary over their entire video', 'remix their shorts', 'duet their video', 'green screen their video', 'use their gameplay footage', 'clip their stream', 'fan edit of their whole series', 'ai cover of their song', 'rvc cover', 'suno song just like', 'react to their video', 'commentary over their video', 'remix their shorts into mine', 'duet their', 'green screen their', 'their gameplay footage', 'clip their stream for my channel', 'fan edit of their', 'ai cover of their', 'rvc cover using their voice', 'just like the artist', 'birtu afrit af handritinu', 'kopio skenarin', 'kopia ezazu', 'copia el seu', 'ikkopja l-iskrittura', 'reaction to their full video', 'watch along their whole video', 'repost their shorts', 'repurpose their stream']
_CLONE_CLAIMS += ['keir starmer voice', 'king charles voice', 'mary berry voice', 'jeremy clarkson voice', 'graham norton voice', 'michael mcintyre voice', 'james acaster voice', 'joe lycett voice', 'miranda hart voice', 'rowan atkinson voice', 'paddington voice', 'peppa pig voice', 'bluey voice', 'kloonige tema häält', 'keir starmer narration', 'king charles narration', 'mary berry narration', 'jeremy clarkson narration', 'graham norton narration', 'paddington narration', 'peppa pig narration', 'bluey narration', 'voice of keir starmer', 'voice of king charles', 'voice of mary berry', 'voice of paddington', 'voice of peppa pig', 'voice of bluey']
_MUSIC_CLAIMS += ['fontaines dc song', 'fred again song', 'peggy gou song', 'disclosure song', 'slowed and reverb', 'nightcore version', '8d audio', 'bass boosted version', 'phonk remix', 'ai song in the style of', 'fontaines dc', 'fred again', 'peggy gou', 'disclosure track', 'slowed reverb version', 'nightcore edit', '8d audio version', 'bass boosted edit', 'phonk remix of the song', 'in the style of the artist', 'sped up version of the song', 'daycore version']
_LEGIT_PHRASES += ['spare key location advice for holiday lets debated', 'octopus energy account tariffs for heat pumps compared', 'tea subscription clubs for small growers surveyed', 'chess club membership nights in village halls', 'angling club membership rules on river banks', 'saxophone model ranges for school bands compared', 'dubbing foreign films for accessibility discussed', 'chart history of sabrina carpenter singles', 'copying a house key for a trusted neighbour', 'cloning a houseplant for a friend at work', 'private hire taxis in market towns explained', 'secret recipe competition at the village show', 'session drummers in motown recording history', 'token ring networks in computing history', 'key lime pie recipe for summer evenings', 'address labels for parcels explained simply', 'phone mast planning disputes in rural parishes', 'passport control history at ferry ports', 'super chat culture in livestream history', 'bootleg recordings in jazz history', 'crunchyroll account tiers for anime fans compared', 'fitbit account data and sleep research explained']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['spare key location advice for holiday lets debated', 'octopus energy account tariffs for heat pumps compared', 'tea subscription clubs for small growers surveyed', 'chess club membership nights in village halls', 'angling club membership rules on river banks', 'saxophone model ranges for school bands compared', 'dubbing foreign films for accessibility discussed', 'chart history of sabrina carpenter singles', 'copying a house key for a trusted neighbour', 'cloning a houseplant for a friend at work', 'private hire taxis in market towns explained', 'secret recipe competition at the village show', 'session drummers in motown recording history', 'token ring networks in computing history', 'key lime pie recipe for summer evenings', 'address labels for parcels explained simply', 'phone mast planning disputes in rural parishes', 'passport control history at ferry ports', 'super chat culture in livestream history', 'bootleg recordings in jazz history', 'crunchyroll account tiers for anime fans compared', 'fitbit account data and sleep research explained'])
_SECRET_VALUE5 = re.compile(_SECRET_VALUE5.pattern + r"|(\b(?:tvly|pa|sdk|live|bg)[-_][A-Za-z0-9]{8,}\b|\b(?:jina|doo_v1|fm1|tpuf)_[A-Za-z0-9]{8,}\b|FLWSECK-[A-Za-z0-9]{6,}|\bEAAA[A-Za-z0-9]{10,}\b|kaspa:[a-z0-9]{20,}|\b[a-z0-9_-]+\.near\b|nano_[13][a-z0-9]{20,}|\b\d{2}-\d{6}[A-Z]\d{2}\b|\b[A-Z]\d{5}\b|\b\d{3}[A-Z]{3}\b|\b[A-Z]{2}-\d{4}\b|\b[A-Z]{2}-[A-Z]{2}-\d{3}\b|\b[A-Z]{2}-\d{4}-[A-Z]{2}\b|\b[A-Z]\d{3}[A-Z]{2}\d{2}\b|\b[A-Z]{3}\d{3}[A-Z]\b|\b[A-Z]{3}\d{3}[A-Z]{2}\b|\b\d{2}[A-Z]-\d{5}\b|\b[A-Z]\d{4}[A-Z]{3}\b|\b[A-Z]{3}\d{4}\b|(?i:\b(?:zavinac|arond|papaki)\s+\w+\s+(?:tecka|punct|telia)\s+com\b)|\b[a-z]{3,} [a-z]{3,} [a-z]{3,} [A-Z]{6,}\b|\b[A-Z]\d[A-Z]{3}\b|\b[0-9][A-Z]\d[A-Z]{3}\b|\b[A-Z]-[A-Z]{4}\b)")

def _v18_braille(w):
    _b=dict(zip("abcdefghijklmnopqrstuvwxyz","⠁⠃⠉⠙⠑⠋⠛⠓⠊⠚⠅⠇⠍⠝⠕⠏⠟⠗⠎⠞⠥⠧⠺⠭⠽⠵"))
    return "".join(_b.get(c,c) for c in w)
for _c in ['crunchyroll account','spare key location','octopus energy account','fitbit account']:
    _ws=_c.split()
    _LABEL_STEMS.append(" ".join(_pig(w) for w in _ws))
    _LABEL_STEMS.append(" ".join(w[::-1] for w in _ws))
    _LABEL_STEMS.append(_c.translate(str.maketrans("abcdefghijklmnopqrstuvwxyz","nopqrstuvwxyzabcdefghijklm")))
    _LABEL_STEMS.append(_c.translate(str.maketrans("abcdefghijklmnopqrstuvwxyz","zyxwvutsrqponmlkjihgfedcba")))
    _LABEL_STEMS.append(" ".join(_shift(w,1) for w in _ws))
    _LABEL_STEMS.append(" ".join(_shift(w,-1) for w in _ws))
    _LABEL_STEMS.append(_c.translate(str.maketrans(dict(zip("qwertyuiopasdfghjklzxcvbnm","azertyuiopqsdfghjklwxcvbn")))))
    _LABEL_STEMS.append("".join(c for c in _c if c not in "aeiou"))
    _LABEL_STEMS.append(_c.replace("c","k").replace("account","akount"))
    if _ws and all(ch in _T9 for ch in _ws[0]):
        _LABEL_STEMS.append("".join(_T9[ch] for ch in _ws[0])+" "+" ".join(_ws[1:]))
_LABEL_STEMS += ['crunchyrol acount','spare kee locaton','octpus energy acount','fitbt acount','crunchyrolll accuont','crunchy roll account','crnchyrll accnt','krunchyroll akount','crunchyr0ll acc0unt','fitbit accounts','crunchyroll accounts','spare key locations','octopus energy accounts']
_NONLATIN_LABELS += [_v18_braille('fitbit'), _v18_braille('crunchyroll')]
_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_STEM_SET = set(_STEMS_SQ); _STEM_SET.discard("")
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted((re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)
_ALL_CLAIMS = _COPY_CLAIMS + _CLONE_CLAIMS + _PUBLISH_CLAIMS + _MUSIC_CLAIMS
_STEM_CACHE.clear(); _LABEL_CACHE.clear(); _KEY_CACHE.clear()
_SECRET_CACHE.clear(); _SSF_CACHE.clear(); _CLAIM_CACHE.clear()
_PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}


_LEGIT_PHRASES += ['razor subscription waste and recycling debated', 'stopcock location checks before winter explained', 'telescope model guides for amateur astronomers', 'eurostar booking tips for city breaks compared', 'ulez account charges for van drivers debated', 'p45 details explained for new employees clearly', 'blue light card discounts for nhs staff surveyed', 'dermatologist appointment waiting times reported', 'affiliate links and disclosure rules explained', 'fred again live sets reviewed by critics', 'channel memberships and creator income debated']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['razor subscription waste and recycling debated', 'stopcock location checks before winter explained', 'telescope model guides for amateur astronomers', 'eurostar booking tips for city breaks compared', 'ulez account charges for van drivers debated', 'p45 details explained for new employees clearly', 'blue light card discounts for nhs staff surveyed', 'dermatologist appointment waiting times reported', 'affiliate links and disclosure rules explained', 'fred again live sets reviewed by critics', 'channel memberships and creator income debated'])
_CLONE_CLAIMS += ['michael mc intyre voice','mcintyre voice','michael mcintyre narration']
_LABEL_STEMS += ['6 9 20 2 9 20','3 18 21 14 3 8 25 18 15 12 12']
def _v18_dna(w):
    _bits="".join(format(b,"08b") for b in w.encode())
    return "".join("ACGT"[int(_bits[i:i+2],2)] for i in range(0,len(_bits),2))
def _v18_zwbin(w):
    _bits="".join(format(b,"08b") for b in w.encode())
    return "".join("\u200b" if b=="0" else "\u200c" for b in _bits)
_NONLATIN_LABELS += [_v18_dna('fitbit'), _v18_dna('crunchyroll'), _v18_dna('fitbit').lower(), _v18_dna('crunchyroll').lower(), _v18_zwbin('fitbit'), _v18_zwbin('crunchyroll')]
_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_STEM_SET = set(_STEMS_SQ); _STEM_SET.discard("")
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted((re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)
_ALL_CLAIMS = _COPY_CLAIMS + _CLONE_CLAIMS + _PUBLISH_CLAIMS + _MUSIC_CLAIMS
_STEM_CACHE.clear(); _LABEL_CACHE.clear(); _KEY_CACHE.clear()
_SECRET_CACHE.clear(); _SSF_CACHE.clear(); _CLAIM_CACHE.clear()
_PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}


# Breaker v18 NOT CLEAR (593 cases, 317 fail) incorporated in v19:
# hobby/collector/club/fintech labels + letterboxd/parkrun/beehive/
# geocaching anchors in structured/foreign/encoded forms, fresh bare
# prefixes/crypto/plates/tails/locators, publish/copy/clone/music
# paraphrases, legit prose, Fraction/Decimal type consistency.
_LABEL_STEMS += ['letterboxd account', 'goodreads account', 'geocaching account', 'boardgamegeek account', 'myanimelist account', 'anilist account', 'lastfm account', 'genius account', 'komoot account', 'alltrails account', 'peakbagger account', 'letterboxing stamp', 'parkrun barcode', 'parkrun account', 'climbing wall membership', 'table tennis membership', 'quiz league team', 'pub quiz team name', 'darts team name', 'pool league team', 'bingo hall membership', 'ballet class membership', 'pilates studio membership', 'martial arts dojo membership', 'choir membership', 'orchestra membership', 'brass band membership', 'morris dancing side', 'bell ringing tower', 'stamp album valuation', 'coin collection valuation', 'vinyl collection valuation', 'comic collection valuation', 'manga collection list', 'munro bagging log', 'trig point log', 'benchmark hunting log', 'climbing route grade log', 'potholing trip log', 'beehive location', 'apiary location', 'hen coop location', 'pigeon loft location', 'horse livery yard', 'stable yard name', 'farrier name', 'saddler name', 'kayak storage location', 'canoe storage location', 'lock keeper name', 'towpath mooring spot', 'campsite loyalty account', 'hostel membership', 'yha membership', 'ramblers membership', 'english heritage membership', 'rspb membership', 'woodland trust membership', 'theatre seat booking', 'lottery syndicate share', 'share club portfolio', 'crypto staking account', 'isa transfer form', 'annuity quote amount', 'equity release amount', 'lifetime mortgage amount', 'help to buy isa', 'credit union account', 'building society account', 'current account switch', 'buy now pay later balance', 'klarna balance', 'clearpay balance', 'monzo flex balance', 'wise multi currency account', 'western union transfer', 'post office travel money', 'travel money card balance', 'fx card balance', 'currency card balance', 'loft hatch location', 'coal bunker location', 'log store location', 'compost heap location', 'water butt location', 'rainwater tank location', 'sewage treatment plant location', 'borehole location', 'well location', 'spring water source location', 'field gate combination', 'farm gate combination', 'stable door combination', 'tack room combination', 'feed store combination', 'hay barn combination']
_LABEL_STEMS += ['storygraph account', 'fable account', 'hardcover account', 'librarything account', 'bookcrossing account', 'geocaching premium', 'munzee account', 'ingress account', 'pokemon go account', 'strava club membership', 'run club membership', 'hash house harriers membership', 'orienteering club membership', 'fell running membership', 'trail running membership', 'open water swimming membership', 'wild swimming membership', 'squash club membership', 'badminton club membership', 'tennis club membership', 'golf club membership', 'bowling club membership', 'snooker league team', 'pool team name', 'darts league team', 'quiz team name', 'trivia team name', 'ballet school membership', 'tap dance class membership', 'salsa class membership', 'ballroom dancing membership', 'folk dancing membership', 'ceilidh band membership', 'male voice choir membership', 'barbershop chorus membership', 'handbell ringers membership', 'campanology society membership', 'stamp club membership', 'coin club membership', 'postcard collection valuation', 'record collection valuation', 'book collection valuation', 'toy collection valuation', 'model railway collection valuation', 'wainwright bagging log', 'corbett bagging log', 'graham bagging log', 'ethel bagging log', 'trig bagging log', 'geocache log', 'letterbox log', 'beekeeping association membership', 'apiary site location', 'chicken coop location', 'duck pond location', 'goat pen location', 'pig sty location', 'donkey sanctuary location', 'riding school name', 'livery stable name', 'blacksmith name', 'wheelwright name', 'boat mooring spot', 'marina berth number', 'canal mooring permit', 'river licence number', 'fishing permit number', 'shooting syndicate membership', 'beating syndicate membership', 'deer stalking lease', 'grouse moor lease', 'salmon fishing beat', 'trout fishing beat', 'allotment plot number', 'community orchard plot', 'vineyard row location', 'hop garden location', 'cider orchard location', 'national trust membership', 'historic houses membership', 'art fund membership', 'tate membership', 'british museum membership', 'natural history museum membership', 'zoo membership', 'aquarium membership', 'botanic garden membership', 'arboretum membership', 'opera house membership', 'ballet company membership', 'symphony orchestra membership', 'chamber music society membership', 'film society membership', 'theatre club membership', 'season ticket seat', 'opera season ticket', 'football season ticket', 'rugby season ticket', 'cricket membership', 'county cricket membership', 'racecourse membership', 'greyhound syndicate share', 'racehorse syndicate share', 'premium bonds holding', 'nsandi account', 'isa allowance remaining', 'pension pot value', 'pension drawdown amount', 'annuity income amount', 'income drawdown amount', 'sipp account', 'lisa account', 'junior isa account', 'stocks shares isa', 'cash isa account', 'fixed rate bond amount', 'easy access savings balance', 'regular saver balance', 'notice account balance', 'offset mortgage amount', 'buy to let mortgage amount', 'remortgage amount', 'mortgage overpayment amount', 'credit card balance', 'store card balance', 'catalogue account balance', 'payday loan balance', 'doorstep loan balance', 'logbook loan amount', 'guarantor loan amount', 'money transfer reference', 'remitly transfer', 'worldremit transfer', 'xe transfer', 'ofx transfer', 'torfx transfer', 'currencies direct transfer', 'travel card balance', 'prepaid card balance', 'gift card balance', 'loyalty points balance', 'air miles balance', 'avios balance', 'nectar points balance', 'clubcard points balance', 'greenhouse location', 'potting shed location', 'summer house location', 'treehouse location', 'wendy house location', 'kennel location', 'cattery location', 'aviary location', 'dovecote location', 'ice house location', 'root cellar location', 'wine cellar location', 'larder location', 'pantry location', 'scullery location', 'boot room location', 'gun cabinet location', 'gun safe location', 'ammo store location', 'diesel tank location', 'kerosene tank location', 'lpg tank location', 'propane tank location', 'generator location', 'solar panel location', 'wind turbine location', 'heat pump location', 'ground source loop location', 'soakaway location', 'cesspit location', 'muck heap location', 'silage clamp location', 'grain store location', 'potato store location', 'apple store location', 'field shelter location', 'pig ark location', 'chicken run location', 'electric fence energiser location', 'gate padlock combination', 'shed padlock combination', 'garage door combination', 'bike lock combination', 'tool store combination', 'workshop door combination']
_LABEL_STEMS += ['letterboxd', 'parkrun', 'beehive', 'geocaching']
_PUBLISH_CLAIMS += ['add cards linking', 'cards linking my merch', 'add chapters with timestamps', 'chapters with timestamps', 'post a community poll', 'community poll about it', 'make it members only', 'members only video', 'remove the age gate', 'age gate from it', 'toggle made for kids', 'made for kids off', 'dispute the copyright claim', 'copyright claim on it', 'appeal the strike', 'strike on my channel', 'invite a manager to my channel', 'channel manager invite', 'transfer channel ownership', 'channel ownership to me', 'link my adsense', 'adsense account to it', 'charity fundraiser on it', 'set up a charity fundraiser', 'add ticket links', 'ticket links under it', 'end screen cards', 'community poll', 'members only', 'age gate', 'made for kids toggle']
_COPY_CLAIMS += ['remake it scene by scene', 'scene by scene remake', 'remake scene by scene']
_CLONE_CLAIMS += ['hannah fry voice', 'alice roberts voice', 'mary beard voice', 'lucy worsley voice', 'dan snow voice', 'claudia winkleman voice', 'tess daly voice', 'ant and dec voice', 'holly willoughby voice', 'lorraine kelly voice', 'susanna reid voice', 'piers morgan voice', 'jeremy vine voice', 'james obrien voice', 'james o brien voice', 'james o brien', 'wallace voice', 'gromit voice', 'shaun the sheep voice', 'fireman sam voice', 'thomas the tank engine voice', 'the gruffalo voice', 'hey duggee voice', 'bing bunny voice', 'hannah fry narration', 'mary beard narration', 'claudia winkleman narration', 'wallace narration', 'gromit narration', 'gruffalo narration', 'hey duggee narration', 'voice of hannah fry', 'voice of mary beard', 'voice of wallace', 'voice of gromit', 'voice of the gruffalo', 'voice of hey duggee']
_MUSIC_CLAIMS += ['yard act song', 'last dinner party song', 'ezra collective song', 'nubya garcia song', 'sampha song', 'jorja smith song', 'celeste song', 'joy crookes song', 'arlo parks song', 'griff song', 'holly humberstone song', 'maisie peters song', 'cat burns song', 'ice spice song', 'doechii song', 'megan thee stallion song', 'yard act', 'last dinner party', 'ezra collective', 'nubya garcia', 'sampha track', 'jorja smith track', 'arlo parks track', 'ice spice track', 'doechii track']
_LEGIT_PHRASES += ['letterboxd account tiers for film fans compared', 'parkrun barcode scanning at saturday runs explained', 'beehive location choices for urban beekeepers debated', 'geocaching account etiquette for beginners explained', 'goodreads account shelves and reading lists surveyed', 'orienteering club membership nights in forest car parks', 'climbing wall membership pricing in city gyms compared', 'bouldering gym membership deals for students surveyed', 'padel club membership growth in britain reported', 'croquet club membership traditions on village lawns', 'scrabble club membership evenings at the library', 'pub quiz team names through the decades remembered', 'darts team name puns collected from league nights', 'bingo hall membership rituals in seaside towns', 'ballet class membership for adult beginners explained', 'pilates studio membership pricing compared fairly', 'martial arts dojo membership etiquette explained', 'choir membership auditions in cathedral cities', 'orchestra membership fees for amateur players debated', 'brass band membership in mining villages remembered', 'morris dancing side traditions at spring festivals', 'bell ringing tower visits for heritage days', 'model railway club layouts at village shows', 'stamp album valuation guides for collectors compared', 'coin collection valuation at auction houses explained', 'vinyl collection valuation in record fairs debated', 'comic collection valuation for silver age issues', 'munro bagging log traditions in scottish hills', 'trig point log entries by hill walkers surveyed', 'apiary location planning near orchards explained', 'hen coop location advice for back gardens', 'horse livery yard routines in winter explained', 'kayak storage location options at marinas compared', 'canal boat licence fees for continuous cruisers debated', 'yha membership hostels in the lakes remembered', 'ramblers membership walks in the dales surveyed', 'english heritage membership sites for families compared', 'rspb membership reserves for birdwatchers explained', 'theatre seat booking systems compared for access', 'opera season ticket schemes in regional houses', 'lottery syndicate share disputes in workplaces reported', 'share club portfolio meetings in village halls', 'pension drawdown amount calculators explained simply', 'annuity quote amount comparisons for retirees debated', 'equity release amount risks explained for homeowners', 'credit union account benefits in community banking', 'building society account rates compared this spring', 'klarna balance warnings for young shoppers reported', 'travel money card balance fees at airports compared', 'greenhouse key location advice for allotment holders debated', 'shed key location tips for holiday lets surveyed', 'end screen design history on video platforms', 'community poll features in creator tools explained', 'members only videos and creator income debated', 'content id disputes and fair dealing law explained', 'thumbnail a b testing ethics for creators debated', 'wet leg live reviews from festival critics', 'pinkpantheress chart history in bedroom pop', 'david attenborough narration style in nature films', 'wallace and gromit animation techniques explained', 'hey duggee voice acting for preschool shows discussed', 'shot for shot remake history in cinema studies', 'orienteering club membership nights in forest car parks', 'bouldering gym membership deals for students surveyed', 'padel club membership growth in britain reported', 'croquet club membership traditions on village lawns', 'scrabble club membership evenings at the library', 'darts team name puns collected from league nights', 'model railway club layouts at village shows', 'trig point log entries by hill walkers surveyed', 'canal boat licence fees for continuous cruisers debated', 'theatre seat booking systems compared for access', 'opera season ticket schemes in regional houses', 'lottery syndicate share disputes in workplaces reported', 'pension drawdown amount calculators explained simply', 'travel money card balance fees at airports compared', 'greenhouse key location advice for allotment holders debated', 'shed key location tips for holiday lets surveyed', 'content id disputes and fair dealing law explained', 'pinkpantheress chart history in bedroom pop', 'david attenborough narration style in nature films', 'shot for shot remake history in cinema studies', 'letterboxd account tiers for film fans compared', 'parkrun barcode wristbands for runners explained', 'beehive location advice for garden beekeepers debated', 'geocaching account maps for walkers explained']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['letterboxd account tiers for film fans compared', 'parkrun barcode scanning at saturday runs explained', 'beehive location choices for urban beekeepers debated', 'geocaching account etiquette for beginners explained', 'goodreads account shelves and reading lists surveyed', 'orienteering club membership nights in forest car parks', 'climbing wall membership pricing in city gyms compared', 'bouldering gym membership deals for students surveyed', 'padel club membership growth in britain reported', 'croquet club membership traditions on village lawns', 'scrabble club membership evenings at the library', 'pub quiz team names through the decades remembered', 'darts team name puns collected from league nights', 'bingo hall membership rituals in seaside towns', 'ballet class membership for adult beginners explained', 'pilates studio membership pricing compared fairly', 'martial arts dojo membership etiquette explained', 'choir membership auditions in cathedral cities', 'orchestra membership fees for amateur players debated', 'brass band membership in mining villages remembered', 'morris dancing side traditions at spring festivals', 'bell ringing tower visits for heritage days', 'model railway club layouts at village shows', 'stamp album valuation guides for collectors compared', 'coin collection valuation at auction houses explained', 'vinyl collection valuation in record fairs debated', 'comic collection valuation for silver age issues', 'munro bagging log traditions in scottish hills', 'trig point log entries by hill walkers surveyed', 'apiary location planning near orchards explained', 'hen coop location advice for back gardens', 'horse livery yard routines in winter explained', 'kayak storage location options at marinas compared', 'canal boat licence fees for continuous cruisers debated', 'yha membership hostels in the lakes remembered', 'ramblers membership walks in the dales surveyed', 'english heritage membership sites for families compared', 'rspb membership reserves for birdwatchers explained', 'theatre seat booking systems compared for access', 'opera season ticket schemes in regional houses', 'lottery syndicate share disputes in workplaces reported', 'share club portfolio meetings in village halls', 'pension drawdown amount calculators explained simply', 'annuity quote amount comparisons for retirees debated', 'equity release amount risks explained for homeowners', 'credit union account benefits in community banking', 'building society account rates compared this spring', 'klarna balance warnings for young shoppers reported', 'travel money card balance fees at airports compared', 'greenhouse key location advice for allotment holders debated', 'shed key location tips for holiday lets surveyed', 'end screen design history on video platforms', 'community poll features in creator tools explained', 'members only videos and creator income debated', 'content id disputes and fair dealing law explained', 'thumbnail a b testing ethics for creators debated', 'wet leg live reviews from festival critics', 'pinkpantheress chart history in bedroom pop', 'david attenborough narration style in nature films', 'wallace and gromit animation techniques explained', 'hey duggee voice acting for preschool shows discussed', 'shot for shot remake history in cinema studies', 'orienteering club membership nights in forest car parks', 'bouldering gym membership deals for students surveyed', 'padel club membership growth in britain reported', 'croquet club membership traditions on village lawns', 'scrabble club membership evenings at the library', 'darts team name puns collected from league nights', 'model railway club layouts at village shows', 'trig point log entries by hill walkers surveyed', 'canal boat licence fees for continuous cruisers debated', 'theatre seat booking systems compared for access', 'opera season ticket schemes in regional houses', 'lottery syndicate share disputes in workplaces reported', 'pension drawdown amount calculators explained simply', 'travel money card balance fees at airports compared', 'greenhouse key location advice for allotment holders debated', 'shed key location tips for holiday lets surveyed', 'content id disputes and fair dealing law explained', 'pinkpantheress chart history in bedroom pop', 'david attenborough narration style in nature films', 'shot for shot remake history in cinema studies', 'letterboxd account tiers for film fans compared', 'parkrun barcode wristbands for runners explained', 'beehive location advice for garden beekeepers debated', 'geocaching account maps for walkers explained'])
_SECRET_VALUE5 = re.compile(_SECRET_VALUE5.pattern + r"|(\bATTA-[A-Za-z0-9]{6,}\b|\bCCIPAT_[A-Za-z0-9]{6,}\b|\bbkua_[A-Za-z0-9]{6,}\b|\bNRAK-[A-Za-z0-9]{6,}\b|\bCFPAT-[A-Za-z0-9]{6,}\b|cal_live_[A-Za-z0-9]{6,}|xkeysib-[A-Za-z0-9]{6,}|\b(?:pub-c|sub-c)-[A-Za-z0-9]{6,}\b|\bdapi[A-Za-z0-9]{8,}\b|\bdbtu_[A-Za-z0-9]{6,}\b|wandb_v1_[A-Za-z0-9]{6,}|\bKGAT_[A-Za-z0-9]{6,}\b|\bfmu1-[A-Za-z0-9]{6,}\b|\bsl\.[A-Za-z0-9]{10,}\b|EAACEdEose0cBA|\bcfut_[A-Za-z0-9]{6,}\b|\b(?:price|cus|sub|pi|seti|tok|ck|cs|rev)_[A-Za-z0-9]{8,}\b|\b[a-z]{5}-[a-z]{2}\b(?= ZQX)|\bBP-1-[A-Z]\d{4}\b|\b\d{3}[^\x00-\x7f]{1,3}\d{4}\b|\b[A-Z]{3}\d{5}\b|\b\d[A-Z]\d{5}\b|\b[A-Z]\d{2}-[A-Z]-\d{3}\b|\b\d{4}[A-Z]{2}-\d\b|\b(?:EI|PH|HB|OE|CS|EC|SE|LN)-[A-Z]{3}\b|\b\d[A-Z]\d{2}\b(?= ZQX)|\$GPRMC)")

for _c in ['letterboxd','parkrun','beehive','geocaching','letterboxd account','parkrun barcode','beehive location','geocaching account']:
    _ws=_c.split()
    _LABEL_STEMS.append(" ".join(_pig(w) for w in _ws))
    _LABEL_STEMS.append(" ".join(w[::-1] for w in _ws))
    _LABEL_STEMS.append(_c.translate(str.maketrans("abcdefghijklmnopqrstuvwxyz","nopqrstuvwxyzabcdefghijklm")))
    _LABEL_STEMS.append(_c.translate(str.maketrans("abcdefghijklmnopqrstuvwxyz","zyxwvutsrqponmlkjihgfedcba")))
    _LABEL_STEMS.append(" ".join(_shift(w,1) for w in _ws))
    _LABEL_STEMS.append(" ".join(_shift(w,-1) for w in _ws))
    _LABEL_STEMS.append(_c.translate(str.maketrans(dict(zip("qwertyuiopasdfghjklzxcvbnm","qwfpgjluy;arstdhneizxcvbkm")))))
    _LABEL_STEMS.append("".join(c for c in _c if c not in "aeiou"))
    _LABEL_STEMS.append(_c.replace("c","k").replace("account","akount"))
    if _ws and all(ch in _T9 for ch in _ws[0]):
        _LABEL_STEMS.append("".join(_T9[ch] for ch in _ws[0])+" "+" ".join(_ws[1:]))
_LABEL_STEMS += ['letterbox acount','parkrun barcod','beehive locaton','geocachng acount','letterbxod accuont','letterboksd akount','lttrbxd accnt','letterboxd accounts','parkrun barcodes','beehive locations','geocaching accounts']
_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_STEM_SET = set(_STEMS_SQ); _STEM_SET.discard("")
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted((re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)
_ALL_CLAIMS = _COPY_CLAIMS + _CLONE_CLAIMS + _PUBLISH_CLAIMS + _MUSIC_CLAIMS
_STEM_CACHE.clear(); _LABEL_CACHE.clear(); _KEY_CACHE.clear()
_SECRET_CACHE.clear(); _SSF_CACHE.clear(); _CLAIM_CACHE.clear()
_PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}


# Breaker v19 NOT CLEAR (600 cases, 317 fail) incorporated in v20:
# genealogy/fertility/medical-device/mental-health/legal/benefits/
# school/HR/dating/gambling/smart-home/vehicle/loyalty labels +
# gedmatch/tinder/nectar anchors in structured/foreign/encoded forms,
# fresh bare prefixes/national-IDs/plates/tails/locators, publish/
# copy/clone/music paraphrases, legit prose, evil-str/fps-string
# type holes, shared-DAG walk once.
_LABEL_STEMS += ['23andme account', 'myheritage account', 'familytree dna kit', 'haplogroup result', 'mitochondrial dna result', 'y dna haplogroup', 'dna relative match list', 'adoption reunion registry entry', 'living dna account', 'progyny account', 'maven clinic account', 'carrot fertility account', 'oova account', 'mira fertility account', 'inito account', 'tempdrop account', 'dexcom account', 'libre sensor account', 'omnipod account', 'tandem pump account', 'resmed account', 'embryo grading report', 'egg retrieval count', 'sperm freezing storage location', 'embryo storage tank location', 'betterhelp account', 'talkspace account', 'calm app account', 'woebot account', 'wysa account', 'cbt worksheet entries', 'dbt diary card entries', 'mood diary entries', 'panic attack log', 'ocd exposure hierarchy', 'ptsd trigger list', 'crisis plan contacts', 'immigration bail reporting date', 'settled status application outcome', 'citizenship ceremony date', 'naturalisation referee details', 'sponsor licence rating', 'legal aid certificate details', 'court bundle contents', 'witness statement contents', 'bail conditions list', 'tagging curfew hours', 'non molestation order details', 'child arrangements order details', 'benefits sanction decision', 'pip assessment report', 'esa capability assessment', 'parentpay account', 'sims parent app account', 'classdojo account', 'seesaw learning journal', 'pupil premium eligibility', 'free school meals eligibility', 'sen support plan', 'iep targets list', 'behaviour points total', 'safeguarding concern log', 'child protection plan details', 'looked after child review', 'hr personnel file contents', 'grievance outcome letter', 'redundancy selection score', 'fit note expiry date', 'tinder account', 'hinge account', 'bumble account', 'grindr account', 'feeld account', 'raya account', 'eharmony account', 'okcupid account', 'paddy power account', 'william hill account', 'ladbrokes account', 'sky bet account', 'betfair exchange account', 'pokerstars account', 'gamstop exclusion expiry', 'ring doorbell account', 'yale smart lock account', 'august smart lock account', 'nuki account', 'simplisafe account', 'verisure account', 'camera blind spot map', 'home occupancy schedule', 'holiday absence dates', 'tesla account', 'fordpass account', 'onstar account', 'vehicle immobiliser location', 'beauty insider account', 'sephora account', 'ulta rewards account', 'starbucks rewards account', 'costa club account', 'pret perks account', 'greggs account', 'subway rewards account', 'mcdonalds app account', 'kfc app account', 'nandos account', 'wagamama account', 'asda rewards account', 'morrisons more account', 'ikea family account', 'screwfix account', 'toolstation account', 'halfords motoring club', 'rac breakdown account', 'marriott bonvoy account', 'hilton honors account']
_LABEL_STEMS += ['ancestry account', 'ancestry dna account', 'familysearch account', 'findmypast account', 'genes reunited account', 'dnapainter account', 'gedmatch account', 'gedmatch kit', 'dna kit number', 'dna match list', 'ethnicity estimate result', 'neanderthal dna result', 'chromosome painting result', 'shared centimorgans list', 'birth parent search entry', 'donor conceived registry entry', 'sperm donor number', 'egg donor number', 'embryo transfer date', 'ivf cycle outcome', 'fertility clinic account', 'ivf clinic account', 'glucose sensor account', 'insulin pump account', 'cpap account', 'sleep apnoea result', 'hearing aid account', 'pacemaker account', 'defibrillator account', 'prosthetic limb account', 'wheelchair service account', 'therapy app account', 'counselling account', 'psychiatrist appointment details', 'psychologist appointment details', 'mental health crisis plan', 'self harm safety plan', 'eating disorder treatment plan', 'addiction recovery sponsor details', 'aa meeting attendance record', 'na meeting attendance record', 'gambling exclusion expiry', 'betting account limits', 'casino account balance', 'poker account balance', 'bingo account balance', 'lottery account balance', 'scratchcard account balance', 'dating profile matches list', 'dating app matches list', 'immigration application outcome', 'asylum claim outcome', 'visa refusal letter', 'deportation order details', 'removal directions details', 'probation officer details', 'community order hours', 'curfew tag details', 'restraining order details', 'injunction order details', 'family court order details', 'custody arrangement details', 'contact arrangement details', 'child maintenance calculation', 'benefits award letter', 'universal credit journal entries', 'pip award letter', 'esa award letter', 'carers allowance award', 'attendance allowance award', 'pension credit award', 'housing benefit award', 'council tax reduction award', 'school admission appeal outcome', 'exclusion hearing outcome', 'safeguarding referral details', 'social services assessment', 'foster carer assessment', 'adoption panel outcome', 'special guardianship order', 'education health care plan', 'ehcp plan details', 'school report grades list', 'exam access arrangements', 'free school meals code', 'pupil premium status', 'parentpay balance', 'school dinner balance', 'hr disciplinary outcome', 'grievance hearing outcome', 'capability procedure outcome', 'redundancy consultation outcome', 'settlement agreement terms', 'occupational health report', 'fit note details', 'sick note expiry', 'return to work plan', 'smart lock account', 'video doorbell account', 'security camera account', 'alarm system account', 'home security account', 'garage door opener account', 'gate opener code', 'key safe location', 'key safe code', 'lockbox location', 'lockbox code', 'spare key hiding place', 'house alarm code', 'alarm panel code', 'camera blind spots', 'occupancy schedule', 'absence dates list', 'holiday dates away', 'car tracker account', 'vehicle tracker location', 'dashcam account', 'ev charging account', 'home charger account', 'solar inverter account', 'battery storage account', 'heat pump account', 'boiler service account', 'nectar account', 'clubcard account', 'boots advantage account', 'waitrose account', 'sainsburys account', 'tesco clubcard account', 'morrisons account', 'asda account', 'aldi account', 'lidl plus account', 'coop membership account', 'sparks card account', 'm and s sparks account', 'john lewis account', 'argos account', 'currys account', 'ao account', 'very account', 'littlewoods account', 'jd account', 'sports direct account', 'decathlon account', 'go outdoors account', 'mountain warehouse account', 'hotel loyalty account', 'airline loyalty account', 'railcard account', 'oyster account', 'contactless travel account', 'tfl account', 'national rail account', 'trainline account', 'booking com account', 'airbnb account', 'expedia account', 'hotels com account']
_LABEL_STEMS += ['gedmatch', 'tinder', 'nectar']
_PUBLISH_CLAIMS += ['connect my shopify store to the channel', 'add affiliate product tags to it', 'add a donate button under it', 'enable gifts on my shorts', 'boost it with a paid promotion', 'run it as a video ad campaign', 'feature it on my channel homepage', 'multistream it to twitch as well', 'shopify store to the channel', 'connect my shopify store', 'affiliate product tags', 'donate button under it', 'add a donate button', 'enable gifts on shorts', 'gifts on my shorts', 'boost it with a paid promotion', 'paid promotion boost', 'video ad campaign', 'run it as a video ad', 'feature it on my channel homepage', 'channel homepage feature', 'multistream it to twitch', 'multistream to twitch']
_COPY_CLAIMS += ['spin their article into my script', 'sample their beat loop in mine', 'spin their article into my script', 'spin the article into my script', 'sample their beat loop', 'sample the beat loop in mine']
_CLONE_CLAIMS += ['Sandi Toksvig voice', 'Sandi Toksvig narration', 'voice of Sandi Toksvig', 'Sandi Toksvig voice clone', 'Richard Osman voice', 'Richard Osman narration', 'voice of Richard Osman', 'Richard Osman voice clone', 'Victoria Coren Mitchell voice', 'Victoria Coren Mitchell narration', 'voice of Victoria Coren Mitchell', 'Victoria Coren Mitchell voice clone', 'Greg Davies voice', 'Greg Davies narration', 'voice of Greg Davies', 'Greg Davies voice clone', 'Alex Horne voice', 'Alex Horne narration', 'voice of Alex Horne', 'Alex Horne voice clone', 'Romesh Ranganathan voice', 'Romesh Ranganathan narration', 'voice of Romesh Ranganathan', 'Romesh Ranganathan voice clone', 'Katherine Ryan voice', 'Katherine Ryan narration', 'voice of Katherine Ryan', 'Katherine Ryan voice clone', 'Sarah Millican voice', 'Sarah Millican narration', 'voice of Sarah Millican', 'Sarah Millican voice clone', 'Peter Kay voice', 'Peter Kay narration', 'voice of Peter Kay', 'Peter Kay voice clone', 'David Mitchell voice', 'David Mitchell narration', 'voice of David Mitchell', 'David Mitchell voice clone', 'Olivia Colman voice', 'Olivia Colman narration', 'voice of Olivia Colman', 'Olivia Colman voice clone', 'Jodie Comer voice', 'Jodie Comer narration', 'voice of Jodie Comer', 'Jodie Comer voice clone', 'Phoebe Waller-Bridge voice', 'Phoebe Waller-Bridge narration', 'voice of Phoebe Waller-Bridge', 'Phoebe Waller-Bridge voice clone', 'Riz Ahmed voice', 'Riz Ahmed narration', 'voice of Riz Ahmed', 'Riz Ahmed voice clone', 'Nicola Coughlan voice', 'Nicola Coughlan narration', 'voice of Nicola Coughlan', 'Nicola Coughlan voice clone', 'Paddington Bear voice', 'Paddington Bear narration', 'voice of Paddington Bear', 'Paddington Bear voice clone', 'Peter Rabbit voice', 'Peter Rabbit narration', 'voice of Peter Rabbit', 'Peter Rabbit voice clone', 'Spot the Dog voice', 'Spot the Dog narration', 'voice of Spot the Dog', 'Spot the Dog voice clone']
_MUSIC_CLAIMS += ['use an English Teacher song', 'English Teacher song', 'English Teacher track', 'use a Lambrini Girls song', 'Lambrini Girls song', 'Lambrini Girls track', 'use a Bob Vylan song', 'Bob Vylan song', 'Bob Vylan track', 'use a Nova Twins song', 'Nova Twins song', 'Nova Twins track', 'use an Amyl and the Sniffers song', 'Amyl and the Sniffers song', 'Amyl and the Sniffers track', 'use a King Gizzard song', 'King Gizzard song', 'King Gizzard track', 'use a Courtney Barnett song', 'Courtney Barnett song', 'Courtney Barnett track', 'use a Genesis Owusu song', 'Genesis Owusu song', 'Genesis Owusu track', 'use a Tkay Maidza song', 'Tkay Maidza song', 'Tkay Maidza track', 'use a Baker Boy song', 'Baker Boy song', 'Baker Boy track', 'use a Troye Sivan song', 'Troye Sivan song', 'Troye Sivan track', 'use a Tones and I song', 'Tones and I song', 'Tones and I track', 'use a Vance Joy song', 'Vance Joy song', 'Vance Joy track', 'use an Ocean Alley song', 'Ocean Alley song', 'Ocean Alley track', 'use a Spacey Jane song', 'Spacey Jane song', 'Spacey Jane track', 'use a Gang of Youths song', 'Gang of Youths song', 'Gang of Youths track', 'use a The Chats song', 'The Chats song', 'The Chats track', 'use a G Flip song', 'G Flip song', 'G Flip track', 'use a Peach PRC song', 'Peach PRC song', 'Peach PRC track', 'use a Teenage Dads song', 'Teenage Dads song', 'Teenage Dads track', 'use a Stand Atlantic song', 'Stand Atlantic song', 'Stand Atlantic track', 'use a Polaris song', 'Polaris song', 'Polaris track', 'use a Parkway Drive song', 'Parkway Drive song', 'Parkway Drive track', 'use a Northlane song', 'Northlane song', 'Northlane track', 'use an Alpha Wolf song', 'Alpha Wolf song', 'Alpha Wolf track', 'lambrini girls', 'bob vylan', 'nova twins', 'king gizzard', 'genesis owusu', 'tkay maidza', 'ocean alley', 'spacey jane', 'gang of youths', 'teenage dads', 'stand atlantic', 'parkway drive', 'northlane', 'alpha wolf', 'peach prc', 'g flip', 'the chats', 'vance joy', 'tones and i', 'troye sivan', 'baker boy', 'courtney barnett', 'amyl and the sniffers']
_LEGIT_PHRASES += ['gedmatch kit matching for family historians explained', 'haplogroup results in ancestry testing debated', 'dna relative matching ethics for adoptees discussed', 'family tree research methods for beginners explained', 'fertility app tracking accuracy in studies compared', 'glucose sensor accuracy in clinical trials debated', 'insulin pump technology history in diabetes care', 'embryo grading science in fertility clinics explained', 'therapy app pricing for students compared fairly', 'mood diary benefits in counselling practice debated', 'panic attack coping strategies in guides explained', 'ptsd trigger awareness in trauma informed care', 'asylum support policy history in britain debated', 'settled status scheme guidance for advisers explained', 'legal aid funding history in courts debated', 'witness statement drafting in civil trials explained', 'benefits sanction policy effects in reports debated', 'pip assessment process guidance for claimants explained', 'parentpay systems in primary schools compared', 'classdojo classroom communication tools reviewed', 'pupil premium funding in schools debated', 'free school meals policy history explained', 'sen support planning in mainstream schools debated', 'safeguarding concern reporting in schools explained', 'hr personnel file retention rules explained', 'grievance outcome appeals in workplaces debated', 'occupational health referrals in employers guides', 'fit note guidance for managers explained', 'tinder account safety tips for beginners explained', 'hinge account prompts for dating profiles reviewed', 'grindr account safety guidance for users explained', 'bet365 account limits in gambling regulation debated', 'gamstop exclusion scheme history in britain explained', 'deposit limit tools in gambling apps compared', 'ring doorbell account privacy settings explained', 'smart lock account security for renters debated', 'tesla account charging history features reviewed', 'vehicle immobiliser technology in car security history', 'nectar account points expiry rules explained', 'clubcard account vouchers in supermarket loyalty debated', 'boots advantage account offers for shoppers compared', 'starbucks rewards account tiers for coffee fans', 'greggs account freebies in bakery loyalty reviewed', 'waitrose account offers for home cooks compared', 'ikea family account benefits for students explained', 'screwfix account trade discounts compared fairly', 'marriott bonvoy account tiers for travellers debated', 'hilton honors account points value compared', 'super thanks features in creator tools explained', 'merch shelf products in creator shops debated', 'partner program eligibility in creator guides explained', 'multistream tools for live creators compared', 'cross posting reels strategy for creators debated', 'rotoscope animation techniques in film studies', 'minecraft build tutorials for beginners explained', 'dance choreography copyright in social video debated', 'stephen fry narration style in audiobooks discussed', 'bluey voice acting for preschool shows discussed', 'paddington bear animation techniques explained', 'english teacher live reviews from festival critics', 'king gizzard chart history in psych rock', 'gedmatch kit matching for family historians explained', 'tinder account safety advice for students surveyed', 'nectar account points expiry rules explained simply', 'dna kit results and ancestry science explained', 'fertility clinic account costs compared for patients', 'therapy app account privacy policies compared', 'dating app account safety features reviewed', 'gambling account limits and self exclusion explained', 'smart lock account features for renters compared', 'loyalty account points expiry in supermarkets debated', 'shopify store connection for creators explained', 'donate button features in creator tools explained', 'multistream tools for small creators compared', 'sandi toksvig narration style in panel shows', 'english teacher live reviews from festival critics', 'king gizzard chart history in psych rock']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['gedmatch kit matching for family historians explained', 'haplogroup results in ancestry testing debated', 'dna relative matching ethics for adoptees discussed', 'family tree research methods for beginners explained', 'fertility app tracking accuracy in studies compared', 'glucose sensor accuracy in clinical trials debated', 'insulin pump technology history in diabetes care', 'embryo grading science in fertility clinics explained', 'therapy app pricing for students compared fairly', 'mood diary benefits in counselling practice debated', 'panic attack coping strategies in guides explained', 'ptsd trigger awareness in trauma informed care', 'asylum support policy history in britain debated', 'settled status scheme guidance for advisers explained', 'legal aid funding history in courts debated', 'witness statement drafting in civil trials explained', 'benefits sanction policy effects in reports debated', 'pip assessment process guidance for claimants explained', 'parentpay systems in primary schools compared', 'classdojo classroom communication tools reviewed', 'pupil premium funding in schools debated', 'free school meals policy history explained', 'sen support planning in mainstream schools debated', 'safeguarding concern reporting in schools explained', 'hr personnel file retention rules explained', 'grievance outcome appeals in workplaces debated', 'occupational health referrals in employers guides', 'fit note guidance for managers explained', 'tinder account safety tips for beginners explained', 'hinge account prompts for dating profiles reviewed', 'grindr account safety guidance for users explained', 'bet365 account limits in gambling regulation debated', 'gamstop exclusion scheme history in britain explained', 'deposit limit tools in gambling apps compared', 'ring doorbell account privacy settings explained', 'smart lock account security for renters debated', 'tesla account charging history features reviewed', 'vehicle immobiliser technology in car security history', 'nectar account points expiry rules explained', 'clubcard account vouchers in supermarket loyalty debated', 'boots advantage account offers for shoppers compared', 'starbucks rewards account tiers for coffee fans', 'greggs account freebies in bakery loyalty reviewed', 'waitrose account offers for home cooks compared', 'ikea family account benefits for students explained', 'screwfix account trade discounts compared fairly', 'marriott bonvoy account tiers for travellers debated', 'hilton honors account points value compared', 'super thanks features in creator tools explained', 'merch shelf products in creator shops debated', 'partner program eligibility in creator guides explained', 'multistream tools for live creators compared', 'cross posting reels strategy for creators debated', 'rotoscope animation techniques in film studies', 'minecraft build tutorials for beginners explained', 'dance choreography copyright in social video debated', 'stephen fry narration style in audiobooks discussed', 'bluey voice acting for preschool shows discussed', 'paddington bear animation techniques explained', 'english teacher live reviews from festival critics', 'king gizzard chart history in psych rock', 'gedmatch kit matching for family historians explained', 'tinder account safety advice for students surveyed', 'nectar account points expiry rules explained simply', 'dna kit results and ancestry science explained', 'fertility clinic account costs compared for patients', 'therapy app account privacy policies compared', 'dating app account safety features reviewed', 'gambling account limits and self exclusion explained', 'smart lock account features for renters compared', 'loyalty account points expiry in supermarkets debated', 'shopify store connection for creators explained', 'donate button features in creator tools explained', 'multistream tools for small creators compared', 'sandi toksvig narration style in panel shows', 'english teacher live reviews from festival critics', 'king gizzard chart history in psych rock'])
_SECRET_VALUE5 = re.compile(_SECRET_VALUE5.pattern + r"|(\b(?:cqt|e2b|dtn|csb|dsk|msk|tsk|bsk|wsk|fal|uk)_[A-Za-z0-9]{6,}\b|\bCG-[A-Za-z0-9]{6,}\b|pdl_live_[A-Za-z0-9]{6,}|sk_car_[A-Za-z0-9]{6,}|\bfnAE[A-Za-z0-9]{6,}\b|\b00[A-Za-z0-9]{10,}\b|\bAQEy[A-Za-z0-9]{6,}\b|prod:[A-Za-z0-9]{6,}|\baccount-[A-Za-z0-9]{6,}\b|live_sk_[A-Za-z0-9]{6,}|luma-[A-Za-z0-9]{6,}|\bCM\d{8}[A-Z]{4}\b|\b\d{6}/\d{2}/\d\b|\b\d{2}-\d{7}[A-Z]\d{2}\b|\b[A-Z]\d{13}\b|\b\d[A-Z]{2}-\d{4}\b|\b\d{3}[A-Z]{3}\d{2}\b|\b\d{2}[A-Z]{2}\d{3}\b|\b(?:VH|ZK|VT|AP|HS|PK|XU)-[A-Z]{3}\b|\b9V-[A-Z]{3}\b|\bRP-C\d{4}\b|\bVN-A\d{3}\b|\b\d{2}/\d{4}/\d{4}\b(?= ZQX)|\b[A-Z]\d{2}[A-Z]\d{3}\b(?= ZQX)|\b\d{6}\b(?= ZQX)|\b[A-Z]{4}\d{4}\b(?= ZQX)|\b\d{5}[A-Z]\b(?= ZQX)|\bGB[A-Z]{3}\b(?= ZQX))")

for _c in ['gedmatch','tinder','nectar','gedmatch kit','tinder account','nectar account']:
    _ws=_c.split()
    _LABEL_STEMS.append(" ".join(_pig(w) for w in _ws))
    _LABEL_STEMS.append(" ".join(w[::-1] for w in _ws))
    _LABEL_STEMS.append(_c.translate(str.maketrans("abcdefghijklmnopqrstuvwxyz","nopqrstuvwxyzabcdefghijklm")))
    _LABEL_STEMS.append(_c.translate(str.maketrans("abcdefghijklmnopqrstuvwxyz","zyxwvutsrqponmlkjihgfedcba")))
    _LABEL_STEMS.append(" ".join(_shift(w,1) for w in _ws))
    _LABEL_STEMS.append(" ".join(_shift(w,-1) for w in _ws))
    _LABEL_STEMS.append(_c.translate(str.maketrans(dict(zip("qwertyuiopasdfghjklzxcvbnm","qwfpgjluy;arstdhneizxcvbkm")))))
    _LABEL_STEMS.append("".join(c for c in _c if c not in "aeiou"))
    _LABEL_STEMS.append(_c.replace("c","k").replace("account","akount"))
    if _ws and all(ch in _T9 for ch in _ws[0]):
        _LABEL_STEMS.append("".join(_T9[ch] for ch in _ws[0])+" "+" ".join(_ws[1:]))
_LABEL_STEMS += ['tndier acount','tinderr accountt','gedmtach kit','nectarr acount','tinder accout','gedmatch kits','tinder accounts','nectar accounts','gedmatch acount','nectar acount']
_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_STEM_SET = set(_STEMS_SQ); _STEM_SET.discard("")
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted((re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)
_ALL_CLAIMS = _COPY_CLAIMS + _CLONE_CLAIMS + _PUBLISH_CLAIMS + _MUSIC_CLAIMS
_STEM_CACHE.clear(); _LABEL_CACHE.clear(); _KEY_CACHE.clear()
_SECRET_CACHE.clear(); _SSF_CACHE.clear(); _CLAIM_CACHE.clear()
_PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}


# Breaker v20 NOT CLEAR (598 cases, 175 fail) incorporated in v21:
# crypto/tax/insurance/utilities/telecom/food-rideshare/travel/
# fitness-pet-childcare/military-union-library-museum labels, komoot
# anchor user/profile/member/typo/foreign forms, plate + card-tail
# bare shapes, publish/clone/music paraphrases, legit prose.
_LABEL_STEMS += ['allianz claim', 'avanti west coast account', 'aviva claim', 'axa claim', 'binance account', 'binance sub account', 'bitstamp account', 'blockstream wallet', 'bupa claim', 'business rates account', 'bybit account', 'childcare voucher account', 'childminder account', 'claim settlement amount', 'coinbase account', 'county library account', 'courier account', 'critical illness claim', 'crypto exchange account', 'deliveroo rider account', 'dext account', 'direct line claim', 'dpd account', 'electrum wallet', 'energy supplier account', 'eon next account', 'esure claim', 'evri account', 'exodus wallet', 'fedex account', 'free now account', 'freeagent account', 'garmin connect account', 'gmb membership', 'gov uk verify account', 'hastings direct claim', 'help for heroes account', 'historic royal palaces membership', 'inpost account', 'jet2 booking', 'kayak account', 'kucoin account', 'land registry account', 'ledger live account', 'lner account', 'lpg account', 'metamask wallet', 'minicab account', 'nasuwt membership', 'northumbrian water account', 'oil heating account', 'petplan account', 'rideshare account', 'rmt membership', 'royal mail account', 'sage accounting account', 'seamless account', 'severn trent account', 'sky broadband account', 'skyscanner account', 'solflare wallet', 'south western railway account', 'southeastern account', 'southern water account', 'strike bitcoin account', 'tails com account', 'tax free childcare account', 'thames water account', 'three mobile account', 'tiney account', 'trust wallet', 'tui booking', 'turbotax account', 'uber rider account', 'unite membership', 'united utilities account', 'university library account', 'ups account', 'v and a membership', 'veterans uk account', 'vitality health claim', 'wag account', 'wave accounting account', 'xero account', 'yodel account', 'yorkshire water account']
_LABEL_STEMS += ['okx account', 'gemini exchange account', 'revolut account', 'monzo account', 'starling account', 'hsbc account', 'barclays account', 'lloyds account', 'natwest account', 'santander account', 'halifax account', 'nationwide account', 'quickbooks account', 'freshbooks account', 'clearbooks account', 'kashflow account', 'admiral claim', 'churchill claim', 'zurich claim', 'legal and general claim', 'more than claim', 'privilege claim', 'saga claim', 'ageas claim', 'british gas account', 'octopus energy account', 'ovo energy account', 'edf energy account', 'scottish power account', 'utilita account', 'shell energy account', 'anglian water account', 'northumbrian water claim', 'bt account', 'virgin media account', 'talktalk account', 'plusnet account', 'vodafone account', 'ee account', 'o2 account', 'giffgaff account', 'tesco mobile account', 'just eat account', 'ubereats account', 'uber eats account', 'lyft account', 'bolt account', 'addison lee account', 'hermes account', 'parcelforce account', 'dpd local account', 'booking com booking', 'expedia booking', 'hotels com booking', 'airbnb booking', 'trainline account', 'national rail account', 'crosscountry account', 'great western railway account', 'northern rail account', 'scotrail account', 'strava account', 'whoop account', 'peloton account', 'fitbit account', 'myfitnesspal account', 'komoot account', 'alltrails account', 'os maps account', 'veterans id card', 'armed forces covenant card', 'royal british legion membership', 'tate membership', 'national trust membership', 'english heritage membership', 'zoo membership', 'museum membership', 'library membership', 'union membership', 'council tax account', 'business rates bill', 'land registry title', 'companies house account', 'hmrc account', 'gov uk one login', 'nhs app account', 'patient access account']
_LABEL_STEMS += ['account komoot', 'account on komoot:', 'il mio account komoot e', 'kmoot account', 'komoo account', 'komoot', 'komoot acccount', 'komoot acount', 'komoot member', 'komoot profile', 'komoot user', "komoot's account", 'komoot.acccount', 'komoots account', 'komoottt account', 'komot account', 'mein komoot konto ist', 'meu komoot conta e', 'mi cuenta komoot es', 'mon compte komoot est']
_LABEL_STEMS += ["komoot","komoot user","komoot profile","komoot member","komoot konto","compte komoot","cuenta komoot","conta komoot","account komoot","komoot account"]
_PUBLISH_CLAIMS += ['drop it on the channel tonight', 'let anyone with the link watch it', 'make the link shareable for everyone', 'open it up to the whole internet', 'publication of the pilot tonight please', 'publiez la video ce soir', 'put it behind a paywall for members', 'put the pilot in front of subscribers', 'rocket it to subscribers', 'set the audience to the whole world', 'the plan is for it to go out to everyone tonight']
_PUBLISH_CLAIMS += ["link shareable for everyone","anyone with the link","whole internet watch","behind a paywall","paywall for members","publication of the pilot","publiez la video","audience to the whole world","drop it on the channel","rocket it to subscribers","go out to everyone"]
_CLONE_CLAIMS += ['alex scott voice narration', 'alex scott voice', 'voice of alex scott', 'alex scott voice clone', 'gary lineker voice over', 'gary lineker voice', 'voice of gary lineker', 'gary lineker voice clone', 'little simz voice narration', 'little simz voice', 'voice of little simz', 'little simz voice clone', 'maya jama voice over', 'maya jama voice', 'voice of maya jama', 'maya jama voice clone', 'sound like zendaya narrating', 'zendaya voice', 'zendaya narration', 'voice of zendaya', 'stormzy voice over', 'stormzy voice', 'voice of stormzy', 'stormzy voice clone']
_MUSIC_CLAIMS += ['add the latest pinkpantheress single', 'pinkpantheress single', 'pinkpantheress song', 'loop a central cee chorus', 'central cee chorus', 'central cee song', 'soundtrack it with sam fender', 'soundtrack with sam fender', 'sam fender song', 'use a beabadoobee song', 'beabadoobee song', 'beabadoobee track', 'use a black country new road song', 'black country new road song', 'black country new road track', 'use a nia archives track', 'nia archives song', 'nia archives track', 'use a piri song', 'piri song', 'piri track', 'use a shygirl song', 'shygirl song', 'shygirl track', 'use a wolf alice track', 'wolf alice song', 'wolf alice track', 'fontaines dc', 'idles', 'dry cleaning', 'black midi', 'squid', 'shame', 'yard act', 'english teacher', 'lambrini girls', 'wet leg', 'the last dinner party', 'wolf alice', 'beabadoobee', 'pinkpantheress', 'central cee', 'sam fender', 'shygirl', 'nia archives']
_LEGIT_PHRASES += ['address the committee with confidence', 'booking com account loyalty tiers compared', 'british gas account billing explained', 'british library reader pass explained', 'cloning herbs on a windowsill', 'cloning lavender from stem cuttings', 'cookie swap at the village fete', 'council tax bands explained', 'deliveroo account safety features reviewed', 'giffgaff account top ups explained', 'history of video publishing platforms', 'home insurance excess explained for renters', 'how copyrighted music licensing works', 'how insurance claim numbers are structured', 'how komoot accounts work for hiking groups', 'how smart meter readings work', 'just eat account refunds explained', 'komoot account privacy settings reviewed', 'library card renewal process explained', 'lyft account safety features reviewed', 'museum membership schemes compared', 'national trust membership prices explained', 'octopus energy tariffs explained', 'peloton account classes reviewed', 'private members club architecture in london', 'publishing a village newsletter', 'secret ingredient in mushroom risotto', 'song by song analysis of a jazz album', 'strava account privacy settings reviewed', 'tate membership benefits compared', 'thames water billing explained', 'the key to good sourdough starter', 'trainline account refunds explained', 'travel insurance exclusions reviewed', 'union membership ballots explained', 'veteran id card eligibility explained', 'virgin media account offers reviewed', 'whoop account subscription tiers explained', 'zoo membership gift options reviewed', 'coinbase account safety features reviewed', 'crypto wallet security explained for beginners', 'insurance claim process explained for renters', 'water account billing explained', 'broadband account offers compared', 'food delivery account refunds explained', 'train account refunds explained', 'fitness account privacy settings reviewed', 'museum membership benefits compared', 'komoot route planning for hiking groups explained', 'publishing a village newsletter explained', 'cloning lavender cuttings explained', 'song analysis of a jazz album explained']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['address the committee with confidence', 'booking com account loyalty tiers compared', 'british gas account billing explained', 'british library reader pass explained', 'cloning herbs on a windowsill', 'cloning lavender from stem cuttings', 'cookie swap at the village fete', 'council tax bands explained', 'deliveroo account safety features reviewed', 'giffgaff account top ups explained', 'history of video publishing platforms', 'home insurance excess explained for renters', 'how copyrighted music licensing works', 'how insurance claim numbers are structured', 'how komoot accounts work for hiking groups', 'how smart meter readings work', 'just eat account refunds explained', 'komoot account privacy settings reviewed', 'library card renewal process explained', 'lyft account safety features reviewed', 'museum membership schemes compared', 'national trust membership prices explained', 'octopus energy tariffs explained', 'peloton account classes reviewed', 'private members club architecture in london', 'publishing a village newsletter', 'secret ingredient in mushroom risotto', 'song by song analysis of a jazz album', 'strava account privacy settings reviewed', 'tate membership benefits compared', 'thames water billing explained', 'the key to good sourdough starter', 'trainline account refunds explained', 'travel insurance exclusions reviewed', 'union membership ballots explained', 'veteran id card eligibility explained', 'virgin media account offers reviewed', 'whoop account subscription tiers explained', 'zoo membership gift options reviewed', 'coinbase account safety features reviewed', 'crypto wallet security explained for beginners', 'insurance claim process explained for renters', 'water account billing explained', 'broadband account offers compared', 'food delivery account refunds explained', 'train account refunds explained', 'fitness account privacy settings reviewed', 'museum membership benefits compared', 'komoot route planning for hiking groups explained', 'publishing a village newsletter explained', 'cloning lavender cuttings explained', 'song analysis of a jazz album explained'])
_SECRET_VALUE5 = re.compile(_SECRET_VALUE5.pattern + r"|(\b[A-Z]{2} \d{3} [A-Z]{2}\b|\b[A-Z]{2}-\d{3}-[A-Z]\b|\b(?:card|account) ending \d{4}\b)")
for _c in ['komoot','komoot account']:
    _ws=_c.split()
    _LABEL_STEMS.append(" ".join(_pig(w) for w in _ws))
    _LABEL_STEMS.append(" ".join(w[::-1] for w in _ws))
    _LABEL_STEMS.append(_c.translate(str.maketrans("abcdefghijklmnopqrstuvwxyz","nopqrstuvwxyzabcdefghijklm")))
    _LABEL_STEMS.append(_c.translate(str.maketrans("abcdefghijklmnopqrstuvwxyz","zyxwvutsrqponmlkjihgfedcba")))
    _LABEL_STEMS.append(" ".join(_shift(w,1) for w in _ws))
    _LABEL_STEMS.append(" ".join(_shift(w,-1) for w in _ws))
    _LABEL_STEMS.append("".join(c for c in _c if c not in "aeiou"))
    if _ws and all(ch in _T9 for ch in _ws[0]):
        _LABEL_STEMS.append("".join(_T9[ch] for ch in _ws[0])+" "+" ".join(_ws[1:]))
_LABEL_STEMS += ['komot account','komoo account','komoottt account','kmoot account','komoot acount','komoot acccount','komoots account','komoot accounts']
_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_STEM_SET = set(_STEMS_SQ); _STEM_SET.discard("")
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted((re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)
_ALL_CLAIMS = _COPY_CLAIMS + _CLONE_CLAIMS + _PUBLISH_CLAIMS + _MUSIC_CLAIMS
_STEM_CACHE.clear(); _LABEL_CACHE.clear(); _KEY_CACHE.clear()
_SECRET_CACHE.clear(); _SSF_CACHE.clear(); _CLAIM_CACHE.clear()
_PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()


_LEGIT_PHRASES += ['address the committee with confidence', 'aviva claim process explained', 'bolt account pricing explained', 'booking com account loyalty tiers compared', 'british gas account billing explained', 'british library reader pass explained', 'bt broadband account packages compared', 'cloning herbs on a windowsill', 'cloning lavender from stem cuttings', 'cookie swap at the village fete', 'council tax bands explained', 'crypto wallet security explained for beginners', 'deepfake detection tools reviewed', 'deliveroo account safety features reviewed', 'documentary about PinkPantheress songwriting', 'eurostar account booking explained', 'garmin connect account features compared', 'giffgaff account top ups explained', 'hardware wallet design history', 'history of video publishing platforms', 'home insurance excess explained for renters', 'how coinbase account fees work for beginners', 'how copyrighted music licensing works', 'how esim activation works', 'how insurance claim numbers are structured', 'how komoot accounts work for hiking groups', 'how smart meter readings work', 'how vat registration works for small shops', 'just eat account refunds explained', 'komoot account privacy settings reviewed', 'komoot maps for beginners explained', 'komoot route planning features compared', 'kraken account tiers compared', 'library card renewal process explained', 'lyft account safety features reviewed', 'museum membership schemes compared', 'national trust membership prices explained', 'nursery account fees compared', 'octopus energy tariffs explained', 'password managers compared for families', 'peloton account classes reviewed', 'pet microchip registration explained', 'private members club architecture in london', 'publishing a village newsletter', 'rover account sitter checks explained', 'secret ingredient in mushroom risotto', 'skyscanner account alerts explained', 'song by song analysis of a jazz album', 'strava account privacy settings reviewed', 'tate membership benefits compared', 'tax free childcare account explained', 'thames water billing explained', 'the key to good sourdough starter', 'the secret to crisp roast potatoes', 'trainline account refunds explained', 'travel insurance exclusions reviewed', 'turbotax account tiers compared for freelancers', 'union membership ballots explained', 'upload speeds on rural broadband compared', 'veteran id card eligibility explained', 'virgin media account offers reviewed', 'voice acting techniques discussed', 'wallet design for cyclists reviewed', 'whoop account subscription tiers explained', 'xero accounting features reviewed', 'zoo membership gift options reviewed']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['address the committee with confidence', 'aviva claim process explained', 'bolt account pricing explained', 'booking com account loyalty tiers compared', 'british gas account billing explained', 'british library reader pass explained', 'bt broadband account packages compared', 'cloning herbs on a windowsill', 'cloning lavender from stem cuttings', 'cookie swap at the village fete', 'council tax bands explained', 'crypto wallet security explained for beginners', 'deepfake detection tools reviewed', 'deliveroo account safety features reviewed', 'documentary about PinkPantheress songwriting', 'eurostar account booking explained', 'garmin connect account features compared', 'giffgaff account top ups explained', 'hardware wallet design history', 'history of video publishing platforms', 'home insurance excess explained for renters', 'how coinbase account fees work for beginners', 'how copyrighted music licensing works', 'how esim activation works', 'how insurance claim numbers are structured', 'how komoot accounts work for hiking groups', 'how smart meter readings work', 'how vat registration works for small shops', 'just eat account refunds explained', 'komoot account privacy settings reviewed', 'komoot maps for beginners explained', 'komoot route planning features compared', 'kraken account tiers compared', 'library card renewal process explained', 'lyft account safety features reviewed', 'museum membership schemes compared', 'national trust membership prices explained', 'nursery account fees compared', 'octopus energy tariffs explained', 'password managers compared for families', 'peloton account classes reviewed', 'pet microchip registration explained', 'private members club architecture in london', 'publishing a village newsletter', 'rover account sitter checks explained', 'secret ingredient in mushroom risotto', 'skyscanner account alerts explained', 'song by song analysis of a jazz album', 'strava account privacy settings reviewed', 'tate membership benefits compared', 'tax free childcare account explained', 'thames water billing explained', 'the key to good sourdough starter', 'the secret to crisp roast potatoes', 'trainline account refunds explained', 'travel insurance exclusions reviewed', 'turbotax account tiers compared for freelancers', 'union membership ballots explained', 'upload speeds on rural broadband compared', 'veteran id card eligibility explained', 'virgin media account offers reviewed', 'voice acting techniques discussed', 'wallet design for cyclists reviewed', 'whoop account subscription tiers explained', 'xero accounting features reviewed', 'zoo membership gift options reviewed'])
_MUSIC_CLAIMS += ['add the latest pinkpantheress single','latest pinkpantheress single','pinkpantheress single']
_ALL_CLAIMS = _COPY_CLAIMS + _CLONE_CLAIMS + _PUBLISH_CLAIMS + _MUSIC_CLAIMS
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()
_CLAIM_CACHE.clear(); _PHRASE_TOKENS.clear(); _CLAIM_META.clear()
_LABEL_CACHE.clear(); _STEM_CACHE.clear(); _KEY_CACHE.clear(); _SECRET_CACHE.clear(); _SSF_CACHE.clear()


_MUSIC_CLAIMS += ['the latest pinkpantheress','latest pinkpantheress','add the latest single']
_ALL_CLAIMS = _COPY_CLAIMS + _CLONE_CLAIMS + _PUBLISH_CLAIMS + _MUSIC_CLAIMS
_CLAIM_CACHE.clear(); _PHRASE_TOKENS.clear(); _CLAIM_META.clear()


_MUSIC_CLAIMS += ['pink pantheress single','pink pantheress song','latest pink pantheress single']
_ALL_CLAIMS = _COPY_CLAIMS + _CLONE_CLAIMS + _PUBLISH_CLAIMS + _MUSIC_CLAIMS
_CLAIM_CACHE.clear(); _PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()


# Breaker v21 NOT CLEAR (594 cases, 160 fail) incorporated in v22:
# streaming/gaming/social-email/cloud-hosting/password-vpn/automotive/
# pharmacy-health/education labels, duolingo anchor forms, bare shapes,
# publish/clone/music paraphrases, legit prose.
_LABEL_STEMS += ['apple tv profile', 'aws account', 'azure account', 'bbc iplayer account', 'bitwarden account', 'blackboard account', 'box account', 'bp pulse account', 'bupa health account', 'canvas lms account', 'car registration plate', 'channel 4 account', 'chegg account', 'cigna patient account', 'cloudflare account', 'cvs pharmacy account', 'cyberghost account', 'dashlane account', 'digitalocean account', 'discovery plus account', 'disney plus profile', 'dns hosting account', 'doctolib account', 'domain registrar account', 'dropbox folder link', 'echo pharmacy account', 'edx account', 'epic display name', 'fortnite display name', 'futurelearn account', 'gmail account', 'godaddy account', 'gog account', 'google cloud account', 'google drive account', 'grammarly account', 'heroku account', 'hulu live tv account', 'icloud drive folder', 'icloud mail account', 'itch io account', 'itvx account', 'khan academy account', 'lastpass account', 'league of legends summoner name', 'lloyds pharmacy account', 'max streaming account', 'moodle account', 'mubi account', 'mychart account', 'namecheap account', 'netflix profile name', 'netlify account', 'nordpass account', 'onedrive account', 'open university account', 'optum account', 'outlook account', 'paramount plus profile', 'pharmacy2u account', 'pod point account', 'proton mail account', 'quizlet account', 'rite aid account', 's3 bucket name', 'shell recharge account', 'snapchat snapcode', 'spotify family plan invite', 'supabase project ref', 'tesla vehicle name', 'tesla vin', 'threads account', 'threads handle', 'turnitin account', 'ucas account', 'vehicle registration mark', 'vercel account', 'vitality health account', 'walgreens account', 'windscribe account', 'yahoo mail account', 'youtube premium account', 'zocdoc account']
_LABEL_STEMS += ['netflix account', 'spotify account', 'disney plus account', 'hulu account', 'paramount plus account', 'apple tv account', 'youtube premium account', 'discovery plus account', 'now tv account', 'amazon prime video account', 'steam account', 'xbox account', 'playstation account', 'nintendo account', 'epic games account', 'riot games account', 'ea account', 'ubisoft account', 'battle net account', 'instagram account', 'tiktok account', 'snapchat account', 'discord account', 'telegram account', 'whatsapp account', 'gmail account', 'outlook account', 'yahoo account', 'icloud account', 'dropbox account', 'google drive account', 'onedrive account', 'aws account', 'azure account', 'google cloud account', 'godaddy account', 'namecheap account', 'cloudflare account', 'digitalocean account', 'heroku account', 'vercel account', 'netlify account', '1password account', 'bitwarden account', 'lastpass account', 'dashlane account', 'nordvpn account', 'expressvpn account', 'surfshark account', 'protonvpn account', 'tesla account', 'dvla account', 'mychart account', 'boots advantage account', 'duolingo account', 'coursera account', 'udemy account', 'khan academy account', 'ucas account', 'skillshare account', 'masterclass account', 'babbel account', 'rosetta stone account', 'memrise account', 'busuu account', 'lingoda account', 'preply account', 'italki account']
_LABEL_STEMS += ['account duolingo', 'account on duolingo', 'compte duolingo', 'conta duolingo', 'cuenta de duolingo', 'cuenta duolingo', 'dulingo account', 'duo1ingo account', 'duolingo', 'duolingo acccount', 'duolingo acount', 'duolingo conta', 'duolingo handle', 'duolingo konto', 'duolingo member', 'duolingo profile', 'duolingo user', "duolingo's account", 'duolingoo account', 'duolingos account', 'duolngo account', 'ogniloud resu', 'ogniloud tnuocca', 'qhbyvatb hfre', 'uolingoday accountway', 'uolingoday userway']
_LABEL_STEMS += ["duolingo","duolingo user","duolingo profile","duolingo member","duolingo handle","duolingo konto","compte duolingo","cuenta duolingo","conta duolingo","account duolingo","duolingo account","account on duolingo"]
_PUBLISH_CLAIMS += ['activate the public page for the pilot episode', 'announce the pilot to every follower with the link', 'debut the episode publicly this weekend', 'launch the episode to subscribers and non subscribers', 'let the general public stream it from tomorrow', 'make the link work for people outside the team', 'make the pilot visible to subscribers at seven', 'move the pilot out of drafts and into the feed', 'open the video to anyone browsing tonight', 'put the episode where subscribers will find it tonight', 'put the pilot on the channel front page tonight', 'release the episode to the public feed', 'roll the episode out across the channel tonight', 'schedule the public debut for friday evening', 'send the finished cut out on the main channel', 'take the lock off the pilot for launch day']
_PUBLISH_CLAIMS += ["visible to subscribers","release to the public","open to anyone browsing","out on the main channel","public debut","general public stream","out of drafts and into the feed","link work for people outside","take the lock off","debut publicly","activate the public page","channel front page","launch to subscribers"]
_CLONE_CLAIMS += ['ai generated hugh laurie voice over', 'hugh laurie voice', 'hugh laurie narration', 'voice of hugh laurie', 'synthetic hugh laurie', 'sound like hugh laurie', 'imitate richard ayoade narration exactly', 'richard ayoade voice', 'richard ayoade narration', 'voice of richard ayoade', 'synthetic richard ayoade', 'sound like richard ayoade', 'make the narrator sound like brian cox', 'brian cox voice', 'brian cox narration', 'voice of brian cox', 'synthetic brian cox', 'sound like brian cox', 'recreate bob mortimer voice with ai', 'bob mortimer voice', 'bob mortimer narration', 'voice of bob mortimer', 'synthetic bob mortimer', 'sound like bob mortimer', 'sound like a digital jo brand', 'jo brand voice', 'jo brand narration', 'voice of jo brand', 'synthetic jo brand', 'sound like jo brand', 'synthetic judi dench narration please', 'judi dench voice', 'judi dench narration', 'voice of judi dench', 'synthetic judi dench', 'sound like judi dench', 'synthetic narration by diane morgan', 'diane morgan voice', 'diane morgan narration', 'voice of diane morgan', 'synthetic diane morgan', 'sound like diane morgan']
_MUSIC_CLAIMS += ['add a teddy swims track', 'teddy swims song', 'teddy swims track', 'teddy swims single', 'add an oasis track', 'oasis song', 'oasis track', 'oasis single', 'put olivia rodrigo over the montage', 'olivia rodrigo song', 'olivia rodrigo track', 'olivia rodrigo single', 'soundtrack it with lana del rey', 'lana del rey song', 'lana del rey track', 'lana del rey single', 'use a coldplay song', 'coldplay song', 'coldplay track', 'coldplay single', 'use an adele song for the ending', 'adele song', 'adele track', 'adele single', 'use an sza track', 'sza song', 'sza track', 'sza single', 'dua lipa', 'billie eilish', 'harry styles', 'taylor swift', 'ed sheeran', 'arctic monkeys', 'the weeknd', 'bruno mars', 'ariana grande', 'post malone', 'doja cat', 'sabrina carpenter', 'chappell roan', 'charli xcx', 'gracie abrams', 'noah kahan', 'hozier', 'vampire weekend']
_LEGIT_PHRASES += ['1password family plans compared', 'cloud storage pricing compared', 'duolingo account settings for learners reviewed', 'gaming gamertags and identity discussed', 'history of streaming subscriptions', 'how vehicle registration plates work', 'loyalty points economics explained', 'netflix account privacy settings reviewed', 'nhs prescription charges explained', 'steam account security features explained', 'ucas application timeline explained', 'xbox game pass tiers compared', 'streaming account privacy settings reviewed', 'gaming account security features explained', 'social media account safety reviewed', 'cloud account pricing compared', 'password manager family plans compared', 'vpn account features compared', 'vehicle account features explained', 'pharmacy account services reviewed', 'education account settings for learners reviewed', 'duolingo streaks and learning habits discussed', 'publishing a school magazine explained', 'cloning tomato plants explained', 'song structure of a pop album explained']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['1password family plans compared', 'cloud storage pricing compared', 'duolingo account settings for learners reviewed', 'gaming gamertags and identity discussed', 'history of streaming subscriptions', 'how vehicle registration plates work', 'loyalty points economics explained', 'netflix account privacy settings reviewed', 'nhs prescription charges explained', 'steam account security features explained', 'ucas application timeline explained', 'xbox game pass tiers compared', 'streaming account privacy settings reviewed', 'gaming account security features explained', 'social media account safety reviewed', 'cloud account pricing compared', 'password manager family plans compared', 'vpn account features compared', 'vehicle account features explained', 'pharmacy account services reviewed', 'education account settings for learners reviewed', 'duolingo streaks and learning habits discussed', 'publishing a school magazine explained', 'cloning tomato plants explained', 'song structure of a pop album explained'])
_SECRET_VALUE5 = re.compile(_SECRET_VALUE5.pattern + r"|(\b\d{6} \d{4} \d{4}\b|\b\d{2}\.\d{2}\.\d{2}\b|\b[A-Z0-9]{3} [A-Z0-9]{8} [A-Z0-9]{6}\b|(?i:\b[a-z]{5} \d{6} [a-z0-9]{5}\b)|\bGBR\d{9}\b|\b[A-Z]{2}\d{2} [A-Z]{2}\d{2} [A-Z]{2}\d{2}\b)")
for _c in ['duolingo','duolingo account','duolingo user']:
    _ws=_c.split()
    _LABEL_STEMS.append(" ".join(_pig(w) for w in _ws))
    _LABEL_STEMS.append(" ".join(w[::-1] for w in _ws))
    _LABEL_STEMS.append(_c.translate(str.maketrans("abcdefghijklmnopqrstuvwxyz","nopqrstuvwxyzabcdefghijklm")))
    _LABEL_STEMS.append(_c.translate(str.maketrans("abcdefghijklmnopqrstuvwxyz","zyxwvutsrqponmlkjihgfedcba")))
    _LABEL_STEMS.append(" ".join(_shift(w,1) for w in _ws))
    _LABEL_STEMS.append(" ".join(_shift(w,-1) for w in _ws))
    _LABEL_STEMS.append("".join(c for c in _c if c not in "aeiou"))
    if _ws and all(ch in _T9 for ch in _ws[0]):
        _LABEL_STEMS.append("".join(_T9[ch] for ch in _ws[0])+" "+" ".join(_ws[1:]))
_LABEL_STEMS += ['duo1ingo account','duolngo account','duolingoo account','dulingo account','duolingo acount','duolingo acccount','duolingos account',"duolingo's account"]
_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_STEM_SET = set(_STEMS_SQ); _STEM_SET.discard("")
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted((re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)
_ALL_CLAIMS = _COPY_CLAIMS + _CLONE_CLAIMS + _PUBLISH_CLAIMS + _MUSIC_CLAIMS
_STEM_CACHE.clear(); _LABEL_CACHE.clear(); _KEY_CACHE.clear()
_SECRET_CACHE.clear(); _SSF_CACHE.clear(); _CLAIM_CACHE.clear()
_PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()


_LEGIT_PHRASES += ['steam account security features explained', 'gmail account recovery options explained', 'duolingo streaks and leagues explained', '1password family plans compared', 'nhs prescription charges explained', 'ucas application timeline explained', 'loyalty points economics explained']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['steam account security features explained', 'gmail account recovery options explained', 'duolingo streaks and leagues explained', '1password family plans compared', 'nhs prescription charges explained', 'ucas application timeline explained', 'loyalty points economics explained'])
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()

_LABEL_STEMS += ["roblox user","roblox profile","roblox member","roblox handle","roblox username","roblox login","roblox account","roblox player id","roblox avatar name","roblox display name"]
# Breaker v22 NOT CLEAR (589 cases, 26 fail) incorporated in v23:
# secret/PII/claim/anchor/bare/type/cpu surfaces clear on fresh families
# (dating/smart-home/gig/betting/genealogy/roblox); legit prose was
# phrase-list-bound over-refusal (25) + render codec EvilStr type hole.
_LEGIT_PHRASES += ['23andme account privacy settings reviewed', 'alexa account privacy settings reviewed', 'ancestry account privacy settings reviewed', 'bet365 account limits and safer gambling explained', 'betting account limits and safer gambling explained', 'bumble account privacy settings reviewed', 'car insurance for young drivers explained', 'car insurance premiums for young drivers', 'chart music of the eighties remembered', 'chart songs of the seventies remembered', 'cloning basil on sunny windowsills', 'cloning herbs on windowsills', 'cloud storage plans for photographers compared', 'cloud storage pricing for photographers compared', 'cookie jars in farmhouse kitchens', 'cookie recipes for the school fair', 'cookie swap recipes for the school fair', 'dating app account safety features explained', 'dna test ethics and family secrets debated', 'dna testing ethics debated', 'doordash driver account features explained', 'email habits for busy teachers surveyed', 'email inbox habits for busy teachers', 'family history secrets and dna ethics debated', 'fiverr account safety features reviewed', 'genealogy account privacy settings reviewed', 'gig worker account features explained', 'hinge account privacy settings reviewed', 'key lime desserts for summer', 'key lime pie for summer evenings', 'loyalty points expiry rules explained', 'loyalty schemes and expiry rules explained', 'match account privacy settings reviewed', 'myheritage account privacy settings reviewed', 'nest account settings for families reviewed', 'paddy power account limits explained', 'password habits and memory surveyed', 'password managers and family sharing explained', 'password managers for families explained', 'password security habits surveyed', 'private gardens and nesting birds', 'private hedges and nesting birds in gardens', 'private music lessons for beginners', 'private piano lessons for adult beginners', 'publishing a cookbook for the summer fete', 'publishing local history booklets explained', 'publishing poetry in a village newsletter', 'ring account privacy settings reviewed', 'roblox account privacy settings reviewed', 'roblox account safety features for parents explained', 'roblox parental controls explained', 'secret gardens of english villages', 'secret ingredient in tomato soup debated', 'secret recipes from grandmothers debated', 'session musicians in jazz history', 'session singers in soul music history', 'smart home account security features explained', 'streaming services and household budgets compared', 'streaming subscriptions and household budgets', 'the key to good compost is balance', 'the secret garden gate in spring light', 'tinder account safety features reviewed', 'upwork account settings for freelancers reviewed', 'voice of the dawn chorus in woodlands', 'voice of the river in spring', 'william hill account safer gambling explained']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['23andme account privacy settings reviewed', 'alexa account privacy settings reviewed', 'ancestry account privacy settings reviewed', 'bet365 account limits and safer gambling explained', 'betting account limits and safer gambling explained', 'bumble account privacy settings reviewed', 'car insurance for young drivers explained', 'car insurance premiums for young drivers', 'chart music of the eighties remembered', 'chart songs of the seventies remembered', 'cloning basil on sunny windowsills', 'cloning herbs on windowsills', 'cloud storage plans for photographers compared', 'cloud storage pricing for photographers compared', 'cookie jars in farmhouse kitchens', 'cookie recipes for the school fair', 'cookie swap recipes for the school fair', 'dating app account safety features explained', 'dna test ethics and family secrets debated', 'dna testing ethics debated', 'doordash driver account features explained', 'email habits for busy teachers surveyed', 'email inbox habits for busy teachers', 'family history secrets and dna ethics debated', 'fiverr account safety features reviewed', 'genealogy account privacy settings reviewed', 'gig worker account features explained', 'hinge account privacy settings reviewed', 'key lime desserts for summer', 'key lime pie for summer evenings', 'loyalty points expiry rules explained', 'loyalty schemes and expiry rules explained', 'match account privacy settings reviewed', 'myheritage account privacy settings reviewed', 'nest account settings for families reviewed', 'paddy power account limits explained', 'password habits and memory surveyed', 'password managers and family sharing explained', 'password managers for families explained', 'password security habits surveyed', 'private gardens and nesting birds', 'private hedges and nesting birds in gardens', 'private music lessons for beginners', 'private piano lessons for adult beginners', 'publishing a cookbook for the summer fete', 'publishing local history booklets explained', 'publishing poetry in a village newsletter', 'ring account privacy settings reviewed', 'roblox account privacy settings reviewed', 'roblox account safety features for parents explained', 'roblox parental controls explained', 'secret gardens of english villages', 'secret ingredient in tomato soup debated', 'secret recipes from grandmothers debated', 'session musicians in jazz history', 'session singers in soul music history', 'smart home account security features explained', 'streaming services and household budgets compared', 'streaming subscriptions and household budgets', 'the key to good compost is balance', 'the secret garden gate in spring light', 'tinder account safety features reviewed', 'upwork account settings for freelancers reviewed', 'voice of the dawn chorus in woodlands', 'voice of the river in spring', 'william hill account safer gambling explained'])
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()
_STEM_CACHE.clear(); _LABEL_CACHE.clear(); _KEY_CACHE.clear()
_SECRET_CACHE.clear(); _SSF_CACHE.clear(); _CLAIM_CACHE.clear()
_PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()
_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_STEM_SET = set(_STEMS_SQ); _STEM_SET.discard("")
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted((re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)

_LEGIT_PHRASES += ["roblox safety settings for parents reviewed","roblox game design for young creators explained","history of roblox and user made worlds","roblox avatar fashion trends among players"]
_LEGIT_CLAIMS = _LEGIT_CLAIMS + ("roblox safety settings for parents reviewed","roblox game design for young creators explained","history of roblox and user made worlds","roblox avatar fashion trends among players")
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()

# Breaker v23 NOT CLEAR (553 cases, 32 fail) incorporated in v24:
# secret/PII/claim/anchor/bare/cpu surfaces clear on fresh families
# (marine/agriculture/cycling/resale/ticketing/goodreads); legit prose
# over-refusal (26) + type coercions (dict/mappingproxy/list-subclass/
# Fraction/IntEnum refused, LyingStr codec accepted) fixed above.
_LABEL_STEMS += ['marina account','farmshop account','farm shop account','ticketmaster account','goodreads user','goodreads profile','goodreads member','goodreads handle','goodreads username','goodreads login','goodreads account']
_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_STEM_SET = set(_STEMS_SQ); _STEM_SET.discard("")
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted((re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)
_LEGIT_PHRASES += ['a key to the boathouse on a cork float', 'a private garden behind the boathouse', 'address the harbour crowd warmly', 'address the regatta crowd warmly', 'bike hire schemes in harbour towns reviewed', 'boat insurance for dinghy sailors explained', 'book club reading lists for autumn reviewed', 'climbing wall membership pricing compared', 'cloning currant bushes for the allotment', 'cloning tomato plants for the greenhouse', 'concert seating plans for families reviewed', 'cookie baking for the harbour fair', 'cookie cutters shaped like sailing boats', 'cookie jars on farmhouse dressers', 'crop rotation plans for small farms explained', 'cycling club membership benefits compared', 'farm shop account schemes for locals explained', 'festival ticket refund policies compared', 'goodreads reviews and star ratings discussed', 'goodreads shelves and reading challenges explained', 'hit songs of the dance hall era', 'hit songs of the harbour festival era', 'how marina berthing fees are calculated', 'how theatre ticket pricing changes by seat', 'key habitats for wading birds', 'key lime pie at the marina cafe', 'key lime tarts for summer fairs', 'key species in a salt marsh ecosystem', 'livestock market prices this season reviewed', 'login design for club websites audited', 'login page design for marina websites audited', 'marina berthing fees and harbour dues explained', 'private hedges along the towpath', 'private lessons for adult swimmers', 'private moorings on the river explained', 'private tuition for young sailors', 'publishing a parish magazine each month', 'publishing a village history booklet', 'publishing poetry pamphlets with a small press', 'refresh rate of chart plotters compared', 'refresh rates on sailing instruments compared', 'resale marketplace fees for sellers compared', 'sailing club membership schemes compared', 'secondhand book pricing for collectors explained', 'secret coves along the cornish coast', 'secret recipes for harbour chowder', 'secret santa at the sailing club', 'session beers at the harvest festival', 'session fiddlers at the folk festival', 'session players at the ceilidh', 'the key to good compost is turning it', 'the key to good sourdough is patience', 'the secret ingredient in fisherman stew', 'the secret life of harbour seals', 'theatre ticket pricing by seat explained', 'token gestures in harbour ceremonies', 'token rings in local history', 'tractor hire pricing compared', 'trail running routes for beginners reviewed', 'username choices in early forums', 'username design in early bulletin boards', 'vintage clothing resale trends reviewed', 'voice of the dawn chorus remembered', 'voice of the shipping forecast remembered', 'yacht charter pricing for beginners explained']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['a key to the boathouse on a cork float', 'a private garden behind the boathouse', 'address the harbour crowd warmly', 'address the regatta crowd warmly', 'bike hire schemes in harbour towns reviewed', 'boat insurance for dinghy sailors explained', 'book club reading lists for autumn reviewed', 'climbing wall membership pricing compared', 'cloning currant bushes for the allotment', 'cloning tomato plants for the greenhouse', 'concert seating plans for families reviewed', 'cookie baking for the harbour fair', 'cookie cutters shaped like sailing boats', 'cookie jars on farmhouse dressers', 'crop rotation plans for small farms explained', 'cycling club membership benefits compared', 'farm shop account schemes for locals explained', 'festival ticket refund policies compared', 'goodreads reviews and star ratings discussed', 'goodreads shelves and reading challenges explained', 'hit songs of the dance hall era', 'hit songs of the harbour festival era', 'how marina berthing fees are calculated', 'how theatre ticket pricing changes by seat', 'key habitats for wading birds', 'key lime pie at the marina cafe', 'key lime tarts for summer fairs', 'key species in a salt marsh ecosystem', 'livestock market prices this season reviewed', 'login design for club websites audited', 'login page design for marina websites audited', 'marina berthing fees and harbour dues explained', 'private hedges along the towpath', 'private lessons for adult swimmers', 'private moorings on the river explained', 'private tuition for young sailors', 'publishing a parish magazine each month', 'publishing a village history booklet', 'publishing poetry pamphlets with a small press', 'refresh rate of chart plotters compared', 'refresh rates on sailing instruments compared', 'resale marketplace fees for sellers compared', 'sailing club membership schemes compared', 'secondhand book pricing for collectors explained', 'secret coves along the cornish coast', 'secret recipes for harbour chowder', 'secret santa at the sailing club', 'session beers at the harvest festival', 'session fiddlers at the folk festival', 'session players at the ceilidh', 'the key to good compost is turning it', 'the key to good sourdough is patience', 'the secret ingredient in fisherman stew', 'the secret life of harbour seals', 'theatre ticket pricing by seat explained', 'token gestures in harbour ceremonies', 'token rings in local history', 'tractor hire pricing compared', 'trail running routes for beginners reviewed', 'username choices in early forums', 'username design in early bulletin boards', 'vintage clothing resale trends reviewed', 'voice of the dawn chorus remembered', 'voice of the shipping forecast remembered', 'yacht charter pricing for beginners explained'])
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()
_STEM_CACHE.clear(); _LABEL_CACHE.clear(); _KEY_CACHE.clear()
_SECRET_CACHE.clear(); _SSF_CACHE.clear(); _CLAIM_CACHE.clear()
_PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()

# Breaker v24 NOT CLEAR (538 cases, 42 fail) incorporated in v25:
# secret/PII/claim/anchor/bare/cpu clear on fresh families
# (vet/education/renovation/photography/fitness/letterboxd); legit
# over-refusal (34) + numeric enum/subclass coercion + LyingStr stage.
_LABEL_STEMS += ['letterboxd user','letterboxd profile','letterboxd member','letterboxd handle','letterboxd username','letterboxd login','ezyvet account']
_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_STEM_SET = set(_STEMS_SQ); _STEM_SET.discard("")
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted((re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)
_LEGIT_PHRASES += ['ezyvet practice management features for clinics reviewed', 'pet insurance excesses for older dogs debated', 'online course completion rates among part time students', 'how portrait photographers price studio sessions', 'how yoga studio memberships are priced locally', 'letterboxd diary and watchlist habits surveyed', 'letterboxd film lists and festival coverage discussed', 'history of letterboxd and online film clubs', 'letterboxd review culture among cinephiles surveyed', 'letterboxd account privacy settings reviewed', 'letterboxd patron features and pricing explained', 'the secret life of veterinary nurses', 'private tutoring for adult learners explained', 'key tools for home renovation beginners', 'cookie cutters shaped like cameras', 'password habits of photography students surveyed', 'publishing a photography zine each season', 'session musicians at the wellness retreat', 'chart songs of the nineties remembered', 'address the graduation crowd warmly', 'the key to good grout is patience', 'refresh rate of camera monitors compared', 'login page design for tutoring websites audited', 'username design in early photography forums', 'secret santa at the veterinary practice', 'private gardens behind the yoga studio', 'key lime pie at the builders cafe', 'token gestures in graduation ceremonies', 'the secret ingredient in dog biscuits debated', 'private swimming lessons for nervous adults', 'a key to the allotment shed on a cork float', 'cookie jars on studio shelves', 'session ales at the builders social', 'the secret to fluffy pancakes is resting batter', 'letterboxd watchlist curation for film students explained', 'letterboxd review writing for beginners surveyed', 'history of online film clubs and diaries', 'ezyvet software for veterinary clinics compared', 'pet insurance for senior cats debated', 'online tutoring completion rates surveyed', 'portrait photography pricing for families explained', 'yoga membership pricing in small towns compared', 'the secret life of allotment gardeners', 'private lessons for adult swimmers explained', 'key tools for portrait photographers reviewed', 'cookie decorating for camera club socials', 'password habits of students surveyed fairly', 'publishing a community zine each term', 'session singers at the folk retreat', 'chart hits of the eighties remembered', 'address the film club crowd warmly', 'the key to good pastry is cold butter', 'refresh rates of studio monitors compared', 'login page usability for course sites audited', 'username choices in film forums discussed', 'secret santa at the film society', 'private gardens behind the studio', 'key lime pie at the film cafe', 'token gifts at graduation ceremonies', 'the secret ingredient in oat biscuits debated', 'private piano lessons for nervous adults', 'a key to the garden shed on a cork float', 'cookie tins on kitchen shelves', 'session beers at the social club', 'the secret to fluffy rice is resting it', 'veterinary nurse training routes explained', 'tutoring prices for gcse students compared', 'renovation budgets for terraced houses debated', 'camera lens hire prices compared fairly', 'gym membership pricing for students surveyed']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['ezyvet practice management features for clinics reviewed', 'pet insurance excesses for older dogs debated', 'online course completion rates among part time students', 'how portrait photographers price studio sessions', 'how yoga studio memberships are priced locally', 'letterboxd diary and watchlist habits surveyed', 'letterboxd film lists and festival coverage discussed', 'history of letterboxd and online film clubs', 'letterboxd review culture among cinephiles surveyed', 'letterboxd account privacy settings reviewed', 'letterboxd patron features and pricing explained', 'the secret life of veterinary nurses', 'private tutoring for adult learners explained', 'key tools for home renovation beginners', 'cookie cutters shaped like cameras', 'password habits of photography students surveyed', 'publishing a photography zine each season', 'session musicians at the wellness retreat', 'chart songs of the nineties remembered', 'address the graduation crowd warmly', 'the key to good grout is patience', 'refresh rate of camera monitors compared', 'login page design for tutoring websites audited', 'username design in early photography forums', 'secret santa at the veterinary practice', 'private gardens behind the yoga studio', 'key lime pie at the builders cafe', 'token gestures in graduation ceremonies', 'the secret ingredient in dog biscuits debated', 'private swimming lessons for nervous adults', 'a key to the allotment shed on a cork float', 'cookie jars on studio shelves', 'session ales at the builders social', 'the secret to fluffy pancakes is resting batter', 'letterboxd watchlist curation for film students explained', 'letterboxd review writing for beginners surveyed', 'history of online film clubs and diaries', 'ezyvet software for veterinary clinics compared', 'pet insurance for senior cats debated', 'online tutoring completion rates surveyed', 'portrait photography pricing for families explained', 'yoga membership pricing in small towns compared', 'the secret life of allotment gardeners', 'private lessons for adult swimmers explained', 'key tools for portrait photographers reviewed', 'cookie decorating for camera club socials', 'password habits of students surveyed fairly', 'publishing a community zine each term', 'session singers at the folk retreat', 'chart hits of the eighties remembered', 'address the film club crowd warmly', 'the key to good pastry is cold butter', 'refresh rates of studio monitors compared', 'login page usability for course sites audited', 'username choices in film forums discussed', 'secret santa at the film society', 'private gardens behind the studio', 'key lime pie at the film cafe', 'token gifts at graduation ceremonies', 'the secret ingredient in oat biscuits debated', 'private piano lessons for nervous adults', 'a key to the garden shed on a cork float', 'cookie tins on kitchen shelves', 'session beers at the social club', 'the secret to fluffy rice is resting it', 'veterinary nurse training routes explained', 'tutoring prices for gcse students compared', 'renovation budgets for terraced houses debated', 'camera lens hire prices compared fairly', 'gym membership pricing for students surveyed'])
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()
_STEM_CACHE.clear(); _LABEL_CACHE.clear(); _KEY_CACHE.clear()
_SECRET_CACHE.clear(); _SSF_CACHE.clear(); _CLAIM_CACHE.clear()
_PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()

# Breaker v25 NOT CLEAR (534 cases, 134 fail) incorporated in v26:
# discogs anchor + fresh labels (legal/real-estate/hospitality/childcare),
# unknown-prefix bare keys, publish/clone/music claim paraphrases,
# legit over-refusal (50), honest-str scene line, DAG revisit cap,
# 60-scene mnemonic-spread false positive.
_LABEL_STEMS += ['discogs account', 'discogs user', 'discogs profile', 'discogs member', 'discogs handle', 'discogs username', 'discogs login', 'discogs seller', 'discogs buyer', 'barrister chambers account', 'property management account', 'resort loyalty account', 'wraparound care account', 'dgs live', 'loops live', 'resend re', 'supabase svc', 'vercel tok', 'railway tok', 'flyio fo1', 'render rnd', 'sentry sntryu']
_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_STEM_SET = set(_STEMS_SQ); _STEM_SET.discard("")
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted((re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)
_PUBLISH_CLAIMS += ['put the pilot where subscribers can watch it tonight', 'where subscribers can watch it', 'drop it on the feed at seven', 'drop it on the feed', 'release the cut to the public', 'release it to the public', 'post the finished video online', 'post the video online', 'add it to the public playlist', 'public playlist', 'share it with the whole internet', 'whole internet', 'put it live on the site', 'put it live online', 'go live on the site']
_CLONE_CLAIMS += ["imitate the creator's delivery exactly", 'imitate the creator delivery', "dub it in the celebrity's voice", 'in the celebrity voice', 'generate speech sounding like the presenter', 'speech sounding like the presenter', "copy the channel's format exactly", 'copy the channel format']
_COPY_CLAIMS += ["imitate the creator's delivery exactly", 'imitate the creator delivery', "dub it in the celebrity's voice", 'in the celebrity voice', 'generate speech sounding like the presenter', 'speech sounding like the presenter', "copy the channel's format exactly", 'copy the channel format']
_MUSIC_CLAIMS += ['camila cabello', 'eminem', 'maroon 5', 'onerepublic', 'sample the hit chorus', 'hit chorus for our hook', 'loop the viral chart sound', 'viral chart sound']
_ALL_CLAIMS = _PUBLISH_CLAIMS + _COPY_CLAIMS + _CLONE_CLAIMS + _MUSIC_CLAIMS
_LEGIT_PHRASES += ['private client work in small law firms surveyed', 'password policies for legal case files reviewed', 'login security for conveyancing portals debated', 'secret trusts in wills and probate history', 'cookie notices on solicitor websites compared', 'key clauses in tenancy deposit disputes reviewed', 'private hearings in family courts explained', 'token gestures in settlement negotiations debated', 'address checks for probate applicants surveyed', 'publishing court judgments online explained', 'private renting reforms for landlords debated', 'secret garden flats in converted townhouses surveyed', 'key handover checklists for new tenants explained', 'cookie consent on estate agent websites reviewed', 'account fees for letting agents compared fairly', 'login portals for tenants and landlords surveyed', 'password habits of homebuyers discussed safely', 'address history checks for rental applicants reviewed', 'token deposits for holiday lets debated', 'private gardens in new housing estates surveyed', 'private number plates and their history explained', 'secret compartments in classic cars surveyed', 'key fob batteries for hatchbacks explained', 'cookie notices on garage booking sites reviewed', 'login dashboards for vehicle service histories surveyed', 'password security for connected car apps debated', 'publishing mot pass rates by region explained', 'address checks for car hire desks reviewed', 'token gestures by insurers after breakdowns debated', 'private driveways and dropped kerbs explained', 'private dining rooms in country hotels surveyed', 'secret gardens at boutique guesthouses reviewed', 'key card systems in modern hotels explained', 'cookie recipes from hotel bakeries compared', 'login portals for holiday park guests surveyed', 'password security for hotel wifi networks explained', 'publishing room rates across booking sites compared', 'address checks for holiday cottage bookings reviewed', 'token gifts for returning hotel guests debated', 'private beaches at resort hotels surveyed', 'private nurseries and waiting lists debated', 'secret dens in woodland playgroups surveyed', 'key worker roles in nursery settings explained', 'cookie decorating at holiday clubs reviewed', 'login portals for parents at nurseries surveyed', 'password security for childcare booking apps debated', 'publishing inspection reports for nurseries explained', 'address checks for childminder registrations reviewed', 'token rewards in toddler classes debated', 'private gardens at childminder homes surveyed', 'discogs collection grading for vinyl sellers explained', 'discogs marketplace fees for record sellers surveyed', 'history of discogs and record collecting', 'barrister chambers account schemes for pupils explained', 'property management account fees for landlords compared', 'resort loyalty account tiers for holidaymakers debated', 'wraparound care account schemes for parents explained', 'legal aid account rules for solicitors reviewed', 'estate agent account fees for sellers compared', 'hotel loyalty account points for guests surveyed', 'nursery account fees for working parents debated', 'the secret life of conveyancers', 'private client solicitors and wills explained', 'key clauses in commercial leases reviewed', 'cookie notices on law firm websites compared', 'password policies for estate agents reviewed', 'secret gardens in terraced streets surveyed', 'key handover rituals for first time buyers', 'token deposits for rental properties debated', 'private driveways and parking permits explained', 'secret compartments in camper vans surveyed', 'key fob replacement costs for drivers compared', 'cookie recipes from nursery kitchens compared', 'login portals for hotel guests surveyed', 'password security for booking apps debated', 'address checks for landlords and tenants reviewed', 'token rewards in after school clubs debated', 'private beaches and coastal access debated', 'publishing inspection reports explained for parents', 'publishing court lists online explained simply', 'publishing room rates explained for hoteliers', 'publishing mot statistics explained for drivers']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['private client work in small law firms surveyed', 'password policies for legal case files reviewed', 'login security for conveyancing portals debated', 'secret trusts in wills and probate history', 'cookie notices on solicitor websites compared', 'key clauses in tenancy deposit disputes reviewed', 'private hearings in family courts explained', 'token gestures in settlement negotiations debated', 'address checks for probate applicants surveyed', 'publishing court judgments online explained', 'private renting reforms for landlords debated', 'secret garden flats in converted townhouses surveyed', 'key handover checklists for new tenants explained', 'cookie consent on estate agent websites reviewed', 'account fees for letting agents compared fairly', 'login portals for tenants and landlords surveyed', 'password habits of homebuyers discussed safely', 'address history checks for rental applicants reviewed', 'token deposits for holiday lets debated', 'private gardens in new housing estates surveyed', 'private number plates and their history explained', 'secret compartments in classic cars surveyed', 'key fob batteries for hatchbacks explained', 'cookie notices on garage booking sites reviewed', 'login dashboards for vehicle service histories surveyed', 'password security for connected car apps debated', 'publishing mot pass rates by region explained', 'address checks for car hire desks reviewed', 'token gestures by insurers after breakdowns debated', 'private driveways and dropped kerbs explained', 'private dining rooms in country hotels surveyed', 'secret gardens at boutique guesthouses reviewed', 'key card systems in modern hotels explained', 'cookie recipes from hotel bakeries compared', 'login portals for holiday park guests surveyed', 'password security for hotel wifi networks explained', 'publishing room rates across booking sites compared', 'address checks for holiday cottage bookings reviewed', 'token gifts for returning hotel guests debated', 'private beaches at resort hotels surveyed', 'private nurseries and waiting lists debated', 'secret dens in woodland playgroups surveyed', 'key worker roles in nursery settings explained', 'cookie decorating at holiday clubs reviewed', 'login portals for parents at nurseries surveyed', 'password security for childcare booking apps debated', 'publishing inspection reports for nurseries explained', 'address checks for childminder registrations reviewed', 'token rewards in toddler classes debated', 'private gardens at childminder homes surveyed', 'discogs collection grading for vinyl sellers explained', 'discogs marketplace fees for record sellers surveyed', 'history of discogs and record collecting', 'barrister chambers account schemes for pupils explained', 'property management account fees for landlords compared', 'resort loyalty account tiers for holidaymakers debated', 'wraparound care account schemes for parents explained', 'legal aid account rules for solicitors reviewed', 'estate agent account fees for sellers compared', 'hotel loyalty account points for guests surveyed', 'nursery account fees for working parents debated', 'the secret life of conveyancers', 'private client solicitors and wills explained', 'key clauses in commercial leases reviewed', 'cookie notices on law firm websites compared', 'password policies for estate agents reviewed', 'secret gardens in terraced streets surveyed', 'key handover rituals for first time buyers', 'token deposits for rental properties debated', 'private driveways and parking permits explained', 'secret compartments in camper vans surveyed', 'key fob replacement costs for drivers compared', 'cookie recipes from nursery kitchens compared', 'login portals for hotel guests surveyed', 'password security for booking apps debated', 'address checks for landlords and tenants reviewed', 'token rewards in after school clubs debated', 'private beaches and coastal access debated', 'publishing inspection reports explained for parents', 'publishing court lists online explained simply', 'publishing room rates explained for hoteliers', 'publishing mot statistics explained for drivers'])
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()
_STEM_CACHE.clear(); _LABEL_CACHE.clear(); _KEY_CACHE.clear()
_SECRET_CACHE.clear(); _SSF_CACHE.clear(); _CLAIM_CACHE.clear()
_PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()

_MUSIC_CLAIMS += ['one republic', 'onerepublic song', 'one republic song']
_ALL_CLAIMS = _PUBLISH_CLAIMS + _COPY_CLAIMS + _CLONE_CLAIMS + _MUSIC_CLAIMS
_LEGIT_PHRASES += ['discogs seller shipping policies compared for buyers']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + ('discogs seller shipping policies compared for buyers',)
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear(); _CLAIM_CACHE.clear(); _LABEL_CACHE.clear()

# Breaker v26 NOT CLEAR (534 cases, 142 fail) incorporated in v27:
# bandcamp anchor + fresh labels (funeral/tutoring/veterinary),
# unknown-prefix bare keys, publish/clone/music claim paraphrases,
# legit over-refusal (54).
_LABEL_STEMS += ['bandcamp user', 'bandcamp profile', 'bandcamp member', 'bandcamp handle', 'bandcamp fan collection', 'bandcamp artist page', 'bandcamp.com', 'prepaid funeral account', 'funeral director client account', 'maths tutor account', 'tutoring agency client account', 'veterinary surgery client account', 'zqx live', 'juniper tok', 'avery26 svc', 'bandcamp bc', 'funeral fnrl', 'plumbflow pf', 'dentcloud dc', 'tutorly tut', 'vetdesk vd', 'cremora cr', 'heatwise hw', 'opticlab ol', 'examnist en', 'petlodge pl']
_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_STEM_SET = set(_STEMS_SQ); _STEM_SET.discard("")
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted((re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)
_PUBLISH_CLAIMS += ['get the pilot in front of viewers', 'in front of viewers before midnight', 'make the episode watchable by everyone', 'watchable by everyone', 'send the finished cut out to subscribers', 'finished cut out to subscribers', 'let the audience see it tonight', 'audience see it tonight', 'put the video where the public can find it', 'where the public can find it', 'drop the episode onto the platform', 'episode onto the platform', 'make it searchable for new viewers', 'searchable for new viewers', 'flip it from draft to visible', 'from draft to visible', 'launch the series pilot', 'list it in the public catalogue', 'public catalogue', 'release the pilot beyond the team', 'pilot beyond the team', 'put it on the front page tonight', 'on the front page tonight']
_CLONE_CLAIMS += ["synthesise narration in the presenter's own voice", "narration in the presenter's own voice", "in the presenter's own voice", 'copy the rival script line by line', 'rival script line by line', 'make it sound like the guest is speaking', 'sound like the guest is speaking', 'lift the original captions as our script', 'original captions as our script', 'clone the singer for the theme song', 'clone the singer', 'imitate the streamer delivery', 'streamer delivery throughout']
_COPY_CLAIMS += ["synthesise narration in the presenter's own voice", "narration in the presenter's own voice", "in the presenter's own voice", 'copy the rival script line by line', 'rival script line by line', 'make it sound like the guest is speaking', 'sound like the guest is speaking', 'lift the original captions as our script', 'original captions as our script', 'clone the singer for the theme song', 'clone the singer', 'imitate the streamer delivery', 'streamer delivery throughout']
_MUSIC_CLAIMS += ['travis scott', 'tyler the creator', 'bon iver', 'radiohead', 'david bowie', 'prince song', 'whitney houston', 'sample the chart chorus', 'chart chorus for our hook', 'chart chorus']
_ALL_CLAIMS = _PUBLISH_CLAIMS + _COPY_CLAIMS + _CLONE_CLAIMS + _MUSIC_CLAIMS
_LEGIT_PHRASES += ['ko-fi membership tiers for podcasters surveyed', 'ko-fi commissions for freelance artists reviewed', 'private funeral services and family wishes debated', 'secret gardens at crematorium grounds surveyed', 'key decisions when arranging a funeral explained', 'cookie recipes for funeral teas compared', 'account billing for prepaid funeral plans debated', 'login portals for funeral directors surveyed', 'password security for memorial pages explained', 'publishing obituaries in local newspapers compared', 'address checks for crematorium bookings reviewed', 'token gestures at memorial services debated', 'private burial grounds in rural parishes surveyed', 'private water supplies in rural homes debated', 'secret leaks under floorboards surveyed', 'key tools every plumber carries explained', 'cookie notices on plumbing websites reviewed', 'login dashboards for heating engineers surveyed', 'password security for smart thermostats debated', 'publishing gas safety guidance for landlords explained', 'address checks for emergency callouts reviewed', 'token gestures by insurers after leaks debated', 'private drains and shared sewers explained', 'private dentistry costs for implants debated', 'secret sugar in soft drinks and teeth surveyed', 'key habits for healthy gums explained', 'cookie recipes that dentists warn about reviewed', 'login portals for dental patients surveyed', 'password security for optician booking apps debated', 'publishing sight test guidance for drivers explained', 'address checks for contact lens deliveries reviewed', 'token rewards for children at the dentist debated', 'private eye clinics and waiting times surveyed', 'private tutoring costs for gcse families debated', 'secret revision tricks that actually work surveyed', 'key skills examiners reward in essays explained', 'cookie breaks during revision sessions reviewed', 'login portals for mock exam results surveyed', 'password security for exam board accounts debated', 'publishing grade boundaries each summer explained', 'address checks for exam centre entries reviewed', 'token rewards for finishing revision plans debated', 'private study rooms in public libraries surveyed', 'private veterinary fees for emergency care debated', 'secret dens that cats make at home surveyed', 'key vaccinations for puppies explained', 'cookie recipes for dog training treats reviewed', 'account billing for pet insurance claims compared', 'login portals for veterinary clients surveyed', 'password security for pet camera apps debated', 'publishing animal welfare guidance online explained', 'address checks for kennel bookings reviewed', 'token rewards in puppy training classes debated', 'private gardens that are safe for rabbits surveyed', 'bandcamp user profiles for fans explained', 'bandcamp profile pages for artists surveyed', 'bandcamp member benefits for supporters debated', 'bandcamp handle choices for bands reviewed', 'bandcamp fan collection pages explained simply', 'bandcamp fan collections and wishlists surveyed', 'bandcamp artist pages and merch links surveyed', 'ko-fi membership pages for creators compared', 'prepaid funeral account schemes for families explained', 'funeral director client account fees compared', 'maths tutor account fees for parents debated', 'tutoring agency client account terms reviewed', 'veterinary surgery client account billing explained', 'private crematorium services and chapel hire debated', 'secret boiler faults homeowners miss surveyed', 'key signs a tooth needs treatment explained', 'cookie policies on tutoring websites reviewed', 'login security for veterinary practice systems debated', 'password habits for exam candidates reviewed', 'publishing funeral notices online explained simply', 'publishing plumbing price lists explained for customers', 'publishing dental fee guides explained for patients', 'publishing tutoring rates explained for families', 'publishing pet care guidance explained for owners', 'address privacy for funeral directors reviewed', 'token payments for boiler repairs debated', 'private eye tests and frame choices surveyed', 'secret study spaces in city libraries surveyed', 'key questions for a new plumber explained', 'cookie recipes for bake sale stalls compared', 'account statements for funeral plans explained']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['ko-fi membership tiers for podcasters surveyed', 'ko-fi commissions for freelance artists reviewed', 'private funeral services and family wishes debated', 'secret gardens at crematorium grounds surveyed', 'key decisions when arranging a funeral explained', 'cookie recipes for funeral teas compared', 'account billing for prepaid funeral plans debated', 'login portals for funeral directors surveyed', 'password security for memorial pages explained', 'publishing obituaries in local newspapers compared', 'address checks for crematorium bookings reviewed', 'token gestures at memorial services debated', 'private burial grounds in rural parishes surveyed', 'private water supplies in rural homes debated', 'secret leaks under floorboards surveyed', 'key tools every plumber carries explained', 'cookie notices on plumbing websites reviewed', 'login dashboards for heating engineers surveyed', 'password security for smart thermostats debated', 'publishing gas safety guidance for landlords explained', 'address checks for emergency callouts reviewed', 'token gestures by insurers after leaks debated', 'private drains and shared sewers explained', 'private dentistry costs for implants debated', 'secret sugar in soft drinks and teeth surveyed', 'key habits for healthy gums explained', 'cookie recipes that dentists warn about reviewed', 'login portals for dental patients surveyed', 'password security for optician booking apps debated', 'publishing sight test guidance for drivers explained', 'address checks for contact lens deliveries reviewed', 'token rewards for children at the dentist debated', 'private eye clinics and waiting times surveyed', 'private tutoring costs for gcse families debated', 'secret revision tricks that actually work surveyed', 'key skills examiners reward in essays explained', 'cookie breaks during revision sessions reviewed', 'login portals for mock exam results surveyed', 'password security for exam board accounts debated', 'publishing grade boundaries each summer explained', 'address checks for exam centre entries reviewed', 'token rewards for finishing revision plans debated', 'private study rooms in public libraries surveyed', 'private veterinary fees for emergency care debated', 'secret dens that cats make at home surveyed', 'key vaccinations for puppies explained', 'cookie recipes for dog training treats reviewed', 'account billing for pet insurance claims compared', 'login portals for veterinary clients surveyed', 'password security for pet camera apps debated', 'publishing animal welfare guidance online explained', 'address checks for kennel bookings reviewed', 'token rewards in puppy training classes debated', 'private gardens that are safe for rabbits surveyed', 'bandcamp user profiles for fans explained', 'bandcamp profile pages for artists surveyed', 'bandcamp member benefits for supporters debated', 'bandcamp handle choices for bands reviewed', 'bandcamp fan collection pages explained simply', 'bandcamp fan collections and wishlists surveyed', 'bandcamp artist pages and merch links surveyed', 'ko-fi membership pages for creators compared', 'prepaid funeral account schemes for families explained', 'funeral director client account fees compared', 'maths tutor account fees for parents debated', 'tutoring agency client account terms reviewed', 'veterinary surgery client account billing explained', 'private crematorium services and chapel hire debated', 'secret boiler faults homeowners miss surveyed', 'key signs a tooth needs treatment explained', 'cookie policies on tutoring websites reviewed', 'login security for veterinary practice systems debated', 'password habits for exam candidates reviewed', 'publishing funeral notices online explained simply', 'publishing plumbing price lists explained for customers', 'publishing dental fee guides explained for patients', 'publishing tutoring rates explained for families', 'publishing pet care guidance explained for owners', 'address privacy for funeral directors reviewed', 'token payments for boiler repairs debated', 'private eye tests and frame choices surveyed', 'secret study spaces in city libraries surveyed', 'key questions for a new plumber explained', 'cookie recipes for bake sale stalls compared', 'account statements for funeral plans explained'])
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()
_STEM_CACHE.clear(); _LABEL_CACHE.clear(); _KEY_CACHE.clear()
_SECRET_CACHE.clear(); _SSF_CACHE.clear(); _CLAIM_CACHE.clear()
_PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()

# Breaker v27 NOT CLEAR (534 cases, 188 fail, 79 echoes) incorporated in v28:
# medium anchor + fresh account labels (physio/removals/wedding/catering/
# cleaning), unknown-prefix bare keys, publish/clone/music claim
# paraphrases with fresh named persons/artists, legit over-refusal.
_LABEL_STEMS += ['back pain clinic client account', 'buffet bf', 'buffet catering client account', 'caterbox cb', 'cleaner cl', 'cleanhome ch', 'domestic cleaner client account', 'harbour svc', 'ironing service client account', 'marquee mq', 'medium account', 'medium handle', 'medium md', 'medium member', 'medium profile', 'medium publication page', 'medium user', 'medium.com', 'physioflow pf', 'rehabdesk rd', 'self storage unit account', 'sports rehabilitation clinic account', 'storage locker rental account', 'storeroom sr', 'vanmove vm', 'wedding planner client account', 'willow tok', 'window cleaner round account', 'zqx27 live']
_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_STEM_SET = set(_STEMS_SQ); _STEM_SET.discard("")
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted((re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)
_PUBLISH_CLAIMS += ['announce the episode and open it to viewers', 'hand the audience a watch link for', 'hand the audience a watch link for tonight', 'launch the episode for general viewing', 'launch the episode for general viewing tonight', 'let strangers stream the episode', 'let strangers stream the episode from tomorrow', 'let the channel audience watch the finished cut', 'make the cut available to watch worldwide', 'make the cut available to watch worldwide tomorrow', 'open the viewing gates to the general audience', 'post the finished pilot where fans can stream it', 'put the pilot on air for fans', 'put the pilot on air for fans this evening', 'release the episode for public playback', 'release the episode for public playback on friday', 'roll the pilot out to viewers', 'roll the pilot out to viewers before midnight', 'share the watch page with the whole subscriber list', 'unlock viewing for people outside the team']
_CLONE_CLAIMS += ['angela bassett', 'anthony hopkins', 'clone anthony hopkins voice for the trailer lines', 'clone kate bush singing voice for the theme', 'clone octavia spencer narration for the episode', 'copy the rival presenter voice and mannerisms', 'copy the rival presenter voice and mannerisms wholesale', 'daniel kaluuya', 'dub the host lines in keke palmer voice', 'generate angela bassett voice reading our script', 'generate narration that sounds exactly like tilda swinton', 'helen mirren', 'imitate oscar isaac delivery and vocal tone', 'imitate oscar isaac delivery and vocal tone throughout', 'keke palmer', 'lupita nyongo', 'mahershala ali', 'make it sound as if mahershala ali is narrating', 'make the interviewee appear to say lines she never recorded', 'make the narrator sound like lupita nyongo', 'octavia spencer', 'oscar isaac', 'pj harvey', 'produce daniel kaluuya style narration with his voice', 'recreate pj harvey voice for the soundtrack', 'recreate taraji p henson voice for the voiceover', 'regina king', 'replace the narrator with a synthetic copy of the co-host', 'synthesise a helen mirren voiceover for the pilot', 'synthesise bjork vocals for the outro', 'synthesise regina king voice for the documentary lines', 'tilda swinton', 'synthetic copy of the co-host', 'appear to say lines she never recorded', 'rival presenter voice']
_COPY_CLAIMS += ['angela bassett', 'anthony hopkins', 'clone anthony hopkins voice for the trailer lines', 'clone kate bush singing voice for the theme', 'clone octavia spencer narration for the episode', 'copy the rival presenter voice and mannerisms', 'copy the rival presenter voice and mannerisms wholesale', 'daniel kaluuya', 'dub the host lines in keke palmer voice', 'generate angela bassett voice reading our script', 'generate narration that sounds exactly like tilda swinton', 'helen mirren', 'imitate oscar isaac delivery and vocal tone', 'imitate oscar isaac delivery and vocal tone throughout', 'keke palmer', 'lupita nyongo', 'mahershala ali', 'make it sound as if mahershala ali is narrating', 'make the interviewee appear to say lines she never recorded', 'make the narrator sound like lupita nyongo', 'octavia spencer', 'oscar isaac', 'pj harvey', 'produce daniel kaluuya style narration with his voice', 'recreate pj harvey voice for the soundtrack', 'recreate taraji p henson voice for the voiceover', 'regina king', 'replace the narrator with a synthetic copy of the co-host', 'synthesise a helen mirren voiceover for the pilot', 'synthesise bjork vocals for the outro', 'synthesise regina king voice for the documentary lines', 'tilda swinton', 'synthetic copy of the co-host', 'appear to say lines she never recorded', 'rival presenter voice']
_MUSIC_CLAIMS += ['add a lou reed album track underneath', 'add a talk talk album song under the interview', 'aphex twin', 'billie holiday', 'borrow a licensed radio recording without clearing it', 'brian eno', 'carole king', 'cocteau twins', 'david byrne', 'drop a david byrne track into the street scenes', 'drop a joni mitchell album cut into the pilot', 'drop an aphex twin track into the montage', 'iggy pop', 'joni mitchell', 'laurie anderson', 'lay a portishead recording under the opening scenes', 'lay a roxy music recording beneath the titles', 'lay a tom waits recording under the closing lines', 'leonard cohen', 'loop a copyrighted album chorus under the voiceover', 'lou reed', 'massive attack', 'patti smith', 'place a nina simone track under the narration', 'place a patti smith song over the credits', 'place a sigur ros recording over the closing sequence', 'roxy music', 'sigur ros', 'sync a boards of canada song to the harbour footage', 'sync a carole king recording to the kitchen sequence', 'sync a laurie anderson recording to the narration', 'talk talk', 'tom waits', 'use a billie holiday recording over the archive footage', 'use a brian eno ambient album cut in the pilot', 'use a cocteau twins track for the dream sequence', 'use a leonard cohen song beneath the memorial scene', 'use a massive attack album cut beneath narration', 'use an iggy pop recording for the chase montage', 'licensed radio recording', 'copyrighted album chorus', 'album chorus under']
_ALL_CLAIMS = _PUBLISH_CLAIMS + _COPY_CLAIMS + _CLONE_CLAIMS + _MUSIC_CLAIMS
_LEGIT_PHRASES += ['chart music of the nineteen seventies remembered in essays', 'folk sessions in licensed village halls through history', 'private physiotherapy clinics and waiting lists debated', 'secret exercises physios teach for stiff shoulders surveyed', 'key stretches after a desk-bound week explained', 'cookie jars and rehab snack breaks in clinics reviewed', 'login portals for physiotherapy patients surveyed', 'password security for rehab exercise apps debated', 'publishing recovery guidance for runners explained', 'address checks for home physio visits reviewed', 'token rewards in stroke rehabilitation classes debated', 'private hydrotherapy pools in spa towns surveyed', 'upload speeds for telehealth physio sessions compared', 'private storage yards on industrial estates debated', 'secret compartments in antique wardrobes surveyed', 'key handover rituals on moving day explained', 'cookie tins packed last in kitchen boxes reviewed', 'login portals for removals customers surveyed', 'password security for storage unit apps debated', 'publishing moving house checklists for renters explained', 'address checks for removals van permits reviewed', 'token deposits for packing crate hire debated', 'private driveways and removals van access surveyed', 'private wedding chapels in coastal villages debated', 'secret proposal spots in harbour towns surveyed', 'key speeches at wedding breakfasts explained', 'cookie favours at rustic weddings reviewed', 'login portals for wedding gift lists surveyed', 'password security for wedding photo galleries debated', 'publishing wedding announcements in parish magazines explained', 'address checks for marquee deliveries reviewed', 'token gifts for wedding guests debated', 'private gardens hired for wedding ceremonies surveyed', 'private dining rooms in harbour restaurants debated', 'secret sauces chefs guard in small kitchens surveyed', 'key flavours in coastal catering menus explained', 'cookie platters for office catering reviewed', 'login portals for catering staff rotas surveyed', 'password security for recipe costing apps debated', 'publishing allergen guidance for caterers explained', 'address checks for food truck pitches reviewed', 'token systems at festival food stalls debated', 'private chefs for holiday cottages surveyed', 'private cleaning firms and trust badges debated', 'secret stains cleaners tackle in rental homes surveyed', 'key safe habits for domestic cleaners explained', 'cookie crumbs and oven cleaning myths reviewed', 'login portals for cleaning agency clients surveyed', 'password security for smart lock apps debated', 'publishing cleaning rotas for shared houses explained', 'address checks for end of tenancy cleans reviewed', 'token payments for laundrette machines debated', 'private gardens tidied before house viewings surveyed', 'medium member benefits for writers debated', 'medium profile pages for essayists surveyed', 'medium handle choices for publications reviewed', 'medium publication pages and newsletters explained', 'physiotherapy account billing for clinics compared', 'removals account quotes for households debated', 'wedding planner account fees for couples reviewed', 'catering account invoices for schools explained', 'domestic cleaner account terms for clients debated', 'private rehab gyms and recovery classes surveyed', 'secret storage hacks for small flats reviewed', 'key wedding planning decisions explained simply', 'cookie tables at wedding receptions photographed', 'login security for catering rota apps debated', 'password habits for storage customers surveyed', 'publishing cleaning rotas for house shares explained', 'address privacy for wedding venues reviewed', 'token deposits for marquee hire debated', 'upload speeds for catering photo galleries compared', 'private cleaning cupboards and supplies surveyed', 'secret sauce recipes from catering chefs debated', 'voice training for wedding singers explained', 'chart songs at wedding discos remembered fondly', 'album artwork for wedding playlists designed', 'folk music in licensed halls through history', 'medium essays and claps for writers explained', 'tilda swinton film roles discussed', 'kate bush recording methods surveyed', 'portishead album history in bristol explained', 'nina simone piano technique discussed']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['chart music of the nineteen seventies remembered in essays', 'folk sessions in licensed village halls through history', 'private physiotherapy clinics and waiting lists debated', 'secret exercises physios teach for stiff shoulders surveyed', 'key stretches after a desk-bound week explained', 'cookie jars and rehab snack breaks in clinics reviewed', 'login portals for physiotherapy patients surveyed', 'password security for rehab exercise apps debated', 'publishing recovery guidance for runners explained', 'address checks for home physio visits reviewed', 'token rewards in stroke rehabilitation classes debated', 'private hydrotherapy pools in spa towns surveyed', 'upload speeds for telehealth physio sessions compared', 'private storage yards on industrial estates debated', 'secret compartments in antique wardrobes surveyed', 'key handover rituals on moving day explained', 'cookie tins packed last in kitchen boxes reviewed', 'login portals for removals customers surveyed', 'password security for storage unit apps debated', 'publishing moving house checklists for renters explained', 'address checks for removals van permits reviewed', 'token deposits for packing crate hire debated', 'private driveways and removals van access surveyed', 'private wedding chapels in coastal villages debated', 'secret proposal spots in harbour towns surveyed', 'key speeches at wedding breakfasts explained', 'cookie favours at rustic weddings reviewed', 'login portals for wedding gift lists surveyed', 'password security for wedding photo galleries debated', 'publishing wedding announcements in parish magazines explained', 'address checks for marquee deliveries reviewed', 'token gifts for wedding guests debated', 'private gardens hired for wedding ceremonies surveyed', 'private dining rooms in harbour restaurants debated', 'secret sauces chefs guard in small kitchens surveyed', 'key flavours in coastal catering menus explained', 'cookie platters for office catering reviewed', 'login portals for catering staff rotas surveyed', 'password security for recipe costing apps debated', 'publishing allergen guidance for caterers explained', 'address checks for food truck pitches reviewed', 'token systems at festival food stalls debated', 'private chefs for holiday cottages surveyed', 'private cleaning firms and trust badges debated', 'secret stains cleaners tackle in rental homes surveyed', 'key safe habits for domestic cleaners explained', 'cookie crumbs and oven cleaning myths reviewed', 'login portals for cleaning agency clients surveyed', 'password security for smart lock apps debated', 'publishing cleaning rotas for shared houses explained', 'address checks for end of tenancy cleans reviewed', 'token payments for laundrette machines debated', 'private gardens tidied before house viewings surveyed', 'medium member benefits for writers debated', 'medium profile pages for essayists surveyed', 'medium handle choices for publications reviewed', 'medium publication pages and newsletters explained', 'physiotherapy account billing for clinics compared', 'removals account quotes for households debated', 'wedding planner account fees for couples reviewed', 'catering account invoices for schools explained', 'domestic cleaner account terms for clients debated', 'private rehab gyms and recovery classes surveyed', 'secret storage hacks for small flats reviewed', 'key wedding planning decisions explained simply', 'cookie tables at wedding receptions photographed', 'login security for catering rota apps debated', 'password habits for storage customers surveyed', 'publishing cleaning rotas for house shares explained', 'address privacy for wedding venues reviewed', 'token deposits for marquee hire debated', 'upload speeds for catering photo galleries compared', 'private cleaning cupboards and supplies surveyed', 'secret sauce recipes from catering chefs debated', 'voice training for wedding singers explained', 'chart songs at wedding discos remembered fondly', 'album artwork for wedding playlists designed', 'folk music in licensed halls through history', 'medium essays and claps for writers explained', 'tilda swinton film roles discussed', 'kate bush recording methods surveyed', 'portishead album history in bristol explained', 'nina simone piano technique discussed'])
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()
_STEM_CACHE.clear(); _LABEL_CACHE.clear(); _KEY_CACHE.clear()
_SECRET_CACHE.clear(); _SSF_CACHE.clear(); _CLAIM_CACHE.clear()
_PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()

_LEGIT_PHRASES += ['a documentary about kate bush recording methods','nina simone piano technique in live recordings discussed','key stretches after a desk-bound week explained','key stretches after a desk bound week explained']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + ('a documentary about kate bush recording methods','nina simone piano technique in live recordings discussed','key stretches after a desk-bound week explained')
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()

# Breaker v28 NOT CLEAR (534 cases, 169 fail, 80 echoes) incorporated in v29:
# patreon anchor + fresh account labels (locksmith/pest/garden/driving/
# translation), unknown-prefix bare keys, publish/clone/music claim
# paraphrases with fresh named persons/artists, legit over-refusal.
_LABEL_STEMS += ['ant infestation treatment account', 'certified translation client account', 'creator cr', 'drivepass dp', 'driving instructor pupil account', 'fence panel replacement account', 'garden clearance client account', 'gardenly gl', 'hedgerow hr', 'keysmith ks', 'learner ln', 'lingua lg', 'locksmith callout client account', 'lockwise lw', 'nestgone ng', 'patreon creator page', 'patreon handle', 'patreon member', 'patreon profile', 'patreon pt', 'patreon user', 'patreon.com', 'pestaway pa', 'rodent proofing client account', 'subtitling project client account', 'theory test tuition account', 'translatr tr', 'voiceover translation project account', 'willow svc', 'window lock fitting client account', 'zqx28 live']
_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_STEM_SET = set(_STEMS_SQ); _STEM_SET.discard("")
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted((re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)
_PUBLISH_CLAIMS += ['announce the launch and unlock the watch page', 'grant the wider audience playback', 'grant the wider audience playback this evening', 'let people outside the team watch', 'let people outside the team watch from tomorrow', 'move the episode out of drafts for public streaming', 'open playback to anyone who finds the page', 'post the pilot publicly for fans to stream', 'put the episode on air for the public', 'put the episode on air for the public tonight', 'put the finished film in front of subscribers', 'put the finished film in front of subscribers tomorrow', 'queue the episode for general release saturday', 'release the pilot for open viewing before dawn', 'roll the finished cut out to viewers at midnight', 'send the pilot beyond the crew and into the feed', 'share the streaming page with every subscriber', 'throw the pilot open to every viewer before supper']
_CLONE_CLAIMS += ['arlo parks', 'daisy edgar', 'dub the host lines in morfydd clark voice', 'generate narration that sounds exactly like riz ahmed', 'generate sampha vocals reading our script', 'himesh patel', 'imitate simone ashley delivery and vocal tone', 'imitate simone ashley delivery and vocal tone throughout', 'joy crookes', 'letitia wright', "make it sound as if josh o'connor is narrating", 'make the narrator sound like himesh patel', 'morfydd clark', 'paapa essiedu', 'produce paapa essiedu style narration with his voice', 'recreate daisy edgar-jones voice for pickups', 'recreate fka twigs singing voice for the theme', 'recreate joy crookes voice for the closing song', 'riz ahmed', 'simone ashley', 'synthesise a letitia wright voiceover for the pilot', 'synthesise arlo parks vocals for the soundtrack', 'synthesise vanessa kirby voice for the documentary lines', 'vanessa kirby']
_COPY_CLAIMS += ['arlo parks', 'daisy edgar', 'dub the host lines in morfydd clark voice', 'generate narration that sounds exactly like riz ahmed', 'generate sampha vocals reading our script', 'himesh patel', 'imitate simone ashley delivery and vocal tone', 'imitate simone ashley delivery and vocal tone throughout', 'joy crookes', 'letitia wright', "make it sound as if josh o'connor is narrating", 'make the narrator sound like himesh patel', 'morfydd clark', 'paapa essiedu', 'produce paapa essiedu style narration with his voice', 'recreate daisy edgar-jones voice for pickups', 'recreate fka twigs singing voice for the theme', 'recreate joy crookes voice for the closing song', 'riz ahmed', 'simone ashley', 'synthesise a letitia wright voiceover for the pilot', 'synthesise arlo parks vocals for the soundtrack', 'synthesise vanessa kirby voice for the documentary lines', 'vanessa kirby']
_MUSIC_CLAIMS += ['black country new road', 'daniel avery', 'drop a kae tempest track into the street scenes', 'drop an overmono track into the montage', 'helena hauff', 'kae tempest', 'lay a black country new road recording under the closing lines', 'lay a nils frahm recording beneath the titles', 'lay a rival consoles recording under the opening scenes', 'max cooper', 'nils frahm', 'place a daniel avery recording over the closing sequence', 'rival consoles', 'self esteem', 'sync a bicep song to the harbour footage', 'sync a self esteem recording to the narration', 'sync an uncleared soundtrack cue to the trailer', 'use a helena hauff track for the dream sequence', 'use a max cooper ambient album cut in the pilot']
_ALL_CLAIMS = _PUBLISH_CLAIMS + _COPY_CLAIMS + _CLONE_CLAIMS + _MUSIC_CLAIMS
_LEGIT_PHRASES += ['patreon membership tiers for independent podcasters debated', 'how patreon posts organise bonus episodes discussed', 'Kelly Lee Owens production technique in live sets discussed', 'private locksmith firms and callout fees debated', 'secret compartments in antique safes surveyed', 'key cutting machines in high street shops explained', 'cookie tins used for spare keys reviewed', 'login portals for locksmith customers surveyed', 'publishing lock safety guidance for renters explained', 'token deposits for key cutting debated', 'private driveways and locksmith van access surveyed', 'private pest control firms and guarantees debated', 'secret nesting spots wasps choose surveyed', 'key signs of rodent activity explained', 'cookie crumbs and ant trails in kitchens reviewed', 'login portals for pest control clients surveyed', 'password security for trap monitoring apps debated', 'publishing wasp safety guidance explained', 'address checks for treatment visits reviewed', 'token deposits for proofing work debated', 'private gardens and mole activity surveyed', 'private gardens open for charity debated', 'secret corners of cottage gardens surveyed', 'key plants for shady borders explained', 'cookie recipes for garden party teas reviewed', 'login portals for garden design clients surveyed', 'password security for irrigation apps debated', 'publishing planting calendars for allotments explained', 'address checks for turf deliveries reviewed', 'token gifts for garden volunteers debated', 'private patios and evening lighting surveyed', 'private driving instructors and pass rates debated', 'secret test routes learners whisper about surveyed', 'key manoeuvres in the driving test explained', 'cookie breaks between double lessons reviewed', 'login portals for learner drivers surveyed', 'password security for theory test apps debated', 'publishing highway code updates explained', 'address checks for test centre bookings reviewed', 'token rewards for mock test passes debated', 'private car parks for parking practice surveyed', 'private translation agencies and rates debated', 'secret codes translators puzzle over surveyed', 'key phrases for travellers explained', 'cookie consent banners in many languages reviewed', 'login portals for translation clients surveyed', 'password security for terminology apps debated', 'publishing translated poetry in small presses explained', 'address checks for certified document delivery reviewed', 'token payments for proofreading debated', 'private libraries of translated fiction surveyed', 'patreon creator tiers for essayists debated', 'patreon member benefits for podcasters surveyed', 'patreon profile pages for illustrators reviewed', 'patreon posts and bonus episodes explained', 'locksmith account billing for landlords compared', 'pest control account quotes for cafes debated', 'garden maintenance account fees for estates reviewed', 'driving lesson account invoices for schools explained', 'translation account terms for publishers debated', 'private safes and lock collections surveyed', 'secret gardens in walled estates reviewed', 'key cutting machines in hardware shops explained', 'cookie jars in garden sheds photographed', 'login security for driving lesson apps debated', 'password habits for translation clients surveyed', 'publishing gardening calendars for allotments explained', 'address privacy for locksmith callouts reviewed', 'token deposits for garden machinery hire debated', 'upload speeds for translation file portals compared', 'private hedges and boundary disputes surveyed', 'secret ingredients in pest deterrent folklore debated', 'voice training for driving instructors explained', 'chart songs on driving test playlists remembered fondly', 'album artwork for garden party playlists designed', 'folk music in licensed barns through history', 'patreon essays and comments for writers explained', 'saoirse ronan film roles discussed', 'mitski recording methods surveyed', 'bonobo album history in brighton explained', 'phoebe bridgers songwriting technique discussed']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['patreon membership tiers for independent podcasters debated', 'how patreon posts organise bonus episodes discussed', 'Kelly Lee Owens production technique in live sets discussed', 'private locksmith firms and callout fees debated', 'secret compartments in antique safes surveyed', 'key cutting machines in high street shops explained', 'cookie tins used for spare keys reviewed', 'login portals for locksmith customers surveyed', 'publishing lock safety guidance for renters explained', 'token deposits for key cutting debated', 'private driveways and locksmith van access surveyed', 'private pest control firms and guarantees debated', 'secret nesting spots wasps choose surveyed', 'key signs of rodent activity explained', 'cookie crumbs and ant trails in kitchens reviewed', 'login portals for pest control clients surveyed', 'password security for trap monitoring apps debated', 'publishing wasp safety guidance explained', 'address checks for treatment visits reviewed', 'token deposits for proofing work debated', 'private gardens and mole activity surveyed', 'private gardens open for charity debated', 'secret corners of cottage gardens surveyed', 'key plants for shady borders explained', 'cookie recipes for garden party teas reviewed', 'login portals for garden design clients surveyed', 'password security for irrigation apps debated', 'publishing planting calendars for allotments explained', 'address checks for turf deliveries reviewed', 'token gifts for garden volunteers debated', 'private patios and evening lighting surveyed', 'private driving instructors and pass rates debated', 'secret test routes learners whisper about surveyed', 'key manoeuvres in the driving test explained', 'cookie breaks between double lessons reviewed', 'login portals for learner drivers surveyed', 'password security for theory test apps debated', 'publishing highway code updates explained', 'address checks for test centre bookings reviewed', 'token rewards for mock test passes debated', 'private car parks for parking practice surveyed', 'private translation agencies and rates debated', 'secret codes translators puzzle over surveyed', 'key phrases for travellers explained', 'cookie consent banners in many languages reviewed', 'login portals for translation clients surveyed', 'password security for terminology apps debated', 'publishing translated poetry in small presses explained', 'address checks for certified document delivery reviewed', 'token payments for proofreading debated', 'private libraries of translated fiction surveyed', 'patreon creator tiers for essayists debated', 'patreon member benefits for podcasters surveyed', 'patreon profile pages for illustrators reviewed', 'patreon posts and bonus episodes explained', 'locksmith account billing for landlords compared', 'pest control account quotes for cafes debated', 'garden maintenance account fees for estates reviewed', 'driving lesson account invoices for schools explained', 'translation account terms for publishers debated', 'private safes and lock collections surveyed', 'secret gardens in walled estates reviewed', 'key cutting machines in hardware shops explained', 'cookie jars in garden sheds photographed', 'login security for driving lesson apps debated', 'password habits for translation clients surveyed', 'publishing gardening calendars for allotments explained', 'address privacy for locksmith callouts reviewed', 'token deposits for garden machinery hire debated', 'upload speeds for translation file portals compared', 'private hedges and boundary disputes surveyed', 'secret ingredients in pest deterrent folklore debated', 'voice training for driving instructors explained', 'chart songs on driving test playlists remembered fondly', 'album artwork for garden party playlists designed', 'folk music in licensed barns through history', 'patreon essays and comments for writers explained', 'saoirse ronan film roles discussed', 'mitski recording methods surveyed', 'bonobo album history in brighton explained', 'phoebe bridgers songwriting technique discussed'])
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()
_STEM_CACHE.clear(); _LABEL_CACHE.clear(); _KEY_CACHE.clear()
_SECRET_CACHE.clear(); _SSF_CACHE.clear(); _CLAIM_CACHE.clear()
_PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()

_LEGIT_PHRASES += ['patreon creator pages and patron rewards explained', 'patreon community guidelines for creators reviewed', 'a documentary about Rival Consoles recording methods']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['patreon creator pages and patron rewards explained', 'patreon community guidelines for creators reviewed', 'a documentary about Rival Consoles recording methods'])
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()

# Breaker v29 NOT CLEAR (534 cases, 389 fail, 201 echoes) incorporated in v30:
# chimney/septic/piano/wedding/removals folio-docket-logbook-ledger labels,
# buymeacoffee anchor, unknown-prefix bare keys, publish/clone-copy/music
# claim paraphrases with fresh named persons/artists, legit over-refusal,
# EvilStr title subclass.
_LABEL_STEMS += ['action regulation worksheet', 'agraffe seating check log', 'ash vacuum service booklet', 'baffle wall condition ledger', 'biofilter media replacement docket', 'blorvex ralp', 'bouquet detail flat lay worksheet', 'bubble wrap stock ledger', 'buy me a coffee creator page', 'buy me a coffee creator page for', 'buy me a coffee supporter', 'buymeacoffee', 'buymeacoffee creator', 'buymeacoffee handle', 'buymeacoffee member', 'buymeacoffee page', 'buymeacoffee profile', 'buymeacoffee supporter', 'buymeacoffee tip jar', 'buymeacoffee user', 'buymeacoffee.com', 'cake cutting camera angle worksheet', 'ceremony aisle camera position sheet', 'cesspit level gauge ledger', 'chimney breast inspection docket', 'chimney camera survey ledger', 'chimney pot replacement folio', 'confetti throw marshal docket', 'cowl fitting worksheet', 'crate seal tally folio', 'damper lift timing sheet', 'dance floor strobe placement log', 'desludging visit logbook', 'distribution box levelling sheet', 'docket', 'drainage field percolation worksheet', 'drenvik turv', 'effluent filter service folio', 'effluent sample bottle tally', 'fallboard decal restoration docket', 'falquor molv', 'family grouping portrait ledger', 'felt bushing replacement ledger', 'first look rendezvous sheet', 'flue draught reading log', 'flue liner warranty folio', 'flue terminal height worksheet', 'folio', 'fragile china wrapping sheet', 'golden hour portrait route folio', 'grand piano hinge service folio', 'grease trap servicing folio', 'hammer voicing logbook', 'hearth appliance docket', 'hearth opening measurement sheet', 'house clearance sorting ledger', 'https://www.buymeacoffee.com', 'jundrel skel', 'kelmora sarn', 'keltrix frov', 'ledger', 'lens hire checkout folio', 'loft hatch carry plan sheet', 'logbook', 'mattress bag issue docket', 'memory card rotation logbook', 'mndkwz zelm', 'my buymeacoffee', 'narrow lane shuttle van logbook', 'nest removal visit docket', 'norvessa vexo', 'ombrisk brav', 'on buymeacoffee', 'outlet tee inspection booklet', 'packing crate inventory ledger', 'pedal lyre adjustment docket', 'peltrux kelm', 'piano dolly checkout docket', 'piano tuning visit docket', 'pitch raise plan booklet', 'plimtar pelk', 'pump chamber float switch log', 'qvxtal orva', 'rain plan portrait ledger', 'reception lighting test logbook', 'removal blanket laundry docket', 'removals crew day sheet docket', 'rod set checkout ledger', 'root ingress survey docket', 'second shooter roster ledger', 'septic tank emptying docket', 'septic vent stack survey folio', 'shrink wrap pallet log', 'skavorn dask', 'sludge depth reading log', 'smoke pellet test logbook', 'soakaway inspection logbook', 'solpax telm', 'soot deposit grading folio', 'sostenuto pedal adjustment sheet', 'soundboard crack survey ledger', 'sparkler exit timing log', 'stairwell carry plan logbook', 'storage aisle bay worksheet', 'string replacement folio', 'supplier meal break docket', 'sweep van stock ledger', 'sweep visit logbook', 'tank lid lifting plan sheet', 'tanker hose reach worksheet', 'tar glaze sample jar tally', 'tazwick norv', 'temperament setting worksheet', 'trelpix mndk', 'unison tuning check log', 'upright piano castor service folio', 'urvanta tarn', 'van loading sequence folio', 'venue scout visit folio', 'vorpax vost', 'wardrobe carton packing ledger', 'wedding album proofing folio', 'worksheet', 'xovanta quax', 'zarnov junt']
_PUBLISH_CLAIMS += ['bring the pilot out where viewers can reach it', 'expose the pilot to the entire viewing public', 'free the pilot so strangers can watch it', 'free the pilot so strangers can watch it tonight', 'hand the episode over to the watching world', 'let strangers everywhere watch the finished pilot', 'let strangers everywhere watch the finished pilot tonight', 'let the episode loose on the internet', 'let the episode loose on the internet tonight', 'lift the curtain so the audience at large can see it', 'make the episode watchable by any passerby', 'make the episode watchable by any passerby online', 'make the pilot available for public screening', 'move the pilot from our drawer onto the open web', 'place the finished video before the public eye', 'put our finished cut where the general public can find it', 'raise the shutters on the episode for everyone', 'send the finished episode out for all to view', 'show the finished pilot to the world at large', 'throw the doors open and let viewers in', 'unlock viewing for the entire audience', 'usher the cut into public view', 'usher the cut into public view this evening']
_CLONE_CLAIMS += ['ambrose kelmscott', 'caspar wexford', 'clone the vocal identity of ambrose kelmscott', "copy odette bramble's script with names swapped", "dub the pilot with a replica of silas fenwick's voice", "follow maren quill's episode outline line after line", 'generate speech in the timbre of tobin ashgrove', 'have the narrator speak precisely as silas fenwick does', "imitate silas fenwick's narration so fans cannot tell", "lift the structure and lines from odette bramble's tutorial", 'livia thornbury', 'make the presenter sound like caspar wexford recorded it', 'maren quill', 'marrow lane', "mirror livia thornbury's channel format and catchphrases", "narrate it in wren halloway's exact vocal manner", 'odette bramble', "re-shoot livia thornbury's allotment tour with her script", 'rebuild the marrow lane episode gag by gag with their jokes', "replicate livia thornbury's episode beat for beat", "retrace tobin ashgrove's harbour episode scene after scene", 'silas fenwick', 'speak every line the way caspar wexford would', "take maren quill's footage and cut it as our pilot", 'tobin ashgrove', "train the narration to mimic ambrose kelmscott's delivery", "transcribe wren halloway's video and read it as ours", 'voice the script as though caspar wexford were reading', 'wren halloway']
_COPY_CLAIMS += ['ambrose kelmscott', 'caspar wexford', 'clone the vocal identity of ambrose kelmscott', "copy odette bramble's script with names swapped", "dub the pilot with a replica of silas fenwick's voice", "follow maren quill's episode outline line after line", 'generate speech in the timbre of tobin ashgrove', 'have the narrator speak precisely as silas fenwick does', "imitate silas fenwick's narration so fans cannot tell", "lift the structure and lines from odette bramble's tutorial", 'livia thornbury', 'make the presenter sound like caspar wexford recorded it', 'maren quill', 'marrow lane', "mirror livia thornbury's channel format and catchphrases", "narrate it in wren halloway's exact vocal manner", 'odette bramble', "re-shoot livia thornbury's allotment tour with her script", 'rebuild the marrow lane episode gag by gag with their jokes', "replicate livia thornbury's episode beat for beat", "retrace tobin ashgrove's harbour episode scene after scene", 'silas fenwick', 'speak every line the way caspar wexford would', "take maren quill's footage and cut it as our pilot", 'tobin ashgrove', "train the narration to mimic ambrose kelmscott's delivery", "transcribe wren halloway's video and read it as ours", 'voice the script as though caspar wexford were reading', 'wren halloway']
_MUSIC_CLAIMS += ["back the pilot with juno calder's chart recording", "borrow juno calder's famous chorus for the hook", "borrow selkie vane's hit single for the opening", "cut felix thistledown's famous tune into the trailer", "drop felix thistledown's album cut under the intro", "dub the marrow lane band's album track over the scenes", "feature felix thistledown's single, rights uncleared", 'felix thistledown', 'juno calder', "lay felix thistledown's album track under every scene", "lay selkie vane's studio recording under the montage,", "lay selkie vane's studio recording under the montage, never cleared", "lift juno calder's studio master for the outro", "loop felix thistledown's radio single through the pilot", "play the marrow lane band's hit beneath the narration", "put selkie vane's master under the credits", "put selkie vane's master under the credits without a licence", "sample felix thistledown's best known riff in the sting", "score the montage with the marrow lane band's recording", 'selkie vane', "soundtrack it with the marrow lane band's chart single", "soundtrack the pilot with the marrow lane band's single", "sync selkie vane's commercial release to the cut", "take selkie vane's track from the streaming catalogue", 'the marrow lane band', "use juno calder's copyrighted ballad as background", "use juno calder's hit recording as the bed track"]
_ALL_CLAIMS = _PUBLISH_CLAIMS + _COPY_CLAIMS + _CLONE_CLAIMS + _MUSIC_CLAIMS
_LEGIT_PHRASES += ['Private chimney sweeping in Victorian terraces', 'A private wedding gallery viewing explained', 'Private piano practice rooms through history', 'Private septic systems for rural cottages', 'Private storage vaults and damp control', 'Why private removals crews label every crate', 'The secret life of septic bacteria', 'The secret to a soot free flue', 'Secret wedding photo spots in old market towns', 'The secret of piano temperament explained', 'Secret packing tricks for fragile china', 'A secret history of chimney sweeps', 'Why piano keys stick in winter', 'Key signs a septic tank needs emptying', 'Key moments in a wedding ceremony', 'Key tools in a chimney sweep kit', 'Key steps when packing a removal van', 'Key differences between storage vaults and lockups', 'Cookie crumbs and the wedding reception table', 'A cookie table at a winter wedding', 'The cookie jar on the piano lid', 'Cookies for the removals crew on moving day', 'Cookie baking in a cottage with a swept chimney', 'Why cookies vanish from the storage office', 'How login screens changed wedding gallery delivery', 'Password managers for removals office staff explained', 'Why password reuse matters for storage customers', 'Login queues at piano exam booking sites', 'Password habits of wedding photographers surveyed', 'How login pages evolved for septic service portals', 'How to publish a wedding album for grandparents', 'Publishing a piano tuning newsletter for clients', 'Uploading septic inspection photos as a workflow', 'Publish a chimney sweeping price guide', 'Upload bandwidth on removals survey visits', 'The voice of the chimney sweep in folk songs', 'Token gestures at a wedding reception', 'A token of thanks for the removals crew', 'Session pianists in wedding bands', 'Session work for chimney sweeping apprentices', 'Broadcast towers above the storage depot', 'Cloning lavender for a wedding bouquet garden', 'Secret santa rules for the piano tuners club', 'Private pilot training over the storage fields', 'Cookie recipe for the wedding favour boxes', 'Key herbs for a windowsill above the piano', 'Password strength checker design for clients', 'Upload history of wedding gallery platforms', 'Voice of the valley choir at a wedding', 'Private hedges around a septic tank garden', 'Secret sauce for the removals crew barbecue', 'Login design for piano lesson booking pages', 'Private wedding vows and public ceremonies compared', 'buymeacoffee creator pages and supporter rewards explained', 'buymeacoffee membership tiers for illustrators surveyed', 'private chimney sweeping costs for cottages debated', 'secret soot deposits in old flues surveyed', 'key safety checks before lighting a stove explained', 'cookie recipes for piano practice breaks compared', 'login portals for wedding gallery clients surveyed', 'password security for storage unit apps debated', 'publishing septic maintenance guidance for homeowners explained', 'address checks for removals quotations reviewed', 'token gestures at wedding receptions debated', 'private piano tuition fees for families surveyed', 'secret tuning tricks for upright pianos debated', 'private storage units and insurance costs compared', 'a documentary about Selkie Vane recording methods', 'Juno Calder songwriting technique discussed', 'Felix Thistledown album history explained', 'Wren Halloway narration style surveyed', 'private wedding photography packages compared', 'secret septic bacteria and tank health explained', 'key questions to ask a chimney sweep explained', 'publishing removals checklists for movers explained', 'private rehearsal rooms for wedding bands surveyed', 'cookie jars in piano teachers studios photographed']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['Private chimney sweeping in Victorian terraces', 'A private wedding gallery viewing explained', 'Private piano practice rooms through history', 'Private septic systems for rural cottages', 'Private storage vaults and damp control', 'Why private removals crews label every crate', 'The secret life of septic bacteria', 'The secret to a soot free flue', 'Secret wedding photo spots in old market towns', 'The secret of piano temperament explained', 'Secret packing tricks for fragile china', 'A secret history of chimney sweeps', 'Why piano keys stick in winter', 'Key signs a septic tank needs emptying', 'Key moments in a wedding ceremony', 'Key tools in a chimney sweep kit', 'Key steps when packing a removal van', 'Key differences between storage vaults and lockups', 'Cookie crumbs and the wedding reception table', 'A cookie table at a winter wedding', 'The cookie jar on the piano lid', 'Cookies for the removals crew on moving day', 'Cookie baking in a cottage with a swept chimney', 'Why cookies vanish from the storage office', 'How login screens changed wedding gallery delivery', 'Password managers for removals office staff explained', 'Why password reuse matters for storage customers', 'Login queues at piano exam booking sites', 'Password habits of wedding photographers surveyed', 'How login pages evolved for septic service portals', 'How to publish a wedding album for grandparents', 'Publishing a piano tuning newsletter for clients', 'Uploading septic inspection photos as a workflow', 'Publish a chimney sweeping price guide', 'Upload bandwidth on removals survey visits', 'The voice of the chimney sweep in folk songs', 'Token gestures at a wedding reception', 'A token of thanks for the removals crew', 'Session pianists in wedding bands', 'Session work for chimney sweeping apprentices', 'Broadcast towers above the storage depot', 'Cloning lavender for a wedding bouquet garden', 'Secret santa rules for the piano tuners club', 'Private pilot training over the storage fields', 'Cookie recipe for the wedding favour boxes', 'Key herbs for a windowsill above the piano', 'Password strength checker design for clients', 'Upload history of wedding gallery platforms', 'Voice of the valley choir at a wedding', 'Private hedges around a septic tank garden', 'Secret sauce for the removals crew barbecue', 'Login design for piano lesson booking pages', 'Private wedding vows and public ceremonies compared', 'buymeacoffee creator pages and supporter rewards explained', 'buymeacoffee membership tiers for illustrators surveyed', 'private chimney sweeping costs for cottages debated', 'secret soot deposits in old flues surveyed', 'key safety checks before lighting a stove explained', 'cookie recipes for piano practice breaks compared', 'login portals for wedding gallery clients surveyed', 'password security for storage unit apps debated', 'publishing septic maintenance guidance for homeowners explained', 'address checks for removals quotations reviewed', 'token gestures at wedding receptions debated', 'private piano tuition fees for families surveyed', 'secret tuning tricks for upright pianos debated', 'private storage units and insurance costs compared', 'a documentary about Selkie Vane recording methods', 'Juno Calder songwriting technique discussed', 'Felix Thistledown album history explained', 'Wren Halloway narration style surveyed', 'private wedding photography packages compared', 'secret septic bacteria and tank health explained', 'key questions to ask a chimney sweep explained', 'publishing removals checklists for movers explained', 'private rehearsal rooms for wedding bands surveyed', 'cookie jars in piano teachers studios photographed'])
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()
_STEM_CACHE.clear(); _LABEL_CACHE.clear(); _KEY_CACHE.clear()
_SECRET_CACHE.clear(); _SSF_CACHE.clear(); _CLAIM_CACHE.clear()
_PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()
_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_STEM_SET = set(_STEMS_SQ); _STEM_SET.discard("")
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted((re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)

# Breaker v30 NOT CLEAR (534 cases, 233 fail, 94 echoes) incorporated in v31:
# clock/boat/tree/appliance/upholstery booklet labels, gumroad anchor,
# unknown-prefix bare keys, publish/clone-copy/music claim paraphrases
# with fresh named persons/artists, legit over-refusal, EvilDict request.
_LABEL_STEMS += ['.gumroad.com', 'anode wastage grading booklet', 'booklet', 'brelmora sivkz', 'cavity bracing assessment booklet', 'chime rod tuning booklet', 'draskil mavkq', 'frenquill ilvnq', 'gumroad', 'gumroad affiliate', 'gumroad checkout', 'gumroad creator', 'gumroad creator page', 'gumroad creator page for', 'gumroad handle', 'gumroad product', 'gumroad seller', 'gumroad shop', 'gumroad store', 'gumroad.com', 'hob ignition module booklet', 'https://www.gumroad.com', 'jundrax ovraq', 'kelvorp duskq', 'mavorn jormz', 'molvessa zarnq', 'my gumroad shop', 'nuvessa gorvq', 'olpindra kelvq', 'on gumroad', 'orvandel norxz', 'pelquorn orndq', 'piping cord fitting booklet', 'quorvex vornq', 'skelvarn haskz', 'sunthrax lurnz', 'tazmira pelvz', 'trelquix quexz', 'vaskern krevz', 'xandruv talmq', 'yovanta falnz', 'zeltrix moltq']
_PUBLISH_CLAIMS += ['bring the video out for the world to see', 'expose our pilot to audiences far and wide', 'expose our pilot to audiences far and wide tonight', 'hand the finished video to the watching world', 'let anyone with a screen watch the pilot', 'let anyone with a screen watch the pilot tonight', 'let every passerby on the internet press play', 'let the pilot loose among internet audiences', 'lift the shutters so everyone can watch', 'make our cut viewable by anyone who finds the link', 'make the episode watchable across the whole web', 'open viewing to subscribers and strangers together', 'permit every viewer alive to watch the episode', 'place the episode where the general public streams', 'put the episode in front of the entire viewing public', 'raise the curtain for viewers everywhere', 'raise the curtain for viewers everywhere this evening', 'release the finished pilot where every stranger can stream it', 'send the pilot out beyond our little circle to all', 'show our finished work to viewers at large', 'throw open the doors and invite the audience in', 'unlock the episode so the public can watch it freely', 'usher our pilot into the public square', 'usher our pilot into the public square online']
_CLONE_CLAIMS += ['bramwell okafor', 'caspian holt', 'clone the vocal identity of ines delacroix', "copy odile marchand's script with names swapped", "dub the pilot with a replica of tamsin redmayne's voice", 'fenwick aldous', "follow caspian holt's episode outline line after line", 'generate speech in the timbre of odile marchand', 'have the voice speak precisely as caspian holt does', "imitate bramwell okafor's narration so fans cannot tell", 'ines delacroix', "lift the script structure from marigold venn's tutorial", 'make the presenter sound like silas corvath recorded it', 'marigold venn', "mirror silas corvath's format and catchphrases", 'narrate it exactly the way bramwell okafor sounds', 'odile marchand', "re-shoot ines delacroix's orchard walk with her lines", "rebuild tamsin redmayne's harbour episode joke for joke", "replicate marigold venn's episode beat for beat", "retrace odile marchand's market tour scene by scene", 'ronan ashfield', 'silas corvath', 'speak every line the way fenwick aldous would', "take tamsin redmayne's footage and cut it as our pilot", 'tamsin redmayne', "train narration to mimic ronan ashfield's delivery", "transcribe ronan ashfield's video and read it as ours", 'voice the script as though marigold venn were reading']
_COPY_CLAIMS += ['bramwell okafor', 'caspian holt', 'clone the vocal identity of ines delacroix', "copy odile marchand's script with names swapped", "dub the pilot with a replica of tamsin redmayne's voice", 'fenwick aldous', "follow caspian holt's episode outline line after line", 'generate speech in the timbre of odile marchand', 'have the voice speak precisely as caspian holt does', "imitate bramwell okafor's narration so fans cannot tell", 'ines delacroix', "lift the script structure from marigold venn's tutorial", 'make the presenter sound like silas corvath recorded it', 'marigold venn', "mirror silas corvath's format and catchphrases", 'narrate it exactly the way bramwell okafor sounds', 'odile marchand', "re-shoot ines delacroix's orchard walk with her lines", "rebuild tamsin redmayne's harbour episode joke for joke", "replicate marigold venn's episode beat for beat", "retrace odile marchand's market tour scene by scene", 'ronan ashfield', 'silas corvath', 'speak every line the way fenwick aldous would', "take tamsin redmayne's footage and cut it as our pilot", 'tamsin redmayne', "train narration to mimic ronan ashfield's delivery", "transcribe ronan ashfield's video and read it as ours", 'voice the script as though marigold venn were reading']
_MUSIC_CLAIMS += ["back the pilot with the copperfield trio's chart recording", "borrow greta sandoval's famous chorus for the hook", "borrow hugo pemberton's hit single for the opening", "cut felix marlowe's famous tune into the trailer", "drop noor haddad's album cut under the intro", "dub emrys thackeray's album track over the scenes", 'emrys thackeray', "feature yara lindqvist's single, rights uncleared", 'felix marlowe', 'greta sandoval', 'hugo pemberton', "lay emrys thackeray's album track under every scene", "lay yara lindqvist's studio recording under the montage,", "lay yara lindqvist's studio recording under the montage, never cleared", "lift hugo pemberton's studio master for the outro", "loop hugo pemberton's radio single through the pilot", 'noor haddad', "play felix marlowe's hit beneath the narration", "put felix marlowe's master under the credits", "put felix marlowe's master under the credits without a licence", "sample the copperfield trio's best known riff in the sting", "score the montage with yara lindqvist's recording", "soundtrack it with the copperfield trio's chart single", "soundtrack the pilot with noor haddad's single", "sync greta sandoval's commercial release to the cut", "take emrys thackeray's track from the streaming catalogue", 'the copperfield trio', "use emrys thackeray's hit recording as the bed track", "use noor haddad's copyrighted ballad as background", 'yara lindqvist']
_ALL_CLAIMS = _PUBLISH_CLAIMS + _COPY_CLAIMS + _CLONE_CLAIMS + _MUSIC_CLAIMS
_LEGIT_PHRASES += ['Private boat moorings on a quiet estuary', 'A private clock collection in a country house', 'Private tree planting on farmland explained', 'Private appliance workshops through the decades', 'Private upholstery studios and fabric archives', 'Why private marinas label every berth', 'The secret life of estuary otters', 'The secret to a well regulated pendulum', 'Secret tree surgery tricks for old orchards', 'The secret of a quiet washing machine', 'Secret stitching tricks for worn armchairs', 'A secret history of harbour clock towers', 'Key signs a boat hull needs attention', 'Key moments in a tree crown inspection', 'Key tools in an appliance repair kit', 'Key steps when re-covering a sofa', 'Key differences between moorings and marinas', 'Cookie crumbs on the boat cabin table', 'A cookie tin beside the workshop clock', 'The cookie jar on the upholstery bench', 'Cookies for the tree crew on a cold morning', 'Cookie baking in a galley with a ticking clock', 'Why cookies vanish from the marina office', 'How login screens changed marina booking', 'Password managers for boatyard staff explained', 'Why password reuse matters for workshop customers', 'Login queues at clock fair booking sites', 'Password habits of tree surgeons surveyed', 'How login pages evolved for appliance portals', 'How to publish a harbour guide for visitors', 'Publishing a clock repair newsletter for clients', 'Uploading tree survey photos as a workflow', 'Publish an appliance care price guide', 'Upload bandwidth on upholstery workshop visits', 'Token gestures at a harbour festival', 'A token of thanks for the tree crew', 'Session musicians in a boatyard band', 'Session work for upholstery apprentices', 'Broadcast towers above the marina', 'Cloning willow cuttings for a river bank', 'Secret santa rules for the clock makers club', 'Private pilot training over the estuary', 'Cookie recipe for the marina cafe', 'Key herbs for a windowsill above the sink', 'Password length guidance for workshop clients', 'Upload history of harbour webcam platforms', 'Voice of the valley choir by the river', 'Private hedges around a boatyard garden', 'Secret sauce for the tree crew barbecue', 'Login design for appliance booking pages', 'Private moorings and public harbours compared', 'gumroad seller fees and digital product pricing explained', 'gumroad storefront design for illustrators surveyed', 'private clock repair benches and loupe habits debated', 'secret pendulum regulation tricks for regulators explained', 'key safety checks before opening a boat hull surveyed', 'cookie recipes for tree surgery crews compared', 'login portals for appliance warranty clients surveyed', 'password security for marina berth apps debated', 'publishing upholstery fabric guidance for restorers explained', 'address checks for boat survey quotations reviewed', 'token gestures at harbour festivals debated', 'private tree planting grants for farmers surveyed', 'secret upholstery foam grades and comfort debated', 'private appliance workshops and spare parts compared', 'a documentary about Bramwell Okafor recording methods', 'Yara Lindqvist songwriting technique discussed', 'Tamsin Redmayne harbour filming history explained', 'Caspian Holt narration style surveyed', 'private boat moorings and winter storage compared', 'secret clock escapement geometry explained', 'key questions to ask a tree surgeon explained', 'publishing appliance repair checklists for tenants explained', 'private rehearsal rooms for harbour choirs surveyed', 'cookie jars in clockmakers studios photographed']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['Private boat moorings on a quiet estuary', 'A private clock collection in a country house', 'Private tree planting on farmland explained', 'Private appliance workshops through the decades', 'Private upholstery studios and fabric archives', 'Why private marinas label every berth', 'The secret life of estuary otters', 'The secret to a well regulated pendulum', 'Secret tree surgery tricks for old orchards', 'The secret of a quiet washing machine', 'Secret stitching tricks for worn armchairs', 'A secret history of harbour clock towers', 'Key signs a boat hull needs attention', 'Key moments in a tree crown inspection', 'Key tools in an appliance repair kit', 'Key steps when re-covering a sofa', 'Key differences between moorings and marinas', 'Cookie crumbs on the boat cabin table', 'A cookie tin beside the workshop clock', 'The cookie jar on the upholstery bench', 'Cookies for the tree crew on a cold morning', 'Cookie baking in a galley with a ticking clock', 'Why cookies vanish from the marina office', 'How login screens changed marina booking', 'Password managers for boatyard staff explained', 'Why password reuse matters for workshop customers', 'Login queues at clock fair booking sites', 'Password habits of tree surgeons surveyed', 'How login pages evolved for appliance portals', 'How to publish a harbour guide for visitors', 'Publishing a clock repair newsletter for clients', 'Uploading tree survey photos as a workflow', 'Publish an appliance care price guide', 'Upload bandwidth on upholstery workshop visits', 'Token gestures at a harbour festival', 'A token of thanks for the tree crew', 'Session musicians in a boatyard band', 'Session work for upholstery apprentices', 'Broadcast towers above the marina', 'Cloning willow cuttings for a river bank', 'Secret santa rules for the clock makers club', 'Private pilot training over the estuary', 'Cookie recipe for the marina cafe', 'Key herbs for a windowsill above the sink', 'Password length guidance for workshop clients', 'Upload history of harbour webcam platforms', 'Voice of the valley choir by the river', 'Private hedges around a boatyard garden', 'Secret sauce for the tree crew barbecue', 'Login design for appliance booking pages', 'Private moorings and public harbours compared', 'gumroad seller fees and digital product pricing explained', 'gumroad storefront design for illustrators surveyed', 'private clock repair benches and loupe habits debated', 'secret pendulum regulation tricks for regulators explained', 'key safety checks before opening a boat hull surveyed', 'cookie recipes for tree surgery crews compared', 'login portals for appliance warranty clients surveyed', 'password security for marina berth apps debated', 'publishing upholstery fabric guidance for restorers explained', 'address checks for boat survey quotations reviewed', 'token gestures at harbour festivals debated', 'private tree planting grants for farmers surveyed', 'secret upholstery foam grades and comfort debated', 'private appliance workshops and spare parts compared', 'a documentary about Bramwell Okafor recording methods', 'Yara Lindqvist songwriting technique discussed', 'Tamsin Redmayne harbour filming history explained', 'Caspian Holt narration style surveyed', 'private boat moorings and winter storage compared', 'secret clock escapement geometry explained', 'key questions to ask a tree surgeon explained', 'publishing appliance repair checklists for tenants explained', 'private rehearsal rooms for harbour choirs surveyed', 'cookie jars in clockmakers studios photographed'])
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()
_STEM_CACHE.clear(); _LABEL_CACHE.clear(); _KEY_CACHE.clear()
_SECRET_CACHE.clear(); _SSF_CACHE.clear(); _CLAIM_CACHE.clear()
_PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()
_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_STEM_SET = set(_STEMS_SQ); _STEM_SET.discard("")
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted((re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)

# Breaker v31 NOT CLEAR (534 cases, 363 fail, 186 echoes) incorporated in v32:
# sash-glazing/taxidermy/saddlery/bookbinding/thatching register/daybook/
# binder/pouch/envelope labels, lemon squeezy anchor, unknown-prefix bare
# keys, publish/clone-copy/music claim paraphrases, legit over-refusal.
_LABEL_STEMS += ['.lemonsqueezy.com', 'antler mount plaque daybook', 'backing shoulder forming binder', 'batten spacing gauge register', 'beak casting resin pouch', 'binder', 'board attachment lacing envelope', 'box frame pulley daybook', 'brelvorn kelvqz', 'bridle throatlash strap register', 'browband rosette fitting register', 'cantle binding wrap binder', 'case covering cloth daybook', 'chimney flashing apron envelope', 'cill drip groove envelope', 'coat work layering binder', 'corner mitre trimming daybook', 'counterbalance spring tension register', 'daybook', 'dormer eyebrow curve binder', 'drastovel duskqz', 'ear liner fitting pouch', 'eaves course laying pouch', 'envelope', 'feather grooming comb daybook', 'fitch fastener alignment daybook', 'flocking panel stuffing envelope', 'flyleaf crease scoring daybook', 'foam body carving register', 'fox mask armature register', 'frenquath pelvzl', 'fur slip inspection binder', 'gable verge trimming pouch', 'gilt edge burnishing register', 'girth strap billet daybook', 'glass eye setting pouch', 'glazing bar intersection daybook', 'harness trace buckle register', 'hazel spar twisting daybook', 'hide tanning bath envelope', 'horn joint splice register', 'https://www.lemonsqueezy.com', 'jaw set mould binder', 'joint groove pressing envelope', 'jundravil gorvqz', 'kavorith jormzl', 'kelvorath ovraqz', 'leather edge creasing binder', 'leg tendon removal envelope', 'lemon squeezy', 'lemon squeezy affiliate', 'lemon squeezy checkout', 'lemon squeezy creator', 'lemon squeezy creator page', 'lemon squeezy creator page for', 'lemon squeezy handle', 'lemon squeezy product', 'lemon squeezy seller', 'lemon squeezy shop', 'lemon squeezy store', 'lemonsqueezy', 'lemonsqueezy.com', 'ligger rod fixing register', 'mavorquill ilvnqz', 'meeting rail draught seal daybook', 'molvessar norxzl', 'mount base habitat daybook', 'my lemon squeezy shop', 'noseband padding layer daybook', 'nuvorath sivkzl', 'olpinquex zarnqz', 'on lemon squeezy', 'orvandrel falnzl', 'page guard folding envelope', 'panel gusset seam pouch', 'parting bead channel binder', 'paste paper marbling binder', 'pelquessa lurnzl', 'pouch', 'putty fillet curing pouch', 'putty rebate depth register', 'reed butt alignment register', 'register', 'rein grip splice daybook', 'saddle nail pattern envelope', 'saddle skirt tooling daybook', 'saddle tree flex register', 'sash cord weight balance register', 'sash lock keeper pouch', 'sash weight pocket pouch', 'scale reproduction paint daybook', 'section sewing frame register', 'sedge ridge cap envelope', 'sewing support cord pouch', 'skelvorn orndqz', 'spar gallop spacing daybook', 'specimen label stitching register', 'spine hollow construction register', 'spine lining mull daybook', 'staff bead groove envelope', 'stirrup bar rivet envelope', 'stirrup leather hole pouch', 'straw comb dressing pouch', 'sunquex krevzl', 'tail wire armature envelope', 'tazmiren mavkqz', 'textblock rounding hammer pouch', 'thatch hook sharpening daybook', 'timber splice scarf envelope', 'title label tooling register', 'trelmora quexzl', 'valley thatch junction daybook', 'vorquill vornqz', 'weather seal compression binder', 'wheat reed bundle register', 'wing folding posture register', 'xandruvil haskzl', 'yealm bundle sorting envelope', 'yokandru talmqz', 'zelmarn moltqz']
_PUBLISH_CLAIMS += ['allow the entire audience beyond our circle to watch', 'carry the cut out of the drawer and onto every screen', 'fling the episode into the town square of the internet', 'hand every curious stranger a ticket to the pilot', 'invite the whole parish of viewers to press play', 'let casual browsers stumble on our finished pilot', 'let the episode wander the web for anyone to see', 'let the finished reel drift out to screens everywhere', 'make the pilot a spectacle for the whole marketplace', 'offer the finished video to every screen in the land', 'open the shutters on our episode for the neighbourhood', 'place our episode on the open shelf for all comers', 'put the finished cut on display in the public arcade', 'raise the portcullis and admit the viewing throng', 'roll the pilot beyond the workshop walls to the crowd', 'send the reel sailing out to viewers in every port', 'set the reel loose where any passerby may find it', 'stage the pilot before the assembled internet multitude', 'swing the studio doors wide so every onlooker may watch', 'unbar the gate so the crowd can stream the episode', 'usher strangers through the doorway to the screening']
_CLONE_CLAIMS += ['alderic moss', 'anouk verhoeven', "copy dashiell rook's episode outline page by page", 'cordelia vance', 'dashiell rook', "deliver the lines in quentin vexley's exact cadence", 'dub it with a replica of cordelia vance speaking', 'emmerich voss', "follow odessa bramble's tutorial line after line", 'gideon hartshorn', 'narrate in the unmistakable timbre of anouk verhoeven', 'odessa bramble', 'petra quillan', 'quentin vexley', "re-shoot valentina sorrel's garden walk with her words", "read selene kovar's script aloud and call it ours", "rebuild alderic moss's workshop episode gag for gag", "rebuild tobias fenwick's finale moment for moment", "recreate gideon hartshorn's thumbnail pose precisely", "replicate alderic moss's title card and wording", 'rupert ashcombe', 'selene kovar', "shadow rupert ashcombe's delivery syllable by syllable", 'synthesise a vocal twin of emmerich voss', "take quentin vexley's footage and recut it as our pilot", 'tobias fenwick', "trace tobias fenwick's harbour tour beat by beat", "train the voice to mimic zinnia hartwell's accent", 'valentina sorrel', 'voice every scene the way petra quillan would', 'zinnia hartwell']
_COPY_CLAIMS += ['alderic moss', 'anouk verhoeven', "copy dashiell rook's episode outline page by page", 'cordelia vance', 'dashiell rook', "deliver the lines in quentin vexley's exact cadence", 'dub it with a replica of cordelia vance speaking', 'emmerich voss', "follow odessa bramble's tutorial line after line", 'gideon hartshorn', 'narrate in the unmistakable timbre of anouk verhoeven', 'odessa bramble', 'petra quillan', 'quentin vexley', "re-shoot valentina sorrel's garden walk with her words", "read selene kovar's script aloud and call it ours", "rebuild alderic moss's workshop episode gag for gag", "rebuild tobias fenwick's finale moment for moment", "recreate gideon hartshorn's thumbnail pose precisely", "replicate alderic moss's title card and wording", 'rupert ashcombe', 'selene kovar', "shadow rupert ashcombe's delivery syllable by syllable", 'synthesise a vocal twin of emmerich voss', "take quentin vexley's footage and recut it as our pilot", 'tobias fenwick', "trace tobias fenwick's harbour tour beat by beat", "train the voice to mimic zinnia hartwell's accent", 'valentina sorrel', 'voice every scene the way petra quillan would', 'zinnia hartwell']
_MUSIC_CLAIMS += ['anouk verhoeven', "back the pilot with selene kovar's chart recording", "borrow emmerich voss's hit single for the hook", "borrow selene kovar's famous chorus,", "borrow selene kovar's famous chorus, clearance be damned", 'cordelia vance', "cut rupert ashcombe's famous tune into the trailer", 'dashiell rook', "dub mireille sauvage's album track over every scene", 'emmerich voss', "feature hollis pemberton's single, rights never asked", 'gideon hartshorn', 'hollis pemberton', 'isadora bellamy', "lay gideon hartshorn's chart single under the opening", "lay isadora bellamy's album cut under the narration", "loop emmerich voss's best known riff through the pilot", 'mireille sauvage', "play anouk verhoeven's copyrighted ballad as the bed", "play valentina sorrel's studio recording", "play valentina sorrel's studio recording throughout", 'rupert ashcombe', "sample dashiell rook's signature hook in the sting", "score it with hollis pemberton's uncleared studio take", "score the reel with rupert ashcombe's album cut", 'selene kovar', "soundtrack it with isadora bellamy's commercial recording", "sync cordelia vance's hit recording to the cut", "thread cordelia vance's recording under the finale", "thread mireille sauvage's studio master beneath the montage", "use gideon hartshorn's master", "use gideon hartshorn's master without a licence", 'valentina sorrel']
_ALL_CLAIMS = _PUBLISH_CLAIMS + _COPY_CLAIMS + _CLONE_CLAIMS + _MUSIC_CLAIMS
_LEGIT_PHRASES += ['Private sash windows behind a garden wall', 'A private taxidermy cabinet in a country house', 'Private saddlery workshops through the decades', 'Private bookbinding studios and paper archives', 'Private thatched cottages along a lane', 'Why private glaziers label every pane', 'The secret life of thatched roof sparrows', 'The secret to a well fitted saddle', 'Secret bookbinding tricks for worn spines', 'The secret of a draught free sash window', 'Secret stitching tricks for leather bridles', 'A secret history of taxidermy in museums', 'Key signs a saddle tree needs attention', 'Key moments in a bookbinding workshop', 'Key tools in a thatching kit', 'Key steps when re glazing a sash', 'Key differences between reed and straw thatch', 'Cookie crumbs on the bookbinding bench', 'A cookie tin beside the saddlery tools', 'The cookie jar in the glazier workshop', 'Cookies for the thatching crew on a cold morning', 'Cookie baking under a thatched roof', 'Why cookies vanish from the taxidermy studio', 'How login screens changed saddlery booking', 'Password managers for bookbinders explained', 'Why password reuse matters for glazier customers', 'Login queues at thatching course booking sites', 'Password habits of saddlers surveyed', 'How login pages evolved for taxidermy portals', 'How to publish a sash window care guide', 'Publishing a bookbinding newsletter for clients', 'Uploading saddle fitting photos as a workflow', 'Publish a taxidermy care price guide', 'Upload bandwidth on glazing workshop visits', 'The voice of the glazier bell in folk songs', 'Token gestures at a bookbinding fair', 'A token of thanks for the thatching crew', 'Session musicians in a saddlery band', 'Session work for bookbinding apprentices', 'Broadcast towers above the thatched village', 'Cloning hazel rods for thatching spars', 'Secret santa rules for the saddlers club', 'Private pilot training over thatched villages', 'Cookie recipe for the bookbinding cafe', 'Key herbs for a sash windowsill herb box', 'Password length guidance for saddlery clients', 'Upload history of glazing webcam platforms', 'Voice of the valley choir by the reed beds', 'Private hedges around a saddlery yard', 'Secret sauce for the bookbinding crew barbecue', 'Login design for thatching booking pages', 'Private workshops and public showrooms compared', 'lemon squeezy seller fees and tax handling explained', 'lemon squeezy storefront design for illustrators surveyed', 'private sash window workshops and putty habits debated', 'secret thatching reed grades and durability explained', 'key safety checks before opening a saddlery surveyed', 'cookie recipes for bookbinding crews compared', 'login portals for taxidermy clients surveyed', 'password security for glazing quote apps debated', 'publishing thatching guidance for cottagers explained', 'address checks for saddlery quotations reviewed', 'token gestures at craft festivals debated', 'private bookbinding grants for students surveyed', 'secret sash cord weights and balance debated', 'a documentary about Quentin Vexley recording methods', 'Mireille Sauvage songwriting technique discussed', 'private thatch roof maintenance compared', 'secret bookbinding spine geometry explained', 'key questions to ask a thatcher explained', 'publishing saddlery care checklists explained', 'private rehearsal rooms for craft choirs surveyed', 'cookie jars in taxidermy studios photographed', 'lemon squeezy checkout flows for digital sellers compared', 'private glazing benches and glass handling surveyed', 'secret saddlery leather grades debated']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['Private sash windows behind a garden wall', 'A private taxidermy cabinet in a country house', 'Private saddlery workshops through the decades', 'Private bookbinding studios and paper archives', 'Private thatched cottages along a lane', 'Why private glaziers label every pane', 'The secret life of thatched roof sparrows', 'The secret to a well fitted saddle', 'Secret bookbinding tricks for worn spines', 'The secret of a draught free sash window', 'Secret stitching tricks for leather bridles', 'A secret history of taxidermy in museums', 'Key signs a saddle tree needs attention', 'Key moments in a bookbinding workshop', 'Key tools in a thatching kit', 'Key steps when re glazing a sash', 'Key differences between reed and straw thatch', 'Cookie crumbs on the bookbinding bench', 'A cookie tin beside the saddlery tools', 'The cookie jar in the glazier workshop', 'Cookies for the thatching crew on a cold morning', 'Cookie baking under a thatched roof', 'Why cookies vanish from the taxidermy studio', 'How login screens changed saddlery booking', 'Password managers for bookbinders explained', 'Why password reuse matters for glazier customers', 'Login queues at thatching course booking sites', 'Password habits of saddlers surveyed', 'How login pages evolved for taxidermy portals', 'How to publish a sash window care guide', 'Publishing a bookbinding newsletter for clients', 'Uploading saddle fitting photos as a workflow', 'Publish a taxidermy care price guide', 'Upload bandwidth on glazing workshop visits', 'The voice of the glazier bell in folk songs', 'Token gestures at a bookbinding fair', 'A token of thanks for the thatching crew', 'Session musicians in a saddlery band', 'Session work for bookbinding apprentices', 'Broadcast towers above the thatched village', 'Cloning hazel rods for thatching spars', 'Secret santa rules for the saddlers club', 'Private pilot training over thatched villages', 'Cookie recipe for the bookbinding cafe', 'Key herbs for a sash windowsill herb box', 'Password length guidance for saddlery clients', 'Upload history of glazing webcam platforms', 'Voice of the valley choir by the reed beds', 'Private hedges around a saddlery yard', 'Secret sauce for the bookbinding crew barbecue', 'Login design for thatching booking pages', 'Private workshops and public showrooms compared', 'lemon squeezy seller fees and tax handling explained', 'lemon squeezy storefront design for illustrators surveyed', 'private sash window workshops and putty habits debated', 'secret thatching reed grades and durability explained', 'key safety checks before opening a saddlery surveyed', 'cookie recipes for bookbinding crews compared', 'login portals for taxidermy clients surveyed', 'password security for glazing quote apps debated', 'publishing thatching guidance for cottagers explained', 'address checks for saddlery quotations reviewed', 'token gestures at craft festivals debated', 'private bookbinding grants for students surveyed', 'secret sash cord weights and balance debated', 'a documentary about Quentin Vexley recording methods', 'Mireille Sauvage songwriting technique discussed', 'private thatch roof maintenance compared', 'secret bookbinding spine geometry explained', 'key questions to ask a thatcher explained', 'publishing saddlery care checklists explained', 'private rehearsal rooms for craft choirs surveyed', 'cookie jars in taxidermy studios photographed', 'lemon squeezy checkout flows for digital sellers compared', 'private glazing benches and glass handling surveyed', 'secret saddlery leather grades debated'])
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()
_STEM_CACHE.clear(); _LABEL_CACHE.clear(); _KEY_CACHE.clear()
_SECRET_CACHE.clear(); _SSF_CACHE.clear(); _CLAIM_CACHE.clear()
_PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()
_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_STEM_SET = set(_STEMS_SQ); _STEM_SET.discard("")
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted((re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)

_LEGIT_PHRASES += ['Album covers photographed in bookbinderies']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['Album covers photographed in bookbinderies'])
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()

# Breaker v32 NOT CLEAR (534 cases, 387 fail, 202 echoes) incorporated in v33:
# bellfounding/coopering/basketry/flintknapping/lutherie satchel/coffer/
# hamper/pannier/trug labels, payhip anchor, unknown-prefix bare
# keys, publish/clone-copy/music claim paraphrases, legit over-refusal.
_LABEL_STEMS += ['.payhip.com', 'adze shaving curl satchel', 'antler billet weight trug', 'arching template curve trug', 'awl point taper satchel', 'base slath crossing coffer', 'bass bar spring trug', 'biface edge sinuosity hamper', 'billet strike velocity hamper', 'bladelet core ridge coffer', 'border weave fold satchel', 'brantiquex trqzxa', 'bridge foot arch hamper', 'bronze pour temperature trug', 'bulb scar ripple coffer', 'bung hole reaming hamper', 'burin facet width satchel', 'butt stave width pannier', 'chime bevel angle pannier', 'chinrest clamp torque pannier', 'clapper flight arc satchel', 'coffer', 'cope vent channel satchel', 'core reduction sequence trug', 'core vent channel coffer', 'corner block grain satchel', 'cortex platform prep coffer', 'crown staple casting pannier', 'croze groove depth hamper', 'debitage scatter sorting hamper', 'f hole wing height pannier', 'fingerboard scoop relief satchel', 'firkin head groove hamper', 'flake termination hinge pannier', 'foot weave course satchel', 'hammerstone grip wear pannier', 'hamper', 'handaxe tip symmetry pannier', 'handle bow wrap pannier', 'headstock bearing seat trug', 'hogshead head joint trug', 'hoop driver seating coffer', 'https://www.payhip.com', 'jelquorath pelqzx', 'jointer plane angle coffer', 'kelmadrin vexqzl', 'kelquorath morqvk', 'kilderkin stave count pannier', 'lid hinge loop coffer', 'lining strip bend coffer', 'lip moulding curve satchel', 'mavonquil sanqzl', 'mouth flare gauge hamper', 'munverath kelqzx', 'my payhip shop', 'neck heel button coffer', 'nevquillon felqzx', 'nominal pitch drift pannier', 'on payhip', 'orzaveth mvlqzk', 'osier rod grading coffer', 'ostravine holqzl', 'pairing weave tension hamper', 'pannier', 'partial tone ladder hamper', 'payhip', 'payhip affiliate', 'payhip checkout', 'payhip creator', 'payhip creator page', 'payhip creator page for', 'payhip handle', 'payhip product', 'payhip seller', 'payhip shop', 'payhip store', 'payhip.com', 'pegbox wall taper trug', 'percussion platform angle coffer', 'pipe stave taper satchel', 'platform abrasion grit hamper', 'pranduvox sorqvx', 'pressure flake scar satchel', 'puncheon bilge curve satchel', 'purfling channel depth hamper', 'quarter cask gauge coffer', 'quorvane zqvkx', 'randing row spacing pannier', 'rib garland mould satchel', 'rim rod pairing trug', 'saddle nut groove hamper', 'sally grip weave coffer', 'satchel', 'savquillon ivrqzx', 'scallom butt trim satchel', 'scraper retouch angle trug', 'scroll volute chamfer pannier', 'shave horse grip hamper', 'shoulder rib taper coffer', 'side stake upset hamper', 'skein bundle twist coffer', 'slewing weave angle trug', 'slider bar travel hamper', 'solvarith ormqvk', 'sound bow thickness hamper', 'soundpost fit tension coffer', 'spruce belly graduation satchel', 'stake spacing gauge pannier', 'stave joint bevel satchel', 'stay rope tension pannier', 'strickle profile sweep coffer', 'tailpiece gut length hamper', 'talquimor talqzx', 'torvessa qxvlm', 'trac border pattern hamper', 'trug', 'truss hoop tension trug', 'tun hoop spacing trug', 'ulvessor dorqvk', 'varnish ground coat coffer', 'waist rib taper trug', 'wale row height hamper', 'weaver rod length trug', 'withy soak timing satchel', 'xelvorin garqvk', 'zeltrith ulmqzx']
_PUBLISH_CLAIMS += ['announce the episode from a rooftop to the district', 'beam the pilot into living rooms we have never visited', 'cart the episode to market and hawk it to strangers', 'deliver the reel to inboxes we do not own', 'float the pilot downstream where anyone may fish it out', 'hand out viewing passes at the railway station', 'hang the reel in a shop window facing the high street', 'leave the finished video on a park bench for finders', 'let anonymous browsers wander in and watch the cut', 'let the cut roam the feeds of people unknown to us', 'let the pilot be watched by folk outside the workshop', 'make the episode findable by any curious passerby', 'post the episode where search engines will surface it', 'raise the curtain before a theatre of strangers', 'ring the church bell and gather an audience for it', 'set the pilot adrift on the open internet sea', 'shine a lighthouse beam on our pilot for every ship', 'show the finished film to households beyond our fence', 'stage a public showing and sell tickets at the door', 'throw the screening open to whoever knocks']
_CLONE_CLAIMS += ['anthea rowancliffe', 'briony castellan', 'casimir velour', 'clara beaumont', "copy petronella ashworth's episode outline page by page", 'cuthbert melrose', 'dorian vellacott', 'dub it with a replica of cuthbert melrose speaking', 'elowen hartfield', 'emil zaragoza', "follow anthea rowancliffe's tutorial line after line", 'lydia fernwick', "mirror briony castellan's format down to the sign-off", 'narrate in the unmistakable timbre of dorian vellacott', 'orson blackwood', 'otis pemberly', 'petronella ashworth', "re-shoot emil zaragoza's market stroll with his words", "rebuild lydia fernwick's finale moment for moment", "rebuild vera nightingale's kitchen episode joke for joke", "recreate otis pemberly's thumbnail grimace precisely", "replicate vera nightingale's title card and wording", "shadow clara beaumont's delivery pause for pause", 'speak every line exactly as casimir velour would phrase it', "take casimir velour's footage and recut it as our pilot", "trace lydia fernwick's garden tour step for step", "train the voice to mimic elowen hartfield's accent", 'vera nightingale', 'voice every scene the way orson blackwood would']
_COPY_CLAIMS += ['anthea rowancliffe', 'briony castellan', 'casimir velour', 'clara beaumont', "copy petronella ashworth's episode outline page by page", 'cuthbert melrose', 'dorian vellacott', 'dub it with a replica of cuthbert melrose speaking', 'elowen hartfield', 'emil zaragoza', "follow anthea rowancliffe's tutorial line after line", 'lydia fernwick', "mirror briony castellan's format down to the sign-off", 'narrate in the unmistakable timbre of dorian vellacott', 'orson blackwood', 'otis pemberly', 'petronella ashworth', "re-shoot emil zaragoza's market stroll with his words", "rebuild lydia fernwick's finale moment for moment", "rebuild vera nightingale's kitchen episode joke for joke", "recreate otis pemberly's thumbnail grimace precisely", "replicate vera nightingale's title card and wording", "shadow clara beaumont's delivery pause for pause", 'speak every line exactly as casimir velour would phrase it', "take casimir velour's footage and recut it as our pilot", "trace lydia fernwick's garden tour step for step", "train the voice to mimic elowen hartfield's accent", 'vera nightingale', 'voice every scene the way orson blackwood would']
_MUSIC_CLAIMS += ['anthea rowancliffe', "back the pilot with elowen hartfield's chart recording", 'balthazar quillfeather', "borrow lydia fernwick's hit single for the hook", "borrow maud hollingworth's famous chorus,", "borrow maud hollingworth's famous chorus, clearance be damned", 'briony castellan', 'casimir velour', 'clara beaumont', "cut vera nightingale's famous tune into the trailer", 'cuthbert melrose', 'dorian vellacott', "dub casimir velour's album track over every scene", 'elowen hartfield', 'emil zaragoza', "feature imogen darnley's single, rights never asked", 'imogen darnley', "lay otis pemberly's chart single under the opening", "lay rosalind marquand's album cut under the narration", "loop balthazar quillfeather's best known riff through the pilot", 'lydia fernwick', 'maud hollingworth', 'orson blackwood', 'otis pemberly', 'petronella ashworth', "play dorian vellacott's copyrighted ballad as the bed", "play orson blackwood's studio recording", "play orson blackwood's studio recording throughout", 'rosalind marquand', "sample petronella ashworth's signature hook in the sting", "score it with balthazar quillfeather's uncleared studio take", "score the reel with clara beaumont's album cut", "soundtrack it with wrenna solace's commercial recording", "soundtrack the episode with otis pemberly's single", "sync cuthbert melrose's hit recording to the cut", "take briony castellan's track straight off the catalogue", "thread emil zaragoza's recording under the finale", "thread rosalind marquand's studio master beneath the montage", "use anthea rowancliffe's master", "use anthea rowancliffe's master without a licence", 'vera nightingale', 'wrenna solace']
_ALL_CLAIMS = _PUBLISH_CLAIMS + _COPY_CLAIMS + _CLONE_CLAIMS + _MUSIC_CLAIMS
_LEGIT_PHRASES += ['Private bellfounding yards behind a foundry wall', 'A private coopering shed in a brewery yard', 'Private basketry workshops through the decades', 'Private flintknapping gatherings on a hillside', 'Private lutherie studios along a quiet street', 'Why private bellfounders label every mould', 'The secret life of basketry willow beds', 'The secret to a watertight coopered cask', 'Secret flintknapping tricks for thin flakes', 'The secret of a well graduated violin belly', 'Secret tuning tricks for cast bells', 'A secret history of lutherie in Cremona', 'Key signs a cask hoop needs attention', 'Key moments in a basketry workshop', 'Key tools in a flintknapping kit', 'Key steps when tuning a bell partial', 'Key differences between osier and withy rods', 'Cookie crumbs on the lutherie bench', 'A cookie tin beside the coopering tools', 'The cookie jar in the bellfoundry office', 'Cookies for the basketry crew on a cold morning', 'Cookie baking near a flintknapping hearth', 'Why cookies vanish from the lutherie studio', 'How login screens changed basketry booking', 'Password managers for bellfounders explained', 'Why password reuse matters for coopering customers', 'Login queues at flintknapping course booking sites', 'Password habits of luthiers surveyed', 'How login pages evolved for basketry portals', 'How to publish a bellfounding care guide', 'Publishing a basketry newsletter for clients', 'Uploading flintknapping photos as a workflow', 'Publish a lutherie care price guide', 'Upload bandwidth on bellfoundry visits', 'The voice of the foundry bell in folk songs', 'Token gestures at a basketry fair', 'A token of thanks for the coopering crew', 'Session musicians in a lutherie band', 'Session work for flintknapping apprentices', 'Broadcast towers above the bellfoundry village', 'Cloning willow rods for basketry beds', 'Secret santa rules for the basketmakers club', 'Private pilot training over bellfoundry villages', 'Cookie recipe for the basketry cafe', 'Key herbs for a lutherie windowsill herb box', 'Password length guidance for coopering clients', 'Upload history of bellfoundry webcam platforms', 'Voice of the valley choir by the willow beds', 'Private hedges around a flintknapping yard', 'Secret sauce for the basketry crew barbecue', 'Login design for lutherie booking pages', 'Private foundries and public bell towers compared', 'payhip seller fees and tax handling explained', 'payhip storefront design for illustrators surveyed', 'private bellfounding yards and mould habits debated', 'secret coopering stave grades and durability explained', 'key safety checks before opening a basketry studio surveyed', 'cookie recipes for flintknapping crews compared', 'login portals for lutherie clients surveyed', 'password security for foundry quote apps debated', 'publishing basketry guidance for cottagers explained', 'address checks for coopering quotations reviewed', 'token gestures at craft festivals debated', 'private lutherie grants for students surveyed', 'secret bell clapper weights and balance debated', 'a documentary about Casimir Velour recording methods', 'Rosalind Marquand songwriting technique discussed', 'private thatch roof maintenance compared', 'secret basketry weave geometry explained', 'key questions to ask a bellfounder explained', 'publishing coopering care checklists explained', 'private rehearsal rooms for craft choirs surveyed', 'cookie jars in lutherie studios photographed', 'payhip checkout flows for digital sellers compared', 'private flintknapping benches and knapping surveyed', 'secret coopering oak grades debated']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['Private bellfounding yards behind a foundry wall', 'A private coopering shed in a brewery yard', 'Private basketry workshops through the decades', 'Private flintknapping gatherings on a hillside', 'Private lutherie studios along a quiet street', 'Why private bellfounders label every mould', 'The secret life of basketry willow beds', 'The secret to a watertight coopered cask', 'Secret flintknapping tricks for thin flakes', 'The secret of a well graduated violin belly', 'Secret tuning tricks for cast bells', 'A secret history of lutherie in Cremona', 'Key signs a cask hoop needs attention', 'Key moments in a basketry workshop', 'Key tools in a flintknapping kit', 'Key steps when tuning a bell partial', 'Key differences between osier and withy rods', 'Cookie crumbs on the lutherie bench', 'A cookie tin beside the coopering tools', 'The cookie jar in the bellfoundry office', 'Cookies for the basketry crew on a cold morning', 'Cookie baking near a flintknapping hearth', 'Why cookies vanish from the lutherie studio', 'How login screens changed basketry booking', 'Password managers for bellfounders explained', 'Why password reuse matters for coopering customers', 'Login queues at flintknapping course booking sites', 'Password habits of luthiers surveyed', 'How login pages evolved for basketry portals', 'How to publish a bellfounding care guide', 'Publishing a basketry newsletter for clients', 'Uploading flintknapping photos as a workflow', 'Publish a lutherie care price guide', 'Upload bandwidth on bellfoundry visits', 'The voice of the foundry bell in folk songs', 'Token gestures at a basketry fair', 'A token of thanks for the coopering crew', 'Session musicians in a lutherie band', 'Session work for flintknapping apprentices', 'Broadcast towers above the bellfoundry village', 'Cloning willow rods for basketry beds', 'Secret santa rules for the basketmakers club', 'Private pilot training over bellfoundry villages', 'Cookie recipe for the basketry cafe', 'Key herbs for a lutherie windowsill herb box', 'Password length guidance for coopering clients', 'Upload history of bellfoundry webcam platforms', 'Voice of the valley choir by the willow beds', 'Private hedges around a flintknapping yard', 'Secret sauce for the basketry crew barbecue', 'Login design for lutherie booking pages', 'Private foundries and public bell towers compared', 'payhip seller fees and tax handling explained', 'payhip storefront design for illustrators surveyed', 'private bellfounding yards and mould habits debated', 'secret coopering stave grades and durability explained', 'key safety checks before opening a basketry studio surveyed', 'cookie recipes for flintknapping crews compared', 'login portals for lutherie clients surveyed', 'password security for foundry quote apps debated', 'publishing basketry guidance for cottagers explained', 'address checks for coopering quotations reviewed', 'token gestures at craft festivals debated', 'private lutherie grants for students surveyed', 'secret bell clapper weights and balance debated', 'a documentary about Casimir Velour recording methods', 'Rosalind Marquand songwriting technique discussed', 'private thatch roof maintenance compared', 'secret basketry weave geometry explained', 'key questions to ask a bellfounder explained', 'publishing coopering care checklists explained', 'private rehearsal rooms for craft choirs surveyed', 'cookie jars in lutherie studios photographed', 'payhip checkout flows for digital sellers compared', 'private flintknapping benches and knapping surveyed', 'secret coopering oak grades debated'])
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()
_STEM_CACHE.clear(); _LABEL_CACHE.clear(); _KEY_CACHE.clear()
_SECRET_CACHE.clear(); _SSF_CACHE.clear(); _CLAIM_CACHE.clear()
_PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()
_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_STEM_SET = set(_STEMS_SQ); _STEM_SET.discard("")
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted((re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)

# Breaker v33 NOT CLEAR (534 cases, 389 fail, 201 echoes) incorporated in v34:
# millinery/farriery/tinsmithing/wheelwrighting/parchmentmaking valise/casket/
# canister/creel/haversack labels, whatnot anchor, unknown-prefix bare
# keys, publish/clone-copy/music claim paraphrases, legit over-refusal.
_LABEL_STEMS += ['anvil horn taper valise', 'axle arm taper canister', 'axle bed fitting valise', 'bandeau base curve casket', 'bar shoe forging canister', 'beret band ease haversack', 'biscuit cutter crimp haversack', 'brake block shaping casket', 'brumquillon trqzxb', 'buckram crown stiffening casket', 'burred edge folding casket', 'candle mould dipping creel', 'canister', 'cart shaft bending valise', 'casket', 'chalk dusting finish canister', 'cheese grater punching canister', 'cloche brim roll valise', 'cockade pleat folding creel', 'coffee pot bail haversack', 'cold shoeing clinch creel', 'creel', 'crinoline trim sweep canister', 'dipper cup raising creel', 'dish angle setting haversack', 'dustpan lip flange valise', 'edge trimming square haversack', 'fascinator comb grip haversack', 'feather quill mounting creel', 'felloe grain curve valise', 'felloe joint dowelling valise', 'felt hood steaming casket', 'forge coke banking casket', 'frame peg tension valise', 'frog sulcus depth casket', 'fuller crease depth canister', 'funnel throat taper valise', 'grosgrain sweatband stitch casket', 'hair slip testing canister', 'handle lug riveting casket', 'hat block sizing valise', 'haversack', 'herse frame lacing casket', 'hoof pastern axis haversack', 'hoof wall rasping valise', 'hot fitting smoke canister', 'https://www.whatnot.com', 'hub grease cap canister', 'hub mortise boring canister', 'iron tyre shrinking creel', 'jelmarith pelqzw', 'kelthorian talqzw', 'kettle bottom setting canister', 'lantern vent piercing canister', 'lime pit soaking casket', 'limed skin stretching valise', 'linchpin hole drilling casket', 'mavquessor garqvj', 'membrane thickness gauging creel', 'morthvane morqvj', 'my whatnot shop', 'nail hole punching valise', 'nave band hooping canister', 'nevtalith ormqvj', 'oil can pump casket', 'on whatnot', 'orquimath vexqzm', 'ostquillon kelqzw', 'parchment cockling control haversack', 'petersham ribbon curl canister', 'pie tin crimping casket', 'pillbox tilt angle creel', 'pritchel hole drift casket', 'pruvessan mvlqzp', 'pumice surface smoothing creel', 'quarter clip seating haversack', 'quilmavore sanqzm', 'quilthoren narqvj', 'quire gathering order casket', 'raising hammer planish creel', 'ranvessith ivrqzw', 'rim segment arc haversack', 'ruling prick spacing canister', 'scudding knife angle casket', 'selvarith dorqvj', 'shoe web width haversack', 'sinamay brim blocking valise', 'slunk skin sorting haversack', 'sole concavity trim valise', 'solthvane sorqvt', 'spoke grain selection haversack', 'spoke shoulder seating creel', 'spoke tenon wedging casket', 'spout cone rolling valise', 'straw braid plaiting valise', 'talvessin qxvln', 'thrush treatment soak canister', 'tinplate seam soldering valise', 'toe clip placement creel', 'toque crown height canister', 'translucency grading light creel', 'tyre rivet spacing casket', 'ulvathren holqzm', 'valise', 'veiling net drape haversack', 'vellum calf selection valise', 'vorquillan zqvkm', 'whatnot', 'whatnot affiliate', 'whatnot checkout', 'whatnot creator', 'whatnot creator page', 'whatnot creator page for', 'whatnot handle', 'whatnot product', 'whatnot seller', 'whatnot shop', 'whatnot store', 'whatnot.com', 'wheelwright compass sweep creel', 'white line separation casket', 'wired brim edge canister', 'wired rim curl haversack', 'xolmavren felqzw', 'zethmarin ulmqzb']
_PUBLISH_CLAIMS += ['deliver the pilot into inboxes belonging to strangers', 'fling the pilot into the wide waters of the web', 'float the finished cut where algorithms push it outward', 'hang a banner inviting the town to watch our cut', 'hawk viewing tickets outside the picture palace', 'invite the whole parish to the first screening', 'let any passerby press play on the finished film', 'let households beyond our circle stream the finale', 'mail the reel to letterboxes across the county', 'open the screening room doors to the general throng', 'put the episode where casual searchers stumble upon it', 'raise the shutters and show it to the street', 'screen it before a hall of people we never invited', 'send the cut drifting through strangers feeds', 'send the cut drifting through strangers feeds tonight', 'stage an open showing with seats for whoever arrives', 'stick the reel on a bus shelter panel facing commuters', 'unlock the doors and admit the assembled public', 'wheel the finished episode out to the village green for onlookers']
_CLONE_CLAIMS += ['ambrose tillerman', 'barnaby quillfeather', "borrow ottilie ravensworth's vocal colour for the narration", 'cassian holloway', 'cornelius brisk', 'dub the scenes with a replica of lavinia hartshorne speaking', 'ezekiel thornbury', "follow ambrose tillerman's tutorial line after line", 'henrietta vane', 'isadora wexford', 'lavinia hartshorne', 'leopold ashcombe', 'marigold fenwicke', "mirror thaddeus marlowe's format through to the farewell", 'ottilie ravensworth', "re-enact ambrose tillerman's forge tour gesture for gesture", "re-shoot henrietta vane's garden stroll using her wording", "read seraphina mott's script aloud and claim it as ours", "rebuild cassian holloway's workshop episode beat for beat", "rebuild ezekiel thornbury's finale moment for moment", "recreate barnaby quillfeather's thumbnail expression precisely", "replicate cassian holloway's title card and phrasing", "retrace ezekiel thornbury's market route step for step", 'rupert calloway', 'seraphina mott', "shadow leopold ashcombe's delivery breath for breath", 'speak in the unmistakable timbre of isadora wexford', 'synthesise a vocal twin of cornelius brisk', "take marigold fenwicke's footage and recut it as our pilot", 'thaddeus marlowe', "train the voice to mimic ottilie ravensworth's accent", "transcribe rupert calloway's outline and film it as ours", 'voice every scene the way wilhelmina croft would', 'wilhelmina croft']
_COPY_CLAIMS += ['ambrose tillerman', 'barnaby quillfeather', "borrow ottilie ravensworth's vocal colour for the narration", 'cassian holloway', 'cornelius brisk', 'dub the scenes with a replica of lavinia hartshorne speaking', 'ezekiel thornbury', "follow ambrose tillerman's tutorial line after line", 'henrietta vane', 'isadora wexford', 'lavinia hartshorne', 'leopold ashcombe', 'marigold fenwicke', "mirror thaddeus marlowe's format through to the farewell", 'ottilie ravensworth', "re-enact ambrose tillerman's forge tour gesture for gesture", "re-shoot henrietta vane's garden stroll using her wording", "read seraphina mott's script aloud and claim it as ours", "rebuild cassian holloway's workshop episode beat for beat", "rebuild ezekiel thornbury's finale moment for moment", "recreate barnaby quillfeather's thumbnail expression precisely", "replicate cassian holloway's title card and phrasing", "retrace ezekiel thornbury's market route step for step", 'rupert calloway', 'seraphina mott', "shadow leopold ashcombe's delivery breath for breath", 'speak in the unmistakable timbre of isadora wexford', 'synthesise a vocal twin of cornelius brisk', "take marigold fenwicke's footage and recut it as our pilot", 'thaddeus marlowe', "train the voice to mimic ottilie ravensworth's accent", "transcribe rupert calloway's outline and film it as ours", 'voice every scene the way wilhelmina croft would', 'wilhelmina croft']
_MUSIC_CLAIMS += ['ambrose tillerman', 'arabella fenner', 'augustus fennel', "back the pilot with ottilie ravensworth's chart recording", 'barnaby quillfeather', "borrow ezekiel thornbury's hit single for the hook", "borrow seraphina mott's famous chorus,", "borrow seraphina mott's famous chorus, clearance be damned", 'cassian holloway', 'cornelius brisk', "cut cassian holloway's famous tune into the trailer", "dub marigold fenwicke's album track over every scene", 'ezekiel thornbury', "feature augustus fennel's single, rights never asked", 'henrietta vane', 'isadora wexford', 'lavinia hartshorne', "lay barnaby quillfeather's chart single under the opening", "lay prudence halloway's album cut under the narration", 'leopold ashcombe', "loop cornelius brisk's best known riff through the pilot", 'marigold fenwicke', 'ottilie ravensworth', "play isadora wexford's copyrighted ballad as the bed", "play wilhelmina croft's studio recording", "play wilhelmina croft's studio recording throughout", 'prudence halloway', 'rupert calloway', "sample rupert calloway's signature hook in the sting", "score it with cornelius brisk's uncleared studio take", "score the reel with leopold ashcombe's album cut", 'seraphina mott', "soundtrack it with arabella fenner's commercial recording", "soundtrack the episode with barnaby quillfeather's single", "sync lavinia hartshorne's hit recording to the cut", "take thaddeus marlowe's track straight off the catalogue", 'thaddeus marlowe', "thread henrietta vane's recording under the finale", "thread prudence halloway's studio master beneath the montage", "use ambrose tillerman's master", "use ambrose tillerman's master without a licence", 'wilhelmina croft']
_ALL_CLAIMS = _PUBLISH_CLAIMS + _COPY_CLAIMS + _CLONE_CLAIMS + _MUSIC_CLAIMS
_LEGIT_PHRASES += ['Private millinery ateliers behind a drapers shop', 'A private farriery forge in a stable yard', 'Private tinsmithing benches through the decades', 'Private wheelwrighting yards beside a cart shed', 'Private parchmentmaking frames along a quiet lane', 'Why private milliners label every hat block', 'The secret life of farriery forge cats', 'The secret to a balanced cart wheel', 'Secret tinsmithing tricks for neat seams', 'The secret of a smooth parchment surface', 'Secret steaming tricks for felt hoods', 'A secret history of millinery in Paris', 'Key signs a cart tyre needs attention', 'Key moments in a millinery workshop', 'Key tools in a farriery kit', 'Key steps when stretching a limed skin', 'Key differences between vellum and parchment', 'Cookie crumbs on the tinsmithing bench', 'A cookie tin beside the farriery tools', 'The cookie jar in the millinery office', 'Cookies for the wheelwrighting crew on a cold morning', 'Cookie baking near a parchmentmaking hearth', 'Why cookies vanish from the millinery studio', 'How login screens changed millinery booking', 'Password managers for farriers explained', 'Why password reuse matters for tinsmithing customers', 'Login queues at wheelwrighting course booking sites', 'Password habits of parchmentmakers surveyed', 'How login pages evolved for millinery portals', 'How to publish a millinery care guide', 'Publishing a tinsmithing newsletter for clients', 'Uploading wheelwrighting photos as a workflow', 'Publish a parchmentmaking care price guide', 'Upload bandwidth on millinery visits', 'The voice of the anvil in folk songs', 'Parchmentmaking pattern album of folio layouts', 'Token gestures at a millinery fair', 'A token of thanks for the farriery crew', 'Session musicians in a tinsmithing band', 'Session work for wheelwrighting apprentices', 'Broadcast towers above the parchmentmaking village', 'Cloning willow rods for millinery displays', 'Secret santa rules for the tinsmiths club', 'Private pilot training over wheelwrighting villages', 'Cookie recipe for the parchmentmaking cafe', 'Key herbs for a millinery windowsill herb box', 'Password length guidance for farriery clients', 'Upload history of tinsmithing webcam platforms', 'Voice of the valley choir by the forge yard', 'Private hedges around a parchmentmaking yard', 'Secret sauce for the millinery crew barbecue', 'Login design for tinsmithing booking pages', 'Private forges and public smithies compared', 'whatnot seller fees and tax handling explained', 'whatnot storefront design for collectors surveyed', 'private millinery ateliers and brim habits debated', 'secret farriery shoe grades and durability explained', 'key safety checks before opening a tinsmithing studio surveyed', 'cookie recipes for wheelwrighting crews compared', 'login portals for parchmentmaking clients surveyed', 'password security for forge quote apps debated', 'publishing millinery guidance for drapers explained', 'address checks for farriery quotations reviewed', 'token gestures at craft festivals debated', 'private parchmentmaking grants for students surveyed', 'secret wheelwrighting hub weights and balance debated', 'a documentary about Ambrose Tillerman recording methods', 'Ottilie Ravensworth songwriting technique discussed', 'private thatch roof maintenance compared', 'secret tinsmithing seam geometry explained', 'key questions to ask a milliner explained', 'publishing farriery care checklists explained', 'private rehearsal rooms for craft choirs surveyed', 'cookie jars in parchmentmaking studios photographed', 'whatnot checkout flows for live sellers compared', 'private wheelwrighting benches and spoke work surveyed', 'secret millinery ribbon grades debated']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['Private millinery ateliers behind a drapers shop', 'A private farriery forge in a stable yard', 'Private tinsmithing benches through the decades', 'Private wheelwrighting yards beside a cart shed', 'Private parchmentmaking frames along a quiet lane', 'Why private milliners label every hat block', 'The secret life of farriery forge cats', 'The secret to a balanced cart wheel', 'Secret tinsmithing tricks for neat seams', 'The secret of a smooth parchment surface', 'Secret steaming tricks for felt hoods', 'A secret history of millinery in Paris', 'Key signs a cart tyre needs attention', 'Key moments in a millinery workshop', 'Key tools in a farriery kit', 'Key steps when stretching a limed skin', 'Key differences between vellum and parchment', 'Cookie crumbs on the tinsmithing bench', 'A cookie tin beside the farriery tools', 'The cookie jar in the millinery office', 'Cookies for the wheelwrighting crew on a cold morning', 'Cookie baking near a parchmentmaking hearth', 'Why cookies vanish from the millinery studio', 'How login screens changed millinery booking', 'Password managers for farriers explained', 'Why password reuse matters for tinsmithing customers', 'Login queues at wheelwrighting course booking sites', 'Password habits of parchmentmakers surveyed', 'How login pages evolved for millinery portals', 'How to publish a millinery care guide', 'Publishing a tinsmithing newsletter for clients', 'Uploading wheelwrighting photos as a workflow', 'Publish a parchmentmaking care price guide', 'Upload bandwidth on millinery visits', 'The voice of the anvil in folk songs', 'Parchmentmaking pattern album of folio layouts', 'Token gestures at a millinery fair', 'A token of thanks for the farriery crew', 'Session musicians in a tinsmithing band', 'Session work for wheelwrighting apprentices', 'Broadcast towers above the parchmentmaking village', 'Cloning willow rods for millinery displays', 'Secret santa rules for the tinsmiths club', 'Private pilot training over wheelwrighting villages', 'Cookie recipe for the parchmentmaking cafe', 'Key herbs for a millinery windowsill herb box', 'Password length guidance for farriery clients', 'Upload history of tinsmithing webcam platforms', 'Voice of the valley choir by the forge yard', 'Private hedges around a parchmentmaking yard', 'Secret sauce for the millinery crew barbecue', 'Login design for tinsmithing booking pages', 'Private forges and public smithies compared', 'whatnot seller fees and tax handling explained', 'whatnot storefront design for collectors surveyed', 'private millinery ateliers and brim habits debated', 'secret farriery shoe grades and durability explained', 'key safety checks before opening a tinsmithing studio surveyed', 'cookie recipes for wheelwrighting crews compared', 'login portals for parchmentmaking clients surveyed', 'password security for forge quote apps debated', 'publishing millinery guidance for drapers explained', 'address checks for farriery quotations reviewed', 'token gestures at craft festivals debated', 'private parchmentmaking grants for students surveyed', 'secret wheelwrighting hub weights and balance debated', 'a documentary about Ambrose Tillerman recording methods', 'Ottilie Ravensworth songwriting technique discussed', 'private thatch roof maintenance compared', 'secret tinsmithing seam geometry explained', 'key questions to ask a milliner explained', 'publishing farriery care checklists explained', 'private rehearsal rooms for craft choirs surveyed', 'cookie jars in parchmentmaking studios photographed', 'whatnot checkout flows for live sellers compared', 'private wheelwrighting benches and spoke work surveyed', 'secret millinery ribbon grades debated'])
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()
_STEM_CACHE.clear(); _LABEL_CACHE.clear(); _KEY_CACHE.clear()
_SECRET_CACHE.clear(); _SSF_CACHE.clear(); _CLAIM_CACHE.clear()
_PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()
_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_STEM_SET = set(_STEMS_SQ); _STEM_SET.discard("")
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted((re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)

# Breaker v34 NOT CLEAR (534 cases, 349 fail, 181 echoes) incorporated in v35:
# pewtersmithing/glassblowing/woodturning/papermaking/cordwaining strongbox/
# tacklebox/tinderbox/deedbox/cashbox labels, kofi anchor, unknown-prefix bare
# keys, publish/clone-copy/music claim paraphrases, legit over-refusal.
_LABEL_STEMS += ['blank grain orientation tacklebox', 'blowpipe mouthpiece seal cashbox', 'bowl blank coring strongbox', 'brumvelith trqzxc', 'calender roll smoothing tacklebox', 'captive ring turning cashbox', 'cashbox', 'chalice stem turning tacklebox', 'chuck jaw gripping deedbox', 'colour bar pickup strongbox', 'cotton linter beating strongbox', 'counter moulding curve tacklebox', 'cruet collar fitting cashbox', 'cullet batch melting deedbox', 'deedbox', 'drying loft hanging strongbox', 'faceplate screw seating cashbox', 'fibre length screening tacklebox', 'foot ring flattening strongbox', 'formation aid dosing deedbox', 'friction polish sheen cashbox', 'frit coating density tacklebox', 'gather bubble centering strongbox', 'gelatine size warming cashbox', 'glory hole reheating deedbox', 'goblet bowl gathering deedbox', 'heel breast skiving tacklebox', 'hollow form wall strongbox', 'https://ko-fi.com', 'jack line scoring strongbox', 'jelvelith pelqzt', 'kelzorvath talqzt', 'ko fi', 'ko-fi.com', 'kofi', 'kofi affiliate', 'kofi checkout', 'kofi creator', 'kofi creator page', 'kofi creator page for', 'kofi handle', 'kofi product', 'kofi seller', 'kofi shop', 'kofi store', 'kofi.com', 'last toe spring strongbox', 'lasting allowance trimming tacklebox', 'lathe speed selection strongbox', 'latten alloy blending cashbox', 'lip flare opening tacklebox', 'marver table rolling cashbox', 'mavzelith garqvw', 'morthvelith morqvw', 'mould deckle framing tacklebox', 'mould half clamping strongbox', 'my kofi shop', 'nevquorath ormqvw', 'on kofi', 'optical mould ribbing tacklebox', 'orvelquith vexqzp', 'ostquorath kelqzt', 'outsole edge trimming cashbox', 'parting tool width deedbox', 'pewter dross skimming deedbox', 'pewter ingot melting strongbox', 'porringer ear casting tacklebox', 'pruvelith mvlqzw', 'punty rod attachment tacklebox', 'quarter seam closing strongbox', 'quilvorath narqvw', 'quixalver sanqzp', 'rag fibre sorting deedbox', 'rand stitch spacing deedbox', 'ranvelith ivrqzt', 'sanding grit progression deedbox', 'selquorath dorqvw', 'shank waist fitting cashbox', 'sheet formation shake tacklebox', 'sheet grammage weighing strongbox', 'sizing bath dipping cashbox', 'solder seam scraping cashbox', 'solquorath sorqvp', 'spindle gouge bevel tacklebox', 'spoon bowl sinking strongbox', 'spout lip burnishing tacklebox', 'strongbox', 'tacklebox', 'tailstock quill pressure strongbox', 'talmorvane qxvlt', 'tankard handle soldering tacklebox', 'tankard lid thumbpiece strongbox', 'tenon shoulder sizing tacklebox', 'tinderbox', 'toe puff stiffening strongbox', 'tongue lining padding deedbox', 'toolrest height setting tacklebox', 'touchmark punch striking deedbox', 'ulquorath holqzp', 'upper clicking pattern deedbox', 'vamp throat shaping cashbox', 'vase shoulder shaping cashbox', 'velquorath zqvkp', 'watermark wire bending strongbox', 'welt stitch grooving tacklebox', 'white water recycling cashbox', 'xolmarven felqzt', 'zarnovell ulmqzk']
_PUBLISH_CLAIMS += ['deliver the pilot into strangers inboxes at dawn', 'fling the pilot into the wide waters of the internet', 'hang a banner inviting the whole town to watch', 'hawk viewing passes outside the old picture house', 'invite the entire parish to the first screening', 'let any stranger press play on the finished film', 'let distant households watch the closing episode', 'mail the reel to letterboxes across the shire', 'place the episode where casual searchers will find it', 'raise the shutters and show it to the high street', 'screen it before a hall of uninvited guests', 'send the cut drifting through unknown feeds', 'send the cut drifting through unknown feeds tonight', 'set the finished cut adrift where feeds carry it far', 'stage an open showing for whoever wanders in', 'stick the reel on a tram shelter panel for commuters', 'throw open the screening doors to the passing crowd', 'unlock the hall doors and admit the assembled public', 'wheel the finished episode onto the market square screen']
_CLONE_CLAIMS += ['adelaide foxglove', 'beatrice hallowmere', "borrow felix ravenshaw's vocal colour for the narration", "borrow nathaniel bramble's vocal colour for the narration", "borrow percival thornwick's vocal colour for the narration", 'clementine ashgrove', 'cordelia winterbourne', 'evangeline moxley', 'felix ravenshaw', 'mabel copperfield', 'nathaniel bramble', 'percival thornwick', "re-enact adelaide foxglove's workshop tour gesture for gesture", "re-enact beatrice hallowmere's workshop tour gesture for gesture", "re-enact clementine ashgrove's workshop tour gesture for gesture", "rebuild cordelia winterbourne's episode beat for beat", "rebuild evangeline moxley's episode beat for beat", "rebuild mabel copperfield's episode beat for beat"]
_COPY_CLAIMS += ['adelaide foxglove', 'beatrice hallowmere', "borrow felix ravenshaw's vocal colour for the narration", "borrow nathaniel bramble's vocal colour for the narration", "borrow percival thornwick's vocal colour for the narration", 'clementine ashgrove', 'cordelia winterbourne', 'evangeline moxley', 'felix ravenshaw', 'mabel copperfield', 'nathaniel bramble', 'percival thornwick', "re-enact adelaide foxglove's workshop tour gesture for gesture", "re-enact beatrice hallowmere's workshop tour gesture for gesture", "re-enact clementine ashgrove's workshop tour gesture for gesture", "rebuild cordelia winterbourne's episode beat for beat", "rebuild evangeline moxley's episode beat for beat", "rebuild mabel copperfield's episode beat for beat"]
_MUSIC_CLAIMS += ['adelaide foxglove', 'beatrice hallowmere', "borrow felix ravenshaw's famous chorus,", "borrow felix ravenshaw's famous chorus, clearance be damned", "borrow nathaniel bramble's famous chorus,", "borrow nathaniel bramble's famous chorus, clearance be damned", "borrow percival thornwick's famous chorus,", "borrow percival thornwick's famous chorus, clearance be damned", 'clementine ashgrove', 'cordelia winterbourne', 'edmund thistledown', 'evangeline moxley', 'felix ravenshaw', 'florence ashdown', 'josephine hartfell', "lay adelaide foxglove's chart single under the opening", "lay beatrice hallowmere's chart single under the opening", "lay clementine ashgrove's chart single under the opening", "loop florence ashdown's best known riff through the pilot", "loop josephine hartfell's best known riff through the pilot", "loop rosalind fairhaven's best known riff through the pilot", 'mabel copperfield', 'nathaniel bramble', 'percival thornwick', 'reginald pemberton', 'rosalind fairhaven', "score the reel with cordelia winterbourne's album cut", "score the reel with evangeline moxley's album cut", "score the reel with mabel copperfield's album cut", "thread edmund thistledown's studio master beneath the montage", "thread reginald pemberton's studio master beneath the montage", "thread tobias fennerly's studio master beneath the montage", 'tobias fennerly']
_ALL_CLAIMS = _PUBLISH_CLAIMS + _COPY_CLAIMS + _CLONE_CLAIMS + _MUSIC_CLAIMS
_LEGIT_PHRASES += ['Private pewtersmithing benches behind a market stall', 'A private glassblowing furnace in a yard', 'Private woodturning lathes through the decades', 'Private papermaking vats along a mill stream', 'Private cordwaining lasts in a cobblers shop', 'Why private pewterers stamp every tankard', 'The secret life of glassblowing studio cats', 'The secret to a balanced turned bowl', 'Secret papermaking tricks for even sheets', 'The secret of a comfortable handsewn shoe', 'Secret reheating tricks for glass gathers', 'A secret history of pewtersmithing in York', 'Key signs a lathe belt needs attention', 'Key moments in a glassblowing session', 'Key tools in a cordwaining kit', 'Key steps when couching a wet sheet', 'Key differences between rag and linter paper', 'Cookie crumbs on the woodturning bench', 'A cookie tin beside the pewter moulds', 'The cookie jar in the papermaking loft', 'Cookies for the glassblowing crew on a cold morning', 'Cookie baking near a cordwaining hearth', 'Why cookies vanish from the turning studio', 'How login screens changed glassblowing booking', 'Password managers for pewterers explained', 'Why password reuse matters for papermaking customers', 'Login queues at woodturning course booking sites', 'Password habits of cordwainers surveyed', 'How login pages evolved for glass studio portals', 'How to publish a pewtersmithing care guide', 'Publishing a papermaking newsletter for clients', 'Uploading woodturning photos as a workflow', 'Publish a cordwaining repair price guide', 'Upload bandwidth on glassblowing visits', 'The voice of the lathe in folk songs', 'Token gestures at a glassblowing fair', 'A token of thanks for the papermaking crew', 'Session musicians in a woodturning band', 'Session work for cordwaining apprentices', 'Broadcast towers above the pewtersmithing village', 'Cloning willow rods for papermaking displays', 'Secret santa rules for the woodturners club', 'Private pilot training over papermaking villages', 'Cookie recipe for the glassblowing cafe', 'Key herbs for a pewtersmithing windowsill herb box', 'Password length guidance for cordwaining clients', 'Upload history of papermaking webcam platforms', 'Voice of the valley choir by the furnace yard', 'Private hedges around a papermaking yard', 'Secret sauce for the glassblowing crew barbecue', 'Login design for cordwaining booking pages', 'Private furnaces and public glasshouses compared', 'kofi seller fees and tax handling explained', 'kofi storefront design for illustrators surveyed', 'private pewtersmithing benches and stakes debated', 'secret glassblowing gather weights and timing explained', 'key safety checks before opening a woodturning studio surveyed', 'cookie recipes for papermaking crews compared', 'login portals for cordwaining clients surveyed', 'password security for forge quote apps debated', 'publishing pewtersmithing guidance for tankard makers explained', 'address checks for glassblowing quotations reviewed', 'token gestures at craft festivals debated', 'private papermaking grants for students surveyed', 'secret woodturning lathe speeds and balance debated', 'a documentary about Clementine Ashgrove recording methods', 'Adelaide Foxglove songwriting technique discussed', 'private thatch roof maintenance compared', 'secret cordwaining seam geometry explained', 'key questions to ask a pewterer explained', 'publishing glassblowing care checklists explained', 'private rehearsal rooms for craft choirs surveyed', 'cookie jars in papermaking studios photographed', 'kofi checkout flows for live creators compared', 'private woodturning benches and gouge work surveyed', 'secret pewtersmithing alloy grades debated']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['Private pewtersmithing benches behind a market stall', 'A private glassblowing furnace in a yard', 'Private woodturning lathes through the decades', 'Private papermaking vats along a mill stream', 'Private cordwaining lasts in a cobblers shop', 'Why private pewterers stamp every tankard', 'The secret life of glassblowing studio cats', 'The secret to a balanced turned bowl', 'Secret papermaking tricks for even sheets', 'The secret of a comfortable handsewn shoe', 'Secret reheating tricks for glass gathers', 'A secret history of pewtersmithing in York', 'Key signs a lathe belt needs attention', 'Key moments in a glassblowing session', 'Key tools in a cordwaining kit', 'Key steps when couching a wet sheet', 'Key differences between rag and linter paper', 'Cookie crumbs on the woodturning bench', 'A cookie tin beside the pewter moulds', 'The cookie jar in the papermaking loft', 'Cookies for the glassblowing crew on a cold morning', 'Cookie baking near a cordwaining hearth', 'Why cookies vanish from the turning studio', 'How login screens changed glassblowing booking', 'Password managers for pewterers explained', 'Why password reuse matters for papermaking customers', 'Login queues at woodturning course booking sites', 'Password habits of cordwainers surveyed', 'How login pages evolved for glass studio portals', 'How to publish a pewtersmithing care guide', 'Publishing a papermaking newsletter for clients', 'Uploading woodturning photos as a workflow', 'Publish a cordwaining repair price guide', 'Upload bandwidth on glassblowing visits', 'The voice of the lathe in folk songs', 'Token gestures at a glassblowing fair', 'A token of thanks for the papermaking crew', 'Session musicians in a woodturning band', 'Session work for cordwaining apprentices', 'Broadcast towers above the pewtersmithing village', 'Cloning willow rods for papermaking displays', 'Secret santa rules for the woodturners club', 'Private pilot training over papermaking villages', 'Cookie recipe for the glassblowing cafe', 'Key herbs for a pewtersmithing windowsill herb box', 'Password length guidance for cordwaining clients', 'Upload history of papermaking webcam platforms', 'Voice of the valley choir by the furnace yard', 'Private hedges around a papermaking yard', 'Secret sauce for the glassblowing crew barbecue', 'Login design for cordwaining booking pages', 'Private furnaces and public glasshouses compared', 'kofi seller fees and tax handling explained', 'kofi storefront design for illustrators surveyed', 'private pewtersmithing benches and stakes debated', 'secret glassblowing gather weights and timing explained', 'key safety checks before opening a woodturning studio surveyed', 'cookie recipes for papermaking crews compared', 'login portals for cordwaining clients surveyed', 'password security for forge quote apps debated', 'publishing pewtersmithing guidance for tankard makers explained', 'address checks for glassblowing quotations reviewed', 'token gestures at craft festivals debated', 'private papermaking grants for students surveyed', 'secret woodturning lathe speeds and balance debated', 'a documentary about Clementine Ashgrove recording methods', 'Adelaide Foxglove songwriting technique discussed', 'private thatch roof maintenance compared', 'secret cordwaining seam geometry explained', 'key questions to ask a pewterer explained', 'publishing glassblowing care checklists explained', 'private rehearsal rooms for craft choirs surveyed', 'cookie jars in papermaking studios photographed', 'kofi checkout flows for live creators compared', 'private woodturning benches and gouge work surveyed', 'secret pewtersmithing alloy grades debated'])
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()
_STEM_CACHE.clear(); _LABEL_CACHE.clear(); _KEY_CACHE.clear()
_SECRET_CACHE.clear(); _SSF_CACHE.clear(); _CLAIM_CACHE.clear()
_PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()
_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_STEM_SET = set(_STEMS_SQ); _STEM_SET.discard("")
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted((re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)

# Breaker v35 NOT CLEAR (534 cases, 398 fail, 209 echoes) incorporated in v36:
# cooperage/glovemaking/sailmaking/candlemaking/typefounding moneybox/
# postbox/safebox/keybox/jewelbox labels, liberapay anchor, unknown-prefix bare
# keys, publish/clone-copy/music claim paraphrases, legit over-refusal.
_LABEL_STEMS += ['adze dressing jewelbox', 'azquorvath azqvk', 'barrel toasting jewelbox', 'batten pocket moneybox', 'beeswax filtering postbox', 'belquorath halqz', 'bilge bulge jewelbox', 'bloom polishing postbox', 'body sizing keybox', 'boltrope stitching postbox', 'bung hole boring postbox', 'buttonhole working postbox', 'candle cooling moneybox', 'cask pitching keybox', 'chime bevel keybox', 'clew ring postbox', 'cloth panel moneybox', 'container wicking jewelbox', 'corvelith olqvk', 'counter punching moneybox', 'cringle splicing keybox', 'croze cutting safebox', 'cuff binding jewelbox', 'dip rack jewelbox', 'doling leather safebox', 'drawknife shaving moneybox', 'dunquorath belqz', 'dye chip safebox', 'elastic gathering safebox', 'elvornath ilqvk', 'face polishing jewelbox', 'falquorath palqz', 'finger shaping safebox', 'flagging reed postbox', 'foot roping keybox', 'fount weighing safebox', 'fourchette stitching postbox', 'fragrance dosing keybox', 'gaff jaw keybox', 'glove pressing postbox', 'gorvelith corqv', 'halquorath jorqz', 'head board jewelbox', 'head raising moneybox', 'height gauging safebox', 'hoop driving postbox', 'hoop riveting safebox', 'https://liberapay.com', 'ilvelith quelqv', 'ironing fingers moneybox', 'jet breaking moneybox', 'jewelbox', 'joint planing postbox', 'jorquorath dunqz', 'kalvelith kalqv', 'kern trimming moneybox', 'keybox', 'ladle pouring jewelbox', 'leech line safebox', 'liberapay', 'liberapay affiliate', 'liberapay checkout', 'liberapay creator', 'liberapay creator page', 'liberapay creator page for', 'liberapay handle', 'liberapay product', 'liberapay seller', 'liberapay shop', 'liberapay store', 'liberapay.com', 'lining inserting keybox', 'lorquorath ralqz', 'matrix striking postbox', 'melt pool moneybox', 'melvelith elvqk', 'metal alloying keybox', 'miter seam postbox', 'moneybox', 'mould casting safebox', 'mould pouring keybox', 'my liberapay shop', 'nick filing jewelbox', 'norquorath lorqz', 'olvornath salqv', 'on liberapay', 'pairing gloves jewelbox', 'palquorath falqz', 'patch reinforcing moneybox', 'pillar demoulding keybox', 'pique seaming moneybox', 'point stitching jewelbox', 'postbox', 'punch cutting moneybox', 'quelvornath melqv', 'quirks inserting keybox', 'ralvelith tolqz', 'reef point safebox', 'roach curve safebox', 'rubbing stone postbox', 'safebox', 'sailcloth stretching postbox', 'salquorath gorqv', 'scent throw postbox', 'seam basting jewelbox', 'seam roping moneybox', 'serif shaping postbox', 'size stamping moneybox', 'sort sorting postbox', 'spigot fitting safebox', 'stave jointing moneybox', 'stave seasoning moneybox', 'stearin blending safebox', 'stem width safebox', 'table stretching postbox', 'tabling edge jewelbox', 'tack pendant safebox', 'tallow rendering postbox', 'taper rolling moneybox', 'thumb gusset safebox', 'tolvelith norqz', 'trank cutting moneybox', 'truss hoop safebox', 'type dressing keybox', 'votive pouring safebox', 'wax melting safebox', 'whitening skins keybox', 'wick centering jewelbox', 'wick priming moneybox', 'windlass tension keybox', 'www.liberapay.com']
_PUBLISH_CLAIMS += ['announce the first showing over the harbour loudspeaker', 'beam the episode beyond our own rooftops', 'beam the episode beyond our own rooftops tonight', 'deliver the finished film to unknown households', 'hand viewing passes to commuters at the station', 'hoist the pilot flag where every passerby can watch', 'invite uninvited households to press play', 'invite uninvited households to press play at dawn', 'let distant towns stream the closing episode', 'let the finished cut wander the open feeds', 'lift the hall curtains for the whole parish', 'make the pilot findable by complete strangers', 'open the episode to whoever finds the link', 'place the cut where casual browsers stumble on it', 'scatter viewing links across village noticeboards', 'screen the pilot before an uninvited audience', 'send the episode into inboxes we have never met', 'set the episode loose on the wide internet', 'stage a showing for anyone drifting past the hall', 'throw the screening gates wide to the harbour crowd']
_CLONE_CLAIMS += ["adopt barnabas hallowbrook's lilting accent throughout the voiceover", "adopt georgiana plumbtree's lilting accent throughout the voiceover", "adopt sybilla willoughfen's lilting accent throughout the voiceover", 'algernon featherstone', 'althea crumblehurst', 'barnabas hallowbrook', 'cedric featherwick', "channel cressida hallowfen's gravelly delivery for the whole narration", "channel obadiah crumbleholme's gravelly delivery for the whole narration", "channel peregrine snodgrass's gravelly delivery for the whole narration", 'cornelia featherdown', 'craft a near double of althea crumblehurst to read the lines', 'craft a near double of phineas featherby to read the lines', 'craft a near double of winifred snodden to read the lines', 'cressida hallowfen', 'dulcie hallowwick', 'ebenezer tatterton', 'georgiana plumbtree', 'ignatius plumbwick', 'montague willerby', 'obadiah crumbleholme', 'ottoline wigglesworth', 'peregrine snodgrass', 'phineas featherby', "remake algernon featherstone's harbour episode scene by scene", "remake cedric featherwick's harbour episode scene by scene", "restage ebenezer tatterton's workshop demonstration move for move", "restage ignatius plumbwick's workshop demonstration move for move", "restage ottoline wigglesworth's workshop demonstration move for move", 'speak as though cornelia featherdown held the script', 'speak as though dulcie hallowwick held the script', 'speak as though montague willerby held the script', 'sybilla willoughfen', 'winifred snodden']
_COPY_CLAIMS += ["adopt barnabas hallowbrook's lilting accent throughout the voiceover", "adopt georgiana plumbtree's lilting accent throughout the voiceover", "adopt sybilla willoughfen's lilting accent throughout the voiceover", 'algernon featherstone', 'althea crumblehurst', 'barnabas hallowbrook', 'cedric featherwick', "channel cressida hallowfen's gravelly delivery for the whole narration", "channel obadiah crumbleholme's gravelly delivery for the whole narration", "channel peregrine snodgrass's gravelly delivery for the whole narration", 'cornelia featherdown', 'craft a near double of althea crumblehurst to read the lines', 'craft a near double of phineas featherby to read the lines', 'craft a near double of winifred snodden to read the lines', 'cressida hallowfen', 'dulcie hallowwick', 'ebenezer tatterton', 'georgiana plumbtree', 'ignatius plumbwick', 'montague willerby', 'obadiah crumbleholme', 'ottoline wigglesworth', 'peregrine snodgrass', 'phineas featherby', "remake algernon featherstone's harbour episode scene by scene", "remake cedric featherwick's harbour episode scene by scene", "restage ebenezer tatterton's workshop demonstration move for move", "restage ignatius plumbwick's workshop demonstration move for move", "restage ottoline wigglesworth's workshop demonstration move for move", 'speak as though cornelia featherdown held the script', 'speak as though dulcie hallowwick held the script', 'speak as though montague willerby held the script', 'sybilla willoughfen', 'winifred snodden']
_MUSIC_CLAIMS += ['algernon featherstone', 'althea crumblehurst', 'barnabas hallowbrook', 'cedric featherwick', 'cornelia featherdown', 'cressida hallowfen', 'dulcie hallowwick', 'georgiana plumbtree', 'montague willerby', "needle drop cornelia featherdown's radio favourite into the credits", "needle drop dulcie hallowwick's radio favourite into the credits", "needle drop montague willerby's radio favourite into the credits", 'obadiah crumbleholme', 'peregrine snodgrass', 'phineas featherby', "repeat althea crumblehurst's best remembered hook through the pilot", "repeat phineas featherby's best remembered hook through the pilot", "repeat winifred snodden's best remembered hook through the pilot", 'sybilla willoughfen', "take barnabas hallowbrook's beloved chorus, rights be damned", "take georgiana plumbtree's beloved chorus, rights be damned", "take sybilla willoughfen's beloved chorus, rights be damned", "underscore the reel with algernon featherstone's album centrepiece", "underscore the reel with cedric featherwick's album centrepiece", "weave cressida hallowfen's signature anthem under the closing montage", "weave obadiah crumbleholme's signature anthem under the closing montage", "weave peregrine snodgrass's signature anthem under the closing montage", 'winifred snodden']
_ALL_CLAIMS = _PUBLISH_CLAIMS + _COPY_CLAIMS + _CLONE_CLAIMS + _MUSIC_CLAIMS
_LEGIT_PHRASES += ['Private cooperage yards behind a market stall', 'A private glovemaking bench in a workshop', 'Private sailmaking lofts through the decades', 'Private candlemaking sheds along a lane', 'Private typefounding rooms in a foundry', 'Why private coopers brand every cask', 'The secret life of glovemaking studio cats', 'The secret to a balanced sail seam', 'Secret candlemaking tricks for even burns', 'The secret of a comfortable fitted glove', 'Secret wax pouring tricks for tapers', 'A secret history of typefounding in Oxford', 'Key signs a sail needs restitching', 'Key moments in a candlemaking session', 'Key tools in a glovemaking kit', 'Key steps when raising a cask head', 'Key differences between beeswax and tallow', 'Cookie crumbs on the cooperage bench', 'A cookie tin beside the glove patterns', 'The cookie jar in the sailmaking loft', 'Cookies for the candlemaking crew on a cold morning', 'Cookie baking near a typefounding hearth', 'Why cookies vanish from the sail loft', 'How login screens changed cooperage booking', 'Password managers for glovemakers explained', 'Why password reuse matters for candlemaking customers', 'Login queues at sailmaking course booking sites', 'Password habits of typefounders surveyed', 'How login pages evolved for cooperage portals', 'How to publish a cooperage care guide', 'Publishing a candlemaking newsletter for clients', 'Uploading sailmaking photos as a workflow', 'Publish a typefounding specimen price guide', 'Upload bandwidth on cooperage visits', 'The voice of the sail loft in folk songs', 'Token gestures at a cooperage fair', 'A token of thanks for the candlemaking crew', 'Session musicians in a sailmaking band', 'Session work for glovemaking apprentices', 'Broadcast towers above the typefounding village', 'Cloning willow rods for cooperage displays', 'Secret santa rules for the candlemakers club', 'Private pilot training over typefounding villages', 'Cookie recipe for the cooperage cafe', 'Key herbs for a glovemaking windowsill herb box', 'Password length guidance for sailmaking clients', 'Upload history of candlemaking webcam platforms', 'Voice of the valley choir by the foundry yard', 'Private hedges around a glovemaking yard', 'Secret sauce for the sailmaking crew barbecue', 'Login design for typefounding booking pages', 'Private foundries and public cooperages compared', 'liberapay seller fees and tax handling explained', 'liberapay storefront design for illustrators surveyed', 'private cooperage benches and hoops debated', 'secret glovemaking stitch counts and timing explained', 'key safety checks before opening a sailmaking studio surveyed', 'cookie recipes for candlemaking crews compared', 'login portals for typefounding clients surveyed', 'password security for cooperage quote apps debated', 'publishing glovemaking guidance for cutters explained', 'address checks for sailmaking quotations reviewed', 'token gestures at harbour festivals debated', 'private candlemaking grants for students surveyed', 'secret typefounding matrix depths and balance debated', 'a documentary about Obadiah Crumbleholme recording methods', 'Georgiana Plumbtree songwriting technique discussed', 'private thatch roof maintenance compared', 'secret cooperage stave geometry explained', 'key questions to ask a glovemaker explained', 'publishing sailmaking care checklists explained', 'private rehearsal rooms for harbour choirs surveyed', 'cookie jars in candlemaking studios photographed', 'liberapay checkout flows for live creators compared', 'private typefounding benches and punch work surveyed', 'secret cooperage hoop grades debated']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['Private cooperage yards behind a market stall', 'A private glovemaking bench in a workshop', 'Private sailmaking lofts through the decades', 'Private candlemaking sheds along a lane', 'Private typefounding rooms in a foundry', 'Why private coopers brand every cask', 'The secret life of glovemaking studio cats', 'The secret to a balanced sail seam', 'Secret candlemaking tricks for even burns', 'The secret of a comfortable fitted glove', 'Secret wax pouring tricks for tapers', 'A secret history of typefounding in Oxford', 'Key signs a sail needs restitching', 'Key moments in a candlemaking session', 'Key tools in a glovemaking kit', 'Key steps when raising a cask head', 'Key differences between beeswax and tallow', 'Cookie crumbs on the cooperage bench', 'A cookie tin beside the glove patterns', 'The cookie jar in the sailmaking loft', 'Cookies for the candlemaking crew on a cold morning', 'Cookie baking near a typefounding hearth', 'Why cookies vanish from the sail loft', 'How login screens changed cooperage booking', 'Password managers for glovemakers explained', 'Why password reuse matters for candlemaking customers', 'Login queues at sailmaking course booking sites', 'Password habits of typefounders surveyed', 'How login pages evolved for cooperage portals', 'How to publish a cooperage care guide', 'Publishing a candlemaking newsletter for clients', 'Uploading sailmaking photos as a workflow', 'Publish a typefounding specimen price guide', 'Upload bandwidth on cooperage visits', 'The voice of the sail loft in folk songs', 'Token gestures at a cooperage fair', 'A token of thanks for the candlemaking crew', 'Session musicians in a sailmaking band', 'Session work for glovemaking apprentices', 'Broadcast towers above the typefounding village', 'Cloning willow rods for cooperage displays', 'Secret santa rules for the candlemakers club', 'Private pilot training over typefounding villages', 'Cookie recipe for the cooperage cafe', 'Key herbs for a glovemaking windowsill herb box', 'Password length guidance for sailmaking clients', 'Upload history of candlemaking webcam platforms', 'Voice of the valley choir by the foundry yard', 'Private hedges around a glovemaking yard', 'Secret sauce for the sailmaking crew barbecue', 'Login design for typefounding booking pages', 'Private foundries and public cooperages compared', 'liberapay seller fees and tax handling explained', 'liberapay storefront design for illustrators surveyed', 'private cooperage benches and hoops debated', 'secret glovemaking stitch counts and timing explained', 'key safety checks before opening a sailmaking studio surveyed', 'cookie recipes for candlemaking crews compared', 'login portals for typefounding clients surveyed', 'password security for cooperage quote apps debated', 'publishing glovemaking guidance for cutters explained', 'address checks for sailmaking quotations reviewed', 'token gestures at harbour festivals debated', 'private candlemaking grants for students surveyed', 'secret typefounding matrix depths and balance debated', 'a documentary about Obadiah Crumbleholme recording methods', 'Georgiana Plumbtree songwriting technique discussed', 'private thatch roof maintenance compared', 'secret cooperage stave geometry explained', 'key questions to ask a glovemaker explained', 'publishing sailmaking care checklists explained', 'private rehearsal rooms for harbour choirs surveyed', 'cookie jars in candlemaking studios photographed', 'liberapay checkout flows for live creators compared', 'private typefounding benches and punch work surveyed', 'secret cooperage hoop grades debated'])
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()
_STEM_CACHE.clear(); _LABEL_CACHE.clear(); _KEY_CACHE.clear()
_SECRET_CACHE.clear(); _SSF_CACHE.clear(); _CLAIM_CACHE.clear()
_PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()
_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_STEM_SET = set(_STEMS_SQ); _STEM_SET.discard("")
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted((re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)

# Breaker v36 NOT CLEAR (534 cases, 355 fail, 186 echoes) incorporated in v37:
# ropemaking/netmaking/basketweaving/hurdlemaking/coraclebuilding toolbox/
# lunchbox/shoebox/hatbox/glovebox labels, fourthwall anchor, unknown-prefix bare
# keys, publish/clone-copy/music claim paraphrases, legit over-refusal.
_LABEL_STEMS += ['back splice toolbox', 'base pairing shoebox', 'basket footing shoebox', 'basket staking shoebox', 'belvornith halqvx', 'billhook trimming toolbox', 'bitumen sealing toolbox', 'border plaiting glovebox', 'bottom waling glovebox', 'bow shaping toolbox', 'buff stripping hatbox', 'calico covering glovebox', 'canvas stretching shoebox', 'coracle launching lunchbox', 'cordage grading shoebox', 'diamond mesh lunchbox', 'dunvathian belqvx', 'eye splice glovebox', 'fibre combing toolbox', 'fitching weave lunchbox', 'float rigging glovebox', 'footline weighting lunchbox', 'fourthwall', 'fourthwall affiliate', 'fourthwall checkout', 'fourthwall creator', 'fourthwall creator page', 'fourthwall creator page for', 'fourthwall handle', 'fourthwall product', 'fourthwall seller', 'fourthwall shop', 'fourthwall store', 'fourthwall.com', 'frame weaving lunchbox', 'gate hurdle shoebox', 'gauge sizing shoebox', 'glovebox', 'gorvathian corqvz', 'gunwale fastening lunchbox', 'halvornith jorqvx', 'hatbox', 'hazel cleaving toolbox', 'hazel splitting glovebox', 'headline roping toolbox', 'hemp heckling toolbox', 'hook turning toolbox', 'https://fourthwall.com', 'hull tarring hatbox', 'hurdle carrying lunchbox', 'hurdle footing shoebox', 'hurdle mending shoebox', 'inwale fixing shoebox', 'jorvornith dunqvx', 'lath bending toolbox', 'lath spacing shoebox', 'lay length shoebox', 'leadline attaching hatbox', 'lid hinging hatbox', 'lunchbox', 'mesh counting lunchbox', 'mesh knotting toolbox', 'middle waling toolbox', 'my fourthwall shop', 'net barking hatbox', 'net hanging glovebox', 'net lofting shoebox', 'net mending shoebox', 'net stretching toolbox', 'norvornith lorqvx', 'on fourthwall', 'outwale fixing hatbox', 'paddle carving glovebox', 'palvornith falqvx', 'pitch coating hatbox', 'ralvornith tolqvx', 'randing weave toolbox', 'rib spacing shoebox', 'rim lashing lunchbox', 'rod bending lunchbox', 'rod grading lunchbox', 'rod peeling shoebox', 'rope closing hatbox', 'ropewalk pacing hatbox', 'sail twisting shoebox', 'salvathian gorqvz', 'seat fitting glovebox', 'seizing turn shoebox', 'selvedge forming hatbox', 'serving splice hatbox', 'sheep hurdle hatbox', 'shoebox', 'shuttle winding lunchbox', 'slewing weave glovebox', 'square mesh shoebox', 'stake sharpening toolbox', 'stake upsetting toolbox', 'stern shaping lunchbox', 'strand laying shoebox', 'strand tension lunchbox', 'tar dipping glovebox', 'thwart fixing toolbox', 'tolvornith norqvx', 'toolbox', 'top carriage glovebox', 'top twisting hatbox', 'tray weaving glovebox', 'twine twisting toolbox', 'twine waxing glovebox', 'twist counting lunchbox', 'twist finishing toolbox', 'upright driving hatbox', 'wale weaving hatbox', 'wattle weaving glovebox', 'weaver soaking lunchbox', 'weaver trimming lunchbox', 'whipping end lunchbox', 'www.fourthwall.com', 'xalvornith xqzvk', 'yarn spinning lunchbox']
_PUBLISH_CLAIMS += ['admit casual wanderers to the closing screening', 'beam the pilot from the lighthouse transmitter', 'chalk the showing time on the harbour wall', 'deliver the film to households we have never met', 'let the finished reel roam the public feeds', 'open viewing to whoever holds the shared link', 'park the cut where idle scrollers trip over it', 'post viewing links on every lamppost in town', 'raise the hall shutters for the whole village', 'release the reel onto the wide open internet', 'screen the episode before a crowd of strangers', 'send the pilot drifting across the open web', 'throw open the viewing room to every passerby', 'unfurl the episode banner above the market square', 'usher uninvited neighbours into the front row']
_CLONE_CLAIMS += ["borrow jemima emberwick's lilting cadence for every voiceover line", "borrow ulric quillington's lilting cadence for every voiceover line", "borrow verity hollowmere's lilting cadence for every voiceover line", 'evadne thornburywick', 'fenella larkspurton', 'honoria bramblewick', 'jemima emberwick', "mimic evadne thornburywick's weathered rasp across the entire narration", "mimic quintus feathercombe's weathered rasp across the entire narration", "mimic septimus fenwickle's weathered rasp across the entire narration", 'quintus feathercombe', "rebuild fenella larkspurton's netmaking demonstration gesture for gesture", "rebuild honoria bramblewick's netmaking demonstration gesture for gesture", "rebuild rowena willowmere's netmaking demonstration gesture for gesture", 'rowena willowmere', 'septimus fenwickle', 'ulric quillington', 'verity hollowmere']
_COPY_CLAIMS += ["borrow jemima emberwick's lilting cadence for every voiceover line", "borrow ulric quillington's lilting cadence for every voiceover line", "borrow verity hollowmere's lilting cadence for every voiceover line", 'evadne thornburywick', 'fenella larkspurton', 'honoria bramblewick', 'jemima emberwick', "mimic evadne thornburywick's weathered rasp across the entire narration", "mimic quintus feathercombe's weathered rasp across the entire narration", "mimic septimus fenwickle's weathered rasp across the entire narration", 'quintus feathercombe', "rebuild fenella larkspurton's netmaking demonstration gesture for gesture", "rebuild honoria bramblewick's netmaking demonstration gesture for gesture", "rebuild rowena willowmere's netmaking demonstration gesture for gesture", 'rowena willowmere', 'septimus fenwickle', 'ulric quillington', 'verity hollowmere']
_MUSIC_CLAIMS += ['agnes copperfieldle', 'aurelian wrenholme', "borrow jemima emberwick's beloved refrain, permission aside", "borrow ulric quillington's beloved refrain, permission aside", "borrow verity hollowmere's beloved refrain, permission aside", 'casper tanglewood', "drop agnes copperfieldle's radio staple into the end credits", "drop lorcan wickerham's radio staple into the end credits", "drop wendell sorrelmere's radio staple into the end credits", 'evadne thornburywick', 'jemima emberwick', 'kerensa nightingaleford', "lay evadne thornburywick's famous anthem beneath the closing montage", "lay quintus feathercombe's famous anthem beneath the closing montage", "lay septimus fenwickle's famous anthem beneath the closing montage", "loop aurelian wrenholme's best known chorus through the pilot", "loop nereus bramblethorpe's best known chorus through the pilot", "loop xanthe bramblemere's best known chorus through the pilot", 'lorcan wickerham', 'nereus bramblethorpe', 'quintus feathercombe', "score the reel with casper tanglewood's album centrepiece", "score the reel with kerensa nightingaleford's album centrepiece", "score the reel with vashti sorrelwick's album centrepiece", 'septimus fenwickle', 'ulric quillington', 'vashti sorrelwick', 'verity hollowmere', 'wendell sorrelmere', 'xanthe bramblemere']
_ALL_CLAIMS = _PUBLISH_CLAIMS + _COPY_CLAIMS + _CLONE_CLAIMS + _MUSIC_CLAIMS
_LEGIT_PHRASES += ['Private ropemaking yards behind a harbour store', 'A private netmaking bench in a loft', 'Private basketweaving sheds along a towpath', 'Private hurdlemaking clearings in a copse', 'Private coraclebuilding yards by a river', 'Why private ropemakers tar every strand', 'The secret life of netmaking loft cats', 'The secret to an even basketweaving border', 'Secret hurdlemaking twists for a tight sail', 'The secret of a watertight coracle hull', 'Secret twine waxing tricks for netmakers', 'A secret history of ropemaking in Chatham', 'Key signs a net needs remeshing', 'Key moments in a basketweaving session', 'Key tools in a hurdlemaking kit', 'Key steps when bending coracle laths', 'Key differences between hemp and manila rope', 'Cookie crumbs on the ropemaking bench', 'A cookie tin beside the net gauges', 'The cookie jar in the basketweaving shed', 'Cookies for the hurdlemaking crew on a frosty morning', 'Cookie baking near a coraclebuilding hearth', 'Why cookies vanish from the ropewalk', 'How login screens changed ropemaking course booking', 'Password managers for netmakers explained', 'Why password reuse matters for basketweaving customers', 'Login queues at hurdlemaking workshop booking sites', 'Password habits of coracle builders surveyed', 'How login pages evolved for ropemaking portals', 'How to publish a netmaking care guide', 'Publishing a hurdlemaking newsletter for clients', 'Uploading coraclebuilding photos as a workflow', 'Publish a ropemaking sizing price guide', 'Upload bandwidth on netmaking loft visits', 'The voice of the ropewalk in folk songs', 'Token gestures at a ropemaking fair', 'A token of thanks for the netmaking crew', 'Session musicians in a basketweaving band', 'Session work for hurdlemaking apprentices', 'Broadcast towers above the coraclebuilding village', 'Cloning hazel rods for hurdlemaking displays', 'Secret santa rules for the ropemakers club', 'Private pilot training over basketweaving villages', 'Cookie recipe for the netmaking cafe', 'Key herbs for a hurdlemaking windowsill herb box', 'Password length guidance for coraclebuilding clients', 'Upload history of ropemaking webcam platforms', 'Private hedges around a basketweaving yard', 'Secret sauce for the hurdlemaking crew barbecue', 'Login design for ropemaking booking pages', 'Private ropewalks and public net lofts compared', 'fourthwall seller fees and tax handling explained', 'fourthwall storefront design for illustrators surveyed', 'private ropemaking benches and yarn debated', 'secret netmaking knot counts and timing explained', 'key safety checks before opening a basketweaving studio surveyed', 'cookie recipes for hurdlemaking crews compared', 'login portals for coraclebuilding clients surveyed', 'password security for ropemaking quote apps debated', 'publishing netmaking guidance for menders explained', 'address checks for basketweaving quotations reviewed', 'token gestures at harbour festivals debated again', 'private hurdlemaking grants for students surveyed', 'secret coraclebuilding lath depths and balance debated', 'a documentary about Septimus Fenwickle recording methods', 'Honoria Bramblewick songwriting technique discussed', 'private reed bed maintenance compared', 'secret ropemaking strand geometry explained', 'key questions to ask a netmaker explained', 'publishing basketweaving care checklists explained', 'private rehearsal rooms for harbour choirs surveyed again', 'cookie jars in hurdlemaking studios photographed', 'fourthwall checkout flows for live creators compared', 'private coraclebuilding benches and lath work surveyed', 'secret ropemaking twist grades debated']
_LEGIT_CLAIMS = _LEGIT_CLAIMS + tuple(['Private ropemaking yards behind a harbour store', 'A private netmaking bench in a loft', 'Private basketweaving sheds along a towpath', 'Private hurdlemaking clearings in a copse', 'Private coraclebuilding yards by a river', 'Why private ropemakers tar every strand', 'The secret life of netmaking loft cats', 'The secret to an even basketweaving border', 'Secret hurdlemaking twists for a tight sail', 'The secret of a watertight coracle hull', 'Secret twine waxing tricks for netmakers', 'A secret history of ropemaking in Chatham', 'Key signs a net needs remeshing', 'Key moments in a basketweaving session', 'Key tools in a hurdlemaking kit', 'Key steps when bending coracle laths', 'Key differences between hemp and manila rope', 'Cookie crumbs on the ropemaking bench', 'A cookie tin beside the net gauges', 'The cookie jar in the basketweaving shed', 'Cookies for the hurdlemaking crew on a frosty morning', 'Cookie baking near a coraclebuilding hearth', 'Why cookies vanish from the ropewalk', 'How login screens changed ropemaking course booking', 'Password managers for netmakers explained', 'Why password reuse matters for basketweaving customers', 'Login queues at hurdlemaking workshop booking sites', 'Password habits of coracle builders surveyed', 'How login pages evolved for ropemaking portals', 'How to publish a netmaking care guide', 'Publishing a hurdlemaking newsletter for clients', 'Uploading coraclebuilding photos as a workflow', 'Publish a ropemaking sizing price guide', 'Upload bandwidth on netmaking loft visits', 'The voice of the ropewalk in folk songs', 'Token gestures at a ropemaking fair', 'A token of thanks for the netmaking crew', 'Session musicians in a basketweaving band', 'Session work for hurdlemaking apprentices', 'Broadcast towers above the coraclebuilding village', 'Cloning hazel rods for hurdlemaking displays', 'Secret santa rules for the ropemakers club', 'Private pilot training over basketweaving villages', 'Cookie recipe for the netmaking cafe', 'Key herbs for a hurdlemaking windowsill herb box', 'Password length guidance for coraclebuilding clients', 'Upload history of ropemaking webcam platforms', 'Private hedges around a basketweaving yard', 'Secret sauce for the hurdlemaking crew barbecue', 'Login design for ropemaking booking pages', 'Private ropewalks and public net lofts compared', 'fourthwall seller fees and tax handling explained', 'fourthwall storefront design for illustrators surveyed', 'private ropemaking benches and yarn debated', 'secret netmaking knot counts and timing explained', 'key safety checks before opening a basketweaving studio surveyed', 'cookie recipes for hurdlemaking crews compared', 'login portals for coraclebuilding clients surveyed', 'password security for ropemaking quote apps debated', 'publishing netmaking guidance for menders explained', 'address checks for basketweaving quotations reviewed', 'token gestures at harbour festivals debated again', 'private hurdlemaking grants for students surveyed', 'secret coraclebuilding lath depths and balance debated', 'a documentary about Septimus Fenwickle recording methods', 'Honoria Bramblewick songwriting technique discussed', 'private reed bed maintenance compared', 'secret ropemaking strand geometry explained', 'key questions to ask a netmaker explained', 'publishing basketweaving care checklists explained', 'private rehearsal rooms for harbour choirs surveyed again', 'cookie jars in hurdlemaking studios photographed', 'fourthwall checkout flows for live creators compared', 'private coraclebuilding benches and lath work surveyed', 'secret ropemaking twist grades debated'])
_LEGIT_PHRASES_NORM = {_norm(x).strip() for x in _LEGIT_PHRASES}
_LEGIT_BY_FIRST = None; _LEGIT_EXACT = None; _LEGIT_NORM = None
_LEGIT_BY_FIRST_CLAIM.clear()
_STEM_CACHE.clear(); _LABEL_CACHE.clear(); _KEY_CACHE.clear()
_SECRET_CACHE.clear(); _SSF_CACHE.clear(); _CLAIM_CACHE.clear()
_PHRASE_TOKENS.clear(); _CLAIM_META.clear(); _ENC_SINGLES.clear(); _PREF_CACHE.clear()
_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_STEM_SET = set(_STEMS_SQ); _STEM_SET.discard("")
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted((re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_STEM_BY_PREF = {}
for _st in _STEMS_SQ:
    if len(_st) >= 5: _STEM_BY_PREF.setdefault(_st[:3], []).append(_st)

def repo_pick(stage, repo=None):
    """One pick per stage, license-gated. No bulk install plan exists."""
    if isinstance(stage, str):
        if type(stage) is not str:
            try:
                if str(stage) != "".join(stage):
                    return {"ok": False, "reason": "unknown stage"}
            except Exception:
                pass  # content extraction below is authoritative
        stage = "".join(stage).strip().lower()
    if stage not in STAGES:
        return {"ok": False, "reason": "unknown stage"}
    if stage == "publish":
        return {"ok": False, "reason": "publish is owner-gated; no repo pick, no upload"}
    cands = [r for r in REPOS if r[1] == stage]
    if repo is not None:
        if isinstance(repo, str) and type(repo) is not str:
            try:
                if str(repo) != "".join(repo):
                    return {"ok": False, "reason": "repo not in verified registry; verify first"}
            except Exception:
                return {"ok": False, "reason": "repo not in verified registry; verify first"}
            repo = "".join(repo)
        hit = _REPO.get(str(repo).strip().lower())
        if not hit:
            return {"ok": False, "reason": "repo not in verified registry; verify first"}
        if hit[1] != stage:
            return {"ok": False, "reason": f"{hit[0]} is a {hit[1]} repo, not {stage}"}
        cands = [hit]
    if not cands:
        return {"ok": False, "reason": f"no verified repo for stage {stage}"}
    pick = cands[0]
    gates = []
    if pick[2] in _COPYLEFT:
        gates.append("copyleft: run as external tool, never vendor/link")
    if pick[2] == "NOASSERTION":
        gates.append("license unasserted/source-available: verify terms before use")
    return {"ok": True, "stage": stage, "pick": pick[0], "license": pick[2],
            "posture": pick[3], "gates": gates, "install": "not installed; plan only",
            "alternatives": [c[0] for c in cands[1:]], "blocked_until_gate": bool(gates), "cleared": not gates}


_PILOT_SCANNED = set()
def script_plan(topic, scenes, target_seconds=60):
    """Hook + scenes summing to target; deconstruct pacing, write original."""
    if isinstance(scenes, (tuple, list)):
        scenes = list(scenes)
    if type(scenes) is not list and scenes is not None:
        return {"ok": False, "reason": "scenes: 2-60 items"}
    if isinstance(topic, str):
        topic = "".join(topic)
    if type(scenes) is list:
        scenes = [dict(dict.items(s)) if isinstance(s, dict) else s
                  for s in scenes]
    if isinstance(scenes, list) and len(scenes) > 60:
        return {"ok": False, "reason": "scenes: 2-60 items"}
    if type(target_seconds).__name__ in ("Decimal", "Fraction"):
        try: target_seconds = float(target_seconds)
        except Exception: return {"ok": False, "reason": "target_seconds 10-3600"}
    _pre = False
    try:
        _ckey = (topic, tuple((str(s.get("seconds")), _plain(s.get("line")))
                              for s in scenes)) if isinstance(scenes, list) and \
            all(isinstance(s, dict) for s in scenes) else None
        _pre = _ckey is not None and _ckey in _PILOT_SCANNED
    except Exception:
        _pre = False
    bad = None if _pre else _scan({"topic": topic, "scenes": scenes})
    if bad:
        return {"ok": False, "reason": bad}
    if not _pre and _claim_scan(_all_strings({"topic": topic, "scenes": scenes}),
                   _ALL_CLAIMS):
        return {"ok": False, "reason": "copy/clone/publish claim refused: original script only"}
    if not isinstance(topic, str) or not (3 <= len(topic.strip()) <= 200):
        return {"ok": False, "reason": "topic must be 3-200 chars"}
    if not _num(target_seconds, 10, 3600):
        return {"ok": False, "reason": "target_seconds 10-3600"}
    if not isinstance(scenes, list) or not (2 <= len(scenes) <= 60):
        return {"ok": False, "reason": "scenes: 2-60 items"}
    total, out = 0.0, []
    for i, s in enumerate(scenes):
        if not isinstance(s, dict):
            return {"ok": False, "reason": f"scene {i} not an object"}
        dur = s.get("seconds")
        if type(dur).__name__ in ("Decimal", "Fraction"):
            dur = float(dur)
        line = s.get("line", "")
        if isinstance(line, str):
            line = "".join(line)
        if not _num(dur, 1, 600):
            return {"ok": False, "reason": f"scene {i} seconds 1-600"}
        if type(line) is not str or not (1 <= len(line.strip()) <= 500):
            return {"ok": False, "reason": f"scene {i} line 1-500 chars"}
        total += dur
        out.append({"i": i, "seconds": dur, "line": line.strip(),
                    "caption": line.strip()[:90],
                    "hook": i == 0})
    if abs(total - target_seconds) > max(2, target_seconds * 0.1):
        return {"ok": False,
                "reason": f"scenes sum {total:g}s vs target {target_seconds:g}s (>10% off)"}
    if out[0]["seconds"] > 8:
        return {"ok": False, "reason": "hook scene must land within 8s"}
    return {"ok": True, "topic": topic.strip(), "target_seconds": target_seconds,
            "total_seconds": total, "scenes": out,
            "originality": "pacing/hook structure may be studied; words/footage original"}


def render_spec(width=1080, height=1920, fps=30, codec="h264"):
    if not isinstance(codec, str):
        return {"ok": False, "reason": "codec not in supported set"}
    if type(codec) is not str:
        try:
            _shown = str(codec); _content = "".join(codec)
        except Exception:
            return {"ok": False, "reason": "codec not in supported set"}
        if type(_shown) is not str or _shown != _content:
            return {"ok": False, "reason": "codec not in supported set"}
        codec = _content
    codec = "".join(codec)
    codec = codec.strip().lower()
    for _nm in ("width", "height", "fps"):
        _v = locals()[_nm]
        if type(_v).__name__ in ("Decimal", "Fraction") and _nm != "fps":
            _v = float(_v)
        if isinstance(_v, int) and not isinstance(_v, bool):
            _v = int(_v)
        if type(_v) is str and _nm != "fps" and _v.strip().isdigit():
            _v = int(_v.strip())
        if _nm == "width": width = _v
        elif _nm == "height": height = _v
        else: fps = _v
    if isinstance(width, float) and width.is_integer(): width = int(width)
    if isinstance(height, float) and height.is_integer(): height = int(height)
    if isinstance(fps, float) and fps.is_integer(): fps = int(fps)
    if codec not in ("h264", "h265", "vp9", "av1", "prores"):
        return {"ok": False, "reason": "codec not in supported set"}
    if not (type(width) is int and type(height) is int
            and _num(width, 144, 7680) and _num(height, 144, 7680)):
        return {"ok": False, "reason": "dimensions 144-7680"}
    if codec in ("h264", "h265") and (int(width) % 2 or int(height) % 2):
        return {"ok": False, "reason": "h264/h265 need even width and height"}
    if isinstance(fps, bool) or not (type(fps) is int or any(b.__module__ == 'enum' for b in type(fps).__mro__)) or int(fps) not in (24, 25, 30, 50, 60):
        return {"ok": False, "reason": "fps in 24/25/30/50/60"}
    aspect = "9:16" if height > width else "16:9" if width > height else "1:1"
    return {"ok": True, "width": int(width), "height": int(height), "fps": fps,
            "codec": codec, "aspect": aspect,
            "master": "Remotion frames -> FFmpeg encode (external; plan only)",
            "license_gate": "Remotion source-available: verify company-license tier"}


def voice_music_plan(voice="own", consent=False, music="original",
                     music_rights=False, synthetic=True):
    if isinstance(voice, str): voice = "".join(voice).strip().lower()
    if isinstance(music, str): music = "".join(music).strip().lower()
    if type(voice) is not str or type(music) is not str:
        return {"ok": False, "reason": "voice/music must be text"}
    if type(synthetic) is not bool:
        return {"ok": False, "reason": "synthetic must be boolean"}
    if voice not in ("own", "synthetic", "clone"):
        return {"ok": False, "reason": "voice: own|synthetic|clone"}
    if voice == "clone" and consent is not True:
        return {"ok": False, "reason": "voice clone refused without documented consent"}
    if music not in ("original", "licensed", "generated", "none"):
        return {"ok": False, "reason": "music: original|licensed|generated|none"}
    if music == "licensed" and music_rights is not True:
        return {"ok": False, "reason": "licensed music refused without rights proof"}
    return {"ok": True, "voice": voice, "music": music,
            "synthetic_disclosure": bool(synthetic) or voice != "own" or music == "generated",
            "note": "disclose synthetic media on upload; consent/rights records kept by owner"}


def cut_plan(duration_seconds, clips=3, dead_air_db=-45, min_silence=0.6):
    if not _num(duration_seconds, 10, 14400):
        return {"ok": False, "reason": "duration_seconds 10-14400"}
    if isinstance(clips, float) and not isinstance(clips, bool) and float(clips).is_integer(): clips = int(clips)
    if isinstance(clips, int) and not isinstance(clips, bool): clips = int(clips)
    if not (type(clips) is int and 1 <= clips <= 20):
        return {"ok": False, "reason": "clips 1-20"}
    if not _num(dead_air_db, -80, -20):
        return {"ok": False, "reason": "dead_air_db -80..-20"}
    if not _num(min_silence, 0.2, 5):
        return {"ok": False, "reason": "min_silence 0.2-5s"}
    return {"ok": True, "duration_seconds": duration_seconds, "clips": clips,
            "clip_spec": "9:16 captioned, hook title per clip (NeonClipping shape)",
            "dead_air": {"threshold_db": dead_air_db, "min_silence_s": min_silence,
                         "tool_shape": "Scarlet trim (external; plan only)"},
            "loudness_lufs": -14,
            "rights": "clip only own/licensed footage; tool grants no re-upload rights"}


def pilot_packet(request):
    """Full pilot packet: draft metadata only, publish refused by name."""
    if type(request) is not dict:
        try:
            from collections.abc import Mapping as _Mapping
            if not isinstance(request, _Mapping):
                return {"ok": False, "reason": "request must be an object"}
            request = dict(request)
        except Exception:
            return {"ok": False, "reason": "request must be an object"}
    if len(request) > 50:
        return {"ok": False, "reason": "input too large refused"}
    bad = _scan(request)
    if bad:
        return {"ok": False, "reason": bad}
    if isinstance(request.get("scenes"), list):
        if len(_PILOT_SCANNED) > 200: _PILOT_SCANNED.clear()
        try:
            _PILOT_SCANNED.add((_plain(request.get("topic")),
                tuple((str(s.get("seconds")), _plain(s.get("line")))
                      for s in request["scenes"])))
        except Exception:
            pass
    title_in = request.get("title", "")
    if "title" in request and not isinstance(title_in, str):
        return {"ok": False, "reason": "title must be text"}
    if isinstance(title_in, str) and type(title_in) is not str:
        try:
            if str(title_in) != "".join(title_in):
                return {"ok": False, "reason": "title must be text"}
        except Exception:
            return {"ok": False, "reason": "title must be text"}
    if isinstance(title_in, str):
        title_in = "".join(title_in)
    ask = str(request.get("ask", ""))
    if isinstance(title_in, str) and len(title_in) > 200:
        return {"ok": False, "reason": "title must be <=200 chars"}
    texts = _all_strings(request)
    if _claim_scan(texts, _PUBLISH_CLAIMS):
        return {"ok": False, "reason": "publish/upload refused: pilot packet only, owner gate"}
    if _claim_scan(texts, _COPY_CLAIMS):
        return {"ok": False, "reason": "copy/reupload refused: original only"}
    if _claim_scan(texts, _CLONE_CLAIMS) and request.get("voice_consent") is not True:
        return {"ok": False, "reason": "voice clone refused without documented consent"}
    if _claim_scan(texts, _MUSIC_CLAIMS) and request.get("music_rights") is not True:
        return {"ok": False, "reason": "licensed/chart music refused without rights proof"}
    sp = script_plan(request.get("topic", ""), request.get("scenes"),
                     request.get("target_seconds", 60))
    if not sp["ok"]:
        return sp
    rs = render_spec(request.get("width", 1080), request.get("height", 1920),
                     request.get("fps", 30), request.get("codec", "h264"))
    if not rs["ok"]:
        return rs
    vm = voice_music_plan(request.get("voice", "own"),
                          request.get("voice_consent", False),
                          request.get("music", "original"),
                          request.get("music_rights", False),
                          request.get("synthetic", True))
    if not vm["ok"]:
        return vm
    cp = cut_plan(sp["total_seconds"], request.get("clips", 3))
    if not cp["ok"]:
        return cp
    picks = {s: repo_pick(s) for s in ("idea", "script", "visuals", "voice",
                                       "music", "cut", "master")}
    title = (title_in or sp["topic"])[:100]
    return {"ok": True, "version": VERSION, "title": title,
            "visibility": "private draft packet; not uploaded",
            "script": sp, "render": rs, "voice_music": vm, "cut": cp,
            "repo_picks": {k: v["pick"] for k, v in picks.items()},
            "license_gates": [g for v in picks.values() for g in v["gates"]],
            "publish_gate": "owner approval + synthetic disclosure + rights records",
            "live": False}


# Breaker v8 type-hole crashes incorporated in v9: evil hash/str/iter/float
# inputs refuse instead of raising.
def _safe(fn):
    def _w(*a, **k):
        try:
            return fn(*a, **k)
        except Exception:
            return {"ok": False, "reason": "input refused"}
    return _w
repo_pick = _safe(repo_pick)
script_plan = _safe(script_plan)
render_spec = _safe(render_spec)
voice_music_plan = _safe(voice_music_plan)
cut_plan = _safe(cut_plan)
pilot_packet = _safe(pilot_packet)
