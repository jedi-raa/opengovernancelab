"""Addresses, dates and code lists of data.stortinget.no."""

from __future__ import annotations

import json
import re
import sys
import time
import urllib.parse
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Any

from public_services import http
from public_services.http import RedirectRefused, same_site_opener

from . import __version__

BASE = "https://data.stortinget.no/eksport"
TERMS_URL = "https://data.stortinget.no/om-datatjenesten/bruksvilkar/"
OPEN = same_site_opener()  # a redirect to another host is not read as Stortinget's answer (issue #524)
CALLS_PER_MINUTE = 100  # the limit the terms state

# The JSON answer gives these as numbers. The names are the ones the XML answer gives for the same cases
# (compared for session 2026-2027 on 2026-12-19).
CASE_TYPES = {1: "budsjett", 2: "alminneligsak", 3: "lovsak"}
# 6 is from session 2013-2014, where the XML answer has one case "bortfalt" and the JSON answer one case with 6
# (compared on 2026-12-19; issue #102).
CASE_STATUSES = {1: "behandlet", 2: "til_behandling", 3: "mottatt", 5: "trukket", 6: "bortfalt"}
DOCUMENT_GROUPS = {0: "ikke_spesifisert", 1: "proposisjon", 2: "melding", 3: "redegjorelse", 4: "representantforslag",
                   5: "grunnlovsforslag", 6: "dokumentserien", 7: "innstillingssaker", 8: "innberetning"}

_SESSION_RE = re.compile(r"^(\d{4})-(\d{4})$")
_DATE_RE = re.compile(r"^/Date\((-?\d+)([+-])(\d{2})(\d{2})\)/$")

Get = Callable[[str], bytes]


class SourceError(RuntimeError):
    pass


def check_session(session: str) -> str:
    match = _SESSION_RE.match(session)
    if not match or int(match.group(2)) != int(match.group(1)) + 1:
        raise ValueError(f"a session is written like 2026-2027, got {session!r}")
    return session


def url(name: str, **parameters: str) -> str:
    """``saker`` and ``stortingsvedtak`` take ``sesjonid``. JSON is asked for explicitly."""
    return f"{BASE}/{name}?{urllib.parse.urlencode({**parameters, 'format': 'json'})}"


WAITS = (5.0, 20.0, 60.0, 120.0)   # seconds before each new try when the service is in trouble: five tries over some minutes (issue #832)
WRONG_ADDRESS_WAITS = (2.0, 4.0)     # before asking again after an answer in the 400s, which seldom gets better. A refusal (401, 403) is not asked again


class Patience:
    """How long one run waits on failing calls in all. A run asks up to several hundred times: with every call failing, minutes for each would be a day."""

    def __init__(self, seconds: float):
        self.left = seconds

    def spend(self, seconds: float) -> bool:
        """Whether there is so much left. What a failing call took is taken off too, so a service that never answers does not hold the run either."""
        self.left -= seconds
        return self.left >= 0


PATIENCE = Patience(600.0)


def http_get(address: str, waits: tuple[float, ...] = WAITS, timeout: float = 120.0, patience: Patience | None = None,
             sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic) -> bytes:
    """The answer. A call that fails is tried again, with a longer wait each time, and gives up with SourceError: it never answers with less."""
    held, since = patience or PATIENCE, clock()

    def wait(seconds: float) -> None:
        nonlocal since
        if not held.spend(clock() - since + seconds):
            raise SourceError(f"gave up on {address}: this run has waited long enough on calls that fail")
        print(f"no answer from data.stortinget.no; trying again in {seconds:.0f} s", file=sys.stderr, flush=True)
        sleep(seconds)
        since = clock()
    try:
        for again in (*WRONG_ADDRESS_WAITS, None):
            status, body = http.read(address, f"opengovernancelab-stortinget/{__version__}", timeout=timeout, waits=waits, opener=OPEN, sleep=wait)
            if status == 200:
                return body
            if status in (401, 403) or again is None:
                break
            wait(again)
    except (http.NoAnswer, RedirectRefused) as error:
        raise SourceError(f"gave up: {error}") from error
    raise SourceError(f"gave up on {address}: HTTP {status}")


def read(body: bytes, list_key: str) -> list[dict[str, Any]]:
    """The list in one answer. The service starts its JSON with a byte order mark."""
    try:
        payload = json.loads(body.decode("utf-8-sig"))
        rows = payload[list_key]
    except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError) as error:
        raise SourceError(f"the answer has no readable {list_key}: {type(error).__name__}: {error}") from error
    if not isinstance(rows, list):
        raise SourceError(f"{list_key} is not a list")
    return rows


def parse_date(value: str | None) -> str | None:
    """``/Date(1791237600000+0200)/`` as an ISO time with the offset the source gives."""
    if not value:
        return None
    match = _DATE_RE.match(value)
    if not match:
        raise ValueError(f"not a date from Stortinget: {value!r}")
    offset = timedelta(hours=int(match.group(3)), minutes=int(match.group(4)))
    zone = timezone(offset if match.group(2) == "+" else -offset)
    return (datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(milliseconds=int(match.group(1)))).astimezone(zone).isoformat()
