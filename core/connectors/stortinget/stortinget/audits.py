"""What Riksrevisjonen found, as the control committee's recommendation to Stortinget gives it (issue #634).

Riksrevisjonen sends its audits to Stortinget as ``Dokument 3:N``. The control committee then writes a recommendation (Innst. … S) that
opens with Riksrevisjonen's own conclusions, its overall assessment and its recommendations, before the committee's remarks. Stortinget's
open data gives that text as XML. riksrevisjonen.no answers programs with 403, and is not asked.

**A point with a list of its own keeps it** (issue #707): its ``text`` is what leads the list, and ``items`` are the points under it, so that
they are never read as one run of text. A list deeper down gives its points as items too. A grade or a ministry named anywhere in such a point is the point's.

**Kept, word for word:** the conclusions, the sentences of the overall assessment where Riksrevisjonen gives one of its grades, and what it
recommends. The committee's remarks, the minister's answer, one board member's own remark, the background and the earlier audit that a follow-up retells
are left out. Nothing is summed up or put in other words. The words are the committee's rendering of the report, not read from the report itself.

**A grade is Riksrevisjonen's own** (``given``): a sentence where the ministry, the minister or the committee speaks gives none, and nor does one that
only calls something by the word ("de kritikkverdige forholdene"). **A sentence that leans on others stands with them** (``passages``): "Dette er
kritikkverdig." with the paragraph it sums up, and "Det er kritikkverdig at" with its list. A bare "Kritikkverdig" is a heading, not a sentence.

**The ministries** are the ones the assessment or the advice names, else the ones the conclusions name, and otherwise the ones named under "Mål og problemstillinger" or in the
introduction as the ones the audit is of. ``ministries_from`` says which. A ministry that has changed its name is given today's, by the
table ``SUCCESSORS``; one that was split has no row there and is kept as it is written. ``NYNORSK`` has the names a nynorsk text writes in another way (issue #1020).

**A few recommendations give the findings only in the committee's remarks** (issue #1020): "Komiteen viser til Riksrevisjonens konklusjoner:" and then
the findings in quotation marks. When Riksrevisjonen's own part has no conclusions, those quotes are read (``quoted``), and only what stands inside the marks.

**The overall grade is the audit's** (``overall_of``), never a ministry's: the one its heading "Overordnet vurdering: …" gives, else the one in a
"samlet sett" sentence, else the single grade standing as a label under that heading. ``responsible`` holds, per ministry, Riksrevisjonen's own
sentence that names it as responsible; a page shows the overall grade beside that sentence and not without it.

**A grade is one ministry's only when the graded passage names it** (``grades_of``), or when the audit is of that ministry alone. In an audit of
several, a passage that names none of them gives none of them the grade; the passage itself is kept. An audit that names one ministry but criticises
"departementene" is of several.

An audit the committee has not finished has no such text. It is listed with its title and its address, and nothing is said of what it found.
The yearly collections (Dokument 1, 3:1 and 3:2) hold many cases for many ministries in one text, and are listed only.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
from typing import Any

from lxml import etree

from .recommendations import NotRead

REFERENCE = re.compile(r"Dokument (?P<series>3):(?P<number>\d+) \((?P<first>\d{4})\s*[-–−]\s*(?P<second>\d{4})\)")
RECOMMENDATION = re.compile(r"Innst\.\s*(?P<number>\d+)\s*S\s*\((?P<first>\d{4})\s*[-–−]\s*(?P<second>\d{4})\)")
YEARLY = (1, 2)   # Dokument 3:1 follows up earlier audits and 3:2 is on the companies the state owns; each is many cases
# Strongest first. Riksrevisjonen has three grades of criticism; nynorsk texts have their own form of the mildest.
# "Kritikkverdige" before a noun only speaks of what was criticised; it gives no grade. Before "og må …" no noun can follow, so it does.
_PLURAL = r"(?:e(?!\s+(?!(?:og|men)\s+(?:må|bør|skal|det|de|har)\b|fordi\b)\w))?\b"
GRADES = (("sterkt kritikkverdig", re.compile(r"\bsterkt kritikkverdig" + _PLURAL, re.I)), ("kritikkverdig", re.compile(r"(?<!sterkt )(?<!ikke )(?<!ikkje )\bkritikkverdig" + _PLURAL, re.I)),
          ("ikke tilfredsstillende", re.compile(r"\bikk?j?e (?:er )?tilfredss?till(?:ende|ande)", re.I)))
MINISTRIES = ("Arbeids- og inkluderingsdepartementet", "Barne- og familiedepartementet", "Digitaliserings- og forvaltningsdepartementet", "Energidepartementet", "Finansdepartementet",
              "Forsvarsdepartementet", "Helse- og omsorgsdepartementet", "Justis- og beredskapsdepartementet", "Klima- og miljødepartementet", "Kommunal- og distriktsdepartementet",
              "Kultur- og likestillingsdepartementet", "Kunnskapsdepartementet", "Landbruks- og matdepartementet", "Nærings- og fiskeridepartementet", "Samferdselsdepartementet", "Utenriksdepartementet")
SUCCESSORS = {"Olje- og energidepartementet": "Energidepartementet", "Arbeids- og sosialdepartementet": "Arbeids- og inkluderingsdepartementet"}
NYNORSK = {"Utanriksdepartementet": "Utenriksdepartementet"}
_TODAYS = {**SUCCESSORS, **NYNORSK}
_NAMES = re.compile("|".join(sorted((re.escape(n) for n in (*MINISTRIES, *_TODAYS)), key=len, reverse=True)))
_HEADING = {"conclusions": re.compile(r"^(?:Riksrevisjonens? |Hoved)?konklusjon(?:er|ar|en)?\b", re.I), "assessment": re.compile(r"^(?:Riksrevisjonens? )?(?:felles )?overordn(?:et|a|ede)\s+vurdering", re.I),
            "advice": re.compile(r"^(?:Riksrevisjonens? )?(?:anbefaling|tilråding)(?:er|ar)?\b", re.I), "scope": re.compile(r"^(?:Mål og problemstilling|Bakgrunn|Innleiing|Innledning|Aktør|Avgrens)", re.I)}
_COMMITTEE = re.compile(r"komit[eé]|merknad", re.I)
# The committee's own line before it quotes the findings. The criticism and the overall assessment are both Riksrevisjonens assessment.
_QUOTE_FOLLOWS = re.compile(r"^Komit[eé]en vis(?:er|te) til Riksrevisjonens (?:(?P<conclusions>konklusjon(?:er|ar))|kritikk|overordne(?:de|te|t|a) vurdering)\b[^«»]*:$", re.I)
_PART = re.compile(r"Dokument 3:(\d+) \((\d{4})")   # one recommendation can treat two audits, each under its own heading
_SUBJECT = re.compile(r"revisjonsobjekt|ansvarlig departement|forelagt|lagt fram for|presentert for|forelagd", re.I)
_OF_THE_CASE = re.compile(r"^(?:Dokumenta?(?:ene)? i saka|Sakens dokumenter)\b.*stortinget\.no", re.I)   # Stortinget's own line on where the papers are
# Headings inside Riksrevisjonen's part with text that is not its findings: a follow-up retells what the first audit found and advised, and the minister answers.
_NOT_FINDINGS = re.compile(r"^(?:Utdyping|Forslag|Opprinnelig undersøkelse|Opphavleg undersøking|Statsråden|(?:Riksrevisjonens )?uttalelse til statsråden)", re.I)
# What can stand last under a heading and is not Riksrevisjonen's finding or advice: one board member's own remark, with the name, and the lines on the minister's answer.
_FROM_HERE_OTHERS = re.compile(r"^Særmerkna|\b(?:medlemmet|medlemet|dette medlem)\b|^Statsråden(?:e?s)? svar\b|^Svaret frå statsråden|^Riksrevisjonen har ing(?:en|a) (?:fle(?:i)?re )?merknad"
                               r"|^(?:Dokument 3:\d+|Rapporten)\b.*\b(?:ble|blei|vart|er) (?:sendt|oversendt|lagt fr[ae]m|forelagt|forelagd)\b", re.I)
_SEVERAL = re.compile(r"\bdepartement(?:ene|er|a)\b", re.I)
# Someone else is speaking: "Departementet understreker at …", "etter komiteens syn …".
_OTHER_SPEAKER = re.compile(r"\b(?:\w*departementet|statsråden|ministeren|regjeringen|regjeringa|komit[eé]en|flertallet|fleirtalet|mindretallet|mindretalet|medlemmene|medlemene)\s+(?:\w+\s+){0,2}"
                            r"(?:understrek|men(?:er|te)\b|mein(?:er|te)\b|sier|seier|skriv|uttal|opplys|påpek|pek(?:er|te)\b|vis(?:er|te)\b|erkjenn|vurder(?:er|te)\b|svar(?:er|te)\b|fremhev|framhev)"
                            r"|\better (?:\w*departementets|statsrådens|komit[eé]ens)\b", re.I)
_CONCEDED = re.compile(r"^(?:Selv|Sjølv) om\b[^,]*$", re.I)   # "Selv om Riksrevisjonen vurderer forholdene som ikke tilfredsstillende, er det positivt …": the criticism is given elsewhere
# "Selv om departementet viser til …, mener Riksrevisjonen at …": what follows the comma is Riksrevisjonen speaking again.
_BACK_TO_AUDITOR = re.compile(r",\s*(?:så\s+)?(?=(?:mener|meiner|vurderer) Riksrevisjonen\b|Riksrevisjonen (?:mener|meiner|vurderer)\b)", re.I)
_CONCESSIVE = re.compile(r"^(?:Selv|Sjølv) om\b", re.I)
# The audit's overall grade, and the sentences that say who is responsible.
_OVERALL_HEADING = re.compile(r"\bvurdering(?:a)?(?: for denne undersøkelsen)?\s*:\s*(?P<grade>.+)$", re.I)
_OVERALL_SENTENCE = re.compile(r"\b(?:samlet|samla) sett\b|\b(?:samlet|samla|samlede) vurdering", re.I)
_LIST = rf"(?P<of>(?:{_NAMES.pattern})(?:(?:, | og )(?:{_NAMES.pattern}))*)"
_WORDS = r"(?:(?!(?:ikke|ikkje|ingen)\b)[\w-]+,?\s+)"   # "det faglige, budsjettmessige og administrative ansvaret"
_RESPONSIBLE = tuple(re.compile(pattern) for pattern in (
    _LIST + r"(?: \([A-ZÆØÅ]+\))?\s+(?:har|hadde)(?:,[^,]*,|\s+som\s+[\w-]+(?:\s+og\s+[\w-]+)?)?\s+" + _WORDS + r"{0,5}?[\w-]*ansvar",   # "X har det overordnede ansvaret"
    r"\b(?:har|hadde)\s+" + _LIST + r"\s+" + _WORDS + r"{0,3}?[\w-]*ansvar",                          # "Videre har X et særlig ansvar"
    _LIST + r"\s+(?:er\s+" + _WORDS + r"{0,2}?|som\s+(?:overordnet\s+)?)ansvarlig",                      # "X er ansvarlig", "mot X som overordnet ansvarlig"
    _LIST + r"s\s+(?:overordne\w*\s+[\w-]*ansvar|[\w-]+ansvar)"))                                        # "X' overordnede ansvar", "Xs samordningsansvar"
_LEANS, _SAYS_WHAT = re.compile(r"\b(?:dette|disse|desse)\b", re.I), re.compile(r"^(?:\s+\w+){0,4}\s+at\b")
_SENTENCE = re.compile(r"(?<=[.!?»])\s+(?=[A-ZÆØÅ«])")


def listed(case: Mapping[str, Any]) -> dict[str, Any] | None:
    """An audit in the session's list of cases, by its reference; None for any other case."""
    text = " ".join((case.get("henvisning") or "").split())
    found, answer = REFERENCE.search(text), RECOMMENDATION.search(text)
    if not found:
        return None
    return {"case_id": case["id"], "number": int(found["number"]), "session": f"{found['first']}-{found['second']}", "title": " ".join((case.get("korttittel") or case.get("tittel") or "").split()),
            "recommendation": f"inns-{answer['first']}{answer['second'][2:]}-{int(answer['number']):03d}s" if answer else None,
            "recommendation_session": f"{answer['first']}-{answer['second']}" if answer else None}


