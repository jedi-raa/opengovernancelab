"""The services in one picture on "Tjenester" (issue #943): one dot for each service, in one of twelve classes, by who gives it."""

from __future__ import annotations

import json
import math
from itertools import combinations
from pathlib import Path

import pytest

from test_rundskriv_comments_portal import needs_node, render, text

ROOT = Path(__file__).resolve().parents[1]
DRAFTS = ROOT / "core" / "publish" / "drafts" / "service_types.jsonl"
pytestmark = needs_node


def run(code: str, *given):
    return json.loads(text(render(f"((...given) => el('p', {{}}, JSON.stringify(({code})(...given))))", {"__args": list(given)})))


def listed() -> list[dict]:
    """The services the drafts put in a field, as the page gets them: what places a dot, and no more."""
    lines = [json.loads(x) for x in DRAFTS.read_text("utf-8").splitlines() if x.strip()]
    level = {x["id"].replace("service-type-", "service_type:"): x["level"] for x in lines if x["kind"] == "service_type"}
    rows = [{"id": s, "level": level.get(s, "kommune"), "field": x["field_nb"]} for x in lines if x["kind"] == "service_type_field" for s in x["service_types"]]
    rows += [{"id": x["service_type"], "level": x.get("level") or "kommune", "field": x["field_nb"]} for x in lines if x["kind"] == "kommune_service" and x["reading"] == "own"]
    return rows + [{"id": x["service_type"], "level": "stat", "field": x["field_nb"]} for x in lines if x["kind"] == "state_service" and x["reading"] == "own"]


def test_every_field_of_the_list_is_in_one_class():
    """A field nobody has placed would put its services under "Andre tjenester", where few look."""
    held = [field for *_, fields in run("() => SERVICE_CLASSES") for field in fields]
    assert len(held) == len(set(held)) and set(held) == {r["field"] for r in listed()}
    assert run("t => serviceClass(t)", {"field": "Et nytt område"}) == "andre" == run("t => serviceClass(t)", {"field": None})
    assert len(run("rows => classesOf(rows)", listed())) == 12 and len(run("rows => classesOf(rows)", [{"field": None}])) == 13


def test_a_service_two_of_them_give_is_counted_with_both_and_drawn_once():
    rows = [{"id": "a", "level": "kommune og fylkeskommune", "field": "Barnehage"}, {"id": "b", "level": "stat", "field": "Barnehage"}, {"id": "c", "level": "fylkeskommune", "field": "Barnehage"}]
    assert run("rows => givenBy(rows)", rows) == "kommunen 1 · fylkeskommunen 2 · staten 1"
    assert run("rows => rows.map(serviceRing)", rows) == [0, 2, 1]


@pytest.mark.parametrize("way", ["wheel", "table"])
def test_each_service_has_one_dot_of_its_own(way):
    rows = listed()
    spots, r, high = run(f"rows => {{ const w = servicePicture.{way}(rows); return [[...w.spots], w.r, w.high]; }}", rows)
    assert len(rows) > 500 and [i for i, _ in spots] and {i for i, _ in spots} == {x["id"] for x in rows} and len(spots) == len(rows)
    assert min(math.dist(a, b) for (_, a), (_, b) in combinations(spots, 2)) >= 2 * r
    assert all(r <= x <= 500 - r and r <= y <= high - r for _, (x, y) in spots) and r > 2


def test_the_wheel_has_the_kommune_nearest_and_the_state_outermost():
    rows = listed()
    spots, rings = run("rows => { const w = servicePicture.wheel(rows); return [[...w.spots], w.rings]; }", rows)
    ring = dict(zip([r["id"] for r in rows], run("rows => rows.map(serviceRing)", rows)))
    far = {w: [math.dist((250, 212), spot) for i, spot in spots if ring[i] == w] for w in (0, 1, 2)}
    assert max(far[0]) < rings[0] < min(far[1]) and max(far[1]) < rings[1] < min(far[2]) and max(far[2]) < rings[2]


def test_a_build_with_few_services_or_none_from_the_state_is_drawn_too():
    for rows in ([], [{"id": "a", "level": "kommune", "field": "Barnehage"}], [r for r in listed() if r["level"] != "stat"]):
        assert run("rows => servicePicture.wheel(rows).spots.size + servicePicture.table(rows).spots.size", rows) == 2 * len(rows)


def test_the_page_says_that_the_list_is_not_complete_and_what_the_number_does_not_say():
    page = (ROOT / "site/portal/src/services.js").read_text("utf-8")
    assert all(w in page for w in ("Den er ikke fullstendig, ", "og staten har mange flere tjenester enn disse, ", "så antallet sier ikke hvem som gjør mest."))
    assert all(w in page for w in ("er sortert i ", " er fra staten, og er ikke sortert i områder ennå. ", 'api("/state-services")'))   # the rest is counted, and never drawn as a class of its own
    assert "Vi har ikke funnet en paragraf for den ennå." in (ROOT / "site/portal/src/services_picture.js").read_text("utf-8")


def test_the_areas_can_be_chosen_with_the_keyboard():
    ids = ["utdanning", "helse", "familie"]
    key = lambda name, chosen=None, one=None: run("x => servicePicture.areaKey(x.key, x.ids, x.chosen, x.one)", {"key": name, "ids": ids, "chosen": chosen, "one": one})  # noqa: E731
    assert key("Enter", one={"field": "Helse og sykdom"}) == "helse" == key(" ", one={"field": "Helse og sykdom"}) and key("Enter") == "utdanning"
    assert key("Enter", chosen="familie") == "familie"   # chosen again, which lets go of it
    assert [key("PageDown"), key("PageDown", "utdanning"), key("PageDown", "familie"), key("PageUp"), key("PageUp", "helse")] == ["utdanning", "helse", "utdanning", "familie", "utdanning"]
    assert key("ArrowRight") is None and key("Tab") is None


def test_the_picture_itself_says_that_ai_made_it_and_nobody_has_checked_it():
    row = {"id": "a", "label": "Barnehageplass", "level": "kommune", "field": "Barnehage", "legal_basis": [], "purpose": "En plass.", "state": None}
    words = text(render("(rows => servicePicture.draw(rows, () => {}).node)", {"__args": [[row]]}))
    assert "Laget av KI" in words and "Ikke validert" in words


def test_no_heading_over_the_table_runs_into_the_next():
    heads, columns = run("rows => [servicePicture.HEADS, servicePicture.table(rows).columns]", listed())
    room = [b[0] - a[0] for a, b in zip(columns, [*columns[1:], [500, 0]])]
    row, step = run("() => [servicePicture.HEAD_ROW, servicePicture.HEAD_LINE]")
    assert row - 9 - (max(map(len, heads)) - 1) * step >= 14 and step >= 17   # the tallest letters at 18 px are 14 high, and a line of small letters under them needs 17
    assert all(len(line) * 10 < wide for lines, wide in zip(heads, room) for line in lines) and len(heads) == len(columns)   # a letter is under ten wide
