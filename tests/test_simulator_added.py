"""What a map game lays on top of SIM Norge's model (issue #1181): the measures and events it adds, the bill for the work done by AI, and what spending does to the krone.

The pages that are on the portal today send none of it, and must get the same figures as before."""

from __future__ import annotations

import json
import os
import subprocess

import pytest
from ogl_publish.export import export
from ogl_publish.store import load

from test_simulator import NODE, ROOT, SOURCE, built


@pytest.fixture(scope="module")
def told(tmp_path_factory) -> dict:
    if NODE is None and not os.environ.get("CI"):
        pytest.skip("node is needed to run the model")
    folder = tmp_path_factory.mktemp("added")
    export(load(built(folder).write(folder / "builds"), folder / "served"), folder / "dist", ROOT / "site" / "portal")
    done = subprocess.run([NODE, str(ROOT / "tests" / "sim_added_run.js"), str(folder / "dist" / "data" / "simulator.json"), str(SOURCE)], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def test_a_game_that_adds_nothing_gets_the_figures_the_portal_has(told):
    assert told["same"] and all(told["before"].values())      # and nothing is felt before the year it comes


@pytest.mark.parametrize("key, figure, change", [("sell", "sell", 10), ("buy", "buy", -10), ("grown", "food", 3), ("power", "bal", -5)])
def test_what_is_added_comes_out_in_its_own_figure(told, key, figure, change):
    assert told["with"][key][figure] - told["plain"][figure] == pytest.approx(change, abs=0.01)


def test_measures_pull_the_way_their_names_say(told):
    plain, more = told["plain"], told["with"]
    assert more["cost"]["deficit"] - plain["deficit"] == pytest.approx(10, abs=0.01) and more["cost"]["fund"] < plain["fund"]
    assert more["add"]["gdp"] > plain["gdp"] > more["people"]["gdp"]      # hands taken from other work make less elsewhere
    assert more["caught"]["cutEm"] > plain["cutEm"] and told["clean"]["cutEm"] > plain["cutEm"]
    assert more["ease"]["careFte"] == pytest.approx(plain["careFte"] * 0.9) and more["leap"]["careFte"] < more["ease"]["careFte"]


def test_work_done_by_ai_takes_power_at_home_or_is_a_bill_from_abroad(told):
    none, half, home = told["no_link"], told["link"], told["all_home"]
    assert none["aiPower"] == none["aiBill"] == 0 and half["aiWork"] - none["aiWork"] == pytest.approx(100)
    assert half["aiPower"] == pytest.approx(half["aiWork"] * 0.5 * 0.01) and half["aiBill"] == pytest.approx(half["aiWork"] * 0.5 * 0.05)
    assert home["aiBill"] == 0 and home["aiPower"] == pytest.approx(2 * half["aiPower"]) and home["bal"] < half["bal"] < none["bal"]


def test_a_tax_comes_step_by_step_where_the_game_says_so(told):
    first, third, full = told["tax"]["by_steps"]
    assert told["tax"]["at_once"] < first < 0 and full < third < first


def test_the_states_own_way_of_measuring_the_draw_moves_the_gap_and_not_the_accounts(told):
    assert told["above"] is not False and 0 < told["above"] < 1      # 20 billions of a mainland economy of more than 4,000


def test_spending_more_than_on_todays_course_makes_the_fund_and_the_exports_worth_less(told):
    krone = told["krone"]
    assert krone["calm"] == 0 and krone["spent"] > 0.5 and krone["dear"] > 0 and krone["fewer"] > 0
    assert krone["event"] == pytest.approx(0, abs=0.2)      # money lost in an event is not spent on something new
    assert told["pressing"] == [1, 2, 2, 1]      # one percent more: the first year, the second, and after; and when it stops


def test_the_game_decides_how_much_of_the_luck_is_left(told):
    whole, part, none = told["luck"]
    assert whole > part > none == pytest.approx(0, abs=1e-9)
