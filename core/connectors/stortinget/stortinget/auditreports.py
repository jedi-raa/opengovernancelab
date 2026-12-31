"""Who Riksrevisjonen's own report says is responsible, for an audit whose recommendation does not say it (issue #831).

The page of a ministry shows an audit's overall grade only with a sentence that names the ministry as responsible (issue #709). The control
committee's recommendation often leaves that sentence out; the report has it. Stortinget publishes the reports as PDFs. This reads the lines of
one, puts them together to paragraphs, and finds the sentence. The PDF also binds in the letters between Riksrevisjonen and the ministers: those are
not Riksrevisjonen's report and are left out (``without_letters``). Nothing is put in other words, and a sentence that cannot be read whole is not used.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from . import audits

# "X fikk ansvar for å forvalte …": given to it for what the audit is of. "X hadde ansvaret" says that it no longer has it.
_GOT = re.compile(audits._LIST + r"\s+fikk\s+" + audits._WORDS + r"{0,3}?[\w-]*ansvar")
_NOT_ITS_OWN = re.compile(r"\b(?:hadde|delegert|tidligere|tidlegare|overført|inntil)\b", re.I)
_ALL_OF_IT = re.compile(r"\b(?:overordne[dt]e?|overordna|hovedansvar\w*|hovudansvar\w*|samordningsansvar\w*)\b", re.I)
_SAYS_IT = re.compile(r"(?:et|lig|leg)?\b(?!-)")   # "ansvar", "ansvaret", "ansvarlig", not "ansvarlige departementer"
_DIVIDED = "\ue000"   # stands where a word is divided over two lines, until it is known whether it has a hyphen
_NOT_JOINED = re.compile(r"(?:og|eller|til)\b")     # "Landbruks-" at the end of a line and "og matdepartementet" on the next are two words
# The heading of a letter bound into the PDF, or of the chapter on the minister's answer: "Statsrådens svar", "Svarbrev frå statsrådane", "Riksrevisjonens brev til …".
_LETTER = re.compile(r"^(?P<chapter>\d+\s+)?(?:Statsråden(?:e?s)? svar\b|Svar(?:brev)? (?:fra|frå) statsråd|Brev (?:fra|frå) Riksrevisjonen til|Riksrevisjonens (?:likelyd[ae]nde )?brev til)", re.I)
_ANNEX, _CHAPTER = re.compile(r"^Vedlegg\s+\d+\b", re.I), re.compile(r"^\d+\s+\S")


@dataclass
class Paragraph:
    page: int
    size: float
    text: str


def paragraphs(lines: Iterable[Any]) -> list[Paragraph]:
    """The lines put together. A new one begins with another size of type, a wider gap, or a new page after a full stop."""
    out: list[Paragraph] = []
    last: Any = None
    for line in lines:
        text = line.text.replace("\u00ad", "-") if line.text.endswith("\u00ad") else line.text.replace("\u00ad", "")
        same = last is not None and round(line.size, 1) == out[-1].size and (
            last.y - line.y <= line.size * 1.75 if line.page == last.page else not out[-1].text.rstrip().endswith((".", ":")))
        if not same:
            out.append(Paragraph(line.page, round(line.size, 1), text))
        elif out[-1].text.endswith("-") and out[-1].text[-2:-1].islower() and text[:1].islower() and not _NOT_JOINED.match(text):
            out[-1].text = out[-1].text[:-1] + _DIVIDED + text
        else:
            out[-1].text = out[-1].text.rstrip() + " " + text
        last = line
    everything = "\n".join(p.text for p in out)

    def whole(m: re.Match[str]) -> str:
        """The word as the report writes it elsewhere, with or without a hyphen. Written both ways, or nowhere else: it stays divided."""
        ways = [way for way in (m[1] + m[2], m[1] + "-" + m[2]) if re.search(rf"(?<![\w-]){re.escape(way)}(?![\w-])", everything, re.I)]
        return ways[0] if len(ways) == 1 else m[0]
    for p in out:
        p.text = re.sub(rf"(\w+){_DIVIDED}(\w+)", whole, p.text)
    return out


def without_letters(parts: list[Paragraph]) -> list[Paragraph]:
    """The paragraphs that are not in a letter. One begins at its heading, and ends at the next annex; a chapter on the answer ends at the next chapter."""
    sizes: Counter[float] = Counter()
    for p in parts:
        sizes[p.size] += len(p.text)
    heading = 1.2 * sizes.most_common(1)[0][0] if sizes else 0.0
    out, until = [], None
    for p in parts:
        if p.size >= heading:
            if found := _LETTER.match(p.text):
                until = _CHAPTER if found["chapter"] else _ANNEX
                continue
            if until and (until.match(p.text) or _ANNEX.match(p.text)):
                until = None
        if until is None:
            out.append(p)
    return out


def _named(sentence: str) -> list[str]:
    if sentence.rstrip().endswith("?") or audits._OTHER_SPEAKER.search(sentence) or _NOT_ITS_OWN.search(sentence):
        return []
    return audits._ministries([m["of"] for pattern in (*audits._RESPONSIBLE, _GOT) for m in pattern.finditer(sentence) if m[0].endswith("ansvarlig") or _SAYS_IT.match(sentence, m.end())])


def responsible_in(parts: list[Paragraph], ministry: str) -> dict[str, Any] | None:
    """The sentence of the report that says the ministry is responsible, and its page: one on the overall responsibility if there is one, else the first.

    One with a word divided over two lines is used only when the report writes that word one way elsewhere."""
    found = []
    for p in without_letters(parts):
        for sentence in audits._SENTENCE.split(p.text):
            sentence = sentence.strip()
            if ministry not in _named(sentence) or not sentence.endswith(".") or _DIVIDED in sentence:
                continue
            found.append((not _ALL_OF_IT.search(sentence), p.page, sentence))
    if not found:
        return None
    _, page, sentence = min(found, key=lambda f: f[:2])
    return {"sentence": sentence, "page": page}


def missing(audit: Mapping[str, Any]) -> list[str]:
    """The ministries of an audit with an overall grade that the recommendation names nobody responsible for. An audit without one gains nothing."""
    overall = audit.get("overall")
    return [m for m in audit["ministries"] if m not in {r["ministry"] for r in overall["responsible"]}] if overall else []
