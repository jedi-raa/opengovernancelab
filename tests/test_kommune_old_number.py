"""The years SSB keeps under a kommune's old number, through the build to the answer and the plain page (issues #777 and #778).

SSB's figures for Fyresdal (3823 until 2024, then 4032) and Ålesund (split in 2024), as read on 26 December 2026. No network.
"""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

import test_publish
from ogl_publish import plainpages
from ogl_publish.api import Api
from ogl_publish.store import load
from test_publish import get, kommune_costs, make_build


def costs_of(code: str, name: str, how: str, old: tuple[str, str], houses: dict, reserve: dict) -> dict:
    record = kommune_costs(code, name, 200, 150, None, 5)
    record["buildings"] = {y: {"maintenance_per_m2": m, "maintenance_per_m2_without_oslo": country, "owned_m2": area, "maintenance_1000_kr": total, **({"number": n} if n else {})} for y, (m, country, area, total, n) in houses.items()}
    record["key_figures"] = [{"figure": "free_reserve", "years": {y: {"value": v, "country": c, **({"number": n} if n else {})} for y, (v, c, n) in reserve.items()}}]
    record["earlier_numbers"] = [{"code": old[0], "name": old[1], "changed_on": "2024-01-01", "how": how}]
    return record


FYRESDAL = costs_of("4032", "Fyresdal", "new_number", ("3823", "Fyresdal"),
                    {"2023": (32, 111, 12921, 410, "3823"), "2024": (89, 116, 8528, 757, None), "2025": (37, 112, 12976, 486, None)}, {"2023": (9.7, 13.4, "3823"), "2024": (7.9, 11.3, None), "2025": (6.1, 11.7, None)})
ALESUND = costs_of("1508", "Ålesund", "split", ("1507", "Ålesund"),
                   {"2023": (None, 111, None, None, None), "2024": (255, 116, 216104, 55155, None), "2025": (186, 112, 236304, 43845, None)}, {"2023": (None, 13.4, None), "2024": (1.8, 11.3, None), "2025": (1.4, 11.7, None)})


def built(tmp_path: Path, monkeypatch, *more: dict):
    monkeypatch.setattr(test_publish, "KOMMUNE_COSTS", [*test_publish.KOMMUNE_COSTS, *more])
    return make_build(tmp_path)


def test_the_answer_names_the_old_number_and_links_to_the_figure_under_it(tmp_path: Path, monkeypatch):
    build = built(tmp_path, monkeypatch, FYRESDAL, ALESUND)
    assert all(c["passed"] for c in build.checks if c["check"].startswith("kommune:"))
    api = Api(load(build.write(tmp_path / "builds"), tmp_path / "served"))
    fyresdal, alesund, kept = (get(api, f"/v1/kommuner/{code}")["data"] for code in ("4032", "1508", "0301"))
    assert fyresdal["earlier_numbers"] == [{"old_code": "3823", "old_name": "Fyresdal", "changed_on": "2024-01-01", "how": "new_number"}]
    assert [(r["year"], r["value"], r["number_then"]) for r in fyresdal["key_figures"]] == [("2023", 9.7, "3823"), ("2024", 7.9, None), ("2025", 6.1, None)]
    before, after = fyresdal["buildings"][0], fyresdal["buildings"][-1]
    assert before["number_then"] == "3823" and all("=3823&" in url for url in before["exact"].values()) and all("=4032&" in url for url in after["exact"].values())
    assert after["maintenance_1000_kr"] == 486 and "/12905/" in after["exact"]["maintenance_1000_kr"]
    assert alesund["earlier_numbers"][0]["how"] == "split" and alesund["buildings"][0]["owned_m2"] is None
    assert kept["earlier_numbers"] == [] and all(r["number_then"] is None for r in kept["key_figures"])


def test_a_figure_from_a_number_that_was_another_area_stops_the_build(tmp_path: Path, monkeypatch):
    wrong = copy.deepcopy(ALESUND)
    wrong["key_figures"][0]["years"]["2023"] = {"value": 1.8, "country": 13.4, "number": "1507"}
    late = copy.deepcopy(FYRESDAL)
    late["buildings"]["2024"]["number"] = "3823"   # from the year of the change the figure is under the new number
    (failed,) = [c for c in built(tmp_path, monkeypatch, wrong, late).checks if not c["passed"]]
    assert failed["check"].startswith("kommune: a figure from an old number is from before the change") and "1508 2023" in str(failed) and "4032 2024" in str(failed)


@pytest.mark.parametrize(("record", "said", "unsaid"), [
    (FYRESDAL, ["Tallene for 2023 har SSB under kommunens gamle nummer, 3823.", "fra 12 921 kvadratmeter i 2023 til 8 528 i 2024, og fra 8 528 kvadratmeter i 2024 til 12 976 i 2025", "<td>486</td>"], ["ble delt"]),
    (ALESUND, ["da Ålesund (nummer 1507) ble delt. SSBs tall fra før det gjelder hele den gamle kommunen."], ["gamle nummer,", "mer enn 25 prosent"])])
def test_the_plain_page_says_the_same(tmp_path: Path, monkeypatch, record: dict, said: list, unsaid: list):
    api = Api(load(built(tmp_path, monkeypatch, record).write(tmp_path / "builds"), tmp_path / "served"))
    pages = plainpages._Pages.__new__(plainpages._Pages)   # only its links are used, and none is noted as dead
    pages.noted = {}
    text = "".join(plainpages._economy_and_residents(pages, get(api, f"/v1/kommuner/{record['region_code']}")["data"], record["region_name"]))
    several = [{"year": y, "number_then": "3823"} for y in ("2023", "2021", "2022")]
    assert plainpages._number_words({}, several) == "Tallene for 2021, 2022 og 2023 har SSB under kommunens gamle nummer, 3823."
    for words in said:
        assert words in text, words
    for words in (*unsaid, "innsparing", "spart"):
        assert words not in text, words
