/* Building case: one homeowner who wants a garage or a small extension on a built plot.
   Order of work: are the facts there, is the building small enough to need no application, does it fit the plan (four checks),
   was the neighbour told, which time limit applies, and then the two judgements the law gives to people: dispensation and looks.
   A step that finds a breach of the plan goes on, so that the applicant gets every reason at once. */
(function () {
  const P = typeof module === "object" ? require("../saksbehandling/engine.js") : window.PROTO;
  const num = (x) => (Math.round(x * 100) / 100).toString().replace(".", ",");
  const has = (x) => typeof x === "number" && isFinite(x);
  const isDate = (x) => typeof x === "string" && /^\d{4}-\d{2}-\d{2}$/.test(x) && !isNaN(Date.parse(x));
  const garage = (f) => String(f.kind).startsWith("garage");
  const thing = (f) => (garage(f) ? "garasjen" : "tilbygget");
  const it = (f) => (garage(f) ? "den" : "det");
  const list = (a) => (a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " og " + a[a.length - 1]);
  const upper = (s) => s.charAt(0).toUpperCase() + s.slice(1);

  /* --- limits in the law ------------------------------------------------------------------------------------------- */
  const FREE = { garage: 50, extension: 15, ridge: 4, eaves: 3, border: 1 };   // byggesaksforskriften § 4-1 a and b
  const SELF = { garage: 70, extension: 50 };                                  // byggesaksforskriften § 3-1 a and b
  const NEAR = 50;                                                             // byggteknisk forskrift § 6-4
  const NOTICE_DAYS = 14, REPLY_DAYS = 28;                                     // § 21-3; the second is our own choice

  const free = (f) => (f.kind === "garage" ? f.area <= FREE.garage && f.ridge <= FREE.ridge && f.eaves <= FREE.eaves && f.border >= FREE.border
    : f.kind === "extension" && f.area <= FREE.extension);
  const needed = (f) => Math.max(4, f.eaves / 2);                              // pbl § 29-4: half the height, never under 4 m
  const share = (f) => ((f.built + f.area) * 100) / f.plot;
  const room = (f) => Math.max(0, Math.floor((f.planPct * f.plot) / 100 - f.built + 1e-9));   // m2 the plan still has room for
  const fits = (f) => (f.built + f.area) * 100 <= f.planPct * f.plot + 1e-9;

  const pct = (f) => { const s = share(f); let d = 1; while (d < 6 && (Number(s.toFixed(d)) <= f.planPct) !== fits(f)) d++; return Number(s.toFixed(d)).toString().replace(".", ","); };

  /* --- the plan checks, read from the results so that a person's overruling counts ----------------------------------- */
  const CHECKS = { use: "for mye av tomta blir bebygd", height: "bygget blir for høyt", distance: "bygget står for nær naboens grense", map: "bygget står der planen ikke åpner for det" };
  const label = (c, k) => (k === "map" && c.f.map === "line" ? "bygget går over byggegrensen" : CHECKS[k]);
  const breaches = (c) => Object.keys(CHECKS).filter((k) => c.r[k] === "no");
  const remarks = (f) => f.neighbour === "light" || f.neighbour === "look";
  const remarkText = (f) => (f.neighbour === "light" ? "om lys og utsikt" : "om utseende og størrelse");
  const easter = (y) => {   // the Gregorian rule, gives Easter Sunday
    const a = y % 19, b = Math.floor(y / 100), c = y % 100, h = (19 * a + b - (b >> 2) - Math.floor((b - Math.floor((b + 8) / 25) + 1) / 3) + 15) % 30;
    const l = (32 + 2 * (b % 4) + 2 * (c >> 2) - h - (c % 4)) % 7, m = Math.floor((a + 11 * h + 22 * l) / 451), n = h + l - 7 * m + 114;
    return y + "-0" + Math.floor(n / 31) + "-" + String((n % 31) + 1).padStart(2, "0");
  };
  const workday = (iso) => {   // forvaltningslovforskriften § 41: never a Saturday, a Sunday or a public holiday
    const off = (d) => [0, 6].includes(new Date(d + "T00:00:00Z").getUTCDay()) || ["01-01", "05-01", "05-17", "12-25", "12-26"].includes(d.slice(5))
      || [-3, -2, 1, 39, 50].includes(P.daysBetween(easter(Number(d.slice(0, 4))), d));
    while (off(iso)) iso = P.addDays(iso, 1);
    return iso;
  };
  const oneYearAfter = (iso) => { const y = Number(iso.slice(0, 4)) + 1, s = y + iso.slice(4); return isNaN(Date.parse(s)) || iso.slice(5) === "02-29" ? y + "-02-28" : s; };

  /* What the applicant can change to get a yes. Only what the figures in the case show. */
  function fixes(c) {
    const f = c.f, out = [], b = breaches(c);
    if (c.r.disp === "yes" && !c.v.unasked) return out;   // the breach is accepted, so mending it would not turn the refusal
    if (b.includes("use") && !fits(f)) {
      const r = room(f);
      out.push({ text: r >= 5 ? "Gjør " + thing(f) + " mindre. Planen har plass til høyst " + r + " m² til på tomta. Du har tegnet " + num(f.area) + " m²." : "Planen har bare plass til " + r + " m² til på tomta. Da må noe annet rives, eller du må søke om dispensasjon.", rules: ["pct"] });
    }
    if (b.includes("height") && f.ridge > f.planRidge) out.push({ text: "Senk mønet fra " + num(f.ridge) + " til høyst " + num(f.planRidge) + " meter.", rules: ["plan"] });
    if (b.includes("distance") && f.border < needed(f)) out.push({ text: "Flytt " + thing(f) + " til minst " + num(needed(f)) + " meter fra grensen" + (f.neighbour === "yes" ? "." : ", eller få skriftlig ja fra naboen. Med et slikt ja kan kommunen godkjenne en kortere avstand."), rules: ["distance"] });
    if (b.includes("map") && f.map === "line") out.push({ text: "Flytt " + thing(f) + " innenfor byggegrensen i planen, hvis det er mulig. Et mindre bygg kan gjøre det lettere å få plass.", rules: ["plan"] });
    const size = Math.min(Math.floor(f.area), room(f), FREE.garage), ridge = Math.min(FREE.ridge, f.planRidge);
    if (f.kind === "garage" && !c.v.free && out.length && !b.includes("map") && size >= 15 && ridge >= 2.5)
      out.push({ text: "Eller gjør garasjen så liten at du slipper å søke. Da kan den være høyst " + size + " m², med møne på høyst " + num(ridge) + " meter og gesims på høyst " + num(Math.min(FREE.eaves, ridge)) + " meter, og stå minst 1 meter fra grensen og fra andre bygg. Resten av planen gjelder fortsatt.", rules: ["free", "plan"] });
    return out;
  }

  /* --- letters ----------------------------------------------------------------------------------------------------- */
  const COMPLAIN = (what) => ({ head: "Hvis du er uenig", text: what + " Fristen er tre uker fra du fikk brevet. Skriv hvilket vedtak du klager på, hva du vil ha endret, og gjerne hvorfor. Send klagen til kommunen. Vi ser på saken en gang til. Endrer vi ikke vedtaket, avgjør statsforvalteren klagen. Du kan be om å få se alle dokumentene i saken, og du kan spørre oss om hjelp til å klage.", rules: ["complain", "body", "letter"] });
  const WHO = (run) => {
    const people = run.steps.filter((s) => s.by === "human");
    if (run.ctx.v.deemed) return { head: "Hvem som har avgjort", text: "Et dataprogram har regnet på mål, avstander og frister. Tillatelsen følger av loven fordi fristen er ute. " + (people.length ? "En saksbehandler har vurdert dette: " + list(people.map((s) => "«" + s.title + "»")) + ". " : "") + "Et menneske i kommunen har sjekket brevet før det ble sendt.", rules: ["three", "gdpr"] };
    return { head: "Hvem som har avgjort", text: "Et dataprogram har regnet på mål, avstander og frister. " + (people.length ? "En saksbehandler har vurdert dette: " + list(people.map((s) => "«" + s.title + "»")) + ". " : "") + "Et menneske i kommunen står for vedtaket. Loven åpner i dag ikke for at programmet avgjør en slik sak alene.", rules: ["gdpr"] };
  };
  const humanReasons = (run) => run.steps.filter((s) => s.by === "human" && s.result !== "ask").map((s) => {
    const reason = s.overridden ? s.overridden.reason : s.answer && s.answer.reason;
    if (s.id === "disp" && run.ctx.v.unasked) return { text: "En saksbehandler mener at det kan være grunnlag for dispensasjon. Loven krever likevel at du søker om det og skriver hvorfor. Derfor er ingenting avgjort ennå.", rules: ["hear"] };
    const said = s.overridden ? "Systemet kom til at kravet " + (s.result === "yes" ? "ikke var" : "var") + " oppfylt. Saksbehandleren har kommet til at det " + (s.result === "yes" ? "er" : "ikke er") + " oppfylt." : s.text;
    return { text: "Saksbehandleren vurderte «" + s.title + "». " + said + (reason ? " Grunnen er: " + reason.replace(/\.$/, "") + "." : ""), rules: s.rules };
  });
  const SITE = { text: "Du skrev at bygget ikke får plass et annet sted på tomta. Det er tatt med i vurderingen av dispensasjon.", rules: ["disp"] };
  const RULE = { use: ["pct", "plan"], height: ["plan", "height"], distance: ["distance"], map: ["plan"] };

  function granted(c, run) {
    const f = c.f, v = c.v, t = thing(f), parts = [];
    const report = { head: "Når " + t + " er ferdig", text: "Meld fra til kommunen senest fire uker etter at " + t + " er ferdig. Ta med datoen, størrelsen og et kart som viser avstanden til grensene" + (garage(f) ? "." : ", og skriv hva rommene skal brukes til."), rules: ["free"] };
    if (v.free && !breaches(c).length) {
      parts.push({ text: "Du trenger ikke å søke om " + t + ". Du kan bygge når du vil, så lenge du bygger slik du har oppgitt.", rules: ["free"] });
      parts.push({ head: "Hvorfor", text: upper(t) + " er på " + num(f.area) + " m² og holder seg innenfor målene for bygg som er unntatt fra søknad. " + (fits(f) ? "Med " + t + " blir " + pct(f) + " prosent av tomta bebygd. Planen tillater " + num(f.planPct) + " prosent. " : "") + (f.ridge <= f.planRidge ? "Mønet er " + num(f.ridge) + " meter, og planen tillater " + num(f.planRidge) + ". " : "") + "Avstanden til naboens grense er " + num(f.border) + " meter.", rules: ["free", "pct", "plan", "distance"] });
      humanReasons(run).forEach((p) => parts.push(p));
      parts.push({ head: "Ditt ansvar", text: "Du har selv ansvaret for at målene stemmer og at reglene følges. Bygger du større, høyere eller nærmere grensen, kan du likevel måtte søke. Trenger du tillatelse fra andre, for eksempel fordi bygget står nær en vei, må du ha den før du starter. Du trenger ikke å varsle naboen, men det er lurt å ta en prat.", rules: ["plan", "free"] });
      parts.push(report);
      parts.push({ head: "Hvis du er uenig", text: "Dette er et råd til deg og ikke et vedtak. Derfor kan du ikke klage på det. Mener du at du trenger en tillatelse, kan du sende en søknad. Svaret på den kan du klage på.", rules: ["complain"] });
      return { title: "Du trenger ikke å søke om " + t, parts };
    }
    if (v.free) parts.push({ text: "Du får dispensasjon for " + t + ". Fordi bygget er så lite, trenger du ikke en egen byggetillatelse i tillegg.", rules: ["disp", "free"] });
    else if (v.deemed) parts.push({ text: "Du kan bygge " + t + ". Kommunen brukte for lang tid, og da regnes tillatelsen som gitt fra " + P.day(P.addDays(v.deadline, 1)) + ". Vi beklager at du måtte vente.", rules: ["three"] });
    else parts.push({ text: "Du får tillatelse til å bygge " + t + " på " + num(f.area) + " m²" + (breaches(c).length ? ". Du får også dispensasjon fra det bygget bryter med" : "") + ".", rules: breaches(c).length ? ["right", "disp"] : ["right"] });
    const b = breaches(c), ok = [];
    if (!b.includes("use") && fits(f)) ok.push("Med " + t + " blir " + pct(f) + " prosent av tomta bebygd. Planen tillater " + num(f.planPct) + " prosent.");
    if (!b.includes("height") && f.ridge <= f.planRidge) ok.push("Mønet er " + num(f.ridge) + " meter. Planen tillater " + num(f.planRidge) + " meter.");
    if (!b.includes("distance")) ok.push("Avstanden til naboens grense er " + num(f.border) + " meter" + (f.border >= needed(f) ? ", og kravet er " + num(needed(f)) + " meter." : "."));
    parts.push({ head: "Hvorfor", text: ["Kommunen skal si ja når bygget følger loven og planen."].concat(ok).join(" "), rules: ["right", "pct", "plan", "distance"] });
    if ((run.steps.find((s) => s.id === "look") || {}).by === "system" && c.r.look === "yes") parts.push({ text: "Kommunen skal også se på hvordan bygget ser ut. Bygget følger planen, og ingen naboer har merknader. Derfor har vi godtatt utseendet uten en egen vurdering.", rules: ["looks", "choice1"] });
    if (b.length) parts.push({ text: "Bygget bryter likevel med en regel: " + list(b.map((k) => label(c, k))) + ". Derfor måtte du ha dispensasjon.", rules: ["disp"].concat(RULE[b[0]]) });
    if (b.length && f.wants === "site") parts.push(SITE);
    humanReasons(run).forEach((p) => parts.push(p));
    if (remarks(f)) parts.push({ head: "Merknadene fra naboen", text: "Naboen har skrevet til deg " + remarkText(f) + ". " + (v.deemed ? "" : "Vi har lest merknadene. ") + "Naboen får også dette brevet. Naboen kan klage, og kan be om at byggingen venter til klagen er avgjort.", rules: ["right", "letter"] });
    if (v.back) parts.push({ head: "Du får penger tilbake", text: "Fristen vår var " + P.day(v.deadline) + ". Vi brukte for lang tid, og derfor får du tilbake " + v.back + " prosent av gebyret. Du trenger ikke å gjøre noe.", rules: ["back"] });
    parts.push({ head: "Hva skjer nå", text: "Bygg slik tegningene viser. Du må starte innen tre år, ellers faller " + (v.free ? "dispensasjonen" : "tillatelsen") + " bort. Naboen har også rett til å klage. Starter du før klagefristen er ute, tar du en risiko." + (v.free ? "" : " Når " + t + " er ferdig, må du søke om ferdigattest (plan- og bygningsloven § 21-10). Vent med å bruke bygget til du har fått den. Får du ikke svar innen tre uker, kan du ta bygget i bruk (§ 21-7 sjuende ledd)."), rules: ["lapse", "complain"] });
    if (v.free) parts.push(report);
    parts.push(WHO(run)); parts.push(COMPLAIN("Du kan klage på vedtaket."));
    return { title: v.free ? "Vedtak om dispensasjon for " + t : v.deemed ? "Du kan bygge " + t : "Vedtak: Du får bygge " + t, parts };
  }

  function refused(c, run) {
    const f = c.f, v = c.v, t = thing(f), b = breaches(c), parts = [], given = c.r.disp === "yes", byRule = given ? [] : b.filter((k) => !(run.steps.find((s) => s.id === k) || {}).overridden && !((run.steps.find((s) => s.id === k) || {}).answer));
    const change = fixes(c);
    parts.push({ text: "Du får ikke tillatelse til å bygge " + t + " slik " + it(f) + " er tegnet nå." + (change.length ? " Vi vet at det er en skuffelse. Lenger ned står det hva du kan endre." : " Vi vet at det er en skuffelse. Ta gjerne kontakt, så ser vi sammen på hva du kan endre."), rules: ["right"] });
    const why = { use: "Med " + t + " blir " + pct(f) + " prosent av tomta bebygd. Planen tillater høyst " + num(f.planPct) + " prosent.",
      height: "Mønet er " + num(f.ridge) + " meter. Planen tillater høyst " + num(f.planRidge) + " meter.",
      distance: "Bygget står " + num(f.border) + " meter fra naboens grense. Det skal være minst " + num(needed(f)) + " meter.",
      map: "Bygget står over byggegrensen i planen." };
    byRule.forEach((k, i) => parts.push({ head: i ? undefined : "Hvorfor", text: why[k], rules: RULE[k] }));
    parts.forEach((p) => { if (p.head === undefined) delete p.head; });
    if (c.r.disp === "no" && f.wants === "site") parts.push(SITE);
    if (given) parts.push({ head: "Hvorfor", text: "Bygget bryter med en regel: " + list(b.map((k) => label(c, k))) + ". Det har vi sagt ja til å gjøre unntak fra, så det er ikke grunnen til avslaget.", rules: ["disp"].concat(RULE[b[0]]) });
    humanReasons(run).forEach((p, i) => parts.push(i || byRule.length || given ? p : Object.assign({ head: "Hvorfor" }, p)));
    if (b.length && f.wants === "final") parts.push({ text: "Du har ikke søkt om dispensasjon, og du har bedt om svar på tegningene slik de er. Da kan vi ikke gi tillatelse.", rules: ["plan", "disp"] });
    change.forEach((p, i) => parts.push(i ? p : Object.assign({ head: b.length > 1 && change.filter((x) => !x.text.startsWith("Eller")).length === b.length ? "Dette må du endre for å få ja" : "Dette kan gi et ja" }, p)));
    if (b.length && f.wants === "final") parts.push({ text: "Vil du ikke endre noe, kan du søke om dispensasjon. Skriv hvorfor du trenger den, og varsle naboen om det. Dispensasjon er et unntak. Hensynet bak regelen må fortsatt være ivaretatt, og fordelene må være klart større enn ulempene.", rules: ["disp", "hear"] });
    if (v.back) parts.push({ head: "Du får penger tilbake", text: "Fristen vår var " + P.day(v.deadline) + ". Vi brukte for lang tid, og derfor får du tilbake " + v.back + " prosent av gebyret.", rules: ["back"] });
    if (remarks(f)) parts.push({ text: "Naboen som har merknader, får også beskjed om vedtaket.", rules: ["right"] });
    parts.push({ head: "Hva skjer nå", text: "Saken er avsluttet, og du kan ikke begynne å bygge. Du kan sende en ny søknad når som helst. Vil du snakke med oss først, kan du be om en forhåndskonferanse. Det er et møte om planene dine.", rules: ["right"] });
    parts.push(WHO(run)); parts.push(COMPLAIN("Du kan klage på avslaget."));
    return { title: "Vedtak: Du får ikke bygge " + t + " slik " + it(f) + " er tegnet", parts };
  }

  function missing(c, run) {
    const f = c.f, v = c.v, t = thing(f), until = P.day(P.addDays(P.TODAY, REPLY_DAYS)), parts = [];
    if (v.gap === "firm") {
      parts.push({ text: upper(t) + " er for " + (garage(f) ? "stor" : "stort") + " eller for avansert til at du kan søke alene. Et foretak med ansvarsrett må stå for søknaden, tegningene og byggingen. Er det din egen bolig, kan du spørre kommunen om du kan bli godkjent som selvbygger i stedet (byggesaksforskriften § 6-8).", rules: ["firm", "self"] });
      parts.push({ head: "Dette kan du gjøre", text: "Få et foretak til å søke for deg. Eller tegn " + t + " mindre: " + (garage(f) ? "Du kan søke selv om en garasje på høyst 70 m² i én etasje, som ingen skal bo i." : "Du kan søke selv om ett tilbygg på høyst 50 m² som står på egen grunnmur eller søyler."), rules: ["self"] });
    } else if (v.gap === "notice") {
      parts.push({ text: "Vi kan ikke avgjøre søknaden om " + t + " ennå. " + v.why, rules: v.why.includes("ett år") ? ["renew"] : ["notice"] });
      parts.push({ head: "Dette må du gjøre", text: v.todo, rules: ["notice"] });
      const b = breaches(c), asked = f.wants === "site" || f.wants === "wish";
      if (b.length) parts.push({ head: "Se på dette samtidig", text: "Slik " + it(f) + " er tegnet nå, stemmer det ikke med reglene: " + list(b.map((k) => label(c, k))) + ". " + (asked ? "Du har søkt om dispensasjon. Varselet til naboene må si hvilken regel du vil ha unntak fra." : "Du kan endre tegningene eller søke om dispensasjon. Da kan du måtte varsle naboene på nytt. Gjelder saken dispensasjon, må varselet si hvilken regel du vil ha unntak fra."), rules: ["disp", "hear", "renew"] });
    } else if (v.gap === "plan") {
      parts.push({ text: "Vi har sett på søknaden om " + t + ". Slik " + it(f) + " er tegnet nå, stemmer det ikke med reglene: " + list(breaches(c).map((k) => label(c, k))) + ". Du har ikke søkt om dispensasjon. Før vi avgjør saken, vil vi gi deg sjansen til å rette på det.", rules: ["plan", "disp"] });
      fixes(c).forEach((p, i) => parts.push(i ? p : Object.assign({ head: "Dette kan du endre" }, p)));
      parts.push({ head: fixes(c).length ? "Eller søk om dispensasjon" : "Du kan søke om dispensasjon", text: "Skriv hvilken regel du vil ha unntak fra, og hvorfor. Naboen må få varsel om det. Dispensasjon er et unntak, og et menneske vurderer den." + (v.unasked ? "" : " Du kan også be om svar på tegningene slik de er. Da blir det trolig avslag."), rules: ["disp", "hear"] });
    } else {
      parts.push({ text: "Takk for søknaden om " + t + ". Vi mangler noe før vi kan behandle den.", rules: ["enough"] });
      if (v.needs.length) parts.push({ head: "Dette trenger vi fra deg", text: v.needs.map((x) => upper(x) + ".").join(" "), rules: ["enough"] });
      if (v.ours.length) parts.push({ head: "Dette finner vi selv", text: "Vi må også finne " + list(v.ours) + ". Det gjør kommunen." + (v.needs.length ? "" : " Du trenger ikke å gjøre noe nå. Vi skriver til deg når det er klart."), rules: ["plan"] });
    }
    parts.splice(1, 0, ...humanReasons(run));   // right after the opening, so that the reason comes before what to do
    const wait = v.gap === "notice" || v.gap === "facts";   // a breach of the plan does not make the application incomplete
    if (v.gap !== "facts" || v.needs.length) parts.push({ head: "Frist", text: (v.gap === "plan" ? "Gi oss svar innen " : "Send oss dette innen ") + until + ". Trenger du mer tid, er det bare å si fra." + (wait ? " Fristen vår for å svare deg begynner når søknaden er fullstendig." : ""), rules: wait ? ["choice2", "right"] : ["choice2"] });
    parts.push({ head: "Spør oss gjerne", text: "Er du usikker på hva vi mener, ta kontakt med byggesaksavdelingen. Vi hjelper deg med å få søknaden riktig.", rules: [] });
    return { title: v.gap === "plan" ? "Tegningene av " + t + " må endres, eller du må søke om dispensasjon" : "Vi trenger noe mer fra deg om " + t, parts };
  }

  const L = "https://lovdata.no/lov/";
  const PBL = "https://lovdata.no/lov/2008-06-27-71/§", SAK = "https://lovdata.no/forskrift/2010-03-26-488/§", TEK = "https://lovdata.no/forskrift/2017-06-19-840/§", FVL = "https://lovdata.no/lov/1967-02-10/§";

  const SERVICE = P.add({
    slug: "byggesak",
    /* what a letter to the citizen calls the thing a person must judge; a step not named here is never told */
    asks: {"disp": "hvorfor du trenger dispensasjon", "look": "hvordan bygget vil se ut på stedet", "distance": "avstanden til naboen", "map": "stedet der du vil bygge"}, moreNote: { text: "Kommunen har fortsatt en frist for å svare deg. Du kan spørre oss hva den er nå.", rules: [] },
    title: "Byggesak: garasje eller tilbygg", level: "Kommune", body: "kommunen",
    lead: "En huseier vil bygge garasje eller et lite tilbygg på en tomt med hus. Prototypen viser om det trengs søknad, om bygget følger planen, om naboen er varslet, og når et menneske må avgjøre.",
    auto: { allowed: false, rules: ["gdpr", "looks"],
      text: "Nei, ikke slik loven er i dag. En byggetillatelse er et vedtak om en person. Personvernforordningen sier at et program ikke kan ta slike avgjørelser helt alene uten at en lov åpner for det, eller at personen uttrykkelig har sagt ja. Vi har ikke funnet en slik regel i plan- og bygningsloven eller byggesaksforskriften. Loven sier også at kommunen skal bruke skjønn på hvordan bygget ser ut. Ny forvaltningslov (20. juni 2025 nr. 81) § 11 lar regjeringen åpne for automatiske avgjørelser i forskrift, men loven gjelder ikke ennå. For å gå hele veien trengs den loven i kraft og en egen forskrift for enkle byggesaker, eller en regel i plan- og bygningsloven. Programmet kan likevel gjøre hele forarbeidet, og det kan gi råd om at noen ikke trenger å søke." },

    rules: {
      free: { kind: "forskrift", title: "Små bygg uten søknad", says: "En garasje på høyst 50 m² og et tilbygg på høyst 15 m² kan bygges uten søknad når målene holder og planen følges. Eieren melder fra når bygget er ferdig.",
        quote: "Frittliggende bygning på bebygd eiendom som ikke skal brukes til beboelse, og som verken har et samlet bruksareal (BRA) eller bebygd areal (BYA) på over 50 m2. Mønehøyden skal ikke være over 4,0 m og gesimshøyde ikke over 3,0 m. […] Tiltaket skal plasseres minst 1,0 m fra nabogrense og annen bygning på eiendommen. […] Tilbygg som verken har et samlet bruksareal (BRA) eller bebygd areal (BYA) på over 15 m2. […] skal tiltakshaver melde fra til kommunen om tiltaket og plasseringen senest innen fire uker etter at det er ferdigstilt",
        ref: "byggesaksforskriften § 4-1", url: SAK + "4-1" },
      self: { kind: "forskrift", title: "Dette kan eieren søke om selv", says: "Eieren kan søke uten foretak om ett tilbygg på høyst 50 m² eller en garasje på høyst 70 m² i én etasje. Begge kan ha kjeller.",
        quote: "et enkelt tilbygg hvor verken samlet bruksareal (BRA) eller bebygd areal (BYA) er over 50 m2. […] En enkelt frittliggende bygning som ikke skal brukes til beboelse, og hvor verken samlet bruksareal (BRA) eller bebygd areal (BYA) er over 70 m2. Bygningen kan oppføres i inntil én etasje og kan i tillegg være underbygget med kjeller.",
        ref: "byggesaksforskriften § 3-1", url: SAK + "3-1" },
      firm: { kind: "lov", title: "Større bygg trenger foretak", says: "Er bygget større eller mer sammensatt, må foretak med ansvar stå for søknad, tegning og bygging. Loven har unntak. Kommunen kan for eksempel godkjenne en selvbygger av egen bolig.",
        quote: "Søknad, prosjektering og utførelse av tiltak som nevnt i § 20-1, skal forestås av foretak med ansvarsrett etter kapittel 23, med mindre unntak følger av §§ 20-4 til 20-8.", ref: "plan- og bygningsloven § 20-3", url: PBL + "20-3" },
      plan: { kind: "lov", title: "Planen gjelder alltid", says: "Alt som bygges, må følge loven og kommunens planer. Det gjelder også det som ikke trenger søknad.",
        quote: "kan bare skje dersom de ikke er i strid med lovens bestemmelser med tilhørende forskrifter, kommuneplanens arealdel og reguleringsplan […] Dette gjelder også hvis tiltaket er unntatt fra søknadsplikt etter §§ 20-5 og 20-6.", ref: "plan- og bygningsloven § 1-6", url: PBL + "1-6" },
      enough: { kind: "lov", title: "Søknaden må ha det som trengs", says: "Søkeren må gi opplysningene kommunen trenger for å kunne si ja.",
        quote: "Søknaden skal gi de opplysninger som er nødvendige for at kommunen skal kunne gi tillatelse til tiltaket. Det skal framgå av søknaden om det søkes om dispensasjon, jf. kapittel 19.", ref: "plan- og bygningsloven § 21-2", url: PBL + "21-2" },
      pct: { kind: "forskrift", title: "Hvor mye av tomta som er bebygd", says: "Tallet i planen er bebygd areal delt på hele tomta.",
        quote: "Prosent bebygd areal angir forholdet mellom bebygd areal etter § 5-2 og tomtearealet.", ref: "byggteknisk forskrift § 5-3", url: TEK + "5-3" },
      height: { kind: "forskrift", title: "Slik måles høyden", says: "Mønet måles fra snittet av bakken rundt bygget. For avstanden til naboen teller snittet av gesimsen mot grensen.",
        quote: "Mønehøyden måles i forhold til ferdig planert terrengs gjennomsnittsnivå rundt bygningen. […] er gjennomsnittlig gesimshøyde for fasaden mot tilliggende nabogrense.", ref: "byggteknisk forskrift § 6-2", url: TEK + "6-2" },
      distance: { kind: "lov", title: "Avstand til naboen", says: "Bygget skal stå minst fire meter fra grensen, og minst halve høyden sin, hvis planen ikke sier noe annet. Kommunen kan godta mindre når naboen har sagt ja skriftlig, eller når det er en liten garasje.",
        quote: "skal byggverk ha en avstand fra nabogrense som angitt i forskrift eller som minst svarer til byggverkets halve høyde og ikke under 4 meter. […] Kommunen kan godkjenne at byggverk plasseres nærmere nabogrense enn nevnt i andre ledd eller i nabogrense: når eier (fester) av naboeiendommen har gitt skriftlig samtykke eller ved oppføring av frittliggende garasje, uthus og lignende mindre tiltak", ref: "plan- og bygningsloven § 29-4", url: PBL + "29-4" },
      near: { kind: "forskrift", title: "Hva som er en liten garasje", says: "Bare garasjer og uthus på høyst 50 m² kan godkjennes nærmere grensen uten at naboen har sagt ja.",
        quote: "Mindre tiltak etter plan- og bygningsloven § 29-4 tredje ledd bokstav b er bygninger som verken har samlet bruksareal eller bebygd areal over 50 m2", ref: "byggteknisk forskrift § 6-4", url: TEK + "6-4" },
      notice: { kind: "lov", title: "Naboen skal få varsel", says: "Søkeren varsler naboer og gjenboere før søknaden sendes. De skal ha minst to uker til å svare. Har de skrevet at de ikke har merknader, trengs det ikke varsel. Det gjelder også når bygget i liten grad berører naboene, og i noen tilfeller når en ny og detaljert plan alt er varslet. De to siste unntakene er ikke med i prototypen.",
        quote: "Før søknad sendes inn, skal naboer og gjenboere varsles av søker hvis ikke disse skriftlig har meddelt at de ikke har merknader til søknaden. I varselet skal det gis melding om at mulige merknader må være kommet til søker innen en frist på minst 2 uker etter at varselet er sendt og grunnlagsmaterialet for søknaden er gjort tilgjengelig", ref: "plan- og bygningsloven § 21-3", url: PBL + "21-3" },
      renew: { kind: "forskrift", title: "Nytt varsel etter ett år", says: "Går det mer enn ett år fra varselet til søknaden, må naboene varsles på nytt.",
        quote: "Dersom søknad sendes kommunen senere enn ett år etter utsending av nabovarsel, og det ikke er gitt varsel etter plan- og bygningsloven § 12-10 tredje ledd, skal det sendes nytt nabovarsel til alle naboer og gjenboere.", ref: "byggesaksforskriften § 5-2", url: SAK + "5-2" },
      three: { kind: "lov", title: "Svar innen tre uker", says: "Søker eieren selv, og følger bygget alle regler, har kommunen tre uker. Svarer den ikke, regnes tillatelsen som gitt. Merknader fra naboen endrer ikke fristen.",
        quote: "Søknad om tillatelse til tiltak som omfattes av § 20-4 der tiltaket er i samsvar med bestemmelser gitt i eller i medhold av denne lov, og ytterligere tillatelse, samtykke eller uttalelse fra annen myndighet ikke er nødvendig, skal avgjøres av kommunen innen 3 uker. Dersom kommunen ikke har avgjort søknaden innen fristens utløp, regnes tillatelse som gitt.", ref: "plan- og bygningsloven § 21-7 tredje ledd", url: PBL + "21-7" },
      twelve: { kind: "lov", title: "Ellers tolv uker", says: "Trengs det dispensasjon eller svar fra en annen myndighet, har kommunen tolv uker. Den samme fristen gjelder når det bare søkes om dispensasjon (byggesaksforskriften § 7-4).",
        quote: "skal avgjøres av kommunene innen tolv uker etter at fullstendig søknad foreligger, med mindre annet følger av andre eller tredje ledd. […] som krever dispensasjon fra plan eller planbestemmelser, skal avgjøres av kommunen innen 12 uker. Fristen løper ikke i den tiden søknaden ligger til uttalelse hos regionale og statlige myndigheter", ref: "plan- og bygningsloven § 21-7 første og fjerde ledd", url: PBL + "21-7" },
      back: { kind: "forskrift", title: "Gebyret tilbake når det går for sent", says: "Bryter kommunen fristen på tolv uker, får søkeren tilbake en fjerdedel av gebyret for hver uke som er begynt.",
        quote: "skal kommunen tilbakebetale tiltakshaver 25 % av det totale gebyret for hver påbegynt uke tidsfristen overskrides.", ref: "byggesaksforskriften § 7-6", url: SAK + "7-6" },
      workday: { kind: "forskrift", title: "Frist som ender på en fridag", says: "Ender kommunens frist på en lørdag, søndag eller helligdag, flyttes den til neste virkedag.",
        quote: "Dersom saksbehandlingsfristen løper ut på en lørdag, helligdag eller dag som etter lovgivningen er likestilt med helligdag, forlenges fristen til nærmeste virkedag.", ref: "forvaltningslovforskriften § 41", url: "https://lovdata.no/forskrift/2006-12-15-1456/§41" },
      disp: { kind: "lov", title: "Dispensasjon", says: "Kommunen kan gjøre unntak fra en regel. Hensynet bak regelen må ikke bli vesentlig satt til side, og fordelene må være klart større enn ulempene.",
        quote: "Dispensasjon kan ikke gis dersom hensynene bak bestemmelsen det dispenseres fra, hensynene i lovens formålsbestemmelse eller nasjonale eller regionale interesser, blir vesentlig tilsidesatt. Fordelene ved å gi dispensasjon skal være klart større enn ulempene.", ref: "plan- og bygningsloven § 19-2", url: PBL + "19-2" },
      hear: { kind: "lov", title: "Hvem som skal høres først", says: "Den som vil ha dispensasjon, må søke og si hvorfor. Naboene varsles. Det trengs ikke et eget varsel når det søkes om dispensasjon samtidig med byggesøknaden, eller når det klart ikke berører naboen. Fylkeskommunen og staten skal få uttale seg før kommunen gir dispensasjon fra en plan, når saken berører deres område direkte.",
        quote: "Dispensasjon krever grunngitt søknad. Før vedtak treffes, skal naboer varsles på den måten som nevnt i § 21-3. […] Regionale og statlige myndigheter hvis saksområde blir direkte berørt, skal få mulighet til å uttale seg før det gis dispensasjon fra planer, plankrav og forbudet i § 1-8.", ref: "plan- og bygningsloven § 19-1", url: PBL + "19-1" },
      looks: { kind: "lov", title: "Hvordan bygget ser ut", says: "Kommunen vurderer om bygget er godt utformet, både i seg selv og der det skal stå.",
        quote: "Ethvert tiltak etter kapittel 20 skal prosjekteres og utføres slik at det etter kommunens skjønn innehar gode visuelle kvaliteter både i seg selv og i forhold til dets funksjon og dets bygde og naturlige omgivelser og plassering.", ref: "plan- og bygningsloven § 29-2", url: PBL + "29-2" },
      right: { kind: "lov", title: "Ja når reglene er fulgt", says: "Kommunen skal si ja når bygget ikke bryter noen regel. Søkeren og naboer med merknader får brev med en gang.",
        quote: "Når søknaden er fullstendig, skal kommunen snarest mulig og senest innen den frist som framgår av § 21-7, gi tillatelse dersom tiltaket ikke er i strid med bestemmelser gitt i eller i medhold av denne loven. […] Kommunen skal straks gi skriftlig underretning om vedtaket til søker og til de som har merknader.", ref: "plan- og bygningsloven § 21-4", url: PBL + "21-4" },
      lapse: { kind: "lov", title: "Start innen tre år", says: "Tillatelsen og dispensasjonen faller bort når arbeidet ikke er startet innen tre år, eller når det stanser i mer enn to år.",
        quote: "Er tiltaket ikke satt i gang senest 3 år etter at tillatelse er gitt, faller tillatelsen bort. […] Disse bestemmelser gjelder tilsvarende for dispensasjon. Fristene kan ikke forlenges.", ref: "plan- og bygningsloven § 21-9", url: PBL + "21-9" },
      complain: { kind: "lov", title: "Tre uker til å klage", says: "Fristen for å klage er tre uker fra brevet kom fram.",
        quote: "Fristen for å klage er 3 uker fra det tidspunkt underretning om vedtaket er kommet frem til vedkommende part.", ref: "forvaltningsloven § 29", url: FVL + "29" },
      letter: { kind: "lov", title: "Hva brevet skal si", says: "Brevet skal si hvordan man klager, og at man kan se dokumentene i saken.",
        quote: "I underretningen skal videre gis opplysning om klageadgang, klagefrist, klageinstans og den nærmere fremgangsmåte ved klage, samt om retten etter § 18, jfr § 19 til å se sakens dokumenter.", ref: "forvaltningsloven § 27", url: FVL + "27" },
      body: { kind: "forskrift", title: "Statsforvalteren avgjør klagen", says: "Departementet har gitt statsforvalteren oppgaven med å avgjøre klager i byggesaker.",
        quote: "Departementets myndighet som klageinstans for kommunale vedtak etter plan- og bygningsloven § 1-9 femte ledd delegeres til statsforvalteren i det fylket kommunen tilhører.", ref: "vedtak 1. juni 2026 nr. 976, del I", url: "https://lovdata.no/forskrift/2026-06-01-976" },
      gdpr: { kind: "lov", title: "Vern mot at et program avgjør alene", says: "Et program kan ikke alene ta en avgjørelse med rettsvirkning for en person, hvis ikke en lov åpner for det og verner personens rettigheter. Det finnes også unntak når personen uttrykkelig har sagt ja, og når avgjørelsen trengs for en avtale.",
        quote: "Den registrerte skal ha rett til ikke å være gjenstand for en avgjørelse som utelukkende er basert på automatisert behandling, herunder profilering, som har rettsvirkning for eller på tilsvarende måte i betydelig grad påvirker vedkommende.", ref: "personvernforordningen artikkel 22, jf. personopplysningsloven § 1", url: "https://lovdata.no/lov/2018-06-15-38/gdpr/a22" },
      choice1: { kind: "valg", title: "Når systemet kan si at utseendet er greit", says: "Vårt valg i prototypen: Systemet går videre uten å spørre når bygget følger planen, står langt nok fra naboen og ingen har merknader. Ellers vurderer et menneske utseendet. Loven sier ikke hvor denne grensen går. En kommune må selv bestemme det først." },
      choice2: { kind: "valg", title: "Fire uker til å svare", says: "Vårt valg i prototypen: Søkeren får fire uker til å sende det som mangler. Loven setter ingen fast frist for dette i dag." },
    },

    fields: [
      { id: "kind", label: "Hva skal bygges?", type: "valg", from: "Søknaden", options: [["garage", "Garasje: én etasje, ingen kjeller"], ["garageB", "Garasje med kjeller, over ledninger i grunnen eller under 1 meter fra et annet bygg på tomta"], ["garageC", "Garasje med flere etasjer eller rom å bo i"], ["extension", "Tilbygg: høyst to etasjer, på egen grunnmur eller søyler"], ["extensionB", "Tilbygg med kjeller"], ["extensionC", "Utbygg som henger på huset, eller påbygg på taket"]] },
      { id: "area", label: "Størrelse (det største av bebygd areal og bruksareal)", type: "tall", unit: "m²", from: "Tegningene", min: 0, max: 500 },
      { id: "ridge", label: "Høyde til mønet", type: "tall", unit: "m", from: "Tegningene", min: 0, max: 20 },
      { id: "eaves", label: "Høyde til gesimsen mot naboen", type: "tall", unit: "m", from: "Tegningene", min: 0, max: 20 },
      { id: "border", label: "Korteste avstand til naboens grense", type: "tall", unit: "m", from: "Situasjonsplanen og eiendomskartet", min: 0, max: 200 },
      { id: "plot", label: "Tomtas størrelse", type: "tall", unit: "m²", from: "Matrikkelen", min: 0, max: 20000 },
      { id: "built", label: "Bebygd areal i dag, med parkering", type: "tall", unit: "m²", from: "Matrikkelen og søknaden", min: 0, max: 5000 },
      { id: "planPct", label: "Så mye av tomta kan være bebygd", type: "tall", unit: "prosent", from: "Kommunens planregister", min: 0, max: 100 },
      { id: "planRidge", label: "Så høyt kan mønet være", type: "tall", unit: "m", from: "Kommunens planregister", min: 0, max: 20 },
      { id: "map", label: "Hva viser kartet der bygget skal stå?", type: "valg", from: "Plankartet og kart over farer og vern", options: [["clear", "Innenfor byggegrensen, og ingen særlige hensyn"], ["line", "Over byggegrensen i planen"], ["other", "Fare for flom eller skred, nær sjøen, vern eller lignende"], ["unclear", "Planen er gammel eller uklar"]] },
      { id: "neighbour", label: "Hva har naboene svart?", type: "valg", from: "Nabovarselet og svarene", options: [["none", "Ingen merknader"], ["yes", "Alle har skrevet at de godtar bygget og avstanden"], ["light", "Merknader om lys og utsikt"], ["look", "Merknader om utseende og størrelse"]] },
      { id: "notice", label: "Dato for nabovarsel", type: "dato", from: "Kvitteringen for nabovarselet" },
      { id: "applied", label: "Dato for søknaden", type: "dato", from: "Kommunens postliste" },
      { id: "wants", label: "Hvis bygget bryter med en regel", type: "valg", from: "Søknaden og svar på brev", options: [["not", "Har ikke søkt om dispensasjon"], ["site", "Har søkt om dispensasjon: Bygget får ikke plass et annet sted"], ["wish", "Har søkt om dispensasjon: Ønsker denne løsningen"], ["final", "Har fått beskjed om bruddet og vil ha svar på tegningene slik de er"]] },
    ],

    steps: [
      { id: "complete", title: "Er alle opplysninger med?", rules: ["enough"], fixed: true, goOn: true,   // overruled to no: the next step asks for more, it never refuses
        run: (c) => {
          const f = c.f, needs = [], ours = [];
          const want = [["area", "størrelsen på bygget"], ["ridge", "høyden til mønet"], ["eaves", "høyden til gesimsen"], ["border", "avstanden til naboens grense"], ["plot", "størrelsen på tomta"], ["built", "hvor mye av tomta som er bebygd i dag"], ["planPct", "hvor mye av tomta planen lar deg bebygge"], ["planRidge", "hvor høyt planen lar deg bygge"]];
          const zero = ["border", "built", "planPct"];   // 0 is a possible answer for these
          want.forEach(([k, t]) => { if (!has(f[k]) || f[k] < 0 || (f[k] === 0 && !zero.includes(k))) (["plot", "planPct", "planRidge"].includes(k) ? ours : needs).push(t); });
          if (!isDate(f.applied)) needs.push("datoen for søknaden"); else if (f.applied > P.TODAY) needs.push("riktig dato for søknaden, for den som står, er ikke kommet ennå");
          if (!needs.length && !ours.length && f.eaves > f.ridge) needs.push("nye mål på høyden, for gesimsen kan ikke være høyere enn mønet");
          if (!needs.length && !ours.length && f.built > f.plot) needs.push("riktig areal, for det kan ikke være bebygd mer enn hele tomta");
          if (needs.length || ours.length) return { result: "missing", text: "Dette mangler eller stemmer ikke: " + list(needs.concat(ours)) + "." + (ours.length ? " Tall om tomta og planen skal kommunen finne selv." : ""), set: { gap: "facts", needs, ours } };
          return { result: "yes", text: "Målene, tallene fra planen og datoen er på plass." };
        } },
      { id: "size", title: "Trengs det søknad, og kan eieren søke selv?", rules: ["free", "self"], fixed: true,
        run: (c) => {
          if (c.r.complete === "no") return { result: "missing", rules: ["enough"], text: "Saksbehandleren har funnet at noe mangler eller er feil. Da må søkeren få rette det først.", set: { gap: "facts", needs: ["riktige og fullstendige opplysninger om bygget og tomta"], ours: [] } };
          const f = c.f, g = garage(f), max = g ? SELF.garage : SELF.extension, lim = g ? FREE.garage : FREE.extension;
          if (free(f)) return { result: "info", rules: ["free"], text: "Bygget er lite nok til å slippe søknad, hvis det også følger planen.", set: { free: true },
            calc: g ? [num(f.area) + " m² er ikke over 50 m²", "Møne " + num(f.ridge) + " m er ikke over 4 m, gesims " + num(f.eaves) + " m er ikke over 3 m", num(f.border) + " m til grensen er minst 1 m"] : [num(f.area) + " m² er ikke over 15 m²"] };
          if (/C$/.test(f.kind) || f.area > max) return { result: "missing", rules: ["self", "firm"], text: (/C$/.test(f.kind) ? "Denne typen bygg" : num(f.area) + " m² er mer enn " + max + " m². Et så stort bygg") + " må et foretak søke om.", set: { gap: "firm", free: false } };
          const why = [];
          if (/B$/.test(f.kind)) why.push(g ? "garasjen har kjeller, står over ledninger eller er for nær et annet bygg" : "tilbygget har kjeller");
          if (f.area > lim) why.push(num(f.area) + " m² er mer enn " + lim + " m²");
          if (g && f.ridge > FREE.ridge) why.push("mønet er over 4 meter");
          if (g && f.eaves > FREE.eaves) why.push("gesimsen er over 3 meter");
          if (g && f.border < FREE.border) why.push("det er under 1 meter til grensen");
          return { result: "info", text: "Eieren må søke, men kan gjøre det selv. Grunnen er at " + list(why) + ".", calc: [num(f.area) + " m² er ikke over " + max + " m²"], set: { free: false } };
        } },
      { id: "use", title: "Er det plass til bygget på tomta etter planen?", rules: ["plan", "pct"], fixed: true, goOn: true,
        run: (c) => {
          const f = c.f, ok = fits(f);
          return { result: ok ? "yes" : "no", text: ok ? "Bygget er innenfor det planen tillater." : "Bygget gjør at mer av tomta blir bebygd enn planen tillater. Det er plass til høyst " + room(f) + " m² til.",
            calc: ["(" + num(f.built) + " + " + num(f.area) + ") m² av " + num(f.plot) + " m² = " + pct(f) + " prosent", "Planen tillater " + num(f.planPct) + " prosent"], set: { room: room(f) } };
        } },
      { id: "height", title: "Er bygget lavt nok etter planen?", rules: ["plan", "height"], fixed: true, goOn: true,
        run: (c) => { const f = c.f, ok = f.ridge <= f.planRidge; return { result: ok ? "yes" : "no", text: "Mønet er " + num(f.ridge) + " meter. Planen tillater " + num(f.planRidge) + " meter." }; } },
      { id: "distance", title: "Står bygget langt nok fra naboen?", rules: ["distance", "height"], goOn: true,
        run: (c) => {
          const f = c.f, need = needed(f), calc = ["Halve høyden er " + num(f.eaves / 2) + " m. Kravet er det største av dette og 4 m: " + num(need) + " m"];
          if (f.border >= need) return { result: "yes", text: "Det er " + num(f.border) + " meter til grensen. Kravet er " + num(need) + " meter.", calc };
          if (garage(f) && c.v.free) return { result: "yes", rules: ["free"], text: "Garasjen er så liten at den kan stå ned til 1 meter fra grensen. Her er det " + num(f.border) + " meter." };
          const agreed = f.neighbour === "yes", little = garage(f) && f.area <= NEAR;
          if (!agreed && !little) return { result: "no", rules: garage(f) ? ["distance", "near"] : ["distance"], text: "Det er " + num(f.border) + " meter til grensen. Kravet er " + num(need) + " meter. Naboen har ikke sagt ja skriftlig" + (garage(f) ? ", og garasjen er over 50 m²" : "") + ".", calc };
          const small = !!c.v.free;   // only an extension of 15 m2 or less gets here with free set
          const pro = [], con = [{ text: "Bygget står " + num(need - f.border) + " meter nærmere enn hovedregelen. Det kan gi mindre lys og luft, og en brann kan lettere spre seg.", rules: ["distance"] }];
          if (agreed) pro.push({ text: "Naboen har skrevet at avstanden er i orden.", rules: ["distance"] });
          if (little) pro.push({ text: "Garasjen er på " + num(f.area) + " m². Den er liten nok til at kommunen kan godta en kortere avstand.", rules: ["near"] });
          if (f.border < 1) con.push({ text: "Med " + num(f.border) + " meter til grensen er det vanskelig å vedlikeholde veggen fra egen tomt.", rules: ["distance"] });
          if (remarks(f)) con.push({ text: "Naboen har merknader " + remarkText(f) + ".", rules: ["notice"] });
          return { result: "ask", rules: ["distance", "near"], text: "Avstanden er kortere enn hovedregelen, men kommunen kan godta den." + (small ? " Fordi kommunen må godkjenne avstanden, regner prototypen med at tilbygget likevel må ha en søknad." : ""), calc,
            question: { text: "Kan kommunen godkjenne at bygget står " + num(f.border) + " meter fra grensen?", for: pro, against: con, options: [
              { value: "yes", label: "Godkjenn avstanden", result: "yes", text: "Avstanden på " + num(f.border) + " meter er godkjent.", set: { closer: true, free: false }, reasons: [agreed ? "Naboen har sagt ja, og bygget gir liten ulempe" : "Bygget gir liten ulempe for naboen", "Bygget er lite og lavt mot naboen", "Det er god plass til bygget på naboens side"] },
              { value: "no", label: "Godkjenn ikke avstanden", result: "no", text: "Avstanden på " + num(f.border) + " meter er ikke godkjent.", reasons: ["Bygget tar for mye lys fra naboen", "Brann kan lett spre seg til naboens bygg", "Bygget kan stå et bedre sted på tomta"] }] } };
        } },
      { id: "map", title: "Er stedet greit etter kartene?", rules: ["plan"], goOn: true,
        run: (c) => {
          const f = c.f;
          if (f.map === "clear") return { result: "yes", text: "Bygget står innenfor byggegrensen. Kartene viser ingen særlige hensyn." };
          if (f.map === "line") return { result: "no", text: "Bygget går over byggegrensen i planen." };
          const old = f.map === "unclear";
          return { result: "ask", text: old ? "Planen er gammel eller uklar. Systemet gjetter ikke på hva den betyr." : "Kartene viser noe som må undersøkes før noen kan bygge her.",
            question: { text: old ? "Tillater planen at bygget står her?" : "Kan bygget stå her når saken er undersøkt?",
              for: [{ text: "Bygget er på " + num(f.area) + " m², og tomta har allerede hus.", rules: ["plan"] }],
              against: [{ text: old ? "Planen sier ikke klart ja. Et galt svar kan gi et ulovlig bygg." : "Det er meldt fare, vern eller nærhet til sjøen på stedet. Det må avklares med dem som har ansvar for det.", rules: ["plan"] }],
              options: [
                { value: "yes", label: "Ja, bygget kan stå her", result: "yes", text: "Stedet er godtatt.", set: { placed: true, other: !old }, reasons: old ? ["Planen må forstås slik at bygget er tillatt", "Kommunen har godtatt lignende bygg i samme område", "Gamle dokumenter om planen gir svar"] : ["Stedet er undersøkt og er trygt nok", "Myndigheten med ansvar har sagt ja", "Bygget berører ikke det som skal vernes"] },
                { value: "no", label: "Nei, ikke uten dispensasjon", result: "no", text: "Bygget kan ikke stå her uten dispensasjon.", reasons: old ? ["Planen må forstås slik at bygget ikke er tillatt", "Bygget står utenfor det planen åpner for"] : ["Stedet er ikke trygt nok", "Bygget skader det som skal vernes", "Bygget står for nær sjøen"] }] } };
        } },
      { id: "notice", title: "Er naboen varslet riktig?", rules: ["notice", "renew"], fixed: true, goOn: true, skipText: "Bygget trenger verken søknad eller dispensasjon. Da er det ikke krav om nabovarsel.",
        when: (c) => !c.v.free || breaches(c).length > 0,
        run: (c) => {
          const f = c.f;
          if (f.neighbour === "yes") return { result: "yes", rules: ["notice"], text: "Alle naboene har skrevet at de ikke har noe imot bygget. Da trengs det ikke varsel." };
          if (!isDate(f.notice) || f.notice > P.TODAY) return { result: "missing", rules: ["notice"], text: "Det er ikke lagt ved kvittering for nabovarsel.", set: { gap: "notice", why: "Det mangler dokumentasjon på at naboene er varslet.", todo: "Send nabovarsel til naboer og gjenboere, med tegninger og kart. Gi dem minst to uker til å svare. Send oss så kvitteringen og svarene. Har du allerede varslet, trenger vi bare kvitteringen og svarene." } };
          const last = P.addDays(f.notice, NOTICE_DAYS), days = P.daysBetween(f.notice, f.applied);
          if (days < NOTICE_DAYS) return { result: "missing", rules: ["notice"], text: "Varselet ble sendt " + P.day(f.notice) + (days < 0 ? ", etter søknaden." : ", bare " + days + (days === 1 ? " dag" : " dager") + " før søknaden.") + " Naboene skal ha minst to uker.",
            set: { gap: "notice", last, why: "Naboene fikk varsel " + P.day(f.notice) + ", og søknaden kom " + P.day(f.applied) + ". Naboene har rett til minst to uker på å svare.", todo: "Naboene kan svare til og med " + P.day(last) + ". " + (last >= P.TODAY ? "Vent til den dagen er over. " : "") + "Send oss så svarene som har kommet, og skriv hva du har gjort med dem. Kom det ingen, skriver du bare det. Du trenger ikke å sende nytt varsel hvis bygget er det samme." } };
          if (f.applied > oneYearAfter(f.notice)) return { result: "missing", rules: ["renew"], text: "Varselet er fra " + P.day(f.notice) + ". Det er mer enn ett år før søknaden.", set: { gap: "notice", why: "Varselet til naboene er fra " + P.day(f.notice) + ". Det er mer enn ett år før søknaden, og da må naboene varsles på nytt.", todo: "Send nytt varsel til naboer og gjenboere, og gi dem minst to uker til å svare. Send oss så kvitteringen og svarene." } };
          return { result: "yes", text: "Varselet ble sendt " + P.day(f.notice) + ", " + days + " dager før søknaden." + (remarks(f) ? " Naboen har merknader " + remarkText(f) + "." : "") };
        } },
      { id: "time", title: "Hvor lang frist har kommunen?", rules: ["three", "twelve", "workday", "back"], fixed: true, skipText: "Det trengs ingen søknad, og da løper det ingen frist.",
        when: (c) => !c.v.free || breaches(c).length > 0,
        run: (c) => {
          if (c.r.notice === "no") return { result: "missing", rules: ["notice"], text: "Saksbehandleren har funnet at naboene ikke er varslet riktig. Fristen regnes ut når varselet er i orden.", set: { gap: "notice", why: "Naboene er ikke varslet riktig.", todo: "Send nytt varsel til naboer og gjenboere, med tegninger og kart. Gi dem minst to uker til å svare. Send oss så kvitteringen og svarene." } };
          const f = c.f, b = breaches(c), weeks = b.length || c.v.other ? 12 : 3;
          const deadline = workday(P.addDays(f.applied, weeks * 7)), over = P.daysBetween(deadline, P.TODAY), late = over > 0;
          const back = late && weeks === 12 ? Math.min(100, 25 * Math.ceil(over / 7)) : 0, deemed = late && weeks === 3;
          const why = weeks === 3 ? "Bygget følger reglene, og eieren søker selv. Da er fristen tre uker." + (remarks(f) ? " Merknadene fra naboen endrer ikke det." : "") : b.length ? "Bygget bryter med en regel. Da er fristen tolv uker. Er saken til uttalelse hos fylkeskommunen eller staten, legges de dagene til." : "En annen myndighet må svare. Da er fristen tolv uker.";
          const end = deemed ? " Fristen er ute, og tillatelsen regnes som gitt." : back ? " Fristen er ute. Søkeren får tilbake " + back + " prosent av gebyret." : "";
          return { result: "info", rules: weeks === 3 ? ["three", "workday"] : ["twelve", "workday", "back"], text: why + end, calc: [P.day(f.applied) + " og " + weeks + " uker gir svar senest " + P.day(deadline)].concat(back ? [over + " dager for sent er " + Math.ceil(over / 7) + (over <= 7 ? " påbegynt uke" : " påbegynte uker")] : []), set: { weeks, deadline, back, deemed } };
        } },
      { id: "disp", title: "Skal det gis dispensasjon?", rules: ["disp", "hear"], fixed: true,   // fixed only touches the plain "no" without an application; a judgement is answered, not overruled
        skipText: "Bygget bryter ingen regel. Da trengs det ikke dispensasjon.",
        when: (c) => breaches(c).length > 0,
        run: (c) => {
          const f = c.f, b = breaches(c), what = list(b.map((k) => label(c, k)));
          if (f.wants === "final") return { result: "no", rules: ["plan", "disp"], text: "Problemet er at " + what + ". Søkeren har ikke søkt om dispensasjon og vil ha svar på tegningene slik de er." };
          if (f.wants !== "site" && f.wants !== "wish") return { result: "missing", rules: ["plan", "disp", "enough"], text: "Problemet er at " + what + ". Det er ikke søkt om dispensasjon. Søkeren får si hva som skal skje.", set: { gap: "plan" } };
          const pro = [], con = [], kept = Object.keys(CHECKS).filter((k) => c.r[k] === "yes");
          const name = { use: "bebygd areal", height: "høyde", distance: "avstand til naboen", map: "plassering" };
          if (f.wants === "site") pro.push({ text: "Søkeren skriver at bygget ikke får plass et annet sted på tomta.", rules: ["disp"] });
          else con.push({ text: "Søkeren viser til egne ønsker, og ikke til at noe på tomta gjør det nødvendig.", rules: ["disp"] });
          if (kept.length) pro.push({ text: "Bygget følger de andre kravene vi har sjekket: " + list(kept.map((k) => name[k])) + ".", rules: ["plan"] });
          if (!remarks(f)) pro.push({ text: f.neighbour === "yes" ? "Naboene har skrevet at de godtar bygget." : "Ingen naboer har merknader.", rules: ["notice"] });
          else con.push({ text: "Naboen har merknader " + remarkText(f) + ".", rules: ["notice"] });
          if (b.includes("use")) con.push({ text: pct(f) + " prosent av tomta blir bebygd, mot " + num(f.planPct) + " i planen. Grensen skal sikre plass ute og hindre at området bygges for tett.", rules: ["pct", "disp"] });
          if (b.includes("height")) con.push({ text: "Mønet er " + num(f.ridge) + " meter, mot " + num(f.planRidge) + " i planen. Høyden kan ta lys og utsikt.", rules: ["plan", "disp"] });
          if (b.includes("distance")) con.push({ text: "Det er " + num(f.border) + " meter til grensen, mot kravet på " + num(needed(f)) + ". Avstanden skal gi lys og luft og hindre at brann sprer seg.", rules: ["distance", "disp"] });
          if (b.includes("map")) con.push({ text: f.map === "line" ? "Byggegrensen skal holde plass fri, ofte for sikt og trygghet langs veien." : "Bygget står der planen ikke åpner for det.", rules: ["disp", "plan"] });
          con.push({ text: "Sier kommunen ja her, kan andre i samme situasjon vente seg det samme.", rules: ["disp"] });
          if (!pro.length) pro.push({ text: "Tomta har allerede hus, og bygget er på " + num(f.area) + " m².", rules: ["disp"] });
          return { result: "ask", text: "Problemet er at " + what + ". Søkeren har søkt om dispensasjon. Det må et menneske vurdere. Gjelder saken noe fylkeskommunen eller staten har ansvar for, må de få uttale seg før kommunen kan si ja.",
            question: { text: "Kan regelen fravikes uten at hensynet bak den blir vesentlig satt til side, og er fordelene klart større enn ulempene?", for: pro, against: con, options: [
              { value: "yes", label: "Ja, gi dispensasjon", result: "yes", text: "Dispensasjon er gitt.", set: { disp: true }, reasons: ["Hensynet bak regelen er fortsatt ivaretatt, og tomta gir ingen andre gode løsninger", "Avviket er lite og har nesten ingen virkning for andre, og fordelen for søkeren er klart større", "Løsningen er bedre for omgivelsene enn et bygg som følger regelen"] },
              { value: "no", label: "Nei, ikke gi dispensasjon", result: "no", text: "Dispensasjon er ikke gitt.", reasons: ["Hensynet bak regelen blir vesentlig satt til side", "Fordelene er ikke klart større enn ulempene", "Bygget kan endres eller flyttes slik at det følger regelen", "Ulempen for naboen eller trafikken er for stor"] }] } };
        } },
      { id: "look", noReasons: ["Bygget passer dårlig sammen med husene rundt", "Bygget blir for dominerende på stedet", "Formen eller materialene skiller seg for mye ut"], title: "Passer bygget på stedet?", rules: ["looks", "choice1"], skipText: "Dette vurderes ikke her. Enten trenger bygget ingen byggetillatelse, eller så er fristen ute og tillatelsen regnes som gitt.",
        when: (c) => (!c.v.free && !c.v.deemed) || (c.r.disp === "yes" && c.f.wants === "final"),
        run: (c) => {
          const f = c.f, v = c.v;
          if (c.r.disp === "yes" && f.wants === "final") return { result: "missing", rules: ["hear"], text: "Saksbehandleren vil gi dispensasjon, men det er ikke søkt om det. Loven krever en søknad med begrunnelse. Søkeren må få sende den først.", set: { gap: "plan", unasked: true } };
          const over = !fits(f) || f.ridge > f.planRidge || f.border < needed(f) || f.map === "line";   // figures that only pass because a person overruled the system
          if (!remarks(f) && !breaches(c).length && !v.closer && !v.placed && !over) return { result: "yes", text: "Bygget følger planen, det er god avstand, og ingen har merknader. Da spør ikke systemet et menneske om utseendet." };
          const pro = [], con = [];
          if (c.r.height === "yes" && f.ridge <= f.planRidge) pro.push({ text: "Mønet er " + num(f.ridge) + " meter. Det er innenfor planens " + num(f.planRidge) + " meter.", rules: ["plan"] });
          if (c.r.use === "yes" && fits(f)) pro.push({ text: pct(f) + " prosent av tomta blir bebygd. Planen tillater " + num(f.planPct) + " prosent.", rules: ["pct"] });
          if (!pro.length) pro.push({ text: "Det er " + (garage(f) ? "en garasje" : "et tilbygg") + " på en tomt som allerede har hus.", rules: ["looks"] });
          if (remarks(f)) con.push({ text: "Naboen har merknader " + remarkText(f) + ".", rules: ["notice"] });
          if (breaches(c).length) con.push({ text: "Bygget avviker fra reglene på ett eller flere punkter: " + list(breaches(c).map((k) => label(c, k))) + ". Da kan det bli mer synlig enn planen har tenkt.", rules: ["looks"] });
          if (v.closer) con.push({ text: "Bygget står nærmere naboen enn hovedregelen.", rules: ["distance"] });
          if (over && !breaches(c).length && !v.closer) con.push({ text: "En saksbehandler har overstyrt systemet på et mål eller en plassering. Da bør noen også se på hvordan bygget virker på stedet.", rules: ["looks"] });
          if (!con.length) con.push({ text: "Stedet måtte undersøkes særskilt. Da bør noen også se på hvordan bygget virker der.", rules: ["looks"] });
          return { result: "ask", rules: ["looks"], text: "Saken er ikke helt vanlig. Da må et menneske se på tegningene og stedet.",
            question: { text: "Er bygget godt nok utformet, både i seg selv og der det skal stå?", for: pro, against: con, options: [
              { value: "yes", label: "Ja, det passer", result: "yes", text: "Utformingen er godkjent.", reasons: ["Form og materialer passer til huset og nabolaget", "Bygget er lavt og enkelt og tar liten oppmerksomhet", "Lignende bygg er vanlige i området"] },
              { value: "no", label: "Nei, det passer ikke", result: "no", text: "Utformingen er ikke godkjent.", reasons: ["Bygget blir for stort ved siden av huset", "Form og materialer skiller seg for mye fra omgivelsene", "Bygget skjemmer verdifulle hus eller et fint gateløp"] }] } };
        } },
    ],

    outcome: (c, run) => {
      const f = c.f, v = c.v, t = thing(f), lines = [];
      if (run.status === "ask") return { title: "Et menneske må vurdere saken", lines: v.deadline ? [{ label: "Svar senest", value: P.day(v.deadline), rules: [v.weeks === 3 ? "three" : "twelve"] }] : [] };
      if (run.status === "missing") return { title: v.gap === "plan" ? "Søkeren må velge vei videre" : v.gap === "firm" ? "Et foretak må søke" : "Noe mangler i søknaden", lines: [{ label: "Svarfrist for søkeren", value: P.day(P.addDays(P.TODAY, REPLY_DAYS)), rules: ["choice2"] }] };
      if (run.status === "refused") {
        fixes(c).forEach((x, i) => lines.push({ label: x.text.startsWith("Eller") ? "Et annet valg" : "Endring " + (i + 1), value: upper(x.text.replace(/^Eller /, "")), rules: x.rules }));
        if (v.back) lines.push({ label: "Gebyr tilbake", value: v.back + " prosent", rules: ["back"] });
        return { title: "Søkeren får ikke bygge " + t + " slik " + it(f) + " er tegnet", lines };
      }
      lines.push({ label: "Størrelse", value: num(f.area) + " m²", rules: [v.free ? "free" : "self"] }, { label: "Bebygd av tomta", value: pct(f) + " prosent, og planen tillater " + num(f.planPct), rules: ["pct"] });
      if (v.deadline) lines.push({ label: "Svar senest", value: P.day(v.deadline) + " (" + (v.weeks === 3 ? "tre" : "tolv") + " uker)", rules: [v.weeks === 3 ? "three" : "twelve"] });
      if (v.back) lines.push({ label: "Gebyr tilbake", value: v.back + " prosent", rules: ["back"] });
      const title = v.free ? (breaches(c).length ? "Søkeren får dispensasjon og slipper byggesøknad" : "Søkeren trenger ikke å søke") : v.deemed ? "Tillatelsen regnes som gitt" : "Søkeren får bygge " + t + (breaches(c).length ? ", med dispensasjon" : "");
      return { title, lines, partial: false };
    },
    letter: (c, run) => (run.status === "granted" ? granted(c, run) : run.status === "refused" ? refused(c, run) : missing(c, run)),

    cases: [
      { id: "a", title: "Garasje som følger alle regler", story: "En huseier vil bygge en garasje på 60 m². Den er for stor til å slippe søknad, men følger planen, og naboene har ingen merknader.",
        facts: { kind: "garage", area: 60, ridge: 4.5, eaves: 2.8, border: 4.5, plot: 900, built: 140, planPct: 25, planRidge: 5, map: "clear", neighbour: "none", notice: "2026-11-23", applied: "2026-12-14", wants: "not" } },
      { id: "b", title: "Over byggegrensen, og naboen protesterer", story: "En huseier vil bygge garasje på 55 m² over byggegrensen i planen. Søkeren sier at det ikke er plass et annet sted, og naboen er bekymret for lys og utsikt.",
        facts: { kind: "garage", area: 55, ridge: 4.6, eaves: 2.9, border: 5, plot: 800, built: 145, planPct: 25, planRidge: 5, map: "line", neighbour: "light", notice: "2026-11-16", applied: "2026-12-07", wants: "site" } },
      { id: "c", title: "Naboen fikk for kort tid", story: "En huseier vil bygge et tilbygg på 30 m² som følger planen. Søknaden ble sendt fire dager etter at naboene fikk varsel.",
        facts: { kind: "extension", area: 30, ridge: 5.5, eaves: 3.2, border: 4.2, plot: 650, built: 120, planPct: 25, planRidge: 8, map: "clear", neighbour: "none", notice: "2026-12-17", applied: "2026-12-21", wants: "not" } },
      { id: "d", title: "For stor, for høy og for nær", story: "En huseier vil bygge en garasje på 70 m² på en liten tomt. Søkeren har fått beskjed om tre brudd på reglene og vil ha svar på tegningene slik de er.",
        facts: { kind: "garage", area: 70, ridge: 5.6, eaves: 2.9, border: 3, plot: 600, built: 130, planPct: 30, planRidge: 5, map: "clear", neighbour: "none", notice: "2026-11-16", applied: "2026-12-07", wants: "final" } },
    ],

    about: {
      figures: [
        { value: "70 280", label: "byggesøknader kom inn til kommunene i 2025", source: "Prop. 35 L (2026–2027) punkt 2.1, lest hos Lovkart", url: "https://lovkart.no/doc/prop-35-L-2026-2027" },
        { value: "38 prosent", label: "av byggesøknadene i 2025 hadde mangler. Departementet sier selv at tallet er usikkert", source: "Prop. 35 L (2026–2027) punkt 2.1, lest hos Lovkart", url: "https://lovkart.no/doc/prop-35-L-2026-2027" },
        { value: "12 prosent", label: "av søknadene ble behandlet etter fristen i 2025, omtrent", source: "Prop. 35 L (2026–2027) punkt 2.1, lest hos Lovkart", url: "https://lovkart.no/doc/prop-35-L-2026-2027" },
        { value: "21 dager", label: "brukte kommunene i snitt i 2025 på søknader i ett trinn med tre ukers frist", source: "Statistisk sentralbyrå, plan- og byggesaksbehandling", url: "https://www.ssb.no/natur-og-miljo/areal/statistikk/plan-og-byggesaksbehandling" },
      ],
      analysis: [
        { text: "Den største gevinsten for huseieren kan komme før søknaden. Nesten fire av ti søknader har mangler. Et program som regner på mål og nabovarsel mens søkeren tegner, kan si fra samme kveld. I dag kan det komme i et brev uker senere.", rules: ["enough", "notice"] },
        { text: "Mange trenger kanskje ikke å søke i det hele tatt. En garasje på 50 m² kan stå 1 meter fra grensen uten søknad. Er den 51 m², må den stå 4 meter unna, ellers må naboen si ja eller kommunen gi dispensasjon. Så brå er overgangen, og den bør søkeren få se mens det ennå er lett å endre tegningen.", rules: ["free", "distance", "near"] },
        { text: "En merknad fra naboen gir ikke kommunen mer tid når eieren søker selv. Fristen er fortsatt tre uker. Går den ut, regnes tillatelsen som gitt, også om ingen har lest merknaden. Systemet bør derfor løfte saker med merknader fram først.", rules: ["three"] },

      ],
      alternatives: [
        { title: "Endre reglene (jus)", for: "La flere små bygg slippe søknad, eller gjør overgangen ved 50 m² mykere. Da trengs det verken program eller saksbehandler i de enkleste sakene.", against: "Naboen mister varselet og muligheten til å si fra på forhånd. Flere feil kan bli oppdaget først når bygget står der." },
        { title: "Sjekk før søknaden (digitale tjenester)", for: "Søkeren tegner på kartet og får svar på mål, plan og avstand med en gang. Det er råd og ikke vedtak. Derfor trengs det trolig ingen ny lov.", against: "Mange planer er gamle tekster og skannede kart. De må gjøres om til tall først. Svaret må si tydelig fra når planen er uklar." },
        { title: "Åpen vakt og faste skisser (organisering)", for: "Kommunen lager noen ferdige garasjetyper som passer planen, og har faste timer der folk kan spørre. Det hjelper også dem som strever med skjema.", against: "Det krever folk på plass, og små kommuner har få. Ferdige typer kan gi likere og kjedeligere nabolag." },
      ],
      unsure: [
        "Er en byggetillatelse til en privatperson alltid omfattet av personvernforordningen artikkel 22, også når svaret er et fullt ja?",
        "Må et tilbygg på høyst 15 m² ha søknad når kommunen må godkjenne at det står nærmere naboen enn fire meter? Prototypen sier ja.",
        "Kan kommunen på forhånd bestemme når utseendet er godt nok etter § 29-2, og må det i så fall gjøres i en forskrift?",
        "Søknaden regnes som tidlig nok når den kommer 14 dager etter nabovarselet. Må den vente til dagen etter?",
        "Regnes tillatelsen som gitt etter tre uker også når kommunen mener at bygget bryter § 29-2 om utseende?",
        "Skal et bygg som trenger kommunens godkjenning av kort avstand etter § 29-4 ha tre eller tolv ukers frist? Prototypen bruker tre.",
        "Byggesaksforskriften § 3-1 gjelder tiltak som er «i samsvar med» § 1-6 andre ledd. Kan eieren da søke selv når det trengs dispensasjon? Prototypen sier ja.",
        "Kan eieren selv søke om et utbygg som henger på huset? Byggesaksforskriften § 3-1 sier bare «et enkelt tilbygg». Prototypen krever et foretak.",
      ],
      left_out: [
        "Gebyrets størrelse. Hver kommune bestemmer den selv.",
        "Tekniske krav, vei, vann og avløp, vilkår i vedtaket, forlenget frist og selve klagesaken.",
        "Planer som regner i bruksareal eller har egne regler om avstand, takform og parkering.",
        "Uttalelse fra fylkeskommunen og statsforvalteren i saker om dispensasjon, og dagene det tar.",
        "Avrunding. Forskriften oppgir prosenten i hele tall, men prototypen sammenligner uten å runde av.",
        "Lovforslaget i Prop. 35 L (2026–2027). Der løper fristen fra dagen søknaden kommer fram. Stortinget har ikke vedtatt det.",
        "Endringen i byggesaksforskriften 1. januar 2027 om klimagassregnskap. Den endrer ingen av reglene som brukes her.",
      ],
      solutions: [
        { title: "Automatisk vedtak i Stavanger", text: "Leverandøren Sikri skriver at Stavanger kommune 18. september 2026 ga det første helt automatiske byggesaksvedtaket i Norge. Det gjaldt rehabilitering av skorstein og ikke garasjer. Et foretak søker for huseieren, og løsningen følger faste regler uten KI. Mangler noe, går saken til en saksbehandler. Siden nevner ikke hvilken regel som åpner for automatiske vedtak.", url: "https://www.sikri.no/innsikt/stavanger-med-norges-forste-automatiske-byggesaksvedtak" },
      ],
    },
  });
  if (typeof module === "object") module.exports = { SERVICE, answer: (kind, given) => P.answer(SERVICE, given) };
})();
