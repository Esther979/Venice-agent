"""Merge the output files of one or more runs into the viewer's data files (no model calls).

    python export_viz.py                       # every run in results/
    python export_viz.py --include-runs        # results/ and the git-ignored runs/
    python export_viz.py runs/<name> ...       # chosen run directories

Writes viz/data/<run name>.json, one file per run, and viz/data/index.json (one line per run, for the run picker).

Field names are the ones run_day.py writes (see viz/PLAN.md): each source file becomes one key, named after the
file, with its content unchanged. Only three things the pipeline does not export are computed, under `derived`.
Fields are only ever added, never renamed.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from world import DWELL_MID, WORK_MID

CHURCH, OUTSIDE = "PARISH_CHURCH", "OUTSIDE_PARISH"
# Display categories for the map only; the verifier's truth mapping (B) is a separate table.
TOP_TO_USE = {"CASA": "casa", "BOTTEGA": "bottega", "MIXED": "mixed", "MAGAZZINO": "magazzino"}
SOURCES = {  # key -> (file, value when the file is missing)
    "world": ("world.json", None),
    "schedules": ("schedules.json", {}),
    "plans_raw": ("plans_raw.json", {}),
    "memories": ("memories.json", {}),
    "shared_memory": ("shared_memory.json", {}),
    "dialogues": ("dialogues.json", []),
    "interviews": ("interviews.json", {"objects": {}, "answers": {}, "by_object": {}}),
    "metrics": ("metrics.json", {}),
}


def _load(path: Path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def parcel_use(p: dict) -> str:
    """Map category. MIXED is split on PP_Function_MID with world.py's own sets, so the map agrees with the
    simulation ("Casa con orto" is a house, not a house with a shop). Runs from before v11 have no `mid`."""
    if "VUOTA" in (p.get("props") or []):
        return "vacant"
    if p.get("top") == "MIXED" and p.get("mid"):
        mid = set(p["mid"].split(","))
        dwell, work = bool(DWELL_MID & mid), WORK_MID & mid
        if dwell and work:
            return "mixed"
        if dwell:
            return "casa"
        if work:
            return "magazzino" if work <= {"MAGAZZINO"} else "bottega"
        return "other"
    return TOP_TO_USE.get(p.get("top") or "", "other")


def register_line(p: dict) -> str:
    """Same text as world.Parcel.register_line, so the viewer shows what the agents were given."""
    return (f"{p['uid']} | {p.get('place') or '-'} | {p.get('function') or '-'} | "
            f"owner: {p.get('owner') or '-'} | tenant: {p.get('tenant') or '-'} | rent: {p.get('rent_raw') or '-'}")


def church_point(parcels: list[dict]) -> list[float] | None:
    """Same rule as world.build_world: centroid of records 'vicin alla Chiesa', else of all parcels."""
    pts = [(p["x"], p["y"]) for p in parcels if p.get("place") and "chiesa" in p["place"].lower() and p.get("x")]
    pts = pts or [(p["x"], p["y"]) for p in parcels if p.get("x")]
    if not pts:
        return None
    return [sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts)]


VERDICTS: dict[str, list[dict]] = {}


def load_verdicts(path: Path) -> None:
    """B's verify.py output, one judgement per line; grouped by run name. Missing file: no verdicts."""
    VERDICTS.clear()
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            VERDICTS.setdefault(row.get("run"), []).append(row)
    print(f"  verdicts: {sum(map(len, VERDICTS.values()))} rows for {len(VERDICTS)} runs from {path}")


def export_run(run: Path) -> dict:
    data = {key: _load(run / name, default) for key, (name, default) in SOURCES.items()}
    if not data["world"]:
        raise SystemExit(f"{run}: no world.json, not a run directory")
    trace_path = run / "trace.jsonl"
    data["trace"] = [json.loads(line) for line in trace_path.read_text(encoding="utf-8").splitlines()
                     if line.strip()] if trace_path.exists() else []
    parcels = data["world"]["parcels"]
    data["derived"] = {
        "locations": {CHURCH: church_point(parcels), OUTSIDE: None},
        "parcel_use": {p["uid"]: parcel_use(p) for p in parcels},
        "register_line": {p["uid"]: register_line(p) for p in parcels},
    }
    data["verdicts"] = VERDICTS.get(run.name, [])      # rows of validation/verdicts.jsonl for this run (B's verify.py)
    data["run"] = {"name": run.name,
                   "mock": data["metrics"].get("backend") == "mock" or "_mock_" in run.name,
                   "has_trace": bool(data["trace"])}
    return data


