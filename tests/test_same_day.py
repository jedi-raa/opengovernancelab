"""Stortinget's answers used again within the same UTC day, and never older ones (issue #432)."""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import same_day  # noqa: E402

from ogl_publish.steps import hearings, lawcases  # noqa: E402

SESSIONS = ["2025-2026", "2026-2027"]
TODAY = "2026-12-22"


def answers(folder: Path, day: str = TODAY, ok: bool = True, time: str = "03:00:00", what: str = same_day.LAW_CASES) -> Path:
    """What the connector writes for each session: the records and a manifest with their checksum."""
    folder.mkdir(parents=True, exist_ok=True)
    for session in SESSIONS:
        records, manifest = same_day.names(session, what)
        body = json.dumps({"id": f"storting:case:{session}", "title": "Endringer i prøveloven – æøå", "provenance": {"retrieved_at": f"{day}T{time}Z"}}, ensure_ascii=False) + "\n"
        (folder / records).write_text(body, "utf-8")
        (folder / manifest).write_text(json.dumps({"session": session, "ok": ok, "retrieved_at": f"{day}T{time}Z",
                                                   "outputs": {records: {"sha256": hashlib.sha256(body.encode()).hexdigest()}}}), "utf-8")
    return folder


def do(command: str, tmp_path: Path, out: Path, today: str = TODAY, sessions: list[str] | None = None) -> int:
    return same_day.main([command, "--store", str(tmp_path / "store"), "--out", str(out), *(sessions or SESSIONS)], today=today)


def files(folder: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in folder.iterdir()} if folder.exists() else {}


def test_answers_of_the_same_day_are_taken_byte_for_byte(tmp_path):
    asked = answers(tmp_path / "asked")
    assert do("keep", tmp_path, asked) == 0 and do("take", tmp_path, tmp_path / "out") == 0
    assert files(tmp_path / "out") == files(asked)


@pytest.mark.parametrize("today", ["2026-12-23", "2026-12-21", "2027-12-22"])
def test_an_answer_of_another_day_is_never_taken(tmp_path, capsys, today):
    """Also when it was asked for a minute before midnight: the day in UTC is what counts."""
    do("keep", tmp_path, answers(tmp_path / "asked", time="23:59:00"))
    assert do("take", tmp_path, tmp_path / "out", today=today) == 1
    assert files(tmp_path / "out") == {} and f"read on {TODAY}, and today is {today}" in capsys.readouterr().out


def test_answers_asked_for_before_midnight_are_not_kept_after_it(tmp_path):
    assert do("keep", tmp_path, answers(tmp_path / "asked", time="23:58:00"), today="2026-12-23") == 0
    assert files(tmp_path / "store") == {}


def test_a_file_changed_to_say_today_is_not_believed(tmp_path):
    """The day is read from the connector's own manifest, and the records must have the checksum it wrote."""
    do("keep", tmp_path, answers(tmp_path / "asked"))
    kept = tmp_path / "store" / same_day.NAME
    whole = json.loads(gzip.decompress(kept.read_bytes()))
    records = same_day.names(SESSIONS[0])[0]
    whole["files"][records] = whole["files"][records].replace("prøveloven", "en annen lov")
    kept.write_bytes(gzip.compress(json.dumps(whole).encode()))
    assert do("take", tmp_path, tmp_path / "out") == 1 and files(tmp_path / "out") == {}


def test_any_doubt_means_that_stortinget_is_asked(tmp_path, monkeypatch):
    assert do("take", tmp_path, tmp_path / "out") == 1                               # nothing kept
    do("keep", tmp_path, answers(tmp_path / "failed", ok=False))
    assert do("take", tmp_path, tmp_path / "out") == 1                               # a run that failed its checks
    do("keep", tmp_path, answers(tmp_path / "asked"))
    assert do("take", tmp_path, tmp_path / "out", sessions=SESSIONS[:1]) == 1        # other sessions
    with monkeypatch.context() as patch:
        patch.setattr(same_day, "code_sha256", lambda: "another connector")
        assert do("take", tmp_path, tmp_path / "out") == 1
    (tmp_path / "store" / same_day.NAME).write_bytes(b"cut short")
    assert do("take", tmp_path, tmp_path / "out") == 1
    assert files(tmp_path / "out") == {}


