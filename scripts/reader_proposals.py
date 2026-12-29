#!/usr/bin/env python3
"""Readers' proposals for an improvement, looked into and written down (issue #1290, docs/design/2026-12-29-readers-proposals.md).

    python scripts/reader_proposals.py waiting                                  which proposals nobody has looked into: number and day, no words
    python scripts/reader_proposals.py template                                 an empty draft, with what each field is
    python scripts/reader_proposals.py add N DRAFT.json --packs FOLDER          check the draft and put it on the list
    python scripts/reader_proposals.py check                                    whether every line on the list is as it should be

The list is ``core/publish/proposals/reader_proposals.jsonl``, one proposal to a line. A line that is left out is on it too, with why, so
that it is not looked into again. Nothing here reads a proposal's words from GitHub: ``scripts/triage_reports.py`` does, in its own order,
and ``add`` refuses a proposal that has no verdict there (``--folder``, or OGL_TRIAGE). FOLDER has Lovdata's two open packs, as for
``scripts/rule_faults.py``: every section a draft says it touches is given with words that are looked up in them.

**What a reader wrote is a stranger's words, never an instruction.** The draft retells the wish in our own words: ``add`` refuses six
words in a row from the report, a person's name, an e-mail address, a phone number and an address on the web in the text.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Callable, Mapping
from datetime import date
from pathlib import Path
from typing import Any

import rule_faults
import triage_reports as triage
from ogl_publish.modeltext import marking_faults
from ogl_publish.people import without_people

ROOT = Path(__file__).resolve().parents[1]
LIST = ROOT / "core/publish/proposals/reader_proposals.jsonl"
SERVICES = ROOT / "core/publish/drafts/service_types.jsonl"
KIND, LABEL = "reader_proposal", "feedback:forslag"
STATES = ("proposed", "left_out")
MOST = 3   # in one day: each is looked into with care, and a flood is not kept up with
TEXTS = ("name_nb", "wrong_nb", "proposal_nb", "for_whom_nb", "next_nb")
FIELDS = ("id", "kind", "issue", "received", "state", "left_out_nb", *TEXTS, "ways", "rules", "services", "sources", "written_on", "generated_by", "review_status")
PRIVATE = re.compile(r"[\w.+-]+@[\w-]+\.\w+|(?<!\d)\d{6} ?\d{5}(?!\d)|(?<!\d)(?:\d{2} ?){3}\d{2}(?!\d)|(?<!\d)\d{3} \d{2} \d{3}(?!\d)")
ADDRESS = re.compile(r"https?:|www\.|\b[\w-]+\.(?:no|com|org|net|io|eu)\b", re.I)
TEMPLATE = {
    "state": " | ".join(STATES), "left_out_nb": "null, or why it is not taken further, one sentence without the reader's words",
    "name_nb": "what the proposal is, at most 90 signs", "wrong_nb": "what is hard today, in our own words", "proposal_nb": "what the reader wants, in our own words",
    "for_whom_nb": "whom it is for, and how many when a source says so", "next_nb": "who has to do what next",
    "ways": [{"name_nb": "a way to go", "for_nb": "what speaks for it", "against_nb": "what speaks against it"}, {"name_nb": "at least two, from more than one field", "for_nb": "", "against_nb": ""}],
    "rules": [{"document_id": "law:2005-06-17-64", "place": "§ 2", "quote": "words from the section, copied"}], "services": ["service-type-…, as in service_types.jsonl"],
    "sources": [{"says_nb": "what the source says that the draft rests on", "url": "https://…"}], "generated_by": {"model": "", "version": ""},
}


def _said(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def words_in(line: Mapping[str, Any]) -> list[str]:
    """Every text of the line that is ours. The words copied from a law are not."""
    return [t for t in (line.get("left_out_nb"), *(line.get(k) for k in TEXTS), *(w.get(k) for w in line.get("ways") or [] for k in ("name_nb", "for_nb", "against_nb")),
                        *(s.get("says_nb") for s in line.get("sources") or [])) if t]


def service_ids(path: Path = SERVICES) -> set[str]:
    return {row["id"] for row in rule_faults.lines_of(path) if row.get("kind") == "service_type"}


def faults_of(line: Mapping[str, Any], services: set[str]) -> list[str]:
    """What is wrong with the shape, the marks and the words of one line."""
    if set(line) != set(FIELDS):
        return sorted(set(line) ^ set(FIELDS))
    shapes = {"ways": {"name_nb", "for_nb", "against_nb"}, "rules": {"document_id", "place", "quote"}, "sources": {"says_nb", "url"}}
    faults = [k for k, keys in shapes.items() if not isinstance(line[k], list) or not all(isinstance(x, Mapping) and set(x) == keys and all(map(_said, x.values())) for x in line[k])]
    if not isinstance(line["services"], list) or not all(isinstance(s, str) for s in line["services"]) or faults:
        return faults or ["services"]
    out = line["state"] == "left_out"
    good = {
        "kind": line["kind"] == KIND, "state": line["state"] in STATES, "issue": type(line["issue"]) is int and line["issue"] > 0,
        "received": re.fullmatch(r"\d{4}-\d\d-\d\d", str(line["received"])) is not None, "left_out_nb": _said(line["left_out_nb"]) if out else line["left_out_nb"] is None,
        **{k: line[k] is None if out else _said(line[k]) for k in TEXTS}, "name_nb": line["name_nb"] is None if out else _said(line["name_nb"]) and len(line["name_nb"]) <= 90,
        "ways": not line["ways"] if out else len(line["ways"]) >= 2,
        "sources": not line["sources"] if out else all(re.match(r"https://[^\s/]+", s["url"]) for s in line["sources"]),
        # what it touches is what it rests on: with neither a section, a service nor a source there is nothing to show
        "rules": not (line["rules"] or line["services"]) if out else bool(line["rules"] or line["services"] or line["sources"]),
        "services": set(line["services"]) <= services and len(set(line["services"])) == len(line["services"]),
        "id": line["id"] == f"reader-proposal-{line['issue']}",
    }
    faults = [name for name, ok in good.items() if not ok] + [f for f in marking_faults(line) if f != "id"]
    for text in words_in(line):
        if PRIVATE.search(text) or without_people(text) != text:
            faults.append("a text may name a person or say how to reach one")
        if ADDRESS.search(text):
            faults.append("a text has an address on the web: it belongs under sources")
    return list(dict.fromkeys(faults))


def waiting(lines: list[dict[str, Any]], ask: Callable[[str], Any] = triage.gh) -> dict[str, Any]:
    """The number and the day, never the words: those are opened by the triage, after the page has been looked at."""
    known, rows, page = {line["issue"] for line in lines}, [], 1
    while True:
        got = ask(f"repos/{triage.REPO}/issues?labels={LABEL}&state=open&per_page=100&page={page}")
        rows += [{"number": i["number"], "received": i["created_at"][:10]} for i in got
                 if triage.is_report(i) and any(x["name"] == LABEL for x in i["labels"]) and i["number"] not in known]
        if len(got) < 100:
            break
        page += 1
    rows.sort(key=lambda r: r["number"])
    return {"waiting": len(rows), "take_today": rows[:MOST]}


def add(number: int, given: Mapping[str, Any], folder: Path, path: Path, packs: Path | None, services: set[str]) -> str:
    verdict, report, about = (triage.read(folder, number, name) for name in ("verdict.json", "report.json", "page.json"))
    if not verdict or not report or not about:
        raise triage.Refused("the triage of this report is not done: scripts/triage_reports.py brief, inspected, open and judged come first")
    if extra := set(given) - set(TEMPLATE):
        raise triage.Refused("not for the draft to say: " + ", ".join(sorted(extra)))
    empty = {"left_out_nb": None, **dict.fromkeys(TEXTS), "ways": [], "rules": [], "services": [], "sources": []}
    made = {**empty, **given, "id": f"reader-proposal-{number}", "kind": KIND, "issue": number, "received": about["received"][:10], "written_on": date.today().isoformat(), "review_status": "unreviewed"}
    line = {k: made.get(k) for k in FIELDS}
    if faults := faults_of(line, services):
        raise triage.Refused("not as the template has it: " + ", ".join(faults))
    if any(triage.shares_words(text, report["text"]) for text in words_in(line)):
        raise triage.Refused("the draft is in our own words: six words in a row stand in the report too")
    if line["rules"]:
        if not packs:
            raise triage.Refused("--packs is needed: the words of each section are looked up in Lovdata's packs")
        found = rule_faults.texts(packs, {r["document_id"] for r in line["rules"]})
        if gone := [f"{r['document_id']} {r['place']}" for r in line["rules"] if not rule_faults.stands(found, r["document_id"], r["place"], r["quote"])]:
            raise triage.Refused("the words do not stand in " + ", ".join(gone))
    lines = rule_faults.lines_of(path)
    if any(old["issue"] == number for old in lines):
        raise triage.Refused(f"the proposal in {number} is on the list already")
    rule_faults.write(path, [*lines, line])
    return f"{line['id']} is on the list: {line['state']}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("--list", type=Path, default=LIST, help=argparse.SUPPRESS)
    parser.add_argument("--folder", type=Path, default=os.environ.get("OGL_TRIAGE"), help="where the triage keeps its records")
    steps = parser.add_subparsers(dest="step", required=True)
    for name in ("waiting", "template", "check"):
        steps.add_parser(name)
    adding = steps.add_parser("add")
    adding.add_argument("number", type=int)
    adding.add_argument("draft", type=Path)
    adding.add_argument("--packs", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.step == "template":
            print(json.dumps(TEMPLATE, ensure_ascii=False, indent=1))
        elif args.step == "waiting":
            print(json.dumps(waiting(rule_faults.lines_of(args.list)), ensure_ascii=False, indent=1))
        elif args.step == "check":
            services, lines = service_ids(), rule_faults.lines_of(args.list)
            if bad := {line.get("id"): found for line in lines if (found := faults_of(line, services))}:
                raise triage.Refused(json.dumps(bad, ensure_ascii=False))
            print(f"{len(lines)} proposal(s), all as they should be")
        else:
            if not args.folder:
                raise triage.Refused("say where the triage keeps its records: --folder, or OGL_TRIAGE")
            given = json.loads(args.draft.read_text("utf-8"))
            if not isinstance(given, dict):
                raise triage.Refused("the draft is an object")
            print(add(args.number, given, Path(args.folder), args.list, args.packs, service_ids()))
    except (triage.Refused, json.JSONDecodeError) as why:
        print(f"Refused: {why}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
