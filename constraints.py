"""Checks that need no language model.

  schedule    - the output is a well-formed day (every hour once, known places and people)
  meetings    - a meeting is real only if both agents are at the same place at the same hour and list each other
  interview   - after the day, every agent answers the same questions about shared objects (parcels and the
                day's event); consistency = how often two agents give the same answer

Historical correctness of the generated text (does it fit 1740 Venice?) is NOT judged here. It follows the
2025 method, an LLM evaluator with four criteria (respect of the initial text, narrative quality, historical
coherence, temporal and spatial coherence): https://github.com/NervzZ/FDHSimVenice
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, asdict
from itertools import combinations

from world import World, Agent, OUTSIDE, CHURCH

HOURS = list(range(6, 22))            # 06:00 .. 21:00, one slot per hour

# Closed answer sets, so that agreement never depends on wording.
# "bottega" = shop OR workshop (one word in the register, two in English); mixed parcels exist
# ("Casa, e Bottegha da Tentor"). Splitting them created disagreement that was the instrument's, not the agents'.
PARCEL_FIELDS = {"use": ["house", "bottega", "house_and_bottega", "warehouse", "school", "other", "unknown"],
                 "vacant": ["yes", "no", "unknown"]}
USE_HELP = ("house = dwelling only; bottega = shop or workshop; house_and_bottega = both on one parcel; "
            "warehouse = magazzino; school = scuola or place of devotion; other = anything else")
EVENT_FIELDS = {"location": None,      # a location id or "unknown"
                "start_hour": None,    # an hour 6..21 or "unknown"
                "kind": ["mass", "procession", "market", "fair", "other", "unknown"]}
# Multi-choice fields: a feast can be a mass AND a procession, so a partial answer is not a contradiction.
# A multi answer is stored as its sorted choices joined by "+", e.g. "mass+procession".
MULTI_FIELDS = {("event", "kind")}


def choices(val: str) -> set[str]:
    return set() if val == "unknown" else set(val.split("+"))


@dataclass
class Violation:
    agent_id: str
    layer: str
    kind: str
    hour: int | None
    detail: str

    def as_dict(self) -> dict:
        return asdict(self)


def check_schedule(sched: dict, agent: Agent, world: World) -> list[Violation]:
    v: list[Violation] = []
    slots = sched.get("slots", [])
    hours = [s.get("hour") for s in slots]
    for h in HOURS:
        n = hours.count(h)
        if n == 0:
            v.append(Violation(agent.id, "schedule", "missing_hour", h, "no slot"))
        elif n > 1:
            v.append(Violation(agent.id, "schedule", "two_places_at_once", h, f"{n} slots"))
    ids = {a.id for a in world.agents}
    for s in slots:
        h, loc = s.get("hour"), s.get("location")
        if h not in HOURS:
            v.append(Violation(agent.id, "schedule", "hour_out_of_range", h, str(h)))
        if loc not in world.locations:
            v.append(Violation(agent.id, "schedule", "unknown_location", h, str(loc)))
        for m in s.get("meets", []) or []:
            if m not in ids or m == agent.id:
                v.append(Violation(agent.id, "schedule", "unknown_agent", h, str(m)))
    # model rule, not a register fact: a resident starts and ends the day at home
    if agent.home_uid:
        for h in (HOURS[0], HOURS[-1]):
            s = next((s for s in slots if s.get("hour") == h), None)
            if s and s.get("location") != agent.home_uid:
                v.append(Violation(agent.id, "rule", "not_home_at_night", h, str(s.get("location"))))
    return v


def meeting_ok(schedules: dict[str, dict], a: str, b: str, hour: int, location: str) -> bool:
    """A meeting holds when both agents are at the same place at that hour and list each other.
    OUTSIDE_PARISH is not a place but the rest of the city, so no meeting can be held there (2026-11-10)."""
    if location == OUTSIDE:
        return False
    other = next((o for o in schedules.get(b, {}).get("slots", []) if o.get("hour") == hour), None)
    return bool(other and other.get("location") == location and a in (other.get("meets") or []))


def check_access(sched: dict, agent: Agent, world: World) -> list[Violation]:
    """Access rule (--access private, 2026-12-11): a slot in a private house of another household, or in a shop
    outside its opening hours, is a violation; with a meeting there it is a meeting violation too."""
    v: list[Violation] = []
    for s in sched.get("slots", []):
        h, loc = s.get("hour"), s.get("location")
        if loc not in world.parcels or world.may_enter(agent, loc, h):
            continue
        p = world.parcels[loc]
        kind = "in_private_house" if p.private_house else "premises_closed"
        why = ("a private house of another household" if p.private_house
               else f"closed at {h}:00 (open {world.OPEN_FROM}:00-{world.OPEN_TO}:00)")
        v.append(Violation(agent.id, "access", kind, h, f"cannot be at {loc}: {why}"))
        for b in s.get("meets", []) or []:
            v.append(Violation(agent.id, "meetings", "meeting_in_private_house" if p.private_house else "meeting_premises_closed",
                               h, f"cannot meet {b} at {loc}: {why}; meet at an open shop or {CHURCH}"))
    return v


def check_meetings(schedules: dict[str, dict], can_meet=None) -> tuple[list[Violation], dict, list[tuple[str, str, int, str]]]:
    """Returns violations, stats, and the list of mutual meetings (a < b, hour, location).
    can_meet(agent_id, hour, location) -> bool: the access rule, when one is in force; a meeting that breaks it
    is declared but not held, like one at OUTSIDE_PARISH."""
    v: list[Violation] = []
    declared = mutual = 0
    pairs: set[tuple[str, str, int, str]] = set()
    for aid, sc in schedules.items():
        for s in sc.get("slots", []):
            h, loc = s.get("hour"), s.get("location")
            for b in s.get("meets", []) or []:
                if b == aid:
                    continue
                declared += 1
                if loc == OUTSIDE:
                    v.append(Violation(aid, "meetings", "meeting_outside_parish", h,
                                       f"meets {b} at {OUTSIDE}; a meeting needs a register parcel or {CHURCH}"))
                elif can_meet and not (can_meet(aid, h, loc) and can_meet(b, h, loc)):
                    v.append(Violation(aid, "meetings", "meeting_not_allowed_here", h,
                                       f"meets {b} at {loc}, which the access rule closes to one of them"))
                elif meeting_ok(schedules, aid, b, h, loc):
                    mutual += 1
                    pairs.add((min(aid, b), max(aid, b), h, loc))
                else:
                    other = next((o for o in schedules.get(b, {}).get("slots", []) if o.get("hour") == h), None)
                    where = other.get("location") if other else "no slot"
                    v.append(Violation(aid, "meetings", "meeting_not_mutual", h,
                                       f"meets {b} at {loc}; {b} is at {where}"))
    return v, {"meetings_declared": declared, "meetings_mutual": mutual,
               "meeting_mutual_rate": round(mutual / declared, 3) if declared else None,
               "meetings_distinct": len(pairs)}, sorted(pairs)


def normalise_answer(obj_kind: str, fld: str, val, world: World) -> str:
    if (obj_kind, fld) in MULTI_FIELDS:
        items = val if isinstance(val, (list, tuple, set)) else re.split(r"[+,;/]|\band\b", str(val or ""))
        allowed = set(EVENT_FIELDS[fld]) - {"unknown"}
        picked = sorted({str(x).strip().lower() for x in items} & allowed)
        return "+".join(picked) if picked else "unknown"
    val = str(val).strip().lower() if val is not None else "unknown"
    if obj_kind == "event" and fld == "location":
        ids = {k.lower(): k for k in world.locations}
        return ids.get(val, "unknown")
    if obj_kind == "event" and fld == "start_hour":
        try:
            h = int(float(val))
            return str(h) if h in HOURS else "unknown"
        except ValueError:
            return "unknown"
    allowed = (PARCEL_FIELDS if obj_kind == "parcel" else EVENT_FIELDS)[fld]
    return val if val in allowed else "unknown"


def interview_consistency(answers: dict[str, dict[str, dict[str, str]]], objects: dict[str, str],
                          talked: set[frozenset]) -> dict:
    """answers[agent][object][field] -> normalised value. objects[object] -> 'parcel' | 'event'.

    For every object and field, take every pair of agents that both gave a non-unknown answer and count
    the pair as agreeing when the answers are equal. Pairs that had a conversation during the day are
    reported apart from the others.
    """
    agents = sorted(answers)
    out: dict = {"by_field": {}, "by_object": {}}
    tot = defaultdict(lambda: [0, 0])          # key -> [agree, pairs]
    for obj, kind in objects.items():
        fields = PARCEL_FIELDS if kind == "parcel" else EVENT_FIELDS
        for fld in fields:
            known = {a: answers[a].get(obj, {}).get(fld, "unknown") for a in agents}
            known = {a: x for a, x in known.items() if x != "unknown"}
            agree = pairs = 0
            multi = (kind, fld) in MULTI_FIELDS
            for a, b in combinations(sorted(known), 2):
                same = known[a] == known[b]          # multi: identical sets (strict)
                pairs += 1; agree += same
                if multi:                             # multi: Jaccard = |A and B| / |A or B| (partial credit)
                    sa, sb = choices(known[a]), choices(known[b])
                    jac = tot[f"jaccard:{kind}.{fld}"]
                    jac[0] += len(sa & sb) / len(sa | sb); jac[1] += 1
                grp = "talked" if frozenset((a, b)) in talked else "not_talked"
                for k in ("all", f"{kind}", f"{kind}.{fld}", grp, f"{kind}.{grp}"):
                    tot[k][0] += same; tot[k][1] += 1
            key = f"{obj}.{fld}"
            out["by_object"][key] = {"coverage": round(len(known) / len(agents), 3) if agents else None,
                                     "pairwise_agreement": round(agree / pairs, 3) if pairs else None,
                                     "answers": dict(sorted(_count(known.values()).items()))}
            cov = tot[f"coverage:{kind}.{fld}"]
            cov[0] += len(known); cov[1] += len(agents)
            if multi:
                n_ch = tot[f"choices:{kind}.{fld}"]
                n_ch[0] += sum(len(choices(x)) for x in known.values()); n_ch[1] += len(known)
    for k, (a, n) in sorted(tot.items()):
        if k.startswith("coverage:"):
            out["by_field"].setdefault(k[9:], {})["coverage"] = round(a / n, 3) if n else None
        elif k.startswith("jaccard:"):
            out["by_field"].setdefault(k[8:], {})["mean_jaccard"] = round(a / n, 3) if n else None
        elif k.startswith("choices:"):
            out["by_field"].setdefault(k[8:], {})["mean_choices_per_answer"] = round(a / n, 2) if n else None
        elif "." in k and k.split(".")[1] in set(PARCEL_FIELDS) | set(EVENT_FIELDS):
            out["by_field"].setdefault(k, {})["pairwise_agreement"] = round(a / n, 3) if n else None
            out["by_field"][k]["pairs"] = n
        else:
            out[f"agreement_{k}"] = round(a / n, 3) if n else None
            out[f"pairs_{k}"] = n
    return out


# Words that must appear in a conversation for an extracted fact to count as said.
_HOUR_WORDS = {6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "noon", 13: "one",
               14: "two", 15: "three", 16: "four", 17: "five", 18: "six", 19: "seven", 20: "eight", 21: "nine"}
_VALUE_WORDS = {
    ("use", "house"): ["house", "home", "casa", "dwelling", "residence", "palazzo", "soler"],
    ("use", "bottega"): ["shop", "workshop", "bottega", "bottegha"],
    ("use", "warehouse"): ["warehouse", "magazen", "magazzino", "storehouse", "store"],
    ("use", "school"): ["school", "scuola", "scola", "devotion"],
    ("vacant", "yes"): ["vacant", "empty", "vuota", "unoccupied", "unrented"],
    ("vacant", "no"): ["rented", "occupied", "inhabited", "lives", "tenant", "residence"],
    ("kind", "mass"): ["mass", "messa", "liturgy"],
    ("kind", "procession"): ["procession", "processione"],
    ("kind", "market"): ["market", "mercato"],
    ("kind", "fair"): ["fair", "fiera"],
}


def mention_supported(obj: str, fld: str, val: str, text: str, event_id: str) -> bool:
    """True when the conversation text itself states the extracted fact (symbolic check, no model).

    A model asked to write a conversation AND list its facts in one call can list facts nobody said
    (first real run: start_hour = the hour of the conversation, never spoken). Only facts found in the
    text enter the agents' memories. A parcel fact must be stated in a sentence that names the parcel id.
    """
    sentences = [x for x in re.split(r"(?<=[.!?;])\s+|\n", text.lower()) if x.strip()]
    if obj != event_id:
        sentences = [x for x in sentences if obj.lower() in x]
        if not sentences:
            return False
    return any(_stated(fld, val, x) for x in sentences)


def _stated(fld: str, val: str, t: str) -> bool:
    if fld == "location":
        return val.lower() in t or (val == "PARISH_CHURCH" and "church" in t)
    if fld == "start_hour":
        h = int(val)
        return bool(re.search(rf"(?<![\w-])0?{h}(?::00|h)?(?![\w-])", t)) or bool(
            re.search(rf"\b{_HOUR_WORDS[h]}\b", t))
    if val == "house_and_bottega":
        return _stated(fld, "house", t) and _stated(fld, "bottega", t)
    if "+" in val:                                    # multi-choice: every choice must be said
        return all(_stated(fld, v, t) for v in val.split("+"))
    words = _VALUE_WORDS.get((fld, val))
    return bool(words) and any(re.search(rf"\b{w}\b", t) for w in words)


def _count(vals) -> dict[str, int]:
    c: dict[str, int] = defaultdict(int)
    for x in vals:
        c[x] += 1
    return c
