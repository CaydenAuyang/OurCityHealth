# OurCityHealth v3: design

This is the design system for v3: the concept, the tokens with their test results, the type scale, the chart rules, the wireframes, and what was learned from the sites studied. It follows `BRIEF.md` section 6. Where this file and the brief differ, the difference is listed in section 12 with the reason.

Status: Cayden signed off the concept on 7 December 2026, as built and without sound, with one rule added: a card's headline must use the same measure as its chart (section 6, rule 3). Thread 3 (front door) starts from this file.

The working reference is the page at `/design/` in the site (`v3/site/src/pages/design.astro`). It shows every token and component live.

## 1. The concept: the city score

A city's page is a score. Each issue is a stave. Each stave carries up to three voices: what the official statistics say, what local news covers, and what people search for. Where the voices move together it reads as harmony. Where they part, a rose band marks the gap.

The front door is the globe at night with cities as lights. Choosing a city dives from night into day. The city page is light, quiet and made for reading. The header keeps a strip of Night on every page, so the day pages still belong to the same place as the globe.

Three things make the concept work on real data.

**One staff, three units.** An unemployment rate, a share of news stories and a share of searches cannot share an ordinary axis, and a chart with two y-axes invents a relationship that is not in the data. So on a stave each line is drawn against its own average over the score (2015 to now). The five lines of the staff are that scale: the middle line is the voice's own average, and each line above or below is one standard deviation away. The staff never prints those numbers. The real figures are in the sentence beside the stave, in the readout under the pointer, and in the table on the issue page.

**Up means worse, or louder.** On every stave a higher official line means the figure is worse than usual, and a higher attention line means more attention than usual. So when a problem grows and attention follows, the lines rise together. Where a lower figure is worse (a graduation rate, on-time trains), the official line is drawn upside down and the stave says so in words.

**Every point is a year.** Monthly figures are noisy and seasonal. On a stave each monthly or quarterly point is the average of the 12 months ending there, which is also what an annual figure is. All three voices get the same treatment, so their timing against each other is not distorted. The issue page shows the monthly figures as faint lines behind the averages.

What the concept does not do: it gives no overall city score, it never says why a gap exists, and it never ranks a city on a stave.

## 2. What we studied

Fourteen sites were captured on 7 December 2026 at 1280 by 800 and at 390 by 844: the six named in the brief and eight recent Awwwards Sites of the Day. Screenshots and measured notes (fonts, colors, script weight, whether the site takes over scrolling) are in `v3/docs/design-study/`, one folder per site. The screenshots are low-resolution captures kept for study and belong to their owners.

| # | Site | What it is | Script sent | Scrolling | Folder |
| :-- | :-- | :-- | --: | :-- | :-- |
| 1 | Searching for Birds | A data story on what people search for about birds | 110 KB | Native | [01](design-study/01-searching-for-birds/) |
| 2 | Market Map | A full-screen WebGL map of the stock market | 604 KB | Taken over | [02](design-study/02-market-map/) |
| 3 | Our World in Data | Charts on world problems, each with its source | 1,078 KB | Native | [03](design-study/03-our-world-in-data/) |
| 4 | The Pudding | Visual essays | 68 KB on the home page | Native | [04](design-study/04-the-pudding/) |
| 5 | Reuters Graphics | News graphics | 1,110 KB | Native | [05](design-study/05-reuters-graphics/) |
| 6 | City Health Dashboard | Health measures for US cities | 487 KB | Native | [06](design-study/06-city-health-dashboard/) |
| 7 | 100 Years Monet (Site of the Day, 6 December) | A 3D gallery | 419 KB | Taken over | [07](design-study/07-100-years-monet/) |
| 8 | PDA Architecture (5 December) | An architecture firm | 338 KB | Taken over (Lenis) | [08](design-study/08-pda-architecture/) |
| 9 | Garcy Studio (4 December) | A design studio | 152 KB | Taken over | [09](design-study/09-garcy-studio/) |
| 10 | Kiss Branding (3 December) | A branding studio | 204 KB | Taken over | [10](design-study/10-kiss-branding/) |
| 11 | Daddy Yankee (1 December) | A musician's release page, WebGL | not reported | Snaps a screen at a time (Lenis) | [11](design-study/11-daddy-yankee/) |
| 12 | Chande Bootcamp (30 November) | An event page, WebGL | 583 KB | Snaps a screen at a time (Lenis) | [12](design-study/12-chande-bootcamp/) |
| 13 | Where Opportunity Takes Root (28 November) | Survey findings from a foundation, one per screen | 340 KB | Snaps a screen at a time (Lenis) | [13](design-study/13-where-opportunity-takes-root/) |
| 14 | Prägen Hätlen (27 November) | A watch maker | 184 KB | Snaps a screen at a time (Lenis) | [14](design-study/14-pragen-hatlen/) |

Script sizes are what the browser reported for the pages visited and are a lower bound. Reuters could not be captured at phone width because its bot check blocked the phone profile. Three Sites of the Day (7 December, 2 December, 29 November) did not load from the capture network and were skipped, so the eight are the most recent that loaded. `design-study/README.md` lists every address.

The split is plain. Five of the six data sites scroll like documents and put their effort into words, labels and sources. All eight award sites change what the wheel does: four replace scrolling altogether and four move a whole screen for each step. Seven of the eight show no data at all, and are made of motion. v3 needs the first kind of page behind the second kind of front door, which is what the brief asks for.

### What we take

| From | What | Where it shows up in v3 |
| :-- | :-- | :-- |
| City Health Dashboard | Each measure has its name, a plain definition, and a sentence built from the figures. A note says which direction is better | The sentence block beside every stave. The "drawn upside down" note |
| City Health Dashboard | A details panel with cautions for each measure | The back of the card: how the series was built, its cautions, its open checks |
| Our World in Data | Units on the axis values. Names at the ends of lines. A pointer readout that lists every series at that date. A source line and license under every chart. A table next to every chart | End labels, the playhead readout, the Sources block, the table disclosure |
| Our World in Data | Chart titles that say what the chart shows | Cards are titled with the indicator and the sentence carries the finding |
| Reuters Graphics | A large figure with its change beside it, and a note under each chart that defines the figure and dates it | The lead figure with "down from" in the same sentence. The period is always stated |
| The Pudding | Text stays put while the evidence moves. A visible control for motion | The sticky year axis and the playhead. Thread 8's methods chart gets step buttons |
| Searching for Birds | Search data explained in footnotes: what the share is a share of, and why it is normalized | The key states what each voice measures and where. The search pills show the terms |
| Searching for Birds | Warm, quiet pages with native scrolling carry a long data story well | The day pages are documents |
| Market Map | One object that fills the screen and can be explored works as an opening | The globe, on the front door only |
| 100 Years Monet | A loader with a Skip button, and a sound switch that starts off | The dive is skippable. Sound, if built, is off until asked for |
| Garcy Studio | The entry states what it will switch on (cookies, sound) before the visitor chooses | No cookies at all, and the front door says what the globe is before it moves |
| PDA Architecture | One heavy grotesque at two sizes and a lot of space reads as confident | One grotesque, a short scale, and a single sheet |
| Where Opportunity Takes Root | One finding per screen: a very large figure, its unit in words beside it, a two-line caption, and the source named on the spot | The lead figure with its unit and period in the same sentence. Thread 8's question pages are one finding per page |
| Chande Bootcamp, Prägen Hätlen | Visible column lines and a strict grid make a dense page feel ordered | The score sheet: hairlines, bar lines and one system line |

### What we leave

