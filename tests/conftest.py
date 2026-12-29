"""What holds for every folder a test exports, whatever the test is about.

A field that AI wrote needs its line in ``ogl_publish/tvilling/marks.py``, which says where on /tvilling/ its words go, or that they go nowhere. ``check_export`` stops a
publish without it, and that is late: the field was added in another pull request, by someone who had no reason to think of /tvilling/ (it happened with #1103 and #1014).
So each export in the tests is looked through, and the pull request that adds the field fails in its own tests.
"""

from __future__ import annotations

import functools
import json
from pathlib import Path
from typing import Any

from ogl_publish import export as exporting
from ogl_publish.tvilling import NEEDED, marks


def without_a_place(data: Path) -> list[str]:
    return sorted({f"data/{file} {place}" for name, file in marks._files(data, NEEDED) for place, _ in marks.marked(json.loads((data / file).read_text("utf-8"))) if (name, place) not in marks.PLACES})


def _looked_through(export: Any) -> Any:
    @functools.wraps(export)
    def looked_through(database: Any, out: Path, *more: Any, **options: Any) -> Any:
        said = export(database, out, *more, **options)
        assert (lost := without_a_place(Path(out) / "data")) == [], f"marked as written by AI, and ogl_publish/tvilling/marks.py has no line for it: {lost}"
        return said
    return looked_through


exporting.export = _looked_through(exporting.export)   # before a test file takes it by name
