// ---- the shape of the law pyramid: where each point stands (issue #497) -----------------------------------------------------
// Worked out from the ministries, the items, their ties and the state budget. The pyramid itself (pyramid.js) and the small
// picture of it on the front page (front_pyramid.js) both stand on this, so a point has the same place in both.
// The front page reads an answer of its own with what the small picture needs and no more (/v1/pyramid-picture, issue #1072).
const pyramidShape = (() => {
  const COLOURS = ["--law", "--reg", "--ok", "--svc"];   // laws, regulations, guidance, services and forms
  const LAYER_OF = { law: 0, forskrift: 1, guidance: 2, service: 3, form: 3 };
  // The order round the pyramid is this view's own: ministries whose work meets often stand beside each other. One that is not here comes last.
  const ORDER = ["Helse", "Barne", "Kunnskap", "Kultur", "Arbeids", "Kommunal", "Digital", "Statsminister", "Stortinget", "Utenriks", "Forsvar", "Justis", "Finans", "Nærings", "Landbruk", "Klima", "Energi", "Samferdsel"];
  // A side takes its ministry's share of the state budget of the way round. One narrower than this could not be seen or pressed, so it gets this much.
  const LEAST = 6 / 360, FOLD = Math.PI / 9;
  const BANDS = [[0.07, 0.36], [0.4, 0.76], [0.8, 0.88], [0.92, 1.1]], TOP = "law:1814-05-17-0", TURN = Math.PI * 2;
  const shortName = m => m.replace("departementet", "").replace(/(omsorg|beredskap|distrikt|Kunnskap|Forsvar|Samferdsel|inkludering|likestilling|forvaltning)s$/, "$1");
  function set(n, f, r, angle) {  // a part is flat, so a point's distance from the middle grows towards the edges of its part
    const d = r * Math.cos(f.half) / Math.cos(angle - f.mid);
    n.fold = f.at; n.angle = angle; n.x = d * Math.sin(angle); n.z = d * Math.cos(angle); n.y = 0.78 - 1.3 * r;
  }
  const corner = (f, r, angle) => { const p = {}; set(p, f, r, angle); return p; };

  // `paid`: what each ministry was granted, by its place in `ministries`, or null in a build without a budget.
  function of(ministries, found, links, paid) {
    const nodes = found.map((n, i) => ({ ...n, i, layer: LAYER_OF[n.t], side: n.m.length ? n.m[0] : ministries.length })), up = nodes.map(() => []), down = nodes.map(() => []);
    for (const [a, b] of links) { up[a].push(b); down[b].push(a); }
    for (const list of up) list.sort((a, b) => nodes[a].layer - nodes[b].layer || a - b);
    for (const list of down) list.sort((a, b) => down[b].length - down[a].length || a - b);
    const top = nodes.findIndex(n => n.id === TOP), all = [...ministries, ...(nodes.some(n => !n.m.length) ? ["Uten departement i kilden"] : [])];
    const sides = all.map((name, i) => ({ i, whole: name, name: shortName(name), n: COLOURS.map((_, layer) => nodes.filter(n => n.side === i && n.layer === layer).length) }));
    let folds = [], named = [];
    // A wide side is folded into flat parts. One flat side over a third of the way round would cut so far in that it looked much smaller than its share.
    const foldAt = (s, angle) => folds[s.first + Math.max(0, Math.min(s.many - 1, Math.floor((angle - s.from) / (s.to - s.from) * s.many)))];
    // The part of the way round each side takes: its share of the budget, and the least for those below it. Without a budget in the build, by how much stands on it.
    function shareOut() {
      const amount = s => (paid && paid.amounts[s.i]) || 0, all = sides.reduce((sum, s) => sum + amount(s), 0);
      for (const s of sides) { s.amount = paid ? paid.amounts[s.i] ?? null : null; s.share = s.amount === null ? null : s.amount / all; s.widened = false; }
      if (!paid) { const size = s => Math.sqrt(s.n.reduce((a, b) => a + b)) + 6, whole = sides.reduce((sum, s) => sum + size(s), 0); for (const s of sides) s.part = size(s) / whole; return; }
      for (let more = true; more;) {
        const wide = sides.filter(s => !s.widened), rest = 1 - (sides.length - wide.length) * LEAST, pool = wide.reduce((sum, s) => sum + amount(s), 0);
        for (const s of sides) s.part = s.widened ? LEAST : amount(s) / pool * rest;
        const thin = wide.filter(s => s.part < LEAST); more = thin.length > 0; for (const s of thin) s.widened = true;
      }
    }
    function place() {
      const rank = s => { const at = ORDER.findIndex(o => s.whole.startsWith(o)); return at < 0 ? ORDER.length : at; };
      shareOut();
      let angle = 0; folds = [];
      for (const s of [...sides].sort((a, b) => rank(a) - rank(b) || a.i - b.i)) {
        s.from = angle; angle += s.part * TURN; s.to = angle; s.mid = (s.from + s.to) / 2; s.half = (s.to - s.from) / 2; s.first = folds.length; s.many = Math.ceil((s.to - s.from) / FOLD - 1e-9);
        for (let k = 0, step = (s.to - s.from) / s.many; k < s.many; k++) folds.push({ at: folds.length, s, from: s.from + k * step, to: s.from + (k + 1) * step, mid: s.from + (k + 0.5) * step, half: step / 2 });
      }
      named = [];
      for (const s of sides) for (let layer = 0; layer < BANDS.length; layer++) {
        const list = nodes.filter(n => n.side === s.i && n.layer === layer && n.i !== top), [inner, outer] = BANDS[layer], span = s.half * 1.8;
        if (!list.length) continue;
        const rows = Math.max(1, Math.round((outer - inner) / Math.sqrt((outer ** 2 - inner ** 2) / 2 * span / list.length)));
        const put = (n, row, part) => { const angle = s.from + s.half * 0.1 + part * span; set(n, foldAt(s, angle), inner + (outer - inner) * (row + 0.5) / rows, angle); };
        if (layer === 0) {  // the laws with most under them stand highest
          list.sort((a, b) => down[b.i].length - down[a.i].length || a.i - b.i);
          list.slice(0, 9).forEach((n, k) => { n.rank = k; named.push(n); });
          const room = [...Array(rows)].map((_, j) => inner + (outer - inner) * (j + 0.5) / rows), whole = room.reduce((a, b) => a + b);
          let used = 0, k = 0;
          room.forEach((r, j) => { used += r; const end = j === rows - 1 ? list.length : Math.round(list.length * used / whole), many = end - k; for (let q = 0; k < end; k++, q++) put(list[k], j, (q + 0.5) / many); });
        } else {  // the rest stand below what they rest on, as far as there is room
          for (const n of list) { const over = up[n.i].map(j => nodes[j]).filter(o => o.side === s.i && o.angle !== undefined).map(o => o.angle); n.near = over.length ? over.reduce((a, b) => a + b) / over.length : s.mid; }
          list.sort((a, b) => a.near - b.near || a.i - b.i);
          const columns = Math.ceil(list.length / rows);
          list.forEach((n, k) => put(n, k % rows, (Math.floor(k / rows) + 0.5) / columns));
        }
      }
      named.sort((a, b) => a.rank - b.rank);
      if (top >= 0) Object.assign(nodes[top], { x: 0, z: 0, y: 0.78, angle: sides[nodes[top].side].mid });
    }
    place();
    return { nodes, up, down, sides, folds, named, top };
  }
  // The small picture's answer: `kinds` is how many there are of each kind, in the order they stand, `m` the ministries and `up` the ties of each,
  // one number where there is only one. Only those that can light up have a name, and only ties nobody has checked say who made them.
  function picture(d) {
    const some = v => Array.isArray(v) ? v : [v], kinds = d.kinds.flatMap(([t, n]) => Array(n).fill(t));
    const found = kinds.map((t, i) => ({ ...(i === d.top ? { id: TOP } : {}), t, m: some(d.m[i]), name: d.names[i] || "", ...(i in d.made_of ? { unreviewed: true, ...d.made[d.made_of[i]] } : {}) }));
    return of(d.ministries, found, d.up.flatMap((list, i) => some(list).map(j => [i, j])), d.amounts ? { amounts: d.amounts } : null);
  }
  return { of, picture, corner, BANDS, COLOURS };
})();
