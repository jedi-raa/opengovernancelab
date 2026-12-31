"""The definition of a form in Altinn 3, turned into what a preview needs.

An Altinn 3 app gives its own definition to anyone who asks, as JSON and without sign-in: the pages and the fields on them
(``/api/layouts/{set}``), the order of the pages (``/api/layoutsettings/{set}``), the words (``/api/v1/texts/nb``) and most of the
lists to choose from (``/api/options/{id}``). ``preview`` reads those answers and nothing else, and makes one plain list of pages with
fields. It never opens, fills in or sends the form.

- **The words are the form's own.** They are not shortened. Markup is taken out, a value the form fills in when somebody uses it is
  written ``…``, and an e-mail address is left out and said to be (``NO_EMAIL``).
- **What depends on an answer is marked** (``sometimes``), and the rule itself is not shown. What is always hidden is left out.
- **A field of a kind this module does not know is kept** as ``other``, so that a preview never looks shorter than the form.
- **A list the form fetches for the one who is signed in** (own children, own properties) is not open; ``options`` is then null.
"""

from __future__ import annotations

import html
import re
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

NO_EMAIL = "(e-postadresse utelatt)"
# What each component is shown as. ``None``: part of the form's machinery (buttons, dividers, sums of what was filled in).
KINDS: dict[str, str | None] = {
    "Header": "heading", "Paragraph": "text", "Alert": "notice", "Panel": "notice", "Link": "text", "Text": "text",
    "Input": "short", "Number": "short", "TextArea": "long", "Datepicker": "date", "TimePicker": "time", "Address": "address",
    "RadioButtons": "one", "Dropdown": "list", "List": "list", "Checkboxes": "many", "MultipleSelect": "many", "Likert": "one",
    "FileUpload": "file", "FileUploadWithTag": "file", "ImageUpload": "file", "PersonLookup": "person", "OrganisationLookup": "organisation", "Map": "map",
    "Group": "group", "Accordion": "group", "AccordionGroup": "group", "Grid": "group", "RepeatingGroup": "repeated", "Likertgroup": "group",
    **dict.fromkeys(("NavigationButtons", "NavigationBar", "Button", "ButtonGroup", "CustomButton", "ActionButton", "InstantiationButton", "PrintButton", "Divider", "Summary", "Summary2",
                     "AttachmentList", "InstanceInformation", "Image", "SigneeList", "SigningDocumentList", "SigningActions", "Payment", "PaymentDetails"), None),
}
WORDS_ONLY = ("heading", "text", "notice")
HOLDERS = ("group", "repeated")
CHOICES = ("one", "many", "list")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_BLOCK = re.compile(r"<\s*(?:br|/p|/li|/div|/h\d|/tr)\b[^>]*>", re.I)
_APP = re.compile(r"[a-z0-9]+/[a-z0-9][a-z0-9-]*")


def app_of_service(service_id: str) -> str | None:
    """``service:altinn:app_dihe_motorferdsel`` is the app ``dihe/motorferdsel``."""
    found = re.fullmatch(r"service:altinn:app_([a-z0-9]+)_([a-z0-9][a-z0-9-]*)", service_id)
    return f"{found[1]}/{found[2]}" if found else None


def app_of_address(address: str | None) -> str | None:
    """The app a web address opens, when the address is an Altinn 3 app and its owner is the one the host names."""
    parts = urlsplit(address or "")
    app = "/".join(parts.path.strip("/").split("/")[:2]).lower()
    return app if parts.scheme == "https" and _APP.fullmatch(app) and parts.hostname == app.split("/")[0] + ".apps.altinn.no" else None


def address_of(app: str) -> str:
    return f"https://{app.split('/')[0]}.apps.altinn.no/{app}/"


def plain(text: str) -> str:
    """The words of a text without its markup."""
    text = re.sub(r"\r\n?", "\n", text)
    text = re.sub(r"<\s*li\b[^>]*>", "\n- ", _BLOCK.sub("\n", text), flags=re.I)
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^\s*#+\s*", "", text, flags=re.M)
    text = re.sub(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1", r"\2", text, flags=re.S)
    text = re.sub(r"\{\d+\}", "…", text)
    text = _EMAIL.sub(NO_EMAIL, text)
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t\u00a0]+", " ", re.sub(r"[ \t\u00a0]*\n[ \t\u00a0]*", "\n", text))).strip()


class _Words:
    def __init__(self, texts: Mapping[str, Any] | None):
        self.by_id = {r["id"]: r["value"] for r in (texts or {}).get("resources", []) if isinstance(r.get("value"), str)}

    def key(self, binding: Any) -> str | None:
        """The text an expression can end in: the first name in it that the form has words for."""
        if isinstance(binding, str):
            return binding if binding in self.by_id else None
        if isinstance(binding, list):
            # ["if", test, then, "else", other]: the test can name a text too, and is not what is shown.
            return next((k for part in (binding[2:] if binding[:1] == ["if"] else binding[1:]) if (k := self.key(part))), None)
        return None

    def say(self, binding: Any) -> str | None:
        key = self.key(binding)
        if key is None:   # a text can stand in the layout itself; a name without words is not shown
            return plain(binding) or None if isinstance(binding, str) and " " in binding.strip() else None
        return plain(self.by_id[key]) or None


