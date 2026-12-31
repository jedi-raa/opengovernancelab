#!/usr/bin/env python3
"""The portal is made in two parts: the data, and the pages made from it. This keeps the data between builds (ADR 0004, issue #903).

    python scripts/portal_data.py key
    python scripts/portal_data.py page-side
    python scripts/portal_data.py keep --out FOLDER --database FILE --laws FILE --forskrifter FILE --made-at TIME [--borders FILE] [--earlier-law FILE]
    python scripts/portal_data.py take --out FOLDER --hours N [--no-newer-law] [--address URL]
    python scripts/portal_data.py there --hours N [--no-newer-law] [--address URL]

The data part is long: it reads the sources and the whole law and ends in one database file. The page part is short: it writes
the files a reader opens. The workflow ``portal-data`` makes the data on GitHub and keeps it on a release; ``scripts/netlify_build.sh`` takes
it and makes only the pages. When there is none that fits, the script makes the data itself, as it did before.

**key** is a checksum of every file the data can be made from. Data fits a commit when the keys are equal, and only then: a change to a
step, a draft or a connector gives another key. All files count but those ``page_side`` names, so a new file counts until somebody says that it does not.

**page-side** lists those files, with a zero byte after each. The workflow deletes them before it makes the data, so a step that began to
read one of them would fail there and not go unseen.

**keep** writes ``portal-data-<key>.tar.gz`` and ``portal-data-<key>.json`` (when it was made, the size and the checksum) in FOLDER.

**take** fetches both, checks them and unpacks them in FOLDER. Exit code 0: the data is there, and ``build`` in FOLDER holds its build id.
Exit code 1: there is none that fits, it is older than ``--hours``, Lovdata has published newer law since (``--no-newer-law``), or it is not whole.
FOLDER then holds nothing, and the reason is one line on standard output.

**there** asks the same and fetches nothing: the workflow does not make again what is kept already.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, BinaryIO

ROOT = Path(__file__).resolve().parents[1]
ADDRESS = "https://github.com/yazzamanz/opengovernancelab/releases/download/portal-data"
LOVDATA_LIST = "https://api.lovdata.no/v1/publicData/list"
PACKS = ("gjeldende-lover.tar.bz2", "gjeldende-sentrale-forskrifter.tar.bz2")
DATABASE, LAWS, FORSKRIFTER = "portal.sqlite", *PACKS
BORDERS, EARLIER_LAW = "kommunegrenser.json", "earlier_law_versions.json"
NEEDED, OPTIONAL = (DATABASE, LAWS, FORSKRIFTER), (BORDERS, EARLIER_LAW)
MOST_BYTES = 4 * 1024**3  # for one unpacked file; the database is under 1 GB

PAGE_FOLDERS = ("site/", "docs/", "tests/", "netlify/", ".github/", "Examples/")
PAGE_FILES = {
    "netlify.toml", "package.json", "package-lock.json", "AGENTS.md", "CLAUDE.md", "CODE_OF_CONDUCT.md", "CONTRIBUTING.md", "SECURITY.md",
    # scripts that run after the data is made, or in no build at all
    "scripts/accessibility_check.mjs", "scripts/audit_reports.py", "scripts/check_against_live.py", "scripts/check_export.py", "scripts/docs_lint.py",
    "scripts/learning_check.py", "scripts/nightly_build.py", "scripts/on_the_way.py", "scripts/owner_queue.py", "scripts/page_look.mjs",
    "scripts/persona_tasks.mjs", "scripts/source_links.mjs", "scripts/source_passages.mjs", "scripts/test_docs_lint.py", "scripts/test_packs.sh", "scripts/test_parts.py",
    "scripts/triage_reports.py", "scripts/workbench_tasks.mjs",
}

Open = Callable[..., BinaryIO]


def page_side(path: str) -> bool:
    """Whether the data can be made without this file. A file nobody has named here counts as a part of the data."""
    return path.startswith(PAGE_FOLDERS) or path in PAGE_FILES or "/tests/" in path


def files(root: Path = ROOT) -> list[str]:
    """Every file git follows or would follow, so that a changed or new file on a desk counts too."""
    listed = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=root, check=True, capture_output=True).stdout
    return sorted({name for name in listed.decode("utf-8").split("\0") if name})


def key(root: Path = ROOT) -> str:
    digest = hashlib.sha256()
    for name in files(root):
        if not page_side(name) and (root / name).is_file():
            digest.update(name.encode("utf-8") + b"\0" + hashlib.sha256((root / name).read_bytes()).digest())
    return digest.hexdigest()[:16]


def _sha256(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def _when(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def keep(out: Path, parts: dict[str, Path], build: str, made_at: str, root: Path = ROOT) -> dict[str, Any]:
    _when(made_at)
    out.mkdir(parents=True, exist_ok=True)
    name = f"portal-data-{key(root)}"
    packed = out / f"{name}.tar.gz"
    with tarfile.open(packed, "w:gz", compresslevel=5) as tar:
        for part, path in parts.items():
            tar.add(path, arcname=part)
    said = {"key": name.removeprefix("portal-data-"), "build": build, "made_at": made_at, "bytes": packed.stat().st_size, "sha256": _sha256(packed)}
    (out / f"{name}.json").write_text(json.dumps(said) + "\n", "utf-8")
    return said


class NoData(RuntimeError):
    """There is no data this build can take. The words say why."""


def _newer_law(made: datetime, opener: Open) -> str | None:
    """The pack Lovdata has published after the data was begun, if any. When Lovdata's list cannot be read, making the data anew would not do better."""
    try:
        with opener(LOVDATA_LIST, timeout=30) as answer:
            listed = json.load(answer)
        return next((f["filename"] for f in listed if f["filename"] in PACKS and _when(f["lastModified"]) > made), None)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"[data] Lovdata's list could not be read ({type(error).__name__}): not known whether there is newer law")
        return None