KEPT_ALONE = [w for w in same_day.ASKED if w not in (same_day.LAW_CASES, same_day.HEARING_LISTS)]


@pytest.mark.parametrize("what", KEPT_ALONE)
def test_the_files_behind_the_ministries_pages_are_kept_for_the_day_each_by_itself(tmp_path, what):
    """Issue #634: a deploy by day asks DFØ, Stortinget and SSB for none of them again, and yesterday's are never taken."""
    session = ["2026-2027"] if "{session}" in same_day.ASKED[what].records else []
    records, manifest = same_day.names(*(session or [""]), what)
    asked = tmp_path / "asked"
    asked.mkdir()
    (asked / records).write_text('{"id": "prøve"}\n', "utf-8")
    said = {"ok": True, "retrieved_at": f"{TODAY}T03:00:00Z", "outputs": {records: {"sha256": hashlib.sha256((asked / records).read_bytes()).hexdigest()}}, **({"session": session[0]} if session else {})}
    (asked / manifest).write_text(json.dumps(said), "utf-8")

    def run(command: str, out: Path, today: str = TODAY) -> int:
        return same_day.main([command, "--what", what, "--store", str(tmp_path / "store"), "--out", str(out), *session], today=today)
    assert run("take", tmp_path / "none") == 1 and run("keep", asked) == 0
    assert run("take", tmp_path / "out") == 0 and files(tmp_path / "out") == files(asked)
    assert run("take", tmp_path / "later", "2026-12-23") == 1 and files(tmp_path / "later") == {}
    assert [p.name for p in (tmp_path / "store").iterdir()] == [same_day.ASKED[what].kept_as]


def test_the_names_are_those_the_connectors_write():
    """A name spelled another way here would only mean that the source is asked at every deploy, and nobody would see it."""
    from dfo_statsregnskap import __main__ as dfo
    from ssb_pxweb import __main__ as ssb
    from stortinget import __main__ as storting

    for what, module in (("state-budget", dfo), ("state-services", ssb), ("storting-audits", storting), ("storting-budget", storting)):
        source = Path(str(module.__file__)).read_text("utf-8")
        assert all(name in source for name in same_day.ASKED[what][3:]), what

    for what in (w for w in same_day.ASKED if w.startswith("ssb-")):  # issue #951
        assert ssb.KEPT[what.removeprefix("ssb-")] == same_day.ASKED[what][3:], what


# --- older answers, for a preview or a build on someone's own machine only (issue #832) -------------------------------------

LOCAL, PREVIEW = {}, {"NETLIFY": "true", "CONTEXT": "deploy-preview"}
STRICT = [{"NETLIFY": "true", "CONTEXT": "production"}, {"NETLIFY": "true"}, {"NETLIFY": "true", "CONTEXT": "branch-deploy"}, {**PREVIEW, "INCOMING_HOOK_TITLE": "nightly"},
          {"INCOMING_HOOK_URL": "https://x"}, {"CI": "true"}, {"GITHUB_ACTIONS": "true"}, {"CONTEXT": "production"}]


@pytest.mark.parametrize("where", [LOCAL, PREVIEW])
def test_older_answers_are_taken_whole_with_their_own_day(tmp_path, where, monkeypatch):
    asked = answers(tmp_path / "asked")
    do("keep", tmp_path, asked)
    monkeypatch.setattr(same_day, "code_sha256", lambda what=same_day.LAW_CASES: "a connector changed since")   # what stopped the preview of #830
    assert same_day.older(tmp_path / "store", tmp_path / "out", SESSIONS, "2026-12-26", environment=where) == TODAY
    assert files(tmp_path / "out") == files(asked)
    assert {lawcases.read_on(p) for p in (tmp_path / "out").glob("*.jsonl")} == {TODAY}   # the day the portal shows is the older one


