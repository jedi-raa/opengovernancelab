"""Command line entry.

    python -m kartverket boundaries --out data/derived/kartverket

Asks Kartverket's open interface for the list of kommuner and the area of each (358 requests, about a minute), and writes
``kommunegrenser.json`` and ``kommunegrenser.manifest.json``.

Where OGL_KEPT_DIR names a folder, what was read is kept there for a week. The list of kommuner is asked for every time (one
request), and the areas are read again when a kommune has come or gone, when this package has changed, and after the week.
When Kartverket then cannot be read, what is kept is used also after the week, as long as it is whole, made by the same code and of the same
kommuner; when the list itself cannot be read, it must be from the same calendar year, since kommuner change on 1 January. The log says which day it is from.

Exit codes: 0 all hard checks pass; 1 a hard check failed (files are still written, with ``ok: false``);
2 a source could not be read (nothing is written).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from . import __version__, boundaries

AT_ONCE = 4
WAITS = (2, 10, 30)  # seconds before each new try: a network that is away for a few seconds must not cost the whole map
KEPT_DAYS = 7
LICENCE = {
    "claimed": "CC-BY-4.0",
    "evidence": "Kartverket's own metadata for the dataset Administrative enheter kommuner in Geonorge says 'Åpne data' and "
                "'Creative Commons BY 4.0 (CC BY 4.0)' with a link to the licence (read on 2026-12-22).",
    "attribution": "© Kartverket, Administrative enheter kommuner",
    "verified": True,
}


class SourceError(RuntimeError):
    pass


def http_json(address: str, timeout: float = 60.0) -> Any:
    request = urllib.request.Request(address, headers={"User-Agent": f"opengovernancelab-kartverket/{__version__}", "Accept": "application/json"})
    for wait in (*WAITS, None):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read())
        except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as error:
            if wait is None:
                raise SourceError(f"{address} could not be read: {type(error).__name__}: {error}") from error
            time.sleep(wait)


def _rules() -> str:
    """A checksum of the code that makes the file, so that a change in it reads the areas again."""
    return hashlib.sha256(b"".join(path.read_bytes() for path in sorted(Path(__file__).parent.glob("*.py")))).hexdigest()


def _held(kept: Path | None) -> dict | None:
    """What an earlier run read, by the same code; None when there is none, or it is damaged."""
    try:
        held = json.loads(kept.read_text("utf-8")) if kept else {}
        datetime.fromisoformat(held["manifest"]["retrieved_at"])
        whole = hashlib.sha256(held["body"].encode()).hexdigest() == held["manifest"]["outputs"]["kommunegrenser.json"]["sha256"]
        return held if whole and held["rules"] == _rules() and isinstance(held["codes"], list) else None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _areas(get: Callable[[str], Any], codes: list[str]) -> list[Any]:
    pool = ThreadPoolExecutor(AT_ONCE)
    try:
        return list(pool.map(lambda code: get(f"{boundaries.API}/{code}/omrade?utkoordsys={boundaries.CRS}"), codes))
    finally:
        pool.shutdown(cancel_futures=True)  # after an area that could not be read, the rest are not asked for


def _write(out: Path, body: bytes, manifest: dict) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    (out / "kommunegrenser.json").write_bytes(body)
    (out / "kommunegrenser.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    return manifest


def run(out: Path, get: Callable[[str], Any] = http_json, retrieved_at: str | None = None, kept: Path | None = None) -> dict:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    held, now, codes = _held(kept), datetime.fromisoformat(retrieved_at), None
    read_on = held["manifest"]["retrieved_at"] if held else ""
    try:
        codes = sorted(k["kommunenummer"] for k in get(boundaries.API))
        if held and held["codes"] == codes and timedelta(0) <= now - datetime.fromisoformat(read_on) < timedelta(days=KEPT_DAYS):
            print(f"[kartverket] the areas read {read_on[:10]} are used", file=sys.stderr)
            return _write(out, held["body"].encode(), held["manifest"])
        areas = _areas(get, codes)
    except SourceError as error:
        if not held or (read_on[:4] != retrieved_at[:4] if codes is None else held["codes"] != codes):
            raise
        print(f"[kartverket] not every area could be read, so the areas read {read_on[:10]} are used: {error}", file=sys.stderr)
        return _write(out, held["body"].encode(), held["manifest"])
    try:
        found = {code: boundaries.outline(area) for code, area in zip(codes, areas)}
    except (KeyError, TypeError, IndexError, ValueError) as error:
        raise SourceError(f"an area could not be read: {type(error).__name__}: {error}") from error
    failures = []
    if not codes:
        failures.append("no_kommuner")
    if any(area.get("kommunenummer") != code for code, area in zip(codes, areas)):
        failures.append("an_area_answered_for_another_kommune")
    if without := sorted(code for code, rings in found.items() if not rings):
        failures.append("kommuner_without_an_area: " + ", ".join(without))
    # No time of fetching in the file: the same boundaries give the same file.
    body = json.dumps({"source": boundaries.DATASET, "read_from": boundaries.API, "licence": LICENCE["claimed"], "licence_verified": LICENCE["verified"],
                       "attribution": LICENCE["attribution"], "changed_by_this_project": f"simplified: a line can be off by {boundaries.TOLERANCE_METRES:.0f} metres",
                       "unit": "ten-thousandths of a degree, longitude then latitude (EPSG:4258)", "kommuner": found}, ensure_ascii=False, separators=(",", ":")).encode()
    manifest = {"connector": "kartverket", "connector_version": __version__, "retrieved_at": retrieved_at, "source": boundaries.API, "dataset": boundaries.DATASET,
                "kommuner": len(found), "rings": sum(map(len, found.values())), "points": sum(len(r) // 2 for rings in found.values() for r in rings),
                "tolerance_metres": boundaries.TOLERANCE_METRES, "licence": LICENCE,
                "outputs": {"kommunegrenser.json": {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}}, "failures": failures, "ok": not failures}
    if kept and not failures:
        try:
            kept.parent.mkdir(parents=True, exist_ok=True)
            kept.write_text(json.dumps({"rules": _rules(), "codes": codes, "body": body.decode(), "manifest": manifest}, ensure_ascii=False), "utf-8")
        except OSError as error:  # what was read is there; only the next build goes without
            print(f"[kartverket] the areas were read but not kept: {error}", file=sys.stderr)
    return _write(out, body, manifest)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kartverket", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("boundaries", help="the outline of every kommune, simplified")
    one.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        folder = os.environ.get("OGL_KEPT_DIR")
        manifest = run(args.out, kept=Path(folder) / "kartverket" / "kommunegrenser.json" if folder else None)
    except (SourceError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps({k: v for k, v in manifest.items() if k != "licence"}, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
