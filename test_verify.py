#!/usr/bin/env python3
"""Small dependency-free regression checks. Run with: python test_verify.py"""
from build_truth_table import classify_mid
from verify import atlas_record, classify_claim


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

print("test_verify.py: all assertions passed")
