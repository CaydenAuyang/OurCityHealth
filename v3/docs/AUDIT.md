# Audit, browser part (Thread 10)

An independent check of the pages as built, by a thread that did none of the build work. It covers what nobody had run before: Firefox, Safari's engine, phone shapes with real touches, a keyboard, high-contrast themes, and the globe's frame rate on a real graphics card.

- Audited: branch `v3` at `de778ebe`, 9 December 2026. Fixes are on `claude/project-thread-bzrac1` (pull request 32 into `v3`). The results below are for its commit `f8b12ddd`, the last that changes the site, unless a line says otherwise. The one test change after it gives a single check more time and runs Firefox on a virtual display one test at a time (see P4).
- Run again on 10 December 2026, on `v3` at `9b5c1c66`, after pull requests 33 to 49 had changed the front door, the issue pages, the search data and the deploy. That run is the section "The second run" below. Its fixes are on `claude/project-thread-bzrac1` again, in a second pull request into `v3`. The tables in the short version show where each finding stands after it.
- Not in this part: the number-by-number check against the data files and the read of all copy against the honest-wording rule. Both wait until news and search have settled, and will be added to this file.

## The short version

Ranked. "Fixed" means fixed in pull request 32, or in the second run's pull request for F9, F10, P6 and P7, and covered by a test where a test can cover it.

### Launch blockers

| | Finding | State |
| :-- | :-- | :-- |
| B1 | On a phone the front door could not be scrolled with a finger. | Fixed |
| B2 | No real iPhone or Android phone has loaded the site. Everything below about phones comes from phone shapes in desktop browser engines. | Open. Cayden will check on his own iPhone; no Android phone is lined up |
| B3 | Nothing in the repository deploys v3. The Pages workflow on `main` still builds v2, and a default v3 build has links that break under `/OurCityHealth/`. | Answered by pull request 33 and checked in the second run. The switch itself is a launch step |

### Faults that were costing visitors something

| | Finding | State |
| :-- | :-- | :-- |
| F1 | Safari's engine fetched the full Archivo file (90 KB) on eleven page types. | Fixed |
| F2 | Safari's engine fetched the italic serif (91 KB) on the front door and every city page. | Fixed |
| F3 | Firefox fetched the full Latin Extended Archivo file (86 KB) on Find and on cities such as Łódź and İzmir. | Fixed |
| F4 | Firefox fetched the still picture of the Earth it never shows. | Fixed |
| F5 | Under a dark high-contrast theme the official line vanished from every chart. | Fixed |
| F6 | Find had two headings with the same id, and two regions with the same name. | Fixed |
| F7 | On a phone in an American time zone, a tap where the lines meet New York's light opened Philadelphia. | Fixed |
| F8 | If the browser takes the Earth's graphics memory back, which phones do to a page left in the background, the Earth stays black until the page is loaded again. | Fixed |
| F9 | On 57 issue pages the figures are in a table that scrolls inside a box. In Safari a keyboard could not reach the box, so the rows below its edge could not be read without a pointer. | Fixed |
| F10 | On a phone held sideways the front door opened on the Earth alone. The key and the search field began below the first screen. | Fixed |

### Polish

| | Finding | State |
| :-- | :-- | :-- |
| P1 | An address that is not on the site got the host's plain message. | Fixed: `404.html` |
| P2 | No tab icon, and one failed request for it on every first visit. | Fixed |
| P3 | On a slow line, Firefox and Safari can paint the masthead a frame before the page's name. | Open, small |
| P4 | Four tests could not run outside Chromium as written. | Fixed, with one note left |
| P5 | No screen reader has been run by a person or a tool. | Open |
| P6 | The test for F8 failed on a machine that draws the Earth in software, on a page that had recovered. | Fixed: the test |
| P7 | The first run's accessibility check read 26 page types and not every page, and so missed F9. | Fixed: `npm run axe` reads every page |

## The second run (10 December 2026)

After the first run, pull requests 33 to 49 changed much of what it had looked at: a deploy workflow (B3), a note under each voice and "Where the lines parted" on issue pages, search for 121 cities, a headline cut down to a key and one line, a new mark and wordmark, and CI pinned to one runner image. The same checks were run again on `v3` at `9b5c1c66`.

