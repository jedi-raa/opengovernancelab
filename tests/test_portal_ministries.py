"""What the portal says of the ministries: the line on a law, and what the counts mean for a kommune."""

from __future__ import annotations

import shutil

import pytest

from test_rundskriv_comments_portal import find, render, text

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")
OWN = "Kommunal- og distriktsdepartementet"


def row(name: str, laws: int, with_duties: int, sections: int) -> dict:
    return {"ministry": name, "laws": laws, "laws_with_duty_candidates": with_duties, "law_duty_candidates": sections}


ROWS = [row(OWN, 10, 5, 20), row("Kunnskapsdepartementet", 10, 2, 50), row("Finansdepartementet", 30, 1, 10), row("Forsvarsdepartementet", 5, 0, 0)]
PAGE = {"laws": 55, "laws_with_duty_candidates": 8, "law_duty_candidates": 80}   # each law once


def finding(rows: list[dict], page: dict):
    return render("ministryFinding", {"__args": [rows, page]})


def test_the_line_on_a_law_names_every_ministry_with_a_link_and_says_who_says_so():
    node = render("ministryLine", {"ministries": [OWN, "Kunnskapsdepartementet"]})
    assert text(node).startswith("Departementer: ") and "oppgitt av Lovdata" in text(node)
    assert [a["attrs"]["href"] for a in find(node, "a")] == ["#departementer/Kommunal-%20og%20distriktsdepartementet", "#departementer/Kunnskapsdepartementet"]
    assert text(render("ministryLine", {"ministries": ["Kunnskapsdepartementet"]})).startswith("Departement: ")


@pytest.mark.parametrize("document", [{}, {"ministries": None}, {"ministries": []}])
def test_a_law_without_a_ministry_has_no_line_and_no_guess(document):
    assert not render("ministryLine", document)


def test_the_finding_says_both_that_the_ministry_is_a_sign_and_what_it_leaves_out():
    said = text(finding(ROWS, PAGE))
    assert "60 av 80 paragrafer" in said and "(75 %)" in said and "Ikke validert" in said
    assert "5 av de 10 lovene der har minst én slik paragraf (50 %)" in said and "mot 3 av 45 lover ellers (7 %)" in said
    assert "Kunnskapsdepartementet (50) og Finansdepartementet (10)" in said and "Forsvarsdepartementet" not in said


def test_nothing_is_said_without_candidates_or_when_the_ministry_has_another_name():
    assert not finding(ROWS, {**PAGE, "law_duty_candidates": None}) and not finding(ROWS, {**PAGE, "law_duty_candidates": 0})
    assert not finding(ROWS[1:], PAGE)


# --- the second list of possible duties on a ministry's page (issue #1017) ---------------------------------------

def document(key: str, kind: str, first: int, found: int, by_model: int = 0) -> dict:
    return {"id": key, "kind": kind, "title": f"Prøving {key}", "short_title": None, "in_force_state": None, "in_force_next": None, "in_force_decree": None, "ministries": [OWN],
            "duty_candidates": first, "more_duties": {"found": found, "found_by_words": found - by_model, "found_by_a_model": by_model}}


def ministry(documents: list[dict]) -> dict:
    count = lambda kind: sum(d["kind"] == kind for d in documents)  # noqa: E731
    held = lambda kind: sum(d["kind"] == kind and bool(d["duty_candidates"]) for d in documents)  # noqa: E731
    return {"own_page": True, "laws": count("law"), "regulations": count("forskrift"), "law_duty_candidates": sum(d["duty_candidates"] for d in documents if d["kind"] == "law"),
            "laws_with_duty_candidates": held("law"), "regulations_with_duty_candidates": held("forskrift"), "documents": documents}


def shown(documents: list[dict]) -> str:
    return text(render("ministryLaws", {"__args": [ministry(documents), OWN]}))


def test_a_document_only_on_the_second_list_never_says_none_was_found_and_its_ministry_has_the_link():
    later = [document("law:1", "law", 0, 1, by_model=1), document("forskrift:1", "forskrift", 0, 2)]
    said = shown(later)
    assert "ingen funnet" not in said and "0 på den første listen, 1 funnet senere" in said and "0 på den første listen, 2 funnet senere" in said
    assert "0 av lovene og 0 av forskriftene har paragrafer på den første listen" in said
    assert "1 lov og 1 forskrift til har bare paragrafer på den andre listen, funnet senere av KI og et program som leter etter bestemte ord. Funnet av KI Ikke validert" in said
    link = render("ministryAsks", {"__args": [ministry(later), OWN]})
    assert find(link, "a")[0]["attrs"]["href"].endswith("/kommunekrav")


def test_the_two_lists_are_not_added_and_ai_is_named_only_where_it_found_something():
    said = shown([document("law:1", "law", 3, 2), document("law:2", "law", 0, 0)])
    assert "3 på den første listen, 2 funnet senere" in said and "ingen funnet" in said and "til har bare" not in said and "KI" not in said
    assert not render("ministryAsks", {"__args": [ministry([document("law:2", "law", 0, 0)]), OWN]})


def test_a_build_without_the_second_list_says_what_it_said_before():
    before = [{**document("law:1", "law", 2, 0), "more_duties": None}, {**document("law:2", "law", 0, 0), "more_duties": None}]
    said = shown(before)
    assert "2 paragrafer" in said and "ingen funnet" in said and "første listen" not in said and "senere" not in said


def test_a_document_only_on_the_second_list_stands_before_those_with_none():
    documents = [document("law:1", "law", 0, 0), document("law:2", "law", 0, 1), document("law:3", "law", 2, 0), document("forskrift:1", "forskrift", 0, 0), document("forskrift:2", "forskrift", 0, 3)]
    node = render("ministryLaws", {"__args": [ministry(documents), OWN]})
    names = [text(row).split("Prøving ")[1].split()[0] for body in find(node, "tbody") for row in find(body, "tr")]
    assert names == ["law:3", "law:2", "law:1", "forskrift:2", "forskrift:1"]
    assert text(node).count("Etter dem kommer de som bare har paragrafer funnet senere.") == 2
    assert "Etter dem kommer" not in shown([document("law:1", "law", 2, 1), document("law:2", "law", 0, 0)])
