"""The figures and shapes of /tvilling/ that are not in the build: from Statistics Norway, Kartverket, NVE and others, made beforehand and kept in one pack.

The pack is a folder. ``pack.json`` says when and by what it was made, names every source, and holds the parts that go into files with figures from the build
(``parts``). The other files are the page's own, copied as they are. What is not in the pack is named in ``om.json``, and the page says so in plain words.
"""

from __future__ import annotations

import fnmatch
import json
from pathlib import Path
from typing import Any

from .common import Files, Source, TvillingError, joined

# Every file and part the page reads that a pack brings: what a reader misses without it, and who publishes it.
FILES = {
    "base.json": ("Kartbakgrunnen: hav, fjell, vann, veier og stedsnavn", "Kartverket og Natural Earth"),
    "krets-*.json": ("Nabolagene: hvor mange som bor i hver grunnkrets", "Kartverket og SSB"),
    "bydel2.json": ("Inntekt, gjeld og formue i bydelene", "SSB"),
    "oil.json": ("Olje- og gassfeltene", "Sokkeldirektoratet"),
    "losninger.json": ("Statens egne løsninger og de nasjonale fellesløsningene", "Digitaliseringsdirektoratet"),
    "lag-kabel.json": ("Strømmen mellom Norge og andre land", "Energy-Charts, Fraunhofer ISE, eller Statnett"),
    "lag-ref.json": ("Olje, strøm og oppdrett år for år", "SSB og Sokkeldirektoratet"),
    "lag-hydro.json": ("Vannkraftverkene", "NVE"),
    "lag-wind.json": ("Vindkraftverkene", "NVE"),
    "lag-grid.json": ("Strømnettet", "NVE"),
    "lag-zone.json": ("Overskudd og underskudd av strøm i landsdelene", "SSB og NVE"),
    "lag-farm.json": ("Fiskeoppdrett", "Fiskeridirektoratet"),
    "lag-area.json": ("Produksjonsområdene for oppdrett", "Fiskeridirektoratet"),
    "lag-fish.json": ("Fiskeplassene", "Fiskeridirektoratet"),
    "lag-gear.json": ("Der det fiskes", "Fiskeridirektoratet og BarentsWatch"),
    "lag-spawn.json": ("Gyteområdene", "Fiskeridirektoratet"),
    "lag-dep.json": ("Kjente forekomster av mineraler", "NGU"),
    "lag-min.json": ("Funn av kritiske mineraler", "NGU"),
    "lag-right.json": ("Rett til å lete etter eller ta ut mineraler", "Direktoratet for mineralforvaltning"),
    "lag-skole.json": ("Skolene på kartet", "Utdanningsdirektoratet, via Geonorge"),
    "lag-bhg.json": ("Barnehagene på kartet", "Utdanningsdirektoratet, via Geonorge"),
    "lag-brann.json": ("Brannstasjonene på kartet", "DSB, via Geonorge"),
    "lag-tilf.json": ("Tilfluktsrommene på kartet", "DSB, via Geonorge"),
    "life.json": ("Livet fra fødsel til død: hvor mange hver livshendelse skjer med, etter alder", "SSB"),
    "folk30.json": ("Kvinner og menn etter alder, år for år i 35 år", "SSB"),
    "qol.json": ("Livskvaliteten: hvor fornøyde voksne er med livet", "SSB"),
}
PARTS = {
    "ages": ("Folketallet etter alder, år for år fram til 2050", "SSB"),
    "money_by_age": ("Skatt og pensjon etter alder", "SSB"),
    "administration": ("Hva kommunene brukte på administrasjon før det siste året", "SSB"),
    "occupations": ("Hva slags arbeid det offentlige betaler for, yrke for yrke", "SSB"),
    "bydeler": ("Bydelene i Oslo, Bergen, Stavanger og Trondheim", "SSB og Kartverket"),
    "kostra_groups": ("Hvilke kommuner SSB regner som like", "SSB"),
    "earlier_names": ("Kommuner som er nevnt i lover med et navn de hadde før", "SSB"),
    "ks": ("KS Digitals tjenester, og hvilke fagsystemer kommunene bruker", "KS Digital"),
}


# The job of the connector that brings each of them, by the names in its ``not_read`` (tvilling_pack/__main__.py, ``jobs``).
JOB_OF = {name: job for job, names in {
    "ages": ("ages",), "money": ("money_by_age",), "administration": ("administration",), "occupations": ("occupations",), "groups": ("kostra_groups",), "names": ("earlier_names",), "kretser": ("krets-*.json", "bydel2.json", "bydeler"),
    "base": ("base.json",), "places": ("lag-skole.json", "lag-bhg.json", "lag-brann.json", "lag-tilf.json"), "nve": ("lag-hydro.json", "lag-wind.json", "lag-grid.json"), "series": ("lag-ref.json",),
    "areas": ("lag-zone.json",), "fish": ("lag-farm.json", "lag-area.json", "lag-fish.json", "lag-spawn.json"), "gear": ("lag-gear.json",), "rights": ("lag-right.json",),
    "minerals": ("lag-dep.json", "lag-min.json"), "oil": ("oil.json",), "cables": ("lag-kabel.json",), "life": ("life.json", "folk30.json", "qol.json"), "ks": ("ks",), "solutions": ("losninger.json",)}.items() for name in names}


