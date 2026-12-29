"""How the programs in this folder ask a site for a page: robots.txt first, and a site that refuses programs is left alone, also after a redirect."""
from __future__ import annotations

import functools
import gzip
import http.client
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from collections.abc import Callable
from typing import Any, TypeVar

AGENT = os.environ.get("OGL_AGENT", "opengovernancelab-linkcheck")   # the name scripts/source_passages.mjs uses
ALTERNATIVE = "Do not go around it. Use another source, and say so in the summary."
PAUSE = 2.0   # seconds before robots.txt is asked for again: what the site asks for is in the file we did not get
T = TypeVar("T")


class Refused(OSError):
    """The site does not want programs, or this project does not ask it."""


def _closed(host: str) -> str:
    if re.search(r"(^|\.)lovdata\.no$", host):
        return "no program asks for lovdata.no's pages"
    if re.search(r"(^|\.)regjeringen\.no$", host):
        return "regjeringen.no refuses programs on some networks, so it is asked on none. Use another publisher, and say in the summary what was not read"
    if re.search(r"elementscloud|onacos|360online|einnsyn", host):
        return "case papers in a meeting portal can name private persons, and these sites refuse programs"
    return ""


class _Redirects(urllib.request.HTTPRedirectHandler):
    """Each new address is judged like the first. robots.txt itself may move, but not to a site that is never asked."""

    def __init__(self, robots: bool) -> None:
        self.robots = robots

    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Any:
        why = refusal(newurl) if self.robots else _closed(urllib.parse.urlsplit(newurl).hostname or "")
        if why:
            raise Refused(f"it sends us on to {newurl}, and {why}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(address: str, timeout: int, robots: bool) -> Any:
    request = urllib.request.Request(address, headers={"User-Agent": AGENT, "Accept-Encoding": "gzip"})
    return urllib.request.build_opener(_Redirects(robots)).open(request, timeout=timeout)


def _body(answer: Any, most: int) -> bytes:
    body = answer.read(most)
    return gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body


@functools.lru_cache(maxsize=None)
def _rules(root: str) -> tuple[str, urllib.robotparser.RobotFileParser]:
    host, rules = urllib.parse.urlsplit(root).hostname or "", urllib.robotparser.RobotFileParser()

    def read() -> str:
        with _open(f"{root}/robots.txt", 30, False) as answer:
            return _body(answer, 2_000_000).decode("utf-8-sig", "replace")   # a byte order mark would hide the first line, and with it the rules for all

    try:
        said = once_more(read, lambda: time.sleep(PAUSE), f"{root}/robots.txt")
    except urllib.error.HTTPError as error:
        if error.code in (401, 403, 429) or error.code >= 500:
            return f"{host} refuses programs ({error.code}). {ALTERNATIVE}", rules
        said = ""
    except OSError as error:
        return f"{host} gave no answer ({error})", rules
    rules.parse([] if "<html" in said[:500].lower() else said.splitlines())
    return "", rules


def reset(error: BaseException) -> bool:
    """Whether the connection was reset, while connecting or while reading. A site that closes it without a word (``RemoteDisconnected``) has not reset it."""
    cause = getattr(error, "reason", error)   # urllib wraps what happens before the answer in a URLError
    return isinstance(cause, ConnectionResetError) and not isinstance(cause, http.client.RemoteDisconnected)


def once_more(ask: Callable[[], T], wait: Callable[[], None], url: str) -> T:
    """``ask``, and once more after ``wait`` when the site reset the connection (issue #1195). No other failure is asked again."""
    try:
        return ask()
    except OSError as error:
        if not reset(error):
            raise
        print(f"[asking] {url} reset the connection, asking once more: {error}")
    wait()
    return ask()


def quoted(url: str) -> str:
    return urllib.parse.quote(url, safe=":/?=&%#()+,;@")


def refusal(url: str) -> str:
    """Why this address is not to be read, or nothing."""
    parts = urllib.parse.urlsplit(url)
    if why := _closed(parts.hostname or ""):
        return why
    why, rules = _rules(f"{parts.scheme}://{parts.netloc}")
    if why:
        return why
    if not all(rules.can_fetch(agent, quoted(url)) for agent in (AGENT, "ClaudeBot")):
        return f"robots.txt at {parts.hostname} closes this address. {ALTERNATIVE}"
    return ""


def delay(url: str) -> float:
    """The seconds the site's robots.txt asks a program to wait between two questions, at most half a minute; 0 when it says nothing."""
    parts = urllib.parse.urlsplit(url)
    asked = "" if _closed(parts.hostname or "") else _rules(f"{parts.scheme}://{parts.netloc}")[1].crawl_delay(AGENT)
    return min(float(asked or 0), 30.0)


def get(url: str, timeout: int = 90) -> bytes:
    """The page, unpacked. Raises an OSError with the reason when it is not read."""
    if why := refusal(url):
        raise Refused(why)
    with _open(quoted(url), timeout, True) as answer:
        return _body(answer, 80_000_000)
