/* Cost view (viz/PLAN.md, step 6): tokens and time per agent-day, by phase, for runs that can be compared.
   Reads only index.json (export_viz.py copies metrics.cost and the timings there) and, for the call-by-call strip,
   the open run's trace. Runs are compared only inside one model, one agent set and one parish (results/README.md);
   the scale block relaxes the parish. Total and uncached tokens are always shown together: with the server's
   prefix cache they can point in opposite directions. Pilot runs (not all agents) are labelled, never judged. */
(() => {
  "use strict";

  const PHASES = ["shared", "plan", "repair", "dialogue", "interview"];
  const PHASE_LABEL = { shared: "shared description", plan: "plan", repair: "repair", dialogue: "dialogue", interview: "interview" };
  const CITY = { mean: 449, max: 1756 };      // register records per parish, whole city (1740 Catastici)
  const P8_LINE = 1.5, P9_LINE = 0.6;

  let api = null;
  const ui = { group: null, mock: false, call: null };

  const $ = (id) => document.getElementById(id);
  const k1 = (n) => (n == null || !Number.isFinite(n) ? "–" : Math.abs(n) >= 1000 ? `${(n / 1000).toFixed(1)}k` : String(Math.round(n)));
  const signed = (n) => `${n >= 0 ? "+" : "−"}${k1(Math.abs(n))}`;
  const secs = (s) => (s == null ? "–" : s < 10 ? `${s.toFixed(1)} s` : s < 120 ? `${Math.round(s)} s` : `${(s / 60).toFixed(1)} min`);
  const r2 = (x) => (x == null || !Number.isFinite(x) ? "–" : x.toFixed(2));
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  const mean = (xs) => (xs.length ? d3.mean(xs) : null);
  const shortModel = (m) => (m || "?").split("/").pop().replace(/-Instruct.*$/, "").replace(/-\d{4}$/, "");
  const stamp = (name) => { const m = /_(\d{8})-(\d{2})(\d{2})\d{2}$/.exec(name); return m ? `${m[1].slice(4, 6)}-${m[1].slice(6)} ${m[2]}:${m[3]}` : ""; };

  // ---- runs and groups ---------------------------------------------------------------------------------------
  function agentsLabel(sel) {
    if (Array.isArray(sel)) return sel.length <= 6 ? sel.join(",") : `${sel.length} chosen agents`;
    return sel || "?";
  }
  const agentsKey = (sel) => (Array.isArray(sel) ? sel.join(",") : String(sel));
  const isPilot = (r) => r.agents_selected !== "all";
  function config(r) {
    const f = r.factors || {};
    // runs from before 2026-12-11 do not have the last two factors: they ran without a partner rule and with every house open
    const partners = f.min_partners || 0, access = f.access || "open";
    return {
      knowledge: f.knowledge, mode: f.mode, dialogue: f.dialogue, partners, access, baseline: partners === 0 && access === "open",
      key: [f.knowledge, f.mode, f.dialogue, partners, access].join("|"),
    };
  }
  const configLabel = (c) => `${c.knowledge} · ${c.mode} · dialogue ${c.dialogue}${c.partners ? ` · asked for ${c.partners} partners` : ""}${c.access === "private" ? " · private houses closed" : ""}`;
  const CONFIG_ORDER = (c) => [c.knowledge === "shared" ? 0 : 1, c.mode === "coordinated" ? 0 : 1, c.dialogue === "on" ? 0 : 1, c.access === "private" ? 1 : 0, c.partners];

  function perAgent(r) {
    const n = r.agents_run || 1, c = r.cost || {}, by = c.by_phase || {};
    const phases = {};
    for (const p of PHASES) {
      const b = by[p];
      if (!b) continue;
      phases[p] = {
        calls: b.calls, total: (b.tokens ?? 0) / n, uncached: (b.uncached_tokens ?? b.tokens ?? 0) / n,
        cached: (b.cached_tokens ?? 0) / n, prompt: (b.prompt_tokens ?? 0) / n, output: (b.output_tokens ?? 0) / n,
        thinking: (b.thinking_tokens ?? 0) / n, raw: b,
      };
    }
    const prompt = d3.sum(Object.values(by), (b) => b.prompt_tokens || 0);
    return {
      phases,
      total: c.tokens_per_agent_day ?? d3.sum(Object.values(phases), (p) => p.total),
      uncached: c.uncached_tokens_per_agent_day ?? d3.sum(Object.values(phases), (p) => p.uncached),
      prompt: prompt / n,
      cacheShare: prompt ? (c.cached_tokens_total || 0) / prompt : null,
      calls: c.calls_per_agent_day,
    };
  }

  function groups() {
    const S = api.S;
    const runs = S.index.filter((r) => r.cost && (ui.mock || !r.mock));
    const by = d3.group(runs, (r) => `${r.model}|${agentsKey(r.agents_selected)}|${r.parish}`);
    const list = [...by].map(([key, rs]) => ({
      key, runs: rs, model: rs[0].model, parish: rs[0].parish, agents: rs[0].agents_selected, mock: rs.every((r) => r.mock),
      latest: d3.max(rs, (r) => r.name.slice(-15)),
    }));
    return list.sort((a, b) => (a.mock - b.mock) || b.latest.localeCompare(a.latest));
  }

  // ---- group picker ----------------------------------------------------------------------------------------
  function renderPicker(G, g) {
    const S = api.S, sel = $("cost-group");
    const openKey = G.find((x) => x.runs.some((r) => r.name === S.data.run.name))?.key;
    sel.replaceChildren(...G.map((x) => {
      const o = el("option", null, `${shortModel(x.model)} · ${agentsLabel(x.agents)} · ${x.parish} (${x.runs.length} run${x.runs.length === 1 ? "" : "s"})${x.mock ? " · mock" : ""}${x.key === openKey ? "  ◂ open run" : ""}`);
      o.value = x.key;
      return o;
    }));
    sel.value = g.key;
    const note = $("cost-note");
    const pilot = g.runs.some(isPilot);
    note.textContent = g.mock ? "Mock runs: token counts are estimated from prompt length, numbers are meaningless."
      : pilot ? `Pilot: ${agentsLabel(g.agents)} out of ${g.runs[0].agents_in_world ?? "?"} agents. Ratios are shown, not tested.` : "";
    note.className = `hint cost-note${pilot || g.mock ? " warn" : ""}`;
  }

  // ---- main chart: tokens per agent-day, stacked by phase, cached part pale -----------------------------------
  function rowsFor(g) {
    const byConf = d3.group(g.runs, (r) => config(r).key);
    const confs = [...byConf.keys()].sort((a, b) => d3.ascending(CONFIG_ORDER(config(byConf.get(a)[0])).join(""), CONFIG_ORDER(config(byConf.get(b)[0])).join("")));
    const rows = [];
    for (const ck of confs) {
      const rs = byConf.get(ck).sort((a, b) => a.name.localeCompare(b.name));
      for (const r of rs) rows.push({ kind: "run", run: r, conf: config(r), pa: perAgent(r), many: rs.length > 1 });
      if (rs.length > 1) {
        const pas = rs.map(perAgent);
        const phases = {};
        for (const p of PHASES) {
          const xs = pas.filter((x) => x.phases[p]);
          if (!xs.length) continue;
          phases[p] = {};
          for (const f of ["total", "uncached", "cached", "prompt", "output", "thinking"]) phases[p][f] = d3.mean(pas, (x) => x.phases[p]?.[f] || 0);
          phases[p].calls = d3.mean(pas, (x) => x.phases[p]?.raw.calls || 0);
        }
        rows.push({
          kind: "mean", conf: config(rs[0]), n: rs.length,
          pa: { phases, total: d3.mean(pas, (x) => x.total), uncached: d3.mean(pas, (x) => x.uncached) },
          range: d3.extent(pas, (x) => x.total), rangeU: d3.extent(pas, (x) => x.uncached),
        });
      }
    }
    return rows;
  }

  function renderBars(g) {
    const S = api.S, box = $("cost-bars");
    box.replaceChildren();
    const rows = rowsFor(g);
    const W = Math.max(300, box.clientWidth || 600);
    const narrow = W < 560;
    const labelOf = (row) => (row.kind === "mean" ? `mean of ${row.n}` : `${configLabel(row.conf)}${row.many ? `  ${stamp(row.run.name)}` : ""}`);
    const fs4 = parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--fs-4")) || 12;   // row labels are level 4
    const labelW = narrow ? 0 : Math.min(W * 0.42, 16 + 0.55 * fs4 * d3.max(rows, (r) => labelOf(r).length));
    const endW = narrow ? 0 : Math.round(10.7 * fs4), rowH = narrow ? 58 : 30, barH = 16;
    const x = d3.scaleLinear().domain([0, d3.max(rows, (r) => Math.max(r.pa.total, r.range?.[1] || 0)) || 1]).nice().range([labelW, W - endW - 8]);
    const H = rows.length * rowH + 26;
    const svg = d3.select(box).append("svg").attr("class", "cost-svg").attr("viewBox", `0 0 ${W} ${H}`).attr("width", W).attr("height", H)
      .attr("role", "img").attr("aria-label", rows.map((r) => `${r.kind === "mean" ? `mean of ${r.n}, ` : ""}${configLabel(r.conf)}: ${k1(r.pa.total)} tokens per agent-day, ${k1(r.pa.uncached)} not cached`).join("; "));
    const defs = svg.append("defs");
    defs.append("pattern").attr("id", "cost-hatch").attr("width", 4).attr("height", 4).attr("patternUnits", "userSpaceOnUse").attr("patternTransform", "rotate(45)")
      .append("rect").attr("width", 1.2).attr("height", 4).attr("class", "hatch-line");
    svg.append("g").attr("class", "axis").attr("transform", `translate(0,${rows.length * rowH + 4})`)
      .call(d3.axisBottom(x).ticks(Math.max(2, Math.floor((W - labelW - endW) / 90))).tickFormat((v) => k1(v)).tickSizeOuter(0));

    rows.forEach((row, i) => {
      const y0 = i * rowH + (narrow ? 32 : (rowH - barH) / 2);
      const g2 = svg.append("g").attr("class", `cost-row ${row.kind}${row.run && row.run.name === S.data.run.name ? " open" : ""}`);
      const lab = labelOf(row);
      const tx = narrow ? 0 : labelW - 8, ty = narrow ? i * rowH + 12 : y0 + barH / 2 + 4;
      g2.append("text").attr("class", "row-label").attr("x", tx).attr("y", ty).attr("text-anchor", narrow ? "start" : "end")
        .text(narrow ? lab.replace("coordinated · ", "") : lab)          // phones: no room for the default mode
        .append("title").text(row.run ? row.run.name : `mean of ${row.n} runs with the same configuration`);
      if (narrow) g2.append("text").attr("class", "row-label").attr("x", 0).attr("y", ty + 14).text(`${k1(row.pa.total)} · not cached ${k1(row.pa.uncached)}`);
      let cur = 0;
      for (const p of PHASES) {
        const ph = row.pa.phases[p];
        if (!ph || !ph.total) continue;
        // uncached first (solid), then the cached part of the same phase (pale, hatched)
        for (const [layer, v] of [["uncached", ph.uncached], ["cached", ph.total - ph.uncached]]) {
          if (v <= 0) continue;
          const r = g2.append("rect").attr("class", `seg ph-${p} ${layer}`)
            .attr("x", x(cur)).attr("y", y0).attr("width", Math.max(0.5, x(cur + v) - x(cur))).attr("height", barH);
          r.append("title").text(phaseTip(p, ph, row));
          if (layer === "cached") g2.append("rect").attr("class", "seg-hatch").attr("x", x(cur)).attr("y", y0).attr("width", Math.max(0.5, x(cur + v) - x(cur))).attr("height", barH).attr("fill", "url(#cost-hatch)").attr("pointer-events", "none");
          cur += v;
        }
      }
      if (row.range && row.range[0] !== row.range[1]) {
        g2.append("line").attr("class", "range").attr("x1", x(row.range[0])).attr("x2", x(row.range[1])).attr("y1", y0 + barH / 2).attr("y2", y0 + barH / 2)
          .append("title").text(`total per agent-day, min ${k1(row.range[0])} to max ${k1(row.range[1])}`);
        for (const v of row.range) g2.append("line").attr("class", "range").attr("x1", x(v)).attr("x2", x(v)).attr("y1", y0 + 3).attr("y2", y0 + barH - 3);
      }
      if (!narrow) g2.append("text").attr("class", "end-label").attr("x", x(Math.max(row.pa.total, row.range?.[1] || 0)) + 6).attr("y", y0 + barH / 2 + 4)
        .text(`${k1(row.pa.total)} · not cached ${k1(row.pa.uncached)}`);
    });
  }
  function phaseTip(p, ph, row) {
    const n = row.run?.agents_run;
    const lines = [
      `${PHASE_LABEL[p]}${row.kind === "mean" ? ` (mean of ${row.n})` : ""}, per agent-day`,
      `total ${Math.round(ph.total)} = prompt ${Math.round(ph.prompt)} + output ${Math.round(ph.output)}`,
      `cached ${Math.round(ph.cached)} · not cached ${Math.round(ph.uncached)}`,
    ];
    if (ph.thinking) lines.push(`thinking ${Math.round(ph.thinking)}`);
    if (row.run) lines.push(`${ph.raw.calls} call${ph.raw.calls === 1 ? "" : "s"} in the run`);
    if (p === "shared") lines.push(`One call per run, spread over ${n ?? "the"} agents: smaller per agent in a full-parish run.`);
    return lines.join("\n");
  }

  // ---- ratios ------------------------------------------------------------------------------------------------
  function renderRatios(g) {
    const box = $("cost-ratios");
    box.replaceChildren();
    // every ratio and difference below compares baseline runs only: a partner rule or closed houses change the cost by themselves
    const confMean = (pred) => {
      const rs = g.runs.filter((r) => config(r).baseline && pred(config(r)));
      if (!rs.length) return null;
      const pas = rs.map(perAgent);
      return { n: rs.length, total: d3.mean(pas, (x) => x.total), uncached: d3.mean(pas, (x) => x.uncached), repair: d3.mean(pas, (x) => x.phases.repair?.total || 0), dialogue: d3.mean(pas, (x) => x.phases.dialogue?.total || 0) };
    };
    const pilot = g.runs.some(isPilot) ? " (pilot)" : "";

    // P8: shared / local, same mode and dialogue
    const p8 = section(box, "Shared memory ÷ own street", `Same mode and dialogue setting. The prediction was at least ${P8_LINE}× for all tokens.${pilot ? " Pilot runs: shown, not tested." : ""}`);
    let any = false;
    for (const mode of ["coordinated", "independent"]) for (const dlg of ["on", "off"]) {
      const sh = confMean((c) => c.knowledge === "shared" && c.mode === mode && c.dialogue === dlg);
      const lo = confMean((c) => c.knowledge === "local" && c.mode === mode && c.dialogue === dlg);
      if (!sh || !lo) continue;
      any = true;
      const sub = el("div", "ratio-block");
      sub.append(el("div", "ratio-head", `${mode} · dialogue ${dlg}${sh.n > 1 || lo.n > 1 ? ` · means of ${sh.n} and ${lo.n} runs` : ""}`));
      sub.append(gauge("all tokens", sh.total / lo.total, P8_LINE, `${k1(sh.total)} ÷ ${k1(lo.total)}`),
        gauge("not cached", sh.uncached / lo.uncached, null, `${k1(sh.uncached)} ÷ ${k1(lo.uncached)}`));
      p8.append(sub);
    }
    if (!any) p8.append(el("p", "hint", "Needs a shared and a local run with the same mode and dialogue setting in this group."));

    // cache share of prompt tokens (P9, exploratory with the implicit cache)
    const p9 = section(box, "Cache share of prompt tokens", `Exploratory: this is the server's automatic prefix cache. The prediction was about an explicit cache, which no run used; its line is ${P9_LINE}.`);
    const shares = g.runs.map((r) => ({ r, s: perAgent(r).cacheShare })).filter((x) => x.s != null);
    if (shares.every((x) => !x.s)) p9.append(el("p", "hint", "No cache reported by this server for these runs (cached tokens are 0)."));
    else {
      const byConf = d3.rollups(shares, (v) => ({ s: d3.mean(v, (x) => x.s), n: v.length, conf: config(v[0].r) }), (x) => config(x.r).key)
        .sort((a, b) => d3.ascending(CONFIG_ORDER(a[1].conf).join(""), CONFIG_ORDER(b[1].conf).join("")));
      for (const [, v] of byConf) p9.append(gauge(configLabel(v.conf) + (v.n > 1 ? ` (mean of ${v.n})` : ""), v.s, P9_LINE, `${Math.round(v.s * 100)}% of prompt tokens`, 1));
    }

    // the cost of talking and the cost of the protocol
    const inter = section(box, "Cost of interaction and coordination", "Differences per agent-day between two configurations of this group.");
    let anyD = false;
    for (const k of ["shared", "local"]) for (const mode of ["coordinated", "independent"]) {
      const on = confMean((c) => c.knowledge === k && c.mode === mode && c.dialogue === "on");
      const off = confMean((c) => c.knowledge === k && c.mode === mode && c.dialogue === "off");
      if (!on || !off) continue;
      anyD = true;
      inter.append(diffLine(`Dialogue on − off (${k}, ${mode})`, on.total - off.total, on.uncached - off.uncached, `of which dialogue calls ${k1(on.dialogue)}`));
    }
    for (const k of ["shared", "local"]) for (const dlg of ["on", "off"]) {
      const co = confMean((c) => c.knowledge === k && c.mode === "coordinated" && c.dialogue === dlg);
      const ind = confMean((c) => c.knowledge === k && c.mode === "independent" && c.dialogue === dlg);
      if (!co || !ind) continue;
      anyD = true;
      inter.append(diffLine(`Coordinated − independent (${k}, dialogue ${dlg})`, co.total - ind.total, co.uncached - ind.uncached,
        `of which repair ${signed(co.repair - ind.repair)} and dialogue ${signed(co.dialogue - ind.dialogue)}: independent meetings are rarely mutual, so they rarely lead to a dialogue`));
    }
    if (!anyD) inter.append(el("p", "hint", "Needs two runs that differ only in dialogue, or only in mode."));
  }
  function section(box, title, hint) {
    const s = el("section", "cost-card");
    s.append(el("h3", null, title));
    if (hint) s.append(el("p", "hint", hint));
    box.append(s);
    return s;
  }
  // a small horizontal gauge: value on a 0..max scale, with an optional reference tick
  function gauge(label, v, line, sub, max) {
    const d = el("div", "gauge");
    const top = el("div", "gauge-top");
    top.append(el("span", "gauge-label", label), el("strong", null, max === 1 ? `${Math.round(v * 100)}%` : r2(v)));
    d.append(top);
    const M = max || Math.max(3, Math.ceil((v || 0) + 0.5));
    const bar = el("div", "gauge-bar");
    const fill = el("div", "gauge-fill");
    fill.style.width = `${Math.min(100, (v / M) * 100)}%`;
    bar.append(fill);
    if (line != null) { const t = el("div", "gauge-line"); t.style.left = `${(line / M) * 100}%`; t.title = `reference ${line}`; bar.append(t); }
    if (!max) { const one = el("div", "gauge-one"); one.style.left = `${(1 / M) * 100}%`; one.title = "1 = same cost"; bar.append(one); }
    d.append(bar);
    if (sub) d.append(el("div", "hint", sub));
    return d;
  }
  function diffLine(label, dt, du, sub) {
    const d = el("div", "diff");
    d.append(el("div", "gauge-label", label));
    const v = el("div", "diff-val");
    v.append(el("strong", null, signed(dt)), el("span", "hint", ` all tokens · ${signed(du)} not cached`));
    d.append(v);
    if (sub) d.append(el("div", "hint", sub));
    return d;
  }

  // ---- time ------------------------------------------------------------------------------------------------
  function renderTime(g) {
    const S = api.S, box = $("cost-time");
    box.replaceChildren();
    const rs = g.runs.filter((r) => r.seconds_by_phase);
    if (!rs.length) { box.append(el("p", "hint", "No timings for these runs: seconds by phase are recorded from 2026-11-09.")); return; }
    const tbl = el("table", "cost-table");
    const hd = tbl.createTHead().insertRow();
    for (const [h, t] of [["Run", null], ["Plan", "Wall-clock seconds of the plan phase (serial: one agent after another)"],
      ["Dialogue", "Seconds of the dialogue phase (thread pool)"], ["Interview", "Seconds of the interview phase (thread pool)"],
      ["Plan / agent", null], ["Estimate", "Plan phase for every agent of the parish at this pace. Serial, so it scales with the number of agents; the parallel phases do not, and are not estimated."]]) {
      const th = el("th", null, h); if (t) th.title = t; hd.append(th);
    }
    const tb = tbl.createTBody();
    for (const r of rs.sort((a, b) => d3.ascending(CONFIG_ORDER(config(a)).join(""), CONFIG_ORDER(config(b)).join("")))) {
      const t = r.seconds_by_phase, n = r.agents_run || 1, all = r.agents_in_world || n;
      const tr = tb.insertRow();
      if (r.name === S.data.run.name) tr.className = "open";
      const name = el("td", "run-cell", `${configLabel(config(r))}${g.runs.filter((x) => config(x).key === config(r).key).length > 1 ? `  ${stamp(r.name)}` : ""}`);
      if (r.resumed) name.append(el("span", "warn", " resumed: partial timing"));
      tr.append(name);
      for (const p of ["plan", "dialogue", "interview"]) tr.append(el("td", "num", t[p] == null ? "–" : secs(t[p])));
      tr.append(el("td", "num", secs((t.plan || 0) / n)));
      tr.append(el("td", "num", n < all ? `${secs(((t.plan || 0) / n) * all)} for ${all}` : "–"));
    }
    box.append(tbl);
    // the open run's longest wait between two logged calls (latency outliers)
    const open = S.data;
    if (g.runs.some((r) => r.name === open.run.name) && open.trace?.length) {
      const calls = open.trace.filter((e) => e.kind.endsWith("_called"));
      let worst = null;
      for (let i = 0; i < open.trace.length; i++) {
        const e = open.trace[i];
        if (!e.kind.endsWith("_called")) continue;
        const prev = open.trace.slice(0, i).reverse().find((x) => x.t != null);
        if (!prev) continue;
        const gap = e.t - prev.t;
        if (!worst || gap > worst.gap) worst = { gap, e };
      }
      if (worst && calls.length) {
        const med = d3.median(calls.map((e) => { const i = open.trace.indexOf(e); const p = open.trace[i - 1]; return p ? e.t - p.t : null; }).filter((v) => v != null));
        const few = (S.prep?.ran.length || 0) <= 10 ? ` With ${S.prep.ran.length} agents one slow call can dominate a phase.` : "";
        box.append(el("p", "hint", `Open run: the longest wait before a logged call was ${secs(worst.gap)} (${worst.e.phase}, ${worst.e.agent}); the median is ${secs(med)}.${few}`));
      }
    }
  }

  // ---- scale (P10) -------------------------------------------------------------------------------------------
  function renderScale(g) {
    const S = api.S, box = $("cost-scale");
    box.replaceChildren();
    // same model and the same way of choosing agents, any parish; full runs only make sense across parishes
    const peers = S.index.filter((r) => r.cost && r.model === g.model && (ui.mock || !r.mock) && agentsKey(r.agents_selected) === agentsKey(g.agents) && r.records);
    const pts = [];
    for (const k of ["shared", "local"]) {
      const byP = d3.group(peers.filter((r) => config(r).baseline && config(r).knowledge === k && config(r).mode === "coordinated" && config(r).dialogue === "on"), (r) => r.records);
      for (const [rec, rs] of byP) pts.push({ k, rec, parish: rs[0].parish, n: rs.length, prompt: d3.mean(rs, (r) => perAgent(r).prompt), uncached: d3.mean(rs, (r) => perAgent(r).uncached) });
    }
    const parishes = new Set(pts.map((p) => p.rec));
    box.append(el("p", "hint", `Prompt tokens per agent-day against the number of register records in the parish. Coordinated runs with dialogue on, ${shortModel(g.model)}, agents: ${agentsLabel(g.agents)}.`));
    if (parishes.size < 2) {
      box.append(el("p", "cost-empty", `Only ${[...new Set(pts.map((p) => p.parish))].join(", ") || "one parish"} so far. Needs San Fantin (74 records) and a parish of about 200 records with the same model and agent selection (A, day 5).`));
      return;
    }
    const W = Math.max(280, box.clientWidth || 360), H = 220, m = { l: 44, r: 12, t: 10, b: 34 };
    const maxRec = Math.max(...parishes);
    const xMax = ui.extrapolate ? CITY.max : maxRec * 1.15;
    const fit = (k, f) => {
      const ps = pts.filter((p) => p.k === k);
      if (ps.length < 2) return null;
      const mx = d3.mean(ps, (p) => p.rec), my = d3.mean(ps, (p) => p[f]);
      const b = d3.sum(ps, (p) => (p.rec - mx) * (p[f] - my)) / d3.sum(ps, (p) => (p.rec - mx) ** 2);
      return (x) => my + b * (x - mx);
    };
    const fits = { shared: fit("shared", "prompt"), local: fit("local", "prompt") };
    const yMax = d3.max([...pts.map((p) => p.prompt), ...(ui.extrapolate ? Object.values(fits).filter(Boolean).map((f) => f(xMax)) : [])]) || 1;
    const x = d3.scaleLinear().domain([0, xMax]).nice().range([m.l, W - m.r]);
    const y = d3.scaleLinear().domain([0, yMax]).nice().range([H - m.b, m.t]);
    const svg = d3.select(box).append("svg").attr("class", "cost-svg").attr("viewBox", `0 0 ${W} ${H}`).attr("width", W).attr("height", H)
      .attr("role", "img").attr("aria-label", pts.map((p) => `${p.k} ${p.parish} ${p.rec} records: ${k1(p.prompt)} prompt tokens per agent-day`).join("; "));
    svg.append("g").attr("class", "axis").attr("transform", `translate(0,${H - m.b})`).call(d3.axisBottom(x).ticks(5).tickSizeOuter(0));
    svg.append("g").attr("class", "axis").attr("transform", `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4).tickFormat((v) => k1(v)).tickSizeOuter(0));
    svg.append("text").attr("class", "axis-title").attr("x", W - m.r).attr("y", H - 4).attr("text-anchor", "end").text("register records in the parish");
    for (const k of ["shared", "local"]) {
      const ps = pts.filter((p) => p.k === k).sort((a, b) => a.rec - b.rec);
      if (!ps.length) continue;
      svg.append("path").attr("class", `scale-line k-${k}`).attr("d", d3.line().x((p) => x(p.rec)).y((p) => y(p.prompt))(ps));
      if (ui.extrapolate && fits[k]) {
        svg.append("path").attr("class", `scale-line k-${k} extrap`).attr("d", d3.line()([[x(ps.at(-1).rec), y(fits[k](ps.at(-1).rec))], [x(xMax), y(fits[k](xMax))]]));
        for (const [lab, rec] of [["city mean", CITY.mean], ["largest parish", CITY.max]]) {
          if (rec > xMax) continue;
          svg.append("circle").attr("class", `scale-pt k-${k} extrap`).attr("cx", x(rec)).attr("cy", y(fits[k](rec))).attr("r", 3)
            .append("title").text(`${k}, extrapolated to ${lab} (${rec} records): ${k1(fits[k](rec))} prompt tokens per agent-day`);
        }
      }
      svg.append("g").selectAll("circle").data(ps).join("circle").attr("class", `scale-pt k-${k}`).attr("cx", (p) => x(p.rec)).attr("cy", (p) => y(p.prompt)).attr("r", 3.5)
        .append("title").text((p) => `${k} · ${p.parish} (${p.rec} records): ${k1(p.prompt)} prompt tokens, ${k1(p.uncached)} not cached, per agent-day${p.n > 1 ? `, mean of ${p.n}` : ""}`);
      const last = ps.at(-1);
      svg.append("text").attr("class", `scale-lab k-${k}`).attr("x", x(last.rec) + 6).attr("y", y(last.prompt) - 6).text(k);
    }
    if (ui.extrapolate) for (const [lab, rec] of [["city mean", CITY.mean], ["largest", CITY.max]]) {
      if (rec > xMax) continue;
      svg.append("line").attr("class", "city-tick").attr("x1", x(rec)).attr("x2", x(rec)).attr("y1", m.t).attr("y2", H - m.b);
      svg.append("text").attr("class", "axis-title").attr("x", x(rec) - 3).attr("y", m.t + 8).attr("text-anchor", "end").text(lab);
    }
    // P10 ratio between the two smallest parishes in shared mode
    const sh = pts.filter((p) => p.k === "shared").sort((a, b) => a.rec - b.rec);
    if (sh.length >= 2) {
      const ratio = sh[1].prompt / sh[0].prompt, rr = sh[1].rec / sh[0].rec;
      box.append(el("p", "hint", `Shared, ${sh[1].parish} ÷ ${sh[0].parish}: prompt tokens ×${r2(ratio)} for records ×${r2(rr)}. The prediction is ${r2(1.1)} to ${r2(1.4)} for San Fantin ÷ San Boldo.`));
    }
    const ex = el("label", "check");
    const cb = el("input"); cb.type = "checkbox"; cb.checked = !!ui.extrapolate;
    cb.onchange = () => { ui.extrapolate = cb.checked; renderScale(g); };
    ex.append(cb, document.createTextNode(` Extrapolate (dashed) to the city mean (${CITY.mean} records) and the largest parish (${CITY.max})`));
    box.append(ex);
  }

  // ---- the open run, call by call ----------------------------------------------------------------------------
  function renderCalls() {
    const S = api.S, box = $("cost-calls");
    box.replaceChildren();
    const D = S.data;
    box.append(el("p", "hint", `Open run: ${window.Terms.runName(D.run.name)}. One bar per model call, in order; height is prompt tokens, the pale part was served from the cache. Hollow outline: a retry after unparseable output.`));
    const calls = (D.trace || []).filter((e) => e.kind.endsWith("_called") && e.detail);
    if (!calls.length) { box.append(el("p", "cost-empty", "No event log for this run (before trace.jsonl): only the phase totals above are available.")); return; }
    const W = Math.max(280, box.clientWidth || 600), H = 150, m = { l: 44, r: 8, t: 8, b: 22 };
    const x = d3.scaleBand().domain(d3.range(calls.length)).range([m.l, W - m.r]).paddingInner(calls.length > 60 ? 0.1 : 0.25);
    const y = d3.scaleLinear().domain([0, d3.max(calls, (e) => e.detail.prompt_tokens || 0) || 1]).nice().range([H - m.b, m.t]);
    const svg = d3.select(box).append("svg").attr("class", "cost-svg").attr("viewBox", `0 0 ${W} ${H}`).attr("width", W).attr("height", H)
      .attr("role", "img").attr("aria-label", `${calls.length} model calls; prompt tokens per call`);
    svg.append("g").attr("class", "axis").attr("transform", `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4).tickFormat((v) => k1(v)).tickSizeOuter(0));
    // phase bands along the bottom
    const spans = [];
    calls.forEach((e, i) => { const last = spans.at(-1); if (last && last.phase === e.phase) last.to = i; else spans.push({ phase: e.phase, from: i, to: i }); });
    for (const s of spans) {
      svg.append("rect").attr("class", `band ph-${s.phase}`).attr("x", x(s.from)).attr("y", H - m.b + 4).attr("width", x(s.to) + x.bandwidth() - x(s.from)).attr("height", 4);
      if (x(s.to) + x.bandwidth() - x(s.from) > 40) svg.append("text").attr("class", "axis-title").attr("x", x(s.from)).attr("y", H - 2).text(PHASE_LABEL[s.phase] || s.phase);
    }
    const g = svg.append("g").selectAll("g").data(calls).join("g").attr("class", (e, i) => `call${ui.call === e.seq ? " picked" : ""}`)
      .on("click", (ev, e) => { ui.call = ui.call === e.seq ? null : e.seq; renderCalls(); });
    g.append("rect").attr("class", (e) => `seg ph-${e.phase} cached`).attr("x", (e, i) => x(i)).attr("width", x.bandwidth())
      .attr("y", (e) => y(e.detail.prompt_tokens || 0)).attr("height", (e) => y(0) - y(e.detail.prompt_tokens || 0));
    g.append("rect").attr("class", (e) => `seg ph-${e.phase} uncached${(e.detail.attempt || 1) > 1 || e.detail.parsed === false ? " retry" : ""}`).attr("x", (e, i) => x(i)).attr("width", x.bandwidth())
      .attr("y", (e) => y((e.detail.prompt_tokens || 0) - (e.detail.cached_tokens || 0))).attr("height", (e) => y(0) - y((e.detail.prompt_tokens || 0) - (e.detail.cached_tokens || 0)));
    g.append("title").text((e) => callText(e));
    const pick = calls.find((e) => e.seq === ui.call);
    if (pick) {
      const p = el("div", "call-detail");
      p.append(el("span", null, callText(pick)));
      if ((pick.phase === "plan" || pick.phase === "repair") && pick.agent) {
        const b = el("button", "linklike", `${pick.agent} in the protocol view`);
        b.onclick = () => { api.setSelected(pick.agent, false); api.setView("protocol"); };
        p.append(document.createTextNode(" "), b);
      }
      box.append(p);
    }
  }
  function callText(e) {
    const d = e.detail || {};
    const who = e.agent ? `${e.agent}${d.with ? ` with ${d.with}` : ""}` : "run";
    return `${e.phase} · ${who}${d.hour != null ? ` · ${String(d.hour).padStart(2, "0")}:00` : ""}: prompt ${d.prompt_tokens ?? "?"} (cached ${d.cached_tokens ?? 0}), output ${d.output_tokens ?? "?"}${(d.attempt || 1) > 1 ? ` · attempt ${d.attempt}` : ""}${d.parsed === false ? " · not parsed" : ""}`;
  }

  // ---- render ------------------------------------------------------------------------------------------------
  function render() {
    const S = api.S;
    if (!S.data || !S.index.length) return;
    const G = groups();
    if (!G.length) { $("cost-body").hidden = true; $("cost-empty-all").hidden = false; return; }
    $("cost-body").hidden = false; $("cost-empty-all").hidden = true;
    let g = G.find((x) => x.key === ui.group);
    if (!g) { g = G.find((x) => !x.mock) || G[0]; ui.group = g.key; }
    renderPicker(G, g);
    renderBars(g);
    renderRatios(g);
    renderTime(g);
    renderScale(g);
    renderCalls();
  }

  function init(a) {
    api = a;
    $("cost-group").onchange = (e) => { ui.group = e.target.value; render(); };
    $("cost-mock").onchange = (e) => { ui.mock = e.target.checked; render(); };
    let w = 0;
    new ResizeObserver((ents) => {
      const nw = Math.round(ents[0].contentRect.width);
      if (api.S.view === "cost" && nw !== w) { w = nw; render(); }
    }).observe($("view-cost"));
  }
  function reset() { ui.call = null; }        // the comparison group survives a run change: it is about all runs

  window.CostView = { init, render, reset };
})();
