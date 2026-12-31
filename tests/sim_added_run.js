// Runs SIM Norge's model in node with what a map game lays on top (issue #1181), and prints what test_simulator_added.py asks about. Arguments: the data file and the model's source.
const fs = require("fs");
const [data, source] = process.argv.slice(2), given = JSON.parse(fs.readFileSync(data, "utf8"));
const simModel = new Function(fs.readFileSync(source, "utf8") + "\nreturn simModel;")(), { START, YEARS } = simModel, sim = simModel.make(given);
const every = v => Array(YEARS + 1).fill(v), from = (y, v) => every(0).map((_, t) => START + t >= y ? v : 0), base = sim.base();
const office = given.assumptions.flatMap(a => a.values), of = key => office.find(v => v.key === key).value;
// Nothing added: noughts for what is added, ones for what is left, and the model's own ceilings.
const nothing = { ...Object.fromEntries(["cost", "sell", "buy", "add", "power", "caught", "people", "lift", "grown", "ease", "leap", "desk"].map(k => [k, every(0)])), ...Object.fromEntries(["cleanOil", "cleanFarm", "cleanRest"].map(k => [k, every(1)])), most: of("office_most"), leaves: of("office_leaves") };
const go = (world = {}, plan = base, seed = 0) => sim.run(plan, world, seed), added = more => go({ added: { ...nothing, ...more } }), at = (path, y) => path[y - START];
const pick = a => Object.fromEntries(["deficit", "gdp", "bal", "food", "sell", "buy", "cutEm", "careFte", "gap", "fund", "aiWork", "aiPower", "aiBill", "trade"].map(k => [k, a[k]]));
const rules = { tax_step: .25, tax_part: .6, spent_most: 12, above: [0, 0], krone: [1, 2], sell: [1, 2] };      // round numbers for the test, not the game's
const usual = go({ rules }).map(a => a.spent), taxed = base.map(q => ({ ...q, tax: 1 })), spend = { ...nothing, cost: from(2030, 60) };
const y = 2035, link = { twh: .01, kr: .05, home: every(.5), more: from(2030, 100) };
console.log(JSON.stringify({
  same: [0, 1, 7].every(seed => JSON.stringify(go({ added: nothing }, base, seed)) === JSON.stringify(go({}, base, seed))),
  plain: pick(at(go(), y)), before: Object.fromEntries(["cost", "people"].map(k => [k, JSON.stringify(added({ [k]: from(2030, 10) }).slice(0, 4).map(pick)) === JSON.stringify(go().slice(0, 4).map(pick))])),
  with: Object.fromEntries(Object.entries({ cost: 10, sell: 10, buy: 10, add: 10, power: 5, caught: 2, people: 20, grown: 3, ease: .1, leap: .5 }).map(([k, v]) => [k, pick(at(added({ [k]: from(2030, v) }), y))])),
  clean: pick(at(added({ cleanRest: every(.5) }), y)),
  link: pick(at(go({ link }), y)), all_home: pick(at(go({ link: { ...link, home: every(1) } }), y)), no_link: pick(at(go(), y)),
  tax: { at_once: at(go({}, taxed), 2027).gap - at(go(), 2027).gap, by_steps: [2027, 2029, 2032].map(q => at(go({ rules }, taxed), q).gap - at(go({ rules }), q).gap) },
  above: at(go({ rules: { ...rules, above: [0, 20] } }), y).deficit === at(go({ rules }), y).deficit && at(go({ rules: { ...rules, above: [0, 20] } }), y).gap - at(go({ rules }), y).gap,
  krone: { calm: at(go({ rules, usual }), y).pressed, spent: at(go({ rules, usual, added: spend }), y).pressed, dear: at(go({ rules, usual, added: spend }), y).dear, fewer: at(go({ rules, usual, added: spend }), y).fewer, event: at(go({ rules, usual, added: spend, quiet: from(2030, 60) }), y).pressed },
  pressing: [sim.pressing([1], [1, 2]), sim.pressing([1, 1], [1, 2]), sim.pressing([1, 1, 1, 1], [1, 2]), sim.pressing([1, 1, 0], [1, 2])],
  luck: [1, .25, 0].map(luck => Math.max(...[1, 2, 3, 4].map(seed => Math.abs(at(go({ luck }, base, seed), 2050).oilP - at(go({}, base, 0), 2050).oilP)))),
}));
