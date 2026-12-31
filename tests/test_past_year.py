"""What changed in the last twelve months, and the picture of it at the top of "Lovendringer" (issue #945)."""

from __future__ import annotations

import json
import shutil

import pytest
from ogl_publish.steps import pastyear
from test_portal_coming_changes import entry
from test_portal_law_changes import AREA, LAW, act, bill, consultation, drawn
from test_rundskriv_comments_portal import find, render, text

LAW_ID, REG, NEW, OLD, GRUNNLOV = "law:2001-01-01-1", "forskrift:2002-02-02-2", "forskrift:2026-03-03-3", "forskrift:1999-01-01-9", "law:1814-05-17-0"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")


class Small:
    """As much of a build as the step reads."""

    def __init__(self, **rows):
        self.given = {"document": [], "document_change": [], "section_change": [], "eu_act_mention": [], **rows}
        self.tables, self.notes, self.failed = self.given, {}, []

    def rows(self, name):
        return self.given[name]

    def add(self, table, rows):
        self.added = {**getattr(self, "added", {}), table.name: rows}
        self.out = self.added["past_year_change"]

    def check_none(self, name, offending):
        if offending:
            self.failed.append(name)


def document(ident: str, own: str = "2001-01-01", as_of: str = "2026-12-27") -> dict:
    return {"id": ident, "kind": ident.split(":")[0], "in_force_as_of": as_of, "date_in_force_raw": own}


def made(**rows) -> tuple[Small, list[tuple]]:
    build = Small(**rows)
    pastyear.run(build, {})
    return build, [(r["date"], r["document_id"], r["came_from"], r["is_new"], r["read_from"]) for r in build.out]


def test_the_twelve_months_end_on_the_day_of_the_pack_and_hold_no_day_outside():
    assert pastyear.a_year_before("2026-12-27") == "2025-12-28" and pastyear.a_year_before("2028-02-29") == "2027-03-01" and pastyear.a_year_before("2027-02-28") == "2026-03-01"
    header = [{"document_id": REG, "act_id": f"forskrift:{day}-{n}", "from_date": None, "in_force": day} for n, day in enumerate(("2025-12-27", "2025-12-28", "2026-12-27", "2026-12-28"), 1)]
    build, rows = made(document=[document(REG)], document_change=header)
    assert [r[0] for r in rows] == ["2025-12-28", "2026-12-27"] and build.failed == [] and build.notes["past_year"]["from"] == "2025-12-28"


def test_the_longer_list_has_the_same_changes_and_those_since_2014_with_no_day_on_the_day_of_the_act():
    note = "Endret ved lover 19 juni 2015 nr. 48 (i kraft 1 juli 2015), 3 mars 2016 nr. 7, 5 mai 2013 nr. 2."
    acts = ("law:2015-06-19-48", "law:2016-03-03-7", "law:2013-05-05-2")
    build, year = made(document=[document(LAW_ID), document(NEW, "2026-03-03")], section_change=[{"document_id": LAW_ID, "act_id": a, "note": note, "role": "amending_act"} for a in acts])
    rows = [(r["date"], r["document_id"], r["act_id"], r["read_from"]) for r in build.added["law_change_since_2014"]]
    assert rows == [("2015-07-01", LAW_ID, acts[0], "note"), ("2016-03-03", LAW_ID, acts[1], "adopted"), ("2026-03-03", NEW, NEW, "own_day")] and build.failed == []
    assert [r[1] for r in year] == [NEW]   # the list of the last twelve months never uses the day of adoption


