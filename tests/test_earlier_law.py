"""What sections said on earlier days, from Lexifina's history and held against Norsk Lovtidend (issue #578). The law is hand-made; no network."""

from __future__ import annotations

import io
import json
import os
import re
import sqlite3
import subprocess
import tarfile
from pathlib import Path

import pytest

from lexifina import check, history
from lexifina.__main__ import main
from lexifina.wording import found_in, wording
from ogl_publish import earlierlaw
from ogl_publish.export import export
from ogl_publish.store import load

from test_portal_history import needs_node, render, text
from test_publish import LAW, S1, make_build

ROOT = Path(__file__).parents[1]
L, NAME = "law:2001-01-01-1", "proveloven"
FIRST, SECOND, SILENT = "2001-01-01-1", "2010-06-18-20", "2015-06-19-30"
AI = {"generated_by": {"model": "M", "version": "1"}, "read_on": "2026-12-26", "review_status": "unreviewed", "versions": [], "no_new_wording": [], "gaps": [], "not_shown": []}
ONE = ("Formål", "Kommunen skal gi hjelp.\nStaten betaler for det.")
TWO = ("Formål", "Kommunen skal gi god hjelp.\nStaten betaler for det.")


def row(act: str, day: str, said: tuple[str, str] | None, number: str = "1") -> dict:
    return {"law": L, "file": f"{NAME}/paragraf-{number}.md", "day": day, "act": act, "commit": "c", "path": f"lover/{NAME}/paragraf-{number}.md", "number": number, "title": said and said[0], "text": said and said[1]}


ACTS = {FIRST: ["§ 1. Formål", "Kommunen skal gi hjelp.", "Staten betaler for det."],
        SECOND: ["I lov 1. januar 2001 nr. 1 om prøve gjøres følgende endringer:", "§ 1 første ledd skal lyde:", "Kommunen skal gi god hjelp."]}
ROWS = [row(FIRST, "2001-02-01", ONE), row(SECOND, "2010-07-01", TWO)]


def checked(rows=ROWS, acts=ACTS, note=((SECOND, "2010-07-01", ""),), ai=AI) -> dict:
    return check.check(rows, acts, {L: {"1": list(note)}}, ai, "2026-10-29")


def test_a_wording_that_stands_in_its_act_passes():
    found = checked()
    versions = found["laws"][L]["sections"]["1"]["versions"]
    assert found["changes"] == {"parts": 1, "whole": 1} and not found["held_back"]
    assert [(v["from"], v["to"], v["found"]) for v in versions] == [("2001-02-01", "2010-07-01", "whole"), ("2010-07-01", None, "parts")]


@pytest.mark.parametrize("said", ["Kommunen skal gi billig hjelp.\nStaten betaler for det.",      # a word that the act does not have
                                  "Kommunen skal gi god hjelp."])                                  # a paragraph that the act does not touch is gone
def test_a_wording_the_act_does_not_give_is_held_back(said):
    found = checked([ROWS[0], row(SECOND, "2010-07-01", ("Formål", said))])
    assert [h["why"] for h in found["held_back"]] == ["wording_not_found"] and not found["laws"][L]["sections"]


LAW_LINE = "I lov 1. januar 2001 nr. 1 om prøve gjøres følgende endringer:"
OLD = "(1) Kommunen skal gi hjelp. Hjelpen er gratis.\n(2) Hjelpen kan være\na) råd, eller\nb) penger.\n(3) Fylkesmannen fører tilsyn."


