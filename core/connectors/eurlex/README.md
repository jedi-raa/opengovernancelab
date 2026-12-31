# EUR-Lex connector

Package `eurlex` (issue #577). It reads the EU acts of the last three years that the EU marks as relevant for the EEA, from the open SPARQL endpoint of the EU's Publications Office.

```bash
python -m eurlex new-acts --out data/derived/eurlex [--since 2023-12-27]
```

It asks four kinds of question, one at a time with two seconds between. On 27 December 2026 that was 4 requests and 14 seconds, for 2,503 acts. It writes `eu_new_acts.jsonl` and `eu_new_acts.manifest.json`. Nothing is committed.

## What a record holds

| Field | What it is |
| --- | --- |
| `celex`, `document_url`, `document_title` | the act's number, its page at EUR-Lex and its English title |
| `kind`, `adopted`, `end_of_validity` | regulation, directive, decision or recommendation; the day; the last day, when it has one |
| `by_parliament_and_council` | read from the title's first words |
| `changes` | the acts it amends or repeals |
| `decisions` | decisions of the EEA Joint Committee that name it |

## Choices

- **The data, not the pages.** The Office's data say which decision cites which act, so no page is asked for at EUR-Lex or at EFTA.
- **Three years.** Of the acts from 2015 on that the Joint Committee has taken in, nine in ten were taken in within 27 months.
- **A corrigendum is not an act** and is left out.

## What it does not say

- That an act is part of the EEA Agreement. A decision can name an act that it only refers to, and decisions are published months after they are made.
- That an act applies, or will apply, in Norway.

## Terms

CC0 1.0. The endpoint answers from Cellar, the Office's store of data, and the Office's [legal notice for Cellar](https://op.europa.eu/en/web/cellar/legal-notice) says: "Cellar data and metadata is dedicated to the public domain in accordance with the Creative Commons CC0 1.0 Universal Public Domain Dedication deed" (read 27 December 2026). The source is named all the same.

This covers the data: numbers, days, titles and the ties between acts. The Office's general copyright page asks readers to write to it about reuse of Cellar's *content*, the documents themselves. This connector reads no document.
