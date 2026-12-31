"""Earlier wordings read straight from Norsk Lovtidend, for the laws Lexifina has no history of (issue #578).

Only a wording an act prints whole is taken: the section in the law as it was first announced, or «§ 5 skal lyde:» with the section under it. A change of a
part is not worked out. The time from such a change until the next whole wording is a gap, and the page shows the words of the act there.

The days are those of Lovdata's note under the section. Where the note gives none, it is the day the act itself gives, when it gives one and no other.
Nothing is told of the time before a change whose day is not known, for then nobody can say how long the wording before it was the law.

**The newest change is held against today's text.** Is it printed whole, the text must be today's. Is it a change of a part, and the wording before it is
known, today's text must follow from that wording and what the act says (``wording.found_in``). What does not hold is left out, with all that is older.
"""

from __future__ import annotations

import difflib
import re
import tarfile
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any, NamedTuple

from lxml import html

from .check import REWRITTEN, _lines, day_of, notes_of
from .history import number_key
from .wording import _AN_ORDER, _ANOTHER_ORDER, _DOES, _LAW_LINE, _MARK_ALONE, _OTHER_LAW, _SWAPS, _is_order, _listed, about, found_in, rules, run, words

_HEADING = re.compile(r"§ ?(\d+(?:[-–]\d+)*(?: ?[a-zæøå](?![a-zæøå]))?)\s*(?:\.\s*(.*)|)$", re.IGNORECASE)
_ONE_WHOLE = re.compile(r"(?:^|\bskal )(?:ny )?§ ?(\d+(?:[-–]\d+)*(?: ?[a-zæøå](?![a-zæøå]))?) (?:skal )?(?:lyde|lyda):?$", re.IGNORECASE)
_ONLY_A_PART = re.compile(r"\bledd|punktum|bokstav|litra|\bnr\b|nummer|overskrift|tittel|strekpunkt|innledning", re.IGNORECASE)
_PART_HEADING = re.compile(r"(?:Kapittel|Kapitel|Kap\.|Del|Avsnitt|Vedlegg|Avdeling) (?:\d+|[IVXL]+)\b[^§]{0,200}$|\w+ del\b.{0,100}$|[IVXL]+(?:\.?$|\. .{0,150}$| [A-ZÆØÅ].{0,150}(?<![.:;,])$| [A-ZÆØÅ].{0,120}\b(?:mv?|m\.m|o\.a)\.$)")
_MOVES = re.compile(r"\bblir\b|\bvert\b|oppheves|oppheva|opphevast|\blyde:?$")
_POINT = re.compile(r"(?:\w{1,2}[.)]|[-–*])(?:\s|$)")  # the first point of a list: the line above it leads in to the list and is no title
_WHOLE_END = re.compile(r"[.;!?»”\")\]]$")
_OF_OTHER_LAWS = re.compile(r"skal lyde|skal lyda|følg?j?ende endring|endra(?:st)? slik|endres slik|\boppheves:", re.IGNORECASE)
_DAY = re.compile(r"\d{4}-\d\d-\d\d")


class Printed(NamedTuple):
    title: str
    text: str


def spaced(number: str) -> str:
    """«2-5a» as «2-5 a», which the reading of an act takes for both."""
    return re.sub(r"(?<=\d)(?=[A-Za-zæøåÆØÅ]$)", " ", number)


def own_day(in_force: str | None) -> str | None:
    """The day an act took effect, when it gives one day and nothing else («Kongen bestemmer» is no day)."""
    return in_force if in_force and _DAY.fullmatch(in_force.strip()) else None


def _ends(line: str, first: bool) -> bool:
    """Whether the text of a section is over at this line."""
    if _HEADING.match(line) or _PART_HEADING.match(line) or _LAW_LINE.match(line) or _OTHER_LAW.search(line):
        return True
    return not first and (_is_order(line) or bool(_ANOTHER_ORDER.match(line)) or bool(_AN_ORDER.match(line) and _DOES.search(line) and _MOVES.search(line)))


