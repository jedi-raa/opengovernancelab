"""Riksrevisjonen's findings as Stortinget's recommendations give them (issue #634). No network: the texts are made up in the shape of the real ones."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import pytest

from stortinget import auditreports, audits
from stortinget.__main__ import AUDITS_FILE, run_audits
from stortinget.recommendations import NotRead

HOD, OED = "Helse- og omsorgsdepartementet", "Olje- og energidepartementet"


def said(words: str, *items: str) -> dict:
    return {"text": words, "items": list(items)}


def advised(words: str, *items: str, kind: str = "item") -> dict:
    return {"kind": kind, "text": words, "items": list(items)}


def text(*, assessment: str = f"Det er kritikkverdig at {HOD} ikke har fulgt opp.", title: str = "Riksrevisjonens undersøkelse av prøver, Dokument 3:7 (2025–2026)", more: str = "") -> bytes:
    return f"""<Innstilling><Kapittel><Tittel>{title}</Tittel>
      <Seksjon><Tittel>Innledning</Tittel><A>Bakgrunnen er lang.</A></Seksjon>
      <Seksjon><Tittel>Konklusjoner</Tittel><Liste><Pkt><A>Prøvene tar for lang tid.</A></Pkt><Pkt><A>Ingen har over\u00adsikt.</A></Pkt></Liste></Seksjon>
      <Seksjon><Tittel>Overordnet vurdering</Tittel><A>Mye er gjort. {assessment} Resten går bra.</A></Seksjon>
      <Seksjon><Tittel>Anbefalinger</Tittel><A>Riksrevisjonen anbefaler departementet å:</A><Liste><Pkt><A>følge med på ventetiden</A></Pkt></Liste></Seksjon>
      <Seksjon><Tittel>Komiteens merknader</Tittel><A>Komiteen mener det er sterkt kritikkverdig.</A></Seksjon></Kapittel>{more}</Innstilling>""".encode()


def test_only_the_audits_own_words_are_kept_and_not_the_committees():
    found = audits.read(text(), 7, "2025-2026")
    assert found["conclusions"] == [said("Prøvene tar for lang tid."), said("Ingen har oversikt.")]
    assert found["graded_sentences"] == [said(f"Det er kritikkverdig at {HOD} ikke har fulgt opp.")] and found["grades"] == ["kritikkverdig"]
    assert found["grades_of"] == [{"ministry": HOD, "grades": ["kritikkverdig"], "sentences": [0]}]
    assert found["advice"] == [advised("Riksrevisjonen anbefaler departementet å:", kind="paragraph"), advised("følge med på ventetiden")]
    assert (found["ministries"], found["ministries_from"]) == ([HOD], "findings")


def test_the_strongest_grade_is_not_also_the_one_below_it_and_an_old_name_is_todays():
    found = audits.read(text(assessment=f"Det er sterkt kritikkverdig at {OED} ventet."), 7, "2025-2026")
    assert found["grades"] == ["sterkt kritikkverdig"] and found["ministries"] == ["Energidepartementet"]
    assert audits.read(text(assessment="Dette er ikke tilfredsstillende."), 7, "2025-2026")["grades"] == ["ikke tilfredsstillende"]


def test_two_audits_in_one_recommendation_are_kept_apart():
    other = text(title="Riksrevisjonens undersøkelse av veier, Dokument 3:8 (2025–2026)", assessment="Det er sterkt kritikkverdig at Samferdselsdepartementet ventet.").decode()
    both = text(more=other.removeprefix("<Innstilling>").removesuffix("</Innstilling>"))
    assert audits.read(both, 7, "2025-2026")["ministries"] == [HOD]
    assert audits.read(both, 8, "2025-2026")["ministries"] == ["Samferdselsdepartementet"] and audits.read(both, 8, "2025-2026")["grades"] == ["sterkt kritikkverdig"]


def test_an_answer_that_is_not_a_recommendation_is_not_read():
    for body in (b"<html/>", b"no xml"):
        with pytest.raises(NotRead):
            audits.read(body, 7, "2025-2026")


CASES = [{"id": 1, "korttittel": "Prøver", "henvisning": "Dokument 3:7 (2025-2026), Innst. 40 S (2025-2026)"}, {"id": 2, "korttittel": "Venter", "henvisning": "Dokument 3:9 (2025-2026)"},
         {"id": 3, "korttittel": "Samlet rapport", "henvisning": "Dokument 3:2 (2025-2026), Innst. 41 S (2025-2026)"}, {"id": 4, "korttittel": "En lov", "henvisning": "Prop. 1 L (2025-2026)"}]


def source(address: str) -> bytes:
    asked = {k: v[0] for k, v in parse_qs(urlparse(address).query).items()}
    if "publikasjonid" in asked:
        assert asked["publikasjonid"] == "inns-202526-040s"
        return text()
    return json.dumps({"saker_liste": CASES if asked["sesjonid"] == "2025-2026" else []}).encode()


def test_an_audit_the_committee_has_not_finished_and_a_yearly_one_are_listed_without_findings(tmp_path: Path):
    manifest = run_audits(tmp_path, newest=2025, get=source, retrieved_at="2026-12-24T12:00:00Z", pause=0, fewest=3)
    rows = {r["case_id"]: r for r in map(json.loads, (tmp_path / AUDITS_FILE).read_text("utf-8").splitlines())}
    assert manifest["ok"] and (manifest["listed"], manifest["read"], manifest["waiting_for_the_committee"]) == (3, 1, 1) and set(rows) == {1, 2, 3}
    assert rows[1]["read"] and rows[1]["recommendation_url"] and rows[1]["document_url"].endswith("/2025-2026/dok3-202526/dok3-202526-007/")
    assert not any(rows[n][part] for n in (2, 3) for part in ("read", "conclusions", "grades", "advice", "ministries")) and rows[3]["yearly"]


def test_too_few_audits_is_a_failed_run(tmp_path: Path):
    manifest = run_audits(tmp_path, newest=2025, get=source, retrieved_at="2026-12-24T12:00:00Z", pause=0)
    assert not manifest["ok"] and manifest["failures"][0].startswith("too_few_audits_listed")


def test_a_grade_is_given_only_to_the_ministries_the_graded_sentence_names():
    """An audit of three can be sharp on two of them (Dokument 3:5 (2024-2025)); the third is not given their grade."""
    three = [HOD, "Arbeids- og inkluderingsdepartementet", "Kommunal- og distriktsdepartementet"]
    kept = [said(s) for s in (f"Det er sterkt kritikkverdig at {three[0]} og Arbeids- og sosialdepartementet ikke har gjort nok.", f"Det er ikke tilfredsstillende at {HOD} mangler tall.", "Det er kritikkverdig at køen er lang.")]
    given = {g["ministry"]: g["grades"] for g in audits.grades_of(three, ["sterkt kritikkverdig", "kritikkverdig", "ikke tilfredsstillende"], kept)}
    assert given == {three[0]: ["sterkt kritikkverdig", "ikke tilfredsstillende"], three[1]: ["sterkt kritikkverdig"], three[2]: []}, "a former name counts, and a sentence that names nobody gives nobody a grade"
    assert audits.grades_of([HOD], ["kritikkverdig"], [said("Det er kritikkverdig at køen er lang.")]) == [{"ministry": HOD, "grades": ["kritikkverdig"], "sentences": [0]}], "an audit of one ministry is about that one"


def test_stortingets_line_on_where_the_papers_are_is_not_riksrevisjonens_advice():
    body = text().replace("<Liste><Pkt><A>følge med".encode(), "<A>Sakens dokumenter er tilgjengelige på sakssiden på stortinget.no.</A><Liste><Pkt><A>følge med".encode())
    assert b"sakssiden" in body and [a["text"] for a in audits.read(body, 7, "2025-2026")["advice"]] == ["Riksrevisjonen anbefaler departementet å:", "følge med på ventetiden"]


# --- issue #702: whose verdict it is, of whom, and what it is about. The sentences are Stortinget's; the documents around them are not. ---

FD, FIN, DFD = "Forsvarsdepartementet", "Finansdepartementet", "Digitaliserings- og forvaltningsdepartementet"


def assessed(*blocks: str, advice: str = "følge med på ventetiden") -> dict:
    """``blocks`` are the assessment's paragraphs, and with "- " in front the items of a list."""
    inside = "".join(f"<Liste><Pkt><A>{b[2:]}</A></Pkt></Liste>" if b.startswith("- ") else f"<A>{b}</A>" for b in blocks)
    body = text().decode()
    start, end = body.index("<A>Mye er gjort."), body.index("Resten går bra.</A>") + len("Resten går bra.</A>")
    return audits.read((body[:start] + inside + body[end:]).replace("følge med på ventetiden", advice).encode(), 7, "2025-2026")


