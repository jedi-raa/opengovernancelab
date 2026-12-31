"""One selection for the whole Twin (the owner, 27 December 2026: "you can search and filter and get highlights").

What a choice lights in the money, the pyramid and the table is worked out by twin_links.js alone, so it is tested here without a page.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from node_script import run_node
from test_accessibility_check import NODE

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
JS = (SRC / "twin_links.js").read_text("utf-8")
EXPLORE = (SRC / "explore.js").read_text("utf-8")
needs_node = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own code")

# Law 0 is tied to the budget, regulation 1 rests on it, law 2 is tied to nothing, and 3 stands in a ministry with no money.
NODES = [{"id": "law:a", "name": "Pensjonsloven", "layer": 0, "m": [0], "side": 0}, {"id": "forskrift:a", "name": "Forskrift om pensjon", "layer": 1, "m": [0], "side": 0},
         {"id": "law:b", "name": "Vegloven", "layer": 0, "m": [1], "side": 1}, {"id": "law:c", "name": "En lov", "layer": 0, "m": [2], "side": 2}]
LINE = {"chapter_title": "Kapittel", "post_title": "Post", "source_url": "https://www.stortinget.no/vedtak"}
BUDGET = {"income_lines": [{**LINE, "chapter": "5700", "post": 71, "income_group": "tax", "ministry": "A", "now": 50, "before": 40}],
          "spending_lines": [{**LINE, "chapter": "2670", "post": 70, "receiver": "pension", "ministry": "A", "now": 80, "before": 70, "chapter_title": "Alderdom"},
                             {**LINE, "chapter": "2670", "post": 71, "receiver": "pension", "ministry": "A", "now": 20, "before": 20},
                             {**LINE, "chapter": "1320", "post": 1, "receiver": "roads", "ministry": "B", "now": 30, "before": 30},
                             {**LINE, "chapter": "2800", "post": 50, "receiver": None, "ministry": "B", "now": 900, "before": 900}]}
TIE = {"document_id": "law:a", "budget_chapter": "2670", "side": "spending", "chapter_title": "Alderdom", "why": "Loven gir pensjon.", "mark": "Koblet av KI (Prøve, 2026-12-26). Ikke validert."}
TIES = [{**TIE, "id": "1", "posts": [{"post": 70}]}, {**TIE, "id": "2", "posts": [{"post": 70}]}]   # two sections, the same line


def _of(what: str, lost: bool = False, ties=TIES):
    rows = {"from": [{"id": "people", "title": "Folk", "of": ["tax"], "side": "from", "own": [{"id": "tax", "title": "Skatt"}], "now": 50}],
            "to": [{"id": "pension", "title": "Pensjonister", "of": ["pension"], "side": "to", "own": [{"id": "pension", "title": "Pensjonister"}], "now": 100},
                   {"id": "roads", "title": "Vei", "of": ["roads"], "side": "to", "own": [{"id": "roads", "title": "Vei"}], "now": 30}]}
    model = {"nodes": [{**n, "i": i} for i, n in enumerate(NODES)], "up": [[], [0], [], []], "down": [[1], [], [], []], "sides": [{"whole": w} for w in "ABC"]}
    code = f"""const el = (tag, more, ...inside) => ({{ tag, inside }}), outside = (url, words) => words;{JS}
      const plain = d => ({{ ...d, nodes: [...d.nodes], near: [...d.near], keep: d.keep && [...d.keep], sides: [...d.sides], money: [...d.money].map(([k, o]) => [k, o.now, o.weak]), ties: d.ties.length }});
      const text = n => n === null || n === undefined || n === false ? "" : Array.isArray(n) ? n.map(text).join(" ") : n.inside ? text(n.inside) : String(n);
      twinLinks.read({json.dumps(model)}, {json.dumps(rows)}, {json.dumps(BUDGET)}, {json.dumps(ties)}, {json.dumps(lost)});
      const told = s => {{ const d = twinLinks.of(s); return {{ ...plain(d), said: twinLinks.said(s, d), card: text(twinLinks.card(s, d, {{ kr: n => n + " kr" }})) }}; }};
      console.log(JSON.stringify({what}));"""
    return json.loads(run_node(code, check=True).stdout)


@needs_node
def test_a_law_lights_only_the_part_of_the_money_it_is_tied_to_and_each_line_once():
    law = _of('told({ kind: "punkt", id: "law:a" })')
    assert law["money"] == [["to:pension", 80, False]] and law["basis"] == "tied" and sorted(law["keep"]) == [0, 1]
    assert "koblet av KI (ikke validert)" in law["said"] and "Koblet av KI (Prøve, 2026-12-26). Ikke validert." in law["card"] and "Ingen kjent kobling til en inntekt." in law["card"]


@needs_node
def test_a_theme_says_how_many_of_its_laws_are_tied_to_the_budget():
    def theme(nodes: list, **more) -> dict:
        return _of(f'(globalThis.pyramidPerspectives = {{ nodesAt: () => new Set({nodes}) }}, told({{ kind: "tema", id: "x.y" }}))', **more)
    some, none, lost = theme([0, 2]), theme([2, 3]), theme([0, 2], ties=None, lost=True)
    assert "1 av dem er koblet til budsjettet av KI (ikke validert)." in some["said"] and "1 av 2 lover og tjenester er koblet til budsjettet av KI (ikke validert)." in some["card"] and "Velg en lov for å se pengene" in some["card"] and "Pensjonsloven" in some["card"] and TIE["mark"] in some["card"]
    assert "Ingen kjent" not in some["said"] + some["card"] and some["money"] == []   # the money lights when one law is chosen
    assert "Ingen kjent kobling til budsjettet." in none["said"] and "Ingen kjent kobling til budsjettet." in none["card"]
    assert "Vi fikk ikke hentet" in lost["said"] and "Vi fikk ikke hentet" in lost["card"] and "Ingen kjent" not in lost["said"] + lost["card"]


@needs_node
def test_a_tie_through_the_law_above_or_through_the_ministry_is_weak_and_is_called_so():
    below, other, none = _of('["forskrift:a", "law:b", "law:c"].map(id => told({ kind: "punkt", id }))')
    assert below["basis"] == "above" and below["money"] == [["to:pension", 80, True]] and "gjennom loven det bygger på" in below["said"] and "Den gjelder ikke dette dokumentet i seg selv." in below["card"]
    assert other["basis"] == "ministry" and other["money"] == [["to:roads", 30, True]] and "Ingen direkte kobling er kjent." in other["said"]   # and the line with no receiver is not counted
    assert none["money"] == [] and none["said"] == "Ingen kjent kobling til budsjettet."


@needs_node
def test_money_lights_its_laws_and_ministries_and_never_the_other_side():
    pension, roads, tax = _of('[["utgift", "pension"], ["utgift", "roads"], ["inntekt", "people"]].map(([kind, id]) => told({ kind, id }))')
    assert pension["nodes"] == [0] and pension["near"] == [1] and pension["sides"] == [[0, 100]]
    assert roads["nodes"] == [] and roads["keep"] == [2] and "Ingen kjent kobling til en lov" in roads["said"]
    assert [key for key, *_ in tax["money"]] == ["from:people"] and "Budsjettet sier ikke hvilken inntekt som betaler hvilken utgift." in tax["card"]


@needs_node
def test_a_search_reaches_names_in_the_pyramid_and_single_posts_in_the_budget():
    found = _of('["pensjon", "alderdom", "x"].map(w => { const f = twinLinks.search(w); return f && [[...f.nodes], [...f.money].map(([k, o]) => [k, o.now])]; })')
    assert found == [[[0, 1], [["to:pension", 100]]], [[], [["to:pension", 80]]], None]


@needs_node
def test_ties_that_were_lost_on_the_way_are_never_told_as_missing():
    law = _of('told({ kind: "punkt", id: "law:a" })', lost=True)
    assert "Vi fikk ikke hentet koblingene" in law["said"] and "Vi fikk ikke hentet koblingene" in law["card"] and "Ingen kjent" not in law["said"] + law["card"]


def test_one_button_takes_the_choice_away_and_the_address_holds_it():
    assert 'button("reset", "Vis alt", "btn pri", true)' in EXPLORE and 'narrow = {}; $("pq").value = ""; choose(null);' in EXPLORE
    assert '"pushState" : "replaceState"' in EXPLORE and 'id: "xp-said", role: "status"' in EXPLORE
    assert "innerHTML" not in JS and "fetch(" not in JS and "api(" not in JS
