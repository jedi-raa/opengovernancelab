"""Where the law could be simpler (issue #1267): the signs a program looks for, the guards on them, what an AI model may say from them, the route, the files and the workbench's own file."""

from __future__ import annotations

import json
import re
import shutil
from collections import Counter
from pathlib import Path

import pytest

from ogl_publish import portal
from ogl_publish import simplification as simple
from ogl_publish.api import SIMPLIFICATION_IS, Api
from ogl_publish.build import Input
from ogl_publish.export import export
from ogl_publish.steps import modeltext, outdatedreferences
from ogl_publish.steps import simplification as step
from ogl_publish.store import load
from ogl_publish.tvilling import simpler
from node_script import run_node
from test_publish import LAW, LOVTIDEND, REG, S1, TIES, get, make_build, small_graph

ROOT = Path(__file__).resolve().parents[1]
DRAFTS = [json.loads(line) for line in (ROOT / "core/publish/drafts/model_drafts.jsonl").read_text("utf-8").splitlines() if '"kind": "simplification_' in line]
READINGS = [json.loads(line) for line in (ROOT / "docs/lab/results/simplification/readings.jsonl").read_text("utf-8").splitlines()]
# The names the signs had when the samples were read.
READ_AS = {"never_in_force": "aldri_i_kraft", "expired": "utlopt", "year_over": "aret_er_over", "temporary": "midlertidig", "old_decision": "gammelt_vedtak", "basis_repealed": "uten_hjemmel", "dead_references": "dode_henvisninger",
           "body_renamed": "borte_organ", "near_copies": "samme_regel", "many_small": "mange_sma", "same_rule_other_numbers": "ulike_tall", "same_word_other_meaning": "ulike_begrep", "asks_for_paper": "papirkrav", "heavy_form": "tungt_skjema",
           "heavy_text": "tung_tekst"}


def rule(key: str, title: str, **header) -> tuple[dict, dict]:
    kind, lov_id = key.split(":")
    return {"id": key, "kind": kind, "title": title, "short_title": None, "lov_id": lov_id, "ministries": ["Prøvedepartementet"]}, {"in_force": "", "changed_on": "", "basis": [], "eea": False, "words": 5000, **header}


def section(key: str, number: str, text: str, title: str = "Om prøving") -> dict:
    return {"id": f"section:{key.split(':')[1]}:paragraf-{number}", "document_id": key, "number": number, "title": title, "text": text}


def found(*rules: tuple[dict, dict], sections: tuple[dict, ...] = (), **more) -> list[dict]:
    rows = simple.find(simple.Sources(today="2026-12-29", documents=[d for d, _ in rules], sections=sections, references=more.pop("references", ()), headers={d["id"]: h for d, h in rules}, **more))
    assert not [f for r in rows for f in simple.faults(r)]
    return rows


def leaning(on: str, n: int) -> tuple[list[tuple[dict, dict]], list[dict]]:
    """That many regulations that point to a rule."""
    rules = [rule(f"forskrift:2020-01-01-{i}", f"Forskrift om sak {i}") for i in range(1, n + 1)]
    return rules, [{"from_document_id": d["id"], "from_id": d["id"], "to_document_id": on, "to_id": on, "type": "VISER"} for d, _ in rules]


def test_age_is_never_a_sign():
    """The owner's own example: an old law that has never been changed, that others lean on. Nothing is found, and the same law from last year gives the same answer."""
    for year in ("1814", "1932", "1996", "2025"):
        key = f"law:{year}-05-17-1"
        others, references = leaning(key, 2)
        assert [r for r in found(rule(key, "Lov om prøving"), *others, sections=(section(key, "1", "Enhver kan prøve."),), references=references) if r["document_id"] == key] == [], year


def test_the_year_only_stands_on_a_finding_as_a_fact():
    """The same sign in an old and in a new regulation is the same finding with the same weight."""
    old, new = (found(rule(f"forskrift:{y}-02-02-9", "Forskrift om prøving"), sections=(section(f"forskrift:{y}-02-02-9", "1", "Søknaden sendes i tre eksemplarer."),)) for y in (1950, 2024))
    papers = [next(r for r in rows if r["sign"] == "asks_for_paper") for rows in (old, new)]
    assert [p["made"] for p in papers] == [1950, 2024]
    assert len({(p["lane"], p["signs"], p["why"], str(p["guards"])) for p in papers}) == 1


@pytest.mark.parametrize("title, text, signs", [
    ("Forskrift om prøving", "Kommunen fører et register.", set()), ("Forskrift om prøving", "Søknaden sendes i tre eksemplarer.", {"asks_for_paper"}), ("Midlertidig forskrift om prøving", "Kommunen fører et register.", {"temporary"}),
    ("Midlertidig forskrift om prøving", "Forskriften gjelder til 1. mars 2021.", {"expired"}), ("Midlertidig forskrift om prøving", "Forskriften gjelder til 1. mars 2031.", set()), ("Forskrift om prøving i 2019", "Kommunen fører et register.", {"year_over"})])