def document_address(session: str, number: int) -> str:
    """Stortinget's page for the audit, with the whole document. Its PDF has no address that can be worked out for every session, so the page is linked."""
    first, second = session.split("-")
    of = f"dok3-{first}{second[2:]}"
    return f"https://www.stortinget.no/no/Saker-og-publikasjoner/Publikasjoner/Dokumentserien/{session}/{of}/{of}-{number:03d}/"


def _words(element: Any) -> str:
    return " ".join("".join(element.itertext()).replace("\u00ad", "").split())


def _parts(element: Any) -> list[str]:
    """The words of a paragraph or a point: what leads first, then each point of the list it holds, if it holds one."""
    if element.find(".//Liste") is None:
        return [text] if (text := _words(element)) else []
    out: list[str] = []
    lead: list[str] = []
    for child in element:
        if not isinstance(child.tag, str):
            continue
        if child.tag == "Liste" or child.find(".//Liste") is not None:
            out += [" ".join(lead)] if lead else []
            lead = []
            out += [part for item in child if isinstance(item.tag, str) for part in _parts(item)] if child.tag == "Liste" else _parts(child)
        elif text := _words(child):
            lead.append(text)
    return out + ([" ".join(lead)] if lead else [])


def _walk(element: Any, headings: tuple[str, ...]) -> Iterator[tuple[tuple[str, ...], str, list[str]]]:
    """(headings, "item" or "paragraph", parts), in the order of the document; ``parts`` as ``_parts`` gives them."""
    own = headings
    for child in element:
        if not isinstance(child.tag, str):
            continue
        if child.tag == "Tittel":
            own = (*headings, _words(child))
        elif child.tag in ("Startseksjon", "Sluttseksjon", "Fotnote", "Note"):
            continue
        elif child.tag in ("A", "Pkt"):
            if parts := _parts(child):
                yield own, "paragraph", parts
        elif child.tag == "Liste":
            for item in child:
                if isinstance(item.tag, str) and (parts := _parts(item)):
                    yield own, "item", parts
        else:
            yield from _walk(child, own)


