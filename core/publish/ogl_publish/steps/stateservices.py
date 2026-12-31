"""The state's own services on the one list of services (issue #866).

The owner on 27 December 2026 wanted one overview made from several sources, and asked for the services of the ministries on it. A line
of kind ``state_service`` in the file of drafts is one service of a state body, as a language model read it on the body's own page: what
it is called, who it is for, what the user gets, and the sections of law it rests on. The step puts it in ``service_type`` with the level
``stat``, and what only a state service has (the body, its ministry, how well each section fits) in ``service_type_state``.

A service a kommune provides may stand on a state body's page too, such as økonomisk sosialhjelp at Nav. Its line has the reading ``in``:
the page becomes one more source of the service that is on the list already, and no second service is made.

**Which services are here.** The first lines are the services a language model took to be the most used, by a rule it was given. There are
no figures for use behind the choice, and the portal says so.

**The words of the section are held against tonight's law.** Each line quotes the words a section was chosen for. When they are no longer
there, the law has changed since it was read: the section is left out and counted, and nobody sees a link that no longer holds. A section
that applies only from a later day, or no longer applies, on the day of Lovdata's file is left out in the same way.

**The ministry** is the one Enhetsregisteret has above the body (``core/publish/sources/public_bodies.jsonl``, from ``scripts/public_bodies.py``).
A body the register has under no ministry, such as the courts, gets none.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ogl_ontology.services import basis_document

from ..build import Build
from ..modeltext import Sources, marking_faults
from ..tables import Column, Table
from . import publishedguidance
from .modeltext import INPUT as DRAFTS, MARKS_HELD_BY, drafts_of

KIND, TABLE_NAME, LEVEL = "state_service", "service_type_state", "stat"
STATE = "state"   # where the service, or a section of it, comes from: this project's reading of the state bodies' own pages
BODIES, BODIES_FILE = "public_bodies", Path(__file__).resolve().parents[2] / "sources" / "public_bodies.jsonl"
BODIES_ATTRIBUTION = "Kilde: Brønnøysundregistrene, Enhetsregisteret."
PLACES = ("own_page", "catalogue_service", "form", "tilskudd_no", "regelide")   # where the model found the service
OFFERS = ("benefit", "permit", "duty", "complaint", "register", "facility", "other")
FITS = ("whole", "part")
FEW_GONE = 10
_ITEM = re.compile(r"^(?:[a-zæøå]{1,2}|\d{1,2})[.)]\s+|^[-–]\s+", re.MULTILINE)   # the letter or number an item of a list begins with
FIELDS = {"id", "kind", "written_on", "generated_by", "review_status", "service_type", "reading", "label_nb", "recipients_nb", "result_nb", "body", "offer", "field_nb", "read", "sources", "legal_basis", "why_none"}

SERVICE_TYPE_STATE = Table(
    name=TABLE_NAME, sources=(DRAFTS, BODIES),
    description="What only a service of the state has: the body, its ministry, and how well each section fits. Written by a language model from the body's own page; not reviewed by anyone.",
    key=("service_type_id",), indexes=(("ministry", "service_type_id"),),
    columns=(
        Column("service_type_id", nullable=False), Column("body", nullable=False, description="the state body that has the service on its page"),
        Column("ministry", description="the ministry Enhetsregisteret has above the body; empty when it has none"),
        Column("ministry_source", "json", description="the unit that was looked up in Enhetsregisteret: unit, url and read_on"),
        Column("offer", nullable=False, description=", ".join(OFFERS) + ": the kind of service, as the model read it"),
        Column("read", nullable=False, description="page: the model read the body's page; title: it read only the title of the page"),
        Column("fits", "json", nullable=False, description="for each section of the service: ref, fit (whole or part), fit_note (what it does not cover) and checked_by, the model that checked the reading"),
        Column("why_none", description="why no section was found, in the model's words; empty when there is one"),
        Column("left_out", "json", nullable=False, description="sections not shown: ref and reason (quote_not_in_section, not_yet or no_longer)"),
        Column("generated_by", "json", nullable=False, description="the model that wrote the line: model and version"), Column("written_on", nullable=False, description="the day it did (YYYY-MM-DD)"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))


TABLES = (SERVICE_TYPE_STATE,)


@dataclass
class Found:
    """What the lines add to the tables of services."""

    types: list[dict[str, Any]] = field(default_factory=list)
    bases: list[dict[str, Any]] = field(default_factory=list)
    sources: list[dict[str, Any]] = field(default_factory=list)
    state: list[dict[str, Any]] = field(default_factory=list)


def _plain(text: str | None) -> str:
    return "".join((text or "").split())


def _says(text: str | None, quote: str) -> bool:
    """Whether the section has the words, spaces apart. Lovdata's file has the letter of an item of a list ("a.") as a mark and not as text, so the quote may be without it."""
    return any(_plain(quote) in _plain(t) for t in (text, _ITEM.sub("", text or "")))


