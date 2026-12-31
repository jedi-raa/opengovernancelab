"""Which sections a page names, and when a number of that day is no longer the same section (issue #152).

The notes are Lovdata's, as they stand under barnehageloven §§ 30, 16, 10 and 1 in the pack of December 2026.
"""

from __future__ import annotations

import pytest

from ogl_publish.citedin import Linker, binding_words, note_dates

MOVED = ("Endret ved lover 21 juni 2013 nr. 99 (ikr. 1 aug 2013 iflg. res. 21 juni 2013 nr. 688), 19 juni 2020 nr. 91 (ikr. 1 jan 2021 iflg. res. 11 des 2020 nr. 2710, "
         "tidligere § 19), 20 juni 2025 nr. 100 (i kraft 1 aug 2026 iflg. res. 20 juni 2025 nr. 1100).")
ADDED = ("Tilføyd ved lov 8 aug 2008 nr. 73 (ikr. 1 jan 2009 iflg. res. 26 sep 2008 nr. 1048), endret ved lover 17 juni 2016 nr. 65 (ikr. 17 juni 2016 iflg. res. 17 juni 2016 nr. 679), "
         "19 juni 2020 nr. 91 (ikr. 1 jan 2021 iflg. res. 11 des 2020 nr. 2710, tidligere § 12a).")
OTHER_CONTENT = "Endret ved lover 18 juni 2010 nr. 26 (ikr. 1 aug 2010 iflg. res. 18 juni 2010 nr. 827), 19 juni 2020 nr. 91 (ikr. 1 jan 2021 iflg. res. 11 des 2020 nr. 2710)."
# § 31 is one of the ten and more sections that got new numbers that day; §§ 32 to 39 followed it from § 19 b on.
NUMBERED_ON = "Endret ved lov 19 juni 2020 nr. 91 (ikr. 1 jan 2021 iflg. res. 11 des 2020 nr. 2710, tidligere § 19 {})."
KEPT = "Endret ved lover 18 juni 2010 nr. 26 (ikr. 1 aug 2010 iflg. res. 18 juni 2010 nr. 827), 20 juni 2025 nr. 100 (i kraft 1 aug 2026 iflg. res. 20 juni 2025 nr. 1100)."
BHL, OPPL, REG, RAIL = "law:2005-06-17-64", "law:2023-06-09-30", "forskrift:2024-06-03-900", "forskrift:2002-12-18-1679"


def document(key: str, title: str, short: str, valid_from: str | None, state: str = "in_force") -> dict:
    return {"id": key, "kind": key.split(":")[0], "lov_id": key.split(":")[1], "title": title, "short_title": short, "valid_from": valid_from, "in_force_state": state,
            "in_force_as_of": "2026-12-21", "date_in_force_raw": valid_from}


DOCUMENTS = [document(BHL, "Lov om barnehager (barnehageloven)", "Barnehageloven – bhl", "2006-01-01"),
             document(OPPL, "Lov om grunnskoleopplæringa og den vidaregåande opplæringa (opplæringslova)", "Opplæringslova", "2024-08-01"),
             document(REG, "Forskrift om grunnskoleopplæringa og den vidaregåande opplæringa (opplæringsforskrifta)", "Opplæringsforskrifta", "2024-08-01"),
             document(RAIL, "Forskrift om opplæring av personell med arbeidsoppgaver av betydning for trafikksikkerheten ved jernbane, herunder sporvei, tunnelbane og forstadsbane m.m. (opplæringsforskriften)", "Opplæringsforskriften, jernbanepersonell", "2003-07-01"),
             document("law:1967-02-10-0", "Lov om behandlingsmåten i forvaltningssaker (forvaltningsloven)", "Forvaltningsloven – fvl", "1970-01-01"),
             document("law:2025-06-20-81", "Lov om saksbehandlingen i offentlig forvaltning (forvaltningsloven)", "Forvaltningsloven", None, "not_in_force")]