@pytest.mark.parametrize("does, new, passes", [
    (["§ 1 andre ledd bokstav b skal lyde:", "b)", "mat."], OLD.replace("penger", "mat"), True),
    (["§ 1 andre ledd bokstav b skal lyde:", "b)", "mat."], OLD, False),                                                   # the change is not made
    (["§ 1 andre ledd bokstav b skal lyde:", "b)", "mat."], OLD.replace("penger", "mat").replace(" Hjelpen er gratis.", ""), False),  # a sentence nobody touched is gone
    (["§ 1 andre ledd bokstav b skal lyde:", "b)", "mat."], OLD.replace("penger", "mat").replace("skal gi", "gi"), False),  # and a word
    (["§ 1 andre ledd bokstav b skal lyde:", "b)", "mat."], OLD.replace("b) penger.", "b) "), False),                      # a letter with no words
    (["§ 1 nytt fjerde ledd skal lyde:", "(4) Kongen kan gi forskrift."], OLD + "\n(4) Kongen kan gi forskrift.", True),
    (["§ 1 nytt fjerde ledd skal lyde:", "(4) Kongen kan gi forskrift."], "(4) Kongen kan gi forskrift.\n" + OLD, False),   # not where it belongs
    (["§ 1 første ledd andre punktum oppheves."], OLD.replace(" Hjelpen er gratis.", ""), True),
    (["§ 1 første ledd andre punktum oppheves."], "(1) Kommunen skal gi hjelp.\n(3) Fylkesmannen fører tilsyn.", False),    # more is gone than the act takes out
    (["I §§ 1 og 2 endres «Fylkesmannen» til «Statsforvalteren»."], OLD.replace("Fylkesmannen", "Statsforvalteren"), True),
    (["I §§ 1 og 2 endres «Fylkesmannen» til «Statsforvalteren»."], OLD.replace("Fylkesmannen", "Statsforvalteren").replace("gratis", "dyr"), False),
    (["§ 1 skal lyde:", "§ 1. Formål", "Kommunen gir hjelp.", "Staten betaler."], "Kommunen gir hjelp.\nStaten betaler.", True),
    (["§ 1 skal lyde:", "§ 1. Formål", "Kommunen gir hjelp.", "Staten betaler."], "Kommunen gir hjelp.", False),             # the last paragraph is lost
    (["§ 1 skal lyde:", "§ 1. Formål", "Kommunen gir hjelp.", "Staten betaler."], "Staten betaler.\nKommunen gir hjelp.", False),
    (["Nåværende § 9 blir § 1."], "Kongen kan gi forskrift.", True),                                                       # the words § 9 had
    (["Nåværende § 9 blir § 1."], "Kongen skal gi forskrift.", False),
])
def test_a_change_is_worked_out_from_the_act(does, new, passes):
    before, other = row(FIRST, "2001-02-01", ("Formål", OLD)), row(FIRST, "2001-02-01", ("Formål", "Kongen kan gi forskrift."), "9")
    found = found_in(row(SECOND, "2010-07-01", ("Formål", new)), before, [LAW_LINE, *does, "II", "Loven trer i kraft straks."], {"9": {wording(other)}})
    assert bool(found) is passes


def test_a_section_an_ai_found_a_fault_in_is_held_back():
    found = checked(ai={**AI, "not_shown": [{"law": L, "number": "1", "why": "x"}]})
    assert [h["why"] for h in found["held_back"]] == ["ai_found_a_fault"] and not found["laws"][L]["sections"]


def test_a_version_that_begins_on_another_day_than_the_note_says_is_held_back():
    assert [h["why"] for h in checked(note=((SECOND, "2011-01-01", ""),))["held_back"]] == ["another_day_in_the_note"]
    assert not checked(note=((SECOND, "2011-01-01", ""), (SECOND, None, "")))["held_back"]   # the note leaves one of the days open


def test_a_change_that_was_never_the_law_by_itself_is_no_gap():
    third = "2010-06-25-40"
    acts = {**ACTS, SILENT: ["§ 1 annet ledd skal lyde:", "Fylket betaler for det."], third: ["I lov 18. juni 2010 nr. 20 om endringer gjøres følgende endringer:"]}
    assert checked(acts=acts, note=((SECOND, "2010-07-01", ""), (FIRST[:-1] + "9", "2001-01-15", "")))["held_back"] == []                 # before the law took effect
    rows = [ROWS[0], row(third, "2010-07-01", TWO)]
    acts[third] += ACTS[SECOND]
    assert checked(rows, acts, ((SECOND, "2010-07-01", ""), (third, "2010-07-01", "")))["held_back"] == []   # changed by a later act before the day came


def test_what_an_ai_has_read_passes_only_with_the_wording_that_was_read():
    said = ("Formål", "Kommunen skal gi billig hjelp.\nStaten betaler for det.")
    line = {"law": L, "number": "1", "day": "2010-07-01", "act": SECOND, "checksum": check.checksum(said[1]), "why": "x"}
    rows = [ROWS[0], row(SECOND, "2010-07-01", said)]
    assert checked(rows, ai={**AI, "versions": [line]})["laws"][L]["sections"]["1"]["versions"][1]["found"] == "read"
    assert checked(rows, ai={**AI, "versions": [{**line, "checksum": "0"}]})["held_back"]