def test_two_rules_that_differ_only_in_the_year_last_changed_get_the_same_signs(title, text, signs):
    """QA and the product manager on PR #1275: time counts only against what a rule says of itself."""
    key, said = "forskrift:1998-02-02-9", []
    for changed in ("", "01.01.2006", "01.01.2020", "01.12.2026"):
        rows = found(rule(key, title, changed_on=changed), sections=(section(key, "1", text),))
        said.append([{**r, "changed": None} for r in rows])
    assert {r["sign"] for r in said[0]} == signs and all(rows == said[0] for rows in said)


def test_a_temporary_rule_is_found_whatever_year_it_was_made():
    for year in ("1950", "2004", "2026"):
        key = f"forskrift:{year}-02-02-9"
        assert [(r["sign"], r["lane"], r["why"]) for r in found(rule(key, "Midlertidig forskrift om prøving"))] == [("temporary", "settle", "Kalles midlertidig, men vi finner ikke at den sier når den slutter.")], year


@pytest.mark.parametrize("header, whole", [("Kongen bestemmer", True), ("01.01.2020, Kongen bestemmer", False)])
def test_a_rule_that_waits_for_its_day_is_found_whatever_year_it_was_made(header, whole):
    said = []
    for year in ("1970", "2018", "2019", "2026"):
        [row] = found(rule(f"law:{year}-06-05-35", "Lov om prøving", in_force=header))
        said.append((row["sign"], row["lane"], row["why"], row["facts"]))
    assert said == [said[0]] * 4 and said[0][:2] == ("never_in_force", "settle") and said[0][3] == {"whole": whole}


def test_a_finding_carries_how_many_signs_the_rule_has():
    key = "forskrift:2020-03-03-3"
    rows = found(rule(key, "Forskrift om prøving i 2019"), sections=(section(key, "1", "Søknaden sendes i tre eksemplarer."),))
    assert {r["sign"]: r["signs"] for r in rows} == {"year_over": 2, "asks_for_paper": 2}


def test_the_guards_the_page_tells_of_are_the_ones_that_were_chosen():
    assert simple.LEANED_ON_BY == 40 and simple.NEVER_CLEARED == {"constitution", "right", "leaned_on"}


@pytest.mark.parametrize("text, lane", [("Kommunen fører et register.", "clear"), ("Alle har rett til prøving.", "ask")])
def test_a_rule_that_gives_a_right_becomes_a_question(text, lane):
    key = "forskrift:2020-03-03-3"
    [row] = [r for r in found(rule(key, "Forskrift om prøving", in_force="2020-01-01 – 2021-01-01"), sections=(section(key, "1", text),)) if r["sign"] == "expired"]
    assert row["lane"] == lane and ("right" in row["guards"]) == (lane == "ask")


def test_a_rule_many_lean_on_is_never_cleared_away():
    key = "forskrift:2020-03-03-3"
    for n, lane in ((simple.LEANED_ON_BY - 1, "clear"), (simple.LEANED_ON_BY, "ask")):
        others, references = leaning(key, n)
        [row] = [r for r in found(rule(key, "Forskrift om prøving", in_force="2020-01-01 – 2021-01-01"), *others, sections=(section(key, "1", "Kommunen fører et register."),), references=references) if r["sign"] == "expired"]
        assert (row["lane"], row["used_by"]) == (lane, n)


def test_none_of_the_laws_the_country_rests_on_is_cleared_away():
    """The control was chosen before the signs were tried. Each law is given a sign that would clear away any other rule."""
    assert len(simple.FOUNDATIONS) == 41 and simple.CONSTITUTION <= simple.FOUNDATIONS
    rows = found(*(rule(key, "Lov om prøving", in_force="2020-01-01 – 2021-01-01") for key in sorted(simple.FOUNDATIONS)))
    signs = [r for r in rows if r["sign"] == "expired"]
    assert len(signs) == 41 and {r["lane"] for r in signs} == {"ask"}
    assert simple.faults({**signs[0], "lane": "clear"}) and simple.faults({**signs[0], "lane": "merge"})


def test_the_same_rule_with_other_numbers_shows_both():
    text = "Klage på avgjørelsen må være kommet fram til kontoret innen {} uker etter at den som klager fikk vite om avgjørelsen. Kontoret kan gi lengre frist når det er særlige grunner til det, og skal da si fra skriftlig til alle som er part i saken."
    a, b = "forskrift:2010-01-01-1", "forskrift:2011-01-01-1"
    [row] = [r for r in found(rule(a, "Forskrift om prøving"), rule(b, "Forskrift om lek"), sections=(section(a, "4", text.format("tre")), section(b, "7", text.format("seks")))) if r["sign"] == "same_rule_other_numbers"]
    said = {row["document_id"]: row["quotes"][0], **{x["document_id"]: x["words"] for x in row["also"]}}
    assert row["lane"] == "align" and "tre uker" in said[a] and "seks uker" in said[b]


