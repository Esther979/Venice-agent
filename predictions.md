# Pre-registered predictions (commit this file BEFORE the first real run)

Setup: parish San Boldo (59 records, 52 agents), one day, 06:00-21:00, event EV1 (events.json), interview on
8 parcels + EV1, model gemini-2.5-flash unless changed here. 3 runs per configuration.
Each prediction states what would refute it. Edit the numbers as a group, then `git commit` with a date.
Model: mistralai/Mistral-Small-3.2-24B-Instruct-2506 on EPFL RCP (https://inference.rcp.epfl.ch/v1), chosen on 2026-10-01 by a format check (JSON accepted, fewest output tokens; Qwen3.6-35B-A3B used about 5x more output tokens).
P9 is not applicable: the RCP server is OpenAI-compatible and has no explicit cache.


Consistency means agreement between agents (interview answers), never correctness. Correctness of the
generated text follows the 2025 evaluator (FDHSim) and is not predicted here.

| # | Prediction | Configuration | Refuted if |
|---|---|---|---|
| P1 | Without coordination, fewer than 20% of declared meetings are mutual | independent | meeting_mutual_rate >= 0.20 |
| P2 | One repair round removes at least 70% of pre-commit violations | coordinated | violations_after_repair / violations_before_repair > 0.30 |
| P3 | When each agent imagines the event, agents disagree about it | local, dialogue off | agreement_event >= 0.50 |
| P4 | One shared description makes the event consistent | shared | agreement_event < 0.90 |
| P5 | Parcels known from the shared register are answered consistently (sanity check of the instrument) | shared | agreement_parcel < 0.95 |
| P6 | Conversations spread knowledge: pairs that talked agree more about the event than pairs that did not | local, dialogue on | agreement_event.talked - agreement_event.not_talked < 0.15, or pairs_event.talked < 20 (too few to say) |
| P7 | Conversations raise coverage: agents can answer about more parcels than they know first-hand | local, dialogue on vs off | by_field.parcel.use.coverage rises by less than 0.05 |
| P8 | Shared memory without explicit cache costs more per agent-day than local knowledge, because every prompt carries the whole register | shared-implicit vs local | tokens_per_agent_day ratio < 1.5 |
| P9 | The explicit cache removes most of that cost: at least 60% of prompt tokens are served from the cache | shared-explicit | cached_tokens_total / prompt tokens < 0.6, or the provider refuses the cache |
| P10 | Prompt tokens per agent-day grow linearly with the number of parish records in shared mode | shared-implicit, San Fantin vs San Boldo | ratio outside 1.1-1.4 (records ratio 74/59 = 1.25) |

If P8 and P10 hold, a whole-city run cannot carry the whole register in every prompt: it needs the explicit
cache (P9) or local knowledge plus conversations (P6, P7). That trade-off between cost and consistency is the
scaling result of the project.
