"""What laws of the last years added to, sharpened, eased or took away from what a kommune must do, and what the state said about the money (issue #1356).

Two inputs. The changes are lines of kind ``state_demand`` in the files given with ``--model-drafts``: a language model read the acts as Norsk Lovtidend announced them, another
reading went through every line against the act and the proposition, and wrote down the state's own words about who pays. Nobody has reviewed them. ``money.says`` sorts those words:

- ``paid``: the state says that money comes with it, ``fee``: the kommune can charge for it, ``within_budget``: it is to be covered by what the kommune has today,
- ``small_cost``: the state expects little or no extra cost, ``extra_cost``: the state says that it costs more and does not say who pays, ``silent``: the chapter on money does not mention it.

The other input is the ministry's own table of what is added to and taken from the general grant, change by change, for one budget year (issue #1269). It is kept in the repository,
``core/publish/sources/state_grant_changes.json``, as the ministry wrote it, and has to add up to the ministry's own sums. It is the government's proposal.

A section that is gone, or not in force yet, is no fault: the row is kept without the section, and says whether the quoted words stand in the law today.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from ..build import Build
from ..modeltext import REVIEW_STATUS, day_nb, marking_faults
from ..rulefaults import place_key, stands_in
from ..tables import Column, Table
from .modeltext import INPUT, drafts_of, sources_of

KIND = "state_demand"
CHANGES = "state_grant_changes"
FILE = Path(__file__).resolve().parents[2] / "sources" / "state_grant_changes.json"
SOURCE = "kudos"
ATTRIBUTION = "Kilde: Kommunal- og distriktsdepartementet, «Inntektssystemet for kommunar og fylkeskommunar», lest på Kudos (DFØ)."
MARKING = "state demands: every row says which models read it and when, and is unreviewed"
EFFECTS = ("new_duty", "stricter", "eased", "removed")
MORE = EFFECTS[:2]
WORK = ("procedure", "service", "plan_report", "money", "control", "cooperation", "digital", "staff", "other")
SIZES = ("small", "medium", "large")
REACH = ("all", "some", "opt_in", "one")
STATES = ("in_force", "dated", "not_decided")
SAYS = ("paid", "fee", "within_budget", "small_cost", "extra_cost", "silent")
AREAS = ("Barnehage", "Skole og SFO", "Barnevern", "Helse og omsorg", "Sosiale tjenester og integrering", "Plan, bygg og kart", "Vann, avløp og avfall", "Natur og miljø", "Kultur og folkehelse",
         "Skatt og innkreving", "Saksbehandling og arkiv", "Samferdsel", "Næring og innkjøp", "Annet")
FIELDS = {"id", "kind", "written_on", "generated_by", "checked_by", "review_status", "act", "act_title", "document_id", "law", "section", "who", "effect", "work", "size", "reach", "force", "area", "label_nb",
          "why_nb", "quote", "money", "objection_nb"}

STATE_DEMAND = Table(
    name=KIND, sources=(INPUT, "law_graph"),
    description="One thing an act of the last years added to, sharpened, eased or took away from what a kommune must do, with the act's own words and what the state said about the money. Read by a language model; reviewed by nobody. Regulations are not read.",
    key=("id",), indexes=(("document_id",), ("act_id",)),
    columns=(
        Column("id", nullable=False), Column("act_id", nullable=False, description="the date and number of the act that made the change"), Column("act_title", nullable=False),
        Column("act_year", "integer", nullable=False), Column("act_url", nullable=False, description="the act as Norsk Lovtidend announced it"),
        Column("document_id", nullable=False, description="the law it stands in"), Column("law", nullable=False), Column("section_number", nullable=False),
        Column("section_id", description="the section in today's law, when the build has it"), Column("words_stand", "boolean", nullable=False, description="whether the quoted words stand in the law of this build"),
        Column("falls_on", nullable=False, description="kommune, or both when it falls on the fylkeskommune too"), Column("effect", nullable=False, description=", ".join(EFFECTS)),
        Column("work", nullable=False, description=", ".join(WORK)), Column("size", nullable=False, description="small, medium or large: a model's judgement and not a measured figure"),
        Column("reach", nullable=False, description="all (every kommune), some (those it is relevant for), opt_in (only if the kommune chooses it) or one"),
        Column("force", nullable=False, description="in_force, dated (from force_from) or not_decided, on the day it was read"), Column("force_from"), Column("area", nullable=False),
        Column("label_nb", nullable=False), Column("why_nb", nullable=False, description="what changed, written by a model"), Column("quote", nullable=False, description="the act's own words"),
        Column("money_says", nullable=False, description=f"what the state said about who pays: {', '.join(SAYS)}; a model's sorting of money_quote"),
        Column("money_quote", description="the state's own words, often about the whole act and not this one change; empty when it said nothing"),
        Column("money_source", nullable=False), Column("money_url", nullable=False), Column("objection_nb", description="what kommuner or KS said against it in the consultation, by the proposition"),
        Column("written_on", nullable=False), Column("generated_by", "json", nullable=False, description="model and version"), Column("checked_by", "json", nullable=False),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
        Column("mark", nullable=False, description="the words that stand beside it wherever it is shown"),
    ))
STATE_GRANT_CHANGE = Table(
    name="state_grant_change", sources=(CHANGES,),
    description="What the government proposed to add to and take from the general grant for one year, change by change, in 1,000 kroner. The ministry's own words and amounts. An amount is not what a demand costs.",
    key=("year", "ordinal"),
    columns=(
        Column("year", "integer", nullable=False), Column("ordinal", "integer", nullable=False), Column("words", nullable=False), Column("kommuner", "integer", description="empty when the change is not for kommuner"),
        Column("fylkeskommuner", "integer"), Column("source_title", nullable=False), Column("pages", nullable=False), Column("url", nullable=False), Column("read_on", nullable=False),
    ))
TABLES = (STATE_DEMAND, STATE_GRANT_CHANGE)


# The number first, without the sign, which the page puts there; then in Norwegian what part of the section it is
SECTION = re.compile(r"(\d+[A-Z]?(?:-\d+)?(?: ?[a-z](?![a-zæøå]))?)(?![\w-])(?!.*\b(?:para|paragraph|section|first|second|third|fourth|fifth|sixth|and|former|new)\b)")
OLD = "i den gamle loven"   # a section of the law that this one took the place of, so it is not looked for in today's


def mark(line: Mapping[str, Any]) -> str:
    return f"Lest av KI ({line['generated_by']['model']} {line['generated_by']['version']}, {day_nb(line['written_on'])}). Ikke validert."


def shape_faults(line: Mapping[str, Any]) -> list[str]:
    """The fields of a line that are not as the contract has them."""
    if extra := set(line) ^ FIELDS:
        return ["fields: " + ", ".join(sorted(extra))]
    said = lambda value: isinstance(value, str) and bool(value.strip())  # noqa: E731
    force, money, checked = line["force"], line["money"], line["checked_by"]
    good = {
        "act": bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}-\d+", str(line["act"]))), "document_id": str(line["document_id"]).startswith("law:"),
        "words": all(said(line[k]) for k in ("act_title", "law", "section", "label_nb", "why_nb", "quote")), "objection_nb": line["objection_nb"] is None or said(line["objection_nb"]),
        "section": bool(SECTION.match(str(line["section"]))),
        "who": line["who"] in ("kommune", "both"), "effect": line["effect"] in EFFECTS, "work": line["work"] in WORK, "size": line["size"] in SIZES, "reach": line["reach"] in REACH, "area": line["area"] in AREAS,
        "checked_by": isinstance(checked, dict) and said(checked.get("model")) and said(checked.get("version")),
        "force": isinstance(force, dict) and set(force) == {"state", "from"} and force["state"] in STATES and bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", force["from"] or "")) == (force["state"] == "dated"),
        "money": isinstance(money, dict) and set(money) == {"says", "quote", "source", "url"} and money["says"] in SAYS and said(money["source"]) and str(money["url"]).startswith("https://")
        and (money["quote"] is None) == (money["says"] == "silent"),
    }
    return [name for name, ok in good.items() if not ok]


def grant_faults(source: Mapping[str, Any]) -> list[str]:
    """What is wrong with the ministry's table as it is kept. Empty when it can be used."""
    about, rows = source["about"], source["rows"]
    found = [f"row {n}" for n, r in enumerate(rows, 1) if len(r) != 3 or not str(r[0]).strip() or (r[1] is None and r[2] is None)]
    if source["columns"] != ["words", "kommuner", "fylkeskommuner"] or found:
        return found or ["columns"]
    return [f"{name}: the rows add up to {got}, and the ministry says {about[name]}" for i, name in ((1, "kommuner"), (2, "fylkeskommuner")) if (got := sum(r[i] or 0 for r in rows)) != about[name]]


