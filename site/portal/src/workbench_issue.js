// ---- the workbench for one of the issues on a ministry's list (issue #913): from the issue to a note to the leadership, or a task for an agency ----
// #arbeidsbenk/departement/<name>/sak-<issue>. The issue, why it matters and the ways to solve it are AI's (ogl_publish.ministryissue); what a source says stands as the
// source's own words or figure. AI has tied the sources to the issue, and the page and the text say so. The figure behind a way shows what the issue rests on, never that
// the way works. An issue with an audit behind it leads on to that report's own task (workbench_ministry.js). Nothing is chosen beforehand.
const issueTask = (() => {
  const { LABEL, slug } = workbench, { filled, joined, count } = sectionReport, { matterOf, paid: paidFor, postName, NO_POST, NOT_DONE: GOES_ON, TYPED, wordsOf, unread } = ministryIssues, AI = " (forslag fra KI)";
  const fact = (text, refs) => ({ label: LABEL.fact, text, refs }), sum = (text, refs) => ({ label: LABEL.sum, text, refs }), quote = text => "«" + text + "»";
  // The source's own words where the build found them; else what AI read there, marked as AI's, and why the words are missing. None of that is called a fact.
  const lack = said => " " + PROOF.none + ". " + unread(said), stop = text => text + (/[.!?]»?$/.test(text) ? "" : "."), told = (lead, said, refs) => said.passages.length ? fact(lead + wordsOf(said), refs) : { label: LABEL.retold, text: lead.replace(/: $/, ".") + lack(said), refs };
  const isIssue = matter => matter.startsWith(matterOf({ issue: "" })), wayId = w => "w-" + slug(w.what);
  const BUILT = "Hentet da nettsiden ble bygget";
  const lawUrl = id => "https://lovdata.no/" + (id.startsWith("law:") ? "lov/" : "forskrift/") + id.split(":")[1];

  function pointSays(p) {
    const refOf = f => f.url ? [{ publisher: f.publisher, title: f.title + (f.page ? ", side " + f.page + " i PDF-en" : ""), url: f.url, date: BUILT }] : [], refs = p.facts.flatMap(refOf), unique = refs.filter((r, i) => refs.findIndex(o => o.url === r.url && o.title === r.title) === i);
    return [{ label: p.kind === "forslag" ? LABEL.proposal : LABEL.analysis, text: p.text, refs: unique }, ...p.facts.map(f => { const lead = f.what + ": " + (f.figure ? f.figure + ". " : ""), note = f.note ? " " + f.note : "";
      return f.how ? sum(lead + "Det er " + f.how + "." + note, unique) : f.no_proof ? { label: LABEL.retold, text: (lead + (f.retold ? f.retold.text + " (" + kiMade(f.retold) + ". Ikke validert.)" : "")).trim() + lack(f) + note, refs: refOf(f) } : fact((lead + (f.passages.length ? stop(wordsOf(f)) + (f.typed_in ? TYPED : "") : "")).trim() + note, refOf(f)); })];
  }
  // What the sources say of the issue, one piece at a time, so that the reader can take a piece out.
  function factsOf(name, row, m) {
    const at = Object.fromEntries((m.lines || []).map(l => [l.id, l])), { counted, others, whole } = paidFor(row, m);
    const paper = (p, who) => ({ publisher: who, title: p.title + ", side " + p.page + " i PDF-en", url: p.url, date: "Lest i Kudos (DFØ)" });
    const audits = (m.audits || []).filter(a => row.audits.includes(a.id) && a.conclusions.length).map(a => ({ id: "a-" + a.id.split(":").pop(), audit: a, says: [fact("Riksrevisjonen fant: " + [a.conclusions[row.findings[a.id] || 0]].flatMap(c => [c.text, ...c.items]).map(quote).join(" "),
      [{ publisher: "Stortinget", title: "Innstillingen om " + ministry.auditName(a) + ", «" + a.title + "»", url: a.recommendation_url || a.case_url || a.document_url, date: BUILT }])] }));
    const asked = row.requests.map(r => ({ id: "r-" + slug(r.id), says: [told("Stortinget har bedt om dette: ", r, [{ publisher: "Stortinget", title: "Vedtak " + r.number + " (" + r.session.replace("-", "–") + ")", url: r.url, date: "Vedtatt " + day(r.decided) }]),
      r.unfinished ? told(r.unfinished.ministry + GOES_ON, r.unfinished, [paper(r.unfinished, r.unfinished.ministry)]) : null].filter(Boolean) }));
    const own = row.priority ? [{ id: "p", says: [told("Departementet skriver selv: ", row.priority, [paper(row.priority, name)])] }] : [];
    const chapter = c => "Kapittel " + Number(c.chapter) + " " + c.chapter_title, refOf = c => ({ publisher: "Statsbudsjettet", title: chapter(c), url: c.url, date: "Vedtatt budsjett for " + m.budget.year }), says = (c, post, amount) => fact(chapter(c) + (post ? ", " + postName(post) + "," : "") + " er på " + kroner(amount / 1000) + " i " + m.budget.year + ".", [refOf(c)]);
    const refs = counted.map(x => refOf(x.c)).filter((r, i, all) => all.findIndex(o => o.url === r.url && o.title === r.title) === i);
    const money = [...(counted.length ? [{ id: "k", says: [...counted.map(x => says(x.c, x.post, x.amount)),
      sum((counted.length > 1 ? "Det er til sammen " : "Det er ") + pct(row.share) + " av departementets utgifter." + (whole ? " " + (whole > 1 ? "Kapitlene" : "Kapittelet") + (whole < counted.length ? " uten post" : "") + " betaler også for annet enn denne saken." : ""), refs)] }] : []),
      ...others.map(c => ({ id: "k-" + c.chapter, says: [says(c, null, c.now), { label: LABEL.analysis, text: NO_POST, refs: [refOf(c)] }] }))];
    const moved = row.lines.filter(x => at[x.id]).map(x => { const [now, ahead] = ministryTask.figureOf(at[x.id]).facts; return { id: "l-" + slug(x.id), says: [now, sum(at[x.id].title + ": endringen fra " + x.from_year + " til " + x.year + " er " + signed(x.since, n => pct(n)) + ".", now.refs), ahead].filter(Boolean) }; });
    // The points behind a choice between plans: what AI says, and the figures and quotes it rests on.
    const points = (row.topics || []).flatMap(t => t.points.map(p => ({ id: "t-" + slug(p.facts[0].id), topic: t.title, says: pointSays(p) })));
    const behind = (row.sources || []).map(f => ({ id: "s-" + slug(f.id), says: pointSays({ facts: [f] }).slice(1) }));
    return [...audits, ...asked, ...own, ...money, ...moved, ...behind, ...points];
  }
  function issueOf(name, row, d) {
    const facts = factsOf(name, row, d), laws = row.laws.map(l => ({ publisher: "Lovdata", title: docName("", l.title), url: lawUrl(l.document_id), date: d.dated(l.document_id) })), all = [...facts.filter(f => !f.topic).flatMap(f => f.says.flatMap(x => x.refs)), ...laws];
    return { name, row, title: row.title, facts, rules: laws, refs: all.filter((r, i) => all.findIndex(o => o.url === r.url && o.title === r.title) === i), ways: row.ways.map(w => ({ ...w, id: wayId(w) })), rule: d.rule || null,
      lacks: ministryIssues.lacksOf(row) };
  }
  // The points behind a choice between plans start outside the text (issue #1095): they can be many, and the reader takes in those they need. A saved draft keeps its own `skip`.
  const empty = m => ({ v: 1, kind: ministryTask.NOTE, title: "", agency: "", skip: m.facts.filter(f => f.topic).map(f => f.id), take: [], same: { gives: "", costs: "" }, own: { title: "", gives: "", costs: "" }, goal: "", measure: "", task: "", report: "", choice: "", why: "" });
  // All the ways can be chosen; those in the note are the ones the reader has taken in, and the one that is chosen.
  const alternativesOf = (m, s) => [{ id: "keep", title: "Fortsette som i dag", on: true, today: true, own: s.same }, ...m.ways.map(w => ({ id: w.id, title: w.what.replace(/\.$/, "") + AI, on: true, way: w })), { id: "own", title: s.own.title.trim(), on: !!s.own.title.trim(), own: s.own }];
  const inNote = (m, s) => alternativesOf(m, s).filter(a => a.on && (!a.way || s.take.includes(a.id) || s.choice === a.id));
  const titleOf = (m, s) => s.title.trim() || m.title + AI;
  function missingOf(m, s) {
    return [...ministryTask.missingOf(m, s), s.kind === ministryTask.NOTE && inNote(m, s).length < 2 ? "Notatet har ikke noe annet alternativ enn å fortsette som i dag. Ta med minst ett forslag, eller skriv deres eget." : null].filter(Boolean);
  }
  const NOT_PROOF = "Kildene ved forslagene fra KI viser hva saken bygger på. De viser ikke at forslaget virker.";
  const NOT_DONE = "Vi vet ikke hva departementet eller etatene har gjort med saken utover det som står her. Kontroller det før teksten sendes.";
  function textOf(m, s, today) {
    const w = workbench.writer(m), { blocks, head, sub, p, say, mine, made, list } = w, { need, OPEN, NOTE } = ministryTask, note = s.kind === NOTE, keep = s.choice === "keep", picked = alternativesOf(m, s).find(a => a.id === s.choice && a.on);
    const open = (key, more = "") => filled(s[key]) ? mine(more, s[key], key) : p(need(OPEN.find(o => o[0] === key)[1]), key), held = m.facts.filter(f => !s.skip.includes(f.id)), left = m.facts.filter(f => s.skip.includes(f.id)), points = left.filter(f => f.topic), out = left.length - points.length;
    blocks.push({ kind: "kind", text: note ? "NOTAT OM EN SAK, TIL LEDELSEN (UTKAST)" : "OM EN SAK, TIL TILDELINGSBREVET (UTKAST)" }, { kind: "title", text: titleOf(m, s), at: "saken" });
    made(today);
    if (!note) open("agency", ", til");
    p("Tekst merket «fra KI» er skrevet av " + kiMade(m.row) + ". Ingen fagperson har validert den.");
    head("SAKEN", "saken"); say({ label: LABEL.analysis, text: m.row.why, refs: m.refs }, "saken");
    head("HVA KILDENE SIER", "fakta"); p("KI har koblet kildene til saken. Ingen har kontrollert koblingen.", "fakta");
    for (const f of held) for (const x of f.says) say(x, f.id);
    if (out) p("Dere har tatt ut " + count(out, "opplysning", "opplysninger") + ".", "fakta");
    if (points.length) p(count(points.length, "punkt", "punkter") + " fra KI om grunnlaget for valget er ikke med i teksten. Temaer: " + joined([...new Set(points.map(f => "«" + f.topic + "»"))]) + ".", "fakta");
    if (m.rules.length) say({ label: LABEL.analysis, more: ", regler", text: "Saken gjelder disse reglene: " + joined(m.rules.map(l => l.title)) + ".", refs: m.rules }, "fakta");
    if (note) {
      head("ALTERNATIVER", "alternativer"); p("Rekkefølgen er ikke en rangering.", "alternativer");
      for (const a of inNote(m, s)) {
        const at = "alt-" + a.id; sub(a.id === "own" ? "Vårt eget alternativ: " + a.title : a.title, at);
        if (a.way) { const more = " (" + a.way.field + ")"; say({ label: LABEL.proposal, more: more + ", for", text: a.way.gives, refs: m.refs }, at); say({ label: LABEL.proposal, more: more + ", mot", text: a.way.costs, refs: m.refs }, at); if (a.way.needs) say({ label: LABEL.proposal, more: more + ", dette må stemme", text: a.way.needs, refs: m.refs }, at); }
        else { if (filled(a.own.gives)) mine(", for", a.own.gives, at); if (filled(a.own.costs)) mine(", mot", a.own.costs, at); if (!filled(a.own.gives) && !filled(a.own.costs)) p(need("hva som taler for og mot"), at); }
      }
      head("VÅR ANBEFALING", "valg"); if (picked) mine("", picked.title, "valg"); else p(need("hvilket alternativ dere anbefaler"), "valg"); if (filled(s.why)) mine(", begrunnelse", s.why, "valg"); else p(need("hvorfor dere velger dette"), "valg");
    }
    if (!keep) {
      head("MÅL", "goal"); open("goal"); head("STYRINGSPARAMETER", "measure"); open("measure");
      head("OPPDRAG", "task"); if (!note && picked) mine(", oppfølging", picked.title, "task"); open("task");
      head("RAPPORTERING", "report"); open("report");
    }
    head("DETTE VET VI IKKE"); p(NOT_DONE); p(NOT_PROOF);
    for (const t of m.row.topics || []) if (t.lacks) p("Dette fant KI ikke (" + t.title[0].toLowerCase() + t.title.slice(1) + "): " + t.lacks);
    p("Hva hvert forslag koster i alt, og hva det kan gi i kroner, har vi ikke tall for.");
    return list();
  }
  return { matterOf, isIssue, issueOf, empty, alternativesOf, inNote, titleOf, missingOf, textOf, NOT_PROOF, NOT_DONE };
})();

