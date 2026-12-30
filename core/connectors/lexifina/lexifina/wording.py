"""Whether a wording is what an act made of the wording before it.

An act prints a new section whole, or it says what it does to one that is there: «§ 5 annet ledd skal lyde: …», «§ 5 tredje ledd oppheves»,
«§ 5 nytt fjerde ledd skal lyde: …», «I § 5 endres "A" til "B"». ``found_in`` answers

``whole``  the act prints the section, and the wording is that text from the first word to the last;
``parts``  each sentence is one that stood there before or one the act gives; each sentence the act gives is there; nothing else than what the act
           puts something in the place of, or takes out, is gone; and what stands still stands in the same order;
None       neither, and a person or an AI must read it.

``None`` does not mean that the wording is wrong. Lawmakers write in more ways than this code can read, and a part of an act may take effect later.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping
from functools import lru_cache
from typing import Any, NamedTuple

from .history import number_key

ORDINALS = {"første": 1, "fyrste": 1, "andre": 2, "annet": 2, "anna": 2, "tredje": 3, "fjerde": 4, "femte": 5, "sjette": 6, "sjuende": 7, "syvende": 7,
            "sjuande": 7, "åttande": 8, "niande": 9, "tiande": 10, "åttende": 8, "niende": 9, "tiende": 10, "ellevte": 11, "tolvte": 12}
_CHANGES = re.compile(r"(skal (?:nytt? |ny )?.{0,60}lyde|oppheves|(?:blir|vert) oppheva|blir (?:ny|nytt|nåværende|§)|erstattes|endres til|tilføyes|utgår|strykes|flyttes)", re.IGNORECASE)
_STARTS = re.compile(r"(?:\d{1,3}\. ?)?(Ny|Nye|Nytt|Nåværende|§|I |Kapit|Over|Del|Etter|Til|[Ll]ov|Første|Følgende|Romer|[A-ZÆØÅ]\w+ ?(del|ledd))")
_OTHER_LAW = re.compile(r"(gjøres|gjerast|gjerest|gjer ein).{0,40}(endring|følg)|følgende endring")
_LAW_LINE = re.compile(r"(\d+\.? ?)?(I )?[Ll]ov \d+\. ?\w+ \d{4} nr")
_SWAPS = re.compile(r"\b(endres|endra|endrast|endrest|erstattes|erstattast|byttes|skiftes)\b[^«»]{0,30}\b(til|med|av)\b", re.IGNORECASE)
_SWAPPED = re.compile(r"«([^«»]+)» (?:med|til) «([^«»]+)»")
_QUOTED = re.compile(r"«([^«»]{1,120})»")
_NUMBER = re.compile(r"^\s*(?:[-–*]\s+)?(?:\(?(?:\d{1,2}|[a-zæøå]{1,2})[.)]\s+)+")
_OWN_NUMBER = re.compile(r"\s*\((\d{1,2})\)\s")
_POINT = re.compile(r"\s*(?:[-–*]|\(?[a-zæøå]{1,2}[.)]|\d+[.)])\s")
_MARK = re.compile(r"\s*(\()?(\d{1,2}|[a-zæøå])[.)]\s")
_MARK_ALONE = re.compile(r"\(?\w{1,2}[.)]|[-–]")  # the pack often has the letter of a point on a line of its own
_LETTERS = "abcdefghijklmnopqrstuvwxyzæøå"
_FULL_STOP = re.compile(r"(?<=[a-zæøå)»]\.)\s+(?=[A-ZÆØÅ])|(?<=:)\s+")
_NEXT_HEADING = re.compile(r"§+ ?\d|(?:Kapittel|Kapitel|Kap\.|Del|Avsnitt|Vedlegg)\b|\w+ del\b|[IVXL]+\.?(?: |$)|\d+\.$|[A-Z]\.?$|[A-Z]\. |.{0,200}\blyde:?$")
_SECTION_HEADING = re.compile(r"§ ?\d[\w-]*(?: [a-zæøå])?\. [A-ZÆØÅ]")
_AN_ORDER = re.compile(r"(?:(?:I )?(?:§|kapittel|kapitlet|punktum|nå(?=gjeldende|værende)|gjeldende|noverande|overskriften|tittelen|nytt? |nye |del |paragrafoverskrift)).{0,400}$", re.IGNORECASE)
_DOES = re.compile(r"lyde:?$|\bblir\b|\bvert\b|oppheves|opphevast|erstattes|endres|endrast|føyes|utgår|strykes|flyttes", re.IGNORECASE)
_ANOTHER_ORDER = re.compile(r".{0,390}\blyde:$|I følgende|Lovens del")
_REPEALS = re.compile(r"opphev|utgår|strykes")
_PART = re.compile(r"punktum|bokstav|litra|\bnr\b|nummer|strek|overskrift|tittel")


def words(text: str) -> list[str]:
    return re.sub(r"[^\w§]+", " ", text.replace("\u00ad", "")).lower().split()  # a soft hyphen is no letter: some acts have them inside words


def run(text: str) -> str:
    """The words in a row with a space at each end, so that a search finds whole words only."""
    return " " + " ".join(words(text)) + " "


@lru_cache(maxsize=16)
def _run_of_act(text: str) -> str:
    return run(text)  # one act often changes hundreds of sections


def sentences(text: str) -> list[str]:
    """The sentences and points, without the number of the paragraph or the letter of the point: those move when something is put in before them."""
    parts = (run(part) for line in text.split("\n") for part in _FULL_STOP.split(_NUMBER.sub("", line)))
    return [part for part in parts if part.strip()]


def wording(row: Mapping[str, Any]) -> str:
    return f"{run(row['title'] or '')}|{run(row['text'] or '')}"


# --- what an act says ------------------------------------------------------------------------------------------------------------

def named_as(law: str) -> re.Pattern[str]:
    year, month, day, number = law.split(":")[1].split("-")
    names = ("januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember")
    return re.compile(rf"\b{int(day)}\. {names[int(month) - 1]} {year} nr\.? {number}\b", re.IGNORECASE)


def about(lines: list[str], law: str) -> list[str]:
    """The part of an act that changes this law: one act often changes many."""
    called, out, inside = named_as(law), [], False
    for line in lines:
        if (_OTHER_LAW.search(line) and re.search(r"\d{4} nr", line)) or _LAW_LINE.match(line):
            inside = bool(called.search(line))
        if inside:
            out.append(line)
    return out


class Rule(NamedTuple):
    line: str         # «§ 5 annet ledd skal lyde:»
    what: str         # what stands after the number of the section
    gives: list[str]  # the lines under it

    @property
    def repeals(self) -> bool:
        return bool(_REPEALS.search(self.line))

    @property
    def whole(self) -> bool:
        return bool(re.fullmatch(r"\s*(?:skal )?lyde:?", self.what)) and not re.search(r"overskrift|tittel", self.line.lower())


def _is_order(line: str) -> bool:
    return len(line) < 600 and "§" in line and bool(_STARTS.match(line)) and bool(_CHANGES.search(line))


def rules(here: list[str], number: str) -> list[Rule]:
    """What the act says it does to this section, each with the words it gives."""
    place = re.compile(r"§+ ?" + re.escape(number).replace(r"\ ", " ?") + r"(?![\w-]| [a-hj-zæø]\b| [iå]\b(?! ))")  # «§ 1 a oppheves» is § 1 a; «§ 1 i loven» is § 1
    named = re.compile(r"(?<![\w-])" + re.escape(number).replace(r"\ ", " ?") + r"(?![\w-])")
    out: list[Rule] = []
    taking, mark = False, ""
    for line in here:
        if _is_order(line):
            taking, mark = bool(place.search(line)), ""
            if taking:
                out.append(Rule(line, named.split(line)[-1], []))
        elif (_LAW_LINE.match(line) or _OTHER_LAW.search(line) or re.fullmatch(r"[IVX]+\.?", line) or (_AN_ORDER.match(line) and _DOES.search(line))
              or _ANOTHER_ORDER.match(line) or (_SECTION_HEADING.match(line) and not place.match(line))):
            taking = False
        elif taking and _MARK_ALONE.fullmatch(line):
            mark = f"{line} "
        elif taking:
            out[-1].gives.append(mark + line)
            mark = ""
    return out


def swaps(lines: list[str], law: str, number: str) -> set[tuple[tuple[str, ...], tuple[str, ...]]]:
    """The words an act puts in the place of others in this section («A» endres til «B»), named on the same line or in the list under it."""
    called, place = named_as(law), re.compile(r"§+[^«»]*?(?<![\w-])" + re.escape(number) + r"(?![\w-]| [a-zæøå]\b)")
    out, inside, listed = set(), False, []
    for line in lines:
        if re.search(r"\blov \d+\. ?\w+ \d{4} nr", line, re.IGNORECASE):
            inside = bool(called.search(line))
        verbs = list(_SWAPS.finditer(line))
        pairs = [(tuple(words(a)), tuple(words(b))) for a, b in _SWAPPED.findall(line)] if not verbs and re.search(r"\b(?:endres|endrast|erstattes|byttes)\b", line) else []
        start = 0
        for verb in verbs:
            old = _QUOTED.findall(line[start:verb.start()])
            new = list(_QUOTED.finditer(line, verb.end()))[:len(old)]
            if not old or len(old) != len(new):
                pairs = []
                break
            pairs += [(tuple(words(a)), tuple(words(b[1]))) for a, b in zip(old, new)]
            start = new[-1].end()
        if verbs:
            listed = pairs if line.endswith(":") else []
        elif re.search(r"\bskal\b", line):
            listed = []
        if inside and place.search(line):
            out |= set(pairs or listed)
    return {(a, b) for a, b in out if a and b}


def _only_swapped(old: list[str], new: list[str], pairs: Iterable[tuple[tuple[str, ...], tuple[str, ...]]]) -> bool:
    """Whether the new wording is the old one with nothing but these words put in the place of those."""
    pairs, seen, todo = list(pairs), set(), [(0, 0)]
    while todo:
        i, j = at = todo.pop()
        if at in seen:
            continue
        seen.add(at)
        if (i, j) == (len(old), len(new)):
            return True
        if i < len(old) and j < len(new) and old[i] == new[j]:
            todo.append((i + 1, j + 1))
        todo += [(i + len(a), j + len(b)) for a, b in pairs if tuple(old[i:i + len(a)]) == a and tuple(new[j:j + len(b)]) == b]
    return False


def _takes_out(line: str, number: str) -> bool:
    """Whether the line repeals the whole section, by itself or in a list (§§ 2-4 og 2-5 oppheves)."""
    line = re.sub(r"^.{0,300}?\boppheves (?=§)", "oppheves ", line)
    listed = re.match(r"(?:oppheves )?§+ ?((?:[\d-]+(?: ?[A-Za-zæøå])?(?:, | og | samt )?)+)(?: (?:oppheves|oppheva|vert oppheva|blir oppheva|blir opphevet|utgår)\b|\.?$)", line)
    if not listed or not re.search("opphev|utgår", line):
        return False
    return number_key(number) in {number_key(x) for x in re.split(r", | og | samt ", listed[1])}


def _listed(text: str) -> list[str]:
    """The numbers in "§§ 8-13 til ny 8-15 og § 9-1", with those a range leaves out."""
    out: list[str] = []
    upto = False
    for token in re.findall(r"\btil\b|\d+(?: ?[A-Z])?(?:-\d+)?(?: [a-zæøå](?![\wæøå]))?", text):
        if token == "til":
            upto = True
            continue
        if upto and out and (first := re.fullmatch(r"(.*?)(\d+)", out[-1])) and (last := re.fullmatch(r"(.*?)(\d+)", token)) and first[1] == last[1]:
            out += [f"{first[1]}{n}" for n in range(int(first[2]) + 1, int(last[2]))]
        out.append(token)
        upto = False
    return [number_key(x) for x in out]


def renumbered(lines: list[str], number: str) -> set[str]:
    """The numbers an act says this section had until now («Nåværende §§ 8-12 til 8-14 blir §§ 8-13 til ny 8-15»)."""
    out = set()
    for line in lines:
        for old, new in re.findall(r"(?:Nåværende|Gjeldende|Noverande|nåværende|gjeldende|noverande) (§[^.]*?) (?:blir|vert) ((?:ny |nye |nytt )?§[^.]*?)(?=\.|$|, og (?:nåværende|gjeldende))", line):
            if "ledd" in old + new or "punktum" in old + new:
                continue
            was, now = _listed(old), _listed(new)
            if len(was) == len(now):
                out |= {a for a, b in zip(was, now) if b == number_key(number)}
    return out


# --- the wording held against it -------------------------------------------------------------------------------------------------

def _close(text: str) -> str:
    return re.sub(r"(?<=\d) (?=[A-Za-zæøå]\b)", "", text)  # the act may write § 26a where Lovdata writes § 26 a


def _printed_whole(lines: list[str], row: Mapping[str, Any]) -> bool:
    """Whether the act prints the section, and its text from the heading to the next heading is this one."""
    heading, body = run(_close(f"§ {row['number']} {row['title']}")).strip(), run(row["text"])
    for i, line in enumerate(lines):
        if "§" not in line:
            continue
        first = run(_close(line)).strip()
        at = i + 1
        if first != heading:
            if not (heading.startswith(first) and at < len(lines) and run(_close(f"{line} {lines[at]}")).strip() == heading):
                continue
            at += 1  # the number and the title are on two lines
        got, after = " ", None
        for after in lines[at:]:
            if got == body:
                break
            got = run(got + after)
            if not body.startswith(got.rstrip()):
                break
        else:
            after = None
        if got == body and (after is None or _NEXT_HEADING.match(after) or _is_order(after) or _LAW_LINE.match(after) or _OTHER_LAW.search(after)):
            return True
    return False


def _paragraphs(text: str, after_points: bool = True) -> dict[int, str]:
    """The paragraphs (ledd) by number. Where they have no number of their own, a line after a list of points is a paragraph, or the end of the one before (``after_points``)."""
    lines = [line for line in text.split("\n") if line.strip()]
    own = any(_OWN_NUMBER.match(line) for line in lines)
    out: dict[int, str] = {}
    at, points = 0, False
    for line in lines:
        given = _OWN_NUMBER.match(line)
        point = not given and bool(_POINT.match(line))
        if given:
            at = int(given[1])
        elif not at or not (own or point or (points and not after_points)):
            at += 1
        out[at] = f"{out.get(at, '')} {_NUMBER.sub('', line)}"
        points = point
    return {n: run(p) for n, p in out.items()}


def _named_paragraphs(line: str) -> set[int]:
    """«første og tredje til femte ledd», «(2)»"""
    out = {int(n) for n in re.findall(r"\((\d+)\)", line)}
    said = re.findall(r"[\w-]+", line.lower())
    for i, word in enumerate(said):
        if word not in ("ledd", "leddet"):
            continue
        here, upto = [], False
        for before in reversed(said[:i]):
            if before in ORDINALS:
                here.append(ORDINALS[before])
            elif before not in ("og", "til", "eller", "nytt", "ny", "samt"):
                break
            upto = upto or before == "til"
        out |= set(range(min(here), max(here) + 1)) if upto and here else set(here)
    return out


def _leaps(text: str) -> int:
    """How often the number of a paragraph or the letter of a point does not follow the one before it."""
    last: dict[tuple[bool, bool], int] = {}
    leaps = 0
    for mark in filter(None, map(_MARK.match, text.split("\n"))):
        digit = mark[2].isdigit()
        kind, value = (bool(mark[1]), digit), int(mark[2]) if digit else _LETTERS.index(mark[2]) + 1
        leaps += value not in (1, last.get(kind, 0) + 1)
        if kind == (True, True):
            last = {}  # a new paragraph begins its points anew
        last[kind] = value
    return leaps


def _may_be_gone(orders: list[Rule], old: str, gone: list[str]) -> bool:
    """Whether the act says that these sentences go: it names their paragraph, or as many sentences and points as there are."""
    paragraphs: set[int] = set()
    parts = 0
    for rule in orders:
        if not (rule.repeals or re.search(r"\blyde", rule.line)):
            continue
        if re.search(r"\bny(?:tt|e)?\b", rule.line.lower()) and not rule.repeals and not re.search(r" og |,", rule.line[rule.line.find("§"):]):
            continue  # it only adds
        if _PART.search(rule.what.lower()):
            what = re.split(r"\bledd\b", rule.line)[-1] if "ledd" in rule.line else rule.what
            said = re.findall(r"\w+", what.lower())
            kinds = ([ORDINALS[w] for w in said if w in ORDINALS], [_LETTERS.index(w) for w in said if len(w) == 1 and w in _LETTERS], [int(w) for w in said if w.isdigit()])
            parts += sum(max(k) - min(k) + 1 if k and " til " in what else len(k) for k in kinds) or 1
        elif numbers := _named_paragraphs(rule.line):
            paragraphs |= numbers
        elif "ledd" not in rule.line or "siste" in rule.line:
            return True
    return any(sum(not any(s.strip() in ledd.get(n, "") for n in paragraphs) for s in gone) <= parts for ledd in (_paragraphs(old, True), _paragraphs(old, False)))


def _in_place(orders: list[Rule], new: list[str], heading: str) -> bool:
    """Whether what each rule gives stands in the order it gives it, and together where it is one paragraph."""
    count = Counter(new)
    for rule in orders:
        gives = sentences("\n".join(rule.gives))
        once = [s for s in gives if count[s] == 1]
        at = [new.index(s) for s in once]
        if at != sorted(at):
            return False
        if rule.whole and [s for s in new if count[s] == 1 and s.strip() not in heading] != [s for s in once if s.strip() not in heading]:
            return False
        if ("ledd" in rule.what and not re.search(r"punktum|bokstav|\bnr\b|, | og ", rule.what) and len(at) == len(gives) > 1 and at != list(range(at[0], at[0] + len(at)))):
            return False
    return True


def _follows(before: Mapping[str, Any], row: Mapping[str, Any], lines: list[str]) -> bool:
    here = about(lines, row["law"])
    orders, pairs = rules(here, row["number"]), swaps(lines, row["law"], row["number"])
    if pairs and wording(row) != wording(before) and _only_swapped(words(f"{before['title']} {before['text']}"), words(f"{row['title']} {row['text']}"), pairs):
        return True
    if not orders:
        return False
    pairs |= {(tuple(words(a)), tuple(words(b))) for rule in orders for a, b in _SWAPPED.findall(rule.line)}

    def swapped(a: str, b: str) -> bool:
        return bool(pairs) and _only_swapped(a.split(), b.split(), pairs)

    given = sentences("\n".join(line for rule in orders for line in rule.gives))
    title, heading = run(row["title"]), run(f"§ {row['number']} {row['title']}")
    if title != run(before["title"]) and not swapped(run(before["title"]), title):
        if title not in {run(re.sub(r"^§ ?[\w-]+(?: [a-z])?\. ?", "", x)) for x in here} and not any(title in run(x) for rule in orders for x in rule.gives):
            return False
    old, new = sentences(before["text"]), sentences(row["text"])
    if old == new and title == run(before["title"]):
        return before["text"].lower() == row["text"].lower() and before["text"] != row["text"]  # a capital letter is all that changed
    had, all_old, all_new = Counter(old), run(before["text"]), run(row["text"])
    gone, explained = [s for s in old if s not in new], set()
    for s in new:
        if s in had or s in given:
            continue
        was = {o for o in gone if swapped(o, s)}
        if not was:  # a sentence the splitting took for one with its neighbour: what the act gives is taken out, and the rest must have stood there
            rest = [s]
            for g in sorted(set(given), key=len, reverse=True):
                rest = [f" {y.strip()} " for x in rest for y in x.split(g) if y.strip()]
            if rest == [s] or not all(x in all_old for x in rest):
                return False
            was = {o for o in gone if any(x in o for x in rest)}
        explained |= was
    if any(g not in all_new and g.strip() not in heading for g in given):
        return False
    gone = [s for s in gone if s not in explained]
    if gone and not _may_be_gone(orders, before["text"], gone):
        return False
    if _leaps(row["text"]) > _leaps(before["text"]) and not any(rule.repeals for rule in orders):
        return False
    if not _in_place(orders, new, heading):
        return False
    count = Counter(new)
    still = {s for s in new if had[s] == count[s] == 1 and s not in given}
    return [s for s in new if s in still] == [s for s in old if s in still]


def found_in(row: Mapping[str, Any], before: Mapping[str, Any] | None, lines: list[str] | None, others: Mapping[str, set[str]] | None = None) -> str | None:
    """``whole``, ``parts`` or None. ``before`` is the version this one replaced, and ``others`` the wordings each number of the law has had until now."""
    if lines is None:
        return None
    if row["text"] and re.search(r"(?m)^\w{1,2}[.)](?: $|\Z)", row["text"]):
        return None  # a point with a letter and no words: Lexifina has lost what the act gives (a point that only holds others has no space after the letter)
    if row["text"] is None:
        return "whole" if any(_takes_out(line, row["number"]) for line in about(lines, row["law"])) else None
    if run(row["text"]) in _run_of_act("\n".join(lines)) and _printed_whole(lines, row):
        return "whole"
    if any(wording(row) in (others or {}).get(number, ()) for number in renumbered(about(lines, row["law"]), row["number"])):
        return "parts"  # the same words under a new number, as the act says
    return "parts" if before and before["text"] is not None and _follows(before, row, lines) else None