- **Taking over the wheel.** Nine of the fourteen sites do it in some form. Where scrolling is replaced, a place in the page cannot be linked to or searched for. v3 allows it on the front door and nowhere else.
- **Script weight.** The data sites send 0.5 to 1.1 MB of script for pages that are mostly text and charts. The city page sends about 3 KB, because the charts are drawn at build time.
- **Tabs that hide the table.** Our World in Data puts the table behind a tab, which swaps out the chart. Here the table opens under the chart, so both can be read together.
- **A value label on every point**, monospace chart labels, and legends set apart from the lines.
- **Motion as the content.** On the award sites the motion is the experience. Here each effect has to mean something (section 8) or it is not built.
- **Gates.** A loader or an entry screen before any content. The front door shows a still image and a working search box at once.
- **Figures without their footing.** Where Opportunity Takes Root names its survey partner beside each figure, but the page text gives no sample size, dates or margin of error. Every figure here carries its period, its area and a way to the source and the method.
- **Long intros.** Two of the award sites run 12 to 14 seconds of intro before the page settles, and two measured a largest paint over 2 seconds on a desktop connection. The budget here is under 2 seconds on a phone.

## 3. Color

The starting palette is from the brief. It was tested before anything was built, and three values changed as a result. The tests were run with the six-check palette validator (OKLCH lightness band, chroma floor, color-blind separation under simulated protanopia and deuteranopia, a normal-vision floor, and contrast against the surface) and with WCAG 2 contrast ratios.

### Brand colors (unchanged from the brief)

| Token | Hex | Role |
| :-- | :-- | :-- |
| `--night` | `#0B1026` | The front door, the header strip, the back of the card |
| `--sodium` | `#FFB23F` | City lights and the news voice by night |
| `--daylight` | `#F3F6FA` | Page background by day |
| `--ink` | `#0E1525` | Text and the official voice by day |
| `--search-blue` | `#2C7BE5` | The search voice |
| `--gap-rose` | `#E0457B` | Gap bands |

### What the tests changed

| Finding | Measured | Decision |
| :-- | :-- | :-- |
| Sodium is too light to draw a line on Daylight | 1.66:1 on Daylight, 1.80:1 on white. A mark needs 3:1 | By day the news voice uses `--voice-news` `#C27D00`: the same hue stepped down to 3.11:1 on Daylight and 3.37:1 on white. Sodium stays the news color by night, where it measures 10.47:1 |
| Search blue and Gap rose are a little dark for lines on Night | Blue 4.54:1 and rose 4.75:1 on Night. Both pass, but sit below the dark-mode lightness band next to Sodium and white | By night they step up to `--night-search` `#5B9BF0` (6.62:1) and `--night-gap` `#F0679A` (6.37:1) |
| Ink and white are not hues | They fail the validator's chroma floor by design | Kept. The official voice is the page's own text color on purpose: it is the reference the other two are read against. It is also the only solid line |

### Results for the final voice colors

| Set | Surface | Color-blind separation (worst pair, target 8 or more) | Normal vision (floor 15) | Contrast |
| :-- | :-- | :-- | :-- | :-- |
| News `#C27D00`, Search `#2C7BE5`, Gap `#E0457B` | Daylight | 10.8 (rose and amber, deuteranopia) | 19.2 | all 3:1 or better |
| Same | White paper | 10.8 | 19.2 | all 3:1 or better |
| Sodium, `#5B9BF0`, `#F0679A` | Night | 13.3 (rose and blue, protanopia) | 23.2 | all 6:1 or better |

All pairs were tested, not only neighbors, because any two voices can cross on a stave. Sodium sits above the dark-mode lightness band (0.82 against a ceiling of 0.70). That is accepted: by night it is a light, and it is meant to be the brightest thing on the page.

Color is never the only signal. Each voice has its own line style (section 6), its name is printed at the end of its line, and every chart has a table.

### Day surfaces and text

| Token | Hex | Contrast on Daylight | Use |
| :-- | :-- | :-- | :-- |
| `--paper` | `#FFFFFF` | | The score sheet and cards |
| `--ink` | `#0E1525` | 16.8:1 | Text |
| `--ink-2` | `#3D4963` | 8.3:1 | Secondary text |
| `--ink-3` | `#5A667F` | 5.3:1 | Captions, axis text |
| `--gap-text` | `#B40E57` | 6.2:1 | Rose when it has to be text |
| `--rule` | `#D5DBE6` | | Hairlines |
| `--staff` | `#CFD6E2` | | The stave lines and bar lines |
| `--staff-mid` | `#9AA5BA` | | The middle stave line |
| `--focus` | `#0F64CC` | 5.2:1 | Focus ring by day. Sodium by night |

Text never wears a voice color. A small dot or line sample beside the text carries the identity.

## 4. Type

One grotesque for the site's own voice, a news serif for quoted headlines, and nothing else.

### The grotesque: Overpass

The brief named three candidates. Each was installed and measured, then set in the same specimen (city name, a sentence with figures, a large figure, a table): `design/type-specimen.png`. The text in the specimen is sample text, not data.

| | Schibsted Grotesk | Overpass | Barlow |
| :-- | :-- | :-- | :-- |
| Tabular figures (`tnum`) | Yes, but the tabular 1 has a slab foot and the commas and points sit loose, so columns look typewritten | Yes, and even | Yes, and narrow |
| Proportional figures by default | Yes | Yes | Yes |
| One variable file | 400 to 900 | 100 to 900 | No. One file per weight |
| Latin file size | 45.7 KB | 38.5 KB | about 22 KB for each weight, so 66 KB for three |
| Wider language sets | Latin Extended | Latin Extended, Cyrillic, Vietnamese | Latin Extended, Vietnamese |
| Character | Warm, built for a news publisher | Drawn from highway signage, open and plain | Slightly condensed, also from road signs |

Overpass is the choice. Its table figures are the best of the three, it covers every weight in one 38 KB file, and its origin in road signage suits a site about cities without making a show of it. Schibsted Grotesk has more personality in a headline, and its table figures are the reason it lost: this site is mostly figures.

Large figures use proportional figures. Tables and axes use tabular figures. Nothing is set in a monospace face.

### The news serif: Newsreader

Used only for a headline quoted from a publisher, so a quoted voice never looks like the site's own. It loads only on pages that quote one. Chinese headlines fall back to the reader's system serif (Songti or Noto Serif CJK): a Chinese web font would cost more than the whole page budget.

Search terms are shown as search pills: a rounded outline with a small magnifier in the search blue.

### Scale

Body text is 17px. Nothing on the site is smaller than 13px.

| Token | Size | Use |
| :-- | :-- | :-- |
| `--step-5` | 52 to 104px, fluid | Front door headline |
| `--step-4` | 44 to 72px, fluid | City name, the lead figure on an issue page |
| `--step-3` | 28 to 36px, fluid | The lead figure on a stave |
| `--step-2` | 24px | Section headings |
| `--step-1` | 20px | Indicator titles, the lede |
| `--step-0` | 17px | Body |
| `--step--1` | 13px | Captions, axis text, end labels |

Headings are weight 600 to 650. Body is 400. Everything is sentence case. There are no all-caps labels.

A local fallback face is tuned to Overpass's metrics (`size-adjust`, ascent and descent overrides), so the page does not shift when the web font arrives.

## 5. Space and layout

- Spacing is a 4px base: 4, 8, 12, 16, 24, 32, 48, 64, 96.
- The sheet is 1200px wide at most. Reading text holds to about 34rem.
- The score is one sheet of white paper on Daylight, with hairline rules between staves. It is one object with nine staves, where a grid of rounded cards with shadows would be nine separate objects.
- Corners are 3px. There are no drop shadows and no glass.
- Three reference widths: 390 (phone), 820 (tablet), 1440 (desktop). Below 896px the stave moves under its text.

## 6. Charts

### Rules

1. One axis per plot. Different units get the stave (shape only) or separate panels (real units), never a second axis.
2. The official reading comes first, attention second, the gap third: in the sentence block, in the reading order and in the layer order.
3. A card's headline uses the same measure as the line beside it, so the two can never seem to disagree. Where the line is a 12-month average, the headline is the 12-month average, compared with the 12 months before. It is never one month against the same month a year earlier beside a line of averages.
4. Every card titles itself with the indicator ("Unemployment rate") and shows the issue as its category ("Economy").
5. Every voice states the area it covers, in the key at the top of the score and again on the back of the card.
6. Every number is rendered by one component that points at the stored value it came from. Axis ticks are exempt and marked as such.
7. Every chart has a keyboard path and a table.
8. A voice that fails its own quality check is not drawn. The page says so in the same place the reading would have been, with the reason.