def test_nothing_is_called_repealed_only_because_it_is_not_there():
    """A regulation whose basis is not in the data gives no finding. It takes an act in Lovtidend that says so, and its words are quoted."""
    key, basis = "forskrift:1990-01-01-1", "lov/1980-02-02-2"
    one = rule(key, "Forskrift om prøving", basis=[basis])
    assert "basis_repealed" not in {r["sign"] for r in found(one)}
    said = {"document": "law:1980-02-02-2", "act": "lov/2015-06-19-65", "act_title": "Lov om ny prøving", "words": "Lov 2. februar 1980 nr. 2 oppheves.", "date_in_force_raw": "01.01.2016"}
    [row] = [r for r in found(one, repeals=[said]) if r["sign"] == "basis_repealed"]
    assert row["lane"] == "settle" and row["quotes"] and simple.faults({**row, "quotes": []}) == ["called repealed without the words"]


def test_a_finding_has_the_same_id_whatever_order_the_tables_have():
    """What a reader has answered is kept in the browser by this id."""
    key = "forskrift:2010-01-01-1"
    parts = tuple(section(key, n, "Søknaden sendes i tre eksemplarer.") for n in ("2", "10", "1"))
    dead = [{"document_id": key, "section_id": p["id"], "citation": f"lov {p['number']}", "set_aside": None} for p in parts]
    one, other = (found(rule(key, "Forskrift om prøving"), sections=tuple(p), dead=d) for p, d in ((parts, dead), (parts[::-1], dead[::-1])))
    assert one == other and {r["sign"] for r in one} >= {"asks_for_paper", "dead_references"}
    assert [i.rsplit("-", 1)[1] for i in one[0]["section_ids"]] == ["1", "2", "10"]


def test_the_quick_look_for_a_body_misses_none():
    """A section is read closely only when it has one of the beginnings, so every name has to begin with one."""
    for words, old, _, _ in simple.BODIES:
        assert simple._names_a_body(old.lower()) and words.search(old), old


def test_what_is_said_of_the_samples_is_what_the_readers_answered():
    """The last sample read of each sign counts: some signs were made better after the first."""
    assert set(READ_AS) == set(simple.SIGNS) == set(simple.SAMPLE)
    for sign, name in READ_AS.items():
        rows = [r for r in READINGS if r["signal"] == name]
        said = Counter(r["both"] for r in rows if r["round"] == max(x["round"] for x in rows))
        assert simple.SAMPLE[sign] == {"read": said.total(), "both_yes": said["ja"], "both_no": said["nei"], "split": said["delt"]}, sign


# --- what the model wrote ------------------------------------------------------------------------------------------


def test_the_drafts_are_whole_and_marked():
    signs, proposals = ([d for d in DRAFTS if d["kind"] == k] for k in (step.SIGN_KIND, step.PROPOSAL_KIND))
    assert {d["sign"] for d in signs} == set(simple.SIGNS) and len(proposals) >= 15
    assert not [(d["id"], w) for d in signs if (w := step.sign_made_wrong(d))] + [(d["id"], w) for d in proposals if (w := step.proposal_made_wrong(d))]
    assert all(d["loses"].strip() and d["con"].strip() for d in proposals)


@pytest.mark.parametrize("change", [{"loses": ""}, {"con": " "}, {"lane": "delete"}, {"review_status": "reviewed"}, {"rests_on": {"sign": "old"}}, {"sources": [{"title": "X", "url": "http://x.no", "read_on": "2026-12-29"}]}, {"extra": 1}])
def test_a_proposal_without_its_marks_or_what_speaks_against_is_refused(change):
    line = next(d for d in DRAFTS if d["kind"] == step.PROPOSAL_KIND)
    assert not step.proposal_made_wrong(line) and step.proposal_made_wrong({**line, **change})


@pytest.mark.parametrize("change", [{"review_status": "reviewed"}, {"review_status": None}, {"generated_by": {"version": "1"}}, {"generated_by": None}, {"written_on": "i går"}])
def test_what_is_said_of_a_sign_is_refused_without_its_marks(change):
    line = next(d for d in DRAFTS if d["kind"] == step.SIGN_KIND)
    assert not step.sign_made_wrong(line) and step.sign_made_wrong({**line, **change})


