"""Readers' proposals are looked into and written down in our own words (issue #1290). The reports and the answers from GitHub are made for the tests; none is a reader's."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import reader_proposals as p  # noqa: E402

REPORT = "Hver høst må jeg sende inn de samme papirene om barnet mitt til skolen og til kommunen"
SERVICES = {"service-type-grunnskoleopplaering"}
DRAFT = {
    "state": "proposed", "name_nb": "Send opplysningene én gang", "wrong_nb": "Skolen og kommunen spør om det samme.", "proposal_nb": "De to deler det de har fått.",
    "for_whom_nb": "Foreldre til barn i grunnskolen.", "next_nb": "Kommunen må finne ut om den har lov til å dele.",
    "ways": [{"name_nb": "Del det som er sendt inn", "for_nb": "Færre skjemaer.", "against_nb": "Krever hjemmel."}, {"name_nb": "La det være", "for_nb": "Ingen arbeid nå.", "against_nb": "Foreldre sender det samme to ganger."}],
    "rules": [{"document_id": "law:2023-06-09-30", "place": "§ 2-1", "quote": "rett til grunnskoleopplæring"}], "services": ["service-type-grunnskoleopplaering"], "sources": [],
    "generated_by": {"model": "Claude Opus", "version": "5.6"},
}


@pytest.fixture
def place(tmp_path, monkeypatch):
    """A triage that is done for report 9, an empty list, and packs that hold one section."""
    for name, value in (("page.json", {"received": "2026-12-29T10:00:00Z"}), ("report.json", {"text": REPORT}), ("verdict.json", {"worth": "usable"})):
        p.triage.write(tmp_path, 9, name, value)
    (tmp_path / "list.jsonl").write_text("", "utf-8")
    monkeypatch.setattr(p.rule_faults, "texts", lambda _, documents: {d: {"2-1": "Barn har rett til grunnskoleopplæring.", "": ""} for d in documents})
    return tmp_path


def put(place: Path, number: int = 9, packs: Path | None = Path("packs"), **changed) -> str:
    return p.add(number, {**DRAFT, **changed}, place, place / "list.jsonl", packs, SERVICES)


def test_a_draft_is_marked_and_stands_once(place):
    assert put(place) == "reader-proposal-9 is on the list: proposed"
    line, = p.rule_faults.lines_of(place / "list.jsonl")
    assert (line["review_status"], line["received"], line["issue"]) == ("unreviewed", "2026-12-29", 9) and p.faults_of(line, SERVICES) == []
    with pytest.raises(p.triage.Refused, match="already"):
        put(place)


def test_the_page_is_looked_at_before_the_report_is_used(place):
    with pytest.raises(p.triage.Refused, match="triage"):
        put(place, number=10)


@pytest.mark.parametrize(("changed", "why"), [
    ({"wrong_nb": "Man må sende inn de samme papirene om barnet hver høst."}, "six words"),
    ({"for_whom_nb": "Kontaktperson: Kari Nordmann"}, "person"), ({"next_nb": "Ring 22 33 44 55."}, "person"), ({"next_nb": "Skriv til en@annen.no"}, "person"),
    ({"next_nb": "Les mer på eksempel.no."}, "address"),
    ({"ways": DRAFT["ways"][:1]}, "ways"), ({"services": ["service-type-finnes-ikke"]}, "services"),
    ({"rules": [], "services": []}, "rules"), ({"name_nb": "x" * 91}, "name_nb"), ({"generated_by": None}, "generated_by"),
    ({"sources": [{"says_nb": "Noe", "url": "http://ssb.no/x"}]}, "sources"), ({"rules": [{**DRAFT["rules"][0], "quote": "plikt til å dele"}]}, "do not stand"),
    ({"review_status": "reviewed"}, "not for the draft"), ({"issue": 1}, "not for the draft"), ({"left_out_nb": "Fordi"}, "left_out_nb"),
])
def test_what_is_not_let_in(place, changed, why):
    with pytest.raises(p.triage.Refused, match=why):
        put(place, **changed)
    assert (place / "list.jsonl").read_text("utf-8") == ""


def test_a_section_is_looked_up(place):
    with pytest.raises(p.triage.Refused, match="--packs"):
        put(place, packs=None)


def test_a_proposal_that_is_left_out_says_why_and_nothing_more(place):
    said = {"state": "left_out", "left_out_nb": "Forslaget gjelder én persons sak.", "generated_by": DRAFT["generated_by"]}
    with pytest.raises(p.triage.Refused):
        p.add(9, {**said, "wrong_nb": "Noe"}, place, place / "list.jsonl", None, SERVICES)
    assert p.add(9, said, place, place / "list.jsonl", None, SERVICES).endswith("left_out")


def test_what_waits_is_told_without_its_words():
    def issue(number, *labels, **more):
        return {"number": number, "title": REPORT, "body": REPORT, "created_at": "2026-12-29T10:00:00Z", "labels": [{"name": n} for n in labels], **more}

    asked = []

    def ask(path):
        asked.append(path)
        return [issue(n, "feedback", "feedback:forslag") for n in (15, 14, 13, 12, 11)] + [issue(16, "feedback", "feedback:feil"), issue(17, "feedback:forslag"), issue(18, "feedback", "feedback:forslag", pull_request={})]

    said = p.waiting([{"issue": 11}], ask)
    assert said == {"waiting": 4, "take_today": [{"number": n, "received": "2026-12-29"} for n in (12, 13, 14)]}
    assert len(asked) == 1 and "papirene" not in json.dumps(said)


def test_the_list_in_the_repository_is_as_it_should_be():
    services = p.service_ids()
    assert len(services) > 50
    lines = p.rule_faults.lines_of(p.LIST)
    assert {line.get("id"): f for line in lines if (f := p.faults_of(line, services))} == {} and len({line["issue"] for line in lines}) == len(lines)
