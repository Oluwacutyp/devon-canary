"""Merlin-challenge1: ambiguity-as-question + cold-start honesty.

Generic mechanisms, no phrase lexicon:
- anchor_zone(): a descriptive place phrase resolves through a known
  city anchor plus a home qualifier. Qualifiers are derived from the
  qualified-place registry itself (``kabul afghanistan`` teaches that
  afghanistan is a home qualifier for kabul), so deleting a phrase
  table does not lose the places it enumerated.
- ambiguity_question(): when the only anchor in a phrase is ambiguous,
  ask which candidate instead of guessing or refusing.
- local_time_tail(): "what time is it <vocative tail>" with no place
  preposition is a local-time ask, not a place lookup.
- cold_start_status(): health/greeting honesty — a fresh boot with no
  brain and no known timezone must say so, never fake warm/online.
"""
import re
import time
import unicodedata

VERSION = "honesty-v62"  # merlin-challenge65: _MULTI18 deleted (_CORE17 absent)  # merlin-challenge64: _CORE18/_MULTI19 deleted  # merlin-challenge63: _CORE19/_MULTI20 deleted  # merlin-challenge62: _CORE20/_MULTI21 deleted  # merlin-challenge61: _CORE21/_MULTI22 deleted  # merlin-challenge60: _CORE22/_MULTI23 deleted  # merlin-challenge59: _CORE23/_MULTI24 deleted  # merlin-challenge58: _CORE24/_MULTI25 deleted  # merlin-challenge57: _CORE25/_MULTI26 deleted  # merlin-challenge56: _CORE26/_MULTI27 deleted  # merlin-challenge55: _CORE27/_MULTI28 deleted  # merlin-challenge54: _CORE28/_MULTI29 deleted  # merlin-challenge53: _CORE29/_MULTI30 deleted  # merlin-challenge52: _CORE30/_MULTI31 deleted  # merlin-challenge51: _CORE31/_MULTI32 deleted  # merlin-challenge50: _CORE32/_MULTI33 deleted  # merlin-challenge49: _CORE33/_MULTI34 deleted  # merlin-challenge48: _CORE34/_MULTI35 deleted  # merlin-challenge47: _CORE35/_MULTI36 deleted  # merlin-challenge46: _CORE36/_MULTI37 deleted  # merlin-challenge45: _CORE37/_MULTI38 deleted  # merlin-challenge44: _CORE38/_MULTI39 deleted  # merlin-challenge43: _CORE39/_MULTI40 deleted  # merlin-challenge42: _CORE40/_MULTI41 deleted  # merlin-challenge41: _CORE41/_MULTI42 deleted  # merlin-challenge40: _CORE42/_MULTI43 deleted  # merlin-challenge39: _CORE43/_MULTI44 deleted  # merlin-challenge38: _CORE44/_MULTI45 deleted  # merlin-challenge37: _CORE45/_MULTI46 deleted  # merlin-challenge36: _CORE46/_MULTI47 deleted  # merlin-challenge35: _CORE47/_MULTI48 deleted  # merlin-challenge34: _CORE48/_MULTI49 deleted  # merlin-challenge33: _CORE49/_MULTI50 deleted  # merlin-challenge32: _CORE50/_MULTI51 deleted  # merlin-challenge31: _CORE51/_MULTI52 deleted  # merlin-challenge30: _CORE52/_MULTI53 deleted  # merlin-challenge29: _CORE53/_MULTI54 deleted  # merlin-challenge28: _CORE54/_MULTI55 deleted  # merlin-challenge27: _CORE55/_MULTI56 deleted  # merlin-challenge26: _CORE56/_MULTI57 deleted  # merlin-challenge25: _CORE57/_MULTI58 deleted  # merlin-challenge24: _CORE58/_MULTI59 deleted  # merlin-challenge23: mouth/peninsula/bank/hills/gorge boundaries, _CORE59/_MULTI60 deleted  # merlin-challenge22: _CORE60/_MULTI61 covered as-is, 221/221 parity  # merlin-challenge21: upland/floodplain boundaries + city/town descriptor scenery, _CORE61/_MULTI62 deleted, 243/243 parity  # merlin-challenge20: foothills boundary, _CORE62/_MULTI63 deleted, 213/213 parity  # merlin-challenge19: harbour/taiga/steppe/lagoon/archipelago/island boundaries, _CORE63/_MULTI64 deleted, 241/241 parity  # merlin-challenge18: reef/strait/plateau/estuary/bend boundaries, _CORE64/_MULTI65 deleted, 219/219 parity  # merlin-challenge17: _CORE65/_MULTI66 covered as-is, 225/225 parity
# Zone aliases that are the same clock; canonical name for display.
ALIASES = {"Asia/Istanbul": "Europe/Istanbul",
           "Asia/Calcutta": "Asia/Kolkata",
           "America/Godthab": "America/Nuuk"}


_FOLD = {"ø": "o", "æ": "ae", "ß": "ss", "đ": "d", "ł": "l",
         "þ": "th", "ð": "d", "œ": "oe"}


