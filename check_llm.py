"""Check the school model server before any experiment. Reads LLM_BASE_URL, LLM_API_KEY (and LLM_MODEL) from .env.

  python check_llm.py               # 1. list the models the server offers
  python check_llm.py --model NAME  # 2. one tiny JSON call with that model

Prints no secret.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from llm import OpenAICompatLLM, _load_env
from agents import parse


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=None)
    args = ap.parse_args()
    _load_env()
    base = os.environ.get("LLM_BASE_URL")
    if not base or not os.environ.get("LLM_API_KEY"):
        sys.exit("LLM_BASE_URL or LLM_API_KEY missing in .env")
    print(f"server: {base}")

    from openai import OpenAI
    client = OpenAI(base_url=base, api_key=os.environ["LLM_API_KEY"])
    try:
        models = sorted(m.id for m in client.models.list())
        print(f"{len(models)} models offered:")
        for m in models:
            print(f"  {m}")
    except Exception as e:
        print(f"could not list models ({e.__class__.__name__}: {str(e)[:200]})")
        print("ask the course staff for the model name, then run: python check_llm.py --model <name>")
        models = []

    model = args.model or os.environ.get("LLM_MODEL")
    if not model:
        print("\nnext: put one of these names in .env as LLM_MODEL=..., or run python check_llm.py --model <name>")
        return
    llm = OpenAICompatLLM(model)
    text, usage = llm.complete("Return JSON only.",
                               'Return {"slots": [{"hour": 6, "location": "PARISH_CHURCH", "activity": "test", "meets": []}]}')
    data = parse(text)
    print(f"\nmodel: {model}")
    print(f"json mode accepted: {llm.json_mode}")
    print(f"usage: {json.dumps(usage)}")
    print(f"raw answer (first 300 chars): {text[:300]!r}")
    print("RESULT: OK, the pipeline can parse this model's answer" if data else
          "RESULT: FAILED, the answer is not the expected JSON; send the raw answer above to the group")


if __name__ == "__main__":
    main()
