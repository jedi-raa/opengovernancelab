"""Above the text of a section or a law: that it changes on a day Lovdata's note gives, or that the day is not known (issue #999)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from test_portal_coming_changes import entry, part
from test_rundskriv_comments_portal import find, render, text

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
S1, S2, S26A = (f"section:2001-01-01-1:paragraf-{n}" for n in ("1", "2", "26a"))
SECTION = {"id": S1, "text": "Kommunen skal prøve."}


def notice(entries, section=SECTION):
    return render("coming.sectionNotice", {"__args": [entries, section]})


def hrefs(node) -> list[str]:
    return [a["attrs"]["href"] for a in find(node, "a")]


def test_a_changed_section_says_the_day_and_leads_to_the_list_of_coming_changes():
    node = notice([entry(date="2999-01-01", parts=[part(note="Endres ved lov 19 juni 2026 nr. 35 (i kraft 1 jan 2999).")])])
    said = text(node)
    assert said.startswith("Endres fra 1.1.2999 ved lov 19.6.2026 nr. 35. Se hva som endres.")
    assert "Teksten under er slik den er før endringen." in said and "passert" not in said
    assert "#kommende-endringer/alle/law%3A2001-01-01-1/2999-01-01" in hrefs(node)


def test_a_new_section_says_from_when_it_applies_and_that_its_text_is_not_held():
    added = part(id="q", section_id=S26A, number="26a", change="add", note="Tilføyes ved lov 19 juni 2026 nr. 35 (i kraft 1 jan 2999).")
    said = text(notice([entry(parts=[added])], {"id": S26A, "text": ""}))
    assert said.startswith("Ny paragraf, gjelder fra 1.1.2999 ved lov 19.6.2026 nr. 35.")
    assert "Paragrafen gjelder ikke ennå, og vi har ikke teksten i dataene." in said and "før endringen" not in said


def test_an_undated_change_says_the_day_is_not_known_and_guesses_none():
    undecided = text(notice([entry(date=None, parts=[part(timing="not_decided", change="repeal", note="Oppheves ved lov 20 juni 2025 nr. 81 (i kraft fra den tid Kongen bestemmer).")])]))
    assert undecided.startswith("Oppheves ved lov 19.6.2026 nr. 35, men datoen er ikke bestemt.")
    unstated = notice([entry(date=None, parts=[part(timing="not_stated")])])
    assert text(unstated).startswith("Endres ved lov 19.6.2026 nr. 35, men Lovdata oppgir ikke når.") and "#kommende-endringer/alle/law%3A2001-01-01-1/" in hrefs(unstated)
    many = render("coming.documentNotice", {"__args": [[entry(parts=[part(id=str(n), section_id=f"s{n}", number=str(n)) for n in range(1, 8)])]]})
    assert text(find(many, "li")[0]).startswith("Fra 1.1.2999: § 1, § 2, § 3, § 4, § 5 og 2 til ved")


def test_a_section_with_no_coming_change_gets_no_line():
    assert notice([]) is None and notice(None) is None
    assert notice([entry(parts=[part(section_id=S2)])]) is None   # another section's change
    assert notice([entry(parts=[part(section_id=None, stands_under="chapter", part="Kapittel 2")])]) is None   # a chapter's note does not say which words


def test_with_effect_is_not_called_in_force_a_passed_day_is_said_and_the_past_tense_is_read():
    assert text(notice([entry(parts=[part(timing="effect")])])).startswith("Endres med virkning fra 1.1.2999")
    passed = text(notice([entry(date="2001-01-01", parts=[part(note="Endret ved lov 19 juni 2026 nr. 35 (i kraft 1 jan 2001).")])]))
    assert "(datoen er passert)" in passed and "allerede har de nye ordene" in passed and "før endringen" not in passed


def test_the_law_page_lists_each_act_and_day_with_its_sections_and_leaves_the_header_to_its_own_line():
    rows = [entry(parts=[part(), part(id="b", section_id=S2, number="2")]), entry(date=None, act_id="law:2025-06-20-81", parts=[part(timing="not_decided")]),
            entry(date="2999-07-01", act_id=None, parts=[part(section_id=None, number=None, part=None, stands_under="header", change="starts")])]
    node = render("coming.documentNotice", {"__args": [rows]})
    items = [text(li) for li in find(node, "li")]
    assert items == ["Fra 1.1.2999: § 1 og § 2 ved lov 19.6.2026 nr. 35. Se hva som endres.", "Dato ikke bestemt: § 1 ved lov 20.6.2025 nr. 81. Se hva som endres."]
    assert render("coming.documentNotice", {"__args": [rows[2:]]}) is None and render("coming.documentNotice", {"__args": [[]]}) is None


def test_the_workbench_names_the_sections_on_its_list_with_the_day_and_a_link():
    rows = [{"id": S1, "number": "§ 1"}, {"id": S26A, "number": "§ 26a"}]
    given = [entry(parts=[part(), part(id="q", section_id=S26A, number="26a", change="add"), part(id="r", section_id=S2, number="2")]), entry(date=None, parts=[part(timing="not_decided")]),
             entry(date="2999-02-01", parts=[part(id="z", section_id=S2, number="2")])]
    code = """(a => { const f = coming.facts(a.given, a.rows, [{ title: "Prøveloven" }], "Fakta");
      return el("p", {}, JSON.stringify(f.map(x => ({ text: x.text, label: x.label, days: x.days, of: [...x.of.keys()], rows: x.rows.size, urls: x.refs.map(r => r.url || r.title) })))); })"""
    found = json.loads(text(render(code, {"given": given, "rows": rows})))
    assert [f["text"] for f in found] == ["Vedtatt endring fra 1.1.2999: § 1 endres og § 26a er ny ved lov 19.6.2026 nr. 35.",
                                          "Vedtatt endring: § 1 endres ved lov 19.6.2026 nr. 35, men datoen er ikke bestemt."]   # § 2 is not on the list
    assert found[0]["label"] == "Fakta" and found[0]["days"] == [found[0]["text"]] and found[0]["of"] == [S1, S26A] and found[0]["rows"] == 0
    assert found[0]["urls"] == ["Prøveloven", "#kommende-endringer/alle/law%3A2001-01-01-1/2999-01-01"]


def test_the_pages_put_the_line_above_the_text_and_the_workbench_reads_it_for_when():
    explorer = (SRC / "explorer.js").read_text("utf-8")
    assert explorer.index("coming.sectionNotice(soon.data, s)") < explorer.index('el("summary", {}, "Paragrafens tekst")')
    assert explorer.index("coming.documentNotice(soon.data)") < explorer.index('el("h3", { id: "liste-paragraf"')
    bench = (SRC / "workbench_duties.js").read_text("utf-8")
    assert 'api(path + "/coming-changes")' in bench and "const news = [...ahead," in bench


def test_the_tense_of_the_note_is_read_case_blind_and_in_nynorsk_and_an_unknown_verb_says_nothing():
    """QA on PR 1243: «Vert endra ved» and a lowercase «oppheves» were read as past, and the page said the old text had the new words."""
    for note in ("Vert endra ved lov 19 juni 2026 nr. 48 (i kraft 1 jan 2999).", "Vert oppheva ved lov 19 juni 2026 nr. 48 (i kraft 1 jan 2999).", "oppheves ved forskrift 1 des 2026 nr. 9 (i kraft 1 jan 2999)."):
        said = text(notice([entry(parts=[part(note=note)])]))
        assert "Teksten under er slik den er før endringen." in said and "allerede" not in said, note
    for note in ("Endra ved lov 19 juni 2026 nr. 48 (i kraft 1 jan 2999).", "opphevet ved lov 19 juni 2026 nr. 48 (i kraft 1 jan 2999)."):
        said = text(notice([entry(parts=[part(note=note)])]))
        assert "allerede har de nye ordene" in said and "før endringen" not in said, note
    unknown = text(notice([entry(parts=[part(note="Se lov 19 juni 2026 nr. 48 (i kraft 1 jan 2999).")])]))
    assert "før endringen" not in unknown and "allerede" not in unknown


def test_a_section_without_text_gets_no_sentence_about_the_text_under():
    """Elmålerforskriften § 41b: added on one day and repealed on a later one, with no text in the data."""
    added = part(change="add", note="Tilføyes ved forskrift 1 des 2026 nr. 9 (i kraft 1 jan 2999).")
    repealed = part(id="r", change="repeal", note="oppheves ved forskrift 2 des 2026 nr. 10 (i kraft 1 jan 3000).")
    said = text(notice([entry(parts=[added]), entry(date="3000-01-01", act_id="forskrift:2026-12-02-10", parts=[repealed])], {"id": S1, "text": ""}))
    assert "Paragrafen gjelder ikke ennå, og vi har ikke teksten i dataene." in said and "Teksten under" not in said and "allerede" not in said
