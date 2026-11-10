#!/usr/bin/env python3
"""Add answer provenance (first_hand / heard / guess) to runs made before run_day.py v13 wrote it.

Rebuilds exactly what run_day.py now computes at the end of the interview phase, from the run's own files:
first-hand parcels from world.json (own home, workplaces and the parcels of the same street; the whole register
in shared mode), heard facts from facts_in_memory in dialogues.json. Writes `provenance` into interviews.json and
`answer_provenance` into metrics.json; runs that already have them are left alone unless --force.

    python backfill_provenance.py results/* runs/*
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path


def known_parcels(world: dict, agent: dict) -> set[str]:
    parcels = {p["uid"]: p for p in world["parcels"]}
    own = set(agent.get("workplaces") or []) | ({agent["home_uid"]} if agent.get("home_uid") else set())
    streets = {parcels[u].get("place") for u in own if u in parcels} - {None}
    return {u for u, p in parcels.items() if u in own or p.get("place") in streets}


def heard_facts(dialogues: list[dict]) -> dict[str, dict[tuple[str, str], str]]:
    heard: dict[str, dict[tuple[str, str], str]] = {}
    for d in dialogues:
        for fact in d.get("facts_in_memory") or []:
            obj, rest = fact.split(" ", 1)
            fld, val = rest.split("=", 1)
            for x in (d["a"], d["b"]):
                heard.setdefault(x, {})[(obj, fld)] = val
    return heard


def backfill(run: Path, force: bool = False) -> str:
    mp, ip = run / "metrics.json", run / "interviews.json"
    if not mp.exists() or not ip.exists():
        return "skipped: no metrics/interviews"
    metrics = json.loads(mp.read_text())
    if "answer_provenance" in metrics and not force:
        return "already has provenance"
    world = json.loads((run / "world.json").read_text())
    interviews = json.loads(ip.read_text())
    dialogues = json.loads((run / "dialogues.json").read_text()) if (run / "dialogues.json").exists() else []
    if dialogues and not any("facts_in_memory" in d for d in dialogues):
        return "skipped: dialogues without facts_in_memory (run from before 2026-11-09)"
    shared = metrics["factors"]["knowledge"] == "shared"
    agents = {a["id"]: a for a in world["agents"]}
    heard = heard_facts(dialogues)
    objects = interviews["objects"]
    provenance, counts, heard_matches = {}, {"parcel": Counter(), "event": Counter()}, 0
    for aid, got in interviews["answers"].items():
        first_hand = {p["uid"] for p in world["parcels"]} if shared else known_parcels(world, agents[aid])
        provenance[aid] = {}
        for obj, flds in got.items():
            kind = objects.get(obj, "parcel")
            provenance[aid][obj] = {}
            for fld, val in flds.items():
                if val == "unknown":
                    src = "unknown"
                elif kind == "event":
                    src = "first_hand" if shared else ("heard" if (obj, fld) in heard.get(aid, {}) else "imagined")
                elif obj in first_hand:
                    src = "first_hand"
                elif (obj, fld) in heard.get(aid, {}):
                    src = "heard"
                    heard_matches += int(heard[aid][(obj, fld)] == val)
                else:
                    src = "guess"
                provenance[aid][obj][fld] = src
                counts[kind][src] += 1
    pc = counts["parcel"]
    beyond = pc["heard"] + pc["guess"]
    metrics["answer_provenance"] = {
        "parcel": {k: pc.get(k, 0) for k in ("unknown", "first_hand", "heard", "guess")} | {"questions": sum(pc.values()), "answered": sum(pc.values()) - pc["unknown"],
                              "heard_matches_heard_value": heard_matches,
                              "heard_share_of_answers_beyond_first_hand": round(pc["heard"] / beyond, 3) if beyond else None},
        "event": {k: counts["event"].get(k, 0) for k in ("unknown", "first_hand", "heard", "imagined")},
        "backfilled": True,
    }
    interviews["provenance"] = provenance
    ip.write_text(json.dumps(interviews, ensure_ascii=False, indent=1), encoding="utf-8")
    mp.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    return f"parcel {dict(pc)} heard_matches {heard_matches}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="+", help="run directories")
    ap.add_argument("--force", action="store_true", help="recompute even when present")
    args = ap.parse_args()
    for r in args.runs:
        print(f"{Path(r).name}: {backfill(Path(r), args.force)}")


if __name__ == "__main__":
    main()
