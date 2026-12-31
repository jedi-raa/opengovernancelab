/* ---- The full prototype for one event: someone needs aids in everyday life. What lasts is written down once and holds until something changes. After that one only says
   what one needs. The law's age limits are watched, so that nobody loses a right by asking too late. ---- */
const HMF = "f1997-04-15-318",
  AKF = "f2014-06-25-865",
  HJM0 = {
    age: 34,
    last: true, // whether it lasts
    walk: true, // can hardly walk
    hear: false,
    deaf: false, // cannot follow a talk even with a hearing aid
    sight: false,
    blind: false,
    bus: true, // cannot use public transport
    hours: 10, // hours of help a week
    had: false, // had personal assistance before 67
    want: ["ga"],
    work: "jobb",
    cost: [],
    course: false,
  },
  HMOM = [
    ["Første gang", { age: 34, hours: 10, hear: false, had: false, want: ["ga"] }],
    ["Noe nytt", { age: 36, hours: 10, hear: false, had: false, want: ["ga", "akt", "ut"] }],
    ["Trenger mer", { age: 52, hours: 34, hear: true, had: false, want: ["ga", "hore", "bolig", "ass"] }],
    ["Etter 67", { age: 68, hours: 34, hear: true, had: true, want: ["ga", "hore", "ass"] }],
  ];
