"""Signs that a law or a regulation could be simpler, looked for by a program (issue #1267). Nothing here reads a file: the step gives it the tables and the headers.

A sign is something that stands in the text, in the document's own header or in a register, and it leads to one kind of proposal. **Age is no sign.** The owner on 29 December 2026: rules that have
stood unchanged for thirty years are often the ones that matter most. How long a rule has stood, or stood unchanged, never makes it a finding; a test holds that. Only what a rule
says of itself counts: that it is temporary, that it ended on a day, that it is for a year that is over, or that its day of commencement is not set. A sign "no trace of use" was tried and is left out: it asked for twenty
years without a change, and was right in five of twelve.

Guards say what a finding must never lead to. A rule that gives somebody a right, that forty others lean on, or that is part of the constitution, is never proposed cleared away: the finding becomes
a question to the ministry. How often each sign is right was measured by two AI readers on small samples (``docs/lab/2026-12-29-simplification-signals.md``); no lawyer has read them.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any

METHOD, METHOD_VERSION = "signs_in_text_header_and_registers", 1
# What a finding proposes, and the sign that leads to it.
LANES: dict[str, tuple[str, ...]] = {
    "clear": ("expired", "year_over", "old_decision"),
    "settle": ("never_in_force", "temporary", "basis_repealed", "dead_references", "body_renamed"),
    "merge": ("near_copies", "many_small"),
    "align": ("same_rule_other_numbers", "same_word_other_meaning"),
    "digital": ("asks_for_paper", "heavy_form"),
    "plain": ("heavy_text",),
    "ask": (),  # a question: what would be cleared away if no guard spoke against it
}
LANE_OF = {sign: lane for lane, signs in LANES.items() for sign in signs}
SIGNS = tuple(LANE_OF)
# What two AI models said of a drawn sample of each sign on 29 December 2026: whether it can lead to something. ``docs/lab/results/simplification/readings.jsonl`` has every answer, and a test counts them.
SAMPLE: dict[str, dict[str, int]] = {
    "never_in_force": {"read": 12, "both_yes": 7, "both_no": 0, "split": 5},
    "expired": {"read": 5, "both_yes": 5, "both_no": 0, "split": 0},
    "year_over": {"read": 12, "both_yes": 12, "both_no": 0, "split": 0},
    "temporary": {"read": 12, "both_yes": 12, "both_no": 0, "split": 0},
    "old_decision": {"read": 12, "both_yes": 12, "both_no": 0, "split": 0},
    "basis_repealed": {"read": 12, "both_yes": 12, "both_no": 0, "split": 0},
    "dead_references": {"read": 12, "both_yes": 8, "both_no": 3, "split": 1},
    "body_renamed": {"read": 12, "both_yes": 9, "both_no": 3, "split": 0},
    "near_copies": {"read": 12, "both_yes": 9, "both_no": 2, "split": 1},
    "many_small": {"read": 12, "both_yes": 6, "both_no": 4, "split": 2},
    "same_rule_other_numbers": {"read": 11, "both_yes": 8, "both_no": 2, "split": 1},
    "same_word_other_meaning": {"read": 12, "both_yes": 6, "both_no": 5, "split": 1},
    "asks_for_paper": {"read": 12, "both_yes": 5, "both_no": 4, "split": 3},
    "heavy_form": {"read": 12, "both_yes": 10, "both_no": 1, "split": 1},
    "heavy_text": {"read": 12, "both_yes": 4, "both_no": 4, "split": 4},
}
# The signs whose own rule was changed after the sample was read. The page says so beside the sample.
REMADE = frozenset({"never_in_force", "year_over", "temporary", "heavy_text"})
GUARDS = ("constitution", "right", "penalty", "safety", "eea", "leaned_on")
NEVER_CLEARED = frozenset({"constitution", "right", "leaned_on"})
CONSTITUTION = frozenset({"law:1814-05-17-0", "law:1999-05-21-30", "law:1992-11-27-109"})  # the Constitution, the Human Rights Act, the EEA Act
# Forty-one laws the country rests on, chosen before the signs were tried. Many are old and few have changed much. None of them is ever proposed cleared away.
FOUNDATIONS = frozenset("law:" + key for key in (
    "1814-05-17-0 1999-05-21-30 1687-04-15-0 1918-05-31-4 1979-05-18-18 1969-06-13-26 1988-05-13-27 2005-05-20-28 1981-05-22-25 2005-06-17-90 1915-08-13-5 1981-04-08-7 2005-06-17-62 "
    "1967-02-10-0 2006-05-19-16 1961-06-16-15 1968-11-29-0 1965-06-18-6 1974-06-28-58 2005-06-10-51 2008-05-15-35 1992-11-27-109 1999-03-26-17 1939-02-17-1 1989-06-16-69 2014-06-20-27 "
    "1999-07-02-63 1999-07-02-62 1997-02-28-19 2009-12-18-131 2017-06-16-51 2010-03-26-9 1957-06-28-16 1995-05-12-23 2007-06-15-40 2005-06-17-85 1987-06-12-56 2018-06-22-83 "
    "2023-06-09-30 1898-12-10-1 1921-05-13-2"
).split())

YEARS_OVER = 4
FEWEST_DEAD, LEANED_ON_BY = 3, 40
COPY_WORDS, COPY_LONGEST, COPY_LIKENESS = 45, 900, 0.72
SMALL_WORDS, FEWEST_SMALL, MOST_SMALL = 700, 5, 40
FEWEST_MEANINGS = 4
LONG_SENTENCE, HEAVIEST = 60, 300
FORM_HOURS, PAPER_FORM_HOURS = 2000, 20

_I = re.IGNORECASE
_DECISION = re.compile(r"^(?:delvis |del-)?(?:ikraft|i kraft|iverks|delegering|delegasjon|overføring av (?:myndighet|oppgave)|fordeling av (?:myndighet|ansvar)|instruks|vedtak om|kunngjøring|fastsett|justering|endring|.{0,40}delegering av)|ikrafttred|ikraftset|\bendring(?:er|ar)? i\b", _I)
_AMENDS = re.compile(r"\bom (?:midlertidige )?(?:endring|opphevelse|oppheving)|endringslov", _I)
_TEMPORARY = re.compile(r"\bmidl(?:ertidig|\.)|økonomiske tiltak i møte|omsetningsfall|innreisekarantene|avbrutt permittering", _I)
_TREATY = re.compile(r"\boverenskomst|konvensjon|\bavtale (?:mellom|med)|\btraktat|protokoll", _I)
_EEA = re.compile(r"EØS-avtalen|direktiv|forordning \(E|rådsforordning|\b(?:EF|EU|EØF)\b")


def names_eea(text: str) -> bool:
    return bool(_EEA.search(text))


_ARTICLE = re.compile(r"§?\s*(?:art|lk-|eøsl|ctt)", _I)  # a convention or an EU act printed inside a Norwegian law
_GUARD_WORDS = {
    "right": re.compile(r"\bhar (?:\w+ ){0,2}rett (?:til|på)|\bhar krav på|\brett til (?:å|nødvendig|gratis)|\bhar rett\b", _I),
    "penalty": re.compile(r"\bstraffes\b|\bfengsel\b|\bbøter\b|\bbot\b|straffast", _I),
    "safety": re.compile(r"\b(?:liv og helse|fare for liv|sikkerhet(?:en)? (?:for|til)|brann|eksplosjon|smitt|ulykke|strål|barnets beste|vold|overgrep)", _I),
}
_MONTHS = {m: i for i, m in enumerate("januar februar mars april mai juni juli august september oktober november desember".split(), 1)}


@dataclass
class Rule:
    """A law or a regulation with what its header says and who uses it."""

    id: str
    kind: str
    title: str
    short: str
    ministry: str | None
    in_force: str       # the header's own words
    changed_on: str     # the header's own words
    basis: tuple[str, ...]
    eea: bool
    words: int
    year: int
    changed: int
    decision: bool
    amends: bool
    spent: bool = False  # its title says that it is temporary: the only useful thing to ask is when it ends
    sections: list[Mapping[str, Any]] = field(default_factory=list)
    used_by: set[str] = field(default_factory=set)
    forms: int = 0

    @property
    def name(self) -> str:
        return re.sub(r"\s*[–-]\s*[\w.]{1,12}$", "", self.short or self.title)

    @property
    def said(self) -> str:
        return f"{self.title} {self.short}"


@dataclass(frozen=True)
class Sources:
    """The tables of the build this reads, and two things read beside them. ``headers`` is by document: in_force, changed_on, basis, eea and words."""

    today: str
    documents: Iterable[Mapping[str, Any]]
    sections: Iterable[Mapping[str, Any]]
    references: Iterable[Mapping[str, Any]]
    headers: Mapping[str, Mapping[str, Any]]
    repeals: Iterable[Mapping[str, Any]] = ()
    dead: Iterable[Mapping[str, Any]] = ()
    forms: Iterable[Mapping[str, Any]] = ()
    form_links: Iterable[Mapping[str, Any]] = ()


def document_of(address: str) -> str | None:
    """The id of the document in ``lov/2001-01-01-1/§2``."""
    m = re.match(r"(lov|forskrift)/(\d{4}-\d\d-\d\d)(?:-(\d+))?", address)
    if not m:
        return None
    return f"law:{m[2]}-{m[3] or 0}" if m[1] == "lov" else f"forskrift:{m[2]}" + (f"-{m[3]}" if m[3] else "")


def _day(words: str) -> str | None:
    m = re.match(r"(\d{1,2})\.? ?(\w+) (\d{4})", words)
    return f"{m[3]}-{_MONTHS[m[2].lower()]:02}-{int(m[1]):02}" if m and m[2].lower() in _MONTHS else None


def _around(text: str, a: int, b: int, pad: int = 110) -> str:
    x, y = max(0, a - pad), min(len(text), b + pad)
    return ("…" if x else "") + " ".join(text[x:y].split()) + ("…" if y < len(text) else "")


def _start(text: str, longest: int = 420) -> str:
    text = " ".join(text.split())
    return text if len(text) <= longest else text[:longest].rsplit(" ", 1)[0] + " …"


def thousands(n: float) -> str:
    return f"{round(n):,}".replace(",", " ")


def _place(section_id: str) -> list[str | int]:
    """Where a section stands, for sorting: § 2 before § 10. The tables have no fixed order, and a finding must get the same id and the same first section every time."""
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", section_id)]


def _groups(pairs: Iterable[tuple[str, str]]) -> list[list[str]]:
    """Everything tied together by the pairs, group by group, in a fixed order."""
    parent: dict[str, str] = {}

    def root(x: str) -> str:
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in pairs:
        parent[root(a)] = root(b)
    groups = defaultdict(list)
    for x in sorted(parent):
        groups[root(x)].append(x)
    return sorted(groups.values())


class Corpus:
    """The laws and regulations with their sections, who uses them, and what has been repealed."""

    def __init__(self, sources: Sources) -> None:
        self.today, self.now = sources.today, int(sources.today[:4])
        self.sources = sources
        self.rules: dict[str, Rule] = {}
        for d in sources.documents:
            head = sources.headers.get(d["id"], {})
            year = int(re.search(r"\d{4}", d["lov_id"] or d["id"])[0])
            changed = re.search(r"\d{4}", head.get("changed_on") or "")
            title = d["title"] or d["short_title"] or d["id"]
            rule = Rule(id=d["id"], kind=d["kind"], title=title, short=d["short_title"] or "", ministry=(d["ministries"] or [None])[0], in_force=head.get("in_force") or "",
                        changed_on=head.get("changed_on") or "", basis=tuple(head.get("basis") or ()), eea=bool(head.get("eea")) or bool(_EEA.search(title)), words=head.get("words") or 0, year=year,
                        changed=int(changed[0]) if changed else year, decision=bool(_DECISION.search(title)), amends=bool(_AMENDS.search(title)))
            rule.spent = not rule.decision and bool(_TEMPORARY.search(title))
            self.rules[d["id"]] = rule
        self.section: dict[str, Mapping[str, Any]] = {}
        for s in sorted(sources.sections, key=lambda s: _place(s["id"])):
            if s["document_id"] in self.rules:
                self.section[s["id"]] = s = {**s, "text": s["text"] or "", "title": s["title"] or ""}
                self.rules[s["document_id"]].sections.append(s)
        self.under: dict[str, set[str]] = defaultdict(set)  # by section: the regulations made with it as their basis
        self.section_used_by: dict[str, set[str]] = defaultdict(set)
        for r in sources.references:
            to, frm = r["to_document_id"], r["from_document_id"]
            if to in self.rules and frm in self.rules and to != frm:
                self.rules[to].used_by.add(frm)
                if r["to_id"] in self.section:
                    self.section_used_by[r["to_id"]].add(frm)
                    if r["type"] == "HJEMLER" and r["from_id"] in self.rules:
                        self.under[r["to_id"]].add(frm)
        self.links = defaultdict(set)
        for link in sources.form_links:
            if link["to_document_id"] in self.rules:
                self.links[link["form_id"]].add((link["to_document_id"], link["to_id"] if link["to_id"] in self.section else None))
        for ties in self.links.values():
            for document in {d for d, _ in ties}:
                self.rules[document].forms += 1
        self.repealed: dict[str, dict[str, Any]] = {}
        for r in sources.repeals:
            said = re.search(r"\d{4}", r.get("date_in_force_raw") or "") or re.search(r"\d{4}", r["act"])
            year = int(said[0])
            if r["document"] not in self.repealed or year < self.repealed[r["document"]]["year"]:
                self.repealed[r["document"]] = {"year": year, "act": r["act"], "title": r["act_title"], "words": r["words"]}

    def guards(self, rule: Rule, sections: Iterable[Mapping[str, Any]]) -> list[str]:
        text = " ".join(s["text"] for s in sections)
        held = {name for name, words in _GUARD_WORDS.items() if words.search(text)}
        if rule.id in CONSTITUTION:
            held.add("constitution")
        if rule.eea:
            held.add("eea")
        if len(rule.used_by) >= LEANED_ON_BY:
            held.add("leaned_on")
        return [g for g in GUARDS if g in held]

    def plain(self) -> Iterator[Rule]:
        """The rules that are neither a decision nor an act that only changes others."""
        return (r for r in self.rules.values() if not r.decision and not r.amends)

    def whole(self, sign: str, rule: Rule, why: str, quotes: Iterable[str] = (), facts: Mapping[str, Any] | None = None) -> dict[str, Any]:
        return self.finding(sign, rule, [], why, quotes, facts)

    def finding(self, sign: str, rule: Rule, sections: list[Mapping[str, Any]], why: str, quotes: Iterable[str] = (), facts: Mapping[str, Any] | None = None,
                also: Iterable[Mapping[str, Any]] = (), apart: str = "") -> dict[str, Any]:
        guards = self.guards(rule, sections or rule.sections)
        lane = LANE_OF[sign]
        if lane == "clear" and (NEVER_CLEARED & set(guards) or rule.id in FOUNDATIONS):
            lane = "ask"
        key = "|".join([sign, rule.id, *(s["id"] for s in sections), apart])
        return {
            "id": "simpler:" + hashlib.sha256(key.encode()).hexdigest()[:16], "sign": sign, "lane": lane, "document_id": rule.id, "section_ids": [s["id"] for s in sections[:12]], "sections": len(sections),
            "why": why, "quotes": [q for q in quotes if q][:6], "facts": dict(facts or {}), "guards": guards, "also": list(also)[:14], "used_by": len(rule.used_by), "forms": rule.forms,
            "made": rule.year, "changed": rule.changed, "signs": 0, "method": METHOD, "method_version": METHOD_VERSION, "review_status": "unreviewed",
        }


Finder = Callable[[Corpus], Iterator[dict[str, Any]]]


# ---- clear away --------------------------------------------------------------------------------------------------------------------------------------------------
def never_in_force(c: Corpus) -> Iterator[dict[str, Any]]:
    """The header still says that the King or the ministry decides the day. How long that has been so is not asked."""
    for r in c.rules.values():
        if (r.decision and r.kind != "law") or not re.search(r"(?:Kongen|departementet) (?:bestemmer|fastset)", r.in_force, _I):
            continue
        whole = not re.search(r"\d{4}", r.in_force)
        yield c.whole("never_in_force", r, f"{'Loven' if r.kind == 'law' else 'Forskriften'} er {'ikke' if whole else 'bare delvis'} satt i kraft, ifølge dokumentet selv. Datoen for {'den' if whole else 'resten'} er ikke bestemt.",
                      [f"I kraft fra: {r.in_force}"], {"whole": whole})


_UNTIL = re.compile(r"\b(gjelder|gjeld|gjelde|varer|opphører(?: å gjelde)?|oppheves|blir oppheva|faller bort)\b (?:bare |kun |likevel )?(?:(?:fram |frem )?til (?:og med )?|den |fra )?(?:den )?(\d{1,2}\. ?\w+ \d{4})(?=[.\n, ]|$)")
_ANOTHER_THING_ENDS = re.compile(r"\b[Ff]orskrift(?:er)? (?:\d|av|om|nr)|\blov (?:\d|av|om)|§|[Kk]apittel|[Vv]edlegg|\bfor\b|som |punkt|ledd|[Bb]estemmels|[Uu]nntak|[Kk]rav|[Tt]illatels|[Gg]odkjen|[Dd]ispens")


def _says_it_ended(section: Mapping[str, Any], today: str) -> tuple[re.Match[str], str] | None:
    """The words where a section says that the whole act it stands in holds until a day that is past."""
    text = section["text"]
    for m in _UNTIL.finditer(text):
        until = _day(m[2])
        before = text[max(text.rfind(". ", 0, m.start()), text.rfind("\n", 0, m.start())) + 1:m.start()]
        ends = m[1][:3] in ("opp", "bli", "fal")
        if not until or until >= today or re.match("art", section["title"], _I) or _ANOTHER_THING_ENDS.search(before + text[m.end():m.end() + 25]):
            continue
        if re.search(r"(?:[Ff]orskrift(?:en|a)|[Ll]ov(?:en|a)|[Dd]enne) *$", before) if ends else re.search(r"\btil\b", m[0]):
            return m, until
    return None


def expired(c: Corpus) -> Iterator[dict[str, Any]]:
    for r in c.rules.values():
        m = re.search(r"\d{4}-\d\d-\d\d\s*[–-]\s*(\d{4}-\d\d-\d\d)", r.in_force)
        if m and m[1] < c.today:
            yield c.whole("expired", r, f"Skulle gjelde til {say_day(m[1])}.", [f"I kraft: {r.in_force}"], {"until": m[1]})
            continue
        if r.kind == "law" and not re.search("midlertidig", r.title, _I):
            continue
        for s in r.sections:
            if (len(r.sections) <= 3 or re.search("kraft|virke|gjeld|varighet|opphev|opphør|tid", s["title"], _I)) and (found := _says_it_ended(s, c.today)):
                yield c.finding("expired", r, [s], f"Teksten sier at den gjelder til {found[0][2]}.", [_around(s["text"], *found[0].span())], {"until": found[1]})
                break


def year_over(c: Corpus) -> Iterator[dict[str, Any]]:
    """The title names the year the regulation is for, and that year is over."""
    for r in c.rules.values():
        if r.kind == "law" or r.decision or not re.search(r"\bfor\b|\bi\b|året|sesongen", r.title):
            continue
        if re.search(r"\bfra\b (?:og med )?\d{4}|etter \d{4}|siden|protokoll|konvensjon|avtale|kode|versjon", r.title, _I):
            continue
        without_dates = re.sub(r"\d{1,2}\. ?\w+ \d{4}|\(E[UØF]+\)[^,;]*|\d{4}/\d+|nr\.? \d+", "", r.title)
        years = [int(y) for y in re.findall(r"(?<![\d.])(?<!nr\. )(20[0-2]\d|19[4-9]\d)(?!/\d{3}|\d)", without_dates)]
        if years and max(years) <= c.now - YEARS_OVER:
            yield c.whole("year_over", r, f"Tittelen gjelder {max(years)}, og det året er over.", [r.title], {"until": str(max(years))})


def _says_when_it_ends(r: Rule, today: str) -> bool:
    """A day to come, in the header or in a sentence that gives a last day."""
    days = [m[1] for m in re.finditer(r"[–-]\s*(\d{4}-\d\d-\d\d)", r.in_force)] + [_day(m[2]) for s in r.sections for m in _UNTIL.finditer(s["text"])]
    return any(day and day >= today for day in days)


def temporary(c: Corpus) -> Iterator[dict[str, Any]]:
    """Its own title says that it is temporary, and it does not say when it ends. How long it has stood is not asked. One whose last day is past is ``expired``."""
    seen = {f["document_id"] for f in (*expired(c), *year_over(c))}
    for r in c.rules.values():
        if r.spent and r.id not in seen and re.search("midl", r.title, _I) and not r.amends and not _says_when_it_ends(r, c.today):
            yield c.whole("temporary", r, "Kalles midlertidig, men vi finner ikke at den sier når den slutter.", [r.title])


# ---- find out or put right ---------------------------------------------------------------------------------------------------------------------------------------
_ABOUT_TRANSITION = re.compile(r"overgang|ikraft|opphev|i kraft|slutt|forskrift", _I)
_STILL_HOLDS = re.compile(r"[^.\n]{0,140}[Ff]orskrift\w*[^.\n]{0,160}(?:gjelder|gjeld|består|står ved lag|opprettholdes|virkning)[^.\n]{0,120}\.?")


def _carried_on(act: Rule | None) -> dict[str, str] | None:
    """Where the act that repealed the basis says that regulations made under the old one still hold."""
    for s in act.sections if act else ():
        if not _ABOUT_TRANSITION.search(s["title"]):
            continue
        m = _STILL_HOLDS.search(s["text"])
        if m and re.search(r"medhold|hjemmel|heimel|gitt|gjeve|fastsatt|fastsett|etter lov", m[0]) and not re.search(r"kan i forskrift|kan gi forskrift|skal gjelde for|ikke skal gjelde", m[0]):
            return {"section_id": s["id"], "words": m[0].strip()}
    return None


def basis_gone(c: Corpus) -> Iterator[dict[str, Any]]:
    """Every law or regulation the header gives as basis was repealed by words in Norsk Lovtidend. One that is only missing from the data does not count."""
    carried: dict[str, dict[str, str] | None] = {}
    for r in c.rules.values():
        bases = {document_of(a) for a in r.basis} - {None}
        if r.kind == "law" or not bases or not all(b not in c.rules and b in c.repealed for b in bases):
            continue
        last = max(sorted(bases), key=lambda b: c.repealed[b]["year"])
        act = c.repealed[last]
        if act["act"] not in carried:
            carried[act["act"]] = _carried_on(c.rules.get(act["act"]))
        still = carried[act["act"]]
        decision = r.decision or bool(re.search("delegering|delegasjon|myndighet", r.said, _I))
        yield c.whole("old_decision" if decision else "basis_repealed", r,
                      f"{'Loven' if last.startswith('law') else 'Forskriften'} som {'vedtaket' if decision else 'forskriften'} bygger på, ble vedtatt opphevet i {act['year']}."
                      + (" Den nye loven sier at gamle forskrifter gjelder videre." if still else ""),
                      [_start(act["words"] or "", 260)], {"repealed": act["year"], "act": act["act"], "act_title": act["title"], "basis": sorted(bases), "carried_on": still})


# (the old name in the text, the old name in words, who has the task now, since)
BODIES = tuple((re.compile(rf"(?<![\w-])(?:{words})(?!\w)", _I), old, new, year) for words, old, new, year in (
    (r"fylkesmann(?:en|a)?|fylkesmenn(?:ene|a)?", "Fylkesmannen", "Statsforvalteren", 2021),
    (r"l[iy]gningskontor\w*|likningskontor\w*|fylkesskattekontor\w*", "Ligningskontoret og fylkesskattekontoret", "Skattekontoret", 2008),
    (r"(?:fylkes)?trygdekontor\w*|rikstrygdeverket", "Trygdekontoret og Rikstrygdeverket", "Nav", 2006),
    (r"aetat|arbeidskontor(?:et)?", "Aetat og arbeidskontoret", "Nav", 2006),
    (r"herredsrett\w*|byrett\w*", "Herredsretten og byretten", "Tingretten", 2002),
    (r"kredittilsyn\w*", "Kredittilsynet", "Finanstilsynet", 2009),
    (r"oljedirektorat\w*", "Oljedirektoratet", "Sokkeldirektoratet", 2024),
    (r"petroleumstilsyn\w*", "Petroleumstilsynet", "Havindustritilsynet", 2024),
    (r"statens forurensningstilsyn|direktoratet for naturforvaltning", "SFT og Direktoratet for naturforvaltning", "Miljødirektoratet", 2013),
    (r"post- og teletilsyn\w*", "Post- og teletilsynet", "Nasjonal kommunikasjonsmyndighet", 2015),
    (r"toll- og avgiftsdirektorat\w*", "Toll- og avgiftsdirektoratet", "Tolldirektoratet", 2016),
    (r"sosial- og helsedirektorat\w*", "Sosial- og helsedirektoratet", "Helsedirektoratet", 2008),
    (r"(?:statens )?næringsmiddeltilsyn\w*|dyrehelsetilsyn\w*|fiskeridirektoratets kontrollverk", "Næringsmiddeltilsynet og Dyrehelsetilsynet", "Mattilsynet", 2004),
    (r"fylkesnemnd\w* for (?:barnevern|sosiale)[\w ]*", "Fylkesnemnda for barnevern", "Barneverns- og helsenemnda", 2023),
    (r"(?:kommunale? )?skatteoppkrever\w*|kommunekasserer\w*", "Skatteoppkreveren i kommunen", "Skatteetaten", 2020),
    (r"fylkeslege\w*", "Fylkeslegen", "Statsforvalteren", 2003),
))


# What the names above begin with. Looked for first, since sixteen patterns over every section are slow. A test holds that every pattern has its beginning here.
BODY_BEGINNINGS = ("fylkesm", "gningskontor", "likningskontor", "fylkesskattekontor", "trygdekontor", "rikstrygdeverket", "aetat", "arbeidskontor", "herredsrett", "byrett", "kredittilsyn", "oljedirektorat", "petroleumstilsyn",
                   "forurensningstilsyn", "naturforvaltning", "teletilsyn", "avgiftsdirektorat", "helsedirektorat", "næringsmiddeltilsyn", "dyrehelsetilsyn", "kontrollverk", "fylkesnemnd", "skatteoppkrever", "kommunekasserer", "fylkeslege")


def _names_a_body(text: str) -> bool:
    text = text.lower()
    return any(name in text for name in BODY_BEGINNINGS)


def body_renamed(c: Corpus) -> Iterator[dict[str, Any]]:
    for r in c.plain():
        if r.spent or r.id in CONSTITUTION or _TREATY.search(r.title) or re.search(r"omorganisering|fullmakt til|retningslinjer om opprettelse", r.title, _I):
            continue
        texts = [s for s in r.sections if _names_a_body(s["text"]) and not re.search(r"overgang|ikraft|opphev|endring", s["title"], _I)
                 and not re.search(r"oppheves følgende|blir desse forskriftene|følgende .{0,40}oppheves|erstatte[rs]", s["text"][:300])]
        for words, old, new, year in BODIES:
            hits = [(s, m) for s in texts if (m := words.search(s["text"])) and new.lower() not in s["text"].lower()
                    and not re.search(rf"tidligere|dåverende|fram til|frem til|før {year}", s["text"][max(0, m.start() - 60):m.end() + 40], _I)]
            if hits:
                yield c.finding("body_renamed", r, [s for s, _ in hits], f"Gir {old} en oppgave. Oppgaven ligger nå hos {new} (fra {year}).", [_around(s["text"], *m.span()) for s, m in hits],
                                {"old": old, "new": new, "since": year}, apart=old)


def dead_references(c: Corpus) -> Iterator[dict[str, Any]]:
    """Rules with several references to what is repealed or gone. The references themselves stand on the page of possible faults."""
    by = defaultdict(list)
    for row in sorted(c.sources.dead, key=lambda row: (_place(row["section_id"]), row["citation"])):
        if not row["set_aside"] and row["section_id"] in c.section:
            by[row["document_id"]].append(row)
    for document, rows in by.items():
        r = c.rules.get(document)
        if r is None or r.spent or r.decision or r.amends or len(rows) < FEWEST_DEAD or re.search("ikrafttre", r.title, _I):
            continue
        sections = [c.section[i] for i in dict.fromkeys(row["section_id"] for row in rows)]
        yield c.finding("dead_references", r, sections, f"{len(rows)} henvisninger går til regler som er opphevet, eller som vi ikke finner.", [f"«{row['citation']}»" for row in rows], {"references": len(rows)})


# ---- merge and align ---------------------------------------------------------------------------------------------------------------------------------------------
_NOT_A_RULE = re.compile(r"ikraft|i kraft|iverks|overgang|endring|opphev|definisjon", _I)
_WORD = re.compile(r"[a-zæøå]+|\d+(?:[.,]\d+)?", _I)


def _near_copies(c: Corpus) -> list[list[str]]:
    """Groups of sections whose runs of three words are at least ``COPY_LIKENESS`` the same, with every number read as the same sign.

    The rarest runs of a section are looked up first. Two sections that are so alike must share one of the first few, so no pair is missed and few are compared."""
    runs: dict[str, frozenset[tuple[str, ...]]] = {}
    for r in c.plain():
        if r.spent:
            continue
        for s in r.sections:
            if _NOT_A_RULE.search(s["title"]) or re.match(r"(?:artikkel|art)\b", s["title"], _I):
                continue
            words = ["#" if w[0].isdigit() else w.lower() for w in _WORD.findall(s["text"])]
            if COPY_WORDS <= len(words) <= COPY_LONGEST:
                runs[s["id"]] = frozenset(zip(words, words[1:], words[2:]))
    common = Counter(run for found in runs.values() for run in found)
    at: dict[tuple[str, ...], list[str]] = defaultdict(list)
    pairs = []
    for one in sorted(runs, key=lambda i: (len(runs[i]), i)):
        mine = runs[one]
        rarest = sorted(mine, key=lambda run: (common[run], run))[:len(mine) - int(COPY_LIKENESS * len(mine)) + 1]
        for other in {o for run in rarest if common[run] > 1 for o in at[run]}:
            theirs = runs[other]
            if len(theirs) >= COPY_LIKENESS * len(mine) and (same := len(mine & theirs)) >= COPY_LIKENESS * (len(mine) + len(theirs) - same):
                pairs.append((other, one))
        for run in rarest:
            if common[run] > 1:
                at[run].append(one)
    return _groups(sorted(pairs))


def _stem(title: str) -> str:
    return re.sub(r"\W+", " ", re.sub(r"\d+", "", title.lower())).strip()


def _other(c: Corpus, section: Mapping[str, Any], words: str | None = None) -> dict[str, Any]:
    return {"document_id": section["document_id"], "section_id": section["id"], "words": _start(section["text"] if words is None else words, 420 if words is None else 300)}


def _copies(c: Corpus) -> Iterator[dict[str, Any]]:
    groups = _near_copies(c)
    yield from _same_rulebooks(c, groups)
    yield from _other_numbers(c, groups)


def _same_rulebooks(c: Corpus, groups: list[list[str]]) -> Iterator[dict[str, Any]]:
    shared: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)
    for group in groups:
        first: dict[str, str] = {}
        for section in group:
            first.setdefault(c.section[section]["document_id"], section)
        documents = sorted(first)
        for i, a in enumerate(documents):
            for b in documents[i + 1:]:
                shared[a, b].append((first[a], first[b]))
    long_ones = {i: sum(len(s["text"].split()) >= COPY_WORDS for s in r.sections) for i, r in c.rules.items()}
    alike = [(a, b) for (a, b), pairs in sorted(shared.items()) if len(pairs) >= 3 and len(pairs) >= .35 * max(1, min(long_ones[a], long_ones[b]))]
    for family in _groups(alike):
        rules, members = [c.rules[i] for i in family], set(family)
        # The same regulation made again for another year is no copy to merge.
        if len({_stem(r.title) for r in rules}) <= max(1, len(rules) // 3) or len({_stem(r.name) for r in rules}) < 2 or (len(rules) == 2 and all(re.search(r"midl|20[12]\d", r.said) for r in rules)):
            continue
        between = {k: v for k, v in shared.items() if set(k) <= members}
        most = max(sorted(between), key=lambda k: len(between[k]))
        copies = {s for pairs in between.values() for pair in pairs for s in pair}
        one, two = min(between[most], key=lambda p: (abs(len(c.section[p[0]]["text"].split()) - 90), p))
        if c.rules[c.section[one]["document_id"]].kind != "law" and c.rules[c.section[two]["document_id"]].kind == "law":
            one, two = two, one
        a, b = c.section[one], c.section[two]
        rest = sorted((r for r in rules if r.id not in (a["document_id"], b["document_id"])), key=lambda r: (r.kind != "law", -len(r.used_by), r.id))
        yield c.finding("near_copies", c.rules[a["document_id"]], [a], f"{len(rules)} regelverk har mange paragrafer som er nesten like, {thousands(len(copies))} paragrafer til sammen.", [_start(a["text"])],
                        {"documents": len(rules), "copies": len(copies), "words": sum(len(c.section[s]["text"].split()) for s in copies), "pairs": len(between[most])},
                        [_other(c, b), *({"document_id": r.id} for r in rest)])


_NUMBER_WORDS = {"en": 1, "ett": 1, "ei": 1, "to": 2, "tre": 3, "fire": 4, "fem": 5, "seks": 6, "sju": 7, "syv": 7, "åtte": 8, "ni": 9, "ti": 10, "tolv": 12, "fjorten": 14, "tjue": 20, "tretti": 30}
_UNITS = {"virkedag": "virkedager", "arbeidsdag": "arbeidsdager", "uke": "uker", "dag": "dager", "måned": "måneder", "år": "år", "prosent": "prosent", "pst": "prosent", "kron": "kroner", "time": "timer"}
_LIMIT = re.compile(rf"\b(\d+(?:,\d+)?|{'|'.join(_NUMBER_WORDS)})\s+({'|'.join(_UNITS)})(?:er|ar|a|en|et|r|s)?\b")


def limits(text: str) -> tuple[tuple[str, str], ...]:
    """The deadlines, shares and sums in a text, as (number, unit)."""
    text = re.sub(r"(?<=\d)[\s\u00a0](?=\d{3}\b)", "", text.lower()).replace("\u00a0", " ").replace("%", " prosent")
    text = re.sub(r"(\d+) (\d)/(\d)", lambda m: f"{int(m[1]) + int(m[2]) / max(1, int(m[3]))}".replace(".", ","), text)
    return tuple(sorted((str(_NUMBER_WORDS.get(n, n)), _UNITS[u]) for n, u in _LIMIT.findall(text)))


def _other_numbers(c: Corpus, groups: list[list[str]]) -> Iterator[dict[str, Any]]:
    for group in groups:
        first: dict[str, Mapping[str, Any]] = {}
        for i in group:
            first.setdefault(c.section[i]["document_id"], c.section[i])
        sections = sorted(first.values(), key=lambda s: (c.rules[s["document_id"]].kind != "law", -len(c.rules[s["document_id"]].used_by), s["id"]))
        said = {s["id"]: limits(s["text"]) for s in sections}
        titles = [c.rules[s["document_id"]].title for s in sections]
        if len(set(said.values())) < 2 or len({_stem(t) for t in titles}) < 2 or len({tuple(sorted(u for _, u in x)) for x in said.values()}) > 1:
            continue  # only the values differ, and not how many there are
        if re.search(r"studiepoeng|krigsskade|A Fremragende|rente(?:n|r)? (?:på|settes)", sections[0]["text"]) or re.search(r"\b20[12]\d\b", " ".join(titles)):
            continue
        a = sections[0]
        others = [s for s in sections[1:] if said[s["id"]] != said[a["id"]]]
        everywhere = set.intersection(*(set(said[s["id"]]) for s in (a, *others)))
        own = lambda s: [f"{n} {u}" for n, u in said[s["id"]] if (n, u) not in everywhere]
        yield c.finding("same_rule_other_numbers", c.rules[a["document_id"]], [a], f"Nesten samme regel står i {len(others) + 1} regelverk, med ulike frister eller grenser.", [_start(a["text"])],
                        {"documents": len(others) + 1, "numbers": own(a)}, [{**_other(c, s), "numbers": own(s)} for s in others[:8]])


_THEME_STOP = frozenset("forskrift forskrifter føresegn vedtak norsk norske norges noreg norge enkelte visse andre bruk krav regler bestemmelser fastsettelse tilsyn drift området områder område særlige nærmere statlig statlige offentlig offentlige gjennom innen etter mellom under utenfor innenfor".split())
_SMALL_ON_PURPOSE = re.compile(r"\bvern\b|fred|nasjonalpark|reservat|vedtekt|verneplan|gjennomføring|forordning|prioritert|betegnelse|beskyttelsestiltak|sanksjon|avtale|myndighet|utvalgt|sikkerhetssone|stenging|adgang|ferdsel", _I)


def many_small(c: Corpus) -> Iterator[dict[str, Any]]:
    """Several short regulations about one thing, with the same section as their basis."""
    choices = []
    for section, made in sorted(c.under.items()):
        if c.section[section]["document_id"] in CONSTITUTION:
            continue
        themes = defaultdict(set)
        for r in (c.rules[i] for i in made):
            if not (r.decision or r.amends or r.spent or r.words >= SMALL_WORDS or _SMALL_ON_PURPOSE.search(r.title)):
                for word in {w[:9] for w in re.findall(r"[a-zæøå]{6,}", r.title.lower()) if w not in _THEME_STOP}:
                    themes[word].add(r.id)
        small = set().union(*themes.values()) if themes else set()
        choices += [(-len(g), section, word, g) for word, g in themes.items() if FEWEST_SMALL <= len(g) <= MOST_SMALL and len(g) < max(6, .95 * len(small) + 1)]
    used: set[str] = set()
    for _, section, word, found in sorted(choices, key=lambda x: x[:3]):
        left = sorted(found - used)
        if len(left) < FEWEST_SMALL:
            continue
        used |= set(left)
        s, said = c.section[section], re.search(rf"\b{word}\w*", c.rules[left[0]].title.lower())
        yield c.finding("many_small", c.rules[s["document_id"]], [s], f"{len(left)} korte forskrifter om det samme («{said[0] if said else word}») har hjemmel i samme paragraf.", [c.rules[i].title[:140] for i in left],
                        {"documents": len(left), "words": sum(c.rules[i].words for i in left)}, [{"document_id": i} for i in left], apart=word)


_MEANS = re.compile(r"\b[Mm]ed ([a-zæøå][\w\- ]{2,40}?) (?:menes|meiner ein|er meint|forstås|forstår ein) ([^.\n]{15,400})")
_MEANS_LIST = re.compile(r"(?:^|\n)\s*(?:[a-zæøå0-9]{1,2}[.)]\s*)?([A-ZÆØÅa-zæøå][\wæøå\- ]{2,40}?)\s?: ([^\n]{15,400})")
_TOO_COMMON = frozenset(("avtalen", "avtale", "loven", "departementet", "tilsynsmyndigheten", "kommisjonen", "tilsynet", "partene", "bruk", "enhet", "godkjent", "typegodkjent", "omsetning", "alvorlig bivirkning"))


def same_word_other_meaning(c: Corpus) -> Iterator[dict[str, Any]]:
    """One word explained in several ways in rules of one ministry. The rules that carry EU acts out must use the EU's words and are left out."""
    terms: dict[tuple[str, str | None], dict[str, tuple[Mapping[str, Any], str]]] = defaultdict(dict)
    for r in c.plain():
        if _EEA.search(r.title):
            continue
        for s in r.sections:
            found = _MEANS.findall(s["text"])
            if re.search("definisjon|forstås|meint|menes", s["title"] + s["text"][:200], _I):
                found += _MEANS_LIST.findall(s["text"])
            for term, words in found:
                terms[term.strip().lower(), r.ministry].setdefault(r.id, (s, words))
    for (term, _), by in sorted(terms.items(), key=lambda x: (x[0][0], x[0][1] or "")):
        ways: list[set[str]] = []
        for _, words in by.values():
            mine = set(_WORD.findall(words.lower())[:40])
            if not any(len(mine & w) >= .5 * len(mine | w) or len(mine & w) >= .8 * min(len(mine), len(w)) for w in ways):
                ways.append(mine)
        if len(by) < FEWEST_MEANINGS or len(ways) < 3 or term in _TOO_COMMON or re.search(r"universitet|høgskol|høyskol|eksamen|ph.?d", " ".join(c.rules[i].title for i in list(by)[:3]), _I):
            continue
        order = sorted(by, key=lambda i: (c.rules[i].kind != "law", i))
        if c.rules[order[0]].spent:
            continue
        section, words = by[order[0]]
        yield c.finding("same_word_other_meaning", c.rules[order[0]], [section], f"«{term}» er forklart på {len(ways)} ulike måter i {len(by)} regelverk under samme departement.", [_start(words, 300)],
                        {"term": term, "documents": len(by), "ways": len(ways)}, [_other(c, *by[i]) for i in order[1:10]], apart=term)


