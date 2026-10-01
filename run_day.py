"""Run one parish for one day: plans, conversations, interviews.

  python run_day.py --backend mock
  python run_day.py --backend gemini --knowledge shared --cache explicit --mode coordinated --dialogue on

Factors (each run fixes one value of each, metrics.json records them):
  --knowledge shared : shared memory built once (whole register + ONE generated description of the event)
              local  : each agent sees only its own street and imagines the event itself (per-agent baseline)
  --cache     implicit | explicit : with shared knowledge, send the shared memory in every prompt, or put it
              once in a provider-side cache that every call references
  --mode      independent : agents planned alone
              coordinated : agents planned in register order; a meeting with an agent already planned must
              match now, a meeting with a later agent becomes an invitation, a failed meeting is removed on both
              sides (like a transaction that does not commit); one repair call when checks fail (2025: gains
              come in the first refinement round)
  --dialogue  on : every mutual meeting becomes one conversation, written into both agents' memories
              off: meetings only

Phases: 1 shared memory -> 2 plans -> 3 conversations -> 4 interviews -> metrics.
Consistency is measured on the interviews (same questions to every agent about parcels and the event).
"""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

from agents import (SYSTEM, event_prompt, plan_prompt, repair_prompt, dialogue_prompt, interview_prompt, parse)
from constraints import (check_schedule, check_meetings, meeting_ok, interview_consistency, normalise_answer,
                         mention_supported, choices, PARCEL_FIELDS, EVENT_FIELDS, MULTI_FIELDS)
