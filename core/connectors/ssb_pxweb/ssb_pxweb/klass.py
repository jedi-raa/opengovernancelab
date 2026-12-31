"""Kommune codes from SSB Klass (classification 131) for one date."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Callable, Mapping, Sequence

from public_services.http import SourceError, get_json

BASE = "https://data.ssb.no/api/klass/v1"
KOMMUNE = 131
UNKNOWN = "9999"  # "Uoppgitt": a code in the classification, not a kommune

Get = Callable[[str], Any]


def codes_at_url(on: str, klass: int = KOMMUNE) -> str:
    return f"{BASE}/classifications/{klass}/codesAt.json?date={on}"


def codes_range_url(on: str, klass: int = KOMMUNE) -> str:
    day_after = (date.fromisoformat(on) + timedelta(days=1)).isoformat()
    return f"{BASE}/classifications/{klass}/codes.json?from=1838-01-01&to={day_after}"


def changes_url(since: str, on: str, klass: int = KOMMUNE) -> str:
    day_after = (date.fromisoformat(on) + timedelta(days=1)).isoformat()
    return f"{BASE}/classifications/{klass}/changes.json?from={since}&to={day_after}"


NEW_NUMBER, SPLIT, MERGER = "new_number", "split", "merger"


def earlier_numbers(on: str, since: str, get: Get = get_json) -> dict[str, list[dict[str, str]]]:
    """The numbers a kommune had before the one it has on ``on``, for those that got theirs after ``since``: newest change first.

    ``how`` says whether the old number was the same kommune. ``new_number``: Klass has one old number for the new one and one new for the
    old, and the old one ended that day. ``split``: the old number was shared out on several, or lived on. ``merger``: several became one.
    Only across a ``new_number`` are the figures before and after about the same kommune, so nothing is followed past the other two.
    A number that was there already and only got some land from another is not a new number, and is not here.
    """
    answer = get(changes_url(since, on))
    if not isinstance(answer, dict) or "codeChanges" not in answer:
        raise SourceError(f"Klass {KOMMUNE}: the answer has no list of changes")
    periods: dict[str, list[tuple[str, str]]] = {}
    for row in get(codes_range_url(on)).get("codes", []):
        periods.setdefault(row["code"], []).append((row.get("validFromInRequestedRange") or "", row.get("validToInRequestedRange") or "9999"))

    def valid(code: str, day: str) -> bool:
        return any(start <= day < end for start, end in periods.get(code, ()))

    moved = [c for c in answer["codeChanges"] if c["oldCode"] != c["newCode"]]
    into: dict[tuple[str, str], list[dict[str, str]]] = {}
    out_of: dict[tuple[str, str], int] = {}
    for c in moved:
        day = c["changeOccurred"]
        out_of[(c["oldCode"], day)] = out_of.get((c["oldCode"], day), 0) + 1
        if not valid(c["newCode"], (date.fromisoformat(day) - timedelta(days=1)).isoformat()):
            into.setdefault((c["newCode"], day), []).append(c)
    found: dict[str, list[dict[str, str]]] = {}
    for current in sorted({code for code, _ in into}):
        code, before = current, "9999"
        while days := [day for new, day in into if new == code and day < before]:
            before = max(days)
            rows = into[(code, before)]
            how = MERGER if len(rows) > 1 else SPLIT if out_of[(rows[0]["oldCode"], before)] > 1 or valid(rows[0]["oldCode"], before) else NEW_NUMBER
            found.setdefault(current, []).extend({"code": r["oldCode"], "name": r["oldName"], "changed_on": before, "how": how} for r in sorted(rows, key=lambda r: r["oldCode"]))
            if how != NEW_NUMBER:
                break
            code = rows[0]["oldCode"]
    return found


def number_in(code: str, earlier: Sequence[Mapping[str, str]], year: str) -> str | None:
    """The number the same kommune had at the end of ``year``; None when it was then part of another, or several."""
    for change in earlier:   # newest first
        if year >= change["changed_on"][:4]:
            break
        if change["how"] != NEW_NUMBER:
            return None
        code = change["code"]
    return code


def kommuner_at(on: str, get: Get = get_json) -> list[dict[str, str]]:
    """Kommuner valid on ``on`` (YYYY-MM-DD): code, name and the date this code-and-name pair became valid.

    Klass starts a new validity period when a kommune changes name, so
    ``valid_from`` is the start of the current name, not of the code.
    """
    current = {c["code"]: c["name"] for c in get(codes_at_url(on)).get("codes", []) if c["code"] != UNKNOWN}
    started: dict[str, str] = {}
    for row in get(codes_range_url(on)).get("codes", []):
        start, end = row.get("validFromInRequestedRange"), row.get("validToInRequestedRange")
        if row["code"] in current and start and start <= on and (not end or on < end):
            started[row["code"]] = start
    missing = sorted(set(current) - set(started))
    if missing:
        raise SourceError(f"Klass {KOMMUNE}: no validity period on {on} for {', '.join(missing[:5])}")
    return [{"code": code, "name": current[code], "valid_from": started[code]} for code in sorted(current)]
