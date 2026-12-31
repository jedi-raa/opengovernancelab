"""Lovlab as a laboratory: a change is written in the law's text, the links it touches are told apart, and an AI's answer is held to its quotes.

The reckoning runs in node on a section as it reads; the page is used in Chrome on a small exported build. No network."""

from __future__ import annotations

import functools
import html
import json
import os
import re
import shutil
import subprocess
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from ogl_publish.export import export
from ogl_publish.store import load

from test_portal_layout import CHROME, Quiet
from test_publish import make_build

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")


@pytest.fixture(scope="module")
def told() -> dict:
    if NODE is None and not os.environ.get("CI"):
        pytest.skip("node is needed to run the page's reckoning")
    done = subprocess.run([NODE, str(ROOT / "tests" / "portal_lab_model_run.js"), str(ROOT / "site" / "portal" / "src" / "lab_model.js")], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def test_ledd_are_counted_with_their_points_and_a_count_that_differs_from_the_source_is_not_trusted(told):
    assert told["split"] == {"n": 4, "sure": True, "wrong": False}
    assert told["first_gone"]["unsure"]["state"] == "read" and "kan ikke telle leddene" in told["first_gone"]["unsure"]["why"][0]


def test_nothing_is_said_before_anything_is_changed(told):
    assert {told["untouched"][k]["state"] for k in ("second", "third", "point", "whole", "basis")} == {"none"} and told["untouched"]["text"] == ""


def test_a_reference_to_a_ledd_that_is_gone_or_has_moved_must_be_put_right(told):
    assert told["first_gone"]["second"] == {"state": "break", "why": ["Viser til andre ledd. Det leddet er blitt første ledd, så henvisningen treffer feil ledd."]}
    assert told["new_first"]["second"]["state"] == "break" and "blitt tredje ledd" in told["new_first"]["second"]["why"][0]
    assert told["second_gone"]["second"]["why"] == ["Viser til andre ledd, som er borte i forsøket."]
    assert told["emptied"]["second"] == told["second_gone"]["second"] and told["emptied"]["third"]["state"] == "break"


def test_a_reference_to_a_ledd_that_stands_is_told_apart_from_one_that_is_changed(told):
    assert told["more"]["second"]["state"] == "read" and told["more"]["third"]["state"] == "clear" and told["more"]["whole"]["state"] == "maybe"
    assert told["point_gone"]["point"]["state"] == "break" and told["point_gone"]["third"]["state"] == "read"


def test_a_regulation_is_told_when_the_sentence_it_is_made_under_is_gone(told):
    assert told["more"]["basis"]["state"] == "maybe"
    assert told["power_gone"]["basis"]["state"] == "break" and "«Departementet kan gi forskrift om retten til skolefritidsordning.»" in told["power_gone"]["basis"]["why"][0]
    assert told["repealed"]["basis"]["state"] == told["repealed"]["second"]["state"] == "break"


def test_a_number_that_is_changed_is_found_in_another_text_also_when_it_is_written_as_a_word(told):
    assert told["more"]["echo"] == ["tolv timane"] and told["power_gone"]["echo"] == []
    assert told["more"]["signs"] == [{"numbers": True, "gone": ["12"], "added": ["15"]}]


def test_the_change_is_written_as_an_amending_act_writes_it(told):
    assert told["first_gone"]["text"] == "§ 4-5 første ledd oppheves.\n\nNåværende andre til fjerde ledd blir første til tredje ledd."
    assert told["more"]["text"].startswith("§ 4-5 andre ledd skal lyde:\n\nElevar på 1. til 3. trinn har rett til 15 timar")
    assert told["new_first"]["text"].endswith("§ 4-5 nytt første ledd skal lyde:\n\nHelt nytt ledd.") and told["repealed"]["text"] == "§ 4-5 oppheves."


def test_a_whole_new_wording_is_set_beside_todays_ledd(told):
    assert told["align"] == [1, None, 2, 4] and told["rebuilt"]


def test_an_ai_finding_comes_in_only_with_a_quote_that_stands_in_the_source(told):
    assert told["good"]["found"] == [{"key": "ref:a", "source": "Opplæringsforskrifta § 2-2", "quote": "dei tolv timane", "effect": "Noe skjer.", "advice": "må endres"}] and not told["good"]["held"]
    assert len(told["brackets"]["found"]) == 1
    for name, why in (("madeup", "sitatet står ikke i"), ("short", "for kort"), ("nowhere", "ikke er i pakken")):
        assert not told[name]["found"] and why in told[name]["held"][0]["why"], name


def test_an_ai_wording_needs_a_source_and_an_answer_that_cannot_be_read_says_so(told):
    assert [p["name"] for p in told["idea"]["ideas"]] == ["Kortere"] and told["idea"]["held"][0]["what"] == "Uten kilde"
    assert "annen paragraf" in told["other_section"]["error"] and all("error" in told[k] for k in ("chat", "broken", "nothing"))


def test_a_ledd_that_only_the_words_name_is_judged_like_one_in_the_address(told):
    # Arbeidsmiljøloven § 14-12 names § 14-9 andre ledd, and its link is to the section alone.
    gone = "Viser til andre ledd, som er borte i forsøket."
    assert told["words"]["hired"] == {"state": "break", "why": [gone]}
    assert told["words"]["elsewhere"]["state"] == "break" and told["words"]["both"]["why"] == ["Viser til andre ledd bokstav b, som er borte i forsøket."]
    assert told["words"]["first"] == {"state": "clear", "why": ["Viser til første ledd, som står likt."]}


def test_an_address_without_a_ledd_is_not_said_to_be_the_whole_section(told):
    for name in ("alone", "unread", "other_law"):
        assert told["words"][name] == {"state": "maybe", "why": ["Viser til paragrafen, som er endret. Lenken sier ikke hvilket ledd."]}, name


def test_what_the_program_cannot_tell_from_the_words_must_be_read(told):
    for name, words in (("number", "§ 14-9 nr. 2"), ("several", "§ 14-9 første og andre ledd"), ("several_apart", "§ 14-9 første ledd andre punktum og andre ledd"), ("address_number", "nr. 2 bokstav d")):
        assert told["words"][name]["state"] == "read" and "«" + words + "»" in told["words"][name]["why"][0], name
    assert told["words"]["perhaps"]["state"] == "read" and "Det kan være i en annen lov" in told["words"]["perhaps"]["why"][0]


def test_the_words_after_the_number_are_read_as_laws_write_them(told):
    assert told["named"] == [{"ledd": 2, "point": "b"}, {"ledd": 2, "point": None}, {"ledd": 5, "point": None}, {"ledd": 2, "point": None}, {"ledd": 3, "point": None}, None]
    assert told["named_letter"] == [{"ledd": 1, "point": None}]


def in_chrome(tmp: Path, steps: str = "all", texts: dict | None = None) -> dict:
    """The page of a small build after `steps` of portal_lab_bench_run.html; `texts` gives sections of the law other words and another count of ledd."""
    if CHROME is None and not os.environ.get("CI"):
        pytest.skip("Chrome or Chromium is needed to use the page")
    export(load(make_build(tmp).write(tmp / "builds"), tmp / "served"), tmp / "dist", ROOT / "site" / "portal")
    section = "section:2001-01-01-1:paragraf-1"
    file = tmp / "dist" / "data" / "doc" / "law-2001-01-01-1.json"
    law = json.loads(file.read_text("utf-8"))
    for s in law["sections"]:
        s["text"], s["ledd"] = (texts or {}).get(s["number"], (s["text"], s["ledd"]))
    file.write_text(json.dumps(law), "utf-8")
    first = next(s["text"] for s in law["sections"] if s["id"] == section).split("\n")[0]
    page = (ROOT / "tests" / "portal_lab_bench_run.html").read_text("utf-8").replace("#LAB", "#lab/" + section.replace(":", "%3A")).replace('"FIRST"', json.dumps(first)).replace('"STEPS"', json.dumps(steps))
    (tmp / "dist" / "run.html").write_text(page, "utf-8")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(tmp / "dist")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", f"--user-data-dir={tmp / 'profile'}",
                               "--virtual-time-budget=60000", "--dump-dom", f"http://127.0.0.1:{server.server_port}/run.html"], capture_output=True, text=True, timeout=120)
    finally:
        server.shutdown()
        server.server_close()
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    out = json.loads(html.unescape(found.group(1)))
    assert "error" not in out, out["error"]
    return out