def test_the_ministrys_or_the_committees_words_give_no_grade():
    speaks = "Departementet understreker at flere av de kritikkverdige forholdene som Riksrevisjonen har pekt på, er avhengig av større moderniseringsprosjekter som det vil ta år å gjennomføre."
    found = assessed(f"Riksrevisjonen merker seg at {FD} samlet sett fortsatt vurderer situasjonen som alvorlig. {speaks}")
    assert (found["grades"], found["graded_sentences"], found["grades_of"]) == ([], [], [{"ministry": FD, "grades": [], "sentences": []}])
    for other in ("Departementet mener at det ikke er kritikkverdig at køen er lang.", f"{FD} viser til at dette er kritikkverdig.", "Komiteen mener det er sterkt kritikkverdig at køen er lang.",
                  "Etter statsrådens syn er køen ikke tilfredsstillende.", "Riksrevisjonen viser til de kritikkverdige forholdene i 2022.",
                  "Selv om Riksrevisjonen vurderer de nevnte forholdene i forvaltningen som ikke tilfredsstillende, er det positivt at Utenriksdepartementet har greid å gi støtte."):
        assert audits.given(other) == [], other
    assert audits.given("Riksrevisjonen vurderer forholdene som sterkt kritikkverdige.") == ["sterkt kritikkverdig"]
    assert audits.given(f"Det er kritikkverdig at {FD} mener at alt er bra.") == ["kritikkverdig"], "the ministry is what the criticism is of"


def test_a_sentence_that_points_back_stands_with_what_it_points_to():
    before = [f"DIO har hatt krevende rammebetingelser, blant annet fordi {DFD} og {FD} ikke sikret at viktige etableringsaktiviteter ble ferdigstilt til oppstart.", "Dette har medført at viktige oppgaver har blitt nedprioritert."]
    found = assessed("Etter Riksrevisjonens vurdering har ikke sikkerhet vært tilstrekkelig håndtert i programmet. Dette er kritikkverdig.", " ".join([*before, "Riksrevisjonen mener dette er ikke tilfredsstillende."]))
    assert [p["text"] for p in found["graded_sentences"]] == ["Etter Riksrevisjonens vurdering har ikke sikkerhet vært tilstrekkelig håndtert i programmet. Dette er kritikkverdig.", " ".join([*before, "Riksrevisjonen mener dette er ikke tilfredsstillende."])]
    assert found["grades_of"] == [{"ministry": m, "grades": ["ikke tilfredsstillende"], "sentences": [1]} for m in (DFD, FD)], "the first names neither of them"
    alone = assessed("Noe annet.", f"{HOD} har ikke sørget for hjelpen.", "Dette er kritikkverdig.")
    assert alone["graded_sentences"] == [said(f"{HOD} har ikke sørget for hjelpen. Dette er kritikkverdig.")], "the paragraph before it, when it is a paragraph of its own"
    assert assessed("Dette er kritikkverdig.")["graded_sentences"] == [], "nothing to stand with: not used"


