"""Faults from a keyboard and accessibility sweep (issue #978): the skip link, the header over a focused element, a status
that is there before it has something to say, motion that stops when less motion is asked for or a button is pressed, bars
that can be seen, headings in order, a new area that is said, and a ticker that is one stop for the keyboard.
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

from portal_no_build import READER

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
CSS = (SRC / "styles.css").read_text("utf-8")
CHROME = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "chrome"))), None)

# No build: the check of the links, which the first view waits for, finds nothing; every other request waits, so a view stands
# at "Henter …" under its own address.
WAITING = """<script>const api = path => path.includes("link") ? Promise.reject(new Error("no build here")) : new Promise(() => {});</script>"""
RUN = """
<!doctype html><meta charset="utf-8"><pre id="out"></pre><script>
const wait = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const frame = document.createElement("iframe"); frame.style.cssText = "width:1920px;height:900px;border:0"; frame.src = "index.html#lovendringer"; document.body.append(frame);
  await new Promise(r => frame.addEventListener("load", r)); await wait(300);
  const d = frame.contentDocument, w = frame.contentWindow, view = d.getElementById("view"), link = d.querySelector("a.skip");
  const before = view.textContent; link.focus(); link.click(); await wait(300);
  const out = { hash: w.location.hash, focus: d.activeElement.id, same: view.textContent === before, words: before,
    padding: parseFloat(w.getComputedStyle(d.documentElement).scrollPaddingTop), header: d.querySelector("aside.stage").getBoundingClientRect().height + d.querySelector("header.top").getBoundingClientRect().height };
  document.getElementById("out").textContent = JSON.stringify(out);
})();
</script>
"""


def _in_chrome(tmp: Path, reader: str, run: str) -> dict:
    if CHROME is None:
        if os.environ.get("CI"):
            pytest.fail("Chrome or Chromium is needed to press what is on the page")
        pytest.skip("Chrome or Chromium is needed to press what is on the page")
    (tmp / "index.html").write_text(join(SRC).replace(READER, reader), "utf-8")
    (tmp / "run.html").write_text(run, "utf-8")
    done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--allow-file-access-from-files", "--window-size=2000,1200", f"--user-data-dir={tmp / 'profile'}",
                           "--virtual-time-budget=30000", "--dump-dom", (tmp / "run.html").as_uri()], capture_output=True, text=True, timeout=120)
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    return json.loads(found.group(1).replace("&quot;", '"').replace("&amp;", "&"))


@pytest.fixture(scope="module")
def seen(tmp_path_factory) -> dict:
    return _in_chrome(tmp_path_factory.mktemp("access"), WAITING, RUN)


def test_the_skip_link_leads_to_the_content_of_the_view_the_reader_is_on(seen: dict):
    assert seen["hash"] == "#lovendringer" and seen["focus"] == "view" and seen["same"] and "Henter" in seen["words"]


def test_a_focused_element_stands_clear_of_the_header_that_stays_at_the_top(seen: dict):
    assert seen["padding"] >= seen["header"] > 0


def test_the_twins_status_is_in_the_page_on_a_phone_before_it_has_something_to_say():
    # A status that is not shown when its words arrive may not be read out, so it is hidden from the eye only.
    rule = re.search(r"#xp #xp-chosen:not\(\.on\)\{([^}]*)\}", (SRC / "explore.css").read_text("utf-8")).group(1)
    assert "display:none" not in rule and "clip-path:inset(50%)" in rule


def test_the_front_pyramid_stops_when_less_motion_is_chosen_while_the_page_is_open():
    js = (SRC / "front_pyramid.js").read_text("utf-8")
    assert 'calm.addEventListener("change", settle)' in js and 'calm.removeEventListener("change", settle)' in js and "moving = !calm.matches" in js


def test_the_bars_of_earlier_years_and_the_empty_figures_are_seen_on_the_page():
    outlook = (SRC / "outlook.js").read_text("utf-8")
    assert 'fill: r === last ? "var(--ridge)" : "var(--ghost)" })' in outlook   # no opacity: the colour as it is
    assert 'person(x, h + 2, h, "var(--bg)", { stroke: "var(--ghost)"' in outlook

    def light(colour: str) -> float:
        parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        return sum(w * (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for w, c in zip((0.2126, 0.7152, 0.0722), parts))

    pairs = list(zip(re.findall(r"(?<![a-z0-9-])--bg:(#[0-9a-f]{6})", CSS), re.findall(r"--ghost:(#[0-9a-f]{6})", CSS)))
    assert len(pairs) == 3   # light, dark by the system, dark by the reader's choice
    for bg, ghost in pairs:
        low, high = sorted((light(bg), light(ghost)))
        assert (high + 0.05) / (low + 0.05) >= 3, (bg, ghost)   # WCAG 1.4.11


# A small build of the test's own, for the ticker and the front pyramid: two changes, and one law with one regulation under it.
EXPLORE = {"build": {"law_data_as_of": {}}, "data": {"nodes": [{"id": f"d{i}", "name": f"Lov {i}", "t": "law", "doc": f"d{i}"} for i in range(3)], "edges": [],
                                                     "news": [{"doc": f"d{i}", "act": "", "in_force": "2026-12-01"} for i in range(3)]}}
MADE = """<script>const api = path => path === "/explore" ? Promise.resolve(EXPLORE) : path === "/pyramid-picture" ? Promise.resolve({ data: {} }) : path.includes("link") ? Promise.reject(new Error("no build here")) : new Promise(() => {});</script>"""
PRESS = """
<!doctype html><meta charset="utf-8"><pre id="out"></pre><script>
const wait = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const out = {};
  try {
  const frame = document.createElement("iframe"); frame.style.cssText = "width:1920px;height:900px;border:0"; frame.src = "index.html"; document.body.append(frame);
  await new Promise(r => frame.addEventListener("load", r)); await wait(500);
  const d = frame.contentDocument, w = frame.contentWindow, said = () => d.getElementById("area-said").textContent, h1 = () => d.querySelector("#view h1").textContent;
  // a page that is only dumped is never painted, so the picture is told that it is in sight
  w.eval(`window.IntersectionObserver = class { constructor(seen) { this.seen = seen; } observe() { this.seen([{ isIntersecting: true }]); } disconnect() {} }; window.requestIdleCallback = run => setTimeout(run, 0);`);
  w.eval(`pyramidShape.picture = () => ({
    nodes: [{ i: 0, t: "law", name: "Lov", layer: 0, angle: 0, x: 0, y: 1, z: 0 }, ...[1, 2, 3, 4, 5].map(i => ({ i, t: "forskrift", name: "Forskrift " + i, m: [i % 3], layer: 1, angle: i, x: .5, y: 0, z: .5 }))],
    up: [[], [0], [0], [0], [0], [0]], down: [[1, 2, 3, 4, 5], [], [], [], [], []], folds: [{ at: 0, from: 0, to: 1 }], corner: () => ({ x: 0, y: 0, z: 0 }), BANDS: [[0, 1], [1, 2]], colours: ["--accent", "--reg"], sources: [] });`);
  d.getElementById("view").prepend(w.eval("frontPyramid.part()")); await wait(5000);
  const button = d.querySelector(".fpyr .motion"), words = () => button.textContent;
  out.motion = [words(), !button.hidden]; button.click(); out.motion.push(words()); button.click(); out.motion.push(words());
  d.getElementById("rolle-utreder").click(); await wait(500); out.card = [said(), h1()];
  w.location.hash = "lover"; await wait(500); d.getElementById("vis-som").click(); d.querySelector('#rolle-meny [data-role="jurist"]').click(); await wait(500); out.menu = [said(), h1()];
  w.location.hash = "utforsk"; await wait(1500);
  const tick = d.getElementById("xp-tick"), items = () => [...tick.querySelectorAll("button")], stops = () => items().flatMap((b, i) => b.tabIndex === 0 ? [i] : []);
  const press = key => { d.activeElement.dispatchEvent(new w.KeyboardEvent("keydown", { key, bubbles: true, cancelable: true })); return [items().indexOf(d.activeElement), ...stops()]; };
  out.stops = [items().length, ...stops()]; items()[0].focus();
  out.keys = ["ArrowRight", "ArrowRight", "ArrowRight", "ArrowLeft", "Home", "End"].map(press);
  const stop = d.getElementById("xp-motion"), state = () => [stop.textContent, !stop.hidden, tick.classList.contains("stopped")];
  out.ticker = [state()]; stop.click(); out.ticker.push(state()); stop.click(); out.ticker.push(state());
  } catch (error) { out.error = String(error.stack || error); }
  document.getElementById("out").textContent = JSON.stringify(out);
})();
</script>
"""


@pytest.fixture(scope="module")
def pressed(tmp_path_factory) -> dict:
    out = _in_chrome(tmp_path_factory.mktemp("press"), MADE.replace("EXPLORE)", json.dumps(EXPLORE) + ")"), PRESS)
    assert "error" not in out, out["error"]
    return out


def test_a_button_with_words_stops_and_starts_the_front_pyramid(pressed: dict):
    assert pressed["motion"] == ["Stopp bevegelsen", True, "Start bevegelsen", "Stopp bevegelsen"]   # WCAG 2.2.2


def test_a_new_area_is_said_with_the_new_heading(pressed: dict):
    for said, heading in (pressed["card"], pressed["menu"]):
        assert said == heading != ""
    assert pressed["card"] != pressed["menu"]


def test_the_twins_ticker_is_one_stop_and_the_arrows_go_from_change_to_change(pressed: dict):
    assert pressed["stops"] == [6, 0]   # three changes, and the three copies that only fill the running strip
    assert pressed["keys"] == [[1, 1], [2, 2], [0, 0], [2, 2], [0, 0], [2, 2]]   # [where the keyboard is, the one stop]


def test_the_headings_on_a_ministry_page_skip_no_level():
    js = (SRC / "ministry.js").read_text("utf-8")
    assert 'el("h4"' not in js and 'el("h3", {}, "Dette fant Riksrevisjonen")' in js   # they stand under the part's h2
    assert 'closest("[role=toolbar]")' in (ROOT / "scripts" / "accessibility_check.mjs").read_text("utf-8")   # one stop is no fault there


def test_a_button_with_words_stops_and_starts_the_twins_ticker(pressed: dict):
    assert pressed["ticker"] == [["Stopp bevegelsen", True, False], ["Start bevegelsen", True, True], ["Stopp bevegelsen", True, False]]   # WCAG 2.2.2
    css = (SRC / "explore.css").read_text("utf-8")
    assert "#xp .tick.stopped div{animation-play-state:paused}" in css
    # with less motion asked for the ticker stands still, and there is nothing for the button to do
    assert re.search(r"@media\(prefers-reduced-motion:reduce\)\{#xp \.tick div\{animation:none\}.*#xp \.news #xp-motion\{display:none\}\}", css)