def _place(headings: tuple[str, ...]) -> str | None:
    """Which part of Riksrevisjonen's own text a passage stands in, by the innermost heading that says so."""
    if any(_COMMITTEE.search(h) for h in headings) or any(_NOT_FINDINGS.search(h) for h in headings):
        return None
    for heading in reversed(headings):
        for place, pattern in _HEADING.items():
            if pattern.search(heading):
                return place
    return None


def _ministries(texts: list[str]) -> list[str]:
    return list(dict.fromkeys(_TODAYS.get(n, n) for text in texts for n in _NAMES.findall(text)))


def given(sentence: str) -> list[str]:
    """The grades Riksrevisjonen gives in this sentence, the strongest first; none when someone else is speaking in it, or when it only concedes the grade."""
    found = [(name, m) for name, pattern in GRADES if (m := pattern.search(sentence))]

    def own(before: str) -> str:
        return _BACK_TO_AUDITOR.split(before)[-1] if _CONCESSIVE.search(before) else before
    return [name for name, m in found if not _OTHER_SPEAKER.search(own(sentence[: m.start()])) and not _CONCEDED.search(own(sentence[: m.start()]))]


def _leans(sentence: str) -> bool:
    """Whether the sentence says what is criticised only by pointing back: "Dette er kritikkverdig." """
    m = next(m for _, pattern in GRADES if (m := pattern.search(sentence)))
    return bool(_LEANS.search(sentence[: m.start()])) and not _SAYS_WHAT.search(sentence[m.end():])


