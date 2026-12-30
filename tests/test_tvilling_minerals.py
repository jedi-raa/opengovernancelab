"""NGU's minerals in the pack for /tvilling/ (issue #1235): the file for the whole country, its edition, and an error in the form of an answer. No test asks NGU: the server is a false one, and so are the names."""

from __future__ import annotations

import io
import json
import struct
import zipfile
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from test_tvilling_pack import Clock, Fake

from ogl_publish.tvilling.pack import Pack
from tvilling_pack import __main__ as program
from tvilling_pack import nature, shape
from tvilling_pack import web as web_module
from tvilling_pack.web import SourceError, Web


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    clock = Clock()
    monkeypatch.setattr(web_module, "time", clock)
    monkeypatch.setattr(web_module.asked.again, "__defaults__", (clock.sleep,))
    return clock


def shapefile(rows: list[dict[str, str]], places: list[tuple[float, float] | None]) -> tuple[bytes, bytes]:
    fields = [(name, max(len(row[name].encode("cp1252")) for row in rows) + 1) for name in rows[0]]
    head = b"".join(name.encode().ljust(11, b"\0") + b"C" + bytes(4) + bytes([size]) + bytes(15) for name, size in fields) + b"\r"
    body = b"".join(b" " + b"".join(row[name].encode("cp1252").ljust(size) for name, size in fields) for row in rows)
    dbf = b"\x03" + bytes(3) + struct.pack("<IHH", len(rows), 32 + len(head), 1 + sum(size for _, size in fields)) + bytes(20) + head + body
    shp = b"".join(struct.pack(">ii", i + 1, 10 if place else 2) + (struct.pack("<i2d", 1, *place) if place else struct.pack("<i", 0)) for i, place in enumerate(places))
    return dbf, bytes(100) + shp


def ngu(monkeypatch: pytest.MonkeyPatch, robots: Any = 404, importance: str = "Nasjonal betydning", area: str = "Landsdekkende", lacks: str = "", days: tuple[str, ...] = ("20260330",), finds: int = 2100) -> Fake:
    def row(what: str, **more: str) -> dict[str, str]:
        return {"FOREKNAVN": "Gråøya", "RESSUNTYPE": what, "VIRKSOMHE_": "Gruvedrift", "GEOBESK": "Funnet av Kari Hansen", **more}
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w") as archive:
        for i, (sheet, what) in enumerate({"Malm": "REE-metaller", "Industrimineral": "Kalk", "Naturstein": "Kobber"}.items()):
            files = {f"{sheet}Forekomst": ([row(what, RASTOFFBE_=importance)] * 70, [(1000.4 + i, 7e6 + n) for n in range(70)]), f"{sheet}Prospekt": ([row("Flusspat")], [(5.0, 5.0 + i)]),
                     f"{sheet}Registrering": ([row("Kobber")] * finds, [(2000.0 + i, 7e6 + n) if n else None for n in range(finds)])}
            for j, (name, content) in enumerate(files.items()):
                for kind, data in zip(("dbf", "shp"), shapefile(*content)):
                    if name != lacks:
                        archive.writestr(f"Mineralressurser/{name}_{days[j % len(days)]}.{kind}", data)
    fake = Fake({"/robots.txt": [robots], "/api/fileproxy/x": [packed.getvalue()]})
    entry = lambda kind, at: f'<entry><title>Mineral-{area}-{kind}</title><link rel="alternate" href="{fake.address}/api/fileproxy/{at}"/><category term="Format:{kind}"/><category term="EPSG:25833"/></entry>'  # noqa: E731
    fake.answers["/api/atom/5"] = [f'<feed xmlns="http://www.w3.org/2005/Atom">{entry("SOSI", "y")}{entry("SHAPE", "x")}</feed>'.encode()]
    monkeypatch.setattr(nature, "NGU", fake.address)
    monkeypatch.setattr(nature, "DATASET", f"{fake.address}/api/atom/5")
    return fake


def test_both_layers_come_from_the_file_for_the_whole_country(monkeypatch: pytest.MonkeyPatch, clock: Clock):
    """NGU's download service has no robots.txt (404), which closes nothing."""
    web = Web()
    with ngu(monkeypatch) as fake:
        made = nature.minerals(web)
    assert made["dep"][0] == ["Gråøya", 1000, 7000000, 0, 3, "REE-metaller", "Nasjonal", "Gruvedrift"] and [row[3] for row in made["dep"][::70]] == [0, 1, 2]
    kinds = [row[0] for row in made["min"]]
    assert {kind: kinds.count(kind) for kind in set(kinds)} == {"Sjeldne jordarter": 70, "Kobber": 2 * 2099, "Flusspat": 2}  # no limestone, no building stone, and no find without a place
    assert fake.asked == ["/robots.txt", "/api/atom/5", "/api/fileproxy/x"] and clock.waits == [] and "Hansen" not in str(made)
    assert web.editions == {"lag-dep.json": "2026-03-30", "lag-min.json": "2026-03-30"}