@pytest.fixture(scope="module")
def used(tmp_path_factory) -> dict:
    return in_chrome(tmp_path_factory.mktemp("bench"))


NAMES_THE_SECOND = ("Prøving etter § 1 andre ledd skal meldes.", 1)


def test_a_section_that_names_the_ledd_in_words_must_be_put_right_and_is_copied(tmp_path):
    out = in_chrome(tmp_path, "ledd", {"1": ("Loven skal sikre prøving.\nPrøving skjer hvert år.", 2), "2": NAMES_THE_SECOND})
    assert out["gone"]["sum"].startswith("1 kobling må rettes, 0 må leses, og 5 kan være berørt")
    assert "- Må rettes: Prøveloven § 2. Viser til andre ledd, som er borte i forsøket." in out["paper"]
    assert "- 5 koblinger kan være berørt og er ikke listet her." in out["paper"]
    assert "Vi kan ikke telle" not in out["paper"] + out["pack"] + out["page"] and "Det som må vurderes:\nIngen.\n" in out["untouched"]


def test_the_copy_says_that_the_ledd_are_not_counted_for_sure(tmp_path):
    # The law goes on after a list: the source counts one ledd, the plain text looks like two.
    out = in_chrome(tmp_path, "ledd", {"1": ("Loven skal sikre\na. prøving\nb. læring\nog det som ellers trengs.", 1), "2": ("Prøving etter § 1 skal meldes.", 1)})
    warning = "Vi kan ikke telle leddene i denne paragrafen sikkert. Laben sier derfor ikke om en henvisning treffer feil ledd."
    assert warning in out["page"]
    for text in (out["paper"], out["pack"]):
        assert warning + "\n\n§ 1 andre ledd oppheves." in text
    assert "Det som må vurderes:\n- 6 koblinger kan være berørt og er ikke listet her.\n" in out["paper"] and "og 6 kan være berørt" in out["gone"]["sum"]