def _label(text: str) -> bool:
    return any((m := pattern.match(text)) and not text[m.end():].strip(" .:") for _, pattern in GRADES)


def passages(blocks: list[tuple[tuple[str, ...], str, list[str]]]) -> list[dict[str, Any]]:
    """The graded sentences, each as ``text`` and the ``items`` of the list it leads, with so much before it that a reader sees what is criticised.

    A sentence that points back, or whose paragraph has named the ministry before it, stands with its paragraph from the start. When it is the
    first of its paragraph, the paragraph before it under the same heading comes along. One that needs more than there is, is left out.
    A point with a list of its own stands whole, its list as ``items``, when a grade is given anywhere in it."""
    out: list[dict[str, Any]] = []
    for at, (headings, kind, parts) in enumerate(blocks):
        text = parts[0]
        if _label(text):
            continue
        if len(parts) > 1:
            if any(given(s) for part in parts for s in _SENTENCE.split(part)):
                out.append({"text": text, "items": parts[1:]})
            continue
        sentences = _SENTENCE.split(text)
        graded = [n for n, s in enumerate(sentences) if given(s)]
        if not graded:
            continue
        before, spoken = "", [sentences[n] for n in graded]
        back = [n for n in graded if _leans(sentences[n])]
        if back or any(not _ministries([sentences[n]]) and _ministries(sentences[:n]) for n in graded):
            if 0 in back:
                if not at or blocks[at - 1][0] != headings or len(blocks[at - 1][2]) > 1 or _label(blocks[at - 1][2][0]):
                    continue
                before = blocks[at - 1][2][0] + " "
            spoken = [before + " ".join(sentences[: graded[-1] + 1])]
        items: list[str] = []
        if kind == "paragraph" and graded[-1] == len(sentences) - 1 and not re.search(r"[.!?»]$", text):
            for following, its_kind, item in blocks[at + 1:]:
                if following != headings or its_kind != "item":
                    break
                items += item
            if not items and re.search(r"(?:\bat|:)$", text):
                spoken.pop()
        out += [{"text": s, "items": items if n == len(spoken) - 1 else []} for n, s in enumerate(spoken)]
    return [p for n, p in enumerate(out) if p not in out[:n]]


