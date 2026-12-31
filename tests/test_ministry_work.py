"""Work a ministry could ease with automation and AI: what could be freed is worked out from a source's figure and a stated share, and shown only with both. No network."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from ogl_publish import factwords, plainpages
from ogl_publish.api import Api
from ogl_publish.build import Input, sha256_of
from ogl_publish.export import export
from ogl_publish.issuefacts import Facts, row_faults
from ogl_publish.kommunebrief import marking_faults
from ogl_publish.ministry import MINISTRIES
from ogl_publish.ministrywork import KIND, TABLE, about, faults_of, rows_of
from ogl_publish.steps import ministrywork as step, modeltext
from ogl_publish.steps.ministryissue import FACTS, FACTS_FILE
from ogl_publish.store import load

from test_ministry import DRAFTS, HOD, ROOT, built, failed
from test_ministry_issues import MADE, SAID, answer, at, lines_of, words, words_read
from test_plain_pages import ki_lines_without_a_source
from test_publish import AI_DRAFT, REASONS
from test_rundskriv_comments_portal import needs_node, render, text

CELL = {**SAID, "table": "13885", "data_url": "https://data.ssb.no/api/pxwebapi/v2/tables/13885/data?lang=no&valueCodes%5BStatligEnhet%5D=10.00&valueCodes%5BContentsCode%5D=AvtAarsverk&valueCodes%5BTid%5D=2025&outputFormat=csv"}
ROWS = [{"id": "arbeid", "what": "Saksbehandling i etaten", "value": 1200, "unit": "årsverk", **CELL, "cells": [{"code": "242", "name": "Rådgivere", "value": 900}, {"code": "261", "name": "Jurister", "value": 300}]},
        at({"id": "regnet", "what": "SSBs tall for saksbehandlere", "value": 30.8, "unit": "prosent", **SAID}, "Saksbehandlere har et potensial på 30,8 prosent."),
        {"id": "loenn", "what": "Lønn", "value": 5000, "unit": "millioner kroner", **CELL}, {"id": "folk", "what": "Årsverk", "value": 5, "unit": "tusen årsverk", **CELL},
        {"id": "pris", "what": "Ett årsverk", "reckon": {"op": "per", "of": ["loenn", "folk"]}, "unit": "kroner per årsverk", "note": None}]
HELD = Facts(ROWS, words())
ASSUMED = {"shares": {"low": 5, "mid": 10, "high": 20}, "basis": "Ingen har målt det.", "facts": ["regnet", "loenn", "folk", "pris"], "cost": "pris"}
WORK = {"id": "vedtak", "agency": "Prøveetaten", "title": "Lettere saksbehandling", "what": "La et program hente opplysningene.", "gives": "Køen blir kortere.", "human": "Et menneske avgjør saken.", "against": "Mange saker krever skjønn.",
        "facts": ["arbeid"], "parts": [{"size": "arbeid", "share": "regnet"}], "lacks": None}
UNCOUNTED = {**WORK, "id": "uten", "title": "Uten tall", "parts": [], "lacks": "Ingen har telt arbeidet."}


def draft(*work: dict, **changed) -> dict:
    return {"id": f"{KIND}-{HOD}", "kind": KIND, "ministry": HOD, "written_on": "2026-12-27", "generated_by": MADE, "review_status": "unreviewed", "assumed": ASSUMED, "work": list(work), **changed}


def test_what_could_be_freed_is_the_sources_figure_times_each_share():
    (row,), refused = rows_of([draft(WORK)], HELD)
    (freed,) = row["frees"]
    assert refused == [] and (freed["assumed"]["mid"]["fte"], freed["assumed"]["mid"]["worth"]) == (120, 120 * 10**6) and [freed["assumed"][k]["fte"] for k in ("low", "high")] == [60, 240] and freed["calculated"]["fte"] == pytest.approx(369.6)
    assert freed["today"] == "1 200 årsverk" and freed["assumed"]["mid"]["figure"] == "120 årsverk" and freed["calculated"]["figure"] == "370 årsverk" and "worth" not in freed["calculated"] and about(1.76) == "1,8"
    assert row["facts"][0]["note"] == "Vi har lagt sammen Rådgivere (900), Jurister (300)." and row["assumed"]["facts"][-1]["figure"] == "1 000 000 kroner per årsverk"


@pytest.mark.parametrize("changed, reason", [
    ({"parts": []}, "says_not_why_there_is_no_figure"), ({"parts": [{"size": "folk", "share": "regnet"}]}, "not_shown_with_its_source: folk"), ({"parts": [{"size": "arbeid", "share": "arbeid"}]}, "not_shown_with_its_source: arbeid"),
    ({"facts": ["pris", "loenn", "folk"], "parts": [{"size": "pris", "share": "regnet"}]}, "not_work_and_a_share: pris"),
    ({"facts": ["ukjent"], "parts": []}, "unknown_fact: ukjent"), ({"what": "Kutt 300 stillinger."}, "digits_in_text: Kutt 300 stillinger."), ({"human": ""}, "lacks_human"), ({"against": ""}, "lacks_against")])
def test_work_is_left_out_when_it_could_mislead(changed: dict, reason: str):
    assert reason in faults_of({**WORK, **changed}, ASSUMED, HELD)


@pytest.mark.parametrize("changed, reason", [({"shares": {"low": 0, "mid": 3, "high": 6}}, "assumed_share_out_of_range"), ({"shares": {"low": 1, "mid": 3, "high": 60}}, "assumed_share_out_of_range"), ({"shares": {"low": 3, "mid": 1, "high": 6}}, "assumed_share_out_of_range"), ({"basis": ""}, "assumption_without_a_reason_in_words"),
                                             ({"cost": "arbeid"}, "cost_not_shown_with_its_source"), ({"cost": "loenn"}, "cost_is_not_per_year_of_work"), ({"facts": ["pris"]}, "sum_without_what_it_rests_on: pris")])
def test_an_assumption_that_does_not_hold_takes_the_whole_ministry_out(changed: dict, reason: str):
    rows, refused = rows_of([draft(WORK, assumed={**ASSUMED, **changed})], HELD)
    assert rows == [] and reason in refused[0]["reasons"]


def test_a_sum_of_cells_that_does_not_add_up_is_a_fault():
    assert row_faults(ROWS[0]) == [] and row_faults({**ROWS[0], "value": 1300}) == ["cells_do_not_add_up"]


def with_work(folder: Path, line: dict, facts: list[dict] = ROWS):
    build = built(folder)
    for name, rows in ((FACTS, facts), (modeltext.INPUT, [AI_DRAFT, *REASONS, line]), (factwords.INPUT, words_read())):
        path = folder / f"{name}.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), "utf-8")
        build.inputs[:] = [i for i in build.inputs if i.name != name] + [Input(name=name, path=str(path), source="prøve", licence="NLOD", licence_verified=False, attribution="Prøve")]
        build.input_sha256[name] = sha256_of(path)
    step.run(build, {})
    return build


@pytest.fixture(scope="module")
def served(tmp_path_factory) -> tuple[Path, Api]:
    folder = tmp_path_factory.mktemp("served-work")
    build = with_work(folder, draft(WORK, UNCOUNTED))
    assert failed(build) == [] and build.notes[TABLE]["shown"] == 2 and build.notes[TABLE]["with_a_figure"] == 1
    database = load(build.write(folder / "builds"), folder / "served")
    export(database, folder / "dist", ROOT / "site" / "portal")
    return folder / "dist", Api(database)


NEW = {"id": "ny", "what": "Noe nytt", "value": 5, "unit": "prosent", **SAID}


@pytest.mark.parametrize("row, fault", [(NEW, "fact_without_proof"), ({**NEW, "quote": "Det gjelder 5 prosent."}, "words_typed_in"), ({**NEW, "no_proof": "glemt"}, "reason_not_known"),
                                        ({"id": "lukket", "what": "Noe lukket", "no_proof": "refused", **SAID}, "lacks_retold"), ({**NEW, "quote": "Det gjelder 5 prosent.", "typed_in": "not_asked"}, "typed_in_without_need")])
def test_a_row_without_proof_or_a_stated_reason_stops_the_build(tmp_path: Path, row: dict, fault: str):
    """Issue #1121: the work that could be eased is held to the same hard check as a ministry's issues, also for a row no work uses yet."""
    assert fault in row_faults(row)
    assert "ministry work: every figure or quote has its source and address, and says where its words stand or why not" in failed(with_work(tmp_path, draft(WORK), [*ROWS, row]))


