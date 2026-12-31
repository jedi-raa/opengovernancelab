"""What a language model says for and against each kind of alternative to a change in the law (issues #161, #202), and
about the ways forward and the questions to the minister in the background note (issue #163).

The words pass the ordinary gate of model_text. These tests hold what is special: the name of each draft, both sides or none, and the
same answer from the API and from the static files.
"""

from __future__ import annotations

import json
from pathlib import Path

from ogl_publish.api import ASSIGNMENT_WAYS, Api, BACKGROUND_QUESTIONS, BACKGROUND_WAYS, CHANGE_ALTERNATIVES, CITIZEN_WAYS, DEMAND_WAYS, FIRM_WAYS, HAZARD_QUESTIONS, HAZARD_WAYS, NORWEGIAN, NORWEGIAN_SHORT, NOTICE_QUESTIONS, NOTICE_WAYS, SECTION_WAY_ID, SECTION_WAY_SIDES
from ogl_publish.export import export
from ogl_publish.steps import origin
from ogl_publish.store import load
from test_kommune_brief import with_briefs
from test_persona_workbenches import alternatives, for_one_section
from test_portal_reader import NODE, run_reader
from test_publish import LAW, S1, S2, get, make_build, small_graph

ROOT = Path(__file__).resolve().parents[1]
NAMED = "model text: every draft on an alternative is for or against one the workbench has, and is marked as a proposal"
ONE_MARK = "model text: both sides of an alternative have the same model and day, since one mark stands for the two"

ONE_QUESTION = "model text: a question to the minister or an agency is one question"


def failed(build) -> set[str]:
    return {c["check"] for c in build.checks if not c["passed"]}


def test_the_repository_has_both_sides_of_every_alternative_and_no_figure_in_them():
    rows = alternatives()
    assert {r["id"] for r in rows} == {f"{start}-{kind}-{side}" for start, kinds in (("change-alternative", CHANGE_ALTERNATIVES), ("background-way", BACKGROUND_WAYS), ("notice-way", NOTICE_WAYS), ("hazard-way", HAZARD_WAYS), ("assignment-way", ASSIGNMENT_WAYS), ("demand-way", DEMAND_WAYS), ("firm-way", FIRM_WAYS), ("citizen-way", CITIZEN_WAYS)) for kind in kinds for side in ("for", "against")} | {
        f"background-question-{kind}" for kind in BACKGROUND_QUESTIONS} | {f"notice-question-{kind}" for kind in NOTICE_QUESTIONS} | {f"hazard-question-{kind}" for kind in HAZARD_QUESTIONS}
    assert all(r["review_status"] == "unreviewed" and r["kind"] == "proposal" and not any(ch.isdigit() for c in r["claims"] for ch in c["text"]) for r in rows)


def test_the_route_and_the_file_give_the_same_and_every_claim_leads_to_its_section(tmp_path: Path):
    build = with_briefs(tmp_path, *alternatives())
    assert not failed(build) & {NAMED, ONE_MARK}
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    body = get(Api(database), "/v1/change-alternatives")
    assert [r["id"] for r in body["data"]] == list(CHANGE_ALTERNATIVES) and body["statements"]["review_status"] == "unreviewed" and all(c in NORWEGIAN for c in body["caveats"])
    for row in body["data"]:
        assert row["mark"].startswith("Forslag fra KI (") and row["mark"].endswith("Ikke validert.") and row["for"] and row["against"]
        assert all(s["url"].startswith("https://") and s["section_number"] for side in ("for", "against") for c in row[side] for s in c["sections"])
    assert json.loads((tmp_path / "dist/data/change_alternatives.json").read_text("utf-8")) == body["data"]
    assert json.loads((tmp_path / "dist/data/build.json").read_text("utf-8"))["has_change_alternatives"] is True
    if NODE is not None:
        (answer,), _ = run_reader(tmp_path / "dist", [("/change-alternatives", {})])
        assert answer["ok"] and all(answer["body"][k] == body[k] for k in ("data", "build", "caveats", "caveats_nb", "provenance", "statements"))


def test_an_alternative_with_one_side_refused_is_left_out_whole(tmp_path: Path):
    rows = alternatives()
    next(r for r in rows if r["id"] == "change-alternative-money-against")["claims"][0]["citations"] = [{"citation": "Prøveloven § 99"}]
    database = load(with_briefs(tmp_path, *rows).write(tmp_path / "builds"), tmp_path / "served")
    assert [r["id"] for r in get(Api(database), "/v1/change-alternatives")["data"]] == [k for k in CHANGE_ALTERNATIVES if k != "money"]


