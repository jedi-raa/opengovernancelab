"""Every law as one sheet, from 2001: when it came, when it went, and how long each of its sections was after each change (issue #963).

The picture on "Lovendringer" shows whether the stack of laws grows. Nothing new is fetched. Four things in the build say it together:

- **Which laws apply today**: Lovdata's pack (``document``). An act that only changes, repeals or starts others is no law of its own here, and
  neither is one made for a time only (an act on one labour dispute, a temporary act).
- **Which laws are gone, and when**: the acts in Norsk Lovtidend that say they repeal one whole (``repeals``). A law that is gone with no such
  act found is left out and counted in the notes, never given a day by a guess.
- **How long a section was**: the law as it was announced and the new wording in each amending act (``law_lengths.jsonl``, written beside
  ``law_changes.jsonl`` by the connector), the notes under the section (``section_change``), and today's text.
- **What is not known** is said. Laws announced before 2001 and repealed since have no text in the open packs: ``has_text`` is 0. Where an act gives
  a part of a section a new wording, the act does not say how long the old one was. The section then keeps its length, and ``how`` is ``carried``.

The lengths are worked out from today and back. Held against the three laws whose earlier wordings the project has checked one by one (``earlierlaw``),
the sum for a law was within 2.1 per cent on every day the whole law applied (27 December 2026).
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path
from statistics import median
from typing import Any

from ..build import Build
from ..tables import Column, Table
from .pastyear import CHANGED, days_of, waits

INPUT, FILE = "law_lengths", "law_lengths.jsonl"
COVERS = "the records without the time they were fetched"
START = "2001-01-01"   # the first day of the open packs of Norsk Lovtidend
HOW = ("announced", "wording", "added", "today", "carried", "typical")
LEAST_MEASURED = 0.6   # of the changes; 0.72 on 27 December 2026
_ISO = re.compile(r"\d{4}-\d{2}-\d{2}")
# An act that only changes, repeals or starts others says so in its first words. "Lov om fastsetjing og endring av kommunegrenser" and "Lov om endring av
# juridisk kjønn" are laws of their own, so "endring av" counts only first, and only when what is changed is a law.
_CHANGES_OTHERS = re.compile(r"^(?:(?:mellombels|midlertidig) )?(?:endringslov\b|(?:lov )?(?:om |av |til )?(?:(?:visse|nokre|enkelte|midlertidige|mellombelse) )?"
                             r"(?:(?:endring(?:er|ar)|forandring(?:er|ar)?|brigde|tillegg og endring(?:er|ar)) |(?:endring|endr\.|endre) (?:i |(?:av|til) .*(?:lov|nr\.))|(?:oppheving|opphevelse|ophævelse|opphevning) av ))", re.IGNORECASE)
_STARTS_OTHERS = re.compile(r"ikraftt?r|ikraftset|ikraftsett|ikrafttræd|i kraft|iverksett", re.IGNORECASE)
_FOR_A_TIME = re.compile(r"midlertidig|mellombels|tidsbegrens|lønnsnemndbehandling|lønnsnemnd.*tvisten\b|som følge av utbrudd|konsekvenser av utbrudd", re.IGNORECASE)
MONTHS = ("januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember")
_AFTER_THE_NAME = re.compile(r"\s(?:vert|blir|skal|er) opp?hev|\s(?:opp?heve[sr]|opp?hevast|opph[øæ]ves|opphører)\b|\s(?:med virkning|frå same|fra samme|når|§)|(?<!\d)[.;](?:\s|$)|,? (?:samt|og|og i) (?:lov|midlertidig|forskrift|i lov)|, lov\b|\s(?:med seinare|med senere|slik)\b", re.IGNORECASE)
_ADDED = re.compile(r"\W*(?:Paragrafen )?(?:tilføyd|tilføyes|føyd)", re.IGNORECASE)
_DECREED = re.compile(rf"\b(\d{{1,2}})\.? ({'|'.join(MONTHS)}) (\d{{4}}) nr\.? ?(\d+)", re.IGNORECASE)
_WAS_GONE = re.compile(r"\s[–-]\s*opp?hev\w*\W*$", re.IGNORECASE)
_BUT_NOT = re.compile(r"opp?hev.*\b(?:med unn?tak av|unntatt|med unnatak av|bortsett fr[aå]) (?:§|kap)", re.IGNORECASE)
_NAMED = re.compile(r"(\d{1,2})\.? (\w{3,9})\.? (\d{4}) nr\.? ?(\d+)")

LAW_SHEET = Table(
    name="law_sheet", sources=(INPUT, "repeals", "in_force_decrees", "law_graph"),
    description="A law that has applied at some time since 1 January 2001: one sheet in the stack of laws. Not acts that only change others, and not those made for a time only.",
    key=("law_id",), indexes=(("from_date",), ("to_date",)),
    columns=(
        Column("law_id", nullable=False), Column("title", description="for a law whose text is not in the open packs, what the act that repeals it calls it; null where it does not"),
        Column("from_date", nullable=False, description="the first day in force by Lovdata's field, or the day it was adopted where the field gives no day"),
        Column("to_date", description="the day it was repealed, by the act that says so; null for a law that applies"),
        Column("repealed_by", description="the act that repeals it; null for a law that applies"),
        Column("to_is_sure", "integer", description="1 when the day is known: the act or the decree that starts it gives one day. 0 when the act began to apply in parts (to_date is then the last of the days) or no day was found (to_date is then the day the act was adopted)"),
        Column("has_text", "integer", nullable=False, description="0 for a law announced before 2001 and repealed since: the open packs do not have it"),
    ))
LAW_SHEET_SECTION = Table(
    name="law_sheet_section", sources=(INPUT, "law_graph"),
    description="One section of a law in law_sheet, with its length after each change since 2001.",
    key=("law_id", "ordinal"),
    columns=(
        Column("law_id", nullable=False), Column("ordinal", "integer", nullable=False), Column("section", nullable=False, description="the number, in small letters and without the sign"),
        Column("to_date", description="the day it was taken out of a law that still applies; null otherwise"),
        Column("lengths", "json", nullable=False, description="[[day, characters, how]], the oldest first. how: announced (the law as it was announced), wording (a new wording of the whole section), added (the "
                                                              "section, or something in it, is new), today, carried (the length is not known, and is the same as after the change that follows) or typical (the middle length in the law)"),
    ))
TABLES = (LAW_SHEET, LAW_SHEET_SECTION)


def number_key(number: str | None) -> str:
    return re.sub(r"[§\s.]", "", number or "").lower()


def records_sha256(path: Path) -> str:
    import hashlib
    digest = hashlib.sha256()
    for line in path.read_text("utf-8").splitlines():
        record = json.loads(line)
        (record.get("provenance") or {}).pop("retrieved_at", None)
        digest.update(json.dumps(record, ensure_ascii=False, sort_keys=True).encode() + b"\n")
    return digest.hexdigest()


def first_day(raw: str | None, law_id: str) -> str:
    days = _ISO.findall(raw or "")
    return min(days) if days else law_id.split(":")[1][:10]


class Commencement:
    """The day an act began to apply. Most acts say "Kongen bestemmer", and the day is then in a decree in Norsk Lovtidend (``in_force_decrees``)."""

    def __init__(self, decrees: Iterable[Mapping[str, Any]]) -> None:
        self.days: dict[str, set[str]] = defaultdict(set)
        self.in_part: set[str] = set()
        for d in decrees:
            for act in d["laws"] if d["kind"] == "decree" else ():
                year, month, day, number = act.split(":")[1].split("-")
                first = _DECREED.search(d["title"] or "")   # a decree on several acts names each; one that only mentions the act says nothing of it
                if not first or (int(first[1]), MONTHS.index(first[2].lower()) + 1, first[3], first[4]) == (int(day), int(month), year, number):
                    self.days[act] |= {x for x in d["dates"] if x >= act.split(":")[1][:10]}
                    if d["in_part"]:
                        self.in_part.add(act)

    def of(self, act: str, raw: str | None) -> tuple[list[str], bool]:
        """The days in order, and whether there is one and it is sure. With no day known, the day the act was adopted.

        It is not sure when a decree starts only a part of the act, for the part it starts may be another. Nor is the day the act was adopted: an act that
        begins at once often says that some of it waits ("fra den tid straffeloven 2005 trer i kraft"), and the header gives only the first day."""
        days = sorted(set(_ISO.findall(raw or "")) | self.days.get(act, set()))   # an act can begin in part on the day it names, and the rest by a decree
        adopted = act.split(":")[1][:10]
        return (days, len(days) == 1 and days[0] != adopted and act not in self.in_part) if days else ([adopted], False)


def acts_on_others(title: str) -> bool:
    """An act that only changes, repeals or starts others, by its name. /tvilling/ counts these apart among the laws that apply (issue #1308)."""
    return bool(_CHANGES_OTHERS.search(title) or _STARTS_OTHERS.search(title[:80]))


def is_a_law(title: str | None) -> bool:
    """Not an act that only changes, repeals or starts others, and not one made for a time only."""
    return bool(title) and not acts_on_others(title) and not _FOR_A_TIME.search(title)


def named_in(words: str, law: str) -> str | None:
    """What the act that repeals a law calls it: the words after its day and number, "om verdipapirbørs (børsloven)". None when they are not there."""
    year, month, day, number = law.split(":")[1].split("-")
    numbered = rf"(?:nr\.? ?|nummer ){number}\b\.?,? " if number != "0" else ""
    said = re.search(rf"\b0?{int(day)}\.? {MONTHS[int(month) - 1]}\.? {year},? {numbered}((?:om|um|angående|angaaende|vedkommende|vedrørende|inneholdende|indeholdende) .+)", words, re.IGNORECASE)
    if not said:
        return None
    title = _AFTER_THE_NAME.split(said[1], maxsplit=1)[0].strip(" ,.:;–-")
    title = re.sub(r"[\s–-]+opp?hev\w*$", "", title)
    title += "." if re.search(r"\b(?:m\.?m|m\.v|o\.a|m\.fl)$", title) else ""
    return "Lov " + title[0].lower() + title[1:] if len(title) > 4 else None


def added_by(note: str, act: str) -> bool:
    """Whether the note says that this act put the section in: it begins with "Tilføyd", and the act is the first it names."""
    named = _NAMED.search(note) if _ADDED.match(note) else None
    own = re.fullmatch(r"\w+:(\d{4})-(\d{2})-(\d{2})-(\d+)", act)
    return bool(named and own and (named[3], int(named[1]), int(named[4])) == (own[1], int(own[3]), int(own[4])))


def lengths_of(now: int, events: list[tuple[str, str]], wordings: Mapping[str, list[tuple[str, int]]], begins: str, announced: int | None, added_on: str | None) -> tuple[list[list[Any]], int]:
    """[[day, characters, how]] for one section, worked out from today and back, and how many of its changes have a measured length.

    `events` are the changes in order as (day, act); `wordings` what each act says it does to the section, as (what, characters)."""
    out: list[list[Any]] = []
    length, how, measured = now, "today", 0
    for place in range(len(events) - 1, -1, -1):
        day, act = events[place]
        said = wordings.get(act, [])
        whole = [n for what, n in said if what == "whole"]
        more = sum(n for what, n in said if what == "add")
        if whole and place < len(events) - 1:
            length, how = max(1, whole[-1]), "wording"
        out.append([day, length, "added" if day == added_on or more and not whole else how])
        measured += bool(said) or day == added_on
        if day == added_on:
            return out[::-1], measured
        if whole:   # what it was before a wholly new wording: as announced when we have it, else the same
            length, how = (announced, "announced") if announced else (length, "carried")
        elif more:
            length, how = max(1, length - more), "carried"
        else:
            how = "carried"
    changes = out[::-1]
    already = [c for c in changes if c[0] <= begins]   # changed before the law began to apply: the section began with the newest of these
    if already:
        first = [begins, *already[-1][1:]]
    elif not changes:
        first = [begins, now, "today"]
    else:
        first = [begins, announced, "announced"] if announced else [begins, length, how]
    return [first, *(c for c in changes if c[0] > begins)], measured


def run(build: Build, options: Mapping[str, Any]) -> None:
    records = {r["law"]: r for line in Path(build.input(INPUT).path).read_text("utf-8").splitlines() if line.strip() for r in [json.loads(line)]}
    laws = {r["id"]: r for r in build.rows("document") if r["kind"] == "law"}
    last = max((r["in_force_as_of"] for r in laws.values() if r["in_force_as_of"]), default=START)
    starts = Commencement(json.loads(line) for line in Path(build.input("in_force_decrees").path).read_text("utf-8").splitlines() if line.strip())
    said_gone: dict[str, set[tuple[str, bool, str]]] = defaultdict(set)
    kept: set[str] = set()
    ended: dict[str, tuple[bool, str, str]] = {}
    called: dict[str, str] = {}
    for line in Path(build.input("repeals").path).read_text("utf-8").splitlines():
        r = json.loads(line) if line.strip() else {}
        # "Lov om grunnskolen – opphevd" in a list of laws says that it was repealed before, and is not the repeal.
        if str(r.get("document", "")).startswith("law:") and r["document"] not in laws and not _WAS_GONE.search(r.get("words") or ""):
            days, sure = starts.of(r["act"], r.get("date_in_force_raw"))
            if _BUT_NOT.search(r.get("words") or "") or r["document"] in (records.get(r["act"]) or {}).get("kept_back", ()):
                kept.add(r["document"])   # a part of the law applied longer than the rest, whatever another act says
            said_gone[r["document"]].add((days[-1], sure, r["act"]))
            if name := named_in(r.get("words") or "", r["document"]):
                called[r["document"]] = max(name, called.get(r["document"], ""), key=len)
    for document, found in said_gone.items():   # a sure day goes before one that is not. Acts with a sure day each that do not agree: the last is taken, and it is not sure
        surely = [f for f in found if f[1]]
        day, _, act = min(surely, key=lambda f: (f[0], f[2])) if surely and len({f[0] for f in surely}) == 1 else max(surely or found, key=lambda f: (f[0], f[2]))
        ended[document] = (len({f[0] for f in surely}) != 1 or document in kept, day, act)
    said: dict[tuple[str, str], dict[str, list[tuple[str, int]]]] = defaultdict(lambda: defaultdict(list))
    for act, r in records.items():
        for law, number, what, n in r["wordings"]:
            said[law, number][act].append((what, n))
    sections: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    gone_since: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for s in build.rows("section"):
        if s["document_id"] in laws:
            (gone_since if s["status"] == "repealed" else sections)[s["document_id"]].append(s)
    notes: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for r in build.rows("section_change"):
        if r["role"] == CHANGED and r["document_id"] in laws and r["act_id"]:   # the Constitution is changed by decisions announced as regulations
            notes[r["section_id"]].append(r)

    sheets: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    count: Counter[str] = Counter()

    def sheet(law: str, title: str | None, begins: str, ends: str | None, text: int, by: str | None = None, sure: bool | None = None) -> None:
        sheets.append({"law_id": law, "title": title, "from_date": begins, "to_date": ends, "repealed_by": by, "to_is_sure": None if sure is None else int(sure), "has_text": text})

    waiting: set[tuple[str, str]] = set()

    def changes_of(section: str) -> tuple[list[tuple[str, str]], str | None]:
        """The changes from 2001 on by the notes under a section, as (day, act) in order, and the day it was put in when a note says so."""
        events, added_on = {}, None
        for r in notes[section]:
            days = days_of(r["act_id"], [r["note"] or ""])
            if not days and waits(r["act_id"], [r["note"] or ""]):
                waiting.add((r["document_id"], r["act_id"]))   # adopted, and the day is not decided: the text is still the old one
                continue
            day = min(days) if days else starts.of(r["act_id"], records[r["act_id"]]["date_in_force_raw"] if r["act_id"] in records else None)[0][0]
            if START <= day <= last:
                events[day, r["act_id"]] = True
                if added_by(r["note"] or "", r["act_id"]):
                    added_on = day
        return sorted(events), added_on

    for law, d in sorted(laws.items()):
        if not is_a_law(d["title"]) or d["in_force_state"] == "not_in_force":
            continue
        begins = first_day(d["date_in_force_raw"], law)
        if begins > last:
            continue
        sheet(law, d["short_title"] or d["title"], begins, None, 1)
        announced = {number: n for number, n in records[law]["sections"]} if law in records else {}
        held, seen = [], set()
        for s in sorted(sections[law], key=lambda s: s["ordinal"]):
            number, now, (events, added_on) = number_key(s["number"]), max(1, len(s["text"] or "")), changes_of(s["id"])
            made, measured = lengths_of(now, events, said.get((law, number), {}) if number not in seen else {}, begins, announced.get(number) if number not in seen else None, added_on)
            count["changes"] += len(events)
            count["measured"] += measured
            seen.add(number)
            held.append({"law_id": law, "section": number, "to_date": None, "lengths": made})
        middle = int(median(h["lengths"][-1][1] for h in held)) if held else 300

        def was(number: str, before: Iterable[str]) -> tuple[int, str]:
            """How long a section was when it was taken out: its last whole wording, else as it was announced, else the middle length in the law."""
            wordings = [n for act in sorted(before) for what, n in said.get((law, number), {}).get(act, ()) if what == "whole"]
            return (max(1, wordings[-1]), "wording") if wordings else (max(1, announced[number]), "announced") if number in announced else (middle, "typical")

        for s in sorted(gone_since[law], key=lambda s: s["ordinal"]):   # the section stands in the law with a note that says when it was repealed
            number, (events, added_on) = number_key(s["number"]), changes_of(s["id"])
            if not events or events[-1][0] <= begins:
                continue   # gone before 2001, before the law began, or on a day no note says
            length, how = was(number, [act for _, act in events[:-1]])
            made, _ = lengths_of(length, events[:-1], said.get((law, number), {}), begins, announced.get(number), added_on)
            made = [[day, n, how if h == "today" else h] for day, n, h in made if day < events[-1][0]]
            seen.add(number)
            if made:
                held.append({"law_id": law, "section": number, "to_date": events[-1][0], "lengths": made})
                count["taken_out"] += 1
        for (other, number), by_act in said.items():   # what was taken out of a law that still applies
            if other != law or number in seen:
                continue
            gone = sorted(act for act, does in by_act.items() if any(what == "gone" for what, _ in does))
            if gone and begins <= (day := starts.of(gone[-1], records[gone[-1]]["date_in_force_raw"])[0][-1]) <= last:
                length, how = was(number, [act for act in by_act if act < gone[-1]])
                held.append({"law_id": law, "section": number, "to_date": day, "lengths": [[begins, max(1, length), how]]})
                count["taken_out"] += 1
        rows += [{**h, "ordinal": i} for i, h in enumerate(held)]
    twice: set[tuple[str, ...]] = set()
    for law, (unsure, day, by) in sorted(ended.items()):
        r = records.get(law)
        begins = starts.of(law, r["date_in_force_raw"])[0][0] if r else law.split(":")[1][:10]
        title = r["title"] if r else called.get(law)
        if day < START or r and begins >= day or not is_a_law(title or "Lov"):   # one whose name the repeal does not say is kept
            continue
        if not title and law.endswith("-0") and any(other != law and other.rsplit("-", 1)[0] == law.rsplit("-", 1)[0] and ended[other][2] == by for other in ended):
            count["named_twice"] += 1   # "fengselsloven av 12. desember 1958" is the law of that day the same act also names by its number
            continue
        same = (title or law, law.rsplit("-", 1)[1])   # two repeals can give one law two dates, one of them wrong: the same name and number in the same year is one law
        if not r and (law.split(":")[1][:4], *same) in twice:
            count["named_twice"] += 1
            continue
        twice.add((law.split(":")[1][:4], *same))
        sheet(law, title, begins, min(day, last), 1 if r else 0, by, not unsure and day <= last)
        rows += [{"law_id": law, "ordinal": i, "section": number, "to_date": None, "lengths": [[begins, n, "announced"]]} for i, (number, n) in enumerate(r["sections"] if r else ())]
    known = {s["law_id"] for s in sheets}
    no_end = sorted(law for law, r in records.items() if law not in laws and law not in ended and is_a_law(r["title"]))

    build.add(LAW_SHEET, sheets)
    build.add(LAW_SHEET_SECTION, rows)
    build.check_none("law stack: a law ends after it begins, and no day is after the pack's", [s["law_id"] for s in sheets if s["to_date"] and not s["from_date"] < s["to_date"] <= last or s["from_date"] > last])
    build.check_none("law stack: only a law from before 2001 is without its text", [s["law_id"] for s in sheets if not s["has_text"] and s["from_date"] >= START])
    today: Counter[str] = Counter()
    for r in rows:
        if not r["to_date"]:
            today[r["law_id"]] += r["lengths"][-1][1]
    build.check_none("law stack: the last length of every section that applies is today's text", [law for law in laws if law in known and today[law] != sum(max(1, len(s["text"] or "")) for s in sections[law])])
    build.check_none("law stack: every length has a day in order, is more than nothing and says how it is known",
                     [f"{r['law_id']} {r['section']}" for r in rows if [d for d, _, _ in r["lengths"]] != sorted(d for d, _, _ in r["lengths"]) or any(n < 1 or how not in HOW for _, n, how in r["lengths"])])
    share = count["measured"] / count["changes"] if count["changes"] else 1.0
    build.check("law stack: most changes have a measured length", share >= LEAST_MEASURED, f"{share:.2f} of {count['changes']}")
    build.notes["law_stack"] = {"from": START, "to": last, "laws": len(sheets), "laws_that_apply": sum(not s["to_date"] for s in sheets), "laws_repealed": sum(bool(s["to_date"]) for s in sheets), "laws_without_text": sum(not s["has_text"] for s in sheets),
                                "sections": len(rows), "changes": count["changes"], "changes_with_a_measured_length": count["measured"], "sections_taken_out": count["taken_out"], "laws_gone_with_no_repeal_found": len(no_end), "laws_named_twice": count["named_twice"], "changes_with_no_day_decided": len(waiting), "laws_repealed_on_a_sure_day": sum(s["to_is_sure"] or 0 for s in sheets)}


def compact(sheets: Iterable[Mapping[str, Any]], sections: Iterable[Mapping[str, Any]], day: Any) -> list[list[Any]]:
    """[[law_id, title, from, to, [[section, to, day, characters, day, characters, …]]]] with days counted from 1 January 2001: about a tenth of the size of the rows. A repealed law whose last day is not sure has the day the repealing act was adopted at the end."""
    held: dict[str, list[list[Any]]] = defaultdict(list)
    for r in sections:
        held[r["law_id"]].append([r["section"], day(r["to_date"]), *(v for d, n, _ in r["lengths"] for v in (day(d), n))])
    return [[s["law_id"], s["title"], day(s["from_date"]), day(s["to_date"]), held[s["law_id"]] if s["has_text"] else None,
             *([s["repealed_by"].split(":")[1][:10]] if s["to_is_sure"] == 0 else [])] for s in sheets]