def test_a_sentence_takes_the_ministry_its_paragraph_has_named():
    found = assessed(f"{DFD} og {FIN} har et særlig ansvar.", "Riksrevisjonen finner mangler i virkemidlene. Samlet sett vurderer Riksrevisjonen dette som ikke tilfredsstillende.",
                     "Kommunal- og distriktsdepartementet skal bidra til at styringen er samordnet. Det er ikke tilfredsstillende at det mangler en mekanisme.")
    assert {g["ministry"]: g["sentences"] for g in found["grades_of"]} == {DFD: [], FIN: [], "Kommunal- og distriktsdepartementet": [1]}, "a name in another paragraph is not enough"
    assert found["graded_sentences"][1]["text"].startswith("Kommunal- og distriktsdepartementet skal")


def test_a_sentence_that_leads_a_list_has_the_list_and_a_bare_grade_is_no_sentence():
    found = assessed("Kritikkverdig", "Det er kritikkverdig at", f"- {HOD} ikke har planlagt", "- ingen har oversikt", "Resten går bra.")
    assert found["graded_sentences"] == [said("Det er kritikkverdig at", f"{HOD} ikke har planlagt", "ingen har oversikt")] and found["grades"] == ["kritikkverdig"]
    assert assessed(f"{HOD} har mye å gjøre.", "Det er kritikkverdig at")["graded_sentences"] == [], "a list that is not there"
    heading = audits.read(text(assessment=f"{HOD} har mye å gjøre.").replace(b"Overordnet vurdering", "Overordnet vurdering: Ikke tilfredsstillende".encode()), 7, "2025-2026")
    assert heading["graded_sentences"] == [said("Overordnet vurdering: Ikke tilfredsstillende")] and heading["grades"] == ["ikke tilfredsstillende"]


def test_criticism_of_the_ministries_is_not_given_to_the_one_the_advice_names():
    found = assessed("Det er kritikkverdig at departementene ikke har hatt tilstrekkelig styring.", "Riksrevisjonen mener det er kritikkverdig at Medietilsynet har inngått en låneavtale i strid med regelverket.",
                     advice=f"{FIN} klargjør hva som kan dekkes over husleie")
    assert found["ministries"] == [FIN] and found["grades"] == ["kritikkverdig"] and found["grades_of"] == [{"ministry": FIN, "grades": [], "sentences": []}]


def test_what_a_follow_up_retells_of_the_first_audit_is_not_what_it_found():
    earlier = "<Seksjon><Tittel>Opprinnelig undersøkelse om prøver</Tittel><Seksjon><Tittel>Riksrevisjonens konklusjoner og anbefalinger</Tittel><Liste><Pkt><A>Funnet i 2022.</A></Pkt></Liste></Seksjon></Seksjon>"
    body = text().decode().replace("<Seksjon><Tittel>Anbefalinger", earlier + "<Seksjon><Tittel>Anbefalinger", 1).encode()
    assert audits.read(body, 7, "2025-2026")["conclusions"] == [said("Prøvene tar for lang tid."), said("Ingen har oversikt.")]


@pytest.mark.parametrize("after", ["Særmerknad fra medlemmet Prøve:", "Medlemmet Per Prøve har følgende merknad i kollegiemøte 1. februar 2025", "Statsrådens svar av 1. mai 2025 til Riksrevisjonen er vedlagt Riksrevisjonens dokument.",
                                   "Dokument 3:7 (2025−2026) Riksrevisjonen si undersøking vart sendt til statsråden til fråsegn. Svaret frå statsråden følgjer i vedlegg 2.", "Riksrevisjonen har ingen fleire merknader i saka."])
def test_a_members_own_remark_and_the_lines_on_the_answer_are_not_riksrevisjonens(after: str):
    """They stand last under the same heading as the advice, and the remark carries the member's name."""
    advice = "<Tittel>Anbefalinger</Tittel><A>Riksrevisjonen anbefaler departementet å:</A><Liste><Pkt><A>følge med på ventetiden</A></Pkt></Liste>"
    body = text().decode()
    assert advice in body
    found = audits.read(body.replace(advice, advice + f"<A>{after}</A><A>I tillegg bør det rettes en anbefaling til.</A><Liste><Pkt><A>og et punkt</A></Pkt></Liste>").encode(), 7, "2025-2026")
    assert found == audits.read(text(), 7, "2025-2026")


def test_advice_that_speaks_of_what_is_sent_or_has_no_advice_is_kept():
    for words in ("Riksrevisjonen har ingen anbefalinger.", "Riksrevisjonen anbefaler at saken er lagt fram for Stortinget før jul."):
        assert [a["text"] for a in audits.read(text().replace("Riksrevisjonen anbefaler departementet å:".encode(), words.encode()), 7, "2025-2026")["advice"]] == [words, "følge med på ventetiden"]


