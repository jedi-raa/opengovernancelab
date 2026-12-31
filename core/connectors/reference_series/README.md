# reference_series

Oil and gas, electricity, fish and minerals, year by year: what was, what is, and what the publisher itself expects (issue #1120). This project makes no forecast.

```bash
python -m reference_series read --out data/derived/reference
```

| Source | What | Forecast | Requests |
|---|---|---|---|
| `norskpetroleum` | Production by product since 1970 and by maturity, the state's net cash flow since 1971, investments, operations and exploration since 2013 | Sokkeldirektoratet to 2030 and 2035; Finansdepartementet for two years | robots.txt and 4 pages |
| `nve` | None taken. The workbook has 2023 as statistics, and production that year also as it would be with normal weather; SSB is the source for what was measured | NVE's base case for 2030, 2035, 2040 and 2050, from its newest long-term analysis | robots.txt, 2 pages and 1 workbook, 20 seconds apart as robots.txt asks |
| `statnett` | None | Statnett's middle course to 2060, and three others for how much is used | robots.txt, 1 page and 1 workbook |
| `fiskeridir` | Farmed salmon and trout since 1994 (table A.06.002a); catch from Norwegian vessels since 1977, in all and for four species (tables F.06.011 and F.06.001) | None found | robots.txt, 1 page, and 2 requests to each of 3 tables |
| `dirmin` | Minerals sold, by group, for the last ten years | None found | robots.txt of two hosts, 1 page and 1 file |

SSB's measured figures for electricity (tables 08307 and 14489) and farmed fish to 2019 (07326) are read by `python -m ssb_pxweb state-services`, so that SSB is asked by one job.

- **History or forecast is what the source says it is.** The heading of the figure, or the line called "Historisk", decides. Where neither says so, the source is not read.
- **A source in another shape than before is not read.** It is named in the file with why, and the others are written. Exit code 1, and no file, only when none could be read.
- **What this project has added up or taken away stands in `summed`:** the forecast for all oil and gas, the catch without seaweed (which Fiskeridirektoratet has from 2011 and not before), herring and capelin (several stocks from 2000), and crushed rock with sand (counted together in 2016).
- **Fiskeridirektoratet's statistics bank has no robots.txt:** it sends every address it does not have to its front page. Only that page is taken to mean so (`FRONT_PAGES`); any other answer closes the site. It allows 10 questions in 10 seconds and the connector asks one a second.
- **Not asked:** www.sodir.no closes its pages to AI agents by name in robots.txt. Sokkeldirektoratet's figures are read at norskpetroleum.no, which it runs with Energidepartementet.
- **Licence:** `licence_verified` is true for norskpetroleum.no and Fiskeridirektoratet only when their own words on NLOD were read in the same run. No licence was found for NVE's and Statnett's workbooks or for the files on minerals.

To add a source: a module with `read(get) -> common.Found`, its name in `SOURCES`, a test with a small cut of the real answer, and a line here and in the contract.
