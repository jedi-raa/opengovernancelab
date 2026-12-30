// ---- the stack of laws: the third view in the picture on "Lovendringer" (issue #963; the owner, 27 December 2026) ----
// "Are we just adding complexity to our society, or are we also simplifying?" Every law is one sheet, and each of its sections is a piece of the
// sheet, as wide as its text is long. A new law falls in from the top, a repealed one is pulled out to the right, and a change comes in from the
// left and makes the section wider. Three counts in the corner follow the time that is shown.
// Everything is counted from one file, /v1/law-stack, asked for only when the reader opens the view. What is not known is said and drawn: a law with
// no text in the open files is striped, and the counts that need its text are given as a range. Nothing is scored, and more text is never called a burden.
const lawStack = (() => {
  const DAY = 864e5, PAGE = 2600, FAR = 1e9, SVG_W = 160, STEPS = 110;
  const PERIODS = [["Siden 2001", null], ["Siste 10 år", 10], ["Siste 5 år", 5], ["Siste 12 måneder", 1]], COUNTS = [["lover", "--law"], ["paragrafer", "--v-barnehage"], ["sider tekst", "--reg"]];
  const clamp = (x, a, b) => Math.max(a, Math.min(b, x)), ease = x => x <= 0 ? 0 : x >= 1 ? 1 : x * x * (3 - 2 * x), sum = (rows, f) => rows.reduce((n, r) => n + f(r), 0), minus = n => (n > 0 ? "+" : n < 0 ? "−" : "") + number(Math.abs(n));
  const low = (list, x) => { let a = 0, b = list.length; while (a < b) { const m = (a + b) >> 1; if (list[m] < x) a = m + 1; else b = m; } return a; };
  const middle = list => [...list].sort((a, b) => a - b)[list.length >> 1] || 0, mean = list => list.length ? sum(list, n => n) / list.length : 0;
  const step = (times, x) => { let j = times.length - 1; while (j > 0 && times[j] > x) j--; return j; };
  const long = (s, x) => x >= s.end || x < s.days[0] ? 0 : s.sizes[step(s.days, x)];   // how long a section was on a day
  const alive = (law, x) => law.start <= x && law.end > x, size = (law, x) => law.sizes[step(law.days, x)], many = (law, x) => law.counts[step(law.days, x)];

  // The file's short lists as laws with sections; each law also gets its whole length and its number of sections after each change.
  function read(data) {
    const first = Date.parse(data.from), today = Math.round((Date.parse(data.to) - first) / DAY);
    // A law with no title is named by its date and number. The packs give some laws no number, and the id then ends in "-0" (or has none): such a
    // law is named by its date only, never "nr. 0".
    const name = (id, title) => { if (title) return title.split(" – ")[0].trim().replace(/([^.][^.])\.$/, "$1"); const [y, m, d, n] = id.split(":")[1].split("-").map(Number); return "Lov " + d + ". " + MONTH_NAMES[m - 1] + " " + y + (n > 0 ? " nr. " + n : ""); };
    const laws = data.laws.map(([id, title, start, end, sections, decided], i) => {
      const law = { i, id, name: name(id, title), start, end: end === null ? FAR : end, known: Boolean(sections), decided: decided ? Math.round((Date.parse(decided) - first) / DAY) : null, y: null, sections: (sections || []).map(([number, gone, ...pairs]) => ({ number, end: gone === null ? FAR : gone, days: pairs.filter((_, j) => j % 2 === 0), sizes: pairs.filter((_, j) => j % 2) })) };
      const days = new Set([start]); for (const s of law.sections) { for (const d of s.days) days.add(d); if (s.end < FAR) days.add(s.end); }
      law.days = [...days].filter(d => d >= start).sort((a, b) => a - b); law.sizes = law.days.map(d => sum(law.sections, s => long(s, d))); law.counts = law.days.map(d => sum(law.sections, s => long(s, d) ? 1 : 0));
      return law;
    });
    // One change is one law on one day, with the sections it touched.
    const changes = laws.flatMap(law => { const by = new Map(), add = (day, k) => { if (!by.has(day)) by.set(day, []); by.get(day).push(k); }; law.sections.forEach((s, k) => { for (const d of s.days) if (d > law.start && d >= 0) add(d, k); if (s.end < FAR) add(s.end, k); }); return [...by].map(([day, touched]) => ({ day, law, touched, at: day + (law.i * 37 % 90) / 100 })); }).sort((a, b) => a.at - b.at);
    // How long is a law we have no text for? Between what is usual for a law from before 2001 that still applies, and the average of those.
    const old = laws.filter(l => l.known && l.start < 0 && l.end === FAR), gone = laws.filter(l => l.known && l.end < FAR);
    const range = f => { const a = middle(old.map(l => f(l, -0.5))), b = mean(old.map(l => f(l, -0.5))); return [Math.min(a, b), clamp(mean(gone.map(l => f(l, l.end - 1))), Math.min(a, b), Math.max(a, b)), Math.max(a, b)]; };
    const unknown = { counts: range(many), sizes: range(size) }; for (const l of laws) if (!l.known) { l.days = [l.start]; l.sizes = [unknown.sizes[1]]; l.counts = [0]; }
    return { laws, changes, first, today, unknown, old, gone, fresh: laws.filter(l => l.start >= 0).sort((a, b) => a.start - b.start), left: laws.filter(l => l.end < FAR).sort((a, b) => a.end - b.end), waiting: data.counts && data.counts.changes_with_no_day_decided || 0, widest: Math.max(1, ...laws.flatMap(l => l.sizes)), measured: data.counts ? data.counts.changes_with_a_measured_length / data.counts.changes : null };
  }

  // The three counts on a day, each as [at least, in between, at most]. The laws are those found; how many were not is not known, and the page says so in words.
  function totals(model, x) {
    let laws = 0, dark = 0, counts = 0, sizes = 0; for (const l of model.laws) if (alive(l, x)) { laws++; if (!l.known) dark++; else { counts += many(l, x); sizes += size(l, x); } }
    return [[laws, laws, laws], model.unknown.counts.map(n => counts + dark * n), model.unknown.sizes.map(n => (sizes + dark * n) / PAGE)];
  }
  const rounded = ([least, mid, most], i) => i && most - least >= 1 ? "ca. " + number(Math.round(mid / (i === 1 ? 100 : 50)) * (i === 1 ? 100 : 50)) : number(Math.round(i ? mid : least));
  // `most`: the count at the start is the least it can have been, so that a rise is the most it can be.
  function moved(now, then, since, most = false) {
    const all = [0, 1, 2].map(k => Math.round((now[k] / then[k] - 1) * 100)), a = Math.min(...all), b = Math.max(...all);
    return most && a > 0 ? "opptil " + minus(b) + " %" : b - a < 3 ? minus(all[1]) + " % siden " + since : minus(a) + " til " + minus(b) + " %";
  }

  const dated = (model, x) => { const d = new Date(model.first + Math.floor(x) * DAY); return d.getUTCDate() + ". " + MONTH_NAMES[d.getUTCMonth()] + " " + d.getUTCFullYear(); }, yearOf = (model, x) => new Date(model.first + Math.floor(x) * DAY).getUTCFullYear();
  const pages = n => { const p = Math.round(n / PAGE); return p < 1 ? "under én side tekst" : p === 1 ? "1 side tekst" : number(p) + " sider tekst"; }, sectionsOf = n => number(n) + (n === 1 ? " paragraf" : " paragrafer");
  // The day a law went is said only when it is sure. Else the reader is told the day of the act that repealed it, and that the last day is not known.
  const went = (model, law) => el("p", {}, law.decided === null ? "Opphevet " + dated(model, law.end) + "." : "Opphevet ved vedtak av " + dated(model, law.decided) + ". Vi vet ikke sikkert hvilken dag den sluttet å gjelde.");
  function sayLaw(model, law, from, x) {
    if (!law.known) return [el("p", { class: "lp-t" }, law.name), went(model, law), el("p", { class: "soft" }, "Vi har ikke teksten. Loven var borte før den kunne hentes åpent, og bredden er bare et anslag.")];
    const at = Math.max(from - 0.5, law.start), a = size(law, at), b = size(law, x), n = sum(model.changes, c => c.law === law && c.day >= from && c.day <= x ? 1 : 0), pc = Math.round((b / a - 1) * 100);
    return [el("p", { class: "lp-t" }, law.name), el("p", {}, sectionsOf(many(law, x)) + ", " + pages(b) + "."), law.start >= from ? el("p", {}, "Ny " + dated(model, law.start) + ".") : null,
      el("p", {}, (n ? "Endret " + number(n) + (n === 1 ? " gang" : " ganger") : "Vi fant ingen endring") + " i perioden." + (n ? pc ? " Teksten vi har målt, er " + number(Math.abs(pc)) + " % " + (pc > 0 ? "lengre." : "kortere.") : " Vi har ikke målt noen endring i lengden." : "")),
      law.end === FAR ? el("p", {}, link("document/" + enc(law.id), "Åpne loven")) : went(model, law)].filter(Boolean);
  }

  // What the stack shows, in words and counted from the same rows. The same laws at both ends is the only comparison of length that needs no range.
  function facts(model) {
    const a = sum(model.old, l => size(l, -0.5)), b = sum(model.old, l => size(l, model.today)), n = sum(model.old, l => many(l, -0.5)), m = sum(model.old, l => many(l, model.today)), then = totals(model, -0.5)[0], now = totals(model, model.today)[0][0];
    return { now, then: then[0], fresh: model.fresh.length, left: model.left.length, same: model.old.length, text: Math.round((b / a - 1) * 100), sections: Math.round((m / n - 1) * 100), changes: model.changes.length, waiting: model.waiting };
  }
  const summary = f => el("p", { class: "ls-lead" }, "Siden 2001 er " + number(f.fresh) + " lover kommet til, og minst " + number(f.left) + " er opphevet. De " + number(f.same) + " lovene som har vært i kraft hele tiden, " + (f.text > 0 ? "er blitt " + number(f.text) + " % lengre." : "er ikke blitt lengre."));
  const years = model => { const all = new Map(); for (let y = 2001; y <= yearOf(model, model.today); y++) all.set(y, [0, 0, 0]); model.fresh.forEach(l => all.get(yearOf(model, l.start))[0]++); model.left.forEach(l => all.get(yearOf(model, l.end))[1]++); model.changes.forEach(c => all.get(yearOf(model, c.day))[2]++); return [...all].map(([y, n]) => [y, ...n]).reverse(); };
  const grown = model => model.old.map(l => ({ law: l, more: size(l, model.today) - size(l, -0.5), pc: Math.round((size(l, model.today) / Math.max(1, size(l, -0.5)) - 1) * 100) })).filter(g => g.more >= PAGE).sort((a, b) => b.more - a.more).slice(0, 10);

  function words(model) {
    const f = facts(model), dark = model.laws.filter(l => !l.known).length, table = (label, heads, rows) => el("div", { class: "scroll", tabindex: "0", role: "region", "aria-label": label }, el("table", {}, el("thead", {}, el("tr", {}, heads.map((h, i) => el("th", { scope: "col", class: i ? "num" : null }, h)))), el("tbody", {}, rows)));
    return el("div", { class: "ls-words" },
      el("ul", { class: "ls-facts" }, [[number(f.now) + " lover", "nå. I 2001 var det minst " + number(f.then) + "."], [minus(f.text) + " % tekst", "i de " + number(f.same) + " lovene som har vært i kraft hele tiden siden 2001. De har " + minus(f.sections) + " % paragrafer."], [number(f.changes) + " endringer", "talt én gang for hver lov og dag"]].map(([b, s]) => el("li", {}, el("strong", {}, b), " ", el("span", {}, s)))),
      el("details", {}, el("summary", {}, "Lovene som har fått mest ny tekst"), table("Lovene som har fått mest ny tekst", ["Lov", "Flere sider", "Lengre"], grown(model).map(g => el("tr", {}, el("th", { scope: "row" }, link("document/" + enc(g.law.id), g.law.name)), el("td", { class: "num" }, number(Math.round(g.more / PAGE))), el("td", { class: "num" }, minus(g.pc) + " %"))))),
      el("details", {}, el("summary", {}, "Tallene år for år"), table("Tallene år for år", ["År", "Nye", "Opphevet", "Endringer"], years(model).map(([y, ...n]) => el("tr", {}, el("th", { scope: "row" }, String(y)), n.map(v => el("td", { class: "num" }, number(v))))))),
      el("details", {}, el("summary", {}, "Hvor sikkert er dette?"), el("ul", {},
        model.measured ? el("li", {}, "Vi har målt den nye teksten i " + number(Math.round(model.measured * 100)) + " prosent av endringene i paragrafer. For resten vet vi at paragrafen ble endret, men ikke hvor mye lengre den ble. Da vokser den ikke her.") : null,
        f.waiting ? el("li", {}, "For " + number(f.waiting) + (f.waiting === 1 ? " vedtatt endring" : " vedtatte endringer") + " er det ikke bestemt når alt eller en del begynner å gjelde. Det som venter, er ikke med.") : null,
        el("li", {}, number(dark) + " lover fra før 2001 er opphevet siden, og vi har ikke teksten. De er tegnet stripete. Tallene for paragrafer og sider er derfor et anslag, og det lyse feltet rundt linjen viser hvor mye de kan ta feil."),
        el("li", {}, "For " + number(model.left.filter(l => l.decided !== null).length) + " av de opphevede lovene vet vi ikke sikkert hvilken dag de sluttet å gjelde. De tas ut av stabelen den siste dagen vi kjenner for vedtaket som opphevet dem."), el("li", {}, "Vi finner ikke alltid vedtaket som opphevet en lov. Derfor kan det ha vært flere lover i de første årene enn stabelen viser, og da har antallet økt mindre."), el("li", {}, "En side er regnet som " + number(PAGE) + " tegn."),
        el("li", {}, "Bildet sier ikke om lovene er en byrde. Mer tekst kan også gjøre en lov tydeligere.")),
        el("p", { class: "soft" }, "Kilder: Lovdatas åpne filer og Norsk Lovtidend, lest av et program. ", notReviewed())));
  }

  // The view: a box to put in the picture. It asks for its file the first time it is shown.
  function part() {
    const node = el("div", { class: "ls", hidden: "" }, el("p", { role: "status", class: "ls-wait" }, "Henter lovene.")); let asked = false;
    const show = async () => {
      node.hidden = false; if (asked) { node.dispatchEvent(new Event("shown")); return; } asked = true;
      try { const model = read(await api("/law-stack").then(b => b.data)); if (node.isConnected) run(node, model); }
      catch (error) { asked = false; node.replaceChildren(error && error.failed ? notFetched("stabelen av lover", show) : el("p", {}, "Dette bygget har ingen stabel av lover.")); if (!(error && error.failed)) console.error(error); }
    };
    return { node, show, hide: () => { node.hidden = true; node.dispatchEvent(new Event("hidden")); } };
  }

  function run(node, model) {
    const { laws, changes, fresh, left, today } = model, still = () => matchMedia("(prefers-reduced-motion: reduce)").matches, dayOf = (y, m) => Math.round((Date.UTC(y, m, 1) - model.first) / DAY);
    const canvas = el("canvas", { tabindex: "0", role: "application", "aria-label": "Stabelen av lover, den lengste nederst. Ett ark er én lov. Bruk pil opp og ned for å gå fra lov til lov, og mellomrom for å spille av. De samme tallene står i tabellene under." });
    const strip = el("canvas", { "aria-hidden": "true" }), slider = el("input", { type: "range", min: "0", max: String(today + 1), "aria-label": "Dagen som vises" }), play = el("button", { type: "button", class: "ls-play" }, "Spill av"), when = el("p", { class: "ls-now" }), tip = el("div", { class: "ls-tip", "aria-live": "polite", hidden: "" });
    const periods = PERIODS.map(([words, n]) => ({ n, from: n ? today - Math.round(n * 365.25) + 1 : 0, node: el("button", { type: "button" }, words) }));
    const count = COUNTS.map(([words, token]) => { const line = attrs => svg("path", { fill: "none", "vector-effect": "non-scaling-stroke", ...attrs }), c = { value: el("b"), more: el("span"), base: line({ class: "ls-base" }), band: line({ style: "fill:var(" + token + ")", class: "ls-band" }), line: line({ style: "stroke:var(" + token + ")", "stroke-width": 2 }), dot: line({ style: "stroke:var(" + token + ")", "stroke-width": 7, "stroke-linecap": "round" }), rest: svg("rect", { class: "ls-cover", y: -6, height: 56 }) };
      c.node = el("div", {}, el("p", {}, c.value, el("span", {}, words), c.more), svg("svg", { viewBox: "0 0 160 44", preserveAspectRatio: "none", "aria-hidden": "true" }, c.base, c.band, c.line, c.rest, c.dot)); return c; });
    const key = [["background:var(--fogline)", "Teksten da perioden begynte"], ["background:var(--reg)", "Lagt til ved endringer"], ["background:var(--law)", "Nye lover"], ["background:var(--svc)", "Opphevede lover"], ["background:repeating-linear-gradient(90deg,var(--fogline) 0 2px,transparent 2px 4px)", "Lover vi ikke har teksten til"], ["height:0;border-top:2px dotted var(--ink)", "Stabelen da perioden begynte"]];
    node.replaceChildren(summary(facts(model)), el("div", { class: "ls-bar" }, play, when, el("div", { class: "ls-periods", role: "group", "aria-label": "Velg periode" }, periods.map(p => p.node))),
      el("div", { class: "ls-stage" }, el("div", { class: "ls-counts", role: "group", "aria-label": "Lover, paragrafer og sider tekst på dagen som vises" }, count.map(c => c.node)), canvas, tip), el("div", { class: "ls-time" }, slider, strip),
      el("ul", { class: "ls-key" }, key.map(([style, words]) => el("li", {}, el("i", { style }), words))), words(model));

    const g = canvas.getContext("2d"), h = strip.getContext("2d"), dChange = changes.map(c => c.at), dNew = fresh.map(l => l.start), dLeft = left.map(l => l.end), most = Math.max(...[0, 0.25, 0.5, 0.75, 1].map(u => laws.filter(l => alive(l, u * today)).length)) * 1.03;
    let colour = {}, W = 0, H = 0, SW = 0, SH = 0, from = 0, until = today + 1, t = until, playing = false, frame = 0, before = 0, hover = null, pin = null, ghost = null, bins = null, trend = null, shown = [], spots = null, told = "", drawn = 0;
    for (const l of laws) l.y = null;
    const small = () => W < 640, mid = () => W * (small() ? 0.5 : 0.53), base = () => H - 16, top = () => small() ? 96 : 104, scale = () => W * (small() ? 0.94 : 0.6) / model.widest, glow = () => (until - from) * 0.03, flight = () => Math.max(6, (until - from) * 0.022), start = () => Math.max(from - 0.5, -0.5);
    const hubs = () => small() ? { change: [34, 40, 26], fresh: [W / 2, 38, 24], left: [W - 34, 40, 26] } : { change: [Math.max(80, W * 0.09), H * 0.62, 50], fresh: [mid(), 44, 34], left: [W - Math.max(80, W * 0.09), H * 0.62, 50] };
    const colours = () => { const probe = el("i"); canvas.after(probe); for (const [k, token] of Object.entries({ ink: "--ink", soft: "--soft", ground: "--bg", stage: "--panel", accent: "--accent", a: "--fogline", b: "--hill-1", fresh: "--law", change: "--reg", left: "--svc" })) { probe.style.color = "var(" + token + ")"; colour[k] = getComputedStyle(probe).color; } probe.remove(); };

    // The longest laws lie at the bottom and are drawn thickest, the rest thin as paper. The sheets open up round the one that is pointed at.
    function layout(n, focus) {
      const room = base() - top(), big = small() ? 5.5 : 7.5, thin = Math.max(0.3, (room - big * 24) / most), thick = []; for (let r = 0; r < n; r++) thick.push(thin + big * Math.exp(-r / 24));
      if (focus !== null) { let more = 0; for (let r = 0; r < n; r++) { const q = 15 * Math.exp(-(((r - focus) / 2.1) ** 2)); thick[r] += q; more += q; } const all = sum(thick, v => v), k = (all - more) / all; for (let r = 0; r < n; r++) thick[r] *= k; }
      const y = []; let p = base(); for (const v of thick) { y.push(p); p -= v; } return { y, thick, top: p };
    }
    // One law as a row: what it held when the period began, what has come to it since, and a light on what was just changed.
    function sheet(law, y, thick, K, x) {
      const mx = mid(), high = Math.max(0.45, thick - (thick > 2.4 ? Math.min(1.2, thick * 0.16) : thick * 0.12)), w = size(law, x) * K, isNew = law.start >= Math.max(0, from), then = start();
      if (!law.known) { g.globalAlpha = 0.6; g.fillStyle = colour.a; for (let q = 0; q < w; q += 3) g.fillRect(mx - w / 2 + q, y - thick, 1.5, Math.max(0.5, thick * 0.8)); return; }
      g.globalAlpha = 1;
      if (thick < 2.2) { const kept = isNew ? 0 : Math.min(size(law, x), size(law, Math.max(then, law.start))) * K; g.fillStyle = isNew ? colour.fresh : law.i % 2 ? colour.a : colour.b; g.fillRect(mx - w / 2, y - high, Math.max(1, w), high); if (!isNew && w - kept > 0.3) { g.fillStyle = colour.change; g.fillRect(mx - w / 2, y - high, w - kept, high); } return; }
      const bits = []; for (const s of law.sections) { let v = long(s, x); if (!v) continue; const j = step(s.days, x), was = j ? s.sizes[j - 1] : 0, age = x - s.days[j], f = age < glow() && s.days[j] > law.start ? age / glow() : 1; if (f < 1 && !still()) v = was + (v - was) * ease(f * 2); bits.push([v * K, Math.min(v, long(s, then)) * K, 1 - f]); }
      let at = mx - sum(bits, b => b[0]) / 2; bits.forEach(([wide, kept, light], j) => {
        const gap = wide > 2.2 ? 0.6 : 0, even = j % 2;
        if (isNew) { g.globalAlpha = even ? 0.95 : 0.72; g.fillStyle = colour.fresh; g.fillRect(at, y - high, wide - gap, high); }
        else { g.globalAlpha = 1; if (kept > 0) { g.fillStyle = even ? colour.a : colour.b; g.fillRect(at, y - high, Math.max(0.3, kept - (wide - kept < 0.2 ? gap : 0)), high); } if (wide - kept > 0.15) { g.fillStyle = colour.change; g.fillRect(at + kept, y - high, wide - kept - gap, high); } }
        if (light > 0) { g.globalAlpha = light * 0.95; g.fillStyle = colour.ink; g.fillRect(at, y - high, Math.max(1.2, wide - gap), high); } at += wide;
      });
    }
    const write = (words, x, y, o = {}) => { g.font = (o.bold ? 600 : 400) + " " + (o.size || 13) + "px Inter, system-ui, sans-serif"; g.textAlign = o.align || "center"; g.globalAlpha = 1; g.lineWidth = 4; g.lineJoin = "round"; g.strokeStyle = colour.stage; g.strokeText(words, x, y); g.fillStyle = o.colour || colour.ink; g.fillText(words, x, y); };
    function sun([x, y, R], n, most_, c) { const m = Math.min(most_, n), wide = Math.max(m, 60), dot = clamp(R * 0.62 / Math.sqrt(wide), 0.9, 2.4); g.globalAlpha = 0.9; g.fillStyle = c; g.beginPath(); for (let i = 0; i < m; i++) { const r = R * Math.sqrt((i + 0.5) / wide), a = i * 2.39996, px = x + r * Math.cos(a), py = y + r * Math.sin(a); g.moveTo(px + dot, py); g.arc(px, py, dot, 0, 7); } g.fill(); }
    const short = (words, n) => words.length > n ? words.slice(0, n - 1) + "…" : words;

    function stage() {
      g.clearRect(0, 0, W, H); const K = scale(), mx = mid(), x = Math.min(t, today + 0.9), here = laws.filter(l => alive(l, x)).sort((a, b) => size(b, x) - size(a, x) || a.i - b.i), focus = pin || hover, calm = still(); let at = focus ? here.indexOf(focus) : -1;
      const P = layout(here.length, at < 0 ? null : at); shown = here; spots = P; let moving = false;
      if (!ghost) { const then = start(), q = laws.filter(l => alive(l, then)).map(l => size(l, then)).sort((a, b) => b - a), p = layout(q.length, null); ghost = q.map((v, r) => [v * K / 2, p.y[r] - p.thick[r] / 2]); }
      here.forEach((l, r) => { const y = P.y[r]; if (l.y === null || calm) l.y = y; else { const d = y - l.y; if (Math.abs(d) > 0.25) { l.y += d * 0.22; moving = true; } else l.y = y; } l.thick = P.thick[r]; });
      for (let r = here.length - 1; r >= 0; r--) sheet(here[r], here[r].y, here[r].thick, K, x);
      if (t > from + 30) { g.globalAlpha = 0.55; g.strokeStyle = colour.ink; g.lineWidth = 1; g.setLineDash([2, 3]); for (const side of [-1, 1]) { g.beginPath(); ghost.forEach(([w, y], r) => { if (r < 60 || r % 2 === 0) g[r ? "lineTo" : "moveTo"](mx + side * w, y); }); g.stroke(); } g.setLineDash([]); }
      const hub = hubs(), lit = glow(), ahead = flight();
      // New laws fall in from the top.
      for (let i = low(dNew, Math.max(from, x - lit)); i < dNew.length && dNew[i] < Math.min(until, x + ahead); i++) { const l = fresh[i];
        if (dNew[i] > x && !calm) { const u = 1 - (dNew[i] - x) / ahead, wide = size(l, l.start), n = here.findIndex(q => size(q, x) < wide), to = n < 0 ? P.top : P.y[n], y = hub.fresh[1] + (to - hub.fresh[1]) * u * u, w = Math.max(3, 6 + (wide * K - 6) * ease(u)), high = Math.max(1.6, (n < 0 ? 1 : P.thick[n]) * 0.9); g.fillStyle = colour.fresh; g.globalAlpha = 0.95; g.fillRect(mx - w / 2, y - high, w, high); g.globalAlpha = 0.25; g.fillRect(mx - w / 2, y - high - 14 * u, w, 14 * u); }
        else if (dNew[i] <= x && l.y !== null && alive(l, x)) { const w = size(l, x) * K; g.globalAlpha = clamp(1 - (x - dNew[i]) / lit, 0, 1) * 0.9; g.strokeStyle = colour.ink; g.lineWidth = 1.2; g.strokeRect(mx - w / 2 - 1, l.y - l.thick - 0.5, w + 2, l.thick + 0.5); } }
      // Repealed laws are pulled out to the right.
      if (!calm) for (let i = low(dLeft, Math.max(from, x - ahead * 1.5)); i < dLeft.length && dLeft[i] <= Math.min(x, until); i++) { const l = left[i], u = (x - dLeft[i]) / (ahead * 1.5), e = ease(u), y0 = l.y === null ? base() - 200 : l.y, px = mx + (hub.left[0] - mx) * e, y = y0 + (hub.left[1] - y0) * e * e, w = Math.max(4, size(l, l.end - 1) * K * (1 - e * 0.9)), high = Math.max(2, (l.thick || 1) * (1 - e * 0.4)); g.fillStyle = colour.left; g.globalAlpha = 0.9 * (1 - u ** 4); g.fillRect(px - w / 2, y - high, w, high); g.globalAlpha = 0.22 * (1 - u); g.fillRect(px - w / 2 - 40 * (1 - u), y - high * 0.7, 40 * (1 - u), high * 0.5); }
      for (const l of left) if (!alive(l, x) && (x < l.start || x - l.end > ahead * 1.5)) l.y = null;
      // Changes come in from the left, each to the section it touches.
      if (!calm) { const a = low(dChange, Math.max(from, x)), b = low(dChange, Math.min(until, x + ahead)), by = Math.max(1, Math.ceil((b - a) / 420)); g.lineWidth = 1.3; g.strokeStyle = g.fillStyle = colour.change; for (let i = a; i < b; i += by) { const c = changes[i]; if (c.law.y === null || !alive(c.law, x)) continue;
        const u = 1 - (c.at - x) / ahead, w = size(c.law, x) * K, to = [mx - w / 2 + w * (c.touched[0] + 0.5) / c.law.sections.length, c.law.y - c.law.thick / 2], [sx, sy] = hub.change, bend = [sx + (to[0] - sx) * 0.55, Math.min(sy, to[1]) - 20 - i * 7 % 40], q = v => [0, 1].map(k => (1 - v) ** 2 * [sx, sy][k] + 2 * v * (1 - v) * bend[k] + v * v * to[k]), head = q(u); g.globalAlpha = 0.85; g.beginPath(); g.moveTo(...q(Math.max(0, u - 0.13))); g.lineTo(...head); g.stroke(); g.beginPath(); g.arc(head[0], head[1], 1.7, 0, 7); g.fill(); } }
      const reach = calm ? 0 : ahead, waits = list => low(list, until) - low(list, Math.min(until, x + reach)), done = list => low(list, x + 1e-6) - low(list, from), gone = done(dLeft), n = { change: done(dChange), fresh: done(dNew), left: gone };
      sun(hub.change, waits(dChange), small() ? 150 : 620, colour.change); sun(hub.fresh, waits(dNew), 300, colour.fresh); sun(hub.left, gone, 300, colour.left);
      for (const [k, name, brief] of [["change", "Endringer inn", "Endringer"], ["fresh", "Nye lover", "Nye lover"], ["left", "Opphevet", "Opphevet"]]) { const [X, Y, R] = hub[k];
        if (small()) { const align = k === "change" ? "left" : k === "left" ? "right" : "center", q = k === "change" ? 8 : k === "left" ? W - 8 : X; write(brief, q, Y + R + 17, { bold: true, colour: colour[k], align, size: 12 }); write(number(n[k]), q, Y + R + 31, { colour: colour.soft, align, size: 12 }); }
        else if (k === "fresh") { write(name, X + R + 12, Y - 2, { align: "left", bold: true, colour: colour[k], size: 15 }); write(number(n[k]) + " så langt", X + R + 12, Y + 16, { align: "left", colour: colour.soft }); }
        else { write(name, X, Y + R + 17, { bold: true, colour: colour[k], size: 15 }); write(number(n[k]) + " så langt", X, Y + R + 35, { colour: colour.soft }); } }
      if (at >= 0) { const w = size(focus, x) * K, y = focus.y - focus.thick / 2 + 5; g.globalAlpha = 1; g.strokeStyle = colour.ink; g.lineWidth = 1.5; g.strokeRect(mx - w / 2 - 2, focus.y - focus.thick - 1, w + 4, focus.thick + 1.5); if (!small()) { g.font = "600 14px Inter, system-ui, sans-serif"; const words_ = short(focus.name, 44), wide = g.measureText(words_).width; write(words_, Math.min(mx + w / 2 + 12, W - wide - 10), y, { align: "left", bold: true, size: 14 }); } }
      else if (!small()) { let last = FAR; for (const l of here.slice(0, 14)) { const y = l.y - l.thick / 2 + 4; if (last - y < 16) continue; if (y < base() - 120) break; last = y; write(short(l.name, 26), mx + size(l, x) * K / 2 + 10, y, { align: "left", size: 12, colour: colour.soft }); } }
      return moving;
    }

    function line() {
      h.clearRect(0, 0, SW, SH); const pad = 10, wide = SW - 2 * pad, X = q => pad + (q - from) / (until - from) * wide, n = Math.max(12, Math.floor(wide / 7)), floor = SH - 42, name = [from, n].join();
      if (!bins || bins.name !== name) { const fill = list => { const o = Array(n).fill(0); for (let i = low(list, from); i < low(list, until); i++) o[Math.min(n - 1, Math.floor((list[i] - from) / (until - from) * n))]++; return o; }; bins = { name, change: fill(dChange), fresh: fill(dNew), left: fill(dLeft) }; }
      const a = Math.max(4, ...bins.change), b = Math.max(2, ...bins.fresh, ...bins.left), bar = wide / n;
      for (let i = 0; i < n; i++) { h.globalAlpha = from + (i + 0.5) * (until - from) / n <= t ? 1 : 0.32; const high = Math.sqrt(bins.change[i] / a) * (floor - 8); h.fillStyle = colour.change; h.fillRect(pad + i * bar, floor - high, bar - 1.5, high); h.fillStyle = colour.fresh; h.fillRect(pad + i * bar, floor + 2, bar / 2 - 0.6, bins.fresh[i] / b * 16); h.fillStyle = colour.left; h.fillRect(pad + i * bar + bar / 2 - 0.4, floor + 2, bar / 2 - 0.8, bins.left[i] / b * 16); }
      h.globalAlpha = 1; h.font = "12px Inter, system-ui, sans-serif"; h.textAlign = "left"; const span = (until - from) / 365, by = span < 1.7 ? 1 : span < 6 ? 6 : 12; let last = -99;
      for (let y = yearOf(model, from); y <= yearOf(model, until); y++) for (let m = 0; m < 12; m += by) { const q = dayOf(y, m); if (q < from || q >= until) continue; const px = X(q); if (px - last < (span > 12 && SW < 640 ? 56 : 36) || px > SW - 30) continue; h.fillStyle = m ? colour.soft : colour.ink; h.fillText(m ? MONTH_NAMES[m].slice(0, 3) : String(y), px, SH - 6); last = px; }
      const q = X(t); h.strokeStyle = colour.ink; h.lineWidth = 2; h.beginPath(); h.moveTo(q, 2); h.lineTo(q, floor + 20); h.stroke(); h.fillStyle = colour.accent; h.beginPath(); h.arc(q, floor + 1, 8, 0, 7); h.fill(); h.strokeStyle = colour.ground; h.stroke();
    }

    // The three counts and how each has moved since the period began. One measure for all three, the change in per cent, so that a steeper line is a larger change.
    function counts(x) {
      if (!trend || trend.from !== from) {
        const then = Math.max(from, 0.01), all = Array.from({ length: STEPS + 1 }, (_, j) => totals(model, Math.min(today + 0.9, then + (until - then) * j / STEPS))), zero = all[0]; let lo = 1, hi = 1; for (const q of all) q.forEach((v, i) => { lo = Math.min(lo, v[0] / zero[i][1]); hi = Math.max(hi, v[2] / zero[i][1]); }); if (hi - lo < 0.08) { const m = (hi + lo) / 2; hi = m + 0.04; lo = m - 0.04; }
        trend = { from, zero, y: (v, i) => (40 - (v / zero[i][1] - lo) / (hi - lo) * 36).toFixed(1) };
        count.forEach((c, i) => { const points = k => all.map((q, j) => (j / STEPS * SVG_W).toFixed(1) + " " + trend.y(q[i][k], i)), shows = i ? 1 : 0; c.line.setAttribute("d", "M" + points(shows).join("L")); c.band.setAttribute("d", "M" + points(2).join("L") + "L" + points(0).reverse().join("L") + "Z"); c.base.setAttribute("d", "M0 " + trend.y(zero[i][1], i) + "H" + SVG_W); });
      }
      const now = totals(model, x), at = clamp((x - from) / (until - from), 0, 1) * SVG_W, since = yearOf(model, from);
      count.forEach((c, i) => { c.value.textContent = rounded(now[i], i); c.rest.setAttribute("x", at.toFixed(1)); c.rest.setAttribute("width", String(SVG_W + 1 - at)); c.dot.setAttribute("d", "M" + at.toFixed(1) + " " + trend.y(now[i][i ? 1 : 0], i) + "h.01"); c.more.textContent = x - from < 5 ? "\u00a0" : moved(now[i], trend.zero[i], since, !i && laws.some(l => !l.known && alive(l, from))); });
    }
    function say() {
      const x = Math.min(t, today + 0.9), date = dated(model, x), focus = pin || hover; counts(x); when.textContent = date; slider.value = String(t); slider.setAttribute("aria-valuetext", date);
      const now = focus ? [focus.i, Math.floor(x / 20), from].join() : ""; if (now === told) return; told = now; tip.hidden = !focus; if (focus) tip.replaceChildren(...sayLaw(model, focus, from, x));
    }
    const mark = () => { play.textContent = playing ? "Pause" : t >= until - 1 || t <= from ? "Spill av" : "Fortsett"; for (const p of periods) p.node.setAttribute("aria-pressed", String(p.from === from)); slider.min = String(from); slider.step = String((until - from) / 300); };
    function draw(now) {
      frame = 0; if (!canvas.isConnected) { away(); return; } if (node.hidden || !W) return; const spent = clamp(now - before, 0, 60); before = now;
      if (playing) { t += (until - from) * spent / 1000 / clamp((until - from) / 365 * 1.9, 16, 48); if (t >= until) { t = until; playing = false; mark(); } }
      const moving = stage(); line(); if (!playing || now - drawn > 90) { say(); drawn = now; } if (playing || moving) wake();
    }
    const wake = () => { if (!frame) frame = requestAnimationFrame(draw); };
    function toggle() { playing = !playing; if (playing && t >= until - 1) t = from; before = performance.now(); mark(); wake(); }
    function jump(to) { t = clamp(to, from, until); playing = false; mark(); wake(); }
    play.addEventListener("click", toggle); slider.addEventListener("input", () => jump(Number(slider.value)));
    for (const p of periods) p.node.addEventListener("click", () => { from = p.from; ghost = bins = null; told = ""; if (still()) jump(until); else { t = from; playing = false; toggle(); } });
    let held = false; const along = e => { const box = strip.getBoundingClientRect(); jump(from + (e.clientX - box.left - 10) / (box.width - 20) * (until - from)); };
    strip.addEventListener("pointerdown", e => { strip.setPointerCapture(e.pointerId); held = true; along(e); }); strip.addEventListener("pointermove", e => { if (held) along(e); }); for (const name of ["pointerup", "pointercancel"]) strip.addEventListener(name, () => { held = false; });
    const under = e => { const box = canvas.getBoundingClientRect(), x = e.clientX - box.left, y = e.clientY - box.top; if (!spots || Math.abs(x - mid()) > Math.max(90, scale() * model.widest / 2 + 20) || y < spots.top - 4 || y > base() + 4) return null; return shown.find(l => l.y !== null && y <= l.y && y >= l.y - l.thick) || hover; };
    canvas.addEventListener("pointermove", e => { if (e.pointerType === "touch") return; const l = under(e); if (l !== hover) { hover = l; wake(); } }); canvas.addEventListener("pointerleave", () => { hover = null; wake(); });
    canvas.addEventListener("click", e => { const l = under(e); pin = l && l !== pin ? l : null; hover = null; told = "-"; wake(); });
    canvas.addEventListener("keydown", e => { const by = { ArrowUp: 1, ArrowDown: -1 }[e.key]; if (e.key === "Escape") { pin = null; wake(); } else if (e.key === " ") { e.preventDefault(); toggle(); } else if (by && shown.length) { e.preventDefault(); const i = shown.indexOf(pin); pin = shown[i < 0 ? 0 : clamp(i + by, 0, shown.length - 1)]; wake(); } });
    function fit() { const dots = Math.min(2, devicePixelRatio || 1); if (!canvas.clientWidth) return; for (const [c, pen] of [[canvas, g], [strip, h]]) { c.width = Math.round(c.clientWidth * dots); c.height = Math.round(c.clientHeight * dots); pen.setTransform(dots, 0, 0, dots, 0, 0); } W = canvas.clientWidth; H = canvas.clientHeight; SW = strip.clientWidth; SH = strip.clientHeight; ghost = bins = null; for (const l of laws) l.y = null; wake(); }
    const recolour = () => { colours(); wake(); }, night = matchMedia("(prefers-color-scheme: dark)"), measure = new ResizeObserver(() => canvas.isConnected ? fit() : away()), theme = new MutationObserver(recolour);
    function away() { measure.disconnect(); theme.disconnect(); night.removeEventListener("change", recolour); }
    measure.observe(canvas); theme.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] }); night.addEventListener("change", recolour);
    node.addEventListener("hidden", () => { playing = false; mark(); }); node.addEventListener("shown", wake);
    colours(); fit(); mark(); if (!still()) toggle();
  }
  return { read, totals, moved, facts, summary, years, grown, sayLaw, words, part };
})();
