"""The versions of each section in lexifina/norway-law: a git history where each commit is what one act changed on one day.

A commit that changes the law has the act in its author address (``lov-2014-06-20-52@lovdata.invalid``) and the day the
change took effect in the line ``In-force:``. The day of the commit is not used. Each section is a file of its own.
Everything read is data: nothing in the repository is run.

The build does not read git. ``pinned.json`` has, for each of those commits, the day, the act and the files it changed, and no text. ``fetch`` asks
raw.githubusercontent.com for each of those files as it was at that commit, and holds the whole against one checksum. ``pin`` makes ``pinned.json``
anew from a clone, when a person has chosen a newer commit.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable, Mapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

REPOSITORY = "https://github.com/lexifina/norway-law"
RAW = "https://raw.githubusercontent.com/lexifina/norway-law"
LICENCE = "CC0-1.0"  # Lexifina's own compilation, as its README states; the law's text is from Lovdata's open data (NLOD 2.0)
PINNED = Path(__file__).parent / "pinned.json"
AT_ONCE = 8
WAITS = (2, 5, 15)  # seconds before each new try
# The commit the check was made for, and the day Lexifina says it read Lovdata's data (REPRODUCE.md). A newer one comes in only by a reviewed change here.
COMMIT = "3abe234042eb427213b64d15f0e5a11e521dbf5c"
AS_OF = "2026-10-29"
LAWS = {
    "law:2018-06-15-40": "andsverkloven",
    "law:2005-06-17-62": "arbeidsmiljoloven",
    "law:2019-06-14-21": "arveloven",
    "law:2021-06-18-97": "barnevernsloven",
    "law:2009-06-19-97": "dyrevelferdsloven",
    "law:2003-05-23-35": "ehandelsloven",
    "law:2007-06-29-73": "eiendomsmeglingsloven",
    "law:2017-06-16-65": "eierseksjonsloven",
    "law:2024-12-13-76": "ekomloven",
    "law:2020-12-18-146": "finansavtaleloven",
    "law:2015-04-10-17": "finansforetaksloven",
    "law:2002-06-21-34": "forbrukerkjopsloven",
    "law:2018-06-01-23": "hvitvaskingsloven",
    "law:2018-06-22-83": "kommuneloven",
    "law:2017-06-16-51": "likestillings-og-diskrimineringsloven",
    "law:2009-01-09-2": "markedsforingsloven",
    "law:2009-06-19-100": "naturmangfoldloven",
    "law:2006-05-19-16": "offentleglova",
    "law:2023-06-09-30": "opplaeringslova",
    "law:2018-06-15-38": "personopplysningsloven",
    "law:2008-06-27-71": "plan-og-bygningsloven",
    "law:2007-06-29-81": "samvirkelova",
    "law:2018-06-01-24": "sikkerhetsloven",
    "law:2016-05-27-14": "skatteforvaltningsloven",
    "law:2005-05-20-28": "straffeloven",
    "law:2005-06-17-90": "tvisteloven",
    "law:2024-03-08-9": "universitets-og-hoyskoleloven",
    "law:2023-06-16-62": "valgloven",
    "law:2010-03-26-9": "vergemalsloven",
}
_ACT = re.compile(r"lov-(\d{4}-\d{2}-\d{2}-\d+)@lovdata\.invalid")
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
_HEADING = re.compile(r"#+ § ?(\d+(?: ?[A-Z])?(?:-\d+)?(?: ?[a-zæøå])?)\. ?(.*)")


class SourceError(RuntimeError):
    """The history cannot be read, or is not what this code knows."""


def _git(folder: Path, *args: str, given: bytes | None = None) -> bytes:
    try:
        done = subprocess.run(["git", "-C", str(folder), *args], input=given, capture_output=True, check=False, timeout=180, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    except subprocess.TimeoutExpired:
        raise SourceError(f"git {args[0]} did not finish in three minutes") from None
    if done.returncode:
        raise SourceError(f"git {args[0]} failed: {done.stderr.decode('utf-8', 'replace').strip()[-300:]}")
    return done.stdout


def _blobs(folder: Path, names: list[str]) -> list[str]:
    out, texts, at = _git(folder, "cat-file", "--batch", given="".join(n + "\n" for n in names).encode()), [], 0
    for name in names:
        end = out.index(b"\n", at)
        head = out[at:end].split()
        if head[-1] == b"missing":
            raise SourceError(f"{name} is not in the history")
        size = int(head[2])
        texts.append(out[end + 1:end + 1 + size].decode("utf-8"))
        at = end + size + 2
    return texts


def number_key(number: str) -> str:
    """"§ 29-7 a" and "§ 29-7a" are one section."""
    return re.sub(r"[§\s]", "", number).lower()


def read(folder: Path, commit: str = COMMIT, laws: dict[str, str] = LAWS) -> list[dict[str, Any]]:
    """Each change of a section, oldest first: ``law``, ``file``, ``day``, ``act``, ``commit``, ``number``, ``title`` and ``text`` (null when it is taken out)."""
    rows: list[dict[str, Any]] = []
    for law, name in laws.items():
        wanted = []
        log = _git(folder, "log", "--reverse", "--topo-order", "--format=%H|%ae|%(trailers:key=In-force,valueonly,separator=%x20)", commit, "--", name, f"lover/{name}").decode()
        for line in log.splitlines():
            sha, author, day = line.split("|")
            act = _ACT.fullmatch(author)
            if not act:
                continue  # a change of the repository's own, such as moving the folders
            if not _DAY.fullmatch(day.strip()):
                raise SourceError(f"commit {sha[:9]} has no day it took effect")
            changed = _git(folder, "diff-tree", "--root", "--no-commit-id", "--name-status", "--no-renames", "-r", sha, "--", name, f"lover/{name}").decode()
            for entry in changed.splitlines():
                status, path = entry.split("\t")
                file = path.rsplit("/", 1)[-1]
                if file.startswith("paragraf-"):
                    wanted.append((status, path, {"law": law, "file": f"{name}/{file}", "day": day.strip(), "act": act[1], "commit": sha}))
        if not wanted:
            raise SourceError(f"the history has no versions of {name}")
        rows += _with_texts([(row, status != "D") for status, _, row in wanted], _blobs(folder, [f"{row['commit']}:{path}" for status, path, row in wanted if status != "D"]))
        for (_, path, _), row in zip(wanted, rows[-len(wanted):]):
            row["path"] = path
    return rows


def _with_texts(wanted: list[tuple[dict[str, Any], bool]], found: list[str]) -> list[dict[str, Any]]:
    texts, numbers, rows = iter(found), {}, []
    for row, there in wanted:
        if not there:
            rows.append({**row, "number": numbers[row["file"]], "title": None, "text": None})
            continue
        first, _, rest = next(texts).partition("\n")
        head = _HEADING.fullmatch(first.strip())
        if not head:
            raise SourceError(f"{row['file']} at {row['commit'][:9]} does not begin with a section's number")
        numbers[row["file"]] = head[1]
        rows.append({**row, "number": head[1], "title": head[2].strip(), "text": rest.strip()})
    return rows


# --- the pinned list, and the fetch from it ------------------------------------------------------------------------------------

def checksum(rows: Iterable[Mapping[str, Any]]) -> str:
    return hashlib.sha256("\n".join(json.dumps([r[k] for k in ("law", "file", "day", "act", "number", "title", "text")], ensure_ascii=False) for r in rows).encode("utf-8")).hexdigest()


def pin(rows: list[dict[str, Any]], commit: str = COMMIT) -> dict[str, Any]:
    changes: dict[tuple[str, str], dict[str, Any]] = {}
    for r in rows:
        one = changes.setdefault((r["law"], r["commit"]), {"law": r["law"], "commit": r["commit"], "day": r["day"], "act": r["act"], "folder": r["path"].rsplit("/", 1)[0], "files": [], "gone": []})
        one["files" if r["text"] is not None else "gone"].append(r["file"].rsplit("/", 1)[-1].removeprefix("paragraf-").removesuffix(".md"))
    return {"about": "Which files of lexifina/norway-law each commit changed, and no text. Made by python -m lexifina pin.", "commit": commit, "sha256": checksum(from_pin_order(rows)), "changes": list(changes.values())}


def from_pin_order(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One commit at a time, what it changed before what it took out: the order ``pinned.json`` keeps."""
    order: dict[tuple[str, str], int] = {}
    for r in rows:
        order.setdefault((r["law"], r["commit"]), len(order))
    return sorted(rows, key=lambda r: (order[r["law"], r["commit"]], r["text"] is None))