def test_the_ministers_answer_under_a_heading_inside_the_conclusions_is_not_a_conclusion():
    inside = "<Seksjon><Tittel>Konklusjoner og anbefalinger</Tittel><A>Systemet svikter.</A><Seksjon><Tittel>Statsrådens svar</Tittel><A>Statsråden er enig.</A></Seksjon><Seksjon><Tittel>Riksrevisjonens uttalelse til statsrådens svar</Tittel><A>Ingen merknad.</A></Seksjon></Seksjon>"
    body = text().decode()
    start, end = body.index("<Seksjon><Tittel>Konklusjoner"), body.index("<Seksjon><Tittel>Overordnet")
    assert audits.read((body[:start] + inside + body[end:]).encode(), 7, "2025-2026")["conclusions"] == [said("Systemet svikter.")]


def test_a_grade_riksrevisjonen_gives_after_conceding_what_the_ministry_says_counts():
    """Issue #709: the sentence is Riksrevisjonen's own, whoever its first clause quotes."""
    for words in (f"Selv om {HOD} viser til at køen er kortere, mener Riksrevisjonen at det er kritikkverdig.",
                  "Sjølv om departementet viser til tiltaka, meiner Riksrevisjonen at det er kritikkverdig."):
        assert audits.given(words) == ["kritikkverdig"], words
    assert audits.given("Selv om departementet mener det er kritikkverdig, går arbeidet sakte.") == []


def test_the_plural_of_a_grade_counts_when_it_is_said_of_what_stands_before():
    assert audits.given("Manglene er kritikkverdige og må rettes.") == ["kritikkverdig"]
    assert audits.given("Manglene er sterkt kritikkverdige og må rettes.") == ["sterkt kritikkverdig"]
    assert audits.given("Riksrevisjonen viser til de kritikkverdige og alvorlige forholdene.") == []


FIN, DFD = "Finansdepartementet", "Digitaliserings- og forvaltningsdepartementet"
KDD = "Kommunal- og distriktsdepartementet"


def several(assessment: str, heading: str = "Overordnet vurdering: Ikke tilfredsstillende", background: str = "") -> dict:
    body = f"""<Innstilling><Kapittel><Tittel>Riksrevisjonens undersøkelse av ressursbruk, Dokument 3:15 (2025–2026)</Tittel>
      <Seksjon><Tittel>Bakgrunn</Tittel><A>{background}</A></Seksjon>
      <Seksjon><Tittel>Overordnet vurdering</Tittel></Seksjon><Seksjon><Tittel>{heading}</Tittel>{assessment}</Seksjon></Kapittel></Innstilling>""".encode()
    return audits.read(body, 15, "2025-2026")


def test_the_overall_grade_is_the_audits_and_a_ministry_has_it_only_with_the_sentence_that_names_it_responsible():
    """Issue #709, Dokument 3:15 (2025–2026): «Samlet sett vurderer Riksrevisjonen dette som ikke tilfredsstillende.» names no ministry."""
    responsible = f"{DFD} og {FIN} har et særlig ansvar for virkemidlene."
    found = several(f"<A>{responsible}</A><A>Informasjon mangler. Samlet sett vurderer Riksrevisjonen dette som ikke tilfredsstillende.</A>"
                    f"<A>{KDD} skal bidra til samordning. Det er ikke tilfredsstillende at det mangler en mekanisme.</A>")
    assert found["overall"]["grade"] == "ikke tilfredsstillende" and found["overall"]["sentences"] == [0]
    assert found["overall"]["responsible"] == [{"ministry": DFD, "sentence": responsible}, {"ministry": FIN, "sentence": responsible}]


def test_a_ministry_is_named_responsible_only_by_a_sentence_that_says_so():
    sentence = f"{HOD} har det overordnede ansvaret for politikken."
    assert several("<A>Køen er lang. Samlet sett er dette kritikkverdig.</A>", "Overordnet vurdering", sentence)["overall"] == {"grade": "kritikkverdig", "sentences": [0], "responsible": []}, "the audit names no ministry outside the background"
    for words, named in ((sentence, True), (f"{HOD} har ikke tatt ansvaret.", False), (f"Har {HOD} et ansvar?", False), (f"{HOD} skal bidra til samordning.", False)):
        found = several(f"<A>Det er ikke tilfredsstillende at {HOD} venter.</A>", background=words)
        assert (HOD in [r["ministry"] for r in found["overall"]["responsible"]]) is named, words


def test_an_audit_without_an_overall_grade_is_given_none():
    assert several("<A>Det er kritikkverdig at køen er lang.</A>", "Overordnet vurdering")["overall"] is None
    of_two = f"<A>Riksrevisjonen mener det samlet sett er kritikkverdig at {HOD} venter.</A>"
    assert several(of_two, "Overordnet vurdering")["overall"]["responsible"] == [{"ministry": HOD, "sentence": f"Riksrevisjonen mener det samlet sett er kritikkverdig at {HOD} venter."}]


POL, SD = "Justis- og beredskapsdepartementet", "Samferdselsdepartementet"


