#!/usr/bin/env python3
"""Build the reviewed parcel truth table from the 1740 land-register TSV.

Example:
    python build_truth_table.py --tsv venice-1740-landregister/1740_Catastici_2026-05-12.tsv
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

from world import DWELL_MID, WORK_MID


BOTTEGA_MID = {"BOTTEGA", "VOLTA", "POSTO"}
GROUP_DECISIONS = {
    "FAN-0043": ("house", "house", "group_decision", "全组确认：house；review 注记保留 ospizio。"),
    "FAN-0054d": ("composite", "bottega|warehouse", "group_decision", "全组确认：composite；组成部分 bottega、warehouse；答案集不加 composite。"),
    "FAN-0061": ("house_and_bottega", "house|bottega|warehouse", "group_decision", "全组确认：house_and_bottega；优先规则为居住类 + BOTTEGA 类；组成部分 house、bottega、warehouse。"),
}
OVERRIDES = {
    "FAN-0048": ("house", "house", "manual_override", "采用组内确认的 override=house；原文 Casa senza botega，MID 的 BOTTEGA,CASA 编码有误。"),
}
PENDING_USE_REVISIONS = {
    "BLD-0005": ("composite", "warehouse|bottega", "group_decision",
                 "2026-12-14 audit: the register lists storage; the tenant and neighbours describe retail. Group decision 2026-12-15."),
    "BLD-0020": ("composite", "house|bottega", "group_decision",
                 "2026-12-14 audit: the register lists Casa con orto; the model infers a workshop from the tenant's trade. Group decision 2026-12-15."),
}
MANUAL_REVIEW = {
    "BLD-0044": "规则结果为 composite（house + warehouse）；A 请求人工复核，保留复核标记。",
    "BLD-0046": "PP_Function_MID 为空，按规则无用途真值；A 请求人工复核，保留复核标记。",
}


def tags_of(raw: str) -> list[str]:
    return [x.strip().upper() for x in (raw or "").split(",") if x.strip()]


def classify_mid(raw: str) -> tuple[str, list[str]]:
    """Map each registered MID label, then apply the group-approved priority."""
    tags = tags_of(raw)
    if not tags:
        return "no_truth", []
    if "SCUOLA" in tags:
        return "school", ["school"]

    mapped: list[str] = []
    for tag in tags:
        if tag in DWELL_MID:
            mapped.append("house")
        elif tag in BOTTEGA_MID:
            mapped.append("bottega")
        elif tag == "MAGAZZINO":
            mapped.append("warehouse")
        elif tag in WORK_MID:
            # Includes INVIAMENTO: it is not a school.
            mapped.append("other")
        # Non-DWELL/WORK labels (e.g. ORTO and OSPIZIO) do not change a
        # mapped use. If they are the only labels, the result is "other".

    components = list(dict.fromkeys(mapped))
    if not components:
        return "other", ["other"]
    has_house = "house" in components
    has_bottega = "bottega" in components
    if has_house and has_bottega:
        return "house_and_bottega", components
    if len(components) > 1:
        return "composite", components
    return components[0], components


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tsv", type=Path, default=Path("venice-1740-landregister/1740_Catastici_2026-05-12.tsv"))
    ap.add_argument("--out", type=Path, default=Path("validation/truth_table.csv"))
    args = ap.parse_args()
    if not args.tsv.is_file():
        raise SystemExit(f"register TSV not found: {args.tsv}")

    rows: list[dict[str, str]] = []
    with args.tsv.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            parish = row.get("parish_std", "")
            if parish not in {"San Boldo", "San Fantin"}:
                continue
            uid = row.get("uid", "")
            mid_raw = row.get("PP_Function_MID", "") or ""
            use_truth, components = classify_mid(mid_raw)
            status = "draft_rule"
            note = ""
            if uid in GROUP_DECISIONS:
                use_truth, component_text, status, note = GROUP_DECISIONS[uid]
                components = component_text.split("|") if component_text else []
            elif uid in OVERRIDES:
                use_truth, component_text, status, note = OVERRIDES[uid]
                components = component_text.split("|") if component_text else []
            elif uid in PENDING_USE_REVISIONS:
                use_truth, component_text, status, note = PENDING_USE_REVISIONS[uid]
            elif uid in MANUAL_REVIEW:
                note = MANUAL_REVIEW[uid]
                status = "manual_review_requested"

            properties = {x.strip().upper() for x in (row.get("PP_Function_PROPERTY", "") or "").split(",") if x.strip()}
            rows.append({
                "uid": uid,
                "parish": parish,
                "PP_Function_MID_raw": mid_raw,
                "tags": ",".join(tags_of(mid_raw)),
                "proposed_use_truth": use_truth,
                "components": "|".join(components),
                "use_truth_status": status,
                "PP_Function_PROPERTY_raw": row.get("PP_Function_PROPERTY", "") or "",
                "proposed_vacant_truth": "yes" if "VUOTA" in properties else "no",
                "truth_source": "register",
                "original_function_for_manual_audit": row.get("function", "") or "",
                "review_note": note,
            })

    rows.sort(key=lambda r: (r["parish"], r["uid"]))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0]) if rows else []
    with args.out.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} rows to {args.out}")


if __name__ == "__main__":
    main()
