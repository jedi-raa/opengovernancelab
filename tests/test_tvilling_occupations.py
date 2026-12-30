"""Public work by occupation on /tvilling/ (issue #1338): from SSB's tables to the pack, to ``data.json``, and the view that shows it."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from ogl_publish.tvilling import check, occupations
from ogl_publish.tvilling.pack import JOB_OF, PARTS, Pack
from tvilling_pack import statistics
from tvilling_pack.web import SourceError

from test_tvilling_data import folder, put

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
# (occupation, sector): (average monthly pay, full-time equivalents); None where SSB withholds
TABLE = {("2422", "6100"): (60000, 100), ("2422", "6500"): (50000, 40), ("4110", "6100"): (40000, 50), ("4110", "6500"): (40000, None), ("1120", "6500"): (90000, 10)}
COST = {"nr24_": 1600.0, "nr25_": 2900.0}  # million kroner


class Ssb:
    """The two tables as ``Web`` gives them. ``without`` is a sector SSB has no labour cost for."""

    def __init__(self, without: str | None = None) -> None:
        self.without = without

    def json(self, address: str, **question: Any) -> Any:
        return {"dimension": {"Yrke": {"category": {"label": {"2422": "Saksbehandlere", "4110": "Kontormedarbeidere", "1120": "Direktører", "0-9": "Alle yrker"}}}}}

    def ssb(self, table: str, **selection: Any) -> dict[tuple[str, ...], Any]:
        years = selection["Tid"]
        if table == "09174":
            return {(nace, "LKostnader", year): None if nace == self.without else COST[nace] for nace in selection["NACE"] for year in years}
        return {(kind, code, sector, "0", "0", "Manedslonn", year): value for (code, sector), both in TABLE.items() for kind, value in zip(("02", "11"), both) for year in years}


def test_the_labour_cost_of_each_sector_is_shared_out_on_its_occupations():
    rows = {code: (name, years) for code, name, years in statistics.occupations(Ssb())}  # type: ignore[arg-type]
    assert set(rows) == {"1120", "2422", "4110"} and list(rows["2422"][1]) == ["2023", "2024", "2025"]
    # the state: 6 000 000 and 2 000 000 of 8 000 000; the kommuner: 2 000 000 and 900 000 of 2 900 000
    assert rows["2422"][1]["2025"] == [3.2, 140, 1.2]
    assert rows["4110"] == ("Kontormedarbeidere", {year: [0.4, 50, 0.4] for year in ("2023", "2024", "2025")}), "a withheld figure is left out, not counted as nought"
    assert sum(years["2025"][0] for _, years in rows.values()) == pytest.approx(sum(COST.values()) / 1000)


def test_a_sector_without_a_labour_cost_stops_the_source():
    with pytest.raises(SourceError, match="no labour cost"):
        statistics.occupations(Ssb(without="nr25_"))  # type: ignore[arg-type]


@pytest.mark.parametrize(("code", "group"), [("2422", "sak"), ("3353", "sak"), ("3355", "folk"), ("2423", "stotte"), ("4110", "stotte"), ("3511", "stotte"), ("1120", "ledelse"),
                                             ("2223", "folk"), ("2612", "fag"), ("0110", "fag"), ("0000", "ukjent"), ("9112", "drift")])
def test_an_occupation_has_one_group_by_its_code(code: str, group: str):
    assert occupations.group(code) == group


def test_every_code_has_a_group():
    assert {occupations.group(f"{code:04d}") for code in range(10000)} == set(occupations.GROUPS)


def test_the_pack_brings_the_rows_and_data_json_gets_them_with_their_groups(tmp_path: Path):
    part = statistics.occupations(Ssb())  # type: ignore[arg-type]
    put(tmp_path, "pack.json", {"parts": {"occupations": part}})
    occ, groups = occupations.rows(Pack(tmp_path).parts["occupations"])
    assert [row[2] for row in occ] == ["ledelse", "sak", "stotte"] and occ[1][:2] == ["2422", "Saksbehandlere"]
    assert groups["stotte"] == ["Kontor, økonomi, personal og IT", True] and set(groups) == {"ledelse", "sak", "stotte"}
    assert JOB_OF["occupations"] == "occupations" and PARTS["occupations"][0] not in [row["what"] for row in Pack(tmp_path).missing()]
    assert occupations.rows([]) == ([], {})
    assert occupations.MARK["review_status"] == "unreviewed" and occupations.MARK["generated_by"]


def test_an_empty_list_that_the_page_is_not_told_of_is_a_fault(tmp_path: Path):
    page = 'fetch("data.json")'
    dist = folder(tmp_path, page, [])
    put(dist / "tvilling", "data.json", {"kom": {"rows": []}, "occ": []})
    assert check.faults(dist, dist) == ["tvilling/data.json has no occupations, and om.json does not say that they are missing"]
    dist = folder(tmp_path, page, [{"file": None, "what": PARTS["occupations"][0]}])
    put(dist / "tvilling", "data.json", {"kom": {"rows": []}, "occ": []})
    assert check.faults(dist, dist) == []


def test_the_view_is_on_only_with_rows_and_has_its_place_in_the_menu():
    page = (SRC / "om.js").read_text("utf-8")
    assert 'surfaces().filter((u) => u.id !== "administrasjon" || u.rows.length)' in page
    added = page[page.index('if (U.some((u) => u.id === "administrasjon"))'):]
    for words in ('NAV.find((n) => n[0] === "Forvaltningen")[1].push("administrasjon")', "PARTI.administrasjon =", "PART.administrasjon ="):
        assert words in added[:300], words
    flater = (SRC / "flater.js").read_text("utf-8")
    assert "if (n < 800 && !A.yearly) {" in (SRC / "pyramide.js").read_text("utf-8"), "three years are not marked with months, on top of each other"
    assert "Kronene per yrke er vårt regnestykke av SSBs tall." in flater, "said under the title, not only among the sources"
    assert 'src: "SSB tabell 11418 og 09174, 2023–2025.' in flater and 'madeBy("data.json occupations"' in flater
