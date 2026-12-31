"""How many a life event happens to in a year in the whole country, as SSB counts it, in the latest year SSB has a figure for.

One figure for each event in ``COUNTS``. SSB's own table, label, year and mark are kept. The connector does not say which life event a figure
belongs to; that is a model's draft (lines of kind ``life_event`` in ``core/publish/drafts``). To count another event, add its table here and name
the count in the event's line.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from . import pxweb

RECORD_TYPE = "life_event_count"
COUNTRY = {"Region": ["0"]}
GROOM = {"BostedMann": ["0"]}   # marriages and divorces are counted where the man lives; 0 is the whole country

# The id of a count -> SSB's table, the contents code and the value codes of every other variable. A figure SSB gives only in parts has the parts
# in a list ("*" is every part), and is their sum: ``parts`` says how many there were.
COUNTS: dict[str, tuple[str, str, Mapping[str, list[str]]]] = {
    "foedsler": ("06913", "Levende", COUNTRY),
    "doedsfall": ("06913", "Dode", COUNTRY),
    "innvandringer": ("06913", "Innflyttinger", COUNTRY),
    "flyttinger": ("05540", "Flyttinger", {"Kjonn": ["1", "2"], "AldGrupp": ["*"]}),
    "fyller-18": ("07459", "Personer1", {**COUNTRY, "Kjonn": ["1", "2"], "Alder": ["018"]}),
    "fyller-67": ("07459", "Personer1", {**COUNTRY, "Kjonn": ["1", "2"], "Alder": ["067"]}),
    "ekteskap": ("09659", "Ekteskap", GROOM),
    "skilsmisser": ("09660", "Skillsmisser", GROOM),
    "barn-skilsmisse": ("05703", "BarnU18", {}),
    "nye-studenter": ("08145", "Studenter", {"Kjonn": ["0"], "Alder": ["999A"]}),
    "nye-aap": ("13086", "NyAapMot", {"Kjonn": ["0"], "Alder": ["18-67"]}),
    "nye-ufoere": ("11742", "UforetygdPers", {"Alder": ["18-67"], "Uforegrad": ["00"]}),
    "nye-foretak": ("13702", "Foretak", {"Alder": ["000"], "ForetakVer": ["reg"], "OrgFormer": ["0"], "Sektor": ["ALLE"], "Overleving": ["00"]}),
    "boligsalg": ("06726", "Oms", COUNTRY),
    "utvandringer": ("06913", "Utflyttinger", COUNTRY),
    "psykisk-helsevern": ("14821", "Pasient", {"Kjonn": ["0"], "Alder": ["Ialt"], "Aktor": ["_T"], "InnvandrKat": ["A-G"]}),
    "voldsofre": ("11628", "PersOfferVoMi", {"AntallLovbr": ["0-9999"], "Alder": ["0-151"]}),
    "arbeidsulykker": ("10914", "ArbUlykker", {"Kjonn": ["1-2"], "Alder": ["Ialt"], "VarighetFrav": ["00"], "NACE": ["01-99"]}),
    "adopsjoner": ("06683", "Adopsjoner", {"Adopsjonstype": ["*"]}),
    "voksne-i-videregaaende": ("13586", "KOSelevlaerlvgo20000", {"KOKfylkesregion0000": ["EAFK"]}),
}


YEARS = 2   # SSB opens the row of a new year with only the population on 1 January, so the year before is read too


def _selection(contents: str, select: Mapping[str, list[str]]) -> dict[str, Any]:
    return {**select, "ContentsCode": [contents], "Tid": f"top({YEARS})"}


def questions() -> list[tuple[str, dict[str, Any]]]:
    return [(table, _selection(contents, select)) for table, contents, select in COUNTS.values()]


def read(retrieved_at: str, get=pxweb.ask, counts: Mapping[str, tuple[str, str, Mapping[str, list[str]]]] = COUNTS) -> list[dict[str, Any]]:
    """One record for each count. When no year has every part of the figure, the count is ``None`` with SSB's mark, never zero."""
    records = []
    for name, (table, contents, select) in counts.items():
        url = pxweb.data_url(table, _selection(contents, select))
        dataset = get(url)
        pxweb.check(dataset, table)
        years: dict[str, list[tuple[int, int | float | None]]] = {}
        for place, (codes, value) in enumerate(pxweb.cells(dataset)):
            years.setdefault(dict(zip(dataset["id"], codes))["Tid"], []).append((place, value))
        whole = [year for year, cells in years.items() if all(value is not None for _, value in cells)]
        year = max(whole or years)
        empty = next((place for place, value in years[year] if value is None), None)
        records.append({
            "type": RECORD_TYPE, "id": f"ssb:life-event-count:{name}", "table": table, "contents_code": contents,
            "contents_label": pxweb.labels(dataset, "ContentsCode").get(contents, contents), "year": year, "parts": len(years[year]),
            "count": sum(value for _, value in years[year]) if whole else None, "mark": None if whole else pxweb.statuses(dataset).get(empty),
            "provenance": {"source_url": url, "table_updated": dataset.get("updated"), "retrieved_at": retrieved_at},
        })
    return records
