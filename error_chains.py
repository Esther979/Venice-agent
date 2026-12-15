"""Join archived conversation and interview evidence and aggregate by configuration."""
from collections import Counter, defaultdict
import json

import spread


def fact_key(row):
    """A fact occurrence is identified within its run by conversation and claim."""
    return row["hour"], row.get("pair", row.get("agent")), row["object"], row["field"], row["value"]


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def export_error_chains(results, truth, summary, verdicts):
    by_run = defaultdict(list)
    for row in verdicts:
        by_run[row["run"]].append(row)

    config_counts = defaultdict(Counter)
    chains = []
    for run, rows in by_run.items():
        totals = config_counts[summary["per_run"][run]["config"]]
        interviews = {
            (r["agent"], r["object"], r["field"]): r
            for r in rows if r["source"] == "interview"
        }
        contradicted = [r for r in interviews.values() if r["verdict"] == "contradicted"]
        totals["contradicted_answers"] += len(contradicted)
        totals["contradicted_heard"] += sum(r["provenance"] == "heard" for r in contradicted)
        totals["contradicted_missing_provenance"] += sum(r["provenance"] is None for r in contradicted)

        analysis = spread.analyse(results / run, truth)
        spread_metrics = analysis["misinformation"] if analysis else {}
        hop_counts = {key: spread_metrics.get(key, 0) for key in ("two_hop", "false_two_hop")}
        summary["per_run"][run].update(hop_counts)
        totals.update(hop_counts)
        facts = analysis["facts"] if analysis else []
        occurrences = {fact_key(f): f for f in facts}
        memories = json.loads((results / run / "memories.json").read_text(encoding="utf-8")) if facts and (results / run / "memories.json").exists() else {}
        corrections = {}
        for fact in facts:
            label = fact["verdict"]
            if label in {"true", "false"} and fact["hearers"]:
                totals[f"{label}_facts_with_hearer"] += 1
                totals[f"{label}_facts_absorbed"] += bool(fact["absorbed_by"])
            if label != "false":
                continue
            key = fact["object"], fact["field"]
            literal = f"{key[0]} {key[1]}={fact['value']}"
            for hearer in fact["answered_truth"]:
                if hearer == fact["speaker"] or not any(
                    hour == fact["hour"] and text.endswith("]") and literal in text.rpartition(" [facts: ")[2][:-1].split("; ")
                    for hour, text in memories.get(hearer, [])
                ):
                    continue
                answer = interviews.get((hearer, *key))
                if not answer or answer["provenance"] != "heard" or answer["verdict"] != "supported":
                    continue
                for later in facts:
                    if (later["hour"] > fact["hour"] and (later["object"], later["field"]) == key
                            and later["verdict"] == "true" and later["speaker"] not in (None, hearer)
                            and hearer in later["absorbed_by"] and later["origin"] != "extraction_error"):
                        corrections.setdefault((hearer, *key), (fact_key(fact), later))
                        break

        totals["corrections"] += len(corrections)
        for row in rows:
            if row["source"] not in {"dialogue_fact", "dialogue_mention"} or row["verdict"] != "contradicted":
                continue
            key = fact_key(row)
            fact = occurrences.get(key, {}) if row["source"] == "dialogue_fact" else {}
            hearers = []
            observers = fact["hearers"] if fact else row["agent"].split("|")
            for agent in observers:
                outcome = interviews.get((agent, row["object"], row["field"])) or {}
                hearers.append({
                    "agent": agent, "absorbed": agent in fact["absorbed_by"] if fact else None,
                    "interview_value": outcome.get("value"),
                    "interview_verdict": outcome.get("verdict"),
                    "interview_provenance": outcome.get("provenance"),
                    "corrected_at_hour": (
                        correction[1]["hour"]
                        if (correction := corrections.get((agent, row["object"], row["field"])))
                        and correction[0] == key else None
                    ),
                })
            chains.append({
                "run": run, "hour": row["hour"], "date": row["date"], "dialogue": row["dialogue"],
                "object": row["object"], "field": row["field"], "value": row["value"],
                "fact": row["fact"], "verdict": row["verdict"], "evidence": row["evidence"],
                "source": row["source"], "truth": row["truth"], "speaker": fact.get("speaker"),
                "origin": fact.get("origin"), "location": fact.get("location"),
                "absorbed_by": fact.get("absorbed_by") if fact else None,
                "hearers": hearers if fact else None,
                "participant_interviews": hearers if not fact else None,
                "possible_onward_contacts": fact.get("passed_on") if fact else None,
            })

    for config, stats in summary["by_config"].items():
        counts = config_counts[config]
        stats["misinformation"] = {
            "contradicted_answers": counts["contradicted_answers"],
            "contradicted_heard": counts["contradicted_heard"],
            "contradicted_missing_provenance": counts["contradicted_missing_provenance"],
            "contamination_share": ratio(counts["contradicted_heard"], counts["contradicted_answers"]),
            "corrections": counts["corrections"],
            "two_hop": counts["two_hop"],
            "false_two_hop": counts["false_two_hop"],
        }
        for label in ("false", "true"):
            observed = counts[f"{label}_facts_with_hearer"]
            absorbed = counts[f"{label}_facts_absorbed"]
            stats["misinformation"].update({
                f"{label}_facts_with_hearer": observed,
                f"{label}_facts_absorbed": absorbed,
                f"{label}_absorption_rate": ratio(absorbed, observed),
            })
    return chains
