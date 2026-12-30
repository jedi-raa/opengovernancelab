"""The owner on 29 December 2026: forms, prototypes, KS's solutions and the state's own are classes under one theme, "Løsninger"."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"


def _file(name: str) -> str:
    return (SRC / name).read_text("utf-8")


def _run(program: str):
    if not shutil.which("node"):
        pytest.skip("node is not here")
    done = run_node(program)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


PAGE = """
const DATA = { services: [[0, 0, 0, 0, "plass"], [0, 0, 0, 0, "hjelp"]], dep: [0, 1, 2, 3, 4], docs: [["Skjema A", 4, 0, null, "service:x:101"]] },
  SIX = { sol: [["Demo", 0, "KI", [0], "demo", "d", "u", null, null, null], ["Fiks", 1, "KS Digital", [], "ks", 0, "u", null, null, "Under utvikling"],
    ["Kode", 2, "Digdir", [], "sys", 1, "u", null, null, "for utvikling av tjenester"], ["Altinn-skjema", 3, "En kommune", [1], "form", 2, "u", 9, null, null],
    ["Fagsystem", 4, "Firma", [1], "sys", 3, "u", null, [0, 3], null], ["Uten tall", 4, "Firma", [1], "sys", 4, "u", null, null, null]] },
  getF = async (f) => (f === "liv.json" ? { e: [{ id: "foedsel", w: "Blir født", s: [["hjelp"], ["finnes ikke"]], p: [{ w: "Fødselen er søknaden", t: "Slik" }] }] } : SOL), depName = (i) => ["A", "B", "Digdep", "D", "Finansdepartementet"][i],
  SOL = { read: "2026-12-29", state: [["Portal", "Skatteetaten", 0, "Slik", "https://x.no", "2026-01-01", "Finansdepartementet"], ["API", "Nav", 1, "", "", "2026-01-01", null]], common: [["ID-porten", "Tillit", "Trygt", "https://y.no"]], ministry: "Digdep", src: [] },
  T = { rows: [{ kind: 4, i: 0, dep: 7 }] }, X = { rows: [] },
  F = { rows: [{ name: "Skjema A", owner: "Etat", links: [null, "https://data/skjema/101"] }, { name: "Skjema B", owner: "Etat", links: [null, "https://data/skjema/102"] }] },
  surf = (id) => ({ tjenester: { rows: [{ dep: 1 }, { dep: 6 }] }, tvillingen: T, losninger: X, skjemaer: F })[id];
%s
(async () => {
  await readSol();
  const R = solRows();
  X.rows.push(...R.map((r) => ({ ...r, kind: r.src })));
  T.rows.push(...R);
  addForms();
  const n = (L) => SK.map((k) => L.filter((r) => solClass(r) === k).length);
  console.log(JSON.stringify([R.map((r, k) => [r.id === "sol" + k, SK[r.src], solState(r), r.dep, r.name]), n(X.rows), n(T.rows)]));
})();
"""


def test_each_class_is_said_with_what_we_know_of_its_use():
    code = _file("losninger.js")
    rows, own, twin = _run(PAGE % code)
    assert all(r[0] for r in rows), "the number in the id is the place in the list: windows and the journey find it by that"
    assert [r[1:4] for r in rows] == [
        ["Prototyper", "Prototype, ikke i drift", 1], ["Fra KS", "Under utvikling", -1], ["Åpen kode", "Åpen kode", -1], ["Skjemaer", "I bruk", 6],
        ["Systemer i kommunene", "I bruk", 6], ["Systemer i kommunene", "Ikke oppgitt", 6], ["Statens løsninger", "Ferdig eller aktiv", 4], ["Datadeling i staten", "Ferdig eller aktiv", -1],
        ["Nasjonale fellesløsninger", "I bruk", 2], ["Prototyper", "Prototype, ikke i drift", 6]]
    assert own == twin == [3, 1, 1, 1, 1, 2, 1, 2], "the twin and the page of the solutions count the same"


def test_the_forms_stand_under_the_solutions_and_not_beside_them():
    chips = _file("rader.js")
    assert "pair && i === 4" in chips and "N[4] + N[5]" in chips and "go(pair && i === 5 ? [4, 5] : i)" in chips
    assert "|| i === 4" in chips, "the choice on the other surfaces has one theme too"
    assert "...solTab()," in _file("strommer.js") and "...solTab()," in _file("losninger.js")


def test_the_registers_words_are_said_to_be_the_registers():
    code = _file("losninger.js")
    assert 'o[4] === "demo" ? "Laget av KI. Ikke validert" : o[2]' in code
    assert "Registeret sier ikke hva den gjør." in code and "så etatene har også løsninger som ikke står her." in code


def test_the_window_of_a_state_solution_links_to_the_list_it_was_read_from():
    code = _file("losninger.js")
    window = code[code.index("solWin"):]
    assert "out(SOLF.src[felles ? 1 : 0][1], SOLF.src[felles ? 1 : 0][0])" in window
    assert '"Altinns register"' in _file("detaljer.js"), "a solution without a page of its own links to the register, and says so"


def test_a_prototype_is_ais_and_the_registers_words_are_not():
    code = _file("losninger.js")
    assert 'by: "Laget av KI. Ikke validert",' in code and 'ai: e ? ["", "KI har laget forslaget og prototypen.", LDAY] : null,' in code
    assert "Registeret sier ikke hva den gjør." in code and "så etatene har også løsninger som ikke står her." in code
