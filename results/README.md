# Shared results

Runs the group has accepted, copied from the (git-ignored) `runs/` working directory without `state.json`
(only needed for `--resume`). Directory names are the ones `run_day.py` prints:
`<parish>_<knowledge>-<cache>_<mode>_dlg-<on|off>_<backend>_<timestamp>`.

To publish a run:

    rsync -a --exclude state.json --exclude state.tmp runs/<name>/ results/<name>/
    git add results && git commit -m "results: <name>" && git push

Read them in bulk with `results/*/metrics.json`. Runs before 2026-11-05 have no `trace.jsonl`; runs before 2026-11-09 have no `mid` (PP_Function_MID) in `world.json`.
Do not pool runs of different models or different agent sets: filter on `model` and `run.agents_selected` in `metrics.json`.

| date | runs | model | agents | note |
|---|---|---|---|---|
| 2026-10-01 | 6 | mistralai/Mistral-Small-3.2-24B-Instruct-2506 | first 5 (`--limit 5`) | smoke tests; instrument changed after them, see main README |
| 2026-11-09 11:19 | 1 | deepseek-ai/DeepSeek-V4.1-Flash-1017, reasoning off | first 5 (`--limit 5`) | connectivity check on the new model; local, dialogue on |
| 2026-11-09 11:34-11:38 | 4 | deepseek-ai/DeepSeek-V4.1-Flash-1017, reasoning off | A1, A3, A17, A49, A51 (`--agents`) | pilot, one run per configuration: shared; local dialogue on; local dialogue off; independent. See the amendment in `predictions.md` |
| 2026-11-10 20:10-20:20 | 4 | deepseek-ai/DeepSeek-V4.1-Flash-1017, reasoning off | 15 agents: A1, A3, A4, A5, A6, A10, A11, A17, A22, A31, A32, A33, A49, A50, A51 (`--agents`) | first 15-agent round, one run per configuration; every street with an interview parcel is represented. See the evening amendment in `predictions.md`. `answer_provenance` written by run_day v13; runs from 2026-11-09 on were backfilled with `backfill_provenance.py` |
| 2026-11-10 21:48-22:15 | 8 | deepseek-ai/DeepSeek-V4.1-Flash-1017, reasoning off | the same 15 agents | rounds 2 and 3 of the four configurations: every configuration now has 3 runs of 15 agents, as pre-registered |
| 2026-12-11 11:33-11:52 | 4 | deepseek-ai/DeepSeek-V4.1-Flash-1017, reasoning off | the same 15 agents | first runs with the v15 factors (amendment 2026-12-11): `--min-partners 2` three times, `--min-partners 3` once; local, coordinated, dialogue on. The remaining two `--min-partners 3` and the three `--access private` runs are still to do, so P11 and P13 were not judged yet |
| 2026-12-11 17:05-18:30 | 9 | deepseek-ai/DeepSeek-V4.1-Flash-1017, reasoning off | 15 agents (5 runs); all 52 (4 runs) | completes the v15 design: `--min-partners 3` twice more (3 runs each at levels 0, 2, 3), `--access private` three times; then the first full-parish runs of the four baseline configurations (local coordinated dialogue on; local dialogue off; shared coordinated; shared independent), one run each. P11 judged (holds), P13 judged (refuted on the seat-share criterion), P12 still too few facts per bin. `verify.py` has not yet been run on these nine runs (register column empty) |
| 2026-12-14 | 0 | – | – | no runs. Post hoc amendment in `predictions.md`: of the 8 false facts in all 36 runs, 5 are BLD-0005 ("Magazen da Salumi", truth `warehouse`) said to be a `bottega`, a category boundary and not a false belief. Proposed truth-table row (B): BLD-0005 `composite`, components `warehouse|bottega`. Until the row is changed the published tables show the pre-registered count (8); after it, both counts are reported |
| 2026-12-15 | 0 | – | – | no runs. B's branch merged: both rows revised (group decision), all 36 runs re-verified, `error_chains.jsonl` added; `spread.md`, `summary.md`, `category_audit.md` regenerated: 3 false facts with a hearer instead of 8, no contaminated answer. Identity template fixed in `world.py` for non-resident workers ("works in the parish … and lives outside it" instead of "is an inhabitant"): deterministic text, no run repeated; runs dated before 2026-12-15 carry the old first sentence for A49 and A51 |
| 2026-12-15 11:22-11:49 | 2 | deepseek-ai/DeepSeek-V4.1-Flash-1017, reasoning off | the same 15 agents (1 run); all 52 (1 run) | local, coordinated, dialogue on, both with the fixed identity template and `interviews_raw.json` (the model's answers before normalisation, for the audit of README step 7: B samples 20 answers from the 52-agent run, event kind and parcel fields both). The 52-agent run is the second full-parish run of this configuration (P7, P7b now n=2); the 15-agent run is a fourth baseline run |
| 2026-12-15 (correction) | 0 | – | – | `spread.py` two-hop fixed after C's transcript check: the hearer must be the one who repeats the fact (`co_mentioned` otherwise). Two-hop records 5 → 1 (level 2); level 3 has none, so P11 is refuted on its pre-registered criterion (see `predictions.md`, correction of 2026-12-15). `spread.md`, metrics blocks and `summary.md` regenerated |

## Validation audits · 2026-12-15

- README step 2: inspected A1–A18, A49 and A51 from the archived 52-agent
  run ending `20261211-172627` against the public Catastici TSV (San Boldo
  rows only, GitHub blob `03da4107d203eea194429f1b93157688ac22a59c`).
  Result: **18/20**, below the 19/20 gate. A49 and A51 are called parish
  inhabitants and then described as living outside it. See
  [identity_audit.tsv](../validation/identity_audit.tsv) for the source UIDs.
  Re-audit of 2026-12-15 with the fixed identity template (`world.py`, rebuilt with
  `build_world` and `build_identities`, no run repeated): **20/20**, gate met. Runs
  archived before 2026-12-15 keep the old sentence for A49 and A51 and the 18/20 result.
- README step 7: selected A49 on BLD-0005 and A17 on BLD-0020, then sampled
  18 additional non-unknown answers from the same run with seed 20261215.
  [interview_audit_sample.tsv](../validation/interview_audit_sample.tsv)
  lists the answer keys and normalized values. Raw replies or the parsed
  response objects before normalization are unavailable in the archive.
  The 18/20 gate remains unscored.
