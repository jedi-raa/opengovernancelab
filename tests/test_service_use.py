"""Who uses each public service, by age, what one costs, and the hours worked (issue #933). The fixture is SSB's own figures, read on 27 December 2026."""

from __future__ import annotations

import json
import shutil
from copy import deepcopy
from pathlib import Path

import pytest
from ogl_publish import serviceuse
from ogl_publish.api import Api
from ogl_publish.build import Input, sha256_of
from ogl_publish.export import export
from ogl_publish.steps import ministries
from ogl_publish.steps import serviceuse as step
from ogl_publish.store import load

from test_bill_remarks import failed
from test_portal_reader import run_reader
from test_publish import get, make_build

ROOT = Path(__file__).resolve().parents[1]
WHERE = {"provenance": {"source_url": "https://data.ssb.no/api/pxwebapi/v2/tables"}}
RECORDS = [{**r, **WHERE} for r in json.loads((ROOT / "tests" / "fixtures" / "service_use.json").read_text("utf-8"))]


def built(folder: Path, records: list[dict]):
    build = make_build(folder)
    path = folder / "state.jsonl"
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in records), "utf-8")
    build.inputs.append(Input(name=ministries.SSB, path=str(path), source="prøve", licence="NLOD", licence_verified=False, attribution="Prøve"))
    build.input_sha256[ministries.SSB] = sha256_of(path)
    step.run(build, {})
    return build


@pytest.fixture(scope="module")
def served(tmp_path_factory) -> tuple[Path, Api]:
    folder = tmp_path_factory.mktemp("service-use")
    build = built(folder, RECORDS)
    assert failed(build) == [] and build.notes["service_use"]["made"], (failed(build), build.notes["service_use"])
    database = load(build.write(folder / "builds"), folder / "served")
    export(database, folder / "dist", ROOT / "site" / "portal")
    return folder / "dist", Api(database)


@pytest.fixture(scope="module")
def data(served) -> dict:
    return json.loads((served[0] / "data" / "service_use.json").read_text("utf-8"))


def test_the_route_and_the_file_say_the_same_and_the_answer_says_what_is_ssbs_and_what_is_ours(served, data):
    body = get(served[1], "/v1/service-use")
    assert body["data"] == data and "SSB's" in body["statements"]["meaning"] and any("average" in c for c in body["caveats"])


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the reader")
def test_the_static_reader_answers_the_same_route(served, data):
    answers, outside = run_reader(served[0], [("/service-use", {})])
    assert outside == [] and answers[0]["body"]["data"] == data and any("gjennomsnitt" in c for c in answers[0]["body"]["caveats_nb"])


def test_the_services_stand_in_the_order_a_life_meets_them_with_ssbs_users_and_the_cost_of_one(data):
    services = {s["service"]: s for s in data["services"]}
    assert list(services) == list(serviceuse.SERVICES)
    home = services["nursing_home"]
    assert home["users"] == 43338 and [(a["age_from"], a["age_to"], a["users"]) for a in home["ages"]] == [(0, 66, 6060), (67, 79, 10239), (80, None, 27039)]
    assert home["kroner"] == 74_554_997_000 and home["kroner_for_one"] == round(74_554_997_000 / 43338) == 1_720_315
    assert [a["reckoned"] for a in services["child_welfare"]["ages"]] == [False, True] and services["child_welfare"]["users"] == 42906
    assert all(s["links"][0]["url"].startswith("https://www.ssb.no/statbank/table/") for s in services.values())


def test_a_cost_older_than_the_users_is_divided_by_the_users_of_its_own_year(data):
    visit = next(s for s in data["services"] if s["service"] == "gp_visit")
    assert (visit["use_year"], visit["cost_year"]) == (2025, 2023) and visit["users"] != visit["users_that_year"]
    assert visit["kroner_for_one"] == round(visit["kroner"] / visit["users_that_year"])


def test_the_groups_of_work_are_all_the_work_and_show_the_hours_move_from_food_to_care(data):
    total = next(r["years"] for r in RECORDS if r["type"] == "industry_hours" and r["line"] == serviceuse.TOTAL)
    groups = {g["id"]: g for g in data["hours"]["groups"]}
    for year in ("1970", "1990", "2025"):
        assert sum(g["million_hours"][year] for g in groups.values()) == pytest.approx(total[year], abs=.3)
    week = lambda group, year: round(groups[group]["hours_a_week"][year], 1)   # noqa: E731
    assert (week("food", "1970"), week("food", "2025"), week("care", "1970"), week("care", "2025")) == (2.8, .7, .9, 2.8)


@pytest.mark.parametrize("gone", ["users", "cost", "hours", "residents"])
def test_a_figure_ssb_lacks_leaves_the_tables_out_and_the_build_stands(tmp_path: Path, gone: str):
    records = deepcopy(RECORDS)
    for r in records:
        if (gone, r["type"], r["line"]) in {("users", "service_use", "hospital"), ("cost", "service_cost", "school"), ("hours", "industry_hours", "pub2X85"), ("residents", "residents_by_year", "residents")}:
            r["years"] = dict.fromkeys(r["years"])
    build = built(tmp_path, records)
    assert not build.notes["service_use"]["made"] and build.notes["service_use"]["missing"] and failed(build) == [] and not set(step.TYPES[:2]) & set(build.tables)


def test_a_file_from_before_these_figures_says_nothing(tmp_path: Path):
    build = built(tmp_path, [{"type": "country_figure", "line": "korn", "years": {}}])
    assert "service_use" not in build.notes and serviceuse.USERS not in build.tables


def test_age_groups_that_overlap_are_a_fault(tmp_path: Path):
    records = deepcopy(RECORDS)
    next(r for r in records if r["type"] == "service_use" and r["line"] == "nursing_home" and r["age_from"] == 0)["age_to"] = 70
    assert any("never overlap" in str(f) for f in failed(built(tmp_path, records)))


def test_the_notes_say_what_a_cost_leaves_out(data):
    """QA on #936: for private kindergartens the kommune's accounts hold the grant and never what the parents pay."""
    notes = {s["service"]: f"{s['what']} {s['note']}" for s in data["services"]}
    assert "For private barnehager er bare kommunens tilskudd med, ikke det foreldrene betaler." in notes["kindergarten"] and "Det foreldrene betaler i kommunale barnehager, er med." in notes["kindergarten"]
    assert "offentlig sykehus" not in notes["hospital"] and all("privat institusjon" in notes[n] and "SSB sier ikke om tilskudd til avtalespesialister er med" in notes[n] for n in ("hospital", "mental_health"))
    assert "Kostnaden er kommunenes." in notes["child_welfare"] and "Det staten selv bruker på barnevern, er ikke med." in notes["child_welfare"]
    assert {g["id"]: g["what"] for g in data["hours"]["groups"]}["food"].endswith("mat, drikke og tobakk")
