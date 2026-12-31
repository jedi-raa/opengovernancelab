"""The definitions of the forms this project already has a service or a register entry for, one record per Altinn 3 app.

Which apps: those a kommune (or an interkommunalt selskap or a fylkeskommune) has registered in Felles datakatalog, and those a form
in Oppgaveregisteret is: by its web address, or because Altinn's resource registry has an app of the same body with the form's own
number (or its exact name) in the title. Nothing is guessed from words that are alike. Five or so open addresses are asked per app, at most
``WORKERS`` at a time. An app that does not answer is counted and left out; nothing is said about why.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__, definitions, resources

LOCAL_FORMS = ("KOMM", "FYLK", "IKS")
WORKERS = 16
MOST_SECONDS = 100   # then no more is asked, and what has come is written: the build ends the command after 120 and would have nothing
PATIENCE = 10   # seconds to wait for one answer
FEWEST_SHARE = 0.5   # below this share of the apps, the run did not read the source and says so
OUT = "altinn_forms.jsonl"
LICENCE = {"claimed": None, "verified": False, "evidence": "No licence is stated for the definitions. They are what public bodies have written and published themselves (contract, section 6).",
           "attribution": "Kilde: Altinn, skjemadefinisjoner publisert av organene som eier skjemaene."}
Fetch = Callable[[str], bytes | None]


def fetch(address: str, tries: int = 3, until: float | None = None) -> bytes | None:
    """What the address answers, or None when it answers that there is nothing there for us. Other faults are tried again, then raised.
    Past `until` (on the monotonic clock) nothing is asked."""
    request = urllib.request.Request(address, headers={"User-Agent": f"opengovernancelab-altinn-resources/{__version__}", "Accept": "application/json, text/plain"})
    fault: Exception = TimeoutError("the time for this run is up")
    for attempt in range(1, tries + 1):
        left = PATIENCE if until is None else min(PATIENCE, until - time.monotonic())
        if left <= 0:
            break
        try:
            with urllib.request.urlopen(request, timeout=left) as answer:
                return answer.read()
        except urllib.error.HTTPError as error:
            if error.code < 500 and error.code != 429:
                return None
            fault = error
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            fault = error
        if attempt < tries:
            time.sleep(attempt)
    raise fault


def _json(body: bytes | None) -> Any:
    try:
        found = json.loads(body.decode("utf-8-sig")) if body and body.strip() else None
        return json.loads(found) if isinstance(found, str) else found   # newer apps answer with the JSON as one JSON string
    except ValueError:
        return None


_NUMBER = r"([A-Za-zÆØÅæøå]{2,5}(?:-[A-Za-z])?)[ -]*0*([0-9]{2,5})"


def _numbers(text: str | None) -> set[tuple[str, int]]:
    """The form numbers a text holds: ``RA-0801``, ``KRT-1064``. ``KRT-1100b`` is another form than ``KRT-1100``, and is not read as it."""
    return {(letters.lower().replace("-", ""), int(digits)) for letters, digits in re.findall(rf"(?<![A-Za-zÆØÅæøå0-9-]){_NUMBER}(?![0-9A-Za-zÆØÅæøå])", text or "")}


def _words(text: str | None) -> str:
    return " ".join(re.findall(r"[a-zæøå0-9]+", (text or "").lower()))


def ties(register: Iterable[Mapping[str, Any]], registry: Iterable[Mapping[str, Any]]) -> dict[str, tuple[str, str]]:
    """Form id -> (app, how): the app of the same body with the form's own number, or its exact name, in the title. The newest edition when
    there are several. A number the register gives to more than one form (a general form for attachments) says nothing about which, and ties none."""
    apps: dict[str, list[tuple[str, list[str]]]] = {}
    for r in registry:
        app = definitions.app_of_service("service:altinn:" + str(r.get("identifier")))
        titles = [t for t in (r.get("title") or {}).values() if t]
        if app and r.get("resourceType") == "AltinnApp" and not any(re.search(r"\btest|ikke i bruk", t, re.I) for t in titles):
            apps.setdefault(str((r.get("hasCompetentAuthority") or {}).get("organization")), []).append((app, titles))
    register = list(register)
    own = {f["id"]: found.pop() if len(found := _numbers(f.get("form_number"))) == 1 else None for f in register}
    shared = Counter(own.values())
    out: dict[str, tuple[str, str]] = {}
    for f in register:
        mine = sorted(apps.get(str((f.get("owner") or {}).get("id")), []))
        by_number = [app for app, titles in mine if own[f["id"]] and shared[own[f["id"]]] == 1 and any(own[f["id"]] in _numbers(t) for t in titles)]
        by_name = [app for app, titles in mine if _words(f.get("title")) and _words(f.get("title")) in map(_words, titles)]
        if by_number or by_name:
            out[f["id"]] = (by_number[-1], "number") if by_number else (by_name[-1], "name")
    return out


def wanted(services: Iterable[Mapping[str, Any]], register: Iterable[Mapping[str, Any]], registry: Iterable[Mapping[str, Any]] = ()) -> dict[str, dict[str, Any]]:
    """Each app with the services of the catalogue and the forms of the register that are it, and what each form is tied by."""
    apps: dict[str, dict[str, Any]] = {}
    new = lambda: {"services": [], "forms": [], "forms_tied_by": {}}  # noqa: E731
    register = list(register)
    tied = ties(register, registry)
    for record in services:
        app, form = definitions.app_of_service(record["id"]), (record.get("competent_authority") or [{}])[0].get("organisation_form")
        if app and form in LOCAL_FORMS:
            apps.setdefault(app, new())["services"].append(record["id"])
    for record in register:
        app = definitions.app_of_address((record.get("web_addresses") or [None])[0])
        app, how = (app, "address") if app else tied.get(record["id"], (None, None))
        if app:
            entry = apps.setdefault(app, new())
            entry["forms"].append(record["id"])
            entry["forms_tied_by"][record["id"]] = how
    return dict(sorted(apps.items()))


def read_app(app: str, get: Fetch) -> dict[str, Any] | None:
    """One app's preview, or None when it does not give its definition or has no fields."""
    base = definitions.address_of(app)
    metadata = _json(get(base + "api/v1/applicationmetadata"))
    if not isinstance(metadata, dict):
        return None
    listed = _json(get(base + "api/layoutsets"))
    names = [s["id"] for s in (listed if isinstance(listed, dict) else {}).get("sets") or [] if isinstance(s, dict) and s.get("id")] or [""]
    sets = {}
    for name in names:
        end = f"/{name}" if name else ""
        layouts = _json(get(base + "api/layouts" + end))
        if isinstance(layouts, dict):
            sets[name] = (layouts, _json(get(base + "api/layoutsettings" + end)))
    texts = _json(get(base + "api/v1/texts/nb"))
    first = definitions.preview(sets, texts, {})
    if not first:
        return None
    chosen = {first[0]: sets[first[0]]}
    lists = {name: _json(get(f"{base}api/options/{urllib.parse.quote(name)}")) for name in definitions.option_ids(chosen)}
    name, pages = definitions.preview(chosen, texts, lists) or first
    title = metadata.get("title") or {}
    return {"id": "altinn-app:" + app.replace("/", ":"), "app": app, "title": definitions.plain(title.get("nb") or title.get("nn") or app), "web_address": base,
            "definition_address": base + "api/layouts" + (f"/{name}" if name else ""), "pages": pages, "fields": sum(definitions.count_fields(p["fields"]) for p in pages)}