@pytest.mark.parametrize("where", STRICT)
def test_production_the_nightly_build_and_a_workflow_never_get_older_answers(tmp_path, where):
    do("keep", tmp_path, answers(tmp_path / "asked"))
    for today in (TODAY, "2026-12-26"):
        with pytest.raises(same_day.NotToday, match="never used in production"):
            same_day.older(tmp_path / "store", tmp_path / "out", SESSIONS, today, environment=where)
    assert files(tmp_path / "out") == {}


@pytest.mark.parametrize("sessions, today", [(["2024-2025", "2025-2026"], "2026-12-26"), (SESSIONS, "2026-12-21")])
def test_older_answers_for_other_sessions_or_from_a_day_to_come_are_not_taken(tmp_path, sessions, today):
    do("keep", tmp_path, answers(tmp_path / "asked"))
    with pytest.raises(same_day.NotToday):
        same_day.older(tmp_path / "store", tmp_path / "out", sessions, today, environment=LOCAL)


# --- the build script -----------------------------------------------------------------------------------------------------

FAKE = """#!/usr/bin/env bash
if [ "$1" = "-c" ]; then echo "2025-2026 2026-2027"; exit 0; fi
if [ "$1" = "scripts/same_day.py" ]; then echo "$2" >> "$CALLS"; [ "$2" = "keep" ] || exit "$HAS"; exit 0; fi
echo "asked $4" >> "$CALLS"
if [ "$3" = "law-cases" ]; then : > "$6/stortinget_law_cases_$4.jsonl"; fi
"""


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
@pytest.mark.parametrize("store, hook, has, calls", [
    ("/store", {}, "0", ["take"]),
    ("/store", {}, "1", ["take", "asked", "keep"]),
    ("/store", {"INCOMING_HOOK_TITLE": "nightly"}, "0", ["asked", "keep"]),
    ("", {}, "0", ["asked"]),
])
def test_a_source_of_the_ministries_pages_is_asked_once_a_day(tmp_path, store, hook, has, calls):
    script = (ROOT / "scripts" / "netlify_build.sh").read_text("utf-8")
    start = script.index("once_a_day() {")
    python = tmp_path / "python"
    python.write_text(FAKE.replace('"asked $4"', '"asked"'), "utf-8")
    python.chmod(0o755)
    clean = {k: v for k, v in os.environ.items() if not k.startswith("INCOMING_HOOK")}
    function = script[start:script.index("\n}\n", start) + 3]
    subprocess.run(["bash", "-euo", "pipefail", "-c", f'{function}\nonce_a_day state-budget records.jsonl "$PLACE" "" "$PYTHON" -m dfo'], check=True, cwd=ROOT,
                   env={**clean, **hook, "PYTHON": str(python), "STORE": store, "PLACE": str(tmp_path), "HAS": has, "CALLS": str(tmp_path / "calls")})
    assert (tmp_path / "calls").read_text().splitlines() == calls


