"""Regel-IDE's list of kommune services, the kommuner's forms, and the local regulations on the portal (issues #276, #866, #867)."""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest

from ogl_publish.api import FORMS_FOUND_ARE, LOCAL_REGULATIONS_ARE, REGELIDE_KOMMUNE_IS, Api
from ogl_publish.build import BuildFailed
from ogl_publish.export import export
from ogl_publish.store import load
from ogl_publish.steps import localregulations
from public_services.http import SourceError
from public_services.sources import regelide_kommune as source

from test_accessibility_check import NODE
from test_publish import R1, REGELIDE_KOMMUNE_COMMIT, REGELIDE_KOMMUNE_LIST, S1, get, make_build, regelide_kommune_archive, write_regelide_kommune
from test_rundskriv_comments_portal import find, render, text

needs_node = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own code")
PLACE = "service:regelide-kommune:prove-plass"


# --- the connector ---------------------------------------------------------------------------------------------

def test_only_the_list_and_the_kommuners_files_are_read_from_the_archive():
    files = source.files_in(regelide_kommune_archive())
    assert sorted(p.removeprefix(source.FOLDER + "/") for p in files) == ["kommuner/0301.json", "kommuner/1820.json", "oversikt.json"]
    with pytest.raises(SourceError):
        source.files_in(b"not an archive")
    with pytest.raises(SourceError, match="not a full commit id"):
        source.fetch("main")


def test_the_records_hold_each_form_once_and_no_address_a_reader_cannot_open(tmp_path: Path):
    report = json.loads(write_regelide_kommune(tmp_path).read_text("utf-8"))
    forms = [json.loads(line) for line in (tmp_path / "regelide_kommune_forms.jsonl").read_text("utf-8").splitlines()]
    assert report["ok"] and report["commit"] == REGELIDE_KOMMUNE_COMMIT and report["as_of"] == "2026-12-25"
    assert [(f["name"], f["url"]) for f in forms] == [("Søknad om plass", "https://skjema.no/a/1"), ("Bytte plass", "https://skjema.no/a/2")]
    assert report["forms_with_no_openable_address"] == ["1820: tl-legat"]
    assert [(m["what"], m["right"], m["drawn"]) for m in report["measured"]] == [("legal_basis", 58, 60), ("local_level", 57, 60), ("purpose_and_result", 56, 60), ("form", 115, 120)]


@pytest.mark.parametrize("url, opens", [("https://skjema.no/1", True), ("http://a.no/?x=1&y=2", True), ("javascript:alert(1)", False), ("https://navn@a.no/", False), ("/skjema", False), (None, False), ("https://a.no/x y", False)])
def test_an_address_is_kept_only_when_a_reader_can_be_sent_there(url, opens):
    assert source.openable(url) is opens


@pytest.mark.parametrize("change, failure", [
    (lambda listed: listed.update(lisens="Alle rettigheter"), "list_states_nlod"), (lambda listed: listed["mastere"][0].update(niva="noe nytt"), "every_level_is_known"),
    (lambda listed: listed.update(tilleggstyper=[]), "every_form_has_a_known_service"), (lambda listed: listed["maling"].pop("skjema"), "measures_are_there")])
def test_a_list_that_is_not_what_it_was_fails(tmp_path: Path, change, failure):
    listed = copy.deepcopy(REGELIDE_KOMMUNE_LIST)
    change(listed)
    report = json.loads(write_regelide_kommune(tmp_path, listed=listed).read_text("utf-8"))
    assert not report["ok"] and failure in report["failures"]


# --- the build ------------------------------------------------------------------------------------------------

