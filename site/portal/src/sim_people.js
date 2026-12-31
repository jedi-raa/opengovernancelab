// ---- SIM Norge: a thousand people in the services they use (issue #933; the owner, 27 December 2026) ----------------------------------------
// The way the reader has chosen in the game, seen as people. In the rooms each of a thousand people stands in the service they use every day, on a
// tile as big as what that service costs for one, so a full room is a heavy load. In the landscape the ages lie along the ground and what services
// cost for one person of each age is the height, so the area is the load. The table under them has the same numbers, for the keyboard and a screen reader.
// Who uses what, and what one costs, is Statistics Norway's (/v1/service-use). How many there are of each age in a year is the game's model's own
// answer (sim_model.js). No people are counted here a second time. What one costs stays as it is today: the model can say that less work is needed in health
// and care, and that is told in words, but work is only a part of a cost, so it does not lower it.
const simPeople = (() => {
  const LAYERS = [["De minste", "0–5 år", 0, 5, "--v-barnehage"], ["Barn og unge", "6–19 år", 6, 19, "--ok"], ["I arbeidsfør alder", "20–66 år", 20, 66, "--accent"], ["Pensjonister", "67–79 år", 67, 79, "--reg"], ["De eldste", "80 år og eldre", 80, 105, "--error"]];
  // The rooms, the oldest first: the layer, the name, and the services whose users stand there. None: the rest of the layer.
  const ROOMS = [[4, "Sykehjem", ["nursing_home"]], [4, "Hjemmetjeneste", ["home_care"]], [4, "Uten daglig omsorg", null], [3, "Sykehjem", ["nursing_home"]], [3, "Hjemmetjeneste", ["home_care"]], [3, "Uten daglig omsorg", null],
    [2, "Omsorg under 67 år", ["nursing_home", "home_care"]], [2, "Studerer", ["university", "upper_secondary"]], [2, "Resten", null], [1, "Grunnskole", ["school"]], [1, "Videregående", ["upper_secondary", "university"]], [1, "Resten", null], [0, "Barnehage", ["kindergarten"]], [0, "Hjemme", null]];
  const CARE = ["nursing_home", "home_care"], OLDEST = 105, sum = (list, f = x => x) => list.reduce((n, x) => n + f(x), 0), layerOf = a => LAYERS.findIndex(l => a >= l[2] && a <= l[3]);

  // Everything the views show for one year of a way, worked out from the ages the model gives. `start` is the first year, which sets how large a part of each age uses a service.
  function rates(services, start) {
    return new Map(services.map(s => { const r = new Array(OLDEST + 1).fill(0); for (const g of s.ages) { const to = g.age_to === null ? OLDEST : g.age_to, all = sum(start.slice(g.age_from, to + 1)); for (let a = g.age_from; a <= to; a++) r[a] += all ? g.users / all : 0; } return [s.service, r]; }));
  }
  function year(services, rate, a) {
    const people = a.ages, layers = LAYERS.map(([, , from, to]) => sum(people.slice(from, to + 1)));
    const use = new Map(services.map(s => { const r = rate.get(s.service), by = LAYERS.map(() => 0); people.forEach((n, x) => { by[layerOf(x)] += n * r[x]; }); return [s.service, by]; }));
    // SSB counts everyone under 67 who gets care as one group, so they stand together with those of working age.
    const rooms = ROOMS.map(([k, , held]) => held ? sum(held, id => !use.has(id) ? 0 : k === 2 && CARE.includes(id) ? use.get(id)[0] + use.get(id)[1] + use.get(id)[2] : use.get(id)[k]) : 0), given = LAYERS.map((_, k) => sum(ROOMS.map((r, i) => r[0] === k ? rooms[i] : 0)));
    ROOMS.forEach(([k, , held], i) => { if (!held) rooms[i] = Math.max(0, layers[k] - given[k]); });
    const rows = services.map(s => { const users = sum(use.get(s.service)); return { s, users, by: use.get(s.service), one: s.kroner_for_one, kroner: users * s.kroner_for_one }; });
    return { y: a.y, all: a.pop, layers, rooms, rows, kroner: sum(rows, r => r.kroner), each: sum(rows, r => r.kroner) / a.wa, less: 1 - a.tech };
  }
  // A thousand figures shared out so that they add up: the largest remainders get what is left.
  function figures(rooms, unit) { const exact = rooms.map(n => n / unit), out = exact.map(Math.floor), left = Math.round(sum(exact)) - sum(out); exact.map((x, i) => [x - out[i], i]).sort((a, b) => b[0] - a[0] || a[1] - b[1]).slice(0, left).forEach(([, i]) => { out[i]++; }); return out; }

  function part({ services, nf, worked, sourced }) {
    const canvas = el("canvas", { "aria-hidden": "true" }), g = canvas.getContext ? canvas.getContext("2d") : null, says = el("p", { "aria-live": "polite" }), explains = el("p", { class: "soft" }), table = el("div", { class: "datatable" });
    const VIEW = [["Rommene", "Norge som tusen mennesker. Hver står i tjenesten de bruker til daglig. Ruten under dem er så stor som det tjenesten koster for én, så et fullt rom er en tung last. Den stiplede streken er hvor fullt det var i 2026."],
      ["Landskapet", "Alderen går bortover fra fødsel til høy alder, og bredden er hvor mange de er. Høyden er hva tjenestene koster for én i den alderen. Arealet er lasten. Den stiplede streken er 2026."]];
    let view = 0, now = null, first = null, rate = null, W = 0, H = 0, men = [], frame = 0, colour = {}, fit = null, unit = 1, path = [];
    const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches, bn = n => nf(n / 1e9), kr = n => n >= 1e6 ? nf(n / 1e6, 2) + " mill. kr" : n >= 1e4 ? nf(Math.round(n / 1e3) * 1e3) + " kr" : nf(Math.round(n / 10) * 10) + " kr", counted = (s, n) => many(n) + " " + s.many, many = n => n >= 1e6 ? nf(n / 1e6, 1) + " mill." : nf(Math.round(n / 100) * 100);
    const buttons = VIEW.map(([name], i) => el("button", { type: "button", "aria-pressed": String(!i), onclick: () => { view = i; fit = null; men.forEach(m => { m.x = null; }); buttons.forEach((b, j) => b.setAttribute("aria-pressed", String(j === i))); explains.textContent = VIEW[i][1]; size(); } }, name));
    explains.textContent = VIEW[0][1];
    const node = el("section", { id: "sim-folk", "aria-label": "Tusen mennesker i tjenestene" }, el("h2", {}, "Tusen mennesker i tjenestene de bruker"), says, el("div", { class: "sim-row", role: "group", "aria-label": "Velg visning" }, buttons), explains, canvas, el("details", {}, el("summary", {}, "Tallene bak"), table),
      el("ul", { class: "soft" }, el("li", {}, sourced(), " Hvem som bruker tjenestene, og hva én koster i dag: ", [...new Map(services.flatMap(s => s.links).map(l => [l.url, l])).values()].map((l, i) => [i ? ", " : "", outside(l.url, l.words)]), "."),
        el("li", {}, worked(), " Hvor mange det er i hver alder i årene som kommer, og hvor mye arbeid som trengs i helse og omsorg."),
        el("li", {}, "Vi regner med at hver alder bruker tjenestene like mye som i dag, at alle på 80 år og eldre teller likt i omsorgen, og at én koster det samme som i dag, uten prisstigning. Det er antakelser, ikke målinger."),
        el("li", {}, "I rommene står hver person ett sted. Fastlege, sykehus, psykisk helsevern, barnevern og SFO er derfor bare i landskapet og tabellen.")));

    function told() {
      const same = now.y === first.y, more = (now.kroner / first.kroner - 1) * 100, each = (now.each / first.each - 1) * 100, step = x => (x >= 0 ? "opp " : "ned ") + nf(Math.abs(x)) + " prosent";
      says.replaceChildren(el("strong", {}, `I ${now.y} koster elleve tjenester ${bn(now.kroner)} mrd. kr. `), same ? `Det er ${kr(now.each)} for hver person mellom 20 og 66 år.` : `I ${first.y} var det ${bn(first.kroner)}. Det er ${step(more)}. For hver person mellom 20 og 66 år er det ${kr(now.each)}, ${step(each)}.` + (now.less > .005 ? ` I modellen trengs det ${nf(now.less * 100)} prosent mindre arbeid for hver bruker i helse og omsorg på denne veien. Det er ikke trukket fra i kronene.` : ""));
      table.replaceChildren(el("table", { class: "rows plain" }, el("caption", { class: "o-sr" }, "Elleve tjenester i " + first.y + " og " + now.y), el("thead", {}, el("tr", {}, ["Tjeneste", "Brukere eller besøk " + first.y, same ? null : "Brukere eller besøk " + now.y, "Koster for én", "Mrd. kr " + first.y, same ? null : "Mrd. kr " + now.y].map((h, i) => h && el("th", { scope: "col", class: i ? "num" : null }, h)))),
        el("tbody", {}, now.rows.map((r, i) => { const w = first.rows[i], cell = (h, v) => el("td", { class: "num", "data-head": h }, v); return el("tr", {}, el("th", { scope: "row" }, r.s.title, el("div", { class: "soft" }, r.s.what, " ", r.s.note || "")), cell("Brukere eller besøk " + first.y, counted(r.s, w.users)), same ? null : cell("Brukere eller besøk " + now.y, counted(r.s, r.users)), cell("Koster for én", [kr(r.one), el("div", { class: "soft" }, "tall fra " + r.s.cost_year)]), cell("Mrd. kr " + first.y, nf(w.kroner / 1e9, 1)), same ? null : cell("Mrd. kr " + now.y, nf(r.kroner / 1e9, 1))); }),
          el("tr", {}, el("th", { scope: "row" }, "Til sammen"), el("td"), same ? null : el("td"), el("td"), el("td", { class: "num", "data-head": "Mrd. kr " + first.y }, bn(first.kroner)), same ? null : el("td", { class: "num", "data-head": "Mrd. kr " + now.y }, el("strong", {}, bn(now.kroner)))))));
    }

    // ---- the pictures --------------------------------------------------------------------------------------------------------------------------
    const mix = (a, b, e) => a + (b - a) * e, ease = () => still() ? 1 : .14;
    const colours = () => { const probe = el("i"); canvas.after(probe); for (const [key, token] of [...LAYERS.map((l, k) => [k, l[4]]), ["ink", "--ink"], ["soft", "--soft"], ["line", "--line"], ["ground", "--bg"]]) { probe.style.color = `var(${token})`; colour[key] = getComputedStyle(probe).color; } probe.remove(); };
    const write = (words, x, y, o = {}) => { g.font = (o.bold ? 600 : 400) + " " + (o.size || 13) + "px Inter, system-ui, sans-serif"; g.textAlign = o.align || "left"; g.fillStyle = o.colour || colour.ink; g.fillText(words, x, y); return g.measureText(words).width; };
    function person(x, y, s, c) { g.fillStyle = c; g.beginPath(); g.arc(x, y - s * 1.1, s * .62, 0, 7); g.fill(); g.beginPath(); g.moveTo(x - s * .9, y + s * 1.3); g.quadraticCurveTo(x - s * .9, y - s * .4, x, y - s * .4); g.quadraticCurveTo(x + s * .9, y - s * .4, x + s * .9, y + s * 1.3); g.fill(); }
    const priceOf = (r, of) => { const held = ROOMS[r][2], rows = of.rows.filter(x => held.includes(x.s.service)), k = ROOMS[r][0], n = sum(rows, x => x.by[k]); return n ? sum(rows, x => x.by[k] * x.one) / n : sum(rows, x => x.one) / rows.length; };
    // The rooms side by side in a band for each layer. The tiles are as large as the fullest year of the way leaves room for.
    function rooms() {
      const wide = W >= 640, left = wide ? 168 : 6, gap = wide ? 16 : 8, head = wide ? 38 : 54, high = wide ? [70, 80, 118, 84, 116] : [64, 76, 120, 70, 104], most = ROOMS.map((_, i) => Math.max(...path.map(p => p.figures[i]), 1)), top = []; let y = 0;
      for (const k of [4, 3, 2, 1, 0]) { top[k] = y; y += high[k] + head + 12; }
      const named = ROOMS.map(([, name]) => { g.font = "600 " + (wide ? 13 : 12) + "px Inter, system-ui, sans-serif"; return g.measureText(name).width; });
      for (let z = 2; z > .1; z *= .97) {
        const at = []; let ok = true, x = left, k0 = 4;
        ROOMS.forEach(([k, name, held], i) => { if (k !== k0) { x = left; k0 = k; } const side = held ? Math.sqrt(priceOf(i, first)) * z * .034 : (wide ? 9.5 : 5.4) * Math.min(1, z * 1.3), per = Math.max(1, Math.floor(high[k] / side)), w = Math.max(Math.ceil(most[i] / per) * side, named[i] + 2, 40); if (side > high[k]) ok = false; at[i] = { x, y: top[k] + head, h: high[k], w, side, per }; x += w + gap; if (x - gap > W) ok = false; });
        if (ok || z < .13) return { at, top, high, head, wide, left, z };
      }
    }
    function drawRooms() {
      const { at, top, high, head, wide, z } = fit, f = now.figures, f0 = first.figures; let more = false;
      LAYERS.forEach(([name, ages], k) => { g.globalAlpha = .09; g.fillStyle = colour[k]; g.fillRect(0, top[k], W, high[k] + head + 6); g.globalAlpha = 1; g.fillRect(0, top[k], 4, high[k] + head + 6);
        const n = sum(ROOMS.map((r, i) => r[0] === k ? f[i] : 0)), d = n - sum(ROOMS.map((r, i) => r[0] === k ? f0[i] : 0)), since = now.y === first.y ? "av 1000" : d ? (d > 0 ? "+" : "−") + Math.abs(d) + " siden " + first.y : "som i " + first.y;
        if (wide) { write(nf(n), 14, top[k] + 38, { size: 28, bold: true }); write(name, 14, top[k] + 58, { bold: true }); write(ages, 14, top[k] + 75, { colour: colour.soft }); write(since, 14, top[k] + 92, { size: 12, colour: colour.soft }); }
        else { const w = write(nf(n) + " " + name, 10, top[k] + 16, { bold: true, size: 14 }); write(ages + ", " + since, 16 + w, top[k] + 16, { size: 12, colour: colour.soft }); } });
      const tiles = ROOMS.map((r, i) => { const side = r[2] ? Math.sqrt(priceOf(i, now)) * z * .034 : at[i].side; return { ...at[i], side, per: Math.max(1, Math.floor(at[i].h / side)) }; }), spot = (i, s) => { const a = tiles[i]; return [a.x + (Math.floor(s / a.per) + .5) * a.side, a.y + a.h - (s % a.per + .5) * a.side]; };
      ROOMS.forEach(([k, name, held], i) => { const a = tiles[i], n = f[i], d = n - f0[i], b = at[i]; write(name, a.x, a.y - 20, { size: wide ? 13 : 12, bold: true }); write(nf(n) + (d ? ` (${d > 0 ? "+" : "−"}${Math.abs(d)})` : ""), a.x, a.y - 6, { size: 12, colour: colour.soft });
        if (!held) return;
        for (let s = 0; s < n; s++) { const [x, y] = spot(i, s); g.fillStyle = colour[k]; g.globalAlpha = s >= f0[i] ? .55 : .24; g.fillRect(x - a.side / 2 + .5, y - a.side / 2 + .5, a.side - 1, a.side - 1); } g.globalAlpha = 1;
        const whole = Math.floor(f0[i] / b.per), over = f0[i] % b.per, foot = b.y + b.h; if (!f0[i]) return; g.setLineDash([4, 3]); g.lineWidth = 1.5; g.strokeStyle = colour.ink; g.beginPath(); g.moveTo(b.x, foot); g.lineTo(b.x, foot - (whole ? b.per : over) * b.side); if (whole) g.lineTo(b.x + whole * b.side, foot - b.per * b.side); if (over) { g.lineTo(b.x + whole * b.side, foot - over * b.side); g.lineTo(b.x + (whole + 1) * b.side, foot - over * b.side); g.lineTo(b.x + (whole + 1) * b.side, foot); } else g.lineTo(b.x + whole * b.side, foot); g.closePath(); g.stroke(); g.setLineDash([]); });
      const seat = ROOMS.map(() => 0), e = ease();
      for (const m of men) { const [x, y] = spot(m.room, seat[m.room]++); if (m.x === null) { m.x = x; m.y = y; } else { m.x = mix(m.x, x, e); m.y = mix(m.y, y, e); if (Math.hypot(x - m.x, y - m.y) > .4) more = true; else { m.x = x; m.y = y; } } const held = ROOMS[m.room][2]; g.globalAlpha = held ? 1 : .45; person(m.x, m.y, held ? Math.min(6.2, tiles[m.room].side * .29) : tiles[m.room].side * .36, colour[ROOMS[m.room][0]]); }
      g.globalAlpha = 1; return more;
    }
    // Those who can stay in their room stay. The rest go to where there is room, and somebody new comes or goes when the thousand grows or shrinks.
    function move() {
      const want = now.figures, left = want.slice(), loose = []; men = men.filter(m => { if (left[m.room] > 0) { left[m.room]--; return true; } loose.push(m); return false; });
      left.forEach((n, i) => { for (; n > 0; n--) { const m = loose.pop() || { x: null, y: null }; m.room = i; men.push(m); } });
    }
    const height = (a, of) => sum(of.rows, r => rate.get(r.s.service)[a] * r.one);
    // Each layer keeps its place, with room for as many as there are in its fullest year, so that the line of the first year lies on its own hill.
    function drawLand() {
      const wide = W >= 640, foot = H - (wide ? 62 : 84), gap = wide ? 12 : 5, widest = LAYERS.map((_, k) => Math.max(...path.map(p => p.layers[k]))), u = (W - 8 - gap * 4) / sum(widest), tall = (foot - 34) / Math.max(...Array.from({ length: OLDEST + 1 }, (_, a) => height(a, first)));
      const at = widest.map((_, k) => 4 + sum(widest.slice(0, k)) * u + gap * k), order = [...first.rows].sort((a, b) => b.kroner - a.kroner).map(r => now.rows.find(x => x.s === r.s)), axis = at[3] - 8;
      write("Kroner i året for én person", 4, 14, { size: 12, colour: colour.soft }); for (const v of [1e5, 2e5, 3e5, 4e5]) if (v * tall < foot - 34) { const y = foot - v * tall; g.fillStyle = colour.line; g.fillRect(0, y, W, 1); write(nf(v), axis, y - 4, { size: 11, colour: colour.soft, align: "right" }); }
      LAYERS.forEach(([name, ages, from, to], k) => {
        let x = at[k]; const seen = new Map(), end = at[k] + now.layers[k] * u;
        for (let a = from; a <= to; a++) { const x2 = x + now.ages[a] * u, l = Math.round(x), w = Math.round(x2) - l; let y = foot; order.forEach((r, i) => { const h = rate.get(r.s.service)[a] * r.one * tall; y -= h; if (h < .1 || !w) return; g.globalAlpha = [.78, .5, .32, .64, .42][i % 5]; g.fillStyle = colour[k]; g.fillRect(l, y, w, h); if (h > 15) { const o = seen.get(r) || { x: l, y, h, x2: l }; if (Math.abs(o.y - y) < 14) o.x2 = l + w; seen.set(r, o); } }); x = x2; }
        g.globalAlpha = 1; for (const [r, o] of seen) { g.font = "600 12px Inter, system-ui, sans-serif"; const words = r.s.title.replace(" for voksne", ""), w = g.measureText(words).width; if (w + 10 < o.x2 - o.x) { g.lineWidth = 3; g.lineJoin = "round"; g.strokeStyle = colour.ground; g.strokeText(words, o.x + 5, o.y + o.h / 2 + 4); write(words, o.x + 5, o.y + o.h / 2 + 4, { size: 12, bold: true }); } }
        g.setLineDash([4, 3]); g.lineWidth = 1.6; g.strokeStyle = colour.ink; g.beginPath(); let q = at[k]; g.moveTo(q, foot); for (let a = from; a <= to; a++) { const y = foot - height(a, first) * tall; g.lineTo(q, y); q += first.ages[a] * u; g.lineTo(q, y); } g.lineTo(q, foot); g.stroke(); g.setLineDash([]);
        const load = bn(sum(now.rows, r => r.by[k] * r.one)) + " mrd. kr", low = wide ? 0 : [0, 1, 2, 0, 1][k], words = wide ? name : ages.replace(" og eldre", "+"), least = at[k]; g.fillStyle = colour.ink; g.fillRect(at[k], foot, 1, 8);
        if (wide) { write(words, least, foot + 20, { bold: true }); write(ages, least, foot + 36, { size: 12, colour: colour.soft }); write(load, least, foot + 52, { size: 12, colour: colour.soft }); }
        else { const long = words + " " + load; g.font = "600 12px Inter, system-ui, sans-serif"; const l = Math.min(least, W - g.measureText(long).width - 4), w = write(words, l, foot + 22 + low * 19, { size: 12, bold: true }); write(load, l + w + 5, foot + 22 + low * 19, { size: 12, colour: colour.soft }); } });
      return false;
    }
    function draw() { frame = 0; if (!canvas.isConnected || !W || !now) return; const dots = Math.min(2, devicePixelRatio || 1); g.setTransform(dots, 0, 0, dots, 0, 0); g.clearRect(0, 0, W, H); if (!view && !fit) fit = rooms(); if (view ? drawLand() : drawRooms()) wake(); }
    const wake = () => { if (!frame && g) frame = requestAnimationFrame(draw); };
    function size() { const w = canvas.clientWidth; if (!w) return; W = w; H = view ? (w >= 640 ? 430 : 400) : w >= 640 ? 468 + 5 * 50 : 434 + 5 * 66; const dots = Math.min(2, devicePixelRatio || 1); canvas.style.height = H + "px"; canvas.width = Math.round(W * dots); canvas.height = Math.round(H * dots); fit = null; wake(); }
    // `way` is the whole path as the model gave it, `y` the year the reader stands in.
    let known = null;
    function showYear(way, y) {
      if (way !== known) { known = way; rate = rates(services, way[0].ages); path = way.map(a => ({ ...year(services, rate, a), ages: a.ages })); unit = path[0].all / 1000; path.forEach(p => { p.figures = figures(p.rooms, unit); }); fit = null; }
      first = path[0]; now = path.find(p => p.y === y) || first; move(); told(); wake();
    }
    function start() {
      const recolour = () => { colours(); wake(); }, theme = new MutationObserver(recolour), night = matchMedia("(prefers-color-scheme: dark)"), measure = new ResizeObserver(() => { if (!canvas.isConnected) { measure.disconnect(); theme.disconnect(); night.removeEventListener("change", recolour); return; } if (canvas.clientWidth !== W) size(); });
      colours(); size(); measure.observe(canvas); theme.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] }); night.addEventListener("change", recolour);
    }
    return { node, show: showYear, start };
  }
  return { rates, year, figures, part, ROOMS, LAYERS };
})();
