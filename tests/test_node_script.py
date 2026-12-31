"""The tests give Node their scripts on standard input (node_script.py), since one argument may hold no more than 128 KiB."""

from __future__ import annotations

from pathlib import Path

# Short scripts with no code of the portal pasted in: they read the file they test from its path, or only ask whether Playwright is there.
SHORT = {"test_accessibility_check.py", "test_demos.py", "test_open_every_page.py", "test_portal_failed_fetch.py", "test_portal_law_not_in_build.py"}


def test_no_other_test_gives_node_its_script_as_an_argument():
    found = {p.name for p in Path(__file__).parent.glob("test_*.py") if p.name != Path(__file__).name and '"-e"' in p.read_text("utf-8")}
    assert found - SHORT == set(), "use run_node from node_script.py"
