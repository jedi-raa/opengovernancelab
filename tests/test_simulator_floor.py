"""SIM Norge in two layers: the floor nobody should fall through, and the economy on top. The rows, the model in node and the page in a browser."""

from __future__ import annotations

import copy
import functools
import html
import json
import re
import subprocess
import threading
from http.server import ThreadingHTTPServer

import pytest

from ogl_publish import simulator
from ogl_publish.api import Api
from ogl_publish.export import export
from ogl_publish.store import load

from test_publish import get
from test_bill_remarks import failed
from test_simulator import DRAFTS, NODE, ROOT, SOURCE, built
from test_simulator_page import CHROME, Quiet, SRC

ROWS = [line for line in DRAFTS if line["kind"] == simulator.FLOOR]
VIEW, MODEL = ((SRC / f"floor_{name}.js").read_text("utf-8") for name in ("view", "model"))
UNCOUNTED = {"care", "kindergarten", "school", "safety"}
RUN = """<iframe id="f" style="width:1200px;height:900px;border:0" src="index.html#simnorge/gulvet"></iframe><pre id="out"></pre><script>
const wait = ms => new Promise(r => setTimeout(r, ms)), f = document.getElementById("f"), d = () => f.contentDocument, words = n => n ? n.textContent.replace(/\\s+/g, " ") : null;
(async () => {
  for (let i = 0; i < 200 && !(d() && d().querySelector(".fl-tiles")); i++) await wait(50);
  const out = {}, page = () => d().querySelector(".fl"), at = () => f.contentWindow.location.hash, key = k => page().querySelector(`[data-key="${k}"]`), press = k => { key(k).click(); return wait(250); };
  const over = () => d().documentElement.scrollWidth - d().documentElement.clientWidth, set = (n, v) => { n.value = v; n.dispatchEvent(new Event("change", { bubbles: true })); return wait(250); };
  const top = page().cloneNode(true); top.querySelectorAll("details > :not(summary)").forEach(n => n.remove()); out.first = words(top); out.nav = [...page().querySelectorAll("nav a")].map(a => [a.getAttribute("href"), a.getAttribute("aria-current")]);
  const today = [...page().querySelectorAll(".ready li")]; out.today = today.map(n => [words(n), [...n.querySelectorAll("a[href^=http]")].length]); out.money = words(key("need-money"));
  out.law = [...page().querySelectorAll('td[data-head="Det loven sier"]')].map(n => words(n.firstElementChild)); out.fields = [...page().querySelectorAll('.fl-assumed input[type="number"]')].map(n => n.id.slice(5)); out.groups = [...page().querySelectorAll(".sim-assumed")].map(words);
  const lab = page().querySelector('a[href="#lab/sak/ferdige-boenheter"]'); out.lab = lab && [words(lab), words(lab.closest("p").previousElementSibling)];
  await press("plan-both"); out.plan = [at(), words(page().querySelector("#fl-spill [role=status]"))]; await press("need-home"); out.detail = words(page().querySelector("#fl-spill .fl-box")); out.all = words(page());
  // Every part that shows what the model reckoned, and whether the words that it rests on guesses stand in it.
  out.marked = [".fl-scene", "#fl-spill .fl-box", ".fl-top", ".fl-homes"].map(s => [s, [...page().querySelectorAll(s)].every(n => s === ".fl-top" || words(n).includes("KI-antakelser, ikke validert"))]);
  out.tables = [...page().querySelectorAll("table")].map(t => [[...t.querySelectorAll("thead th")].map(words), words(t.closest("section, .fl-homes, .datatable").parentElement).includes("KI-antakelser")]);
  out.outside = [...page().querySelectorAll("a[href^=http]")].map(a => a.href);
  const price = () => words(page().querySelector(".fl-price tbody tr:last-child")), was = price(); await press("plan-none"); await press("t-0"); out.chosen = at(); await press("next"); out.next = [words(key("year-1")), key("year-1").getAttribute("aria-pressed")];
  const before = price(); await set(key("n-pod_trend"), "-2"); out.trend = [before, price(), at(), words(page()).includes("noen endret av deg"), page().querySelector("#fl-a-pod_trend").value];
  await set(key("n-pod_trend"), ""); out.refused = key("n-pod_trend").value;
  out.wide = []; for (const w of [1200, 1024, 820, 768, 375]) { f.style.width = w + "px"; page().querySelectorAll("details").forEach(n => { n.open = w < 800; }); await wait(250); out.wide.push(over()); }
  const about = where => {
    const a = d().querySelector(where + ' > .lead a[href="#om-prosjektet"]');
    return [1200, 390, 375].map(w => { f.style.width = w + "px"; return a?.offsetHeight ? words(a) : null; });
  };
  const lead = page().querySelector(".lead");
  out.about = [about(".fl")]; out.short = [lead.dataset.short, lead.dataset.shortEnd];
  const kept = at(); f.contentWindow.location.hash = "simnorge"; await wait(900);
  out.about.push(about(".sim-hero")); out.other = [...d().querySelectorAll(".sim nav a")].map(a => a.getAttribute("href"));
  f.contentWindow.location.hash = "simnorge/gulvet"; await wait(900); out.kept = [kept, at(), key("n-pod_trend").value];
  f.contentWindow.location.hash = "simnorge/gulvet/g1:tull=0"; await wait(900); out.bad = words(page().querySelector(".error"));
  document.getElementById("out").textContent = JSON.stringify(out);
})();
</script>"""


