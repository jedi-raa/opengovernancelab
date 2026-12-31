/* Norwegian citizenship by application, for an adult. Data and small pure functions; the shared engine runs the steps.
No field holds nationality, country, ethnicity or language background. The applicant's own country never enters the system. */
(() => {
  const PROTO = typeof module === "object" ? require("../saksbehandling/engine.js") : window.PROTO;
  const TODAY = PROTO.TODAY, kr = PROTO.kr, day = PROTO.day;

  /* Income limit: 3 times the average grunnbeløp of 2025, as UDI publishes it (rule incUdi). */
  const G_2025 = 128116, INCOME_LIMIT = 3 * G_2025;
  const REPLY_DAYS = 28;                       // our own choice (rule choice)

  /* ---------- dates and durations ---------- */
  const isDate = (s) => typeof s === "string" && /^\d{4}-\d{2}-\d{2}$/.test(s);
  const num = (n) => (typeof n === "number" && isFinite(n) && n > 0 ? n : 0);
  const addMonths = (iso, n) => {
   const [y, m, d] = iso.split("-").map(Number), at = y * 12 + (m - 1) + n, Y = Math.floor(at / 12), M = at - Y * 12;
   const last = new Date(Date.UTC(Y, M + 1, 0)).getUTCDate();
   return Y + "-" + String(M + 1).padStart(2, "0") + "-" + String(Math.min(d, last)).padStart(2, "0");
  };
  const monthsUntil = (from, to) => {          // whole months only
   const [y, m] = from.split("-").map(Number), [Y, M] = to.split("-").map(Number);
   let n = (Y - y) * 12 + (M - m);
   if (addMonths(from, n) > to) n--;
   return n;
  };
  const span = (months) => {                   // 102 -> "8 år og 6 måneder"
   const y = Math.floor(months / 12), m = months % 12, part = [];
   if (y) part.push(y + " år");
   if (m) part.push(m + (m === 1 ? " måned" : " måneder"));
   return part.join(" og ") || "0 måneder";
  };
  const days = (n) => n + (n === 1 ? " dag" : " dager");

  /* ---------- residence time ---------- */
  const routes = (c) => {
   const list = [{ id: "main", need: 96, window: 132, rule: "main", why: "hovedregelen" }];
   if (c.f.route === "flyktning") list.push({ id: "refugee", need: 84, window: 120, rule: "y16a", why: "regelen for flyktninger" });
   if (num(c.f.income) >= INCOME_LIMIT) list.push({ id: "income", need: 72, window: 120, rule: "y10", why: "regelen for dem som har høy nok inntekt" });
   if (c.f.route === "under18") list.push({ id: "young", need: 60, window: 84, rule: "y11", why: "regelen for dem som kom før de fylte 18 år" });
   return list;
  };
  const counted = (c, r) => Math.max(0, Math.min(monthsUntil(c.f.stayFrom, TODAY), r.window) - num(c.f.deduct));
  const best = (c) => {                        // the shortest demand that is met; if none is met, the shortest demand
   const l = routes(c).sort((a, b) => a.need - b.need);
   return l.find((x) => counted(c, x) >= x.need) || l[0];
  };

  /* ---------- waiting time after a sentence or a fine, forskriften § 5-1 (months) ---------- */
  const TABLE = [[9, 0], [15, 30], [20, 36], [90, 60], [183, 78], [365, 96], [730, 120], [1095, 144]];
  const waiting = (d) => {
   const hit = TABLE.find((x) => d <= x[0]);
   return hit ? hit[1] : 162 + 18 * (Math.min(21, Math.ceil(d / 365)) - 4);   // 4 years gives 13.5 years, then 1.5 more for each year, to 21
  };

  /* ---------- steps that failed, and what a person has said ---------- */
  const CONDITIONS = ["identity", "settled", "permit", "time", "language", "test", "penalty"];
  const failed = (c) => CONDITIONS.filter((id) => c.r[id] === "no");
  const NAMES = { identity: "klarlagt identitet", settled: "bosatt i Norge", permit: "permanent oppholdstillatelse", time: "botid", language: "norsk muntlig", test: "statsborgerprøven", penalty: "karenstid etter straff" };
  const testsPassed = { b1: ["B1", true], b1no: ["B1", false], a2: ["A2", true], low: ["lavere enn A2", true], none: ["", false], school: ["skole", true] };
  const exemptByAge = (c) => c.f.age >= 67;
  const oldRefugee = (c) => c.f.route === "flyktning" && c.f.age >= 55;      // forskriften § 4-1: the demand is A2, not B1

  const once = (list) => [...new Set(list.reduce((a, x) => a.concat(x.rules || []), []))];
  const pt = (text, rules) => ({ text, rules }), part = (head, text, rules) => ({ head, text, rules });
  const opt = (value, label, result, reasons, set) => ({ value, label, result, reasons, set: set || {}, text: "Saksbehandler har svart: " + label + "." });
  const found = (result, rules, text) => ({ result, rules, text });
  const rule = (kind, title, says, quote, ref, url) => ({ kind, title, says, quote, ref, url });

  const RULES = {
   main: rule("lov", "Hovedregelen om norsk statsborgerskap", "Den som fyller alle kravene, har rett til å bli norsk statsborger. Kravene må være oppfylt den dagen saken avgjøres. Unntaket er hensynet til grunnleggende nasjonale interesser og utenrikspolitikk.",
    "Enhver har etter søknad rett til norsk statsborgerskap dersom søkeren på vedtakstidspunktet […] har til sammen åtte års opphold i riket i løpet av de siste elleve årene […] Søkeren har ikke rett til norsk statsborgerskap etter første ledd dersom hensynet til grunnleggende nasjonale interesser eller utenrikspolitiske hensyn taler mot.",
    "statsborgerloven § 7", "https://lovdata.no/lov/2005-06-10-51/§7"),
   id1: rule("forskrift", "Klarlagt identitet: pass", "Søkeren må vise originalt pass eller et annet dokument som er til å stole på. Når dokumentene åpenbart viser rett identitet, er kravet oppfylt.",
    "For å oppfylle kravet til klarlagt identitet må søkeren framlegge originalt pass med tilstrekkelig notoritet […] Kravet til klarlagt identitet anses oppfylt dersom det er åpenbart at de framlagte dokumentene viser søkerens rette identitet.",
    "statsborgerforskriften § 1-1", "https://lovdata.no/forskrift/2006-06-30-756/§1-1"),
   id2: rule("forskrift", "Klarlagt identitet: når pass ikke er mulig", "Er det umulig å skaffe pass, eller utrygt å kontakte hjemlandet, kan det gjøres unntak. Da må det være mer sannsynlig enn ikke at identiteten er riktig.",
    "Kravene til klarlagt identitet kan bare anses oppfylt dersom søkeren framlegger opplysninger som sannsynliggjør søkerens rette identitet. […] et krav om alminnelig sannsynlighetsovervekt.",
    "statsborgerforskriften § 1-2", "https://lovdata.no/forskrift/2006-06-30-756/§1-2"),
   id3: rule("forskrift", "Klarlagt identitet: født her eller kom som barn", "Den som er født i Norge og registrert i Folkeregisteret, har klarlagt identitet. For den som kom som barn og har en forelder med klarlagt identitet, kan identiteten godtas uten pass.",
    "Dersom søkeren er født i riket og har fått sin identitet registrert i folkeregisteret, skal identiteten anses for klarlagt […] har minst én forelder som fyller vilkårene for klarlagt identitet, kan identiteten anses klarlagt",
    "statsborgerforskriften § 1-3", "https://lovdata.no/forskrift/2006-06-30-756/§1-3"),
   settled: rule("forskrift", "Midlertidig opphold i utlandet", "Søkeren kan fortsatt regnes som bosatt i Norge under studier, arbeid i inntil tre år eller medisinsk behandling i utlandet.",
    "Kravet til å forbli bosatt i riket anses oppfylt selv om søkeren skal ta midlertidig opphold i utlandet i forbindelse med studier, arbeidsforhold i inntil tre år eller medisinsk behandling.",
    "statsborgerforskriften § 2-1", "https://lovdata.no/forskrift/2006-06-30-756/§2-1"),
   permit: rule("lov", "Kravene til permanent oppholdstillatelse", "Søkeren må fylle kravene til permanent oppholdstillatelse. Har søkeren tillatelsen allerede, er det enkelt å se. Hvis ikke må kravene prøves ett for ett.",
    "utlendingen har vært selvforsørget de siste tolv månedene. […] En søknad om permanent oppholdstillatelse kan avslås dersom det foreligger tungtveiende, innvandringsregulerende hensyn",
    "utlendingsloven § 62, jf. statsborgerloven § 7 første ledd bokstav d", "https://lovdata.no/lov/2008-05-15-35/§62"),
   y10: rule("lov", "Seks års botid med høy nok inntekt", "Den som har høy nok inntekt, trenger seks års botid av de siste ti årene.",
    "Søkeren må likevel til sammen ha seks års opphold i riket i løpet av de siste ti årene",
    "statsborgerloven § 10", "https://lovdata.no/lov/2005-06-10-51/§10"),
   inc: rule("forskrift", "Hva som er høy nok inntekt", "Inntekten må være minst tre ganger grunnbeløpet i det siste skatteoppgjøret. Skattepliktige ytelser teller med.",
    "har vært sikret midler tilsvarende minst tre ganger grunnbeløpet i folketrygden, gjennom inntekt og ytelser som inngår i alminnelig inntekt i skatteoppgjøret.",
    "statsborgerforskriften § 6-1", "https://lovdata.no/forskrift/2006-06-30-756/§6-1"),
   incUdi: rule("praksis", "Hvilket grunnbeløp UDI bruker", "UDI bruker det gjennomsnittlige grunnbeløpet i skatteåret. For 2025 blir grensen 384 348 kroner. Forskriften sier ikke selv om det er snittet som gjelder.",
    "Det gjennomsnittlige grunnbeløpet i 2025 var 128 116 kroner. Summen av inntektene dine i skatteoppgjøret for 2025 må derfor være minst 3 ganger dette beløpet, altså 384 348 kroner.",
    "UDI, side om tilstrekkelig inntekt, sist endret 5. desember 2025", "https://udi.no/viktige-meldinger/Tilstrekkelig-inntekt-for-kortere-oppholdstid-statsborgerskap/"),
   y11: rule("lov", "Fem års botid for den som kom som barn", "Den som kom til Norge før fylte 18 år, trenger fem års botid av de siste sju årene.",
    "For søkere som ankom riket før de fylte 18 år, […] Søkeren må likevel til sammen ha fem års opphold i riket i løpet av de siste syv årene",
    "statsborgerloven § 11", "https://lovdata.no/lov/2005-06-10-51/§11"),
   y12: rule("lov", "Kortere botid for den som er gift eller samboer med en norsk borger", "Den som bor sammen med en norsk ektefelle eller samboer, trenger fem års botid av de siste ti årene. Botiden og tiden som gift eller samboer må til sammen bli minst sju år.",
    "Søkeren må likevel til sammen ha minst fem års opphold i riket i løpet av de siste ti årene med oppholdstillatelser av minst ett års varighet. […] Oppholdstiden i riket og tiden som gift med en norsk statsborger med felles bopel, må dessuten til sammen utgjøre minst syv år. […] Første ledd gjelder tilsvarende for registrerte partnere og for samboere.",
    "statsborgerloven § 12", "https://lovdata.no/lov/2005-06-10-51/§12"),
   y16a: rule("lov", "Sju års botid for flyktninger", "Den som har oppholdstillatelse som flyktning, trenger sju års botid av de siste ti årene.",
    "For søkere som har fått oppholdstillatelse som flyktning […] Søkeren må likevel til sammen ha syv års opphold i riket i løpet av de siste ti årene",
    "statsborgerloven § 16 a", "https://lovdata.no/lov/2005-06-10-51/§16a"),
   stay: rule("forskrift", "Hva som trekkes fra i botiden", "Er søkeren i utlandet mer enn to måneder i et kalenderår, trekkes hele oppholdet fra. Tid uten tillatelse teller som hovedregel heller ikke.",
    "Tiden fra utløpet av oppholdstillatelse til ny søknad fremmes, medregnes som hovedregel ikke i oppholdstiden. […] Dersom søkerens utenlandsopphold overstiger to måneder, kommer hele utenlandsoppholdet til fradrag ved beregning av oppholdstid.",
    "statsborgerforskriften §§ 3-3 og 3-4", "https://lovdata.no/forskrift/2006-06-30-756/§3-4"),
   lang: rule("lov", "Krav til norsk og statsborgerprøve", "Søkere mellom 18 og 67 år må ha minst B1 i norsk muntlig og ha bestått statsborgerprøven.",
    "Søkere mellom 18 og 67 år skal ha oppnådd minimum nivå B1 på muntlig prøve i norsk og ha bestått statsborgerprøve.",
    "statsborgerloven § 8", "https://lovdata.no/lov/2005-06-10-51/§8"),
   langEx: rule("forskrift", "Unntak fra kravet til norsk", "Karakterer fra norsk skole kan være nok. Helse, eller personlige forutsetninger søkeren ikke har kontroll over, kan gi unntak fra B1. Det samme gjelder den som kom for å søke beskyttelse eller som overføringsflyktning, og som har fylt 55 år. Da kreves som regel A2.",
    "ankom Norge på bakgrunn av søknad om beskyttelse eller som overføringsflyktning og som har fylt 55 år […] særlige helsemessige årsaker, eller personlige forutsetninger som vedkommende ikke har kontroll over, gjør at personen ikke har mulighet til å bestå norskprøve på nivå B1 eller høyere […] må oppnå minimum nivå A2 på muntlig prøve i norsk, med mindre det foreligger tungtveiende årsaker til at vedkommende bør fritas fra språkkravet.",
    "statsborgerforskriften § 4-1", "https://lovdata.no/forskrift/2006-06-30-756/§4-1"),
   testEx: rule("forskrift", "Unntak fra statsborgerprøven", "Karakterer i samfunnsfag kan være nok. Helse, andre tungtveiende årsaker eller personlige forutsetninger søkeren ikke rår over, kan også gi unntak.",
    "standpunktkarakter eller eksamenskarakter 2 eller høyere i samfunnsfag i grunnskolen […] på grunn av særlige helsemessige, andre tungtveiende årsaker, eller personlige forutsetninger som vedkommende ikke rår over, ikke har mulighet til å bestå prøven",
    "statsborgerforskriften § 4-2", "https://lovdata.no/forskrift/2006-06-30-756/§4-2"),
   karens: rule("lov", "Ventetid etter straff (karenstid)", "Den som har fått straff, må vente en fast tid. Tiden regnes fra endelig dom, eller fra dagen boten ble vedtatt. Straff og prøvetid må også være ferdig.",
    "Karenstiden regnes fra den dag endelig dom er avsagt. Ved ilagt forelegg regnes karenstiden fra vedtakelsestidspunktet. […] har ikke rett til norsk statsborgerskap før denne er gjennomført og all prøvetid er utholdt.",
    "statsborgerloven § 9", "https://lovdata.no/lov/2005-06-10-51/§9"),
   table: rule("forskrift", "Tabellen for karenstid", "Forskriften har en tabell med faste tider. For bot, samfunnsstraff og ungdomsstraff brukes den subsidiære fengselsstraffen. For en bot er det dagene i fengsel som gjelder hvis boten ikke blir betalt. Forenklet forelegg gir ikke karenstid.",
    "f.o.m. 10 til og med 15 dager: 2,5 år t.o.m. 20 dager: 3 år t.o.m. 90 dager: 5 år […] ved bot ilagt ved forelegg eller dom, beregnes karenstiden etter tabellen i § 5-1 på grunnlag av den subsidiære fengselsstraffen. […] Ved forenklet forelegg, påtaleunnlatelse, […] beregnes ikke karenstid.",
    "statsborgerforskriften §§ 5-1, 5-2 og 5-7", "https://lovdata.no/forskrift/2006-06-30-756/§5-1"),
   repeat: rule("forskrift", "Karenstid ved flere straffer", "Start med karenstiden som går ut sist. Legg til halvparten av karenstiden for hver av de andre. Samlet tid kan ikke bli mer enn det dobbelte av den første.",
    "Det tas utgangspunkt i den karenstiden som isolert sett utløper sist. Det gis et tillegg på halvparten av den karenstiden som hver av de andre dommene eller foreleggene isolert sett ville gitt. […] Den samlede karenstiden skal ikke overstige det dobbelte av den karenstiden som isolert sett utløper sist.",
    "statsborgerforskriften § 5-6", "https://lovdata.no/forskrift/2006-06-30-756/§5-6"),
   bero: rule("lov", "Saken kan settes på vent", "Er søkeren under etterforskning, kan saken settes på vent. Loven sier «kan», så et menneske må vurdere det.",
    "Behandlingen kan også stilles i bero dersom søkeren er under etterforskning for et straffbart forhold som kan få betydning for søknaden, jf. § 9.",
    "statsborgerloven § 30", "https://lovdata.no/lov/2005-06-10-51/§30"),
   disp: rule("lov", "Unntak i helt særlige saker", "Når det finnes særlig sterke grunner, kan det gjøres unntak fra kravene i den enkelte saken.",
    "Dersom særlig sterke grunner foreligger, kan det i den enkelte sak til gunst for søkeren gjøres unntak fra vilkårene for erverv av statsborgerskap fastsatt i dette kapitlet.",
    "statsborgerloven § 19", "https://lovdata.no/lov/2005-06-10-51/§19"),
   auto: rule("forskrift", "UDI kan la systemet avgjøre", "UDI har lov til å avgjøre saker helt automatisk. Systemet kan ikke bruke skjønn, med mindre svaret er utvilsomt. Søkeren har rett til at et menneske prøver saken på nytt.",
    "Utlendingsdirektoratet kan treffe avgjørelser som utelukkende er basert på automatisert behandling av personopplysninger. Avgjørelsen kan ikke bygge på skjønnsmessige lov- eller forskriftsvilkår, med mindre avgjørelsen er utvilsom. Den registrerte skal gis rett til manuell overprøving av avgjørelsen.",
    "statsborgerforskriften § 13A-3, gitt med hjemmel i statsborgerloven § 29 a", "https://lovdata.no/forskrift/2006-06-30-756/§13A-3"),
   proc: rule("lov", "Hvem som avgjør", "Politiet forbereder saken. UDI avgjør den. Bare departementet kan avslå av hensyn til nasjonale interesser. Utlendingsnemnda (UNE) behandler klager. Departementets avslag kan ikke påklages, men kan prøves i retten.",
    "Utlendingsdirektoratet avgjør søknaden. Vedtak om å avslå søknad etter § 7 annet ledd treffes av departementet. […] Vedtak som nevnt i første og annet ledd kan påklages til Utlendingsnemnda. Vedtak etter § 7 annet ledd og § 26 b kan ikke påklages.",
    "statsborgerloven § 27", "https://lovdata.no/lov/2005-06-10-51/§27"),
   duty: rule("lov", "Søkeren må gi opplysninger", "UDI kan be søkeren om opplysninger og dokumenter, og om å møte personlig.",
    "kan den saken gjelder pålegges å gi opplysninger som kan ha betydning for vedtaket, fremskaffe nødvendig dokumentasjon og å møte personlig.",
    "statsborgerloven § 29", "https://lovdata.no/lov/2005-06-10-51/§29"),
   appeal: rule("lov", "Klagefrist og innsyn", "Fristen for å klage er tre uker fra brevet kom fram. Søkeren har rett til å se dokumentene i saken.",
    "Fristen for å klage er 3 uker fra det tidspunkt underretning om vedtaket er kommet frem til vedkommende part. […] En part har rett til å gjøre seg kjent med sakens dokumenter",
    "forvaltningsloven §§ 29 og 18", "https://lovdata.no/lov/1967-02-10/§29"),
   choice: { kind: "valg", title: "Valg vi har tatt i prototypen", says: "Systemet avslår aldri en søknad alene. Søkeren får fire uker på å sende inn det som mangler. Kravet til norsk og prøve faller bort den dagen søkeren fyller 67 år. Vi teller hele måneder. Seks måneder i fengsel regnes som 183 dager og ett år som 365 dager. Alle fradrag i botiden regnes som om de ligger i årene som teller." }
  };

  /* ---------- what is missing ---------- */
  const missing = (c) => {
   const f = c.f, l = [];                     // who: "you" = the applicant sends it, "we" = the public body gets it
   if (typeof f.age !== "number" || f.age < 18) l.push({ who: "we", text: "søkerens alder", letter: "en bekreftelse på alderen din fra Folkeregisteret" });
   if (f.id === "none") l.push({ who: "you", text: "pass, eller en forklaring på hvorfor pass ikke kan skaffes", letter: "originalt pass. Har du ikke pass, må du forklare hvorfor du ikke kan skaffe det, og vise de andre dokumentene du har om hvem du er", rules: ["id1", "id2"] });
   if (!isDate(f.stayFrom)) l.push({ who: "we", text: "datoen botiden regnes fra", letter: "datoen for den første oppholdstillatelsen din" });
   else if (f.stayFrom > TODAY) l.push({ who: "we", text: "riktig dato for botiden", letter: "riktig dato for den første oppholdstillatelsen din" });
   if (typeof f.deduct !== "number") l.push({ who: "you", text: "tiden som skal trekkes fra i botiden", letter: "en oversikt over reisene dine utenfor Norge, med datoer", rules: ["stay", "duty"] });
   /* An unknown income is asked for only when it could change the answer. */
   if (typeof f.income !== "number" && isDate(f.stayFrom) && f.stayFrom <= TODAY && typeof f.deduct === "number" && counted(c, best(c)) < best(c).need) l.push({ who: "we", text: "inntekten i siste skatteoppgjør", letter: "opplysninger om inntekten din fra Skatteetaten" });
   if (typeof f.penaltyDays !== "number" || typeof f.priorDays !== "number") l.push({ who: "we", text: "svar fra politiet om straff", letter: "opplysninger fra politiet" });
   else {
    if (f.penaltyDays > 0 && (!isDate(f.penaltyDate) || f.penaltyDate > TODAY)) l.push({ who: "we", text: "riktig dato for dommen eller boten", letter: "datoen for dommen eller boten" });
    if (waiting(f.priorDays) > waiting(f.penaltyDays)) l.push({ who: "we", text: "datoen for den eldre straffen", letter: "datoen for den eldste dommen eller boten" });
   }
   const p = testsPassed[f.tests] || testsPassed.none, refugeeOk = f.tests === "a2" && f.route === "flyktning" && f.age >= 55;
   const needs = !(f.age >= 67) && ((p[0] !== "B1" && p[0] !== "skole" && !refugeeOk) || !p[1]);
   if (needs && f.health === "nodoc") l.push({ who: "you", text: "erklæring fra lege om hvorfor søkeren ikke kan bestå prøvene", letter: "en erklæring fra lege eller annet helsepersonell. Den må si hvorfor du ikke kan bestå prøvene, også når de blir lagt til rette for deg", rules: ["langEx", "testEx"] });
   return l;
  };

  const HEALTH_YES = ["Legen har forklart godt hvorfor prøven ikke kan bestås", "En tilrettelagt prøve vil ikke hjelpe", "Sykdommen er varig og påvirker evnen til å lære"];

  const steps = [
   { id: "complete", title: "Er alle opplysningene på plass?", rules: ["duty", "choice"],
    run: (c) => {
     const l = missing(c);
     if (!l.length) return { result: "info", text: "Alle opplysningene som trengs, er på plass." };
     return { result: "missing", text: "Dette mangler: " + l.map((x) => x.text).join("; ") + ".", set: { missing: l } };
    } },
   { id: "identity", title: "Er det klart hvem søkeren er?", rules: ["main", "id1", "id2", "id3"], goOn: true,
    run: (c) => {
     const id = c.f.id, match = c.f.idMatch === true;
     if (id === "born") return found("yes", ["id3"], "Søkeren er født i Norge og registrert i Folkeregisteret. Da er identiteten klarlagt.");
     if (id === "pass" && match) return found("yes", ["id1"], "Politiet har kontrollert et originalt pass. Navn og fødselsdato er de samme i alle tidligere saker. Da er det åpenbart hvem søkeren er.");
     const pro = [], con = [], main = id === "parent" ? "id3" : id === "pass" ? "id1" : "id2";
     if (id === "pass") pro.push(pt("Politiet har kontrollert et originalt pass.", ["id1"]));
     if (id === "parent") pro.push(pt("Søkeren kom som barn og har en forelder med klarlagt identitet. Da kan identiteten godtas uten pass.", ["id3"]));
     if (id === "impossible") pro.push(pt("Politiet har notert at det er umulig for søkeren å få et pass som er til å stole på. Forskriften godtar denne grunnen.", ["id2"]));
     if (id === "safety") pro.push(pt("Politiet har notert at søkeren hadde god grunn til å reise uten pass, og at det ikke er trygt å kontakte hjemlandet. Forskriften godtar denne grunnen.", ["id2"]));
     if (match) pro.push(pt("Søkeren har oppgitt samme navn og fødselsdato i alle tidligere saker.", [main]));
     else con.push(pt("Navn eller fødselsdato er ikke de samme i alle tidligere saker. Det kan være ulik skrivemåte eller en feil.", [main]));
     if (id === "parent") con.push(pt("Forskriften sier «kan». Det er ikke et ubetinget krav, og pass mangler.", ["id3"]));
     if (id === "impossible" || id === "safety") con.push(pt("Dokumentene som er lagt fram, er svake.", ["id1"]), pt("Søkeren har ikke lagt fram pass. De andre opplysningene må derfor gjøre det mer sannsynlig enn ikke at identiteten er riktig.", ["id2"]));
     return { result: "ask", rules: ["main", main], text: "Systemet kan ikke avgjøre dette. Et menneske må vurdere dokumentene og forklaringen.",
      question: { text: "Er identiteten til søkeren klarlagt? Vurder dokumentene og forklaringen i denne saken. Hvilket land søkeren kommer fra, er ikke et argument i seg selv.", for: pro, against: con, options: [
        opt("clear", "Ja, identiteten er klarlagt", "yes", ["Dokumentene og forklaringen passer sammen", match ? "Forklaringen har vært den samme hele tiden" : "Forskjellen skyldes skrivemåte eller en feil i registeret", "Opplysninger fra familie bekrefter identiteten"]),
        opt("unclear", "Nei, identiteten er ikke klarlagt", "no", ["Opplysningene om identitet spriker, og forklaringen er ikke god nok", "Dokumentene er ikke til å stole på", "Pass kan skaffes, men er ikke lagt fram"])] } };
    } },
   { id: "settled", title: "Bor søkeren i Norge, og blir boende?", rules: ["main", "settled"], goOn: true,
    run: (c) => {
     if (c.f.permit !== "away") return found("yes", ["main"], "Søkeren er registrert som bosatt i Norge. Ingen opplysninger tyder på flytting.");
     return { result: "ask", text: "Folkeregisteret viser at søkeren har meldt flytting fra Norge.",
      question: { text: "Er oppholdet i utlandet midlertidig, slik at søkeren fortsatt regnes som bosatt i Norge?",
       for: [pt("Studier, arbeid i inntil tre år og medisinsk behandling i utlandet hindrer ikke statsborgerskap.", ["settled"]), pt("Søkeren har permanent oppholdstillatelse i Norge.", ["permit"])],
       against: [pt("Søkeren er registrert som utflyttet. Loven krever at søkeren er bosatt i Norge og blir boende.", ["main"])],
       options: [
        opt("temporary", "Ja, oppholdet er midlertidig", "yes", ["Oppholdet gjelder studier", "Oppholdet gjelder arbeid i inntil tre år", "Oppholdet gjelder medisinsk behandling"]),
        opt("moved", "Nei, søkeren har flyttet fra Norge", "no", ["Det er ingen planer om å komme tilbake", "Arbeidet i utlandet varer mer enn tre år", "Oppholdet har ingen av grunnene som forskriften godtar"])] } };
    } },
   { id: "permit", title: "Fyller søkeren kravene til permanent opphold?", rules: ["main", "permit"], goOn: true,
    run: (c) => {
     if (c.f.permit === "perm" || c.f.permit === "away") return { result: "yes", text: "Søkeren har permanent oppholdstillatelse." };
     if (c.f.permit === "none") return { result: "no", text: "Søkeren har ingen gyldig oppholdstillatelse og fyller derfor ikke kravene til permanent opphold." };
     const need = c.f.route === "flyktning" ? 60 : 36, have = monthsUntil(c.f.stayFrom, TODAY), pro = [], con = [];
     const p = { text: "Botiden i Norge regnes over " + span(have) + ". For permanent opphold må søkeren ha bodd her de siste " + need / 12 + " årene.", rules: ["permit"] };
     (have >= need ? pro : con).push(p);
     if (["b1", "b1no", "a2"].includes(c.f.tests)) pro.push(pt("Søkeren har bestått en muntlig prøve i norsk.", ["permit"]));
     pro.push(pt("Søkeren har en gyldig midlertidig oppholdstillatelse.", ["permit"]));
     con.push(pt("Søkeren har ikke permanent oppholdstillatelse. Forsørgelse de siste tolv månedene, prøve i samfunnskunnskap og reiser i perioden må kontrolleres særskilt.", ["permit"]));
     return { result: "ask", text: "Søkeren har bare midlertidig tillatelse. Da må kravene til permanent opphold prøves i denne saken.",
      question: { text: "Fyller søkeren kravene til permanent oppholdstillatelse i dag?", for: pro, against: con, options: [
        opt("met", "Ja, kravene er oppfylt", "yes", ["Alle kravene er kontrollert og oppfylt", "Permanent oppholdstillatelse er nå gitt i en annen sak"]),
        opt("notmet", "Nei, kravene er ikke oppfylt", "no", ["Kravet om å forsørge seg selv de siste tolv månedene er ikke oppfylt", "Oppholdene utenfor Norge er for lange", "Grunnlaget for den midlertidige tillatelsen er falt bort"])] } };
    } },
   { id: "basis", title: "Hvilket krav til botid gjelder?", rules: ["main", "y10", "inc", "incUdi", "y11", "y16a"], fixed: true,
    run: (c) => {
     const r = best(c), income = num(c.f.income), ok = income >= INCOME_LIMIT, extra = r.rule === "y10" ? ["y10"] : r.rule === "main" ? [] : [r.rule];
     return { result: "info", rules: ["main", "inc", "incUdi"].concat(extra),
      text: "Kravet er " + r.need / 12 + " års botid av de siste " + r.window / 12 + " årene. Det følger av " + r.why + ". Systemet bruker regelen som er best for søkeren.",
      calc: ["3 × " + kr(G_2025) + " = " + kr(INCOME_LIMIT), kr(income) + " er " + (ok ? "nok" : "for lite") + " til å bruke regelen om seks års botid"],
      set: { needMonths: r.need, usedRule: r.id } };
    } },
   { id: "time", title: "Har søkeren bodd lenge nok i Norge?", rules: ["main", "stay", "choice"], fixed: true, goOn: true,
    run: (c) => {
     const r = best(c), n = counted(c, r), gone = monthsUntil(c.f.stayFrom, TODAY), cut = num(c.f.deduct), ok = n >= r.need;
     const calc = ["Fra " + day(c.f.stayFrom) + " til " + day(TODAY) + ": " + span(gone), "Bare de siste " + r.window / 12 + " årene teller: " + span(Math.min(gone, r.window))];
     if (cut) calc.push("Trekk fra " + span(cut) + ": " + span(n) + " igjen");
     calc.push(span(n) + " er " + (ok ? "nok" : "for lite") + ". Kravet er " + span(r.need));
     const set = { stayMonths: n };
     /* A date can only be promised while the deductions fit inside the window. */
     if (!ok && r.need + cut <= r.window) set.timeFrom = addMonths(c.f.stayFrom, r.need + cut);
     return { result: ok ? "yes" : "no", rules: ["stay", "choice", r.rule], text: "Søkeren har " + span(n) + " botid som teller. Kravet er " + span(r.need) + ".", calc, set };
    } },
   { id: "language", title: "Kan søkeren nok norsk?", rules: ["lang", "langEx", "choice"], goOn: true,
    run: (c) => {
     const f = c.f, level = (testsPassed[f.tests] || testsPassed.none)[0];
     if (exemptByAge(c)) return found("yes", ["lang", "choice"], "Søkeren er " + f.age + " år. Kravet gjelder ikke.");
     if (level === "B1") return found("yes", ["lang"], "Søkeren har nivå B1 eller høyere i norsk muntlig.");
     if (level === "skole") return found("yes", ["langEx"], "Søkeren har karakter 2 eller høyere i norsk fra norsk skole. Da trengs ikke norskprøve.");
     if (level === "A2" && oldRefugee(c)) return found("yes", ["langEx"], "Søkeren kom som flyktning og er " + f.age + " år. Da er A2 i norsk muntlig nok, og det har søkeren.");
     const said = level ? "Søkeren har nivå " + level + " i norsk muntlig." : "Søkeren har ikke bestått prøve i norsk muntlig.";
     if (f.health !== "doc") return found("no", ["lang", "langEx"], said + " Kravet er " + (oldRefugee(c) ? "A2" : "B1") + ", og søkeren har ikke bedt om unntak på grunn av helse.");
     const a2 = level === "A2";
     const pro = [pt("En lege har skrevet at helsen hindrer søkeren i å bestå prøven.", ["langEx"])];
     if (a2) pro.push(pt("Søkeren har bestått nivå A2. Det er kravet når noen får unntak fra B1 på grunn av helse.", ["langEx"]));
     else if (level) pro.push(pt("Søkeren har prøvd å ta prøven, men kom ikke opp på A2.", ["langEx"]));
     const con = a2 ? [pt("Det er ikke nok at prøven er vanskelig. Søkeren må ikke ha mulighet til å bestå B1.", ["langEx"])]
     : [pt("Søkeren har ikke nivå A2. Da må det finnes tungtveiende årsaker til å slippe hele språkkravet.", ["langEx"])];
     if (!level) con.push(pt("Ingen bestått prøve er registrert. Erklæringen må vise hvorfor en tilrettelagt prøve heller ikke er mulig.", ["langEx"]));
     return { result: "ask", rules: ["lang", "langEx"], text: said + " Søkeren ber om unntak på grunn av helse.",
      question: { text: a2 ? "Gjør helsen at søkeren ikke har mulighet til å bestå B1?" : "Finnes det tungtveiende årsaker til at søkeren bør slippe hele språkkravet?", for: pro, against: con, options: [
        opt("exempt", a2 ? "Ja, A2 er nok i denne saken" : "Ja, søkeren slipper språkkravet", "yes", HEALTH_YES, { langExempt: true }),
        opt("notexempt", "Nei, kravet gjelder", "no", ["Erklæringen sier ikke hvorfor prøven ikke kan bestås", "En tilrettelagt prøve er ikke forsøkt", "Helseproblemet er forbigående"])] } };
    } },
   { id: "test", title: "Er statsborgerprøven bestått?", rules: ["lang", "testEx", "choice"], goOn: true,
    run: (c) => {
     const f = c.f, passed = (testsPassed[f.tests] || testsPassed.none)[1];
     if (exemptByAge(c)) return found("yes", ["lang", "choice"], "Søkeren er " + f.age + " år. Kravet gjelder ikke.");
     if (f.tests === "school") return found("yes", ["testEx"], "Søkeren har karakter 2 eller høyere i samfunnsfag fra norsk skole. Da trengs ikke statsborgerprøve.");
     if (passed) return found("yes", ["lang"], "Statsborgerprøven er bestått.");
     if (f.health !== "doc") return found("no", ["lang", "testEx"], "Statsborgerprøven er ikke bestått, og søkeren har ikke bedt om unntak på grunn av helse.");
     return { result: "ask", rules: ["lang", "testEx"], text: "Statsborgerprøven er ikke bestått. Søkeren ber om unntak på grunn av helse.",
      question: { text: "Gjør helsen at søkeren ikke har mulighet til å bestå statsborgerprøven?",
       for: [pt("En lege har skrevet at helsen hindrer søkeren i å bestå prøven.", ["testEx"])],
       against: [pt("Kravet om prøve gjelder for seg. Et unntak fra språkkravet gir ikke automatisk unntak fra statsborgerprøven.", ["lang", "testEx"])],
       options: [
        opt("exempt", "Ja, søkeren slipper prøven", "yes", HEALTH_YES, { testExempt: true }),
        opt("notexempt", "Nei, kravet gjelder", "no", ["Erklæringen gjelder bare norskprøven", "En tilrettelagt prøve er ikke forsøkt", "Helseproblemet er forbigående"])] } };
    } },
   { id: "penalty", title: "Er ventetiden etter straff over?", rules: ["karens", "table", "repeat", "choice"], fixed: true, goOn: true,
    run: (c) => {
     const f = c.f, d = f.penaltyDays, p = f.priorDays, k = waiting(d), old = waiting(p), serving = f.open === "serving";
     const total = k + old / 2, until = k ? addMonths(f.penaltyDate, total) : null, waits = until !== null && until > TODAY, calc = [], set = {};
     if (d > 0) calc.push(days(d) + " gir " + (k ? span(k) + " karenstid" : "ingen karenstid, for tabellen starter på 10 dager"));
     if (k && old) calc.push("Den eldre straffen på " + days(p) + " gir " + span(old) + ". Halvparten legges til: " + span(old / 2));
     if (k) { calc.push(day(f.penaltyDate) + " + " + span(total) + " = " + day(until)); set.waitMonths = total; if (old) set.priorMonths = old / 2; }
     if (waits) set.waitTo = until;
     if (serving) set.serving = true;
     const used = !d && !serving ? ["karens"] : ["karens", "table"].concat(old ? ["repeat"] : [], d > 90 ? ["choice"] : []);
     let text = !d ? "Politiet har ikke registrert noen straff som gir karenstid." : !k ? "Straffen er for kort til å gi karenstid." : waits ? "Karenstiden varer til " + day(until) + "." : "Karenstiden gikk ut " + day(until) + ".";
     if (serving) text += " Straffen eller prøvetiden er ikke ferdig.";
     return { result: waits || serving ? "no" : "yes", rules: used, text, calc, set };
    } },
   { id: "open", title: "Er det noe som må avklares først?", rules: ["bero", "main", "proc"], goOn: true, noMore: true,   // the shared "vite mer" letter would link to § 30
    run: (c) => {
     if (c.f.open === "charged") return { result: "ask", rules: ["bero", "karens"], text: "Politiet har en åpen straffesak mot søkeren.",
      question: { text: "Skal saken settes på vent til straffesaken er ferdig?",
       for: [pt("Søkeren er siktet eller under etterforskning. En straff kan gi karenstid.", ["bero", "karens"])],
       against: [pt("Loven sier «kan». En åpen sak er ikke en dom, og søkeren er ikke funnet skyldig.", ["bero"])],
       options: [
        opt("hold", "Sett saken på vent. Søkeren kjenner til straffesaken", "info", ["Straffesaken kan få betydning for søknaden", "Straffesaken ventes ferdig om kort tid"], { hold: "police" }),
        opt("holdquiet", "Sett saken på vent. Søkeren kan ikke få vite om straffesaken ennå", "info", ["Straffesaken kan få betydning for søknaden, og politiet må få arbeide i fred"], { hold: "police", quiet: true }),
        opt("goon", "Behandle saken ferdig nå. Grunnen står bare i loggen", "yes", ["Straffesaken kan ikke få betydning for søknaden", "Straffesaken er henlagt etter siste oppdatering"])] } };
     if (c.f.open === "national") return { result: "ask", rules: ["main", "proc"], text: "Det er meldt at saken kan berøre grunnleggende nasjonale interesser eller utenrikspolitikk.",
      question: { text: "Skal saken sendes til departementet? Bare departementet kan avslå på dette grunnlaget.",
       for: [pt("Det er meldt fra om at saken kan berøre slike hensyn.", ["main"])],
       against: [pt("Søkeren har rett til statsborgerskap når kravene er oppfylt. En melding er ikke nok i seg selv.", ["main"])],
       options: [
        opt("send", "Send saken til departementet", "info", ["Meldingen må vurderes av departementet", "Opplysningene er alvorlige og konkrete"], { hold: "ministry" }),
        opt("goon", "Behandle saken ferdig nå. Grunnen står bare i loggen", "yes", ["Det er avklart at meldingen gjelder noen andre", "Forholdet er avklart og har ingen betydning"])] } };
     return found("info", ["bero", "main"], "Det er ingen åpen straffesak, og ingen har meldt fra om nasjonale interesser.");
    } },
   { id: "ready", title: "Kan saken avgjøres nå?", rules: ["bero", "proc", "auto", "choice"], fixed: true,
    run: (c) => {
     if (c.v.hold) return { result: "missing", rules: [c.v.hold === "police" ? "bero" : "proc"], text: c.v.hold === "police" ? "Saken venter på straffesaken." : "Saken venter på departementet." };
     const n = failed(c);
     return { result: "info", rules: n.length ? ["choice"] : ["auto"], text: n.length ? "Saken kan avgjøres. Dette er ikke oppfylt: " + n.map((x) => NAMES[x]).join(", ") + ". Et menneske må ta stilling til saken." : "Saken kan avgjøres. Alle kravene er oppfylt." };
    } },
   { id: "exception", title: "Finnes det særlig sterke grunner til unntak?", rules: ["disp"],
    when: (c) => failed(c).length > 0, skipText: "Alle kravene er oppfylt. Da trengs ikke unntak.",
    run: (c) => {
     const n = failed(c), left = CONDITIONS.length - n.length, pro = [], con = [];
     if (left) pro.push({ text: "Søkeren fyller " + left + " av de " + CONDITIONS.length + " kravene systemet har gått gjennom.", rules: ["main"] });
     else pro.push(pt("Loven åpner for unntak fra alle kravene når grunnene er sterke nok.", ["disp"]));
     if (c.r.time === "yes" && typeof c.v.stayMonths === "number") pro.push({ text: "Søkeren har " + span(c.v.stayMonths) + " botid som teller.", rules: ["stay"] });
     con.push({ text: "Dette er ikke oppfylt: " + n.map((x) => NAMES[x]).join(", ") + ".", rules: ["main"] });
     con.push(pt("Loven krever særlig sterke grunner. Systemet kjenner ingen slike grunner, og det kjenner ikke alle særreglene, for eksempel for den som er gift med en norsk borger, eller de andre unntakene fra prøvene.", ["disp", "y12", "langEx", "testEx"]));
     if (c.v.waitTo && c.r.penalty === "no") con.push({ text: "Karenstiden går ut " + day(c.v.waitTo) + ". Søkeren kan søke på nytt etter det.", rules: ["karens"] });
     return { result: "ask", text: "Minst ett krav er ikke oppfylt. Før et avslag må et menneske vurdere om loven gir rom for unntak.",
      question: { text: "Finnes det særlig sterke grunner til å gi statsborgerskap likevel?", for: pro, against: con, options: [
        opt("none", "Nei, søknaden avslås", "no", ["Saken har ingen særlig sterke grunner", "Det er mulig å søke på nytt når kravet er oppfylt", "Grunnene som er gitt, er vurdert, men er ikke sterke nok"]),
        opt("grant", "Ja, gi unntak i denne saken", "yes", ["Alvorlig sykdom gjør det urimelig å vente", "Kravet slår helt urimelig ut i denne saken", "En feil hos det offentlige er grunnen til at kravet ikke er oppfylt"], { dispensed: true })] } };
    } }
  ];

  /* ---------- the letters ---------- */
  const reasonOf = (s) => { const r = (s.answer && s.answer.reason) || (s.overridden && s.overridden.reason); return r ? " Begrunnelsen er: " + r.charAt(0).toLowerCase() + r.slice(1) + "." : ""; };
  const TOPIC = { identity: "hvem du er", settled: "om du blir boende i Norge", permit: "om du fyller kravene til permanent opphold", time: "botiden din", language: "kravet til norsk", test: "kravet om statsborgerprøve", penalty: "karenstiden", open: "om noe måtte avklares først", exception: "om det finnes særlig sterke grunner til unntak" };
  const RESULT = { yes: "Kravet er oppfylt.", no: "Kravet er ikke oppfylt." };
  /* The reason for going on despite an open matter stays in the log: the letter must not reveal a police case or facts about others. */
  const humanPart = (run) => {
   const list = run.steps.filter((s) => s.by === "human" && (s.answer || s.overridden));
   if (!list.length) return null;
   return { head: "Et menneske har vurdert saken din", rules: once(list.filter((s) => s.id !== "open")),   // a link to § 30 or § 9 would reveal it too
    text: list.map((s) => "En saksbehandler har vurdert " + (TOPIC[s.id] || "saken") + ". " + (s.id === "exception" ? (s.result === "yes" ? "Svaret er ja." : "Svaret er nei.") : s.id === "open" ? "Saken kan behandles nå." : RESULT[s.result] || "") + (s.id === "open" ? "" : reasonOf(s))).join(" ") };
  };
  const appealPart = (refused) => ({ head: "Du kan klage", rules: ["appeal", "proc"],
    text: "Fristen er tre uker fra du fikk dette brevet. Send klagen til UDI. Skriv hva du er uenig i, og gjerne hvorfor. " + (refused ? "UDI ser på saken en gang til. Hvis UDI ikke endrer vedtaket, avgjør Utlendingsnemnda (UNE) klagen." : "Utlendingsnemnda (UNE) avgjør klagen hvis UDI ikke er enig med deg.") });
  const seePart = { head: "Du kan se saken din", rules: ["appeal"], text: "Du har rett til å se dokumentene i saken." };

  const DEMAND = {                             // what the rule asks for, used when a person has overruled the system
   identity: () => "For å bli norsk statsborger må det være klart hvem du er.",
   settled: () => "Du må bo i Norge og bli boende her.",
   permit: () => "Du må fylle kravene til permanent oppholdstillatelse.",
   time: (c) => "Du må ha bodd i Norge i " + span(c.v.needMonths) + " av de siste " + best(c).window / 12 + " årene. Lange reiser og tid uten tillatelse teller ikke med.",
   language: (c) => exemptByAge(c) ? "Søkere under 67 år må kunne norsk muntlig på et visst nivå." : "Du må ha minst nivå " + (oldRefugee(c) ? "A2" : "B1") + " i norsk muntlig, eller ha rett til unntak.",
   test: () => "Du må ha bestått statsborgerprøven, eller ha rett til unntak.",
   penalty: () => "Den som har fått en straff, må vente en fast tid og være ferdig med straffen."
  };
  const EXCUSE = " Hvis helsen, eller personlige forutsetninger du ikke har kontroll over, gjør at du ikke kan bestå prøven, kan du be om unntak.";
  const whyNot = (c, run) => {
   const f = c.f, out = [];
   failed(c).forEach((id) => {
     const s = run.steps.find((x) => x.id === id);
     if (s.overridden) { out.push({ text: DEMAND[id](c) + " Systemet mente at kravet var oppfylt. En saksbehandler har sett på saken og kommet til at det ikke er det.", rules: s.rules }); return; }
     if (id === "identity") out.push({ text: "For å bli norsk statsborger må det være klart hvem du er. Vi har sett på dokumentene og forklaringen din, men mener at dette ikke er klart nok.", rules: s.rules });
     if (id === "settled") out.push(pt("Du må bo i Norge og bli boende her. Du er registrert som flyttet, og vi mener at oppholdet i utlandet ikke er midlertidig.", ["main", "settled"]));
     if (id === "permit") out.push({ text: f.permit === "none" ? "Du må fylle kravene til permanent oppholdstillatelse. Vi finner ingen gyldig oppholdstillatelse på deg." : "Du må fylle kravene til permanent oppholdstillatelse. Vi har gått gjennom kravene, og du fyller dem ikke i dag.", rules: ["main", "permit"] });
     if (id === "time") out.push({ text: "Du må ha bodd i Norge i " + span(c.v.needMonths) + " av de siste " + best(c).window / 12 + " årene. Vi har kommet til at du har " + span(c.v.stayMonths) + " som teller." + (num(f.deduct) ? " Da har vi trukket fra " + span(f.deduct) + " med lange reiser eller tid uten tillatelse." : "") + (c.v.timeFrom ? " Du når kravet " + day(c.v.timeFrom) + " hvis ingenting endrer seg." : "") + " Er du gift eller samboer med en norsk borger, kan kravet være kortere. Gjelder det deg, må du si fra til oss.", rules: s.rules.concat("y12") });
     if (id === "language") out.push({ text: "Du må ha minst nivå " + (oldRefugee(c) ? "A2" : "B1") + " i norsk muntlig. " + (f.tests === "a2" ? "Du har nivå A2." : f.tests === "low" ? "Resultatet ditt er lavere enn A2." : "Vi finner ingen bestått prøve.") + (f.health === "doc" ? " Vi har lest erklæringen fra legen, men mener at den ikke gir grunnlag for unntak." : EXCUSE), rules: ["lang", "langEx"] });
     if (id === "test") out.push({ text: "Du må ha bestått statsborgerprøven. Vi finner ikke at du har bestått den." + (f.health === "doc" ? " Vi har lest erklæringen fra legen, men mener at den ikke gir grunnlag for unntak." : EXCUSE), rules: ["lang", "testEx"] });
     if (id === "penalty") {
      const fine = f.penaltyDays > 0 ? "Du fikk en straff " + day(f.penaltyDate) + ". I dommen eller på boten står det " + days(f.penaltyDays) + " i fengsel. For en bot er det dagene du må sone hvis du ikke betaler. " + (c.v.priorMonths && c.v.waitTo ? "Du har også en eldre straff på " + days(f.priorDays) + ". Den legger " + span(c.v.priorMonths) + " til ventetiden. " : "") : "";
      out.push({ text: "Den som har fått en straff, må vente en tid før søknaden kan innvilges. " + fine + (c.v.waitTo ? "Ventetiden er " + span(c.v.waitMonths) + " og går ut " + day(c.v.waitTo) + ". Tiden er fast og står i forskriften." : "") + (c.v.serving ? (c.v.waitTo ? " Du må også" : "Du må") + " være ferdig med straffen og prøvetiden, og det er du ikke ennå." : ""), rules: s.rules });
     }
   });
   return out.length ? out : [pt("En saksbehandler har kommet til at søknaden ikke kan innvilges.", ["main"])];
  };

  const exemptText = (c) => {
   const level = (testsPassed[c.f.tests] || testsPassed.none)[0], lang = c.v.langExempt, test = c.v.testExempt;
   const a = !lang ? "Du har nivå " + level + " i norsk muntlig, og det er nok." : level === "A2" ? "På grunn av helse er nivå A2 i norsk muntlig nok for deg." : "På grunn av helse slipper du kravet til norsk muntlig.";
   return a + (test ? " På grunn av helse slipper du også statsborgerprøven.".replace(lang ? "" : " også", "") : " Du har bestått statsborgerprøven.");
  };
  const letter = (c, run) => {
   const f = c.f, human = humanPart(run);
   if (run.status === "missing") {
    if (c.v.quiet) return { title: "Søknaden din om norsk statsborgerskap må vente", parts: [
      pt("Du har søkt om norsk statsborgerskap. En saksbehandler har bestemt at søknaden må vente. Vi kan ikke si mer om grunnen nå. Dette er ikke et avslag.", []),   // no rule link: § 30 would reveal the police case
      part("Hva skjer nå?", "Du trenger ikke å sende en ny søknad. Oppholdstillatelsen din blir ikke endret av dette brevet.", []),
      part("Vil du se saken din?", "Du kan be om å få se dokumentene i saken. Er det noe vi ikke kan vise deg, skal vi si fra om det.", ["appeal"])] };
    if (c.v.hold) return { title: "Søknaden din om norsk statsborgerskap må vente", parts: [
      c.v.hold === "police"
      ? pt("Du har søkt om norsk statsborgerskap. Politiet har en åpen sak som gjelder deg. En saksbehandler har bestemt at søknaden skal vente til den saken er ferdig. Dette er ikke et avslag.", ["bero"])
      : pt("Du har søkt om norsk statsborgerskap. Et spørsmål i saken må vurderes av departementet før du kan få svar. Dette er ikke et avslag.", ["proc"]),
      part("Hva skjer nå?", "Du trenger ikke å sende en ny søknad. Oppholdstillatelsen din blir ikke endret av dette brevet.", []),
      part("Hvis noe er feil", "Mener du at vi tar feil, kan du skrive til oss. Du har som regel rett til å se dokumentene i saken.", ["appeal"])] };
    const l = c.v.missing || [], you = l.filter((x) => x.who === "you"), we = l.filter((x) => x.who === "we"), parts = [];
    const due = day(PROTO.addDays(TODAY, REPLY_DAYS));
    parts.push(pt("Du har søkt om norsk statsborgerskap. Vi kan ikke avgjøre saken ennå, fordi noe mangler. Dette er ikke et avslag.", ["duty"]));
    if (you.length) {
     parts.push({ head: "Dette trenger vi fra deg", text: you.map((x) => "Vi trenger " + x.letter + ".").join(" "), rules: once(you) });
     parts.push({ head: "Frist", text: "Fristen er " + due + ". Trenger du mer tid, kan du be om det før fristen går ut." + (f.id === "none" ? " Originale dokumenter viser du fram hos politiet. Ikke send dem i posten." : ""), rules: ["duty", "choice"] });
     if (f.id === "none") parts.push(part("Hvis du ikke kan skaffe pass", "Noen kan ikke få pass, eller det er ikke trygt å kontakte hjemlandet. Da skal du ikke gjøre noe som er farlig for deg. Fortell oss hvorfor.", ["id2"]));
    }
    if (we.length) parts.push({ head: "Dette henter vi selv", text: we.map((x) => "Vi mangler " + x.letter + ".").join(" ") + " Du trenger ikke å gjøre noe med dette.", rules: ["choice"] });
    parts.push(part("Hva skjer etterpå?", "Når alt er på plass, behandler vi saken. " + (you.length ? "Mangler det fortsatt noe etter fristen, ser en saksbehandler på saken. " : "") + "Systemet avslår aldri en søknad alene.", ["choice"]));
    return { title: "Vi mangler noe i søknaden din om norsk statsborgerskap", parts };
   }

   if (run.status === "granted") {
    const parts = [pt("Vi har innvilget søknaden din. Du er nå norsk statsborger. Gratulerer!", ["main"])];
    if (c.v.dispensed) parts.push(part("Hvorfor du får ja", "Dette er ikke oppfylt: " + failed(c).map((x) => NAMES[x]).join(", ") + ". Du får likevel ja, fordi en saksbehandler mener at det finnes særlig sterke grunner i saken din.", ["main", "disp"]));
    else {
     const why = [], used = ["main"], step = (id) => run.steps.find((s) => s.id === id), clean = (id) => step(id).result === "yes" && !step(id).overridden;
     why.push("Det er klart hvem du er."); used.push(...step("identity").rules);
     if (clean("time")) { why.push("Du har " + span(c.v.stayMonths) + " botid som teller, og kravet for deg er " + span(c.v.needMonths) + "."); used.push(...step("time").rules); }
     if (c.v.usedRule === "income" && clean("time")) { why.push("Du trenger bare seks år fordi inntekten din var høy nok."); used.push("inc", "incUdi"); }
     if (clean("language") && clean("test")) {
      why.push(exemptByAge(c) ? "Kravene til norsk og statsborgerprøve gjelder ikke for deg, fordi du har fylt 67 år."
       : f.tests === "school" ? "Karakterene dine fra norsk skole viser at du kan nok norsk og nok om samfunnet."
       : c.v.langExempt || c.v.testExempt ? exemptText(c)
       : f.tests === "a2" ? "Du har bestått statsborgerprøven og nivå A2 i norsk muntlig. Det er nok for deg." : "Du har bestått statsborgerprøven og prøven i norsk muntlig.");
      used.push(...step("language").rules, ...step("test").rules);
     }
     if (clean("penalty") && f.penaltyDays > 0) { why.push("Straffen du har fått, er ikke lenger til hinder."); used.push(...step("penalty").rules); }
     parts.push({ head: "Hvorfor du får ja", text: why.join(" "), rules: [...new Set(used)].filter((r) => r !== "choice") });
    }
    if (human) parts.push(human);
    else if (run.touched) parts.push(part("En saksbehandler har sett på saken", "Et datasystem har kontrollert kravene etter faste regler. En saksbehandler har sett på saken og står for vedtaket.", ["auto"]));
    else parts.push(part("Et datasystem har avgjort saken", "Ingen saksbehandler har sett på saken før vedtaket. Systemet har brukt faste regler. Der loven krever en vurdering, var svaret klart. Du har rett til å få et menneske til å se på vedtaket. Da kan du skrive til UDI.", ["auto"]));
    parts.push(part("Hva skjer nå?", "Du kan søke om norsk pass hos politiet. Har du et annet statsborgerskap fra før, bør du sjekke reglene i det landet. Norge krever ikke at du gir det fra deg, men det andre landet kan ha andre regler.", []));
    parts.push(appealPart(false), seePart);
    return { title: "Du har fått norsk statsborgerskap", parts };
   }

   /* refused: always after a person has looked at it */
   const no = failed(c), dates = [no.includes("penalty") && c.v.waitTo, no.includes("time") && c.v.timeFrom].filter(Boolean).sort();
   const datedOnly = no.length > 0 && !c.v.serving && no.every((id) => (id === "penalty" && c.v.waitTo) || (id === "time" && c.v.timeFrom));
   const parts = [pt("Vi har avslått søknaden din om norsk statsborgerskap. Vi forstår at dette er et tungt svar å få. Her forklarer vi hvorfor, og hva du kan gjøre.", ["proc"])];
   whyNot(c, run).forEach((p, i) => parts.push(i ? p : { head: "Hvorfor du får nei", text: p.text, rules: p.rules }));
   if (human) parts.push(human);
   parts.push({ head: "Hva kan du gjøre nå?", rules: datedOnly && no.includes("penalty") ? ["karens", "main"] : ["main"],
     text: (no.length && no.length < CONDITIONS.length ? "Du fyller de andre kravene vi har kontrollert. " : "") + (datedOnly ? "Du kan søke på nytt fra " + day(dates[dates.length - 1]) + ". Da må du fortsatt fylle alle kravene. " : "Du kan søke på nytt når du fyller kravene. " + (no.includes("identity") ? "Det kan du for eksempel gjøre hvis du får nye dokumenter eller opplysninger om hvem du er. " : ""))
     + (f.permit === "perm" || f.permit === "temp" ? "Avslaget endrer ikke oppholdstillatelsen din." : "Er du usikker på hvilken rett du har til å være i Norge, bør du ta kontakt med UDI.") });
   parts.push(appealPart(true), seePart);
   return { title: "Du får ikke norsk statsborgerskap nå", parts };
  };

  const outcome = (c, run) => {
   const lines = [], v = c.v;
   const over = run.steps.some((s) => s.id === "time" && s.overridden);      // the system's own figure no longer stands
   if (typeof v.stayMonths === "number" && !over) lines.push({ label: "Botid som teller", value: span(v.stayMonths), rules: ["stay"] }, { label: "Krav til botid", value: span(v.needMonths), rules: [{ income: "y10", young: "y11", refugee: "y16a", main: "main" }[v.usedRule]] });
   if (v.waitTo && c.r.penalty === "no") lines.push({ label: "Karenstiden varer til", value: day(v.waitTo), rules: ["karens", "table"] });
   const title = { granted: "Søkeren blir norsk statsborger", refused: "Søkeren får avslag", missing: v.hold ? "Saken er satt på vent" : "Saken mangler opplysninger", ask: "Saken venter på en saksbehandler" }[run.status];
   return { title, lines, partial: false };
  };

  const field = (id, label, type, from, more) => Object.assign({ id, label, type, from }, more);
  const base = { age: 38, route: "ingen", id: "pass", idMatch: true, permit: "perm", stayFrom: "2019-08-15", deduct: 3, income: 612000, tests: "b1", health: "no", penaltyDays: 0, penaltyDate: null, priorDays: 0, open: "none" };
  const facts = (o) => Object.assign({}, base, o);

  const SERVICE = PROTO.add({
    slug: "statsborgerskap",
    /* what a letter to the citizen calls the thing a person must judge; a step not named here is never told */
    asks: {"identity": "hvem du er", "permit": "om du fyller kravene til permanent opphold", "exception": "om det er grunner til å gjøre et unntak for deg", "language": "norskkunnskapene dine", "settled": "hvor du bor, og om du blir boende i Norge", "test": "statsborgerprøven"}, moreNote: { text: "", rules: [] },
    title: "Norsk statsborgerskap", level: "Stat", body: "Utlendingsdirektoratet (UDI)",
    lead: "En voksen person som bor i Norge, søker om å bli norsk statsborger. Prototypen viser hva systemet kan avgjøre etter faste regler, og hvor et menneske må vurdere saken.",
    auto: { allowed: true, rules: ["auto"],
     text: "Ja, loven åpner for det i dag. Statsborgerforskriften § 13A-3 sier at UDI kan avgjøre saker helt automatisk. Systemet kan ikke bygge på skjønn, med mindre svaret er utvilsomt. Søkeren kan kreve at et menneske prøver saken på nytt. En ny forvaltningslov med en generell regel om automatisering (§ 11) er vedtatt, men gjelder ikke ennå. Prototypen er strengere enn forskriften: Systemet kan si ja alene, men aldri nei." },
    rules: RULES,
    fields: [
     field("age", "Alder i dag", "tall", "Folkeregisteret", { unit: "år", min: 18, max: 110 }),
     field("route", "Særlig grunnlag for kortere botid", "valg", "UDIs saker om oppholdstillatelse", { options: [["ingen", "Ikke noe særlig grunnlag"], ["under18", "Kom til Norge før fylte 18 år"], ["flyktning", "Søkte beskyttelse eller var overføringsflyktning, og fikk opphold som flyktning"]] }),
     field("id", "Dokumenter om identitet", "valg", "Politiets kontroll da søkeren møtte opp", { options: [["pass", "Originalt pass, kontrollert og godtatt"], ["born", "Født i Norge og registrert i Folkeregisteret"], ["parent", "Uten pass, kom som barn, forelder har klarlagt identitet"], ["impossible", "Svake dokumenter, umulig å skaffe pass"], ["safety", "Svake dokumenter, utrygt å kontakte hjemlandet"], ["none", "Ikke pass, og ingen forklaring"]] }),
     field("idMatch", "Samme navn og fødselsdato i alle tidligere saker", "janei", "UDIs tidligere saker om søkeren"),
     field("permit", "Opphold og bosted", "valg", "UDIs saker og Folkeregisteret", { options: [["perm", "Permanent opphold, bosatt i Norge"], ["temp", "Midlertidig opphold, bosatt i Norge"], ["away", "Permanent opphold, men registrert som flyttet"], ["none", "Ingen gyldig oppholdstillatelse, men registrert som bosatt"]] }),
     field("stayFrom", "Første dag som teller i botiden", "dato", "UDIs saker: søknaden om første tillatelse, eller ankomst til Norge"),
     field("deduct", "Tid som skal trekkes fra i botiden", "tall", "Søkerens opplysninger om reiser, og UDIs saker om perioder uten tillatelse", { unit: "måneder", min: 0, max: 132 }),
     field("income", "Sum inntekter i skatteoppgjøret for 2025", "tall", "Skatteetaten", { unit: "kr", min: 0, max: 10000000 }),
     field("tests", "Prøver og karakterer", "valg", "Direktoratet for høyere utdanning og kompetanse, eller vitnemål", { options: [["b1", "B1 eller høyere muntlig, og bestått statsborgerprøve"], ["b1no", "B1 eller høyere muntlig, men ikke statsborgerprøve"], ["a2", "A2 muntlig, og bestått statsborgerprøve"], ["low", "Lavere enn A2 muntlig, og bestått statsborgerprøve"], ["none", "Ingen bestått prøve"], ["school", "Karakter 2 eller høyere i norsk og samfunnsfag fra norsk skole"]] }),
     field("health", "Ber om unntak fra prøvene på grunn av helse", "valg", "Søknaden og erklæring fra lege", { options: [["no", "Nei"], ["doc", "Ja, med erklæring fra lege"], ["nodoc", "Ja, men uten erklæring"]] }),
     field("penaltyDays", "Siste straff: dager i fengsel, eller dagene som står på boten (ikke forenklet forelegg)", "tall", "Politiattesten", { unit: "dager", min: 0, max: 7665 }),
     field("penaltyDate", "Dato for endelig dom, eller da boten ble vedtatt", "dato", "Politiattesten"),
     field("priorDays", "En eldre straff: dager", "tall", "Politiattesten", { unit: "dager", min: 0, max: 7665 }),
     field("open", "Åpne forhold", "valg", "Politiet, Politiets sikkerhetstjeneste eller departementet", { options: [["none", "Ingen"], ["serving", "Straff eller prøvetid er ikke ferdig"], ["charged", "Siktet eller under etterforskning"], ["national", "Meldt at saken kan berøre nasjonale interesser"]] })
    ],
    steps, outcome, letter,
    cases: [
     { id: "a", title: "Klar sak", story: "Søkeren har bodd i Norge i over sju år og hadde god inntekt i fjor. Pass, prøver og permanent opphold er i orden.",
      facts: facts({}) },
     { id: "b", title: "Uten pass", story: "Søkeren kom som flyktning og kan ikke trygt kontakte hjemlandet for å få pass. Forklaringen har vært den samme i alle år, men dokumentene er svake.",
      facts: facts({ age: 57, route: "flyktning", id: "safety", stayFrom: "2017-02-01", deduct: 0, income: 298000, tests: "a2" }) },
     { id: "c", title: "Pass mangler", story: "Søkeren har møtt hos politiet uten pass og har ikke sagt hvorfor. Resten av søknaden ser ut til å være i orden.",
      facts: facts({ age: 45, id: "none", stayFrom: "2016-05-10", deduct: 0, income: 455000 }) },
     { id: "d", title: "For tidlig etter en bot", story: "Søkeren kom til Norge som barn og fyller alle de andre kravene. En bot fra juni 2025 gjør at det er for tidlig å få ja.",
      facts: facts({ age: 24, route: "under18", stayFrom: "2016-08-01", deduct: 0, income: 214000, tests: "school", penaltyDays: 14, penaltyDate: "2025-06-20" }) }
    ],
    about: {
     figures: [
      { value: "37 prosent", label: "av sakene om statsborgerskap ble avgjort automatisk i 2025, mot 39 prosent i 2024", source: "UDI, årsrapport 2025, side 33", url: "https://www.udi.no/globalassets/om-udi/arsrapport-2025.pdf" },
      { value: "14 måneder", label: "er ventetiden UDI oppgir for statsborgerskap", source: "UDI, side om ventetid, oppdatert 22. desember 2026", url: "https://www.udi.no/ventetid/statsborgerskap/?c=usa&h=1" },
      { value: "3 måneder", label: "eller mindre er den vanlige ventetiden når hele saken blir behandlet automatisk", source: "UDI, side om automatisk behandling, lest 27. desember 2026", url: "https://www.udi.no/ord-og-begreper/automatisk-behandling-av-soknader-om-norsk-statsborgerskap/" },
      { value: "95 prosent", label: "av søknadene ble innvilget i 2025", source: "UDI, side om ventetid, oppdatert 22. desember 2026", url: "https://www.udi.no/ventetid/statsborgerskap/?c=usa&h=1" },
      { value: "7 årsverk", label: "ble tatt ut av budsjettet for saksbehandling fra 2022. Det første målet, 70 prosent automatisk, «viste seg å være urealistisk»", source: "A-2 Norge, evaluering for UDI, 4. oktober 2022, side 7 og 29", url: "https://udi.no/globalassets/statistikk-og-analyse/sluttrapport_evaluering-av-arbeidet-med-automatisering-av-saksbehandling-i-udi.pdf" }
     ],
     analysis: [
      pt("UDI gjør allerede mye av dette. Det nye i prototypen er at søkeren ser hvilken regel som er brukt i hvert steg, og hva et menneske har vurdert.", ["auto"]),
      pt("De fleste får ja, men ventetiden er svært ulik. Se på hvem som må vente, ikke bare på hvor mange som får raskt svar.", ["id1", "auto"]),
      pt("Botid, inntekt og karenstid er regning. Et system kan regne likt hver gang og gi en dato når kravet er nådd.", ["stay", "inc", "table"]),
      pt("Identitet uten pass og unntak på grunn av helse er ikke regning. Tid som blir fri i de enkle sakene, bør brukes her. Evalueringen fra 2022 viser at reglene, og valget om bare å automatisere ja, satte grensen.", ["id2", "langEx"])
     ],
     alternatives: [
      { title: "Jus: skriv om kravene som stopper systemet", for: "Et forslag var på høring til 19. oktober 2026. Klarere regler kan gi flere raskt svar.", against: "Det samme forslaget gjør også kravet til botid strengere for mange.", source: "Høring om statsborgerloven og statsborgerforskriften", url: "https://www.regjeringen.no/no/dokumenter/horing-forslag-til-endringer-i-statsborgerloven-og-statsborgerforskriften-forenkling-harmonisering-og-automatisering/id3167225/" },
      { title: "Tjeneste: vis søkeren når kravene er nådd", for: "En kalkulator før søknaden kan vise botid, karenstid og hva som mangler. Det kan gi færre avslag.", against: "Opplysninger om straff og reiser må hentes trygt. En feil dato kan gi falskt håp." },
      { title: "Organisering: et eget team for saker uten pass", for: "Folk med erfaring og nok tid tar sakene som krever skjønn. Det kan gi likere vurderinger.", against: "Det krever folk som ellers ville tatt andre saker." }
     ],
     unsure: [
      "Diskriminering: Sammenlign automatisk svar, ventetid og avslag etter statsborgerskap, kjønn og alder, i en egen kontroll utenfor saksbehandlingen. Forskjeller må kunne forklares med lovens egne krav (likestillings- og diskrimineringsloven §§ 6 til 9).",
      "Er kravet til pass som er til å stole på, i praksis en indirekte forskjell mellom folk fra ulike land, og er forskjellen saklig, nødvendig og forholdsmessig?",
      "Når er det «åpenbart» at et pass viser rett identitet, og når er et skjønnsmessig svar «utvilsomt» nok til at systemet kan avgjøre alene?",
      "Kan UDI bruke gjennomsnittlig grunnbeløp når forskriften § 6-1 bare sier «grunnbeløpet»? Med beløpet fra 1. mai 2026 ville grensen vært 409 647 kroner.",
      "Skal søkeren få se og uttale seg om det politiet eller andre har opplyst, før UDI avslår (forvaltningsloven § 17)? Prototypen har ikke et eget steg for det.",
      "Gir brevet nok opplysninger om at systemet har avgjort saken, og er veien til et menneske enkel nok, særlig for den som ikke leser norsk godt?"
     ],
     left_out: [
      "Barn, tidligere norske borgere, nordiske borgere, EØS-borgere, statsløse og de som er gift eller samboer med en norsk borger. Prototypen spør derfor aldri om statsborgerskap. Før et avslag må en saksbehandler sjekke om en av disse reglene passer.",
      "Dommer fra utlandet, særreaksjoner, dommer med både fengsel og bot, mer enn to straffer og karenstid som er beregnet før 1. juni 2020.",
      "De andre unntakene fra prøvene, for eksempel personlige forutsetninger søkeren ikke har kontroll over, uføretrygd etter fylte 55 år og studier på norsk, og særregelen om identitet i forskriften § 1-3 tredje ledd.",
      "Reglene for hva søkeren kan få vite når politiet har en åpen sak. Prototypen lar saksbehandleren velge et brev som ikke nevner straffesaken.",
      "Gebyr, politiattestens alder, tilbakekall og hvordan reiser blir kontrollert.",
      "Den jevnlige kontrollen av automatiske vedtak som forskriften krever, vises ikke som et eget steg."
     ],
     solutions: [
      { title: "UDIs automatiske behandling av søknader om statsborgerskap", text: "UDI skriver at alle søknader blir helt eller delvis behandlet av datasystemet. En saksbehandler tar alltid saken når den skal avslås.", url: "https://www.udi.no/ord-og-begreper/automatisk-behandling-av-soknader-om-norsk-statsborgerskap/" }
     ]
    }
  });
  if (typeof module === "object") module.exports = { SERVICE, answer: (kind, given) => PROTO.answer(SERVICE, given) };
})();
