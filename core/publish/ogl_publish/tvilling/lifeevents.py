"""``liv.json``: the life events of the build (``data/life_events.json``), for the citizen's journey. AI chose them, wrote them and tied the services to them; ``om.json`` says so.

How many an event happens to by age is not here: that is ``life.json`` in the pack, from SSB."""

from __future__ import annotations

from typing import Any

from .common import Files, Source

FILE = "liv.json"


def _slug(name: str) -> str:
    """``life_event:foedsel`` as ``foedsel``, and a service as the page has it in ``data.json``."""
    return name.split(":", 1)[1]


def _event(event: dict[str, Any]) -> dict[str, Any]:
    count = event["count"]
    return {
        "id": _slug(event["id"]), "w": event["label"], "k": event["short_label"], "a": event["typical_age"], "b": event["needs"], "q": event["question"],
        "d": event["priority_list"] and [event["priority_list"]["publisher"], event["priority_list"]["url"]],
        "n": count and [count["count"], count["words"], count["year"], f"SSB, tabell {count['ssb_table']}", count["source_url"], count["parts"]],
        "s": [[_slug(s["service_type_id"]), s["asks"], s["instead_of_group"], s["information"], s["usual"]] for s in event["services"]],
        "p": [{"w": p["label"], "t": p["what"], "q": [[q["question_nb"], [[a["answer_nb"], [_slug(s) for s in a["service_types"]]] for a in q["answers"]]] for q in p["questions"]],
               "x": [[x["title_nb"], x["stage"]] for x in p["prototypes"]]} for p in event["proposals"]],
    }


def write(files: Files, source: Source) -> None:
    """A build without life events has no file, and the page then has its own words alone."""
    if source.has("life_events.json"):
        files.write(FILE, {"e": [_event(event) for event in source.read("life_events.json")]})
