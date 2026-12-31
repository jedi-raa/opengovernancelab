"""SIM Norge: a thousand people in the services they use (issue #933). The arithmetic of the picture, run in the page's own code."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")


def run(code: str, given: object) -> object:
    script = (SRC / "sim_people.js").read_text("utf-8") + f"\nconst given = {json.dumps(given)};\nconsole.log(JSON.stringify(({code})(given)));"
    done = run_node(script, timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def service(ident: str, one: int, *ages: tuple[int, int | None, int]) -> dict:
    return {"service": ident, "title": ident, "kroner_for_one": one, "ages": [{"age_from": a, "age_to": b, "users": n} for a, b, n in ages]}


SERVICES = [service("kindergarten", 200, (1, 5, 250)), service("school", 100, (6, 15, 1000)), service("nursing_home", 1000, (0, 66, 67), (67, 79, 130), (80, None, 260)), service("home_care", 500, (0, 66, 134), (80, None, 520))]
SAME = [100] * 106   # a hundred of each age
YEAR = """g => { const P = simPeople, rate = P.rates(g.services, g.start); return P.year(g.services, rate, { y: 2050, ages: g.ages, pop: g.ages.reduce((a, b) => a + b), wa: g.ages.slice(20, 67).reduce((a, b) => a + b), tech: g.tech }); }"""


def year(ages: list[int] = SAME, tech: float = 1) -> dict:
    return run(YEAR, {"services": SERVICES, "start": SAME, "ages": ages, "tech": tech})


def test_the_first_year_has_the_users_and_the_sums_of_the_source():
    now = year()
    assert [round(r["users"]) for r in now["rows"]] == [250, 1000, 457, 654]
    assert round(now["kroner"]) == 250 * 200 + 1000 * 100 + 457 * 1000 + 654 * 500 and now["less"] == 0


def test_every_person_stands_in_one_room_and_nobody_is_lost():
    now = year()
    rooms = run("g => simPeople.ROOMS.map(r => r[0])", None)
    for layer, people in enumerate(now["layers"]):
        assert sum(n for n, k in zip(now["rooms"], rooms) if k == layer) == pytest.approx(people)
    # SSB counts everyone under 67 who gets care as one group: they stand together with those of working age.
    care = run("g => simPeople.ROOMS.findIndex(r => r[1] === 'Omsorg under 67 år')", None)
    assert now["rooms"][care] == pytest.approx(67 + 134)


def test_twice_as_many_of_the_oldest_use_twice_as_much_and_the_others_as_before():
    older = year([100] * 80 + [200] * 26)
    assert [round(r["users"]) for r in older["rows"]] == [250, 1000, 457 + 260, 654 + 520]


def test_less_work_in_the_model_is_never_taken_off_the_cost_or_called_a_saving():
    """QA on PR 949: the model's share of work lowered the whole cost of a user, buildings too, and the page called it a saving (AGENTS.md, rule 5)."""
    now, less = year(), year(tech=0.9)
    assert [r["one"] for r in less["rows"]] == [s["kroner_for_one"] for s in SERVICES] and less["kroner"] == now["kroner"] and less["less"] == pytest.approx(0.1)
    said = (SRC / "sim_people.js").read_text("utf-8")
    assert "prosent mindre arbeid for hver bruker i helse og omsorg" in said and "Det er ikke trukket fra i kronene." in said and "spar" not in said.lower()


@pytest.mark.parametrize("rooms", [[333.4, 333.3, 333.3], [0, 999.6, 0.4], [10.5, 20.5, 969]])
def test_the_thousand_figures_add_up(rooms):
    shared = run("g => simPeople.figures(g, 1)", rooms)
    assert sum(shared) == 1000 and all(abs(a - b) <= 1 for a, b in zip(shared, rooms))


def test_the_page_says_what_is_measured_what_is_worked_out_and_what_is_assumed():
    said = (SRC / "sim_people.js").read_text("utf-8")
    assert "sourced(), \" Hvem som bruker tjenestene" in said and "worked(), \" Hvor mange det er i hver alder" in said
    for words in ("hver alder bruker tjenestene like mye som i dag", "alle på 80 år og eldre teller likt", "uten prisstigning", "Det er antakelser, ikke målinger."):
        assert words in said
