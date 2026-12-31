"""The page "Lovendringer": the steps towards a change in the law, the nearest first, each row in the step its own source gives it."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from test_portal_coming_changes import entry, part
from test_rundskriv_comments_portal import find, render, text

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
NOW = 4_102_488_000_000  # 1 January 2100, at noon in UTC
LAW = {"document_id": "law:2001-01-01-1", "as_written": "prøveloven"}
SIGNS = {"laws": [], "service_words": [], "kommune_words": [], "may_concern_kommuner": False, "review_status": "unreviewed"}


def bill(case_id: str = "storting:case:1", state: str = "in_storting", events: tuple[str, ...] = (), **more) -> dict:
    return {"case_id": case_id, "state": state, "title": "Endringer i prøveloven", "reference": None, "url": f"https://www.stortinget.no/?p={case_id[-1]}", "session": "2099-2100", "documents": [],
            "events": [{"code": "X", "step": f"Steg {d}", "date": d} for d in events], **SIGNS, **more}


def consultation(ident: str, deadline: str | None, **more) -> dict:
    return {"id": ident, "title": "Forslag om prøving", "url": f"https://www.regjeringen.no/{ident}/", "ministry": "Kunnskapsdepartementet", "published": "2099-12-01", "deadline": deadline, "list_saved": "2099-12-31",
            "summary": None, "status_as_written": None, **SIGNS, **more}


NAMES = {"law:2001-01-01-1": "Prøveloven", "regulation:2002-02-02-2": "Prøveforskriften"}


def act(celex: str = "32099L0001", documents: tuple[str, ...] = (), parliament: bool = False, **more) -> dict:
    return {"celex": celex, "designation": f"Direktiv (EU) {celex}", "subject": "on trials", "adopted": "2099-03-02", "end_of_validity": None, "by_parliament_and_council": parliament, "documents": list(documents),
            "decisions": [], "url": f"https://eur-lex.europa.eu/{celex}", "may_concern_kommuner": False, "review_status": "unreviewed", **more}


def sort(scope: str = "alle", area: str | None = None, coming=(), bills=(), sent=(), areas=(), types=(), eu=()) -> dict:
    """What sorted() puts in each step, by the key of the row, and what several() counts across them."""
    given = {"coming": list(coming), "bills": list(bills), "hearings": {"storting_hearings": [], "ministry_consultations": list(sent)}, "areas": list(areas), "types": list(types), "eu": {"acts": list(eu), "documents": NAMES}}
    code = """(a => { const s = lawChanges.sorted(a.given, a.scope, a.area, a.now);
      return el("p", {}, JSON.stringify({ dated: s.dated.map(e => e.date), undated: s.undated.length, bills: s.bills.map(b => [b.case_id.slice(-1), b.next && b.next.date, b.last && b.last.step]),
        passed: s.passed.map(b => b.case_id.slice(-1)), open: s.open.map(h => h.id), eu: s.eu.map(r => r.celex), several: lawChanges.several(s) })); })"""
    return json.loads(text(render(code, {"given": given, "scope": scope, "area": area, "now": NOW})))


def test_a_change_whose_day_has_come_is_no_longer_on_its_way():
    assert sort(coming=[entry(date="2100-01-01"), entry(date="2099-06-01"), entry(date="2100-01-02"), entry(date=None)]) | {"several": []} == {
        "dated": ["2100-01-02"], "undated": 1, "bills": [], "passed": [], "open": [], "eu": [], "several": []}


def test_bills_stand_by_their_next_day_and_a_step_that_is_planned_is_not_said_to_be_reached():
    found = sort(bills=[bill("c:1"), bill("c:2", events=("2099-12-01", "2100-03-01")), bill("c:3", events=("2099-11-01", "2100-02-01", "2100-02-09")), bill("c:4", "not_announced", events=("2099-12-20",))])
    assert found["bills"] == [["3", "2100-02-01", "Steg 2099-11-01"], ["2", "2100-03-01", "Steg 2099-12-01"], ["1", None, None]] and found["passed"] == ["4"]


def test_only_open_consultations_are_open_and_the_nearest_deadline_is_first():
    assert sort(sent=[consultation("b", "2100-02-01"), consultation("late", "2099-12-31"), consultation("a", "2100-01-05"), consultation("none", None)])["open"] == ["a", "b"]


def test_a_kommune_sees_what_may_concern_kommuner_and_nothing_else():
    rows = {"coming": [entry(date="2100-02-02"), entry(date="2100-03-03", levels=[])], "bills": [bill("c:1"), bill("c:2", may_concern_kommuner=True)], "sent": [consultation("a", "2100-01-05"), consultation("b", "2100-01-06", may_concern_kommuner=True)]}
    everything, kommune = sort(**rows), sort("kommune", **rows)
    assert (len(everything["dated"]), len(everything["bills"]), everything["open"]) == (2, 2, ["a", "b"])
    assert (kommune["dated"], [b[0] for b in kommune["bills"]], kommune["open"]) == (["2100-02-02"], ["2"], ["b"])


def test_a_service_area_is_tied_by_the_laws_it_rests_on_and_a_title_also_by_the_words_for_a_service():
    areas, types = [{"id": "service_area:prøving", "laws": [{"document_id": "law:2001-01-01-1"}]}, {"id": "service_area:annet", "laws": []}], [{"id": "service_type:prøve", "service_area_id": "service_area:annet"}]
    rows = {"areas": areas, "types": types, "coming": [entry(date="2100-02-02"), entry(date="2100-02-03", document_id="law:1999-01-01-9")],
            "bills": [bill("c:1", laws=[LAW]), bill("c:2", service_words=[{"service_type_id": "service_type:prøve"}]), bill("c:3")]}
    first, other = sort(area="service_area:prøving", **rows), sort(area="service_area:annet", **rows)
    assert (first["dated"], [b[0] for b in first["bills"]]) == (["2100-02-02"], ["1"]) and (other["dated"], [b[0] for b in other["bills"]]) == ([], ["2"])


def test_a_law_is_told_of_as_changing_in_several_steps_only_when_two_steps_name_it():
    twice = sort(coming=[entry(date="2100-02-02"), entry(date=None)])
    assert twice["several"] == []
    across = sort(coming=[entry(date="2100-02-02")], bills=[bill(laws=[LAW])], sent=[consultation("a", "2100-01-05", laws=[LAW])])
    assert across["several"] == [{"id": LAW["document_id"], "name": "Prøveloven", "adopted": 1, "bills": 1, "open": 1, "eu": 0}]


def test_a_row_says_what_is_done_to_the_document_and_marks_a_possible_duty():
    node = render("lawChanges.changeRow", entry(parts=[part(), part(id="q"), part(id="r", change="add")]))
    said = " ".join(text(node).split())
    assert "2 deler endres, 1 del er ny" in said and "kan gi kommunen en plikt" in said and "Ikke validert" in said
    hrefs = [a["attrs"]["href"] for a in find(node, "a")]
    assert "#document/law%3A2001-01-01-1" in hrefs and any(h.startswith("#kommende-endringer/kommune/law%3A2001-01-01-1/2999-01-01") for h in hrefs)
    assert "plikt" not in text(render("lawChanges.changeRow", entry(levels=[])))
    assert "kan være i kraft før" in text(render("lawChanges.changeRow", entry(parts=[part(timing="effect")])))


def test_a_bill_links_to_the_case_and_its_papers_and_says_when_no_day_is_set():
    papers = [{"kind": "regjering", "text": "Prop. 1 L", "url": "https://www.regjeringen.no/prop-1/"}, {"kind": "annet", "text": "Noe annet", "url": "https://www.stortinget.no/annet"}]
    node = render("lawChanges.billRow", {"__args": [{**bill(documents=papers), "next": None, "last": None}, [], NOW]})
    hrefs = [a["attrs"]["href"] for a in find(node, "a")]
    assert "https://www.stortinget.no/?p=1" in hrefs and "https://www.regjeringen.no/prop-1/" in hrefs and "https://www.stortinget.no/annet" not in hrefs
    assert "ikke satt opp neste dato" in text(node)


@pytest.mark.parametrize(("title", "shown"), [
    ("Representantforslag fra stortingsrepresentantene Første Prøve og Andre Prøve om endringer i prøveloven", "Representantforslag om endringer i prøveloven"),
    ("Representantforslag fra stortingsrepresentant Første Prøve om lov om prøving", "Representantforslag om lov om prøving"),
    ("Endringer i prøveloven (prøving om natten)", "Endringer i prøveloven (prøving om natten)")])
def test_a_members_bill_is_named_by_its_matter(title, shown):
    assert text(render("(t => el('p', {}, lawChanges.matter(t)))", {"__args": [title]})) == shown


AREA = {"id": "service_area:prøving", "label": "Prøving", "laws": [{"document_id": "law:2001-01-01-1"}], "cost_lines": []}


def drawn(scope: str = "alle", area: str | None = None, bills=(), sent=(), eu=None, provenance=()) -> str:
    """The words of the whole page, as the reader gets them after a choice."""
    body = {"data": {}, "caveats": [], "page": {}, "provenance": list(provenance)}
    given = {"coming": [], "bills": list(bills), "hearings": {"storting_hearings": [], "ministry_consultations": list(sent)}, "areas": [AREA], "types": [], "eu": None if eu is None else {"acts": list(eu), "documents": NAMES}}
    code = """(a => { let page; show = (...nodes) => { page = el("div", {}, nodes); }; visit = () => {}; foot = () => {}; lawChanges.draw(a); return page; })"""
    return " ".join(text(render(code, {"given": given, "bodies": [body, body, body, body, body if eu is not None else None], "scope": scope, "area": area, "chosen": None, "kommuner": [], "own": {}, "now": NOW, "unknown": None})).split())


def test_the_counts_say_what_they_cover_when_the_reader_has_chosen():
    """QA on PR 876: two open hearings on one service area were told of as all that Stortinget and the ministries had open."""
    rows = {"bills": [bill("c:1", laws=[LAW], may_concern_kommuner=True), bill("c:2")], "sent": [consultation("a", "2100-01-05", laws=[LAW], may_concern_kommuner=True), consultation("b", "2100-01-06")]}
    everything, area, both, kommune = drawn(**rows), drawn("alle", AREA["id"], **rows), drawn("kommune", AREA["id"], **rows), drawn("kommune", **rows)
    assert "Tallene gjelder bare" not in everything and "2 lovforslag er til behandling i Stortinget" in everything and "Departementene har 2 høringer med åpen frist." in everything
    assert "Tallene gjelder bare det som er knyttet til området Prøving. " in area and area.index("Tallene gjelder bare") < area.index("1 lovforslag knyttet til området Prøving er til behandling i Stortinget")
    assert "med åpen frist knyttet til området Prøving." in area
    assert "Tallene gjelder bare det som er knyttet til området Prøving og kan angå kommuner." in both and "med åpen frist knyttet til området Prøving, som kan angå kommuner." in both
    assert "Tallene gjelder bare det som kan angå kommuner." in kommune and "med åpen frist som kan angå kommuner." in kommune


def test_the_step_of_the_hearings_says_the_day_stortingets_lists_were_read():
    assert "Høringene i Stortinget er lest" not in drawn() and "Høringene i Stortinget er lest 20.12.2026. Nye høringer" in drawn(provenance=[{"input": "storting_hearings", "retrieved_at": "2026-12-20"}])


def test_nothing_found_for_an_area_is_not_told_of_as_nothing_open_at_all():
    said = drawn("alle", AREA["id"], bills=[bill("c:2")], sent=[consultation("b", "2100-01-06")])
    assert "Ingen lovforslag knyttet til området Prøving er til behandling i Stortinget" in said
    assert "Vi fant ingen høringer i Stortinget eller fra departementene med åpen frist knyttet til området Prøving." in said and "med åpen frist." not in said


def test_an_eu_act_follows_the_documents_it_touches_and_counts_as_a_step_of_the_law():
    rows = {"areas": [AREA], "eu": [act("1", ("law:2001-01-01-1",)), act("2", ("regulation:2002-02-02-2",), may_concern_kommuner=True), act("3", parliament=True)]}
    assert (sort(**rows)["eu"], sort("kommune", **rows)["eu"], sort(area=AREA["id"], **rows)["eu"]) == (["1", "2", "3"], ["2"], ["1"])
    assert sort(coming=[entry(date="2100-02-02")], **rows)["several"] == [{"id": LAW["document_id"], "name": "Prøveloven", "adopted": 1, "bills": 0, "open": 0, "eu": 1}]


def test_the_step_from_the_eu_is_there_only_when_the_build_has_read_the_eus_list():
    without, empty = drawn(), drawn(eu=[])
    assert "EU" not in without and "På vei fra EU" in empty and "Vi fant ingen nye EU-regler." in empty
    said = drawn(eu=[act("32099L0001", parliament=True), act("32099R0002", ("regulation:2002-02-02-2",))])
    assert "Vi fant 2 nye EU-regler som ingen norsk lov eller forskrift lenker til." in said and "Vedtatt av Europaparlamentet og Rådet (1)" in said and "Detaljregler, etter den norske loven eller forskriften de berører (1)" in said


def test_an_eu_act_says_what_it_touches_and_never_that_it_applies_in_norway():
    decision = {"celex": "22099D0001", "decided": "2099-06-12", "title": None, "url": "https://eur-lex.europa.eu/22099D0001"}
    node = render("lawChanges.euRow", {"__args": [act(documents=tuple(NAMES), decisions=[decision], end_of_validity="2101-01-01"), NAMES]})
    said, hrefs = " ".join(text(node).split()), [a["attrs"]["href"] for a in find(node, "a")]
    assert "gjelder til" in said and "Prøveloven, Prøveforskriften" in said and "Ikke validert" in said and "Nevnt i EØS-komiteens beslutning" in said and "EØS-avtalen" not in said
    assert {"https://eur-lex.europa.eu/32099L0001", decision["url"], "#document/law%3A2001-01-01-1"} <= set(hrefs)
    assert [s["attrs"].get("lang") for s in find(node, "span") if text(s) == "on trials"] == ["en"]
    bare = " ".join(text(render("lawChanges.euRow", {"__args": [act(), NAMES]})).split())
    assert "Vi har ikke funnet noen beslutning fra EØS-komiteen om den." in bare and "Endrer EU-regler bak" not in bare


def test_an_act_stands_under_every_document_it_touches_and_the_one_with_most_is_first():
    code = "(rows => el('p', {}, JSON.stringify(lawChanges.byDocument(rows, " + json.dumps(NAMES) + ").map(g => [g.name, g.acts.map(r => r.celex)]))))"
    rows = [act("1", ("law:2001-01-01-1", "regulation:2002-02-02-2")), act("2", ("regulation:2002-02-02-2",))]
    assert json.loads(text(render(code, {"__args": [rows]}))) == [["Prøveforskriften", ["1", "2"]], ["Prøveloven", ["1"]]]


def test_nothing_open_is_said_as_nothing_and_not_as_nought():
    said = drawn()
    assert "Ingen høringer er åpne." in said and "0 høringer" not in said and "Den nærmeste fristen står først" not in said


def test_every_older_address_is_still_an_address():
    routes = (SRC / "share.js").read_text("utf-8")
    assert all(re.search(rf'"?{name}"?\s*:', routes) or f'"{name}"' in routes for name in ("horinger", "kommende-endringer", "changes", "changed-sections"))
    page = (SRC / "lawchanges.js").read_text("utf-8")
    assert "#horinger" in page and "Si din mening" in page


# --- issue #1002: a law decision names the sections its act changes, and the days ---

def test_a_law_decision_lists_the_sections_its_act_changes_and_from_when():
    """storting-3: Lovvedtak 30 named no section and no day, though the build has §§ 7-3 and 9-5 from 1.1.2027 and § 8-50 from 1.4.2027."""
    doc = {"document_id": "law:1997-02-28-19", "title": "Lov om folketrygd", "short_title": "Folketrygdloven", "act_id": "law:2026-12-21-93"}
    sec = lambda n, i: part(id=f"p{i}", number=n, part="§ " + n, section_id=f"section:1997-02-28-19:paragraf-{i}", duty=None, duty_levels=[])
    coming = [entry(**doc, date="2027-04-01", parts=[sec("8-50", 3)]), entry(**doc, date="2027-01-01", parts=[sec("7-3", 1), sec("9-5", 2)]), entry(**doc, date=None, parts=[sec("1-1", 4) | {"change": "repeal", "timing": "not_decided"}])]
    changed = [{"document_id": "law:1997-02-28-19", "title": "Lov om folketrygd", "short_title": "Folketrygdloven", "section_id": f"section:1997-02-28-19:paragraf-{i}", "number": f"3-{i}", "act_id": "law:2026-12-21-93"} for i in [1, *range(20, 34)]]   # § 7-3 stands in both lists and is said once
    node = render("actChanges", {"__args": [coming, changed]})
    lines = [" ".join(text(li).split()) for li in find(node, "li")]
    assert lines == ["Folketrygdloven: § 7-3 og § 9-5 endres fra 1.1.2027. Se hva som endres.", "Folketrygdloven: § 8-50 endres fra 1.4.2027. Se hva som endres.", "Folketrygdloven: § 1-1 oppheves. Datoen er ikke bestemt. Se hva som endres.",
                     "Folketrygdloven: " + ", ".join(f"§ 3-{i}" for i in range(20, 31)) + " og § 3-31 og 2 til."]
    hrefs = [a["attrs"]["href"] for a in find(node, "a")]
    assert "#kommende-endringer/alle/law%3A1997-02-28-19/2027-01-01" in hrefs and "#section/section%3A1997-02-28-19%3Aparagraf-1" in hrefs and "#section/section%3A1997-02-28-19%3Aparagraf-20" in hrefs
    assert "Lest fra Lovdatas noter under paragrafene." in text(node)
    assert render("actChanges", {"__args": [[], []]}) is None   # an act with nothing in either list says nothing, not "ingen endringer"
    page = (SRC / "storting.js").read_text("utf-8")
    assert "actChanges((comingRows || []).filter(e => e.act_id === a.act_id), (changedRows || []).filter(r => r.act_id === a.act_id))" in page