def test_an_act_in_the_note_without_a_version_holds_the_section_back_or_is_shown_as_a_gap():
    note = ((SECOND, "2010-07-01", ""), (SILENT, "2015-07-01", "(ikr. 1 juli 2015)"))
    assert [h["why"] for h in checked(note=note)["held_back"]] == ["act_without_a_version"]
    line = {"law": L, "number": "1", "act": SILENT}
    assert checked(note=note, ai={**AI, "no_new_wording": [{**line, "why": "the same words"}]})["laws"][L]["sections"]["1"]["gaps"] == []
    gap = {**AI, "gaps": [{**line, "day": "2015-07-01", "quote": "I § 1 skal «god» endres til «bedre»."}]}
    assert [h["why"] for h in checked(note=note, ai=gap)["held_back"]] == ["act_without_a_version"]   # words the act does not have are never quoted
    assert checked(acts={**ACTS, SILENT: ["I § 1 skal «god» endres til «bedre»."]}, note=note, ai=gap)["laws"][L]["sections"]["1"]["gaps"][0]["act"] == SILENT


def test_an_act_that_is_not_in_force_when_the_history_was_read_is_no_gap():
    assert not checked(note=((SECOND, "2010-07-01", ""), (SILENT, "2027-01-01", ""), (SILENT, None, "(i kraft fra den tid Kongen bestemmer)")))["held_back"]


def test_two_acts_on_one_day_make_one_wording():
    rows = [row(FIRST, "2010-07-01", ONE), ROWS[1]]
    [only] = checked(rows)["laws"][L]["sections"]["1"]["versions"]
    assert only["text"] == TWO[1] and only["acts"] == [FIRST, SECOND]


def test_the_note_is_read_with_days_and_without_the_decrees(tmp_path):
    law = ('<main><article class="legalArticle" data-name="§1"><p>x</p><article class="changesToParent">Endret ved lover 18 juni 2010 nr. 20 (ikr. 1 juli 2010 iflg. res. 18 juni 2010 nr. 99), '
           "19 juni 2015 nr. 30 (i kraft 1 jan 2016, tidligere § 3).</article></article></main>")
    data = law.encode()
    with tarfile.open(tmp_path / "laws.tar.bz2", "w:bz2") as pack:
        member = tarfile.TarInfo("nl/nl-20010101-001.xml")
        member.size = len(data)
        pack.addfile(member, io.BytesIO(data))
    acts = check.notes(tmp_path / "laws.tar.bz2", [L])[L]["1"]
    assert [a[:2] for a in acts] == [(SECOND, "2010-07-01"), (SILENT, "2016-01-01")]


def test_the_history_is_read_from_git_by_the_day_a_change_took_effect(tmp_path):
    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=x", "-c", "user.email=x@x.invalid", "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)

    def commit(act: str, day: str) -> None:
        git("add", "-A")
        git("commit", "-m", f"x\n\nIn-force: {day}", f"--author=Lov <{act}@lovdata.invalid>")

    git("init", "--quiet")
    file = tmp_path / NAME / "paragraf-1.md"
    file.parent.mkdir()
    file.write_text("# § 1. Formål\nKommunen skal gi hjelp.\n", "utf-8")
    commit("lov-" + FIRST, "2001-02-01")
    file.unlink()
    commit("lov-" + SECOND, "2010-07-01")
    rows = history.read(tmp_path, "HEAD", {L: NAME})
    assert [(r["act"], r["day"], r["number"], r["text"]) for r in rows] == [(FIRST, "2001-02-01", "1", "Kommunen skal gi hjelp."), (SECOND, "2010-07-01", "1", None)]
    with pytest.raises(history.SourceError):
        history.read(tmp_path, "HEAD", {L: "en-annen-lov"})
    pinned, asked = history.pin(rows, "HEAD"), []

    def get(address: str) -> str:
        asked.append(address)
        return "# § 1. Formål\nKommunen skal gi hjelp.\n"

    again = history.fetch(pinned, get)
    assert [{k: r[k] for k in a} for a, r in zip(again, rows)] == again and asked == [f"{history.RAW}/{rows[0]['commit']}/{NAME}/paragraf-1.md"]
    assert "Kommunen" not in json.dumps(pinned)
    with pytest.raises(history.SourceError, match="not the versions that were pinned"):
        history.fetch(pinned, lambda address: "# § 1. Formål\nNoe annet.\n")


