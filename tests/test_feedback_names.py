"""The list of areas a report can be about has the same names in every place, and follows the menus (issue #906).

The form on the portal is what a reader sees. The function writes its own copy of the name into the issue, and the two
forms on GitHub have a third and fourth copy. Where a name begins with a menu's name, a renamed menu must reach it too.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from ogl_publish.portal import page as portal_page

ROOT = Path(__file__).resolve().parents[1]
PAGE = portal_page(ROOT / "site" / "portal")


def form_areas() -> dict[str, str]:
    """{key: name} of the portal's form, without the empty choice."""
    select = re.search(r'<select id="feedback-area".*?</select>', PAGE, re.S).group(0)
    return dict(re.findall(r'<option value="([a-z]+)">([^<]+)</option>', select))


def test_the_function_writes_the_names_the_form_shows():
    function = (ROOT / "netlify" / "functions" / "feedback.mjs").read_text("utf-8")
    table = re.search(r"export const AREAS = \{(.*?)\};", function, re.S).group(1)
    assert form_areas() and dict(re.findall(r'(\w+): "([^"]*)"', table)) == form_areas()


@pytest.mark.parametrize("template", ["feil.yml", "forslag.yml"])
def test_the_forms_on_github_offer_the_same_names(template):
    text = (ROOT / ".github" / "ISSUE_TEMPLATE" / template).read_text("utf-8")
    options = re.search(r"id: omrade\n.*?options:\n((?: +- [^\n]*\n)+)", text, re.S).group(1)
    assert [line.strip()[2:] for line in options.splitlines()] == [*form_areas().values(), "Annet"]


def test_a_name_that_is_a_menus_name_follows_the_menu():
    """The keys stay when a menu is renamed, so that old reports sort the same way. The names follow the menus."""
    areas = form_areas()
    # The menu of areas is a button, and says this when no area is chosen.
    button = re.search(r'name \|\| "([^"]+)"\), el\("span", \{ class: "chevron"', PAGE).group(1)
    assert areas["roller"].startswith(button), (button, areas["roller"])
    for key, menu in (("kommune", "kommune"), ("skjema", "skjemaer"), ("lab", "lovlab")):
        name = re.search(rf'data-menu="{menu}">([^<]+)</a>', PAGE).group(1)
        assert areas[key].startswith(name), (name, areas[key])