function hjelpRules(s) {
  const w = (k) => s.want.includes(k),
    lasts = [s.last, "Behovet er varig", FTRL, "10-6"],
    fits = [null, "Hjelpemidlet er nødvendig og passer for deg", FTRL, "10-6"];
  return [
    ruleOf(
      "stol",
      "stat-rullestol-og-scooter",
      "Nav",
      [
        [w("ga"), "Du trenger hjelp til å komme deg fram", FTRL, "10-7"],
        [s.walk, "Du har store vansker med å gå", FTRL, "10-6"],
        lasts,
        fits,
      ],
      "Lånes så lenge du trenger den",
    ),
    ruleOf(
      "park",
      "parkeringstillatelse-for-forflytningshemmede",
      "Kommunen",
      [
        [s.walk, "Du kan ikke gå, eller har store vansker med å gå et stykke", "f2016-03-18-264", "3"],
        [s.sent || null, "Legen har skrevet det", "f2016-03-18-264", "3"],
        [null, "Du trenger det der du bor, jobber eller er aktiv", "f2016-03-18-264", "3"],
      ],
      "Parkering i hele landet",
    ),
    ruleOf(
      "hore",
      "stat-hoereapparat",
      "Nav",
      [
        [w("hore"), "Du vil høre bedre", FTRL, "10-7"],
        [s.hear, "Høreapparat betyr mye for hørselen din", "f1997-04-18-337", "1"],
        [s.sent || null, "En hørselssentral eller avtalespesialist har undersøkt deg", "f1997-04-18-337", "4"],
      ],
      "Høreapparat med tilbehør",
    ),
    ruleOf(
      "tolk",
      "stat-tolk-for-doeve-doevblinde-og-hoerselshemmede",
      "Nav",
      [[s.deaf, "Du kan ikke følge en samtale, selv med høreapparat", "f1997-04-15-320", "1"]],
      "Tolk når du trenger det",
    ),
    ruleOf(
      "syn",
      "stat-briller-og-kontaktlinser-for-synshemmede",
      "Nav",
      [[w("se"), "Du vil se bedre", FTRL, "10-7"], [s.sight, "Synet er vesentlig og varig nedsatt", FTRL, "10-6"], fits],
      "Hjelpemidler for synet",
    ),
    ruleOf(
      "hund",
      "stat-foererhund",
      "Nav",
      [
        [s.blind, "Du kan ikke finne fram ved hjelp av synet", HMF, "4"],
        [s.course || null, "Du har vært på forkurs og er godkjent", "f1997-04-15-322", "8"],
      ],
      "Førerhund",
    ),
    ruleOf(
      "akt",
      "stat-aktivitetshjelpemidler",
      "Nav",
      [
        [w("akt"), "Du vil være i fysisk aktivitet", s.age < 26 ? HMF : AKF, "2"],
        lasts,
        ...(s.age < 26 ? [] : [[null, "Det er penger igjen i årets ramme", AKF, "3"]]),
      ],
      s.age < 26 ? "Utstyr til lek, trening og sport" : "Utstyr på lån. Du betaler 10 prosent, høyst 7 000 kroner",
    ),
    ruleOf(
      "bolig",
      "stat-tilskudd-til-ombygging-av-bolig",
      "Nav",
      [[w("bolig"), "Boligen er vanskelig å bruke", HMF, "2"], lasts, [null, "Det som trengs, kan samles på ett plan", HMF, "2"]],
      "Tilskudd til å gjøre boligen lettere å bruke",
    ),
    ruleOf(
      "reise",
      "stat-arbeids-og-utdanningsreiser",
      "Nav",
      [
        [s.work !== "ute", "Du er i jobb eller tar utdanning", "f2014-05-16-648", "2"],
        [s.bus, "Du kan ikke bruke buss og tog", "f2014-05-16-648", "3"],
        [s.last, "Det varer mer enn ett år", "f2014-05-16-648", "2"],
      ],
      "Reisen til jobb eller skole, minus en egenandel",
    ),
    ruleOf(
      "grunn",
      "stat-grunnstoenad",
      "Nav",
      [
        [s.last, "Behovet er varig", FTRL, "6-3"],
        [s.cost.length > 0, "Du har faste ekstrautgifter", FTRL, "6-3"],
        ...(s.cost.includes("reise")
          ? [[s.cost.some((c) => c !== "reise") || s.age < 70, "Støtten til reiser begynte før du fylte 70", FTRL, "6-3"]]
          : []),
        [null, "Utgiftene er minst like høye som laveste sats", FTRL, "6-3"],
      ],
      "Fast støtte til ekstrautgiftene",
    ),
    ruleOf(
      "bpa",
      "brukerstyrt-personlig-assistanse",
      "Kommunen",
      [
        [w("ass"), "Du vil styre hjelpen selv", PBRL, "2-1d"],
        [s.age < 67 || s.had, "Du er under 67 år, eller fikk det før du fylte 67", PBRL, "2-1d"],
        [
          s.hours >= 32 ? true : s.hours >= 25 ? null : false,
          "Du trenger minst 32 timer i uken, eller 25 når kommunen ikke kan vise at det blir vesentlig dyrere",
          PBRL,
          "2-1d",
        ],
        [s.last, "Behovet varer mer enn to år", PBRL, "2-1d"],
      ],
      "Du velger hvem som hjelper deg, og når",
    ),
    ruleOf(
      "stotte",
      "stoettekontakt",
      "Kommunen",
      [
        [w("ut"), "Du vil ha noen å gjøre ting sammen med", HOL, "3-2"],
        [null, "Kommunen mener at du trenger det", HOL, "3-2"],
      ],
      "En fast person noen timer i uken",
    ),
    ruleOf(
      "straks",
      "korttidsutlaan-av-hjelpemidler",
      "Kommunen",
      [[s.want.length > 0, "Du mangler noe nå", "f2011-12-16-1256", "9"]],
      "Utstyr hjem mens du venter",
    ),
    ruleOf(
      "ledsager",
      "ledsagerbevis",
      "Kommunen",
      [
        [s.last, "Behovet er varig"],
        [null, "Kommunen bestemmer reglene selv"],
      ],
      "Bevis for den som er med deg",
    ),
  ];
}
FULL.hjelpem = {
  s0: HJM0,
  roles: [
    ["meg", "Du"],
    ["fag", "Fagpersonen"],
    ["sak", "Saksbehandleren"],
  ],
  moments: HMOM,
  told: (o) => "du er " + o.age + " år.",
  // What is written down holds until something changes: at the second and the fourth moment nothing has
  keeps: (k, s) => (k === 1 || k === 3 ? s.sent : false),
  rules: hjelpRules,
  sees: {
    Nav: ["Hva som er varig", "Hva du trenger", "Jobb eller utdanning"],
    Kommunen: ["Hva du trenger hjemme", "Timer med hjelp"],
    "Sykehus og hørselssentral": ["At du vil ha time"],
  },
  secret: "Bare fagpersonen ser diagnosen.",
  who: "Du",
  giver: "Fagpersonen",
  wait: "Venter på fagpersonen",
  yes: "Venter på at du sier ja",
  unasked: [],
  me: "Det du trenger",
  can: "Det du kan få",
  asks: "Si hva du trenger",
  intro: (s, un) =>
    !s.sent
      ? s.mom === 2
        ? "Noe har endret seg. Fagpersonen skriver det inn én gang, og resten følger etter."
        : "Fagpersonen skriver hva som er varig. Det gjøres én gang."
      : un === 3
        ? "Det som er varig, er skrevet ned. Si ja til å dele det, så slipper du å bevise det igjen."
        : s.mom === 1
          ? "Vi vet det som er varig. Du trenger bare å si hva som er nytt."
          : "Det som er varig, gjelder til noe endrer seg. Du trenger ikke søke på nytt.",
  first: (s) =>
    s.age < 67 && s.hours >= 25 && !s.want.includes("ass")
      ? [el("p", { class: "tip" }, "Vil du styre hjelpen selv? Da må du få det før du fyller 67. ", parB({ l: PBRL, p: "2-1d" }))]
      : [],
  ask: (s) => [
    pick(
      "Hva vil du ha hjelp til?",
      s.want,
      [
        ["ga", "Komme meg fram"],
        ["hore", "Høre"],
        ["se", "Se"],
        ["akt", "Være aktiv"],
        ["ut", "Treffe folk"],
        ["bolig", "Bruke boligen"],
        ["ass", "Styre hjelpen selv"],
      ],
      (v, t) => fullSet({ want: flip(s.want, v) }, (s.want.includes(v) ? "Du tok bort: " : "Du la til: ") + t.toLowerCase() + "."),
    ),
    pick(
      "Hva gjør du om dagen?",
      s.work,
      [
        ["jobb", "Jobber"],
        ["skole", "Tar utdanning"],
        ["ute", "Ingen av delene"],
      ],
      (v, t) => fullSet({ work: v }, "Du svarte: " + t.toLowerCase() + "."),
    ),
    pick(
      "Ekstra utgifter",
      s.cost,
      [
        ["reise", "Reise"],
        ["drift", "Strøm og drift av utstyr"],
        ["slit", "Slitte klær"],
      ],
      (v) => fullSet({ cost: flip(s.cost, v) }, "Du svarte om utgifter."),
    ),
  ],
  doc: [
    "Det som varer, én gang",
    "Lege, ergoterapeut eller hørselssentral skriver det inn. Hvert kryss svarer på et vilkår i loven.",
    "Skrevet ned. Det gjelder til noe endrer seg.",
    "skrev ned det som er varig.",
  ],
  ticks: (s) => [
    pick(
      "Er behovet varig?",
      s.last,
      [
        [true, "Ja"],
        [false, "Nei"],
        [null, "Vet ikke ennå"],
      ],
      (v) => fullSet({ last: v, sent: false }, "Fagpersonen endret erklæringen."),
    ),
    fullTick("walk", "Kan ikke gå, eller har store vansker med å gå", "Rullestol og parkering"),
    fullTick("bus", "Kan ikke bruke buss og tog", "Reise til jobb og skole"),
    fullTick("hear", "Hører så dårlig at høreapparat betyr mye", "Høreapparat"),
    fullTick("deaf", "Kan ikke følge en samtale med høreapparat", "Tolk"),
    fullTick("sight", "Synet er vesentlig nedsatt", "Hjelpemidler for synet"),
    fullTick("blind", "Kan ikke finne fram ved hjelp av synet", "Førerhund"),
    el(
      "label",
      { class: "srg" },
      el("b", {}, "Timer med hjelp i uken"),
      el("input", {
        type: "range",
        min: "0",
        max: "60",
        value: String(s.hours),
        onchange: (e) => fullSet({ hours: +e.target.value, sent: false }, "Timene med hjelp er endret."),
        oninput: (e) => (e.target.nextSibling.textContent = e.target.value),
      }),
      el("output", {}, nf(s.hours)),
    ),
  ],
  gone: (b, i) => [
    ["Skjemaer", nf(b.forms), "0"],
    ["Ganger helsen må forklares", nf(fullAsk(i, "H")), "1"],
    ["Oppgis på nytt", nf(b.again), "0"],
    ["Kontorer å følge opp", nf(b.co + 1), "1"],
  ],
  parts: "Det som er varig, delt opp",
  needs: () => [
    "En regel som lar Nav og kommunen bruke den samme erklæringen når du sier ja.",
    [
      "Aktivitetsutstyr etter 26 år stopper når årets penger er brukt, og da kan du ikke klage. Det bør avklares. ",
      parB({ l: AKF, p: "6" }),
    ],
    ["Aldersgrensene bør varsles i god tid. ", parB({ l: PBRL, p: "2-1d" })],
  ],
  how: "KI har laget prototypen og gjort vilkårene i loven om til spørsmål. Den dekker ikke alle unntak. Personen er tenkt, og ingenting blir sendt eller lagret. Loven må tillate at de deler.",
};