@pytest.mark.parametrize("ministry, sentence", [   # issue #709, QA: the four sentences as the committee's recommendations have them
    (HOD, f"{HOD} har det overordnede ansvaret for at befolkningen får gode og likeverdige helse- og omsorgstjenester."),
    (POL, f"{POL} har ansvar for etatsstyringen av politiet."),
    (POL, f"{POL} har det faglige, budsjettmessige og administrative ansvaret for PST."),
    (SD, f"{SD} har som sektormyndighet og eier et overordnet ansvar for å sørge for at Entur har rammer."),
])
def test_the_elaboration_of_the_conclusions_can_say_who_is_responsible(ministry: str, sentence: str):
    body = f"""<Innstilling><Kapittel><Tittel>Riksrevisjonens undersøkelse, Dokument 3:12 (2023–2024)</Tittel>
      <Seksjon><Tittel>Sammendrag</Tittel><Seksjon><Tittel>Utdyping av konklusjoner</Tittel><Seksjon><Tittel>Styringen er svak</Tittel><A>{sentence}</A></Seksjon></Seksjon></Seksjon>
      <Seksjon><Tittel>Overordnet vurdering: Kritikkverdig</Tittel><A>Det er kritikkverdig at {ministry} venter.</A></Seksjon></Kapittel></Innstilling>""".encode()
    found = audits.read(body, 12, "2023-2024")
    assert found["overall"]["responsible"] == [{"ministry": ministry, "sentence": sentence}]
    assert found["conclusions"] == [] and len(found["graded_sentences"]) == 1, "the elaboration is read for responsibility only"


def test_what_the_committee_and_the_minister_say_of_responsibility_is_not_the_audits():
    for heading in ("Komiteens merknader", "Statsrådens svar", "Opprinnelig undersøkelse"):
        body = f"""<Innstilling><Kapittel><Tittel>Riksrevisjonens undersøkelse, Dokument 3:12 (2023–2024)</Tittel>
          <Seksjon><Tittel>{heading}</Tittel><Seksjon><Tittel>Utdyping av konklusjoner</Tittel><A>{HOD} har ansvaret for dette.</A></Seksjon></Seksjon>
          <Seksjon><Tittel>Overordnet vurdering: Kritikkverdig</Tittel><A>Det er kritikkverdig at {HOD} venter.</A></Seksjon></Kapittel></Innstilling>""".encode()
        assert audits.read(body, 12, "2023-2024")["overall"]["responsible"] == [], heading


# --- a point with a list of its own (issue #707) --------------------------------------------------------------------------

# Dokument 3:14 (2023–2024), «Overordnet vurdering»: the point as the committee's recommendation (Innst. 87 S (2024–2025)) has it, in its own words.
SD_LEAD = "Det er kritikkverdig at"
SD_ITEMS = ("det i fleire år har vore rapportert om dårleg måloppnåing og auka omfang av forseinkingar og innstillingar utan at Samferdselsdepartementet har gjennomført tilstrekkelege tiltak for å nå måla",
            "jernbaneinfrastrukturen er dårleg halden ved like og manglar fornying", "aktørane og bruken av verkemiddel har vore for dårleg samordna",
            "dei økonomiske insentiva i for liten grad har bidrege til å førebyggje driftsavvik")


def nested(lead: str, *items: str) -> str:
    return f"<Liste><Pkt><A>{lead}</A><Liste>" + "".join(f"<Pkt><A>{x}</A></Pkt>" for x in items) + "</Liste></Pkt></Liste>"


def test_a_point_with_a_list_of_its_own_keeps_it_and_nothing_runs_together():
    point = nested(SD_LEAD, *SD_ITEMS)
    body = f"""<Innstilling><Kapittel><Tittel>Riksrevisjonens undersøkelse av jernbanen, Dokument 3:14 (2023–2024)</Tittel>
      <Seksjon><Tittel>Konklusjoner</Tittel>{point}</Seksjon>
      <Seksjon><Tittel>Overordnet vurdering</Tittel>{point}</Seksjon>
      <Seksjon><Tittel>Anbefalinger</Tittel><A>Riksrevisjonen anbefaler at Samferdselsdepartementet:</A>{point}</Seksjon></Kapittel></Innstilling>""".encode()
    found, sd = audits.read(body, 14, "2023-2024"), "Samferdselsdepartementet"
    assert found["conclusions"] == [said(SD_LEAD, *SD_ITEMS)]
    assert found["advice"] == [advised(f"Riksrevisjonen anbefaler at {sd}:", kind="paragraph"), advised(SD_LEAD, *SD_ITEMS)]
    assert found["graded_sentences"] == [said(SD_LEAD, *SD_ITEMS)], "the grade is in what leads; the ministry is named in the list"
    assert found["grades"] == ["kritikkverdig"] and found["ministries"] == [sd] and found["grades_of"] == [{"ministry": sd, "grades": ["kritikkverdig"], "sentences": [0]}]


def test_a_grade_in_a_point_under_the_list_counts_and_a_deeper_list_is_not_run_together():
    deeper = f"<Liste><Pkt><A>Funnene:</A><Liste><Pkt><A>Det er kritikkverdig at {HOD} venter</A><Liste><Pkt><A>i ett år</A></Pkt></Liste></Pkt></Liste></Pkt></Liste>"
    body = text().decode().replace("<Seksjon><Tittel>Overordnet vurdering</Tittel>", f"<Seksjon><Tittel>Overordnet vurdering</Tittel>{deeper}", 1)
    found = audits.read(body.encode(), 7, "2025-2026")
    assert said("Funnene:", f"Det er kritikkverdig at {HOD} venter", "i ett år") in found["graded_sentences"]


# --- who is responsible, from the report itself (issue #831) -------------------------------------------------------------

class Line(SimpleNamespace):
    """A line of a PDF as kudos.pdf gives it."""


def report(*lines: str, page: int = 7) -> list:
    return auditreports.paragraphs([Line(page=page, y=700.0 - 12 * n, size=10.0, text=words) for n, words in enumerate(lines)])


