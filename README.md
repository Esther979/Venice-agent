# Venice 1740: one parish as one population (MVP, week 8)

Standalone project 1, FDH 2026. Baseline: the 2025 project (FDHSim, https://github.com/NervzZ/FDHSimVenice).

## What changes from 2025
2025 generated one scene at a time and checked it with a second LLM (evaluator scores varied by up to 45 points).
Here the checks are symbolic: the register is turned into facts a program verifies without a model, and the
agents produce a structured day plan (JSON) before any prose. Narrative generation comes after week 8, on top of
validated plans, reusing the 2025 step-by-step prompts.

Every agent attribute carries provenance (`attested:<uid>` or `synthesized`). The MVP instantiates only attested
people (tenants, owner-occupiers, non-resident shop tenants), so `share_attested = 1.0`; the synthetic layer
(servants, children, lodgers) is added later and reported separately.

## Files
- `world.py`: register -> parcels, agents, locations, shared prompt context
- `constraints.py`: schedule checks, claim verdicts (supported / contradicted / unverifiable), inter-agent checks
- `agents.py`: prompts (shared context first, so the provider can cache it)
- `llm.py`: Gemini backend (same SDK as FDHSim) and an offline mock that injects errors
- `run_day.py`: runs one parish for one day in `independent` or `coordinated` mode, writes `runs/<name>/`

## Setup
    git clone https://github.com/epfl-timemachine/venice-1740-landregister.git
    pip install -r requirements.txt
    export GEMINI_API_KEY=...

## Steps and gates (do not start a step before the previous gate passes)
1. **World.** `python -c "from world import build_world; print(build_world('venice-1740-landregister/1740_Catastici_2026-05-12.tsv','San Boldo').stats)"`
   Gate: records 59, households_attested 48, non_resident_workers 4, vacant_parcels 3, agents 52.
2. **Hand-audit the world.** Run step 3 once, open `runs/*/world.json`, compare 20 agents with the TSV
   (name/occupation split, home, workplaces). Gate: at least 19 of 20 correct; fix `world.py` otherwise.
3. **Mock runs.** `python run_day.py --backend mock --mode independent` then `--mode coordinated`.
   Gate: independent shows every injected error type (two_places_at_once, contradicts_trade, meeting_not_mutual);
   coordinated ends with meeting_mutual_rate 1.0. This proves the checker catches what it should. Mock numbers mean nothing else.
4. **Commit `predictions.md`.** Gate: the commit exists before any real run.
5. **Small real run.** `python run_day.py --backend gemini --mode independent --limit 5`.
   Gate: parse_failures 0, read `prompt_sample.txt` and all 5 schedules by hand, note tokens_per_agent_day.
6. **Full parish, both modes, 3 runs each** (the 2025 group showed large run-to-run variance).
7. **Audit the instrument.** Take 30 claim verdicts from `claims.jsonl` at random and judge them by hand.
   Gate: at least 27 of 30 agree with the checker; otherwise fix `constraints.verdict` before reporting.
8. **Compare with predictions.** Fill a table: predicted, measured, refuted or not. This is the week 8 MVP.

## Design decisions to defend in the report
- A trade claimed at a plain house is `unverifiable`, not `contradicted` (work at home was common). Revisit after the audit.
- "Home at 06:00 and 21:00" is a modelling rule, reported in its own layer (`rule`), never mixed with register facts.
- Coordinated mode works like a commit protocol: agents run in register order; a meeting with an agent already
  committed must match now; a meeting with a later agent becomes an invitation; declined or failed meetings are
  removed on both sides. Its cost (repairs, aborts, tokens) is the measured price of consistency.
- One repair call at most (2025: refinement gains come in the first round, later rounds degrade good texts).
