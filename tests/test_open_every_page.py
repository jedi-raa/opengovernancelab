"""tests/open_every_page.mjs opens the pages after a publish. It must find the pages, and must not call a broken one fine."""

from __future__ import annotations

import functools
import shutil
import subprocess
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from test_portal_layout import Quiet

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tests" / "open_every_page.mjs"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is needed")


def run(*arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run([NODE, str(SCRIPT), *arguments], capture_output=True, text=True, timeout=300)


def test_the_addresses_come_from_the_page_itself():
    pages = run("--list").stdout.split("\n")
    assert len(pages) > 50 and {"", "kommune", "arbeidsbenk/innbygger", "simnorge/gulvet"} <= set(pages)
    assert {"tvilling/#tvillingen", "tvilling/#lover", "tvilling/#departement", "tvilling/#simnorge"} <= set(pages) and sum(p.startswith("tvilling/") for p in pages) >= 11


def test_a_page_that_throws_or_says_it_failed_is_reported(tmp_path):
    if subprocess.run([NODE, "-e", "require('playwright')"], cwd=SCRIPT.parent, capture_output=True).returncode:
        pytest.skip("Playwright is not here")
    (tmp_path / "index.html").write_text("""<!DOCTYPE html><meta charset="utf-8"><main id="view"></main><script>
      const at = location.hash.slice(1), said = { kommune: "Det gikk ikke", simnorge: "Vi fikk ikke hentet siden" }[at] || "En side";
      document.getElementById("view").append(Object.assign(document.createElement("h1"), { textContent: said }));
      if (at === "arbeidsbenk/innbygger") throw new Error("no recipients");
    </script>""", encoding="utf-8")
    (tmp_path / "tvilling").mkdir()
    (tmp_path / "tvilling" / "index.html").write_text("""<!DOCTYPE html><meta charset="utf-8"><body style="margin:0"><div id="load">Henter</div><h1 id="ttl">En flate</h1><p id="p"></p><script>
      const at = location.hash.slice(1), p = document.getElementById("p");
      if (at === "lover") document.getElementById("load").textContent = "Dataene kom ikke fram. Last siden på nytt."; else document.getElementById("load").remove();
      if (at === "feil") p.innerHTML = '<span class="kig"><b>KI</b><small hidden>Laget av KI</small></span> et forslag';
      if (at === "lovlab") p.innerHTML = '<span class="kig"><b>KI</b><small>Laget av KI</small></span> et forslag';
      if (at === "kommune") { p.textContent = "Et bredt bilde"; p.style.width = "500px"; }
      if (at === "skjemaer") location.hash = "tvillingen";
      if (at === "tjenester") document.getElementById("ttl").textContent = "";
      if (at === "simnorge") throw new Error("no model");
    </script>""", encoding="utf-8")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(tmp_path)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = run(f"http://127.0.0.1:{server.server_port}/")
    finally:
        server.shutdown()
        server.server_close()
    assert done.returncode == 1 and "14 failed" in done.stdout, done.stdout + done.stderr
    for page, words in (("#kommune\n", "Det gikk ikke"), ("#simnorge\n", "Vi fikk ikke hentet siden"), ("#arbeidsbenk/innbygger\n", "no recipients"),
                        ("tvilling/#lover at 375 px\n", "Dataene kom ikke fram"), ("tvilling/#feil at 1920 px\n", "no words beside it"), ("tvilling/#kommune at 375 px\n", "125 px wider"),
                        ("tvilling/#skjemaer at 375 px\n", "front page is shown"), ("tvilling/#tjenester at 375 px\n", "no heading"), ("tvilling/#simnorge at 1920 px\n", "no model")):
        assert page in done.stdout and words in done.stdout
