"""The Markdown twin of a plain page under ``les/`` (issue #1331).

Some assistants read Markdown more reliably than HTML, and a little more cheaply. Each ``les/<path>.html`` gets
``les/<path>.md`` beside it. The twin is made from the page itself, just as it has been written from the build, so the
two cannot say different things: the same headings, lists, tables, links, "Ikke validert" marks, model names and dates,
"Kilder", "Forbehold" and the footer's dates. Only the form changes. A link to another plain page goes to its twin; a link
to ``data/``, the portal or another site stays as it is. An element with an id keeps it as an empty ``<a id>``, so a link
to a place on a page still lands there (after a heading, the id stands at its end). Nothing is read but the page, and nothing is added but one line that names the
HTML page it is the twin of.
"""

from __future__ import annotations

import posixpath
import re
from html.parser import HTMLParser

VOID = {"br", "meta", "link", "img", "hr", "input", "wbr"}
SKIPPED = {"head", "script", "style", "template"}
BLOCKS = {"h1", "h2", "h3", "h4", "h5", "h6", "p", "ul", "ol", "table", "blockquote", "div", "nav", "main", "footer", "section", "details", "pre"}
TWIN_LINE = "Samme innhold som [siden i HTML]({page}), skrevet som Markdown."


class _Node:
    __slots__ = ("tag", "attrs", "children")

    def __init__(self, tag: str, attrs: dict[str, str]) -> None:
        self.tag, self.attrs, self.children = tag, attrs, []


