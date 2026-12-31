// ---- a case in the laboratory: one goal, the rules that decide it today, and a proposal (the owner, 27 December 2026) -------------------
// The address is #lab/sak/<case>. Everything but the quotes is an AI model's (/lab-cases), written before the build and unreviewed: the summary, what has to be decided,
// what each section protects, the new words, and the ways to go. The new words can be opened as one try over all the laws in Lovlab (lab_field.js).
const labCase = (() => {
  const ROLES = [["change", "KI foreslår ny ordlyd", "Endre"], ["opens", "Åpner alt for dette, slik KI leser den", "Åpner"], ["keep", "Kan stå, slik KI leser den", "Kan stå"]];
  const GROUPS = [["house", "Huset: avgjøres én gang", "Dette kan en felles godkjenning svare på."], ["plot", "Tomten: avgjøres hver gang", "Dette er ulikt fra sted til sted. Ingen godkjenning av huset kan svare på det."], ["life", "Livet etterpå: hvem som får, og hvordan huset følges opp", "Dette avgjør om boenheten blir et godt hjem over tid."]];
  const nameOf = l => docName(l.document_title, l.document_short_title) + " " + sectionName(l.section_number);
  const listOf = rows => rows.length < 2 ? rows.join("") : rows.slice(0, -1).join(", ") + " og " + rows[rows.length - 1];
  const LANGUAGE = { sv: "svensk", en: "engelsk" };

  // The new words set into the section as it stands: a new ledd last in it, or a new line under the one it names. Null when that line is gone.
  function rowsWith(ledd, change) {
    const rows = ledd.map((words, i) => ({ from: i + 1, words }));
    if (change.as === "ledd") return [...rows, { from: null, words: change.words }];
    const at = rows.findIndex(r => r.words.split("\n").some(line => line.trim() === change.after.trim()));
    if (at < 0) return null;
    rows[at].words = rows[at].words.split("\n").flatMap(line => line.trim() === change.after.trim() ? [line, change.words] : [line]).join("\n");
    return rows;
  }
  // One line first: how many sections the model would change, and what the rest is.
  function summary(laws) {
    const n = role => laws.filter(l => l.role === role).length;
    return "KI har lest " + number(laws.length) + " paragrafer. Den foreslår å endre " + number(n("change")) + " av dem. Av de andre åpner " + number(n("opens")) + " alt for dette, og " + number(n("keep")) + " kan stå.";
  }
  const over = (until, today) => Boolean(until) && until < today;

  function page(c) {
    const today = new Date().toLocaleDateString("sv-SE"), byId = new Map(c.laws.map(l => [l.section_id, l])), source = new Map(c.quoted.map(s => [s.id, s])), { press } = labBench;
    const sourceLine = s => el("li", {}, el("strong", { class: "proof-mark" }, "Står i kilden"), ": ", el("span", { class: "proof-words", lang: s.language }, "«" + s.words + "»"), " ", outside(s.url, s.publisher + ": " + s.title), LANGUAGE[s.language] ? " (på " + LANGUAGE[s.language] + ")" : "", " (lest " + day(s.read_on) + ").", over(s.until, today) ? el("strong", {}, " Fristen er ute.") : null);
    // What a claim rests on: the sections as links, and the published words one press away.
    const grounds = (g, open) => { const laws = g.sections.map(id => byId.get(id)).filter(Boolean), quoted = g.sources.map(id => source.get(id)).filter(Boolean), list = quoted.length ? el("ul", { class: "proof" }, quoted.map(sourceLine)) : null;
      return [laws.length ? el("div", { class: "soft" }, "Bygger på: ", laws.map((l, i) => [i ? " · " : "", link("section/" + enc(l.section_id), nameOf(l))])) : null, !list ? null : open ? list : el("details", { class: "proof-fold" }, el("summary", {}, "Se hva kildene sier (" + number(quoted.length) + ")"), list)]; };
    const claim = (x, kind, open) => [kiTag(kind), " ", x.text, grounds(x, open)];
    const block = (kind, title, id, ...body) => kiBlock(kind, c, { id, about: "om " + title.toLowerCase() }, el("h2", {}, title), ...body);
    const changes = c.laws.filter(l => l.role === "change"), told = el("p", { role: "status" });

    const lawLine = l => el("li", { class: "lab-effect" + (l.role === "change" ? " lab-break" : " lab-maybe") }, el("div", {}, el("strong", {}, link("section/" + enc(l.section_id), nameOf(l))), sectionOwnTitle(l.section_number, l.section_title) ? ": " + sectionOwnTitle(l.section_number, l.section_title) : ""),
      el("p", {}, el("span", { class: "tag" + (l.role === "change" ? " strong" : "") }, ROLES.find(([r]) => r === l.role)[1])),
      el("p", {}, (l.document_kind === "law" ? "Loven" : "Forskriften") + " sier: «" + (/^\p{Lu}/u.test(l.quote) ? "" : "… ") + l.quote + (/[.!?]$/.test(l.quote) ? "" : " …") + "»"),
      el("p", {}, el("strong", {}, "Verner, ifølge KI: "), l.protects), el("p", {}, el("strong", {}, "Betyr her, ifølge KI: "), l.effect),
      l.change ? [el("div", { class: "lab-diff" }, el("strong", {}, l.change.as === "ledd" ? "Nytt ledd til slutt, forslag fra KI: " : "Ny linje, forslag fra KI: "), el("ins", {}, l.change.words)), el("p", {}, el("strong", {}, "For: "), l.pro), el("p", {}, el("strong", {}, "Mot: "), l.con)] : null,
      el("p", { class: "not-in-note" }, link("lab/" + enc(l.section_id), "Åpne paragrafen i laben")));

    // All the new words as one try over the laws they stand in. The sections are read now, so the try stands on the words of today.
    async function tryAll() {
      const movedOn = pageWatch();
      told.textContent = "Henter paragrafene …";
      let read; try { read = await Promise.all(changes.map(l => api("/sections/" + enc(l.section_id)))); } catch (error) { told.textContent = "Vi fikk ikke hentet paragrafene akkurat nå. Prøv igjen."; return; }
      if (movedOn()) return;
      const parts = read.map((b, i) => { const base = labModel.split(b.data.text, b.data.ledd).ledd; return { id: changes[i].section_id, base, rows: rowsWith(base, changes[i].change) }; });
      if (parts.some(p => !p.rows)) { told.textContent = "En av paragrafene er endret, så forslaget passer ikke lenger."; return; }
      const each = key => changes.map(l => sectionName(l.section_number) + ": " + l[key]).join(" ");
      const to = labField.bring([...new Set(changes.map(l => l.document_id))], { name: short(c.title, 48), goal: c.question, model: c.generated_by.model + " " + c.generated_by.version, on: c.written_on, pro: each("pro"), con: each("con"), parts });
      if (to) location.hash = to; else told.textContent = "Du har så mange forsøk som det er plass til for disse lovene. Slett ett i laben først.";
    }
    const tryIt = changes.length ? el("div", { class: "not-in-note" }, el("p", {}, press("Prøv hele forslaget i laben", tryAll, { class: "primary" })), el("p", { class: "soft" }, "Da kan du endre ordlyden, se hva som viser til paragrafene, og spørre din egen KI."), told) : null;

    return [el("p", { class: "soft" }, summary(c.laws), kiBeside(c), " Ingen jurist har lest forslagene."),
      block("summary", "Kort sagt", "sak-kort", el("ul", { class: "ki-points" }, c.summary.map(x => el("li", {}, claim(x, "analyse")))), el("h3", {}, "Dette må noen bestemme"), el("dl", { class: "decide-who" }, c.decisions.map(d => el("div", {}, el("dt", {}, d.who), el("dd", {}, claim(d.what, "forslag", d.what.sources.length > 0)))))),
      block("analysis", "Verdt å legge merke til", "sak-merk", el("ul", { class: "ki-points" }, c.notice.map(x => el("li", {}, claim(x, "analyse"))))),
      block("proposal", "Veier å gå", "sak-veier", el("p", {}, "KI har ikke rangert dem. De kan også følge etter hverandre."), el("ul", { class: "ki-options" }, c.ways.map(w => el("li", {}, el("h3", {}, w.title), el("p", {}, claim(w.what, "forslag")), el("p", {}, el("strong", {}, "For: "), w.pro), el("p", {}, el("strong", {}, "Mot: "), w.con))))),
      changes.length ? block("proposal", "Endringene KI foreslår", "sak-endringer", el("ul", { class: "lab-effects" }, changes.map(lawLine)), tryIt) : null,
      block("proposal", "Slik kan en boenhet vurderes", "sak-vurder", el("p", {}, c.weighing_rule), el("div", { class: "lab-wide", tabindex: "0", role: "region", "aria-label": "Det som vurderes" }, el("table", { class: "rows plain" }, el("thead", {}, el("tr", {}, ["Vurderes", "Minstekrav alle må klare", "Dette sammenlignes etterpå", "Bygger på"].map(h => el("th", { scope: "col" }, h)))),
        el("tbody", {}, c.weighing.map(w => el("tr", {}, el("th", { scope: "row" }, w.title), el("td", {}, w.floor), el("td", {}, w.compare), el("td", {}, w.sections.map(id => byId.get(id)).filter(Boolean).map((l, i) => [i ? ", " : "", link("section/" + enc(l.section_id), nameOf(l))]), w.sources.map(id => source.get(id)).filter(Boolean).map((s, i) => [i || w.sections.length ? ", " : "", outside(s.url, s.publisher)]))))))), el("p", { class: "soft" }, "Tabellen er KI-ens forslag. Den er ikke et vedtatt krav.")),
      block("analysis", "De andre paragrafene som bestemmer dette i dag", "sak-paragrafer", GROUPS.map(([g, title, under]) => { const laws = ROLES.slice(1).flatMap(([role]) => c.laws.filter(l => l.group === g && l.role === role)), count = ROLES.slice(1).map(([role, , words]) => [laws.filter(l => l.role === role).length, words.toLowerCase()]).filter(([n]) => n);
        return laws.length ? el("details", { "data-in-full": "" }, el("summary", {}, el("strong", {}, title), " (" + listOf(count.map(([n, words]) => number(n) + " " + words)) + ")"), el("p", { class: "soft" }, under), el("ul", { class: "lab-effects" }, laws.map(lawLine))) : null; })),
      block("proposal", "En mulig rekkefølge", "sak-rekke", el("dl", { class: "decide-who" }, c.path.map(p => el("div", {}, el("dt", {}, p.when), el("dd", {}, claim(p.what, "forslag")))))),
      el("section", { class: "group" }, el("h2", { class: "small" }, "Dette er ikke med"), el("ul", {}, c.missing.map(m => el("li", {}, m))), el("p", { class: "soft" }, "Listen er laget av KI.", kiBeside(c), " Det kan mangle regler som også betyr noe.")),
      c.quoted.length ? groundsOf(c) : null];
  }
  // The line under the title: Lovdata, and every publisher the case quotes, once each.
  const sourcesOf = c => el("p", { class: "soft sources" }, "Kilder: ", outside("https://api.lovdata.no/", "Lovdata"), [...new Map(c.quoted.map(s => [s.publisher, s.url]))].map(([name, url]) => [" · ", outside(url, name)]), ". Resten er skrevet av KI (" + kiMade(c) + ") og er ikke validert.");
  // Why each publisher's words can be shown here, one line for each ground.
  const groundsOf = c => el("details", {}, el("summary", {}, "Hvorfor vi kan gjengi sitatene"), el("ul", {}, [...new Set(c.quoted.map(s => s.reuse_basis))].map(basis => el("li", {}, [...new Set(c.quoted.filter(s => s.reuse_basis === basis).map(s => s.publisher))].join(" · "), ": ", REUSE_GROUNDS[basis], "."))), el("p", { class: "soft" }, OUR_READING));
  const lineOf = c => el("li", {}, link("lab/sak/" + enc(c.case), c.title), el("div", {}, c.question), el("div", {}, el("span", { class: "tag draft merke-ki" }, "Skrevet av KI"), kiBeside(c)));
  // The way in from Lovlab's first page. Nothing when the build has no cases.
  async function wayIn() {
    const body = await api("/lab-cases").catch(notThere);
    return body && body.data.length ? el("section", { class: "group" }, el("h2", { class: "small" }, "Eller se et ferdig forslag"), el("ul", { class: "list" }, body.data.map(lineOf))) : null;
  }
  async function open(asked) {
    const movedOn = pageWatch();
    const body = await api("/lab-cases"), c = body.data.find(x => x.case === asked);
    if (movedOn()) return;
    visit("Lab: " + (c ? short(c.title, 40) : "saker"));
    show(trailBar(), el("p", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast")), el("p", { class: "crumbs" }, link("lab", "Lovlab"), c ? [" › ", link("lab/sak", "Saker")] : ""),
      el("h1", { class: "small" }, c ? c.title : "Saker i Lovlab"), asked && !c ? el("p", { class: "error" }, "Vi fant ikke saken i lenken. Velg en under.") : null,
      c ? [sourcesOf(c), el("p", { class: "lead" }, c.question), page(c)] : el("ul", { class: "list" }, body.data.map(lineOf)));
    foot(body);
  }
  return { open, wayIn, rowsWith, summary, over };
})();
