"""One list of services made from several sources (issue #866): each service once, every source named on it."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

import pytest

import test_publish
from ogl_publish.api import Api
from ogl_publish.build import BuildFailed
from ogl_publish.export import export
from ogl_publish.steps.servicesources import REGELIDE_MADE_BY, line_faults
from ogl_publish.store import load
from test_accessibility_check import NODE
from test_publish import SOURCE_LINES, TYPE, S1, get, make_build, source_line
from test_rundskriv_comments_portal import find, render, text

needs_node = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own code")
DRAFTS = Path(__file__).resolve().parents[1] / "core/publish/drafts/service_types.jsonl"
LEGAT = "service_type:legat"
ENTRIES = {"service:regelide-kommune:prove-plass": {"title": "Plass til prøving"}, "service:regelide-kommune:tl-legat": {"title": "Legat"}}


@pytest.fixture(scope="module")
def served(tmp_path_factory) -> tuple[Api, Path]:
    tmp = tmp_path_factory.mktemp("service_sources")
    database = load(make_build(tmp).write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist")
    return Api(database), tmp / "dist"


def test_a_service_two_sources_have_stands_once_with_both_and_each_says_who_made_it(served):
    services = {t["id"]: t for t in get(served[0], "/v1/service-types")["data"]}
    both = services[TYPE]
    assert [(s["source"], s["title"], s["reading"]) for s in both["sources"]] == [("own", "Prøving for barn", None), ("regelide_kommune", "Plass til prøving", "in")]
    assert both["label"] == "Prøving for barn" and both["purpose"] is None and both["kommuner_with_a_form"] == 1   # this project's words stay its own
    assert both["sources"][1]["generated_by"] == REGELIDE_MADE_BY and both["sources"][1]["placed_by"] == {"model": "testmodell", "version": "1"}
    assert Counter(s["source_id"] for t in services.values() for s in t["sources"]).most_common(1)[0][1] == 1


def test_a_service_only_the_other_source_has_is_on_the_list_and_has_no_law_made_up_for_it(served):
    body = get(served[0], f"/v1/service-types/{LEGAT}")["data"]
    assert body["generated_by"] == REGELIDE_MADE_BY and body["legal_basis"] == [] and body["review_status"] == "unreviewed"
    assert [s["source"] for s in body["sources"]] == ["regelide_kommune"] and body["reasoning"] is None and body["description"] is None


def test_a_section_both_name_stands_once_as_ours_and_one_only_the_other_names_has_its_own_role(served):
    basis = get(served[0], f"/v1/service-types/{TYPE}")["data"]["legal_basis"]
    assert [b["role"] for b in basis if b["section_id"] == S1] == ["duty"]
    assert [(b["ref"], b["role"], b["in_build"]) for b in basis if b["source"] == "regelide_kommune"] == [("LOV-2001-01-01-1 § 9", "named", False)]


def test_the_list_of_another_source_is_no_list_of_its_own(served):
    api, dist = served
    assert api.answer("GET", "/v1/regelide-kommune-services", "")[0] == 404
    assert not (dist / "data" / "regelide_kommune.json").exists()
    assert json.loads((dist / "data" / "build.json").read_text("utf-8"))["service_sources"]["entries"] == {"own": 2, "regelide_kommune": 2}


@pytest.mark.parametrize("lines, fault", [
    (SOURCE_LINES[:1], "no line places the entry"),
    ((*SOURCE_LINES, SOURCE_LINES[1]), "the entry is placed twice"),
    ((SOURCE_LINES[0], source_line("tl-legat", "Legater", "own", LEGAT)), "the source has changed the title since the entry was read"),
    ((SOURCE_LINES[0], source_line("tl-legat", "Legat", "in", "service_type:finnes-ikke")), "the line names a service that is not on the list"),
    ((SOURCE_LINES[0], source_line("tl-legat", "Legat", "part", LEGAT, "service_type:finnes-ikke")), "the line names a service that is not on the list"),
    ((SOURCE_LINES[0], source_line("tl-legat", "Legat", "part", LEGAT)), "the line is not made or marked as it must be"),
    ((SOURCE_LINES[0], source_line("tl-legat", "Legat", "own", TYPE)), "the new service is already on the list"),
    ((SOURCE_LINES[0], {**SOURCE_LINES[1], "review_status": "accepted"}), "the line is not made or marked as it must be"),
])
def test_a_line_that_does_not_place_an_entry_is_a_fault(lines, fault):
    assert fault in {f for _, f in line_faults(lines, ENTRIES, {TYPE})}


def test_a_right_line_has_no_fault_and_an_entry_nobody_has_read_stops_the_build(tmp_path: Path, monkeypatch):
    assert line_faults(SOURCE_LINES, ENTRIES, {TYPE}) == []
    monkeypatch.setattr(test_publish, "SOURCE_LINES", SOURCE_LINES[:1])
    with pytest.raises(BuildFailed, match="every entry of another source is placed once"):
        make_build(tmp_path).write(tmp_path / "builds")


def test_a_part_names_what_it_is_a_part_of_and_the_other_way(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(test_publish, "SOURCE_LINES", (SOURCE_LINES[0], source_line("tl-legat", "Legat", "part", LEGAT, TYPE)))
    api = Api(load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served"))
    assert get(api, f"/v1/service-types/{LEGAT}")["data"]["part_of"] == {"id": TYPE, "label": "Prøving for barn"}
    assert get(api, f"/v1/service-types/{TYPE}")["data"]["parts"] == [{"id": LEGAT, "label": "Legat"}]


def test_the_committed_lines_put_every_service_in_one_field_and_place_each_entry_once():
    lines = [json.loads(line) for line in DRAFTS.read_text("utf-8").splitlines()]
    own = {x["id"].replace("service-type-", "service_type:", 1) for x in lines if x["kind"] == "service_type"}
    placed = [x for x in lines if x["kind"] == "service_type_source"]
    assert line_faults(placed, {x["source_id"]: {"title": x["title_as_read"]} for x in placed}, own) == []
    parts = {x["service_type"] for x in placed if x["part_of"]} | {c for x in placed for c in x.get("covers", [])}
    in_field = Counter(s for x in lines if x["kind"] == "service_type_field" for s in x["service_types"])
    assert set(in_field) == (own | {x["service_type"] for x in placed}) - parts and set(in_field.values()) == {1}


# --- the pages ---------------------------------------------------------------------------------------------------

@needs_node
def test_a_service_in_the_list_names_its_sources(served):
    services = {t["id"]: t for t in get(served[0], "/v1/service-types")["data"]}
    both, theirs = text(render("(t => serviceTypeItem(t))", services[TYPE])), text(render("(t => serviceTypeItem(t))", services[LEGAT]))
    assert "Kilder: lovteksten, lest av KI for oss og Regel-IDE" in both and "Skjema funnet hos 1 kommune" in both
    assert "Kilde: Regel-IDE" in theirs and "Vi har ingen paragraf for den" in theirs


@needs_node
def test_the_page_of_a_service_says_who_made_what_and_leads_to_the_source(served):
    service = get(served[0], f"/v1/service-types/{TYPE}")["data"]
    block, choice = render("sourcesBlock", service), text(render("localChoiceBlock", service))
    said = text(block)
    assert "Claude" not in said and "testmodell 1" in said and "oppgir ikke hvilken modell" in said and "KI mener dette er samme tjeneste" in said and "Ikke validert" in said
    assert "https://finnuro.github.io/regel-ide/kommunetjenester/" in [a["attrs"]["href"] for a in find(block, "a")]
    assert "Kommunen kan lage egen forskrift" in choice and "Kommunen setter fristen." in choice and "Ikke validert" in choice


@needs_node
def test_a_service_without_a_section_is_not_said_to_have_its_law_here(served):
    said = {t: str(render("(d => el('p', {}, notYet(d)))", get(served[0], f"/v1/service-types/{t}/build-basis")["data"])) for t in (TYPE, LEGAT)}
    assert "Lovteksten er her" in said[TYPE] and "Vi har ingen lovtekst for tjenesten" in said[LEGAT]


def test_the_plain_pages_have_one_list_with_the_source_on_each_service(served):
    folder = served[1] / "les"
    listing, page = (folder / "tjenester.html").read_text("utf-8"), (folder / "tjeneste" / "legat.html").read_text("utf-8")
    assert "Legat" in listing and "Prøving for barn" in listing and "Kildene står på siden til hver tjeneste" in listing
    # each figure counts what it says: the one only Regel-IDE has is not told as written from the text of the law
    assert "3 tjenester som" in listing and "har skrevet 2 av dem ut fra lovteksten. 1 kommer bare fra Regel-IDEs liste" in listing and "1 av dem som er skrevet ut fra lovteksten, står også i Regel-IDEs liste" in listing
    legat = next(t for t in get(served[0], "/v1/service-types")["data"] if t["id"] == LEGAT)
    assert not legat["kommuner_with_a_form"] and "Vi har ingen paragraf for tjenesten" in page and "har skjema for den" not in page   # no form was found, so none is given as the reason
    assert "Vi har ingen paragraf for tjenesten" in page and "Regel-IDE" in page and "[Ikke validert]" in page
    assert not re.search(r"FinnurO|Finnur\b", re.sub(r'href="[^"]*"', "", page))


@needs_node
def test_a_section_only_another_source_names_is_not_told_as_read_from_the_law_by_us():
    from test_section_services import TIE
    tie = {**TIE, "via": "section", "roles": ["named"], "generated_by": REGELIDE_MADE_BY}
    said = text(render('(a => sectionServicesBlock(a, { kind: "law" }))', {"data": [tie], "caveats": []}))
    assert "Regel-IDE oppgir paragrafen som hjemmel for tjenesten" in said and "ut fra lovteksten" not in said
