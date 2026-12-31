"""The EU's newest acts marked as relevant for the EEA, and what the Publications Office's own data tie them to. Pure functions.

Three questions are asked, all in SPARQL and all for the acts adopted from one day on:

- ``acts_query``: the acts, with title, day, kind and last day of validity;
- ``changes_query``: which earlier acts each of them amends or repeals;
- ``decisions_query``: which decisions of the EEA Joint Committee name them.

**What a record says.** The EU has adopted this act and marked it as relevant for the EEA, these are the acts it changes, and these decisions of the
Joint Committee name it. **What it does not say.** That a decision takes the act into the Agreement: it can also name an act it only refers to. That no
decision has been made when none is listed: they are published months after they are made. That the act will ever apply in Norway.

A corrigendum ("32024R1689R(01)") is not an act of its own and is left out. A field the data do not have is None, never a guess.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

COMMITTEE = "http://publications.europa.eu/resource/authority/corporate-body/CMT_MIX_EEAREA"
ENGLISH = "http://publications.europa.eu/resource/authority/language/ENG"
NO_END = "9999-12-31"  # what the data say of an act with no last day
PAGE_URL = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:"
ROWS = 5000  # rows in one answer from the source
KINDS = {"R": "regulation", "L": "directive", "D": "decision", "H": "recommendation"}
CHANGES = ("amends", "repeals")
ACT = re.compile(r"3\d{4}[A-Z]{1,2}\d{4}(?:\(\d+\))?")  # sector 3 is the EU's own acts; a corrigendum has R(01) after the number
CORRIGENDUM = re.compile(r"R\(\d+\)$")
# The title opens with the act's own kind and number; an act that is not Parliament's and the Council's can name one of theirs further on.
BY_PARLIAMENT = re.compile(r"^(?:Regulation|Directive|Decision)(?: \([^)]*\))? (?:No )?[\dA-Z/]+ of the European Parliament and of the Council\b")
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
_PREFIXES = "PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>\nPREFIX xsd: <http://www.w3.org/2001/XMLSchema#>\n"


def _new(name: str, since: str) -> str:
    if not DAY.fullmatch(since):
        raise ValueError(f"not a day: {since!r}")
    return (f'?{name} cdm:resource_legal_eea "true"^^xsd:boolean ; cdm:resource_legal_id_celex ?celex ; cdm:work_date_document ?adopted . '
            f'FILTER(?adopted >= "{since}"^^xsd:date && strstarts(str(?celex), "3"))')


def _paged(names: str, where: str, offset: int) -> str:
    return f"{_PREFIXES}SELECT {names} WHERE {{ {{ SELECT DISTINCT {names} WHERE {{ {where} }} ORDER BY {names} }} }} LIMIT {ROWS} OFFSET {offset}"


def acts_query(since: str, offset: int = 0) -> str:
    return _paged("?celex ?adopted ?title ?end", _new("w", since) + " OPTIONAL { ?w cdm:resource_legal_date_end-of-validity ?end } OPTIONAL { ?e cdm:expression_belongs_to_work ?w ; "
                  f"cdm:expression_uses_language <{ENGLISH}> ; cdm:expression_title ?title }}", offset)


def changes_query(how: str, since: str, offset: int = 0) -> str:
    if how not in CHANGES:
        raise ValueError(f"not a change this connector asks for: {how!r}")
    return _paged("?celex ?changed", _new("w", since) + f" ?w cdm:resource_legal_{how}_resource_legal ?x . ?x cdm:resource_legal_id_celex ?changed . FILTER(strstarts(str(?changed), \"3\"))", offset)


def decisions_query(since: str, offset: int = 0) -> str:
    return _paged("?celex ?decision ?decided ?name", _new("x", since) + f" ?d cdm:work_created_by_agent <{COMMITTEE}> ; cdm:work_cites_work ?x ; cdm:resource_legal_id_celex ?decision . "
                  f"OPTIONAL {{ ?d cdm:work_date_document ?decided }} OPTIONAL {{ ?e cdm:expression_belongs_to_work ?d ; cdm:expression_uses_language <{ENGLISH}> ; cdm:expression_title ?name }}", offset)


def title_of(values: Iterable[str | None]) -> str | None:
    """The data join a title's parts with "#", and can have it twice: then the longer."""
    held = sorted((v for v in values if v), key=lambda v: (len(v), v))
    return " ".join(" ".join(p.split()) for p in held[-1].split("#")).strip() or None if held else None


def records(acts: Iterable[Mapping[str, str]], changes: Mapping[str, Iterable[Mapping[str, str]]], decisions: Iterable[Mapping[str, str]], retrieved_at: str) -> list[dict[str, Any]]:
    """One record for each act, in the order of its number."""
    held: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for row in acts:
        for key in ("adopted", "title", "end"):
            if row.get(key):
                held[row["celex"]][key].add(row[key])
    changed: dict[str, set[tuple[str, str]]] = defaultdict(set)
    for how, rows in changes.items():
        for row in rows:
            if ACT.fullmatch(row["changed"]) and row["changed"] != row["celex"]:
                changed[row["celex"]].add((row["changed"], how))
    named: dict[str, dict[str, dict[str, set[str]]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(set)))
    for row in decisions:
        one = named[row["celex"]][CORRIGENDUM.sub("", row["decision"])]
        for key in ("decided", "name"):
            if row.get(key) and not CORRIGENDUM.search(row["decision"]):
                one[key].add(row[key])
    out = []
    for celex, fields in sorted(held.items()):
        if not ACT.fullmatch(celex):
            continue  # a corrigendum, or a number that is not an act's
        title, ends = title_of(fields["title"]), sorted(fields["end"])
        found = [{"celex": c, "decided": min(d["decided"], default=None), "title": title_of(d["name"]), "url": PAGE_URL + c} for c, d in named[celex].items()]
        out.append({
            "id": f"celex:{celex}", "celex": celex, "document_url": PAGE_URL + celex, "document_title": title, "kind": KINDS.get(celex[5], "other"), "adopted": min(fields["adopted"]),
            "end_of_validity": ends[-1] if ends and ends[-1] != NO_END else None, "by_parliament_and_council": bool(title and BY_PARLIAMENT.match(title)),
            "changes": [{"celex": c, "how": how} for c, how in sorted(changed[celex])], "decisions": sorted(found, key=lambda d: (d["decided"] or "", d["celex"])),
            "passages": [], "provenance": {"retrieved_at": retrieved_at}})
    return out
