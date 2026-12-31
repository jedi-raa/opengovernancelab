"""How many use each public service, by age, what the service costs in all, and where the country's hours of work go (issue #933).

Four kinds of record, and SSB's own figures in each:

- ``service_use``: the users of one service in one of SSB's own age groups, for the last ten years SSB has. A group SSB does not give, but which is the
  difference between two it gives, has the code that was taken away in ``less``.
- ``service_cost``: what the service cost in all. A line with ``adds`` is the sum over the codes of that one variable.
- ``industry_hours``: the hours worked in one industry in every year since 1970.
- ``residents_by_year``: the residents on 1 January of the same years, to divide the hours by.

Nothing is divided here. What one user costs, and which industries belong together, is worked out in the build (``ogl_publish.serviceuse``).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from public_services.http import SourceError

from . import pxweb
from .accounts import SCOPE
from .state_services import LAST_TEN, WHOLE, _asked, _provenance

USE, COST, HOURS, RESIDENTS = "service_use", "service_cost", "industry_hours", "residents_by_year"
LAND = {"Region": ["0"]}
BOTH = {"Kjonn": ["0"]}
HOSPITALS = {**LAND, **BOTH, "Aktor": ["offhel"]}   # public health trusts and private institutions, in SSB's words. Patients seen only by specialists under contract are left out; SSB does not say whether 14022 has the grants to them


def _single(first: int, last: int) -> dict[str, tuple[int, int]]:
    return {f"{age:03}": (age, age) for age in range(first, last + 1)}


# service -> SSB's table, the contents code, the other variables, the variable with the ages, and its codes: from age, to age (None: and older), and the code to take away.
USERS: dict[str, dict[str, Any]] = {
    "kindergarten": {"table": "09169", "contents": "Antall1", "select": LAND, "by": "Alder", "ages": _single(0, 6)},
    "school": {"table": "11980", "contents": "KOSelev0000", "select": {**WHOLE, "KOKeierfh0000": ["K"]}, "by": "KOKtrinn0000", "ages": {f"{year:02}": (year + 5, year + 5) for year in range(1, 11)}},
    "after_school": {"table": "11975", "contents": "KOSsfo69k0000", "select": WHOLE, "by": None, "ages": {"": (6, 9)}},
    "upper_secondary": {"table": "05363", "contents": "Elever", "select": LAND, "by": "Alder", "ages": {"00-15": (0, 15), **_single(16, 24), "025+": (25, None)}},
    "university": {"table": "14217", "contents": "Studenter", "select": BOTH, "by": "Alder",
                   "ages": {"00-18": (0, 18), **_single(19, 29), "30-34": (30, 34), "35-39": (35, 39), "40-44": (40, 44), "45-49": (45, 49), "050+": (50, None)}},
    "child_welfare": {"table": "12275", "contents": "KOSbvbarntiltaka0000", "select": {**WHOLE, "KOKbvfunksjon0000": ["0"]}, "by": "KOKalder0000", "ages": {"F000-017": (0, 17), "F000-024": (18, 24, "F000-017")}},
    "gp_visit": {"table": "10141", "contents": "Konsultasjoner", "select": {**BOTH, "Diagnose2": ["TOT"]}, "by": "Alder",
                 "ages": {"00-05": (0, 5), "06-15": (6, 15), "16-19": (16, 19), "20-29": (20, 29), "30-49": (30, 49), "50-66": (50, 66), "67-79": (67, 79), "80-89": (80, 89), "90+": (90, None)}},
    "hospital": {"table": "14825", "contents": "Pasient", "select": {**HOSPITALS, "InnvandrKat": ["A-G"]}, "by": "Alder",
                 "ages": {"00-17": (0, 17), "18-29": (18, 29), "30-49": (30, 49), "50-66": (50, 66), "67-79": (67, 79), "80-89": (80, 89), "90+": (90, None)}},
    "mental_health": {"table": "14820", "contents": "Pasient", "select": HOSPITALS, "by": "Alder", "ages": {"18-29": (18, 29), "30-49": (30, 49), "50-66": (50, 66), "67+": (67, None)}},
    "home_care": {"table": "12003", "contents": "KOSomsorgantbruk0000", "select": {**WHOLE, "KOKTenesteGrp0000": ["A"]}, "by": "KOKalder0000", "ages": {"F000-066": (0, 66), "F067-079": (67, 79), "F080-120": (80, None)}},
    "nursing_home": {"table": "12003", "contents": "KOSomsorgantbruk0000", "select": {**WHOLE, "KOKTenesteGrp0000": ["B"]}, "by": "KOKalder0000", "ages": {"F000-066": (0, 66), "F067-079": (67, 79), "F080-120": (80, None)}},
}


def _kommune(*functions: str) -> dict[str, Any]:
    return {"table": "12367", "contents": "KOSbelop0000", "select": {**WHOLE, "KOKregnskapsomfa0000": [SCOPE], "KOKfunksjon0000": list(functions), "KOKart0000": ["AGD10"]}, "adds": "KOKfunksjon0000", "kroner": 1000}


def _trusts(area: str) -> dict[str, Any]:
    return {"table": "14022", "contents": "LopendePriser", "select": {"HelseTjenomr": [area], "InntektKostnad": ["K00"]}, "kroner": 1_000_000}


# service -> SSB's table, the contents code, the other variables, the variable whose codes are added, and how many kroner SSB's unit is.
COSTS: dict[str, dict[str, Any]] = {
    "kindergarten": _kommune("201", "211", "221"),
    "school": _kommune("202", "222", "223"),
    "after_school": _kommune("215"),
    "upper_secondary": {"table": "12368", "contents": "KOSbelop0000", "adds": "KOKfunksjon0000", "kroner": 1000,
                        "select": {"KOKfylkesregion0000": ["EAFK"], "KOKregnskapsomfa0000": [SCOPE], "KOKart0000": ["AGD10"],
                                   "KOKfunksjon0000": ["511", "515", "520", "521", "522", "523", "525", "526", "527", "528", "529", "530", "531", "533", "534", "535", "536", "537", "562"]}},
    "university": {"table": "14669", "contents": "Belop", "select": {"Sektor": ["C_OFF"], "Art": ["E"], "Formaal": ["094"]}, "kroner": 1_000_000},
    "child_welfare": _kommune("244", "251", "252"),
    "gp_visit": {"table": "10814", "contents": "BelopLopende", "select": {"MedisinKost": ["HC.1.3.1"]}, "kroner": 1_000_000},
    "hospital": _trusts("SOM"),
    "mental_health": _trusts("VOP"),
    "home_care": _kommune("257", "258"),
    "nursing_home": _kommune("253", "261"),
}
# SSB's industries that together are all of them, and the parts of manufacturing and health care a reader asks for.
INDUSTRIES = ("nr23_6", "pub2X01_02", "pub2X03", "pub2X05", "nr2X06_09", "nr23ind", "pub2X10_12", "pub2X35", "pub2X36_39", "pub2X41_43", "pub2X45_47", "pub2X49B", "pub2X50A", "pub2X49A_52", "pub2X53", "pub2X55_56",
              "pub2X58_63", "pub2X64_66", "pub2X68A", "pub2X68B", "pub2X69_75", "pub2X77_82", "pub2X84", "pub2X85", "pub2X86_88", "pub2X90_97")


HOURS_SELECT = {"NACE": list(INDUSTRIES), "ContentsCode": ["Timeverk"], "Tid": "from(1970)"}
RESIDENTS_SELECT = {"ContentsCode": ["Personer"], "Tid": "from(1970)"}


def _selection(line: Mapping[str, Any]) -> dict[str, Any]:
    """Of a line of ``USERS`` or of ``COSTS``."""
    return {**line["select"], **({line["by"]: list(line["ages"])} if line.get("by") else {}), "ContentsCode": [line["contents"]], "Tid": LAST_TEN}


def questions() -> list[tuple[str, dict[str, Any]]]:
    return [*((line["table"], _selection(line)) for line in (*USERS.values(), *COSTS.values())), ("09174", HOURS_SELECT), ("05803", RESIDENTS_SELECT)]


def _years(name: str, line: Mapping[str, Any], dataset: Mapping[str, Any], split_by: str | None) -> dict[str, dict[str, float | None]]:
    """SSB's cells as code -> year -> figure. An answer split by a variable nobody asked for would be read as a figure it is not, so it stops the run."""
    split = [v for v, size in zip(dataset["id"], dataset["size"]) if v != "Tid" and size > 1]
    if split and split != [split_by]:
        raise SourceError(f"SSB table {line['table']}: {name} came back split by {', '.join(split)}")
    found: dict[str, dict[str, float | None]] = {}
    for codes, value in pxweb.cells(dataset):
        cell = dict(zip(dataset["id"], codes))
        found.setdefault(cell[split_by] if split_by else "", {})[cell["Tid"]] = value
    return found


