"""Minerals taken out in Norway, from the figures Direktoratet for mineralforvaltning gives out with its yearly report "Harde fakta om mineralnæringen".

The report's own files, one for each figure, with the last ten years. They hold sums for the country only. Figures the directorate leaves out for the sake of a single company are not in them.
"""

from __future__ import annotations

import csv
import io
import re
import zipfile

from public_services.http import SourceError

from .common import MEASURED, Found, Get, Series, link_to, page

PAGE = "https://www.dirmin.no/hardefakta"
FILES = "dirmin.no"                              # the files lie here, without www
PUBLISHER = "Direktoratet for mineralforvaltning"
VALUE, SOLD = "millioner kroner", "millioner tonn"
NOMINAL = "Beløpene er i priser det året, ikke justert for prisstigning."
GROUPS = (("Byggeråstoff", "building", "Pukk, sand og grus", "Direktoratet kaller dette byggeråstoff."), ("Industrimineral", "industrial", "Mineraler til industrien", "For eksempel kalkstein, olivin og nefelinsyenitt."),
          ("Metallisk malm", "metal", "Malm med metall", "For eksempel jern og titan."), ("Naturstein", "stone", "Naturstein", "For eksempel larvikitt og skifer."), ("Energimineral", "coal", "Kull", "Direktoratet kaller dette energimineral."))
LARGEST = 1_000_000


def number(text: str) -> float | None:
    text = re.sub(r"\s", "", text).replace(",", ".")
    return float(text) if re.fullmatch(r"-?\d+(\.\d+)?", text) else None


def table(book: zipfile.ZipFile, name: str, says: str) -> tuple[dict[str, dict[int, float]], str]:
    """The lines of one figure by their first cell, and every word in it. ``says`` is what its heading must hold."""
    files = [f for f in book.infolist() if re.search(rf"/{re.escape(name)} 20\d\d\.csv$", f.filename)]
    if len(files) != 1 or files[0].file_size > LARGEST:
        raise SourceError(f"the directorate's files: {len(files)} called {name}, not one")
    lines = list(csv.reader(io.StringIO(book.read(files[0]).decode("utf-8-sig")), delimiter=";"))
    if says not in lines[0][0]:
        raise SourceError(f"the directorate's file {name}: the heading is {lines[0][0]!r}")
    years = [int(c) if re.fullmatch(r"20\d\d", c.strip()) else None for c in lines[1]]
    if sum(y is not None for y in years) < 5:
        raise SourceError(f"the directorate's file {name} has no years")
    found = {line[0].strip(): {y: v for y, cell in zip(years, line) if y and (v := number(cell)) is not None} for line in lines[2:] if line and line[0].strip()}
    return found, " ".join(cell for line in lines for cell in line)


def read(get: Get) -> Found:
    address, _ = link_to(page(get(PAGE)), PAGE, r"/harde_fakta_20\d\d_figurer[^/]*\.zip$", FILES)
    edition = f"Harde fakta {re.search(r'harde_fakta_(20..)_', address)[1]}"
    try:
        book = zipfile.ZipFile(io.BytesIO(get(address)))
    except zipfile.BadZipFile as error:
        raise SourceError(f"{address} is not a zip file") from error
    series = []

    def put(key: str, group: str, title: str, unit: str, years: dict[int, float], note: str | None = None, summed: str | None = None) -> None:
        if len(years) < 5:
            raise SourceError(f"the directorate's files: no years for {title}")
        series.append(Series(f"minerals-{key}", "minerals", group, title, unit, PUBLISHER, PAGE, tuple((y, v, MEASURED) for y, v in sorted(years.items())), address, edition=edition, note=note, summed=summed))

    value, said = table(book, "Figur 2 - Salgsverdi mineralgrupper", "Salgsverdi per år")
    if "Målt i millioner kr" not in said:
        raise SourceError("the directorate's figure 2 no longer says that it is in million kroner")
    put("value", "minerals-total", "Mineraler solgt, i alt", VALUE, value["Alle råstoff"], NOMINAL)
    for name, key, title, note in GROUPS:
        put(f"value-{key}", "minerals-value", f"{title}, salgsverdi", VALUE, value[name], f"{note} {NOMINAL}")
    building, said = table(book, "Figur 5 - Byggeråstoff", "solgte tonn byggeråstoff")
    rock, sand = building["Solgt knust fjell, millioner tonn"], building["Solgt sand/grus, millioner tonn"]
    if set(rock) != set(sand):
        raise SourceError("the directorate's figure 5: crushed rock and sand are not of the same years")
    # In 2016 the sand stands as 0, since it was counted with the rock. The two are therefore added up, and never shown apart.
    put("sold-building", "minerals-sold", "Pukk, sand og grus, solgt", SOLD, {y: round(rock[y] + sand[y], 1) for y in rock}, summed="Vi har lagt sammen knust fjell og sand og grus. For 2016 har direktoratet bare tallet for begge.")
    for figure, says, key, title in (("Figur 8 - Industrimineral", "industrimineraler", "industrial", "Mineraler til industrien, solgt"), ("Figur 9 - Metallisk malm", "metallisk malm", "metal", "Malm med metall, solgt")):
        lines, said = table(book, figure, says)
        if "Målt i millioner tonn" not in said:
            raise SourceError(f"the directorate's {figure} no longer says that it is in million tonnes")
        put(f"sold-{key}", "minerals-sold", title, SOLD, lines["Solgt tonn"])
    return Found("dirmin", (PAGE, address), "Kilde: Direktoratet for mineralforvaltning, Harde fakta om mineralnæringen", None, False, "No licence was found on the page or in the files (read on 2026-12-28).", tuple(series))
