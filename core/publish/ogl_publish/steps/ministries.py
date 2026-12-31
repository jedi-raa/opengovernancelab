"""The ministries' own tables: state budget, staff, whom the services are for, and what Riksrevisjonen found (issue #634).

The arithmetic is in ``ogl_publish.ministry``. Here the inputs are read, the tables written, and what must hold is checked:

- every ministry has a budget, a staff figure and today's name;
- a ministry's chapters add up to what the source has, so no chapter is counted twice or lost without being named;
- an audit the committee has not dealt with has no findings, and a finding is never without the address of the text it was read from;
- a sentence from Riksrevisjonen's own report on who is responsible names that ministry, and has its page and its address at Stortinget (issue #831).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from .. import ministry, statebudget
from ..build import Build
from ..modeltext import marking_faults
from ..tables import Column, Table

BUDGET, DECISIONS, SSB, AUDITS = "state_budget", "storting_budget", "ssb_state_services", "storting_audits"
# Who Riksrevisjonen's own reports say is responsible, where the committee's recommendation does not. Made by scripts/audit_reports.py.
REPORTS, REPORTS_FILE = "audit_responsible", Path(__file__).resolve().parents[2] / "sources" / "audit_responsible.jsonl"
REPORTS_AT = "https://www.stortinget.no/globalassets/pdf/"

MINISTRY_BUDGET = Table(
    name="ministry_budget", sources=(BUDGET, DECISIONS),
    description="What Stortinget granted on one chapter of the state budget, by kind of post, for the newest budget and the one before it. Expenditure only.",
    key=("year", "chapter", "post_group"), indexes=(("ministry", "year"),),
    columns=(
        Column("year", "integer", nullable=False), Column("chapter", nullable=False, description="four digits"), Column("chapter_title", nullable=False),
        Column("post_group", nullable=False, description="operations (posts 1-29), investment (30-49), transfers_within_state (50-59), transfers_to_kommuner (60-69), transfers_to_others (70-89) or loans_and_capital (90-99)"),
        Column("ministry", nullable=False), Column("ministry_from", nullable=False, description="dfo: DFØ names the ministry of the chapter; neighbours: the chapter is new, and the chapters on both sides of it in the same series are this ministry's"),
        Column("amount", "integer", nullable=False, description="kroner, as adopted in December before the year; later changes are not in it"),
        Column("source", nullable=False, description="dfo (Bevilgninger, DFØ) or stortinget (the budget decision itself, for a year DFØ does not have yet)"), Column("source_url", nullable=False),
    ))
STATE_BUDGET_YEAR = Table(
    name=statebudget.YEARS, sources=(BUDGET, DECISIONS),
    description="The state budget of each year since 2014 as Stortinget adopted it, summed per group of income, per receiver and per ministry, by the same sorting for every year (issue #946). Not adjusted for prices.",
    key=("year", "kind", "group"),
    columns=(
        Column("year", "integer", nullable=False), Column("kind", nullable=False, description="income, receiver or ministry"),
        Column("group", nullable=False, description="the group of income, who gets the money first (a model's sorting, unreviewed), or the ministry that has the chapter today"),
        Column("amount", "integer", nullable=False, description="kroner"),
        Column("source", nullable=False, description="dfo or stortinget, one for each year, as in ministry_budget"),
    ))
STATE_BUDGET_POST = Table(
    name=statebudget.TABLE, sources=(BUDGET, DECISIONS),
    description="One post of the state budget, spending or income, as Stortinget adopted it, for the newest budget and the one before it.",
    key=("year", "chapter", "post"), indexes=(("ministry", "year"), ("income_group", "year")),
    columns=(
        Column("year", "integer", nullable=False), Column("chapter", nullable=False, description="four digits; income from 3000"), Column("post", "integer", nullable=False), Column("side", nullable=False, description="spending or income"),
        Column("chapter_title", nullable=False), Column("post_title", nullable=False), Column("post_group", description="for spending, as in ministry_budget"),
        Column("ministry", description="as in ministry_budget for spending, and as DFØ has it for income; empty for a chapter that is new and could not be placed"),
        Column("income_group", description="for income, where the money comes from, sorted by this project: " + ", ".join(key for key, _, _ in statebudget.GROUPS) + "; empty for posts 90-99"),
        Column("part", nullable=False, description="ordinary; petroleum (what the state earns on oil and gas and puts into the fields); oil_fund (to or from the fund); loans_and_capital (posts 90-99)"),
        Column("amount", "integer", nullable=False, description="kroner, as adopted in December before the year; income is positive"),
        Column("source", nullable=False, description="dfo or stortinget, as in ministry_budget"), Column("source_url", nullable=False),
    ))
MINISTRY_STAFF = Table(
    name="ministry_staff", sources=(SSB,), description="How many work in a ministry and everything under it, as SSB counts the state's employees (table 12623).", key=("ministry",),
    columns=(Column("ministry", nullable=False), Column("fte", "json", nullable=False, description="year: agreed full-time equivalents, the average of the year"), Column("employees", "json", nullable=False, description="year: people employed"),
             Column("table", nullable=False), Column("url", nullable=False), Column("data_url", nullable=False)))
MINISTRY_LINE = Table(
    name="ministry_line", sources=(SSB, BUDGET, DECISIONS),
    description="How many people a service of a ministry is for or reaches, or another count that says how much there is to do, with what the ages alone will bring. Which counts belong to a ministry is this project's choice.",
    key=("id",), indexes=(("ministry", "position"),),
    columns=(
        Column("id", nullable=False), Column("position", "integer", nullable=False), Column("ministry", nullable=False), Column("title", nullable=False), Column("means", nullable=False, description="what the counted ones are or did, in this project's words"),
        Column("kind", nullable=False, description="right (people of the age the service is for), use (those who used it) or other (another count)"), Column("unit", nullable=False),
        Column("year", nullable=False), Column("value", "real", nullable=False), Column("years", "json", nullable=False, description="year: figure"),
        Column("summed", "boolean", nullable=False, description="whether the figures are added up by this project from several of SSB's (ages, groups or quarters); else SSB gives them itself"),
        Column("bands", "json", description="the age groups, with users and residents where users are counted by age"),
        Column("ahead", "json", description="year, alternative (MMM main, LLL low, HHH high national growth) and value: today's share of each age group times SSB's projected residents. Arithmetic, no forecast"),
        Column("cost", "json", description="the chapter of the budget that pays for this line, the amount, kroner per person, and the change the ages alone give with the same amount per person"),
        Column("basis", description="what the reader has to know of the figure"), Column("table", nullable=False), Column("url", nullable=False), Column("data_url", nullable=False),
    ))
MINISTRY_AUDIT = Table(
    name="ministry_audit", sources=(AUDITS, REPORTS),
    description="An audit Riksrevisjonen has sent to Stortinget since 2023, with its own conclusions, grades and advice, word for word as the control committee's recommendation renders them.",
    key=("id",),
    columns=(
        Column("id", nullable=False), Column("number", "integer", nullable=False, description="N in Dokument 3:N"), Column("session", nullable=False), Column("title", nullable=False),
        Column("yearly", "boolean", nullable=False, description="Dokument 3:1 and 3:2, which gather many cases; they are listed only"), Column("read", "boolean", nullable=False, description="whether the findings were read; false while the committee is at work"),
        Column("ministries", "json", nullable=False, description="those the assessment, the advice or the conclusions name"), Column("ministries_from"),
        Column("grades", "json", nullable=False, description="Riksrevisjonen's own grades of criticism, the strongest first"), Column("graded_sentences", "json", nullable=False, description="text and items: the passages where Riksrevisjonen gives a grade, with what they lean on; items is the list a passage leads"),
        Column("grades_of", "json", nullable=False, description="ministry, grades and sentences (places in graded_sentences): those that name it, or all when the audit is of it alone. Empty lists: no graded passage names it"), Column("conclusions", "json", nullable=False, description="text and items: each point, and the list of its own it holds (empty for most)"),
        Column("overall", "json", description="the audit's overall grade: grade, sentences (places in graded_sentences) and responsible (ministry and sentence: Riksrevisjonen's own that names it as responsible; page and url too when it is from the report itself and not from the recommendation). Null when the text does not say which grade it is"),
        Column("advice", "json", nullable=False, description="kind (paragraph or item), text, and items: the list of its own the point holds (empty for most)"), Column("document_url", nullable=False), Column("recommendation_url"), Column("case_url", nullable=False),
    ))


def _with_reports(audits: list[dict[str, Any]], reports: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The audits, with the report's sentence for each ministry of an overall grade that the recommendation names nobody responsible for."""
    said = {(r["audit"], r["ministry"]): {k: r[k] for k in ("ministry", "sentence", "page", "url")} for r in reports if r["sentence"]}
    out = []
    for a in audits:
        if overall := a["overall"]:
            have = {r["ministry"]: r for r in overall["responsible"]}
            found = [have.get(m) or said.get((a["id"], m)) for m in a["ministries"]]
            a = {**a, "overall": {**overall, "responsible": [r for r in found if r]}}
        out.append(a)
    return out


