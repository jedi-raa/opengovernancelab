"""The Twin through time (issue #946): one day for the laws, the money and the services. The figures are made up and small. No network."""

from __future__ import annotations

import html
import json
import os
import re
import subprocess
from pathlib import Path

import pytest
from ogl_publish.portal import page

from test_portal_layout import CHROME
from test_rundskriv_comments_portal import needs_node, render, text

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
JS, RIVER, EXPLORE = ((SRC / name).read_text("utf-8") for name in ("twin_time.js", "budget_river.js", "explore.js"))
pytestmark = needs_node

LAW, OTHER, REG, SERVICE = "law:2001-01-01-1", "law:2002-02-02-2", "forskrift:2020-03-03-3", "service_type:prove"
ANSWER = {
    "from": "2014-01-01", "to": "2026-12-27", "documents": [LAW, REG, "law:1999-01-01-9"], "acts": ["law:2016-06-17-5", "law:2026-05-05-7"], "came_from": ["storting", "ministry", "eu"], "read_from": ["header", "note", "own_day", "adopted"],
    "changes": [["2016-07-01", 0, 0, 0, 1], ["2020-03-03", 1, None, 2, 2], ["2026-05-05", 0, 1, 0, 3], ["2026-06-01", 2, 1, 0, 1]],   # the last is a document the pyramid does not have
    "budgets": {"years": [2014, 2015, 2026, 2027], "income": [{"id": "vat", "amounts": [100, 200, 300, 400]}, {"id": "tax_companies", "amounts": [0, 0, 50, 60]}],
                "receivers": [{"id": "pension", "amounts": [100, 200, 350, 460]}], "ministries": [{"id": "Finansdepartementet", "amounts": [1, 2, 3, 4]}], "left_over": [-5, 0, 0, 0]}}
COMING = [{"document_id": OTHER, "date": "2027-07-01", "kind": "law", "act_id": "law:2026-12-18-90", "parts": [{"change": "change", "stands_under": "section"}, {"change": "ends", "stands_under": "section"}]},
          {"document_id": REG, "date": "2027-12-31", "kind": "forskrift", "act_id": REG, "parts": [{"change": "ends", "stands_under": "header"}]},   # its own last day: not a change, and never a start
          {"document_id": OTHER, "date": None, "kind": "law", "act_id": "law:2026-06-19-34"}, {"document_id": LAW, "date": "2026-12-01", "kind": "law", "act_id": None}]
MODEL = {"nodes": [{"i": 0, "id": LAW, "t": "law", "layer": 0, "name": "Prøveloven"}, {"i": 1, "id": OTHER, "t": "law", "layer": 0, "name": "Annen lov"}, {"i": 2, "id": REG, "t": "forskrift", "layer": 1, "name": "Prøveforskriften"},
                   {"i": 3, "id": SERVICE, "t": "service", "layer": 3, "name": "Prøving"}], "up": [[], [], [0], [0, 1]]}


def run(code: str):
    return json.loads(text(render(f"((a, c, m) => {{ globalThis.matchMedia = () => ({{ matches: false }}); twinTime.read(a, c, m); return el('p', {{}}, JSON.stringify({code})); }})", {"__args": [ANSWER, COMING, MODEL]})))


def test_the_changes_are_in_order_and_a_coming_one_is_only_what_is_decided_with_a_day_ahead():
    found = run("twinTime.events.map(e => [e.day, e.n, e.from, e.how])")
    day = lambda iso: run(f"twinTime.toDay('{iso}')")
    assert found == [[day("2016-07-01"), 0, "storting", "note"], [day("2020-03-03"), 2, "eu", "own_day"], [day("2026-05-05"), 0, "storting", "adopted"], [day("2027-07-01"), 1, "storting", "coming"]]


def test_what_is_lit_follows_the_day_both_ways_and_a_service_follows_its_laws():
    at = lambda a, b, d: run(f"(twinTime.set(twinTime.toDay('{a}'), twinTime.toDay('{b}'), 0), (c => [[...c.keys()], [...twinTime.servicesIn(c).keys()]])(twinTime.changedUpTo(twinTime.toDay('{d}'))))")
    assert at("2014-01-01", "2027-12-31", "2015-01-01") == [[], []]
    assert at("2014-01-01", "2027-12-31", "2016-07-02") == [[0], [3]]
    assert at("2014-01-01", "2027-12-31", "2020-12-31") == [[0, 2], [3]]
    assert at("2017-01-01", "2027-12-31", "2020-12-31") == [[2], []]   # what was changed before the period is not in it
    assert at("2017-01-01", "2027-12-31", "2027-07-02") == [[2, 0, 1], [3]]


