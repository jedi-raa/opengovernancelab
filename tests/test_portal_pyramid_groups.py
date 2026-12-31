"""The groups of people and organisations round the pyramid (the owner, 26 December 2026): the gate, the route and the file, and what the page shows."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ogl_publish import groups
from ogl_publish.api import NORWEGIAN, NORWEGIAN_SHORT, PYRAMID_GROUPS_ARE, Api
from ogl_publish.export import export
from ogl_publish.ministry import LINES
from ogl_publish.steps import groups as step
from ogl_publish.store import load
from node_script import run_node
from test_accessibility_check import NODE
from test_kommune_brief import with_briefs
from test_portal_reader import run_reader
from test_publish import LAW, R1, S1, get

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "site/portal/src/pyramid_groups.js").read_text("utf-8")
PYRAMID = (ROOT / "site/portal/src/pyramid.js").read_text("utf-8")
WORDS = "Loven skal sikre prøving."
needs_node = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own code")


def tie(**change) -> dict:
    return {"id": "tie-prove", "kind": groups.KIND, "written_on": "2026-12-26", "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed",
            "about": LAW, "group_id": "pupils", "role": "receives", "section_id": S1, "quote": WORDS, **change}


def built(folder: Path, *ties: dict):
    build = with_briefs(folder, *ties)
    step.run(build, {})
    return build


def test_the_route_and_the_file_carry_the_tie_with_its_words_and_its_mark(tmp_path: Path):
    (tmp_path / "first").mkdir()
    service = built(tmp_path / "first").rows("service_type")[0]
    build = built(tmp_path, tie(), tie(id="tie-service", about=service["id"], section_id=None, quote=groups.plain(service["recipients"])))
    assert {c["check"]: c["passed"] for c in build.checks}[step.MARKING] is True and build.notes[groups.KIND]["shown"] == 2
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    body = get(Api(database), "/v1/pyramid")
    found, nodes = body["data"]["groups"], body["data"]["nodes"]
    at = {nodes[t[1]]["id"]: t for t in found["ties"]}
    pupils = [g["id"] for g in found["list"]].index("pupils")
    assert at[LAW] == [pupils, at[LAW][1], groups.ROLES.index("receives"), S1, "1", WORDS] and at[service["id"]][3:5] == [None, None]
    assert found["laws_read"] == 1 and found["marks"] == ["Lest av KI (Prøvemodell 1, 2026-12-26). Ikke validert."] and found["review_status"] == "unreviewed"
    assert PYRAMID_GROUPS_ARE in body["caveats"] and PYRAMID_GROUPS_ARE in NORWEGIAN and PYRAMID_GROUPS_ARE in NORWEGIAN_SHORT
    assert json.loads((tmp_path / "dist/data/pyramid.json").read_text("utf-8"))["groups"] == found
    if NODE is not None:
        (answer,), _ = run_reader(tmp_path / "dist", [("/pyramid", {})])
        assert answer["ok"] and all(answer["body"][k] == body[k] for k in ("data", "caveats", "caveats_nb", "provenance", "statements"))


def test_a_build_without_ties_has_no_groups(tmp_path: Path):
    body = get(Api(load(built(tmp_path).write(tmp_path / "builds"), tmp_path / "served")), "/v1/pyramid")
    assert body["data"]["groups"] is None and PYRAMID_GROUPS_ARE not in body["caveats"]


@pytest.mark.parametrize(("change", "reason"), [
    ({"quote": "Loven gir alle prøving."}, "words_not_there"), ({"quote": " "}, "tie_not_read"), ({"score": 5}, "tie_not_read"), ({"group_id": "voters"}, "group_not_known"),
    ({"role": "harmed"}, "role_not_known"), ({"section_id": R1}, "section_not_in_the_law"), ({"section_id": None}, "section_not_in_the_law"), ({"about": "law:nowhere"}, "not_in_build")])
def test_a_tie_whose_words_are_not_there_is_left_out(tmp_path: Path, change: dict, reason: str):
    build = built(tmp_path, tie(**change))
    assert not build.rows(groups.KIND) and reason in build.notes[groups.KIND]["refused"][0]["reasons"]


def test_a_service_gives_something_or_checks_the_group_and_names_no_section():
    assert groups.check(tie(about="s", section_id=None, quote="Barn"), {}, {}, {"s": "Barn fra ett år"}) == []
    assert groups.check(tie(about="s", section_id=None, quote="Barn", role="regulated"), {}, {}, {"s": "Barn fra ett år"}) == []
    assert groups.check(tie(about="s", quote="Barn"), {}, {}, {"s": "Barn fra ett år"}) == ["a_service_has_no_section"]


def test_a_repealed_section_carries_no_tie():
    assert groups.check(tie(), {LAW: {}}, {S1: {"document_id": LAW, "status": "repealed", "text": WORDS}}, {}) == ["section_repealed"]


@pytest.mark.parametrize("change", [{"review_status": "reviewed"}, {"generated_by": {"model": "", "version": "1"}}])
def test_a_tie_without_its_mark_stops_the_build(tmp_path: Path, change: dict):
    build = built(tmp_path, tie(**change))
    assert not build.rows(groups.KIND) and any(not c["passed"] for c in build.checks if c["check"].startswith("group ties"))


def test_the_counts_are_figures_the_ministries_pages_already_show():
    known = {line["id"] for line in LINES} | {groups.KOMMUNER}
    assert {c for g in groups.GROUPS for c in g["counts"]} <= known and len(groups.IDS) == len(groups.GROUPS)


def test_the_ties_in_the_repository_are_whole_and_each_stands_once():
    ties = [d for d in map(json.loads, (ROOT / "core/publish/drafts/model_drafts.jsonl").read_text("utf-8").splitlines()) if d["kind"] == groups.KIND]
    assert ties and all(set(t) == groups.FIELDS and t["group_id"] in groups.IDS and t["role"] in groups.ROLES and t["review_status"] == "unreviewed" for t in ties)
    assert len({(t["about"], t["group_id"], t["role"]) for t in ties}) == len(ties) == len({t["id"] for t in ties})


@needs_node
def test_a_law_says_whom_it_is_about_in_words_and_with_the_mark():
    found = {"list": [{"name": "Elever"}, {"name": "Kommuner"}], "marks": ["Lest av KI. Ikke validert."], "ties": [[0, 0, 1, "s", "1", "Elever har rett"], [1, 0, 0, "s", "2", "Kommunen skal"]]}
    code = JS + f"""const el = (tag, more, ...kids) => kids.flat(9).filter(k => k != null).join(""), enc = String, sectionLabel = n => "§ " + n, notReviewed = () => "Ikke validert";
      const nodes = [{{ id: "l", t: "law", i: 0 }}, {{ id: "m", t: "law", i: 1 }}]; pyramidGroups.read({json.dumps(found)}, nodes);
      console.log(JSON.stringify([pyramidGroups.who(nodes[0]), pyramidGroups.who(nodes[1])])); pyramidGroups.read(null, nodes); console.log(JSON.stringify(pyramidGroups.who(nodes[0])));"""
    said, none = map(json.loads, run_node(code, check=True).stdout.splitlines())
    assert "Elever: får en rett, en tjeneste eller penger." in said[0] and "Kommuner: får plikter eller grenser." in said[0]
    assert "Lest av KI. Ikke validert." in said[0] and "Listen er ikke komplett." in said[0] and said[1] is None and none is None


def test_the_groups_are_not_drawn_and_have_no_button():
    """The owner on 27 December 2026: "remove grupper, its redundant now". What a law says of a group stays in the law's own text."""
    page = "".join((ROOT / "site/portal/src" / name).read_text("utf-8") for name in ("explore.js", "twin_links.js")) + PYRAMID
    assert "Grupper" not in page and "xp-pgroups" not in page and "data-pg" not in page + JS and "gruppe:" not in page
    assert "pyramidGroups.who(n)" in PYRAMID and "striped" in JS   # duty and right do not rest on colour alone
