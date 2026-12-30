"""Plain text first (issue #1330). A tool that reads only the first few thousand bytes of a page learns what the site is and where its plain pages
and data are, and the page's own style is a file named by what is in it. A reader in a browser never sees the page without its style."""

from __future__ import annotations

import functools
import json
import re
import shutil
import subprocess
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from ogl_publish import english, plainpages, portal

from node_script import run_node
from test_portal_layout import Quiet

ROOT = Path(__file__).resolve().parents[1]
PORTAL, TWIN = ROOT / "site" / "portal", ROOT / "site" / "tvilling"
FIRST = 4000  # bytes: what the issue asks of the front page and of /tvilling/


def _twin(language: str = "nb") -> tuple[str, dict[str, str]]:
    page, files = portal.split(TWIN / "src", english.change(TWIN)) if language == "en" else portal.served(TWIN)
    made = english.read(TWIN)
    return plainpages.front_of_twin(page, language, (made["generated_by"], made["generated_on"]) if language == "en" else None), files


def _pages() -> dict[str, tuple[str, dict[str, str]]]:
    front, files = portal.served(PORTAL)
    return {"/": (plainpages.front(front), files), "/tvilling/": _twin(), "/tvilling/en.html": _twin("en")}


@pytest.mark.parametrize("address", ["/", "/tvilling/", "/tvilling/en.html"])
def test_the_intro_and_its_links_come_first_and_no_large_style_is_inline(address: str):
    page, files = _pages()[address]
    head = page.encode("utf-8")[:FIRST].decode("utf-8", "ignore")
    up = "" if address == "/" else "../"
    for href in ("les/index.html", "llms.txt", "data/build.json", "data/documents.json"):
        assert f'<a href="{up}{href}">' in head, href
    assert re.search(r"<body>\n<div id=\"plain-front\"", page), "the intro is the first thing in <body>"
    said = plainpages.INTRO["en" if address.endswith("en.html") else "nb"]["what"]
    assert said in head and ("Et privat initiativ, ikke en offentlig tjeneste." in said or "A private initiative, not a public service." in said)
    assert max(len(block) for block in re.findall(r"<style>(.*?)</style>", page, re.S)) < 1000
    own = re.findall(r'<link rel="stylesheet" id="page-style" href="(parts/page-[0-9a-f]{10}\.css)"', page)
    assert len(own) == 1 and files[own[0]].endswith(portal.SHOWN)


def test_the_english_page_has_the_same_style_and_says_its_intro_in_english():
    (nb, nb_files), (en, en_files) = _twin(), _twin("en")
    style = lambda page: re.search(r'href="(parts/page-[^"]+)"', page)[1]  # noqa: E731
    assert style(nb) == style(en) and nb_files[style(nb)] == en_files[style(en)]
    assert plainpages.INTRO["en"]["what"] in en and plainpages.INTRO["nb"]["what"] not in en and "kommuner" not in plainpages.INTRO["en"]["what"]
    made = english.read(TWIN)   # what AI translated says so where it stands, with the model and the day, for the page's own warning is not seen with the intro
    intro = en[en.index('<div id="plain-front">'):en.index("</div>", en.index('<div id="plain-front">'))]
    assert "unofficial translation by AI. Not validated." in intro and made["generated_by"] in intro and plainpages.day(made["generated_on"]) in intro
    assert "translation by AI" not in nb[nb.index('<div id="plain-front">'):nb.index("</div>", nb.index('<div id="plain-front">'))]


def test_the_name_of_the_style_follows_what_is_in_it(tmp_path: Path):
    """An old file is never kept with a new page: a change to the style is a new name, and the same style the same name."""
    def made(style: str) -> tuple[str, dict[str, str]]:
        (tmp_path / "page.html").write_text("<head>\n<style>\n<!-- include: a.css -->\n</style>\n</head>\n<body>\n</body>\n", "utf-8")
        (tmp_path / "a.css").write_text(style, "utf-8")
        return portal.split(tmp_path)

    page, files = made("p { color: red }\n")
    again, same = made("p { color: red }\n")
    other, changed = made("p { color: blue }\n")
    assert page == again and files == same and list(files) != list(changed)
    name = re.fullmatch(r"parts/page-([0-9a-f]{10})\.css", next(iter(files)))
    assert name and files[name[0]] == "p { color: red }\n" + portal.SHOWN and "<style>\n<!--" not in page and portal.GUARD.replace("HREF", name[0]) in page
    assert portal.join(tmp_path) == "<head>\n<style>\np { color: blue }\n</style>\n</head>\n<body>\n</body>\n"   # the page made whole, for reader.js, keeps it inline


