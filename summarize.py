#!/usr/bin/env python3
"""Predictions table: predicted, measured, refuted or not (README step 8).

Reads every <run>/metrics.json under the given directories, groups the runs by configuration
(parish, model, agent set, knowledge, cache, mode, dialogue), averages each metric over the runs of a
group, and checks the pre-registered predictions P1-P10 of predictions.md against the averages.
If validation/metrics.json (B's verify.py) is present, its register support rates are added per group.

Pilot runs (fewer agents than the parish has) are shown, not tested: the table says "pilot" and gives the
ratio against the threshold, as the 2026-11-09 amendment requires.

    python summarize.py                              # results/ only
    python summarize.py results runs                 # also your own runs
    python summarize.py --out results/summary.md     # write markdown
    python summarize.py --include-mock               # mock runs too (their numbers mean nothing)
"""
from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path

# ----------------------------------------------------------------------------------------------------------------
# loading

def load_runs(dirs: list[str], include_mock: bool) -> list[dict]:
    runs, seen = [], set()
    for d in dirs:
        for p in sorted(Path(d).glob("*/metrics.json")):
            if p.parent.name in seen:                     # the same run published in results/ and kept in runs/
                continue
            m = json.loads(p.read_text())
            m["_name"] = p.parent.name
            m["_path"] = str(p.parent)
            if m.get("backend") == "mock" and not include_mock:
                continue
            seen.add(p.parent.name)
            runs.append(m)
    return runs


def agents_key(m: dict) -> str:
    sel = (m.get("run") or {}).get("agents_selected")
    if sel:
        return ",".join(sel)
    n = m["population"].get("agents_run", m["population"]["agents"])
    return "all" if n == m["population"]["agents"] else f"first{n}"


def config_key(m: dict) -> tuple:
    f = m["factors"]
    return (m["parish"], m.get("model") or m.get("backend"), agents_key(m),
            f["knowledge"], f.get("cache") or "none", f["mode"], f["dialogue"])


def group_runs(runs: list[dict]) -> dict[tuple, list[dict]]:
    g: dict[tuple, list[dict]] = defaultdict(list)
    for m in runs:
        g[config_key(m)].append(m)
    return dict(sorted(g.items()))


# ----------------------------------------------------------------------------------------------------------------
# metrics of one run, flattened to what the predictions need

def prompt_tokens(m: dict) -> int:
    return sum(ph.get("prompt_tokens", 0) for ph in m["cost"]["by_phase"].values())


def spread_volume(m: dict) -> int | None:
    """Parcel facts that entered a hearer's memory (spread.py): None when the run has no provenance data."""
    try:
        import spread
        r = spread.analyse(Path(m["_path"]), spread.load_truth(Path(TRUTH_TABLE))) if TRUTH_TABLE else None
    except Exception:
        return None
    if r is None:
        return 0 if m["factors"]["dialogue"] == "off" or m["conversations"]["held"] == 0 else None
    return r["facts_with_hearer"]


TRUTH_TABLE = "validation/truth_table.csv"


def flat(m: dict) -> dict:
    ic = m["interview_consistency"]
    bf = ic.get("by_field", {})
    agents_run = m["population"].get("agents_run", m["population"]["agents"])
    cost = m["cost"]
    pt = prompt_tokens(m)
    return {
        "agents_run": agents_run,
        "agents": m["population"]["agents"],
        "records": m["population"]["records"],
        "meeting_mutual_rate": m["meetings"].get("meeting_mutual_rate"),
        "meetings_declared": m["meetings"].get("meetings_declared", 0),
        "violations_before": m["protocol"].get("violations_before_repair", 0),
        "violations_after": m["protocol"].get("violations_after_repair", 0),
        "agreement_event": ic.get("agreement_event"),
        "pairs_event": ic.get("pairs_event", 0),
        "agreement_parcel": ic.get("agreement_parcel"),
        "pairs_parcel": ic.get("pairs_parcel", 0),
        "agreement_event_talked": ic.get("agreement_event.talked"),
        "pairs_event_talked": ic.get("pairs_event.talked", 0),
        "agreement_event_not_talked": ic.get("agreement_event.not_talked"),
        "coverage_parcel_use": (bf.get("parcel.use") or {}).get("coverage"),
        "agree_event_kind": (bf.get("event.kind") or {}).get("pairwise_agreement"),
        "agree_event_start_hour": (bf.get("event.start_hour") or {}).get("pairwise_agreement"),
        "agree_event_location": (bf.get("event.location") or {}).get("pairwise_agreement"),
        "facts_with_hearer": spread_volume(m),
        "tokens_per_agent_day": cost.get("tokens_per_agent_day"),
        "uncached_tokens_per_agent_day": cost.get("uncached_tokens_per_agent_day"),
        "prompt_tokens_per_agent_day": pt / agents_run if agents_run else None,
        "cache_share": (cost.get("cached_tokens_total", 0) / pt) if pt else None,
        "explicit_cache_used": m["factors"].get("explicit_cache_used", False),
        "conversations_held": m.get("conversations", {}).get("held", 0),
        "prov_heard": (m.get("answer_provenance") or {}).get("parcel", {}).get("heard"),
        "prov_heard_matches": (m.get("answer_provenance") or {}).get("parcel", {}).get("heard_matches_heard_value"),
        "prov_guess": (m.get("answer_provenance") or {}).get("parcel", {}).get("guess"),
        "prov_first_hand": (m.get("answer_provenance") or {}).get("parcel", {}).get("first_hand"),
    }