def agent_set(m: dict) -> list[str] | str:
    """Which agents ran: the --agents list, or "first N" (--limit, register order), or "all".
    Runs are only comparable inside one model and one agent set (results/README.md)."""
    sel = (m.get("run") or {}).get("agents_selected")
    if isinstance(sel, list):
        return sel
    pop = m.get("population", {})
    n, total = pop.get("agents_run"), pop.get("agents")
    return "all" if n is None or n == total else f"first {n}"


def index_line(data: dict) -> dict:
    m = data["metrics"]
    run = m.get("run") or {}
    return {**data["run"], "file": f"{data['run']['name']}.json", "factors": m.get("factors", {}),
            "backend": m.get("backend"), "model": m.get("model"),
            "agents_run": m.get("population", {}).get("agents_run"),
            "tokens_per_agent_day": m.get("cost", {}).get("tokens_per_agent_day"),
            # for the cost view (step 6), so it can compare runs without loading each run file
            "parish": m.get("parish") or data["world"].get("parish"),
            "records": m.get("population", {}).get("records"),
            "agents_in_world": m.get("population", {}).get("agents"),
            "agents_selected": agent_set(m),
            "cost": m.get("cost", {}),
            "seconds_by_phase": run.get("seconds_by_phase_this_process"),
            "resumed": run.get("resumed")}


def export_city(tsv: Path, out: Path) -> None:
    """Every register record of the city as a point, for the base layer. Shared by all runs.
    Columns, not records, to keep the file small: x and y rounded to the metre, parish as an index into `parishes`."""
    if not tsv.exists():
        print(f"  {tsv} not found: city.json not written (clone venice-1740-landregister, see README)")
        return
    import csv
    xs, ys, ps, parishes = [], [], [], {}
    with tsv.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            try:
                x, y = round(float(r["x"])), round(float(r["y"]))
            except (TypeError, ValueError):
                continue
            xs.append(x); ys.append(y)
            ps.append(parishes.setdefault(r.get("parish_std") or "", len(parishes)))
    city = {"crs": "EPSG:32633", "source": tsv.name, "parishes": list(parishes), "x": xs, "y": ys, "p": ps}
    (out / "city.json").write_text(json.dumps(city, separators=(",", ":")), encoding="utf-8")
    print(f"  city.json: {len(xs)} points, {len(parishes)} parishes")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="*", help="run directories (default: every directory in results/)")
    ap.add_argument("--include-runs", action="store_true", help="also export the git-ignored runs/ directory")
    ap.add_argument("--out", default="viz/data")
    ap.add_argument("--tsv", default="venice-1740-landregister/1740_Catastici_2026-05-12.tsv",
                    help="land register, for the city-wide base layer (city.json)")
    ap.add_argument("--verdicts", default="validation/verdicts.jsonl", help="verify.py output (optional)")
    args = ap.parse_args()
    load_verdicts(Path(args.verdicts))

    dirs = [Path(r) for r in args.runs]
    if not dirs:
        dirs = sorted(p.parent for p in Path("results").glob("*/world.json"))
        if args.include_runs:
            dirs += sorted(p.parent for p in Path("runs").glob("*/world.json"))
    if not dirs:
        raise SystemExit("No run directories found.")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    index_path = out / "index.json"
    index = {r["name"]: r for r in (_load(index_path, []) or [])}
    for d in dirs:
        data = export_run(d)
        (out / f"{d.name}.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        index[d.name] = index_line(data)
        print(f"  {d.name}: {len(data['schedules'])} agents, {len(data['dialogues'])} dialogues, "
              f"{len(data['trace'])} trace events, {len(data['verdicts'])} verdicts")
    rows = sorted(index.values(), key=lambda r: (r["mock"], re.sub(r".*_(\d{8}-\d{6})$", r"\1", r["name"])))
    index_path.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    export_city(Path(args.tsv), out)
    print(f"Wrote {len(dirs)} run file(s) and {index_path} ({len(rows)} runs)")


if __name__ == "__main__":
    main()