PLACES = [*((BHL, str(n)) for n in range(31, 40)), (BHL, "14"), (BHL, "14a"), (BHL, "1"), (BHL, "10"), (BHL, "16"), (BHL, "30"), (OPPL, "4-1"), (OPPL, "12-4"), (REG, "9-16"), (RAIL, "9-16"), ("law:1967-02-10-0", "28"), ("law:2025-06-20-81", "28")]
SECTIONS = [{"id": f"section:{d.split(':')[1]}:paragraf-{n}", "document_id": d, "number": n, "ordinal": i} for i, (d, n) in enumerate(PLACES, start=1)]
CHANGES = [{"section_id": f"section:2005-06-17-64:paragraf-{n}", "document_id": BHL, "note": note} for n, note in (("30", MOVED), ("16", ADDED), ("10", OTHER_CONTENT), ("1", KEPT),
                                                                                                                              ("14a", "Endret ved lov 20 juni 2025 nr. 100 (i kraft 1 aug 2026, tidligere § 14)."),
                                                                                                                              *((str(31 + i), NUMBERED_ON.format(c)) for i, c in enumerate("abcdefghi")))]


@pytest.fixture()
def linker() -> Linker:
    return Linker(DOCUMENTS, SECTIONS, CHANGES)


def tie(linker: Linker, text: str, day: str | None = "2026-10-01", links=(), names=None) -> list[tuple[str, str]]:
    rows = linker.tie([{"text": text, "heading": "H", "anchor": "h", "links": list(links)}], day, names)
    return [(r["section_id"].split("-", 3)[3].split(":")[0] + " " + r["section_id"].rsplit("paragraf-", 1)[1], r["link_basis"]) for r in rows]


def test_a_note_gives_the_days_of_change_and_the_days_the_number_is_from():
    assert note_dates(MOVED) == (["2013-08-01", "2021-01-01", "2026-08-01"], ["2021-01-01"], {"2021-01-01": {"19"}})
    assert note_dates(ADDED) == (["2009-01-01", "2016-06-17", "2021-01-01"], ["2009-01-01", "2021-01-01"], {"2021-01-01": {"12a"}})
    assert note_dates("Endret ved lov 21 des 2005 nr. 131. Endres ved lov 12 juni 2026 nr. 22 (i kraft 1 juli 2028).") == (["2005-12-21", "2028-07-01"], [], {})


def test_a_citation_that_names_its_law_is_tied_in_both_written_standards(linker: Linker):
    assert tie(linker, "Reglene står i opplæringsloven § 4-1 og opplæringslova § 12-4.") == [("30 4-1", "cited_in_text"), ("30 12-4", "cited_in_text")]


def test_a_number_with_no_law_beside_it_is_counted_and_not_tied(linker: Linker):
    assert tie(linker, "Etter barnehageloven § 1 gjelder dette. Det følger også av § 30.") == [("64 1", "cited_in_text")]
    assert linker.not_tied == {"no_law_named_beside_it": 1}


def test_a_section_joined_to_a_named_one_is_of_the_same_law(linker: Linker):
    rows = linker.tie([{"text": "Dette står i opplæringsloven § 4-1 andre ledd og § 12-4, og gjelder alle.", "heading": None, "anchor": None}], "2026-10-01")
    assert [(r["section_id"].rsplit("-", 2)[1:], r["cited_as"]) for r in rows] == [(["4", "1"], "opplæringsloven § 4-1"), (["12", "4"], "opplæringsloven § 4-1 andre ledd og § 12-4")]
    assert tie(linker, "Se ukjentloven § 4-1 og § 12-4.") == []          # nothing is joined to a law that was not found
    assert tie(linker, "Se opplæringsloven § 4-1. Etter § 12-4 er det slik.") == [("30 4-1", "cited_in_text")]


@pytest.mark.parametrize("number, day, tied", [("30", "2015-11-23", False), ("30", "2021-01-01", True), ("16", "2015-11-23", False), ("10", "2015-11-23", False), ("1", "2015-11-23", True),
                                               ("14", "2025-03-18", False), ("14", "2026-09-01", True), ("1", "2025-03-18", True)])
def test_a_page_older_than_a_sections_number_is_not_tied_to_it(linker: Linker, number: str, day: str, tied: bool):
    """ § 10 has no word of a move, but was changed by the act that renumbered the law: its content is another. § 14 gave its number
    up in 2026, as § 14 a says. § 1 was changed the same day in 2026 and kept its number and its rule."""
    assert bool(tie(linker, f"Se barnehageloven § {number}.", day)) is tied
    assert linker.not_tied == ({} if tied else {"section_moved_since": 1})


def test_a_page_older_than_the_law_means_the_act_before_it(linker: Linker):
    assert tie(linker, "Se opplæringsloven § 4-1.", "2018-05-01") == [] and linker.not_tied == {"document_newer_than_page": 1}


