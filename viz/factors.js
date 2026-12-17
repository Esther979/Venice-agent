/* Factors view: what changes when the rule of meeting changes. One dot is one run, the bar is the mean of the runs.
   Reads only index.json (export_viz.py copies the blocks of metrics.json there), so it does not depend on the open run.
   Compared are the runs of one model and one set of chosen agents, local, coordinated, with dialogue: only the partner
   rule and the access rule differ. This is a pilot: the page shows the runs and tests nothing.
   THE TITLES ARE CONCLUSIONS, WRITTEN BY HAND for the 13 runs of November and December 2026. After new runs, read them
   against the dots again; `holds` is a rough check on the means, and the console warns when one fails. */
(() => {
  "use strict";

  const T = window.Terms;
  const CONDITIONS = [                            // label in one or, on narrow charts, two lines
    { key: "0|open", label: ["No", "rule"] },
    { key: "2|open", label: ["Asked", "for 2"], asked: 2 },
    { key: "3|open", label: ["Asked", "for 3"], asked: 3 },
    { key: "0|private", label: ["Houses", "closed"] },
  ];
  const SEATS_PREDICTED = 0.5;                    // predictions.md, P13: only for closed houses

  let api = null;
  const $ = (id) => document.getElementById(id);
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  const sum = (rs, f) => d3.sum(rs, f), mean = (rs, f) => d3.mean(rs, f);
  const f2 = (x) => x.toFixed(2);

  // ---- values of a run ---------------------------------------------------------------------------------------
  const talks = (r) => r.conversations?.held;
  const talked = (r) => r.interview_consistency?.["agreement_event.talked"];
  const notTalked = (r) => r.interview_consistency?.["agreement_event.not_talked"];
  const carried = (r) => r.misinformation?.facts_with_hearer;
  const openPlaces = (r) => r.misinformation?.conversations_at_open_places;
  const topSeats = (r) => r.misinformation?.seats_top3_share;
  const reached = (rs) => sum(rs, (r) => r.agents_run - r.protocol.agents_below_min_partners);

  // ---- which runs ----------------------------------------------------------------------------------------------
  /* The runs to compare: {groups: [{...condition, runs}], runs} for the model and agent set that cover most conditions. */
  function selection() {
    const ok = api.S.index.filter((r) => {
      const f = T.factorsOf(r.factors);
      return !r.mock && Array.isArray(r.agents_selected) && r.misinformation && f.knowledge === "local" && f.mode === "coordinated" && f.dialogue === "on";
    });
    const sets = d3.groups(ok, (r) => [r.parish, r.model, r.agents_selected.join(",")].join("|")).map(([, runs]) => {
      const groups = CONDITIONS.map((c) => ({ ...c, runs: runs.filter((r) => { const f = T.factorsOf(r.factors); return `${f.partners}|${f.access}` === c.key; }) }))
        .filter((g) => g.runs.length);
      return { groups, runs: groups.flatMap((g) => g.runs) };
    });
    return sets.filter((s) => s.groups.length > 1).sort((a, b) => b.groups.length - a.groups.length || b.runs.length - a.runs.length)[0] || null;
  }
  const of = (s, key) => s.groups.find((g) => g.key === key)?.runs || [];

  /* The line next to the question: this page has no run menu. */
  function about() {
    const s = selection();
    if (!s) return "";
    const r = s.runs[0];
    // the home page counts every run, so say how these relate to it; not "all runs with 15 agents": there are more of those
    const all = api.S.index.filter((x) => !x.mock).length;
    return `${s.runs.length} of the ${all} runs: the same ${r.agents_run} of the ${r.agents_in_world} agents and the same settings, except for the meeting rule. Each agent knows only its own street. `
      + "One dot is one run, the bar is the mean. This is a pilot: results are shown, not tested.";
  }

  // ---- the five charts -----------------------------------------------------------------------------------------
  const CHARTS = [
    {
      title: "Asking for more partners brings more talk",
      text: "Conversations per run. Most agents still met fewer people than asked: the last line counts those who did.",
      series: [{ value: talks }], format: String,
      last: (g) => (g.asked ? `${reached(g.runs)} of ${sum(g.runs, (r) => r.agents_run)} did` : ""),
      holds: (s) => ["2|open", "3|open"].every((k) => mean(of(s, k), talks) > mean(of(s, "0|open"), talks) && reached(of(s, k)) < sum(of(s, k), (r) => r.agents_run) / 2),
    },
    {
      title: "Pairs that talked agree more",
      text: "Share of same answers about the feast.",
      series: [{ value: talked, name: "talked" }, { value: notTalked, name: "did not talk", hollow: true }], share: true, format: f2,
      holds: (s) => s.groups.every((g) => mean(g.runs, talked) > mean(g.runs, notTalked)),
    },
    {
      title: "More talk carries more facts, but few come back",
      // "had not been given": the count in metrics.json includes facts that this agent said itself (see story.js)
      text: "Facts about buildings that one of the two had not been given, per run. The last line counts true ones that this agent repeated in the interview.",
      series: [{ value: carried }], format: String,
      last: (g) => `${sum(g.runs, (r) => r.misinformation.true_facts_absorbed)} repeated`,
      holds: (s) => ["2|open", "3|open"].every((k) => mean(of(s, k), carried) > mean(of(s, "0|open"), carried))
        && sum(s.runs, (r) => r.misinformation.true_facts_absorbed) < sum(s.runs, carried) / 2,
    },
    {
      title: "Closing houses moves all talk to open places",
      text: "Share of conversations at a workplace or the church.",
      series: [{ value: openPlaces }], share: true, format: f2,
      holds: (s) => of(s, "0|private").length > 0 && of(s, "0|private").every((r) => openPlaces(r) === 1),
    },
    {
      title: "The talk does not gather around a few people",
      text: "Share of conversation seats held by the three who talk most. We predicted at least 0.5 when houses are closed.",
      series: [{ value: topSeats }], share: true, format: f2, predicted: { key: "0|private", value: SEATS_PREDICTED },
      holds: (s) => s.groups.every((g) => mean(g.runs, topSeats) < SEATS_PREDICTED),
    },
  ];

  /* Three ticks from zero: the smallest round step that covers the largest value twice over. */
  function ticksFor(max) {
    const step = [1, 2, 3, 5, 6, 10, 15, 20, 25, 30, 50, 75, 100, 250, 500, 1000].find((x) => 2 * x >= max) || max / 2;
    return [0, step, 2 * step];
  }

  function draw(box, c, s) {
    const W = Math.max(280, box.clientWidth || 440), LEFT = 34, TOP = 12, band = (W - LEFT - 4) / s.groups.length;
    const twoLines = band < 94, hasLast = !!c.last;
    const PLOT = 170, base = TOP + PLOT, H = base + 24 + (twoLines ? 16 : 0) + 16 + (hasLast ? 16 : 0) + 6;
    const ticks = c.share ? [0, 0.5, 1] : ticksFor(d3.max(s.runs, (r) => d3.max(c.series, (x) => x.value(r))) || 1);
    const y = d3.scaleLinear().domain([0, ticks.at(-1)]).range([base, TOP]);
    const svg = d3.create("svg").attr("width", W).attr("height", H).attr("viewBox", `0 0 ${W} ${H}`).attr("role", "img").attr("aria-label", describe(c, s));
    const text = (x, yy, str, cls, anchor = "middle") => svg.append("text").attr("x", x).attr("y", yy).attr("text-anchor", anchor).attr("class", cls).text(str);
    for (const t of ticks) {
      svg.append("line").attr("class", "fa-tick").attr("x1", LEFT).attr("x2", W - 4).attr("y1", y(t)).attr("y2", y(t));
      text(LEFT - 6, y(t) + 4, c.share ? t.toFixed(1) : t, "fa-sub", "end");
    }
    s.groups.forEach((g, i) => {
      const mid = LEFT + band * (i + 0.5);
      if (c.predicted?.key === g.key) {
        svg.append("line").attr("class", "fa-predicted").attr("x1", mid - band / 2).attr("x2", mid + band / 2).attr("y1", y(c.predicted.value)).attr("y2", y(c.predicted.value));
        text(mid - band / 2 - 4, y(c.predicted.value) - 5, "predicted", "fa-label", "end");
      }
      c.series.forEach((ser, k) => {
        const room = band / c.series.length, at = mid + (k - (c.series.length - 1) / 2) * Math.min(room, 40);
        const runs = g.runs.filter((r) => ser.value(r) != null), step = Math.min(13, (Math.min(room, 60) - 8) / Math.max(1, runs.length));
        if (!runs.length) return;
        const m = y(mean(runs, ser.value)), half = Math.min(20, room / 2 - 2);
        svg.append("line").attr("class", "fa-mean").attr("x1", at - half).attr("x2", at + half).attr("y1", m).attr("y2", m);
        runs.forEach((r, j) => {
          svg.append("circle").attr("class", ser.hollow ? "fa-dot hollow" : "fa-dot").attr("r", 5)
            .attr("cx", at + (j - (runs.length - 1) / 2) * step).attr("cy", y(ser.value(r)))
            .append("title").text(`${T.runName(r.name)}: ${c.format(ser.value(r))}${ser.name ? `, ${ser.name}` : ""}`);
        });
      });
      let line = base + 24;
      if (twoLines) { text(mid, line, g.label[0], "fa-label"); text(mid, line += 16, g.label[1], "fa-label"); } else text(mid, line, g.label.join(" "), "fa-label");
      text(mid, line += 16, `${g.runs.length} run${g.runs.length === 1 ? "" : "s"}`, "fa-sub");
      if (hasLast) text(mid, line + 16, c.last(g), "fa-label small");
    });
    box.replaceChildren(svg.node());
  }
  /* The same numbers in words, for readers who do not see the chart. */
  function describe(c, s) {
    return `${c.title}. ${s.groups.map((g) => `${g.label.join(" ")}: ${c.series.map((x) =>
      `${x.name ? `${x.name} ` : ""}mean ${f2(mean(g.runs, x.value))}, runs ${g.runs.map((r) => c.format(x.value(r))).join(", ")}`).join("; ")}${c.last?.(g) ? `; ${c.last(g)}` : ""}`).join(". ")}.`;
  }

  // ---- what no chart can show ----------------------------------------------------------------------------------
  function notes(s) {
    const box = el("div", "fa-notes");
    const told = s.runs.flatMap((r) => (r.retold || []).map((t) => ({ ...t, run: r.name }))), n = s.runs.length;
    box.append(el("h2", null, told.length === 1 ? "Only one fact was told again" : `${told.length || "No"} facts were told again`));
    const p = el("p", null, told.length ? `In these ${n} runs, ${told.length === 1 ? "one agent" : "some agents"} passed on something about a building that it had only heard. `
      : `In these ${n} runs, no agent passed on something about a building that it had only heard.`);
    if (told.length) {
      const t = told[0];
      p.append(`${t.from} told ${t.by} that ${window.Story.statement(t)}, and ${t.by} told ${t.to}. `);
      const a = el("a", null, "Follow this fact");
      a.href = `#${new URLSearchParams({ run: t.run, v: "heatmap", s: "retold" })}`;
      p.append(a);
    }
    box.append(p);
    const wrong = sum(s.runs, (r) => r.misinformation.false_facts_with_hearer), kept = sum(s.runs, (r) => r.misinformation.false_facts_absorbed);
    box.append(el("h2", null, wrong ? "False statements that reached someone new" : "No false-fact rate to show"),
      el("p", null, wrong ? `${wrong} false statement${wrong === 1 ? "" : "s"} reached an agent who had not been given the building; ${kept} came back in the interview.`
        : "No false statement reached an agent who had not been given the building, so there is nothing to divide by. This is not a rate of zero."));
    return box;
  }

  // ---- render ----------------------------------------------------------------------------------------------------
  let shown = null;                               // the selection on the page, for drawing again at another width
  function render() {
    if (!api || api.S.view !== "factors") return;
    const s = shown = selection(), grid = $("fa-grid");
    $("fa-empty").hidden = !!s;
    if (!s) { grid.replaceChildren(); return; }
    grid.replaceChildren(...CHARTS.map((c) => {
      let holds = false;
      try { holds = c.holds(s); } catch { /* a condition is missing */ }
      if (!holds) console.warn(`Factors page: the data no longer support "${c.title}". Check the text in factors.js.`);
      const card = el("section", "fa-card");
      card.append(el("h2", null, c.title), el("p", null, c.text));
      if (c.series.length > 1) {
        const key = el("p", "fa-key");
        for (const x of c.series) { const i = el("span"); i.append(el("i", x.hollow ? "hollow" : null), x.name); key.append(i); }
        card.append(key);
      }
      card.append(el("div", "fa-chart"));
      return card;
    }), notes(s));
    drawAll();
  }
  function drawAll() {
    if (!shown) return;
    document.querySelectorAll("#fa-grid .fa-chart").forEach((box, i) => draw(box, CHARTS[i], shown));
  }

  function init(a) {
    api = a;
    let width = 0;
    new ResizeObserver(() => {                     // only the width matters; drawing changes the height
      const w = $("fa-grid").clientWidth;
      if (api.S.view === "factors" && w && w !== width) { width = w; drawAll(); }
    }).observe($("fa-grid"));
  }

  window.FactorsView = { init, render, about };
})();
