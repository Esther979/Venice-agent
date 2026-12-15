/* Dialogue panel (viz/PLAN.md, step 3).
   Shows what agents said, which facts were stored in memory, and where a fact turns up again later.
   It does not judge truth: verdicts come from B's verify.py and are added on day 5.
   Field names follow dialogues.json as run_day.py writes it; older runs without the fact filter still render. */
(() => {
  "use strict";

  const MEMORY_LINES = 8;                         // run_day.py keeps lines[:8] in memory and in the fact check
  const MULTI = new Set(["kind"]);                // constraints.MULTI_FIELDS (event kind): "mass+procession"
  const TOKEN = /\b(BLD-\d+|PARISH_CHURCH|OUTSIDE_PARISH|EV\d+)\b/g;

  let api = null;                                 // set by app.js through DialogueView.init
  let cache = { run: null };                      // indexes for the loaded run
  const ui = { agent: "", place: "", thisHour: false, notSaid: false };

  const T = window.Terms;
  const $ = (id) => document.getElementById(id);
  const hh = (h) => `${String(h).padStart(2, "0")}:00`;
  const keyOf = (d) => `${d.a}|${d.b}|${d.hour}`;
  const choices = (v) => (v == null || v === "unknown" ? new Set() : new Set(String(v).split("+")));

  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  /* "EV1 start_hour=8" -> {about, field, value}: first space, then first "=". Values may contain "+" or spaces. */
  function parseFact(s) {
    const sp = s.indexOf(" "), eq = s.indexOf("=", sp + 1);
    if (sp < 0 || eq < 0) return { about: s, field: "", value: "", raw: s };
    return { about: s.slice(0, sp), field: s.slice(sp + 1, eq), value: s.slice(eq + 1), raw: s };
  }

  function index() {
    const S = api.S, D = S.data;
    if (cache.run === D.run.name) return cache;
    const dialogues = [...(D.dialogues || [])].sort((x, y) => x.hour - y.hour || api.byId(x.a, y.a) || api.byId(x.b, y.b));
    const byKey = new Map(dialogues.map((d) => [keyOf(d), d]));
    const factIndex = new Map();                  // fact string -> [dialogue]
    for (const d of dialogues) for (const f of d.facts_in_memory || []) {
      (factIndex.get(f) || factIndex.set(f, []).get(f)).push(d);
    }
    const checked = dialogues.some((d) => "facts_in_memory" in d);
    const places = [...new Set(dialogues.map((d) => d.location))].sort();
    const people = [...new Set(dialogues.flatMap((d) => [d.a, d.b]))].sort(api.byId);
    cache = { run: D.run.name, dialogues, byKey, factIndex, checked, places, people };
    return cache;
  }

  // ---- left: list ------------------------------------------------------------------------------------------
  function renderFilters(C) {
    const S = api.S;
    const fill = (sel, values, label, current) => {
      sel.replaceChildren(el("option", null, label));
      sel.firstChild.value = "";
      for (const v of values) {
        const o = el("option", null, v.text);
        o.value = v.value;
        sel.append(o);
      }
      sel.value = values.some((v) => v.value === current) ? current : "";
    };
    fill($("dlg-agent"), C.people.map((a) => ({ value: a, text: `${a} · ${S.prep.agentBy.get(a)?.name || ""}` })), "All agents", ui.agent);
    fill($("dlg-place"), C.places.map((p) => ({ value: p, text: T.capital(T.place(p)) })), "All places", ui.place);
    $("dlg-hour").checked = ui.thisHour;
    $("dlg-notsaid").checked = ui.notSaid;
    $("dlg-notsaid").disabled = !C.checked;
  }

  function filtered(C) {
    const S = api.S;
    return C.dialogues.filter((d) =>
      (!ui.agent || d.a === ui.agent || d.b === ui.agent)
      && (!ui.place || d.location === ui.place)
      && (!ui.thisHour || d.hour === S.hour)
      && (!ui.notSaid || (d.facts_not_said || []).length));
  }

  function renderList(C) {
    const S = api.S, ul = $("dlg-rows");
    const rows = filtered(C);
    $("dlg-count").textContent = `${rows.length} of ${C.dialogues.length}`;
    ul.replaceChildren();
    if (!C.dialogues.length) {
      const off = S.data.metrics?.factors?.dialogue === "off";
      ul.append(el("li", "dlg-empty", off ? "This run has dialogue off: agents meet but do not talk."
        : "No meeting in this run led to a dialogue."));
      return;
    }
    if (!rows.length) { ul.append(el("li", "dlg-empty", "No dialogue matches these filters.")); return; }
    for (const d of rows) {
      const li = el("li", "dlg-row");
      const k = keyOf(d);
      if (k === S.dialogue) li.classList.add("current");
      if (d.hour === S.hour) li.classList.add("now");
      const btn = el("button");
      btn.type = "button";
      btn.title = `${d.a} ${S.prep.agentBy.get(d.a)?.name || ""} and ${d.b} ${S.prep.agentBy.get(d.b)?.name || ""}`;
      const top = el("span", "dlg-row-top");
      top.append(el("span", "mono", hh(d.hour)), el("span", "dlg-pair", `${d.a} ↔ ${d.b}`));
      if ((d.facts_not_said || []).length) top.append(el("span", "flag", `${d.facts_not_said.length} not said`));
      const kept = d.facts_in_memory ? `${d.facts_in_memory.length} facts stored` : `${(d.mentions || []).length} listed`;
      btn.append(top, el("span", "dlg-row-meta", `${T.capital(T.place(d.location))} · ${d.lines.length} lines · ${kept}`));
      btn.onclick = () => open(k, { jumpHour: true });
      li.append(btn);
      ul.append(li);
    }
  }

  // ---- middle: transcript ------------------------------------------------------------------------------------
  const nameOf = (id) => (api.S.prep.parcelBy.has(id) ? id : T.place(id));   // parcels keep their number in running text
  function tagFor(id) {
    const t = el("button", "id-tag", nameOf(id));
    t.type = "button";
    t.dataset.id = id;
    t.onmouseenter = (e) => showTip(e, id);
    t.onmousemove = (e) => showTip(e, id);
    t.onmouseleave = hideTip;
    t.onfocus = (e) => showTip(e, id);
    t.onblur = hideTip;
    t.onclick = () => { api.S.focus = id; api.S.fact = null; render(); };
    if (api.S.focus === id) t.classList.add("focused");
    return t;
  }

  function withTags(text) {
    const frag = document.createDocumentFragment();
    let last = 0;
    for (const m of text.matchAll(TOKEN)) {
      if (m.index > last) frag.append(text.slice(last, m.index));
      frag.append(tagFor(m[0]));
      last = m.index + m[0].length;
    }
    if (last < text.length) frag.append(text.slice(last));
    return frag;
  }

  function speakerLabel(aid, full) {
    const a = api.S.prep.agentBy.get(aid);
    return full && a ? [aid, a.name, a.occupation || a.tenure].filter(Boolean).join(" · ") : aid;
  }

  function renderTranscript(C) {
    const S = api.S, box = $("dlg-transcript");
    box.replaceChildren();
    const d = C.byKey.get(S.dialogue);
    if (!d) {
      box.append(el("p", "dlg-empty", C.dialogues.length ? "Choose a dialogue on the left." : ""));
      return;
    }
    const head = el("div", "dlg-head");
    head.append(el("div", "dlg-title", `${hh(d.hour)} · ${T.capital(T.placeFull(d.location))}`));
    const meta = el("div", "muted");
    meta.append(`${d.a} ↔ ${d.b} · ${d.lines.length} lines. `);
    if (S.dialogueFrom != null && S.dialogueFrom !== d.hour) {
      meta.append(`You came from their meeting at ${hh(S.dialogueFrom)}; a pair talks only at its first meeting of the day.`);
    }
    head.append(meta);
    box.append(head);

    const seen = new Set();
    d.lines.forEach((ln, i) => {
      const side = ln.speaker === d.a ? "left" : "right";
      const row = el("div", `bubble-row ${side}${i >= MEMORY_LINES ? " beyond" : ""}`);
      if (i === MEMORY_LINES) box.append(el("div", "beyond-note", `Lines after the ${MEMORY_LINES}th are not stored in memory and not checked for facts.`));
      const who = el("div", "bubble-who", speakerLabel(ln.speaker, !seen.has(ln.speaker)));
      seen.add(ln.speaker);
      const b = el("div", "bubble");
      b.append(withTags(String(ln.text || "")));
      row.append(who, b);
      box.append(row);
    });
  }

  // ---- right: facts ------------------------------------------------------------------------------------------
  function factButton(f, extraCls) {
    const S = api.S;
    const b = el("button", `fact${extraCls ? ` ${extraCls}` : ""}${S.fact === f ? " focused" : ""}`);
    b.type = "button";
    const p = parseFact(f);
    b.append(el("span", "fact-about", nameOf(p.about)), ` ${T.field(p.field)} = `, el("strong", null, T.value(p.value)));
    b.onclick = () => { S.focus = p.about; S.fact = f; render(); };
    return b;
  }

  function renderFacts(C) {
    const S = api.S, box = $("dlg-facts");
    box.replaceChildren();
    const d = C.byKey.get(S.dialogue);
    if (!d) return;
    const mentions = d.mentions || [];

    if ("facts_in_memory" in d) {
      const kept = d.facts_in_memory || [], notSaid = d.facts_not_said || [];
      const sec = el("section", "facts-group");
      sec.append(el("h3", null, `Stored in memory (${kept.length})`));
      sec.append(el("p", "hint", "Listed by the model, found in the transcript, written to both agents' memory."));
      const groups = d3.group(kept.map(parseFact), (f) => f.about, (f) => f.field);
      for (const [about, byField] of groups) {
        for (const [field, facts] of byField) {
          const g = el("div", "fact-line");
          for (const f of facts) g.append(factButton(f.raw));
          if (new Set(facts.map((f) => f.value)).size > 1) {
            const flag = el("span", "flag", "several values");
            flag.title = `${nameOf(about)}: ${T.field(field)} has more than one value here. They may be different activities, or the agents disagree.`;
            g.append(flag);
          }
          sec.append(g);
        }
      }
      if (!kept.length) sec.append(el("p", "muted", "None."));
      box.append(sec);

      const ns = el("section", "facts-group");
      ns.append(el("h3", null, `Listed but not said (${notSaid.length})`));
      ns.append(el("p", "hint", "The model listed these, but the transcript does not say them. Not stored."));
      for (const f of notSaid) ns.append(factButton(f, "not-said"));
      if (!notSaid.length) ns.append(el("p", "muted", "None."));
      box.append(ns);

      const dropped = Math.max(0, mentions.length - kept.length - notSaid.length);
      const ot = el("section", "facts-group");
      ot.append(el("h3", null, `Dropped by the fact filter (${dropped})`));
      ot.append(el("p", "hint", "Not a known object or field, or a value that normalises to unknown (for example a place description)."));
      box.append(ot);
    } else {
      const sec = el("section", "facts-group");
      sec.append(el("h3", null, "Not checked"));
      sec.append(el("p", "hint", "This run predates the fact filter: below is the model's own list, unnormalised and unchecked."));
      box.append(sec);
    }

    const raw = el("details", "raw");
    raw.append(el("summary", null, `Raw list from the model (${mentions.length})`));
    const ul = el("ul", "raw-list");
    for (const m of mentions) {
      const li = el("li");
      li.append(tagFor(String(m.about)), ` ${T.field(m.field)}: `, el("span", "mono", T.value(m.value)));
      ul.append(li);
    }
    raw.append(ul);
    if (!("facts_in_memory" in d)) raw.open = true;
    box.append(raw);

    renderObjectCard(C, d, box);
  }

  function describeObject(id) {
    const S = api.S, D = S.data;
    if (S.prep.parcelBy.has(id)) return { kind: "parcel", lines: [D.derived?.register_line?.[id] || id], label: api.useLabel(id) };
    if (id === api.CHURCH) return { kind: "church", lines: ["Parish church. Not a register record; on the map it sits at the centroid of the records near the church."] };
    if (id === api.OUTSIDE) return { kind: "outside", lines: ["Anywhere outside the parish. No position."] };
    const ev = D.shared_memory?.event;
    if (ev && ev.id === id) {
      const desc = D.shared_memory?.event_description;
      const lines = [`${ev.name} (${T.dateText(ev.date)})`];
      lines.push(desc
        ? `Common description (shared knowledge): ${T.place(desc.location)}, ${desc.start_hour}:00 to ${desc.end_hour}:00, ${String(desc.kind).replace(/\+/g, " and ")}.`
        : "No common description: with local knowledge each agent imagines the event.");
      return { kind: "event", lines };
    }
    return { kind: "unknown", lines: ["Not in this world: no parcel, event or place has this id."] };
  }

  function renderObjectCard(C, d, box) {
    const S = api.S, id = S.focus;
    const card = el("section", "object-card");
    if (!id) {
      card.append(el("p", "hint", "Click an id in the transcript, or a fact above, to see the register record and follow the fact."));
      box.append(card);
      return;
    }
    const o = describeObject(id);
    card.append(el("h3", null, `${T.capital(nameOf(id))}${o.label ? ` · ${o.label}` : ""}`));
    for (const line of o.lines) card.append(el("div", o.kind === "parcel" ? "register-line" : "card-text", line));

    const said = (d.mentions || []).filter((m) => String(m.about) === id);
    if (said.length) {
      card.append(el("div", "side-label", "Said about it in this dialogue (model's list)"));
      const ul = el("ul", "raw-list");
      for (const m of said) ul.append(el("li", null, `${T.field(m.field)}: ${T.value(m.value)}`));
      card.append(ul);
    }

    if (S.fact) card.append(renderFollow(C, d, parseFact(S.fact)));
    else if (C.checked) {
      const facts = [...C.factIndex.keys()].filter((f) => parseFact(f).about === id);
      if (facts.length) {
        card.append(el("div", "side-label", "Facts about it stored anywhere in this run"));
        const wrap = el("div", "fact-line");
        for (const f of facts) wrap.append(factButton(f));
        card.append(wrap);
      }
    }
    box.append(card);
  }

  function renderFollow(C, current, f) {
    const S = api.S;
    const wrap = el("div", "follow");
    wrap.append(el("h3", null, "Follow this fact"));
    wrap.append(el("div", "follow-fact mono", T.fact(f.raw)));
    if (!C.checked) {
      wrap.append(el("p", "hint", "Not available: this run predates the fact filter."));
      return wrap;
    }
    const ds = C.factIndex.get(f.raw) || [];
    wrap.append(el("div", "side-label", `Stored in ${ds.length} dialogue${ds.length === 1 ? "" : "s"}`));
    const ul = el("ul", "follow-list");
    for (const d of ds) {
      const li = el("li");
      const k = keyOf(d);
      const b = el("button", "linklike", `${hh(d.hour)} · ${d.a} ↔ ${d.b} · ${T.place(d.location)}`);
      b.type = "button";
      b.onclick = () => open(k, { jumpHour: true, keepFocus: true });
      li.append(b);
      if (k === keyOf(current)) li.append(el("span", "muted", " this dialogue"));
      else li.append(el("span", "muted", d.hour < current.hour ? " earlier" : d.hour > current.hour ? " later" : " same hour"));
      ul.append(li);
    }
    wrap.append(ul);
    const holders = [...new Set(ds.flatMap((d) => [d.a, d.b]))].sort(api.byId);
    if (holders.length) wrap.append(el("p", "muted", `Heard by: ${holders.join(", ")}`));

    const iv = S.data.interviews || {};
    const asked = Object.prototype.hasOwnProperty.call(iv.objects || {}, f.about);
    wrap.append(el("div", "side-label", "End-of-day interview"));
    if (!asked) {
      wrap.append(el("p", "hint", `${T.capital(nameOf(f.about))} was not asked about in the interview.`));
      return wrap;
    }
    const want = choices(f.value);
    const tbl = el("ul", "follow-list");
    let n = 0;
    for (const aid of Object.keys(iv.answers || {}).sort(api.byId)) {
      const v = iv.answers[aid]?.[f.about]?.[f.field];
      if (v == null) continue;
      const got = choices(v);
      const match = MULTI.has(f.field) ? [...want].every((c) => got.has(c)) && want.size > 0 : String(v) === f.value;
      if (match) n += 1;
      const li = el("li", match ? "match" : null);
      li.append(el("span", "mono", aid), ` ${T.value(v)}`);
      if (match) li.append(el("span", "flag ok", "same value"));
      tbl.append(li);
    }
    wrap.append(el("p", "muted", `${n} agent${n === 1 ? "" : "s"} gave this value${MULTI.has(f.field) ? " (or a set that contains it)" : ""}.`));
    wrap.append(tbl);
    return wrap;
  }

  // ---- tooltip -------------------------------------------------------------------------------------------------
  function showTip(e, id) {
    const tip = $("dlg-tip"), box = $("view-dialogue").getBoundingClientRect();
    const o = describeObject(id);
    tip.replaceChildren();
    if (o.kind !== "parcel") tip.append(el("div", "tip-id", T.capital(nameOf(id))));   // a register line already starts with the uid
    for (const line of o.lines) tip.append(el("div", o.kind === "parcel" ? "register-line" : null, line));
    tip.hidden = false;
    const r = e.target.getBoundingClientRect();
    const x = Math.min(r.left - box.left, box.width - tip.offsetWidth - 8);
    const below = r.bottom - box.top + 6;
    tip.style.left = `${Math.max(8, x)}px`;
    tip.style.top = `${below + tip.offsetHeight > box.height ? r.top - box.top - tip.offsetHeight - 6 : below}px`;
  }
  function hideTip() { $("dlg-tip").hidden = true; }

  // ---- public ----------------------------------------------------------------------------------------------
  function render() {
    if (!api || !api.S.data || api.S.view !== "dialogue") return;
    const C = index();
    if (api.S.dialogue && !C.byKey.has(api.S.dialogue)) api.S.dialogue = null;
    if (!api.S.dialogue) {
      const first = filtered(C)[0];
      if (first) api.S.dialogue = keyOf(first);
    }
    renderFilters(C);
    renderList(C);
    renderTranscript(C);
    renderFacts(C);
    hideTip();
    const cur = document.querySelector("#dlg-rows .current");
    if (cur) cur.scrollIntoView({ block: "nearest" });
    const follow = api.S.fact && document.querySelector("#dlg-facts .follow");
    if (follow) follow.scrollIntoView({ block: "nearest" });
  }

  /* Open one dialogue. jumpHour: move the time slider there and select its first speaker (the map follows). */
  function open(k, opts = {}) {
    const S = api.S, C = index();
    const d = C.byKey.get(k);
    if (!d) return;
    S.dialogue = k;
    if (!opts.keepFocus) { S.focus = null; S.fact = null; }
    if (opts.fromHour == null) S.dialogueFrom = null;
    else S.dialogueFrom = opts.fromHour;
    if (opts.jumpHour) { api.setSelected(d.a, false); api.setHour(d.hour, false); }
    if (S.view !== "dialogue") api.setView("dialogue");
    else { api.writeHash(); render(); }
  }

  /* The dialogue of a pair on this day (a pair talks once, at its first meeting). */
  function keyForPair(a, b) {
    const C = index();
    const d = C.dialogues.find((x) => (x.a === a && x.b === b) || (x.a === b && x.b === a));
    return d ? keyOf(d) : null;
  }

  function onShow() {
    if (api.S.selected && !ui.agent) ui.agent = api.S.selected;
  }

  function init(a) {
    api = a;
    $("dlg-agent").onchange = (e) => { ui.agent = e.target.value; api.S.dialogue = null; render(); };
    $("dlg-place").onchange = (e) => { ui.place = e.target.value; api.S.dialogue = null; render(); };
    $("dlg-hour").onchange = (e) => { ui.thisHour = e.target.checked; api.S.dialogue = null; render(); };
    $("dlg-notsaid").onchange = (e) => { ui.notSaid = e.target.checked; api.S.dialogue = null; render(); };
  }

  function reset() { cache = { run: null }; ui.agent = ""; ui.place = ""; }

  window.DialogueView = { init, render, open, keyForPair, onShow, reset };
})();