def tie_is_short(tie: Mapping[str, Any], line: Mapping[str, Any], roles: Iterable[str]) -> bool:
    """Whether a tie to a section lacks something the page says of it: its quote, how it fits, and the check by another model than the one that found it."""
    checked = (tie["checked_by"] or {}).get("model")
    return (tie["role"] not in roles or tie["fit"] not in FITS or (tie["fit"] == "part") != bool(tie["fit_note"]) or not tie["quote"]
            or not checked or checked == line["generated_by"]["model"])


def line_faults(lines: Iterable[Mapping[str, Any]], known: set[str], roles: Iterable[str]) -> list[tuple[str, str]]:
    """What is wrong with the lines, each with its id. ``known``: the services on the list before these."""
    faults, seen, roles = [], Counter(), tuple(roles)
    for x in lines:
        name = str(x.get("id"))
        if marking_faults(x) or set(x) != FIELDS:
            faults.append((name, "the line is not made or marked as it must be"))
            continue
        seen[name] += 1
        seen[x["service_type"]] += x["reading"] == "own"
        if x["reading"] == "in":
            if x["service_type"] not in known or x["legal_basis"]:
                faults.append((name, "it is said to be a service that is not on the list, or brings sections of its own"))
        elif x["reading"] != "own" or not x["service_type"].startswith("service_type:stat-") or x["service_type"] in known:
            faults.append((name, "the service has no id of its own"))
        if not all(x[k] for k in ("label_nb", "body", "field_nb", "sources")) or x["offer"] not in OFFERS or x["read"] not in ("page", "title"):
            faults.append((name, "a word the page needs is missing or unknown"))
        if any(s["source"] not in PLACES or not s["title"] or not str(s["url"]).startswith("https://") for s in x["sources"]):
            faults.append((name, "a source has no title or address"))
        if any(tie_is_short(b, x, roles) for b in x["legal_basis"]):
            faults.append((name, "a section has no quote, no check by another model, or does not say how it fits"))
        if x["reading"] == "own" and bool(x["legal_basis"]) == bool(x["why_none"]):
            faults.append((name, "it must have a section, or say why it has none"))
    return faults + [(name, "it is there twice") for name, n in seen.items() if n > 1]


def source_row(service: str, ordinal: int, line: Mapping[str, Any], **said: Any) -> dict[str, Any]:
    empty = dict.fromkeys(("url", "reading", "under_law", "area", "duty", "purpose", "result", "legal_basis_text", "local_level", "local_regulation_basis", "local_discretion", "basis_unsure",
                           "kommuner_with_a_form", "generated_by", "placed_by", "placed_on"))
    return {"service_type_id": service, "ordinal": ordinal, **empty, "recipients": [], "written_on": line["written_on"], "review_status": line["review_status"], **said}


