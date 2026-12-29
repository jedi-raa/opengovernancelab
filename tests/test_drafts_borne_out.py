"""Seven sentences written by AI that their source did not bear out, or that left out a limit (issue #998).

Each test holds one fix in ``core/publish/drafts/model_drafts.jsonl``. Where the source is a law, the passages are also looked up in Lovdata's
open pack when it is there (``NLOD_PACK``, as in ``test_demo_casework``); the build's own gate looks them up in every build.
"""

from __future__ import annotations

import html
import json
import os
import re
import tarfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from node_script import run_node
from test_rundskriv_comments_portal import needs_node

ROOT = Path(__file__).resolve().parents[1]
DRAFTS_FILE = ROOT / "core" / "publish" / "drafts" / "model_drafts.jsonl"
DRAFTS = {d["id"]: d for d in map(json.loads, DRAFTS_FILE.read_text("utf-8").splitlines())}
LAWS = Path(os.environ.get("NLOD_PACK") or "/tmp/nlod/gjeldende-lover.tar.bz2")
DOKUMENT_3_15 = "https://www.stortinget.no/globalassets/pdf/dokumentserien/2025-2026/dok3-202526-015.pdf"
PASRL_7_5 = "section:1999-07-02-63:kapittel-8-paragraf-6"
KOMMUNELOVEN_12_1 = "section:2018-06-22-83:kapittel-3-kapittel-1-paragraf-1"


def texts(part: Any, skip: tuple[str, ...] = ("facts", "sources")) -> Iterator[str]:
    """Every text a draft shows, apart from its facts and sources."""
    if isinstance(part, str):
        yield part
    elif isinstance(part, dict):
        for key, value in part.items():
            if key not in skip:
                yield from texts(value, skip)
    elif isinstance(part, list):
        for value in part:
            yield from texts(value, skip)


def section_text(member: str, number: str) -> str:
    """The text of one section in Lovdata's pack, on one line."""
    with tarfile.open(LAWS) as pack:
        xml = pack.extractfile(member).read().decode("utf-8")   # type: ignore[union-attr]
    for article in re.split(r'(?=<article[^>]*class="legalArticle")', xml):
        head = re.search(r'class="legalArticleValue"[^>]*>(.*?)<', article)
        if head and " ".join(html.unescape(head.group(1)).split()) in (f"§ {number}", f"§{number}"):
            body = re.split(r'<article class="changesToParent"', article)[0]
            return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", body)).split()).replace(" .", ".").replace(" ,", ",")
    raise LookupError(number)


def one_line(text: str) -> str:
    return " ".join(text.split())


def test_no_claim_on_opplaeringslova_17_12_says_the_schools_evaluate_every_year():
    """§ 17-12 third paragraph says 'jamleg'; only the information to kommunestyret is at least yearly (fourth paragraph)."""
    cited = [c for d in DRAFTS.values() for c in d.get("claims") or [] if any("17-12" in str(x.get("citation")) for x in c.get("citations") or [])]
    assert len(cited) >= 2
    for claim in cited:
        for sentence in re.split(r"(?<=[.?!])\s+", claim["text"]):
            assert not ("vurder" in sentence and re.search(r"hvert år|årlig", sentence)), sentence
    assert all("jevnlig" in DRAFTS[i]["claims"][1]["text"] for i in ("topic-ask-grunnskolepoeng-low", "topic-way-skole-anew-for"))


def test_the_citizens_brief_cites_the_four_weeks_of_pasient_og_brukerrettighetsloven_wherever_it_states_three_weeks():
    brief = DRAFTS["role_brief-innbygger"]
    four = [name for name, fact in brief["facts"].items() if fact.get("section_id") == PASRL_7_5]
    assert four and any("fire uker" in p for p in brief["facts"][four[0]]["passages"])
    parts = [*brief["summary"], *({**d["why"], "text": f"{d['when']} {d['why']['text']}"} for d in brief["decisions"])]
    said = [p for p in parts if "tre uke" in p["text"]]
    assert said, "the brief states the general deadline somewhere"
    for part in said:
        assert set(four) & set(part["facts"]) and re.search(r"\bfire\b", part["text"]), part["text"]
    assert brief["edited_on"] > brief["written_on"]


def test_the_way_of_an_innbyggerforslag_names_the_limits_of_kommuneloven_12_1():
    brief = DRAFTS["role_brief-horingsinstans"]
    option = next(o for d in brief["decisions"] for o in d["options"] if "innbyggerforslag" in o["title"])
    assert "samme innhold" in option["costs"] and "valgperioden" in option["costs"] and "som regel" in option["gives"]
    fact = brief["facts"][option["facts"][0]]
    assert fact["section_id"] == KOMMUNELOVEN_12_1 and "valgperiode" in fact["statement"] and "plansak" in fact["statement"]
    passages = " ".join(fact["passages"])
    assert "I samme valgperiode kan det ikke fremmes forslag med samme innhold som et tidligere innbyggerforslag." in passages and "pågående plansak" in passages
    assert brief["edited_on"] > brief["written_on"]


