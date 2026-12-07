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
- A line may travel 3.3 standard deviations from the middle before it is clipped.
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
- The gap bands shown now are the study's own measure and are marked provisional. Thread 7 replaces them with the v3 rule.
- The build publishes `v3/data/` unchanged under `/data/`. The playhead reads from there, and the Data page (Thread 8) can link to the same files.

## 14. Sign-off

**Changed later on 7 December 2026.** Cayden kept the sign-off for the idea (three voices as a score) and withdrew it for how the pages look. The city page and the front door are being redrawn in an art direction thread: one large full-width score with eight staves on one shared time axis, no cards, the plain sentence in large type. Treat the layout, cards, wireframes and motion in this document as the first version, not as approved. What stays as the base: the tokens and their test results, the stave rule, the headline rule, the trace convention, the budgets and the checks. He also lifted two limits where the design earns it: WebGL is allowed in a city page's first screen if it loads after first paint and has a still fallback, and the front door's script budget is 300 KB. Reduced motion, keyboard and no-script fallbacks stay.

The first sign-off, Cayden, 7 December 2026:

1. The concept is signed off as built: the score, the stave rule (up means worse or louder, lower-is-worse lines drawn upside down with a note) and the day page with the Night strip.
2. No sound.
3. Every card's headline must use the same measure as its chart. This is rule 3 in section 6 and applies to every card on every page, including the question pages Thread 8 builds.
