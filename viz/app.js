/* Venice 1740 replay viewer: page skeleton, map replay, time slider (step 1); the dialogue panel is in dialogue.js,
   the knowledge heatmap in heatmap.js, the protocol trace in protocol.js, the cost view in cost.js.
   Page questions, run names and the readable form of the data codes are in terms.js.
   Reads only the files export_viz.py writes (viz/data/). Field names follow run_day.py; see viz/PLAN.md.
   Nothing here assumes a parish, a number of agents or a number of parcels. */
(() => {
  "use strict";

  const CHURCH = "PARISH_CHURCH";
  const OUTSIDE = "OUTSIDE_PARISH";
  const HOURS = d3.range(6, 22);          // constraints.HOURS
  const TIME_VIEWS = new Set(["map", "dialogue"]);   // the only views that read S.hour, so the only ones with the time bar
  const T = window.Terms;
  // the run shown when the link names none: the latest run of the whole parish
  const DEFAULT_RUN = "San_Boldo_local-nocache_coordinated_dlg-on_openai_20261215-112319";
  const GOLDEN = Math.PI * (3 - Math.sqrt(5));
  const STEP_MS = 1200;                   // one hour at 1x
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const byId = (a, b) => {
    const na = +String(a).replace(/\D/g, ""), nb = +String(b).replace(/\D/g, "");
    return na - nb || String(a).localeCompare(String(b));
  };

  // ---- state: one object, every view redraws from it -------------------------------------------------
  const S = {
    index: [], city: null, data: null, prep: null,
    hour: 6, selected: null, hovered: null, view: "map",
    dialogue: null, dialogueFrom: null, focus: null, fact: null,   // dialogue panel
    cell: null,                                                    // heatmap: "agent|object|field"
    story: null,                                                   // heatmap strip: "false" or "retold"; null: the cell, if any
    expanded: new Set(), playing: false, showCity: true, hovering: false, speed: 1, timer: null,
    t: d3.zoomIdentity, base: null, size: { w: 0, h: 0 },
  };

  const $ = (id) => document.getElementById(id);
  const svg = d3.select("#map-svg");
  const L = {
    halo: d3.select("#layer-halo"), parcels: d3.select("#layer-parcels"), church: d3.select("#layer-church"),
    links: d3.select("#layer-links"), agents: d3.select("#layer-agents"), badges: d3.select("#layer-badges"),
    expanded: d3.select("#layer-expanded"),
  };
  const canvas = $("city-layer");
  const ctx = canvas.getContext("2d");

  // ---- data ------------------------------------------------------------------------------------------
  async function getJSON(path) {
    const r = await fetch(path);
    if (!r.ok) throw new Error(`${path}: ${r.status}`);
    return r.json();
  }

  function prepare(data) {
    const w = data.world;
    const parcels = w.parcels.filter((p) => p.x != null && p.y != null);
    const parcelBy = new Map(w.parcels.map((p) => [p.uid, p]));
    const agentBy = new Map(w.agents.map((a) => [a.id, a]));
    const ran = Object.keys(data.schedules || {}).sort(byId);
    const locXY = new Map(parcels.map((p) => [p.uid, [p.x, p.y]]));
    const church = data.derived?.locations?.[CHURCH];
    if (church) locXY.set(CHURCH, church);

    // slot of each agent at each hour (first slot if the model wrote two)
    const slotAt = {};
    for (const aid of ran) {
      slotAt[aid] = {};
      for (const s of data.schedules[aid].slots || []) if (!(s.hour in slotAt[aid])) slotAt[aid][s.hour] = s;
    }

    // cluster slots: an agent keeps its slot at a place for as long as it stays there (consecutive hours);
    // arrivals take the lowest free slot, in id order. Nobody who stays moves, and a cluster is only as large
    // as the number of people there at the same time (not everyone who passes by during the day).
    const slotOf = {};                       // slotOf[h][aid] = slot number at that hour's place
    let prev = new Map();                    // aid -> {loc, slot} at the previous hour
    for (const h of HOURS) {
      slotOf[h] = {};
      const here = new Map();
      for (const aid of ran) {
        const loc = slotAt[aid][h]?.location;
        if (loc && locXY.has(loc)) (here.get(loc) || here.set(loc, []).get(loc)).push(aid);
      }
      const now = new Map();
      for (const [loc, members] of here) {
        const taken = new Set();
        const arrivals = [];
        for (const aid of members.sort(byId)) {
          const p = prev.get(aid);
          if (p && p.loc === loc) { taken.add(p.slot); now.set(aid, { loc, slot: p.slot }); }
          else arrivals.push(aid);
        }
        let s = 0;
        for (const aid of arrivals) { while (taken.has(s)) s++; taken.add(s); now.set(aid, { loc, slot: s }); }
      }
      for (const [aid, v] of now) slotOf[h][aid] = v.slot;
      prev = now;
    }

    // meetings per hour, same rule as constraints.meeting_ok
    const meetings = {};
    for (const h of HOURS) {
      const mutual = [], unilateral = [], seen = new Set();
      for (const a of ran) {
        const sa = slotAt[a][h];
        for (const b of sa?.meets || []) {
          if (b === a) continue;
          const sb = slotAt[b]?.[h];
          const ok = sb && sb.location === sa.location && (sb.meets || []).includes(a);
          const key = [a, b].sort(byId).join("|");
          if (ok) { if (!seen.has(key)) { seen.add(key); mutual.push([a, b, sa.location]); } }
          else unilateral.push([a, b, sa.location]);
        }
      }
      meetings[h] = { mutual, unilateral };
    }
    const talks = d3.rollup(data.dialogues || [], (v) => v.length, (d) => d.hour);

    // on-screen size unit: median nearest-neighbour distance between parcels, in metres
    const nn = parcels.map((p) => d3.min(parcels, (q) => (q === p ? Infinity : Math.hypot(p.x - q.x, p.y - q.y))));
    const nnMetres = d3.median(nn.filter(Number.isFinite)) || 10;

    const pts = [...locXY.values()];
    const extent = { x0: d3.min(pts, (p) => p[0]), x1: d3.max(pts, (p) => p[0]),
                     y0: d3.min(pts, (p) => p[1]), y1: d3.max(pts, (p) => p[1]) };
    const residents = d3.group(w.agents.filter((a) => a.home_uid), (a) => a.home_uid);
    const event = data.shared_memory?.event_description || null;
    return { parcels, parcelBy, agentBy, ran, locXY, slotAt, slotOf, meetings, talks, nnMetres, extent, residents, event };
  }

  // ---- geometry: parish extent fitted to the map, then the zoom transform ------------------------------
  function fit() {
    const box = $("map").getBoundingClientRect();
    S.size = { w: box.width, h: box.height };
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(box.width * dpr);
    canvas.height = Math.round(box.height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (!S.prep) return;
    const e = S.prep.extent;
    const dx = Math.max(e.x1 - e.x0, 1), dy = Math.max(e.y1 - e.y0, 1);
    // keep the parish clear of the open legend on the right (it would hide parcels under it)
    const leg = $("legend");
    const right = leg.open && box.width > 600 ? leg.offsetWidth + 24 : 0;
    const usableW = box.width - right;
    const k = Math.min((usableW * 0.9) / dx, (box.height * 0.9) / dy);
    S.base = { k, cx: (e.x0 + e.x1) / 2, cy: (e.y0 + e.y1) / 2, ox: usableW / 2, oy: box.height / 2 };
    zoomLimits();
  }

  // Zoom and pan stay inside the city: zooming out stops when the whole city (5% margin) fits the
  // map, zooming in stops when the typical spacing between parcels is a third of the map's short side (about
  // one parcel and its neighbours), and dragging stops at the city's edge. Without a base layer: 3x the parish.
  const ZOOM_MARGIN = 0.05, ZOOM_IN_SPACING = 1 / 3;
  function cityExtent() {
    if (S.city && !S.cityExtent) {
      const [x0, x1] = d3.extent(S.city.x), [y0, y1] = d3.extent(S.city.y);
      S.cityExtent = { x0, x1, y0, y1 };
    }
    if (S.cityExtent) return S.cityExtent;
    const e = S.prep.extent, cx = (e.x0 + e.x1) / 2, cy = (e.y0 + e.y1) / 2;
    const hx = Math.max(e.x1 - e.x0, 1) * 1.5, hy = Math.max(e.y1 - e.y0, 1) * 1.5;
    return { x0: cx - hx, x1: cx + hx, y0: cy - hy, y1: cy + hy };
  }
  function zoomLimits() {
    if (!S.base || !S.prep || !S.size.w) return;
    const b = S.base, c = cityExtent(), W = S.size.w, H = S.size.h;
    // the city in base pixels (y grows downwards on screen), plus the margin
    let X0 = b.ox + (c.x0 - b.cx) * b.k, X1 = b.ox + (c.x1 - b.cx) * b.k;
    let Y0 = b.oy - (c.y1 - b.cy) * b.k, Y1 = b.oy - (c.y0 - b.cy) * b.k;
    const mx = (X1 - X0) * ZOOM_MARGIN, my = (Y1 - Y0) * ZOOM_MARGIN;
    X0 -= mx; X1 += mx; Y0 -= my; Y1 += my;
    const kMin = Math.min(1, W / (X1 - X0), H / (Y1 - Y0));
    const kMax = Math.max(1, (Math.min(W, H) * ZOOM_IN_SPACING) / (S.prep.nnMetres * b.k));
    zoom.extent([[0, 0], [W, H]]).scaleExtent([kMin, kMax]).translateExtent([[X0, Y0], [X1, Y1]]);
    S.zoomLimits = { kMin, kMax };
    // the view at the widest zoom: the whole city, centred (the start of the intro zoom in setView)
    S.overview = d3.zoomIdentity.translate((W - (X0 + X1) * kMin) / 2, (H - (Y0 + Y1) * kMin) / 2).scale(kMin);
    // a resize or a new run can leave the current view outside the new limits: pull it back in
    const t = d3.zoomTransform(svg.node());
    const k = Math.max(kMin, Math.min(kMax, t.k));
    const tx = Math.min(-X0 * k, Math.max(W - X1 * k, t.x)), ty = Math.min(-Y0 * k, Math.max(H - Y1 * k, t.y));
    const fx = W > (X1 - X0) * k ? (W - (X0 + X1) * k) / 2 : tx, fy = H > (Y1 - Y0) * k ? (H - (Y0 + Y1) * k) / 2 : ty;
    if (k !== t.k || fx !== t.x || fy !== t.y) {
      const nt = d3.zoomIdentity.translate(fx, fy).scale(k);
      svg.property("__zoom", nt);
      S.t = nt;
    }
  }
  function screen(xy) {
    const b = S.base;
    const px = b.ox + (xy[0] - b.cx) * b.k, py = b.oy - (xy[1] - b.cy) * b.k;
    return [S.t.x + S.t.k * px, S.t.y + S.t.k * py];
  }
  const unit = () => S.prep.nnMetres * S.base.k * S.t.k;     // d in viz/PLAN.md

  // pin with its tip at (0,0); head is a circle, sides are tangents from the tip; inner hole via evenodd
  function pinPath(h) {
    const r = h * 0.38, cy = -h + r, dist = -cy;
    const tx = r * Math.sqrt(1 - (r / dist) ** 2), ty = cy + (r * r) / dist, ri = r * 0.42;
    return `M0,0L${-tx},${ty}A${r},${r} 0 1 1 ${tx},${ty}Z`
      + `M${ri},${cy}a${ri},${ri} 0 1 0 ${-2 * ri},0a${ri},${ri} 0 1 0 ${2 * ri},0Z`;
  }
  function useOf(uid) { return S.data.derived?.parcel_use?.[uid] || "other"; }

  // ---- base layer (canvas): the 1808 outlines, or grey register points when that file is missing -----------------
  let cityQueued = false;
  function drawCity() {
    if (cityQueued) return;
    cityQueued = true;
    requestAnimationFrame(() => {
      cityQueued = false;
      ctx.clearRect(0, 0, S.size.w, S.size.h);
      if (!S.base || !S.showCity) return;
      const css = getComputedStyle(document.documentElement);
      const b = S.base, t = S.t, k = b.k * t.k, W = S.size.w, H = S.size.h;
      // a point (x, y) in metres is on screen at (X + x * k, Y - y * k), as in screen()
      const X = t.x + t.k * b.ox - b.cx * k, Y = t.y + t.k * b.oy + b.cy * k;
      if (window.BaseMap?.ready()) {
        window.BaseMap.draw(ctx, { x: X, y: Y, k, w: W, h: H, dpr: window.devicePixelRatio || 1 }, (name) => css.getPropertyValue(`--base-${name}`));
        return;
      }
      const c = S.city;
      if (!c) return;
      const here = c.parishes.indexOf(S.data.world.parish);
      const s = clamp(0.07 * unit(), 1.2, 2);   // the base layer is context: keep it faint and small
      for (const [colour, wantHere] of [[css.getPropertyValue("--city"), false], [css.getPropertyValue("--city-here"), true]]) {
        ctx.fillStyle = colour;
        for (let i = 0; i < c.x.length; i++) {
          if ((c.p[i] === here) !== wantHere) continue;
          const x = X + c.x[i] * k, y = Y - c.y[i] * k;
          if (x < -4 || y < -4 || x > W + 4 || y > H + 4) continue;
          ctx.fillRect(x - s / 2, y - s / 2, s, s);
        }
      }
    });
  }
  async function loadBase() {
    try {
      window.BaseMap.use(await getJSON("assets/basemap.json"));
      S.cityExtent = window.BaseMap.extent();
    } catch (err) {
      console.warn(`No 1808 outlines (${err.message}): the map shows the register points of the city instead.`);
      try { S.city = await getJSON("data/city.json"); } catch { return; }      // neither: the parish on a plain ground
      S.cityExtent = null;
    }
    syncBase();
    if (S.prep && S.view === "map") fit(); else zoomLimits();                  // the legend has grown
    render();
  }
  /* What is said about the outlines appears only with them. */
  function syncBase() {
    const has = !!window.BaseMap?.ready();
    $("map-source").hidden = !has;
    document.querySelectorAll("#legend .base-row").forEach((r) => { r.hidden = !has || !S.showCity; });
  }

  // ---- map ------------------------------------------------------------------------------------------------
  function render(animate = false) {
    if (!S.prep || !S.base || S.view !== "map") return;       // hidden maps have no size; setView draws it when it opens
    drawCity();
    const P = S.prep, d = unit(), h = S.hour;
    const asPins = d >= 12;           // below this, pins would touch: dots until the user zooms in
    const pinH = clamp(0.6 * d, 8, 16);
    const dotR = clamp(0.3 * d, 2, 4);
    const ra = clamp(0.18 * d, 2.5, 6);
    const stepR = ra * 2.3;
    const dur = animate ? STEP_MS / S.speed * 0.6 : 0;

    // event halo (shared mode only: one common description with place and hours)
    const ev = P.event;
    const haloOn = ev && P.locXY.has(ev.location) && h >= ev.start_hour && h < ev.end_hour;
    L.halo.selectAll("circle").data(haloOn ? [ev] : []).join("circle").attr("class", "halo")
      .attr("r", clamp(2.2 * d, 14, 60))
      .attr("cx", (e) => screen(P.locXY.get(e.location))[0]).attr("cy", (e) => screen(P.locXY.get(e.location))[1]);

    // parcels: pins when there is room, dots when there is not
    const g = L.parcels.selectAll("g.parcel").data(P.parcels, (p) => p.uid).join("g")
      .attr("class", (p) => `parcel${S.hovering && S.hovered === p.uid ? " hovered" : ""}`)
      .attr("transform", (p) => `translate(${screen([p.x, p.y])})`)
      .on("mouseenter", (ev2, p) => { S.hovered = p.uid; S.hovering = true; showTooltip(ev2, p); renderSide(); L.parcels.selectAll("g.parcel").classed("hovered", (q) => q.uid === p.uid); })
      .on("mousemove", (ev2, p) => showTooltip(ev2, p))
      .on("mouseleave", () => { S.hovering = false; $("tooltip").hidden = true; L.parcels.selectAll("g.parcel").classed("hovered", false); });
    g.selectAll("*").remove();
    if (asPins) g.append("path").attr("class", (p) => `pin use-${useOf(p.uid)}`).attr("fill-rule", "evenodd").attr("d", pinPath(pinH));
    else g.append("circle").attr("class", (p) => `pin use-${useOf(p.uid)}`).attr("r", dotR);

    // church: a separate mark, not a parcel
    const cxy = P.locXY.get(CHURCH);
    const cs = clamp(0.7 * d, 9, 16);
    const cg = L.church.selectAll("g").data(cxy ? [cxy] : []).join("g").attr("transform", (xy) => `translate(${screen(xy)})`);
    cg.selectAll("*").remove();
    cg.append("rect").attr("class", "church-mark").attr("x", -cs / 2).attr("y", -cs / 2).attr("width", cs).attr("height", cs).attr("rx", 1.5);
    cg.append("path").attr("class", "church-mark").attr("fill", "none")
      .attr("d", `M0,${-cs * 0.32}V${cs * 0.32}M${-cs * 0.22},${-cs * 0.08}H${cs * 0.22}`);
    cg.append("title").text("Parish church (not a register record; placed at the centroid of the records near the church)");

    // agents: group by place at this hour, fixed slots, collapse crowded places into badges
    const groups = new Map(), outside = [];
    for (const aid of P.ran) {
      const loc = P.slotAt[aid][h]?.location;
      if (!loc) continue;
      if (loc === OUTSIDE || !P.locXY.has(loc)) outside.push(aid);
      else (groups.get(loc) || groups.set(loc, []).get(loc)).push(aid);
    }
    const pos = new Map(), badges = [], expandedBg = [];
    const mutualHere = P.meetings[h].mutual;
    // the church mark stays in sight: agents there stand around it, and their badge sits at its upper right corner
    const br = clamp(0.5 * d, 8, 13), badgeOff = cs / 2 + br * 0.75;
    const churchRoom = ((cs * 0.6 + ra + 2) / stepR) ** 2 - 0.5;         // slots left empty in the middle of the spiral
    for (const [loc, members] of groups) {
      const atChurch = loc === CHURCH, room = atChurch ? Math.max(0, churchRoom) : 0;
      const [ax, ay] = screen(P.locXY.get(loc));
      const slotNow = P.slotOf[h];
      const maxSlot = d3.max(members, (a) => slotNow[a]);
      const radius = stepR * Math.sqrt(maxSlot + 1.5 + room) + ra;
      const crowded = members.length > 1 && radius > 1.5 * d;
      // a selected agent is never hidden in a badge (e.g. restored from the URL, or opened from a dialogue)
      if (crowded && !S.expanded.has(loc) && !members.includes(S.selected)) {
        badges.push({ loc, n: members.length, x: ax + (atChurch ? badgeOff : 0), y: ay - (atChurch ? badgeOff : 0), meet: mutualHere.some((m) => m[2] === loc) });
        continue;
      }
      if (crowded) expandedBg.push({ loc, x: ax, y: ay, r: radius + ra });
      for (const aid of members) {
        const i = slotNow[aid], rr = stepR * Math.sqrt(i + 0.5 + room), th = i * GOLDEN;
        pos.set(aid, { x: ax + rr * Math.cos(th), y: ay + rr * Math.sin(th), top: crowded, ax, ay });
      }
    }

    const partners = new Set();
    if (S.selected) for (const [a, b] of mutualHere) { if (a === S.selected) partners.add(b); if (b === S.selected) partners.add(a); }

    // links
    const lw = clamp(0.12 * d, 1.2, 3);
    const links = [
      ...mutualHere.map(([a, b]) => ({ a, b, kind: "mutual" })),
      ...P.meetings[h].unilateral.map(([a, b]) => ({ a, b, kind: "unilateral" })),
    ].filter((l) => pos.has(l.a) && pos.has(l.b));
    // two agents at the same place sit a few pixels apart, so a straight line would hide under the dots:
    // bend it outwards, away from the cluster centre, so every meeting stays visible
    const linkPath = (l) => {
      const p = pos.get(l.a), q = pos.get(l.b);
      if (p.ax !== q.ax || p.ay !== q.ay) return `M${p.x},${p.y}L${q.x},${q.y}`;
      const mx = (p.x + q.x) / 2, my = (p.y + q.y) / 2;
      let vx = mx - p.ax, vy = my - p.ay;
      if (Math.hypot(vx, vy) < 0.5) { vx = -(q.y - p.y); vy = q.x - p.x; }
      const n = Math.hypot(vx, vy) || 1, bulge = Math.max(4 * ra, 14);
      return `M${p.x},${p.y}Q${mx + (vx / n) * bulge},${my + (vy / n) * bulge} ${q.x},${q.y}`;
    };
    L.links.selectAll("path.link").data(links, (l) => `${l.a}|${l.b}|${l.kind}`).join("path")
      .attr("class", (l) => `link ${l.kind}`).attr("stroke-width", (l) => (l.kind === "mutual" ? lw * 1.4 : lw))
      .attr("d", linkPath);
    // a wide invisible stroke on each mutual arc: click opens that pair's dialogue
    const dlgKey = (l) => window.DialogueView?.keyForPair(l.a, l.b);
    L.links.selectAll("path.link-hit").data(links.filter((l) => l.kind === "mutual"), (l) => `${l.a}|${l.b}`).join("path")
      .attr("class", "link-hit").attr("d", linkPath)
      .on("click", (ev2, l) => {
        ev2.stopPropagation();
        const k = dlgKey(l);
        if (k) window.DialogueView.open(k, { fromHour: h });
      })
      .selectAll("title").data((l) => [l]).join("title")
      .text((l) => { const k = dlgKey(l); return `${l.a} ↔ ${l.b} · ${k ? `dialogue at ${k.split("|")[2]}:00, click to open` : "no dialogue"}`; });

    // expanded clusters sit on top, with a backdrop so they read over pins
    L.expanded.selectAll("circle.expanded-bg").data(expandedBg, (e) => e.loc).join("circle")
      .attr("class", "expanded-bg").attr("cx", (e) => e.x).attr("cy", (e) => e.y).attr("r", (e) => e.r)
      .on("click", (ev2, e) => { ev2.stopPropagation(); S.expanded.delete(e.loc); render(); });

    const agentRows = [...pos].map(([aid, p]) => ({ aid, ...p }));
    for (const layer of [L.agents, L.expanded]) {
      const rows = agentRows.filter((r) => (layer === L.expanded) === r.top);
      const sel = layer.selectAll("g.agent").data(rows, (r) => r.aid).join(
        (enter) => enter.append("g").attr("transform", (r) => `translate(${r.x},${r.y})`).call((e) => e.append("circle")),
      );
      sel.attr("class", (r) => {
        const a = P.agentBy.get(r.aid);
        const dim = S.selected && r.aid !== S.selected && !partners.has(r.aid);
        return `agent${a?.attested === false ? " hollow" : ""}${r.aid === S.selected ? " selected" : ""}${dim ? " dim" : ""}`;
      })
        .on("click", (ev2, r) => { ev2.stopPropagation(); select(r.aid); });
      sel.select("circle").attr("r", ra);
      sel.selectAll("title").data((r) => [r]).join("title").text((r) => `${r.aid} · ${P.agentBy.get(r.aid)?.name || ""} · ${T.memoryLine(P.slotAt[r.aid][h]?.activity || "", r.aid)}`);
      (dur ? sel.transition().duration(dur).ease(d3.easeCubicInOut) : sel).attr("transform", (r) => `translate(${r.x},${r.y})`);
    }

    // badges for crowded places
    const bg = L.badges.selectAll("g.badge").data(badges, (b) => b.loc).join((enter) => {
      const e = enter.append("g").attr("class", "badge");
      e.append("circle").attr("class", "body");
      e.append("text");
      e.append("circle").attr("class", "meet");
      e.append("title");
      return e;
    });
    bg.attr("transform", (b) => `translate(${b.x},${b.y})`)
      .on("click", (ev2, b) => { ev2.stopPropagation(); S.expanded.add(b.loc); render(); });
    bg.select("circle.body").attr("r", br);
    bg.select("text").text((b) => b.n);
    bg.select("circle.meet").attr("r", (b) => (b.meet ? 3 : 0)).attr("cx", br * 0.75).attr("cy", -br * 0.75);
    bg.select("title").text((b) => `${T.capital(T.place(b.loc))}: ${b.n} agents${b.meet ? ", with a meeting" : ""}. Click to expand`);

    renderOutside(outside);
    S.lastUnit = d;
  }

  function renderOutside(list) {
    const P = S.prep;
    $("outside-box").querySelector(".overlay-title").textContent = `Outside the parish (${list.length})`;
    d3.select("#outside-dots").selectAll("button").data(list, (a) => a).join("button")
      .attr("class", (a) => `${P.agentBy.get(a)?.attested === false ? "hollow" : ""}${a === S.selected ? " selected" : ""}`)
      .attr("title", (a) => `${a} · ${P.agentBy.get(a)?.name || ""} · ${T.memoryLine(P.slotAt[a][S.hour]?.activity || "", a)}`)
      .attr("aria-label", (a) => `Select ${a}`)
      .on("click", (ev, a) => select(a));
  }

  function showTooltip(ev, p) {
    const P = S.prep, tip = $("tooltip"), box = $("map").getBoundingClientRect();
    const here = P.ran.filter((a) => P.slotAt[a][S.hour]?.location === p.uid);
    const res = (P.residents.get(p.uid) || []).map((a) => a.id);
    tip.innerHTML = "";
    const line = document.createElement("div");
    line.className = "register-line";
    line.textContent = S.data.derived?.register_line?.[p.uid] || p.uid;
    const meta = document.createElement("div");
    meta.textContent = `Here now: ${here.length}${res.length ? ` · residents: ${res.join(", ")}` : ""}`;
    tip.append(line, meta);
    tip.hidden = false;
    const x = ev.clientX - box.left + 12, y = ev.clientY - box.top + 12;
    tip.style.left = `${Math.min(x, box.width - tip.offsetWidth - 8)}px`;
    tip.style.top = `${Math.min(y, box.height - tip.offsetHeight - 8)}px`;
  }

  // ---- sidebar ------------------------------------------------------------------------------------------
  function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }

  function renderSide() {
    const P = S.prep, D = S.data;
    if (!D) return;
    const evBox = $("side-event");
    evBox.replaceChildren(el("div", "side-label", "Event of the day"));
    const ev = D.shared_memory?.event;
    if (ev) {
      const about = /, (.+)$/.exec(ev.name)?.[1];                  // "titular saint of the parish church"
      evBox.append(el("div", "side-title", T.eventName()),
        el("p", "identity", `${T.dateText(ev.date)}.${about ? ` ${T.capital(about)} of ${D.world.parish}.` : ""}`));
    }
    if (P.event) evBox.append(el("p", "muted", `Common description: ${T.place(P.event.location)}, ${P.event.start_hour}:00–${P.event.end_hour}:00, ${String(P.event.kind).replace(/\+/g, " and ")}`));
    else evBox.append(el("p", "muted", "No common description (local knowledge): each agent imagines the event."));

    const aBox = $("side-agent");
    aBox.replaceChildren(el("div", "side-label", "Selected agent"));
    const a = S.selected && P.agentBy.get(S.selected);
    if (!a) aBox.append(el("p", "muted", "Click a dot on the map."));
    else {
      aBox.append(el("div", "side-title", [a.id, a.name, a.tenure, a.occupation].filter(Boolean).join(" · ")));
      aBox.append(el("span", "chip", a.attested === false ? "Has synthesised attributes" : "In the register"));
      aBox.append(el("p", "identity", a.identity));
      aBox.append(el("div", "side-label", `Memory stream up to ${String(S.hour).padStart(2, "0")}:00, newest first`));
      const ul = el("ul", "memory");
      const seen = new Set((a.identity || "").match(/\b[A-Z]{3}-\d+[a-z]?\b/g) || []);   // parcels the identity above already explains
      // newest first; entries of the same hour keep their reversed file order (a conversation after the plan slot)
      for (const [hh, text] of (D.memories?.[a.id] || []).filter(([hh]) => hh <= S.hour).reverse()) {
        const li = el("li");
        li.append(el("span", "h", String(hh).padStart(2, "0")), document.createTextNode(T.memoryLine(text, a.id, seen)));
        const talk = /^talked with (\S+)/.exec(text);
        const k = talk && window.DialogueView?.keyForPair(a.id, talk[1]);
        if (k) {
          const b = el("button", "linklike", "Open dialogue");
          b.type = "button";
          b.onclick = () => window.DialogueView.open(k);
          li.append(" ", b);
        }
        ul.append(li);
      }
      if (!ul.children.length) ul.append(el("li", "muted", "(nothing yet)"));
      aBox.append(ul);
    }

    const pBox = $("side-parcel");
    pBox.replaceChildren(el("div", "side-label", "Parcel under the pointer"));
    const p = S.hovered && P.parcelBy.get(S.hovered);
    if (!p) pBox.append(el("p", "muted", "Hover over a pin."));
    else pBox.append(el("div", "mono", D.derived?.register_line?.[p.uid] || p.uid), el("p", "muted", `Display category: ${T.useLabel(p.uid)}`));
  }

  // ---- title bar, question line ---------------------------------------------------------------------------
  function renderLede() {
    const D = S.data, pick = $("run-picker");
    if (S.view === "home") return;
    $("view-question").textContent = T.QUESTIONS[S.view];
    const oneRun = S.view !== "factors";           // the factors page compares runs and has no run to choose
    pick.hidden = !oneRun;
    $("run-about").textContent = oneRun ? (D ? T.aboutRun(D.metrics?.factors) : "") : window.FactorsView?.about() || "";
    $("mock-banner").hidden = !oneRun || !D?.run?.mock;
    if (!D) return;                                // the first run could not be read: loadFailed says so
    pick.value = D.run.name;
    pick.title = D.run.name;
  }
  function fillRunPicker() {
    $("run-picker").replaceChildren(...T.runGroups(S.index).map((g) => {
      const og = document.createElement("optgroup");
      og.label = `${g.title} (${g.runs.length})`;
      for (const r of g.runs) {
        const o = el("option", null, r.label);
        o.value = r.name;
        o.title = r.name;
        og.append(o);
      }
      return og;
    }));
  }
  function syncTabs(v) {
    document.querySelectorAll(".tabs button").forEach((b) => {
      const on = b.dataset.view === v;
      b.setAttribute("aria-selected", String(on));
      if (on) {                                    // on phones the tabs scroll sideways: keep the open one in sight
        const bar = b.parentElement;
        bar.scrollLeft = b.offsetLeft - bar.offsetLeft - (bar.clientWidth - b.offsetWidth) / 2;
      }
    });
  }
  /* Show a page. Opening another page adds a step to the browser history, unless the page comes from the address
     itself (`fromLink`: a link, the back button, the first load): then the step is already there. */
  function setView(v, fromLink = false) {
    if (v !== "home" && !(v in T.QUESTIONS)) v = "map";      // a link to a page this version does not have
    const entering = S.view !== v;
    if (entering && S.view === "home") homeScroll = window.scrollY;
    S.view = v;
    document.body.dataset.view = v;
    syncTabs(v);
    renderLede();
    const timed = TIME_VIEWS.has(v);
    if (!timed && S.playing) play(false);
    document.querySelector(".timebar").hidden = !timed;
    document.querySelectorAll(".view").forEach((s) => { s.hidden = s.id !== `view-${v}`; });
    if (timed) renderTimebar();                     // its width is 0 while hidden: measure it again
    if (v === "map") { fit(); if (entering) introZoom(); else render(); }
    if (v === "dialogue" && entering) window.DialogueView?.onShow();
    refreshViews();
    writeHash(entering && !fromLink);
    if (entering) window.scrollTo(0, v === "home" ? homeScroll : 0);
  }
  let homeScroll = 0;                              // coming back to the home page returns to where the reader was
  // Switching to the map tab: start at the widest zoom (the whole city on the base map), then fly to the parish
  // (the ⌂ view). Any zoom or drag by the user stops it where it is. Skipped when the system asks for less motion.
  const INTRO_DELAY_MS = 250, INTRO_MS = 1400;
  function introZoom() {
    svg.interrupt("intro");
    if (!S.overview || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      svg.call(zoom.transform, d3.zoomIdentity);
      return;
    }
    svg.call(zoom.transform, S.overview);
    svg.transition("intro").delay(INTRO_DELAY_MS).duration(INTRO_MS).ease(d3.easeCubicInOut)
      .call(zoom.transform, d3.zoomIdentity);
  }
  function refreshViews() {
    if (S.view === "home") window.HomeView?.render();
    if (S.view === "dialogue") window.DialogueView?.render();
    if (S.view === "heatmap") window.HeatmapView?.render();
    if (S.view === "protocol") window.ProtocolView?.render();
    if (S.view === "factors") window.FactorsView?.render();
    if (S.view === "cost") window.CostView?.render();
  }

  // ---- time slider --------------------------------------------------------------------------------------
  function sliderGeometry() {
    const input = $("hour"), bar = document.querySelector(".timebar");
    const a = input.getBoundingClientRect(), b = bar.getBoundingClientRect();
    const thumb = 16;
    const left = a.left - b.left + thumb / 2, width = a.width - thumb;
    return (hh) => left + ((hh - 6) / 15) * width;
  }
  function renderTimebar() {
    if (!S.prep || !TIME_VIEWS.has(S.view)) return;
    const P = S.prep, x = sliderGeometry();
    // two bars per hour, side by side: mutual meetings and dialogues (kept apart: one meeting can yield a dialogue)
    const rows = HOURS.flatMap((hh) => [
      { h: hh, kind: "meetings", n: P.meetings[hh].mutual.length },
      { h: hh, kind: "dialogues", n: P.talks.get(hh) || 0 },
    ]);
    const max = d3.max(rows, (r) => r.n) || 1, H = $("density").clientHeight || 26;
    const bw = Math.max(2, (x(7) - x(6)) * 0.28), gap = 1;
    const dens = d3.select("#density");
    dens.selectAll("rect").data(rows, (r) => `${r.h}|${r.kind}`).join("rect")
      .attr("class", (r) => `${r.kind}${r.h === S.hour ? " now" : ""}`)
      .attr("x", (r) => x(r.h) - 16 + (r.kind === "meetings" ? -bw - gap / 2 : gap / 2)).attr("width", bw)
      .attr("y", (r) => H - Math.max(1, (r.n / max) * H)).attr("height", (r) => Math.max(1, (r.n / max) * H))
      .selectAll("title").data((r) => [r]).join("title").text((r) => `${r.kind}: ${r.n}`);
    d3.select("#ticks").selectAll("span").data(HOURS.filter((hh) => hh % 3 === 0 || hh === 21), (hh) => hh).join("span")
      .style("left", (hh) => `${x(hh) - 16}px`).text((hh) => String(hh).padStart(2, "0"));
  }
  function setHour(hh, animate = true) {
    S.hour = clamp(hh, 6, 21);
    $("hour").value = S.hour;
    $("hour-out").textContent = `${String(S.hour).padStart(2, "0")}:00`;
    S.expanded.clear();
    render(animate);
    renderSide();
    d3.selectAll("#density rect").attr("class", (r) => `${r.kind}${r.h === S.hour ? " now" : ""}`);
    writeHash();
    refreshViews();
  }
  function play(on) {
    S.playing = on;
    $("play").textContent = on ? "❚❚" : "▶";
    $("play").setAttribute("aria-label", on ? "Pause" : "Play");
    clearInterval(S.timer);
    if (!on) return;
    if (S.hour >= 21) setHour(6, false);
    S.timer = setInterval(() => { if (S.hour >= 21) play(false); else setHour(S.hour + 1); }, STEP_MS / S.speed);
  }
  function select(aid) { setSelected(S.selected === aid ? null : aid); }
  function setSelected(aid, redraw = true) {
    S.selected = aid;
    if (!redraw) return;
    render();
    renderSide();
    writeHash();
    refreshViews();
  }

  // ---- URL hash -------------------------------------------------------------------------------------------
  function readHash() {
    const p = new URLSearchParams(location.hash.slice(1));
    return { run: p.get("run"), h: p.has("h") ? +p.get("h") : null, a: p.get("a"), v: p.get("v"), d: p.get("d"), c: p.get("c"), s: p.get("s") };
  }
  function writeHash(newStep = false) {
    if (!S.data || S.view === "home") return;      // the home page is only opened by its address, which stays as it is
    const p = new URLSearchParams({ run: S.data.run.name, h: S.hour });
    if (S.selected) p.set("a", S.selected);
    if (S.view !== "map") p.set("v", S.view);
    if (S.view === "dialogue" && S.dialogue) p.set("d", S.dialogue);
    if (S.view === "heatmap" && S.cell) p.set("c", S.cell);
    if (S.view === "heatmap" && S.story) p.set("s", S.story);
    history[newStep ? "pushState" : "replaceState"](null, "", `#${p}`);
  }

  // ---- loading --------------------------------------------------------------------------------------------
  let loading = 0;
  async function loadRun(name, opts = {}) {
    const ticket = ++loading;
    const row = S.index.find((r) => r.name === name) || S.index.find((r) => r.name === DEFAULT_RUN) || S.index[0];
    let data;
    try {
      data = await getJSON(`data/${row.file}`);
    } catch (err) {
      if (ticket === loading) loadFailed(row.name, opts, err);
      return;
    }
    if (ticket !== loading) return;                // another run was asked for in the meantime
    notice(name && row.name !== name ? `The link asks for a run that is not here (${name}). Showing ${T.runName(row.name)} instead.` : "");
    S.data = data;
    S.prep = prepare(S.data);
    // `a` comes from a link; `keep` is the agent selected in the run before, kept if it also ran here (pilots run 5 or 15)
    S.selected = opts.a && S.prep.agentBy.has(opts.a) ? opts.a : S.prep.ran.includes(opts.keep) ? opts.keep : null;
    S.hovered = null;
    S.expanded.clear();
    S.dialogue = opts.d || null; S.dialogueFrom = null; S.focus = null; S.fact = null;
    S.cell = opts.c || null; S.story = opts.s || null;
    window.DialogueView?.reset();
    window.HeatmapView?.reset();
    window.ProtocolView?.reset();
    window.CostView?.reset();
    S.t = d3.zoomIdentity;
    svg.call(zoom.transform, d3.zoomIdentity);
    fit();
    renderLede();
    renderTimebar();
    setHour(opts.h ?? 6, false);
    if (opts.v && opts.v !== S.view) setView(opts.v, true);
  }

  function notice(text) {
    $("load-notice").textContent = text;
    $("load-notice").hidden = !text;
  }
  /* The run could not be read: say so, and go on showing the run that was open, if there was one. */
  function loadFailed(name, opts, err) {
    console.warn(`${name} could not be loaded: ${err.message}`);
    if (S.view === "home" && !opts.v) return;      // loaded in the background: nobody asked for it yet
    if (opts.v && (S.view === "home" || !S.data)) setView(opts.v, true);      // the page that was asked for; home has no notice
    $("run-picker").value = S.data ? S.data.run.name : name;
    notice(`${T.runName(name)} could not be loaded. ${S.data ? `Still showing ${T.runName(S.data.run.name)}.` : "Reload the page to try again, or choose another run."}`);
  }

  const zoom = d3.zoom().scaleExtent([0.05, 40]).on("zoom", (ev) => { S.t = ev.transform; render(); });   // real limits: zoomLimits()

  function legendPins() {
    document.querySelectorAll("#legend path.pin").forEach((p) => {
      p.setAttribute("d", pinPath(12));
      p.setAttribute("fill-rule", "evenodd");
      p.setAttribute("transform", "translate(6,13)");
    });
  }

  async function init() {
    const viewApi = {
      S, byId, CHURCH, OUTSIDE, setHour, setSelected, setView, writeHash,
      useLabel: T.useLabel,
      useOf,
      redrawMapSide: () => { render(); renderSide(); },
    };
    T.init(S);
    window.Story?.init(S);
    window.DialogueView?.init(viewApi);
    window.HeatmapView?.init(viewApi);
    window.ProtocolView?.init(viewApi);
    window.FactorsView?.init(viewApi);
    window.CostView?.init(viewApi);
    const first = readHash();
    if (wantsHome(first)) S.view = "home";
    window.HomeView?.init({ S, getJSON, defaultRun: DEFAULT_RUN });
    document.body.dataset.view = S.view;
    syncTabs(S.view);
    $("brand").onclick = () => { homeScroll = 0; };
    document.querySelector(".timebar").hidden = !TIME_VIEWS.has(S.view);
    refreshViews();
    legendPins();
    if (window.matchMedia("(max-width: 900px)").matches) $("legend").open = false;
    $("legend").addEventListener("toggle", () => { if (S.prep) { fit(); render(); } });
    // a wheel, drag or touch on the map ends the intro zoom (d3.zoom only interrupts unnamed transitions)
    svg.on("wheel.intro mousedown.intro touchstart.intro", () => svg.interrupt("intro"));
    svg.call(zoom).on("dblclick.zoom", null).on("click", () => { if (S.expanded.size) { S.expanded.clear(); render(); } });
    $("zoom-reset").onclick = () => { S.expanded.clear(); svg.interrupt("intro"); svg.transition().duration(400).call(zoom.transform, d3.zoomIdentity); };
    $("toggle-city").onchange = (e) => { S.showCity = e.target.checked; syncBase(); drawCity(); };
    window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", drawCity);      // a canvas keeps its old colours
    $("hour").oninput = (e) => setHour(+e.target.value);
    $("prev").onclick = () => setHour(S.hour - 1);
    $("next").onclick = () => setHour(S.hour + 1);
    $("play").onclick = () => play(!S.playing);
    $("speed").onchange = (e) => { S.speed = +e.target.value; if (S.playing) play(true); };
    $("run-picker").onchange = (e) => { play(false); loadRun(e.target.value, { h: S.hour, keep: S.selected }); };
    document.querySelectorAll(".tabs button").forEach((b) => (b.onclick = () => setView(b.dataset.view)));
    document.addEventListener("keydown", (e) => {
      const tag = e.target.tagName;
      if (tag === "SELECT" || (tag === "INPUT" && e.target.type !== "range")) return;
      if (!TIME_VIEWS.has(S.view)) return;          // no time bar, so the keys must not move the hour unseen
      if (e.key === " ") { e.preventDefault(); play(!S.playing); }
      else if (e.key === "ArrowLeft" && tag !== "INPUT") setHour(S.hour - 1);
      else if (e.key === "ArrowRight" && tag !== "INPUT") setHour(S.hour + 1);
    });
    new ResizeObserver(() => { if (S.view === "map" && S.prep) { fit(); render(); renderTimebar(); } }).observe($("map"));
    window.addEventListener("resize", () => S.prep && renderTimebar());

    try {
      S.index = await getJSON("data/index.json");
    } catch (err) {
      document.body.dataset.view = "map";
      document.querySelector(".layout").innerHTML =
        `<p class="muted" style="padding:2rem">viz/data/index.json not found. From the repository root run <code>python export_viz.py</code>, then <code>python -m http.server</code> and open /viz/.</p>`;
      return;
    }
    fillRunPicker();
    loadBase();                                    // not awaited: the pins do not wait for the outlines
    // Links, the back button and an address pasted into an open tab change the hash: follow it. (pushState and
    // replaceState in writeHash do not fire this.)
    window.addEventListener("hashchange", () => applyHash(readHash()));
    const now = readHash();                        // read again: a link on the home page may have been used while the index was loading
    if (!wantsHome(now)) { applyHash(now); return; }
    await loadRun(null);                           // in the background, so that the map opens at once
  }

  /* The home page has no run in its address. Links made before it existed have one and no page: they mean the map. */
  function wantsHome(hsh) { return !hsh.run && (!hsh.v || hsh.v === "home") && !hsh.a && hsh.h == null; }

  async function applyHash(hsh) {
    play(false);
    if (wantsHome(hsh)) { setView("home", true); return; }
    if (!S.data || (hsh.run && hsh.run !== S.data.run.name)) {
      await loadRun(hsh.run, { h: hsh.h, a: hsh.a, v: hsh.v || "map", d: hsh.d, c: hsh.c, s: hsh.s });
      return;
    }
    S.dialogue = hsh.d || S.dialogue;
    if (hsh.v === "heatmap") { S.cell = hsh.c; S.story = hsh.s; }
    setSelected(hsh.a && S.prep.agentBy.has(hsh.a) ? hsh.a : null, false);
    setHour(hsh.h ?? S.hour, false);
    setView(hsh.v || "map", true);
  }

  window.__viz = S;   // for debugging in the console and for automated checks
  init();
})();
