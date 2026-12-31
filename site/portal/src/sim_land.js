// ---- the living picture beside the heading of SIM Norge (the owner, 27 December 2026) -------------------------------------------------
// The country of the game in one landscape, put together from the same drawings and the same counts as the eight pictures in it (sim_scene.js).
// The years go by, from today to the last one, as they do when nobody chooses anything new: rigs go away, coins and mills come and go.
// Pressing it leads to the game. Like the pyramid on the front page it stands still for a reader who has asked for less motion, when it is
// out of sight, and while the pointer or the keyboard is on it. What moves between two years is CSS alone (sim.css).
const simLand = (() => {
  const YEAR = 1300, SAID = 4, REST = 4;      // milliseconds for a year, years for each place in the words, and years' worth of rest at the end
  const { P, R, C, at, line, rig, pen, onRidge, house, person, fish, box, robot, COUNTS, flat } = simScene.parts, g = (attrs, ...kids) => svg("g", attrs, ...kids);

  // The green hills, and where the turbines stand on them: clear of the crane, the dam and the barn, the first ones far apart.
  const RIDGE = [[250, 260], [330, 196], [400, 222], [470, 184], [560, 226], [640, 190], [720, 214]];
  const SPOTS = [[372, .8], [612, .8], [540, .74], [420, .74], [642, .7], [580, .66], [396, .56], [560, .5], [362, .5], [628, .52], [598, .52], [434, .52], [526, .5], [408, .48], [650, .46], [570, .46]];

  // The whole country, with as many of each thing as there can ever be. set(a) shows as many as there are in the year a.
  function picture() {
    const sets = [], crowd = (most, count, of) => { const all = Array.from({ length: most }, (_, i) => g({ class: "sim-thing" }, flat([of(i)]))); sets.push(a => { const n = Math.max(0, Math.round(count(a))); all.forEach((x, i) => x.classList.toggle("gone", i >= n)); }); return all; };
    const live = (name, i, ...kids) => g({ class: name, style: `animation-delay:${-(i * 1.37 % 7).toFixed(2)}s` }, ...flat(kids));
    const rows = Array.from({ length: 10 }, (_, i) => P(`M${548 + i * 18} 252L${590 + i * 11} 203H${597 + i * 11}L${559 + i * 18} 252Z`)), field = P("M536 252L584 203H720V252Z");
    const water = line("M-80 262q20-6 40 0" + "t40 0".repeat(22), "#3b93a1", 3), white = [];
    sets.push(a => { const dry = a.harv < .88; field.setAttribute("fill", dry ? "#c9ad62" : "#a9b45a"); rows.forEach((r, i) => r.setAttribute("fill", i < a.food / 10 ? dry ? "#a8803a" : "#e5b83c" : "#8b9c4c")); });
    const folk = crowd(13, COUNTS.people, i => { const x = person(368 + i % 7 * 27 + (i > 6 ? 13 : 0), i > 6 ? 293 : 285, "#0f4a5a"); white.push(x.children[1]); return x; });
    sets.push(a => white.forEach((x, i) => x.setAttribute("fill", i < a.per80 * a.share / 100 ? "#fff" : "#0f4a5a")));
    const node = svg("svg", { viewBox: "0 34 720 386", "aria-hidden": "true" }, ...flat([
      R(0, 0, 720, 260, "#f5cf9b"), C(610, 62, 26, "#fbe6bd"), P("M170 260L250 170 300 205 384 92 452 176 520 104 590 190 660 134 720 176V260Z", "#8ba3ad"),
      P("M384 92l-27 36 17-7 12 12 12-14 20 13Z M520 104l-21 25 13-4 10 9 9-10 17 6Z M660 134l-17 14 12-2 7 6 8-7 11 1Z", "#fff"), P("M" + RIDGE.map(p => p.join(" ")).join("L") + "V260Z", "#4e7a63"),
      at(26, -34, 1, P("M424 206h58l-9 26h-40Z", "#2b8fa6"), P("M426 228h54v14h-54Z", "#d6d8d2"), P("M446 242h14l5 34h-24Z", "#8fd0dd")),
      crowd(9, COUNTS.smoke, i => live("sim-drift", i, C(392 + i * 21, 150 + i * 17 % 26, 11 + i % 3 * 3, "#6b5a52", { opacity: .4 }))),
      crowd(16, COUNTS.mills, onRidge(RIDGE, SPOTS)),
      field, rows, at(664, 226, .8, P("M0 0V-34L26-56 52-34V0Z", "#b3392b"), line("M-5-32L26-59 57-32", "#fff", 5), R(17, -24, 18, 24, "#fff")),
      P("M0 262H360V420H0Z", "#1c6f80"), P("M0 330H360V420H0Z", "#145667"), P("M0 408q70-18 150-6t202 4V420H0Z", "#c9ad7a"), g({ class: "sim-wave" }, water),
      // the ground, cut open: the fund lies in a vault under the town
      P("M318 252H720V420H352Z", "#7a5a43"), P("M318 252H720V298H327Z", "#8aa25a"), R(356, 258, 364, 9, "#d9c7a0"), R(404, 310, 296, 94, "#3b2a22", { rx: 8 }), R(410, 316, 284, 82, "#523c31", { rx: 5 }),
      crowd(48, COUNTS.coins, i => at(418 + i % 12 * 22.6, 392 - Math.floor(i / 12) * 19, .58, P("M0 0v-20h36v20a18 6 0 0 1-36 0Z", "#c98a1c"), line("M0-7a18 6 0 0 0 36 0", "#a56d10", 2), svg("ellipse", { cx: 18, cy: -20, rx: 18, ry: 6, fill: "#f6cc5b" }))),
      ["#e2a32b", "#b3392b", "#f4ead6", "#3f7f8c", "#e2a32b"].map((fill, i) => house(368 + i * 40, 254, fill)), folk, crowd(9, COUNTS.robots, i => robot(552 + i * 16, 292)), at(704, 291, 1, person(0, 0, "#8a6d9b", true)),
      // the sea, cut open as well: what is fished under it, and what is fetched and sold on it
      crowd(6, COUNTS.rigs, i => rig(26 + i % 3 * 50 + (i > 2 ? 22 : 0), i > 2 ? 232 : 216, i > 2 ? .82 : .6)),
      live("sim-bob", 1, P("M176 243H312L300 266H188Z", "#7d2a20"), R(290, 224, 15, 19, "#f4ead6"), crowd(16, COUNTS.sold, i => at(182 + i % 4 * 26, 230 - Math.floor(i / 4) * 12, .84, box(0, 0, i < 8 ? "#5b2c1e" : i < 10 ? "#f0906e" : "#e2a32b")))),
      crowd(20, COUNTS.pens, i => live("sim-bob", i, at(34 + i % 7 * 42 + Math.floor(i / 7) % 2 * 16, 280 + Math.floor(i / 7) * 15, .62, pen(0, 0)))),
      crowd(40, COUNTS.fish, i => live("sim-swim", i, fish(20 + i * 47 % 292, 334 + i * 29 % 62, .6 + i % 3 * .16, i % 4 ? "#d9c48a" : "#efe0b2"))),
      P("M306 252H356V276H322Z", "#8d8a80"), line("M340 252V160H262M340 174L296 160M284 160v22", "#c07f13", 5), crowd(16, COUNTS.bought, i => at(326 + i % 3 * 17, 244 - Math.floor(i / 3) * 8, .52, box(0, 0, "#5f7f8c"))),
    ]));
    return { node, set: a => sets.forEach(f => f(a)) };
  }

  // course: the years of the path as they stand now, words: what each place is called and says in a year, toPlay: leads to the game, worked: says what the numbers rest on.
  function part({ course, start, words, toPlay, worked }) {
    const { node, set } = picture(), year = el("b", {}), said = el("span", {}), way = toPlay(node);
    way.setAttribute("aria-label", "Gå til spillet. Bildet viser Norge år for år hvis vi fortsetter som i dag.");
    const box = el("div", { class: "sim-land not-in-note", role: "group", "aria-label": "Norge i spillet" }, way, el("p", { class: "says" }, year, " ", said), el("p", { class: "more" }, "Hvis vi fortsetter som i dag. ", worked()));
    let i = 0, timer = 0, seen = true, held = false;
    const still = matchMedia("(prefers-reduced-motion: reduce)");
    function show() {
      const years = course(), now = Math.min(i, years.length - 1), a = years[now], all = Object.values(words(a)), [place, number, of] = all[Math.floor(now / SAID) % all.length];   // the number is that year's own
      set(a); year.textContent = start + now; said.replaceChildren(place + ": ", el("strong", {}, number), " " + of);
    }
    const step = () => { if (!box.isConnected) { left(); return; } i = i + 1 >= course().length + REST ? 0 : i + 1; show(); };
    // Between two years nothing else is worked out, so a slow machine has little to do.
    const go = () => { const may = seen && !held && !still.matches && !document.hidden; box.classList.toggle("held", !may); if (may && !timer) timer = setInterval(step, YEAR); if (!may) { clearInterval(timer); timer = 0; } };
    const on = { pointer: false, keys: false }, hold = (what, is) => e => { on[what] = is && (what === "pointer" ? e.pointerType !== "touch" : e.target.matches(":focus-visible")); held = on.pointer || on.keys; go(); };
    box.addEventListener("pointerenter", hold("pointer", true)); box.addEventListener("pointerleave", hold("pointer", false)); box.addEventListener("focusin", hold("keys", true)); box.addEventListener("focusout", hold("keys", false));
    const sight = new IntersectionObserver(rows => { seen = rows.at(-1).isIntersecting; go(); });
    function left() { clearInterval(timer); sight.disconnect(); still.removeEventListener("change", go); document.removeEventListener("visibilitychange", go); }
    sight.observe(box); still.addEventListener("change", go); document.addEventListener("visibilitychange", go);
    show(); go(); return box;
  }
  return { part, picture };
})();
