"""Where the law could be simpler: what a program finds, and what an AI model proposes from it (issue #1267).

``ogl_publish.simplification`` finds the signs. This step gives it the tables of the build, the headers of the files in Lovdata's packs (in force, last changed, basis, EEA references), and the
repeals in Norsk Lovtidend. Every finding is a program's and unreviewed.

Two kinds of line in the files given with ``--model-drafts`` go with them. ``simplification_sign`` says for each sign what can be done and what speaks for and against. ``simplification_rule_proposal``
is a proposal for one case. **A proposal rests on findings**: ``rests_on`` names the sign and the documents, forms or words of the title. When one of them is no longer found, or a quoted section
has other words, the proposal is left out and noted. Figures in it are written as ``{hours}`` and are put in from the findings here; any other figure must stand in a section it quotes.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from law_graph_agent.kept import Kept
from lxml import html as lxml_html

from .. import simplification as simple
from ..build import Build
from ..modeltext import REVIEW_STATUS, day_nb, marking_faults
from ..tables import Column, Table
from . import outdatedreferences
from .euacts import _members
from .modeltext import INPUT, drafts_of, sources_of
from .moreduties import _spaces

SIGN_KIND, PROPOSAL_KIND = "simplification_sign", "simplification_rule_proposal"
PACKS = ("laws_pack", "regulations_pack")
FEWEST = 200  # a build of all current law finds far more; fewer means that a sign has stopped working
MARKING = "simplification: every text by a model names the model, is unreviewed and says so"
_MARKS = {"id", "kind", "written_on", "generated_by", "review_status"}
SIGN_FIELDS = _MARKS | {"sign", "what", "pro", "con"}
TEXTS = ("title", "fact", "purpose", "loses", "what", "pro", "con")
PROPOSAL_FIELDS = _MARKS | {"place", "lane", "rests_on", "quotes", "sources", "documents", *TEXTS}
_DOCUMENT_ID = re.compile(r"\b\d{4}-\d\d-\d\d-\d+\b")
_NOT_A_FIGURE = re.compile(r"\b\d{4}-\d\d-\d\d-\d+\b|§§?\s*[\d-]+[a-z]?|\d{1,2}\. (?:januar|februar|mars|april|mai|juni|juli|august|september|oktober|november|desember)|\b(?:1[6-9]|20)\d\d\b")

_MARK_COLUMNS = (
    Column("written_on", nullable=False, description="the day the model wrote it (YYYY-MM-DD)"), Column("generated_by", "json", nullable=False, description="model and version"),
    Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    Column("mark", nullable=False, description="the words that stand beside it wherever it is shown: AI wrote it, model, date, not validated"),
)
FINDING = Table(
    name="simplification_finding", sources=("law_graph", *PACKS, outdatedreferences.INPUT),
    description="A sign, found by a program, that a law or a regulation could be simpler. A possible one: nobody has reviewed it, and how often each sign is right stands in simplification_sign. How old a rule is, is no sign.",
    key=("id",), indexes=(("document_id",), ("sign",)),
    columns=(
        Column("id", nullable=False), Column("sign", nullable=False, description="one of " + ", ".join(simple.SIGNS)),
        Column("lane", nullable=False, description="what kind of proposal it leads to: clear (away), settle (find out or put right), merge, align, digital, plain (words) or ask (only a question). A guard turns clear into ask"),
        Column("document_id", nullable=False), Column("section_ids", "json", nullable=False, description="the sections it is in, at most twelve"), Column("sections", "integer", nullable=False, description="how many sections it is in; 0 when it is about the whole"),
        Column("why", nullable=False, description="what the program found, in a sentence this project's code wrote from the source"), Column("quotes", "json", nullable=False, description="the source's own words, shortened"),
        Column("facts", "json", nullable=False, description="the figures and ids behind it, by sign"),
        Column("guards", "json", nullable=False, description="what calls for care: constitution, right, penalty, safety, eea, leaned_on (forty others or more point to it)"),
        Column("also", "json", nullable=False, description="the other rules it is about: document_id, and section_id and words where one section is meant"),
        Column("used_by", "integer", nullable=False, description="how many other laws and regulations point to the document"), Column("forms", "integer", nullable=False, description="how many forms build on it, as the register states"),
        Column("made", "integer", nullable=False, description="the year it was made. A fact, and no reason"), Column("changed", "integer", nullable=False, description="the year of the last change in its header, or the year it was made"),
        Column("signs", "integer", nullable=False, description="how many different signs the rule has. A plain count, and what the page orders the list by"),
        Column("method", nullable=False), Column("method_version", "integer", nullable=False), Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))
SIGN = Table(
    name=SIGN_KIND, sources=(INPUT,), description="What can be done where a sign is found, with what speaks for and against, by an AI model; and how often two AI readers said that a finding with this sign can lead to something.",
    key=("sign",),
    columns=(
        Column("id", nullable=False), Column("sign", nullable=False), Column("lane", nullable=False), Column("findings", "integer", nullable=False, description="how many this build has"),
        Column("what", nullable=False), Column("pro", nullable=False), Column("con", nullable=False),
        Column("sample", "json", nullable=False, description="a drawn sample: read, both_yes, both_no, split; remade when the rule for the sign was changed after the sample was read. The readers were two AI models, and no lawyer has read them"), *_MARK_COLUMNS,
    ))
PROPOSAL = Table(
    name=PROPOSAL_KIND, sources=(INPUT, "law_graph"),
    description="A proposal to make the rules simpler, written by an AI model from findings of the program. Unreviewed.",
    key=("id",),
    columns=(
        Column("id", nullable=False), Column("place", "integer", nullable=False, description="the order the model wrote them in; no ranking"), Column("sign", nullable=False), Column("lane", nullable=False), Column("title", nullable=False),
        Column("fact", nullable=False, description="what the sources say. The model wrote the sentence, and the build put the figures in"), Column("quotes", "json", nullable=False, description="sections with their own words: section_id, document_id, number, words"),
        Column("sources", "json", nullable=False, description="published pages it rests on besides the law: title, url, read_on"), Column("findings", "json", nullable=False, description="ids of the findings it rests on"),
        Column("documents", "json", nullable=False, description="the laws and regulations to open first"),
        Column("purpose", nullable=False, description="analysis: what the rule is for"), Column("loses", nullable=False, description="analysis: who can lose by a change"),
        Column("what", nullable=False, description="proposal: what to do"), Column("pro", nullable=False), Column("con", nullable=False), *_MARK_COLUMNS,
    ))
TABLES = (FINDING, SIGN, PROPOSAL)


def mark(line: Mapping[str, Any]) -> str:
    return f"Skrevet av KI ({line['generated_by']['model']} {line['generated_by']['version']}, {day_nb(line['written_on'])}). Ikke validert."


def read_header(item: tuple[str, str]) -> dict[str, Any]:
    """What the header of one file in the packs says, and how many words the act has."""
    name, markup = item
    root = lxml_html.document_fromstring(markup.encode("utf-8"), parser=lxml_html.HTMLParser(encoding="utf-8"))
    fields = {dd.get("class"): dd for dd in root.xpath("//header//dd[@class]")}
    said = lambda name: " ".join(fields[name].text_content().split()) if name in fields else ""  # noqa: E731
    main = root.find(".//main")
    return {"file": name, "in_force": said("dateInForce"), "changed_on": said("lastChangeInForce"), "basis": [a.get("href") for a in fields["basedOn"].iter("a") if a.get("href")] if "basedOn" in fields else [],
            "eea": bool(said("eeaReferences")) or bool(simple.names_eea(said("miscInformation"))), "words": len(main.text_content().split()) if main is not None else 0}


def headers(build: Build) -> dict[str, dict[str, Any]]:
    by_file = {d["source_path"]: d["id"] for d in build.rows("document")}
    out = {}
    for name in PACKS:
        for found in Kept.from_environment(f"simplification-{name.replace('_', '-')}", [Path(__file__), Path(simple.__file__)]).each_on_all_cores(_members(Path(build.input(name).path)), read_header):
            if found["file"] in by_file:
                out[by_file[found["file"]]] = found
    return out


def _filled(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def sign_made_wrong(line: Mapping[str, Any]) -> list[str]:
    faults = marking_faults(line)
    if set(line) != SIGN_FIELDS:
        return [*faults, "fields"]
    return faults + [k for k in ("what", "pro", "con") if not _filled(line[k])] + (["sign"] if line["sign"] not in simple.SIGNS else [])


def proposal_made_wrong(line: Mapping[str, Any]) -> list[str]:
    faults = marking_faults(line)
    if set(line) != PROPOSAL_FIELDS:
        return [*faults, "fields"]
    rests = line["rests_on"]
    chosen = set(rests) - {"sign"}
    return faults + [k for k in TEXTS if not _filled(line[k])] + [name for name, wrong in (
        ("lane", line["lane"] not in simple.LANES), ("rests_on", rests.get("sign") not in simple.SIGNS or len(chosen) > 1 or not chosen <= {"documents", "form_ids", "title_words"}),
        ("quotes", any(set(q) != {"section_id", "words"} or not all(map(_filled, q.values())) for q in line["quotes"])),
        ("sources", any(set(s) != {"title", "url", "read_on"} or not str(s["url"]).startswith("https://") for s in line["sources"])),
    ) if wrong]


_REPEALS = re.compile(r"\b(?:opphev|fjern|slett|rydd|avvikl)", re.I)
_WAS_REPEALED = re.compile(r"\b(?:ble|er) (?:vedtatt )?opphevet\b", re.I)   # what has happened to another act. A fact may say it


_ONE_ACT = r"(?:lov|forskrift) \d{4}-\d\d-\d\d-\d+"
_WEIGHED_FIRST = re.compile(rf"Er svaret nei, kan (?:den|begge|alle) oppheves, men {_ONE_ACT}(?:(?:, {_ONE_ACT})* og {_ONE_ACT})? gir en rettighet som må vurderes for seg først\.")


def asks_for_repeal(row: Mapping[str, Any], guarded: Iterable[str], only_rights: bool = True) -> list[str]:
    """The texts of a proposal that speak of a repeal though a rule it rests on (``guarded``) gives a right, is part of the constitution or is leaned on. One form is allowed, and only in ``what`` of a
    question, word for word: "Er svaret nei, kan begge oppheves, men forskrift <id> gir en rettighet som må vurderes for seg først.", with the id of every such rule. It says "rettighet", so no form
    is allowed where another guard than a right stands on one of them (``only_rights``)."""
    ids = {d.split(":", 1)[-1] for d in guarded}
    if not ids:
        return []

    def allowed(name: str, sentence: str) -> bool:
        return only_rights and row["lane"] == "ask" and name == "what" and bool(_WEIGHED_FIRST.fullmatch(sentence)) and ids == set(_DOCUMENT_ID.findall(sentence))

    return [name for name in TEXTS for sentence in re.split(r"(?<=[.?!])\s+", _WAS_REPEALED.sub("", row[name]) if name == "fact" else row[name]) if _REPEALS.search(sentence) and not allowed(name, sentence)]


def rests_on(line: Mapping[str, Any], findings: list[dict[str, Any]], title: Mapping[str, str]) -> list[dict[str, Any]]:
    """The findings a proposal rests on. Empty when one it names is no longer there. A proposal to clear away never rests on a finding a guard has turned into a question."""
    rests = line["rests_on"]
    mine = [f for f in findings if f["sign"] == rests["sign"] and not (line["lane"] == "clear" and f["lane"] == "ask")]
    if "documents" in rests:
        by = {f["document_id"]: f for f in mine}
        # A pair of rules stands under one of them, so the others may be among those the finding names besides.
        found = {f["id"]: f for d in rests["documents"] for f in ([by[d]] if d in by else [f for f in mine if any(a["document_id"] == d for a in f["also"])])}
        named = {d for f in found.values() for d in (f["document_id"], *(a["document_id"] for a in f["also"]))}
        return list(found.values()) if set(rests["documents"]) <= named else []
    if "form_ids" in rests:
        found = [f for f in mine if f["facts"].get("form_id") in rests["form_ids"]]
        return found if len(found) == len(rests["form_ids"]) else []
    if "title_words" in rests:
        return [f for f in mine if any(w in title[f["document_id"]].lower() for w in rests["title_words"])]
    return mine


def figures(found: list[dict[str, Any]], ministry: Mapping[str, str | None]) -> dict[str, str]:
    """What a proposal can say with a number, counted from the findings it rests on."""
    out: dict[str, Any] = {"n": len(found), "laws": sum(f["document_id"].startswith("law:") for f in found), "oldest": str(min(f["made"] for f in found)), "newest": str(max(f["made"] for f in found)),
                           "carried": sum(bool(f["facts"].get("carried_on")) for f in found)}
    for name in ("documents", "copies", "words", "pairs", "hours", "submissions", "references", "ways", "years"):
        values = [f["facts"][name] for f in found if isinstance(f["facts"].get(name), (int, float))]
        if values:
            out[name] = max(values) if name in ("ways", "years") else sum(values)
    if len(said := {str(f["facts"]["repealed"]) for f in found if "repealed" in f["facts"]}) == 1:
        out["repealed"] = said.pop()
    top = Counter(m for f in found if (m := ministry[f["document_id"]])).most_common(1)
    if top:
        out["top"], out["top_n"] = top[0]
    return {k: v if isinstance(v, str) else simple.thousands(v) for k, v in out.items()}


def run(build: Build, options: Mapping[str, Any]) -> None:
    documents, sections = build.rows("document"), build.rows("section")
    has = lambda name: build.rows(name) if name in build.tables else []  # noqa: E731
    title, ministry = {d["id"]: d["title"] or "" for d in documents}, {d["id"]: (d["ministries"] or [None])[0] for d in documents}
    head = headers(build)
    findings = simple.find(simple.Sources(
        today=max(d["in_force_as_of"] for d in documents if d["in_force_as_of"]), documents=documents, sections=[s for s in sections if s["status"] == "in_force"], references=build.rows("reference"), headers=head,
        repeals=outdatedreferences._lines(Path(build.input(outdatedreferences.INPUT).path)), dead=has("outdated_reference"), forms=has("form"), form_links=has("form_link")))
    build.add(replace(FINDING, sources=(*FINDING.sources, *(("forms", "form_links") if "form" in build.tables else ()))), findings)
    build.check_none("simplification: every finding has a known sign, a reason and no guard against what it leads to, and is unreviewed", [(f["id"], x) for f in findings if (x := simple.faults(f))])
    build.check("simplification: the headers of the packs were read", len(head) >= .95 * len(documents), f"{len(head)} of {len(documents)}")
    fewest = options.get("fewest_simplifications", FEWEST)
    build.check("simplification: the signs still find what they found", len(findings) >= fewest, f"{len(findings)} findings; at least {fewest}")

    signs, drafts = (drafts_of(build, SIGN_KIND), drafts_of(build, PROPOSAL_KIND)) if INPUT in {i.name for i in build.inputs} else ([], [])
    wrong = [(line.get("id"), x) for line in signs if (x := sign_made_wrong(line))] + [(line.get("id"), x) for line in drafts if (x := proposal_made_wrong(line))]
    build.check_none("simplification: every line by a model is marked and made as it must be", wrong)
    build.check_none("simplification: no line is there twice", [i for i, n in Counter([*(x.get("id") for x in (*signs, *drafts)), *(x.get("sign") for x in signs)]).items() if n > 1])
    count = Counter(f["sign"] for f in findings)
    build.notes["simplification"] = {"is": "possible ones found by a program; nobody has reviewed them", "findings": dict(count), "method": simple.METHOD, "method_version": simple.METHOD_VERSION}
    if wrong or not (signs or drafts):
        return
    current = {s["id"]: s for s in sections if s["status"] == "in_force"}
    words = lambda i: (current[i]["text"] or "") if i in current else ""  # noqa: E731
    rows, left_out, loose = [], [], []
    for line in drafts:
        found = rests_on(line, findings, title)
        gone = [q["section_id"] for q in line["quotes"] if _spaces(q["words"]) not in _spaces(words(q["section_id"]))]
        if not found or gone or not set(line["documents"]) <= set(title):
            left_out.append({"id": line["id"], "reason": "words_not_there" if gone else "finding_gone" if not found else "document_gone"})
            continue
        known, quoted = figures(found, ministry), " ".join(q["words"] for q in line["quotes"])
        said = {}
        for name in TEXTS:
            bare = re.sub(r"\{(\w+)\}", "", line[name])
            loose += [(line["id"], name, n) for n in re.findall(r"\d+", _NOT_A_FIGURE.sub("", bare)) if n not in re.findall(r"\d+", quoted)]
            loose += [(line["id"], name, "{" + n + "}") for n in re.findall(r"\{(\w+)\}", line[name]) if n not in known]
            loose += [(line["id"], name, i) for i in _DOCUMENT_ID.findall(bare) if i not in {f["document_id"].split(":", 1)[-1] for f in found}]   # an act that is named is one it rests on
            said[name] = re.sub(r"\{(\w+)\}", lambda m: known.get(m[1], m[0]), line[name])
        rows.append({k: v for k, v in line.items() if k not in ("kind", "rests_on")} | said | {"sign": line["rests_on"]["sign"], "findings": [f["id"] for f in found], "mark": mark(line),
                     "quotes": [{**q, "document_id": current[q["section_id"]]["document_id"], "number": current[q["section_id"]]["number"]} for q in line["quotes"]]})
    lane = {f["id"]: f["lane"] for f in findings}
    build.check_none("simplification: no proposal to clear away rests on a finding a guard has made a question", [(r["id"], i) for r in rows if r["lane"] == "clear" for i in r["findings"] if lane[i] == "ask"])
    document = {f["id"]: f["document_id"] for f in findings}
    guards = {f["id"]: simple.NEVER_CLEARED & set(f["guards"]) | ({"foundation"} if f["document_id"] in simple.FOUNDATIONS else set()) for f in findings}
    build.check_none("simplification: what asks for a repeal is a question where a rule gives a right, is part of the constitution or is leaned on",
                     [(r["id"], name) for r in rows for name in asks_for_repeal(r, {document[i] for i in r["findings"] if guards[i]}, all(guards[i] <= {"right"} for i in r["findings"]))]
                     # The page never shows ``what`` of a sign of lane "clear" on a finding a guard has made a question. What speaks for and against is shown on every finding.
                     + [(s["id"], name) for s in signs for name in ("what", "pro", "con") if _REPEALS.search(s[name]) and not (name == "what" and simple.LANE_OF[s["sign"]] == "clear")])
    build.check_none("simplification: a figure in a proposal is counted by the build or stands in a section it quotes", loose)
    build.add(replace(SIGN, sources=sources_of(build, SIGN, SIGN_KIND)), [{k: v for k, v in s.items() if k != "kind"} | {"lane": simple.LANE_OF[s["sign"]], "findings": count[s["sign"]], "sample": {**simple.SAMPLE[s["sign"]], "remade": s["sign"] in simple.REMADE}, "mark": mark(s)} for s in signs])
    build.add(replace(PROPOSAL, sources=sources_of(build, PROPOSAL, PROPOSAL_KIND)), rows)
    build.check_none(MARKING, [r["id"] for t in (SIGN, PROPOSAL) for r in build.rows(t.name) if not (r["review_status"] == REVIEW_STATUS and r["mark"] == mark(r))])
    build.notes["simplification"] |= {"proposals": len(rows), "left_out": left_out, "reviewed": 0}
