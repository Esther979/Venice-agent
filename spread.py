#!/usr/bin/env python3
"""How parcel facts, true and false, travel through conversations in one simulated day.

For every run with conversations, follows each parcel fact that entered memory (facts_in_memory in
dialogues.json) through three steps and checks it against the register truth table:

  said      the fact entered both agents' memory in a conversation; who said it first (by the transcript line
            that names the parcel together with a word carrying the value), and where the speaker had it from
            (origin, below)
  absorbed  a hearer for whom the parcel was NOT first-hand gave that value in the interview
            (provenance "heard" in interviews.json)
  passed on the hearer repeated the fact in a later conversation with a third agent (two hops in one day):
            the hearer must be the speaker of that later line (since 2026-12-15; before, a fact the third agent
            said itself was miscounted as passed on)

A fact is false when its value contradicts the truth table (components of house_and_bottega/composite count
as partial, not false). Objects with different values in different conversations of the same run are contested.

Origin of a fact, the entry point of an error (2026-12-11, after the mid-term review):
  first_hand          the speaker knows the parcel from its own register lines and said the register's value
  first_hand_misread  the speaker knows the parcel first-hand and said a false value (the model misread its
                      own register line, e.g. "Magazen da Salumi" said as a shop)
  hearsay             the speaker did not know the parcel first-hand and had the fact in memory from an earlier
                      conversation of the day
  speaker_guess       the speaker did not know the parcel first-hand and had not heard of it either
  extraction_error    no transcript line that names the parcel carries a word for the value: the value was
                      written into memory by the fact-extraction step, not said by anyone
  unclear             no line names the parcel

The misinformation block of a run (also written into metrics.json with --write-metrics) holds the counts the
report uses: false-fact rate, absorption of false vs true facts, fidelity, contamination (contradicted
interview answers that were heard), two-hop spread, corrections, conversation places and seat concentration.

    python spread.py results/*                   # every published run
    python spread.py --truth validation/truth_table.csv --out results/spread.md results/* runs/*
    python spread.py --write-metrics results/*   # add the misinformation block to each run's metrics.json
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from constraints import _stated
from world import DWELL_MID, WORK_MID, HOUSE_TOP, WORK_TOP, CHURCH, OUTSIDE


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
        if t == "composite" and val == "house_and_bottega" and set(comps) == {"house", "bottega"}:
            return "true"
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


def place_kind(world: dict, loc: str) -> str:
    """house (dwelling only) | work (any working use) | church | outside | other, from world.json's parcels,
    with the same MID logic as world.Parcel."""
    if loc == CHURCH:
        return "church"
    if loc == OUTSIDE:
        return "outside"
    p = next((x for x in world["parcels"] if x["uid"] == loc), None)
    if not p:
        return "other"
    mids = set((p.get("mid") or "").split(","))
    dwell = bool(DWELL_MID & mids) if p.get("top") == "MIXED" else p.get("top") in HOUSE_TOP
    work = bool(WORK_MID & mids) if p.get("top") == "MIXED" else p.get("top") in WORK_TOP
    return "work" if work else ("house" if dwell else "other")


def who_said(d: dict, obj: str, fld: str, val: str) -> tuple[str | None, bool]:
    """(speaker, value_in_words): the speaker of the first line that names the parcel together with a word
    carrying the value (the same word lists run_day.py uses to admit a fact into memory, constraints._stated);
    failing that, the first line that names the parcel and value_in_words=False."""
    naming = [l for l in (d.get("lines") or []) if obj in (l.get("text") or "")]
    for line in naming:
        if _stated(fld, val, (line.get("text") or "").lower()):
            return line.get("speaker"), True
    return (naming[0].get("speaker"), False) if naming else (None, False)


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
    answers = interviews["answers"]
    shared = metrics["factors"]["knowledge"] == "shared"
    agents = {a["id"]: a for a in world["agents"]}
    all_parcels = {p["uid"] for p in world["parcels"]}
    first_hand = {aid: (all_parcels if shared else known_parcels(world, a)) for aid, a in agents.items()}
    dialogues = sorted(dialogues, key=lambda d: d["hour"])

    facts = []                                          # one record per (dialogue, parcel fact)
    values_by_obj: dict[tuple[str, str], set[str]] = defaultdict(set)
    heard_before: dict[str, dict[tuple[str, str], str]] = defaultdict(dict)   # agent -> facts heard in earlier dialogues
    seats: Counter = Counter()
    places: Counter = Counter()
    for i, d in enumerate(dialogues):
        parties = [d["a"], d["b"]]
        seats.update(parties)
        places[place_kind(world, d.get("location"))] += 1
        dfacts = [f for f in (d.get("facts_in_memory") or []) if f.split(" ", 1)[0] in all_parcels]
        for fact in d.get("facts_in_memory") or []:
            obj, rest = fact.split(" ", 1)
            fld, val = rest.split("=", 1)
            if obj not in all_parcels:
                continue
            speaker, in_words = who_said(d, obj, fld, val)
            verdict = judge(truth, obj, fld, val)
            sp_fh = (obj in first_hand.get(speaker, set())) if speaker else None
            if speaker is None:
                origin = "unclear"
            elif not in_words:
                origin = "extraction_error"
            elif sp_fh:
                origin = "first_hand_misread" if verdict == "false" else "first_hand"
            elif (obj, fld) in heard_before[speaker]:
                origin = "hearsay"
            else:
                origin = "speaker_guess"
            hearers = [x for x in parties if obj not in first_hand.get(x, set())]
            rec = {"hour": d["hour"], "pair": f"{d['a']}|{d['b']}", "location": d.get("location"),
                   "object": obj, "field": fld, "value": val, "verdict": verdict, "speaker": speaker,
                   "speaker_first_hand": sp_fh, "origin": origin, "dialogue_facts": len(dfacts),
                   "hearers": hearers, "absorbed_by": [], "passed_on": [], "co_mentioned": [], "heard_truth_later": [],
                   "answered_truth": []}
            for h in hearers:
                ans = answers.get(h, {}).get(obj, {}).get(fld)
                prov = provenance.get(h, {}).get(obj, {}).get(fld)
                if ans == val and prov == "heard":
                    rec["absorbed_by"].append(h)
                for later in dialogues[i + 1:]:
                    if h not in (later["a"], later["b"]):
                        continue
                    third = later["b"] if later["a"] == h else later["a"]
                    if fact in (later.get("facts_in_memory") or []) and third not in parties:
                        # 2026-12-15 (C's check of the transcripts): a fact that reappears is passed on only if the
                        # hearer is the one who says it; when the third agent says it (its own first-hand parcel,
                        # typically) the hearer merely listened twice. Counted apart as "co-mentioned".
                        later_speaker, _ = who_said(later, obj, fld, val)
                        if later_speaker == h:
                            rec["passed_on"].append({"by": h, "to": third, "hour": later["hour"]})
                        else:
                            rec["co_mentioned"].append({"with": third, "hour": later["hour"], "said_by": later_speaker})
                    if verdict == "false":                        # a correction: the true value reached the hearer later
                        for f2 in later.get("facts_in_memory") or []:
                            o2, r2 = f2.split(" ", 1); f2d, v2 = r2.split("=", 1)
                            if o2 == obj and f2d == fld and judge(truth, obj, fld, v2) == "true":
                                rec["heard_truth_later"].append({"from": third, "hour": later["hour"]})
                if verdict == "false" and ans is not None and judge(truth, obj, fld, ans) == "true":
                    rec["answered_truth"].append(h)
            values_by_obj[(obj, fld)].add(val)
            facts.append(rec)
        for x in parties:                                          # what both carry into the next conversation
            for fact in dfacts:
                obj, rest = fact.split(" ", 1); fld, val = rest.split("=", 1)
                heard_before[x][(obj, fld)] = val

    # interview answers against the truth table: where the contradicted ones come from
    contradicted = Counter()
    n_answers = 0
    for aid, got in answers.items():
        for obj, flds in got.items():
            if obj not in all_parcels:
                continue
            for fld, val in flds.items():
                if val == "unknown":
                    continue
                n_answers += 1
                if judge(truth, obj, fld, val) == "false":
                    contradicted[provenance.get(aid, {}).get(obj, {}).get(fld, "unknown")] += 1

    contested = {f"{o} {f}": sorted(v) for (o, f), v in values_by_obj.items() if len(v) > 1}
    false = [r for r in facts if r["verdict"] == "false"]
    true = [r for r in facts if r["verdict"] == "true"]
    with_hearer = [r for r in facts if r["hearers"]]
    false_wh = [r for r in false if r["hearers"]]
    true_wh = [r for r in true if r["hearers"]]
    prov = (metrics.get("answer_provenance") or {}).get("parcel", {})
    heard_n, heard_ok = prov.get("heard"), prov.get("heard_matches_heard_value")
    n_seats = sum(seats.values())
    top3 = sum(n for _, n in seats.most_common(3))
    misinformation = {
        "parcel_facts_said": len(facts),
        "facts_with_hearer": len(with_hearer),
        "false_facts_said": len(false),
        "false_facts_with_hearer": len(false_wh),
        "false_fact_rate_among_heard": round(len(false_wh) / len(with_hearer), 3) if with_hearer else None,
        "false_facts_absorbed": sum(1 for r in false if r["absorbed_by"]),
        "true_facts_absorbed": sum(1 for r in true if r["absorbed_by"]),
        "false_absorption_rate": round(sum(1 for r in false_wh if r["absorbed_by"]) / len(false_wh), 3) if false_wh else None,
        "true_absorption_rate": round(sum(1 for r in true_wh if r["absorbed_by"]) / len(true_wh), 3) if true_wh else None,
        "fidelity": round(heard_ok / heard_n, 3) if heard_n else None,
        "heard_answers": heard_n,
        "origin": dict(Counter(r["origin"] for r in facts)),
        "false_origin": dict(Counter(r["origin"] for r in false)),
        "contradicted_answers": sum(contradicted.values()),
        "contradicted_by_provenance": dict(contradicted),
        "contamination_share": round(contradicted["heard"] / sum(contradicted.values()), 3) if contradicted else None,
        "answers_checked": n_answers,
        "two_hop": sum(len(r["passed_on"]) for r in facts),
        "false_two_hop": sum(len(r["passed_on"]) for r in false),
        "corrections": {"false_facts_with_hearer": len(false_wh),
                        "hearer_heard_truth_later": sum(1 for r in false_wh if r["heard_truth_later"]),
                        "hearer_answered_truth": sum(1 for r in false_wh if r["answered_truth"])},
        "contested_objects": len(contested),
        "conversation_places": dict(places),
        "conversations_at_open_places": round((places["work"] + places["church"]) / len(dialogues), 3) if dialogues else None,
        "seats_top3_share": round(top3 / n_seats, 3) if n_seats else None,
        "seats_by_agent": dict(seats.most_common()),
    }
    return {
        "run": run.name, "factors": metrics["factors"], "agents_run": metrics["population"].get("agents_run"),
        "conversations": len(dialogues),
        "parcel_facts_said": len(facts),
        "false_facts_said": len(false),
        "false_facts_absorbed": misinformation["false_facts_absorbed"],
        "false_facts_passed_on": sum(1 for r in false if r["passed_on"]),
        "true_facts_absorbed": misinformation["true_facts_absorbed"],
        "facts_with_hearer": len(with_hearer),
        "contested_objects": contested,
        "misinformation": misinformation,
        "facts": facts,
    }


def volume_table(results: list[dict]) -> list[dict]:
    """Information volume, observational: facts that entered memory per conversation, binned, against the
    false-fact rate and the absorption rate of those facts (facts with a hearer only)."""
    bins = {"1 fact": (1, 1), "2 facts": (2, 2), "3 or more": (3, 10 ** 6)}
    rows = []
    for name, (lo, hi) in bins.items():
        fs = [f for r in results for f in r["facts"] if f["hearers"] and lo <= f["dialogue_facts"] <= hi]
        convs = {(r["run"], f["pair"], f["hour"]) for r in results for f in r["facts"] if lo <= f["dialogue_facts"] <= hi}
        false = [f for f in fs if f["verdict"] == "false"]
        rows.append({"bin": name, "conversations": len(convs), "facts_with_hearer": len(fs),
                     "false_rate": round(len(false) / len(fs), 3) if fs else None,
                     "absorption_rate": round(sum(1 for f in fs if f["absorbed_by"]) / len(fs), 3) if fs else None,
                     "false_absorbed": sum(1 for f in false if f["absorbed_by"])})
    return rows


def fmt_fact(r: dict) -> str:
    who = f"{r['speaker']} ({r['origin']})" if r["speaker"] else "unclear"
    out = f"{r['hour']:02d}:00 {r['pair']} at {r['location']} · {r['object']} {r['field']}={r['value']} · {r['verdict']} · said by {who}"
    if r["hearers"]:
        out += f" · heard by {', '.join(r['hearers'])}"
    if r["absorbed_by"]:
        out += f" · absorbed by {', '.join(r['absorbed_by'])}"
    if r["passed_on"]:
        out += " · passed on " + ", ".join(f"{p['by']}→{p['to']} at {p['hour']:02d}:00" for p in r["passed_on"])
    if r["heard_truth_later"]:
        out += " · hearer heard the true value later from " + ", ".join(f"{p['from']} at {p['hour']:02d}:00" for p in r["heard_truth_later"])
    if r["answered_truth"]:
        out += f" · corrected in the interview: {', '.join(r['answered_truth'])}"
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--truth", default="validation/truth_table.csv")
    ap.add_argument("--out", help="write markdown here")
    ap.add_argument("--json", help="write the full records here")
    ap.add_argument("--write-metrics", action="store_true", help="store the misinformation block in each run's metrics.json")
    args = ap.parse_args()
    truth = load_truth(Path(args.truth))

    results = [r for r in (analyse(Path(p), truth) for p in args.runs) if r]
    if args.write_metrics:
        for r in results:
            p = next(Path(d) / "metrics.json" for d in args.runs if Path(d).name == r["run"])
            m = json.loads(p.read_text())
            m["misinformation"] = r["misinformation"]
            p.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"misinformation block written into {len(results)} metrics.json files")
    lines = ["# How facts travel through conversations\n",
             "| run | agents | conv. | parcel facts said | with a hearer | false said | false absorbed | false passed on | true absorbed | contested | 2-hop | at open places | top-3 seat share |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        mi = r["misinformation"]
        lines.append(f"| {r['run']} | {r['agents_run']} | {r['conversations']} | {r['parcel_facts_said']} | {r['facts_with_hearer']} | "
                     f"{r['false_facts_said']} | {r['false_facts_absorbed']} | {r['false_facts_passed_on']} | {r['true_facts_absorbed']} | "
                     f"{len(r['contested_objects'])} | {mi['two_hop']} | {mi['conversations_at_open_places']} | {mi['seats_top3_share']} |")
    lines.append("\n'With a hearer' = at least one party did not know the parcel first-hand, so the fact could travel. "
                 "'Absorbed' = that hearer gave the value in the interview with provenance heard. '2-hop' = a hearer repeated "
                 "the fact to a third agent later in the day.\n")
    lines += ["## Where false facts enter\n",
              "| run | first_hand | first_hand_misread | hearsay | speaker_guess | extraction_error | unclear | false facts by origin | contradicted answers by provenance | contamination share |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        mi = r["misinformation"]; o = mi["origin"]
        lines.append("| " + " | ".join([r["run"]] + [str(o.get(k, 0)) for k in ("first_hand", "first_hand_misread", "hearsay", "speaker_guess", "extraction_error", "unclear")]
                                        + [json.dumps(mi["false_origin"]), json.dumps(mi["contradicted_by_provenance"]), str(mi["contamination_share"])]) + " |")
    lines.append("\nOrigin = where the speaker had the fact from (see the module docstring). Contamination share = "
                 "contradicted interview answers whose provenance is heard, over all contradicted answers: how much of "
                 "the error in the interviews came through conversations rather than from first-hand misreading or guessing.\n")
    vt = volume_table(results)
    lines += ["## Information volume (observational)\n",
              "| facts entering memory per conversation | conversations | facts with a hearer | false-fact rate | absorption rate | false absorbed |",
              "|---|---|---|---|---|---|"]
    lines += [f"| {v['bin']} | {v['conversations']} | {v['facts_with_hearer']} | {v['false_rate']} | {v['absorption_rate']} | {v['false_absorbed']} |" for v in vt]
    lines.append("")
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