def test_a_draft_no_page_would_find_and_two_marks_on_one_alternative_stop_the_build(tmp_path: Path):
    rows = alternatives()
    assert NAMED in failed(with_briefs(tmp_path / "name", *rows, {**rows[0], "id": "change-alternative-tax-for"}))
    assert NAMED in failed(with_briefs(tmp_path / "kind", {**rows[0], "kind": "summary"}, *rows[1:]))
    for start in ("background-way-", "notice-way-", "hazard-way-", "assignment-way-", "demand-way-", "firm-way-", "citizen-way-"):   # each workbench's own drafts, by name and by kind
        first = next(r for r in rows if r["id"].startswith(start))
        assert NAMED in failed(with_briefs(tmp_path / f"{start}name", *rows, {**first, "id": f"{start}tax-for"})), start
        assert NAMED in failed(with_briefs(tmp_path / f"{start}kind", *[{**r, "kind": "summary"} if r is first else r for r in rows])), start
    assert ONE_MARK in failed(with_briefs(tmp_path / "day", {**rows[0], "written_on": "2026-12-01"}, *rows[1:]))


def test_a_build_without_them_says_so(tmp_path: Path):
    database = load(with_briefs(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    status, body = Api(database).answer("GET", "/v1/change-alternatives", "")
    assert status == 404 and "no text on alternatives" in body["error"]["message"]
    status, body = Api(database).answer("GET", "/v1/background-texts", "")
    assert status == 404 and "no text for a background note" in body["error"]["message"]
    status, body = Api(database).answer("GET", "/v1/notice-texts", "")
    assert status == 404 and "no text for a notice" in body["error"]["message"]
    status, body = Api(database).answer("GET", "/v1/ministry-texts", "")
    assert status == 404 and "no text for a ministry's workbench" in body["error"]["message"]
    status, body = Api(database).answer("GET", "/v1/area-texts", "")
    assert status == 404 and "no text for the workbenches of businesses and citizens" in body["error"]["message"]
    export(database, tmp_path / "dist")
    assert not (tmp_path / "dist/data/change_alternatives.json").exists()


def test_the_texts_for_the_background_note_are_the_same_in_the_route_and_the_file(tmp_path: Path):
    build = with_briefs(tmp_path, *alternatives())
    assert not failed(build) & {NAMED, ONE_MARK, ONE_QUESTION}
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    body = get(Api(database), "/v1/background-texts")
    assert [r["id"] for r in body["data"]["ways"]] == list(BACKGROUND_WAYS) and [r["id"] for r in body["data"]["questions"]] == list(BACKGROUND_QUESTIONS)
    assert all(q["text"].endswith("?") and q["sections"] and q["mark"].startswith("Forslag fra KI (") and q["review_status"] == "unreviewed" for q in body["data"]["questions"])
    assert all(c in NORWEGIAN and c in NORWEGIAN_SHORT for c in body["caveats"])
    assert json.loads((tmp_path / "dist/data/background_texts.json").read_text("utf-8")) == body["data"]
    assert json.loads((tmp_path / "dist/data/build.json").read_text("utf-8"))["has_background_texts"] is True
    if NODE is not None:
        (answer,), _ = run_reader(tmp_path / "dist", [("/background-texts", {})])
        assert answer["ok"] and all(answer["body"][k] == body[k] for k in ("data", "build", "caveats", "caveats_nb", "provenance", "statements"))


def test_the_texts_for_the_notice_are_the_same_in_the_route_and_the_file(tmp_path: Path):
    database = load(with_briefs(tmp_path, *alternatives()).write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    body = get(Api(database), "/v1/notice-texts")
    assert [r["id"] for r in body["data"]["ways"]] == list(NOTICE_WAYS) and [r["id"] for r in body["data"]["questions"]] == list(NOTICE_QUESTIONS)
    assert all(q["text"].endswith("?") and q["sections"] and q["review_status"] == "unreviewed" for q in body["data"]["questions"]) and all(c in NORWEGIAN and c in NORWEGIAN_SHORT for c in body["caveats"])
    assert json.loads((tmp_path / "dist/data/notice_texts.json").read_text("utf-8")) == body["data"] and json.loads((tmp_path / "dist/data/build.json").read_text("utf-8"))["has_notice_texts"] is True
    if NODE is not None:
        (answer,), _ = run_reader(tmp_path / "dist", [("/notice-texts", {})])
        assert answer["ok"] and all(answer["body"][k] == body[k] for k in ("data", "build", "caveats", "caveats_nb", "provenance", "statements"))


def test_the_texts_for_the_hazard_map_are_the_same_in_the_route_and_the_file(tmp_path: Path):
    database = load(with_briefs(tmp_path, *alternatives()).write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    body = get(Api(database), "/v1/hazard-texts")
    assert [r["id"] for r in body["data"]["ways"]] == list(HAZARD_WAYS) and [r["id"] for r in body["data"]["questions"]] == list(HAZARD_QUESTIONS)
    assert all(w["for"] and w["against"] and w["mark"].startswith("Forslag fra KI (") for w in body["data"]["ways"]) and all(c in NORWEGIAN and c in NORWEGIAN_SHORT for c in body["caveats"])
    assert json.loads((tmp_path / "dist/data/hazard_texts.json").read_text("utf-8")) == body["data"] and json.loads((tmp_path / "dist/data/build.json").read_text("utf-8"))["has_hazard_texts"] is True
    if NODE is not None:
        (answer,), _ = run_reader(tmp_path / "dist", [("/hazard-texts", {})])
        assert answer["ok"] and all(answer["body"][k] == body[k] for k in ("data", "build", "caveats", "caveats_nb", "provenance", "statements"))


def test_the_texts_for_a_ministry_are_the_same_in_the_route_and_the_file(tmp_path: Path):
    database = load(with_briefs(tmp_path, *alternatives()).write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    body = get(Api(database), "/v1/ministry-texts")
    assert [r["id"] for r in body["data"]["findings"]] == list(ASSIGNMENT_WAYS) and [r["id"] for r in body["data"]["demands"]] == list(DEMAND_WAYS)
    assert all(c["sections"] for part in body["data"].values() for r in part for side in ("for", "against") for c in r[side]) and all(c in NORWEGIAN and c in NORWEGIAN_SHORT for c in body["caveats"])
    assert json.loads((tmp_path / "dist/data/ministry_texts.json").read_text("utf-8")) == body["data"] and json.loads((tmp_path / "dist/data/build.json").read_text("utf-8"))["has_ministry_texts"] is True
    if NODE is not None:
        (answer,), _ = run_reader(tmp_path / "dist", [("/ministry-texts", {})])
        assert answer["ok"] and all(answer["body"][k] == body[k] for k in ("data", "build", "caveats", "caveats_nb", "provenance", "statements"))


def test_the_texts_for_businesses_and_citizens_are_the_same_in_the_route_and_the_file(tmp_path: Path):
    database = load(with_briefs(tmp_path, *alternatives()).write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    body = get(Api(database), "/v1/area-texts")
    assert [r["id"] for r in body["data"]["firm"]] == list(FIRM_WAYS) and [r["id"] for r in body["data"]["citizen"]] == list(CITIZEN_WAYS)
    assert all(c["sections"] for part in body["data"].values() for r in part for side in ("for", "against") for c in r[side]) and all(c in NORWEGIAN and c in NORWEGIAN_SHORT for c in body["caveats"])
    assert json.loads((tmp_path / "dist/data/area_texts.json").read_text("utf-8")) == body["data"] and json.loads((tmp_path / "dist/data/build.json").read_text("utf-8"))["has_area_texts"] is True
    if NODE is not None:
        (answer,), _ = run_reader(tmp_path / "dist", [("/area-texts", {})])
        assert answer["ok"] and all(answer["body"][k] == body[k] for k in ("data", "build", "caveats", "caveats_nb", "provenance", "statements"))


def test_a_question_with_another_name_or_that_asks_nothing_stops_the_build(tmp_path: Path):
    rows = alternatives()
    one = next(r for r in rows if r["id"] == "background-question-cost")
    rest = [r for r in rows if r is not one]
    assert NAMED in failed(with_briefs(tmp_path / "name", *rows, {**one, "id": "background-question-party"}))
    assert ONE_QUESTION in failed(with_briefs(tmp_path / "said", *rest, {**one, "claims": [{**one["claims"][0], "text": "Prøvingen er dyr."}]}))


# --- alternatives written for one section (issue #202) ----------------------------------------------------------------------

FORM, PARTS = "model text: every draft of an alternative for one section says what, for or against, and which section, is a proposal, and names the text it was written from", "model text: the three parts of an alternative for one section have the same model and day"


def test_the_repository_has_two_alternatives_with_three_parts_for_fifty_sections_and_no_figure_in_them():
    rows = [r for r in map(json.loads, (ROOT / "core/publish/drafts/model_drafts.jsonl").read_text("utf-8").splitlines()) if r["id"].startswith(SECTION_WAY_ID)]
    of: dict[str, set[str]] = {}
    for r in rows:
        kind, side, key = r["id"].removeprefix(SECTION_WAY_ID).split("-", 2)
        of.setdefault(key, set()).add(f"{kind}-{side}")
    assert len(of) == 50 and all(len(v) == 6 and {x.split("-")[0] for x in v} < set(CHANGE_ALTERNATIVES) and all({f"{x.split('-')[0]}-{side}" for side in SECTION_WAY_SIDES} <= v for x in v) for v in of.values())
    assert all(r["review_status"] == "unreviewed" and r["kind"] == "proposal" and len(r["claims"]) == 1 and not any(ch.isdigit() for ch in r["claims"][0]["text"]) for r in rows)


def test_the_route_and_the_file_give_the_same_for_a_section_and_nothing_for_one_without(tmp_path: Path):
    build = with_briefs(tmp_path, *for_one_section())
    assert not failed(build) & {FORM, PARTS}
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    body, none = get(Api(database), f"/v1/sections/{S2}/change-alternatives"), get(Api(database), f"/v1/sections/{S1}/change-alternatives")
    assert [r["id"] for r in body["data"]] == ["change", "guidance"] and none["data"] == [] and body["statements"]["review_status"] == "unreviewed" and all(c in NORWEGIAN and c in NORWEGIAN_SHORT for c in body["caveats"])
    assert all(r["mark"].startswith("Forslag fra KI (") and all(c["sections"][0]["section_id"] == S2 for side in SECTION_WAY_SIDES for c in r[side]) for r in body["data"])
    assert json.loads((tmp_path / "dist/data/section_alternatives.json").read_text("utf-8")) == {S2: body["data"]} and json.loads((tmp_path / "dist/data/build.json").read_text("utf-8"))["has_section_alternatives"] is True
    if NODE is not None:
        answers, _ = run_reader(tmp_path / "dist", [(f"/sections/{S2}/change-alternatives", {}), (f"/sections/{S1}/change-alternatives", {})])
        assert all(a["ok"] and all(a["body"][k] == b[k] for k in ("data", "build", "caveats", "caveats_nb", "provenance", "statements")) for a, b in zip(answers, (body, none), strict=True))


def test_an_alternative_written_from_another_text_than_the_section_has_is_left_out_and_told_of(tmp_path: Path):
    rows = for_one_section()
    rows[0]["claims"][0]["citations"][0]["text_version"] = "0" * 64   # the section was changed after this was written
    build = with_briefs(tmp_path, *rows, {**rows[1], "id": "section-way-guidance-what-1999-01-01-1-p-7"})
    assert not failed(build) & {FORM, PARTS}
    assert {"id": rows[0]["id"], "reasons": ["section_changed_since_written"]} in build.notes["model_text"]["refused"] and build.notes["model_text"]["alternatives_for_a_section_not_here"] == ["1999-01-01-1-p-7"]
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    assert [r["id"] for r in get(Api(database), f"/v1/sections/{S2}/change-alternatives")["data"]] == ["change"]


def test_an_alternative_for_a_section_in_the_wrong_form_stops_the_build(tmp_path: Path):
    rows = for_one_section()
    bare = {**rows[0], "claims": [{**rows[0]["claims"][0], "citations": [{"section_id": S2}]}]}
    for n, wrong in enumerate(({**rows[0], "id": "section-way-tax-what-2001-01-01-1-p-2"}, {**rows[0], "kind": "summary"}, bare)):
        assert FORM in failed(with_briefs(tmp_path / str(n), wrong, *rows[1:]))
    assert PARTS in failed(with_briefs(tmp_path / "day", {**rows[0], "written_on": "2026-12-01"}, *rows[1:]))


def test_the_later_law_with_the_same_name_is_found_when_it_is_the_only_one_and_not_in_force(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(origin, "SMALLEST_SHARE", 0)   # the small Lovtidend knows only the first law
    def of(folder: str, *laws: tuple[str, str, str]) -> tuple:
        graph = small_graph()
        graph["nodes"] += [{"id": f"law:{number}", "type": "law", "title": "Lov om prøving", "short_title": name, "eli": f"https://lovdata.no/eli/{number}", "lov_id": number, "date_in_force_raw": raw} for number, name, raw in laws]
        database = load(make_build(tmp_path / folder, graph).write(tmp_path / folder / "builds"), tmp_path / folder / "served")
        path = f"/documents/{LAW}/later-law"
        body = get(Api(database), "/v1" + path)
        if NODE is not None:
            export(database, tmp_path / folder / "dist")
            (answer,), _ = run_reader(tmp_path / folder / "dist", [(path, {})])
            assert answer["ok"] and all(answer["body"][k] == body[k] for k in ("data", "build", "caveats", "caveats_nb"))
        assert all(c in NORWEGIAN and c in NORWEGIAN_SHORT for c in body["caveats"])
        return body["data"] and (body["data"]["id"], body["data"]["in_force_state"])
    waiting, name = "Kongen bestemmer", "Prøveloven – prl"
    assert of("one", ("2025-06-20-81", name, waiting)) == ("law:2025-06-20-81", "not_in_force")
    assert of("in_force", ("2025-06-20-81", name, "2025-07-01")) is None and of("older", ("1999-06-20-81", name, waiting)) is None
    assert of("other", ("2025-06-20-81", "Endringslov til prøveloven", waiting)) is None and of("two", ("2025-06-20-81", name, waiting), ("2026-06-20-8", name, waiting)) is None
