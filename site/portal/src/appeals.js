// ---- where to complain about a decision on a service: who decides, the time limit and where to send it (issue #571) ----
// KI read what the law says and wrote the answers; the law's own words are one press away. Three things are told apart in words, where they stand: what
// the law behind the service says itself, the general rule in forvaltningsloven, and what nobody can answer here. The last is never told as "you cannot complain".
const APPEAL_PARTS = [["body", "Hvem avgjør klagen?"], ["deadline", "Hvor lang tid har du?"], ["send_to", "Hvor sender du klagen?"]];
const APPEAL_UNREAD = { not_read: acts => "KI har ikke lest hva " + acts + " sier om klage ennå.", kommune_only: acts => "KI har lest " + acts + " for kommunens vedtak, ikke for statens.",
  state_only: acts => "KI har lest " + acts + " for statens vedtak, ikke for kommunens.", words_changed: () => "Teksten KI leste, er endret eller borte. Vi må lese den på nytt.",
  section_not_read: () => "Det er kommet en paragraf om klage som KI ikke har lest ennå.", outdated_reference: () => "Paragrafen viser til en regel som ikke finnes lenger. Derfor viser vi ikke svaret." };
const appealPlace = p => p.source ? el("span", {}, p.source.publisher + ": ", outside(p.source.url, p.source.title), " (lest " + day(p.source.read_on) + ")") : p.section_id ? link("section/" + enc(p.section_id), docName(p.document_title, p.document_short_title) + (sectionPart(p.section_number) ? "" : " " + sectionHead(p.section_number)))   // a decision to delegate has parts and no §: its name says enough
  : link("document/" + enc(p.document_id), docName(p.document_title, p.document_short_title));
const appealPlaces = passages => [...new Map(passages.map(p => [p.source ? p.source.url : p.section_id || p.document_id, p])).values()].flatMap((p, i) => [i ? ", " : "", appealPlace(p)]);
const appealActs = r => andList(r.documents.map(d => docName(d.document_title, d.document_short_title)));
function appealAnswer(a, r) {
  if (a.state === "unread") return [el("p", {}, el("strong", {}, "Vet ikke. "), APPEAL_UNREAD[a.reason](appealActs(r)), a.passages.length ? [" Se ", appealPlaces(a.passages), "."] : null)];
  if (a.state === "advice") return [el("p", {}, el("strong", {}, "Vårt råd (KI), ikke lovens ord: "), a.text), el("p", { class: "soft" }, "Rådet bygger på ", appealPlaces(a.passages), ".")];
  return [el("p", {}, a.text), el("p", { class: "soft" }, a.state === "general" ? "Den vanlige regelen. KI fant ingen egen regel i " + appealActs(r) + ". Se " : "Står i ", appealPlaces(a.passages), ".")];
}
const appealQuotes = answers => el("details", { class: "more not-in-note" }, el("summary", {}, answers.some(a => a.passages.some(p => p.source)) ? "Se ordene i kildene" : "Se lovens egne ord"),
  el("ul", { class: "list" }, [...new Map(answers.flatMap(a => a.passages).filter(p => p.quote).map(p => [p.quote, p])).values()].map(p => el("li", {}, appealPlace(p), ": «" + p.quote + "»"))));
function appealRule(r, rules) {
  const parts = r.no_appeal ? [r.no_appeal] : APPEAL_PARTS.map(([k]) => r[k]), notes = [r.instead, r.also].filter(Boolean), alike = parts.every(a => a.state === "unread" && a.reason === parts[0].reason);
  return el("div", { class: "appeal" }, r.about ? el("h3", {}, r.about) : rules.length > 1 ? el("h3", {}, (rules.some(x => x !== r && x.about && x.documents.some(d => r.documents.some(own => own.document_id === d.document_id))) ? "Andre vedtak etter " : "Vedtak etter ") + appealActs(r)) : null,
    r.no_appeal || alike ? appealAnswer(parts[0], r) : el("dl", { class: "facts" }, APPEAL_PARTS.map(([k, words]) => [el("dt", {}, words), el("dd", {}, appealAnswer(r[k], r))])),
    notes.map(a => appealAnswer(a, r)), [...parts, ...notes].some(a => a.passages.some(p => p.quote)) ? appealQuotes([...parts, ...notes]) : null);
}
// What the letter must say (forvaltningsloven § 27) is told as certain only for rules on an individual decision under an act KI has read. A rule with
// `instead` has its own words, and for an act nobody has read, or a service with no section, it is not known that forvaltningsloven holds.
const appealRead = r => r.documents.length && (r.no_appeal || APPEAL_PARTS.some(([k]) => r[k].state !== "unread")), appealUsual = r => appealRead(r) && !r.no_appeal && !r.instead;
function appealLetter(d) {
  const usual = d.rules.filter(appealUsual), all = usual.length === d.rules.filter(r => !r.no_appeal).length, unread = d.rules.some(r => !appealRead(r));
  if (!d.letter || (!usual.length && !unread)) return null;
  const start = !usual.length ? "Er vedtaket et enkeltvedtak etter forvaltningsloven, skal brevet si" : all ? "Brevet med vedtaket skal si" : "Brevet med et vedtak etter " + andList([...new Set(usual.map(appealActs))]) + " skal si";
  return el("p", {}, start + " hvordan du klager, og hvem du klager til (", appealPlace(d.letter), "). Følg brevet hvis det sier noe annet enn her.");
}
// The new law on administration is passed and not in force: said where the one in force is used.
const appealBeside = d => [appealLetter(d), d.coming_law && d.rules.some(r => appealUsual(r) || !appealRead(r)) ? el("p", { class: "soft" }, "Stortinget har vedtatt en ny ", link("document/" + enc(d.coming_law.document_id), "forvaltningslov"), ". Den gjelder ikke ennå, så reglene her er fra loven som gjelder nå.") : null];
function appealNode(d) {
  const head = el("h2", { class: "small" }, "Slik klager du på et vedtak"), known = d.rules.filter(r => r.documents.length), general = d.general.length ? [" Den vanlige regelen står i ", appealPlaces(d.general), "."] : null;
  if (!known.length) return el("section", { class: "group", id: "klage" }, head, el("p", {}, "Vi vet ikke hvilke klageregler som gjelder, for vi har ingen paragraf for tjenesten.", general, " Den gjelder bare hvis du har fått et enkeltvedtak, altså en avgjørelse om dine egne rettigheter eller plikter."), appealBeside(d));
  const unread = known.some(r => !r.no_appeal && APPEAL_PARTS.some(([k]) => r[k].state === "unread"));
  return kiBlock("summary", { ...known[0], mark: null }, { id: "klage", about: "om hvordan du klager på et vedtak", made: kiMakers(known) }, head,
    known.some(appealUsual) && known.every(r => r.no_appeal || appealUsual(r)) ? el("p", {}, "Dette gjelder når du har fått et enkeltvedtak, altså en avgjørelse om dine egne rettigheter eller plikter.") : null,
    known.map(r => appealRule(r, known)), unread && general ? el("p", {}, general, " Loven bak tjenesten kan ha egne regler.") : null, appealBeside(d));
}
// The block for one service; null when the build has no rules on complaints. A lost request says so and can be tried again.
async function appealBlock(id) {
  const body = await api("/service-types/" + enc(id) + "/appeal").catch(error => error && error.failed ? { failed: true } : null);
  if (!body) return null;
  if (body.failed) {
    const node = notFetched("reglene om klage", async () => { const now = await appealBlock(id); now ? node.replaceWith(now.node) : node.remove(); });
    return { node };
  }
  return { body, node: appealNode(body.data) };
}
