/* Heatmap: above, the story strip (story.js) that follows one statement or one answer; below, the end-of-day interview,
   one row per agent, one column per question.
   Colours show which agents gave the same answer; agreement and coverage come from interviews.json (A's numbers).
   "Register says" is the group's truth table (data.derived.truth) or, for the event in shared mode, the common
   description; the marks on the answers are verify.py's (data.verdicts). This view never decides what is true itself.
   Where each answer came from (provenance: first_hand / heard / guess / imagined / unknown) is A's label in
   interviews.json, or the same label on B's verdict rows for runs exported before interviews.json carried it. */
(() => {
  "use strict";

  const FIELD_ORDER = ["use", "vacant", "location", "start_hour", "end_hour", "kind"];
  // whole words in the cells; the widths give each kind of question the room its words need (per cent of the row)
  const WORD = {
    bottega: "shop", house_and_bottega: "house+shop", PARISH_CHURCH: "church", OUTSIDE_PARISH: "outside",
  };
  const HEAD = { use: "use", vacant: "empty?", location: "where", start_hour: "starts", end_hour: "ends", kind: "what" };
  const WIDTH = { rowhead: 7, use: 6.3, vacant: 3.2, location: 4.9, start_hour: 3.9, end_hour: 3.9, kind: 8.2 };
  const VERDICT_MARK = { supported: "✓", contradicted: "✗", unverifiable: "?" };
  const VERDICT_WORDS = { supported: "matches the register", contradicted: "does not match", unverifiable: "cannot be checked" };
  const N_COLOURS = 6;                              // --cat-0 .. --cat-5 in style.css; rarer values share the last

  const T = window.Terms, Story = window.Story;
  let api = null;
  const ui = { order: "id", verdicts: true, heard: true, story: 0 };      // story: which one, when a run has several
  let cache = { run: null };

  const $ = (id) => document.getElementById(id);
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  const isUnknown = (v) => v == null || v === "" || v === "unknown";
  const word = (v) => WORD[v] || (/^[A-Z]{3}-\d+[a-z]?$/.test(v) ? number(v) : String(v));
  const number = (uid) => `No. ${+uid.replace(/^\D+/, "") || uid}`;      // BLD-0005 -> No. 5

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
    if (!prov.size) for (const [k, v] of verdict) if (v.provenance) prov.set(k, v.provenance);
    const shared = D.shared_memory?.event_description || null;
    const eventId = D.shared_memory?.event?.id;

    // who talked with whom (for grouping) and how many conversations each agent had
    const talked = new Map(agents.map((a) => [a, new Set()])), talks = new Map(agents.map((a) => [a, 0]));
    for (const d of D.dialogues || []) {
      talked.get(d.a)?.add(d.b);
      talked.get(d.b)?.add(d.a);
      for (const a of [d.a, d.b]) if (talks.has(a)) talks.set(a, talks.get(a) + 1);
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
    cache = { run: D.run.name, iv, agents, cols, verdict, evidence, shared, eventId, talked, talks, groupOf,
              hasVerdicts: verdict.size > 0, prov, hasProv: prov.size > 0 };
    return cache;
  }

  /* The row "Register says": {text, title} or null. */
  function answerKey(C, col) {
    if (col.kind === "event") {
      const v = C.shared && col.obj === C.eventId ? C.shared[col.field] : null;
      return v == null ? null : { text: word(String(v)), title: "From the description the model wrote for everybody. The register does not mention the feast." };
    }
    const t = api.S.data.derived?.truth?.[col.obj];
    if (t && col.field === "vacant") return t.vacant && { text: t.vacant, title: "From the register" };
    if (t?.use === "composite") {
      const original = api.S.prep.parcelBy.get(col.obj)?.function;
      return { text: T.components(t).join("+"), title: `Decided by our group on 15 December 2026. The register itself says “${original}”.` };
    }
    if (t) return t.use && { text: word(t.use), title: "From the register" };
    const e = C.evidence.get(col.key);               // an export without the truth table
    return e == null ? null : { text: word(String(e)), title: "From the register" };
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
    if (!C.agents.length) {
      $("hm-empty").hidden = false;
      table.replaceChildren();
      return;
    }
    $("hm-empty").hidden = true;
    const showV = ui.verdicts && C.hasVerdicts;
    const showH = ui.heard && C.hasProv;

    const thead = el("thead"), head = el("tr");
    const corner = el("th", "corner", "Agent");
    corner.scope = "col";
    head.append(corner);
    for (const c of C.cols) {
      const th = el("th", "q");
      th.scope = "col";
      th.append(el("span", null, c.kind === "event" ? "Feast" : number(c.obj)), el("br"), el("span", null, HEAD[c.field] || T.field(c.field)));
      th.title = c.kind === "event" ? T.eventName() : S.data.derived?.register_line?.[c.obj] || c.obj;
      head.append(th);
    }
    thead.append(head);

    const tbody = el("tbody");
    // the register row stays visible with the header
    const keyRow = el("tr", "key-row");
    const kh = el("th", "rowhead", "Register says");
    kh.scope = "row";
    keyRow.append(kh);
    for (const c of C.cols) {
      const k = answerKey(C, c);
      const td = el("td", "answer-key", k ? k.text : "–");
      td.title = k ? k.title : c.kind === "event" ? "The register does not mention the feast" : "Nothing to compare with";
      keyRow.append(td);
    }
    thead.append(keyRow);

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
      const n = C.talks.get(aid);
      if (api.S.data.dialogues?.length) th.append(el("span", "talk-count", ` · ${n} talk${n === 1 ? "" : "s"}`));
      tr.append(th);

      for (const c of C.cols) {
        const v = C.iv.answers[aid]?.[c.obj]?.[c.field];
        const td = el("td", "cell");
        const btn = el("button");
        btn.type = "button";
        const unknown = isUnknown(v);
        btn.className = unknown ? "ans unknown" : `ans cat-${c.colour.get(String(v))}`;
        btn.append(el("span", "ans-text", unknown ? "·" : word(String(v))));
        const vd = C.verdict.get(`${aid}|${c.obj}|${c.field}`);
        const claim = vd && !unknown && vd.verdict !== "no_claim" && vd.reason !== "no_assertion_unknown";
        if (showV && claim) {
          btn.classList.add(`v-${vd.verdict}`);
          btn.append(el("span", "vmark", VERDICT_MARK[vd.verdict] || ""));
        }
        const pv = C.prov.get(`${aid}|${c.obj}|${c.field}`);
        if (showH && pv === "heard" && !unknown) btn.classList.add("p-heard");
        btn.title = `${aid}, ${c.kind === "event" ? "feast" : c.obj}, ${HEAD[c.field] || T.field(c.field)}: ${unknown ? "does not know" : word(String(v))}`
          + `${pv === "heard" && !unknown ? ", heard in a conversation" : ""}${showV && claim ? `, ${VERDICT_WORDS[vd.verdict]}` : ""}`;
        btn.setAttribute("aria-label", btn.title);
        const ck = `${aid}|${c.obj}|${c.field}`;
        if (S.cell === ck) btn.classList.add("focused");
        if (S.cell === ck) btn.setAttribute("aria-pressed", "true");
        btn.onclick = () => {
          S.cell = ck;
          S.story = null;
          api.setSelected(aid, false);
          api.writeHash();
          render();
          api.redrawMapSide();
          $("hm-table").querySelector(".ans.focused")?.focus({ preventScroll: true });    // the table was drawn again
          if (stacked()) $("hm-story").scrollIntoView({ block: "nearest" });
        };
        td.append(btn);
        tr.append(td);
      }
      tbody.append(tr);
    }

    const tfoot = el("tfoot");
    for (const [label, prop, title] of [
      ["Same answer", "pairwise_agreement", "Share of pairs of agents with the same answer, among the agents who answered"],
      ["Answered", "coverage", "Share of agents who gave an answer"],
    ]) {
      const tr = el("tr");
      const th = el("th", "rowhead", label);
      th.title = title;
      tr.append(th);
      for (const c of C.cols) {
        const x = c.stats?.[prop];
        const td = el("td", "stat", x == null ? "–" : `${Math.round(x * 100)}%`);
        if (x != null) td.style.setProperty("--x", String(x));
        tr.append(td);
      }
      tfoot.append(tr);
    }
    const colgroup = el("colgroup"), total = WIDTH.rowhead + d3.sum(C.cols, (c) => WIDTH[c.field] || WIDTH.location);
    for (const w of [WIDTH.rowhead, ...C.cols.map((c) => WIDTH[c.field] || WIDTH.location)]) {
      const col = el("col");
      col.style.width = `${(w / total) * 100}%`;
      colgroup.append(col);
    }
    const left = $("hm-scroll").scrollLeft, top = $("hm-scroll").scrollTop;
    table.replaceChildren(colgroup, thead, tbody, tfoot);
    $("hm-scroll").scrollTo(left, top);               // a click draws the table again: stay where the reader was
    stick();
  }

  // the register row sticks right below the header, whose height depends on the font
  function stick() {
    const h = $("hm-table").tHead?.rows[0]?.offsetHeight;
    if (h) $("hm-table").style.setProperty("--head-h", `${h}px`);
  }
  const stacked = () => window.matchMedia("(max-width: 900px)").matches;

  // ---- the story strip ---------------------------------------------------------------------------------------------
  function renderStory(C) {
    const S = api.S;
    const [aid, obj, field] = (S.cell || "").split("|");
    if (S.cell && !(C.agents.includes(aid) && C.cols.some((c) => c.obj === obj && c.field === field))) S.cell = null;
    const mode = S.story === "retold" ? "retold" : S.story === "false" || !S.cell ? "false" : "answer";
    const stories = mode === "answer" ? [Story.answerStory(C, S.cell)] : mode === "retold" ? Story.retoldStories() : Story.falseStories();
    const at = Math.min(ui.story, Math.max(0, stories.length - 1)), story = stories[at];

    const buttons = $("hm-modes"), count = (n) => (Story.recorded() ? ` (${n})` : "");   // not recorded is not zero
    buttons.replaceChildren();
    for (const [m, label] of [["answer", "Selected answer"], ["false", `False statements${count(Story.falseCount())}`], ["retold", `Retold facts${count(Story.retoldCount())}`]]) {
      if (m === "answer" && !S.cell) continue;
      const b = el("button", null, label);
      b.type = "button";
      b.setAttribute("aria-pressed", String(m === mode));
      b.onclick = () => {
        S.story = m === "answer" ? null : m;
        ui.story = 0;
        api.writeHash();
        renderStory(C);
        $("hm-modes").querySelector("[aria-pressed=true]")?.focus({ preventScroll: true });
      };
      buttons.append(b);
    }
    $("hm-story-title").textContent = story ? story.title : Story.nothing(mode);
    $("hm-story-sub").textContent = story ? story.sub : "Click an answer below to see where it came from.";
    const next = $("hm-next");
    next.hidden = stories.length < 2;
    next.textContent = `Next (${at + 1} of ${stories.length})`;
    next.onclick = () => { ui.story = (at + 1) % stories.length; renderStory(C); };
    $("hm-steps").hidden = !story;
    $("hm-steps").replaceChildren(...(story?.steps || []).map((st) => {
      const li = el("li", `t-${st.tone}`);
      li.append(el("h3", null, st.head));
      if (st.sub) li.append(el("p", "st-sub", st.sub));
      const p = el("p", "st-text", st.text);
      if (st.dialogue) {
        const b = el("button", "linklike", "Open dialogue");
        b.type = "button";
        b.onclick = () => window.DialogueView?.open(st.dialogue, { jumpHour: true });
        p.append(st.text ? " " : "", b);
      }
      li.append(p);
      return li;
    }));
  }

  function renderControls(C) {
    $("hm-order").value = ui.order;
    $("hm-verdicts").checked = ui.verdicts && C.hasVerdicts;
    $("hm-verdicts").disabled = !C.hasVerdicts;
    $("hm-verdicts-label").title = C.hasVerdicts ? "" : "This export has no comparison with the register";
    $("hm-legend-verdicts").hidden = !(ui.verdicts && C.hasVerdicts);
    $("hm-heard").checked = ui.heard && C.hasProv;
    $("hm-heard").disabled = !C.hasProv;
    $("hm-heard-label").title = C.hasProv ? "" : "This early test did not record where answers came from";
    $("hm-legend-heard").hidden = !(ui.heard && C.hasProv);
    const f = api.S.data.metrics?.interview_consistency || {}, pct = (x) => `${Math.round(x * 100)}%`;
    $("hm-summary").textContent = f.agreement_talked != null && f.agreement_not_talked != null
      ? `Pairs that talked gave the same answer ${pct(f.agreement_talked)} of the time, other pairs ${pct(f.agreement_not_talked)}.`
      : f.agreement_all != null ? `Pairs of agents gave the same answer ${pct(f.agreement_all)} of the time.` : "";
  }

  function render() {
    if (!api || !api.S.data || api.S.view !== "heatmap") return;
    const C = index();
    renderControls(C);
    renderStory(C);                                  // first: it drops a selected cell this run does not have
    renderTable(C);
  }

  function init(a) {
    api = a;
    new ResizeObserver(() => { if (api.S.view === "heatmap") stick(); }).observe($("hm-table"));
    $("hm-order").onchange = (e) => { ui.order = e.target.value; render(); };
    $("hm-verdicts").onchange = (e) => { ui.verdicts = e.target.checked; render(); };
    $("hm-heard").onchange = (e) => { ui.heard = e.target.checked; render(); };
  }
  function reset() { cache = { run: null }; ui.story = 0; }

  window.HeatmapView = { init, render, reset };
})();
