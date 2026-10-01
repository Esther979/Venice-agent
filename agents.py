"""Prompts for one agent-day. Shared context first (cacheable), agent facts after."""
from __future__ import annotations

import json
import re

from world import World, Agent

SYSTEM = """You simulate one inhabitant of a Venetian parish on an ordinary working day in 1740.
You are bound by the 1740 land register (Catastici) given below. Rules:
- Use only location ids that appear in the register list, or PARISH_CHURCH, or OUTSIDE_PARISH.
- Mention other people only by their directory id in "meets". Unnamed household members may appear in the activity text.
- A meeting is only real if the other person is at the same place at the same hour.
- Add a claim only when your activity states a fact about a parcel: its occupant, trade, rent, owner or vacancy. Copy the wording of the register line when you can.
- Plain, concrete activities. No literary flourishes. At most 25 words per activity.
Return JSON only."""

FORMAT = """Return exactly this JSON shape, one slot for every hour from 6 to 21:
{"slots": [{"hour": 6, "location": "<id>", "activity": "<text>", "meets": ["<agent id>"],
            "claims": [{"about": "<parcel id>", "field": "occupant|trade|rent|owner|vacant", "value": "<text>"}]}]}"""


def build_prompt(world: World, agent: Agent, ledger: list[str], invitations: list[dict]) -> str:
    parts = [world.shared_context(), "=== WHO YOU ARE (attested) ===", agent.facts_block()]
    if ledger:
        parts += ["=== ALREADY ESTABLISHED TODAY (other inhabitants have said this; do not contradict it) ===",
                  *ledger]
    if invitations:
        parts.append("=== OTHERS EXPECT TO MEET YOU ===")
        parts += [f"{i['from']} expects you at {i['location']} at {i['hour']}:00. Either be there with "
                  f"meets [\"{i['from']}\"], or do not list {i['from']} at that hour." for i in invitations]
    parts += ["=== TASK ===", "Plan your day, hour by hour.", FORMAT]
    return "\n".join(parts)


def build_repair_prompt(original: str, violations: list[dict]) -> str:
    probs = "\n".join(f"- hour {v['hour']}: {v['kind']}: {v['detail']}" for v in violations)
    return ("Your day plan breaks these checks against the register and against other inhabitants:\n"
            f"{probs}\n\nYour plan:\n{original}\n\n"
            "Return the corrected JSON in the same shape. Change only the slots involved.\n" + FORMAT)


def parse(text: str) -> dict | None:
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
        data = {"slots": data}
    return data if isinstance(data, dict) and isinstance(data.get("slots"), list) else None