def test_an_act_with_several_dates_counts_from_the_earliest():
    """As the regulation on fosterhjem of 2023: valid_from is empty, and the words of 2017 mean the one before it."""
    documents = [{**d, "valid_from": None, "date_in_force_raw": "2024-01-01, 2026-07-01"} if d["id"] == OPPL else d for d in DOCUMENTS]
    for day, tied in (("2017-11-27", 0), ("2024-01-01", 1)):
        assert len(tie(Linker(documents, SECTIONS, CHANGES), "Se opplæringsloven § 4-1.", day)) == tied, day


def test_a_section_changed_later_is_tied_and_says_when(linker: Linker):
    [row] = linker.tie([{"text": "Se barnehageloven § 1.", "heading": None, "anchor": None}], "2025-03-18")
    assert row["section_changed_since"] == "2026-08-01" and row["cited_as"] == "barnehageloven § 1"
    [row] = linker.tie([{"text": "Se barnehageloven § 1.", "heading": None, "anchor": None}], "2026-09-01")
    assert row["section_changed_since"] is None


def test_a_regulation_under_an_act_is_not_the_act(linker: Linker):
    assert tie(linker, "Se økonomiforskriften til barnehageloven § 1 og § 26.") == [] and linker.not_tied["regulation_under_the_law"] == 1
    assert tie(linker, "Se forarbeidene til barnehageloven § 1.") == [("64 1", "cited_in_text")]


def test_a_repealed_section_in_a_range_is_not_tied():
    sections = [{**s, "status": "repealed" if s["number"] == "32" else "in_force"} for s in SECTIONS]
    assert tie(Linker(DOCUMENTS, sections, CHANGES), "Se barnehageloven §§ 31 til 33.") == [("64 31", "cited_in_text"), ("64 33", "cited_in_text")]


def test_the_words_shown_have_the_sections_letter(linker: Linker):
    [row] = linker.tie([{"text": "Se barnehageloven § 14 a tredje ledd.", "heading": None, "anchor": None}], "2026-10-01")
    assert (row["section_id"].rsplit("-", 1)[1], row["cited_as"]) == ("14a", "barnehageloven § 14 a")


def test_a_page_without_a_date_is_not_tied(linker: Linker):
    assert tie(linker, "Se barnehageloven § 1.", None) == [] and linker.not_tied == {"page_without_a_date": 1}


def test_an_act_not_in_force_does_not_take_the_name_of_the_one_that_is(linker: Linker):
    assert tie(linker, "Klage følger forvaltningsloven § 28.") == [("0 28", "cited_in_text")]


def test_the_publishers_own_meaning_of_a_name_goes_before_another_documents_title(linker: Linker):
    assert tie(linker, "Se opplæringsforskriften § 9-16.") == [("1679 9-16", "cited_in_text")]   # what the name alone gives
    assert tie(linker, "Se opplæringsforskriften § 9-16.", names={"opplæringsforskriften": REG}) == [("900 9-16", "cited_in_text")]


def test_the_publishers_link_to_a_section_is_read_before_the_words(linker: Linker):
    link = {"href": "https://lovdata.no/lov/2005-06-17-64/§1", "text": "§ 1"}
    assert tie(linker, "Se § 1 i loven.", links=[link]) == [("64 1", "publisher_link")]
    chapter = {"href": "https://lovdata.no/dokument/NL/lov/1967-02-10/KAPITTEL_6#%C2%A728", "text": "forvaltningsloven § 28"}   # an act without a number
    assert tie(linker, "Se forvaltningsloven § 28.", links=[chapter]) == [("0 28", "publisher_link")]
    old = {"href": "https://lovdata.no/lov/1998-07-17-61/§4-1", "text": "opplæringsloven § 4-1"}   # the act of 1998
    assert tie(linker, "Se opplæringsloven § 4-1.", links=[old]) == [] and linker.not_tied["its_link_goes_to_another_law"] == 1


def test_only_a_sentence_about_the_document_itself_says_whether_it_binds():
    assert binding_words([{"text": "Avtalen er ikke bindende for selskapet. Rundskrivet gjelder alle skoler."}]) is None
    assert binding_words([{"text": "Først dette. Veilederen er ikke juridisk bindende. Så dette."}]) == "Veilederen er ikke juridisk bindende."


