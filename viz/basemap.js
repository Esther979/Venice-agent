/* The 1808 outlines behind the map (viz/assets/basemap.json, made by viz/assets/build_basemap.py).
   Source: di Lenardo et al. 2025, Venice 1808 Land Registers, doi 10.5281/zenodo.16761169, CC BY 4.0. These are the
   outlines of 1808, not the plan of 1740, and no pin is tied to a building.
   Two levels: far out the 443 merged `blocks`, close up the 24,428 single `shapes`. Drawing every shape of the city
   takes about 0.2 s a frame and preparing them all about 2 s, so the shapes are sorted into tiles and a tile is
   prepared the first time it comes into view. Nothing here knows the parish. */
(() => {
  "use strict";

  const KINDS = ["water", "street", "courtyard", "building", "sottoportico"];      // drawing order, as in the file
  const TILE = 2000;                              // tile side in file units (0.1 m): 200 m
  const DETAIL_AREA = 0.8e6;                      // single shapes when the map shows less than this, in square metres

  let data = null, blocks = null, tiles = null, extent = null;

  function trace(path, rings) {
    for (const r of rings) {
      path.moveTo(r[0], r[1]);
      for (let i = 2; i < r.length; i += 2) path.lineTo(r[i], r[i + 1]);
      path.closePath();
    }
  }
  function boxOf(ring) {
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (let i = 0; i < ring.length; i += 2) {
      if (ring[i] < x0) x0 = ring[i];
      if (ring[i] > x1) x1 = ring[i];
      if (ring[i + 1] < y0) y0 = ring[i + 1];
      if (ring[i + 1] > y1) y1 = ring[i + 1];
    }
    return { x0, x1, y0, y1 };
  }
  const grow = (a, b) => { a.x0 = Math.min(a.x0, b.x0); a.x1 = Math.max(a.x1, b.x1); a.y0 = Math.min(a.y0, b.y0); a.y1 = Math.max(a.y1, b.y1); };

  /* Takes the parsed file. Throws when it is not what is expected; the map then keeps its dots. */
  function use(d) {
    const path = new Path2D(), all = { x0: Infinity, x1: -Infinity, y0: Infinity, y1: -Infinity };
    for (const b of d.blocks) { trace(path, b); grow(all, boxOf(b[0])); }
    // a shape belongs to the tile of its centre; the tile's box covers its shapes, which can reach far outside (canals)
    const by = new Map();
    for (const kind of KINDS) for (const rings of d.shapes[kind]) {
      const box = boxOf(rings[0]), key = `${Math.floor((box.x0 + box.x1) / 2 / TILE)}|${Math.floor((box.y0 + box.y1) / 2 / TILE)}|${kind}`;
      let t = by.get(key);
      if (!t) by.set(key, t = { kind, box: { ...box }, shapes: [], path: null });
      grow(t.box, box);
      t.shapes.push(rings);
    }
    blocks = path;
    tiles = d3.group(by.values(), (t) => t.kind);
    const [ox, oy] = d.origin, u = d.unit;
    extent = { x0: ox + all.x0 * u, x1: ox + all.x1 * u, y0: oy + all.y0 * u, y1: oy + all.y1 * u };
    data = { origin: d.origin, unit: d.unit };
  }

  /* Draws into a 2d context. `view`: {x, y, k, w, h, dpr}, where a point (X, Y) in metres (EPSG:32633) is on screen at
     (x + X * k, y - Y * k). `colour(name)` gives the colour of water, street, courtyard, building, sottoportico, line. */
  function draw(ctx, view, colour) {
    const { k, w, h, dpr } = view, [ox, oy] = data.origin, s = k * data.unit;
    const X = view.x + ox * k, Y = view.y - oy * k;             // the file's origin on screen
    ctx.save();
    ctx.setTransform(dpr * s, 0, 0, -dpr * s, dpr * X, dpr * Y);
    if ((w * h) / (k * k) > DETAIL_AREA) {
      ctx.fillStyle = colour("building");
      ctx.fill(blocks, "evenodd");
    } else {
      const seen = { x0: -X / s, x1: (w - X) / s, y0: (Y - h) / s, y1: Y / s };
      ctx.lineWidth = 0.7 / s;
      ctx.strokeStyle = colour("line");
      for (const kind of KINDS) {
        ctx.fillStyle = colour(kind);
        for (const t of tiles.get(kind) || []) {
          if (t.box.x1 < seen.x0 || t.box.x0 > seen.x1 || t.box.y1 < seen.y0 || t.box.y0 > seen.y1) continue;
          if (!t.path) { t.path = new Path2D(); for (const rings of t.shapes) trace(t.path, rings); t.shapes = null; }
          ctx.fill(t.path, "evenodd");
          if (kind !== "water" && kind !== "street") ctx.stroke(t.path);
        }
      }
    }
    ctx.restore();
  }

  window.BaseMap = { use, draw, ready: () => !!data, extent: () => extent };
})();
