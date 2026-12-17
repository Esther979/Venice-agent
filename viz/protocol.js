/* Protocol view (viz/PLAN.md, step 4): how agents schedule meetings in coordinated mode.
   Reads trace.jsonl (data.trace), the raw plans before coordination (data.plans_raw) and the final schedules.
   Every meeting written in a raw plan ends in exactly one state: kept, removed by the repair call, declined by the
   invitee, aborted (the partner had already planned and was elsewhere), dropped because it was set outside the parish,
   dropped by the access rule (private houses closed), or dropped because the invitee was not run.
   The states come from trace events; "removed by repair" is what is left for an agent whose repair call parsed.
   Nothing here re-runs the protocol: it only lines up what run_day.py logged. */
(() => {
  "use strict";

  const HOURS = d3.range(6, 22);
  const OUTCOME = {
    committed: { label: "committed", mark: "✓", cls: "o-committed", text: "accepted by the invitee" },
    declined: { label: "declined", mark: "✗", cls: "o-declined", text: "the invitee was elsewhere or did not list the inviter" },
    not_run: { label: "invitee not run", mark: "∅", cls: "o-notrun", text: "the invitee is not in this run (agent sample), not a protocol failure" },
    unresolved: { label: "unresolved", mark: "?", cls: "o-unresolved", text: "no outcome in the trace (a resumed or interrupted run?)" },
  };
  // fate of each meeting written in a raw plan, in display order
  const FATE = [
    ["kept", "kept", "Kept: in the final schedule"],
    ["repair", "removed by repair", "Removed by the repair call (the model dropped it while fixing errors)"],
    ["declined", "declined", "Declined: the invitee planned something else at that hour"],
    ["aborted", "aborted", "Aborted: the partner had already planned and was not there"],
    ["outside", "dropped: outside parish", "Dropped: the meeting was set outside the parish, which is the rest of the city, not a place"],
    // run_day.py logs one event for both cases of the access rule: a private house, and a shop outside its opening hours
    ["private", "dropped: private house", "Dropped by the access rule: the meeting was set in a private house of another household, or in a shop outside its opening hours"],
    ["not_run", "invitee not run", "The invitee is not in this run (agent sample): not a protocol failure"],
    ["unexplained", "unexplained", "Removed without a trace event or a repair call that explains it (for example a partner id that is not an agent)"],
  ];
  const ALL_ARCS_UP_TO = 15;                  // with more rows, only the selected row's arcs are drawn by default

  let api = null;
  let cache = { run: null };
  const ui = { allArcs: null };               // null = default for the run size

  const T = window.Terms;
  const $ = (id) => document.getElementById(id);
  const hh = (h) => `${String(h).padStart(2, "0")}:00`;
  const k1 = (n) => (n == null ? "–" : n >= 1000 ? `${(n / 1000).toFixed(1)}k` : String(n));
  const secs = (s) => (s == null ? "–" : s < 0.05 ? "0 s" : s < 10 ? `${s.toFixed(1)} s` : `${Math.round(s)} s`);
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  const svgEl = (tag) => document.createElementNS("http://www.w3.org/2000/svg", tag);
  const plural = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

  // ---- index: one pass over the trace ----------------------------------------------------------------------
  function slotsByHour(sched) {
    const at = {};
    for (const s of sched?.slots || []) if (s && !(s.hour in at)) at[s.hour] = s;   // first slot wins, as in app.js
    return at;
  }

  function index() {
    const S = api.S, D = S.data;
    if (cache.run === D.run.name) return cache;
    const trace = D.trace || [];
    const agentBy = new Map(D.world.agents.map((a) => [a.id, a]));
    const raw = D.plans_raw || {}, fin = D.schedules || {};
    const coordinated = (D.metrics?.factors?.mode || "") === "coordinated";

    // rows in planning order (seq of plan_called); agents skipped or without a call keep their seq too
    const rows = new Map();
    const row = (aid) => rows.get(aid) || rows.set(aid, {
      aid, order: 0, inN: null, plan: null, repair: null, before: null, after: null,
      replies: { committed: [], declined: [] }, aborted: [], outside: [], closed: [], sent: [], received: [], skipped: false,
      tStart: null, tEnd: null,
    }).get(aid);
    let tPrev = null, runStart = null;
    const invites = [];
    const invByKey = new Map();               // "from|to|hour" -> [invite, ...] (a plan can repeat an hour: duplicates each get an outcome)
    const pending = (k) => (invByKey.get(k) || []).find((i) => i.outcome === "unresolved");
    const key = (from, to, h) => `${from}|${to}|${h}`;
    let order = 0;
    for (const e of trace) {
      const d = e.detail || {};
      if (e.phase === "run" && (e.kind === "started" || e.kind === "resumed")) { runStart = runStart ?? e.t; tPrev = tPrev ?? e.t; }
      if (e.phase === "shared" && e.kind === "event_described") tPrev = e.t;
      if (!e.agent) continue;
      if (e.kind === "plan_called") {
        const r = row(e.agent);
        r.order = ++order; r.inN = d.invitations ?? 0; r.plan = { ...d, tokens: e.tokens }; r.tStart = tPrev;
      } else if (e.kind === "agent_skipped") {
        const r = row(e.agent);
        if (!r.order) r.order = ++order;
        r.skipped = true; r.tEnd = e.t; tPrev = e.t;
      } else if (e.kind === "violations_before") {
        row(e.agent).before = d;
      } else if (e.kind === "repair_called") {
        row(e.agent).repair = { ...d, tokens: e.tokens };
      } else if (e.kind === "violations_after") {
        const r = row(e.agent); r.after = d; r.tEnd = e.t; tPrev = e.t;
      } else if (e.kind === "invitation_sent") {
        const inv = { from: e.agent, to: d.to, hour: e.hour, location: d.location, outcome: "unresolved", seq: e.seq, was_at: null };
        invites.push(inv);
        const k = key(inv.from, inv.to, inv.hour);
        (invByKey.get(k) || invByKey.set(k, []).get(k)).push(inv);
        row(e.agent).sent.push(inv);
      } else if (e.kind === "meeting_committed" || e.kind === "meeting_declined") {
        // logged on the invitee's side; the inviter is detail.with
        const inv = pending(key(d.with, e.agent, e.hour));
        const outcome = e.kind === "meeting_committed" ? "committed" : "declined";
        if (inv) { inv.outcome = outcome; inv.was_at = d.was_at ?? null; }
        else invites.push({ from: d.with, to: e.agent, hour: e.hour, location: d.location, outcome, seq: e.seq, was_at: d.was_at ?? null, orphan: true });
        row(e.agent).replies[outcome].push({ with: d.with, hour: e.hour, location: d.location, was_at: d.was_at ?? null });
      } else if (e.kind === "meeting_aborted_mismatch") {
        row(e.agent).aborted.push({ with: d.with, hour: e.hour, location: d.location });
      } else if (e.kind === "meeting_dropped_outside_parish") {
        // logged on the inviter's side after repair; no invitation is sent for it
        row(e.agent).outside.push({ with: d.with, hour: e.hour });
      } else if (e.kind === "meeting_dropped_private_house") {
        // the same for the access rule; only in runs with access = private
        row(e.agent).closed.push({ with: d.with, hour: e.hour, location: d.location });
      } else if (e.kind === "invitation_to_agent_not_run") {
        // logged on the inviter's side; the invitee is detail.to
        const inv = pending(key(e.agent, d.to, e.hour));
        if (inv) inv.outcome = "not_run";
        else invites.push({ from: e.agent, to: d.to, hour: e.hour, location: d.location, outcome: "not_run", seq: e.seq, orphan: true });
      }
    }
    for (const inv of invites) {
      if (rows.has(inv.to)) rows.get(inv.to).received.push(inv);
      if (inv.outcome === "unresolved") console.warn("protocol: invitation without an outcome in the trace", inv);
    }
    // agents in the schedules that never appear in the trace (no trace, or a partial one): after the others, by id
    for (const aid of Object.keys(fin).sort(api.byId)) if (!rows.has(aid)) row(aid).order = ++order;
    const ordered = [...rows.values()].sort((a, b) => a.order - b.order);
    ordered.forEach((r, i) => { r.pos = i; r.secs = r.tStart != null && r.tEnd != null ? Math.max(0, r.tEnd - r.tStart) : null; });

    // fate of every meeting in the raw plans, (agent, hour, partner)
    const reasons = new Map();                // key(agent, partner, hour) -> {fate, ...}
    for (const r of ordered) {
      for (const a of r.aborted) reasons.set(key(r.aid, a.with, a.hour), { fate: "aborted", with: a.with });
      for (const o of r.outside) reasons.set(key(r.aid, o.with, o.hour), { fate: "outside", with: o.with });
      for (const x of r.closed) reasons.set(key(r.aid, x.with, x.hour), { fate: "private", with: x.with, location: x.location });
      for (const dcl of r.replies.declined) reasons.set(key(dcl.with, r.aid, dcl.hour), { fate: "declined", by: r.aid, was_at: dcl.was_at });
    }
    for (const inv of invites) if (inv.outcome === "not_run") reasons.set(key(inv.from, inv.to, inv.hour), { fate: "not_run", to: inv.to });
    const repaired = new Set(ordered.filter((r) => r.repair && r.repair.parsed !== false).map((r) => r.aid));
    const fates = Object.fromEntries(FATE.map(([f]) => [f, 0]));
    const diff = new Map();                   // aid -> [{hour, raw, fin, changes[]}]
    let added = 0;
    for (const r of ordered) {
      const A = slotsByHour(raw[r.aid]), B = slotsByHour(fin[r.aid]);
      const hours = [];
      for (const h of HOURS) {
        const a = A[h], b = B[h], changes = [];
        const ma = new Set((a?.meets || []).filter((x) => x !== r.aid)), mb = new Set((b?.meets || []).filter((x) => x !== r.aid));
        if (raw[r.aid] && a && b && a.location !== b.location) changes.push({ kind: "moved", from: a.location, to: b.location, repaired: repaired.has(r.aid) });
        for (const p of ma) {
          if (mb.has(p)) { fates.kept++; continue; }
          const why = reasons.get(key(r.aid, p, h));
          const fate = why ? why.fate : repaired.has(r.aid) ? "repair" : "unexplained";
          fates[fate]++;
          const c = { kind: fate, with: p };
          if (fate === "aborted") c.partnerAt = slotsByHour(fin[p])[h]?.location ?? null;
          if (fate === "declined") c.was_at = why.was_at;
          if (fate === "private") c.location = why.location;
          changes.push(c);
        }
        for (const p of mb) if (!ma.has(p) && raw[r.aid]) { added++; changes.push({ kind: "added", with: p }); }
        hours.push({ hour: h, raw: a, fin: b, changes });
      }
      diff.set(r.aid, hours);
    }
    const declared = Object.values(fates).reduce((x, y) => x + y, 0);

    // independent mode (or no trace): declared meetings straight from the schedules, mutual or not
    const declaredArcs = [];
    if (!coordinated) {
      for (const r of ordered) {
        const B = slotsByHour(fin[r.aid]);
        for (const h of HOURS) for (const p of B[h]?.meets || []) {
          if (p === r.aid) continue;
          const sb = slotsByHour(fin[p])[h];
          const mutual = !!sb && sb.location === B[h].location && (sb.meets || []).includes(r.aid);
          const outcome = !fin[p] ? "not_run" : mutual ? "mutual" : "declared";
          declaredArcs.push({ from: r.aid, to: p, hour: h, location: B[h].location, outcome });
        }
      }
    }

    cache = {
      run: D.run.name, hasTrace: trace.length > 0, coordinated, housesClosed: T.factorsOf(D.metrics?.factors).access === "private", ordered, rowBy: rows, invites, declaredArcs,
      fates, declared, added, diff, agentBy,
      notRunIds: [...new Set([...invites, ...declaredArcs].filter((i) => i.outcome === "not_run").map((i) => i.to))].sort(api.byId),
      planSecs: d3.sum(ordered, (r) => r.secs || 0),
    };
    return cache;
  }

  // ---- funnel -----------------------------------------------------------------------------------------------
  function renderFunnel(C) {
    const D = api.S.data, m = D.metrics || {}, box = $("pr-funnel");
    box.replaceChildren();
    const f = m.factors || {};
    const sel = m.run?.agents_selected;
    const nRun = C.ordered.length, nWorld = D.world.agents.length;
    const ids = Array.isArray(sel) && sel.length <= 8 ? ` (${sel.join(", ")})` : "";
    const sample = nRun < nWorld
      ? ` · ${nRun} of ${nWorld} agents run${ids}: ${C.coordinated ? "invitations to the others cannot be answered" : "meetings with the others cannot happen"}`
      : ` · all ${nWorld} agents run`;
    box.append(el("p", "hint pr-context", `${f.mode || "?"} mode${sample}`));

    const mm = m.meetings || {};
    if (!C.coordinated) {
      const p = el("div", "pr-line");
      p.append(stat("Declared in the schedules", C.declared), el("span", "pr-sep", "→"),
        stat("Mutual", mm.meetings_mutual ?? 0, mm.meeting_mutual_rate != null ? `rate ${mm.meeting_mutual_rate}` : null));
      box.append(p, el("p", "hint", "Independent mode: agents plan alone, nobody checks or answers a meeting. Arcs below are the declarations as written; dotted means the other side did not list it."));
      return;
    }

    // 1. fate of every meeting written in the raw plans: a stacked bar that adds up exactly
    const head = el("div", "pr-line");
    head.append(el("span", "pr-label", `Meetings written in the raw plans: ${C.declared}`));
    if (C.added) head.append(el("span", "hint", ` · +${C.added} added by the repair call`));
    box.append(head);
    const bar = el("div", "pr-bar");
    bar.setAttribute("role", "img");
    bar.setAttribute("aria-label", FATE.filter(([k]) => C.fates[k]).map(([k, lab]) => `${lab} ${C.fates[k]}`).join(", "));
    const legend = el("div", "pr-legend");
    for (const [k, lab, long] of FATE) {
      const n = C.fates[k];
      if (!n && (k === "unexplained" || (k === "private" && !C.housesClosed))) continue;   // a zero says something only where the rule applied
      if (n) {
        const seg = el("span", `pr-seg f-${k}`);
        seg.style.flexGrow = n;
        seg.title = `${long}: ${n}`;
        if (n / Math.max(1, C.declared) > 0.06) seg.textContent = n;
        bar.append(seg);
      }
      const item = el("span", `pr-key${n ? "" : " zero"}`);
      item.title = long;
      item.append(el("span", `sw f-${k}`), document.createTextNode(`${lab} ${n}`));
      legend.append(item);
    }
    if (!C.declared) bar.append(el("span", "pr-seg empty", "no meeting in any raw plan"));
    box.append(bar, legend);

    // 2. invitations and the final result
    const by = d3.rollup(C.invites, (v) => v.length, (i) => i.outcome);
    const line = el("div", "pr-line");
    line.append(stat("Invitations sent", C.invites.length));
    const parts = ["committed", "declined", "not_run", "unresolved"].filter((o) => by.get(o) || o !== "unresolved")
      .map((o) => `${OUTCOME[o].mark} ${OUTCOME[o].label} ${by.get(o) || 0}`);
    line.append(el("span", "hint", parts.join(" · ")), el("span", "pr-sep", "→"),
      stat("Mutual in the final schedules", mm.meetings_mutual ?? "–", mm.meetings_distinct != null ? `${plural(mm.meetings_distinct, "pair")}` : null),
      el("span", "pr-sep", "→"), stat("Dialogues", (D.dialogues || []).length));
    box.append(line);
    const rep = m.protocol?.repeat_meetings_without_new_conversation;
    if (rep) box.append(el("p", "hint", `${plural(rep, "repeat meeting")} of a pair that already talked: no second dialogue.`));
  }
  function stat(label, n, sub) {
    const s = el("span", "pr-stat");
    s.append(el("span", "pr-label", label), el("strong", null, String(n)));
    if (sub) s.append(el("span", "hint", ` (${sub})`));
    return s;
  }

  // ---- ladder -----------------------------------------------------------------------------------------------
  function renderLadder(C) {
    const S = api.S, table = $("pr-table");
    table.replaceChildren();
    const coord = C.coordinated;
    const cols = [
      ["#", "Planning order: each agent sees the invitations of the agents above it"],
      ["Agent", null],
      ["In", "Invitations received before planning"],
      ["Plan", "Tokens of the planning call"],
      ["Before", "Errors in the plan, before repair"],
      ["Repair", "Tokens of the repair call; – when no repair was needed"],
      ["After", "Errors left after repair"],
      ["Replies", "Answers to the invitations received: ✓ committed, ✗ declined; ≠ meetings with an agent who had already planned elsewhere (aborted); ⌂ meetings set outside the parish, dropped; ⊘ meetings dropped because the place was closed to one of the two"],
      ["Out", "Invitations sent to agents planning later"],
      ["Time", "Wall-clock time of this agent's planning step (plan call, checks, repair)"],
    ];
    const thead = table.createTHead().insertRow();
    const g = el("th", "pr-gutter-head");
    g.setAttribute("aria-hidden", "true");
    thead.append(g);
    for (const [c, t] of cols) { const th = el("th", null, c); if (t) th.title = t; thead.append(th); }

    const tb = table.createTBody();
    for (const r of C.ordered) {
      const tr = tb.insertRow();
      tr.dataset.aid = r.aid;
      if (r.aid === S.selected) tr.className = "selected";
      tr.append(el("td", "pr-gutter"));
      tr.append(el("td", "num", String(r.order)));
      const a = C.agentBy.get(r.aid);
      const nameCell = el("td", "pr-agent");
      const btn = el("button", "linklike", r.aid);
      btn.title = a ? `${a.name || ""}${a.occupation ? ` · ${a.occupation}` : ""}` : r.aid;
      btn.onclick = () => select(r.aid);
      nameCell.append(btn);
      if (r.skipped) nameCell.append(el("span", "pr-warn", " skipped"));
      tr.append(nameCell);
      tr.append(cell(coord ? r.inN ?? "–" : "–", coord && r.inN ? "" : "muted"));
      tr.append(tokCell(r.plan));
      tr.append(violCell(r.before));
      const rc = tokCell(r.repair);
      if (r.repair && r.repair.parsed === false) { rc.classList.add("pr-warn"); rc.title = "Repair output could not be parsed: the schedule was kept as it was. " + rc.title; }
      tr.append(rc);
      tr.append(violCell(r.after));
      const rp = el("td", "pr-replies");
      if (coord) {
        const bits = [];
        if (r.replies.committed.length) bits.push(`✓${r.replies.committed.length}`);
        if (r.replies.declined.length) bits.push(`✗${r.replies.declined.length}`);
        if (r.aborted.length) bits.push(`≠${r.aborted.length}`);
        if (r.outside.length) bits.push(`⌂${r.outside.length}`);
        if (r.closed.length) bits.push(`⊘${r.closed.length}`);
        rp.textContent = bits.join(" ") || (r.inN ? "" : "–");
        rp.title = [
          ...r.replies.committed.map((x) => `✓ ${x.with} at ${hh(x.hour)}, ${T.place(x.location)}`),
          ...r.replies.declined.map((x) => `✗ ${x.with} at ${hh(x.hour)}: invited to ${T.place(x.location)}, was at ${x.was_at ? T.place(x.was_at) : "no slot"}`),
          ...r.aborted.map((x) => `≠ ${x.with} at ${hh(x.hour)}, ${T.place(x.location)}: ${x.with} had already planned and was not there`),
          ...r.outside.map((x) => `⌂ ${x.with} at ${hh(x.hour)}: set outside the parish, dropped`),
          ...r.closed.map((x) => `⊘ ${x.with} at ${hh(x.hour)}, ${T.place(x.location)}: closed to one of the two, dropped`),
        ].join("\n");
        if (!bits.length) rp.classList.add("muted");
      } else { rp.textContent = "–"; rp.classList.add("muted"); }
      tr.append(rp);
      const out = el("td", "num");
      if (coord) {
        out.textContent = r.sent.length || "–";
        out.title = r.sent.map((i) => `${OUTCOME[i.outcome].mark} ${i.to} at ${hh(i.hour)}, ${T.place(i.location)}: ${OUTCOME[i.outcome].label}`).join("\n");
        if (!r.sent.length) out.classList.add("muted");
      } else { out.textContent = "–"; out.classList.add("muted"); }
      tr.append(out);
      tr.append(cell(secs(r.secs), "num"));
      tr.onclick = (ev) => { if (ev.target.tagName !== "BUTTON") select(r.aid); };
    }

    // a destination row for invitations to agents outside the run
    if (C.notRunIds.length) {
      const tr = tb.insertRow();
      tr.className = "pr-notrun-row";
      tr.dataset.aid = "__notrun";
      tr.append(el("td", "pr-gutter"));
      const td = el("td", null, `Not in this run: ${C.notRunIds.join(", ")}`);
      td.colSpan = cols.length;
      td.title = OUTCOME.not_run.text;
      tr.append(td);
    }

    // totals
    const tf = table.createTFoot().insertRow();
    tf.append(el("td"), el("td"), el("th", null, "Total"));
    const sum = (f) => d3.sum(C.ordered, f);
    tf.append(cell(coord ? sum((r) => r.inN || 0) : "–", "num"),
      cell(k1(sum((r) => r.plan?.tokens || 0)), "num"),
      cell(sum((r) => r.before?.n || 0), "num"),
      cell(k1(sum((r) => r.repair?.tokens || 0)), "num"),
      cell(sum((r) => r.after?.n || 0), "num"),
      cell(""), cell(coord ? C.invites.length : "–", "num"), cell(secs(C.planSecs), "num"));
    const pt = api.S.data.metrics?.run?.seconds_by_phase_this_process?.plan;
    if (pt != null) tf.lastChild.title = `Plan phase in metrics.json: ${pt} s`;

    requestAnimationFrame(() => drawArcs(C));
  }
  function cell(v, cls) { const td = el("td", cls || "num", String(v)); return td; }
  function tokCell(call) {
    const td = el("td", "num", call ? k1(call.tokens) : "–");
    if (!call) td.classList.add("muted");
    else td.title = `prompt ${call.prompt_tokens ?? "?"} · output ${call.output_tokens ?? "?"} · cached ${call.cached_tokens ?? 0}`;
    return td;
  }
  function violCell(v) {
    const td = el("td", "num", v ? String(v.n) : "–");
    if (!v) td.classList.add("muted");
    else {
      if (v.n) td.classList.add("pr-hot");
      const kinds = Object.entries(v.kinds || {}).map(([k, n]) => `${T.errorKind(k)} ×${n}`).join("\n");
      td.title = kinds || "none";
    }
    return td;
  }

  // arcs: one per invitation (coordinated) or per declaration (independent), always drawn in the gutter column
  function drawArcs(C) {
    const S = api.S, table = $("pr-table"), svg = $("pr-arcs"), wrap = $("pr-ladder");
    svg.replaceChildren();
    const tb = table.tBodies[0];
    if (!tb || !tb.rows.length) return;
    const gutter = tb.rows[0].cells[0];
    const wrapBox = wrap.getBoundingClientRect();
    const gBox = gutter.getBoundingClientRect();
    const rowY = new Map();
    for (const tr of tb.rows) {
      const b = tr.getBoundingClientRect();
      rowY.set(tr.dataset.aid, b.top - wrapBox.top + wrap.scrollTop + b.height / 2);
    }
    const right = gBox.right - wrapBox.left + wrap.scrollLeft - 3;
    const width = gBox.width - 6;
    svg.setAttribute("width", wrap.scrollWidth);
    svg.setAttribute("height", wrap.scrollHeight);
    svg.style.width = `${wrap.scrollWidth}px`;
    svg.style.height = `${wrap.scrollHeight}px`;

    const showAll = ui.allArcs ?? C.ordered.length <= ALL_ARCS_UP_TO;
    const arcs = C.coordinated ? C.invites : C.declaredArcs;
    const span = d3.max(arcs, (i) => Math.abs((C.rowBy.get(i.to)?.pos ?? C.ordered.length) - (C.rowBy.get(i.from)?.pos ?? 0))) || 1;
    const sel = S.selected;
    let drawn = 0;
    // draw the selected agent's arcs last so they sit on top
    const sorted = [...arcs].sort((a, b) => (+(a.from === sel || a.to === sel)) - (+(b.from === sel || b.to === sel)));
    for (const i of sorted) {
      const mine = sel && (i.from === sel || i.to === sel);
      if (!showAll && !mine) continue;
      const y0 = rowY.get(i.from);
      const y1 = rowY.get(C.rowBy.has(i.to) ? i.to : "__notrun");
      if (y0 == null || y1 == null) continue;
      const steps = Math.abs((C.rowBy.get(i.to)?.pos ?? C.ordered.length) - (C.rowBy.get(i.from)?.pos ?? 0));
      const bulge = 8 + (width - 12) * Math.sqrt(steps / span);
      const x = right, xc = right - bulge;
      const o = i.outcome;
      const p = svgEl("path");
      p.setAttribute("d", `M${x},${y0} C${xc},${y0} ${xc},${y1} ${x - 1},${y1}`);
      p.setAttribute("class", `pr-arc a-${o}${sel && !mine ? " faded" : ""}${mine ? " mine" : ""}`);
      const t = svgEl("title");
      const what = C.coordinated || o === "not_run" ? `${OUTCOME[o]?.label || o}` : (o === "mutual" ? "mutual" : "declared, the other side did not list it");
      t.textContent = `${i.from} → ${i.to} at ${hh(i.hour)}, ${T.place(i.location)}: ${what}`;
      p.append(t);
      svg.append(p);
      // end marks: a dot for committed or mutual, a cross for declined, an open circle for not run
      const m = svgEl("g");
      m.setAttribute("class", `pr-end a-${o}${sel && !mine ? " faded" : ""}`);
      m.setAttribute("transform", `translate(${x - 1},${y1})`);
      if (o === "declined") { const c = svgEl("path"); c.setAttribute("d", "M-3,-3L3,3M-3,3L3,-3"); m.append(c); }
      else { const c = svgEl("circle"); c.setAttribute("r", o === "not_run" || o === "declared" ? 2.6 : 2.2); m.append(c); }
      svg.append(m);
      drawn++;
    }
    const note = $("pr-arc-note");
    note.textContent = !arcs.length ? (C.coordinated ? "No invitation in this run." : "No meeting declared in this run.")
      : showAll ? "" : sel ? (drawn ? "" : `${sel} sent and received no invitation.`) : "Select a row to see its invitations.";
  }

  // ---- detail: one agent ------------------------------------------------------------------------------------
  function locClass(loc) {
    const { CHURCH, OUTSIDE } = api;
    if (!loc) return "loc-none";
    if (loc === CHURCH) return "loc-church";
    if (loc === OUTSIDE) return "loc-outside";
    return `use-${api.useOf(loc)}`;
  }
  function strip(hours, which, label) {
    const wrap = el("div", "pr-strip");
    wrap.append(el("span", "pr-strip-label", label));
    const svg = svgEl("svg");
    svg.setAttribute("viewBox", `0 0 ${HOURS.length * 10} 14`);
    svg.setAttribute("preserveAspectRatio", "none");
    svg.setAttribute("class", "pr-strip-svg");
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", `${label}: ${hours.map((h) => `${hh(h.hour)} ${h[which]?.location ? T.place(h[which].location) : "none"}`).join(", ")}`);
    hours.forEach((h, i) => {
      const s = h[which];
      const r = svgEl("rect");
      r.setAttribute("x", i * 10 + 0.5); r.setAttribute("y", 1); r.setAttribute("width", 9); r.setAttribute("height", 12);
      r.setAttribute("class", `cellr ${locClass(s?.location)}${h.changes.length ? " changed" : ""}`);
      const t = svgEl("title");
      t.textContent = `${hh(h.hour)} · ${s?.location ? T.place(s.location) : "no slot"}${s?.meets?.length ? ` · meets ${s.meets.join(", ")}` : ""}`;
      r.append(t);
      svg.append(r);
      if (s?.meets?.length) {
        const c = svgEl("circle");
        c.setAttribute("cx", i * 10 + 5); c.setAttribute("cy", 7); c.setAttribute("r", 2);
        c.setAttribute("class", "meetdot");
        svg.append(c);
      }
    });
    wrap.append(svg);
    return wrap;
  }
  function changeText(c) {
    switch (c.kind) {
      case "kept": return null;
      case "repair": return [`meeting with ${c.with}`, "removed by repair"];
      case "declined": return [`meeting with ${c.with}`, `declined by ${c.with}${c.was_at ? `, who was at ${T.place(c.was_at)}` : ""}`];
      case "aborted": return [`meeting with ${c.with}`, `aborted: ${c.with} had already planned${c.partnerAt ? ` and was at ${T.place(c.partnerAt)}` : ""}`];
      case "outside": return [`meeting with ${c.with}`, "dropped: set outside the parish, where no meeting can be held"];
      case "private": return [`meeting with ${c.with}`, `dropped by the access rule: ${T.place(c.location)} was closed to one of the two`];
      case "not_run": return [`meeting with ${c.with}`, `invitee not run (${c.with} is not in this run)`];
      case "unexplained": return [`meeting with ${c.with}`, "removed, no trace event explains it"];
      case "added": return [`meeting with ${c.with}`, "added by repair"];
      case "moved": return [`moved from ${T.place(c.from)} to ${T.place(c.to)}`, c.repaired ? "changed by repair" : "changed"];
      default: return [c.kind, ""];
    }
  }

  function renderDetail(C) {
    const S = api.S, box = $("pr-detail");
    box.replaceChildren();
    const aid = S.selected && C.rowBy.has(S.selected) ? S.selected : null;
    if (!aid) {
      box.append(el("div", "side-label", "Agent"),
        el("p", "muted", "Click a row to see how that agent's raw plan became its final schedule."));
      if (C.coordinated) renderOrderPlot(C, box);
      return;
    }
    const r = C.rowBy.get(aid), a = C.agentBy.get(aid);
    box.append(el("div", "side-label", `Agent · planned ${ordinal(r.order)} of ${C.ordered.length}`));
    const h = el("h3", null, `${aid}${a?.name ? ` · ${a.name}` : ""}`);
    box.append(h);
    if (a?.occupation) box.append(el("p", "muted", a.occupation));

    // raw plan vs final schedule
    const hours = C.diff.get(aid) || [];
    const hasRaw = !!S.data.plans_raw?.[aid];
    box.append(el("div", "side-label pr-sub", "Raw plan → final schedule"));
    if (!hasRaw) box.append(el("p", "hint", "No raw plan in this run (plans_raw.json is missing)."));
    else {
      box.append(strip(hours, "raw", "Raw"), strip(hours, "fin", "Final"), stripAxis());
      const list = el("ul", "pr-changes");
      for (const x of hours) for (const c of x.changes) {
        const t = changeText(c);
        if (!t) continue;
        const li = el("li", `ch-${c.kind}`);
        li.append(el("span", "mono", hh(x.hour)), document.createTextNode(` ${t[0]}: `), el("span", "pr-why", t[1]));
        list.append(li);
      }
      if (!list.children.length) list.append(el("li", "muted", "No change: the final schedule is the raw plan."));
      box.append(list);
      // the model sometimes writes two slots for one hour; like the map, this view reads the first one
      const dup = (sched) => {
        const n = d3.rollups(sched?.slots || [], (v) => v.length, (x) => x.hour).filter(([, c]) => c > 1).map(([h]) => hh(h));
        return n;
      };
      const dups = [...new Set([...dup(S.data.plans_raw?.[aid]), ...dup(S.data.schedules?.[aid])])];
      if (dups.length) box.append(el("p", "hint", `This plan has more than one slot at ${dups.join(", ")}: only the first is shown here and on the map, but each slot's invitations are listed below.`));
    }

    // violations and calls
    box.append(el("div", "side-label pr-sub", "Checks and calls"));
    const kinds = (v) => Object.entries(v?.kinds || {}).map(([k, n]) => `${T.errorKind(k)} ×${n}`).join(", ") || "none";
    const dl = el("dl", "pr-dl");
    const row = (k, v) => dl.append(el("dt", null, k), el("dd", null, v));
    row("Before repair", r.before ? `${r.before.n}: ${kinds(r.before)}` : "–");
    row("After repair", r.after ? `${r.after.n}: ${kinds(r.after)}` : "–");
    row("Plan call", callText(r.plan));
    row("Repair call", r.repair ? `${callText(r.repair)}${r.repair.parsed === false ? " · output not parsed, schedule unchanged" : ""}` : "not needed");
    if (r.secs != null) row("Time", secs(r.secs));
    box.append(dl);
    if (r.after?.repaired && r.repair && r.after.n === 0 && r.before?.n) {
      const removed = hours.flatMap((x) => x.changes).filter((c) => c.kind === "repair").length;
      if (removed) box.append(el("p", "hint", `The repair cleared ${plural(r.before.n, "error")} by removing ${plural(removed, "meeting")}, not by moving them.`));
    }

    // invitations both ways
    if (C.coordinated) {
      box.append(el("div", "side-label pr-sub", "Invitations"));
      const ul = el("ul", "pr-invites");
      const item = (i, dir) => {
        const li = el("li", OUTCOME[i.outcome].cls);
        const other = dir === "in" ? i.from : i.to;
        li.append(el("span", "pr-mark", OUTCOME[i.outcome].mark), document.createTextNode(` ${dir === "in" ? "from" : "to"} `));
        const b = el("button", "linklike", other);
        b.title = C.rowBy.has(other) ? `Select ${other}` : `${other} is not in this run`;
        b.disabled = !C.rowBy.has(other);
        b.onclick = () => select(other);
        li.append(b, document.createTextNode(` · ${hh(i.hour)} · ${T.place(i.location)} · ${OUTCOME[i.outcome].label}`));
        if (i.outcome === "declined" && i.was_at) li.append(document.createTextNode(` (was at ${T.place(i.was_at)})`));
        const go = el("button", "linklike pr-go", "map");
        go.title = `Show ${hh(i.hour)} on the map with ${aid} selected`;
        go.onclick = () => { api.setSelected(aid, false); api.setHour(i.hour, false); api.setView("map"); };
        li.append(document.createTextNode(" "), go);
        ul.append(li);
      };
      r.received.forEach((i) => item(i, "in"));
      r.sent.forEach((i) => item(i, "out"));
      if (!ul.children.length) ul.append(el("li", "muted", r.order === 1 ? "None. The first agent to plan cannot receive invitations." : "None sent or received."));
      box.append(ul);
    }
  }
  const callText = (c) => (c ? `${c.tokens ?? "?"} tokens (prompt ${c.prompt_tokens ?? "?"}, cached ${c.cached_tokens ?? 0}, output ${c.output_tokens ?? "?"})${c.attempt > 1 ? `, attempt ${c.attempt}` : ""}` : "–");
  const ordinal = (n) => `${n}${n % 100 >= 11 && n % 100 <= 13 ? "th" : ({ 1: "st", 2: "nd", 3: "rd" })[n % 10] || "th"}`;
  function stripAxis() {
    const d = el("div", "pr-strip pr-axis");
    d.append(el("span", "pr-strip-label", ""));
    const s = el("div", "pr-axis-ticks");
    for (const h of [6, 9, 12, 15, 18, 21]) { const t = el("span", null, String(h)); t.style.left = `${((h - 6 + 0.5) / 16) * 100}%`; s.append(t); }
    d.append(s);
    return d;
  }

  // planning position vs violations: is a later agent more constrained?
  function renderOrderPlot(C, box) {
    const det = el("details", "pr-order");
    det.open = C.ordered.length >= 10;
    det.append(el("summary", "side-label", "Planning order and errors"));
    det.append(el("p", "hint", "Invitations only go down the list, so later agents receive more. Each dot is an agent: across is the planning position, up is errors before repair, size is invitations received."));
    const W = 260, H = 130, m = { l: 26, r: 8, t: 8, b: 22 };
    const svg = d3.select(det).append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("class", "pr-order-svg")
      .attr("role", "img").attr("aria-label", "Planning position against errors before repair");
    const n = C.ordered.length;
    const x = d3.scaleLinear().domain([1, Math.max(2, n)]).range([m.l, W - m.r]);
    const y = d3.scaleLinear().domain([0, Math.max(1, d3.max(C.ordered, (r) => r.before?.n || 0))]).nice().range([H - m.b, m.t]);
    const rr = d3.scaleSqrt().domain([0, Math.max(1, d3.max(C.ordered, (r) => r.inN || 0))]).range([2, 7]);
    svg.append("g").attr("class", "axis").attr("transform", `translate(0,${H - m.b})`).call(d3.axisBottom(x).ticks(Math.min(n, 6)).tickFormat(d3.format("d")).tickSizeOuter(0));
    svg.append("g").attr("class", "axis").attr("transform", `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4).tickFormat(d3.format("d")).tickSizeOuter(0));
    svg.append("g").selectAll("circle").data(C.ordered.filter((r) => r.before)).join("circle")
      .attr("class", "pr-dot").attr("cx", (r) => x(r.order)).attr("cy", (r) => y(r.before.n)).attr("r", (r) => rr(r.inN || 0))
      .on("click", (ev, r) => select(r.aid))
      .append("title").text((r) => `${r.aid}: position ${r.order}, ${plural(r.before.n, "error")}, ${r.inN || 0} invitations received`);
    if (n < 10) det.append(el("p", "hint", `Only ${n} agents: too few to read a trend. Meant for full-parish runs.`));
    box.append(det);
  }

  // ---- render -----------------------------------------------------------------------------------------------
  function select(aid) {
    const S = api.S;
    api.setSelected(S.selected === aid ? null : aid, false);
    api.writeHash();
    render();
    api.redrawMapSide();
  }

  function render() {
    const S = api.S;
    if (!S.data) return;
    const C = index();
    const empty = $("pr-empty"), body = $("pr-body");
    if (!C.hasTrace) {
      body.hidden = true; empty.hidden = false;
      const mm = S.data.metrics?.meetings || {};
      empty.replaceChildren(
        el("p", null, "No event log for this run: it predates trace.jsonl (added on 2026-11-05)."),
        el("p", "hint", `From the schedules: ${mm.meetings_declared ?? "?"} meetings declared, ${mm.meetings_mutual ?? "?"} mutual. Pick a run from 2026-11-09 or later to see how they were negotiated.`));
      return;
    }
    body.hidden = false; empty.hidden = true;
    const all = $("pr-all");
    all.checked = ui.allArcs ?? C.ordered.length <= ALL_ARCS_UP_TO;
    $("pr-all-text").textContent = C.coordinated ? "Show all invitations" : "Show all declarations";
    $("pr-legend-coord").hidden = !C.coordinated;
    $("pr-legend-indep").hidden = C.coordinated;
    renderFunnel(C);
    renderLadder(C);
    renderDetail(C);
    const tr = S.selected && $("pr-table").querySelector(`tr[data-aid="${CSS.escape(S.selected)}"]`);
    if (tr && cache.scrolledTo !== S.selected) { tr.scrollIntoView({ block: "nearest" }); cache.scrolledTo = S.selected; }
  }

  function init(a) {
    api = a;
    $("pr-all").onchange = (e) => { ui.allArcs = e.target.checked; drawArcs(index()); };
    new ResizeObserver(() => { if (api.S.view === "protocol" && cache.run) drawArcs(index()); }).observe($("pr-ladder"));
  }
  function reset() { cache = { run: null }; ui.allArcs = null; }

  window.ProtocolView = { init, render, reset };
})();
