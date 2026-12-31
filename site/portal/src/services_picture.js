// ---- the services in one picture (issue #943; the owner, 27 December 2026: "Wheel plus Table") ----
// One dot for each service on the list. The wheel has the reader in the middle, the kommune nearest, then the fylkeskommune, and the state outermost,
// with one sector for each of twelve classes. The table has the same dots in a row for each class. The classes are groups of the fields the list
// already has, nothing is judged here, and a class nobody has a service in is still shown, so that a gap in the list is seen.
const SERVICE_CLASSES = [
  ["utdanning", "Utdanning", "Barnehage, skole og utdanning", ["Barnehage", "Skole og SFO", "Voksenopplæring og videregående", "Studier og utdanning"]],
  ["helse", "Helse", "Helse og omsorg", ["Helse og omsorg", "Helse og sykdom", "Funksjonsnedsettelse og hjelpemidler"]],
  ["familie", "Familie", "Barn, familie og sosial hjelp", ["Barnevern", "Sosiale tjenester og bolig", "Barn og familie", "Barn, unge og familie", "Gravferd og vigsel", "Dødsfall og arv"]],
  ["arbeid", "Arbeid", "Arbeid, trygd og pensjon", ["Arbeid og penger", "Pensjon"]],
  ["bolig", "Bolig", "Bolig, plan og eiendom", ["Plan, bygg og eiendom", "Bolig og eiendom"]],
  ["transport", "Transport", "Vei, bil og transport", ["Vei, parkering og transport", "Bil og førerkort"]],
  ["miljo", "Miljø", "Vann, avfall og miljø", ["Vann, avløp og avfall", "Miljø og helsevern"]],
  ["naering", "Næring", "Næring og landbruk", ["Næring og bevilling", "Landbruk, vilt og natur", "Starte og drive virksomhet"]],
  ["skatt", "Skatt", "Skatt og folkeregister", ["Eiendomsskatt", "Skatt og folkeregister"]],
  ["trygghet", "Trygghet", "Beredskap, forsvar og rettssaker", ["Brann og beredskap", "Tvist, klage og rettssak", "Forsvar og samfunnsplikter"]],
  ["innbygger", "Innbygger", "Pass, opphold, valg og innsyn", ["Demokrati og innsyn", "Faktura og digitale tjenester", "Integrering", "Pass, reise og ID", "Opphold og statsborgerskap"]],
  ["kultur", "Kultur", "Kultur, idrett og tilskudd", ["Kultur, idrett og frivillighet", "Tilskudd, priser og stipend"]],
];
const SERVICE_OTHER = ["andre", "Andre", "Andre tjenester", []];
// Who gives the service, from the reader and out. `has` says which count it is in, and a service two of them give is in both.
const SERVICE_GIVERS = [["kommune", "Kommunen", "--v-barnehage", t => !ofState(t) && t.level !== "fylkeskommune"], ["fylkeskommune", "Fylkeskommunen", "--v-helse", t => t.level.includes("fylkeskommune")], ["stat", "Staten", "--accent", ofState]];
const serviceClass = t => (SERVICE_CLASSES.find(c => c[3].includes(t.field)) || SERVICE_OTHER)[0], serviceRing = t => SERVICE_GIVERS.findIndex(g => g[3](t));   // the nearest of those who give it
const classesOf = rows => rows.some(t => serviceClass(t) === "andre") ? [...SERVICE_CLASSES, SERVICE_OTHER] : SERVICE_CLASSES;
const givenBy = rows => SERVICE_GIVERS.map(([, name, , has]) => [name.toLowerCase(), rows.filter(has).length]).filter(g => g[1]).map(([name, n]) => name + " " + number(n)).join(" · ");

