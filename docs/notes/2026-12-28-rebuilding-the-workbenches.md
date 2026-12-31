---
title: "Rebuilding the workbenches: start here"
type: notes
date: "2026-12-28"
status: draft
source: "core/ontology/lab/persona_workbenches/workbenches.json, scripts/workbench_tasks.mjs, site/portal/src/ and tests/test_persona_workbenches.py on main, 28 Dec 2026; QA's reviews of the workbench pull requests. Written by an AI session."
related:
  issues: [160, 161, 162, 163, 166, 647, 753, 756, 851, 913]
  prs: [475, 929, 948, 991]
---

# Rebuilding the workbenches: start here

For the one who changes the layout and design of the workbenches. The owner started that work on 28 Dec 2026. This page says where the requirements and the tests are, which parts are free to change, and what readers would lose if it went away.

## Where things are

| What | Where |
| --- | --- |
| What each workbench must do (W-01 to W-14), and per persona: the key issue, the decision, the outcome, the four steps and the cases | [`workbenches.json`](../../core/ontology/lab/persona_workbenches/workbenches.json) |
| How the present design does it, with drawings | [the design note](../design/2026-12-22-persona-workbenches.md) |
| The look of the portal, and the KI block | [the UI concept](../design/2026-12-21-ui-concept-personas.md) |
| The program that does the 29 cases in a browser | [`workbench_tasks.mjs`](../../scripts/workbench_tasks.mjs) |
| Keyboard, names and contrast, 375 and 2560 px, light and dark | [`accessibility_check.mjs`](../../scripts/accessibility_check.mjs), the routes named `arbeidsbenk…` |
| Shared code: the four steps, the draft, the copying | [`workbench.js`](../../site/portal/src/workbench.js) |

## The workbenches

| Area on the portal | Address after `#arbeidsbenk/` | Page file (`site/portal/src/`) | Cases |
| --- | --- | --- | --- |
| Kommunalledelse | `<kommune>/<matter>` | `workbench.js` | WB-K1 to K6 |
| Kommunalpolitikk | `motet/<kommune>`, and the page `#folkevalgt/<kommune>/<topic>` | `workbench_case.js`, `topics.js`, `status.js` | WB-V1 to V4 |
| Juss og internkontroll | `jurist/<law>` | `workbench_duties.js` | WB-J1, J2 |
| Stortingspolitikk | `stortinget/<section>` | `workbench_storting.js` | WB-S1, S2 |
| Statlig styring | `departement/<ministry>/<dok3-…, sak-… or kommunekrav>` | `workbench_ministry.js`, `workbench_issue.js` | WB-D1 to D3 |
| Regelutvikling | `paragraf/<section>` | `workbench_section.js` | WB-U1, U2 |
| Skjemaforvaltning | `skjema/<agency or form>` | `workbench_form.js` | WB-F1, F2 |
| Bedriftsledelse | `bedrift` | `workbench_firm.js` | WB-B1, B2 |
| Næringsrådgivning | `naering/<section>` | `workbench_notice.js` | WB-N1, N2 |
| Rettigheter og tjenester | `innbygger/<service or annet>` | `workbench_citizen.js` | WB-I1, I2 |
| Demokrati og medbestemmelse | `horing/<consultation>` | `workbench_hearing.js` | WB-H1, H2 |

## Free to change

Layout, order on the screen, size, colour, type, icons, what is folded, and how the four steps look. The requirements do not ask for the present look.

## What must come along

1. **The marks.** Fact, arithmetic, AI's analysis, AI's proposal and the reader's own words are told apart in words, where they stand. AI text has its model, its day and "Ikke validert" beside it (AGENTS.md, rule 4). This holds in the copied text too, where colour and layout are gone.
2. **The sources.** Every statement that is not the reader's own has its source, on the page and as a number in the copied text.
3. **No choice made for the reader.** Nothing is chosen or recommended beforehand. Going on as today and the reader's own way are always there.
4. **What is missing is said.** A figure that is not in the data is never shown as 0. A request that did not get through is not told as missing data.
5. **The text shown is the text copied,** word for word.
6. **Drafts and addresses.** What a reader has written is kept in their own browser under `lovgraf.arbeidsbenk.…`, and people may have saved links. Keep the keys, the fields of the draft and the addresses, or read the old ones as well.
7. **Words with a reason behind them.** Some sentences are there because QA found the shorter one to be wrong. Examples: a match in the register is not a duty; the last day to complain is worked out from the law; the issues of a ministry are "sakene å se på først", never the most important ones. Move such a sentence, but do not cut it without checking why it is there.

## The tests know today's page

`workbench_tasks.mjs` finds its way by ids (`#wb-saken`, `#wb-analysen`, `#wb-alternativene`), classes (`.wb-alt`, `.wb-choice`, `.wb-when`, `.wb-facts`, `.ki`, `.ki-head`) and the names of buttons and choices ("Slett utkastet", "Fortsette som i dag"). It is the cheapest to keep these on the new page, with any look. Where one must go, change the program in the same pull request, so that it still checks the same requirement.

`tests/test_persona_workbenches.py` also puts faults into the page and checks that the program finds them. It does that by replacing pieces of the source, so a rewritten line can make such a test fail although the page is right. Then point the fault at the new line. Do not remove it.

The weekly check of the success criteria (#756) reads the ids of the cases and the form of the program's answer. Keep both.

## Run it

```bash
# all 29 cases against a served build, or the live site
node scripts/workbench_tasks.mjs https://forvaltningstvilling.no
# only some, with the page parts you are working on over the live data
.venv/bin/python -m ogl_publish page --out /tmp/page/index.html && cp site/portal/reader.js /tmp/page/
node scripts/workbench_tasks.mjs https://forvaltningstvilling.no --page /tmp/page --only WB-K1,WB-D3
```

Real data finds what the small test build does not. One page broke only when a real issue named a law.

## What nobody knows yet

A case that passes shows that the task can be done and that the text keeps its marks. It does not show that the page helps. No persona has been interviewed (#166), and every outcome in `workbenches.json` is an assumption. Pasting has been tried in LibreOffice Writer, not in Microsoft Word or in a case system.
