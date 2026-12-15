# Validation outputs

Regenerate the reviewed truth table from the official Catastici TSV, then validate every published run:

```bash
python build_truth_table.py --tsv venice-1740-landregister/1740_Catastici_2026-05-12.tsv
python verify.py --results results --truth-table validation/truth_table.csv --out validation
python test_verify.py
```

The truth-table builder imports `DWELL_MID` and `WORK_MID` from `world.py`. It matches rows by `uid`, reads `PP_Function_MID` for use, and marks a parcel vacant when `PP_Function_PROPERTY` contains `VUOTA`.

## Agreed mappings

- `FAN-0043`: `house`, with `ospizio` noted for review.
- `FAN-0048`: override to `house`; the source text is “Casa senza botega” and its MID is miscoded as `BOTTEGA,CASA`.
- `FAN-0054d`: `composite`, components `bottega|warehouse`.
- `FAN-0061`: `house_and_bottega`, components `house|bottega|warehouse`; dwelling plus BOTTEGA class takes priority over the general multi-label rule.
- Do not add `composite` to the agent answer set. A single component answer for `composite` or `house_and_bottega` is `unverifiable` and flagged for human review.
- Keep the answer explanation `warehouse = magazzino`. Do not add `magazen`; report the observed BLD-0005 mismatch without claiming its cause is proven.
- `BLD-0044` keeps the rule-based `composite` label and a manual-review note. `BLD-0046` has no use truth because its MID is empty; its manual-review note is retained.

## San Boldo revisions of 2026-12-14

BLD-0005 and BLD-0020 are `composite` (components `warehouse|bottega` and `house|bottega`) after the
category-boundary audit (`audit_truth.py`, `results/category_audit.md`, amendment of 2026-12-14 in
`predictions.md`). Group decision 2026-12-15. The builder preserves these rows.

## Files

- `truth_table.csv`: UID-level use and vacancy truth, components, overrides, and review notes.
- `metrics.json`: counts and rates by truth source, source, field, configuration, and run. Configurations include model and selected agents; runs without `agents_selected` are labeled `first5`. Each configuration also has `register_by_provenance` counts and supported rates for `first_hand`, `heard`, and `guess`.
- `verdicts.jsonl`: one record per interview answer, retained dialogue fact (or legacy mention), and schedule-location check. It preserves the existing fields and adds `hour`, `dialogue`, `fact`, and `truth`; interview rows also copy `provenance` from `interviews.json`, while dialogue and schedule rows set it to `null`.
- `atlas.jsonl`: the same adjudications with date-time values suitable for mapping; dialogue and schedule claims carry the simulated hour. Every row has `generated: true` so simulated claims are not mistaken for source records.
- `test_verify.py`: dependency-free assertions for truth mapping, verdicts, Atlas generated marker, provenance passthrough, and provenance summaries.
- `error_chains.jsonl`: one row per contradicted dialogue claim. Parcel rows
  join to spread origins and candidate-hearer interviews. Null attribution
  denotes unavailable speaker or absorption evidence. `possible_onward_contacts`
  uses the existing spread heuristic for later conversations.
- `identity_audit.tsv` and `interview_audit_sample.tsv`: source checks and review queue.
- `report.md`: findings and presentation notes.

`by_config.*.misinformation` includes counts, contamination, comparative
absorption and documented corrections. The `per_run` block separates final
private-house slots and requests from logged violations. Atlas rows have a
`register_ref` linked by UID wherever a register entry exists.

`no_claim` interview answers do not enter support-rate denominators; question coverage is reported separately. `facts_not_said` is counted only. Shared event claims are compared with `shared_memory.json.event_description` under `truth=shared_description`, separately from register support. Local event claims are `unverifiable` with `truth=null`. Schedule-location checks are reported separately and excluded from register support rates.
