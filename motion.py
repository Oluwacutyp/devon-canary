"""Devon motion + programmatic video studio (lane-motion-video).

Original stdlib implementation mined from 20 motion/video repos
(see docs/MOTION_MINING.md for per-repo used/rejected). No heavy deps:
easing/spring math, a deterministic frame-at-time timeline compiler
(scenes -> captions/kinetic words/audio pattern/shot list), Devon Home
avatar pose, and the CSS/JS that app.py splices in at three markers.
Export is honest: browser WebM via canvas.captureStream+MediaRecorder
when the browser supports it, plus JSON/SRT/VTT/PNG downloads.
There is no server MP4 renderer and none is claimed.
"""
import copy
import html as _html
import math
import unicodedata
import re

# ---------------------------------------------------------------- easing
def _clamp01(t):
    return 0.0 if t < 0 else 1.0 if t > 1 else float(t)

EASINGS = {
    "linear": lambda t: t,
    "power2-out": lambda t: 1 - (1 - t) ** 3,
    "power3-inout": lambda t: 4 * t ** 3 if t < .5 else 1 - (-2 * t + 2) ** 3 / 2,
    "expo-out": lambda t: 1.0 if t >= 1 else 1 - 2 ** (-10 * t),
    "back-out": lambda t: 1 + 2.70158 * (t - 1) ** 3 + 1.70158 * (t - 1) ** 2,
    "elastic-out": lambda t: (0.0 if t == 0 else 1.0 if t == 1 else
                              2 ** (-10 * t) * math.sin((t * 10 - .75) * (2 * math.pi / 3)) + 1),
    "bounce-out": lambda t: _bounce(t),
    "sine-inout": lambda t: -(math.cos(math.pi * t) - 1) / 2,
}

def _bounce(t):
    n, d = 7.5625, 2.75
    if t < 1 / d: return n * t * t
    if t < 2 / d: t -= 1.5 / d; return n * t * t + .75
    if t < 2.5 / d: t -= 2.25 / d; return n * t * t + .9375
    t -= 2.625 / d; return n * t * t + .984375

def ease(name, t):
    if name not in EASINGS:
        raise ValueError(f"unknown easing {name!r}")
    return EASINGS[name](_clamp01(t))

def spring(t, stiffness=170.0, damping=22.0, mass=1.0, reduced=False):
    """Analytic damped-spring step response 0->1 (Motion/GSAP shape).

    Under-damped springs overshoot then settle; reduced motion is instant.
    """
    if reduced:
        return 1.0
    if t <= 0:
        return 0.0
    w = math.sqrt(max(1.0, stiffness) / max(.01, mass))
    zeta = damping / (2 * math.sqrt(max(1.0, stiffness) * max(.01, mass)))
    if zeta >= 1:  # critically/over damped: no overshoot
        return 1 - math.exp(-w * t) * (1 + w * t)
    wd = w * math.sqrt(1 - zeta * zeta)
    return 1 - math.exp(-zeta * w * t) * (
        math.cos(wd * t) + (zeta * w / wd) * math.sin(wd * t))

def stagger(n, each=0.06, origin="start"):
    """Per-item delays; origin start|end|center|edges (GSAP stagger)."""
    n = max(0, int(n))
    if origin == "end":
        return [round((n - 1 - i) * each, 6) for i in range(n)]
    if origin == "center":
        mid = (n - 1) / 2
        return [round(abs(i - mid) * each, 6) for i in range(n)]
    if origin == "edges":
        mid = (n - 1) / 2
        return [round((mid - abs(i - mid)) * each, 6) for i in range(n)]
    return [round(i * each, 6) for i in range(n)]

# ---------------------------------------------------------------- styles
# 15 original presets named for the mg-styles-15 style families; palettes
# and kinetic behaviour are ours, no assets or prompts copied.
_ST = [
    ("line-boil", "Frame-by-frame line boil", ["#fff7e6", "#1c1917", "#f59e0b"], "wobble"),
    ("isometric", "Isometric 2.5D city", ["#e0f2fe", "#0369a1", "#facc15"], "rise"),
    ("flat-vector", "Flat vector pop", ["#fef9c3", "#7c3aed", "#ec4899"], "pop"),
    ("line-art", "One-line art", ["#fafaf9", "#292524", "#a8a29e"], "draw"),
    ("soft-3d", "Soft 3D render", ["#ede9fe", "#8b5cf6", "#f9a8d4"], "float"),
    ("shape-morph", "Shape morph", ["#ecfeff", "#0891b2", "#f97316"], "morph"),
    ("sticker", "Sticker explainer", ["#fff1f2", "#e11d48", "#fbbf24"], "pop"),
    ("hud", "Cyberpunk HUD", ["#0f172a", "#22d3ee", "#f472b6"], "scan"),
    ("collage", "Collage cut-out", ["#fef3c7", "#b45309", "#065f46"], "slide"),
    ("aurora-glass", "Aurora glassmorphism", ["#f5f3ff", "#7c3aed", "#22d3ee"], "float"),
    ("bauhaus", "Geometric Bauhaus", ["#fffbeb", "#dc2626", "#1d4ed8"], "slide"),
    ("synthwave", "80s synthwave VHS", ["#1e1b4b", "#ec4899", "#22d3ee"], "scan"),
    ("pixel", "Pixel art", ["#111827", "#a3e635", "#facc15"], "step"),
    ("liquid", "Liquid motion", ["#eff6ff", "#2563eb", "#2dd4bf"], "morph"),
    ("variety-captions", "Variety captions 9:16", ["#fdf4ff", "#a21caf", "#f59e0b"], "pop"),
]
STYLES = [{"id": i, "label": l, "palette": p, "kinetic": k} for i, l, p, k in _ST]
_STYLE = {s["id"]: s for s in STYLES}

SHOTS = {  # video-shotcraft shape: named shot -> camera move
    "wide": "slow push-in", "closeup": "gentle handheld drift",
    "top": "overhead slide", "orbit": "180 orbit", "tracking": "lateral track",
    "macro": "rack focus pull", "hero": "low-angle rise",
}

# ---------------------------------------------------------------- audio
# Tone.js shape, original code: a transport (bpm/bars) scheduling
# kick/hat/bass/chord/melody events the browser plays with WebAudio.
_ROOTS = [220.0, 174.61, 196.0, 164.81]           # Am F G E
_SCALE = [0, 3, 5, 7, 10, 12, 15]

def audio_pattern(bpm=90, duration=8.0):
    bpm = max(40, min(200, float(bpm)))
    spb = 60.0 / bpm
    events, bar = [], 0
    while bar * 4 * spb < duration:
        root, t0 = _ROOTS[bar % 4], bar * 4 * spb
        for semi in (0, 3, 7):
            events.append({"t": round(t0, 3), "kind": "chord",
                           "freq": round(root * 2 ** (semi / 12), 2),
                           "dur": round(4 * spb, 3), "gain": .07})
        for beat in range(4):
            bt = t0 + beat * spb
            events.append({"t": round(bt, 3), "kind": "kick", "freq": 58,
                           "dur": .16, "gain": .5})
            events.append({"t": round(bt + spb / 2, 3), "kind": "hat",
                           "freq": 6800, "dur": .04, "gain": .12})
            if beat in (0, 2):
                events.append({"t": round(bt, 3), "kind": "bass",
                               "freq": round(root / 2, 2), "dur": round(spb, 3),
                               "gain": .3})
            semi = _SCALE[(bar * 4 + beat * 2) % len(_SCALE)]
            events.append({"t": round(bt + spb / 2, 3), "kind": "melody",
                           "freq": round(root * 2 * 2 ** (semi / 12), 2),
                           "dur": round(spb / 2, 3), "gain": .14})
        bar += 1
    return [e for e in events if e["t"] < duration]

# ---------------------------------------------------------------- timeline

_ENCLOSED = {}
for _i in range(10):  # NFKC misses these enclosed digit families
    _ENCLOSED[0x24F5+_i] = str(_i+1)      # double circled 1-10
    _ENCLOSED[0x2776+_i] = str(_i+1)      # dingbat negative circled
    _ENCLOSED[0x2780+_i] = str(_i+1)      # dingbat circled sans
    _ENCLOSED[0x278A+_i] = str(_i+1)      # dingbat negative sans
for _i in range(10):
    _ENCLOSED[0x24EB+_i] = str(11+_i)     # negative circled 11-20
_ENCLOSED[0x24FF] = "0"; _ENCLOSED[0x1F10B] = "0"; _ENCLOSED[0x1F10C] = "0"
for _i in range(26):  # negative circled/squared letters NFKC misses
    _ENCLOSED[0x1F150+_i] = chr(65+_i)
    _ENCLOSED[0x1F170+_i] = chr(65+_i)
for _i, _v in enumerate((10,20,30,40,50,60,70,80)):
    _ENCLOSED[0x3248+_i] = str(_v)        # circled on black square
_CIRCLES = ("\u25cb-\u25ef\u25f4-\u25f7\u29be\u29bf\u2b24\u26aa-\u26ac"
            "\u2295-\u229d\u29b5-\u29c3\U0001f534\U0001f535\U0001f7e0-\U0001f7e4"
            "\u25ce\u25c9\u2b55\U0001f518\u23fa\u274d\u2686-\u2689\u25cc\u2022\u00b7\u2027\u2219")
_KW_TOKENS = {"password", "passwd", "pwd", "secret", "token", "access",
              "api", "key", "keys", "sk", "ghp", "gho", "hf", "npm", "xai",
              "apikey", "secretkey", "accesstoken"}
_PROSE = {"out","safe","simple","that","this","there","here","not","now",
 "how","when","what","why","who","all","one","two","first","just","very",
 "hidden","kept","shared","known","unknown","true","false","real","fake",
 "good","bad","best","worst","long","short","strong","weak","new","old",
 "same","different","important","ready","free","open","closed","alive",
 "dead","back","away","home","inside","outside","above","below","under",
 "over","again","always","never","often","sometimes","usually","finally",
 "actually","really","probably","maybe","almost","nearly","quite","rather",
 "pretty","well","only","even","still","already","yet","once","twice",
 "more","most","less","so","too","incorrect","wrong","forgotten","invalid",
 "correct","valid","magic","empty","sauce","economy","manager","value",
 "locked","expired","required","keeping","being","doing","going","coming",
 "looking","getting","making","taking","using","working","the","a","an",
 "symbolic","small","tiny","large","big","public","private","physical",
 "digital","virtual","visible","invisible","present","absent","available",
 "unavailable","active","inactive","secure","unsafe","full","missing",
 "revoked","used","needed","accepted","rejected","denied","granted",
 "issued","created","deleted","updated","changed","reset","unlocked",
 "enabled","disabled","verified","confirmed","approved","blocked","allowed",
 "stored","saved","shown","on","in","at","for","to","from","with",
 "without","behind","near","by","of","secret","symbol","gesture","coin",
 "sign","word","reminder","placeholder","example","sample","demo",
 "representation","souvenir","gift","keepsake","memento","recipe","menu",
 "ingredient","ingredients","weapon","garden","society","service","agent",
 "mission","level","place","room","door","life","love","history","world",
 "success","happiness","beauty","power","strength","wisdom","knowledge",
 "gratitude","friendship","patience","consistency","earned","hard","easy",
 "mine","yours","ours","theirs","rotated","forever","love","trust","hope",
 "joy","peace","kindness","courage","honesty","loyalty","freedom","justice",
 "truth","faith","grace","mercy","today","tonight","night","wins","tips",
 "note","keynote","us","me","you","we","they","it","all"}
_ABSTRACT = set("serenity harmony compassion empathy resilience dignity integrity tranquility belonging purpose meaning wonder awe delight euphoria bliss calmness mindfulness awareness solitude fortitude devotion reverence humility modesty generosity charity benevolence tolerance acceptance forgiveness reconciliation unity solidarity community identity heritage legacy destiny fate fortune luck chance opportunity possibility potential growth healing recovery renewal transformation awakening enlightenment liberation empowerment autonomy independence sovereignty creativity imagination curiosity inspiration motivation ambition determination perseverance endurance discipline focus clarity vision insight intuition perception memory dream aspiration desire longing nostalgia melancholy sorrow grief mourning anxiety fear anger rage envy jealousy pride shame guilt regret remorse embarrassment confusion uncertainty doubt skepticism belief spirituality divinity sacredness holiness purity innocence virtue morality ethics conscience honor respect admiration appreciation recognition prestige reputation influence authority wealth prosperity abundance scarcity poverty luxury comfort security safety stability balance equilibrium rhythm melody silence stillness emptiness fullness wholeness completeness perfection excellence optimism altruism privacy intimacy legitimacy nature culture adventure closure fulfillment enjoyment contentment belongingness togetherness kindnesses".split())
_ABSTRACT |= set("calm warmth content quiet gentle sacred delicious beautiful helpful growing thriving booming handwritten happy sad angry tired hungry thirsty awake asleep aware careful certain clear close cold warm hot cool dry wet soft rough smooth sharp bright dark heavy light heavy wonderful amazing lovely pretty ugly funny serious silly brave shy bold proud humble polite rude kind cruel friendly lonely busy lazy early late young ancient modern fresh stale clean dirty neat messy safe dangerous careful".split())
_ABSTRACT |= set("solace reverie epiphany catharsis serendipity magnitude longitude latitude altitude attitude aptitude multitude plenitude rectitude servitude similitude turpitude vicissitude worship science absence presence confidence evidence residence intelligence negligence diligence excellence reverence coherence perseverance temperance tolerance ignorance arrogance elegance significance relevance maintenance sustenance acquaintance annoyance avoidance deliverance disturbance inheritance insurance resemblance utterance vigilance violence sentence childhood neighborhood brotherhood sisterhood motherhood fatherhood adulthood parenthood priesthood knighthood widowhood bachelorhood orphanhood falsehood likelihood membership leadership partnership relationship ownership craftsmanship scholarship hardship citizenship championship sponsorship mentorship authorship readership fellowship companionship guardianship effectiveness sensitivity velocity simplicity authenticity electricity publicity toxicity curiosity generosity animosity atrocity brevity complexity diversity equality familiarity formality functionality generality hospitality humanity immunity individuality infinity ingenuity intensity longevity maturity mortality necessity neutrality normality originality personality popularity productivity rationality reality relativity reliability responsibility rigidity salinity severity similarity sincerity solidity spontaneity stupidity superiority sustainability tenacity uniformity universality validity vanity variety versatility visibility vitality vulnerability kingdom boredom stardom fandom martyrdom serfdom chiefdom dukedom earldom popedom realism optimism pessimism heroism patriotism criticism tourism alcoholism capitalism socialism liberalism conservatism feminism racism sexism ageism ableism nationalism regionalism globalism localism centralism formalism legalism naturalism humanism vegetarianism veganism atheism theism monotheism polytheism buddhism hinduism sikhism jainism taoism stoicism cynicism romanticism classicism modernism surrealism accuracy delicacy intimacy diplomacy fallacy conspiracy piracy literacy numeracy advocacy candidacy supremacy adequacy inaccuracy illiteracy movement agreement development government environment achievement excitement amazement amusement improvement arrangement management engagement encouragement establishment punishment nourishment accomplishment astonishment bewilderment embarrassment entertainment equipment investment commitment assignment attachment detachment replacement importance distance resistance existence persistence insistence consistence dependence independence attendance appearance performance acceptance allowance difference preference reference occurrence melancholia saudade hygge wanderlust fernweh schadenfreude zeitgeist weltschmerz ennui malaise lethargy torpor stupor rapture ecstasy elation exuberance jubilation lamentation desolation isolation alienation emancipation vindication contemplation meditation reflection introspection cognition consciousness wakefulness sleepiness drowsiness alertness attentiveness thoughtfulness carelessness recklessness fearlessness hopelessness helplessness restlessness breathlessness weightlessness timelessness endlessness boundlessness formlessness shapelessness namelessness tenderness democracy affection radiance nobility mysticism quietude township kinship sainthood beatitude celebration emotion judgment enchantment brilliance adolescence tranquillity fragility eternity priority christendom officialdom judaism hedonism nihilism communism rationalism aristocracy bureaucracy celibacy efficacy stable unstable notion seldom egoism".split())
_PROSE |= _ABSTRACT
_PROSE |= set("pure total absolute sheer utter complete perfect true real entire whole full mere simple plain blue red green yellow orange purple pink brown black white gray grey gold silver tonight today forever tomorrow yesterday morning evening afternoon midnight dawn dusk spring summer autumn fall winter monday tuesday wednesday thursday friday saturday sunday expanding rising falling shining glowing flowing evolving developing improving declining".split())
_STEMS = set("fluffy silly happy lonely cozy empty holy worthy ready steady heavy easy busy funny sunny rainy cloudy windy snowy icy shy dry snazzy glimmer velvet together dark calm kind belonging child neighbor brother sister mother father adult parent priest knight maiden widow bachelor orphan false likely friend member leader partner relation owner craftsman scholar hard citizen champion sponsor mentor author reader fellow companion guardian effective sensitive creative active curious generous velocity simple authentic electric public toxic atomic artistic realistic curious generos veloc simplic sensit creativ activ move agree develop govern environ achieve excite amaze amuse improve arrange manage engage encourage establish punish nourish accomplish astonish bewilder embarrass entertain equip invest commit assign attach detach replace announce import resist exist persist insist consist depend independ attend appear perform accept allow differ prefer refer occur pati confid evid resid intellig neglig dilig excel rever adher coher interfer persever temper toler ignor arrog eleg extravag signific relev mainten susten acquaint annoy avoid deliver disturb endur enter inherit insur resembl utter vigil viol sent sci real optim pessim hero patriot critic tour alcohol capital social liberal conservat femin masculin rac sex age able national regional global local central formal informal legal moral natural human vegetarian vegan athe the monothe polythe buddh hindu sikh jain tao confucian stoic cynic skeptic romantic classic modern postmodern surreal accur priv delic suprem intim diplom leg fall conspir pir liter numer advoc candid legitim adequ inaccur illiter wis king bore star fan martyr free serf chief duke earl pope random beauty wonder help care joy peace grace power meaning thought play cheer delight hope fear harm use thank faith mercy pity duty plenty success stress event rest art skill will master purpose resource respect regret forget danger fam nerve seri obvi previ delici preci anxi jeal gener vigor glamour mysteri victori furi glori luxuri envi poison mountain marvel peril scandal zeal humor labor valor rigor creat act effect attract expens intens decis inclus exclus impress express nativ relat posit negat alternat cooperat representat innovat informat protect support disrupt product destruct instruct construct perspect detect execut legislat administrat read love port enjoy afford avail break change comfort consider debate desire distinguish drink eat excuse fashion laugh like live manage notice predict prevent reason recognize rely remark solve suit teach value wash wear work admire advise apply argue believe compare cure define divide imagine measure observe operate separate tolerate translate update validate vis poss respons sens flex cred terr horr access admiss collaps convert defens digest exhaust extens fall intellig leg neglig percept permiss plaus reduc revers suscept tang invinc fool self style red small book boy girl man woman baby clown devil fever green grey old pink sheep slug snob tall thick thin warm white yellow amateur brit dan finn ir pol scot span swed turk jew dream life business god war cat dog bird fish flower ghost home human lady mother father sister brother star sun moon snow spring summer winter autumn crystal machine robot statue stone wood zebra praise note trust sea road air blame credit news water stage quot drool bing cring swoon educat discuss permiss submiss admiss transmiss confess possess process success aggress regress progress contemplat meditat reflect introspect percept cognit intuit recognit definit condit transit tradit ambit competit repetit composit opposit disposit expos propos suppos decompos recompos wakeful attentive thoughtful alert decrepi inepti prompti exacti certi lassi plati adora sensa tempta salva crea pharm sweet bitter great lord apprentice intern nation state person lively decrep inept prompt exact cert lass plat ador sens tempt salv not creat retire resent disappoint reson fragr remembr assur effervesc luminesc reminisc agil fertil hostil felic major minor sel existential ego narciss escap elit popul anarch meritocr pharmac glee watch taste spite hate law fright tear omin treacher murder thunder wondr invas elus conclus reclus vari soci ami miser lament ed intang inflex inaccess irrevers prigg peev elf dwarf hell monk villain monster wizard alien hair feather tree root fruit seed shell bone skin blood heart shadow mirror glass fire sky cloud rain ice gold silver follow frame museum prize award sorrow bliss shame truth sad weak bright soft sharp quiet cold tender democr affect radi nobil mystic town kin saint beati celebrat emot judge enchant brilli adolesc tranquill tranquil fragil etern prior christen official juda hedon nihil commun rational aristocr bureaucr celib effic aw mourn dread soul mind glamor labori gorge hide spontane ambiti nat expans comprehens offens persuas reus applic ador cap dur vulner unforget imposs aud elig engl ir wasp imp queen dragon zombie computer thread earth quote binge cringe click share oscar curi lumin stab incred peaceful joyful hopeful careful cheerful delightful fearful harmful useful thankful faithful merciful pitiful dutiful plentiful stressful eventful restful artful skillful willful masterful purposeful resourceful respectful regretful forgetful beautiful wonderful helpful powerful graceful meaningful thoughtful playful dangerous famous nervous curious serious obvious precious anxious generous vigorous glamorous mysterious victorious furious glorious luxurious envious poisonous joyous marvelous perilous scandalous zealous humorous creative active sensitive attractive expensive intensive decisive inclusive exclusive impressive expressive native relative positive negative cooperative conservative innovative informative protective supportive disruptive productive destructive instructive constructive respective detective executive legislative administrative readabil lovabil portabil enjoyabil acceptabil affordabil breakabil changeabil comfortabil considerabil debatabil dependabil desirabil distinguishabil drinkabil eatabil excusabil fashionabil forgettabil laughabil likabil livabil manageabil movabil noticeabil predictabil preferabil preventabil reasonabil recognizabil reliabil remarkabil replaceabil respectabil reusabil solvabil suitabil teachabil usabil valuabil washabil wearabil workabil admirabil advisabil applicabil arguabil believabil comparabil curabil definabil imaginabil measurabil observabil operabil separabil tolerabil translatabil updatabil validatabil divis visibil responsibil sensib flexibil credib terrib horrib accessib admissib collapsib convertib defensib digestib exhaustib extensib fallib intelligib legib negligib perceptib permissib plausib reducib reversib susceptib tangib invincib childish foolish selfish stylish reddish smallish bookish boyish girlish mannish womanish babyish clownish devilish feverish greenish greyish oldish pinkish sheepish sluggish snobbish tallish thickish thinnish warmish whitish yellowish amateurish british praiseworthy noteworthy trustworthy seaworthy roadworthy airworthy blameworthy creditworthy newsworthy stageworthy quoteworthy droolworthy bingeworthy cringeworthy dreamlike childlike lifelike businesslike godlike warlike catlike doglike birdlike fishlike flowerlike ghostlike homelike humanlike ladylike manlike motherlike fatherlike sisterlike brotherlike starlike sunlike moonlike snowlike springlike summerlike winterlike autumnlike crystallike machinelike robotlike statuelike stonelike woodlike worklike zebralike sleepy drowsy careless reckless fearless hopeless helpless restless breathless weightless timeless endless boundless formless shapeless nameless attentive thoughtful".split()) | _PROSE | _ABSTRACT
_DERIVED = set("notable quotable horrible bearable breathable calculable comprehensible controllable countable definable demonstrable detachable eatable favourable honourable immeasurable immovable impermeable imperturbable imperishable implacable impressionable incalculable inconsolable incontestable incorruptible indefatigable indisputable ineligible inflammable inimitable innumerable insatiable insufferable insurmountable intangible interminable intolerable intractable inviolable invulnerable irrefutable irreparable irrepressible irretrievable irritable malleable marketable negotiable palatable pardonable perishable pleasurable programmable pronounceable provable punishable recommendable regrettable rentable reputable returnable salvageable selectable speakable supportable surmountable tenable thinkable treatable unspeakable untenable unthinkable untouchable unutterable viewable admissible defensible exhaustible extensible illegible incorrigible ostensible loveable likeable moveable useable nameable tameable rateable festivity expressivity exclusivity objectivity connectivity conductivity receptivity reflexivity sterility futility volatility docility felicity duplicity complicity specificity ferocity opacity audacity veracity mendacity sagacity perspicacity loquacity voracity rapacity monstrosity pomposity religiosity virtuosity luminosity verbosity grandiosity peculiarity hilarity vulgarity granularity modularity circularity immortality illegality informality abnormality irrationality nationality sentimentality seasonality temporality spatiality materiality asexuality bisexuality homosexuality heterosexuality obscenity amenity affinity femininity masculinity virginity immaturity insecurity homogeneity heterogeneity congruity incongruity discontinuity perpetuity notoriety propriety impropriety piety impiety satiety appointment attainment abandonment adjustment adornment advancement alignment allotment amendment appeasement assortment atonement banishment bereavement betterment blandishment bombardment chastisement commencement concealment consignment containment curtailment defilement derailment detriment disarmament discernment discontentment displacement embezzlement endearment endowment enhancement entanglement enticement entombment entrapment estrangement garnishment impediment imprisonment inducement internment merriment procurement reinstatement relinquishment rudiment torment vestment fascism nazism confucianism structuralism behaviorism behaviourism empiricism solipsism scepticism utilitarianism plagiarism vandalism hooliganism terrorism journalism professionalism amateurism volunteerism consumerism commercialism industrialism feudalism colonialism imperialism militarism pacifism isolationism protectionism pluralism dualism monism relativism moralism puritanism epicureanism joyless deathless bloodless boneless skinless seedless sugarless saltless aimless thoughtless spiritless parentless brotherless sisterless tailless hornless treeless cloudless starless moonless sunless rainless snowless windless airless waterless smokeless dustless rustless dressless orderless leaderless ownerless driverless riderless inconvenience disobedience incidence providence diffidence reticence impotence incompetence divergence convergence deference extravagance exorbitance flamboyance constancy expectancy hesitancy relevancy vacancy occupancy pregnancy infancy truancy vibrancy dormancy militancy hesitance reluctance forbearance severance hindrance encumbrance recurrence audacious fallacious mendacious efficacious capacious pugnacious heterogeneous piteous duteous plenteous perfidious invidious contiguous tempestuous sumptuous voluptuous ingenuous disingenuous lecherous slanderous libelous gelatinous repetitious surreptitious propitious expeditious seditious english kurdish knavish owlish piggish thievish vixenish wolfish uppish orangish biggish coolish saltish sharpish dullish roundish squarish deepish soonish prettiness worldliness earthliness heavenliness sickliness healthiness wealthiness newsworthiness blameworthiness aliveness sameness otherness suchness rareness commonness strangeness tightness captive restive plaintive seductive declarative superlative exploitative manipulative intransitive acquisitive incisive derisive resentful baneful revengeful soldierlike corpselike smokelike flamelike unseaworthy unnewsworthy sheikdom queendom thralldom gangsterdom loving dreaming sleeping waking burning freezing singing dancing laughing crying smiling sparkling twinkling glittering shimmering flickering trembling shivering quivering fluttering hovering wandering drifting floating sinking swimming flying soaring diving running walking standing sitting lying waiting watching listening breathing living dying becoming remaining seeming appearing feeling sounding tasting smelling handwritten typewritten heartbroken outspoken softspoken wellchosen irish soul peacefulness beautifulness wonderfulness helpfulness powerfulness gracefulness joyfulness hopefulness carefulness delightfulness meaningfulness thoughtfulness playfulness skillfulness willfulness masterfulness purposefulness resourcefulness respectfulness regretfulness forgetfulness thankfulness faithfulness mercifulness pitifulness dutifulness plentifulness stressfulness eventfulness restfulness artfulness awfulness lawfulness dreadfulness sorrowfulness blissfulness shamefulness truthfulness youthfulness soulfulness watchfulness tastefulness spitefulness hatefulness frightfulness tearfulness colorfulness bashfulness boastfulness bountifulness cheerfulness disgracefulness doubtfulness fancifulness fatefulness fearfulness forcefulness fruitfulness gratefulness harmfulness hurtfulness mournfulness painfulness ruefulness sinfulness tactfulness uneventfulness ungratefulness unhelpfulness unmindfulness unskillfulness unthankfulness untruthfulness wistfulness woefulness balefulness remorsefulness wrathfulness disdainfulness abruptness absoluteness absolutism absurdism activity acuteness adventurous adverseness affluence ageless allegiance ambiguous ambivalence amplitude anonymous anxiousness arduous armless armlessness astuteness awardworthy awareness badness baleful beardless beardlessness bearlike beastliness belongingness blameless blamelessness blueness bluish bluntness boldness bottomless boundless boundlessness brainless brainlessness braveness breathless breathlessness brightness brotherliness brownish busyness buzzworthy calmness careless carelessness childishness childless childlessness clawless clawlessness cleanness cleverness closedness closeness cloudiness coatless coatlessness coldness colorless colorlessness colourless colourlessness completeness compliance computerlike conciseness concreteness cornish costliness countless cowardliness coyness coziness crudeness cuteness danish darkish darkness dateless dauntless dauntlessness deadliness dealership deepness deletion demonstration denseness destituteness diamondlike diffuseness dimness dirtiness discreteness disdainful diverseness doubtless dreamless dreamlessness dryness dullness dumbness earless earlessness earthlike easiness editorship effortless effortlessness elfish eloquence eminence emotionless emotionlessness emptiness endless endlessness evolution expressionless expressionlessness eyeless eyelessness faceless facelessness fairness fallible fastness fatherless fatherlessness fatherliness fathomless fatness faultless faultlessness fearless fearlessness featureless featurelessness fierceness finiteness finnish fitness flatness flawless flawlessness fluffiness foolishness footless footlessness formless formlessness foxlike frameworthy freeness friendless friendlessness friendliness fullness funniness gayness gentleness giftworthy gladness gloveless glovelessness godhood godliness goodness governorship grayish grayness greatness greyness groundless guiltless guiltlessness gutless gutlessness hairless hairlessness handless handlessness happiness hardness harmless harmlessness harshness hatless hatlessness heartless heartlessness heaviness helpless helplessness hideous highness holiness homeless homelessness hopeless hopelessness horselike hotness iciness illness immenseness indulgence inference infiniteness intenseness jobless joblessness kindness kingliness ladyship largish lateness leafless legless leglessness lifeless lifelessness lightness likeliness limitless limitlessness linkworthy livelihood liveliness loneliness longish longness looseness lordship loudness loveless lovelessness loveliness lowness luscious madness manliness masterliness matchless matchlessness meaningless meaninglessness measureless mention merciless mercilessness messiness mildness mindfulness mindless mindlessness monkhood monument motherless motherlessness motherliness motion motionless motionlessness mouthless mouthlessness museumworthy muteness nameless namelessness narrowness nation nationhood neatness needless needlessness negritude neighborliness nervousness nevertheless niceness nonetheless noseless noselessness numberless nunhood obsoleteness obtuseness odorless odorlessness odourless openness orderliness ornament painless painlessness parliament peerless peerlessness penance penniless pennilessness permanence personhood pitiless pitilessness planetlike polish politeness poorness powerless powerlessness praiseworthiness preciseness predicament priceless pricelessness princeliness privateness professorship profuseness pureness purplish purposeless purposelessness queenliness question quickness quietness quoteworthiness raininess random readiness reckless recklessness reddishness regardless relentless relentlessness remorseful remorseless remorselessness repentance resoluteness restless restlessness richness roughness roundness rudeness ruthless ruthlessness sacrament sadness safeness saintlike saintliness scentless scentlessness scholarliness scottish seamless seamlessness sediment selfhood selfishness senatorship senseless senselessness sentiment separateness seriousness severeness shallowness shameless shamelessness shapeless shapelessness sharpness sheeplike shirtless shirtlessness shoeless shoelessness shortish shortness shyness sickness silliness sincereness sisterliness sleepless sleeplessness sleeveless slimness slowness slyness smallness smartness smoothness snazziness snowiness sockless socklessness softness soulless soullessness soundless soundlessness speechless speechlessness spineless spinelessness spiritlike spotless spotlessness spryness squareness stainless stainlessness statehood steadiness steellike stillness stupidness stylishness successive suddenness sunniness supremeness sureness sweetish swiftness tallness tameness tasteless tastelessness tedious temperament tenderness tenseness testament thankless thanklessness thickness thinness thraldom tidiness timeless timeliness timidness tireless tirelessness togetherness toothless toothlessness topless toplessness trackless tracklessness transcendence travelworthy trueness trustworthiness tweetworthy unfairness uniqueness useless uselessness vagueness valueless valuelessness voiceless voicelessness weakness weightless weightlessness wholeness wideness wildness willingness windiness wingless winglessness wireless wirelessness wistful witless witlessness woeful womanliness wordless wordlessness worthiness worthless worthlessness wrathful wryness ability ableism absence acceptable acceptance accessibility accessible accomplishment accountability accountable accuracy achievable achievement acknowledgement acknowledgment acquaintance action active activism adaptability adaptable addictive addition adequacy adhesive adjustable administrative admirable admission adoption adorable adulthood adventure advertisement advisable advocacy affection affirmative affordability affordable ageism aggressive agility agreeable agreement airworthy airy alcoholism alliance allowable allowance alternative altitude altruism amateurish amazement ambiance ambience ambiguity ambition ambitious ambulance amusement anarchism animosity announcement annoyance anonymity anxious apartment apelike appearance appliance applicability applicable application appreciable appreciative apprenticeship approachable aptitude arguable argument argumentative aristocracy armless arrangement arrogance artful assertive assessment assignment assistance assurance astonishment atheism atrocious atrocity attachment attainable attendance attention attentionworthy attentive attitude attraction attractive audible audience aura auspicious authenticity authoritative authorship autocracy autumnlike availability available avaricious avoidable avoidance awful babyhood babyish bachelorhood balance barbarous bashful beardless beatitude beauteous beautiful beelike believable bewilderment bibulous bingeworthy biodegradable birdlike blameless blameworthy blessed blissful bloody boastful boisterous bold bookish boredom boundless bounteous bountiful boyhood boyish brackish brainless brave breakable breathless breezy brevity brilliance british bronzy brotherhood brotherlike brutish buddhism bumpy bureaucracy businesslike buttery callous cancerous candidacy cantankerous capability capable capacity capitalism capricious careful careless catlike causality cautious cavernous celebration celebrity celestial celibacy censorship centralism certitude championship chance changeable chargeable charisma charitable cheerful cheesy chemistry chewy chiefdom childhood childish childless childlike chilly christendom chunky circuitous circumstance citizenship civility clamorous clarity classicism clawless clawlike clearance clickable clickworthy cloudlike cloudy clownish coatless cognition coherence coincidence collection collective colorful colorless colourful colourless combative comfortable comfy commitment communicative companionship comparable comparative compartment compatibility compatible competence competition competitive complexity compliment composition compostable comprehensive computable conceivable conclusive condition conductive confession confidence configurable confinement confusion connection conscience conscious consequence conservatism conservative considerable consistence conspicuous conspiracy constructive consumable contemplation contemplative contemptuous contentious contentment continuity continuous convenience conversation convertible cooperative copious coppery corrective correspondence corrosive courageous courteous courtship covetous cozy craftsmanship cranky creamy creation creative creativity credibility credible creditworthy credulous cringeworthy crispy criticism crunchy crystal crystallike culpable cumulative curable curiosity curious curly customizable cynicism dance dangerous dauntless deathlike debatable deceptive decision decisive decorative decorous decrepitude defective defence defense defensive defiance definition definitive deletable deliberative delicacy delicious delightful delirious deliverance democracy demonstrative density department dependability dependable dependence deployable deployment derivative description descriptive desirability desirable destruction destructive desuetude detachment detectable detective determinative development devilish devotion dewy dexterous dictatorship difference digestible digestive dignity diligence diminutive diplomacy direction directive dirty disability disappearance disappointment disastrous discernible discriminative discussion disgraceful dispensable disposable distance distinctive distinguishable distributive disturbance diversity divine divisible division divisive dizzy document doglike doltish doubtful downloadable drafty dragonlike dreadful dreamless dreamlike dreamy droolworthy drowsy dubious dukedom durability durable dusty dutiful dwarfish earldom earless earthy edible editable education educative effective effectiveness efficacy effortless eggy egoism elasticity election elective electricity elegance element eligibility eligible elitism elusive elvish embarrassment emergence emotion emotionless emotive employment encouragement endless endorsement endurance energy enforcement engagement enjoyable enjoyment enormity enormous enrollment entertainment enviable envious environment equality equipment equitable erroneous eruptive escapism essence establishment eternal eternity ethereal ethnicity eventful evidence evocative exactitude examination excellence exception excessive excitable excitement exclusion exclusive excusable executable execution executive exhaustive existence existentialism expandable expansion expectation expensive experience experiment explainable explanation explosive expressible expression expressionless expressive extendable extension extensive eyeless eyelike fabulous faceless facetious facility faithful fallacy falsehood familiarity famous fanciful fandom fastidious fatality fateful fatherhood fatherless fatherlike faultless fearful fearless feasibility feasible featherlike feathery featureless fellowship feminism ferocious fertility feverish fictitious fidelity fiefdom fiendish fierce fiery figurative filterable firelike fishlike fishy fixable flavorful flavourful flawless flexibility flexible flowerlike flowery fluidity foggy foolish footless forceful forcible forgetful forgettable formalism formality formative formidable formless fortitude foundation fragility fragment fragrance freakish freedom friendless friendship frightful frivolous frosty frugality fruitful fruity fugitive fulfillment functionality furious furry garish gaseous generality generation generative generosity generous ghostlike ghoulish girlhood girlish glasslike glassy gleeful glittery globalism gloomy glorious glossy gloveless godlike golden gooey gorgeous governable governance government graceful gracious grassy grateful gratitude gravity grayish greenish greyish grievous grouchy grumpy guardianship guidance guiltless gullible gutless habitude hairless hairlike hairy handless harassment hardship harmful harmless hateful hatless hazardous hazy heartless heartlike heathendom heinous hellish helpful helpless heroism hilarious hinduism homelike homey homogeneous hopeful hopeless horsemanship hospitable hospitality hostility humanism humanity humanlike humility humorous hurtful icy idealism identifiable identity ignominious ignorance illiteracy illustrative illustrious imaginable imagination imaginative imitative immediacy immunity immutable impeccable imperative imperceptible impermissible impetuous impish importance impossibility impossible impressive improbable improvement impulsive impunity inability inaccessible inaccuracy inactivity inadmissible inaudible incapable incapacity inclusion inclusive inclusivity incomparable incompatible incomprehensible inconceivable incredible incurable indefinable indelible independence indescribable indestructible indicative indifference indispensable indistinguishable individuality industrious ineptitude inequality inevitable inexcusable inexhaustible inexplicable infallible infectious infinite infinity inflatable inflexible influence information informative ingenious ingenuity inhabitable inheritance inhumanity innocence innocuous innovation innovative inquisitive insanity insensitive insensitivity insidious insistence inspection inspiration instability installment instalment instantaneous instruction instructive instrument insurance integrative integrity intelligence intelligible intensity intensive intention interactive interchangeable interference internship interpretative interrogative intimacy introduction intrusive intuitive invention inventive investigation investigative investment invincible invisibility invisible involvement irregularity irreplaceable irresistible irresponsible irreversible isolation jainism jealous jewish jittery jobless journey joyful joyous judgement judgment jumpy justifiable kingdom kinship knighthood knowledgeable laborious ladylike lascivious lassitude latitude laughable lawful leadership leaflike leafy learnable leathery legalism legality legible legislative legitimacy legless lemony liability liable libellous liberalism liberation lifeless lifelike likable limitation limitless lionlike listenership listworthy literacy litigious livable liveable localism locality location longevity longitude loquacious loutish lovable loveless lucrative ludicrous luminous lumpy lunacy lustful luxurious machinelike magnanimous magnitude maidenhood maintenance majority malicious manageable management manhood manlike mannish marksmanship martyrdom marvellous marvelous massive masterful matchless maternity maturity mawkish maximalism meaningful meaningless measurable measurement meaty meditation meditative melodious membership memorable memoryworthy mentality mentionworthy mentorship merciful merciless meritocracy messy meticulous milky mindful mindless minimalism minority minty miraculous mirrorlike mischievous misty mobility modality modernism modernity modish moldy moment momentum monkish monotheism monstrous moody moonlike morality mortality motherhood motherless motherlike motionless motivation mountainous mournful mouthless movable movement muddy mulish multiplicity multitude murderous murky music musky musty mutable mutuality mysterious mystery mysticism nameless narcissism narrative nationalism native naturalism nauseous navigable nebulous necessity needless negative negativity negligence negligible neighborhood nervous neutrality newish newsworthy nihilism noisy normality noseless noteworthy noticeable notion notorious nourishment numeracy numerous nutty obedience objective obnoxious obscurity observable observation obsessive obtainable obvious occupation occurrence odious odorless odourless offensive officialdom officious oldish ominous onerous operable operation operative opportunity opposition oppressive optimism organization originality orphanhood oscarworthy outrageous ownership painful painless papery parenthood parity partiality partnership passive passivity paternity patience patriotism payable payment peaceable peaceful peachy pearly peerless peevish penmanship penniless pensive perceptible perception perceptive performance perilous permissible permission permissive pernicious perseverance persistence personality perspicacious persuasion persuasive pervasive pessimism pictureworthy pinkish pious piracy pitiful pitiless placement platitude plausible playful plenitude plentiful plurality plutocracy poetry poisonous polarity pollution polytheism pompous ponderous popedom popularity population populism populous portability portable portentous position positive positivity possession possessive possibility postmodernism postworthy powerful powerless practicality praiseworthy precious precocious predictable preferable preference preparation presence presentation prestigious presumptuous pretence pretense pretentious prevalence preventable preventive priceless prideful priesthood priggish primacy primitive princedom printable printworthy priority privacy probability probable prodigious production productive productivity profanity profession profitable prohibitive prominence promiscuous promotion promptitude proposition prosperity prosperous protection protective provocative proximity prudence prudish publication publicity puckish pulchritude punctilious punishment punitive purity purposeful purposeless qualitative quality quantitative quantity queasy queenlike questionable quietude quoteworthy racism radiant raffish rainy rakish rapacious rapturous rationality ravenous reachable reaction reactive readability readable readership readworthy realism reality reasonable rebellious receptive reciprocity reckless recognition recognizable recordworthy recoverable recruitment rectitude recyclable reddish reducible reduction reference refinement reflection reflective reflexive refreshment regionalism registration regressive regretful regularity reimbursement reinforcement relation relationship relative relativity relaxation relentless relevance reliability reliable reliance religious remarkable remarkworthy remembrance remorseless removable renewable repeatable repetition repetitive replaceable replacement reportworthy representation representative reproductive repulsive reputation requirement resemblance resentment residence resistance resolution resourceful respectable respectful respectworthy responsibility responsible responsive restful restless restrictive retentive retirement retrospective reusable reverence reversible revolution ridiculous rigidity rigorous riotous riverlike roadworthy robotlike rocklike rocky roguish romanticism roomy rosy rubbery rueful ruinous rusty ruthless sagacious sainthood salable salacious saleable salesmanship salinity salty sandy satisfaction saveworthy scalable scandalous scarcity scentless scholarship science scornful screenworthy scrupulous seamanship seamless searchable seasonable seaworthy secretive security sedative sedulous segment selection selective selectivity selfish sensation senseless sensible sensitive sensitivity sensuality sensuous sentence separable separation sequence serene serenity serfdom serious serviceable servitude settlement severity sexism sexuality shadowlike shadowy shady shakable shakeable shaky shameful shameless shapeless shareable shareworthy sheepish shelllike shimmery shiny shipment shirtless shoeless significance sikhism silence silklike silky silver silvery similarity similitude simplicity sincerity sinful singularity sisterhood sisterlike situation sizable sizeable skepticism skilful skillful slavish sleepless sleepy slimy slothful sluggish smallish smoky snakelike snobbish snowlike snowy sobriety socialism society sockless solicitous solicitude solidity solitude soluble solution solvable songworthy sorrowful sortable soul soulful soulless soundless spacious spanish sparkly speechless spicy spiderlike spineless spinsterhood spirit spiteful sponsorship spontaneity sportsmanship spotless springlike spurious stable stageworthy stainless stardom starlike statement statesmanship statuelike steamy stewardship sticky stoicism stonelike stony stormy storyworthy strenuous stressful studious studyworthy stuffy stupendous stupidity stylish subjectivity submission substance substantive subversive successful successive sugary suggestion suggestive suitability suitable summerlike sunlike sunny superfluous superiority supervision supplement supportive supposition suppressive supremacy surrealism susceptible suspension suspicious sustainability sustainable sustenance sweaty swedish swoonworthy synchronous synergy tactful talkative talkworthy tallish tangible taoism tasteful tasteless teachable tearful technocracy temperance temptation tenacious tenacity tender tentative tenuous terrible testable thankful thankless theism theocracy thickish thinnish thoughtful thoughtworthy threadlike thunderous tidy tigerlike timeless tireless tolerable tolerance toothless topless tortuous tourism tournament township toxicity traceable trackless tradition tranquil tranquility transferable transformation transformative transition transitive translatable translation transmission transportable transportation treacherous treatment treelike tremendous trustworthy truthful tumultuous turkish turpitude unanimous unavoidable unbelievable unbreakable uncomfortable unconscious uncontrollable undeniable understandable undesirable undetectable unemployment uneventful unforgettable unforgivable ungrateful unhelpful uniformity unimaginable unity universality university unmindful unmistakable unnoticeable unpredictable unreasonable unreliable unremarkable unrepeatable unshakable unshakeable unskillful unsolvable unstable unstoppable unsuitable unthankful untruthful unusable upgradable upgradeable uproarious usability usable useful useless usurious utility utterance uxorious vacuous vainglorious validity valorous valuable valueless vanity variable variance variation variety veganism vegetarianism velocity velvet velvety venerable vengeance vengeful venomous venturous veracious verifiable versatility vexatious viable vibrant vibration vicinity vicious vicissitude victorious viewership viewworthy vigilance vigorous villainish villainous vindictive violation violence virtuous visibility visible vitality vituperous vivacious vocative vociferous voiceless voluminous voracious vulnerability vulnerable warlike washable waspish watchful watchworthy waterlike watery wavelike wavy wearable weightless whitish whoredom widowhood wild wilful willful windy wingless winterlike wireless wisdom wishful witless wobbly wolflike womanhood womanish wonderful wonderment wondrous woodlike woody woolly wordless wordworthy workable worklike workmanship wormlike worship worthless writable yellowish youngish youthful zealous zebralike zestful velvetlike icelike mistlike foglike rainlike stormlike thunderlike lightninglike oceanlike mountainlike forestlike desertlike gardenlike ironlike goldlike silverlike copperlike pearllike crystalike angellike demonlike butterflylike antlike cowlike piglike goatlike deerlike monkeylike dollike toylike gamelike storylike gentlemanlike christlike buddhalike kinglike princelike warriorlike herolike villainlike monsterlike beastlike animallike plantlike skylike sealike featherlike silklike glasslike mirrorlike waterlike firelike snowlike cloudlike riverlike leaflike treelike stonelike woodlike steellike diamondlike ghostlike shadowlike spiritlike dragonlike wolflike foxlike snakelike spiderlike beelike horselike sheeplike bearlike lionlike tigerlike machinelike nightmarelike queenlike saintlike warlike worklike untrustworthy distrustworthy quoteworthy readworthy recordworthy remarkworthy reportworthy respectworthy viewworthy watchworthy wordworthy frameworthy giftworthy linkworthy museumworthy buzzworthy awardworthy stageworthy printworthy airworthy roadworthy seaworthy yearning aloneness oneness brokenness sweetness bitterness sourness saltiness spiciness freshness staleness hollowness depthlessness spacelessness togetherness wholeness openness readiness steadiness softness roughness smoothness sharpness dullness quietness loudness dangerousness adventurousness courageousness outrageousness advantageousness disadvantageousness creativeness protectiveness attractiveness destructiveness constructiveness instructiveness restrictiveness productiveness expressiveness impressiveness aggressiveness possessiveness obsessiveness sensibility squeamishness feverishness advantageous disadvantageous previous various nutritious possible squeamish lightish coldish warmish hotish sourish bitterish godless selfless shameless priceless relentless ruthless senseless sleepless spotless stainless tasteless thankless tireless toothless useless wireless worthless voiceless powerless painless needless matchless merciless mindless shameless paperlike songlike ribbonlike bodylike handlike footlike nightmarelike spontaneous simultaneous miscellaneous extraneous miserable honorable favorable fashionable subjective instinctive invasive evasive disruptive respective insightful landless stateless lawless wellness wetness warmness coolness showmanship gamesmanship brinkmanship glory victory knowledge power beauty truth justice courage honesty loyalty soul spirit dream memory desire fate destiny fortune luck strength consistency history mystery energy melody rhythm nature culture adventure closure".split())
_DERIVED |= set("stately quickly gladly madly thickly nicely surely crudely wisely slowly lively daily weekly monthly yearly definitely naturally kindly homely manly womanly godly saintly beastly cowardly masterly scholarly neighborly motherly fatherly sisterly brotherly kingly queenly princely wholely moonless nobly truly wholly fully duly wholesome loathsome tiresome wearisome burdensome meddlesome troublesome venturesome quarrelsome adventuresome awesome gruesome handsome lonesome irksome fulsome noisome toothsome winsome gladsome lightsome darksome frolicsome bothersome cumbersome worrisome wholesomeness loathsomeness tiresomeness wearisomeness burdensomeness meddlesomeness troublesomeness venturesomeness quarrelsomeness adventuresomeness awesomeness gruesomeness handsomeness lonesomeness irksomeness fulsomeness noisomeness toothsomeness winsomeness gladsomeness lightsomeness darksomeness frolicsomeness bothersomeness cumbersomeness worrisomeness brotherlessness sisterlessness godlessness lawlessness statelessness landlessness".split())
_DERIVED |= set("statesmanlike workmanlike craftsmanlike unladylike ungentlemanlike seaworthiness trustworthier trustworthiest creditworthiness usefulness ceaselessness ugliness weariness clumsiness crispness impatience intolerance magnificence malevolence omnipotence omniscience omnipresence immanence impermanence fluorescence luminescence phosphorescence incandescence convalescence obsolescence effervescence quintessence evanescence iridescence opalescence forgivable inseparable passable persuadable presentable sociable wasteful distasteful gainful needful unlawful wakeful harmonious oblivious righteous superstitious festive submissive ticklish blackish dryish wetish softish hardish roughish smoothish brutality captivity commodity plasticity royalty sanity totality embodiment entitlement discouragement complement pavement basement pigment garment apartment department compartment fragment segment ornament document instrument equipment parliament dadaism cubism futurism expressionism impressionism materialism spiritualism occultism paganism animism pantheism deism agnosticism determinism fatalism egotism masochism sadism voyeurism exhibitionism fetishism enlightenment contentment fulfillment wonderment amazement astonishment bewilderment enchantment empowerment resentment disappointment embarrassment encouragement entertainment".split())
_DERIVED |= set("notable quotable horrible bearable breathable calculable comprehensible controllable countable definable demonstrable detachable eatable favourable honourable immeasurable immovable impermeable imperturbable imperishable implacable impressionable incalculable inconsolable incontestable incorruptible indefatigable indisputable ineligible inflammable inimitable innumerable insatiable insufferable insurmountable intangible interminable intolerable intractable inviolable invulnerable irrefutable irreparable irrepressible irretrievable irritable malleable marketable negotiable palatable pardonable perishable pleasurable programmable pronounceable provable punishable recommendable regrettable rentable reputable returnable salvageable selectable speakable supportable surmountable tenable thinkable treatable unspeakable untenable unthinkable untouchable unutterable viewable admissible defensible exhaustible extensible illegible incorrigible ostensible loveable likeable moveable useable nameable tameable rateable festivity expressivity exclusivity objectivity connectivity conductivity receptivity reflexivity sterility futility volatility docility felicity duplicity complicity specificity ferocity opacity audacity veracity mendacity sagacity perspicacity loquacity voracity rapacity monstrosity pomposity religiosity virtuosity luminosity verbosity grandiosity peculiarity hilarity vulgarity granularity modularity circularity immortality illegality informality abnormality irrationality nationality sentimentality seasonality temporality spatiality materiality asexuality bisexuality homosexuality heterosexuality obscenity amenity affinity femininity masculinity virginity immaturity insecurity homogeneity heterogeneity congruity incongruity discontinuity perpetuity notoriety propriety impropriety piety impiety satiety appointment attainment abandonment adjustment adornment advancement alignment allotment amendment appeasement assortment atonement banishment bereavement betterment blandishment bombardment chastisement commencement concealment consignment containment curtailment defilement derailment detriment disarmament discernment discontentment displacement embezzlement endearment endowment enhancement entanglement enticement entombment entrapment estrangement garnishment impediment imprisonment inducement internment merriment procurement reinstatement relinquishment rudiment torment vestment fascism nazism confucianism structuralism behaviorism behaviourism empiricism solipsism scepticism utilitarianism plagiarism vandalism hooliganism terrorism journalism professionalism amateurism volunteerism consumerism commercialism industrialism feudalism colonialism imperialism militarism pacifism isolationism protectionism pluralism dualism monism relativism moralism puritanism epicureanism joyless deathless bloodless boneless skinless seedless sugarless saltless aimless thoughtless spiritless parentless brotherless sisterless tailless hornless treeless cloudless starless moonless sunless rainless snowless windless airless waterless smokeless dustless rustless dressless orderless leaderless ownerless driverless riderless inconvenience disobedience incidence providence diffidence reticence impotence incompetence divergence convergence deference extravagance exorbitance flamboyance constancy expectancy hesitancy relevancy vacancy occupancy pregnancy infancy truancy vibrancy dormancy militancy hesitance reluctance forbearance severance hindrance encumbrance recurrence audacious fallacious mendacious efficacious capacious pugnacious heterogeneous piteous duteous plenteous perfidious invidious contiguous tempestuous sumptuous voluptuous ingenuous disingenuous lecherous slanderous libelous gelatinous repetitious surreptitious propitious expeditious seditious english kurdish knavish owlish piggish thievish vixenish wolfish uppish orangish biggish coolish saltish sharpish dullish roundish squarish deepish soonish prettiness worldliness earthliness heavenliness sickliness healthiness wealthiness newsworthiness blameworthiness aliveness sameness otherness suchness rareness commonness strangeness tightness captive restive plaintive seductive declarative superlative exploitative manipulative intransitive acquisitive incisive derisive resentful baneful revengeful soldierlike corpselike smokelike flamelike unseaworthy unnewsworthy sheikdom queendom thralldom gangsterdom loving dreaming sleeping waking burning freezing singing dancing laughing crying smiling sparkling twinkling glittering shimmering flickering trembling shivering quivering fluttering hovering wandering drifting floating sinking swimming flying soaring diving running walking standing sitting lying waiting watching listening breathing living dying becoming remaining seeming appearing feeling sounding tasting smelling handwritten typewritten heartbroken outspoken softspoken wellchosen".split())
_STEMS |= set("glad mad sick thick quick bright sharp smooth rough cold warm hot soft hard weak strong long short tall small full whole gentle nice sure late rude crude safe wise pure true blue free absolute complete concrete discrete finite infinite polite private separate severe sincere supreme unique vague wide close dense loose tense immense intense diverse adverse concise precise profuse diffuse obtuse acute astute cute mute resolute destitute obsolete fear hope help care shame blame name face voice sound motion emotion expression feature form shape color colour odor odour taste scent sense meaning purpose use worth price penny job soul heart mind brain spine gut tooth claw wing leg arm hand foot eye ear nose mouth hair beard shirt shoe hat coat glove sock end bound limit flaw seam effort weight breath speech rest sleep dream home tire relent daunt fault guilt harm match mercy need pain peer power remorse ruth spot stain thank top track value wire wit word lovely lonely lively friendly orderly timely costly deadly manly womanly godly saintly beastly cowardly masterly scholarly neighborly motherly fatherly sisterly brotherly kingly queenly princely".split())
def _stem_known(w, sufs):
    # Invented abstract-suffix lexemes (zorblaxness/blorptitude) are not
    # prose merely for wearing a suffix: the stem must be a known word
    # (with regular allomorphs fluffi->fluffy, lov->love, accur->accurate).
    # Exact derived forms only for ful/ous/ive/able/ible/ish/like/
    # worthy and abstract ship/hood/tude/ment/ance/ence/ity/dom/ism/
    # acy/tion/sion: known-stem coinages (darkful, lovship, darkhood,
    # darkity) are not prose. -ness/-less keep a stem rule with exact
    # stems (darkness/fearless kept; lovness/lovless/happyness redact).
    if w in _DERIVED or w in _ABSTRACT:
        return True
    return False
