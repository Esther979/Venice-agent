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

## Amendment, 2026-11-10, evening (before the first 15-agent run)

**Fifteen agents for the MVP.** Five agents give 1-2 conversations a day and 10 interview pairs: P6 (needs 20
talked pairs) and P7 (knowledge has to travel) cannot be observed. The MVP therefore runs 15 of the 52 agents,
chosen so that every street holding an interview parcel is represented and 3 of the 4 non-resident workers are
in: the five pilots A1, A3, A17, A49, A51; Nella Calesella A4, A5, A6 (BLD-0005, BLD-0024); Zo del Ponte Storto
A10, A11, A50 (BLD-0012); A31, resident of BLD-0037; Calle delle Ocche A32, A33 (BLD-0039); Corte di Ca' da Mula
A22 (BLD-0027). Command: `--agents A1,A3,A4,A5,A6,A10,A11,A17,A22,A31,A32,A33,A49,A50,A51`.
105 interview pairs. P6 is judged on the three runs of the configuration pooled (talked pairs summed), since
one 15-agent day gives 5-8 conversations. P1-P10 otherwise unchanged; 15 of 52 is still a pilot in the sense of
the 2026-11-09 amendment, so the table says "would hold / would be refuted" until the group decides that the
MVP result is the 15-agent result.

**P7b, stated after the first 15-agent run (post hoc, 2026-11-10 evening).** P7 measures coverage, the share of
interview questions answered with something other than unknown. In the 15-agent run coverage was lower with
dialogue on (0.18) than off (0.23), yet three agents answered correctly about parcels they could only have heard
of in a conversation (A32 on BLD-0037, A5 on BLD-0005, A11 on BLD-0012), and the dialogue-off run had 20 guessed
answers against 8. Coverage mixes what was heard with what was guessed, so P7 as written cannot see knowledge
travelling. From v13 `run_day.py` labels every interview answer `first_hand` (the parcel is in the agent's own
register lines), `heard` (a fact about it entered memory from a conversation), `guess` (neither) or `unknown`
(`answer_provenance` in metrics.json, `provenance` in interviews.json; `backfill_provenance.py` adds it to
runs from 2026-11-09 on). P7b, as first written: at least 3 heard answers per run, 80% repeating the heard value. Redefined the same
evening after the three rounds (7 heard answers in 3 runs, all faithful): the interview asks about 8 of 59
parcels, so most facts that travel (17 with a hearer in 3 runs) fall outside its window and the per-run count
measures the window, not the travelling. P7b is now two numbers: volume, the parcel facts that entered the
memory of an agent who did not know the parcel first-hand (`spread.py`, "with a hearer"; 0 by construction with
dialogue off), at least 1 per run; and fidelity, the share of heard interview answers that repeat the heard
value, at least 0.80. P7 stays in the table as pre-registered and is reported as refuted;
P7b is a post-hoc restatement and is reported as such. Guess counts with dialogue on and off are reported next to it.

## Amendment, 2026-12-11 (after the mid-term review, before any run with the new factors)

The mid-term review asked three things: where an error enters and which measures show that it travelled; which
factors move meetings and knowledge (frequency, information volume); and a constraint on who may talk where.
Runs stay one day long. Three predictions are added, stated before the first run with `--min-partners` or
`--access private`. P1-P10 and P7b are unchanged and keep being judged on the baseline runs only (no partner
target, open access).

**Error origin and misinformation measures (`spread.py`, v15).** Every parcel fact that entered memory now
carries an origin: `first_hand` (the speaker knows the parcel from its own register lines and said the
register's value), `first_hand_misread` (knows it first-hand, said a false value), `hearsay` (had it from an
earlier conversation), `speaker_guess` (neither), `extraction_error` (no transcript line naming the parcel
carries a word for the value: the fact-extraction step wrote it, nobody said it). Per run `metrics.json`
gets a `misinformation` block: false-fact rate among facts with a hearer, absorption rate of false vs true
facts, fidelity, contamination share (contradicted interview answers whose provenance is heard, over all
contradicted answers), two-hop spread, corrections (a hearer of a false fact later hears the true value /
answers the true value), conversation places and the seat share of the three most-talking agents. These are
descriptive; the predictions below use some of them.

**Frequency factor (`--min-partners N`).** The plan prompt asks every agent to meet at least N and at most
3 different people; nothing else changes, and falling short is counted (`agents_below_min_partners`), not
repaired. Levels: 0 (the baseline runs of 2026-11-10), 2, 3; local knowledge, coordinated, dialogue on,
the 15 agents of the evening amendment, 3 runs per level.

**Access rule (`--access private`).** A register entry with a dwelling use and no working use is a private
house, open only to its own household (home or workplace of the agent); entries with a working use are open
to everyone from 8:00 to 18:00 and to their own household or workers at any hour; PARISH_CHURCH and
OUTSIDE_PARISH at any hour. The rule is given in the plan prompt, checked before commit
(`access:in_private_house`, `access:premises_closed`, `meetings:meeting_in_private_house`), listed in the
repair prompt, and a meeting that survives repair is dropped in coordinated mode
(`meeting_dropped_private_house`), as for OUTSIDE_PARISH since 2026-11-10. Same configuration as the
frequency factor, 3 runs.

