---
title: "Do Lexifina's older versions of three laws match Norsk Lovtidend?"
type: lab
date: 2026-12-26
status: proposed
source: "Lovdata's open packs (Norsk Lovtidend avd. I 2001-2025 and 2026, laws in force), fetched 26 December 2026, and lexifina/norway-law at commit 3abe2340"
related:
  issues: [556, 578, 466]
---

# Do Lexifina's older versions of three laws match Norsk Lovtidend?

> **Corrected 28 December 2026.** The script behind this note was weaker than the note says. When faults were put in on purpose, it let most of them pass. A stricter check has replaced it, and the 629 sections shown for these three laws pass that one too. See [the note on 29 laws](2026-12-28-lexifina-whole-corpus.md).

**Yes, with one gap.** [lexifina/norway-law](https://github.com/lexifina/norway-law) holds 1,014 changes of a section in kommuneloven, plan- og bygningsloven and barnevernsloven. Each was compared with the announcement of the act that made it. No wrong wording was found. One change is missing: plan- og bygningsloven § 26-1 has one outdated law name from 20 April 2018 to 1 July 2025.

**Recommendation:** use their versions as a source for the laws that pass the same check, law by law, and show no section that fails it. The rest of this note says what the check must hold.

A script made the comparison and an AI (Claude Opus 5.6) read what the script could not settle. No lawyer has checked it. The other laws are not tested.

## How many match

The issue asked for a sample. The announcements could be read by program, so every change was compared.

| | Kommuneloven | Plan- og bygningsloven | Barnevernsloven | All |
| --- | ---: | ---: | ---: | ---: |
| First day in their history | 1 Nov 2019 | 1 July 2009 | 1 Jan 2023 | |
| Changes of a section, first texts included | 230 | 486 | 298 | 1,014 |
| The whole new text stands word for word in the announcement | 188 | 309 | 209 | 706 |
| Only the parts the act names have changed, and the new words stand in the announcement | 28 | 140 | 78 | 246 |
| Not settled by the script, read by AI and found right | 14 | 37 | 11 | 62 |
| Wrong wording | 0 | 0 | 0 | 0 |
| Changes missing from their history | 0 | 1 | 0 | 1 |

The newest version was compared with Lovdata's text of today for these three laws, arbeidsmiljøloven and opplæringslova: all 1,021 sections are the same.

## What the misses look like

**The one real gap.** [Act 20 April 2018 no. 12](https://lovdata.no/LTI/lov/2018-04-20-12) says: "I § 26-1 skal «lov om eigedomsregistrering» endrast til «matrikkellova»." [The decree of the same day](https://lovdata.no/LTI/forskrift/2018-04-20-593) puts it in force at once. Lexifina has no version for it, and its method file does not mention it. The section was rewritten in 2025, so a check against today's text cannot see the gap. Lovdata's note under the section names the act, and that is how it was found.

**The 62 the script could not settle.** All are right. The script failed for these reasons:

| Reason | Changes |
| --- | ---: |
| The act changes a word or a phrase in a list of sections, such as "fylkesmannen" to "statsforvalteren", and does not print the new text | 41 |
| The act counts paragraphs in another way than the script, renumbers them, or says "siste ledd" | 9 |
| The number is written "29-7a" in one place and "29-7 a" in the other | 5 |
| A temporary section is taken out on the day it expires | 4 |
| Part of the section was put in force later, or never | 2 |
| The act was not in the script's extract, and was looked up by hand | 1 |

Two of these looked like errors until the decrees were read. Plan- og bygningsloven § 23-7 lacks a sentence that the act of 2009 had. [The decree of 22 June 2012](https://lovdata.no/LTI/forskrift/2012-06-22-574) postponed it, and it never took effect. In § 24-1, letter a comes in on 1 January 2013, as the same decree says.

## The dates

For 373 changes Lovdata's note gives a day, and Lexifina has the same one. In 16 it differs, each with a reason: most are changes to barnevernsloven made in 2022, before the law itself took effect, which Lexifina dates 1 January 2023. For 169 changes the note gives no day, and Lexifina takes it from the act or from the decree. The large group, 114 sections of plan- og bygningsloven on 1 July 2010, was checked against [the decree](https://lovdata.no/LTI/forskrift/2010-06-18-896). The others in that group were not read one by one. 454 are first texts, and two more are changes the note does not name.

Three things a reader could take wrongly:

- **An act that repeats the words makes no new version.** The temporary rules on people displaced from Ukraine were given again in 2024 and 2026. Where the words are the same, Lexifina shows only the act of 2022.
- **Two changes on one day are two versions.** Only the last one was the law.
- **The history starts with the present law.** The kommunelov of 1992 and the barnevernlov of 1992 are not there.

## Which of the laws put duties on kommuner

The history has the Constitution and 29 other laws. By the portal's own list of possible duties in law (unreviewed, read 26 December 2026), 10 of the 29 have such sections: 237 of the 514 in all laws.

| Law | Sections with a possible duty | Versions from | Tested here |
| --- | ---: | --- | --- |
| Opplæringslova | 69 | 1 Aug 2024 | Newest text only |
| Plan- og bygningsloven | 56 | 1 July 2009 | Yes |
| Barnevernsloven | 49 | 1 Jan 2023 | Yes |
| Kommuneloven | 41 | 1 Nov 2019 | Yes |
| Valgloven | 9 | 1 May 2024 | No |
| Eierseksjonsloven | 7 | 1 Jan 2018 | No |
| Naturmangfoldloven | 3 | 1 July 2009 | No |
| Arveloven, ekomloven, tvisteloven | 1 each | 2021, 2025, 2008 | No |

The largest laws that are not there are helse- og omsorgstjenesteloven (35), integreringsloven (19) and barnehageloven (18).

## The three ways on

| Way | For | Against |
| --- | --- | --- |
| **Use their versions as a source (recommended)** | The wording held in every change tested. The work is done for nearly half of the sections with a possible duty. | One gap in three laws, and their own checks did not report it. Few laws. We depend on a small project. |
| Use their method on the packs ourselves | Any law could be covered, and nobody else is needed. | Much work: their method file has over 1,900 lines of decisions, law by law. |
| Leave it | No work. | The portal goes on without any wording from before December 2026. |

Building it ourselves is the way on for the laws they do not have. Their versions can then be the answer key for our own reader.

**If the first way is taken, the build should hold this:**

1. Read a fixed commit, never the newest by itself.
2. Compare the newest version of each section with Lovdata's text of the day. If they differ, show no older version of that section.
3. Look for each new wording in the announcement of the act. What is not found is held back until it has been read.
4. Compare the list of versions with the acts in Lovdata's note. If the note names an act in force that has no version, and the act did not repeat the same words, hold the section back. This step finds § 26-1.
5. Name both Lovdata and Lexifina on the page, and the day the history starts. Before that day the page says that we do not have the wording. Today's text is never shown as an earlier day's.

## Limits

- A new sentence put in the wrong place in a section would pass the second row of the first table. It would most often also show in the newest text, which matches, but not if the section was rewritten later.
- Only the three laws were compared change by change.
- Chapter headings were not compared.
- The scripts were made for this one test and are not in the repository. The steps above say what a lasting check must do.
