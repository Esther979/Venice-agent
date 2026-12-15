#!/usr/bin/env python3
"""Validate every published run against the reviewed land-register truth table.

From the repository root:
    python build_truth_table.py --tsv venice-1740-landregister/1740_Catastici_2026-05-12.tsv
    python verify.py --results results --truth-table validation/truth_table.csv --out validation

The output includes metrics.json, verdicts.jsonl, atlas.jsonl and a machine-readable
summary of facts_not_said. Schedule-location checks are kept separate from factual
support rates. Interview "unknown" answers are emitted as no_claim and excluded
from support-rate denominators.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import spread
from world import Parcel

VERDICTS = ("supported", "contradicted", "unverifiable", "no_claim")
REGISTER_FIELDS = {"use", "vacant", "location", "place", "owner", "tenant"}
PARISH_CHURCH = "PARISH_CHURCH"
OUTSIDE_PARISH = "OUTSIDE_PARISH"


def norm(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).casefold().strip()
    return re.sub(r"\s+", " ", text)


def is_no_claim(value: Any) -> bool:
    return value is None or norm(value) in {"", "unknown", "none", "null", "n/a"}


def canonical_use(value: Any) -> str | None:
    """Normalize answer labels; do not infer free text or expand the prompt labels."""
    v = norm(value).replace("-", "_").replace(" ", "_")
    aliases = {
        "casa": "house", "house": "house", "home": "house", "dwelling": "house",
        "bottega": "bottega", "shop": "bottega", "workshop": "bottega",
        "house_and_bottega": "house_and_bottega", "casa_and_bottega": "house_and_bottega",
        "mixed_house_and_shop": "house_and_bottega",
        "magazzino": "warehouse", "warehouse": "warehouse",
        "scuola": "school", "school": "school",
        "other": "other", "unknown": "unknown", "composite": "composite",
    }
    return aliases.get(v)


def canonical_vacant(value: Any) -> str | None:
    v = norm(value)
    return {"yes": "yes", "true": "yes", "vacant": "yes",
            "no": "no", "false": "no", "occupied": "no"}.get(v)


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def read_truth_table(path: Path) -> dict[str, dict[str, Any]]:
    if not path.is_file():
        raise SystemExit(f"truth table not found: {path}; run build_truth_table.py first")
    truth: dict[str, dict[str, Any]] = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            uid = row.get("uid", "").strip()
            if not uid:
                continue
            if uid in truth:
                raise SystemExit(f"duplicate uid in truth table: {uid}")
            truth[uid] = {
                "use": None if row.get("proposed_use_truth") == "no_truth" else row.get("proposed_use_truth") or None,
                "components": [x for x in (row.get("components") or "").split("|") if x],
                "vacant": row.get("proposed_vacant_truth") or None,
                "parish": row.get("parish"),
                "status": row.get("use_truth_status"),
                "mid": row.get("PP_Function_MID_raw", ""),
                "review_note": row.get("review_note", ""),
            }
    return truth


def factors_for(metrics: dict[str, Any]) -> dict[str, Any]:
    factors = dict(metrics.get("factors") or {})
    run_meta = metrics.get("run") or {}
    selected = run_meta.get("agents_selected")
    factors["agents_selected"] = sorted(str(x) for x in selected) if isinstance(selected, list) else selected or "first5"
    factors["backend"] = metrics.get("backend")
    factors["model"] = metrics.get("model")
    return factors


def config_key(metrics: dict[str, Any]) -> str:
    factors = factors_for(metrics)
    selected = factors["agents_selected"]
    agent_key = ",".join(selected) if isinstance(selected, list) else selected
    fields = [
        ("parish", metrics.get("parish", "unknown")),
        ("model", metrics.get("model", "unknown")),
        ("agents", agent_key),
        ("knowledge", factors.get("knowledge")),
        ("cache", factors.get("cache")),
        ("mode", factors.get("mode")),
        ("dialogue", factors.get("dialogue")),
        ("min_partners", factors.get("min_partners", 0)),
        ("max_partners", factors.get("max_partners", 3)),
        ("access", factors.get("access") or "open"),
    ]
    return "|".join(f"{k}={v if v is not None else 'none'}" for k, v in fields)


def classify_claim(
    *, run: str, factors: dict[str, Any], source: str, agent: str | None,
    entity: Any, field: Any, value: Any, fact: str | None,
    hour: Any, dialogue: str | None, world: dict[str, Any],
    truth_table: dict[str, dict[str, Any]], event_description: dict[str, Any] | None,
) -> dict[str, Any]:
    entity_id = str(entity) if entity is not None else None
    field_name = str(field or "").casefold()
    parcels = {str(p.get("uid")): p for p in world.get("parcels", []) if p.get("uid") is not None}
    truth_source: str | None = None
    evidence: Any = None
    verdict = "unverifiable"
    reason = "field_not_in_register"

    if entity_id == "EV1" and field_name in {"kind", "location", "start_hour", "end_hour", "description"}:
        if factors.get("knowledge") == "shared" and event_description:
            truth_source = "shared_description"
            evidence = event_description.get(field_name)
            if is_no_claim(value):
                verdict, reason = "no_claim", "unknown_event_answer"
            elif evidence is None or evidence == "":
                reason = "event_field_missing_from_shared_description"
            elif field_name == "kind":
                observed_set = {x.strip() for x in norm(value).replace(",", "+").split("+") if x.strip()}
                evidence_set = {x.strip() for x in norm(evidence).replace(",", "+").split("+") if x.strip()}
                verdict = "supported" if observed_set == evidence_set else "contradicted"
                reason = "shared_event_kind_match" if verdict == "supported" else "shared_event_kind_mismatch"
            elif norm(value) == norm(evidence):
                verdict, reason = "supported", "shared_description_match"
            else:
                verdict, reason = "contradicted", "shared_description_mismatch"
        else:
            if is_no_claim(value):
                verdict, reason = "no_claim", "unknown_local_event_answer"
            else:
                reason = "local_event_is_unverifiable"
    elif entity_id in parcels and field_name in REGISTER_FIELDS:
        if field_name in {"use", "vacant"}:
            truth_row = truth_table.get(entity_id)
            expected = truth_row.get(field_name) if truth_row else None
            evidence = expected
            if expected is not None:
                truth_source = "register"
        else:
            parcel = parcels[entity_id]
            key = {"location": "place", "place": "place", "owner": "owner", "tenant": "tenant"}[field_name]
            evidence = parcel.get(key)
            if evidence not in (None, ""):
                truth_source = "register"

        if is_no_claim(value):
            verdict, reason = "no_claim", "unknown_parcel_answer"
        elif truth_source is None or evidence is None or evidence == "":
            verdict, reason = "unverifiable", "register_truth_unavailable"
        elif field_name == "use":
            expected = canonical_use(evidence)
            observed = canonical_use(value)
            if expected is None or observed is None:
                reason = "unmapped_use_label"
            elif expected in {"house_and_bottega", "composite"} and observed != expected:
                truth_row = truth_table.get(entity_id) or {}
                components = truth_row.get("components", [])
                if expected == "composite" and observed == "house_and_bottega" and set(components) == {"house", "bottega"}:
                    verdict, reason = "supported", "composite_components_match"
                elif observed in components:
                    reason = "partial_answer_needs_manual_review"
                else:
                    verdict, reason = "contradicted", "closed_category_mismatch"
            else:
                verdict = "supported" if expected == observed else "contradicted"
                reason = "closed_category_match" if verdict == "supported" else "closed_category_mismatch"
        elif field_name == "vacant":
            observed = canonical_vacant(value)
            if observed is None:
                reason = "unmapped_vacancy_label"
            else:
                verdict = "supported" if observed == evidence else "contradicted"
                reason = "closed_category_match" if verdict == "supported" else "closed_category_mismatch"
        elif norm(value) == norm(evidence):
            verdict, reason = "supported", "literal_register_match"
        else:
            reason = "paraphrase_or_mismatch_needs_manual_review"
    elif entity_id and entity_id not in parcels and entity_id != "EV1":
        reason = "entity_not_in_register"

    return {
        # Preserve the original interface fields.
        "run": run, "factors": factors, "source": source, "agent": agent,
        "object": entity_id, "field": field_name, "value": value,
        "verdict": verdict, "evidence": evidence, "reason": reason,
        # C's additions: hour, dialogue, fact, truth.
        "hour": hour, "dialogue": dialogue, "fact": fact, "truth": truth_source,
        "provenance": None,
    }


def parse_fact(fact: Any) -> tuple[str | None, str | None, Any, str | None]:
    if isinstance(fact, dict):
        obj = fact.get("about") or fact.get("object") or fact.get("uid")
        field = fact.get("field")
        value = fact.get("value")
        label = f"{obj} {field}={value}" if obj is not None and field is not None else json.dumps(fact, ensure_ascii=False)
        return (str(obj) if obj is not None else None, str(field) if field is not None else None, value, label)
    text = str(fact or "").strip()
    match = re.match(r"^([^\s]+)\s+([^=\s]+)\s*=\s*(.*)$", text)
    if not match:
        return None, None, text or None, text or None
    entity, field, value = match.groups()
    value = value.strip()
    return entity, field, value, text


def event_date(shared_memory: dict[str, Any]) -> str:
    event = shared_memory.get("event") or {}
    return str(event.get("date") or "1740-05-16")


def run_claims(run_dir: Path, truth_table: dict[str, dict[str, Any]]) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    world = read_json(run_dir / "world.json", {})
    interview = read_json(run_dir / "interviews.json", {})
    dialogues = read_json(run_dir / "dialogues.json", [])
    schedules = read_json(run_dir / "schedules.json", {})
    shared_memory = read_json(run_dir / "shared_memory.json", {})
    metrics = read_json(run_dir / "metrics.json", {})
    factors = factors_for(metrics)
    event_description = shared_memory.get("event_description")
    sim_date = event_date(shared_memory)
    verdicts: list[dict[str, Any]] = []
    interview_questions = 0
    interview_no_claims = 0

    for agent, objects in (interview.get("answers", {}) or {}).items():
        for entity, fields in (objects or {}).items():
            for field, value in (fields or {}).items():
                if entity != "EV1" or field in {"kind", "location", "start_hour", "end_hour", "description"}:
                    interview_questions += 1
                if is_no_claim(value):
                    interview_no_claims += 1
                verdict = classify_claim(
                    run=run_dir.name, factors=factors, source="interview", agent=agent,
                    entity=entity, field=field, value=value, fact=None, hour=None, dialogue=None,
                    world=world, truth_table=truth_table, event_description=event_description,
                )
                # Provenance is an optional parallel tree with the same
                # agent/object/field shape as answers. Older archives may not
                # contain it; preserve that absence as null.
                provenance_tree = interview.get("provenance") or {}
                verdict["provenance"] = (
                    (provenance_tree.get(agent) or {}).get(entity) or {}
                ).get(field)
                verdicts.append(verdict)
                verdicts[-1]["date"] = sim_date

    facts_not_said_count = 0
    facts_not_said_by_field: Counter[str] = Counter()
    for item in dialogues or []:
        agent = f"{item.get('a', '?')}|{item.get('b', '?')}"
        hour = item.get("hour")
        dialogue_key = f"{agent}|{hour if hour is not None else '?'}"
        not_said = item.get("facts_not_said") or []
        facts_not_said_count += len(not_said)
        for raw in not_said:
            _, field, _, _ = parse_fact(raw)
            facts_not_said_by_field[field or "unparsed"] += 1

        # A present facts_in_memory key is authoritative, even when empty.
        if "facts_in_memory" in item:
            source = "dialogue_fact"
            facts = item.get("facts_in_memory") or []
            parsed_facts = [parse_fact(x) for x in facts]
        else:
            source = "dialogue_mention"
            parsed_facts = []
            for mention in item.get("mentions", []) or []:
                parsed_facts.append(parse_fact(mention))

        for entity, field, value, raw_fact in parsed_facts:
            verdicts.append(classify_claim(
                run=run_dir.name, factors=factors, source=source, agent=agent,
                entity=entity, field=field, value=value, fact=raw_fact, hour=hour,
                dialogue=dialogue_key, world=world, truth_table=truth_table,
                event_description=event_description,
            ))
            verdicts[-1]["date"] = f"{sim_date}T{int(hour):02d}:00" if str(hour).isdigit() else sim_date

    valid_locations = {str(p.get("uid")) for p in world.get("parcels", []) if p.get("uid") is not None}
    valid_locations.add(PARISH_CHURCH)
    private_houses = {
        parcel["uid"] for parcel in world.get("parcels", [])
        if factors.get("access") == "private" and Parcel(**parcel).private_house
    }
    agents = {record["id"]: record for record in world.get("agents", [])}
    access_violations = Counter()
    private_house_meetings = []
    if factors.get("access") == "private":
        violation_log = run_dir / "violations.jsonl"
        if violation_log.exists():
            for line in violation_log.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    kind = json.loads(line).get("kind")
                    if kind in {"in_private_house", "meeting_in_private_house"}:
                        access_violations[kind] += 1
    for agent, schedule in (schedules or {}).items():
        for slot in (schedule or {}).get("slots", []) or []:
            location = slot.get("location")
            resident = agents.get(agent, {})
            if (location in private_houses and resident
                    and location != resident.get("home_uid")
                    and location not in resident.get("workplaces", [])):
                verdict, reason, evidence = "contradicted", "in_private_house", location
                private_house_meetings.extend(
                    {"kind": "meeting_in_private_house", "agent": agent, "partner": partner,
                     "hour": slot.get("hour"), "location": location}
                    for partner in slot.get("meets", []) or []
                )
            elif location in valid_locations:
                verdict, reason, evidence = "supported", "known_simulation_location", location
            elif location == OUTSIDE_PARISH:
                verdict, reason, evidence = "unverifiable", "outside_parish_not_register_entity", None
            else:
                verdict, reason, evidence = "contradicted", "unknown_schedule_location", None
            hour = slot.get("hour")
            verdicts.append({
                "run": run_dir.name, "factors": factors, "source": "schedule_location",
                "agent": agent, "object": str(location) if location is not None else None,
                "field": "location", "value": location, "verdict": verdict,
                "evidence": evidence, "reason": reason, "hour": hour,
                "dialogue": None, "fact": None, "truth": None, "provenance": None,
                "date": f"{sim_date}T{int(hour):02d}:00" if str(hour).isdigit() else sim_date,
            })

    auxiliary = {
        "interview_questions": interview_questions,
        "interview_no_claims": interview_no_claims,
        "facts_not_said": facts_not_said_count,
        "facts_not_said_by_field": dict(sorted(facts_not_said_by_field.items())),
        "logged_private_house_violations": dict(access_violations),
        "private_house_meetings": private_house_meetings,
    }
    return metrics, verdicts, auxiliary


def stats(items: list[dict[str, Any]]) -> dict[str, Any]:
    counts = Counter(x.get("verdict", "unverifiable") for x in items)
    total = len(items)
    no_claims = counts["no_claim"]
    assertions = total - no_claims
    determinate = counts["supported"] + counts["contradicted"]
    return {
        "n_rows": total,
        "n_assertions_excluding_no_claim": assertions,
        "n_no_claim": no_claims,
        "counts": {v: counts[v] for v in VERDICTS},
        "supported_rate_among_determinate": counts["supported"] / determinate if determinate else None,
        "supported_rate_among_assertions": counts["supported"] / assertions if assertions else None,
        "determinate_rate_among_assertions": determinate / assertions if assertions else None,
    }


def summarize(
    runs: dict[str, tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]],
    truth_table: dict[str, dict[str, Any]],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    all_rows: list[dict[str, Any]] = []
    by_run: dict[str, Any] = {}
    by_config: dict[str, list[dict[str, Any]]] = defaultdict(list)
    all_questions = all_no_claims = facts_not_said = 0
    not_said_by_field: Counter[str] = Counter()
    run_aux: dict[str, Any] = {}

    for name, (metrics, rows, aux) in sorted(runs.items()):
        all_rows.extend(rows)
        key = config_key(metrics)
        by_config[key].extend(rows)
        run_aux[name] = aux
        all_questions += aux["interview_questions"]
        all_no_claims += aux["interview_no_claims"]
        facts_not_said += aux["facts_not_said"]
        not_said_by_field.update(aux["facts_not_said_by_field"])
        by_run[name] = {
            "config": key,
            "register": stats([x for x in rows if x["truth"] == "register" and x["source"] != "schedule_location"]),
            "shared_description": stats([x for x in rows if x["truth"] == "shared_description"]),
            "local_or_unknown_truth": stats([x for x in rows if x["truth"] is None and x["source"] != "schedule_location"]),
            "schedule_locations": stats([x for x in rows if x["source"] == "schedule_location"]),
            "interview_questions": aux["interview_questions"],
            "interview_no_claims": aux["interview_no_claims"],
            "interview_response_coverage": (aux["interview_questions"] - aux["interview_no_claims"]) / aux["interview_questions"] if aux["interview_questions"] else None,
            "facts_not_said_count_only": aux["facts_not_said"],
            "logged_private_house_violations": aux.get("logged_private_house_violations", {}),
            "private_house_slots": sum(x["reason"] == "in_private_house" for x in rows),
            "private_house_meetings": aux.get("private_house_meetings", []),
        }

    non_schedule = [x for x in all_rows if x["source"] != "schedule_location"]
    register_rows = [x for x in non_schedule if x["truth"] == "register"]
    shared_rows = [x for x in non_schedule if x["truth"] == "shared_description"]
    null_truth_rows = [x for x in non_schedule if x["truth"] is None]
    schedule_rows = [x for x in all_rows if x["source"] == "schedule_location"]

    by_source: dict[str, Any] = {}
    by_field: dict[str, Any] = {}
    for source in sorted({x["source"] for x in non_schedule}):
        by_source[source] = stats([x for x in non_schedule if x["source"] == source])
    for field in sorted({x["field"] for x in non_schedule}):
        by_field[field] = stats([x for x in non_schedule if x["field"] == field])

    config_summaries = {}
    for key, rows in sorted(by_config.items()):
        eligible_rows = [x for x in rows if x["source"] != "schedule_location"]
        config_register_rows = [x for x in eligible_rows if x["truth"] == "register"]
        config_summaries[key] = {
            "register": stats(config_register_rows),
            "register_by_provenance": {
                provenance: stats([x for x in config_register_rows if x.get("provenance") == provenance])
                for provenance in ("first_hand", "heard", "guess")
            },
            "shared_description": stats([x for x in eligible_rows if x["truth"] == "shared_description"]),
            "local_or_unknown_truth": stats([x for x in eligible_rows if x["truth"] is None]),
            "schedule_locations": stats([x for x in rows if x["source"] == "schedule_location"]),
            "n_runs": len({x["run"] for x in rows}),
        }

    status_counts = Counter(x.get("status") or "unspecified" for x in truth_table.values())
    parish_truth_counts: dict[str, dict[str, int]] = {}
    for parish in sorted({str(x.get("parish") or "unknown") for x in truth_table.values()}):
        parish_truth_counts[parish] = dict(sorted(Counter(
            str(x.get("use") or "no_truth") for x in truth_table.values() if x.get("parish") == parish
        ).items()))

    summary = {
        "method": {
            "register_truth": "UID-matched truth_table.csv generated from PP_Function_MID and PP_Function_PROPERTY; DWELL_MID/WORK_MID imported from world.py; FAN-0048 override, three group decisions and two pending San Boldo revisions applied.",
            "dialogue": "Use facts_in_memory when the key exists; older runs without that key fall back to mentions and source=dialogue_mention. facts_not_said is counted only.",
            "unknown": "Interview unknown answers are no_claim; excluded from support-rate denominators and included in response coverage counts.",
            "partial_use": "A single component answer for house_and_bottega/composite is unverifiable and flagged for manual review; no composite answer option is added.",
            "shared_events": "Shared EV1 claims are compared with shared_memory.event_description and truth=shared_description; they are not mixed into register support rates. Local event claims have truth=null and are unverifiable.",
            "misinformation": "Interview contamination uses all contradicted interview answers, including those without recorded provenance. Parcel absorption uses spread.py's fact occurrences with a hearer, pooled before dividing. Corrections require a recorded false memory, a strictly later true fact from another speaker and a supported heard interview answer.",
            "schedule_locations": "Reported separately and excluded from overall/register support rates.",
            "grouping": "All metrics are grouped by parish, model, selected-agent set (missing agents_selected=first5), knowledge, cache, mode and dialogue, partner bounds and access. Cross-group totals are descriptive only.",
        },
        "n_runs": len(runs),
        "n_verdict_rows_including_schedule": len(all_rows),
        "register": stats(register_rows),
        "shared_description": stats(shared_rows),
        "local_or_unknown_truth": stats(null_truth_rows),
        "schedule_locations": stats(schedule_rows),
        "by_source": by_source,
        "by_field": by_field,
        "by_config": config_summaries,
        "per_run": by_run,
        "interview_response_coverage": {
            "questions": all_questions,
            "no_claim_unknown": all_no_claims,
            "answered": all_questions - all_no_claims,
            "coverage": (all_questions - all_no_claims) / all_questions if all_questions else None,
            "note": "Across these archived outputs; use configuration-specific values for model comparisons.",
        },
        "facts_not_said": {
            "count_only": facts_not_said,
            "by_field": dict(sorted(not_said_by_field.items())),
            "per_run": {k: v["facts_not_said"] for k, v in sorted(run_aux.items())},
        },
        "truth_table": {
            "n_parcels": len(truth_table),
            "status_counts": dict(sorted(status_counts.items())),
            "use_truth_counts_by_parish": parish_truth_counts,
        },
    }
    return summary, all_rows


def atlas_record(item: dict[str, Any], register_uids: set[str] | None = None) -> dict[str, Any]:
    """Convert a verdict row to a Time Atlas record and mark it as generated."""
    return {
        "date": item.get("date", "1740-05-16"), "run": item["run"],
        "factors": item["factors"], "entity_uid": item["object"],
        "agent": item["agent"], "hour": item.get("hour"),
        "dialogue": item.get("dialogue"), "fact": item.get("fact"),
        "truth": item.get("truth"), "field": item["field"],
        "claim": item["value"], "verdict": item["verdict"],
        "evidence": item["evidence"], "reason": item["reason"],
        "source": item["source"], "generated": True,
        "register_ref": (
            {"file": "1740_Catastici_2026-05-12.tsv", "uid": item["object"]}
            if item["object"] in (register_uids or ()) else None
        ),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results", type=Path, default=Path("results"))
    ap.add_argument("--truth-table", type=Path, default=Path("validation/truth_table.csv"))
    ap.add_argument("--out", type=Path, default=Path("validation"))
    args = ap.parse_args()
    if not args.results.is_dir():
        raise SystemExit(f"results directory not found: {args.results}")
    truth_table = read_truth_table(args.truth_table)

    runs = {}
    for run_dir in sorted(p for p in args.results.iterdir() if p.is_dir()):
        if not (run_dir / "world.json").exists():
            continue
        metrics, rows, aux = run_claims(run_dir, truth_table)
        runs[run_dir.name] = (metrics, rows, aux)

    summary, verdicts = summarize(runs, truth_table)
    from error_chains import export_error_chains

    spread_truth = spread.load_truth(args.truth_table)
    chains = export_error_chains(args.results, spread_truth, summary, verdicts)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "metrics.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (args.out / "verdicts.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in verdicts) + "\n", encoding="utf-8")
    (args.out / "error_chains.jsonl").write_text(
        "".join(json.dumps(chain, ensure_ascii=False) + "\n" for chain in chains), encoding="utf-8"
    )
    register_uids = set(truth_table)
    atlas = [atlas_record(item, register_uids) for item in verdicts]
    (args.out / "atlas.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in atlas) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