def test_the_pinned_list_is_for_the_commit_in_the_code_and_holds_no_text():
    pinned = json.loads(history.PINNED.read_text("utf-8"))
    assert pinned["commit"] == history.COMMIT and {c["law"] for c in pinned["changes"]} == set(history.LAWS)
    assert all(set(c) == {"law", "commit", "day", "act", "folder", "files", "gone"} and re.fullmatch("[0-9a-f]{40}", c["commit"]) for c in pinned["changes"])


def test_a_night_without_lexifina_still_publishes(tmp_path):
    script = (ROOT / "scripts/netlify_build.sh").read_text("utf-8")
    beside = script[script.index("beside() {"):script.index('step "the sources that are asked')]
    asks = script[script.index("LEXDIR="):script.index("mkdir -p \"$LTI\"")] + script[script.index('rm -rf "$WORK/earlier-law"'):script.index('step "law graph"')]  # beside the law graph (issue #900)
    part = beside + asks + script[script.index('step "what sections said on earlier days'):script.index("# The laws and regulations each act says it repeals whole")]
    fake = tmp_path / "python"
    fake.write_text('#!/bin/sh\necho "$@" >> "$WORK/asked"\ncase "$*" in *" fetch "*) exit ${FETCH:-0};; *) echo "{}" > "$WORK/earlier-law/earlier_law_versions.json"; exit ${CHECK:-0};; esac\n', "utf-8")
    fake.chmod(0o755)
    run = ('set -euo pipefail\nstep() { :; }\nsource_failed() { :; }\nstored() { while [ "$1" != -- ]; do shift; done; shift; "$PYTHON" "$@"; }\nSTORE=""\nPACKS=packs\nlovtidend_packs=(--pack one --pack two)\n'
           + part + 'echo "ARGS" ${earlier_law[@]+"${earlier_law[@]}"}\n')
    env = {"PATH": os.environ["PATH"], "WORK": str(tmp_path), "PYTHON": str(fake)}
    for fault in ({"FETCH": "2"}, {"CHECK": "1"}, {"CHECK": "2"}):
        done = subprocess.run(["bash", "-c", run], env={**env, **fault}, capture_output=True, text=True, timeout=30)
        assert done.returncode == 0 and done.stdout.splitlines() == ["ARGS"] and "NO EARLIER LAW VERSIONS" in done.stderr
    done = subprocess.run(["bash", "-c", run], env=env, capture_output=True, text=True, timeout=30)
    assert done.stdout.splitlines() == [f"ARGS --earlier-law-versions {tmp_path}/earlier-law/earlier_law_versions.json"]
    last = (tmp_path / "asked").read_text("utf-8").splitlines()[-1]
    assert "--pack one --pack two" in last and f"--versions {tmp_path}/lexifina/lexifina_versions.jsonl" in last
    assert '${earlier_law[@]+"${earlier_law[@]}"}' in script[script.index("-m ogl_publish export"):]


def test_a_pack_that_is_not_there_stops_the_check_and_writes_nothing(tmp_path):
    (tmp_path / "v.jsonl").write_text(json.dumps({"as_of": "2026-10-29"}) + "\n" + json.dumps(ROWS[0]) + "\n", "utf-8")
    assert main(["check", "--versions", str(tmp_path / "v.jsonl"), "--laws", str(tmp_path / "no"), "--pack", str(tmp_path / "no"), "--out", str(tmp_path / "out")]) == 2
    assert not (tmp_path / "out").exists()


