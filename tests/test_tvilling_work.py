"""The picture «Arbeidet»: every figure it reads from ``six.json`` is written by the build, or the picture is not offered (issue #1316)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from ogl_publish.tvilling import lists
from ogl_publish.tvilling.common import Source

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
GROUPS = ("food", "goods", "building", "learning", "care", "rest")


def _source(tmp_path: Path, *, work_years: Any = 2412.3, year: int = 2025, simulator: bool = True) -> Source:
    data = tmp_path / "data"
    data.mkdir(parents=True)
    groups = [{"id": g, "hours_a_week": {"2024": 1.0 + n, "2025": 1.5 + n}, "million_hours": {"2024": 100.0 * (n + 1), "2025": 110.04 * (n + 1)}} for n, g in enumerate(GROUPS)]
    (data / "service_use.json").write_text(json.dumps({"hours": {"groups": groups}}), "utf-8")
    if simulator:
        figures = [{"key": "value_2025", "value": 4000.0, "year": 2025}, {"key": "work_years", "value": work_years, "year": year}]
        (data / "simulator.json").write_text(json.dumps({"figures": figures}), "utf-8")
    return Source(tmp_path)


def test_the_hours_and_the_work_years_of_one_year_are_written_from_ssb(tmp_path: Path):
    hours = lists._hours(_source(tmp_path))
    assert hours["from"] == 2024 and hours["to"] == 2025 and hours["per"]["food"] == [1.0, 1.5]
    # All the groups added up are all the hours; the årsverk are the simulator's, read from SSB 09174
    assert hours["hours"] == {"2025": round(110.04 * 21, 1)} and hours["fte"] == {"2025": 2412.3}


def test_without_the_work_years_or_their_year_neither_is_written(tmp_path: Path):
    for n, kwargs in enumerate(({"simulator": False}, {"work_years": None}, {"year": 2023})):
        hours = lists._hours(_source(tmp_path / str(n), **kwargs))
        assert "hours" not in hours and "fte" not in hours and hours["per"], kwargs


def _function(code: str, name: str) -> str:
    start = code.index(f"function {name}(")
    end = code.find("\nfunction ", start + 1)
    return code[start: end if end > 0 else len(code)]


def test_every_key_the_picture_reads_is_one_the_build_writes(tmp_path: Path):
    more = (SRC / "flere-bilder.js").read_text("utf-8")
    read = set()
    for name in ("workPath", "drawWork"):
        body = _function(more, name)
        assert "T = SIX.hours" in body, name
        read |= set(re.findall(r"\bT\.(\w+)", body))
    read |= set(re.findall(r"SIX\.hours\.(\w+)", more))
    written = set(lists._hours(_source(tmp_path)))
    assert read and read <= written, read - written
    # The keys that come only with the årsverk keep the picture out of the menu when they are missing
    gate = more[more.index("const hasWork = () =>"): more.index("function moreViews(")]
    for key in read - set(lists._hours(_source(tmp_path / "none", simulator=False))):
        assert f"T.{key}" in gate, key


def test_the_picture_is_offered_only_with_its_figures_and_a_failed_drawing_says_so():
    more, streams = (SRC / "flere-bilder.js").read_text("utf-8"), (SRC / "strommer.js").read_text("utf-8")
    views = _function(more, "moreViews")
    assert 'work = hasWork() ? ["work"] : [];' in views and '[...all, "work"]' not in views and views.count("[...all, ...work]") == 2
    assert views.count('views.push(["Arbeidet"') == 1 and 'if (work.length) sim.views.push(["Arbeidet", "work", "", "work"]);' in views
    draw = _function(streams, "drawX")
    assert "try {\n    drawOne(m);\n  } catch (e) {" in draw and '"Bildet kunne ikke tegnes"' in draw