def test_the_budget_is_that_years_and_the_year_before_stands_beside_it():
    of = lambda iso: run(f"(twinTime.set(0, 5000, 0), (b => [b.year, b.before, b.off, b.income.get('vat'), b.most])(twinTime.budgetOn(twinTime.toDay('{iso}'))))")
    assert of("2014-06-01") == [2014, None, -5, [0, 100, 100], 460]
    assert of("2015-12-01") == [2015, 2014, 0, [100, 200, 200], 460]
    assert of("2028-06-01") == [2027, 2026, 0, [300, 400, 400], 460]   # no budget is made up for a year without one
    year, before, _, (was, now, drawn), _ = of("2015-01-10")
    assert (year, before, was, now) == (2015, 2014, 100, 200) and 100 < drawn < 200   # on its way, while the words already say this year's


def test_the_periods_end_today_and_what_is_ahead_is_its_own():
    periods = run("twinTime.periods().map(([w, a, b]) => [w, a - twinTime.toDay('2026-12-27'), b - twinTime.toDay('2026-12-27')])")
    assert [p[0] for p in periods] == ["Siste 12 måneder", "Siste 5 år", "Fra 2014 til i dag", "Vedtatt framover"]
    assert periods[0][1:] == [-364, 1] and periods[2][2] == 1 and periods[3][1] == 0 < periods[3][2]


def test_a_change_with_no_known_day_says_that_it_stands_on_the_day_it_was_adopted():
    said = run("twinTime.events.map(twinTime.did)")
    assert said == ["Endret ved lov 17.6.2016 nr. 5", "Ny", "Endret ved lov 5.5.2026 nr. 7. Vi kjenner bare dagen den ble vedtatt", "Endres fra denne dagen ved lov 18.12.2026 nr. 90"]


def test_a_regulation_that_ends_is_left_out_and_one_that_starts_or_is_repealed_says_so():
    """QA on PR 959: 108 regulations' own last day stood as the day they began to apply."""
    whole = lambda change, act: {"document_id": OTHER, "date": "2027-03-01", "kind": "law", "act_id": act, "parts": [{"change": change, "stands_under": "header"}]}
    of = lambda *rows: run(f"(twinTime.read(a, {json.dumps(rows)}, m), twinTime.events.filter(e => e.how.startsWith('coming')).map(twinTime.did))")
    assert of(whole("ends", OTHER)) == [] and of(whole("starts", OTHER)) == ["Ny fra denne dagen"]
    assert of(whole("repeal", "law:2026-12-18-90")) == ["Oppheves denne dagen ved lov 18.12.2026 nr. 90"]


def test_what_is_adopted_with_no_day_is_counted_and_said_and_is_no_change():
    """Issue #1090: the reader is told how many are left out, and where they stand."""
    assert run("[twinTime.waitingIn(...twinTime.periods()[0].slice(1)), twinTime.waitingIn(0, 800), twinTime.waitingIn(twinTime.toDay('2026-12-20'), twinTime.toDay('2028-01-01'))]") == [1, 0, 1]   # adopted in the last twelve months; not in 2014 and 2015; and all when it looks ahead
    assert "ikke med, for det er ikke bestemt når de begynner å gjelde. " in JS and 'link("lovendringer", "Se dem under Lovendringer")' in JS


def test_the_page_says_what_older_years_lack_and_what_the_figures_are_not():
    for words in ("Derfor ser eldre år roligere ut enn de var", "ikke justert for prisstigning", "At loven er endret, betyr ikke at tjenesten er det", "skiller ikke budsjettet ut skatt fra selskaper", "går ikke helt opp"):
        assert words in JS, words
    assert "Koblingene mellom lover og penger har vi bare for budsjettene i 2026 og 2027" in EXPLORE and "står under «Folk»" in RIVER
    assert not re.search(r"\bspar", JS + RIVER) and "fetch(" not in JS.replace("notFetched(", "") and not re.search(r"https?://", JS)