@pytest.mark.parametrize("words, found", [
    (f"{HOD} har det overordnede ansvaret for sykehusene.", True), (f"Videre har {HOD} et særlig ansvar for køen.", True), (f"{HOD} fikk ansvar for å følge opp planen.", True),
    (f"{HOD} hadde ansvaret for plattformen fram til 2025.", False), (f"{HOD} har delegert ansvaret til direktoratet.", False), (f"{HOD} har tillit til de ansvarlige etatene.", False),
    (f"{HOD} har ikke ansvar for dette.", False), (f"Har {HOD} et ansvar for dette?", False), (f"{HOD} mener at {HOD} har et ansvar for dette.", False), ("Departementet har det overordnede ansvaret.", False),
])
def test_a_report_names_a_ministry_responsible_only_by_a_sentence_that_says_so(words: str, found: bool):
    assert auditreports.responsible_in(report("Køen er lang.", words), HOD) == ({"sentence": words, "page": 7} if found else None)


def test_the_overall_responsibility_goes_before_another_that_stands_earlier():
    parts = [*report(f"{HOD} har ansvar for skjemaet.", page=2), *report(f"{HOD} har det overordnede ansvaret for sykehusene.", page=9)]
    assert auditreports.responsible_in(parts, HOD) == {"sentence": f"{HOD} har det overordnede ansvaret for sykehusene.", "page": 9}


@pytest.mark.parametrize("elsewhere, sentence", [
    ("Nansen-programmet er stort.", f"{HOD} har ansvar for Nansen-programmet."), ("Nansenprogrammet er stort.", f"{HOD} har ansvar for Nansenprogrammet."),
    ("Programmet er stort.", None),                                    # nobody can know whether it has a hyphen
    ("Nansenprogrammet er stort. Nansen-programmet er dyrt.", None),   # written both ways
])
def test_a_word_divided_over_two_lines_is_read_as_the_report_writes_it_elsewhere(elsewhere: str, sentence: str | None):
    found = auditreports.responsible_in(report(elsewhere, "Helse- ", "og omsorgsdepartementet har ansvar for Nansen-", "programmet."), HOD)
    assert (found and found["sentence"]) == sentence


def test_only_a_pair_with_an_overall_grade_and_no_sentence_needs_the_report():
    audit = {"ministries": [HOD, OED], "overall": {"grade": "kritikkverdig", "sentences": [0], "responsible": [{"ministry": OED, "sentence": "X"}]}}
    assert auditreports.missing(audit) == [HOD] and auditreports.missing({**audit, "overall": None}) == []


def big(*lines: str, page: int, size: float = 20.0) -> list:
    return auditreports.paragraphs([Line(page=page, y=700.0 - 3 * size * n, size=size, text=words) for n, words in enumerate(lines)])


@pytest.mark.parametrize("letter", ["Svarbrev frå statsrådane", "Svar frå statsråden", "Statsrådens svar", "Statsrådenes svar", "Riksrevisjonens brev til statsråden i departementet", "Brev frå Riksrevisjonen til statsråden"])
def test_a_ministers_letter_bound_into_the_report_is_not_riksrevisjonens_words(letter: str):
    """As in 3:13 (2024-2025), p. 38, where a minister wrote the sentence (QA on #879)."""
    sentence = f"{HOD} har det overordnede ansvaret for sykehusene."
    filler = report(*(["Dette er rapportens egen tekst, og den er lang nok til at skriften er den vanlige."] * 3), page=1)
    inside = [*filler, *big("Vedlegg 2:", letter, page=30), *report(sentence, page=31), *big("Et avsnitt i brevet", page=32, size=13.0), *report(sentence, page=33)]
    assert auditreports.responsible_in(inside, HOD) is None
    after = [*inside, *big("Vedlegg 3:", "Rapport", page=40), *report(sentence, page=41)]
    assert auditreports.responsible_in(after, HOD) == {"sentence": sentence, "page": 41}
    chapter = [*filler, *big("7 " + letter, page=5), *report(sentence, page=5), *big("8 Metode", page=6), *report(sentence, page=6)]
    assert auditreports.responsible_in(chapter, HOD)["page"] == 6   # a chapter on the answer ends at the next chapter


# The pairs without a sentence, by session, number and ministry: eight where the report has none, and three where it is too wide.
NONE_FOUND = {("2023-2024-6", HOD), ("2024-2025-4", "Utenriksdepartementet"), ("2025-2026-11", "Utenriksdepartementet"), ("2025-2026-5", "Arbeids- og inkluderingsdepartementet"),
              *(("2024-2025-16", m) for m in ("Digitaliserings- og forvaltningsdepartementet", "Forsvarsdepartementet", "Utenriksdepartementet", "Justis- og beredskapsdepartementet"))}
WIDE = {("2024-2025-13", "Klima- og miljødepartementet"), ("2024-2025-5", "Arbeids- og inkluderingsdepartementet"), ("2024-2025-5", "Kommunal- og distriktsdepartementet")}