@pytest.fixture(scope="module")
def data(tmp_path_factory) -> dict:
    folder = tmp_path_factory.mktemp("floor")
    build = built(folder)
    assert failed(build) == []
    return get(Api(load(build.write(folder / "builds"), folder / "served")), "/v1/simulator")["data"]


@pytest.fixture(scope="module")
def told(data, tmp_path_factory) -> dict:
    if NODE is None:
        pytest.skip("node is needed to run the model")
    file = tmp_path_factory.mktemp("model") / "simulator.json"
    file.write_text(json.dumps(data), "utf-8")
    done = subprocess.run([NODE, str(ROOT / "tests" / "floor_model_run.js"), str(file), str(SOURCE), str(SRC / "floor_model.js")], capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@pytest.fixture(scope="module")
def drawn(tmp_path_factory) -> dict:
    if CHROME is None:
        pytest.skip("Chrome or Chromium is needed to draw the page")
    folder = tmp_path_factory.mktemp("page")
    export(load(built(folder).write(folder / "builds"), folder / "served"), folder / "dist", ROOT / "site" / "portal")
    case = next(json.loads(line) for line in (ROOT / "core" / "publish" / "drafts" / "model_drafts.jsonl").read_text("utf-8").splitlines() if '"id": "lab-case-ferdige-boenheter"' in line)
    (folder / "dist" / "data" / "lab_cases.json").write_text(json.dumps([case]), "utf-8")   # the small build has no cases
    (folder / "dist" / "run.html").write_text(RUN, "utf-8")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(folder / "dist")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", f"--user-data-dir={folder / 'profile'}", "--virtual-time-budget=30000", "--dump-dom",
                               f"http://127.0.0.1:{server.server_port}/run.html"], capture_output=True, text=True, timeout=120)
    finally:
        server.shutdown()
    return json.loads(html.unescape(re.search(r'<pre id="out">(.*?)</pre>', done.stdout, re.S).group(1)))


def test_the_choice_of_homes_leads_to_the_case_in_lovlab(drawn):
    words, mark = drawn["lab"]
    assert words.startswith("Se hele saken i Lovlab: Ferdige boenheter") and "Forslag fra KI" in mark and "Ikke validert" in mark


def test_no_new_common_building_is_reckoned_or_told():
    """The owner on 27 Dec 2026: the homes are the only new buildings."""
    told = json.dumps([r for r in ROWS if r["key"] in ("bolig", "pod_old", "village")], ensure_ascii=False).lower()
    assert "fellesrom" not in told + VIEW.lower() and "felles stue" not in told and "bygg som finnes" in told


@pytest.mark.parametrize("answer", [404, 503])
def test_the_page_stands_without_the_link_when_the_cases_are_not_there_or_are_lost(tmp_path, answer):
    if CHROME is None:
        pytest.skip("Chrome or Chromium is needed to draw the page")
    export(load(built(tmp_path).write(tmp_path / "builds"), tmp_path / "served"), tmp_path / "dist", ROOT / "site" / "portal")

    class NoCases(Quiet):
        def do_GET(self):
            self.send_error(answer) if "lab_cases" in self.path else super().do_GET()

    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(NoCases, directory=str(tmp_path / "dist")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", f"--user-data-dir={tmp_path / 'profile'}", "--virtual-time-budget=15000", "--dump-dom",
                               f"http://127.0.0.1:{server.server_port}/index.html#simnorge/gulvet"], capture_output=True, text=True, timeout=120)
    finally:
        server.shutdown()
    page = re.sub(r"<script.*?</script>", "", done.stdout, flags=re.S)      # the sources stand in the page too
    assert "Småsamfunn der folk bor, lærer og lager ting" in page and "Se hele saken i Lovlab" not in page


