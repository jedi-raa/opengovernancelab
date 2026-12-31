// SIM Norge in two layers (the owner, 27 December 2026): the floor, which is the thirteen things nobody should lack, and the economy on top of it.
// Each need is counted for itself and never averaged. The economy pays for the floor and shares people with it, and never counts as a need that is met.
// Every number comes with the data (simulator.json, `floor`), written by a language model with its reason. What stands here is the form of each reckoning.
// How much the state can spend, how much the economy makes and how many work are taken from simModel on today's course.
const floorModel = (() => {
  const YEARS = [2026, 2030, 2034, 2038, 2042, 2046, 2050], TERMS = YEARS.length - 1, LAYERS = ["floor", "top"];
  // What a project can do to a need, and the numbers a project can have besides. A project says which by the name of the key: income.lack_food.
  const EFFECTS = ["lack", "supply", "less", "cheaper"];

  // What the floor starts from in the rest of SIM Norge. The care that will need more people is taken out of today's course, because the player hires those here.
  function startOf(data) {
    const M = simModel.make(data), path = M.run(M.base(), M.WORLD, 0), figure = key => data.figures.find(f => f.key === key).value, at = YEARS.map(y => path[y - simModel.START]);
    return { spare: at.map(a => -a.gap * a.gdp / 100), care: at.map(a => a.careFte - at[0].careFte), value: at[0].gdp, workers: figure("work_years"), growth: M.WORLD.growth };
  }

  function make(rows, start) {
    const of = about => rows.filter(r => r.about === about).sort((x, y) => x.shape.order - y.shape.order), values = rows.flatMap(r => r.values), given = Object.fromEntries(values.map(v => [v.key, v.value]));
    const PROJECTS = of("project").map(r => ({ ...r.shape, id: r.key, row: r })), NEEDS = of("need").map(r => ({ ...r.shape, id: r.key, title: r.title, promise: r.text, row: r })), known = new Set(PROJECTS.map(p => p.id));
    for (const p of PROJECTS) p.does = r => EFFECTS.flatMap(e => p.row.values.filter(v => v.key.startsWith(`${p.id}.${e}_`)).map(v => [e, v.key.slice(`${p.id}.${e}_`.length), v.key])).filter(([, on]) => !r || on === r);
    // The assumptions this cannot do without. A missing one stops the model, as in simModel.
    const must = (a, k) => { if (!Number.isFinite(a[k])) throw new Error(`SIM Norge mangler antakelsen «${k}»`); return a[k]; };

    // plan: { project: the term it starts in }. a: the assumptions. luck: whether research works. Returns seven states, one for each year in YEARS.
    function play(plan, a = given, luck = true) {
      const need_ = k => must(a, k), of1 = (p, k) => a[`${p.id}.${k}`] || 0, turns = p => of1(p, "ramp") || 1, from = p => plan[p.id] ?? Infinity;
      const on = (p, s) => p.research && !luck ? 0 : Math.max(0, Math.min(1, (s - from(p) - of1(p, "wait")) / turns(p)));     // how much of what a project does is there in state s
      const total = (s, k) => PROJECTS.reduce((x, p) => x + on(p, s) * placed(p) * of1(p, k), 0), since = (p, s) => s - from(p);
      // Where the kommuner have not made plots ready when the homes are ordered, only some of them find a place. The first few, which wait for no other, always do.
      const placed = p => !p.homes || !p.after && !of1(p, "extra") || (plan.plots ?? Infinity) <= from(p) ? 1 : need_("pod_plots") / 100;
      // Homes in small communities, in thousands: a share of those ordered once that is chosen.
      const joins = p => p.homes && (plan.village ?? Infinity) <= from(p) && from(p) < Infinity ? of1(p, "units") * placed(p) * need_("v_share") / 100 : 0;
      const inVillages = s => PROJECTS.reduce((x, p) => x + on(p, s) * joins(p), 0), size = Math.max(1, need_("v_homes")), villages = s => inVillages(s) / size, sharing = Math.max(1, need_("v_places"));      // so many of them share each workshop, in a building that is there already
      const people = { health: need_("s_health"), care: need_("s_care"), school: need_("s_school") }, have = { ...people }, base = start.workers - need_("floorpeople"), states = [], eased = { care: 0, school: 0 };
      let power = start.value * base / start.workers, bare = power;
      const first = Math.min(...PROJECTS.filter(p => p.homes).map(from)), rules = PROJECTS.find(p => p.id === "pod_rules");
      for (let s = 0; s <= TERMS; s++) {
        if (s) for (const n of Object.keys(people)) {
          people[n] += (n === "school" ? need_(s < 3 ? "g_school1" : "g_school2") : need_("g_" + n)) - PROJECTS.reduce((x, p) => x + (on(p, s) > 0 ? of1(p, "less_" + n) : 0), 0);
          if (n in eased) {      // homes that spare people in care or in school
            const now = (n === "care" ? PROJECTS.reduce((x, p) => x + (p.homes ? on(p, s) * placed(p) * of1(p, "units") * of1(p, "eases") : 0), 0) + inVillages(s) * need_("village.eases") : inVillages(s) * need_("village.learns")) / 1000;
            people[n] -= now - eased[n]; eased[n] = now;
          }
          have[n] = from(PROJECTS.find(p => p.fills === n)) < s ? people[n] : Math.min(have[n], Math.max(people[n], 0));
        }
        const st = { year: YEARS[s], needs: {} };
        for (const n of NEEDS) {
          const o = st.needs[n.id] = { lack: null, supply: null, target: null, short: 0 };
          if (a["l_" + n.id] !== undefined) o.lack = Math.max(0, a["l_" + n.id] - total(s, "lack_" + n.id));
          if (n.staff) { o.supply = have[n.id] / people[n.id] * 100; o.target = need_("t_staff"); o.short = Math.max(0, people[n.id] - have[n.id]); o.lack = (o.lack || 0) + o.short * need_("each_" + n.id); }
          if (n.supply) { o.supply = need_("d_" + n.id) + (s ? a["f_" + n.id] || 0 : 0) + total(s, "supply_" + n.id); o.target = need_("t_" + n.id); }
          o.known = o.lack !== null || o.supply !== null; o.enough = o.supply === null || o.supply >= o.target - 1e-9; o.reached = o.lack === null || o.lack < need_("limit"); o.ok = o.known && o.enough && o.reached;
          o.half = Boolean(n.staff) && a["l_" + n.id] === undefined;      // enough people at work, but nobody has counted who goes without: never called met
        }
        // Prices follow a trend for some years. What the food is made of follows the world's prices, and stands still here.
        const lasts = need_("trend_years"), fall = pct => (1 - pct / 100) ** Math.min(4 * s, lasts), world = need_("food_world") / 100, foodPrice = world + (1 - world) * fall(need_("food_trend"));
        const running = PROJECTS.filter(p => from(p) <= s), off = k => 1 - PROJECTS.reduce((x, p) => x + on(p, s) * of1(p, k), 0) / 100;
        const runs = p => of1(p, "year") * (p.food ? foodPrice : 1) * PROJECTS.reduce((x, q) => x * (on(q, s) ? 1 - of1(q, "cheaper_" + p.id) / 100 : 1), 1);
        // A house gets cheaper when somebody orders many like it, year after year, and more slowly until one approval holds for the whole country.
        const ordered = Math.max(0, Math.min(4 * (s - first), lasts)) || 0, trend = need_("pod_trend"), slow = trend > 0 && !(rules && on(rules, s) > 0) ? need_("pod_slow") / 100 : 1;
        const house = need_("pod_price") * (1 - slow * trend / 100) ** ordered * off("save"), ground = need_("pod_ground") * fall(need_("ground_trend")) * off("easier") + need_("pod_land"), unit = house + ground;
        const building = p => since(p, s) >= 0 && since(p, s) < turns(p);
        const homes = p => p.homes ? of1(p, "units") * placed(p) * ((building(p) ? (unit + of1(p, "extra")) / (4 * turns(p)) : 0) + need_("pod_run") * Math.min(1, since(p, s) / turns(p))) : 0;
        const leaders = villages(s) / sharing * need_("v_lead"), wage = need_("wage"), shared = PROJECTS.reduce((x, p) => x + (building(p) ? joins(p) / size / sharing * need_("v_shared") / (4 * turns(p)) : 0), 0) + villages(s) / sharing * need_("v_run") + leaders * wage;
        const hired = Object.keys(people).reduce((x, n) => x + have[n] - need_("s_" + n), 0), at = layer => running.filter(p => p.layer === layer);
        const busy = layer => at(layer).filter(p => !p.homes || building(p)).reduce((x, p) => x + of1(p, "people"), 0);      // those who set up homes are done when the homes stand
        const spend = layer => at(layer).reduce((x, p) => x + runs(p) + homes(p) + (from(p) === s ? of1(p, "once") / 4 : 0), 0);
        st.floorPeople = need_("floorpeople") + hired + leaders + busy("floor"); st.topPeople = start.workers + need_("moreworkers") * s - st.floorPeople;
        if (s) { const g = start.growth / 100, more = PROJECTS.reduce((x, p) => x + on(p, s - .5) * of1(p, "grow"), 0) / 100; power *= (1 + g + more) ** 4; bare *= (1 + g) ** 4; }
        st.value = power * st.topPeople / base; st.each = st.value / (start.value * base / start.workers) / (1 + need_("popgrowth") / 100) ** s * 100;
        st.income = start.spare[s] + start.care[s] * wage + need_("share") / 100 * (st.value - bare * (base + need_("moreworkers") * s) / base);
        st.used = spend("floor") + shared + hired * wage + spend("top"); st.left = st.income - st.used;
        Object.assign(st, { house, ground, unit, food: need_("food_day") * foodPrice, villages: villages(s), inVillages: inVillages(s), shared, begun: running.filter(p => p.layer === "floor" && from(p) === s).reduce((x, p) => x + of1(p, "people"), 0) });
        states.push(st);
      }
      // Those hired during a term are part of what the floor may get in that term.
      states.forEach((st, s) => {
        const next = states[s + 1];
        st.peopleLeft = need_("move") - (next ? next.floorPeople - st.floorPeople + st.begun - next.begun : 0);
        st.stepLeft = need_("step") - (st.used - (s ? states[s - 1].used : 0)); st.free = Math.min(st.left, st.stepLeft);
      });
      return states;
    }

    // Takes a project out of a plan, and those that build on it.
    function without(plan, id) { const { [id]: gone, ...rest } = plan; return PROJECTS.filter(p => p.after === id && rest[p.id] !== undefined).reduce((left, p) => without(left, p.id), rest); }
    // Why these cannot start in this term, or null: { after: the project that must run first }, { lacks: "people" } or { lacks: "money" }.
    function stops(plan, ids, term, a = given, luck = true) {
      for (const p of PROJECTS.filter(x => ids.includes(x.id))) if (p.after && !(plan[p.after] < term)) return { after: p.after };
      const before = play(plan, a, luck)[term], then = play({ ...plan, ...Object.fromEntries(ids.map(i => [i, term])) }, a, luck)[term];
      return then.peopleLeft < -.05 && then.peopleLeft < before.peopleLeft ? { lacks: "people" } : then.free < -.05 && then.free < before.free ? { lacks: "money" } : null;
    }
    // A plan as it stands in the address: g1:pod1=0,food30=0. The number is the term.
    const codeOf = plan => "g1:" + PROJECTS.filter(p => plan[p.id] !== undefined).map(p => p.id + "=" + plan[p.id]).join(",");
    function planOf(code) {
      const [, list] = /^g1:(.*)$/.exec(code || "") || [];
      if (list === undefined) return null;
      const plan = {};
      for (const one of list.split(",").filter(Boolean)) { const [, id, term] = /^([a-z0-9_]+)=([0-5])$/.exec(one) || []; if (!known.has(id) || id in plan) return null; plan[id] = Number(term); }
      return PROJECTS.every(p => plan[p.id] === undefined || !p.after || plan[p.after] < plan[p.id]) ? plan : null;
    }
    // Changes to the assumptions the model can reckon with. Anything else gives null.
    // An amount cannot be below zero. A yearly change, or what a project does to something, can.
    const CAN_FALL = /^(g_|f_|popgrowth$)|_trend$|\.(grow|eases|learns|less_\w+|supply_\w+|lack_\w+)$/;
    function usable(changes) {
      if (Object.entries(changes).some(([k, v]) => v < 0 && !CAN_FALL.test(k))) return null;
      const kept = Object.fromEntries(Object.entries(changes).filter(([k, v]) => Object.hasOwn(given, k) && Number.isFinite(v) && v !== given[k])), all = Object.fromEntries(PROJECTS.filter(p => !p.after).map(p => [p.id, 0]));
      const fine = plan => play(plan, { ...given, ...kept }).every(st => [st.each, st.left, st.unit, st.food, st.peopleLeft].every(Number.isFinite) && st.unit >= 0 && st.topPeople > 0 && Object.values(st.needs).every(o => o.supply === null || Number.isFinite(o.supply) && o.supply >= 0));
      try { return fine({}) && fine(all) ? kept : null; } catch (error) { return null; }
    }
    return { of, NEEDS, PROJECTS, given, play, without, stops, codeOf, planOf, usable };
  }
  return { YEARS, TERMS, LAYERS, make, startOf };
})();
