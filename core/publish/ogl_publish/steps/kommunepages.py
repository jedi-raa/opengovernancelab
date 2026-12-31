"""What kommuner show on their own websites, on the one list of services (issue #866).

The owner on 27 December 2026 wanted one overview made from several sources, and asked for the services on the kommuner's own websites to
be on it. A language model read the websites of some kommuner. A line of kind ``kommune_service`` in the file of drafts says, for one
service, on which pages it was found:

- ``own`` and ``part``: a service the list did not have, or a narrower part of one (``part_of``). The line says what it is called, who it
  is for and what the user gets.
- ``in``: a service that is on the list already. The pages are one more source of it, and no second service is made.

A line may bring sections of law. For a service that is on the list already it does so only when no source had any. The words each section
was chosen for are looked up in the law of the build, as for the services of the state (``steps/stateservices.py``).

**A kommune without a page here is never said to lack the service.** The model read some pages of some kommuner, and the answers say how
many kommuner it read.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any

from ..build import Build
from ..modeltext import Sources, marking_faults
from ..tables import Column, Table
from .modeltext import INPUT as DRAFTS, MARKS_HELD_BY, drafts_of
from .stateservices import FITS, Found, held_sections, many_gone, source_row, tie_is_short

KIND, TABLE_NAME = "kommune_service", "service_type_kommune"
KOMMUNE = "kommune_page"   # where the service, or a section of it, comes from: the kommuner's own websites, read by this project's model
READINGS = ("own", "part", "in")
FIELDS = {"id", "kind", "written_on", "generated_by", "review_status", "service_type", "reading", "part_of", "label_nb", "recipients_nb", "result_nb", "field_nb", "pages", "legal_basis", "why_none"}
PAGE = {"kommune_code", "kommune", "title", "url"}

SERVICE_TYPE_KOMMUNE = Table(
    name=TABLE_NAME, sources=(DRAFTS,),
    description="On which pages of the kommuner's own websites a language model found a service, and how well each section it chose fits; not reviewed by anyone.",
    key=("service_type_id",),
    columns=(
        Column("service_type_id", nullable=False), Column("reading", nullable=False, description="own: a service the list did not have; part: a narrower part of one; in: the service was on the list already"),
        Column("kommuner", "integer", nullable=False, description="how many kommuner have a page here"),
        Column("kommuner_read", "integer", nullable=False, description="how many kommuner's websites the pages of the whole table are from; the others were not read"),
        Column("pages", "json", nullable=False, description="kommune_code, kommune, title and url of each page, by the kommune's name"),
        Column("fits", "json", nullable=False, description="for each section the line brought: ref, fit (whole or part), fit_note (what it does not cover) and checked_by, the model that checked the reading"),
        Column("why_none", description="why no section was found, in the model's words; empty when it was not looked for or there is one"),
        Column("left_out", "json", nullable=False, description="sections not shown: ref and reason (quote_not_in_section, not_yet or no_longer)"),
        Column("generated_by", "json", nullable=False, description="the model that read the pages and wrote the line: model and version"), Column("written_on", nullable=False, description="the day it did (YYYY-MM-DD)"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))

TABLES = (SERVICE_TYPE_KOMMUNE,)


def line_faults(lines: Iterable[Mapping[str, Any]], known: Mapping[str, str | None], with_law: set[str], roles: Iterable[str]) -> list[tuple[str, str]]:
    """What is wrong with the lines, each with its id. ``known``: the services on the list before these, each with the one it is a part of. ``with_law``: those of them that have a section."""
    lines, faults, roles = list(lines), [], tuple(roles)
    seen = Counter(x.get("service_type") for x in lines)
    wide = {k for k, part_of in known.items() if not part_of} | {x.get("service_type") for x in lines if x.get("reading") == "own"}
    for x in lines:
        name = str(x.get("id"))
        if marking_faults(x) or set(x) != FIELDS or x["reading"] not in READINGS:
            faults.append((name, "the line is not made or marked as it must be"))
            continue
        old, words = x["reading"] == "in", [x[k] for k in ("label_nb", "recipients_nb", "result_nb")]
        if seen[x["service_type"]] > 1:
            faults.append((name, "the service is there twice"))
        if old != (x["service_type"] in known) or not re.fullmatch(r"service_type:(?!stat-)[a-z0-9-]+", x["service_type"]):
            faults.append((name, "a new service has an id that is taken, or one said to be on the list is not"))
        if (x["reading"] == "part") != bool(x["part_of"]) or (x["part_of"] and x["part_of"] not in wide):
            faults.append((name, "it is a part of a service that is not on the list, or that is a part itself"))
        if any(words) if old else not all(words) or bool(x["field_nb"]) != (x["reading"] == "own"):
            faults.append((name, "a word the page needs is missing, or an old service is given a new one"))
        if any(set(p) != PAGE or not all(p.values()) or not str(p["url"]).startswith("https://") or not re.fullmatch(r"\d{4}", p["kommune_code"]) for p in x["pages"]) or len({p["url"] for p in x["pages"]}) < len(x["pages"]) or not (x["pages"] or old):
            faults.append((name, "a page has no title, kommune or address, or stands twice"))
        if any(tie_is_short(b, x, roles) for b in x["legal_basis"]):
            faults.append((name, "a section has no quote, no check by another model, or does not say how it fits"))
        if (x["legal_basis"] and x["why_none"]) or (x["service_type"] in with_law and (x["legal_basis"] or x["why_none"])) or not (old or x["legal_basis"] or x["why_none"]):
            faults.append((name, "it must have a section or say why it has none, and only when no source had one"))
    return faults


def read(build: Build, types: Iterable[Mapping[str, Any]], roles: Iterable[str], at: Sources, whole: bool) -> Found:
    """What the lines add. ``whole``: the build has every other source of the list. Without them a line may be about a service this build does not have, and is left out."""
    lines, found, types = drafts_of(build, KIND), Found(), list(types)
    if not lines:
        return found
    known = {r["id"]: r["part_of"] for r in types}
    if not whole:
        have = known.keys() | {x.get("service_type") for x in lines if x.get("reading") == "own"}
        lines = [x for x in lines if not (x.get("reading") == "in" and x.get("service_type") not in known) and (x.get("part_of") is None or x["part_of"] in have)]
    faults = line_faults(lines, known, {r["id"] for r in types if r["legal_bases"]}, roles)
    build.check_none("kommune pages: every line is marked, stands once, and has its pages and its sections or the reason for none", faults)
    if faults:   # the build stops
        return found
    fields = {r["id"]: r["field"] for r in types} | {x["service_type"]: x["field_nb"] for x in lines if x["reading"] == "own"}
    kommuner_read = len({p["kommune_code"] for x in lines for p in x["pages"]})
    for x in sorted(lines, key=lambda x: x["service_type"]):
        service, by, new = x["service_type"], x["generated_by"], x["reading"] != "in"
        rows, fits, left_out = held_sections(x, at, KOMMUNE)
        kommuner = len({p["kommune_code"] for p in x["pages"]})
        found.bases += rows
        if x["pages"] or rows:
            found.sources.append(source_row(service, 1 if new else 201, x, source=KOMMUNE, source_id=x["id"], title=x["label_nb"] or next(r["label"] for r in types if r["id"] == service), reading=x["reading"],
                                            recipients=[x["recipients_nb"]] if x["recipients_nb"] else [], result=x["result_nb"], generated_by=by, placed_by=by, placed_on=x["written_on"], link_class="curated" if new else "suggested"))
        found.state.append({"service_type_id": service, "reading": x["reading"], "kommuner": kommuner, "kommuner_read": kommuner_read, "pages": x["pages"], "fits": fits, "why_none": x["why_none"], "left_out": left_out,
                            "generated_by": by, "written_on": x["written_on"], "review_status": x["review_status"]})
        if new:
            found.types.append({
                "id": service, "label": x["label_nb"], "level": "kommune", "field": fields[x["part_of"] or service], "part_of": x["part_of"], "recipients": x["recipients_nb"], "purpose": None, "result": x["result_nb"],
                "kostra_functions": [], "service_area_id": None, "reasoning_text_id": None, "grouping": None, "drafted": x["written_on"], "proposed_by": "AI session", "generated_by": by, "kommuner_with_a_form": None,
                "legal_bases": len(rows), "legal_bases_in_build": sum(r["in_build"] for r in rows), "link_class": "curated", "review_status": x["review_status"]})
    build.add(SERVICE_TYPE_KOMMUNE, found.state)
    build.check_none(MARKS_HELD_BY[TABLE_NAME], [r["service_type_id"] for r in found.state if r["review_status"] != "unreviewed" or not r["written_on"] or not all(r["generated_by"].get(k) for k in ("model", "version"))])
    many_gone(build, "kommune pages", found.state)
    build.notes["kommune_pages"] = {
        "kommuner_read": kommuner_read, "services_the_list_did_not_have": len(found.types), "parts_among_them": sum(bool(r["part_of"]) for r in found.types), "services_from_before_with_a_page": sum(r["reading"] == "in" and bool(r["pages"]) for r in found.state),
        "pages": sum(len(r["pages"]) for r in found.state), "sections": len(found.bases), "sections_left_out": dict(sorted(Counter(x["reason"] for r in found.state for x in r["left_out"]).items())),
        "without_a_section": sum(not r["legal_bases"] for r in found.types), "reviewed": 0}
    return found
