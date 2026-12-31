---
title: "Regel-IDE's links to kommune forms: do they open, and does the form fit the service?"
type: lab
date: 2026-12-26
status: proposed
source: "Regel-IDE's list of kommune services, commit 2f13f259a3f79addb7e60433ba91f0f9202ed41d: 11,497 rows, 10,093 different addresses"
related:
  issues: [866, 424]
---

# Regel-IDE's links to kommune forms

The portal shows 11,497 links from a kommune's service to a form. Two samples were drawn at random (Python's `random`, seed 873). An AI (Claude Opus 5.6) graded the second. No person has checked it.

## Do they open?

300 of the 10,093 addresses were asked with `scripts/link_status.py` on 26 December 2026, one at a time per site and after robots.txt.

| Answer | Links |
|---|---|
| Answered, and the form is there | 157 |
| 404 | 3 |
| Answered, but the site seems not to have the form | 13 |
| No answer | 3 |
| Could not be checked: the site lets no program in | 124 |

So 157 of the 176 that could be checked opened. The 124 are nearly all on addresses that begin with `dialog.`, a form system that answers 403 to every program. 3,725 of the 10,093 addresses are on such a site. We do not get around that, so nobody but a reader can tell whether they open.

**The check was too kind before this.** skjema.no (2,260 addresses) answers 200 with the same empty page for a form that does not exist. The checker now asks what that page's own script asks first, and among the addresses of both samples it found 6 forms the site does not know. It had called all 6 fine.

## Does the form fit the service?

60 of the 11,497 rows, graded on the form's name, the service's name and the page's title where the site let the program in. The forms themselves were not filled in or read. **57 fit, 1 fits in part and 2 do not.** Regel-IDE's own check says 115 of 120.

