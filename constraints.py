"""Checks that need no language model.

Three layers, reported separately:
  schedule    - the output is a well-formed day (every hour once, known places and people)
  register    - claims about parcels, judged against the 1740 record
  inter-agent - agents agree with each other (meetings are mutual, shared facts coincide)
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, asdict

from world import World, Agent, name_tokens, CHURCH, OUTSIDE

HOURS = list(range(6, 22))            # 06:00 .. 21:00, one slot per hour
FIELDS = {"occupant", "trade", "rent", "owner", "vacant"}


@dataclass
class Violation:
    agent_id: str
    layer: str
    kind: str
    hour: int | None
    detail: str

    def as_dict(self) -> dict:
        return asdict(self)


def verdict(claim: dict, world: World) -> tuple[str, str]:
    """supported | contradicted | unverifiable, with a reason."""
    about, fld, val = claim.get("about"), claim.get("field"), str(claim.get("value", "")).strip()
    p = world.parcels.get(about)
    if p is None:
        return "unverifiable", f"{about} is not a register parcel"
    if fld not in FIELDS:
        return "unverifiable", f"field {fld!r} is not checkable"
    if fld == "vacant":
        said = val.lower() in {"yes", "true", "vacant", "vuota"}
        return ("supported" if said == p.vacant else "contradicted"), f"register vacant={p.vacant}"
    if fld == "rent":
        try:
            v = float(val.replace(",", "."))
        except ValueError:
            return "unverifiable", "rent value not numeric"
        if p.rent is None:
            return "unverifiable", f"register rent {p.rent_raw!r}"
        return ("supported" if abs(v - p.rent) < 0.5 else "contradicted"), f"register rent {p.rent:g}"
    if fld == "owner":
        if not p.owner:
            return "unverifiable", "no owner recorded"
        ok = name_tokens(val) & name_tokens(p.owner)
        return ("supported" if ok else "contradicted"), f"register owner {p.owner}"
    if fld == "occupant":
        if p.vacant:
            return "contradicted", "register marks the parcel vacant"
        who = p.tenant or (p.owner if {"PROPRIA", "DOMINICALE", "RESIDENZA"} & set(p.props) else None)
        if not who:
            return "unverifiable", "no occupant recorded"
        ok = name_tokens(val) & name_tokens(who)
        return ("supported" if ok else "contradicted"), f"register occupant {who}"
    # trade
    text = " ".join(filter(None, [p.function, p.trade])).lower()
    if not text:
        return "unverifiable", "no function recorded"
    words = {w for w in val.lower().replace(",", " ").split() if len(w) > 3}
    if any(w in text for w in words):
        return "supported", f"register function {p.function!r}"
    if p.top in {"BOTTEGA", "MAGAZZINO"} and (p.trade or " da " in text):
        return "contradicted", f"register function {p.function!r}"
    return "unverifiable", f"register function {p.function!r} names no trade"


def check_schedule(sched: dict, agent: Agent, world: World) -> tuple[list[Violation], list[dict]]:
    """Returns violations and the judged claims of one agent-day."""
    v: list[Violation] = []
    judged: list[dict] = []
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
        for c in s.get("claims", []) or []:
            res, why = verdict(c, world)
            judged.append({"agent_id": agent.id, "hour": h, **c, "verdict": res, "reason": why})
            if res == "contradicted":
                v.append(Violation(agent.id, "register", f"contradicts_{c.get('field')}", h,
                                   f"{c.get('about')} {c.get('field')}={c.get('value')!r}; {why}"))
    # model rule, not a register fact: a resident starts and ends the day at home
    if agent.home_uid:
        for h in (HOURS[0], HOURS[-1]):
            s = next((s for s in slots if s.get("hour") == h), None)
            if s and s.get("location") != agent.home_uid:
                v.append(Violation(agent.id, "rule", "not_home_at_night", h, str(s.get("location"))))
    return v, judged


def _consistent(a: str, b: str) -> bool:
    try:
        return abs(float(a) - float(b)) < 0.5
    except ValueError:
        ta, tb = name_tokens(a) | {a.lower()}, name_tokens(b) | {b.lower()}
        return bool(ta & tb)


def check_inter_agent(schedules: dict[str, dict]) -> tuple[list[Violation], dict]:
    v: list[Violation] = []
    slot = {(aid, s.get("hour")): s for aid, sc in schedules.items() for s in sc.get("slots", [])}
    declared = mutual = 0
    for (aid, h), s in slot.items():
        for b in s.get("meets", []) or []:
            if b == aid:
                continue
            declared += 1
            other = slot.get((b, h))
            if other and other.get("location") == s.get("location") and aid in (other.get("meets") or []):
                mutual += 1
            else:
                where = other.get("location") if other else "no slot"
                v.append(Violation(aid, "inter-agent", "meeting_not_mutual", h,
                                   f"meets {b} at {s.get('location')}; {b} is at {where}"))
    facts: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)
    for aid, sc in schedules.items():
        for s in sc.get("slots", []):
            for c in s.get("claims", []) or []:
                if c.get("about") not in (CHURCH, OUTSIDE):
                    facts[(c.get("about"), c.get("field"))].append((aid, str(c.get("value", ""))))
    conflicts = 0
    for (about, fld), vals in facts.items():
        for i in range(len(vals)):
            for j in range(i + 1, len(vals)):
                if vals[i][0] != vals[j][0] and not _consistent(vals[i][1], vals[j][1]):
                    conflicts += 1
                    v.append(Violation(vals[i][0], "inter-agent", "fact_conflict", None,
                                       f"{about}.{fld}: {vals[i][1]!r} vs {vals[j][0]} {vals[j][1]!r}"))
    return v, {"meetings_declared": declared, "meetings_mutual": mutual,
               "meeting_mutual_rate": round(mutual / declared, 3) if declared else None,
               "fact_conflicts": conflicts}
