// ---- SIM Norge in pictures: eight places in Norway, drawn from one year of a path (sim_model.js). Every number in a picture is also in words under it. ----
// The colours are the drawings' own and the same by day and night: no text stands in a picture, and no meaning rests on a colour alone.
const simScene = (() => {
  const g = (tag, attrs, ...kids) => svg(tag, attrs || {}, ...kids), P = (d, fill, more) => g("path", { d, fill: fill || "none", ...more }), R = (x, y, width, height, fill, more) => g("rect", { x, y, width, height, fill, ...more });
  const C = (cx, cy, r, fill, more) => g("circle", { cx, cy, r, fill, ...more }), at = (x, y, size, ...kids) => g("g", { transform: `translate(${x} ${y})` + (size === 1 ? "" : ` scale(${size})`) }, ...kids);
  const line = (d, stroke, width, more) => P(d, null, { stroke, "stroke-width": width, ...more }), many = (n, of) => Array.from({ length: Math.max(0, Math.round(n)) }, (_, i) => of(i));
  const sky = () => R(0, 70, 300, 190, "#f5cf9b"), sea = () => [P("M0 165H300V260H0Z", "#1c6f80"), line("M0 188q25-6 50 0t50 0 50 0 50 0 50 0 50 0M0 226q25-6 50 0t50 0 50 0 50 0 50 0 50 0", "#3b93a1", 3)];
  const hills = (fill, y) => P(`M0 ${y}L48 ${y - 52} 88 ${y - 18} 140 ${y - 74} 190 ${y - 24} 236 ${y - 60} 300 ${y - 8}V260H0Z`, fill);
  const rig = (x, y, size) => at(x, y, size, line("M-20 0L-26 58M20 0L26 58M-23 30L23 52M23 30L-23 52", "#5b2c1e", 4), R(-32, -10, 64, 12, "#c1362a"), R(-26, -28, 26, 18, "#f4ead6"), R(0, -28, 12, 18, "#d8c9a8"), line("M14-10L20-52 26-10M16-24H24M18-38H22", "#5b2c1e", 3), P("M-50-36q4-14 10-16-2 10 4 14-4 8-14 2Z", "#d9591b"), line("M-32-20l-14-16", "#5b2c1e", 3));
  const pen = (x, y) => [g("ellipse", { cx: x, cy: y, rx: 27, ry: 9, fill: "#0f4a5a", stroke: "#f4ead6", "stroke-width": 4 }), P(`M${x - 9} ${y}q6-6 13 0l5-4v8l-5-4q-7 6-13 0Z`, "#f0906e")];
  // The ring without a colour keeps the hub in the middle of the rotor's own box, which it turns about (sim.css): every browser reads that box the same way.
  const edge = { stroke: "#48626d", "stroke-width": .9, "stroke-linejoin": "round" };
  const mill = (x, y, size, turn) => at(x, y, size, P("M-3 0L-1.6-56H1.6L3 0Z", "#fff", edge), at(0, -56, 1, g("g", { class: "sim-turn" }, C(0, 0, 32, "none"), ...[0, 120, 240].map(r => P("M-1.6 0L-3.8-9-1.2-31H.6L1.6 0Z", "#fff", { ...edge, transform: `rotate(${r + turn})` })), C(0, 0, 3.4, "#fff", edge))));
  // Turbines stand on a ridge, a line of points from left to right: spots says where along it, with the size of each.
  const onRidge = (ridge, spots) => i => { const [x, size] = spots[i], n = ridge.findIndex(([to]) => to >= x), [x0, y0] = ridge[n - 1], [x1, y1] = ridge[n]; return mill(x, Math.round(y0 + (y1 - y0) * (x - x0) / (x1 - x0)) + 3, size, i * 37); };
  const house = (x, y, fill) => at(x, y, 1, P("M0 0V-22L17-36 34-22V0Z", fill), line("M-4-20L17-39 38-20", "#3a2a26", 5), R(7, -17, 8, 9, "#ffe9a8"));
  const person = (x, y, fill, old) => at(x, y, 1, C(0, -25, 6, old ? "#fff" : "#c98d63"), P("M-7 0V-12q0-7 7-7t7 7V0Z", fill), old ? line("M11 0V-15", "#3a2a26", 2.5) : null);
  const fish = (x, y, size, fill) => at(x, y, size, P("M-14 0Q-4-8 8-2L15-7V7L8 2Q-4 8-14 0Z", fill)), box = (x, y, fill) => [R(x, y, 30, 13, fill), line(`M${x + 7.5} ${y + 2}v9M${x + 15} ${y + 2}v9M${x + 22.5} ${y + 2}v9`, "#0003", 2)];
  const robot = (x, y) => at(x, y, 1, R(-7, -13, 14, 13, "#e8eef0", { rx: 3, stroke: "#0f4a5a", "stroke-width": 2 }), C(-3, -7, 1.7, "#c1362a"), C(3, -7, 1.7, "#c1362a"), line("M0-13v-5", "#0f4a5a", 2));

  // How many of each thing a year has. The living picture beside the heading (sim_land.js) counts the same way.
  const COUNTS = { rigs: a => Math.max(a.oil > 8 ? 1 : 0, a.oil / 40), fish: a => Math.min(40, a.cod / 33), pens: a => Math.min(20, a.fish * 10), mills: a => Math.min(16, 2 + a.built / 7), bought: a => Math.min(16, a.buy / 110), sold: a => Math.min(16, a.sell / 110),
    smoke: a => Math.min(9, a.em / 5), people: a => Math.min(13, a.per80), robots: a => Math.min(9, a.freed / 28), coins: a => Math.min(48, a.fund / 1e3) };
  // The first seven on the green ridge, clear of the dam, and the rest smaller on the mountains behind. Drawn in the order they are built.
  const NEAR = [[48, 180], [88, 214], [140, 158], [190, 208], [236, 172], [300, 224]], FAR = [[0, 168], [48, 116], [88, 150], [140, 94], [190, 144], [236, 108], [300, 160]];
  const near = onRidge(NEAR, [[236, .82], [164, .78], [272, .72], [134, .7], [206, .68], [110, .62], [254, .56]]), far = onRidge(FAR, [[60, .5], [186, .5], [22, .46], [258, .5], [100, .46], [282, .46], [78, .46], [212, .46], [40, .5]]);
  const MOUNTAIN_MILLS = i => i < 7 ? near(i) : far(i - 7);
  const DRAWN = {
    shelf: a => [sky(), sea(), many(COUNTS.rigs(a), i => rig(46 + i % 3 * 100 + (i > 2 ? 46 : 0), i > 2 ? 186 : 142, i > 2 ? .95 : .72)), at(190, 232, 1, P("M-58 0H60L46 18H-46Z", "#7d2a20"), R(30, -20, 18, 20, "#f4ead6"))],
    ocean: a => [sky(), P("M0 118H300V260H0Z", "#1c6f80"), P("M0 160H300V260H0Z", "#145667"), P("M186 118h74l-12 17h-52Z", "#c1362a"), P("M204 118V98h20v20Z", "#f4ead6"), line("M236 118V84M236 88l-34 30M236 88l24 30", "#3a2a26", 2.5), many(COUNTS.fish(a), i => fish(26 + i * 47 % 262, 150 + i * 29 % 98, .75 + i % 3 * .16, i % 4 ? "#d9c48a" : "#efe0b2"))],
    coast: a => [sky(), hills("#6d8b7a", 165), sea(), many(COUNTS.pens(a), i => pen(38 + i % 4 * 74 + Math.floor(i / 4) % 2 * 12, 182 + Math.floor(i / 4) * 17))],
    mountains: a => { const low = Math.max(-14, Math.min(14, (a.supply - a.bal) * .9));   // a dry year has a low reservoir
      return [sky(), hills("#7f98a3", 168), P("M140 94l-16 24 14-5 12 8 8-10 12 4Z", "#fff"), hills("#4e7a63", 232), P(`M60 ${206 - low}H214L190 246H92Z`, "#2b8fa6"), P("M52 190L92 250H60L40 190Z", "#d6d8d2"), many(COUNTS.mills(a), MOUNTAIN_MILLS)]; },
    farms: a => { const dry = a.harv < .88;
      return [sky(), hills("#5d8a5e", 170), P("M0 168H300V260H0Z", dry ? "#c9ad62" : "#a9b45a"), many(10, i => P(`M${i * 30} 260L${110 + i * 8} 172H${116 + i * 8}L${i * 30 + 17} 260Z`, i < a.food / 10 ? dry ? "#a8803a" : "#e5b83c" : "#8b9c4c")), at(214, 178, 1, P("M0 0V-34L26-56 52-34V0Z", "#b3392b"), line("M-5-32L26-59 57-32", "#fff", 5), R(17, -24, 18, 24, "#fff"))]; },
    harbour: a => [sky(), P("M0 190H300V260H0Z", "#1c6f80"), P("M0 172H176V214H0Z", "#8d8a80"), line("M150 172V88H252M150 100L196 88M222 88v30", "#c07f13", 6), P("M170 204H298L284 232H186Z", "#7d2a20"), many(COUNTS.bought(a), i => box(6 + i % 4 * 33, 158 - Math.floor(i / 4) * 14, "#5f7f8c")), many(COUNTS.sold(a), i => box(178 + i % 4 * 29, 190 - Math.floor(i / 4) * 14, i < a.xOil / 110 ? "#5b2c1e" : i < (a.xOil + a.xFish) / 110 ? "#f0906e" : "#e2a32b"))],
    town: a => [sky(), hills("#6d8b7a", 160), R(0, 160, 300, 100, "#d9c7a0"), many(COUNTS.smoke(a), i => C(34 + i * 27, 92 + i * 17 % 22, 11 + i % 3 * 3, "#6b5a52", { opacity: .42 })), ["#e2a32b", "#b3392b", "#f4ead6", "#3f7f8c", "#e2a32b", "#b3392b"].map((fill, i) => house(8 + i * 48, i % 2 ? 188 : 180, fill)),
      many(COUNTS.people(a), i => person(18 + i % 7 * 30, i > 6 ? 250 : 226, i < a.per80 * a.share / 100 ? "#fff" : "#0f4a5a")), many(COUNTS.robots(a), i => robot(22 + i * 28, 206)), person(272, 250, "#8a6d9b", true)],
    fund: a => [sky(), hills("#4e7a63", 190), R(0, 190, 300, 70, "#38604f"), many(COUNTS.coins(a), i => at(28 + Math.floor(i / 8) * 41, 244 - i % 8 * 15, 1, P("M0 0v-9h36v9a18 6 0 0 1-36 0Z", "#c98a1c"), g("ellipse", { cx: 18, cy: -9, rx: 18, ry: 6, fill: "#f6cc5b" })))],
  };
  const flat = list => list.flat(9).filter(Boolean);
  return { places: Object.keys(DRAWN), draw: (place, a) => g("svg", { viewBox: "0 70 300 190", "aria-hidden": "true" }, flat([DRAWN[place](a)])), parts: { P, R, C, at, line, rig, pen, onRidge, house, person, fish, box, robot, COUNTS, flat } };
})();
