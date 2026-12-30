"""The laws in English, and the short texts that stand beside them (issue #1344): drafts an AI model wrote before the build. Nobody has checked them.

They are lines of kind ``law_in_english`` in a file given with ``--model-drafts``, and no model is called here. A line is one section or heading of a law, or one text beside
the laws. A section is named by a mark of its Norwegian words (``english.mark_of``) and not by its number: when a law changes, its old translation is no longer found, and the page
shows the Norwegian. The page at ``/tvilling/en.html`` is the only one that shows them.

The file is many times larger than the other drafts together, so its lines are known by how they begin (``english.BEGINS``) and are read here only.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..build import Build
from ..english import BEGINS, LAW_KIND
from ..modeltext import REVIEW_STATUS, day_nb, marking_faults
from ..tables import Column, Table
from .modeltext import INPUT, drafts_of

FIELDS = {"kind", "id", "about", "norwegian", "title", "text", "written_on", "generated_by", "review_status"}
MARKING = "laws in English: every row carries generated_by, review_status unreviewed and the AI mark"

LAW_IN_ENGLISH = Table(
    name=LAW_KIND, sources=(INPUT,),
    description="A section or heading of a law, or a short text that stands beside the laws, in English. An AI model's draft and no official translation. Not reviewed by anyone. The Norwegian text applies.",
    key=("id",),
    columns=(
        Column("id", nullable=False), Column("about", nullable=False, description="law (a section or a heading) or beside (a text that stands beside the laws)"),
        Column("norwegian", nullable=False, description="for a law the mark of the Norwegian title and words (the first twelve figures of a SHA-256 sum); for a text beside the laws the Norwegian text itself"),
        Column("title", nullable=False, description="the title of the section in English; empty when it has none"), Column("text", nullable=False, description="the words in English"),
        Column("written_on", nullable=False, description="the day the model wrote it (YYYY-MM-DD)"), Column("generated_by", "json", nullable=False, description="model and version"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
        Column("mark", nullable=False, description="that AI translated it, the model, the day, and that nobody has validated it"),
    ))
TABLES = (LAW_IN_ENGLISH,)


def mark(line: Mapping[str, Any]) -> str:
    return f"Oversatt av KI ({line['generated_by']['model']} {line['generated_by']['version']}, {day_nb(line['written_on'])}). Ikke validert."


def made_wrong(line: Any) -> list[str]:
    """What is wrong with how a line is marked and made. One such line stops the build."""
    if not isinstance(line, dict):
        return ["line"]
    faults = marking_faults(line)
    if set(line) != FIELDS:
        return [*faults, "fields"]
    law = line["about"] == "law"
    return faults + [name for name, wrong in (
        ("about", line["about"] not in ("law", "beside")), ("norwegian", not line["norwegian"] or (law and not re.fullmatch(r"[0-9a-f]{12}", line["norwegian"]))),
        ("text", not (line["title"] or line["text"]))) if wrong]


def files_with_laws(build: Build) -> dict[str, list[Any]]:
    held = {}
    for i in build.inputs:
        if i.name == INPUT or i.name.startswith(INPUT + "_"):
            if lines := [json.loads(line) for line in Path(i.path).read_text("utf-8").splitlines() if line.startswith(BEGINS)]:
                held[i.name] = lines
    return held


def run(build: Build, options: Mapping[str, Any]) -> None:
    files = files_with_laws(build)
    lines = [line for held in files.values() for line in held]
    if turned := drafts_of(build, LAW_KIND):  # no step would read it
        build.check_none("laws in English: every line begins with its kind", [line.get("id") for line in turned])
    if not lines:
        return
    wrong = [(line.get("id") if isinstance(line, dict) else None, faults) for line in lines if (faults := made_wrong(line))]
    build.check_none("laws in English: every line is marked and made as it must be", wrong)
    build.check_none("laws in English: no text is there twice", [k for k, n in Counter((line.get("about"), line.get("norwegian")) for line in lines).items() if n > 1])
    rows = [{k: v for k, v in line.items() if k != "kind"} | {"mark": mark(line)} for line in lines if not made_wrong(line)]
    build.add(Table(name=LAW_IN_ENGLISH.name, sources=tuple(files), description=LAW_IN_ENGLISH.description, key=LAW_IN_ENGLISH.key, columns=LAW_IN_ENGLISH.columns), rows)
    build.check_none(MARKING, [r["id"] for r in rows if not (r["generated_by"].get("model") and r["generated_by"].get("version") and r["review_status"] == REVIEW_STATUS and r["mark"] == mark(r))])  # what was written is read again
    build.notes["laws_in_english"] = {**{about: sum(r["about"] == about for r in rows) for about in ("law", "beside")}, "reviewed": 0}