def test_every_row_is_marked_and_a_section_is_set_only_where_the_address_names_one(tmp_path: Path):
    build = make_build(tmp_path)
    service = next(r for r in build.rows("regelide_kommune_service") if r["id"] == PLACE)
    assert (service["link_class"], service["review_status"], service["kommuner_with_a_form"], service["duty"]) == ("suggested", "unreviewed", 1, "duty")
    assert "made by AI" in service["generated_by"] and "does not name the model" in service["generated_by"]
    assert {(b["ref"], b["section_id"], b["not_mapped"]) for b in build.rows("regelide_kommune_service_basis")} == {("§ 1", S1, None), ("§ 9", None, "section_not_in_document")}
    assert all((f["link_class"], f["review_status"]) == ("suggested", "unreviewed") for f in build.rows("regelide_kommune_form"))
    held = {c["check"]: c["passed"] for c in build.checks if c["check"].startswith("regelide kommune:")}
    assert len(held) == 9 and all(held.values())


WRAPPED = "https://eur05.safelinks.protection.outlook.com/?url=https%3A%2F%2Fskjema.no%2Fa%2F3%3Fx%3D1&data=05%7C02%7Cnavn.navnesen%40a.kommune.no%7C1fd5&reserved=0"


def test_no_form_link_holds_a_persons_name_or_address(tmp_path: Path):
    """QA on PR 873: an Outlook wrapper holds the e-mail address of the one who got the link, in code. A scanner names a file by who used it."""
    links = [WRAPPED, "https://a.no/skjema?til=navn.navnesen%40a.kommune.no", "https://a.no/skjema?neste=https%3A%2F%2Fb.no%2F%3Fd%3Dnavn%2540b.no",
             "https://www.a.kommune.no/download/Navn%20Navnesen_01022019.1234_001.pdf", "https://b.no/finn/?_t_q=plass&_t_ip=192.0.2.1:5&side=2"]
    own = {"1820": {"prove-plass": [{"navn": "Søknad", "url": url} for url in links] + [{"navn": "Send til navn@a.no", "url": "https://a.no/x"}]}}
    report = json.loads(write_regelide_kommune(tmp_path, forms=own).read_text("utf-8"))
    text = (tmp_path / "regelide_kommune_forms.jsonl").read_text("utf-8")
    assert [json.loads(line)["url"] for line in text.splitlines()] == ["https://skjema.no/a/3?x=1", "https://b.no/finn/?side=2"]
    assert report["forms_left_out_for_naming_a_person"] == ["1820: prove-plass"] * 4 and "avnesen" not in text + json.dumps(report)