def test_the_mark_names_the_model_the_day_and_that_nobody_has_checked():
    line = next(d for d in DRAFTS if d["kind"] == step.PROPOSAL_KIND)
    assert step.mark(line) == "Skrevet av KI (Claude Opus 5.6, 29.12.2026). Ikke validert."


def test_a_finding_that_says_it_is_checked_is_a_fault():
    key = "forskrift:2020-03-03-3"
    row = found(rule(key, "Forskrift om prøving"), sections=(section(key, "1", "Søknaden sendes i tre eksemplarer."),))[0]
    assert not simple.faults(row) and simple.faults({**row, "review_status": "reviewed"})


def test_a_proposal_to_clear_away_leaves_out_what_a_guard_made_a_question():
    a, b = "forskrift:2020-03-03-3", "forskrift:2020-03-03-4"
    rows = [r for r in found(rule(a, "Forskrift om prøving", in_force="2020-01-01 – 2021-01-01"), rule(b, "Forskrift om lek", in_force="2020-01-01 – 2021-01-01"), sections=(section(a, "1", "Kommunen fører et register."), section(b, "1", "Alle har rett til prøving."))) if r["sign"] == "expired"]
    title = {a: "Forskrift om prøving", b: "Forskrift om lek"}
    assert {r["document_id"]: r["lane"] for r in rows} == {a: "clear", b: "ask"}
    for rests in ({"sign": "expired"}, {"sign": "expired", "title_words": ["forskrift"]}):
        assert [f["document_id"] for f in step.rests_on({"lane": "clear", "rests_on": rests}, rows, title)] == [a]
        assert len(step.rests_on({"lane": "settle", "rests_on": rests}, rows, title)) == 2
    assert step.rests_on({"lane": "clear", "rests_on": {"sign": "expired", "documents": [b]}}, rows, title) == []


# --- the build, the route and the files ----------------------------------------------------------------------------


MADE = {"written_on": "2026-12-29", "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed"}


def proposal(sign: str, **change) -> dict:
    return {"id": "simplification-rule-proposal-x", "kind": step.PROPOSAL_KIND, "place": 1, "lane": "digital", "rests_on": {"sign": sign}, "quotes": [{"section_id": S1, "words": "Loven skal sikre prøving."}], "sources": [], "documents": [LAW],
            "title": "Gjør det enklere", "fact": "Vi fant {n}.", "purpose": "Den sikrer prøving.", "loses": "Ingen vi vet om.", "what": "Spør.", "pro": "Raskere.", "con": "Noen vil ha papir.", **MADE, **change}


def graph() -> dict:
    """The small graph with a section that asks for paper, and the name of each file."""
    out, files = small_graph(), {LAW: "nl/nl-20010101-001.xml", REG: "sf/sf-20020202-0002.xml"}
    for node in out["nodes"]:
        if node["id"] in files:
            node["source_path"] = files[node["id"]]
        if node.get("text") == "Andre ledd.":
            node["text"] = "Søknaden sendes kontoret i tre eksemplarer."
    return out


def built(tmp: Path, *lines: dict, fewest: int = 1):
    build = make_build(tmp, graph(), drafts=[*TIES, *lines])
    repeals = tmp / "repeals.jsonl"
    repeals.write_text("", "utf-8")
    build.inputs.append(Input(name=outdatedreferences.INPUT, path=str(repeals), **LOVTIDEND))
    build.input_sha256[outdatedreferences.INPUT] = "0" * 64
    step.run(build, {"fewest_simplifications": fewest})
    return build


def failed(build) -> list[str]:
    return [c["check"] for c in build.checks if not c["passed"]]


@pytest.fixture(scope="module")
def sign_here(tmp_path_factory) -> str:
    """A sign the small build has."""
    return built(tmp_path_factory.mktemp("sign")).rows("simplification_finding")[0]["sign"]


def test_a_figure_the_build_has_not_counted_stops_it(tmp_path, sign_here):
    assert failed(built(tmp_path / "a", proposal(sign_here))) == []
    assert failed(built(tmp_path / "b", proposal(sign_here, fact="Vi fant 900."))) == ["simplification: a figure in a proposal is counted by the build or stands in a section it quotes"]


REPEAL = "simplification: what asks for a repeal is a question where a rule gives a right, is part of the constitution or is leaned on"
WEIGHED = "Er svaret nei, kan begge oppheves, men forskrift {} gir en rettighet som må vurderes for seg først."


@pytest.mark.parametrize("words", ["Opphev begge.", "Fjern begge.", "Begge kan slettes.", "Rydd bort begge.", "Avvikle ordningen."])
@pytest.mark.parametrize("lane", ["settle", "ask"])
def test_every_word_for_a_repeal_is_seen(words, lane):
    row = {**dict.fromkeys(step.TEXTS, "Spør."), "lane": lane, "what": words}
    assert step.asks_for_repeal(row, {REG}) == ["what"] and step.asks_for_repeal(row, set()) == []


