// ---- the pop-up of a solution: a form drawn from its open definition, a demo in a frame, or what a system is ----
// A form's owner publishes its definition in Altinn as JSON, open and without sign-in. The build keeps the pages and the fields in the form's own
// words (ogl_publish.steps.formpreviews). Here they are drawn as a picture: no field can be filled in and nothing can be sent, so nobody takes it for the form.
const FIELD_LOOKS = { short: "Kort svar", long: "Lengre svar", date: "Dato", time: "Klokkeslett", address: "Adresse", file: "Last opp fil", person: "Oppslag på person", organisation: "Oppslag på virksomhet", map: "Kart", other: "Et felt vi ikke kan tegne" };
const FIELD_MOST = 12;   // choices shown before the rest are folded
function choicesOf(f) {
  if (!f.options) return el("p", { class: "soft" }, "Skjemaet henter valgene selv. De er ikke med her.");
  if (!f.options.length) return el("p", { class: "soft" }, "Skjemaet oppgir ingen valg her.");
  const list = rows => el("ul", { class: "fp-choices " + (f.kind === "many" ? "many" : "one") }, rows.map(o => el("li", {}, o)));
  return [f.kind === "many" ? el("p", { class: "soft" }, "Flere kan velges") : null, list(f.options.slice(0, FIELD_MOST)), f.options.length > FIELD_MOST ? el("details", {}, el("summary", {}, "Vis " + number(f.options.length - FIELD_MOST) + " valg til"), list(f.options.slice(FIELD_MOST))) : null];
}
function formField(f) {
  const sometimes = f.sometimes ? el("span", { class: "tag" }, "Vises bare ved visse svar") : null;
  if (f.kind === "heading") return el("h4", {}, f.label, sometimes);
  if (f.kind === "text" || f.kind === "notice") return el("div", { class: f.kind === "notice" ? "fp-notice" : "fp-text" }, el("p", { class: "aswritten" }, f.label), sometimes);
  const top = [el("p", { class: "fp-label" }, el("strong", {}, f.label || "Felt uten navn"), f.required ? el("span", { class: "tag" }, "Må fylles ut") : null, sometimes), f.help ? el("p", { class: "soft aswritten" }, f.help) : null];
  if (f.fields) return el("div", { class: "fp-group" }, f.label || f.required || sometimes ? top : null, f.kind === "repeated" ? el("p", { class: "soft" }, "Kan fylles ut flere ganger") : null, f.fields.map(formField));
  return el("div", { class: "fp-field" }, top, ["one", "many", "list"].includes(f.kind) ? choicesOf(f) : el("div", { class: "fp-box" + (f.kind === "long" ? " tall" : "") }, FIELD_LOOKS[f.kind] || FIELD_LOOKS.other));
}
// One dialog at a time. The browser's own <dialog> keeps the keyboard inside it, closes on Esc and gives the focus back to the button.
function openPopup(kind, title, content, wide) {
  const old = document.getElementById("popup");
  if (old) old.remove();
  const close = el("button", { type: "button", class: "popup-close", onclick: () => box.close() }, "Lukk"), inside = el("div", { class: "popup-body", tabindex: "0", role: "group", "aria-label": title }, content);
  const box = el("dialog", { id: "popup", class: wide ? "wide" : null, "aria-labelledby": "popup-title" }, el("div", { class: "popup-head" }, el("div", {}, el("p", { class: "overline" }, kind), el("h2", { id: "popup-title", class: "small" }, title)), close), inside);
  const leave = () => box.close();   // a link inside that leads to another view of the portal closes it
  window.addEventListener("hashchange", leave);
  // Back closes it, as a person on a phone expects: it has its own step in the browser's history, and closing it another way takes the step back.
  if (!(history.state && history.state.popup)) history.pushState({ popup: true }, "");
  window.addEventListener("popstate", leave);
  box.addEventListener("close", () => { window.removeEventListener("hashchange", leave); window.removeEventListener("popstate", leave); box.remove(); if (history.state && history.state.popup) history.back(); });
  box.addEventListener("click", event => { if (event.target === box) box.close(); });   // a press outside it
  document.body.append(box);
  box.showModal();
  return { box, fill: (...nodes) => inside.replaceChildren(...nodes.flat(4).filter(Boolean)) };
}
const previewLinks = p => el("p", { class: "actions" }, outside(p.web_address, "Åpne det ekte skjemaet"), outside(p.definition_address, "Se definisjonen (JSON)"));
// `owner` is the body's name where the page that opens the preview has it, and `more` what that page has to add.
async function openFormPreview(id, title, owner, more) {
  const popup = openPopup("Skjema", title, el("p", { class: "soft", role: "status" }, "Henter skjemaet …"));
  const load = async () => {
    let p;
    try { p = (await api("/form-previews/" + enc(id))).data; }
    catch (error) { popup.fill(notFetched("skjemaet", load)); return; }
    const pages = p.pages, body = el("div", { class: "fp-page" }), where = el("strong", { role: "status" });
    let at = 0;
    const back = el("button", { type: "button", onclick: () => { at--; draw(); } }, "Forrige"), next = el("button", { type: "button", onclick: () => { at++; draw(); } }, "Neste");
    const choose = el("select", { "aria-label": "Velg side i skjemaet" }, pages.map((x, i) => el("option", { value: String(i) }, (i + 1) + ". " + (x.title || "Side uten navn"))));
    choose.addEventListener("change", () => { at = Number(choose.value); draw(); });
    const draw = () => {
      const now = pages[at];
      where.textContent = "Side " + (at + 1) + " av " + pages.length; choose.value = String(at); back.disabled = at === 0; next.disabled = at === pages.length - 1;
      body.replaceChildren(el("h3", {}, now.title || "Side uten navn"), ...[now.sometimes ? el("p", {}, el("span", { class: "tag" }, "Siden vises bare ved visse svar")) : null, ...now.fields.slice(now.fields[0].kind === "heading" && now.fields[0].label === now.title ? 1 : 0).map(formField)].filter(Boolean));
    };
    draw();
    popup.fill(el("p", {}, el("span", { class: "tag warn" }, "Forhåndsvisning, ikke det ekte skjemaet"), el("span", { class: "soft" }, "Kan ikke fylles ut eller sendes. Tegnet fra definisjonen " + (owner || "eieren") + " har publisert i Altinn, hentet " + day(p.retrieved_at.slice(0, 10)) + ". "
      + number(p.page_count) + (p.page_count === 1 ? " side, " : " sider, ") + number(p.field_count) + " felt. Utregninger, og reglene for når et felt vises, er ikke med.")), previewLinks(p), more,
      pages.length > 1 ? el("div", { class: "fp-steps" }, back, choose, next, where) : null, body);
  };
  await load();
}
function openDemoPreview(d) {
  if (!kiMarked(d) || !isDemoPath(d.path)) return;
  const frame = el("iframe", { src: d.path, title: "Prototypen " + d.title_nb, class: "popup-frame" });
  const { box } = openPopup("Prototype", d.title_nb, [el("p", {}, el("strong", {}, DEMO_WARNING)), demoMark(d), el("p", { class: "actions" }, el("a", { href: d.path }, "Åpne prototypen i eget vindu"), link("service-type/" + enc(d.service_type_id), "Se tjenesten den er laget for")),
    frame], true);
  frame.addEventListener("load", () => {
    frame.contentDocument.addEventListener("keydown", event => { if (event.key === "Escape") box.close(); });   // a key pressed in the frame is not passed up
    const at = frame.contentWindow.location;
    if (!at.protocol.startsWith("http") || at.pathname.includes(d.path)) return;
    // A link in the demo that leads back to the portal opens there, not inside the frame. The page takes the place of the pop-up's own step in the
    // history: were the step taken back instead, the browser could do that after the page had opened and leave the reader where they were (QA on PR 911).
    const to = at.href;
    history.replaceState(null, ""); box.close(); location.replace(to);
  });
}
const openSystem = s => openPopup("System", s.title, [listedByAi([s], ""), el("ul", { class: "list" }, solutionItem(s))]);
// ---- the top right of the page of a form in Oppgaveregisteret: the form in small, which opens in the pop-up ----
// Two kinds, never mixed. A form with an open definition is drawn from it. For any other, what the register says it asks for is drawn, and it says that
// the drawing is ours: the questions are not known, and none is made up.
const TIED = { number: f => "Vi kjenner det igjen på nummeret " + f.number + ", som står i navnet på skjemaet i Altinn hos samme etat.", name: () => "Vi kjenner det igjen på navnet, som er det samme i Altinn hos samme etat." };
const NOT_THE_FORM = "Vår tegning, ikke etatens skjema";
// The first page somebody fills in something on, or the first.
const hasField = f => !["heading", "text", "notice"].includes(f.kind) && (!f.fields || f.fields.some(hasField));
const firstToFill = p => p.pages.find(x => x.fields.some(hasField)) || p.pages[0];
const SAYS_NOTHING = "Registeret oppgir ikke hva skjemaet spør om.", saysWhat = f => Boolean(f.asks_for.length || f.asks_for_as_written || f.attachments.length || f.attachments_as_written);
function drawnFromRegister(f) {
  const asks = f.asks_for.filter(a => !(f.asks_for_as_written && a === "Andre opplysninger")), attached = f.attachments.filter(a => !(f.attachments_as_written && a === "Annet krav til vedlegg"));
  const part = (head, rows, words, look) => rows.length || words ? [el("h4", {}, head), rows.map(r => el("div", { class: "fp-field" }, el("p", { class: "fp-label" }, el("strong", {}, r)), el("div", { class: "fp-box", "aria-hidden": "true" }, look))), words ? el("p", { class: "aswritten" }, words) : null] : null;
  return el("div", { class: "fp-page" }, el("h3", {}, f.title), el("p", { class: "soft" }, [f.owner_name, f.number].filter(Boolean).join(" · ")), saysWhat(f) ? null : el("p", {}, SAYS_NOTHING),
    part("Skjemaet spør om", asks, f.asks_for_as_written, "…"), part("Skal legges ved", attached, f.attachments_as_written, "Vedlegg"));
}
function openRegisterDrawing(f, why) {
  openPopup("Skjema", f.title, [el("p", {}, el("span", { class: "tag warn" }, NOT_THE_FORM), el("span", { class: "soft" }, (saysWhat(f) ? "Tegnet ut fra det " + (f.owner_name || "etaten") + " har oppgitt i Oppgaveregisteret om hva skjemaet spør om. " : "") + why)), formPage(f), drawnFromRegister(f)]);
}
function smallForm(drawing, press, words, open) {
  return el("aside", { class: "smallform not-in-note", "aria-label": "Forhåndsvisning av skjemaet" }, el("div", { class: "sheet" }, el("div", { class: "mini", "aria-hidden": "true", inert: "" }, el("div", {}, drawing)),
    el("button", { type: "button", "aria-haspopup": "dialog", onclick: open }, press)), el("p", { class: "soft" }, words));
}
async function smallFormOf(form) {
  const again = async () => node.replaceWith(await smallFormOf(form));
  let node, body, p;
  try { body = await api("/form-previews").catch(notThere); const row = body && body.data.find(x => x.forms.includes(form.id)); p = row && (await api("/form-previews/" + enc(row.id))).data; }
  catch (error) { if (!error || !error.failed) throw error; node = el("aside", { class: "smallform not-in-note", "aria-label": "Forhåndsvisning av skjemaet" }, notFetched("forhåndsvisningen av skjemaet", again)); return node; }
  if (!p) return smallForm(drawnFromRegister(form), "Se tegningen større", NOT_THE_FORM + ". " + (saysWhat(form) ? "Tegnet ut fra det Oppgaveregisteret sier at skjemaet spør om." : SAYS_NOTHING),
    () => openRegisterDrawing(form, body ? "Vi har ikke funnet en åpen definisjon av selve skjemaet, så spørsmålene i det er ikke med." : "Skjemaene i Altinn er ikke hentet i denne utgaven av portalen, så spørsmålene er ikke med."));
  const page = firstToFill(p), tied = TIED[p.forms_tied_by[form.id]];
  return smallForm(el("div", { class: "fp-page" }, el("h3", {}, page.title || p.title), page.fields.filter(x => !(x.kind === "heading" && x.label === page.title)).slice(0, 8).map(formField)), "Se skjemaet større", "Tegnet ut fra skjemaets egen definisjon i Altinn. " + number(p.page_count) + (p.page_count === 1 ? " side, " : " sider, ") + number(p.field_count) + " felt.",
    () => openFormPreview(p.id, form.title, form.owner_name, [tied ? el("p", { class: "soft" }, tied(form)) : null, form.register_page ? el("p", {}, outside(form.register_page, "Skjemaet i Oppgaveregisteret")) : null]));
}
