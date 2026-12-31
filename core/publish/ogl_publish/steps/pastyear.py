"""What changed in the last twelve months, rule by rule, and where each change came from (issue #945).

Nothing new is read. The picture on "Lovendringer" lets each change of the last year fly in from its source and land on
the law or regulation it changed. Three things in the build say when a change began to apply:

- **The header** of a document names the act that changed it last, with a day (``document_change``).
- **The notes** under a law's sections name every act that changed the section, and most say when the act came into force,
  in a bracket right after its name (``section_change``, role ``amending_act``: a note also points to acts that changed nothing). The day is taken only from the act's own bracket.
  The note on the law's title is read in the same way (issue #1108): a change of the title alone stands in no section's note.
- **A document's own first day** in force: a law or a regulation that is new.

**Where it came from** is said only as far as the build knows it. A law's act was adopted by Stortinget, and so are
changes in Grunnloven, which Lovdata numbers as regulations. A regulation is made by the government or a body under it,
and ``ministry`` stands for all of them. ``eu`` is said only of a new regulation whose header names the EU acts it
carries out: of a change in an older regulation the build does not know.

**What is not here.** Of a regulation only the last change is known, since the notes under regulations are read for that change alone. An
act whose bracket gives no day is counted in the notes and left out, never placed by a guess.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from datetime import date, timedelta
from typing import Any

from ..build import Build
from ..tables import Column, Table
from .comingchanges import _DECIDES, _HANGS_ON

FROM = ("storting", "ministry", "eu")
READ_FROM = ("header", "note", "own_day")
CHANGED = "amending_act"   # the role of a link in a note (section_change) that says the act changed what the note stands under
CONSTITUTION = "law:1814-05-17-0"
MONTHS = {name: number for number, name in enumerate(("jan", "feb", "mars", "apr", "mai", "juni", "juli", "aug", "sep", "okt", "nov", "des"), 1)}
_MONTH = "|".join(MONTHS)
# Older notes say "ikr." for "i kraft".
_DAY = re.compile(rf"(?:i kraft|ikr\.)\s+(?:fra\s+)?(\d{{1,2}})\.? ({_MONTH})\w*\.? (\d{{4}})")
_ISO = re.compile(r"\d{4}-\d{2}-\d{2}")

PAST_YEAR_CHANGE = Table(
    name="past_year_change", sources=("law_graph", "laws_pack"),
    description="A law or a regulation that was changed or was new in the twelve months up to the day of the pack, with the day and where the change came from.",
    key=("document_id", "act_id", "date"), indexes=(("date", "document_id"),),
    columns=(
        Column("document_id", nullable=False), Column("act_id", nullable=False, description="the act that changed it; the document itself when it is new"),
        Column("date", nullable=False, description="YYYY-MM-DD: the day it began to apply"),
        Column("came_from", nullable=False, description="storting, ministry (the government or a body under it) or eu (a new regulation whose header names the EU acts it carries out)"),
        Column("is_new", "integer", nullable=False, description="1 when the document itself began to apply that day"),
        Column("read_from", nullable=False, description="header, note (the act's own bracket in a note under a section or on the title) or own_day"),
    ))

SINCE = "2014-01-01"   # the first year of the budgets the Twin plays beside the changes
SINCE_READ_FROM = (*READ_FROM, "adopted")
LAW_CHANGE = Table(
    name="law_change_since_2014", sources=("law_graph", "laws_pack"),
    description="The same as past_year_change, for every change since 2014 the build knows of, for the time line of the Twin (issue #946).",
    key=("document_id", "act_id", "date"), indexes=(("date", "document_id"),),
    columns=(
        *(c for c in PAST_YEAR_CHANGE.columns if c.name != "read_from"),
        Column("read_from", nullable=False, description="header, note, own_day, or adopted: no day is known, so the change stands on the day the act was adopted. An act whose day is not decided yet is not here"),
    ))

TABLES = (PAST_YEAR_CHANGE, LAW_CHANGE)


def _mentions(act_id: str, notes: Iterable[str]) -> list[tuple[str | None, bool]]:
    """Each place the notes name an act: what stands in the brackets right after the name (None without one; "(korttittel tilføyd) (ikr. 1 juli 2015 …)" is two), and whether the name itself stands inside
    another act's bracket, as in "(i kraft når tilføyelsen ved lov 20 des 2022 nr. 120 …)"."""
    named = re.fullmatch(r"\w+:(\d{4})-(\d{2})-(\d{2})-(\d+)", act_id)
    if not named or not 1 <= int(named[2]) <= 12:
        return []
    month = next(name for name, number in MONTHS.items() if number == int(named[2]))
    own = re.compile(rf"\b{int(named[3])}\.? {month}\w*\.? {named[1]} nr\.? {named[4]}\b((?:\s*\([^)]*\)?)*)")
    return [(m[1] or None, note.count("(", 0, m.start()) > note.count(")", 0, m.start())) for note in notes for m in own.finditer(note)]


