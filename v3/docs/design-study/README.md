# Design study: fourteen sites

Screenshots and measured notes for the v3 design study (Thread 2). Captured on 2026-12-07 in Ego Lite (Chromium) on a Mac, read-only: no sign-ins, no forms submitted, cookie banners declined or set to necessary only.

Each folder holds JPEG screenshots (quality 50, device scale factor 1, viewport only) and `notes.json`:

- `01-top.jpg` at 1280x800 after the page settled (intros and loaders waited out or skipped)
- `02-mid.jpg` at 1280x800, the first substantial content below the top
- `03-detail.jpg` at 1280x800, sites 01 to 06 only: the typical data view, with a hover or click state where the site has one
- `04-mobile.jpg` at 390x844, top of the page
- `notes.json`: URLs visited, page title, capture date, measured fonts and colours, canvas and WebGL use, how the wheel scrolls, transfer sizes, largest contentful paint, and four to six observations

Transfer sizes come from the Resource Timing API with the browser cache disabled. Cross-origin files without a Timing-Allow-Origin header report 0 bytes, so totals are lower bounds; each `notes.json` says how many entries reported zero.

## Data and civic sites

| # | Site | URL(s) | Captured |
| :-- | :-- | :-- | :-- |
| 01 | Searching for Birds | https://searchingforbirds.visualcinnamon.com/ | 2026-12-07 |
| 02 | Market Map | https://marketmap.one | 2026-12-07 |
| 03 | Our World in Data | https://ourworldindata.org/ and https://ourworldindata.org/grapher/life-expectancy | 2026-12-07 |
| 04 | The Pudding | https://pudding.cool/ and https://pudding.cool/2026/12/santa (newest story, "Dear Santa") | 2026-12-07 |
| 05 | Reuters Graphics | https://www.reuters.com/graphics/ and https://www.reuters.com/graphics/SPAIN-ELECTION/RESULTS/gkplygylbvb/ (newest data-led story, Spain election results) | 2026-12-07 |
| 06 | City Health Dashboard | https://www.cityhealthdashboard.com/ and the New York, NY Rent Burden metric page | 2026-12-07 |

## Awwwards Sites of the Day

The eight most recent winners at https://www.awwwards.com/websites/sites_of_the_day/ whose live sites loaded, newest first.

| # | Site | Live URL | Site of the Day | Captured |
| :-- | :-- | :-- | :-- | :-- |
| 07 | 100 Years Without Monet | https://100yearsmonet.com/ | 2026-12-06 | 2026-12-07 |
| 08 | PDA Architecture | https://pda.archi/en | 2026-12-05 | 2026-12-07 |
| 09 | Garcy Studio | https://www.garcy.studio/ | 2026-12-04 | 2026-12-07 |
| 10 | Kiss Branding | https://kissbranding.co.uk/ | 2026-12-03 | 2026-12-07 |
| 11 | Daddy Yankee | https://daddyyankee.com/ | 2026-12-01 | 2026-12-07 |
| 12 | Chande Bootcamp 2026 | https://www.chandebootcamp.com/ | 2026-11-30 | 2026-12-07 |
| 13 | Where Opportunity Takes Root (Walton Family Foundation) | https://opportunity.waltonfamilyfoundation.org/ | 2026-11-28 | 2026-12-07 |
| 14 | Prägen Hätlen | https://www.pragenhatlen.com/ | 2026-11-27 | 2026-12-07 |

Skipped winners, because the live site did not load from the capture network (the browser reported `net::ERR_CERT_AUTHORITY_INVALID`; in each case the certificate presented came from the network's Fortinet firewall, not the site):

| Site | Live URL | Site of the Day |
| :-- | :-- | :-- |
| Premotio | https://premotio.com/ | 2026-12-07 |
| Casa Momo | https://www.casamomo.at/ | 2026-12-02 |
| Arc's Portfolio | https://www.arcmarumo.com/ | 2026-11-29 |

## Gaps

- 05 Reuters Graphics has no `04-mobile.jpg`. Reuters answered both mobile-width attempts with an "Access is temporarily restricted" bot-detection page, and the capture did not try to get around it.
- 06 City Health Dashboard shows no hover tooltip on its map; `03-detail.jpg` shows the popup that opens on click.
