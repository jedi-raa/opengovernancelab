"""The main button in the window of a service opens the page it names (issue #1324).

For 195 services the button said «Åpne tjenestens side» and opened the front of Regel-IDE's list of kommune services. A source of a service is now
[title, address, kind], and the page chooses the button by the kind: only a page about this one service is called the service's page.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest

from node_script import run_node
from ogl_publish.steps import kommunepages, regelidekommune, servicesources, stateservices
from ogl_publish.tvilling.lists import _service

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
PORTAL = "https://forvaltningstvilling.no/#"
LIST = servicesources.REGELIDE_PAGE
OWN_PAGE = "Åpne tjenestens side"
# Kinds that are not a page about the one service: a list of many (Regel-IDE's two), or this project's own reading, which has no address.
# The kommuner's own pages come to the window as their own list (pg), not as a source with an address.
NOT_ITS_PAGE = {servicesources.OWN, regelidekommune.INPUT, "regelide", stateservices.STATE, kommunepages.KOMMUNE}


def _go(cases: list[dict[str, Any]]) -> tuple[dict[str, str], list[Any]]:
    """TJ_GO and what tjGo gives for each case, run in Node on the page's own code."""
    if not shutil.which("node"):
        pytest.skip("no node")
    code = (SRC / "vindu-innhold.js").read_text("utf-8")
    part = code[code.index("const TJ_GO ="): code.index("/* Each kind gives:")]
    program = f'const P = "{PORTAL}";\n{part}\nconsole.log(JSON.stringify([TJ_GO, {json.dumps(cases)}.map(tjGo)]));'
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    return tuple(json.loads(done.stdout))  # type: ignore[return-value]


def _case(sources: list[list[Any]], pages: list[list[Any]] | None = None) -> dict[str, Any]:
    return {"id": "sykehjem", "src": sources, "pg": pages or []}


ON_NAV = ["Arbeidsavklaringspenger", "https://www.nav.no/aap", "own_page"]
ON_REGELIDE = ["Plass i sykehjem", LIST, regelidekommune.INPUT]
IN_OSLO = ["Oslo kommune", "Sykehjem", "https://www.oslo.kommune.no/sykehjem/"]


def test_a_list_of_many_services_is_never_called_the_services_page_and_the_portal_is_opened_instead():
    _, said = _go([_case([ON_REGELIDE]), _case([ON_REGELIDE], [IN_OSLO]), _case([["Grunnstønad", "https://github.com/FinnurO/regel-ide", "regelide"]])])
    portal = [PORTAL + "service-type/service_type%3Asykehjem", "Åpne tjenesten i portalen"]
    assert said == [portal, portal, portal]


def test_the_services_own_page_is_chosen_even_when_a_list_comes_first():
    _, said = _go([_case([ON_REGELIDE, ON_NAV]), _case([ON_NAV, ON_REGELIDE])])
    assert said == [["https://www.nav.no/aap", OWN_PAGE]] * 2


def test_a_register_or_a_catalogue_is_named_for_what_it_is():
    form = ["Søknad", "https://data.brreg.no/oppgaveregisteret/oppslag/skjema/EG", "form"]
    catalogue = ["Skademelding", "https://data.norge.no/nb/services/221e5743", "catalogue_service"]
    grant = ["Videreutdanning", "https://tilskudd.lottstift.no/ordning/DT-0715", "tilskudd_no"]
    _, said = _go([_case([form]), _case([catalogue]), _case([grant])])
    assert said == [[form[1], "Se skjemaet i Oppgaveregisteret"], [catalogue[1], "Se den i Felles datakatalog"], [grant[1], OWN_PAGE]]


def test_without_a_source_the_kommunes_page_is_named_and_without_both_there_is_no_button():
    _, said = _go([_case([], [IN_OSLO]), _case([])])
    assert said == [[IN_OSLO[2], "Se den hos Oslo kommune"], None]


def test_every_kind_of_source_is_either_given_a_button_or_known_not_to_be_the_services_page():
    """A new kind of source must be placed here before it can open anything: otherwise the old fault comes back under another name."""
    kinds = {*servicesources.SOURCES, stateservices.STATE, kommunepages.KOMMUNE, *stateservices.PLACES}
    given, _ = _go([])
    assert kinds == set(given) | NOT_ITS_PAGE and not set(given) & NOT_ITS_PAGE


