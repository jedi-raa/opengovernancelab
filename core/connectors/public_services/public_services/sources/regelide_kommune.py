"""Regel-IDE's list of the services kommuner give under law, and the kommuner's own forms for them (issue #866).

Regel-IDE publishes, from the same repository as its service catalogue (``regelide``), a list of the services and decisions a
kommune gives under law, each with the sections it rests on, and one file per kommune with the forms found on the kommune's own
site. The owner said on 26 December 2026 to use all we want from it.

What is read, and how:

* **One archive at one commit.** GitHub gives the repository at a full commit id as one file, so 358 files are one request. Only
  ``oversikt.json`` and ``kommuner/NNNN.json`` are read from it, in memory; nothing is unpacked and no code in it is run.
* **The licence is the one the list states**, NLOD 2.0. A run fails when it does not.
* **It is a machine's work.** AI made the list and AI checked samples of it; no lawyer has read it. The list's own measures of its
  samples are kept beside it, so that a page can quote them as Regel-IDE's.
* **Not read:** the local rules (Lovdata's own packs of Norsk Lovtidend avd. II give those with the legal basis stated), the notes
  on how the list was made, and the sources shared between kommuner.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import tarfile
import urllib.request
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qsl, unquote_plus, urlsplit, urlunsplit

from .. import __version__
from ..http import SourceError, read
from .regelide import COMMIT_RE, REPOSITORY

FOLDER = "nettside/data/kommunetjenester"
LIST = f"{FOLDER}/oversikt.json"
ARCHIVE = "https://codeload.github.com/FinnurO/regel-ide/tar.gz/{commit}"
PAGE = "https://finnuro.github.io/regel-ide/kommunetjenester/"  # the list as Regel-IDE shows it
LICENCE = "NLOD 2.0 (https://data.norge.no/nlod/no/2.0)"  # the words of the list
LARGEST = 20_000_000  # bytes of one file in the archive; the list is half a megabyte
FEWEST_SERVICES, FEWEST_KOMMUNER, FEWEST_FORMS = 150, 340, 8_000  # 177, 357 and 11,503 at commit 2f13f259
ADDED = re.compile(r"Lenke til et annet nettsted|åpnes i nytt vindu", re.IGNORECASE)  # what a site adds to a link's words
SCAN = re.compile(r"_\d{8}\.\d{4}_\d{3}\.\w+$")  # "<name of a person>_01022019.1234_001.pdf": a scanner's own name for a file
KOMMUNE_FILE = re.compile(re.escape(FOLDER) + r"/kommuner/(\d{4})\.json")
LEVELS = ("nasjonalt_lik", "lokalt_skjonn", "lokal_forskrift_mulig", "lokal_forskrift_pakrevd")
DUTY = {"plikt": "duty", "kompetanse": "power"}
MEASURED = (("legal_basis", ("mastere", "hjemmel")), ("local_level", ("mastere", "niva")), ("purpose_and_result", ("mastere", "formal_resultat")), ("form", ("skjema",)))

Opener = Callable[[urllib.request.Request, float], Any]


def fetch(commit: str, timeout: float = 120.0, opener: Opener | None = None, sleep: Callable[[float], None] | None = None) -> bytes:
    if not COMMIT_RE.fullmatch(commit):
        raise SourceError(f"{commit!r} is not a full commit id (40 hex digits); a branch name is not a pin")
    url = ARCHIVE.format(commit=commit)
    status, body = read(url, f"opengovernancelab-public-services/{__version__}", timeout=timeout, opener=opener, sleep=sleep)
    if status != 200:
        raise SourceError(f"cannot read {url}: HTTP {status}")
    return body


def files_in(archive: bytes) -> dict[str, bytes]:
    """The list and the kommuner's files, by their path in the repository. Every other member is passed over."""
    found: dict[str, bytes] = {}
    try:
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r|gz") as pack:
            for member in pack:
                path = member.name.partition("/")[2]  # GitHub puts everything in one folder named by the commit
                if member.isfile() and member.size <= LARGEST and (path == LIST or KOMMUNE_FILE.fullmatch(path)):
                    found[path] = pack.extractfile(member).read()  # type: ignore[union-attr]
    except (tarfile.TarError, OSError, EOFError) as error:
        raise SourceError(f"the archive cannot be read: {error}") from error
    if LIST not in found:
        raise SourceError(f"the archive has no {LIST}")
    return found


