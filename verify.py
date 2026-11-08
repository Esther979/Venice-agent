#!/usr/bin/env python3
"""Validate structured run claims against each run's attested world snapshot.

Usage from the repository root:
    python verify.py --results results --out validation

The rule-based register check is strict for the closed interview fields ``use``
and ``vacant``. Event claims are unverifiable because the Catastici has no event
records. Place-name paraphrases are also left unverifiable unless they exactly
match the transcribed register value; they should be manually reviewed.
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

VERDICTS = ("supported", "contradicted", "unverifiable")


def norm(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).casefold().strip()
    return re.sub(r"\s+", " ", text)


def canonical_use(value: Any) -> str | None:
    """Normalize only known closed-category synonyms; do not infer free text."""
    v = norm(value).replace("-", "_").replace(" ", "_")
    aliases = {
        "casa": "house", "house": "house", "home": "house", "dwelling": "house",
        "bottega": "bottega", "shop": "bottega", "workshop": "bottega",
        "house_and_bottega": "house_and_bottega", "casa_and_bottega": "house_and_bottega",
        "mixed_house_and_shop": "house_and_bottega",
        "magazzino": "warehouse", "warehouse": "warehouse",
        "scuola": "school", "school": "school",
        "other": "other", "traghetto": "other", "unknown": "unknown",
    }
    return aliases.get(v)


def parcel_truth(parcel: dict[str, Any], field: str) -> Any:
    if field == "use":
        top = norm(parcel.get("top")).upper()
        function = norm(parcel.get("function"))
        if top == "MIXED":
            has_house = "casa" in function or "appartamento" in function
            has_shop = "botteg" in function
            if has_house and has_shop:
                return "house_and_bottega"
            if has_house:
                return "house"
            if has_shop:
                return "bottega"
            if "magazen" in function or "magazz" in function:
                return "warehouse"
            return None
        mapping = {"CASA": "house", "BOTTEGA": "bottega", "MAGAZZINO": "warehouse",
                   "INVIAMENTO": "school", "TRAGHETTO": "other", "OTHER": "other"}
        return mapping.get(top)
    if field == "vacant":
        props = {norm(p).upper() for p in (parcel.get("props") or [])}
        return "yes" if "VUOTA" in props else "no"
    if field == "location":
        return parcel.get("place")
    if field == "owner":
        return parcel.get("owner")
    if field == "tenant":
        return parcel.get("tenant")
    return None


def classify(run: str, factors: dict[str, Any], source: str, agent: str | None,
             entity: Any, field: Any, value: Any, world: dict[str, Any]) -> dict[str, Any]:
    field = str(field or "").casefold()
    entity_id = str(entity) if entity is not None else None
    parcels = {str(p.get("uid")): p for p in world.get("parcels", []) if p.get("uid") is not None}
    evidence = None
    reason = "field_not_in_register"
    verdict = "unverifiable"

    if entity_id in parcels and field in {"use", "vacant", "location", "owner", "tenant"}:
        evidence = parcel_truth(parcels[entity_id], field)
        if evidence is None or evidence == "":
            reason = "register_value_missing"
        elif value is None or norm(value) in {"", "unknown", "none", "null"}:
            reason = "no_assertion_unknown"
        elif field == "use":
            expected, observed = canonical_use(evidence), canonical_use(value)
            if expected is None or observed is None:
                reason = "unmapped_use_label"
            elif expected == "house_and_bottega" and observed in {"house", "bottega"}:
                # A single-use answer captures part of a mixed-use parcel. The
                # stored smoke tests predate the combined answer option, so do
                # not count this as a factual contradiction.
                reason = "partial_match_mixed_use_needs_manual_review"
            else:
                verdict = "supported" if expected == observed else "contradicted"
                reason = "closed_category_match" if verdict == "supported" else "closed_category_mismatch"
        elif field == "vacant":
            observed = norm(value)
            observed = {"true": "yes", "vacant": "yes", "false": "no", "occupied": "no"}.get(observed, observed)
            if observed not in {"yes", "no"}:
                reason = "unmapped_vacancy_label"
            else:
                verdict = "supported" if observed == evidence else "contradicted"
                reason = "closed_category_match" if verdict == "supported" else "closed_category_mismatch"
        else:
            if norm(value) == norm(evidence):
                verdict, reason = "supported", "literal_register_match"
            else:
                reason = "paraphrase_or_mismatch_needs_manual_review"
    elif entity_id == "EV1" or entity_id == "PARISH_CHURCH":
        reason = "event_or_inferred_location_not_in_register"
    elif entity_id and entity_id not in parcels:
        reason = "entity_not_in_register"

    return {
        "run": run, "factors": factors, "source": source, "agent": agent,
        "object": entity_id, "field": field, "value": value,
        "verdict": verdict, "evidence": evidence, "reason": reason,
    }


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def run_claims(run_dir: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    world = read_json(run_dir / "world.json", {})
    interview = read_json(run_dir / "interviews.json", {})
    dialogues = read_json(run_dir / "dialogues.json", [])
    schedules = read_json(run_dir / "schedules.json", {})
    metrics = read_json(run_dir / "metrics.json", {})
    factors = dict(metrics.get("factors", {}))
    factors |= {"backend": metrics.get("backend"), "model": metrics.get("model")}
    verdicts: list[dict[str, Any]] = []

    for agent, objects in (interview.get("answers", {}) or {}).items():
        for entity, fields in (objects or {}).items():
            for field, value in (fields or {}).items():
                verdicts.append(classify(run_dir.name, factors, "interview", agent,
                                         entity, field, value, world))

    for dialogue in dialogues or []:
        agent = f"{dialogue.get('a', '?')}|{dialogue.get('b', '?')}"
        for mention in dialogue.get("mentions", []) or []:
            verdicts.append(classify(run_dir.name, factors, "dialogue_mention", agent,
                                     mention.get("about"), mention.get("field"),
                                     mention.get("value"), world))

    valid_locations = {str(p.get("uid")) for p in world.get("parcels", []) if p.get("uid") is not None}
    valid_locations.add("PARISH_CHURCH")
    for agent, schedule in (schedules or {}).items():
        for slot in (schedule or {}).get("slots", []) or []:
            location = slot.get("location")
            if location in valid_locations:
                verdict, reason = ("supported", "known_simulation_location")
                evidence = location
            elif location == "OUTSIDE_PARISH":
                verdict, reason, evidence = "unverifiable", "outside_parish_not_register_entity", None
            else:
                verdict, reason, evidence = "contradicted", "unknown_schedule_location", None
            verdicts.append({
                "run": run_dir.name, "factors": factors, "source": "schedule_location",
                "agent": agent, "object": str(location) if location is not None else None,
                "field": "location", "value": location, "hour": slot.get("hour"),
                "verdict": verdict, "evidence": evidence, "reason": reason,
            })
    return metrics, verdicts


def stats(items: list[dict[str, Any]]) -> dict[str, Any]:
    counts = Counter(x["verdict"] for x in items)
    total = len(items)
    determinate = counts["supported"] + counts["contradicted"]
    return {
        "n_claims": total,
        "counts": {v: counts[v] for v in VERDICTS},
        "rates_all_claims": {v: (counts[v] / total if total else None) for v in VERDICTS},
        "supported_rate_among_determinate": counts["supported"] / determinate if determinate else None,
    }


def summarize(runs: dict[str, tuple[dict[str, Any], list[dict[str, Any]]]]) -> dict[str, Any]:
    per_run: dict[str, Any] = {}
    by_config: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
    all_verdicts: list[dict[str, Any]] = []
    by_source: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_field: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for name, (metrics, items) in sorted(runs.items()):
        per_run[name] = stats(items)
        factors = metrics.get("factors", {})
        key = tuple(str(v) for v in (
            factors.get("knowledge"), factors.get("cache"), factors.get("mode"),
            factors.get("dialogue"), metrics.get("backend"), metrics.get("model")
        ))
        by_config[key].extend(items)
        for item in items:
            all_verdicts.append(item)
            by_source[item["source"]].append(item)
            by_field[item["field"]].append(item)

    return {
        "method": "deterministic register checks for closed categories; partial answers for mixed-use parcels marked unverifiable; exact text match for place/owner/tenant; event claims unverifiable",
        "n_runs": len(runs),
        "overall": stats(all_verdicts),
        "textual_claims": stats([x for x in all_verdicts if x["source"] in {"interview", "dialogue_mention"}]),
        "by_source": {k: stats(v) for k, v in sorted(by_source.items())},
        "by_field": {k: stats(v) for k, v in sorted(by_field.items())},
        "by_config": {
            "|".join(k): stats(v) for k, v in sorted(by_config.items())
        },
        "per_run": per_run,
    }, all_verdicts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("results"))
    parser.add_argument("--out", type=Path, default=Path("validation"))
    args = parser.parse_args()
    if not args.results.is_dir():
        raise SystemExit(f"results directory not found: {args.results}")

    runs = {}
    for run_dir in sorted(p for p in args.results.iterdir() if p.is_dir()):
        if not (run_dir / "world.json").exists():
            continue
        metrics, items = run_claims(run_dir)
        runs[run_dir.name] = (metrics, items)

    summary, verdicts = summarize(runs)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "metrics.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for filename, rows in (("verdicts.jsonl", verdicts),):
        (args.out / filename).write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")
    atlas = []
    for x in verdicts:
        atlas.append({
            "date": 1740, "run": x["run"], "factors": x["factors"],
            "entity_uid": x["object"], "agent": x["agent"], "field": x["field"],
            "claim": x["value"], "verdict": x["verdict"],
            "evidence": x["evidence"], "reason": x["reason"], "source": x["source"],
        })
    (args.out / "atlas.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in atlas) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