SSB = ("ssb_population_by_age", "ssb_service_users", "ssb_kommune_accounts", "ssb_kostra_function_totals", "ssb_duty_indicators", "ssb_state_services")


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
@pytest.mark.parametrize("store, hook, has, each", [
    ("/store", {}, "0", ["take"]),
    ("/store", {}, "1", ["take", "asked", "keep"]),
    ("/store", {"INCOMING_HOOK_TITLE": "nightly"}, "0", ["asked", "keep"]),
    ("", {}, "0", ["asked"]),
])
def test_ssb_is_asked_for_each_of_its_six_files_once_a_day(tmp_path, store, hook, has, each):
    """Issue #951: SSB took almost five minutes in every run by day."""
    script = (ROOT / "scripts" / "netlify_build.sh").read_text("utf-8")
    starts = (script.index(name) for name in ("from_source() {", "once_a_day() {", "ssb_once() {", "ask_ssb() {"))
    functions = "".join(script[start:script.index("\n}\n", start) + 3] for start in starts)
    python = tmp_path / "python"
    python.write_text(FAKE.replace('"asked $4"', '"asked"'), "utf-8")
    python.chmod(0o755)
    clean = {k: v for k, v in os.environ.items() if not k.startswith("INCOMING_HOOK")}
    environment = {**clean, **hook, "PYTHON": str(python), "STORE": store, "SSBDIR": str(tmp_path), "HAS": has, "CALLS": str(tmp_path / "calls"), "WORK": str(tmp_path)}
    run = ["bash", "-euo", "pipefail", "-c", f"{functions}\nask_ssb"]
    subprocess.run(run, check=True, cwd=ROOT, env=environment)
    assert (tmp_path / "calls").read_text().splitlines() == each * 6
    for name in SSB:
        (tmp_path / f"{name}.jsonl").write_text("{}\n", "utf-8")
    (tmp_path / "calls").unlink()
    subprocess.run(run, check=True, cwd=ROOT, env=environment)  # files that are there already are not asked for
    assert not (tmp_path / "calls").exists()


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
@pytest.mark.parametrize("store, hook, has, calls", [
    ("/store", {}, "0", ["take"]),                                                                     # by day, and there are answers of today
    ("/store", {}, "1", ["take", "asked 2025-2026", "asked 2026-2027", "keep"]),                        # by day, and there are none
    ("/store", {"INCOMING_HOOK_TITLE": "nightly"}, "0", ["asked 2025-2026", "asked 2026-2027", "keep"]),  # the nightly build asks for all
    ("/store", {"INCOMING_HOOK_URL": "https://x"}, "0", ["asked 2025-2026", "asked 2026-2027", "keep"]),
    ("", {}, "0", ["asked 2025-2026", "asked 2026-2027"]),                                              # no store
])
def test_when_the_script_asks_stortinget(tmp_path, store, hook, has, calls):
    script = (ROOT / "scripts" / "netlify_build.sh").read_text("utf-8")
    starts = (script.index(name) for name in ("from_source() {", "ask_stortinget() {"))
    function = "".join(script[start:script.index("\n}\n", start) + 3] for start in starts)
    python = tmp_path / "python"
    python.write_text(FAKE, "utf-8")
    python.chmod(0o755)
    clean = {k: v for k, v in os.environ.items() if not k.startswith("INCOMING_HOOK")}
    subprocess.run(["bash", "-euo", "pipefail", "-c", f"{function}\nask_stortinget"], check=True, cwd=ROOT,
                   env={**clean, **hook, "PYTHON": str(python), "STORE": store, "CASES": str(tmp_path), "HAS": has, "CALLS": str(tmp_path / "calls")})
    assert (tmp_path / "calls").read_text().splitlines() == calls


BROKEN = """#!/usr/bin/env bash
if [ "$1" = "-c" ]; then echo "2025-2026 2026-2027"; exit 0; fi
if [ "$1" = "scripts/same_day.py" ]; then exec "$REAL" "$@"; fi
echo "asked $4" >> "$CALLS"
[ "$4" != "2026-2027" ]
"""


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
@pytest.mark.parametrize("where, kept, goes_on", [(LOCAL, True, True), (PREVIEW, True, True), (LOCAL, False, False), *((where, True, False) for where in STRICT)])
def test_when_stortinget_cannot_be_read_only_a_preview_or_a_local_build_goes_on(tmp_path, where, kept, goes_on):
    """The script's own function, with the real store and a connector that cannot read the second session."""
    script = (ROOT / "scripts" / "netlify_build.sh").read_text("utf-8")
    starts = (script.index(name) for name in ("from_source() {", "ask_stortinget() {"))
    function = "".join(script[start:script.index("\n}\n", start) + 3] for start in starts)
    python = tmp_path / "python"
    python.write_text(BROKEN, "utf-8")
    python.chmod(0o755)
    asked = answers(tmp_path / "asked", day="2026-12-20")
    if kept:
        assert same_day.main(["keep", "--store", str(tmp_path / "store" / "today"), "--out", str(asked), *SESSIONS], today="2026-12-20") == 0
    clean = {k: v for k, v in os.environ.items() if not k.startswith("INCOMING_HOOK") and k not in ("CI", "GITHUB_ACTIONS", "NETLIFY", "CONTEXT")}
    done = subprocess.run(["bash", "-euo", "pipefail", "-c", f"{function}\nask_stortinget"], cwd=ROOT, capture_output=True, text=True,
                          env={**clean, **where, "REAL": sys.executable, "PYTHON": str(python), "STORE": str(tmp_path / "store"), "CASES": str(tmp_path / "cases"), "WORK": str(tmp_path), "CALLS": str(tmp_path / "calls")})
    assert (done.returncode == 0) is goes_on, done.stdout + done.stderr
    assert ("THIS BUILD USES THE ANSWERS OF 2026-12-20" in done.stdout) is goes_on
    assert (tmp_path / "failed-source").exists() is not goes_on   # what makes the whole build stop, with Stortinget named
    assert files(tmp_path / "cases") == (files(asked) if goes_on else {})