def test_the_period_says_which_rows_the_table_keeps_and_why():
    """The owner on 28 December 2026: no list of its own for the changes; the time line narrows the table."""
    of = lambda period, show="alt": run(f"(twinTime.set(...'{period}'.split('_').map(twinTime.toDay), '{show}'), (r => r && [[...r].map(([n, x]) => [n, x.day, twinTime.inPlain(x)]), twinTime.period(r)])(twinTime.rows()))")  # noqa: E731
    law, reg = [0, "2016-07-01", "Endret ved lov 17.6.2016 nr. 5. Stortinget"], [2, "2020-03-03", "Ny. EU"]
    service = [3, "2020-03-03", "Prøveforskriften er endret"]
    assert run("twinTime.rows()") is None   # time is off: every row stays
    assert of("2016-01-01_2021-01-01_2020-12-31")[0][:2] == [law, reg] and of("2016-01-01_2021-01-01_2020-12-31", "lover")[0] == [law, reg]
    assert of("2016-01-01_2021-01-01_2018-01-01")[0][0] == law and [r[0] for r in of("2016-01-01_2021-01-01_2018-01-01")[0]] == [0, 3]   # only up to the day that is shown
    assert [r[0] for r in of("2016-01-01_2021-01-01_2020-12-31", "tjenester")[0]] == [service[0]]
    assert of("2016-01-01_2021-01-01_2020-12-31", "lover")[1] == "2 lover og forskrifter er endret fra 1. januar 2016 til 31. desember 2020."
    assert of("2016-01-01_2028-01-01_2027-12-31", "lover")[1].startswith("3 lover og forskrifter endres fra ")   # a period that ends ahead
    assert of("2016-01-01_2028-01-01_2027-12-31", "tjenester")[1].startswith("1 tjeneste bygger på en lov eller forskrift som endres fra ")
    # what is adopted with no day is counted up to the day that is shown, as the rows are
    told = lambda day: text(render(f"((a, c, m) => {{ twinTime.read(a, c, m); twinTime.set(...['2025-12-28', '2026-12-28', '{day}'].map(twinTime.toDay), 'alt'); return el('div', {{}}, twinTime.missing()); }})", {"__args": [ANSWER, COMING, MODEL]}))  # noqa: E731
    assert "1 vedtatt endring fra perioden er ikke med" in told("2026-12-27") and "ikke med, for det er ikke bestemt" not in told("2026-03-01")
    assert of("2016-01-01_2021-01-01_2020-12-31")[1].endswith(", og 1 tjeneste bygger på dem.")


def test_nothing_plays_by_itself_and_less_motion_draws_no_flight():
    assert re.findall(r"(?<!function )\bplay\(\)", JS) == ["play()"]   # only when a period is pressed; the button has the function itself
    assert "if (!still()) for (let i = next" in JS and "playing && !still()" in JS


RUN = """
<!doctype html><meta charset="utf-8"><pre id="out"></pre><script>
const frame = document.createElement("iframe"); frame.style.cssText = "width:480px;height:900px"; frame.src = "index.html#utforsk"; document.body.append(frame);
const wait = ms => new Promise(done => setTimeout(done, ms));
frame.addEventListener("load", async () => {
  await wait(1500); const d = frame.contentDocument, at = id => d.getElementById("xp-" + id), out = {};
  const seen = () => ({ ...Object.fromEntries(["tplay", "tmore", "tshow", "tline", "tperiods"].map(id => [id, at(id).getClientRects().length > 0])), high: at("time").offsetHeight, says: [at("tplay").innerText, at("tmore").textContent, at("tmore").getAttribute("aria-expanded")] });
  out.folded = seen(); at("tmore").click(); await wait(100); out.open = seen(); at("tmore").click(); await wait(100); out.again = seen();
  at("tplay").click(); await wait(300); at("tplay").click(); await wait(100); out.on = seen(); at("tmore").click(); await wait(100); out.period = seen(); at("tmore").click(); at("toff").click(); await wait(100); out.off = seen();
  frame.style.width = "1300px"; await wait(200); out.wide = seen();
  const table = () => ({ rows: [...d.querySelectorAll("#xp-table tbody [data-head='Type']")].length, names: [...d.querySelectorAll("#xp-table tbody th [data-go]")].map(b => b.textContent), told: at("tperiod").hidden ? null : at("tspan").textContent, whole: at("twhole").textContent, sort: at("tsort").selectedOptions[0].textContent, column: d.querySelector("#xp-table thead th:nth-child(2)").getClientRects().length > 0 });
  out.all = table(); frame.contentWindow.location.hash = "utforsk/valg/tid=2016-01-01_2021-01-01_2020-12-31_lover"; await wait(400); out.some = table();
  const w = frame.contentWindow, take = [...d.querySelectorAll("#xp-table .take .btn")][0]; Object.defineProperty(w.navigator, "clipboard", { value: { writeText: async words => { out.copied = words.split("\\n").map(l => l.split("\\t").slice(-2)); } }, configurable: true }); take.click(); await wait(100);
  const spoken = () => d.querySelector("#xp-table .count").getAttribute("aria-live"); w.requestAnimationFrame = f => w.setTimeout(() => f(w.performance.now()), 16);   // a browser with no window draws no frames
  at("tplay").click(); for (let i = 0; i < 20 && spoken() !== "off"; i++) await wait(100); out.spoken = [spoken()]; at("tplay").click(); await wait(100); out.spoken.push(spoken());
  w.location.hash = "utforsk/valg/tid=2016-01-01_2021-01-01_2020-12-31_lover"; await wait(400);
  at("twhole").click(); await wait(100); out.asked = table(); at("twhole").click(); await wait(100); out.period_again = table(); at("pq").value = "Annen"; at("pq").dispatchEvent(new Event("input", { bubbles: true })); await wait(400); out.none = [d.querySelector("#xp-table tbody").textContent, at("tname").textContent]; at("pq").value = "Prøveloven"; at("pq").dispatchEvent(new Event("input", { bubbles: true })); await wait(400); out.both = table();
  at("reset").click(); await wait(200); at("toff").click(); await wait(200); out.back = table();
  document.getElementById("out").textContent = JSON.stringify(out);
});
</script>
"""


