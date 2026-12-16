# Venice 1740 replay viewer

A single-page viewer for the output of `run_day.py`. It replays one simulated day of a parish and shows, for each
run, where the agents were, what they told each other, how they agreed on meetings, what they knew at the end of
the day and what it cost. It only reads files the pipeline has already written: it never calls a model.

Plain HTML, CSS and JavaScript with [d3](https://d3js.org) 7.9.0 from cdnjs. No build step, no framework.

## Run it locally

From the **repository root** (not from `viz/`):

```bash
# 1. once: Python dependencies (export_viz.py imports world.py, which needs pandas)
pip install -r requirements.txt

# 2. optional, once: the land register, for the grey points of the city (only drawn when the 1808 outlines are missing)
git clone https://github.com/epfl-timemachine/venice-1740-landregister.git

# 3. optional: B's verifier, for the verdict marks in the heatmap
python verify.py                       # writes validation/verdicts.jsonl

# 4. merge the runs into the viewer's data files
python export_viz.py                   # every run in results/
python export_viz.py --include-runs    # also your own runs in runs/ (git-ignored)

# 5. serve and open
python -m http.server 8000
```

Then open <http://localhost:8000/viz/>.

Steps 2 and 3 are optional: without the register the map has no city base layer, without `verify.py` the heatmap
shows answers but no verdicts. Step 4 has to be run again whenever a run is added to `results/` or `runs/`, after
`verify.py` changes its output, and after a `git pull` that changes `export_viz.py`. `viz/data/` and `validation/`
are git-ignored, so every computer exports its own copy.

The page loads d3 from cdnjs, so the browser needs an internet connection. Opening `index.html` directly as a file
does not work: browsers block the data requests, so it has to be served over HTTP as above.

### Other `export_viz.py` options

```bash
python export_viz.py runs/<run name> ...                  # only these run directories
python export_viz.py --verdicts path/to/verdicts.jsonl    # verdicts from elsewhere (default validation/verdicts.jsonl)
python export_viz.py --tsv path/to/register.tsv           # register for the base map (default venice-1740-landregister/...)
python export_viz.py --out some/dir                       # write somewhere else (default viz/data)
```

### Mock runs for trying the viewer

A mock run needs no API key and takes about a second (token counts are estimates, the text is placeholder):

```bash
python run_day.py --backend mock --mode coordinated --knowledge local    # 52 agents, written to runs/
python export_viz.py --include-runs
```

Mock runs are marked in the top bar and are hidden in the Cost view unless "Include mock runs" is ticked.

## Deploy (Netlify)

`netlify.toml` in the repository root builds the viewer on Netlify: Netlify installs `requirements.txt`, then the
build clones the land register, runs `verify.py` and `export_viz.py`, and publishes `viz/`. Every push to the
production branch rebuilds the site, so new runs in `results/` show up without a manual export.

## What it shows

Pick a run in the top bar. The captions above the top bar say what each item is; hover over the factor chips
(`local`, `coordinated`, `dialogue on` …) for a one-line explanation. Each tab answers one question:

| Tab | Question | What is on it | Reads |
|---|---|---|---|
| **Map** | where everyone is, hour by hour | Every register record of the parish as a pin coloured by use, the parish church, agents as dots, mutual meetings as arcs, agents outside the parish in a box. A slider and a play button step through 06:00 to 21:00. Click an agent for its identity and its memory up to that hour; hover a pin for its register line. Zoom and drag stay inside the city. Behind the pins are the outlines of the 1808 cadastre, not the 1740 plan. | `world`, `schedules`, `memories`, `assets/basemap.json` |
| **Dialogues** | what agents told each other | Every conversation, line by line, with the facts that entered memory and those the model listed but never said. Object ids in the text show their register line on hover. | `dialogues` |
| **Protocol** | how agents schedule meetings | Coordinated mode only: what happened to every meeting written in the raw plans (kept, removed by repair, declined, aborted, dropped because it was set outside the parish, dropped because a private house or a shop was closed, invitee not run), one row per agent in planning order with invitation arcs, and each agent's raw plan against its final schedule. | `trace`, `plans_raw`, `schedules` |
| **Heatmap** | who knows what at the end of the day | Below, the end-of-day interview: agents by questions, coloured by answer, with the register's value on top (`validation/truth_table.csv`), a mark from `verify.py` on each answer (matches, does not match, cannot be checked) and a black bar on answers heard in a conversation. Above, a strip that follows one thing step by step: where a false statement about a building began, how a fact travelled that an agent had only heard, or, after a click on an answer, where that answer came from. | `interviews`, `verdicts`, `spread`, `derived` |
| **Factors** | what changes when the rules of meeting change | The pilot runs with the same 15 agents, side by side: no rule, asked for 2 or 3 partners, private houses closed. One dot per run, a bar for the mean. No run to choose on this page. Other runs with 15 agents (shared memory, no dialogue, independent planning) are left out. The chart titles are conclusions written by hand in `factors.js`: check them after new runs (the console warns when the means no longer fit). | `index.json` (all runs) |
| **Cost** | tokens and time per agent-day | Tokens per agent-day by phase with the cached part shown, the shared ÷ local ratio (P8), cache share, the cost of dialogue and of coordination, plan-phase timing with a full-parish estimate, a scale chart against parish size (P10) and the open run call by call. Only runs with the same model, agent set and parish are compared. | `index.json` (all runs), `trace` |

The URL keeps the state, so a link opens the same run, hour, agent and tab, for example
`http://localhost:8000/viz/#run=<run name>&h=12&a=A49&v=protocol`. Keys: `run`, `h` (hour), `a` (agent),
`v` (`dialogue`, `protocol`, `heatmap`, `factors`, `cost`; none means the map), `d` (dialogue), `c` (heatmap cell), `s` (heatmap strip: `false` or `retold`).

Runs from before 2026-11-09 have no `trace.jsonl`: the Protocol tab and the call-by-call chart say so instead of
drawing. Pilot runs (fewer than all agents of the parish) are labelled as such; the viewer shows ratios against the
pre-registered thresholds but does not judge the predictions.

## How the data gets here

```
run_day.py ──► results/<run>/  or  runs/<run>/      world, schedules, plans_raw, memories, dialogues,
                                                     interviews, trace.jsonl, metrics.json, …
verify.py  ──► validation/verdicts.jsonl            optional, one verdict per claim
                     │
export_viz.py ───────┴──► viz/data/<run>.json        one file per run: each source file under its own key,
                          viz/data/index.json        plus a few `derived` fields; one line per run with its cost
                          viz/data/city.json         every register point of the city, used when the 1808 outlines are missing
```

`export_viz.py` keeps the pipeline's field names and only ever adds fields, so the viewer and the pipeline can change
independently. The interface is described in `viz/PLAN.md`.

## Files

| File | Role |
|---|---|
| `index.html` | Page skeleton: top bar, tabs, one section per view |
| `app.js` | Loading, shared state, URL, top bar, time slider, map replay |
| `dialogue.js`, `protocol.js`, `heatmap.js`, `factors.js`, `cost.js` | One file per tab, each exposing `init`, `render` and, where it depends on the run, `reset` |
| `story.js` | The steps of the strip above the heatmap, built from `spread` (records of `spread.py`) |
| `terms.js` | Names of the runs and plain words for the codes in the data |
| `home.js` | The home page, from `findings.json` |
| `basemap.js` | The 1808 outlines behind the map |
| `assets/` | `basemap.json` and `venice_blocks_1808.svg` (home page), made by `build_basemap.py` from [Venice 1808 Land Registers](https://doi.org/10.5281/zenodo.16761169) (di Lenardo et al. 2025, CC BY 4.0): projected, rounded to 0.1 m, and merged into blocks for the wide view |
| `style.css` | All styles: five type levels (`--fs-1` to `--fs-5`), one side-panel width (`--side-w`), light and dark |
| `PLAN.md` | Design and progress, step by step (in Chinese) |
| `review.md` | Open fixes and polish, and the UX changes of 11-10 (in Chinese) |

When `app.js`, a view file or `style.css` changes, raise the `?v=` version on every script and stylesheet in
`index.html`, otherwise browsers keep the old file.

## If the page looks wrong

- **Old layout or a missing tab:** the browser cached the old page. Hard refresh (Cmd+Shift+R on macOS,
  Ctrl+Shift+R on Windows) or tick "Disable cache" in the developer tools.
- **"viz/data/index.json not found":** run `python export_viz.py` from the repository root.
- **Cost says "No run with cost figures":** `index.json` is from an older export; run `python export_viz.py` again.
- **A new run is missing:** export again; your own runs in `runs/` need `--include-runs`.
- **Grey points instead of streets and canals:** `viz/assets/basemap.json` was not found or not readable; the console says why.
- **No verdict marks in the heatmap:** run `python verify.py`, then `python export_viz.py`.