def test_an_act_whose_day_is_not_decided_has_changed_nothing_yet():
    """Issue #1090: "i kraft fra den tid Kongen bestemmer" was shown as a change on the day the act was adopted."""
    note = "Endres ved lov 19 juni 2026 nr. 34 (i kraft fra den tid Kongen bestemmer), 20 juni 2025 nr. 40 (i kraft frå den tid Kongen fastset), 3 mars 2016 nr. 7, 5 mai 2017 nr. 2 (tidligere § 4)."
    acts = ("law:2026-06-19-34", "law:2025-06-20-40", "law:2016-03-03-7", "law:2017-05-05-2")
    assert [pastyear.waits(a, [note]) for a in acts] == [True, True, False, False]
    coming = [{"document_id": LAW_ID, "act_id": acts[0], "timing": "not_decided"}]
    build, year = made(document=[document(LAW_ID)], section_change=[{"document_id": LAW_ID, "act_id": a, "note": note, "role": "amending_act"} for a in acts], coming_change=coming)
    assert [(r["date"], r["act_id"], r["read_from"]) for r in build.added["law_change_since_2014"]] == [("2016-03-03", acts[2], "adopted"), ("2017-05-05", acts[3], "adopted")] and year == [] and build.failed == []


SKATT = ("Tilføyd ved lov 12 jan 2024 nr. 2 (med virkning fra inntektsåret 2024).", "Endres ved lov 12 jan 2024 nr. 2 (i kraft fra den tid Kongen bestemmer).")
PAPIR = "Endret ved lov 24 april 2020 nr. 32 . Endres ved lov 24 april 2020 nr. 32 (ikr. fra den tid Kongen bestemmer, fjerde ledd tredje punktum oppheves.)."


def test_an_act_with_a_part_that_applies_has_changed_something_though_the_rest_waits():
    """QA on PR 1104, word for word from skatteloven and verdipapirhandelloven."""
    tax, paper = "law:2024-01-12-2", "law:2020-04-24-32"
    assert not pastyear.waits(tax, SKATT) and pastyear.waits(tax, SKATT[1:]) and not pastyear.waits(paper, [PAPIR])
    rows = [{"document_id": LAW_ID, "act_id": act, "note": note, "role": "amending_act"} for act, note in ((tax, SKATT[0]), (tax, SKATT[1]), (paper, PAPIR))]
    build, _ = made(document=[document(LAW_ID)], section_change=rows, coming_change=[{"document_id": LAW_ID, "act_id": act, "timing": "not_decided"} for act in (tax, paper)])
    assert [(r["act_id"], r["read_from"]) for r in build.added["law_change_since_2014"]] == [(paper, "adopted"), (tax, "adopted")] and build.failed == []


def test_an_act_can_wait_for_something_else_than_the_king_and_its_name_in_another_acts_bracket_says_nothing():
    assert pastyear.waits("law:2023-06-20-81", ["Endres ved lov 20 juni 2023 nr. 81 (i kraft samtidig som endringene av 30. september 2015 og 26. september 2018 i Overenskomst om internasjonal jernbanetrafikk iflg. res. 20 juni 2023 nr. 957)."])
    inside = "Endres ved lov 20 des 2022 nr. 120 (i kraft fra den tid Kongen bestemmer), 16 juni 2023 nr. 40 (i kraft når tilføyelsen ved lov 20 des 2022 nr. 120 trer i kraft)."
    assert pastyear.waits("law:2022-12-20-120", [inside]) and pastyear.waits("law:2023-06-16-40", [inside])
    assert not pastyear.waits("law:2016-03-03-7", ["Endret ved lov 3 mars 2016 nr. 7."]) and not pastyear.waits("law:2016-03-03-7", ["Endret ved lov 3 mars 2016 nr. 71 (i kraft fra den tid Kongen bestemmer)."])


def test_the_build_stops_when_what_waits_is_told_as_changed(monkeypatch):
    note, act = "Endres ved lov 19 juni 2026 nr. 34 (i kraft fra den tid Kongen bestemmer).", "law:2026-06-19-34"
    given = {"document": [document(LAW_ID)], "section_change": [{"document_id": LAW_ID, "act_id": act, "note": note, "role": "amending_act"}], "coming_change": [{"document_id": LAW_ID, "act_id": act, "timing": "not_decided"}]}
    assert made(**given)[0].failed == []
    monkeypatch.setattr(pastyear, "waits", lambda act, notes: False)
    failed = made(**given)[0].failed
    assert len(failed) == 1 and "not decided" in failed[0]