def test_the_words_are_those_the_build_found_in_the_source(served):
    (row,), _ = rows_of([draft(WORK)], HELD)
    said = next(f for f in row["assumed"]["facts"] if f["id"] == "regnet")
    assert (said["proof"], said["passages"], said["read_on"]) == ("words", ["Saksbehandlere har et potensial på 30,8 prosent."], "2026-12-28") and "quote" not in said
    (unread,), _ = rows_of([draft(WORK)], Facts(ROWS))   # no file of words was given to the build
    assert next(f for f in unread["assumed"]["facts"] if f["id"] == "regnet")["no_proof"] == factwords.NOT_READ


def test_a_line_without_its_mark_stops_the_build(tmp_path: Path):
    assert "ministry work: every line names its model and version, its day and review_status unreviewed" in failed(with_work(tmp_path, draft(WORK, review_status="reviewed")))


def test_the_plain_page_keeps_the_figure_the_assumption_and_the_range_apart(served):
    body = answer(served[1], HOD)
    assert [r["work"] for r in body["data"]["work"]] == ["vedtak", "uten"] and any("no saving in a budget" in c for c in body["caveats"])
    assert json.loads(next((served[0] / "data" / "ministry").glob("helse*")).read_text("utf-8"))["work"] == body["data"]["work"]
    page = (served[0] / "les" / plainpages.ministry_file(HOD)).read_text("utf-8")
    own = page[page.index('<h2 id="enklere">'):page.index('<h2 id="riksrevisjonen">')]
    assert "[Ikke validert]" in own and "Vi har lagt sammen Rådgivere (900), Jurister (300)." in own and "Antakelsen er 10 prosent av tiden, med et spenn fra 5 til 20 prosent." in own and "Regnet med SSBs andel, ikke målt. SSB har beregnet andelen, og vi har regnet ut årsverkene." in own and "[Vårt regnestykke] Saksbehandling i etaten: rundt 370 årsverk. 30,8 prosent er SSBs tall for saksbehandlere. Vi har brukt andelen på alle i denne gruppen." in own and "SSBs beregning" not in own and "[Analyse fra KI] [Vårt regnestykke]" not in own and "Det kan også bli null" in own
    assert own.count("lønnet med rundt") == 3 and "Ingen har telt hvor mye av arbeidet dette er." in own and "Dette vet vi ikke: Ingen har telt arbeidet." in own and ki_lines_without_a_source(own) == []


