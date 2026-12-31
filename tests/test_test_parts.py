"""Which tests a pull request runs (issue #905), and that the tests it may leave out rest on nothing it may have changed."""

from __future__ import annotations

import ast
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import test_parts  # noqa: E402

WORDS = next(t for t in test_parts.PACK_TESTS if "reader_words" in t)
FLOW = yaml.safe_load((ROOT / ".github/workflows/tests.yml").read_text("utf-8"))


@pytest.mark.parametrize("path", ["core/agents/law_graph_agent/law_graph_agent/parser.py", "core/agents/law_graph_agent/tests/test_kept.py", "core/ontology/ogl_ontology/ids/citation.py",
                                  "pyproject.toml", ".github/workflows/tests.yml", "scripts/test_parts.py"])
def test_a_change_to_how_law_is_read_runs_everything(path: str):
    assert test_parts.arguments(["site/portal/src/lab.js", path]) == []


def test_another_change_leaves_out_only_the_tests_of_the_whole_packs():
    chosen = test_parts.arguments(["site/portal/src/lab.js", "core/publish/ogl_publish/export.py"])
    assert chosen == ["tests", *(f"--deselect={t}" for t in test_parts.PACK_TESTS)]


def test_a_pack_test_runs_when_what_it_reads_or_the_test_itself_changed():
    for path in ("site/portal/src/core.js", "core/publish/ogl_publish/api.py", "tests/test_portal_reader_words.py"):
        assert f"--deselect={WORDS}" not in test_parts.arguments([path]), path
        assert len(test_parts.arguments([path])) == len(test_parts.PACK_TESTS)


def test_nothing_known_of_the_change_means_the_whole_suite(capsys: pytest.CaptureFixture[str]):
    assert test_parts.arguments([]) == []
    for argv in ([], ["--base", "no-such-commit"]):
        assert test_parts.main(argv) == 0
        assert capsys.readouterr().out == ""


def test_a_moved_file_counts_under_its_old_name_too(tmp_path: Path):
    git = ["git", "-C", str(tmp_path), "-c", "user.name=x", "-c", "user.email=x@example.org"]
    subprocess.run([*git, "init", "-q"], check=True)
    (tmp_path / "old.py").write_text("a = 1\n" * 50, "utf-8")
    subprocess.run([*git, "add", "."], check=True)
    subprocess.run([*git, "commit", "-qm", "one"], check=True)
    subprocess.run([*git, "mv", "old.py", "new.py"], check=True)
    subprocess.run([*git, "commit", "-qm", "two"], check=True)
    assert sorted(test_parts.changed_since("HEAD^1", tmp_path)) == ["new.py", "old.py"]


# --- the line between the parts -------------------------------------------------------------------------------------------------


def _imported(path: Path) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text("utf-8"))):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and not node.level:
            names.add((node.module or "").split(".")[0])
    return names


def test_every_test_that_reads_a_pack_is_listed():
    """A new one that is not listed would only make pull requests slower. One that is listed and gone would leave out nothing."""
    for name in test_parts.PACK_TESTS:
        file, test = name.split("::")
        assert re.search(rf"^def {test}\(", (ROOT / file).read_text("utf-8"), re.MULTILINE), name
    reads = {f"tests/{path.name}::{node.name}" for path in (ROOT / "tests").glob("test_*.py") if path.name != "test_test_packs.py"
             for text in [path.read_text("utf-8")] if "NLOD_" in text
             for node in ast.parse(text).body if isinstance(node, ast.FunctionDef) and node.name.startswith("test_") and "NLOD_" in ast.get_source_segment(text, node)
             and "NLOD_PACK" in ast.get_source_segment(text, node)}
    assert reads - {f"tests/{Path(__file__).name}::test_every_test_that_reads_a_pack_is_listed"} == set(test_parts.PACK_TESTS)


def test_the_law_side_uses_no_other_package_of_the_repository():
    """Else a change outside LAW_SIDE could change what the tests that are left out would say."""
    folders = [ROOT / p for p in tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["tool"]["pytest"]["ini_options"]["pythonpath"]]
    others = {p.parent.name for f in folders if not test_parts.on(f.relative_to(ROOT).as_posix() + "/", test_parts.LAW_SIDE) for p in f.glob("*/__init__.py")}
    assert {"ogl_publish", "lovtidend"} <= others and "law_graph_agent" not in others
    law = [p for part in test_parts.LAW_SIDE if part.endswith("/") for p in (ROOT / part).rglob("*.py") if "lab" not in p.relative_to(ROOT).parts]
    assert len(law) > 60
    assert {f"{p.relative_to(ROOT)}: {name}" for p in law for name in _imported(p) & others} == set()


def test_main_runs_everything_and_a_pull_request_is_compared_with_main():
    steps = FLOW["jobs"]["suite"]["steps"]
    assert steps[0]["with"]["fetch-depth"] == 2  # the merge commit and the two it joins
    run = next(s for s in steps if s.get("name") == "Test")
    assert run["env"]["BASE"] == "${{ github.event_name == 'pull_request' && 'HEAD^1' || '' }}"
    assert 'python scripts/test_parts.py --base "$BASE" > ' in run["run"] and "python -m pytest -q" in run["run"]
