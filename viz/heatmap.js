/* Knowledge heatmap (viz/PLAN.md, step 5): the end-of-day interview, one row per agent, one column per question.
   Colours show which agents gave the same answer; agreement and coverage come from interviews.json (A's numbers).
   The answer key and the verdict borders come from B's verify.py (data.verdicts) or, for the event in shared mode,
   from the common description. This view never decides what is true itself.
   Where each answer came from (provenance: first_hand / heard / guess / imagined / unknown) is A's label in
   interviews.json, or the same label on B's verdict rows for runs exported before interviews.json carried it. */
(() => {
  "use strict";

  const FIELD_ORDER = ["use", "vacant", "location", "start_hour", "end_hour", "kind"];
  const SHORT = {
    house: "house", warehouse: "wareh.", bottega: "bott.", house_and_bottega: "h+bott.", school: "school",
    other: "other", yes: "yes", no: "no", PARISH_CHURCH: "church", OUTSIDE_PARISH: "outside",
    mass: "mass", procession: "proc.", market: "market", fair: "fair", shop: "shop", workshop: "wkshop",
  };
  const VERDICT_MARK = { supported: "✓", contradicted: "✗", unverifiable: "?" };
  // run_day.py v13: first_hand = in the agent's own register lines (the whole register in shared mode);
  // heard = a fact about it entered memory from a conversation; guess = neither; imagined = the event in local mode
  const PROVENANCE = {
    first_hand: "first-hand: in this agent's own register lines",
    heard: "heard: a fact about it entered this agent's memory in a conversation",
    guess: "guess: neither in its register lines nor heard",
    imagined: "imagined: local mode has no common event description, and nothing was heard about it",
    unknown: "answered unknown",
  };
  const N_COLOURS = 6;                              // --cat-0 .. --cat-5 in style.css; rarer values share the last

  let api = null;
  const ui = { order: "id", verdicts: true, heard: true };
  let cache = { run: null };

  const $ = (id) => document.getElementById(id);
  const hh = (h) => `${String(h).padStart(2, "0")}:00`;
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  const isUnknown = (v) => v == null || v === "" || v === "unknown";
  const short = (v) => {
    const s = String(v);
    if (SHORT[s]) return SHORT[s];
    if (/^BLD-\d+$/.test(s)) return s.slice(4);
    if (s.includes("+")) return s.split("+").map((x) => SHORT[x] || x.slice(0, 4)).join("+");
    return s.length > 7 ? `${s.slice(0, 6)}…` : s;
  };

  function index() {
    const S = api.S, D = S.data;
    if (cache.run === D.run.name) return cache;
    const iv = D.interviews || { objects: {}, answers: {}, by_object: {} };
    const agents = Object.keys(iv.answers || {}).sort(api.byId);

    // columns: every object asked, with the fields that appear in any answer, in a fixed order
    const cols = [];
    for (const [obj, kind] of Object.entries(iv.objects || {})) {
      const fields = new Set();
      for (const a of agents) for (const f of Object.keys(iv.answers[a]?.[obj] || {})) fields.add(f);
      for (const f of [...fields].sort((x, y) => (FIELD_ORDER.indexOf(x) + 99) % 99 - (FIELD_ORDER.indexOf(y) + 99) % 99)) {
        const key = `${obj}.${f}`;
        const values = agents.map((a) => iv.answers[a]?.[obj]?.[f]).filter((v) => !isUnknown(v));
        // colour by frequency inside the column: the most common answer always gets the first colour
        const counts = d3.rollups(values, (v) => v.length, (v) => String(v)).sort((x, y) => y[1] - x[1] || x[0].localeCompare(y[0]));
        const colour = new Map(counts.map(([v], i) => [v, Math.min(i, N_COLOURS - 1)]));
        cols.push({ key, obj, kind, field: f, colour, stats: iv.by_object?.[key] || {} });
      }
    }

    // verdicts on interview answers (B), keyed agent|object|field; evidence gives the answer key per column
    const verdict = new Map(), evidence = new Map();
    for (const v of D.verdicts || []) {
      if (v.source !== "interview") continue;
      verdict.set(`${v.agent}|${v.object}|${v.field}`, v);
      if (v.evidence != null && v.evidence !== "" && !evidence.has(`${v.object}.${v.field}`)) evidence.set(`${v.object}.${v.field}`, v.evidence);
    }
    // provenance per answer: interviews.json first, else the verdict rows (same label, copied by verify.py)
    const prov = new Map();
    for (const [aid, objs] of Object.entries(iv.provenance || {})) {
      for (const [obj, flds] of Object.entries(objs || {})) for (const [f, p] of Object.entries(flds || {})) prov.set(`${aid}|${obj}|${f}`, p);
    }
    const provSource = prov.size ? "interviews.json" : null;
    if (!prov.size) for (const [k, v] of verdict) if (v.provenance) prov.set(k, v.provenance);
    const shared = D.shared_memory?.event_description || null;
    const eventId = D.shared_memory?.event?.id;

    // who talked with whom (for grouping) and which dialogue facts each agent heard, per object.field
    const talked = new Map(agents.map((a) => [a, new Set()]));
    const heard = new Map();                         // "aid|obj.field" -> [{dialogue, values[]}]
    for (const d of D.dialogues || []) {
      talked.get(d.a)?.add(d.b);
      talked.get(d.b)?.add(d.a);
      const facts = d.facts_in_memory
        ? d.facts_in_memory.map((s) => { const sp = s.indexOf(" "), eq = s.indexOf("=", sp + 1); return { about: s.slice(0, sp), field: s.slice(sp + 1, eq), value: s.slice(eq + 1) }; })
        : (d.mentions || []).map((m) => ({ about: String(m.about), field: String(m.field), value: String(m.value), raw: true }));
      for (const f of facts) for (const aid of [d.a, d.b]) {
        const k = `${aid}|${f.about}.${f.field}`;
        const list = heard.get(k) || heard.set(k, []).get(k);
        let item = list.find((x) => x.d === d);
        if (!item) list.push(item = { d, values: [], raw: !!f.raw });
        item.values.push(f.value);
      }
    }

    // conversation groups: connected components of the talk graph
    const groupOf = new Map();
    let g = 0;
    for (const a of agents) {
      if (groupOf.has(a)) continue;
      const stack = [a];
      groupOf.set(a, g);
      while (stack.length) for (const b of talked.get(stack.pop()) || []) if (!groupOf.has(b)) { groupOf.set(b, g); stack.push(b); }
      g += 1;
    }
    const heardCells = [...prov].filter(([, p]) => p === "heard").map(([k]) => k);
    cache = { run: D.run.name, iv, agents, cols, verdict, evidence, shared, eventId, talked, heard, groupOf,
              hasVerdicts: verdict.size > 0, prov, hasProv: prov.size > 0, heardCells,
              provSource: provSource || (prov.size ? "verdicts.jsonl" : null) };
    return cache;
  }

  function answerKey(C, col) {
    if (col.kind === "event" && C.shared && col.obj === C.eventId && C.shared[col.field] != null) {
      return { value: String(C.shared[col.field]), source: "common description" };
    }
    if (C.evidence.has(col.key)) return { value: String(C.evidence.get(col.key)), source: "register (verify.py)" };
    return null;
  }

  function rowsInOrder(C) {
    if (ui.order !== "talk") return C.agents.map((a) => ({ aid: a }));
    const groups = d3.groups(C.agents, (a) => C.groupOf.get(a));
    const many = groups.filter(([, m]) => m.length > 1).sort((x, y) => y[1].length - x[1].length || api.byId(x[1][0], y[1][0]));
    const alone = groups.filter(([, m]) => m.length === 1).flatMap(([, m]) => m);
    const out = [];
    for (const [, m] of many) {
      out.push({ header: `Talked together: ${m.length} agents` });
      for (const a of m) out.push({ aid: a });
    }
    if (alone.length) {
      out.push({ header: `Did not talk to anyone (${alone.length})` });
      for (const a of alone) out.push({ aid: a });
    }
    return out;
  }

  // ---- table -------------------------------------------------------------------------------------------------------
  function renderTable(C) {
    const S = api.S, table = $("hm-table");
    table.replaceChildren();
    if (!C.agents.length) {
      $("hm-empty").hidden = false;
      return;
    }
    $("hm-empty").hidden = true;
    const showV = ui.verdicts && C.hasVerdicts;
    const showH = ui.heard && C.hasProv;

    // header: object row (merged over its fields) and field row
    const thead = el("thead");
    const r1 = el("tr"), r2 = el("tr");
    r1.append(el("th", "corner", ""));
    r2.append(el("th", "corner", "Agent"));
    for (const [obj, cols] of d3.groups(C.cols, (c) => c.obj)) {
      const th = el("th", "obj", obj);
      th.colSpan = cols.length;
      th.title = obj.startsWith("BLD-") ? (S.data.derived?.register_line?.[obj] || obj) : (S.data.shared_memory?.event?.name || obj);
      r1.append(th);
      for (const c of cols) r2.append(el("th", "fld", c.field.replace("_", " ")));
    }
    thead.append(r1, r2);

    const tbody = el("tbody");
    // answer key row
    const keyRow = el("tr", "key-row");
    const kh = el("th", "rowhead", "Answer key");
    kh.title = "Register value from B's verify.py, or the common event description in shared mode. Blank: no answer key.";
    keyRow.append(kh);
    for (const c of C.cols) {
      const k = answerKey(C, c);
      const td = el("td", "answer-key", k ? short(k.value) : "");
      td.title = k ? `${k.value} · ${k.source}` : "No answer key for this question";
      keyRow.append(td);
    }
    tbody.append(keyRow);

    for (const row of rowsInOrder(C)) {
      if (row.header) {
        const tr = el("tr", "group-row");
        const th = el("th", null, row.header);
        th.colSpan = C.cols.length + 1;
        tr.append(th);
        tbody.append(tr);
        continue;
      }
      const aid = row.aid, a = S.prep.agentBy.get(aid);
      const tr = el("tr");
      if (aid === S.selected) tr.classList.add("selected");
      else if (S.selected && C.talked.get(S.selected)?.has(aid)) tr.classList.add("partner");
      const th = el("th", "rowhead");
      const b = el("button", "linklike", aid);
      b.type = "button";
      b.title = [a?.name, a?.tenure, a?.occupation].filter(Boolean).join(" · ");
      b.onclick = () => api.setSelected(S.selected === aid ? null : aid);
      th.append(b);
      const n = C.talked.get(aid)?.size || 0;
      if (n) th.append(el("span", "talk-count", ` · ${n} talk${n === 1 ? "" : "s"}`));
      tr.append(th);

      for (const c of C.cols) {
        const v = C.iv.answers[aid]?.[c.obj]?.[c.field];
        const td = el("td", "cell");
        const btn = el("button");
        btn.type = "button";
        const unknown = isUnknown(v);
        btn.className = unknown ? "ans unknown" : `ans cat-${c.colour.get(String(v))}`;
        btn.textContent = unknown ? "·" : short(v);
        const vd = C.verdict.get(`${aid}|${c.obj}|${c.field}`);
        const claim = vd && !unknown && vd.verdict !== "no_claim" && vd.reason !== "no_assertion_unknown";
        if (showV && claim) {
          btn.classList.add(`v-${vd.verdict}`);
          btn.append(el("span", "vmark", VERDICT_MARK[vd.verdict] || ""));
        }
        const pv = C.prov.get(`${aid}|${c.obj}|${c.field}`);
        if (showH && pv === "heard" && !unknown) {
          btn.classList.add("p-heard");
          btn.append(el("span", "hmark", "H"));
        }
        btn.title = `${aid} · ${c.obj} ${c.field}: ${unknown ? "unknown" : v}`
          + `${pv && !unknown ? ` · ${pv.replace("_", "-")}` : ""}${showV && claim ? ` · ${vd.verdict} (${vd.reason})` : ""}`;
        const ck = `${aid}|${c.obj}|${c.field}`;
        if (S.cell === ck) btn.classList.add("focused");
        btn.onclick = () => { S.cell = ck; api.setSelected(aid, false); api.writeHash(); render(); api.redrawMapSide(); };
        td.append(btn);
        tr.append(td);
      }
      tbody.append(tr);
    }

    const tfoot = el("tfoot");
    for (const [label, prop, title] of [
      ["Agreement", "pairwise_agreement", "Share of agent pairs with the same answer, among agents who answered (from interviews.json)"],
      ["Coverage", "coverage", "Share of agents who gave an answer other than unknown"],
    ]) {
      const tr = el("tr");
      const th = el("th", "rowhead", label);
      th.title = title;
      tr.append(th);
      for (const c of C.cols) {
        const x = c.stats?.[prop];
        const td = el("td", "stat", x == null ? "–" : x.toFixed(2));
        if (x != null) td.style.setProperty("--x", String(x));
        tr.append(td);
      }
      tfoot.append(tr);
    }
    const colgroup = el("colgroup");
    colgroup.append(el("col", "c-rowhead"));
    for (let i = 0; i < C.cols.length; i += 1) colgroup.append(el("col", "c-cell"));
    table.append(colgroup, thead, tbody, tfoot);
    fit();
  }

  /* Size the table from the space it has: columns share the width, rows share the height, text follows the cell.
     Below the minimum cell size the table keeps that size and scrolls inside its box instead. */
  function fit() {
    const main = $("hm-main"), table = $("hm-table");
    if (!main || !table || !table.rows.length || main.clientWidth === 0) return;
    const n = Math.max(1, cache.cols?.length || 1);
    const cs = getComputedStyle(main);
    const availW = main.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) - 8;
    const gap = 2;
    const rowheadW = Math.round(Math.min(150, Math.max(84, availW * 0.09)));
    const colW = Math.floor(Math.min(140, Math.max(40, (availW - rowheadW) / n - gap)));
    table.style.width = `${rowheadW + n * (colW + gap) + gap}px`;
    table.querySelector("col.c-rowhead").style.width = `${rowheadW}px`;
    table.querySelectorAll("col.c-cell").forEach((c) => { c.style.width = `${colW}px`; });

    // rows: agent rows share what is left of the visible height after header, key, group and footer rows
    const bodyRows = table.tBodies[0].querySelectorAll("tr:not(.key-row):not(.group-row)").length || 1;
    const top = table.getBoundingClientRect().top - main.getBoundingClientRect().top + main.scrollTop;
    const fixed = (table.tHead?.offsetHeight || 0) + (table.tFoot?.offsetHeight || 0)
      + [...table.tBodies[0].querySelectorAll("tr.key-row, tr.group-row")].reduce((s, r) => s + r.offsetHeight, 0);
    const availH = main.clientHeight - top - fixed - parseFloat(cs.paddingBottom) - 8;
    // on narrow screens the view grows with its content, so its height says nothing about the space: fixed rows
    const stacked = window.matchMedia("(max-width: 900px)").matches;
    // rows never get much taller than the cells are wide, so a few agents on a wide screen do not become slabs
    const rowCap = Math.min(56, Math.max(24, colW * 0.6));
    const rowH = stacked ? 28 : Math.round(Math.min(rowCap, Math.max(24, availH / bodyRows - gap)));
    const fs = Math.min(16, Math.max(10.5, Math.min(colW * 0.24, rowH * 0.5)));
    table.style.setProperty("--row-h", `${rowH}px`);
    table.style.setProperty("--cell-fs", `${fs.toFixed(1)}px`);
    // header rows stay visible when many agents scroll: the second header row sticks below the first
    const r1 = table.tHead?.rows[0];
    if (r1) table.style.setProperty("--head1-h", `${r1.offsetHeight + gap}px`);
  }

  // ---- detail of one cell ------------------------------------------------------------------------------------------
  function renderDetail(C) {
    const S = api.S, box = $("hm-detail");
    box.replaceChildren();
    if (!S.cell) {
      box.append(el("p", "hint", "Click a cell to see the answer, the answer key and the dialogues where this agent heard about it."));
      return;
    }
    const [aid, obj, field] = S.cell.split("|");
    const col = C.cols.find((c) => c.obj === obj && c.field === field);
    if (!col || !C.agents.includes(aid)) { S.cell = null; renderDetail(C); return; }
    const a = S.prep.agentBy.get(aid);
    const v = C.iv.answers[aid]?.[obj]?.[field];
    box.append(el("div", "side-label", "Interview answer"));
    box.append(el("h3", null, `${obj} · ${field.replace("_", " ")}`));
    box.append(el("p", "card-text", [aid, a?.name, a?.occupation || a?.tenure].filter(Boolean).join(" · ")));
    box.append(el("div", "big-answer", isUnknown(v) ? "unknown" : String(v)));
    const pv = C.prov.get(S.cell);
    box.append(el("div", "side-label", "Where the answer came from"));
    box.append(el("p", `card-text${pv === "heard" ? " prov-heard" : ""}`,
      pv ? (PROVENANCE[pv] || pv) : "Not recorded for this run (interviews.json has no provenance and no verdict row carries one)."));

    if (obj.startsWith("BLD-")) box.append(el("div", "register-line", S.data.derived?.register_line?.[obj] || obj));
    const k = answerKey(C, col);
    box.append(el("div", "side-label", "Answer key"));
    box.append(el("p", "card-text", k ? `${k.value} (${k.source})` : "None: no register value, and no common description for this question."));
    const vd = C.verdict.get(S.cell);
    if (vd) {
      box.append(el("div", "side-label", "verify.py"));
      box.append(el("p", "card-text", `${vd.verdict} · ${vd.reason}`));
    } else if (!C.hasVerdicts) {
      box.append(el("p", "hint", "No verdicts loaded: run verify.py, then export_viz.py."));
    }

    // same answer from others
    const same = isUnknown(v) ? [] : C.agents.filter((x) => x !== aid && String(C.iv.answers[x]?.[obj]?.[field]) === String(v));
    box.append(el("div", "side-label", "Same answer"));
    box.append(el("p", "card-text", isUnknown(v) ? "–" : same.length ? same.join(", ") : "Nobody else"));

    // dialogues where this agent heard about it
    const list = C.heard.get(`${aid}|${obj}.${field}`) || [];
    box.append(el("div", "side-label", `Heard in dialogues (${list.length})`));
    if (!list.length) box.append(el("p", "card-text", "No dialogue of this agent stored a fact about it."));
    const ul = el("ul", "follow-list");
    for (const item of list.sort((x, y) => x.d.hour - y.d.hour)) {
      const other = item.d.a === aid ? item.d.b : item.d.a;
      const li = el("li");
      const b = el("button", "linklike", `${hh(item.d.hour)} with ${other}`);
      b.type = "button";
      b.onclick = () => window.DialogueView?.open(`${item.d.a}|${item.d.b}|${item.d.hour}`, { jumpHour: true });
      li.append(b, ` : ${item.values.join(", ")}${item.raw ? " (model's unchecked list)" : ""}`);
      if (!isUnknown(v) && item.values.some((x) => String(x) === String(v))) li.append(el("span", "flag ok", "same as answer"));
      ul.append(li);
    }
    box.append(ul);
  }

  function renderControls(C) {
    $("hm-order").value = ui.order;
    $("hm-verdicts").checked = ui.verdicts && C.hasVerdicts;
    $("hm-verdicts").disabled = !C.hasVerdicts;
    $("hm-verdicts-label").title = C.hasVerdicts ? "Borders from verify.py" : "No verdicts in this export: run verify.py, then export_viz.py";
    $("hm-legend-verdicts").hidden = !(ui.verdicts && C.hasVerdicts);
    $("hm-heard").checked = ui.heard && C.hasProv;
    $("hm-heard").disabled = !C.hasProv;
    $("hm-heard-label").title = C.hasProv
      ? `Mark answers the agent heard in a conversation (provenance from ${C.provSource})`
      : "This run has no answer provenance (interviews.json before v13, and no verdict row carries one)";
    $("hm-legend-heard").hidden = !(ui.heard && C.hasProv);
    const f = api.S.data.metrics?.interview_consistency || {};
    const fmt = (x) => (x == null ? "–" : x.toFixed(2));
    $("hm-summary").textContent = `${C.agents.length} agents · ${C.cols.length} questions · agreement: all ${fmt(f.agreement_all)}, `
      + `talked ${fmt(f.agreement_talked)} (${f.pairs_talked ?? 0} pairs), not talked ${fmt(f.agreement_not_talked)} (${f.pairs_not_talked ?? 0} pairs)`
      + (C.hasProv ? ` · ${C.heardCells.length} heard${heardVerdicts(C)}` : " · provenance not recorded");
  }

  // verdicts on the heard answers, e.g. " (5 supported, 2 contradicted)"; only claims, as on the cells
  function heardVerdicts(C) {
    if (!C.hasVerdicts || !C.heardCells.length) return "";
    const n = d3.rollup(C.heardCells.map((k) => C.verdict.get(k)).filter((v) => v && v.verdict !== "no_claim"), (x) => x.length, (v) => v.verdict);
    const parts = ["supported", "contradicted", "unverifiable"].filter((x) => n.get(x)).map((x) => `${n.get(x)} ${x}`);
    return parts.length ? ` (${parts.join(", ")})` : "";
  }

  function render() {
    if (!api || !api.S.data || api.S.view !== "heatmap") return;
    const C = index();
    renderControls(C);
    renderTable(C);
    renderDetail(C);
  }

  function init(a) {
    api = a;
    new ResizeObserver(() => { if (api.S.view === "heatmap") fit(); }).observe($("hm-main"));
    $("hm-order").onchange = (e) => { ui.order = e.target.value; render(); };
    $("hm-verdicts").onchange = (e) => { ui.verdicts = e.target.checked; render(); };
    $("hm-heard").onchange = (e) => { ui.heard = e.target.checked; render(); };
  }
  function reset() { cache = { run: null }; }

  window.HeatmapView = { init, render, reset };
})();
