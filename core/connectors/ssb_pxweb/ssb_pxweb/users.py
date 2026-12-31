"""Users of municipal services, as SSB's KOSTRA tables count them, for the latest year (issue #43).

The connector fetches the cells named in ``TABLES`` and writes them down
unchanged, one record per kommune and cell. A cell SSB gives no figure for
keeps SSB's mark in ``status`` and has no value.
"""

from __future__ import annotations

from itertools import product
from typing import Any, Mapping, Sequence

from public_services.http import get_json

from . import klass, pxweb
from .population import LICENCE

RECORD_TYPE = "table_observation"
REGION = "KOKkommuneregion0000"
NATIONAL = "EAK"  # "Landet" in the KOSTRA tables
LATEST = "top(1)"

# table -> contents codes and the value codes of every other variable. A table may say which years (``tid``; the latest
# when not given) and that each record also carries SSB's figure for the whole country (``country_beside``: True, or the code
# of another of SSB's regions to set beside it).
TABLES: dict[str, dict[str, Any]] = {
    "14522": {"contents": ["KOSbhgbarn0000"],
              "select": {"KOKalder0000": ["F001-005"], "KOKeierforhold0000": ["0"], "KOKoppholdstid0000": ["0000"]}},
    "11980": {"contents": ["KOSelev0000"], "select": {"KOKeierfh0000": ["KP", "K"], "KOKtrinn0000": ["0"]}},
    "12275": {"contents": ["KOSbvbarntiltaka0000", "KOSbvbarntiltak30001"],
              "select": {"KOKalder0000": ["F000-017"], "KOKbvfunksjon0000": ["0"]}},
    "12003": {"contents": ["KOSomsorgantbruk0000"],
              "select": {"KOKalder0000": ["F000-120", "F000-066", "F067-079", "F080-120"], "KOKTenesteGrp0000": ["A", "B", "C"]}},
}


def cell_key(dimensions: Mapping[str, str]) -> str:
    """``variable=code`` pairs in variable-name order, joined by ``;``."""
    return ";".join(f"{name}={code}" for name, code in sorted(dimensions.items()))


def observation_id(table: str, contents: str, dimensions: Mapping[str, str], region: str) -> str:
    return f"ssb:table:{table}:{contents}:{cell_key(dimensions)}:{region}"


def _selection(spec: Mapping[str, Any]) -> dict[str, Any]:
    return {REGION: "*", **spec["select"], "ContentsCode": spec["contents"], "Tid": spec.get("tid", LATEST)}


def questions(tables: Mapping[str, Mapping[str, Any]] = TABLES) -> list[tuple[str, dict[str, Any]]]:
    return [(table, _selection(spec)) for table, spec in tables.items()]


def build(
    kommuner: Sequence[Mapping[str, str]],
    tables: Mapping[str, Mapping[str, Any]] = TABLES,
    get=get_json,
    retrieved_at: str | None = None,
    earlier: Mapping[str, Sequence[Mapping[str, str]]] | None = None,
) -> tuple[list[dict], dict]:
    """Fetch every table and return (records, facts about the run).

    ``earlier`` is ``klass.earlier_numbers``. In a table of several years SSB keeps the years before a change under the old number.
    Where the kommune only changed its number, those years are read there, and ``read_under`` on the record says which and from what number.
    """
    wanted = {k["code"]: k for k in kommuner}
    earlier = {code: list(changes) for code, changes in (earlier or {}).items() if code in wanted}
    old = {c["code"] for changes in earlier.values() for c in changes if c["how"] == klass.NEW_NUMBER} - set(wanted)
    records: list[dict] = []
    facts: dict[str, Any] = {"kommuner": len(kommuner), "tables": {}}
    for table, spec in tables.items():
        dataset = pxweb.fetch(table, _selection(spec), get)
        order = dataset["id"]
        years = pxweb.codes(dataset, "Tid")
        marks = pxweb.statuses(dataset)
        labels = {name: pxweb.labels(dataset, name) for name in order}
        others = [name for name in order if name not in (REGION, "ContentsCode", "Tid")]
        found: dict[tuple, dict[str, Any]] = {}
        national: dict[str, Any] = {}
        country: dict[tuple, dict[str, Any]] = {}
        beside = spec.get("country_beside")
        beside = NATIONAL if beside is True else beside
        for position, (key, value) in enumerate(pxweb.cells(dataset)):
            cell = dict(zip(order, key))
            dims = {name: cell[name] for name in others}
            slot = (cell[REGION], cell["ContentsCode"], cell_key(dims))
            if cell[REGION] == NATIONAL:
                national[f"{cell['ContentsCode']}:{cell_key(dims)}"] = value
            if beside and cell[REGION] == beside:
                country.setdefault(slot[1:], {})[cell["Tid"]] = value
            if cell[REGION] in wanted or cell[REGION] in old:
                entry = found.setdefault(slot, {"dims": dims, "years": {}, "status": {}})
                entry["years"][cell["Tid"]] = value
                if position in marks:
                    entry["status"][cell["Tid"]] = marks[position]
        regions = set(pxweb.codes(dataset, REGION))
        provenance = {
            "source": "ssb", "source_url": f"{pxweb.BASE}/tables/{table}", "licence": LICENCE["claimed"],
            "licence_verified": LICENCE["verified"], "attribution": LICENCE["attribution"], "retrieved_at": retrieved_at,
        }
        before = len(records)
        for (region, contents, cell_of), entry in sorted(found.items()):
            if region not in wanted:
                continue
            kommune = wanted[region]
            changes = [c for c in earlier.get(region, ()) if c["changed_on"][:4] > years[0]]
            read_under = {}
            for year in years if changes else ():
                number = klass.number_in(region, changes, year)
                then = found.get((number, contents, cell_of)) if number not in (None, region) else None
                if then is None or entry["years"][year] is not None:   # a figure SSB gives under today's number is never replaced
                    continue
                entry["years"][year] = then["years"][year]
                entry["status"].pop(year, None)
                if year in then["status"]:
                    entry["status"][year] = then["status"][year]
                if then["years"][year] is not None:
                    read_under[year] = number
            records.append({
                "type": RECORD_TYPE,
                "id": observation_id(table, contents, entry["dims"], region),
                "table": f"ssb:table:{table}",
                "table_updated": dataset.get("updated"),
                "contents_code": contents,
                "contents_label": labels["ContentsCode"].get(contents),
                "dimensions": entry["dims"],
                "dimension_labels": {name: labels[name].get(code) for name, code in entry["dims"].items()},
                "region_klass": 131,
                "region_code": region,
                "region_name": kommune["name"],
                "region_valid_from": kommune["valid_from"],
                "years": entry["years"],
                "status": entry["status"],
                **({"earlier_numbers": changes, "read_under": read_under} if changes else {}),
                **({"country_years": country.get((contents, cell_key(entry["dims"])), {})} if beside else {}),
                "provenance": provenance,
            })
        new = records[before:]
        cells_per_kommune = len(spec["contents"]) * len(list(product(*spec["select"].values())))
        facts["tables"][table] = {
            "label": dataset.get("label"),
            "updated": dataset.get("updated"),
            "year": years[-1],
            "records": len(new),
            "cells_expected_per_kommune": cells_per_kommune,
            "kommuner_not_in_table": sorted(set(wanted) - regions),
            "cells_without_value": sum(1 for r in new for v in r["years"].values() if v is None),
            "marks": sorted({m for r in new for m in r["status"].values()}),
            "national": national,
        }
    return records, facts