def test_every_services_button_target_matches_its_label():
    """Every kind, alone and after a list, in every order: «Åpne tjenestens side» is only ever a page of the service's own, never Regel-IDE's."""
    given, _ = _go([])
    address = {"own_page": "https://www.nav.no/aap", "tilskudd_no": "https://tilskudd.lottstift.no/ordning/DT-0715", "form": "https://data.brreg.no/oppgaveregisteret/oppslag/skjema/EG",
               "catalogue_service": "https://data.norge.no/nb/services/221e5743", regelidekommune.INPUT: LIST, "regelide": "https://github.com/FinnurO/regel-ide"}
    sources = [["T", url, kind] for kind, url in address.items()]
    cases = [_case([a, b]) for a in sources for b in sources] + [_case([a]) for a in sources]
    _, said = _go(cases)
    for case, (url, label) in zip(cases, said, strict=True):
        kind = next((s[2] for s in case["src"] if s[2] in given), None)
        assert (url, label) == ((address[kind], given[kind]) if kind else (PORTAL + "service-type/service_type%3Asykehjem", "Åpne tjenesten i portalen"))
        assert label != OWN_PAGE or (not re.search(r"finnuro|github", url, re.I) and kind in ("own_page", "tilskudd_no"))


class _Nothing:
    def has(self, name: str) -> bool:
        return False


def test_the_pack_says_which_kind_each_source_of_a_service_is():
    service = {"id": "service_type:sykehjem", "description": None, "legal_basis": [], "kommuner_with_a_form": None, "registered_services": [], "drafted": None,
               "sources": [{"title": "Plass i sykehjem", "url": LIST, "source": regelidekommune.INPUT}, {"title": "Egen", "url": None, "source": servicesources.OWN}]}
    assert _service(service, _Nothing(), {}, {}, [], None, {})["src"] == [["Plass i sykehjem", LIST, regelidekommune.INPUT]]


def test_the_portal_opens_one_service_at_the_address_the_button_gives():
    """«#service-types» is the list of all services; one service is at «#service-type/<its whole id>», and the pack keeps only what follows «service_type:»."""
    portal = (Path(__file__).resolve().parents[1] / "site" / "portal" / "src" / "share.js").read_text("utf-8")
    assert 'name === "service-type" ? serviceTypeView(args[0])' in portal
    assert 'P + "service-type/" + encodeURIComponent("service_type:" + t.id)' in (SRC / "vindu-innhold.js").read_text("utf-8")
    assert 'slug, state, description = service["id"].split(":")[1]' in (SRC.parents[2] / "core" / "publish" / "ogl_publish" / "tvilling" / "lists.py").read_text("utf-8")


def test_the_source_of_a_row_in_the_services_table_opens_that_service_and_a_program_still_gets_its_plain_page():
    """Issue #1349: «Kilde: Portalen» opened the list of all services. The row's address and the one a program copies are run on the page's own code."""
    if not shutil.which("node"):
        pytest.skip("no node")
    table = (SRC / "flater.js").read_text("utf-8")
    rows = table[table.index("const svRows = DATA.services.map("):]
    link = re.search(r"^ +links: (\[.*\]),$", rows, re.M).group(1)  # type: ignore[union-attr]
    copied = (SRC / "pyramide.js").read_text("utf-8")
    part = copied[copied.index("const openLink ="): copied.index("function context()")]
    program = (f'const P = "{PORTAL}", LES = "https://forvaltningstvilling.no/les/dokument/", DATA = {{docs: []}}, s = [0, 0, 0, 0, "syke-hjem_2"];\n{part}\n'
               f"const links = {link};\nconsole.log(JSON.stringify([links[0], openLink({{links}})]));")
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    program_page = "https://forvaltningstvilling.no/les/tjeneste/syke-hjem_2"
    assert json.loads(done.stdout) == [PORTAL + "service-type/service_type%3Asyke-hjem_2", program_page]
