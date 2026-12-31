"""Issue #1168: "Hvis loven endres" names the services a regulation issued under the whole law leads to, and which regulation that is.

The case is the one in the issue, from the build of 28 December 2026: forskrift om engangsavgift på motorvogner (``forskrift:2001-03-19-268``)
states motorkjøretøy- og båtavgiftsloven (``law:1959-06-19-2``) as its legal basis, and no section of it. Two services are tied to sections of
the regulation, «Engangsavgift for kjøretøy» to § 1-2 and «Fritak eller reduksjon i engangsavgift» to § 4-9 (``core/publish/drafts/service_types.jsonl``).
The tables below hold those rows alone; the ties are a model's and unreviewed, as in the build.
"""

from __future__ import annotations

import json
import sqlite3

from ogl_publish import consequence

LAW, REG = "law:1959-06-19-2", "forskrift:2001-03-19-268"
LAW_1, REG_1_2, REG_4_9 = "section:1959-06-19-2:paragraf-1", "section:2001-03-19-268:paragraf-1-2", "section:2001-03-19-268:paragraf-4-9"
DUTY, RELIEF = "service_type:stat-engangsavgift-for-kjoeretoey", "service_type:stat-fritak-eller-reduksjon-i-engangsavgift"
MADE = json.dumps({"model": "Claude Opus", "version": "5.6"})


def database(*, also_a_section: bool = False) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.executescript('CREATE TABLE "section" (id TEXT, document_id TEXT, ordinal INTEGER);'
                     'CREATE TABLE "reference" (id INTEGER, type TEXT, from_document_id TEXT, from_section_id TEXT, to_id TEXT, to_document_id TEXT, to_kind TEXT);'
                     'CREATE TABLE "service_type_basis" (section_id TEXT, service_type_id TEXT, source TEXT);'
                     'CREATE TABLE "service_type_source" (service_type_id TEXT, source TEXT, generated_by TEXT, written_on TEXT);')
    db.executemany('INSERT INTO "section" VALUES (?, ?, ?)', [(LAW_1, LAW, 1), (REG_1_2, REG, 1), (REG_4_9, REG, 2)])
    references = [(1, "HJEMLER", REG, None, LAW, LAW, "document")]   # the regulation's header: «Hjemmel: Fastsatt med hjemmel i lov 19. juni 1959 nr. 2»
    if also_a_section:
        references.append((2, "HJEMLER", REG, None, LAW_1, LAW, "section"))
    db.executemany('INSERT INTO "reference" VALUES (?, ?, ?, ?, ?, ?, ?)', references)
    db.executemany('INSERT INTO "service_type_basis" VALUES (?, ?, ?)', [(REG_1_2, DUTY, "own_page"), (REG_4_9, RELIEF, "own_page")])
    db.executemany('INSERT INTO "service_type_source" VALUES (?, ?, ?, ?)', [(DUTY, "own_page", MADE, "2026-12-27"), (RELIEF, "own_page", MADE, "2026-12-27")])
    return db


KNOWN = {DUTY: {"id": DUTY, "label": "Engangsavgift for kjøretøy"}, RELIEF: {"id": RELIEF, "label": "Fritak eller reduksjon i engangsavgift"}}


def answer(db: sqlite3.Connection, sections: list[str], whole: bool) -> dict:
    parts = consequence.Parts(db).of(LAW)
    return consequence.answer_of(parts, sections, set(), KNOWN, [LAW], whole=whole)


def test_the_services_of_a_regulation_under_the_whole_law_are_in_the_answer_for_the_law_with_the_regulation_named():
    db = database()
    assert consequence.Parts(db).of(LAW)[LAW]["further"] == [[DUTY, "whole", 1, REG, None, "Claude Opus", "5.6", "2026-12-27"],
                                                              [RELIEF, "whole", 1, REG, None, "Claude Opus", "5.6", "2026-12-27"]]
    law = answer(db, [LAW_1], whole=True)
    assert law["regulations"] == [REG] and law["services"] == []
    assert [(row["id"], row["how"], row["through_document_id"], row["through_section_id"], row["links"], row["review_status"]) for row in law["further"]] == [
        (DUTY, "whole", REG, None, 1, "unreviewed"), (RELIEF, "whole", REG, None, 1, "unreviewed")]


def test_a_section_of_the_law_is_not_given_what_names_the_law_as_a_whole():
    section = answer(database(), [LAW_1], whole=False)
    assert section["further"] == [] and section["naming_the_whole"]["regulations"] == [REG]


def test_a_regulation_that_names_a_section_too_is_reached_through_that_section_and_counted_once():
    law = answer(database(also_a_section=True), [LAW_1], whole=True)
    assert [(row["id"], row["how"], row["links"]) for row in law["further"]] == [(DUTY, "under", 1), (RELIEF, "under", 1)]