def printed(lines: list[str], first: bool = False) -> dict[str, Printed | None]:
    """The sections these lines print whole, by number. ``first``: the lines are the law itself as it was announced, and not what an act says of it.
    None where the same number is printed twice with different words."""
    out: dict[str, Printed | None] = {}
    whole, i = first, 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if first and _OTHER_LAW.search(line) and re.search(r"\blov", line, re.IGNORECASE):
            return out  # from here the law changes other laws, and a § is theirs
        heading = _HEADING.match(line)
        if not heading:
            if not first and (_is_order(line) or _ANOTHER_ORDER.match(line)):
                whole = "lyde" in line and not _ONLY_A_PART.search(line)
            heading = _ONE_WHOLE.search(line) if whole and i < len(lines) and not _HEADING.match(lines[i]) else None  # «§ 5 skal lyde:» and then the title, without the number again
            if not heading:
                continue
        if not whole:
            continue
        under_the_order = heading.re is _ONE_WHOLE
        title = "" if under_the_order else (heading[2] or "").strip()
        if not title and i + 1 < len(lines) and len(lines[i]) < 200 and (not re.search(r"[.:;,]$", lines[i]) or lines[i + 1].startswith("(1)")) and not lines[i].startswith("(") and not _MARK_ALONE.fullmatch(lines[i]) and not _POINT.match(lines[i + 1]) and not _ends(lines[i + 1], first):
            title = lines[i]
            i += 1
        body, mark = [], ""
        while i < len(lines) and (_MARK_ALONE.fullmatch(lines[i]) or not _ends(lines[i], first)):
            if _MARK_ALONE.fullmatch(lines[i]):
                mark += f"{lines[i]} "
            else:
                body.append(mark + lines[i])
                mark = ""
            i += 1
        if not body or (under_the_order and not title):  # without a title nobody can say whether the section lost it or the act left it out
            continue
        key, got = number_key(heading[1]), Printed(title, "\n".join(body))
        if not _WHOLE_END.search(body[-1]) or (first and _OF_OTHER_LAWS.search(got.text)):
            got = None  # cut short, or run into the heading that follows, or the section that changes other laws
        out[key] = got if got is None or key not in out or (out[key] and run(out[key].text) == run(got.text)) else None  # type: ignore[union-attr]
    return out


# --- the times a section has had ----------------------------------------------------------------------------------------------------

class Step(NamedTuple):
    day: str
    act: str
    got: Printed | None  # the wording from that day, when the act prints it whole
    said: list[str]      # what the act says it does to the section


def touched(here: list[str]) -> set[str]:
    """Every section these lines of an act may change: each number an order names, also one it only refers to, and each section printed whole."""
    out, listing = set(printed(here)), False
    for line in here:
        order = _is_order(line) or bool(_ANOTHER_ORDER.match(line)) or bool(_AN_ORDER.match(line) and _DOES.search(line)) or bool(_SWAPS.search(line))
        if "§" in line and (order or listing):
            out |= set(_listed(line[line.index("§"):]))
        if order:
            listing = bool(_SWAPS.search(line)) and line.endswith(":")  # «I følgende bestemmelser endres "A" til "B":» and then the list
    return out


def steps_of(number: str, law: str, in_force: str | None, named: Iterable[tuple[str, str | None, str]], first: Mapping[str, Printed | None], acts: Mapping[str, list[str]],
             by_act: Mapping[str, tuple[Mapping[str, Printed | None], set[str], list[str]]], own_days: Mapping[str, str | None], as_of: str) -> tuple[list[Step], str | None]:
    """The section's wordings and changes, oldest first, after the last one whose day or act is not known; and why it stops there. ``by_act`` has
    every act that changes this law, with what it prints, what it touches and the lines that are about this law: when a section is written anew, Lovdata's note begins anew and leaves out what was before."""
    number = spaced(number)
    key, enacted, begins = number_key(number), law.split(":")[1], own_day(in_force)
    settled = max(_DAY.findall(in_force or ""), default="")  # a law that took effect piece by piece: before the last of its days nobody can say what was the law
    steps: list[Step] = []
    stop: str | None = None

    def step(act: str, day: str) -> Step:
        return Step(day, act, by_act[act][0].get(key) if act in by_act else None, [line for rule in rules(by_act[act][2] if act in by_act else about(acts[act], law), number) for line in (rule.line, *rule.gives)])

    in_note = [(act, day, said) for act, day, said in named if act != enacted and "Kongen bestemmer" not in said]
    noted = {act for act, _, _ in in_note}
    for act, day, said in in_note:
        named_day, day = day, day or (own_days.get(act) if begins else None)
        if day and day > as_of:
            continue
        why = ("day_not_known" if not day or (steps and day < steps[-1].day) else "act_not_in_the_packs" if act not in acts else "had_another_number" if "tidligere §" in said
               else "before_all_of_the_law_was_in_force" if not begins and day <= settled else None)
        if why:
            steps, stop = [], why
            continue
        new = step(act, day)  # type: ignore[arg-type]
        for altered in re.findall(r"endring endret ved lov(?:er)? (\d{1,2}\.? [a-z]+\.? \d{4}) nr\. (\d+)", said):  # the act was itself changed before it took effect
            new, _ = new._replace(got=None), noted.add(f"{day_of(altered[0])}-{altered[1]}")
        if not named_day and not (new.got or new.said):  # it may have changed another act, and not this section on this day
            steps, stop = [], "day_not_known"
        else:
            steps.append(new)
    if stop:
        return steps, stop
    until = steps[0].day if steps else as_of
    for act, (_, numbers, _) in by_act.items():
        if act not in noted and act != enacted and key in numbers and act[:10] < until:
            return steps, "another_act_may_have_changed_it"
    if begins and first.get(key) and all(s.day > begins for s in steps):
        steps.insert(0, Step(begins, enacted, first[key], []))
    return steps, None


