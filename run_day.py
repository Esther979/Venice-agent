"""Run one parish for one day: plans, conversations, interviews.

  python run_day.py --backend mock
  python run_day.py --backend gemini --knowledge shared --cache explicit --mode coordinated --dialogue on
  python run_day.py --resume runs/<name>          # continue an interrupted run where it stopped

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

Plans are sequential (in coordinated mode each agent sees the agents planned before it). Conversations and
interviews run on a thread pool (`--workers`, default 4): model calls happen in worker threads, every result
is applied in the main thread in a fixed order, so memories, counters, trace and snapshots do not depend on
thread timing. A conversation starts only when every earlier-hour conversation of either speaker is done,
because its prompt carries the speakers' memory of the day so far; conversations of the same hour are
simultaneous and do not see each other. Interviews are independent and all go to the pool at once.

Two files are written while the run goes, not only at the end:
  trace.jsonl  one line per event: every model call with its tokens, violation counts before and after
               repair, every invitation, commit, decline and abort. Nothing in the run reads it back; it is
               the record from which the coordination protocol can be replayed and visualised.
  state.json   a snapshot after every unit of work (one agent planned, one conversation, one interview),
               written atomically. `--resume <dir>` reloads it and skips what is done, so a crash (server
               down, parse error, network) costs one unit, not the run. An agent whose plan could not be
               parsed is not retried on resume: later agents were already planned as if it were absent, and
               retrying it would change the protocol's history.
"""
from __future__ import annotations

import argparse
import json
import os
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from agents import (SYSTEM, event_prompt, plan_prompt, repair_prompt, dialogue_prompt, interview_prompt, parse)
from constraints import (check_schedule, check_access, check_meetings, meeting_ok, interview_consistency,
                         normalise_answer, mention_supported, choices, PARCEL_FIELDS, EVENT_FIELDS, MULTI_FIELDS)
from llm import Usage, make_llm, TOP_TO_USE
from memory import SharedMemory, AgentMemory, load_event, EVENT_ID
from world import build_world, WORK_TOP, OUTSIDE, CHURCH

# Arguments that define a run. --resume takes them from state.json and refuses conflicting values.
RUN_ARGS = ("tsv", "parish", "events", "backend", "model", "knowledge", "cache", "mode", "dialogue",
            "questions", "repairs", "max_dialogues", "max_partners", "min_partners", "access", "limit", "agents", "seed")


class Trace:
    """Append-only event log, one JSON object per line, flushed after every event."""

    def __init__(self, path: Path):
        self.seq = sum(1 for _ in path.open(encoding="utf-8")) if path.exists() else 0
        self.f = path.open("a", encoding="utf-8")
        self.lock = threading.Lock()

    def log(self, phase: str, kind: str, agent: str | None = None, hour: int | None = None,
            detail: dict | None = None, tokens: int | None = None) -> None:
        self.seq += 1
        rec = {"seq": self.seq, "t": round(time.time(), 3), "phase": phase, "agent": agent, "kind": kind,
               "hour": hour, "detail": detail or {}, "tokens": tokens}
        with self.lock:
            self.f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            self.f.flush()


