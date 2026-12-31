"""Regel-IDE's list of kommune services, and the kommuner's own forms for them (issue #866).

The connector ``python -m public_services regelide-kommune`` reads the list at a pinned commit. This step sets each section address
on the section of this build it names, by the same exact rule as ``regelide.place``, and keeps the forms per kommune.

- **It is a machine's work.** AI made the list and AI checked samples of it. Every service and every form is ``suggested`` and
  ``unreviewed``, says what made it, and a hard check holds it there. The list does not name the model.
- **These tables hold the list as its source has it.** The reader meets it in the one list of services: ``steps/servicesources.py``, which
  runs after this, adds each entry to ``service_type``. That two entries name the same section does not say that they are the same
  service; a line of the drafts says so, for each entry.
- **A kommune without a form is not said to lack one.** The forms are those Regel-IDE found on the kommune's own site.
- **Regel-IDE's own measures** of its samples are a table, so that the page quotes them from the source.
"""

from __future__ import annotations

import hashlib
import json
import re
import urllib.parse
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..build import Build
from ..tables import Column, Table
from .regelide import NOT_MAPPED, place

INPUT = "regelide_kommune"
SOURCE, LICENCE, ATTRIBUTION = "regel-ide-kommune, read by public_services", "NLOD-2.0", "Kilde: Regel-IDE, kommunetjenester"
COVERS = "the pinned commit and the sha256 of the files read, and the service and form records"
LICENCE_STATED = "NLOD 2.0 (https://data.norge.no/nlod/no/2.0)"
LEVELS = ("nasjonalt_lik", "lokalt_skjonn", "lokal_forskrift_mulig", "lokal_forskrift_pakrevd")
_MARKS = (
    Column("generated_by", nullable=False, description="what made the entry, as the list states it"),
    Column("link_class", nullable=False, description="suggested on every row"),
    Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
)

SERVICE = Table(
    name="regelide_kommune_service", sources=(INPUT,),
    description="A service or decision a kommune gives, as Regel-IDE's list has it: made by AI, samples checked by AI, not by a lawyer and not a public body's register.",
    key=("id",),
    columns=(
        Column("id", nullable=False, description="service:regelide-kommune:{the list's identifier}"),
        Column("ordinal", "integer", nullable=False, description="its place in the list"),
        Column("under_law", "boolean", nullable=False, description="false for the kinds kommuner have forms for without a law behind, such as a grant of their own"),
        Column("title", nullable=False), Column("area", description="the field the list puts it in"),
        Column("duty", description="duty or power, as the list reads the law"),
        Column("purpose", description="written by AI"), Column("result", description="what the user gets, written by AI"),
        Column("recipients", "json", nullable=False), Column("legal_basis_text", description="the legal basis in the list's own words"),
        Column("local_level", description="how far it can differ between kommuner, as AI reads the law: " + ", ".join(LEVELS)),
        Column("local_regulation_basis", description="where the law lets the kommune make a local regulation on it, in the list's own words"),
        Column("local_discretion", description="what the kommune decides itself, written by AI"),
        Column("basis_unsure", "boolean", nullable=False, description="the list says itself that the legal basis is uncertain"),
        Column("kommuner_with_a_form", "integer", nullable=False, description="kommuner Regel-IDE found a form for it at; the others are not said to lack one"),
        *_MARKS))

BASIS = Table(
    name="regelide_kommune_service_basis", sources=(INPUT,),
    description="One section address (Lovdata ELI) Regel-IDE's list states for a kommune service, set on a section of this build where it maps exactly.",
    key=("service_id", "eli"), indexes=(("section_id", "service_id"),),
    columns=(
        Column("service_id", nullable=False), Column("ordinal", "integer", nullable=False, description="its place among the service's legal bases"), Column("eli", nullable=False, description="the address as the list states it"),
        Column("ref", description="the list's name for it, such as '§ 10'"),
        Column("document_id", description="the document of this build whose ELI is the address's document part"),
        Column("section_number", description="the number after § in the address"),
        Column("section_id", description="the one section of the document with that number; empty when not mapped"),
        Column("in_build", "boolean", nullable=False),
        Column("not_mapped", description="why it is not set on a section: " + ", ".join(NOT_MAPPED))))

FORM = Table(
    name="regelide_kommune_form", sources=(INPUT,),
    description="A form Regel-IDE found on a kommune's own site, tied by AI to a service in its list.",
    key=("kommune_code", "service_id", "ordinal"), indexes=(("service_id", "kommune_code"),),
    columns=(
        Column("kommune_code", nullable=False), Column("service_id", nullable=False), Column("ordinal", "integer", nullable=False),
        Column("name", nullable=False, description="the name of the form, as the link on the site has it"), Column("url", nullable=False),
        Column("link_class", nullable=False, description="suggested on every row"), Column("review_status", nullable=False, description="unreviewed on every row")))

MEASURE = Table(
    name="regelide_kommune_measure", sources=(INPUT,),
    description="How often Regel-IDE's list was right in the samples it drew itself, read by two AI agents. Its own figures, not measured again here.",
    key=("what",),
    columns=(Column("what", nullable=False, description="legal_basis, local_level, purpose_and_result or form"), Column("ordinal", "integer", nullable=False), Column("right", "integer", nullable=False),
             Column("drawn", "integer", nullable=False), Column("measured_on", description="empty where the list gives no date")))

