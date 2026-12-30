"""The stack of laws since 2001: how long the sections were, which laws are counted, and the picture on "Lovendringer" (issue #963)."""

from __future__ import annotations

import json
import shutil
from types import SimpleNamespace

import pytest
from lovtidend import lengths
from ogl_publish.steps import lawstack
from test_past_year import Small
from test_rundskriv_comments_portal import render, text

A, B, GONE, OLD, NEXT = "law:1999-07-02-63", "law:2010-06-25-28", "law:2003-05-09-30", "law:1980-06-13-24", "law:2026-06-19-70"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")


def article(number: str, words: str) -> str:
    return f'<article class="legalArticle" data-name="§{number}"><h3>§ {number}. Tittel</h3><article class="legalP">{words}</article></article>'


# --- the connector: what an act says about length ---

def test_an_acts_own_sections_are_counted_without_their_headings():
    markup = "<main><section class=\"section\">" + article("1", "Ti tegn &aelig;.") + article("2 a", "Kort.") + "</section></main>"
    assert lengths.own_sections(markup) == [["1", len("Ti tegn æ.")], ["2a", 5]]


def test_the_new_words_are_counted_for_the_law_and_the_section_they_belong_to():
    lines = ["I lov 2. juli 1999 nr. 63 om pasientrettigheter gjøres følgende endringer:", "§ 3-1 skal lyde:", "Tolv tegn her", "og fem", "§ 3-2 nytt tredje ledd skal lyde:", "Nytt",
             "§ 3-3 første ledd skal lyde:", "Bytt", "§ 3-4 oppheves.", "§ 3-5 andre ledd oppheves.", "I lov 25. juni 2010 nr. 28 gjøres følgende endringer:", "Ny § 7 a skal lyde:", "Ny her"]
    markup = "<main><section>" + "".join(f"<p>{line}</p>" for line in lines) + "</section></main>"
    said = [(law, number, what) for law, number, what, _ in lengths.wordings(markup)]
    assert said == [(A, "3-1", "whole"), (A, "3-2", "add"), (A, "3-3", "part"), (A, "3-4", "gone"), (A, "3-5", "cut"), (B, "7a", "whole")]
    assert {number: n for _, number, _, n in lengths.wordings(markup)}["3-2"] == len("Nytt") and lengths.wordings("<main><section><p>§ 1 skal lyde:</p><p>Ord</p></section></main>") == []   # no law is named, so nothing is guessed


def test_a_repeal_with_a_later_day_for_some_sections_is_noticed():
    said = "Fra samme tidspunkt trer opphevingen av lov 9. juni 1903 nr. 7 om Statskontrol med Skibes Sjødygtighed m.v. § 4 første ledd bokstav a, § 5 og §§ 17 til 23 i kraft."
    whole = "Fra den tid loven trer i kraft oppheves følgende lover: lov 9. juni 1903 nr. 7 om Statskontrol med Skibes Sjødygtighed m.v. Opphevingen av lov 9. juni 1903 nr. 7 trer i kraft straks, og lov 1. juni 1990 nr. 2 § 3 trer i kraft."
    assert lengths.kept_back(f"<main><p>{said}</p></main>") == ["law:1903-06-09-7"] and lengths.kept_back(f"<main><p>{whole}</p></main>") == []


# --- the step ---

def test_the_length_is_worked_out_from_today_and_back():
    events = [("2005-01-01", "law:a"), ("2012-01-01", "law:b"), ("2020-01-01", "law:c")]
    rows, measured = lawstack.lengths_of(300, events, {"law:a": [("whole", 150)], "law:c": [("add", 100)]}, "1999-01-01", 90, None)
    assert rows == [["1999-01-01", 90, "announced"], ["2005-01-01", 150, "wording"], ["2012-01-01", 200, "carried"], ["2020-01-01", 300, "added"]] and measured == 2
    assert lawstack.lengths_of(80, [("2012-01-01", "law:b")], {}, "1999-01-01", None, "2012-01-01") == ([["2012-01-01", 80, "added"]], 1)   # it was not there before
    assert lawstack.lengths_of(80, [("2004-01-01", "law:b")], {"law:b": [("whole", 80)]}, "2005-01-01", 50, None)[0] == [["2005-01-01", 80, "today"]]   # changed before the law began to apply