def test_a_day_is_taken_only_from_the_acts_own_bracket():
    note = "Endret ved lover 19 juni 2026 nr. 48 (i kraft 1 juli 2026 iflg. res. 19 juni 2026 nr. 900), 20 juni 2025 nr. 5 (i kraft 1 jan 2026), 3 mars 2026 nr. 7."
    assert pastyear.days_of("law:2026-06-19-48", [note]) == {"2026-07-01"} and pastyear.days_of("law:2025-06-20-5", [note]) == {"2026-01-01"}
    assert pastyear.days_of("law:2026-03-03-7", [note]) == set() and pastyear.days_of("law:2026-06-19-4", [note]) == set()   # nr. 4 is not nr. 48
    assert pastyear.days_of("law:2020-06-19-81", ["19 juni 2020 nr. 81 (ikr. 1 juli 2020 iflg. res. 19 juni 2020 nr. 1252)."]) == {"2020-07-01"}   # the older way to write it
    changes = [{"document_id": LAW_ID, "act_id": a, "note": note, "role": "amending_act"} for a in ("law:2026-06-19-48", "law:2025-06-20-5", "law:2026-03-03-7")]
    changes.append({"document_id": LAW_ID, "act_id": "forskrift:2026-06-19-900", "note": note, "role": "commencement"})   # it only sets a day, and is no change without one
    build, rows = made(document=[document(LAW_ID)], section_change=changes)
    assert rows == [("2026-01-01", LAW_ID, "storting", 0, "note"), ("2026-07-01", LAW_ID, "storting", 0, "note")] and build.notes["past_year"]["acts_of_the_year_without_a_day"] == 1


def test_a_change_of_the_title_alone_is_a_change_of_the_law():
    title = {"document_id": LAW_ID, "section_id": None, "stands_under": "title", "act_id": "law:2025-06-20-82", "role": "amending_act", "note": "Lovens tittel endret ved lov 20 juni 2025 nr. 82 (i kraft 1 okt 2026 iflg. res. 11 sep 2026 nr. 1775)."}
    ahead = {**title, "act_id": "law:2026-06-19-48", "note": "Lovens tittel endres ved lov 19 juni 2026 nr. 48 (i kraft 1 jan 2027 iflg. res. 13 nov 2026 nr. 2341)."}
    build, rows = made(document=[document(LAW_ID)], section_change=[title, ahead])
    assert rows == [("2026-10-01", LAW_ID, "storting", 0, "note")] and build.failed == []
    assert [(r["date"], r["act_id"], r["read_from"]) for r in build.added["law_change_since_2014"]] == [("2026-10-01", "law:2025-06-20-82", "note")]


def test_the_day_can_stand_in_the_second_bracket_and_the_act_be_written_with_a_dot():
    assert pastyear.days_of("law:2015-01-23-4", ["Lovens tittel endret ved lov 23 jan 2015 nr. 4 (korttittel tilføyd)(ikr. 1 juli 2015 iflg. res. 12 mai 2015 nr. 494)."]) == {"2015-07-01"}
    assert pastyear.days_of("law:2015-01-23-4", ["Endret ved lover 23 jan 2015 nr. 4 (korttittel tilføyd), 17 juni 2016 nr. 32 (i kraft 1 juli 2016)."]) == set()
    assert pastyear.days_of("law:2024-06-14-38", ["Endra ved lov 14. juni 2024 nr. 38 (i kraft 1 juli 2024)."]) == {"2024-07-01"}
    assert pastyear.waits("law:2015-01-23-4", ["Lovens tittel endret ved lov 23 jan 2015 nr. 4 (korttittel tilføyd) (i kraft fra den tid Kongen bestemmer)."])


