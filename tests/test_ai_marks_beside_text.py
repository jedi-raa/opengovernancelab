"""The model, the day and "Ikke validert" beside AI's text where it stands, and in both copies a reader can take (issue #976, AGENTS.md rule 4)."""

from __future__ import annotations

import re
from pathlib import Path

import test_checklists_portal as checklists
import test_portal_lab_case as lab
from ogl_publish import simulator
from test_duty_services import MET, NONE, build_with
from test_portal_kommune import needs_chrome
from test_portal_short_note import copies
from test_rundskriv_comments_portal import needs_node, render, text
from test_simulator import DRAFTS, built

FLOOR = [r for r in DRAFTS if r["kind"] == simulator.FLOOR]


@needs_chrome
def test_every_need_on_the_floor_says_who_read_the_law_and_when_on_the_page_and_in_both_copies(tmp_path: Path):
    note = copies(built(tmp_path), tmp_path, {"floor": "simnorge/gulvet"})["floor"]
    needs = [r for r in FLOOR if r["about"] == "need"]
    lines = [line for line in note["short"].split("\n") if "KI leser loven slik" in line]
    assert len(lines) == len(needs) == 13 and all("(Claude Opus 5.6, 27.12.2026. Ikke validert)" in line and " Ansvar: " in line for line in lines)
    rows = [line for line in note["all"].split("\n") if "[KI leser loven slik]" in line]
    mark = r"Claude Opus 5\.6, 27\.12\.2026 \[Ikke validert\]"
    assert len(rows) == 13 and all(re.search(r"\[KI leser loven slik\] " + mark + r".+\[Lest av KI\] " + mark, row) for row in rows), "the reading and who is responsible, each with its own mark"


@needs_chrome
def test_the_list_of_cases_in_lovlab_names_the_model_and_the_day_for_each(tmp_path: Path):
    notes = copies(lab.built(tmp_path), tmp_path, {"home": "lab", "list": "lab/sak", "case": "lab/sak/x"})
    for name in ("home", "list"):
        for copy in ("short", "all"):
            assert re.search(r"En sak\s+Hva må endres\?\s+\[Skrevet av KI\] Prøvemodell 1, 27\.12\.2026 \[Ikke validert\]", notes[name][copy]), (name, copy)
    assert all("Resten er skrevet av KI (Prøvemodell 1, 27.12.2026) og er ikke validert." in notes["case"][copy] for copy in ("short", "all"))


@needs_chrome
def test_both_copies_of_the_duties_name_the_two_readers_and_the_day(tmp_path: Path, monkeypatch):
    note = copies(build_with(tmp_path, monkeypatch, NONE, MET), tmp_path, {"duties": "duty-services"})["duties"]
    assert all("Lest av KI (Claude Opus 5.6 og Claude Fable 5.2, 24.12.2026). [Ikke validert]" in note[copy] for copy in ("short", "all"))


@needs_node
def test_every_row_of_the_duties_has_its_own_mark():
    row = {"section_id": "s", "section_number": "§ 1", "section_title": None, "document_title": "Prøveloven", "document_short_title": None, "named_as_basis_of": [], "services": [], **{k: NONE[k] for k in ("sort", "what", "quote", "agreed", "unsure", "written_on", "generated_by", "also_read_by")}}
    said = text(render("dutyServiceTable", {"__args": [[row, {**row, "written_on": "2026-12-25"}], "all"]}))
    assert "Claude Opus 5.6 og Claude Fable 5.2, 24.12.2026" in said and "Claude Opus 5.6 og Claude Fable 5.2, 25.12.2026" in said


@needs_node
def test_the_checklists_name_the_model_and_the_day_at_each_point_and_in_the_line_for_the_short_copy():
    doubted = checklists.page_point("1.1", doubts=[checklists.page_doubt()], readings=[checklists.page_reading()])
    node = render("checklistNode", {"__args": [{"points": [doubted]}, checklists.SERVICE]})

    def shorts(n) -> list[str]:
        return [] if isinstance(n, str) else [*([n["attrs"]["data-short"]] if n["attrs"].get("data-short") else []), *(s for c in n["children"] for s in shorts(c))]

    (short,) = shorts(node)
    made = doubted["doubts"][0]
    by = f"{made['generated_by']['model']} {made['generated_by']['version']}, "
    assert f"({by}" in short and "2026). Ikke validert." in short
    assert re.search(r"slik KI leser det \([^)]+ [^)]+, \d+\.\d+\.2026\)", text(node)) and text(node).count(by) >= 4
