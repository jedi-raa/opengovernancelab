/* ---- "Forenkle": the workbench in the middle of the page (issue #1267). A program has found signs that a rule could be simpler, and a model has written proposals from them (forenkling.json).
   The reader chooses what counts, opens one case at a time and says what they think. What they choose and answer is kept in this browser. How old a rule is, is shown and counts for nothing. ---- */
Object.assign(ICO, {
  merge: '<path d="M6 4v4c0 4 6 3.500 6 8v4M18 4v4c0 4-6 3.500-6 8"/>',
  pc: '<rect x="4" y="5" width="16" height="11" rx="1.500"/><path d="M9 20h6M12 16v4"/>',
  pen: '<path d="m5 19 1-4L16.500 4.500l3 3L9 18z"/>',
  ask: '<circle cx="12" cy="12" r="8.500"/><path d="M9.700 9.700a2.400 2.400 0 1 1 3.400 2.200c-.8.4-1.100.8-1.100 1.700M12 16.500h.01"/>',
});
const EASY = "forenkling",
  /* by lane: name, colour, icon and what it means */
  EZLANE = {
    clear: ["Rydd bort", "svc", "broom", "Regelen har gjort jobben sin."],
    settle: ["Rett eller avklar", "reg", "check", "Noe i regelen er uavklart, eller peker på det som ikke finnes lenger."],
    merge: ["Slå sammen", "law", "merge", "Nesten samme regler står flere steder."],
    align: ["Samordne", "form", "scale", "Samme regel eller ord, men ulike tall eller forklaringer."],
    digital: ["Gjør digitalt", "guide", "pc", "Papir, brev og tunge skjemaer."],
    plain: ["Skriv enklere", "sol", "pen", "De 300 paragrafene med den lengste setningen, talt i ord."],
    ask: ["Bare spør", "mute", "ask", "Regelen kunne vært ryddet, men den gir en rettighet eller bærer andre regler. Da spør vi bare."],
  },
  SIGNN = {
    never_in_force: "Ikke satt helt i kraft",
    expired: "Sluttdatoen er passert",
    year_over: "Gjelder et år som er over",
    temporary: "Midlertidig uten sluttdato",
    old_decision: "Vedtak etter en opphevet lov",
    basis_repealed: "Loven bak er opphevet",
    dead_references: "Viser til regler som er borte",
    body_renamed: "Organ med gammelt navn",
    near_copies: "Nesten like regelverk",
    many_small: "Mange små om det samme",
    same_rule_other_numbers: "Lik regel, ulike tall",
    same_word_other_meaning: "Samme ord, ulik forklaring",
    asks_for_paper: "Krever papir",
    heavy_form: "Tungt skjema",
    heavy_text: "Tung tekst",
  },
  /* by guard: name, and why it calls for care */
  GUARD = {
    constitution: ["Grunnloven og menneskerettene", "Regelen er blant de tre som bærer alle andre."],
    right: ["Gir en rettighet", "Noen har rett til noe etter denne regelen."],
    penalty: ["Har straff", "Brudd kan straffes. Ordlyden må være helt klar."],
    safety: ["Liv, helse og sikkerhet", "Regelen kan verne liv eller helse."],
    eea: ["EØS", "Regelen kan følge av EU-regler Norge er bundet av."],
    leaned_on: ["Mange bygger på den", "Minst 40 andre regler viser hit."],
  },
  VERD = [
    ["ja", "God idé"],
    ["usikker", "Usikker"],
    ["nei", "Nei"],
  ],
  isEasy = () => A.id === EASY && A.views[S.view][1] === "easy";
let EZ = null; // forenkling.json, and what is made from it
const ez = () => {
    const o = (store.easy ||= {});
    o.w ||= {};
    o.low ||= [];
    o.a ||= {};
    return o;
  },
  EVEN = 3, // every kind counts the same until the reader says otherwise
  ezWeight = (lane) => ez().w[lane] ?? EVEN,
  ezOwn = () => ez().low.length > 0 || Object.keys(EZLANE).some((k) => ezWeight(k) !== EVEN),
  ezAnswer = (id) => ez().a[id]?.v || "";
/* The order of the list: how many different signs the rule has, and then its id. Only the reader can put a kind before another, or some rules last. No score of ours and no answer from an AI reader is part of it. */
function ezOrder(a, b) {
  const low = (c) => (c.rows || [c]).every((r) => r.guards.some((g) => ez().low.includes(g)));
  return ezWeight(b.lane) - ezWeight(a.lane) || low(a) - low(b) || b.count - a.count || a.id.localeCompare(b.id);
}
const ezDoc = (i) => (i < 0 ? null : docRow(i)),
  ezName = (i) => (i < 0 ? "Uten navn" : lawN2(DATA.docs[i][0])),
  ezLov = (i, n) => {
    const u = i < 0 ? null : hrefs(DATA.docs[i])[1];
    return u ? u + (n ? "/§" + n : "") : null;
  },
  ezNb = (t) => t.replace(/(\d) (?=\d{3}(?!\d))/g, "$1\u00a0"), // a figure is never broken over two lines
  ezOwner = (p) => {
    const D = [...new Set(p.rows.map((r) => r.dep))];
    return D.length > 1 ? nf(D.length) + " departementer" : depName(D[0]);
  },
  ezCount = (n, one, many) => nf(n) + " " + (n === 1 ? one : many);