TABLES = (SERVICE, BASIS, FORM, MEASURE)


def _decoded(text: str) -> str:
    for _ in range(3):   # an address inside an address is encoded once more
        text = urllib.parse.unquote(text)
    return text


def _lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def _files(manifest: str | Path) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    path = Path(manifest)
    return json.loads(path.read_text("utf-8")), _lines(path.parent / "regelide_kommune_services.jsonl"), _lines(path.parent / "regelide_kommune_forms.jsonl")


def records_sha256(manifest: str | Path) -> str:
    """A checksum of what was read, not of when."""
    pinned, services, forms = _files(manifest)
    digest = hashlib.sha256(json.dumps({k: pinned.get(k) for k in ("commit", "files_sha256", "measured")}, sort_keys=True).encode("utf-8") + b"\n")
    for record in services + forms:
        digest.update(json.dumps(record, sort_keys=True, ensure_ascii=False).encode("utf-8") + b"\n")
    return digest.hexdigest()


def run(build: Build, options: Mapping[str, Any]) -> None:
    pinned, services, forms = _files(build.input(INPUT).path)
    build.state(INPUT, as_of=pinned.get("as_of"))
    documents = {r["eli"]: r["id"] for r in build.rows("document") if r.get("eli")}
    sections: dict[tuple[str, str], list[str]] = {}
    for row in build.rows("section"):
        sections.setdefault((row["document_id"], row["number"]), []).append(row["id"])
    marks = {"link_class": "suggested", "review_status": "unreviewed"}
    made_by = f"Regel-IDE, kommunetjenester, {pinned.get('as_of') or 'no date stated'}: made by AI, samples checked by AI; the list does not name the model"
    kommuner = Counter(service for service, _ in {(f["service_id"], f["kommune_code"]) for f in forms})
    bases = {}
    for s in services:
        for n, b in enumerate(s["legal_bases"], start=1):
            bases.setdefault((s["id"], b["eli"]), {"service_id": s["id"], "ordinal": n, "eli": b["eli"], "ref": b.get("label"), **place(b["eli"], documents, sections)})
    basis_rows = [dict(b, in_build=b["section_id"] is not None) for b in bases.values()]
    service_rows = [{**{k: v for k, v in s.items() if k != "legal_bases"}, "kommuner_with_a_form": kommuner[s["id"]], "generated_by": made_by, **marks} for s in services]
    build.add(SERVICE, service_rows)
    build.add(BASIS, basis_rows)
    build.add(FORM, [{**f, **marks} for f in forms])
    build.add(MEASURE, [dict(m, ordinal=n) for n, m in enumerate(pinned.get("measured") or [], start=1)])

    known = {s["id"] for s in services}
    build.check("regelide kommune: the connector's run passed its own checks", pinned.get("ok") is True, f"failures: {pinned.get('failures')}")
    build.check("regelide kommune: the list states NLOD 2.0", pinned.get("licence_stated") == LICENCE_STATED, str(pinned.get("licence_stated")))
    build.check("regelide kommune: the list is read at a pinned commit", bool(re.fullmatch(r"[0-9a-f]{40}", str(pinned.get("commit")))), str(pinned.get("commit")))
    build.check("regelide kommune: every record the connector wrote is here", len(services) == pinned.get("services", 0) + pinned.get("services_without_a_law", 0) and len(forms) == pinned.get("forms"),
                f"{len(services)} services and {len(forms)} forms")
    build.check_none("regelide kommune: every service is suggested, unreviewed and says what made it",
                     [r["id"] for r in service_rows if (r["link_class"], r["review_status"]) != ("suggested", "unreviewed") or not r["generated_by"]])
    build.check_none("regelide kommune: every form belongs to a service in the list", [f["url"] for f in forms if f["service_id"] not in known])
    build.check_none("regelide kommune: every form has an address on the web", [f["url"] for f in forms if not re.match(r"https?://[^\s@/]+(?:[/?#]|$)", f["url"])])
    # The address is not repeated in the message: a build's log is read by more people than the file (AGENTS.md rule 3).
    build.check_none("regelide kommune: no form's address or name holds an e-mail address, not even one written in code", [f"{f['kommune_code']}: {f['service_id']}" for f in forms if "@" in _decoded(f["url"] + " " + f["name"])])
    build.check_none("regelide kommune: a basis is either set on a section or says why not", [b["eli"] for b in basis_rows if b["in_build"] == (b["not_mapped"] is not None)])
    not_mapped = sorted({(b["eli"], b["not_mapped"]) for b in basis_rows if b["not_mapped"]})
    build.notes["regelide_kommune"] = {
        "commit": pinned.get("commit"), "files_sha256": pinned.get("files_sha256"), "services": pinned.get("services"), "services_without_a_law": pinned.get("services_without_a_law"),
        "forms": len(forms), "kommuner_with_a_form": len({f["kommune_code"] for f in forms}), "legal_bases": len(basis_rows), "legal_bases_on_a_section": sum(b["in_build"] for b in basis_rows),
        "not_mapped": [{"eli": eli, "reason": reason} for eli, reason in not_mapped], "sections_with_a_service": len({b["section_id"] for b in basis_rows if b["section_id"]}),
        "what_is_not_here": "the local rules in the same list (the packs of Norsk Lovtidend avd. II are read instead); review by a person"}
