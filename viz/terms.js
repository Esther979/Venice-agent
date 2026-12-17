/* Words shared by every view: the question each page answers, the plain-language name and grouping of the runs, and
   the readable form of the codes used in the data files (viz/PLAN.md lists the codes).
   Nothing here changes the data: the raw run name stays in the URL and in the tooltip of the run menu. */
(() => {
  "use strict";

  const CHURCH = "PARISH_CHURCH", OUTSIDE = "OUTSIDE_PARISH";
  let S = null;                                   // the state object of app.js, set by init

  // ---- pages -----------------------------------------------------------------------------------------------
  // Questions, not findings: the run can be changed on these pages, and another run may not show the same thing.
  const QUESTIONS = {
    map: "Where is everyone, hour by hour?",
    dialogue: "What do agents tell each other?",
    protocol: "How do agents agree to meet?",
    heatmap: "Who knows what at the end of the day?",
    factors: "What changes when the rules of meeting change?",
    cost: "What does a simulated day cost?",
  };

  // ---- runs ------------------------------------------------------------------------------------------------
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const FIRST_TESTS_UP_TO = 5;                    // runs with this many agents or fewer were the first tests

  /* The factors of a run. Runs from before 2026-12-11 have neither min_partners nor access: they ran without a
     partner rule and with every house open. */
  function factorsOf(f) {
    return { knowledge: f?.knowledge, mode: f?.mode, dialogue: f?.dialogue, partners: f?.min_partners || 0, access: f?.access || "open" };
  }
  const stampOf = (name) => /_(\d{8}-\d{6})$/.exec(name)?.[1] || "";
  function dayOf(name) {
    const s = stampOf(name);
    return s ? `${+s.slice(6, 8)} ${MONTHS[+s.slice(4, 6) - 1]}` : "";
  }
  const modelFamily = (m) => (m || "").split("/").pop().split("-")[0];

  /* Menu groups with readable run names: [{title, runs: [{name, label}]}], newest first inside a group.
     Runs that would get the same name are numbered in the order they were made. */
  function runGroups(index) {
    const models = d3.rollups(index.filter((r) => !r.mock), (v) => v.length, (r) => r.model).sort((a, b) => b[1] - a[1]);
    const mainModel = models[0]?.[0];
    const manyParishes = new Set(index.map((r) => r.parish)).size > 1;
    const rows = index.map((r) => {
      const f = factorsOf(r.factors), full = r.agents_selected === "all", n = r.agents_run ?? "?";
      const rule = f.partners > 0 || f.access === "private";
      const head = [
        manyParishes ? r.parish : null, `${n} agents`, f.knowledge, f.mode === "independent" ? "no coordination" : null,
        f.dialogue && `dialogue ${f.dialogue}`, f.partners ? `asked for ${f.partners} partners` : null,
        f.access === "private" ? "private houses closed" : null, dayOf(r.name),
      ].filter(Boolean).join(" · ");
      const tail = r.model !== mainModel && !r.mock ? ` · ${modelFamily(r.model)}` : "";
      // sort key of the group: mock runs last, the whole parish first, then larger samples, the rule runs before the others
      const group = r.mock ? { order: [2, 0, 0], title: "Mock runs, numbers are meaningless" }
        : full ? { order: [0, -n, 0], title: `Full parish, ${n} agents` }
          : n <= FIRST_TESTS_UP_TO ? { order: [1, -n, 0], title: `First tests, ${n} agents` }
            : { order: [1, -n, rule ? 0 : 1], title: rule ? `${n} agents, with a meeting rule` : `${n} agents, no extra rule` };
      return { name: r.name, stamp: stampOf(r.name), head, tail, group };
    });
    for (const [, same] of d3.group(rows, (r) => r.head + r.tail)) {
      same.sort((a, b) => a.stamp.localeCompare(b.stamp) || a.name.localeCompare(b.name));
      same.forEach((r, i) => { r.label = `${r.head}${same.length > 1 ? `, run ${i + 1}` : ""}${r.tail}`; });
    }
    return d3.groups(rows, (r) => r.group.title)
      .map(([title, rs]) => ({ title, order: rs[0].group.order, runs: rs.sort((a, b) => b.stamp.localeCompare(a.stamp) || b.name.localeCompare(a.name)) }))
      .sort((a, b) => d3.ascending(a.order[0], b.order[0]) || d3.ascending(a.order[1], b.order[1]) || d3.ascending(a.order[2], b.order[2]));
  }
  let labels = { index: null, by: new Map() };
  function runName(name) {
    if (labels.index !== S.index) labels = { index: S.index, by: new Map(runGroups(S.index).flatMap((g) => g.runs.map((r) => [r.name, r.label]))) };
    return labels.by.get(name) || name;
  }

  /* What the agents of this run know and may do, in plain sentences built from the factors. */
  function aboutRun(factors) {
    const f = factorsOf(factors), out = [];
    if (f.knowledge === "local") out.push("Each agent knows only its own street.");
    if (f.knowledge === "shared") out.push("Every agent knows the whole register.");
    if (f.mode === "independent") out.push("Agents plan alone; nobody checks a meeting.");
    else if (f.dialogue === "on") out.push("They agree on meetings and talk when they meet.");
    else if (f.dialogue === "off") out.push("They meet but do not talk.");
    if (f.partners) out.push(`Each is asked to meet at least ${f.partners} others.`);
    if (f.access === "private") out.push("Nobody may enter another household's home.");
    return out.join(" ");
  }

  // ---- the register's own words ------------------------------------------------------------------------------
  /* English for the descriptions in the register (PP_Function) of San Boldo, for readers without Italian.
     a pepian: on the ground floor; soler: an upper floor; dominical: kept by the owner. Others stay without a gloss. */
  const GLOSS = {
    "bottegha vuota": "an empty shop", "casa": "a house", "casa a pepian": "a house on the ground floor",
    "casa a pepian e in soler": "a house on the ground floor and an upper floor", "casa a pepian vuota": "an empty house on the ground floor",
    "casa con orto": "a house with a garden", "casa di residenza del pievano": "the house of the parish priest",
    "casa dominical": "a house kept by its owner", "casa grande": "a large house", "casa grande in due soleri": "a large house on two floors",
    "casa in due soleri": "a house on two floors", "casa in più solari": "a house on several floors", "casa in soler": "a house on an upper floor",
    "casa vuota": "an empty house", "casa, e bottegha da tentor": "a house and a dyer's shop", "casetta": "a small house",
    "casetta a pepian": "a small house on the ground floor", "luoco a pepian serve per scuola di devozione": "a ground-floor room used by a religious confraternity",
    "magazen": "a warehouse", "magazen da legne": "a warehouse for wood", "magazen da salumi": "a warehouse for salted food",
    "magazen e mezadi": "a warehouse and mezzanine rooms", "magazeni da oglio": "warehouses for oil", "palazzo": "a palace",
    "palazzo dominical": "a palace kept by its owner", "palazzo soler di sopra": "the upper floor of a palace",
  };
  const gloss = (text) => GLOSS[String(text || "").trim().toLowerCase()] || null;
  /* The uses of a parcel that has two in the truth table ("composite"), in a fixed order. */
  const PART = [["warehouse", "store"], ["house", "house"], ["bottega", "shop"]];
  const components = (truth) => PART.filter(([k]) => truth.components.includes(k)).map(([, w]) => w);

  // ---- codes in the data -------------------------------------------------------------------------------------
  const VALUE = { bottega: "shop", house_and_bottega: "house with shop", [CHURCH]: "the parish church", [OUTSIDE]: "outside the parish" };
  const USE = { casa: "house", bottega: "shop", mixed: "house with shop", magazzino: "warehouse", other: "other", vacant: "vacant" };
  const ERROR_KIND = {
    meeting_not_mutual: "meeting the other agent does not have", unknown_location: "unknown place",
    meeting_outside_parish: "meeting outside the parish", too_many_partners: "too many partners",
  };
  const isParcel = (id) => !!S.prep?.parcelBy.has(id);
  const value = (v) => VALUE[v] || String(v);
  const field = (f) => String(f).replace(/_/g, " ");
  const errorKind = (k) => ERROR_KIND[k] || field(k);

  /* "Feast of Sant'Ubaldo (San Boldo), titular saint of the parish church" -> "Feast of Sant'Ubaldo" */
  function eventName() {
    const n = S.data?.shared_memory?.event?.name;
    return n ? n.split(/ \(|,/)[0] : "the event";
  }
  function dateText(iso) {
    const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || "");
    return m ? `${+m[3]} ${d3.timeFormat("%B")(new Date(2000, +m[2] - 1, 1))} ${m[1]}` : iso || "";
  }
  /* Display category of a parcel. The map has one category for a house with a workplace; where the register names a
     warehouse and no shop, say so. */
  function useLabel(uid) {
    const u = S.data?.derived?.parcel_use?.[uid] || "other";
    const mid = (S.prep?.parcelBy.get(uid)?.mid || "").split(",");
    if (u === "mixed" && mid.includes("MAGAZZINO") && !mid.includes("BOTTEGA")) return "house with warehouse";
    return USE[u] || u;
  }
  /* A place or thing without its code; parcels keep their number and say what they are. */
  function place(id) {
    if (id === CHURCH) return "the parish church";
    if (id === OUTSIDE) return "outside the parish";
    if (id === S.data?.shared_memory?.event?.id) return eventName();
    return isParcel(id) ? `${id} (${useLabel(id)})` : String(id);
  }
  /* The same with the street, for the first time a parcel is named in a block of text. */
  function placeFull(id) {
    const street = isParcel(id) && S.prep.parcelBy.get(id).place;
    return street ? `${id} (${useLabel(id)}, ${street})` : place(id);
  }
  const shortName = (id) => (isParcel(id) ? id : place(id));
  const capital = (s) => s.charAt(0).toUpperCase() + s.slice(1);

  /* "EV1 start_hour=8" -> "Feast of Sant'Ubaldo: start hour = 8" */
  function fact(s) {
    const m = /^(\S+) ([^=]+)=(.*)$/.exec(s);
    return m ? `${shortName(m[1])}: ${field(m[2])} = ${value(m[3])}` : s;
  }
  /* A line of an agent's memory without codes. Only the place at the start of the line gets an explanation, the first
     time (`seen`): the rest can be somebody's words, and nothing is added to those. An agent who lives in the parish and is outside it is not at home there. */
  function memoryLine(text, agentId, seen = new Set()) {
    const resident = !!S.prep?.agentBy.get(agentId)?.home_uid;
    return text
      .replace(/\[facts: ([^\]]*)\]/g, (_, list) => `[facts: ${list.split("; ").map(fact).join("; ")}]`)
      .replace(/^at OUTSIDE_PARISH/, resident ? "outside the parish" : "at home outside the parish")
      .replaceAll(OUTSIDE, "outside the parish").replaceAll(CHURCH, "the parish church")
      .replace(/\bEV\d+\b/g, (id) => place(id))
      .replace(/^(at |talked with \S+ at )([A-Z]{3}-\d+[a-z]?)\b/, (all, lead, id) => {
        if (!isParcel(id) || seen.has(id)) return all;
        seen.add(id);
        return lead + place(id);
      });
  }

  window.Terms = {
    QUESTIONS, init: (state) => { S = state; }, factorsOf, runGroups, runName, aboutRun,
    value, field, errorKind, eventName, dateText, useLabel, place, placeFull, capital, fact, memoryLine, gloss, components,
  };
})();