@pytest.mark.skipif(not LAWS.exists(), reason="Lovdata's pack of laws is not here")
@pytest.mark.parametrize("brief, member, number", [("role_brief-innbygger", "nl/nl-19990702-063.xml", "7-5"), ("role_brief-horingsinstans", "nl/nl-20180622-083.xml", "12-1")])
def test_the_new_passages_stand_in_the_law(brief: str, member: str, number: str):
    text = section_text(member, number)
    section = {"7-5": PASRL_7_5, "12-1": KOMMUNELOVEN_12_1}[number]
    facts = [f for f in DRAFTS[brief]["facts"].values() if f.get("section_id") == section]
    assert facts
    for fact in facts:
        for passage in fact["passages"]:
            assert one_line(passage) in text, passage


def test_no_role_brief_says_the_ministries_consultations_have_no_deadline():
    """Every row of the ministries' saved list has a deadline (``status_as_written``, ``deadline``): a brief may not say they lack one."""
    for brief in (d for d in DRAFTS.values() if d["kind"] == "role_brief"):
        for text in texts(brief):
            assert not re.search(r"(?:høring\w*|departement\w*)[^.]{0,60}\b(?:ikke|uten|mangler)\b[^.]{0,20}\bfrist", text, re.I), text


def test_the_barnehage_change_says_both_deadlines_and_never_31_october_for_the_rates():
    """§ 27: the rates for 2027 by 30 November 2026. § 1 third paragraph: the pension decisions by 31 October. The gate holds the numbers to the regulation's text."""
    brief = DRAFTS["change-brief-barnehagetilskudd-gammel-forskrift"]
    words = " ".join([brief["what"], *brief["clarify"]])
    assert "30. november 2026 (§ 27)" in brief["what"] and "31. oktober 2026 (§ 1)" in brief["what"]
    for sentence in re.split(r"(?<=[.?!])\s+", words):
        if "satser" in sentence and "31. oktober" in sentence:
            assert sentence.index("31. oktober") > sentence.index("pensjon") > sentence.index("satser"), sentence
    assert brief["written_on"] == "2026-12-29" and brief["review_status"] == "unreviewed"


def test_what_riksrevisjonen_wrote_in_dokument_3_15_is_credited_to_dokument_3_15_with_its_words():
    brief = DRAFTS["ministry_brief-Kommunal- og distriktsdepartementet"]
    for name in ("ingen-oversikt", "sma", "utredning"):
        fact = brief["facts"][name]
        source = brief["sources"][fact["source"]]
        assert source["url"] == DOKUMENT_3_15 and "Dokument 3:15" in source["title"] and "innstilling" not in source["title"], name
        assert fact["passages"] and "find" not in fact, name
    for draft in (brief, DRAFTS["country_brief-EAK"]):
        for fact in draft["facts"].values():
            if "2024" in fact["statement"] and "undersøkelse" in fact["statement"]:
                assert not fact["statement"].startswith("Riksrevisjonen fant"), fact["statement"]
                assert "viser til en undersøkelse fra 2024" in fact["statement"]


@needs_node
def test_the_weekly_check_looks_up_the_words_of_a_ministrys_brief():
    code = (f"import * as m from {json.dumps((ROOT / 'scripts' / 'source_passages.mjs').as_uri())};"
            f"const s = m.quotedIn((await import('node:fs')).readFileSync({json.dumps(str(DRAFTS_FILE))}, 'utf8').split('\\n'));"
            f"console.log(JSON.stringify((s.get({json.dumps(DOKUMENT_3_15)}) || []).map(w => w.where)));")
    where = json.loads(run_node(code, "--input-type=module", check=True, timeout=30).stdout)
    for name in ("ingen-oversikt", "sma", "utredning"):
        assert f"ministry_brief-Kommunal- og distriktsdepartementet {name}" in where


def test_a_projection_says_the_same_share_of_each_age_group_not_as_many():
    """The basis under a :change: or :percent: line says 'hvis like stor del av hver aldersgruppe bruker tjenesten som i dag'."""
    for draft in DRAFTS.values():
        for text in texts(draft):
            if re.search(r"\{line:[^}]*:(?:change|percent):", text) and "like mange" in text:
                assert "aldersgruppe" in text, f"{draft['id']}: {text}"
    assert "like stor del av hver aldersgruppe" in DRAFTS["ministry_brief-Kunnskapsdepartementet"]["summary"][1]["text"]