def _json(path: str, body: bytes) -> dict[str, Any]:
    try:
        data = json.loads(body.decode("utf-8-sig"))
    except ValueError as error:
        raise SourceError(f"cannot read {path} as JSON: {error}") from error
    if not isinstance(data, dict):
        raise SourceError(f"{path} is not what it was: an object was expected")
    return data


def service_id(key: str) -> str:
    return f"service:regelide-kommune:{key}"


def form_name(words: Any) -> str:
    """The link's words without what a site adds for screen readers: "… Lenke til et annet nettsted, åpnes i nytt vindu."."""
    text = words if isinstance(words, str) else ""
    text = re.sub(r"[\s,.]*(?:Lenke til et annet nettsted)?[\s,.]*(?:åpnes i nytt vindu)?[\s.]*$", "", text, flags=re.IGNORECASE) if ADDED.search(text) else text
    return text.strip() or "Skjema"


def decoded(text: str) -> str:
    """What stands in an address, also where one address is written inside another."""
    for _ in range(3):
        text = unquote_plus(text)
    return text


def names_a_person(url: str, words: str) -> bool:
    """Whether the address or the words hold an e-mail address, or the file is a scan the machine named by who made it and when."""
    text = decoded(url)
    return "@" in text or "@" in words or bool(SCAN.search(text))


def address_of(url: Any) -> Any:
    """The address the link leads to: out of Outlook's wrapper, which holds the e-mail address of who got the link, and without what a site's search adds about who searched."""
    try:
        for _ in range(3):
            parts = urlsplit(url if isinstance(url, str) else "")
            inner = dict(parse_qsl(parts.query)).get("url")
            if not (parts.hostname or "").endswith(".safelinks.protection.outlook.com") or not inner:
                break
            url = inner
        parts = urlsplit(url if isinstance(url, str) else "")
        kept = "&".join(p for p in parts.query.split("&") if not p.startswith(("_t_", "utm_")))
        return url if kept == parts.query else urlunsplit(parts._replace(query=kept))
    except ValueError:
        return url


def openable(url: Any) -> bool:
    """An address a reader can be sent to: http or https, with a host and no user name in it."""
    try:
        parts = urlsplit(url if isinstance(url, str) else "")
        return parts.scheme in ("http", "https") and bool(parts.hostname) and "@" not in parts.netloc and not re.search(r"\s", url)
    except ValueError:
        return False