def mean(xs: list) -> float | None:
    xs = [x for x in xs if x is not None]
    return round(statistics.fmean(xs), 3) if xs else None


def aggregate(group: list[dict]) -> dict:
    rows = [flat(m) for m in group]
    out = {"n": len(rows)}
    for k in rows[0]:
        vals = [r[k] for r in rows]
        if k in ("violations_before", "violations_after", "meetings_declared", "pairs_event", "pairs_parcel",
                 "pairs_event_talked", "conversations_held", "prov_heard", "prov_heard_matches", "prov_guess",
                 "prov_first_hand", "facts_with_hearer"):
            out[k] = None if all(v is None for v in vals) else sum(v or 0 for v in vals)   # pooled counts
        elif isinstance(vals[0], bool):
            out[k] = all(vals)
        else:
            out[k] = mean(vals)
    return out


# ----------------------------------------------------------------------------------------------------------------
# B's validation metrics (optional)

def load_validation(path: Path) -> dict[tuple, dict]:
    if not path.exists():
        return {}
    v = json.loads(path.read_text())
    out = {}
    for key, block in v.get("by_config", {}).items():
        kv = dict(part.split("=", 1) for part in key.split("|"))
        agents = kv.get("agents", "")
        if agents and agents != "first5":
            agents = ",".join(sorted(agents.split(","), key=lambda a: (len(a), a)))   # A1,A3,A17 order
        k = (kv["parish"], kv["model"], agents, kv["knowledge"], kv.get("cache") or "none", kv["mode"], kv["dialogue"])
        reg = block.get("register", {})
        out[k] = {"supported": reg.get("counts", {}).get("supported"),
                  "contradicted": reg.get("counts", {}).get("contradicted"),
                  "unverifiable": reg.get("counts", {}).get("unverifiable"),
                  "no_claim": reg.get("counts", {}).get("no_claim"),
                  "supported_rate": reg.get("supported_rate_among_determinate")}
    return out


# ----------------------------------------------------------------------------------------------------------------
# predictions

def fmt(x, nd=2) -> str:
    if x is None:
        return "–"
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def verdict(holds: bool | None, pilot: bool, note: str = "") -> str:
    if holds is None:
        return "not run" if not note else note
    word = "holds" if holds else "refuted"
    if pilot:
        word = f"pilot: would {'hold' if holds else 'be refuted'}"
    return word + (f" ({note})" if note else "")


def find(groups: dict[tuple, dict], parish, model, agents, knowledge=None, cache=None, mode=None, dialogue=None):
    """All aggregated groups of one series that match the given factors."""
    hits = []
    for k, a in groups.items():
        if k[0] != parish or k[1] != model or k[2] != agents:
            continue
        if knowledge and k[3] != knowledge: continue
        if cache and k[4] != cache: continue
        if mode and k[5] != mode: continue
        if dialogue and k[6] != dialogue: continue
        hits.append((k, a))
    return hits


def one(hits):
    """The single best group for a prediction: prefer coordinated + dialogue on when several match."""
    if not hits:
        return None, None
    hits.sort(key=lambda h: (h[0][5] != "coordinated", h[0][6] != "on"))
    return hits[0]


