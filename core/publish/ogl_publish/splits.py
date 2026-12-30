"""Large files of the export, also in smaller parts with an index (issue #1332).

Some assistants and fetch tools cut off or refuse a file of more than about a megabyte. For the files named in ``SPLIT``
the export writes, beside the whole file, which stays as it is, a folder with one file per group of rows and
``index.json``, which names the parts. A part is no larger than ``PART_BYTES`` unless one row is larger alone; a
group too large for one part is cut in several, ``<group>-1.json``, ``<group>-2.json`` and on.

Every row stands in exactly one part, as it stands in the whole file, and keeps the whole file's order within its part.
Each part and the index carry the sources of the rows with their dates, as ``build.json`` has them.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any, NamedTuple

PART_BYTES = 500_000
INDEX = "index.json"
_SLUG = re.compile(r"[a-z0-9][a-z0-9-]*")


def _slug(name: str) -> str:
    """A name as part of a file name. For a body's name it is what plainpages.body_slug makes for les/mulige-feil-<body>.html."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower().translate(str.maketrans({"æ": "ae", "ø": "o", "å": "a"}))).strip("-")


def _first_body(row: Mapping[str, Any]) -> str | None:
    return row["responsible"][0] if row.get("responsible") else None


_KINDS = {"law": "lover", "forskrift": "forskrifter"}


def _kind_of_document(row: Mapping[str, Any]) -> str | None:
    return _KINDS.get(row.get("document_kind") or "", row.get("document_kind"))


def _kind(row: Mapping[str, Any]) -> str | None:
    return _KINDS.get(row.get("kind") or "", row.get("kind"))


def _kind_of_id(row: Mapping[str, Any]) -> str | None:
    """lover or forskrifter, from the document's id (``law:…``, ``forskrift:…``)."""
    kind = (row.get("document_id") or "").partition(":")[0]
    return _KINDS.get(kind, kind or None)


def _level(row: Mapping[str, Any]) -> str | None:
    return row.get("level")


class Split(NamedTuple):
    folder: str                                          # where the parts and index.json stand
    group_of: Callable[[Mapping[str, Any]], str | None]  # what makes a group
    split_by: str                                        # the same, in words, for the index
    rows_in: str | None = None                           # for a whole file that is an object: the field that holds the rows; the rest stands in the index


SPLIT: dict[str, Split] = {
    "data/rule_faults.json": Split("data/rule_faults/", _first_body,
                                   "the first body in responsible: a row that names more than one body stands in the part of the first only"),
    "data/outdated_references.json": Split("data/outdated_references/", _kind_of_document,
                                           "the kind of the document the reference stands in: lover (laws) or forskrifter (regulations)"),
    "data/changed_sections.json": Split("data/changed_sections/", _kind, "the kind of the document the section stands in: lover (laws) or forskrifter (regulations)", "rows"),
    "data/service_types.json": Split("data/service_types/", _level, "level: who gives the service (kommune, fylkeskommune, kommune og fylkeskommune, stat)"),
    "data/more_duties.json": Split("data/more_duties/", _kind_of_id, "the kind of the document the section stands in, from document_id: lover (laws) or forskrifter (regulations)"),
}
FOLDERS = tuple(split.folder for split in SPLIT.values())
NO_GROUP = "uten-gruppe"  # a row the group cannot be read from; none is guessed


def _text(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def rows_of(whole: str, value: Any) -> list[Any]:
    """The rows of what stands in ``whole``."""
    rows_in = SPLIT[whole].rows_in
    return value[rows_in] if rows_in else value


def in_parts(whole: str, value: Any, sources: Sequence[Mapping[str, Any]]) -> tuple[dict[str, Any], dict[str, str]]:
    """What ``index.json`` says, and the text of each part by its name, for ``value``, what stands in ``whole``, which is one of ``SPLIT``.

    The parts follow the order in which their groups first stand in the whole file. Two groups with the same file name are a ValueError.
    When the whole file is an object, what it has beside its rows stands in the index as ``rest``."""
    folder, group_of, split_by, rows_in = SPLIT[whole]
    rows: Sequence[Mapping[str, Any]] = rows_of(whole, value)
    groups: dict[str | None, list[Mapping[str, Any]]] = {}
    for row in rows:
        groups.setdefault(group_of(row), []).append(row)
    stems: dict[str, str | None] = {}
    for group in groups:
        stem = NO_GROUP if group is None else _slug(group)
        if not _SLUG.fullmatch(stem) or stems.setdefault(stem, group) != group:
            raise ValueError(f"{whole}: the group {group!r} cannot have a file of its own ({stem!r})")
    named = {group: stem for stem, group in stems.items()}
    listed, texts = [], {}
    for group, members in groups.items():
        cuts = list(_cut(members, group, whole, sources))
        for number, part in enumerate(cuts, 1):
            name = f"{folder}{named[group]}" + (f"-{number}" if len(cuts) > 1 else "") + ".json"
            text = _text({"whole": whole, "group": group, "part": number, "parts_of_group": len(cuts), "rows": part, "sources": list(sources)})
            data = text.encode("utf-8")
            texts[name] = text
            listed.append({"file": name, "group": group, "part": number, "rows": len(part), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    index = {"whole": whole, "rows": len(rows), "split_by": split_by, "part_bytes": PART_BYTES, "sources": list(sources), "parts": listed,
             **({"rows_in": rows_in, "rest": {k: v for k, v in value.items() if k != rows_in}} if rows_in else {})}
    return index, texts


def _cut(members: list[Mapping[str, Any]], group: str | None, whole: str, sources: Sequence[Mapping[str, Any]]) -> Iterable[list[Mapping[str, Any]]]:
    """The rows of one group in parts of at most ``PART_BYTES``, with all that stands around the rows counted."""
    frame = len(_text({"whole": whole, "group": group, "part": 99, "parts_of_group": 99, "rows": [], "sources": list(sources)}).encode("utf-8"))
    part: list[Mapping[str, Any]] = []
    size = frame
    for row in members:
        more = len(_text(row).encode("utf-8")) + 1  # and the comma after it
        if part and size + more > PART_BYTES:
            yield part
            part, size = [], frame
        part.append(row)
        size += more
    if part:
        yield part


def joined(index: Mapping[str, Any], read: Callable[[str], bytes]) -> list[Any]:
    """The rows of every part the index names, in its order. A part that is not the one the index names is a ValueError."""
    rows: list[Any] = []
    folder = SPLIT[index["whole"]].folder
    for said in index["parts"]:
        if not said["file"].startswith(folder) or "/" in said["file"].removeprefix(folder):
            raise ValueError(f"{said['file']!r} is not a part of {index['whole']}")
        data = read(said["file"])
        if len(data) != said["bytes"] or hashlib.sha256(data).hexdigest() != said["sha256"]:
            raise ValueError(f"{said['file']} is not the part the index names")
        part = json.loads(data)
        if part["whole"] != index["whole"] or part["group"] != said["group"] or len(part["rows"]) != said["rows"]:
            raise ValueError(f"{said['file']} does not say what the index says of it")
        rows += part["rows"]
    if len(rows) != index["rows"]:
        raise ValueError(f"the parts of {index['whole']} hold {len(rows)} rows, and the index says {index['rows']}")
    return rows


def same_rows(whole: Iterable[Any], parts: Iterable[Any]) -> bool:
    """Whether the parts hold the rows of the whole file, each as often, whatever the order."""
    return sorted(map(_text, whole)) == sorted(map(_text, parts))