class _Tree(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Node("#root", {})
        self.open = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = _Node(tag, {k: v or "" for k, v in attrs})
        self.open[-1].children.append(node)
        if tag not in VOID:
            self.open.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.open[-1].children.append(_Node(tag, {k: v or "" for k, v in attrs}))

    def handle_endtag(self, tag: str) -> None:
        for at in range(len(self.open) - 1, 0, -1):  # an end tag closes what is open up to it; a stray one is let be
            if self.open[at].tag == tag:
                del self.open[at:]
                return

    def handle_data(self, data: str) -> None:
        self.open[-1].children.append(data)


def _escape(text: str) -> str:
    """Text as Markdown shows it, never as markup: the signs that would start a link, emphasis, code or HTML are escaped."""
    text = text.replace("\\", "\\\\")
    text = re.sub(r"([*\[\]`<>])", r"\\\1", text)
    text = re.sub(r"(?<![A-Za-z0-9])_|_(?![A-Za-z0-9])", r"\\_", text)
    return re.sub(r"&(?=#?\w+;)", r"\\&", text)


def _block_start(text: str) -> str:
    """A paragraph that would begin as a heading, a list or a quote begins as text."""
    if re.match(r"(#{1,6}|[-+=>]|\*)(\s|$)", text):
        return "\\" + text
    return re.sub(r"^(\d+)([.)])(?=\s|$)", r"\1\\\2", text)


def twin_href(href: str, here: str) -> str:
    """The address a link on the page ``here`` (a path under ``les/``) has in the twin: another plain page by its twin."""
    if re.match(r"[a-z][a-z0-9+.-]*:", href, re.I) or href.startswith(("#", "/")):
        return href
    path, hash_, fragment = href.partition("#")
    inside = posixpath.normpath(posixpath.join(posixpath.dirname(here), path)) if path else ""
    if path.endswith(".html") and inside and not inside.startswith(".."):
        path = path[: -len(".html")] + ".md"
    return path + hash_ + fragment


def _destination(href: str) -> str:
    return f"<{href}>" if re.search(r"[\s()<>]", href) else href


class _Writer:
    def __init__(self, here: str) -> None:
        self.here = here

    def inline(self, node: _Node | str, cell: bool = False) -> str:
        if isinstance(node, str):
            return _escape(re.sub(r"\s+", " ", node))
        tag = node.tag
        if tag in SKIPPED:
            return ""
        if tag == "br":
            return " " if cell else "\\\n"
        inner = "".join(self.inline(c, cell) for c in node.children)
        anchor = f'<a id="{node.attrs["id"]}"></a>' if node.attrs.get("id") else ""
        if tag == "a" and "href" in node.attrs:
            return anchor + f"[{inner.strip()}]({_destination(twin_href(node.attrs['href'], self.here))})"
        if tag == "code":
            raw = re.sub(r"\s+", " ", "".join(self._text(node)))
            fence = "``" if "`" in raw else "`"
            return anchor + f"{fence}{' ' + raw + ' ' if fence == '``' else raw}{fence}"
        if tag in ("strong", "b") and inner.strip():
            return anchor + f"**{inner.strip()}**"
        if tag in ("em", "i") and inner.strip():
            return anchor + f"*{inner.strip()}*"
        if tag in BLOCKS or tag in ("li", "tr", "td", "th", "caption"):  # a block inside a line: its words, apart from the rest
            return anchor + " " + inner + " "
        return anchor + inner

    def _text(self, node: _Node | str) -> list[str]:
        return [node] if isinstance(node, str) else [t for c in node.children for t in self._text(c)]

    def blocks(self, node: _Node) -> list[str]:
        """The blocks of a container, in order: runs of words between blocks become paragraphs."""
        out: list[str] = []
        run: list[_Node | str] = []

        def flush() -> None:
            text = re.sub(r"[ \t]+", " ", "".join(self.inline(c) for c in run)).strip()
            text = re.sub(r" ?\\\n ?", "\\\n", text)
            if text:
                out.append(_block_start(text))
            run.clear()

        for child in node.children:
            if isinstance(child, _Node) and child.tag in SKIPPED:
                continue
            if isinstance(child, _Node) and child.tag in BLOCKS:
                flush()
                out += self.block(child)
            else:
                run.append(child)
        flush()
        return out

    def block(self, node: _Node) -> list[str]:
        tag = node.tag
        anchor = f'<a id="{node.attrs["id"]}"></a>' if node.attrs.get("id") else ""
        if re.fullmatch(r"h[1-6]", tag):
            words = re.sub(r"\s+", " ", "".join(self.inline(c) for c in node.children)).strip()
            return ["#" * int(tag[1]) + " " + words.replace("\\\n", " ") + (" " + anchor if anchor else "")]  # a heading begins its line, so the place is at its end
        if tag == "p":
            inner = self.blocks(node)
            return [anchor + inner[0], *inner[1:]] if inner and anchor else inner or ([anchor] if anchor else [])
        if tag in ("ul", "ol"):
            items = []
            for at, li in enumerate(c for c in node.children if isinstance(c, _Node) and c.tag == "li"):
                parts = self.blocks(li)
                own = f'<a id="{li.attrs["id"]}"></a>' if li.attrs.get("id") else ""
                mark = f"{at + 1}. " if tag == "ol" else "- "
                lines = "\n\n".join(parts).split("\n") if parts else [""]
                lines[0] = mark + own + lines[0]
                items.append("\n".join([lines[0], *(("   " if tag == "ol" else "  ") + x if x else x for x in lines[1:])]))
            return ([anchor] if anchor else []) + ["\n".join(items)] if items else ([anchor] if anchor else [])
        if tag == "table":
            return ([anchor] if anchor else []) + self.table(node)
        if tag == "blockquote":
            inner = "\n\n".join(self.blocks(node))
            return ([anchor] if anchor else []) + ["\n".join("> " + x if x else ">" for x in inner.split("\n"))]
        if tag == "pre":
            raw = "".join(self._text(node)).strip("\n")
            return ([anchor] if anchor else []) + ["```\n" + raw.replace("```", "``\u200b`") + "\n```"]
        inner = self.blocks(node)  # div, nav, main, footer and the like hold blocks and say nothing of their own
        return ([anchor] if anchor else []) + inner

    def table(self, node: _Node) -> list[str]:
        caption, rows = None, []

        def walk(n: _Node) -> None:
            nonlocal caption
            for c in n.children:
                if not isinstance(c, _Node):
                    continue
                if c.tag == "caption":
                    caption = c
                elif c.tag == "tr":
                    rows.append([cell for cell in c.children if isinstance(cell, _Node) and cell.tag in ("td", "th")])
                else:
                    walk(c)

        walk(node)
        out = []
        if caption is not None:
            words = re.sub(r"\s+", " ", "".join(self.inline(c) for c in caption.children)).strip()
            if words:
                out.append(_block_start(words))
        if not rows:
            return out
        width = max(len(r) for r in rows)

        def line(cells: list[_Node]) -> str:
            texts = [re.sub(r"\s+", " ", "".join(self.inline(c, cell=True) for c in cell.children)).strip().replace("|", "\\|") for cell in cells]
            return "| " + " | ".join(texts + [""] * (width - len(texts))) + " |"

        head = rows[0] if all(c.tag == "th" for c in rows[0] if c.children) and any(c.tag == "th" for c in rows[0]) else None
        body = rows[1:] if head else rows
        lines = [line(head) if head else "| " + " | ".join([""] * width) + " |", "|" + "|".join(["---"] * width) + "|", *(line(r) for r in body)]
        return out + ["\n".join(lines)]


def page(html: str, here: str) -> str:
    """The Markdown twin of the plain page ``here`` (its path under ``les/``), from the page's own HTML."""
    tree = _Tree()
    tree.feed(html)
    tree.close()
    body = next((n for n in _walk(tree.root) if n.tag == "body"), tree.root)
    writer = _Writer(here)
    blocks = writer.blocks(body)
    line = TWIN_LINE.format(page=posixpath.basename(here))
    at = next((i for i, b in enumerate(blocks) if b.startswith("# ")), None)  # the line stands under the page's title
    blocks = blocks[: at + 1] + [line] + blocks[at + 1:] if at is not None else [line, *blocks]
    return "\n\n".join(blocks).rstrip() + "\n"


def _walk(node: _Node):
    yield node
    for c in node.children:
        if isinstance(c, _Node):
            yield from _walk(c)