### Voices

| Voice | By day | By night | Line |
| :-- | :-- | :-- | :-- |
| Official | Ink | White | Solid, 2.25px |
| News | `#C27D00` | Sodium | Dashed 7 on 4 off, 2.25px |
| Search | Search blue | `#5B9BF0` | Round dots, 2.75px |
| Gap | Gap rose at 13% with rose edges | `#F0679A` | A band across the stave. A 3px strip on top in the color of the voice that parted |

### The stave

- Five lines 20px apart. The middle line is a little darker. Bar lines mark each January.
- A line may travel 3.3 standard deviations from the middle on the issue page’s stave and 2.7 in the score, which is what the open stave’s box holds. One that would go further is drawn at a smaller scale, the whole line by one factor, so nothing is cut (round 4; it used to be clipped).
- Each line ends in a 9px dot with a 2px paper ring, and its name. Names are nudged apart when lines end close together, with a short leader back to the dot.
- One ink line runs down the left of every stave on the sheet, as on a printed score.
- The year axis sticks to the top of the window while the score scrolls.

### The playhead

Pointing at any stave runs one line through every stave at the same month, and a chip on the year axis names the month. The stave under the pointer shows its values. It is the cursor of a score: it lets a reader ask what else was happening in the city that month. With the keyboard, each stave takes focus, the left and right arrows move a month, Shift with an arrow moves a year, Home and End jump to the ends, and the readout is announced.

The readout's values are not written into the page. The build publishes the data files unchanged under `/data/`, and the playhead fetches the file for the stave being read and works out its values with the same code the build uses. A test checks that the readout at the latest month shows the same figure as the sentence beside it.

### The issue chart

Real units on real axes. One panel for the official series, one for each attention voice, sharing a time axis and the playhead. Counts start at zero. Rates, scores and concentrations fit the data. Price indices are shown as the change on a year earlier, because the level of an index says nothing to a reader. Bold lines are the 12-month averages and faint lines are the monthly figures. The headline and the playhead read the bold lines; the table has every monthly figure. Gap bands run through all the panels.

### Sentences

Built from the stored facts by template in `v3/site/src/lib/sentence.ts`. No model writes them.

- Official, yearly figures: "89,137 crimes in 2025, down from 94,747 a year earlier." The figure is set large and opens the sentence.
- Official, monthly or quarterly figures: "76,014 offences per month, the monthly average over the year to October 2026, down slightly from 77,194 the year before." This is the same measure as the line (rule 3).
- Price indices: "Up 6.2% in the year to September 2026, after a rise of 2.4% the year before."
- Attention: "10.2% of local stories in the year to October 2026, up from 9.0%."
- Gap: "February 2022 to July 2022: the official figure was getting worse while search interest was falling." A gap sentence says what moved and never why.
- A change under 5% of the earlier value reads as "about the same" or "slightly".

## 7. Wireframes

Built pages are the better reference. Screenshots are in `v3/docs/design/`.

### City page, desktop

```
+----------------------------------------------------------------------+
| (o) OurCityHealth                      Cities  Methods  Data  About  |  Night strip
+----------------------------------------------------------------------+
  United Kingdom
  London                                                                  step 4
  Nine issues, three voices on each ...                                   lede

  +------------------------------------------------------------------+
  | ---- Official   - - News    .... Search    [|] Gap                |  key, with areas
  | How to read a stave ...                                           |
  +------------------------------------------------------------------+
  |                          2015  2016  2017 ... 2025  2026          |  sticky year axis
  +------------------------------------------------------------------+
  | Safety                  |                                         |
  | Recorded crime          |--------------------------------o Official
  | 77,044                  |-----.....----------[||]-----o News      |  five-line stave
  | offences per month ...  |=====================[||]=======  (mid)  |
  | o News    18.2% ...     |--------------------[||]------o Search   |
  | o Search   8.8% ...     |-----------------------------------------|
  | [| Gap    Feb 2022 ...  |                                         |
  +-------------------------+-----------------------------------------+
  | Economy                 |                                         |
  | ...                     |  the same, one stave per issue          |
  +------------------------------------------------------------------+
```

### City page, phone

```
+------------------------+
| (o) OurCityHealth  ... |
+------------------------+
  United Kingdom
  London
  Nine issues ...
  +--------------------+
  | key, one per line  |
  +--------------------+
  | 2015 2017 ... 2025 |
  +--------------------+
  | Safety             |
  | Recorded crime     |
  | 77,044             |
  | offences per ...   |
  | o News   18.2% ... |
  | o Search  8.8% ... |
  | ------------o Off. |
  | ----[|]-----o News |
  | ====[|]=====       |
  +--------------------+
```

### Issue page

```
  London / Safety
  +---------------------------------------------+
  | Safety in London                            |
  | Recorded crime                              |
  | 77,044                                      |   the reading: the front of the card
  | offences per month in October 2026 ...      |
  | o News ...   o Search ...   [| Gap ...      |
  | ( How we know  <> )                         |   turns the card over
  +---------------------------------------------+

  The voices over time
  Official: recorded crime, offences per month
   80,000 |--------------------------------------   real units
   60,000 |-------------/~~~~~~~~~~\-----/~~~~~~
  News: share of local stories
      20% |-----/\_____/~~\_______________/\____
  Search: share of tracked searches
      10% |__/~~\________/\_____________________
           2015   2017   2019   2021   2023  2025
  > Show the numbers as a table

  +---------------------------------------------+
  | Do the voices move together?   [ the stave ] |
  +---------------------------------------------+
  Where the voices parted      (gap periods, newest first)
  What the search voice follows  (o crime rate) (o burglary) ...
  What coverage was about        (drafted summaries, marked as drafted; Thread 5)
  Sources                        official | news outlets | search
```

The back of the card is Night. It carries, for each voice: the full indicator name, the publisher, the area, how the series was built, its cautions, the agreement figure for the news labels, and any publishing check that is still open.

### Front door (Thread 3 builds this)

```
+----------------------------------------------------------------------+
| (o) OurCityHealth                      Cities  Methods  Data  About  |
|                                                                      |
|      How is your city doing?            . .  ·   the globe at night  |
|      [ Search for a city          ]   ·  (  . · : .  )   cities as   |
|                                          ·  ' . · '      Sodium lights|
|      Three voices: official ---  news - -  search ...                |
+----------------------------------------------------------------------+
```

- Night `#0B1026` background, white text, Sodium lights. The night voice colors from section 3.
- The headline layer is wiped away by the pointer or a finger to show measured data beneath (the liquid reveal).
- Choosing a city dives into it, night to day, in under 1.5 seconds, and lands on the city name at the top of the city page. Any key or tap skips it.
- A still image stands in before the globe loads and where WebGL is off. The search box works without the globe.

### Question page (Thread 8 builds this)

One question, one answer: the question as the heading ("Is crime going up in London?"), the lead figure and its sentence, the issue chart's official panel, then the stave and a link to the full issue page.

## 8. Motion

Each effect is tied to a meaning, has a version for reduced motion, and has a keyboard path. Nothing takes over scrolling outside the front door and the story.

| Effect | What it means | Reduced motion | Keyboard | Built in |
| :-- | :-- | :-- | :-- | :-- |
| Lines draw in from the left when a stave comes into view (1.1s) | Time runs left to right | Lines are simply there | Not needed | Thread 2 |
| Gap bands wipe open after the lines (0.5s) | The gap is what is left once the voices are drawn | Bands are simply there | Not needed | Thread 2 |
| The playhead across all staves | The same month in every issue | Unchanged: it follows the pointer and does not animate | Arrow keys, Shift, Home, End, Escape | Thread 2 |
| The card turns over (0.48s) | The claim and how we know it are two sides of one thing | The sides swap with no turn | A real button. Escape turns it back. The hidden side is inert | Thread 2 |
| Liquid reveal in the hero | Under the headline is the measured data | A static split | A toggle button | Thread 3 |
| Dive from the globe into a city | Night to day: from the overview to the reading | A cut | Enter on a city. Any key skips | Thread 3 |
| Momentum on the globe | The globe is an object | No momentum | Arrow keys rotate | Thread 3 |
| Lights re-form as three lines, once | A city's lights are these three voices | A cut | Not needed | Thread 3 |
| The methods chart assembles itself | The real pipeline steps, in order | All steps shown at once | Step buttons | Thread 8 |
| Long exposure on the front door: at Fast each city light stretches into a line | On this site a city is a light and a voice is a line. Turned fast, the lights become lines, as in a long exposure taken from orbit | The Earth does not turn, so there is no dial and no trail | The dial is a group of three choices: arrow keys, Home and End | Section 20 |