def timeline(number: str, law: str, today: Printed, steps: list[Step], acts: Mapping[str, list[str]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str | None]:
    """``versions`` and ``gaps`` as ``check`` gives them, the newest version being today's text, and the reason when a wording did not hold."""
    number = spaced(number)
    if len({s.day for s in steps}) != len(steps):
        return [], [], "two_changes_on_one_day"
    row = lambda got, act: {"law": law, "number": number, "title": got.title, "text": got.text, "act": act}  # noqa: E731
    versions: list[dict[str, Any]] = []
    gaps: list[dict[str, Any]] = []
    why = None
    for i in range(len(steps) - 1, -1, -1):
        step, newest = steps[i], i == len(steps) - 1
        if newest and step.got and (run(step.got.text) != run(today.text)):
            return [], [], "the_newest_is_not_today"
        if newest:
            versions.append({"from": step.day, "to": None, "acts": [step.act], "title": today.title, "text": today.text, "found": "whole" if step.got else "parts"})
        elif step.got:
            versions.append({"from": step.day, "to": versions[-1]["from"], "acts": [step.act], "title": step.got.title, "text": step.got.text, "found": "whole"})
        if newest and not step.got and i:
            before = steps[i - 1].got
            if before and not found_in(row(today, step.act), row(before, steps[i - 1].act), acts[step.act]):
                why = "the_change_does_not_follow"
                break
        if not newest and not step.got:
            gaps.append({"day": step.day, "act": step.act, "quote": " ".join(step.said) or None})
    versions.reverse()
    for older, newer in list(zip(versions, versions[1:])):  # printed again with the same words: one wording
        if run(f"{older['title']} {older['text']}") == run(f"{newer['title']} {newer['text']}") and not any(older["from"] < g["day"] < newer["from"] for g in gaps):
            newer |= {"from": older["from"], "acts": [*older["acts"], *newer["acts"]]}
            versions.remove(older)
    for older, newer in zip(versions, versions[1:]):
        newer["rewritten"] = difflib.SequenceMatcher(None, words(older["text"]), words(newer["text"]), autojunk=False).ratio() < REWRITTEN
    first = versions[0]["from"] if versions else ""
    return versions, sorted((g for g in gaps if g["day"] > first), key=lambda g: g["day"]), why


# --- the packs ----------------------------------------------------------------------------------------------------------------------

class Act(NamedTuple):
    lines: list[str]
    in_force: str       # as Lovdata has it: a day, several days, «Kongen bestemmer»
    changes: list[str]  # the laws it changes


class Law(NamedTuple):
    in_force: str
    notes: dict[str, list[tuple[str, str | None, str]]]
    sections: dict[str, tuple[str, Printed]]  # number without spaces -> the number as it is written, and today's text


def _members(pack: Path) -> Iterable[tuple[str, bytes]]:
    with tarfile.open(pack, "r|*") as archive:
        for member in archive:
            name = re.search(r"nl-(\d{4})(\d\d)(\d\d)-(\d+)\.xml$", member.name)
            if name and member.isfile():
                yield f"{name[1]}-{name[2]}-{name[3]}-{int(name[4])}", archive.extractfile(member).read()  # type: ignore[union-attr]


def _field(root: Any, name: str) -> Any:
    return next(iter(root.xpath(f"//header//dd[@class='{name}']")), None)


def acts_in(packs: Iterable[Path]) -> dict[str, Act]:
    """Every act in Lovdata's packs of Norsk Lovtidend avd. I."""
    out = {}
    for pack in packs:
        for act, markup in _members(pack):
            root = html.document_fromstring(markup, parser=html.HTMLParser(encoding="utf-8"))
            day, changed = _field(root, "dateInForce"), _field(root, "changesToDocuments")
            laws = re.findall(r"lov/(\d{4}-\d\d-\d\d(?:-\d+)?)(?![\d-])", " ".join(changed.itertext()) if changed is not None else "")
            out[act] = Act(_lines(markup), "" if day is None else " ".join(day.text_content().split()), [f"law:{x if x.count('-') == 3 else x + '-0'}" for x in laws])
    return out


def _today(article: Any) -> Printed | None:
    """What a section says today, from Lovdata's own file. None for one that is repealed, or has a table or another thing this reading would lose."""
    title, body = "", []
    for child in article:
        kind = (child.get("class") or "").split() if isinstance(child.tag, str) else []
        if "legalArticleHeader" in kind:
            title = " ".join(" ".join(t.text_content().split()) for t in child.iter() if "legalArticleTitle" in (t.get("class") or "").split())
        elif isinstance(child.tag, str) and not {"changesToParent", "footnotes", "footnote"} & set(kind):
            body.append(child)
    if not body or any(part.xpath("descendant-or-self::table | descendant-or-self::img") for part in body):
        return None
    lines, mark = [], ""
    for line in _lines(b"<main>" + b"".join(html.tostring(part, encoding="utf-8", with_tail=False) for part in body) + b"</main>"):
        if _MARK_ALONE.fullmatch(line):
            mark += f"{line} "
        else:
            lines.append(mark + line)
            mark = ""
    text = "\n".join(lines)
    return None if not text or re.match(r"\(?opphev", text, re.IGNORECASE) else Printed(title, text)


def laws_in(pack: Path) -> dict[str, Law]:
    """The laws in force: when each took effect, Lovdata's note under each section and what the section says. A number that stands twice in a law is left out."""
    out = {}
    for law, markup in _members(pack):
        root = html.document_fromstring(markup, parser=html.HTMLParser(encoding="utf-8"))
        day = _field(root, "dateInForce")
        articles = [a for a in root.iter("article") if "legalArticle" in (a.get("class") or "").split()]
        count = Counter(number_key(a.get("data-name") or "") for a in articles)
        sections = {}
        for article in articles:
            key = number_key(article.get("data-name") or "")
            if key and count[key] == 1 and (today := _today(article)):
                sections[key] = ((article.get("data-name") or "").lstrip("§ "), today)
        out[f"law:{law}"] = Law("" if day is None else " ".join(day.text_content().split()), notes_of(root), sections)
    return out


# --- all of it ------------------------------------------------------------------------------------------------------------------------

def build(laws: Mapping[str, Law], acts: Mapping[str, Act], as_of: str, leave: Iterable[str] = ()) -> tuple[dict[str, Any], dict[str, int]]:
    """For each law but those in ``leave``: ``sections`` with an earlier wording, in the form ``check`` gives, and how many sections there was none for, by reason."""
    lines, own = {a: x.lines for a, x in acts.items()}, {a: own_day(x.in_force) for a, x in acts.items()}
    changing: dict[str, list[str]] = defaultdict(list)
    for act, x in acts.items():
        for law in x.changes:
            changing[law].append(act)
    out: dict[str, Any] = {}
    reasons: Counter[str] = Counter()
    for law, of in laws.items():
        if law in set(leave):
            continue
        first = printed(lines[law.split(":")[1]], True) if law.split(":")[1] in lines else {}
        by_act = {}
        for act in changing[law]:
            here = about(lines[act], law)
            by_act[act] = (printed(here), touched(here), here) if here else ({}, touched(lines[act]), [])  # it changes the law in words this code cannot read: any number in it may be ours
        sections = {}
        for key, (number, today) in of.sections.items():
            if not any(act[:4] >= "2001" for act, _, _ in of.notes.get(key, ())):
                continue
            steps, why = steps_of(number, law, of.in_force, of.notes[key], first, lines, by_act, own, as_of)
            versions, gaps, broken = timeline(number, law, today, steps, lines) if steps else ([], [], None)
            if len(versions) > 1:
                sections[key] = {"number": number, "source": None, "since": versions[0]["from"], "versions": versions, "gaps": gaps, "formerly": [], "no_new_wording": []}
            else:
                reasons[broken or why or "no_earlier_wording_is_printed_whole"] += 1
        if sections:
            out[law] = {"made_from": "lovtidend", "since": min(s["since"] for s in sections.values()), "sections": sections}
    return out, dict(sorted(reasons.items()))
