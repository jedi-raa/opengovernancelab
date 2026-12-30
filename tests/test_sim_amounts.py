"""SIM Norge never writes a small amount of kroner as 0, and leaves out a line with no amount (issue #1351, found by QA in gate G9i).

Under half a milliard an amount is said in millions, as #1337 does on #tjenester. The helpers and the lines that use them are taken from the page itself and run in Node.
"""

from __future__ import annotations

import json
import shutil

import pytest

from node_script import run_node
from test_portal_first_visit import SRC

SIM, FLOOR = ((SRC / name).read_text("utf-8") for name in ("sim_view.js", "floor_view.js"))


def _line(text: str, begins: str) -> str:
    start = text.index(begins)
    return text[start:text.index("\n", start)].strip()


def _run(program: str) -> object:
    if not shutil.which("node"):
        pytest.skip("no node")
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


def _sim(values: list[float | None]) -> list[str]:
    return _run(f"{_line(SIM, 'const nf = ')}\n{_line(SIM, 'const kroner = ')}\nconsole.log(JSON.stringify({json.dumps(values)}.map(v => kroner(v === null ? undefined : v))));")


@pytest.mark.parametrize(("amount", "said"), [(0.0004, "0,4 mill. kr i året"), (0.04, "40 mill. kr i året"), (0.1, "100 mill. kr i året"), (0.5, "0,5 mrd. kr i året"), (12.25, "12,3 mrd. kr i året")])
def test_a_yearly_amount_in_sim_norge_is_said_in_millions_under_half_a_milliard(amount: float, said: str):
    assert _sim([amount]) == [said]


def test_nothing_chosen_is_nothing_and_no_amount_says_nothing():
    assert _sim([0, None]) == ["ingenting", ""]


def test_every_choice_in_kroner_a_year_uses_it():
    for key, name in (("own", "Norsk, åpen KI på egne maskiner"), ("auto", "Roboter i industri, landbruk og bygg"), ("protect", "Mer sikring mot flom og skred")):
        assert _line(SIM, f"{key}: [").startswith(f'{key}: ["{name}", kroner, "'), key
    assert 'yearly("mrd. kr")' not in SIM and "mrd. kr i året" not in SIM.replace('" mrd. kr") + " i året"', "")


def _costs(project: dict[str, float]) -> list[str]:
    """The cost lines of a project's card, as the floor page makes them, for a project with these amounts."""
    costs = FLOOR[FLOOR.index("      const costs = ["):]
    costs = costs[:costs.index(".filter(Boolean);") + len(".filter(Boolean);")]
    return _run(f"{_line(FLOOR, 'const nf = ')}\n{_line(FLOOR, 'const money = ')}\n"
                f"const a = {json.dumps({'p.' + k: v for k, v in project.items()})}, v = k => a[k] || 0, of = (p, k) => v(p.id + '.' + k), S = [{{ unit: 1 }}], term = 0, p = {{ id: 'p' }};\n"
                f"{costs.strip()}\nconsole.log(JSON.stringify(costs));")


def test_a_project_on_the_floor_says_small_costs_in_millions_and_leaves_out_what_it_has_not():
    assert _costs({"year": 0.04, "once": 0.3, "wait": 1}) == ["300 mill. kr å sette i gang", "40 mill. kr i året", "virker fullt etter 8 år"]
    assert _costs({"year": 2.46, "wait": 1}) == ["2,5 mrd. kr i året", "virker fullt etter 8 år"], "a missing amount leaves its line out"
    assert _costs({"units": 0.1, "extra": 0, "wait": 1})[0] == "100 boenheter, 100 mill. kr til sammen"


@pytest.mark.parametrize(("amount", "said"), [(0, "0 kr"), (0.0004, "0,4 mill. kr"), (0.3, "300 mill. kr"), (-0.2, "−200 mill. kr"), (0.5, "0,5 mrd. kr"), (31.04, "31 mrd. kr")])
def test_what_the_state_has_left_on_the_floor_is_never_a_rounded_nought(amount: float, said: str):
    assert _run(f"{_line(FLOOR, 'const nf = ')}\n{_line(FLOOR, 'const money = ')}\nconsole.log(JSON.stringify(money({amount})));") == said
    assert "[[money(st.free)," in FLOOR