def test_a_form_with_an_e_mail_address_in_its_link_stops_the_build(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(source, "names_a_person", lambda url, words: False)
    monkeypatch.setattr(source, "address_of", lambda url: url)
    import test_publish

    own = {"1820": {"prove-plass": [{"navn": "Søknad", "url": WRAPPED}]}}
    monkeypatch.setattr(test_publish, "write_regelide_kommune", lambda folder: write_regelide_kommune(folder, forms=own))
    with pytest.raises(BuildFailed, match="holds an e-mail address") as failed:
        make_build(tmp_path).write(tmp_path / "builds")
    assert "navnesen" not in str(failed.value)


@pytest.mark.parametrize("words, name", [
    ("Plass Lenke til et annet nettsted, åpnes i nytt vindu.", "Plass"), ("Plass Lenke til et annet nettsted.", "Plass"), ("Klage pdf, 223 kB, åpnes i nytt vindu.", "Klage pdf, 223 kB"),
    ("Plass Åpnes i nytt vindu.", "Plass"), ("Plass (PDF, 26 kB)", "Plass (PDF, 26 kB)"), ("Fond m.v.", "Fond m.v."), ("Lenke til et annet nettsted.", "Skjema"), (None, "Skjema")])
def test_a_forms_name_is_without_what_a_site_adds_for_screen_readers(words, name):
    assert source.form_name(words) == name


def test_our_own_reading_of_the_sample_names_its_model_and_is_marked():
    """AGENTS.md rule 4 (QA on PR 873): the mark over the page is about Regel-IDE's work, so ours has its own beside it."""
    code = (Path(__file__).resolve().parents[1] / "site" / "portal" / "src" / "services.js").read_text("utf-8")
    assert re.search(r'KI \(Claude Opus 5\.6\) leste for oss 60 [^\n]*26\.12\.2026[^\n]*Ingen person har kontrollert det', code)


def test_a_run_of_the_connector_that_failed_stops_the_build(tmp_path: Path, monkeypatch):
    import test_publish

    listed = {**copy.deepcopy(REGELIDE_KOMMUNE_LIST), "lisens": None}
    monkeypatch.setattr(test_publish, "write_regelide_kommune", lambda folder: write_regelide_kommune(folder, listed=listed))
    with pytest.raises(BuildFailed, match="the list states NLOD 2.0"):
        make_build(tmp_path).write(tmp_path / "builds")


@pytest.mark.parametrize("name, county, code", [
    ("Herøy", "Nordland", "1818"), ("Herøy", "Møre og Romsdal", "1515"), ("Våler", "Hedmark", "3419"), ("Våler", "Østfold", "3114"), ("Hamarøy", "Nordland", "1875"), ("Hábmer", "Nordland", "1875"),
    ("Os", "Hordaland", None), ("Os", "Hedmark", "3430"), ("Aurskog-Høland", "Viken", "3226"), ("Audnedal", "Vest-Agder", None), ("Herøy", None, None), (None, "Nordland", None)])
def test_a_regulation_is_tied_to_a_kommune_of_today_by_name_and_county(name, county, code):
    today = localregulations.kommuner_by_name([("1818", "Herøy (Nordland)"), ("1515", "Herøy (Møre og Romsdal)"), ("3419", "Våler (Innlandet)"), ("3114", "Våler (Østfold)"),
                                               ("1875", "Hamarøy - Hábmer"), ("3430", "Os"), ("3226", "Aurskog-Høland")])
    assert localregulations.kommune_code(name, county, today) == code


# --- the answers ---------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def served(tmp_path_factory) -> tuple[Api, Path]:
    tmp = tmp_path_factory.mktemp("regelide_kommune")
    database = load(make_build(tmp).write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist")
    return Api(database), tmp / "dist"


def test_a_kommune_has_its_forms_by_service_and_its_regulations_newest_first(served):
    api, _ = served
    forms = get(api, "/v1/kommuner/1820/service-forms")
    assert [(s["title"], [f["name"] for f in s["forms"]]) for s in forms["data"]] == [("Plass til prøving", ["Søknad om plass", "Bytte plass"])]
    assert forms["statements"]["review_status"] == "unreviewed" and {FORMS_FOUND_ARE, REGELIDE_KOMMUNE_IS} <= set(forms["caveats"])
    rules = get(api, "/v1/kommuner/1820/local-regulations")
    assert [(r["date"], r["changes"], [b["section_id"] for b in r["legal_basis"]]) for r in rules["data"]] == [("2025-03-01", 1, [S1]), ("2024-03-01", 0, [S1])]
    assert rules["caveats"] == [LOCAL_REGULATIONS_ARE] and rules["statements"]["link_class"] == "asserted"
    assert get(api, "/v1/kommuner/0301/service-forms")["data"] == get(api, "/v1/kommuner/0301/local-regulations")["data"] == []


def test_a_section_says_how_many_local_regulations_are_made_under_it(served, monkeypatch):
    api, _ = served
    monkeypatch.setattr("ogl_publish.api.LOCAL_SHOWN", 1)
    body = get(api, f"/v1/sections/{S1}/local-regulations")
    assert body["page"]["total"] == 2 and body["page"]["shown"] == 1 and body["data"][0]["date"] == "2025-03-01"
    assert get(api, f"/v1/sections/{R1}/local-regulations")["page"]["total"] == 0


def test_no_caveat_says_that_a_regulation_applies_or_that_a_form_is_missing(served):
    for path in ("/v1/kommuner/1820/service-forms", "/v1/kommuner/1820/local-regulations", "/v1/service-types"):
        body = get(served[0], path)
        assert len(body["caveats_nb"]) == len(body["caveats"]) and not re.search(r"mangler|er opphevet", " ".join(body["caveats_nb"]))


# --- the pages ------------------------------------------------------------------------------------------------

@needs_node
def test_a_form_and_a_service_stand_with_the_mark_and_the_way_to_the_source(served):
    body = get(served[0], "/v1/kommuner/1820/service-forms")
    mark = render("regelideKommuneMark", body)
    assert "Forslag fra KI" in text(mark) and "Ikke validert" in text(mark) and "25.12.2026" in text(mark) and "oppgir ikke hvilken modell" in text(mark)
    assert [a["attrs"]["href"] for a in find(mark, "a")] == ["https://finnuro.github.io/regel-ide/kommunetjenester/"]
    assert body["data"][0]["service_type"] == {"id": "service_type:proving", "label": "Prøving for barn"}   # the service on the one list that the entry is (issue #866)


@needs_node
@pytest.mark.parametrize("dokid, at", [("LTII/forskrift/2024-03-01-301", "https://lovdata.no/dokument/LTII/forskrift/2024-03-01-301"), ("javascript:alert(1)", None), (None, None)])
def test_a_regulation_leads_to_its_announcement(dokid, at):
    shown = render('(r => el("p", {}, localRegulation(r)))', {"dokid": dokid, "title": "Forskrift om gebyr"})
    assert text(shown) == "Forskrift om gebyr" and [a["attrs"]["href"] for a in find(shown, "a")] == ([at] if at else [])


@needs_node
def test_the_block_on_a_section_says_how_many_there_are_and_that_it_does_not_show_what_applies(served):
    block = text(render("localRegulationsBlock", get(served[0], f"/v1/sections/{S1}/local-regulations")))
    assert "(2)" in block and "viser ikke hva som gjelder i dag" in block


def test_the_plain_page_of_a_kommune_has_both_and_marks_each_line_ai_made(served):
    page = (served[1] / "les" / "kommune" / "1820.html").read_text("utf-8")
    line = re.search(r"<li>([^\n]*Prøving for barn.*?)</li>", page, re.S)[1]
    assert line.startswith("Forslag fra KI") and "Ikke validert" in line and 'href="https://skjema.no/a/1"' in line
    assert 'href="https://lovdata.no/dokument/LTII/forskrift/2025-03-01-302"' in page and "kunngjort 2 forskrifter" in page
    other = (served[1] / "les" / "kommune" / "0301.html").read_text("utf-8")
    assert "Det betyr ikke at kommunen ikke har noen" in other


def test_a_document_number_under_ten_is_found_with_and_without_the_leading_zero():
    """Lovdata's packs write https://lovdata.no/eli/lov/1981/03/13/06, Regel-IDE's lists write .../6: it is one law."""
    from ogl_publish.steps.regelide import place
    laws, sections = {"https://lovdata.no/eli/lov/1981/03/13/06": "law:1981-03-13-6"}, {("law:1981-03-13-6", "11"): ["law:1981-03-13-6:§11"]}
    for number in ("6", "06"):
        assert place(f"https://lovdata.no/eli/lov/1981/03/13/{number}/nor/§11", laws, sections)["section_id"] == "law:1981-03-13-6:§11"
    assert place("https://lovdata.no/eli/lov/1981/03/13/60/nor/§11", laws, sections)["not_mapped"] == "document_not_in_build"


def test_a_dead_form_link_is_no_link_on_the_plain_page():
    """The owner on 22 Dec 2026: every link to a source is checked. A form that answered 404 is text with the day (issue #424)."""
    from types import SimpleNamespace
    from ogl_publish import plainpages
    url = "https://skjema.example.no/borte"
    own = {"service_forms": [{"id": "s", "title": "Plass", "forms": [{"url": url, "name": "Søknad"}]}], "local_regulations": []}
    pages = SimpleNamespace(build={"has_regelide_kommune": True}, data=lambda name, default=None: own, noted={url: {"url": url, "verdict": "dead", "http_status": 404, "checked_on": "2026-12-26"}})
    pages.web = lambda href, words: plainpages._Pages.web(pages, href, words)
    text = "".join(plainpages._local(pages, "kommune/1820.html", "1820", "Alstahaug"))
    assert f'href="{url}"' not in text and "Lenken svarte 404" in text and "Søknad" in text
