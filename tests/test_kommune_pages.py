"""What kommuner show on their own websites, on the one list of services (issue #866): new services, pages for those already there, and no word that a kommune lacks one."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

import test_publish
from ogl_publish import outsidelinks
from ogl_publish.api import Api
from ogl_publish.build import BuildFailed
from ogl_publish.export import export
from ogl_publish.steps import kommunepages
from ogl_publish.steps.services import ROLES
from ogl_publish.store import load
from test_accessibility_check import NODE
from test_publish import MADE, S1, SOURCE_LINES, TYPE, get, make_build
from test_rundskriv_comments_portal import find, render, text
from test_state_services import CHECKED, basis

needs_node = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own code")
ROOT = Path(__file__).resolve().parents[1]
NOTE = ROOT / "docs/lab/2026-12-27-kommune-services.md"
CARD, LOAN = "service_type:provekort", "service_type:provekort-laan"


def page(code: str = "1820", kommune: str = "Alstahaug", slug: str = "kort", **more) -> dict:
    return {"kommune_code": code, "kommune": kommune, "title": f"Om {slug}", "url": f"https://www.{code}.example.no/{slug}", **more}


def line(service: str, label: str | None, **more) -> dict:
    return {"id": "kommune-service-" + service.split(":")[1], "kind": "kommune_service", **MADE, "service_type": service, "reading": "own", "part_of": None, "label_nb": label, "recipients_nb": "Innbyggere", "result_nb": "Du får et kort.",
            "field_nb": "Prøving", "pages": [page(), page("0301", "Oslo")], "legal_basis": [basis(fit="part", fit_note="Sier ikke noe om kortet.")], "why_none": None, **more}


OLD = line(TYPE, None, reading="in", recipients_nb=None, result_nb=None, field_nb=None, legal_basis=[], pages=[page(slug="proving"), page(slug="proving-to")])
LINES = (line(CARD, "Prøvekort", legal_basis=[basis(fit="part", fit_note="Sier ikke noe om kortet."), basis("LOV-2001-01-01-1 § 2", "Dette står ikke i paragrafen.")]),
         line(LOAN, "Lån av prøvekort", reading="part", part_of=CARD, field_nb=None, legal_basis=[], why_none="Loven sier ikke noe om lån."), OLD)


@pytest.fixture(scope="module")
def served(tmp_path_factory) -> tuple[Api, Path]:
    tmp = tmp_path_factory.mktemp("kommune_pages")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(test_publish, "SOURCE_LINES", (*SOURCE_LINES, *LINES))
        build = make_build(tmp)
    database = load(build.write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist")
    return Api(database), tmp / "dist"


def services_of(api: Api) -> dict[str, dict]:
    return {t["id"]: t for t in get(api, "/v1/service-types")["data"]}


def test_a_new_service_is_on_the_same_list_and_a_part_stands_under_the_one_it_is_a_part_of(served):
    services = services_of(served[0])
    card, loan = services[CARD], services[LOAN]
    assert (card["level"], card["field"], card["result"], card["review_status"]) == ("kommune", "Prøving", "Du får et kort.", "unreviewed") and card["state"] is None
    assert [p["id"] for p in card["parts"]] == [LOAN] and loan["part_of"]["id"] == CARD and loan["field"] == "Prøving"
    assert [(b["section_id"], b["source"], b["fit"], b["checked_by"]) for b in card["legal_basis"]] == [(S1, "kommune_page", "part", CHECKED)]
    assert card["kommune_sites"]["left_out"] == [{"ref": "LOV-2001-01-01-1 § 2", "reason": "quote_not_in_section"}] and loan["kommune_sites"]["why_none"] and not loan["legal_basis"]


def test_a_service_from_before_stands_once_with_the_pages_as_one_more_source(served):
    old = services_of(served[0])[TYPE]
    assert old["sources"][-1]["source"] == "kommune_page" and old["sources"][0]["source"] == "own" and old["label"]
    assert (old["kommune_sites"]["kommuner"], old["kommune_sites"]["pages"], old["kommune_sites"]["kommuner_read"]) == (1, 2, 2)   # two pages of one kommune are one kommune


def test_the_pages_are_by_service_and_by_kommune_and_nothing_says_that_one_lacks_a_service(served):
    api = served[0]
    pages = get(api, f"/v1/service-types/{CARD}/kommune-pages")
    assert [(p["kommune"], p["url"]) for p in pages["data"]] == [("Alstahaug", "https://www.1820.example.no/kort"), ("Oslo", "https://www.0301.example.no/kort")]
    assert "does not say that the kommune lacks it" in pages["caveats"][0] and all(p["review_status"] == "unreviewed" and p["generated_by"] == MADE["generated_by"] for p in pages["data"])
    assert {s["id"] for s in get(api, "/v1/kommuner/0301/service-pages")["data"]} == {CARD, LOAN} and get(api, "/v1/kommuner/5601/service-pages")["data"] == []
    assert json.loads((served[1] / "data/service_pages/provekort.json").read_text("utf-8")) == pages["data"]


def test_a_section_has_the_service_with_what_it_does_not_cover_and_who_made_the_tie(served):
    tie = next(t for t in get(served[0], f"/v1/sections/{S1}/services")["data"] if t["service_type_id"] == CARD)
    assert tie["fit_note"] == "Sier ikke noe om kortet." and tie["generated_by"] == MADE["generated_by"]
    assert CARD in {s["id"] for s in get(served[0], "/v1/consequences", f"sections={S1}")["data"]["services"]}


@pytest.mark.parametrize("change, fault", [
    ({"review_status": "accepted"}, "the line is not made or marked as it must be"),
    ({"service_type": TYPE}, "a new service has an id that is taken, or one said to be on the list is not"),
    ({"reading": "part", "field_nb": None, "part_of": "service_type:finnes-ikke"}, "it is a part of a service that is not on the list, or that is a part itself"),
    ({"result_nb": ""}, "a word the page needs is missing, or an old service is given a new one"),
    ({"pages": []}, "a page has no title, kommune or address, or stands twice"),
    ({"pages": [page(url="http://a.no")]}, "a page has no title, kommune or address, or stands twice"),
    ({"legal_basis": [basis(fit="part")]}, "a section has no quote, no check by another model, or does not say how it fits"),
    ({"legal_basis": [basis(checked_by=MADE["generated_by"])]}, "a section has no quote, no check by another model, or does not say how it fits"),
    ({"legal_basis": []}, "it must have a section or say why it has none, and only when no source had one"),
])
def test_a_line_that_says_too_little_is_a_fault(change, fault):
    known = {TYPE: None}
    assert kommunepages.line_faults(LINES, known, {TYPE}, ROLES) == []
    assert fault in {f for _, f in kommunepages.line_faults([{**LINES[0], **change}], known, {TYPE}, ROLES)}


def test_a_section_for_a_service_that_had_one_stops_the_build(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(test_publish, "SOURCE_LINES", (*SOURCE_LINES, {**OLD, "legal_basis": [basis()]}))
    with pytest.raises(BuildFailed, match="kommune pages: every line is marked"):
        make_build(tmp_path).write(tmp_path / "builds")


@needs_node
def test_the_page_shows_the_kommuners_own_pages_and_says_at_least(served):
    api, services = served[0], services_of(served[0])
    block = render("(x => sitesBlock(...x))", [services[CARD], get(api, f"/v1/service-types/{CARD}/kommune-pages")])
    assert {a["attrs"]["href"] for a in find(block, "a")} >= {"https://www.0301.example.no/kort"} and "2 av de 2 kommunene vi har lest. Flere kommuner kan ha den." in text(block) and "Ikke validert" in text(block)
    assert "Kilde: kommunenes nettsider" in text(render("(t => serviceTypeItem(t))", services[CARD])) and "vises ikke, fordi ordene" in text(render("leftOut", services[CARD]))
    said = text(render("listSources", get(api, "/v1/service-types")))
    assert "Kommunenes egne nettsider: 3 tjenester." in said and "2 av tjenestene hadde vi ikke fra før" in said and "kontrollmodell 2" in said


def test_the_plain_pages_have_the_pages_and_count_the_new_services_apart(served):
    folder = served[1] / "les"
    listing, own = (folder / "tjenester.html").read_text("utf-8"), (folder / "tjeneste/provekort.html").read_text("utf-8")
    assert "5 tjenester som kommuner og fylkeskommuner yter" in listing and re.search(r"2 har KI \([^)]*\) funnet på nettsidene til 2 kommuner", listing)
    assert "https://www.0301.example.no/kort" in own and "Loven sier ikke noe om lån." in (folder / "tjeneste/provekort-laan.html").read_text("utf-8")


# --- the lines that are committed -------------------------------------------------------------------------------------

def committed() -> list[dict]:
    return [x for x in map(json.loads, (ROOT / "core/publish/drafts/service_types.jsonl").read_text("utf-8").splitlines()) if x["kind"] == "kommune_service"]


def test_the_figures_in_the_note_the_page_links_to_are_those_of_the_committed_lines():
    lines, note = committed(), NOTE.read_text("utf-8")
    new, old = [x for x in lines if x["reading"] != "in"], [x for x in lines if x["reading"] == "in"]
    pages, fits = lambda rows: sum(len(x["pages"]) for x in rows), [b["fit"] for x in lines for b in x["legal_basis"]]  # noqa: E731
    assert f"| New on the list | {len(new)} |" in note and f"narrower part of another service | {sum(x['reading'] == 'part' for x in new)} |" in note
    assert f"The new services have {pages(new)} pages. {sum(bool(x['pages']) for x in old)} of the services that were on the list already got {pages(old):,} pages" in note
    assert f"| In the file | {len(fits)} | {fits.count('whole')} | {fits.count('part')} |" in note
    assert f"{sum(bool(x['legal_basis']) for x in new)} of the {len(new)} new services have a section. The other {sum(bool(x['why_none']) for x in new)} say why" in note
    assert f"{sum(bool(x['legal_basis']) for x in old)} of the 37 that had none now have one. The other {sum(bool(x['why_none']) for x in old)} say why not" in note
    kommuner = {p["kommune_code"]: p["kommune"] for x in lines for p in x["pages"]}
    assert f"The websites of {len(kommuner)} kommuner were read" in note and all(k in note for k in kommuner.values()) and len(set(kommuner.values())) == len(kommuner)


def test_every_new_service_is_shown_by_two_kommuner_or_more_and_no_address_holds_an_e_mail():
    assert all(len({p["kommune_code"] for p in x["pages"]}) >= 2 for x in committed() if x["reading"] != "in")
    assert not [p for x in committed() for p in x["pages"] if "@" in p["url"] + p["title"] or re.search(r"\d{8}", p["title"])]


def test_the_link_check_gets_every_address_though_the_repeated_files_are_not_read(served):
    """The folder service_pages says again what other files say (outsidelinks.SAID_ELSEWHERE)."""
    listed = set(outsidelinks.read(served[1] / outsidelinks.FILE))
    said = {r["url"] for path in (served[1] / "data/service_pages").glob("*.json") for r in json.loads(path.read_text("utf-8"))}
    assert said and said <= listed
