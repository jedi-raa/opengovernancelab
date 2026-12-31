"""Command line entry.

    python -m eurlex new-acts --out data/derived/eurlex [--since 2023-12-27]

Asks the Publications Office's open SPARQL endpoint for the EU acts of the last three years that are marked as relevant for the EEA, and
writes ``eu_new_acts.jsonl`` and ``eu_new_acts.manifest.json``. ``newacts`` says what a record holds. Four kinds of question, one at a
time with two seconds between. No page of EUR-Lex is asked for, no redirect is followed, and no key is needed.

Exit codes: 0 all hard checks pass; 1 a hard check failed (files are still written, with ``ok: false``); 2 the source could
not be read (nothing is written).
"""

from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from . import __version__, newacts

STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
ENDPOINT = "https://publications.europa.eu/webapi/rdf/sparql"
RECORDS_FILE = "eu_new_acts.jsonl"
MANIFEST_FILE = "eu_new_acts.manifest.json"
ATTRIBUTION = "Kilde: Den europeiske unions publikasjonskontor (Cellar, dataene bak EUR-Lex)."
# The endpoint answers from Cellar, and the Office's legal notice for Cellar says: "Cellar data and metadata is dedicated to the public domain in accordance with the Creative Commons CC0 1.0 Universal Public Domain Dedication deed" (read 27 Dec 2026).
LICENCE = "CC0-1.0"
LICENCE_URL = "https://op.europa.eu/en/web/cellar/legal-notice"
PAUSE_SECONDS = 2.0
WAITS = (10.0, 30.0, 90.0)  # seconds before the same question is asked again after 429, 5xx or a lost connection
MOST_BYTES = 80_000_000
DAYS_BACK = 3 * 365  # nine in ten acts that the Joint Committee took in were taken in within 27 months (10,007 acts from 2015 on, 27 Dec 2026)
FEWEST_ACTS = 1500  # 2,496 on 27 Dec 2026
MOST_WITHOUT_TITLE = 0.05
MOST_ROWS = 100_000


class SourceError(RuntimeError):
    """The source could not be read, or answered with something that is not a table."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None  # urllib then raises the 3xx answer as an HTTPError


def http_get(address: str, timeout: float = 120.0) -> tuple[int, bytes]:
    request = urllib.request.Request(address, headers={"User-Agent": f"opengovernancelab-eurlex/{__version__}", "Accept": "application/sparql-results+json"})
    try:
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=timeout) as response:
            body = response.read(MOST_BYTES + 1)
            if len(body) > MOST_BYTES:
                raise SourceError(f"{ENDPOINT} answered with more than {MOST_BYTES} bytes")
            return response.status, body
    except urllib.error.HTTPError as error:
        return error.code, b""
    except (urllib.error.URLError, http.client.HTTPException, TimeoutError, ConnectionError):
        return 0, b""  # lost on the way; asked again as after a 503


class Fetcher:
    """One question at a time, with a pause. No answer is kept."""

    def __init__(self, pause: float = PAUSE_SECONDS, http: Callable[[str], tuple[int, bytes]] = http_get, sleep: Callable[[float], None] = time.sleep):
        self.pause, self.http, self.sleep, self.requests = pause, http, sleep, 0

    def ask(self, query: str) -> list[dict[str, str]]:
        address, status = ENDPOINT + "?" + urllib.parse.urlencode({"query": query, "format": "application/sparql-results+json"}), 0
        for wait in (None, *WAITS):
            if wait is not None or self.requests:
                self.sleep(wait if wait is not None else self.pause)
            self.requests += 1
            status, body = self.http(address)
            if status == 200:
                try:
                    return [{key: cell["value"] for key, cell in row.items()} for row in json.loads(body)["results"]["bindings"]]
                except (ValueError, KeyError, TypeError, AttributeError) as error:
                    raise SourceError(f"{ENDPOINT} answered with something that is not a table") from error
            if status and status != 429 and status < 500:
                break  # the site says no, and it is not asked again
        raise SourceError(f"{ENDPOINT} answered {status or 'nothing'}")

    def all(self, query: Callable[[int], str]) -> list[dict[str, str]]:
        """Every row, asked for in parts. A part that is full has another after it."""
        rows: list[dict[str, str]] = []
        while True:
            more = self.ask(query(len(rows)))
            rows += more
            if len(more) < newacts.ROWS:
                return rows
            if len(rows) >= MOST_ROWS:
                raise SourceError(f"more than {MOST_ROWS} rows for one question")


def run_new_acts(out: Path, fetcher: Fetcher | None = None, since: str | None = None, retrieved_at: str | None = None) -> dict[str, Any]:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    since = since or (date.fromisoformat(retrieved_at[:10]) - timedelta(days=DAYS_BACK)).isoformat()
    fetcher = fetcher or Fetcher()
    acts = fetcher.all(lambda offset: newacts.acts_query(since, offset))
    changes = {how: fetcher.all(lambda offset, how=how: newacts.changes_query(how, since, offset)) for how in newacts.CHANGES}  # type: ignore[misc]
    records = newacts.records(acts, changes, fetcher.all(lambda offset: newacts.decisions_query(since, offset)), retrieved_at)
    without_title = [r["celex"] for r in records if not r["document_title"]]
    failures = []
    if len(records) < FEWEST_ACTS:
        failures.append(f"too_few_acts: {len(records)}")
    if len(without_title) > MOST_WITHOUT_TITLE * len(records):
        failures.append(f"too_many_acts_without_a_title: {len(without_title)}")
    for name, count in (("changes", sum(bool(r["changes"]) for r in records)), ("decisions", sum(bool(r["decisions"]) for r in records))):
        if records and not count:
            failures.append(f"no_act_has_{name}")  # a name in the source's data has changed
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    manifest = {
        "connector": "eurlex", "connector_version": __version__, "retrieved_at": retrieved_at, "attribution": ATTRIBUTION, "licence": LICENCE, "licence_url": LICENCE_URL, "licence_verified": True,
        "requests": fetcher.requests, "since": since, "records": len(records), "by_kind": dict(sorted(Counter(r["kind"] for r in records).items())),
        "by_parliament_and_council": sum(r["by_parliament_and_council"] for r in records), "with_changes": sum(bool(r["changes"]) for r in records),
        "named_by_a_decision": sum(bool(r["decisions"]) for r in records), "without_an_english_title": without_title,
        "outputs": {RECORDS_FILE: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}}, "failures": failures, "ok": not failures,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / RECORDS_FILE).write_bytes(body)
    (out / MANIFEST_FILE).write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="eurlex", description=(__doc__ or "").split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    com = commands.add_parser("new-acts", help="the EU acts of the last three years that are marked as relevant for the EEA")
    com.add_argument("--out", type=Path, required=True)
    com.add_argument("--since", help="the first day of adoption, instead of three years back")
    args = parser.parse_args(argv)
    try:
        manifest = run_new_acts(args.out, since=args.since)
    except (SourceError, OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
