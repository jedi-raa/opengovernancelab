"""One list of services from several sources (issue #866).

The owner on 27 December 2026: "We just use several sources to build one service overview. It needs to be consolidated." So a service
stands once in ``service_type``, whichever source it comes from, and ``service_type_source`` names every source of it.

A line of kind ``service_type_source`` in the file of drafts says, for one entry of a source, how a language model read it:

- ``in``: it is the same service as one already on this project's list. The entry's sections and what it says are added to that service.
- ``part``: a service of its own that is a narrower part of another one (``part_of``).
- ``own``: a service this project's list did not have.

``covers`` names services of this project's list that are a part of this one. The reading is a draft: every line names its model and day,
and nobody has reviewed it. An entry without a line, or with a title that has changed since it was read, stops the build: it would
otherwise be left out, or stand under the wrong service, without anyone seeing it.

A line of kind ``service_type_field`` puts services in the field a reader looks for them in, such as "Barnehage". It only orders the list. A part is in
the field of the service it is a part of.

What the source says is the source's: its sections have the role ``named``, because it does not say what each of them does, and nothing of
it is laid in the mouth of this project's own entry.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from ..build import Build
from ..modeltext import marking_faults
from ..tables import Column, Table
from . import regelidekommune, stateservices
from .modeltext import INPUT as DRAFTS, MARKS_HELD_BY, drafts_of

KIND, FIELD = "service_type_source", "service_type_field"
OWN, REGELIDE = "own", regelidekommune.INPUT   # where an entry, or a section of a service, comes from
SOURCES = (OWN, REGELIDE)
NAMED = "named"   # the role of a section a source states as the legal basis without saying what it does
READINGS = ("in", "part", "own")
# The list says that AI made it and not which model. The two are shown together wherever a model is named, so they say that.
REGELIDE_MADE_BY = {"model": "Regel-IDE", "version": "uten oppgitt modell"}
REGELIDE_PAGE = "https://finnuro.github.io/regel-ide/kommunetjenester/"
FIELDS = {"id", "kind", "written_on", "generated_by", "review_status", "source", "source_id", "title_as_read", "reading", "service_type", "part_of"}

SERVICE_TYPE_SOURCE = Table(
    name=KIND, sources=(DRAFTS, REGELIDE),
    description="Where a service on the list comes from: one row for each source of it, with what that source says. Made by AI on every row; not reviewed by anyone.",
    key=("service_type_id", "source", "source_id"), indexes=(("source_id", "service_type_id"),),
    columns=(
        Column("service_type_id", nullable=False), Column("ordinal", "integer", nullable=False),
        Column("source", nullable=False, description="own (this project's reading of the law), regelide_kommune (Regel-IDE's list of kommune services), state (this project's reading of the state bodies' own pages), kommune_page (its reading of the kommuner's own websites) or where such a service was found: own_page (the body's page), catalogue_service (Felles datakatalog), form (Oppgaveregisteret), tilskudd_no or regelide (Regel-IDE's catalogue)"),
        Column("source_id", nullable=False, description="the entry's id in the source"), Column("title", nullable=False, description="what the source calls the service"),
        Column("url", description="the source's own page, when it is not this project"),
        Column("reading", description="how a language model placed the entry: in (the same service as one of this project's), part (narrower than another service) or own (a service the list did not have). Null on this project's own"),
        Column("under_law", "boolean", description="false for an offer kommuner have a form for that the source gives no law for; null on this project's own"),
        Column("area", description="the field the source puts it in"), Column("duty", description="duty or power, as the source reads the law"),
        Column("purpose", description="written by the source's AI"), Column("result", description="what the user gets, written by the source's AI"),
        Column("recipients", "json", nullable=False), Column("legal_basis_text", description="the legal basis in the source's own words"),
        Column("local_level", description="how far it can differ between kommuner, as the source reads the law: " + ", ".join(regelidekommune.LEVELS)),
        Column("local_regulation_basis", description="where the law lets the kommune make a local regulation on it, in the source's own words"),
        Column("local_discretion", description="what the kommune decides itself, written by the source's AI"),
        Column("basis_unsure", "boolean", description="the source says itself that the legal basis is uncertain; null on this project's own"),
        Column("kommuner_with_a_form", "integer", description="kommuner the source found a form for it at; the others are not said to lack one. Null on this project's own"),
        Column("generated_by", "json", description="what made the entry: model and version, or that the source does not name them. Null on a public body's own page or entry"),
        Column("written_on", nullable=False, description="the day of the entry (YYYY-MM-DD)"),
        Column("placed_by", "json", description="the model that read which service the entry is: model and version. Null on this project's own"),
        Column("placed_on", description="the day it did (YYYY-MM-DD)"),
        Column("link_class", nullable=False, description="curated on this project's own, suggested on the others"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))


def given(build: Build) -> bool:
    return REGELIDE in {i.name for i in build.inputs}


def line_faults(lines: Iterable[Mapping[str, Any]], entries: Mapping[str, Mapping[str, Any]], own: set[str]) -> list[tuple[str, str]]:
    """What is wrong with the lines that place the entries of a source, each with the id it is about."""
    lines, faults = list(lines), []
    twice = lambda ids: [i for i, n in Counter(ids).items() if n > 1]  # noqa: E731
    new = [x.get("service_type") for x in lines if x.get("reading") in ("part", "own")]
    known = own | set(new)
    faults += [(str(i), "the entry is placed twice") for i in twice(x.get("source_id") for x in lines)]
    faults += [(str(i), "two entries make the same new service") for i in twice(new)] + [(str(i), "the new service is already on the list") for i in new if i in own]
    faults += [(i, "no line places the entry") for i in entries.keys() - {x.get("source_id") for x in lines}]
    for x in lines:
        entry = entries.get(x.get("source_id"))
        wrong = marking_faults(x) or set(x) - {"covers"} != FIELDS or x["source"] != REGELIDE or x["reading"] not in READINGS or (x["part_of"] is None) == (x["reading"] == "part")
        if wrong:
            faults.append((str(x.get("id")), "the line is not made or marked as it must be"))
        elif entry is None:
            faults.append((x["source_id"], "the source has no such entry"))
        elif entry["title"] != x["title_as_read"]:
            faults.append((x["source_id"], "the source has changed the title since the entry was read"))
        elif (x["reading"] == "in" and x["service_type"] not in own) or not {x["part_of"] or x["service_type"], *x.get("covers", [])} <= known or x["part_of"] == x["service_type"]:
            faults.append((x["source_id"], "the line names a service that is not on the list"))
    return faults


def _made(row: Mapping[str, Any]) -> list[Any]:
    """Who must be named on a row: what made the entry, and the model that placed it. A page of a public body was made by the body, and only the placing by a model."""
    return [row["generated_by"]] if row["source"] in (OWN, stateservices.STATE) else [row["placed_by"]] if row["source"] in stateservices.PLACES else [row["generated_by"], row["placed_by"]]


def add(build: Build, rows: list[dict[str, Any]]) -> None:
    """The table of sources, when every source has given its rows, with the check that holds the marks."""
    build.add(SERVICE_TYPE_SOURCE if given(build) else replace(SERVICE_TYPE_SOURCE, sources=(DRAFTS,)), rows)
    build.check_none(MARKS_HELD_BY[KIND], [f"{r['service_type_id']} {r['source_id']}" for r in rows if r["review_status"] != "unreviewed" or not r["written_on"]
                                           or not all(by and by.get("model") and by.get("version") for by in _made(r))])


def _fields(build: Build, type_rows: list[dict[str, Any]]) -> None:
    """Put each service in its field. A service the lines name and this build does not have is left out: a build can be without the other source."""
    lines, found = drafts_of(build, FIELD), defaultdict(list)
    for x in lines:
        for service in x.get("service_types") or ():
            found[service].append(x.get("field_nb"))
    for r in type_rows:
        r["field"] = next(iter(found.get(r["part_of"] or r["id"], ())), None)
    if lines:
        build.check_none("services: every line that puts services in a field is marked as a draft", [str(x.get("id")) for x in lines if marking_faults(x) or not x.get("field_nb") or not x.get("service_types")])
        build.check_none("services: every service is in one field", [r["id"] for r in type_rows if not r["field"]] + [s for s, fields in found.items() if len(fields) > 1])


def merge(build: Build, type_rows: list[dict[str, Any]], basis_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Add what Regel-IDE's list has to the two lists, in place, and give the sources of every service so far."""
    own = [{"service_type_id": r["id"], "ordinal": 1, "source": OWN, "source_id": r["id"], "title": r["label"], "url": None, "reading": None, "under_law": None, "area": None, "duty": None,
            "purpose": None, "result": None, "recipients": [r["recipients"]] if r["recipients"] else [], "legal_basis_text": None, "local_level": None, "local_regulation_basis": None,
            "local_discretion": None, "basis_unsure": None, "kommuner_with_a_form": None, "generated_by": r["generated_by"], "written_on": r["drafted"], "placed_by": None, "placed_on": None,
            "link_class": r["link_class"], "review_status": r["review_status"]} for r in type_rows]
    for r in type_rows:
        r.update(part_of=None, purpose=None, result=None, kommuner_with_a_form=None)
    if not given(build):
        _fields(build, type_rows)
        return own
    lines, entries = drafts_of(build, KIND), {r["id"]: r for r in build.rows(regelidekommune.SERVICE.name)}
    types = {r["id"]: r for r in type_rows}
    faults = line_faults(lines, entries, set(types))
    build.check_none("services: every entry of another source is placed once, by a line of the drafts that says which model read it and when", faults)
    if faults:   # the build stops; the rest would only repeat it
        _fields(build, type_rows)
        return own
    as_of = json.loads(Path(build.input(REGELIDE).path).read_text("utf-8")).get("as_of")
    stated, forms = defaultdict(list), defaultdict(set)
    for b in sorted(build.rows(regelidekommune.BASIS.name), key=lambda b: (b["service_id"], b["ordinal"])):
        stated[b["service_id"]].append(b)
    for f in build.rows(regelidekommune.FORM.name):
        forms[f["service_id"]].add(f["kommune_code"])
    rows, with_a_form = list(own), defaultdict(set)
    for x in sorted(lines, key=lambda x: entries[x["source_id"]]["ordinal"]):
        entry, target = entries[x["source_id"]], x["service_type"]
        if x["reading"] != "in":
            types[target] = {"id": target, "label": entry["title"], "level": "kommune", "part_of": x["part_of"], "recipients": "; ".join(entry["recipients"]) or None, "purpose": entry["purpose"],
                             "result": entry["result"], "kostra_functions": [], "service_area_id": None, "reasoning_text_id": None, "grouping": None, "drafted": as_of, "proposed_by": "Regel-IDE",
                             "generated_by": REGELIDE_MADE_BY, "link_class": "curated", "review_status": x["review_status"]}
            type_rows.append(types[target])
        for part in x.get("covers", []):
            types[part]["part_of"] = target
        with_a_form[target] |= forms[x["source_id"]]
        rows.append({"service_type_id": target, "ordinal": 1 + sum(r["service_type_id"] == target for r in rows), "source": REGELIDE, "source_id": entry["id"], "title": entry["title"], "url": REGELIDE_PAGE,
                     "reading": x["reading"], **{k: entry[k] for k in ("under_law", "area", "duty", "purpose", "result", "recipients", "legal_basis_text", "local_level", "local_regulation_basis",
                                                                      "local_discretion", "basis_unsure", "kommuner_with_a_form")},
                     "generated_by": REGELIDE_MADE_BY, "written_on": as_of, "placed_by": x["generated_by"], "placed_on": x["written_on"], "link_class": "suggested", "review_status": x["review_status"]})
        have = {b["section_id"] or b["ref"] for b in basis_rows if b["service_type_id"] == target}
        last = max((b["ordinal"] for b in basis_rows if b["service_type_id"] == target), default=0)
        for b in stated[entry["id"]]:
            kind, _, dated = (b["document_id"] or "").partition(":")
            ref = f"{'LOV' if kind == 'law' else 'FOR'}-{dated} § {b['section_number']}" if dated and b["section_number"] else f"{b['eli']} {b['ref'] or ''}".strip()
            if (b["section_id"] or ref) in have:   # this project, or another entry of the source, has the section already
                continue
            have.add(b["section_id"] or ref)
            last += 1
            basis_rows.append({"service_type_id": target, "ordinal": last, "role": NAMED, "ref": ref, "section_id": b["section_id"], "document_id": b["document_id"], "in_build": b["in_build"], "source": REGELIDE})
    counts = Counter(b["service_type_id"] for b in basis_rows), Counter(b["service_type_id"] for b in basis_rows if b["in_build"])
    for r in type_rows:
        r.update(legal_bases=counts[0][r["id"]], legal_bases_in_build=counts[1][r["id"]], kommuner_with_a_form=len(with_a_form[r["id"]]) if r["id"] in with_a_form else None)
    _fields(build, type_rows)
    build.check_none("services: a part is part of a service that is no part itself", [r["id"] for r in type_rows if r["part_of"] and (r["part_of"] not in types or types[r["part_of"]]["part_of"])])
    build.notes["service_sources"] = {
        "services": len(type_rows), "by_reading": dict(sorted(Counter(x["reading"] for x in lines).items())), "parts": sum(bool(r["part_of"]) for r in type_rows),
        "services_with_two_sources": sum(len({r["source"] for r in rows if r["service_type_id"] == t}) > 1 for t in types), "services_with_a_form": sum(bool(k) for k in with_a_form.values()),
        "sections_only_another_source_names": sum(b["source"] == REGELIDE for b in basis_rows), "reviewed": 0}
    return rows
