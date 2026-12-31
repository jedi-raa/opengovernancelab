// ---- the possible faults in one picture (issue #941): a triangle with one dot for each, the most serious at the top ----
// The numbers are the list's own. How serious a fault is and what can go wrong are AI's judgement, and the picture says so under itself.
// It never says how many people a fault reaches: that is not known.
const FAULT_HARMS = { case: ["En sak kan bli behandlet feil", "Den som følger teksten, kan gjøre noe annet enn det loven sier."], money: ["Feil beløp", "Noen kan regne med, få eller betale et galt beløp."],
  sanction: ["Uklart hva som gir straff eller gebyr", "Det går ikke tydelig fram hva som er forbudt, eller når noen må betale."], deadline: ["Frist, klage eller rett kan glippe", "Noen kan komme for sent, klage til feil sted eller bli værende for lenge."],
  unclear: ["Uklart hvilken regel som gjelder", "Den som skal følge regelen, finner ikke vilkåret eller unntaket den viser til."] };
const FAULT_COLOURS = { henvisning: "--accent", navn: "--v-barnehage", ordlyd: "--ghost", tall: "--v-helse", instruks: "--error", logikk: "--reg" };
const FAULT_LEVELS = [1, 2, 3], faultHarm = r => r.harm ? r.harm.kind : "";

// Where each dot stands. A level has as many dots as it has faults, in rows that grow towards the base, and the level under begins where the one above ends.
// Faults of one type stand together from the top of a level to its foot.
function faultDots(rows) {
  const dots = [], levels = {}, types = Object.keys(FAULT_TYPES).sort((a, b) => rows.filter(r => r.type === b).length - rows.filter(r => r.type === a).length), harms = Object.keys(FAULT_HARMS);
  let y = 8, wide = 0;
  for (const weight of FAULT_LEVELS) {
    const own = rows.filter(r => r.weight === weight), size = weight === 1 ? { step: 11, high: 9.4, r: 4.4 } : { step: 7, high: 6.1, r: 2.8 }, lines = [], from = y;
    let n = Math.floor(wide / size.step) + 1, left = own.length;
    while (left > 0) { lines.push(n); left -= n; n += 1; }
    for (let j = lines.length - 1; left < 0; j = j > 0 ? j - 1 : lines.length - 1) if (lines[j] > 1) { lines[j] -= 1; left += 1; }
    const at = [];
    for (const many of lines) { for (let j = 0; j < many; j += 1) at.push({ x: (j - (many - 1) / 2) * size.step, y, along: (j + .5) / many, r: size.r, weight }); y += size.high; }
    wide = Math.max(wide, Math.max(0, ...lines) * size.step);
    at.sort((a, b) => a.along - b.along || a.y - b.y);
    own.slice().sort((a, b) => types.indexOf(a.type) - types.indexOf(b.type) || harms.indexOf(faultHarm(a)) - harms.indexOf(faultHarm(b))).forEach((row, i) => dots.push({ ...at[i], row }));
    levels[weight] = { top: from - size.r, count: own.length };
    if (own.length) y += 9;
  }
  const width = wide + 8;
  return { dots: dots.map(d => ({ ...d, x: d.x + width / 2 })), levels, width, height: y };
}