| # | Prediction | Configuration | Refuted if |
|---|---|---|---|
| P11 | Asking for more meetings raises how far facts travel: talked pairs per run rise, two-hop spread appears, and the event-agreement gain of talking does not fall | local, coordinated, dialogue on; min-partners 0 vs 3 | talked pairs per run at level 3 < 1.5 × level 0, or no two-hop fact in the three level-3 runs pooled, or (talked − not talked) at level 3 < 0.10 |
| P12 | More information per conversation is not more accurate information: among facts with a hearer, the false-fact rate in conversations that wrote 3 or more facts into memory is not lower than in conversations that wrote 1 | local, dialogue on, all levels pooled (observational) | false-fact rate (3 or more) < false-fact rate (1) − 0.10, with at least 20 facts in each bin; fewer facts: too few to say |
| P13 | With the access rule, talk concentrates at the open premises and on the people who hold them: every conversation is at a working parcel or the church, the three most-talking agents fill at least half the conversation seats, and conversations per run stay at least half the baseline | local, coordinated, dialogue on; access private vs open | conversations at open places < 1.00, or top-3 seat share < 0.50, or conversations per run < 0.5 × baseline |

Information volume is not a run factor: it is read off the conversations that happened (facts entering memory
per conversation, binned 1 / 2 / 3 or more), because a cap on facts per conversation would change the
extraction step, not what the agents say. The 52-agent full-parish runs, if time allows, use the baseline
configurations and are reported in the same tables; they do not change P1-P13.

## Amendment, 2026-12-14 (post hoc: a truth-table row, stated after the results were seen)

Reading every false fact in the 36 published runs (`results/spread.md`, "Where false facts enter") gives 8
records of 3 parcels. Five are BLD-0005 said to be a `bottega`. The register line is "Magazen da Salumi",
coded MAGAZZINO, so the truth table says `warehouse`; in the transcripts the tenant (A49) says he sells
salumi behind the counter, the neighbours call it a shop, and the fact-extraction step codes it `bottega`
every time. That is not a false belief that travelled: it is the boundary between the register's fiscal
category and the model's reading of the same words, and the most credible source in the parish (the tenant)
sits on the model's side of it. The other three records stay false: BLD-0006 said to be `house_and_bottega`
twice by its own household (the register says "Casa in due soleri"; the model added a shop that is not
there), and BLD-0048 said to be vacant once (a "Casa dominical" with its owner in it).

Proposed change, for B to apply in `validation/truth_table.csv` as for FAN-0054d: BLD-0005 `proposed_use_truth`
= `composite`, `components` = `warehouse|bottega`, `use_truth_status` = `group_decision` once the group
confirms, `review_note` naming this amendment. The same audit, run over every interview parcel
(`audit_truth.py`, `results/category_audit.md`), finds one more row of the same kind: BLD-0020 ("Casa con
orto", tenant Zamaria Fontana *Fenestrer*), said to be `house_and_bottega` in 19 of 237 first-hand answers,
13 of them by the tenant himself (A17): the model reads a trade in the tenant's name as a workshop in the
house. Proposed: `composite`, components `house|bottega`. Two negative cases bound the rule: BLD-0012
("Magazen da Legne") and BLD-0019 ("Magazeni da Oglio") are interview parcels too and draw no wrong
first-hand answer, so the revision is driven by the answers, not by the register wording.

Applied by B on 2026-12-15 (both rows `manual_review_requested` until the group confirms; `verify.py` and
`spread.py` count a `house_and_bottega` answer about a composite of exactly `house|bottega` as supported;
all 36 runs re-verified). With the revised rows the published runs hold 3 false facts with a hearer instead
of 8 (BLD-0006 twice, BLD-0048 once), 11 partial facts, and no contaminated interview answer in any
configuration. One side effect to read with care: a single-component value about a composite parcel
(`warehouse` for BLD-0005) is now partial, not true, so the true-fact counts and the true-absorption rates
of the configurations that talked about BLD-0005 fall accordingly (15-agent baseline 0.33 to 0.24). Under the existing rules a `bottega` answer about a
`composite` parcel is `unverifiable` in `verify.py` and `partial`, not false, in `spread.py`; nothing in the
code changes and no run is repeated. The published tables are regenerated after the row changes.

What this does and does not change. The truth table was fixed before the runs and is changed after seeing
them, so both counts are reported: 8 false facts with the pre-registered table, 3 with the amended row. No
prediction's verdict moves: P12 stays "too few facts", the contamination share of the two baseline runs that
had BLD-0005 among their contradicted answers is recomputed and shown next to the old value. The general
lesson goes into the report: a credibility rule inside the simulation (rank a heard value by the speaker's
relation to the parcel, then by whether the speaker had it first-hand, then by the number of independent
sources; never by recency) can pick the most likely source, but it cannot settle a disagreement about the
category itself, which belongs to the truth table and its human review.

## Correction, 2026-12-15 (a counting error in the two-hop measure, found by C)

While drawing the error-chain view C read the five two-hop records of `results/spread.md` against the
transcripts. In four of them the fact reappears in a later conversation of the hearer, but it is the *third*
agent who says it, about a parcel that agent knows first-hand (A49 on BLD-0004, BLD-0005, BLD-0007); the hearer
only listened twice. `spread.py` checked that the fact was in the later conversation's memory, not who said it.
Fixed the same day: a fact is passed on only when `who_said` of the later line is the hearer; the other case is
kept apart as `co_mentioned`. One genuine two-hop record remains in all 38 runs (min-partners 2, run 113312:
A4 tells A3 at the church at 11:00 that BLD-0006 is a house, A3 repeats it to A49 at 15:00). The three
level-3 runs hold none.

Consequence for P11, judged on its pre-registered criterion: talked pairs per run 6.2 to 10.7 (holds), gain of
talking 0.31 (holds), two-hop at level 3 pooled 0 (fails), so **P11 is refuted** as written. The criterion is not
changed. The report states the two parts that hold, the one that fails, and that the only two-hop fact of the
whole corpus occurred at level 2, so the frequency target does make facts travel further in one day, but not
to a second hop with 15 agents.