def fold(text):
    """Diacritic-fold a place name to its registry spelling:
    'ráth maoinis' -> 'rath maoinis', 'nærøy' -> 'naeroy'.
    Generic Unicode decomposition, no per-place table."""
    x = str(text or "").lower()
    x = "".join(_FOLD.get(c, c) for c in x)
    x = unicodedata.normalize("NFKD", x)
    x = "".join(c for c in x if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", x).strip()


def _norm(text):
    return " " + re.sub(r"[^a-z0-9]+", " ",
                        fold(text)).strip() + " "


def exact_zone(place, anchors, qualified):
    """Exact registry lookup after diacritic folding. A qualified
    key wins over a bare anchor; '' when neither registry knows
    the folded spelling (never guesses)."""
    x = fold(place).strip(" .!?")
    if x.endswith(" airport"):  # merlin-challenge30: exact anchor + airport tail
        x = x[: -len(" airport")].strip()
    for reg in (qualified or {}, anchors or {}):
        zone = reg.get(x)
        if isinstance(zone, str) and zone:
            return ALIASES.get(zone, zone)
    # merlin-challenge58: tz-abbreviation prefix -- the
    # registry keys '<abbr> <place> zone24' ('utc london
    # zone24', 'cest berlin zone24'); that exact key is the
    # place's zone. A wrong abbreviation has no such key.
    for reg in (qualified or {}, anchors or {}):
        zone = reg.get(x + " zone24")
        if isinstance(zone, str) and zone:
            return ALIASES.get(zone, zone)
    # merlin-challenge58: '<place> city' with the qualifier
    # inserted in the registry ('san salvador el salvador
    # city'): unique zone among '<place> ... city' qualified
    # keys is its zone; mixed zones derive nothing.
    if x.endswith(" city") and len(x.split()) >= 2:
        _prefix = x[: -len(" city")]
        _zones = {zone for key, zone in (qualified or {}).items()
                  if isinstance(key, str) and isinstance(zone, str)
                  and fold(key).startswith(_prefix + " ")
                  and fold(key).endswith(" city")}
        if len(_zones) == 1:
            zone = _zones.pop()
            return ALIASES.get(zone, zone)
    # merlin-challenge32: airport tail after a bare place with no
    # anchor of its own ('hebron airport'): if every qualified
    # registry key ending in that place ('halhul hebron') shares
    # one zone, that is the place's zone. Mixed zones (london,
    # cambridge) derive nothing and still ask/refuse.
    if fold(place).strip(" .!?").endswith(" airport") and x:
        zones = {zone for key, zone in (qualified or {}).items()
                 if isinstance(key, str) and isinstance(zone, str)
                 and fold(key).split()[-len(x.split()):] == x.split()
                 and len(fold(key).split()) > len(x.split())}
        if len(zones) == 1:
            zone = zones.pop()
            return ALIASES.get(zone, zone)
    # merlin-challenge40b: exact anchor + country tail, proven
    # by a qualified key ending '<anchor> <tail>' same zone.
    _parts = x.rsplit(" ", 1)
    if len(_parts) == 2 and _parts[0] and _parts[1]:
        _prefix, _tail = _parts
        _zone = (qualified or {}).get(_prefix) or (anchors or {}).get(_prefix)
        if isinstance(_zone, str) and _zone:
            for _key, _kz in (qualified or {}).items():
                if _kz == _zone and isinstance(_key, str)                         and fold(_key).endswith(" " + x):
                    return ALIASES.get(_zone, _zone)
    # merlin-challenge45: spelled-out multiword qualifier
    # abbreviates to its initials in the qualified registry
    # ('anchorage united states' -> 'anchorage us',
    # 'cambridge united kingdom' -> 'cambridge uk'). A wrong
    # spelled qualifier has no initials key and derives nothing
    # ('anchorage united kingdom', 'london united states').
    # merlin-challenge62: airport code that is also a
    # registry abbreviation prefix ('ist airport'): the code
    # itself is ambiguous as a timezone abbreviation, so it
    # has no exact anchor, but '<code> <place>' qualified
    # keys prove abbreviation usage and one single-word
    # anchor city starting with the code dominates the
    # qualified variants (istanbul over istaravshan/istog).
    # That dominant city is the airport's city. No
    # abbreviation keys ('lon airport') or no dominance
    # derives nothing and still refuses.
    if (fold(place).strip(' .!?').endswith(' airport') and x
            and ' ' not in x and len(x) >= 3):
        _abbr = [k for k in (qualified or {})
                 if isinstance(k, str)
                 and fold(k).startswith(x + ' ')]
        if len(_abbr) >= 3:
            _cities = [(c, z) for c, z in (anchors or {}).items()
                       if isinstance(c, str) and isinstance(z, str)
                       and ' ' not in c and c.startswith(x)
                       and c != x]
            _scored = sorted(
                ((sum(1 for k in (qualified or {})
                      if isinstance(k, str)
                      and fold(k).startswith(c + ' ')), c, z)
                 for c, z in _cities), reverse=True)
            if _scored and _scored[0][0] >= 4 and (
                    len(_scored) == 1
                    or _scored[0][0] > 2 * _scored[1][0]):
                return ALIASES.get(_scored[0][2], _scored[0][2])
    _words = x.split()
    for _n in range(1, len(_words) - 1):
        _prefix = " ".join(_words[:_n])
        _initials = "".join(w[0] for w in _words[_n:])
        _zone = (qualified or {}).get(_prefix + " " + _initials)
        if isinstance(_zone, str) and _zone:
            return ALIASES.get(_zone, _zone)
    return ""


def exact_unambiguous_zone(place, anchors, ambig, qualified):
    """merlin-challenge44: an exact registry place that the
    ambiguity registry does not list is not ambiguous, even if
    a generic chain asks ('merida', 'san pedro' resolve exact
    and are absent from ambig; 'london', 'cambridge', 'georgia'
    are listed and still ask). '' when listed or unknown."""
    if fold(place).strip(" .!?") in (ambig or {}):
        return ""
    return exact_zone(place, anchors, qualified)


def primary_zone(place, anchors, ambig, qualified):
    """merlin-challenge58: bare exact anchor whose ambiguity
    entry is only the generic 'spans multiple time zones'
    and which has at most one rival zone among its short
    qualified variants ('venice italy'/'venice florida',
    'rome italy'/'rome georgia') resolves to its anchor
    (primary) zone. Many-rival anchors ('london', 'berlin')
    and named-candidate ambiguity ('cambridge', 'georgia')
    still ask; unknown places derive nothing."""
    x = fold(place).strip(" .!?")
    if (ambig or {}).get(x) != "spans multiple time zones":
        return ""
    zone = (anchors or {}).get(x)
    if not isinstance(zone, str) or not zone:
        return ""
    rivals = {z for key, z in (qualified or {}).items()
              if isinstance(key, str) and isinstance(z, str)
              and fold(key).startswith(x + " ")
              and len(fold(key).split()) <= len(x.split()) + 2}
    if len(rivals) > 2 or zone not in rivals:
        return ""
    return ALIASES.get(zone, zone)


def derived_homes(qualified, anchors):
    """city -> {qualifier words} derived from qualified registry keys
    whose zone matches the city's anchor zone."""
    homes = {}
    for key, zone in (qualified or {}).items():
        if not isinstance(key, str) or not isinstance(zone, str):
            continue
        words = key.split()
        for n in range(1, min(4, len(words)) + 1):
            city = " ".join(words[:n])
            if anchors.get(city) == zone and n < len(words):
                homes.setdefault(city, set()).update(words[n:])
                break
    return homes


def anchor_zone(place, anchors, ambig, qualified, home_q, countries,
                homes=None):
    x = _norm(place)
    if len(x) < 5:
        return ""
    if homes is None:
        homes = derived_homes(qualified, anchors)
    # merlin-challenge4: only a country qualifier in the tail after
    # the descriptive 'shore' boundary can conflict (wrong-tail
    # refusal); country words inside the descriptive segment itself
    # ('gulf of guinea', 'south georgia') are scenery, not a tail.
    tail = x.rsplit(" shore ", 1)[-1] if " shore " in x else x
    present_countries = [c for c in (countries or ())
                         if " " + c + " " in " " + tail.strip() + " "]
    # merlin-challenge5: overlapping mentions counted, but a
    # mention wholly inside a longer anchor mention is subsumed
    # ('los' inside 'los angeles' is not a Lagos mention; a
    # standalone 'los feliz' still counts for 'los').
    spans = {}
    for c in anchors:
        needle = " " + c + " "
        found = []
        start = x.find(needle)
        while start != -1:
            found.append((start, start + len(needle)))
            start = x.find(needle, start + 1)
        if found:
            spans[c] = found
    counts = {}
    for c, found in spans.items():
        longer = [span for other, other_spans in spans.items()
                  if len(other.split()) <= 2
                  and other.split()[:len(c.split())] == c.split()
                  and len(other) > len(c)
                  and anchors[other] != anchors[c]
                  for span in other_spans]
        # merlin-challenge8: a mention immediately before
        # 'county' names the county, not the place ('switzerland
        # county indiana' is Indiana, not Zurich), unless the
        # region after 'county' is a home qualifier for that
        # anchor ('knox county indiana', Knox is an Indiana
        # place) -- then the county naming is real evidence.
        known_c = set((home_q or {}).get(c, ())) | homes.get(c, set())
        def _county_scenery(b):
            if not x[b:].startswith("county "):
                return False
            after = x[b + 7:].split()
            return not (after and (after[0] in known_c or after[0] in c.split()))  # merlin-challenge26: county-repeat qualifier
        def _region_scenery(b):
            # merlin-challenge10: region-name scenery, above.
            # merlin-challenge11: only a single-word anchor can be
            # region-name scenery ('baja' in 'baja california');
            # a multiword anchor followed by its region
            # ('rainy river ontario') is qualifier usage and counts.
            if len(c.split()) > 1:
                return False
            after = x[b:].split()
            return bool(after) and after[0] in (countries or ())                 and after[0] not in known_c
        def _descriptor_scenery(b):
            # merlin-challenge21: '<place> city/town <anchor>'
            # describes the place before the descriptor; the
            # anchor after it carries the zone ('new norfolk
            # town hobart ...' is Hobart). Only when a
            # different-zone anchor follows, so 'new york city'
            # alone still counts.
            rest = x[b:]
            for desc in ("city ", "town "):
                if rest.startswith(desc):
                    after = rest[len(desc):]
                    return any(after.startswith(o + " ")
                               and anchors[o] != anchors[c]
                               for o in spans)
            return False
        n = sum(1 for a, b in found
                if not _county_scenery(b)
                and not _region_scenery(b)
                and not _descriptor_scenery(b)
                and not any(a >= lo and b <= hi for lo, hi in longer))
        if n:
            counts[c] = n
    scored = []
    for city, n in counts.items():
        zone = anchors[city]
        known = set((home_q or {}).get(city, ())) | homes.get(city, set())
        home = [h for h in known if " " + h + " " in x]
        if n < 2 and not home:
            continue
        # An ambiguous anchor repeated in a descriptive segment
        # ('los angeles los angeles california ... los angeles')
        # is the place being described, not a bare ambiguous ask;
        # a single mention without a home qualifier was already
        # skipped above.
        if city in (ambig or {}) and not home and n < 2:
            continue
        # A foreign country qualifier conflicts unless it is also a
        # home qualifier for this anchor (wrong-tail refusal kept).
        if present_countries and not all(c in home
                                         for c in present_countries):
            continue
        # Home-qualifier evidence is capped: scenery words that
        # happen to be home qualifiers for a short anchor ('los'
        # in 'los angeles ... california pacific') must not
        # outrank the longer real place name.
        scored.append((n * 100 + len(city)
                       + 10 * min(len(home), 2), zone, city, home))
    if not scored:
        return ""
    scored.sort(key=lambda t: t[0], reverse=True)
    # merlin-challenge11: a directional region anchor ('western
    # australia' -> the capital's zone) is scenery when another
    # candidate town is present whose home qualifiers include
    # that region's country word ('eucla ... western australia'
    # describes Eucla, not Perth). Alone, it still resolves.
    _dirs = {"western", "eastern", "northern", "southern",
             "central", "upper", "lower"}
    def _region_anchor(city):
        words = city.split()
        return (len(words) >= 2 and words[0] in _dirs
                and words[-1] in (countries or ()))
    if len(scored) > 1 and _region_anchor(scored[0][2]):
        country = scored[0][2].split()[-1]
        towns = [t for t in scored[1:]
                 if not _region_anchor(t[2]) and country in t[3]]
        if towns:
            scored = towns + [t for t in scored if t not in towns]
    if (len(scored) > 1 and scored[0][0] == scored[1][0]
            and scored[0][1] != scored[1][1]):
        return ""
    return ALIASES.get(scored[0][1], scored[0][1])


_QUAL_INDEX = {}
_ANCHOR_FIRST = {}


def _qualified_index(qualified):
    """first-word -> [(words, folded_key, zone)] cached per registry
    object, so a 24k-key registry is folded once, not per query.
    Only keys that could be contained in a shore phrase are kept
    in each bucket by their first word."""
    key_id = id(qualified)
    cached = _QUAL_INDEX.get(key_id)
    if cached is not None and cached[0] == len(qualified or {}):
        return cached[1]
    index = {}
    for key, zone in (qualified or {}).items():
        if not isinstance(key, str) or not isinstance(zone, str):
            continue
        folded = fold(key)
        words = folded.split()
        if len(words) < 2:
            continue
        index.setdefault(words[0], []).append((words, folded, zone))
    _QUAL_INDEX.clear()
    _QUAL_INDEX[key_id] = (len(qualified or {}), index)
    return index


def qualified_zone(place, qualified):
    """Exact qualified-registry lookup for a descriptive shore/plain
    phrase, ignoring a trailing 'airport'. Some places (remote
    islands) have no bare anchor, only a qualified descriptive
    key naming the whole phrase; that exact key is the registry's
    own name for the place. Contained-but-not-exact keys are NOT
    used: synthetic descriptive keys in the registry would
    otherwise outrank the real anchor. A wrong-country tail after
    the landform boundary never matches, so refusal is preserved.
    merlin-challenge9: 'plain' boundary keys resolve too."""
    x = _norm(place).strip()
    _airport = x.endswith(" airport")  # merlin-challenge27: exact key + airport tail
    if _airport:
        x = x[: -len(" airport")].strip()
    if not x.endswith((" shore", " plain", " coast", " delta", " valley", " reef", " strait", " plateau", " estuary", " bend", " harbour", " taiga", " steppe", " lagoon", " archipelago", " island", " foothills", " upland", " floodplain", " mouth", " peninsula", " bank", " hills", " gorge", " reach", " terrace", " lowland", " rim", " prairie", " lakeshore", " parkland", " site", " room", " confluence", " basin", " district", " region", " southland", " pacific", " city", " area", " county", " southcentral", " province", " range", " capital district", " federal district", " capital city", " airport", " land", " atoll")) and not _airport:  # merlin-challenge15/27/28
        return ""
    zone = (qualified or {}).get(x)
    if not isinstance(zone, str) or not zone:
        # Registry keys may carry diacritics; check folded form.
        for words, folded, candidate in _qualified_index(
                qualified).get(x.split()[0], ()):
            if folded == x:
                zone = candidate
                break
    if (not isinstance(zone, str) or not zone) and _airport and x:
        # merlin-challenge32: qualified airport tail -- bare place
        # with no qualified key of its own ('hebron airport'):
        # unique zone among qualified keys ending in that place
        # ('halhul hebron') is its zone; mixed zones derive none.
        zones = {z for key, z in (qualified or {}).items()
                 if isinstance(key, str) and isinstance(z, str)
                 and fold(key).split()[-len(x.split()):] == x.split()
                 and len(fold(key).split()) > len(x.split())}
        if len(zones) == 1:
            zone = zones.pop()
    if not isinstance(zone, str) or not zone:
        return ""
    return ALIASES.get(zone, zone)


def multi_anchor_zones(place, anchors, ambig, qualified, home_q,
                       countries, homes=None):
    """Zones for a multi-place descriptive phrase, in order.

    Each descriptive segment ends at a landform boundary
    ('shore' or 'plain'), so a phrase joining two such segments
    (whatever connector words join them) splits generically and
    each segment resolves through anchor_zone. Returns [] unless
    at least two segments resolve; same-zone segments
    keep both entries (two places, one clock)."""
    # merlin-challenge31: connector-joined places -- two places
    # joined by a generic connector phrase ('blainville montreal
    # alongside sada mayotte mamoudzou', 'pegarah currie next to
    # cook point kiritimati') split at the connector and each
    # segment resolves exact/qualified/anchor, in order. A
    # whole-phrase exact place ('trinidad and tobago') never
    # splits, a bare ambiguous segment ('london and paris')
    # never resolves here, and any unresolved segment falls
    # through to the shore/exact-span mechanisms below.
    # merlin-challenge39: '<place> <participle> beside <place>'
    # ('piedra plat oranjestad situated beside choiseul
    # castries') -- a participle + 'beside' is a generic
    # connector; the participle is scenery, not place name.
    # Plain 'beside' splits too. Both segments must still
    # resolve and whole-phrase exact places never split, so
    # eating a participle-shaped place word can only fall
    # through to the mechanisms below, never misresolve.
    # merlin-challenge40: participle (+up/together) + beside/
    # alongside/by/with/against is a generic connector
    # ('counterbalanced by', 'woven together with',
    # 'lined up beside'); both segments must still resolve.
    # merlin-challenge43: irregular participles ('set against',
    # 'bound with', 'sewn with') end in -t/-d/-n, not -ed/-en;
    # the participle shape covers those endings too. Both
    # segments must still resolve, so eating a place word
    # ending in -t/-d/-n can only fall through.
    # merlin-challenge47: participle + from/to ('differentiated
    # from', 'coupled to'), '<word> from' ('apart from',
    # 'aside from') and plain 'besides' are generic connectors;
    # both segments must still resolve, whole-phrase exact
    # places never split, unresolved segments fall through.
    # merlin-challenge50: comparison connectors are generic
    # shapes -- 'as against' and '(in|by) <noun> with/to'
    # ('by comparison with', 'in comparison with'). Priority
    # pass so plain 'against'/'with' cannot leave a dangling
    # preposition segment. Both segments must still resolve.
    # merlin-challenge42: idiom-shaped connectors are generic
    # shapes, not entries -- 'in <noun> with/to' ('in tandem
    # with', 'in relation to'), 'relative to', and
    # '<noun> by/to/in/and <noun> with' ('side by side with',
    # 'hand in hand with', 'cheek by jowl with'). Priority
    # passes: 'in <noun> with' splits before '<noun> in
    # <noun> with' can eat the preceding place word
    # ('yakutsk in tandem with kotu'). Both segments must
    # still resolve and whole-phrase exact places never
    # split, so a shape match inside one place can only
    # fall through, never misresolve.
    # merlin-challenge51: accompaniment connectors are generic
    # shapes -- adverb + 'with' ('concurrently with',
    # 'jointly with'), 'along with', and 'at the <word> <word>
    # as' ('at the same time as'). Priority pass so plain
    # 'with'/'as' cannot leave a dangling segment. Both
    # segments must still resolve.
    # merlin-challenge58: route/list connectors are generic
    # shapes -- 'either X or Y (or Z)', 'between X and Y',
    # 'from X to Y (to Z)'. Every segment must resolve,
    # identical segments collapse, a bare ambiguous segment
    # refuses, whole-phrase exact places never split.
    _route = re.match(r"^(either|between|from)\s+(.+)$",
                      fold(place).strip(" .!?"))
    if _route and not exact_zone(place, anchors, qualified):
        _sep = {"either": r"\bor\b", "between": r"\band\b",
                "from": r"\bto\b"}[_route.group(1)]
        _segs = [s.strip(" ,") for s in re.split(_sep, _route.group(2))]
        if len(_segs) >= 2 and all(_segs):
            _zones = []
            _seen = set()
            for _seg in _segs:
                if _seg in _seen:
                    continue
                _seen.add(_seg)
                if _seg in (ambig or {}):
                    _zones = []
                    break
                _zone = (exact_zone(_seg, anchors, qualified)
                         or qualified_zone(_seg, qualified)
                         or anchor_zone(_seg + " shore", anchors, ambig,
                                        qualified, home_q, countries,
                                        homes=homes))
                if not _zone:
                    _zones = []
                    break
                _zones.append(_zone)
            if _zones:
                return _zones
    for _pat in (
            # merlin-challenge52: additive connectors are generic
            # shapes -- 'and' + adverb ('and additionally') and
            # adverb/'together' + 'alongside' ('together alongside').
            # Priority pass so plain 'and'/'alongside' cannot leave
            # a dangling adverb segment. Both segments must resolve.
            # merlin-challenge53: transition connectors are generic
            # shapes -- not/plus + -ing ('not forgetting',
            # 'plus including'), (then) over/across/on to, and
            # at <word> with ('at once with'). Priority pass so
            # plain plus/to/with cannot leave dangling segments.
            # Both segments must resolve.
            # merlin-challenge55: not-to <verb> and bare
            # accompaniment in tandem/parallel/concert/
            # unison/combination are generic shapes. Both
            # segments must resolve; exact places never split.
            r"\b(?:not to [a-z]+|in (?:tandem|parallel|concert|unison|combination))\b",
            r"\b(?:(?:not|plus) [a-z]+ing|(?:then )?(?:over|across|on) to|at [a-z]+ with)\b",
            r"\b(?:and [a-z]+ly|(?:[a-z]+ly|together) alongside)\b",
            r"\b(?:at the [a-z]+ [a-z]+ as|[a-z]+ly with|along with)\b",
            r"\b(?:(?:in|by) [a-z]+ (?:with|to)|as against|relative to)\b",
            r"\b(?:[a-z]+ (?:by|to|in|and) [a-z]+ with)\b",
            # merlin-challenge48: proximity connectors are
            # generic shapes -- 'next door to', '(by|at) the
            # side of', adjective + 'to' ('adjacent to',
            # 'close to', 'near to'), and a bare -ing form
            # ('neighboring'). Both segments must still
            # resolve, so a shape inside one place can only
            # fall through, never misresolve.
            r"\b(?:next door to|(?:by|at) the side of|"
            r"[a-z]+(?:ent|ose|ear) to|[a-z]+ing)\b",
            # merlin-challenge54: bare connectors are generic
            # shapes -- with/near/by/along/together/then/after/
            # before/too, with also, alongside of, in addition
            # (not to), and conjunctive adverbs (-ally,
            # furthermore, moreover). Both segments must
            # resolve; whole-phrase exact places never split.
            r"\b(?:with also|alongside of|in addition(?! to)|"            r"furthermore|moreover|[a-z]+ally|with|near|by|along|"            r"together|then|after|before|too)\b",
            r"\b(?:[a-z]+(?:ed|ing|en)(?: (?:up|together))? "
            r"(?:beside|alongside|by|with|against|from|to)|"
            r"in addition to|paired with|compared with|"
            r"together with|next to|and also|alongside|versus|"
            r"against|plus|beside|besides|and)\b",
            r"\b(?:[a-z]+ from)\b",
            # merlin-challenge43: irregular participle pass last,
            # so plain connectors win first ('atikokan alongside'
            # is a place + connector, not a participle).
            # merlin-challenge56: bare adverb/participle
            # connectors (jointly/combined/including,
            # invented -ly/-ed forms) are generic shapes.
            # Both segments must resolve; exact places
            # never split; unresolved fall through.
            # merlin-challenge57: proximity -by adverb
            # connectors (nearby, invented wobbleby)
            # are generic shapes. Both segments must
            # resolve; exact places never split.
            r"\b[a-z]+by\b",
            r"\b(?:[a-z]+ly|[a-z]+(?:ed|en))\b",
            r"\b(?:[a-z]+[tdn] (?:beside|alongside|by|with|against))\b"):
        _conn = re.split(_pat, fold(place))
        if len(_conn) >= 2 and not exact_zone(place, anchors, qualified):
            _zones = []
            for _seg in _conn:
                _seg = _seg.strip(" ,")
                # merlin-challenge39: bare city/district/county
                # endings are not multi-split boundaries
                # (challenge26/27), even via a connector; capital/
                # federal district/city phrases still resolve.
                # merlin-challenge44: a segment that is itself an
                # exact registry place ('pickstock belize city')
                # is a real place name, not a bare ending.
                if _seg.endswith((" city", " district", " county")) \
                        and not _seg.endswith(
                            ("capital district", "federal district",
                             "capital city")) \
                        and not exact_zone(_seg, anchors, qualified):
                    _zones = []
                    break
                if not _seg or _seg in (ambig or {}):
                    _zones = []
                    break
                _zone = (exact_zone(_seg, anchors, qualified)
                         or qualified_zone(_seg, qualified)
                         or anchor_zone(_seg + " shore", anchors, ambig,
                                        qualified, home_q, countries,
                                        homes=homes))
                if not _zone:
                    _zones = []
                    break
                _zones.append(_zone)
            if len(_zones) >= 2:
                return _zones
    # merlin-challenge10: keep each segment's own boundary so its
    # boundary is kept for segment shape, and two
    # resolved segments are two places asked about even when
    # they share a zone -- duplicates are kept, in order.
    chunks = re.split(r"\b(shore|plain|coast|valley|delta|reef|strait|plateau|estuary|bend|harbour|taiga|steppe|lagoon|archipelago|island|foothills|upland|floodplain|mouth|peninsula|bank|hills|gorge|reach|terrace|lowland|rim|prairie|lakeshore|parkland|site|room|confluence|basin|region|southland|pacific|area|southcentral|province|range|capital district|federal district|capital city|land)\b", fold(place))  # merlin-challenge16
    segments = [(chunks[i], chunks[i + 1])
                for i in range(0, len(chunks) - 1, 2)]
    # merlin-challenge13: trailing descriptive segment (above).
    if segments and len(chunks[-1].split()) >= 5:
        segments.append((chunks[-1], ""))
    # merlin-challenge23: landform compound (above).
    _af=_ANCHOR_FIRST.get(id(anchors))
    if _af is None or _af[0]!=len(anchors or {}):
        _af=(len(anchors or {}),{c.split()[0] for c in (anchors or {}) if c.split()})
        _ANCHOR_FIRST.clear(); _ANCHOR_FIRST[id(anchors)]=_af
    _merged=True
    while _merged and len(segments)>1:
        _merged=False
        for _i in range(len(segments)-1):
            _part,_b=segments[_i]; _np,_nb=segments[_i+1]
            _w=_np.split()
            if _part.strip() and len(_w)<=2 and not any(w in _af[1] for w in _w):
                segments[_i:_i+2]=[(_part+" "+_b+" "+_np,_nb)]
                _merged=True; break
    # merlin-challenge27: exact registry key spanning internal
    # boundary words ('... baker island central pacific') is one
    # place, not two segments; merge consecutive segments whose
    # rejoined suffix is an exact registry key spanning the join.
    _merged = True
    while _merged and len(segments) > 1:
        _merged = False
        for _i in range(len(segments) - 1):
            _joined = (segments[_i][0] + " " + segments[_i][1] + " "
                       + segments[_i + 1][0] + " " + segments[_i + 1][1])
            _words = fold(_joined).split()
            _span = len(fold(segments[_i + 1][0]).split()) + 1
            if any(len(_words) - _j > _span and exact_zone(
                    " ".join(_words[_j:]), anchors, qualified)
                   for _j in range(len(_words) - 3)):
                segments[_i:_i + 2] = [(_joined, "")]
                _merged = True
                break
    if len(segments) < 2:
        # merlin-challenge28: exact spans, no boundary segment
        # split -- two exact qualified-registry keys in one
        # phrase are the two places asked about (below).
        _words = fold(place).split()
        _index = _qualified_index(qualified)
        _spans = []
        _i = 0
        while _i < len(_words):
            _best = None
            for _kw, _folded, _zone in _index.get(_words[_i], ()):
                if len(_kw) >= 3 and _words[_i:_i + len(_kw)] == _kw and (
                        _best is None or len(_kw) > len(_best[0])):
                    _best = (_kw, _zone)
            if _best is None:
                _i += 1
            else:
                _spans.append(ALIASES.get(_best[1], _best[1]))
                _i += len(_best[0])
        return _spans if len(set(_spans)) >= 2 else []
    zones = []
    parts = []
    for part, boundary in segments:
        if not part.strip():
            continue
        zone = anchor_zone(part + " shore", anchors, ambig, qualified,
                           home_q, countries, homes=homes)
        if not zone:
            # merlin-challenge13: exact registry suffix (above).
            words = fold(part).split()
            if boundary:
                words = words + [boundary]
            for i in range(len(words) - 3):
                suffix = " ".join(words[i:])
                zone = exact_zone(suffix, anchors, qualified)
                if zone:
                    break
        if zone:
            # merlin-challenge12: one place split by an internal
            # boundary word collapses (see above); distinct
            # same-zone towns keep both entries.
            if zones and zones[-1] == zone:
                def _multi_anchors(text):
                    x = _norm(text)
                    return {c for c in anchors
                            if len(c.split()) > 1
                            and ALIASES.get(anchors[c], anchors[c]) == zone
                            and " " + c + " " in x}
                if _multi_anchors(parts[-1]) & _multi_anchors(part):
                    parts[-1] = parts[-1] + " " + part
                    continue
            zones.append(zone)
            parts.append(part)
    if len(zones) >= 2:
        return zones
    # merlin-challenge28: exact registry spans -- a phrase naming
    # two places whose segment endings are not landform boundaries
    # ('... busingen am hochrhein compared with ... national
    # capital district') still contains two exact qualified-
    # registry keys; longest non-overlapping spans, in order,
    # are the two places asked about. Contained shorter keys
    # inside a longer span never double-count.
    _words = fold(place).split()
    _index = _qualified_index(qualified)
    _spans = []
    _i = 0
    while _i < len(_words):
        _best = None
        for _kw, _folded, _zone in _index.get(_words[_i], ()):
            if len(_kw) >= 3 and _words[_i:_i + len(_kw)] == _kw and (
                    _best is None or len(_kw) > len(_best[0])):
                _best = (_kw, _zone)
        if _best is None:
            _i += 1
        else:
            _spans.append(ALIASES.get(_best[1], _best[1]))
            _i += len(_best[0])
    return _spans if len(set(_spans)) >= 2 else []


def ambiguity_question(place, ambig):
    """Question naming the candidates when a descriptive phrase's
    anchor is ambiguous; '' when no ambiguous anchor is present.
    Longest anchor wins; a qualified candidate already named in the
    phrase (cambridge england) is not re-asked."""
    x = _norm(place)
    hits = [a for a in (ambig or {}) if " " + a + " " in x]
    if not hits:
        return ""
    anchor = max(hits, key=len)
    detail = str(ambig[anchor]).strip()
    # Already disambiguated by a candidate word in the phrase?
    tail = x.split(" " + anchor + " ", 1)[-1]
    cands = [c.strip() for c in re.split(r"\bor\b", detail) if c.strip()]
    for cand in cands:
        words = [w for w in re.findall(r"[a-z]+", cand.lower())
                 if w not in anchor.split() and len(w) > 2]
        if words and all(" " + w + " " in " " + tail for w in words[-1:]):
            return ""
    return (f"'{anchor}' is ambiguous — {detail}; which one? "
            "Tell me the city with its state or country and "
            "I'll give you its time.")


_LOCAL_TAIL = re.compile(
    r"^(?:what time is it|what'?s the time|current time|local time|"
    # merlin-challenge57: local daypart ask
    r"time here|time now|time check|clock check|got the time|"
    r"(?:time|hour) of (?:the )?"
    r"(?:day|morning|afternoon|evening|night)|"
    r"what time (?:have|has) (?:you|u|we|they|he|she) got|"
    r"tell me the time)"
    r"(?:\s+(?:devon|please|now|here))?(?:\s+\S+){0,3}$")


# merlin-challenge59: possessive generic place -- 'time in
# my region', 'time in my suburb': my + a generic
# settlement/admin noun names the caller's own place, not an
# ambiguous region. A specific name ('my london') never
# matches.
_LOCAL_POSSESSIVE = re.compile(
    r"^(?:what time is it|what'?s the time|time|clock) "
    r"(?:in|at) my (?:own )?"
    r"(?:town|city|region|suburb|zone|province|area|district|"
    r"county|state|village|hamlet|borough|neighbourhood|"
    r"neighborhood|island|home|place|location|timezone|"
    r"time zone)$")


# merlin-challenge62: time-source ask -- 'gps time',
# 'satellite clock': a time source/device noun + time/clock
# names the caller's own clock, not a place (gps is also a
# Galapagos airport code; the source reading wins in this
# shape). A place/code + time ('kgl time') never matches.
_LOCAL_SOURCE = re.compile(
    r'^(?:gps|satellite|atomic|internet|network|device|'
    r'system|phone|computer|laptop|server|browser|watch|'
    r'wall|home|local|ntp|radio) (?:time|clock)$')


# merlin-challenge64: temporal conjunction -- 'day and
# date', 'time and day': a conjunction of temporal nouns
# alone is a local ask, not a multi-place phrase (day
# was read as a place). A non-temporal conjunct
# ('day and nowhereville') never matches.
_LOCAL_CONJ = re.compile(
    r'^(?:time|day|date|clock|hour) and '
    r'(?:time|day|date|clock|hour)$')


# merlin-challenge64: scenery tail place -- a precision
# adjective, temporal adverb, or clocks/times noun around
# a place ask is scenery, not part of the place:
# 'tokyo exact time', 'time in tokyo rn', 'tokyo time rn',
# 'accra and nairobi clocks'. The place still resolves,
# refuses, or asks through the usual honesty path.
_SCENERY_PLACE = re.compile(
    r'^(?:time (?:in|at) (.+?) '
    r'(?:rn|atm|now|right now|currently|today)'
    r'|(.+?) (?:exact|precise|full|current) time'
    r'|(.+?) time (?:rn|atm|now|right now|currently|today)'
    r'|(.+?) (?:clocks|times))$')


def scenery_place(text):
    x = re.sub(r"\s+", " ", fold(text)).strip(" .!?")
    m = _SCENERY_PLACE.match(x)
    if not m:
        return None
    place = next(g for g in m.groups() if g)
    if place in ('time', 'day', 'date', 'clock', 'hour',
                 'exact', 'precise', 'full', 'current',
                 'my', 'your', 'local', 'home', 'the'):
        return None
    return place


def local_time_tail(text):
    """True for a local-time ask carrying only a vocative/garble tail
    (no 'in <place>'), which must not become a place refusal."""
    x = re.sub(r"\s+", " ", fold(text)).strip(" .!?")
    if _LOCAL_POSSESSIVE.match(x):
        return True
    if _LOCAL_SOURCE.match(x):
        return True
    if _LOCAL_CONJ.match(x):
        return True
    if " in " in x or " at " in x:
        return False
    return bool(_LOCAL_TAIL.match(x))


# merlin-challenge63: temporal-adverb place ask --
# 'time rn in accra', 'time currently in oslo': a temporal
# adverb between the time ask and in/at <place> is scenery,
# not part of the place (rn was read as a place segment).
# The place still resolves/refuses/asks through the usual
# honesty path.
_TEMPORAL_PLACE = re.compile(
    r"^(?:what time is it|what'?s the time|time|times) "
    r"(?:rn|atm|now|right now|currently|presently|today|"
    r"nowadays) (?:in|at) (.+)$")


def temporal_adverb_place(text):
    x = re.sub(r"\s+", " ", fold(text)).strip(" .!?")
    m = _TEMPORAL_PLACE.match(x)
    return m.group(1) if m else None


# merlin-challenge63: bare designator -- a bare single token
# that names its own Etc/* zone in the anchor registry
# ('zulu' -> Etc/Zulu, 'utc' -> Etc/UTC, 'gmt+3') is a time
# ask for that designator, not the caller's local time. A
# bare place whose zone merely happens to be Etc/*
# ('halley' -> Etc/GMT+3) never matches: the token must
# name the zone.
def bare_designator_zone(text, anchors):
    x = fold(text).strip(" .!?")
    if not x or " " in x:
        return ""
    zone = (anchors or {}).get(x)
    if not isinstance(zone, str) or not zone.startswith("Etc/"):
        return ""
    name = zone[4:]
    if fold(name) != x:
        return ""
    if name in ("Zulu", "UTC", "UCT", "Universal"):
        return "UTC"
    if name in ("GMT", "Greenwich"):
        return "GMT"
    return zone


def cold_start_status(boot_at, brain_live, mock, now=None):
    """Honest boot state for health: cold until the brain is live;
    uptime named, live never claimed from a landed build."""
    now = time.time() if now is None else now
    try:
        uptime = max(0.0, now - float(boot_at))
    except (TypeError, ValueError):
        uptime = 0.0
    state = "warm" if brain_live else "cold"
    return {"version": VERSION, "state": state,
            "uptime_s": round(uptime, 1), "brain_live": bool(brain_live),
            "mock": bool(mock), "live": False,
            "note": ("brain live" if brain_live else
                     "cold start: brain not live yet, replies use "
                     "local organs only")}
