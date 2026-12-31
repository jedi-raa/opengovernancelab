"""The bills Stortinget has not finished, and the law decisions no act has been announced for: what stands between a consultation and an adopted change.

Nothing new is read. ``steps/lawcases.py`` has every law case of the sessions read from Stortinget; this step names those that are still on their way
and reads their titles with the reader of ``steps/hearings.py``, so that a bill, a hearing and a consultation are marked by the same words.

**Two states.** ``in_storting``: a law case of the newest session read that Stortinget does not mark as finished. ``not_announced``: Stortinget has
finished the case and names a law decision, and no act in the packs of Norsk Lovtidend names that decision. It is not said that such an act is
missing: it may be announced after the day of the packs.

**What this leaves out.** A bill that Stortinget finished without a law decision is not on its way. A case that is only in an older session's list
is not either: Stortinget carries a case that goes on into the new session's list. A proposal to amend the constitution, and a member's proposal that
asks the government to come back with a bill, are not law cases at Stortinget. Which step a case is at depends on the reader's day, since Stortinget
also gives the days it has planned, so the page reads that from the events.

The reading of the title is this project's own and ``unreviewed`` on every row.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from typing import Any

from ..build import Build
from ..tables import Column, Table
from .hearings import READING, Reader, kommune_duty_sections, ssb_functions

STATES = ("in_storting", "not_announced")
PENDING_BILL = Table(
    name="pending_bill", sources=("storting_law_cases", "law_origin"),
    description="A law case Stortinget has not finished, or has finished with a law decision that no act in Norsk Lovtidend names yet.",
    key=("case_id",), indexes=(("state", "case_id"),),
    columns=(Column("case_id", nullable=False, description="the id of the case in storting_case"),
             Column("state", nullable=False, description=", ".join(STATES)), *READING))
TABLES = (PENDING_BILL,)


def run(build: Build, options: Mapping[str, Any]) -> None:
    cases = list(build.rows("storting_case"))
    acts: dict[str, list[str | None]] = defaultdict(list)
    for row in build.rows("storting_case_decision"):
        acts[row["case_id"]].append(row["act_id"])
    reader = Reader(build.rows("document"), build.rows("service_type") if "service_type" in build.tables else (), kommune_duty_sections(build), ssb_functions(build))
    newest = max(c["session"] for c in cases)

    def state(case: Mapping[str, Any]) -> str | None:
        if case["case_type"] != "lovsak":
            return None
        if case["finished"] is False:
            return "in_storting" if case["session"] == newest else None
        # Without the origins of acts no decision has an act, and that says nothing of the announcement.
        return "not_announced" if case["finished"] and "act_origin" in build.tables and None in acts[case["id"]] else None

    rows = [{"case_id": c["id"], "state": found, **reader.read(c["title"])} for c in cases if (found := state(c))]
    build.add(PENDING_BILL, rows)
    laws = {d["id"] for d in build.rows("document")}
    build.check_none("pending bills: every reading is unreviewed and names only laws of this build",
                     [r["case_id"] for r in rows if r["review_status"] != "unreviewed" or any(law["document_id"] not in laws for law in r["laws"])])
    build.notes["pending_bills"] = {
        **{name: sum(r["state"] == name for r in rows) for name in STATES}, "session": newest, "with_a_sign": sum(r["may_concern_kommuner"] for r in rows), "reviewed": 0,
        "left_out_unfinished_in_an_older_session": sum(c["case_type"] == "lovsak" and c["finished"] is False and c["session"] != newest for c in cases),
        "left_out_state_not_given": sum(c["case_type"] == "lovsak" and c["finished"] is None for c in cases),
    }
