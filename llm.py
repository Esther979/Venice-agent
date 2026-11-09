"""Language model backends. `mock` runs the whole pipeline offline, with deliberate errors and noise, so the
checks and metrics can be tested before any token is spent. Its numbers mean nothing about real models."""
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
        _load_env()
        from google import genai
        from google.genai import types
        if not os.environ.get("GEMINI_API_KEY"):
            raise SystemExit("Set GEMINI_API_KEY in .env or the environment first.")
        self.client, self.types = genai.Client(), types
        self.model, self.temperature = model, temperature

    def create_cache(self, system: str, text: str, ttl_s: int = 3600) -> str | None:
        """Explicit context cache: the shared memory is sent once and referenced by every later call.
        Returns None (and the run falls back to implicit caching) when the provider refuses, e.g. when the
        text is below the model's minimum cache size."""
        t = self.types
        try:
            c = self.client.caches.create(model=self.model, config=t.CreateCachedContentConfig(
                system_instruction=system, ttl=f"{ttl_s}s",
                contents=[t.Content(role="user", parts=[t.Part(text=text)])]))
            return c.name
        except Exception as e:
            print(f"  explicit cache refused ({e.__class__.__name__}: {str(e)[:160]}); using implicit caching")
            return None

    def delete_cache(self, name: str | None) -> None:
        if name:
            try:
                self.client.caches.delete(name=name)
            except Exception:
                pass

    def complete(self, system: str, prompt: str, meta: dict | None = None,
                 cache: str | None = None) -> tuple[str, dict]:
        t = self.types
        cfg = dict(temperature=self.temperature, response_mime_type="application/json")
        cfg |= {"cached_content": cache} if cache else {"system_instruction": system}
        for attempt in range(5):
            try:
                r = self.client.models.generate_content(model=self.model, contents=prompt,
                                                        config=t.GenerateContentConfig(**cfg))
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


def _load_env() -> None:
    try:
        from dotenv import load_dotenv     # optional: read keys from .env
        load_dotenv()
    except ImportError:
        pass


class OpenAICompatLLM:
    """Any server that speaks the OpenAI chat-completions API (most university gateways, vLLM, Ollama, ...).

    Configured only through the environment (or .env), so no secret is ever written in the code:
      LLM_BASE_URL   e.g. https://<your school gateway>/v1
      LLM_API_KEY    the secret
      LLM_MODEL      model name as the server lists it (python check_llm.py prints the list)
      LLM_MAX_TOKENS optional, default 4096 (a day plan is about 1-2k tokens; too low truncates the JSON)
      LLM_EXTRA_BODY optional JSON merged into every request, e.g. to switch off the reasoning of a thinking
                     model: {"chat_template_kwargs": {"enable_thinking": false}}. Reasoning tokens count as
                     output, so a thinking model can spend the whole LLM_MAX_TOKENS before writing any JSON.
    There is no explicit cache in this API: --cache explicit falls back to implicit, and metrics.json
    records explicit_cache_used = false. Servers that report prompt_tokens_details.cached_tokens are logged.
    """

    def __init__(self, model: str | None, temperature: float = 0.7):
        _load_env()
        from openai import OpenAI
        base, key = os.environ.get("LLM_BASE_URL"), os.environ.get("LLM_API_KEY")
        if not base or not key:
            raise SystemExit("Set LLM_BASE_URL and LLM_API_KEY in .env first (see .env.example).")
        self.model = model or os.environ.get("LLM_MODEL")
        if not self.model:
            raise SystemExit("No model: pass --model or set LLM_MODEL. `python check_llm.py` lists the server's models.")
        self.client = OpenAI(base_url=base, api_key=key)
        self.temperature = temperature
        self.max_tokens = int(os.environ.get("LLM_MAX_TOKENS", "4096"))
        self.extra_body = json.loads(os.environ.get("LLM_EXTRA_BODY") or "null")
        self.json_mode = True                      # switched off once if the server rejects it

    def create_cache(self, system: str, text: str, ttl_s: int = 3600) -> str | None:
        print("  explicit cache not available on an OpenAI-compatible server; using implicit caching")
        return None

    def delete_cache(self, name: str | None) -> None:
        pass

    def complete(self, system: str, prompt: str, meta: dict | None = None,
                 cache: str | None = None) -> tuple[str, dict]:
        import openai
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
        for attempt in range(5):
            kw = dict(model=self.model, messages=msgs, temperature=self.temperature, max_tokens=self.max_tokens)
            if self.json_mode:
                kw["response_format"] = {"type": "json_object"}
            if self.extra_body:
                kw["extra_body"] = self.extra_body
            try:
                r = self.client.chat.completions.create(**kw)
            except openai.BadRequestError as e:
                if self.json_mode and ("response_format" in str(e) or "json" in str(e).lower()):
                    print("  server rejects JSON mode; continuing without it (the prompt still asks for JSON)")
                    self.json_mode = False
                    continue
                raise
            except (openai.RateLimitError, openai.APIConnectionError, openai.InternalServerError) as e:
                if attempt == 4:
                    raise
                wait = 2 ** attempt * 5
                print(f"  API error ({e.__class__.__name__}), retrying in {wait}s")
                time.sleep(wait)
                continue
            u = r.usage
            det = getattr(u, "prompt_tokens_details", None) if u else None
            cdet = getattr(u, "completion_tokens_details", None) if u else None
            if r.choices and r.choices[0].finish_reason == "length":
                print(f"  output cut at LLM_MAX_TOKENS={self.max_tokens}; raise it in .env if parse failures follow")
            return (r.choices[0].message.content or "") if r.choices else "", {
                "calls": 1,
                "prompt_tokens": getattr(u, "prompt_tokens", 0) or 0,
                "output_tokens": getattr(u, "completion_tokens", 0) or 0,
                "cached_tokens": getattr(det, "cached_tokens", 0) or 0,
                "thinking_tokens": 0,
                "reasoning_tokens_in_output": getattr(cdet, "reasoning_tokens", 0) or 0}
        raise RuntimeError("unreachable")


