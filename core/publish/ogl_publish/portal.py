"""The portal page, joined from its parts (issue #179).

The portal's source is a few files under ``site/portal/src/``: ``page.html`` holds the page itself, and each line
``<!-- include: NAME -->`` in it stands for the whole of ``src/NAME``. Joining them gives the one page that is served
and published, ``index.html``, with no script or style from another site. The parts exist only so that a change
touches one smaller file. The page in ``site/tvilling/src/`` is joined the same way. There ``<!-- include: portal/NAME -->`` stands for a
part of the portal, so that what both pages use is one file (issue #1153).

Some parts are large and few readers open them: the Twin, SIM Norge, the bench in Lovlab and the workbenches. They stand between
``<!-- later: NAME -->`` and ``<!-- later ends -->`` in ``page.html`` (issue #1072). ``split`` gives the page without them and each as a
file under ``parts/``, which the page fetches when it is opened (``fetchPart`` in ``core.js``); this is what is served and published.
``join`` and ``page`` give the page whole, in one file that needs no other but ``reader.js``.

The page's own style, what stands in its ``<style>`` block when the parts that come later are out, is a file of its own too (issue #1330): ``parts/page-<mark>.css``,
named by what is in it, so that a page never gets the style of another. Then the first readable words come early, for a tool that reads the first few
thousand bytes and stops. A small guard (``GUARD``) keeps the page from being seen without its style: where scripts run, the page stays hidden until
the file has come (its last line shows it), the file is asked for once more if it does not come, and if it still does not, the plain intro
(``plain-front``, written by ``plainpages``) is all that is shown, with a line that says why.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from pathlib import Path

PARTS = "parts"  # the folder of the parts that come later
INCLUDE = re.compile(r"^<!-- include: ((?:portal/)?[A-Za-z0-9_-]+\.(?:css|js)) -->\n", re.M)
LATER = re.compile(r"^<!-- later: ([a-z]+) -->\n(.*?)^<!-- later ends -->\n", re.M | re.S)
LATER_MARK = re.compile(r"^<!-- later(?:: [a-z]+| ends) -->\n", re.M)
Change = Callable[[str, str], str]  # (the name of a part, its text) -> its text, for a page in another language
LATER_LIST = "const LATER = {};\n"  # in core.js: where the page keeps the names of the files
OWN_STYLE = re.compile(r"^<style>\n(.*?)^</style>\n", re.M | re.S)  # the first block of style on lines of their own: the page's own
OWN = "page"  # the name of the file of the page's own style, beside the parts that come later
SHOWN = "\n.styling body { visibility: visible }\n"  # the file's last line: the page is shown when the style is there
# Hidden until the style has come, where scripts run; without scripts the browser itself waits for the style in the head. A file that fails, or
# is not answered within STYLE_WAIT ms, is asked for once more, as fetchPart does for the parts; until it is taken away, the link in the head holds
# back the page's scripts too. If the second does not come either, the page shows only its plain intro, #plain-front, and says why ("bare");
# should it come late after all, the page is shown whole. The timer is set before the link, since a script after it waits for the style. The second
# is asked for at an address of its own ("?again"), for a browser would else wait on the first, which may never be answered.
STYLE_WAIT = 8000
GUARD = ('<script>var pageStyle=function(h){h.classList.add("styling");'
         'function lost(l){if(!l.isConnected)return;l.remove();if(l.dataset.again)return h.classList.add("bare");'
         'setTimeout(function(){var n=l.cloneNode();n.dataset.again=1;n.href+="?again";n.onload=function(){h.classList.remove("bare")};document.head.append(n);'
         'setTimeout(function(){if(!n.sheet)h.classList.add("bare")},WAIT)},400)}'
         'setTimeout(function(){var l=document.getElementById("page-style");if(l&&!l.sheet)lost(l)},WAIT);return lost}(document.documentElement)</script>\n'
         "<style>.styling body{visibility:hidden}.bare body{visibility:visible;font:1rem/1.5 system-ui,sans-serif;padding:0 1rem}.bare body>:not(#plain-front){display:none}html.bare #plain-front{display:block}"
         ".if-bare{display:none}html.bare .if-bare{display:block}</style>\n"
         '<link rel="stylesheet" id="page-style" href="HREF" onerror="pageStyle(this)">\n').replace("WAIT", str(STYLE_WAIT))



def join(src: Path, change: Change | None = None) -> str:
    """The page made from ``src/page.html`` and the parts it names. A part named twice, or missing, is an error."""
    return LATER_MARK.sub("", _included(src, change))


def split(src: Path, change: Change | None = None) -> tuple[str, dict[str, str]]:
    """The page without the parts that come later, and those parts as files: ``{"parts/sim-1a2b3c4d5e.js": text}``."""
    joined, texts = _included(src, change), {}
    names: dict[str, list[str]] = {}
    # A line of its own begins the style of the page, and another the script: what stands before the script is style.
    script = joined.index("<script>") if "<script>" in joined else len(joined)
    for block in LATER.finditer(joined):
        texts.setdefault((block[1], "css" if block.start() < script else "js"), []).append(block[2])
    files: dict[str, str] = {}
    for (name, kind), some in texts.items():
        text = ('"use strict";\n' if kind == "js" else "") + "".join(some)
        path = f"{PARTS}/{name}-{hashlib.sha256(text.encode()).hexdigest()[:10]}.{kind}"
        files[path] = text
        names.setdefault(name, []).append(path)
    page = LATER.sub("", joined)
    if LATER_MARK.search(page):
        raise ValueError("a line that says what comes later is without its other half in page.html")
    own = OWN_STYLE.search(page)
    if own and own[1].strip():
        text = own[1] + SHOWN
        path = f"{PARTS}/{OWN}-{hashlib.sha256(text.encode()).hexdigest()[:10]}.css"
        files[path] = text
        page = page[:own.start()] + GUARD.replace("HREF", path) + page[own.end():]
    if names:  # the parts that come later; the page's own style is asked for in its head
        if page.count(LATER_LIST) != 1:
            raise ValueError("the page has no single place for the names of the parts that come later")
        page = page.replace(LATER_LIST, LATER_LIST.replace("{}", json.dumps(names)))
    return page, files


def _included(src: Path, change: Change | None = None) -> str:
    """``src/page.html`` with each part in the place of its line."""
    page = (src / "page.html").read_text("utf-8")
    if change:
        page = change("page.html", page)
    seen: set[str] = set()

    def part(match: re.Match[str]) -> str:
        name = match.group(1)
        if name in seen:
            raise ValueError(f"portal part {name} is included twice")
        seen.add(name)
        text = (src.parents[1] / "portal" / "src" / name[7:] if name.startswith("portal/") else src / name).read_text("utf-8")
        if change:
            text = change(name, text)
        return text if text.endswith("\n") else text + "\n"

    joined = INCLUDE.sub(part, page)
    unused = sorted(p.name for p in src.iterdir() if p.is_file() and p.name != "page.html")
    unused = [name for name in unused if name not in seen]
    if unused:
        raise ValueError(f"portal parts not included in page.html: {', '.join(unused)}")
    return joined


def served(site: Path) -> tuple[str, dict[str, str]]:
    """What is served and published: the page, and the files it fetches when they are needed. A site without ``src`` has only its page."""
    return split(site / "src") if (site / "src" / "page.html").is_file() else (page(site), {})


def page(site: Path) -> str:
    """The whole portal page for a site folder: joined from ``site/src`` when it is there, else ``site/index.html`` as it stands."""
    src = site / "src"
    if (src / "page.html").is_file():
        return join(src)
    return (site / "index.html").read_text("utf-8")