| # | Kommune | Form | Service | Fits | Link |
|---|---|---|---|---|---|
| 1 | 1838 | Utslippstillatelse | Utslippstillatelse for mindre avløpsanlegg | yes | ok |
| 2 | 5603 | Miljørettet helsevern: barnehage og skole, trinn 2 | Godkjenning av skoler og barnehager (helse og miljø) | yes | refused |
| 3 | 5007 | TT- kort (tillrettelagt transport) - søknad | TT-kort (tilrettelagt transport) | yes | ok |
| 4 | 3405 | Klage på kontrollsanksjon parkeringsgebyr | Klage på parkeringsgebyr | yes | refused |
| 5 | 5059 | Idrettstipend - søknad | Idrettsstipend | yes | ok |
| 6 | 3441 | Søknad næringsfond | Næringsfond og næringstilskudd | yes | refused |
| 7 | 3901 | Søknad om parkeringstillatelse for forflytningshemmede | Parkeringstillatelse for forflytningshemmede | yes | refused |
| 8 | 1121 | Helse og velferd - søknad om utdanningsstipend | Utdanningsstipend | yes | refused |
| 9 | 3437 | Tiltak - søknad om tillatelse til tiltak uten ansvarsrett med dispensasjonssøknad | Tillatelse til tiltak uten ansvarsrett | yes | ok |
| 10 | 4634 | Send byggesøknaden digitalt | Tillatelse til tiltak (byggesøknad) | yes | ok |
| 11 | 4014 | Arrangementstillatelse | Leie av kommunale lokaler og anlegg | no: a permit for an event, not the rental of a room | refused |
| 12 | 1111 | Leie av kultursal | Leie av kommunale lokaler og anlegg | yes | refused |
| 13 | 3320 | Søknad om nytt abonnement til offentlig vann/avløpsanlegg | Tilknytning til kommunalt vann og avløp | yes | dead |
| 14 | 3201 | Voksenopplæringssenteret - Påmelding til norskkurs nett | Opplæring i norsk og samfunnskunnskap | yes | error |
| 15 | 3407 | Søknad om forberedende voksenopplæring | Grunnskole og forberedende opplæring for voksne | yes | refused |
| 16 | 3120 | Motorferdsel i utmark - melding | Dispensasjon for motorferdsel i utmark | yes | ok |
| 17 | 4206 | Avlastningshjem - søknadskjema Helse og omsorg | Avlastning | yes | ok |
| 18 | 3301 | Integreringsarbeid i regi av frivillige organisasjoner - rapport og regnskap | Integreringstilskudd til frivillige | yes | ok |
| 19 | 3420 | Ettersending av prøvingsattest til borgerlig vigsel | Borgerlig vigsel | yes | refused |
| 20 | 3901 | Bevilling - bytte av styrer/stedfortreder/daglig leder | Salgsbevilling for alkohol | yes | refused |
| 21 | 4649 | Omsetjingsoppgåve for skjenke- eller salsløyve | Salgsbevilling for alkohol | yes | refused |
| 22 | 1532 | Søknad om fast skjenkebevilling | Skjenkebevilling (alminnelig) | yes | ok |
| 23 | 4005 | Skole - Utsatt eller tidlig skolestart | Utsatt eller tidlig skolestart | yes | ok |
| 24 | 5622 | Motorferdsel i utmark og vassdrag (KF-115) | Dispensasjon for motorferdsel i utmark | yes | ok |
| 25 | 5620 | Serveringsbevilling - Søknad om serveringsbevilling | Serveringsbevilling | yes | refused |
| 26 | 5632 | Ledsagerbevis - søknad | Ledsagerbevis | yes | ok |
| 27 | 3107 | Søknad om parkeringstillatelse for forflytningshemmede - institusjon | Parkeringstillatelse for forflytningshemmede | yes | unclear |
| 28 | 1554 | Skjema for installasjon av vannmåler (PDF, 26 kB) | Tilknytning til kommunalt vann og avløp | in part: a water meter is installed, the property may be connected already | ok |
| 29 | 4648 | Fast salsløyve | Salgsbevilling for alkohol | yes | refused |
| 30 | 5632 | Salgsbevilling - søknad om bevilling til salg av alkoholholdig drikk gruppe 1 | Salgsbevilling for alkohol | yes | ok |
| 31 | 5526 | Konsesjon - SLF-359 Søknad om konsesjon på erverv av fast eiendom mv. | Konsesjon og boplikt | yes | dead |
| 32 | 5614 | Barnehageplass - søknad | Barnehageplass | yes | ok |
| 33 | 3240 | Eidsvoll kommunes næringsfond | Næringsfond og næringstilskudd | yes | refused |
| 34 | 1160 | Tilskot til integreringsfremjande tiltak | Integreringstilskudd til frivillige | yes | refused |
| 35 | 4617 | Landbruk - Søknad om nydyrking | Godkjenning av nydyrking | yes | ok |
| 36 | 3338 | Norskopplæring - fritak fra plikt til opplæring i norsk og samfunnskunnskap - søknad | Fritak fra opplæring i norsk og samfunnskunnskap | yes | ok |
| 37 | 4201 | Klage over ilagt parkeringsgebyr/kontrollsanksjon | Klage på parkeringsgebyr | yes | refused |
| 38 | 5035 | Meldeskjema for campingplass | Melding om virksomhet som kan påvirke helsen | yes | ok |
| 39 | 1836 | Søknad om tilknytning til kommunalt vann- og avløpsanlegg (PDF, 308 kB) | Tilknytning til kommunalt vann og avløp | yes | ok |
| 40 | 3124 | Tinglyste matrikkelenheter - krav om sammenslåing | Sammenslåing av matrikkelenheter | yes | ok |
| 41 | 3116 | Kommunal vigsel - registrering | Borgerlig vigsel | yes | ok |
| 42 | 1816 | Kommunale boliger | Bistand til vanskeligstilte på boligmarkedet (kommunal utleiebolig) | yes | ok |
| 43 | 4649 | Fråværsskjema - deltakar opplæring og integrering | Introduksjonsprogram | yes | refused |
| 44 | 4614 | Eigedomsskatt - søknad om fritak | Fritak for eiendomsskatt | yes | ok |
| 45 | 4020 | Søknad om støtte til utdanning | Utdanningsstipend | yes | refused |
| 46 | 1517 | Søknad om helse- og omsorgsteneste | Praktisk bistand og opplæring (hjemmehjelp) | yes | ok |
| 47 | 5029 | Serverings- og/eller skjenkebevilling (KF-123) | Serveringsbevilling | yes | ok |
| 48 | 4206 | Feste, grunnleie og bruksrett | Leie av kommunale lokaler og anlegg | no: lease of land and rights of use, not of rooms or sports grounds | ok |
| 49 | 4614 | Kunnskapsprøven/etablererprøven - oppmelding | Kunnskapsprøven etter alkoholloven | yes | ok |
| 50 | 4206 | Fonyelse av salgsbevillinger og skjenkebevillinger | Salgsbevilling for alkohol | yes | ok |
| 51 | 1101 | Egensøknad helse og omsorgstjenester.pdf | Helsetjenester i hjemmet (hjemmesykepleie) | yes | dead |
| 52 | 1828 | Søk om utslippstillatelse - Avlopnorge.no | Utslippstillatelse for mindre avløpsanlegg | yes | ok |
| 53 | 4001 | Fritidskortet - søknad for lag og foreninger | Fritidskasse og kontingentstøtte | yes | ok |
| 54 | 4213 | Vielse - søknad om borgerlig vielse | Borgerlig vigsel | yes | refused |
| 55 | 3303 | SFO - søknad om redusert foreldrebetaling | Redusert foreldrebetaling og gratis SFO | yes | ok |
| 56 | 1554 | Søknad om utslipp av sanitært avløpsvann (PDF, 905 kB) | Utslippstillatelse for mindre avløpsanlegg | yes | ok |
| 57 | 1539 | Søknad om voksenopplæring | Grunnskole og forberedende opplæring for voksne | yes | refused |
| 58 | 5520 | Omsetningsoppgave for alkohol (KF-134) | Skjenkebevilling (alminnelig) | yes | ok |
| 59 | 5630 | Gravemelding, sanitærmelding og varslingsplan | Gravetillatelse i kommunal veg og grunn | yes | ok |
| 60 | 3226 | Omsetningsoppgave for alkohol (Salgsbevilling) | Salgsbevilling for alkohol | yes | ok |

## Links that named a person

QA found that four addresses were Outlook wrappers with the e-mail address of a kommune's employee in code. A program then listed each run of capitalised words in all 11,497 names and addresses that is not made of ordinary words or places, and an AI read the 220 it gave. That found one more: a scanned file named after a person, about a permit that says something of the person's health. It was not opened. The connector now takes the real address out of the wrapper and leaves the scan out. About 20 forms carry the name of a fund or grant that is named after someone. That is the fund's own public name, and it stays. A name written in small letters would not have been found this way.

## What is done with it

- The weekly link check takes these links with the rest from the first run after they are live. A link that answers 404 is then shown as text with the day, and one in doubt keeps its link and gets a note.
- A form tied to the wrong service stays as Regel-IDE has it, marked "Ikke validert".
