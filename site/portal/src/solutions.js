// ---- the solution catalogue: the services on one side, and what is made for each on the other ----
// It stands on the one list of services the portal has (/service-types). A solution is one of three: a prototype AI built, a form a public body has in
// Altinn, or a system. The ties are those the build already has; none is made here, and "none found" is never written as "none exists".
const SOLUTION_TYPES = { prototype: ["Prototype", "Prototyper", "laget av KI, med oppdiktede saker"], form: ["Skjema", "Skjemaer", "registrert av kommuner i Felles datakatalog"], system: ["System", "Systemer", "åpen kildekode, felles offentlige og kommersielle"] };
const SHOWN_FIRST = 3;   // solutions of one type on a line before the rest are folded
const formOwner = name => (name || "Organet er ikke oppgitt").replace(/^(\S+) follo\b/i, "$1 Follo");
// What the build knows: a part it lacks is left out, and a request that is lost fails the page as any other.
async function solutionSources() {
  const [demos, basis, previews] = await Promise.all(["/service-prototypes", "/build-basis", "/form-previews"].map(path => api(path).catch(notThere)));
  return { demos, basis, previews, previewOf: new Map((previews ? previews.data : []).flatMap(p => p.services.map(s => [s, p]))) };
}
function solutionsOf(t, known) {
  const demos = (known.demos ? known.demos.data : []).filter(d => d.service_type_id === t.id && kiMarked(d) && isDemoPath(d.path)), systems = (known.basis ? known.basis.data.solutions : []).filter(s => s.service_types.includes(t.id));
  return [...demos.map(d => ({ type: "prototype", title: d.title_nb, by: "Forslag fra KI, ikke validert", open: () => openDemoPreview(d) })),
    ...(t.registered_services || []).map(r => { const p = known.previewOf.get(r.id), by = formOwner(r.authority_name);
      return { type: "form", title: r.title, by, preview: p, page: r.catalogue_page, open: p ? () => openFormPreview(p.id, r.title, by) : null }; }),
    ...systems.map(s => ({ type: "system", title: s.title, by: s.owner, open: () => openSystem(s) }))];
}
// A solution with something to pop up is a button; a form without an open definition is a link to its page in Felles datakatalog.
const solutionChip = s => el("li", {}, s.open ? el("button", { type: "button", class: "chip " + s.type, "aria-haspopup": "dialog", onclick: s.open }, el("span", {}, s.title), el("span", { class: "unseen" }, ", "), el("small", {}, s.by))
  : el("div", { class: "chip " + s.type + " bare" }, outside(s.page, s.title), el("span", { class: "unseen" }, ", "), el("small", {}, s.by + ". Ingen forhåndsvisning")));
const ofType = (type, rows) => el("div", { class: "solgroup" },
    el("p", { class: "soltype " + type }, SOLUTION_TYPES[type][rows.length === 1 ? 0 : 1] + (rows.length > 1 ? " (" + number(rows.length) + ")" : "")), el("ul", { class: "chips" }, rows.slice(0, SHOWN_FIRST).map(solutionChip)),
    rows.length > SHOWN_FIRST ? el("div", {}, el("details", {}, el("summary", {}, "Vis " + number(rows.length - SHOWN_FIRST) + " til"), el("ul", { class: "chips" }, rows.slice(SHOWN_FIRST).map(solutionChip)))) : null);
const solutionGroups = list => el("div", { class: "solutions" }, Object.keys(SOLUTION_TYPES).map(type => [type, list.filter(s => s.type === type)]).filter(([, rows]) => rows.length).map(([type, rows]) => ofType(type, rows)));
// The same on a line of the catalogue: one column for each type, so that a gap is seen. On a phone the columns stand under each other and a gap takes no room.
const solutionCell = (list, type) => { const rows = list.filter(s => s.type === type); return rows.length ? ofType(type, rows) : el("p", { class: "soft solgap" }, el("span", { class: "unseen" }, SOLUTION_TYPES[type][0] + ": "), "Ingen funnet"); };
const tiedByAi = (types, known) => { const rows = types.flatMap(t => t.registered_services || []), systems = known.basis ? known.basis.data.solutions : [];
  return el("p", {}, notReviewed(), el("span", { class: "soft" }, "KI har koblet løsningene til tjenestene" + (rows.length || systems.length ? " (" + [rows.length ? "skjemaer: " + readBy(rows) : null, systems.length ? "systemer: " + writtenBy(systems) : null].filter(Boolean).join("; ") + ")" : "") + ". Ingen fagperson har kontrollert koblingene.")); };
