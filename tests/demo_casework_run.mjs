// Walks every case of a demo of whole cases.  node tests/demo_casework_run.mjs <demo folder>
// Every answer a person can give is tried, every step is overruled once, and the cases in tests.json are looked at too. Prints { faults: [...], rules: [...] } for tests/test_demo_casework.py.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { resolve } from "node:path";

const load = createRequire(import.meta.url), folder = resolve(process.argv[2]);
const { run } = load(resolve(folder, "../saksbehandling/engine.js")), { SERVICE: S } = load(folder + "/engine.js");
const faults = new Set(), hold = (ok, what) => { if (!ok) faults.add(what); };
const known = ids => ids.length > 0 && ids.every(id => Object.hasOwn(S.rules, id));
const broken = value => /undefined|NaN|\[object|null/.test(JSON.stringify(value, (key, x) => x === undefined || Number.isNaN(x) ? "undefined" : x === null ? "null" : x));
const used = new Set(S.steps.flatMap(s => s.rules));

function look(r, where) {
  hold(!broken([r.steps, r.outcome, r.letter || 0]), where + ": a value nobody filled in");
  for (const s of r.steps) {
    hold(known(s.rules), `${where}, step ${s.id}: no rule, or one that is not there`);
    s.rules.forEach(id => used.add(id));
    if (!s.question) continue;
    hold((S.asks || {})[s.id] || S.steps.find(x => x.id === s.id).noMore, `${where}, step ${s.id}: no words for the citizen`);
    hold(s.question.options.length > 1 && s.question.for.length && s.question.against.length, `${where}, step ${s.id}: a question without both sides`);
    for (const p of [...s.question.for, ...s.question.against]) hold(p.text && known(p.rules), `${where}, step ${s.id}: a point without a rule`);
  }
  if (r.letter) for (const p of r.letter.parts) { hold(p.text && p.rules.every(id => Object.hasOwn(S.rules, id)), where + ": a part of the letter that is empty or names a rule that is not there"); p.rules.forEach(id => used.add(id)); }
  if (["granted", "refused"].includes(r.status)) hold(r.letter && r.letter.parts.some(p => /klage/i.test(p.text)), where + ": the letter does not say how to complain");
  hold(!(r.alone && (r.status !== "granted" || r.steps.some(s => s.by === "human"))), where + ": the system decided alone where a person is needed");
  hold(!r.alone || S.auto.allowed, where + ": the system decided alone in a service where no rule lets it");
}
function walk(facts, human, where, depth = 0) {
  const r = run(S, facts, human), asked = r.steps.find(s => s.result === "ask");
  look(r, where);
  if (asked && depth < 6) for (const o of asked.question.options) walk(facts, { ...human, answers: { ...human.answers, [asked.id]: { value: o.value, reason: "test" } } }, `${where}, ${asked.id}=${o.value}`, depth + 1);
  return r;
}
for (const c of S.cases) {
  for (const f of S.fields) hold(f.id in c.facts, `case ${c.id}: no fact for the field ${f.id}`);
  for (const id of Object.keys(c.facts)) hold(S.fields.some(f => f.id === id), `case ${c.id}: the fact ${id} has no field`);
  const first = walk(c.facts, {}, "case " + c.id);
  hold(!run(S, c.facts, { review: true }).alone, `case ${c.id}: taken over by a person, and still decided by the system alone`);
  for (const s of first.steps) if (["yes", "no"].includes(s.result)) walk(c.facts, { overrides: { [s.id]: { reason: "test" } } }, `case ${c.id}, ${s.id} overruled`);
}
const { tests } = JSON.parse(readFileSync(folder + "/tests.json", "utf8")), because = o => Object.fromEntries(Object.entries(o || {}).map(([id, value]) => [id, { value, reason: "test" }]));
for (const t of tests) look(run(S, { ...S.cases.find(c => c.id === t.given.case).facts, ...t.given.facts }, { answers: because(t.given.answers), overrides: because(t.given.overrides) }), t.id);
for (const id of Object.keys(S.rules)) hold(used.has(id), `the rule ${id} is used nowhere`);
console.log(JSON.stringify({ faults: [...faults], rules: Object.entries(S.rules).map(([id, r]) => ({ id, ...r })) }));
