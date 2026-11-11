#!/usr/bin/env python3
"""How parcel facts, true and false, travel through conversations in one simulated day.

For every run with conversations, follows each parcel fact that entered memory (facts_in_memory in
dialogues.json) through three steps and checks it against the register truth table:

  said      the fact entered both agents' memory in a conversation; who said it first (by the transcript line
            that names the parcel), and whether the parcel was first-hand knowledge for the speaker
  absorbed  a hearer for whom the parcel was NOT first-hand gave that value in the interview
            (provenance "heard" in interviews.json)
  passed on the hearer repeated the fact in a later conversation with a third agent

A fact is false when its value contradicts the truth table (components of house_and_bottega/composite count
as partial, not false). Objects with different values in different conversations of the same run are contested.

    python spread.py results/*                   # every published run
    python spread.py --truth validation/truth_table.csv --out results/spread.md results/* runs/*
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path


def load_truth(path: Path) -> dict[str, dict]:
    with open(path, encoding="utf-8-sig") as f:
        return {r["uid"]: r for r in csv.DictReader(f)}


def judge(truth: dict[str, dict], obj: str, fld: str, val: str) -> str:
    r = truth.get(obj)
    if not r:
        return "no_truth"
    if fld == "use":
        t = r.get("proposed_use_truth") or r.get("use_truth")
        if not t or t == "no_truth":
            return "no_truth"
        if val == t:
            return "true"
        comps = (r.get("components") or "").replace("|", ",").split(",")
        return "partial" if val in comps else "false"
    if fld == "vacant":
        t = r.get("proposed_vacant_truth") or r.get("vacant_truth")
        return "no_truth" if not t else ("true" if val == t else "false")
    return "no_truth"


def known_parcels(world: dict, agent: dict) -> set[str]:
    parcels = {p["uid"]: p for p in world["parcels"]}
    own = set(agent.get("workplaces") or []) | ({agent["home_uid"]} if agent.get("home_uid") else set())
    streets = {parcels[u].get("place") for u in own if u in parcels} - {None}
    return {u for u, p in parcels.items() if u in own or p.get("place") in streets}


KEYWORDS = {                                  # words in the transcript that carry each closed value
    "bottega": ("bottega", "botega", "shop", "workshop", "counter"),
    "warehouse": ("magazen", "magazzino", "warehouse", "storehouse"),
    "house": ("casa", "house", "home", "dwelling", "palazzo"),
    "house_and_bottega": ("casa e bottega", "house and shop", "house and bottega", "shop below", "live above"),
    "school": ("scuola", "school"),
    "yes": ("vuota", "vacant", "empty", "unoccupied"),
    "no": ("occupied", "let to", "lives", "tenant"),
}


def who_said(d: dict, obj: str, val: str) -> str | None:
    """The speaker of the first line that names the parcel together with a word carrying the value;
    failing that, the first line that names the parcel."""
    naming = [l for l in (d.get("lines") or []) if obj in (l.get("text") or "")]
    for line in naming:
        text = (line.get("text") or "").lower()
        if any(k in text for k in KEYWORDS.get(val, (val,))):
            return line.get("speaker")
    return naming[0].get("speaker") if naming else None


def analyse(run: Path, truth: dict[str, dict]) -> dict | None:
    mp = run / "metrics.json"
    if not mp.exists() or not (run / "dialogues.json").exists():
        return None
    metrics = json.loads(mp.read_text())
    dialogues = json.loads((run / "dialogues.json").read_text())
    if not dialogues or not any("facts_in_memory" in d for d in dialogues):
        return None
    world = json.loads((run / "world.json").read_text())
    interviews = json.loads((run / "interviews.json").read_text())
    provenance = interviews.get("provenance", {})
    shared = metrics["factors"]["knowledge"] == "shared"
    agents = {a["id"]: a for a in world["agents"]}
    all_parcels = {p["uid"] for p in world["parcels"]}
    first_hand = {aid: (all_parcels if shared else known_parcels(world, a)) for aid, a in agents.items()}
    dialogues = sorted(dialogues, key=lambda d: d["hour"])

    facts = []                                          # one record per (dialogue, parcel fact)
    values_by_obj: dict[tuple[str, str], set[str]] = defaultdict(set)
    for i, d in enumerate(dialogues):
        for fact in d.get("facts_in_memory") or []:
            obj, rest = fact.split(" ", 1)
            fld, val = rest.split("=", 1)
            if not obj.startswith(("BLD", "FAN")) and obj not in all_parcels:
                continue
            speaker = who_said(d, obj, val)
            parties = [d["a"], d["b"]]
            hearers = [x for x in parties if obj not in first_hand.get(x, set())]
            rec = {"hour": d["hour"], "pair": f"{d['a']}|{d['b']}", "object": obj, "field": fld, "value": val,
                   "verdict": judge(truth, obj, fld, val), "speaker": speaker,
                   "speaker_first_hand": (obj in first_hand.get(speaker, set())) if speaker else None,
                   "hearers": hearers, "absorbed_by": [], "passed_on": []}
            for h in hearers:
                ans = interviews["answers"].get(h, {}).get(obj, {}).get(fld)
                prov = provenance.get(h, {}).get(obj, {}).get(fld)
                if ans == val and prov == "heard":
                    rec["absorbed_by"].append(h)
                for later in dialogues[i + 1:]:
                    if h in (later["a"], later["b"]) and fact in (later.get("facts_in_memory") or []):
                        third = later["b"] if later["a"] == h else later["a"]
                        if third not in parties:
                            rec["passed_on"].append({"by": h, "to": third, "hour": later["hour"]})
            values_by_obj[(obj, fld)].add(val)
            facts.append(rec)

    contested = {f"{o} {f}": sorted(v) for (o, f), v in values_by_obj.items() if len(v) > 1}
    false = [r for r in facts if r["verdict"] == "false"]
    return {
        "run": run.name, "factors": metrics["factors"], "agents_run": metrics["population"].get("agents_run"),
        "conversations": len(dialogues),
        "parcel_facts_said": len(facts),
        "false_facts_said": len(false),
        "false_facts_absorbed": sum(1 for r in false if r["absorbed_by"]),
        "false_facts_passed_on": sum(1 for r in false if r["passed_on"]),
        "true_facts_absorbed": sum(1 for r in facts if r["verdict"] == "true" and r["absorbed_by"]),
        "facts_with_hearer": sum(1 for r in facts if r["hearers"]),
        "contested_objects": contested,
        "facts": facts,
    }


def fmt_fact(r: dict) -> str:
    who = f"{r['speaker']} ({'first-hand' if r['speaker_first_hand'] else 'not first-hand'})" if r["speaker"] else "unclear"
    out = f"{r['hour']:02d}:00 {r['pair']} · {r['object']} {r['field']}={r['value']} · {r['verdict']} · said by {who}"
    if r["hearers"]:
        out += f" · heard by {', '.join(r['hearers'])}"
    if r["absorbed_by"]:
        out += f" · absorbed by {', '.join(r['absorbed_by'])}"
    if r["passed_on"]:
        out += " · passed on " + ", ".join(f"{p['by']}→{p['to']} at {p['hour']:02d}:00" for p in r["passed_on"])
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--truth", default="validation/truth_table.csv")
    ap.add_argument("--out", help="write markdown here")
    ap.add_argument("--json", help="write the full records here")
    args = ap.parse_args()
    truth = load_truth(Path(args.truth))

    results = [r for r in (analyse(Path(p), truth) for p in args.runs) if r]
    lines = ["# How facts travel through conversations\n",
             "| run | agents | conv. | parcel facts said | with a hearer | false said | false absorbed | false passed on | true absorbed | contested |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        lines.append(f"| {r['run']} | {r['agents_run']} | {r['conversations']} | {r['parcel_facts_said']} | {r['facts_with_hearer']} | "
                     f"{r['false_facts_said']} | {r['false_facts_absorbed']} | {r['false_facts_passed_on']} | {r['true_facts_absorbed']} | "
                     f"{len(r['contested_objects'])} |")
    lines.append("\n'With a hearer' = at least one party did not know the parcel first-hand, so the fact could travel. "
                 "'Absorbed' = that hearer gave the value in the interview with provenance heard.\n")
    for r in results:
        interesting = [f for f in r["facts"] if f["verdict"] == "false" or f["absorbed_by"] or f["passed_on"]]
        if not interesting and not r["contested_objects"]:
            continue
        lines.append(f"## {r['run']}\n")
        for f in interesting:
            lines.append(f"- {fmt_fact(f)}")
        for obj, vals in r["contested_objects"].items():
            lines.append(f"- contested: {obj} was said to be {' and '.join(vals)} in different conversations")
        lines.append("")
    text = "\n".join(lines)
    if args.out:
        Path(args.out).write_text(text)
        print(f"wrote {args.out}")
    else:
        print(text)
    if args.json:
        Path(args.json).write_text(json.dumps(results, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
