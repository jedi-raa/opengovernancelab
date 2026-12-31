"""What kind of work each occupation is, for the administration view of /tvilling/ (issue #1338).

The pack has SSB's occupations with their figures. Which group an occupation is in is not from SSB: AI chose it, by the occupation's code in the Norwegian
standard (STYRK-08). Nobody has checked it, and ``om.json`` says so (AGENTS.md rule 4). The longest beginning of a code decides.
"""

from __future__ import annotations

from typing import Any

# key: (the page's words, is it administration, the beginnings of the codes)
GROUPS: dict[str, tuple[str, bool, str]] = {
    "folk": ("Helse, skole, omsorg og beredskap", False, "22 23 2634 2635 2636 32 3355 3412 53 54"),
    "fag": ("Annet fagarbeid og forsvar", False, "0 2 3 2612 2631 2632 33"),
    "drift": ("Drift, bygg, mat og renhold", False, "5 6 7 8 9"),
    "ukjent": ("Yrket er ikke oppgitt", False, "00"),
    "sak": ("Saksbehandling og rådgivning", True, "2421 2422 261 335"),
    "stotte": ("Kontor, økonomi, personal og IT", True, "2411 2412 2413 2423 2424 243 25 3313 3323 334 35 4"),
    "ledelse": ("Ledelse", True, "1"),
}
MARK = {"file": "data.json", "part": "occupations", "from": "SSB", "generated_by": [{"model": "Claude Sonnet", "version": "5.6"}], "written_on": "2026-12-29",
        "review_status": "unreviewed"}
_BEGINNINGS = {beginning: key for key, (_, _, codes) in GROUPS.items() for beginning in codes.split()}


def group(code: str) -> str:
    return next(_BEGINNINGS[code[:end]] for end in range(len(code), 0, -1) if code[:end] in _BEGINNINGS)


def rows(part: list[list[Any]]) -> tuple[list[list[Any]], dict[str, list[Any]]]:
    """``occ`` and ``groups`` of ``data.json``: ``[code, name, group, years]``, and each group's words and whether it is administration. Both empty without the part."""
    out = [[code, name, group(code), years] for code, name, years in part]
    used = {row[2] for row in out}
    return out, {key: [words, admin] for key, (words, admin, _) in GROUPS.items() if key in used}
