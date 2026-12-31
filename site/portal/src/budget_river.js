// ---- the state budget as a river (the owner, 26 December 2026) ------------------------------------------------------------
// The two sides of the Twin: where the state's money comes from on the left, and who gets it on the right, with the law pyramid
// between them (the owner, 27 December 2026: "Get it all in one page"). A band is as wide as its amount. Pressing a name tells
// explore.js, which lights what hangs together with it. The figures are the build's own
// (statebudget.py), and each krone is counted once, with the first who gets it, so the two sides are equal. That sorting is made by
// AI and is not checked, and the page says so. The picture is for the eye: every name in it is a button, and the panel has the same
// as tables. On a narrow screen the
// two sides are lists under the pyramid. It lives inside #xp (explore.js); its ids begin with "xp-r".
const budgetRiver = (() => {
  // The rows of the picture: one or more of the build's groups each. `who` ties what a group pays in to what it gets.
  const FROM = [
    { id: "people", title: "Folk betaler direkte", of: ["tax_people", "social_security"], who: "people" },
    { id: "buying", title: "Moms og avgifter", of: ["vat", "fees"] },
    { id: "employers", title: "Arbeidsgivere", of: ["employers"], who: "business" },
    { id: "companies", title: "Selskaper", of: ["tax_companies"], who: "business" },
    { id: "own", title: "Staten selv", of: ["returns", "other"] },
    { id: "fund", title: "Oljefondet", of: ["fund"] }];
  const TO = [
    { id: "pension", title: "Pensjonister", of: ["pension"], who: "people" }, { id: "sick", title: "Syke og uføre", of: ["sick"], who: "people" }, { id: "families", title: "Barnefamilier", of: ["families"], who: "people" },
    { id: "learning", title: "Arbeidssøkere og studenter", of: ["jobless", "students"], who: "people" }, { id: "home", title: "Strøm- og bostøtte", of: ["power", "housing"], who: "people" },
    { id: "kommuner", title: "Kommuner og fylker", of: ["kommuner"] }, { id: "hospitals", title: "Sykehus", of: ["hospitals"] }, { id: "care", title: "Leger, tannleger, medisin", of: ["care"] },
    { id: "schools", title: "Universiteter og skoler", of: ["schools"] }, { id: "state", title: "Politi, Nav og resten av staten", of: ["state"] }, { id: "defence", title: "Forsvaret", of: ["defence"] },
    { id: "roads", title: "Vei, bane og reiser", of: ["roads"] }, { id: "abroad", title: "Ukraina og andre land", of: ["abroad"] }, { id: "business", title: "Bedrifter og bønder", of: ["business", "farming"], who: "business" },
    { id: "rest", title: "Kultur, renter og andre", of: ["associations", "lenders", "others"] }];
  // Both ways for one group. `with`: what others pay too. `through`: what goes to services the group uses, and not to the group.
  const WHO = {
    people: { title: "Folk", pays: "Folk betaler inn direkte", gets: "Folk får rett fra staten", with: ["vat", "fees"], withWords: "Betales av både folk, bedrifter og andre", through: ["kommuner", "hospitals", "care", "schools"], throughWords: "Går til tjenester folk bruker",
      note: "Summene gjelder alle i landet samlet, ikke én person. Budsjettet sier ikke hvor mye av momsen og avgiftene folk betaler, og ikke hvem som bruker tjenestene." },
    business: { title: "Bedrifter og arbeidsgivere", pays: "Arbeidsgivere og selskaper betaler inn", gets: "Bedrifter og bønder får", with: ["vat", "fees"], withWords: "Betales av både folk, bedrifter og andre", through: [],
      note: "Arbeidsgivere er også kommuner, sykehus og organisasjoner. Budsjettet sier ikke hvor mye hver av dem betaler. Staten kjøper også varer og tjenester fra bedrifter. De kjøpene er ikke skilt ut i budsjettet." } };
  const $ = id => document.getElementById("xp-" + id), NS = "http" + "://www.w3.org/2000/svg", GATE = 16;
  const draw = (tag, more) => { const e = document.createElementNS(NS, tag); for (const key in more) e.setAttribute(key, more[key]); return e; };
  let box = null, paid = null, rows = { from: [], to: [] }, chosen = null, who = null, on = { from: true, to: true }, asked = null, lights = null, told = null, shape = null;
  let newest = null, base = null, timed = null;   // the build's own budget with its rows, and the one of the day the reader has gone to (twin_time.js)
  const { bn, change, key, kr, off, part, table, NOT_MORE, SOURCES } = pyramidMoney.words;
  const sum = (some, year) => some.reduce((all, r) => all + r[year], 0), all = year => sum(rows.to, year);

  // ---- the figures, and where each row stands --------------------------------------------------------------------------------
  function read(budget) {
    newest = paid = budget && (budget.receivers || []).length ? budget : null; chosen = who = asked = timed = null; sort(); base = rows;
  }
  function sort() {
    const made = (list, groups, side) => {
      const left = new Set(groups.map(g => g.id)), out = list.map(r => { const own = r.of.map(id => groups.find(g => g.id === id)).filter(Boolean); own.forEach(g => left.delete(g.id)); return { ...r, side, own }; });
      for (const id of left) { const g = groups.find(o => o.id === id); out.push({ id, title: g.title, of: [id], side, own: [g] }); }   // a group this page does not know yet stands by itself, so that nothing is left out
      return out.map(r => ({ ...r, before: sum(r.own, "before"), now: sum(r.own, "now") })).filter(r => r.now || r.before || timed);
    };
    rows = paid ? { from: made(FROM, paid.income.filter(g => g.counted), "from"), to: made(TO, paid.receivers, "to") } : { from: [], to: [] };
  }
  // What a row is called in the budgets before 2023, which had neither support to Ukraine nor support for the price of electricity.
  const THEN = { abroad: "Andre land", home: "Bostøtte" };
  // The budget of another year in the same picture, on one scale for all years, or null for the newest. `words`: whether what is written beside the picture follows too.
  function at(b, words) {
    if (!newest) return;
    const held = chosen && keyOf(chosen), own = (list, given) => list.filter(g => given.has(g.id)).map(g => { const [before, now, drawn] = given.get(g.id); return { ...g, before, now, drawn, note: b.year === newest.year ? g.note : null }; });
    if (!b && !timed) return;
    timed = b; paid = b ? { ...newest, year: b.year, year_before: b.before, income: own(newest.income, b.income), receivers: own(newest.receivers, b.receivers), balance: [] } : newest; sort();
    if (b) for (const r of rows.to) if (THEN[r.id] && b.year < 2023) r.title = THEN[r.id];
    if (held) chosen = [...rows.from, ...rows.to].find(r => keyOf(r) === held) || null;
    if (words) { if (chosen) row(chosen); else if (who) both(who); else overview(); }
    const legend = $("rtop").querySelector(".rkey"); if (legend) legend.replaceWith(legendOf()); paint();
  }
  const sizeOf = r => timed ? r.own.reduce((n, g) => n + g.drawn, 0) : r.now;   // in the first days of a year a band is on its way from the year before
  // The places in a wide picture. `k`: height for each krone, as large as the names leave room for. A row has room for its band or its name, the one that is larger.
  // The pyramid stands between the two gates, `mid` is its left edge and its width.
  function wide(W, H) {
    const total = Math.max(all("now"), sum(rows.from, "now"), timed ? timed.most : 0), within = (low, n, high) => Math.max(low, Math.min(high, n)), left = within(162, W * 0.135, 220), right = within(226, W * 0.17, 300), band = within(36, Math.min(W * 0.09, (W - 700) * 0.2), 200), head = 30;
    const need = (list, k, least) => list.reduce((n, r) => n + Math.max(sizeOf(r) * k, least), 0) + 3 * (list.length - 1), room = H - head - 6;
    let k = room / total; const newestNeeds = (list, least) => !timed || !base ? 0 : base[list].reduce((n, r) => n + Math.max(r.now * k, least), 0) + 3 * (base[list].length - 1);   // so that the scale is the same every year
    while (k > 1e-12 && (Math.max(need(rows.to, k, 34), newestNeeds("to", 34)) > room || Math.max(need(rows.from, k, 52), newestNeeds("from", 52)) > room)) k *= 0.98;
    const deep = (timed ? Math.max(rows.to.reduce((n, r) => n + sizeOf(r), 0), rows.from.reduce((n, r) => n + sizeOf(r), 0)) : total) * k, gates = [left + band, W - right - band - GATE], top = head + (room - deep) / 2;
    const stand = (list, least) => { const gap = (room - need(list, k, least)) / Math.max(1, list.length - 1) + 3; let y = head, at = top; return list.map(r => { const h = sizeOf(r) * k, slot = Math.max(h, least), p = { r, h, y: y + (slot - h) / 2, mid: y + slot / 2, slot, at }; y += slot + gap; at += h; return p; }); };
    return { k, deep, gates, top, left, right: W - right, W, mid: [gates[0] + GATE, gates[1] - gates[0] - GATE], from: stand(rows.from, 52), to: stand(rows.to, 34), H };
  }

  // ---- the picture ----------------------------------------------------------------------------------------------------------
  const colour = side => side === "from" ? "var(--inn)" : "var(--ut)";
  const keyOf = r => r.side + ":" + r.id, light = r => { const o = lights ? lights.get(keyOf(r)) || null : null; return o && timed && paid.year !== newest.year ? { ...o, now: r.now, weak: true } : o; };   // how much of a row is meant is known for the newest budget only
  // How much of a row is meant, from 0 to 1, and whether the tie is a weak one. Without a choice every row stands as it is.
  const lit = r => !lights || !!light(r), share = r => { const o = light(r); return o ? Math.max(0, Math.min(1, r.now ? o.now / r.now : 1)) : 0; };
  // The budgets before 2019 do not tell these apart: tax from companies stood with the tax people pay, and housing support with other posts.
  const LATE = 2019, mixed = r => !!timed && paid.year < LATE && ["companies", "home"].includes(r.id), unlike = r => !!timed && (!r.now || !r.before || mixed(r) || paid.year === LATE && ["companies", "home", "people"].includes(r.id));
  const amounts = r => mixed(r) ? r.id === "companies" ? "står under «Folk»" : "ikke skilt ut" : unlike(r) ? bn(r.now) : `${bn(r.before)} → ${bn(r.now)}`, grew = r => unlike(r) ? "" : ` (${change(r.now, r.before)})`;
  const meant = r => { const o = light(r); return o && o.now < r.now ? `${kr(o.now)} av ${bn(r.now)} mrd.` : null; };   // a part of the row
  // The band ends in a bar: filled for the amount in both years, striped for what is more than the year before, an empty dashed box for what is less.
  function bar(x, y, across, r, k) {
    const c = colour(r.side), out = []; if (timed) return [draw("rect", { x, y, width: across, height: Math.max(sizeOf(r) * k, 0.5), fill: c })];
    const same = Math.min(r.now, r.before) * k, more = (r.now - r.before) * k;
    out.push(draw("rect", { x, y, width: across, height: Math.max(same, 0.5), fill: c }));
    if (more > 0.4) out.push(draw("rect", { x, y: y + same, width: across, height: more, fill: `url(#xp-r${r.side})`, stroke: c, "stroke-width": 0.75 }));
    if (more < -0.4) out.push(draw("rect", { x: x + 0.5, y: y + same, width: across - 1, height: -more, fill: "none", stroke: c, "stroke-dasharray": "3 2" }));
    return out;
  }
  function stripes(side) {
    const p = draw("pattern", { id: "xp-r" + side, width: 6, height: 6, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" });
    p.append(draw("rect", { width: 6, height: 6, fill: "var(--bg2)" }), draw("rect", { width: 3, height: 6, fill: colour(side) })); return p;
  }
  function label(r, style, small) {
    const some = meant(r);
    return el("button", { type: "button", class: `rname ${r.side}${lit(r) ? lights ? " lit" : "" : " dim"}`, "data-rr": keyOf(r), "aria-pressed": String(chosen === r), style }, el("b", {}, r.title), el("span", {}, some || amounts(r) + grew(r)),
      small ? el("i", { class: "rmeter", "aria-hidden": "true" }, el("i", { style: `width:${r.now / Math.max(...rows[r.side].map(o => o.now)) * 100}%` }, el("i", { class: light(r) && light(r).weak ? "weak" : "", style: `width:${(lights ? share(r) : 1) * 100}%` }))) : null);
  }
  // Wide: names, a band for each and the two gates. Narrow: the two sides as lists beside each other, each row with a bar on one scale.
  function paint() {
    const stage = $("rstage"); if (!stage || !paid) return;
    const W = box.clientWidth, small = box.dataset.small === "1", H = box.clientHeight; if (!W) return;
    const held = document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.rr : null;   // the name that has the keyboard is drawn anew, and gets it back
    if (small) {
      shape = null; stage.replaceChildren(...[["from", "Kommer inn"], ["to", "Går ut"]].filter(([side]) => on[side]).map(([side, words]) => el("section", { class: "rlist " + side }, el("h2", {}, words, el("small", {}, ` ${bn(all("now"))} mrd. kr i ${paid.year}`, side === "to" ? ". Sortert av KI, ikke validert" : "")), rows[side].map(r => label(r, null, true)))));
    } else {
      const at = shape = wide(W, H), svg = draw("svg", { width: W, height: H, viewBox: `0 0 ${W} ${H}`, "aria-hidden": "true", focusable: "false" }), names = [], defs = draw("defs", {}); defs.append(stripes("from"), stripes("to")); svg.append(defs);
      const curve = (x, a, b, z, c, d) => { const m = (x + z) / 2; return `M${x} ${a}C${m} ${a} ${m} ${c} ${z} ${c}L${z} ${d}C${m} ${d} ${m} ${b} ${x} ${b}Z`; }, [g0, g1] = at.gates;
      const band = (p, x, z, from) => { const c = colour(p.r.side), [a, b] = from ? [p.y, p.at] : [p.at, p.y], part = share(p.r), o = light(p.r);
        svg.append(draw("path", { d: curve(x, a, a + p.h, z, b, b + p.h), fill: c, opacity: lights ? 0.12 : 0.42, "data-rr": keyOf(p.r) }));
        if (o) svg.append(draw("path", { d: curve(x, a, a + Math.max(1.5, p.h * part), z, b, b + Math.max(1.5, p.h * part)), fill: o.weak ? `url(#xp-r${p.r.side})` : c, opacity: o.weak ? 0.55 : 0.8, "data-rr": keyOf(p.r) }));
        if (timed && p.h > 1.5) for (let j = 0, n = Math.max(1, Math.min(5, Math.round(p.h / 12))); j < n; j++) { const f = p.h * (j + 0.5) / n, m = (x + z) / 2; svg.append(draw("path", { class: "rflow", d: `M${x} ${a + f}C${m} ${a + f} ${m} ${b + f} ${z} ${b + f}`, style: `--off:${j * 5}`, opacity: lights && !o ? 0.15 : 0.7 })); } };
      if (on.from) for (const p of at.from) { band(p, at.left, g0, true); svg.append(...bar(at.left - 10, p.y, 10, p.r, at.k)); names.push(label(p.r, `left:0;width:${at.left - 14}px;top:${p.mid - p.slot / 2}px;height:${p.slot}px`)); }
      if (on.to) for (const p of at.to) { band(p, g1 + GATE, at.right, false); svg.append(...bar(at.right, p.y, 10, p.r, at.k)); names.push(label(p.r, `left:${at.right + 14}px;right:0;top:${p.mid - p.slot / 2}px;height:${p.slot}px`)); }
      // Behind the pyramid the money is one: the budget does not say which income pays for what.
      svg.append(draw("rect", { x: g0 + GATE, y: at.top, width: g1 - g0 - GATE, height: at.deep, fill: "var(--ink)", opacity: 0.045 }), ...at.gates.map(x => draw("rect", { x, y: at.top, width: GATE, height: at.deep, rx: 3, fill: "var(--ink)" })));
      const gate = (x, words) => el("p", { class: "rgate up", style: `left:${x}px;width:${GATE}px;top:${at.top}px;height:${at.deep}px` }, words), said = bn(all("now")) + " mrd. kr";
      names.push(gate(g0, "Inn i statskassen: " + said), gate(g1, "Ut av statskassen: " + said), on.from ? el("p", { class: "rhead", style: `left:0;width:${at.left - 14}px;top:2px;text-align:right` }, "Kommer inn") : null, on.to ? el("p", { class: "rhead", style: `left:${at.right + 14}px;top:2px` }, "Går ut") : null);
      box.style.setProperty("--mid-left", at.mid[0] + "px"); box.style.setProperty("--mid-width", at.mid[1] + "px"); stage.replaceChildren(svg, ...names.filter(Boolean));
    }
    if (held) { const again = [...stage.querySelectorAll("button")].find(b => b.dataset.rr === held); if (again) again.focus({ preventScroll: true }); }
    for (const b of $("rtop").querySelectorAll(".pchip")) b.setAttribute("aria-pressed", String(on[b.dataset.rside]));
  }
  // Where a row's band meets the pyramid, from the top of the picture; null on a narrow screen, where there is no band.
  const meets = key => { if (!shape) return null; const [side, id] = key.split(":"), p = on[side] && shape[side].find(o => o.r.id === id); return p ? { side, y: p.at + Math.max(1.5, p.h * share(p.r)) / 2 } : null; };

  // ---- in words --------------------------------------------------------------------------------------------------------------
  const wrote = by => ` (${by.generated_by.model} ${by.generated_by.version}, ${by.written_on.split("-").reverse().join(".")}). Ikke validert.`;
  const sorting = () => el("p", { class: "xnote" }, "Hver krone er talt én gang, hos den som får den først. Kommunene og sykehusene bruker for eksempel pengene videre på skole, omsorg og behandling. KI har sortert utgiftene etter hvem som får dem", wrote(paid.receivers_by));
  const noted = g => g.note ? el("p", { class: "xnote" }, el("b", {}, g.title + ": "), g.note.text, " ", g.note.links.map((l, k) => [k ? " · " : "", outside(l.url, l.words)]), " Skrevet av KI" + wrote(g.note)) : null;
  const press = (r, words) => el("button", { type: "button", class: "lnk", "data-rr": r.side + ":" + r.id }, words || r.title);
  const show = (...parts) => $("rpanel").replaceChildren(...parts.flat(Infinity).filter(p => p !== null && p !== undefined && p !== false));
  const title = words => el("h2", { id: "xp-rname", tabindex: "-1" }, words);
  const moved = (now, before) => `${kr(Math.abs(now - before))} ${now < before ? "mindre" : "mer"}`;
  const step = r => r.now - r.before, largest = (list, sign) => list.reduce((a, b) => sign * step(b) > sign * step(a) ? b : a);
  function overview() {
    chosen = who = null;
    if (timed && !paid.year_before) { show(title("Budsjettet for " + paid.year), el("p", {}, `Staten skulle bruke ${kr(all("now"))} i ${paid.year}. Det er det første budsjettet vi har.`), SOURCES()); return; }
    const now = all("now"), before = all("before"), up = largest(rows.to, 1), down = largest(rows.from, -1), fund = paid.income.find(g => g.id === "fund"), oil = paid.income.find(g => g.id === "petroleum"), field = (paid.balance || []).find(b => b.year === paid.year);
    show(title(`Budsjettet: ${paid.year_before} og ${paid.year}`),
      el("p", {}, `Staten skal bruke ${kr(now)} i ${paid.year}. Det er ${moved(now, before)} enn i ${paid.year_before}.`),
      on.to && step(up) > 0 ? el("p", {}, "Den største økningen går til ", press(up), `: ${moved(up.now, up.before)}.`) : null,
      on.from && fund ? el("p", {}, `Oljefondet dekker ${part(fund.now, now)} av utgiftene, ${moved(fund.now, fund.before)} enn i ${paid.year_before}.`) : null,
      on.from && step(down) < 0 ? el("p", {}, "Den største nedgangen i inntektene: ", press(down), ` (${moved(down.now, down.before)}).`, down.own.some(g => g.note) ? " Trykk på navnet for å lese hva nedgangen betyr, og hva den ikke betyr." : "") : null,
      el("p", {}, "Trykk på et navn for å se hva pengene består av. Eller se begge veier for én gruppe:"), el("div", { class: "rwho" }, Object.keys(WHO).map(id => el("button", { type: "button", class: "btn", "data-rwho": id }, WHO[id].title))), SOURCES(),
      on.from ? [el("h3", {}, "Inntekter"), el("p", { class: "xnote" }, `Milliarder kroner. Andel er delen av alt som kommer inn i ${paid.year}.`), table("Fra", rows.from.map(r => [press(r), r.before, r.now, part(r.now, sum(rows.from, "now"))]), [["Alle inntekter", sum(rows.from, "before"), sum(rows.from, "now"), "100\u00a0%"]])] : null,
      on.to ? [el("h3", {}, "Utgifter"), el("p", { class: "xnote" }, `Milliarder kroner. Andel er delen av alle utgiftene her i ${paid.year}.`), table("Til", rows.to.map(r => [press(r), r.before, r.now, part(r.now, now)]), [["Alle utgifter", before, now, "100\u00a0%"]]), sorting()] : null,
      el("h3", {}, "Hva er ikke med?"), el("p", { class: "xnote" }, `Lån, og det staten setter inn i oljefondet.${oil ? ` Inntektene fra olje og gass, ${kr(oil.now)} i ${paid.year}, går inn i oljefondet.` : ""}${field && field.petroleum_spending ? ` Av dem går ${kr(field.petroleum_spending)} først til statens egne oljefelt. Den utgiften er med i summen i pyramiden, men ikke her.` : ""}`),
      off().map(b => el("p", { class: "xnote" }, `Tallene for ${b.year} går ikke opp: inntekter og utgifter skulle vært like store. Noe mangler i det vi har hentet.`)),
      el("p", { class: "xnote" }, "Budsjettet sier ikke hvilken inntekt som betaler hvilken utgift. " + NOT_MORE));
  }
  // The posts one row is made of, asked for the first time a reader opens one. Each year's amount has the link to where it was read.
  function parts(r) {
    if (paid.year !== newest.year) return el("p", { class: "xnote" }, `Postene viser vi bare for ${newest.year_before} og ${newest.year}.`);
    const inside = el("div", {}, el("p", { class: "xnote", role: "status" }, "Henter …"));
    const fill = () => { asked = asked || api("/state-budget"); asked.then(answer => {
      const from = r.side === "from", own = answer.data[from ? "income_lines" : "spending_lines"].filter(l => r.of.includes(from ? l.income_group : l.receiver)), whole = own.length > 14, held = new Map();
      for (const l of own) { const at = whole ? l.chapter : l.chapter + "." + l.post, o = held.get(at) || { words: whole || own.filter(k => k.chapter === l.chapter).length === 1 ? l.chapter_title : l.chapter_title + ": " + l.post_title.split(",")[0], url: null, was: null, before: 0, now: 0 }; o.url = o.url || (l.now ? l.source_url : null); o.was = o.was || l.source_url_before; o.before += l.before; o.now += l.now; held.set(at, o); }
      const list = [...held.values()].filter(o => o.now || o.before).sort((x, y) => y.now - x.now || y.before - x.before), link = (url, words) => url ? outside(url, words) : words, item = o => el("li", {}, o.words, el("small", {}, link(o.was, `${paid.year_before}: ${kr(o.before)}`), " · ", link(o.url, `${paid.year}: ${kr(o.now)}`))), ul = el("ul", { class: "psources" }, list.slice(0, 10).map(item)), more = el("button", { type: "button", class: "btn" }, "Vis alle " + list.length);
      more.addEventListener("click", () => { ul.append(...list.slice(10).map(item)); more.remove(); (ul.children[10].querySelector("a") || ul).focus(); });
      inside.replaceChildren(ul, ...(list.length > 10 ? [more] : []));
    }).catch(() => { asked = null; inside.replaceChildren(notFetched("postene i budsjettet", fill)); }); };
    fill(); return inside;
  }
  // One row of the picture.
  function row(r) {
    chosen = r; who = null;
    const from = r.side === "from";
    show(el("div", { class: "plead" }, title(r.title), el("p", { class: "kind" }, from ? "Inntekt i statsbudsjettet" : "Utgift i statsbudsjettet"), saidOf(r),
      el("p", {}, el("button", { type: "button", class: "btn pri", "data-rmore": "1" }, "Se alle detaljer og kilder"))),
      r.who ? el("p", {}, el("button", { type: "button", class: "btn", "data-rwho": r.who }, `Se begge veier: ${WHO[r.who].title.toLowerCase()}`)) : null, from ? null : sorting());
  }
  const saidOf = r => unlike(r) ? el("p", {}, mixed(r) ? `Budsjettet for ${paid.year} skiller ikke ut dette.` + (r.id === "companies" ? " Skatten fra selskaper står under «Folk betaler direkte»." : "") : `${kr(r.now)} i ${paid.year}. Vi har ikke tall å sammenligne med for året før.`) : el("p", {}, `${kr(r.now)} i ${paid.year}, mot ${kr(r.before)} i ${paid.year_before}. Endringen er ${change(r.now, r.before)}. Det er ${part(r.now, all("now"))} av ${r.side === "from" ? "alt som kommer inn" : "utgiftene"}.`);
  // Everything about one row, for the window: what it is, what it is made of, what it hangs together with (`ties`, from twin_links.js), and the sources.
  function whole(ties) {
    if (who) { const shown = [...bothWays(who)].flat(Infinity).filter(n => n && n.id !== "xp-rname"); exploreView.window(WHO[who].title + ": inn og ut", shown, null, true); return; }
    if (!chosen) return;
    const r = chosen, paysToo = { kommuner: "Kommunene", hospitals: "Sykehusene" }[r.id];
    exploreView.window(r.title, [saidOf(r), r.own.map(g => el("p", {}, r.own.length > 1 ? el("b", {}, g.title + ": ") : null, g.what)), r.own.map(noted),
      paysToo ? el("p", {}, `${paysToo} betaler også arbeidsgiveravgift til staten. Budsjettet sier ikke hvor mye.`) : null,
      el("h2", {}, "Hva det henger sammen med"), ties, el("h2", {}, "Hva det består av"), parts(r),
      el("h2", {}, "Kilder"), el("p", { class: "xnote" }, "Lenken på hvert beløp går til Stortingets vedtak, eller til DFØs statsregnskap, der hele datasettet kan lastes ned. Tallene er det Stortinget vedtok, ikke det som faktisk ble betalt."), SOURCES(), r.side === "from" ? null : sorting()], null, true);
  }
  // One group both ways: what it pays in and what it gets, on one scale. The two are not subtracted: the budget does not say who bears a tax or uses a service.
  function both(id) {
    chosen = null; who = id;
    show(bothWays(id), el("p", {}, el("button", { type: "button", class: "btn pri", "data-rmore": "1" }, "Åpne i et større vindu")));
  }
  function bothWays(id) {
    const w = WHO[id], pays = rows.from.filter(r => r.who === id), gets = rows.to.filter(r => r.who === id), pick = (list, ids) => ids.map(i => list.find(g => g.id === i)).filter(Boolean), shared = pick(paid.income, w.with), through = pick(paid.receivers, w.through);
    const own = pays.flatMap(r => r.own), got = gets.flatMap(r => r.own), most = Math.max(...[...own, ...shared, ...got, ...through].flatMap(g => [g.now, g.before]));
    const bars = (list, side, open) => el("ul", { class: "rbars " + side + (open ? " open" : "") }, list.map(g => el("li", {}, el("span", {}, g.title), el("span", { class: "num" }, amounts(g)), el("i", { "aria-hidden": "true" }, el("i", { style: `width:${g.now / most * 100}%` }), el("u", { style: `left:${g.before / most * 100}%` })))));
    const half = (words, side, list, more, moreWords) => [el("h3", {}, words), el("p", { class: "rtotal" }, el("b", {}, kr(sum(list, "now"))), ` i ${paid.year}, mot ${kr(sum(list, "before"))} i ${paid.year_before}`), bars(list, side), more.length ? [el("p", { class: "xnote" }, moreWords + ":"), bars(more, side, true)] : null];
    return [title(w.title + ": inn og ut"), half(w.pays, "from", own, shared, w.withWords), half(w.gets, "to", got, through, w.throughWords),
      el("p", { class: "xnote" }, `Milliarder kroner. Søylen er ${paid.year}, og streken er ${paid.year_before}. Alle søylene har samme målestokk. Stiplede søyler er ikke med i summen.`), el("p", {}, w.note), own.map(noted), sorting(), SOURCES()];
  }

  // ---- what the reader does, and what explore.js asks for --------------------------------------------------------------------
  function onPress(e) {
    const t = e.target.closest("[data-rr],[data-rwho],[data-rside]"); if (!t) return;
    if (t.dataset.rr) { const [side, id] = t.dataset.rr.split(":"), r = rows[side].find(o => o.id === id); told(r === chosen ? null : { kind: side === "from" ? "inntekt" : "utgift", id }, t); }
    else if (t.dataset.rwho) told({ kind: "begge", id: t.dataset.rwho }, t);
    else { on[t.dataset.rside] = !on[t.dataset.rside]; if (!chosen && !who) overview(); paint(); told(undefined, t); }
  }
  // One choice made outside, or here and told back: the words for it. false when the build has no such row.
  function select(sel) {
    if (!paid) return false;
    if (!sel || !["inntekt", "utgift", "begge"].includes(sel.kind)) { overview(); return !sel; }
    if (sel.kind === "begge") { if (!WHO[sel.id]) return false; both(sel.id); return true; }
    const r = rows[sel.kind === "inntekt" ? "from" : "to"].find(o => o.id === sel.id); if (!r) return false;
    row(r); return true;
  }
  const legendOf = () => el("ul", { class: "rkey", "aria-label": "Hva tegnene betyr" }, el("li", {}, "Mrd. kr, " + (paid.year_before ? paid.year_before + " → " : "") + paid.year), timed ? el("li", {}, "Ikke justert for prisstigning") : [key("rmore", "Mer enn i " + paid.year_before), key("rless", "Mindre")], el("li", {}, "Hvem som får pengene: sortert av KI, ikke validert"));
  // `into`: the picture, with the place for the pyramid in it. `tell`: who is told of a choice.
  function open(into, tell) {
    if (box) { paint(); return !!paid; }
    read(pyramidMoney.budget); told = tell;
    if (!paid) { $("rstage").replaceChildren(el("p", { class: "xnote" }, "Vi fikk ikke hentet statsbudsjettet.")); return false; }
    box = into; const chip = (side, words) => el("button", { type: "button", class: "pchip", "data-rside": side }, el("span", { class: "xdot", style: `--dot:${colour(side)}` }), words);
    $("rtop").replaceChildren(el("div", { class: "pchips", role: "group", "aria-label": "Vis eller skjul pengene" }, chip("from", "Inntekter"), chip("to", "Utgifter")), legendOf());
    for (const part of [into, $("rtop"), $("rpanel")]) part.addEventListener("click", onPress);
    overview(); paint(); return true;
  }
  return { open, read, at, unlike, mixed, wide, select, paint, meets, whole, light(map) { lights = map; paint(); }, press: onPress, nameOf: s => s.kind === "begge" ? WHO[s.id].title : (rows[s.kind === "inntekt" ? "from" : "to"].find(r => r.id === s.id) || {}).title, get rows() { return rows; }, get on() { return on; } };
})();
