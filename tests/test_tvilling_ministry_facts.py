"""A ministry's page shows what Riksrevisjonen has pointed out, every report, and what the money goes to, from the start (issue #1312, n-stat-3).

They were drawn only into the details column, which is hidden until a row is chosen, and stopped at five reports.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"


def _function(file: str, name: str) -> str:
    text = (SRC / file).read_text("utf-8")
    start = text.index(f"function {name}(")
    return text[start: text.index("\n}\n", start) + 3]


def test_every_report_and_the_budget_are_drawn():
    if not shutil.which("node"):
        pytest.skip("no node")
    reports = [[f"Rapport {n}", f"https://www.stortinget.no/dok3-{n}", "Funn."] for n in range(8)]
    m = {"a": reports, "g": [["operations", 90, 100], ["investment", 10, 0], ["transfers_to_kommuner", 1, 2]], "ap": {"loans_and_capital": {"now": 5}, "oil_fund": {"now": 0}}}
    program = ("const el = (tag, at, ...kids) => ({tag, kids: kids.flat()}), out = (url, words) => ({tag: 'a', url, words}), bn2 = (n) => String(n), grewBy = (a, b) => a + '>' + b;\n"
               + _function("flere-valg.js", "deptFacts") + f"\nconst m = {json.dumps(m)};\nconsole.log(JSON.stringify([deptFacts(m), m.g]));")
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    drawn, g = json.loads(done.stdout)
    assert [d["kids"][0] for d in drawn if d["tag"] == "h3"] == ["Dette har Riksrevisjonen pekt på", "Hva pengene går til"]
    assert [li["kids"][0]["url"] for li in drawn[1]["kids"]] == [r[1] for r in reports]   # all eight, not the first five
    assert len(drawn[3]["kids"]) == 2 and g[0][0] == "operations"   # an amount of nought is left out, and the ministry's own list keeps its order
    assert drawn[4]["kids"] == ["Lån og kapital er ikke med i summene."]


def test_the_lists_stand_in_the_rail_and_are_filled_when_a_page_opens():
    page = (SRC / "page.html").read_text("utf-8")
    rail = page[page.index('<aside id="rail"'): page.index("</aside>", page.index('<aside id="rail"'))]
    assert '<section id="dfa" hidden></section>' in rail and rail.index('id="act"') < rail.index('id="dfa"')   # under the summary and AI's proposals
    opened = _function("tilstand.js", "open")
    assert '$("dfa").hidden = !A.dept?.m;' in opened and "deptFacts(A.dept.m)" in opened
    assert not re.search(r"#dfa[^{]*\{[^}]*display:\s*none", "".join(p.read_text("utf-8") for p in SRC.glob("*.css")))


def test_what_a_sentence_by_ki_rests_on_is_drawn_beside_it():
    """The figure and its source stand one press away, for the sentence at the top and for each suggestion (issue #1367). Data without them draws nothing."""
    if not shutil.which("node"):
        pytest.skip("no node")
    held = [["Elever: 621 708 i 2025.", "Forvaltningstvilling Norge", "Regnestykke", "https://a.example"], ["Funnet.", "Riksrevisjonen", "Riksrevisjonen 3:1", "https://b.example"]]
    done = run_node("const el = (t, a, ...k) => ({t, k: k.flat(3).filter((x) => x != null)}), nf = String, langOf = () => null, out = (u, w) => ({t: 'a', u, w});" + _function("forslag.js", "restsOn")
                    + f"console.log(JSON.stringify([restsOn({json.dumps(held)}), restsOn([]), restsOn(undefined)]));")
    assert done.returncode == 0, done.stderr[-800:]
    drawn, none, older = json.loads(done.stdout)
    assert none is None and older is None and "Bygger på 2 opplysninger" in "".join(drawn["k"][0]["k"])
    assert [li["k"][2] for li in drawn["k"][1]["k"]] == [{"t": "a", "u": "https://a.example", "w": "Forvaltningstvilling Norge: Regnestykke"}, {"t": "a", "u": "https://b.example", "w": "Riksrevisjonen 3:1"}]
    code = {n: (SRC / n).read_text("utf-8") for n in ("tilstand.js", "forslag.js", "strommer.js")}
    assert "restsOn(A.leadOn)" in code["tilstand.js"] and "restsOn(a.on)" in code["forslag.js"] and "leadOn: m.hs" in code["strommer.js"] and "on: q[5]" in code["strommer.js"]