Not used: hyperspace tunnel, genie scroll, cylinder carousel.

Without script, every page still reads in full: lines are drawn, the card shows both sides one after the other, and the table is in a native disclosure.

### Sound

Not built. The brief allows optional sound, and an opt-in Listen button on each stave was proposed. Cayden decided against it on 7 December 2026.

## 9. Budgets

From the brief, for city, issue and question pages.

| Budget | Limit | Where it stands (city page) |
| :-- | :-- | :-- |
| WebGL | None | None. No canvas element on the page |
| Script | Under 150 KB | About 4 KB, in one file |
| Largest paint | Under 2 seconds on a mid-range phone on 4G | Measured in CI by Lighthouse |
| Layout shift | Under 0.05 | Measured in CI by Lighthouse |

Charts are drawn at build time as SVG. The only script is the playhead, the draw-in and the card. Fonts are self-hosted, the main face is preloaded, and no request leaves the site's own origin.

CI fails a pull request that breaks a budget. Two steps in `.github/workflows/v3.yml` do it:

- **Lighthouse** (`v3/site/lighthouserc.json`) loads each city page and one issue page per city three times with its default phone profile (a mid-range phone, 4G at 1.6 Mbps, processor slowed four times) and fails on a median largest paint over 2 seconds, layout shift over 0.05, script over 150 KB, or an accessibility score under 0.95.
- **The first frame holds the whole first screen.** The front door, a city page and an issue page each end their opening block with an empty marker, `#opened`, and the layout holds the browser's first frame until the page has arrived that far (`opened` in `Base.astro`). A page that arrives in pieces therefore never shows its masthead a frame ahead of its name. A page test sends each page 2,000 bytes at a time and fails if anything the browser counts as the largest paint is painted after the first frame. A new page type sets its own marker; without one its first frame is whatever has arrived.
- **Browser checks** (`v3/site/tests/pages.spec.ts`, at desktop and phone size) fail if a page creates a canvas or asks for a WebGL context, loads anything from another origin, scrolls sideways, cannot be driven from the keyboard (the playhead and the card), animates under reduced motion, or hides content when script is off. They also check that the playhead at the latest month reads the same figure as the sentence beside it.

## 10. Accessibility

- Contrast: body text 16.8:1, secondary 8.3:1, captions 5.3:1, every line 3:1 or better against its surface.
- No information by color alone: line style, a printed name at each line end, and a table.
- Every chart takes keyboard focus and reads its values through a live region.
- A skip link, one `h1` per page, headings in order, landmarks.
- Focus rings are 2px, in blue by day and Sodium by night.
- Reduced motion is respected by every effect (section 8).
- The table on the issue page is the full equivalent of the chart: every stored value, with row and column headers.

## 11. Words