function faultPicture(rows, inList) {
  const { dots, levels, width, height } = faultDots(rows), types = Object.keys(FAULT_TYPES).filter(t => rows.some(r => r.type === t)).sort((a, b) => rows.filter(r => r.type === b).length - rows.filter(r => r.type === a).length);
  const top = rows.filter(r => r.weight === 1), sorted = top.filter(r => r.harm), count = (key, value) => rows.filter(r => (key === "harm_kind" ? faultHarm(r) : r[key]) === value).length;
  let chosen = null, one = null;   // chosen: [key, value], one: a dot
  const buttons = [], button = (key, value, attrs, ...inside) => { const b = el("button", { type: "button", "aria-pressed": "false", ...attrs, onclick: () => choose(key, value) }, ...inside); buttons.push([key, value, b]); return b; };
  const ring = svg("circle", { r: 8, class: "fault-ring", visibility: "hidden" }), nodes = dots.map(d => svg("circle", { cx: d.x.toFixed(1), cy: d.y.toFixed(1), r: d.r, style: "fill:var(" + FAULT_COLOURS[d.row.type] + ")" }, svg("title", {}, faultPlace(d.row))));
  const drawing = svg("svg", { viewBox: "0 0 " + Math.round(width) + " " + Math.round(height), tabindex: "0", role: "application", "aria-label": "Trekant med én prikk for hver mulige feil. Bruk piltastene for å gå fra feil til feil. De samme tallene står på knappene." }, nodes, ring);
  const says = el("div", { class: "fault-says", "aria-live": "polite" });
  const harms = () => !sorted.length ? null : el("div", {}, el("h3", {}, "Hva kan gå galt?"), el("p", { class: "soft" }, "De " + number(top.length) + " som kan gi feil svar:"),
    el("div", { class: "fault-harms" }, Object.entries(FAULT_HARMS).map(([kind, [name]]) => [kind, name, count("harm_kind", kind)]).filter(h => h[2]).sort((a, b) => (a[0] === "unclear") - (b[0] === "unclear") || b[2] - a[2])
      .map(([kind, name, n]) => button("harm_kind", kind, { style: "--part:" + Math.round(100 * n / Math.max(...Object.keys(FAULT_HARMS).map(k => count("harm_kind", k)))) + "%" }, el("b", {}, number(n)), el("span", {}, name)))),
    top.length > sorted.length ? el("p", { class: "soft" }, number(top.length - sorted.length) + " er ikke sortert ennå.") : null);
  const back = () => el("button", { type: "button", class: "fault-back", onclick: () => choose(null) }, "Vis alle");
  const meaning = (key, value) => key === "weight" ? [FAULT_WEIGHTS[value], FAULT_WEIGHT_MEANS[value]] : key === "type" ? FAULT_TYPES[value] : FAULT_HARMS[value];
  function paint() {
    const fits = r => !chosen || (chosen[0] === "harm_kind" ? faultHarm(r) : r[chosen[0]]) === chosen[1], at = dots.find(d => one && d.row === one);
    nodes.forEach((node, i) => node.setAttribute("opacity", one ? (dots[i].row === one ? 1 : .35) : fits(dots[i].row) ? 1 : .15));
    ring.setAttribute("visibility", at ? "visible" : "hidden");
    if (at) { ring.setAttribute("cx", at.x.toFixed(1)); ring.setAttribute("cy", at.y.toFixed(1)); }
    for (const [key, value, b] of buttons) b.setAttribute("aria-pressed", String(Boolean(chosen && chosen[0] === key && chosen[1] === value)));
  }
  function tell() {
    for (let i = buttons.length - 1; i >= 0; i -= 1) if (buttons[i][0] === "harm_kind") buttons.splice(i, 1);   // drawn again below
    if (one) says.replaceChildren(el("h3", {}, faultPlace(one)), el("p", {}, faultSaid(one)), el("p", {}, el("strong", {}, "Hvorfor det betyr noe: "), one.why_nb), el("p", { class: "soft" }, FAULT_WEIGHTS[one.weight] + " · " + FAULT_TYPES[one.type][0] + " · " + FAULT_BASES[one.basis]),
      el("p", { class: "fault-next" }, link("mulige-feil/" + one.id.replace("rule-fault-", ""), "Se kilden og forslaget"), back()));
    else if (chosen) { const [key, value] = chosen, own = rows.filter(r => (key === "harm_kind" ? faultHarm(r) : r[key]) === value), [name, means] = meaning(key, value), first = own.filter(r => r.weight === 1).length, kommune = own.filter(r => r.mentions_kommune).length;
      says.replaceChildren(...[el("h3", {}, number(own.length) + " · " + name), el("p", {}, means), el("p", {}, key === "type" ? [el("strong", {}, number(first)), " kan gi feil svar. "] : null, el("strong", {}, number(kommune)), " gjelder kommuner."),
        el("p", { class: "fault-next" }, el("button", { type: "button", onclick: () => inList(key, String(value)) }, own.length === 1 ? "Vis den i listen" : "Vis de " + number(own.length) + " i listen"), back()), key === "harm_kind" || key === "weight" && value === 1 ? harms() : null].filter(Boolean)); }
    else says.replaceChildren(...[harms()].filter(Boolean));
  }
  function choose(key, value) { one = null; chosen = key === null || chosen && chosen[0] === key && chosen[1] === value ? null : [key, value]; tell(); paint(); }
  function open(i) { chosen = null; one = dots[i].row; tell(); paint(); }
  drawing.addEventListener("click", event => { const box = drawing.getBoundingClientRect(), scale = width / box.width, x = (event.clientX - box.left) * scale, y = (event.clientY - box.top) * scale;
    let best = -1, least = 14; dots.forEach((d, i) => { const far = Math.hypot(d.x - x, d.y - y) - (d.weight === 1 ? 2 : 0); if (far < least) { least = far; best = i; } });
    if (best < 0) choose(null); else open(best); });
  drawing.addEventListener("keydown", event => { const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key]; if (event.key === "Escape") return choose(null); if (!step) return; event.preventDefault(); const at = dots.findIndex(d => d.row === one); open(at < 0 ? 0 : (at + step + dots.length) % dots.length); });
  tell();
  return el("section", { class: "fault-picture not-in-note", "aria-labelledby": "feil-bilde" }, el("h2", { class: "small", id: "feil-bilde" }, number(rows.length) + " mulige feil, én prikk for hver"), el("p", { class: "soft" }, "Jo høyere opp, jo mer kan det skade. Trykk på et nivå, en type eller en prikk."),
    el("div", { class: "fault-triangle" }, drawing, el("div", { class: "fault-levels" }, FAULT_LEVELS.filter(w => levels[w].count).map(w => button("weight", w, { style: "--top:" + (100 * levels[w].top / height).toFixed(1) + "%" }, el("b", {}, number(levels[w].count)), FAULT_WEIGHTS[w])))),
    el("div", { class: "fault-types" }, types.map(t => button("type", t, { style: "--dot:var(" + FAULT_COLOURS[t] + ")" }, FAULT_TYPES[t][0] + " " + number(count("type", t))))), says,
    el("p", { class: "soft fault-by" }, "Hvor alvorlig en feil er" + (sorted.length ? ", og hva som kan gå galt," : ",") + " er vurdert av KI" + (faultBy(rows) ? " (" + faultBy(rows) + ")" : "") + ". ", notReviewed()));
}