def save_state(path: Path, state: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)        # atomic: a crash during the write leaves the previous snapshot intact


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
    ap.add_argument("--min-partners", type=int, default=0,
                    help="ask every agent to meet at least N different people (0 = no target); the frequency factor")
    ap.add_argument("--access", choices=["open", "private"], default="open",
                    help="private: a house is open only to its household, shops 8-18 to all, church always (access rule)")
    ap.add_argument("--limit", type=int, default=0, help="only the first N agents (0 = all)")
    ap.add_argument("--agents", default=None, metavar="IDS",
                    help="only these agents, comma-separated, e.g. A1,A3,A17 (run in register order); not with --limit")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="runs")
    ap.add_argument("--workers", type=int, default=4,
                    help="parallel model calls in the conversation and interview phases (1 = sequential)")
    ap.add_argument("--resume", default=None, metavar="DIR",
                    help="continue an interrupted run from DIR/state.json; the run's own arguments are reloaded")
    ap.add_argument("--crash-after", type=int, default=0, metavar="N",
                    help="debug: exit after N model calls, to test --resume")
    args = ap.parse_args()

    saved: dict = {}
    if args.resume:
        out = Path(args.resume)
        if not (out / "state.json").exists():
            raise SystemExit(f"{out / 'state.json'} not found: nothing to resume")
        saved = json.loads((out / "state.json").read_text(encoding="utf-8"))
        if saved.get("phase") == "done":
            raise SystemExit(f"{out} is already complete")
        for k in RUN_ARGS:                           # reload the run's arguments; refuse explicit conflicts
            v, s = getattr(args, k), saved["args"].get(k)
            if v != ap.get_default(k) and v != s:
                raise SystemExit(f"--{k.replace('_', '-')}={v!r} differs from the run being resumed ({s!r})")
            setattr(args, k, s)

    world = build_world(args.tsv, args.parish)
    ag = {a.id: a for a in world.agents}
    if args.agents:
        if args.limit:
            raise SystemExit("--agents and --limit exclude each other")
        want = [x.strip() for x in args.agents.split(",") if x.strip()]
        if unknown := [x for x in want if x not in ag]:
            raise SystemExit(f"--agents: not in the parish directory: {unknown}")
        agents = [a for a in world.agents if a.id in set(want)]      # register order, whatever the order typed
    else:
        agents = world.agents[: args.limit] if args.limit else world.agents
    llm = make_llm(args.backend, args.model, args.seed)
    coordinated, knowledge = args.mode == "coordinated", args.knowledge
    tag = f"{knowledge}-{args.cache if knowledge == 'shared' else 'nocache'}_{args.mode}_dlg-{args.dialogue}"
    if args.min_partners:                                 # extra factors appear in the name only when set
        tag += f"_min{args.min_partners}"
    if args.access != "open":
        tag += f"_acc-{args.access}"
    private = args.access == "private"
    can_meet = (lambda aid, h, loc: world.may_enter(ag[aid], loc, h)) if private else None
    if not args.resume:
        out = Path(args.out) / f"{args.parish.replace(' ', '_')}_{tag}_{args.backend}_{time.strftime('%Y%m%d-%H%M%S')}"
        out.mkdir(parents=True, exist_ok=True)
    print(f"{args.parish}: {world.stats}\nrun: {tag}")

    tok = lambda u: u.get("prompt_tokens", 0) + u.get("output_tokens", 0) + u.get("thinking_tokens", 0)
    trace = Trace(out / "trace.jsonl")
    usage: dict[str, Usage] = defaultdict(Usage)
    for ph, u in saved.get("usage", {}).items():
        usage[ph].add(u)
    counters = Counter(saved.get("counters", {}))

    # ---- run state: restored from state.json on --resume, snapshotted after every unit of work -------------
    schedules: dict[str, dict] = saved.get("schedules", {})
    raw_plans: dict[str, dict] = saved.get("raw_plans", {})        # before repair and coordination, for audit
    inbox: dict[str, list[dict]] = defaultdict(list, saved.get("inbox", {}))
    sched_viol: list[dict] = saved.get("violations", [])
    plan_done: list[str] = saved.get("plan_done", [])
    flags = {"plan_complete": saved.get("plan_complete", False)}
    memories: dict[str, AgentMemory] = {}
    heard: dict[str, dict] = defaultdict(dict)                      # agent -> {(object, field): value}
    for a, h in saved.get("heard", {}).items():
        for k, v in h.items():
            o, f = k.split("|", 1)
            heard[a][(o, f)] = v
    talked: set[frozenset] = {frozenset(p) for p in saved.get("talked", [])}
    dialogues: list[dict] = saved.get("dialogues", [])
    dialogues_attempted: set[tuple[str, str]] = {tuple(p) for p in saved.get("dialogues_attempted", [])}
    answers: dict[str, dict[str, dict[str, str]]] = saved.get("answers", {})
    answers_raw: dict[str, list] = saved.get("answers_raw", {})     # the model's answers before normalisation (audit)
    interviews_attempted: set[str] = set(saved.get("interviews_attempted", []))

    if saved:
        info = {"phase": saved["phase"], "agents_planned": len(plan_done), "dialogues": len(dialogues),
                "interviews": len(answers)}
        trace.log("run", "resumed", detail=info)
        print(f"resuming {out}: {info}")
    else:
        trace.log("run", "started", detail={"tag": tag, "agents": len(agents)})

    # interview objects: working premises and vacant parcels (deterministic), plus the event
    cand = [p for p in world.parcels.values() if p.top in WORK_TOP or p.vacant]
    objects = {p.uid: "parcel" for p in sorted(cand, key=lambda p: p.uid)[: args.questions]}
    objects[EVENT_ID] = "event"

    # ---- phase 1: shared memory, built once ---------------------------------------------------------------
    shared = SharedMemory(context=world.shared_context(), event=load_event(args.events, args.parish))
    cache = None
    if knowledge == "shared":
        if saved.get("event_description"):
            shared.event_description = saved["event_description"]  # never regenerated: it is the common memory
        else:
            text, u = llm.complete(SYSTEM, event_prompt(shared), {"task": "event"}); usage["shared"].add(u)
            desc = parse(text, key=None) or {}
            desc["location"] = normalise_answer("event", "location", desc.get("location"), world)
            desc["kind"] = normalise_answer("event", "kind", desc.get("kind"), world)
            shared.event_description = desc
            trace.log("shared", "event_described", tokens=tok(u), detail=desc)
        if args.cache == "explicit":
            cache = llm.create_cache(SYSTEM, shared.text())
            counters["explicit_cache_created"] = int(cache is not None)
    include_shared = cache is None
    shared_chars = len(shared.text()) if knowledge == "shared" else 0
    (out / "shared_memory.json").write_text(json.dumps({"event": shared.event, "event_description": shared.event_description,
                                                        "explicit_cache": cache}, ensure_ascii=False, indent=1), encoding="utf-8")
    ev_known = shared.event_description if knowledge == "shared" else None

    def snapshot(phase: str) -> None:
        save_state(out / "state.json", {
            "args": {k: getattr(args, k) for k in RUN_ARGS}, "phase": phase, "saved_at": round(time.time(), 3),
            "event_description": shared.event_description,
            "plan_done": plan_done, "plan_complete": flags["plan_complete"],
            "schedules": schedules, "raw_plans": raw_plans, "inbox": dict(inbox), "violations": sched_viol,
            "memories": {a: m.entries for a, m in memories.items()},
            "heard": {a: {f"{o}|{f}": v for (o, f), v in h.items()} for a, h in heard.items()},
            "talked": sorted(sorted(p) for p in talked),
            "dialogues": dialogues, "dialogues_attempted": sorted(dialogues_attempted),
            "answers": answers, "answers_raw": answers_raw, "interviews_attempted": sorted(interviews_attempted),
            "counters": dict(counters), "usage": {ph: dict(u) for ph, u in usage.items()}})
    snapshot(saved.get("phase", "shared"))

    ncalls = [0]
    elapsed: dict[str, float] = {}

    def complete(prompt: str, meta: dict, key: str | None) -> tuple[dict | None, list[tuple[dict, bool]]]:
        """One model call with one retry on unparseable output. Safe to run in a worker thread: it touches
        no run state. Returns (parsed data or None, [(usage, parsed) per attempt])."""
        attempts = []
        for _ in range(2):
            text, u = llm.complete(SYSTEM, prompt, meta | {"shared_chars": shared_chars}, cache)
            data = parse(text, key=key)
            attempts.append((u, bool(data)))
            if data:
                return data, attempts
        return None, attempts

    def account(phase: str, attempts: list[tuple[dict, bool]], agent: str | None = None,
                detail: dict | None = None) -> None:
        """Main thread only: tokens, parse-failure counters, trace events, --crash-after."""
        for i, (u, ok) in enumerate(attempts):
            usage[phase].add(u)
            ncalls[0] += 1
            trace.log(phase, f"{phase}_called", agent=agent, tokens=tok(u),
                      detail=(detail or {}) | {"attempt": i + 1, "parsed": ok,
                                               "prompt_tokens": u.get("prompt_tokens", 0),
                                               "output_tokens": u.get("output_tokens", 0),
                                               "cached_tokens": u.get("cached_tokens", 0)})
            if not ok:
                counters[f"{phase}_parse_failures"] += 1
            if args.crash_after and ncalls[0] >= args.crash_after:
                trace.log("run", "crashed_on_purpose", detail={"calls": ncalls[0]})
                raise SystemExit(f"--crash-after {args.crash_after}: stopped. Continue with: "
                                 f"python run_day.py --resume {out}")

    def call(phase: str, prompt: str, meta: dict, key: str | None, agent: str | None = None,
             detail: dict | None = None) -> dict | None:
        """Sequential call (plan phase): complete, then account, in the main thread."""
        data, attempts = complete(prompt, meta, key)
        account(phase, attempts, agent, detail)
        return data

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
    t_mark = time.time()
    for n, agent in enumerate(agents, 1):
        if agent.id in plan_done:
            continue
        invitations = inbox[agent.id] if coordinated else []
        prompt = plan_prompt(world, agent, knowledge, shared, invitations, include_shared, args.max_partners,
                             args.min_partners, args.access)
        if n == 1:
            (out / "prompt_sample_plan.txt").write_text(SYSTEM + "\n\n" + prompt, encoding="utf-8")
        meta = {"task": "plan", "agent_id": agent.id, "home": agent.home_uid, "workplaces": agent.workplaces,
                "parcels": list(world.parcels), "agents": [a.id for a in world.agents],
                "invitations": invitations, "event": ev_known}
        sched = call("plan", prompt, meta, "slots", agent=agent.id, detail={"invitations": len(invitations)})
        if not sched:
            counters["agents_failed"] += 1
            trace.log("plan", "agent_skipped", agent=agent.id, detail={"reason": "unparseable output after retry"})
            plan_done.append(agent.id)
            snapshot("plan")
            print(f"  {agent.id}: unparseable output, skipped")
            continue

        raw_plans[agent.id] = json.loads(json.dumps(sched))

        def precommit(s: dict) -> list[dict]:
            v = [x.as_dict() for x in check_schedule(s, agent, world) if x.layer != "rule"]
            partners = {b for slot in s["slots"] for b in (slot.get("meets") or []) if b != agent.id}
            if args.max_partners and len(partners) > args.max_partners:
                v.append({"agent_id": agent.id, "layer": "meetings", "kind": "too_many_partners", "hour": None,
                          "detail": f"{len(partners)} different people; keep at most {args.max_partners}"})
            for slot in s["slots"]:                      # no meeting outside the parish: it is not one place
                if slot.get("location") == OUTSIDE:
                    for b in slot.get("meets", []) or []:
                        v.append({"agent_id": agent.id, "layer": "meetings", "kind": "meeting_outside_parish",
                                  "hour": slot.get("hour"),
                                  "detail": f"cannot meet {b} at {OUTSIDE}; meet at a register parcel or {CHURCH}"})
            if private:                                  # access rule: private houses, opening hours
                v += [x.as_dict() for x in check_access(s, agent, world)]
            if coordinated:
                for slot in s["slots"]:
                    if slot.get("location") == OUTSIDE:
                        continue
                    if private and not world.may_enter(agent, slot.get("location"), slot.get("hour")):
                        continue                         # already reported by check_access
                    for b in slot.get("meets", []) or []:
                        if b in schedules and not meeting_ok(schedules, agent.id, b, slot.get("hour"), slot.get("location")):
                            v.append({"agent_id": agent.id, "layer": "meetings", "kind": "meeting_not_mutual",
                                      "hour": slot.get("hour"), "detail": f"{b} is not at {slot.get('location')} then"})
            return v

        before = precommit(sched)
        counters["violations_before_repair"] += len(before)
        trace.log("plan", "violations_before", agent=agent.id,
                  detail={"n": len(before), "kinds": dict(Counter(v["kind"] for v in before))})
        if coordinated and before and args.repairs > 0:
            allowed = defaultdict(list)
            for i in invitations:
                allowed[i["hour"]].append(i["from"])
            counters["repairs"] += 1
            fixed = call("repair", repair_prompt(prompt, json.dumps(sched), before),
                         meta | {"repair": True, "allowed_meets": allowed}, "slots", agent=agent.id)
            if fixed:
                sched = fixed
        after = precommit(sched)
        counters["violations_after_repair"] += len(after)
        trace.log("plan", "violations_after", agent=agent.id,
                  detail={"n": len(after), "kinds": dict(Counter(v["kind"] for v in after)),
                          "repaired": bool(coordinated and before and args.repairs > 0)})

        if coordinated:
            slot_at = {s.get("hour"): s for s in sched["slots"]}
            for inv in invitations:                         # invitation not honoured: abort on the inviter's side
                s = slot_at.get(inv["hour"])
                if s and s.get("location") == inv["location"] and inv["from"] in (s.get("meets") or []):
                    counters["meetings_committed"] += 1
                    trace.log("plan", "meeting_committed", agent=agent.id, hour=inv["hour"],
                              detail={"with": inv["from"], "location": inv["location"]})
                else:
                    counters["meetings_declined"] += 1
                    trace.log("plan", "meeting_declined", agent=agent.id, hour=inv["hour"],
                              detail={"with": inv["from"], "location": inv["location"],
                                      "was_at": s.get("location") if s else None})
                    for o in schedules.get(inv["from"], {}).get("slots", []):
                        if o.get("hour") == inv["hour"] and agent.id in (o.get("meets") or []):
                            o["meets"].remove(agent.id)
            for s in sched["slots"]:
                keep = []
                for b in s.get("meets", []) or []:
                    if s.get("location") == OUTSIDE:          # survived repair: drop it, never invite anyone there
                        counters["meetings_dropped_outside_parish"] += 1
                        trace.log("plan", "meeting_dropped_outside_parish", agent=agent.id, hour=s.get("hour"),
                                  detail={"with": b})
                    elif private and not (world.may_enter(agent, s.get("location"), s.get("hour"))
                                          and (b not in ag or world.may_enter(ag[b], s.get("location"), s.get("hour")))):
                        counters["meetings_dropped_private_house"] += 1   # survived repair: the access rule drops it
                        trace.log("plan", "meeting_dropped_private_house", agent=agent.id, hour=s.get("hour"),
                                  detail={"with": b, "location": s.get("location")})
                    elif b in schedules:
                        if meeting_ok(schedules, agent.id, b, s.get("hour"), s.get("location")):
                            keep.append(b)
                        else:
                            counters["meetings_aborted_mismatch"] += 1
                            trace.log("plan", "meeting_aborted_mismatch", agent=agent.id, hour=s.get("hour"),
                                      detail={"with": b, "location": s.get("location")})
                    elif b in ag and b != agent.id:
                        inbox[b].append({"from": agent.id, "hour": s.get("hour"), "location": s.get("location")})
                        keep.append(b)
                        trace.log("plan", "invitation_sent", agent=agent.id, hour=s.get("hour"),
                                  detail={"to": b, "location": s.get("location")})
                s["meets"] = keep
        sched_viol += [x.as_dict() for x in check_schedule(sched, agent, world)]
        if private:
            sched_viol += [x.as_dict() for x in check_access(sched, agent, world) if x.layer == "access"]
        schedules[agent.id] = sched
        plan_done.append(agent.id)
        snapshot("plan")
        print(f"  plan [{n}/{len(agents)}] {agent.id}: {len(before)} -> {len(after)} violations")

    if not flags["plan_complete"]:
        for aid, invs in inbox.items():                     # invitees never run (--limit or skipped): abort
            if aid not in schedules:
                for inv in invs:
                    for o in schedules.get(inv["from"], {}).get("slots", []):
                        if o.get("hour") == inv["hour"] and aid in (o.get("meets") or []):
                            o["meets"].remove(aid); counters["invitations_to_agents_not_run"] += 1
                            trace.log("plan", "invitation_to_agent_not_run", agent=inv["from"], hour=inv["hour"],
                                      detail={"to": aid, "location": inv["location"]})
        flags["plan_complete"] = True
        snapshot("plan")

    elapsed["plan"] = round(time.time() - t_mark, 1)
    meet_v, meet_stats, pairs = check_meetings(schedules, can_meet)   # deterministic: recomputed, never stored
    partners = {aid: len({b for s in sc["slots"] for b in (s.get("meets") or []) if b != aid}) for aid, sc in schedules.items()}
    counters["agents_below_min_partners"] = sum(1 for n in partners.values() if n < args.min_partners) if args.min_partners else 0

    memories = {aid: AgentMemory() for aid in schedules}
    for aid, sc in schedules.items():
        for s in sc["slots"]:
            met = f" (with {', '.join(s['meets'])})" if s.get("meets") else ""
            memories[aid].add(s.get("hour", 0), f"at {s.get('location')}: {s.get('activity', '')}{met}")
    if saved.get("plan_complete") and saved.get("memories"):      # resumed after conversations began
        for aid, ents in saved["memories"].items():
            memories[aid] = AgentMemory([tuple(e) for e in ents])

    # ---- phase 3: conversations ----------------------------------------------------------------------------
    # Waves on a thread pool: a conversation is ready when every earlier-hour conversation of either speaker
    # is done (its prompt carries their memory of the day so far). Same-hour conversations are simultaneous.
    # Model calls run in workers; results are applied here, in a fixed order, one snapshot per conversation.
    t_mark = time.time()
    if args.dialogue == "on":
        first: dict[tuple[str, str], tuple] = {}            # one conversation per pair per day: their first meeting
        for p in sorted(pairs, key=lambda p: (p[2], p[0], p[1])):
            first.setdefault((p[0], p[1]), p)
        counters["repeat_meetings_without_new_conversation"] = len(pairs) - len(first)
        todo = sorted(first.values(), key=lambda p: (p[2], p[0], p[1]))
        if args.max_dialogues:
            todo = todo[: args.max_dialogues]
        done_pairs: set[tuple[str, str]] = set(dialogues_attempted)
        pending = [p for p in todo if (p[0], p[1]) not in done_pairs]

        def ready(item: tuple) -> bool:
            a, b, h, _ = item
            return all((x[0], x[1]) in done_pairs for x in todo if x[2] < h and {x[0], x[1]} & {a, b})

        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            while pending:
                wave = [p for p in pending if ready(p)]   # never empty: the earliest pending hour is ready
                futs = {}
                for a, b, h, loc in wave:
                    A, B = ag[a], ag[b]
                    prompt = dialogue_prompt(world, A, B, memories[a], memories[b], h, loc, knowledge, shared, include_shared)
                    if not dialogues and not futs:
                        (out / "prompt_sample_dialogue.txt").write_text(SYSTEM + "\n\n" + prompt, encoding="utf-8")
                    meta = {"task": "dialogue", "a": a, "b": b,
                            "known_a": visible(A) | heard[a], "known_b": visible(B) | heard[b]}
                    futs[(a, b)] = pool.submit(complete, prompt, meta, "lines")
                counters["dialogue_waves"] += 1
                for item in wave:
                    a, b, h, loc = item
                    d, attempts = futs[(a, b)].result()
                    account("dialogue", attempts, agent=a, detail={"with": b, "hour": h, "location": loc,
                                                                   "wave": counters["dialogue_waves"]})
                    dialogues_attempted.add((a, b)); done_pairs.add((a, b)); pending.remove(item)
                    if not d:
                        trace.log("dialogue", "conversation_failed", agent=a, hour=h, detail={"with": b, "location": loc})
                        snapshot("dialogue")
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
                    trace.log("dialogue", "conversation_held", agent=a, hour=h,
                              detail={"with": b, "location": loc, "lines": len(d.get("lines", [])),
                                      "facts_kept": facts, "facts_not_said": unsupported})
                    snapshot("dialogue")
                    print(f"  dialogue {a}-{b} at {h}:00, {len(facts)} facts said, {len(unsupported)} listed but not said")
    elapsed["dialogue"] = round(time.time() - t_mark, 1)

    # ---- phase 4: interviews -------------------------------------------------------------------------------
    # Independent (memories are final): every interview goes to the pool at once; results applied in agent order.
    t_mark = time.time()
    todo_iv = [aid for aid in schedules if aid not in interviews_attempted]
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futs = {}
        for aid in todo_iv:
            A = ag[aid]
            prompt = interview_prompt(world, A, memories[aid], knowledge, shared, objects, include_shared)
            if not answers and not futs:
                (out / "prompt_sample_interview.txt").write_text(SYSTEM + "\n\n" + prompt, encoding="utf-8")
            meta = {"task": "interview", "objects": objects, "parcels": list(world.parcels),
                    "known": visible(A) | heard[aid]}
            futs[aid] = pool.submit(complete, prompt, meta, "answers")
        for aid in todo_iv:
            r, attempts = futs[aid].result()
            account("interview", attempts, agent=aid)
            interviews_attempted.add(aid)
            if not r:
                trace.log("interview", "interview_failed", agent=aid)
                snapshot("interview")
                continue
            got: dict[str, dict[str, str]] = {}
            for item in r["answers"]:
                obj = item.get("about")
                if obj in objects:
                    kind = objects[obj]
                    fields = PARCEL_FIELDS if kind == "parcel" else EVENT_FIELDS
                    got[obj] = {f: normalise_answer(kind, f, item.get(f), world) for f in fields}
            answers[aid] = got
            answers_raw[aid] = r["answers"]
            trace.log("interview", "interview_answered", agent=aid,
                      detail={"objects": len(got), "known": sum(v != "unknown" for o in got.values() for v in o.values())})
            snapshot("interview")
    elapsed["interview"] = round(time.time() - t_mark, 1)
    consistency = interview_consistency(answers, objects, talked)
    llm.delete_cache(cache)

    # ---- where each interview answer comes from (P7b) -----------------------------------------------------
    # first_hand: the parcel is in the agent's own register lines (whole register in shared mode);
    # heard: a fact about it entered memory from a conversation; guess: neither; the event in local mode is imagined.
    provenance: dict[str, dict[str, dict[str, str]]] = {}
    prov_counts = {"parcel": Counter(), "event": Counter()}
    heard_matches = 0
    for aid, got in answers.items():
        agent = ag[aid]
        first_hand = set(world.parcels) if knowledge == "shared" else world.known_parcels(agent)
        provenance[aid] = {}
        for obj, flds in got.items():
            kind = objects.get(obj, "parcel")
            provenance[aid][obj] = {}
            for fld, val in flds.items():
                if val == "unknown":
                    src = "unknown"
                elif kind == "event":
                    src = "first_hand" if knowledge == "shared" else ("heard" if (obj, fld) in heard[aid] else "imagined")
                elif obj in first_hand:
                    src = "first_hand"
                elif (obj, fld) in heard[aid]:
                    src = "heard"
                    heard_matches += int(heard[aid][(obj, fld)] == val)
                else:
                    src = "guess"
                provenance[aid][obj][fld] = src
                prov_counts[kind][src] += 1
    pc = prov_counts["parcel"]
    beyond = pc["heard"] + pc["guess"]                   # answers beyond first-hand knowledge
    answer_provenance = {
        "parcel": {k: pc.get(k, 0) for k in ("unknown", "first_hand", "heard", "guess")} | {"questions": sum(pc.values()), "answered": sum(pc.values()) - pc["unknown"],
                              "heard_matches_heard_value": heard_matches,
                              "heard_share_of_answers_beyond_first_hand": round(pc["heard"] / beyond, 3) if beyond else None},
        "event": {k: prov_counts["event"].get(k, 0) for k in ("unknown", "first_hand", "heard", "imagined")},
    }

    # ---- metrics -------------------------------------------------------------------------------------------
    n_ok = len(schedules)
    total = Usage()
    for u in usage.values():
        total.add(u)
    # prompt_tokens include cached tokens; cached tokens are billed at a reduced rate, so report both
    fresh = lambda u: tok(u) - u.get("cached_tokens", 0)
    all_viol = sched_viol + [x.as_dict() for x in meet_v]
    trace.log("run", "finished", detail={"agents_run": n_ok, "tokens_total": tok(total)})
    metrics = {
        "parish": args.parish, "factors": {"knowledge": knowledge, "cache": args.cache if knowledge == "shared" else None,
                                           "explicit_cache_used": cache is not None, "mode": args.mode,
                                           "dialogue": args.dialogue, "min_partners": args.min_partners,
                                           "max_partners": args.max_partners, "access": args.access},
        "backend": args.backend, "model": getattr(llm, "model", "mock"),
        "model_options": {"extra_body": getattr(llm, "extra_body", None), "max_tokens": getattr(llm, "max_tokens", None)},
        "run": {"resumed": bool(saved), "trace_events": trace.seq, "workers": args.workers,
                "agents_selected": [a.id for a in agents] if (args.agents or args.limit) else "all",
                "seconds_by_phase_this_process": elapsed},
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
        "answer_provenance": answer_provenance,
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
    (out / "interviews.json").write_text(json.dumps({"objects": objects, "answers": answers, "provenance": provenance,
                                                     "by_object": consistency["by_object"]}, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "interviews_raw.json").write_text(json.dumps({
        "note": "the model's interview answers as parsed from its JSON, before normalise_answer (2026-12-15, for the "
                "normalisation audit of README step 7); interviews.json holds the normalised values",
        "answers": answers_raw}, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "violations.jsonl").write_text("\n".join(json.dumps(v, ensure_ascii=False) for v in all_viol), encoding="utf-8")
    (out / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    snapshot("done")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    print(f"\nWritten to {out}")


if __name__ == "__main__":
    main()