def run(services: Path, register: Path | None, out: Path, get: Fetch | None = None, retrieved_at: str | None = None, most_seconds: float = MOST_SECONDS) -> dict[str, Any]:
    until = time.monotonic() + most_seconds
    get = get or (lambda address: fetch(address, until=until))
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines = lambda path: [json.loads(line) for line in path.read_text("utf-8").split("\n") if line.strip()] if path else []  # noqa: E731
    listed = None
    if register:
        try:
            listed = _json(get(resources.API))
        except (OSError, TimeoutError):   # the forms with an app as their address are read all the same
            pass
    registry = [r for r in listed if isinstance(r, dict)] if isinstance(listed, list) else []
    apps, lost = wanted(lines(services), lines(register), registry), []

    def one(app: str) -> dict[str, Any] | None:
        try:
            if time.monotonic() >= until:
                raise TimeoutError
            return read_app(app, get)
        except Exception:  # noqa: BLE001  one app that does not answer, or whose definition is malformed, does not cost the others theirs
            lost.append(app)
            return None

    with ThreadPoolExecutor(WORKERS) as pool:
        records = [{**found, **apps[app], "retrieved_at": retrieved_at} for app, found in zip(apps, pool.map(one, apps)) if found]
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    failures = ["no_apps_to_ask"] if not apps else ["too_few_definitions"] if len(records) < FEWEST_SHARE * len(apps) else []
    manifest = {"connector": "altinn_resources forms", "connector_version": __version__, "retrieved_at": retrieved_at, "registry_read": bool(registry), "apps_asked": len(apps), "register_forms_tied_by": dict(sorted(Counter(how for a in apps.values() for how in a["forms_tied_by"].values()).items())), "definitions": len(records),
                "without_a_definition": sorted(set(apps) - {r["app"] for r in records} - set(lost)), "not_answering": sorted(lost), "time_ran_out": time.monotonic() >= until, "fields": sum(r["fields"] for r in records),
                "licence": LICENCE, "outputs": {OUT: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}}, "failures": failures, "ok": not failures}
    out.mkdir(parents=True, exist_ok=True)
    (out / OUT).write_bytes(body)
    (out / "altinn_forms.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    return manifest
