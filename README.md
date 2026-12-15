# Venice 1740: one parish as one population (MVP, week 8)

Standalone project 1, FDH 2026. Builds on the 2025 single-agent project (FDHSim, https://github.com/NervzZ/FDHSimVenice)
and asks what changes when one agent becomes a population:

| Question | How it is measured here |
|---|---|
| **Consistency**: does every agent hold the same picture of the same object? | After the day, every agent answers the same interview about shared objects (parcels and the day's event) with closed answers. Metric: pairwise agreement between agents. Vague wording is never judged. |
| **Cost**: can shared memory be generated once for all agents? | `--knowledge shared` builds one shared memory (whole register + ONE generated event description); `--cache explicit` stores it once in the provider cache. `--knowledge local` is the per-agent baseline. Tokens are logged per phase. |
| **Inter-agent communication** | Coordinated meetings (both agents must agree on place and hour) and, for each meeting, a conversation written into both agents' memories. Metric: agreement of pairs that talked vs pairs that did not. |

**Correctness** of single agents (does the text fit 1740 Venice?) is not re-implemented. It follows the 2025
method: an LLM evaluator with four criteria (respect of the initial text, narrative quality, historical coherence,
temporal and spatial coherence), see the evaluation categories and evaluator prompt in
`json archive/Archive Builds/Venice_Chronos_2025-12-11 (Blank).json` of the FDHSimVenice repository.

## Agents
Each agent is a person named in the 1740 register (tenant, owner-occupier, or shop tenant living elsewhere).
As in Park et al., *Generative Agents* (2023, https://doi.org/10.48550/arXiv.2304.03442), each agent is seeded
with one paragraph of semicolon-separated statements, including its relationships to other agents. Here every
statement comes from the register: home, rent, workplaces, landlord, tenants, co-tenants of the same landlord,
neighbours on the same street. Each agent keeps a memory stream of its day (plan and conversations). Agents
describe places, properties and the event, never each other.

## Files
- `world.py`: register -> parcels, agents, identity paragraphs with relations, shared and local context
- `memory.py`: shared memory (built once) and per-agent memory streams
- `events.json`: the day's event per parish, with sources: San Boldo (16 May), San Fantin (24 July) and
  San Giovanni Grisostomo (27 January, Tridentine calendar; 201 records, the third parish for P10)
- `agents.py`: prompts (one system prompt for all tasks, shared memory first so it can be cached)
- `constraints.py`: schedule checks, meeting checks, interview consistency
- `summarize.py`: predictions table over `results/` (and `runs/`), means per configuration
- `backfill_provenance.py`: adds the answer provenance of v13 (first_hand / heard / guess) to older runs
- `spread.py`: follows every parcel fact said in a conversation (true or false against the truth table) to the
  agents who absorbed it in the interview and those who passed it on; lists contested parcels. Since v15 it also
  gives each fact an origin (first_hand, first_hand_misread, hearsay, speaker_guess, extraction_error) and
  computes the `misinformation` block per run (`--write-metrics` stores it in metrics.json): false-fact rate,
  absorption of false vs true facts, fidelity, contamination share, two-hop spread, corrections, conversation
  places, seat concentration, and the information-volume table
- `llm.py`: OpenAI-compatible backend (school server), Gemini backend with explicit cache, offline mock
- `check_llm.py`: lists the server's models and tests one JSON call
- `run_day.py`: phases 1 shared memory, 2 plans, 3 conversations, 4 interviews; writes `runs/<name>/`
  - `trace.jsonl`: one line per event (every model call with tokens, violations before/after repair, invitations,
    commits, declines, aborts), written as the run goes. The record for replaying and visualising the protocol.
  - `state.json`: snapshot after every unit of work (one agent planned, one conversation, one interview).
    `python run_day.py --resume runs/<name>` continues an interrupted run; `--crash-after N` tests it offline.
  - `--workers N` (default 4): conversations and interviews call the model from a thread pool; plans stay
    sequential. Results are applied in the main thread in a fixed order, so outputs do not depend on timing.
    A conversation waits for every earlier-hour conversation of either speaker (its prompt carries their
    memory); same-hour conversations are simultaneous. `MOCK_LATENCY_S=0.05 python run_day.py --backend mock`
    simulates server latency to see the speed-up offline. Lower `--workers` if the server rate-limits.

## Setup
    git clone https://github.com/epfl-timemachine/venice-1740-landregister.git
    pip install -r requirements.txt
    cp .env.example .env    # fill LLM_BASE_URL and LLM_API_KEY (school server); never commit .env
    python check_llm.py     # lists the server's models; put one in .env as LLM_MODEL
    python check_llm.py --model <name>   # gate: RESULT: OK

Thinking models (DeepSeek, GLM, ...) count their reasoning as output tokens and can spend the whole
`LLM_MAX_TOKENS` before writing any JSON: every call then fails to parse at exactly 4096 output tokens. Switch the
reasoning off in `.env` with `LLM_EXTRA_BODY={"chat_template_kwargs": {"enable_thinking": false}}` (honoured by
DeepSeek-V4.1-Flash on RCP, not by GLM-5.3-Flash; checked 2026-11-09). `metrics.json` records it in `model_options`.

`--backend openai` talks to any OpenAI-compatible server (the school's model). It has no explicit cache, so
`--cache explicit` falls back to implicit and `explicit_cache_used` is false in metrics.json.
`--backend gemini` is kept for comparison with the 2025 runs.

## Interrupted runs
A full parish is one or two hundred model calls. If the server or the network fails, run
`python run_day.py --resume runs/<name>`: the run's arguments are reloaded from `state.json`, finished agents,
conversations and interviews are skipped, and the trace continues in the same `trace.jsonl` (a `resumed` event marks
the join). An agent whose plan could not be parsed is not retried, because later agents were already planned as if
it were absent. The shared event description is never regenerated. Test offline:

    python run_day.py --backend mock --crash-after 7      # exits after 7 calls
    python run_day.py --resume runs/<the dir it printed>

## Steps and gates (do not start a step before the previous gate passes)
1. **World.** `python -c "from world import build_world; print(build_world('venice-1740-landregister/1740_Catastici_2026-05-12.tsv','San Boldo').stats)"`
   Gate: records 59, households_attested 48, non_resident_workers 4, vacant_parcels 3, mixed_without_work_use 1
   (BLD-0020, "Casa con orto"), agents 52, agents_with_relations 42.
2. **Hand-audit identities.** Run step 3 once, open `runs/*/world.json` and `prompt_sample_plan.txt`. Compare 20 identity
   paragraphs with the TSV (name/occupation split, home, landlord, neighbours). Gate: at least 19 of 20 correct.
3. **Mock runs**, all offline: `python run_day.py --backend mock` with `--knowledge local`, `--dialogue off`,
   `--cache explicit`, `--mode independent`. Gate: every run finishes; `local` shows lower event agreement than `shared`;
   `independent` shows meeting_mutual_rate near 0; `explicit` shows cached tokens > 0. Mock numbers mean nothing else.
4. **Commit `predictions.md`.** Gate: the commit exists before any real run.
5. **Small real run.** `python run_day.py --backend openai --agents A1,A3,A17,A49,A51` (five agents chosen on
   register criteria, see the amendment in `predictions.md`; `--limit 5` takes the first five, all plain residents). Gate: no `*_parse_failures`; read the three
   `prompt_sample_*.txt`, `dialogues.json` and `interviews.json` by hand; check `explicit_cache_used` with `--cache explicit`.
6. **Full parish, 3 runs per configuration:** shared-implicit, shared-explicit, local with dialogue on, local with dialogue off
   (all coordinated), plus independent once for P1.
7. **Audit the instrument.** Take 20 interview answers from `interviews.json` and check by hand that the normalised value
   is what the model meant. Gate: at least 18 of 20. Since 2026-12-15 every run also writes `interviews_raw.json`, the
   model's answers as parsed from its JSON before `normalise_answer`; runs archived before that date have only the
   normalised values, so the audit uses a run from this date on.
8. **Compare with predictions.** `python summarize.py` (add `runs` to include your own runs, `--out results/summary.md`
   to write it) reads every `metrics.json`, averages the runs of each configuration, joins B's
   `validation/metrics.json` when present, and prints the table predicted, measured, refuted or not for P1-P10.
   Pilot runs (fewer agents than the parish) are marked and shown, not tested. This is the week 8 MVP.

## Design decisions to defend in the report
- Closed answer sets in the interview, so agreement never depends on wording; "unknown" is allowed and reported as coverage.
  Changed after the first real 5-agent run (2026-10-01), before any full run: "shop" and "workshop" were merged into
  "bottega" (one word in the register) and "house_and_bottega" was added for mixed parcels, because the two
  disagreements observed (BLD-0027, BLD-0037) came from the answer set, not from the agents.
- Instrument changes after the same run: no person may be named in any output (a conversation had named tenants);
  at most 3 meeting partners per agent per day (`--max-partners`; `--min-partners N` since v15 asks for at least N,
  the frequency factor of P11, counted as `agents_below_min_partners`, never repaired); one conversation per pair per day, at their first
  meeting (the same pair met at 11, 12, 13 and 19 and produced four conversations); `plans_raw.json` keeps plans before
  coordination; aborted meetings are split into mismatches and invitations to agents not run (`--limit`).
- A fact extracted from a conversation enters memory only if the conversation text states it (`mention_supported`
  in `constraints.py`, a word check, no model; a parcel fact must sit in a sentence naming the parcel id). Added
  after the second real 5-agent run (2026-10-01), before any full run: the model listed `EV1 start_hour = 8`, the hour
  of the conversation, although nobody said it, and this invented fact spread to all five agents.
  `facts_listed_but_not_said` in metrics.json measures how often this happens.
- The event's `kind` is multi-choice (mass, procession, market, fair, other), decided on 2026-10-01 before any full
  run: a feast can be a mass and a procession, and a single choice counted "mass and procession" vs "mass" as a
  contradiction (observed: 3 procession vs 2 mass after a conversation that named both). Reported per field:
  `pairwise_agreement` = identical sets (strict; this is the value inside `agreement_event` used by the
  predictions, unchanged), `mean_jaccard` = shared choices / all choices of the pair (partial credit), and
  `mean_choices_per_answer` (a model that ticks everything would inflate agreement; this shows it).
- Local knowledge = own parcels + parcels on the same street; an assumption about what an inhabitant knows first-hand.
- One model call writes both sides of a conversation (cheaper than one call per utterance as in Park et al.).
- The memory stream is passed whole (one day is short); no retrieval scoring and no reflection in the MVP.
- Coordinated mode works like a commit protocol; its repairs and aborts are the measured price of consistent meetings.
- One repair call at most (2025: refinement gains come in the first round, later rounds degrade good texts).
- A MIXED entry is a workplace only if its `PP_Function_MID` names a working use (`WORK_MID` in `world.py`); TOP
  alone counted "Casa con orto" as one. MID has its own errors (San Fantin FAN-0048, "Casa senza botega", is
  coded BOTTEGA,CASA), so the per-parcel truth table of `verify.py` is reviewed by hand. The interview still draws
  its parcels from TOP (working TOP or vacant), unchanged, so BLD-0020 stays an interview object.
- Every interview answer carries its provenance: `first_hand` (own register lines), `heard` (from a conversation),
  `guess` (neither) or `unknown`. Coverage alone cannot tell heard from guessed, which is why P7 was restated as P7b.
- A meeting can only be held at a register parcel or `PARISH_CHURCH`. `OUTSIDE_PARISH` stands for the rest of the
  city, so two agents who both write it at the same hour are not in one place: it is a violation
  (`meeting_outside_parish`), repaired like the others, and never becomes an invitation or a conversation.
- Access rule (`--access private`, v15, after the mid-term review): a register entry with a dwelling use and no
  working use is a private house, open only to its own household; entries with a working use are open to everyone
  from 8:00 to 18:00 and to their own household or workers at any hour; `PARISH_CHURCH` and `OUTSIDE_PARISH` at any
  hour (`World.may_enter`). The rule is written into the plan prompt (`access_rule_text`), checked before commit
  (`access:in_private_house`, `access:premises_closed`, `meetings:meeting_in_private_house`), listed in the repair
  prompt, dropped in coordinated mode if it survives (`meeting_dropped_private_house`), and after planning a mutual
  meeting that breaks it counts as declared, not held (`meeting_not_allowed_here`). The default `open` leaves every
  earlier run unchanged; the run name gains `_acc-private` (and `_minN` for a partner target).
- Known limits: name matching is exact after normalisation, so family variants ("Giacomo Modena" and
  "Giacomo e Fratello Modena") stay separate agents; agents are planned in register order, which may bias who gets
  to propose meetings.

## Data validation

Regenerate the UID-level land-register truth table and the validation exports from the published runs:

```bash
python build_truth_table.py --tsv venice-1740-landregister/1740_Catastici_2026-05-12.tsv
python verify.py --results results --truth-table validation/truth_table.csv --out validation
python test_verify.py
```

The accepted group decisions, metric definitions and findings are in `validation/README.md` and
`validation/report.md`. The validator evaluates register-backed facts; it does not convert those rates into the
2025 narrative evaluator's four scores.
