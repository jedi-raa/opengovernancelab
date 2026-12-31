"""EU acts on their way to Norway: adopted by the EU, marked as relevant for the EEA, and not named by any Norwegian document yet (issue #577).

The connector ``eurlex`` reads the EU acts of the last three years from the Publications Office. This step puts them beside the EU acts that Lovdata's
packs link (``steps/euacts.py``) and keeps those that say something to a Norwegian reader:

- the new act **amends or repeals an EU act that a Norwegian law or regulation says it carries out**: then ``documents`` names those documents; or
- it is **adopted by the European Parliament and the Council**, which is how the EU makes its laws. The rest are the Commission's detailed rules.

**Two states.** ``no_decision``: none of the EEA Joint Committee's decisions we have found names the act. ``decision``: at least one does, and no
Norwegian document names the act. A decision that names an act does not always take it in, and decisions are published months after they are made,
so neither state says whether the act is part of the EEA Agreement.

**What this leaves out**, and counts: an act a Norwegian document already names; an act whose last day has passed; and the Commission's rules that
change nothing a Norwegian document says it carries out. An act can matter to a rule here though the document does not say that it carries the EU act out.

That a document is touched is this project's own joining of three statements, and ``unreviewed`` on every row. It is not said that the document must
be changed: many regulations take in later amendments as they stand.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from ..build import Build
from ..tables import Column, Table

INPUT = "eu_new_acts"
COVERS = "the records, in the file's order, without the time of the fetch"
FEWEST = 1500
STATES = ("no_decision", "decision")
KINDS = {"regulation": "forordning", "directive": "direktiv", "decision": "beslutning", "recommendation": "anbefaling"}
OPENS = re.compile(r"^(?:(?:Commission|Council)\s+)?(?P<way>Implementing|Delegated)?\s*(?:Regulation|Directive|Decision|Recommendation)\b.*?\bof\s+\d{1,2}(?:st)?\s+[A-Z][a-z]+\s+\d{4}[,;]?\s+(?P<subject>\S.*)$", re.S)
EEA_MARK = re.compile(r"\s*\(?Texts? with EEA[ -]relevance\.?\)?", re.I)

EU_CHANGE = Table(
    name="eu_change", sources=(INPUT, "laws_pack", "regulations_pack"),
    description="An EU act of the last three years, marked as relevant for the EEA, that no Norwegian law or regulation names, and what it changes that one carries out.",
    key=("celex",), indexes=(("state", "celex"),),
    columns=(
        Column("celex", nullable=False, description="the act's number at EUR-Lex"),
        Column("state", nullable=False, description=", ".join(STATES) + ": whether a decision of the EEA Joint Committee we have found names it"),
        Column("designation", nullable=False, description="kind and number in Norwegian, made from the act's number and the first words of its title"),
        Column("subject", description="what the English title says after its day; null when the title does not follow the pattern"),
        Column("title", nullable=False, description="the title in English, as the EU has it"),
        Column("kind", nullable=False), Column("adopted", nullable=False), Column("end_of_validity", description="the act's last day, when it has one"),
        Column("by_parliament_and_council", "boolean", nullable=False),
        Column("url", nullable=False), Column("changes", "json", nullable=False, description="celex and how (amends, repeals), for the acts a Norwegian document carries out, each with those documents"),
        Column("documents", "json", nullable=False, description="the Norwegian documents that say they carry out an act this one changes"),
        Column("decisions", "json", nullable=False, description="the Joint Committee's decisions that name the act: celex, decided, title, url"),
        Column("may_concern_kommuner", "boolean", nullable=False, description="one of those documents has a section that may put a duty on a kommune (duty_candidate)"),
        Column("review_status", nullable=False, description="unreviewed on every row"),
    ))
TABLES = (EU_CHANGE,)


def number_of(act: str) -> str:
    """An act's number as EUR-Lex has it, from a link in Lovdata's packs: "32019r0628*" and "32019r0628r(01)" are both 32019R0628."""
    return re.sub(r"(?<=\d|\))R\(\d+\)$", "", act.strip().rstrip("*").upper())


def named(title: str, kind: str, celex: str) -> tuple[str, str | None]:
    """("Delegert forordning (EU) 2024/1689", what it is about). The number is the CELEX number's own: since 2015 the two are the same."""
    parts, word = OPENS.match(title), KINDS.get(kind, "rettsakt")
    way = {"Implementing": "Gjennomførings" + word, "Delegated": "Delegert " + word}.get((parts and parts["way"]) or "", word.capitalize())
    subject = EEA_MARK.sub("", parts["subject"]).strip(" .") if parts else None
    return f"{way} (EU) {celex[1:5]}/{int(celex[6:10])}", subject or None