# --- what stands after a letter (issue #681): sentences from Lovdata's packs of December 2026, and DiBK's checklists (issue #339)

STRPL, EL, POLITIL = "law:1981-05-22-25", "law:1991-07-04-47", "law:1995-08-04-53"
SAK, PBL = "forskrift:2010-03-26-488", "law:2008-06-27-71"
CITED = [document(STRPL, "Lov om rettergangsmåten i straffesaker (Straffeprosessloven)", "Straffeprosessloven – strpl", "1986-01-01"),
         document(EL, "Lov om ekteskap (ekteskapsloven)", "Ekteskapsloven – el", "1993-01-01"),
         document(POLITIL, "Lov om politiet (politiloven)", "Politiloven – politil", "1995-10-01"),
         document(SAK, "Forskrift om byggesak (byggesaksforskriften)", "Byggesaksforskriften (SAK 10)", "2010-07-01"),
         document(PBL, "Lov om planlegging og byggesaksbehandling (plan- og bygningsloven)", "Plan- og bygningsloven – pbl", "2009-07-01")]
NUMBERS = {STRPL: ("100", "100a", "130a", "234a"), EL: ("72", "78", "78a"), POLITIL: ("17", "17b", "17c"), SAK: ("5-4", "5-4a", "6-4"), PBL: ("6-4", "21-2", "29-4")}
CITED_SECTIONS = [{"id": f"section:{d.split(':')[1]}:paragraf-{n}", "document_id": d, "number": n, "ordinal": i} for d, numbers in NUMBERS.items() for i, n in enumerate(numbers, start=1)]


@pytest.mark.parametrize("text, tied", [
    # domstolloven § 126
    ("Rettsmøter til behandling av en begjæring om anonym vitneførsel, jf. straffeprosessloven § 130 a eller § 234 a , skal holdes for lukkede dører.",
     [("130a", "straffeprosessloven § 130 a"), ("234a", "straffeprosessloven § 130 a eller § 234 a")]),
    # forskrift 2001-07-06-757 § 1: a comma right after the letter
    ("bortsett fra rettsmøter som holdes til behandling av begjæringer som nevnt i straffeprosessloven § 100 a , § 130 a og § 234 a . For rettsmøter i forliksrådet gjelder bare § 2 .",
     [("100a", "straffeprosessloven § 100 a"), ("130a", "straffeprosessloven § 100 a , § 130 a"), ("234a", "straffeprosessloven § 100 a , § 130 a og § 234 a")]),
    # sikkerhetsloven § 8-12
    ("nødvendig for å ivareta tjenestens oppgaver etter politiloven § 17 b og § 17 c nr. 1.", [("17b", "politiloven § 17 b"), ("17c", "politiloven § 17 b og § 17 c")]),
    # arveloven § 180: the first § 72 is of the law itself, and gets no row
    ("Reglene i § 72 i denne loven og ny § 78 a i ekteskapsloven gjelder bare når den straffbare handlingen foretas etter lovens ikrafttredelse.", [("78a", "§ 78 a i ekteskapsloven")]),
    # straffeprosessloven § 3
    ("krav om tap av retten til deling av felleseie etter § 78 a i lov 4. juli 1991 nr. 47 om ekteskap,", [("78a", "§ 78 a i lov 4. juli 1991 nr. 47")]),
    # DiBK's checklists for building permits, as written there: "a)" is a point in the list, and an ordinal or "bokstav b" is no letter of the number
    ("SAK10 § 5-4 a)", [("5-4", "SAK10 § 5-4")]),
    ("pbl. § 6-4 første ledd bokstav e", [("6-4", "pbl. § 6-4")]),
    ("pbl. § 21-2 syvende ledd", [("21-2", "pbl. § 21-2")]),
])
def test_what_stands_after_a_letter_is_read(text: str, tied: list[tuple[str, str]]):
    rows = Linker(CITED, CITED_SECTIONS, []).tie([{"text": text, "heading": None, "anchor": None}], "2026-12-25")
    assert [(r["section_id"].rsplit("paragraf-", 1)[1], r["cited_as"]) for r in rows] == tied