def _abstractish(w):
    if any(b in w for b in ("hunter","password","secret","token","apikey")):
        return False
    if len(w) < 7:
        return w in _DERIVED or w in _ABSTRACT
    return _stem_known(w, ("ness","ship","hood","tude","sion","tion",
                           "ment","ance","ence","ity","dom","ism","acy"))
def _plural_cands(w):
    # Regular + misspelled plurals canonicalise to a known singular only:
    # butterflies/butterflys->butterfly, wolves/wolfs->wolf, beautys/
    # beautyes->beauty, darknesss->darkness. Coinage plurals
    # (zorblaxnesses, darklikes) canonicalise to unknown singulars.
    cands={w}
    if w.endswith("ies"): cands.add(w[:-3]+"y")
    if w.endswith("ves"): cands.add(w[:-3]+"f"); cands.add(w[:-3]+"fe")
    if w.endswith("es"): cands.add(w[:-2])
    if w.endswith("s"): cands.add(w[:-1])
    return cands
def _tail_ok(w):
    w=re.sub(r"[-_]+","-",w.lower())
    cands=_plural_cands(w)
    return (any(c in _CONCRETE_TAIL or c in _NOUNS or c in _PROSE
                for c in cands)
            or _abstractish(w) or _predicateish(w))
_NOUNS = set("feather silk velvet glass mirror water fire ice snow cloud mist fog rain storm thunder lightning ocean river mountain forest desert garden flower leaf tree stone wood iron steel gold silver copper diamond pearl crystal ghost shadow spirit angel demon dragon wolf fox cat dog bird fish snake spider butterfly bee ant horse cow pig sheep goat deer bear lion tiger monkey human robot machine computer doll toy game story dream nightmare child lady gentleman saint god king queen prince warrior hero villain monster beast animal plant earth moon star sun sky sea credit blame praise note trust stage print gift frame museum link award road air news room rock wave winter summer spring autumn night day heart soul mind body hand eye voice song book paper thread ribbon".split())
_WORTHY_STEMS = set("credit blame praise note trust stage print gift frame museum link award road air news photo cuddle sleep insta ocean moon dream heart soul book garden flower star earth sky river mountain forest diamond pearl crystal velvet silk gold silver sea binge cringe".split())
_ABS_NOUN = set("serenity harmony compassion empathy resilience dignity "
    "integrity tranquility belonging purpose meaning wonder awe delight "
    "euphoria bliss mindfulness awareness solitude fortitude devotion "
    "reverence humility modesty generosity charity benevolence tolerance "
    "acceptance forgiveness reconciliation unity solidarity love gratitude "
    "joy peace hope trust faith grace mercy solace reverie epiphany "
    "catharsis serendipity ambience charisma synergy momentum essence "
    "knowledge power beauty truth justice courage honesty loyalty soul "
    "spirit dream memory desire fate destiny fortune luck strength "
    "consistency history mystery energy melody rhythm nature culture "
    "adventure closure glory victory".split())
_ABS_NOUN |= set("forever sorrow grief nostalgia melancholy ecstasy rapture longing yearning envy jealousy pride shame guilt anger rage fear anxiety society variety sobriety wisdom freedom boredom kingdom martyrdom stardom fandom serfdom chiefdom dukedom earldom popedom heroism patriotism criticism tourism alcoholism capitalism socialism liberalism conservatism feminism racism sexism ageism ableism nationalism regionalism globalism localism centralism formalism legalism naturalism humanism vegetarianism veganism atheism theism stoicism cynicism romanticism classicism modernism postmodernism surrealism dadaism cubism futurism expressionism impressionism minimalism maximalism realism idealism materialism spiritualism mysticism occultism paganism animism pantheism deism agnosticism nihilism existentialism absurdism determinism fatalism optimism pessimism altruism egoism egotism narcissism masochism sadism voyeurism exhibitionism fetishism enlightenment contentment fulfillment wonderment amazement astonishment bewilderment enchantment empowerment embodiment entitlement resentment disappointment embarrassment encouragement discouragement magnificence malevolence omnipotence omniscience omnipresence immanence impermanence quintessence".split())
_CONCRETE_TAIL = set("butterfly knives wives shelves babies parties potatoes tomatoes children men women people feet teeth mice geese oxen leaves lives halves loaves thieves calves selves credit whole feather ocean moon star river mountain forest flower tree leaf stone diamond pearl ruby emerald marble silk copper iron glass paper book song story shadow ghost angel demon dragon wolf bear horse cat dog bird fish snake spider bee ant deer sheep cow pig lion tiger elephant giraffe zebra penguin dolphin whale shark octopus turtle frog rabbit mouse monkey panda koala kangaroo monument moment cement element supplement testament sacrament vestment casement tenement filament ligament sediment rudiment condiment city university community appliance ambulance organism mechanism prism handbook notebook textbook jewel ruby emerald porcelain satin honey milk smoke flame wind elephant giraffe penguin dolphin whale shark turtle frog rabbit mouse panda gift door photo cuddle sleep insta dream heart soul garden star earth sky river mountain forest diamond pearl crystal velvet silk gold silver basement pavement apartment department compartment fragment segment pigment garment ornament document instrument equipment parliament complement".split())
def _abs_noun(w):
    # Hyphen/underscore respellings match closed form: dark-ness and
    # happi-ness are abstract tails like darkness/happiness, while
    # beauti-ful/hand-written stay predicate tails like beautiful/
    # handwritten. Plural misspellings canonicalise likewise.
    w=re.sub(r"[-_]+","",w.lower())
    cands=_plural_cands(w)
    if any(c in _CONCRETE_TAIL for c in cands):
        return False
    return any(c in _ABS_NOUN or (c.endswith(
        ("ness","ship","hood","ment","ity","tion","sion","ance","ence",
         "dom","ism","acy","tude")) and _abstractish(c)) for c in cands)
def _predicateish(w):
    w = re.sub(r"[-_]+", "-", w)  # feather--like/feather_like respellings
    m = re.fullmatch(r"([a-z]+)-(like|worthy)(?:s|es)?", w) or \
        re.fullmatch(r"([a-z]+)-(worth)ies", w)
    if m and ((m.group(2) == "like" and m.group(1) != "credit"
               and (m.group(1) in _NOUNS or m.group(1) in _WORTHY_STEMS))
              or (m.group(2) in ("worthy", "worth")
                  and m.group(1) in _WORTHY_STEMS)):
        return True  # productive hyphenated noun-like/worthy prose (+plural)
    w = w.replace("-", "")
    if any(c != w and (c in _DERIVED or c in _PROSE)
           for c in _plural_cands(w)):
        return True  # beauties/beautys, creditworthies, featherlikes
    if w in _DERIVED or w in _PROSE:
        return True
    if w.endswith("ly") and len(w) > 4:
        # -ly adverbs of known adjectives only: beautifully, happily,
        # gently, visibly, creditworthily kept; darkfully/zorblaxly and
        # noun-stem coinages darknessly/beautyly/feather-likely redact.
        stems = {w[:-2], w[:-2] + "le"}
        if w.endswith("ily"): stems.add(w[:-3] + "y")
        if w.endswith("ibly"): stems.add(w[:-4] + "ible")
        if w.endswith("ably"): stems.add(w[:-4] + "able")
        stems = {c for c in stems if c not in _NOUNS
                 and c not in _CONCRETE_TAIL and c not in _ABS_NOUN
                 and not c.endswith(("ness","ship","hood","ment","ity",
                    "tion","sion","ance","ence","dom","ism","acy","tude",
                    "like"))}
        if any(c in _PROSE or c in _DERIVED
               for c in stems):
            return True
    if w in _PROSE or _abstractish(w):
        return True
    for suf in ("written","broken","spoken","chosen","frozen"):
        if w.endswith(suf) and len(w) > len(suf):
            stem = w[:-len(suf)]
            return stem in _PROSE or stem in _NOUNS or stem in _DERIVED
    for suf, add in (("iest","y"),("ier","y"),("est",""),("er",""),
                     ("est","e"),("er","e")):
        if w.endswith(suf) and len(w) > len(suf) + 2:
            stem = w[:-len(suf)] + add
            cands = {stem, stem[:-1] if len(stem) > 3 and stem[-1] == stem[-2] else stem}
            if any(c in _PROSE or c in _DERIVED for c in cands):
                return True
    return (len(w) >= 5 and _stem_known(w, ("ful","ous","ive","able","ible","ish",
                                   "like","worthy","less")))
_RI = "[\U0001F1E6-\U0001F1FF]"
def _is_enclosed(c):
    if not c: return False
    cp = ord(c)
    return (0x2460 <= cp <= 0x24ff or 0x2776 <= cp <= 0x2793
            or 0x1f100 <= cp <= 0x1f10c or 0x1f150 <= cp <= 0x1f189
            or 0x3248 <= cp <= 0x324f)
def _enc_digit(c):
    f = _ENCLOSED.get(ord(c)) or unicodedata.normalize("NFKC", c)
    return f.isdigit()
def _space_enclosed(t):
    """Consecutive enclosed digits are separate glyphs (steps 1 2 3,
    scores 11 12), not a merged number; enclosed letters merge into
    words (Devon, password). Digit spacing is suppressed for a whole
    run that directly follows a credential keyword (password: 1 2 3 4
    enclosed stays one token for redaction, however long)."""
    out, secret_run = [], False
    for i, c in enumerate(t):
        prev = t[i-1] if i else ""
        if not _is_enclosed(c) and not _is_enclosed(prev):
            secret_run = False
        if _is_enclosed(c) and not _is_enclosed(prev):
            ctx = t[max(0, i-40):i].lower()
            secret_run = bool(re.search(
                r"(?<![a-z])(password|passwd|secret|token|api|key|pwd)"
                r"\s*(?:is|[:=]+|->|-)?\s*$", ctx))
        boundary = (_is_enclosed(prev) and _is_enclosed(c)
                    and (_enc_digit(prev) or _enc_digit(c))) or \
            (prev in "0123456789" and _is_enclosed(c) and _enc_digit(c)) or \
            (_is_enclosed(prev) and _enc_digit(prev) and c in "0123456789")
        if boundary and not secret_run:
            out.append(" ")
        out.append(c)
    return "".join(out)
def _circle_repl(m):
    left, pre, circ, post, right = m.groups()
    l, r = (left or "").lower(), (right or "").lower()
    secretish = (l in _KW_TOKENS or r in _KW_TOKENS
                 or any(k in l for k in ("password", "secret", "token"))
                 or any(k in r for k in ("password", "secret", "token"))
                 or l + r in ("apikey", "accesstoken", "secretkey")
                 or (len(l) >= 4 and len(r) >= 4
                     and any(c.isdigit() for c in l)
                     and any(c.isalpha() for c in l)
                     and any(c.isdigit() for c in r)
                     and any(c.isalpha() for c in r)))
    if _tail_ok(r) and l in _KW_TOKENS:
        return m.group(0)  # prose compound: secret\u25cfsauce stays intact
    if (l, r) in (("access","token"),("secret","key"),("api","key")):
        tail = re.match(r"(?:[" + _CIRCLES + r"]|" + _RI + r"|\s)+([A-Za-z]+(?:-[A-Za-z]+)*)",
                        m.string[m.end():])
        if tail and _tail_ok(tail.group(1)):
            return m.group(0)  # access\u25cftoken\u25cfeconomy boundary kept
    if secretish and left and right:
        return f"{left} - {right}"
    return m.group(0)  # legit caption glyph: score 3\u25cf2 stays 3\u25cf2
def _fold_circles(t):
    """Enclosed alphanumerics fold to plain text; decorative circles
    dash-separate only in credential context (password\u25cfx redacts),
    elsewhere the glyph is preserved (score 3\u25cf2, red \u25cf blue)."""
    t = "".join(_ENCLOSED.get(ord(c), c) for c in t)
    # regional-indicator flags are preserved (\U0001F1FA\U0001F1F8 stays a
    # flag, not US); only credential-context RI use collapses below
    for _ in range(3):
        t = re.sub(r"\(([A-Za-z0-9])\)(?=\([A-Za-z0-9]\)|[A-Za-z0-9])",
                   r"\1", t)
        t = re.sub(r"(?<=[A-Za-z0-9])\(([A-Za-z0-9])\)", r"\1", t)
    for kw in ("password", "passwd", "secret", "token", "access", "api",
               "key", "apikey", "secretkey", "accesstoken"):
        sep = "(?:[" + _CIRCLES + "]|" + _RI + ")*"
        pat = sep.join(kw)
        def _collapse(m, kw=kw):
            if not re.search("[" + _CIRCLES + "]|" + _RI, m.group(0)):
                return m.group(0)
            if kw in ("accesstoken", "secretkey", "apikey"):
                tail = re.match(r"(?:[" + _CIRCLES + r"]|" + _RI +
                                r"|\s)+([A-Za-z]+(?:-[A-Za-z]+)*)", m.string[m.end():])
                if tail and _tail_ok(tail.group(1)) and \
                        not _abs_noun(tail.group(1).lower()) and \
                        not re.search(r"(?:[" + _CIRCLES + r"]|" + _RI +
                                      r")\s*[A-Za-z0-9]",
                                      m.string[m.end():][tail.end():]):
                    return m.group(0)
            return kw
        t = re.sub(pat + r"(?![A-Za-z0-9])", _collapse, t, flags=re.I)
        # RI-spelled keyword letters (flag-letter PASS + word) collapse too
        pat2 = "".join("(?:" + c + "|" + chr(0x1F1E6 + ord(c) - 97) + ")"
                       for c in kw)
        def _collapse2(m, kw=kw):
            if not re.search(_RI, m.group(0)):
                return m.group(0)
            if kw in ("accesstoken", "secretkey", "apikey"):
                tail = re.match(r"(?:[" + _CIRCLES + r"]|" + _RI +
                                r"|\s)+([A-Za-z]+(?:-[A-Za-z]+)*)", m.string[m.end():])
                if tail and _tail_ok(tail.group(1)) and \
                        not _abs_noun(tail.group(1).lower()) and \
                        not re.search(r"(?:[" + _CIRCLES + r"]|" + _RI +
                                      r")\s*[A-Za-z0-9]",
                                      m.string[m.end():][tail.end():]):
                    return m.group(0)
            return kw
        t = re.sub(pat2 + r"(?![A-Za-z0-9])", _collapse2, t, flags=re.I)
    return re.sub(r"([A-Za-z0-9]+)?(\s*)([" + _CIRCLES + r"]+)(\s*)"
                  r"([A-Za-z0-9]+(?:-[A-Za-z]+)*)?", _circle_repl, t)