TABLES = (MINISTRY_BUDGET, STATE_BUDGET_POST, STATE_BUDGET_YEAR, MINISTRY_STAFF, MINISTRY_LINE, MINISTRY_AUDIT)


def _lines(build: Build, name: str) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(build.input(name).path).read_text("utf-8").splitlines() if line.strip()]


def _add(build: Build, table: Table, rows: list[dict[str, Any]]) -> None:
    """The table names the inputs this build has: any of the files can be missing on a day its publisher could not be read, and that does not stop the build."""
    held = {i.name for i in build.inputs}
    build.add(replace(table, sources=tuple(n for n in table.sources if n in held)), rows)


def run(build: Build, options: Mapping[str, Any]) -> None:
    held = {i.name for i in build.inputs}
    budget: list[dict[str, Any]] = []
    if BUDGET in held:
        dfo, decisions = _lines(build, BUDGET), _lines(build, DECISIONS) if DECISIONS in held else []
        budget, said = ministry.budget_rows(dfo, decisions)
        _add(build, MINISTRY_BUDGET, budget)
        build.notes["ministry_budget"] = said
        have = {(r["ministry"], r["year"]) for r in budget}
        build.check_none("ministry budget: every ministry has a budget for both years, under today's name", [(m, y) for m in ministry.MINISTRIES for y in said["years"] if (m, y) not in have] + sorted({r["ministry"] for r in budget} - set(ministry.MINISTRIES)))
        before = said["years"][0]
        whole = sum(r["adopted"] for r in dfo if r["year"] == before and r["side"] == "expenditure")
        build.check_none("ministry budget: the chapters add up to what DFØ has for the year", [] if sum(r["amount"] for r in budget if r["year"] == before) == whole else [before])
        posts = statebudget.post_rows(dfo, decisions, {r["chapter"]: r["ministry"] for r in budget})
        _add(build, STATE_BUDGET_POST, posts)
        taken = -sum(r["adopted"] for r in dfo if r["year"] == before and r["side"] == "income")
        build.check_none("state budget: the income posts add up to what DFØ has for the year", [] if sum(r["amount"] for r in posts if r["year"] == before and r["side"] == statebudget.INCOME) == taken else [before])
        found = statebudget.of(posts) or {"receivers": [], "receivers_by": {}, "spending_lines": []}
        build.check_none("state budget: who gets the money first is a model's sorting, and every receiver and every line sorted to one says which model, which day and that it is unreviewed",
                         [str(r.get("id")) for r in (*found["receivers"], {"id": "receivers-by", **found["receivers_by"]},
                                                 *({"id": f"{r['chapter']}-{r['post']}", **(r["receiver_by"] or {})} for r in found["spending_lines"] if r["receiver"])) if marking_faults(r)])
        # Stortinget's budget balances to the krone. A year that does not is said on the page and stands in the note, and does not stop the build: in December the committees' decisions come one by one.
        build.notes[statebudget.TABLE] = {str(y): statebudget.balance(r for r in posts if r["year"] == y) for y in said["years"]}
        years = statebudget.post_rows(dfo, decisions, {r["chapter"]: r["ministry"] for r in budget}, every_year=True)
        _add(build, STATE_BUDGET_YEAR, statebudget.year_rows(years))
        # A year that does not balance is said on the page, as for the newest: it does not stop the build.
        paid = {y: statebudget.balance(r for r in years if r["year"] == y) for y in sorted({r["year"] for r in years})}
        given = {y: sum(r["amount"] for r in build.rows(statebudget.YEARS) if r["year"] == y and r["kind"] == "receiver") for y in paid}
        build.check_none("state budget: every krone of ordinary spending has one receiver, every year", [str(y) for y in paid if given[y] != paid[y]["spending"]])
        build.notes[statebudget.YEARS] = {"years": len(paid), "years_that_do_not_balance": [y for y in paid if paid[y]["left_over"]]}
        build.check_none("ministry budget: at most five chapters lack a ministry", said["chapters_without_a_ministry"] if len(said["chapters_without_a_ministry"]) > 5 else [])
    if SSB in held:
        records = _lines(build, SSB)
        staff, lines = ministry.staff_rows(records), ministry.line_rows(records, budget)
        build.add(MINISTRY_STAFF, staff)
        _add(build, MINISTRY_LINE, lines)
        build.check_none("ministry staff: every ministry has a figure", sorted(set(ministry.MINISTRIES) - {r["ministry"] for r in staff}))
        build.check_none("ministry lines: every line has its figures", sorted({line["id"] for line in ministry.LINES} - {r["id"] for r in lines}))
        build.check_none("ministry lines: a line without ages is not carried forward", [r["id"] for r in lines if r["ahead"] and not r["bands"]])
    if AUDITS in held:
        audits = [{k: r.get(k) if k == "overall" else r[k] for k in (c.name for c in MINISTRY_AUDIT.columns)} for r in _lines(build, AUDITS)]
        reports = _lines(build, REPORTS) if REPORTS in held else []
        audits = _with_reports(audits, reports)
        _add(build, MINISTRY_AUDIT, audits)
        build.check_none("ministry audits: a sentence from a report names its ministry and the responsibility, with its page and its address at Stortinget",
                         [f"{r['audit']} {r['ministry']}" for r in reports if r["sentence"] and not (r["ministry"] in r["sentence"] and "ansvar" in r["sentence"] and r["page"] and r["url"].startswith(REPORTS_AT))])
        build.check_none("ministry audits: findings only where the text was read, and always with its address", [r["id"] for r in audits if (r["conclusions"] or r["advice"] or r["grades"]) and not (r["read"] and r["recommendation_url"])])
        # Listed and not a hard check: a report that names its ministry in a way we do not know must not hold back everything else (issue #1020).
        build.notes["ministry_audit"] = {"findings_and_no_ministry": [r["id"] for r in audits if (r["conclusions"] or r["advice"] or r["grades"]) and not r["ministries"]],
                                         "read_and_no_conclusions": [r["id"] for r in audits if r["read"] and not r["conclusions"]]}
        build.check_none("ministry audits: every ministry has today's name", [r["id"] for r in audits if set(r["ministries"]) - set(ministry.MINISTRIES)])
