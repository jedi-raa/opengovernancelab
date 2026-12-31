---
title: "Services on the kommuner's own websites: how they were chosen, and how well their sections fit"
type: lab
date: 2026-12-27
status: proposed
source: "Pages on the websites of 26 kommuner, read 27 December 2026; Lovdata's open packs"
related:
  issues: [866]
---

# Services on the kommuner's own websites, on the one list

AI chose, wrote and checked everything here. No person who knows the field, and no lawyer, has read it.

## Which kommuner, and which pages

The websites of 26 kommuner were read: Bergen, Bjørnafjorden, Fitjar, Fredrikstad, Gjøvik, Hjartdal, Karmøy, Kristiansand, Kvinnherad, Loppa, Namsos, Nore og Uvdal, Notodden, Oslo, Rakkestad, Rollag, Sande (in Møre og Romsdal), Skien, Sola, Stavanger, Stjørdal, Stord, Trondheim, Trysil, Volda and Ålesund. They are those with forms for the most services in Regel-IDE's list, and the largest. Drammen and Bærum are not among them, because their sites do not let programs in. They are not a sample of all 357 kommuner, so no figure here says how many kommuner in Norway have a service. That a page is missing never means that the kommune lacks the service: the reading saw some pages of each site.

An earlier reading had listed the services each site shows. The services at least three of the kommuner seemed to show, and that our list did not have, were read again in full: 160 services on 1,263 pages. So were 2,792 pages said to be about services the list had already.

## What was kept

An AI (Claude Opus 5.6) read every page and answered whether it is about the service. Then a fixed rule decided: a service is on the list when at least two kommuner have a page that is about it.

| | Services |
|---|---|
| Read | 160 |
| Left out: eight that fewer than two kommuner's pages are about, and one that is not a service | 9 |
| New on the list | 151 |
| Of the new, a narrower part of another service | 36 |

The new services have 909 pages. 206 of the services that were on the list already got 1,946 pages. Each page leads to the kommune's own words.

The two groups were read in different ways. For the new services the reader wrote the name, who it is for and what the user gets. For the others it only judged each page. Nobody has measured how often a judgement of a page is right.

## Their sections

The same AI looked for sections of law, for the new services and for 37 on the list that had none. It wrote the exact words it chose each section for. Another model (Claude Fable 5.2) then judged every tie. It was not told that 49 wrong neighbouring sections had been mixed in.

| First reading | Judged | Whole | Part | Rejected |
|---|---|---|---|---|
| The ties | 307 | 89 | 210 | 8 |
| The wrong ones mixed in | 49 | 0 | 6 | 43 |

The eight it rejected were removed. A section is called whole only when both models said so. That is strict, and it leaves few:

| | Ties | Whole | Part |
|---|---|---|---|
| In the file | 288 | 24 | 264 |

- 124 of the 151 new services have a section. The other 27 say why the AI found none.
- 16 of the 37 that had none now have one. The other 21 say why not.
- The two models gave a section the same role (a right, a duty, who is responsible and so on) for 157 of 307, about half. So the role is a weak statement. It is the first reader's.
- "Part" is a weak yes. Six of the 49 wrong sections were called that too. The portal writes beside such a section what it does not cover.

## What the build does with them

The words each section was chosen for are looked up in the law on the day of the build (`steps/kommunepages.py`). When they are gone, the section is not shown. The pages are not read again by the build; the weekly link check asks whether they still answer.

A page named after a private person is left out, both where the title was a member of staff and where a grant has a person's name.
