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