# ---- make digital and write simpler ------------------------------------------------------------------------------------------------------------------------------
_PAPER = re.compile(r"\b(?:i (?:to|tre|fire|fem|2|3|4|5) eksemplar(?:er)?|telefaks|telefax|telegram|teleks|rekommandert(?:e)?(?: brev| sending| post)?|på papir|papirutgave|papirskjema|personlig (?:fram|frem)møte|mikrofilm\w*|diskett\w*"
                    r"|egenhendig underskr\w*|original(?:e)? (?:dokument|vitnemål|attest)\w*|bekreftet (?:kopi|avskrift)|bekreftede (?:kopier|avskrifter)|vanlig post)\b", _I)
_PAPER_IS_A_CHOICE = re.compile(r"sendt inn på papir|tastatur|elektronisk|digital|like betryggende|annen betryggende|kan kreve[^.]{0,60}papir|direktiv|forordning|tømmermann|om bord", _I)


def asks_for_paper(c: Corpus) -> Iterator[dict[str, Any]]:
    for r in c.plain():
        if r.spent or r.id in CONSTITUTION:
            continue
        hits = [(s, m) for s in r.sections if (m := _PAPER.search(s["text"])) and not _ARTICLE.match(s["title"]) and not _PAPER_IS_A_CHOICE.search(s["text"])]
        if hits:
            yield c.finding("asks_for_paper", r, [s for s, _ in hits], f"Krever papir eller en gammel måte å sende på: «{hits[0][1][0].lower()}». Paragrafen nevner ikke noe digitalt valg.",
                            [_around(s["text"], *m.span()) for s, m in hits], {"words": sorted({m[0].lower() for _, m in hits})})


