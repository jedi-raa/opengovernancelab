// ---- the issues a ministry should look at first: on its page and first on its workbench (ogl_publish.ministryissue) ----
// AI chose the issues, wrote why each matters and the ways to solve it, and tied each to its sources; the box says so. The order is a count of five signs that a
// reader can check: the sources stand under each issue, and a sign can be turned off, which puts the list in a new order here on the page. It is no score and no
// judgement of the ministry. What a source says stands in quotation marks or as its own figure; the rest is AI's, marked where it stands.
const ministryIssues = (() => {
  const FEWEST = 2, MOST = 10;
  // short stands on each issue; the long words stand by the switches and say when a sign counts.
  const SIGNS = [["audit", "Riksrevisjonen", "Riksrevisjonen har funnet det i en undersøkelse som gjelder departementet"], ["storting", "Stortinget", "Stortinget har bedt regjeringen gjøre noe med det, og vi har ikke funnet at det er ferdig"],
    ["money", "Utgifter", "Budsjettkapitlene eller postene saken hører til, er minst 5 prosent av departementets utgifter"], ["change", "Utvikling", "Et tall fra SSB har endret seg minst 5 prosent, eller ventes å gjøre det til 2035"],
    ["priority", "Eget mål", "Departementet tar det opp i sitt eget budsjettforslag"]];
  // The same signs, as the thing that was looked for and not found.
  const LACKS = { audit: "et funn fra Riksrevisjonen", storting: "et åpent vedtak fra Stortinget", money: "budsjettkapitler eller poster som til sammen er minst 5 prosent av departementets utgifter", priority: "et mål i departementets budsjettforslag",
    change: "et tall fra SSB som har endret seg minst 5 prosent, eller ventes å gjøre det til 2035" };
  const lacksOf = row => KEYS.filter(key => !row.signs.includes(key)).map(key => LACKS[key]);
  const TYPE = { utfordring: "Utfordring", mulighet: "Mulighet" }, KEYS = SIGNS.map(s => s[0]);
  const matterOf = row => "sak-" + row.issue;   // its place on the workbench (workbench_issue.js)
  const met = (row, on) => row.signs.filter(s => on.includes(s)).length;
  // The same rule as order() in ministryissue.py, for the signs the reader lets count.
  const order = (rows, on = KEYS) => [...rows].sort((a, b) => met(b, on) - met(a, on) || b.amount - a.amount || (a.issue < b.issue ? -1 : 1));
  const listed = (rows, on = KEYS) => order(rows, on).filter(r => met(r, on) >= Math.max(1, Math.min(FEWEST, on.length))).slice(0, MOST);
  const quote = words => "«" + words + "»", kroners = n => kroner(n / 1000);
  // What a source says, in its own words as the build found them there, or in plain words why they are missing (issue #1103).
  const wordsOf = said => said.passages.map(quote).join(" "), unread = said => NO_PROOF[said.no_proof] || "Vi mangler ordene fra kilden her.";
  const words = said => said.passages.length ? wordsOf(said) : [el("strong", {}, PROOF.none + ". "), unread(said)];
  const TYPED = " KI leste ordene der. Programmet som henter kildenes ord, spør ikke regjeringen.no, så ordene er ikke hentet på nytt.";
  const readOn = said => said.passages.length && said.read_on ? " (lest " + day(said.read_on) + ")" : "";
  const NOT_DONE = " skriver at rapporteringen om vedtaket ikke er avsluttet: ", LAWS = "KI har valgt lovene. Vi viser ikke hvilken paragraf valget bygger på.";
  const session = s => s.replace("-", "–");

  function auditSign(name, row, m) {
    const rows = (m.audits || []).filter(a => row.audits.includes(a.id) && a.conclusions.length);
    return rows.map(a => { const first = row.findings[a.id] || 0; return el("li", {}, el("strong", {}, "Riksrevisjonen fant: "), ministry.said(a.conclusions[first]), " ", outside(a.recommendation_url || a.document_url, a.title), " (" + ministry.auditName(a) + ").",
      a.conclusions.length > 1 ? el("details", {}, el("summary", {}, "Vis " + number(a.conclusions.length - 1) + " funn til"), el("ul", {}, a.conclusions.filter((c, i) => i !== first).map(c => el("li", {}, ministry.said(c))))) : null); });
  }
  function stortingSign(row) {
    const one = r => [words(r), " ", outside(r.url, "Vedtak " + r.number + " (" + session(r.session) + ")"), ", " + day(r.decided) + readOn(r) + ".", r.unfinished ? [" " + r.unfinished.ministry + NOT_DONE, words(r.unfinished), " ", outside(r.unfinished.url, r.unfinished.title), ", side " + r.unfinished.page + readOn(r.unfinished) + "."] : null];
    const [first, ...rest] = row.requests;
    return !first ? null : el("li", {}, el("strong", {}, "Stortinget har bedt om: "), one(first), rest.length ? el("details", {}, el("summary", {}, "Vis " + number(rest.length) + " vedtak til"), el("ul", {}, rest.map(r => el("li", {}, one(r))))) : null);
  }
  // What pays for the issue: a whole chapter, or the posts of it that are about the issue. A chapter without such a post pays mostly for other things and is not counted.
  const NO_POST = "Kapittelet betaler mest for annet. KI fant ingen egen post for saken, så beløpet teller ikke her.", postName = p => "post " + p.post + " " + p.title;
  function paid(row, m) {
    const chapters = m.budget ? m.budget.chapters.filter(c => row.chapters.includes(c.chapter)) : [], posts = row.posts || {};
    const counted = chapters.flatMap(c => posts[c.chapter] ? posts[c.chapter].map(post => ({ c, post, amount: post.amount })) : [{ c, post: null, amount: c.now }]);
    return { counted, others: chapters.filter(c => posts[c.chapter] && !posts[c.chapter].length), whole: counted.filter(x => !x.post).length };
  }
  function moneySign(row, m) {
    const { counted, others, whole } = paid(row, m), chapter = c => outside(c.url, "kapittel " + Number(c.chapter) + " " + c.chapter_title);
    return [counted.length ? el("li", {}, el("strong", {}, "Utgifter i " + m.budget.year + ": "), counted.map(({ c, post, amount }, i) => [i ? " · " : "", chapter(c), (post ? ", " + postName(post) : "") + ", " + kroners(amount)]),
        ". " + (counted.length > 1 ? "Til sammen " : "Det er ") + pct(row.share) + " av departementets utgifter. " + (whole > 1 ? "Kapitlene betaler også for annet." : whole ? (counted.length > 1 ? "Kapittelet uten post betaler" : "Kapittelet betaler") + " også for annet." : "")) : null,
      ...others.map(c => el("li", {}, el("strong", {}, "Betales også fra: "), chapter(c), (c.chapter_title.endsWith(".") ? " " : ". ") + NO_POST))];
  }
  function changeSign(row, m) {
    const at = Object.fromEntries((m.lines || []).map(l => [l.id, l]));
    return row.lines.filter(x => at[x.id]).map(x => { const l = at[x.id]; return el("li", {}, el("strong", {}, l.title + ": "), ministry.amountOf(l, x.value) + " i " + x.year + ". Endring fra " + x.from_year + ": " + signed(x.since, n => pct(n)) + ".",
      x.ahead_year ? " Fram til " + x.ahead_year + ": " + signed(x.until, n => pct(n)) + (l.kind === "right" ? ", etter SSBs framskriving. " : ". Det er vårt regnestykke, ikke en prognose. ") : " ", outside(l.url, "SSB, tabell " + l.table), ".", kiExact(x)); });
  }
  const prioritySign = row => !row.priority ? null : el("li", {}, el("strong", {}, "Departementet skriver selv: "), words(row.priority), " ", outside(row.priority.url, row.priority.title), ", side " + row.priority.page + " i PDF-en" + readOn(row.priority) + ".");

  // What a choice between plans rests on: AI's points, each with the figures and quotes under it. A figure is the source's own, or says how we worked it out.
  const factLine = f => el("li", {}, el("strong", {}, f.what + ": "), f.figure ? f.figure + ". " : "", f.how ? "Vårt regnestykke: " + f.how + ". " : [f.retold ? [kiTag("fakta"), " " + f.retold.text, kiBeside(f.retold), " "] : "", f.passages.length || f.no_proof ? [words(f), " "] : "", outside(f.url, f.publisher + ", " + f.title), (f.page ? ", side " + f.page + " i PDF-en" : "") + readOn(f), (f.also || []).map(a => [". Se også ", outside(a.url, a.title)]), ".", f.typed_in ? TYPED : "", kiExact(f), " "], f.note || "");
  const sources = row => !(row.sources || []).length ? null : [el("h4", {}, "Flere kilder bak teksten"), el("p", { class: "soft" }, "KI har brukt dem i begrunnelsen eller forslagene. De teller ikke som tegn."), el("ul", { class: "di-facts" }, row.sources.map(factLine))];
  const topics = row => !(row.topics || []).length ? null : [el("h4", {}, "Grunnlaget for valget"), el("p", { class: "soft" }, "KI har skrevet punktene og valgt kildene under hvert av dem."),
    row.topics.map(t => el("details", { class: "di-topic" }, el("summary", {}, t.title), el("div", { class: "d-in" }, t.points.map(p => [el("p", {}, kiTag(p.kind), " ", p.text), el("ul", { class: "di-facts" }, p.facts.map(factLine))]),
      t.lacks ? el("p", {}, kiTag("analyse"), " ", el("strong", {}, "Dette fant vi ikke: "), t.lacks) : null)))];

  function item(name, row, m, on, at) {
    const lacks = lacksOf(row), n = met(row, on);
    return el("li", {}, el("h3", {}, el("span", { class: "di-at", "aria-hidden": "true" }, at + ". "), row.title),
      el("p", { class: "di-signs" }, el("strong", {}, TYPE[row.type]), " · " + n + " av " + on.length + " tegn: " + SIGNS.filter(([key]) => row.signs.includes(key) && on.includes(key)).map(s => s[1]).join(", ")),
      el("p", {}, kiTag("analyse"), " ", row.why),
      el("details", { class: "di-more" }, el("summary", {}, "Se fakta og måter å løse det på"), el("div", { class: "d-in" },
        el("h4", {}, "Fakta som gjør at saken står her"), el("ul", { class: "di-facts" }, auditSign(name, row, m), stortingSign(row), moneySign(row, m), changeSign(row, m), prioritySign(row)),
        lacks.length ? el("p", { class: "soft" }, "Dette har vi ikke funnet for saken: " + andList(lacks) + ".") : null,
        el("h4", {}, "Måter å løse det på, fra ulike fag"), el("ul", { class: "ki-options" }, row.ways.map(w => el("li", {}, el("p", {}, kiTag("forslag"), " ", el("span", { class: "ki-field" }, w.field + ": "), el("strong", {}, w.what)),
          el("p", {}, el("strong", {}, "For: "), w.gives), el("p", {}, el("strong", {}, "Mot: "), w.costs), w.needs ? el("p", {}, el("strong", {}, "Dette må stemme: "), w.needs) : null))),
        sources(row), topics(row),
        row.laws.length ? el("p", {}, el("strong", {}, "Lover og regler det gjelder: "), row.laws.map((l, i) => [i ? " · " : "", link("document/" + enc(l.document_id), l.title)]), ". " + LAWS) : null)),
      el("p", { class: "go" }, link("arbeidsbenk/departement/" + enc(name) + "/" + enc(row.task === "kommunekrav" ? row.task : matterOf(row)), row.task === "kommunekrav" ? "Lag et oppdrag om krav til kommunene" : "Lag et notat eller et oppdrag om dette")));
  }

  // The box, or null when the build has no issue for the ministry. `m` is the answer of /v1/ministries/<name>.
  function draw(name, m) {
    const rows = m.issues || [];
    if (!rows.length || !kiMarked(rows[0]) || !listed(rows).length) return null;
    const list = el("ol", { class: "di-list" }), said = el("p", { class: "soft", role: "status" }), others = el("div", {}), on = new Set(KEYS), heading = el("h2", { id: "d-saker", tabindex: "-1" });
    const fill = () => {
      const count = KEYS.filter(k => on.has(k)), shown = count.length ? listed(rows, count) : [], rest = order(rows, count).filter(r => !shown.includes(r));
      list.replaceChildren(...shown.map((r, i) => item(name, r, m, count, i + 1)));
      said.textContent = !count.length ? "Velg minst ett tegn for å se listen." : count.length === KEYS.length ? "" : "Rekkefølgen teller nå " + number(count.length) + " av 5 tegn. Listen har " + number(shown.length) + (shown.length === 1 ? " sak." : " saker.");
      others.replaceChildren(...[rest.length && count.length ? el("details", {}, el("summary", {}, "Saker KI også så på (" + number(rest.length) + ")"), el("p", {}, "Disse har for få tegn, eller kom etter de " + MOST + " første."),
        el("ul", {}, rest.map(r => el("li", {}, r.title + " (" + met(r, count) + " av " + count.length + " tegn)")))) : null].filter(Boolean));
    };
    const first = listed(rows);
    heading.textContent = first.length === 1 ? "Saken å se på først" : "De " + number(first.length) + " sakene å se på først";
    fill();
    const box = key => { const input = el("input", { type: "checkbox", checked: "" }); input.addEventListener("change", () => { if (input.checked) on.add(key); else on.delete(key); fill(); }); return input; };
    return kiBlock("proposal", rows[0], { id: "d-ki-saker", about: "om saker for " + name, short: ["Forslag fra KI, " + kiMade(rows[0]) + ". [Ikke validert] Saker " + name + " bør se på først: ", ...first.map((r, i) => (i + 1) + ". " + r.title + " (" + r.signs.length + " av 5 tegn)")].join("\n") },
      heading, el("p", {}, "KI har valgt sakene, koblet kildene til dem og skrevet forslagene. Rekkefølgen er en telling: Jo flere av fem tegn vi finner i kildene, jo høyere står saken. Har to saker like mange, kommer den med de største utgiftene først."),
      el("details", { class: "di-rule" }, el("summary", {}, "Se de fem tegnene, og endre hva som teller"), el("fieldset", {}, el("legend", {}, "Tegn som teller"), SIGNS.map(([key, name_, words]) => el("label", {}, box(key), " ", el("strong", {}, name_ + ": "), words + "."))),
        el("p", { class: "soft" }, "En sak må ha minst to tegn. Et tegn viser hvem som har pekt på saken, ikke hvor viktig den er. Det er KI som har koblet kildene til sakene, og det kan være feil. Vi vet ikke hva departementet har gjort etterpå.")),
      said, list, first.length < MOST ? el("p", { class: "soft" }, "Listen har færre enn ti saker fordi vi ikke fant to tegn for flere.") : null, others);
  }
  return { draw, order, listed, matterOf, lacksOf, paid, postName, NO_POST, NOT_DONE, LAWS, TYPED, factLine, wordsOf, unread, SIGNS };
})();
