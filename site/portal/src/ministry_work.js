// ---- work in a ministry and its agencies that automation and AI might ease: on its page (ogl_publish.ministrywork) ----
// How much work there is today is a source's figure and stands with its source. What could be freed is worked out for the shares AI assumed, low, middle and high.
// What SSB's share comes to stands by itself, as our sum. The place "enklere" is the whole box, so that the AI mark is in view. How it is worked out stands once, above the list, and every figure says "hvis", so that it is never read as measured, or as a saving in the budget.
const ministryWork = (() => {
  const share = n => String(n).replace(".", ",") + "\u00a0%";   // pct() would write 10,0, and the sign stays with its number
  const line = f => ministryIssues.factLine(f), lead = (words, t) => el("p", {}, kiTag("analyse"), " ", el("strong", {}, words), t);
  const first = f => "rundt " + f.assumed.mid.figure + " hvis " + share(f.assumed.mid.share) + " av tiden blir fri";
  // One part of the work: what it is today and the three results, in a list that reads the same on a phone.
  const result = (words, x) => el("li", {}, words + ", " + share(x.share) + ": rundt " + x.figure + ", lønnet med rundt " + x.worth_figure + " i året.");
  const part = f => el("li", {}, el("strong", {}, f.what + ": "), f.today + " i dag. ", el("ul", {}, result("Antakelsen til KI", f.assumed.mid), result("Lavt", f.assumed.low), result("Høyt", f.assumed.high)));
  // The share is SSB's, for one group; the years of work are our sum, and the line says so.
  const possible = f => el("li", {}, el("span", { class: "tag" }, "Vårt regnestykke"), " ", el("strong", {}, f.what + ": "), "rundt " + f.calculated.figure + ". " + share(f.calculated.share) + " er " + f.calculated.whose + ". Vi har brukt andelen på alle i denne gruppen.");
  function item(row) {
    return el("li", {}, el("h3", {}, row.title), el("p", { class: "di-signs" }, el("strong", {}, row.agency), " · " + (row.frees.length ? row.frees[0].what + ": " + first(row.frees[0]) : "ingen har telt hvor mye av arbeidet dette er")),
      el("p", {}, kiTag("forslag"), " ", row.what),
      el("details", { class: "di-more" }, el("summary", {}, "Se tallene, og hva som taler for og mot"), el("div", { class: "d-in" },
        el("h4", {}, "Fakta om arbeidet i dag"), el("ul", { class: "di-facts" }, row.facts.map(line)),
        row.frees.length ? [el("h4", {}, "Regnestykket"), el("p", {}, "Dette kan bli frigjort hvis andelen stemmer. Det kan også bli null."), el("ul", { class: "di-facts" }, row.frees.map(part)),
          el("h4", {}, "Regnet med SSBs andel, ikke målt"), el("p", {}, "SSB har beregnet andelen, og vi har regnet ut årsverkene. Det sier hva som kan være mulig, ikke hva som skjer. Andelen bygger på en språkmodells vurdering av hvilke oppgaver KI kan hjelpe med."), el("ul", { class: "di-facts" }, row.frees.map(possible))] : null,
        lead("For: ", row.gives), lead("Mot: ", row.against), lead("Dette må folk fortsatt gjøre: ", row.human), row.lacks ? lead("Dette vet vi ikke: ", row.lacks) : null)));
  }
  // The box, or null when the build has none for the ministry. `m` is the answer of /v1/ministries/<name>.
  function draw(name, m) {
    const rows = m.work || [];
    if (!rows.length || !kiMarked(rows[0])) return null;
    const { assumed } = rows[0];
    return kiBlock("proposal", rows[0], { id: "d-enklere", about: "om enklere arbeid for " + name, short: ["Forslag fra KI, " + kiMade(rows[0]) + ". [Ikke validert] Arbeid under " + name + " som kan bli enklere: ", ...rows.map(r => r.title + " (" + r.agency + ")" + (r.frees.length ? ": " + first(r.frees[0]) : ""))].join("\n") },
      el("h2", {}, "Arbeid som kan bli enklere med KI og automatisering"),
      el("p", {}, "KI har foreslått hvor departementet og etatene kan begynne. Hvor mye arbeid det er i dag, kommer fra kildene. Hvor mye som kan bli frigjort, er ikke målt."),
      el("p", {}, "Frigjort tid er ikke det samme som lavere utgifter. Den kan også gå til kortere kø eller bedre hjelp. Prisen på verktøyene er ikke trukket fra."),
      el("details", { class: "di-rule" }, el("summary", {}, "Slik har vi regnet"), lead("Antakelsen er " + share(assumed.shares.mid) + " av tiden, med et spenn fra " + share(assumed.shares.low) + " til " + share(assumed.shares.high) + ". ", assumed.basis), el("ul", { class: "di-facts" }, assumed.facts.map(line)),
        el("p", { class: "soft" }, "Rekkefølgen er ikke en rangering. Tallene kan ikke legges sammen, fordi arbeidet i en etat også er med i tallet for hele departementet.")),
      el("ol", { class: "di-list" }, rows.map(item)));
  }
  return { draw };
})();