def test_a_regulation_a_note_only_points_to_has_not_changed_the_law():
    """QA on PR 947: integreringsloven was shown as changed by the regulation its note sends the reader to."""
    act, note = "forskrift:2026-06-12-1077", "Endret ved lov 20 juni 2025 nr. 5 (i kraft 1 jan 2026). Se forskrifter 1 juli 2021 nr. 2334, 12 juni 2026 nr. 1077 (i kraft 1 juli 2026) for overgangsregler."
    named = [{"document_id": LAW_ID, "act_id": act, "note": note, "role": role} for role in ("not_read", "reference", "corresponds_to", "changed_the_amending_act", "commencement")]
    build, rows = made(document=[document(LAW_ID)], section_change=[*named, {"document_id": LAW_ID, "act_id": "law:2025-06-20-5", "note": note, "role": "amending_act"}])
    assert rows == [("2026-01-01", LAW_ID, "storting", 0, "note")] and build.failed == [] and build.notes["past_year"]["acts_of_the_year_without_a_day"] == 0


def test_where_a_change_came_from_is_said_only_as_far_as_it_is_known():
    """The EU is named for a new regulation that carries out an EU act, never for a change in an older one. Grunnloven is changed by Stortinget, though Lovdata numbers the act as a regulation."""
    mention = [{"document_id": d, "relation": "carries_out", "basis": "header_eea_reference"} for d in (NEW, REG)]
    header = [{"document_id": REG, "act_id": "forskrift:2026-05-05-5", "from_date": None, "in_force": "2026-05-05"}, {"document_id": GRUNNLOV, "act_id": "forskrift:2026-06-06-6", "from_date": None, "in_force": "2026-06-06"}]
    build, rows = made(document=[document(REG), document(NEW, "2026-03-03, 2026-09-01"), document(OLD, "1999-01-01, 2026-04-04"), document(GRUNNLOV, "1814-05-17")], document_change=header, eu_act_mention=mention)
    assert rows == [("2026-03-03", NEW, "eu", 1, "own_day"), ("2026-05-05", REG, "ministry", 0, "header"), ("2026-06-06", GRUNNLOV, "storting", 0, "header")] and build.failed == []


def test_a_build_without_a_day_for_its_pack_has_an_empty_list():
    build, rows = made(document=[document(REG, as_of=None)])
    assert rows == [] and build.failed == [] and build.notes["past_year"]["to"] is None


# ---- the picture ----

def sort_and(code: str, **given) -> object:
    whole = {"coming": [], "bills": [], "hearings": {"storting_hearings": [], "ministry_consultations": given.pop("sent", [])}, "areas": [AREA], "types": [], "eu": {"acts": given.pop("eu", []), "documents": {}}, **given}
    return json.loads(text(render(f"(a => {{ const s = lawChanges.sorted(a, 'alle', null, {4_102_488_000_000}), out = ({code})(s); return el('p', {{}}, JSON.stringify(out)); }})", whole)))


@needs_node
def test_every_row_of_the_steps_is_one_dot_with_its_source_and_where_it_lands():
    rows = {"coming": [entry(date="2100-02-02"), entry(date=None, kind="forskrift", document_id=REG)], "bills": [bill("c:1", laws=[LAW], events=("2100-03-01",))], "sent": [consultation("a", "2100-01-05")], "eu": [act("1", (REG,)), act("2")]}
    dots = sort_and("s => lawPicture.dots(s).map(d => [d.step, d.from, d.date, d.lands])", **rows)
    lands = LAW["document_id"]
    assert dots == [["dated", "storting", "2100-02-02", [entry()["document_id"]]], ["undated", "ministry", None, [REG]], ["bills", "storting", "2100-03-01", [lands]], ["open", "ministry", "2100-01-05", []], ["eu", "eu", None, [REG]], ["eu", "eu", None, []]]


