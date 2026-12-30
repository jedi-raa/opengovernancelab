"""What a section of some laws said before this project began to keep the wordings (issues #556 and #578).

The versions come from lexifina/norway-law, which has put them together from Norsk Lovtidend, and the connector ``lexifina`` has held each of them
against the announcement (``python -m lexifina check``). For the laws it has no history of, the same run takes the wordings Norsk Lovtidend prints whole
(``made_from: lovtidend``), and nothing of Lexifina's is named there. They stand beside the build and are no part of it, as the kept wordings do (``sectionhistory``).

**The last check is made here.** The newest version of a section must be what the section says in this build, or what it said at some time since the
keeping began. Otherwise a change has been missed, and none of the section's versions are shown. ``left_out`` says how many. Today's text is thus never
shown as an earlier day's, and an earlier day's is never shown as of today.
"""

from __future__ import annotations

import re
import sqlite3
from collections import Counter
from collections.abc import Mapping
from typing import Any

FORMAT = 1
FOLDER = "data/earlier_law/"
_MARK = re.compile(r"(?m)^\s*(\(\w{1,3}\)|[-*–]|\w{1,2}[.)])\s+")  # the letter of a point: Lovdata's pack keeps it beside the text


def same_words(text: str | None) -> str:
    return re.sub(r"\W+", "", _MARK.sub("", text or "")).lower()


def number_key(number: str | None) -> str:
    return re.sub(r"[§\s]", "", number or "").lower()


def files(checked: Mapping[str, Any], db: sqlite3.Connection, history: Mapping[str, Any] | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """The files of the exported folder by name, and what ``data/build.json`` says of them."""
    if checked.get("format") != FORMAT:
        raise ValueError("the file of earlier law versions has a format this code cannot read")
    out, about = {}, {"repository": checked["repository"], "commit": checked["commit"], "licence": checked["licence"], "as_of": checked["as_of"], "documents": [], "sections": 0, "left_out": 0}
    for law, of in sorted(checked["laws"].items()):
        rows = [dict(r) for r in db.execute('SELECT id, number, text, status FROM "section" WHERE document_id = ?', (law,))]
        count = Counter(number_key(r["number"]) for r in rows)
        kept = (history or {}).get("versions", {}).get(law, {})
        sections = {}
        for row in rows:
            key = number_key(row["number"])
            found = of["sections"].get(key)
            if not found or count[key] > 1:
                continue
            *earlier, newest = found["versions"]
            is_today = same_words(newest["text"]) == same_words(row["text"])
            if not is_today and not any(same_words(v["text"]) == same_words(newest["text"]) for v in kept.get(row["id"], ())):
                about["left_out"] += 1
                continue
            versions = [*earlier, {**newest, "text": newest["text"] if earlier or not is_today else None}]  # one wording all the time: it is the section's own
            sections[row["id"]] = {"newest_is_today": is_today, "in_force": newest["text"] is not None, **{k: found[k] for k in ("number", "source", "since", "gaps", "formerly", "no_new_wording") if k in found}, "versions": versions}
        if sections:
            whose = {k: None if of.get("made_from") == "lovtidend" else checked[k] for k in ("repository", "commit", "licence", "as_of", "read_by")}
            out[f"{FOLDER}{law.replace(':', '-')}.json"] = {"document_id": law, "since": of["since"], **whose, "sections": sections}
            about["documents"].append(law)
            about["sections"] += len(sections)
    return out, about