def heavy_form(c: Corpus) -> Iterator[dict[str, Any]]:
    """A form that takes many hours a year, as the register of reporting duties has it, or that is only on paper."""
    seen = set()
    for f in sorted(c.sources.forms, key=lambda f: f["id"]):
        hours, medium = f["hours_per_year"] or 0, (f["medium"] or "").lower()
        only_paper = "papir" in medium and "elektronisk" not in medium
        ties = sorted(c.links.get(f["id"], ()), key=lambda t: (c.rules[t[0]].kind != "law", t[1] is None, t))
        number = f["number"] or f["id"]
        if not ties or number in seen or hours < (PAPER_FORM_HOURS if only_paper else FORM_HOURS):
            continue
        seen.add(number)
        document, section = ties[0]
        if c.rules[document].spent:
            continue
        yield c.finding("heavy_form", c.rules[document], [c.section[section]] if section else [],
                        f"Skjemaet «{f['title']}» tar {thousands(hours)} timer i året for dem som fyller ut, ifølge Oppgaveregisteret." + (" Registeret sier at det bare finnes på papir." if only_paper else ""),
                        [_start(f["purpose"] or "", 300)], {"form_id": f["id"], "form": f["title"], "hours": round(hours), "submissions": f["submissions_per_year"], "only_paper": only_paper, "page": f["register_page"] or f["source_uri"]}, apart=number)