def _clean(text):
    t = str(text or "")
    def _num_sep(m):
        g = m.group(1); n = int(g[1:], 16) if g[0] in "xX" else int(g)
        return "-" if (1 <= n <= 8 or n == 0x0b or 0x0e <= n <= 0x1f
                       or n == 0x7f or 0xfdd0 <= n <= 0xfdef
                       or (n & 0xfffe) == 0xfffe) else m.group(0)
    t = re.sub(r"&#([xX][0-9a-fA-F]+|\d+);?", _num_sep, t)
    for _ in range(8):  # multi-encoded entities decode too
        t = _html.unescape(t)
    t = _space_enclosed(t)  # enclosed glyphs stay separate (1 2 3)
    t = unicodedata.normalize("NFKC", t)  # fullwidth/math/circled/small forms
    _suf = (r"(likes|worthies|nesses|like|worthy|ness|less|ful|ous|ish|"
            r"ship|hood|ment|ity|dom|ism|acy|tude|ance|ence|written|"
            r"broken|spoken|chosen|frozen|ly|some|someness)")
    # Hyphen respellings canonicalise: feather - like / feather- like /
    # feather_like / feather--like all match feather-like (and dark - like
    # matches dark-like coinage redaction, not dark prose + trailing like).
    t = re.sub(r"([A-Za-z]+)(?:\s+(?:[-\u2010-\u2015\u2212]\s*)+|"
               r"\s*(?:[-\u2010-\u2015\u2212]\s+)+)" + _suf + r"\b",
               r"\1-\2", t, flags=re.I)
    t = re.sub(r"([A-Za-z]+)[-_]{2,}([A-Za-z]+)", r"\1-\2", t)
    t = re.sub(r"([A-Za-z]+)_+" + _suf + r"\b", r"\1-\2", t, flags=re.I)
    t = _fold_circles(t)
    t = t.replace("\u017f", "s").replace("\u212a", "K").replace("\u2800", " ")
    t = t.translate({0x430: "a", 0x435: "e", 0x43e: "o", 0x440: "p",
                     0x441: "c", 0x445: "x", 0x443: "y", 0x456: "i",
                     0x458: "j", 0x0454: "e", 0x3b1: "a", 0x3b5: "e",
                     0x3b9: "i", 0x3ba: "k", 0x3bd: "v", 0x3bf: "o",
                     0x3c1: "p", 0x3c4: "t", 0x3c5: "u", 0x3c7: "x",
                     0x410: "A", 0x412: "B", 0x415: "E", 0x41a: "K",
                     0x41c: "M", 0x41d: "H", 0x41e: "O", 0x420: "P",
                     0x421: "C", 0x422: "T", 0x425: "X"})
    t = re.sub(r"[\ufdd0-\ufdef\ufffe\uffff\U0001fffe\U0001ffff"
               r"\U0002fffe\U0002ffff\U0003fffe\U0003ffff\U0004fffe"
               r"\U0004ffff\U0005fffe\U0005ffff\U0006fffe\U0006ffff"
               r"\U0007fffe\U0007ffff\U0008fffe\U0008ffff\U0009fffe"
               r"\U0009ffff\U000afffe\U000affff\U000bfffe\U000bffff"
               r"\U000cfffe\U000cffff\U000dfffe\U000dffff\U000efffe"
               r"\U000effff\U000ffffe\U000fffff\U0010fffe\U0010ffff]",
               "-", t)  # noncharacters are separators, not glue
    t = re.sub(r"[\u2010-\u2015\u2212\uff0d\ufe63\u2043\u2e3a\u2e3b\uff70\u2017]", "-", t)
    t = re.sub(r"<[^>]*>", "", t)
    t = t.replace("\t", " ")
    t = re.sub(r"[\u00ad\u034f\u180e\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff\ufe00-\ufe0f\u061c\u20d0-\u20f0\ufffd\U000e0000-\U000e007f\U000e0100-\U000e01ef\x00-\x1f\x7f]", "", t)
    t = re.sub(r"(?<=[A-Za-z])\u0301(?=[A-Za-z\-])", "", t)
    _a, _e, _i, _o, _u = "[a\u00e0-\u00e5]", "[e\u00e8-\u00eb]", \
        "[i\u00ec-\u00ef]", "[o\u00f2-\u00f6]", "[u\u00f9-\u00fc]"
    kw = (rf"(?:p{_a}ssw{_o}rds?|p{_a}sswd|pwd|"
          rf"s{_e}cr{_e}t(?:[\s_\-]*k{_e}ys?)?|"
          rf"{_a}p{_i}[\s_\.\-/+:]*k{_e}ys?|"
          rf"{_a}cc{_e}ss[\s_\-]*t{_o}k{_e}n|t{_o}k{_e}ns?)")
    def _kw_repl(m):
        kwd, sep, val = m.group(1).lower(), m.group(2), m.group(4)
        core = val.strip(".,;:!?\"')]").lower()
        nxt = m.group(5) or ""
        tail = (" [redacted]" if any(c.isdigit() for c in nxt)
                else " " + nxt) if nxt else ""
        copula = sep.strip().lower() in ("is", "was")
        cred0 = kwd.startswith(("password","passwd","pwd","api","access")) \
            or "key" in kwd
        if copula and not cred0 and re.fullmatch(r"[a-z]+(?:-[a-z]+)*", core) \
                and _predicateish(core):
            if nxt:
                nc = nxt.strip(".,;:!?\"')]").lower()
                if any(c.isdigit() for c in nxt) or (len(nc) >= 4
                        and nc.isalpha() and nc not in _PROSE
                        and not _predicateish(nc)):
                    return (m.group(1) + m.group(2) + m.group(3)
                            + m.group(4) + " [redacted]")
            return m.group(0)  # token is belongingness/growing
        if cred0 and re.search("[" + _CIRCLES + "]|" + _RI, sep) \
                and _abs_noun(core):
            return "[redacted]" + tail  # password\u25cfdarkness = assignment
        if re.search("[" + _CIRCLES + "]|" + _RI, sep) \
                and (_predicateish(core) or _tail_ok(core)):
            return m.group(0)  # secret\u25cfdarkness compound subject
        if kwd in ("access","secret","api") and core in ("token","key") \
                and nxt and (nxt.strip(".,;:!?\"')]").lower() in _PROSE
                             or _abstractish(nxt.lower())) \
                and re.search("[" + _CIRCLES + "]|" + _RI, sep):
            return m.group(0)  # access\u25cftoken economy
        if re.fullmatch(r"[a-z]+", core) and core in _PROSE:
            # noun-prose only for token/secret; password is symbol assigns
            noun = {"symbol","gesture","coin","sign","word","reminder",
                    "placeholder","example","sample","demo","representation",
                    "souvenir","gift","keepsake","memento","recipe","menu",
                    "ingredient","ingredients","weapon","garden","society",
                    "service","agent","mission","level","place","room","door",
                    "life","love","history","world","success","happiness",
                    "beauty","power","strength","wisdom","knowledge","sauce",
                    "economy","manager"}
            abstract = {"gratitude","friendship","patience",
                "consistency","love","trust","hope","joy","peace","kindness",
                "courage","honesty","loyalty","freedom","justice","truth",
                "faith","grace","mercy","forever"} | _ABSTRACT
            cred = kwd.startswith(("password","passwd","pwd","api",
                                   "access")) or "key" in kwd
            if core in abstract and (cred or sep.strip() in
                                     (":","=","-","equals","->")):
                return "[redacted]" + tail
            if core in noun and cred and not re.fullmatch(
                    "(?:[" + _CIRCLES + "]|" + _RI + ")+", sep.strip()):
                # circle compound password\u25cfmanager preserved; assignment redacts
                return "[redacted]" + tail
            if any(c.isdigit() for c in nxt):
                return "[redacted]"
            return m.group(0)
        if re.search("[" + _CIRCLES + "]|" + _RI, val):
            segs = [x.lower() for x in re.split(
                "(?:[" + _CIRCLES + "]|" + _RI + ")+", val) if x]
            if kwd in ("apikey","accesstoken","secretkey","access",
                       "secret","api","password","token") and len(segs) > 1 and any(
                    _abs_noun(x.strip(".,;:"))
                    or not _tail_ok(x.strip(".,;:"))
                    for x in segs[1:]):
                return "[redacted]" + tail  # chained cred compound value
            if len(segs) > 1 and segs[0] in ("token","key") and \
                    kwd in ("access","secret","api") and \
                    _abs_noun(segs[1].strip(".,;:")):
                return "[redacted]" + tail  # api\u25cfkey\u25cfdarkness
            if segs and segs[0] in _PROSE and all(
                    x.strip(".,;:").isalpha()
                    and _tail_ok(x.strip(".,;:")) for x in segs):
                return m.group(0)  # chained compound secret\u25cfsauce\u25cfnight
            if len(segs) > 1 and segs[0] in ("token","key") and all(
                    x.strip(".,;:").isalpha() and _tail_ok(x.strip(".,;:"))
                    for x in segs[1:]):
                return m.group(0)  # access\u25cftoken\u25cfeconomy
        return "[redacted]" + tail
    _csep = r"(?:[" + _CIRCLES + r"]|" + _RI + r"|[\s_\-/.\u2022\u00b7*+~|])*"
    _nsep = r"(?:[" + _CIRCLES + r"]|" + _RI + r"|[\s_\-/.\u2022\u00b7*+~|:])+"
    def _compound_copula(m):
        val = m.group(7); core = val.strip(".,;:!?\"')]").lower()
        if _predicateish(core) and not any(c.isdigit() for c in val):
            return m.group(0)
        return (m.group(1) + m.group(2) + m.group(3) + m.group(4)
                + m.group(5) + m.group(6) + "[redacted]")
    t = re.sub(r"(?i)(?<![A-Za-z0-9_])(password|passwd|pwd|secret|token|"
               r"access" + _csep + r"token|api" + _csep + r"key|secret" + _csep + r"key)"
               r"(" + _nsep + r")((?!(?:is|was|equals)\b)[A-Za-z]+[.,;]?(?:"
               + _nsep + r"(?!(?:is|was|equals)\b)[A-Za-z]+[.,;]?){0,2}?)"
               r"(\s*)(is|was|equals|=|:|->)"
               r"(\s+(?:(?:not|really|just|now|the|a|an|very|so|quite|"
               r"actually|probably|maybe|almost|nearly|pretty|only|even|"
               r"still|already|pure|total|absolute|sheer|utter|complete|perfect|true|real|entire|whole|full|mere|simple|plain)\s+)*)(\S+)", _compound_copula, t)
    def _modifier_bypass(m):
        kwd, val = m.group(1).lower(), m.group(4)
        core = val.strip(".,;:!?\"')]").lower()
        cred = kwd.startswith(("password","passwd","pwd","api","access")) \
            or "key" in kwd
        abstract = {"symbol","sauce","love","gratitude","friendship",
                    "patience","consistency","trust","hope","joy","peace",
                    "kindness","courage","honesty","loyalty","freedom",
                    "justice","truth","faith","grace","mercy","economy",
                    "manager","gesture","coin","sign","word","reminder",
                    "placeholder","example","sample","demo","recipe","menu"} \
            | _ABSTRACT
        if _predicateish(core) and not (
                cred and (core not in _PROSE or core in abstract
                          or _abstractish(core)
                          or core.endswith("ing"))) and \
                not any(c.isdigit() for c in val):
            return m.group(0)
        return m.group(1) + m.group(2) + m.group(3) + "[redacted]"
    t = re.sub(r"(?i)(?<![A-Za-z0-9_])(" + kw + r")(\s+(?:is|was)\s+)"
               r"((?:(?:not|really|just|now|the|a|an|very|so|quite|actually|"
               r"probably|maybe|almost|nearly|pretty|only|even|still|already|pure|total|absolute|sheer|utter|complete|perfect|true|real|entire|whole|full|mere|simple|plain)"
               r"\s+)+)(\S+)", _modifier_bypass, t)
    t = re.sub(r"(?i)(?<![A-Za-z0-9_])(" + kw + r")" +
               r"((?:\s*(?:(?:is|was|equals)\b|[:=]+|->|-|&[A-Za-z]+;?|[^A-Za-z0-9\s]{1,3}))+)(\s*)(\S+)(?:\s+((?!(?:secret|token|password|passwd|pwd|api|access|key)\b)\S+))?", _kw_repl, t)
    t = re.sub(r"(?i)(?<![A-Za-z0-9_])(?:api|access|key)(?:\s+(?:is|was|equals)\s+|\s*[:=]+\s*|\s*->\s*|\s*-\s*)"
               r"(?=[A-Za-z0-9_\-]*\d)[A-Za-z0-9_\-]{6,}", "[redacted]", t)
    t = re.sub(r"(?i)(?<![A-Za-z0-9_])(?:api|access|key)\s*-\s*"
               r"(?=[A-Za-z0-9_\-]*\d)[A-Za-z0-9_\-]{6,}", "[redacted]", t)
    t = re.sub(r"(?i)(?<![A-Za-z0-9_])keys?\s*(?:[:=]+|->|-)\s*"
               r"(?=[A-Za-z0-9_\-]*\d)[A-Za-z0-9_\-]{6,}", "[redacted]", t)
    t = re.sub(r"(?i)(?<![A-Za-z0-9_])" + kw + r"[\s_0]+"
               r"(?=[A-Za-z0-9_\-]*\d)[A-Za-z0-9_\-]{6,}", "[redacted]", t)
    t = re.sub(r"(?i)(?:sk|ghp|gho|hf|npm|xai|glpat|whsec|shpat|gsk)"
               r"(?:\s*-\s*|&[A-Za-z]+;?\s*|[\U0001F1E6-\U0001F1FF]+)[A-Za-z0-9_\-]{6,}",
               "[redacted]", t)
    t = re.sub(r"(?i)(?:s[k\u1e31]|ghp|gho|github_pat|xox[baprs]|hf|glpat|npm|whsec|shpat|xai|gsk|dckr_pat)[-_][A-Za-z0-9_\-]{6,}",
               "[redacted]", t)
    t = re.sub(r"(?:ASIA[0-9A-Z]{16}|SG\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}|ya29\.[A-Za-z0-9_\-]{10,})",
               "[redacted]", t)
    t = re.sub(r"(?<![0-9A-Za-z])(?:[0-9][ \-\.]?){12,18}[0-9](?![0-9A-Za-z])",
               lambda m: "[redacted]" if sum(c.isdigit() for c in m.group()) >= 13 else m.group(), t)
    t = re.sub(r"\bsk-\s+[A-Za-z0-9_\-]{8,}\b", "[redacted]", t)
    t = re.sub(r"AKIA[0-9A-Z]{16}", "[redacted]", t)
    t = re.sub(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{4,}\b",
               "[redacted]", t)
    t = re.sub(r"(?<![A-Za-z0-9_\-])[A-Za-z0-9_\-]{28,}(?![A-Za-z0-9_\-])",
               lambda m: "[redacted]" if (any(c.isdigit() for c in m.group())
               and any(c.isalpha() for c in m.group()))
               or (len(m.group()) >= 36 and any(c.isupper() for c in m.group())
                   and any(c.islower() for c in m.group())) else m.group(), t)
    return t.strip()[:240]

def kinetic_words(text, start, dur):
    words = _clean(text).split()
    if not words:
        return []
    step = dur / len(words)
    return [{"word": w, "start": round(start + i * step, 3),
             "end": round(start + (i + 1) * step, 3),
             "delay": round(i * 0.06, 3)} for i, w in enumerate(words)]

def _stamp(sec, comma=True):
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{',' if comma else '.'}{ms:03d}"

def compile_timeline(scenes, fps=30, bpm=90, style="aurora-glass"):
    """Deterministic programmatic-video timeline (Remotion/HyperFrames
    shape): frame count, per-scene camera/kinetic words, SRT+VTT
    captions, a Tone-style audio pattern and an honest export plan."""
    if style not in _STYLE:
        raise ValueError(f"unknown style {style!r}")
    if not (1 <= int(fps) <= 60):
        raise ValueError("fps must be 1..60")
    if isinstance(scenes, (bytes, dict)) or isinstance(scenes, (int, float)):
        raise TypeError("scenes must be a list of scene texts/dicts")
    scenes = [scenes] if isinstance(scenes, str) else list(scenes or [])
    if not scenes:
        raise ValueError("at least one scene")
    out, t = [], 0.0
    for raw in list(scenes)[:24]:
        sc = {"text": raw} if isinstance(raw, str) else dict(raw or {})
        text = _clean(sc.get("text")) or "Devon"
        dur = max(.5, min(30.0, float(sc.get("dur") or 2.5)))
        shot = sc.get("shot") if sc.get("shot") in SHOTS else "wide"
        out.append({"text": text, "start": round(t, 3), "end": round(t + dur, 3),
                    "dur": dur, "shot": shot, "camera": SHOTS[shot],
                    "frames": int(round(dur * fps)),
                    "words": kinetic_words(text, t, dur),
                    "transition": (_clean(sc.get("transition"))[:40]
                                   if _clean(sc.get("transition")) else "spring-cut")})
        t += dur
    srt = "\n\n".join(f"{i+1}\n{_stamp(s['start'])} --> {_stamp(s['end'])}\n"
                      f"{_html.escape(s['text'])}" for i, s in enumerate(out))
    vtt = "WEBVTT\n\n" + "\n\n".join(
        f"{_stamp(s['start'], False)} --> {_stamp(s['end'], False)}\n"
        f"{_html.escape(s['text'])}" for s in out)
    return {
        "style": _STYLE[style], "fps": int(fps), "bpm": bpm,
        "duration": round(t, 3), "frames": int(round(t * fps)),
        "scenes": out, "captions_srt": srt + "\n", "captions_vtt": vtt + "\n",
        "audio": audio_pattern(bpm, t),
        "shot_list": [{"scene": i + 1, "shot": s["shot"], "camera": s["camera"],
                       "at": s["start"]} for i, s in enumerate(out)],
        "export": {
            "browser": "WebM via canvas.captureStream + MediaRecorder when supported",
            "downloads": ["json", "srt", "vtt", "png-frame"],
            "variants": export_variants(scenes),
            "honest": "no server MP4 renderer — WebM is recorded live in "
                      "your browser; JSON/SRT/VTT/PNG always download",
        },
    }


# ---------------------------------------------------------------- exports
# Multi-platform variants (FFmpeg-skill shape: every size at once),
# deterministic geometry only — no server renderer is claimed.
VARIANTS = [
    {"id": "vertical", "label": "Vertical 9:16", "w": 1080, "h": 1920,
     "platforms": ["tiktok", "reels", "shorts"], "safe": {"top": .12, "bottom": .22, "side": .06},
     "caption_chars": 24, "caption_lines": 3},
    {"id": "portrait", "label": "Portrait 4:5", "w": 1080, "h": 1350,
     "platforms": ["feed"], "safe": {"top": .08, "bottom": .14, "side": .06},
     "caption_chars": 30, "caption_lines": 3},
    {"id": "square", "label": "Square 1:1", "w": 1080, "h": 1080,
     "platforms": ["feed", "x"], "safe": {"top": .08, "bottom": .14, "side": .06},
     "caption_chars": 32, "caption_lines": 3},
    {"id": "wide", "label": "Wide 16:9", "w": 1920, "h": 1080,
     "platforms": ["youtube", "x"], "safe": {"top": .06, "bottom": .12, "side": .05},
     "caption_chars": 42, "caption_lines": 2},
]

def _disp_w(text):
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else
               0 if unicodedata.combining(c) or c == "\u200d"
               or unicodedata.category(c) in ("Mn", "Mc", "Me") else 1
               for c in text)

def _wrap_lines(text, width):
    lines, cur = [], ""
    for w in _clean(text).split():
        while _disp_w(w) > width:  # unbreakable: hard-split at grapheme-safe edge
            if cur: lines.append(cur); cur = ""
            cut, acc = 0, 0
            while cut < len(w) and acc + _disp_w(w[cut]) <= width:
                acc += _disp_w(w[cut]); cut += 1
            while cut > 1 and cut < len(w) and (unicodedata.combining(w[cut])
                                                 or w[cut] == "\u200d"
                                                 or w[cut-1] == "\u200d"):
                cut -= 1
            lines.append(w[:cut]); w = w[cut:]
        if cur and _disp_w(cur) + 1 + _disp_w(w) > width:
            lines.append(cur); cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur: lines.append(cur)
    return lines or [""]

_RTL = re.compile(r"[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufeff\U00010d00-\U00010d8f\U0001e900-\U0001e95f]")
def _direction(text):
    """Strong-direction verdict for a caption: rtl when RTL letters
    dominate, mixed when both scripts are present, else ltr."""
    rtl = len(_RTL.findall(text or ""))
    ltr = sum(1 for c in (text or "") if c.isalpha() and not _RTL.match(c))
    if rtl and rtl > ltr: return "rtl"
    if rtl: return "mixed"
    return "ltr"

def _em_width(text):
    """Conservative bold-glyph width estimate in em (W/M near 1em)."""
    w = 0.0
    for c in text:
        if unicodedata.east_asian_width(c) in "WF": w += 1.0
        elif unicodedata.combining(c) or c == "\u200d": pass
        elif c in "WM@%": w += 1.16
        elif c in "mw": w += 1.06
        elif c in "OQ": w += .84
        elif c.isupper(): w += 1.02 if ord(c) > 0x24f else .82
        elif c.isdigit(): w += .64
        elif c in "iljtf.,:;'|! ": w += .36
        elif _RTL.match(c): w += .58
        elif ord(c) >= 0x1F300: w += 1.15
        elif c.isalpha(): w += .92 if ord(c) > 0x24f else .68
        else: w += .92
    return w

def _render_spec(v, fits):
    """Deterministic canvas render geometry for one variant: the
    pixel plan the browser canvas draws (orb radius is the base;
    camera zoom/spring may scale it up to ~1.39x inside the safe zone) (safe rect, caption box with
    per-line y positions inside the safe zone, orb, fonts). Overflow
    scenes keep their verdict; lines beyond the caption box are counted
    in overflow_lines, never silently dropped from the plan."""
    W, H, safe = v["w"], v["h"], v["safe"]
    sx, sy = round(safe["side"] * W), round(safe["top"] * H)
    sw, sh = W - 2 * sx, H - sy - round(safe["bottom"] * H)
    font = max(18, int(sw / (v["caption_chars"] * 0.68)))
    line_h = round(font * 1.28)
    box_h = line_h * v["caption_lines"]
    box_y = sy + sh - box_h
    scenes = []
    for f in fits:
        shown = f["lines"][:v["caption_lines"]]
        scenes.append({"scene": f["scene"], "fits": f["fits"],
                       "overflow_lines": f["overflow_lines"],
                       "overflow_text": f["lines"][v["caption_lines"]:],
                       "direction": f.get("direction", "ltr"),
                       "lines": [{"text": t, "x": W // 2,
                                  "direction": _direction(t),
                                  "y": box_y + line_h * (i + 1) - round(font * .28)}
                                 for i, t in enumerate(shown)]})
    return {"canvas": {"w": W, "h": H},
            "safe_rect": {"x": sx, "y": sy, "w": sw, "h": sh},
            "caption_box": {"x": sx, "y": box_y, "w": sw, "h": box_h,
                            "font_px": font, "line_height": line_h,
                            "max_lines": v["caption_lines"]},
            "orb": {"cx": W // 2, "cy": round(sy + sh * .38),
                    "r": round(min(W, H) * .16)},
            "title_font_px": round(min(W, H) * .045),
            "scenes": scenes,
            "honest": "browser canvas renders at canvas.w x canvas.h; "
                      "WebM is recorded live from that canvas, "
                      "no server MP4 renderer"}

def variant_render_plan(scenes, variant_id):
    """Render plan for one named variant (vertical|portrait|square|wide)."""
    for v in export_variants(scenes):
        if v["id"] == variant_id:
            return {"variant": v["id"], "label": v["label"],
                    "platforms": v["platforms"], "all_fit": v["all_fit"],
                    "dropped_scenes": v["dropped_scenes"],
                    "truncated_scenes": v["truncated_scenes"],
                    "render": v["render"]}
    raise ValueError(f"unknown variant {variant_id!r}")

def export_variants(scenes):
    """Per-platform geometry + caption-fit verdict per scene. Pure and
    deterministic; a scene that cannot fit is flagged, never truncated."""
    if isinstance(scenes, (str, bytes, dict)):
        raise TypeError("scenes must be a list of scene texts/dicts")
    raw = list(scenes or [])
    texts, truncated = [], 0
    for sc in raw[:24]:
        t = sc.get("text") if isinstance(sc, dict) else sc
        if len(str(t or "")) > 240: truncated += 1
        texts.append(_clean(t) or "Devon")
    out = []
    for v in VARIANTS:
        fits = []
        for i, t in enumerate(texts):
            lines = _wrap_lines(t, v["caption_chars"])
            sw = v["w"] - 2 * round(v["safe"]["side"] * v["w"])
            font = max(18, int(sw / (v["caption_chars"] * 0.68)))
            raw_widest = max((_em_width(l) for l in lines), default=0) * font
            widest = raw_widest * 1.12  # font-metric safety margin
            fits.append({"scene": i + 1, "lines": lines,
                         "direction": _direction(t),
                         "raw_est_width_px": round(raw_widest),
                         "fits": len(lines) <= v["caption_lines"] and widest <= sw,
                         "width_overflow": widest > sw,
                         "est_width_px": round(widest),
                         "overflow_lines": max(0, len(lines) - v["caption_lines"])})
        out.append({**copy.deepcopy(v), "aspect": round(v["w"] / v["h"], 4),
                    "input_scenes": len(raw),
                    "dropped_scenes": max(0, len(raw) - 24),
                    "truncated_scenes": truncated,
                    "caption_y": round(1 - v["safe"]["bottom"], 3),
                    "render": _render_spec(v, fits),
                    "scenes": fits,
                    "all_fit": bool(fits) and all(f["fits"] for f in fits)
                    and len(raw) <= 24 and not truncated})
    return out

# ---------------------------------------------------------------- home pose
def home_pose(state="idle", t=0.0, reduced=False):
    """Devon Home avatar pose at time t for a live avatar_state.

    Breathing/blink/typing/celebrate/sleep/blocked derived from the
    same states devon_home_state emits; reduced motion zeroes movement
    but keeps the state readable."""
    state = state if state in ("idle", "typing", "thinking", "celebrate",
                               "sleep", "blocked") else "idle"
    if reduced:
        return {"state": state, "bob": 0, "blink": 1.0 if state == "sleep" else 0,
                "arm_wave": 0, "typing": 0, "tilt": 0, "particles": 0,
                "glow": .35}
    breathe = math.sin(t * 1.6) * (0.012 if state == "sleep" else 0.02)
    blink = 1.0 if state == "sleep" else (1.0 if (t % 3.7) > 3.55 else 0.0)
    return {
        "state": state,
        "bob": round(breathe + (abs(math.sin(t * 5)) * .05
                                if state == "celebrate" else 0), 4),
        "blink": blink,
        "arm_wave": round(max(0.0, math.sin(t * 6)) if state == "celebrate"
                          else 0.0, 4),
        "typing": round(abs(math.sin(t * 9)) if state == "typing" else 0.0, 4),
        "tilt": round(math.sin(t * .8) * (4 if state == "thinking" else 1.5), 3),
        "particles": 26 if state == "celebrate" else 10 if state == "typing" else 6,
        "glow": .85 if state == "celebrate" else .35 if state == "blocked" else .6,
    }

def motion_status():
    return ("motion-v13: spring/easing/stagger + reduced-motion toggle, "
            "page transitions + micro-interactions, Devon Home pose "
            "animation, video studio timeline/kinetic captions/Tone-style "
            "audio, 15 styles, honest WebM/JSON/SRT/VTT/PNG export, "
            "4 platform variants 9:16/4:5/1:1/16:9 rendered on the "
            "browser canvas at full variant size with safe-zone guides "
            "+ caption-fit verdicts, RTL caption direction, "
            "fullwidth/API-KEY/full-HTML5-entity cleaners (exact JS fallback), "
            "enclosed glyphs spaced, circles dash only in credential "
            "context, flags preserved, secret/token prose kept, "
            "access-compound boundaries + exact derived-form prose kept, "
            "canvas shrink verdicts")

def motion_command(msg):
    """NL entry: 'make a video timeline: A | B | C' (shot list reply)."""
    m = re.match(r"(?i)(?:make|build|create)\s+(?:a\s+)?(?:video\s+)?"
                 r"timeline\s*[:\-]\s*(.+)", str(msg or "").strip())
    if not m:
        m = re.match(r"(?i)motion\s+styles?$", str(msg or "").strip())
        if m:
            return ("🎞 15 motion styles in Media studio: " +
                    ", ".join(s["label"] for s in STYLES) +
                    ". Open Media studio → Motion & video studio, pick one, "
                    "scrub the timeline, export WebM/SRT.", "media.motion.styles")
        return None
    parts = [p.strip() for p in re.split(r"\||\n", m.group(1)) if p.strip()]
    tl = compile_timeline(parts or ["Devon"])
    lines = [f"🎞 Timeline built: {len(tl['scenes'])} scene(s), "
             f"{tl['duration']}s at {tl['fps']}fps, style {tl['style']['label']}."]
    lines += [f"{s['scene']}. [{s['shot']} · {s['camera']}] "
              f"{tl['scenes'][s['scene']-1]['text']}" for s in tl["shot_list"]]
    if len(parts) > 24:
        lines.append(f"({len(parts)-24} scene(s) dropped — 24 max, flagged not hidden.)")
    lines.append("Open Media studio → Motion & video studio to play, scrub, "
                 "hear the beat and export (WebM in-browser, SRT/VTT/JSON "
                 "download — no server MP4, labelled honestly).")
    return "\n".join(lines), "media.motion.timeline"

# ---------------------------------------------------------------- surface
MOTION_CSS = r"""
/* motion-v1: tokens + page transitions + micro-interactions */
:root{--ease-out:cubic-bezier(.22,1,.36,1);--ease-spring:cubic-bezier(.34,1.56,.64,1);
--ease-inout:cubic-bezier(.65,0,.35,1);--dur-fast:.16s;--dur-med:.38s}
.page.active{animation:devon-page-in var(--dur-med) var(--ease-out)}
@keyframes devon-page-in{from{opacity:0;transform:translateY(14px) scale(.995)}to{opacity:1;transform:none}}
button,.mini,.chip,.navbtn,.door,.presetbtn{transition:transform var(--dur-fast) var(--ease-out),box-shadow var(--dur-fast),border-color var(--dur-fast)}
button:active,.mini:active,.chip:active{transform:scale(.96)}
.door:hover{transform:translateY(-4px) scale(1.01);box-shadow:0 14px 34px rgba(124,58,237,.22)}
.navbtn:hover{transform:translateX(3px)}
:focus-visible{outline:3px solid rgba(167,139,250,.75);outline-offset:2px}
.msg{animation:devon-msg-in .32s var(--ease-spring)}
@keyframes devon-msg-in{from{opacity:0;transform:translateY(8px) scale(.98)}to{opacity:1;transform:none}}
.motion-stagger>*{animation:devon-msg-in .45s var(--ease-out) backwards}
#home-motion-glow{position:absolute;inset:0;pointer-events:none;border-radius:20px;
background:radial-gradient(420px 220px at var(--hx,50%) var(--hy,38%),rgba(167,139,250,.34),transparent 70%);
transition:opacity .6s var(--ease-inout)}
#home-rooms button{transition:transform .25s var(--ease-spring)}
#home-rooms button:hover{transform:translateY(-3px) scale(1.04)}
.motion-studio{margin-top:18px;border-top:1px solid rgba(124,58,237,.25);padding-top:14px}
#motion-canvas{width:auto;height:auto;max-width:100%;max-height:72vh;margin:0 auto;
aspect-ratio:16/9;border-radius:16px;background:#f5f3ff;
border:1px solid rgba(124,58,237,.3);display:block}
#motion-scrub{width:100%;accent-color:#7c3aed}
.motion-shots{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}
.motion-shots span{font-size:12px;padding:4px 9px;border-radius:999px;
background:rgba(124,58,237,.12);border:1px solid rgba(124,58,237,.3)}
@media(prefers-reduced-motion:reduce){.page.active,.msg,.motion-stagger>*{animation:none!important}
button,.door,.navbtn,#home-rooms button{transition:none!important}}
html[data-motion="off"] .page.active,html[data-motion="off"] .msg,
html[data-motion="off"] .motion-stagger>*{animation:none!important}
html[data-motion="off"] *{transition:none!important}
"""

MOTION_HTML = r"""
<div class="motion-studio" id="motion-studio">
<h3>🎞 Motion &amp; video studio</h3>
<p class="muted">Programmatic video: write scenes, pick one of 15 motion styles,
play/scrub the timeline with kinetic captions and a synthesized beat, then export.
Export is honest — WebM is recorded live in your browser (canvas + MediaRecorder),
JSON/SRT/VTT/PNG always download; there is no server MP4 renderer. Pick an export size and the canvas itself renders at that variant's full pixel size with its safe zone outlined — captions that overflow the safe zone are flagged on-canvas, never silently truncated.</p>
<div class="setgrid">
<label class="wide">Scenes (one per line)<textarea id="motion-scenes" rows="3">Devon wakes up in her home
She builds your whole day
You just talk, she does it</textarea></label>
<label>Style<select id="motion-style"></select></label>
<label>Export size<select id="motion-variant">
<option value="wide">Wide 16:9 · YouTube/X</option>
<option value="vertical">Vertical 9:16 · TikTok/Reels/Shorts</option>
<option value="portrait">Portrait 4:5 · Feed</option>
<option value="square">Square 1:1 · Feed/X</option>
</select></label>
<label>Beat (bpm)<input id="motion-bpm" type="number" min="40" max="200" value="96"></label>
</div>
<canvas id="motion-canvas" width="960" height="540" aria-label="Motion video preview"></canvas>
<input id="motion-scrub" type="range" min="0" max="1000" value="0" aria-label="Scrub timeline">
<div class="rowbtns">
<button class="mini" id="motion-play" type="button">▶ Play with beat</button>
<button class="mini" id="motion-export" type="button">⬇ Export WebM</button>
<button class="mini" id="motion-srt" type="button">⬇ Captions SRT</button>
<button class="mini" id="motion-json" type="button">⬇ Timeline JSON</button>
<button class="mini" id="motion-png" type="button">⬇ PNG frame</button>
<button class="mini" id="motion-toggle" type="button">Motion: on</button>
</div>
<p class="muted" id="motion-msg"></p>
<h4>Shot list</h4><div class="motion-shots" id="motion-shots"></div>
</div>
"""

