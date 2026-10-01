"""Run one parish for one day.

  python run_day.py --parish "San Boldo" --backend mock --mode independent
  python run_day.py --parish "San Boldo" --backend gemini --model gemini-2.5-flash --mode coordinated

independent : every agent planned alone, no shared state, no repair (the 2025 scene-by-scene
              method applied to a population; the baseline)
coordinated : agents planned in register order against a shared ledger of established facts and
              an inbox of meeting invitations; one repair call when checks fail (2025 found gains
              come in the first refinement round and degrade after); meetings that still fail are
              aborted on both sides, like a transaction that does not commit
"""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

from agents import SYSTEM, build_prompt, build_repair_prompt, parse
from constraints import check_schedule, check_inter_agent, verdict, _consistent
from llm import Usage, make_llm
from world import build_world, CHURCH, OUTSIDE


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tsv", default="venice-1740-landregister/1740_Catastici_2026-05-12.tsv")
    ap.add_argument("--parish", default="San Boldo")
    ap.add_argument("--backend", choices=["mock", "gemini"], default="mock")
    ap.add_argument("--model", default="gemini-2.5-flash")
    ap.add_argument("--mode", choices=["independent", "coordinated"], default="independent")
    ap.add_argument("--repairs", type=int, default=1, help="max repair calls per agent (coordinated)")
    ap.add_argument("--limit", type=int, default=0, help="only the first N agents (0 = all)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="runs")
    args = ap.parse_args()

    world = build_world(args.tsv, args.parish)
    agents = world.agents[: args.limit] if args.limit else world.agents
    llm = make_llm(args.backend, args.model, args.seed)
    coordinated = args.mode == "coordinated"
    out = Path(args.out) / f"{args.parish.replace(' ', '_')}_{args.mode}_{args.backend}_{time.strftime('%Y%m%d-%H%M%S')}"
    out.mkdir(parents=True, exist_ok=True)
    print(f"{args.parish}: {world.stats}")

    schedules: dict[str, dict] = {}
    ledger: list[str] = []
    ledger_vals: dict[tuple[str, str], list[str]] = defaultdict(list)
    inbox: dict[str, list[dict]] = defaultdict(list)
    usage = Usage()
    all_viol, all_claims = [], []
    counters = Counter()

    for n, agent in enumerate(agents, 1):
        invitations = inbox[agent.id] if coordinated else []
        prompt = build_prompt(world, agent, ledger if coordinated else [], invitations)
        if n == 1:
            (out / "prompt_sample.txt").write_text(SYSTEM + "\n\n" + prompt, encoding="utf-8")
        meta = {"agent_id": agent.id, "name": agent.name, "home": agent.home_uid,
                "workplaces": agent.workplaces, "parcels": list(world.parcels),
                "agents": [a.id for a in world.agents], "invitations": invitations}

        sched = None
        for _ in range(2):                                  # one retry on unparseable output
            text, u = llm.complete(SYSTEM, prompt, meta); usage.add(u)
            sched = parse(text)
            if sched:
                break
            counters["parse_failures"] += 1
        if not sched:
            counters["agents_failed"] += 1
            print(f"  {agent.id}: unparseable output, skipped")
            continue

        def precommit_checks(s: dict) -> list[dict]:
            v, _ = check_schedule(s, agent, world)
            v = [x.as_dict() for x in v if x.layer != "rule"]
            if not coordinated:
                return v
            for slot in s["slots"]:
                h = slot.get("hour")
                for b in slot.get("meets", []) or []:
                    if b in schedules:                      # b already committed: must match now
                        other = next((o for o in schedules[b]["slots"] if o.get("hour") == h), None)
                        if not other or other.get("location") != slot.get("location") or agent.id not in (other.get("meets") or []):
                            v.append({"agent_id": agent.id, "layer": "inter-agent", "kind": "meeting_not_mutual",
                                      "hour": h, "detail": f"{b} is at {other.get('location') if other else 'no slot'} at {h}:00"})
                for c in slot.get("claims", []) or []:
                    for prev in ledger_vals.get((c.get("about"), c.get("field")), []):
                        if not _consistent(str(c.get("value", "")), prev):
                            v.append({"agent_id": agent.id, "layer": "inter-agent", "kind": "fact_conflict",
                                      "hour": h, "detail": f"{c.get('about')}.{c.get('field')} already established as {prev!r}"})
            return v

        before = precommit_checks(sched)
        counters["violations_before_repair"] += len(before)
        if coordinated and before and args.repairs > 0:
            allowed = defaultdict(list)                     # for the mock only
            for i in invitations:
                allowed[i["hour"]].append(i["from"])
            text, u = llm.complete(SYSTEM, build_repair_prompt(json.dumps(sched), before),
                                   meta | {"repair": True, "allowed_meets": allowed})
            usage.add(u); counters["repairs"] += 1
            fixed = parse(text)
            if fixed:
                sched = fixed
        after = precommit_checks(sched)
        counters["violations_after_repair"] += len(after)

        if coordinated:
            slot_at = {s.get("hour"): s for s in sched["slots"]}
            # invitations not honoured: abort on the inviter's side
            for inv in invitations:
                s = slot_at.get(inv["hour"])
                if not (s and s.get("location") == inv["location"] and inv["from"] in (s.get("meets") or [])):
                    counters["meetings_declined"] += 1
                    for o in schedules.get(inv["from"], {}).get("slots", []):
                        if o.get("hour") == inv["hour"] and agent.id in (o.get("meets") or []):
                            o["meets"].remove(agent.id)
                else:
                    counters["meetings_committed"] += 1
            for s in sched["slots"]:
                keep = []
                for b in s.get("meets", []) or []:
                    if b in schedules:
                        other = next((o for o in schedules[b]["slots"] if o.get("hour") == s.get("hour")), None)
                        if other and other.get("location") == s.get("location") and agent.id in (other.get("meets") or []):
                            keep.append(b)
                        else:
                            counters["meetings_aborted"] += 1
                    elif b in {a.id for a in world.agents} and b != agent.id:
                        inbox[b].append({"from": agent.id, "hour": s.get("hour"), "location": s.get("location")})
                        keep.append(b)
                s["meets"] = keep
            for s in sched["slots"]:                        # commit register-compatible claims
                for c in s.get("claims", []) or []:
                    res, _ = verdict(c, world)
                    if res != "contradicted" and c.get("about") not in (CHURCH, OUTSIDE):
                        ledger_vals[(c.get("about"), c.get("field"))].append(str(c.get("value", "")))
                        ledger.append(f"{c.get('about')} {c.get('field')} = {c.get('value')} (said by {agent.id})")

        v, judged = check_schedule(sched, agent, world)
        all_viol += [x.as_dict() for x in v]
        all_claims += judged
        schedules[agent.id] = sched
        print(f"  [{n}/{len(agents)}] {agent.id} {agent.name}: {len(before)} -> {len(after)} violations, "
              f"tokens so far {usage.get('prompt_tokens', 0) + usage.get('output_tokens', 0)}")

    # invitations to agents that were never run (limit) stay one-sided: abort them
    for aid, invs in inbox.items():
        if aid not in schedules:
            for inv in invs:
                for o in schedules.get(inv["from"], {}).get("slots", []):
                    if o.get("hour") == inv["hour"] and aid in (o.get("meets") or []):
                        o["meets"].remove(aid); counters["meetings_aborted"] += 1

    inter_v, inter_stats = check_inter_agent(schedules)
    all_viol += [x.as_dict() for x in inter_v]

    n_ok = len(schedules)
    verdicts = Counter(c["verdict"] for c in all_claims)
    by_kind = Counter(f"{v['layer']}:{v['kind']}" for v in all_viol)
    tokens = usage.get("prompt_tokens", 0) + usage.get("output_tokens", 0) + usage.get("thinking_tokens", 0)
    metrics = {
        "parish": args.parish, "mode": args.mode, "backend": args.backend,
        "model": args.model if args.backend != "mock" else "mock",
        "population": world.stats | {"agents_run": n_ok,
                                     "share_attested": round(sum(world.agent(a).attested for a in schedules) / n_ok, 3) if n_ok else None},
        "schedule_and_register": {
            "agents_with_any_violation": len({v["agent_id"] for v in all_viol if v["layer"] in ("schedule", "register")}),
            "violations_by_kind": dict(by_kind)},
        "claims": {"total": len(all_claims), **{k: verdicts.get(k, 0) for k in ("supported", "contradicted", "unverifiable")}},
        "inter_agent": inter_stats,
        "protocol": dict(counters),
        "cost": dict(usage) | {"tokens_total": tokens,
                               "tokens_per_agent_day": round(tokens / n_ok) if n_ok else None,
                               "calls_per_agent_day": round(usage.get("calls", 0) / n_ok, 2) if n_ok else None},
    }
    (out / "world.json").write_text(json.dumps(world.to_json(), ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "schedules.json").write_text(json.dumps(schedules, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "claims.jsonl").write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in all_claims), encoding="utf-8")
    (out / "violations.jsonl").write_text("\n".join(json.dumps(v, ensure_ascii=False) for v in all_viol), encoding="utf-8")
    (out / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    print(f"\nWritten to {out}")


if __name__ == "__main__":
    main()