def _rows(build: Build, lines: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
    laws = {line["document_id"] for line in lines}
    sections: dict[tuple[str, str], list[Mapping[str, Any]]] = {}
    for s in build.rows("section"):
        if s["document_id"] in laws and s["number"]:
            sections.setdefault((s["document_id"], place_key(s["number"])), []).append(s)
    rows = []
    for line in lines:
        found = [] if OLD in line["section"] else sections.get((line["document_id"], place_key(SECTION.match(line["section"])[1])), [])
        standing = [s for s in found if stands_in(line["quote"], f"{s['title'] or ''}\n{s['text'] or ''}")]
        same = ("id", "act_title", "document_id", "law", "effect", "work", "size", "reach", "area", "label_nb", "why_nb", "quote", "objection_nb", "written_on", "generated_by", "checked_by", "review_status")
        rows.append({**{k: line[k] for k in same}, "act_id": line["act"], "act_year": int(line["act"][:4]), "act_url": f"https://lovdata.no/dokument/LTI/lov/{line['act']}", "section_number": line["section"],
                     "section_id": next((s["id"] for s in [*standing, *found]), None), "words_stand": bool(standing), "falls_on": line["who"], "force": line["force"]["state"], "force_from": line["force"]["from"],
                     **{f"money_{k}": line["money"][k] for k in ("says", "quote", "source", "url")}, "mark": mark(line)})
    return sorted(rows, key=lambda r: (r["act_id"], r["id"]))


def run(build: Build, options: Mapping[str, Any]) -> None:
    lines = drafts_of(build, KIND)
    if not lines:
        return
    build.check_none(MARKING, [line.get("id") for line in lines if marking_faults(line)])
    wrong = [(line.get("id"), faults) for line in lines if (faults := shape_faults(line))]
    build.check_none("state demands: every line has the fields of the contract", wrong)
    build.check_none("state demands: no change is there twice", [k for k, n in Counter(line.get("id") for line in lines).items() if n > 1])
    if any(marking_faults(line) for line in lines) or wrong:
        return
    rows = _rows(build, list({line["id"]: line for line in lines}.values()))
    unknown = {r["document_id"] for r in rows} - {d["id"] for d in build.rows("document")}
    build.add(replace(STATE_DEMAND, sources=sources_of(build, STATE_DEMAND, KIND)), rows)
    build.notes["state_demands"] = {"rows": len(rows), "by_effect": dict(Counter(r["effect"] for r in rows)), "money_of_new_and_stricter": dict(Counter(r["money_says"] for r in rows if r["effect"] in MORE)),
                                    "words_not_in_the_law_today": sum(not r["words_stand"] for r in rows), "laws_not_in_the_build": sorted(unknown), "reviewed": sum(r["review_status"] != REVIEW_STATUS for r in rows)}
    if any(i.name == CHANGES for i in build.inputs):
        source = json.loads(Path(build.input(CHANGES).path).read_text("utf-8"))
        faults = grant_faults(source)
        build.check_none("state grant changes: the rows add up to the ministry's own sums", faults)
        if not faults:
            about = source["about"]
            build.add(STATE_GRANT_CHANGE, [{"year": about["year"], "ordinal": n, "words": w, "kommuner": k, "fylkeskommuner": f, "source_title": about["title"], "pages": about["pages"], "url": about["url"], "read_on": about["read_on"]}
                                           for n, (w, k, f) in enumerate(source["rows"], 1)])