- Plain words. No jargon is shown to the public: the site says "drawn against its own average", and the term for that stays in the technical methods page.
- "Free and non-commercial". "Checked by three independent models and against publishers' own sections" once that is true of the data: the study data shown now was checked by a second independent model, and the page says exactly that.
- Gaps are described and never blamed on anyone.
- A voice that is not shown always says why. When a voice is left out for the whole city (London's search figures cover England, which is wider than the city), the key at the top of the score says so once and the staves carry two voices.
- While the publishing checks are still being calibrated, every page carries a short preview note, and each issue lists which voices have a check still open.

## 12. Where this differs from the brief, and why

| Brief | Here | Why |
| :-- | :-- | :-- |
| Sodium is the news voice | Sodium by night, `#C27D00` by day | Sodium fails contrast as a line on a light page (1.66:1) |
| Eight staves | Nine | The final issue list is eight issues with official indicators plus Governance, which has attention only. Governance gets a stave with two voices |
| "The official line and the attention lines on one chart" on the issue view | One figure with a panel per voice on a shared time axis, plus the stave, which does put them on one chart | Real units cannot share a y-axis honestly. The stave is the one-chart view; the panels are where the real numbers are read |
| Starfields are on the avoid list | The globe at night has city lights and no stars | As the brief says |

## 13. Decisions made here

- Overpass and Newsreader, self-hosted.
- The stave rule: each voice against its own average, five lines one standard deviation apart, up means worse or louder, lower-is-worse indicators drawn upside down with a note.
- Every monthly point on a stave is the average of the 12 months ending there.
- The playhead across all staves.
- A Night header strip on day pages.
- Charts are build-time SVG stretched to the column, with HTML labels, so text stays sharp at every width and the page needs almost no script.
- Until the publishing checks are frozen (`gates_frozen` in the data), a voice with sound data is drawn and marked as having a check open. Once they are frozen, only published voices are drawn. This switch is read from the data, not set by hand.
- Two checks are already decided and are not treated as open: the search area must be the city or a named metro area, and the share of stories about the city is not lowered to let a city pass (Cayden, 7 December 2026). A voice that fails one of them is not drawn, even in preview. The list is `decidedChecks` in `v3/site/src/config/site.ts`.
- Preview and launch (Cayden, 7 December 2026): in preview a voice that fails a check still under calibration stays drawn with its "check still open" note. At launch the gates are frozen in `v3/pipeline/config/gates.yml`, the data is rebuilt, and every voice that fails a gate is hidden with no change to the site. Tried on 7 December 2026 with the flag set by hand in a copy of the data: no failing voice was drawn and no "check still open" note was left.
- Credit lines. An issue page shows the source's credit line under the headline figure and again under Sources with its terms of use, in the source's own wording where the data file records one (`source.attribution`, data contract 1.2) and as "Source: publisher" where it does not. The city page lists each distinct credit line once, under the score, because its rows are summaries that link to the issue pages.
- A city with official figures only says "No news figures for this city yet" and "No search figures for this city yet" in the key and under Sources. Pages for those cities are Thread 8's to design; these lines only keep the shared components honest until then.
- A rate below one is written with two decimal places and axis labels take as many places as their step needs, so 0.16 against 0.15 does not read as "0.2, up from 0.2".
- Gap bands follow the v3 rule (`v3/docs/ALIGNMENT.md`, Thread 7) and are no longer the study's provisional measure. A band is drawn only for a gap listed under `gaps` in `gaps/{city}.json`. A run listed under `tests` is not a gap and is never drawn. Where the list is empty no band is drawn, which means no gap could be confirmed, not that the voices agree.
- The build publishes `v3/data/` unchanged under `/data/`. The playhead reads from there, and the Data page (Thread 8) can link to the same files.

## 14. Sign-off

**Changed later on 7 December 2026.** Cayden kept the sign-off for the idea (three voices as a score) and withdrew it for how the pages look. The city page and the front door are being redrawn in an art direction thread: one large full-width score with eight staves on one shared time axis, no cards, the plain sentence in large type. Treat the layout, cards, wireframes and motion in this document as the first version, not as approved. What stays as the base: the tokens and their test results, the stave rule, the headline rule, the trace convention, the budgets and the checks. He also lifted two limits where the design earns it: WebGL is allowed in a city page's first screen if it loads after first paint and has a still fallback, and the front door's script budget is 300 KB. Reduced motion, keyboard and no-script fallbacks stay.

The first sign-off, Cayden, 7 December 2026:

1. The concept is signed off as built: the score, the stave rule (up means worse or louder, lower-is-worse lines drawn upside down with a note) and the day page with the Night strip.
2. No sound.
3. Every card's headline must use the same measure as its chart. This is rule 3 in section 6 and applies to every card on every page, including the question pages Thread 8 builds.

## 15. Art direction: what changed and what stands

Sections 1 to 13 describe the first version. The idea in them stands: three voices drawn as a score, each against its own average, with the stave rule, the headline rule, the trace convention, the budgets and the checks. How the pages look was redrawn on 7 and 8 December 2026 in an art direction thread, reviewed round by round by a separate reviewer acting as an Awwwards juror. Sections 15 to 25 describe the pages as they are now and replace sections 3, 4, 5, 7 and 8 where they differ.

Cayden's decisions that shape these sections:

- The front door is the Earth at night. Two other directions (one sentence per city, and a score that plays) were built and stopped.
- The next step after choosing the door was to take things away. One big moment per page: the front door has the fall, the city page has the arrival. Nothing else moves unless the visitor causes it, and no two effects run at once.
- A first screen holds at most five things, counting separate blocks of text and anything that moves by itself once the load moment is over. The reviewer counts this at 1440 by 900, 1920 by 1080, 1280 by 720, 820 by 1180 and 390 by 844.
- The city page is a cool daylight, so falling from night into the page reads as dawn.
- A closed stave draws only the official line. News and search appear when the stave opens.
- The display serif is for the few big moments. Numbers, labels and anything under 20px are in the sans with tabular figures.
- No text sits on lights without protection.

Pages:

| Page | First screen | Its one moment |
| :-- | :-- | :-- |
| Front door `/` | Wordmark, menu, the key of the three voices over the search field, one city label, one line of instruction | The fall into a city's light. On load the lights come on region by region over about a second and a half. |
| City page `/{city}/` | Wordmark, menu, the city's name, one caption that is also the legend, "Read the score" | The arrival: the light breaks into points that settle onto the city's lines. On a direct load, one line draw. |
| Issue page `/{city}/{issue}/` | Wordmark, menu, breadcrumb, the measure's name, the figure sentence ending in "How we know" | None of its own. Each reading turns over when asked. |

## 16. The city page is one score

There are no cards anywhere. A city page is one graphic: every issue's stave on one shared time axis, read from the top. The first screen is the city's name fitted to the window, with the lines of its lead issue drawn edge to edge under it. The lead issue is chosen by one rule in `src/lib/finding.ts` (the longest gap, ties to the most recent), never by hand. The caption under the lines names what they are and uses the line marks themselves as the legend. A second way of writing a city's name, where the data has one, is given once in the closing section of the page.

Below the head comes "How to read it": one sentence in the display serif that uses the three line marks inline, and three short notes. Then the score (section 22), then a closing section with credits and what is not shown here yet.

**Cities with official figures only** (107 of the 110 today) are designed as their own case, not as a three-voice page with parts missing.

- A yearly figure is a point, joined to the next by a straight line (`.note` in `global.css`; `notes` on a voice in `src/lib/score.ts`). The points say how many figures there are.
- With no gap to lead with, the line behind the name is the issue where a voice shown on the page most clearly moved with the official figure (`clearness` in `src/lib/alignment.ts`, Thread 8 part 5); with no published pair, the issue whose official line has the most figures to draw. A yearly line standing alone there is drawn over its own years (`ownWindow`), and the caption names them: "the official figure, one point a year, 2015 to 2023", the years taken from the stored periods.
- The key says how many staves there are and why ("one for each issue with figures to draw"), says what a point is, and names the issues with too few figures once, each a link to its page. Those issues get no row.
- A city with nothing to draw since the score begins has no chart at all: an empty staff behind its name, a sentence giving the year of its newest figure, and a list headed "The figures so far" in place of the score.

## 17. Colour

By day (city and issue pages):

| Token | Value | On Daylight | Use |
| :-- | :-- | :-- | :-- |
| `--daylight` | `#f3f6fa` | | Page |
| `--ink` | `#0c1524` | 16.9:1 | Text, the official line |
| `--ink-2` | `#3b4759` | 8.7:1 | Sentences |
| `--ink-3` | `#566275` | 5.7:1 | Captions, axis text |
| `--voice-news` | `#b06e00` | 3.8:1 | The news line (never text) |
| `--search-blue` | `#2466cc` | 5.0:1 | The search line |
| `--gap-rose` | `#d63a71` | 4.1:1 | Gap marks (never text) |
| `--gap-text` | `#b40e57` | 6.2:1 | Rose where it is text |
| `--rule` / `--rule-strong` | `#d3dbe6` / `#a3afc0` | | Rules |
| `--staff` / `--staff-mid` | `#c6d0dd` / `#8794a8` | | Staff lines, the average line |

The first version's warm paper was replaced: Cayden's note was that cream paper with a high-contrast serif is the most common look of generated pages, and the brief's own Daylight is cool. The film grain went with it. By night (front door) the ground is `#05070d`, text is white, news is Sodium `#ffb23f`, search is `#5b9bf0`. The arrival's light runs from `#fff6e2` at the city to `#ffd48f` at the far corner and is the only warm colour on a day page.

A gap is a plain rose wash with a cap in the colour of the voice that parted. On a closed stave it is a small tick under the line.

## 18. The shell

- Masthead: the mark and the wordmark, then the links. The mark is the ring: three arcs of the same length round one city's light, solid, dashed and dotted for the three voices (`src/lib/ring.mjs`; the favicon has its own cut for 16 px). The wordmark is "OurCityHealth" in the headline serif, set at 72% width and weight 430 so it holds at 25 px, from its own 1.6 KB font cut (OCH Wordmark). Cayden picked both on 2026-12-10 from the sheet in `v3/docs/logo/`. The links: Cities, Rankings, Find and How to read it. On a phone the links fold into one Menu button. Without script they stay as links.
- Cities opens the city index over the page: every city's name with the marks of the voices it has. It holds focus while open and gives it back when closed (to the menu on a phone).
- A page turn is a cross-document view transition. With reduced motion there is none. Its opt-in is a line of style in the head of every page (`layouts/Base.astro`), because the browser reads it at its first frame and drops the turn if it is still on its way in a stylesheet.
- The footer says "Free and non-commercial.", that every number is computed by code from a public data file, links to the data, the code and the issue tracker, and carries the sound switch (off until asked for) and the night lights credit.
- "This goes somewhere" is a plain underlined link. The short line ending in a dot is used once, on the globe's city label.

## 19. The motion budget and the seven effects

One big moment per page. Everything else moves only when the visitor moves it, and never two things at once. There is one exception, Cayden's own (14 December 2026): left alone, the front door's Earth turns slowly by itself. It is the row before last in the table, and the long exposure (15 December 2026) is what the visitor can make of it.

| Effect | Where | How it fits the budget |
| :-- | :-- | :-- |
| Liquid pointer reveal | Front door | Caused by the visitor. A drop of four linked blobs follows the pointer with a soft edge that trails and settles, and brightens the lights under it. Pointer devices only; a touch screen has none. |
| 3D fly-through | Front door | The front door's one moment: the fall into a city's light, started by choosing a city. |
| Drag momentum | Front door | Caused by the visitor. The globe keeps turning after a drag and slows to rest. |
| Particle disintegration | City page | The city page's one moment, joined to the fall so the two read as one: the light breaks into points that settle onto the city's lines. |
| 3D flip | Issue page | Caused by the visitor. Each reading turns over to say how we know. The city page has no cards, so the flip went to the issue page, and it is the text itself that turns. |
| Clip path reveals | City and issue pages | Tied to the scroll position, never to a clock: staves, chart lines and section rules are drawn as far as the page has been scrolled, and stay drawn. On a direct load the city page draws its head lines once; that is its load moment. |
| The Earth's own turn | Front door | The one thing that moves with no cause, by Cayden's decision. It starts after the lights are on and stops at once for anything the visitor does (section 20). It never runs with another effect: the drop, a drag, a turn to a city and the fall each hold it. |
| Long exposure | Front door | Caused by the visitor, who alone can choose Fast on the dial. It is the turn itself at another speed, so it is still one thing moving: the lights' trails, the first light on the limb and the stars are all drawn from the turn and end with it (a trail within the 0.45 seconds its shutter is open). While trails show, the three lines and the label are put away, so lines are never drawn twice. |
| A page that assembles itself | Methods page | The Methods page's one moment, caused by the scroll (Thread 8). One real stave is built step by step beside the words: the published figure in its own units, its twelve-month average, then the turn to the staff, the other voices and the gaps. Each part is drawn as far as its step has been read and comes back out on the way up. Reduced motion: each part is in or out. Without script: the finished stave. |

At rest nothing on any first screen moves: no running animation, no frame loop, no WebGL draw. The globe draws a frame only when something changes. On the front door "at rest" now means the Earth's own turn is off or waiting: set to Still on its dial, held by the visitor, in its wait after the visitor's last act (six seconds, or two after a mouse that was only moved), with reduced motion, in a hidden tab, in print, or with less than half of the first screen in view. While it turns the globe is drawn every frame, and that is the only thing that is.

Reduced motion: no fall, no arrival, no draw, no turn animation, no view transition, and the Earth does not turn by itself. Every state is simply there.

## 20. The front door

A raw WebGL globe of the Earth at night (NASA Black Marble 2016), 300 KB script budget, started after first paint. Without WebGL or script the same view is a still image and the search still works.

- Framing: it opens on the night side, on a city chosen on purpose. The visitor's region comes from the browser's time zone, read locally and sent nowhere; without one it is Europe to Asia. The city is the page with the most voices nearest that region (today New York, London or Hong Kong), and it is seated where the most light is in the clear and the least is under the headline. The globe is larger than the window so the lit surface fills it, the city glow is lifted from the Black Marble image, and the limb has a thin line of atmosphere. A phone has its own framing with the lights above the headline.
- Load moment: the lights come on region by region over about a second and a half. No loader.
- Headline (Cayden, 10 December 2026: the three display lines were too much text): a small key in the reading size, "What the figures say / what the news covers / what people search for", each label ending in a short sample of its voice's line (solid, dashed, dotted). The three samples stand in one column and the drawing carries each line on from its sample to one city's light. Under the key, one display line is the search field ("in your city"), which ends the sentence the key begins. No rule runs under the words. From the top of the key down, the words take 28 to 36% of a desktop window's height (about half before) and 21 to 27% of a phone's (28 to 34% before); the globe has the rest.
- Search: answers for cities with a page, and for places without one it names the nearest page when one is near, or says there is none nearby.
- Lights with a page are ringed. One city label is shown at a time. No text sits on lights: under the headline, the instruction and the label the lamps are put out in the picture itself, with a soft edge and no shade laid over them, and the label takes the darkest side of its city. Where no place beside the city is clear of the masthead, the window's edge and the lines (a city in the top corner of a phone's window), the label is left out until there is one; the lines still run to the city.
- The lines stay attached. After a turn they take the nearest page in view, a city clear of the limb before one seen edge on. With no page in view the instruction says so and names the nearest as a button that turns to it.
- The Earth's own turn (Cayden, 14 December 2026). Once the lights are on and the opening view has been held for a little over a second, the view moves from east to west, as the Earth looks from a fixed sun: the ground goes from left to right. It comes up to speed over three seconds. The speed is one turn in five minutes (`TURN` in `src/scripts/front.ts`); four was the starting point, and at four the city the page opens on had left the picture twelve seconds after the lights came on. The three lines and the label travel with their city, with no lag, and when it turns out of reach they move to the next city on the side the turn brings cities in from, so they stay with it longer. That passing makes no sound.
- It gives way. A press, a tap, a drag, a key, a typed letter and focus coming to the first screen stop it at once, and it eases in again six seconds after the last of them. A mouse moved across the first screen with no button down stops it only while it moves: it eases in again two seconds after the mouse comes to rest (more than three pixels is a move; less is a hand's tremble). It stays stopped for as long as a pointer lies where a click would open a city, which is on a ringed light's own target (26 px from its middle), on the city's label or on the nearest-city button; for as long as the keyboard's focus is on the globe, the label or that button; and for as long as a name is in the search field. A mouse left lying anywhere else on the globe, beside a light with no page or between ringed ones, holds nothing, so the turn starts under it (Cayden, 15 December 2026: a mouse usually comes to rest on the globe, and the turn often never started). A pointer lying still while the Earth turns under it takes no light, and what the turn has carried under it (a ringed light, the label, the nearest-city button) holds nothing, also once a key or a tab coming back has stopped the Earth for a moment: the place is the pointer's own again when it next moves by more than three pixels. A page scrolled under a still mouse moves the pointer's place with it, and a mouse that comes back onto the first screen has moved, wherever it comes back. The shell goes by the same measure when it fetches a link's page ahead: a mouse that has moved more than three pixels and lies on the link, never a tremble, and never the first the page hears of a mouse.
- It has a dial (Cayden, 15 December 2026). The instruction ends in three choices on a line of their own: Still, Slow and Fast. Slow is the turn above and is what the page opens on. Fast is one turn in 45 seconds (`FAST`), and only the visitor chooses it; nothing in the page does. Still stops the Earth, which is the way to stop motion that starts by itself and runs for more than five seconds (WCAG 2.2.2); the dial took the place of the "Hold it still" switch, whose job that was. The choice lasts for the visit and nothing is stored. The speed eases from one step to the next over a second, with no stop between Slow and Fast, and a choice of Slow or Fast sets off at once with no six-second wait, because choosing a speed is asking for the turn. The chosen step is white with a Sodium point before it, so it is not told by colour alone; the others are grey and underlined as things to press. It is one group to a screen reader ("How fast the Earth turns", three choices, one of them checked), one stop for the Tab key, and the arrow keys, Home and End move the choice without wrapping round. Each word has a target 44 px high. One place takes part of it: over a view with no page on a phone under 370 px wide, the nearest city's name stands straight over the last step, a line above it. There the name is laid over the dial and its own target ends with its line, so each keeps the whole of its own word, the name with 31 px of height and the step under it with 32 (break pass, 15 December 2026; as built the lower part of the name was Fast's to press, and a tap on "Lima" set the Earth going at Fast). Everything that stops the turn still stops it at Fast, for the same times, with one exception found by the design review (15 December 2026): a mouse moving on the dial itself holds nothing, as a press and a key there hold nothing, so a hand going from one step to the next sees the speed ease and never sees the Earth stop; and the drop closes over the dial as it does over the search field, so no lit round stands behind the three words while a mouse rests there. The dial is in the page only where the Earth turns: with script, with WebGL and without reduced motion, decided in CSS so the instruction has its full height at first paint.
- The long exposure. Faster than Slow, each light draws out into a line along its way, as city lights do in a long exposure taken from orbit. The length is what a shutter open for 0.45 seconds records of the speed above Slow (`EXPOSURE`): how far the turn has carried the ground past Slow in the last 0.45 seconds. That is nothing at Slow and at Still, about three degrees of ground at Fast, and in between while the speed eases. Because it is what the shutter holds and not the speed of the moment, nothing cuts a line off: when a hand stops the Earth at Fast, each line draws back into its light over the 0.45 seconds, at the speed the light had, and then there is none (design review, 15 December 2026; before it, a moved mouse took every line away between one frame and the next). The head of each line is the light itself, as sharp as at rest, and the line thins and fades behind it. It is drawn in the two passes the globe already has, with no extra pass and no second image: the picture of the Earth reads the night lights again at up to twelve places back along the turn (eight on a phone, fewer where the picture has been made smaller, and where frames run long at Fast the readings are cut before the picture is, down to four), from a coarser level of the same image so the places join into a line, and each city's own point of light is drawn as a short tapered stroke from where it was to where it is. A ring round a light with a page fades as its light draws out. While trails show, the three lines, the city's label and the "no page in view" instruction are put away (a quick fade), and nothing on the Earth opens a city: the label cannot be pressed, and a press that lands on the globe while trails show stops the Earth and chooses nothing, because the rings are faded and nothing then says which light has a page (break pass, 15 December 2026; as built such a press opened whichever city with a page lay within a finger of it, seven of ten taps along the latitudes of northern Europe on a phone). They come back to the city in view once no line is left: 0.45 seconds after the speed is back to Slow, or after something has stopped the Earth.
- First light. The limb's thin line of air turns warm on the right-hand side, the side the cities are carried toward: faint at Slow, strongest at Fast, absent at Still. The right is the morning side because of which way the Earth turns. The sun stands still, behind the Earth as the page shows it; the ground moves from left to right, which is west to east; so the right-hand limb is where the night side turns into the day and the left is where the evening comes round from. The colour is the arrival's far light (`#ffd48f`, section 17), the one warm light the site already has for "a city in daylight".
- Stars. Behind the Earth, a sparse field of small cold points (about one to every 95 by 95 px of sky), fixed for the visit: no point changes brightness, ever. They drift with the turn at a twenty-fifth of the ground's speed, so the Earth reads as turning in front of something far away. Each frame carries them on from where they are by what the Earth has turned since the last, so a change of window leaves them where the turn put them (break pass, 15 December 2026; as built they were placed afresh each frame from the whole turn so far, and a window made a tenth narrower after forty seconds at Fast moved them 38 px). They are drawn by the same pass as the Earth from a fixed pattern (no image, no request), are put out under the masthead's words as the lamps are under the headline, and are absent at Still, with reduced motion, for the still picture and until the lights come on.
- It stays off with reduced motion (also when the setting changes while the page is open), without WebGL, for the still picture's own screenshot (`tools/still.mjs`), in print, in a hidden tab, while the browser has taken the picture's memory back, and when less than half of the first screen is in the window (half of the window, where the window is the smaller): a strip of the globe above the story does not keep the whole globe drawing. Out of view and while it waits the page asks for no frames: a timer brings the turn back, not a loop.
- Nothing in the layout moves with it. The instruction keeps one line in every state (a phone has a shorter wording for a view with no page, and a phone under 400 px wide two shorter still, so the longest city's name fits; and where the whole instruction would take a second line it ends sooner: for a mouse after "its city" in a window under 53rem wide, for a finger after "a ringed light" under 370 px; each wording is shown only where it has at least 4% of its line to spare in the browser that sets it widest, because browsers differ by about 3%), the dial has its own line below it (on a small phone held sideways, where there is no height for one, it ends the instruction's line at the right edge), choosing a step changes no word's width because the mark of the chosen step is a point in room every step keeps, and the label moves by transform. A view with no page gets the same instruction whether the visitor or the turn brought it, and the city it names is kept current as the Earth turns.
- The drop, the drag and the fall are in section 19. Close to the ground the image is read as a smooth surface, so the end of the fall is soft light and never blocks. Keyboard: the globe takes focus, the arrow keys step from city to city, Shift with an arrow turns the Earth freely, Enter opens the labelled city or turns to the nearest one when none is in view.