@pytest.mark.parametrize(("title", "is_one"), [("Pasient- og brukerrettighetsloven", True), ("Lov om endringer i skatteloven", False), ("Lov om endring av straffeloven", False), ("Lov om oppheving av jordlova § 5", False),
                                              ("Midlertidig lov om utsatt frist", False), ("Lov om lønnsnemndbehandling av arbeidstvisten", False), ("Lov om vern mot smittsomme sykdommer", True), (None, False),
                                              ("Lov om fastsetjing og endring av kommune- og fylkesgrenser (inndelingslova)", True), ("Lov om fastsetjing og endring av eigedoms- og rettshøve på fast eigedom m.m. (jordskiftelova)", True),
                                              ("Lov om lønnsnemnd i arbeidstvister (lønnsnemndloven)", True), ("Lov om endring av juridisk kjønn", True), ("Lov om endring av lov 1. juni 1990 nr. 2 om noe", False), ("Lov om endringar i lov 4. desember 1992 nr. 127 om kringkasting", False),
                                              ("Konvensjon mellom Norge og Sverige, undertegnet i Oslo den 23 mars 1962", True), ("Lov om informasjonstilgang m.m. for utvalg som skal undersøke saker i perioden 2010 til 2020", True),
                                              ("Lov om den almindelige borgerlige Straffelovs Ikrafttræden", False), ("Lov om ikraftsetting av straffeloven 2005 (straffelovens ikraftsettingslov)", False), ("Lov om opphevelse av omstillingslova", False)])
def test_acts_that_only_change_others_or_are_for_a_time_are_no_sheet(title, is_one):
    assert lawstack.is_a_law(title) is is_one


@pytest.mark.parametrize(("ident", "words", "name"), [
    ("law:1988-06-17-57", "På samme tid oppheves lov av 17. juni 1988 nr. 57 om verdipapirbørs (børsloven).", "Lov om verdipapirbørs (børsloven)"),
    ("law:1992-12-04-126", "Frå den tida blir lov 4. desember 1992 nr. 126 om arkiv oppheva. Forskrifter gjeld òg.", "Lov om arkiv"),
    ("law:1984-06-15-74", "Lov 15. juni 1984 nr. 74 om befordring i henhold til Overenskomst av 9. mai 1980 om jernbanetrafikk.", "Lov om befordring i henhold til Overenskomst av 9. mai 1980 om jernbanetrafikk"),
    ("law:1930-02-21-0", "Følgende lover oppheves: Lov 21. februar 1930 om skifte.", "Lov om skifte"), ("law:1972-03-03-5", "Lov 3. mars 1972 nr. 5 om arv m.m.", "Lov om arv m.m."),
    ("law:1997-06-19-64", "Lov 19. juni 1997 nr. 64 om endringer i lov om barnehager oppheves.", "Lov om endringer i lov om barnehager"), ("law:1975-05-30-18", "Sjømannslov 30. mai 1975 nr. 18.", None), ("law:1975-05-30-1", "Lov 30. mai 1975 nr. 18 om noe annet.", None)])
def test_a_law_with_no_text_is_called_what_its_repeal_calls_it(ident, words, name):
    assert lawstack.named_in(words, ident) == name


def decree(ident, title, dates, laws, kind="decree", in_part=False):
    return {"in_part": in_part, "decree": ident, "title": title, "dates": dates, "laws": laws, "kind": kind}


