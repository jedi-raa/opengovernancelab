"""What the steps of ``tvilling`` share: the export's own files, the numbers documents go by, and how a file is written."""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from datetime import date
from functools import cached_property
from pathlib import Path
from typing import Any

MAX_FILE_BYTES = 5 * 1024 * 1024  # no file of /tvilling/ is larger (issue #1153)
DAY_ZERO = date(2014, 1, 1)  # the page counts days from here
LAW, REGULATION, GUIDANCE, SERVICE, FORM = range(5)
KINDS = {"law": LAW, "forskrift": REGULATION, "guidance": GUIDANCE, "service": SERVICE, "form": FORM}


class TvillingError(RuntimeError):
    """The files of /tvilling/ would not be what the page reads, or one is too large."""


def day(text: str) -> int:
    """Days since the page's first day; a day before it is below nought."""
    return (date.fromisoformat(text[:10]) - DAY_ZERO).days


def key(document_id: str) -> str:
    """``law:1997-06-13-55`` as ``l1997-06-13-55``, and a regulation with an f."""
    return ("l" if document_id.startswith("law:") else "f") + document_id.split(":")[1]


def joined(year: list[int], cuts: list[int]) -> list[int]:
    """People by one-year age, joined in groups that begin at ``cuts``."""
    return [sum(year[a:b]) for a, b in zip(cuts, [*cuts[1:], None])]


def tail(section_id: str | None) -> str | None:
    """A section's own id inside its document: ``section:1957-06-28-16:kapittel-1-paragraf-3`` as ``kapittel-1-paragraf-3``."""
    return section_id.split(":", 2)[2] if section_id and section_id.count(":") > 1 else None


class Source:
    """The ``data/`` folder of an export that is written already. Every figure of /tvilling/ that is not from the pack is read from here."""

    def __init__(self, out: Path) -> None:
        self.data = out / "data"
        self.seen: set[str] = set()  # every file read, and every folder a file was read from ("kommune/"): ``marks`` looks for AI's words in them all

    def has(self, name: str) -> bool:
        return (self.data / name).is_file()

    def read(self, name: str) -> Any:
        self.seen.add(name.rpartition("/")[0] + "/" if "/" in name else name)
        return json.loads((self.data / name).read_text("utf-8"))

    def days_read(self) -> dict[str, str | None]:
        """The day each input of the build was read. ``build.json`` says much more, in words with marks on them: nothing else of it leaves this function, so it is not in ``seen``."""
        days: dict[str, str | None] = {}

        def look(value: Any) -> None:
            if isinstance(value, dict):
                if isinstance(value.get("input"), str) and "retrieved_at" in value:
                    days[value["input"]] = value["retrieved_at"] and value["retrieved_at"][:10]
                for inner in value.values():
                    look(inner)
            elif isinstance(value, list):
                for inner in value:
                    look(inner)

        look(json.loads((self.data / "build.json").read_text("utf-8")).get("provenance"))
        return days

    def each(self, folder: str) -> Iterator[tuple[str, Any]]:
        """Every file of a folder with its name without ``.json``, in the order of the names."""
        self.seen.add(folder.rstrip("/") + "/")
        for path in sorted((self.data / folder).glob("*.json")):
            yield path.stem, json.loads(path.read_text("utf-8"))

    @cached_property
    def pyramid(self) -> dict[str, Any]:
        return self.read("pyramid.json")

    @cached_property
    def nodes(self) -> list[dict[str, Any]]:
        """Laws, regulations, guidance, services and forms. A thing's place in this list is its number in every file of /tvilling/."""
        return self.pyramid["nodes"]

    @cached_property
    def number(self) -> dict[str, int]:
        return {node["id"]: i for i, node in enumerate(self.nodes)}

    @cached_property
    def rules(self) -> dict[str, int]:
        """The numbers of the laws and regulations alone."""
        return {node["id"]: i for i, node in enumerate(self.nodes) if KINDS[node["t"]] <= REGULATION}

    @cached_property
    def service_types(self) -> list[dict[str, Any]]:
        return self.read("service_types.json")

    @cached_property
    def state_budget(self) -> dict[str, Any]:
        return self.read("state_budget.json")

    @cached_property
    def kommune_codes(self) -> list[str]:
        """In the order every list "one for each kommune" of /tvilling/ has."""
        return [row[0] for row in self.read("kommune_spending.json")["kommuner"]]

    @cached_property
    def last_day(self) -> date:
        """The day the law in the build was read."""
        return date.fromisoformat(self.read("twin_time.json")["to"])


class Files:
    """The folder ``tvilling/``. It holds nothing but what is written or copied through here."""

    def __init__(self, folder: Path) -> None:
        self.folder, self.written = folder, {}
        folder.mkdir(parents=True, exist_ok=True)

    def write(self, name: str, value: Any) -> None:
        self.put(name, json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))

    def put(self, name: str, data: bytes) -> None:
        if len(data) > MAX_FILE_BYTES:
            raise TvillingError(f"tvilling/{name} would be {len(data)} bytes; the limit is {MAX_FILE_BYTES}")
        (self.folder / name).parent.mkdir(parents=True, exist_ok=True)
        (self.folder / name).write_bytes(data)
        self.written[name] = len(data)


def models_of(rows: Any) -> list[dict[str, str]]:
    """The models named by ``generated_by``, or else by ``checked_by``, anywhere in what is given, each once."""
    found: dict[str, dict[str, str]] = {}

    def look(value: Any) -> None:
        if isinstance(value, Mapping):
            by = value.get("generated_by") or value.get("checked_by")
            for model in by if isinstance(by, list) else [by]:
                if isinstance(model, Mapping) and model.get("model"):
                    found[f"{model['model']} {model.get('version', '')}"] = {"model": model["model"], "version": model.get("version", "")}
            for inner in value.values():
                look(inner)
        elif isinstance(value, list):
            for inner in value:
                look(inner)

    look(rows)
    return [found[name] for name in sorted(found)]


def last_written(rows: Any) -> str | None:
    """The newest ``written_on``, ``edited_on`` or ``drafted`` anywhere in what is given."""
    newest: list[str] = []

    def look(value: Any) -> None:
        if isinstance(value, Mapping):
            newest.extend(value[key] for key in ("written_on", "edited_on", "drafted") if isinstance(value.get(key), str))
            for inner in value.values():
                look(inner)
        elif isinstance(value, list):
            for inner in value:
                look(inner)

    look(rows)
    return max(newest, default=None)
