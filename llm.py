"""Language model backends. `mock` runs the whole pipeline offline, with
deliberate errors, so the checker and the metrics can be tested before any
token is spent. Its numbers mean nothing about real models."""
from __future__ import annotations

import json
import os
import random
import time

from world import CHURCH, OUTSIDE


class Usage(dict):
    def add(self, other: dict) -> None:
        for k, v in other.items():
            self[k] = self.get(k, 0) + (v or 0)


class GeminiLLM:
    """Same SDK as FDHSim (2025), so results are comparable with the 2025 runs."""

    def __init__(self, model: str, temperature: float = 0.7):
        from google import genai
        from google.genai import types
        if not os.environ.get("GEMINI_API_KEY"):
            raise SystemExit("Set GEMINI_API_KEY first.")
        self.client, self.types = genai.Client(), types
        self.model, self.temperature = model, temperature

    def complete(self, system: str, prompt: str, meta: dict | None = None) -> tuple[str, dict]:
        for attempt in range(5):
            try:
                r = self.client.models.generate_content(
                    model=self.model, contents=prompt,
                    config=self.types.GenerateContentConfig(
                        system_instruction=system, temperature=self.temperature,
                        response_mime_type="application/json"))
                u = r.usage_metadata
                return r.text or "", {
                    "calls": 1,
                    "prompt_tokens": getattr(u, "prompt_token_count", 0) or 0,
                    "output_tokens": getattr(u, "candidates_token_count", 0) or 0,
                    "cached_tokens": getattr(u, "cached_content_token_count", 0) or 0,
                    "thinking_tokens": getattr(u, "thoughts_token_count", 0) or 0}
            except Exception as e:                     # back off only on rate limits / server errors
                code = getattr(e, "code", None)
                if attempt == 4 or code not in (429, 500, 502, 503, 504):
                    raise
                wait = 2 ** attempt * 5
                print(f"  API error ({e.__class__.__name__}), retrying in {wait}s")
                time.sleep(wait)
        raise RuntimeError("unreachable")


class MockLLM:
    def __init__(self, seed: int = 0, error_rate: float = 0.3):
        self.rng, self.err = random.Random(seed), error_rate

    def complete(self, system: str, prompt: str, meta: dict | None = None) -> tuple[str, dict]:
        m = meta or {}
        rng, err = self.rng, self.err
        home, work = m.get("home") or OUTSIDE, m.get("workplaces") or []
        parcels, others = m["parcels"], [a for a in m["agents"] if a != m["agent_id"]]
        slots = []
        for h in range(6, 22):
            loc = home if h < 8 or h >= 20 else (work[0] if work and 9 <= h <= 17 else rng.choice(parcels + [CHURCH]))
            slots.append({"hour": h, "location": loc, "activity": "mock activity", "meets": [], "claims": []})
        for inv in m.get("invitations", []):             # accept most invitations
            if rng.random() < 0.7:
                s = slots[inv["hour"] - 6]
                s["location"], s["meets"] = inv["location"], [inv["from"]]
        if rng.random() < err:                           # one-sided meeting
            s = rng.choice(slots[2:14]); s["meets"] = [rng.choice(others)]
        if rng.random() < err:                           # wrong claim
            rng.choice(slots)["claims"].append({"about": rng.choice(parcels), "field": "trade", "value": "vino"})
        if rng.random() < err:                           # same hour twice
            slots.append(dict(slots[5]))
        if work and rng.random() < 0.8:                  # correct claim about own premises
            slots[4]["claims"].append({"about": work[0], "field": "occupant", "value": m["name"]})
        if m.get("repair"):                              # repair removes what it was told about
            slots = [s for i, s in enumerate(slots) if i < 16]
            for s in slots:
                s["claims"] = [c for c in s["claims"] if c.get("value") != "vino"]
                s["meets"] = [b for b in s["meets"] if b in m.get("allowed_meets", {}).get(s["hour"], [])]
        text = json.dumps({"slots": slots})
        return text, {"calls": 1, "prompt_tokens": len(prompt) // 4, "output_tokens": len(text) // 4,
                      "cached_tokens": 0, "thinking_tokens": 0}


def make_llm(backend: str, model: str, seed: int):
    return MockLLM(seed) if backend == "mock" else GeminiLLM(model)
