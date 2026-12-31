/* Dagpenger (unemployment benefit): Nav, folketrygdloven chapter 4. Law as in force on 28 December 2026.
   Every helper reads only the facts, never what an earlier step stored, so a step still stands when a person overrules the one before it. */
(function () {
  const PROTO = typeof module === "object" ? require("../saksbehandling/engine.js") : window.PROTO;
  const { kr, day, addDays, daysBetween, TODAY } = PROTO;
  const NAV = "https://www.nav.no/dagpenger";

  /* ---------- rates ---------- */
  const G = 136549;
  const G_FROM = [["2026-05", 136549], ["2025-05", 130160], ["2024-05", 124028], ["2023-05", 118620], ["2022-05", 111477]];
  const FIRST = "2026-06-01", LAST = "2027-04-30";   /* start dates for which the figures above hold */
  const SANCTION = 18;
  const childRate = (iso) => (iso >= "2027-01-01" ? 39 : 38);
  const gOf = (ym) => (G_FROM.find((g) => ym >= g[0]) || G_FROM[G_FROM.length - 1])[1];

  /* ---------- small helpers ---------- */
  const isNum = (x) => typeof x === "number" && isFinite(x);
  const pos = (x) => (isNum(x) ? Math.max(0, x) : 0);
  const num = (x, d) => x.toFixed(d || 0).replace(".", ",").replace(/\B(?=(\d{3})+(?!\d))/g, (m, p, i, s) => (s.indexOf(",") > -1 && i > s.indexOf(",") ? "" : "\u00a0"));
  /* Close to a whole number it shows two decimals, so that 49,97 never reads as 50. */
  const pct = (x) => { const off = Math.abs(x - Math.round(x)); return num(x, off < 0.005 ? 0 : off < 0.05 ? 2 : 1) + " prosent"; };
  const hrs = (x) => num(x, x % 1 ? (Math.abs(x * 10 - Math.round(x * 10)) < 1e-6 ? 1 : 2) : 0);
  const NAMES = ["januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember"];
  const monthName = (ym) => NAMES[+ym.slice(5) - 1] + " " + ym.slice(0, 4);
  const shift = (ym, n) => { const t = +ym.slice(0, 4) * 12 + (+ym.slice(5) - 1) + n; return Math.floor(t / 12) + "-" + String((t % 12) + 1).padStart(2, "0"); };
  const lastDay = (ym) => addDays(shift(ym, 1) + "-01", -1);
  const addMonths = (iso, n) => { const ym = shift(iso.slice(0, 7), n), end = lastDay(ym), same = ym + iso.slice(7); return same > end ? end : same; };
  const latest = (list) => list.slice().sort()[list.length - 1];

  /* ---------- the rules as functions of the facts ---------- */
  const startOf = (c) => {
    const list = [c.f.applied, c.f.registered, c.f.payEnd && addDays(c.f.payEnd, 1)].filter(Boolean);
    const s = list.length ? latest(list) : TODAY;
    return s < FIRST ? FIRST : s > LAST ? LAST : s;
  };
  /* The employer reports a month by the 5th of the next one, or the next working day. The last month that has been reported counts. */
  const lastMonth = (start) => {
    const ym = start.slice(0, 7); let due = ym + "-05";
    while ([0, 6].includes(new Date(due + "T00:00:00Z").getUTCDay())) due = addDays(due, 1);
    return shift(ym, start >= due ? -1 : -2);
  };
  /* Pay for one year, spread evenly on its twelve months, each month raised with the change in the grunnbeløp, capped at 6 G. */
  const yearAdjusted = (pay, lastYm) => {
    let sum = 0; for (let i = 0; i < 12; i++) sum += (pos(pay) / 12) * (G / gOf(shift(lastYm, -i)));
    return { raw: sum, used: Math.min(sum, 6 * G) };
  };
  const baseOf = (c) => {
    const last = lastMonth(startOf(c));
    const y = [c.f.year1, c.f.year2, c.f.year3].map((p, i) => yearAdjusted(p, shift(last, -12 * i)));
    const avg = (y[0].used + y[1].used + y[2].used) / 3;
    return { last, y, avg, base: Math.max(y[0].used, avg), by: avg > y[0].used ? "36" : "12", capped: y.some((x) => x.raw > 6 * G) };
  };
  const rateOf = (c) => {
    const base = baseOf(c).base, rate = Math.round(base * 0.0024), per = childRate(firstPaid(c)), child = Math.floor(pos(c.f.children)) * per;
    const cap = Math.round((base * 0.9) / 260), total = Math.min(rate + child, cap);
    return { base, rate, per, child, cap, total, limited: rate + child > cap };
  };
  const hoursOf = (c) => { const before = Math.min(40, pos(c.f.hoursBefore)), now = pos(c.f.hoursNow); return { before, now, loss: before ? Math.max(0, Math.round(((before - now) / before) * 1e8) / 1e6) : 0 }; };
  const incomeOf = (c) => { const a = pos(c.f.year1), b = a + pos(c.f.year2) + pos(c.f.year3); return { a, b, ok: a >= 1.5 * G || b >= 3 * G, long: a >= 2 * G || b / 3 >= 2 * G }; };
  const sanctioned = (c) => c.r.blame === "no";
  const firstPaid = (c) => (sanctioned(c) ? addDays(startOf(c), SANCTION * 7) : startOf(c));
  const lengthOf = (c) => { const full = incomeOf(c).long ? 104 : 52; return { full, left: full - (sanctioned(c) ? SANCTION : 0) }; };
  const ageAt = (birth, iso) => +iso.slice(0, 4) - +birth.slice(0, 4) - (iso.slice(5) < birth.slice(5) ? 1 : 0);
  const ageEnd = (c) => lastDay(shift(c.f.birth.slice(0, 7), 67 * 12));
  /* The waiting weeks end after the right itself has ended at 67: nothing is ever paid out. */
  const waitsTooLong = (c) => sanctioned(c) && !!c.f.birth && c.r.age === "yes" && startOf(c) <= ageEnd(c) && firstPaid(c) > ageEnd(c);
  /* More than six months since the last day with pay: the reason the job ended no longer matters. */
  const stale = (c) => !!c.f.payEnd && startOf(c) > addMonths(c.f.payEnd, 6);
  const needsStory = (c) => (c.f.endReason === "egen" && !["helse_dok", "miljo_udok", "annet"].includes(c.f.quitWhy)) || (c.f.endReason === "forhold" && ["ikke", "ingen"].includes(c.f.quitWhy));

  /* Everything that is missing, so the letter asks for all of it at once and not only for what stopped the run. */
  const lacks = (c) => {
    const f = c.f, out = [], add = (t, r) => out.push({ text: t, rules: r });
    if (!f.registered) add("Registrer deg som arbeidssøker. Gjør dette først, helst i dag. Du kan tidligst få dagpenger fra den dagen du er registrert.", ["REELL", "NAVFRIST"]);
    else if (f.registered > TODAY) add("Datoen du registrerte deg som arbeidssøker ligger fram i tid. Sjekk at den er riktig.", ["NAVFRIST"]);
    if (!f.applied) add("Vi mangler datoen du sendte søknaden.", ["SOKNAD"]);
    else if (f.applied > TODAY) add("Datoen på søknaden ligger fram i tid. Sjekk at den er riktig.", ["SOKNAD"]);
    if (!f.payEnd) add("Fortell oss hvilken dag du sist hadde krav på lønn.", ["TAP"]);
    if (!f.birth) add("Vi mangler fødselsdatoen din.", ["ALDER"]);
    else if (f.birth > TODAY) add("Fødselsdatoen kan ikke være riktig. Sjekk den.", ["ALDER"]);
    if (!isNum(f.hoursBefore) || f.hoursBefore <= 0) add("Send arbeidskontrakten din, eller en bekreftelse fra arbeidsgiver på hvor mange timer du jobbet i uka.", ["TAP"]);
    if (!isNum(f.hoursNow)) add("Fortell oss hvor mange timer du jobber i uka nå. Skriv 0 hvis du ikke jobber.", ["TAP"]);
    if (![f.year1, f.year2, f.year3].every(isNum)) add("Vi mangler lønnen din for ett eller flere av de siste tre årene. Send lønnsslipper hvis tallene våre er feil.", ["INNTEKT"]);
    if (!isNum(f.children)) add("Fortell oss hvor mange barn under 18 år du forsørger.", ["BARN"]);
    if (f.applied && f.registered && f.payEnd && f.applied <= TODAY && f.registered <= TODAY) {
      const real = latest([f.applied, f.registered, addDays(f.payEnd, 1)]);
      if (real < FIRST || real > LAST) add("Etter datoene vi har, kan dagpengene tidligst starte " + day(real) + ". Det kan vi ikke regne ut nå. Sjekk at datoene for søknaden, registreringen og siste dag med lønn er riktige.", ["SOKNAD"]);
    }
    if (stale(c)) return out;
    if (f.endReason === "ukjent") add("Send oppsigelsen, eller en bekreftelse fra arbeidsgiver på hvorfor jobben tok slutt.", ["SANKSJON"]);
    else if (needsStory(c)) add(f.endReason === "egen" ? "Fortell oss hvorfor du sa opp." : "Arbeidsgiveren sier at du ble oppsagt på grunn av noe du gjorde eller lot være å gjøre. Fortell oss hvordan du ser på det.", ["SANKSJON"]);
    return out;
  };

  /* ---------- rules ---------- */
  const rules = {
    AUTO: { kind: "lov", title: "Systemet kan avgjøre alene, men ikke bruke skjønn", says: "Nav kan la et system avgjøre en sak alene. Det gjelder ikke når regelen krever skjønn, med mindre svaret er utvilsomt. Du har rett til at et menneske ser på avgjørelsen.", quote: "Arbeids- og velferdsetaten kan treffe avgjørelser som utelukkende er basert på automatisert behandling av personopplysninger […] Avgjørelsen kan ikke bygge på skjønnsmessige vilkår i lov eller forskrift, med mindre avgjørelsen er utvilsom. Den registrerte har rett til manuell overprøving av avgjørelsen.", ref: "nav-loven § 4 a andre ledd", url: "https://lovdata.no/lov/2006-06-16-20/§4a" },
    SOKNAD: { kind: "forskrift", title: "Når søknaden gjelder fra", says: "Søknaden gjelder fra den dagen den ble sendt. Søker du litt før du har rett til dagpenger, flyttes datoen fram til den første dagen du kan få dem.", quote: "før hun eller han fyller vilkårene for rett til dagpenger, settes søknadstidspunktet til den datoen dagpengene tidligst kan innvilges, dersom denne ligger innenfor rimelig tid etter det faktiske søknadstidspunktet", ref: "dagpengeforskriften § 3A-1", url: "https://lovdata.no/forskrift/1998-09-16-890/§3A-1" },
    NAVFRIST: { kind: "praksis", title: "Navs råd om når du bør søke, sende papirer og meldekort", says: "Nav sier at du bør søke to uker før siste dag med lønn, sende papirer som mangler innen 14 dager, og sende meldekort hver 14. dag. At pengene tidligst gis fra søknaden, følger også av folketrygdloven § 22-13.", quote: "Du bør søke 2 uker før siste dag du har krav på lønn. Du kan tidligst få dagpenger fra den dagen du sender inn søknaden om dagpenger, og registrerer deg som arbeidssøker. […] Send inn det du har, og ettersend resten av dokumentene innen 14 dager. […] Fra du har registrert deg som arbeidssøker, og mens du venter på svar på søknaden, må du sende meldekort hver 14. dag.", ref: "nav.no, Dagpenger", url: NAV },
    OPPHOLD: { kind: "lov", title: "Du må være i Norge", says: "Du må oppholde deg i Norge for å få dagpenger. Det finnes unntak i forskriften, blant annet for noen som bor i et annet EØS-land.", quote: "For å ha rett til dagpenger må medlemmet oppholde seg i Norge.", ref: "folketrygdloven § 4-2", url: "https://lovdata.no/lov/1997-02-28-19/§4-2" },
    ANDRE: { kind: "lov", title: "Du kan ikke få to ytelser for det samme tapet", says: "Har du rett til en annen ytelse for det samme inntektstapet i samme tid, kan du velge hvilken du vil ha. Alderspensjon hindrer ikke dagpenger.", quote: "en annen folketrygdytelse som skal dekke det samme inntektstapet i det samme tidsrommet, kan medlemmet velge hvilken ytelse vedkommende skal motta. […] Dagpengene faller ikke bort dersom medlemmet tar ut alderspensjon etter kapitlene 19 og 20.", ref: "folketrygdloven § 4-24", url: "https://lovdata.no/lov/1997-02-28-19/§4-24" },
    ALDER: { kind: "lov", title: "Du kan få dagpenger ut måneden du fyller 67 år", says: "Retten til dagpenger varer til og med den måneden du fyller 67 år.", quote: "Retten til dagpenger faller bort ved utgangen av den måneden medlemmet fyller 67 år.", ref: "folketrygdloven § 4-23", url: "https://lovdata.no/lov/1997-02-28-19/§4-23" },
    TAP: { kind: "lov", title: "Du må ha mistet minst halve arbeidstiden", says: "Du må ha tapt arbeidsinntekt, og arbeidstiden må være kuttet med minst 50 prosent. Den vanlige arbeidstiden kan settes til høyst 40 timer i uka (dagpengeforskriften § 11-3).", quote: "må medlemmet ha tapt arbeidsinntekt som arbeidstaker på grunn av arbeidsløshet. […] må vanlig arbeidstid være redusert med minst 50 prosent.", ref: "folketrygdloven § 4-3", url: "https://lovdata.no/lov/1997-02-28-19/§4-3" },
    G: { kind: "forskrift", title: "Grunnbeløpet (G)", says: "Grunnbeløpet er 136 549 kroner. Det brukes til å regne ut hvem som får dagpenger, og hvor mye.", quote: "Grunnbeløpet i folketrygden fastsettes til 136 549 kroner.", ref: "forskrift 22. mai 2026 nr. 869 § 1", url: "https://lovdata.no/forskrift/2026-05-22-869/§1" },
    INNTEKT: { kind: "lov", title: "Du må ha tjent nok", says: "Du må ha tjent minst 1,5 ganger grunnbeløpet de siste 12 månedene, eller minst 3 ganger grunnbeløpet de siste 36 månedene. Foreldrepenger, svangerskapspenger og sykepenger på grunn av svangerskap regnes med.", quote: "i de siste tolv avsluttede kalendermånedene […] en brutto arbeidsinntekt som minst svarer til 1,5 ganger grunnbeløpet på søknadstidspunktet, eller […] i løpet av de siste 36 avsluttede kalendermånedene […] en brutto arbeidsinntekt som minst svarer til 3 ganger grunnbeløpet på søknadstidspunktet.", ref: "folketrygdloven § 4-4", url: "https://lovdata.no/lov/1997-02-28-19/§4-4" },
    MANEDER: { kind: "forskrift", title: "Hvilke måneder som teller", says: "Den siste måneden som teller, er den siste arbeidsgiver har hatt plikt til å melde inn lønn for. Fristen er den 5. i måneden etter.", quote: "Som sist avsluttede kalendermåned før søknad om dagpenger er fremmet, jf. folketrygdloven § 4-4 og § 4-11, regnes kalendermåneden forut for siste pliktige rapporteringsdato", ref: "dagpengeforskriften § 3A-2", url: "https://lovdata.no/forskrift/1998-09-16-890/§3A-2" },
    REELL: { kind: "lov", title: "Du må være reell arbeidssøker", says: "Du må være frisk nok til å jobbe, være registrert som arbeidssøker og være villig til å ta alle slags jobber, på heltid og deltid, hvor som helst i Norge. Du må også være villig til å delta på arbeidsmarkedstiltak. Alder eller tungtveiende sosiale hensyn kan gi unntak.", quote: "Som reell arbeidssøker regnes den som er arbeidsfør, er registrert som arbeidssøker hos Arbeids- og velferdsetaten og er villig til […] å ta ethvert arbeid som er lønnet etter tariff eller sedvane, […] å ta arbeid hvor som helst i Norge, […] å ta arbeid uavhengig av om det er på heltid eller deltid, og […] å delta på arbeidsmarkedstiltak. […] alder eller tungtveiende sosiale hensyn knyttet til helse, omsorgsansvar for små barn eller pleietrengende i nær familie tilsier det, kan medlemmet regnes som reell arbeidssøker selv om vedkommende søker deltidsarbeid eller bare søker arbeid innenfor et begrenset geografisk område.", ref: "folketrygdloven § 4-5", url: "https://lovdata.no/lov/1997-02-28-19/§4-5" },
    NAVREELL: { kind: "praksis", title: "Når Nav kan gjøre unntak", says: "Nav nevner blant annet alder over 60 år, redusert helse, omsorg for barn og pleie av nær familie.", quote: "Du kan få unntak hvis du er over 60 år har redusert helse […] har eneansvar for, eller delt ansvar med en forelder du ikke bor sammen med, for barn til og med 7. klasse […] Det finnes flere unntak.", ref: "nav.no, Dagpenger", url: NAV },
    SANKSJON: { kind: "lov", title: "18 uker uten dagpenger når du selv er skyld i at jobben tok slutt", says: "Den som sier opp uten rimelig grunn, eller blir oppsagt for noe som kan bebreides, får dagpenger først etter 18 uker. Det gjelder ikke hvis det er mer enn seks måneder siden, eller hvis du flyttet i Norge fordi ektefelle eller samboer fikk jobb et annet sted. Unntaket for flytting har et vilkår til: Du må kunne regnes som reell arbeidssøker etter unntaket i § 4-5 andre ledd.", quote: "Det ytes dagpenger først etter en sanksjonsperiode når medlemmet […] har sagt opp sin stilling uten rimelig grunn, […] er avskjediget eller oppsagt på grunn av forhold som kan bebreides vedkommende, […] 18 uker første gang forhold som nevnt i første ledd inntreffer, […] Sanksjonsperioden kan bare fastsettes på grunnlag av forhold som ikke ligger lenger tilbake i tid enn seks måneder. Seksmånedersfristen regnes fra det tidspunkt medlemmet ikke lenger har krav på lønn. […] Det skal ikke fastsettes sanksjonsperiode for medlem som har sagt opp sin stilling for å flytte med ektefelle eller samboer til nytt arbeidssted et annet sted i landet dersom vedkommende kan regnes som reell arbeidssøker etter § 4-5 andre ledd.", ref: "folketrygdloven § 4-10", url: "https://lovdata.no/lov/1997-02-28-19/§4-10" },
    NAVGRUNN: { kind: "praksis", title: "Hva Nav regner som rimelig grunn", says: "Nav nevner helse, mobbing og trakassering som eksempler. Det skal kunne dokumenteres.", quote: "Rimelig grunn kan være at du ikke kan fortsette i arbeidet ditt på grunn av helseutfordringer, eller at du har vært utsatt for mobbing eller trakassering på arbeidsplassen. Dette må du kunne dokumentere.", ref: "nav.no, Dagpenger", url: NAV },
    GRUNNLAG: { kind: "lov", title: "Inntekten dagpengene regnes ut fra", says: "Vi bruker lønnen de siste 12 månedene, eller snittet for de siste 36 månedene hvis det er bedre for deg. Eldre lønn justeres opp med grunnbeløpet. Lønn over 6 ganger grunnbeløpet i året teller ikke.", quote: "Dersom det gir et høyere grunnlag, fastsettes dagpengegrunnlaget i stedet ut fra den gjennomsnittlige arbeidsinntekten […] i de siste 36 avsluttede kalendermånedene […] Inntekten per måned justeres i forhold til endringene i grunnbeløpet i tiden frem til han eller hun søker om dagpenger. […] Inntekt som per tolvmånedersperiode forut for søknadstidspunktet overstiger seks ganger grunnbeløpet, regnes ikke med i dagpengegrunnlaget.", ref: "folketrygdloven § 4-11", url: "https://lovdata.no/lov/1997-02-28-19/§4-11" },
    SATS: { kind: "lov", title: "Hvor mye du får per dag", says: "Dagsatsen er 2,4 promille av grunnlaget, fem dager i uka. Sammen med barnetillegget kan det ikke bli mer enn 90 prosent av grunnlaget.", quote: "Dagpengene utbetales for fem dager per uke. Dagsatsen er 2,4 promille av dagpengegrunnlaget. […] Dagpenger inklusive barnetillegg, men eksklusive ferietillegg, kan ikke utgjøre mer enn 90 prosent av medlemmets dagpengegrunnlag.", ref: "folketrygdloven § 4-12", url: "https://lovdata.no/lov/1997-02-28-19/§4-12" },
    RUNDT: { kind: "lov", title: "Avrunding", says: "Dagsatsen rundes av til nærmeste hele krone.", quote: "Terminbeløp og dagsatser avrundes til nærmeste hele krone.", ref: "folketrygdloven § 22-11", url: "https://lovdata.no/lov/1997-02-28-19/§22-11" },
    BARN: { kind: "forskrift", title: "Barnetillegg", says: "Du får 38 kroner per dag for hvert barn under 18 år du forsørger. Fra 1. januar 2027 er beløpet 39 kroner (forskrift 17. desember 2026 nr. 2970).", quote: "Barnetillegg ytes med 38 kroner per dag for hvert barn, for fem dager i uka.", ref: "dagpengeforskriften § 7-1", url: "https://lovdata.no/forskrift/1998-09-16-890/§7-1" },
    EGENANDEL: { kind: "lov", title: "Egenandel på tre dager", says: "Tre dagsatser trekkes fra de første utbetalingene.", quote: "Etter at dagpengene er innvilget, beregnes det en egenandel som tilsvarer tre ganger medlemmets dagsats medregnet eventuelt barnetillegg, jf. § 4-12. Egenandelen går til fradrag i medlemmets første dagpengeutbetalinger.", ref: "folketrygdloven § 4-9", url: "https://lovdata.no/lov/1997-02-28-19/§4-9" },
    GRADERT: { kind: "lov", title: "Dagpenger når du jobber litt", says: "Jobber du noe, får du dagpenger for den delen av arbeidstiden du har mistet.", quote: "Dagpengene utgjør en så stor del av fulle dagpenger som reduksjonen i arbeidstiden utgjør i forhold til medlemmets vanlige arbeidstid", ref: "folketrygdloven § 4-13", url: "https://lovdata.no/lov/1997-02-28-19/§4-13" },
    UKER: { kind: "lov", title: "Hvor lenge du kan få dagpenger", says: "Du kan få dagpenger i 104 uker hvis du har tjent minst 2 ganger grunnbeløpet i året. Ellers er det 52 uker. Uker med sanksjon teller som brukt.", quote: "en full stønadsperiode på til sammen 104 uker til medlem som har hatt arbeidsinntekt, jf. § 4-4, på minst 2 ganger grunnbeløpet i de siste tolv månedene eller i gjennomsnitt av de siste 36 månedene […] utgjør full stønadsperiode 52 uker. […] Uker da medlemmet har fått fastsatt sanksjonsperiode etter § 4-10 […] likestilles med uker med stønad", ref: "folketrygdloven § 4-15", url: "https://lovdata.no/lov/1997-02-28-19/§4-15" },
    KLAGE: { kind: "lov", title: "Du kan klage", says: "Fristen er seks uker. Du kan klage skriftlig eller muntlig. Etter klagen kan du anke til Trygderetten. Du må ha brukt begge deler før saken kan gå til de vanlige domstolene. Er vedtaket du anker, datert 1. januar 2027 eller senere, sendes anken rett til Trygderetten (forskrift 13. oktober 2026 nr. 2050).", quote: "Klage eller anke settes fram skriftlig eller muntlig for den enheten som Arbeids- og velferdsdirektoratet bestemmer. […] Fristen for klage og anke er seks uker […] Et vedtak etter folketrygdloven kan ikke bringes inn for de alminnelige domstolene før mulighetene til å klage og anke er nyttet fullt ut.", ref: "folketrygdloven § 21-12", url: "https://lovdata.no/lov/1997-02-28-19/§21-12" },
    INNSYN: { kind: "lov", title: "Du kan se papirene i saken", says: "Du har rett til å se dokumentene i saken din, også etter at den er avgjort.", quote: "En part har rett til å gjøre seg kjent med sakens dokumenter, for så vidt ikke annet følger av reglene i §§ 18 til 19. […] Retten til innsyn gjelder også etter at det er truffet vedtak i saken.", ref: "forvaltningsloven § 18", url: "https://lovdata.no/lov/1967-02-10/§18" },
    SOSIAL: { kind: "lov", title: "Økonomisk sosialhjelp", says: "Den som ikke kan forsørge seg selv på annen måte, har rett til økonomisk stønad.", quote: "De som ikke kan sørge for sitt livsopphold gjennom arbeid eller ved å gjøre gjeldende økonomiske rettigheter, har krav på økonomisk stønad.", ref: "sosialtjenesteloven § 18", url: "https://lovdata.no/lov/2009-12-18-131/§18" },
    VALG: { kind: "valg", title: "Slik regner prototypen", says: "Vi har gjort fem valg som loven ikke gir klart svar på: En søknad som er sendt høyst 14 dager før siste dag med lønn, regnes som sendt innen rimelig tid. Lønnen fordeles likt på månedene i hvert år. Taket på 90 prosent regnes på 260 dager i året. Fristdagen for å melde inn lønn regnes som passert. Seksmånedersfristen for sanksjon måles fram til dagen søknaden gjelder fra." }
  };

  /* ---------- fields ---------- */
  const fields = [
    { id: "applied", label: "Søknaden er sendt", type: "dato", from: "Søknaden" },
    { id: "registered", label: "Registrert som arbeidssøker", type: "dato", from: "Arbeidssøkerregisteret" },
    { id: "payEnd", label: "Siste dag med krav på lønn", type: "dato", from: "A-ordningen og oppsigelsen" },
    { id: "birth", label: "Fødselsdato", type: "dato", from: "Folkeregisteret" },
    { id: "situation", label: "Opphold og andre ytelser", type: "valg", from: "Søknaden og Navs egne registre", options: [["norge", "Er i Norge, får ingen andre ytelser"], ["utland", "Er i utlandet"], ["ytelse", "Får en annen ytelse"]] },
    { id: "hoursBefore", label: "Vanlig arbeidstid før, timer i uka", type: "tall", unit: "timer", from: "A-ordningen og arbeidskontrakten", min: 0, max: 80 },
    { id: "hoursNow", label: "Arbeidstid nå, timer i uka", type: "tall", unit: "timer", from: "Søknaden", min: 0, max: 80 },
    { id: "year1", label: "Lønn siste 12 måneder", type: "tall", unit: "kr", from: "A-ordningen", min: 0, max: 5000000 },
    { id: "year2", label: "Lønn de 12 månedene før det", type: "tall", unit: "kr", from: "A-ordningen", min: 0, max: 5000000 },
    { id: "year3", label: "Lønn de 12 månedene før det igjen", type: "tall", unit: "kr", from: "A-ordningen", min: 0, max: 5000000 },
    { id: "limit", label: "Hvilke jobber søkeren kan ta", type: "valg", from: "Søknaden", options: [["ingen", "Frisk nok til å jobbe, og kan ta alle slags jobber og tiltak i hele Norge"], ["barn_alene", "Nær hjemmet: alene med barn på barneskolen"], ["helse_dok", "Nær hjemmet: helse, med legeerklæring"], ["helse_udok", "Nær hjemmet: helse, uten legeerklæring"], ["steder", "Nær hjemmet: ingen grunn oppgitt"]] },
    { id: "endReason", label: "Hvorfor jobben tok slutt", type: "valg", from: "Oppsigelsen og a-ordningen", options: [["nedbemanning", "Oppsagt: for lite arbeid"], ["tidsavtale", "Midlertidig jobb gikk ut"], ["egen", "Søkeren sa opp selv"], ["flytting", "Sa opp for å flytte med ektefelle eller samboer til ny jobb et annet sted i Norge"], ["forhold", "Oppsagt: arbeidsgiver viser til brudd på plikter"], ["ukjent", "Ikke opplyst"]] },
    { id: "quitWhy", label: "Søkerens forklaring", type: "valg", from: "Søknaden med vedlegg", options: [["ikke", "Ikke aktuelt"], ["helse_dok", "Helse, med legeerklæring"], ["miljo_udok", "Mobbing eller trakassering, uten dokumentasjon"], ["annet", "Ønsket å gjøre noe annet"], ["bestridt", "Er uenig i det arbeidsgiver sier"], ["erkjent", "Er enig i det arbeidsgiver sier"], ["ingen", "Har ikke forklart seg"]] },
    { id: "children", label: "Barn under 18 år som søkeren forsørger", type: "tall", unit: "barn", from: "Folkeregisteret og søknaden", min: 0, max: 15 }
  ];

  /* ---------- the two judgements: points built from the facts ---------- */
  const seekerQuestion = (c) => {
    const f = c.f, age = f.birth ? ageAt(f.birth, startOf(c)) : 0, pro = [], con = [];
    if (f.limit === "barn_alene") { pro.push({ text: "Søkeren er alene med barn på barneskolen. Nav nevner dette som en grunn til unntak.", rules: ["REELL", "NAVREELL"] }); con.push({ text: "Loven sier «små barn». Saken viser ikke hvor gammelt barnet er, eller hvor langt søkeren kan reise.", rules: ["REELL"] }); }
    if (f.limit === "helse_dok") { pro.push({ text: "En legeerklæring sier at helsen gjør at søkeren må jobbe nær hjemmet.", rules: ["REELL", "NAVREELL"] }); con.push({ text: "Hensynet må være tungtveiende. Se om legen sier hvorfor en lengre reisevei ikke går.", rules: ["REELL"] }); }
    if (f.limit === "helse_udok") { pro.push({ text: "Søkeren sier at helsen gjør at jobben må være nær hjemmet. Helse er en grunn loven nevner.", rules: ["REELL", "NAVREELL"] }); con.push({ text: "Det er ikke lagt ved noen legeerklæring. Vurder å be om den før du svarer.", rules: ["REELL"] }); }
    if (age > 60) pro.push({ text: "Søkeren er " + age + " år. Loven nevner alder, og Nav nevner over 60 år.", rules: ["REELL", "NAVREELL"] });
    if (f.limit === "steder") con.push({ text: "Søkeren har ikke oppgitt noen grunn til å begrense seg.", rules: ["REELL"] });
    if (f.limit === "helse_dok" || f.limit === "helse_udok") con.push({ text: "Søkeren må være frisk nok til å jobbe. Unntaket gjelder bare hvor og hvor mye. Saken viser ikke hvor mye søkeren kan jobbe.", rules: ["REELL"] });
    con.push({ text: "Hovedregelen er at den som får dagpenger, må kunne ta jobb hvor som helst i Norge.", rules: ["REELL"] });
    return {
      text: "Søkeren vil bare ta jobb nær hjemmet. Er grunnen sterk nok til at det kan godtas?", for: pro, against: con,
      options: [
        { value: "ja", label: "Ja, begrensningen kan godtas", result: "yes", text: "Saksbehandler har godtatt at søkeren bare søker jobb nær hjemmet.", reasons: [...(f.limit === "barn_alene" ? ["Omsorgen for barn gjør at jobben må være nær hjemmet"] : f.limit === "steder" ? [] : ["Helsen gjør at jobben må være nær hjemmet"]), ...(age > 60 ? ["Alderen gjør at det er rimelig å søke jobb nær hjemmet"] : []), "Samlet er grunnene tungtveiende nok"] },
        { value: "nei", label: "Nei, begrensningen kan ikke godtas", result: "no", text: "Saksbehandler har ikke godtatt at søkeren bare søker jobb nær hjemmet.", reasons: ["Grunnen er ikke tungtveiende nok", f.limit === "barn_alene" ? "Det er mulig å ordne omsorgen på en annen måte" : f.limit === "steder" ? "Alderen alene hindrer ikke jobb andre steder" : "Opplysningene om helsen viser ikke at jobben må være nær hjemmet"] }
      ]
    };
  };
  const blameQuestion = (c) => {
    const f = c.f, move = f.endReason === "flytting", own = f.endReason === "egen" || move, pro = [], con = [], r = rateOf(c), left = lengthOf(c).full, never = !!f.birth && c.r.age === "yes" && startOf(c) <= ageEnd(c) && addDays(startOf(c), SANCTION * 7) > ageEnd(c), lost = SANCTION * 5 * r.total * (hoursOf(c).loss >= 50 ? hoursOf(c).loss / 100 : 1);
    if (move) { pro.push({ text: "Søkeren sa opp for å flytte dit partneren fikk jobb. Loven har et eget unntak for dette.", rules: ["SANKSJON"] }, { text: "Gjelder ikke unntaket, kan flyttingen likevel være en rimelig grunn. Det må vurderes for seg.", rules: ["SANKSJON"] }); con.push({ text: "Unntaket gjelder bare den som kan regnes som reell arbeidssøker etter § 4-5 andre ledd. Det leddet handler om dem som må ha deltid eller jobb nær hjemmet. " + (f.limit === "ingen" ? "Denne søkeren kan ta jobb i hele landet." : "Det er ikke avklart for denne søkeren."), rules: ["SANKSJON", "REELL"] }, { text: "Saken viser ikke når partneren begynte i jobben, eller om det er dokumentert.", rules: ["SANKSJON"] }); }
    if (f.quitWhy === "helse_dok") { pro.push({ text: "Søkeren har legeerklæring. Nav nevner helse som en rimelig grunn.", rules: ["SANKSJON", "NAVGRUNN"] }); con.push({ text: "Saken viser ikke om arbeidsgiver fikk sjansen til å legge til rette.", rules: ["SANKSJON"] }); }
    if (f.quitWhy === "miljo_udok") { pro.push({ text: "Søkeren forteller om mobbing eller trakassering. Nav nevner dette som en rimelig grunn.", rules: ["SANKSJON", "NAVGRUNN"] }, { text: "Mobbing kan være vanskelig å dokumentere. En samtale, eller et navn på noen som så det, kan gi svar.", rules: ["SANKSJON"] }); con.push({ text: "Det er ikke lagt ved dokumentasjon. Nav skriver at grunnen må kunne dokumenteres.", rules: ["NAVGRUNN"] }); }
    if (f.quitWhy === "annet") { pro.push({ text: "Loven har ingen fast liste over hva som er en rimelig grunn. Spør hva søkeren hadde planlagt.", rules: ["SANKSJON"] }); con.push({ text: "Søkeren sier at grunnen var et ønske om å gjøre noe annet.", rules: ["SANKSJON"] }); }
    if (f.quitWhy === "bestridt") { pro.push({ text: "Søkeren er uenig i det arbeidsgiver sier. Da er det to forklaringer, og begge må vurderes.", rules: ["SANKSJON"] }); con.push({ text: "Arbeidsgiver har skrevet at oppsigelsen skyldes brudd på plikter.", rules: ["SANKSJON"] }); }
    if (f.quitWhy === "erkjent") { pro.push({ text: "Et brudd på plikter er ikke nok alene. Spørsmålet er om søkeren kan bebreides for det.", rules: ["SANKSJON"] }); con.push({ text: "Søkeren er enig i det arbeidsgiver sier om hvorfor jobben tok slutt.", rules: ["SANKSJON"] }); }
    con.push(own ? { text: "Det var søkeren selv som sa opp, ikke arbeidsgiver.", rules: ["SANKSJON"] } : { text: "Arbeidsgiver mener at grunnen til oppsigelsen ligger hos søkeren.", rules: ["SANKSJON"] });
    /* Only reasons that the facts can carry: the reason goes straight into the letter. */
    const yesWhy = move ? ["Flyttingen skyldtes at partneren fikk jobb et annet sted i landet", "Det var ikke rimelig å bo hver for seg"] : own ? ["Forklaringen er troverdig og henger sammen med resten av saken", ...(f.quitWhy === "helse_dok" ? ["Helsen gjorde det vanskelig å fortsette"] : f.quitWhy === "miljo_udok" ? ["Arbeidsmiljøet gjorde det urimelig å bli i jobben"] : []), "Det var ikke rimelig å kreve at søkeren ble i jobben"] : ["Det er ikke vist at noen plikt er brutt", "Det som skjedde, var det ikke mulig å styre", "Bruddet var for lite til at noen kan bebreides"];
    const noWhy = move ? ["Det er ikke vist at partneren fikk jobb et annet sted i landet", "Vilkårene i unntaket for flytting er ikke oppfylt, og det var mulig å vente med å si opp"] : own ? [...(f.quitWhy === "miljo_udok" ? ["Grunnen er ikke dokumentert"] : f.quitWhy === "annet" ? ["Ønsket om å gjøre noe annet er ikke en rimelig grunn"] : ["Legeerklæringen viser ikke at det var nødvendig å slutte"]), "Det var mulig å bli i jobben til en ny var på plass", "Det var mulig å løse problemet uten å si opp"] : ["Bruddet er dokumentert og kunne vært unngått", "Det var gitt advarsel før oppsigelsen", ...(f.quitWhy === "erkjent" ? ["Det er enighet om hva som skjedde"] : [])];
    return {
      text: (own ? "Hadde søkeren rimelig grunn til å si opp?" : "Kan søkeren bebreides for at jobben tok slutt?") + " Svarer du at søkeren selv må ta ansvaret, blir det " + SANCTION + " uker uten dagpenger. " + (never ? "Denne søkeren får da ingen dagpenger i det hele tatt, fordi retten tar slutt " + day(ageEnd(c)) + ", ut måneden søkeren fyller 67 år." : "For denne søkeren er det om lag " + kr(lost) + " før skatt. Ukene regnes også som brukt, så det blir " + (left - SANCTION) + " uker igjen av " + left + "."),
      for: pro, against: con,
      options: [
        { value: "grunn", label: own ? "Ja, søkeren hadde rimelig grunn" : "Nei, søkeren kan ikke bebreides", result: "yes", text: own ? "Saksbehandler mener at søkeren hadde rimelig grunn til å si opp." : "Saksbehandler mener at søkeren ikke kan bebreides.", reasons: yesWhy },
        { value: "ansvar", label: own ? "Nei, søkeren hadde ikke rimelig grunn" : "Ja, søkeren kan bebreides", result: "no", text: "Saksbehandler mener at " + (own ? "søkeren ikke hadde rimelig grunn til å si opp." : "søkeren kan bebreides for at jobben tok slutt.") + " Dagpengene starter etter " + SANCTION + " uker.", reasons: noWhy }
      ]
    };
  };

  /* ---------- steps ---------- */
  const steps = [
    { id: "start", title: "Fra hvilken dag kan søkeren få dagpenger?", rules: ["SOKNAD", "NAVFRIST", "VALG"],
      run: (c) => {
        const f = c.f;
        if (!f.applied || !f.registered || !f.payEnd || f.applied > TODAY || f.registered > TODAY) {
          return { result: "missing", text: !f.registered ? "Søkeren er ikke registrert som arbeidssøker. Dagpenger kan tidligst gis fra den dagen det er gjort." : "En av datoene mangler eller ligger fram i tid.", rules: ["SOKNAD", "NAVFRIST", "REELL"] };
        }
        const real = latest([f.applied, f.registered, addDays(f.payEnd, 1)]);
        if (real < FIRST || real > LAST) return { result: "missing", text: "Dagpengene ville startet " + day(real) + ". Prototypen har bare satser for " + day(FIRST) + " til " + day(LAST) + ". Datoene må sjekkes." };
        const early = daysBetween(f.applied, f.payEnd);
        if (early > 14) {
          return { result: "ask", text: "Søknaden kom " + early + " dager før siste dag med lønn.", question: {
            text: "Søknaden kom " + early + " dager før siste dag med lønn. Er det innenfor «rimelig tid»?",
            for: [{ text: "Datoen for siste lønn er kjent, så det er klart når dagpengene kan starte.", rules: ["SOKNAD"] }, { text: "Forskriften setter ingen fast grense i dager.", rules: ["SOKNAD"] }],
            against: [{ text: "Nav råder søkere til å søke to uker før siste dag med lønn. Dette er " + (early - 14) + " dager tidligere.", rules: ["NAVFRIST"] }, { text: "Mye kan endre seg før " + day(real) + ", for eksempel lønn og ny jobb.", rules: ["SOKNAD"] }],
            options: [
              { value: "ja", label: "Ja, søknaden kan brukes", result: "yes", text: "Saksbehandler har godtatt den tidlige søknaden. Dagpengene kan starte " + day(real) + ".", reasons: ["Datoen for siste lønn er sikker", "Det er få dager mer enn det Nav råder til"] },
              { value: "nei", label: "Nei, søkeren må søke på nytt senere", result: "no", text: "Saksbehandler mener at søknaden kom for tidlig.", reasons: ["Det er for lenge til jobben tar slutt", "Opplysningene om lønn kan endre seg mye", "Datoen for siste lønn er usikker"] }
            ] } };
        }
        const lost = daysBetween(addDays(f.payEnd, 1), real);
        return { result: "yes", text: "Dagpengene kan starte " + day(real) + ". Da har søkeren søkt, er registrert og har ikke lenger krav på lønn." + (lost > 0 ? " Det er " + lost + (lost === 1 ? " dag" : " dager") + " etter at lønnen tok slutt." : ""), calc: ["Søknad: " + day(f.applied), "Registrert: " + day(f.registered), "Første dag uten lønn: " + day(addDays(f.payEnd, 1))], set: { start: real } };
      } },
    { id: "stay", title: "Er søkeren i Norge, og får hen andre ytelser?", rules: ["OPPHOLD", "ANDRE"],
      run: (c) => {
        if (c.f.situation === "utland") return { result: "no", text: "Søkeren er i utlandet. Hovedregelen er at det ikke gir rett til dagpenger. Det finnes unntak, og en saksbehandler må sjekke dem før avslaget sendes.", rules: ["OPPHOLD"] };
        if (c.f.situation === "ytelse") return { result: "ask", text: "Søkeren får en annen ytelse.", rules: ["ANDRE"], question: {
          text: "Dekker den andre ytelsen det samme tapet av lønn i den samme tiden? Må ytelsen trekkes fra i dagpengene, stopper prototypen her. Da må saken regnes ut på vanlig måte.",
          for: [{ text: "Den som har rett til to ytelser for det samme tapet, kan velge. Spør søkeren hva hen vil ha.", rules: ["ANDRE"] }, { text: "Er det alderspensjon, hindrer den ikke dagpenger.", rules: ["ANDRE"] }],
          against: [{ text: "Det er bare mulig å få én ytelse for det samme tapet i den samme tiden.", rules: ["ANDRE"] }],
          options: [
            { value: "fri", label: "Ytelsen hindrer ikke dagpenger", result: "yes", text: "Saksbehandler har sjekket den andre ytelsen. Den hindrer ikke dagpenger.", reasons: ["Ytelsen dekker et annet tap", "Dagpenger er valgt, og den andre ytelsen stanses", "Ytelsen gjelder en annen tid"] },
            { value: "stopp", label: "Ytelsen dekker det samme tapet, og søkeren har valgt den", result: "no", text: "Søkeren har en annen ytelse for det samme tapet.", reasons: ["Den andre ytelsen er valgt", "Ytelsen dekker hele tapet i den samme tiden"] }
          ] } };
        return { result: "yes", text: "Søkeren er i Norge og får ingen andre ytelser." };
      } },
    { id: "age", title: "Er søkeren under aldersgrensen?", rules: ["ALDER"], fixed: true,
      run: (c) => {
        const b = c.f.birth, s = startOf(c); if (!b || b > TODAY) return { result: "missing", text: "Fødselsdatoen mangler eller er feil." };
        const end = ageEnd(c), ok = s <= end;
        return { result: ok ? "yes" : "no", text: ok ? "Søkeren er " + ageAt(b, s) + " år. Retten til dagpenger varer til " + day(end) + " hvis den ikke er brukt opp før." : "Retten til dagpenger tok slutt " + day(end) + ", ut måneden søkeren fylte 67 år.", set: { ageEnd: end } };
      } },
    { id: "loss", title: "Har søkeren mistet minst halve arbeidstiden?", rules: ["TAP"], fixed: true,
      run: (c) => {
        const f = c.f; if (!isNum(f.hoursBefore) || f.hoursBefore <= 0 || !isNum(f.hoursNow)) return { result: "missing", text: "Vi vet ikke hvor mye søkeren jobbet før, eller hvor mye hen jobber nå." };
        const h = hoursOf(c), ok = h.loss >= 50;
        return { result: ok ? "yes" : "no", text: "Arbeidstiden er kuttet med " + pct(h.loss) + ". Kravet er minst 50 prosent.", calc: [(f.hoursBefore > 40 ? "Vanlig arbeidstid settes til høyst 40 timer. " : "") + "(" + hrs(h.before) + " − " + hrs(h.now) + ") / " + hrs(h.before) + " timer = " + pct(h.loss)], set: { loss: Math.round(h.loss * 100) / 100 } };
      } },
    { id: "income", title: "Har søkeren tjent nok?", rules: ["INNTEKT", "G", "MANEDER"], fixed: true,
      run: (c) => {
        const f = c.f; if (![f.year1, f.year2, f.year3].every(isNum)) return { result: "missing", text: "Lønnen mangler for ett eller flere år." };
        const i = incomeOf(c), last = lastMonth(startOf(c));
        return { result: i.ok ? "yes" : "no", text: i.ok ? "Søkeren har tjent nok " + (i.a >= 1.5 * G ? "de siste 12 månedene." : "de siste 36 månedene.") : "Søkeren har tjent for lite både de siste 12 og de siste 36 månedene.", calc: ["Siste måned som teller: " + monthName(last), "Siste 12 måneder: " + kr(i.a) + ". Kravet er 1,5 × " + kr(G) + " = " + kr(1.5 * G), "Siste 36 måneder: " + kr(i.b) + ". Kravet er 3 × " + kr(G) + " = " + kr(3 * G)], set: { incomeOk: i.ok } };
      } },
    { id: "seeker", title: "Er søkeren reell arbeidssøker?", rules: ["REELL", "NAVREELL"],
      run: (c) => {
        const f = c.f, age = f.birth ? ageAt(f.birth, startOf(c)) : 0;
        if (f.limit === "ingen") return { result: "yes", text: "Søkeren er registrert, er frisk nok til å jobbe og sier ja til arbeidsmarkedstiltak og alle slags jobber, på heltid og deltid, i hele Norge.", rules: ["REELL"] };
        if (f.limit === "steder" && age <= 60) return { result: "no", text: "Søkeren vil bare ta jobb nær hjemmet, og har ikke oppgitt noen grunn. Da er ikke kravet oppfylt. En saksbehandler bør spørre om grunnen før avslaget sendes." };
        return { result: "ask", text: "Søkeren vil bare ta jobb nær hjemmet. Et menneske må vurdere grunnen.", question: seekerQuestion(c) };
      } },
    { id: "blame", title: "Mistet søkeren jobben uten egen skyld?", rules: ["SANKSJON", "NAVGRUNN"], goOn: true,
      run: (c) => {
        const f = c.f;
        if (f.endReason === "nedbemanning") return { result: "yes", text: "Arbeidsgiver sa opp søkeren fordi det var for lite arbeid. Det kan ikke søkeren lastes for.", rules: ["SANKSJON"] };
        if (f.endReason === "tidsavtale") return { result: "yes", text: "Den midlertidige jobben gikk ut som avtalt.", rules: ["SANKSJON"] };
        if (stale(c)) return { result: "yes", text: "Det er mer enn seks måneder siden søkeren hadde krav på lønn. Da kan ikke grunnen til at jobben tok slutt, brukes mot søkeren.", rules: ["SANKSJON", "VALG"] };
        if (f.endReason === "flytting") return c.f.limit !== "ingen" && c.r.seeker === "yes" ? { result: "yes", text: "Søkeren sa opp for å flytte dit partneren fikk jobb, og er godtatt som reell arbeidssøker etter unntaket i § 4-5. Da skal det ikke gis noen periode uten dagpenger.", rules: ["SANKSJON", "REELL"] } : { result: "ask", text: "Søkeren sa opp for å flytte dit partneren fikk jobb. Loven har et unntak for dette, men det har et vilkår som må vurderes.", question: blameQuestion(c), rules: ["SANKSJON", "REELL"] };
        if (f.endReason === "ukjent" || needsStory(c)) return { result: "missing", text: f.endReason === "ukjent" ? "Vi vet ikke hvorfor jobben tok slutt." : "Søkeren har ikke fått fortalt sin side av saken.", rules: ["SANKSJON"] };
        return { result: "ask", text: (f.endReason === "egen" ? "Søkeren sa opp selv." : "Arbeidsgiver viser til brudd på plikter.") + " Et menneske må vurdere grunnen.", question: blameQuestion(c) };
      } },
    { id: "base", title: "Hvilken inntekt regnes dagpengene ut fra?", rules: ["GRUNNLAG", "G", "VALG"], fixed: true,
      run: (c) => {
        const b = baseOf(c), f = c.f, line = (i, t) => t + ": " + kr(pos(f["year" + (i + 1)])) + " blir " + kr(b.y[i].raw) + " med dagens grunnbeløp" + (b.y[i].raw > 6 * G ? ", men bare " + kr(6 * G) + " teller" : "");
        return { result: "info", text: "Grunnlaget er " + kr(b.base) + ". " + (b.by === "12" ? "Lønnen de siste 12 månedene gir mest." : "Snittet for de siste 36 månedene gir mest.") + (b.capped ? " Lønn over " + kr(6 * G) + " i året er ikke regnet med." : ""), calc: ["Månedene som teller, slutter med " + monthName(b.last), line(0, "Siste 12 måneder"), line(1, "Året før"), line(2, "Året før det igjen"), "Snitt for tre år: " + kr(b.avg)], set: { base: Math.round(b.base), by: b.by } };
      } },
    { id: "rate", title: "Hvor mye får søkeren per dag?", rules: ["SATS", "BARN", "RUNDT", "VALG"], fixed: true,
      run: (c) => {
        if (!isNum(c.f.children)) return { result: "missing", text: "Vi vet ikke hvor mange barn søkeren forsørger." };
        const r = rateOf(c), n = Math.floor(pos(c.f.children));
        return { result: "info", text: "Søkeren får " + kr(r.total) + " per dag, fem dager i uka, før skatt." + (r.limited ? " Barnetillegget er kuttet, fordi summen ikke kan bli mer enn 90 prosent av grunnlaget." : ""), calc: [kr(r.base) + " × 0,0024 = " + kr(r.rate), n + " barn × " + r.per + " kr = " + kr(r.child), "Tak: 90 prosent av " + kr(r.base) + " / 260 dager = " + kr(r.cap), "Per uke: 5 × " + kr(r.total) + " = " + kr(5 * r.total)], set: { rate: r.rate, child: r.child, total: r.total } };
      } },
    { id: "graded", title: "Skal dagpengene kuttes fordi søkeren jobber noe?", rules: ["GRADERT"], fixed: true,
      when: (c) => pos(c.f.hoursNow) > 0, skipText: "Søkeren jobber ikke nå. Dagpengene blir ikke kuttet.",
      run: (c) => { const h = hoursOf(c), w = Math.round((5 * rateOf(c).total * h.loss) / 100); return { result: "info", text: "Med " + hrs(h.now) + " timer jobb i uka blir det om lag " + kr(w) + " i uka. Beløpet følger timene på hvert meldekort.", calc: ["5 × " + kr(rateOf(c).total) + " × " + pct(h.loss) + " = " + kr(w)], set: { week: w } }; } },
    { id: "own", title: "Hvor stor er egenandelen?", rules: ["EGENANDEL"], fixed: true,
      run: (c) => { const t = rateOf(c).total; return { result: "info", text: "Egenandelen er " + kr(3 * t) + ". Den trekkes fra de første utbetalingene.", calc: ["3 × " + kr(t) + " = " + kr(3 * t)], set: { own: 3 * t } }; } },
    { id: "length", title: "Hvor lenge kan søkeren få dagpenger?", rules: ["UKER", "G"], fixed: true,
      run: (c) => {
        const l = lengthOf(c), i = incomeOf(c);
        return { result: "info", text: "Søkeren kan få dagpenger i opptil " + l.left + " uker." + (l.left < l.full ? " De " + SANCTION + " ukene uten dagpenger er trukket fra " + l.full + "." : ""), calc: ["2 × " + kr(G) + " = " + kr(2 * G), "Siste 12 måneder: " + kr(i.a), "Snitt per år siste 36 måneder: " + kr(i.b / 3)], set: { weeks: l.full, left: l.left } };
      } }
  ];

  /* ---------- outcome ---------- */
  const outcome = (c, run) => {
    if (run.status === "ask") return { title: "En saksbehandler må svare før saken går videre", lines: [] };
    if (run.status === "missing") return { title: "Vi trenger mer fra deg", lines: lacks(c).map((m, i) => ({ label: "Mangler " + (i + 1), value: m.text, rules: m.rules })) };
    if (run.status === "refused") {
      const s = run.steps.find((x) => x.result === "no" && x.id !== "blame");
      return { title: "Du får ikke dagpenger", lines: [{ label: "Kravet som ikke er oppfylt", value: s.id === "start" ? "Søknaden må være sendt i rett tid" : s.id === "stay" && s.answer ? rules.ANDRE.title : s.id === "stay" && s.overridden ? "Opphold i Norge og andre ytelser" : rules[s.rules[0]].title, rules: s.rules }] };
    }
    if (waitsTooLong(c)) return { title: "Du får ingen dagpenger utbetalt", lines: [{ label: "De " + SANCTION + " ukene uten dagpenger varer til", value: day(addDays(firstPaid(c), -1)), rules: ["SANKSJON"] }, { label: "Retten til dagpenger varer til", value: day(ageEnd(c)), rules: ["ALDER"] }], partial: true };
    const r = rateOf(c), l = lengthOf(c), lines = [
      { label: sanctioned(c) ? "Første dag med dagpenger" : "Dagpenger fra", value: day(firstPaid(c)), rules: sanctioned(c) ? ["SANKSJON"] : ["SOKNAD"] },
      { label: pos(c.f.hoursNow) > 0 ? "Full sats per dag, før skatt. Kuttes for timene du jobber" : "Per dag, fem dager i uka, før skatt", value: kr(r.total), rules: ["SATS", "RUNDT"] },
      { label: "Av dette er barnetillegg", value: kr(r.total - Math.min(r.rate, r.total)), rules: ["BARN"] },
      { label: "Egenandel", value: kr(3 * r.total), rules: ["EGENANDEL"] },
      { label: "Lengst mulig tid", value: l.left + " uker", rules: ["UKER"] }
    ];
    return { title: sanctioned(c) ? "Du får dagpenger, men først etter " + SANCTION + " uker" : "Du får dagpenger", lines, partial: sanctioned(c) };
  };

  /* ---------- letter ---------- */
  const humanParts = (run) => {
    const names = { start: "datoen dagpengene starter", stay: "opphold og andre ytelser", age: "alderen din", loss: "arbeidstiden din", income: "lønnen din", seeker: "hvor du kan ta jobb", blame: "hvorfor jobben tok slutt" };
    return run.steps.filter((s) => s.answer || s.overridden).map((s) => {
      const why = (s.answer || s.overridden).reason;
      return { head: "Et menneske har vurdert dette", text: "En saksbehandler har vurdert " + names[s.id] + (s.overridden ? ", og har kommet til noe annet enn systemet." : ".") + (why ? " Begrunnelsen er: " + why.replace(/\.$/, "") + "." : ""), rules: s.rules };
    });
  };
  const closing = (alone) => [
    ...(alone ? [{ head: "Et system har avgjort søknaden", text: "Et system har avgjort søknaden din etter faste regler. Ingen saksbehandler har sett på den. Du har rett til at et menneske vurderer avgjørelsen. Ta kontakt med oss hvis du ønsker det.", rules: ["AUTO"] }] : []),
    { head: "Er du uenig?", text: "Du kan klage. Fristen er seks uker fra du fikk dette brevet. Send klagen til Nav-enheten som har skrevet vedtaket, eller si fra muntlig. Fortell hva du mener er feil. Er vi fortsatt uenige, går saken videre til Nav klageinstans. Får du ikke medhold der, kan du anke til Trygderetten. Du må ha både klaget og anket før du kan gå til domstolene.", rules: ["KLAGE"] },
    { head: "Du kan se papirene", text: "Du har rett til å se dokumentene i saken din. Der står også hver regel som er brukt, og hvilke opplysninger vi har bygget på.", rules: ["INNSYN"] }
  ];
  const refusal = {
    start: (c) => ({ text: "Søknaden din kom lenge før siste dag med lønn. " + (daysBetween(TODAY, c.f.payEnd) > 14 ? "Søk på nytt når det er om lag to uker igjen til siste dag med lønn. Søker du senest den dagen lønnen tar slutt, taper du ingen dager." : "Søk på nytt med en gang. Du kan tidligst få dagpenger fra den dagen du sender den nye søknaden."), rules: ["SOKNAD", "NAVFRIST"] }),
    stay: (c) => (c.f.situation === "utland" ? { text: "Du må være i Norge for å få dagpenger. Du har opplyst at du er i utlandet. Det finnes noen unntak, blant annet for den som bor i et annet EØS-land. Mener du at et unntak gjelder for deg, må du si fra.", rules: ["OPPHOLD"] } : { text: "Du kan ikke få dagpenger sammen med en annen ytelse for det samme tapet av lønn. Endrer det seg, kan du søke på nytt.", rules: ["ANDRE"] }),
    age: (c) => ({ text: "Du kan få dagpenger ut den måneden du fyller 67 år. " + (startOf(c) > ageEnd(c) ? "For deg var det " + day(ageEnd(c)) + ". " : "") + "Fra 67 år kan du ha rett til alderspensjon. Vi kan hjelpe deg med å søke.", rules: ["ALDER"] }),
    loss: (c) => { const h = hoursOf(c); return { text: "Arbeidstiden din må være kuttet med minst 50 prosent. Du jobbet " + hrs(h.before) + " timer i uka før, og " + hrs(h.now) + " timer nå. Det er et kutt på " + pct(h.loss) + ". Får du færre timer, kan du søke på nytt.", rules: ["TAP"] }; },
    income: (c) => { const i = incomeOf(c); return { text: "For å få dagpenger må du ha tjent minst " + kr(1.5 * G) + " de siste 12 månedene, eller minst " + kr(3 * G) + " til sammen de siste 36 månedene. Du har tjent " + kr(i.a) + " de siste 12 månedene, og " + kr(i.b) + " de siste 36. Vi har regnet til og med " + monthName(lastMonth(startOf(c))) + ".", rules: ["INNTEKT", "G", "MANEDER"] }; },
    seeker: () => ({ text: "Den som får dagpenger, må som hovedregel kunne ta jobb hvor som helst i Norge. Du har sagt at du bare kan ta jobb nær hjemmet. Det kan godtas hvis alder, helse, omsorg for små barn eller pleie av nær familie gjør det nødvendig. Har du en slik grunn som vi ikke kjenner til, vil vi gjerne vite om det.", rules: ["REELL", "NAVREELL"] })
  };
  const letter = (c, run) => {
    if (run.status === "missing") {
      const list = lacks(c), until = day(addDays(TODAY, 14));
      const parts = [{ text: "Takk for søknaden om dagpenger. Vi mangler noe før vi kan avgjøre den. Svar oss innen " + until + ".", rules: ["NAVFRIST"] }];
      list.forEach((m, i) => parts.push({ head: "Dette trenger vi (" + (i + 1) + " av " + list.length + ")", text: m.text, rules: m.rules }));
      if (!list.length) parts.push({ head: "Dette trenger vi", text: "Datoene i søknaden henger ikke sammen. Sjekk når du sendte søknaden, når du registrerte deg, og når du sist hadde krav på lønn.", rules: ["SOKNAD"] });
      parts.push({ head: "Får du ikke tak i det?", text: "Ta kontakt før fristen, så finner vi ut av det sammen. Hører vi ikke fra deg, må vi avgjøre søknaden med det vi har. Da kan du få avslag.", rules: ["NAVFRIST"] });
      if (c.f.registered) parts.push({ head: "Send meldekort mens du venter", text: "Send meldekort hver 14. dag, også mens saken venter. Sender du dem for sent, kan du tape penger.", rules: ["NAVFRIST"] });
      else parts.push({ head: "Send meldekort når du er registrert", text: "Når du har registrert deg som arbeidssøker, må du sende meldekort hver 14. dag, også mens saken venter. Sender du dem for sent, kan du tape penger.", rules: ["NAVFRIST"] });
      return { title: "Vi trenger mer fra deg om dagpenger", parts };
    }
    if (run.status === "refused") {
      const s = run.steps.find((x) => x.result === "no" && x.id !== "blame"), human = humanParts(run);
      /* When a person has overruled the system, the figures alone do not explain the refusal, so the person's reason comes first. */
      const parts = [{ text: "Du har søkt om dagpenger. Vi har avslått søknaden. Vi vet at dette kan være en vanskelig beskjed å få. Her forklarer vi hvorfor, og hva du kan gjøre nå.", rules: s.rules }];
      if (s.overridden) parts.push(...human, { head: "Hva regelen sier", text: s.id === "stay" ? rules.OPPHOLD.says + " " + rules.ANDRE.says : rules[s.rules[0]].says + (s.id === "start" ? " Du kan søke på nytt. Du kan tidligst få dagpenger fra den dagen du sender den nye søknaden." : ""), rules: s.id === "stay" ? ["OPPHOLD", "ANDRE"] : s.id === "start" ? ["SOKNAD", "NAVFRIST"] : [s.rules[0]] });
      else parts.push(Object.assign({ head: "Hvorfor du får avslag" }, refusal[s.id](c)), ...human);
      if (s.id === "income") parts.push({ head: "Sjekk at tallene stemmer", text: "Mangler det lønn fra en jobb? Eller har du fått foreldrepenger, svangerskapspenger eller sykepenger på grunn av svangerskap? Det regnes med. Si fra, så ser vi på saken på nytt. Får du mer lønn senere, kan du også søke på nytt. Da regner vi med de nye månedene.", rules: ["INNTEKT"] });
      parts.push({ head: "Trenger du penger nå?", text: "Har du ikke nok til mat, husleie og andre nødvendige ting, kan du ha rett til økonomisk sosialhjelp. Ta kontakt med Nav-kontoret der du bor. Du kan også få hjelp til å finne jobb, selv om du ikke får dagpenger.", rules: ["SOSIAL"] }, ...closing(false));
      return { title: "Vedtak om dagpenger: avslag", parts };
    }
    const f = c.f, r = rateOf(c), l = lengthOf(c), b = baseOf(c), h = hoursOf(c), n = Math.floor(pos(f.children)), s = startOf(c), wait = sanctioned(c), parts = [];
    const flipped = (id) => run.steps.some((x) => x.id === id && x.overridden);
    const sum = h.now > 0 ? "Full sats er " + kr(r.total) + " per dag, fem dager i uka, før skatt. Du jobber noe nå, og får derfor mindre enn full sats." : "Du får " + kr(r.total) + " per dag, fem dager i uka. Det er " + kr(5 * r.total) + " i uka før skatt.";
    if (waitsTooLong(c)) parts.push({ text: "Du fyller kravene for dagpenger, men du får ingen dagpenger utbetalt. Du må vente i " + SANCTION + " uker, til og med " + day(addDays(firstPaid(c), -1)) + ". Retten din tar slutt før det, " + day(ageEnd(c)) + ", ut måneden du fyller 67 år. Fra 67 år kan du ha rett til alderspensjon. Vi kan hjelpe deg med å søke.", rules: ["SANKSJON", "ALDER"] });
    else if (wait) parts.push({ text: "Du har rett til dagpenger, men du får ikke penger de første " + SANCTION + " ukene. Ukene regnes fra " + day(s) + ". Den første dagen du kan få dagpenger for, er " + day(firstPaid(c)) + ". " + sum, rules: ["SANKSJON", "SATS"] });
    else parts.push({ text: "Du får dagpenger fra " + day(s) + ". " + sum, rules: ["SOKNAD", "SATS"] });
    if (wait) parts.push({ head: "Hvorfor du må vente", text: (f.endReason === "forhold" ? "Arbeidsgiveren din sa deg opp og viste til brudd på plikter. Den som blir oppsagt for noe hen kan bebreides for, får dagpenger først etter " + SANCTION + " uker." : f.endReason === "egen" ? "Du sa opp jobben selv. Den som sier opp uten rimelig grunn, får dagpenger først etter " + SANCTION + " uker." + (f.quitWhy === "miljo_udok" ? " Du har fortalt om mobbing eller trakassering. Det kan være en rimelig grunn. Har du noe som viser det, eller vet du om noen som så det, bør du sende det til oss. Da ser vi på saken på nytt." : "") : f.endReason === "flytting" ? "Du sa opp for å flytte dit partneren din fikk jobb. Loven har et unntak for dette, men vi mener at det ikke gjelder for deg. Da får du dagpenger først etter " + SANCTION + " uker. Har du noe som viser hvorfor du måtte flytte, bør du sende det til oss." : "Den som selv er skyld i at jobben tok slutt, får dagpenger først etter " + SANCTION + " uker."), rules: ["SANKSJON", "NAVGRUNN"] });
    parts.push(...humanParts(run));
    if (waitsTooLong(c)) return { title: "Vedtak om dagpenger", parts: parts.concat({ head: "Trenger du penger nå?", text: "Har du ikke nok til mat, husleie og andre nødvendige ting, kan du ha rett til økonomisk sosialhjelp. Ta kontakt med Nav-kontoret der du bor.", rules: ["SOSIAL"] }, closing(false)) };
    /* A figure that a person has set aside must not be given as the reason for a yes. */
    parts.push({ head: "Hvorfor du har rett til dagpenger", text: (flipped("loss") ? "Arbeidstiden må være kuttet med minst 50 prosent. En saksbehandler har kommet til at du oppfyller det." : "Arbeidstiden din er kuttet med " + pct(h.loss) + ", og kravet er minst 50 prosent.") + " " + (flipped("income") ? "Du må ha tjent minst " + kr(1.5 * G) + " de siste 12 månedene, eller minst " + kr(3 * G) + " de siste 36. En saksbehandler har kommet til at du oppfyller det." : incomeOf(c).a >= 1.5 * G ? "Du har tjent " + kr(incomeOf(c).a) + " de siste 12 månedene, og kravet er " + kr(1.5 * G) + "." : "Du har tjent " + kr(incomeOf(c).b) + " de siste 36 månedene, og kravet er " + kr(3 * G) + ".") + (f.limit === "ingen" ? " Du er registrert som arbeidssøker og kan ta jobb i hele landet." : " Du er registrert som arbeidssøker."), rules: ["TAP", "INNTEKT", "REELL"] });
    const late = f.payEnd ? daysBetween(addDays(f.payEnd, 1), s) : 0;
    if (late > 0) parts.push({ head: "Hvorfor vi starter " + day(s), text: "Lønnen din tok slutt " + day(f.payEnd) + ". Dagpenger kan ikke gis for dagene før du både hadde søkt og registrert deg som arbeidssøker.", rules: ["SOKNAD", "NAVFRIST"] });
    parts.push({ head: "Slik har vi regnet", text: (b.by === "12" ? "Vi har brukt lønnen din de siste 12 månedene." : "Vi har brukt snittet av lønnen din de siste 36 månedene, fordi det gir deg mest.") + " Eldre lønn er justert opp til dagens nivå. Da blir grunnlaget " + kr(r.base) + ". " + (b.capped ? "Lønn over " + kr(6 * G) + " i året regnes ikke med. " : "") + "Du får 2,4 promille av dette per dag, som er " + kr(r.rate) + "." + (n > 0 ? " I tillegg får du " + r.per + " kr per dag for hvert barn. For " + n + " barn blir det " + kr(r.child) + "." : "") + (r.limited ? " Summen kan ikke bli mer enn 90 prosent av grunnlaget, så du får " + kr(r.total) + "." : "") + (n > 0 && r.per === 38 && !r.limited ? " Fra 1. januar 2027 går barnetillegget opp til 39 kr." : "") + (flipped("income") ? " Beløpet er regnet ut fra lønnen vi har registrert. Er den feil, må den rettes, og da regner vi på nytt." : ""), rules: ["GRUNNLAG", "SATS", "BARN", "RUNDT"] });
    if (h.now > 0) parts.push({ head: "Når du jobber samtidig", text: "Du jobber noe nå. Da får du dagpenger bare for den delen av arbeidstiden du har mistet." + (flipped("loss") ? " Vi regner det ut fra timene på hvert meldekort." : " Med " + hrs(h.now) + " timer i uka blir det om lag " + kr((5 * r.total * h.loss) / 100) + " i uka."), rules: ["GRADERT"] });
    parts.push({ head: "Hvor lenge du kan få dagpenger", text: "Du kan få dagpenger i opptil " + l.left + " uker." + (wait ? " De " + SANCTION + " ukene du venter, er regnet som brukt." : "") + (f.birth && !flipped("age") && ageEnd(c) < addDays(s, l.full * 7) ? " Dagpengene stopper likevel " + day(ageEnd(c)) + ", ut måneden du fyller 67 år." : ""), rules: ["UKER", "ALDER"] });
    parts.push({ head: "Hva som skjer nå", text: (wait ? "Du må være registrert som arbeidssøker og sende meldekort hver 14. dag, også i ukene du venter. " : "Send meldekort hver 14. dag. Pengene kommer etter at du har sendt det. ") + "Vi trekker en egenandel på " + kr(3 * r.total) + " fra de første utbetalingene. Det er tre dager med dagpenger. Si fra med en gang hvis du får jobb, blir syk eller skal reise ut av landet.", rules: ["EGENANDEL", "NAVFRIST"] });
    return { title: "Vedtak om dagpenger", parts: parts.concat(closing(run.alone)) };
  };

  /* ---------- cases ---------- */
  const A = { applied: "2026-11-25", registered: "2026-11-25", payEnd: "2026-11-30", birth: "1984-03-12", situation: "norge", hoursBefore: 37.5, hoursNow: 0, year1: 540000, year2: 510000, year3: 480000, limit: "ingen", endReason: "nedbemanning", quitWhy: "ikke", children: 2 };
  const cases = [
    { id: "a", title: "Klar sak", story: "Søkeren ble oppsagt fordi det var for lite arbeid på jobben. Hen søkte i tide, har tjent nok og kan ta jobb i hele landet.", facts: A },
    { id: "b", title: "Sa opp selv", story: "Søkeren sa opp og forteller om mobbing på jobben, men har ikke lagt ved noe som viser det. Et menneske må vurdere om grunnen var god nok.", facts: Object.assign({}, A, { applied: "2026-12-10", registered: "2026-12-10", birth: "1991-08-20", year1: 432000, year2: 420000, year3: 400000, endReason: "egen", quitWhy: "miljo_udok", children: 1 }) },
    { id: "c", title: "Noe mangler", story: "Søkeren har sendt søknad, men har ikke registrert seg som arbeidssøker. Grunnen til at jobben tok slutt, mangler også.", facts: Object.assign({}, A, { applied: "2026-12-14", registered: null, payEnd: "2026-12-11", birth: "1978-01-30", year1: 465000, year2: 450000, year3: 430000, endReason: "ukjent", children: 0 }) },
    { id: "d", title: "Har tjent for lite", story: "Søkeren er ung og har hatt en midlertidig deltidsjobb. Lønnen er litt under grensen, og hen får avslag.", facts: Object.assign({}, A, { applied: "2026-12-16", registered: "2026-12-16", payEnd: "2026-12-15", birth: "2004-05-09", hoursBefore: 20, year1: 190000, year2: 150000, year3: 0, endReason: "tidsavtale", children: 0 }) }
  ];

  const SERVICE = PROTO.add({
    slug: "dagpenger",
    /* what a letter to the citizen calls the thing a person must judge; a step not named here is never told */
    asks: {"blame": "hvorfor jobben tok slutt", "stay": "om du er i Norge, og om du får andre ytelser", "start": "hvilken dag du kan få dagpenger fra", "seeker": "hvilke jobber du kan ta"}, moreNote: { text: "Send meldekort som vanlig mens du venter. Ellers kan du tape penger.", rules: ["NAVFRIST"] },
    title: "Dagpenger", level: "Stat", body: "Nav",
    lead: "Søkeren har mistet jobben og ber om dagpenger. Prototypen viser hva et system kan regne ut alene, og hvor et menneske må vurdere.",
    auto: { allowed: true, text: "Ja, loven åpner for det. Nav-loven § 4 a lar Nav avgjøre saker uten at et menneske er med. Men systemet kan ikke avgjøre noe som krever skjønn, med mindre svaret er utvilsomt. Søkeren kan kreve at et menneske ser på saken. I prototypen svarer systemet selv på slike krav bare når vi mener at svaret er utvilsomt. Ellers svarer et menneske, og et menneske ser på alle avslag. Det siste er vårt valg. Den nye forvaltningsloven § 11 har også regler om dette, men var ikke satt i kraft 28. desember 2026.", rules: ["AUTO"] },
    rules, fields, steps, outcome, letter, cases,
    about: {
      figures: [
        { value: "258", label: "årsverk behandlet dagpenger i Nav i 2025", source: "Nav, årsrapport 2025, tabell 20", url: "https://www.nav.no/_/en/attachment/inline/b3493af1-037d-4f41-aaa6-631ac4565ca3:5e407ef10e9152cc1d00a940353ce5ab4b9f74e1/%C3%85rsrapport%202025.pdf#page=66" },
        { value: "35 dager", label: "tok en norsk dagpengesak i snitt i 2025. Navs egen norm er 21 dager", source: "Nav, årsrapport 2025, tabell 20", url: "https://www.nav.no/_/en/attachment/inline/b3493af1-037d-4f41-aaa6-631ac4565ca3:5e407ef10e9152cc1d00a940353ce5ab4b9f74e1/%C3%85rsrapport%202025.pdf#page=66" },
        { value: "28 %", label: "av søknadene om dagpenger ble avslått i 2025", source: "Nav, årsrapport 2025, tabell 19", url: "https://www.nav.no/_/en/attachment/inline/b3493af1-037d-4f41-aaa6-631ac4565ca3:5e407ef10e9152cc1d00a940353ce5ab4b9f74e1/%C3%85rsrapport%202025.pdf#page=65" },
        { value: "35 %", label: "av klagene på dagpenger førte til endring da Nav så på saken på nytt i 2025", source: "Nav, årsrapport 2025, tabell 19", url: "https://www.nav.no/_/en/attachment/inline/b3493af1-037d-4f41-aaa6-631ac4565ca3:5e407ef10e9152cc1d00a940353ce5ab4b9f74e1/%C3%85rsrapport%202025.pdf#page=65" }
      ],
      analysis: [
        { text: "For søkeren betyr ventetiden mest. Den som har mistet lønnen, får ingen dagpenger før vedtaket er klart. I en klar sak kan reglene regnes ut med en gang opplysningene er på plass.", rules: ["AUTO"] },
        { text: "Det lønner seg å stoppe feil tidlig. Den som søker uten å registrere seg som arbeidssøker, taper penger for hver dag. Et system kan si fra samme dag, og be om alt som mangler i ett brev.", rules: ["NAVFRIST", "REELL"] },
        { text: "18 uker uten dagpenger koster mer enn mange tror. Ukene regnes også som brukt. Navs side om dagpenger sier ikke dette der den forklarer de 18 ukene. Prototypen viser beløpet og ukene til saksbehandleren før hen svarer.", rules: ["SANKSJON", "UKER"] },
        { text: "Reglene som krever skjønn, handler ofte om helse, omsorg og konflikter på jobben. Der hjelper det lite med et raskere svar hvis søkeren ikke blir hørt. Tid fra klare saker kan brukes på samtaler her.", rules: ["REELL", "SANKSJON"] }
      ],
      alternatives: [
        { title: "Lov: gjør noen skjønnsregler om til faste regler", for: "Flere saker kan avgjøres likt og raskt. Loven kan for eksempel si at en legeerklæring er nok til å unngå de 18 ukene.", against: "Faste regler treffer ikke alle. Noen som i dag får unntak, kan miste det." },
        { title: "Tjeneste: sjekk alt mens folk søker", for: "Søkeren ser med en gang hva som mangler, og blir registrert som arbeidssøker i samme skjema.", against: "Skjemaet blir lengre. De som sliter med digitale tjenester, må få hjelp på en annen måte." },
        { title: "Organisering: egne folk på de vanskelige sakene", for: "De som vurderer grunnen til oppsigelsen, får trening og tid til å ringe søkeren.", against: "Det gir ikke raskere svar i de klare sakene, og det kan bli kø hos de få." }
      ],
      unsure: [
        "Når er en avgjørelse «utvilsom» etter nav-loven § 4 a, og kan systemet da innvilge også der loven krever skjønn?",
        "Gir retten til manuell overprøving noe mer enn klageretten? I forarbeidene (Prop. 135 L (2019–2020), merknaden til § 4 a) knyttes den til tilfeller uten formell klagerett.",
        "Til hvilken dag skal seksmånedersfristen i § 4-10 måles: søknaden, vedtaket eller den dagen sanksjonen starter?",
        "Må søkeren få et eget varsel og mulighet til å uttale seg før det blir satt en sanksjonsperiode?",
        "Hva betyr det at unntaket for flytting i § 4-10 bare gjelder den som er reell arbeidssøker etter § 4-5 andre ledd, når søkeren kan ta jobb i hele landet?",
        "Holder det å si at oppsigelsen skyldtes for lite arbeid, eller må systemet sjekke at arbeidsgiver har oppgitt riktig grunn?",
        "Er fristen den 5. passert på selve fristdagen når systemet velger siste måned som teller etter dagpengeforskriften § 3A-2?"
      ],
      left_out: [
        "Varierende arbeidstid, permitterte, fiskere, folk fra militæret, konkurs, andre EØS-land, utdanning, egen bedrift og den som bare søker deltidsjobb.",
        "Utregning når en annen ytelse skal trekkes fra i dagpengene, og sluttpakker fra arbeidsgiver.",
        "Sykepenger og foreldrepenger i inntekten. Feltene tar bare lønn, men loven regner med noe mer. Barn som bor utenfor EØS, er heller ikke med.",
        "Søkere som har hatt dagpenger før, og 26 uker sanksjon når det skjer flere ganger.",
        "Om søkeren er medlem av folketrygden, og yrker der loven setter kortere arbeidstid enn 40 timer.",
        "Ferietillegg, skatt og utbetaling etter hvert meldekort."
      ],
      solutions: [
        { title: "Automatisk behandling i Nav", text: "Nav skriver at noen søknader om dagpenger blir behandlet automatisk. Om alle ytelsene på siden samlet skriver Nav at systemet i noen tilfeller også gir avslag.", url: "https://www.nav.no/automatisk-behandling" },
        { title: "Navs nye saksbehandlingsløsning for dagpenger", text: "Den første saken i den nye løsningen ble levert i september 2025. Nav skriver et annet sted i årsrapporten (side 65 i filen) at en liten andel av søknadene er automatisert der.", url: "https://www.nav.no/_/en/attachment/inline/b3493af1-037d-4f41-aaa6-631ac4565ca3:5e407ef10e9152cc1d00a940353ce5ab4b9f74e1/%C3%85rsrapport%202025.pdf#page=96" },
        { title: "Navs kalkulator for dagpenger", text: "Alle kan fylle inn lønn og barn og få et anslag. Den gir veiledning, ikke et vedtak.", url: "https://www.nav.no/dagpenger/kalkulator" }
      ]
    }
  });
  if (typeof module === "object") module.exports = { SERVICE, answer: (kind, given) => PROTO.answer(SERVICE, given) };
})();