def test_a_plain_page_opens_with_the_intro(tmp_path: Path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "build.json").write_text(json.dumps({"build": {}, "provenance": {}, "caveats_nb": {}}), "utf-8")
    pages = plainpages._Pages(tmp_path)
    pages.write("kommune/0301.html", "Oslo", ["<p>x</p>"])
    text = (tmp_path / "les" / "kommune" / "0301.html").read_text("utf-8")
    first = text[text.index("<body>") + 6:].split("\n")[1]
    assert first.startswith("<p>Forvaltningstvilling Norge er en åpen kunnskapsgraf") and "Et privat initiativ, ikke en offentlig tjeneste." in first
    assert '<a href="../index.html">' in first and '<a href="../../llms.txt">' in first and '<a href="../../data/build.json">' in first


def test_the_sitemap_names_what_came_after_the_plain_pages(tmp_path: Path):
    plainpages.add_to_sitemap(tmp_path, ["llms.txt"])   # no sitemap without an address: nothing is written
    assert not (tmp_path / "sitemap.xml").exists()
    (tmp_path / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset>\n<url><loc>https://example.org/</loc></url>\n</urlset>\n', "utf-8")
    plainpages.add_to_sitemap(tmp_path, ["llms.txt", "tvilling/"])
    assert re.findall(r"<loc>(.*?)</loc>", (tmp_path / "sitemap.xml").read_text("utf-8")) == ["https://example.org/", "https://example.org/llms.txt", "https://example.org/tvilling/"]


LOOK = """
const { chromium } = require("playwright");
(async () => {
  const browser = await chromium.launch(), said = {};
  const shown = page => page.evaluate(() => ({ body: getComputedStyle(document.body).visibility, intro: getComputedStyle(document.getElementById("plain-front")).display,
    app: getComputedStyle(document.getElementById("app")).display, styled: getComputedStyle(document.body).margin === "0px", words: document.body.innerText }));
  const open = async (name, style, options = {}) => {
    const page = await browser.newPage({ viewport: { width: 390, height: 800 }, ...options });
    await page.route(/\/parts\/page-[0-9a-f]+\.css/, style);
    await page.goto(process.argv[2], { waitUntil: "commit" });
    return page;
  };
  // the style comes late: until it has come, nothing is seen
  let release; const late = new Promise(r => { release = r; });
  let page = await open("late", async route => { await late; await route.continue(); });
  await page.waitForSelector("#plain-front", { state: "attached" }); await page.waitForTimeout(800);
  said.before = await shown(page); release(); await page.waitForFunction(() => getComputedStyle(document.body).visibility === "visible"); said.after = await shown(page); await page.close();
  // the style never comes: it is asked for twice, and then only the intro is shown, with the line that says why
  let asked = 0;
  page = await open("lost", route => { asked++; return route.abort(); });
  await page.waitForFunction(() => document.documentElement.classList.contains("bare"), null, { timeout: 5000 }); said.lost = { ...(await shown(page)), asked }; await page.close();
  // the style is never answered, and the second comes late: the intro alone until then, and the whole page when it has come
  let silent = 0;
  page = await open("silent", async route => { if (silent++ === 0) return; await new Promise(r => setTimeout(r, WAIT + 2500)); await route.continue(); });
  await page.waitForFunction(() => document.documentElement.classList.contains("bare"), null, { timeout: 3 * WAIT });
  said.silent = { ...(await shown(page)), asked: silent };
  await page.waitForFunction(() => !document.documentElement.classList.contains("bare"), null, { timeout: 2 * WAIT }); said.came = await shown(page); await page.close();
  // without scripts: the intro only, and the line that the app says too stands once
  page = await open("plain", route => route.continue(), { javaScriptEnabled: false });
  await page.waitForLoadState("load"); said.plain = await shown(page); await page.close();
  console.log(JSON.stringify(said));
  await browser.close();
})();
"""


def test_the_page_is_never_seen_without_its_style(tmp_path: Path):
    node = shutil.which("node")
    if not node or run_node("require('playwright')", cwd=tmp_path).returncode:
        pytest.skip("Playwright is not here")
    page, files = _twin()
    (tmp_path / "index.html").write_text(page, "utf-8")
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text(text, "utf-8")
    (tmp_path / "look.js").write_text(LOOK.replace("WAIT", str(portal.STYLE_WAIT)), "utf-8")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(tmp_path)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([node, str(tmp_path / "look.js"), f"http://127.0.0.1:{server.server_port}/"], capture_output=True, text=True, timeout=180)
    finally:
        server.shutdown()
        server.server_close()
    assert done.returncode == 0, done.stderr[-1500:]
    said = json.loads(done.stdout)
    assert said["before"]["body"] == "hidden" and said["before"]["intro"] == "none", said["before"]
    assert said["after"]["body"] == "visible" and said["after"]["styled"] and said["after"]["intro"] == "none", said["after"]
    lost = said["lost"]
    assert lost["asked"] == 2 and lost["body"] == "visible" and lost["intro"] == "block" and lost["app"] == "none", lost
    assert plainpages.INTRO["nb"]["lost"] in lost["words"] and "Henter dataene" not in lost["words"]
    silent, came = said["silent"], said["came"]   # an answer that never comes is the same loss as an error (UI session on PR 1368)
    assert silent["asked"] == 2 and silent["body"] == "visible" and silent["intro"] == "block" and silent["app"] == "none", silent
    assert came["body"] == "visible" and came["styled"] and came["intro"] == "none", came   # the page whole again; its app has no data in this test
    plain = said["plain"]
    assert plain["intro"] == "block" and plain["app"] == "none" and plain["styled"], plain
    assert plain["words"].lower().count("privat initiativ, ikke en offentlig tjeneste") == 1 and plainpages.INTRO["nb"]["lost"] not in plain["words"], plain["words"]


FRONT_LOOK = """
const { chromium } = require("playwright");
(async () => {
  const browser = await chromium.launch(), said = {};
  for (const [name, style] of [["came", route => route.continue()], ["lost", route => route.abort()]]) {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await page.route(/\/parts\/page-[0-9a-f]+\.css/, style);
    await page.route("**/data/**", route => route.abort());   // no build here: the page says so in its own view, which is not what is looked at
    await page.goto(process.argv[2] + "#om-prosjektet");
    await page.waitForTimeout(2000);
    said[name] = await page.evaluate(() => ({ bare: document.documentElement.classList.contains("bare"), intro: !!document.getElementById("plain-front"),
      shown: document.getElementById("plain-front") ? getComputedStyle(document.getElementById("plain-front")).display : null, top: getComputedStyle(document.querySelector("header.top")).display }));
    await page.close();
  }
  console.log(JSON.stringify(said));
  await browser.close();
})();
"""


def test_the_front_page_takes_its_intro_away_only_when_its_style_has_come(tmp_path: Path):
    """As before, the portal's script takes the intro away, so that no heading of it is found among the page's own (core.js). If the style did not come, it is kept, to be shown alone."""
    node = shutil.which("node")
    if not node or run_node("require('playwright')", cwd=tmp_path).returncode:
        pytest.skip("Playwright is not here")
    page, files = _pages()["/"]
    (tmp_path / "index.html").write_text(page, "utf-8")
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text(text, "utf-8")
    (tmp_path / "look.js").write_text(FRONT_LOOK, "utf-8")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(tmp_path)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([node, str(tmp_path / "look.js"), f"http://127.0.0.1:{server.server_port}/"], capture_output=True, text=True, timeout=120)
    finally:
        server.shutdown()
        server.server_close()
    assert done.returncode == 0, done.stderr[-1500:]
    said = json.loads(done.stdout)
    assert not said["came"]["bare"] and not said["came"]["intro"] and said["came"]["top"] != "none", said
    assert said["lost"] == {"bare": True, "intro": True, "shown": "block", "top": "none"}, said