HMS, PBL, ASL, ASAL, BOAT = "forskrift:1996-12-06-1127", "law:2008-06-27-71", "law:1997-06-13-44", "law:1997-06-13-45", "law:1998-06-26-47"
CUT_NAMES = [document(HMS, "Forskrift om systematisk helse-, miljø- og sikkerhetsarbeid i virksomheter (Internkontrollforskriften)", "Internkontrollforskriften", "1997-01-01"),
             document(PBL, "Lov om planlegging og byggesaksbehandling (plan- og bygningsloven)", "Plan- og bygningsloven – pbl", "2009-07-01"),
             document(ASL, "Lov om aksjeselskaper (aksjeloven)", "Aksjeloven – asl", "1999-01-01"), document(ASAL, "Lov om allmennaksjeselskaper (allmennaksjeloven)", "Allmennaksjeloven – asal", "1999-01-01"),
             document(BOAT, "Lov om fritids- og småbåter (småbåtloven)", "Småbåtloven – sbl", "1999-01-01")]
CUT_SECTIONS = [{"id": f"section:{d.split(':')[1]}:paragraf-{n}", "document_id": d, "number": n, "ordinal": i}
                for i, (d, n) in enumerate([(HMS, "5"), (PBL, "1-1"), (ASL, "8-4"), (ASAL, "8-4"), (BOAT, "26b")], start=1)]


@pytest.mark.parametrize("text, tied", [
    # Bufdir's statement: another regulation, for child welfare institutions, that no document of the build has (issue #1029).
    ("Etter barnevernloven § 5-11 og kvalitet- og internkontrollforskriften § 5 skal institusjonen ha en leder og stedfortreder for leder.", []),
    ("Se § 5 i kvalitet- og internkontrollforskriften.", []), ("Se kvalitet- eller internkontrollforskriften § 5.", []), ("Se kvalitet-/ internkontrollforskriften § 5.", []),
    ("Se skole-, kvalitet- og internkontrollforskriften § 5.", []),
    ("Se internkontrollforskriften § 5.", ["1127 5"]), ("Se kvalitet og internkontrollforskriften § 5.", ["1127 5"]),
    ("Se plan- og bygningsloven § 1-1.", ["71 1-1"]), ("Se § 1-1 i plan- og bygningsloven.", ["71 1-1"]),
    # The last part alone is what is meant: two laws in one word, and a name that the law's own title writes out.
    ("Se aksje- og allmennaksjeloven § 8-4.", ["45 8-4"]), ("Se fritids- og småbåtloven § 26 b.", ["47 26b"]),
])
def test_the_last_part_of_a_longer_name_is_not_taken_for_the_name(text: str, tied: list[str]):
    linker = Linker(CUT_NAMES, CUT_SECTIONS, [])
    assert [found for found, _ in tie(linker, text)] == tied
    if not tied:
        assert linker.not_tied["document_not_in_build"] >= 1 and set(linker.not_tied) == {"document_not_in_build"}


def test_a_cut_name_the_document_explains_itself_is_the_act_it_means():
    """The whole name is looked up among the document's own names, and not its last part."""
    linker = Linker(CUT_NAMES, CUT_SECTIONS, [])
    text = "Se kvalitet- og internkontrollforskriften § 5."
    assert tie(linker, text, names={"internkontrollforskriften": HMS}) == []
    assert tie(linker, text, names={"kvalitet- og internkontrollforskriften": HMS}) == [("1127 5", "cited_in_text")]


def test_a_page_that_leaves_the_hyphen_out_once_means_the_same_regulation():
    """Bufdir's statement writes the name with the hyphen twice and without it once. Without it alone, nothing says that it is one name."""
    linker = Linker(CUT_NAMES, CUT_SECTIONS, [])
    pages = [{"text": text, "heading": None, "anchor": None} for text in ("Se kvalitet og internkontrollforskriften § 5, og plan- og bygningsloven § 1-1.", "Se kvalitet- og internkontrollforskriften § 5(3).")]
    assert [r["cited_as"] for r in linker.tie(pages, "2026-10-01")] == ["plan- og bygningsloven § 1-1"] and linker.not_tied == {"document_not_in_build": 2}
    assert [r["cited_as"] for r in linker.tie(pages[:1], "2026-10-01")] == ["internkontrollforskriften § 5", "plan- og bygningsloven § 1-1"]
    assert [r["cited_as"] for r in linker.tie(pages[1:] + [{**pages[0], "text": "Se internkontrollforskriften § 5."}], "2026-10-01")] == ["internkontrollforskriften § 5"]