// On the page of one service: the same solutions, above the rest.
async function solutionsBlock(t) {
  const known = await solutionSources().catch(error => { if (error && error.failed) return null; throw error; });
  if (!known) { const node = notFetched("løsningene for tjenesten", async () => node.replaceWith(await solutionsBlock(t))); return node; }
  const list = solutionsOf(t, known);
  return el("section", { class: "group", id: "losninger" }, el("h2", { class: "small" }, "Løsninger for tjenesten" + (list.length ? " (" + number(list.length) + ")" : "")),
    list.length ? [solutionGroups(list), tiedByAi([t], known)] : el("p", {}, "Ingen funnet ennå. Det betyr ikke at det ikke finnes noen."), el("p", {}, link("losninger", "Se løsninger for alle tjenestene")));
}
// The two ways to see the same list: the services, or the services with their solutions.
const servicesOrSolutions = here => el("nav", { class: "twoways not-in-note", "aria-label": "Tjenester eller løsninger" }, [["service-types", "Tjenester"], ["losninger", "Løsninger"]].map(([hash, words]) => { const a = link(hash, words); if (hash === here) a.setAttribute("aria-current", "page"); return a; }));
async function solutionsView() {
  const movedOn = pageWatch();
  const [body, known] = await Promise.all([api("/service-types"), solutionSources()]);
  if (movedOn()) return;
  visit("Løsninger");
  const rows = body.data.filter(t => !ofState(t)).map(t => ({ t, list: solutionsOf(t, known) })).sort((a, b) => a.t.label.localeCompare(b.t.label, "nb"));
  const have = rows.filter(r => r.list.length), none = rows.filter(r => !r.list.length), of = type => have.filter(r => r.list.some(s => s.type === type));
  const law = none.filter(r => r.t.legal_basis.some(b => b.role === "duty" || b.role === "right")), count = type => type === "form" ? new Set(have.flatMap(r => r.t.registered_services.map(s => s.id))).size : type === "system" ? (known.basis ? known.basis.data.solutions.length : 0) : have.flatMap(r => r.list).filter(s => s.type === type).length;
  const twice = have.filter(r => new Set(r.list.filter(s => s.type === "form").map(s => s.by)).size > 1), drawn = new Set(have.flatMap(r => r.t.registered_services.filter(s => known.previewOf.has(s.id)).map(s => s.id))).size;
  let type = "", text = "";
  const list = el("ul", { class: "solrows" }), said = el("p", { class: "soft count", role: "status" }), empty = el("ul", { class: "list columns" }), noneHead = el("h2", { class: "small", id: "uten-losning" }), head = el("div", { class: "solhead", "aria-hidden": "true" });
  const fold = el("details", { class: "solnone" }, el("summary", {}, noneHead), el("p", { class: "soft" }, "Det betyr ikke at det ikke finnes noen. Vet du om en, så si fra nederst på siden. De som loven gir en rett eller en plikt, står først."), empty);
  const choices = [["", "Alle", have.length], ...Object.keys(SOLUTION_TYPES).map(k => [k, SOLUTION_TYPES[k][0], of(k).length])].filter(([, , n]) => n);
  const buttons = choices.map(([key, words, n]) => { const b = el("button", { type: "button", "aria-pressed": String(key === type), onclick: () => { type = key; draw(); } }, words + " (" + number(n) + ")"); b.key = key; return b; });
  const field = el("input", { type: "search", id: "losning-sok", autocomplete: "off", placeholder: "For eksempel barnehage" });
  const draw = () => {
    const words = text.trim().toLowerCase(), fits = r => !words || [r.t.label, r.t.recipients, ...r.list.flatMap(s => [s.title, s.by])].join(" ").toLowerCase().includes(words);
    const seen = have.filter(r => fits(r) && (!type || r.list.some(s => s.type === type))), without = none.filter(fits);
    buttons.forEach(b => b.setAttribute("aria-pressed", String(b.key === type)));
    said.textContent = number(seen.length) + " av " + number(have.length) + " tjenester med en løsning";
    const types = type ? [type] : Object.keys(SOLUTION_TYPES), columns = "cols" + types.length;
    head.className = "solhead " + columns; head.replaceChildren(el("span", {}, "Tjeneste"), ...types.map(k => el("span", { class: "soltype " + k }, SOLUTION_TYPES[k][0])));
    list.className = "solrows " + columns;
    list.replaceChildren(...(seen.length ? seen.map(r => el("li", {}, el("div", { class: "solservice" }, el("h3", {}, link("service-type/" + enc(r.t.id), r.t.label)), r.t.recipients ? el("p", { class: "soft" }, "For: " + r.t.recipients) : null), types.map(k => solutionCell(r.list, k)))) : [el("li", {}, "Ingen løsninger passer.")]));
    if (words && without.length) fold.open = true;   // a search that finds a service shows it
    noneHead.textContent = "Ingen løsning funnet ennå (" + number(without.length) + ")";
    empty.replaceChildren(...[...without].sort((a, b) => law.includes(b) - law.includes(a)).map(r => el("li", {}, link("service-type/" + enc(r.t.id), r.t.label), law.includes(r) ? null : el("span", { class: "tag" }, namedOnly(r.t.legal_basis.map(b => b.role)) ? "hjemmel ifølge Regel-IDE" : "ingen rett eller plikt funnet i loven"))));
  };
  field.addEventListener("input", () => { text = field.value; draw(); });
  draw();
  show(trailBar(), el("p", { class: "overline" }, "Tjenester og løsninger"), el("h1", { class: "small" }, "Løsninger for hver tjeneste"), servicesOrSolutions("losninger"),
    el("p", { class: "lead" }, "Vi kjenner minst én løsning for " + number(have.length) + " av " + number(rows.length) + " tjenester. For " + number(none.length) + " har vi ikke funnet noen ennå."),
    known.demos ? caseworkLine(known.demos.data) : null,
    el("ul", { class: "solkey" }, Object.keys(SOLUTION_TYPES).filter(k => count(k)).map(k => el("li", {}, el("strong", { class: "soltype " + k }, number(count(k)) + " " + SOLUTION_TYPES[k][count(k) === 1 ? 0 : 1].toLowerCase()), el("span", { class: "unseen" }, ": "), el("span", { class: "soft" }, SOLUTION_TYPES[k][2])))),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Se på dette før dere bygger noe nytt"), el("ul", {},
      twice.length ? el("li", {}, twice.length === 1 ? "Én tjeneste har skjemaer fra mer enn én kommune: " : number(twice.length) + " tjenester har skjemaer fra mer enn én kommune. Kan dere bruke det samme? ", twice.slice(0, 4).map((r, i) => [i ? ", " : "", link("service-type/" + enc(r.t.id), r.t.label)]), twice.length > 4 ? " og " + number(twice.length - 4) + " til." : ".") : null,
      law.length ? el("li", {}, "For " + number(law.length) + " tjenester gir loven en rett eller en plikt, og vi har ikke funnet noen løsning. ", el("a", { href: "#losninger", onclick: event => { event.preventDefault(); fold.open = true; noneHead.scrollIntoView(); } }, "Se hvilke")) : null,
      count("form") ? el("li", {}, known.previews ? number(drawn) + " av " + number(count("form")) + " skjemaer kan forhåndsvises." + (drawn < count("form") ? " De andre har ingen åpen definisjon vi kunne lese." : " Trykk på et skjema for å se spørsmålene.") : "Forhåndsvisning av skjemaer er ikke hentet i denne utgaven av portalen.") : null)),
    tiedByAi(body.data, known),
    el("div", { class: "tablebar" }, el("label", { for: "losning-sok" }, "Søk i tjenester og løsninger", field), el("div", { class: "tabs", role: "group", "aria-label": "Vis bare én type løsning" }, buttons), said),
    head, list,
    el("section", { class: "group" }, fold),
    el("p", {}, link("build-basis", "Se systemene, katalogene og hva som trengs for å bygge hver tjeneste")), caveats(body, known.previews));
  foot(quotedOnly(body, []), known.previews, known.basis, known.demos);
}