def held_sections(line: Mapping[str, Any], at: Sources, source: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """The sections of a line that hold in this build's law, how well each fits, and those left out with the reason."""
    service, rows, fits, left_out = line["service_type"], [], [], []
    for b in line["legal_basis"]:
        document, number = basis_document(b["ref"])
        keys = at.at(document, number)
        day = at.documents[document]["in_force_as_of"] if document in at.documents else None
        section = next((k for k in keys if _says(at.sections[k]["text"], b["quote"])), None)
        reason = ("not_yet" if day and b["valid_from"] and b["valid_from"] > day else "no_longer" if day and b["valid_to"] and b["valid_to"] < day
                  else "quote_not_in_section" if keys and section is None else None)
        if reason:
            left_out.append({"ref": b["ref"], "reason": reason})
            continue
        if any(section and r["section_id"] == section for r in rows):
            continue
        rows.append({"service_type_id": service, "ordinal": len(rows) + 1, "role": b["role"], "ref": b["ref"], "section_id": section, "document_id": document, "in_build": section is not None, "source": source})
        fits.append({k: b[k] for k in ("ref", "fit", "fit_note", "checked_by")})
    return rows, fits, left_out


def many_gone(build: Build, name: str, rows: Iterable[Mapping[str, Any]]) -> None:
    """A law that is changed takes its words away. Many gone at once is not changed laws but a file read wrongly."""
    rows = list(rows)
    gone = sum(x["reason"] == "quote_not_in_section" for r in rows for x in r["left_out"])
    build.check(f"{name}: the words the sections were chosen for stand in this build's law", gone <= max(FEW_GONE, sum(len(r["fits"]) for r in rows) // 5), f"{gone} are not there; at most a fifth, or {FEW_GONE}")


def read(build: Build, known: set[str], roles: Iterable[str], at: Sources) -> Found:
    """What the lines add. Nothing is added to the build here but the table only they have, so that the list is put together in one place."""
    lines, found = drafts_of(build, KIND), Found()
    if not lines:
        return found
    faults = line_faults(lines, known, roles)
    build.check_none("state services: every line is marked, stands once, and has a page, a body and its sections or the reason for none", faults)
    if faults:   # the build stops
        return found
    bodies = {r["body"]: r for r in publishedguidance.rows_of(BODIES_FILE)}
    for x in sorted(lines, key=lambda x: x["service_type"]):
        service, by = x["service_type"], x["generated_by"]
        places = [source_row(service, n, x, source=s["source"], source_id=s["source_id"], title=s["title"], url=s["url"], reading=x["reading"], placed_by=by, placed_on=x["written_on"], link_class="suggested")
                  for n, s in enumerate(x["sources"], start=2 if x["reading"] == "own" else 101)]   # after what the list had from before
        found.sources += places
        if x["reading"] == "in":
            continue
        found.sources.append(source_row(service, 1, x, source=STATE, source_id=service, title=x["label_nb"], recipients=[x["recipients_nb"]] if x["recipients_nb"] else [], generated_by=by, link_class="curated"))
        rows, fits, left_out = held_sections(x, at, STATE)
        body = bodies.get(x["body"])
        found.bases += rows
        found.types.append({
            "id": service, "label": x["label_nb"], "level": LEVEL, "field": x["field_nb"], "part_of": None, "recipients": x["recipients_nb"], "purpose": None, "result": x["result_nb"],
            "kostra_functions": [], "service_area_id": None, "reasoning_text_id": None, "grouping": None, "drafted": x["written_on"], "proposed_by": "AI session", "generated_by": by, "kommuner_with_a_form": None,
            "legal_bases": len(rows), "legal_bases_in_build": sum(r["in_build"] for r in rows), "link_class": "curated", "review_status": x["review_status"]})
        found.state.append({
            "service_type_id": service, "body": x["body"], "ministry": body and body["ministry"], "ministry_source": body and {"unit": body["asked_for"] or x["body"], "url": body["url"], "read_on": body["read_on"]},
            "offer": x["offer"], "read": x["read"], "fits": fits, "why_none": x["why_none"], "left_out": left_out, "generated_by": by, "written_on": x["written_on"], "review_status": x["review_status"]})
    build.add(SERVICE_TYPE_STATE, found.state)
    build.check_none(MARKS_HELD_BY[TABLE_NAME], [r["service_type_id"] for r in found.state if r["review_status"] != "unreviewed" or not r["written_on"] or not all(r["generated_by"].get(k) for k in ("model", "version"))])
    gone = Counter(x["reason"] for r in found.state for x in r["left_out"])
    many_gone(build, "state services", found.state)
    build.notes["state_services"] = {
        "services": len(found.types), "also_on_a_state_page": sum(x["reading"] == "in" for x in lines), "bodies": len({r["body"] for r in found.state}), "by_ministry": [list(n) for n in sorted(Counter(r["ministry"] or "none" for r in found.state).items())],
        "sections": len(found.bases), "sections_not_in_build": sum(not b["in_build"] for b in found.bases), "sections_left_out": dict(sorted(gone.items())), "without_a_section": sum(not r["fits"] for r in found.state), "reviewed": 0}
    return found
