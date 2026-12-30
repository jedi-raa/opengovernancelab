"""What readers met first on the page on 29 December 2026: the opening play held the answers back (#1298), money lost its first digits (#1311), and nothing said what the page is (#1325)."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SITE = Path(__file__).resolve().parents[1] / "site" / "tvilling"
SRC = SITE / "src"


def _file(name: str) -> str:
    return (SRC / name).read_text("utf-8")


def _function(name: str, head: str) -> str:
    code = _file(name)
    return code[code.index(head): code.index("\n}\n", code.index(head)) + 3]


def _run(script: str):
    if not shutil.which("node"):
        pytest.skip("no node")
    done = run_node(script)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_one_who_begins_to_ask_ends_the_play_at_the_last_day():
    got = _run("""
let playing = true, held = false, marks = 0; const S = { t: 4, to: 9, tf: 3 }, mark = () => marks++; let A = {}; const out = [];
""" + _function("tabell.js", "function playOut() {") + """
playOut(); out.push([playing, held, S.t, S.tf, marks]);
S.t = 5; playOut(); out.push([S.t, marks]);
A = { clk: "work" }; playing = true; playOut(); out.push([playing, S.t]);
console.log(JSON.stringify(out));""")
    assert got[0] == [False, True, 9, None, 1]
    assert got[1] == [5, 1], "a day the reader has chosen stays"
    assert got[2] == [False, 5], "a surface whose clock is not a day is stopped where it is"


def test_the_search_the_period_and_a_suggestion_all_end_the_play_before_they_ask():
    code = _file("tabell.js")
    assert re.search(r"oninput: \(e\) => \{\s*playOut\(\);\s*S\.q = ", code)
    assert re.search(r"onclick: \(\) => \{\s*playOut\(\);\s*S\.only = ", code)
    follow = _function("forslag.js", "function follow(list) {")
    assert follow.index("playOut();") < follow.index("apply();")
    assert '$("foc").scrollIntoView' in follow[follow.index("apply();"):], "on a phone the table stands below the screen"


def test_only_the_numbers_over_the_pyramid_change_while_it_plays():
    """The line had a button in it that was made anew three times a second: neither a click nor the Tab key could reach it."""
    code = _function("pyramide.js", "function coneKey() {")
    early = code[: code.index('$("say").replaceChildren(')]
    assert "b.textContent = n[i]" in early and "return;" in early[early.index("b.textContent"):]
    assert '$("now").setAttribute("aria-live", playing ? "off" : "polite")' in _file("tidslinje.js")


def test_a_figure_that_has_no_room_is_left_out_and_never_cut():
    code = _file("pyramide.js")
    begins = code.index("fit = (z) => {")
    fit = code[begins: code.index("\n          },", begins) + 12]
    got = _run("""
const g = { font: "", measureText: (t) => ({ width: t.length * 7 }) }, W = 900, side = "in", b4 = 1, x = { a: [2] }, k = 0, pctW = () => " (+22,9 %)", now = "596", t2 = "485 → 596 mrd. (+22,9 %)";
const out = [200, 150, 70, 30, 9].map((X) => { let """ + fit.rstrip().rstrip(",") + """; return fit(14); });
console.log(JSON.stringify(out));""")
    assert got == ["485 → 596 mrd. (+22,9 %)", "596 mrd. (+22,9 %)", "596 mrd.", "596", ""]
    assert "t: t2, x: X" not in code, "no figure is drawn before it is measured"


def test_a_number_partly_under_the_last_column_is_not_shown():
    """25,9 read as 25 (#1311)."""
    got = _run("""
const box = (l, r, num) => ({ cls: new Set(num ? ["num"] : []), getBoundingClientRect: () => ({ left: l, right: r }), get classList() { return { contains: (c) => this.cls.has(c), add: (c) => this.cls.add(c), remove: (c) => this.cls.delete(c) } } });
let innerWidth = 1440;
const head = [box(0, 300), box(300, 400, 1), box(400, 500, 1), box(460, 552)], row = head.map(() => box(0, 0)), seen = new Set(),
  R = { scrollLeft: 0, clientWidth: 552, scrollWidth: 592, classList: { toggle: (c, on) => (on ? seen.add(c) : seen.delete(c)) },
    querySelectorAll: (q) => (q === ".cut" ? [...head, ...row].filter((c) => c.cls.has("cut")) : q === "tr" ? [{ children: head }, { children: row }] : head) },
  $ = () => R, look = () => [row.map((c) => c.cls.has("cut")), seen.has("more")], out = [];
""" + _function("tabell.js", "function half() {") + """
half(); out.push(look());
R.scrollLeft = 40; half(); out.push(look());
R.scrollLeft = 0; innerWidth = 390; half(); out.push(look());
console.log(JSON.stringify(out));""")
    none = [False] * 4
    assert got == [[[False, False, True, False], True], [none, False], [none, False]], "whole at the end of the table, and on a phone, where nothing stands still"
    code = _file("tabell.js")
    assert code.count("half();") >= 2 and 'new ResizeObserver(cols2).observe($("rows"))' in code


def test_every_surface_says_in_sight_what_the_page_is():
    page = _file("page.html")
    line = page[page.index('<p id="beta">'): page.index("</p>", page.index('<p id="beta">'))]
    assert "Betaversjon. Privat initiativ, ikke en offentlig tjeneste." in line
    before = page[: page.index('<p id="beta">')]
    assert before.count("<dialog") == before.count("</dialog>"), "in the page, not in a window that is closed"
    assert '$("betam").onclick = () => omOpen();' in _file("om.js")
    css = "".join(p.read_text("utf-8") for p in SRC.glob("*.css"))
    assert not re.search(r"#beta[^{}]*\{[^}]*display:\s*none", css)
