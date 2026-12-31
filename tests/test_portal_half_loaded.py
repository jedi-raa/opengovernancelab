"""A page whose reader.js did not arrive says so in plain Norwegian and offers a new load (issue #909).

The page is joined as published and opened in Chrome from a folder where reader.js is missing, or cut off in the middle. No network.
"""

from __future__ import annotations

import html
import json
import os
import re
import subprocess
from pathlib import Path

import pytest

from ogl_publish.portal import join

from test_portal_layout import CHROME

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
SENTENCE = "Siden ble ikke lastet helt. Last siden på nytt."
ADDRESSES = ["", "#section/x", "#utforsk", "#feedback", "#search/alt/barnehage"]

RUN = """<!doctype html><meta charset="utf-8"><pre id="out"></pre>
<script>
const wait = ms => new Promise(done => setTimeout(done, ms));
async function at(address) {
  const frame = document.createElement("iframe"); frame.style.width = "375px"; frame.style.height = "800px"; document.body.append(frame);
  frame.src = "index.html" + address; await wait(1500);
  let w = frame.contentWindow; const view = w.document.getElementById("view"), button = view.querySelector("button");
  const out = { words: view.textContent, alert: (view.querySelector("[role=alert]") || {}).textContent || "", button: button ? button.textContent : "", again: false };
  if (button) { w.before = true; button.click(); await wait(1500); w = frame.contentWindow; out.again = !w.before && w.document.getElementById("view").textContent === out.words; }
  frame.remove(); return out;
}
(async () => {
  const out = {}; for (const address of ADDRESSES) out[address] = await at(address);
  document.getElementById("out").textContent = JSON.stringify(out);
})();
</script>
"""


@pytest.fixture(scope="module", params=["missing", "cut off"])
def seen(request, tmp_path_factory) -> dict:
    if CHROME is None:
        if os.environ.get("CI"):
            pytest.fail("Chrome or Chromium is needed to use the page")
        pytest.skip("Chrome or Chromium is needed to use the page")
    tmp = tmp_path_factory.mktemp("half")
    (tmp / "index.html").write_text(join(SRC), "utf-8")
    if request.param == "cut off":
        whole = (SRC.parent / "reader.js").read_text("utf-8")
        start = whole.index("async function api(")
        (tmp / "reader.js").write_text(whole[:start + 30], "utf-8")
    (tmp / "run.html").write_text(RUN.replace("ADDRESSES", json.dumps(ADDRESSES)), "utf-8")
    done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--allow-file-access-from-files", f"--user-data-dir={tmp / 'profile'}",
                           "--virtual-time-budget=60000", "--dump-dom", (tmp / "run.html").as_uri()], capture_output=True, text=True, timeout=120)
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    return json.loads(html.unescape(found.group(1)))


@pytest.mark.parametrize("address", ADDRESSES)
def test_the_page_says_that_it_was_not_loaded_whole_and_shows_no_raw_error(seen: dict, address: str):
    shown = seen[address]
    assert shown["alert"] == SENTENCE
    assert "not defined" not in shown["words"] and "api" not in shown["words"].split()


@pytest.mark.parametrize("address", ADDRESSES)
def test_the_button_loads_the_page_again(seen: dict, address: str):
    assert seen[address]["button"] == "Last siden på nytt" and seen[address]["again"]