# --- the lists of hearings (issue #881) ------------------------------------------------------------------------------------

LISTS = same_day.HEARING_LISTS


def test_the_lists_are_kept_only_for_when_stortinget_cannot_be_read(tmp_path, capsys):
    """A hearing or a deadline can come any hour, so not even the lists of earlier today are taken in place of asking."""
    asked, store = answers(tmp_path / "asked", what=LISTS), tmp_path / "store"
    common = ["--what", LISTS, "--store", str(store), "--out"]
    assert same_day.main(["keep", *common, str(asked), *SESSIONS], today=TODAY) == 0 and [p.name for p in store.iterdir()] == [same_day.ASKED[LISTS].kept_as]
    assert same_day.main(["take", *common, str(tmp_path / "out"), *SESSIONS], today=TODAY) == 1 and files(tmp_path / "out") == {}
    assert "asked for in every build" in capsys.readouterr().out
    assert same_day.older(store, tmp_path / "out", SESSIONS, "2026-12-26", LISTS, environment=LOCAL) == TODAY
    assert files(tmp_path / "out") == files(asked) and {hearings.read_on(p) for p in (tmp_path / "out").glob("*.jsonl")} == {TODAY}
    for where in STRICT:
        with pytest.raises(same_day.NotToday, match="never used in production"):
            same_day.older(store, tmp_path / "strict", SESSIONS, "2026-12-26", LISTS, environment=where)


def test_the_connector_writes_the_lists_under_the_names_and_with_the_checksum_the_store_asks_for(tmp_path):
    from stortinget.__main__ import run_hearing_list
    from test_stortinget_hearings import SESSION, Source

    run_hearing_list(tmp_path / "asked", SESSION, get=Source(), retrieved_at="2026-12-22T03:00:00Z")
    same_day.keep(tmp_path / "store", tmp_path / "asked", [SESSION], TODAY, LISTS)
    assert same_day.older(tmp_path / "store", tmp_path / "out", [SESSION], "2026-12-26", LISTS, environment=LOCAL) == TODAY
    assert files(tmp_path / "out") == files(tmp_path / "asked")


# Stands in for Python: the real store, and a Stortinget that answers a list unless DOWN names its command and session, or is "all".
STORTINGET = """#!/usr/bin/env bash
if [ "$1" = "-c" ]; then echo "2025-2026 2026-2027"; exit 0; fi
if [ "$1" = "scripts/same_day.py" ]; then exec "$REAL" "$@"; fi
echo "$3 $4" >> "$CALLS"
if [ "$DOWN" = "all" ]; then exit 2; fi
while [ $# -gt 0 ]; do if [ "$1" = "--out" ]; then out="$2"; fi; if [ "$1" = "hearings" ] || [ "$1" = "law-cases" ]; then what="$1"; session="$2"; fi; shift; done
if [ -n "${what:-}" ]; then
  mkdir -p "$out"
  cp "$ANSWERS/$what/"*"_$session".* "$out/"
  if [ "$DOWN" = "$what $session" ]; then exit 1; fi  # as when the connector's own checks fail: the file is written
  if [ "$DOWN" = "killed at $what $session" ]; then kill -9 "$PPID"; fi  # the run is ended: the script gets no chance to tidy up
fi
"""