def _whole(passage: Mapping[str, Any]) -> list[str]:
    return [passage["text"], *passage["items"]]


def grades_of(ministries: list[str], grades: list[str], graded: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """For each ministry the audit is of, the grades given to it and the passages they stand in (``sentences``, by their place in the list).

    All of them when the ministry stands alone, else those of the passages that name it."""
    named = [_ministries(_whole(p)) for p in graded]
    if len(ministries) == 1 and not any(not names and _SEVERAL.search(" ".join(_whole(p))) for names, p in zip(named, graded, strict=True)):
        return [{"ministry": ministries[0], "grades": list(grades), "sentences": list(range(len(graded)))}]
    own = {m: [n for n, names in enumerate(named) if m in names] for m in ministries}
    held = [{g for s in _sentences(p) for g in given(s)} for p in graded]
    return [{"ministry": m, "grades": [name for name, _ in GRADES if any(name in held[n] for n in own[m])], "sentences": own[m]} for m in ministries]


def _sentences(passage: Mapping[str, Any]) -> list[str]:
    return [s for text in _whole(passage) for s in _SENTENCE.split(text)]


def _responsible(sentence: str) -> list[str]:
    """The ministries this sentence names as responsible. A question, a "not" or another speaker's words name none."""
    if sentence.rstrip().endswith("?") or _OTHER_SPEAKER.search(sentence):
        return []
    return _ministries([m["of"] for pattern in _RESPONSIBLE for m in pattern.finditer(sentence)])


def overall_of(ministries: list[str], headings: list[str], graded: list[dict[str, Any]], texts: list[str]) -> dict[str, Any] | None:
    """The audit's overall grade, or None when the text does not say which grade that is.

    ``sentences`` are the places in ``graded`` that give it; ``responsible`` lists, per ministry, the first sentence of ``texts`` that names it as
    responsible, else the overall sentence itself when it names the ministry."""
    said = [s for p in graded for s in _sentences(p) if _OVERALL_SENTENCE.search(s)]
    by_heading = [g for h in headings if (m := _OVERALL_HEADING.search(h)) for g in given(m["grade"])]
    labels = [g for h in headings if _label(h) for g in given(h)]
    for found in (by_heading, [g for s in said for g in given(s)], labels):
        if found:
            break
    if len(set(found)) != 1:
        return None
    grade = found[0]
    own = [s for s in said if grade in given(s)]
    carries = [n for n, p in enumerate(graded) if any((_OVERALL_SENTENCE.search(s) or _OVERALL_HEADING.search(s) or _label(s)) and grade in given(s) for s in _sentences(p))]
    responsible: list[dict[str, str]] = []   # a list, not ministry names as keys: the build reads a key like "Helse- og …" as a field about health
    for ministry in ministries:
        by_words = next((s for text in texts for s in _SENTENCE.split(text) if ministry in _responsible(s)), None)
        if sentence := by_words or next((s for s in own if ministry in _ministries([s])), None):
            responsible.append({"ministry": ministry, "sentence": sentence})
    return {"grade": grade, "sentences": carries, "responsible": responsible}


def quoted(blocks: list[tuple[tuple[str, ...], str, list[str]]]) -> dict[str, list[tuple[tuple[str, ...], str, list[str]]]]:
    """What the committee quotes of Riksrevisjonen's conclusions and assessment, without the quotation marks around it.

    A quote begins with the block after the committee's line and ends with the block where the marks close. One that does not open at once, never
    closes, runs into another heading, or has words after the closing mark is left out whole: where it ends is then not known."""
    out: dict[str, list[tuple[tuple[str, ...], str, list[str]]]] = {"conclusions": [], "assessment": []}
    for at, (headings, _, parts) in enumerate(blocks):
        lead = _QUOTE_FOLLOWS.search(parts[0]) if len(parts) == 1 and any(_COMMITTEE.search(h) for h in headings) else None
        if not lead or at + 1 == len(blocks) or not blocks[at + 1][2][0].startswith("«"):
            continue
        held, depth, words, closed = [], 0, "", None
        for following, kind, said in blocks[at + 1:]:
            if following != headings:
                break
            held.append((headings, kind, list(said)))
            words = "\n".join(said)
            marks = [m.start() for m in re.finditer("[«»]", words)]
            closed = next((n for n in marks if (depth := depth + (1 if words[n] == "«" else -1)) == 0), None)
            if closed is not None:
                break
        if closed is None or words[closed:] not in ("»", "»."):
            continue
        held[0][2][0] = held[0][2][0][1:].lstrip()
        held[-1][2][-1] = re.sub(r"»(\.?)$", r"\1", held[-1][2][-1]).rstrip()
        out["conclusions" if lead["conclusions"] else "assessment"] += held
    return out


def _led(blocks: list[tuple[tuple[str, ...], str, list[str]]]) -> list[dict[str, Any]]:
    """The points of a quote: each paragraph with the list that follows it, or each point of a list that no paragraph leads."""
    points: list[dict[str, Any]] = []
    leads = False
    for _, kind, parts in blocks:
        if kind == "item" and leads:
            points[-1]["items"] += parts
            continue
        points.append({"text": parts[0], "items": parts[1:]})
        leads = kind == "paragraph"
    return points


def _elaboration(headings: tuple[str, ...]) -> bool:
    """Whether a passage is Riksrevisjonen's summary or its elaboration of the conclusions: not findings to quote, but it says who is responsible."""
    others = any(_COMMITTEE.search(h) or (_NOT_FINDINGS.search(h) and not h.startswith("Utdyping")) for h in headings)
    return not others and any(h.startswith(("Sammendrag", "Utdyping")) for h in headings)


def read(body: bytes, number: int, session: str) -> dict[str, Any]:
    """Riksrevisjonen's conclusions, graded sentences and advice on one audit, word for word."""
    try:
        root = etree.fromstring(body, etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False))
    except etree.XMLSyntaxError as error:
        raise NotRead(str(error)) from error
    if root.tag != "Innstilling":
        raise NotRead(f"the answer is a {root.tag}")
    kept: dict[str, list[tuple[str, list[str]]]] = {place: [] for place in _HEADING}
    grade_headings: list[str] = []
    assessment: list[tuple[tuple[str, ...], str, list[str]]] = []
    elaboration: list[str] = []
    whole = list(_walk(root, ()))
    own: list[tuple[tuple[str, ...], str, list[str]]] = []   # the blocks on this audit
    others_from: tuple[str, ...] | None = None   # the heading under which someone else has begun to speak
    audits_here = {(int(m[1]), m[2]) for headings, _, _ in whole for h in headings[:2] if (m := _PART.search(h)) and not _COMMITTEE.search(h)}
    for headings, kind, parts in whole:
        text = " ".join(parts)
        of = next(((int(m[1]), m[2]) for h in headings if (m := _PART.search(h))), None)
        if len(audits_here) > 1 and of != (number, session[:4]):
            continue   # the other audit in the same recommendation, or what the committee says of both
        own.append((headings, kind, parts))
        place = _place(headings)
        if _elaboration(headings) and not _FROM_HERE_OTHERS.search(text):
            elaboration += parts
        if place and kind == "paragraph" and _FROM_HERE_OTHERS.search(text):
            others_from = headings
        if place and headings != others_from and not _OF_THE_CASE.search(text):
            kept[place].append((kind, parts))
            if place == "assessment":
                assessment.append((headings, kind, parts))
                grade_headings += [h for h in (*headings, *([text] if _label(text) else [])) if given(h) and h not in grade_headings]
    found_in = [parts for kind, parts in kept["conclusions"] if kind == "item"] or [parts for _, parts in kept["conclusions"]]
    points = [{"text": parts[0], "items": parts[1:]} for parts in found_in]
    if not points:
        said = quoted(own)
        points, found_in = _led(said["conclusions"]), [parts for _, _, parts in said["conclusions"]]
        if not kept["assessment"]:
            assessment = said["assessment"]
            kept["assessment"] = [(kind, parts) for _, kind, parts in assessment]
    graded = passages(assessment) or [{"text": h, "items": []} for h in grade_headings]   # a grade that stands in the heading alone is shown as it stands there
    found = {name for text in (*(s for p in graded for s in _sentences(p)), *grade_headings) for name in given(text)}
    grades = [name for name, _ in GRADES if name in found]
    advice = [{"kind": kind, "text": parts[0], "items": parts[1:]} for kind, parts in kept["advice"]]
    named = _ministries([part for _, parts in (*kept["assessment"], *kept["advice"]) for part in parts]) or _ministries([part for parts in found_in for part in parts])
    source = "findings" if named else None
    if not named and (named := _ministries([t for t in (" ".join(parts) for _, parts in kept["scope"]) if _SUBJECT.search(t)])):
        source = "scope"
    texts = [part for place in ("assessment", "scope", "conclusions") for _, parts in kept[place] for part in parts] + elaboration
    headings = list(dict.fromkeys([*(h for hs, _, _ in assessment for h in hs), *grade_headings]))
    return {"conclusions": points, "overall": overall_of(named, headings, graded, texts), "grades": grades, "grades_of": grades_of(named, grades, graded), "graded_sentences": graded, "advice": advice, "ministries": named, "ministries_from": source}
