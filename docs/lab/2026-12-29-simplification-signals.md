---
title: "Which rules could be simpler: signals instead of age"
type: lab
date: 2026-12-29
status: proposed
source: "Lovdata's open packs (laws, regulations, Lovtidend 2001 to 29 December 2026) and Oppgaveregisteret, read 29 December 2026"
related:
  issues: [202]
---

# Which rules could be simpler: signals instead of age

AI (Claude Opus 5.6) wrote the program, the proposals and this note. A second model (Claude Fable 5.2) read samples of the findings. No lawyer has read anything. Nothing here is on the portal.

## Why

The question "Kan forenkles" on the portal lists regulations that have not changed for 30 years. The owner's point on 29 December 2026: age is no reason to remove a rule; the old ones are often the important ones. We tested that.

## Does age predict repeal?

Share repealed per year, by age, 2001 to 2026. Counted from the repeal clauses in Lovtidend and the rules in force today.

| Age | Regulations | Laws |
|---|---|---|
| under 5 | 7.5 % | 1.1 % |
| 5 to 9 | 5.9 % | 1.5 % |
| 10 to 19 | 5.1 % | 1.9 % |
| 20 to 29 | 4.8 % | 2.3 % |
| 30 to 49 | 3.9 % | 3.0 % |
| 50 to 99 | 3.4 % | 2.2 % |
| 100 and over | 1.6 % | 2.1 % |

Old regulations are repealed less often. Not having been changed does not raise the rate either. One nuance: acts that only clean up did hit old regulations more often. A repeal that comes with a replacement counts as a repeal, and temporary rules that ran out are partly missing.

## The logic

A signal is something written in the text or in a register. Each signal leads to one kind of proposal. Age has no weight, with one exception that was later taken out: "no trace of use" asked for twenty years without a change (see Files). Guards (gives a right, many rules rest on it, punishment, safety, EEA) turn "clear away" into a question or lower the score. Version 0.3 gives 1,748 findings in 6,162 laws and regulations.

| Proposal | Signals | Findings |
|---|---|---|
| Clear away | never in force, end date passed, year is over, temporary for years, delegation under a repealed law | 406 |
| Correct or clarify | basis repealed, dead references, body with an old name | 245 |
| Merge | near-equal regulations, many small on one theme, repeats a general law | 135 |
| Align | same rule with different figures, same term with different definitions | 67 |
| Make digital | demands paper, heavy form | 338 |
| Write simpler | heavy text | 207 |
| Ask the ministry | no trace of use | 350 |

## How often it is right

319 random findings were read by both models, each on its own. The figures are how many both called true and worth a look. The first reader had seen the second reader's totals per signal before the first round. The weak signals were corrected after the first round and measured on a fresh sample. A few more false hits were removed after that, and that is not measured.

| Signal | Both say yes | Before correction |
|---|---|---|
| year is over, delegation, basis repealed | 12 of 12 each | |
| temporary for years | 12 of 12 | |
| end date passed | 5 of 5 | |
| heavy form | 10 of 12 | 5 of 12 |
| near-equal regulations | 9 of 12 | |
| body with an old name | 9 of 12 | 9 of 12 |
| different figures | 8 of 11 | 2 of 12 |
| dead references | 8 of 12 | |
| never in force | 7 of 12 | |
| different definitions | 6 of 12 | 6 of 12 |
| many small on one theme | 6 of 12 | 3 of 12 |
| demands paper | 5 of 12 | 1 of 12 |
| no trace of use | 5 of 12 | 5 of 14 |
| heavy text | 4 of 12 | 5 of 12 |
| repeats a general law | 1 of 12, off by default | |

The samples are small. Two models that agree are not proof.

**Control:** 41 foundational laws, chosen beforehand, from Grunnloven to flaggloven. None got a proposal to clear away. One (Lov om Kongens myndighetsalder) came up as a question.

**The old list:** of 535 rules unchanged for 30 years, 106 have a concrete reason to be cleared away, 42 something else, 160 only a question, 227 nothing.

## Limits

- Use in practice is not known. Court decisions are not in this test.
- Preparatory works are not read, so an intended difference looks like a flaw.
- Hours come from Oppgaveregisteret and are today's time, not a saving. Its links sometimes tie a form to the wrong section.
- "Not in our data" is not "repealed".

## Files

The logic is now part of the build: [`simplification.py`](../../core/publish/ogl_publish/simplification.py) finds the signs, [`steps/simplification.py`](../../core/publish/ogl_publish/steps/simplification.py) makes the tables, and the 17 proposals written by AI (unreviewed) are lines in `core/publish/drafts/model_drafts.jsonl`. The page is "Forenkle" under Lovverk. Two signs were left out: "repeats a general law", right in 1 of 12, and "no trace of use", right in 5 of 12, which only took rules unchanged for twenty years and so counted age after all (QA on PR #1275). The 41 laws of the control are now never proposed cleared away. Four signs were changed after the readings, so their hit rates above are for the older rule, and the page says so: "temporary" now asks only whether the title says temporary and no end date is found, "never in force" no longer waits eight years, "year is over" no longer looks at the last change, and "heavy text" is the 300 sections with the longest sentence. The page orders findings by a plain count, not by a score.

In [`results/simplification`](results/simplification/): `readings.jsonl` (the 319 readings; a test counts them), and three research scripts that are not part of the build and expect their inputs in the working folder: `lti.py`, `surv.py` (age and repeal) and `control.py`.
