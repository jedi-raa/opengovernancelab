// Runs SIM Norge's model in node, on the data file named first and the source named second, and prints what the tests ask about.
const fs = require("fs");
const [data, source] = process.argv.slice(2), given = JSON.parse(fs.readFileSync(data, "utf8"));
const simModel = new Function(fs.readFileSync(source, "utf8") + "\nreturn simModel;")();
const { START, YEARS, INCOME, SPENDING } = simModel;
// The same model, which remembers the figures it asked for.
const asked = new Set(), Kept = Proxy;
const watching = new Function("Proxy", fs.readFileSync(source, "utf8") + "\nreturn simModel;")(function (o, { get }) { return new Kept(o, { get(t, k) { asked.add(k); return get(t, k); } }); });
const sim = watching.make(given), LEVERS = sim.LEVERS, oil2025 = given.figures.find(f => f.key === "oil_2025").value;
const sum = a => a.reduce((x, y) => x + y, 0), at = (path, y) => path[y - START], over = more => sim.base().map(term => ({ ...term, ...more }));
const go = (more = {}, world = {}, seed = 0) => sim.run(over(more), world, seed), course = sim.run(sim.base(), {}, 0);
const work = ages => sum(ages.map((n, a) => n * sim.atWork(a))), need = ages => sum(ages.map((n, a) => n * sim.careNeed(a)));
const year = a => ({ pop: a.pop, gap: a.gap, bal: a.bal, oil: a.oil, share: a.share, fund: a.fund, cod: a.cod, cutEm: a.cutEm });
const every = Object.fromEntries(Object.keys(LEVERS).map(k => [k, LEVERS[k].max])), least = Object.fromEntries(Object.keys(LEVERS).map(k => [k, LEVERS[k].min]));
const paths = [];
for (let seed = 0; seed < 25; seed++) for (const more of [{}, every, least]) paths.push(go(more, seed % 2 ? { heat: 2, trade: 25, oilPrice: 30, ret: 0 } : {}, seed));
const numbers = o => Object.entries(o).flatMap(([k, v]) => k === "draw" && v === null && !o.fund ? [] : typeof v === "object" ? numbers(v) : [v]);
let missing = null;
try { simModel.make({ ...given, figures: given.figures.filter(f => f.key !== "fund") }); } catch (e) { missing = e.message; }
// What if: each event alone, at the size and in the year its row says, with and without what makes the country ready.
const event = (e, more = {}) => ({ events: { [e.event]: { year: e.year, strength: 1, spread: e.spread, ...more } } });
const met = Object.fromEntries((given.events || []).map(e => { const y = e.event === "prices" ? e.year : e.year + e.spread - 1, pick = a => ({ share: a.share, gap: a.gap, room: a.room, gdpc: a.gdpc, pop: a.pop, fund: a.fund, bal: a.bal, freed: a.freed, oilP: a.oilP, interest: a.interest, costs: a.drives.costs });
  const w = event(e), path = sim.run(sim.base(), w, 0), before = path.every(a => a.y >= e.year || JSON.stringify(a) === JSON.stringify(at(course, a.y)));
  return [e.event, { before, without: pick(at(course, y)), with: pick(at(path, y)), ready: pick(at(sim.run(sim.prepared(sim.base(), e.event), w, 0), y)), end: pick(path[YEARS]), patented: pick(at(sim.run(sim.base(), event(e, { patented: true }), 0), y)) }]; }));
const everyEvent = Object.assign({}, ...(given.events || []).map(e => event(e, { year: 2028, strength: 1.5, spread: 1 }).events));
for (const seed of [0, 1, 2]) for (const more of [{}, every, least]) paths.push(go(more, { events: everyEvent, heat: 2, oilPrice: 30 }, seed));
const eventCode = "robots=2034_1_10,medicine=2035_1.5_12_1";
const budgets = [course[0], course[1], course[20]].map(a => { const b = sim.budget(a); return { b, in: sum(INCOME.map(k => b[k])), out: sum(SPENDING.map(k => b[k])) }; });
// What the fund gives, what is taken beyond the rule and what nobody can pay, in every year from 2027 of every path: also with an empty fund and with money to spare.
const rich = go({ tax: 10, pension: 4, migration: 2, tech: 1, health: 1, aid: 0 }, { ai: 1.5 });   // takes in more than it spends in the last years
const parts = [course, rich, go({}, { ret: 0, oilPrice: 30 }), ...paths].flatMap(p => p.slice(1).map(a => { const b = sim.budget(a), missing = b.over + b.unpaid, price = b.oil / a.cash || null;
  return { y: a.y, fund: b.fund, over: b.over, unpaid: b.unpaid, empty: a.fund === 0, off: Math.abs(missing / (a.drives.gdp * b.oil / a.cash) * 100 - Math.max(0, a.gap)), above: price === null ? 0 : (b.fund + b.over) / price - a.fund - a.cash, sums: Math.abs(sum(INCOME.map(k => b[k])) - sum(SPENDING.map(k => b[k]))) }; }));
