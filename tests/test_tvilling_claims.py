"""Issue #1307: the KI-hypoteser on Tvillingen say only what the data holds. The page's own functions are run in Node."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
FLATER = (SRC / "flater.js").read_text("utf-8")


def _between(code: str, begins: str, ends: str) -> str:
    return code[code.index(begins): code.index(ends, code.index(begins))]


HELPERS = _between(FLATER, '/* "Hvorfor se på denne"', "/* The ministry of an EU rule")
# the page's own rule for 30 years, which both counts build on
BORN = _between((SRC / "roller.js").read_text("utf-8"), "const bornOf =", "  NODAY =").rstrip().rstrip(",") + ";"

FRAME = """
const num = (x) => Date.parse(x) / 864e5, asShown = (t) => t;
const nf = (n) => String(n), OLD = num("1997-01-01"), NY = 500, iso = (t) => (t === OLD ? "1997-01-01" : "?"), NYW = () => "1. januar 2027",
  out = (u, w) => ({ a: u, w });
let A = { rows: [], actions: [] };
const actOf = (a) => A.rows.filter(a.rows);
const DATA = {
  docs: [["Gammel", 1, 0, 50, "1950-01-01-1"], ["Uten endring", 1, 0, null, "1927-05-20-3729"], ["Ny uten endring", 1, 0, null, "2001-01-01-1"],
         ["Endres", 0, 0, 300, "2005-01-01-1"], ["Begynner", 0, 0, null, "2025-04-25-12"], ["Begge", 1, 0, 20000, "2010-01-01-1"]],
  coming: [[500, 3, "a", ["change"]], [500, 4, "b", ["starts"]], [500, 5, "c", ["starts"]], [500, 5, "d", ["repeal"]], [600, 4, "e", ["change"]]],
  eu: [["Forordning (EU) 2024/1", "amending X", 10, "https://eur-lex.europa.eu/1", [3], 1], ["Direktiv (EU) 2024/2", "amending Y", 11, "https://eur-lex.europa.eu/2", [3, 5], 0]],
};
const rowOf = (d, i) => ({ id: "d" + i, i, kind: d[1], changed: d[3] });
%s
%s
const text = (w) => (w || []).map((x) => (typeof x === "string" ? x : x.w + " <" + x.a + ">")).join("");
const say = {};
%s
console.log(JSON.stringify(say));
"""


def _run(steps: str) -> dict:
    if not shutil.which("node"):
        pytest.skip("node is not here")
    done = run_node(FRAME % (BORN, HELPERS, steps))
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_a_regulation_with_no_change_in_the_data_is_named_beside_the_old_ones_and_not_among_them():
    got = _run("""
A.rows = DATA.docs.map(rowOf);
const L = A.rows.filter(isOld);
say.n = L.map((r) => r.i); say.name = oldName(L.length); say.fact = oldFact(L.length); say.of = oldFact(L.length, 4);
""")
    assert got["n"] == [0], "1927-05-20-3729 has no change day and is not in the first number"
    assert got["name"] == "1 forskrift ble sist endret før 1997"
    assert got["fact"] == ("1 forskrift ble sist endret før 1997. 1 annen er laget før 1997, men dataene viser ingen endring av den. "
                           "Enten er den aldri endret, eller så mangler endringen i dataene.")
    assert got["of"].startswith("1 av 4 forskrifter ble sist endret før 1997.")


def test_a_rule_that_only_begins_to_apply_on_1_january_is_not_said_to_change():
    got = _run("""
const L = [3, 4, 5].map((i) => rowOf(DATA.docs[i], i));
say.name = nyName(L, "lover og forskrifter"); say.fact = nyFact(L, "lover og forskrifter");
say.none = nyName([L[0]], "regler"); say.nonefact = nyFact([L[0]], "regler");
""")
    assert got["name"] == "3 lover og forskrifter endres eller begynner å gjelde 1. januar"
    assert got["fact"] == "2 lover og forskrifter blir endret 1. januar 2027. 1 begynner å gjelde den dagen.", "Begge has a repeal too, so it changes"
    assert got["none"] == "1 regler endres 1. januar" and got["nonefact"] == "1 regler blir endret 1. januar 2027."


def test_the_box_on_one_row_has_only_text_written_for_that_row():
    got = _run("""
A.rows = DATA.docs.map(rowOf);
const ask = "Start med de 1 som EØS-komiteen har tatt en beslutning om.";
A.actions = [
  { id: "euv", rows: (r) => DATA.eu.some((e) => e[4].includes(r.i)), ask, one: (r) => euOne(r.i) },
  { id: "nyttar", rows: (r) => r.i === 3, ask: "Filtrer på departementet ditt." },
];
say.three = whyOf(A.rows[3]).map(text); say.five = whyOf(A.rows[5]).map(text); say.zero = whyOf(A.rows[0]).map(text);
say.asks = A.actions.map((a) => a.ask);
""")
    assert got["zero"] == []
    assert got["three"] == ["2 nye EU-regler endrer en EU-regel som denne viser til. Ingen norsk regel nevner dem ennå: "
                            "Forordning (EU) 2024/1 <https://eur-lex.europa.eu/1> (EØS-komiteen har tatt en beslutning); "
                            "Direktiv (EU) 2024/2 <https://eur-lex.europa.eu/2> (ingen beslutning i EØS-komiteen funnet). "
                            "Spør departementet om denne regelen må endres."]
    assert got["five"][0].startswith("Én ny EU-regel endrer en EU-regel som denne viser til. Ingen norsk regel nevner den ennå: Direktiv")
    assert not set(got["three"] + got["five"]) & set(got["asks"]), "no text in the box is the advice of its list"


def test_the_page_no_longer_says_that_eu_acts_wait_for_norway():
    for part in SRC.glob("*.js"):
        text = part.read_text("utf-8")
        assert "venter på Norge" not in text, part.name
        assert "er ikke endret på 30 år" not in text and "ble laget eller sist endret før" not in text, part.name
