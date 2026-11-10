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

## Amendment, 2026-11-09 (committed before any real run with the selected agents)

The predictions P1-P10 above are unchanged. This amendment records what changed around them.

**Model.** The RCP key used on 2026-10-01 was blocked. The key issued on 2026-11-09 has no access to
`mistralai/Mistral-Small-3.2-24B-Instruct-2506`. Format check on 5 agents with the models it can reach:
`google/gemma-4-E2B-it` proposes no meetings (no conversation phase); `zai-org/GLM-5.3-Flash` and
`deepseek-ai/DeepSeek-V4.1-Flash-1017` with reasoning on spend the 4096 output tokens on reasoning, and every
conversation call fails to parse; GLM does not honour the switch that turns reasoning off.
New model: **`deepseek-ai/DeepSeek-V4.1-Flash-1017` with `LLM_EXTRA_BODY={"chat_template_kwargs":
{"enable_thinking": false}}`**, temperature 0.7, max_tokens 4096 (`model_options` in metrics.json).
The six Mistral runs of 2026-10-01 stay in `results/` as smoke tests and are not compared number for number
with later runs. Runs already made on the new model before this amendment: three connectivity checks with the
first five agents (`--limit 5`; two in scratch, one in `runs/`, 11:19). None with the agents selected below.

**Cache.** P9 stays not applicable as written: it is about the explicit cache, and the server has none. The
server now reports cached prompt tokens under implicit caching (17k of 31k tokens in the 11:19 check). We
report `cached_tokens_total / prompt tokens` per configuration as an exploratory measure next to P9's 0.6
line; it is not a test of P9. P8 keeps its criterion (`tokens_per_agent_day`); `uncached_tokens_per_agent_day`
is reported beside it.

**Five agents until launch.** Until the full-parish launch every real run uses 5 agents. P1-P10 are stated
for the full parish (52 agents) and are decided only there; P6, for instance, needs `pairs_event.talked >= 20`,
which 5 agents cannot give. The 5-agent runs are pilots: they check the instrument and show the direction of
each effect, not a verdict.

**Which five.** The first five in register order are all residents of plain houses next to the church; in
`local` mode they know 3 of the 8 interview parcels between them (coverage 0.15, 3 comparable pairs). They are
replaced by five agents chosen on register criteria, fixed here before running:
- A1, the pievano: the only agent with an attested office;
- A3 and A49: the one landlord-tenant pair whose tenant is a non-resident shop tenant (A49 holds BLD-0005);
- A17 and A51: a resident craftsman and a non-resident shop tenant on the same street (In fondo al campo di
  S. Agostin), where two interview parcels lie (BLD-0019, BLD-0020).

Command: `--agents A1,A3,A17,A49,A51`. Pilot configurations, one run each: shared (coordinated, dialogue on);
local, dialogue on; local, dialogue off; independent (shared, dialogue on). Interview unchanged: 8 parcels + EV1.

## Amendment, 2026-11-10 (before any full-parish run)

**No meeting outside the parish.** `OUTSIDE_PARISH` is a placeholder for the rest of the city, not a place, so two
agents who both write it at the same hour are not together. From this date a meeting counts as mutual (P1) only at
a register parcel or `PARISH_CHURCH`; a meeting written at `OUTSIDE_PARISH` is a violation
(`meeting_outside_parish`), is shown to the agent in the repair round (P2) and never becomes an invitation or a
conversation. None of the 25 conversations in the runs published so far took place there, so no published number
changes. Interview questions and answer sets are unchanged.

**Group decisions of 2026-11-10 (instrument unchanged).** Put to the whole group and accepted: (1) the interview
answer set stays as it is, no `composite` option; a parcel whose register use has no single option
(BLD-0044, FAN-0054d) is scored "partially answered, unverifiable" by the verifier; (2) the answer explanation keeps
`warehouse = magazzino` and does not add the Venetian spelling `magazen`, so the repeated BLD-0005 answer
(`bottega` for "Magazen da Salumi") stays a finding to report, not a hint to remove. The interview stays at
8 parcels + EV1 as pre-registered. Truth table rulings for FAN-0043 (house), FAN-0054d (composite) and FAN-0061
(house_and_bottega), and the FAN-0048 override (house), are confirmed by the group; they live in
`validation/truth_table.csv`.
