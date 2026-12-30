"""``forenkling.json``: where the law could be simpler, for the workbench "Forenkle" (issue #1267). A build that has not looked has no such file, and ``om.json`` says so."""

from __future__ import annotations

from typing import Any

from .. import simplification as simple
from .common import Files, Source, tail

FILE, READ = "forenkling.json", "simplification.json"
# The workbench asks for few of the figures behind a finding. The rest stay in data/simplification.json.
FACTS = {"hours": "h", "submissions": "s", "only_paper": "p", "page": "u", "numbers": "n", "copies": "c", "documents": "d", "act": "a"}


def write(files: Files, source: Source) -> bool:
    if not source.has(READ):
        return False
    data = source.read(READ)
    number, place = source.number, {f["id"]: i for i, f in enumerate(data["findings"])}

    def other(row: dict[str, Any]) -> list[Any]:
        return [number.get(row["document_id"], -1), tail(row.get("section_id")), row.get("number"), row.get("words"), row.get("numbers")]

    rows = []
    for f in data["findings"]:
        facts = {short: f["facts"][name] for name, short in FACTS.items() if f["facts"].get(name)}
        rows.append([f["id"].split(":")[1], number.get(f["document_id"], -1), simple.SIGNS.index(f["sign"]), list(simple.LANES).index(f["lane"]), f["why"], f["quotes"][:4], [[tail(i), n] for i, n in zip(f["section_ids"], f["section_numbers"])],
                     f["sections"], [simple.GUARDS.index(g) for g in f["guards"]], f["used_by"], f["forms"], f["made"], f["changed"], f["signs"], [other(a) for a in f["also"] if a["document_id"] in number], facts])
    said = {s["sign"]: s for s in data["signs"]}
    signs = [[name, list(simple.LANES).index(simple.LANE_OF[name]), *((s["what"], s["pro"], s["con"]) if (s := said.get(name)) else (None, None, None)), [simple.SAMPLE[name][k] for k in ("read", "both_yes", "both_no", "split")] + [int(name in simple.REMADE)]] for name in simple.SIGNS]
    proposals = [{**{k: p[k] for k in ("title", "fact", "purpose", "loses", "what", "pro", "con")}, "id": p["id"].removeprefix("simplification-rule-proposal-"), "s": simple.SIGNS.index(p["sign"]), "l": list(simple.LANES).index(p["lane"]),
                  "q": [[number.get(q["document_id"], -1), tail(q["section_id"]), q["number"], q["words"]] for q in p["quotes"]], "src": [[s["title"], s["url"]] for s in p["sources"]],
                  "f": [place[i] for i in p["findings"]], "d": [number[d] for d in p["documents"] if d in number], "on": p["written_on"], "by": p["generated_by"]} for p in data["proposals"]]
    files.write(FILE, {"lanes": list(simple.LANES), "guards": list(simple.GUARDS), "signs": signs, "rows": rows, "proposals": proposals})
    return True

