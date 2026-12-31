// ---- whom a law or a service is about ------------------------------------------------------------------------------------------
// Said in words where one law or service is shown. There were bubbles for the groups round the pyramid; the owner took them out
// on 27 December 2026, when the spending on the right side came to say who gets the money. Which law or service concerns which
// group is a language model's reading, made before the build and looked up in the law's own words, so it is marked where it stands.
const pyramidGroups = (() => {
  const REGULATED = 0, RECEIVES = 1, COLOURS = ["--duty", "--gives"], DOES = ["får plikter eller grenser", "får en rett, en tjeneste eller penger"];
  let data = null, of = new Map();
  // `nodes` is the pyramid's own list; a tie names a place in it.
  function read(groups, nodes) {
    data = groups; of = new Map();
    for (const [g, node, role, section, number, words] of groups ? groups.ties : []) of.set(node, [...(of.get(node) || []), { g, n: nodes[node], role, section, number, words }]);
  }
  const dot = role => el("span", { class: "xdot" + (role === RECEIVES ? " striped" : ""), style: `background-color:var(${COLOURS[role]})` });
  const marked = () => el("p", { class: "xnote" }, data.marks.join(" ") + " KI har valgt ordene under. Et program har sjekket at de står i kilden. Listen er ikke komplett.");
  const basis = t => el("p", { class: "gwords" }, "«" + t.words.replace(/^\(\d+\) /, "") + (/[:,]$/.test(t.words) ? " …» " : "» "), t.section ? el("a", { href: "#section/" + enc(t.section) }, sectionLabel(t.number)) : el("a", { href: "#service-type/" + enc(t.n.id) }, "Fra beskrivelsen av tjenesten, skrevet av KI"));
  function who(n) {
    const ties = of.get(n.i);
    if (!ties || !["law", "service"].includes(n.t)) return null;
    return el("section", { class: "group" }, el("h3", {}, n.t === "law" ? "Hvem loven gjelder " : ties.every(t => t.role === REGULATED) ? "Hvem tjenesten kontrollerer eller følger opp " : "Hvem tjenesten er for ", notReviewed()),
      el("ul", { class: "gwho" }, ties.map(t => el("li", {}, dot(t.role), " ", el("b", {}, data.list[t.g].name), ": " + DOES[t.role] + ".", basis(t)))), marked());
  }
  return { read, who };
})();
