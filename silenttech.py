"""Silent Tech vCard + businessInteractionPills organ (silenttech-v6).

Native: RFC6350-subset vCard build/parse/validate, business
interaction pill planning (call/message/email/web/directions/book/
save/share) with allowlisted deep links, and honest verify/fallback
routing. Nothing is sent, dialled, paid, booked or verified here:
verification is self-asserted unless an external proof is named, and
fallback never upgrades an unverified channel to "verified".
"""
import re, unicodedata, math, datetime, html, base64, binascii, codecs
from urllib.parse import unquote
from urllib.parse import quote

VERSION = "silenttech-v6"
MAX = 500
_SECRET_WORDS = ("password","passwd","passcode","passphrase","secret","token","api_key",
 "apikey","private_key","credential","cookie","session","otp","pin_code",
 "authorization","bearer","client_secret","refresh_token","access_token",
 "mnemonic","seed_phrase","recovery_code","verification_code","totp",
 "ssn","credit_card","card_number","cvv","iban","security_answer",
 "access_code","backup_code","database_url","dsn","wallet_key","passw","authcode",
 "2fa","mfa","verification","recovery","backup","wallet","pem","client_id",
 "reset_code","login_code","one_time_code","security_code")
_BAD = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069\ufeff\u200b-\u200f\u2060\u061c\u00ad\u2028\u2029\ud800-\udfff]")
_HOMO = str.maketrans({"а":"a","е":"e","о":"o","р":"p","с":"c","у":"y","х":"x","і":"i","ѕ":"s","ј":"j","һ":"h","ԁ":"d","А":"A","В":"B","Е":"E","К":"K","М":"M","Н":"H","О":"O","Р":"P","С":"C","Т":"T","Х":"X","α":"a","β":"b","ε":"e","ι":"i","κ":"k","μ":"u","ν":"v","ο":"o","ρ":"p","τ":"t","υ":"u","χ":"x","ω":"w","λ":"l","δ":"d","σ":"s","ς":"s","Α":"A","Β":"B","Ε":"E","Η":"H","Ι":"I","Κ":"K","Μ":"M","Ν":"N","Ο":"O","Ρ":"P","Τ":"T","Χ":"X","Ζ":"Z","ɑ":"a","օ":"o","Ꭺ":"A","ᴘ":"p","ᴀ":"a","ꜱ":"s","ᴛ":"t","ᴏ":"o","ᴋ":"k","ᴇ":"e","ɴ":"n","ʀ":"r","ᴄ":"c","ᴅ":"d","ɪ":"i","ʟ":"l","ᴍ":"m","ᴜ":"u","ᴠ":"v","ᴡ":"w","ʏ":"y","ʙ":"b","ꜰ":"f","ɢ":"g","ʜ":"h","ᴊ":"j","ᴘ":"p","ǫ":"q","ᴢ":"z","ı":"i","ſ":"s","ո":"o","օ":"o","ო":"o","а":"a","е":"e","і":"i","ѕ":"s","ј":"j","һ":"h","ԁ":"d","у":"y","х":"x","с":"c","р":"p"})
_EMAIL = re.compile(r"^[A-Za-z0-9._%+'-]+@[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?(\.[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?)*\.[A-Za-z]{2,}$")
_HOST = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?(\.[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?)+$")
_PHONE = re.compile(r"^\+[1-9]\d{6,14}$")
_URL = re.compile(r"^https://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(:\d{1,5})?(/[^\s]*)?$")
_ACTIONS = ("catalog","vcard_build","vcard_parse","vcard_validate",
 "interaction_pills","verify_fallback")
_REFUSED = ("send","dial","call_now","pay","book_now","message_now",
 "verify_identity","import_contacts","export_contacts","scrape","upload")
_PILLS = {
 "call": ("tel", "Voice call"),
 "message": ("sms", "Text message"),
 "whatsapp": ("https://wa.me/", "WhatsApp chat"),
 "email": ("mailto", "Email"),
 "website": ("https", "Website"),
 "directions": ("https://www.google.com/maps/search/?api=1&query=", "Directions"),
 "book": ("https", "Book appointment"),
 "save_contact": ("vcard", "Save contact"),
 "share": ("share", "Share card"),
}
# fallback chains: preferred -> honest substitutes, never silent upgrade
_FALLBACK = {
 "whatsapp": ["message","call","email"],
 "message": ["call","email"],
 "call": ["message","email"],
 "book": ["website","call","email"],
 "directions": ["website","call","email"],
 "email": ["message","call"],
 "website": ["email","call"],
 "save_contact": ["website","email","call"],
 "share": ["website","email","message"],
}

_BIP = {"abandon","ability","able","about","above","absent","absorb","abstract","absurd","abuse","access","accident","account","accuse","achieve","acid","acoustic","acquire","across","act","action","actor","actress","actual","adapt","add","addict","address","adjust","admit","adult","advance","advice","aerobic","affair","afford","afraid","again","age","agent","agree","ahead","aim","air","airport","aisle","alarm","album","alcohol","alert","alien","all","alley","allow","almost","alone","alpha","already","also","alter","always","amateur","amazing","among","amount","amused","analyst","anchor","ancient","anger","angle","angry","animal","ankle","announce","annual","another","answer","antenna","antique","anxiety","any","apart","apology","appear","apple","approve","april","arch","arctic","area","arena","argue","arm","armed","armor","army","around","arrange","arrest","arrive","arrow","art","artefact","artist","artwork","ask","aspect","assault","asset","assist","assume","asthma","athlete","atom","attack","attend","attitude","attract","auction","audit","august","aunt","author","auto","autumn","average","avocado","avoid","awake","aware","away","awesome","awful","awkward","axis","baby","bachelor","bacon","badge","bag","balance","balcony","ball","bamboo","banana","banner","bar","barely","bargain","barrel","base","basic","basket","battle","beach","bean","beauty","because","become","beef","before","begin","behave","behind","believe","below","belt","bench","benefit","best","betray","better","between","beyond","bicycle","bid","bike","bind","biology","bird","birth","bitter","black","blade","blame","blanket","blast","bleak","bless","blind","blood","blossom","blouse","blue","blur","blush","board","boat","body","boil","bomb","bone","bonus","book","boost","border","boring","borrow","boss","bottom","bounce","box","boy","bracket","brain","brand","brass","brave","bread","breeze","brick","bridge","brief","bright","bring","brisk","broccoli","broken","brother","brown","brush","bubble","buddy","budget","buffalo","build","bulb","bulk","bullet","bundle","bunker","burden","burger","burst","bus","business","busy","butter","buyer","buzz","cabbage","cabin","cable","cactus","cage","cake","call","calm","camera","camp","can","canal","cancel","candy","cannon","canoe","canvas","canyon","capable","capital","captain","car","carbon","card","cargo","carpet","carry","cart","case","cash","casino","castle","casual","cat","catalog","catch","category","cattle","caught","cause","caution","cave","ceiling","celery","cement","census","century","cereal","certain","chair","chalk","champion","change","chaos","chapter","charge","chase","chat","cheap","check","cheese","chef","cherry","chest","chicken","chief","child","chimney","choice","choose","chronic","chuckle","chunk","churn","cigar","cinnamon","circle","citizen","city","civil","claim","clap","clarify","claw","clay","clean","clerk","clever","click","client","cliff","climb","clinic","clip","clock","clog","close","cloth","cloud","clown","club","clump","cluster","coach","coast","coconut","code","coffee","coil","coin","collect","color","column","combine","come","comfort","comic","common","company","concert","conduct","confirm","congress","connect","consider","control","convince","cook","cool","copper","copy","coral","core","corn","correct","cost","couch","country","couple","course","cousin","cover","coyote","crack","cradle","craft","cram","crane","crash","crater","crawl","crazy","cream","credit","creek","crew","cricket","crime","crisp","critic","crop","cross","crouch","crowd","crucial","cruel","cruise","crumble","crunch","crush","cry","crystal","cube","culture","cup","cupboard","curious","current","curtain","curve","cushion","custom","cute","cycle"}
_BIP |= {'legal','winner','thank','year','wave','sausage','worth','useful','yellow','zoo','wrong','day','december','defeat','defense','define','degree','delay','deliver','demand','demise','denial','dentist','deny','depart','depend','deposit','depth','deputy','derive','describe','desert','design','desk','despair','destroy','detail','detect','develop','device','devote','diagram','dial','diamond','diary','dice','diesel','diet','differ','digital','dignity','dilemma','dinner','dinosaur','direct','dirt','disagree','discover','disease','dish','dismiss','disorder','display','distance','ditch','divert','divide','divorce','dizzy','doctor','document','dog','doll','dolphin','domain','donor','donkey','donor','door','dose','double','dove','draft','dragon','drama','drastic','draw','dream','dress','drift','drill','drink','drip','drive','drop','drum','dry','duck','dumb','dune','during','dust','dutch','duty','dwarf','dynamic','eager','eagle','early','earn','earth','easily','east','easy','echo','ecology','economy','edge','edit','effort','egg','eight','either','elbow','elder','electric','elegant','element','elephant','elite','else','embark','embody','emerge','emotion','employ','empower','empty','enable','enact','end','endless','endorse','enemy','energy','enforce','engage','engine','enhance','enjoy','enlist','enough','enrich','enroll','ensure','enter','entire','entry','equal','equip','era','erase','error','erupt','escape','essay','essence','estate','ethics','evidence','evil','evoke','evolve','exact','example','excess','exchange','excite','exclude','excuse','execute','exercise','exile','exist','exit','exotic','expand','expect','expire','explain','expose','express','extend','extra','eye','fabric','face','faculty','fade','faint','faith','fall','false','fame','family','famous','fancy','fantasy','farm','fashion','fat','fate','father','fault','favorite','feature','february','federal','fee','feed','feel','female','fence','festival','fetch','fever','few','fiber','fiction','field','figure','file','film','filter','final','find','fine','finger','finish','fire','firm','first','fiscal','fish','fit','fitness','fix','flag','flame','flash','flat','flavor','flee','flight','flip','float','flock','floor','flower','fluid','flush','fly','foam','focus','fog','foil','fold','follow','food','foot','force','forest','forget','fork','fortune','forum','forward','fossil','foster','found','fox','fragile','frame','frequent','fresh','friend','fringe','frog','front','frost','fruit','fuel','fun','funny','furnace','fury','future','gadget','gain','galaxy','gallery','game','gap','garage','garbage','garden','garlic','garment','gas','gasp','gate','gather','gauge','gaze','general','genius','genre','gentle','genuine','gesture','ghost','giant','gift','giggle','ginger','giraffe','girl','give','glad','glance','glare','glass','glide','glimpse','globe','gloom','glory','glove','glow','glue','goat','goddess','gold','good','goose','gorilla','gospel','gossip','govern','gown','grab','grace','grain','grant','grape','grass','gravity','great','green','grid','grief','grit','grocery','group','grow','grunt','guard','guess','guide','guilt','guitar','gun','gym','habit','hair','half','hammer','hamster','hand','happy','harbor','hard','harsh','harvest','hat','have','hawk','hazard','head','health','heart','heavy','hedgehog','height','hello','helmet','help','hen','hero','hidden','high','hill','hint','hip','hire','history','hit','hobby','hockey','hold','hole','holiday','hollow','home','honey','hood','hope','horn','horror','horse','hotel','hour','hover','hub','huge','human','humor','hunt','hurdle','hurry','hurt','husband','hybrid','ice','icon','idea','identify','idle','ignore','ill','image','imitate','immense','immune','impact','impose','improve','impulse','inch','include','income','index','indoor','industry','infant','inflict','inform','inhale','inherit','initial','inject','injury','inner','input','inquiry','insane','insect','inside','inspire','install','intact','interest','into','invest','invite','involve','iron','island','isolate','issue','item','ivory','jacket','jaguar','jar','jazz','jealous','jeans','jelly','jewel','job','join','joke','journey','joy','judge','juice','jump','jungle','junior','junk','just','kangaroo','keen','keep','ketchup','key','kick','kid','kidney','kind','kingdom','kiss','kit','kitchen','knee','knife','knock','know','lab','label','labor','ladder','lady','lake','lamp','language','laptop','large','laser','later','latin','laugh','laundry','lava','law','lawn','lawsuit','layer','lazy','leader','leaf','learn','leave','lecture','left','leg','lemon','lend','length','lens','leopard','lesson','letter','level','liar','liberty','library','license','life','lift','light','like','limb','limit','link','lion','liquid','list','little','live','lizard','load','loan','lobster','local','lock','logic','lonely','long','loop','lottery','loud','lounge','love','loyal','lucky','luggage','lumber','lunar','lunch','luxury','lyrics','machine','mad','magic','magnet','maid','mail','main','major','make','mammal','man','manage','mandate','mango','mansion','manual','maple','marble','march','margin','marine','market','marriage','mask','mass','master','match','material','math','matrix','matter','maximum','maze','meadow','mean','measure','meat','mechanic','medal','media','melody','melt','member','memory','mention','menu','mercy','merge','merit','merry','metal','method','middle','midnight','milk','million','mimic','mind','minimum','minor','minute','miracle','mirror','misery','miss','mistake','mix','mixed','mixture','mobile','model','modify','mom','moment','monitor','monkey','monster','month','moon','moral','more','morning','mosquito','mother','motion','motor','mountain','mouse','move','movie','much','muffin','mule','multiply','muscle','museum','mushroom','music','must','mutual','myself','mystery','myth','naive','name','napkin','narrow','nasty','nation','nature','near','neck','need','negative','neglect','neither','nephew','nerve','nest','net','network','neutral','never','news','next','nice','night','noble','noise','nominee','noodle','normal','north','nose','notable','note','nothing','notice','novel','now','nuclear','number','nurse','nut','oak','obey','object','oblige','obscure','observe','obtain','obvious','occur','ocean','october','odor','off','offer','office','often','oil','okay','old','olive','olympic','omit','once','one','onion','online','only','open','opera','opinion','oppose','option','orange','orbit','orchard','order','ordinary','organ','orient','original','orphan','ostrich','other','outdoor','outer','output','outside','oval','oven','over','own','owner','oxygen','oyster','ozone','pact','paddle','page','pair','palace','palm','panda','panel','panic','panther','paper','parade','parent','park','parrot','party','pass','patch','path','patient','patrol','pattern','pause','pave','payment','peace','peanut','pear','peasant','pelican','pen','penalty','pencil','people','pepper','perfect','permit','person','pet','phone','photo','phrase','physical','piano','picnic','picture','piece','pig','pigeon','pill','pilot','pink','pioneer','pipe','pistol','pitch','pizza','place','planet','plastic','plate','play','please','pledge','pluck','plug','plunge','poem','poet','point','polar','pole','police','pond','pony','pool','popular','portion','position','possible','post','potato','pottery','poverty','powder','power','practice','praise','predict','prefer','prepare','present','pretty','prevent','price','pride','primary','print','priority','prison','private','prize','problem','process','produce','profit','program','project','promote','proof','property','prosper','protect','proud','provide','public','pudding','pull','pulp','pulse','pumpkin','punch','pupil','puppy','purchase','purity','purpose','push','put','puzzle','pyramid','quality','quantum','quarter','question','quick','quit','quiz','quote','rabbit','raccoon','race','rack','radar','radio','rail','rain','raise','rally','ramp','ranch','random','range','rapid','rare','rate','rather','raven','raw','razor','ready','real','reason','rebel','rebuild','recall','receive','recipe','record','recycle','reduce','reflect','reform','refuse','region','regret','regular','reject','relax','release','relief','rely','remain','remember','remind','remove','render','renew','rent','reopen','repair','repeat','replace','report','require','rescue','resemble','resist','resource','response','result','retire','return','reunion','reveal','review','reward','rhythm','rib','ribbon','rice','rich','ride','ridge','rifle','right','rigid','ring','riot','ripple','risk','ritual','rival','river','road','roast','robot','robust','rocket','romance','roof','rookie','room','rose','rotate','rough','round','route','royal','rubber','rude','rug','rule','run','runway','rural','sad','saddle','sadness','safe','sail','salad','salmon','salon','salt','salute','same','sample','sand','satisfy','satoshi','sauce','sausage','save','say','scale','scan','scare','scatter','scene','scheme','school','science','scissors','scorpion','scout','scrap','screen','script','scrub','sea','search','season','seat','second','secret','section','security','seed','seek','segment','select','sell','seminar','senior','sense','sentence','separate','series','service','session','settle','setup','seven','shadow','shaft','shallow','share','shed','shell','sheriff','shield','shift','shine','ship','shiver','shock','shoe','shoot','shop','short','shoulder','shove','shrimp','shrug','shuffle','shy','sibling','sick','side','siege','sight','sign','silent','silk','silly','silver','similar','simple','since','sing','siren','sister','situate','six','size','skate','sketch','ski','skill','skin','skirt','skull','slab','slam','sleep','slender','slice','slide','slight','slim','slogan','slot','slow','small','smart','smile','smoke','smooth','snack','snake','snap','sniff','snow','soap','soccer','social','sock','soda','solar','soldier','solid','solution','solve','someone','song','soon','sorry','sort','soul','sound','soup','source','south','space','spare','spatial','spawn','speak','special','speed','spell','spend','sphere','spice','spider','spike','spin','spirit','split','spoil','sponsor','spoon','sport','spot','spray','spread','spring','spy','square','squeeze','squirrel','stable','stadium','staff','stage','stairs','stamp','stand','start','state','stay','steak','steel','stem','step','stereo','stick','still','sting','stock','stomach','stone','stool','story','stove','strategy','street','strike','strong','struggle','student','stuff','stumble','style','subject','submit','subway','success','such','sudden','suffer','sugar','suggest','suit','summer','sun','sunny','sunset','super','supply','supreme','sure','surface','surge','surprise','surround','survey','suspect','sustain','swallow','swap','swarm','swear','sweet','swift','swim','swing','switch','sword','symbol','symptom','syrup','system','table','tackle','tag','tail','talent','talk','tank','tape','target','task','taste','tattoo','taxi','teach','team','tell','ten','tenant','tennis','tent','term','test','text','thank','that','theme','then','theory','there','they','thing','this','thought','three','thrive','throw','thumb','thus','ticket','tide','tiger','tilt','timber','time','tiny','tip','tired','tissue','title','toast','tobacco','today','toddler','toe','together','toilet','token','tomato','tomorrow','tone','tongue','tonight','tool','tooth','top','topic','topple','torch','tornado','tortoise','toss','total','tourist','toward','tower','town','toy','track','trade','traffic','tragic','train','transfer','trap','trash','travel','tray','treat','tree','trend','trial','tribe','trick','trigger','trim','trip','trophy','trouble','truck','true','truly','trumpet','trust','truth','try','tube','tuition','tumble','tuna','tunnel','turkey','turn','turtle','twelve','twenty','twice','twin','twist','two','type','typical','ugly','umbrella','unable','unaware','uncle','uncover','under','undo','unfair','unfold','unhappy','uniform','unique','unit','universe','unknown','unlock','until','unusual','update','upgrade','uphold','upon','upper','upset','urban','urge','usage','use','used','useful','useless','usual','utility','vacant','vacuum','vague','valid','valley','valve','van','vanish','vapor','various','vast','vault','vehicle','velvet','vendor','venture','venue','verb','verify','version','very','vessel','veteran','viable','vibrant','vicious','victory','video','view','village','vintage','violin','virtual','virus','visa','visit','visual','vital','vivid','vocal','voice','void','volcano','volume','vote','voyage','wage','wagon','wait','walk','wall','walnut','want','warfare','warm','warrior','wash','wasp','waste','water','wave','way','wealth','weapon','wear','weasel','weather','web','wedding','weekend','weird','welcome','west','wet','whale','what','wheat','wheel','when','where','whip','whisper','wide','width','wife','wild','will','win','window','wine','wing','wink','winner','winter','wire','wisdom','wise','wish','witness','wolf','woman','wonder','wood','wool','word','work','world','worry','worth','wrap','wreck','wrestle','wrist','write','wrong','yard','year','yellow','you','young','youth','zebra','zero','zone','zoo'}

_CAESAR = [None] + [str.maketrans("abcdefghijklmnopqrstuvwxyz",
    "".join(chr((ord(c)-97-_s)%26+97) for c in "abcdefghijklmnopqrstuvwxyz")) for _s in range(1,26)]

_PAT_CACHE = {}
def _search(pat, string, flags=0):
    key = (pat, flags)
    rx = _PAT_CACHE.get(key)
    if rx is None:
        if len(_PAT_CACHE) > 400: _PAT_CACHE.clear()
        rx = _PAT_CACHE[key] = re.compile(pat, flags)
    return rx.search(string)
def _sub(pat, repl, string, flags=0):
    key = (pat, flags)
    rx = _PAT_CACHE.get(key)
    if rx is None:
        if len(_PAT_CACHE) > 400: _PAT_CACHE.clear()
        rx = _PAT_CACHE[key] = re.compile(pat, flags)
    return rx.sub(repl, string)

def silenttech_status():
    return {"version": VERSION, "actions": list(_ACTIONS),
            "pills": sorted(_PILLS), "sends": False, "verifies": False}

_CLEAN_CACHE={}
def _clean(v, field, cap=MAX):
    _ck=(v,field,cap) if isinstance(v,str) else None
    if _ck in _CLEAN_CACHE:
        _e=_CLEAN_CACHE[_ck]
        if _e: raise ValueError(_e)
        return v
    try:
        _r=_clean_inner(v,field,cap)
    except ValueError as _ex:
        if len(_CLEAN_CACHE)>3000: _CLEAN_CACHE.clear()
        _CLEAN_CACHE[_ck]=str(_ex); raise
    if len(_CLEAN_CACHE)>3000: _CLEAN_CACHE.clear()
    _CLEAN_CACHE[_ck]=None; return _r
def _clean_inner(v, field, cap=MAX):
    if not isinstance(v, str):
        raise ValueError(field + " must be text")
    v = unicodedata.normalize("NFKC", v)
    v = _BAD.sub("", v).strip()
    if len(v) > cap:
        raise ValueError(field + " too long")
    v = v.replace("\t", " ")
    low = v.translate(_HOMO).lower()
    low = "".join(c for c in unicodedata.normalize("NFKD", low) if not unicodedata.combining(c))
    _decoded = []
    try: _decoded.append(unquote(v).lower())
    except Exception: pass
    _decoded.append(html.unescape(v).lower())
    _decoded.append(_sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1),16)), v).lower())
    _decoded.append(_sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1),16)), v).lower())
    try: _decoded.append(codecs.decode(v, "rot_13").lower())
    except Exception: pass
    try: _decoded.append(unquote(unquote(unquote(v))).lower())
    except Exception: pass
    _decoded.append(_sub(r"=([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1),16)), v).lower())
    for _tok in re.findall(r"[A-Za-z0-9+/=_-]{16,200}", v):
        for _cand in (_tok, _tok + "=" * (-len(_tok) % 4)):
            try:
                _d = base64.b64decode(_cand.translate(str.maketrans("-_","+/")), validate=False).decode("utf-8", "ignore").lower()
                if _d and sum(c.isprintable() for c in _d) >= len(_d)*0.9: _decoded.append(_d[:600])
            except Exception: pass
    for _tok in re.findall(r"\b[A-Za-z2-7]{16,200}={0,6}\b", v):
        try: _decoded.append(base64.b32decode(_tok.upper() + "=" * (-len(_tok) % 8)).decode("utf-8","ignore").lower()[:600])
        except Exception: pass
    for _tok in re.findall(r"\b[0-9a-fA-F]{32,400}\b", v):
        try: _decoded.append(bytes.fromhex(_tok[:len(_tok)//2*2]).decode("utf-8","ignore").lower()[:600])
        except Exception: pass
    _spaced_hex = _sub(r"(?<=[0-9a-fA-F]{2}) (?=[0-9a-fA-F]{2}\b)", "", v)
    if _spaced_hex != v:
        for _tok in re.findall(r"\b[0-9a-fA-F]{16,400}\b", _spaced_hex):
            try: _decoded.append(bytes.fromhex(_tok[:len(_tok)//2*2]).decode("utf-8","ignore").lower()[:600])
            except Exception: pass
    if _search(r"(?:\b[0-9a-fA-F]{2}-){7,}[0-9a-fA-F]{2}\b", v):
        try: _decoded.append(bytes(int(x,16) for x in re.findall(r"[0-9a-fA-F]{2}", v)).decode("utf-8","ignore").lower()[:600])
        except Exception: pass
    _spb = _sub(r"(?<=[A-Za-z0-9+/=]{4}) (?=[A-Za-z0-9+/=]{4}\b)", "", v)
    if _spb != v:
        for _tok in re.findall(r"[A-Za-z0-9+/=_-]{16,200}", _spb):
            try:
                _d = base64.b64decode(_tok + "=" * (-len(_tok) % 4)).decode("utf-8","ignore").lower()
                if _d and sum(c.isprintable() for c in _d) >= len(_d)*0.9: _decoded.append(_d[:600])
            except Exception: pass
    if _search(r"(?:\b[0-9a-fA-F]{2}:){7,}[0-9a-fA-F]{2}\b", v):
        try: _decoded.append(bytes(int(x,16) for x in re.findall(r"[0-9a-fA-F]{2}", v)).decode("utf-8","ignore").lower()[:600])
        except Exception: pass
    _hyb = _sub(r"(?<=[A-Za-z0-9+/=])-(?=[A-Za-z0-9+/=])", "", v)
    if _hyb != v:
        for _tok in re.findall(r"[A-Za-z0-9+/=_-]{16,200}", _hyb):
            try:
                _d = base64.b64decode(_tok + "=" * (-len(_tok) % 4)).decode("utf-8","ignore").lower()
                if _d and sum(c.isprintable() for c in _d) >= len(_d)*0.9: _decoded.append(_d[:600])
            except Exception: pass
    _ox = re.findall(r"0x([0-9a-fA-F]{2})\b", v)
    if len(_ox) >= 8:
        try: _decoded.append(bytes(int(x,16) for x in _ox).decode("utf-8","ignore").lower()[:600])
        except Exception: pass
    _oct = re.findall(r"\\([0-3][0-7]{2})", v)
    if len(_oct) >= 8:
        try: _decoded.append(bytes(int(x,8) for x in _oct).decode("utf-8","ignore").lower()[:600])
        except Exception: pass
    _decoded.append(_sub(r"\\U([0-9a-fA-F]{8})", lambda m: chr(int(m.group(1),16)) if int(m.group(1),16)<0x110000 else " ", v).lower())
    _dec = re.findall(r"\b\d{2,3}\b", v)
    if len(_dec) >= 8 and all(32 <= int(x) < 127 for x in _dec):
        _decoded.append("".join(chr(int(x)) for x in _dec).lower()[:600])
    _alpha = _sub(r"[^a-z]", "", low)
    for _shift in range(1, 26):
        _tab = _CAESAR[_shift]
        if any(w in _alpha.translate(_tab) for w in ("password","secret","token","credential","passphrase")):
            _decoded.append(low.translate(_tab)[:600])
    _atb = low.translate(str.maketrans("abcdefghijklmnopqrstuvwxyz","zyxwvutsrqponmlkjihgfedcba"))
    if any(w in _sub(r"[^a-z]","",_atb) for w in ("password","secret","token","credential")):
        _decoded.append(_atb[:600])
    low = low + " \n " + " \n ".join(dict.fromkeys(d for d in _decoded if d and d != low))
    _md = _sub(r"\[([^\]]{1,80})\]\((https://[^)\s]{4,300})\)", r"\1 \2", v.lower())
    _tpl = _sub(r"\{\{\s*([a-z][a-z0-9_]{0,30})\s*\}\}", r" \1 ", _md)
    if _search(r"\{\{[^}]*\b(password|secret|token|credential|api_?key)\b", low):
        raise ValueError(field + " looks like a secret; refused")
    if "![" in v or _search(r"(<[a-z/][^>]*>|\{\{|\]\(|&(#\d+|#x[0-9a-f]+|lt|gt|quot|#39);)", _tpl):
        raise ValueError(field + " markup refused")
    if _search(r"\b(javascript|vbscript|data|file|blob)\s*:", low.replace(" ","")):
        raise ValueError(field + " scheme refused")
    leet = low.translate(str.maketrans({"4":"a","0":"o","3":"e","1":"i","5":"s","7":"t","@":"a","$":"s"}))
    despaced = _sub(r"(?<![a-z])([a-z]) (?=[a-z](?![a-z]))", r"\1", leet)
    despaced = _sub(r"(?<![a-z])([a-z]) (?=[a-z](?![a-z]))", r"\1", despaced)
    strong = ("password","passwd","passcode","passphrase","apikey","privatekey","secret",
              "token","credential","cookie","session","mnemonic","seedphrase",
              "recoverycode","verificationcode","totp","ssn","creditcard","cvv","cvc",
              "iban","authcode","accesscode","backupcode","refreshtoken","clientsecret",
              "accesstoken","authtoken","sessionid","otpcode","pincode","onetimecode","pwd","pswd","passw","pw","passwort","contrasena","senha","motdepasse","logindetails",
              "logincode","resetcode","creds","cred","login","username","combination","combo","authorization","passsword","pasword","passwrod","secert","tokne","credentail","passpharse","2facode","mfacode","passport","securityanswer",
              "awssecretaccesskey","clientid")
    weak = ("pin","seed","otp","pass","key","code","auth","verification","recovery",
            "backup","wallet","pem","mfa","2fa")
    def _lab(w): return re.escape(w) if len(w) <= 3 else r"[^a-z0-9]{0,3}".join(map(re.escape, w))
    # suffixes: plural / compound tails (passwordValue, passwords, token_code)
    suf = r"(?:s|es|value|code|key|id|hash|text|field|input|hint|answer|number|question|name)?\d{0,4}"
    if _search(r"\b(token|secret|password|session|cookie|passwordless|tokenizer)\s*:\s*(ring topology|garden party|reset instructions|morning yoga|recipe swap)?\s*(\S*\d\S*|\S{8,})", low.split(" \n ")[0]):
        # exempt phrase with appended secret-shaped value (or bare label value)
        if _search(r"\b(token|secret|password|session|cookie)\s*:\s*(ring topology|garden party|reset instructions|morning yoga|recipe swap)\s+(\S*\d\S*|\S{10,}|\S*[-_./+]\S*)", low.split(" \n ")[0]) or \
           _search(r"\b(passwordless|tokenizer)\s*:\s*\S{3,}", low.split(" \n ")[0]):
            raise ValueError(field + " looks like a secret; refused")
    vv = low.replace("vv","w")
    low = _sub(r"\b(token|secret|password|session|cookie)\s*:\s*(ring topology|garden party|reset instructions|morning yoga|recipe swap)", " ", low)
    alt = v.lower().translate(str.maketrans({"ρ":"r","λ":"l","δ":"d","σ":"s","ς":"s","α":"a","ο":"o","ε":"e","ι":"i","κ":"k","ν":"v","τ":"t","χ":"x","ω":"w","υ":"u","μ":"u","β":"b"}))
    for src in (low, leet, despaced, alt, vv, low[::-1], leet[::-1]):
        src = _sub(r"\s+", " ", src)
        src = _sub(r"\b(token|secret|password|session|cookie)\s*:\s*(ring topology|garden party|reset instructions|morning yoga|recipe swap)", " ", src)
        src = _sub(r"\b(secret|token|session|cookie|credential|seed|backup|recovery|wallet|key|pin)\s+(anniversary|photography|musician|decorating|evaluation|menu|garden|funding|singers|yoga|friendly|lime|drop|party|class|round|event|balance|date|economy|summit|west|oak|school|policy|contact|studio|design|labs|works|santa|recipe|budget|notes?|starts?|schedule|manager)", " ", src)
        src = _sub(r"\b(password\s+(manager|policy|reset)|credential\s+manager|api\s+key\s+features)(\s+(tips|help|guide|features|for|teams?|staff))*(?=\s+(?![a-z]*\d)\S|\s*$)", " ", src)
        src = _sub(r"\b(session|cookie)\s*:\s*[a-z]{3,}(?:\s+[a-z]{3,})+", " ", src)
        src = _sub(r"\b(token ring|session music|token street|session road|cookie lane|cookies)\b", " ", src)
        src = _sub(r"\b(backup|wallet|seed|key|pass)\s*:\s*(?![^ ]*\d)[a-z]{3,}(?:\s+[a-z]{3,})+", " ", src)
        src = _sub(r"\b(password|token|secret|session|cookie)(-reset|-policy|-notes)?@", "x@", src)
        src = _sub(r"/(password-reset|cookie-policy|session-notes|token)(?=/|\s|$)", "/x", src)
        src = _sub(r"\b(code|pin|auth)\s*:\s*(conduct|orange|location|required|dress|map|members|staff|policy|green|blue|red)\b(?:\s+[a-z]{2,})*", " ", src)
        src = _sub(r"(secretary|tokenizer|tokenization|monkey|donkey|turkey|hockey|passwordless|passage|passenger|compass)(?!\s*[:=])", " ", src)
        src = _sub(r"([^a-z0-9])\1{2,}", r"\1", src)
        compact = _sub(r"[^a-z0-9]", "", src)
        for w in strong:
            if w not in compact: continue
            # separator / "is" form: any value; bare-space form: secret-shaped value
            # only (digit, long, or punctuated) so "Secret Garden" stays legit.
            if _search(_lab(w) + suf + r"(?![a-z])\s*(?:is|[:=|/])\s*[\"']?\S{3,}", src) or \
               _search(_lab(w) + suf + r"(?![a-z])\s*[-\u2014\u2013>]\s*[\"']?(?=\S{3,})(?:\S*\d\S*|\S{8,})", src) or \
               _search(r"\S{3,}\s*\(\s*" + _lab(w) + suf + r"(?![a-z])\s*\)", src) or \
               _search(r"pass the word\s+(?:is\s+)?\S{3,}", src) or \
               _search(_lab(w) + suf + r"(?![a-z])(?:\s+(?:for|of|on|to|the|a|an|office|wifi|router|door|api|guests?|home|work|account|user|admin|login|site|app|server|database|network|system|device|phone|email)){1,6}\s*(?:is|:|=)\s*[\"']?(?=\S{3,})(?:\S*\d\S*|\S{8,})", src) or \
               _search(r"\S{3,}\s*[:=]\s*" + _lab(w) + suf + r"(?![a-z])", src) or \
               _search(_lab(w) + suf + r"(?![a-z])\s*[^a-z0-9\s]{1,4}\s*[\"']?(?=\S{3,})(?:\S*\d\S*|\S{5,})", src) or \
               _search(_lab(w) + suf + r"(?![a-z])(?:\s*(?:,|\b(?:the|is|a|an|my|your|equals?)\b)){0,3}\s+[\"']?(?=\S{3,})(?:\S*\d\S*|\S{4,}|\S*[-_./+]\S*)", src):
                raise ValueError(field + " looks like a secret; refused")
        for w in weak:
            if w not in compact: continue
            if _search(r"(?<![a-z])" + _lab(w) + suf + r"(?![a-z])\s*(?:is|[:=|/])\s*[\"']?(?=\S{3,})(?:\S*\d\S*|\S{6,}|\S*[-_./+]\S*)", src):
                raise ValueError(field + " looks like a secret; refused")
            if w in ("pin","otp","2fa","mfa") and _search(r"(?<![a-z])" + _lab(w) + suf + r"(?![a-z])[^a-z0-9]{1,6}\d{3,}", src):
                raise ValueError(field + " looks like a secret; refused")
    if _search(r"(?<![a-z])(seed|mnemonic)(?![a-z])(\s+[a-z]{3,}){4,}", leet.split("\n")[0]):
        raise ValueError(field + " looks like a secret; refused")
    if _search(r"\bborn\b[^0-9]{0,4}\d{4}[-/]\d{1,2}[-/]\d{1,2}", low) or _search(r"\b(login|username)\b\s*(?:is|:|=)\s*\S{3,}", low) or \
       _search(r"\bcode\s+to\s+the\s+(safe|door|gate|alarm|lockbox)\b[^a-z0-9]{0,6}(?:is\s+)?\S{3,}", low) or \
       _search(r"\bsort\s+code\b[^a-z0-9]{0,4}(?:is\s+)?\d", low) or \
       _search(r"\b(recovery|seed|mnemonic)\s+(phrase|words)\b(?:\s+[a-z]{3,}){3,}", low):
        raise ValueError(field + " looks like a secret; refused")
    if _search(r"\b(door|gate|alarm|garage|lockbox|safe|entry)\s+(code|combination|combo)\b[^a-z0-9]{0,6}(?:is\s+)?\S{3,}", low):
        raise ValueError(field + " looks like a secret; refused")
    if _search(r"\b(routing|account|swift|bic|ein|tax\s*id|maiden(\s+name)?|lock\s+(combo|combination))\b[^a-z0-9]{0,6}(?:is\s+)?(?=\S{3,})(?:\S*\d\S*|[A-Z]{6,11}\b|\S{4,})", low) and not _search(r"\b(account|routing)\s+(manager|executive|team|services|support|opening|review)\b", low):
        raise ValueError(field + " looks like a secret; refused")
    if _search(r"\b[A-Z]{2}\d{2}( [A-Z0-9]{4}){3,7}( [A-Z0-9]{1,4})?\b", v) or \
       _search(r"\b[A-Za-z]{2}\d{2}[A-Za-z0-9]{11,30}\b", v) or \
       _search(r"\b[A-Za-z]{2}\d{2}([ .\-/][A-Za-z0-9]{4}){3,7}([ .\-/][A-Za-z0-9]{1,4})?\b", v):
        raise ValueError(field + " looks like a secret; refused")
    if _search(r"\b\d{3}[-. /]\d{2}[-. /]\d{4}\b", v):
        raise ValueError(field + " looks like a secret; refused")
    for _m in re.finditer(r"(?:\d[ .\-/]?){12,24}\d", v):
        _d = _sub(r"[^0-9]", "", _m.group(0))
        for _n in range(13, min(19, len(_d)) + 1):
            for _i in range(0, len(_d) - _n + 1):
                _w = _d[_i:_i+_n]; _tot = 0
                for _j, _ch in enumerate(reversed(_w)):
                    _x = int(_ch)
                    if _j % 2 == 1: _x = _x * 2 - 9 if _x * 2 > 9 else _x * 2
                    _tot += _x
                if _tot % 10 == 0 and _w[0] in "3456":
                    raise ValueError(field + " looks like a secret; refused")
    if _search(r"[a-z][a-z0-9+.-]*://[^/\s:@]+:[^/\s@]+@", low) or \
       _search(r"(accountkey|sharedaccesssignature)\s*=", low):
        raise ValueError(field + " looks like a secret; refused")
    if _search(r"\b(bearer|basic)\s+[A-Za-z0-9._+/=-]{8,}", low):
        raise ValueError(field + " looks like a secret; refused")
    if _search(r"(-----begin|eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{4,}|\bsk[-_](live|test|proj)?[-_]?[A-Za-z0-9_-]{8,}|\b(rk|pk)_(live|test)_[A-Za-z0-9]{8,}|\bgh[pousr]_[A-Za-z0-9]{8,}|\bgithub_pat_[A-Za-z0-9_]{8,}|\b(AKIA|ASIA)[0-9A-Z]{12,}|\bxox[baprs]-[A-Za-z0-9-]{8,}|\bAIza[A-Za-z0-9_-]{10,}|\bglpat-[A-Za-z0-9_-]{8,}|\bSG\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}|\bhf_[A-Za-z0-9]{8,}|\bnpm_[A-Za-z0-9]{8,}|\bshpat_[A-Za-z0-9]{8,}|\bdop_v1_[A-Za-z0-9]{8,}|\bwhsec_[A-Za-z0-9]{8,}|\bya29\.[A-Za-z0-9_-]{8,}|\b1//0[A-Za-z0-9_-]{8,}|\b\d{8,10}:AA[A-Za-z0-9_-]{20,}|ssh-(rsa|ed25519)\s+[A-Za-z0-9+/=]{20,}|\b(0x)?[0-9a-fA-F]{64}\b|\bsk-ant-[A-Za-z0-9_-]{8,}|\bxai-[A-Za-z0-9]{16,}|\bpplx-[A-Za-z0-9]{16,}|\br8_[A-Za-z0-9]{16,}|\bsq0atp-[A-Za-z0-9_-]{16,}|\bkey-[0-9a-f]{32}\b|\bSK[0-9a-f]{32}\b|\bdckr_pat_[A-Za-z0-9_-]{16,}|\blin_api_[A-Za-z0-9]{16,}|\b(?:secret_|ntn_)[A-Za-z0-9]{16,}|\bpat[A-Za-z0-9]{14}\.[0-9a-f]{32,}|\bsbp_[0-9a-f]{32,}|\bpypi-AgEI[A-Za-z0-9_-]{16,}|\bsq0csp-[A-Za-z0-9_-]{16,}|\bshp(?:ca|pa|ss)_[A-Za-z0-9]{16,}|\bxapp-[A-Za-z0-9-]{16,}|\bEAACEdEose0cBA[A-Za-z0-9]{16,}|\bbc1[ac-hj-np-z02-9]{25,}|\b[13][a-km-zA-HJ-NP-Z1-9]{25,34}\b)", v, re.I):
        raise ValueError(field + " looks like a secret; refused")
    if _search(r"\b(passport\s*(number|no\.?|#)|driver'?s?\s+licen[cs]e|bank\s+account|routing\s+number|mother'?s?\s+maiden|security\s+(question|answer)|secret\s+question|date\s+of\s+birth|dob|gate\s+combination)\b[^a-z0-9]{0,6}(?:is\s+)?\S{3,}", low) or \
       _search(r"\b(dob|date of birth)\b[^0-9]{0,4}\d{4}[-/]\d{1,2}[-/]\d{1,2}", low):
        raise ValueError(field + " looks like a secret; refused")
    _words = re.findall(r"[a-z]{3,8}", v.lower())
    _run = _best = 0
    for _w in _words:
        _run = _run + 1 if _w in _BIP else 0; _best = max(_best, _run)
    if _best >= 11 or (len(_words) >= 11 and "@" not in v and sum(w in _BIP for w in _words[:24]) >= 10 and sum(w in _BIP for w in _words) >= len(_words) * 0.85):
        raise ValueError(field + " looks like a secret; refused")
    if _search(r"\b(?=[A-Za-z0-9]{32,}\b)(?=[^\s]*[a-z])(?=[^\s]*[A-Z])(?=[^\s]*\d)[A-Za-z0-9]{32,}\b", v) or \
       _search(r"\b(?=[A-Za-z0-9_]{32,}\b)(?=[^\s]*[a-z])(?=[^\s]*[A-Z])(?=[^\s]*\d)(?=[^\s]*_)[A-Za-z0-9_]{32,}\b", v) or \
       _search(r"\b[0-9a-f]{40}\b", v):
        raise ValueError(field + " looks like a secret; refused")
    if _search(r"[a-z][a-z0-9+.-]*://:[^/\s@]+@", low):
        raise ValueError(field + " looks like a secret; refused")
    if _search(r"(\bgsk_[A-Za-z0-9]{16,}|\bsntrys_[A-Za-z0-9_-]{16,}|\bphc_[A-Za-z0-9]{16,}|\bNRAK-[A-Za-z0-9]{16,}|\bglsa_[A-Za-z0-9_-]{16,}|\bhvs\.[A-Za-z0-9_-]{16,}|\bATATT[A-Za-z0-9_-]{16,}|\bATBB[A-Za-z0-9_-]{16,}|\bpat-na1-[A-Za-z0-9-]{16,}|\bAC[0-9a-f]{32}\b|hooks\.slack\.com/services/|\bAAAAB3NzaC1[A-Za-z0-9+/=]{16,}|\b5[1-9A-HJ-NP-Za-km-z]{50,51}\b|\b[A-Za-z0-9_-]{24,}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,}\b)", v):
        raise ValueError(field + " looks like a secret; refused")
    for _m in re.finditer(r"\b(?=[A-Za-z0-9+/]{40}\b)(?=[^\s]*[/+])(?=[^\s]*[a-z])(?=[^\s]*[A-Z])(?=[^\s]*\d)[A-Za-z0-9+/]{40}\b", v):
        raise ValueError(field + " looks like a secret; refused")
    return v

_ALIASES = {"refresh","combination","hint","answer","pass","pwd","pw","jwt","creds","cred","pswd","psw","tok","tkn","pwdx","auth","private","passwd","passcode",
 "seed","mnemonic","totp","ssn","cvv","iban","dsn","key","pin","passw","authcode",
 "2fa","mfa","verification","recovery","backup","wallet","pem"}
_ALLOW_KL = {"tokencount","secretsanta","passwordreseturl","authprovider","sessioncount","cookierecipe","wallettype","pinlocation","seedfunding","backupplan","recoveryyoga","verificationstatus","otpenabled","mfaenabled","privateroom","keyfeatures","passrate","secretary","tokenizer","tokenize","author","authorship","walletaddress",
 "authority","monkey","donkey","turkey","hockey","keyboard","keynote","keystone",
 "authprovidername","sessionduration","tokenbudget","secretsantagift","seedround",
 "privateevent","walletbalance","backupdate","familyname","fashion","fallbackurl","safari","factory",
 "passage","passenger","compass","surpass","tokenomics","passwordless","secretmenu","cookiepolicyurl","passwordpolicy","keycontact","mappin","privatenotes"}
def _guard_payload(p, depth=0, budget=None):
    if budget is None: budget = [0, 0, set(), [], []]
    budget[0] += 1
    if budget[0] > 500: raise ValueError("payload too large")
    if depth > 4:
        raise ValueError("payload nested too deep")
    if isinstance(p, (dict, list)):
        if id(p) in budget[2]: raise ValueError("shared reference refused")
        budget[2].add(id(p))
    try:
        r = _guard_inner(p, depth, budget)
    finally:
        if isinstance(p, (dict, list)): budget[2].discard(id(p))
    if depth == 0:
        _joined_all = " ".join(budget[3]).lower()
        _compact = re.sub(r"[^a-z0-9]","",_joined_all)
        _labelish = any(w in _compact for w in
                        ("password","secret","token","credential","pin","otp","seed","mnemonic","key","code","auth","wallet","backup","recovery","passphrase","totp","ssn","iban","login"))
        _words_all = re.findall(r"[a-z]{3,8}", _joined_all)
        _bipish = len(_words_all) >= 12 and sum(w in _BIP for w in _words_all) >= 10
        _digitish = len(re.sub(r"[^0-9]","",_joined_all)) >= 12
        if _labelish or _bipish or _digitish:
            _freq = {}
            for _w in _joined_all.split(): _freq[_w] = _freq.get(_w, 0) + 1
            _defill = [" ".join(w for w in part.split() if _freq.get(w.lower(), 0) < 4) for part in budget[3]]
            _frag = [x for x in budget[3] if (re.fullmatch(r"[0-9 .\-]{4,}", x.strip()) and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", x.strip())) or sum(w in _BIP for w in re.findall(r"[a-z]{3,8}", x.lower())) >= 3]
            _sets = (budget[3], list(reversed(budget[3])), budget[4] + budget[3], _defill) if _labelish else (_frag, list(reversed(_frag)))
            for parts in _sets:
                if len(parts) > 1:
                    joined = re.sub(r"\s+", " ", " ".join(parts))
                    for i in range(0, max(1, len(joined)), 900):
                        _clean(joined[i:i+1000], "field", 1000)
            # filler-separated: pair short labelish/BIP/digit parts with short others
            _short = list(dict.fromkeys(x for x in budget[3] if len(x) <= 120))[:80]
            _pairs = [0]
            for _a in _short:
                _ac = re.sub(r"[^a-z0-9]","",_a.lower())
                if any(w in _ac for w in ("password","secret","token","credential","pin","otp","seed","mnemonic","passphrase")) or \
                   sum(w in _BIP for w in re.findall(r"[a-z]{3,8}",_a.lower())) >= 4:
                    for _b in _short:
                        if _b is not _a:
                            _pairs[0] += 1
                            if _pairs[0] > 3000: break
                            _clean((_a + " " + _b)[:1000], "field", 1000)
    return r

def _guard_inner(p, depth, budget):
    if isinstance(p, dict):
        if len(p) > 40:
            raise ValueError("too many fields")
        for k, v in p.items():
            if not isinstance(k, str) or len(k) > 64:
                raise ValueError("bad field name")
            kn = unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", k).translate(_HOMO))
            kn = "".join(c for c in kn if not unicodedata.combining(c)).lower()
            kn = kn.replace("@","a").replace("$","s").replace("0","o").replace("3","e").replace("1","i").replace("4","a").replace("5","s")
            kl = re.sub(r"[^a-z0-9]", "", kn)
            klb = kl.rstrip("0123456789").rstrip("s")
            budget[4].append(k)
            comps = [c for c in re.split(r"[^a-z0-9]+|(?<=[a-z])(?=[A-Z])", k) if c]
            comps = [re.sub(r"[^a-z0-9]","",c.lower()) for c in comps]
            _rem = kl[len("secretary"):] if kl.startswith("secretary") else kl[len("tokenizer"):] if kl.startswith("tokenizer") else None
            _prefix_ok = _rem is not None and not any(x in _rem for x in ("password","secret","token","key","credential","auth","pin","otp","seed","wallet","backup","recovery"))
            if kl not in _ALLOW_KL and not _prefix_ok and (
               kl in _ALIASES or klb in _ALIASES or kl[::-1] in _ALIASES or
               kl[::-1] in ("password","secret","token","credential") or
               any(c in _ALIASES or c.rstrip("s") in _ALIASES or c in ("pass","pwd","pw","pin","jwt","key","passes","pins","keys","auths","jwts") for c in comps) or
               kl in ("pins","keys","passes","auths","jwts","recoveries","tokens") or
               kl.endswith("key") or kl.endswith("pass") or kl.endswith("pwd") or "creds" in kl or kl.startswith(("keyfile","keydata","passport","mothermaiden","doorcode","gatecode","safecode","pwdhash","passhash","seedwords","logindetails","entrycode","safecombination","lockercombination")) or kl in ("login","mothermaiden","doorcode") or kl in ("dob","dateofbirth","passportno","passportnumber","bankaccount","routingnumber","mothermaidenname","securityquestion","driverslicense","cert","certificate") or kl.endswith("password") or kl.endswith("secret") or
               kl.endswith("token") or "otp" in kl or "totp" in kl or "mfa" in kl or
               any(len(re.sub(r"[^a-z]","",w)) >= 3 and re.sub(r"[^a-z]","",w) in kl for w in _SECRET_WORDS) or
               any(w in re.sub(r"[0-9]","",kl) for w in ("password","secret","token","credential","passport"))):
                raise ValueError("secret-shaped field refused")
            if kl in _ALLOW_KL and isinstance(v, str) and re.fullmatch(r"(?=.*[a-zA-Z])(?=.*\d)\S{6,}", v.strip()):
                raise ValueError("secret-shaped field refused")
            _guard_payload(v, depth+1, budget)
    elif isinstance(p, list):
        if len(p) > 50:
            raise ValueError("list too long")
        if len(p) >= 3 and all(isinstance(x,int) and not isinstance(x,bool) and 32 <= x < 127 for x in p):
            budget[3].append("".join(chr(x) for x in p))
        if len(p) >= 4 and all(isinstance(x,int) and not isinstance(x,bool) and 0 <= x <= 9 for x in p):
            budget[3].append("".join(str(x) for x in p))
        for v in p:
            _guard_payload(v, depth+1, budget)
    elif isinstance(p, str):
        budget[1] += len(p)
        if len(p) > 20000 or budget[1] > 30000:
            raise ValueError("field too large")
        budget[3].append(p)
        for i in range(0, max(1, len(p)), 900):
            _clean(p[i:i+1000], "field", 1000)
    elif isinstance(p, bool) or p is None:
        pass
    elif isinstance(p, int):
        if p.bit_length() > 63: raise ValueError("number too large")
        budget[3].append(str(p))
    elif isinstance(p, float):
        if not math.isfinite(p): raise ValueError("bad number")
        budget[3].append(repr(p))
    else:
        raise ValueError("bad field type")

def _phone(v, field="phone"):
    v = _clean(v, field, 32)
    v = re.sub(r";phone-context=[^;\s]+", "", v, flags=re.I)
    v = re.sub(r"[\s().-]", "", v)
    if re.fullmatch(r"[2-9]\d{9}", v): v = "+1" + v
    if v.startswith("00"):
        v = "+" + v[2:]
    if not v.isascii() or not _PHONE.match(v):
        raise ValueError(field + " must be E.164 (+countrycode...)")
    return v

def _email(v):
    v = _clean(v, "email", 254).lower()
    if not v.isascii() or "%" in v or ".." in v or v.split("@")[0].strip(".") != v.split("@")[0] or not _EMAIL.match(v):
        raise ValueError("bad email")
    return v

def _url(v, field="url"):
    v = _clean(v, field, 500)
    if not v.isascii() or not _URL.match(v) or "@" in v.split("/")[2] or \
       re.search(r"%(0[0-9a-f]|1[0-9a-f]|5c|2f)", v, re.I) or ("#" in v and re.search(r"(=|token|secret|password)", v.split("#",1)[1], re.I)) or \
       re.search(r"%(?![0-9a-fA-F]{2})", v) or re.search(r"%2e%2e", v, re.I) or \
       re.search(r"[?&](next|redirect|redirect_uri|redirect_url|return|return_url|return_to|callback|callback_url|url|continue|continue_url|dest|destination|dest_url|target_url|goto|forward)=(https?(%3a|:)|//|%2f%2f)", v, re.I) or \
       re.search(r"[?&][^=&]*(token|secret|password|passwd|pwd|auth|session|credential|apikey|api-key|awsaccesskeyid|accesskey|sig|signature)[^=&]*=", unquote(v), re.I) or \
       re.search(r"/(token|secret|password|auth|session|credential)(/|$)", v, re.I) or \
       any(c in v for c in '<>"`\\${} '):
        raise ValueError(field + " must be a plain https URL")
    v = v.replace("://"+v.split("/")[2], "://"+v.split("/")[2].rstrip("."), 1) if v.split("/")[2].endswith(".") else v
    hostport = v.split("/")[2]
    host, _, port = hostport.partition(":")
    if not _HOST.match(host) or "xn--" in host.lower() or host in ("localhost",) or re.fullmatch(r"\d+\.\d+\.\d+\.\d+", host) or (port and not (port.isdigit() and 1 <= int(port) <= 65535)):
        raise ValueError(field + " must be a plain https URL")
    return v

def _esc(v):
    return v.replace("\\","\\\\").replace("\n","\\n").replace(",","\\,").replace(";","\\;")

def _fold(line):
    out, cur = [], ""
    for ch in line:
        if len((cur+ch).encode()) > 73:
            out.append(cur); cur = " " + ch
        else:
            cur += ch
    out.append(cur)
    return "\r\n".join(out)

def _card_fields(p):
    name = _clean(p.get("name",""), "name", 120)
    if not name:
        raise ValueError("name required")
    f = {"name": name}
    for k, cap in (("org",120),("title",120),("note",300),("address",200),("nickname",80)):
        if p.get(k):
            f[k] = _clean(p[k], k, cap)
    if p.get("phone"):
        f["phone"] = _phone(p["phone"])
    if p.get("email"):
        f["email"] = _email(p["email"])
    if p.get("url"):
        f["url"] = _url(p["url"])
    if p.get("booking_url"):
        f["booking_url"] = _url(p["booking_url"], "booking_url")
    if p.get("phone_ext"):
        if not p.get("phone"): raise ValueError("phone_ext requires phone")
        ext = str(p["phone_ext"]).strip()
        if not ext.isdigit() or len(ext) > 6:
            raise ValueError("phone_ext must be digits")
        f["phone_ext"] = ext
    _known = {"name","org","title","note","address","nickname","phone","email","url","booking_url","phone_ext","pills"}
    f["_ignored"] = sorted(k for k in p if k not in _known)
    return f

def _vcard_build(p):
    f = _card_fields(p)
    lines = ["BEGIN:VCARD","VERSION:4.0","FN:"+_esc(f["name"])]
    if f.get("org"): lines.append("ORG:"+_esc(f["org"]))
    if f.get("title"): lines.append("TITLE:"+_esc(f["title"]))
    if f.get("nickname"): lines.append("NICKNAME:"+_esc(f["nickname"]))
    if f.get("phone"): lines.append("TEL;VALUE=uri:tel:"+f["phone"]+(";ext="+f["phone_ext"] if f.get("phone_ext") else ""))
    if f.get("email"): lines.append("EMAIL:"+f["email"])
    if f.get("url"): lines.append("URL:"+f["url"])
    if f.get("booking_url"): lines.append("URL;TYPE=booking:"+f["booking_url"])
    if f.get("address"): lines.append("ADR:;;"+_esc(f["address"])+";;;;")
    if f.get("note"): lines.append("NOTE:"+_esc(f["note"]))
    lines.append("END:VCARD")
    text = "\r\n".join(_fold(l) for l in lines) + "\r\n"
    return {"vcard": text, "fields": sorted(k for k in f if not k.startswith("_")),
            "ignored_fields": f.get("_ignored", []), "bytes": len(text.encode()),
            "exported": False, "note": "text only; saving/sharing is the client action"}

def _unescape(val):
    out, i = [], 0
    while i < len(val):
        if val[i] == "\\" and i+1 < len(val):
            n = val[i+1]
            out.append({"n":" ","N":" ",",":",",";":";","\\":"\\"}.get(n, n)); i += 2
        else:
            out.append(val[i]); i += 1
    return "".join(out)

def _vcard_parse(p):
    raw = p.get("vcard","")
    if not isinstance(raw, str) or len(raw) > 20000:
        raise ValueError("vcard text required (<=20000 chars)")
    raw = unicodedata.normalize("NFKC", raw).lstrip("\ufeff")
    if re.search(r"\r(?!\n)", raw):
        raise ValueError("bare CR in vCard refused")
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069\u200b-\u200f\ufeff]", raw):
        raise ValueError("control character in vCard refused")
    if re.search(r"(?m)^[A-Za-z0-9-]{1,20}\r?\n[ \t][^:\r\n]*:", raw):
        raise ValueError("folded vCard property name refused")
    lines = re.sub(r"\r\n[ \t]|\n[ \t]", "", raw.replace("\r\n", "\n")).split("\n")
    if len(lines) > 100 or any(len(l) > 5000 for l in lines):
        raise ValueError("vCard too large")
    lines = [l.strip() for l in lines if l.strip()]
    if not lines or lines[0].upper() != "BEGIN:VCARD" or lines[-1].upper() != "END:VCARD":
        raise ValueError("not a vCard (BEGIN/END missing)")
    if len(lines) < 4 or not lines[1].upper().startswith("VERSION:"):
        raise ValueError("vCard VERSION must follow BEGIN")
    out, seen = {}, []
    for l in lines[1:-1]:
        if ":" not in l:
            raise ValueError("malformed vCard line")
        key, val = l.split(":",1)
        if '"' in key:
            raise ValueError("quoted vCard parameter refused")
        params = [x.strip() for x in key.split(";")[1:]]
        if len([x for x in params if re.fullmatch(r"CHARSET=UTF-8", x, re.I)]) > 1:
            raise ValueError("duplicate vCard parameter refused")
        if any(re.match(r"ENCODING\s*=", x, re.I) for x in params):
            raise ValueError("encoded vCard property refused")
        params = [x for x in params if not re.fullmatch(r"CHARSET=UTF-8", x, re.I)]
        if len(params) != len({x.split("=")[0].upper() for x in params}):
            raise ValueError("duplicate vCard parameter refused")
        for x in params:
            m = re.fullmatch(r"(VALUE|TYPE|PREF|LANGUAGE|PID|PHONE-CONTEXT)=([A-Za-z0-9,_+.-]{1,32})", x, re.I)
            if not m or (m.group(1).upper() == "VALUE" and m.group(2).lower() not in ("text","uri")) or \
               (m.group(1).upper() == "PREF" and not (m.group(2).isdigit() and 1 <= int(m.group(2)) <= 100)) or \
               (m.group(1).upper() == "TYPE" and not all(t.lower() in ("work","home","cell","voice","internet","pref","main","fax","pager","text","video","jpeg","png","gif","booking") for t in m.group(2).split(","))) or \
               (m.group(1).upper() == "PID" and not m.group(2).isdigit()):
                raise ValueError("unsupported vCard parameter refused")
        key = key.split(";")[0].upper()
        if "." in key:
            _grp = key.split(".",1)[0]
            if not _grp: raise ValueError("empty vCard group refused")
            if any(re.sub(r"[^a-z]","",w) in re.sub(r"[^a-z]","",_grp.lower()) for w in _SECRET_WORDS + ("auth",) if len(re.sub(r"[^a-z]","",w)) >= 3):
                raise ValueError("secret-shaped vCard group refused")
            key = key.rsplit(".",1)[1]  # grouped prop: parse by real name
        if not re.fullmatch(r"[A-Z0-9-]{1,32}", key):
            raise ValueError("bad vCard property name")
        kn = re.sub(r"[^a-z]","",key.lower())
        if kn in ("key","xkey","xapikey","xprivatekey","xauth") or \
           any(re.sub(r"[^a-z]","",w) in kn for w in _SECRET_WORDS):
            raise ValueError("secret-shaped vCard property refused")
        if key in ("BEGIN","END"):
            raise ValueError("nested/concatenated vCard refused")
        if key in ("LOGO","SOUND","KEY","SOURCE","XML"):
            raise ValueError("data-bearing vCard property refused")
        if key == "PHOTO":
            if not val.strip().lower().startswith("https://"):
                raise ValueError("data-bearing vCard property refused")
            seen.append(key); _url(val.strip()); continue
        if key == "CLASS":
            seen.append(key); _clean(_unescape(val), "class", 40); continue
        if key in ("BDAY","GEO","ANNIVERSARY","UID","IMPP","REV","PRODID","GENDER","CONTACT-URI","CREATED","LANGUAGE","PRONOUNS","SOCIALPROFILE","EXPERTISE","INTEREST") or key.startswith("X-"):
            seen.append(key); _clean(_unescape(val), key.lower(), 500); continue
        if key not in ("FN","N","NICKNAME","CATEGORIES","TZ","LANG","ROLE","ORG","TITLE","TEL","EMAIL","URL","ADR","NOTE","VERSION"):
            raise ValueError("unsupported vCard property refused")
        # VALUE/TYPE semantics
        for x in params:
            pn, pv = x.split("=",1)
            if pn.upper() == "VALUE" and ((key in ("FN","N","ORG","TITLE","NOTE","ADR","NICKNAME","CATEGORIES","TZ","LANG","ROLE") and pv.lower() != "text") or
               (key in ("TEL","EMAIL","URL") and pv.lower() not in ("text","uri"))):
                raise ValueError("vCard VALUE mismatch refused")
            if pn.upper() == "TYPE" and key not in ("TEL","EMAIL","ADR","URL"):
                raise ValueError("vCard TYPE mismatch refused")
        if key in seen and key in ("FN","N","VERSION","ORG","TITLE","ADR","TZ","LANG","ROLE","NICKNAME"):
            raise ValueError("duplicate vCard property refused")
        seen.append(key)
        if key == "VERSION":
            if val.strip() not in ("2.1","3.0","4.0"):
                raise ValueError("unsupported vCard VERSION")
            continue
        raw_val = val
        val = _clean(_unescape(val), key.lower(), 500)
        if key == "FN": out["name"] = val
        elif key == "N": out.setdefault("name", " ".join(x for x in val.replace(";"," ").split() if x))
        elif key in ("NICKNAME","CATEGORIES","TZ","LANG","ROLE"): out[key.lower()] = val
        elif key == "ORG": out.setdefault("org", val)
        elif key == "TITLE": out["title"] = val
        elif key == "TEL":
            _parts = re.split(r";ext=", val[4:] if val.lower().startswith("tel:") else val, flags=re.I)
            ph = _phone(_parts[0])
            if len(out.get("phones",[])) >= 5: raise ValueError("too many TEL")
            out.setdefault("phone", ph)
            if ph not in out.get("phones", []): out.setdefault("phones", []).append(ph)
            if len(_parts) > 2: raise ValueError("duplicate TEL ext refused")
            if len(_parts) > 1:
                if not _parts[1].isdigit() or len(_parts[1]) > 6: raise ValueError("bad TEL ext")
                out.setdefault("phone_ext", _parts[1])
        elif key == "EMAIL":
            if len(out.get("emails",[])) >= 5: raise ValueError("too many EMAIL")
            em = _email(val[7:] if val.lower().startswith("mailto:") else val)
            if em in out.get("emails", []): raise ValueError("duplicate EMAIL refused")
            out.setdefault("email", em); out.setdefault("emails", []).append(em)
        elif key == "URL":
            u = _url(val)
            if any(x.upper() == "TYPE=BOOKING" for x in params): out["booking_url"] = u
            if u in out.get("urls", []) and "booking_url" not in out: raise ValueError("duplicate URL refused")
            if len(out.get("urls",[])) >= 5: raise ValueError("too many URL")
            out.setdefault("url", u); out.setdefault("urls", []).append(u)
        elif key == "ADR":
            segs, cur, i = [], "", 0
            while i < len(raw_val):
                if raw_val[i] == "\\" and i+1 < len(raw_val):
                    cur += raw_val[i:i+2]; i += 2
                elif raw_val[i] == ";":
                    segs.append(cur); cur = ""; i += 1
                else:
                    cur += raw_val[i]; i += 1
            segs.append(cur)
            if len(segs) > 7: raise ValueError("bad ADR arity")
            parts = [x for x in (_unescape(x) for x in segs) if x.strip()]
            if parts: out["address"] = _clean(", ".join(parts), "address", 200)
        elif key == "NOTE": out["note"] = (out["note"] + " " + val) if "note" in out else val
    if "VERSION" not in seen:
        raise ValueError("vCard VERSION missing")
    if not out.get("name"):
        raise ValueError("vCard FN missing")
    return {"card": out, "properties": seen, "imported": False}

def _bookish(url):
    host = url.split("/")[2].split(":")[0].lower()
    path = unquote(url.split("/",3)[3].split("?")[0].lower()) if url.count("/") > 2 else ""
    segs = [x for x in re.split(r"[^a-z]+", path) if x]
    qpairs = [x.split("=",1) for x in unquote(url.lower().split("?",1)[1]).split("&")] if "?" in url else []
    if any(re.sub(r"[^a-z]","",q[0]).startswith(("cancel","terms","privacy","unsubscribe","delete","remove","void","reschedule","manage")) or (len(q) > 1 and q[1].strip() in ("cancel","cancelbooking","delete","remove")) for q in qpairs if q):
        return False
    if any(x.startswith(("cancel","terms","policy","privacy","unsubscribe","delete","remove","void","reschedule","manage")) or x in ("club","review","reviews","store","shop") for x in segs):
        return False
    if host in ("calendly.com","cal.com") or host.endswith((".calendly.com",".cal.com")):
        return True
    if host.split(".")[0] in ("book","booking","appointments","reservations","schedule","scheduling"):
        return not segs or any(x in ("book","booking","bookings","booknow","appointment","appointments","reserve","reservation","reservations","schedule","scheduling") for x in segs) or len(segs) <= 1
    return any(x in ("book","booking","bookings","booknow","appointment","appointments",
              "reservation","reservations","scheduling","schedule","reserve") for x in segs)

def _cancelish(url):
    dec = unquote(unquote(url.lower()))
    dec = dec.split("#",1)[0]
    rest = dec.split("://",1)[1].split("/",1)[1] if "://" in dec and "/" in dec.split("://",1)[1] else ""
    path, _, query = rest.partition("?")
    segs = [x for x in re.split(r"[^a-z]+", path) if x]
    if any(x.startswith(("cancel","terms","privacy","unsubscribe","delete","remove","void","reschedule","manage")) for x in segs):
        return True
    for q in query.split("&"):
        if not q: continue
        k, _, val = q.partition("=")
        kk = re.sub(r"[^a-z]","",k)
        if kk.startswith(("cancel","privacy","unsubscribe","delete","remove","void","reschedule")):
            return True
        if kk.startswith(("terms","manage")) and val.strip() not in ("accepted","agree","agreed","yes","1","true","on"):
            return True
        if any(x.startswith(("cancel","delete","remove","void","reschedule","manage")) for x in re.split(r"[^a-z]+", val) if x):
            return True
    return False

def _pill(kind, f, p):
    scheme, label = _PILLS[kind]
    href, needs = None, None
    if kind == "call" and f.get("phone"): href = "tel:"+f["phone"]
    elif kind == "message" and f.get("phone"): href = "sms:"+f["phone"]
    elif kind == "whatsapp" and f.get("phone"): href = "https://wa.me/"+f["phone"][1:]
    elif kind == "email" and f.get("email"): href = "mailto:"+f["email"]
    elif kind == "website" and f.get("url"): href = f["url"]
    elif kind == "book" and f.get("booking_url") and not _cancelish(f["booking_url"]):
        href = f["booking_url"]  # explicit booking_url is authoritative evidence
    elif kind == "book" and f.get("url") and _bookish(f["url"]):
        href = f["url"]
    elif kind == "directions" and f.get("address"):
        href = scheme + quote(f["address"], safe="")
    elif kind == "save_contact" and any(f.get(k) for k in ("phone","email","url","address","booking_url")):
        href = "data:text/vcard;charset=utf-8," + quote(_vcard_build(p)["vcard"])
    elif kind == "share": href, needs = None, "share_sheet"
    else:
        needs = {"call":"phone","message":"phone","whatsapp":"phone",
                 "email":"email","website":"url","book":"url",
                 "directions":"address","share":"share_sheet",
                 "save_contact":"contact_field"}.get(kind)
        if kind == "book" and f.get("booking_url"): needs = "valid_booking_url"
        elif kind == "book" and f.get("url"): needs = "booking_url"
    return {"kind": kind, "label": label, "href": href,
            "enabled": href is not None, "verified": False,
            "needs": needs, "executes": False}

def _pills(p):
    f = _card_fields(p)
    want = p["pills"] if "pills" in p else ["call","message","whatsapp","email","website",
                              "directions","book","save_contact","share"]
    if not isinstance(want, list) or len(want) > len(_PILLS):
        raise ValueError("pills must be a list of known kinds")
    pills, seen = [], set()
    for k in want:
        k = str(k).lower().strip() if isinstance(k, str) else k
        if not isinstance(k, str) or k not in _PILLS:
            raise ValueError("unknown pill")
        if k in seen:
            continue
        seen.add(k); pills.append(_pill(k, f, p))
    return {"business": f["name"], "pills": pills, "ignored_fields": f.get("_ignored", []),
            "note": "plan only; tapping/sending is the client action"}

def _verify_fallback(p):
    """Honest routing: a channel is usable only as claimed; verified
    requires named external proof, which we do not perform."""
    chans = p.get("channels")
    if not isinstance(chans, list) or not chans or len(chans) > 9:
        raise ValueError("channels list required")
    by, refs = {}, set()
    for c in chans:
        if not isinstance(c, dict):
            raise ValueError("channel must be an object")
        _guard_payload(c)
        kind = str(c.get("kind","")).lower().strip()
        if not isinstance(kind, str) or kind not in _PILLS:
            raise ValueError("unknown channel kind")
        status = str(c.get("status","unverified")).lower().strip()
        if status not in ("verified","self_asserted","unverified","unavailable"):
            raise ValueError("bad channel status")
        if kind in by:
            raise ValueError("duplicate channel refused")
        proof = c.get("proof")
        method = str(proof.get("method","")).lower().strip() if isinstance(proof, dict) else ""
        ref = proof.get("reference").strip() if isinstance(proof, dict) and isinstance(proof.get("reference"), str) else ""
        compat = {"carrier_lookup": ("call","message","whatsapp"),
                  "domain_dns": ("email","website","book"),
                  "otp_challenge": ("call","message","whatsapp","email"),
                  "registry": ("call","message","whatsapp","email","website","book")}
        issuer = proof.get("issuer") if isinstance(proof, dict) else None
        subject = proof.get("subject") if isinstance(proof, dict) else None
        generic = {"aaa","bbb","abc","xyz","self","test","fake","anyone","example","issuer","subject","unknown","none","carrier-x"}
        try:
            _exps = proof.get("expires_at") if isinstance(proof, dict) else None
            _exp = None
            if isinstance(_exps, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2})?(Z|[+-]\d{2}:?\d{2})?)?", _exps.strip()):
                _dt = datetime.datetime.fromisoformat(_exps.strip().replace("Z","+00:00"))
                _exp = _dt.date()
                if "T" in _exps or " " in _exps.strip():
                    _now = datetime.datetime.now(_dt.tzinfo) if _dt.tzinfo else datetime.datetime.now()
                    if _dt <= _now: _exp = None
            exp_ok = _exp is not None and datetime.date.today() <= _exp <= datetime.date.today() + datetime.timedelta(days=3653)
        except Exception:
            exp_ok = False
        subj_ok = isinstance(subject, str) and len(subject.strip()) >= 3 and subject.strip().lower() not in generic and any(c.isalnum() for c in subject)
        if subj_ok and kind in ("call","message","whatsapp"):
            subj_ok = len(re.sub(r"\D","",subject)) >= 7
        if subj_ok and kind in ("email","website","book"):
            subj_ok = bool(re.search(r"[A-Za-z0-9-]+\.[A-Za-z]{2,}", subject))
        _targets = [c[k] for k in ("value","target","address","phone","email","url") if isinstance(c.get(k), str) and c[k].strip()]
        target = _targets[0] if _targets else None
        if subj_ok and not target:
            subj_ok = False  # proof must bind to a named channel target
        if subj_ok and target:
            if kind in ("call","message","whatsapp"):
                _sd = re.sub(r"\D","",subject)
                subj_ok = len(_sd) >= 10 and all(re.sub(r"\D","",t) == _sd for t in _targets)
            elif kind in ("email","website","book"):
                def _dom(x):
                    x = x.strip().lower()
                    if "://" in x:
                        _rest = x.split("://",1)[1]
                        x = _rest.split("/")[0].split("@")[-1]
                    else:
                        x = x.split("@")[-1].split("/")[0]
                    return re.sub(r"^www\.","", x.split(":")[0])
                if kind == "email":
                    subj_ok = "@" in subject and all(t.strip().lower() == subject.strip().lower() for t in _targets)
                elif "@" in subject:
                    subj_ok = all(_dom(t) == _dom(subject) for t in _targets)
                else:
                    subj_ok = all(_dom(t) == _dom(subject) or _dom(t).endswith("." + _dom(subject)) for t in _targets) and "." in _dom(subject)
            else:
                _norm = lambda x: re.sub(r"[^a-z0-9]","",x.lower())
                subj_ok = _norm(subject) == _norm(target)
        proof_keys_ok = isinstance(proof, dict) and set(proof) <= {"method","reference","issuer","subject","expires_at"}
        ref_ok = re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{15,119}", ref) is not None and \
            any(ch.isdigit() for ch in ref) and any(ch.isalpha() for ch in ref) and \
            len(set(ref.lower())) >= 8 and not re.search(r"(fake|test|password|example|123456|abcdef|a1a1|madeup|fabricat|sample|demo|placeholder)", ref, re.I) and \
            "://" not in ref and not ref.lower().startswith("www.")
        proof_ok = proof_keys_ok and kind in compat.get(method, ()) and isinstance(issuer, str) and len(issuer.strip()) >= 4 and len(set(re.sub(r"[^a-z0-9]","",issuer.lower()))) >= 3 and issuer.strip().lower() not in generic and not re.search(r"\b(test|fake|fabricat\w*|madeup|example|sample|demo|unknown|self)\b", issuer, re.I) and any(c.isalnum() for c in issuer) and subj_ok and exp_ok and ref_ok
        ref_norm = re.sub(r"[^a-z0-9]", "", ref.lower())
        pair = (kind, str(issuer).strip().lower(), str(subject).strip().lower())
        if ref_norm and ref_norm in refs:
            proof_ok = False  # reference reuse across channels, any status/order
        if proof_ok and pair in refs:
            proof_ok = False
        if ref_norm and ref_ok: refs.add(ref_norm)
        if proof_ok: refs.add(pair)
        claimed = status
        if status == "verified":
            # Fabricated proof cannot be distinguished: never report
            # "verified"; at best the caller named structured proof.
            status = "proof_named" if proof_ok else "self_asserted"
        by[kind] = {"kind": kind, "status": status,
                    "proof_named": bool(proof_ok and claimed == "verified"),
                    "claim_downgraded": bool(claimed == "verified"),
                    "proof_checked": False, "verified_by_us": False}
    prefer = str(p.get("prefer") or next(iter(by))).lower().strip()
    if not isinstance(prefer, str) or prefer not in _PILLS:
        raise ValueError("bad prefer")
    order = [prefer] + _FALLBACK.get(prefer, [])
    meta = ("save_contact","share")
    if prefer not in meta:
        order = [k for k in order if k not in meta]
    rank = {"proof_named":2,"self_asserted":2,"unverified":1,"unavailable":0}  # unchecked proof never outranks self-asserted
    tried = [{"kind":k,"result":("not_offered" if k not in by else
              "unavailable" if by[k]["status"]=="unavailable" else "considered")} for k in order]
    avail = [(i,k) for i,k in enumerate(order) if k in by and by[k]["status"] != "unavailable"]
    chosen = None
    if avail:
        if avail[0][1] == prefer and rank[by[prefer]["status"]] >= 2:
            chosen = by[prefer]
        else:
            i,k = max(avail, key=lambda t: (rank[by[t[1]]["status"]], -t[0]))
            chosen = by[k]
        for t in tried:
            if t["kind"] == chosen["kind"]: t["result"] = "chosen"
    return {"prefer": prefer, "chosen": chosen, "tried": tried,
            "fallback_used": bool(chosen and chosen["kind"] != prefer),
            "trust_downgrade": bool(chosen and ((prefer in by and
                rank[chosen["status"]] < rank[by[prefer]["status"]]) or
                (prefer not in by or by[prefer]["status"]=="unavailable") and rank[chosen["status"]] < 2)),
            "honest_note": "proof_named means caller named structured proof; "
                           "we did not check it or verify identity/channel ownership"}

_REFUSED_ALIASES = {"send_message","send_sms","message","sms","dial_number","call",
 "pay_now","payment","book_appointment","booking","verify","identity_check",
 "import","export","scrape_contacts","upload_contacts","send_email","email_now",
 "whatsapp_now","open_whatsapp","share_now","dial_now","send_now","sendnow",
 "text_now","textnow","call_me","checkout","authenticate","paynow","booknow"}
def silenttech_action(action, payload=None):
    if not isinstance(action, str) or len(action) > 64:
        raise ValueError("unknown action")
    action = re.sub(r"[\s-]+", "_", str(action or "").translate(_HOMO).lower().strip())
    action = action.translate(str.maketrans({"3":"e","4":"a","0":"o","1":"i","5":"s"}))
    if action in _REFUSED_ALIASES or action.replace("_","") in {a.replace("_","") for a in _REFUSED_ALIASES}:
        raise ValueError(action + " refused: plan/guard only, no execution")
    p = payload or {}
    if not isinstance(p, dict):
        raise ValueError("payload must be an object")
    _guard_payload(p)
    if action in _REFUSED:
        raise ValueError(action + " refused: plan/guard only, no execution")
    if action == "catalog":
        return {"version": VERSION, "pills": {k: v[1] for k,v in _PILLS.items()},
                "fallback": _FALLBACK, "external": "identity/channel verification",
                "caution": "Silent Tech lead is a claim, not proof; native subset only"}
    if action == "vcard_build": return _vcard_build(p)
    if action == "vcard_parse": return _vcard_parse(p)
    if action == "vcard_validate":
        r = _vcard_parse(p)
        return {"valid": True, "properties": r["properties"],
                "has_contact": any(k in r["card"] for k in ("phone","email","url"))}
    if action == "interaction_pills": return _pills(p)
    if action == "verify_fallback": return _verify_fallback(p)
    raise ValueError("unknown action")
