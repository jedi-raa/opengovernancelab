"""The search leads to the portal's own pages, the ministries, the bills and law decisions a reference names, and the open consultations (issue #1005).

The searches run in a browser on the joined page, with a stand-in for reader.js. No network.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ogl_publish.portal import join

from test_rundskriv_comments_portal import find, needs_node, render, text

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
CHROME = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "chrome"))), None)
# The names Lovdata's headers give the ministries, as ministries.json has them; the last two have no page of their own.
MINISTRIES = [{"ministry": name, "own_page": True} for name in (
    "Kommunal- og distriktsdepartementet", "Kunnskapsdepartementet", "Helse- og omsorgsdepartementet", "Barne- og familiedepartementet", "Klima- og miljødepartementet",
    "Arbeids- og inkluderingsdepartementet", "Justis- og beredskapsdepartementet", "Landbruks- og matdepartementet", "Kultur- og likestillingsdepartementet",
    "Nærings- og fiskeridepartementet", "Samferdselsdepartementet", "Finansdepartementet", "Energidepartementet", "Digitaliserings- og forvaltningsdepartementet",
    "Utenriksdepartementet", "Forsvarsdepartementet")] + [{"ministry": name, "own_page": False} for name in ("Statsministerens kontor", "Stortinget")]


def decision(number: int, session: str, title: str, proposal: str, case: str, act: str | None = None) -> dict:
    return {"law_decision_id": f"vedtak-{session[:4]}{session[7:]}-{number:03}", "session": session, "case_id": case, "case_title": title, "act_id": act,
            "case_reference": f"{proposal} ({session.replace('-', '–')}), Innst. 1 L ({session}), Lovvedtak {number} ({session})"}


# One decision that became two laws has a row for each: it is one hit.
DECISIONS = [decision(30, "2026-2027", "Endringer i prøveloven", "Prop. 9 L", "c:1"), decision(55, "2025-2026", "Endringer i målestokkloven", "Prop. 35 L", "c:2", "law:1"),
             decision(55, "2025-2026", "Endringer i målestokkloven", "Prop. 35 L", "c:2", "law:2"), decision(30, "2025-2026", "Endringer i vektloven", "Prop. 8 LS", "c:3")]
SESSIONS = ["2025-2026", "2026-2027"]


def bill(number: int, case: str, state: str = "in_storting") -> dict:
    return {"case_id": case, "state": state, "session": "2026-2027", "title": f"Forslag {number}", "url": f"https://www.stortinget.no/{number}",
            "documents": [{"kind": "regjering", "text": f"Prop. {number} L (2026-2027)", "url": "https://www.regjeringen.no/"}]}


# The second bill is decided and has its decision above: it is told once.
BILLS = [bill(35, "c:4"), bill(9, "c:1", "not_announced"), bill(36, "c:5", "not_announced")]


def consultation(title: str, deadline: str) -> dict:
    return {"id": "c:" + title, "title": title, "url": "https://www.regjeringen.no/no/" + str(len(title)), "ministry": "Kommunal- og distriktsdepartementet", "published": "2026-12-01", "deadline": deadline,
            "list_saved": "2026-12-25", "laws": [], "kommune_words": [], "service_words": [], "may_concern_kommuner": False}


HEARINGS = {"sessions_read": SESSIONS, "storting_hearings": [], "ministry_consultations": [
    consultation("Høring – en mer treffsikker bostøtte", "2099-03-15"), consultation("Høring om bostøtte som er over", "2020-01-01"), consultation("Høring om fiske", "2099-01-01")]}
API = """<script>
const HELD = %s;
window.asked = []; window.down = [];
async function api(path, params) {
  asked.push(path); const of = (data, page = {}) => ({ data, build: {}, provenance: [], caveats: [], caveats_nb: [], caveats_nb_short: [], page: { next_after: null, ...page } });
  if (down.includes(path)) { const e = new Error("nede"); e.failed = true; throw e; }
  if (path === "/search") return of([]);
  if (path === "/service-types") return of([{ id: "service_type:prove", label: "Prøving av skjema", recipients: "Barn" }]);
  if (path === "/service-areas") return of([]);
  if (path === "/ministries") return of(HELD.ministries);
  if (path === "/pending-bills") return of({ bills: HELD.bills, sessions_read: HELD.sessions });
  if (path === "/hearings") return of(HELD.hearings);
  if (path === "/law-decisions") { const start = Number((params || {}).after || 0); return of(HELD.decisions.slice(start, start + 2), { sessions_read: HELD.sessions, next_after: start + 2 < HELD.decisions.length ? start + 2 : null }); }   // in pages of two
  throw new Error("not there");
}
</script>""" % json.dumps({"ministries": MINISTRIES, "bills": BILLS, "decisions": DECISIONS, "hearings": HEARINGS, "sessions": SESSIONS}, ensure_ascii=False)
FULL_NAMES = [m["ministry"] for m in MINISTRIES if m["own_page"]]
SEARCHES = [*FULL_NAMES, "kunnskapsdepartementet", "kulturdepartementet", "kommuneøkonomi", "lovendringer", "høringer", "skjemaer", "Prop. 35 L", "Lovvedtak 30", "høring bostøtte", "prøving"]
RUN = """
<!doctype html><meta charset="utf-8"><pre id="out"></pre><script>
const wait = ms => new Promise(r => setTimeout(r, ms));
const frame = document.createElement("iframe"); frame.style.cssText = "width:375px;height:900px"; frame.src = "index.html"; document.body.append(frame);
frame.addEventListener("load", async () => {
  await wait(300); const d = frame.contentDocument, w = frame.contentWindow, out = { searches: {}, typed: {}, names: {} }, q = d.getElementById("q"), view = d.getElementById("view");
  const look = async words => { w.asked.length = 0; w.location.hash = "#search/alt/" + encodeURIComponent(words); await wait(400);
    return { links: [...view.querySelectorAll("a")].filter(a => !a.closest(".searchkinds")).map(a => a.getAttribute("href")), says: view.textContent, asked: [...w.asked], wide: d.documentElement.scrollWidth }; };
  for (const words of %s) out.searches[words] = await look(words);
  for (const words of ["kunnskapsdep", "kulturdepartementet", "kommuneøkonomi", "lovendringer", "fiskeri"]) { q.focus(); q.value = words; q.dispatchEvent(new w.Event("input")); await wait(400); const options = [...d.querySelectorAll("#q-forslag [role=option]")]; out.typed[words] = options.map(o => o.getAttribute("href")); out.names[words] = options.map(o => o.textContent); }
  w.down = ["/hearings"]; out.lost = await look("høring  bostøtte"); w.down = []; const retry = view.querySelector(".notfetched button"); if (retry) retry.click(); await wait(400); out.again = view.textContent;
  document.getElementById("out").textContent = JSON.stringify(out);
});
</script>
""" % json.dumps(SEARCHES, ensure_ascii=False)


@pytest.fixture(scope="module")
def used(tmp_path_factory) -> dict:
    if CHROME is None:
        if os.environ.get("CI"):
            pytest.fail("Chrome or Chromium is needed to search")
        pytest.skip("Chrome or Chromium is needed to search")
    tmp = tmp_path_factory.mktemp("own")
    (tmp / "index.html").write_text(join(SRC).replace('<script src="reader.js"></script>', API), "utf-8")
    (tmp / "run.html").write_text(RUN, "utf-8")
    done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--allow-file-access-from-files", f"--user-data-dir={tmp / 'profile'}",
                           "--virtual-time-budget=60000", "--dump-dom", (tmp / "run.html").as_uri()], capture_output=True, text=True, encoding="utf-8", timeout=120)
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    return json.loads(found.group(1).replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&"))


def ministry(name: str) -> str:
    return "#departementer/" + "".join(c if c.isascii() and (c.isalnum() or c == "-") else "".join(f"%{b:02X}" for b in c.encode()) for c in name)


@pytest.mark.parametrize(("words", "first"), [
    *[(name, ministry(name)) for name in FULL_NAMES], ("kunnskapsdepartementet", ministry("Kunnskapsdepartementet")), ("kulturdepartementet", ministry("Kultur- og likestillingsdepartementet")),
    ("kommuneøkonomi", "#landet"), ("lovendringer", "#lovendringer"), ("høringer", "#horinger"), ("skjemaer", "#forms"),
    ("Prop. 35 L", "#lovendringer"), ("Lovvedtak 30", "#law-decision/vedtak-202627-030"), ("høring bostøtte", "#horinger")])
def test_the_page_that_was_asked_for_is_the_first_link(used, words, first):
    assert used["searches"][words]["links"][0] == first
    assert used["searches"][words]["wide"] <= 375


def test_a_reference_shows_every_session_that_has_the_number(used):
    bills, decisions = used["searches"]["Prop. 35 L"], used["searches"]["Lovvedtak 30"]
    assert "Prop. 35 L (2026–2027)" in bills["says"] and "Prop. 35 L (2025–2026)" in bills["says"] and bills["links"].count("#law-decision/vedtak-202526-055") == 1
    assert "Lovvedtak 30 (2026–2027)" in decisions["says"] and "Lovvedtak 30 (2025–2026)" in decisions["says"]


def test_an_open_consultation_with_the_words_in_its_title_is_shown(used):
    said = used["searches"]["høring bostøtte"]["says"]
    assert "Høring – en mer treffsikker bostøtte" in said and "som er over" not in said and "Høring om fiske" not in said


def test_the_long_lists_are_fetched_only_by_a_search_that_needs_them(used):
    asked = {words: set(found["asked"]) for words, found in used["searches"].items()}
    assert not asked["prøving"] & {"/hearings", "/law-decisions", "/pending-bills"}
    assert "/hearings" in asked["høring bostøtte"] and "/law-decisions" not in asked["høring bostøtte"]


def test_the_pages_are_suggested_while_the_reader_types(used):
    assert used["typed"]["kunnskapsdep"][0] == ministry("Kunnskapsdepartementet") and used["typed"]["kulturdepartementet"][0] == ministry("Kultur- og likestillingsdepartementet")
    assert used["typed"]["kommuneøkonomi"][0] == "#landet" and used["typed"]["fiskeri"] == ["#search/alt/fiskeri"]


def test_a_suggestion_that_rests_on_our_own_link_is_marked(used):
    assert used["names"]["kommuneøkonomi"][0] == "Kommunenes økonomi og kravene til dem, for hele landet koblet av KI, ikke validert"
    assert used["typed"]["lovendringer"][0] == "#lovendringer" and not any("koblet av KI" in name for words in ("lovendringer", "kunnskapsdep") for name in used["names"][words])


def test_a_list_that_could_not_be_fetched_says_so_and_the_page_is_still_first(used):
    assert used["lost"]["links"][0] == "#horinger" and "Vi fikk ikke hentet" in used["lost"]["says"] and "Ingen åpen høring" not in used["lost"]["says"]
    assert "Vi fikk ikke hentet" not in used["again"] and "en mer treffsikker bostøtte" in used["again"]


# --- the rules, one by one --------------------------------------------------------------------------------------------

def told(expression: str, *arguments) -> list:
    """What a rule answers; `a` holds the arguments."""
    return json.loads(text(render(f'((...a) => el("p", {{}}, JSON.stringify({expression})))', {"__args": list(arguments)})))


@needs_node
@pytest.mark.parametrize(("words", "found"), [
    ("Helse- og oms", ["Helse- og omsorgsdepartementet"]), ("kunnskapsdepartementets budsjett", ["Kunnskapsdepartementet"]), ("budsjett for Kultur- og likestillingsdepartementet", ["Kultur- og likestillingsdepartementet"]),
    # an old name with two words, and an old name whose first word no ministry begins with: who took over is not guessed
    ("Kommunal- og moderniseringsdepartementet", []), ("Olje- og energidepartementet", []), ("miljøverndepartementet", []),
    ("helse", []), ("kommunal", []), ("departementet", []), ("Statsministerens kontor", []), ("", []),
])
def test_a_ministry_is_found_by_its_name_and_never_guessed(words, found):
    assert told("ministriesFor(...a).map(r => r.ministry)", MINISTRIES, words) == found


@needs_node
@pytest.mark.parametrize(("words", "found"), [
    ("prop 35 L", [["prop", 35, None]]), ("Prop. 8 LS (2026–2027)", [["prop", 8, "2026"]]), ("lovvedtak 30 (2025-2026)", [["lovvedtak", 30, "2025"]]), ("Prop.35L", [["prop", 35, None]]),
    ("Prop. 1 S (2026-2027)", []), ("lovvedtak 2026-2027", []), ("propell 35", []), ("prop", []),
])
def test_a_reference_is_read_with_its_number_and_its_session(words, found):
    assert told("referencesIn(...a).map(r => [r.kind, r.number, r.from])", words) == found


@needs_node
def test_a_session_in_the_reference_leaves_the_others_out_and_a_decided_bill_is_told_once():
    cases = lambda words: told("lawCasesFor(referencesIn(a[0]), a[1], a[2]).map(c => [c.said, c.hash])", words, DECISIONS, BILLS)  # noqa: E731
    assert cases("Prop. 35 L (2025-2026)") == [["Prop. 35 L (2025–2026)", "law-decision/vedtak-202526-055"]]
    assert cases("Prop. 9 L") == [["Prop. 9 L (2026–2027)", "law-decision/vedtak-202627-030"]]
    assert cases("Prop. 36 L") == [["Prop. 36 L (2026–2027)", "lovendringer"]] and cases("Prop. 99 L") == []


@needs_node
def test_a_number_no_session_has_is_told_as_that_with_the_sessions_that_were_read():
    got = {"ministries": [], "decisions": {"rows": DECISIONS, "sessions": SESSIONS}, "bills": BILLS, "hearings": None}
    block = render("ownBlock", {"__args": [got, "Prop. 99 L"]})
    assert "Vi fant ingen lovsak med dette nummeret i sesjonene vi har lest fra Stortinget (2025–2026 og 2026–2027)" in text(block)
    assert [a["attrs"]["href"] for a in find(block, "a")] == ["#law-decisions", "#lovendringer"]
    # When the lists did not get through nothing is said of the number.
    assert render("ownBlock", {"__args": [{}, "Prop. 99 L"]}) is None


@needs_node
@pytest.mark.parametrize(("words", "pages"), [
    ("lovendringer 2027", ["lovendringer"]), ("skjema", ["forms"]), ("skjema for byggesøknad", []), ("høring om bostøtte", ["horinger"]), ("kommune", []), ("barnehage", []), ("", [])])
def test_a_page_is_meant_only_when_the_words_name_it(words, pages):
    assert told("ownPagesFor(...a).map(p => p.hash)", words) == pages


@needs_node
def test_a_link_we_made_between_a_word_and_a_page_is_marked_as_a_draft():
    marks = told("OWN_PAGE_WORDS")
    assert marks["review_status"] == "unreviewed" and marks["generated_by"] and marks["written_on"] and marks["source"]
    assert "Vi har selv koblet «kommuneøkonomi» til siden. Koblingen er et utkast fra KI: Claude Opus 5.6 (AI), 28.12.2026. Ikke validert" in text(render("ownBlock", {"__args": [{}, "kommuneøkonomi"]}))
    assert "Vi har selv koblet" not in text(render("ownBlock", {"__args": [{}, "lovendringer"]}))


@needs_node
def test_every_page_in_the_list_is_one_the_portal_opens():
    pages = told("OWN_PAGES.map(p => p.hash)")
    opens = (SRC / "share.js").read_text("utf-8")
    assert pages and all(f'name === "{page}" ?' in opens for page in pages)
