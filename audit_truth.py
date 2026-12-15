"""Category-boundary audit of the truth table against the interviews (2026-12-14).

A false fact can be a false belief that travelled, or a disagreement between the register's category and the
model's reading of the same register line. The two look alike in spread.py but differ in one way: a category
boundary is systematic. Agents who had the register line in front of them (provenance first_hand: their own
lines with local knowledge, the whole register with shared knowledge) give the same non-truth value again and
again, across runs and configurations. A false belief is idiosyncratic: one speaker, one run, usually heard.

For every interview parcel and field, this script counts the answers over all published runs by provenance and
lists the parcels whose first-hand answers contradict the truth table above a threshold. Those rows are
candidates for a composite row in validation/truth_table.csv (as FAN-0054d), to be confirmed by the group.

    python audit_truth.py --results results --truth-table validation/truth_table.csv --min-share 0.05 --min-count 5
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
from pathlib import Path


def load_truth(path: Path) -> dict[str, dict]:
    with open(path, encoding="utf-8-sig") as f:
        return {r["uid"]: r for r in csv.DictReader(f)}


def audit(results: Path, truth: dict[str, dict]) -> tuple[int, dict]:
    cnt: dict[tuple, collections.Counter] = collections.defaultdict(collections.Counter)
    runs = 0
    for p in sorted(results.glob("*/interviews.json")):
        d = json.loads(p.read_text())
        if not isinstance(d, dict) or "answers" not in d:
            continue
        runs += 1
        prov = d.get("provenance", {})
        for aid, objs in d["answers"].items():
            for obj, a in objs.items():
                t = truth.get(obj)
                if t is None:
                    continue
                for field, tcol in (("use", "proposed_use_truth"), ("vacant", "proposed_vacant_truth")):
                    v = a.get(field)
                    if v in (None, "", "unknown"):
                        continue
                    pv = ((prov.get(aid) or {}).get(obj) or {}).get(field) or "none"
                    tv = t.get(tcol) or ""
                    comps = (t.get("components") or "").split("|")
                    ok = (v == tv or (tv in ("composite", "house_and_bottega") and v in comps)
                          or (tv == "composite" and v == "house_and_bottega" and set(comps) == {"house", "bottega"}))
                    cnt[(obj, field)][(v, ok, pv)] += 1
    return runs, cnt


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="results")
    ap.add_argument("--truth-table", default="validation/truth_table.csv")
    ap.add_argument("--min-share", type=float, default=0.05, help="first-hand wrong / first-hand answered")
    ap.add_argument("--min-count", type=int, default=5)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    truth = load_truth(Path(args.truth_table))
    runs, cnt = audit(Path(args.results), truth)
    lines = [f"# Category-boundary audit · {runs} runs", "",
             "Parcels whose first-hand answers contradict the truth table. first-hand = the agent had the register line "
             "in its prompt. A high, repeated share with one value is a category boundary, not misinformation.", "",
             "| parcel | field | truth | register text | first-hand wrong / answered | heard wrong / answered | "
             "guess wrong / answered | wrong values | verdict |", "|---|---|---|---|---|---|---|---|---|"]
    for (obj, field), c in sorted(cnt.items()):
        def pair(pv: str) -> tuple[int, int]:
            w = sum(n for (v, ok, p), n in c.items() if not ok and p == pv)
            a = sum(n for (v, ok, p), n in c.items() if p == pv)
            return w, a
        fw, fa = pair("first_hand")
        hw, ha = pair("heard")
        gw, ga = pair("guess")
        wrong = collections.Counter()
        for (v, ok, p), n in c.items():
            if not ok:
                wrong[v] += n
        if not wrong:
            continue
        t = truth[obj]
        tv = t["proposed_use_truth"] if field == "use" else t["proposed_vacant_truth"]
        share = fw / fa if fa else 0.0
        top, topn = wrong.most_common(1)[0]
        if fw >= args.min_count and share >= args.min_share:
            verdict = f"category boundary candidate: `{top}` ({share:.2f} of first-hand answers), propose composite row"
        elif fw == 0 and (hw or gw):
            verdict = "misinformation or guess, not the truth table"
        else:
            verdict = "below threshold"
        lines.append(f"| {obj} | {field} | {tv} | {t.get('original_function_for_manual_audit', '')} | {fw}/{fa} | "
                     f"{hw}/{ha} | {gw}/{ga} | {dict(wrong)} | {verdict} |")
    text = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(text)
    print(text)


if __name__ == "__main__":
    main()