def _get(address: str, waits: Iterable[float] = WAITS) -> str:
    for pause in (*waits, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(address, headers={"User-Agent": "opengovernancelab-build"}), timeout=30) as answer:
                return answer.read().decode("utf-8")
        except urllib.error.HTTPError as error:
            why = f"HTTP {error.code}"
            if error.code == 404:
                break
        except (OSError, EOFError, ValueError) as error:
            why = str(error) or type(error).__name__
        if pause is None:
            break
        time.sleep(pause)
    raise SourceError(f"{address} could not be read: {why}")


def fetch(pinned: Mapping[str, Any], get: Callable[[str], str] = _get) -> list[dict[str, Any]]:
    wanted, addresses = [], []
    for c in pinned["changes"]:
        name = c["folder"].rsplit("/", 1)[-1]
        for there, files in ((True, c["files"]), (False, c["gone"])):
            for file in files:
                wanted.append(({"law": c["law"], "file": f"{name}/paragraf-{file}.md", "day": c["day"], "act": c["act"], "commit": c["commit"], "path": f"{c['folder']}/paragraf-{file}.md"}, there))
                if there:
                    addresses.append(f"{RAW}/{c['commit']}/{wanted[-1][0]['path']}")
    with ThreadPoolExecutor(AT_ONCE) as pool:
        rows = _with_texts(wanted, list(pool.map(get, addresses)))
    if checksum(rows) != pinned["sha256"]:
        raise SourceError("what came is not the versions that were pinned")
    return rows