def rows_of(acts: Iterable[Mapping[str, Any]], mentions: Iterable[Mapping[str, Any]], kommune_documents: set[str], day: str) -> tuple[list[dict[str, Any]], Counter[str]]:
    carried, known, left = defaultdict(set), set(), Counter()  # type: ignore[var-annotated]
    for m in mentions:
        known.add(number_of(m["act"]))
        if m["relation"] == "carries_out":
            carried[number_of(m["act"])].add(m["document_id"])
    rows = []
    for act in acts:
        if act["celex"] in known:
            left["named_by_a_norwegian_document"] += 1
            continue
        if act["end_of_validity"] and act["end_of_validity"] < day:
            left["no_longer_valid"] += 1
            continue
        changes = [{**c, "documents": sorted(carried[c["celex"]])} for c in act["changes"] if c["celex"] in carried]
        if not changes and not act["by_parliament_and_council"]:
            left["detailed_rules_that_change_nothing_carried_out"] += 1
            continue
        if not act["document_title"]:
            left["without_an_english_title"] += 1
            continue
        documents = sorted({d for c in changes for d in c["documents"]})
        designation, subject = named(act["document_title"], act["kind"], act["celex"])
        rows.append({"celex": act["celex"], "state": "decision" if act["decisions"] else "no_decision", "designation": designation, "subject": subject, "title": act["document_title"], "kind": act["kind"],
                     "adopted": act["adopted"], "end_of_validity": act["end_of_validity"], "by_parliament_and_council": act["by_parliament_and_council"], "url": act["document_url"], "changes": changes,
                     "documents": documents, "decisions": act["decisions"], "may_concern_kommuner": bool(kommune_documents & set(documents)), "review_status": "unreviewed"})
    return rows, left


def run(build: Build, options: Mapping[str, Any]) -> None:
    path = next(i.path for i in build.inputs if i.name == INPUT)
    acts = [json.loads(line) for line in Path(path).read_text("utf-8").splitlines()]
    build.check("eu changes: the list of new EU acts is not short", len(acts) >= options.get("fewest_eu_new_acts", FEWEST), f"{len(acts)} acts")
    day = max(a["provenance"]["retrieved_at"] for a in acts)[:10] if acts else ""
    kommune = {r["document_id"] for r in build.rows("duty_candidate") if "kommune" in str(r["levels"]).split("+")} if "duty_candidate" in build.tables else set()
    rows, left = rows_of(acts, build.rows("eu_act_mention"), kommune, day)
    build.add(EU_CHANGE, rows)
    documents = {d["id"] for d in build.rows("document")}
    build.check_none("eu changes: every row is unreviewed and names only documents of this build",
                     [r["celex"] for r in rows if r["review_status"] != "unreviewed" or not set(r["documents"]) <= documents])
    build.notes["eu_changes"] = {
        "read_on": day, "acts_read": len(acts), "acts": len(rows), **{state: sum(r["state"] == state for r in rows) for state in STATES}, "by_parliament_and_council": sum(r["by_parliament_and_council"] for r in rows),
        "with_a_norwegian_document": sum(bool(r["documents"]) for r in rows), "norwegian_documents": len({d for r in rows for d in r["documents"]}),
        "may_concern_kommuner": sum(r["may_concern_kommuner"] for r in rows), "reviewed": 0, "left_out": dict(sorted(left.items())),
    }
