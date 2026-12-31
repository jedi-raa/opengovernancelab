"""How long each section of a law was when it was announced, and how long the new wording is where an act changes one.

One record for each law file in the packs, amending acts included:

- ``sections``: the act's own sections, ``[number, characters]``, as they were announced. The heading is not counted.
- ``wordings``: what the act does to sections of other laws, ``[law, number, what, characters]``. It is read from the lines
  such an act is written in: "I lov 13. august 1915 nr. 5 om domstolene gjøres følgende endringer:", "§ 66 a skal lyde:", and
  then the new words. ``what`` is ``whole`` (the whole section has a new wording, or is new), ``add`` (a new paragraph, point
  or sentence), ``part`` (a part has a new wording; how much it replaced is not said), ``cut`` (a part is repealed) or
  ``gone`` (the section is repealed). ``characters`` is the length of the new words.

- ``kept_back``: the laws it repeals where some sections have a day of their own.

A line the reader does not know gives nothing, so a missing record says only that no such line was read.
"""

from __future__ import annotations

import html
import re
from typing import Any

from .inforce import MONTHS

WHATS = ("whole", "add", "part", "cut", "gone")
_TAG = re.compile(r"<[^>]+>")
_HEADING = re.compile(r"<h\d.*?</h\d>", re.DOTALL)
_SECTION = re.compile(r'<article class="legalArticle"[^>]*data-name="(§[^"]*)"[^>]*>(.*?)(?=<article class="legalArticle"|<section class="section"|</section>|</main>)', re.DOTALL)
_BLOCK = re.compile(r"<(article|h\d|li|p)\b[^>]*>(.*?)(?=<(?:article|h\d|li|p|section)\b|</main>|$)", re.DOTALL)
_LAW = re.compile(rf"\b(\d{{1,2}})\.? ({'|'.join(MONTHS)}) (\d{{4}}) nr\.? ?(\d+)", re.IGNORECASE)
_KEPT = re.compile(rf"\bopphev(?:ingen|inga|elsen) av (?:lov )?(?:av )?(\d{{1,2}})\.? ({'|'.join(MONTHS)}) (\d{{4}}) nr\.? ?(\d+)(?:(?!\blov \d).){{0,200}}?§+ ?\d(?:(?!\blov \d).){{0,120}}? i kraft\b", re.IGNORECASE)
_NAMES_A_LAW = re.compile(r"endring|endres|endrast|gjøres|vert det gjort", re.IGNORECASE)
_LAW_FIRST = re.compile(r"^(?:I\s+)?(?:lov|\d{1,3}\.)\s", re.IGNORECASE)
_LINE = re.compile(r"^(?:(?P<new>Ny|Nye|Nytt|Nåværende)\s+)?§+\s*(?P<number>[\dA-Za-z]+(?:[-–][\dA-Za-z]+)*(?:\s?[a-zæøå](?![a-zæøå]))?)\s*(?P<rest>.*?)\s*"
                   r"(?P<verb>skal lyde|skal lyda|skal heite|oppheves|opphevast|vert oppheva)\b\s*:?", re.IGNORECASE)
_ONLY_HEADING = re.compile(r"^(?:med overskrift|og overskrift|overskrift og)")
_ADDS = re.compile(r"\bnytt?\b|\bnye\b")
_ENDS = re.compile(r"^(?:§|Kapittel|Nåværende|Ny |Nytt |[IVX]+$|Overskriften)")
_NUMBERED = re.compile(r"^§\s*[\d-]+\s*[a-z]?\.\s")   # "§ 5. Tittel" is the new wording's own heading


def text_of(markup: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(_TAG.sub(" ", markup))).strip()


def number_key(number: str | None) -> str:
    """"§ 3-2 A." and "3-2a" are the same section."""
    return re.sub(r"[§\s.]", "", number or "").lower()


def own_sections(markup: str) -> list[list[Any]]:
    out: dict[str, int] = {}
    for number, body in _SECTION.findall(markup):
        out.setdefault(number_key(number), max(1, len(text_of(_HEADING.sub(" ", body)))))
    return [[number, length] for number, length in out.items()]


def wordings(markup: str) -> list[list[Any]]:
    body = markup[markup.find("<main"):] if "<main" in markup else ""
    body = body[max(0, body.find("<section")):]
    out: list[list[Any]] = []
    law, current = None, None
    for block in _BLOCK.finditer(body):
        text = text_of(block[2])
        if not text:
            continue
        line = _LINE.match(text)
        if not line and (len(text) < 420 and _NAMES_A_LAW.search(text) or len(text) < 300 and _LAW_FIRST.match(text)):
            named = _LAW.search(text)
            if named:
                law = f"law:{named[3]}-{MONTHS.index(named[2].lower()) + 1:02d}-{int(named[1]):02d}-{int(named[4])}"
                current = None
                continue
        if line and law:
            rest, repealed = line["rest"].strip().lower(), line["verb"].lower().startswith(("opphev", "vert"))
            if not rest or _ONLY_HEADING.match(rest):
                what = "gone" if repealed else "whole"
            else:
                what = "cut" if repealed else "add" if _ADDS.search(rest) else "part"
            out.append([law, number_key(line["number"]), what, len(text[line.end():].strip())])
            current = None if repealed else out[-1]
        elif current and _ENDS.match(text) and not _NUMBERED.match(text):
            current = None
        elif current:
            current[3] += len(text) + bool(current[3])   # a space between two paragraphs, none before the first
    return out


def kept_back(markup: str) -> list[str]:
    """The laws an act repeals with a day of its own for some of the sections: "Fra samme tidspunkt trer opphevingen av lov 9. juni 1903 nr. 7 … § 5 og §§ 17 til 23 i kraft"."""
    return sorted({f"law:{m[3]}-{MONTHS.index(m[2].lower()) + 1:02d}-{int(m[1]):02d}-{int(m[4])}" for m in _KEPT.finditer(text_of(markup))})


def read_act(law: str, title: str | None, in_force: str | None, markup: str) -> dict[str, Any]:
    return {"type": "law_lengths", "law": law, "title": title, "date_in_force_raw": in_force, "sections": own_sections(markup), "wordings": wordings(markup), "kept_back": kept_back(markup)}
