"""Schools, barnehager, fire stations and public shelters, from the open files their owners keep at Geonorge."""

from __future__ import annotations

import re
from typing import Any

from ogl_publish.tvilling.named import SHELTER, address, names_an_owner

from .shape import word
from .web import SourceError, Web, blocks

AT = "https://nedlasting.geonorge.no/geonorge/{theme}/{name}/GML/{theme}_0000_Norge_25833_{name}_GML.zip"
LEAST = {"skole": 2800, "bhg": 4500, "brann": 550, "tilf": 400}
LEAST_COMPANIES = 1800
# A family barnehage is somebody's home, and one that a single person owns has that person's name in the register, often after its own. Who owns it is asked of
# Enhetsregisteret. The words are looked at too, for the families and for the day the register and the name do not agree.
SOMEBODYS_NAME = re.compile(r"\bv/(?!.*kommune)|\bENK\b|familieb", re.I)
BRREG, REGISTER = "https://data.brreg.no", "https://data.brreg.no/enhetsregisteret/api"
ASKED_AT_ONCE = 400  # organisation numbers
SORTS = {"OrdinærBarnehage": "Barnehage", "ÅpenBarnehage": "Åpen barnehage"}


def _each(web: Web, theme: str, name: str, feature: str) -> list[tuple[str, int, int]]:
    out = []
    for data in web.gml(AT.format(theme=theme, name=name)).values():
        for text in blocks(data, feature):
            if (at := re.search(r"<gml:pos>\s*([\d.\-]+)\s+([\d.\-]+)", text)) and word(text, "iDrift") != "false":
                out.append((text, round(float(at[1])), round(float(at[2]))))
    return out


def _number(text: str | None) -> int | None:
    return int(text) if text and text.isdigit() else None


def _school(text: str, x: int, y: int, upper: int) -> list[Any]:
    grades = "Videregående" if upper else f"{word(text, 'lavesteTrinn') or '?'}–{word(text, 'høyesteTrinn') or '?'}"
    return [word(text, "skolenavn"), x, y, word(text, "kommunenummer"), _number(word(text, "antallElever")), _number(word(text, "antallAnsatte")), grades, word(text, "eierforhold"), upper]


def _entries(web: Web, kind: str, numbers: set[str]) -> dict[str, dict[str, Any]]:
    out, wanted = {}, sorted(numbers)
    for at in range(0, len(wanted), ASKED_AT_ONCE):
        answer = web.json(f"{REGISTER}/{kind}", organisasjonsnummer=",".join(wanted[at:at + ASKED_AT_ONCE]), size=ASKED_AT_ONCE)
        if "page" not in answer:
            raise SourceError("Enhetsregisteret answered with something else than a list")
        out.update({row["organisasjonsnummer"]: row for row in answer.get("_embedded", {}).get(kind, [])})
    return out


def owned_by_a_company(web: Web, numbers: set[str]) -> set[str]:
    """Those of the barnehager that somebody else than one person owns, by Enhetsregisteret. One the register does not know is not among them: nobody can say then whose it is."""
    web.robots(BRREG, "/enhetsregisteret/api/underenheter", "/enhetsregisteret/api/enheter")
    units = _entries(web, "underenheter", numbers)
    owner = {number: units[number].get("overordnetEnhet", number) if number in units else number for number in numbers}
    owners = _entries(web, "enheter", set(owner.values()))
    return {number for number, main in owner.items() if ((owners.get(main) or {}).get("organisasjonsform") or {}).get("kode") not in (None, "ENK")}


def _kindergarten(text: str, x: int, y: int, companies: set[str]) -> list[Any]:
    kind, name = word(text, "barnehagetype"), word(text, "barnehagenavn") or ""
    private = word(text, "eierforhold") != "Offentlig"
    if kind == "Familiebarnehage" or SOMEBODYS_NAME.search(name) or private and (word(text, "organisasjonsnummer") not in companies or names_an_owner(name)):
        sort = "Familiebarnehage" if kind == "Familiebarnehage" or "familieb" in name.lower() else SORTS.get(kind or "", "Barnehage")
        return [sort, round(x, -2), round(y, -2), word(text, "kommunenummer"), None, None, sort, word(text, "eierforhold")]  # to the nearest 100 metres, with no name and no count
    return [name, x, y, word(text, "kommunenummer"), _number(word(text, "antallBarn")), _number(word(text, "antallAnsatte")), SORTS.get(kind or "", "Barnehage"), word(text, "eierforhold")]


def layers(web: Web) -> dict[str, list[list[Any]]]:
    kindergartens = _each(web, "Befolkning", "Barnehager", "Barnehage")
    companies = owned_by_a_company(web, {number for text, *_ in kindergartens if word(text, "eierforhold") != "Offentlig" and (number := word(text, "organisasjonsnummer"))})
    if len(companies) < LEAST_COMPANIES:  # a register that knows few of them has changed, and every private barnehage would lose its name
        raise SourceError(f"Enhetsregisteret knew who owns {len(companies)} private barnehager, and there should be {LEAST_COMPANIES} at least")
    out = {
        "skole": [_school(*row, 0) for row in _each(web, "Befolkning", "Grunnskoler", "Grunnskole")] + [_school(*row, 1) for row in _each(web, "Befolkning", "Videregaendeskoler", "VideregåendeSkole")],
        "bhg": [_kindergarten(*row, companies) for row in kindergartens],
        "brann": [[word(t, "brannstasjon"), x, y, word(t, "brannvesen"), word(t, "stasjonstype")] for t, x, y in _each(web, "Samfunnssikkerhet", "Brannstasjoner", "Brannstasjon")],
        "tilf": [[address(word(t, "adresse") or SHELTER), x, y, _number(word(t, "plasser"))] for t, x, y in _each(web, "Samfunnssikkerhet", "TilfluktsromOffentlige", "Tilfluktsrom")],
    }
    for name, least in LEAST.items():
        if len(out[name]) < least:
            raise SourceError(f"{name}: {len(out[name])} places came, and there should be {least} at least")
    return out