It found two faults (F9, F10) and two weaknesses in the audit's own tools (P6, P7). All four are fixed. B1 and F1 to F8 are still fixed on the changed pages. B2, P3 and P5 are still open.

### What was run

| Where | Browser | What | Result |
| :-- | :-- | :-- | :-- |
| MacBook Pro, Apple M4 Max | WebKit, desktop and iPhone 14 shape | The suite on `9b5c1c66` as merged | 748 passed, 156 skipped, none failed |
| MacBook Pro, Apple M4 Max | Firefox, desktop | The same | 436 passed, 16 skipped, none failed |
| Cloud (Linux, software graphics) | Chromium, desktop and Pixel 7 shape | The same | 756 passed, 147 skipped, 1 failed: P6 |
| Cloud | WebKit, desktop and iPhone 14 shape | The same, with the test change for P6 | 748 passed, 156 skipped, none failed |
| Cloud | Chromium and WebKit in both shapes, Firefox | The site built for `/OurCityHealth/` and served only under that path, as GitHub Pages serves it: 25 page types, a search from the front door, the fall into a city and the way back, a page turn, Find, two addresses that do not exist | No failed request, no request outside the path, no script error |
| Cloud | Chromium, WebKit, Firefox | Font files fetched on the front door, a city page, an issue page, Find, Łódź, İzmir, Methods and the not-found page | The same files in each engine: 83 KB, and 92 KB where a name needs the extra letters |
| Cloud | Chromium | axe on all 1,445 pages, at a desktop width and a phone width | F9 on 57 pages, and nothing else |
| Cloud | Chromium | Pictures of the front door and an issue page at 1920, 1280, 390, 375 and 320 wide and at 844 by 390, and under dark and light forced colours | No sideways scroll. The new key, mark and wordmark read under both forced-colour themes. F10 at 844 by 390 |

After the fixes. The suites ran on the pull request's first commit. Its second commit changes the key press in the table test, which was then run again by itself in every engine, and this report.

| Where | Browser | What | Result |
| :-- | :-- | :-- | :-- |
| Cloud | Chromium, desktop and Pixel 7 shape | `npm test` | 765 passed, 153 skipped, none failed |
| MacBook Pro, Apple M4 Max | WebKit, desktop and iPhone 14 shape | The suite | 754 passed, 162 skipped, 2 failed: the new table test in both shapes, which pressed its key for no time at all (see F9). With the press given a length it passed ten times of ten there |
| MacBook Pro, Apple M4 Max | Firefox, desktop | The suite | 437 passed, 22 skipped, none failed |
| Cloud | WebKit and Firefox (software graphics) | The three new or changed tests | All pass: 10 in WebKit, and 2 in Firefox, which has no phone shape for the sideways test to run in |
| Cloud | Chromium | `npm run axe`: every page at both widths | No failures on any of the 1,445 pages at either width |
| Cloud | | `npm run check`, `npm run build`, `npm run share`, `npm run links -- --share`, and the pipeline's `ruff`, `pytest`, `validate` and `trace` | All pass: 0 type errors, 1,448 pages built, 470 share pictures, 205,568 links with none broken, 297 pipeline tests, the data matches the contract, and 25,023 numbers traced with 0 problems |

### F9. A table the keyboard could not reach in Safari (fixed)

An issue page keeps its figures in a table inside a box 24rem high, and a longer table scrolls inside the box. Where there is a chart, the table is folded away under it. Where there is no chart to draw, the table is the page: 57 issue pages open on one that is taller than its box (41 on the environment, 14 on housing, one each on transport and safety).

A keyboard can only scroll a box it can put focus in. Tried on the build from before the fix: Chromium and Firefox stop at such a box with the Tab key by themselves, and Safari's engine never does, through 80 presses. So in Safari the rows below the box's edge could be read with a mouse, a finger or a screen reader's table commands, and not with a keyboard alone.