const split = { years: parts.length, short: parts.filter(p => p.over > 0).length, unpaid: parts.filter(p => p.unpaid > 0).length, spare: parts.filter(p => p.fund < -1).length, noise: parts.filter(p => p.fund < 0 && p.fund > -.05).length, off: Math.max(...parts.map(p => p.off || 0)), above: Math.max(...parts.map(p => p.above)), sums: Math.max(...parts.map(p => p.sums)), least: Math.min(...parts.map(p => Math.min(p.over, p.unpaid))), course: parts.slice(0, YEARS).filter(p => p.over + p.unpaid > 0).map(p => p.y) };
const nominal = [2027, 2060].map(sim.nominal), goals = sim.goals(course);   // before `asked` is read, so that the goals' weights are among them
const fished = Object.fromEntries(["cod", "her"].map(k => [k, [.3, .5, .9, 1, 1.5, 2.5, 4].map(x => sim.allowed(x * given.fish[k].safe, given.fish[k]))]));
console.log(JSON.stringify({
  first: year(course[0]), y2027: { ...year(course[1]), deficit: course[1].deficit }, y2035: year(at(course, 2035)), y2050: year(at(course, 2050)), last: year(course[YEARS]),
  no_moves: go({ migration: 0 })[YEARS].pop, oil: Object.fromEntries([0, 1, 2].map(o => [o, at(go({ oil: o }), 2050).oil / oil2025])),
  work: Object.fromEntries(Object.entries(given.earlier).map(([y, ages]) => [y, work(ages)])), need: Object.fromEntries(Object.entries(given.earlier).map(([y, ages]) => [y, need(ages)])), need_2040: need(given.main_2040),
  asked: [...asked].filter(k => typeof k === "string"), missing, finite: paths.every(p => p.length === YEARS + 1 && p.every(a => numbers(a).every(Number.isFinite))), below_zero: paths.some(p => p.some(a => a.fund < 0 || a.pop <= 0 || a.cod < 0)),
  same_seed: JSON.stringify(go({}, {}, 7)) === JSON.stringify(go({}, {}, 7)), other_seed: JSON.stringify(go({}, {}, 7)) === JSON.stringify(go({}, {}, 8)), budgets, split,
  goals, fished, start: Object.keys(LEVERS).filter(k => !(sim.today[k] >= LEVERS[k].min && sim.today[k] <= LEVERS[k].max)),
  plans: given.plans.map(p => { const plan = sim.planOf(p.code); return { id: p.id, same: Boolean(plan) && sim.codeOf(plan) === p.code, end: plan && year(sim.run(plan, {}, 0)[YEARS]) }; }),
  codes: { none: sim.codeOf(sim.base()), back: sim.codeOf(sim.planOf("n1:")), bad: ["", "n1", "n2:oil=1", "n1:gull=1", "n1:oil=1_2", "n1:oil=x", "n1:oil=1e9"].map(sim.planOf), far: sim.codeOf(sim.planOf("n1:pension=99")) },
  nominal, met, event_names: Object.keys(simModel.EVENTS), event_code: sim.eventsCode(sim.eventsOf("e:" + eventCode)) === eventCode, event_bad: ["gull=2030_1_1", "robots=x", "robots=2030"].map(sim.eventsOf), event_far: sim.eventsOf("robots=1999_9_99"),
  way: { industry: [0, 3].map(industry => at(go({ industry }), 2045).gdp), sea: [3, 4].map(power => at(go({ power }), 2035).drives.costs), freed: Object.fromEntries(["health", "tech"].map(k => [k, 1 - at(go({ health: 0, tech: 0, [k]: 1 }), 2035).tech])), tax: at(go({ tax: 4 }), 2040).gap - at(course, 2040).gap, climate: at(go({ climate: 5 }), 2040).cutEm - at(course, 2040).cutEm, fishing: at(go({ catch: 1.8 }), 2045).cod - at(course, 2045).cod, robots: at(go({ robot: 1 }), 2045).hands, robots_2060: at(go({ robot: 1.5 }), 2060).hands, cut_cost_2035: (at(go({ climate: 8 }), 2035).drives.costs - at(course, 2035).drives.costs) / given.assumptions.flatMap(a => a.values).find(v => v.key === "tonne_public").value,
    ...Object.fromEntries([2036, 2045].flatMap(y => [["oil_" + y, at(go({ oil: 2 }), y).oil], ["oil_" + y + "_today", at(course, y).oil]])),
    ai_fails: at(go({ tech: 1, health: 1, office: 2 }, { ai: 0 }), 2060).gap - at(course, 2060).gap },
}));
