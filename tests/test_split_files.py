"""The large files of the export also in parts, with an index (issue #1332)."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "core" / "publish"))
sys.path.insert(0, str(ROOT / "scripts"))

from ogl_publish import outsidelinks, splits  # noqa: E402
from ogl_publish.privacy import ADDRESSES, NAMED, place_of  # noqa: E402

import check_export  # noqa: E402

SOURCES = [{"input": "rule_faults", "source": "core/publish/drafts/rule_faults.jsonl", "as_of": "2026-12-29", "retrieved_at": "2026-12-29T03:00:00Z"}]
BODIES = ["Justis- og beredskapsdepartementet", "Nærings- og fiskeridepartementet", "Helse- og omsorgsdepartementet"]


def fault(n: int, responsible: list[str], words: int = 20) -> dict:
    return {"id": f"rule-fault-{n:010}", "responsible": responsible, "quote": "ord " * words, "review_status": "unreviewed",
            "generated_by": "a model", "checked_by": None, "written_on": "2026-12-25", "basis": "text_shows", "state": "open"}


def write(folder: Path, whole: str, rows: Any) -> None:
    """What the export writes: the whole file as before, and the parts with their index."""
    (folder / whole).parent.mkdir(parents=True, exist_ok=True)
    (folder / whole).write_text(json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":")), "utf-8")
    index, texts = splits.in_parts(whole, rows, SOURCES)
    for name, text in {**texts, splits.SPLIT[whole].folder + splits.INDEX: json.dumps(index)}.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text, "utf-8")


def test_one_part_per_body_named_as_its_page_and_every_row_once():
    rows = [fault(n, [BODIES[n % 3]] + ([BODIES[0]] if n % 5 == 0 and n % 3 else [])) for n in range(30)]
    index, texts = splits.in_parts("data/rule_faults.json", rows, SOURCES)
    assert [p["file"] for p in index["parts"]] == ["data/rule_faults/justis-og-beredskapsdepartementet.json",
                                                   "data/rule_faults/naerings-og-fiskeridepartementet.json",
                                                   "data/rule_faults/helse-og-omsorgsdepartementet.json"]
    assert index["rows"] == 30 and sum(p["rows"] for p in index["parts"]) == 30 and index["sources"] == SOURCES
    for said in index["parts"]:
        data = texts[said["file"]].encode("utf-8")
        assert said["bytes"] == len(data) and said["sha256"] == hashlib.sha256(data).hexdigest()
        part = json.loads(data)
        assert part["sources"] == SOURCES and part["whole"] == "data/rule_faults.json" and part["parts_of_group"] == 1
        assert all(row["responsible"][0] == said["group"] for row in part["rows"])      # a row with two bodies stands with the first only
    joined = splits.joined(index, lambda name: texts[name].encode("utf-8"))
    assert splits.same_rows(rows, joined) and len(joined) == len(rows)
    assert sorted(joined, key=lambda r: r["id"]) == rows                                   # each row as it was, its marks too


def test_a_group_too_large_for_one_part_is_cut_and_no_part_is_over_the_limit():
    rows = [fault(n, [BODIES[0]], words=2_000) for n in range(150)]
    index, texts = splits.in_parts("data/rule_faults.json", rows, SOURCES)
    assert len(index["parts"]) > 1
    assert [p["file"] for p in index["parts"]] == [f"data/rule_faults/justis-og-beredskapsdepartementet-{n}.json" for n in range(1, len(index["parts"]) + 1)]
    assert max(len(t.encode("utf-8")) for t in texts.values()) <= splits.PART_BYTES
    assert [r for name in texts for r in json.loads(texts[name])["rows"]] == rows         # within a group the whole file's order is kept


def test_a_row_without_a_body_is_not_put_with_a_guessed_one():
    index, texts = splits.in_parts("data/rule_faults.json", [fault(1, []), fault(2, [BODIES[1]])], SOURCES)
    assert [(p["file"], p["group"]) for p in index["parts"]] == [("data/rule_faults/uten-gruppe.json", None), ("data/rule_faults/naerings-og-fiskeridepartementet.json", BODIES[1])]


def test_the_outdated_references_are_split_by_the_kind_of_document():
    rows = [{"id": f"outdated:{n}", "document_kind": "law" if n < 3 else "forskrift", "review_status": "unreviewed"} for n in range(7)]
    index, _ = splits.in_parts("data/outdated_references.json", rows, SOURCES)
    assert [(p["file"], p["rows"]) for p in index["parts"]] == [("data/outdated_references/lover.json", 3), ("data/outdated_references/forskrifter.json", 4)]


def test_the_parts_are_checked_for_privacy_as_the_whole_file_and_their_links_are_not_counted_twice():
    for whole, (folder, *_) in splits.SPLIT.items():
        assert place_of(folder + "justis-og-beredskapsdepartementet.json") == place_of(folder + splits.INDEX) == folder + "*.json"
        assert ADDRESSES.get(folder + "*.json") == ADDRESSES.get(whole)
        assert {f for (place, f) in NAMED if place == folder + "*.json"} == {f for (place, f) in NAMED if place == whole}
        assert folder in outsidelinks.SAID_ELSEWHERE


def test_the_export_check_finds_parts_that_are_not_the_whole(tmp_path: Path):
    rows = [fault(n, [BODIES[n % 3]]) for n in range(12)]
    write(tmp_path, "data/rule_faults.json", rows)
    assert check_export.splits_not_whole(tmp_path) == []
    part = tmp_path / "data/rule_faults/helse-og-omsorgsdepartementet.json"
    held = json.loads(part.read_text("utf-8"))
    held["rows"][0]["state"] = "fixed"
    part.write_text(json.dumps(held), "utf-8")
    assert any("is not the part the index names" in w for w in check_export.splits_not_whole(tmp_path))
    write(tmp_path, "data/rule_faults.json", rows)
    (tmp_path / "data/rule_faults.json").write_text(json.dumps(rows[1:]), "utf-8")             # the whole file lacks a row the parts have
    assert check_export.splits_not_whole(tmp_path) == ["the parts of data/rule_faults.json do not hold its rows, row for row"]
    (tmp_path / "data/rule_faults/stray.json").write_text("{}", "utf-8")
    assert "data/rule_faults/stray.json is in the folder, and data/rule_faults/index.json does not name it" in check_export.splits_not_whole(tmp_path)


def test_an_index_cannot_send_the_reader_outside_its_folder():
    index = {"whole": "data/rule_faults.json", "rows": 0, "parts": [{"file": "data/rule_faults/../build.json", "group": "x", "rows": 0, "bytes": 0, "sha256": ""}]}
    with pytest.raises(ValueError, match="is not a part"):
        splits.joined(index, lambda name: b"")


def test_a_whole_file_that_is_an_object_keeps_the_rest_in_the_index(tmp_path: Path):
    rows = [{"section_id": f"section:{n}", "kind": "law" if n % 4 == 0 else "forskrift"} for n in range(9)]
    whole = {"totals": {"sections": 9, "laws": {"sections": 3}}, "rows": rows}
    index, texts = splits.in_parts("data/changed_sections.json", whole, SOURCES)
    assert [(p["file"], p["rows"]) for p in index["parts"]] == [("data/changed_sections/lover.json", 3), ("data/changed_sections/forskrifter.json", 6)]
    assert index["rows_in"] == "rows" and index["rest"] == {"totals": whole["totals"]}
    assert {**index["rest"], "rows": [r for t in texts.values() for r in json.loads(t)["rows"]]}["totals"] == whole["totals"]
    write(tmp_path, "data/changed_sections.json", whole)
    assert check_export.splits_not_whole(tmp_path) == []
    said = json.loads((tmp_path / "data/changed_sections/index.json").read_text("utf-8"))
    (tmp_path / "data/changed_sections/index.json").write_text(json.dumps({**said, "rest": {"totals": {}}}), "utf-8")
    assert check_export.splits_not_whole(tmp_path) == ["data/changed_sections/index.json does not have what data/changed_sections.json has beside its rows"]


def test_service_types_by_level_and_more_duties_by_the_kind_of_document():
    types = [{"id": f"service_type:{n}", "level": ["kommune", "stat", "kommune og fylkeskommune"][n % 3]} for n in range(6)]
    index, _ = splits.in_parts("data/service_types.json", types, SOURCES)
    assert [(p["file"], p["group"], p["rows"]) for p in index["parts"]] == [("data/service_types/kommune.json", "kommune", 2), ("data/service_types/stat.json", "stat", 2),
                                                                           ("data/service_types/kommune-og-fylkeskommune.json", "kommune og fylkeskommune", 2)]
    duties = [{"id": "a", "document_id": "law:2018-06-22-83"}, {"id": "b", "document_id": "forskrift:2006-12-15-1506"}, {"id": "c", "document_id": None}]
    index, _ = splits.in_parts("data/more_duties.json", duties, SOURCES)
    assert [(p["file"], p["rows"]) for p in index["parts"]] == [("data/more_duties/lover.json", 1), ("data/more_duties/forskrifter.json", 1), ("data/more_duties/uten-gruppe.json", 1)]