def predictions_for_series(parish, model, agents, groups: dict[tuple, dict]) -> list[dict]:
    """Rows of the predictions table for one (parish, model, agent set)."""
    rows = []
    any_group = next(iter(find(groups, parish, model, agents)), (None, None))[1]
    pilot = bool(any_group and any_group["agents_run"] < any_group["agents"])

    def row(pid, prediction, config, criterion, measured, holds, note=""):
        rows.append({"P": pid, "prediction": prediction, "config": config, "criterion": criterion,
                     "measured": measured, "verdict": verdict(holds, pilot, note)})

    # P1 independent: mutual rate < 0.20
    k, a = one(find(groups, parish, model, agents, mode="independent"))
    v = a and a["meeting_mutual_rate"]
    row("P1", "Without coordination, fewer than 20% of declared meetings are mutual", "independent",
        "mutual rate < 0.20", f"{fmt(v)} ({a['meetings_declared']} declared, n={a['n']})" if a else "–",
        None if v is None else v < 0.20)

    # P2 coordinated: after/before <= 0.30, pooled over all coordinated runs
    hits = find(groups, parish, model, agents, mode="coordinated")
    before = sum(a["violations_before"] for _, a in hits); after = sum(a["violations_after"] for _, a in hits)
    ratio = (after / before) if before else None
    row("P2", "One repair round removes at least 70% of pre-commit violations", "coordinated (all runs pooled)",
        "after / before <= 0.30", f"{fmt(ratio)} ({before} → {after}, n={sum(a['n'] for _, a in hits)})" if hits else "–",
        None if ratio is None else ratio <= 0.30, "" if before else "no violations to repair")

    # P3 local, dialogue off: agreement_event < 0.50
    k, a = one(find(groups, parish, model, agents, knowledge="local", dialogue="off"))
    v = a and a["agreement_event"]
    row("P3", "When each agent imagines the event, agents disagree about it", "local, dialogue off",
        "agreement_event < 0.50",
        (f"{fmt(v)} ({a['pairs_event']} pairs, n={a['n']}); by field: kind {fmt(a['agree_event_kind'])}, "
         f"start_hour {fmt(a['agree_event_start_hour'])}, location {fmt(a['agree_event_location'])} (given by the event name)") if a else "–",
        None if v is None else v < 0.50)

    # P4 shared: agreement_event >= 0.90
    k, a = one(find(groups, parish, model, agents, knowledge="shared", mode="coordinated"))
    v = a and a["agreement_event"]
    row("P4", "One shared description makes the event consistent", "shared, coordinated",
        "agreement_event >= 0.90", f"{fmt(v)} ({a['pairs_event']} pairs, n={a['n']})" if a else "–",
        None if v is None else v >= 0.90)

    # P5 shared: agreement_parcel >= 0.95
    v = a and a["agreement_parcel"]
    row("P5", "Parcels known from the shared register are answered consistently", "shared, coordinated",
        "agreement_parcel >= 0.95", f"{fmt(v)} ({a['pairs_parcel']} pairs, n={a['n']})" if a else "–",
        None if v is None else v >= 0.95)

    # P6 local, dialogue on: talked - not talked >= 0.15, pairs_talked >= 20
    k, a = one(find(groups, parish, model, agents, knowledge="local", dialogue="on"))
    if a and a["agreement_event_talked"] is not None and a["agreement_event_not_talked"] is not None:
        diff = a["agreement_event_talked"] - a["agreement_event_not_talked"]
        few = a["pairs_event_talked"] < 20
        row("P6", "Pairs that talked agree more about the event than pairs that did not", "local, dialogue on",
            "talked − not talked >= 0.15, talked pairs >= 20",
            f"{fmt(a['agreement_event_talked'])} − {fmt(a['agreement_event_not_talked'])} = {diff:+.2f} ({a['pairs_event_talked']} talked pairs, n={a['n']})",
            diff >= 0.15, "too few talked pairs" if few else "")
    else:
        row("P6", "Pairs that talked agree more about the event than pairs that did not", "local, dialogue on",
            "talked − not talked >= 0.15, talked pairs >= 20",
            "no talked pairs" if a else "–", None, "no conversation held" if a else "")

    # P7 local dialogue on vs off: coverage parcel.use rises >= 0.05
    k_on, on = one(find(groups, parish, model, agents, knowledge="local", dialogue="on"))
    k_off, off = one(find(groups, parish, model, agents, knowledge="local", dialogue="off"))
    if on and off and on["coverage_parcel_use"] is not None and off["coverage_parcel_use"] is not None:
        d = on["coverage_parcel_use"] - off["coverage_parcel_use"]
        row("P7", "Conversations raise coverage of parcel questions", "local, dialogue on vs off",
            "coverage rises by >= 0.05", f"{fmt(on['coverage_parcel_use'])} vs {fmt(off['coverage_parcel_use'])} = {d:+.3f}", d >= 0.05)
    else:
        row("P7", "Conversations raise coverage of parcel questions", "local, dialogue on vs off", "coverage rises by >= 0.05", "–", None)

    # P7b (amendment 2026-11-10, post hoc, redefined after the three rounds): volume and fidelity
    if on and on["prov_heard"] is not None:
        h, hm = on["prov_heard"], on["prov_heard_matches"] or 0
        vol = on["facts_with_hearer"]
        off_g = off["prov_guess"] if off and off["prov_guess"] is not None else None
        fidelity = (hm / h) if h else None
        measured = (f"volume {vol if vol is not None else '–'} facts reached a hearer; fidelity {hm}/{h}"
                    + (f" = {fidelity:.2f}" if fidelity is not None else "")
                    + f"; guess {on['prov_guess']} vs {off_g} with dialogue off; n={on['n']}")
        holds = None if (vol is None or fidelity is None) else (vol >= on["n"] and fidelity >= 0.8)
        row("P7b", "Conversations carry parcel facts to agents who did not know them first-hand (post hoc)",
            "local, dialogue on", "volume >= 1 fact per run, fidelity >= 0.80", measured, holds,
            "" if h else "no heard answer in the interview window")
    else:
        row("P7b", "Conversations carry parcel facts to agents who did not know them first-hand (post hoc)",
            "local, dialogue on", "volume >= 1 fact per run, fidelity >= 0.80", "–", None,
            "no answer_provenance: run backfill_provenance.py" if on else "")

    # P8 shared-implicit vs local, same mode and dialogue: tokens ratio >= 1.5
    k_s, sh = one(find(groups, parish, model, agents, knowledge="shared", cache="implicit", mode="coordinated", dialogue="on"))
    k_l, lo = one(find(groups, parish, model, agents, knowledge="local", mode="coordinated", dialogue="on"))
    if sh and lo and sh["tokens_per_agent_day"] and lo["tokens_per_agent_day"]:
        r = sh["tokens_per_agent_day"] / lo["tokens_per_agent_day"]
        ru = (sh["uncached_tokens_per_agent_day"] / lo["uncached_tokens_per_agent_day"]) if lo["uncached_tokens_per_agent_day"] else None
        row("P8", "Shared memory without explicit cache costs more per agent-day than local knowledge",
            "shared-implicit vs local (coordinated, dialogue on)", "tokens_per_agent_day ratio >= 1.5",
            f"{r:.2f} ({fmt(sh['tokens_per_agent_day'],0)} / {fmt(lo['tokens_per_agent_day'],0)}); uncached {fmt(ru)}", r >= 1.5)
    else:
        row("P8", "Shared memory without explicit cache costs more per agent-day than local knowledge",
            "shared-implicit vs local", "tokens_per_agent_day ratio >= 1.5", "–", None)

    # P9 explicit cache: cached / prompt >= 0.6; not applicable on the RCP server, implicit share shown
    k_e, ex = one(find(groups, parish, model, agents, knowledge="shared", cache="explicit"))
    if ex and ex["explicit_cache_used"]:
        row("P9", "The explicit cache serves at least 60% of prompt tokens", "shared-explicit",
            "cached / prompt >= 0.6", f"{fmt(ex['cache_share'])} (n={ex['n']})", ex["cache_share"] >= 0.6)
    else:
        note = f"not applicable: no explicit cache; implicit share {fmt(sh['cache_share'])} (exploratory)" if sh else "not applicable: no explicit cache"
        row("P9", "The explicit cache serves at least 60% of prompt tokens", "shared-explicit", "cached / prompt >= 0.6", "–", None, note)

    return rows