def test_the_day_an_act_begins_is_read_from_the_decree_when_the_act_leaves_it_to_the_king():
    starts = lawstack.Commencement([
        decree("forskrift:2002-02-22-181", "Delvis ikrafttredelse av lov av 18. mai 2001 nr. 21 om gjennomføring av straff", ["2002-03-01"], ["law:2001-05-18-21"]),
        decree("forskrift:2005-12-21-1608", "Ikrafttredelse av lov 21. desember 2005 nr. 130 om endringer i domstolloven", ["2006-01-01"], ["law:2005-12-21-130", "law:2001-05-18-21"]),
        decree("forskrift:2003-04-04-417", "Delvis ikrafttredelse av lov av 14. mars 2003 nr. 15 om design", ["2003-05-01"], ["law:2003-03-14-15"]),
        decree("forskrift:2010-04-09-497", "Ikraftsetting av lov 14. mars 2003 nr. 15 om design", ["2010-06-17"], ["law:2003-03-14-15"]),
        decree("forskrift:2006-05-05-478", "Delvis ikraftsetjing av lov 5. mai 2006 nr. 13 om endringer i vegtrafikkloven", ["2006-07-01"], ["law:2006-05-05-13"], in_part=True),
        decree("forskrift:2010-05-01-1", "Endring", ["2011-01-01"], ["law:2003-03-14-15"], "change")])
    assert starts.of("law:2001-05-18-21", "Kongen bestemmer.") == (["2002-03-01"], True)   # the second decree is about another act
    assert starts.of("law:2003-03-14-15", "Kongen bestemmer") == (["2003-05-01", "2010-06-17"], False)   # in parts: not sure
    assert starts.of("law:2006-05-05-13", "Kongen bestemmer.") == (["2006-07-01"], False)   # which part of the act the decree starts is not known
    assert starts.of("law:2015-06-19-65", "2015-06-19") == (["2015-06-19"], False)   # begins at once, but repeals from the day another act begins
    assert starts.of("law:2015-06-19-65", "2015-07-01") == (["2015-07-01"], True) and starts.of("law:2009-06-19-9", "Kongen bestemmer") == (["2009-06-19"], False)
    assert starts.of("law:2016-09-09-80", "Straks") == (["2016-09-09"], False)


class Built(Small):
    def __init__(self, folder, records, repeals, **rows):
        super().__init__(section=[], **rows)
        self.folder, self.made = folder, {}
        for name, lines in ((lawstack.INPUT, records), ("repeals", repeals), ("in_force_decrees", [])):
            (folder / name).write_text("".join(json.dumps(r) + "\n" for r in lines), "utf-8")

    def input(self, name):
        return SimpleNamespace(path=str(self.folder / name))

    def add(self, table, rows):
        self.made[table.name] = rows

    def check(self, name, passed, detail=""):
        if not passed:
            self.failed.append(name)


def law(ident, title, begins, state="in_force"):
    return {"id": ident, "kind": "law", "title": title, "short_title": None, "in_force_as_of": "2026-12-24", "date_in_force_raw": begins, "in_force_state": state}


def record(ident, title, begins, sections=(), wordings=()):
    return {"law": ident, "title": title, "date_in_force_raw": begins, "sections": list(sections), "wordings": list(wordings)}


