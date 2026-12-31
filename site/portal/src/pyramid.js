// ---- the pyramid in Utforsk (issue #497) ---------------------------------------------------------------------------------
// Every law and central regulation of the build on a pyramid that can be turned: laws at the top, then regulations, then
// guidance, then services and forms, with one side per ministry. Read from /v1/pyramid (data/pyramid.json in a static
// folder) the first time a reader opens it. Drawn on a canvas by this file alone, with no library. The panel beside it
// holds the same items as lists, and is the way in for the keyboard and a screen reader. Nothing is scored or ranked.
// It lives inside #xp (explore.js), at #utforsk; its ids begin with "xp-p". What the reader chooses here is told to explore.js, which
// lights what hangs together with it in the money and the table; what is chosen there is lit here with `light` and `only`.
const pyramidView = (() => {
  const LAYERS = [{ many: "Lover", column: "Lover", colour: "--law" }, { many: "Forskrifter", column: "Forskr.", colour: "--reg" }, { many: "Veiledning", column: "Veil.", colour: "--ok" }, { many: "Tjenester og skjemaer", column: "Tj. og skj.", colour: "--svc" }];
  const KIND = { law: "Lov", forskrift: "Forskrift", guidance: "Veiledning", service: "Tjeneste", form: "Skjema" };
  const { corner, BANDS } = pyramidShape, TURN = Math.PI * 2, SIDE = 0.42, ABOVE = Math.PI / 2;
  const $ = id => document.getElementById("xp-" + id), count = n => n.toLocaleString("nb-NO"), cut = (s, n) => s.length > n ? s.slice(0, n - 1) + "…" : s;
  const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  let box = null, ready = null, body = null, nodes = [], sides = [], folds = [], up = [], down = [], top = -1, named = [];
  let cam = { turn: 0, tilt: SIDE, zoom: 1 }, goal = null, frame = 0, chosen = -1, side = -1, crossing = false;
  let lit = null, only = null, ends = [], told = null, quiet = false;  // what is chosen outside the pyramid, what the filters leave, and who is told of a choice made here
  let view = -1, theme = -1;  // the perspective that is on, and the theme of it that is meant
  let moment = null;   // what the time line draws over the pyramid (twin_time.js), and whether it wants the rim of the money
  let hidden = new Set(), money = false;  // what the reader has taken out of the picture, and whether the spending is in it
  let W = 0, H = 0, colour = {}, drawn = [], facing = new Set(), names = [];

  // ---- the data, and each point's place on the pyramid ---------------------------------------------------------------------
  const shares = (a, b) => a.m.some(m => b.m.includes(m));
  function read(answer) {
    body = answer;
    ({ nodes, up, down, sides, folds, named, top } = pyramidShape.of(answer.data.ministries, answer.data.nodes, answer.data.links, answer.data.budget || null));
    // A regulation whose every law belongs to ministries that are not its own.
    for (const n of nodes) { const laws = n.layer === 1 ? up[n.i].filter(j => nodes[j].layer === 0) : []; n.onLaw = laws.length > 0; n.crosses = n.onLaw && !laws.some(j => shares(n, nodes[j])); }
    pyramidGroups.read(answer.data.groups || null, nodes); pyramidMoney.read(answer.data.budget || null); pyramidPerspectives.read(answer.data.perspectives || null, nodes);
  }

  // ---- the picture ---------------------------------------------------------------------------------------------------------
  function colours() {  // a canvas takes no token, so the page's day or night is read out as colours
    const probe = el("i"); box.append(probe);
    for (const [key, token] of [...LAYERS.map((l, i) => [i, l.colour]), ["ink", "--ink"], ["soft", "--soft"], ["line", "--line"], ["ground", "--bg2"], ["face", "--solid"], ["lit", "--tint"], ["accent", "--accent"], ["cross", "--chg"], ["from", "--inn"], ["to", "--ut"]]) {
      probe.style.color = `var(${token})`; colour[key] = getComputedStyle(probe).color;
    }
    probe.remove();
  }
  function lens() {
    const ct = Math.cos(cam.tilt), st = Math.sin(cam.tilt), ca = Math.cos(cam.turn), sa = Math.sin(cam.turn);
    const room = H - $("ptools").offsetHeight - 22, rimmed = rimOn() ? 1 : 0, unit = Math.min(W / 2.75, room / (2.5 + 0.35 * rimmed)) * cam.zoom * (view < 0 ? 1 : W < 600 ? 0.62 : 0.88);  // the rim needs its own room above the buttons
    return p => {
      const x = p.x * ca - p.z * sa, z = p.x * sa + p.z * ca, near = 4 / (4 - (p.y * st + z * ct)) * unit;
      return [W / 2 + x * near, room * (0.5 - 0.035 * rimmed) + 4 + (z * st - p.y * ct - 0.17 * ct * ct) * near];
    };
  }
  const rimOn = () => money || !!moment && moment.money;
  const shown = j => j === chosen || !hidden.has(nodes[j].layer);
  const turned = q => q.reduce((sum, a, i) => { const b = q[(i + 1) % q.length]; return sum + a[0] * b[1] - b[0] * a[1]; }, 0) < 0;
  const radius = n => Math.min(6.5, 1.1 + Math.sqrt(down[n.i].length) * 0.38 + (n.layer === 0 ? 0.9 : 0)) * Math.min(2.2, Math.sqrt(cam.zoom)) * (W < 500 ? 0.62 : 1);
  function draw() {
    const canvas = $("pcanvas"), g = canvas.getContext("2d"), dots = Math.min(2, devicePixelRatio || 1);
    if (!W || !H) return;
    if (canvas.width !== Math.round(W * dots) || canvas.height !== Math.round(H * dots)) { canvas.width = Math.round(W * dots); canvas.height = Math.round(H * dots); }
    g.setTransform(dots, 0, 0, dots, 0, 0); g.clearRect(0, 0, W, H);
    const see = lens();
    const related = view >= 0 && chosen < 0 ? pyramidPerspectives.nodesOf(view, theme) : chosen < 0 ? lit ? narrowed(lit.nodes) : only && side < 0 ? only : null : narrowed(new Set([chosen, ...up[chosen], ...down[chosen]]));
    const outer = chosen < 0 && view < 0 && !!related;  // lit from outside: by the money, or by a search or a filter
    const quad = (f, a, b) => [corner(f, a, f.from), corner(f, b, f.from), corner(f, b, f.to), corner(f, a, f.to)].map(see);
    facing = new Set(folds.filter(f => turned(quad(f, ...BANDS[1]))).map(f => f.at));
    const faces = [];  // the parts of one side that turn the same way, as one face
    for (const f of folds) { const last = faces.at(-1), front = facing.has(f.at); if (last && last.s === f.s && last.front === front) last.parts.push(f); else faces.push({ s: f.s, front, parts: [f] }); }
    for (const f of faces) f.q = BANDS.map(([a, b]) => { const line = r => [corner(f.parts[0], r, f.parts[0].from), ...f.parts.map(p => corner(p, r, p.to))].map(see); return [...line(b), ...line(a).reverse()]; });
    drawn = nodes.map(see);
    const isFront = n => n.i === top || facing.has(n.fold), dim = n => side >= 0 ? n.side !== side && n.i !== top || !!only && !only.has(n.i) : outer && !(lit && lit.near.has(n.i) && (!only || only.has(n.i))), litSide = i => side === i || !!lit && lit.sides.has(i);
    const seen = p => p[0] > -9 && p[0] < W + 9 && p[1] > -9 && p[1] < H + 9;
    for (const front of [false, true]) {  // what is behind first, faint
      for (const f of faces) if (f.front === front) for (const q of f.q) {
        g.beginPath(); q.forEach((p, i) => i ? g.lineTo(p[0], p[1]) : g.moveTo(p[0], p[1])); g.closePath();
        g.globalAlpha = front ? (side < 0 || side === f.s.i ? 0.88 : 0.6) : 0.35; g.fillStyle = litSide(f.s.i) ? colour.lit : colour.face; g.fill();
        g.globalAlpha = front ? 1 : 0.4; g.strokeStyle = colour.line; g.lineWidth = 1; g.stroke();
      }
      if (rimOn() && front) for (const f of faces) if (f.front) { const r = pyramidMoney.rim(f.s.i, f.s.amount, f.s.whole), line = d => [corner(f.parts[0], d, f.parts[0].from), ...f.parts.map(p => corner(p, d, p.to))].map(see); if (r) { g.globalAlpha = side < 0 || side === f.s.i ? 1 : 0.35; pyramidMoney.drawRim(g, [...line(1.13 + r.deep), ...line(1.13).reverse()], r.less, colour); } }
      for (let layer = LAYERS.length - 1; layer >= 0; layer--) for (const red of [false, true]) for (const faded of [false, true]) {
        g.fillStyle = red ? colour.cross : colour[layer]; g.beginPath();
        for (const n of nodes) {
          if (n.layer !== layer || !shown(n.i) || isFront(n) !== front || (crossing && n.crosses) !== red || dim(n) !== faded || (related && related.has(n.i))) continue;
          const p = drawn[n.i], r = radius(n) + (red ? 0.8 : 0);
          if (!seen(p)) continue;
          if (r < 1.6) g.rect(p[0] - r, p[1] - r, 2 * r, 2 * r); else { g.moveTo(p[0] + r, p[1]); g.arc(p[0], p[1], r, 0, TURN); }
        }
        g.globalAlpha = (front ? 0.95 : 0.13) * (faded ? 0.17 : 1) * (outer ? faded ? 1 : 0.8 : related ? 0.28 : crossing && !red ? 0.3 : (rimOn() || moment) && side < 0 ? 0.4 : 1); g.fill();
      }
    }
    g.globalAlpha = 1; names = [];
    const taken = [], floor = $("ptools").offsetTop;
    const around = view >= 0 ? drawThemes(g, faces, floor, isFront) : []; taken.push(...around.map(b => b.box));
    function label(text, x, y, o = {}) {  // o: size, bold, middle (it stands under a side, and is moved in from the edge), colour, always
      const size = o.size || 13; g.font = (o.bold ? "600 " : "") + size + "px Inter, system-ui, sans-serif";
      const more = o.under ? size - 1 : 0, w = Math.max(g.measureText(text).width, o.under ? g.measureText(o.under).width : 0), at = o.middle ? x - w / 2 : x, b = [at - 3, y - size, at + w + 3, y + 5 + (more && more + 3)];
      if (o.always || o.middle) { const shift = b[0] < 2 ? 2 - b[0] : b[2] > W - 2 ? W - 2 - b[2] : 0; b[0] += shift; b[2] += shift; }
      if (o.always) {
        for (let k = 0; k < 8 && b[1] > 14 && around.some(({ box: t }) => b[0] < t[2] && b[2] > t[0] && b[1] < t[3] && b[3] > t[1]); k++) { y -= 12; b[1] -= 12; b[3] -= 12; }   // up, clear of the themes beside the pyramid
      }
      else if (b[0] < 2 || b[2] > W - 2 || b[1] < 2 || b[3] > floor - 2 || taken.some(t => b[0] < t[2] && b[2] > t[0] && b[1] < t[3] && b[3] > t[1])) return null;
      taken.push(b); g.globalAlpha = 0.86; g.fillStyle = colour.ground; g.fillRect(b[0], b[1], b[2] - b[0], b[3] - b[1]);
      g.globalAlpha = 1; g.fillStyle = o.colour || colour.ink; const put = (words, line) => g.fillText(words, o.under ? (b[0] + b[2] - g.measureText(words).width) / 2 : b[0] + 3, line); put(text, y); if (o.under) { g.font = more + "px Inter, system-ui, sans-serif"; put(o.under, y + more + 3); } return b;
    }
    if (view >= 0 && chosen < 0) for (const j of related) if (shown(j)) { g.globalAlpha = isFront(nodes[j]) ? 1 : 0.35; g.fillStyle = colour.accent; g.beginPath(); g.arc(drawn[j][0], drawn[j][1], Math.max(3.4, radius(nodes[j])), 0, TURN); g.fill(); g.strokeStyle = colour.ground; g.lineWidth = 1.2; g.stroke(); }
    if (moment) moment.paint(g, { W, H, at: drawn, colour, radius, shown, front: isFront, themes: view >= 0, dim: n => dim(n) || !!related && !related.has(n.i), foot: n => see(corner(folds[n.fold] || folds[0], 1.2, n.angle)) });
    if (outer) litFromOutside(g, related, isFront);
    drawMoneyTies(g, related, isFront);
    g.globalAlpha = 1;
    if (chosen >= 0) {
      const from = drawn[chosen];
      for (const j of [...up[chosen], ...down[chosen]].filter(j => shown(j) && related.has(j))) {
        const cross = !shares(nodes[j], nodes[chosen]);
        g.strokeStyle = cross ? colour.cross : colour[Math.max(nodes[j].layer, nodes[chosen].layer)]; g.lineWidth = cross ? 1.4 : 1; g.setLineDash(cross ? [5, 3] : []);
        g.globalAlpha = (down[chosen].length > 150 ? 0.3 : 0.65) * (isFront(nodes[j]) ? 1 : 0.25);
        g.beginPath(); g.moveTo(from[0], from[1]); g.lineTo(drawn[j][0], drawn[j][1]); g.stroke();
      }
      g.setLineDash([]);
      for (const j of [...related].filter(shown).reverse()) { g.globalAlpha = isFront(nodes[j]) || j === chosen ? 1 : 0.25; g.fillStyle = colour[nodes[j].layer]; g.beginPath(); g.arc(drawn[j][0], drawn[j][1], Math.max(2.6, radius(nodes[j])) + (j === chosen ? 3 : 0), 0, TURN); g.fill();
        if (j === chosen) { g.strokeStyle = colour.ink; g.lineWidth = 2.5; g.stroke(); } }
      label(cut(nodes[chosen].name, 44) + (nodes[chosen].unreviewed ? " · ikke validert" : ""), from[0] + 12, from[1] - 10, { bold: true, size: 15, always: true });
    }
    const feet = faces.filter(f => f.front).map(f => { const part = f.parts[f.parts.length >> 1], middle = (f.parts[0].from + f.parts.at(-1).to) / 2; return [f, see(corner(part, 1.14 + (rimOn() ? (pyramidMoney.rim(f.s.i, f.s.amount, f.s.whole) || { deep: 0 }).deep : 0), middle))]; }).sort((a, b) => (b[0].s.i === side) - (a[0].s.i === side) || litSide(b[0].s.i) - litSide(a[0].s.i) || a[0].s.widened - b[0].s.widened || b[1][1] - a[1][1]);  // the chosen side gets its name first, then the nearest, and the narrowest sides last
    for (const [f, p] of view >= 0 && chosen < 0 ? [] : feet) {   // the themes need the room, and a law that is chosen under one has the names back
      const low = f.q[3], end = low[f.parts.length], size = W < 500 ? 12 : 14;
      if (!litSide(f.s.i) && Math.hypot(low[0][0] - end[0], low[0][1] - end[1]) < (f.s.widened ? 9 : 26)) continue;
      let b = null;  // narrow sides stand close, so a name with no room goes a line or two down, or up
      for (const line of [0, 1, 2, -1, -2]) if (!b) b = label(f.s.name, p[0], p[1] + 4 + line * (size + 7), { middle: true, bold: litSide(f.s.i), size, colour: litSide(f.s.i) ? colour.accent : colour.ink, under: lit && lit.sides.get(f.s.i) ? lit.sides.get(f.s.i) : rimOn() ? pyramidMoney.under(f.s.i, f.s.amount, W < 500, f.s.whole) : null });
      if (b) names.push([b, f.s.i]);
    }
    if (outer) { for (const n of [...related].map(j => nodes[j]).filter(n => shown(n.i) && (isFront(n) || related.size < 20)).sort((a, b) => a.layer - b.layer || byUse(a, b)).slice(0, 8)) label(cut(n.name, 28), drawn[n.i][0] + 8, drawn[n.i][1] + 4, { size: 12 }); return; }
    if (view >= 0 && chosen < 0) { if (theme >= 0) for (const n of [...related].map(j => nodes[j]).filter(n => shown(n.i) && isFront(n)).sort(byUse)) label(cut(n.name, 28), drawn[n.i][0] + 8, drawn[n.i][1] + 4, { size: 12 }); return; }
    if (chosen >= 0) { for (const j of up[chosen].filter(shown).slice(0, 8)) label(cut(nodes[j].name, 30), drawn[j][0] + 8, drawn[j][1] + 4); return; }
    if (top >= 0 && shown(top)) label("Grunnloven", drawn[top][0] + 10, drawn[top][1] + 2, { bold: true });
    if (!hidden.has(0) && !(money && side < 0)) for (const n of named) if (isFront(n) && !dim(n) && (cam.zoom >= 1.5 || side >= 0 || n.rank <= 5)) label(cut(n.name, 28), drawn[n.i][0] + radius(n) + 4, drawn[n.i][1] + 4, { size: 12 });
  }
  const narrowed = set => only ? new Set([...set].filter(j => j === chosen || only.has(j))) : set;
  function litFromOutside(g, related, isFront) {
    const few = related.size < 400;
    for (let layer = LAYERS.length - 1; layer >= 0; layer--) for (const front of [false, true]) {
      g.beginPath(); g.fillStyle = colour[layer]; g.globalAlpha = front ? 1 : few ? 0.6 : 0.3;
      for (const j of related) { const n = nodes[j]; if (n.layer !== layer || !shown(j) || isFront(n) !== front) continue; const r = few ? Math.max(4, radius(n) + 1) : Math.max(1.8, radius(n)); g.moveTo(drawn[j][0] + r, drawn[j][1]); g.arc(drawn[j][0], drawn[j][1], r, 0, TURN); }
      g.fill(); if (few) { g.strokeStyle = colour.ink; g.lineWidth = 1.2; g.stroke(); }
    }
  }
  // From a law to the band of the money it is tied to, out through the side of the picture where the band stands. Broken where the tie is a weak one.
  function drawMoneyTies(g, related, isFront) {
    if (!lit && !ends.length) return;
    for (const { node, side: from, y, weak } of ends) {
      if (!shown(node) || related && !related.has(node)) continue;
      const p = drawn[node], x = from === "from" ? 0 : W;
      g.globalAlpha = (weak ? 0.55 : 0.85) * (isFront(nodes[node]) ? 1 : 0.55); g.strokeStyle = colour[from]; g.lineWidth = 1.8; g.setLineDash(weak ? [5, 4] : []);
      g.beginPath(); g.moveTo(p[0], p[1]); g.bezierCurveTo((p[0] + x) / 2, p[1], (p[0] + x) / 2, y, x, y); g.stroke();
    }
    g.setLineDash([]); g.globalAlpha = 1;
  }
  // The themes of the perspective that is on, in the same free room. They stay when the pyramid is turned, and go when it is seen from above or close up.
  function drawThemes(g, faces, floor, front) {
    if (cam.zoom > 1.1 || cam.tilt > 0.75 || chosen >= 0) return [];
    const small = W < 600, outline = faces.flatMap(f => f.q.map(q => [...q, q[0]]));
    return pyramidPerspectives.draw(g, pyramidPerspectives.layout({ W, small, outline, from: 6, to: Math.min(floor - 4, Math.max(...outline.flat().map(p => p[1])) + (small ? 26 : 10)), view }), { W, small, colour, theme, drawn, front });
  }
  // The button over the picture is there while a point is chosen: on a phone the panel with the same button lies below the screen.
  const ask = () => { $("pmore").hidden = chosen < 0; frame = frame || requestAnimationFrame(tick); };
  function tick() {
    frame = 0;
    if (goal) { let left = false; for (const key in goal) { const d = goal[key] - cam[key]; if (Math.abs(d) > 0.002 && !still()) { cam[key] += d * 0.14; left = true; } else cam[key] = goal[key]; } if (!left) goal = null; }
    draw(); if (goal) ask();
  }
  function move(to) { if (to.turn !== undefined) to.turn = cam.turn + Math.atan2(Math.sin(to.turn - cam.turn), Math.cos(to.turn - cam.turn)); goal = { ...goal, ...to }; pressed(); ask(); }
  function pressed() { const above = (goal && goal.tilt !== undefined ? goal.tilt : cam.tilt) > 1.2; $("pside").setAttribute("aria-pressed", String(!above)); $("pabove").setAttribute("aria-pressed", String(above)); 
    for (const b of $("players").querySelectorAll("button")) b.setAttribute("aria-pressed", String(b.dataset.pl ? !hidden.has(+b.dataset.pl) : { pcross: crossing, pmoney: money }[b.id.slice(3)] ?? view === +b.dataset.pv));
    $("pkey").replaceChildren(...pyramidMoney.legend(money));
  }
  const zoom = by => { cam.zoom = Math.max(0.7, Math.min(9, cam.zoom * by)); if (goal) delete goal.zoom; ask(); };
  const turn = by => move({ turn: (goal && goal.turn !== undefined ? goal.turn : cam.turn) + by });
  const tilt = to => move({ tilt: Math.max(0, Math.min(ABOVE, to)) });

  // ---- the panel beside it: the same items as lists -------------------------------------------------------------------------
  const waits = n => n.in_force_state ? inForceWords(n.in_force_state, n.in_force_next, n.t, n.in_force_decree) : null;
  const ministriesOf = n => n.m.map(m => sides[m].name).join(", ");
  // Kudos often knows only the year, and gives it as 1 January.
  const publishedOn = n => n.listed_in === "Kudos" && n.published.endsWith("-01-01") ? n.published.slice(0, 4) : day(n.published);
  const about = n => [n.t === "guidance" ? (n.kind ? n.kind[0].toUpperCase() + n.kind.slice(1) : KIND.guidance) + " · " + n.issuer + (n.published ? " · " + n.published.slice(0, 4) : "") : KIND[n.t] + (n.t === "form" && n.owner_name ? " · " + n.owner_name : ""),
    n.layer < 2 && n.m.length ? " · " + ministriesOf(n) : "", n.tied_by_ai ? " · koblet av KI" : n.tied_by_program ? " · koblet av et program" : "", n.t === "service" && n.unreviewed ? " · skrevet av KI" : ""].join("");
  const marks = n => [n.unreviewed ? [" ", el("span", { class: "badge" }, "Ikke validert")] : null, waits(n) ? [" ", el("span", { class: "badge" }, waits(n))] : null];
  function item(j, from) {
    const n = nodes[j], cross = from !== undefined && !shares(n, nodes[from]);
    return el("li", {}, el("button", { type: "button", "data-pn": j }, n.name, marks(n), el("small", {}, about(n), cross ? el("span", { class: "pcross" }, " · annet departement" + (n.layer > 1 && n.m.length ? " (" + ministriesOf(n) + ")" : "")) : null)));
  }
  function list(all, from, most = 8) {
    const ul = el("ul", { class: "plist" }, all.slice(0, most).map(j => item(j, from)));
    if (all.length <= most) return ul;
    const more = el("button", { type: "button", class: "btn" }, "Vis alle " + count(all.length));
    more.addEventListener("click", () => { ul.append(...all.slice(most).map(j => item(j, from))); more.remove(); const next = ul.children[most].querySelector("button"); next.focus(); });
    return [ul, more];
  }
  function show(...parts) { $("ppanel").replaceChildren(...parts.flat(9).filter(Boolean)); $("ppanel").scrollTop = 0; }
  // What the panel opens with: the name, what it is, and the ways on. What it hangs together with comes right after (explore.js).
  const lead = (name, kind, ...rest) => el("div", { class: "plead" }, el("h2", { id: "xp-pname", tabindex: "-1" }, name), el("p", { class: "kind" }, kind), rest);
  const more = words => el("p", {}, el("button", { type: "button", class: "btn pri", "data-pmore": "1" }, words));
  const PAGE_OF = n => n.t === "service" ? ["service-type/", "tjenestetypen"] : n.t === "form" ? ["form/", "skjemaet"] : ["document/", "dokumentet"];
  function sourceOf(n) {
    const page = PAGE_OF(n);
    const at = n.layer < 2 ? atLovdata({ kind: n.t, eli: n.eli }) : null;
    return el("div", { class: "xsrc" }, n.t === "guidance" ? outside(n.url, n.listed_in === "Kudos" ? "Åpne dokumentet i Kudos (DFØ)" : n.listed_in ? "Åpne dokumentet på " + n.listed_in : "Åpne dokumentet hos utgiveren") : [at ? at.children[0] : null, el("a", { href: "#" + page[0] + enc(n.id) }, "Åpne " + page[1] + " i portalen")]);
  }
  // The sections a service rests on, each with its role. The pyramid draws whole documents only, so they stand here.
  function sectionsOf(n) {
    const on = exploreView.basisOf(n.id);
    return on === null ? el("p", { class: "xnote" }, "Vi fikk ikke hentet paragrafene tjenesten bygger på. De står på siden til tjenestetypen.")
      : on.length ? [el("h2", {}, `Bygger på paragrafene (${on.length})`), el("ul", { class: "psections" }, on.map(s => el("li", {}, el("a", { href: "#section/" + enc(s.id) }, s.name), s.role ? el("span", { class: "kind" }, " · " + s.role) : null)))] : null;
  }
  const placedText = n => n.placed_by === "issuer" ? "Plassert hos " + ministriesOf(n) + " fordi det er departementet som har utgitt dokumentet."
    : n.placed_by === "stortinget" ? "Plassert hos Stortinget fordi Stortinget velger Sivilombudet."
    : n.placed_by === "budget" ? "Plassert hos " + ministriesOf(n) + " fordi utgiveren står der i statsbudsjettet for 2026. Det har vi slått opp."
    : "Plassert hos " + ministriesOf(n) + " fordi det er departementet for det meste av det den viser til. Det har vi regnet ut.";
  // The window over the chosen point (issue #711): what it is, what AI has found, what it hangs together with, and the sources.
  // The services under a law are AI's drafts, so they stand in the part for AI and not among the ties.
  function details(i) {
    const n = nodes[i], above = up[i].map(j => nodes[j]), under = down[i].map(j => nodes[j]), see = o => el("li", {}, exploreView.seeIn(o.id, o.name), marks(o), " ", el("span", { class: "kind" }, about(o)));
    const some = (heading, rows) => rows.length ? [el("h3", {}, `${heading} (${count(rows.length)})`), el("ul", {}, rows.slice(0, 5).map(see)), rows.length > 5 ? el("p", { class: "xnote" }, `Viser 5 av ${count(rows.length)}. Du ser alle i listen når du lukker vinduet.`) : null] : null;
    const together = [some(n.layer === 1 ? "Gitt med hjemmel i" : "Viser til", above), LAYERS.slice(0, 3).map((l, layer) => some(l.many + " under", under.filter(o => o.layer === layer))), some("Skjemaer under", under.filter(o => o.t === "form"))].flat(9).filter(Boolean);
    exploreView.window(n.name, [el("p", { class: "kind" }, about(n), marks(n)),
      n.layer < 2 && n.changed ? el("p", {}, "Siste endring gjelder fra " + day(n.changed) + ".") : null, listedText(n), n.pictures ? pictureNote({ kind: n.t, eli: n.eli }, n) : null, n.layer > 1 && n.m.length ? el("p", { class: "xnote" }, placedText(n)) : null,
      pyramidWindow.aiPart(n, above, under, pyramidGroups.who(n)),
      el("h2", {}, "Hva det henger sammen med"), together.length ? together : el("p", {}, under.length ? "Bare tjenestene over." : "Vi har ikke funnet noen koblinger i dataene."),
      el("h2", {}, "Kilder"), sourceOf(n), openableSources(sourcesOf(n)),
      el("p", { class: "xnote" }, "Det KI har skrevet eller funnet, er merket. Resten er opplysninger fra kildene, eller koblinger vi har laget av dem.")], n.id, true);
  }
  // The window over what is chosen: a point, a ministry, a theme or a perspective.
  function whole() {
    if (chosen >= 0) { details(chosen); return; }
    const own = nodes => nodes.flat(9).filter(n => n && n.id !== "xp-pname"), of = j => sides[nodes[j].side].name;   // the window has the name in its own heading
    if (theme >= 0) exploreView.window(pyramidPerspectives.themeName(theme), [...own(pyramidPerspectives.themePanel(theme, j => down[j].length, of)), twinSources()], null, true);
    else if (view >= 0) exploreView.window(pyramidPerspectives.list[view].name, [...own(pyramidPerspectives.panel(view)), twinSources()], null, true);
    else if (side >= 0) exploreView.window(sides[side].whole, sideWhole(side), null, true);
  }
  // The build's inputs behind one kind of point. A document we only know from a list names that list.
  const sourcesOf = n => { const from = { law: /^lovdata/, forskrift: /^lovdata/, form: /oppgaveregisteret/, service: /^lovdata/ }[n.t]; return from ? (body.provenance || []).filter(p => from.test(p.source || "")) : []; };
  const foundIn = n => (n.named_in || ["title"]).map(place => ({ title: "tittelen", description: "beskrivelsen i Kudos" })[place]).join(" og ");
  // Statens vegvesen's normals stand in Kudos' list as guidelines, but set requirements. The page says so in the words of Statens vegvesen, and claims no more.
  const normalText = n => n.kind === "normal" ? el("p", {}, "Dette er en normal, etter tittelen. Statens vegvesen skriver at vegnormalene er kravdokumenter, og at veiledninger er hjelpedokumenter. ", outside(NORMALS_PAGE, "Les hva Statens vegvesen skriver om håndbøkene")) : null;
  const listedText = n => n.listed_in ? [normalText(n), el("p", {}, `Utgitt ${publishedOn(n)}. Vi har hentet tittel, dato og lenke fra listen ${n.listed_in === "Kudos" ? "i Kudos (DFØ)" : "på " + n.listed_in}, men ikke lest dokumentet. Vi har ikke kontrollert om det fortsatt gjelder.`)] : null;
  function choose(i, turnTo) {
    const n = nodes[i], under = down[i], places = new Set([n, ...under.map(j => nodes[j])].flatMap(o => o.m));
    chosen = i; hidden.delete(n.layer); if (side >= 0 && side !== n.side) side = -1;
    if (turnTo) move({ turn: sides[n.side].mid, zoom: 1 });
    show(lead(n.name, [about(n), marks(n)], more("Se detaljer, KI-analyse og kilder"), sourceOf(n)), listedText(n),
      n.t === "service" && n.unreviewed ? el("p", { class: "xnote" }, "Utkast til tjenestetype skrevet av KI (" + aiWrote([n]) + "). Ingen jurist har vurdert det.") : null,
      n.tied_by_ai ? el("p", { class: "xnote" }, "KI har lest dokumentet og funnet hvilke lover og forskrifter det handler om: " + readByModels([n]) + "Ingen jurist har kontrollert det.") : null,
      n.tied_by_program ? el("p", { class: "xnote" }, `Et program har funnet henvisningene til lover og forskrifter i ${n.listed_in ? foundIn(n) : "teksten"}. Ingen har kontrollert dem.${n.listed_in ? " Et eldre dokument kan mene en tidligere lov eller forskrift med samme navn." : ""}`) : null,
      n.layer > 1 ? el("p", { class: "xnote" }, placedText(n)) : null,
      n.layer < 2 ? el("p", {}, under.length ? (under.length === 1 ? "Ett dokument, én tjeneste eller ett skjema står rett under" : count(under.length) + " dokumenter, tjenester og skjemaer står rett under") + (places.size > 1 ? ", og de er fordelt på " + places.size + " departementer." : ", hos samme departement.") : "Ingenting i dataene står rett under.") : null,
      n.t === "service" ? sectionsOf(n) : null, pyramidGroups.who(n),
      up[i].length ? [el("h2", {}, n.layer === 1 ? `Gitt med hjemmel i (${up[i].length})` : `Viser til (${up[i].length})`), list(up[i], i, 12)] : n.layer === 1 ? el("p", { class: "xnote" }, "Lovdata oppgir ingen hjemmel for forskriften som finnes i dataene.") : null,
      LAYERS.map((l, layer) => { const some = under.filter(j => nodes[j].layer === layer); return some.length ? [el("h2", {}, `${l.many} under (${count(some.length)})`), list(some, i)] : null; }));
    ask(); tell();
  }
  const byUse = (a, b) => down[b.i].length - down[a.i].length || a.i - b.i;
  // One publisher with many documents would hide the others, so each has its own count and list. In the order of the alphabet: a count says nothing of how much guidance there is.
  function byPublisher(guides) {
    const from = [...new Set(guides.map(n => n.issuer))].sort((a, b) => a.localeCompare(b, "nb")).map(issuer => [issuer, guides.filter(n => n.issuer === issuer)]);
    if (from.length < 2) return list(guides.map(n => n.i), undefined, 6);
    return [el("p", { class: "xnote" }, "Fordelt på hvem som har utgitt dokumentene. Antallet sier ikke hvor mye veiledning noen gir: et dokument kan være på noen få ark eller en hel bok."),
      from.map(([issuer, own]) => { const normals = own.filter(n => n.kind === "normal").length;
        return el("details", { class: "more" }, el("summary", {}, `${issuer} (${count(own.length)}${normals ? `, ${count(normals)} av dem er normaler` : ""})`), list(own.map(n => n.i), undefined, 6)); })];
  }
  const sideMoney = s => s.amount === null ? null : el("p", {}, `${kroner(s.amount / 1000)} i statsbudsjettet for ${body.data.budget.year}, ${shareOf(s)} av utgiftene. `, pyramidMoney.wasWords(s.i, s.amount), s.widened ? "Siden er tegnet bredere enn det, så den kan ses." : "");
  const sideLinks = s => body.data.ministries.includes(s.whole) ? el("div", { class: "xsrc" }, el("a", { href: "#departementer/" + enc(s.whole) }, "Åpne departementets side i portalen"), s.amount === null ? null : el("a", { href: "#departementer/" + enc(s.whole) + "/budsjett" }, "Se budsjettet")) : null;
  const inSide = i => { const here = nodes.filter(n => n.side === i); return { here, laws: here.filter(n => n.layer === 0).sort(byUse), cross: here.filter(n => n.crosses).sort(byUse), guides: here.filter(n => n.layer === 2).sort((a, b) => (b.published || "").localeCompare(a.published || "") || a.i - b.i) }; };
  function face(i) {
    const s = sides[i], { laws } = inSide(i);
    side = i; chosen = view = theme = -1; move({ turn: s.mid, zoom: 1 });
    show(lead(s.whole, body.data.ministries.includes(s.whole) ? "Departement" : "Lovdata oppgir ikke departement for det som ligger her", sideMoney(s), more("Se alle detaljer og kilder"), sideLinks(s)),
      laws.length ? [el("h2", {}, "Lover, de med mest under seg først"), list(laws.map(n => n.i), undefined, 8)] : el("p", {}, "Ingen lover ligger her."));
    ask(); tell();
  }
  // Everything about one side, for the window.
  function sideWhole(i) {
    const s = sides[i], { here, laws, cross, guides } = inSide(i);
    return [sideMoney(s), sideLinks(s), s.n[1] ? el("p", { class: "xnote" }, REGULATIONS_HOLD) : null,
      s.n[2] ? null : el("p", {}, "Vi har ikke hentet veiledning på dette området ennå. Det betyr ikke at den ikke finnes."),
      here.some(n => n.listed_in) ? el("p", { class: "xnote" }, "Veiledningen her er ikke komplett. " + OLDER) : null,
      laws.length ? [el("h2", {}, "Lover, de med mest under seg først"), list(laws.map(n => n.i), undefined, 12)] : el("p", {}, "Ingen lover ligger her."),
      guides.length ? [el("h2", {}, `Veiledning, nyeste først (${count(guides.length)})`), byPublisher(guides)] : null,
      cross.length ? [el("h2", {}, `Forskrifter som bare bygger på andres lover (${count(cross.length)})`), list(cross.map(n => n.i), undefined, 6)] : null,
      el("h2", {}, "Kilder"), openableSources(body.provenance || [])];
  }
  // A perspective rests on SSB's figures and on the laws. The link at each figure and law leads to the place itself.
  const twinSources = () => openableSources((body.provenance || []).filter(p => /^(ssb|lovdata)/.test(p.source || "")));
  // One perspective on the country: its themes stand round the pyramid. -1 puts it away.
  function look(i) {
    view = i; chosen = side = theme = -1; if (i >= 0) money = false;
    if (i < 0) { overview(); move({ zoom: 1 }); return; }
    move({ zoom: 1, tilt: SIDE }); show(pyramidPerspectives.panel(i), more("Åpne i et større vindu"), twinSources()); ask(); tell();
  }
  function lookAt(i) {
    view = pyramidPerspectives.viewOf(i); theme = i; chosen = side = -1; money = false; move({ zoom: 1, tilt: SIDE });
    show(pyramidPerspectives.themePanel(i, j => down[j].length, j => sides[nodes[j].side].name), more("Åpne i et større vindu"), twinSources()); ask(); tell();
  }
  // The spending in the picture, or out of it. The themes stand where the amounts need room, so they are put away.
  function pay(on) { money = on; if (lit) { pressed(); ask(); return; } if (on && view >= 0) { view = theme = -1; overview(); } if (chosen < 0 && side < 0) overview(); pressed(); ask(); }
  const shareOf = s => (Math.round(s.share * 1000) / 10).toLocaleString("nb-NO", { minimumFractionDigits: 1 }) + " %";
  // What the width of a side means, what is counted, and which sides are drawn wider than their share.
  function widthWords() {
    const paid = body.data.budget, all = sides.filter(s => s.amount !== null), thin = all.filter(s => s.widened), none = sides.filter(s => s.amount === null && body.data.ministries.includes(s.whole)), loose = sides.find(s => !body.data.ministries.includes(s.whole)), names = some => some.map(s => s.name).join(", ").replace(/, ([^,]*)$/, " og $1");
    if (!paid) return el("p", { class: "xnote" }, "Vi fikk ikke hentet statsbudsjettet. Bredden på hver side følger derfor hvor mye som ligger på den.");
    return [el("p", {}, `Bredden på hver side viser hvor stor del av utgiftene i statsbudsjettet for ${paid.year} departementet har. Utgiftene er på ${kroner(all.reduce((sum, s) => sum + s.amount, 0) / 1000)}. Pensjoner og andre utgifter i folketrygden er med. Lån og overføringen til oljefondet er ikke med. Bredden sier bare hvor mye penger departementet har på budsjettet. Den sier ikke hvor viktig departementet er, eller hvor mye regelverk det har.`),
      thin.length || none.length || loose ? el("p", { class: "xnote" }, thin.length ? `${names(thin)} er tegnet bredere enn andelen sin, så de kan ses og trykkes på.` : "", none.length ? ` ${names(none)} har ikke eget tall her, og er tegnet like smalt. Utgiftene står hos Finansdepartementet i statsregnskapet.` : "", loose ? ` «${loose.name}» er ikke et departement, og er også tegnet like smalt.` : "") : null];
  }
  function crossingWords() {
    const on = nodes.filter(n => n.onLaw).length, cross = nodes.filter(n => n.crosses).length;
    return el("p", { class: crossing ? "pcross" : null }, `${count(cross)} av ${count(on)} forskrifter med hjemmel i lov bygger bare på lover som andre departementer har ansvar for.`, crossing ? " De er røde i pyramiden." : ["  ", el("button", { type: "button", class: "lnk", "data-pcross": "1" }, "Vis dem")]);
  }
  const OLDER = "Rundskriv og veiledere fra før 2016 er stort sett ikke med, og vi har ikke kontrollert om de som er med, fortsatt gjelder.";
  // The table sets the ministries side by side, so it says itself that the count of guidance is no measure of a ministry (issue #720). The publisher with the most is named.
  function guidanceWords() {
    const guides = nodes.filter(n => n.layer === 2), of = new Map();
    for (const n of guides) of.set(n.issuer, (of.get(n.issuer) || 0) + 1);
    const [most, many] = [...of].sort((a, b) => b[1] - a[1])[0] || [];
    return most ? el("p", { class: "xnote" }, `«Veil.» er antall dokumenter vi har hentet, også fra etatene under departementet. Det måler ikke hvor mye veiledning et departement gir: ${count(many)} av ${count(guides.length)} er fra ${most}. Velg et departement for å se antallet per utgiver.`) : null;
  }
  function overview() {
    chosen = side = -1; tell();
    if (money) { show(pyramidMoney.overview(sides)); ask(); return; }
    const left = body.data.left_out, sources = [...new Set((body.provenance || []).map(p => p.attribution).filter(Boolean))];
    show(el("h2", { id: "xp-pname", tabindex: "-1" }, "Én side per departement, med lovene øverst"),
      el("p", {}, "Dra for å snu pyramiden. Velg et departement eller et punkt for å se hva det bygger på, og hva som står under. Knappene over bildet viser og skjuler delene."), pyramidPerspectives.doors(), widthWords(), pyramidMoney.there ? el("p", {}, "Pengene inn til staten står til venstre for pyramiden, og pengene ut til høyre.") : null, openableSources(body.provenance || []), crossingWords(),
      el("table", {}, el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "Departement"), LAYERS.map(l => el("th", { scope: "col", class: "num" }, l.column)))),
        el("tbody", {}, [...sides].sort((a, b) => a.mid - b.mid).map(s => el("tr", {}, el("td", {}, el("button", { type: "button", class: "lnk", "data-ps": s.i }, s.name), s.amount === null ? null : el("small", { class: "pshare" }, shareOf(s) + " av utgiftene")), s.n.map(n => el("td", { class: "num" }, count(n))))))), guidanceWords(),
      el("h2", {}, "Hva er fakta, og hva har vi regnet ut?"),
      el("p", { class: "xnote" }, "Fakta: Lovdata oppgir departementet for hver lov og forskrift, og hvilken lov en forskrift bygger på."),
      el("p", { class: "xnote" }, "Regnet ut av oss: Tjenester og skjemaer ligger hos departementet for det de viser mest til. Veiledning ligger hos departementet som har utgitt den, eller som utgiveren hører til i statsbudsjettet. Vet vi ikke det, ligger den hos departementet for det den viser mest til. Koblingene fra veiledning og tjenester er ikke validert."),
      el("p", { class: "xnote" }, `Mangler: ${count(left.forms)} skjemaer uten hjemmel i dataene er ikke tegnet. ${OLDER} `, (([, name, href]) => outside(href, "Se alle rundskrivene fra departementene (" + name + ")"))(sourcePage("ministry-circulars"))),
      el("details", { class: "fine" }, el("summary", {}, "Mer om dataene og kildene"), (body.caveats_nb || []).map(c => el("p", { class: "xnote" }, c)), el("ul", {}, sources.map(s => el("li", { class: "xnote" }, s)))),
      el("p", { class: "xnote" }, el("a", { href: "#feedback" }, "Si fra om noe er feil")));
    ask();
  }
  const heading = () => { const h = $("pname"); if (h) h.focus({ preventScroll: true }); };  // the button that was pressed is gone, so the focus goes to what it opened

  // ---- the view's own elements, and what the reader does --------------------------------------------------------------------
  function shell() {
    const button = (id, words, name) => el("button", { type: "button", class: "btn", id: "xp-" + id, "aria-label": name || null }, words);
    const chip = (more, token, words, n) => el("button", { type: "button", class: "pchip", ...more }, el("span", { class: "xdot", style: `--dot:var(${token})` }), words, n ? el("span", { class: "pcount" }, " " + n) : null);
    $("prow").replaceChildren(el("div", { id: "xp-players" }, pyramidPerspectives.there ? el("div", { class: "pchips pviews", role: "group", "aria-label": "Se landet på tre måter" }, pyramidPerspectives.list.map((p, i) => el("button", { type: "button", class: "pchip", "data-pv": i }, p.short))) : null, el("div", { class: "pchips", role: "group", "aria-label": "Vis eller skjul deler av bildet" },
          LAYERS.map((l, layer) => chip({ "data-pl": layer }, l.colour, l.many, count(nodes.filter(n => n.layer === layer).length))), chip({ id: "xp-pcross" }, "--chg", "Krysser departement"),
          pyramidMoney.there ? chip({ id: "xp-pmoney" }, "--accent", "Utgifter per departement") : null), el("ul", { id: "xp-pkey", "aria-label": "Hva fargene betyr" })));
    $("pbody").replaceChildren(
      el("div", { id: "xp-pstage" }, el("canvas", { id: "xp-pcanvas", tabindex: "0", role: "application", "aria-label": "Pyramiden. Pil til venstre og høyre snur den, pil opp og ned vipper den, pluss og minus zoomer, Enter åpner detaljene om punktet du har valgt, Escape viser hele. Listene ved siden av har det samme innholdet." }),
        el("button", { type: "button", class: "btn pri", id: "xp-pmore", "data-pmore": "1", hidden: "" }, "Se detaljer"),
        el("div", { id: "xp-ptools" }, button("pside", "Fra siden"), button("pabove", "Ovenfra"), button("pleft", "←", "Snu mot venstre"), button("pright", "→", "Snu mot høyre"), button("pout", "−", "Zoom ut"), button("pin", "+", "Zoom inn"))));
  }
  function nearest(x, y) {
    let best = -1; let least = (matchMedia("(pointer: coarse)").matches ? 22 : 12) ** 2;
    for (const n of nodes) {
      if (!shown(n.i) || n.i !== top && (!facing.has(n.fold) || (side >= 0 && chosen < 0 && n.side !== side))) continue;
      let d = (drawn[n.i][0] - x) ** 2 + (drawn[n.i][1] - y) ** 2;
      if (chosen >= 0 && (up[chosen].includes(n.i) || down[chosen].includes(n.i))) d *= 0.3;  // what is lit is easier to hit than what is faded
      if (d < least) { least = d; best = n.i; }
    }
    return best;
  }
  function all() { view = theme = -1; overview(); move({ zoom: 1 }); }
  // What is chosen in the pyramid now, as explore.js names it.
  const now = () => chosen >= 0 ? { kind: "punkt", id: nodes[chosen].id } : theme >= 0 ? { kind: "tema", id: pyramidPerspectives.themeId(theme) } : view >= 0 ? { kind: "syn", id: pyramidPerspectives.list[view].id } : side >= 0 ? { kind: "departement", id: sides[side].whole } : null;
  const tell = () => { if (told && !quiet) told(now()); };
  function bind() {
    const canvas = $("pcanvas"), fingers = new Map();
    let went = 0, apart = 0;
    const press = e => {
      const t = e.target.closest("button"); if (!t) return;
      if (t.dataset.pmore) whole();
      else if (t.dataset.pn) { choose(+t.dataset.pn, true); heading(); }
      else if (t.dataset.ps) { face(+t.dataset.ps); heading(); }
      else if (t.dataset.pv) { const i = +t.dataset.pv; look(view === i && theme < 0 && t.closest(".pviews") ? -1 : i); heading(); }
      else if (t.dataset.pt) { lookAt(+t.dataset.pt); heading(); }
      else if (t.dataset.pl) { const layer = +t.dataset.pl; if (hidden.has(layer)) hidden.delete(layer); else hidden.add(layer); pressed(); ask(); }
      else if (t.id === "xp-pmoney") pay(!money);
      else if (t.id === "xp-pcross" || t.dataset.pcross) { crossing = !crossing; pressed(); if (chosen < 0 && side < 0 && !lit) { overview(); if (t.dataset.pcross) heading(); } ask(); }
    };
    $("pbody").addEventListener("click", press); $("ppanel").addEventListener("click", press); $("prow").addEventListener("click", press); $("mbody").addEventListener("click", press);
    for (const [id, act] of [["pside", () => tilt(SIDE)], ["pabove", () => tilt(ABOVE)], ["pleft", () => turn(-0.35)], ["pright", () => turn(0.35)], ["pin", () => zoom(1.35)], ["pout", () => zoom(1 / 1.35)]]) $(id).addEventListener("click", act);
    canvas.addEventListener("pointerdown", e => { canvas.setPointerCapture(e.pointerId); fingers.set(e.pointerId, [e.offsetX, e.offsetY]); if (fingers.size === 1) went = 0; apart = 0; });
    canvas.addEventListener("pointermove", e => {
      const was = fingers.get(e.pointerId); if (!was) return;
      const dx = e.offsetX - was[0], dy = e.offsetY - was[1]; fingers.set(e.pointerId, [e.offsetX, e.offsetY]); went += Math.abs(dx) + Math.abs(dy);
      if (went < 5) return;
      goal = null;
      if (fingers.size === 2) { const [a, b] = [...fingers.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (apart) zoom(d / apart); apart = d; return; }
      cam.turn -= dx * 0.007 / Math.sqrt(cam.zoom); cam.tilt = Math.max(0, Math.min(ABOVE, cam.tilt + dy * 0.006 / Math.sqrt(cam.zoom))); pressed(); ask();
    });
    const lift = e => {
      if (!fingers.delete(e.pointerId) || went >= 5 || e.type !== "pointerup") return;
      const x = e.offsetX, y = e.offsetY, hit = names.find(([b]) => x > b[0] - 4 && x < b[2] + 4 && y > b[1] - 8 && y < b[3] + 8);
      if (hit) { face(hit[1]); return; }
      const meant = view >= 0 && chosen < 0 ? pyramidPerspectives.hit(x, y) : -1;
      if (meant >= 0) { lookAt(meant); return; }
      const i = nearest(x, y);
      if (i >= 0 && i === chosen) details(i);   // a second press on the point that is chosen opens its window
      else if (i >= 0) choose(i); else if (lit) { if (lit && told) told(null); else overview(); } else if (view >= 0) { if (chosen >= 0 && theme >= 0) lookAt(theme); else look(view); } else if (chosen >= 0) { if (side >= 0) face(side); else overview(); }
    };
    canvas.addEventListener("pointerup", lift); canvas.addEventListener("pointercancel", lift);
    canvas.addEventListener("wheel", e => { if (!e.ctrlKey && !e.metaKey) return; e.preventDefault(); zoom(Math.exp(-e.deltaY * 0.0015)); }, { passive: false });
    canvas.addEventListener("keydown", e => {
      const act = { ArrowLeft: () => turn(-0.25), ArrowRight: () => turn(0.25), ArrowUp: () => tilt(cam.tilt - 0.15), ArrowDown: () => tilt(cam.tilt + 0.15), "+": () => zoom(1.25), "=": () => zoom(1.25), "-": () => zoom(0.8), Enter: () => { if (chosen >= 0) details(chosen); }, Escape: all }[e.key];
      if (act) { e.preventDefault(); act(); }
    });
    new ResizeObserver(() => { W = $("pstage").clientWidth; H = $("pstage").clientHeight; if (W && H) draw(); }).observe($("pstage"));
    const recolour = () => { colours(); ask(); };
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", recolour);
    new MutationObserver(recolour).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  }
  // The build's answer, read once: this view and the small pyramid on the front page (front_pyramid.js) stand on the same points.
  let got = null;
  const load = () => got = got || api("/pyramid").then(read).catch(error => { got = null; throw error; });
  const model = () => ({ nodes, up, down, folds, sides, corner, BANDS, colours: LAYERS.map(l => l.colour), sources: body.provenance || [] });
  // Shown in `into`, the element explore.js keeps for it. The first time it is seen from above, every side at once, and then tips up into the pyramid.
  function open(into, also) {
    box = into;
    if (!ready) {
      $("pbody").replaceChildren(el("p", { class: "xnote", role: "status" }, "Henter …"));
      ready = Promise.all([load(), also]).then(() => {
        shell(); colours(); bind();
        const most = sides.reduce((a, b) => b.part > a.part ? b : a);
        cam.turn = body.data.budget ? most.from : (sides.find(s => s.whole.startsWith("Helse")) || sides[0]).mid;  // the edge of the widest side, so that it and smaller ones are seen at once
         cam.tilt = still() ? SIDE : ABOVE;
        overview(); tilt(SIDE); return true;
      }).catch(error => { ready = null; $("pbody").replaceChildren(el("p", { class: "error xfail", role: "alert" }, "Det gikk ikke å hente pyramiden: " + error.message, " ", el("a", { href: "#" }, "Tilbake til forsiden"))); return false; });
    }
    return ready;
  }
  // One choice, made from outside: false when the build has nothing by that name. null puts away what is chosen here.
  function select(sel) {
    const find = { punkt: () => nodes.findIndex(n => n.id === sel.id), departement: () => sides.findIndex(s => s.whole === sel.id), tema: () => pyramidPerspectives.themeAt(sel.id), syn: () => pyramidPerspectives.at(sel.id) }[sel ? sel.kind : ""];
    const i = find ? find() : -1; if (sel && i < 0) return false;
    quiet = true;
    try { if (!sel) { if (now()) all(); } else ({ punkt: () => choose(i, true), departement: () => face(i), tema: () => lookAt(i), syn: () => look(i) })[sel.kind](); } finally { quiet = false; }
    return true;
  }
  // What the money, a search or a filter lights. `given`: { nodes, near, sides } or null. `left`: what the filters leave, or null. `from`: where the ties to the money leave the picture.
  function light(given, left, from) {
    const turnTo = !given || given === lit ? -1 : given.sides.size ? [...given.sides.keys()][0] : given.nodes.size ? nodes[[...given.nodes][0]].side : -1;  // the ministry with the largest amount comes to the front
    lit = given; only = left; ends = from || []; if (given && turnTo >= 0) move({ turn: sides[turnTo].mid, zoom: 1, tilt: SIDE }); ask();
  }
  // What the table beside the pyramid shows of each item, with the same marks.
  const madeBy = n => !n.unreviewed ? null : n.t === "service" ? "utkast skrevet av KI (" + aiWrote([n]) + ")" : n.tied_by_ai ? "koblet av KI" : "koblet av et program";
  const listed = n => n.listed_in ? `utgitt ${publishedOn(n)}, ikke kontrollert om det fortsatt gjelder` : null;
  const remarks = n => [listed(n), n.unreviewed ? "Ikke validert: " + madeBy(n) : null, waits(n)].filter(Boolean).join("; ");
  const items = () => nodes.map(n => {
    const at = n.layer < 2 ? atLovdata({ kind: n.t, eli: n.eli }) : null, source = n.t === "guidance" ? [n.url, n.listed_in || n.issuer] : at ? [n.eli, "Lovdata"] : ["#" + PAGE_OF(n)[0] + enc(n.id), "Portalen"];
    return { id: n.id, name: n.name, type: KIND[n.t], ministry: n.m.map(m => sides[m].whole), up: up[n.i].length, down: down[n.i].length, changed: n.changed || null, crosses: n.crosses, marks: () => [marks(n), n.unreviewed ? el("span", { class: "kind" }, " " + madeBy(n)) : null, listed(n) ? el("span", { class: "kind" }, " " + listed(n)) : null], remarks: remarks(n), source, outside: source[1] !== "Portalen" };
  });
  const sources = () => openableSources(body.provenance || []);
  // The time line's own drawing on top, or null; `spin` turns the pyramid a little for each picture while it plays.
  function through(m, spin) { moment = m; if (spin && !goal && chosen < 0 && side < 0 && !lit) cam.turn += spin; ask(); }
  return { open, through, select, light, heading, items, sources, load, model, onChoice: tell => { told = tell; }, details: () => { if (chosen >= 0) details(chosen); } };
})();
