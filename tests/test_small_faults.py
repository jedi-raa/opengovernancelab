"""Small faults from the AI testers' test of the new interface on 29 December 2026 (issue #1328)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SITE = Path(__file__).resolve().parents[1] / "site"


def _file(name: str) -> str:
    return (SITE / name).read_text("utf-8")


def _cut(code: str, begins: str, ends: str) -> str:
    start = code.index(begins)
    return code[start: code.index(ends, start) + len(ends)]


def _run(script: str):
    if not shutil.which("node"):
        pytest.skip("no node")
    done = run_node(script)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_a_year_the_reader_has_set_stays_when_another_picture_has_it():
    kept = "const keptT = " + _cut(_file("tvilling/src/start.js"), "(was) => (A.clk", "nowT()),")[:-1] + ";"
    got = _run("""
const A = { clk: null }, S = { from: 2026, to: 2046 }, nowT = () => 2026;
""" + kept + """
const out = [keptT(2040)];
S.to = 2030; out.push(keptT(2040));
S.to = 2046; A.clk = "life"; out.push(keptT(2040));
console.log(JSON.stringify(out));""")
    assert got == [2040, 2026, 2026]
    pick = _file("tvilling/src/tidslinje.js")
    assert pick.index("const was = S.t;") < pick.index("setClock(clockOf());", pick.index("const was = S.t;")) < pick.index("S.t = keptT(was);")


def test_compare_says_which_figure_and_which_year_over_the_picture():
    words = _cut(_file("tvilling/src/folk.js"), "  const count = vis.length", "words);\n  else") + _cut(_file("tvilling/src/folk.js"), ' $("say").replaceChildren(el("b", {}, count)', ";\n")
    got = _run("""
let said; const $ = () => ({ replaceChildren: (...n) => (said = n.join("")) }), el = (tag, at, text) => text, nf = String;
const say = (mode, id) => {
  const vis = [1, 2], A = { id, rows: [1, 2, 3], measure: () => ({ name: "Andel over 80 år" }), yr: () => "2040" }, S = { t: 0 }, words = "Hver prikk er en kommune.";
""" + words + """
  return said;
};
console.log(JSON.stringify([say("swarm", "kommune"), say("swarm", "min"), say("bars", "kommune")]));""")
    assert got == ["Andel over 80 år, 20402 i utvalget. Hver prikk er en kommune.", "2 i utvalgetHver prikk er en kommune.", "2 i utvalgetHver prikk er en kommune."]