_RESERVATION = re.compile(r"\b(?:med mindre|likevel|unntak|unntatt|dog|bortsett fra|så langt|i den utstrekning|tilsvarende|uten hensyn til|jf\.)\b", _I)
_NOT_PROSE = re.compile(r"endring|endringar|definitions|overgang|balanse|oppstillingsplan|resultatregnskap|tariff|sats|tabell|ikraft|definisjon", _I)


def heavy_text(c: Corpus) -> Iterator[dict[str, Any]]:
    """The sections with the longest sentence, counted in words. The figure measures words, not how hard a text is to understand."""
    found = []
    for r in c.plain():
        if r.spent or r.eea or r.id in CONSTITUTION or re.search(r"restriktive tiltak|sanksjon|overgangs", r.title, _I):
            continue
        for s in r.sections:
            text, words = s["text"], len(s["text"].split())
            if not 120 <= words <= 1000 or _ARTICLE.match(s["title"]) or _NOT_PROSE.search(s["title"]) or "Norsk betegnelse" in text or re.search(r" kr .{0,12}kr ", text):
                continue
            sentences = [x for p in text.split("\n") for x in re.split(r"(?<=[a-zæøå)]\.)\s+(?=[A-ZÆØÅ])", p) if len(x.split()) > 3]
            longest = max(sentences, key=lambda x: len(x.split()), default="")
            if not longest or re.search(r"[;:].*[;:].*;|---|skal lyde|endringar", longest) or len(re.findall(r"\d", longest)) > len(longest) * .06:
                continue
            n, reservations, references = len(longest.split()), len(_RESERVATION.findall(text)), text.count("§")
            found.append((-n, s["id"], r, s, longest, n, reservations, references, words))
    for _, _, r, s, longest, n, reservations, references, words in sorted(found, key=lambda x: x[:2])[:HEAVIEST]:
        if n >= LONG_SENTENCE:
            yield c.finding("heavy_text", r, [s], f"Den lengste setningen har {n} ord. Paragrafen har {words} ord, {reservations} forbehold og {references} henvisninger.", [_start(longest, 520)],
                            {"longest": n, "reservations": reservations, "references": references, "words": words})


