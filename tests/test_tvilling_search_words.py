"""The table search of /tvilling/ finds a service by its everyday word and a law by its number, title, abbreviation or nynorsk name (issue #1302).

The words are the ones the testers tried on the live site on 29 December 2026. The search is run in Node on the page's own code, with the portal's word lists
(site/portal/src/words.js). The rows are as data.json and data/documents.json of the build of 30 December 2026 hold them.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from node_script import run_node

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "tvilling" / "src"
WORDS = (ROOT / "site" / "portal" / "src" / "words.js").read_text("utf-8")

# data.json services: [name, area, level, legal basis, id, result, for whom]; the basis is left out, the search does not read it
SERVICES = [
    ["Åpen barnehage", "Barnehage", "kommune", [], "aapen-barnehage", "Et sted der barn og voksne kan leke og møte andre uten å ha fast barnehageplass.",
     "Barn under skolealder sammen med foreldre eller andre voksne"],
    ["Plass i barnehage", "Barnehage", "kommune", [], "barnehageplass", "", "Barn fra ett år til skolestart"],
    ["Grunnskoleopplæring", "Skole og SFO", "kommune", [], "grunnskoleopplaering", "", "Barn og unge fra det året de fyller seks til de har fullført 10. trinn"],
    ["Dispensasjon fra krav til bemanning i barnehage", "Barnehage", "kommune", [], "dispensasjon-fra-bemanningskrav-i-barnehage", "", "Barnehageeiere"],
    ["Behandling av byggesøknader", "Plan, bygg og eiendom", "kommune", [], "byggesaksbehandling", "",
     "Den som søker om tillatelse til et tiltak etter plan- og bygningsloven, for eksempel å bygge, rive, endre bruk eller dele en eiendom"],
    ["Helsetjenester i hjemmet og praktisk bistand", "Helse og omsorg", "kommune", [], "helse-og-omsorgstjenester-i-hjemmet", "",
     "Personer som trenger helsehjelp eller hjelp i dagliglivet der de bor"],
    ["Plass i sykehjem eller bolig tilrettelagt for heldøgns tjenester", "Helse og omsorg", "kommune", [], "plass-i-sykehjem", "",
     "Personer som ikke kan få nødvendig hjelp der de bor"],
    ["Dagpenger", "Arbeid og penger", "stat", [], "stat-dagpenger", "Du får penger til å leve av når du er arbeidsledig eller permittert.", "Arbeidsledige og permitterte"],
    ["Kontantstøtte", "Barn og familie", "stat", [], "stat-kontantstoette", "Du får støtte når et lite barn ikke har fulltidsplass i barnehage.",
     "Foreldre med barn uten full barnehageplass"],
    ["Innsyn i byggesaksarkiv", "Plan, bygg og eiendom", "kommune", [], "innsyn-i-byggesaksarkiv",
     "Du får se eller bestille tegninger, ferdigattester og andre dokumenter fra byggesaker.", "Boligeiere, naboer, meglere og andre som trenger dokumenter fra byggesaker"],
]
# data.json docs: [name, kind (0 law, 1 regulation), ministry, day changed, number]
DOCS = [["Barnehageloven", 0, 11, 4737, "2005-06-17-64"], ["Plan- og bygningsloven", 0, 9, 4564, "2008-06-27-71"],
        ["Byggesaksforskriften (SAK 10)", 1, 9, 4566, "2010-03-26-488"]]
# data/documents.json: [id, kind, number, title, short title, ...]
DOCUMENTS = [["law:2005-06-17-64", "law", "2005-06-17-64", "Lov om barnehager (barnehageloven)", "Barnehageloven – bhl"],
             ["law:2008-06-27-71", "law", "2008-06-27-71", "Lov om planlegging og byggesaksbehandling (plan- og bygningsloven)", "Plan- og bygningsloven – pbl"],
             ["forskrift:2010-03-26-488", "forskrift", "2010-03-26-488", "Forskrift om byggesak (byggesaksforskriften)", "Byggesaksforskriften (SAK 10)"]]


def _between(name: str, start: str, end: str) -> str:
    code = (SRC / name).read_text("utf-8")
    return code[code.index(start): code.index(end, code.index(start))]


def _search(q: str, documents: list[Any] | None = DOCUMENTS) -> dict[str, Any]:
    if not shutil.which("node"):
        pytest.skip("no node")
    search = _between("tilstand.js", "let bySlug = null;", "let found = []")
    service_rows = _between("flater.js", "const svRows = DATA.services.map((s, k) => ({", "}));").removeprefix("const svRows = ") + "}))"
    program = f"""