/* The surface: every finding is a row, so the table, its filters, its sorting and its downloads work as everywhere else */
function easySurface(F) {
  const lanes = F.lanes;
  EZ = {
    signs: Object.fromEntries(F.signs.map((s) => [s[0], { lane: lanes[s[1]], what: s[2], pro: s[3], con: s[4], sample: s[5] }])),
    names: F.signs.map((s) => s[0]),
  };
  EZ.rows = F.rows.map((f) => {
    const [id, d, sign, lane, why, quotes, at, sections, guards, usedBy, forms, made, changed, signs, also, x] = f,
      doc = ezDoc(d),
      n = at[0]?.[1];
    return {
      id: "z" + id,
      name: ezName(d) + (n && sections === 1 ? " § " + n : ""),
      law: ezName(d),
      doc,
      d,
      kind: lane,
      lane: lanes[lane],
      sign: EZ.names[sign],
      dep: doc ? doc.dep : -1,
      hits: [],
      changed: null,
      size: signs,
      count: signs,
      color: EZLANE[lanes[lane]][1],
      why,
      quotes,
      at,
      sections,
      guards: guards.map((g) => F.guards[g]),
      usedBy,
      forms,
      made,
      last: changed,
      also,
      x,
      links: [null, x.u || ezLov(d, sections === 1 ? n : "")],
      prop: null,
    };
  });
  EZ.props = F.proposals.map((p) => {
    const o = { ...p, id: "p-" + p.id, lane: lanes[p.l], sign: EZ.names[p.s], rows: p.f.map((i) => EZ.rows[i]), count: p.f.length };
    o.rows.forEach((r) => (r.prop ||= o));
    return o;
  });
  const cat = (h, v, more) => ({ h, v, t: "cat", ...more });
  return {
    notime: 1,
    from: YA,
    to: TODAY,
    min: YA,
    max: TODAY,
    id: EASY,
    name: "Forenkle",
    title: "Hva kan bli enklere i lover og forskrifter?",
    about:
      "Et program har lett etter tegn på at en regel er unødig tung, dobbel eller ferdig med jobben sin. Velg hva som er viktig for deg, og åpne ett forslag om gangen. At en regel er gammel, er aldri en grunn.",
    src: "Teksten er fra Lovdata og Norsk Lovtidend, skjemaene fra Oppgaveregisteret. Et program har funnet tegnene. KI har skrevet forslagene. Ingen jurist har sett på dem, og alle er mulige, ikke sikre.",
    rows: EZ.rows,
    kinds: lanes.map((k) => [EZLANE[k][0], EZLANE[k][1]]),
    kindLabel: "Hva kan gjøres",
    kpis: (rows) => [
      [nf(rows.length), "mulige forenklinger i utvalget", null, "svc"],
      [nf(EZ.props.length), "forslag KI har skrevet ut", null, "guide"],
      [nf(Object.keys(ez().a).length), "har du svart på", null, "law"],
    ],
    cols: [
      cat("Hva kan gjøres", (r) => EZLANE[r.lane][0], { role: "kind", pr: 1 }),
      cat("Tegnet", (r) => SIGNN[r.sign], { pr: 1, wd: 210, tip: "Det programmet har funnet. Hvert tegn er prøvd på noen få eksempler." }),
      { h: "Hva er funnet", t: "text", wd: 420, pr: 1, v: (r) => r.why },
      cat("Departement", (r) => depName(r.dep), { role: "dep" }),
      cat("Krever varsomhet", (r) => r.guards.map((g) => GUARD[g][0]).join(", ") || "–", { pr: 1, wd: 190, t: "text", tip: "Grunner til å være forsiktig, funnet av et program i teksten." }),
      { h: "Regler som viser hit", n: 1, t: "num", v: (r) => r.usedBy },
      { h: "Timer i året", n: 1, t: "num", tip: "Oppgaveregisterets anslag for skjemaet. Det er ikke spart tid.", v: (r) => r.x.h || null, f: (r) => (r.x.h ? nf(r.x.h) : "–") },
      { h: "Tegn på samme regel", n: 1, pr: 1, t: "num", tip: "Hvor mange ulike tegn programmet har funnet på regelen. Listen er sortert etter dette.", v: (r) => r.count },
      cat("Ditt svar", (r) => VERD.find((v) => v[0] === ezAnswer(r.id))?.[1] || "–"),
      { h: "Sist endret", n: 1, t: "num", off: 1, tip: "Året. Det teller ikke i listen.", v: (r) => r.last, f: (r) => String(r.last) },
      SOURCE,
    ],
    sort: 7,
    views: [
      ["Arbeidsflate", "easy", ""],
      ["Departement", "bars", "Hvor mange mulige forenklinger hvert departement har. Fargen er hva som kan gjøres."],
      ["Tegn", "groups", "Hver prikk er en mulig forenkling, samlet etter tegnet programmet fant."],
    ],
    group: (r) => (S && A.views[S.view][1] === "bars" ? depName(r.dep) : SIGNN[r.sign]),
    facts: (r) => [
      ["Funnet av et program", r.why],
      ...(r.quotes[0] ? [["Kildens ord", el("q", {}, r.quotes[0])]] : []),
      ["Regler som viser hit", nf(r.usedBy)],
      ["Ansvarlig", depName(r.dep)],
    ],
    lists: (r) => (r.doc ? [["Regelen", [r.doc]]] : []),
    mark: [
      "KI har skrevet forslagene",
      "Et program har funnet tegnene. KI har skrevet hva som kan gjøres, og hva som taler for og imot.",
      ...madeBy("forenkling.json proposals", "29. desember 2026", "Claude Opus 5.6"),
    ],
    actions: [
      {
        id: "tid",
        when: "29. desember 2026",
        name: (L) => nf(L.length) + " skjemaer på papir",
        rows: (r) => r.sign === "heavy_form" && !!r.x.p,
        fact: (L) => nf(L.length) + " skjemaer finnes bare på papir, ifølge Oppgaveregisteret.",
        read: "Her kan mange få en enklere hverdag. Registeret kan være utdatert.",
        ask: "Sjekk først om en digital løsning alt finnes.",
      },
      {
        id: "vedtak",
        when: "29. desember 2026",
        name: (L) => nf(L.length) + " vedtak etter lover som er opphevet",
        rows: (r) => r.sign === "old_decision",
        fact: (L) => nf(L.length) + " vedtak bygger på lover eller forskrifter som er vedtatt opphevet.",
        read: "De kan trolig ryddes samlet. Noen kan gjelde videre etter den nye loven.",
        ask: "Be hvert departement gå gjennom sin egen liste.",
      },
      {
        id: "tall",
        when: "29. desember 2026",
        name: (L) => nf(L.length) + " regler er like, men har ulike tall",
        rows: (r) => r.sign === "same_rule_other_numbers",
        fact: (L) => nf(L.length) + " steder står nesten samme regel i flere regelverk, med ulike frister eller grenser.",
        read: "Forskjellen kan være villet. Da bør det stå hvorfor.",
        ask: "Velg ett tall, eller skriv ned grunnen.",
      },
    ],
  };
}
/* The file is fetched when somebody opens the surface, and not before */
async function readyEasy() {
  if (EZ) return true;
  try {
    U.push(easySurface(await getF("forenkling.json")));
    return true;
  } catch (e) {
    console.error(e);
    toast("Forslagene kom ikke fram. Prøv igjen om litt.");
    return false;
  }
}
/* ---- The middle of the page ---- */
/* The words of two texts, with those that only one of them has marked */
function ezDiff(a, b) {
  const X = a.split(" "),
    Y = b.split(" "),
    L = Array.from({ length: X.length + 1 }, () => new Uint16Array(Y.length + 1));
  for (let i = X.length - 1; i >= 0; i--)
    for (let j = Y.length - 1; j >= 0; j--) L[i][j] = X[i] === Y[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
  const P = [[], []],
    put = (k, w, own) => {
      const last = P[k].at(-1);
      last && last[1] === own ? last[0].push(w) : P[k].push([[w], own]);
    };
  let i = 0,
    j = 0;
  while (i < X.length || j < Y.length)
    if (i < X.length && j < Y.length && X[i] === Y[j]) {
      put(0, X[i++], 0);
      put(1, Y[j++], 0);
    } else if (j >= Y.length || (i < X.length && L[i + 1][j] >= L[i][j + 1])) put(0, X[i++], 1);
    else put(1, Y[j++], 1);
  return P.map((q) => q.flatMap(([w, own]) => [own ? el("mark", {}, w.join(" ")) : w.join(" "), " "]));
}
const ezLink = (d, at, n) =>
    d < 0
      ? "Uten navn"
      : el(
          "span",
          { class: "ezl" },
          wbtn(ezName(d) + (n ? " § " + n : ""), { t: "law", k: WK(0, DATA.docs[d]), ...(at ? { at } : {}) }),
          " ",
          out(ezLov(d, n), "Lovdata"),
        ),
  ezPart = (cls, head, sign, ...kids) => el("section", { class: "ezp " + cls }, el("div", { class: "ezph" }, el("h4", {}, head), sign), ...kids),
  ezDl = (L) =>
    el(
      "dl",
      {},
      L.filter((x) => x && x[1]).map(([a, b]) => [el("dt", {}, a), el("dd", {}, b)]),
    ),
  /* One square for each finding in the sample: both said yes, they were split, both said no */
  ezSample = (s) => {
    const [n, y, no, sp] = s.sample;
    return el(
      "p",
      { class: "ezs" },
      el(
        "span",
        { class: "ezq", "aria-hidden": "true" },
        Array.from({ length: n }, (_, i) => el("i", { class: i < y ? "y" : i < y + sp ? "s" : null })),
      ),
      el("span", {}, "To KI-lesere var enige om at tegnet hadde rett i " + y + " av " + n + " prøver" + (sp ? ", og uenige om " + sp : "") + (no && !sp ? ", og tok feil i " + no : "") + ". Ingen jurist har lest dem." + (s.sample[4] ? " Regelen for tegnet er endret etter prøven." : "")),
    );
  };
function ezCare(L) {
  const G = Object.keys(GUARD)
    .map((g) => [g, L.filter((r) => r.guards.includes(g)).length])
    .filter((x) => x[1]);
  return G.length
    ? el(
        "ul",
        { class: "ezg" },
        G.map(([g, n]) => el("li", {}, el("b", {}, GUARD[g][0] + (L.length > 1 ? " (" + nf(n) + " av " + nf(L.length) + " funn)" : "") + ". "), GUARD[g][1])),
      )
    : el("p", { class: "soft" }, "Programmet fant ingen av grunnene vi leter etter. Det kan finnes andre.");
}
/* The same rule in two places, side by side */
function ezBeside(r) {
  const o = r.also.find((a) => a[3]);
  if (!o || !r.quotes[0]) return null;
  const [a, b] = ezDiff(r.quotes[0], o[3]),
    n = r.at[0]?.[1];
  return el(
    "div",
    { class: "ezb" },
    el("div", {}, ezLink(r.d, r.at[0]?.[0], n), r.x.n ? el("strong", {}, r.x.n.join(", ")) : null, el("blockquote", { lang: "nb" }, a)),
    el("div", {}, ezLink(o[0], o[1], o[2]), o[4] ? el("strong", {}, o[4].join(", ")) : null, el("blockquote", { lang: "nb" }, b)),
  );
}
const ezMore = (r, skip = 0) => {
  const L = r.also.slice(skip);
  return L.length
    ? el(
        "details",
        {},
        el("summary", {}, L.length === 1 ? "Ett regelverk til" : nf(L.length) + (L.length === 14 ? " av regelverkene" : " regelverk til")),
        el(
          "ul",
          { class: "ezu" },
          L.map((a) => el("li", {}, ezLink(a[0], a[1], a[2]), a[4] ? " (" + a[4].join(", ") + ")" : "")),
        ),
      )
    : null;
};
function ezFacts(r) {
  const two = ezBeside(r),
    many = r.at.length > 1;
  return [
    el("p", { class: "ezw" }, ezNb(r.why)),
    two || r.quotes.slice(0, many ? 3 : 1).map((q) => el("blockquote", { lang: "nb" }, q)),
    two ? el("p", { class: "soft" }, "Ordene som er ulike, er merket. Utdragene er begynnelsen av paragrafene.") : null,
    ezMore(r, two ? 1 : 0),
    el(
      "p",
      { class: "ezr" },
      two ? null : many ? r.at.slice(0, 6).map(([at, n]) => ezLink(r.d, at, n)) : ezLink(r.d, r.at[0]?.[0], r.sections === 1 ? r.at[0]?.[1] : ""),
      r.sections > 6 ? el("span", { class: "soft" }, "Og " + nf(r.sections - 6) + " paragrafer til.") : null,
      r.x.u ? out(r.x.u, "Skjemaet i Oppgaveregisteret") : null,
    ),
    ezDl([
      ["Ansvarlig", depName(r.dep)],
      ["Regler som viser hit", nf(r.usedBy)],
      r.x.s && ["Sendes inn", nf(r.x.s) + " ganger i året"],
      ["Laget og sist endret", r.made + (r.last !== r.made ? " og " + r.last : "") + ". Hvor gammel den er, teller ikke."],
    ]),
  ];
}
/* One case: what the source says, what AI makes of it, and what AI proposes, each with its own heading and its own look */
/* What AI proposes. A finding a guard has made a question never shows what its sign says in general, since that can be a repeal. */
const ezWhat = (c) => (c.rows ? c.what : c.lane === "ask" ? "Spør departementet om regelen fortsatt trengs, og hva som må tas vare på." : EZ.signs[c.sign].what);
function ezCase(c) {
  const p = c.rows ? c : null,
    r = p ? p.rows[0] : c,
    s = EZ.signs[r.sign],
    when = p ? [say(num(p.on)), modelName(p.by)] : madeBy("forenkling.json signs", "29. desember 2026", "Claude Opus 5.6"),
    sign = (w) => kib(w, ...when);
  return [
    el(
      "header",
      { class: "ezh" },
      el("p", { class: "ezt" }, ezChip(p ? p.lane : r.lane), el("span", { class: "soft" }, SIGNN[r.sign])),
      el("h3", { tabindex: "-1" }, p ? p.title : r.name),
    ),
    ezPart(
      "fact",
      p ? "Fakta fra kildene" : "Funnet i kilden",
      el("small", { class: "soft" }, p ? "Tallene er talt opp av et program" : "Av et program. Ikke validert"),
      ...(p
        ? [
            el("p", { class: "ezw" }, ezNb(p.fact)),
            p.q.map(([d, at, n, w]) => el("div", { class: "ezqv" }, ezLink(d, at, n), el("blockquote", { lang: "nb" }, w))),
            el(
              "p",
              { class: "ezr" },
              (p.q.length ? [] : p.d.length ? p.d.map((d) => ezLink(d)) : p.rows.slice(0, 3).map((x) => ezLink(x.d, x.at[0]?.[0], x.sections === 1 ? x.at[0]?.[1] : ""))),
              p.src.map((x) => out(x[1], x[0])),
              p.rows.map((x) => x.x.u).filter(Boolean).slice(0, 2).map((u) => out(u, "Skjemaet i Oppgaveregisteret")),
            ),
            p.rows.length > 1
              ? el(
                  "details",
                  {},
                  el("summary", {}, "Se alle " + nf(p.rows.length) + " funnene"),
                  el(
                    "ul",
                    { class: "ezu" },
                    p.rows.slice(0, 60).map((x) => el("li", {}, el("button", { type: "button", class: "lnk", onclick: () => ezOpen(x) }, x.name), el("span", { class: "soft" }, ", " + depName(x.dep)))),
                    p.rows.length > 60 ? el("li", { class: "soft" }, "Resten står i tabellen under.") : null,
                  ),
                )
              : p.sign === "near_copies" || p.sign === "same_rule_other_numbers"
                ? el("details", {}, el("summary", {}, "Se et eksempel side om side"), ezBeside(r), ezMore(r, 1))
                : null,
          ]
        : ezFacts(r)),
    ),
    ezPart("pro", "Forslag fra KI", sign("KI foreslår. Du bestemmer."), el("p", { class: "ezw" }, ezWhat(c))),
    ezPart(
      "ana",
      "Analyse fra KI",
      sign(p ? "KI har skrevet hva regelen er til for, hva som kan gå tapt ved en endring, og hva som taler for og imot." : "KI har skrevet dette om alle funn med samme tegn. Den har ikke vurdert denne regelen for seg."),
      p
        ? ezDl([
            ["Hva er den til for?", p.purpose],
            ["Hva kan gå tapt?", p.loses],
          ])
        : el("p", { class: "soft" }, "Gjelder alle funn med tegnet «" + SIGNN[r.sign].toLowerCase() + "». KI har ikke vurdert denne regelen for seg."),
      el(
        "div",
        { class: "ezpc" },
        el("div", {}, el("b", {}, "Taler for"), el("p", {}, p ? p.pro : s.pro)),
        el("div", {}, el("b", {}, "Taler imot"), el("p", {}, p ? p.con : s.con)),
      ),
    ),
    el("section", { class: "ezv" }, el("h4", {}, "Vær varsom"), ezCare(p ? p.rows : [r]), ezSample(s)),
    !p && r.prop
      ? el("p", { class: "ezn" }, "Funnet er med i et forslag KI har skrevet ut: ", el("button", { type: "button", class: "lnk", onclick: () => ezOpen(r.prop) }, r.prop.title))
      : null,
  ];
}
const ezChip = (lane) => el("span", { class: "ezc", style: "--c:var(--" + EZLANE[lane][1] + ")" }, ico(EZLANE[lane][2], 14), EZLANE[lane][0]);
/* What stands in the list now */
function ezList() {
  const m = ez().mode || "forslag",
    here = new Set(vis);
  if (m === "forslag") return EZ.props.filter((p) => ezWeight(p.lane) && S.kinds.has(p.l) && p.rows.some((r) => here.has(r) || (r.kind !== p.l && ezPast(r)))).sort(ezOrder);
  if (m === "svar") return [...EZ.props, ...EZ.rows].filter((c) => ezAnswer(c.id));
  return vis.filter((r) => ezWeight(r.lane)).sort(ezOrder);
}
/* A guard can have made a finding a question while the proposal it belongs to is of another kind. It is in the choice when all but its kind is. */
const ezPast = (r) => {
  const k = S.kinds;
  S.kinds = new Set(A.kinds.map((_, i) => i));
  const ok = through(r);
  S.kinds = k;
  return ok;
};
const ezFind = (id) => EZ.props.find((p) => p.id === id) || EZ.rows.find((r) => r.id === id);
function ezOpen(c, quiet) {
  ez().at = c.id;
  if (c.rows ? (ez().mode || "forslag") === "alle" : (ez().mode || "forslag") === "forslag") ez().mode = c.rows ? "forslag" : "alle";
  sel = null;
  keep();
  easyDraw();
  $("rows")
    .querySelectorAll("tbody tr")
    .forEach((t) => t.classList.toggle("on", t.dataset.id === c.id));
  if (quiet) return;
  const pane = $("desk").querySelector(".ezcase");
  pane.scrollTop = 0;
  if (innerWidth < 901) pane.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
  pane.querySelector("h3")?.focus({ preventScroll: true });
}
function ezSay(c, v) {
  const a = ez().a,
    old = a[c.id];
  if (old?.v === v) delete a[c.id];
  else a[c.id] = { ...(old || {}), v };
  keep();
  easyDraw();
  figures();
  table();
}
/* What the reader can take along: what they found good, by the ministry that owns the rule, with every mark that says AI wrote it */
function ezText() {
  const L = [...EZ.props, ...EZ.rows].filter((c) => ezAnswer(c.id) === "ja"),
    by = new Map();
  for (const c of L) {
    const d = c.rows ? ezOwner(c) : depName(c.dep);
    (by.get(d) || by.set(d, []).get(d)).push(c);
  }
  const line = (c) => {
    const p = c.rows ? c : null,
      r = p ? p.rows[0] : c,
      s = EZ.signs[r.sign],
      why = ez().a[c.id].t;
    return [
      "### " + (p ? p.title : r.name),
      "",
      "- Funnet i kilden (av et program, ikke validert): " + (p ? p.fact : r.why),
      "- Forslag fra KI (ikke validert): " + ezWhat(c),
      "- Taler for, skrevet av KI: " + (p ? p.pro : s.pro),
      "- Taler imot, skrevet av KI: " + (p ? p.con : s.con),
      ...(p ? ["- Hva kan gå tapt, skrevet av KI: " + p.loses] : []),
      ...(why ? ["- Min grunn: " + why] : []),
      "- Kilde: " + [...new Set((p ? [...p.d.map((d) => ezLov(d)), ...p.q.map((q) => ezLov(q[0], q[2])), ...p.src.map((x) => x[1]), ...(p.d.length || p.q.length ? [] : p.rows.slice(0, 20).map((x) => x.links[1]))] : [r.links[1]]).filter(Boolean))].join(", "),
      "",
    ].join("\n");
  };
  return (
    "# Mulige forenklinger i lover og forskrifter\n\nHentet fra Forvaltningstvilling Norge (forvaltningstvilling.no), et privat initiativ. Et program har funnet tegnene, og KI (" +
    madeBy("forenkling.json proposals", "29. desember 2026", "Claude Opus 5.6").reverse().join(", ") +
    ") har skrevet forslagene. Ingen jurist har kontrollert dem.\n\n" +
    [...by].sort((a, b) => a[0].localeCompare(b[0], "nb")).map(([d, q]) => "## " + d + "\n\n" + q.map(line).join("\n")).join("\n")
  );
}
function ezTake() {
  const n = [...EZ.props, ...EZ.rows].filter((c) => ezAnswer(c.id) === "ja").length;
  return el(
    "div",
    { class: "ezta" },
    el("p", {}, n ? "Du har merket " + nf(n) + " som gode ideer. Ta dem med som tekst, sortert etter departement." : "Merk noe som en god idé, så kan du ta det med som tekst, sortert etter departement."),
    n
      ? el(
          "div",
          { class: "acts" },
          el(
            "button",
            {
              type: "button",
              class: "btn",
              onclick: async (e) => {
                const b = e.currentTarget;
                try {
                  await navigator.clipboard.writeText(ezText());
                  b.textContent = "Kopiert";
                } catch {
                  toast("Teksten kunne ikke kopieres. Last den ned i stedet.");
                }
              },
            },
            "Kopier teksten",
          ),
          el(
            "button",
            {
              type: "button",
              class: "btn",
              onclick: () => {
                const a = el("a", { href: URL.createObjectURL(new Blob([ezText()], { type: "text/markdown" })), download: "forenkling.md" });
                a.click();
                setTimeout(() => URL.revokeObjectURL(a.href), 5000);
              },
            },
            "Last ned",
          ),
        )
      : null,
  );
}
/* The seven kinds of proposal. A press shows only that kind, here and in the table; + and − say how much it counts. */
function ezTiles() {
  const n = {},
    here = new Set(A.rows.filter((r) => ezPast(r)));
  for (const r of here) n[r.lane] = (n[r.lane] || 0) + 1;
  const all = S.kinds.size === A.kinds.length,
    set = (k, d) => {
      ez().w[k] = clamp(ezWeight(k) + d, 0, 5);
      keep();
      easyDraw();
      $("desk").querySelector(`[data-w="${k}${d}"]`)?.focus();
    };
  return el(
    "div",
    { class: "ezts", role: "group", "aria-label": "Hva kan gjøres" },
    Object.entries(EZLANE).map(([k, [name, colour, icon, says]], i) => {
      const w = ezWeight(k),
        on = !all && S.kinds.has(i);
      return el(
        "div",
        { class: "ezti" + (on ? " on" : "") + (w ? "" : " off"), style: "--c:var(--" + colour + ")" },
        el(
          "button",
          {
            type: "button",
            class: "eztb",
            "data-k": k,
            "aria-pressed": on,
            title: says,
            onclick: () => {
              S.kinds = new Set(on && S.kinds.size === 1 ? A.kinds.map((_, j) => j) : [i]);
              rail();
              apply();
              $("desk").querySelector(`[data-k="${k}"]`)?.focus();
            },
          },
          ico(icon, 18),
          el("b", {}, nf(n[k] || 0)),
          el("span", {}, name),
        ),
        el(
          "div",
          { class: "eztw", role: "group", "aria-label": "Hvor mye " + name.toLowerCase() + " skal telle i listen: " + w + " av 5" },
          el("button", { type: "button", "aria-label": "Mindre viktig", "data-w": k + "-1", "aria-disabled": w ? null : "true", onclick: () => w && set(k, -1) }, "−"),
          el(
            "span",
            { "aria-hidden": "true" },
            [1, 2, 3, 4, 5].map((x) => el("i", { class: x <= w ? "y" : null })),
          ),
          el("button", { type: "button", "aria-label": "Mer viktig", "data-w": k + "1", "aria-disabled": w < 5 ? null : "true", onclick: () => w < 5 && set(k, 1) }, "+"),
        ),
      );
    }),
  );
}
function ezHow() {
  const low = new Set(ez().low),
    again = () => {
      keep();
      easyDraw();
    },
    what = (ez().mode || "forslag") === "forslag" ? "hvor mange funn som ligger bak hvert forslag" : "hvor mange ulike tegn regelen har";
  return el(
    "details",
    { class: "ezhow", open: ez().how ? "" : null, ontoggle: (e) => (ez().how = e.currentTarget.open) },
    el("summary", {}, ezOwn() ? "Rekkefølgen er satt av deg" : "Sortert etter " + what),
    el(
      "div",
      {},
      ezOwn()
        ? el("p", {}, "Dine vekter: " + Object.entries(EZLANE).map(([k, [name]]) => name.toLowerCase() + " " + ezWeight(k)).join(", ") + ". Typene med høyest vekt står først. De med 0 er ikke med. Ved lik vekt teller " + what + ".")
        : el("p", {}, "Det er en ren telling, og ved likt antall følger listen id-en. Alle typer teller likt til du bruker + og −. Hvor gammel regelen er, og hva KI-leserne mente, teller ikke."),
      el("b", {}, "Sett regler som gjelder dette, etter de andre"),
      el(
        "div",
        { class: "chips" },
        Object.entries(GUARD).map(([k, [name, why]]) =>
          el(
            "button",
            {
              type: "button",
              class: "chip",
              "aria-pressed": low.has(k),
              title: why,
              "data-g": k,
              onclick: () => {
                low.has(k) ? low.delete(k) : low.add(k);
                ez().low = [...low];
                again();
                $("desk").querySelector(`[data-g="${k}"]`)?.focus();
              },
            },
            name,
          ),
        ),
      ),
      el("p", { class: "soft" }, "Et forslag om å rydde blir alltid gjort om til et spørsmål når regelen gir en rettighet, er en grunnlov eller bærer mange andre. Det kan ikke slås av."),
      ezOwn()
        ? el(
            "button",
            {
              type: "button",
              class: "btn",
              onclick: () => {
                ez().w = {};
                ez().low = [];
                again();
              },
            },
            "Tilbake til ren telling",
          )
        : null,
    ),
  );
}
let ezShown = 40;
function easyDraw() {
  const B = $("desk"),
    old = B.querySelector(".ezlist"),
    top = old?.scrollTop || 0,
    casePos = B.querySelector(".ezcase")?.scrollTop || 0,
    was = B.querySelector(".ezcase")?.dataset.at;
  B.hidden = false;
  $("app").classList.add("notime", "onde", "nodet", "ez");
  $("app").classList.remove("det");
  $("stage").classList.add("dsk", "ez");
  deskKey = "";
  const o = ez(),
    mode = o.mode || "forslag",
    L = ezList(),
    now = L.find((c) => c.id === o.at) || (mode === "svar" ? null : L[0]) || null,
    shown = L.slice(0, Math.max(ezShown, L.indexOf(now) + 5)),
    after = now ? L[L.indexOf(now) + 1] : null,
    answered = Object.keys(o.a).length;
  const pick = (m, w, n) =>
    el(
      "button",
      {
        type: "button",
        "aria-pressed": mode === m,
        "data-m": m,
        onclick: () => {
          o.mode = m;
          ezShown = 40;
          keep();
          easyDraw();
          $("desk").querySelector(".ezlist").scrollTop = 0;
          $("desk").querySelector(`[data-m="${m}"]`).focus();
        },
      },
      w + " (" + nf(n) + ")",
    );
  const list = el(
    "div",
    { class: "ezlist" },
    mode === "svar" ? ezTake() : null,
    L.length
      ? el(
          "ol",
          {},
          shown.map((c) => {
            const r = c.rows ? c.rows[0] : c,
              v = VERD.find((x) => x[0] === ezAnswer(c.id));
            return el(
              "li",
              {},
              el(
                "button",
                { type: "button", "aria-current": c === now ? "true" : null, style: "--c:var(--" + EZLANE[c.lane][1] + ")", onclick: () => ezOpen(c) },
                ico(EZLANE[c.lane][2], 17),
                el("span", {}, el("b", {}, c.rows ? c.title : c.name), el("small", {}, c.rows ? ezOwner(c) : c.why)),
                v ? el("em", { class: v[0] }, v[1]) : null,
              ),
            );
          }),
        )
      : el("p", { class: "soft ezno" }, mode === "svar" ? "Du har ikke svart på noe ennå." : mode === "forslag" ? "Ingen av forslagene KI har skrevet ut, er i utvalget. Se alle funn, eller ta bort et filter." : "Ingen funn i utvalget. Ta bort et filter, eller la flere typer telle."),
    L.length > shown.length
      ? el(
          "button",
          {
            type: "button",
            class: "btn",
            onclick: () => {
              ezShown += 60;
              easyDraw();
            },
          },
          "Vis flere",
        )
      : null,
  );
  const a = now && o.a[now.id];
  B.replaceChildren(
    el(
      "div",
      { class: "ezw0" },
      el(
        "header",
        { class: "dkh" },
        el("h2", {}, "Finn det som kan bli enklere"),
        el("p", { class: "soft" }, ezCount(vis.length, "mulig forenkling", "mulige forenklinger") + " i utvalget. Trykk på en type for å se bare den. Bruk + og − for å si hva som er viktigst."),
        ezHow(),
      ),
      ezTiles(),
      el(
        "div",
        { class: "ezm" },
        el(
          "div",
          { class: "ezleft" },
          el(
            "div",
            { class: "seg3", role: "group", "aria-label": "Hva listen viser" },
            pick("forslag", "Forslag", EZ.props.length),
            pick("alle", "Alle funn", A.rows.length),
            pick("svar", "Mine svar", answered),
          ),
          list,
        ),
        el(
          "div",
          { class: "ezright" },
          now
            ? [
                el("article", { class: "ezcase", "data-at": now.id, "aria-label": now.rows ? now.title : now.name }, ezCase(now)),
                el(
                  "footer",
                  { class: "ezf" },
                  el(
                    "div",
                    { class: "ezfb", role: "group", "aria-label": "Hva mener du?" },
                    el("b", {}, "Hva mener du?"),
                    VERD.map(([v, w]) =>
                      el(
                        "button",
                        {
                          type: "button",
                          class: "btn " + v,
                          "aria-pressed": a?.v === v,
                          "data-v": v,
                          onclick: () => {
                            ezSay(now, v);
                            $("desk").querySelector(`[data-v="${v}"]`)?.focus();
                          },
                        },
                        w,
                      ),
                    ),
                    after ? el("button", { type: "button", class: "btn eznx", onclick: () => ezOpen(after) }, "Neste") : null,
                  ),
                  a
                    ? el("input", {
                        class: "f",
                        type: "text",
                        maxlength: 300,
                        "aria-label": "Hvorfor mener du det?",
                        placeholder: "Hvorfor? Lagres bare i denne nettleseren.",
                        value: a.t || "",
                        oninput: (e) => {
                          a.t = e.target.value;
                          keep();
                        },
                      })
                    : null,
                ),
              ]
            : el("p", { class: "soft ezno" }, "Velg noe i listen."),
        ),
      ),
    ),
  );
  B.querySelector(".ezlist").scrollTop = top;
  if (now && was === now.id) B.querySelector(".ezcase").scrollTop = casePos;
}
Object.assign(PARTI, { [EASY]: ["Forenkle", "broom"] });