MOTION_JS = r"""
/* motion-v1: spring/easing, page+micro motion, home pose, video studio */
(function(){
"use strict";
const mq=window.matchMedia&&matchMedia("(prefers-reduced-motion: reduce)");
let motionOff=false;
try{motionOff=localStorage.getItem("devon-motion")==="off"}catch(e){}
const reduced=()=>motionOff||!!(mq&&mq.matches);
function applyMotion(){document.documentElement.dataset.motion=reduced()?"off":"on";
 const b=document.getElementById("motion-toggle");
 if(b)b.textContent="Motion: "+(reduced()?"off (reduced)":"on");}
const EASE={out:t=>1-Math.pow(1-t,3),inout:t=>t<.5?4*t*t*t:1-Math.pow(-2*t+2,3)/2,
 back:t=>1+2.70158*Math.pow(t-1,3)+1.70158*Math.pow(t-1,2)};
function springVal(t,k,d){k=k||170;d=d||14;const w=Math.sqrt(k),z=d/(2*Math.sqrt(k));
 if(z>=1)return 1-Math.exp(-w*t)*(1+w*t);const wd=w*Math.sqrt(1-z*z);
 return 1-Math.exp(-z*w*t)*(Math.cos(wd*t)+(z*w/wd)*Math.sin(wd*t));}
function staggerIn(root){if(reduced()||!root)return;
 [...root.children].slice(0,24).forEach((el,i)=>{
  el.animate([{opacity:0,transform:"translateY(12px) scale(.98)"},
   {opacity:1,transform:"none"}],{duration:420,delay:i*55,
   easing:"cubic-bezier(.22,1,.36,1)",fill:"backwards"});});}
function tiltDoor(el){if(reduced())return;
 el.addEventListener("pointermove",e=>{const r=el.getBoundingClientRect();
  const x=(e.clientX-r.left)/r.width-.5,y=(e.clientY-r.top)/r.height-.5;
  el.style.transform="perspective(700px) rotateY("+(x*7)+"deg) rotateX("+(-y*7)+"deg) translateY(-3px)";});
 el.addEventListener("pointerleave",()=>{el.style.transform="";});}
document.querySelectorAll(".door").forEach(tiltDoor);
/* page transition: wrap the existing showPage chain once, stagger cards */
if(typeof showPage==="function"&&!showPage._motion){
 const prev=showPage;
 showPage=function(name,fromHash){prev(name,fromHash);
  const page=document.querySelector(".page.active");
  if(page&&!reduced()){page.classList.remove("motion-stagger");
   void page.offsetWidth;page.classList.add("motion-stagger");
   staggerIn(page.querySelector(".card")||page);}
  if(name==="office")homeMotion.start();else homeMotion.stop();
  if(name==="media")studio.draw(studio.t);};
 showPage._motion=1;}
/* ---- Devon Home pose overlay: breathing glow follows live avatar_state */
const homeMotion={raf:0,
 start(){const wrap=document.getElementById("office-wrap");if(!wrap||this.raf)return;
  let glow=document.getElementById("home-motion-glow");
  if(!glow){glow=document.createElement("div");glow.id="home-motion-glow";wrap.appendChild(glow);}
  const step=now=>{const st=(window.homeState&&homeState.avatar_state)||
     ((typeof homeState!=="undefined"&&homeState)||{}).avatar_state||"idle";
   const t=now/1000;
   if(reduced()){glow.style.opacity=.35;}
   else{const bob=st==="celebrate"?Math.abs(Math.sin(t*5))*.08:Math.sin(t*1.6)*.03;
    glow.style.setProperty("--hy",(38-bob*100)+"%");
    glow.style.setProperty("--hx",(50+Math.sin(t*.8)*(st==="thinking"?7:3))+"%");
    glow.style.opacity=st==="blocked"?.3:st==="celebrate"?.95:.65;}
   if(document.getElementById("page-office").classList.contains("active"))
     this.raf=requestAnimationFrame(step);else this.raf=0;};
  this.raf=requestAnimationFrame(step);},
 stop(){if(this.raf)cancelAnimationFrame(this.raf);this.raf=0;}};
window.homeMotion=homeMotion;
/* ---- video studio: deterministic renderAt(t), kinetic captions, beat */
const STYLES=__STYLES__;
const VARIANTS={wide:{w:1920,h:1080,chars:42,lines:2,safe:{top:.06,bottom:.12,side:.05}},
vertical:{w:1080,h:1920,chars:24,lines:3,safe:{top:.12,bottom:.22,side:.06}},
portrait:{w:1080,h:1350,chars:30,lines:3,safe:{top:.08,bottom:.14,side:.06}},
square:{w:1080,h:1080,chars:32,lines:3,safe:{top:.08,bottom:.14,side:.06}}};
const SHOTS=["wide","closeup","orbit","tracking","hero","top"];
const CAM={wide:"slow push-in",closeup:"gentle handheld drift",orbit:"180 orbit",
 tracking:"lateral track",hero:"low-angle rise",top:"overhead slide"};
const $=id=>document.getElementById(id);
/* full HTML5 named-entity table, front-coded (2125 entries):
   fallback decode is exact, not a finite separator map */
const ENT_RAW="0AElig:c6;1MP:26;1acute:c1;1breve:102;1circ:c2;2y:410;1fr:1d504;1grave:c0;1lpha:391;1macr:100;1nd:2a53;1ogon:104;2pf:1d538;1pplyFunction:2061;1ring:c5;1scr:1d49c;2sign:2254;1tilde:c3;1uml:c4;0Backslash:2216;2rv:2ae7;3wed:2306;1cy:411;1ecause:2235;2rnoullis:212c;2ta:392;1fr:1d505;1opf:1d539;1reve:2d8;1scr:212c;1umpeq:224e;0CHcy:427;1OPY:a9;1acute:106;2p:22d2;3italDifferentialD:2145;2yleys:212d;1caron:10c;2edil:c7;2irc:108;2onint:2230;1dot:10a;1edilla:b8;2nterDot:b7;1fr:212d;1hi:3a7;1ircleDot:2299;6Minus:2296;6Plus:2295;6Times:2297;1lockwiseContourIntegral:2232;3seCurlyDoubleQuote:201d;aQuote:2019;1olon:2237;5e:2a74;2ngruent:2261;3int:222f;3tourIntegral:222e;2pf:2102;3roduct:2210;2unterClockwiseContourIntegral:2233;1ross:2a2f;1scr:1d49e;1up:22d3;3Cap:224d;0DD:2145;2otrahd:2911;1Jcy:402;1Scy:405;1Zcy:40f;1agger:2021;2rr:21a1;2shv:2ae4;1caron:10e;2y:414;1el:2207;3ta:394;1fr:1d507;1iacriticalAcute:b4;bDot:2d9;dubleAcute:2dd;bGrave:60;bTilde:2dc;3mond:22c4;2fferentialD:2146;1opf:1d53b;2t:a8;3Dot:20dc;3Equal:2250;2ubleContourIntegral:222f;6Dot:a8;8wnArrow:21d3;6LeftArrow:21d0;aRightArrow:21d4;aTee:2ae4;7ongLeftArrow:27f8;eRightArrow:27fa;aRightArrow:27f9;6RightArrow:21d2;bTee:22a8;6UpArrow:21d1;8DownArrow:21d5;6VerticalBar:2225;2wnArrow:2193;9Bar:2913;9UpArrow:21f5;4Breve:311;4LeftRightVector:2950;8TeeVector:295e;8Vector:21bd;eBar:2956;4RightTeeVector:295f;9Vector:21c1;fBar:2957;4Tee:22a4;7Arrow:21a7;4arrow:21d3;1scr:1d49f;2trok:110;0ENG:14a;1TH:d0;1acute:c9;1caron:11a;2irc:ca;2y:42d;1dot:116;1fr:1d508;1grave:c8;1lement:2208;1macr:112;2ptySmallSquare:25fb;5VerySmallSquare:25ab;1ogon:118;2pf:1d53c;1psilon:395;1qual:2a75;5Tilde:2242;3ilibrium:21cc;1scr:2130;2im:2a73;1ta:397;1uml:cb;1xists:2203;2ponentialE:2147;0Fcy:424;1fr:1d509;1illedSmallSquare:25fc;6VerySmallSquare:25aa;1opf:1d53d;2rAll:2200;2uriertrf:2131;1scr:2131;0GJcy:403;1T:3e;1amma:393;5d:3dc;1breve:11e;1cedil:122;2irc:11c;2y:413;1dot:120;1fr:1d50a;1g:22d9;1opf:1d53e;1reaterEqual:2265;cLess:22db;7FullEqual:2267;7Greater:2aa2;7Less:2277;7SlantEqual:2a7e;7Tilde:2273;1scr:1d4a2;1t:226b;0HARDcy:42a;1acek:2c7;2t:5e;1circ:124;1fr:210c;1ilbertSpace:210b;1opf:210d;2rizontalLine:2500;1scr:210b;2trok:126;1umpDownHump:224e;4Equal:224f;0IEcy:415;1Jlig:132;1Ocy:401;1acute:cd;1circ:ce;2y:418;1dot:130;1fr:2111;1grave:cc;1m:2111;2acr:12a;3ginaryI:2148;2plies:21d2;1nt:222c;3egral:222b;4rsection:22c2;2visibleComma:2063;9Times:2062;1ogon:12e;2pf:1d540;2ta:399;1scr:2110;1tilde:128;1ukcy:406;2ml:cf;0Jcirc:134;2y:419;1fr:1d50d;1opf:1d541;1scr:1d4a5;2ercy:408;1ukcy:404;0KHcy:425;1Jcy:40c;1appa:39a;1cedil:136;2y:41a;1fr:1d50e;1opf:1d542;1scr:1d4a6;0LJcy:409;1T:3c;1acute:139;2mbda:39b;2ng:27ea;2placetrf:2112;2rr:219e;1caron:13d;2edil:13b;2y:41b;1eftAngleBracket:27e8;5rrow:2190;9Bar:21e4;9RightArrow:21c6;4Ceiling:2308;4DoubleBracket:27e6;6wnTeeVector:2961;8Vector:21c3;eBar:2959;4Floor:230a;4RightArrow:2194;9Vector:294e;4Tee:22a3;7Arrow:21a4;7Vector:295a;5riangle:22b2;cBar:29cf;cEqual:22b4;4UpDownVector:2951;6TeeVector:2960;6Vector:21bf;cBar:2958;4Vector:21bc;aBar:2952;4arrow:21d0;4rightarrow:21d4;2ssEqualGreater:22da;4FullEqual:2266;4Greater:2276;4Less:2aa1;4SlantEqual:2a7d;4Tilde:2272;1fr:1d50f;1l:22d8;2eftarrow:21da;1midot:13f;1ongLeftArrow:27f5;8RightArrow:27f7;4RightArrow:27f6;4leftarrow:27f8;8rightarrow:27fa;4rightarrow:27f9;2pf:1d543;2werLeftArrow:2199;5RightArrow:2198;1scr:2112;2h:21b0;2trok:141;1t:226a;0Map:2905;1cy:41c;1ediumSpace:205f;2llintrf:2133;1fr:1d510;1inusPlus:2213;1opf:1d544;1scr:2133;1u:39c;0NJcy:40a;1acute:143;1caron:147;2edil:145;2y:41d;1egativeMediumSpace:200b;8ThickSpace:200b;bnSpace:200b;8VeryThinSpace:200b;2stedGreaterGreater:226b;6LessLess:226a;2wLine:a;1fr:1d511;1oBreak:2060;2nBreakingSpace:a0;2pf:2115;2t:2aec;3Congruent:2262;4upCap:226d;3DoubleVerticalBar:2226;3Element:2209;4qual:2260;8Tilde:2242,338;4xists:2204;3Greater:226f;aEqual:2271;aFullEqual:2267,338;aGreater:226b,338;aLess:2279;aSlantEqual:2a7e,338;aTilde:2275;3HumpDownHump:224e,338;7Equal:224f,338;3LeftTriangle:22ea;fBar:29cf,338;fEqual:22ec;5ss:226e;7Equal:2270;7Greater:2278;7Less:226a,338;7SlantEqual:2a7d,338;7Tilde:2274;3NestedGreaterGreater:2aa2,338;9LessLess:2aa1,338;3Precedes:2280;bEqual:2aaf,338;bSlantEqual:22e0;3ReverseElement:220c;4ightTriangle:22eb;gBar:29d0,338;gEqual:22ed;3SquareSubset:228f,338;fEqual:22e2;bperset:2290,338;hEqual:22e3;4ubset:2282,20d2;9Equal:2288;5cceeds:2281;bEqual:2ab0,338;bSlantEqual:22e1;bTilde:227f,338;5perset:2283,20d2;bEqual:2289;3Tilde:2241;8Equal:2244;8FullEqual:2247;8Tilde:2249;3VerticalBar:2224;1scr:1d4a9;1tilde:d1;1u:39d;0OElig:152;1acute:d3;1circ:d4;2y:41e;1dblac:150;1fr:1d512;1grave:d2;1macr:14c;2ega:3a9;2icron:39f;1opf:1d546;1penCurlyDoubleQuote:201c;9Quote:2018;1r:2a54;1scr:1d4aa;2lash:d8;1tilde:d5;3mes:2a37;1uml:d6;1verBar:203e;5race:23de;8ket:23b4;4Parenthesis:23dc;0PartialD:2202;1cy:41f;1fr:1d513;1hi:3a6;1i:3a0;1lusMinus:b1;1oincareplane:210c;2pf:2119;1r:2abb;2ecedes:227a;8Equal:2aaf;8SlantEqual:227c;8Tilde:227e;2ime:2033;2oduct:220f;3portion:2237;aal:221d;1scr:1d4ab;2i:3a8;0QUOT:22;1fr:1d514;1opf:211a;1scr:1d4ac;0RBarr:2910;1EG:ae;1acute:154;2ng:27eb;2rr:21a0;4tl:2916;1caron:158;2edil:156;2y:420;1e:211c;2verseElement:220b;8quilibrium:21cb;7UpEquilibrium:296f;1fr:211c;1ho:3a1;1ightAngleBracket:27e9;6rrow:2192;aBar:21e5;aLeftArrow:21c4;5Ceiling:2309;5DoubleBracket:27e7;7wnTeeVector:295d;9Vector:21c2;fBar:2955;5Floor:230b;5Tee:22a2;8Arrow:21a6;8Vector:295b;6riangle:22b3;dBar:29d0;dEqual:22b5;5UpDownVector:294f;7TeeVector:295c;7Vector:21be;dBar:2954;5Vector:21c0;bBar:2953;5arrow:21d2;1opf:211d;2undImplies:2970;1rightarrow:21db;1scr:211b;2h:21b1;1uleDelayed:29f4;0SHCHcy:429;2cy:428;1OFTcy:42c;1acute:15a;1c:2abc;2aron:160;2edil:15e;2irc:15c;2y:421;1fr:1d516;1hortDownArrow:2193;5LeftArrow:2190;5RightArrow:2192;5UpArrow:2191;1igma:3a3;1mallCircle:2218;1opf:1d54a;1qrt:221a;2uare:25a1;6Intersection:2293;6Subset:228f;cEqual:2291;8perset:2290;eEqual:2292;6Union:2294;1scr:1d4ae;1tar:22c6;1ub:22d0;3set:22d0;6Equal:2286;2cceeds:227b;8Equal:2ab0;8SlantEqual:227d;8Tilde:227f;3hThat:220b;2m:2211;2p:22d1;3erset:2283;8Equal:2287;3set:22d1;0THORN:de;1RADE:2122;1SHcy:40b;2cy:426;1ab:9;2u:3a4;1caron:164;2edil:162;2y:422;1fr:1d517;1herefore:2234;3ta:398;2ickSpace:205f,200a;3nSpace:2009;1ilde:223c;5Equal:2243;5FullEqual:2245;5Tilde:2248;1opf:1d54b;1ripleDot:20db;1scr:1d4af;2trok:166;0Uacute:da;2rr:219f;4ocir:2949;1brcy:40e;3eve:16c;1circ:db;2y:423;1dblac:170;1fr:1d518;1grave:d9;1macr:16a;1nderBar:5f;6race:23df;9ket:23b5;5Parenthesis:23dd;2ion:22c3;5Plus:228e;1ogon:172;2pf:1d54c;1pArrow:2191;7Bar:2912;7DownArrow:21c5;2DownArrow:2195;2Equilibrium:296e;2Tee:22a5;5Arrow:21a5;2arrow:21d1;2downarrow:21d5;2perLeftArrow:2196;5RightArrow:2197;2si:3d2;4lon:3a5;1ring:16e;1scr:1d4b0;1tilde:168;1uml:dc;0VDash:22ab;1bar:2aeb;1cy:412;1dash:22a9;5l:2ae6;1ee:22c1;2rbar:2016;3t:2016;4icalBar:2223;8Line:7c;8Separator:2758;8Tilde:2240;3yThinSpace:200a;1fr:1d519;1opf:1d54d;1scr:1d4b1;1vdash:22aa;0Wcirc:174;1edge:22c0;1fr:1d51a;1opf:1d54e;1scr:1d4b2;0Xfr:1d51b;1i:39e;1opf:1d54f;1scr:1d4b3;0YAcy:42f;1Icy:407;1Ucy:42e;1acute:dd;1circ:176;2y:42b;1fr:1d51c;1opf:1d550;1scr:1d4b4;1uml:178;0ZHcy:416;1acute:179;1caron:17d;2y:417;1dot:17b;1eroWidthSpace:200b;2ta:396;1fr:2128;1opf:2124;1scr:1d4b5;0aacute:e1;1breve:103;1c:223e;2E:223e,333;2d:223f;2irc:e2;2ute:b4;2y:430;1elig:e6;1f:2061;2r:1d51e;1grave:e0;1lefsym:2135;3ph:2135;2pha:3b1;1macr:101;3lg:2a3f;2p:26;1nd:2227;3and:2a55;3d:2a5c;3slope:2a58;3v:2a5a;2g:2220;3e:29a4;3le:2220;3msd:2221;6aa:29a8;7b:29a9;7c:29aa;7d:29ab;7e:29ac;7f:29ad;7g:29ae;7h:29af;3rt:221f;5vb:22be;7d:299d;3sph:2222;4t:c5;3zarr:237c;1ogon:105;2pf:1d552;1p:2248;2E:2a70;2acir:2a6f;2e:224a;2id:224b;2os:27;2prox:2248;6eq:224a;1ring:e5;1scr:1d4b6;2t:2a;2ymp:2248;5eq:224d;1tilde:e3;1uml:e4;1wconint:2233;2int:2a11;0bNot:2aed;1ackcong:224c;4epsilon:3f6;4prime:2035;4sim:223d;7eq:22cd;2rvee:22bd;3wed:2305;6ge:2305;1brk:23b5;4tbrk:23b6;1cong:224c;2y:431;1dquo:201e;1ecaus:2235;6e:2235;2mptyv:29b0;2psi:3f6;2rnou:212c;2ta:3b2;3h:2136;3ween:226c;1fr:1d51f;1igcap:22c2;4irc:25ef;4up:22c3;3odot:2a00;4plus:2a01;4times:2a02;3sqcup:2a06;4tar:2605;3triangledown:25bd;bup:25b3;3uplus:2a04;3vee:22c1;3wedge:22c0;1karow:290d;1lacklozenge:29eb;5square:25aa;5triangle:25b4;ddown:25be;dleft:25c2;dright:25b8;3nk:2423;2k12:2592;44:2591;334:2593;2ock:2588;1ne:3d,20e5;3quiv:2261,20e5;2ot:2310;1opf:1d553;2t:22a5;3tom:22a5;2wtie:22c8;2xDL:2557;4R:2554;4l:2556;4r:2553;3H:2550;4D:2566;4U:2569;4d:2564;4u:2567;3UL:255d;4R:255a;4l:255c;4r:2559;3V:2551;4H:256c;4L:2563;4R:2560;4h:256b;4l:2562;4r:255f;3box:29c9;3dL:2555;4R:2552;4l:2510;4r:250c;3h:2500;4D:2565;4U:2568;4d:252c;4u:2534;3minus:229f;3plus:229e;3times:22a0;3uL:255b;4R:2558;4l:2518;4r:2514;3v:2502;4H:256a;4L:2561;4R:255e;4h:253c;4l:2524;4r:251c;1prime:2035;1reve:2d8;2vbar:a6;1scr:1d4b7;2emi:204f;2im:223d;4e:22cd;2ol:5c;4b:29c5;4hsub:27c8;1ull:2022;4et:2022;2mp:224e;4E:2aae;4e:224f;5q:224f;0cacute:107;2p:2229;3and:2a44;3brcup:2a49;3cap:2a4b;4up:2a47;3dot:2a40;3s:2229,fe00;2ret:2041;3on:2c7;1caps:2a4d;3ron:10d;2edil:e7;2irc:109;2ups:2a4c;5sm:2a50;1dot:10b;1edil:b8;2mptyv:29b2;2nt:a2;4erdot:b7;1fr:1d520;1hcy:447;2eck:2713;5mark:2713;2i:3c7;1ir:25cb;3E:29c3;3c:2c6;4eq:2257;4learrowleft:21ba;bright:21bb;6dR:ae;7S:24c8;7ast:229b;7circ:229a;7dash:229d;3e:2257;3fnint:2a10;3mid:2aef;3scir:29c2;1lubs:2663;5uit:2663;1olon:3a;5e:2254;6q:2254;2mma:2c;5t:40;3p:2201;4fn:2218;4lement:2201;6xes:2102;2ng:2245;4dot:2a6d;3int:222e;2pf:1d554;3rod:2210;3y:a9;4sr:2117;1rarr:21b5;2oss:2717;1scr:1d4b8;2ub:2acf;4e:2ad1;3p:2ad0;4e:2ad2;1tdot:22ef;1udarrl:2938;6r:2935;2epr:22de;3sc:22df;2larr:21b6;6p:293d;2p:222a;3brcap:2a48;3cap:2a46;4up:2a4a;3dot:228d;3or:2a45;3s:222a,fe00;2rarr:21b7;6m:293c;3lyeqprec:22de;7succ:22df;5vee:22ce;5wedge:22cf;3ren:a4;3vearrowleft:21b6;aright:21b7;2vee:22ce;2wed:22cf;1wconint:2232;2int:2231;1ylcty:232d;0dArr:21d3;1Har:2965;1agger:2020;2leth:2138;2rr:2193;2sh:2010;4v:22a3;1bkarow:290f;2lac:2dd;1caron:10f;2y:434;1d:2146;2agger:2021;3rr:21ca;2otseq:2a77;1eg:b0;2lta:3b4;2mptyv:29b1;1fisht:297f;2r:1d521;1harl:21c3;4r:21c2;1iam:22c4;4ond:22c4;7suit:2666;4s:2666;2e:a8;2gamma:3dd;2sin:22f2;2v:f7;3ide:f7;6ontimes:22c7;3onx:22c7;1jcy:452;1lcorn:231e;3rop:230d;1ollar:24;2pf:1d555;2t:2d9;3eq:2250;5dot:2251;3minus:2238;3plus:2214;3square:22a1;2ublebarwedge:2306;2wnarrow:2193;4downarrows:21ca;4harpoonleft:21c3;bright:21c2;1rbkarow:2910;2corn:231f;3rop:230c;1scr:1d4b9;3y:455;2ol:29f6;2trok:111;1tdot:22f1;2ri:25bf;4f:25be;1uarr:21f5;2har:296f;1wangle:29a6;1zcy:45f;2igrarr:27ff;0eDDot:2a77;2ot:2251;1acute:e9;2ster:2a6e;1caron:11b;2ir:2256;4c:ea;2olon:2255;2y:44d;1dot:117;1e:2147;1fDot:2252;2r:1d522;1g:2a9a;2rave:e8;2s:2a96;3dot:2a98;1l:2a99;2inters:23e7;2l:2113;2s:2a95;3dot:2a97;1macr:113;2pty:2205;5set:2205;5v:2205;2sp:2003;413:2004;54:2005;1ng:14b;2sp:2002;1ogon:119;2pf:1d556;1par:22d5;4sl:29e3;2lus:2a71;2si:3b5;4lon:3b5;4v:3f5;1qcirc:2256;3olon:2255;2sim:2242;3lantgtr:2a96;7less:2a95;2uals:3d;3est:225f;3iv:2261;5DD:2a78;2vparsl:29e5;1rDot:2253;2arr:2971;1scr:212f;2dot:2250;2im:2242;1ta:3b7;2h:f0;1uml:eb;2ro:20ac;1xcl:21;2ist:2203;2pectation:2130;3onentiale:2147;0fallingdotseq:2252;1cy:444;1emale:2640;1filig:fb03;2lig:fb00;3lig:fb04;2r:1d523;1ilig:fb01;1jlig:66,6a;1lat:266d;2lig:fb02;2tns:25b1;1nof:192;1opf:1d557;2rall:2200;3k:22d4;4v:2ad9;1partint:2a0d;1rac12:bd;53:2153;54:bc;55:2155;56:2159;58:215b;423:2154;55:2156;434:be;55:2157;58:215c;445:2158;456:215a;58:215d;478:215e;3sl:2044;2own:2322;1scr:1d4bb;0gE:2267;2l:2a8c;1acute:1f5;2mma:3b3;5d:3dd;2p:2a86;1breve:11f;1circ:11d;2y:433;1dot:121;1e:2265;2l:22db;2q:2265;3q:2267;3slant:2a7e;2s:2a7e;3cc:2aa9;3dot:2a80;6o:2a82;7l:2a84;3l:22db,fe00;4es:2a94;1fr:1d524;1g:226b;2g:22d9;1imel:2137;1jcy:453;1l:2277;2E:2a92;2a:2aa5;2j:2aa4;1nE:2269;2ap:2a8a;4prox:2a8a;2e:2a88;3q:2a88;4q:2269;2sim:22e7;1opf:1d558;1rave:60;1scr:210a;2im:2273;4e:2a8e;4l:2a90;1t:3e;2cc:2aa7;3ir:2a7a;2dot:22d7;2lPar:2995;2quest:2a7c;2rapprox:2a86;4rr:2978;3dot:22d7;3eqless:22db;5qless:2a8c;3less:2277;3sim:2273;1vertneqq:2269,fe00;2nE:2269,fe00;0hArr:21d4;1airsp:200a;2lf:bd;2milt:210b;2rdcy:44a;3r:2194;4cir:2948;4w:21ad;1bar:210f;1circ:125;1earts:2665;6uit:2665;2llip:2026;2rcon:22b9;1fr:1d525;1ksearow:2925;3warow:2926;1oarr:21ff;2mtht:223b;2okleftarrow:21a9;4rightarrow:21aa;2pf:1d559;2rbar:2015;1scr:1d4bd;2lash:210f;2trok:127;1ybull:2043;2phen:2010;0iacute:ed;1c:2063;2irc:ee;2y:438;1ecy:435;2xcl:a1;1ff:21d4;2r:1d526;1grave:ec;1i:2148;2iint:2a0c;3nt:222d;2nfin:29dc;2ota:2129;1jlig:133;1macr:12b;3ge:2111;4line:2110;4part:2111;3th:131;2of:22b7;2ped:1b5;1n:2208;2care:2105;2fin:221e;5tie:29dd;2odot:131;2t:222b;3cal:22ba;3egers:2124;4rcal:22ba;3larhk:2a17;3prod:2a3c;1ocy:451;2gon:12f;2pf:1d55a;2ta:3b9;1prod:2a3c;1quest:bf;1scr:1d4be;2in:2208;4E:22f9;4dot:22f5;4s:22f4;5v:22f3;4v:2208;1t:2062;2ilde:129;1ukcy:456;2ml:ef;0jcirc:135;2y:439;1fr:1d527;1math:237;1opf:1d55b;1scr:1d4bf;2ercy:458;1ukcy:454;0kappa:3ba;5v:3f0;1cedil:137;2y:43a;1fr:1d528;1green:138;1hcy:445;1jcy:45c;1opf:1d55c;1scr:1d4c0;0lAarr:21da;2rr:21d0;2tail:291b;1Barr:290e;1E:2266;2g:2a8b;1Har:2962;1acute:13a;2emptyv:29b4;2gran:2112;2mbda:3bb;2ng:27e8;4d:2991;4le:27e8;2p:2a85;2quo:ab;2rr:2190;4b:21e4;5fs:291f;4fs:291d;4hk:21a9;4lp:21ab;4pl:2939;4sim:2973;4tl:21a2;2t:2aab;3ail:2919;3e:2aad;4s:2aad,fe00;1barr:290c;2brk:2772;2race:7b;5k:5b;3ke:298b;4sld:298f;6u:298d;1caron:13e;2edil:13c;3il:2308;2ub:7b;2y:43b;1dca:2936;2quo:201c;5r:201e;2rdhar:2967;3ushar:294b;2sh:21b2;1e:2264;2ftarrow:2190;9tail:21a2;4harpoondown:21bd;bup:21bc;4leftarrows:21c7;4rightarrow:2194;es:21c6;9harpoons:21cb;9squigarrow:21ad;4threetimes:22cb;2g:22da;2q:2264;3q:2266;3slant:2a7d;2s:2a7d;3cc:2aa8;3dot:2a7f;6o:2a81;7r:2a83;3g:22da,fe00;4es:2a93;3sapprox:2a85;4dot:22d6;4eqgtr:22da;6qgtr:2a8b;4gtr:2276;4sim:2272;1fisht:297c;2loor:230a;2r:1d529;1g:2276;2E:2a91;1hard:21bd;4u:21bc;5l:296a;2blk:2584;1jcy:459;1l:226a;2arr:21c7;2corner:231e;2hard:296b;2tri:25fa;1midot:140;2oust:23b0;6ache:23b0;1nE:2268;2ap:2a89;4prox:2a89;2e:2a87;3q:2a87;4q:2268;2sim:22e6;1oang:27ec;3rr:21fd;2brk:27e6;2ngleftarrow:27f5;8rightarrow:27f7;4mapsto:27fc;4rightarrow:27f6;2oparrowleft:21ab;9right:21ac;2par:2985;3f:1d55d;3lus:2a2d;2times:2a34;2wast:2217;3bar:5f;2z:25ca;3enge:25ca;3f:29eb;1par:28;4lt:2993;1rarr:21c6;2corner:231f;2har:21cb;5d:296d;2m:200e;2tri:22bf;1saquo:2039;2cr:1d4c1;2h:21b0;2im:2272;4e:2a8d;4g:2a8f;2qb:5b;3uo:2018;5r:201a;2trok:142;1t:3c;2cc:2aa6;3ir:2a79;2dot:22d6;2hree:22cb;2imes:22c9;2larr:2976;2quest:2a7b;2rPar:2996;3i:25c3;4e:22b4;4f:25c2;1urdshar:294a;3uhar:2966;1vertneqq:2268,fe00;2nE:2268,fe00;0mDDot:223a;1acr:af;2le:2642;3t:2720;4ese:2720;2p:21a6;3sto:21a6;6down:21a7;6left:21a4;6up:21a5;2rker:25ae;1comma:2a29;2y:43c;1dash:2014;1easuredangle:2221;1fr:1d52a;1ho:2127;1icro:b5;2d:2223;3ast:2a;3cir:2af0;3dot:b7;2nus:2212;5b:229f;5d:2238;6u:2a2a;1lcp:2adb;2dr:2026;1nplus:2213;1odels:22a7;2pf:1d55e;1p:2213;1scr:1d4c2;2tpos:223e;1u:3bc;2ltimap:22b8;2map:22b8;0nGg:22d9,338;2t:226b,20d2;3v:226b,338;1Leftarrow:21cd;5rightarrow:21ce;2l:22d8,338;2t:226a,20d2;3v:226a,338;1Rightarrow:21cf;1VDash:22af;2dash:22ae;1abla:2207;2cute:144;2ng:2220,20d2;2p:2249;3E:2a70,338;3id:224b,338;3os:149;3prox:2249;2tur:266e;5al:266e;7s:2115;1bsp:a0;2ump:224e,338;5e:224f,338;1cap:2a43;3ron:148;2edil:146;2ong:2247;5dot:2a6d,338;2up:2a42;2y:43d;1dash:2013;1e:2260;2Arr:21d7;2arhk:2924;4r:2197;5ow:2197;2dot:2250,338;2quiv:2262;2sear:2928;3im:2242,338;2xist:2204;6s:2204;1fr:1d52b;1gE:2267,338;2e:2271;3q:2271;4q:2267,338;4slant:2a7e,338;3s:2a7e,338;2sim:2275;2t:226f;3r:226f;1hArr:21ce;2arr:21ae;2par:2af2;1i:220b;2s:22fc;3d:22fa;2v:220b;1jcy:45a;1lArr:21cd;2E:2266,338;2arr:219a;2dr:2025;2e:2270;3ftarrow:219a;5rightarrow:21ae;3q:2270;4q:2266,338;4slant:2a7d,338;3s:2a7d,338;4s:226e;2sim:2274;2t:226e;3ri:22ea;5e:22ec;1mid:2224;1opf:1d55f;2t:ac;3in:2209;5E:22f9,338;5dot:22f5,338;5va:2209;6b:22f7;6c:22f6;3ni:220c;5va:220c;6b:22fe;6c:22fd;1par:2226;4allel:2226;4sl:2afd,20e5;4t:2202,338;2olint:2a14;2r:2280;3cue:22e0;3e:2aaf,338;4c:2280;5eq:2aaf,338;1rArr:21cf;2arr:219b;5c:2933,338;5w:219d,338;2ightarrow:219b;2tri:22eb;5e:22ed;1sc:2281;3cue:22e1;3e:2ab0,338;3r:1d4c3;2hortmid:2224;6parallel:2226;2im:2241;4e:2244;5q:2244;2mid:2224;2par:2226;2qsube:22e2;5pe:22e3;2ub:2284;4E:2ac5,338;4e:2288;4set:2282,20d2;7eq:2288;9q:2ac5,338;3cc:2281;5eq:2ab0,338;3p:2285;4E:2ac6,338;4e:2289;4set:2283,20d2;7eq:2289;9q:2ac6,338;1tgl:2279;2ilde:f1;2lg:2278;2riangleleft:22ea;deq:22ec;9right:22eb;eeq:22ed;1u:3bd;2m:23;3ero:2116;3sp:2007;1vDash:22ad;2Harr:2904;2ap:224d,20d2;2dash:22ac;2ge:2265,20d2;3t:3e,20d2;2infin:29de;2lArr:2902;3e:2264,20d2;3t:3c,20d2;4rie:22b4,20d2;2rArr:2903;3trie:22b5,20d2;2sim:223c,20d2;1wArr:21d6;2arhk:2923;4r:2196;5ow:2196;2near:2927;0oS:24c8;1acute:f3;2st:229b;1cir:229a;4c:f4;2y:43e;1dash:229d;2blac:151;2iv:2a38;2ot:2299;2sold:29bc;1elig:153;1fcir:29bf;2r:1d52c;1gon:2db;2rave:f2;2t:29c1;1hbar:29b5;2m:3a9;1int:222e;1larr:21ba;2cir:29be;3ross:29bb;2ine:203e;2t:29c0;1macr:14d;2ega:3c9;2icron:3bf;3d:29b6;3nus:2296;1opf:1d560;1par:29b7;2erp:29b9;2lus:2295;1r:2228;2arr:21bb;2d:2a5d;3er:2134;5of:2134;3f:aa;3m:ba;2igof:22b6;2or:2a56;2slope:2a57;2v:2a5b;1scr:2134;2lash:f8;2ol:2298;1tilde:f5;3mes:2297;6as:2a36;1uml:f6;1vbar:233d;0par:2225;3a:b6;4llel:2225;3sim:2af3;4l:2afd;3t:2202;1cy:43f;1ercnt:25;3iod:2e;3mil:2030;3p:22a5;3tenk:2031;1fr:1d52d;1hi:3c6;3v:3d5;2mmat:2133;2one:260e;1i:3c0;2tchfork:22d4;2v:3d6;1lanck:210f;6h:210e;4kv:210f;2us:2b;4acir:2a23;4b:229e;4cir:2a22;4do:2214;5u:2a25;4e:2a72;4mn:b1;4sim:2a26;4two:2a27;1m:b1;1ointint:2a15;2pf:1d561;2und:a3;1r:227a;2E:2ab3;2ap:2ab7;2cue:227c;2e:2aaf;3c:227a;4approx:2ab7;4curlyeq:227c;4eq:2aaf;4napprox:2ab9;5eqq:2ab5;5sim:22e8;4sim:227e;2ime:2032;5s:2119;2nE:2ab5;3ap:2ab9;3sim:22e8;2od:220f;3falar:232e;4line:2312;4surf:2313;3p:221d;4to:221d;2sim:227e;2urel:22b0;1scr:1d4c5;2i:3c8;1uncsp:2008;0qfr:1d52e;1int:2a0c;1opf:1d562;1prime:2057;1scr:1d4c6;1uaternions:210d;4int:2a16;2est:3f;5eq:225f;2ot:22;0rAarr:21db;2rr:21d2;2tail:291c;1Barr:290f;1Har:2964;1ace:223d,331;3ute:155;2dic:221a;2emptyv:29b3;2ng:27e9;4d:2992;4e:29a5;4le:27e9;2quo:bb;2rr:2192;4ap:2975;4b:21e5;5fs:2920;4c:2933;4fs:291e;4hk:21aa;4lp:21ac;4pl:2945;4sim:2974;4tl:21a3;4w:219d;2tail:291a;3io:2236;5nals:211a;1barr:290d;2brk:2773;2race:7d;5k:5d;3ke:298c;4sld:298e;6u:2990;1caron:159;2edil:157;3il:2309;2ub:7d;2y:440;1dca:2937;2ldhar:2969;2quo:201d;5r:201d;2sh:21b3;1eal:211c;4ine:211b;4part:211c;4s:211d;2ct:25ad;2g:ae;1fisht:297d;2loor:230b;2r:1d52f;1hard:21c1;4u:21c0;5l:296c;2o:3c1;3v:3f1;1ightarrow:2192;atail:21a3;5harpoondown:21c1;cup:21c0;5leftarrows:21c4;9harpoons:21cc;5rightarrows:21c9;5squigarrow:219d;5threetimes:22cc;2ng:2da;2singdotseq:2253;1larr:21c4;2har:21cc;2m:200f;1moust:23b1;6ache:23b1;1nmid:2aee;1oang:27ed;3rr:21fe;2brk:27e7;2par:2986;3f:1d563;3lus:2a2e;2times:2a35;1par:29;4gt:2994;2polint:2a12;1rarr:21c9;1saquo:203a;2cr:1d4c7;2h:21b1;2qb:5d;3uo:2019;5r:2019;1three:22cc;2imes:22ca;2ri:25b9;4e:22b5;4f:25b8;4ltri:29ce;1uluhar:2968;1x:211e;0sacute:15b;1bquo:201a;1c:227b;2E:2ab4;2ap:2ab8;3ron:161;2cue:227d;2e:2ab0;3dil:15f;2irc:15d;2nE:2ab6;3ap:2aba;3sim:22e9;2polint:2a13;2sim:227f;2y:441;1dot:22c5;4b:22a1;4e:2a66;1eArr:21d8;2arhk:2925;4r:2198;5ow:2198;2ct:a7;2mi:3b;2swar:2929;2tminus:2216;4n:2216;2xt:2736;1fr:1d530;3own:2322;1harp:266f;2chcy:449;3y:448;2ortmid:2223;5parallel:2225;2y:ad;1igma:3c3;5f:3c2;5v:3c2;2m:223c;3dot:2a6a;3e:2243;4q:2243;3g:2a9e;4E:2aa0;3l:2a9d;4E:2a9f;3ne:2246;3plus:2a24;3rarr:2972;1larr:2190;1mallsetminus:2216;3shp:2a33;2eparsl:29e4;2id:2223;3le:2323;2t:2aaa;3e:2aac;4s:2aac,fe00;1oftcy:44c;2l:2f;3b:29c4;4ar:233f;2pf:1d564;1pades:2660;6uit:2660;3r:2225;1qcap:2293;5s:2293,fe00;3up:2294;5s:2294,fe00;2sub:228f;5e:2291;5set:228f;8eq:2291;4p:2290;5e:2292;5set:2290;8eq:2292;2u:25a1;3are:25a1;5f:25aa;3f:25aa;1rarr:2192;1scr:1d4c8;2etmn:2216;2mile:2323;2tarf:22c6;1tar:2606;4f:2605;2raightepsilon:3f5;8phi:3d5;3ns:af;1ub:2282;3E:2ac5;3dot:2abd;3e:2286;4dot:2ac3;3mult:2ac1;3nE:2acb;4e:228a;3plus:2abf;3rarr:2979;3set:2282;6eq:2286;8q:2ac5;6neq:228a;9q:2acb;4im:2ac7;4ub:2ad5;5p:2ad3;2cc:227b;4approx:2ab8;4curlyeq:227d;4eq:2ab0;4napprox:2aba;5eqq:2ab6;5sim:22e9;4sim:227f;2m:2211;2ng:266a;2p:2283;31:b9;32:b2;33:b3;3E:2ac6;3dot:2abe;4sub:2ad8;3e:2287;4dot:2ac4;3hsol:27c9;5ub:2ad7;3larr:297b;3mult:2ac2;3nE:2acc;4e:228b;3plus:2ac0;3set:2283;6eq:2287;8q:2ac6;6neq:228b;9q:2acc;4im:2ac8;4ub:2ad4;5p:2ad6;1wArr:21d9;2arhk:2926;4r:2199;5ow:2199;2nwar:292a;1zlig:df;0target:2316;2u:3c4;1brk:23b4;1caron:165;2edil:163;2y:442;1dot:20db;1elrec:2315;1fr:1d531;1here4:2234;5fore:2234;3ta:3b8;5sym:3d1;5v:3d1;2ickapprox:2248;5sim:223c;3nsp:2009;2kap:2248;3sim:223c;2orn:fe;1ilde:2dc;2mes:d7;5b:22a0;6ar:2a31;5d:2a30;2nt:222d;1oea:2928;2p:22a4;3bot:2336;3cir:2af1;3f:1d565;4ork:2ada;2sa:2929;1prime:2034;1rade:2122;2iangle:25b5;8down:25bf;8left:25c3;ceq:22b4;8q:225c;8right:25b9;deq:22b5;3dot:25ec;3e:225c;3minus:2a3a;3plus:2a39;3sb:29cd;3time:2a3b;2pezium:23e2;1scr:1d4c9;3y:446;2hcy:45b;2trok:167;1wixt:226c;2oheadleftarrow:219e;7rightarrow:21a0;0uArr:21d1;1Har:2963;1acute:fa;2rr:2191;1brcy:45e;3eve:16d;1circ:fb;2y:443;1darr:21c5;2blac:171;2har:296e;1fisht:297e;2r:1d532;1grave:f9;1harl:21bf;4r:21be;2blk:2580;1lcorn:231c;6er:231c;3rop:230f;2tri:25f8;1macr:16b;2l:a8;1ogon:173;2pf:1d566;1parrow:2191;2downarrow:2195;2harpoonleft:21bf;9right:21be;2lus:228e;2si:3c5;4h:3d2;4lon:3c5;2uparrows:21c8;1rcorn:231d;6er:231d;3rop:230e;2ing:16f;2tri:25f9;1scr:1d4ca;1tdot:22f0;2ilde:169;2ri:25b5;4f:25b4;1uarr:21c8;2ml:fc;1wangle:29a7;0vArr:21d5;1Bar:2ae8;4v:2ae9;1Dash:22a8;1angrt:299c;2repsilon:3f5;3kappa:3f0;3nothing:2205;3phi:3d5;4i:3d6;4ropto:221d;3r:2195;4ho:3f1;3sigma:3c2;4ubsetneq:228a,fe00;cq:2acb,fe00;5psetneq:228b,fe00;cq:2acc,fe00;3theta:3d1;4riangleleft:22b2;bright:22b3;1cy:432;1dash:22a2;1ee:2228;3bar:22bb;3eq:225a;2llip:22ee;2rbar:7c;3t:7c;1fr:1d533;1ltri:22b2;1nsub:2282,20d2;4p:2283,20d2;1opf:1d567;1prop:221d;1rtri:22b3;1scr:1d4cb;2ubnE:2acb,fe00;5e:228a,fe00;3pnE:2acc,fe00;5e:228b,fe00;1zigzag:299a;0wcirc:175;1edbar:2a5f;3ge:2227;5q:2259;2ierp:2118;1fr:1d534;1opf:1d568;1p:2118;1r:2240;2eath:2240;1scr:1d4cc;0xcap:22c2;2irc:25ef;2up:22c3;1dtri:25bd;1fr:1d535;1hArr:27fa;2arr:27f7;1i:3be;1lArr:27f8;2arr:27f5;1map:27fc;1nis:22fb;1odot:2a00;2pf:1d569;3lus:2a01;2time:2a02;1rArr:27f9;2arr:27f6;1scr:1d4cd;2qcup:2a06;1uplus:2a04;2tri:25b3;1vee:22c1;1wedge:22c0;0yacute:fd;3y:44f;1circ:177;2y:44b;1en:a5;1fr:1d536;1icy:457;1opf:1d56a;1scr:1d4ce;1ucy:44e;2ml:ff;0zacute:17a;1caron:17e;2y:437;1dot:17c;1eetrf:2128;2ta:3b6;1fr:1d537;1hcy:436;1igrarr:21dd;1opf:1d56b;1scr:1d4cf;1wj:200d;2nj:200c";
const ENT={};{let prev="";for(const e of ENT_RAW.split(";")){const c=e.indexOf(":"),n=parseInt(e[0],36),name=prev.slice(0,n)+e.slice(1,c);ENT[name]=e.slice(c+1).split(",").map(h=>String.fromCodePoint(parseInt(h,16))).join("");prev=name;}}
const ENT_LEGACY=new Set("AElig,AMP,Aacute,Acirc,Agrave,Aring,Atilde,Auml,COPY,Ccedil,ETH,Eacute,Ecirc,Egrave,Euml,GT,Iacute,Icirc,Igrave,Iuml,LT,Ntilde,Oacute,Ocirc,Ograve,Oslash,Otilde,Ouml,QUOT,REG,THORN,Uacute,Ucirc,Ugrave,Uuml,Yacute,aacute,acirc,acute,aelig,agrave,amp,aring,atilde,auml,brvbar,ccedil,cedil,cent,copy,curren,deg,divide,eacute,ecirc,egrave,eth,euml,frac12,frac14,frac34,gt,iacute,icirc,iexcl,igrave,iquest,iuml,laquo,lt,macr,micro,middot,nbsp,not,ntilde,oacute,ocirc,ograve,ordf,ordm,oslash,otilde,ouml,para,plusmn,pound,quot,raquo,reg,sect,shy,sup1,sup2,sup3,szlig,thorn,times,uacute,ucirc,ugrave,uml,uuml,yacute,yen,yuml".split(","));
const studio={t:0,playing:false,raf:0,ctx:null,
 stemKnown(w,sufs){const stems=new Set(("fluffy silly happy lonely cozy empty holy worthy ready steady heavy easy busy funny sunny rainy cloudy windy snowy icy shy dry snazzy glimmer velvet together dark calm kind belonging child neighbor brother sister mother father adult parent priest knight maiden widow bachelor orphan false likely friend member leader partner relation owner craftsman scholar hard citizen champion sponsor mentor author reader fellow companion guardian effective sensitive creative active curious generous velocity simple authentic electric public toxic atomic artistic realistic curious generos veloc simplic sensit creativ activ move agree develop govern environ achieve excite amaze amuse improve arrange manage engage encourage establish punish nourish accomplish astonish bewilder embarrass entertain equip invest commit assign attach detach replace announce import resist exist persist insist consist depend independ attend appear perform accept allow differ prefer refer occur pati confid evid resid intellig neglig dilig excel rever adher coher interfer persever temper toler ignor arrog eleg extravag signific relev mainten susten acquaint annoy avoid deliver disturb endur enter inherit insur resembl utter vigil viol sent sci real optim pessim hero patriot critic tour alcohol capital social liberal conservat femin masculin rac sex age able national regional global local central formal informal legal moral natural human vegetarian vegan athe the monothe polythe buddh hindu sikh jain tao confucian stoic cynic skeptic romantic classic modern postmodern surreal accur priv delic suprem intim diplom leg fall conspir pir liter numer advoc candid legitim adequ inaccur illiter wis king bore star fan martyr free serf chief duke earl pope random beauty wonder help care joy peace grace power meaning thought play cheer delight hope fear harm use thank faith mercy pity duty plenty success stress event rest art skill will master purpose resource respect regret forget danger fam nerve seri obvi previ delici preci anxi jeal gener vigor glamour mysteri victori furi glori luxuri envi poison mountain marvel peril scandal zeal humor labor valor rigor creat act effect attract expens intens decis inclus exclus impress express nativ relat posit negat alternat cooperat representat innovat informat protect support disrupt product destruct instruct construct perspect detect execut legislat administrat read love port enjoy afford avail break change comfort consider debate desire distinguish drink eat excuse fashion laugh like live manage notice predict prevent reason recognize rely remark solve suit teach value wash wear work admire advise apply argue believe compare cure define divide imagine measure observe operate separate tolerate translate update validate vis poss respons sens flex cred terr horr access admiss collaps convert defens digest exhaust extens fall intellig leg neglig percept permiss plaus reduc revers suscept tang invinc fool self style red small book boy girl man woman baby clown devil fever green grey old pink sheep slug snob tall thick thin warm white yellow amateur brit dan finn ir pol scot span swed turk jew dream life business god war cat dog bird fish flower ghost home human lady mother father sister brother star sun moon snow spring summer winter autumn crystal machine robot statue stone wood zebra praise note trust sea road air blame credit news water stage quot drool bing cring swoon educat discuss permiss submiss admiss transmiss confess possess process success aggress regress progress contemplat meditat reflect introspect percept cognit intuit recognit definit condit transit tradit ambit competit repetit composit opposit disposit expos propos suppos decompos recompos wakeful attentive thoughtful alert decrepi inepti prompti exacti certi lassi plati adora sensa tempta salva crea pharm sweet bitter great lord apprentice intern nation state person lively decrep inept prompt exact cert lass plat ador sens tempt salv not creat retire resent disappoint reson fragr remembr assur effervesc luminesc reminisc agil fertil hostil felic major minor sel existential ego narciss escap elit popul anarch meritocr pharmac glee watch taste spite hate law fright tear omin treacher murder thunder wondr invas elus conclus reclus vari soci ami miser lament ed intang inflex inaccess irrevers prigg peev elf dwarf hell monk villain monster wizard alien hair feather tree root fruit seed shell bone skin blood heart shadow mirror glass fire sky cloud rain ice gold silver follow frame museum prize award sorrow bliss shame truth sad weak bright soft sharp quiet cold tender democr affect radi nobil mystic town kin saint beati celebrat emot judge enchant brilli adolesc tranquill tranquil fragil etern prior christen official juda hedon nihil commun rational aristocr bureaucr celib effic aw mourn dread soul mind glamor labori gorge hide spontane ambiti nat expans comprehens offens persuas reus applic ador cap dur vulner unforget imposs aud elig engl ir wasp imp queen dragon zombie computer thread earth quote binge cringe click share oscar curi lumin stab incred peaceful joyful hopeful careful cheerful delightful fearful harmful useful thankful faithful merciful pitiful dutiful plentiful stressful eventful restful artful skillful willful masterful purposeful resourceful respectful regretful forgetful beautiful wonderful helpful powerful graceful meaningful thoughtful playful dangerous famous nervous curious serious obvious precious anxious generous vigorous glamorous mysterious victorious furious glorious luxurious envious poisonous joyous marvelous perilous scandalous zealous humorous creative active sensitive attractive expensive intensive decisive inclusive exclusive impressive expressive native relative positive negative cooperative conservative innovative informative protective supportive disruptive productive destructive instructive constructive respective detective executive legislative administrative readabil lovabil portabil enjoyabil acceptabil affordabil breakabil changeabil comfortabil considerabil debatabil dependabil desirabil distinguishabil drinkabil eatabil excusabil fashionabil forgettabil laughabil likabil livabil manageabil movabil noticeabil predictabil preferabil preventabil reasonabil recognizabil reliabil remarkabil replaceabil respectabil reusabil solvabil suitabil teachabil usabil valuabil washabil wearabil workabil admirabil advisabil applicabil arguabil believabil comparabil curabil definabil imaginabil measurabil observabil operabil separabil tolerabil translatabil updatabil validatabil divis visibil responsibil sensib flexibil credib terrib horrib accessib admissib collapsib convertib defensib digestib exhaustib extensib fallib intelligib legib negligib perceptib permissib plausib reducib reversib susceptib tangib invincib childish foolish selfish stylish reddish smallish bookish boyish girlish mannish womanish babyish clownish devilish feverish greenish greyish oldish pinkish sheepish sluggish snobbish tallish thickish thinnish warmish whitish yellowish amateurish british praiseworthy noteworthy trustworthy seaworthy roadworthy airworthy blameworthy creditworthy newsworthy stageworthy quoteworthy droolworthy bingeworthy cringeworthy dreamlike childlike lifelike businesslike godlike warlike catlike doglike birdlike fishlike flowerlike ghostlike homelike humanlike ladylike manlike motherlike fatherlike sisterlike brotherlike starlike sunlike moonlike snowlike springlike summerlike winterlike autumnlike crystallike machinelike robotlike statuelike stonelike woodlike worklike zebralike sleepy drowsy careless reckless fearless hopeless helpless restless breathless weightless timeless endless boundless formless shapeless nameless attentive thoughtful solace reverie epiphany catharsis serendipity magnitude longitude latitude altitude attitude aptitude multitude plenitude rectitude servitude similitude turpitude vicissitude worship science absence presence confidence evidence residence intelligence negligence diligence excellence reverence coherence perseverance temperance tolerance ignorance arrogance elegance significance relevance maintenance sustenance acquaintance annoyance avoidance deliverance disturbance inheritance insurance resemblance utterance vigilance violence sentence childhood neighborhood brotherhood sisterhood motherhood fatherhood adulthood parenthood priesthood knighthood widowhood bachelorhood orphanhood falsehood likelihood membership leadership partnership relationship ownership craftsmanship scholarship hardship citizenship championship sponsorship mentorship authorship readership fellowship companionship guardianship effectiveness sensitivity velocity simplicity authenticity electricity publicity toxicity curiosity generosity animosity atrocity brevity complexity diversity equality familiarity formality functionality generality hospitality humanity immunity individuality infinity ingenuity intensity longevity maturity mortality necessity neutrality normality originality personality popularity productivity rationality reality relativity reliability responsibility rigidity salinity severity similarity sincerity solidity spontaneity stupidity superiority sustainability tenacity uniformity universality validity vanity variety versatility visibility vitality vulnerability kingdom boredom stardom fandom martyrdom serfdom chiefdom dukedom earldom popedom realism optimism pessimism heroism patriotism criticism tourism alcoholism capitalism socialism liberalism conservatism feminism racism sexism ageism ableism nationalism regionalism globalism localism centralism formalism legalism naturalism humanism vegetarianism veganism atheism theism monotheism polytheism buddhism hinduism sikhism jainism taoism stoicism cynicism romanticism classicism modernism surrealism accuracy delicacy intimacy diplomacy fallacy conspiracy piracy literacy numeracy advocacy candidacy supremacy adequacy inaccuracy illiteracy movement agreement development government environment achievement excitement amazement amusement improvement arrangement management engagement encouragement establishment punishment nourishment accomplishment astonishment bewilderment embarrassment entertainment equipment investment commitment assignment attachment detachment replacement importance distance resistance existence persistence insistence consistence dependence independence attendance appearance performance acceptance allowance difference preference reference occurrence").split(" "));;("glad mad sick thick quick bright sharp smooth rough cold warm hot soft hard weak strong long short tall small full whole gentle nice sure late rude crude safe wise pure true blue free absolute complete concrete discrete finite infinite polite private separate severe sincere supreme unique vague wide close dense loose tense immense intense diverse adverse concise precise profuse diffuse obtuse acute astute cute mute resolute destitute obsolete fear hope help care shame blame name face voice sound motion emotion expression feature form shape color colour odor odour taste scent sense meaning purpose use worth price penny job soul heart mind brain spine gut tooth claw wing leg arm hand foot eye ear nose mouth hair beard shirt shoe hat coat glove sock end bound limit flaw seam effort weight breath speech rest sleep dream home tire relent daunt fault guilt harm match mercy need pain peer power remorse ruth spot stain thank top track value wire wit word lovely lonely lively friendly orderly timely costly deadly manly womanly godly saintly beastly cowardly masterly scholarly neighborly motherly fatherly sisterly brotherly kingly queenly princely").split(" ").forEach(x=>stems.add(x));const derived=new Set(("stately quickly gladly madly thickly nicely surely crudely wisely slowly lively daily weekly monthly yearly definitely naturally kindly homely manly womanly godly saintly beastly cowardly masterly scholarly neighborly motherly fatherly sisterly brotherly kingly queenly princely wholely moonless nobly truly wholly fully duly wholesome loathsome tiresome wearisome burdensome meddlesome troublesome venturesome quarrelsome adventuresome awesome gruesome handsome lonesome irksome fulsome noisome toothsome winsome gladsome lightsome darksome frolicsome bothersome cumbersome worrisome wholesomeness loathsomeness tiresomeness wearisomeness burdensomeness meddlesomeness troublesomeness venturesomeness quarrelsomeness adventuresomeness awesomeness gruesomeness handsomeness lonesomeness irksomeness fulsomeness noisomeness toothsomeness winsomeness gladsomeness lightsomeness darksomeness frolicsomeness bothersomeness cumbersomeness worrisomeness brotherlessness sisterlessness godlessness lawlessness statelessness landlessness statesmanlike workmanlike craftsmanlike unladylike ungentlemanlike seaworthiness trustworthier trustworthiest creditworthiness usefulness ceaselessness ugliness weariness clumsiness crispness impatience intolerance magnificence malevolence omnipotence omniscience omnipresence immanence impermanence fluorescence luminescence phosphorescence incandescence convalescence obsolescence effervescence quintessence evanescence iridescence opalescence forgivable inseparable passable persuadable presentable sociable wasteful distasteful gainful needful unlawful wakeful harmonious oblivious righteous superstitious festive submissive ticklish blackish dryish wetish softish hardish roughish smoothish brutality captivity commodity plasticity royalty sanity totality embodiment entitlement discouragement complement pavement basement pigment garment apartment department compartment fragment segment ornament document instrument equipment parliament dadaism cubism futurism expressionism impressionism materialism spiritualism occultism paganism animism pantheism deism agnosticism determinism fatalism egotism masochism sadism voyeurism exhibitionism fetishism enlightenment contentment fulfillment wonderment amazement astonishment bewilderment enchantment empowerment resentment disappointment embarrassment encouragement entertainment irish soul peacefulness beautifulness wonderfulness helpfulness powerfulness gracefulness joyfulness hopefulness carefulness delightfulness meaningfulness thoughtfulness playfulness skillfulness willfulness masterfulness purposefulness resourcefulness respectfulness regretfulness forgetfulness thankfulness faithfulness mercifulness pitifulness dutifulness plentifulness stressfulness eventfulness restfulness artfulness awfulness lawfulness dreadfulness sorrowfulness blissfulness shamefulness truthfulness youthfulness soulfulness watchfulness tastefulness spitefulness hatefulness frightfulness tearfulness colorfulness bashfulness boastfulness bountifulness cheerfulness disgracefulness doubtfulness fancifulness fatefulness fearfulness forcefulness fruitfulness gratefulness harmfulness hurtfulness mournfulness painfulness ruefulness sinfulness tactfulness uneventfulness ungratefulness unhelpfulness unmindfulness unskillfulness unthankfulness untruthfulness wistfulness woefulness balefulness remorsefulness wrathfulness disdainfulness abruptness absoluteness absolutism absurdism activity acuteness adventurous adverseness affluence ageless allegiance ambiguous ambivalence amplitude anonymous anxiousness arduous armless armlessness astuteness awardworthy awareness badness baleful beardless beardlessness bearlike beastliness belongingness blameless blamelessness blueness bluish bluntness boldness bottomless boundless boundlessness brainless brainlessness braveness breathless breathlessness brightness brotherliness brownish busyness buzzworthy calmness careless carelessness childishness childless childlessness clawless clawlessness cleanness cleverness closedness closeness cloudiness coatless coatlessness coldness colorless colorlessness colourless colourlessness completeness compliance computerlike conciseness concreteness cornish costliness countless cowardliness coyness coziness crudeness cuteness danish darkish darkness dateless dauntless dauntlessness deadliness dealership deepness deletion demonstration denseness destituteness diamondlike diffuseness dimness dirtiness discreteness disdainful diverseness doubtless dreamless dreamlessness dryness dullness dumbness earless earlessness earthlike easiness editorship effortless effortlessness elfish eloquence eminence emotionless emotionlessness emptiness endless endlessness evolution expressionless expressionlessness eyeless eyelessness faceless facelessness fairness fallible fastness fatherless fatherlessness fatherliness fathomless fatness faultless faultlessness fearless fearlessness featureless featurelessness fierceness finiteness finnish fitness flatness flawless flawlessness fluffiness foolishness footless footlessness formless formlessness foxlike frameworthy freeness friendless friendlessness friendliness fullness funniness gayness gentleness giftworthy gladness gloveless glovelessness godhood godliness goodness governorship grayish grayness greatness greyness groundless guiltless guiltlessness gutless gutlessness hairless hairlessness handless handlessness happiness hardness harmless harmlessness harshness hatless hatlessness heartless heartlessness heaviness helpless helplessness hideous highness holiness homeless homelessness hopeless hopelessness horselike hotness iciness illness immenseness indulgence inference infiniteness intenseness jobless joblessness kindness kingliness ladyship largish lateness leafless legless leglessness lifeless lifelessness lightness likeliness limitless limitlessness linkworthy livelihood liveliness loneliness longish longness looseness lordship loudness loveless lovelessness loveliness lowness luscious madness manliness masterliness matchless matchlessness meaningless meaninglessness measureless mention merciless mercilessness messiness mildness mindfulness mindless mindlessness monkhood monument motherless motherlessness motherliness motion motionless motionlessness mouthless mouthlessness museumworthy muteness nameless namelessness narrowness nation nationhood neatness needless needlessness negritude neighborliness nervousness nevertheless niceness nonetheless noseless noselessness numberless nunhood obsoleteness obtuseness odorless odorlessness odourless openness orderliness ornament painless painlessness parliament peerless peerlessness penance penniless pennilessness permanence personhood pitiless pitilessness planetlike polish politeness poorness powerless powerlessness praiseworthiness preciseness predicament priceless pricelessness princeliness privateness professorship profuseness pureness purplish purposeless purposelessness queenliness question quickness quietness quoteworthiness raininess random readiness reckless recklessness reddishness regardless relentless relentlessness remorseful remorseless remorselessness repentance resoluteness restless restlessness richness roughness roundness rudeness ruthless ruthlessness sacrament sadness safeness saintlike saintliness scentless scentlessness scholarliness scottish seamless seamlessness sediment selfhood selfishness senatorship senseless senselessness sentiment separateness seriousness severeness shallowness shameless shamelessness shapeless shapelessness sharpness sheeplike shirtless shirtlessness shoeless shoelessness shortish shortness shyness sickness silliness sincereness sisterliness sleepless sleeplessness sleeveless slimness slowness slyness smallness smartness smoothness snazziness snowiness sockless socklessness softness soulless soullessness soundless soundlessness speechless speechlessness spineless spinelessness spiritlike spotless spotlessness spryness squareness stainless stainlessness statehood steadiness steellike stillness stupidness stylishness successive suddenness sunniness supremeness sureness sweetish swiftness tallness tameness tasteless tastelessness tedious temperament tenderness tenseness testament thankless thanklessness thickness thinness thraldom tidiness timeless timeliness timidness tireless tirelessness togetherness toothless toothlessness topless toplessness trackless tracklessness transcendence travelworthy trueness trustworthiness tweetworthy unfairness uniqueness useless uselessness vagueness valueless valuelessness voiceless voicelessness weakness weightless weightlessness wholeness wideness wildness willingness windiness wingless winglessness wireless wirelessness wistful witless witlessness woeful womanliness wordless wordlessness worthiness worthless worthlessness wrathful wryness ability ableism absence acceptable acceptance accessibility accessible accomplishment accountability accountable accuracy achievable achievement acknowledgement acknowledgment acquaintance action active activism adaptability adaptable addictive addition adequacy adhesive adjustable administrative admirable admission adoption adorable adulthood adventure advertisement advisable advocacy affection affirmative affordability affordable ageism aggressive agility agreeable agreement airworthy airy alcoholism alliance allowable allowance alternative altitude altruism amateurish amazement ambiance ambience ambiguity ambition ambitious ambulance amusement anarchism animosity announcement annoyance anonymity anxious apartment apelike appearance appliance applicability applicable application appreciable appreciative apprenticeship approachable aptitude arguable argument argumentative aristocracy armless arrangement arrogance artful assertive assessment assignment assistance assurance astonishment atheism atrocious atrocity attachment attainable attendance attention attentionworthy attentive attitude attraction attractive audible audience aura auspicious authenticity authoritative authorship autocracy autumnlike availability available avaricious avoidable avoidance awful babyhood babyish bachelorhood balance barbarous bashful beardless beatitude beauteous beautiful beelike believable bewilderment bibulous bingeworthy biodegradable birdlike blameless blameworthy blessed blissful bloody boastful boisterous bold bookish boredom boundless bounteous bountiful boyhood boyish brackish brainless brave breakable breathless breezy brevity brilliance british bronzy brotherhood brotherlike brutish buddhism bumpy bureaucracy businesslike buttery callous cancerous candidacy cantankerous capability capable capacity capitalism capricious careful careless catlike causality cautious cavernous celebration celebrity celestial celibacy censorship centralism certitude championship chance changeable chargeable charisma charitable cheerful cheesy chemistry chewy chiefdom childhood childish childless childlike chilly christendom chunky circuitous circumstance citizenship civility clamorous clarity classicism clawless clawlike clearance clickable clickworthy cloudlike cloudy clownish coatless cognition coherence coincidence collection collective colorful colorless colourful colourless combative comfortable comfy commitment communicative companionship comparable comparative compartment compatibility compatible competence competition competitive complexity compliment composition compostable comprehensive computable conceivable conclusive condition conductive confession confidence configurable confinement confusion connection conscience conscious consequence conservatism conservative considerable consistence conspicuous conspiracy constructive consumable contemplation contemplative contemptuous contentious contentment continuity continuous convenience conversation convertible cooperative copious coppery corrective correspondence corrosive courageous courteous courtship covetous cozy craftsmanship cranky creamy creation creative creativity credibility credible creditworthy credulous cringeworthy crispy criticism crunchy crystal crystallike culpable cumulative curable curiosity curious curly customizable cynicism dance dangerous dauntless deathlike debatable deceptive decision decisive decorative decorous decrepitude defective defence defense defensive defiance definition definitive deletable deliberative delicacy delicious delightful delirious deliverance democracy demonstrative density department dependability dependable dependence deployable deployment derivative description descriptive desirability desirable destruction destructive desuetude detachment detectable detective determinative development devilish devotion dewy dexterous dictatorship difference digestible digestive dignity diligence diminutive diplomacy direction directive dirty disability disappearance disappointment disastrous discernible discriminative discussion disgraceful dispensable disposable distance distinctive distinguishable distributive disturbance diversity divine divisible division divisive dizzy document doglike doltish doubtful downloadable drafty dragonlike dreadful dreamless dreamlike dreamy droolworthy drowsy dubious dukedom durability durable dusty dutiful dwarfish earldom earless earthy edible editable education educative effective effectiveness efficacy effortless eggy egoism elasticity election elective electricity elegance element eligibility eligible elitism elusive elvish embarrassment emergence emotion emotionless emotive employment encouragement endless endorsement endurance energy enforcement engagement enjoyable enjoyment enormity enormous enrollment entertainment enviable envious environment equality equipment equitable erroneous eruptive escapism essence establishment eternal eternity ethereal ethnicity eventful evidence evocative exactitude examination excellence exception excessive excitable excitement exclusion exclusive excusable executable execution executive exhaustive existence existentialism expandable expansion expectation expensive experience experiment explainable explanation explosive expressible expression expressionless expressive extendable extension extensive eyeless eyelike fabulous faceless facetious facility faithful fallacy falsehood familiarity famous fanciful fandom fastidious fatality fateful fatherhood fatherless fatherlike faultless fearful fearless feasibility feasible featherlike feathery featureless fellowship feminism ferocious fertility feverish fictitious fidelity fiefdom fiendish fierce fiery figurative filterable firelike fishlike fishy fixable flavorful flavourful flawless flexibility flexible flowerlike flowery fluidity foggy foolish footless forceful forcible forgetful forgettable formalism formality formative formidable formless fortitude foundation fragility fragment fragrance freakish freedom friendless friendship frightful frivolous frosty frugality fruitful fruity fugitive fulfillment functionality furious furry garish gaseous generality generation generative generosity generous ghostlike ghoulish girlhood girlish glasslike glassy gleeful glittery globalism gloomy glorious glossy gloveless godlike golden gooey gorgeous governable governance government graceful gracious grassy grateful gratitude gravity grayish greenish greyish grievous grouchy grumpy guardianship guidance guiltless gullible gutless habitude hairless hairlike hairy handless harassment hardship harmful harmless hateful hatless hazardous hazy heartless heartlike heathendom heinous hellish helpful helpless heroism hilarious hinduism homelike homey homogeneous hopeful hopeless horsemanship hospitable hospitality hostility humanism humanity humanlike humility humorous hurtful icy idealism identifiable identity ignominious ignorance illiteracy illustrative illustrious imaginable imagination imaginative imitative immediacy immunity immutable impeccable imperative imperceptible impermissible impetuous impish importance impossibility impossible impressive improbable improvement impulsive impunity inability inaccessible inaccuracy inactivity inadmissible inaudible incapable incapacity inclusion inclusive inclusivity incomparable incompatible incomprehensible inconceivable incredible incurable indefinable indelible independence indescribable indestructible indicative indifference indispensable indistinguishable individuality industrious ineptitude inequality inevitable inexcusable inexhaustible inexplicable infallible infectious infinite infinity inflatable inflexible influence information informative ingenious ingenuity inhabitable inheritance inhumanity innocence innocuous innovation innovative inquisitive insanity insensitive insensitivity insidious insistence inspection inspiration instability installment instalment instantaneous instruction instructive instrument insurance integrative integrity intelligence intelligible intensity intensive intention interactive interchangeable interference internship interpretative interrogative intimacy introduction intrusive intuitive invention inventive investigation investigative investment invincible invisibility invisible involvement irregularity irreplaceable irresistible irresponsible irreversible isolation jainism jealous jewish jittery jobless journey joyful joyous judgement judgment jumpy justifiable kingdom kinship knighthood knowledgeable laborious ladylike lascivious lassitude latitude laughable lawful leadership leaflike leafy learnable leathery legalism legality legible legislative legitimacy legless lemony liability liable libellous liberalism liberation lifeless lifelike likable limitation limitless lionlike listenership listworthy literacy litigious livable liveable localism locality location longevity longitude loquacious loutish lovable loveless lucrative ludicrous luminous lumpy lunacy lustful luxurious machinelike magnanimous magnitude maidenhood maintenance majority malicious manageable management manhood manlike mannish marksmanship martyrdom marvellous marvelous massive masterful matchless maternity maturity mawkish maximalism meaningful meaningless measurable measurement meaty meditation meditative melodious membership memorable memoryworthy mentality mentionworthy mentorship merciful merciless meritocracy messy meticulous milky mindful mindless minimalism minority minty miraculous mirrorlike mischievous misty mobility modality modernism modernity modish moldy moment momentum monkish monotheism monstrous moody moonlike morality mortality motherhood motherless motherlike motionless motivation mountainous mournful mouthless movable movement muddy mulish multiplicity multitude murderous murky music musky musty mutable mutuality mysterious mystery mysticism nameless narcissism narrative nationalism native naturalism nauseous navigable nebulous necessity needless negative negativity negligence negligible neighborhood nervous neutrality newish newsworthy nihilism noisy normality noseless noteworthy noticeable notion notorious nourishment numeracy numerous nutty obedience objective obnoxious obscurity observable observation obsessive obtainable obvious occupation occurrence odious odorless odourless offensive officialdom officious oldish ominous onerous operable operation operative opportunity opposition oppressive optimism organization originality orphanhood oscarworthy outrageous ownership painful painless papery parenthood parity partiality partnership passive passivity paternity patience patriotism payable payment peaceable peaceful peachy pearly peerless peevish penmanship penniless pensive perceptible perception perceptive performance perilous permissible permission permissive pernicious perseverance persistence personality perspicacious persuasion persuasive pervasive pessimism pictureworthy pinkish pious piracy pitiful pitiless placement platitude plausible playful plenitude plentiful plurality plutocracy poetry poisonous polarity pollution polytheism pompous ponderous popedom popularity population populism populous portability portable portentous position positive positivity possession possessive possibility postmodernism postworthy powerful powerless practicality praiseworthy precious precocious predictable preferable preference preparation presence presentation prestigious presumptuous pretence pretense pretentious prevalence preventable preventive priceless prideful priesthood priggish primacy primitive princedom printable printworthy priority privacy probability probable prodigious production productive productivity profanity profession profitable prohibitive prominence promiscuous promotion promptitude proposition prosperity prosperous protection protective provocative proximity prudence prudish publication publicity puckish pulchritude punctilious punishment punitive purity purposeful purposeless qualitative quality quantitative quantity queasy queenlike questionable quietude quoteworthy racism radiant raffish rainy rakish rapacious rapturous rationality ravenous reachable reaction reactive readability readable readership readworthy realism reality reasonable rebellious receptive reciprocity reckless recognition recognizable recordworthy recoverable recruitment rectitude recyclable reddish reducible reduction reference refinement reflection reflective reflexive refreshment regionalism registration regressive regretful regularity reimbursement reinforcement relation relationship relative relativity relaxation relentless relevance reliability reliable reliance religious remarkable remarkworthy remembrance remorseless removable renewable repeatable repetition repetitive replaceable replacement reportworthy representation representative reproductive repulsive reputation requirement resemblance resentment residence resistance resolution resourceful respectable respectful respectworthy responsibility responsible responsive restful restless restrictive retentive retirement retrospective reusable reverence reversible revolution ridiculous rigidity rigorous riotous riverlike roadworthy robotlike rocklike rocky roguish romanticism roomy rosy rubbery rueful ruinous rusty ruthless sagacious sainthood salable salacious saleable salesmanship salinity salty sandy satisfaction saveworthy scalable scandalous scarcity scentless scholarship science scornful screenworthy scrupulous seamanship seamless searchable seasonable seaworthy secretive security sedative sedulous segment selection selective selectivity selfish sensation senseless sensible sensitive sensitivity sensuality sensuous sentence separable separation sequence serene serenity serfdom serious serviceable servitude settlement severity sexism sexuality shadowlike shadowy shady shakable shakeable shaky shameful shameless shapeless shareable shareworthy sheepish shelllike shimmery shiny shipment shirtless shoeless significance sikhism silence silklike silky silver silvery similarity similitude simplicity sincerity sinful singularity sisterhood sisterlike situation sizable sizeable skepticism skilful skillful slavish sleepless sleepy slimy slothful sluggish smallish smoky snakelike snobbish snowlike snowy sobriety socialism society sockless solicitous solicitude solidity solitude soluble solution solvable songworthy sorrowful sortable soul soulful soulless soundless spacious spanish sparkly speechless spicy spiderlike spineless spinsterhood spirit spiteful sponsorship spontaneity sportsmanship spotless springlike spurious stable stageworthy stainless stardom starlike statement statesmanship statuelike steamy stewardship sticky stoicism stonelike stony stormy storyworthy strenuous stressful studious studyworthy stuffy stupendous stupidity stylish subjectivity submission substance substantive subversive successful successive sugary suggestion suggestive suitability suitable summerlike sunlike sunny superfluous superiority supervision supplement supportive supposition suppressive supremacy surrealism susceptible suspension suspicious sustainability sustainable sustenance sweaty swedish swoonworthy synchronous synergy tactful talkative talkworthy tallish tangible taoism tasteful tasteless teachable tearful technocracy temperance temptation tenacious tenacity tender tentative tenuous terrible testable thankful thankless theism theocracy thickish thinnish thoughtful thoughtworthy threadlike thunderous tidy tigerlike timeless tireless tolerable tolerance toothless topless tortuous tourism tournament township toxicity traceable trackless tradition tranquil tranquility transferable transformation transformative transition transitive translatable translation transmission transportable transportation treacherous treatment treelike tremendous trustworthy truthful tumultuous turkish turpitude unanimous unavoidable unbelievable unbreakable uncomfortable unconscious uncontrollable undeniable understandable undesirable undetectable unemployment uneventful unforgettable unforgivable ungrateful unhelpful uniformity unimaginable unity universality university unmindful unmistakable unnoticeable unpredictable unreasonable unreliable unremarkable unrepeatable unshakable unshakeable unskillful unsolvable unstable unstoppable unsuitable unthankful untruthful unusable upgradable upgradeable uproarious usability usable useful useless usurious utility utterance uxorious vacuous vainglorious validity valorous valuable valueless vanity variable variance variation variety veganism vegetarianism velocity velvet velvety venerable vengeance vengeful venomous venturous veracious verifiable versatility vexatious viable vibrant vibration vicinity vicious vicissitude victorious viewership viewworthy vigilance vigorous villainish villainous vindictive violation violence virtuous visibility visible vitality vituperous vivacious vocative vociferous voiceless voluminous voracious vulnerability vulnerable warlike washable waspish watchful watchworthy waterlike watery wavelike wavy wearable weightless whitish whoredom widowhood wild wilful willful windy wingless winterlike wireless wisdom wishful witless wobbly wolflike womanhood womanish wonderful wonderment wondrous woodlike woody woolly wordless wordworthy workable worklike workmanship wormlike worship worthless writable yellowish youngish youthful zealous zebralike zestful velvetlike icelike mistlike foglike rainlike stormlike thunderlike lightninglike oceanlike mountainlike forestlike desertlike gardenlike ironlike goldlike silverlike copperlike pearllike crystalike angellike demonlike butterflylike antlike cowlike piglike goatlike deerlike monkeylike dollike toylike gamelike storylike gentlemanlike christlike buddhalike kinglike princelike warriorlike herolike villainlike monsterlike beastlike animallike plantlike skylike sealike featherlike silklike glasslike mirrorlike waterlike firelike snowlike cloudlike riverlike leaflike treelike stonelike woodlike steellike diamondlike ghostlike shadowlike spiritlike dragonlike wolflike foxlike snakelike spiderlike beelike horselike sheeplike bearlike lionlike tigerlike machinelike nightmarelike queenlike saintlike warlike worklike untrustworthy distrustworthy quoteworthy readworthy recordworthy remarkworthy reportworthy respectworthy viewworthy watchworthy wordworthy frameworthy giftworthy linkworthy museumworthy buzzworthy awardworthy stageworthy printworthy airworthy roadworthy seaworthy yearning aloneness oneness brokenness sweetness bitterness sourness saltiness spiciness freshness staleness hollowness depthlessness spacelessness togetherness wholeness openness readiness steadiness softness roughness smoothness sharpness dullness quietness loudness dangerousness adventurousness courageousness outrageousness advantageousness disadvantageousness creativeness protectiveness attractiveness destructiveness constructiveness instructiveness restrictiveness productiveness expressiveness impressiveness aggressiveness possessiveness obsessiveness sensibility squeamishness feverishness advantageous disadvantageous previous various nutritious possible squeamish lightish coldish warmish hotish sourish bitterish godless selfless shameless priceless relentless ruthless senseless sleepless spotless stainless tasteless thankless tireless toothless useless wireless worthless voiceless powerless painless needless matchless merciless mindless shameless paperlike songlike ribbonlike bodylike handlike footlike nightmarelike spontaneous simultaneous miscellaneous extraneous miserable honorable favorable fashionable subjective instinctive invasive evasive disruptive respective insightful landless stateless lawless wellness wetness warmness coolness showmanship gamesmanship brinkmanship glory victory knowledge power beauty truth justice courage honesty loyalty soul spirit dream memory desire fate destiny fortune luck strength consistency history mystery energy melody rhythm nature culture adventure closure ableism absence abundance acceptance accomplishment accuracy achievement acquaintance adequacy admiration adolescence adulthood adventure advocacy affection ageism agreement alcoholism alertness alienation allowance altitude altruism amazement amazing ambition amusement ancient anger angry animosity annoyance anxiety appearance appreciation aptitude aristocracy arrangement arrogance asleep aspiration assignment astonishment atheism atrocity attachment attendance attentiveness attitude authenticity authority authorship autonomy avoidance awake awakening aware awareness awe bachelorhood balance beatitude beautiful belief belonging belongingness benevolence bewilderment bliss bold booming boredom boundlessness brave breathlessness brevity bright brilliance brotherhood buddhism bureaucracy busy calm calmness candidacy capitalism careful carelessness catharsis celebration celibacy centralism certain championship chance charity chiefdom childhood christendom citizenship clarity classicism clean clear close closure cognition coherence cold comfort commitment communism community companionship compassion completeness complexity confidence confusion conscience consciousness conservatism consistence conspiracy contemplation content contentment cool craftsmanship creativity criticism cruel culture curiosity cynicism dangerous dark delicacy delicious delight deliverance democracy dependence desire desolation destiny detachment determination development devotion difference dignity diligence diplomacy dirty discipline distance disturbance diversity divinity doubt dream drowsiness dry dukedom earldom early ecstasy effectiveness efficacy egoism elation electricity elegance emancipation embarrassment emotion empathy empowerment emptiness enchantment encouragement endlessness endurance engagement enjoyment enlightenment ennui entertainment environment envy epiphany equality equilibrium equipment establishment eternity ethics euphoria evidence excellence excitement existence exuberance fallacy falsehood familiarity fandom fate fatherhood fear fearlessness fellowship feminism fernweh focus forgiveness formalism formality formlessness fortitude fortune fragility fresh friendly fulfillment fullness functionality funny generality generosity gentle globalism government grief growing growth guardianship guilt handwritten happy hardship harmony healing heavy hedonism helpful helplessness heritage heroism hinduism holiness honor hopelessness hospitality hot humanism humanity humble humility hungry hygge identity ignorance illiteracy imagination immunity importance improvement inaccuracy independence individuality infinity influence ingenuity inheritance innocence insight insistence inspiration insurance integrity intelligence intensity intimacy introspection intuition investment isolation jainism jealousy jubilation judaism judgment kind kindnesses kingdom kinship knighthood lamentation late latitude lazy leadership legacy legalism legitimacy lethargy liberalism liberation light likelihood literacy localism lonely longevity longing longitude lovely luck luxury magnitude maintenance malaise management martyrdom maturity meaning meditation melancholia melancholy melody membership memory mentorship messy mindfulness modern modernism modesty monotheism morality mortality motherhood motivation mourning movement multitude mysticism namelessness nationalism naturalism nature neat necessity negligence neighborhood neutrality nihilism nobility normality nostalgia notion nourishment numeracy occurrence officialdom opportunity optimism originality orphanhood ownership parenthood partnership patriotism perception perfection performance perseverance persistence personality pessimism piracy plenitude polite polytheism popedom popularity possibility potential poverty preference presence prestige pretty pride priesthood priority privacy productivity prosperity proud publicity punishment purity purpose quiet quietude racism radiance rage rapture rationalism rationality readership realism reality recklessness recognition reconciliation recovery rectitude reference reflection regionalism regret relationship relativity relevance reliability remorse renewal replacement reputation resemblance residence resilience resistance respect responsibility restlessness reverence reverie rhythm rigidity romanticism rough rude sacred sacredness sad safe safety sainthood salinity saudade scarcity schadenfreude scholarship science security seldom sensitivity sentence serendipity serenity serfdom serious servitude severity sexism shame shapelessness sharp shy significance sikhism silence silly similarity similitude simplicity sincerity sisterhood skepticism sleepiness smooth socialism soft solace solidarity solidity solitude sorrow sovereignty spirituality sponsorship spontaneity stability stable stale stardom stillness stoicism stupidity stupor superiority supremacy surrealism sustainability sustenance taoism temperance tenacity tenderness theism thirsty thoughtfulness thriving timelessness tired togetherness tolerance torpor tourism township toxicity tranquility tranquillity transformation turpitude ugly uncertainty uniformity unity universality unstable utterance validity vanity variety veganism vegetarianism velocity versatility vicissitude vigilance vindication violence virtue visibility vision vitality vulnerability wakefulness wanderlust warm warmth wealth weightlessness weltschmerz wet wholeness widowhood wonder wonderful worship young zeitgeist").split(" "));if(derived.has(w))return true;return false;}, abstractish(w){if(/(hunter|password|secret|token|apikey)/.test(w))return false;if(w.length<7)return this.stemKnown(w,[]);return this.stemKnown(w,["ness","ship","hood","tude","sion","tion","ment","ance","ence","ity","dom","ism","acy"]);},
 predicateish(w,prose){w=w.replace(/[-_]+/g,"-");const hm=/^([a-z]+)-(like|worthy)(?:s|es)?$/.exec(w)||/^([a-z]+)-(worth)ies$/.exec(w);if(hm&&((hm[2]==="like"&&new Set(("feather silk velvet glass mirror water fire ice snow cloud mist fog rain storm thunder lightning ocean river mountain forest desert garden flower leaf tree stone wood iron steel gold silver copper diamond pearl crystal ghost shadow spirit angel demon dragon wolf fox cat dog bird fish snake spider butterfly bee ant horse cow pig sheep goat deer bear lion tiger monkey human robot machine computer doll toy game story dream nightmare child lady gentleman saint god king queen prince warrior hero villain monster beast animal plant earth moon star sun sky sea credit blame praise note trust stage print gift frame museum link award road air news room rock wave winter summer spring autumn night day heart soul mind body hand foot eye voice song book paper thread ribbon").split(" ")).has(hm[1])&&hm[1]!=="credit")||((hm[2]==="worthy"||hm[2]==="worth")&&new Set(("credit blame praise note trust stage print gift frame museum link award road air news photo cuddle sleep insta ocean moon dream heart soul book garden flower star earth sky river mountain forest diamond pearl crystal velvet silk gold silver sea binge cringe").split(" ")).has(hm[1]))))return true;w=w.replace(/-/g,"");{const pc=[w];if(w.endsWith("ies"))pc.push(w.slice(0,-3)+"y");if(w.endsWith("ves")){pc.push(w.slice(0,-3)+"f");pc.push(w.slice(0,-3)+"fe");}if(w.endsWith("es"))pc.push(w.slice(0,-2));if(w.endsWith("s"))pc.push(w.slice(0,-1));if(pc.some(c=>c!==w&&(prose.has(c)||this.stemKnown(c,[]))))return true;}if(w.endsWith("ly")&&w.length>4){const stems=[w.slice(0,-2),w.slice(0,-2)+"le"];if(w.endsWith("ily"))stems.push(w.slice(0,-3)+"y");if(w.endsWith("ibly"))stems.push(w.slice(0,-4)+"ible");if(w.endsWith("ably"))stems.push(w.slice(0,-4)+"able");const blocked=c=>["feather","heart","moon","beauty","serenity","harmony","darkness","kindness","child","hand","credit","whole"].includes(c)||/(ness|ship|hood|ment|ity|tion|sion|ance|ence|dom|ism|acy|tude|like)$/.test(c);if(stems.some(c=>!blocked(c)&&(prose.has(c)||this.stemKnown(c,[]))))return true;}if(prose.has(w)||this.abstractish(w))return true;for(const suf of ["written","broken","spoken","chosen","frozen"])if(w.endsWith(suf)&&w.length>suf.length){const stem=w.slice(0,-suf.length);return prose.has(stem)||this.stemKnown(stem,[])||["heart","hand","type","soft","well"].includes(stem);}for(const [suf,add] of [["iest","y"],["ier","y"],["est",""],["er",""],["est","e"],["er","e"]])if(w.endsWith(suf)&&w.length>suf.length+2){const stem=w.slice(0,-suf.length)+add;const cands=[stem];if(stem.length>3&&stem.at(-1)===stem.at(-2))cands.push(stem.slice(0,-1));if(cands.some(c=>prose.has(c)||this.stemKnown(c,[])))return true;}return w.length>=5&&this.stemKnown(w,["ful","ous","ive","able","ible","ish","like","worthy","less"]);},
 decodeEntities(t){let u=String(t||"").replace(/&#(x[0-9a-f]+|\d+);?/gi,
   (m,g)=>{const n=g[0]==="x"||g[0]==="X"?parseInt(g.slice(1),16):+g;
    return (n>=1&&n<=8)||n===0x0b||(n>=0x0e&&n<=0x1f)||n===0x7f||
     (n>=0xfdd0&&n<=0xfdef)||(n&0xfffe)===0xfffe?"-":m;});
  for(let i=0;i<8;i++){ /* multi-encoded too; textarea RCDATA decodes
     every HTML5 named entity exactly like Python html.unescape */
   try{const ta=document.createElement("textarea");
    ta.innerHTML=u.replace(/</g,"&lt;");u=ta.value;continue;}
   catch(e){/* node/stub fallback: numeric + separator/symbol map */}
   const c1={128:0x20ac,130:0x201a,131:0x0192,132:0x201e,133:0x2026,
    134:0x2020,135:0x2021,136:0x02c6,137:0x2030,138:0x0160,139:0x2039,
    140:0x0152,142:0x017d,145:0x2018,146:0x2019,147:0x201c,148:0x201d,
    149:0x2022,150:0x2013,151:0x2014,152:0x02dc,153:0x2122,154:0x0161,
    155:0x203a,156:0x0153,158:0x017e,159:0x0178};
   const chr=n=>{if(!n||n>0x10ffff||(n>=0xd800&&n<=0xdfff))return "\ufffd";
     if((n>=1&&n<=8)||n===0x0b||(n>=0x0e&&n<=0x1f)||n===0x7f)return "";
     if((n>=0xfdd0&&n<=0xfdef)||(n&0xfffe)===0xfffe)
      return String.fromCodePoint(n); /* clean() dash-separates these */
     return String.fromCodePoint(c1[n]||n);};
   u=u.replace(/&#x([0-9a-f]+);?/gi,(m,h)=>chr(parseInt(h,16)))
    .replace(/&#(\d+);?/g,(m,d)=>chr(+d))
    .replace(/&([A-Za-z][A-Za-z0-9]*)(;?)/g,(m,n,semi)=>{
     if(semi&&ENT[n]!==undefined)return ENT[n];
     for(let k=n.length;k>0;k--){const pre=n.slice(0,k);
      if(ENT_LEGACY.has(pre))return ENT[pre]+n.slice(k)+(semi||"");}
     return m;});}
  return u;},
 spaceEnclosed(t){const enc=c=>{const cp=c.codePointAt(0);
   return (cp>=0x2460&&cp<=0x24ff)||(cp>=0x2776&&cp<=0x2793)||
    (cp>=0x1f100&&cp<=0x1f10c)||(cp>=0x1f150&&cp<=0x1f189)||
    (cp>=0x3248&&cp<=0x324f);};
  const encDigit=c=>{const cp=c.codePointAt(0);
   return /^\d+$/.test(c.normalize("NFKC"))||
    (cp>=0x24eb&&cp<=0x24fe)||(cp>=0x2776&&cp<=0x2793)||cp===0x24ff||
    cp===0x1f10b||cp===0x1f10c||(cp>=0x3248&&cp<=0x324f);};
  const chars=[...t];let out="",secretRun=false;
  chars.forEach((c,i)=>{const prev=chars[i-1]||"";
   if(!enc(c)&&!enc(prev))secretRun=false;
   if(enc(c)&&!enc(prev)){const ctx=chars.slice(Math.max(0,i-40),i)
     .join("").toLowerCase();
    secretRun=/(?<![a-z])(password|passwd|secret|token|api|key|pwd)\s*(?:is|[:=]+|->|-)?\s*$/.test(ctx);}
   const boundary=(enc(prev)&&enc(c)&&(encDigit(prev)||encDigit(c)))||
    (/[0-9]/.test(prev)&&enc(c)&&encDigit(c))||
    (enc(prev)&&encDigit(prev)&&/[0-9]/.test(c));
   if(boundary&&!secretRun)out+=" ";
   out+=c;});
  return out;},
 foldCircles(t){let out="";
  for(const c of t){const cp=c.codePointAt(0);
   if(cp>=0x24f5&&cp<=0x24fe)out+=String(cp-0x24f5+1);
   else if(cp>=0x2776&&cp<=0x277f)out+=String(cp-0x2776+1);
   else if(cp>=0x2780&&cp<=0x2789)out+=String(cp-0x2780+1);
   else if(cp>=0x278a&&cp<=0x2793)out+=String(cp-0x278a+1);
   else if(cp>=0x24eb&&cp<=0x24f4)out+=String(cp-0x24eb+11);
   else if(cp===0x24ff||cp===0x1f10b||cp===0x1f10c)out+="0";
   else if(cp>=0x1f150&&cp<=0x1f169)out+=String.fromCharCode(65+cp-0x1f150);
   else if(cp>=0x1f170&&cp<=0x1f189)out+=String.fromCharCode(65+cp-0x1f170);
   else if(cp>=0x3248&&cp<=0x324f)out+=String((cp-0x3248+1)*10);
   else out+=c;}
  const circ="[\\u25cb-\\u25ef\\u25f4-\\u25f7\\u29be\\u29bf\\u2b24\\u26aa-\\u26ac\\u2295-\\u229d\\u29b5-\\u29c3\\u{1f534}\\u{1f535}\\u{1f7e0}-\\u{1f7e4}\\u25ce\\u25c9\\u2b55\\u{1f518}\\u23fa\\u274d\\u2686-\\u2689\\u25cc]";
  /* regional-indicator flags preserved; credential RI use collapses */
  for(let i=0;i<3;i++)out=out
   .replace(/\(([A-Za-z0-9])\)(?=\([A-Za-z0-9]\)|[A-Za-z0-9])/g,"$1")
   .replace(/(?<=[A-Za-z0-9])\(([A-Za-z0-9])\)/g,"$1");
  const ri="[\\u{1f1e6}-\\u{1f1ff}]";
  const tailSet=new Set(("butterfly feather ocean moon star river mountain forest flower tree leaf stone diamond pearl ruby emerald marble silk copper iron glass paper book song story shadow ghost angel demon dragon wolf bear horse cat dog bird fish snake spider bee ant deer sheep cow pig lion tiger elephant giraffe zebra penguin dolphin whale shark octopus turtle frog rabbit mouse monkey panda koala kangaroo monument moment cement element supplement testament sacrament vestment casement tenement filament ligament sediment rudiment condiment city university community appliance ambulance organism mechanism prism handbook notebook textbook jewel ruby emerald porcelain satin honey milk smoke flame wind elephant giraffe penguin dolphin whale shark turtle frog rabbit mouse panda gift door photo cuddle sleep insta dream heart soul garden star earth sky river mountain forest diamond pearl crystal velvet silk gold silver basement pavement apartment department compartment fragment segment pigment garment ornament document instrument equipment parliament complement sauce love economy manager symbol gesture coin sign word reminder placeholder example sample demo recipe menu weapon garden society service agent mission level place room door life history world success happiness beauty power strength wisdom knowledge gratitude friendship patience consistency trust hope joy peace kindness courage honesty loyalty freedom justice truth faith grace mercy note keynote ready night today forever home serenity harmony compassion empathy resilience dignity integrity tranquility belonging purpose meaning wonder awe delight euphoria bliss calmness mindfulness awareness solitude fortitude devotion reverence humility modesty generosity charity benevolence tolerance acceptance forgiveness reconciliation unity solidarity community identity heritage legacy destiny fate fortune luck chance opportunity possibility potential growth healing recovery renewal transformation awakening enlightenment liberation empowerment autonomy independence sovereignty creativity imagination curiosity inspiration motivation ambition determination perseverance endurance discipline focus clarity vision insight intuition perception memory dream aspiration desire longing nostalgia melancholy sorrow grief mourning anxiety fear anger rage envy jealousy pride shame guilt regret remorse embarrassment confusion uncertainty doubt skepticism belief spirituality divinity sacredness holiness purity innocence virtue morality ethics conscience honor respect admiration appreciation recognition prestige reputation influence authority wealth prosperity abundance scarcity poverty luxury comfort security safety stability balance equilibrium rhythm melody silence stillness emptiness fullness wholeness completeness perfection excellence optimism altruism privacy intimacy legitimacy nature culture adventure closure fulfillment enjoyment contentment belongingness togetherness kindnesses solace reverie epiphany catharsis serendipity magnitude longitude latitude altitude attitude aptitude multitude plenitude rectitude servitude similitude turpitude vicissitude worship science absence presence confidence evidence residence intelligence negligence diligence excellence reverence coherence perseverance temperance tolerance ignorance arrogance elegance significance relevance maintenance sustenance acquaintance annoyance avoidance deliverance disturbance inheritance insurance resemblance utterance vigilance violence sentence childhood neighborhood brotherhood sisterhood motherhood fatherhood adulthood parenthood priesthood knighthood widowhood bachelorhood orphanhood falsehood likelihood membership leadership partnership relationship ownership craftsmanship scholarship hardship citizenship championship sponsorship mentorship authorship readership fellowship companionship guardianship effectiveness sensitivity velocity simplicity authenticity electricity publicity toxicity curiosity generosity animosity atrocity brevity complexity diversity equality familiarity formality functionality generality hospitality humanity immunity individuality infinity ingenuity intensity longevity maturity mortality necessity neutrality normality originality personality popularity productivity rationality reality relativity reliability responsibility rigidity salinity severity similarity sincerity solidity spontaneity stupidity superiority sustainability tenacity uniformity universality validity vanity variety versatility visibility vitality vulnerability kingdom boredom stardom fandom martyrdom serfdom chiefdom dukedom earldom popedom realism optimism pessimism heroism patriotism criticism tourism alcoholism capitalism socialism liberalism conservatism feminism racism sexism ageism ableism nationalism regionalism globalism localism centralism formalism legalism naturalism humanism vegetarianism veganism atheism theism monotheism polytheism buddhism hinduism sikhism jainism taoism stoicism cynicism romanticism classicism modernism surrealism accuracy delicacy intimacy diplomacy fallacy conspiracy piracy literacy numeracy advocacy candidacy supremacy adequacy inaccuracy illiteracy movement agreement development government environment achievement excitement amazement amusement improvement arrangement management engagement encouragement establishment punishment nourishment accomplishment astonishment bewilderment embarrassment entertainment equipment investment commitment assignment attachment detachment replacement importance distance resistance existence persistence insistence consistence dependence independence attendance appearance performance acceptance allowance difference preference reference occurrence melancholia saudade hygge wanderlust fernweh schadenfreude zeitgeist weltschmerz ennui malaise lethargy torpor stupor rapture ecstasy elation exuberance jubilation lamentation desolation isolation alienation emancipation vindication contemplation meditation reflection introspection cognition consciousness wakefulness sleepiness drowsiness alertness attentiveness thoughtfulness carelessness recklessness fearlessness hopelessness helplessness restlessness breathlessness weightlessness timelessness endlessness boundlessness formlessness shapelessness namelessness tenderness democracy affection radiance nobility mysticism quietude township kinship sainthood beatitude celebration emotion judgment enchantment brilliance adolescence tranquillity fragility eternity priority christendom officialdom judaism hedonism nihilism communism rationalism aristocracy bureaucracy celibacy efficacy stable unstable notion seldom egoism calm warmth content quiet gentle sacred delicious beautiful helpful growing thriving booming handwritten happy sad angry tired hungry thirsty awake asleep aware careful certain clear close cold warm hot cool dry wet soft rough smooth sharp bright dark heavy light heavy wonderful amazing lovely pretty ugly funny serious silly brave shy bold proud humble polite rude kind cruel friendly lonely busy lazy early late young ancient modern fresh stale clean dirty neat messy safe dangerous careful expanding rising falling shining glowing flowing evolving developing improving declining blue red green yellow orange purple pink brown black white gray grey gold silver tonight today forever tomorrow yesterday morning evening afternoon midnight dawn dusk spring summer autumn fall winter monday tuesday wednesday thursday friday saturday sunday").split(" "));
  const tailOk=(str,off)=>{const mm=new RegExp("^(?:"+circ+"|"+ri+"|\\s)+([A-Za-z]+(?:-[A-Za-z]+)*)","u").exec(str.slice(off));
   if(!mm)return false;const w=mm[1].toLowerCase();const cands=[w];
   if(w.endsWith("ies"))cands.push(w.slice(0,-3)+"y");
   if(w.endsWith("ves")){cands.push(w.slice(0,-3)+"f");cands.push(w.slice(0,-3)+"fe");}
   if(w.endsWith("es"))cands.push(w.slice(0,-2));
   if(w.endsWith("s"))cands.push(w.slice(0,-1));
   {const hw=w.replace(/[-_]+/g,"");cands.push(hw);if(hw.endsWith("ies"))cands.push(hw.slice(0,-3)+"y");if(hw.endsWith("es"))cands.push(hw.slice(0,-2));if(hw.endsWith("s"))cands.push(hw.slice(0,-1));}
   if(new RegExp("(?:"+circ+"|"+ri+")\\s*[A-Za-z0-9]","u").test(str.slice(off+mm[0].length)))return false;
   if(["butterfly","knives","wives","shelves","babies","parties","potatoes","tomatoes","children","men","women","people","feet","teeth","mice","geese","oxen","leaves","lives","halves","loaves","thieves","calves","selves","credit","whole","feather","ocean","moon","star","river","mountain","forest","flower","tree","leaf","stone","diamond","pearl","ruby","emerald","marble","silk","copper","iron","glass","paper","book","song","story","shadow","ghost","angel","demon","dragon","wolf","bear","horse","cat","dog","bird","fish","snake","spider","bee","ant","deer","sheep","cow","pig","lion","tiger","elephant","giraffe","zebra","penguin","dolphin","whale","shark","octopus","turtle","frog","rabbit","mouse","monkey","panda","koala","kangaroo","monument","moment","cement","element","supplement","testament","sacrament","vestment","casement","tenement","filament","ligament","sediment","rudiment","condiment","city","university","community","appliance","ambulance","organism","mechanism","prism","handbook","notebook","textbook","jewel","ruby","emerald","porcelain","satin","honey","milk","smoke","flame","wind","elephant","giraffe","penguin","dolphin","whale","shark","turtle","frog","rabbit","mouse","panda","gift","door","photo","cuddle","sleep","insta","dream","heart","soul","garden","star","earth","sky","river","mountain","forest","diamond","pearl","crystal","velvet","silk","gold","silver","basement","pavement","apartment","department","compartment","fragment","segment","pigment","garment","ornament","document","instrument","equipment","parliament","complement"].some(x=>cands.includes(x)))return true;
   if(["serenity","harmony","compassion","empathy","resilience","dignity","integrity","tranquility","belonging","purpose","meaning","wonder","awe","delight","euphoria","bliss","mindfulness","awareness","solitude","fortitude","devotion","reverence","humility","modesty","generosity","charity","benevolence","tolerance","acceptance","forgiveness","reconciliation","unity","solidarity","love","gratitude","joy","peace","hope","trust","faith","grace","mercy","solace","reverie","epiphany","catharsis","serendipity","ambience","charisma","synergy","momentum","essence","knowledge","power","beauty","truth","justice","courage","honesty","loyalty","soul","spirit","dream","memory","desire","fate","destiny","fortune","luck","strength","consistency","history","mystery","energy","melody","rhythm","nature","culture","adventure","closure","glory","victory"].some(x=>cands.includes(x))||cands.some(c=>/(ness|ship|hood|ment|ity|tion|sion|ance|ence|dom|ism|acy|tude)$/.test(c)&&this.abstractish(c)))return false;
   return cands.some(c=>tailSet.has(c))||this.abstractish(w)
    ||this.predicateish(w,tailSet);};
  for(const kw of ["password","passwd","secret","token","access","api","key",
   "apikey","secretkey","accesstoken"]){
   out=out.replace(new RegExp(kw.split("").join("(?:"+circ+"|"+ri+")*")+"(?![A-Za-z0-9])","giu"),
    (m,off,str)=>{if(!new RegExp(circ+"|"+ri,"u").test(m))return m;
     if(["accesstoken","secretkey","apikey"].includes(kw)&&tailOk(str,off+m.length))return m;
     return kw;});
   const spelled=kw.split("").map(c=>"(?:"+c+"|"+
    String.fromCodePoint(0x1f1e6+c.charCodeAt(0)-97)+")").join("");
   out=out.replace(new RegExp(spelled+"(?![A-Za-z0-9])","giu"),
    (m,off,str)=>{if(!new RegExp(ri,"u").test(m))return m;
     if(["accesstoken","secretkey","apikey"].includes(kw)&&tailOk(str,off+m.length))return m;
     return kw;});}
  const kwTok=new Set(["password","passwd","pwd","secret","token","access",
   "api","key","keys","sk","ghp","gho","hf","npm","xai",
   "apikey","secretkey","accesstoken"]);
  return out.replace(new RegExp("([A-Za-z0-9]+)?(\\s*)"+circ+"+(\\s*)([A-Za-z0-9]+(?:-[A-Za-z]+)*)?","gu"),
   (m,left,pre,post,right,off,str)=>{const l=(left||"").toLowerCase(),
     r=(right||"").toLowerCase();
    const secretish=kwTok.has(l)||kwTok.has(r)||
     ["password","secret","token"].some(k=>l.includes(k)||r.includes(k))||
     ["apikey","accesstoken","secretkey"].includes(l+r)||
     (l.length>=4&&r.length>=4&&/\d/.test(l)&&/[a-z]/.test(l)&&
      /\d/.test(r)&&/[a-z]/.test(r));
    const prose=new Set(("pure total absolute sheer utter complete perfect true real entire whole full mere simple plain a above absent accepted active actually again agent alive all allowed almost already always an approved at available away back bad beauty behind being below best big blocked by changed closed coin coming confirmed consistency correct courage created dead deleted demo denied different digital disabled doing door earned easy economy empty enabled even example expired faith fake false finally first for forever forgotten free freedom friendship from full garden gesture getting gift going good grace granted gratitude happiness hard here hidden history home honesty hope how important in inactive incorrect ingredient ingredients inside invalid invisible issued it joy just justice keeping keepsake kept keynote kindness knowledge known large less level life locked long looking love loyalty magic making manager maybe me memento menu mercy mine missing mission more most near nearly needed never new night not note now of often old on once one only open ours out outside over patience peace physical place placeholder power present pretty private probably public quite rather ready real really recipe rejected reminder representation required reset revoked room rotated safe same sample sauce saved secret secure service shared short shown sign simple small so society sometimes souvenir still stored strength strong success symbol symbolic taking that the theirs there they this tiny tips to today tonight too true trust truth twice two unavailable under unknown unlocked unsafe updated us used using usually valid value verified very virtual visible we weak weapon well what when who why wins wisdom with without word working world worst wrong yet you yours serenity harmony compassion empathy resilience dignity integrity tranquility belonging purpose meaning wonder awe delight euphoria bliss calmness mindfulness awareness solitude fortitude devotion reverence humility modesty generosity charity benevolence tolerance acceptance forgiveness reconciliation unity solidarity community identity heritage legacy destiny fate fortune luck chance opportunity possibility potential growth healing recovery renewal transformation awakening enlightenment liberation empowerment autonomy independence sovereignty creativity imagination curiosity inspiration motivation ambition determination perseverance endurance discipline focus clarity vision insight intuition perception memory dream aspiration desire longing nostalgia melancholy sorrow grief mourning anxiety fear anger rage envy jealousy pride shame guilt regret remorse embarrassment confusion uncertainty doubt skepticism belief spirituality divinity sacredness holiness purity innocence virtue morality ethics conscience honor respect admiration appreciation recognition prestige reputation influence authority wealth prosperity abundance scarcity poverty luxury comfort security safety stability balance equilibrium rhythm melody silence stillness emptiness fullness wholeness completeness perfection excellence optimism altruism privacy intimacy legitimacy nature culture adventure closure fulfillment enjoyment contentment belongingness togetherness kindnesses solace reverie epiphany catharsis serendipity magnitude longitude latitude altitude attitude aptitude multitude plenitude rectitude servitude similitude turpitude vicissitude worship science absence presence confidence evidence residence intelligence negligence diligence excellence reverence coherence perseverance temperance tolerance ignorance arrogance elegance significance relevance maintenance sustenance acquaintance annoyance avoidance deliverance disturbance inheritance insurance resemblance utterance vigilance violence sentence childhood neighborhood brotherhood sisterhood motherhood fatherhood adulthood parenthood priesthood knighthood widowhood bachelorhood orphanhood falsehood likelihood membership leadership partnership relationship ownership craftsmanship scholarship hardship citizenship championship sponsorship mentorship authorship readership fellowship companionship guardianship effectiveness sensitivity velocity simplicity authenticity electricity publicity toxicity curiosity generosity animosity atrocity brevity complexity diversity equality familiarity formality functionality generality hospitality humanity immunity individuality infinity ingenuity intensity longevity maturity mortality necessity neutrality normality originality personality popularity productivity rationality reality relativity reliability responsibility rigidity salinity severity similarity sincerity solidity spontaneity stupidity superiority sustainability tenacity uniformity universality validity vanity variety versatility visibility vitality vulnerability kingdom boredom stardom fandom martyrdom serfdom chiefdom dukedom earldom popedom realism optimism pessimism heroism patriotism criticism tourism alcoholism capitalism socialism liberalism conservatism feminism racism sexism ageism ableism nationalism regionalism globalism localism centralism formalism legalism naturalism humanism vegetarianism veganism atheism theism monotheism polytheism buddhism hinduism sikhism jainism taoism stoicism cynicism romanticism classicism modernism surrealism accuracy delicacy intimacy diplomacy fallacy conspiracy piracy literacy numeracy advocacy candidacy supremacy adequacy inaccuracy illiteracy movement agreement development government environment achievement excitement amazement amusement improvement arrangement management engagement encouragement establishment punishment nourishment accomplishment astonishment bewilderment embarrassment entertainment equipment investment commitment assignment attachment detachment replacement importance distance resistance existence persistence insistence consistence dependence independence attendance appearance performance acceptance allowance difference preference reference occurrence melancholia saudade hygge wanderlust fernweh schadenfreude zeitgeist weltschmerz ennui malaise lethargy torpor stupor rapture ecstasy elation exuberance jubilation lamentation desolation isolation alienation emancipation vindication contemplation meditation reflection introspection cognition consciousness wakefulness sleepiness drowsiness alertness attentiveness thoughtfulness carelessness recklessness fearlessness hopelessness helplessness restlessness breathlessness weightlessness timelessness endlessness boundlessness formlessness shapelessness namelessness tenderness democracy affection radiance nobility mysticism quietude township kinship sainthood beatitude celebration emotion judgment enchantment brilliance adolescence tranquillity fragility eternity priority christendom officialdom judaism hedonism nihilism communism rationalism aristocracy bureaucracy celibacy efficacy stable unstable notion seldom egoism calm warmth content quiet gentle sacred delicious beautiful helpful growing thriving booming handwritten happy sad angry tired hungry thirsty awake asleep aware careful certain clear close cold warm hot cool dry wet soft rough smooth sharp bright dark heavy light heavy wonderful amazing lovely pretty ugly funny serious silly brave shy bold proud humble polite rude kind cruel friendly lonely busy lazy early late young ancient modern fresh stale clean dirty neat messy safe dangerous careful expanding rising falling shining glowing flowing evolving developing improving declining blue red green yellow orange purple pink brown black white gray grey gold silver tonight today forever tomorrow yesterday morning evening afternoon midnight dawn dusk spring summer autumn fall winter monday tuesday wednesday thursday friday saturday sunday").split(" "));
    if(["butterfly","knives","wives","shelves","babies","parties","potatoes","tomatoes","children","men","women","people","feet","teeth","mice","geese","oxen","leaves","lives","halves","loaves","thieves","calves","selves","credit","whole","feather","ocean","moon","star","river","mountain","forest","flower","tree","leaf","stone","diamond","pearl","ruby","emerald","marble","silk","copper","iron","glass","paper","book","song","story","shadow","ghost","angel","demon","dragon","wolf","bear","horse","cat","dog","bird","fish","snake","spider","bee","ant","deer","sheep","cow","pig","lion","tiger","elephant","giraffe","zebra","penguin","dolphin","whale","shark","octopus","turtle","frog","rabbit","mouse","monkey","panda","koala","kangaroo","monument","moment","cement","element","supplement","testament","sacrament","vestment","casement","tenement","filament","ligament","sediment","rudiment","condiment","city","university","community","appliance","ambulance","organism","mechanism","prism","handbook","notebook","textbook","jewel","porcelain","satin","honey","milk","smoke","flame","wind","gift","door","photo","cuddle","sleep","insta","dream","heart","soul","garden","earth","sky","crystal","velvet","gold","silver","basement","pavement","apartment","department","compartment","fragment","segment","pigment","garment","ornament","document","instrument","equipment","parliament","complement"].some(x=>[r,r.replace(/ies$/,"y"),r.replace(/ves$/,"f"),r.replace(/ves$/,"fe"),r.replace(/e?s$/,"")].includes(x)))return m;
    if((prose.has(r)||prose.has(r.replace(/ies$/,"y"))||prose.has(r.replace(/e?s$/,""))||this.abstractish(r)||this.predicateish(r,prose))&&kwTok.has(l))return m;
    if([["access","token"],["secret","key"],["api","key"]].some(([a,b])=>a===l&&b===r)&&tailOk(str,off+m.length))return m;
    return secretish&&left&&right?left+" - "+right:m;});},
 clean(t){let u=this.foldCircles(this.spaceEnclosed(this.decodeEntities(t)).normalize("NFKC").replace(/([A-Za-z]+)(?:\s+(?:[-\u2010-\u2015\u2212]\s*)+|\s*(?:[-\u2010-\u2015\u2212]\s+)+)(likes|worthies|nesses|like|worthy|ness|less|ful|ous|ish|ship|hood|ment|ity|dom|ism|acy|tude|ance|ence|written|broken|spoken|chosen|frozen|ly|some|someness)\b/gi,"$1-$2").replace(/([A-Za-z]+)[-_]{2,}([A-Za-z]+)/g,"$1-$2").replace(/([A-Za-z]+)_+(likes|worthies|nesses|like|worthy|ness|less|ful|ous|ish|ship|hood|ment|ity|dom|ism|acy|tude|ance|ence|written|broken|spoken|chosen|frozen|ly|some|someness)\b/gi,"$1-$2"))
   .replace(/\t/g," ");
  u=u.replace(/(?:api[\u25cb-\u25ef\u25f4-\u25f7\u29be\u29bf\u2b24\u26aa-\u26ac\u2295-\u229d\u29b5-\u29c3\u25ce\u25c9\u2b55\u23fa\u274d\u2686-\u2689\u25cc\u2022\u00b7\u2027\u2219]key|access[\u25cb-\u25ef\u25f4-\u25f7\u29be\u29bf\u2b24\u26aa-\u26ac\u2295-\u229d\u29b5-\u29c3\u25ce\u25c9\u2b55\u23fa\u274d\u2686-\u2689\u25cc\u2022\u00b7\u2027\u2219]token|secret[\u25cb-\u25ef\u25f4-\u25f7\u29be\u29bf\u2b24\u26aa-\u26ac\u2295-\u229d\u29b5-\u29c3\u25ce\u25c9\u2b55\u23fa\u274d\u2686-\u2689\u25cc\u2022\u00b7\u2027\u2219](?:key|sauce)|password)[\u25cb-\u25ef\u25f4-\u25f7\u29be\u29bf\u2b24\u26aa-\u26ac\u2295-\u229d\u29b5-\u29c3\u25ce\u25c9\u2b55\u23fa\u274d\u2686-\u2689\u25cc\u2022\u00b7\u2027\u2219][a-z]+(?:ness|ship|hood|ment|ity|tion|sion|ance|ence|dom|ism|acy|tude)es(?![A-Za-z0-9])/gi,"[redacted]");
  u=u.replace(/\u017f/g,"s").replace(/\u212a/g,"K").replace(/\u2800/g," ");
  u=u.replace(/[\u0430\u0435\u043e\u0440\u0441\u0445\u0443\u0456\u0458\u0454\u03b1\u03b5\u03b9\u03ba\u03bd\u03bf\u03c1\u03c4\u03c5\u03c7\u0410\u0412\u0415\u041a\u041c\u041d\u041e\u0420\u0421\u0422\u0425]/g,
   c=>({"\u0430":"a","\u0435":"e","\u043e":"o","\u0440":"p","\u0441":"c",
    "\u0445":"x","\u0443":"y","\u0456":"i","\u0458":"j","\u0454":"e",
    "\u03b1":"a","\u03b5":"e","\u03b9":"i","\u03ba":"k","\u03bd":"v",
    "\u03bf":"o","\u03c1":"p","\u03c4":"t","\u03c5":"u","\u03c7":"x",
    "\u0410":"A","\u0412":"B","\u0415":"E","\u041a":"K","\u041c":"M",
    "\u041d":"H","\u041e":"O","\u0420":"P","\u0421":"C","\u0422":"T",
    "\u0425":"X"}[c]||c));
  u=u.replace(/[\ufdd0-\ufdef\ufffe\uffff\u{1fffe}\u{1ffff}\u{2fffe}\u{2ffff}\u{3fffe}\u{3ffff}\u{4fffe}\u{4ffff}\u{5fffe}\u{5ffff}\u{6fffe}\u{6ffff}\u{7fffe}\u{7ffff}\u{8fffe}\u{8ffff}\u{9fffe}\u{9ffff}\u{afffe}\u{affff}\u{bfffe}\u{bffff}\u{cfffe}\u{cffff}\u{dfffe}\u{dffff}\u{efffe}\u{effff}\u{ffffe}\u{fffff}\u{10fffe}\u{10ffff}]/gu,"-");
  u=u.replace(/[\u2010-\u2015\u2212\uff0d\ufe63\u2043\u2e3a\u2e3b\uff70\u2017]/g,"-").replace(/<[^>]*>/g,"")
   .replace(/[\u00ad\u034f\u180e\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff\ufe00-\ufe0f\u061c\u20d0-\u20f0\ufffd\u{e0000}-\u{e007f}\u{e0100}-\u{e01ef}\x00-\x1f\x7f]/gu,"")
   .replace(/([A-Za-z])\u0301(?=[A-Za-z-])/g,"$1")
   .replace(/(?<![A-Za-z0-9_])(password|passwd|pwd|secret|token|access(?:[\u25cb-\u25ef\u25f4-\u25f7\u29be\u29bf\u2b24\u26aa-\u26ac\u2295-\u229d\u29b5-\u29c3\u{1f534}\u{1f535}\u{1f7e0}-\u{1f7e4}\u25ce\u25c9\u2b55\u{1f518}\u23fa\u274d\u2686-\u2689\u25cc\u2022\u00b7\u2027\u2219]|[\u{1f1e6}-\u{1f1ff}]|[\s_\-/.•·*+~|])*token|api(?:[\u25cb-\u25ef\u25f4-\u25f7\u29be\u29bf\u2b24\u26aa-\u26ac\u2295-\u229d\u29b5-\u29c3\u{1f534}\u{1f535}\u{1f7e0}-\u{1f7e4}\u25ce\u25c9\u2b55\u{1f518}\u23fa\u274d\u2686-\u2689\u25cc\u2022\u00b7\u2027\u2219]|[\u{1f1e6}-\u{1f1ff}]|[\s_\-/.•·*+~|])*key|secret(?:[\u25cb-\u25ef\u25f4-\u25f7\u29be\u29bf\u2b24\u26aa-\u26ac\u2295-\u229d\u29b5-\u29c3\u{1f534}\u{1f535}\u{1f7e0}-\u{1f7e4}\u25ce\u25c9\u2b55\u{1f518}\u23fa\u274d\u2686-\u2689\u25cc\u2022\u00b7\u2027\u2219]|[\u{1f1e6}-\u{1f1ff}]|[\s_\-/.•·*+~|])*key)((?:[\u25cb-\u25ef\u25f4-\u25f7\u29be\u29bf\u2b24\u26aa-\u26ac\u2295-\u229d\u29b5-\u29c3\u{1f534}\u{1f535}\u{1f7e0}-\u{1f7e4}\u25ce\u25c9\u2b55\u{1f518}\u23fa\u274d\u2686-\u2689\u25cc\u2022\u00b7\u2027\u2219]|[\u{1f1e6}-\u{1f1ff}]|[\s_\-/.•·*+~|:])+)((?!(?:is|was|equals)\b)[A-Za-z]+[.,;]?(?:(?:[\u25cb-\u25ef\u25f4-\u25f7\u29be\u29bf\u2b24\u26aa-\u26ac\u2295-\u229d\u29b5-\u29c3\u{1f534}\u{1f535}\u{1f7e0}-\u{1f7e4}\u25ce\u25c9\u2b55\u{1f518}\u23fa\u274d\u2686-\u2689\u25cc\u2022\u00b7\u2027\u2219]|[\u{1f1e6}-\u{1f1ff}]|[\s_\-/.•·*+~|:])+(?!(?:is|was|equals)\b)[A-Za-z]+[.,;]?){0,2}?)(\s*)(is|was|equals|=|:|->)(\s+(?:(?:not|really|just|now|the|a|an|very|so|quite|actually|probably|maybe|almost|nearly|pretty|only|even|still|already|pure|total|absolute|sheer|utter|complete|perfect|true|real|entire|whole|full|mere|simple|plain)\s+)*)(\S+)/giu,
    (m,a,b,c,d,e,f,val)=>{const prose=new Set(("pure total absolute sheer utter complete perfect true real entire whole full mere simple plain a above absent accepted active actually again agent alive all allowed almost already always an approved at available away back bad beauty behind being below best big blocked by changed closed coin coming confirmed consistency correct courage created dead deleted demo denied different digital disabled doing door earned easy economy empty enabled even example expired faith fake false finally first for forever forgotten free freedom friendship from full garden gesture getting gift going good grace granted gratitude happiness hard here hidden history home honesty hope how important in inactive incorrect ingredient ingredients inside invalid invisible issued it joy just justice keeping keepsake kept keynote kindness knowledge known large less level life locked long looking love loyalty magic making manager maybe me memento menu mercy mine missing mission more most near nearly needed never new night not note now of often old on once one only open ours out outside over patience peace physical place placeholder power present pretty private probably public quite rather ready real really recipe rejected reminder representation required reset revoked room rotated safe same sample sauce saved secret secure service shared short shown sign simple small so society sometimes souvenir still stored strength strong success symbol symbolic taking that the theirs there they this tiny tips to today tonight too true trust truth twice two unavailable under unknown unlocked unsafe updated us used using usually valid value verified very virtual visible we weak weapon well what when who why wins wisdom with without word working world worst wrong yet you yours serenity harmony compassion empathy resilience dignity integrity tranquility belonging purpose meaning wonder awe delight euphoria bliss calmness mindfulness awareness solitude fortitude devotion reverence humility modesty generosity charity benevolence tolerance acceptance forgiveness reconciliation unity solidarity community identity heritage legacy destiny fate fortune luck chance opportunity possibility potential growth healing recovery renewal transformation awakening enlightenment liberation empowerment autonomy independence sovereignty creativity imagination curiosity inspiration motivation ambition determination perseverance endurance discipline focus clarity vision insight intuition perception memory dream aspiration desire longing nostalgia melancholy sorrow grief mourning anxiety fear anger rage envy jealousy pride shame guilt regret remorse embarrassment confusion uncertainty doubt skepticism belief spirituality divinity sacredness holiness purity innocence virtue morality ethics conscience honor respect admiration appreciation recognition prestige reputation influence authority wealth prosperity abundance scarcity poverty luxury comfort security safety stability balance equilibrium rhythm melody silence stillness emptiness fullness wholeness completeness perfection excellence optimism altruism privacy intimacy legitimacy nature culture adventure closure fulfillment enjoyment contentment belongingness togetherness kindnesses solace reverie epiphany catharsis serendipity magnitude longitude latitude altitude attitude aptitude multitude plenitude rectitude servitude similitude turpitude vicissitude worship science absence presence confidence evidence residence intelligence negligence diligence excellence reverence coherence perseverance temperance tolerance ignorance arrogance elegance significance relevance maintenance sustenance acquaintance annoyance avoidance deliverance disturbance inheritance insurance resemblance utterance vigilance violence sentence childhood neighborhood brotherhood sisterhood motherhood fatherhood adulthood parenthood priesthood knighthood widowhood bachelorhood orphanhood falsehood likelihood membership leadership partnership relationship ownership craftsmanship scholarship hardship citizenship championship sponsorship mentorship authorship readership fellowship companionship guardianship effectiveness sensitivity velocity simplicity authenticity electricity publicity toxicity curiosity generosity animosity atrocity brevity complexity diversity equality familiarity formality functionality generality hospitality humanity immunity individuality infinity ingenuity intensity longevity maturity mortality necessity neutrality normality originality personality popularity productivity rationality reality relativity reliability responsibility rigidity salinity severity similarity sincerity solidity spontaneity stupidity superiority sustainability tenacity uniformity universality validity vanity variety versatility visibility vitality vulnerability kingdom boredom stardom fandom martyrdom serfdom chiefdom dukedom earldom popedom realism optimism pessimism heroism patriotism criticism tourism alcoholism capitalism socialism liberalism conservatism feminism racism sexism ageism ableism nationalism regionalism globalism localism centralism formalism legalism naturalism humanism vegetarianism veganism atheism theism monotheism polytheism buddhism hinduism sikhism jainism taoism stoicism cynicism romanticism classicism modernism surrealism accuracy delicacy intimacy diplomacy fallacy conspiracy piracy literacy numeracy advocacy candidacy supremacy adequacy inaccuracy illiteracy movement agreement development government environment achievement excitement amazement amusement improvement arrangement management engagement encouragement establishment punishment nourishment accomplishment astonishment bewilderment embarrassment entertainment equipment investment commitment assignment attachment detachment replacement importance distance resistance existence persistence insistence consistence dependence independence attendance appearance performance acceptance allowance difference preference reference occurrence melancholia saudade hygge wanderlust fernweh schadenfreude zeitgeist weltschmerz ennui malaise lethargy torpor stupor rapture ecstasy elation exuberance jubilation lamentation desolation isolation alienation emancipation vindication contemplation meditation reflection introspection cognition consciousness wakefulness sleepiness drowsiness alertness attentiveness thoughtfulness carelessness recklessness fearlessness hopelessness helplessness restlessness breathlessness weightlessness timelessness endlessness boundlessness formlessness shapelessness namelessness tenderness democracy affection radiance nobility mysticism quietude township kinship sainthood beatitude celebration emotion judgment enchantment brilliance adolescence tranquillity fragility eternity priority christendom officialdom judaism hedonism nihilism communism rationalism aristocracy bureaucracy celibacy efficacy stable unstable notion seldom egoism calm warmth content quiet gentle sacred delicious beautiful helpful growing thriving booming handwritten happy sad angry tired hungry thirsty awake asleep aware careful certain clear close cold warm hot cool dry wet soft rough smooth sharp bright dark heavy light heavy wonderful amazing lovely pretty ugly funny serious silly brave shy bold proud humble polite rude kind cruel friendly lonely busy lazy early late young ancient modern fresh stale clean dirty neat messy safe dangerous careful expanding rising falling shining glowing flowing evolving developing improving declining blue red green yellow orange purple pink brown black white gray grey gold silver tonight today forever tomorrow yesterday morning evening afternoon midnight dawn dusk spring summer autumn fall winter monday tuesday wednesday thursday friday saturday sunday").split(" "));
     const core=val.replace(/^[.,;:!?\"')\]]+|[.,;:!?\"')\]]+$/g,"").toLowerCase();
     return this.predicateish(core,prose)&&!/\d/.test(val)?m:a+b+c+d+e+f+"[redacted]";})
   .replace(/(?<![A-Za-z0-9_])(p[a\u00e0-\u00e5]ssw[o\u00f2-\u00f6]rds?|p[a\u00e0-\u00e5]sswd|pwd|s[e\u00e8-\u00eb]cr[e\u00e8-\u00eb]t(?:[\s_-]*k[e\u00e8-\u00eb]ys?)?|[a\u00e0-\u00e5]p[i\u00ec-\u00ef][\s_.\-/+:]*k[e\u00e8-\u00eb]ys?|[a\u00e0-\u00e5]cc[e\u00e8-\u00eb]ss[\s_-]*t[o\u00f2-\u00f6]k[e\u00e8-\u00eb]n|t[o\u00f2-\u00f6]k[e\u00e8-\u00eb]ns?)(\s+(?:is|was)\s+)((?:(?:not|really|just|now|the|a|an|very|so|quite|actually|probably|maybe|almost|nearly|pretty|only|even|still|already|pure|total|absolute|sheer|utter|complete|perfect|true|real|entire|whole|full|mere|simple|plain)\s+)+)(\S+)/giu,
    (m,kwd,cop,mods,val)=>{const prose=new Set(("pure total absolute sheer utter complete perfect true real entire whole full mere simple plain a above absent accepted active actually again agent alive all allowed almost already always an approved at available away back bad beauty behind being below best big blocked by changed closed coin coming confirmed consistency correct courage created dead deleted demo denied different digital disabled doing door earned easy economy empty enabled even example expired faith fake false finally first for forever forgotten free freedom friendship from full garden gesture getting gift going good grace granted gratitude happiness hard here hidden history home honesty hope how important in inactive incorrect ingredient ingredients inside invalid invisible issued it joy just justice keeping keepsake kept keynote kindness knowledge known large less level life locked long looking love loyalty magic making manager maybe me memento menu mercy mine missing mission more most near nearly needed never new night not note now of often old on once one only open ours out outside over patience peace physical place placeholder power present pretty private probably public quite rather ready real really recipe rejected reminder representation required reset revoked room rotated safe same sample sauce saved secret secure service shared short shown sign simple small so society sometimes souvenir still stored strength strong success symbol symbolic taking that the theirs there they this tiny tips to today tonight too true trust truth twice two unavailable under unknown unlocked unsafe updated us used using usually valid value verified very virtual visible we weak weapon well what when who why wins wisdom with without word working world worst wrong yet you yours serenity harmony compassion empathy resilience dignity integrity tranquility belonging purpose meaning wonder awe delight euphoria bliss calmness mindfulness awareness solitude fortitude devotion reverence humility modesty generosity charity benevolence tolerance acceptance forgiveness reconciliation unity solidarity community identity heritage legacy destiny fate fortune luck chance opportunity possibility potential growth healing recovery renewal transformation awakening enlightenment liberation empowerment autonomy independence sovereignty creativity imagination curiosity inspiration motivation ambition determination perseverance endurance discipline focus clarity vision insight intuition perception memory dream aspiration desire longing nostalgia melancholy sorrow grief mourning anxiety fear anger rage envy jealousy pride shame guilt regret remorse embarrassment confusion uncertainty doubt skepticism belief spirituality divinity sacredness holiness purity innocence virtue morality ethics conscience honor respect admiration appreciation recognition prestige reputation influence authority wealth prosperity abundance scarcity poverty luxury comfort security safety stability balance equilibrium rhythm melody silence stillness emptiness fullness wholeness completeness perfection excellence optimism altruism privacy intimacy legitimacy nature culture adventure closure fulfillment enjoyment contentment belongingness togetherness kindnesses solace reverie epiphany catharsis serendipity magnitude longitude latitude altitude attitude aptitude multitude plenitude rectitude servitude similitude turpitude vicissitude worship science absence presence confidence evidence residence intelligence negligence diligence excellence reverence coherence perseverance temperance tolerance ignorance arrogance elegance significance relevance maintenance sustenance acquaintance annoyance avoidance deliverance disturbance inheritance insurance resemblance utterance vigilance violence sentence childhood neighborhood brotherhood sisterhood motherhood fatherhood adulthood parenthood priesthood knighthood widowhood bachelorhood orphanhood falsehood likelihood membership leadership partnership relationship ownership craftsmanship scholarship hardship citizenship championship sponsorship mentorship authorship readership fellowship companionship guardianship effectiveness sensitivity velocity simplicity authenticity electricity publicity toxicity curiosity generosity animosity atrocity brevity complexity diversity equality familiarity formality functionality generality hospitality humanity immunity individuality infinity ingenuity intensity longevity maturity mortality necessity neutrality normality originality personality popularity productivity rationality reality relativity reliability responsibility rigidity salinity severity similarity sincerity solidity spontaneity stupidity superiority sustainability tenacity uniformity universality validity vanity variety versatility visibility vitality vulnerability kingdom boredom stardom fandom martyrdom serfdom chiefdom dukedom earldom popedom realism optimism pessimism heroism patriotism criticism tourism alcoholism capitalism socialism liberalism conservatism feminism racism sexism ageism ableism nationalism regionalism globalism localism centralism formalism legalism naturalism humanism vegetarianism veganism atheism theism monotheism polytheism buddhism hinduism sikhism jainism taoism stoicism cynicism romanticism classicism modernism surrealism accuracy delicacy intimacy diplomacy fallacy conspiracy piracy literacy numeracy advocacy candidacy supremacy adequacy inaccuracy illiteracy movement agreement development government environment achievement excitement amazement amusement improvement arrangement management engagement encouragement establishment punishment nourishment accomplishment astonishment bewilderment embarrassment entertainment equipment investment commitment assignment attachment detachment replacement importance distance resistance existence persistence insistence consistence dependence independence attendance appearance performance acceptance allowance difference preference reference occurrence melancholia saudade hygge wanderlust fernweh schadenfreude zeitgeist weltschmerz ennui malaise lethargy torpor stupor rapture ecstasy elation exuberance jubilation lamentation desolation isolation alienation emancipation vindication contemplation meditation reflection introspection cognition consciousness wakefulness sleepiness drowsiness alertness attentiveness thoughtfulness carelessness recklessness fearlessness hopelessness helplessness restlessness breathlessness weightlessness timelessness endlessness boundlessness formlessness shapelessness namelessness tenderness democracy affection radiance nobility mysticism quietude township kinship sainthood beatitude celebration emotion judgment enchantment brilliance adolescence tranquillity fragility eternity priority christendom officialdom judaism hedonism nihilism communism rationalism aristocracy bureaucracy celibacy efficacy stable unstable notion seldom egoism calm warmth content quiet gentle sacred delicious beautiful helpful growing thriving booming handwritten happy sad angry tired hungry thirsty awake asleep aware careful certain clear close cold warm hot cool dry wet soft rough smooth sharp bright dark heavy light heavy wonderful amazing lovely pretty ugly funny serious silly brave shy bold proud humble polite rude kind cruel friendly lonely busy lazy early late young ancient modern fresh stale clean dirty neat messy safe dangerous careful expanding rising falling shining glowing flowing evolving developing improving declining blue red green yellow orange purple pink brown black white gray grey gold silver tonight today forever tomorrow yesterday morning evening afternoon midnight dawn dusk spring summer autumn fall winter monday tuesday wednesday thursday friday saturday sunday").split(" "));
     const abstract=new Set(("symbol sauce love gratitude friendship patience consistency trust hope joy peace kindness courage honesty loyalty freedom justice truth faith grace mercy economy manager gesture coin sign word reminder placeholder example sample demo recipe menu serenity harmony compassion empathy resilience dignity integrity tranquility belonging purpose meaning wonder awe delight euphoria bliss calmness mindfulness awareness solitude fortitude devotion reverence humility modesty generosity charity benevolence tolerance acceptance forgiveness reconciliation unity solidarity community identity heritage legacy destiny fate fortune luck chance opportunity possibility potential growth healing recovery renewal transformation awakening enlightenment liberation empowerment autonomy independence sovereignty creativity imagination curiosity inspiration motivation ambition determination perseverance endurance discipline focus clarity vision insight intuition perception memory dream aspiration desire longing nostalgia melancholy sorrow grief mourning anxiety fear anger rage envy jealousy pride shame guilt regret remorse embarrassment confusion uncertainty doubt skepticism belief spirituality divinity sacredness holiness purity innocence virtue morality ethics conscience honor respect admiration appreciation recognition prestige reputation influence authority wealth prosperity abundance scarcity poverty luxury comfort security safety stability balance equilibrium rhythm melody silence stillness emptiness fullness wholeness completeness perfection excellence optimism altruism privacy intimacy legitimacy nature culture adventure closure fulfillment enjoyment contentment belongingness togetherness kindnesses solace reverie epiphany catharsis serendipity magnitude longitude latitude altitude attitude aptitude multitude plenitude rectitude servitude similitude turpitude vicissitude worship science absence presence confidence evidence residence intelligence negligence diligence excellence reverence coherence perseverance temperance tolerance ignorance arrogance elegance significance relevance maintenance sustenance acquaintance annoyance avoidance deliverance disturbance inheritance insurance resemblance utterance vigilance violence sentence childhood neighborhood brotherhood sisterhood motherhood fatherhood adulthood parenthood priesthood knighthood widowhood bachelorhood orphanhood falsehood likelihood membership leadership partnership relationship ownership craftsmanship scholarship hardship citizenship championship sponsorship mentorship authorship readership fellowship companionship guardianship effectiveness sensitivity velocity simplicity authenticity electricity publicity toxicity curiosity generosity animosity atrocity brevity complexity diversity equality familiarity formality functionality generality hospitality humanity immunity individuality infinity ingenuity intensity longevity maturity mortality necessity neutrality normality originality personality popularity productivity rationality reality relativity reliability responsibility rigidity salinity severity similarity sincerity solidity spontaneity stupidity superiority sustainability tenacity uniformity universality validity vanity variety versatility visibility vitality vulnerability kingdom boredom stardom fandom martyrdom serfdom chiefdom dukedom earldom popedom realism optimism pessimism heroism patriotism criticism tourism alcoholism capitalism socialism liberalism conservatism feminism racism sexism ageism ableism nationalism regionalism globalism localism centralism formalism legalism naturalism humanism vegetarianism veganism atheism theism monotheism polytheism buddhism hinduism sikhism jainism taoism stoicism cynicism romanticism classicism modernism surrealism accuracy delicacy intimacy diplomacy fallacy conspiracy piracy literacy numeracy advocacy candidacy supremacy adequacy inaccuracy illiteracy movement agreement development government environment achievement excitement amazement amusement improvement arrangement management engagement encouragement establishment punishment nourishment accomplishment astonishment bewilderment embarrassment entertainment equipment investment commitment assignment attachment detachment replacement importance distance resistance existence persistence insistence consistence dependence independence attendance appearance performance acceptance allowance difference preference reference occurrence melancholia saudade hygge wanderlust fernweh schadenfreude zeitgeist weltschmerz ennui malaise lethargy torpor stupor rapture ecstasy elation exuberance jubilation lamentation desolation isolation alienation emancipation vindication contemplation meditation reflection introspection cognition consciousness wakefulness sleepiness drowsiness alertness attentiveness thoughtfulness carelessness recklessness fearlessness hopelessness helplessness restlessness breathlessness weightlessness timelessness endlessness boundlessness formlessness shapelessness namelessness tenderness democracy affection radiance nobility mysticism quietude township kinship sainthood beatitude celebration emotion judgment enchantment brilliance adolescence tranquillity fragility eternity priority christendom officialdom judaism hedonism nihilism communism rationalism aristocracy bureaucracy celibacy efficacy stable unstable notion seldom egoism calm warmth content quiet gentle sacred delicious beautiful helpful growing thriving booming handwritten happy sad angry tired hungry thirsty awake asleep aware careful certain clear close cold warm hot cool dry wet soft rough smooth sharp bright dark heavy light heavy wonderful amazing lovely pretty ugly funny serious silly brave shy bold proud humble polite rude kind cruel friendly lonely busy lazy early late young ancient modern fresh stale clean dirty neat messy safe dangerous careful expanding rising falling shining glowing flowing evolving developing improving declining").split(" "));
     const core=val.replace(/^[.,;:!?\"')\]]+|[.,;:!?\"')\]]+$/g,"").toLowerCase();
     const cred=/^(password|passwd|pwd|api|access)/.test(kwd.toLowerCase())||kwd.toLowerCase().includes("key");
     const abstr=this.abstractish(core);return this.predicateish(core,prose)&&(!cred||(prose.has(core)&&!abstract.has(core)&&!abstr&&!core.endsWith("ing")))&&!/\d/.test(val)?m:kwd+cop+mods+"[redacted]";})
   .replace(/(?<![A-Za-z0-9_])(p[a\u00e0-\u00e5]ssw[o\u00f2-\u00f6]rds?|p[a\u00e0-\u00e5]sswd|pwd|s[e\u00e8-\u00eb]cr[e\u00e8-\u00eb]t(?:[\s_-]*k[e\u00e8-\u00eb]ys?)?|[a\u00e0-\u00e5]p[i\u00ec-\u00ef][\s_.\-/+:]*k[e\u00e8-\u00eb]ys?|[a\u00e0-\u00e5]cc[e\u00e8-\u00eb]ss[\s_-]*t[o\u00f2-\u00f6]k[e\u00e8-\u00eb]n|t[o\u00f2-\u00f6]k[e\u00e8-\u00eb]ns?)((?:\s*(?:(?:is|was|equals)\b|[:=]+|->|-|&[A-Za-z]+;?|[^A-Za-z0-9\s]{1,3}))+)\s*(\S+)(?:\s+((?!(?:secret|token|password|passwd|pwd|api|access|key)\b)\S+))?/giu,
    (m,kwd,sep,val,nxt)=>{const core=val.replace(/^[.,;:!?\"')\]]+|[.,;:!?\"')\]]+$/g,"").toLowerCase();
     const prose=new Set(("pure total absolute sheer utter complete perfect true real entire whole full mere simple plain a above absent accepted active actually again agent alive all allowed almost already always an approved at available away back bad beauty behind being below best big blocked by changed closed coin coming confirmed consistency correct courage created dead deleted demo denied different digital disabled doing door earned easy economy empty enabled even example expired faith fake false finally first for forever forgotten free freedom friendship from full garden gesture getting gift going good grace granted gratitude happiness hard here hidden history home honesty hope how important in inactive incorrect ingredient ingredients inside invalid invisible issued it joy just justice keeping keepsake kept keynote kindness knowledge known large less level life locked long looking love loyalty magic making manager maybe me memento menu mercy mine missing mission more most near nearly needed never new night not note now of often old on once one only open ours out outside over patience peace physical place placeholder power present pretty private probably public quite rather ready real really recipe rejected reminder representation required reset revoked room rotated safe same sample sauce saved secret secure service shared short shown sign simple small so society sometimes souvenir still stored strength strong success symbol symbolic taking that the theirs there they this tiny tips to today tonight too true trust truth twice two unavailable under unknown unlocked unsafe updated us used using usually valid value verified very virtual visible we weak weapon well what when who why wins wisdom with without word working world worst wrong yet you yours serenity harmony compassion empathy resilience dignity integrity tranquility belonging purpose meaning wonder awe delight euphoria bliss calmness mindfulness awareness solitude fortitude devotion reverence humility modesty generosity charity benevolence tolerance acceptance forgiveness reconciliation unity solidarity community identity heritage legacy destiny fate fortune luck chance opportunity possibility potential growth healing recovery renewal transformation awakening enlightenment liberation empowerment autonomy independence sovereignty creativity imagination curiosity inspiration motivation ambition determination perseverance endurance discipline focus clarity vision insight intuition perception memory dream aspiration desire longing nostalgia melancholy sorrow grief mourning anxiety fear anger rage envy jealousy pride shame guilt regret remorse embarrassment confusion uncertainty doubt skepticism belief spirituality divinity sacredness holiness purity innocence virtue morality ethics conscience honor respect admiration appreciation recognition prestige reputation influence authority wealth prosperity abundance scarcity poverty luxury comfort security safety stability balance equilibrium rhythm melody silence stillness emptiness fullness wholeness completeness perfection excellence optimism altruism privacy intimacy legitimacy nature culture adventure closure fulfillment enjoyment contentment belongingness togetherness kindnesses solace reverie epiphany catharsis serendipity magnitude longitude latitude altitude attitude aptitude multitude plenitude rectitude servitude similitude turpitude vicissitude worship science absence presence confidence evidence residence intelligence negligence diligence excellence reverence coherence perseverance temperance tolerance ignorance arrogance elegance significance relevance maintenance sustenance acquaintance annoyance avoidance deliverance disturbance inheritance insurance resemblance utterance vigilance violence sentence childhood neighborhood brotherhood sisterhood motherhood fatherhood adulthood parenthood priesthood knighthood widowhood bachelorhood orphanhood falsehood likelihood membership leadership partnership relationship ownership craftsmanship scholarship hardship citizenship championship sponsorship mentorship authorship readership fellowship companionship guardianship effectiveness sensitivity velocity simplicity authenticity electricity publicity toxicity curiosity generosity animosity atrocity brevity complexity diversity equality familiarity formality functionality generality hospitality humanity immunity individuality infinity ingenuity intensity longevity maturity mortality necessity neutrality normality originality personality popularity productivity rationality reality relativity reliability responsibility rigidity salinity severity similarity sincerity solidity spontaneity stupidity superiority sustainability tenacity uniformity universality validity vanity variety versatility visibility vitality vulnerability kingdom boredom stardom fandom martyrdom serfdom chiefdom dukedom earldom popedom realism optimism pessimism heroism patriotism criticism tourism alcoholism capitalism socialism liberalism conservatism feminism racism sexism ageism ableism nationalism regionalism globalism localism centralism formalism legalism naturalism humanism vegetarianism veganism atheism theism monotheism polytheism buddhism hinduism sikhism jainism taoism stoicism cynicism romanticism classicism modernism surrealism accuracy delicacy intimacy diplomacy fallacy conspiracy piracy literacy numeracy advocacy candidacy supremacy adequacy inaccuracy illiteracy movement agreement development government environment achievement excitement amazement amusement improvement arrangement management engagement encouragement establishment punishment nourishment accomplishment astonishment bewilderment embarrassment entertainment equipment investment commitment assignment attachment detachment replacement importance distance resistance existence persistence insistence consistence dependence independence attendance appearance performance acceptance allowance difference preference reference occurrence melancholia saudade hygge wanderlust fernweh schadenfreude zeitgeist weltschmerz ennui malaise lethargy torpor stupor rapture ecstasy elation exuberance jubilation lamentation desolation isolation alienation emancipation vindication contemplation meditation reflection introspection cognition consciousness wakefulness sleepiness drowsiness alertness attentiveness thoughtfulness carelessness recklessness fearlessness hopelessness helplessness restlessness breathlessness weightlessness timelessness endlessness boundlessness formlessness shapelessness namelessness tenderness democracy affection radiance nobility mysticism quietude township kinship sainthood beatitude celebration emotion judgment enchantment brilliance adolescence tranquillity fragility eternity priority christendom officialdom judaism hedonism nihilism communism rationalism aristocracy bureaucracy celibacy efficacy stable unstable notion seldom egoism calm warmth content quiet gentle sacred delicious beautiful helpful growing thriving booming handwritten happy sad angry tired hungry thirsty awake asleep aware careful certain clear close cold warm hot cool dry wet soft rough smooth sharp bright dark heavy light heavy wonderful amazing lovely pretty ugly funny serious silly brave shy bold proud humble polite rude kind cruel friendly lonely busy lazy early late young ancient modern fresh stale clean dirty neat messy safe dangerous careful expanding rising falling shining glowing flowing evolving developing improving declining blue red green yellow orange purple pink brown black white gray grey gold silver tonight today forever tomorrow yesterday morning evening afternoon midnight dawn dusk spring summer autumn fall winter monday tuesday wednesday thursday friday saturday sunday").split(" "));
     const noun=new Set(("symbol gesture coin sign word reminder placeholder example sample demo representation souvenir gift keepsake memento recipe menu ingredient ingredients weapon garden society service agent mission level place room door life love history world success happiness beauty power strength wisdom knowledge sauce economy manager").split(" "));
     const abstract=new Set(("gratitude friendship patience consistency love trust hope joy peace kindness courage honesty loyalty freedom justice truth faith grace mercy forever serenity harmony compassion empathy resilience dignity integrity tranquility belonging purpose meaning wonder awe delight euphoria bliss calmness mindfulness awareness solitude fortitude devotion reverence humility modesty generosity charity benevolence tolerance acceptance forgiveness reconciliation unity solidarity community identity heritage legacy destiny fate fortune luck chance opportunity possibility potential growth healing recovery renewal transformation awakening enlightenment liberation empowerment autonomy independence sovereignty creativity imagination curiosity inspiration motivation ambition determination perseverance endurance discipline focus clarity vision insight intuition perception memory dream aspiration desire longing nostalgia melancholy sorrow grief mourning anxiety fear anger rage envy jealousy pride shame guilt regret remorse embarrassment confusion uncertainty doubt skepticism belief spirituality divinity sacredness holiness purity innocence virtue morality ethics conscience honor respect admiration appreciation recognition prestige reputation influence authority wealth prosperity abundance scarcity poverty luxury comfort security safety stability balance equilibrium rhythm melody silence stillness emptiness fullness wholeness completeness perfection excellence optimism altruism privacy intimacy legitimacy nature culture adventure closure fulfillment enjoyment contentment belongingness togetherness kindnesses solace reverie epiphany catharsis serendipity magnitude longitude latitude altitude attitude aptitude multitude plenitude rectitude servitude similitude turpitude vicissitude worship science absence presence confidence evidence residence intelligence negligence diligence excellence reverence coherence perseverance temperance tolerance ignorance arrogance elegance significance relevance maintenance sustenance acquaintance annoyance avoidance deliverance disturbance inheritance insurance resemblance utterance vigilance violence sentence childhood neighborhood brotherhood sisterhood motherhood fatherhood adulthood parenthood priesthood knighthood widowhood bachelorhood orphanhood falsehood likelihood membership leadership partnership relationship ownership craftsmanship scholarship hardship citizenship championship sponsorship mentorship authorship readership fellowship companionship guardianship effectiveness sensitivity velocity simplicity authenticity electricity publicity toxicity curiosity generosity animosity atrocity brevity complexity diversity equality familiarity formality functionality generality hospitality humanity immunity individuality infinity ingenuity intensity longevity maturity mortality necessity neutrality normality originality personality popularity productivity rationality reality relativity reliability responsibility rigidity salinity severity similarity sincerity solidity spontaneity stupidity superiority sustainability tenacity uniformity universality validity vanity variety versatility visibility vitality vulnerability kingdom boredom stardom fandom martyrdom serfdom chiefdom dukedom earldom popedom realism optimism pessimism heroism patriotism criticism tourism alcoholism capitalism socialism liberalism conservatism feminism racism sexism ageism ableism nationalism regionalism globalism localism centralism formalism legalism naturalism humanism vegetarianism veganism atheism theism monotheism polytheism buddhism hinduism sikhism jainism taoism stoicism cynicism romanticism classicism modernism surrealism accuracy delicacy intimacy diplomacy fallacy conspiracy piracy literacy numeracy advocacy candidacy supremacy adequacy inaccuracy illiteracy movement agreement development government environment achievement excitement amazement amusement improvement arrangement management engagement encouragement establishment punishment nourishment accomplishment astonishment bewilderment embarrassment entertainment equipment investment commitment assignment attachment detachment replacement importance distance resistance existence persistence insistence consistence dependence independence attendance appearance performance acceptance allowance difference preference reference occurrence melancholia saudade hygge wanderlust fernweh schadenfreude zeitgeist weltschmerz ennui malaise lethargy torpor stupor rapture ecstasy elation exuberance jubilation lamentation desolation isolation alienation emancipation vindication contemplation meditation reflection introspection cognition consciousness wakefulness sleepiness drowsiness alertness attentiveness thoughtfulness carelessness recklessness fearlessness hopelessness helplessness restlessness breathlessness weightlessness timelessness endlessness boundlessness formlessness shapelessness namelessness tenderness democracy affection radiance nobility mysticism quietude township kinship sainthood beatitude celebration emotion judgment enchantment brilliance adolescence tranquillity fragility eternity priority christendom officialdom judaism hedonism nihilism communism rationalism aristocracy bureaucracy celibacy efficacy stable unstable notion seldom egoism calm warmth content quiet gentle sacred delicious beautiful helpful growing thriving booming handwritten happy sad angry tired hungry thirsty awake asleep aware careful certain clear close cold warm hot cool dry wet soft rough smooth sharp bright dark heavy light heavy wonderful amazing lovely pretty ugly funny serious silly brave shy bold proud humble polite rude kind cruel friendly lonely busy lazy early late young ancient modern fresh stale clean dirty neat messy safe dangerous careful expanding rising falling shining glowing flowing evolving developing improving declining").split(" "));
     const cred=/^(password|passwd|pwd|api|access)/.test(kwd.toLowerCase())||kwd.toLowerCase().includes("key");
     const copula=["is","was"].includes(sep.trim().toLowerCase());
     const abstr=this.abstractish(core);
     if(copula&&!cred&&/^[a-z]+(?:-[a-z]+)*$/.test(core)&&this.predicateish(core,prose)){if(nxt){const nc=nxt.replace(/^[.,;:!?\"\')\]]+|[.,;:!?\"\')\]]+$/g,"").toLowerCase();if(/\d/.test(nxt)||(nc.length>=4&&/^[a-z]+$/.test(nc)&&!prose.has(nc)&&!this.predicateish(nc,prose)))return kwd+" "+sep.trim()+" "+val+" [redacted]";}return m;}
const absNoun=w=>{w=w.replace(/[-_]+/g,"");const cands=[w];if(w.endsWith("ies"))cands.push(w.slice(0,-3)+"y");if(w.endsWith("ves")){cands.push(w.slice(0,-3)+"f");cands.push(w.slice(0,-3)+"fe");}if(w.endsWith("es"))cands.push(w.slice(0,-2));if(w.endsWith("s"))cands.push(w.slice(0,-1));return ["butterfly","knives","wives","shelves","babies","parties","potatoes","tomatoes","children","men","women","people","feet","teeth","mice","geese","oxen","leaves","lives","halves","loaves","thieves","calves","selves","credit","whole","feather","ocean","moon","star","river","mountain","forest","flower","tree","leaf","stone","diamond","pearl","ruby","emerald","marble","silk","copper","iron","glass","paper","book","song","story","shadow","ghost","angel","demon","dragon","wolf","bear","horse","cat","dog","bird","fish","snake","spider","bee","ant","deer","sheep","cow","pig","lion","tiger","elephant","giraffe","zebra","penguin","dolphin","whale","shark","octopus","turtle","frog","rabbit","mouse","monkey","panda","koala","kangaroo","monument","moment","cement","element","supplement","testament","sacrament","vestment","casement","tenement","filament","ligament","sediment","rudiment","condiment","city","university","community","appliance","ambulance","organism","mechanism","prism","handbook","notebook","textbook","jewel","ruby","emerald","porcelain","satin","honey","milk","smoke","flame","wind","elephant","giraffe","penguin","dolphin","whale","shark","turtle","frog","rabbit","mouse","panda","gift","door","photo","cuddle","sleep","insta","dream","heart","soul","garden","star","earth","sky","river","mountain","forest","diamond","pearl","crystal","velvet","silk","gold","silver","basement","pavement","apartment","department","compartment","fragment","segment","pigment","garment","ornament","document","instrument","equipment","parliament","complement"].some(x=>cands.includes(x))?false:["forever","sorrow","grief","nostalgia","melancholy","ecstasy","rapture","longing","yearning","envy","jealousy","pride","shame","guilt","anger","rage","fear","anxiety","society","variety","sobriety","wisdom","freedom","boredom","kingdom","martyrdom","stardom","fandom","serfdom","chiefdom","dukedom","earldom","popedom","heroism","patriotism","criticism","tourism","alcoholism","capitalism","socialism","liberalism","conservatism","feminism","racism","sexism","ageism","ableism","nationalism","regionalism","globalism","localism","centralism","formalism","legalism","naturalism","humanism","vegetarianism","veganism","atheism","theism","stoicism","cynicism","romanticism","classicism","modernism","postmodernism","surrealism","dadaism","cubism","futurism","expressionism","impressionism","minimalism","maximalism","realism","idealism","materialism","spiritualism","mysticism","occultism","paganism","animism","pantheism","deism","agnosticism","nihilism","existentialism","absurdism","determinism","fatalism","optimism","pessimism","altruism","egoism","egotism","narcissism","masochism","sadism","voyeurism","exhibitionism","fetishism","enlightenment","contentment","fulfillment","wonderment","amazement","astonishment","bewilderment","enchantment","empowerment","embodiment","entitlement","resentment","disappointment","embarrassment","encouragement","discouragement","magnificence","malevolence","omnipotence","omniscience","omnipresence","immanence","impermanence","quintessence","serenity","harmony","compassion","empathy","resilience","dignity","integrity","tranquility","belonging","purpose","meaning","wonder","awe","delight","euphoria","bliss","mindfulness","awareness","solitude","fortitude","devotion","reverence","humility","modesty","generosity","charity","benevolence","tolerance","acceptance","forgiveness","reconciliation","unity","solidarity","love","gratitude","joy","peace","hope","trust","faith","grace","mercy","solace","reverie","epiphany","catharsis","serendipity","ambience","charisma","synergy","momentum","essence","knowledge","power","beauty","truth","justice","courage","honesty","loyalty","soul","spirit","dream","memory","desire","fate","destiny","fortune","luck","strength","consistency","history","mystery","energy","melody","rhythm","nature","culture","adventure","closure","glory","victory"].some(x=>cands.includes(x))||cands.some(c=>/(ness|ship|hood|ment|ity|tion|sion|ance|ence|dom|ism|acy|tude)$/.test(c)&&this.abstractish(c));};
     if(["butterfly","knives","wives","shelves","babies","parties","potatoes","tomatoes","children","men","women","people","feet","teeth","mice","geese","oxen","leaves","lives","halves","loaves","thieves","calves","selves","credit","whole","feather","ocean","moon","star","river","mountain","forest","flower","tree","leaf","stone","diamond","pearl","ruby","emerald","marble","silk","copper","iron","glass","paper","book","song","story","shadow","ghost","angel","demon","dragon","wolf","bear","horse","cat","dog","bird","fish","snake","spider","bee","ant","deer","sheep","cow","pig","lion","tiger","elephant","giraffe","zebra","penguin","dolphin","whale","shark","octopus","turtle","frog","rabbit","mouse","monkey","panda","koala","kangaroo","monument","moment","cement","element","supplement","testament","sacrament","vestment","casement","tenement","filament","ligament","sediment","rudiment","condiment","city","university","community","appliance","ambulance","organism","mechanism","prism","handbook","notebook","textbook","jewel","porcelain","satin","honey","milk","smoke","flame","wind","gift","door","photo","cuddle","sleep","insta","dream","heart","soul","garden","earth","sky","crystal","velvet","gold","silver","basement","pavement","apartment","department","compartment","fragment","segment","pigment","garment","ornament","document","instrument","equipment","parliament","complement"].includes(core)&&/[\u25cb-\u25ef\u25f4-\u25f7\u29be\u29bf\u2b24\u26aa-\u26ac\u2295-\u229d\u29b5-\u29c3\u{1f534}\u{1f535}\u{1f7e0}-\u{1f7e4}\u25ce\u25c9\u2b55\u{1f518}\u23fa\u274d\u2686-\u2689\u25cc\u2022\u00b7\u2027\u2219\u{1f1e6}-\u{1f1ff}]/u.test(sep))return m;
     if(cred&&absNoun(core)&&/[\u25cb-\u25ef\u25f4-\u25f7\u29be\u29bf\u2b24\u26aa-\u26ac\u2295-\u229d\u29b5-\u29c3\u{1f534}\u{1f535}\u{1f7e0}-\u{1f7e4}\u25ce\u25c9\u2b55\u{1f518}\u23fa\u274d\u2686-\u2689\u25cc\u2022\u00b7\u2027\u2219\u{1f1e6}-\u{1f1ff}]/u.test(sep))return "[redacted]"+(nxt?(/\d/.test(nxt)?" [redacted]":" "+nxt):"");
     if((!nxt||!absNoun(nxt.replace(/^[.,;:!?\"\')\]]+|[.,;:!?\"\')\]]+$/g,"").toLowerCase()))&&(this.predicateish(core,prose)||prose.has(core.replace(/ies$/,"y"))||prose.has(core.replace(/e?s$/,""))||["butterfly","knives","wives","shelves","babies","parties","potatoes","tomatoes","children","men","women","people","feet","teeth","mice","geese","oxen","leaves","lives","halves","loaves","thieves","calves","selves","credit","whole","feather","ocean","moon","star","river","mountain","forest","flower","tree","leaf","stone","diamond","pearl","ruby","emerald","marble","silk","copper","iron","glass","paper","book","song","story","shadow","ghost","angel","demon","dragon","wolf","bear","horse","cat","dog","bird","fish","snake","spider","bee","ant","deer","sheep","cow","pig","lion","tiger","elephant","giraffe","zebra","penguin","dolphin","whale","shark","octopus","turtle","frog","rabbit","mouse","monkey","panda","koala","kangaroo","gift","door","photo","dream","heart","soul","garden","earth","sky","crystal","velvet","gold","silver","basement","pavement","apartment","department","compartment","fragment","segment","pigment","garment","ornament","document","instrument","equipment","parliament","complement"].some(x=>[core,core.replace(/ies$/,"y"),core.replace(/ves$/,"f"),core.replace(/ves$/,"fe"),core.replace(/e?s$/,"")].includes(x)))&&/[\u25cb-\u25ef\u25f4-\u25f7\u29be\u29bf\u2b24\u26aa-\u26ac\u2295-\u229d\u29b5-\u29c3\u{1f534}\u{1f535}\u{1f7e0}-\u{1f7e4}\u25ce\u25c9\u2b55\u{1f518}\u23fa\u274d\u2686-\u2689\u25cc\u2022\u00b7\u2027\u2219\u{1f1e6}-\u{1f1ff}]/u.test(sep))return m;
     if(["access","secret","api"].includes(kwd.toLowerCase())&&["token","key"].includes(core)&&nxt&&(["basement","pavement","apartment","department","compartment","fragment","segment","pigment","garment","ornament","document","instrument","equipment","parliament","complement"].includes(nxt.replace(/^[.,;:!?\"\')\]]+|[.,;:!?\"\')\]]+$/g,"").toLowerCase())||prose.has(nxt.replace(/^[.,;:!?\"')\]]+|[.,;:!?\"')\]]+$/g,"").toLowerCase())||this.abstractish(nxt.toLowerCase()))&&!absNoun(nxt.replace(/^[.,;:!?\"\')\]]+|[.,;:!?\"\')\]]+$/g,"").toLowerCase()))return m;
     if(/^[a-z]+$/.test(core)&&prose.has(core)){
      if(abstract.has(core)&&(cred||[":","=","-","equals","->"].includes(sep.trim())))
       return "[redacted]"+(nxt?(/\d/.test(nxt)?" [redacted]":" "+nxt):"");
      if(noun.has(core)&&cred&&!/^(?:[\u25cb-\u25ef\u25f4-\u25f7\u29be\u29bf\u2b24\u26aa-\u26ac\u2295-\u229d\u29b5-\u29c3\u{1f534}\u{1f535}\u{1f7e0}-\u{1f7e4}\u25ce\u25c9\u2b55\u{1f518}\u23fa\u274d\u2686-\u2689\u25cc\u2022\u00b7\u2027\u2219]|[\u{1f1e6}-\u{1f1ff}])+$/u.test(sep.trim()))
       return "[redacted]"+(nxt?(/\d/.test(nxt)?" [redacted]":" "+nxt):"");
      return nxt&&(/\d/.test(nxt)||absNoun(nxt.replace(/^[.,;:!?\"\')\]]+|[.,;:!?\"\')\]]+$/g,"").toLowerCase()))?"[redacted]":m;}
     if(/[\u25cb-\u25ef\u25f4-\u25f7\u29be\u29bf\u2b24\u26aa-\u26ac\u2295-\u229d\u29b5-\u29c3\u{1f534}\u{1f535}\u{1f7e0}-\u{1f7e4}\u25ce\u25c9\u2b55\u{1f518}\u23fa\u274d\u2686-\u2689\u25cc\u2022\u00b7\u2027\u2219\u{1f1e6}-\u{1f1ff}]/u.test(val)){
      const segs=val.split(/(?:[\u25cb-\u25ef\u25f4-\u25f7\u29be\u29bf\u2b24\u26aa-\u26ac\u2295-\u229d\u29b5-\u29c3\u{1f534}\u{1f535}\u{1f7e0}-\u{1f7e4}\u25ce\u25c9\u2b55\u{1f518}\u23fa\u274d\u2686-\u2689\u25cc\u2022\u00b7\u2027\u2219]|[\u{1f1e6}-\u{1f1ff}])+/u).filter(Boolean).map(x=>x.toLowerCase());
      if(["apikey","accesstoken","secretkey","access","secret","api","password","token"].includes(kwd.toLowerCase())&&segs.length>1&&segs.slice(1).some(x=>{const y=x.replace(/[.,;:]$/,"");return absNoun(y)||!(["butterfly","knives","wives","shelves","babies","parties","potatoes","tomatoes","children","men","women","people","feet","teeth","mice","geese","oxen","leaves","lives","halves","loaves","thieves","calves","selves","credit","whole","feather","ocean","moon","star","river","mountain","forest","flower","tree","leaf","stone","diamond","pearl","ruby","emerald","marble","silk","copper","iron","glass","paper","book","song","story","shadow","ghost","angel","demon","dragon","wolf","bear","horse","cat","dog","bird","fish","snake","spider","bee","ant","deer","sheep","cow","pig","lion","tiger","elephant","giraffe","zebra","penguin","dolphin","whale","shark","octopus","turtle","frog","rabbit","mouse","monkey","panda","koala","kangaroo","monument","moment","cement","element","supplement","testament","sacrament","vestment","casement","tenement","filament","ligament","sediment","rudiment","condiment","city","university","community","appliance","ambulance","organism","mechanism","prism","handbook","notebook","textbook","jewel","ruby","emerald","porcelain","satin","honey","milk","smoke","flame","wind","elephant","giraffe","penguin","dolphin","whale","shark","turtle","frog","rabbit","mouse","panda","gift","door","photo","cuddle","sleep","insta","dream","heart","soul","garden","star","earth","sky","river","mountain","forest","diamond","pearl","crystal","velvet","silk","gold","silver"].some(x=>[y,y.replace(/ies$/,"y"),y.replace(/ves$/,"f"),y.replace(/ves$/,"fe"),y.replace(/e?s$/,"")].includes(x))||prose.has(y)||prose.has(y.replace(/ies$/,"y"))||prose.has(y.replace(/e?s$/,""))||this.abstractish(y)||this.predicateish(y,prose));}))return "[redacted]"+(nxt?(/\d/.test(nxt)?" [redacted]":" "+nxt):"");
     if(segs.length>1&&["token","key"].includes(segs[0])&&["access","secret","api"].includes(kwd.toLowerCase())&&absNoun(segs[1].replace(/[.,;:]$/,"")))return "[redacted]"+(nxt?(/\d/.test(nxt)?" [redacted]":" "+nxt):"");
     if(segs.length&&prose.has(segs[0])&&segs.every(x=>{const y=x.replace(/[.,;:]$/,"");return /^[a-z]+$/.test(y)&&(["butterfly","knives","wives","shelves","babies","parties","potatoes","tomatoes","children","men","women","people","feet","teeth","mice","geese","oxen","leaves","lives","halves","loaves","thieves","calves","selves","credit","whole","feather","ocean","moon","star","river","mountain","forest","flower","tree","leaf","stone","diamond","pearl","ruby","emerald","marble","silk","copper","iron","glass","paper","book","song","story","shadow","ghost","angel","demon","dragon","wolf","bear","horse","cat","dog","bird","fish","snake","spider","bee","ant","deer","sheep","cow","pig","lion","tiger","elephant","giraffe","zebra","penguin","dolphin","whale","shark","octopus","turtle","frog","rabbit","mouse","monkey","panda","koala","kangaroo","monument","moment","cement","element","supplement","testament","sacrament","vestment","casement","tenement","filament","ligament","sediment","rudiment","condiment","city","university","community","appliance","ambulance","organism","mechanism","prism","handbook","notebook","textbook","jewel","porcelain","satin","honey","milk","smoke","flame","wind","gift","door","photo","cuddle","sleep","insta","dream","heart","soul","garden","earth","sky","crystal","velvet","gold","silver","basement","pavement","apartment","department","compartment","fragment","segment","pigment","garment","ornament","document","instrument","equipment","parliament","complement"].some(x=>[y,y.replace(/ies$/,"y"),y.replace(/ves$/,"f"),y.replace(/ves$/,"fe"),y.replace(/e?s$/,"")].includes(x))||prose.has(y)||prose.has(y.replace(/ies$/,"y"))||prose.has(y.replace(/e?s$/,""))||this.predicateish(y,prose));}))return m;
      if(segs.length>1&&["token","key"].includes(segs[0])&&segs.slice(1).every(x=>{const y=x.replace(/[.,;:]$/,"");return /^[a-z]+$/.test(y)&&(prose.has(y)||prose.has(y.replace(/ies$/,"y"))||prose.has(y.replace(/e?s$/,""))||this.predicateish(y,prose));}))return m;}
     return "[redacted]"+(nxt?(/\d/.test(nxt)?" [redacted]":" "+nxt):"");})
   .replace(/(?<![A-Za-z0-9_])(?:api|access|key)(?:\s+(?:is|was|equals)\s+|\s*[:=]+\s*|\s*->\s*|\s*-\s*)(?=[A-Za-z0-9_\-]*\d)[A-Za-z0-9_\-]{6,}/gi,"[redacted]")
   .replace(/(?<![A-Za-z0-9_])(?:api|access|key)\s*-\s*(?=[A-Za-z0-9_\-]*\d)[A-Za-z0-9_\-]{6,}/gi,"[redacted]")
   .replace(/(?<![A-Za-z0-9_])keys?\s*(?:[:=]+|->|-)\s*(?=[A-Za-z0-9_\-]*\d)[A-Za-z0-9_\-]{6,}/gi,"[redacted]")
   .replace(/(?<![A-Za-z0-9_])(p[a\u00e0-\u00e5]ssw[o\u00f2-\u00f6]rds?|pwd|s[e\u00e8-\u00eb]cr[e\u00e8-\u00eb]t|[a\u00e0-\u00e5]p[i\u00ec-\u00ef][\s_.\-/+:]*k[e\u00e8-\u00eb]ys?|t[o\u00f2-\u00f6]k[e\u00e8-\u00eb]ns?)[\s_0]+(?=[A-Za-z0-9_\-]*\d)[A-Za-z0-9_\-]{6,}/gi,"[redacted]")
   .replace(/(?:sk|ghp|gho|hf|npm|xai|glpat|whsec|shpat|gsk)(?:\s*-\s*|&[A-Za-z]+;?\s*|[\u{1f1e6}-\u{1f1ff}]+)[A-Za-z0-9_\-]{6,}/giu,"[redacted]")
   .replace(/(?:s[k\u1e31]|ghp|gho|github_pat|xox[baprs]|hf|glpat|npm|whsec|shpat|xai|gsk|dckr_pat)[-_][A-Za-z0-9_\-]{6,}/gi,"[redacted]")
   .replace(/\bsk-\s+[A-Za-z0-9_\-]{8,}\b/g,"[redacted]")
   .replace(/(?:ASIA[0-9A-Z]{16}|SG\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}|ya29\.[A-Za-z0-9_\-]{10,})/g,"[redacted]")
   .replace(/(?<![0-9A-Za-z])(?:[0-9][ \-\.]?){12,18}[0-9](?![0-9A-Za-z])/g,m=>m.replace(/\D/g,"").length>=13?"[redacted]":m)
   .replace(/AKIA[0-9A-Z]{16}/g,"[redacted]")
   .replace(/\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{4,}\b/g,"[redacted]")
   .replace(/(?<![A-Za-z0-9_\-])[A-Za-z0-9_\-]{28,}(?![A-Za-z0-9_\-])/g,m=>(/\d/.test(m)&&/[A-Za-z]/.test(m))||
     (m.length>=36&&/[A-Z]/.test(m)&&/[a-z]/.test(m))?"[redacted]":m)
   .trim();return [...u].slice(0,240).join("");},
 scenes(){if(this.recording&&this.recScenes)return this.recScenes;
  const raw=($("motion-scenes").value||"Devon").split("\n");
  this.truncated=raw.filter(s=>s.trim().length>240).length;
  const all=raw.map(s=>this.clean(s)).filter(Boolean);
  this.dropped=Math.max(0,all.length-24);
  const lines=all.slice(0,24);
  return (lines.length?lines:["Devon"]).map((text,i)=>({text,dur:2.5,
   start:i*2.5,end:(i+1)*2.5,shot:SHOTS[i%SHOTS.length]}));},
 style(){return STYLES.find(s=>s.id===$("motion-style").value)||STYLES[9];},
 variantId(){if(this.recording&&this.recVariant)return this.recVariant;
  const v=$("motion-variant");return (v&&VARIANTS[v.value])?v.value:"wide";},
 variant(){return VARIANTS[this.variantId()];},
 applyVariant(){const cv=$("motion-canvas"),v=this.variant();if(!cv||this.recording)return;
  if(cv.width!==v.w||cv.height!==v.h){cv.width=v.w;cv.height=v.h;}
  cv.style.aspectRatio=v.w+"/"+v.h;
  cv.setAttribute("aria-label","Motion video preview "+v.w+"x"+v.h);},
 dispW(t){let w=0;for(const c of t){const cp=c.codePointAt(0);
   if(/\p{M}/u.test(c)||cp===0x200d||cp===0xfe0f)w+=0;
   else if((cp>=0x1100&&cp<=0x115f)||(cp>=0x2e80&&cp<=0x303e)||
    (cp>=0x3041&&cp<=0x33ff)||(cp>=0x3400&&cp<=0x4dbf)||(cp>=0x4e00&&cp<=0x9fff)||
    (cp>=0xa000&&cp<=0xa4cf)||(cp>=0xac00&&cp<=0xd7a3)||(cp>=0xf900&&cp<=0xfaff)||
    (cp>=0xfe30&&cp<=0xfe6f)||(cp>=0xff00&&cp<=0xff60)||(cp>=0xffe0&&cp<=0xffe6)||
    (cp>=0x1f300&&cp<=0x1faff)||cp>=0x20000||cp===0x2b1b||cp===0x231b||
    cp===0x2b50||cp===0x2b55||(cp>=0x2600&&cp<=0x27bf)||(cp>=0x23e9&&cp<=0x23fa)||(cp>=0x2b00&&cp<=0x2bff))w+=2;
   else w+=1;}return w;},
 graphemes(t){try{return [...new Intl.Segmenter(undefined,{granularity:"grapheme"}).segment(t)].map(x=>x.segment);}
  catch(e){return [...t];}},
 wrapCaption(text,chars){const lines=[];let cur=[];
  const curW=()=>cur.reduce((a,t)=>a+this.dispW(t.text),0)+Math.max(0,cur.length-1);
  text.split(/\s+/).filter(Boolean).forEach((word,wi)=>{
   let w=word;
   while(this.dispW(w)>chars){if(cur.length){lines.push(cur);cur=[];}
    let frag="",acc=0;const gs=this.graphemes(w);
    while(gs.length&&acc+this.dispW(gs[0])<=chars){acc+=this.dispW(gs[0]);frag+=gs.shift();}
    if(!frag)frag=gs.shift();
    lines.push([{text:frag,wi}]);w=gs.join("");}
   if(w){if(cur.length&&curW()+1+this.dispW(w)>chars){lines.push(cur);cur=[{text:w,wi}];}
    else cur.push({text:w,wi});}});
  if(cur.length)lines.push(cur);
  return lines.length?lines:[[{text:"",wi:0}]];},
 duration(){return this.scenes().length*2.5;},
 timeline(){const sc=this.scenes(),st=this.style();
  return {style:st.id,variant:this.variantId(),
   canvas:{w:this.variant().w,h:this.variant().h},
   fps:30,bpm:+$("motion-bpm").value||96,
   duration:this.duration(),scenes:sc,caption:this.lastCaption||null,
   dropped_scenes:this.dropped||0,truncated_scenes:this.truncated||0,
   shot_list:sc.map((s,i)=>({scene:i+1,shot:s.shot,camera:CAM[s.shot],at:s.start})),
   export:{browser:"webm-canvas-captureStream-MediaRecorder",
    honest:"no server MP4 renderer"}};},
 srt(){const f=s=>{const ms=Math.round(s*1000);
   const p=(n,l)=>String(n).padStart(l,"0");
   return p(ms/36e5|0,2)+":"+p(ms/6e4%60|0,2)+":"+p(ms/1e3%60,2)+","+p(ms%1000,3);};
  return this.scenes().map((s,i)=>(i+1)+"\n"+f(s.start)+" --> "+f(s.end)+"\n"+s.text).join("\n\n")+"\n";},
 renderAt(t){t=Number.isFinite(t)?Math.max(0,Math.min(this.duration(),t)):0;
  /* pure frame-at-time: same t, same frame (scrub/export) */
  const cv=$("motion-canvas");if(!cv)return;this.applyVariant();
  const g=cv.getContext("2d");const vr=this.variant();
  const W=cv.width,H=cv.height,st=this.style(),sc=this.scenes();
  const cur=sc.find(s=>t>=s.start&&t<s.end)||sc[sc.length-1];
  const local=Math.min(1,Math.max(0,(t-cur.start)/cur.dur));
  const grad=g.createLinearGradient(0,0,W,H);
  grad.addColorStop(0,st.palette[0]);grad.addColorStop(1,st.palette[1]);
  g.fillStyle=grad;g.fillRect(0,0,W,H);
  const dark=st.palette[0].startsWith("#0")||st.palette[0].startsWith("#1");
  const sx=Math.round(vr.safe.side*W),sy=Math.round(vr.safe.top*H),sw=W-2*sx,
   sh=H-sy-Math.round(vr.safe.bottom*H);
  /* decorative circles: clipped inside the safe rect, radius bounded,
     centres clamped so no circle paints over platform chrome */
  g.save();g.beginPath();g.rect(sx,sy,sw,sh);g.clip();
  for(let i=0;i<7;i++){const ph=reduced()?0:Math.sin(t*1.3+i*1.7);
   const rad=Math.max(12,Math.min(64,44+26*Math.sin(i*2.1+t*(reduced()?0:.7)),
     sw/8,sh/8));
   const ccx=Math.max(sx+rad,Math.min(sx+sw-rad,W*(.12+i*.13)+ph*18));
   const ccy=Math.max(sy+rad,Math.min(sy+sh-rad,H*(.24+(i%3)*.2)+Math.cos(t+i)*12));
   g.beginPath();g.fillStyle=st.palette[i%3]+"55";
   g.arc(ccx,ccy,rad,0,7);g.fill();}
  g.restore();
  /* Devon orb: spring entrance + breathing, camera push-in scale */
  const enter=reduced()?1:springVal(local*1.4);
  const zoom=cur.shot==="wide"?1+local*.14:cur.shot==="closeup"?1.22:1.05;
  const cx=W/2,cy=sy+sh*.38,r=Math.min(W,H)*.16*enter*zoom;
  const og=g.createRadialGradient(cx-r*.3,cy-r*.3,r*.1,cx,cy,r);
  og.addColorStop(0,"#ffffff");og.addColorStop(.45,st.palette[2]);
  og.addColorStop(1,st.palette[1]);g.fillStyle=og;
  g.beginPath();g.arc(cx,cy+(reduced()?0:Math.sin(t*1.6)*7),Math.max(1,r),0,7);g.fill();
  g.fillStyle=dark?"#fff":"#2e1065";g.textAlign="center";
  g.font="700 "+Math.round(Math.min(W,H)*.045)+"px system-ui";
  g.fillText("Devon",cx,cy+Math.round(Math.min(W,H)*.016));
  /* safe-zone guide: captions must live inside this rect */
  g.save();g.setLineDash([14,10]);g.lineWidth=3;
  g.strokeStyle=dark?"rgba(255,255,255,.55)":"rgba(91,33,182,.55)";
  g.strokeRect(sx,sy,sw,sh);g.restore();
  /* kinetic caption: wrapped lines inside the safe zone, active word
     highlighted; overflow is flagged, never silently truncated */
  g.save();g.beginPath();g.rect(sx,sy,sw,sh);g.clip();
  const words=cur.text.split(/\s+/).filter(Boolean),
   step=cur.dur/Math.max(1,words.length);
  const active=Math.min(words.length-1,Math.floor((t-cur.start)/step));
  const capLines=this.wrapCaption(cur.text,vr.chars);
  const planFont=Math.max(18,Math.floor(sw/(vr.chars*.68)));
  let capFont=planFont;
  const shown=capLines.slice(0,vr.lines);
  const lineText=l=>l.map(t=>t.text).join(" ");
  g.font="800 "+capFont+"px system-ui";
  const widest=Math.max(1,...shown.map(l=>g.measureText(lineText(l)).width));
  let widthOverflow=false,shrunk=false;
  if(widest>sw){capFont=Math.floor(capFont*sw/widest);shrunk=capFont<planFont;
   if(capFont<26){widthOverflow=true;capFont=26;}
   g.font="800 "+capFont+"px system-ui";
   while(capFont>26&&Math.max(...shown.map(l=>g.measureText(lineText(l)).width))>sw){
    capFont--;shrunk=true;g.font="800 "+capFont+"px system-ui";}
   if(Math.max(...shown.map(l=>g.measureText(lineText(l)).width))>sw)
    widthOverflow=true;}
  this.lastCaption={planFont,capFont,shrunk,widthOverflow,
   widest:Math.round(widest),safeWidth:sw};
  const lineH=Math.round(planFont*1.28),boxY=sy+sh-lineH*vr.lines;
  const rtlText=/[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufeff\u{10d00}-\u{10d8f}\u{1e900}-\u{1e95f}]/u;
  shown.forEach((line0,li)=>{
   const joined=line0.map(t=>t.text).join(" ");
   const rtlCount=[...joined].filter(c=>rtlText.test(c)).length;
   const ltrCount=[...joined].filter(c=>/\p{L}/u.test(c)&&!rtlText.test(c)).length;
   const line=rtlCount>ltrCount?[...line0].reverse():line0;
   g.direction=rtlCount>ltrCount?"rtl":"ltr";
   const widths=line.map(t=>g.measureText(t.text+" ").width);
   let x=cx-widths.reduce((a,b)=>a+b,0)/2;
   const y=boxY+lineH*(li+1)-Math.round(capFont*.28);
   line.forEach((tok,i)=>{
    const pop=reduced()?1:Math.min(1,springVal(Math.max(0,(t-cur.start-tok.wi*step)*3)));
    g.save();g.translate(x+widths[i]/2,y);g.scale(pop,pop);
    g.fillStyle=tok.wi===active?st.palette[2]:(dark?"#fff":"#2e1065");
    g.fillText(tok.text,0,0);g.restore();x+=widths[i];});});
  const over=capLines.length-vr.lines;
  const warns=[];
  if(over>0)warns.push("caption overflow +"+over+" line(s)");
  if(widthOverflow)warns.push("caption too wide for safe zone at 26px floor");
  else if(shrunk)warns.push("caption shrunk "+planFont+"px\u2192"+capFont+"px to fit safe zone");
  if(this.dropped)warns.push(this.dropped+" scene(s) dropped (24 max)");
  if(this.truncated)warns.push(this.truncated+" scene(s) truncated at 240 chars");
  if(warns.length){
   const warn="⚠ "+warns.join(" · ");
   let wf=Math.round(capFont*.5);g.font="700 "+wf+"px system-ui";
   while(g.measureText(warn).width>sw&&wf>10){wf-=2;g.font="700 "+wf+"px system-ui";}
   g.fillStyle="#dc2626";g.fillText(warn,cx,sy+Math.round(Math.min(W,H)*.028)+wf+16);}
  {let ff=Math.round(Math.min(W,H)*.028);
   const foot=cur.shot+" · "+CAM[cur.shot]+" · "+st.label+" · "+
    this.variantId()+" "+W+"×"+H;
   g.font="600 "+ff+"px system-ui";
   while(g.measureText(foot).width>sw&&ff>14){ff-=2;g.font="600 "+ff+"px system-ui";}
   g.fillStyle=dark?"#e2e8f0":"#5b21b6";g.fillText(foot,cx,sy+ff+4);}
  g.restore();
  $("motion-scrub").value=Math.round(1000*t/this.duration());
  $("motion-shots").innerHTML=this.timeline().shot_list.map(s=>
   "<span>"+s.scene+". "+s.shot+" · "+s.camera+"</span>").join("");},
 draw(t){this.t=Number.isFinite(t)?Math.max(0,Math.min(this.duration(),t)):0;
  this.renderAt(this.t);},
 beat(from,to){ /* Tone-style transport: kick/hat/bass/chord via WebAudio */
  const AC=window.AudioContext||window.webkitAudioContext;if(!AC)return;
  this.ctx=this.ctx||new AC();const ac=this.ctx,bpm=+$("motion-bpm").value||96,
   spb=60/bpm,roots=[220,174.61,196,164.81],t0=ac.currentTime+.05;
  const tone=(f,at,dur,gain,type)=>{const o=ac.createOscillator(),
   gn=ac.createGain();o.type=type||"sine";o.frequency.value=f;
   gn.gain.setValueAtTime(gain,t0+at);
   gn.gain.exponentialRampToValueAtTime(.001,t0+at+dur);
   o.connect(gn).connect(ac.destination);o.start(t0+at);o.stop(t0+at+dur);(this.tones=this.tones||[]).push(o);};
  for(let bar=0;bar*4*spb<to-from;bar++){const root=roots[bar%4],b=bar*4*spb;
   [0,3,7].forEach(semi=>tone(root*Math.pow(2,semi/12),b,4*spb,.05,"triangle"));
   for(let beat=0;beat<4;beat++){const bt=b+beat*spb;
    tone(58,bt,.16,.4);tone(6800,bt+spb/2,.04,.05,"square");
    if(beat%2===0)tone(root/2,bt,spb,.22,"triangle");}}},
 play(){if(this.playing){this.pause();return;}
  this.playing=true;$("motion-play").textContent="⏸ Pause";
  const startT=this.t>=this.duration()?0:this.t,wall=performance.now();
  this.beat(startT,this.duration());
  const step=now=>{if(!this.playing)return;
   const t=startT+(now-wall)/1000;
   if(t>=this.duration()){this.draw(this.duration());this.pause();return;}
   this.draw(t);this.raf=requestAnimationFrame(step);};
  this.raf=requestAnimationFrame(step);},
 pause(){this.playing=false;cancelAnimationFrame(this.raf);
  (this.tones||[]).forEach(o=>{try{o.stop()}catch(e){}});this.tones=[];
  $("motion-play").textContent="▶ Play with beat";},
 download(name,blob){const a=document.createElement("a");
  a.href=URL.createObjectURL(blob);a.download=name;a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),4000);},
 async exportWebM(){if(this.recording)return;const cv=$("motion-canvas"),msg=$("motion-msg");
  this.applyVariant();const recVariant=this.variantId();this.recVariant=recVariant;
  this.recScenes=this.scenes();
  if(!cv.captureStream||typeof MediaRecorder==="undefined"){
   msg.textContent="This browser cannot record WebM (no captureStream/MediaRecorder) — SRT/JSON/PNG downloads still work. No server MP4 is faked.";
   return;}
  const gen=(this.recGen=(this.recGen||0)+1);this.recGenActive=gen;
  let stream,rec;const chunks=[];
  try{stream=cv.captureStream(30);
   try{rec=new MediaRecorder(stream,{mimeType:"video/webm"});}
   catch(e){rec=new MediaRecorder(stream);}}
  catch(e){this.recGenActive=0;this.recScenes=null;
   msg.textContent="WebM recording unavailable in this browser — SRT/JSON/PNG still work.";return;}
  rec.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};
  rec.onerror=()=>{if(this.recGenActive!==gen)return;
   this.recGenActive=0;this.recording=false;this.recScenes=null;this.pause();
   msg.textContent="WebM recording failed in this browser — SRT/JSON/PNG still work.";};
  rec.onstop=()=>{if(this.recGenActive!==gen)return;this.recGenActive=0;this.recording=false;this.recScenes=null;this.download("devon-motion-"+recVariant+".webm",
    new Blob(chunks,{type:"video/webm"}));
   msg.textContent="WebM exported from the live canvas recording.";};
  msg.textContent="Recording WebM in your browser…";this.recording=true;
  try{rec.start();}catch(e){this.recGenActive=0;this.recording=false;this.recScenes=null;
   msg.textContent="WebM recording could not start in this browser — SRT/JSON/PNG still work.";return;}
  if(this.playing)this.pause();this.draw(0);this.play();
  setTimeout(()=>{if(this.recGenActive!==gen)return;this.pause();
   try{rec.stop();}catch(e){this.recGenActive=0;this.recording=false;this.recScenes=null;this.pause();msg.textContent="WebM recording failed to finish — SRT/JSON/PNG still work.";}},
   this.duration()*1000+250);}
};
window.DevonMotion={ease:EASE,spring:springVal,reduced,staggerIn,tiltDoor,
 studio,homeMotion,renderAt:t=>studio.renderAt(t)};
function initStudio(){const sel=$("motion-style");if(!sel||sel.options.length)return;
 STYLES.forEach(s=>{const o=document.createElement("option");
  o.value=s.id;o.textContent=s.label;sel.appendChild(o);});
 sel.value="aurora-glass";
 ["motion-scenes","motion-style","motion-bpm","motion-variant"].forEach(id=>
  $(id).addEventListener("input",()=>studio.draw(studio.t)));
 $("motion-scrub").addEventListener("input",e=>
  studio.draw(studio.duration()*e.target.value/1000));
 $("motion-play").onclick=()=>studio.play();
 $("motion-export").onclick=()=>studio.exportWebM();
 $("motion-srt").onclick=()=>studio.download("devon-captions.srt",
   new Blob([studio.srt()],{type:"text/plain"}));
 $("motion-json").onclick=()=>studio.download("devon-timeline.json",
   new Blob([JSON.stringify(studio.timeline(),null,2)],{type:"application/json"}));
 $("motion-png").onclick=()=>{studio.applyVariant();studio.draw(studio.t);
   $("motion-canvas").toBlob(b=>
   studio.download("devon-frame-"+studio.variantId()+".png",b));};
 $("motion-toggle").onclick=()=>{motionOff=!motionOff;
  try{localStorage.setItem("devon-motion",motionOff?"off":"on")}catch(e){}
  applyMotion();studio.draw(studio.t);};
 applyMotion();studio.draw(1.2);}
if(document.readyState==="loading")
 document.addEventListener("DOMContentLoaded",initStudio);else initStudio();
})();
"""

import json as _json
MOTION_JS = MOTION_JS.replace("__STYLES__", _json.dumps(STYLES))