def records(files: dict[str, bytes]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """The services, the forms, and what the list says of itself with what did not hold."""
    whole = _json(LIST, files[LIST])
    services = []
    for ordinal, s in enumerate(whole.get("mastere") or [], start=1):
        services.append({
            "id": service_id(s["id"]), "ordinal": ordinal, "under_law": True, "title": s["tittel"], "area": s.get("omrade"), "duty": DUTY.get(s.get("pliktart")),
            "purpose": s.get("formal"), "result": s.get("resultat"), "recipients": s.get("malgruppe") or [],
            "legal_basis_text": s.get("hjemmel"), "legal_bases": [{"label": h.get("etikett"), "eli": h["eli"]} for h in s.get("hjemler") or [] if h.get("eli")],
            "local_level": s.get("niva"), "local_regulation_basis": s.get("hjemmel_lokal_forskrift"), "local_discretion": s.get("lokalt_skjonn"),
            "basis_unsure": bool(s.get("hjemmel_usikker"))})
    for ordinal, s in enumerate(whole.get("tilleggstyper") or [], start=len(services) + 1):  # what kommuner have forms for without a law behind
        services.append({"id": service_id(s["id"]), "ordinal": ordinal, "under_law": False, "title": s["tittel"], "area": None, "duty": None, "purpose": None, "result": None,
                         "recipients": [], "legal_basis_text": None, "legal_bases": [], "local_level": None, "local_regulation_basis": None, "local_discretion": None, "basis_unsure": False})
    known, forms, unknown, not_openable, kommuner, of_a_person = {s["id"] for s in services}, [], [], [], [], []
    for path in sorted(p for p in files if p != LIST):
        code = KOMMUNE_FILE.fullmatch(path)[1]  # type: ignore[index]
        own = _json(path, files[path])
        kommuner.append(code)
        if own.get("kommunenummer") != code:
            raise SourceError(f"{path} says it is about kommune {own.get('kommunenummer')!r}")
        for key, found in (own.get("skjema") or {}).items():
            seen = set()
            for form in found:
                url, name = address_of(form.get("url")), form_name(form.get("navn"))
                if service_id(key) not in known:
                    unknown.append(f"{code}: {key}")
                elif not openable(url):
                    not_openable.append(f"{code}: {key}")
                elif names_a_person(url, name):
                    of_a_person.append(f"{code}: {key}")
                elif url not in seen:
                    seen.add(url)
                    forms.append({"service_id": service_id(key), "kommune_code": code, "ordinal": len(seen), "name": name, "url": url})
    measured = []
    for what, path in MEASURED:
        of: Any = whole.get("maling") or {}
        for step in path:
            of = of.get(step) or {}
        if of.get("n"):
            measured.append({"what": what, "right": of["riktige"], "drawn": of["n"], "measured_on": of.get("dato")})
    failures = [name for name, holds in (
        ("list_states_nlod", whole.get("lisens") == LICENCE), ("services_read", sum(s["under_law"] for s in services) >= FEWEST_SERVICES),
        ("kommuner_read", len(kommuner) >= FEWEST_KOMMUNER), ("forms_read", len(forms) >= FEWEST_FORMS), ("no_service_twice", len(known) == len(services)),
        ("every_form_has_a_known_service", not unknown), ("every_level_is_known", all(s["local_level"] in LEVELS for s in services if s["under_law"])),
        ("measures_are_there", len(measured) == len(MEASURED))) if not holds]
    dates = [m["measured_on"] for m in measured if m["measured_on"]]
    return services, forms, {
        "licence_stated": whole.get("lisens"), "as_of": max(dates, default=None), "services": sum(s["under_law"] for s in services), "services_without_a_law": sum(not s["under_law"] for s in services),
        "kommuner": len(kommuner), "kommuner_with_a_form": len({f["kommune_code"] for f in forms}), "forms": len(forms), "forms_with_no_openable_address": sorted(not_openable),
        "forms_left_out_for_naming_a_person": sorted(of_a_person),
        "forms_of_an_unknown_service": sorted(unknown), "measured": measured, "failures": failures}


def run(commit: str, out: Path, file: Path | None = None, retrieved_at: str | None = None, archive: bytes | None = None) -> dict[str, Any]:
    body = archive if archive is not None else file.read_bytes() if file else fetch(commit)
    files = files_in(body)
    services, forms, says = records(files)
    digest = hashlib.sha256()
    for path in sorted(files):  # of what was read, not of the archive: GitHub may pack the same files in another way
        digest.update(path.encode() + b"\0" + hashlib.sha256(files[path]).digest())
    out.mkdir(parents=True, exist_ok=True)
    outputs = {}
    for name, rows in (("regelide_kommune_services", services), ("regelide_kommune_forms", forms)):
        text = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows).encode("utf-8")
        (out / f"{name}.jsonl").write_bytes(text)
        outputs[f"{name}.jsonl"] = {"sha256": hashlib.sha256(text).hexdigest(), "bytes": len(text)}
    report = {"source": "regelide-kommune", "repository": REPOSITORY, "commit": commit, "folder": FOLDER, "source_page": PAGE, "files_sha256": digest.hexdigest(), "retrieved_at": retrieved_at,
              **says, "ok": not says["failures"], "outputs": outputs,
              "not_covered": "A kommune without a form here has none that Regel-IDE found on its site; that does not say it has none. The local rules, the notes on how the list was made and "
                             "the sources shared between kommuner are not read."}
    (out / "regelide_kommune.manifest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    return report
