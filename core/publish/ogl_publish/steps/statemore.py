"""The rest of the state's services that were found, each with the sections of law a second reading found for it (issue #866).

``steps/stateservices.py`` has the services a language model took to be the most used, each with the sections it rests on. A line of kind
``state_service_more`` in the same file of drafts is one of the others: what it is called, who it is for, what the user gets, which body has
it, and where it was found. They are on the same list in the portal, under the body that has them, and lead to the body's own page.

A line of kind ``state_service_basis`` has what a reading of the law found for one of them (``service``): the sections, each with the words it
was chosen for, or why there is none (``why_none``, and its kind in ``none_kind``). The words are looked up in the law of the build, as in
``steps/stateservices.py``. That none was found never says that a service has no legal basis, and where no such line is there, nobody has looked.

A line can say that the service is one the list has from before, because a kommune provides it (``service_type``). It then
leads there, and is not counted once more.

``read`` says how much the model saw: the page, only its title, or only an entry in a public register.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any

from ..build import Build
from ..modeltext import Sources, marking_faults
from ..tables import Column, Table
from . import publishedguidance
from .modeltext import INPUT as DRAFTS, MARKS_HELD_BY, drafts_of
from .services import ROLES
from .stateservices import BODIES, BODIES_FILE, FITS, OFFERS as FIRST_OFFERS, PLACES, STATE, held_sections, many_gone, tie_is_short

KIND, TABLE_NAME, BASIS = "state_service_more", "state_service_more", "state_service_basis"
OFFERS, READS = (*FIRST_OFFERS, "grant", "advice"), ("page", "title", "register")
FIELDS = {"id", "kind", "written_on", "generated_by", "review_status", "label_nb", "recipients_nb", "result_nb", "body", "offer", "read", "service_type", "sources"}
BASIS_FIELDS = {"id", "kind", "written_on", "generated_by", "review_status", "service", "field_nb", "legal_basis", "why_none", "none_kind", "funding_said"}
NONE_KINDS = ("information", "budget", "agreement", "eu", "other")

STATE_SERVICE_MORE = Table(
    name=TABLE_NAME, sources=(DRAFTS, BODIES),
    description="A service of a state body beside those in service_type, with the sections of law found for it. Written by a language model from the body's own page or a public register, and from the law; not reviewed by anyone.",
    key=("id",), indexes=(("ministry", "body"),),
    columns=(
        Column("id", nullable=False), Column("label", nullable=False), Column("recipients", description="who it is for, in the model's words"), Column("result", description="what the user gets, in the model's words"),
        Column("body", nullable=False, description="the state body that has the service"), Column("ministry", description="the ministry Enhetsregisteret has above the body; empty when it has none"),
        Column("ministry_source", "json", description="the unit that was looked up in Enhetsregisteret: unit, url and read_on"),
        Column("offer", nullable=False, description=", ".join(OFFERS) + ": the kind of service, as the model read it"),
        Column("read", nullable=False, description="page: the model read the body's page; title: only the title of the page; register: only an entry in a public register"),
        Column("service_type_id", description="the service on the list from before that this is, as the model read it; empty for the others"),
        Column("sources", "json", nullable=False, description="where it was found: source, source_id, title and url"),
        Column("field", description="the life event a reader looks for it under; empty when no section has been looked for"),
        Column("legal_basis", "json", nullable=False, description="the sections found: ref, role, section_id, document_id, in_build, fit (whole or part), fit_note (what it does not cover) and checked_by, the model that checked the tie"),
        Column("why_none", description="why no section was found, in the model's words"), Column("none_kind", description=", ".join(NONE_KINDS) + ": the kind of reason, as the model read it"),
        Column("funding_said", description="the chapter of the state budget tilskudd.no states for a grant"),
        Column("left_out", "json", nullable=False, description="sections not shown: ref and reason (quote_not_in_section, not_yet or no_longer)"),
        Column("basis_by", "json", description="the model that looked for the sections: model and version; empty when no one has looked"), Column("basis_on", description="the day it did (YYYY-MM-DD)"),
        Column("generated_by", "json", nullable=False, description="the model that wrote the line: model and version"), Column("written_on", nullable=False, description="the day it did (YYYY-MM-DD)"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))

TABLES = (STATE_SERVICE_MORE,)


def line_faults(lines: Iterable[Mapping[str, Any]], known: set[str]) -> list[tuple[str, str]]:
    """What is wrong with the lines, each with its id. ``known``: the ids of the services on the list."""
    faults, seen, named = [], Counter(), Counter()
    for x in lines:
        name = str(x.get("id"))
        if marking_faults(x) or set(x) != FIELDS:
            faults.append((name, "the line is not made or marked as it must be"))
            continue
        seen[name] += 1
        named[name, x["label_nb"], x["body"]] += 1
        if not name.startswith("state-more-") or not all(x[k] for k in ("label_nb", "body", "sources")) or x["offer"] not in OFFERS or x["read"] not in READS:
            faults.append((name, "a word the page needs is missing or unknown"))
        if any(s["source"] not in PLACES or not s["title"] or not str(s["url"]).startswith("https://") for s in x["sources"]):
            faults.append((name, "a source has no title or address"))
        if (x["read"] == "register") == any(s["source"] == "own_page" for s in x["sources"]):
            faults.append((name, "what was read does not agree with where it was found"))
        if x["service_type"] and x["service_type"] not in known:
            faults.append((name, "it is said to be a service that is not on the list"))
        if f"service_type:stat-{name.removeprefix('state-more-')}" in known:
            faults.append((name, "the service is on the list with its sections already"))
    twice = Counter((label.casefold(), body) for _, label, body in named)
    return faults + [(name, "it is there twice") for name, n in seen.items() if n > 1] + [(label, "the body has it twice") for (label, _), n in twice.items() if n > 1]


def basis_faults(lines: Iterable[Mapping[str, Any]], services: set[str], roles: Iterable[str]) -> list[tuple[str, str]]:
    """What is wrong with the lines that say what a reading of the law found. ``services``: the ids of the services they may be about."""
    faults, seen, roles = [], Counter(), tuple(roles)
    for x in lines:
        name = str(x.get("id"))
        if marking_faults(x) or set(x) != BASIS_FIELDS:
            faults.append((name, "the line is not made or marked as it must be"))
            continue
        seen[x["service"]] += 1
        if x["service"] not in services:
            faults.append((name, "it is about a service that is not among these"))
        if not x["field_nb"]:
            faults.append((name, "a word the page needs is missing or unknown"))
        if any(tie_is_short(b, x, roles) for b in x["legal_basis"]):
            faults.append((name, "a section has no quote, no check by another model, or does not say how it fits"))
        if bool(x["legal_basis"]) == bool(x["why_none"]) or bool(x["why_none"]) != (x["none_kind"] in NONE_KINDS):
            faults.append((name, "it must have a section, or say why it has none"))
    return faults + [(name, "it is there twice") for name, n in seen.items() if n > 1]


def run(build: Build, options: Mapping[str, Any]) -> None:
    lines = drafts_of(build, KIND)
    if not lines:
        return
    faults = line_faults(lines, {r["id"] for r in build.rows("service_type")})
    build.check_none("more state services: every line is marked, stands once, and has a page and a body", faults)
    if faults:   # the build stops
        return
    found = drafts_of(build, BASIS)
    faults = basis_faults(found, {x["id"] for x in lines if not x["service_type"]}, ROLES)
    build.check_none("more state services: every reading of the law is marked, stands once, and has its sections or the reason for none", faults)
    if faults:
        return
    law, of = Sources.of(build.rows("document"), build.rows("section")) if found else None, {x["service"]: x for x in found}
    bodies = {r["body"]: r for r in publishedguidance.rows_of(BODIES_FILE)}
    rows = []
    for x in sorted(lines, key=lambda x: x["id"]):
        body, read = bodies.get(x["body"]), of.get(x["id"])
        bases, fits, left_out = held_sections({**read, "service_type": x["id"]}, law, STATE) if read else ([], [], [])
        rows.append({"id": x["id"], "label": x["label_nb"], "recipients": x["recipients_nb"] or None, "result": x["result_nb"] or None, "body": x["body"], "ministry": body and body["ministry"],
                     "ministry_source": body and {"unit": body["asked_for"] or x["body"], "url": body["url"], "read_on": body["read_on"]}, "offer": x["offer"], "read": x["read"], "service_type_id": x["service_type"],
                     "sources": x["sources"], "field": read and read["field_nb"], "legal_basis": [{**{k: b[k] for k in ("ref", "role", "section_id", "document_id", "in_build")}, **{k: f[k] for k in ("fit", "fit_note", "checked_by")}} for b, f in zip(bases, fits)],
                     "why_none": read and read["why_none"], "none_kind": read and read["none_kind"], "funding_said": read and read["funding_said"], "left_out": left_out, "basis_by": read and read["generated_by"], "basis_on": read and read["written_on"], "generated_by": x["generated_by"], "written_on": x["written_on"], "review_status": x["review_status"]})
    build.add(STATE_SERVICE_MORE, rows)
    build.check_none(MARKS_HELD_BY[TABLE_NAME], [r["id"] for r in rows if r["review_status"] != "unreviewed" or not r["written_on"] or not all(r["generated_by"].get(k) for k in ("model", "version"))])
    many_gone(build, "more state services", [{**r, "fits": r["legal_basis"]} for r in rows])
    build.notes["state_services_more"] = {"services": len(rows), "with_a_section": sum(bool(r["legal_basis"]) for r in rows), "sections": sum(len(r["legal_basis"]) for r in rows), "sections_not_in_build": sum(not b["in_build"] for r in rows for b in r["legal_basis"]),
                                          "sections_left_out": dict(sorted(Counter(x["reason"] for r in rows for x in r["left_out"]).items())), "without_a_section_by_reason": dict(sorted(Counter(r["none_kind"] for r in rows if r["none_kind"]).items())), "on_the_list_from_before": sum(bool(r["service_type_id"]) for r in rows), "bodies": len({r["body"] for r in rows}),
                                          "read": dict(sorted(Counter(r["read"] for r in rows).items())), "bodies_without_a_ministry": sorted({r["body"] for r in rows if not r["ministry"]}), "reviewed": 0}
