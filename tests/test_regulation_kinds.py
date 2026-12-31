"""Issue #570: a count of "forskrifter" says what it counts. Lovdata's pack of regulations holds delegations, instructions and Storting decisions too."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from ogl_publish import plainpages
from ogl_publish.export import export
from ogl_publish.store import load

from node_script import run_node
from test_publish import REG, make_build, small_graph
from test_rundskriv_comments_portal import needs_node

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site" / "portal"
# small_graph's one regulation has no dokid; these have one of each prefix, and one prefix that is none of the four.
MORE = {"SF": 2, "DEL": 3, "INS": 1, "STV": 1, "XYZ": 1}


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> Path:
    tmp = tmp_path_factory.mktemp("kinds")
    graph = small_graph()
    for prefix, n in MORE.items():
        for i in range(n):
            lov_id = f"2004-01-01-{len(graph['nodes'])}"
            graph["nodes"].append({"id": f"forskrift:{lov_id}", "type": "forskrift", "title": f"Prøve {prefix} {i}", "lov_id": lov_id,
                                   "eli": f"https://lovdata.no/eli/forskrift/{lov_id}", "dokid": f"{prefix}/forskrift/{lov_id}"})
    export(load(make_build(tmp, graph).write(tmp / "builds"), tmp / "served"), tmp / "dist", SITE, site_url="https://example.org/")
    return tmp / "dist"


def test_the_build_counts_each_kind_and_they_add_up_to_the_documents_listed(built):
    held = json.loads((built / "data" / "build.json").read_text("utf-8"))["notes"]["law_graph"]["regulations_by_dokid"]
    assert held == {"": 1, **MORE}
    documents = json.loads((built / "data" / "documents.json").read_text("utf-8"))
    assert sum(held.values()) == sum(d[1] == "forskrift" for d in documents) and any(d[0] == REG for d in documents)


def test_the_plain_page_names_each_kind(built):
    page = (built / "les" / "forskrifter.html").read_text("utf-8")
    assert ("9 dokumenter i Lovdatas åpne fil for sentrale forskrifter: 2 forskrifter, 3 delegeringer og ikraftsettinger, 1 instruks eller lignende, "
            "1 stortingsvedtak, 1 dokument uten dokumentnummer fra Lovdata og 1 dokument merket XYZ i Lovdatas dokumentnummer.") in page
    assert not re.search(r"\d forskrifter i Lovdatas", page)


def test_the_four_are_given_when_one_has_none():
    assert plainpages.regulation_kinds({"SF": 1}) == "1 forskrift, 0 delegeringer og ikraftsettinger, 0 instrukser og lignende og 0 stortingsvedtak"


@needs_node
def test_the_portal_says_the_same_words_as_the_plain_page():
    core = (SITE / "src" / "core.js").read_text("utf-8")
    start = core.index("const REGULATION_KINDS")
    code = core[start:core.index("\n}\n", start) + 3]
    held = {"": 1, "SF": 3630, **{k: v for k, v in MORE.items() if k != "SF"}}
    script = ("const number = n => new Intl.NumberFormat('nb-NO').format(n);\n" + code +
              f"console.log(JSON.stringify([documentsByKind(4418, {{law_graph: {{regulations_by_dokid: {json.dumps(held)}}}}}), documentsByKind(5, {{}}), REGULATIONS_HOLD]))")
    said, unsaid, hold = json.loads(run_node(script, check=True).stdout)
    laws = 4418 - sum(held.values())
    assert said.replace("\xa0", " ") == f"{laws} lover, " + plainpages.regulation_kinds(held).replace("\xa0", " ")
    assert unsaid is None and hold == plainpages.REGULATIONS_HOLD


@needs_node
def test_a_ministry_with_no_storting_decision_is_not_said_to_have_one():
    """One ministry's count: the note says what the file holds, and never that this ministry's count holds each kind (most have no STV)."""
    core, lists = ((SITE / "src" / name).read_text("utf-8") for name in ("core.js", "lists.js"))
    hold = core[core.index("const REGULATIONS_HOLD"):].split("\n", 1)[0]
    start = lists.index("const laterFound")   # ministryLaws and the helpers over it
    code = lists[start:lists.index("\n}\n", lists.index("function ministryLaws(")) + 3]
    m = {"laws": 1, "regulations": 1, "law_duty_candidates": None, "documents": []}
    script = ("const number = String, el = (tag, attrs, ...kids) => kids.flat(9).join('');\n" + hold + "\n" + code +
              f"console.log(ministryLaws({json.dumps(m)}, 'Kunnskapsdepartementet')[0])")
    said = run_node(script, check=True).stdout.strip()
    assert said == "1 lov og 1 sentral forskrift. " + plainpages.REGULATIONS_HOLD
    assert "telles her som alle dokumenter i Lovdatas fil" in said and "Den fila har også" in said and "teller også" not in said
