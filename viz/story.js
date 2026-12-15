/* The story strip above the heatmap: where a false statement began, how far a heard fact travelled, or where one
   answer came from. Each builder returns {title, sub, steps}; heatmap.js draws them.
   The records are spread.py's (data.spread, added by export_viz.py) and the provenance labels of interviews.json.
   The wording says only what those hold: "was given" means the agent's own register lines, not what it could know. */
(() => {
  "use strict";

  const T = window.Terms;
  let S = null;                                   // the state object of app.js, set by init

  const hh = (h) => `${String(h).padStart(2, "0")}:00`;
  const list = (xs) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs.at(-1)}`);
  const isUnknown = (v) => v == null || v === "" || v === "unknown";
  const shared = () => S.data.metrics?.factors?.knowledge === "shared";
  const facts = () => S.data.spread || [];
  const agent = (aid) => S.prep.agentBy.get(aid) || {};
  const street = (uid) => S.prep.parcelBy.get(uid)?.place;
  const quote = (text, aid) => `“${T.memoryLine(text, aid)}”`;
  const sameFact = (a, b) => a.object === b.object && a.field === b.field && a.value === b.value;

  // ---- words ---------------------------------------------------------------------------------------------------
  const USE = {
    house: "a house", bottega: "a shop", house_and_bottega: "a house with a shop", warehouse: "a warehouse",
    school: "a school", other: "something else",
  };
  const claim = (field, v) => (field === "vacant" ? (v === "yes" ? "is empty" : "is not empty") : `is ${USE[v] || T.value(v)}`);
  const choices = (v) => String(v).split("+");
  function answerText(field, v) {
    if (field === "vacant") return v === "yes" ? "empty" : "not empty";
    if (field === "use") return (USE[v] || T.value(v)).replace(/^a /, "");
    if (field.endsWith("_hour")) return hh(v);
    return field === "kind" ? list(choices(v)) : T.place(v);
  }
  /* What the truth table holds for a parcel, in words. */
  function truthText(uid, field) {
    const t = S.data.derived?.truth?.[uid];
    if (!t) return null;
    if (field === "vacant") return t.vacant && claim("vacant", t.vacant);
    if (t.use === "composite") return `is ${list(T.components(t).map((w) => `a ${w}`))}`;
    return t.use && claim("use", t.use);
  }
  const decided = (uid) => S.data.derived?.truth?.[uid]?.status === "group_decision";

  /* How an agent is tied to a parcel; only the street is sure when it is neither its home nor its workplace. */
  function tie(aid, uid) {
    const a = agent(aid), home = a.home_uid === uid, work = (a.workplaces || []).includes(uid);
    if (home || work) return `${aid} ${home && work ? "lives and works" : home ? "lives" : "works"} there.`;
    const near = [a.home_uid && street(a.home_uid) === street(uid) ? "lives" : null,
      (a.workplaces || []).some((w) => street(w) === street(uid)) ? "works" : null].filter(Boolean);
    return near.length ? `${aid} ${near.join(" and ")} on this street.` : "";
  }

  const statement = (f) => `${f.object} ${claim(f.field, f.value)}`;

  // ---- steps ---------------------------------------------------------------------------------------------------
  function registerStep(uid, aid, given, field) {
    const p = S.prep.parcelBy.get(uid), gloss = T.gloss(p?.function);
    const line = p?.function ? `“${p.function}”${gloss ? `, ${gloss}` : ""}.` : "no use is recorded.";
    const empty = field === "vacant" ? ((p?.props || []).includes("VUOTA") ? " It is marked as empty." : " It is not marked as empty.") : "";
    return {
      head: "The register", tone: "start",
      sub: shared() ? "Given to every agent" : given ? `What ${aid} was given` : `Not given to ${aid}`,
      text: `${T.placeFull(uid)}: ${line}${empty}${given && !shared() ? ` ${tie(aid, uid)}` : ""}`,
    };
  }
  const other = (f, aid) => f.pair.split("|").find((x) => x !== aid);
  function tellStep(f, tone, text) {
    return {
      head: `${f.speaker} tells ${other(f, f.speaker)}`, tone, sub: `${hh(f.hour)}, at ${T.place(f.location)}`,
      text: text || (f.said ? quote(f.said, f.speaker) : ""), dialogue: `${f.pair}|${f.hour}`,
    };
  }
  const answerStep = (aid, tone, text) => ({ head: `${aid} answers`, tone, sub: "Evening interview", text });

  /* Why a statement went no further: what its listeners had been given, and what they did with it. */
  function endStep(tellings) {
    const { object, field } = tellings[0], said = new Set(tellings.map((f) => f.speaker));
    const told = [...new Set(tellings.flatMap((f) => f.pair.split("|")))].filter((x) => !said.has(x));
    const fresh = told.filter((x) => tellings.some((f) => f.hearers.includes(x)));
    const had = told.filter((x) => !fresh.includes(x));
    const out = [];
    if (had.length) {
      if (shared()) out.push(`${list(had)} had the whole register.`);
      else if (had.length === 1) out.push(`${tie(had[0], object).replace(/\.$/, "") || had[0]} and already had its register line.`);
      else out.push(`${list(had)} live or work on this street and already had its register line.`);
    }
    if (fresh.length) out.push(`${list(fresh)} had not been given this building. No later conversation passes it on.`);
    if (!(object in (S.data.interviews?.objects || {}))) out.push("The interview did not ask about it.");
    else if (!tellings.some((f) => f.absorbed_by.some((x) => !said.has(x)))) out.push(`No listener gave this answer about ${field === "use" ? "its use" : "it"} in the interview.`);
    return { head: "It stops here", tone: "end", text: out.join(" ") };
  }

  // ---- false statements ------------------------------------------------------------------------------------------
  /* One story per speaker and false value: telling it twice is one story with two tellings. */
  function falseStories() {
    return d3.groups(facts().filter((f) => f.verdict === "false"), (f) => [f.speaker, f.object, f.field, f.value].join("|"))
      .map(([, fs]) => {
        const f = fs[0], sp = f.speaker, a = agent(sp), plan = f.planned?.[0];
        const subject = a.home_uid === f.object ? "its home" : (a.workplaces || []).includes(f.object) ? "its workplace" : f.object;
        const steps = [registerStep(f.object, sp, f.speaker_first_hand, f.field)];
        if (plan) {
          const more = f.planned.slice(1).map((p) => hh(p.hour));
          steps.push({ head: `${sp} plans its day`, tone: "bad", sub: `${hh(plan.hour)}, written before any talk`,
            text: `“${plan.activity}” This is where the shop appears${more.length ? `, and again at ${list(more)}` : ""}.` });
        }
        fs.forEach((x, i) => steps.push(tellStep(x, plan ? "bad" : "told", i && x.said === f.said ? "The same words again." : null)));
        // No program can tell whether the stored value means what was said. Where a plan already holds the error there
        // is nothing to ask; where none does, show the value next to the words.
        if (!plan) steps.push({ head: "What was stored", tone: "bad", sub: "In both memories",
          text: `“${f.object} ${claim(f.field, f.value)}.” This is not what the register says. Compare it with the words before it.` });
        steps.push(endStep(fs));
        return {
          title: "Where did the false statement start?",
          sub: plan ? `${sp} says ${subject} has a shop. The register has none there.`
            : `The stored fact says that ${f.object} ${claim(f.field, f.value)}. ${f.field === "vacant" && f.value === "yes" ? "The register does not mark it as empty" : `In the register it ${truthText(f.object, f.field)}`}.`,
          steps,
        };
      });
  }
  const falseCount = () => facts().filter((f) => f.verdict === "false").length;

  // ---- facts told again by an agent who had only heard them ---------------------------------------------------------
  function retoldStories() {
    return facts().flatMap((f) => f.passed_on.map((p) => {
      const again = facts().find((x) => sameFact(x, f) && x.hour === p.hour && x.speaker === p.by && x.pair.split("|").includes(p.to));
      const end = again ? endStep([again]) : { head: "It stops here", tone: "end", text: "" };
      return {
        title: "How far did this fact travel?",
        sub: `${f.object} ${claim(f.field, f.value)}.${f.verdict === "true" ? " It matches the register." : ""} ${p.by} had only heard it.`,
        steps: [registerStep(f.object, f.speaker, f.speaker_first_hand, f.field), tellStep(f, "told"),
          again ? tellStep(again, "told") : { head: `${p.by} tells ${p.to}`, tone: "told", sub: hh(p.hour), text: "" }, end],
      };
    }));
  }
  const retoldCount = () => facts().reduce((n, f) => n + f.passed_on.length, 0);

  // ---- one interview answer ------------------------------------------------------------------------------------------
  function verdictText(C, key, uid, field, isEvent) {
    const v = C.verdict.get(key);
    if (!v || v.verdict === "no_claim") return "";
    const truth = truthText(uid, field), whose = decided(uid) && field === "use" ? "our group decided that it" : "in the register it";
    if (v.verdict === "supported") return isEvent ? "It matches the common description." : decided(uid) && field === "use" ? "It matches what our group decided." : "It matches the register.";
    if (v.verdict === "contradicted") return `It does not match${truth ? `: ${whose} ${truth}` : ""}.`;
    if (isEvent) return "It cannot be checked: the register does not mention the feast.";
    return truth ? `Partly right: ${whose} ${truth}.` : "It cannot be checked.";
  }

  function answerStory(C, key) {
    const [aid, obj, field] = key.split("|");
    const v = C.iv.answers[aid]?.[obj]?.[field], isEvent = C.iv.objects[obj] === "event";
    const prov = C.prov.get(key), unknown = isUnknown(v);
    return (isEvent ? eventAnswer : parcelAnswer)({ C, key, aid, obj, field, v, prov, unknown });
  }

  function parcelAnswer({ C, key, aid, obj, field, v, prov, unknown }) {
    const given = shared() || (S.data.derived?.given?.[aid] || []).includes(obj);
    const matching = facts().filter((f) => f.object === obj && f.field === field && f.pair.split("|").includes(aid));
    if (unknown) {
      const steps = [registerStep(obj, aid, given, field)];
      if (!given && matching.length) steps.push(tellStep(matching[0], "told"));
      steps.push({ ...answerStep(aid, "end", given ? "Does not know, although it was given this line."
        : matching.length ? "Does not know, although it was in this conversation." : recorded() ? "Does not know. No conversation told it." : "Does not know.") });
      return { title: `Why does ${aid} not know ${field === "use" ? `what ${obj} is used for` : `if ${obj} is empty`}?`, sub: "", steps };
    }
    const sub = verdictText(C, key, obj, field, false), says = `“${answerText(field, v)}”`;
    if (prov === "heard") {
      const same = matching.filter((f) => f.value === v && f.hearers.includes(aid));
      const f = same.find((x) => x.speaker !== aid) || same[0];
      if (f) {
        const self = f.speaker === aid, on = f.passed_on.filter((p) => p.by === aid);
        const steps = [registerStep(obj, f.speaker, f.speaker_first_hand, field), tellStep(f, "told"),
          answerStep(aid, "told", `Answers ${says}. ${self ? `${aid} was not given this building, and no conversation shows anyone telling it: it said this itself. The data do not show where it took it from.` : `${aid} was not given this building.`}`)];
        steps.push(on.length ? { head: `${aid} tells ${list(on.map((p) => p.to))}`, tone: "end", sub: hh(on[0].hour), text: "See “Retold facts”." }
          : { head: "It stops here", tone: "end", text: `No later conversation of ${aid} passes it on.` });
        return { title: self ? `Why does ${aid} say that ${obj} ${claim(field, v)}?` : `How does ${aid} know that ${obj} ${claim(field, v)}?`, sub, steps };
      }
    }
    const why = {
      first_hand: shared() ? `Answers ${says}. Every agent was given this line.` : `Answers ${says}, from its own register lines.`,
      guess: `Answers ${says}. This is a guess: ${aid} was not given this building, and no conversation told it.`,
      heard: `Answers ${says}. It heard about the building in a conversation.`,
    }[prov] || `Answers ${says}. This early test did not record where answers came from.`;
    return {
      title: `${prov === "first_hand" && C.verdict.get(key)?.verdict !== "contradicted" ? `How does ${aid} know` : `Why does ${aid} say`} that ${obj} ${claim(field, v)}?`, sub,
      steps: [registerStep(obj, aid, given, field), answerStep(aid, "end", why)],
    };
  }

  /* Runs from before facts_in_memory did not record what a conversation left in memory: nothing can be said about it. */
  const recorded = () => (S.data.dialogues || []).every((d) => d.facts_in_memory);

  const ABOUT = { location: "where the feast is", start_hour: "when the feast starts", end_hour: "when the feast ends", kind: "what happens at the feast" };
  const eventClaim = (field, v) => ({ location: `the feast is at ${answerText(field, v)}`, start_hour: `the feast starts at ${answerText(field, v)}`,
    end_hour: `the feast ends at ${answerText(field, v)}`, kind: `the feast has ${list(choices(v).map((x) => (x === "other" ? "something else" : x)))}` })[field] || `${T.field(field)} is ${v}`;
  function eventAnswer({ C, key, aid, obj, field, v, prov, unknown }) {
    const about = ABOUT[field] || T.field(field), says = unknown ? "" : `“${answerText(field, v)}”`;
    const sub = unknown ? "" : verdictText(C, key, obj, field, true);
    const common = C.shared?.[field];
    const start = common != null
      ? { head: "The common description", tone: "start", sub: "Given to every agent", text: `${T.eventName()}: “${answerText(field, common)}”. The model wrote it once for everybody.` }
      : { head: "The feast", tone: "start", sub: "Not in the register", text: `Agents were given only the name and the date: ${T.eventName()}, ${T.dateText(S.data.shared_memory?.event?.date)}.` };
    if (unknown) return { title: `Why does ${aid} not know ${about}?`, sub, steps: [start, answerStep(aid, "end", "Does not know.")] };
    if (prov !== "heard") {
      const why = {
        first_hand: `Answers ${says}, from the common description.`,
        imagined: `Answers ${says}. It imagined this: no conversation stored anything about ${about}.`,
      }[prov] || `Answers ${says}. This early test did not record where answers came from.`;
      return { title: `${prov === "first_hand" ? `How does ${aid} know` : `Why does ${aid} say`} that ${eventClaim(field, v)}?`, sub, steps: [start, answerStep(aid, "end", why)] };
    }
    const said = (S.data.derived?.event_said || []).filter((e) => e.field === field && e.pair.split("|").includes(aid));
    const match = said.filter((e) => choices(v).includes(e.value));
    // one line per conversation, the other agent's words first: they are what this agent heard
    const talks = d3.groups(match.length ? match : said, (e) => `${e.pair}|${e.hour}`)
      .map(([, es]) => es.find((e) => e.speaker !== aid) || es[0])
      .sort((x, y) => (x.speaker === aid) - (y.speaker === aid) || x.hour - y.hour);
    const shown = talks.slice(0, 2).sort((x, y) => x.hour - y.hour);
    const place = new Map((S.data.dialogues || []).map((d) => [`${d.a}|${d.b}|${d.hour}`, d.location]));
    const steps = [start, ...shown.map((e) => tellStep({ ...e, said: e.text, location: place.get(`${e.pair}|${e.hour}`) }, "told"))];
    const more = talks.length - shown.length, notes = [`Answers ${says}.`];
    if (!match.length && said.length) notes.push(`It heard something else: ${list([...new Set(said.map((e) => answerText(field, e.value)))].sort())}.`);
    else if (talks.length && talks.every((e) => e.speaker === aid)) notes.push(`${aid} said this itself; nobody else is quoted for it.`);
    if (more > 0) notes.push(`It came up in ${more} more conversation${more === 1 ? "" : "s"}.`);
    steps.push(answerStep(aid, "end", notes.join(" ")));
    return { title: `Why does ${aid} say that ${eventClaim(field, v)}?`, sub, steps };
  }

  /* Why there is nothing to follow, when a run has no records. */
  function nothing(kind) {
    const ds = S.data.dialogues || [];
    if (!ds.length) return "Nobody talked in this run, so there is no statement to follow.";
    if (!ds.some((d) => d.facts_in_memory)) return "This early test did not record what was stored after a conversation, so statements cannot be followed.";
    return kind === "retold" ? "In this run no agent told a fact about a building that it had only heard." : "No false statement about a building in this run.";
  }

  window.Story = { init: (state) => { S = state; }, falseStories, falseCount, retoldStories, retoldCount, recorded, answerStory, nothing, statement };
})();