def p10_rows(groups: dict[tuple, dict]) -> list[dict]:
    """P10 compares parishes, so it is one row per model and agent-count class, San Boldo as the base."""
    rows = []
    by_model: dict[str, dict[str, dict]] = defaultdict(dict)
    for k, a in groups.items():
        parish, model, agents, knowledge, cache, mode, dialogue = k
        if knowledge == "shared" and cache == "implicit" and mode == "coordinated" and dialogue == "on":
            by_model[model][parish] = a
    for model, per_parish in sorted(by_model.items()):
        base = per_parish.get("San Boldo")
        for parish, a in sorted(per_parish.items()):
            if parish == "San Boldo" or not base:
                continue
            rec_ratio = a["records"] / base["records"]
            tok_ratio = (a["prompt_tokens_per_agent_day"] / base["prompt_tokens_per_agent_day"]) if base["prompt_tokens_per_agent_day"] else None
            pilot = a["agents_run"] < a["agents"] or base["agents_run"] < base["agents"]
            lo, hi = rec_ratio * 0.88, rec_ratio * 1.12          # predictions.md: 1.1-1.4 around 1.25
            holds = None if tok_ratio is None else (lo <= tok_ratio <= hi)
            rows.append({"P": "P10", "prediction": "Prompt tokens per agent-day grow linearly with parish records (shared)",
                         "config": f"{parish} vs San Boldo, {model.split('/')[-1]}",
                         "criterion": f"token ratio within {lo:.2f}-{hi:.2f} (records {rec_ratio:.2f})",
                         "measured": f"{fmt(tok_ratio)} ({fmt(a['prompt_tokens_per_agent_day'],0)} / {fmt(base['prompt_tokens_per_agent_day'],0)} prompt tokens per agent-day)",
                         "verdict": verdict(holds, pilot)})
    if not rows:
        rows.append({"P": "P10", "prediction": "Prompt tokens per agent-day grow linearly with parish records (shared)",
                     "config": "San Fantin and a third parish vs San Boldo", "criterion": "token ratio tracks the records ratio",
                     "measured": "–", "verdict": "not run: only San Boldo so far"})
    return rows


