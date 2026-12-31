// Runs the game in two layers in node, on the data file named first and the sources of simModel and floorModel, and prints what the tests ask about.
const fs = require("fs");
const [data, ...sources] = process.argv.slice(2), given = JSON.parse(fs.readFileSync(data, "utf8"));
const floorModel = new Function(sources.map(f => fs.readFileSync(f, "utf8")).join("\n") + "\nreturn floorModel;")();
const start = floorModel.startOf(given), M = floorModel.make(given.floor, start), { NEEDS, PROJECTS, given: a } = M, last = floorModel.TERMS;
const lacks = st => Object.fromEntries(NEEDS.map(n => [n.id, st.needs[n.id].lack])), met = st => NEEDS.filter(n => st.needs[n.id].ok && !st.needs[n.id].half).map(n => n.id), end = (plan, over = {}, luck = true) => M.play(plan, { ...a, ...over }, luck)[last];
const homes = { pod1: 0, pod2: 1, pod3: 2, food30: 0 }, only = keys => Object.fromEntries(Object.entries(homes).filter(([k]) => PROJECTS.some(p => p.id === k) && (!keys || keys.includes(k))));
const plan = only(), tops = PROJECTS.filter(p => p.layer === "top" && !p.after), top = Object.fromEntries(tops.map(p => [p.id, 0])), small = st => ({ lacks: lacks(st), met: met(st), each: st.each, unit: st.unit, food: st.food, shared: st.shared, left: st.left, care: st.needs.care.short });
// Which assumptions change something when they are changed, in a game where everything is chosen as early as it can be.
const every = {}, early = p => p.after ? early(PROJECTS.find(x => x.id === p.after)) + 1 : 0; for (const p of PROJECTS) if (early(p) < last) every[p.id] = early(p);
const { plots: noPlots, pod_rules: noRules, ...without } = every, seen = x => JSON.stringify([every, without, {}].map(p => M.play(p, x))), was = seen(a);
const alone = p => p ? { ...alone(PROJECTS.find(x => x.id === p.after)), [p.id]: early(p) } : {}, changed = (k, more) => ({ ...a, [k]: a[k] * .9 + more });
// Where others have closed the hole already, the project is tried with only those it builds on.
const idle = Object.keys(a).filter(k => { const own = alone(PROJECTS.find(p => k.startsWith(p.id + "."))); return [.7, 2].every(more => seen(changed(k, more)) === was && JSON.stringify(M.play(own, a)) === JSON.stringify(M.play(own, changed(k, more)))); });
let missing = null; try { M.play({}, Object.fromEntries(Object.entries(a).filter(([k]) => k !== "wage"))); } catch (error) { missing = error.message; }
const code = M.codeOf(every);
console.log(JSON.stringify({
  needs: NEEDS.map(n => n.id), start, nothing: small(end({})), start_lacks: lacks(M.play({})[0]), known: lacks(M.play({})[0]), half: NEEDS.filter(n => M.play({})[0].needs[n.id].half).map(n => n.id), unknown: NEEDS.filter(n => !M.play({})[0].needs[n.id].known).map(n => [n.id, M.play({})[0].needs[n.id].ok]),
  top: small(end(top)), homes: small(end({ ...plan, plots: 0 })), no_plots: small(end(plan)), rules: small(end({ ...plan, plots: 0, pod_rules: 0 })), village: small(end({ ...plan, plots: 0, village: 0 })), village_eases: small(end({ ...plan, plots: 0, village: 0 }, { "village.eases": 100 })),
  village_alone: small(end({ ...plan, plots: 0, village: 0 }, { v_places: 1 })), dearer: small(end({ ...plan, plots: 0 }, { pod_trend: -2, food_trend: -2 })), unlucky: PROJECTS.filter(p => p.research).length && JSON.stringify(end(every)) !== JSON.stringify(end(every, {}, false)),
  idle, missing, back: JSON.stringify(M.planOf(code)) === JSON.stringify(every), bad: ["n1:x", "g1:gull=1", "g1:pod1=9", "g1:pod1=0,pod1=1", "g1:pod2=0", ""].map(M.planOf),
  plans: M.of("plan").map(r => [r.key, Object.keys(M.planOf(r.shape.code) || {}).length, small(end(M.planOf(r.shape.code)))]),
  usable: [M.usable({ wage: "x" }), M.usable({ gull: 1 }), M.usable({ trend_years: -1e9, pod_trend: 99 }), M.usable({ wage: a.wage + .1 }), M.usable({ wage: -999999 }), M.usable({ pod_trend: -2 })], after: PROJECTS.filter(p => p.after).map(p => M.stops({}, [p.id], 0)),
}));