@needs_node
def test_the_calendar_has_seven_columns_at_most_and_loses_no_day():
    days = ["2100-01-02", *["2100-07-01"] * 9, "2100-02-10", "2100-04-20", "2100-08-08", "2100-11-11", "2101-02-02", "2101-06-06", "2102-01-01", "2109-01-01"]
    columns = sort_and("s => lawPicture.columns(lawPicture.dots(s), s.today).map(c => [c.name, c.up.length, c.down.length])", coming=[entry(date=d) for d in days], sent=[consultation("a", "2100-02-05")])
    assert len(columns) <= 7 and sum(c[1] for c in columns) == len(days) and sum(c[2] for c in columns) == 1
    assert columns[0] == ["2.1.", 1, 0] and ["1.7.", 9, 0] in columns and columns[-1][0] == "senere"
    assert sort_and("s => lawPicture.columns(lawPicture.dots(s), s.today)") == []


@needs_node
def test_the_last_year_stands_month_by_month_with_no_dot_on_another():
    rows = [{"date": f"2026-{m:02d}-01"} for m, n in ((1, 480), (2, 3), (12, 40)) for _ in range(n)]
    found = json.loads(text(render("(rows => el('p', {}, JSON.stringify(((m) => [m.cols.map(c => [c.name, c.rows.length]), rows.map(r => r.stack)])(lawPicture.months(rows)))))", {"__args": [rows]})))
    assert found[0] == [["jan", 480], ["feb", 3], ["des", 40]] and len({(round(x, 2), round(y, 2)) for x, y in found[1]}) == len(rows)
    assert all(10 <= x <= 550 and 60 <= y <= 450 for x, y in found[1])


@needs_node
def test_the_panel_never_says_more_than_is_known_of_where_a_change_lands():
    names = "id => ({'forskrift:2002-02-02-2': {name: 'Prøveforskriften'}, 'law:2001-01-01-1': {name: 'Prøveloven'}})[id]"
    said = sort_and(f"s => lawPicture.dots(s).map(d => {{ const walk = n => typeof n === 'string' ? n : n.nodeType === 3 ? n.text : n.children.map(walk).join(''); return lawPicture.sayDot(d, {names}).map(walk).join(' '); }})",
                    coming=[entry(date="2100-02-02", document_id=REG)], bills=[bill("c:1", laws=[LAW]), bill("c:2")], sent=[consultation("a", "2100-01-05")], eu=[act("1", (REG,))])
    change, named, unnamed, sent, eu = said
    assert "Lander i: Prøveforskriften." in change and "Ikke validert" not in change
    assert "Nevner: Prøveloven. Vi vet ikke om noe blir endret." in named and "Ikke validert" in named and "Vi vet ikke ennå hvor den lander." in unnamed
    assert "så vi vet ikke hvor den lander. Den kommer fra Kunnskapsdepartementet." in sent and "frist 5. januar 2100" in sent
    assert "Kan berøre: Prøveforskriften. Et mulig sted, ikke et sikkert" in eu and "Ikke validert" in eu


@needs_node
def test_the_picture_is_on_the_page_with_the_counts_of_the_steps_and_gone_when_nothing_waits():
    page = drawn(bills=[bill("c:1", laws=[LAW], may_concern_kommuner=True)], sent=[consultation("a", "2100-01-05")])
    assert "PyramideKalender" in page and "Departementene 1" in page and "Stortinget 1" in page and "Kan angå kommuner 1" in page
    assert "PyramideKalender" not in drawn()


@needs_node
def test_a_rule_says_when_it_was_changed_last_and_what_waits_for_it():
    rule = {"id": REG, "t": "forskrift", "name": "Prøveforskriften", "past": [{"date": "2026-01-01", "is_new": True}, {"date": "2026-05-05", "is_new": False}]}
    said = text(render("(n => el('div', {}, lawPicture.sayRule(n, 2)))", {"__args": [rule]}))
    assert "Endret 5. mai 2026." in said and "Kjent med 2 endringer det siste året." in said and "2 endringer og forslag venter" in said
    assert "Vi fant ingen endring det siste året." in text(render("(n => el('div', {}, lawPicture.sayRule(n, 0)))", {"__args": [{**rule, "past": []}]}))
    assert find(render("(n => el('div', {}, lawPicture.sayRule(n, 0)))", {"__args": [rule]}), "a")[0]["attrs"]["href"].startswith("#document/")