def test_the_run_reads_the_acts_only_the_notes_name_and_logs_a_fault_without_an_act(tmp_path, monkeypatch, capsys):
    (tmp_path / "v.jsonl").write_text(json.dumps({"repository": "r", "commit": "c", "licence": "l", "as_of": "2026-10-29"}) + "\n" + json.dumps(ROWS[0]) + "\n", "utf-8")
    asked = []
    monkeypatch.setattr(check, "notes", lambda pack, laws: {ROWS[0]["law"]: {"1-1": [("2001-01-01-1", None, "")]}})
    monkeypatch.setattr(check, "announcements", lambda packs, acts: asked.append(acts) or {})
    monkeypatch.setattr(check, "check", lambda *_: {"laws": {ROWS[0]["law"]: {"sections": {"1-1": {}}}}, "changes": {}, "held_back": [{"law": "law:x", "number": "2", "why": "ai_found_a_fault"}]})
    assert main(["check", "--versions", str(tmp_path / "v.jsonl"), "--laws", "x", "--pack", "x", "--out", str(tmp_path / "out")]) == 0
    assert asked == [{ROWS[0]["act"], "2001-01-01-1"}] and "law:x § 2: ai_found_a_fault\n" in capsys.readouterr().out


def test_the_list_of_what_an_ai_read_is_marked_and_holds_no_law_text():
    said = check.read_lines()
    assert said["review_status"] == "unreviewed" and said["generated_by"]["model"] and said["read_on"]
    assert all(set(v) == {"law", "number", "day", "act", "checksum", "why"} and v["why"] for v in said["versions"])
    assert [(g["number"], g["day"]) for g in said["gaps"]] == [("26-1", "2018-04-20"), ("34-7", "2009-01-01"), ("34-7", "2021-07-01")]
    assert not {(v["law"], v["number"]) for v in said["not_shown"]} & {(v["law"], v["number"]) for v in said["versions"]}


# --- what is exported -----------------------------------------------------------------------------------------------------------

def database(words: str) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute('CREATE TABLE "section" (id, document_id, number, text, status)')
    db.execute('INSERT INTO "section" VALUES (?, ?, ?, ?, ?)', ("s1", L, "1", words, "in_force"))
    return db


def file_of(found: dict) -> dict:
    return {"format": 1, "repository": "https://github.com/lexifina/norway-law", "commit": "abc", "licence": "CC0-1.0", "as_of": "2026-10-29", "read_by": {k: AI[k] for k in ("generated_by", "read_on", "review_status")}, **found}


def test_a_section_is_shown_only_when_the_newest_version_is_the_text_the_portal_has_or_had():
    files, about = earlierlaw.files(file_of(checked()), database("Kommunen skal gi god hjelp. Staten betaler for det."))
    [section] = files["data/earlier_law/law-2001-01-01-1.json"]["sections"].values()
    assert section["newest_is_today"] and about["sections"] == 1 and about["left_out"] == 0
    other = database("Kommunen kan gi hjelp.")
    files, about = earlierlaw.files(file_of(checked()), other)
    assert not files and about["left_out"] == 1 and about["documents"] == []
    files, about = earlierlaw.files(file_of(checked()), other, {"versions": {L: {"s1": [{"text": TWO[1]}]}}})
    [section] = files["data/earlier_law/law-2001-01-01-1.json"]["sections"].values()
    assert not section["newest_is_today"] and about["left_out"] == 0


def test_the_export_writes_the_versions_and_says_so_only_when_it_is_given_them(tmp_path):
    path = load(make_build(tmp_path / "in").write(tmp_path / "builds"), tmp_path / "served")
    db = sqlite3.connect(path)
    number, words = db.execute("SELECT number, text FROM section WHERE id = ?", (S1,)).fetchone()
    versions = [{"from": "2001-02-01", "to": "2010-07-01", "acts": [FIRST], "title": "Formål", "text": "Før.", "found": "whole"},
                {"from": "2010-07-01", "to": None, "acts": [SECOND], "title": "Formål", "text": words, "found": "whole"}]
    found = {"laws": {LAW: {"since": "2001-02-01", "sections": {number: {"number": number, "source": "c/x/paragraf-1.md", "versions": versions, "gaps": [], "formerly": [], "no_new_wording": []}}}}}
    (tmp_path / "e.json").write_text(json.dumps(file_of(found)), "utf-8")
    export(path, tmp_path / "with", earlier_law_versions=tmp_path / "e.json")
    export(path, tmp_path / "without")
    about = lambda name: json.loads((tmp_path / name / "data" / "build.json").read_text("utf-8"))
    assert about("with")["earlier_law"]["documents"] == [LAW] and about("without")["earlier_law"] is None
    assert about("with")["build"]["id"] == about("without")["build"]["id"]
    assert S1 in json.loads((tmp_path / "with" / "data" / "earlier_law" / f"{LAW.replace(':', '-')}.json").read_text("utf-8"))["sections"]


