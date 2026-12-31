"""Farmed fish and catch from the statistics bank of Fiskeridirektoratet, an open interface (PxWeb) that takes a question in JSON.

Two things in its tables would mislead a reader who set the years side by side, and are put right here and said on the series: seaweed is in the catch from 2011 and not before, and
the herring and capelin of one species number until 1999 stand under several after it. No table with companies or people is read.
"""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import quote

from public_services.http import SourceError

from .common import MEASURED, Found, Get, Series, page, words

BANK = "https://statistikkbanken.fiskeridir.no/PxWeb/api/v1/no/Fiskeridirektoratet/"
FARMED = "A_Akvakultur/A_06_Salg/A06002a.px"
CATCH = ("F_Fiskeri/F_06_Fangst/F_06_Fangst_fra_1977_til_1999/F06011.px", "F_Fiskeri/F_06_Fangst/F_06_Fangst_etter_fartøynasjon_art_og_redskap/F06001.px")
TERMS = "https://www.fiskeridir.no/statistikk-tall-og-analyse/lisens-for-bruk-av-fiskeridirektoratets-data"
LICENCE_WORDS = "All bruk av data fra Fiskeridirektoratet er underlagt Norsk lisens for offentlige data (NLOD)"
FARMING_PAGE = "https://www.fiskeridir.no/statistikk-tall-og-analyse/data-og-statistikk-om-akvakultur"
CATCH_PAGE = "https://www.fiskeridir.no/statistikk-tall-og-analyse/data-og-statistikk-om-yrkesfiske/fangst"
PUBLISHER = "Fiskeridirektoratet"
TONNES, KRONER = "tonn", "1000 kr"
NOMINAL = "Beløpene er i priser det året, ikke justert for prisstigning."
SEAWEED = "09"                                   # what the species numbers of seaweed begin with
# What a reader calls it -> what the species numbers begin with: one number until 1999, several after.
SPECIES = {"herring": ("Sild", ("0102", "0103")), "capelin": ("Lodde", ("0101",)), "cod": ("Torsk", ("0201",)), "mackerel": ("Makrell", ("0104",))}


def ask(get: Get, table: str, **chosen: list[str]) -> dict[str, Any]:
    """The whole table, or only what is chosen. Variables that are not named are asked for with every value."""
    variables = [v["code"] for v in json.loads(get(BANK + quote(table)))["variables"]]
    if gone := set(chosen) - {v.replace(" ", "_") for v in variables}:
        raise SourceError(f"Fiskeridirektoratet's table {table} has no variable {sorted(gone)[0]}")
    query = [{"code": v, "selection": {"filter": "item", "values": chosen[v.replace(" ", "_")]} if v.replace(" ", "_") in chosen else {"filter": "all", "values": ["*"]}} for v in variables if chosen.get(v.replace(" ", "_")) != []]
    return json.loads(get(BANK + quote(table), {"query": query, "response": {"format": "json-stat2"}}))


def rows(dataset: dict[str, Any]) -> list[tuple[dict[str, str], float | None]]:
    axes = [sorted(index, key=index.get) for index in (dataset["dimension"][name]["category"]["index"] for name in dataset["id"])]
    cells: list[dict[str, str]] = [{}]
    for name, codes in zip(dataset["id"], axes):
        cells = [{**cell, name: code} for cell in cells for code in codes]
    if len(cells) != len(dataset["value"]):
        raise SourceError(f"{dataset.get('label')}: {len(dataset['value'])} figures for {len(cells)} cells")
    return list(zip(cells, dataset["value"]))


def farmed(get: Get) -> list[Series]:
    held: dict[tuple[str, str], dict[int, float]] = {}
    for cell, value in rows(ask(get, FARMED)):
        if value is not None:
            held.setdefault((cell["Art"], cell["Statistikkvariabel"]), {})[int(cell["År"])] = value
    out = []
    for kind, key, name in (("Laks", "salmon", "Oppdrettslaks"), ("Regnbueørret", "trout", "Regnbueørret fra oppdrett")):
        for measure, suffix, unit, says, note in (("Kvantum (tonn)", "", TONNES, "solgt", None), ("Verdi (1000 kroner)", "-value", KRONER, "salgsverdi", NOMINAL)):
            years = held.get((kind, measure), {})
            if len(years) < 20:
                raise SourceError(f"Fiskeridirektoratet's table A.06.002a has no years for {kind}, {measure}")
            out.append(Series(f"farmed-{key}{suffix}", "fish_farming", f"farmed{suffix}", f"{name}, {says}", unit, PUBLISHER, FARMING_PAGE, tuple((y, v, MEASURED) for y, v in sorted(years.items())), BANK + quote(FARMED), edition="tabell A.06.002a", note=note))
    return out