@pytest.mark.parametrize(("said", "shown"), [("Liten betydning", (1, "Liten")), ("Lokal betydning", (1, "Lokal")), ("ikkeVurdert", (0, "Ikke vurdert")), ("Ikke vurdert", (0, "Ikke vurdert")), ("Internasjonal betydning", (4, "Internasjonal"))])
def test_how_important_a_deposit_is_stands_in_ngus_own_word(monkeypatch: pytest.MonkeyPatch, clock: Clock, said: str, shown: tuple[int, str]):
    with ngu(monkeypatch, importance=said):
        row = nature.minerals(Web())["dep"][0]
    assert (row[4], row[6]) == shown


@pytest.mark.parametrize(("more", "asked"), [
    ({"robots": 503}, {"/robots.txt"}), ({"robots": b"User-agent: *\nDisallow: /api/"}, {"/robots.txt"}), ({"robots": 403}, {"/robots.txt"}),  # nothing else is asked
    ({"area": "Finnmark"}, {"/robots.txt", "/api/atom/5"}), ({"importance": "Kosmisk betydning"}, None), ({"lacks": "MalmProspekt"}, None), ({"days": ("20260330", "20260331")}, None), ({"finds": 900}, None)])
def test_nothing_is_read_when_the_site_is_closed_or_the_file_is_another(monkeypatch: pytest.MonkeyPatch, clock: Clock, more: dict[str, Any], asked: set[str] | None):
    with ngu(monkeypatch, **more) as fake, pytest.raises(SourceError):
        nature.minerals(Web())
    assert asked is None or set(fake.asked) == asked


def test_the_layer_says_that_all_quartz_is_counted_and_not_only_what_is_for_silicon():
    """QA on PR 1347: NGU's own layer is of quartz for silicon metal, and the file does not say what a find of quartz is good for."""
    said = (Path(__file__).resolve().parents[1] / "site/tvilling/src/kart-lag.js").read_text("utf-8")
    assert {"Kvartsitt", "Hydrotermal kvarts", "Pegmatittisk kvarts"} <= set(nature.CRITICAL) and "Her er all kvarts og kvartsitt med" in said


def test_a_file_of_lines_is_not_read_as_points():
    with pytest.raises(ValueError, match="kind 3"):
        shape.points(bytes(100) + struct.pack(">ii", 1, 2) + struct.pack("<i", 3))


def test_the_edition_follows_the_file_also_when_an_old_one_is_used_again(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    def jobs(web: Web, today: date) -> dict[str, Any]:
        def minerals() -> Any:
            if today.day > 1:
                raise SourceError("down")
            web.editions["lag-min.json"] = "2026-03-30"
            return {"lag-min.json": [["Kobber", 1, 2]]}, {}
        return {"minerals": minerals, "oil": lambda: ({"oil.json": {"f": []}}, {})}
    monkeypatch.setattr(program, "jobs", jobs)
    assert program.make(tmp_path / "a", None, Web(), date(2026, 12, 1)) == 0 and program.make(tmp_path / "b", tmp_path / "a" / "unpacked", Web(), date(2026, 12, 29)) == 0
    for folder in ("a", "b"):
        assert Pack(tmp_path / folder / "unpacked").editions == {"lag-min.json": "2026-03-30"}
    assert Pack(tmp_path / "b" / "unpacked").file_days == {"lag-min.json": "2026-12-01", "oil.json": "2026-12-29"}


def test_an_error_in_the_form_of_an_answer_is_asked_again_and_not_kept(clock: Clock, tmp_path: Path):
    """Fiskeridirektoratet, 29 December 2026: status 200, and "400 Failed to execute query" inside. The same question was answered before and after."""
    failed = {"error": {"code": 400, "message": "Failed to execute query.", "details": []}}
    with Fake({"/3/query": [{"features": [1, 2], "exceededTransferLimit": True}, failed, {"features": [3]}], "/4/query": [failed], "/5/query": [b"<html>"]}) as fake:
        web = Web(tmp_path)
        assert web.features(f"{fake.address}/3") == [1, 2, 3] and len(clock.waits) == 1
        with pytest.raises(SourceError, match="Failed to execute"):
            web.features(f"{fake.address}/4")
        with pytest.raises(SourceError, match="did not answer with JSON"):
            web.features(f"{fake.address}/5")
    assert [json.loads(path.read_bytes())["features"] for path in sorted(tmp_path.iterdir(), key=lambda path: path.stat().st_mtime_ns)] == [[1, 2], [3]]
