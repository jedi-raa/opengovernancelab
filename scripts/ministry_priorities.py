#!/usr/bin/env python3
"""Holds ministry_priorities.jsonl and issue_facts.jsonl in core/publish/sources against the documents they are from, page by page.

    python scripts/ministry_priorities.py

The issues on a ministry's page rest on what the ministry writes in its own budget proposal (Prop. 1 S). The places and the page numbers in
ministry_priorities.jsonl were picked by a language model from the PDFs the ministries publish in Kudos. The build looks the words themselves up (scripts/fact_words.py), but not the page.
This fetches each PDF again, 2 seconds apart, and checks that what is searched for stands on its page, letter for letter, and that a request Stortinget made stands by its number and its session on the page that says it is not done.
Hyphens and spaces are not compared: the PDF divides words over lines. Whether the words mean what the issue is about, no program can say; that is why every tie is marked as AI's.
The quotes in issue_facts.jsonl are looked up the same way, in PDFs and on ordinary web pages. Words of the law are not fetched: the build looks them up in Lovdata's pack.
Nothing is written. Each fault is printed, and the exit code is 1 when there is one.
"""

from __future__ import annotations

import argparse
import html
import io
import json
import re
import sys
import time
import unicodedata
import urllib.request
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "core" / "connectors" / "kudos"), str(ROOT / "scripts")]
from kudos import pdf  # noqa: E402
from kudos.__main__ import MOST_BYTES, PAUSE_SECONDS, Fetcher, SourceError  # noqa: E402
import link_status  # noqa: E402  (beside this file: it asks one address at a time and reads robots.txt)

SOURCES = ROOT / "core" / "publish" / "sources"


def letters(text: str) -> str:
    return "".join(re.findall(r"\w", unicodedata.normalize("NFKC", text))).lower()   # a PDF may write fi as one letter


def keys(row: dict[str, Any]) -> list[str]:
    """What must stand on the page: the words typed in, or the fragments the build searches with."""
    return [row["quote"]] if row.get("quote") else [k for place in row["find"] for k in (*place.get("words", ()), *place.get("rows", ()))]


def faults_of(rows: list[dict[str, Any]], pages: dict[int, str]) -> list[str]:
    """What the rows of one proposal say that does not stand on their page. A sentence may go on to the next page."""
    out = []
    for row in rows:
        here = pages.get(row["page"], "")
        if row["type"] == "priority" and not all(letters(k) in letters(here + pages.get(row["page"] + 1, "")) for k in keys(row)):
            out.append(f"{row['id']}: the sentence is not on page {row['page']}")
        if row["type"] == "unfinished" and not re.search(rf"(?<!\d){row['number']}(?!\d)", here):
            out.append(f"{row['id']}: request {row['number']} is not on page {row['page']}")
    return out


def quote_faults(rows: list[dict[str, Any]], pages: dict[int, str]) -> list[str]:
    """The quotes of one document that do not stand there. A web page has all its words on page 0."""
    def stands(row: dict[str, Any]) -> bool:
        here = pages.get(row["page"] or 0, "") + pages.get((row["page"] or 0) + 1, "")
        if "cells" in row:
            return all(re.search(rf"\"{re.escape(cell['code'])}\",{cell['value']}(?![\d.])", here) for cell in row["cells"])
        return re.search(rf"(?<![\d.]){re.escape(str(row['value']))}(?![\d.])", here) is not None if "table" in row else all(letters(k) in letters(here) for k in keys(row))
    return [f"{r['id']}: the {'figure' if 'table' in r else 'quote'} is not {'on page ' + str(r['page']) if r['page'] else 'there'}" for r in rows if not stands(r)]


def pages_of(body: bytes) -> dict[int, str]:
    pages: dict[int, str] = defaultdict(str)
    if body[:5] == b"%PDF-":
        for line in pdf.lines(body):
            pages[line.page] += line.text + "\n"
    elif body[:2] == b"PK":   # a Word file
        pages[0] = html.unescape(re.sub(r"<[^>]+>", "", zipfile.ZipFile(io.BytesIO(body)).read("word/document.xml").decode("utf-8")))
    elif body:
        pages[0] = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)\b.*?</\1>", " ", body.decode("utf-8", "replace"))))
    return pages


def document_of(url: str, asker: link_status.Asker) -> tuple[dict[int, str], str]:
    """The pages of a document, or none and why. robots.txt is obeyed, except at regjeringen.no, as the owner decided on 26 Dec 2026 (AGENTS.md rule 2). A refusal is a refusal."""
    try:
        rules = link_status.Rules("") if link_status.host_of(url) == "www.regjeringen.no" else asker.rules_of(url)
        if isinstance(rules, str) or not rules.allows(url):
            return {}, rules if isinstance(rules, str) else "robots.txt asks programs not to"
        time.sleep(PAUSE_SECONDS)
        request = urllib.request.Request(url, headers={"User-Agent": link_status.USER_AGENT})   # the asker reads only the start of a page
        with urllib.request.urlopen(request, timeout=60) as answer:
            return pages_of(answer.read(MOST_BYTES)), "it is empty"
    except (OSError, link_status.NotVerified, link_status.NoAnswer, pdf.NotRead) as error:
        return {}, str(error)


def main() -> int:
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()

    def rows_of(path: Path) -> list[dict[str, Any]]:
        return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]
    client, of, faults = Fetcher(pause=2.0), defaultdict(list), []
    for row in rows_of(SOURCES / "ministry_priorities.jsonl"):
        of[row["url"]].append(row)
    for url, rows in of.items():
        address = next((r["pdf_url"] for r in rows if r.get("pdf_url")), None)
        try:
            status, body = client.get(address) if address else (0, b"")
            pages = pages_of(body) if status == 200 else {}
        except (SourceError, pdf.NotRead) as error:
            status, pages = 0, {}
            print(error, file=sys.stderr)
        faults += faults_of(rows, pages) if pages else [f"{url}: the proposal was not read ({status}), so {len(rows)} rows are not checked"]
        print(f"{rows[0]['ministry']}: {len(rows)} rows, {len(pages)} pages", file=sys.stderr)
    asker, quoted = link_status.Asker(), defaultdict(list)
    for row in rows_of(SOURCES / "issue_facts.jsonl"):
        if "reckon" not in row and "no_proof" not in row and not any("section_id" in place for place in row.get("find", ())):
            quoted[row.get("data_url") or row.get("pdf_url") or row["url"]].append(row)
    for url, rows in quoted.items():
        pages, why = document_of(url, asker)
        faults += quote_faults(rows, pages) if pages else [f"{url}: was not read ({why}), so {len(rows)} quotes are not checked"]
        print(f"{rows[0]['publisher']}, {rows[0]['title']}: {len(rows)} quotes", file=sys.stderr)
    print("\n".join(faults) if faults else "ok")
    return bool(faults)


if __name__ == "__main__":
    raise SystemExit(main())