async function ministryIssueBench(name, matter) {
  const movedOn = pageWatch();
  const body = await api("/ministries/" + enc(name)).catch(notThere);
  if (movedOn()) return;
  if (!body) return ministryChoose("Vi fant ikke departementet i adressen.");
  const T = issueTask, row = (body.data.issues || []).find(r => T.matterOf(r) === matter && kiMarked(r));
  if (!row) return ministryMatters(name, "Vi fant ikke saken i adressen.");
  const dated = lawDated(body.build), rule = await quotedRule(MINISTRY_RULES.letter, dated), takes = [], boxes = [];
  if (movedOn()) return;
  const m = { ...T.issueOf(name, row, { ...body.data, rule, dated }), code: "", areas: [], duties: null, lawSource: {} };
  const today = m.ways.find(w => w.today);
  const choice = sectionChoice(s => T.alternativesOf(m, s), "Hva vil dere gjøre?", ""), form = ministryForm(ui => { for (const t of takes) t.hidden = ui.s.kind !== ministryTask.NOTE; });
  const showTopics = () => { for (const show of boxes) show(); };
  const parts = ui => {
    const { field, tick, ownPart, statement } = ui, asked = form.draw(ui), of = (part, label, k, size = 2) => field(label, () => ui.s[part][k], v => { ui.s[part][k] = v; }, part === "own" ? "alt-own" : "alt-keep", size);
    const held = (f, i) => el("li", {}, f.says.map(x => statement(x, "div")), f.audit ? el("div", { class: "soft" }, link(ministryAt(name, ministryTask.keyOf(f.audit)), "Lag et oppdrag om hele rapporten")) : null,
      tick("Ta med i teksten", () => !ui.s.skip.includes(f.id), on => { ui.s.skip = on ? ui.s.skip.filter(x => x !== f.id) : [...ui.s.skip, f.id]; }, f.id, "Ta med i teksten: opplysning " + (i + 1)));
    // One tick for all of a topic's points. It is half set when only some of them are in the text.
    const topic = t => { const mine = m.facts.map((f, i) => f.topic === t.title ? [f, held(f, i)] : null).filter(Boolean), ids = mine.map(([f]) => f.id), taken = id => !ui.s.skip.includes(id), words = "Ta med alt i teksten";
      const all = tick(words, () => ids.every(taken), on => { ui.s.skip = [...ui.s.skip.filter(x => !ids.includes(x)), ...(on ? [] : ids)]; }, ids[0], words + ": " + t.title), box = all.querySelector("input");
      boxes.push(() => { const n = ids.filter(taken).length; box.checked = n === ids.length; box.indeterminate = n > 0 && n < ids.length; for (const [f, li] of mine) li.querySelector(".wb-tick input").checked = taken(f.id); });
      return el("div", { class: "wb-layer" }, el("details", {}, el("summary", {}, t.title + " (" + number(ids.length) + ")"), el("ul", { class: "wb-facts" }, mine.map(([, li]) => li)), t.lacks ? el("p", {}, kiTag("analyse"), " ", el("strong", {}, "Dette fant vi ikke: "), t.lacks) : null), all); };
    const way = w => { const take = tick("Ta med i notatet", () => ui.s.take.includes(w.id), on => { ui.s.take = on ? [...ui.s.take, w.id] : ui.s.take.filter(x => x !== w.id); }, "alt-" + w.id, "Ta med i notatet: " + w.what); takes.push(take);
      return el("article", { class: "wb-alt" }, kiBlock("proposal", { ...row, mark: null }, { about: "«" + w.what.replace(/\.$/, "") + "»" }, el("h3", {}, w.what), el("p", { class: "ki-field" }, w.field), el("p", {}, el("strong", {}, "For: "), w.gives), el("p", {}, el("strong", {}, "Mot: "), w.costs), w.needs ? el("p", {}, el("strong", {}, "Dette må stemme: "), w.needs) : null, el("p", {}, workbench.sourcesOf(m.refs))), take); };
    return [
      [kiBlock("analysis", { ...row, mark: null }, { about: "om saken" }, el("p", {}, row.why), el("p", {}, workbench.sourcesOf(m.refs))), el("p", { class: "note" }, T.NOT_DONE), m.rule ? el("ul", { class: "wb-facts" }, statement(m.rule)) : null, asked.what,
        ownPart("tittel", field("Egen tittel, hvis dere vil bytte ut den fra KI", () => ui.s.title, v => { ui.s.title = v; }, "saken", 0))],
      [el("h3", {}, "Dette sier kildene"), el("p", { class: "soft" }, "KI har koblet kildene til saken. Ingen har kontrollert koblingen. Ta ut det som ikke passer."), el("ul", { class: "wb-facts" }, m.facts.map((f, i) => f.topic ? null : held(f, i))),
        (row.topics || []).length ? [el("h3", {}, "Grunnlaget for valget"), el("p", { class: "soft" }, "KI har skrevet punktene og valgt kildene. Når dere begynner på et nytt utkast, er ingen av punktene med i teksten. Kryss av for det dere vil ha med."), row.topics.map(topic)] : null,
        m.lacks.length ? el("p", { class: "soft" }, "Dette har vi ikke funnet for saken: " + sectionReport.joined(m.lacks) + ".") : null,
        row.laws.length ? [el("h3", {}, "Lover og regler saken gjelder"), el("p", { class: "soft" }, ministryIssues.LAWS + " Listen er ikke komplett."), el("ul", {}, row.laws.map(l => el("li", {}, link("document/" + enc(l.document_id), docName("", l.title)))))] : null],
      [el("p", { class: "note" }, T.NOT_PROOF), el("p", {}, "Rekkefølgen er ikke en rangering. Ingen er valgt på forhånd."),
        el("article", { class: "wb-alt" }, el("h3", {}, "Fortsette som i dag"), el("p", {}, today ? "Det er det samme som «" + today.what + "» nedenfor. Der har KI skrevet hva som taler for og mot." : "KI har ikke skrevet hva som taler for å fortsette som i dag. Det må dere vurdere selv."), ownPart("fortsette som i dag", of("same", "Hva taler for å fortsette som i dag?", "gives"), of("same", "Hva taler mot å fortsette som i dag?", "costs"))), m.ways.map(way),
        el("article", { class: "wb-alt" }, el("h3", {}, "Vårt eget alternativ"), ownPart("eget alternativ", of("own", "Hva vil dere gjøre?", "title", 0), of("own", "Hva taler for?", "gives"), of("own", "Hva taler mot?", "costs")), el("p", { class: "soft" }, "Kommer med i notatet når dere har skrevet hva dere vil gjøre.")),
        form.picked(ui, choice, form.own(ui, "Hvorfor?", "why")), el("p", { class: "soft" }, "Vurderingen og begrunnelsen kommer bare med i notatet."), asked.task]];
  };
  return workbench.bench({ key: "departement." + name + "." + matter, m, areas: [], first: () => T.empty(m), parts, textOf: T.textOf, missingOf: T.missingOf, into: "saks- og arkivsystemet", pick: "", words: true, nameOf: s => name + ": " + T.titleOf(m, s), written_on: row.written_on,
    tidy: s => { if (!ministryTask.KINDS.some(([k]) => k === s.kind)) s.kind = ministryTask.NOTE; s.take = s.take.filter(x => m.ways.some(w => w.id === x)); if (s.choice && !T.alternativesOf(m, s).some(a => a.id === s.choice && a.on)) s.choice = ""; },
    redraw: (ui, where) => { showTopics(); if (where === "alt-own") choice.draw(ui); form.showFor(ui); }, filled: ui => { showTopics(); choice.clear(); choice.draw(ui); form.showFor(ui); }, visited: "Sak: " + short(row.title, 24), bodies: [body],
    heads: () => [el("p", {}, link(ministryAt(name), "Velg en annen sak"), " · ", link("departementer/" + enc(name) + "/saker", "Sakene på siden til departementet")), el("p", { class: "overline" }, "Arbeidsbenk · " + name), el("h1", { class: "small" }, "Hva vil dere gjøre med saken?"), el("p", { class: "lead" }, kiTag("forslag"), " ", row.title),
      el("p", { class: "wb-when" }, el("strong", {}, "Når: "), m.rule ? "Dere velger tidspunktet. Et tildelingsbrev sendes så snart Stortinget har vedtatt bevilgningen." : "Dere velger tidspunktet. Vi har ikke data om en frist.")] });
}
