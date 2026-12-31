"""Makes public_bodies.jsonl in core/publish/sources: which ministry each state body with a service on the list is under, as Enhetsregisteret has it.

The register names the unit above each unit (``overordnetEnhet``). This follows it up to the ministry. A body the register has under no
ministry is not written, and the portal then says that we do not know its ministry. Nothing is guessed.

    python scripts/public_bodies.py NAMES.jsonl     # one line for each body: {"body": the name on our list, "organisation_number": …, "asked_for": …}

``asked_for`` says, in words, which unit was looked up when the body on our list is not one unit of the register (Statsforvalteren is ten of them).
"""

from __future__ import annotations

import json
import sys
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "core" / "publish" / "sources" / "public_bodies.jsonl"
REGISTER = "https://data.brreg.no/enhetsregisteret/api/enheter/"
PAGE = "https://virksomhet.brreg.no/nb/oppslag/enheter/"
MOST_STEPS = 6


def unit(number: str) -> dict[str, object]:
    with urllib.request.urlopen(REGISTER + number, timeout=30) as answer:   # noqa: S310  (the address is ours)
        found = json.load(answer)
    time.sleep(0.1)
    return found


def main(path: str) -> int:
    sys.path.insert(0, str(ROOT / "core" / "publish"))
    from ogl_publish.ministry import MINISTRIES

    ministries, rows, without = {m.upper(): m for m in MINISTRIES}, [], []
    for asked in (json.loads(line) for line in Path(path).read_text("utf-8").splitlines() if line.strip()):
        found = first = unit(asked["organisation_number"])
        ministry = None
        for _ in range(MOST_STEPS):
            ministry = next((m for name, m in ministries.items() if str(found["navn"]).startswith(name)), None)
            if ministry or not found.get("overordnetEnhet"):
                break
            found = unit(str(found["overordnetEnhet"]))
        if ministry is None:
            without.append(asked["body"])
            continue
        rows.append({"body": asked["body"], "organisation_number": asked["organisation_number"], "register_name": first["navn"], "asked_for": asked.get("asked_for"), "ministry": ministry,
                     "url": PAGE + asked["organisation_number"], "read_on": datetime.now(UTC).date().isoformat()})
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in sorted(rows, key=lambda r: r["body"])), "utf-8")
    print(f"{len(rows)} bodies with a ministry; without one: {', '.join(sorted(without)) or 'none'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