TOP_TO_USE = {"CASA": "house", "BOTTEGA": "bottega", "MAGAZZINO": "warehouse", "MIXED": "house_and_bottega"}


class MockLLM:
    """Behaves like a careless model. What it 'knows' comes from meta, filled by run_day.py:
    visible parcels, the shared event description (if any), facts heard in conversations."""

    def __init__(self, seed: int = 0, error_rate: float = 0.3):
        self.rng, self.err = random.Random(seed), error_rate

    def create_cache(self, system: str, text: str, ttl_s: int = 3600) -> str | None:
        return "mock-cache"

    def delete_cache(self, name: str | None) -> None:
        pass

    def complete(self, system: str, prompt: str, meta: dict | None = None,
                 cache: str | None = None) -> tuple[str, dict]:
        m = meta or {}
        if os.environ.get("MOCK_LATENCY_S"):              # simulate server latency, to measure --workers
            time.sleep(float(os.environ["MOCK_LATENCY_S"]))
        out = getattr(self, f"_{m.get('task', 'plan')}")(m)
        text = json.dumps(out)
        ptok = len(prompt) // 4 + len(system) // 4
        cached = m.get("shared_chars", 0) // 4 if cache else 0
        return text, {"calls": 1, "prompt_tokens": ptok + cached, "output_tokens": len(text) // 4,
                      "cached_tokens": cached, "thinking_tokens": 0}

    def _event(self, m):
        return {"location": CHURCH, "start_hour": 10, "end_hour": 12, "kind": ["mass", "procession"],
                "description": "mock"}

    def _plan(self, m):
        rng = self.rng
        home, work = m.get("home") or OUTSIDE, m.get("workplaces") or []
        parcels, others = m["parcels"], [a for a in m["agents"] if a != m["agent_id"]]
        ev = m.get("event")
        slots = []
        for h in range(6, 22):
            loc = home if h < 8 or h >= 20 else (work[0] if work and 9 <= h <= 17 else rng.choice(parcels + [CHURCH]))
            if ev and h == ev["start_hour"] and rng.random() < 0.6:
                loc = ev["location"]
            slots.append({"hour": h, "location": loc, "activity": "mock activity", "meets": []})
        for inv in m.get("invitations", []):             # accept most invitations
            if rng.random() < 0.7:
                s = slots[inv["hour"] - 6]
                s["location"], s["meets"] = inv["location"], [inv["from"]]
        for _ in range(2):                               # propose meetings; some are one-sided
            if rng.random() < 0.6:
                s = rng.choice(slots[2:14]); s["meets"] = [rng.choice(others)]
        if rng.random() < self.err:                      # same hour twice
            slots.append(dict(slots[5]))
        if m.get("repair"):
            slots = slots[:16]
            for s in slots:
                s["meets"] = [b for b in s["meets"] if b in m.get("allowed_meets", {}).get(s["hour"], [])]
        return {"slots": slots}

    def _dialogue(self, m):
        known = list(m["known_a"].items()) + list(m["known_b"].items())
        self.rng.shuffle(known)
        mentions = [{"about": o, "field": f, "value": v} for (o, f), v in known[:3]]
        say = {"yes": "vacant", "no": "rented", "house_and_bottega": "house and bottega",
               "mass+procession": "mass and procession"}
        lines = [{"speaker": m["a"], "text": f"{x['about']} {x['field']} {say.get(x['value'], x['value'])}"}
                 for x in mentions]
        if mentions and self.rng.random() < 0.5:           # like the real model: one fact listed, never said
            mentions.append({"about": "EV1", "field": "start_hour", "value": "8"})
        return {"lines": lines or [{"speaker": m["a"], "text": "nothing"}], "mentions": mentions}

    def _interview(self, m):
        rng, answers = self.rng, []
        for obj, kind in m["objects"].items():
            fields = ["use", "vacant"] if kind == "parcel" else ["location", "start_hour", "kind"]
            a = {"about": obj}
            for f in fields:
                v = m["known"].get((obj, f))
                if v is not None and rng.random() < 0.9:
                    a[f] = v
                elif kind == "event" and rng.random() < 0.6:      # careless guess about the event
                    a[f] = {"location": rng.choice([CHURCH] + m["parcels"][:5]),
                            "start_hour": rng.choice([8, 9, 10, 11, 17]),
                            "kind": rng.sample(["mass", "procession", "fair"], rng.choice([1, 2]))}[f]
                else:
                    a[f] = "unknown"
            answers.append(a)
        return {"answers": answers}


def make_llm(backend: str, model: str | None, seed: int):
    if backend == "mock":
        return MockLLM(seed)
    if backend == "openai":
        return OpenAICompatLLM(model)
    return GeminiLLM(model or "gemini-2.5-flash")