const servicePicture = (() => {
  const W = 500, MID = 212, EDGE = 162, HOLE = 40, NARROW = 13, rad = degrees => degrees * Math.PI / 180;
  const VIEWS = [["Hjul", "Du i midten, tjenestene rundt", "Én prikk for hver tjeneste. Innerst kommunen, så fylkeskommunen, ytterst staten."], ["Tabell", "Hvem gir hva", "Én prikk for hver tjeneste, område for område."]];

  // The heading row of the table: the names are 18 high on a phone (.sv-name), and two lines of them have room without touching.
  const HEAD_ROW = 42, HEAD_LINE = 17;
  const HEADS = [["Kommunen"], ["Bare", "fylke"], ["Staten"]];   // over the columns of the table, in as many lines as each has room for

  // A sector is as wide as its class needs, and never so narrow that its name has no room. The dots are as large as the fullest sector lets them be.
  function wheel(rows) {
    const classes = classesOf(rows).map(c => c[0]), held = classes.map(c => rows.filter(t => serviceClass(t) === c)), spare = 360 - NARROW * classes.length, sectors = [];
    let from = -90 - (NARROW + spare * held[0].length / Math.max(1, rows.length)) / 2;
    held.forEach((own, k) => { const wide = NARROW + spare * (rows.length ? own.length / rows.length : 1 / classes.length); sectors.push({ id: classes[k], from, to: from + wide }); from += wide; });
    for (let step = 13; ; step -= .1) {
      const spots = new Map(), rings = []; let start = HOLE + step / 2;
      for (let w = 0; w < SERVICE_GIVERS.length; w += 1) {
        let end = start + step;
        held.forEach((all, k) => {
          const own = all.filter(t => serviceRing(t) === w), a = sectors[k], middle = rad((a.from + a.to) / 2);
          for (let i = 0, r = start; i < own.length; r += step * .95) {
            const room = Math.max(1, Math.floor((rad(a.to - a.from) * r - step) / step) + 1), here = Math.min(room, own.length - i);
            for (let j = 0; j < here; j += 1) { const t = middle + (j - (here - 1) / 2) * step / r; spots.set(own[i + j].id, [W / 2 + r * Math.cos(t), MID + r * Math.sin(t)]); }
            i += here; end = Math.max(end, r + step * .95);
          }
        });
        rings.push(end - step * .45); start = end + step * .5;
      }
      if (rings[2] <= EDGE || step < 4) return { spots, sectors, rings, r: step * .38, high: 2 * MID };
    }
  }
  function table(rows) {
    const columns = [[98, 20], [272, 6], [336, 20]], step = 8, spots = new Map(), lines = []; let y = HEAD_ROW;
    for (const [id] of classesOf(rows)) {
      const own = rows.filter(t => serviceClass(t) === id); let most = 1;
      columns.forEach(([x, many], w) => own.filter(t => serviceRing(t) === w).forEach((t, i) => { most = Math.max(most, Math.floor(i / many) + 1); spots.set(t.id, [x + (i % many) * step, y + 13 + Math.floor(i / many) * step]); }));
      const high = Math.max(28, 18 + most * step); lines.push({ id, y, high }); y += high;
    }
    return { spots, lines, columns, r: 3.1, high: y + 2 };
  }

  // What a key does with the areas: Enter and Space choose the area of the service that is pointed at (or the first), and again to let go of it; Page Up and
  // Page Down go from area to area. Null when the key is not about areas.
  function areaKey(key, ids, chosen, one) {
    const at = ids.indexOf(chosen);
    if (key === "Enter" || key === " ") return one ? serviceClass(one) : chosen || ids[0];
    if (key === "PageDown") return ids[(at + 1) % ids.length];
    return key === "PageUp" ? ids[at < 0 ? ids.length - 1 : (at - 1 + ids.length) % ids.length] : null;
  }

  // `chosen` is what the page has narrowed to: a class, or null. `inList(id)` is called when the reader chooses a class.
  function draw(rows, inList) {
    const classes = classesOf(rows), name = id => classes.find(c => c[0] === id), order = [...rows].sort((a, b) => classes.findIndex(c => c[0] === serviceClass(a)) - classes.findIndex(c => c[0] === serviceClass(b)) || serviceRing(a) - serviceRing(b));
    const ways = [wheel(rows), table(rows)], known = new Map(rows.map(t => [t.id, t])); let view = 0, chosen = null, one = null, fits = () => true;
    const nodes = new Map(order.map(t => [t.id, svg("circle", { class: "sv-dot" + (serviceRing(t) === 0 && t.level.includes("fylkeskommune") ? " both" : ""), style: "--c:var(" + SERVICE_GIVERS[serviceRing(t)][2] + ")" }, svg("title", {}, t.label))]));
    const under = svg("g", {}), over = svg("g", {}), ring = svg("circle", { class: "sv-ring", visibility: "hidden" });
    const drawing = svg("svg", { class: "sv-svg", tabindex: "0", role: "application", "aria-label": "Én prikk for hver tjeneste. Bruk piltastene for å gå fra tjeneste til tjeneste, Page Down og Page Up for å gå fra område til område, og Enter for å velge området eller slippe det. De samme tjenestene står i listene under." }, under, [...nodes.values()], ring, over);
    const title = el("h2", { class: "small", id: "tjeneste-bilde" }), sub = el("p", { class: "soft" }), says = el("div", { class: "sv-says", "aria-live": "polite" });
    const buttons = VIEWS.map(([word], i) => el("button", { type: "button", onclick: () => { view = i; lay(); } }, word));
    const words = (x, y, anchor, text, own) => svg("text", { x: x.toFixed(1), y: y.toFixed(1), "text-anchor": anchor, class: own }, text);

    function ground() {
      const way = ways[view];
      if (view === 0) {
        const at = (angle, r) => (W / 2 + r * Math.cos(rad(angle))).toFixed(1) + " " + (MID + r * Math.sin(rad(angle))).toFixed(1), out = way.rings[2] + 2;
        under.replaceChildren(...way.sectors.filter(a => a.id === chosen).map(a => svg("path", { class: "sv-on", d: "M" + at(a.from, HOLE - 6) + "L" + at(a.from, out) + "A" + out + " " + out + " 0 " + (a.to - a.from > 180 ? 1 : 0) + " 1 " + at(a.to, out) + "L" + at(a.to, HOLE - 6) + "Z" })),
          ...way.sectors.map(a => svg("path", { class: "sv-line", d: "M" + at(a.from, HOLE - 6) + "L" + at(a.from, out) })), ...way.rings.map((r, w) => svg("circle", { class: "sv-edge", cx: W / 2, cy: MID, r: r.toFixed(1), style: "--c:var(" + SERVICE_GIVERS[w][2] + ")" })),
          svg("path", { class: "sv-you", d: "M" + (W / 2 - 14) + " " + (MID + 18) + "a14 14 0 0 1 28 0zM" + (W / 2 - 8) + " " + (MID - 8) + "a8 8 0 1 0 16 0a8 8 0 1 0 -16 0z" }));
        over.replaceChildren(...way.sectors.map(a => { const middle = rad((a.from + a.to) / 2), side = Math.cos(middle), up = Math.sin(middle); const anchor = Math.abs(side) < .25 ? "middle" : side > 0 ? "start" : "end", room = name(a.id)[1].length * 9.8, x = W / 2 + (out + 9) * side;   // the name keeps inside the picture on a phone too
          return words(anchor === "end" ? Math.max(x, room) : anchor === "start" ? Math.min(x, W - room) : x, MID + (out + 9) * up + 5 + up * 6, anchor, name(a.id)[1], a.id === chosen ? "sv-name on" : "sv-name"); }));
      } else {
        under.replaceChildren(...way.lines.filter(l => l.id === chosen).map(l => svg("rect", { class: "sv-on", x: 0, y: l.y, width: W, height: l.high })), ...way.lines.map(l => svg("path", { class: "sv-line", d: "M0 " + l.y + "H" + W })));
        over.replaceChildren(...HEADS.flatMap((lines, w) => lines.map((line, i) => words(way.columns[w][0] - 4, HEAD_ROW - 9 - (lines.length - 1 - i) * HEAD_LINE, "start", line, "sv-name on"))), ...way.lines.map(l => words(1, l.y + 18, "start", name(l.id)[1], "sv-name on")));
      }
    }
    function mark() {
      for (const [id, node] of nodes) node.setAttribute("opacity", fits(known.get(id)) && (!chosen || serviceClass(known.get(id)) === chosen) ? "1" : ".13");
      const spot = one && ways[view].spots.get(one.id); ring.setAttribute("visibility", spot ? "visible" : "hidden");
      if (spot) { ring.setAttribute("cx", spot[0].toFixed(1)); ring.setAttribute("cy", spot[1].toFixed(1)); ring.setAttribute("r", (ways[view].r + 4).toFixed(1)); }
    }
    function tell() {
      if (one) { const law = one.legal_basis.find(b => b.in_build), giver = ofState(one) ? providedBy(one) : { kommune: "Kommunen", fylkeskommune: "Fylkeskommunen" }[one.level] || "Kommunen og fylkeskommunen";
        says.replaceChildren(el("h3", {}, link("service-type/" + enc(one.id), one.label)), el("p", {}, el("strong", {}, giver), " · " + name(serviceClass(one))[2]), one.result || one.purpose ? el("p", {}, el("span", { class: "soft" }, "Skrevet av KI: "), one.result || one.purpose, " ", notReviewed()) : "",
          el("p", {}, law ? ["Loven, valgt av KI: ", link("section/" + enc(law.section_id), docName(law.document_title, law.document_short_title) + " " + sectionName(law.section_number)), " ", notReviewed()] : "Vi har ikke funnet en paragraf for den ennå.")); }
      else if (chosen) { const own = rows.filter(t => serviceClass(t) === chosen), bodies = [...new Set(own.filter(ofState).map(providedBy))];
        says.replaceChildren(el("h3", {}, name(chosen)[2] + ": " + number(own.length) + (own.length === 1 ? " tjeneste" : " tjenester")), el("p", {}, givenBy(own) || "Vi har ingen på listen ennå."), bodies.length ? el("p", {}, "I staten: " + bodies.slice(0, 5).join(", ") + (bodies.length > 5 ? " og " + number(bodies.length - 5) + " til" : "") + ".") : "",
          el("button", { type: "button", class: "sv-back", onclick: () => choose(null) }, "Vis alle områdene")); }
      else says.replaceChildren(el("p", {}, el("strong", {}, "Trykk på en prikk eller et område.")), rows.some(t => t.level.includes(" og ")) ? el("p", { class: "soft" }, "En prikk med kant er en tjeneste både kommunen og fylkeskommunen gir.") : "");
    }
    function lay() {
      const way = ways[view]; drawing.setAttribute("viewBox", "0 0 " + W + " " + Math.ceil(way.high)); title.replaceChildren(VIEWS[view][1]); sub.replaceChildren(VIEWS[view][2]);
      buttons.forEach((b, i) => b.setAttribute("aria-pressed", String(i === view)));
      for (const [id, node] of nodes) { const [x, y] = way.spots.get(id); node.setAttribute("r", way.r.toFixed(2)); node.setAttribute("style", node.getAttribute("style").replace(/;transform.*$/, "") + ";transform:translate(" + x.toFixed(1) + "px," + y.toFixed(1) + "px)"); }
      ground(); mark();
    }
    function choose(id) { chosen = chosen === id ? null : id; one = null; ground(); mark(); tell(); inList(chosen); }
    function open(t) { one = t; mark(); tell(); }
    drawing.addEventListener("click", event => { const box = drawing.getBoundingClientRect(), scale = W / box.width, x = (event.clientX - box.left) * scale, y = (event.clientY - box.top) * scale, way = ways[view];
      let best = null, least = 12 * scale; for (const [id, [a, b]] of way.spots) { const far = Math.hypot(a - x, b - y); if (far < least && nodes.get(id).getAttribute("opacity") === "1") { least = far; best = known.get(id); } }
      if (best && least < Math.max(8, 6 * scale)) return open(best === one ? null : best);
      if (view === 1) { const l = way.lines.find(q => y >= q.y && y < q.y + q.high); return l ? choose(l.id) : undefined; }
      if (Math.hypot(x - W / 2, y - MID) < HOLE) return choose(null);
      const angle = Math.atan2(y - MID, x - W / 2) * 180 / Math.PI, a = way.sectors.find(q => [angle, angle + 360].some(d => d >= q.from && d < q.to)); if (a) choose(a.id); });
    drawing.addEventListener("keydown", event => { const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key]; if (event.key === "Escape") return one ? open(null) : choose(null); const area = areaKey(event.key, classes.map(c => c[0]), chosen, one); if (area) { event.preventDefault(); return choose(area); } const end = event.key === "Home" ? 0 : event.key === "End" ? -1 : null; if (!step && end === null) return; event.preventDefault();
      const here = order.filter(t => nodes.get(t.id).getAttribute("opacity") === "1"), at = here.indexOf(one); if (end !== null) { if (here.length) open(here.at(end)); return; } if (here.length) open(here[at < 0 ? 0 : (at + step + here.length) % here.length]); });
    lay(); tell();
    return { node: el("section", { class: "sv-picture not-in-note", "aria-labelledby": "tjeneste-bilde" }, title, el("div", { class: "sv-views", role: "group", "aria-label": "Velg visning" }, buttons), sub, el("p", { class: "sv-mark" }, el("span", { class: "tag draft merke-ki" }, "Laget av KI"), notReviewed()), drawing, says),
      // The page's own search and choice of who gives it dim the dots that do not fit. A search looks in every class.
      show(test, all) { fits = test; if (all && chosen) { chosen = null; ground(); } if (one && !test(one)) one = null; mark(); tell(); return chosen; } };
  }
  return { draw, wheel, table, areaKey, HEADS, HEAD_ROW, HEAD_LINE };
})();