# --- the rows ------------------------------------------------------------------------------------------------------------

def test_every_row_is_marked_and_no_private_page_is_linked(data):
    assert len(data["floor"]) == len(ROWS) and sum(r["about"] == "need" for r in data["floor"]) == 13
    assert all(r["review_status"] == "unreviewed" and "Claude Opus 5.6" in r["mark"] and r["mark"].endswith("Ikke validert.") for r in data["floor"])
    assert "claude.ai" not in json.dumps(ROWS)


def test_nobody_is_said_to_be_counted_where_no_count_was_found(data):
    given = {v["key"] for r in data["floor"] for v in r["values"]}
    assert {r["key"] for r in data["floor"] if r["about"] == "need" and "l_" + r["key"] not in given} == UNCOUNTED


def _wrong(change) -> list[str]:
    lines = copy.deepcopy(ROWS)
    change(lines)
    return simulator.floor_faults(lines)


def _first(lines: list[dict], about: str, **shape) -> dict:
    return next(r for r in lines if r["about"] == about and all(r["shape"].get(k) == v for k, v in shape.items()))


@pytest.mark.parametrize("change", [
    lambda rows: _first(rows, "project", layer="top")["values"].append({"key": _first(rows, "project", layer="top")["key"] + ".lack_food", "value": 1, "unit": "tusen", "what": "Tetter et hull", "rests_on": "judgement"}),
    lambda rows: _first(rows, "project").pop("against"),
    lambda rows: _first(rows, "need")["shape"].pop("responsible"),
    lambda rows: _first(rows, "need").update(laws=[]),
    lambda rows: _first(rows, "law").pop("proposed"),
    lambda rows: _first(rows, "plan")["shape"].update(code="g1:gull=0"),
    lambda rows: _first(rows, "project")["shape"].update(after="gull"),
    lambda rows: _first(rows, "need").update(known=[{"text": "Uten kilde", "links": []}]),
    lambda rows: rows.append(copy.deepcopy(rows[0])),
    lambda rows: rows[0]["shape"].pop("order"),
])
def test_a_row_that_lacks_what_the_page_must_say_is_named(change):
    assert simulator.floor_faults(ROWS) == [] and _wrong(change)


def test_a_row_without_its_mark_stops_the_build(tmp_path):
    lines = copy.deepcopy(DRAFTS)
    next(r for r in lines if r["kind"] == simulator.FLOOR).update(review_status="reviewed")
    assert failed(built(tmp_path, drafts=lines))


# --- the model -------------------------------------------------------------------------------------------------------------

def test_the_economy_on_top_never_closes_a_hole_in_the_floor(told):
    assert told["top"]["lacks"] == told["nothing"]["lacks"] and told["top"]["met"] == told["nothing"]["met"]
    assert told["top"]["each"] > told["nothing"]["each"] and told["top"]["left"] > told["nothing"]["left"]


def test_a_need_nobody_has_counted_is_never_called_met(told):
    assert set(told["half"]) | {n for n, _ in told["unknown"]} == UNCOUNTED and not any(ok for _, ok in told["unknown"])
    assert not UNCOUNTED & {n for _, _, end in told["plans"] for n in end["met"]}


def test_homes_need_plots_and_get_cheaper_with_one_approval(told):
    assert told["homes"]["lacks"]["home"] < told["no_plots"]["lacks"]["home"] < told["nothing"]["lacks"]["home"]
    assert told["rules"]["unit"] < told["homes"]["unit"] < told["nothing"]["unit"] < told["dearer"]["unit"] and told["dearer"]["food"] > told["homes"]["food"]


def test_small_communities_cost_money_and_spare_nobody_until_the_reader_says_so(told):
    assert told["village"]["lacks"] == told["homes"]["lacks"] and told["village"]["shared"] > 0 and told["village"]["left"] < told["homes"]["left"]
    assert told["village_alone"]["shared"] == pytest.approx(100 * told["village"]["shared"]), "a hundred of them share one workshop"
    assert told["village_eases"]["care"] < told["village"]["care"]


def test_every_assumption_is_used_and_a_missing_one_stops_the_model(told):
    assert told["idle"] == [] and "wage" in told["missing"] and told["unlucky"] is True


