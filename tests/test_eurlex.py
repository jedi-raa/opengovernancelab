"""The connector for the EU's newest acts and the step that ties them to Norwegian documents (issue #577). No network."""

from __future__ import annotations

import json

import pytest

from eurlex import __main__ as entry
from eurlex import newacts
from ogl_publish.steps import euchanges

TITLE = "Directive (EU) 2026/101 of the European Parliament and of the Council of 2 March 2026 on trials"
AT = "2026-12-27T00:00:00Z"


def answer(rows: list[dict]) -> tuple[int, bytes]:
    return 200, json.dumps({"results": {"bindings": [{k: {"value": v} for k, v in r.items()} for r in rows]}}).encode()


def test_a_record_holds_what_the_answers_say_and_a_corrigendum_is_no_act():
    acts = [{"celex": "32026L0101", "adopted": "2026-03-02", "title": TITLE + "#(Text with EEA relevance)", "end": "9999-12-31"}, {"celex": "32026L0101R(01)", "adopted": "2026-04-01", "title": "Corrigendum"},
            {"celex": "32026R0102", "adopted": "2026-03-03"}]
    changes = {"amends": [{"celex": "32026L0101", "changed": "32009L0103"}, {"celex": "32026L0101", "changed": "32026L0101"}, {"celex": "32026L0101", "changed": "32009L0103R(02)"}], "repeals": []}
    decisions = [{"celex": "32026L0101", "decision": "22026D0011", "decided": "2026-06-12", "name": "Decision No 11/2026"}, {"celex": "32026L0101", "decision": "22026D0011R(01)", "decided": "2026-01-01"}]
    first, second = newacts.records(acts, changes, decisions, AT)
    assert (first["celex"], first["end_of_validity"], first["by_parliament_and_council"], first["changes"]) == ("32026L0101", None, True, [{"celex": "32009L0103", "how": "amends"}])
    assert [(d["celex"], d["decided"]) for d in first["decisions"]] == [("22026D0011", "2026-06-12")] and first["document_url"].endswith("CELEX:32026L0101")
    assert second["document_title"] is None and second["by_parliament_and_council"] is False


def test_an_act_that_only_names_one_of_parliaments_is_not_parliaments():
    title = "Commission Implementing Regulation (EU) 2026/102 of 3 March 2026 laying down rules for Regulation (EU) 2019/1 of the European Parliament and of the Council"
    assert not newacts.BY_PARLIAMENT.match(title) and newacts.BY_PARLIAMENT.match(TITLE)


def test_a_day_that_is_not_a_day_never_reaches_the_question():
    with pytest.raises(ValueError):
        newacts.acts_query('2026-01-01" } #')
    with pytest.raises(ValueError):
        newacts.changes_query("cites", "2026-01-01")


def test_a_full_answer_is_followed_by_the_next_part(monkeypatch):
    monkeypatch.setattr(newacts, "ROWS", 2)
    parts, asked = [answer([{"a": "1"}, {"a": "2"}]), answer([{"a": "3"}])], []
    fetcher = entry.Fetcher(http=lambda address: parts.pop(0), sleep=lambda s: None)
    assert [r["a"] for r in fetcher.all(lambda offset: asked.append(offset) or "q")] == ["1", "2", "3"] and asked == [0, 2]


@pytest.mark.parametrize(("answers", "requests"), [([(403, b"")], 1), ([(503, b"")] * 4, 4), ([(200, b"<html>")], 1)])
def test_a_refusal_is_not_asked_again_and_a_busy_source_is_asked_four_times(answers, requests):
    waiting = list(answers)
    fetcher = entry.Fetcher(http=lambda address: waiting.pop(0), sleep=lambda s: None)
    with pytest.raises(entry.SourceError):
        fetcher.ask("q")
    assert fetcher.requests == requests


def test_a_short_list_or_one_without_changes_is_not_ok(tmp_path):
    fetcher = entry.Fetcher(http=lambda address: answer([{"celex": "32026L0101", "adopted": "2026-03-02", "title": TITLE}] if "expression_title" in address and "CMT_MIX" not in address else []), sleep=lambda s: None)
    manifest = entry.run_new_acts(tmp_path, fetcher=fetcher, since="2026-01-01", retrieved_at=AT)
    assert manifest["ok"] is False and manifest["failures"] == ["too_few_acts: 1", "no_act_has_changes", "no_act_has_decisions"] and (tmp_path / entry.RECORDS_FILE).exists()


@pytest.mark.parametrize(("written", "number"), [("32019r0628*", "32019R0628"), ("32019r0628r(01)", "32019R0628"), ("32009l0103", "32009L0103"), ("32023d0063(01)", "32023D0063(01)")])
def test_a_link_in_the_packs_and_a_number_at_the_eu_are_the_same_act(written, number):
    assert euchanges.number_of(written) == number


def record(celex: str, **more) -> dict:
    return {"celex": celex, "document_title": f"Commission Regulation (EU) 2026/{int(celex[6:10])} of 2 March 2026 on trials", "document_url": "https://eur-lex.europa.eu/", "kind": "regulation", "adopted": "2026-03-02",
            "end_of_validity": None, "by_parliament_and_council": False, "changes": [], "decisions": [], **more}


def test_only_acts_that_say_something_to_a_norwegian_reader_are_kept_and_the_rest_are_counted():
    mentions = [{"act": "32009l0103*", "relation": "carries_out", "document_id": "law:a"}, {"act": "32010r0001", "relation": "names", "document_id": "law:b"}, {"act": "32026r0005", "relation": "names", "document_id": "law:b"}]
    touched = [{"celex": "32009L0103", "how": "amends"}]
    rows, left = euchanges.rows_of([record("32026R0001", changes=touched), record("32026R0002", by_parliament_and_council=True), record("32026R0003", changes=[{"celex": "32010R0001", "how": "amends"}]),
                                    record("32026R0004", changes=touched, end_of_validity="2026-12-26"), record("32026R0005", changes=touched), record("32026R0006", changes=touched, document_title=None)],
                                   mentions, {"law:a"}, "2026-12-27")
    assert [(r["celex"], r["documents"], r["may_concern_kommuner"]) for r in rows] == [("32026R0001", ["law:a"], True), ("32026R0002", [], False)]
    assert left == {"detailed_rules_that_change_nothing_carried_out": 1, "no_longer_valid": 1, "named_by_a_norwegian_document": 1, "without_an_english_title": 1}


def test_a_title_that_does_not_follow_the_pattern_gives_no_subject_and_no_guess():
    assert euchanges.named("Something else entirely", "regulation", "32026R0007") == ("Forordning (EU) 2026/7", None)