from llm import Usage, make_llm, TOP_TO_USE
from memory import SharedMemory, AgentMemory, load_event, EVENT_ID
from world import build_world, WORK_TOP


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tsv", default="venice-1740-landregister/1740_Catastici_2026-05-12.tsv")
    ap.add_argument("--parish", default="San Boldo")
    ap.add_argument("--events", default="events.json")
    ap.add_argument("--backend", choices=["mock", "openai", "gemini"], default="mock",
                    help="openai = any OpenAI-compatible server, e.g. the school gateway (LLM_* in .env)")
    ap.add_argument("--model", default=None, help="default: LLM_MODEL (openai) or gemini-2.5-flash (gemini)")
    ap.add_argument("--knowledge", choices=["shared", "local"], default="shared")
    ap.add_argument("--cache", choices=["implicit", "explicit"], default="implicit")
    ap.add_argument("--mode", choices=["independent", "coordinated"], default="coordinated")
    ap.add_argument("--dialogue", choices=["on", "off"], default="on")
    ap.add_argument("--questions", type=int, default=8, help="parcels asked about in the interview")
    ap.add_argument("--repairs", type=int, default=1, help="max repair calls per agent (coordinated)")
    ap.add_argument("--max-dialogues", type=int, default=0, help="0 = every pair that met")
    ap.add_argument("--max-partners", type=int, default=3, help="max different people one agent meets per day")
    ap.add_argument("--limit", type=int, default=0, help="only the first N agents (0 = all)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="runs")
    args = ap.parse_args()

    world = build_world(args.tsv, args.parish)
    agents = world.agents[: args.limit] if args.limit else world.agents
    ag = {a.id: a for a in world.agents}
    llm = make_llm(args.backend, args.model, args.seed)
    coordinated, knowledge = args.mode == "coordinated", args.knowledge
    tag = f"{knowledge}-{args.cache if knowledge == 'shared' else 'nocache'}_{args.mode}_dlg-{args.dialogue}"
    out = Path(args.out) / f"{args.parish.replace(' ', '_')}_{tag}_{args.backend}_{time.strftime('%Y%m%d-%H%M%S')}"
    out.mkdir(parents=True, exist_ok=True)
    print(f"{args.parish}: {world.stats}\nrun: {tag}")

    usage: dict[str, Usage] = defaultdict(Usage)
    counters = Counter()

    # interview objects: working premises and vacant parcels (deterministic), plus the event
    cand = [p for p in world.parcels.values() if p.top in WORK_TOP or p.vacant]
    objects = {p.uid: "parcel" for p in sorted(cand, key=lambda p: p.uid)[: args.questions]}
    objects[EVENT_ID] = "event"

    # ---- phase 1: shared memory, built once ---------------------------------------------------------------
    shared = SharedMemory(context=world.shared_context(), event=load_event(args.events, args.parish))
    cache = None
    if knowledge == "shared":
        text, u = llm.complete(SYSTEM, event_prompt(shared), {"task": "event"}); usage["shared"].add(u)
        desc = parse(text, key=None) or {}
        desc["location"] = normalise_answer("event", "location", desc.get("location"), world)
        desc["kind"] = normalise_answer("event", "kind", desc.get("kind"), world)
        shared.event_description = desc
        if args.cache == "explicit":
            cache = llm.create_cache(SYSTEM, shared.text())
            counters["explicit_cache_created"] = int(cache is not None)
    include_shared = cache is None
    shared_chars = len(shared.text()) if knowledge == "shared" else 0
    (out / "shared_memory.json").write_text(json.dumps({"event": shared.event, "event_description": shared.event_description,
                                                        "explicit_cache": cache}, ensure_ascii=False, indent=1), encoding="utf-8")
    ev_known = shared.event_description if knowledge == "shared" else None

    def call(phase: str, prompt: str, meta: dict, key: str | None) -> dict | None:
        for _ in range(2):                                  # one retry on unparseable output
            text, u = llm.complete(SYSTEM, prompt, meta | {"shared_chars": shared_chars}, cache)
            usage[phase].add(u)
            data = parse(text, key=key)
            if data:
                return data
            counters[f"{phase}_parse_failures"] += 1
        return None

    def visible(*xs) -> dict:
        """mock only: what the agents can read in their prompt"""
        uids = set(world.parcels) if knowledge == "shared" else set().union(*(world.known_parcels(x) for x in xs))
        k = {}
        for u in uids:
            p = world.parcels[u]
            k[(u, "use")] = TOP_TO_USE.get(p.top, "other")
            k[(u, "vacant")] = "yes" if p.vacant else "no"
        if ev_known:
            for f in ("location", "start_hour", "kind"):
                k[(EVENT_ID, f)] = str(ev_known.get(f))
        return k

    # ---- phase 2: plans ------------------------------------------------------------------------------------
    schedules: dict[str, dict] = {}
    raw_plans: dict[str, dict] = {}                         # before repair and coordination, for audit
    inbox: dict[str, list[dict]] = defaultdict(list)
    all_viol: list[dict] = []
    for n, agent in enumerate(agents, 1):
        invitations = inbox[agent.id] if coordinated else []
        prompt = plan_prompt(world, agent, knowledge, shared, invitations, include_shared, args.max_partners)
        if n == 1:
            (out / "prompt_sample_plan.txt").write_text(SYSTEM + "\n\n" + prompt, encoding="utf-8")
        meta = {"task": "plan", "agent_id": agent.id, "home": agent.home_uid, "workplaces": agent.workplaces,
                "parcels": list(world.parcels), "agents": [a.id for a in world.agents],
                "invitations": invitations, "event": ev_known}
        sched = call("plan", prompt, meta, "slots")
        if not sched:
            counters["agents_failed"] += 1
            print(f"  {agent.id}: unparseable output, skipped")
            continue

        raw_plans[agent.id] = json.loads(json.dumps(sched))

        def precommit(s: dict) -> list[dict]:
            v = [x.as_dict() for x in check_schedule(s, agent, world) if x.layer != "rule"]
            partners = {b for slot in s["slots"] for b in (slot.get("meets") or []) if b != agent.id}
            if args.max_partners and len(partners) > args.max_partners:
                v.append({"agent_id": agent.id, "layer": "meetings", "kind": "too_many_partners", "hour": None,
                          "detail": f"{len(partners)} different people; keep at most {args.max_partners}"})
            if coordinated:
                for slot in s["slots"]:
                    for b in slot.get("meets", []) or []:
                        if b in schedules and not meeting_ok(schedules, agent.id, b, slot.get("hour"), slot.get("location")):
                            v.append({"agent_id": agent.id, "layer": "meetings", "kind": "meeting_not_mutual",
                                      "hour": slot.get("hour"), "detail": f"{b} is not at {slot.get('location')} then"})
            return v

        before = precommit(sched)
        counters["violations_before_repair"] += len(before)
        if coordinated and before and args.repairs > 0:
            allowed = defaultdict(list)
            for i in invitations:
                allowed[i["hour"]].append(i["from"])
            counters["repairs"] += 1
            fixed = call("repair", repair_prompt(prompt, json.dumps(sched), before),
                         meta | {"repair": True, "allowed_meets": allowed}, "slots")
            if fixed:
                sched = fixed
        after = precommit(sched)
        counters["violations_after_repair"] += len(after)

        if coordinated:
            slot_at = {s.get("hour"): s for s in sched["slots"]}
            for inv in invitations:                         # invitation not honoured: abort on the inviter's side
                s = slot_at.get(inv["hour"])
                if s and s.get("location") == inv["location"] and inv["from"] in (s.get("meets") or []):
                    counters["meetings_committed"] += 1
                else:
                    counters["meetings_declined"] += 1
                    for o in schedules.get(inv["from"], {}).get("slots", []):
                        if o.get("hour") == inv["hour"] and agent.id in (o.get("meets") or []):
                            o["meets"].remove(agent.id)
            for s in sched["slots"]:
                keep = []
                for b in s.get("meets", []) or []:
                    if b in schedules:
                        if meeting_ok(schedules, agent.id, b, s.get("hour"), s.get("location")):
                            keep.append(b)
                        else:
                            counters["meetings_aborted_mismatch"] += 1
                    elif b in ag and b != agent.id:
                        inbox[b].append({"from": agent.id, "hour": s.get("hour"), "location": s.get("location")})
                        keep.append(b)
                s["meets"] = keep
        all_viol += [x.as_dict() for x in check_schedule(sched, agent, world)]
        schedules[agent.id] = sched
        print(f"  plan [{n}/{len(agents)}] {agent.id}: {len(before)} -> {len(after)} violations")

    for aid, invs in inbox.items():                         # invitees never run (--limit): abort
        if aid not in schedules:
            for inv in invs:
                for o in schedules.get(inv["from"], {}).get("slots", []):
                    if o.get("hour") == inv["hour"] and aid in (o.get("meets") or []):
                        o["meets"].remove(aid); counters["invitations_to_agents_not_run"] += 1

    meet_v, meet_stats, pairs = check_meetings(schedules)
    all_viol += [x.as_dict() for x in meet_v]

    memories = {aid: AgentMemory() for aid in schedules}
    for aid, sc in schedules.items():
        for s in sc["slots"]:
            met = f" (with {', '.join(s['meets'])})" if s.get("meets") else ""
            memories[aid].add(s.get("hour", 0), f"at {s.get('location')}: {s.get('activity', '')}{met}")

    # ---- phase 3: conversations ----------------------------------------------------------------------------
    heard: dict[str, dict] = defaultdict(dict)              # agent -> {(object, field): value}, mock and stats
    talked: set[frozenset] = set()
    dialogues = []
    if args.dialogue == "on":
        first: dict[tuple[str, str], tuple] = {}            # one conversation per pair per day: their first meeting
        for p in sorted(pairs, key=lambda p: (p[2], p[0], p[1])):
            first.setdefault((p[0], p[1]), p)
        counters["repeat_meetings_without_new_conversation"] = len(pairs) - len(first)
        todo = sorted(first.values(), key=lambda p: (p[2], p[0], p[1]))
        if args.max_dialogues:
            todo = todo[: args.max_dialogues]
        for a, b, h, loc in todo:
            A, B = ag[a], ag[b]
            prompt = dialogue_prompt(world, A, B, memories[a], memories[b], h, loc, knowledge, shared, include_shared)
            if not dialogues:
                (out / "prompt_sample_dialogue.txt").write_text(SYSTEM + "\n\n" + prompt, encoding="utf-8")
            meta = {"task": "dialogue", "a": a, "b": b,
                    "known_a": visible(A) | heard[a], "known_b": visible(B) | heard[b]}
            d = call("dialogue", prompt, meta, "lines")
            if not d:
                continue
            talked.add(frozenset((a, b)))
            text = " ".join(str(l.get("text", "")) for l in d.get("lines", [])[:8])
            facts, unsupported = [], []
            for mtn in d.get("mentions", []) or []:
                obj, fld = mtn.get("about"), mtn.get("field")
                kind = "event" if obj == EVENT_ID else ("parcel" if obj in world.parcels else None)
                if not kind or fld not in (PARCEL_FIELDS if kind == "parcel" else EVENT_FIELDS):
                    counters["mentions_dropped"] += 1
                    continue
                val = normalise_answer(kind, fld, mtn.get("value"), world)
                if val == "unknown":
                    continue
                if not mention_supported(obj, fld, val, text, EVENT_ID):
                    counters["mentions_unsupported"] += 1      # listed but never said: kept out of memory
                    unsupported.append(f"{obj} {fld}={val}")
                    continue
                counters["mentions_supported"] += 1
                facts.append(f"{obj} {fld}={val}")
                for x in (a, b):
                    if (kind, fld) in MULTI_FIELDS:            # activities heard add up
                        val_x = "+".join(sorted(choices(heard[x].get((obj, fld), "unknown")) | choices(val)))
                    else:
                        val_x = val
                    heard[x][(obj, fld)] = val_x
            said = " / ".join(f"{l.get('speaker')}: {l.get('text')}" for l in d.get("lines", [])[:8])
            for x, y in ((a, b), (b, a)):
                memories[x].add(h, f"talked with {y} at {loc}: {said}" + (f" [facts: {'; '.join(facts)}]" if facts else ""))
            dialogues.append({"a": a, "b": b, "hour": h, "location": loc, **d,
                              "facts_in_memory": facts, "facts_not_said": unsupported})
            print(f"  dialogue {a}-{b} at {h}:00, {len(facts)} facts said, {len(unsupported)} listed but not said")

    # ---- phase 4: interviews -------------------------------------------------------------------------------
    answers: dict[str, dict[str, dict[str, str]]] = {}
    for aid in schedules:
        A = ag[aid]
        prompt = interview_prompt(world, A, memories[aid], knowledge, shared, objects, include_shared)
        if not answers:
            (out / "prompt_sample_interview.txt").write_text(SYSTEM + "\n\n" + prompt, encoding="utf-8")
        meta = {"task": "interview", "objects": objects, "parcels": list(world.parcels),
                "known": visible(A) | heard[aid]}
        r = call("interview", prompt, meta, "answers")
        if not r:
            continue
        got: dict[str, dict[str, str]] = {}
        for item in r["answers"]:
            obj = item.get("about")
            if obj in objects:
                kind = objects[obj]
                fields = PARCEL_FIELDS if kind == "parcel" else EVENT_FIELDS
                got[obj] = {f: normalise_answer(kind, f, item.get(f), world) for f in fields}
        answers[aid] = got
    consistency = interview_consistency(answers, objects, talked)
    llm.delete_cache(cache)

    # ---- metrics -------------------------------------------------------------------------------------------
    n_ok = len(schedules)
    total = Usage()
    for u in usage.values():
        total.add(u)
    tok = lambda u: u.get("prompt_tokens", 0) + u.get("output_tokens", 0) + u.get("thinking_tokens", 0)
    # prompt_tokens include cached tokens; cached tokens are billed at a reduced rate, so report both
    fresh = lambda u: tok(u) - u.get("cached_tokens", 0)
    metrics = {
        "parish": args.parish, "factors": {"knowledge": knowledge, "cache": args.cache if knowledge == "shared" else None,
                                           "explicit_cache_used": cache is not None, "mode": args.mode,
                                           "dialogue": args.dialogue},
        "backend": args.backend, "model": getattr(llm, "model", "mock"),
        "population": world.stats | {"agents_run": n_ok,
                                     "share_attested": round(sum(ag[a].attested for a in schedules) / n_ok, 3) if n_ok else None},
        "schedule": {"agents_with_any_violation": len({v["agent_id"] for v in all_viol if v["layer"] == "schedule"}),
                     "violations_by_kind": dict(Counter(f"{v['layer']}:{v['kind']}" for v in all_viol))},
        "meetings": meet_stats,
        "conversations": {"held": len(dialogues), "pairs_that_talked": len(talked),
                          "facts_listed": sum(len(d.get("mentions", []) or []) for d in dialogues),
                          "facts_said_and_kept": counters.get("mentions_supported", 0),
                          "facts_listed_but_not_said": counters.get("mentions_unsupported", 0)},
        "interview_consistency": {k: v for k, v in consistency.items() if k != "by_object"},
        "protocol": dict(counters),
        "cost": {"by_phase": {ph: dict(u) | {"tokens": tok(u), "uncached_tokens": fresh(u)} for ph, u in usage.items()},
                 "tokens_total": tok(total), "cached_tokens_total": total.get("cached_tokens", 0),
                 "uncached_tokens_total": fresh(total),
                 "uncached_tokens_per_agent_day": round(fresh(total) / n_ok) if n_ok else None,
                 "tokens_per_agent_day": round(tok(total) / n_ok) if n_ok else None,
                 "calls_per_agent_day": round(total.get("calls", 0) / n_ok, 2) if n_ok else None},
    }
    (out / "world.json").write_text(json.dumps(world.to_json(), ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "plans_raw.json").write_text(json.dumps(raw_plans, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "schedules.json").write_text(json.dumps(schedules, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "dialogues.json").write_text(json.dumps(dialogues, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "memories.json").write_text(json.dumps({a: m.entries for a, m in memories.items()}, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "interviews.json").write_text(json.dumps({"objects": objects, "answers": answers,
                                                     "by_object": consistency["by_object"]}, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "violations.jsonl").write_text("\n".join(json.dumps(v, ensure_ascii=False) for v in all_viol), encoding="utf-8")
    (out / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    print(f"\nWritten to {out}")


if __name__ == "__main__":
    main()
