/* Home page: the question, the five findings with their evidence, and how the statements were checked.
   Every number comes from findings.json (export_viz.py, from summarize.py). The titles are conclusions and are written
   by hand: each has a `holds` test on the numbers, and the console warns when new runs no longer support it. */
(() => {
  "use strict";

  let api = null, data = null, state = "idle";    // idle, loading, ready, failed
  const T = window.Terms;
  const $ = (id) => document.getElementById(id);
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  const f2 = (x) => (x == null ? "–" : x.toFixed(2));
  const pct = (x) => (x == null ? "–" : `${Math.round(x * 100)}%`);
  const times = (x) => (x == null ? "–" : `${x.toFixed(2)}×`);
  const signed = (x) => (x == null ? "–" : `${x < 0 ? "−" : "+"}${Math.abs(x).toFixed(2)}`);
  const runs = (n, what) => `${n} ${what ? `${what} ` : ""}run${n === 1 ? "" : "s"}`;
  const div = (a, b) => (a == null || !b ? null : a / b);
  const minus = (a, b) => (a == null || b == null ? null : a - b);

  // the runs shown as evidence
  const RUN = {
    shop: "San_Boldo_local-nocache_coordinated_dlg-on_min2_openai_20261211-114340",
    closed: "San_Boldo_local-nocache_coordinated_dlg-on_acc-private_openai_20261211-171846",
  };
  const link = (run, v, more) => `#${new URLSearchParams({ run, ...(v === "map" ? {} : { v }), ...more })}`;

  // ---- the findings --------------------------------------------------------------------------------------------
  const FINDINGS = [
    {
      title: "A shared memory makes every agent tell the same story",
      text: "With one common description, all agents agree about the feast. When each agent knows only its own street, they do not. Agreement is not proof: the model wrote that description.",
      scope: (d) => `Agreement about the feast, ${d.full.shared.agents} agents. ${runs(d.full.shared.n, "shared")}, ${runs(d.full.local.n, "local")}.`,
      go: () => ["See who answered what", "heatmap", api.defaultRun],
      holds: (d) => d.full.shared.agreement_event >= 0.99 && d.full.local.agreement_event < 0.9,
      figure: (d) => bars([["Shared memory", d.full.shared.agreement_event], ["Own street only", d.full.local.agreement_event, "second"]], f2),
    },
    {
      title: "Agents who talked agree more",
      text: "Pairs that had a conversation give the same answers about the feast more often than pairs that did not.",
      // pairs_event_talked counts compared answers, three per pair (what, when, where): the pairs are pairs_talked
      scope: (d) => `Own street only, ${d.full.local.agents} agents, ${d.full.local.pairs_talked} pairs that talked, ${runs(d.full.local.n)}.`,
      go: () => ["See it under other meeting rules", "factors", api.defaultRun],
      holds: (d) => d.full.local.agreement_event_talked > d.full.local.agreement_event_not_talked,
      figure: (d) => bars([["Talked", d.full.local.agreement_event_talked], ["Did not talk", d.full.local.agreement_event_not_talked, "second"]], f2),
    },
    {
      title: "Most errors began before anyone spoke",
      // Where each of the four began was read by hand in the plans and transcripts; the data only says that the speaker
      // should have known better. With another number of errors this text has to be written again.
      text: "We traced 4 false statements about buildings in conversations. Three were invented while an agent planned its day, one changed meaning when it was stored. We saw no other agent adopt them, but four cases are too few to say that errors do not spread.",
      scope: (d) => `${d.runs - d.runs_without_stored_facts} of ${d.runs} runs, all configurations. ${d.runs_without_stored_facts
        ? `The ${d.runs_without_stored_facts} earliest tests did not record what was stored${d.errors.untraced ? `: ${d.errors.untraced} more false statement${d.errors.untraced === 1 ? "" : "s"} there cannot be traced` : ""}.` : ""}`,
      go: () => ["Follow the shop that never existed", "heatmap", RUN.shop, { a: "A5" }],
      holds: (d) => d.errors.traced === 4,
      figure: () => steps([
        ["Register", "A house on two floors", "What agent A5 was given"],
        ["07:00", "Plans to check “the shop below the dwelling”", "Its own daily plan. No such shop is recorded.", true],
        ["09:00", "Tells a neighbour about the shop", "The invention is now in two memories", true],
        ["15:00", "Says it again to someone else", "Both neighbours already knew the house", true],
      ]),
    },
    {
      title: "Shared memory reads more, but recomputes less",
      text: "Every agent reads the whole register, so the total is higher. Most of it is served from the cache, so the part that is computed anew is smaller.",
      scope: (d) => `Tokens per agent and day compared with own street only. ${d.full.shared.agents} agents, ${runs(d.full.shared.n, "shared")}, ${runs(d.full.local.n, "local")}.`,
      go: () => ["See the cost", "cost", api.defaultRun],
      holds: (d) => tokens(d) > 1 && notCached(d) < 1,
      figure: (d) => {
        const f = bars([["All tokens", tokens(d)], ["Not cached", notCached(d)]], times, 2);
        f.append(el("p", "scope", "The line at 1.00× is the cost of own street only."));
        return f;
      },
    },
    {
      title: "Closing private houses moved the talk, not the amount",
      text: "When agents may not enter other people's homes, they talk about as often, but always at a workplace or the church.",
      scope: (d) => `Share of conversations at open places. Pilot with ${d.pilot.open.agents_run} of ${d.pilot.open.agents} agents, ${d.pilot.open.n} and ${d.pilot.private.n} runs.`,
      go: () => ["See the map with closed houses", "map", RUN.closed, { h: 14 }],
      holds: (d) => d.pilot.private.at_open_places === 1 && Math.abs(perRun(d.pilot.private) / perRun(d.pilot.open) - 1) < 0.2,
      figure: (d) => bars([["All places open", d.pilot.open.at_open_places, "second"], ["Houses closed", d.pilot.private.at_open_places]], pct),
    },
  ];
  const tokens = (d) => div(d.full.shared.tokens_per_agent_day, d.full.local.tokens_per_agent_day);
  const notCached = (d) => div(d.full.shared.uncached_tokens_per_agent_day, d.full.local.uncached_tokens_per_agent_day);
  const perRun = (g) => g.conversations_held / g.n;

  function bars(rows, format, max = 1) {
    const box = el("div");
    for (const [name, v, cls] of rows) {
      const row = el("div", "bar-row"), track = el("div", "bar-track"), fill = el("div", `bar-fill ${cls || ""}`);
      fill.style.width = `${Math.min(100, ((v || 0) / max) * 100)}%`;
      track.append(fill);
      if (max > 1) { const one = el("div", "bar-one"); one.style.left = `${100 / max}%`; track.append(one); }
      row.append(el("div", "bar-name", name), track, el("div", "bar-value", format(v)));
      box.append(row);
    }
    return box;
  }
  function steps(rows) {
    const ol = el("ol", "steps");
    for (const [when, what, note, wrong] of rows) {
      const li = el("li"), body = el("div");
      body.append(el("strong", wrong ? "wrong" : null, what), el("p", "scope", note));
      li.append(el("span", "when", when), body);
      ol.append(li);
    }
    return ol;
  }

  function renderFindings(d) {
    $("home-findings").replaceChildren(...FINDINGS.map((f) => {
      let holds = false;
      try { holds = f.holds(d); } catch { /* a group of runs is missing: reported below */ }
      if (!holds) console.warn(`Home page: the data no longer support "${f.title}". Check the text in home.js.`);
      const sec = el("section", "finding"), words = el("div"), figure = el("div");
      words.append(el("h3", null, f.title), el("p", null, f.text));
      try {
        words.append(el("p", "scope", f.scope(d)));
        figure.append(f.figure(d));
      } catch { words.append(el("p", "scope", "The runs for this finding are not in the exported data.")); }
      const [label, view, run, more] = f.go();
      if (view in T.QUESTIONS) {                  // no link to a page that does not exist
        const a = el("a", "go", label);
        a.href = link(run, view, more);
        words.append(a);
      }
      sec.append(words, figure);
      return sec;
    }));
  }

  // ---- how the statements were checked -----------------------------------------------------------------------------
  function renderChecks(d) {
    const box = $("home-checks");
    box.replaceChildren(el("h2", null, "How we checked what they said"),
      el("p", null, "Every statement about a building is compared with the 1740 register. Questions an agent could not answer are not counted."));
    const groups = [["Shared memory", d.full.shared], ["Own street only, with talk", d.full.local], ["Own street only, no talk", d.full.local_no_talk]].filter(([, g]) => g?.checks);
    for (const [name, g] of groups) {
      const c = g.checks, row = el("div", "check-row"), bar = el("div", "check-bar");
      bar.setAttribute("aria-hidden", "true");
      for (const [cls, n] of [["match", c.supported], ["open", c.unverifiable], ["wrong", c.contradicted]]) {
        if (!n) continue;
        const part = el("div", cls);
        part.style.flex = `${n} 0 0`;
        bar.append(part);
      }
      row.append(el("div", "check-name", name), bar,
        el("div", "check-count", `${c.supported} match · ${c.unverifiable} cannot be checked · ${c.contradicted} wrong`));
      box.append(row);
    }
    const a = d.audits, ns = groups.map(([, g]) => g.n);
    const said = [`${d.full.local.agents} agents; ${ns.slice(0, -1).join(", ")} and ${ns.at(-1)} runs.`];
    // what was compared: the stored value with the model's own words, not the answer with the register
    if (a.interviews) said.push(`By hand we checked that interview answers were stored as the agent gave them (${a.interviews.passed} of ${a.interviews.total}).`);
    if (a.identities_archived && a.identities_fixed) {
      said.push(`We also checked ${a.identities_archived.total} agent identities against the register: ${a.identities_archived.passed} were correct in the archived runs, below our limit of 19, and ${a.identities_fixed.passed} after the text was fixed.`);
    }
    box.append(el("p", "scope", said.join(" ")), predictions(d));
  }

  // ---- predictions, in plain words ---------------------------------------------------------------------------------
  // number -> [prediction, what we expected, how to show the measured value]; the original wording is in the tooltips
  const PLAIN = {
    P1: ["Without coordination, few planned meetings are mutual", "below 20%", (d) => pct(d.full.independent?.meeting_mutual_rate)],
    P2: ["One repair round removes most planning errors", "at most 30% left", (d) => pct(div(d.repair.after, d.repair.before))],
    P3: ["Agents who imagine the feast disagree about it", "below 0.50", (d) => f2(d.full.local_no_talk?.agreement_event)],
    P4: ["One shared description makes the feast consistent", "at least 0.90", (d) => f2(d.full.shared?.agreement_event)],
    P5: ["Buildings in the shared register are answered alike", "at least 0.95", (d) => f2(d.full.shared?.agreement_parcel)],
    P6: ["Pairs that talked agree more", "at least +0.15", (d) => signed(minus(d.full.local?.agreement_event_talked, d.full.local?.agreement_event_not_talked))],
    P7: ["Talking lets agents answer more questions", "at least +0.05", (d) => signed(minus(d.full.local?.coverage_parcel_use, d.full.local_no_talk?.coverage_parcel_use))],
    P7b: ["Talk carries facts to agents who did not know them (added later)", "1 per run, 80% correct", (d) => `${d.full.local.facts_with_hearer} facts, ${d.full.local.prov_heard_matches} of ${d.full.local.prov_heard}`],
    P8: ["Shared memory costs more in total", "at least 1.5×", (d) => times(tokens(d))],
    P9: ["The explicit cache serves most of the prompt", "at least 60%", () => "–"],
    P10: ["Cost grows with the size of the parish", "–", () => "–"],
    P11: ["More meetings carry facts further", "at least one retold fact", (d) => (d.pilot.partners_3.two_hop ? `${d.pilot.partners_3.two_hop} with 3 partners` : "none with 3 partners")],
    P12: ["More facts per talk are not more accurate", "20 facts per group", () => "too few facts"],
    P13: ["Closed houses concentrate talk on a few people", "top three at 0.50", (d) => f2(d.pilot.private.seats_top3)],
  };
  const RESULT = [
    [/^pilot: would hold/, "Would hold, pilot"], [/^pilot: would be refuted/, "Would be refuted, pilot"], [/^holds/, "Holds"],
    [/^refuted/, "Refuted"], [/^not applicable/, "Not applicable"], [/^not run/, "Not run"], [/^too few/, "Cannot say"],
  ];
  function predictions(d) {
    const det = el("details"), scroll = el("div", "pred-scroll"), table = el("table", "pred");
    det.append(el("summary", null, "All predictions and what we measured"));
    const head = table.createTHead().insertRow();
    for (const h of ["No.", "Prediction", "Expected", "Measured", "Result"]) { const th = el("th", null, h); th.scope = "col"; head.append(th); }
    const body = table.createTBody();
    for (const r of d.predictions) {
      const [words, expected, show] = PLAIN[r.P] || [r.prediction, r.criterion, () => r.measured];
      let measured = "–";
      if (!/^not run/.test(r.verdict)) try { measured = show(d); } catch { /* not in the data */ }
      const tr = body.insertRow(), no = el("th", null, r.P);
      no.scope = "row";
      tr.append(no);
      for (const [text, title] of [[words, `${r.prediction} (${r.config})`], [expected, r.criterion], [measured, r.measured],
        [RESULT.find(([re]) => re.test(r.verdict))?.[1] || r.verdict, r.verdict]]) {
        const td = el("td", null, text);
        if (title && title !== "–" && title !== text) td.title = title;
        tr.append(td);
      }
    }
    scroll.append(table);
    det.append(scroll);
    return det;
  }

  // ---- render --------------------------------------------------------------------------------------------------------
  async function render() {
    if (state !== "idle") return;                 // the page does not depend on the open run: draw it once
    state = "loading";
    try {
      data = await api.getJSON("data/findings.json");
      state = "ready";
    } catch (err) {
      state = "failed";
      $("home-findings").replaceChildren(el("p", "scope", "The findings are not in this export. Run export_viz.py from the repository root and reload."));
      document.querySelector(".home-checks").hidden = true;
      return;
    }
    renderFindings(data);
    renderChecks(data);
  }

  function init(a) {
    api = a;
    $("home-start").href = link(api.defaultRun, "map");
    $("home-down").onclick = () => {
      const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      $("findings").scrollIntoView({ behavior: still ? "auto" : "smooth" });
      $("findings-title").focus({ preventScroll: true });
    };
    // the drawing is optional: without the file the first screen is plain and says nothing about 1808
    const img = new Image();
    img.onload = () => { $("hero-blocks").hidden = false; $("hero-credit").hidden = false; };
    img.src = "assets/venice_blocks_1808.svg";
  }

  window.HomeView = { init, render };
})();