def take(out: Path | None, hours: float, no_newer_law: bool = False, address: str = ADDRESS, opener: Open = urllib.request.urlopen,
         now: datetime | None = None, root: Path = ROOT) -> dict[str, Any]:
    """Fetch the data into ``out``, or with no ``out`` only see that it is there and new enough. Raises NoData with the reason."""
    try:
        return _take(out, hours, no_newer_law, address, opener, now, root)
    except BaseException:
        if out is not None:
            shutil.rmtree(out, ignore_errors=True)
        raise


def _take(out: Path | None, hours: float, no_newer_law: bool, address: str, opener: Open, now: datetime | None, root: Path) -> dict[str, Any]:
    if out is not None:
        shutil.rmtree(out, ignore_errors=True)
    wanted = key(root)
    name = f"{address.rstrip('/')}/portal-data-{wanted}"
    try:
        with opener(f"{name}.json", timeout=30) as answer:
            said = json.load(answer)
        made = _when(said["made_at"])
        if said["key"] != wanted:
            raise NoData("what is kept says that it is for other code")
        age = (now or datetime.now(timezone.utc)) - made
        if age > timedelta(hours=hours):
            raise NoData(f"what is kept is {age.total_seconds() / 3600:.0f} hours old, and at most {hours:g} is allowed")
        if no_newer_law and (pack := _newer_law(made, opener)):
            raise NoData(f"Lovdata has published a newer {pack}")
        if out is None:
            return said
        out.mkdir(parents=True)
        packed = out / "packed"
        with opener(f"{name}.tar.gz", timeout=60) as answer, packed.open("wb") as handle:
            shutil.copyfileobj(answer, handle, 1 << 20)
        if packed.stat().st_size != said["bytes"] or _sha256(packed) != said["sha256"]:
            raise NoData("what was fetched is not whole")
        with tarfile.open(packed) as tar:
            for member in tar:
                if member.name not in NEEDED + OPTIONAL or not member.isfile() or member.size > MOST_BYTES:
                    raise NoData(f"it holds something it should not: {member.name!r}")
                source = tar.extractfile(member)
                assert source is not None
                with (out / member.name).open("wb") as handle:
                    shutil.copyfileobj(source, handle, 1 << 20)
        packed.unlink()
        if missing := [part for part in NEEDED if not (out / part).is_file()]:
            raise NoData(f"it lacks {', '.join(missing)}")
        (out / "build").write_text(said["build"], "utf-8")
        (out / "made_at").write_text(said["made_at"], "utf-8")
        return said
    except urllib.error.HTTPError as error:
        raise NoData(f"none is kept for this code ({wanted})" if error.code == 404 else f"the release answered {error.code}") from error
    except (OSError, ValueError, KeyError, TypeError, EOFError, tarfile.TarError) as error:
        raise NoData(f"it could not be read ({type(error).__name__})") from error


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("key")
    commands.add_parser("page-side")
    keeper = commands.add_parser("keep")
    keeper.add_argument("--out", type=Path, required=True)
    keeper.add_argument("--database", type=Path, required=True, help="<build id>.sqlite, as python -m ogl_publish load wrote it")
    keeper.add_argument("--laws", type=Path, required=True)
    keeper.add_argument("--forskrifter", type=Path, required=True)
    keeper.add_argument("--made-at", required=True, help="when the first source was asked, in UTC")
    keeper.add_argument("--borders", type=Path)
    keeper.add_argument("--earlier-law", type=Path)
    taker = commands.add_parser("take")
    taker.add_argument("--out", type=Path, required=True, help="a folder of its own; what it held before is removed")
    for command in (taker, commands.add_parser("there")):
        command.add_argument("--hours", type=float, required=True)
        command.add_argument("--no-newer-law", action="store_true", help="take nothing when Lovdata has published a newer pack since")
        command.add_argument("--address", default=ADDRESS)
    args = parser.parse_args(argv)
    if args.command == "key":
        print(key())
    elif args.command == "page-side":
        sys.stdout.write("".join(f"{name}\0" for name in files() if page_side(name)))
    elif args.command == "keep":
        parts = {DATABASE: args.database, LAWS: args.laws, FORSKRIFTER: args.forskrifter}
        parts |= {name: path for name, path in ((BORDERS, args.borders), (EARLIER_LAW, args.earlier_law)) if path}
        said = keep(args.out, parts, args.database.stem, args.made_at)
        print(f"[data] kept {said['build']} for code {said['key']}: {said['bytes'] / 1e6:.0f} MB")
    else:
        try:
            said = take(args.out if args.command == "take" else None, args.hours, args.no_newer_law, args.address)
        except NoData as why:
            print(f"[data] none to take: {why}")
            return 1
        print(f"[data] {'taken' if args.command == 'take' else 'there'}: build {said['build']}, made {said['made_at']}, for code {said['key']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