@pytest.mark.parametrize("field", step.TEXTS)
@pytest.mark.parametrize("lane", ["settle", "ask"])
def test_no_text_of_a_proposal_speaks_of_repealing_a_rule_that_gives_a_right(tmp_path, sign_here, monkeypatch, field, lane):
    """QA and the product manager on PR #1275: every text is read, and a question is no way around it."""
    monkeypatch.setattr(simple.Corpus, "guards", lambda *_: ["right"])
    assert failed(built(tmp_path, proposal(sign_here, lane=lane, **{field: "Fjern begge."}))) == [REPEAL]


def test_no_text_speaks_of_repealing_a_law_the_country_rests_on(tmp_path, sign_here, monkeypatch):
    """One of the forty-one, also when no guard stands on it."""
    monkeypatch.setattr(simple.Corpus, "guards", lambda *_: [])
    assert failed(built(tmp_path / "a", proposal(sign_here, lane="settle", what="Fjern den."))) == []
    monkeypatch.setattr(simple, "FOUNDATIONS", frozenset({LAW, REG}))
    assert failed(built(tmp_path / "b", proposal(sign_here, lane="settle", what="Fjern den."))) == [REPEAL]


def test_one_form_of_a_repeal_is_allowed_in_a_question():
    """It names each rule that gives a right, and says that the right is weighed on its own first."""
    a, b = "forskrift:1968-02-01-3641", "forskrift:1952-08-22-5"
    row = {**dict.fromkeys(step.TEXTS, "Spør."), "lane": "ask", "what": "Spør departementet. " + WEIGHED.format("1968-02-01-3641")}
    assert step.asks_for_repeal(row, {a}) == []
    assert step.asks_for_repeal(row, {a, b}) == ["what"], "one of the two is not named"
    assert step.asks_for_repeal({**row, "what": WEIGHED.format("1968-02-01-3641 og forskrift 1952-08-22-5")}, {a, b}) == []
    assert step.asks_for_repeal(row, {a}, only_rights=False) == ["what"], "many lean on it, and the text says nothing of that"
    assert step.asks_for_repeal({**row, "lane": "settle"}, {a}) == ["what"]
    assert step.asks_for_repeal({**row, "pro": row["what"]}, {a}) == ["pro"]
    for what in ("Er svaret nei, kan begge oppheves.", WEIGHED.format("fra 1968"), "Er svaret nei, kan begge oppheves, også forskrift 1968-02-01-3641.", "Opphev begge, men forskrift 1968-02-01-3641 må vurderes for seg først.", row["what"] + " Opphev begge.",
                 "Er svaret nei, kan begge oppheves, men forskrift 1968-02-01-3641 må vurderes for seg først.", "Er svaret nei, kan begge oppheves, men forskrift 1968-02-01-3641 gir ingen rettighet som må vurderes for seg først.",
                 "Er svaret nei, kan begge oppheves, men forskrift 1968-02-01-3641 gir en rettighet som ikke må vurderes for seg først.", "Er svaret nei, kan begge oppheves nå, men forskrift 1968-02-01-3641 gir en rettighet som må vurderes for seg først.",
                 WEIGHED.format("1968-02-01-3641 og forskrift 1999-01-01-1")):
        assert step.asks_for_repeal({**row, "what": what}, {a}) == ["what"], what
    assert step.asks_for_repeal({**row, "fact": "Loven bak ble vedtatt opphevet i 2016."}, {a}) == [] and step.asks_for_repeal({**row, "fact": "Den bør bli opphevet."}, {a}) == ["fact"]


@pytest.mark.parametrize("sign, field, stops", [("basis_repealed", "what", True), ("basis_repealed", "pro", True), ("year_over", "what", False), ("year_over", "pro", True), ("year_over", "con", True)])
def test_what_is_said_of_a_sign_speaks_of_a_repeal_only_where_the_page_can_leave_it_out(tmp_path, sign, field, stops):
    line = {"id": "simplification-sign-x", "kind": step.SIGN_KIND, "sign": sign, "what": "Spør.", "pro": "Kort.", "con": "Stille.", **MADE, field: "Fjern den."}
    assert failed(built(tmp_path, line)) == ([REPEAL] if stops else [])


def test_an_act_a_proposal_names_is_one_it_rests_on(tmp_path, sign_here):
    assert failed(built(tmp_path, proposal(sign_here, what="Spør om forskrift 1999-01-01-1."))) == ["simplification: a figure in a proposal is counted by the build or stands in a section it quotes"]