def days_of(act_id: str, notes: Iterable[str]) -> set[str]:
    """The days an act came into force, from the bracket right after its name in the notes, and from nowhere else."""
    return {f"{year}-{MONTHS[m]:02d}-{int(day):02d}" for bracket, _ in _mentions(act_id, notes) if bracket for day, m, year in _DAY.findall(bracket)}


def waits(act_id: str, notes: Iterable[str]) -> bool:
    """Whether the notes say that the day is not decided: "i kraft fra den tid Kongen bestemmer", or when something else happens. The act is adopted and
    has changed nothing yet, so it has no place in a list of what has changed (issue #1090). The words are those the list of coming changes reads.

    A note can name an act twice, once for the part that applies and once for the part that waits. Then it has changed something: it waits only when
    every place it is named says so."""
    said = [bracket for bracket, inside in _mentions(act_id, notes) if not inside]
    return bool(said) and all(bracket is not None and (_DECIDES.search(bracket) or _HANGS_ON.search(bracket)) for bracket in said)


def a_year_before(day: str) -> str:
    """The first day of the twelve months that end on `day`."""
    end = date.fromisoformat(day)
    start = end.replace(year=end.year - 1, day=28) if (end.month, end.day) == (2, 29) else end.replace(year=end.year - 1)
    return (start + timedelta(days=1)).isoformat()


def changes_between(build: Build, documents: Mapping[str, Mapping[str, Any]], first: str | None, last: str | None, by_adoption: bool = False) -> tuple[list[dict[str, Any]], int, set[str]]:
    """Every change from `first` to `last`, how many acts of that time have no day, and the regulations that carry out EU acts.

    With `by_adoption` an act whose note gives no day stands on the day it was adopted, and its row says so. One whose day is not decided is left out."""
    within = lambda day: bool(first and last and day and first <= day <= last)
    rows: dict[tuple[str, str, str], dict[str, Any]] = {}

    def add(document: str, act: str, day: str, came_from: str, read_from: str, new: int = 0) -> None:
        rows.setdefault((document, act, day), {"document_id": document, "act_id": act, "date": day, "came_from": came_from, "is_new": new, "read_from": read_from})

    def adopted_by(document: str, act: str) -> str:
        return "storting" if act.startswith("law:") or document == CONSTITUTION else "ministry"

    in_header = set()
    for r in build.rows("document_change"):
        if r["document_id"] in documents and r["in_force"]:
            in_header.add((r["document_id"], r["act_id"]))
            day = r["from_date"] or r["in_force"]
            if within(day):
                add(r["document_id"], r["act_id"], day, adopted_by(r["document_id"], r["act_id"]), "header")

    notes: dict[tuple[str, str], set[str]] = defaultdict(set)
    for r in build.rows("section_change"):
        if r["act_id"] and r["note"] and r["role"] == CHANGED and r["document_id"] in documents and (r["document_id"], r["act_id"]) not in in_header:
            notes[(r["document_id"], r["act_id"])].add(r["note"])
    # A note also names decisions that only set a day, and regulations it only points to. They change nothing in the law, so only an act the note reader takes to have changed the section counts.
    no_day = 0
    for (document, act), found in notes.items():
        days = days_of(act, found)
        own = act.split(":")[1][:10]
        no_day += not days and within(own)
        if by_adoption and not days and not waits(act, found) and _ISO.fullmatch(own) and within(own):
            add(document, act, own, adopted_by(document, act), "adopted")
        for day in days:
            if within(day):
                add(document, act, day, adopted_by(document, act), "note")

    carries_out = {r["document_id"] for r in build.rows("eu_act_mention") if r["relation"] == "carries_out" and str(r["basis"]).startswith("header_eea")} if "eu_act_mention" in build.tables else set()
    for document, r in documents.items():
        own = _ISO.findall(r["date_in_force_raw"] or "")
        if own and within(min(own)):
            add(document, document, min(own), "storting" if r["kind"] == "law" else "eu" if document in carries_out else "ministry", "own_day", 1)

    return [rows[key] for key in sorted(rows, key=lambda k: (k[2], k[0], k[1]))], no_day, carries_out


