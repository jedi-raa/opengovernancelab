"""The owner on 29 December 2026: every surface lands on the picture that serves what it is for, and the table under it shows the same."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"


def _file(name: str) -> str:
    return (SRC / name).read_text("utf-8")


def _landing(surface: str) -> str:
    """The first question of a surface, which is the one it opens with."""
    code = _file("sporsmal.js")
    start = re.search(rf"^  {surface}: \[$", code, re.M).end()
    return code[start: code.index("\n    },", start)]


def test_one_who_comes_from_another_surface_gets_the_picture_of_this_one():
    code = _file("tilstand.js")
    opened = code[code.index("function open(id, clean)"): code.index("function rail()")]
    assert "lands = !clean && open.seen && open.at !== A.id && !putView.hold && !open.keep;" in opened, "a saved or shared view, and a reload, keep what was there"
    assert "let k = clean || lands ? null : was;" in opened
    narrowed = code[code.index("function narrow("): code.index("function sorted()")]
    assert re.search(r"^  wake\(\);", narrowed, re.M), "what was drawn for the surface before goes at once"


def test_the_first_column_the_table_is_sorted_by_is_what_the_picture_shows():
    shown = {"kommune": ("Kart", "80+ i 2026"), "tjenester": ("Område", "Regler"), "lover": ("Flater", "Står under"), "lovendringer": ("Departement", "Dag"), "skjemaer": ("Tid", "Timer i året"),
             "departement": ("Penger", "Budsjett {Y}")}
    for surface, (view, sort) in shown.items():
        first = _landing(surface)
        assert f'view: "{view}"' in first and f'sort: "{sort}"' in first, surface
        assert "cols: [" not in first or f'"{sort}"' in first[first.index("cols: ["):], f"{surface}: the column it is sorted by is shown"
    assert "sel && sel.q ? sel : vis[0]," in _file("flere-valg.js"), "Lovlab opens the rule that stands first in the table"


def test_every_row_in_lovlab_with_what_ai_thinks_says_that_nobody_has_checked_it():
    assert """cut(r.eff, 120) + (/KI mener/.test(r.eff) ? " Ikke validert." : "")""" in _file("strommer.js")


def test_the_groups_can_be_drawn_before_anything_in_them_has_changed():
    """The first group has the number 0, and was taken for a row (issue #1295): the picture stopped at the start of the period, and the groups after it were not drawn."""
    if not shutil.which("node"):
        pytest.skip("no node")
    code = _file("flere-valg.js")
    done = run_node("""
const drawn = new Set(), g = new Proxy({}, { get: (t, k) => k in t ? t[k] : k === "fillText" ? (w) => drawn.add(w) : k === "createLinearGradient" ? () => ({ addColorStop() {} }) : k === "measureText" ? () => ({ width: 9 }) : () => {}, set: (t, k, v) => ((t[k] = v), true) });
const A = { id: "tvillingen", kinds: [["Lov", "law"], ["Forskrift", "reg"]] }, S = { t: 1, from: 1, to: 9 }, C = { law: "rgb(1, 2, 3)", reg: "rgb(1, 2, 3)" }, W = 900, H = 500, sel = null, hot = null;
const vis = [0, 0, 1].map((kind, i) => ({ id: "r" + i, kind, hits: [5], size: 1, name: "n" })), nf = String, bY = (w) => w, el = () => ({}), $ = () => ({ replaceChildren() {} }), rgba = () => "", moneyOnly = () => false,
  lit = (r) => r.hits.some((h) => h <= S.t), squares = (L) => L.map((o, i) => ({ o, x: i * 300, y: 64, w: 300, h: 300 })), toward = (k, v) => v, write = (w) => drawn.add(w), growth = () => 0, clamp = (v) => v, lines2 = (w) => [w];
let tiles = [], labels = [], hitsX = [];
""" + code[code.index("function drawTree() {"): code.index("\n}\n") + 3] + """
drawTree();
console.log(JSON.stringify([...drawn]));""")
    assert done.returncode == 0, done.stderr[-700:]
    assert {"Lov", "Forskrift"} <= set(json.loads(done.stdout))