@pytest.mark.skipif(CHROME is None and not os.environ.get("CI"), reason="Chrome or Chromium is needed to open the page")
def test_where_the_picture_is_narrow_the_line_of_time_is_one_row_until_it_is_asked_for(tmp_path: Path):
    nodes = [{"id": n["id"], "t": n["t"], "name": n["name"], "m": [0], **({"unreviewed": True, "generated_by": {"model": "m", "version": "1"}, "drafted": "2026-12-24"} if n["t"] == "service" else {})} for n in MODEL["nodes"]]
    whole = {"data": {"ministries": ["Finansdepartementet"], "nodes": nodes, "links": [[2, 0], [3, 0]], "left_out": {"forms": 0, "services": 0, "guidance": 0}, "without_a_ministry": 0}}
    answers = {"/pyramid": whole, "/twin-time": {"data": {**ANSWER, "budgets": None}}, "/coming-changes": {"data": [], "page": {}}}
    build = {"build": {"id": "x", "law_data_as_of": {}}, "provenance": [], "caveats_nb": []}
    stub = f"<script>const answers = {json.dumps(answers)}, api = async path => {{ if (!answers[path]) throw Object.assign(new Error('x'), {{ failed: true }}); return {{ ...{json.dumps(build)}, ...answers[path] }}; }};</script>"
    (tmp_path / "index.html").write_text(page(SRC.parent).replace('<script src="reader.js"></script>', stub), "utf-8")
    (tmp_path / "run.html").write_text(RUN, "utf-8")
    done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--allow-file-access-from-files", f"--user-data-dir={tmp_path / 'profile'}",
                           "--virtual-time-budget=20000", "--dump-dom", (tmp_path / "run.html").as_uri()], capture_output=True, text=True, timeout=120)
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    out = json.loads(html.unescape(found[1]))
    shown = lambda step: [name for name in ("tplay", "tmore", "tshow", "tline", "tperiods") if out[step][name]]  # noqa: E731
    assert shown("folded") == ["tplay", "tmore"] == shown("again") == shown("off") and out["folded"]["high"] < 80 and out["folded"]["says"] == ["Spill av siste år", "Vis tidslinjen", "false"]
    assert shown("open") == ["tplay", "tmore", "tshow", "tline", "tperiods"] == shown("period") and out["open"]["says"][1:] == ["Skjul tidslinjen", "true"]
    assert shown("on") == ["tplay", "tmore", "tshow", "tline"] and out["on"]["says"][1:] == ["Periode", "false"]   # while it plays, only the periods are folded
    assert out["wide"]["says"][0] == "Spill av"   # the button names the year only where the line that shows it is folded
    assert shown("wide") == ["tplay", "tshow", "tline", "tperiods"]   # where there is room nothing is folded, and there is nothing to unfold
    # the period keeps its rows in the table, newest first, says so, and one press shows every row
    every = {"rows": 4, "told": None, "sort": "Står under", "column": False}
    assert every.items() <= out["all"].items() and every.items() <= out["back"].items()
    assert out["some"]["names"] == ["Prøveforskriften", "Prøveloven"] and out["some"]["sort"] == "Endret i perioden" and out["some"]["column"]
    assert out["some"]["told"].startswith("Tidslinjen avgrenser tabellen. 2 lover og forskrifter er endret fra 1. januar 2016") and out["some"]["whole"] == "Vis alle rader"
    assert out["asked"]["rows"] == 4 and out["asked"]["told"].startswith("Tabellen viser alle rader. ") and out["asked"]["whole"] == "Vis bare perioden"
    assert out["both"]["names"] == ["Prøveloven"]   # the search narrows what the period left
    assert out["period_again"] == out["some"]   # and the same button goes back to the period
    assert out["none"] == ["Ingen rader passer i denne perioden.", "Tabellen: det du har søkt etter og avgrenset til, endret i perioden"]
    assert out["copied"] == [["Endret i perioden", "Hva skjedde i perioden"], ["3.3.2020", "Ny. EU"], ["1.7.2016", "Endret ved lov 17.6.2016 nr. 5. Stortinget"]]
    assert out["spoken"] == ["off", "polite"]   # a screen reader is not told of every step while it plays