# ----------------------------------------------------------------------------------------------------------------
# output

def md_table(headers: list[str], rows: list[list[str]]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dirs", nargs="*", default=["results"], help="directories holding <run>/metrics.json (default results)")
    ap.add_argument("--validation", default="validation/metrics.json", help="B's verify.py metrics (optional)")
    ap.add_argument("--include-mock", action="store_true")
    ap.add_argument("--out", help="write markdown here instead of stdout")
    ap.add_argument("--json", help="also write the aggregated groups as JSON")
    args = ap.parse_args()

    runs = load_runs(args.dirs, args.include_mock)
    if not runs:
        raise SystemExit("no metrics.json found")
    groups = {k: aggregate(g) for k, g in group_runs(runs).items()}
    validation = load_validation(Path(args.validation))

    parts = [f"# Predictions against measurements\n", f"{len(runs)} runs in {len(groups)} configurations "
             f"from {', '.join(args.dirs)}; means over the runs of a configuration, counts pooled. "
             "Pilot = fewer agents than the parish has: ratios shown, not tested.\n"]

    # configurations table
    hdr = ["parish", "model", "agents", "knowledge", "cache", "mode", "dialogue", "n", "mutual", "viol. before→after",
           "agr. event", "agr. parcel", "cov. use", "answers first-hand / heard / guess", "tok/agent-day", "uncached", "cache share"]
    if validation:
        hdr += ["register: supp / contr / unver", "supp. rate"]
    body = []
    for k, a in groups.items():
        r = [k[0], k[1].split("/")[-1], k[2], k[3], k[4], k[5], k[6], a["n"], fmt(a["meeting_mutual_rate"]),
             f"{a['violations_before']}→{a['violations_after']}", fmt(a["agreement_event"]), fmt(a["agreement_parcel"]),
             fmt(a["coverage_parcel_use"]),
             (f"{a['prov_first_hand']} / {a['prov_heard']} / {a['prov_guess']}" if a["prov_first_hand"] is not None else "–"),
             fmt(a["tokens_per_agent_day"], 0), fmt(a["uncached_tokens_per_agent_day"], 0),
             fmt(a["cache_share"])]
        if validation:
            v = validation.get(k)
            r += [f"{v['supported']} / {v['contradicted']} / {v['unverifiable']}" if v else "–", fmt(v["supported_rate"]) if v else "–"]
        body.append(r)
    parts.append("## Configurations\n\n" + md_table(hdr, body) + "\n")

    # predictions per series
    series = sorted({(k[0], k[1], k[2]) for k in groups})
    for parish, model, agents in series:
        rows = predictions_for_series(parish, model, agents, groups)
        parts.append(f"## {parish} · {model.split('/')[-1]} · agents {agents}\n\n" + md_table(
            ["P", "prediction", "configuration", "refuted if not", "measured", "verdict"],
            [[r["P"], r["prediction"], r["config"], r["criterion"], r["measured"], r["verdict"]] for r in rows]) + "\n")
    rows = p10_rows(groups)
    parts.append("## P10 · across parishes\n\n" + md_table(
        ["P", "prediction", "configuration", "refuted if not", "measured", "verdict"],
        [[r["P"], r["prediction"], r["config"], r["criterion"], r["measured"], r["verdict"]] for r in rows]) + "\n")

    text = "\n".join(parts)
    if args.out:
        Path(args.out).write_text(text)
        print(f"wrote {args.out}")
    else:
        print(text)
    if args.json:
        Path(args.json).write_text(json.dumps({"|".join(k): a for k, a in groups.items()}, indent=2))


if __name__ == "__main__":
    main()