def users(retrieved_at: str, get=pxweb.ask, lines: Mapping[str, Mapping[str, Any]] = USERS) -> list[dict[str, Any]]:
    records = []
    for name, line in lines.items():
        by = line["by"]
        url, dataset = _asked(get, line["table"], _selection(line))
        found = _years(name, line, dataset, by)
        for code, (first, last, *less) in line["ages"].items():
            years = dict(found[code])
            if less:
                years = {year: None if value is None or found[less[0]][year] is None else value - found[less[0]][year] for year, value in years.items()}
            records.append({"type": USE, "id": f"ssb:service-use:{name}:{first}-{'' if last is None else last}", "line": name, "table": line["table"], "contents_code": line["contents"], "age_from": first, "age_to": last,
                            "cell": {**line["select"], **({by: [code]} if by else {})}, "less": less[0] if less else None, "years": dict(sorted(years.items())), "provenance": _provenance(url, dataset, retrieved_at)})
    return records


def costs(retrieved_at: str, get=pxweb.ask, lines: Mapping[str, Mapping[str, Any]] = COSTS) -> list[dict[str, Any]]:
    """What each service cost in all, in kroner. A sum that lacks a part is no figure."""
    records = []
    for name, line in lines.items():
        adds = line.get("adds")
        url, dataset = _asked(get, line["table"], _selection(line))
        parts = list(_years(name, line, dataset, adds).values())
        years = {year: None if any(p[year] is None for p in parts) else round(sum(p[year] for p in parts) * line["kroner"]) for year in sorted(parts[0])}
        records.append({"type": COST, "id": f"ssb:service-cost:{name}", "line": name, "table": line["table"], "contents_code": line["contents"], "added_over": adds, "cell": dict(line["select"]), "years": years,
                        "provenance": _provenance(url, dataset, retrieved_at)})
    return records