const EN = 0, asShown = (x) => x, DATA = {{ docs: {json.dumps(DOCS)}, services: {json.dumps(SERVICES)} }}, D = DATA.docs;
const LEV = ["kommune", "fylkeskommune", "kommune og fylkeskommune", "stat"], LC = {{}}, P = "", hits = DATA.docs.map(() => []);
const S = {{ q: {json.dumps(q)} }}, narrow = () => {{}};
const askFile = (name) => (name === "../data/documents.json" && {json.dumps(documents)} ? Promise.resolve({json.dumps(documents)}) : Promise.reject(Error(name)));
{WORDS}
{search}
const rows = [...{service_rows}, ...DATA.docs.map((d, i) => ({{ id: "d" + i, i, name: d[0] }}))];
rows.forEach((r) => wordsIn(r)); // the first search asks for the titles
setTimeout(() => {{
  const said = new Set(), has = finder(S.q, said);
  console.log(JSON.stringify({{ found: rows.filter(has).map((r) => r.name), said: [...said] }}));
}}, 0);
"""
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout)


@pytest.mark.parametrize("q, service", [
    ("barnehageplass", "Plass i barnehage"),
    ("sykehjemsplass", "Plass i sykehjem eller bolig tilrettelagt for heldøgns tjenester"),
    ("hjemmehjelp", "Helsetjenester i hjemmet og praktisk bistand"),
    ("hjemmesykepleie", "Helsetjenester i hjemmet og praktisk bistand"),
    ("heimehjelp", "Helsetjenester i hjemmet og praktisk bistand"),
    ("arbeidsløs", "Dagpenger"),
    ("byggesak", "Behandling av byggesøknader"),
    ("sykehjem", "Plass i sykehjem eller bolig tilrettelagt for heldøgns tjenester"),
    ("dagpenger", "Dagpenger"),
])
def test_an_everyday_word_finds_the_service_it_names(q: str, service: str):
    assert service in _search(q)["found"]


@pytest.mark.parametrize("q", ["sykehjemsplass", "hjemmehjelp", "arbeidsløs"])
def test_an_everyday_word_finds_nothing_far_from_it(q: str):
    found = _search(q)["found"]
    assert "Plass i barnehage" not in found and "Barnehageloven" not in found


def test_a_compound_with_plass_needs_the_plass_too():
    found = _search("barnehageplass")["found"]
    assert "Plass i barnehage" in found and "Dispensasjon fra krav til bemanning i barnehage" not in found, "a barnehageplass is not every barnehage"


def test_a_nynorsk_word_is_met_by_whole_words_as_on_the_portal():
    found = _search("skule")["found"]
    assert "Grunnskoleopplæring" in found
    assert "Plass i barnehage" not in found and "Åpen barnehage" not in found, "skole is not skolestart or skolealder"


def test_the_program_s_own_rules_are_no_list_hit():
    assert _search("barnehagelova")["said"] == [] and _search("sykehjemsplass")["said"] == []


def test_the_page_names_the_words_the_list_of_ai_linked_and_no_other():
    assert _search("hjemmehjelp")["said"] == ["hjemmehjelp"]
    # The nynorsk words are the AI list too (ALSO_WRITTEN), so a row they find carries the mark, as on the portal (QA on #1443)
    for q in ("sjukeheim", "sjukeheimen", "skule"):
        got = _search(q)
        assert got["found"] and got["said"] == [q], q
    assert _search("barnehageplass")["said"] == [], "found by its own letters"
    assert _search("sykehjemsplass")["said"] == [], "found by the word sykehjem and the ending plass"


@pytest.mark.parametrize("q, law", [
    ("barnehageloven", "Barnehageloven"),
    ("barnehagelova", "Barnehageloven"),
    ("lov om barnehager", "Barnehageloven"),
    ("2005-06-17-64", "Barnehageloven"),
    ("LOV-2005-06-17-64", "Barnehageloven"),
    ("pbl", "Plan- og bygningsloven"),
    ("bhl", "Barnehageloven"),
    ("byggesaksforskriften", "Byggesaksforskriften (SAK 10)"),
    ("forskrift om byggesak", "Byggesaksforskriften (SAK 10)"),
    ("FOR-2010-03-26-488", "Byggesaksforskriften (SAK 10)"),
])
def test_a_law_is_found_by_its_number_title_abbreviation_and_nynorsk_name(q: str, law: str):
    found = _search(q)["found"]
    assert law in found
    assert not (q == "pbl" and "Barnehageloven" in found)


def test_without_the_titles_a_law_is_still_found_by_its_name_and_number():
    assert "Barnehageloven" in _search("2005-06-17-64", None)["found"]
    assert "Barnehageloven" in _search("barnehagelova", None)["found"]
    assert _search("pbl", None)["found"] == [], "the abbreviation is in the titles only"


def test_both_portals_read_the_same_word_lists():
    portal = (ROOT / "site" / "portal" / "src" / "page.html").read_text("utf-8")
    twin = (SRC / "page.html").read_text("utf-8")
    assert portal.index("<!-- include: words.js -->") < portal.index("<!-- include: find.js -->")
    assert twin.index("<!-- include: portal/words.js -->") < twin.index("<!-- include: tilstand.js -->")
    assert "const SAME_SERVICE" not in (ROOT / "site" / "portal" / "src" / "find.js").read_text("utf-8")
    assert 'review_status: "unreviewed"' in WORDS


def test_an_empty_table_offers_the_portals_search_and_the_list_is_marked_as_ai():
    table = (SRC / "tabell.js").read_text("utf-8")
    assert 'out(P + "search/alt/" + encodeURIComponent(S.q), "Søk etter «" + S.q + "» i hele portalen")' in table
    assert '" til rader som heter noe annet, med en liste over hverdagsord laget av KI i " +' in table
    assert 'new Date(WORD_LISTS.written_on).toLocaleDateString("nb-NO", { month: "long", year: "numeric" }) +' in table
    line = table[table.index('" Søket koblet "'):]
    assert line.index('". Ikke validert.",') < line.index("]"), "the line says it is not validated"