def test_a_plan_stands_in_an_address_and_only_a_readable_one_is_taken(told):
    assert told["back"] and told["bad"] == [None] * 6 and all(size for _, size, _ in told["plans"]) and all(s and "after" in s for s in told["after"])
    assert told["usable"][:3] == [{}, {}, None] and list(told["usable"][3]) == ["wage"] and told["usable"][4:] == [None, {"pod_trend": -2}], "an amount below zero is refused, and a price that rises is not"


def test_no_assumption_stands_in_the_page_or_the_model():
    """What the game takes for granted comes with the data, marked. The model holds the form alone."""
    keys = {v["key"] for r in ROWS for v in r["values"]}
    assert not [k for k in keys for source in (VIEW, MODEL) if re.search(rf"[{{,\s\"']{re.escape(k)}[\"']?\s*:\s*-?[\d.]", source)]
    assert "fetch(" not in VIEW + MODEL and "http" not in VIEW + MODEL


# --- the page ----------------------------------------------------------------------------------------------------------------

def test_the_page_opens_with_what_is_missing_and_what_must_be_decided(drawn):
    first = drawn["first"]
    assert first.index("ikke en prognose") < first.index("Mange mangler noe alt i dag.") < first.index("Dette må vi velge:") < first.index("Prøv et eksempel fra KI")
    assert "Spillet kaller dem derfor aldri sikret" in first


def test_both_sim_leads_link_to_the_projects_view_and_the_floor_note_keeps_it(drawn):
    floor, country = drawn["about"]
    assert floor == country == ["Portalen har også en mening"] * 3
    note, end = drawn["short"]
    assert "Portalen har også en mening om hvordan et demokrati kan ordnes." in note
    assert end == "Spillet, planen din og antakelsene står på siden."


def test_the_two_layers_stand_apart_and_are_never_added(drawn):
    assert "De to lagene legges aldri sammen til én poengsum." in drawn["all"] and "Gulvet i 2050" in drawn["all"] and "Økonomien oppå i 2050" in drawn["all"]
    assert drawn["nav"] and drawn["other"] == [href for href, _ in drawn["nav"]] and sum(bool(now) for _, now in drawn["nav"]) == 1


def test_results_say_they_rest_on_guesses_and_measured_figures_stand_alone(drawn):
    assert all(ok for _, ok in drawn["marked"]), drawn["marked"]
    known = [heads for heads, _ in drawn["tables"] if "Målt" in heads]
    assert ["Behov", "Målt", "Det loven sier", "Ansvar"] in known and "Forslag fra KI" in drawn["plan"][1] and "Ikke validert" in drawn["plan"][1] and "Claude Opus 5.6" in drawn["plan"][1]


def test_measured_figures_and_ais_reading_of_the_law_stand_under_their_own_marks(drawn):
    counted, forecast, unknown = drawn["today"]
    assert "Fra kilden" in counted[0] and counted[1] == 3 and "KI-antakelser" not in counted[0] and "Regnet ut av modellen" in forecast[0] and "Regnet ut" not in unknown[0]
    assert len(drawn["law"]) == 13 and all(line.startswith("KI leser loven slik") and "Ikke validert" in line for line in drawn["law"])
    assert "har lav inntekt" in drawn["money"] and "mangler" not in drawn["money"]


def test_every_assumption_can_be_seen_and_changed(drawn):
    assert sorted(drawn["fields"]) == sorted(v["key"] for r in ROWS for v in r["values"])
    assert all("Antakelse foreslått av KI" in g and "Ikke validert" in g and "Claude Opus 5.6" in g for g in drawn["groups"])
    before, after, address, said, field = drawn["trend"]
    assert before != after and "a:" in address and "pod_trend=-2" in address and said and field == "-2" and drawn["refused"] == "-2"


def test_choices_are_kept_in_the_address_and_a_broken_one_is_said(drawn):
    assert drawn["plan"][0].startswith("#simnorge/gulvet/g1:") and "pod1=0" in drawn["chosen"] and drawn["next"] == ["2030", "true"]
    assert drawn["kept"][0] == drawn["kept"][1] and drawn["kept"][2] == "-2" and "ikke en plan vi kan lese" in drawn["bad"]


def test_the_page_fits_phone_tablet_and_desk(drawn):
    assert drawn["wide"] == [0] * 5 and all(url.startswith("https://") and "claude.ai" not in url for url in drawn["outside"])