@pytest.fixture
def built(tmp_path):
    section = {"id": "s1", "document_id": A, "number": "§ 1", "ordinal": 1, "status": "in_force", "text": "x" * 200}
    note = {"document_id": A, "section_id": "s1", "act_id": "law:2012-06-22-48", "role": "amending_act", "note": "Endret ved lov 22 juni 2012 nr. 48 (i kraft 1 juli 2012)."}
    build = Built(tmp_path, [record("law:2012-06-22-48", "Lov om endringer i A", "2012-07-01", wordings=[[A, "1", "whole", 200], [A, "2", "gone", 0]]), record("law:2020-04-24-32", "Lov om endringer i A", "2020-04-24, Kongen bestemmer", wordings=[[A, "5", "whole", 200]]), record("law:2011-06-24-9", "Lov om endringer i A", "2011-07-01", wordings=[[A, "1", "whole", 150]]), record(GONE, "Borteloven", "2004-01-01", [["1", 70]]), record("law:2005-01-01-1", "Glemtloven", "2005-01-01"), {**record("law:2007-02-16-9", "Lov om endringer i sjøloven", "2007-07-01"), "kept_back": ["law:1903-06-09-7"]}],
                  [{"document": GONE, "act": "law:2015-01-01-1", "date_in_force_raw": "2015-02-01"}, {"document": OLD, "act": "law:2009-01-01-1", "date_in_force_raw": "2009-03-01", "words": "Lov 13. juni 1980 nr. 24 om ligningsforvaltning (ligningsloven) oppheves."},
                   {"document": "law:1980-12-06-24", "act": "law:2010-01-01-1", "date_in_force_raw": "2010-03-01", "words": "Lov 6. desember 1980 nr. 24 om ligningsforvaltning (ligningsloven) oppheves."},
                   {"document": "law:1997-06-19-64", "act": "law:2010-01-01-1", "date_in_force_raw": "2010-03-01", "words": "Lov 19. juni 1997 nr. 64 om endringer i lov om barnehager oppheves."},
                   {"document": "law:1958-12-12-7", "act": "law:2001-05-18-21", "date_in_force_raw": "Kongen bestemmer.", "words": "Lov 12. desember 1958 nr. 7 om fengselsvesenet oppheves."},
                   {"document": "law:1958-12-12-0", "act": "law:2001-05-18-21", "date_in_force_raw": "Kongen bestemmer.", "words": "Fra samme tidspunkt oppheves fengselsloven av 12. desember 1958."},
                   {"document": "law:1902-05-22-10", "act": "law:2009-06-19-74", "date_in_force_raw": "2009-07-01", "words": "Straffeloven oppheves."}, {"document": "law:1902-05-22-10", "act": "law:2015-06-19-65", "date_in_force_raw": "2015-07-01", "words": "Straffeloven oppheves."},
                   {"document": "law:1902-05-22-10", "act": "law:2016-06-19-65", "date_in_force_raw": "2016-07-01", "words": "Straffeloven oppheves."},
                   {"document": "law:1983-06-03-40", "act": "forskrift:2008-12-12-1355", "date_in_force_raw": "2009-01-01", "words": "Lov 3. juni 1983 nr. 40 om saltvannsfiske m.v. oppheves fra samme tid med unntak av § 4 siste ledd."},
                   {"document": "law:1903-06-09-7", "act": "law:2007-02-16-9", "date_in_force_raw": "2007-07-01", "words": "lov 9. juni 1903 nr. 7 om Statskontrol med Skibes Sjødygtighed m.v."},
                   {"document": "law:1969-06-13-24", "act": "forskrift:2005-12-16-1479", "date_in_force_raw": "2006-01-01", "words": "Lov 13. juni 1969 nr. 24 om grunnskolen – opphevd"}],
                  document=[law("law:1814-05-17-0", "Grunnlov", "1814-05-17"), law(A, "A-loven", "2000-01-01"), law(NEXT, "Nesteloven", None, "not_in_force"), law("law:2012-06-22-48", "Lov om endringer i A", "2012-07-01")], section_change=[note, {**note, "act_id": "law:2011-06-24-9", "note": "Endret ved lov 24 juni 2011 nr. 9 (i kraft 1 juli 2011)."}, {"document_id": "law:1814-05-17-0", "section_id": "g1", "act_id": "forskrift:2014-05-09-613", "role": "amending_act", "note": "Endret ved grunnlovsvedtak 6 mai 2014 kunngjort ved res. 9 mai 2014 nr. 613."}])
    build.given["section"] = [section, {**section, "id": "g1", "document_id": "law:1814-05-17-0"}, {**section, "id": "s9", "number": "§ 9", "ordinal": 9, "status": "repealed", "text": ""}, {**section, "id": "s8", "number": "§ 8", "ordinal": 8, "status": "repealed", "text": ""}]
    # a section where a part of the act applies and the rest waits, word for word from verdipapirhandelloven § 6-10 (QA on PR 1104)
    build.given["section"].append({**section, "id": "s5", "number": "§ 5", "ordinal": 5})
    build.given["section_change"].append({**note, "section_id": "s5", "act_id": "law:2020-04-24-32", "note": "Endret ved lov 24 april 2020 nr. 32 . Endres ved lov 24 april 2020 nr. 32 (ikr. fra den tid Kongen bestemmer, fjerde ledd tredje punktum oppheves.)."})
    build.given["section_change"] += [{**note, "act_id": "law:2026-06-19-34", "note": "Endres ved lov 19 juni 2026 nr. 34 (i kraft fra den tid Kongen bestemmer)."}, {**note, "section_id": "s9", "act_id": "law:2013-06-21-1", "note": "Opphevet ved lov 21 juni 2013 nr. 1 (i kraft 1 jan 2014)."}, {**note, "section_id": "s8", "act_id": "law:1990-06-21-1", "note": "Opphevet ved lov 21 juni 1990 nr. 1."}]
    lawstack.run(build, {})
    return build


