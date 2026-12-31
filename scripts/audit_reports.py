#!/usr/bin/env python3
"""Makes audit_responsible.jsonl in core/publish/sources: who Riksrevisjonen's own reports say is responsible, where the committee's recommendation does not (issue #831).

    python -m stortinget audits --out DIR
    python scripts/audit_reports.py --audits DIR/storting_audits.jsonl

A ministry's page shows an audit's overall grade only with a sentence that names the ministry as responsible. For each audit with an overall grade
and a ministry without such a sentence, this fetches the report from Stortinget's own page of it (stortinget.no; riksrevisjonen.no turns programs
away and is not asked), 5 seconds apart as the site asks, and looks for the sentence. The file is kept in the repository: a report is not changed
after it is printed, and the build need not fetch 50 MB each night. An audit that is in the file is not fetched again without ``--again``.

One row per audit and ministry: the sentence word for word, the page of the PDF, its address and checksum. ``sentence`` is null when none was found, or
when it must not be used. **A sentence counts only if it, or the text in the same place, ties the ministry to what was audited** (QA's ruling on #879).
A program cannot tell, so each one found is read where it stands: ``TIED`` lists those that count, ``TOO_WIDE`` those that do not and why. A sentence
nobody has read is printed and left out.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "core" / "connectors" / name) for name in ("kudos", "stortinget")]
from kudos import pdf  # noqa: E402
from stortinget import api, auditreports  # noqa: E402

OUT = ROOT / "core" / "publish" / "sources" / "audit_responsible.jsonl"
SITE = "https://www.stortinget.no"
PAUSE = 5.0   # what stortinget.no's robots.txt asks for
A = "storting:audit:dok3-"
# Read in the reports by QA on 26 December 2026 (#879): the page the sentence stands on when it counts. Another page means another sentence, to be read again.
TIED = {
    (A + "2023-2024-14", "Samferdselsdepartementet"): 6, (A + "2023-2024-3", "Finansdepartementet"): 53, (A + "2024-2025-13", "Landbruks- og matdepartementet"): 57,
    (A + "2024-2025-13", "Helse- og omsorgsdepartementet"): 58, (A + "2024-2025-14", "Digitaliserings- og forvaltningsdepartementet"): 48, (A + "2024-2025-17", "Kunnskapsdepartementet"): 46,
    (A + "2024-2025-5", "Helse- og omsorgsdepartementet"): 195, (A + "2025-2026-10", "Helse- og omsorgsdepartementet"): 13, (A + "2025-2026-13", "Forsvarsdepartementet"): 29,
    (A + "2025-2026-15", "Kommunal- og distriktsdepartementet"): 88, (A + "2025-2026-19", "Samferdselsdepartementet"): 41, (A + "2025-2026-4", "Utenriksdepartementet"): 117,
    (A + "2025-2026-8", "Helse- og omsorgsdepartementet"): 41,
}
TOO_WIDE = {
    (A + "2024-2025-13", "Klima- og miljødepartementet"): "on the whole of the climate policy (p. 57), and the audit is of the emissions from farming",
    (A + "2024-2025-5", "Arbeids- og inkluderingsdepartementet"): "on the whole of the labour and welfare policy (p. 206), and nothing there ties it to the services that were audited",
    (A + "2024-2025-5", "Kommunal- og distriktsdepartementet"): "on the framework of the kommuner (p. 206), and the ministry was audited for housing",
}
_PDF = re.compile(r'href="(/globalassets/pdf/[^"]+\.pdf)"')


def rows_of(audit: dict[str, Any], body: bytes, url: str, read_on: str) -> list[dict[str, Any]]:
    parts, out = auditreports.paragraphs(pdf.lines(body)), []
    for ministry in auditreports.missing(audit):
        found, pair = auditreports.responsible_in(parts, ministry), (audit["id"], ministry)
        if found and TIED.get(pair) != found["page"]:
            if pair not in TOO_WIDE:
                print(f"NOT READ BY ANYONE, so left out (read it, put it in TIED or TOO_WIDE, and run with --again): {audit['id']}, {ministry}, p. {found['page']}: {found['sentence']}", file=sys.stderr)
            found = None
        out.append({"audit": audit["id"], "ministry": ministry, **(found or {"sentence": None, "page": None}), "url": url, "sha256": hashlib.sha256(body).hexdigest(), "read_on": read_on})
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--audits", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--again", action="store_true", help="fetch every report again, also those in the file")
    args = parser.parse_args()
    audits = [json.loads(line) for line in args.audits.read_text("utf-8").splitlines() if line.strip()]
    held = [json.loads(line) for line in args.out.read_text("utf-8").splitlines() if line.strip()] if args.out.exists() and not args.again else []
    there, not_read = {(r["audit"], r["ministry"]) for r in held}, []
    for audit in audits:
        if not set((audit["id"], m) for m in auditreports.missing(audit)) - there:
            continue
        try:
            time.sleep(PAUSE)
            found = _PDF.search(api.http_get(audit["document_url"]).decode("utf-8", "replace"))
            if not found:
                raise api.SourceError("the page links no PDF")
            time.sleep(PAUSE)
            held = [r for r in held if r["audit"] != audit["id"]] + rows_of(audit, api.http_get(SITE + found[1]), SITE + found[1], datetime.now(timezone.utc).date().isoformat())
        except (api.SourceError, pdf.NotRead) as error:
            not_read.append({"audit": audit["id"], "reason": str(error)[:200]})
    args.out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in sorted(held, key=lambda r: (r["audit"], r["ministry"]))), "utf-8")
    print(json.dumps({"pairs": len(held), "with_a_sentence": sum(bool(r["sentence"]) for r in held), "not_read": not_read}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
