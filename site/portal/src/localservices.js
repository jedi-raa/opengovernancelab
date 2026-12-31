// ---- the kommune's own forms and local regulations (issues #276, #866, #867) ----
// The forms are Regel-IDE's work, made by AI and not validated: the mark stands with them. The regulations are Norsk Lovtidend's own
// words. What is not listed is said to be not found, never to be missing, and no regulation is said to apply today.
const REGELIDE_KOMMUNE_PAGE = "https://finnuro.github.io/regel-ide/kommunetjenester/";
const announcedLocally = r => /^LTII\/forskrift\/\d{4}-\d{2}-\d{2}-\d+$/.test(r.dokid || "") ? "https://lovdata.no/dokument/" + r.dokid : null;
const localRegulation = r => { const at = announcedLocally(r); return at ? outside(at, r.title) : r.title; };
function regelideKommuneMark(body) {   // who made it, said next to it (AGENTS.md rule 4)
  const p = (body.provenance || []).find(x => x.input === "regelide_kommune") || {};
  return el("p", {}, el("span", { class: "tag draft merke-ki" }, "Forslag fra KI"), notReviewed(), " ",
    el("span", { class: "soft" }, "Laget av KI hos Regel-IDE" + (p.as_of ? ", datert " + day(p.as_of) : "") + ". De oppgir ikke hvilken modell. ", outside(REGELIDE_KOMMUNE_PAGE, "Se listen hos Regel-IDE")));
}
// The links of a legal basis, each document once with its sections.
function lawLinks(bases) {
  const by = [...bases.reduce((m, b) => m.set(b.document_id, [...(m.get(b.document_id) || []), b]), new Map()).values()];
  return by.map((same, i) => [i ? "; " : "", link("document/" + enc(same[0].document_id), docName(same[0].document_title, same[0].document_short_title)),
    [...new Map(same.filter(b => b.section_number).map(b => [b.section_number, b])).values()].map(b => [" ", b.section_id ? link("section/" + enc(b.section_id), sectionName(b.section_number)) : sectionName(b.section_number)])]);
}
const lawWords = bases => bases.map(b => docName(b.document_title, b.document_short_title) + (b.section_number ? " " + sectionName(b.section_number) : "")).join("; ");