@needs_node
def test_the_box_says_what_is_measured_what_is_assumed_and_what_follows(served):
    data = answer(served[1], HOD)["data"]
    box = render("ministryWork.draw", {"__args": [HOD, data]})
    words = text(box)
    assert box["attrs"]["id"] == "d-enklere"   # the place in the page is the whole box, so that the AI mark is in view
    assert "Ikke validert" in words and "Saksbehandling i etaten: rundt 120 årsverk hvis 10\u00a0% av tiden blir fri" in words and "Fakta om arbeidet i dag" in words and "Regnet med SSBs andel, ikke målt" in words and "Vårt regnestykke Saksbehandling i etaten: rundt 370 årsverk. 30,8\u00a0% er SSBs tall for saksbehandlere. Vi har brukt andelen på alle i denne gruppen." in words and "Høyt, 20\u00a0%: rundt 240 årsverk, lønnet med rundt 240 millioner kroner i året." in words
    assert "Frigjort tid er ikke det samme som lavere utgifter" in words and "Andelen bygger på en språkmodells vurdering" in words and "Tallene kan ikke legges sammen" in words and "ingen har telt hvor mye av arbeidet dette er" in words
    unmarked = copy.deepcopy(data)
    for r in unmarked["work"]:
        r["generated_by"] = None
    assert all(render("ministryWork.draw", {"__args": [HOD, m]}) is None for m in (unmarked, {**data, "work": None}))


def test_the_work_in_the_repository_is_marked_and_holds():
    facts = Facts(lines_of(FACTS_FILE))
    drafts = [d for d in lines_of(DRAFTS) if d["kind"] == KIND]
    rows, refused = rows_of(drafts, facts)
    assert sorted(d["ministry"] for d in drafts) == sorted(MINISTRIES) and refused == [] and all(marking_faults(d) == [] for d in drafts)
    assert {r["ministry"] for r in rows if r["frees"]} == set(MINISTRIES) and all(len({w["id"] for w in d["work"]}) == len(d["work"]) for d in drafts)