def ask_all(tmp_path: Path, down: str, where: dict[str, str]) -> subprocess.CompletedProcess:
    """The script's own ``ask_stortinget_all``, with everything it calls in the script."""
    script = (ROOT / "scripts" / "netlify_build.sh").read_text("utf-8")
    starts = (script.index(f"\n{name}() {{") for name in ("from_source", "once_a_day", "ask_stortinget", "ask_hearing_lists", "ask_stortinget_all"))
    functions = "".join(script[start:script.index("\n}\n", start) + 3] for start in starts)
    python = tmp_path / "python"
    python.write_text(STORTINGET, "utf-8")
    python.chmod(0o755)
    clean = {k: v for k, v in os.environ.items() if not k.startswith("INCOMING_HOOK") and k not in ("CI", "GITHUB_ACTIONS", "NETLIFY", "CONTEXT")}
    return subprocess.run(["bash", "-euo", "pipefail", "-c", f"{functions}\nask_stortinget_all"], cwd=ROOT, capture_output=True, text=True,
                          env={**clean, **where, "REAL": sys.executable, "PYTHON": str(python), "DOWN": down, "ANSWERS": str(tmp_path / "answers"), "STORE": str(tmp_path / "store"), "WORK": str(tmp_path),
                               "CASES": str(tmp_path / "cases"), "HEARDIR": str(tmp_path / "lists"), "MINDIR": str(tmp_path / "ministry"), "CALLS": str(tmp_path / "calls")})


def keep_both(tmp_path: Path, lists: str, cases: str) -> None:
    for what, day in ((LISTS, lists), (same_day.LAW_CASES, cases)):
        assert same_day.main(["keep", "--what", what, "--store", str(tmp_path / "store" / "today"), "--out", str(answers(tmp_path / what, day=day, what=what)), *SESSIONS], today=day) == 0


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
@pytest.mark.parametrize("where, goes_on", [(LOCAL, True), (PREVIEW, True), *((where, False) for where in STRICT)])
def test_with_stortinget_down_altogether_only_a_preview_or_a_local_build_goes_on_and_says_both_days(tmp_path, where, goes_on):
    keep_both(tmp_path, lists="2026-12-21", cases="2026-12-20")
    done = ask_all(tmp_path, "all", where)
    assert (done.returncode == 0) is goes_on, done.stdout + done.stderr
    said = [line for line in done.stdout.splitlines() if "THIS BUILD USES" in line]
    assert [(line.split()[1], line.split("ANSWERS OF ")[1][:10]) for line in said] == ([("hearing-lists:", "2026-12-21"), ("stortinget:", "2026-12-20")] if goes_on else [])
    assert files(tmp_path / "lists") == (files(tmp_path / LISTS) if goes_on else {}) and files(tmp_path / "cases") == (files(tmp_path / same_day.LAW_CASES) if goes_on else {})
    assert (tmp_path / "failed-source").exists() is not goes_on


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_the_lists_are_asked_for_in_every_build_and_kept_after_a_good_read(tmp_path):
    from datetime import datetime, timezone

    today = datetime.now(timezone.utc).date().isoformat()
    for name, what in (("hearings", LISTS), ("law-cases", same_day.LAW_CASES)):
        answers(tmp_path / "answers" / name, day=today, what=what)
    for _ in range(2):   # the second build takes the cases of today, and still asks for the lists
        shutil.rmtree(tmp_path / "lists", ignore_errors=True)
        shutil.rmtree(tmp_path / "cases", ignore_errors=True)
        done = ask_all(tmp_path, "none", LOCAL)
        assert done.returncode == 0 and files(tmp_path / "lists") == files(tmp_path / "answers" / "hearings"), done.stdout + done.stderr
    calls = (tmp_path / "calls").read_text("utf-8").splitlines()
    assert [sum(call.startswith(name) for call in calls) for name in ("hearings", "law-cases")] == [4, 2]
    assert (tmp_path / "store" / "today" / same_day.ASKED[LISTS].kept_as).exists() and "THIS BUILD USES" not in done.stdout


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_the_list_of_one_session_is_never_left_as_if_it_were_both(tmp_path):
    """The script takes lists that are in the folder already. One session read and the other not would then be a build with hearings missing."""
    answers(tmp_path / "answers" / "hearings", what=LISTS)
    done = ask_all(tmp_path, f"hearings {SESSIONS[1]}", LOCAL)   # nothing is kept
    assert done.returncode != 0 and files(tmp_path / "lists") == {} and (tmp_path / "failed-source").read_text("utf-8").strip() == "Stortinget"


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
@pytest.mark.parametrize("down", [f"law-cases {SESSIONS[1]}", f"killed at law-cases {SESSIONS[1]}"])
def test_the_law_cases_of_one_session_are_never_left_as_if_they_were_both(tmp_path, down):
    """Issue #935: the next build in the same work folder took the first session's file for the whole set."""
    for name, what in (("hearings", LISTS), ("law-cases", same_day.LAW_CASES)):
        answers(tmp_path / "answers" / name, what=what)
    done = ask_all(tmp_path, down, LOCAL)   # nothing is kept
    assert done.returncode != 0, done.stdout + done.stderr
    assert list((tmp_path / "cases").glob("stortinget_*")) == []   # what the script and the build look for
    done = ask_all(tmp_path, "none", LOCAL)
    assert done.returncode == 0, done.stdout + done.stderr
    assert files(tmp_path / "cases") == files(tmp_path / "answers" / "law-cases")
    assert [p.name for p in (tmp_path / "cases").iterdir() if p.is_dir()] == []