Fixed in `[issue].astro`: the box is a named region with a place in the Tab order ("The numbers as a table"). The focus mark is the site's own. Test: "a table taller than its box is reached and moved with the keyboard", which fails without the fix and runs in all three engines. It holds the arrow key for 150 milliseconds, as a finger does. Safari's engine on a Mac moves a box for as long as an arrow key is down, and a press of no length, which is what a test sends unless told otherwise, moves nothing there, not even the page. The first version of this test made that mistake and failed on the Mac while the box worked: held for 120 milliseconds the key moved the table 87px, and Page Down, Space and End moved it at once.

### F10. A phone held sideways opened on the Earth alone (fixed)

The Earth on the front door is one first screen high, and never less than 36rem (576px). A phone on its side shows 320 to 430px. There the masthead, the Earth and the city's label filled the first screen, and the key, the search field and the hint began below it: in a window 844 by 390 the field ended 516px down. The page still worked once scrolled, and an upright phone was never affected.

Fixed in `front.css`: in a window wider than it is tall and under 36rem high, the floor is 22.5rem (360px). The figure was measured and not guessed. On 18 window sizes from 568 by 320 to 1280 by 540, each opened from New York, London and Hong Kong:

- At 19rem and 21rem, in windows narrow enough for the phone layout, the city's label had no free place between the masthead and the words and was drawn over the masthead.
- At 22.5rem the label is clear of the masthead and the words in all 54 cases in Chromium and in the 27 tried in Safari's engine.
- At 24rem and 26rem the search field leaves the first screen of a window 331px high.

What is left: in a window under 360px high the hint line below the field starts under the first screen, and under 305px the foot of the field does too. A small phone on its side also keeps the headline at 40px, where the phone layout would have set it at 60 to 64px.

![The front door on a phone held sideways, before and after](audit/sideways-phone.jpg)

Test: "on a phone held sideways ... the key and the search field are on the first screen, and the label is clear of the masthead and the words", at 844 by 390 and 667 by 331 from each of the three opening cities. It fails without the fix. This is one more thing only a real phone can confirm (B2): the heights here are the ones phones report, tried in desktop engines.

### P6. The lost-context test failed on software graphics (fixed: the test)

The test for F8 counted the lit points of the Earth's picture before the graphics context was taken and after it came back, and asked for 60% of the count. A machine that cannot hold the frame rate is given a smaller picture, in steps. Chromium in the cloud draws in software and had stepped down twice by the time the context was taken: 10,759 lit points as the page opened, 3,969 before the loss, and 3,969 again after it. The Earth had come back whole, and the test failed on 37%. It passed on the Mac and on GitHub's runner, and two other threads had seen it fail in the cloud on unchanged `v3`.

The test now compares the share of the picture that is lit, which does not change with the picture's size. With the rebuild in `globe.ts` switched off it fails in both shapes with a share of 0. With it on it passed ten times of ten in the cloud, and it passes in WebKit and Firefox.

### P7. The first run's accessibility check read 26 page types (fixed)

F9 was there on 9 December. The first run's axe pass read 26 page types, none of which opens on a long table, and reported them clean. That sentence was true and too narrow. The second run read all 1,445 pages at two widths, which takes about twenty minutes in the cloud, and F9 was the only failure on any of them.

The all-pages read is now in the repository as `npm run axe` (`tools/axe.mjs`). It is not in CI, for the same reason the other engines are not: it adds minutes to every pull request, which is the operations thread's to weigh. Lighthouse in CI still applies the same rules to ten pages.

### B3. The deploy, checked

Pull request 33 added `.github/workflows/v3-deploy.yml` and builds the site for a path from the environment (`OCH_SITE_URL`, `OCH_BASE`). CI now builds and link-checks the site under `/OurCityHealth/` on every pull request.

- Read: the workflow does nothing until the repository variable `OCH_V3_LIVE` is `true`, and then runs only from `main`. It builds, checks the data and the trace, makes the share pictures, checks every link and then publishes. The v2 workflow already publishes through `actions/deploy-pages`, so the repository's Pages source should already be GitHub Actions. The Pages settings themselves could not be read from here.
- Run: the walk in the table above, in three engines, on a build served only under the path. Nothing asked for a file outside it. The not-found page arrives styled with links that work. The canonical addresses, the sitemap and `robots.txt` name the full address once.
- Not covered by CI: the browser suite runs on the build at the root, not on the build under the path. The walk above did that by hand once. If the path stays the site's address after launch, one run of the suite with `OCH_BASE` set is worth having.
- A small thing: under a project path, crawlers never read the site's `robots.txt`. They read the one at the root of `caydenauyang.github.io`, which this repository does not publish. Nothing is blocked by that. The sitemap line in it is not seen, so the sitemap would be given to a search engine by hand, or the question goes away with a custom domain.