def test_the_map_opens_with_the_links_and_no_verdict(used):
    assert used["fresh"]["chips"] and used["fresh"]["effects"] == [] and used["fresh"]["sum"].startswith("Endre teksten") and used["fresh"]["wide"] <= 375


def test_the_map_answers_while_the_reader_writes(used):
    assert any("Må rettes" in c for c in used["repealed"]["chips"]) and used["wording"].endswith("oppheves.")
    assert not any("Må rettes" in c for c in used["edited"]["chips"]) and used["diff"] and "kan være berørt" in used["edited"]["sum"]


def test_an_ai_answer_is_marked_and_shown_as_text_and_what_is_held_out_is_told(used):
    assert len(used["findings"]) == 1 and "Fra din KI" in used["findings"][0] and "Ikke validert" in used["findings"][0] and "<img" in used["findings"][0] and used["images"] == 0
    assert "1 punkt er holdt utenfor" in used["told"] and "sitatet står ikke i" in used["told"]


def test_a_suggestion_becomes_a_try_beside_the_readers_own(used):
    assert used["tried"]["tries"] == ["Forsøk 1", "Et forslag fra KI"] and "Forslag fra KI" in used["compare"]


def test_an_ai_wording_keeps_its_mark_wherever_it_stands_or_is_copied(used):
    mark, ai = "Forslag fra KI, <b>Modell</b> 1, ", used["ai"]
    assert mark in ai["editor"] and "Ikke validert" in ai["editor"] and "fra KI" in ai["button"]
    assert mark in ai["wording"] and "det du har skrevet" not in ai["wording"]
    assert "Forslag fra KI" in used["compare"] and "<b>Modell</b> 1, " in used["compare"] and "Ikke validert" in used["compare"]
    for text in (used["aiPaper"], used["aiPack"]):
        assert mark in text and "ikke validert" in text


def test_the_mark_stays_when_the_reader_changes_or_copies_the_ai_wording_and_is_not_on_the_readers_own(used):
    assert "Du har endret ordlyden" not in used["ai"]["editor"] and "Du har endret ordlyden" in used["aiEdited"]["editor"]
    assert "Forslag fra KI" in used["aiCopy"]["editor"] and "Forslag fra KI" in used["aiCopy"]["wording"]
    assert used["own"]["editor"] == "" and "det du har skrevet" in used["own"]["wording"]


def test_tries_and_judgements_are_kept_in_the_browser(used):
    # The answer's findings follow its wording into the new try, and say that they were written about another one. The first try keeps its own.
    assert len(used["findings"]) == len(used["carried"]) == 1 and "Skrevet om «Forsøk 1», før denne ordlyden ble prøvd." in used["carried"][0] and "Skrevet om" not in used["findings"][0]
    assert "Skrevet om «Forsøk 1»" in used["aiPaper"]
    assert used["again"]["tries"] == used["tried"]["tries"] and used["kept"] and "vurdert 1 av" in used["judged"] and "vurdert 1 av" in used["judgedAgain"]
    assert "Forsøkene dine" in used["home"]


def test_an_ai_in_the_browser_goes_through_the_same_gate(used):
    assert "motstanderen" in used["pack"] and "[K1]" in used["pack"] and "FORSØKET MITT" in used["pack"]
    assert used["handed"].startswith("1 funn og 0 forslag") and "Oppdiktet." in used["handed"]


def test_who_and_what_rests_on_the_section_goes_with_the_copy_and_the_package(used):
    for text in (used["aiPaper"], used["aiPack"]):
        line = next(x for x in text.split("\n") if x.startswith("- Hvor mange innbyggere kan bli berørt?"))
        assert "ikke validert" in line and "Kilde: SSB" in line