// One kommune: what it has a form for, and what it has made regulations on.
async function kommuneLocalView(code) {
  const movedOn = pageWatch();
  if (!/^\d{4}$/.test(code || "")) { location.replace("#kommune"); return; }
  const [whole, forms, rules, seen] = await Promise.all([api("/kommuner/" + code), api("/kommuner/" + code + "/service-forms").catch(notThere), api("/kommuner/" + code + "/local-regulations").catch(notThere), api("/kommuner/" + code + "/service-pages").catch(notThere)]);
  if (movedOn()) return;
  const name = whole.data.region_name, services = forms ? forms.data : [], rows = services.flatMap(s => s.forms.map(f => ({ ...f, service: s.service_type ? s.service_type.label : s.title, at: s.service_type && s.service_type.id, area: s.under_law ? s.area : "Kommunens egne ordninger" })));
  visit("Skjemaer og forskrifter: " + short(name, 20));
  const shown = seen ? seen.data : [], pages = shown.flatMap(s => s.pages.map(p => ({ ...p, service: s.label, at: s.id, area: s.field || "Andre tjenester" })));
  show(trailBar(), el("p", { class: "not-in-note" }, link("kommune/" + enc(code), "Tilbake til " + name)),
    el("p", { class: "overline" }, name), el("h1", { class: "small" }, "Tjenester, skjemaer og lokale forskrifter i " + name),
    el("p", { class: "lead" }, shown.length ? "KI har funnet " + number(shown.length) + (shown.length === 1 ? " tjeneste" : " tjenester") + " på kommunens egne nettsider. " : null, forms ? rows.length ? "Vi har lenker til " + number(rows.length) + (rows.length === 1 ? " skjema" : " skjemaer") + " for " + number(services.length) + (services.length === 1 ? " tjeneste. " : " tjenester. ")
      : "Vi har ingen lenker til skjemaer fra " + name + ". Det betyr ikke at kommunen ikke har noen. " : null,
      rules ? rules.data.length ? "Norsk Lovtidend har kunngjort " + number(rules.data.length) + (rules.data.length === 1 ? " forskrift" : " forskrifter") + " fra kommunen siden 2001. Den nyeste er fra " + day(rules.data[0].date) + "."
        : "Vi fant ingen forskrifter fra kommunen i Norsk Lovtidend siden 2001, med det navnet kommunen har i dag." : null),
    shown.length ? el("section", { class: "group", id: "l-tjenester", tabindex: "-1" }, el("h2", { class: "small" }, "Tjenester på kommunens nettsider"),
      el("p", {}, "KI (" + readBy(shown.map(s => ({ read_by: s.generated_by, read_on: s.written_on }))) + ") har lest sidene og koblet dem til tjenestene. ", notReviewed()),
      el("details", { class: "more" }, el("summary", {}, "Vis " + (shown.length === 1 ? "tjenesten" : "de " + number(shown.length) + " tjenestene")), dataTable("Sider der kommunen skriver om en tjeneste. Kommunen kan ha flere tjenester enn disse.", [
        { head: "Side hos kommunen", value: r => r.title, cell: r => outside(r.url, r.title) }, { head: "Tjeneste", value: r => r.service, cell: r => link("service-type/" + enc(r.at), r.service) }, { head: "Område", value: r => r.area }],
        pages, { id: "l-tjeneste", label: "Søk i tjenestene", hint: "f.eks. ledsagerbevis" })), caveats(seen)) : null,
    forms && rows.length ? el("section", { class: "group", id: "l-skjemaer", tabindex: "-1" }, el("h2", { class: "small" }, "Skjemaer"), regelideKommuneMark(forms),
      el("p", {}, "KI har koblet hvert skjema til en tjeneste. ", link("service-types", "Se alle tjenestene og paragrafene bak")),
      dataTable("Skjemaer på kommunens egne nettsider, slik Regel-IDE fant dem. Koblingen til tjenesten er ikke validert.", [
        { head: "Skjema", value: r => r.name, cell: r => outside(r.url, r.name) }, { head: "Tjeneste", value: r => r.service, cell: r => r.at ? link("service-type/" + enc(r.at), r.service) : r.service }, { head: "Område", value: r => r.area }],
        rows, { id: "l-skjema", label: "Søk i skjemaene", hint: "f.eks. barnehage" }), caveats(forms)) : null,
    rules && rules.data.length ? el("section", { class: "group", id: "l-forskrifter", tabindex: "-1" }, el("h2", { class: "small" }, "Lokale forskrifter"),
      el("p", {}, "Listen viser hva kommunen har kunngjort, også endringer. Den viser ikke hva som gjelder i dag. Åpne forskriften hos Lovdata for å se det."),
      dataTable("Forskrifter kunngjort i Norsk Lovtidend, de nyeste først", [
        { head: "Forskrift", value: r => r.title, cell: r => [localRegulation(r), r.changes ? el("div", { class: "soft" }, "Endrer en tidligere forskrift") : null] },
        { head: "Vedtatt", value: r => r.date, cell: r => day(r.date) },
        { head: "I kraft fra", value: r => r.date_in_force_raw, cell: r => (r.date_in_force_raw || "–").replace(/\d{4}-\d{2}-\d{2}/g, d => day(d)) },
        { head: "Hjemmel", value: r => lawWords(r.legal_basis), cell: r => r.legal_basis.length ? lawLinks(r.legal_basis) : "Finnes ikke i dataene våre" }],
        rules.data, { id: "l-forskrift", label: "Søk i forskriftene", hint: "f.eks. gebyr" }), caveats(rules)) : null,
    forms || rules || seen ? null : el("p", {}, "Dette bygget har verken tjenester, skjemaer eller lokale forskrifter."));
  foot(...(forms || rules || seen ? [forms, rules, shown.length ? seen : null].filter(Boolean) : [whole]));   // the sources of what the page shows, not of all the kommune's figures
}

// The block on a section's page.
function localRegulationsBlock(body) {
  const { total, shown } = body.page;
  return el("section", { class: "group", id: "liste-lokale", tabindex: "-1", "aria-label": "Lokale forskrifter gitt med hjemmel i paragrafen" },
    el("h3", {}, "Lokale forskrifter gitt med hjemmel i paragrafen (" + number(total) + ")"),
    el("p", {}, "Kunngjort i Norsk Lovtidend siden 2001, også endringer." + (total > shown ? " Her er de " + number(shown) + " nyeste." : "") + " Listen viser ikke hva som gjelder i dag."),
    el("ul", { class: "list" }, body.data.slice(0, 5).map(localRegulationItem)),
    body.data.length > 5 ? el("details", { class: "more" }, el("summary", {}, "Vis de " + number(body.data.length - 5) + " neste"), el("ul", { class: "list" }, body.data.slice(5).map(localRegulationItem))) : null, caveats(body));
}
const localRegulationItem = r => el("li", {}, localRegulation(r), el("div", { class: "soft" }, day(r.date), r.kommune_code ? [" · ", link("kommune-lokalt/" + enc(r.kommune_code), "Alt fra " + r.kommune_name)] : [r.applies_to ? " · Gjelder for " + r.applies_to : null, r.issued_by ? " · Fastsatt av " + r.issued_by : null]));