def test_a_law_is_one_sheet_with_the_day_it_came_and_the_day_it_went(built):
    assert {s["law_id"]: s["title"] for s in built.made["law_sheet"]}[OLD] == "Lov om ligningsforvaltning (ligningsloven)" and built.notes["law_stack"]["laws_named_twice"] == 2   # the act that changed another is no sheet
    assert {s["law_id"]: (s["from_date"], s["to_date"], s["has_text"]) for s in built.made["law_sheet"]} == {"law:1814-05-17-0": ("1814-05-17", None, 1), A: ("2000-01-01", None, 1), GONE: ("2004-01-01", "2015-02-01", 1), OLD: ("1980-06-13", "2009-03-01", 0),
                                                                                                       "law:1958-12-12-7": ("1958-12-12", "2001-05-18", 0), "law:1902-05-22-10": ("1902-05-22", "2016-07-01", 0), "law:1983-06-03-40": ("1983-06-03", "2009-01-01", 0), "law:1903-06-09-7": ("1903-06-09", "2007-07-01", 0)}   # one prison act, though it is named in two ways
    assert {s["law_id"]: (s["to_is_sure"], s["repealed_by"]) for s in built.made["law_sheet"] if s["to_date"]} == {
        GONE: (1, "law:2015-01-01-1"), OLD: (1, "law:2009-01-01-1"), "law:1958-12-12-7": (0, "law:2001-05-18-21"), "law:1902-05-22-10": (0, "law:2016-06-19-65"),
        "law:1983-06-03-40": (0, "forskrift:2008-12-12-1355"), "law:1903-06-09-7": (0, "law:2007-02-16-9")}   # three acts with a day each do not agree; a line in a list that says a law was repealed before is no repeal
    rows = {(r["law_id"], r["section"]): r for r in built.made["law_sheet_section"]}
    assert rows[A, "1"]["lengths"][-1] == ["2012-07-01", 200, "today"] and rows[A, "2"]["to_date"] == "2012-07-01" and rows[A, "2"]["lengths"][0][2] == "typical" and rows[GONE, "1"]["lengths"] == [["2004-01-01", 70, "announced"]]
    assert rows[A, "9"]["to_date"] == "2014-01-01" and rows[A, "9"]["lengths"] == [["2000-01-01", 200, "typical"]] and (A, "8") not in rows   # repealed since 2001 by its note, and before
    assert [c[0] for c in rows["law:1814-05-17-0", "1"]["lengths"]] == ["1814-05-17", "2014-05-09"]   # the Constitution is changed by decisions announced as regulations
    assert [c[0] for c in rows[A, "5"]["lengths"]] == ["2000-01-01", "2020-04-24"]
    assert built.notes["law_stack"]["changes_with_no_day_decided"] == 1   # and it is in no length: the last one is from 2012
    assert built.failed == [] and built.notes["law_stack"]["laws_gone_with_no_repeal_found"] == 1 and built.notes["law_stack"]["laws_without_text"] == 5   # the one with no repeal found is counted, and given no day


def test_the_file_counts_days_and_is_null_where_the_text_is_unknown(built):
    laws = {r[0]: r for r in lawstack.compact(built.made["law_sheet"], built.made["law_sheet_section"], lambda d: None if d is None else int(d[:4]) - 2001)}
    assert laws[OLD] == [OLD, "Lov om ligningsforvaltning (ligningsloven)", -21, 8, None] and laws[GONE] == [GONE, "Borteloven", 3, 14, [["1", None, 3, 70]]] and laws["law:1902-05-22-10"][5] == "2016-06-19"


# --- the page ---

DATA = {"from": "2001-01-01", "to": "2026-12-24", "counts": {"changes": 4, "changes_with_a_measured_length": 3, "changes_with_no_day_decided": 2, "laws_gone_with_no_repeal_found": 1},
        "laws": [[A, "A-loven – A", -500, None, [["1", None, -500, 2600, 4000, 5200], ["2", 6000, -500, 2600], ["3", None, 8000, 2600]]], [GONE, "Borteloven", 1000, 5000, [["1", None, 1000, 2600]]], [OLD, None, -7000, 3000, None]]}