def _hidden(component: Mapping[str, Any]) -> bool | None:
    """True: always hidden. None: depends on an answer."""
    value = component.get("hidden")
    return None if isinstance(value, list) else value is True


def _children(component: Mapping[str, Any]) -> list[str]:
    ids = [str(c).split(":", 1)[-1] if re.match(r"\d+:", str(c)) else str(c) for c in component.get("children") or []]
    for row in component.get("rows") if isinstance(component.get("rows"), list) else []:
        ids += [c["component"] for c in row.get("cells") or [] if isinstance(c, Mapping) and isinstance(c.get("component"), str)]
    return ids


def _options(component: Mapping[str, Any], words: _Words, lists: Mapping[str, Any]) -> list[str] | None:
    found = component.get("options")
    if not isinstance(found, list):
        found = lists.get(str(component.get("optionsId")))
    if not isinstance(found, list):
        return None
    return [label for o in found if isinstance(o, Mapping) and (label := words.say(o.get("label")) or plain(str(o.get("label") or "")))]


def _field(component: Mapping[str, Any], there: Mapping[str, Mapping[str, Any]], words: _Words, lists: Mapping[str, Any], seen: set[str]) -> dict[str, Any] | None:
    seen.add(component["id"])
    kind, bound, hidden = KINDS.get(component["type"], "other"), component.get("textResourceBindings") or {}, _hidden(component)
    inside = [f for c in _children(component) if c in there and c not in seen and (f := _field(there[c], there, words, lists, seen))]
    if kind is None or hidden:
        return None
    out: dict[str, Any] = {"kind": kind, "label": words.say(bound.get("title")), "help": "\n".join(filter(None, (words.say(bound.get("description")), words.say(bound.get("body")), words.say(bound.get("help"))))) or None}
    if hidden is None:
        out["sometimes"] = True
    if kind in WORDS_ONLY:
        return out if out["label"] or out["help"] else None
    if kind in HOLDERS:
        out["fields"] = inside
        return out if inside else None
    if component.get("required") is True:
        out["required"] = True
    if kind in CHOICES:
        out["options"] = _options(component, words, lists)
    return out


def _order(settings: Mapping[str, Any] | None, layouts: Mapping[str, Any]) -> list[str]:
    pages = (settings or {}).get("pages") or {}
    order = pages.get("order") or [name for group in pages.get("groups") or [] for name in group.get("order") or []]
    return [name for name in order if name in layouts] if order else list(layouts)


def count_fields(fields: list[dict[str, Any]]) -> int:
    """The fields somebody fills in: not headings and words, and what a group holds instead of the group."""
    return sum(count_fields(f["fields"]) if f["kind"] in HOLDERS else f["kind"] not in WORDS_ONLY for f in fields)


def pages_of(layouts: Mapping[str, Any], settings: Mapping[str, Any] | None, words: _Words, lists: Mapping[str, Any]) -> list[dict[str, Any]]:
    out = []
    for name in _order(settings, layouts):
        data = (layouts[name] or {}).get("data") or {}
        if data.get("hidden") is True:
            continue
        components = [c for c in data.get("layout") or [] if isinstance(c, Mapping) and c.get("id") and c.get("type")]
        there, held = {c["id"]: c for c in components}, {child for c in components for child in _children(c)}
        seen: set[str] = set()
        fields = [f for c in components if c["id"] not in held and c["id"] not in seen and (f := _field(c, there, words, lists, seen))]
        if fields:
            out.append({"title": words.say(name), **({"sometimes": True} if isinstance(data.get("hidden"), list) else {}), "fields": fields})
    return out


def preview(sets: Mapping[str, tuple[Mapping[str, Any], Mapping[str, Any] | None]], texts: Mapping[str, Any] | None, lists: Mapping[str, Any]) -> tuple[str, list[dict[str, Any]]] | None:
    """The set of pages somebody fills in, and its pages. An app also has sets for the receipt, the signature and the PDF: the one with most fields is the form."""
    words = _Words(texts)
    read = [(name, pages_of(layouts, settings, words, lists)) for name, (layouts, settings) in sets.items()]
    name, pages = max(read, key=lambda r: sum(count_fields(p["fields"]) for p in r[1]), default=(None, []))
    return (name, pages) if name is not None and sum(count_fields(p["fields"]) for p in pages) else None


def option_ids(sets: Mapping[str, tuple[Mapping[str, Any], Any]]) -> list[str]:
    """The lists the choices of the form are taken from, by name."""
    return sorted({c["optionsId"] for layouts, _ in sets.values() for page in layouts.values() for c in ((page or {}).get("data") or {}).get("layout") or []
                   if isinstance(c, Mapping) and isinstance(c.get("optionsId"), str) and not isinstance(c.get("options"), list) and KINDS.get(str(c.get("type"))) in CHOICES})