def _with_income(oil: dict[str, Any], source: Source) -> dict[str, Any]:
    """The state's income from oil and gas, in billions, from the state budget."""
    return {**oil, "money": {str(year["year"]): round(year["petroleum_income"] / 1e9, 1) for year in source.state_budget["balance"]}}


def _with_oil(series: dict[str, Any], source: Source) -> dict[str, Any]:
    """What the publishers expect of oil and gas in the coming years, after the last year that is over. The forecast is a source of the simulator and is in the build."""
    if "oil" not in series:
        return series
    first = int(source.read("simulator.json")["base_year"])
    oil = {**series["oil"], "v": [*series["oil"]["v"][:first - series["oil"]["y"]], *source.read("simulator.json")["oil"]["forecast"]]}
    return {**series, "oil": oil} if series["oil"]["last"] == first - 1 else series  # a year between them would be a guess


def _with_cuts(people: dict[str, Any], cuts: list[int]) -> dict[str, Any]:
    """The ages joined as in ``lag-folk.json``: the page counts the users of a service with both, and where the groups begin follows from the services of this build."""
    return {**people, "cuts": cuts, "m": [joined(year, cuts) for year in people["m"]], "k": [joined(year, cuts) for year in people["k"]]}


WITH_THE_BUILD = {"oil.json": _with_income, "lag-ref.json": _with_oil}


class Pack:
    def __init__(self, folder: Path | None) -> None:
        self.folder = folder
        content = json.loads((folder / "pack.json").read_text("utf-8")) if folder else {}
        self.parts: dict[str, Any] = content.get("parts", {})
        self.sources: list[dict[str, Any]] = content.get("sources", [])
        self.ai: list[dict[str, Any]] = content.get("ai", [])
        rows = content.get("not_read", [])
        self.taken_out = " ".join(row["why"] for row in rows if " named somebody" in row["why"])
        self.failed = {row["job"] for row in rows if " named somebody" not in row["why"]}
        # A source that failed keeps what it gave before. The one day the page has for all of it is therefore the oldest, never the day the pack was made.
        jobs = content.get("jobs", {}).values()
        self.read_on: str | None = min((job["read_on"] for job in jobs), default=content.get("read_on"))
        self.file_days: dict[str, str] = {file: job["read_on"] for job in jobs for file in job["files"]}
        self.editions: dict[str, str] = {file: day for job in jobs for file, day in job.get("editions", {}).items()}
        self.names = sorted(p.name for p in folder.iterdir() if p.is_file() and p.name != "pack.json") if folder else []
        strange = [name for name in self.names if not any(fnmatch.fnmatch(name, known) for known in FILES)] + sorted(self.parts.keys() - PARTS.keys())
        if strange:
            raise TvillingError(f"the pack holds what the page does not read: {', '.join(strange)}")

    def copy(self, files: Files, source: Source, cuts: list[int] | None = None) -> None:
        """``cuts`` is where the groups of age begin in ``lag-folk.json``; without that file every age stands alone."""
        for name in self.names:
            data = (self.folder / name).read_bytes()  # type: ignore[operator]
            content = json.loads(data)  # a file cut short stops here, and not in front of a reader
            if name in WITH_THE_BUILD:
                files.write(name, WITH_THE_BUILD[name](content, source))
            elif name == "folk30.json":
                files.write(name, _with_cuts(content, cuts or list(range(len(content["m"][0])))))
            else:
                files.put(name, data)

    def missing(self) -> list[dict[str, str | None]]:
        """What the page must say is not there, and why when the pack has a line about it: ``names_somebody`` was taken out, and ``not_read`` is from a source that could not
        be fetched (``JOB_OF``). With no line, and without a pack, no reason is given. ``file`` is None for a part of a file that is there."""
        why = lambda name: "names_somebody" if f"{name} named somebody" in self.taken_out else "not_read" if JOB_OF[name] in self.failed else None  # noqa: E731
        return ([{"file": known, "what": what, "source": source, "why": why(known)} for known, (what, source) in FILES.items() if not fnmatch.filter(self.names, known)]
                + [{"file": "lag-folk.json" if part == "ages" else None, "what": what, "source": source, "why": why(part)} for part, (what, source) in PARTS.items() if not self.parts.get(part)])