def page(js: str) -> object:
    return json.loads(text(render(f"(d => {{ const m = lawStack.read(d); return el('p', {{}}, JSON.stringify({js})); }})", {"__args": [DATA]})))


@needs_node
def test_the_counts_follow_the_day_and_give_a_range_where_text_is_unknown():
    assert page("[lawStack.totals(m, 0), lawStack.totals(m, 4500), lawStack.totals(m, 9000)]") == [[[2, 2, 2], [4, 4, 4], [4, 4, 4]], [[2, 2, 2], [3, 3, 3], [4, 4, 4]], [[1, 1, 1], [2, 2, 2], [3, 3, 3]]]
    assert page("m.changes.map(c => [c.day, c.touched])") == [[4000, [0]], [6000, [1]], [8000, [2]]]
    assert page("m.laws.map(l => l.name)") == ["A-loven", "Borteloven", "Lov 13. juni 1980 nr. 24"]


@needs_node
def test_growth_is_claimed_only_for_the_laws_that_applied_all_the_time():
    assert page("lawStack.facts(m)") == {"now": 1, "then": 2, "fresh": 1, "left": 2, "same": 1, "text": 50, "sections": 0, "changes": 3, "waiting": 2}
    said = text(render("(d => { const m = lawStack.read(d); return el('div', {}, lawStack.summary(lawStack.facts(m)), lawStack.words(m)); })", {"__args": [DATA]}))
    assert "Siden 2001 er 1 lover kommet til, og minst 2 er opphevet" in said and "50 % lengre" in said and "I 2001 var det minst 2." in said and "For 2 vedtatte endringer er det ikke bestemt når alt eller en del begynner å gjelde." in said and "Ikke validert" in said and "75 prosent" in said and "Bildet sier ikke om lovene er en byrde" in said
    assert page("lawStack.years(m).slice(-4)") == [[2004, 0, 0, 0], [2003, 1, 0, 0], [2002, 0, 0, 0], [2001, 0, 0, 0]]


@needs_node
def test_a_range_is_said_as_a_range_and_a_law_without_text_says_so():
    assert page("[lawStack.moved([110, 110, 110], [100, 100, 100], 2001), lawStack.moved([90, 100, 110], [100, 100, 100], 2001), lawStack.moved([110, 110, 110], [100, 100, 100], 2001, true)]") == ["+10 % siden 2001", "−10 til +10 %", "opptil +10 %"]
    said = lambda i, a, x: text(render(f"(d => {{ const m = lawStack.read(d); return el('div', {{}}, lawStack.sayLaw(m, m.laws[{i}], {a}, {x})); }})", {"__args": [DATA]}))
    assert "Vi har ikke teksten" in said(2, 0, 100) and "Endret 1 gang i perioden. Teksten vi har målt, er 50 % lengre." in said(0, 0, 4500) and "Vi fant ingen endring i perioden." in said(0, 0, 100) and "Åpne loven" in said(0, 0, 100) and "Opphevet 10. september 2014." in said(1, 0, 2000)
    unsure = {**DATA, "laws": [[*DATA["laws"][2], "2008-06-13"]]}
    assert "Opphevet ved vedtak av 13. juni 2008. Vi vet ikke sikkert" in text(render("(d => { const m = lawStack.read(d); return el('div', {}, lawStack.sayLaw(m, m.laws[0], 0, 100)); })", {"__args": [unsure]}))


@needs_node
def test_a_law_with_no_title_and_no_number_in_the_packs_is_named_by_its_date_only():
    """The parser ends the id of a law that has no number in Lovdata's packs in "-0" (issue #1336): the page never writes "nr. 0"."""
    laws = [[law_id, None, -7000, None, None] for law_id in ("law:1967-02-10-0", "law:1967-02-10", "law:1980-06-13-24")]
    named = json.loads(text(render("(d => el('p', {}, JSON.stringify(lawStack.read(d).laws.map(l => l.name))))", {"__args": [{**DATA, "laws": laws}]})))
    assert named == ["Lov 10. februar 1967", "Lov 10. februar 1967", "Lov 13. juni 1980 nr. 24"]
