"""The state's own services on the one list of services (issue #866): the level, the body, the ministry, and sections that are held against the law's words."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

import pytest

import test_publish
from ogl_publish import outsidelinks
from ogl_publish.api import Api
from ogl_publish.build import BuildFailed
from ogl_publish.export import export
from ogl_publish.ministry import MINISTRIES
from ogl_publish.steps import statemore, stateservices
from ogl_publish.steps.services import ROLES
from ogl_publish.store import load
from test_accessibility_check import NODE
from test_publish import MADE, S1, SOURCE_LINES, TYPE, get, make_build
from test_rundskriv_comments_portal import find, render, text

needs_node = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own code")
ROOT = Path(__file__).resolve().parents[1]
GRANT, PASS = "service_type:stat-provestoenad", "service_type:stat-provepass"
CHECKED = {"model": "kontrollmodell", "version": "2"}


def basis(ref: str = "LOV-2001-01-01-1 § 1", quote: str = "Loven skal  sikre prøving.", **more) -> dict:
    return {"ref": ref, "role": "right", "quote": quote, "fit": "whole", "fit_note": None, "valid_from": None, "valid_to": None, "checked_by": CHECKED, **more}


def line(service: str, label: str, **more) -> dict:
    return {"id": "state-service-" + service.split("stat-")[-1], "kind": "state_service", **MADE, "service_type": service, "reading": "own", "label_nb": label, "recipients_nb": "Barn i Norge", "result_nb": "Du får prøve.",
            "body": "Nav", "offer": "benefit", "field_nb": "Barn og familie", "read": "page", "sources": [{"source": "own_page", "source_id": "https://www.nav.no/prove", "title": label, "url": "https://www.nav.no/prove"}],
            "legal_basis": [basis()], "why_none": None, **more}


HALF = basis(fit="part", fit_note="Gjelder bare barn under ti år.")
LINES = (
    line(GRANT, "Prøvestønad", legal_basis=[HALF, basis("LOV-2001-01-01-1 § 2", "Dette står ikke i paragrafen."), basis(valid_from="2999-01-01"), basis(valid_to="1999-12-31")]),
    line(PASS, "Prøvepass", body="Domstolene", read="title", offer="permit", field_nb="Pass, reise og ID", legal_basis=[], why_none="Fant ingen paragraf om dette."),
    line(TYPE, "Prøving hos Nav", id="state-service-proving", reading="in", legal_basis=[], sources=[{"source": "own_page", "source_id": "https://www.nav.no/proving", "title": "Prøving", "url": "https://www.nav.no/proving"}]),
)


def other(name: str, label: str, **more) -> dict:
    return {"id": "state-more-" + name, "kind": "state_service_more", **MADE, "label_nb": label, "recipients_nb": "Alle", "result_nb": "Du får svar.", "body": "Nav", "offer": "grant", "read": "page", "service_type": None,
            "sources": [{"source": "own_page", "source_id": "https://www.nav.no/mer", "title": label, "url": "https://www.nav.no/mer"}], **more}


REGISTER = [{"source": "form", "source_id": "form:1", "title": "Prøveskjema", "url": "https://data.brreg.no/skjema/1"}]
OTHERS = (
    other("proveraad", "Prøveråd", read="title"),
    other("provekurs", "Prøvekurs"),
    other("provetilskudd", "Prøvetilskudd", body="Avinor", read="register", sources=REGISTER),
    other("proving-igjen", "Prøving en gang til", service_type=TYPE),
)


def law_of(name: str, **more) -> dict:
    return {"id": "state-law-" + name, "kind": "state_service_basis", **MADE, "service": "state-more-" + name, "field_nb": "Prøving", "legal_basis": [], "why_none": None, "none_kind": None, "funding_said": None, **more}


BASES = (
    law_of("provekurs", legal_basis=[HALF, basis("LOV-2001-01-01-1 § 2", "Dette står ikke i paragrafen.")]),
    law_of("provetilskudd", why_none="Tilskuddet bygger på statsbudsjettet.", none_kind="budget", funding_said="Statsbudsjettet kap. 1, post 70"),
)


@pytest.fixture(scope="module")
def served(tmp_path_factory) -> tuple[Api, Path]:
    tmp = tmp_path_factory.mktemp("state_services")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(test_publish, "SOURCE_LINES", (*SOURCE_LINES, *LINES, *OTHERS, *BASES))
        build = make_build(tmp)
    database = load(build.write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist")
    return Api(database), tmp / "dist"


def services_of(api: Api) -> dict[str, dict]:
    return {t["id"]: t for t in get(api, "/v1/service-types")["data"]}


def test_a_state_service_is_on_the_same_list_with_its_body_and_ministry(served):
    services = services_of(served[0])
    grant = services[GRANT]
    assert grant["level"] == "stat" and grant["field"] == "Barn og familie" and grant["result"] == "Du får prøve." and grant["review_status"] == "unreviewed"
    assert (grant["state"]["body"], grant["state"]["ministry"]) == ("Nav", "Arbeids- og inkluderingsdepartementet") and grant["state"]["ministry_source"]["url"].startswith("https://virksomhet.brreg.no/")
    assert services[PASS]["state"]["ministry"] is None and services[PASS]["state"]["why_none"]   # the register has the courts under no ministry
    assert all(t["state"] is None for t in services.values() if t["level"] != "stat") and grant["chapters"] == []


def test_a_section_is_shown_only_while_its_words_and_its_days_hold(served):
    grant = services_of(served[0])[GRANT]
    assert [(b["section_id"], b["fit"], b["fit_note"], b["checked_by"]) for b in grant["legal_basis"]] == [(S1, "part", HALF["fit_note"], CHECKED)]
    assert Counter(x["reason"] for x in grant["state"]["left_out"]) == {"quote_not_in_section": 1, "not_yet": 1, "no_longer": 1}


def test_a_kommune_service_on_a_state_page_stands_once_with_the_page_as_a_source(served):
    services = services_of(served[0])
    assert services[TYPE]["level"] == "kommune" and [s["source"] for s in services[TYPE]["sources"]] == ["own", "regelide_kommune", "own_page"]
    page = services[TYPE]["sources"][-1]
    assert page["generated_by"] is None and page["placed_by"] == MADE["generated_by"] and page["url"] == "https://www.nav.no/proving"
    assert sum(t["level"] == "stat" for t in services.values()) == 2


def test_what_is_told_of_kommuner_does_not_count_the_state(served):
    api = served[0]
    assert not {GRANT, PASS} & {s["id"] for s in get(api, "/v1/build-basis")["data"]["services"]}
    assert GRANT not in json.dumps(get(api, "/v1/explore")) and GRANT not in json.dumps(get(api, "/v1/pyramid"))


def test_a_section_and_the_answer_to_what_a_change_reaches_have_the_state_service(served):
    api = served[0]
    tie = next(t for t in get(api, f"/v1/sections/{S1}/services")["data"] if t["service_type_id"] == GRANT)
    assert tie["service"]["level"] == "stat" and tie["roles"] == ["right"] and tie["fit_note"] == HALF["fit_note"] and tie["generated_by"] == MADE["generated_by"]
    assert GRANT in {s["id"] for s in get(api, "/v1/consequences", f"sections={S1}")["data"]["services"]}


def test_the_letter_of_an_item_in_a_list_may_be_missing_from_the_quote():
    law = "kan få lån til\na. hjelpemidler,\nb. høreapparat,\n10) førerhund."
    assert stateservices._says(law, "lån tilhjelpemidler, høreapparat,") and stateservices._says(law, "b. høreapparat") and stateservices._says(law, "høreapparat, førerhund")
    assert not stateservices._says(law, "lån til førerhund")


@pytest.mark.parametrize("change, fault", [
    ({"review_status": "accepted"}, "the line is not made or marked as it must be"),
    ({"service_type": "service_type:provestoenad"}, "the service has no id of its own"),
    ({"reading": "in"}, "it is said to be a service that is not on the list, or brings sections of its own"),
    ({"body": ""}, "a word the page needs is missing or unknown"),
    ({"sources": [{"source": "own_page", "source_id": "x", "title": "x", "url": "http://nav.no"}]}, "a source has no title or address"),
    ({"legal_basis": [basis(fit="part")]}, "a section has no quote, no check by another model, or does not say how it fits"),
    ({"legal_basis": [basis(checked_by=MADE["generated_by"])]}, "a section has no quote, no check by another model, or does not say how it fits"),
    ({"legal_basis": []}, "it must have a section, or say why it has none"),
])
def test_a_line_that_says_too_little_is_a_fault(change, fault):
    assert fault in {f for _, f in stateservices.line_faults([{**LINES[0], **change}], {TYPE}, ROLES)}


def test_a_line_there_twice_is_a_fault_and_stops_the_build(tmp_path: Path, monkeypatch):
    assert stateservices.line_faults(LINES, {TYPE}, ROLES) == []
    monkeypatch.setattr(test_publish, "SOURCE_LINES", (*SOURCE_LINES, LINES[0], LINES[0]))
    with pytest.raises(BuildFailed, match="every line is marked, stands once"):
        make_build(tmp_path).write(tmp_path / "builds")


def test_the_committed_lines_hold_and_each_body_is_under_a_ministry_or_said_to_be_without():
    lines = [json.loads(x) for x in (ROOT / "core/publish/drafts/service_types.jsonl").read_text("utf-8").splitlines()]
    state = [x for x in lines if x["kind"] == "state_service"]
    own = {x["id"].replace("service-type-", "service_type:", 1) for x in lines if x["kind"] == "service_type"}
    assert len(state) >= 349 and stateservices.line_faults(state, own, ROLES) == []
    bodies = {r["body"]: r for r in map(json.loads, stateservices.BODIES_FILE.read_text("utf-8").splitlines())}
    assert {x["body"] for x in state} - set(bodies) == {"Domstolene"} and {r["ministry"] for r in bodies.values()} <= set(MINISTRIES)


def test_an_address_at_tilskudd_no_has_the_form_its_pages_have():
    # With the number alone the site shows "Siden finnes ikke".
    lines = (ROOT / "core/publish/drafts/service_types.jsonl").read_text("utf-8")
    found = re.findall(r"tilskudd\.lottstift\.no/ordning/([^\"]*)", lines)
    assert found and not [x for x in found if not re.fullmatch(r"DT-\d{4}", x)]


def test_the_figures_in_the_note_the_page_links_to_are_those_of_the_committed_lines():
    lines = [json.loads(x) for x in (ROOT / "core/publish/drafts/service_types.jsonl").read_text("utf-8").splitlines()]
    state, note = [x for x in lines if x["kind"] == "state_service"], (ROOT / "docs/lab/2026-12-27-state-services.md").read_text("utf-8")
    own, fits = [x for x in state if x["reading"] == "own"], [b["fit"] for x in state for b in x["legal_basis"]]
    assert f"| In the file | {len(fits)} | {fits.count('whole')} | {fits.count('part')} |" in note
    assert f"{sum(bool(x['legal_basis']) for x in own)} of the {len(own)} new services have a section. The other {sum(bool(x['why_none']) for x in own)} say why" in note
    assert f"That gave {len(state)} services from {len({x['body'] for x in state})} bodies" in note
    assert f"For {sum(x['read'] == 'page' for x in state)} of the {len(state)} the AI read the body's page. For {sum(x['read'] == 'title' for x in state)} it read only the title" in note
    more = [x for x in lines if x["kind"] == "state_service_more"]
    read, bodies = Counter(x["read"] for x in more), {x["body"] for x in more}
    assert f"found {len(more):,} more services at {len(bodies)} bodies" in note and f"so the list has {sum(x['service_type'] is None for x in more):,} new ones" in note
    assert [f"{read[k]:,}" for k in ("page", "title", "register")] == re.findall(r"^\| (?:The body's page|Only [^|]*) \| ([\d,]+) \|$", note, re.M)


# --- the pages ---------------------------------------------------------------------------------------------------

def test_a_ministry_has_the_services_of_the_bodies_under_it(served):
    from ogl_publish.api import ministry_pages
    pages = ministry_pages(served[0].db)
    held = pages["Arbeids- og inkluderingsdepartementet"]["services"]
    assert [(b["body"], [s["id"] for s in b["services"]]) for b in held] == [("Nav", [GRANT])] and pages["Finansdepartementet"]["services"] == []


@needs_node
def test_the_page_of_a_state_service_says_who_has_it_and_how_far_a_section_reaches(served):
    services = services_of(served[0])
    block, item = render("stateBlock", services[GRANT]), text(render("(t => serviceTypeItem(t))", services[GRANT]))
    assert "Nav ligger under" in text(block) and any("departementer/Arbeids-" in a["attrs"]["href"] for a in find(block, "a"))
    assert "oppgir ikke noe departement over Domstolene" in text(render("stateBlock", services[PASS]))
    assert "Nav" in item and "kommunen" not in item and "Kilde: virksomhetens egen side" in item
    assert "bare dekker en del av tjenesten. Gjelder bare barn under ti år." in text(render("(t => typeBasisItem(t.legal_basis[0]))", services[GRANT]))
    gone = text(render("leftOut", services[GRANT]))
    assert "1 paragraf vises ikke, fordi ordene" in gone and "2 paragrafer vises ikke, fordi de ikke gjelder i dag" in gone
    assert "bare lest tittelen" in text(render("foundBlock", services[PASS])) and "Ikke validert" in text(render("foundBlock", services[TYPE]))


@needs_node
def test_the_first_sentence_counts_the_ministry_the_reader_has_chosen(served):
    services = services_of(served[0])
    said = lambda rows, ministry: text(render("(x => el('p', {}, stateLead(...x)))", [rows, ministry]))  # noqa: E731
    assert "2 tjenester fra 2 statlige virksomheter. " in said([services[GRANT], services[PASS]], "")
    assert "1 tjeneste fra 1 statlig virksomhet under Arbeids- og inkluderingsdepartementet. " in said([services[GRANT]], "Arbeids- og inkluderingsdepartementet")
    assert "1 statlig virksomhet der Enhetsregisteret ikke viser noe departement" in said([services[PASS]], "uten-departement")


@needs_node
def test_the_list_names_the_model_that_checked_the_sections(served):
    answer = get(served[0], "/v1/service-types")
    assert "En annen KI-modell (kontrollmodell 2) har kontrollert koblingene" in text(render("listSources", answer))


def test_the_plain_pages_say_what_is_counted_and_name_the_body(served):
    folder = served[1] / "les"
    listing, page = (folder / "tjenester.html").read_text("utf-8"), (folder / "tjeneste" / "stat-provestoenad.html").read_text("utf-8")
    assert "3 tjenester som kommuner og fylkeskommuner yter, og 2 som staten yter" in listing and "har skrevet 2 av dem" in listing and "(ytes av Nav)" in listing
    assert "Ytes av Nav" in page and "Gjelder bare barn under ti år" in page and "https://www.nav.no/prove" in page and "Regel-IDE" not in page.split("Hvor KI fant tjenesten")[1].split("</ul>")[0]


# --- the rest of the state's services, with the sections found for them ---------------------------------------------------------------------

def test_the_others_are_a_list_of_their_own_with_the_body_and_what_the_model_saw(served):
    answer = get(served[0], "/v1/state-services")
    rows = {r["label"]: r for r in answer["data"]}
    assert set(rows) == {"Prøvekurs", "Prøveråd", "Prøvetilskudd", "Prøving en gang til"} and rows["Prøvetilskudd"]["ministry"] is None and rows["Prøveråd"]["ministry"] == "Arbeids- og inkluderingsdepartementet"
    assert all(r["review_status"] == "unreviewed" and r["generated_by"]["model"] for r in rows.values()) and "never that the service has no legal basis" in answer["caveats"][0]
    course, grant, advice = rows["Prøvekurs"], rows["Prøvetilskudd"], rows["Prøveråd"]
    assert [(b["section_id"], b["fit"], b["fit_note"], b["checked_by"], b["section_number"]) for b in course["legal_basis"]] == [(S1, "part", HALF["fit_note"], CHECKED, "1")] and [x["reason"] for x in course["left_out"]] == ["quote_not_in_section"]
    assert (grant["legal_basis"], grant["none_kind"], grant["funding_said"]) == ([], "budget", "Statsbudsjettet kap. 1, post 70") and advice["basis_on"] is None and advice["why_none"] is None
    assert json.loads((served[1] / "data/state_services.json").read_text("utf-8")) == answer["data"]
    assert get(served[0], "/v1/service-types")["page"]["sources"]["more_of_the_state"] == 3   # the third is the kommune's, and on the list already


@pytest.mark.parametrize(("change", "fault"), [
    ({"service_type": "service_type:finnes-ikke"}, "not on the list"), ({"sources": REGISTER}, "does not agree with where it was found"), ({"read": "guess"}, "missing or unknown"),
    ({"sources": [{**REGISTER[0], "url": "http://nav.no"}]}, "no title or address"), ({"review_status": "reviewed"}, "marked as it must be"), ({"id": "state-more-provestoenad"}, "with its sections already")])
def test_one_of_the_others_that_says_too_little_is_a_fault(change, fault):
    assert any(fault in words for _, words in statemore.line_faults([{**other("a", "Et råd"), **change}], {TYPE, GRANT}))
    assert statemore.line_faults([other("a", "Et råd")], {TYPE, GRANT}) == []


@pytest.mark.parametrize(("change", "fault"), [
    ({"service": "state-more-finnes-ikke"}, "not among these"), ({"legal_basis": [basis(fit="part")]}, "does not say how it fits"), ({"legal_basis": [basis(checked_by=MADE["generated_by"])]}, "no check by another model"), ({"legal_basis": []}, "or say why it has none"), ({"why_none": "Fant ingen."}, "or say why it has none"),
    ({"legal_basis": [], "why_none": "Fant ingen.", "none_kind": "guess"}, "or say why it has none"), ({"review_status": "reviewed"}, "marked as it must be")])
def test_a_reading_of_the_law_that_says_too_little_is_a_fault(change, fault):
    services = {"state-more-provekurs", "state-more-provetilskudd"}
    assert statemore.basis_faults(BASES, services, ROLES) == []
    assert any(fault in words for _, words in statemore.basis_faults([{**BASES[0], **change}], services, ROLES)) and statemore.basis_faults([BASES[0], BASES[0]], services, ROLES)


@needs_node
def test_a_section_says_which_of_the_others_rest_on_it(served):
    answer = get(served[0], f"/v1/sections/{S1}/state-services")
    assert [(r["label"], r["url"], r["fit_note"], r["generated_by"]) for r in answer["data"]] == [("Prøvekurs", "https://www.nav.no/mer", HALF["fit_note"], MADE["generated_by"])]
    year = json.loads((served[1] / f"data/section_state/{S1.split(':')[1][:4]}.json").read_text("utf-8"))
    assert year == {S1: answer["data"]}
    block = text(render("stateServicesHere", answer))
    assert "Flere statlige tjenester som bygger på paragrafen (1)" in block and "Ikke validert" in block and "Gjelder bare barn under ti år." in block


def test_the_committed_lines_of_the_others_hold_and_the_note_counts_them():
    lines = [json.loads(x) for x in (ROOT / "core/publish/drafts/service_types.jsonl").read_text("utf-8").splitlines()]
    more = [x for x in lines if x["kind"] == "state_service_more"]
    known = {x["service_type"] for x in lines if x["kind"] == "state_service"} | {x["service_type"] for x in more if x["service_type"]}
    assert statemore.line_faults(more, known) == []
    bases, new = [x for x in lines if x["kind"] == "state_service_basis"], {x["id"] for x in more if not x["service_type"]}
    assert statemore.basis_faults(bases, new, ROLES) == [] and {x["service"] for x in bases} == new
    fits, none = [b["fit"] for x in bases for b in x["legal_basis"]], Counter(x["none_kind"] for x in bases if x["none_kind"])
    note, read = (ROOT / "docs/lab/2026-12-27-state-services.md").read_text("utf-8"), Counter(x["read"] for x in more)
    held = sum(bool(x["service_type"]) for x in more)
    assert f"found {len(more):,} more services at {len({x['body'] for x in more})} bodies" in note and f"{held} of them are services a kommune provides" in note and f"{len(more) - held:,} new ones" in note
    assert [f"| {read[k]:,} |" in note for k in ("page", "title", "register")] == [True] * 3
    assert f"{sum(bool(x['legal_basis']) for x in bases):,} of the {len(new):,} have at least one section" in note and f"| In the file now | {len(fits):,} | {fits.count('whole'):,} | {fits.count('part'):,} |" in note
    assert [f"| {none[k]} |" in note for k in statemore.NONE_KINDS] == [True] * 5 and f"The other {sum(none.values()):,} say why" in note


@needs_node
def test_the_page_says_which_sections_were_found_and_what_the_model_saw(served):
    rows = get(served[0], "/v1/state-services")["data"]
    whole = text(render("(rows => stateMoreBlock(rows, false))", rows))
    assert "Flere statlige tjenester (3)" in whole and "1 til står også i oversikten som kommunale tjenester" in whole and "1 av dem viser paragrafene den bygger på" in whole and "kontrollmodell 2" in whole and "Ikke validert" in whole and "Avinor (1)" in whole
    found = text(render("(rows => stateMoreBlock(rows, true))", rows))
    assert "KI har bare lest tittelen på siden · Vi har ikke lett etter paragrafer ennå" in found and "Vi har ingen paragraf. KI skriver: «Tilskuddet bygger på statsbudsjettet.»" in found and "bare dekker en del av tjenesten. Gjelder bare barn" in found and "ifølge tilskudd.no" in found and "KI har bare funnet den i et register" in found and "Vi har den også som kommunal tjeneste" in found


def test_a_ministry_counts_the_others_and_the_plain_pages_have_them(served):
    from ogl_publish.api import ministry_pages
    held = ministry_pages(served[0].db)["Arbeids- og inkluderingsdepartementet"]["services"]
    assert [(b["body"], len(b["services"]), b["more"]) for b in held] == [("Nav", 1, 2)] and held[0]["more_with_law"] == 1
    page = (served[1] / "les/tjenester-stat/arbeids-og-inkluderingsdepartementet.html").read_text("utf-8")
    assert "Prøveråd" in page and "https://www.nav.no/mer" in page and "fant dem for 1 av dem" in page and "Gjelder bare barn under ti år" in page and "samme tjeneste som en vi har fra før" in page
    assert "tjenester-stat/arbeids-og-inkluderingsdepartementet.html" in (served[1] / "les/tjenester.html").read_text("utf-8")


def test_the_link_check_gets_every_address_though_the_repeated_files_are_not_read(served):
    """The folder section_state says again what other files say (outsidelinks.SAID_ELSEWHERE)."""
    listed = set(outsidelinks.read(served[1] / outsidelinks.FILE))
    said = {r["url"] for path in (served[1] / "data/section_state").glob("*.json") for r in (x for rows in json.loads(path.read_text("utf-8")).values() for x in rows)}
    assert said and said <= listed