def test_the_file_has_a_sentence_only_where_it_ties_the_ministry_to_what_was_audited():
    """A sentence counts only if it, or the text in the same place, ties the ministry to what was audited (QA's ruling on #879)."""
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("audit_reports", root / "scripts" / "audit_reports.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    rows = [json.loads(line) for line in script.OUT.read_text("utf-8").splitlines()]
    short = lambda r: (r["audit"].removeprefix("storting:audit:dok3-"), r["ministry"])   # noqa: E731
    assert len(set(map(short, rows))) == len(rows) == 24
    assert {short(r) for r in rows if r["sentence"] is None} == NONE_FOUND | WIDE
    assert {(r["audit"], r["ministry"]): r["page"] for r in rows if r["sentence"]} == script.TIED and len(script.TIED) == 13
    assert {(a.removeprefix("storting:audit:dok3-"), m) for a, m in script.TOO_WIDE} == WIDE
    for r in rows:
        assert r["ministry"] in audits.MINISTRIES and r["url"].startswith("https://www.stortinget.no/globalassets/pdf/") and len(r["sha256"]) == 64 and r["read_on"] >= "2026-12-26"
        assert r["sentence"] is None or r["ministry"] in auditreports._named(r["sentence"]), r["sentence"]


def test_a_sentence_nobody_has_read_is_left_out_and_said(monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("audit_reports", Path(__file__).resolve().parents[1] / "scripts" / "audit_reports.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    sentence = f"{HOD} har det overordnede ansvaret for sykehusene."
    monkeypatch.setattr(script.pdf, "lines", lambda body: [Line(page=7, y=700.0, size=10.0, text=sentence)])
    audit = {"id": "storting:audit:dok3-2026-2027-9", "ministries": [HOD], "overall": {"responsible": []}}
    assert script.rows_of(audit, b"", "https://www.stortinget.no/globalassets/pdf/x.pdf", "2026-12-26")[0]["sentence"] is None and sentence in capsys.readouterr().err
    monkeypatch.setitem(script.TIED, (audit["id"], HOD), 7)
    assert script.rows_of(audit, b"", "https://www.stortinget.no/globalassets/pdf/x.pdf", "2026-12-26")[0] | {"sha256": ""} == {
        "audit": audit["id"], "ministry": HOD, "sentence": sentence, "page": 7, "url": "https://www.stortinget.no/globalassets/pdf/x.pdf", "sha256": "", "read_on": "2026-12-26"}


# --- a ministry's nynorsk name, and findings that stand only as the committee's quotes (issue #1020). The words are the recommendations' own. ---

UD = "Utenriksdepartementet"
SYRIA = """<Innstilling><Kapittel><Tittel>Sammendrag</Tittel>
  <Seksjon><Tittel>Konklusjonar</Tittel><Liste><Pkt><A>Det er for lite sporbarheit i forvaltninga av bistanden til Syria-krisa.</A></Pkt></Liste></Seksjon>
  <Seksjon><Tittel>Overordna vurdering</Tittel><Seksjon><Tittel>Ikkje tilfredsstillande</Tittel><A>Det er ikkje tilfredsstillande at</A><Liste>
    <Pkt><A>dokumentasjonen og arkiveringa til Utanriksdepartementet er mangelfull og lite oversiktleg</A></Pkt></Liste></Seksjon></Seksjon>
  <Seksjon><Tittel>Utdjuping av konklusjonar</Tittel><A>Utanriksdepartementet har eit ansvar for å følgje opp tilskotsmidlane dei forvaltar, på ein forsvarleg måte.</A></Seksjon>
  <Seksjon><Tittel>Tilrådingar</Tittel><A>Riksrevisjonen tilrår at Utanriksdepartementet</A><Liste><Pkt><A>gjer saksbehandlinga meir sporbar</A></Pkt></Liste></Seksjon>
  </Kapittel></Innstilling>"""   # Innst. 92 S (2023–2024)


def test_the_nynorsk_name_of_the_foreign_ministry_is_the_ministry():
    found = audits.read(SYRIA.encode(), 13, "2022-2023")
    assert (found["ministries"], found["grades"]) == ([UD], ["ikke tilfredsstillende"]) and found["grades_of"][0]["ministry"] == UD
    assert found["overall"]["grade"] == "ikke tilfredsstillende"
    assert found["overall"]["responsible"] == [{"ministry": UD, "sentence": "Utanriksdepartementet har eit ansvar for å følgje opp tilskotsmidlane dei forvaltar, på ein forsvarleg måte."}]


def remarks(inner: str, own: str = "") -> dict:
    """A recommendation with advice of Riksrevisjonen's own, and what ``inner`` holds under the committee's remarks."""
    return audits.read(f"""<Innstilling><Kapittel><Tittel>Sammendrag</Tittel>{own}<Seksjon><Tittel>Anbefalinger</Tittel><A>Riksrevisjonen anbefaler at {HOD} følger opp.</A></Seksjon></Kapittel>
      <Kapittel><Tittel>Komiteens merknader</Tittel>{inner}</Kapittel></Innstilling>""".encode(), 13, "2023-2024")


def test_findings_that_stand_only_in_the_committees_quotes_are_read():
    found = remarks("""<A>Komiteen viser til Riksrevisjonens konklusjoner:</A>
      <Sitat><A>«De regionale helseforetakene og helseforetakene har kjente utfordringer som i varierende grad gjenspeiles i risikostyringen.</A>
        <Liste><Pkt><A>De fleste fødeavdelingene i helseforetakene gjennomfører få risikovurderinger.</A></Pkt><Pkt><A>Det er manglende systematikk i måten risikostyringen gjennomføres på.</A></Pkt></Liste>
        <A>Mange av retningslinjene for risikostyring er ikke i tråd med god praksis.»</A></Sitat>
      <A>Komiteen slutter seg til Riksrevisjonens konklusjoner.</A>
      <A>Komiteen viser til Riksrevisjonens overordnede vurdering:</A>
      <Sitat><A>«Det er kritikkverdig at mange av foretakene ikke arbeider systematisk med risikostyring. Noen foretak har god praksis i deler av risikostyringen.</A>
        <A>De regionale helseforetakene har ikke i tilstrekkelig grad fulgt opp om helseforetakene har fungerende risikostyringssystemer. Dette er ikke tilfredsstillende.»</A></Sitat>
      <A>Komiteen mener dette er sterkt kritikkverdig.</A>""")   # Innst. 324 S (2023–2024), and one last sentence that is made up
    assert found["conclusions"] == [said("De regionale helseforetakene og helseforetakene har kjente utfordringer som i varierende grad gjenspeiles i risikostyringen.",
                                         "De fleste fødeavdelingene i helseforetakene gjennomfører få risikovurderinger.", "Det er manglende systematikk i måten risikostyringen gjennomføres på."),
                                    said("Mange av retningslinjene for risikostyring er ikke i tråd med god praksis.")]
    assert found["graded_sentences"] == [said("Det er kritikkverdig at mange av foretakene ikke arbeider systematisk med risikostyring."),
                                         said("De regionale helseforetakene har ikke i tilstrekkelig grad fulgt opp om helseforetakene har fungerende risikostyringssystemer. Dette er ikke tilfredsstillende.")]
    assert found["grades"] == ["kritikkverdig", "ikke tilfredsstillende"] and found["overall"] is None and found["ministries"] == [HOD]


def test_a_quote_that_is_a_list_gives_each_point_and_not_the_words_before_it():
    found = remarks("""<Seksjon><Tittel>Om Riksrevisjonens konklusjoner</Tittel><A>Komiteen viser til Riksrevisjonens konklusjoner om at:</A>
        <Liste><Pkt><A>«Andelen studentar som fullfører på normert tid har auka, men det er framleis mange som bruker lang tid på studia.</A></Pkt>
          <Pkt><A>Dei nasjonale kvalitetsprogramma gir merksemd til utdanningskvaliteten.»</A></Pkt></Liste><A>Komiteen slutter seg til Riksrevisjonens konklusjoner.</A></Seksjon>
      <Seksjon><Tittel>Om Riksrevisjonens kritikk</Tittel><A>Komiteen viser til Riksrevisjonens kritikk om at følgende forhold er ikke tilfredsstillende:</A>
        <Liste><Pkt><A>«Det er ikkje lagt godt nok til rette for at undervisarane skal kunne arbeide med kvalitetsutvikling i studieprogramma.</A></Pkt>
          <Pkt><A>Det er ikkje tilfredsstillande at ein stor andel studentar fortsatt ikkje gjennomfører studia på normert tid»</A></Pkt></Liste></Seksjon>""")   # Innst. 97 S (2023–2024)
    assert found["conclusions"] == [said("Andelen studentar som fullfører på normert tid har auka, men det er framleis mange som bruker lang tid på studia."),
                                    said("Dei nasjonale kvalitetsprogramma gir merksemd til utdanningskvaliteten.")]
    assert found["graded_sentences"] == [said("Det er ikkje tilfredsstillande at ein stor andel studentar fortsatt ikkje gjennomfører studia på normert tid")]


@pytest.mark.parametrize("inner", [
    "<A>«Køen er lang.</A><A>Komiteen er enig.</A>",                                      # never closes
    "<A>«Køen er lang» er komiteen enig i.</A>",                                          # the committee goes on after the mark
    "<A>«Køen er lang» og «ingen har oversikt»</A>",                                      # two quotes with the committee's words between them
    "<A>Køen er lang.</A><A>«Ingen har oversikt.»</A>",                                   # does not open at once
    "<Seksjon><Tittel>Komiteens syn</Tittel><A>«Køen er lang.»</A></Seksjon>",            # another heading
])
def test_a_quote_whose_end_is_not_known_is_left_out_whole(inner: str):
    assert remarks(f"<A>Komiteen viser til Riksrevisjonens konklusjoner:</A>{inner}")["conclusions"] == []


def test_a_quote_inside_the_quote_stays_and_a_minoritys_quote_is_not_read():
    assert remarks("<A>Komiteen viser til Riksrevisjonens konklusjoner:</A><A>«Tida blir «eten opp».</A><A>Ingen har oversikt.»</A>")["conclusions"] == [said("Tida blir «eten opp»."), said("Ingen har oversikt.")]
    assert remarks("<A>Komiteens medlemmer fra Prøvepartiet viser til Riksrevisjonens konklusjoner:</A><A>«Køen er lang.»</A>")["conclusions"] == []


def test_the_quotes_are_not_read_when_riksrevisjonens_own_part_has_the_conclusions():
    own = "<Seksjon><Tittel>Konklusjoner</Tittel><A>Prøvene tar for lang tid.</A></Seksjon>"
    found = remarks("<A>Komiteen viser til Riksrevisjonens konklusjoner:</A><A>«Køen er lang.»</A><A>Komiteen viser til Riksrevisjonens kritikk:</A><A>«Det er kritikkverdig at køen er lang.»</A>", own)
    assert found["conclusions"] == [said("Prøvene tar for lang tid.")] and found["graded_sentences"] == []


def test_an_audit_on_no_ministrys_page_is_said_in_the_log(tmp_path: Path, monkeypatch, capsys):
    from stortinget import __main__ as cli
    manifest = {"ok": True, "read_without_a_ministry": ["storting:audit:dok3-2022-2023-13"], "read_without_conclusions": []}
    monkeypatch.setattr(cli, "run_audits", lambda *args, **more: manifest)
    assert cli.main(["audits", "--out", str(tmp_path)]) == 0
    said_there = capsys.readouterr().err
    assert said_there.startswith("[ministries] ") and "storting:audit:dok3-2022-2023-13" in said_there and "no conclusions" not in said_there