# ---- only a question ---------------------------------------------------------------------------------------------------------------------------------------------
FINDERS: tuple[Finder, ...] = (never_in_force, expired, year_over, temporary, basis_gone, body_renamed, dead_references, _copies, many_small, same_word_other_meaning, asks_for_paper, heavy_form, heavy_text)


def say_day(day: str) -> str:
    year, month, date = map(int, day.split("-"))
    return f"{date}. {list(_MONTHS)[month - 1]} {year}"


def find(sources: Sources) -> list[dict[str, Any]]:
    """Every finding, by sign and document."""
    corpus = Corpus(sources)
    rows = [row for finder in FINDERS for row in finder(corpus)]
    signs = defaultdict(set)
    for row in rows:
        signs[row["document_id"]].add(row["sign"])
    rows = [{**row, "signs": len(signs[row["document_id"]])} for row in rows]
    return sorted(rows, key=lambda r: (SIGNS.index(r["sign"]), r["document_id"], r["id"]))


def faults(row: Mapping[str, Any]) -> list[str]:
    """What is wrong with a finding. One such row stops the build."""
    return [name for name, wrong in (
        ("unknown sign", row["sign"] not in SIGNS), ("unknown guard", bool(set(row["guards"]) - set(GUARDS))),
        ("cleared away in spite of a guard", row["lane"] == "clear" and (bool(NEVER_CLEARED & set(row["guards"])) or row["document_id"] in FOUNDATIONS)),
        ("another lane than its sign gives", row["sign"] in SIGNS and row["lane"] not in (LANE_OF[row["sign"]], "ask")),
        ("no reason", not row["why"]), ("not marked unreviewed", row["review_status"] != "unreviewed"), ("called repealed without the words", row["sign"] in ("old_decision", "basis_repealed") and not row["quotes"]),
    ) if wrong]