def run(build: Build, options: Mapping[str, Any]) -> None:
    documents = {r["id"]: r for r in build.rows("document") if r["kind"] in ("law", "forskrift")}
    last = max((r["in_force_as_of"] for r in documents.values() if r["in_force_as_of"]), default=None)
    first = a_year_before(last) if last else None
    within = lambda day: bool(first and last and day and first <= day <= last)
    out, no_day, carries_out = changes_between(build, documents, first, last)
    build.add(PAST_YEAR_CHANGE, out)
    build.check_none("past year: every day is within the twelve months", [f"{r['document_id']} {r['date']}" for r in out if not within(r["date"])])
    build.check_none("past year: every row has a known origin and a known place it was read", [r["document_id"] for r in out if r["came_from"] not in FROM or r["read_from"] not in READ_FROM])
    changed = {(r["document_id"], r["act_id"]) for r in build.rows("section_change") if r["role"] == CHANGED}
    build.check_none("past year: a change read from a note rests on an act the note says changed the law", [f"{r['document_id']} {r['act_id']}" for r in out if r["read_from"] == "note" and (r["document_id"], r["act_id"]) not in changed])
    build.check_none("past year: the EU is named only for a new regulation whose header names what it carries out",
                     [r["document_id"] for r in out if r["came_from"] == "eu" and not (r["is_new"] and r["document_id"] in carries_out)])
    build.notes["past_year"] = {
        "from": first, "to": last, "rows": len(out), "laws": len({r["document_id"] for r in out if r["document_id"].startswith("law:")}),
        "regulations": len({r["document_id"] for r in out if r["document_id"].startswith("forskrift:")}), "new": sum(r["is_new"] for r in out),
        "by_origin": dict(sorted(Counter(r["came_from"] for r in out).items())), "by_place_read": dict(sorted(Counter(r["read_from"] for r in out).items())),
        "acts_of_the_year_without_a_day": no_day,
        "what_is_not_here": "earlier changes of a regulation than its last; whether a change in an older regulation came from the EU; acts whose note gives no day",
    }
    since, _, _ = changes_between(build, documents, SINCE, last, by_adoption=True)
    build.add(LAW_CHANGE, since)
    build.check_none("changes since 2014: every day is from 2014 to the day of the pack", [f"{r['document_id']} {r['date']}" for r in since if not SINCE <= r["date"] <= (last or "")])
    build.check_none("changes since 2014: every row has a known origin and a known place it was read", [r["document_id"] for r in since if r["came_from"] not in FROM or r["read_from"] not in SINCE_READ_FROM])
    if "coming_change" in build.tables:   # what the list of coming changes has with no date has not happened, unless a note also names the act for a part that applies
        coming = {(r["document_id"], r["act_id"]) for r in build.rows("coming_change") if r["timing"] == "not_decided"}
        said: dict[tuple[str, str], list[str]] = defaultdict(list)
        for r in build.rows("section_change"):
            if r["role"] == CHANGED and (r["document_id"], r["act_id"]) in coming:
                said[r["document_id"], r["act_id"]].append(r["note"] or "")
        build.check_none("changes since 2014: no change stands on the day of its act while the list of coming changes says that its day is not decided",
                         [f"{r['document_id']} {r['act_id']}" for r in since if r["read_from"] == "adopted" and (key := (r["document_id"], r["act_id"])) in coming
                          and not any(not inside and not (bracket and (_DECIDES.search(bracket) or _HANGS_ON.search(bracket))) for bracket, inside in _mentions(r["act_id"], said[key]))])
    kept = {(r["document_id"], r["act_id"], r["date"]) for r in since}
    build.check_none("changes since 2014: the last twelve months are all among them", [f"{r['document_id']} {r['date']}" for r in out if (r["document_id"], r["act_id"], r["date"]) not in kept])
    build.notes["law_change_since_2014"] = {"from": SINCE, "to": last, "rows": len(since), "by_origin": dict(sorted(Counter(r["came_from"] for r in since).items())), "by_place_read": dict(sorted(Counter(r["read_from"] for r in since).items()))}
