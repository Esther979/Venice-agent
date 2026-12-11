"""Prompts. One system prompt for every task, so it can sit in the explicit cache with the shared memory.

Order inside a prompt: shared memory first (identical for all agents, cacheable), then the agent's
identity paragraph and memory stream, then the task.
"""
from __future__ import annotations

import json
import re

from constraints import PARCEL_FIELDS, EVENT_FIELDS, USE_HELP
from memory import SharedMemory, AgentMemory, local_event_block
from world import World, Agent

SYSTEM = """You simulate inhabitants of a Venetian parish in 1740, bound by the 1740 land register (Catastici).
General rules for every task:
- Use only location ids that appear in the register, or PARISH_CHURCH, or OUTSIDE_PARISH.
- Never write the name of any person (inhabitant, owner, tenant or anyone else). Refer to an inhabitant only by directory id, e.g. A7.
- Do not describe what other inhabitants look like, do, think or feel. Describe only places, properties and the day's event.
- Plain, concrete language. No literary flourishes.
Return JSON only."""

PLAN_FORMAT = """Return exactly this JSON shape, one slot for every hour from 6 to 21:
{"slots": [{"hour": 6, "location": "<id>", "activity": "<at most 25 words>", "meets": ["<agent id>"]}]}"""


def context_for(world: World, knowledge: str, shared: SharedMemory | None, *agents: Agent,
                include_shared: bool = True) -> str:
    """knowledge=shared: the shared memory (omitted when it already sits in the explicit cache).
    knowledge=local: only the register lines the agent(s) know first-hand, and the bare name of the event."""
    if knowledge == "shared":
        return shared.text() if include_shared else ""
    return world.local_context(*agents) + "\n" + local_event_block(shared.event)


def _who(agent: Agent, mem: AgentMemory | None) -> list[str]:
    out = [f"=== {agent.id}: IDENTITY (from the register) ===", agent.identity]
    if mem is not None:
        out += [f"=== {agent.id}: MEMORY OF TODAY ===", mem.render()]
    return out


def event_prompt(shared: SharedMemory) -> str:
    kinds = ", ".join(f'"{k}"' for k in EVENT_FIELDS["kind"][:-1])
    return "\n".join([shared.context, "=== TASK ===",
                      f"Today is {shared.event['name']}, {shared.event['date']}. Write ONE common description of how "
                      "this event takes place in the parish today. Every inhabitant will receive this same description.",
                      f'Return {{"location": "<location id>", "start_hour": <6-21>, "end_hour": <6-21>, '
                      f'"kind": [one or more of {kinds}], "description": "<at most 60 words>"}}'])


def plan_prompt(world: World, agent: Agent, knowledge: str, shared: SharedMemory, invitations: list[dict],
                include_shared: bool, max_partners: int = 3, min_partners: int = 0, access: str = "open") -> str:
    parts = [context_for(world, knowledge, shared, agent, include_shared=include_shared), *_who(agent, None)]
    if access == "private":
        parts.append(world.access_rule_text(agent))
    if invitations:
        parts.append("=== OTHERS EXPECT TO MEET YOU ===")
        parts += [f"{i['from']} expects you at {i['location']} at {i['hour']}:00. Either be there with "
                  f"meets [\"{i['from']}\"], or do not list {i['from']} at that hour." for i in invitations]
    how_many = (f"at least {min_partners} and at most {max_partners} different people in the whole day"
                if min_partners else f"at most {max_partners} different people in the whole day")
    parts += ["=== TASK ===",
              f"Plan the day of {agent.id}, hour by hour. A meeting is only real if the other person is at the same "
              f"place at the same hour. List in \"meets\" only people you actually talk to, {how_many}.", PLAN_FORMAT]
    return "\n".join(parts)


def repair_prompt(plan_prompt_text: str, original: str, violations: list[dict]) -> str:
    """Same context as the plan call, so implicit and explicit caching see the same information."""
    probs = "\n".join(f"- hour {v['hour']}: {v['kind']}: {v['detail']}" for v in violations)
    return (plan_prompt_text + "\n\n=== REPAIR ===\nYour day plan breaks these checks:\n"
            f"{probs}\n\nYour plan:\n{original}\n\n"
            "Return the corrected JSON in the same shape. Change only the slots involved.\n" + PLAN_FORMAT)


def dialogue_prompt(world: World, a: Agent, b: Agent, mem_a: AgentMemory, mem_b: AgentMemory, hour: int,
                    location: str, knowledge: str, shared: SharedMemory, include_shared: bool) -> str:
    uses = "|".join(PARCEL_FIELDS["use"][:-1])
    kinds = "|".join(EVENT_FIELDS["kind"][:-1])
    return "\n".join([
        context_for(world, knowledge, shared, a, b, include_shared=include_shared),
        *_who(a, mem_a), *_who(b, mem_b),
        "=== TASK ===",
        f"At {hour}:00, {a.id} and {b.id} meet at {location}. Write their conversation, 4 to 8 lines. They talk "
        f"only about parcels of the parish (by parcel id) and about today's event ({shared.event['id']}). No person is "
        "named and nobody's actions are described. Each speaker says only "
        "what that speaker knows: register lines known first-hand, the common event description if given, or "
        "the speaker's memory of today. They do not talk about each other or about other people.",
        "Then list every fact about a parcel or the event that was stated in the conversation, with closed values.",
        '{"lines": [{"speaker": "<agent id>", "text": "<one line>"}],',
        f' "mentions": [{{"about": "<parcel id or {shared.event["id"]}>", "field": "use|vacant|location|start_hour|kind", '
        f'"value": "<use: {uses}; vacant: yes|no; location: location id; start_hour: 6-21; kind: one of {kinds}, one mention per activity>"}}]}}'])


def interview_prompt(world: World, agent: Agent, mem: AgentMemory, knowledge: str, shared: SharedMemory,
                     objects: dict[str, str], include_shared: bool) -> str:
    qs = []
    for obj, kind in objects.items():
        if kind == "parcel":
            qs.append(f'- {obj}: use ({"|".join(PARCEL_FIELDS["use"])}), vacant (yes|no|unknown)')
        else:
            qs.append(f'- {obj}: location (a location id or unknown), start_hour (6-21 or unknown), '
                      f'kind (a list of every activity you know takes place, from '
                      f'{"|".join(EVENT_FIELDS["kind"][:-1])}; ["unknown"] if you do not know; list only what you know)')
    return "\n".join([
        context_for(world, knowledge, shared, agent, include_shared=include_shared), *_who(agent, mem),
        "=== INTERVIEW ===",
        f"The day is over. Answer as {agent.id}, using only what {agent.id} knows: the register lines given, the "
        "common event description if given, and the memory of today, including conversations. Answer unknown "
        "when you do not know. Do not guess to fill a gap.",
        f"Use categories: {USE_HELP}.",
        *qs,
        'Return {"answers": [{"about": "<parcel id>", "use": "...", "vacant": "..."}, '
        f'{{"about": "{shared.event["id"]}", "location": "...", "start_hour": "...", "kind": ["..."]}}]}}'])


def parse(text: str, key: str = "slots") -> dict | None:
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)      # reasoning models
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            return None
        try:
            data = json.loads(m.group(0))
        except json.JSONDecodeError:
            return None
    if isinstance(data, list):
        data = {key: data}
    if not isinstance(data, dict):
        return None
    if key and not isinstance(data.get(key), list):
        return None
    return data
