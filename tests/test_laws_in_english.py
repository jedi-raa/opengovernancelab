"""The laws in English (issue #1344): drafts by an AI model that reach a build only through --model-drafts, each row with its marks."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from ogl_publish import english, privacy
from ogl_publish.build import Build, Input
from ogl_publish.steps import lawsinenglish, modeltext, moreduties

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / "core/publish/drafts/laws_in_english.jsonl"
MARK = english.mark_of("Formål", "Loven gjelder.")
LINE = {"kind": "law_in_english", "id": "law-en-1", "about": "law", "norwegian": MARK, "title": "Purpose", "text": "The Act applies.", "written_on": "2026-12-29",
        "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed"}
BESIDE = {**LINE, "id": "beside-en-1", "about": "beside", "norwegian": "Feil", "title": "", "text": "Error"}


def _build(tmp_path: Path, *lines: dict) -> Build:
    path = tmp_path / "drafts.jsonl"
    path.write_text("".join(json.dumps(line, ensure_ascii=False) + "\n" for line in lines), "utf-8")
    build = Build([Input(name=modeltext.INPUT, path=str(path), source="this project's drafts by a language model", licence=None, licence_verified=False, attribution="Utkast")])
    lawsinenglish.run(build, {})
    return build


def _failed(build: Build) -> list[str]:
    return [c["check"] for c in build.checks if not c["passed"]]


def test_a_marked_line_becomes_a_row_that_says_who_translated_it(tmp_path):
    build = _build(tmp_path, LINE, BESIDE)
    assert _failed(build) == []
    law, beside = build.rows("law_in_english")
    assert law["mark"] == "Oversatt av KI (Prøvemodell 1, 29.12.2026). Ikke validert." and law["review_status"] == beside["review_status"] == "unreviewed"
    assert build.notes["laws_in_english"] == {"law": 1, "beside": 1, "reviewed": 0}
    assert modeltext.MARKS_HELD_BY["law_in_english"] == lawsinenglish.MARKING and "law_in_english" in modeltext.NOT_THROUGH_THE_GATE


@pytest.mark.parametrize("wrong", [{"review_status": "reviewed"}, {"generated_by": {"model": "x"}}, {"generated_by": None}, {"written_on": "i går"}, {"norwegian": "§ 1"}, {"title": "", "text": ""}, {"about": "forskrift"}, {"figure": 4}])
def test_one_line_without_its_marks_stops_the_build(tmp_path, wrong):
    assert "laws in English: every line is marked and made as it must be" in _failed(_build(tmp_path, BESIDE, {**LINE, **wrong}))


def test_a_section_has_one_translation(tmp_path):
    assert "laws in English: no text is there twice" in _failed(_build(tmp_path, LINE, {**LINE, "id": "law-en-2"}))


def test_the_other_steps_pass_over_the_lines_but_not_over_one_that_begins_in_another_way(tmp_path):
    turned = {"id": "law-en-9", **{k: v for k, v in LINE.items() if k != "id"}}
    build = _build(tmp_path, LINE, turned)
    assert moreduties.lines_of(build) == [turned]
    assert _failed(build) == ["laws in English: every line begins with its kind"], "else no step would read it, and nobody would know"


def test_the_page_gets_them_out_of_the_build(tmp_path):
    db = sqlite3.connect(":memory:")
    assert english.laws_of(db) is None
    db.execute("create table law_in_english (id, about, norwegian, title, text, written_on, generated_by, review_status, mark)")
    for line in (LINE, BESIDE):
        db.execute("insert into law_in_english values (?, ?, ?, ?, ?, ?, ?, ?, ?)", (*(line[k] for k in ("id", "about", "norwegian", "title", "text", "written_on")), json.dumps(line["generated_by"]), "unreviewed", "x"))
    held = english.laws_of(db)
    assert held and held["law"] == {MARK: ["Purpose", "The Act applies."]} and held["beside"] == {"Feil": "Error"}
    db.execute("update law_in_english set review_status = 'reviewed' where about = 'law'")
    with pytest.raises(ValueError):
        english.laws_of(db)
    code = (ROOT / "core/publish/ogl_publish/export.py").read_text("utf-8")
    assert "laws_in_english = english.laws_of(db)" in code and "tvilling_pack, laws_in_english)" in code


def test_every_line_in_the_repository_is_marked_and_made_as_it_must_be():
    lines = FILE.read_text("utf-8").splitlines()
    assert all(line.startswith(english.BEGINS) for line in lines), "or every step reads the whole file"
    made = [json.loads(line) for line in lines]
    assert [d["id"] for d in made if lawsinenglish.made_wrong(d)] == [] and len({d["id"] for d in made}) == len(made) > 50_000
    assert len({(d["about"], d["norwegian"]) for d in made}) == len(made)


def test_the_file_in_the_repository_passes_the_privacy_checks_of_the_build_and_the_export(tmp_path, monkeypatch):
    """Every line of it, in the table and in the files the page reads, with no exception made for them (QA on #1358: the tests passed, and the export stopped)."""
    lines = [json.loads(line) for line in FILE.read_text("utf-8").splitlines()]
    rows = [{**{k: v for k, v in line.items() if k != "kind"}, "mark": lawsinenglish.mark(line)} for line in lines]
    assert list(privacy.table_faults(lawsinenglish.LAW_IN_ENGLISH, rows)) == []
    monkeypatch.setattr(english, "mark_of", lambda title, text: title or text)   # every section in one law, found by its mark
    laws = {line["norwegian"]: [line["title"], line["text"]] for line in lines if line["about"] == "law"}
    law = {"s": [[str(n), mark, None] for n, mark in enumerate(laws)], "c": [["1", mark] for mark in laws]}
    drafts = {"generated_by": "x", "review_status": "unreviewed", "law": laws, "beside": {line["norwegian"]: line["text"] for line in lines if line["about"] == "beside"}}
    (tmp_path / "tvilling").mkdir()
    found = english.write_laws(lambda name, value: (tmp_path / "tvilling" / name).write_text(json.dumps(value, ensure_ascii=False), "utf-8"), {"l1": law}, {"l1": 0}, drafts)
    assert found == (len(laws), len(laws)) and sorted(p.name for p in (tmp_path / "tvilling").iterdir()) == ["e-0.json", "e-data.json"]
    assert privacy.folder_faults(tmp_path) == []