# --- what the portal says --------------------------------------------------------------------------------------------------


def test_the_build_says_the_day_stortinget_was_read_and_not_the_time(tmp_path):
    path = tmp_path / "cases.jsonl"
    path.write_text("".join(json.dumps({"provenance": {"retrieved_at": at}}) + "\n" for at in ("2026-12-22T04:00:00Z", "2026-12-22T03:00:00Z")), "utf-8")
    assert lawcases.read_on(path) == "2026-12-22"
    source = (ROOT / "core" / "publish" / "ogl_publish" / "__main__.py").read_text("utf-8")
    assert "retrieved_at=lawcases.read_on(args.law_cases)" in source and "retrieved_at=hearings.read_on(args.storting_hearings)" in source
    assert hearings.read_on(path) == "2026-12-22"


@pytest.mark.skipif(shutil.which("node") is None and not os.environ.get("CI"), reason="node is needed to run the page's code")
def test_both_pages_say_when_stortinget_was_read_and_never_that_it_is_current(tmp_path):
    src = ROOT / "site" / "portal" / "src"

    def said(body: dict) -> dict | None:
        (tmp_path / "argument.json").write_text(json.dumps(body), "utf-8")
        done = subprocess.run([shutil.which("node"), str(ROOT / "tests" / "portal_view_run.js"), str(src), "stortingRead", str(tmp_path / "argument.json")],
                              capture_output=True, text=True, check=True)
        return json.loads(done.stdout)
    words = said({"provenance": [{"input": "law_origin"}, {"input": "storting_law_cases", "retrieved_at": "2026-12-22"}]})["children"][0]
    assert words.startswith("Lest fra Stortinget 22.12.2026.") and "er ikke med" in words
    assert not any(w in words.lower() for w in ("oppdatert", "gjeldende", "live", "sanntid"))
    assert said({"provenance": [{"input": "storting_law_cases", "retrieved_at": None}]}) is None  # a build made without the day says nothing
    source = (src / "storting.js").read_text("utf-8")
    views = [source[source.index(f"async function {name}("):] for name in ("lawDecisionsView", "lawDecisionView")]
    assert all("stortingRead(body)," in view[:view.index("\n}\n")] for view in views)
