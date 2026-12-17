"""Build the 1808 base map files for the viewer from the Napoleonic cadastre of Venice.

    git clone --depth 1 https://github.com/epfl-timemachine/venice-1808-landregister.git
    pip install pyproj shapely
    python build_basemap.py venice-1808-landregister/venice_1808_landregister_geometries.geojson --out .

Writes basemap.json (every outline, decimetres from `origin`, EPSG:32633, y pointing north; `blocks` holds the
same city merged into blocks, light enough to redraw while zooming) and
venice_blocks_1808.svg (city blocks merged and simplified, for the home page).
Source: di Lenardo et al. 2025, doi 10.5281/zenodo.16761169. These are 1808 outlines, not the 1740 plan.
"""
import argparse
import json
from pathlib import Path

from pyproj import Transformer
from shapely.geometry import Polygon
from shapely.ops import unary_union

KINDS = ["water", "street", "courtyard", "building", "sottoportico"]      # drawing order


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("geojson")
    ap.add_argument("--out", default=".")
    args = ap.parse_args()
    out = Path(args.out)
    tr = Transformer.from_crs("OGC:CRS84", "EPSG:32633", always_xy=True)   # always_xy: longitude first
    feats = []
    for f in json.loads(Path(args.geojson).read_text(encoding="utf-8"))["features"]:
        kind = f["properties"]["geometry_type"]
        if kind in KINDS:
            feats.append((kind, [[tr.transform(*c[:2]) for c in ring] for ring in f["geometry"]["coordinates"]]))
    ox = min(x for _, rings in feats for r in rings for x, _ in r) // 1
    oy = min(y for _, rings in feats for r in rings for _, y in r) // 1
    shapes = {k: [] for k in KINDS}
    for kind, rings in feats:
        shapes[kind].append([[round((v - o) * 10) for p in r[:-1] for v, o in zip(p, (ox, oy))] for r in rings])
    data = {"crs": "EPSG:32633", "unit": 0.1, "origin": [ox, oy], "year": 1808,
            "source": "10.5281/zenodo.16761169", "shapes": shapes}

    land = [Polygon(r[0]).buffer(1.2, join_style=2) for k, r in feats if k in ("building", "courtyard", "sottoportico")]
    blocks = [g for g in unary_union(land).buffer(-0.8, join_style=2).simplify(2.2).geoms if g.area > 60]
    dm = lambda r: [round((v - o) * 10) for p in r.coords[:-1] for v, o in zip(p, (ox, oy))]
    data["blocks"] = [[dm(g.exterior), *[dm(i) for i in g.interiors if Polygon(i).area > 80]] for g in blocks]   # for the city-wide view
    (out / "basemap.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    x0, x1 = min(g.bounds[0] for g in blocks), max(g.bounds[2] for g in blocks)
    y0, y1 = min(g.bounds[1] for g in blocks), max(g.bounds[3] for g in blocks)
    k = 1360 / (x1 - x0)
    ring = lambda r: "M" + "L".join(f"{(x - x0) * k:.1f},{(y1 - y) * k:.1f}" for x, y in r.coords[:-1]) + "Z"
    d = "".join(ring(r) for g in blocks for r in [g.exterior, *[i for i in g.interiors if Polygon(i).area > 80]])
    h = round((y1 - y0) * k)
    (out / "venice_blocks_1808.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1360 {h}"><path d="{d}" fill="#dfe3e1" fill-rule="evenodd"/></svg>',
        encoding="utf-8")
    print({k: len(v) for k, v in shapes.items()}, len(blocks), "blocks")


if __name__ == "__main__":
    main()
