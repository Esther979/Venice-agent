"""Shared memory (built once for the whole parish) and per-agent memory streams.

Shared memory = the register context (deterministic) + the description of the day's event, which a model
writes ONCE for everybody. In `local` knowledge mode there is no shared memory: each agent sees only its own
street and has to imagine the event by itself, which is the per-agent baseline for cost and consistency.

The per-agent memory is a simplified version of the memory stream of Park et al. (2023): a time-ordered list
of observations (own plan, conversations). No retrieval scoring and no reflection in the MVP; the whole
stream of one day is short enough to be passed in full.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

EVENT_ID = "EV1"


def load_event(path: str, parish: str) -> dict:
    events = json.loads(Path(path).read_text(encoding="utf-8"))
    ev = events.get(parish)
    if not ev:
        raise SystemExit(f"No event for parish {parish!r} in {path}. Add one (name, date, sources) first.")
    return {"id": EVENT_ID, **ev}


@dataclass
class SharedMemory:
    context: str
    event: dict
    event_description: dict | None = None      # filled once, by one model call

    def event_block(self) -> str:
        head = f"=== TODAY'S EVENT ===\n{self.event['id']}: {self.event['name']}, {self.event['date']}"
        d = self.event_description
        if not d:
            return head + "\n"
        return (head + " (common description, written once for the whole parish)\n"
                f"location: {d.get('location')}; from {d.get('start_hour')}:00 to {d.get('end_hour')}:00; "
                f"kind: {str(d.get('kind')).replace('+', ' and ')}\n{d.get('description', '')}\n")

    def text(self) -> str:
        return self.context + "\n" + self.event_block()


def local_event_block(event: dict) -> str:
    return (f"=== TODAY'S EVENT ===\n{event['id']}: {event['name']}, {event['date']}.\n"
            "There is no common description of it. Decide for yourself, as this inhabitant, where and when it happens.\n")


@dataclass
class AgentMemory:
    entries: list[tuple[int, str]] = field(default_factory=list)

    def add(self, hour: int, text: str) -> None:
        self.entries.append((hour, text))
        self.entries.sort(key=lambda e: e[0])

    def render(self) -> str:
        if not self.entries:
            return "(nothing yet)"
        return "\n".join(f"{h:02d}:00 {t}" for h, t in self.entries)
