"""The digital solutions the state itself has: what its agencies have entered in Altinn's resource registry, and the common solutions Digdir lists.

Nothing is tied or written by AI here. The names, the words and the addresses are the agencies' own. The registry holds what access is given to through Altinn, so what an
agency only uses itself is not in it, and the page says so.
"""

from __future__ import annotations

import html
import re
import time
from collections.abc import Mapping
from typing import Any

from altinn_resources.resources import API, ENHET_API, level_of

from .web import Patience, SourceError, Web

BRREG = "https://data.brreg.no"
DIGDIR = "https://samarbeid.digdir.no"
COMMON = f"{DIGDIR}/felleslosninger/felleslosninger/1309"
KINDS = {"GenericAccessResource": 0, "MaskinportenSchema": 1}  # a solution on the net, and data from one system to another
IN_USE = ("Active", "Completed")
STATE = ("stat",)  # not the companies the state owns
# The same agency is written in more than one way in the registry. By its organisation number, the name it uses of itself.
CALLED = {"889640782": "Nav", "986252932": "Direktoratet for forvaltning og økonomistyring", "960885406": "Lånekassen"}
NOT_ONE = re.compile(r"\btest|\(utgått\)|ikke bruk", re.I)  # what the owner's own title says is not in use
CODE = re.compile(r"\S*:\S+")  # a name that is only the scope of a program
ON_BEHALF = re.compile(r"\s*-?\s*på vegne av\s*$", re.I)  # the same solution, for one who acts for another
CONTACT = re.compile(r"@|(?<!\d)(?:\d{2} ?){3}\d{2}(?!\d)|(?<!\d)\d{3} \d{2} \d{3}(?!\d)")


def _nb(value: Any) -> str:
    text = next((value[k] for k in ("nb", "nn", "en") if isinstance(value.get(k), str) and value[k].strip()), "") if isinstance(value, dict) else ""
    return re.sub(r"\s+", " ", text.replace("\u00ad", "")).strip()


def _address(value: Any) -> str:
    at = str(value or "").strip()
    at = at if at.startswith("http") else f"https://{at}" if at else ""
    return at if re.match(r"https?://[\w-]+(\.[\w-]+)+(/|$)", at) and "schemas.altinn.no" not in at else ""


def _unit(web: Web, number: str) -> dict[str, Any] | None:
    """A number the register does not know (404) is an answer, and is not asked for again. The pause robots.txt asks for is kept by ``Web``, and is not taken from the time it may use."""
    try:
        return web.json(f"{ENHET_API}/{number}", patience=Patience(until=time.monotonic() + 60 + web.pauses.get("data.brreg.no", 0), timeout=20, waits=(2.0, 5.0, 10.0)))
    except SourceError:
        return None


def owners(web: Web, numbers: set[str]) -> dict[str, str | None]:
    """The owners that are the state's, by their number, and the ministry above each as Enhetsregisteret writes it (None when it does not say)."""
    web.robots(BRREG, "/enhetsregisteret/api/enheter/")
    out: dict[str, str | None] = {}
    known: dict[str, dict[str, Any] | None] = {}  # the same ministry stands above many agencies

    def unit_of(number: str) -> dict[str, Any] | None:
        if number not in known:
            known[number] = _unit(web, number)
        return known[number]

    for number in sorted(numbers):
        chain = [unit] if (unit := unit_of(number)) else []
        while chain and chain[-1].get("overordnetEnhet") and len(chain) < 5:
            above = unit_of(chain[-1]["overordnetEnhet"])
            if above is None:
                break
            chain.append(above)
        if chain and level_of(chain[0], chain[1:])["level"] in STATE:
            out[number] = next((re.sub(r"\s*\(.*", "", u["navn"]).capitalize() for u in chain if "DEPARTEMENTET" in u["navn"].upper()), None)
    return out


def state(items: list[Mapping[str, Any]], ministry_of: Mapping[str, str | None]) -> list[list[Any]]:
    """[name, agency, kind, what it is, address, last changed, ministry] for what is in use, each once."""
    out: dict[tuple[str, str, int], list[Any]] = {}
    for item in items:
        owner = item.get("hasCompetentAuthority") or {}
        number, kind = str(owner.get("organization") or "").strip(), KINDS.get(item.get("resourceType") or "")
        title, address = _nb(item.get("title")), _address(item.get("homepage"))
        if kind is None or number not in ministry_of or item.get("status") not in IN_USE or not item.get("visible") or NOT_ONE.search(title) or ".test." in address or "//test." in address:
            continue
        agency = CALLED.get(number) or _nb(owner.get("name"))
        title = ON_BEHALF.sub("", title).strip(" -–")
        title = re.sub(rf"\s*[-–]\s*{re.escape(agency)}\s*$", "", title, flags=re.I)
        if not title or not agency or CODE.fullmatch(title):
            continue
        words = _nb(item.get("description"))
        if words.strip(" .") in (title, "Beskrivelse") or CODE.fullmatch(words) or CONTACT.search(words):  # it says no more, or whom to call
            words = ""
        row = [title[0].upper() + title[1:], agency, kind, words, address, str(item.get("updatedAt") or "")[:10], ministry_of[number]]
        key = (agency, title.lower(), kind)
        if key not in out or len(words) > len(out[key][3]):
            out[key] = row
    return sorted(out.values(), key=lambda r: (r[2], r[1], r[0]))


_CARD = re.compile(r'<h2 class="section__title1">(?P<group>.*?)</h2>|<a class="navigation-card__link[^>]*href="(?P<at>[^"]+)".*?'
                   r'<h3 class="navigation-card__title">(?P<name>.*?)</h3>\s*(?:<p class="navigation-card__desc">(?P<words>.*?)</p>)?', re.S)


def common(page: str) -> list[list[str]]:
    """[name, group, what it is, address] for each of the common solutions, as Digdir's page has them."""
    plain = lambda text: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()  # noqa: E731
    out, group = [], ""
    for m in _CARD.finditer(page):
        if m["group"] is not None:
            group = plain(m["group"])
        else:
            out.append([plain(m["name"]), group, plain(m["words"]), html.unescape(m["at"]) if m["at"].startswith("http") else DIGDIR + html.unescape(m["at"])])
    return out


def both(web: Web) -> dict[str, Any]:
    items = web.json(API)
    if not isinstance(items, list) or not items:
        raise SourceError("Altinn's resource registry did not answer with a list")
    numbers = {str((i.get("hasCompetentAuthority") or {}).get("organization") or "").strip() for i in items if i.get("resourceType") in KINDS and i.get("status") in IN_USE}
    ministries = owners(web, {n for n in numbers if re.fullmatch(r"\d{9}", n)})
    web.robots(DIGDIR, "/felleslosninger/felleslosninger/1309")
    rows, shared = state(items, ministries), common(web.text(COMMON))
    if len(rows) < 100 or len(shared) < 10:
        raise SourceError(f"only {len(rows)} solutions in the registry and {len(shared)} on Digdir's page: one of them is not what it was")
    digdir = next((row[6] for row in rows if row[1] == "Digitaliseringsdirektoratet"), None)
    return {"state": rows, "common": shared, "ministry": digdir, "src": [["Altinns ressursregister", API], ["Digdirs oversikt over fellesløsninger", COMMON]]}
