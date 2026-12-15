"""Build an attested world for one parish from the 1740 Catastici.

Every agent attribute carries its provenance: "attested:<uid>" when a register
record states it, "synthesized" when a model supplies it. Nothing is synthesized
in the MVP; the field exists so the synthetic layer can be added without
changing the data model.

Each agent also gets a one-paragraph identity in natural language, as in
Park et al., Generative Agents (2023, arXiv:2304.03442): semicolon-separated
statements, including relationships to other agents. Here every statement is
written from the register (landlord, tenants, co-tenants, neighbours on the
same street), so the identity is attested, not invented.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict

import pandas as pd

# Trade words that the register appends to tenant names ("Alessandro Basi casariol").
OCCUPATIONS = {
    "murer": "mason", "casariol": "cheesemonger", "fenestrer": "window maker",
    "tentor": "dyer", "segretario": "secretary", "pievano": "parish priest",
    "sartor": "tailor", "calegher": "shoemaker", "forner": "baker",
    "pistor": "baker", "marangon": "carpenter", "barbier": "barber",
    "luganegher": "pork butcher", "fruttarol": "fruit seller", "botter": "cooper",
}
HOUSE_TOP = {"CASA", "MIXED"}
WORK_TOP = {"BOTTEGA", "MAGAZZINO", "MIXED", "INVIAMENTO", "TRAGHETTO"}
# Uses named in PP_Function_MID. A MIXED entry is not always a house with a shop ("Casa con orto" and "Magazen e
# mezadi" are MIXED), so whether it is a working premise is read from MID, never from TOP.
# DWELL_MID: the values the register itself files under TOP = CASA.
# WORK_MID: the values it files under a working TOP (first line), plus trade premises that occur only inside
# MIXED entries (bakery, boatyard, dye works, soap works, inn, tavern, wine store, bank, granary, theatre).
# Not a working use: ORTO, GIARDINO, TERRENO, CORTE, LOCO, CASINO, SCUOLA, OSPIZIO, CHIESA and the like.
DWELL_MID = {"CASA", "CASETTA", "APPARTAMENTO", "CAMERA", "PALAZZO", "MEZZANINA"}
WORK_MID = {"BOTTEGA", "VOLTA", "POSTO", "MAGAZZINO", "INVIAMENTO", "TRAGHETTO",
            "FORNO", "PISTORIA", "SQUERO", "TENTORIA", "SAONARIA", "LOCANDA", "OSTERIA", "ALBERGO", "CANEVA",
            "BASTION", "BANCO", "FONDACO", "GRANARO", "TEATRO"}
SELF_OCCUPIED = {"PROPRIA", "DOMINICALE", "RESIDENZA"}
NAME_STOP = {"e", "et", "di", "de", "del", "della", "dal", "fratelli", "fratello",
             "sorelle", "eredi", "nobil", "homo", "relicta", "relita", "quondam",
             "il", "la", "le", "sta", "uxorio", "nomine", "questa", "città", "citta"}
CHURCH = "PARISH_CHURCH"
OUTSIDE = "OUTSIDE_PARISH"


def _s(v) -> str | None:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    v = str(v).strip()
    return v or None


def split_occupation(name: str | None) -> tuple[str | None, str | None]:
    if not name:
        return None, None
    toks = name.split()
    if len(toks) > 1 and toks[-1].lower() in OCCUPATIONS:
        return " ".join(toks[:-1]), toks[-1].lower()
    return name, None


def name_tokens(name: str | None) -> set[str]:
    if not name:
        return set()
    toks = re.findall(r"[a-zà-ü']+", name.lower())
    return {t for t in toks if len(t) >= 4 and t not in NAME_STOP}


def norm_name(name: str | None) -> str:
    return " ".join(re.findall(r"[a-zà-ü']+", (name or "").lower()))


@dataclass
class Parcel:
    uid: str
    place: str | None
    function: str | None
    top: str | None
    props: list[str]
    rent: float | None
    rent_raw: str | None
    owner: str | None
    tenant: str | None
    trade: str | None
    x: float | None
    y: float | None
    # PP_Function_MID: every use named in the entry, e.g. "BOTTEGA,CASA". Finer than `top`, whose MIXED class
    # also holds "Casa con orto" and "Magazen e mezadi". Stored for verify.py (truth of `use`); never shown
    # to the agents, whose prompts keep the transcribed `function` only.
    mid: str | None = None

    @property
    def vacant(self) -> bool:
        return "VUOTA" in self.props

    @property
    def dwelling_use(self) -> bool:
        """True when somebody can live there; for MIXED entries this is decided on PP_Function_MID
        ("Botega e Magazen" is MIXED and is not a home)."""
        if self.top == "MIXED":
            return bool(DWELL_MID & set((self.mid or "").split(",")))
        return self.top in HOUSE_TOP

    @property
    def work_use(self) -> bool:
        """True when the entry names a working use; for MIXED entries this is decided on PP_Function_MID."""
        if self.top == "MIXED":
            return bool(WORK_MID & set((self.mid or "").split(",")))
        return self.top in WORK_TOP

    @property
    def private_house(self) -> bool:
        """A dwelling with no working use: under the access rule (2026-12-11) only its own household may be there."""
        return self.dwelling_use and not self.work_use

    def register_line(self) -> str:
        return (f"{self.uid} | {self.place or '-'} | {self.function or '-'} | "
                f"owner: {self.owner or '-'} | tenant: {self.tenant or '-'} | "
                f"rent: {self.rent_raw or '-'}")


@dataclass
class Agent:
    id: str
    name: str
    occupation: str | None
    home_uid: str | None          # None = lives outside the parish
    tenure: str                   # tenant | owner-occupier | shop tenant (non-resident)
    landlord: str | None
    rent: float | None
    workplaces: list[str] = field(default_factory=list)
    provenance: dict[str, str] = field(default_factory=dict)
    street: str | None = None     # register "place" of the home (or first workplace)
    relations: dict[str, list[str]] = field(default_factory=dict)
    identity: str = ""

    @property
    def attested(self) -> bool:
        return all(v.startswith("attested") for v in self.provenance.values())



@dataclass
class World:
    parish: str
    parcels: dict[str, Parcel]
    agents: list[Agent]
    locations: dict[str, tuple[float | None, float | None]]
    stats: dict[str, int]

    def agent(self, aid: str) -> Agent | None:
        return next((a for a in self.agents if a.id == aid), None)

    def directory(self) -> str:
        return "\n".join(f"{a.id} | {a.name} | home {a.home_uid or OUTSIDE}" for a in self.agents)

    def shared_context(self) -> str:
        """Identical for every agent of the parish: the whole register. Built once, sent or cached once."""
        reg = "\n".join(p.register_line() for p in self.parcels.values())
        return (f"=== LAND REGISTER 1740, PARISH OF {self.parish.upper()} ===\n{reg}\n"
                f"{CHURCH} | the parish church\n{OUTSIDE} | anywhere outside the parish\n\n"
                f"=== DIRECTORY OF INHABITANTS (attested) ===\n{self.directory()}\n")

    def known_parcels(self, agent: Agent) -> set[str]:
        """What one inhabitant plausibly knows first-hand: own parcels and the parcels of the same street."""
        own = set(agent.workplaces) | ({agent.home_uid} if agent.home_uid else set())
        streets = {self.parcels[u].place for u in own if u in self.parcels} - {None}
        return {p.uid for p in self.parcels.values() if p.uid in own or p.place in streets}

    # Access rule (2026-12-11, --access private): a private house is open only to its own household; working
    # premises are open to everyone from OPEN_FROM to OPEN_TO and to their own household or workers at any hour;
    # the church and the rest of the city are open at any hour. A model rule, not a register fact.
    OPEN_FROM, OPEN_TO = 8, 18

    def open_premises(self) -> list[str]:
        """Parcels where anyone may be during opening hours: every entry with a working use."""
        return [p.uid for p in self.parcels.values() if p.work_use]

    def may_enter(self, agent: Agent, location: str, hour: int | None) -> bool:
        p = self.parcels.get(location)
        if p is None:                                   # PARISH_CHURCH, OUTSIDE_PARISH or an unknown id (schedule check)
            return True
        own = location == agent.home_uid or location in agent.workplaces
        if own:
            return True
        if p.private_house:
            return False
        if p.work_use:
            return hour is None or self.OPEN_FROM <= hour <= self.OPEN_TO
        return True                                     # courtyards, gardens, schools: open

    def access_rule_text(self, agent: Agent) -> str:
        shops = ", ".join(self.open_premises()) or "none"
        home = f"your own home {agent.home_uid}" if agent.home_uid else "no house in the parish"
        return ("=== WHERE YOU MAY BE (access rule) ===\n"
                f"Private houses are open only to their own household: of all the houses you may be at {home}, "
                "and you may not enter or meet anyone at another house.\n"
                f"Shops, workshops and warehouses are open to everyone from {self.OPEN_FROM}:00 to {self.OPEN_TO}:00: "
                f"{shops}.\n{CHURCH} and {OUTSIDE} are open at any hour. Meet other people only at an open shop or "
                f"warehouse, or at {CHURCH}.\n")

    def local_context(self, *agents: Agent) -> str:
        """Register lines known first-hand by the given agent(s), plus the directory."""
        known = set().union(*(self.known_parcels(a) for a in agents))
        lines = [p.register_line() for p in self.parcels.values() if p.uid in known]
        return (f"=== REGISTER LINES KNOWN FIRST-HAND ({len(lines)} of {len(self.parcels)}) ===\n"
                + "\n".join(lines)
                + f"\n{CHURCH} | the parish church\n{OUTSIDE} | anywhere outside the parish\n"
                f"Other parcel ids exist in the parish, but you do not know what they are.\n\n"
                f"=== DIRECTORY OF INHABITANTS (attested) ===\n{self.directory()}\n")

    def to_json(self) -> dict:
        return {"parish": self.parish, "stats": self.stats,
                "agents": [asdict(a) | {"attested": a.attested} for a in self.agents],
                "parcels": [asdict(p) for p in self.parcels.values()]}


def _rent(raw: str | None) -> float | None:
    try:
        return float(raw.replace(",", ".")) if raw else None
    except ValueError:
        return None


def build_world(tsv_path: str, parish: str) -> World:
    df = pd.read_csv(tsv_path, sep="\t", dtype=str)
    sub = df[df["parish_std"] == parish]
    if sub.empty:
        raise SystemExit(f"Parish {parish!r} not found. Try one of: {sorted(df.parish_std.dropna().unique())[:10]}...")

    parcels: dict[str, Parcel] = {}
    for _, r in sub.iterrows():
        props = [p for p in (_s(r["PP_Function_PROPERTY"]) or "").split(",") if p]
        trade = _s(r["PP_Bottega_TRAD"]) or _s(r["PP_Bottega_STD"])
        parcels[r["uid"]] = Parcel(
            uid=r["uid"], place=_s(r["place"]), function=_s(r["function"]),
            top=_s(r["PP_Function_TOP"]), props=props,
            rent=_rent(_s(r["an_rendi"])), rent_raw=_s(r["an_rendi"]),
            owner=_s(r["owner_name"]), tenant=_s(r["ten_name"]), trade=trade,
            x=float(r["x"]) if _s(r["x"]) else None, y=float(r["y"]) if _s(r["y"]) else None,
            mid=_s(r["PP_Function_MID"]))

    agents: list[Agent] = []
    by_key: dict[str, Agent] = {}
    stats = {"records": len(parcels), "vacant_parcels": 0, "occupied_unknown_occupant": 0,
             "households_attested": 0, "non_resident_workers": 0}

    # 1. households: one per occupied house with an attested occupant
    for p in parcels.values():
        if not p.dwelling_use:
            continue
        if p.vacant:
            stats["vacant_parcels"] += 1
            continue
        if p.tenant:
            name, occ = split_occupation(p.tenant)
            tenure, landlord = "tenant", p.owner
        elif SELF_OCCUPIED & set(p.props) and p.owner:
            name, occ = split_occupation(p.owner)
            tenure, landlord = "owner-occupier", None
        else:
            stats["occupied_unknown_occupant"] += 1
            continue
        key = norm_name(name)
        if key in by_key:                      # same person holds two houses: keep first as home
            continue
        a = Agent(id=f"A{len(agents) + 1}", name=name, occupation=occ, home_uid=p.uid,
                  tenure=tenure, landlord=landlord, rent=p.rent if tenure == "tenant" else None,
                  provenance={"name": f"attested:{p.uid}", "home": f"attested:{p.uid}"},
                  street=p.place)
        if occ:
            a.provenance["occupation"] = f"attested:{p.uid}"
        if p.top == "MIXED" and p.work_use:           # house with a shop or store: home and workplace
            a.workplaces.append(p.uid)
            a.provenance[f"workplace:{p.uid}"] = f"attested:{p.uid}"
        agents.append(a)
        by_key[key] = a
        stats["households_attested"] += 1

    # 2. working premises: link to a resident when the tenant name matches, else a non-resident worker
    for p in parcels.values():
        if not p.work_use or p.dwelling_use or not p.tenant or p.vacant:   # lived-in premises were handled in 1
            continue
        name, occ = split_occupation(p.tenant)
        a = by_key.get(norm_name(name))
        if a:
            a.workplaces.append(p.uid)
            a.provenance[f"workplace:{p.uid}"] = f"attested:{p.uid}"
            continue
        a = Agent(id=f"A{len(agents) + 1}", name=name, occupation=occ, home_uid=None,
                  tenure="shop tenant (non-resident)", landlord=p.owner, rent=p.rent,
                  workplaces=[p.uid], provenance={"name": f"attested:{p.uid}",
                                                  f"workplace:{p.uid}": f"attested:{p.uid}"},
                  street=p.place)
        agents.append(a)
        by_key[norm_name(name)] = a
        stats["non_resident_workers"] += 1

    # locations: every parcel, the church (records "vicin alla Chiesa"), outside
    locations = {u: (p.x, p.y) for u, p in parcels.items()}
    church = [(p.x, p.y) for p in parcels.values() if p.place and "chiesa" in p.place.lower() and p.x]
    pts = church or [(p.x, p.y) for p in parcels.values() if p.x]
    locations[CHURCH] = (sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts)) if pts else (None, None)
    locations[OUTSIDE] = (None, None)

    stats["mixed_without_work_use"] = sum(p.top == "MIXED" and not p.work_use for p in parcels.values())
    stats["agents"] = len(agents)
    stats["agents_attested"] = sum(a.attested for a in agents)
    world = World(parish, parcels, agents, locations, stats)
    build_identities(world)
    stats["agents_with_relations"] = sum(any(a.relations.values()) for a in agents)
    return world


def _who(a: Agent) -> str:
    return f"{a.id} ({a.name})"


def build_identities(world: World, cap: int = 6) -> None:
    """Relations from the register only: landlord, tenants, co-tenants of one landlord, street neighbours."""
    by_name = {norm_name(a.name): a for a in world.agents}
    by_landlord: dict[str, list[Agent]] = {}
    by_street: dict[str, list[Agent]] = {}
    for a in world.agents:
        if a.landlord:
            by_landlord.setdefault(norm_name(a.landlord), []).append(a)
        if a.street:
            by_street.setdefault(a.street, []).append(a)

    for a in world.agents:
        rel: dict[str, list[str]] = {}
        if a.landlord and (l := by_name.get(norm_name(a.landlord))) and l is not a:
            rel["landlord"] = [l.id]
        rel["tenants"] = [t.id for t in by_landlord.get(norm_name(a.name), []) if t is not a][:cap]
        if a.landlord:
            rel["co_tenants"] = [t.id for t in by_landlord.get(norm_name(a.landlord), []) if t is not a][:cap]
        if a.street:
            rel["neighbours"] = [n.id for n in by_street.get(a.street, []) if n is not a][:cap]
        a.relations = {k: v for k, v in rel.items() if v}

        ag = {x.id: x for x in world.agents}
        # 2026-12-15 (B's identity audit): a non-resident worker is not "an inhabitant of the parish".
        parts = [f"{a.name} is an inhabitant of the parish of {world.parish}, Venice, in 1740" if a.home_uid else
                 f"{a.name} works in the parish of {world.parish}, Venice, in 1740, and lives outside it"]
        if a.occupation:
            parts.append(f"the register names {a.name} as {a.occupation} ({OCCUPATIONS.get(a.occupation, '')})")
        if a.home_uid:
            p = world.parcels[a.home_uid]
            held = (f"rented from {a.landlord}" + (f" for a recorded annual rent of {a.rent:g}" if a.rent else "")
                    if a.tenure == "tenant" else "held by the household itself")
            parts.append(f"{a.name} lives in {p.uid} ({p.function or 'house'}, {p.place or 'no street given'}), {held}")
        for u in a.workplaces:
            if u != a.home_uid:
                w = world.parcels[u]
                parts.append(f"{a.name} rents {u} ({w.function or 'premises'}, {w.place or '-'}) as working premises")
        if "landlord" in a.relations:
            parts.append(f"the landlord, {_who(ag[a.relations['landlord'][0]])}, also lives in the parish")
        if "tenants" in a.relations:
            parts.append(f"{a.name} lets property to " + ", ".join(_who(ag[i]) for i in a.relations["tenants"]))
        if "co_tenants" in a.relations:
            parts.append(f"{a.name} has the same landlord as " + ", ".join(_who(ag[i]) for i in a.relations["co_tenants"]))
        if "neighbours" in a.relations:
            parts.append(f"neighbours on {a.street}: " + ", ".join(_who(ag[i]) for i in a.relations["neighbours"]))
        a.identity = "; ".join(parts) + "."
