/* The shared engine. A service is data plus small pure functions; this file runs its steps in order and keeps the account of
   what each step found, which rules it used and who decided. It has no page code, so the tests run it in Node. */
(function (root) {
  const services = [];
  const DEFAULT_REASONS = ["Opplysningen i registeret er feil", "Det finnes dokumentasjon systemet ikke har sett", "Særlige forhold i saken", "Systemet har brukt regelen feil"];
  const FIXED_REASONS = ["Systemet har brukt regelen feil"];   /* a wrong fact is corrected among the facts, so that the sums follow */
  /* A person may always ask for more before answering, unless the service or the step says that waiting would harm. */
  const MORE = { value: "_more", label: "Jeg må vite mer før jeg kan svare", result: "missing", text: "Saksbehandleren trenger å vite mer før dette kan avgjøres.", reasons: ["Forklaringen må dokumenteres", "Opplysningene spriker", "Jeg vil snakke med søkeren først"] };

  /* human = {answers: {stepId: {value, reason}}, overrides: {stepId: {reason}}} */
  function run(service, facts, human) {
    human = human || {}; let more = null;
    const answers = human.answers || {}, overrides = human.overrides || {};
    const ctx = { f: Object.assign({}, facts), v: {}, r: {} };
    const steps = [];
    let end = null;
    for (const step of service.steps) {
      const row = { id: step.id, title: step.title, rules: step.rules.slice(), by: "system", result: "", text: "", calc: [] };
      steps.push(row);
      if (end) { row.result = "waiting"; continue; }
      if (step.when && !step.when(ctx)) { row.result = "skip"; row.text = step.skipText || "Gjelder ikke i denne saken."; ctx.r[step.id] = "skip"; continue; }
      const got = step.run(ctx);
      row.result = got.result; row.text = got.text; row.calc = got.calc || [];
      if (got.rules) row.rules = got.rules.slice();
      if (got.result === "ask") {
        row.by = "human"; row.question = service.noMore || step.noMore ? got.question : Object.assign({}, got.question, { options: got.question.options.concat([MORE]) });
        const answer = answers[step.id], option = answer && row.question.options.find((o) => o.value === answer.value);
        if (option) {
          row.result = option.result; row.answer = { value: option.value, label: option.label, reason: answer.reason };
          if (option === MORE) more = row;
          row.text = option.text || option.label; Object.assign(ctx.v, option.set || {});
        } else end = "ask";
      } else {
        Object.assign(ctx.v, got.set || {});
        const over = overrides[step.id];
        if (over && (got.result === "yes" || got.result === "no")) {
          row.by = "human"; row.overridden = { from: got.result, text: got.text, reason: over.reason };
          row.result = got.result === "yes" ? "no" : "yes";
          row.text = row.result === "yes" ? "Saksbehandler har satt vilkåret som oppfylt." : "Saksbehandler har satt vilkåret som ikke oppfylt.";
        }
      }
      ctx.r[step.id] = row.result;
      if (row.result === "missing") end = "missing";
      if (row.result === "no" && !step.goOn) end = "refused";
    }
    const status = end || "granted";
    const out = { steps, status, ctx };
    out.outcome = service.outcome(ctx, out);
    if (more) out.outcome = { title: "Saksbehandleren trenger å vite mer", lines: [] };
    /* human.review: a person has taken the case over, so nothing in it is decided by the system alone. */
    out.touched = !!human.review || steps.some((s) => s.by === "human");
    /* The system may finish alone only when everything is granted in full, no person was needed and the service says the law opens for it. */
    out.alone = status === "granted" && !out.touched && !out.outcome.partial && !!service.auto.allowed;
    out.letter = status === "ask" ? null : more ? askMore(service, more) : service.letter(ctx, out);
    return out;
  }
  const askMore = (service, row) => {
    const what = (service.asks || {})[row.id], note = service.moreNote || { text: "" }, last = day(addDays(PROTO.TODAY, 14));
    const how = { "Forklaringen må dokumenteres": "Har du noe som viser hvordan dette er, kan du sende det til oss. Har du ikke det, kan du forklare med egne ord, skriftlig eller på telefon.", "Opplysningene spriker": "Noen av opplysningene i saken passer ikke sammen. Skriv eller ring og forklar hvordan det henger sammen." }[row.answer.reason] || "Vi vil gjerne snakke med deg først. Vi tar kontakt, så du kan fortelle med egne ord.";
    const parts = [{ text: "En saksbehandler har sett på saken, men trenger å vite mer om " + (what || "saken") + " før den kan avgjøres.", rules: row.rules },
      { text: how + " Gi oss gjerne svar innen " + last + ". Trenger du mer tid, si fra. Fristen på 14 dager er valgt for prototypen.", rules: row.rules },
      { text: "Ingenting er avgjort ennå, og du har ikke fått nei. Vi går videre når vi har snakket med deg eller fått svar.", rules: row.rules }];
    if (note.text) parts.push({ text: note.text, rules: note.rules.length ? note.rules : row.rules });
    return { title: "Vi trenger å vite mer", parts };
  };
  function print(text) {   /* a short fingerprint of the quoted law text, so that a later change in the text shows */
    let a = 0xdeadbeef, b = 0x41c6ce57;
    for (let i = 0; i < text.length; i++) { const c = text.charCodeAt(i); a = Math.imul(a ^ c, 2654435761); b = Math.imul(b ^ c, 1597334677); }
    a = Math.imul(a ^ (a >>> 16), 2246822507) ^ Math.imul(b ^ (b >>> 13), 3266489909);
    b = Math.imul(b ^ (b >>> 16), 2246822507) ^ Math.imul(a ^ (a >>> 13), 3266489909);
    return (b >>> 0).toString(16).padStart(8, "0") + (a >>> 0).toString(16).padStart(8, "0");
  }
  const kr = (n) => Math.round(n).toString().replace(/\B(?=(\d{3})+$)/g, "\u00a0") + "\u00a0kr";
  const months = ["januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember"];
  const day = (iso) => { const [y, m, d] = iso.split("-").map(Number); return d + ". " + months[m - 1] + " " + y; };
  const addDays = (iso, n) => new Date(Date.parse(iso + "T00:00:00Z") + n * 864e5).toISOString().slice(0, 10);
  const daysBetween = (a, b) => Math.round((Date.parse(b + "T00:00:00Z") - Date.parse(a + "T00:00:00Z")) / 864e5);
  /* A test case: the facts of an invented case, what is changed in it and what a person answers. Only what the test asks to see comes back. */
  function answer(service, given) {
    const because = (o) => Object.fromEntries(Object.entries(o || {}).map(([id, value]) => [id, { value, reason: "test" }]));
    const r = run(service, Object.assign({}, service.cases.find((c) => c.id === given.case).facts, given.facts), { answers: because(given.answers), overrides: because(given.overrides) });
    const stop = r.steps.find((s) => ["ask", "missing", "no"].includes(s.result));
    const seen = Object.assign({}, r.ctx.v, { status: r.status, alone: r.alone, at: stop && stop.id });
    return Object.fromEntries(given.show.map((k) => [k, seen[k] === undefined ? null : seen[k]]));
  }
  const PROTO = root.PROTO = { services, add: (s) => { services.push(s); return s; }, run, answer, print, kr, day, addDays, daysBetween, DEFAULT_REASONS, FIXED_REASONS, TODAY: "2026-12-28" };
  if (typeof module === "object") module.exports = PROTO;
})(typeof window === "undefined" ? globalThis : window);