## 21. Daylight and the arrival

The fall ends by filling the window with the city's light. The city page opens on that same light, drawn first in CSS so nothing flashes, then by a small WebGL canvas that erodes it from the far edges inward and sends points from around the fall point to their places along the head's lines. The lines are shown once, when the points have landed; they are not drawn a second time. It takes about a second and a half, and any key or press ends it at once. `src/scripts/arrive-light.ts` holds the light's colours and shape for both pages, so the last frame of one and the first frame of the other match.

The night-to-day turn is the point: the front door is night, the page you fall into is day.

## 22. The score

`src/components/Score.astro`, `src/styles/score.css`, `src/scripts/score.ts`.

- Every stave is a thin row that stays in view: its name in a column on the left, the average line, and one line, the official figure (or the first voice where there is none). Gap months are small rose ticks under the line. Yearly figures are points on the line. An issue with nothing to draw has no row; the key names it (section 16).
- The stave being read is drawn large at the top of its reading: five staff lines, every voice, gap washes, and a label at the end of each line. It sits on the same time axis as the rows. Rows above and below stay stuck to the top and bottom of the window, so the whole city is always in sight.
- The reading under an open stave is the figure and its sentence in the sans, with attention and the latest gap beside it. The measure's name is a link to the issue page and stays pinned for as long as its own words are on screen, then leaves with them. What scrolls up under it passes under a soft edge.
- The names at the ends of the open stave's lines sit beside their dots: the middle one level with its dot, the others moved only as far as the type needs.
- Drawing is tied to scroll: rows draw as the score comes into view, and an open stave draws as its reading is scrolled through.
- The playhead: move along any stave, or touch it, and every stave reads out that month. On the keyboard, arrows move a month, Shift with arrows a year, Home and End go to the ends, Up and Down change stave, Escape leaves. The values come from the published data files, so the trace test covers them.
- A short, wide window (under 46rem high: a small laptop with the browser's bars showing) still holds the chart, the figure and every note of the open stave between the rows pinned above and below. The open stave takes the height the opening has left after the measure's name and the words; with a mouse the rows thin to 18 pixels at least; and the words are set in two even columns with the notes under the figure. A test opens every New York stave at 1440 by 700, 1366 by 657 and 1100 by 600.
- A phone (under 44rem wide), at the 630 to 750 px of height its browser leaves: the stave being read gets the room. The rows thin as the screen gets shorter, from 30 px to 13, and the names with them, to 11 px. Then the stave drawn large gives up height, from 8.5rem to 5rem. The sentence sets with the screen, 18 to 24 px. The words keep 12 px gaps and two notes in a row sit 6 px apart. All of it follows `svh`, never a height query, so nothing changes as the browser's bars come and go, and all nine rows stay pinned. A test opens every New York stave at 390 by 660, 360 by 672, 412 by 700 and 390 by 745.
- In windows under 36rem high the score falls back to plain flow. The line is 39.5rem where the rows cannot thin (a touch screen), 40rem where the window is also under 60rem wide, and stays at 34rem on a phone, so the page does not change shape as the phone's browser bars come and go.

## 23. The issue page and the reading that turns over

The head is the breadcrumb, the measure's name in the display serif, the official line alone drawn edge to edge (the attention lines where an issue has no official measure), and under the line's end the sentence that reads it, ending in its own control, "How we know". Pressing it turns the sentence over in 3D about its middle line. The back is short: what the measure is, who publishes it and for what area, any check still open, and a link to the long form in Sources ("How it is built" and "Keep in mind", where a source's own name for a column or a table is set as a reference). Turning moves nothing else: the line is held where it was drawn, the head keeps its height and the page does not scroll. News and search each have a reading that turns the same way.

It is the text that turns: no box, no radius, no shadow, no card. The side turned away is `inert`. Focus follows the turn. Without script both sides are in the page one after the other. With reduced motion the sides swap with no turn. `src/components/Turn.astro`, `src/scripts/turn.ts`.

Below: the voices over time in real units (one panel per voice, shared time axis, no dual axes) with the table behind it, the same lines on one stave, where the voices parted, what the search voice follows, and sources. Section headings are in the sans, in the margin. A part's note sits in the margin under its heading (`.block__note`), so the column beside it holds only the drawing or a few lines of large type. Where the voices parted is a ledger in the reading size with three columns (when, official figure, attention); the row's joining words stay in the page for a screen reader and come back into view under 40rem, where each row is its dates and then the plain sentence. The searches followed are set at the same size. Sources stays small: it is the colophon.

Where a city has official figures only, the page does not speak of voices that are not there. The title is the measure's name. A yearly line is drawn over its own years, in the head and in the chart, with a point for each figure and that figure's year under it on the axis; the chart is headed "The figure over time" and its caption says what a point is. There is no section on whether the voices move together, and Sources says once that there are no news or search figures for the city yet. An issue with no figures is one sentence and a link back to the city. An issue whose figures are too old to draw is headed "Every figure collected" and lists each one in an open table.

Where a city has news only (2026-12-12), it is the same page with the news line in the official line's place. The title is the issue's name and "in the news" ("Transport in the news"), so the page is not read as how transport is doing. The head draws the news line edge to edge, and the sentence under it leads with the share of local stories about the issue over the latest twelve months, the same measure as the line. "How we know" turns to how stories are counted and checked, with a link to the outlets in Sources. It states how many stories the models checked in the city and how many in each language group, and which languages the agreement figure is worked out for, all read from the validation data. The chart is headed "Coverage over time", and there is no separate section on attention, because the head has said it. An issue whose news is not shown is one sentence with the reason and one link, to where the check is described; the breadcrumb above the title is the way back to the city. On the city page the head's line is the issue covered most over the latest twelve months, the score starts at the first news month, each open stave leads with the news figure, and the key says what one line can tell: how much an issue was covered, not how the city is doing. The key also lists the issues with no line by the check that hid them, so the cause is read once on the city page.

Where a city's news failed the about-the-city check, the list of what each voice covers says so in one line with a link to the limits page, in the place where a city with no news says there are no figures yet. Where it failed a counted check instead (too few outlets in some months, too few stories in a typical month), the same place says which in one line, with a link to the news paragraph of the Methods page, so a city's own page and the status page agree. That list has an entry for each of the three voices on every city page, with its line mark: what the voice covers, or that there are no figures from it yet. Nothing about one voice is set as a loose line under another's entry.

A news line hidden by the steady-outlets check says only what the check found: the line does not read the same when only the outlets present in nearly every month are counted. Where the sentence can be turned over, "How we know" describes that check and gives what it measured for the issue.

## 24. Type

- Display: Noto Serif Display Variable, condensed and light. It is used for a city's name (fitted to the window), a statement (`--d-say`: the front door's headline, the story's lines, an issue's title, the footer's line), and a statement at reading distance (`--d-quote`: the key to the score, the closing section's heading). The city index sets its names in it as well.
- Everything else is Archivo Variable: sentences, figures, labels, headings inside pages, tables and axes. Figures are tabular and lining. The figure that opens a reading is the sans at two and a half times its sentence.
- Sizes: body 17px, small 15px, label 13px. Nothing is smaller than 13px.

## 25. Fallbacks and checks

- No script: every page reads in full; the front door is a still with a link to the city list; both sides of every reading are in the page.
- No WebGL: the front door is the still with working search, and the still keeps the three lines and the label: the picture is taken from the live opening view together with the view it was drawn from (`tools/still.mjs`, `src/config/still.json`), and the page lays that view over the picture to find the city. The picture is fetched only then, or with no script; where the canvas runs it is never asked for. The city page has no arrival.
- Reduced motion: section 19.
- `tests/pages.spec.ts` checks, on a desktop and a phone profile: script budgets, no sideways scroll, nothing loaded from another origin, one h1, reduced motion, no script, the score's shared axis, keyboard reading of staves and charts, the playhead against the sentences, the turning reading and its focus, scroll-tied reveals, WebGL only after first paint, the front door's search and keyboard path, nothing moving at rest, no frames asked for and nothing drawn at rest on the front door (with the Earth's own turn held), the place list going in before the globe draws or puts up its picture, the first-screen count of five at five window sizes, plain links turning the page with no error, the turn of a reading moving neither the page nor the line, the sparse states of a city with official figures only, and no full Latin Extended font file being fetched.
- `tests/turn.spec.ts` checks the Earth's own turn. It reads the turn from the picture itself: every rotation the globe hands the graphics card is kept with its time, so the angle turned between any two moments is known whatever the window or the machine. It checks the opening view and its hold, the direction, the ease in, the speed and that no draw jumps; the same speed by the clock on a machine made to draw six frames a second, and no jump across a two-second stall; a whole turn back to the opening city; that a key, a press, a drag and focus in the field each stop it at once and that it starts again six seconds later; the holds for keyboard focus, a pointer on a ringed light and on the label; that the turn alone gives a resting pointer no light; under "the turn under a resting mouse", that the turn sets off within five seconds of the lights with the mouse parked over the lit United States (at 1440 by 900 and 390 by 844) or beside a light with no page, that a mouse parked on a ringed light or on the label holds the Earth and a click there opens the city, that a move with no press gives the turn back after two seconds and a press after six, that a trembling mouse is a mouse at rest, and that a label carried away from under a still mouse stops holding; the nearest-city instruction mid-turn, and that a lone city coming in beside the words takes the lines once, with no changing of places from frame to frame, turning past or at rest (the lines' reach is read with the usual instruction up, whichever is showing); reduced motion (and its change mid-visit), no WebGL, the still's screenshot, print, a hidden tab and out of view, each with frames and draws counted; and that the words, the field and the dial stay exactly where they are through a whole turn, with nothing fetched and nothing stored. Under "the turn when things go wrong" it checks what the break pass found: the turn waiting while the picture's memory is away, a press with no release, the right and middle buttons, a strip of the first screen left in view, a label carried under a resting pointer fetching nothing (and a pointer that moves onto a link still fetching ahead), and the label never standing on the masthead in a phone's top corner. Under "the resting mouse when things go wrong" it checks what the break pass on the resting mouse found: a trembling mouse and the label carried under it (the Earth turns on and the label's page is not fetched, and a real move onto the label still holds and fetches), a mouse left trembling on a masthead link since before the page opened fetching nothing, the page scrolled under a mouse parked on a ringed light (the turn comes back) and a scroll that brings a ringed light under the mouse (it holds and a click opens the city), a ringed light the turn carried under a still mouse not holding after a key or a tab coming back, a mouse back from the masthead to the place it left counting as a move, a mouse parked on a ringed light holding through a key and a hidden tab, and a label standing a few pixels from the window's edge keeping its place under a mouse that comes to it, though it is wider with a mouse on it (it moves over to stay whole in the window, and a press opens its city). The tests in `pages.spec.ts` about the opening view hold the Earth still (`holdEarth`). The helpers that read the turn are in `tests/earth.ts`, shared with the dial's tests.
- `tests/dial.spec.ts` checks the dial and what Fast shows. It reads the streak's length, the first light and the stars from the values the globe hands the graphics card, as the turn's tests read the rotation. The dial: three choices in one named group with one checked, one Tab stop, targets 44 px high; each step chosen by pointer and by key, with the Earth's speed measured after each (Still at rest with no frames asked for, Slow at the turn's speed, Fast at one turn in 45 seconds), nothing fetched and nothing stored; the arrow keys, Home, End, Space and Enter; a visible focus ring and a mark of the chosen step that is not colour; the ease between Slow and Fast with no stop on the way; giving way at Fast (a key stops the Earth at once and it comes back, to Fast, six seconds later); a mouse moved along the dial from Fast to Slow, with the Earth never stopping and no drop opening; and at 320, 360, 393, 768, 1024 and 1440 px wide, one line for the dial, one line of instruction above it, every target inside the window, and no block on the first screen moving when a step is chosen; and on a phone, at every width from 320 to 430 px and for every city with a page, one line of instruction with 3% of it to spare. The long exposure: zero streak at Slow and at Still, the length at Fast, the lines and the label put away while it shows and back at Slow, when something stops the Earth at Fast each line drawing back over the shutter's time (every draw's length against what the shutter still holds, never longer than the draw before) and no streak once that time has passed, and on a machine that cannot keep its frames the readings of each light's way coming down to four before the picture is made any smaller. First light and the stars: their strength at each step, the stars' drift as a share of the ground's speed, both off with reduced motion, and the still picture (no WebGL) with no dial. When things go wrong (the break pass of 15 December 2026, three tests that failed first): on a phone at seven widths from 320 to 430 px and for every city with a page, the whole of the nearest city's name is the name's to press and the whole of each step's word is the step's, with at least 24 px of height each, and a finger on the name at 320 px turns the Earth to that city and leaves the dial alone; a press on the lines' city at Fast opens nothing and stops the Earth, and the same press once the label is back opens it; and a window made smaller twice and put back, after twelve seconds at Fast, moves the stars by less than a hundredth of a square.
- Fonts: `src/styles/fonts.css` declares the families in an order that matters (Latin Extended first, Latin after it), and `fonts-names.css`, written by `tools/subset_fonts.py`, adds the small cut of extended letters last.