def test_the_proposal_on_civilian_service_weighs_the_right_first():
    [line] = [d for d in DRAFTS if d["id"] == "simplification-rule-proposal-sivil-tjeneste"]
    assert line["lane"] == "ask" and step.asks_for_repeal(line, {"forskrift:1968-02-01-3641"}) == []
    assert "forskrift 1968-02-01-3641 gir en rettighet som må vurderes for seg først" in line["what"]


def test_a_proposal_whose_words_are_gone_is_left_out(tmp_path, sign_here):
    build = built(tmp_path, proposal(sign_here, quotes=[{"section_id": S1, "words": "Ord som ikke står der."}]))
    assert failed(build) == [] and build.rows("simplification_rule_proposal") == [] and build.notes["simplification"]["left_out"] == [{"id": "simplification-rule-proposal-x", "reason": "words_not_there"}]


def test_signs_that_stopped_working_stop_the_build(tmp_path):
    assert failed(built(tmp_path, fewest=9999)) == ["simplification: the signs still find what they found"]


@pytest.fixture(scope="module")
def served(tmp_path_factory, sign_here):
    tmp = tmp_path_factory.mktemp("simpler")
    line = {"id": "simplification-sign-x", "kind": step.SIGN_KIND, "sign": sign_here, "what": "Spør.", "pro": "Kort svar.", "con": "Den kan virke i det stille.", **MADE}
    build = built(tmp, line, proposal(sign_here))
    modeltext.guard(build, {})
    assert failed(build) == []
    database = load(build.write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist", ROOT / "site" / "portal")
    return database, tmp / "dist"


def test_the_route_says_what_it_is_and_the_file_has_the_same(served):
    database, dist = served
    answer = get(Api(database), "/v1/simplification")
    assert SIMPLIFICATION_IS in json.dumps(answer, ensure_ascii=False)
    data = answer["data"]
    assert {r["review_status"] for k in ("signs", "proposals", "findings") for r in data[k]} == {"unreviewed"}
    assert all("KI" in r["mark"] and "Ikke validert" in r["mark"] for k in ("signs", "proposals") for r in data[k])
    assert data["proposals"][0]["fact"] == f"Vi fant {len(data['proposals'][0]['findings'])}."
    file = json.loads((dist / "data" / "simplification.json").read_text("utf-8"))
    assert [f["id"] for f in file["findings"]] == [f["id"] for f in data["findings"]]


class Memory(dict):
    def write(self, name, value):
        self[name] = value


class FromFile:
    def __init__(self, data, documents):
        self.data, self.number = data, {d: i for i, d in enumerate(documents)}

    def has(self, name):
        return self.data is not None

    def read(self, name):
        return self.data


def test_the_workbench_gets_every_finding_with_its_source_and_its_marks(served):
    data = json.loads((served[1] / "data" / "simplification.json").read_text("utf-8"))
    files = Memory()
    assert simpler.write(files, FromFile(data, sorted({f["document_id"] for f in data["findings"]} | {LAW})))
    file = files[simpler.FILE]
    assert len(file["rows"]) == len(data["findings"]) and all(r[1] >= 0 and r[4] for r in file["rows"])
    assert file["lanes"] == list(simple.LANES) and file["guards"] == list(simple.GUARDS) and [s[0] for s in file["signs"]] == list(simple.SIGNS)
    [p] = file["proposals"]
    assert p["by"] == MADE["generated_by"] and p["on"] == MADE["written_on"] and p["q"][0][2] == "1" and all(file["rows"][i] for i in p["f"])
    assert not simpler.write(Memory(), FromFile(None, []))


def test_the_page_knows_every_lane_sign_and_guard():
    """A new sign without a name on the page would show nothing."""
    page = (ROOT / "site/tvilling/src/forenkling.js").read_text("utf-8")
    for name in (*simple.LANES, *simple.SIGNS, *simple.GUARDS):
        assert f"    {name}: " in page, name


def test_the_order_on_the_page_is_a_plain_count_until_the_reader_changes_it():
    """The number of signs, then the id. No year, no figure from an AI reader and no weight of ours is part of it."""
    page = (ROOT / "site/tvilling/src/forenkling.js").read_text("utf-8")
    order = page[page.index("function ezOrder("):page.index("const ezDoc =")]
    assert not re.search(r"\.(?:made|last|changed|size|sample|usedBy|forms)\b|Math\.log", order)
    assert "Rekkefølgen er satt av deg" in page and '"Sortert etter " + what' in page and "Dine vekter: " in page
    if not shutil.which("node"):
        pytest.skip("no node")
    own = page[page.index("const ez = () =>"):page.index("const ezDoc =")]   # the page's own start weights, not a copy
    lanes = page[page.index("  EZLANE = {"):page.index("  SIGNN = {")].strip().rstrip(",")
    program = f"const store = {{}}, {lanes};\n" + own + """
const L = [{id: "b", lane: "clear", count: 3, guards: []}, {id: "a", lane: "digital", count: 2, guards: ["right"]}, {id: "d", lane: "merge", count: 2, guards: ["eea"]}, {id: "c", lane: "ask", count: 4, guards: ["right"]}, {id: "e", lane: "plain", count: 1, guards: []}];
const now = () => [...L].sort(ezOrder).map((x) => x.id).join(""), out = [now(), ezOwn(), new Set(Object.keys(EZLANE).map(ezWeight)).size];
ez().low = ["right"]; out.push(now(), ezOwn()); ez().low = []; ez().w = {plain: 5}; out.push(now(), ezOwn()); console.log(JSON.stringify(out));"""
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    assert json.loads(done.stdout) == ["cbade", False, 1, "bdeca", True, "ecbad", True]


def test_the_table_starts_with_the_same_plain_count():
    page = (ROOT / "site/tvilling/src/forenkling.js").read_text("utf-8")
    cols = page[page.index("    cols: [\n"):page.index("    views: [")]
    each = re.findall(r"^      (cat\(.*|\{ h: .*|SOURCE,)$", cols, re.M)
    default = int(re.search(r"^    sort: (\d+),$", cols, re.M)[1])
    assert '"Tegn på samme regel"' in each[default] and "v: (r) => r.count" in each[default]


def test_two_texts_side_by_side_have_only_their_own_words_marked():
    if not shutil.which("node"):
        pytest.skip("no node")
    page = (ROOT / "site/tvilling/src/forenkling.js").read_text("utf-8")
    program = ("const el = (tag, _, words) => '[' + words + ']';\n" + page[page.index("function ezDiff("):page.index("const ezLink =")]
               + "console.log(JSON.stringify(ezDiff('Klage innen tre uker her', 'Klage innen seks uker').map((p) => p.join('').trim())))")
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    assert json.loads(done.stdout) == ["Klage innen [tre] uker [her]", "Klage innen [seks] uker"]


def test_every_word_from_ai_has_its_mark_on_the_page_and_in_the_text_a_reader_takes_away():
    page = (ROOT / "site/tvilling/src/forenkling.js").read_text("utf-8")
    case = page[page.index("function ezCase("):page.index("const ezChip =")]
    assert "sign = (w) => kib(w, ...when);" in case
    assert 'ezPart("pro", "Forslag fra KI", sign(' in case and re.search(r'"ana",\s+"Analyse fra KI",\s+sign\(', case)
    if not shutil.which("node"):
        pytest.skip("no node")
    program = """const S = {t: {what: "Spør.", pro: "Kort.", con: "Stille."}}, ez = () => ({a: {p: {}, r: {}}}), ezAnswer = () => "ja", depName = (d) => d, ezOwner = () => "Dep", ezLov = () => "https://lovdata.no/x",
  madeBy = () => ["29. desember 2026", "Claude Opus 5.6"], ROW = {id: "r", sign: "t", name: "Regel", dep: "Dep", why: "Papir.", links: [1, "https://lovdata.no/x"]},
  EZ = {signs: S, rows: [ROW], props: [{id: "p", title: "Forslag", rows: [ROW], fact: "Fakta.", what: "Gjør.", pro: "For.", con: "Mot.", loses: "Noe.", d: [1], q: [], src: []}]};
""" + page[page.index("const ezWhat ="):page.index("function ezCase(")] + page[page.index("function ezText("):page.index("function ezTake(")] + "console.log(ezText());"
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    text = done.stdout
    assert "KI (Claude Opus 5.6, 29. desember 2026) har skrevet forslagene. Ingen jurist har kontrollert dem." in text
    for mark in ("Funnet i kilden (av et program, ikke validert): ", "Forslag fra KI (ikke validert): ", "Taler for, skrevet av KI: ", "Taler imot, skrevet av KI: "):
        assert text.count("- " + mark) == 2, mark
    assert "Hva kan gå tapt, skrevet av KI: Noe." in text


def test_a_proposal_shows_the_guards_of_everything_it_rests_on():
    """However many findings it has, it never says that no reason for care was found when one was."""
    page = (ROOT / "site/tvilling/src/forenkling.js").read_text("utf-8")
    assert "ezCare(p ? p.rows : [r])" in page
    if not shutil.which("node"):
        pytest.skip("no node")
    program = ("const el = (tag, _, ...kids) => kids.flat().join(''), nf = String, GUARD = {right: ['Gir rettigheter', 'A'], eea: ['EØS', 'B']};\n" + page[page.index("function ezCare("):page.index("/* The same rule in two places")]
               + "const L = Array.from({length: 9}, (_, i) => ({guards: i < 2 ? ['right'] : []})); console.log(JSON.stringify([ezCare(L), ezCare([L[0]]), ezCare([L[8]])]))")
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    many, one, none = json.loads(done.stdout)
    assert many == "Gir rettigheter (2 av 9 funn). A" and one == "Gir rettigheter. A" and none.startswith("Programmet fant ingen")


def test_a_finding_that_is_only_a_question_never_shows_a_repeal():
    """The general text of the signs "year is over" and "end date passed" asks for a repeal. With a guard the finding is a question, on the page and in the text a reader takes away."""
    page = (ROOT / "site/tvilling/src/forenkling.js").read_text("utf-8")
    assert "s.what" not in page and page.count("ezWhat(c)") == 2 and re.search(r'"Forslag fra KI", sign\("[^"]+"\), el\("p", \{ class: "ezw" \}, ezWhat\(c\)\)', page)
    if not shutil.which("node"):
        pytest.skip("no node")
    said = {d["sign"]: {"what": d["what"]} for d in DRAFTS if d["kind"] == step.SIGN_KIND}
    program = f"const EZ = {{signs: {json.dumps(said)}}};\n" + page[page.index("const ezWhat ="):page.index("function ezCase(")] + """
console.log(JSON.stringify(Object.keys(EZ.signs).map((sign) => [sign, ezWhat({sign, lane: "ask"}), ezWhat({sign, lane: "clear"})])));"""
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    rows = json.loads(done.stdout)
    assert {r[0] for r in rows} == set(simple.SIGNS) and all(r[1].startswith("Spør departementet") and not step._REPEALS.search(r[1]) for r in rows)
    assert all(r[2] == said[r[0]]["what"] for r in rows) and step._REPEALS.search(said["year_over"]["what"])


def test_a_build_without_the_file_leaves_the_surface_out_of_the_menu_wherever_it_stands():
    if not shutil.which("node"):
        pytest.skip("no node")
    src = ROOT / "site/tvilling/src"
    [line] = [x for x in (src / "om.js").read_text("utf-8").splitlines() if '"forenkling.json"' in x and "NAV" in x]
    nav = re.search(r"const (NAV = \[.*?\n  \]),", (src / "pyramide.js").read_text("utf-8"), re.S)[1]
    program = f"const EASY = 'forenkling', ABOUT = {{missing: [{{file: 'forenkling.json'}}]}}, {nav}, all = NAV.flatMap((n) => n[1]);\n{line}\nconsole.log(JSON.stringify([all, NAV.flatMap((n) => n[1])]));"
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    before, after = json.loads(done.stdout)
    assert "forenkling" in before and after == [x for x in before if x != "forenkling"]


def test_the_words_of_a_law_in_the_surface_are_marked_as_norwegian():
    """The English page changes what is not marked as another language: the source's own words stand as they are."""
    code = (ROOT / "site/tvilling/src/forenkling.js").read_text("utf-8")
    quotes = re.findall(r'el\("blockquote", (\{[^}]*\})', code)
    assert len(quotes) >= 4 and set(quotes) == {'{ lang: "nb" }'}


def test_no_name_of_the_page_is_given_twice_also_not_in_the_parts_that_are_fetched_later():
    """A name this surface shared with the journey stopped the whole journey, and with it "Forbedre": a part fetched later stands beside the page's own names."""
    if not shutil.which("node"):
        pytest.skip("no node")
    page, later = portal.split(ROOT / "site/tvilling/src")
    scripts = [*re.findall(r"<script>(.*?)</script>", page, re.S), *(text for name, text in later.items() if name.endswith(".js"))]
    assert len(scripts) > 1
    done = run_node("try { new Function(" + json.dumps("\n".join(scripts)) + ") } catch (e) { console.log(e.message) }", timeout=60)
    assert (done.returncode, done.stdout) == (0, ""), done.stdout + done.stderr[-800:]


def test_the_way_to_forbedre_from_here_leads_to_the_part_on_the_laws():
    ways = re.search(r"const IMPWAY = \{(.*?)\}", (ROOT / "site/tvilling/src/senere.js").read_text("utf-8"), re.S)[1]
    assert re.search(r"forenkling: 1,", ways) and re.search(r"lover: 1,", ways)


def test_that_a_rule_is_old_is_no_improvement_and_the_findings_do_not_change_the_list_of_them():
    """The owner on 29 December 2026: that a rule has stood for 30 years is no reason to remove it. And "Forbedre" is the same whether or not this surface was opened first."""
    code = (ROOT / "site/tvilling/src/forbedring.js").read_text("utf-8")
    out, not_better = (re.search(p, code)[1].split("|") for p in (r"\|\| /\^\((feil\|[^)]*)\)\$/\.test\(u\)", r"/\^\((nyttar\|[^)]*)\)\$/\.test\(a\.id\)"))
    assert "forenkling" in out and "gamle" in not_better
