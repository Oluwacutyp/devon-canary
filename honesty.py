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

VERSION = "honesty-v2"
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
    for reg in (qualified or {}, anchors or {}):
        zone = reg.get(x)
        if isinstance(zone, str) and zone:
            return ALIASES.get(zone, zone)
    return ""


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
    present_countries = [c for c in (countries or ()) if " " + c + " " in x]
    scored = []
    for city, zone in anchors.items():
        n = x.count(" " + city + " ")
        if not n:
            continue
        known = set((home_q or {}).get(city, ())) | homes.get(city, set())
        home = [h for h in known if " " + h + " " in x]
        if n < 2 and not home:
            continue
        if city in (ambig or {}) and not home:
            continue
        # A foreign country qualifier conflicts unless it is also a
        # home qualifier for this anchor (wrong-tail refusal kept).
        if present_countries and not all(c in home
                                         for c in present_countries):
            continue
        scored.append((n * 100 + len(city) + 10 * len(home), zone, city))
    if not scored:
        return ""
    scored.sort(reverse=True)
    if (len(scored) > 1 and scored[0][0] == scored[1][0]
            and scored[0][1] != scored[1][1]):
        return ""
    return ALIASES.get(scored[0][1], scored[0][1])


def multi_anchor_zones(place, anchors, ambig, qualified, home_q,
                       countries, homes=None):
    """Zones for a multi-place descriptive phrase, in order.

    Each descriptive segment ends at its 'shore' boundary, so a
    phrase joining two such segments (whatever connector words
    join them) splits generically and each segment resolves
    through anchor_zone. Returns [] unless at least two segments
    resolve; duplicate zones collapse to first occurrence."""
    parts = re.split(r"\bshore\b", fold(place))
    if len(parts) < 3:  # need two shore-terminated segments
        return []
    zones = []
    for part in parts:
        if not part.strip():
            continue
        zone = anchor_zone(part, anchors, ambig, qualified, home_q,
                           countries, homes=homes)
        if zone and zone not in zones:
            zones.append(zone)
    return zones if len(zones) >= 2 else []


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
    r"time here|time now|time check|clock check|got the time|"
    r"tell me the time)"
    r"(?:\s+(?:devon|please|now|here))?(?:\s+\S+){0,3}$")


def local_time_tail(text):
    """True for a local-time ask carrying only a vocative/garble tail
    (no 'in <place>'), which must not become a place refusal."""
    x = re.sub(r"\s+", " ", fold(text)).strip(" .!?")
    if " in " in x or " at " in x:
        return False
    return bool(_LOCAL_TAIL.match(x))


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