The launch steps are in `CLAUDE.md` and `DEPLOY.md`. Nothing here touched `main`, the v2 workflow or the repository's settings.

### B2. Where it stands

Still open. Cayden chose to check on his own iPhone. On 9 December a private link was set up that serves the built site from his Mac to devices on the same network, and he was sent a short list of what to look at. On 10 December the audit refreshed what it serves to the build with these fixes. By 4:20 in the afternoon, Eastern time, its log held requests from the Mac alone: no phone had opened it. No Android phone is lined up.

### Still open after the second run

- **B2.** A real iPhone and a real Android phone on the front door, one city page and Find.
- **The launch switch** for the deploy, which is Cayden's.
- **P3.** The first frame in Firefox and Safari on a slow line.
- **P5.** Nobody has listened to a page in a screen reader.
- **CI** runs Chromium only, on the build at the root. The other engines, the all-pages accessibility read and a suite run under the Pages path are run by hand.
- **The number-by-number check** and the read of all copy against the wording rule have not been started. They wait for the news data.

## What was run, and where

This is the first run, on 9 December.

| Where | Browser | What | Result on the fixed build |
| :-- | :-- | :-- | :-- |
| Cloud (Linux) | Chromium 158, desktop and Pixel 7 shape | The site's own suite (`npm test`) | 745 passed, 147 skipped, none failed, on `d3f234d5`. The two tests changed after it pass when run again, and CI runs the whole suite on every commit |
| Cloud (Linux) | WebKit 26.6, desktop and iPhone 14 shape | The same suite (`playwright.engines.config.ts`) | 732 passed, 156 skipped, none failed, on the first commit of fixes. Not repeated after it; the Mac run below covers the last commit |
| Cloud (Linux) | Firefox 155, desktop, software graphics | The same suite | 430 passed, 16 skipped, none failed, with one test running at a time. With two at a time three full runs gave 3, 1 and 2 failures from the same four checks (see P4) |
| MacBook Pro, Apple M4 Max, macOS 27.3 | WebKit (Safari's engine), desktop and iPhone 14 shape | The same suite | 736 passed, 156 skipped, none failed |
| MacBook Pro, Apple M4 Max, macOS 27.3 | Firefox, desktop | The same suite | 430 passed, 16 skipped, none failed |
| MacBook Pro, Apple M4 Max | WebKit, Firefox, Chrome, windows on screen | Frame times of the globe through a scripted visit | 60 frames a second or the screen's own rate; table below |
| Cloud | Chromium, Firefox, WebKit; desktop, Pixel 7, iPhone 14, iPhone SE shapes | A crawl of 28 page types: script errors, failed requests, sideways scroll, layout boxes compared across engines | No script errors, no sideways scroll, boxes within a few pixels |
| Cloud | Chromium, phone shapes | Real touch swipes sent through the browser's own protocol | B1 found, then fixed |
| Cloud | Chromium | axe on 26 page types at desktop and phone width; measured text contrast from pixels; keyboard walk; widths from 320 to 1920; text at 200%; light and dark forced colours; target sizes | F5 and F6 found; the rest passes |
| Cloud | Chrome | Lighthouse, performance and accessibility | CI's ten pages, three runs each, on the commit before F8: every budget passes. Largest paint 0.9 to 1.1 s (limit 2 s), layout shift 0.005 at most (limit 0.05), script 6 to 24 KB (limit 150 KB), accessibility 100 on all ten |

A skipped check is one written for the other shape (142 checks choose desktop or phone by name) or for Chromium alone. The pipeline's checks were run as well: `ruff check`, `ruff format --check`, 283 tests passed, `validate` (data matches the contract), `trace` over the built site (1,448 pages, 24,507 numbers traced, 0 problems), `npm run check` (0 errors) and `npm run links` (0 broken).

Before any fix, the same suite on `de778ebe` gave: Mac WebKit 709 passed and 25 failed (22 of them F1, on eleven page types in two shapes), Mac Firefox 426 passed and 3 failed (F3, F4 and P3), cloud WebKit 729 passed and 5 failed.

The WebKit build is the engine Safari is made from, not the Safari application. It is the right tool for layout, script and font behaviour. It cannot stand in for a phone: see B2.

## Launch blockers

### B1. The front door trapped a finger (fixed)

The Earth fills a phone's first screen, and its canvas carried `touch-action: none`. The headline over it lets touches through to the canvas. So a swipe that began anywhere but the masthead scrolled the page by 0 px: measured on Pixel 7, iPhone SE and Galaxy S9+ shapes with real touch events, while every other page scrolled normally. On a phone the story, the city index and the footer could not be reached by swiping.

Fixed in `front.css` and `front.ts`:

- A finger that moves up or down scrolls the page (`touch-action: pan-y pinch-zoom`, so two fingers can also zoom, which the old value blocked).
- The press does nothing to the Earth until the finger has moved eight pixels. A scroll therefore leaves the Earth, its three lines and its label exactly as they were. Without this, each scroll nudged the Earth, dropped the label and marked it as turned.
- A finger that sets off sideways turns the Earth, and can then tilt it too. A tap on a ringed light still opens its city.
- If the browser takes the finger for a scroll, nothing is chosen. Before, a cancelled press could have been read as a tap on the nearest light.

The cost: on a phone the Earth no longer tilts from a straight up or down drag. It tilts once the drag has started sideways. The phone hint already says "Drag to turn."

Test: "on a phone a finger that moves up the Earth scrolls the page..." (real touches, which only Chromium's protocol can send).

![The front door on a phone: as it opens, after one swipe up, and after a sideways drag](audit/phone-front-door.jpg)

### B2. No real phone yet (open)

What has been checked: the iPhone 14, iPhone SE and Pixel 7 shapes in WebKit and Chromium, with touch turned on. Layout, fonts, scripts, touch handling and the test suite all pass there after the fixes.

What that cannot show, and only a phone can:

- The moving address bar. Every first screen is sized with `100svh`. Whether the headline and the search field sit where they should while Safari's bar shrinks and grows has not been seen.
- The globe's frame rate on a phone's graphics chip. The only real-GPU figures are from an M4 Max. A five-year-old phone is the case that matters.
- iOS Safari's own habits: the bounce at the top of the page while a finger is on the canvas, text size adjustment, the keyboard pushing the search field, the notch and home bar insets.
- Android Chrome on a low-memory phone, where a lost WebGL context is common. F8 fixes what a forced loss showed; a phone is where it happens by itself.

The Mac used for this audit has neither Xcode (so no iOS Simulator) nor the Android SDK (so no emulator), and no phone was attached. A simulator would show the address bar and Safari's habits. It would still draw with the Mac's graphics chip. Ten minutes with one iPhone and one Android phone on the front door, one city page and Find would close this.

### B3. Nothing deploys v3 (open)

- `.github/workflows/deploy-frontend.yml` runs on a push to `main` and publishes `v2_engine/frontend_v2/dist`. When `v3` merges into `main`, that workflow publishes v2 again. No workflow builds or publishes `v3/site`.
- `astro.config.mjs` sets `site` to `https://caydenauyang.github.io/OurCityHealth/` and no `base`. A default build writes links from the root (`/new-york/`), which do not exist under `/OurCityHealth/`, while its canonical addresses, sitemap and share tags do point under `/OurCityHealth/`.
- Tried in a browser: `OCH_SITE_URL=https://caydenauyang.github.io npx astro build --base /OurCityHealth/`, served under that path. Search, the fall into a city, page turns and every link work, with no failed request, and the canonical addresses, sitemap and share tags come out right. With `OCH_SITE_URL` left at its default and `--base` given, the path is written twice in those addresses.
- With a custom domain there is no base path and the default build is right once `OCH_SITE_URL` names the domain.
- The share pictures are made by `npm run share` after the build. A deploy that skips it publishes pages whose share tags point at pictures that are not there.

This is launch work and belongs to the operations thread and to Cayden's go-ahead. Nothing here touches `main` or the v2 workflow.

## Faults, fixed

### F1. Safari fetched the full Archivo file on eleven page types

Safari's engine looks up a font for the line break that opens a paragraph in the page's source. The lede of every page about the site begins with one. No cut font claimed that character, so the engine fetched the full Latin file: 90 KB on Rankings, Methods (both), Alignment, Find, About, Limits, Data, Status, Changelog, Report and Add your city. Chromium and Firefox never ask.

Fixed in `tools/subset_fonts.py`: the cut fonts claim tab, line feed and carriage return in their `unicode-range`. The site's own font test now passes in WebKit.

### F2. Safari fetched the italic serif for empty boxes

The headline's baseline markers and the line samples in a city's heading are empty `<i>` elements inside the display voice, where `i` is italic. Safari's engine fetched the italic file (91 KB) for them on the front door and every city page. Fixed in `global.css`: an empty `i` inside the voice stays upright.

### F3. Firefox fetched the full Latin Extended file

The full Latin Extended files are kept as a net behind the small cut of letters the city names use. Both claimed the same letters, with the cut declared last so that it wins. Firefox has a race here: when text in one weight starts the cut loading, and text in another weight asks for the same letter while the file is on its way, it goes on to the next file that claims the letter. That fetched 86 KB of Archivo on Find and on the page of any city whose name has such a letter and is set in two weights: Łódź, Poznań, Wrocław, İzmir among them.

Fixed in `tools/subset_fonts.py`: the net's range now leaves out every letter the data uses, so exactly one file answers for each letter. A letter the fonts do not hold at all (Ḩ in Archivo, which three places in the baseline list use) is left out too, so no browser will fetch the net to look for it. The net still catches a letter the data gains before the tool is run again, and the existing test still fails when that happens.

### F4. Firefox fetched the still picture

The still picture of the Earth for a browser with no WebGL sat in a `<template>` with live addresses. Firefox's look-ahead fetched the wide picture although the canvas was running. The template now keeps its addresses in data attributes and `front.ts` makes them real only when it uses the copy. The no-script copy is unchanged.

### F5. High-contrast themes hid the official line

A forced-colours theme (Windows contrast themes) repaints a page's ground and words and leaves a drawing's own colours alone. On a dark theme the official line, drawn in ink, sank into a black ground on every chart of every day page. A night page's white line was at the same risk on a light theme. Fixed in `tokens.css`: under forced colours the official voice takes the theme's text colour, except over the picture of the Earth, which no theme repaints. News and search keep their colours, which read on both grounds.

![New York's page under a dark high-contrast theme, before and after](audit/high-contrast.jpg)

### F6. Two headings with one id on Find

The Find page's "Cities" heading and the footer's city index both used `cities-h`, so each region was labelled by whichever came first. Renamed to `find-cities-h`, and the "listed below" link in the nothing-found message follows it. The two regions were also both called "Cities"; the Find page's is now "Cities, by country" to a screen reader.

### F7. A tap on New York opened Philadelphia

The page opens on a city chosen by the visitor's clock: New York for any American time zone. On a phone, Philadelphia's and Boston's lights lie under New York's ring. A tap opened the nearest light, so a tap where the three lines end, or on the left half of the ring, opened Philadelphia, and on a small phone the right half opened Boston, while the label said "New York · Open". London had the same fault with Birmingham.

Fixed in `front.ts`: a finger within 24 px of the city the lines run to opens that city. A mouse is unchanged, because its drop already moves the label to the light it is over. The test opens the page with the clock set to UTC and to New York and presses where the lines end.

![New York's ring on a phone, with Philadelphia's and Boston's lights under it](audit/new-york-ring.jpg)

This was found only because the Mac that ran the suite keeps New York time and CI keeps UTC. The suite had never opened the page as an American visitor.

### F8. The Earth stayed black after its graphics memory was taken back

A browser may take a page's WebGL context away and return it empty. Phones do it to a page left in the background while another app needs the memory, and a desktop does it when its graphics driver restarts. The globe told the browser it would deal with that and then did nothing. So a visitor who opened the front door on a phone, went to another app and came back could find a black rectangle with a city's label and three lines over it, until the page was loaded again. The headline, the search field and everything below the Earth went on working.

Fixed in `globe.ts` and `front.ts`: nothing is drawn while the context is away. When it returns, the globe makes its programs again and the page puts back the lights and the image (from the browser's cache) and draws the view it had. The image's decoded copy, about 33 MB for the large picture, is now released as soon as the graphics card has it, which leaves a phone that much more room.

Test: "the Earth is drawn again after the browser takes its graphics memory away and gives it back". It asks the browser to drop the context and return it, and compares how much of the picture is lit before and after (a share of the picture since the second run, see P6). It runs in all three engines.

![The front door after a lost context, before and after the fix](audit/lost-context.jpg)

This is forced in a test. It has not been seen on a phone, which is one more reason for B2.

## Polish

### P1 and P2. A not-found page and a tab icon (fixed)

`src/pages/404.astro` builds `404.html`, which GitHub Pages serves for any address the site lacks. It carries no canonical address, asks search engines not to index it, holds no figures, and links to Find and the front door. The test server now serves it with status 404, as a host does.

The tab icon is the mark's three lines on night: `favicon.svg`, a 32 px PNG for browsers that want one, and a touch icon.

![The not-found page on a desktop and on a phone](audit/not-found.jpg)

### P3. The first frame in Firefox and Safari (open, small)

Each page asks the browser to hold its first frame until the opening block has arrived (`<link rel="expect">`). Only Chromium knows that instruction. Fed the front door in small pieces, Firefox and Safari's engine painted the masthead a frame before the headline. Nothing breaks, and on a normal line the block arrives in the first packets. The test for it now runs only where the instruction exists.

### P4. Tests in other engines (fixed, one note)

- `playwright.engines.config.ts` runs the suite in WebKit (desktop and iPhone 14) and Firefox. The projects keep the names `desktop` and `phone`, because 142 checks choose themselves by those names.
- The Methods test scrolled with a mouse wheel, which a phone's WebKit does not have. It scrolls the page directly now.
- "At rest the page asks for no frames" failed once in WebKit on Linux, on the build before the fixes, and passed there afterwards. It has passed in every run on macOS. Nothing was changed for it.
- Firefox with no graphics card has no WebGL, so in the cloud the globe tests need `OCH_HEADED=1` under `xvfb-run`. On a Mac they run as they are.
- The phone "at rest" check that has timed out in CI before passed in each Chromium run in the cloud (about 14 seconds there).
- WebKit on a Mac stops painting when the display goes to sleep, and every test in flight then waits until it wakes. One run here lost eight tests that way, all started within three seconds of the display turning off; the same eight passed when run again. Keep the display awake for the length of a run (`caffeinate -d` in front of the command).
- The finger test (B1) timed out once on GitHub's runner, which draws the Earth in software and takes a frame or more over every touch. It passed in the other run of the same commit. It now has three times the usual time.
- Firefox on the cloud's virtual display was unsteady with two tests running at once. The press test (F7) failed once in each of three full runs there: one of its two time zones, not always the same one, with the press taken and no city opened. The Methods stave test failed in two of the three and the stave keyboard test in one. All of them passed every time they were run by themselves there (the press test 30 times of 30), and in every full run on the Mac. In that mode two Firefox windows share one virtual display with no window manager. Run one test at a time, the whole suite passed (430 of 430), so `playwright.engines.config.ts` now does that whenever `OCH_HEADED=1`. The press test also waits until the end of the lines has stopped moving before it presses, which is right in itself and was not the cure.
- "At rest the page asks for no frames", in the phone shape, is the check that had timed out in CI before this audit. It did so once more on the last commit, in one of two runs. It counts frames and draws and does not time them, and its waits bring it close to the thirty second limit on GitHub's runner, which draws the Earth in software. It now has three times the usual time, like the finger test.
- One timeout has no explanation. In the first WebKit run on the Mac, the phone test "a plain link from / (footer...) turns the page with no error" waited thirty seconds for the footer link to hold still, straight after another test had failed and its worker had been restarted. It has passed every time since, alone and in the full suite. If it comes back, look at a browser started while another is being shut down.

### P5. No screen reader pass (open)

axe found nothing on 26 page types at either width after F6, and after F9 it finds nothing on any of the 1,445 pages (see P7). Every page has a skip link that works, a sensible tab order, and a visible focus mark (text links show a 2 px line in the focus colour in place of a ring, which passes and is quieter than a ring). Nobody has listened to a page in VoiceOver, NVDA or TalkBack. The staves and the globe have long spoken labels that deserve one listen.

## Checked and found sound

- **Rendering.** Every effect draws in Safari's engine and Firefox on a real GPU: the lights, the pointer's drop, the fall, the arrival, the page turn. Layout boxes match Chromium to within a few pixels on 28 page types.

  ![The front door in Safari's engine and in Firefox on the Mac](audit/safari-firefox.jpg)
- **Frame rate** on the M4 Max, window 1440 by 900 at two device pixels per pixel, frame times in milliseconds:

  | | Idle | Drag | Glide | Pointer | Arrow keys | Fall | Arrival | City scroll |
  | :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
  | WebKit, median / worst | 17 / 90 | 17 / 19 | 17 / 19 | 17 / 73 | 17 / 85 | 17 / 77 | 17 / 60 | 17 / 68 |
  | Firefox, median / worst | 16.7 / 17 | 16.7 / 33 | 16.7 / 17 | 16.7 / 67 | 16.7 / 48 | 16.7 / 33 | 16.7 / 67 | 16.7 / 38 |
  | Chrome, median / worst | 8.3 / 233 | 8.3 / 17 | 8.3 / 9 | 8.3 / 183 | 8.3 / 17 | 8.3 / 17 | 8.3 / 159 | 8.3 / 25 |

  WebKit and Firefox hold the screen's 60 a second and Chrome its 120. Each has one long frame as a page starts (the worst is Chrome's 233 ms just after the front door loads). The fall itself drops at most one or two frames. This says the code is not wasteful. It says little about a phone.
- **Main thread.** Lighthouse in CI reports the front door's main thread as blocked for about ten seconds and scores its performance 65. That figure comes from the runner, which has no graphics card and draws WebGL in software. In Chrome on the Mac's GPU with the processor slowed four times (Lighthouse's phone setting), the front door blocks for 17 ms in total and a city page for 13 ms; slowed six times, 36 ms and 35 ms. The budgets CI enforces (largest paint, layout shift, script size) are unaffected and pass. The blocking figure for the front door should not be read from CI.
- **Contrast**, measured from the pixels because the page's gradient ground defeats axe and Lighthouse: the lowest text on any page is 5.7 to 1 (notes on day pages) and 6.3 to 1 (labels on night). The focus line is about 5 to 1 on day.
- **Widths.** No sideways scroll on any page type at 320, 390, 412, 480, 640, 768, 900, 1024, 1280 or 1920 pixels. With the text alone doubled in size, nothing is cut off on the seven page types tried.
- **Touch.** Search fields are set at 20 px and above, so iOS does not zoom on focus. A finger across a stave scrubs it and a finger up or down scrolls. The pinned score's rows on a phone are 24 px high, which is the smallest size the guidelines allow and leaves no room to shrink.
- **Keyboard.** The skip link is the first stop on every page and lands in the content. Nothing focusable is hidden or covered.
- **Navigation.** The back button after the fall and after a page turn restores the page in Chromium and WebKit. The mouse wheel over the globe scrolls the page.
- **A site served under a path.** See B3: it works when built for it.

## Running these checks again

```sh
cd v3/site && npm ci && npm run build
npm test                                            # Chromium, desktop and phone
npx playwright install firefox webkit
OCH_ENGINE=webkit npx playwright test -c playwright.engines.config.ts --trace off
OCH_ENGINE=firefox npx playwright test -c playwright.engines.config.ts --trace off
# Firefox on a machine with no graphics card:
OCH_ENGINE=firefox OCH_HEADED=1 LIBGL_ALWAYS_SOFTWARE=1 xvfb-run npx playwright test -c playwright.engines.config.ts --trace off
npm run axe                                         # the accessibility checker on every page, two widths
```

The other engines are not in CI. Adding WebKit to `v3.yml` would roughly double the time of the browser job; it is worth doing before launch and is left for the operations thread to weigh.