def hours(retrieved_at: str, get=pxweb.ask) -> list[dict[str, Any]]:
    """Million hours worked in each industry, by employees and the self-employed, since 1970."""
    line = {"table": "09174"}
    url, dataset = _asked(get, "09174", HOURS_SELECT)
    names = pxweb.labels(dataset, "NACE")
    return [{"type": HOURS, "id": f"ssb:industry-hours:{code}", "line": code, "table": "09174", "contents_code": "Timeverk", "industry": names.get(code, code).lstrip("¬ "), "years": dict(sorted(years.items())),
             "provenance": _provenance(url, dataset, retrieved_at)} for code, years in _years("hours", line, dataset, "NACE").items()]


def residents(retrieved_at: str, get=pxweb.ask) -> list[dict[str, Any]]:
    url, dataset = _asked(get, "05803", RESIDENTS_SELECT)
    years = _years("residents", {"table": "05803"}, dataset, None)[""]
    return [{"type": RESIDENTS, "id": "ssb:residents-by-year", "line": "residents", "table": "05803", "contents_code": "Personer", "years": dict(sorted(years.items())), "provenance": _provenance(url, dataset, retrieved_at)}]


def read(retrieved_at: str, get=pxweb.ask) -> list[dict[str, Any]]:
    return [*users(retrieved_at, get), *costs(retrieved_at, get), *hours(retrieved_at, get), *residents(retrieved_at, get)]
