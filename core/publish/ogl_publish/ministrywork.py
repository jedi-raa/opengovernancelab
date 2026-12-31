"""Work in a ministry and its agencies that automation and AI might ease: what it takes today, and the time that could be freed if an assumption holds.

A language model picked the work, wrote what could change and what speaks against it, and set an assumption (drafts of kind ``ministry_work``). What the work takes
today is a figure of a source (``issuefacts``). The time that could be freed is worked out here for the three shares the model assumed: low, middle and high, from
trials of ordinary AI tools. What SSB has calculated for such work is another thing, a possibility and no high estimate, and stands by itself without a sum of money.
Nothing of this is measured, so the build makes every figure from the size and the share and shows both.
Freed time is no saving in a budget, and the rows are never added up, since the same work can stand in two of them. Where nobody has counted the work there is no such
figure, and the page says so.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from .issuefacts import Facts, told
from .kommunebrief import loose_digits, marking_faults
from .modeltext import mark

KIND = TABLE = "ministry_work"   # a line of the drafts holds all of a ministry's
LISTS = ("facts", "assumed", "frees", "generated_by")   # the columns that hold JSON
STEPS = ("low", "mid", "high")
MOST = 30   # per cent: the model may assume no more than this
WORDS = ("agency", "title", "what", "gives", "human", "against")
SIZE, SHARE, COST = "årsverk", "prosent", "kroner per årsverk"


def about(value: float) -> str:
    """A worked-out figure in words, to the nearest ten from a hundred and with a decimal below ten: it rests on an assumption, and more digits would say it is exact."""
    return told(value) if value < 10 else told(round(value, -1) if value >= 100 else round(value), 0)


def _freed(size: float, share: float) -> dict[str, Any]:
    fte = size * share / 100
    return {"share": share, "fte": fte, "figure": f"{about(fte)} årsverk"}


def _paid(freed: dict[str, Any], cost: float) -> dict[str, Any]:
    return {**freed, "worth": freed["fte"] * cost, "worth_figure": f"{about(freed['fte'] * cost / 10**6)} millioner kroner"}


def frees(work: Mapping[str, Any], assumed: Mapping[str, Any], held: Facts) -> list[dict[str, Any]]:
    """For each part of the work that somebody has counted: what the three assumed shares of it come to, in full-time equivalents and in what they are paid, and what SSB's share comes to, with whose share it is."""
    cost = held.value(assumed["cost"])[0]
    return [{"what": held.rows[part["size"]]["what"], "today": f"{told(held.value(part['size'])[0])} årsverk", "assumed": {step: _paid(_freed(held.value(part["size"])[0], assumed["shares"][step]), cost) for step in STEPS},
             "calculated": {**_freed(held.value(part["size"])[0], held.value(part["share"])[0]), "whose": held.rows[part["share"]]["what"]}} for part in work["parts"]]


def assumption_faults(assumed: Mapping[str, Any], held: Facts) -> list[str]:
    """Why a ministry's assumption cannot be used (none when it can)."""
    out = held.faults(assumed["facts"]) + ([] if 0 < assumed["shares"]["low"] < assumed["shares"]["mid"] < assumed["shares"]["high"] <= MOST else ["assumed_share_out_of_range"]) + ([] if assumed.get("basis") and not loose_digits(assumed["basis"]) else ["assumption_without_a_reason_in_words"])
    if assumed["cost"] not in assumed["facts"]:
        out.append("cost_not_shown_with_its_source")
    elif not out and held.value(assumed["cost"])[1] != COST:
        out.append("cost_is_not_per_year_of_work")
    return out


def faults_of(work: Mapping[str, Any], assumed: Mapping[str, Any], held: Facts) -> list[str]:
    """Why a piece of work cannot be shown (none when it can)."""
    out = [f"digits_in_text: {t[:60]}" for t in (*(work.get(k) for k in WORDS), work.get("lacks")) if t and loose_digits(t)]
    out += [f"lacks_{k}" for k in WORDS if not work.get(k)] + ([] if work["facts"] else ["no_source"]) + held.faults(work["facts"])
    for part in work["parts"]:
        if part["size"] not in work["facts"] or part["share"] not in assumed["facts"]:
            out.append(f"not_shown_with_its_source: {part['size']}")
        elif not out and (held.value(part["size"])[1] != SIZE or held.value(part["share"])[1] != SHARE):
            out.append(f"not_work_and_a_share: {part['size']}")
    if not work["parts"] and not work.get("lacks"):
        out.append("says_not_why_there_is_no_figure")
    return out


def rows_of(drafts: Iterable[Mapping[str, Any]], held: Facts) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Every piece of work that can be shown, in the order it was written, and those that cannot, each with the reasons."""
    out: list[dict[str, Any]] = []
    refused: list[dict[str, Any]] = []
    for draft in drafts:
        if faults := marking_faults(draft) or assumption_faults(draft["assumed"], held):
            refused.append({"ministry": draft["ministry"], "work": None, "reasons": faults})
            continue
        assumed, shown = draft["assumed"], []
        for work in draft["work"]:
            if faults := faults_of(work, assumed, held):
                refused.append({"ministry": draft["ministry"], "work": work["id"], "reasons": faults})
                continue
            shown.append({
                "ministry": draft["ministry"], "work": work["id"], **{k: work[k] for k in WORDS}, "lacks": work.get("lacks"), "facts": [held.shown(i) for i in work["facts"]],
                "assumed": {"shares": assumed["shares"], "basis": assumed["basis"], "facts": [held.shown(i) for i in assumed["facts"]]}, "frees": frees(work, assumed, held),
                "written_on": draft["written_on"], "edited_on": draft.get("edited_on"), "generated_by": draft["generated_by"], "review_status": draft["review_status"],
                "mark": mark("proposal", draft["generated_by"], draft["written_on"], draft.get("edited_on"))})
        out += [{**row, "position": at} for at, row in enumerate(shown, 1)]
    return out, refused