# --- what the page says ---------------------------------------------------------------------------------------------------------

def shown(found: dict, words: str = TWO[1], history_=None) -> str:
    files, _ = earlierlaw.files(file_of(found), database(words), history_)
    [content] = files.values()
    return text(render("earlierLaw", {"__args": [{**{k: v for k, v in content.items() if k != "sections"}, **content["sections"]["s1"]}]}))


@needs_node
def test_the_page_gives_the_days_the_act_and_both_sources():
    said = shown(checked())
    assert "1 tidligere ordlyd" in said and "1.2.2001 til og med 30.6.2010" in said and "Kommunen skal gi hjelp." in said
    assert "Lexifina" in said and "CC0 1.0" in said and "Lovdata" in said and "ingen offisiell utgave" in said and "Teksten før 1.2.2001" in said


@needs_node
def test_a_gap_is_said_to_be_one_and_no_text_is_given_for_it():
    gap = {"law": L, "number": "1", "act": "2005-06-17-9", "day": "2005-07-01", "quote": "I § 1 skal «hjelp» endres til «støtte»."}
    said = shown(checked(acts={**ACTS, "2005-06-17-9": [gap["quote"]]}, note=((SECOND, "2010-07-01", ""), ("2005-06-17-9", "2005-07-01", "")), ai={**AI, "gaps": [gap]}))
    assert "1.7.2005 til og med 30.6.2010: ordlyden mangler" in said and "1.2.2001 til og med 30.6.2005" in said and "En endring mangler" in said
    assert "Kunngjøringen sier:" in said and gap["quote"] in said


@needs_node
def test_a_section_that_never_changed_says_since_when_and_one_changed_after_says_that():
    assert "Ordlyden har vært den samme siden 1.2.2001" in shown(checked(ROWS[:1], note=()), ONE[1])
    assert "Den er endret etter det" in shown(checked(), "Kommunen kan gi hjelp.", {"versions": {L: {"s1": [{"text": TWO[1]}]}}})


@needs_node
def test_what_an_ai_read_is_marked_where_it_stands():
    line = {"law": L, "number": "1", "day": "2001-02-01", "act": FIRST, "checksum": check.checksum("Kommunen må gi hjelp."), "why": "x"}
    rows = [row(FIRST, "2001-02-01", ("Formål", "Kommunen må gi hjelp.")), row(SECOND, "2010-07-01", ("Formål", "Kommunen skal gi god hjelp."))]
    said = shown(checked(rows, ai={**AI, "versions": [line]}), "Kommunen skal gi god hjelp.")
    assert "KI (M 1) har lest den" in said and "Ikke validert" in said and "med et program." not in said


@needs_node
def test_todays_wording_and_a_section_that_went_out_are_marked_when_an_ai_read_them():
    now = "Kommunen skal gi billig hjelp."
    line = {"law": L, "number": "1", "day": "2010-07-01", "act": SECOND, "checksum": check.checksum(now), "why": "x"}
    said = shown(checked([ROWS[0], row(SECOND, "2010-07-01", ("Formål", now))], ai={**AI, "versions": [line]}), now)
    top = said[said.index("Dagens ordlyd har stått siden"):]
    assert top.index("KI (M 1) har lest den") < top.index("Vis hva som ble endret") and "Resten er lest av KI" in said and "med et program." not in said
    out = checked([ROWS[0], row(SECOND, "2010-07-01", None)], ai={**AI, "versions": [{**line, "checksum": check.checksum(None)}]})
    assert out["laws"][L]["sections"]["1"]["source"] == f"c/lover/{NAME}/paragraf-1.md"
    said = shown(out, "")
    assert "Paragrafen gikk ut" in said and "KI (M 1) har lest det i kunngjøringen" in said and "Ikke validert" in said


@needs_node
def test_an_act_an_ai_says_gave_no_new_words_is_told_as_the_ais_reading():
    note = ((SECOND, "2010-07-01", ""), (SILENT, "2015-07-01", "(ikr. 1 juli 2015)"))
    said = shown(checked(note=note, ai={**AI, "no_new_wording": [{"law": L, "number": "1", "act": SILENT, "why": "x"}]}), TWO[1])
    assert "Vi viser ingen ny ordlyd derfra. KI (M 1) har lest kunngjøringen" in said and "med et program." not in said
