// At the first difference, try skipping one letter, changing it or swapping two neighbours (issue #1007).
function oneLetterOff(a, b) {
  if (a === b || Math.abs(a.length - b.length) > 1) return false;
  let i = 0;
  while (i < a.length && a[i] === b[i]) i++;
  if (a.length > b.length) return a.slice(i + 1) === b.slice(i);
  if (a.length < b.length) return a.slice(i) === b.slice(i + 1);
  return a.slice(i + 1) === b.slice(i + 1) || (a[i] === b[i + 1] && a[i + 1] === b[i] && a.slice(i + 2) === b.slice(i + 2));
}
function spellingLinks(where, asked, types, ministries) {
  const known = new Set([...Object.keys(ALSO_WRITTEN), ...Object.values(ALSO_WRITTEN), ...SAME_SERVICE.flatMap(([said]) => said),
    ...types.flatMap(t => tellingWords(t.label)), ...ministries.flatMap(m => tellingWords(m.ministry))]);
  // Use one-word law names from the services' legal bases. No need to fetch the laws.
  for (const t of types) for (const b of t.legal_basis || []) {
    const name = docName(b.document_title || "", b.document_short_title).toLowerCase();
    if (longWord(name)) known.add(name);
  }
  const unknown = asked.filter(w => !known.has(w));
  const close = [...known].filter(w => longWord(w) && unknown.some(a => oneLetterOff(a, w)));
  return close.length ? el("p", {}, "Mente du ", close.map((w, i) => [!i ? "" : i === close.length - 1 ? " eller " : ", ", link("search/" + where + "/" + enc(w), "«" + w + "»")]), "?") : null;
}
// Only an empty search needs the ministry names. The search bar and results already share the services.
async function showSpellings(box, where, asked) {
  if (!box.isConnected) return;
  let types = [], ministries = [], retry;
  try {
    types = (await besideOnce()).types;
    ministries = (await api("/ministries")).data;
  } catch (error) { if (error && error.failed) retry = notFetched("alle navnene vi kan foreslå", () => showSpellings(box, where, asked)); }
  if (!box.isConnected) return;
  const hint = spellingLinks(where, asked, types, ministries);
  box.replaceChildren(...[hint, retry].filter(Boolean));
}
