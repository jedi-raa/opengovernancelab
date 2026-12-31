// ---- what hangs together in the Twin (the owner, 27 December 2026) ----------------------------------------------------------
// One selection for the whole page: income, the pyramid, spending and the table. This part knows what a selection leads to and
// says it in words; it draws nothing in the picture. There are three kinds of link, and the page always says which one it is:
//   tied      an AI paired a law with a line of the state budget (/budget-ties). Unreviewed, and marked so.
//   ministry  the budget line and the law belong to the same ministry. Both are facts, but they do not say that one pays for the other.
//   above     the law an item rests on is tied, and not the item itself.
// Between income and spending there is no link at all: the budget does not say which income pays for what.
const twinLinks = (() => {
  let nodes = [], up = [], down = [], ministries = [], rows = { from: [], to: [] }, lines = [], ties = [], ready = false;
  const count = n => n.toLocaleString("nb-NO"), NAMES = { from: "income_group", to: "receiver" };
  const add = (map, key, n) => map.set(key, (map.get(key) || 0) + n), rowOf = (side, group) => rows[side].find(r => r.of.includes(group));

  // `model` is the pyramid's (points and ties), `river` the rows of the budget, `budget` and `pairs` the build's answers. Without the last two only the laws hang together.
  function read(model, river, budget, pairs, lost) {
    ({ nodes, up, down } = model); ministries = model.sides.map(s => s.whole); rows = river; ready = !lost && !!budget && rows.to.length > 0;
    lines = !ready ? [] : [["from", budget.income_lines], ["to", budget.spending_lines]].flatMap(([side, own]) => own.map(l => ({ ...l, side, row: rowOf(side, l[NAMES[side]]) })).filter(l => l.row && (l.now || l.before)));
    const at = new Map(nodes.map(n => [n.id, n.i]));
    ties = !ready ? [] : (pairs || []).filter(t => at.has(t.document_id)).map(t => { const side = t.side === "income" ? "from" : "to"; return { ...t, node: at.get(t.document_id), side, lines: lines.filter(l => l.side === side && l.chapter === t.budget_chapter && (!t.posts || t.posts.some(p => p.post === l.post))) }; }).filter(t => t.lines.length);
  }
  // Amount per row of the picture, from lines that are each counted once.
  const perRow = some => { const out = new Map(); for (const l of new Set(some)) { const key = l.side + ":" + l.row.id, o = out.get(key) || { row: l.row, now: 0, lines: [] }; o.now += l.now; o.lines.push(l); out.set(key, o); } return out; };
  const tiesOf = i => ties.filter(t => t.node === i);
  // The laws an item rests on, by one or two steps, that are tied to the budget.
  function above(i) { const seen = new Set(), next = [...up[i], ...up[i].flatMap(j => up[j])]; for (const j of next) if (nodes[j].layer === 0 && j !== i && tiesOf(j).length) seen.add(j); return [...seen]; }

  // What one selection leads to. `nodes`: strong points. `near`: points that are lit more weakly. `money`: rows, each with an amount and `weak`.
  // `sides`: ministries with the amount that ties them. `rests`: what the money rests on, for the words. `keep`: what the table shows.
  function of(sel) {
    const out = { nodes: new Set(), near: new Set(), money: new Map(), sides: new Map(), basis: null, ties: [], rests: [], keep: null };
    if (!sel) return out;
    const lit = (map, weak) => { for (const [key, o] of map) out.money.set(key, { ...o, weak }); };
    if (sel.kind === "punkt") {
      const i = nodes.findIndex(n => n.id === sel.id); if (i < 0) return out;
      out.nodes.add(i); for (const j of [...up[i], ...down[i]]) out.near.add(j);
      out.ties = tiesOf(i); out.basis = out.ties.length ? "tied" : null;
      if (out.ties.length) lit(perRow(out.ties.flatMap(t => t.lines)), false);
      else { out.rests = above(i); if (out.rests.length) { out.basis = "above"; out.ties = out.rests.flatMap(tiesOf); lit(perRow(out.ties.flatMap(t => t.lines)), true); }
        else if (nodes[i].m.length) { const own = lines.filter(l => l.side === "to" && nodes[i].m.some(m => ministries[m] === l.ministry)); if (own.length) { out.basis = "ministry"; lit(perRow(own), true); } } }
      out.keep = new Set([i, ...up[i], ...down[i]]);
    } else if (sel.kind === "departement") {
      const m = ministries.indexOf(sel.id); if (m < 0) return out;
      out.basis = "ministry"; out.sides.set(m, null); lit(perRow(lines.filter(l => l.ministry === sel.id)), false);
      out.keep = new Set(nodes.filter(n => n.side === m || n.m.includes(m)).map(n => n.i)); out.near = out.keep;
    } else if (sel.kind === "inntekt" || sel.kind === "utgift") {
      const side = sel.kind === "inntekt" ? "from" : "to", row = rows[side].find(r => r.id === sel.id); if (!row) return out;
      const own = lines.filter(l => l.row === row); out.money.set(side + ":" + row.id, { row, now: row.now, lines: own, weak: false, self: true });
      out.ties = ties.map(t => ({ ...t, lines: t.lines.filter(l => l.row === row) })).filter(t => t.lines.length); out.basis = out.ties.length ? "tied" : "ministry";
      for (const t of out.ties) out.nodes.add(t.node);
      for (const i of out.nodes) for (const j of down[i]) if (!out.nodes.has(j)) out.near.add(j);
      const pays = new Map(); for (const l of own) if (ministries.includes(l.ministry)) add(pays, ministries.indexOf(l.ministry), l.now);
      out.sides = new Map([...pays].filter(([, n]) => n > 0).sort((a, b) => b[1] - a[1]));
      out.keep = out.nodes.size ? new Set([...out.nodes, ...out.near]) : new Set(nodes.filter(n => n.m.some(m => out.sides.has(m))).map(n => n.i));
      if (!out.nodes.size) out.near = out.keep;
    } else if (sel.kind === "tema" || sel.kind === "syn") {
      const found = pyramidPerspectives.nodesAt(sel); out.nodes = found; out.keep = found; out.tied = [...found].filter(i => tiesOf(i).length);   // the laws among them that are tied to the budget: their money is shown when one of them is chosen
    } else if (sel.kind === "begge") for (const side of ["from", "to"]) for (const row of rows[side]) if (row.who === sel.id) out.money.set(side + ":" + row.id, { row, now: row.now, lines: [], weak: false, self: true });
    return out;
  }
  // What the reader's words are found in: names in the pyramid, and names in the budget, down to its single posts.
  function search(words) {
    const q = words.trim().toLowerCase(), has = s => String(s || "").toLowerCase().includes(q), own = [];
    if (q.length < 2) return null;
    const money = new Map();
    for (const side of ["from", "to"]) for (const row of rows[side]) if (has(row.title) || row.own.length > 1 && row.own.every(g => has(g.title))) money.set(side + ":" + row.id, { row, now: row.now, lines: [], weak: false });
    for (const l of lines) if (!money.has(l.side + ":" + l.row.id) && (has(l.chapter_title) || has(l.post_title) || l.row.own.some(g => g.id === l[NAMES[l.side]] && has(g.title)))) own.push(l);
    for (const [key, o] of perRow(own)) money.set(key, { ...o, weak: false });
    return { nodes: new Set(nodes.filter(n => has(n.name) || has(n.number)).map(n => n.i)), money };
  }

  // ---- in words ------------------------------------------------------------------------------------------------------------
  // The pairs behind one amount: the first is shown, and the rest are folded.
  const folded = some => some.length < 3 ? some : [some[0], el("details", {}, el("summary", {}, `Vis ${count(some.length - 1)} koblinger til`), some.slice(1))];
  const listed = names => names.join(", ").replace(/, ([^,]*)$/, " og $1"), many = (n, one, more) => count(n) + " " + (n === 1 ? one : more);
  const aiMarks = some => [...new Set(some.map(t => t.mark))].map(m => el("p", { class: "xnote" }, m));
  const goRow = (side, row, words) => el("button", { type: "button", class: "lnk", "data-rr": side + ":" + row.id }, words || row.title);
  const NONE = side => el("p", {}, "Ingen kjent kobling til " + (side === "from" ? "en inntekt" : "en utgift") + ".");
  const EARMARK = () => el("p", {}, "Budsjettet sier ikke hvilken inntekt som betaler hvilken utgift. Derfor lyser ingenting på den andre siden.");
  const sorted = () => el("p", { class: "xnote" }, "Hvem som får pengene, er sortert av KI. Ikke validert.");
  const placeOf = t => "Kapittel " + Number(t.budget_chapter) + (t.posts ? ", post " + listed(t.posts.map(p => String(p.post))) : "");
  // One side of the money, for a selection in the pyramid. Each row says the amount that is meant, and, where a law is tied, why.
  function moneyPart(side, d, { kr }) {
    const own = [...d.money.values()].filter(o => o.row.side === side).sort((a, b) => b.now - a.now), pairs = d.ties.filter(t => t.side === side), seen = new Set();
    if (!own.length) return [NONE(side)];
    const why = o => pairs.filter(t => t.lines.some(l => l.row === o.row)).map(t => { const again = seen.has(t.id); seen.add(t.id); const at = placeOf(t) + ": " + t.chapter_title; return el("small", {}, outside(t.lines[0].source_url, at), again ? "" : ". " + t.why); });
    const item = o => el("li", {}, goRow(side, o.row), " ", el("span", { class: "num" }, kr(o.now)), folded(why(o))), ul = el("ul", { class: "tlinks" }, own.slice(0, 6).map(item));
    const rest = own.slice(6), more = rest.length ? el("button", { type: "button", class: "btn" }, "Vis alle " + own.length) : null;
    if (more) more.addEventListener("click", () => { ul.append(...rest.map(item)); more.remove(); ul.children[6].querySelector("button").focus(); });
    return [ul, more, pairs.length ? aiMarks(pairs) : null, side === "to" ? sorted() : null];
  }
  const INTRO = {
    tied: null,
    above: d => `Koblingen gjelder ${listed(d.rests.map(i => nodes[i].name))}, som dette bygger på eller viser til. Den gjelder ikke dette dokumentet i seg selv.`,
    ministry: () => "Vi kjenner ingen direkte kobling til budsjettet. Det som lyser svakt, er alt departementet betaler ut. Det betyr ikke at pengene hører til akkurat dette." };
  const LOST = "Vi fikk ikke hentet koblingene til budsjettet nå. Det betyr ikke at de mangler.";
  const tiedWords = d => `${count(d.tied.length)} av ${many(d.nodes.size, "lov eller tjeneste", "lover og tjenester")} er koblet til budsjettet av KI (ikke validert).`;
  const layersOf = set => { const n = [0, 0, 0, 0]; for (const i of set) n[nodes[i].layer]++; return listed([[n[0], "lov", "lover"], [n[1], "forskrift", "forskrifter"], [n[2], "veiledning", "veiledninger"], [n[3], "tjeneste eller skjema", "tjenester og skjemaer"]].filter(([k]) => k).map(([k, a, b]) => many(k, a, b))) || "ingenting"; };
  const goNode = i => el("button", { type: "button", class: "lnk", "data-go": nodes[i].id }, nodes[i].name);
  // The card: income, law and spending in the order of the picture over it.
  function card(sel, d, words) {
    const { kr } = words, part = (title, ...own) => el("section", {}, el("h2", {}, title), own);
    if (!ready && sel.kind !== "tema" && sel.kind !== "syn") return [el("p", { class: "xnote" }, "Vi fikk ikke hentet koblingene til statsbudsjettet. Det betyr ikke at de mangler.")];
    if (sel.kind === "punkt" || sel.kind === "departement") {
      const intro = sel.kind === "punkt" && d.basis && INTRO[d.basis] ? el("p", { class: "tintro" }, INTRO[d.basis](d)) : null, around = new Set(d.keep); if (sel.kind === "punkt") for (const i of d.nodes) around.delete(i);
      return [intro, el("div", { class: "tparts" }, part("Kommer inn", moneyPart("from", d, words), sel.kind === "departement" && [...d.money.values()].some(o => o.row.side === "from") ? el("p", { class: "xnote" }, "Inntektene er de som står på departementets del av budsjettet. De går inn i den felles statskassen.") : null),
        part(sel.kind === "punkt" ? "Hva det henger sammen med" : "Regelverk og tjenester", el("p", {}, sel.kind === "punkt" ? "Rett over og under: " : "Ligger her: ", layersOf(around), "."), el("p", { class: "xnote" }, "Alle radene står i tabellen under.")),
        part("Går ut", moneyPart("to", d, words)))];
    }
    if (sel.kind === "inntekt" || sel.kind === "utgift") {
      const income = sel.kind === "inntekt", laws = [...d.nodes].map(i => { const own = d.ties.filter(t => t.node === i), sum = [...new Set(own.flatMap(t => t.lines))].reduce((n, l) => n + l.now, 0); return { i, own, sum }; }).sort((a, b) => b.sum - a.sum);
      const law = part("Lover som er koblet til pengene", laws.length ? [el("ul", { class: "tlinks" }, laws.map(l => el("li", {}, goNode(l.i), " ", el("span", { class: "num" }, kr(l.sum)), l.own.slice(0, 3).map(t => el("small", {}, outside(t.lines[0].source_url, placeOf(t) + ": " + t.chapter_title), ". " + t.why)), l.own.length > 3 ? el("small", {}, `og ${count(l.own.length - 3)} til. Velg loven for å se alle.`) : null))), aiMarks(d.ties), el("p", { class: "xnote" }, "Listen er ikke komplett. Flere lover kan gjelde.")]
        : el("p", {}, "Ingen kjent kobling til en lov. Tabellen viser det som ligger hos departementene."));
      const pays = part(income ? "Hvor inntekten står i budsjettet" : "Departementene som betaler", el("ul", { class: "tlinks" }, [...d.sides].slice(0, 6).map(([m, n]) => el("li", {}, el("button", { type: "button", class: "lnk", "data-tm": ministries[m] }, ministries[m]), " ", el("span", { class: "num" }, kr(n))))), d.sides.size > 6 ? el("p", { class: "xnote" }, `og ${count(d.sides.size - 6)} til med mindre beløp.`) : null, el("p", { class: "xnote" }, "Departementet er oppgitt i statsbudsjettet."), income ? null : sorted());
      return [el("div", { class: "tparts" }, law, pays, part(income ? "Går ut" : "Kommer inn", EARMARK()))];
    }
    if (sel.kind === "begge") return [];
    return [el("div", { class: "tparts" }, part("Lover og tjenester", el("p", {}, "Lyser i pyramiden: ", layersOf(d.nodes), "."), el("p", { class: "xnote" }, "KI har valgt hvilke som hører til. Ikke validert. Alle radene står i tabellen under.")),
      part("Penger inn og ut", !ready ? el("p", {}, LOST) : d.tied.length ? [el("p", {}, tiedWords(d) + " Velg en lov for å se pengene:"), el("ul", { class: "tlinks" }, d.tied.map(i => el("li", {}, goNode(i)))), aiMarks(d.tied.flatMap(tiesOf))] : el("p", {}, "Ingen kjent kobling til budsjettet.")))];
  }
  // One line for the strip over the picture: what is lit where.
  function said(sel, d) {
    if (!ready && ["punkt", "departement", "inntekt", "utgift"].includes(sel.kind)) return LOST;
    const side = s => [...d.money.values()].filter(o => o.row.side === s && !o.self), from = side("from").length, to = side("to").length, weak = [...d.money.values()].some(o => o.weak);
    if (sel.kind === "begge") return "Det som kommer inn og går ut, lyser på begge sider.";
    if (sel.kind === "inntekt" || sel.kind === "utgift") return (d.nodes.size ? `${many(d.nodes.size, "lov", "lover")} er koblet til pengene av KI (ikke validert)` : "Ingen kjent kobling til en lov") + `, og ${many(d.sides.size, "departement", "departementer")} har ${sel.kind === "inntekt" ? "inntekten" : "utgiften"} på sitt budsjett.`;
    if (sel.kind === "punkt" || sel.kind === "departement") return (from || to ? `${weak ? "Lyser svakt" : "Lyser"}: ${listed([from ? many(from, "inntekt", "inntekter") : "", to ? many(to, "utgift", "utgifter") : ""].filter(Boolean))}` + (d.basis === "tied" ? ", koblet av KI (ikke validert)." : d.basis === "above" ? ", gjennom loven det bygger på." : sel.kind === "punkt" ? ", fordi departementet er det samme. Ingen direkte kobling er kjent." : ", fra departementets budsjett.") : "Ingen kjent kobling til budsjettet.");
    return `${many(d.nodes.size, "lov eller tjeneste", "lover og tjenester")} lyser, valgt av KI (ikke validert). ` + (!ready ? LOST : d.tied.length ? `${count(d.tied.length)} av dem er koblet til budsjettet av KI (ikke validert). Velg en lov for å se pengene.` : "Ingen kjent kobling til budsjettet.");
  }
  return { read, of, search, card, said, layersOf, get there() { return ready; }, };
})();