def catch(get: Get) -> list[Series]:
    tonnes: dict[int, dict[str, float]] = {}
    kroner: dict[int, dict[str, float]] = {}
    for table in CATCH:
        before = set(tonnes)
        for cell, value in rows(ask(get, table, Fartøynasjon=["NORGE"], Redskap=[])):
            into = {"Rundvekt (tonn)": tonnes, "Fangstverdi (1000 kr)": kroner}[cell["Statistisk variabel"]].setdefault(int(cell["Fangstår"]), {})
            species = cell["Art"].split(" ")[0]
            if int(cell["Fangstår"]) in before:
                raise SourceError(f"Fiskeridirektoratet's tables of catch: {cell['Fangstår']} stands in both")
            if not re.fullmatch(r"\d{7}", species):
                raise SourceError(f"Fiskeridirektoratet's tables of catch: the species {cell['Art']} in {cell['Fangstår']}")
            into[species] = into.get(species, 0) + (value or 0)      # one number can have two names
        if before == set(tonnes):
            raise SourceError(f"Fiskeridirektoratet's table {table} has no years of its own")
    years = sorted(tonnes)
    if years != list(range(years[0], years[-1] + 1)) or sorted(kroner) != years:
        raise SourceError("Fiskeridirektoratet's tables of catch: a year is missing")

    def of(held: dict[int, dict[str, float]], take) -> tuple[tuple[int, float, str], ...]:
        return tuple((y, round(sum(v for k, v in held[y].items() if take(k)), 1), MEASURED) for y in years)
    seaweed = [y for y in years if any(v for k, v in tonnes[y].items() if k.startswith(SEAWEED))]
    if not seaweed:
        raise SourceError("Fiskeridirektoratet's tables of catch: seaweed no longer stands under the numbers that begin with 09")
    same = {"sector": "fishing", "publisher": PUBLISHER, "page": CATCH_PAGE, "data_url": BANK + quote(CATCH[1]), "edition": "tabell F.06.011 og F.06.001"}
    without = f"Tang og tare er trukket fra av oss. Direktoratet har det med fra {seaweed[0]}, og ikke før."
    whose = "Fangst fra norske fartøy, også utenfor norske farvann. Fisk, reker, krill og andre dyr fra havet er med."
    out = [Series("catch", group="catch", title="Fangst fra norske fartøy", unit=TONNES, values=of(tonnes, lambda k: not k.startswith(SEAWEED)), note=whose, summed=without, **same),
           Series("catch-value", group="catch-value", title="Verdien av fangsten", unit=KRONER, values=of(kroner, lambda k: not k.startswith(SEAWEED)), note=NOMINAL, summed=without, **same)]
    for key, (name, numbers) in SPECIES.items():
        many = any(sum(bool(v) for k, v in tonnes[y].items() if k.startswith(numbers)) > 1 for y in years)
        out.append(Series(f"catch-{key}", group="catch-species", title=f"{name}, fangst", unit=TONNES, values=of(tonnes, lambda k, numbers=numbers: k.startswith(numbers)),
                          summed=f"Direktoratet deler {name.lower()} i flere bestander fra 2000. Vi har lagt dem sammen." if many else None, **same))
    out.append(Series("catch-seaweed", group="catch", title="Tang og tare, høstet", unit=TONNES, values=tuple(row for row in of(tonnes, lambda k: k.startswith(SEAWEED)) if row[0] >= seaweed[0]), summed="Vi har lagt sammen artene.", **same))
    return out


def read(get: Get) -> Found:
    series = [*farmed(get), *catch(get)]
    stated = LICENCE_WORDS in words(page(get(TERMS)))
    return Found("fiskeridir", (BANK + FARMED, *(BANK + t for t in CATCH), TERMS), "Kilde: Fiskeridirektoratet", "NLOD" if stated else None, stated,
                 f"{TERMS} says: «{LICENCE_WORDS}»" if stated else f"{TERMS} no longer says what it said about the licence", tuple(series))
