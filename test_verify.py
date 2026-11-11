#!/usr/bin/env python3
"""Small dependency-free regression checks. Run with: python test_verify.py"""
import json
import tempfile
from pathlib import Path

from build_truth_table import classify_mid
from verify import atlas_record, classify_claim, run_claims, summarize


# Truth-table rules.
use, components = classify_mid("CASA,ORTO")
assert use == "house" and components == ["house"]

use, components = classify_mid("MAGAZZINO")
assert use == "warehouse" and components == ["warehouse"]

use, components = classify_mid("BOTTEGA,CASA,MAGAZZINO")
assert use == "house_and_bottega"
assert set(components) == {"house", "bottega", "warehouse"}

use, components = classify_mid("")
assert use == "no_truth" and components == []


def adjudicate(expected, components, answer):
    return classify_claim(
        run="fixture", factors={"knowledge": "local"}, source="interview",
        agent="A1", entity="BLD-TEST", field="use", value=answer,
        fact=None, hour=None, dialogue=None,
        world={"parcels": [{"uid": "BLD-TEST"}]},
        truth_table={"BLD-TEST": {"use": expected, "components": components}},
        event_description=None,
    )


# Verdict rules.
row = adjudicate("warehouse", ["warehouse"], "bottega")
assert row["verdict"] == "contradicted"

row = adjudicate("house_and_bottega", ["house", "bottega"], "house")
assert row["verdict"] == "unverifiable"
assert row["reason"] == "partial_answer_needs_manual_review"

row = adjudicate("warehouse", ["warehouse"], "unknown")
assert row["verdict"] == "no_claim"

# Every Time Atlas export row is explicitly marked as model-generated.
atlas = atlas_record({
    "date": "1740-05-16", "run": "fixture", "factors": {}, "object": "BLD-TEST",
    "agent": "A1", "hour": None, "dialogue": None, "fact": None,
    "truth": "register", "field": "use", "value": "warehouse",
    "verdict": "supported", "evidence": "warehouse", "reason": "closed_category_match",
    "source": "interview",
})
assert atlas["generated"] is True

# Interview provenance is copied unchanged to verdicts; non-interview sources
# have null provenance. The config summary separates register claims by source.
truth_table = {
    "BLD-TEST": {"use": "house", "components": ["house"], "vacant": "no", "parish": "San Boldo"}
}
fixture = {
    "world.json": {"parcels": [{"uid": "BLD-TEST", "place": "Campo", "owner": "Owner", "tenant": "Tenant"}]},
    "interviews.json": {
        "answers": {
            "A1": {"BLD-TEST": {"use": "house", "vacant": "no"}},
            "A2": {"BLD-TEST": {"use": "bottega"}},
            "A3": {"BLD-TEST": {"use": "unknown"}},
        },
        "provenance": {
            "A1": {"BLD-TEST": {"use": "heard", "vacant": "first_hand"}},
            "A2": {"BLD-TEST": {"use": "guess"}},
            "A3": {"BLD-TEST": {"use": "unknown"}},
        },
    },
    "dialogues.json": [{"a": "A1", "b": "A2", "hour": 8, "facts_in_memory": ["BLD-TEST use=house"]}],
    "schedules.json": {"A1": {"slots": [{"hour": 9, "location": "BLD-TEST"}]}},
    "shared_memory.json": {"event": {"date": "1740-05-16"}},
    "metrics.json": {
        "parish": "San Boldo", "model": "fixture-model",
        "factors": {"knowledge": "local", "mode": "coordinated", "dialogue": "on"},
        "run": {"agents_selected": ["A1", "A2", "A3"]},
    },
}
with tempfile.TemporaryDirectory() as temp_dir:
    run_dir = Path(temp_dir) / "fixture-run"
    run_dir.mkdir()
    for filename, content in fixture.items():
        (run_dir / filename).write_text(json.dumps(content), encoding="utf-8")
    metrics, rows, aux = run_claims(run_dir, truth_table)
    interview_rows = [x for x in rows if x["source"] == "interview"]
    use_rows = {(x["agent"], x["field"]): x for x in interview_rows}
    assert use_rows[("A1", "use")]["provenance"] == "heard"
    assert use_rows[("A1", "vacant")]["provenance"] == "first_hand"
    assert use_rows[("A2", "use")]["provenance"] == "guess"
    assert use_rows[("A3", "use")]["provenance"] == "unknown"
    assert use_rows[("A3", "use")]["verdict"] == "no_claim"
    assert all(x["provenance"] is None for x in rows if x["source"] in {"dialogue_fact", "schedule_location"})

    summary, _ = summarize({run_dir.name: (metrics, rows, aux)}, truth_table)
    config = next(iter(summary["by_config"].values()))
    by_provenance = config["register_by_provenance"]
    assert by_provenance["heard"]["counts"]["supported"] == 1
    assert by_provenance["first_hand"]["counts"]["supported"] == 1
    assert by_provenance["guess"]["counts"]["contradicted"] == 1

print("test_verify.py: all assertions passed")
