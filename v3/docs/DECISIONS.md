# Decisions

Cayden's standing rule (7 December 2026): a thread decides technical, design, data and wording questions itself, writes the decision and its reason here, and keeps going. He is told afterwards.

How to add one: put it under your thread's heading, newest last, as one line with the date, the decision and the reason. If a later decision replaces an earlier one, say so in the new line and leave the old one in place. Decisions Cayden made himself are marked "(Cayden)".

## Thread 2: design system and city pages

The full reasoning, with test results, is in `DESIGN.md`. This is the list.

- 2026-12-07 · The concept is the city score: nine staves, three voices on each, drawn against each voice's own average since 2015. Reason: official figures, news shares and search shares have no common unit, and a shared axis in real units would need two scales on one chart, which misleads. Cayden signed off the idea. Later the same day he withdrew the sign-off for how the pages look, and an art direction thread is redrawing the city page and the front door (`DESIGN.md` section 14).
- 2026-12-07 · A card's headline uses the same measure as the line on its chart: a 12-month average beside a 12-month-average line, the latest year beside an annual line, the yearly change beside a price index (Cayden). Reason: one month against one month beside a smoothed line can point the other way and looks like a contradiction.
- 2026-12-07 · The typeface is Overpass, self-hosted, with Newsreader for quoted headlines only. Reason: of the faces tried, its tabular figures were the cleanest at small sizes, and self-hosting keeps every request on our own origin.
- 2026-12-07 · The news voice is `#C27D00` on light pages, not the brief's Sodium `#FFB23F`. By night search is `#5B9BF0` and the gap color is `#F0679A`. Reason: Sodium has 1.66:1 contrast as a line on the Daylight background, and the final trio passes the color-vision checks recorded in `DESIGN.md` section 3.
- 2026-12-07 · Charts are SVG written at build time with HTML labels. City and issue pages use no canvas and no WebGL. Reason: the page stays sharp at every width, works without script, and ships under 3 KB of script against a 150 KB limit.
- 2026-12-07 · The build publishes `v3/data/` unchanged under `/data/` and the playhead reads its values from those files. Reason: the trace test cannot check a number a script writes, and copying the series into each page made a city page four times heavier.
- 2026-12-07 · In preview, a voice that fails a check still under calibration is drawn with a "check still open" note. At launch the gates are frozen and every voice that fails one is hidden, with no site change (Cayden). The step is on the launch checklist in the repo's `CLAUDE.md`.
- 2026-12-07 · A voice that fails a check Cayden has already ruled on is not drawn even in preview: a search area wider than a named metro area, and a share of stories about the city under the rule. Reason: those results will not change with calibration, so showing them as "open" would mislead. The list is `decidedChecks` in `v3/site/src/config/site.ts`.
- 2026-12-07 · Credit lines: an issue page shows the source's own credit wording under the headline figure and under Sources with its terms of use. The city page lists each distinct credit line once under the score. Where a source sets no wording, the line is "Source:" and the publisher's name. Reason: several licenses require an acknowledgement where the figure appears, and eight repeated lines on a city page would bury the figures they credit.
- 2026-12-07 · The site reads data contract 1.1 and 1.2. Reason: pull request 7 changes the license field and adds cities with official figures only, and the pages should not break on the day it merges.
- 2026-12-07 · A rate below one is written with two decimal places, and axis labels take as many places as their step needs. Reason: 0.16 against 0.15 read as "0.2, up from 0.2".
- 2026-12-07 · Browser checks run against a plain static server (`v3/site/tests/serve.mjs`), not `astro preview`. Reason: the preview command detaches from the test runner in CI-like shells, so the runner believed the server had died.
- 2026-12-07 · The site study covers fourteen sites, not twelve, and leaves out three Awwwards winners that could not be opened from the capture network. Reason: two extra sites were captured to make up for them, and the notes say which were skipped.

## Art direction: front door, city page and issue page

The full description is in `DESIGN.md` sections 15 to 25. This is the list. The thread was reviewed round by round by a separate reviewer; its scores are in the pull request.

- 2026-12-07 · The front door is the Earth at night, at `/` (Cayden). The two other directions built beside it, one sentence per city and a score that plays, are removed. Reason: he chose it after seeing all three.
- 2026-12-07 · One big moment per page, nothing else moves unless the visitor causes it, no two effects at once, and a first screen holds at most five things (Cayden). Where his list of effects and this budget pull apart, the budget wins.
- 2026-12-07 · How each effect he asked for fits that budget. Liquid pointer reveal: front door, caused by the pointer, pointer devices only. 3D fly-through: the front door's one moment, the fall into a city's light. Drag momentum: front door, caused by the drag. Particle disintegration: the city page's one moment, joined to the fall so they read as one. 3D flip: issue page, caused by a press. Clip path reveals: tied to the scroll position on city and issue pages, never to a clock. A page that assembles itself: not built, because there is no Methods page yet and no other page has room for a second moment.
- 2026-12-07 · The 3D flip is on the issue page, and it is the reading's own text that turns to "How we know", with no box, radius or shadow. Reason: the city page has no cards by Cayden's reset, so a flipping card there would bring back what he removed. He was told.
- 2026-12-07 · City and issue pages are day pages in a cool daylight (`#f3f6fa`), and the film grain is gone (Cayden asked for the cool paper). The front door is night. Reason: falling from night into the page reads as dawn, and warm cream paper with a high-contrast serif is the most common look of generated pages.
- 2026-12-07 · The arrival is one moment with the fall: the fall ends in the city's light, the city page opens on the same light, and the light breaks into points that settle onto the head's lines. The lines are shown once. Reason: the reviewer found the earlier arrival drew the lines twice and passed through a dark frame.
- 2026-12-08 · WebGL starts only after first paint, on the front door and for the arrival. Reason: the repaired test showed both asked for a context a few milliseconds before first paint.
- 2026-12-07 · A closed stave draws one line, the official figure, with gap months as small ticks; the stave being read is drawn large with every voice (Cayden asked for the first half; the large open stave is how it was met). Reason: three thin lines and rose bands on nine rows were a tangle.
- 2026-12-07 · The display serif is kept for a city's name, statements and the key to the score. Figures, sentences, labels and in-page headings are in the sans with tabular figures (Cayden's note 6). The city index keeps its serif names because he asked for the index to stay as it was.
- 2026-12-07 · The city page's first screen is the name, the lead issue's lines, one caption that doubles as the legend, and "Read the score". Country, coordinates and the voice labels came off it. Reason: the count of five.
- 2026-12-07 · The lead issue on a city page, and any sentence about a finding, come from one rule in `src/lib/finding.ts` (the longest gap, ties to the most recent). Reason: nothing on the site is chosen by hand or by a model.
- 2026-12-07 · The front door reads the browser's time zone to choose which region to open on. It is read locally and sent nowhere. Without one the view is Europe to Asia (Cayden asked for the visitor's continent where the time zone gives it).
- 2026-12-07 · Search on the front door names the nearest city with a page only when one is near, and otherwise says there is none nearby. Reason: offering a page on another continent as "nearest" misleads.
- 2026-12-08 · The issue page's head is the breadcrumb, the measure's name, its official line and the figure sentence ending in "How we know". The separate "How we know" section is gone; each voice's reading turns over instead. The back of the official reading runs across the page under the line so the head keeps its height. Reason: the count of five, and one place for each voice's method.
- 2026-12-08 · On the issue page a section's rule and its chart's lines are drawn as far as the page has been scrolled. Headings are not clipped. Reason: a half-shown heading reads as a fault in a still.
- 2026-12-08 · The story's last step shows the city's other staves as one line each, names in a left column, and closes the stave that was read to its official line. Reason: it now matches what a city page looks like.
- 2026-12-08 · On a phone, closing the city index returns focus to the Menu button. Reason: the link that opened it is back inside the folded menu.
- 2026-12-08 · A city page's first screen is exactly one window high at any height; the 70rem cap is gone. Reason: on a tablet held upright and on a tall desktop the score showed under the head, which put seven things on the first screen.
- 2026-12-08 · At rest the front door asks the browser for no frames and draws nothing. The loop stops after the picture has held still for most of a second and starts again on any input or change of window. Reason: the reviewer's count tool showed the globe being redrawn every frame at rest, which costs battery for nothing.
- 2026-12-08 · Springs are stepped in short sub-steps (4 ms). Reason: one step per frame made the drop's stiffest spring grow without end on any machine slower than about 33 frames a second, which also caused the redrawing above.
- 2026-12-08 · The first-screen count is tested at the reviewer's sizes (1920 by 1080, 1280 by 720, 820 by 1180) and a tall desktop, as well as the desktop and phone profiles.
- 2026-12-08 · On the front door the three lines and the city's label arrive with the lights, in the second half of the same second and a half. Reason: before, the label stood on a dark Earth pointing at nothing until the picture had loaded.
- 2026-12-08 · The front door's rest is counted in time (three quarters of a second of an unchanged picture), not in frames. Reason: on GitHub's test machine the globe runs near 15 frames a second, so 45 still frames took three seconds and the rest test failed there.
- 2026-12-08 · On the front door the place list goes in before anything heavy: no frame is drawn and the Earth's picture is not put up until the list has arrived or failed, and a name typed before then is looked up when it does. Reason: on a slow machine the globe's first frame held the page for seconds with the list waiting behind it, so a search typed straight away found nothing. The canvas is hidden until the lights come on, so nothing seen changes. A test holds the list back and fails if anything is drawn or put up first.
- 2026-12-08 · Three search tests give the first answer on a page just opened 15 seconds, not 5. Reason: on a busy machine the page's script can start seconds late, and those tests are about what the answer says. How soon the answer comes is the business of the test above.
- 2026-12-08 · Held for Cayden: he suggested door B's real finding in large type as the story's first section, and his design notes a few minutes later said to keep the scroll story exactly as it is and to take things away. It is not built. If he wants it, the smallest form is the story's opening line, with no new section.
- 2026-12-08 · Round 4. The front door opens on a city chosen on purpose: of the pages with the most voices (today New York, London and Hong Kong, the three with all of figures, news and search), the one nearest the visitor's region. Where a region has no such page the view goes to the nearest region that has one. Reason: the nearest lit page of any kind gave Lagos a label on Athens and São Paulo one on Jacksonville, pages with official figures only.
- 2026-12-08 · The opening view is composed, not centred: the chosen city is tried at a grid of places in the window and the one that leaves the most light in the clear and the least under the headline wins. A test opens the page from five time zones and fails if the label is at an edge, over the words, or names a page without all three voices.
- 2026-12-08 · Under the words and the label the lamps are put out in the picture itself (image and drawn lights both), with a soft edge, and the grey shade over the picture is gone. Reason: the shade left grey ghosts of the lights it covered. The label takes whichever side of its city is darkest and never the side the lines come in from.
- 2026-12-08 · After the visitor turns the Earth the lines take the nearest page in view, a city well clear of the limb before one seen edge on along it. When no page is in view the instruction says so and names the nearest, as a button that turns to it; Enter does the same. Reason: five key presses could end on open ocean with the instruction still saying Enter opens the city.
- 2026-12-08 · The arrow keys step from city to city in the arrow's direction. Shift with an arrow turns the Earth freely, as the arrows alone used to. Reason: the reviewer asked for it, and a step always ends on something that can be opened.
- 2026-12-08 · Close to the ground the night image is read as a smooth surface (a cubic B-spline over sixteen texels) once one texel covers more than about five pixels, and the rings on lights passed close by fade before they swell. Reason: the last third of a second of the fall showed the image's texels as blocks and the rings as hoops.
- 2026-12-08 · A glide after a free turn counts as stopped for the instruction once it is slower than a degree and a half a second. Reason: the last degree takes seconds to run out, and the instruction named no city for that long.
- 2026-12-08 · Round 4, cities with official figures only (107 of the 110 today). A yearly figure is drawn as a point, with a straight line to the next one. Reason: four yearly figures joined by a bare line read as a measured curve, and the points show how many figures there are.
- 2026-12-08 · A yearly line standing alone is drawn over its own years (first figure to last, half a year of room at each end) behind the city's name and on its issue page, and the sentence under it names those years from the stored periods. In the score it stays on the shared axis with the other staves. Reason: four figures were stretched across a third of an empty band.
- 2026-12-08 · Where a city has no gap to lead with, the line behind its name is the issue whose official line has the most figures to draw, the first in issue order on a tie. A city with no line has no lead.
- 2026-12-08 · The score has a stave only for an issue with a line to draw. The other issues are named once in the key, each a link to its own page. Reason: six rows at full height each saying there were no figures.
- 2026-12-08 · A city with nothing to draw since the score begins (18 today: their newest figures are from 2014 or earlier) has no chart. It has an empty staff behind its name, a sentence giving the year of its newest figure, and "The figures so far": each figure collected, with its year and a link. Reason: an honest short page beats an empty chart.
- 2026-12-08 · On an issue page for these cities nothing speaks of voices that are not there: the title is the measure's name alone, the chart is "The figure over time" with each point's year under it, there is no section on whether voices move together, and Sources says once that there are no news or search figures for the city yet. An issue with no figures is one sentence and a link back. An issue whose figures are too old to draw lists every one in an open table.
- 2026-12-08 · In the score a line that would travel more than 2.7 standard deviations from the middle is drawn at a smaller scale, the whole line by one factor, and nothing is cut. 2.7 is what the open stave's own box holds with a little room. Reason: New York's Economy peak was cut flat under the measure's name. The middle line is still that line's average and up is still worse; for that one line the staff lines are more than a standard deviation apart, and no page states those distances.
- 2026-12-08 · The measure's name above an open stave is held by its own words, not by the full height of the opening, so it leaves with the last of them. Reason: with Economy open, "Felony complaints" hung under the closed Safety row over an empty band. What scrolls up under a held name passes under a soft edge.
- 2026-12-08 · The names at the ends of an open stave's lines are placed by the browser at the size of the type: the middle name level with its dot, the others moved only as far as they must to clear it. Reason: spacing them by a share of the plot's height put "Search" 42 pixels from its dot on a tall plot.
- 2026-12-08 · The back of the issue page's reading is short: what the measure is, who publishes it and for what area, any check still open, and a link to the long form. How the figure is built and what to keep in mind moved to Sources, where a source's own name for a column or a table is set as a reference. Reason: the back was three columns of small type that broke mid sentence, a wall of text on a phone, and it showed a raw field name as prose.
- 2026-12-08 · Turning that reading moves nothing else. The line is held where it was drawn and the row it sits in gives up the empty band under it, so the head keeps its height and the page does not scroll; the head grows downward only if the back needs more than that band. A turn is never shorter than its front. Reason: the page jumped 27 pixels at 1440 and cut the masthead. A test checks the page, the head and the line before and after.
- 2026-12-08 · The page turn's opt-in (`@view-transition`) is in the head of every page, not in the stylesheet. Reason: the browser reads it at its first frame, and when the stylesheet had not arrived yet the turn was dropped and the new page logged "Transition was aborted because of invalid state", an error no script can catch. A test follows six plain links on both profiles and fails on any page error or a dropped turn.
- 2026-12-08 · Fonts. The few extended Latin letters the data uses (19 today, in names such as İzmir and Łódź) are cut into two small files, 12 KB and 11 KB, by `v3/site/tools/subset_fonts.py`, and the font files are declared so that Latin wins over Latin Extended for a letter both hold. Reason: every page fetched the full 318 KB Latin Extended serif, first for those letters and then, because of the order, for the dotless i alone. The full files stay as a net for a letter not in the cut, and a test fails if any page fetches one. The front door went from 976 KB to 658 KB.
- 2026-12-08 · Without WebGL the still keeps the three lines and the label. `v3/site/tools/still.mjs` takes the two pictures from the live opening view (every lamp lit, at the live globe's size) and writes down the view they were drawn from; the page lays that view over the picture as shown and runs the lines to the city the picture was framed on (Hong Kong, the opening city for a visitor with no region). The label has night behind it, solid under the words and soft at the edge. An upright tablet takes the tall picture. Reason: the fallback showed a smaller globe and had lost the page's signature.
- 2026-12-08 · On a phone the wordmark and the menu are targets at least 48 pixels high and wide. On an upright tablet the city's name is set larger (up to half the window's height for all its lines) and the caption under the lines is balanced over two lines. Reason: the reviewer measured 141 by 23 and 41 by 50, and found an empty band between the name and the stave and a caption that left its last words alone.
- 2026-12-08 · The middle of the issue page is set large and its notes go to the margin. Each part's note (how to read the stave, what "provisional" means) sits under its heading in the margin column, so the column beside it holds only the thing itself. "Where the voices parted" is a ledger in the reading size: when, what the official figure did, and which voice went the other way, with that voice's own line mark. A screen reader is still given each row as the one plain sentence, and on a phone the row is that sentence. The searches followed are set at the same size, and the one stave gets the height of an open stave. Reason: the reviewer found the middle "plain next to its own head and the chart", a label column and then small paragraphs and lists, and the same clause was printed six times in small type. Nothing was added: the same words, fewer of them shown, at the size the rest of the page reads at.
- 2026-12-08 · The load, the fall and the arrival were recorded at real speed on a real graphics card (an Apple M4 Max laptop, in its own browser, at 1440 by 900 and in a phone-sized window at three device pixels to one), with the page logging the time of every frame it drew. The fall and the arrival held the display's 120 frames a second with no frame over 20 ms; the one long frame, about 58 ms, comes a third of a second after load, when WebGL starts. Reason: the reviewer would not sign the big moments from recordings stepped frame by frame under software WebGL. Limits, stated so nobody reads more into it: this is one fast laptop, and a phone-sized window on it is not a phone. A mid-range phone has not been measured; that stays on the audit thread's list.
- 2026-12-08 · After round 4 (front door 8.1, city page with issue page 8.0), four fixes from the review, none of which changes a first screen.
- 2026-12-08 · An open stave fits a short window. The stave drawn large takes what the opening has left once the measure's name and the words have had their room, the rows thin to 18 pixels where there is a mouse, and under 46rem of height the words are set in two even columns with the notes under the figure. Reason: at 1440 by 700 and below, the chart or the notes were hidden by the rows pinned above and below, and a 1366 by 768 laptop and the preview's own frame are both that short. Every stave of every city fits at 1440 by 700, 1366 by 657 and 1100 by 600; a test checks New York's nine. A phone is unchanged: there the words under a stave run past the opening on a short screen and are read by scrolling, as before.
- 2026-12-08 · The score runs as plain flow under 36rem of height, not 34rem; under 39.5rem on a touch screen wider than a phone; and under 40rem where the window is also narrower than 60rem. Reason: below those heights the opening cannot hold a chart of 120 pixels and its words. A phone keeps 34rem so the page does not change shape as the browser's bars come and go.
- 2026-12-08 · A city asked for with the arrow keys or by name keeps the three lines until the pointer next moves by more than 3 pixels. Reason: a mouse left lying on the Earth took the lines for whichever city the turn brought under the drop, and Enter would have opened that city. A test steps six times with the pointer at rest.
- 2026-12-08 · The drop's "No page yet" note stands to the right of the drop, or to its left where the right would lay it across the three lines, the label, the words or the window's edge. Where neither side is clear it is left out until the drop moves on. Reason: the note sat across the lines beside Hong Kong. A test walks the drop over the ground the lines cross.
- 2026-12-08 · The still picture is fetched only where it is shown: with no script it is in a `noscript` element, and with script but no WebGL the script takes it out of a `template`. Reason: the 44 KB picture was fetched on every visit and then hidden.
- 2026-12-08 · The first frame of the front door, a city page and an issue page waits until the whole first screen has arrived. Each page sets an empty marker (`#opened`) at the end of its opening block and the layout tells the browser to hold its first frame for it (`link rel="expect" blocking="render"`). Reason: a browser paints whatever has arrived, and when a page came in pieces it showed the masthead alone for a frame with the city's name in the next one, because the name sits about 10 KB into a city page behind the line drawing. On GitHub's machine that happened in two runs of three on London's page, and Lighthouse then counted every font and script against the name and reported a largest paint of 2.4 seconds for a page it reports at 1.06 seconds when the name is in the first frame. The marker is within the first 6 KB of every page as sent (compressed; the furthest in is 5.2 KB, on Hong Kong's environment page), inside the 14 KB or so of a connection's first round of data, so nothing waits on a real line. Chrome and Safari follow the instruction, and Firefox ignores it and paints as before. Chrome stops waiting when the marked element starts, not when it ends, so the marker is an empty element after the content, not an id on the block. Asking for the scripts' imports and the names font up front was tried first and dropped: it did not change the 2.4 seconds, and it made the page's script run before the first paint.
- 2026-12-08 · CI keeps Lighthouse's reports for a week (`lighthouse-reports` on the workflow run). Reason: the failed budget above printed only a number. Which element was the largest paint, and when, had to be reconstructed by hand.
- 2026-12-08 · On a phone an open stave fits the heights a phone's browser leaves the page. As the screen gets shorter the rows thin (30 pixels down to 13, the names down to 11), then the stave drawn large gives up height (136 pixels down to 80), and the sentence sets a little smaller with the screen (24 pixels down to 18). The gaps between the words go from 16 pixels to 12, and two notes in a row sit 6 pixels apart. All nine rows stay pinned. Every size follows the small viewport height and none is a height query, so nothing changes shape as the browser's bars come and go. Reason: the reviewer measured New York at the heights a phone really gives (390 by 745, 390 by 660, 360 by 648) and found one or two of nine staves whole, the worst 165 pixels past the opening, and most visitors will be on a phone. Pinning fewer rows was the other way offered. It was not taken: the whole city staying in sight is what the score is, and thinning the rows got there without it. Measured after, the way the test measures (each stave scrolled to as its row does, the last word above the next pinned row less its margin): every stave of every city fits at 390 by 660, 360 by 672, 412 by 700, 390 by 745 and 390 by 844; a test checks New York's nine at the first four, and that every row is on the screen with its name inside it. What still does not fit: at 360 by 648 one New York stave of nine (Transport) ends 16 pixels past, at 375 by 628 one ends 12 pixels past, at 320 wide three do, and under 34rem of height the score is plain flow as before. Those are read by scrolling a little.
- 2026-12-08 · On the shortest phones (a browser that leaves under about 600 pixels of height; the reviewer's size for an iPhone SE with its bars showing is 375 by 553) the nine rows still hold and the longer staves are read with a short scroll. Measured on New York at 375 by 553: six of nine staves end past the opening, by 21 to 88 pixels (at 375 by 600, two of nine, by 20 and 41); every chart and every word is reached, only not all at once. Reason: the two ways to close it both cost more than they give. Starting plain flow higher needs a height query, which can change as the browser's bars come and go and reshape the page under the reader, and in plain flow the nine rows are never seen together, which is the one picture the page is built on. A further step of thinning does not get there: rows are at 13 pixels and names at 11, which the reviewer called the floor, and letting the sentence go from 18 to 16 pixels was tried: the worst overrun went from 88 pixels to 58, and the same six still did not fit. The reviewer left this as a small item with the call here, after scoring the city page 8.1. It goes on the audit's list with the real phone run, since this compact form is what most phone visitors get.

## Thread 4: official data at scale

The method and evidence are in `v3/docs/feasibility/`. This is the list.

- 2026-12-07 · Downloads run in GitHub Actions, triggered by a tag in a commit message (Cayden). Reason: the cloud sandboxes cannot reach statistics sites.
- 2026-12-07 · Adapters in the brief's order: World Bank baseline, United States (BLS, EPA), United Kingdom (ONS through Nomis, OHID), then Eurostat. Reason: the brief's order, and each answered without a key.
- 2026-12-07 · US cities are matched to Census places by name and nearest point within 75 km. Reason: San Francisco's Census interior point is 54 km offshore; 75 km clears it without matching any other city wrongly (tests check the matches).
- 2026-12-07 · Metro-area series (CPI, air quality) are labeled with scope "wider". Reason: they cover suburbs too, and a page must say so.
- 2026-12-07 · Eurostat's release lag is 24 months. Reason: values for 2024 were in the November 2026 release.
- 2026-12-07 · A source counts as licensed only if its terms let a free, non-commercial site show the figures (reuse "open" or "non_commercial"). Reason: the brief's license check, read against what this site is.
- 2026-12-07 · Official gate: `stale_grace_months` 0 to 1, then frozen; kept at 1 (Cayden). Reason: data are refreshed monthly, so a release that lands just after a refresh cannot appear until the next one.
- 2026-12-07 · New York unemployment comes from BLS (series LASCT365100000000003), not data.ny.gov (Cayden). All 608 months the study had are equal; BLS adds October 2026.
- 2026-12-07 · A failing Hong Kong study series is replaced by its DATA.GOV.HK copy where one exists, used under DATA.GOV.HK's terms (Cayden). Where none exists, a permission request is drafted for Cayden to send himself.
- 2026-12-07 · Strings with commas in adapter config are quoted, and a test checks the keys. Reason: an unquoted comma cut "per 10,000" to "per 10" on 56 city pages.
- 2026-12-07 · `baseline.json` cities carry the GeoNames population from the v2 gazetteer, for sizing the globe's lights only. Reason: the front door asked for it; the figure is never printed.
- 2026-12-07 · A refetched study series replaces the study's values only in the official files; the study reproduction keeps reading the study's own rows. Reason: the reproduction tests prove the published study, which must not change.
- 2026-12-07 · Hong Kong crime uses the police's "Police in Figures" data on DATA.GOV.HK (2013 to 2024) and HKDSE uses HKEAA's Table 3d on DATA.GOV.HK (2017 to 2025); both lose their latest year and are hidden as stale until the open copies catch up. Reason: Cayden's rule to use the open copy where one exists; every overlapping year equals the study's.
- 2026-12-07 · New York Education stays on InfoHub (hidden on license). Reason: the NYC Open Data copy stops at the class of 2023, so it would only swap "license" for "stale".
- 2026-12-07 · Downloads now run from the cloud directly (Cayden turned on full network access); the Actions job stays as a backup. A BLS answer saying its daily limit is reached no longer overwrites a stored good answer.
- 2026-12-07 · The Census survey's median rent is the main Housing series only where BLS prices no metro; elsewhere it is the backup to CPI rent. Reason: CPI is monthly and fresher; the survey covers every city, so it fills the gap without replacing a better series.
- 2026-12-07 · Commuting time is marked as broken from 2021. Reason: the survey's commute figures exclude people who work from home, and that share jumped in 2021, so years either side are not comparable.
- 2026-12-07 · US crime is the FBI's monthly violent offenses for the city's own police agency ("<city> Police Department" among City agencies), with four agencies set in config (Jacksonville, Nashville, Charlotte, Las Vegas) and Charlotte and Las Vegas marked as covering a wider area. Each agency's move to NIBRS is marked as a break. A month with no report or a zero is left out. Reason: the agency is the area the count describes, and a zero from a big-city force means no report, not no crime.
- 2026-12-07 · Source checks draw ten values from each source an adapter reads (the US adapter reads four), not ten per adapter. Reason: with ten per adapter, BLS's 16,000 values crowd out the other sources and a broken Census or FBI reader could pass unseen.
- 2026-12-08 · Boroughs and districts listed in `config/news_city_parts.yml` (Brooklyn, Manhattan, Queens, the Bronx, Kowloon and others) are not cities for official data: they get no official files and no place in `baseline.json`. Reason: the design review found Queens, the Bronx and Brooklyn topping a US commute ranking as "cities"; New York is one city, and one list of parts keeps every voice in agreement.
- 2026-12-08 · A city is shown under its English name. If English Wikipedia has an article for it under the gazetteer name, that name stands (Munich, Brussels, Kraków); otherwise the English label of its Wikidata item, found through the Wikipedia of the country's language (Köln → Cologne, Sevilla → Seville, Göteborg → Gothenburg). The gazetteer form is kept as `name_local` outside English-speaking countries; ids never change. Reason: 338 page titles mixed local and English forms; Wikidata is CC0 and checkable, and the lookup is code (`official names`), not a hand list. It runs in GitHub Actions because Wikimedia rate-limits the cloud's address.
- 2026-12-08 · Munich's murders and violent deaths are marked as a change of definition from 2024 and the value is kept. Reason: Eurostat gives 10 for 2024 with no flag; 10 equals the murder (6) plus manslaughter (4) cases in the City of Munich's 2024 yearbook, while for 2023 the police reported 32 cases (with attempts) and Eurostat gives 45. Eurostat publishes it, so we show it, but the change across 2024 is not a like-for-like change.
- 2026-12-08 · Late series are classified by asking the source again (`official stale`, written to `docs/feasibility/stale.md`), and the gate is not moved. Reason: 231 series (178 main) fail freshness; 223 are source delays (Eurostat holds nothing newer for that city, or the police agency stopped reporting to the FBI) and 8 are study series that are not downloaded again, which is on our side.
- 2026-12-08 · A jump screen (`official jumps`, `config/official/jumps.yml`, report in `docs/feasibility/jumps.md`) flags any move between neighbouring figures, or between whole-year averages of a monthly or quarterly series, that is 3 times or more (or 25 points or more on a rate), or at least 1.5 times (2 points) and 8 times the series' usual move; a small count is not flagged inside 3 standard deviations of chance. Each flag needs a verdict written after checking the source: real, a change of definition or method (marked as a break, so comparisons stop there), or a value to leave out. A flag from 2015 on with no verdict fails the breaks check, so the series is not shown until someone checks it. After a first run the rate threshold was raised from 10 to 25 points, because 10 flagged ordinary year-to-year swings in air indexes, and flags before 2015 were listed without holding a series back. Reason: the design review found San Francisco's air index going from 53 to 21 and Lisbon's rent from 80.2 to 11.57 with no break marked; across all official files 139 of 37,655 neighbouring pairs move 3 times or more, and San Francisco's step is 46 times its usual move.
- 2026-12-08 · Eurostat rents that are about a twelfth of the years around them under the same yearly label (German cities 2022; Madrid, Zaragoza and Malaga 2018; Lisbon 2022 to 2024; Prague 2005) are left out, not multiplied by 12. Reason: they are monthly figures, but converting would put a number on the page that no publisher printed, and Lisbon times twelve would be a 73% rise in one year, so the source may have changed too.
- 2026-12-08 · A year of EPA's annual air index with fewer than 274 days of readings (three quarters of a year) is left out. Reason: San Francisco's 2025 figure of 21 comes from 95 days; a part year is not comparable with full ones. San Francisco air is now late and hidden until EPA publishes a full year.
- 2026-12-08 · An FBI month is left out when it is too recent for the agency to have reported in full (release lag 2 months), when it is under 40% of the median of the previous twelve kept months, or when it dips under 70% of both that median and the months either side. Reason: part-month reports (2021 for agencies moving to NIBRS, late 2026 for some) read as falls in crime. Houston and Las Vegas crime become late and hidden, because their police stopped reporting in full.
- 2026-12-08 · Hong Kong road accidents are marked as a change of method from 2022, and Hong Kong notifiable diseases as a change of definition from February 2023. Reason: in 2022 serious accidents fall while slight ones rise under the same 12-hour definition in the Police's report, which points to how injuries were graded; from 30 January 2023 positive COVID-19 results no longer had to be reported (government press release, 19 January 2023).
- 2026-12-08 · Amsterdam and Rotterdam murders and violent deaths are marked as a change of definition from 2019 (12 and 14 in 2011, 305 and 375 in 2019, with no years between). Reason: a 25-fold rise is not a change in killings; Statistics Netherlands could not be checked to say what the new figure counts, so the page says the two are not comparable rather than guessing.
- 2026-12-08 · Late series that are late because we left out a part year or an off-scale value are reported as "left out on purpose" in `stale.md`, not as source delays or fetch problems. Reason: the source does have something newer, and the report must say why we do not show it.
- 2026-12-08 · Four series stay hidden with a flag and no verdict, pending a source check: Essen, Lisbon and Zagreb crime (Eurostat) and Phoenix air (EPA). Sheffield crime and the London Underground backup also carry unchecked flags but were hidden already for other reasons. Reason: the source pages did not explain the move, and the rule is to check before showing, not to guess a verdict.
- 2026-12-13 · Eurostat's murders and violent deaths for Sofia, 2010 to 2025, are left out by a written drop verdict, so Sofia safety is hidden as out of date (newest kept figure 2008). Reason: Eurostat itself gives exactly 1 a year in all sixteen years (our fetch reads it correctly), after 80 in 2001, while its figure for Bulgaria is 52 to 113 a year and no Bulgarian city in the table shows more than 3 in any year from 2010; what those values measure could not be confirmed, so they are not shown as counts.
- 2026-12-13 · The jump screen gains a fourth test: a count repeating one value above zero for 5 periods or more, when chance would give that run less than 1 time in 1,000, is flagged and needs a verdict like any jump. Reason: Sofia's fall to 1 came in 2010, before the screen's review year, so nothing held the series back; across every official file the new test flags only Sofia.
- 2026-12-13 · An issue page whose figures since the score begins never change says so ("all the same, so there is no line to draw") instead of saying there are no recent figures. Reason: a flat series cannot be drawn as a line, and the old sentence was false for Sofia's eleven figures since 2015.

### 2026-12-13: What the break pass changed in the flat-count test and the Sofia verdict

The flat test and the verdict were run on odd input (no figures, one, missing values, not-a-number, negative, zero, a run across missing years, a run broken once, two runs, 200,000 months), on 44 units as the files write them, and on made-up chance counts. The data build was run again from the stored downloads and gave the committed files back. Three things changed.

- **The 1 in 1,000 is for the whole series.** The test judged each run by itself: v repeating k times, at a chance of P(v) to the power k. A long series has many places a run can start. Of made-up monthly counts with a steady mean of 1 or 3, 300 months each, about 18 in 100 were flagged, and 5 in 100 at a mean of 8. The test now multiplies by the number of places the run could have started (n - k + 1 among n figures). Made-up series are now flagged about 1 time in 1,000 or less (0.02% to 0.13% of them, at means from 0.5 to 20 and lengths from 16 to 300 figures). Sofia is flagged as before: 16 of its 18 figures are 1, where 10 would be enough. No other series was flagged before or is now. Five equal figures standing alone still flag from a value of 3 up.
- **A unit that says "percent" is a rate.** "percent of student days" (New York's attendance series, the education backup) names days, so the screen read it as a count: it could have been flagged for holding still, and its moves were excused as a count's chance. It is the only unit of the 44 in the data that changes. Read as a rate, its fall from 91.8 in 2020 to 89.4 in 2021 is flagged, with no verdict yet. The series was hidden already (its newest figure is 2021), so nothing on the site changes: one line of `official/new-york/education.json` says the breaks check is open, and `jumps.md` counts 11 flags holding a series back where it counted 10.
- **The verdict's note said one thing the table does not.** It read "every other Bulgarian city in the table also shows only 0, 1 or 2 from 2010". Yambol has 3 in 2015. The note is printed on Sofia's safety page, so it now reads "No other Bulgarian city in the table shows more than 3 in any year from 2010". The other figures in it were checked against the stored download: Bulgaria 52 to 113 a year from 2010 to 2022, Sofia 80 in 2001, 24 in 2008 and 1 in each year from 2010 to 2025.

- **The verdict names its sixteen years, not "202*".** Added by a second check of the same pull request after the merge of the launch fixes. The note printed on Sofia's safety page says 2010 to 2025 are left out, but the pattern `202*` would also have left out a figure for 2026 to 2029 without a word: a real count for 2026 would have been dropped and the page would still say only 2010 to 2025 were. The verdict now lists 2010 to 2025. A new year is kept: a plausible count shows, and another 1 is flagged by its own fall from 24, with no verdict, so it holds the series back until someone checks it.

The test on Sofia's stored file was rewritten to read the values, not which years are present. As written it would have failed the monthly refresh on the day Eurostat replaced the 1 a year with counts, when nothing would be wrong.

Still open:

- The verdict leaves values out only while a flag in its years fires (the fall from 24 to 1, or the run of 1s). Counts in every year come straight back, which a test now pins. Counts in some of 2010 to 2025 only stay out with the rest until the verdict's years are narrowed by hand. A series revised to wander between 0 and 2 with no long run and no 2008 figure would not be flagged at all, and would show.
- A verdict on a flat flag is matched by the last period of its run, which moves when the run grows. A verdict that names its years stops matching when the run grows past them, and the series is held back again until someone checks the new year. That is the intended way round: hidden for a look, never left out unseen.
- The count words do not cover every count: "crimes", "incidents", "people", "households" and "complaints" are units in the data that tests 2 and 4 pass over, and so is any count worded "per month". None of those series repeats a figure four times running today. Rates do it all the time (Hong Kong's unemployment rate reads 3.3 for 18 months to December 2015), which is why the test is for counts only. Zagreb's yearly unemployment rate, 11.88 in each of 2013 to 2016, is the one flat run in a rate that looks like Sofia's; it stays shown and is an open question for the source.
- The sentence for a level series ("all the same, so there is no line to draw") is on no page today, because the one series it was written for is now left out. It was read on Sofia's page built from the data before the verdict, where it is right. A test for it is with the page tests.
- New York's attendance flag needs a verdict from the source before that backup could ever show. It is late as well.

### Live sources for the three study cities (2026-12-30)

The study froze Hong Kong's, London's and New York's official series at its run. With the 1-month grace, the monthly refresh would have hidden 32 of them between 3 January and 3 March 2027. `config/official/study_refetch.yml` now names a live source for 29 of them (28 new entries; New York's unemployment rate already had one, on the BLS API), and the refresh's existing official step fetches them (no refresh file changed). The three without one are Hong Kong's main air series (below), Hong Kong's very hot days (below: its publisher's robots.txt closes every route to it) and Hong Kong's public housing waiting time, which is not shown in any case because its licence check fails (count corrected in the break pass, 2026-12-30).

- **The study's own construction, on the publisher's live file.** Each kind in `official/study_live.py` follows the study's code in measuring-what-matters `src/official/{hk,london,nyc}.py`: the same file or API, field, filter and arithmetic (New York's shelter census, MTA on-time rate, collisions, NYPD felonies, shootings, CDC deaths and overdoses; ONS series and the PIPR workbook; the Met's borough file; MHCLG's TA1 London row; the Home Office force table; C&SD tables, including the study's Composite CPI without Housing; CHP's yearly pages; HKO's very hot days; the Hospital Authority archive; TD and RVD tables; EPA AirData).
- **Used only where it matches.** A live copy replaces the study's values only if it holds the same value for every settled period both have. Changes the publisher makes on purpose are allowed and listed as revisions: the newest periods it revises (`revises_months`), a period the study itself marked provisional, and for amended police records a small share (`tolerance`, 0.5%). Any other change means a different measure: the copy is not used, the study's values stay, and the series hides when they go stale. Nothing is spliced.
- **`from` keeps the study's joins.** Where the study joined an older file to the live one (PIPR to its predecessor, Table 775 to H-CLIC, three Home Office files, the archived NYPD file), or a live file holds only recent years, only periods from `from` on are compared and replaced; the study's earlier values stay, and only where the study's own source lets them be shown.
- **New York's on-time rate from September 2024.** MTA's live file no longer matches the study for 2020 to August 2024 (weekday rows missing for 12 months; February 2021 reads 46.7 against the study's 82.9). All 26 months from September 2024 are equal, so the copy is used from there.
- **FRED, not the BLS API, for four New York series.** The BLS API answers "Series does not exist" to FRED's ids, which keep the CPI's old New York area code (A101) (Actions run 52694025094). FRED's CSV is the address the study read and needs no key. The LAUS unemployment rate stays on the BLS API with the key in Actions.
- **CSV and stored extracts instead of new libraries.** RVD's rental index is read from the CSV it lists beside `his_data_3.xls` on DATA.GOV.HK (same figures). Workbooks (.xlsx, .ods) are read with the standard library. Large downloads (the 19 MB PIPR workbook, a 22 MB C&SD table, EPA's national files, MHCLG and Home Office workbooks) are reduced to the rows the build reads before they are stored; the hash and size of the whole download are recorded beside the stored part's.
- **Hong Kong's air (main) is left to hide.** EPD's export form works from the cloud, but on 30 December it still had nothing after May 2026, so a live fetch would add no month before 3 January. The series has two components, which the refetch does not handle. It hides on 3 January and stays hidden until a fetch for it is built and EPD publishes.
- **New York's air is wired but waits on EPA.** EPA last refreshed its AirData files on 25 June 2026. Both series match the study and extend when EPA publishes; if EPA has not by then, they hide on 3 February.
- **The refetch test checks the rule, not one month's counts.** The old test pinned how many periods each copy held, which the first monthly refresh would have broken. It now checks that a copy is used exactly when it matches, and that the built series holds the copy's values.

### Live sources, after their break and security pass (2026-12-30)

A fresh thread that built none of the live sources tried to make them fail. What it changed, each with its reason. Tests: `tests/test_official_live_break.py`. The four series that had a live copy before this work (New York unemployment, Hong Kong's two crime series and its exam results) are fetched under the same rules.

- **A bad answer keeps the stored one.** A publisher can answer with status 200 and send an error page, nothing, an error message, half a file or a table whose layout moved. Before, that answer replaced the stored one, the fetch reported no failure, and the next build either stopped or quietly went back to the study's values. Now each series' fetch is all or nothing: the new answers must read as the file, hold a figure and keep every period the stored answers hold, or all of them are put back as they were, with their old retrieval dates, and the fetch counts a failure and records why. Reason: old good figures must survive a bad month at the publisher, and a series must not look fresh on a page that only lists its file.
- **`rolling: true` for the Met's file.** The Met publishes only the newest 24 months, so that file may drop months older than its first one. A month missing inside the file is still refused.
- **A figure must be a number.** "NaN" and "inf" read as numbers in Python, and NaN compared as equal to the study's value. They are refused.
- **A zero where a series has never held one is refused.** The jump screen compares ratios and passes over a pair with a zero in it. A series that has held zero or less before (a yearly rate of price change) is not affected.
- **A copy is used only if at least one settled period was compared.** If every period a copy shares with the study is one the publisher may still revise, nothing was checked. Such a copy is not used.
- **What is read after a download is what was downloaded.** Stored bytes were remembered after the first read, so a fetcher that read an index page, downloaded it again and read it again got the old page.
- **A reader's failure is recorded with its reason and without any key.** The record of a download the reader could not use said "200, no error", and the reason went to the log unfiltered. The reason is now recorded, cut to one line, with any key that was sent taken out.
- **Only the publisher's own addresses are followed.** The London Datastore's record, the ONS's list of editions and DATA.GOV.HK's catalogue (police figures and exam results, `files_at` in the config) name the file to download. A file listed on another host, or an edition path that would change the host, is not asked for. A catalogue answer that is not a catalogue entry now counts as a failed download; a year not yet published (404) still does not.
- **A stored answer is named by a plain file name.** The Hospital Authority fetcher named its stored files after the timestamps in the archive's answer, unchecked. A timestamp with path parts in it would have written a file outside the store, or deleted one on a failed month, and the monthly job commits what it finds under `v3/`. Timestamps must now be timestamps, and `snapshot.fetch` refuses any key that is not a plain file name before anything is asked or written. Found by the security review command.
- **A copy that is not used says so.** When a stored copy stops matching the study, the study's values come back, as the rule says, but nothing reported it: the series would have read a little older each month until it hid as stale. The fetch now names the series, how many settled periods differ and the first of them, and counts it with the failed downloads, so the month's pull request shows it.
- **Every request says who is asking.** Four Hong Kong fetchers sent a browser's name. All four sites send the same bytes to the project's own name (asked 2026-12-30), so they now send that.

Left as they are, and open:

- **A revision of a settled period stops a series.** The rule is checked at every build, not once. When a publisher revises a month the study holds as settled (the BLS's yearly benchmark, a reweighted rent index, a rebased price index), the copy stops being used, the study's values come back and the series hides once they are stale. That is safe, and the fetch now says it, but it needs a decision each time: re-base the comparison, or leave the series hidden. It also now applies to the four series that had a live copy before (New York unemployment, Hong Kong's two crime series and its exam results), where a difference used to fail a test.
- **The Met's file holds 24 months.** By late 2028 it shares no month with the study, and months it has dropped are not kept. The Datastore still lists the monthly editions back to August 2023, so they can be accumulated.
- **Hong Kong traffic casualties arrive low.** The Transport Department's newest months were raised by up to 43% in later files (August 2026: 28, later 40). The site shows the newest months as published and does not mark them provisional.
- **Hong Kong's very hot days have no live source; the series hides on 3 February.** Found in the break pass: the page the study read (`/cis/` on www.hko.gov.hk) is closed to robots by the Observatory's robots.txt. The only other route is the Observatory's open data service (the daily maximum at headquarters, `CLMMAXT`, listed on DATA.GOV.HK). It gives the same yearly count for all 36 years from 1990 (checked 2026-12-30). But its robots.txt (data.weather.gov.hk redirects to the same file) closes `/weatherAPI/` too. The project's fetchers honor robots.txt (news pilot, 2026-12-13), so the live fetch was taken out (coordinator, 2026-12-30). The study's values stay until they are stale. Bringing it back needs the Observatory's leave, or a decision that robots.txt does not cover an open data API.
- **Robots.txt of the other new sources** (read 2026-12-30 with Python's robots parser, as the project's own name): every address the other 28 entries ask for is allowed, or its host has no robots.txt. The BLS API (`api.bls.gov`) disallows everything for every robot. That covers New York's unemployment rate and the US adapter's BLS series, which were wired before this pull request and are not changed here. It is listed as an open item.
- **The infectious disease counts are read from the Centre for Health Protection's pages**, while the licence note names the copy on DATA.GOV.HK. The portal's CSV holds the same totals for 2026 (11 months compared). Its total row prints 0 for a month not yet published, which the page leaves blank.
- **The jump screen passes over a zero** in every city's series, not only these three. Changing it would move other cities' flags, so it is not changed here.

## Search (Thread 6)

- **2026-12-07 · Trends pulls stay on Cayden's Mac.** With full network access the cloud reaches
  trends.google.com, but Google answered 429 to the data request on the first try and again
  75 seconds later (Tokyo and Seoul, request A). A home connection gets through. The pulls
  move off the Mac only if the Trends API application is accepted.
- **2026-12-07 · Trends comparisons capped at 100 characters.** Google answered Error 400 to
  Brussels request B, whose longest comparison was 122 characters; every request that worked
  had 100 or fewer. Terms are dropped from the end of a set until it fits (`max_item_chars`).
- **2026-12-07 · Lima left unmatched.** Google's list has "Lima Region" (PE-LIM) but no area for
  Metropolitan Lima, and the Lima Region government excludes the city. 13 cities have no
  city-level area in Google's list and publish without search (see SEARCH_AREAS.md).
- **2026-12-07 · Two pulls minimum, three as the target, 20 hours apart.** Trends samples its
  data, so a single pull is noisy. The study averaged two; three halves the spread further at
  little cost. A file is written once every job has two.
- **2026-12-07 · Up to six terms per set, languages taken in turn.** Mixed-language cities
  (Brussels, Delhi, Nairobi) need terms in each language. Six keeps the strongest terms of two
  languages; the study used four or five in one or two languages.
- **2026-12-07 · Two requests per city with Economy as the reference.** Trends compares five
  items at a time; Economy is in every request so each set can be put on one scale, as in the
  study. Request A: Safety, Housing, Transport, Environment. Request B: Health, Education, Cost of
  living, Governance.
- **2026-12-07 · Excluded on purpose:** mainland China (Google blocked), North Korea (no public
  internet), Bremen (the state holds Bremerhaven), Caracas (the Capital District is one of five
  municipalities), Ho Chi Minh City, Haiphong, Da Nang and Can Tho (provinces merged in July
  2025), Nay Pyi Taw (union territory far wider; Burmese search split across two encodings).
- **2026-12-07 · Districts belong to their city.** Gazetteer entries that are parts of another
  city (Brooklyn, Kowloon, Üsküdar, Çankaya) get no search file of their own.
- **2026-12-07 · Search files are staged, not in v3/data.** The contract requires news,
  validation and gaps files for every city in cities.json, so new cities' search files wait in
  `v3/pipeline/staged/search/` until Thread 8 assembles the city.
- **2026-12-07 · City ids shared across threads** (`och_pipeline/gazetteer.py`): the v2
  gazetteer, ASCII slug, "-cc" on repeats, New York City kept as `new-york`.

### 2026-12-08: Search files carry each set's own index and the spread between pulls

The alignment method (Thread 7) needs a second form of each search series, and `ratio_to_reference` cannot be one for Economy because Economy is the reference, so its ratio is always 1. Each category now has an optional `index`: the set's own Trends value on its request's 0 to 100 scale ("<1" is 0.5), averaged across pulls and not divided by anything. It also has `index_pull_sd`: the sample standard deviation across pulls, null with one pull. The fields stay optional in the schema, so a file built without raw downloads would still be valid. Reason for not bumping the contract version here: the alignment thread's pull request takes 1.3 and asked for these fields, so they are listed in its 1.3 row. A separate number for two optional fields would collide with it.

### 2026-12-08: The study's raw Trends downloads come into the repo for the index

Hong Kong, New York and London are the only cities with all three voices, so they need the index as well. The study kept its 18 raw Trends CSVs (two pulls of requests A, B and C per city) on the study machine and left them out of its public data. They were copied unchanged, with their manifest and the study's long table, to `v3/pipeline/inputs/study_trends/`, with a hash of each file in `SOURCE.md`. They are Google Trends aggregate values and hold no article text. They sit beside `inputs/study/` and not inside it, because that folder holds only byte copies of the study's `data/public/`. Tests check the hashes, check that the long table is the CSVs, and check that the raw downloads reproduce all 9,864 of the study's defined ratios to Economy. Economy's index comes from request A, as in the pipeline build. Re-pulling these cities was the fallback. It was not needed, and it would have given a series on new term sets and a later end month, not the study's series.

### 2026-12-08: A set's index is left out when it is too coarse to move

The alignment thread found that in a shared request a small set's index barely moves. New York Housing reads 1, then 1.5, 2 and 3 across 22 years, because the largest set in the request fixes the scale. Its yearly change is zero in most months, so a gap test on it measures rounding. Trends reports whole numbers, so a value v carries a rounding error of up to 0.5/v. A set now carries `index` only when its median monthly value is at least 10, which is a 5% rounding error (`index_min_median` in `config/search/pulls.yml`). The threshold was set from that reason, not from the bands it keeps. The result: in the study cities only London Safety, Economy and Health keep an index. On the first pipeline pulls, about a quarter of sets (160 of 657) clear it. Sets below it stay single-form. The fix for the rest is a request per set; see the next entry.

### 2026-12-08: One Trends request per set, for the index

So that most sets get a usable index, the plan adds one request per set per area. That is 1,089 jobs (119 areas plus Hong Kong and New York, 9 sets each), next to the 238 shared jobs, or about 2,200 more pulls at two each. They run on the Mac after every shared request has its two pulls, so they never delay the shares. Study cities go first, then the biggest cities. At the Mac's pace so far (about 300 pulls a day when Google doesn't block), they take a week or more. A granted Trends API would shorten that. Hong Kong and New York use the study's term sets, so the index measures the same searches as the study's shares. The pulls run to November 2026, while the study's end at October. London is left out because its area fails the gate. Grouping sets of similar size into fewer requests would cost a third as many pulls. It was not chosen, because the groups would differ by city and would be chosen from data already seen. A request that Trends answers twice with "not enough data" is dropped instead of being retried every round, because one-set requests for small places will hit that.

### 2026-12-09: One-set requests with an official figure to pair with are pulled first

The alignment thread pointed out that a set's index can enter the gap test only when its city and issue have a published official figure. 221 of the 1,089 one-set jobs qualify (442 pulls at two each). The plan now ranks those first (`official_pairs()` in `search/plan.py` reads `published` in `v3/data/official/`), so the gap test gets its inputs in two to three days instead of after the whole queue. The order depends only on which official figures are published, not on any search value. The plan is regenerated when official data changes, and a test keeps it current.

### 2026-12-12: Search goes into the data folder, with pages for searches alone

Search files built from the Trends pulls now enter `v3/data/` in the main build (`search/assemble.py`), on the pattern news set. A city whose search passes the gate with at least one term set keeps its file. If it has no row yet, it gets one, so the site gives it a page for its searches alone, as news-only cities have. A city whose search fails keeps no search series; its status entry names the failed check (`sparse` when every term set read zero too often). Before this, the search gate block was marked `frozen: true`. No value changed: the area rule (Cayden, 2026-12-07) and the 10% zero-month rule have stood since the brief. Reason for search-only pages: Cayden asked for news in every city that passes (2026-12-12), and the same reasoning holds for search; nothing is published from a voice that failed. The pipeline-built results are 72 cities with search. 20 of them, including Tokyo, Singapore and Moscow, have neither official data nor news and get a page for their searches alone. Gaziantep, Malatya, Riga and Van fail (every term set sparse).

### 2026-12-13: What the break pass changed in the search staging

The staging step was run through the real build against damaged staged folders and later dates, and the built pages were read. Four things changed. No gate, threshold or published figure changed.

- **A city with a row for its searches alone says what its news came to.** The news step ran before the search step added its rows, so it never heard of them. Twelve cities with a page for search alone had news that was pulled: nine failed the about-the-city rule after three models read a sample (Cairo, Delhi, Hanoi, Jakarta, Kuala Lumpur, Kyiv, Moscow, Singapore, Tokyo), two fail a counted check (Bangkok, Mexico City) and one waits on a coder (Islamabad). Their pages read "No news figures for this city yet" and the Status page "No figures", where a city with official data in the same position reads "Not shown" with the reason and "Hidden: a check failed". The build now tells each step about the rows of the other before the voices and status entries are filled in (`search/assemble.published_ids`), so every row whose news was pulled carries the news gate as measured. Only these twelve rows and their status entries change.
- **A staged file is named for its city, and a bad one stops the build by name.** `staged()` read each file by the city it names, so a second file for a city, or a file saved under another city's name, silently replaced that city's search: an old copy that passes could publish over a file that fails. A file whose name is not its city now stops the build, as does one that is not whole or names no city of the gazetteer, each with the file's name and the command that rebuilds the folder. A committed copy was already caught in CI, where the staged folder is compared with what the pulls build; the build itself now refuses it too.
- **The validator catches search published past its gate.** The build copies a staged file as it stands. A search file that said `published` beside a failed city-level check, or a term set that said `published` while marked sparse, passed `och_pipeline validate`, because each term set carries its own copy of the gate and only that copy was read. A published file now has to pass its own gate, a published term set or news issue has to pass both its own checks and the voice's, and a published term set cannot be sparse. The committed folder passes unchanged.
- **An issue page is named for the voices it draws.** Saint Petersburg has news and search and no official figures, so its issue pages set the two side by side (the search thread's fix of the same day; before it they were blank). Transport draws news only, and Economy and Housing search only, yet each was titled "in the news and in search" and described to search engines as showing both. A page voiced by one voice was already named for it and "does not promise news it does not draw"; these pages now follow the same rule: "Transport in the news", with a description that says searches about it are not shown here. The title of an issue page in a city with official figures is unchanged.

One check was added that passes today: the two direction labels of a confirmed gap read as moving apart. The labels follow a run's mean changes, and a run may alternate (three runs under `tests` do: Berlin economy, Brussels safety, Zagreb transport, none flagged). A page words a confirmed gap from these labels, so a gap whose labels point the same way must not reach one. There is no confirmed gap. The stretches a page describes in words (`observations`) end where the official line turns, so their labels cannot do this.

Still open:

- No public page says the search term sets were drafted with a language model and have not been checked by a speaker of each language. The data files say it (`provenance.note`); the limits page says search follows "a fixed set of searches for each issue, in the local language". For the launch wording check.
- The Status page reads "Check still open" for search in five cities (Gaziantep, London, Malatya, Riga, Van) and for news in four (Genoa, Islamabad, Madrid, Vilnius). Search and official marks turn into "Hidden: a check failed" when the top-level gates are frozen at launch. The news marks stay while a city's about-the-city share is unmeasured.
- Counts written out in words on `/alignment/` and `/methods/technical/` (`inWords`, up to 999) carry no trace pointer, so the trace check does not cover them.
- Search data runs to November 2026 and hides itself from 2027-03-01 unless new months are pulled. New York's and Hong Kong's search comes from the study's pulls, which end in October 2026, and hides a month earlier, from 2027-02-01.
- An empty staged folder builds without search for the 72 cities and without a stop. In CI the comparison of the staged folder with what the pulls build fails first. (Closed 2026-12-20: the build stops on an empty staged folder; see "Search refreshes itself monthly on the Mac".)
- 34 of the 450 published term sets lie within one point of the 10% zero-month line; the frozen value decides them as written.

### 2026-12-14: The build reads downloads up to a staging point

Since Sunday afternoon (13 December) every round the Mac pushed to `claude/search-pulls` failed the "v3" check on two tests, `test_staged_files_are_what_the_pipeline_builds` and `test_committed_files_are_exactly_what_the_pipeline_builds`. Nothing was broken in a download. The loop had finished the first pull of all 1,089 one-set requests and begun their second pulls, and a one-set request with two pulls changes what the build makes (the set's `index` then comes from its own request). The build read every download in the folder, so each round made the committed staged files and `v3/data` out of date.

- **A staging point.** `staged_through` in `config/search/pulls.yml` is a UTC moment, and the build reads only the downloads retrieved at or before it. It is set to 2026-12-12T18:05:55Z, the newest download `v3` already held, so nothing the build makes changed: with all 2,371 downloads the pulls branch held at 12:36 UTC on 14 December present, the staged files and `v3/data` come out identical to `v3`. Reason: a round of downloads is a delivery, not a release. The other ways out were worse. Telling the check to skip pushes of downloads alone would leave the branch untested. Having the Mac rebuild and commit the staged files and `v3/data` on every round would publish half-pulled areas and collide with every other data change.
- **`search stage` is the one step that takes new downloads in.** It checks the raw folder, moves the point to the newest download, and rebuilds the staged files. It builds before it writes, so a fault leaves the point and the files as they were, and it never moves the point back. `och_pipeline build` then rebuilds `v3/data`.
- **The study cities' one-set requests stop at the same point.** The main build read Hong Kong's and New York's own-set downloads straight from the raw folder, which is why `alignment.json` went out of date with the rounds. It now reads them through `staged_index_pulls`.
- **The pulls branch is checked for what it holds.** Since the build no longer reads a new download, a damaged one would go unseen until staging. `raw_problems` checks every download, staged or not, on each round: the file is there, matches the hash in its row, reads as its job's request, a job's downloads name one area, every row carries a moment in the one form the point is compared in, and no file is in the folder without a row. All 2,371 downloads pass.
- **The moment's form is enforced.** Moments are compared as text. A staging point written as a date alone, or unquoted so that YAML reads a date, would not fail: it would quietly read too few downloads. Any other form than `2026-12-12T18:05:55Z` stops the build.
- Pull progress (`search status`) and the Mac's `due_jobs.py` count every download, so the loop is not affected.

Changed by the break and security pass (same day, a thread that did none of the build):

- **A staging point later than every download is a fault.** The first version kept such a point and reported "no newer download". That is the one wrong point that fails quietly: the files build the same today, and every later round changes the build again. It also had a worse side: run in a folder that lacked staged downloads, `search stage` rebuilt from the fewer downloads and deleted staged files. `search stage` now stops, and `raw_problems` reports it for the repository's own folder, so the check of each round catches it. Reason: `search stage` only ever sets the point to a download's moment, so a sound point always has a download at or after it.
- **A manifest path has one spelling.** `job/file.csv`, nothing else. A second row reaching the same file as `job/./file.csv`, `job//file.csv`, through `..` or through a link passed every check and the build averaged one download as two pulls. The check reports any other spelling, and the build itself now refuses to open a path that is not plain and inside the raw folder (before, only the check looked).
- **The form of a moment is ASCII digits.** `\d` also matched the digits of other scripts, which sort after every real moment, so such a point read every download.
- **An empty `staged_through:` line stops the build.** It was read as "no line", which means read everything.
- **`search stage` reads its rewrite back.** YAML takes the last of two keys of the same name. With a second `staged_through` in a form the rewrite did not see, it moved one line and the build read the other. It now stops unless the line it moves is the line the build reads.
- **`search stage` stops if `pulls.yml` changed while it was building.** Of two stages at once with a round landing between their starts, the one that started first wrote its older point last and moved the point back.
- A folder of downloads with no manifest is reported, and a fault's line number is the file's own (it was off after a blank line).

Still open:

- The point is written before the staged files. If a write fails in between (a full disk), the folder is half old until `search stage` or `search build` is run again; the check fails until then. A test covers the rerun.
- Two byte-identical downloads of one job under two names count as two pulls. None of the 2,371 downloads is a copy of another. No rule was added: two honest pulls of a quiet term can be identical, and a rule would turn the pulls branch red for it.
- The Mac loop's own stop rule ("every job has 2 pulls") can never be met: Trends answered one request twice with "not enough data" (Bangui, Environment) and it is not asked again. The loop therefore goes on to third pulls (`pulls_target: 3`) after the second pulls finish. Third pulls of the shared requests change the published shares a little when staged, so they need their own staging, or the loop is stopped at two.
- The monthly job in pull request 61 builds after its pulls; it has to call `search stage` there, and its `progress` must keep counting every download.

### 2026-12-14: The search line starts where Google's data for the area starts

Cayden's decision (2026-12-14, 10:54 AM ET), with his two conditions. This entry and the two lines in `gates.yml` were committed before any city was counted under the rule. The counts are in the entry that follows it.

**What was wrong.** A term set is sparse, and not shown, when it reads zero in more than 10% of months. The months were counted from January 2004 for every area. For some areas Google has no numbers at all in the early years: Seoul's nine term sets read zero in every month up to the middle of 2016 and never after. Those months are missing data, not months in which nobody searched. Counted as zeros, they put every term set of such a city far over the line (Seoul: 54.5% of months), so the whole city's search was hidden for a reason that has nothing to do with how its residents search.

**The rule, the same for every area.**

1. **Start month.** A month has data when at least one of the area's nine term sets reads above zero in at least one download of its two shared requests (A and B). A cell shown as "<1" is a reading. The start month is the first month that has data. There is one start month per city, not one per request and not one per term set, because a share needs all nine sets in the same month. No start month is set by hand or by city. An area with no month with data has no start month and no search.
2. **The series begins there.** Months before the start month are left out of the city's search file: shares, ratios, each set's own index and the facts computed from them.
3. **The 10% line is unchanged.** A term set is still sparse when it reads zero (in at least one download) in more than 10% of months. The months counted are those from the start month on.
4. **Five years.** A city needs at least 60 months from its start month to the last month pulled, both included, or its search is not shown. This is a check on the city, beside the area check.
5. The same function gives the start month of the study's two cities with a matching area (Hong Kong, New York). A set's own index is still left out when its median is below 10, now over the months from the start month on.

**Why the first month with any reading, and not a rule that asks for steady data.** It has nothing to choose: no length, no share, no number that could be set with a result in mind. A rule that starts the series where the data becomes steady needs someone to say how steady, and this rule was written by a thread that had already seen some results (below). The first reading is also the plainest meaning of "when Google has data for the area". It is the cautious choice: a city with one stray early reading years before its steady data starts at the stray reading, the empty years after it count as zeros, and the city stays hidden.

**What was known when this was written.** Before the decision, to size it, this thread ran one rough count that let requests A and B each start at their own first reading: about 23 of the 49 hidden cities would have shown at least one term set, the Korean cities and most of Taiwan's among them. That count is not this rule (a share cannot start in different months for different sets) and is not used. From it the thread also knew that Seoul's data begins in mid-2016 and that Taipei's request B has a reading in 2006, ten years before request A's first. Under this rule Taipei therefore starts in 2006 and is expected to stay hidden. That was known and the rule was not bent for it.

**What the pages must say** (Cayden): the city page, the methods page and the limits page say that a search line starts where Google's data for the area starts.

Nothing else moves: the area rule, the 10% value, the staging point and every other gate are as they were. Every city is rebuilt.

### 2026-12-14: The start-month rule, built: 18 cities gain search and none loses it

**Superseded the same day.** Cayden then decided that every download of the area counts toward the start month (two entries below). Under that rule 17 cities gain search, not 18: Ulaanbaatar is hidden again. This entry stays as the record of the first count.

Counted after the rule above was committed (`ebc00f1c`), on the downloads up to the staging point (2026-12-12T18:05:55Z), with the gates frozen and no other value changed.

**The count.** Search is shown for 92 cities, up from 74. 18 cities gain it and no city loses it. Term sets shown: 549, up from 464 (85 more). 142 cities have a page, up from 125: 17 of the 18 had no voice shown before, and their page is the search-only city page. Riga already had a page.

| City | Search starts | Months left out | Term sets shown |
| :-- | :-- | --: | --: |
| Seoul | July 2016 | 150 | 9 |
| Kaohsiung | July 2016 | 150 | 9 |
| Taichung | July 2016 | 150 | 9 |
| Incheon | July 2016 | 150 | 8 |
| Gwangju | July 2016 | 150 | 7 |
| Ulsan | July 2016 | 150 | 4 |
| Ashgabat | July 2016 | 150 | 2 |
| Riga | November 2013 | 118 | 8 |
| Tbilisi | September 2013 | 116 | 7 |
| Port Said | January 2011 | 84 | 5 |
| Bamako | December 2013 | 119 | 4 |
| Callao | December 2011 | 95 | 2 |
| Bangui | July 2014 | 126 | 1 |
| Brazzaville | February 2011 | 85 | 1 |
| Malatya | May 2007 | 40 | 1 |
| Ulaanbaatar | February 2006 | 25 | 1 |
| Macau | June 2004 | 5 | 1 |
| Mersin | June 2004 | 5 | 1 |

Three cities that already showed search show more term sets: Antalya and Bursa one more each (Housing), Diyarbakir three more (Cost of living, Education, Safety).

**What a reader should know about the 18.**

- Six show a single term set. Macau and Mersin gain theirs by five months: January to May 2004 read zero for every set, and without those months one set comes in under the 10% line (8.9% and 9.3%). That is the rule working as written, on a thin margin.
- The rule does what was expected for Taipei: one reading in September 2006 starts its series there, the empty years that follow count as zeros (48.6% for every set), and it stays hidden. Busan, Daegu, Daejeon and Tainan stay hidden the same way: each starts at a first reading in 2011 or 2012, and from there every set reads zero in more than 10% of months. 31 matched cities are still hidden (49 before), every one because all nine sets are sparse.
- The five-year check fails no city today. The shortest series is 125 months (the seven cities that start in July 2016). No area is without a reading.
- 56 of the 121 matched cities start after January 2004; 65 start in January 2004 and their files hold the same months as before.
- A start month can move earlier and never later. Downloads are samples, so a later download can show a first reading in a month that read zero before. The series then starts at that month and the months between count as zeros, which can hide a city this entry shows. It is the cautious direction and it is the rule; `search stage` applies it each time new downloads are staged.

**Alignment and gaps.** Riga is the only one of the 18 with official figures: four new search pairs (Safety, Economy, Housing, Transport), all in the unclear band, and a first city-level search reading. Two more pairs are gap-tested (93 in all, from 91) and none is flagged. For every other city no correlation, band or gap result changes. Two things move because Riga's pairs join the count: the adjusted p-value of 271 pairs, by 0.006 at most (308 pairs are computed, from 304), and the "of how many" in the rank of 10 pairs. In the staged files 312 term sets carry their own index, from 240.

**In the files (contract 1.7).** A search file begins at its start month and says so in `method.start` (`month`, `first_month_pulled`, `months_left_out`, `months_from_start`, `rule`). The city gate and every term set's gate carry a `history` check (60 months). `zero_month_share` is counted from the start month. The validator holds a file to all of it. The two study cities with a matching area, Hong Kong and New York, read above zero from January 2004, so their figures are unchanged; the study's build stops if that were ever not so, because the study's table is not trimmed.

**On the pages.** A city page and an issue page with a search line say "starts in (month), where Google's data for this area starts", the month traced to the search file. The methods page states the rule and the 60 months, the technical page lists both thresholds, and the limits page says a shorter line shows less history. The sentence for a sparse set no longer says "over the whole Google Trends record".

**Open items.**

- No city fails the five-year check, so the city page has no sentence of its own for it. Such a city would read "Searches here did not pass their checks", and the status page would mark it hidden.
- A hidden city's start month is not in `v3/data/` (a city whose search fails keeps no search file), so its page says "counted from the month Google's data for this area starts" without naming the month.
- The Mac's pull loop goes on to third pulls. Under this rule a third pull can move a start month earlier (see above). The staging pull request reports any city that changes.

### 2026-12-14: What the break pass changed in the start-month rule

A thread that did none of the build went through pull request 80. The rule and every gate value are as they were committed: no start month, threshold or published figure changed in this pass.

**The count holds.** Recounted from the raw downloads with code that shares nothing with the pipeline: the start month of all 121 staged cities, each term set's share of zero months before and after the rule, and which sets pass. All agree with the build. Search is shown for 92 cities, from 74; 18 gain it and none loses it; 549 term sets, from 464; 142 city pages, from 125. No reading above zero was removed from any file by leaving out the months before a start month. GitHub's record of the branch shows the rule commit (`ebc00f1c`) pushed alone at 15:58 UTC and the build commit 26 minutes later.

**Four things changed.**

- **A download reads only as Trends writes one.** A cell was read with Python's `float()`, which also reads `nan`, `-3`, `1e3`, `1_0` and the digits of other scripts. Under the rule one cell can decide a city: the first cell above zero is where its series starts, and a cell that is neither a reading nor a zero was not counted as a zero month. A cell is now "<1" or a whole number from 0 to 100. A month given twice used to replace the first row, and a row that was not a month was skipped without a word; both now stop the parse, as does any other cell, with the month named. All 2,411 downloads pulled so far read as before.
- **The validator holds the checks to their own numbers.** The build copies a staged file as it stands, and the validator read only the count of months in the five-year check. A file could say the check passed with 59 months, or carry a looser line than `gates.yml`, and pass. A search file now fails when its `history` check asks for another number of months than `gates.yml` or says it passed with fewer, when a term set's `not_sparse` check disagrees with `zero_month_share`, with the 10% in `gates.yml` or with the `sparse` flag, or when a gate's `passes` is not what its checks add up to. Every staged and published file passes unchanged.
- **Staging says which cities a new download moved.** `search stage` moved a start month earlier and hid a city with nothing printed but the staging point. It now prints every start month that moved, every city that gains or loses search or term sets, and the count of cities shown before and after. Staging every download pulled up to 16:19 UTC on 2026-12-14 would move no start month and change no city.
- **A page says the line starts in a month only where the line on the page does.** The score on a page begins in January 2015, or later for a city with attention only. The city page said "The search line starts in June 2004" on 85 of 92 pages whose line starts with the score, and for 17 cities the first share comes after the start month (by up to 25 months, Mersin) because a share needs the reference set to read above zero. Those pages now say "Google's data for this area starts in (month), before the score begins." The seven cities whose line does start late (July 2016) keep "The search line starts in July 2016, where Google's data for this area starts." Issue pages follow the same rule, and the limits page says each city page gives the month Google's data starts. The month is traced to the search file either way.

**For Cayden to decide: one-set downloads read earlier than the start month for some cities.** The rule reads the two shared requests, A and B. The repository also holds each term set's own one-set request for the same area. In the staged downloads ten cities have a one-set reading before their start month. Three of them show search: Damascus (January 2004, start month March 2004), Macau (March 2004, start June 2004) and Ulaanbaatar (August 2004, start February 2006). If a one-set reading counted as Google having data for the area, Ulaanbaatar's one shown set (Education) would read zero in 11.9% of months and the city would stay hidden: 17 cities would gain search, not 18. Damascus and Macau would keep what they show (Macau's set at 9.9%). In the downloads pulled since the staging point, Bangui has a one-set reading in October 2010, 45 months before its start month, and would be hidden as well. This pass did not change the rule: it was fixed before any count, and counting one-set downloads now would be a second look at the same cities, which is Cayden's to allow. Until he decides, the pages for these cities say Google's data starts later than one of its own downloads in this repository shows. **Decided 2026-12-14, 1:16 PM ET: "Count every download of the area".** The amended rule and its count are the two entries that follow.

**Tried and left as it is.**

- A one-set download that covers other months than the shared requests is read as it stands: a month it lacks has no index value. Only the shared requests stop the build when their months differ.
- An area with no reading has no start month, fails the five-year check and keeps every month; a start month in the last month pulled gives one month and no search; 59 months is not shown and 60 is. All as the first build's tests say.
- A start month that moves earlier when a new download is staged hides the city, as the rule says. It is now reported (above), not prevented.

**Still open.**

- The five-year check counts months from the start month to the last month pulled, not months that have a share. A share is missing in any month the reference set (Economy) reads zero, so a city could pass with fewer than 60 drawn months. Today the fewest months with a share in any shown term set is 125.
- The schema's month pattern is read by Python, where `\d` also matches the digits of other scripts. The downloads can no longer carry such a month; a hand-edited file still could. It is the same pattern every month in the contract uses, so it was left for one change across the contract.
- Each of the 18 cities' start month is the earliest first reading among its four shared downloads. For 11 of them all four downloads agree on the month; for Macau, Mersin, Ulaanbaatar and Brazzaville the four differ by 13 months or more, so the start rests on one download.

### 2026-12-14: The start month counts every download of the area

Cayden's decision (2026-12-14, 1:16 PM ET), on the card the break pass put to him: "Count every download of the area". This entry and the comment in `gates.yml` were committed before any city was counted under the amended rule. The counts are in the entry that follows it.

**What changes.** The start month was read from the two shared requests (A and B). The repository also holds, for the same area, each term set's own one-set request. For some areas a one-set download reads above zero in a month before the first reading of the shared requests: on its own scale a set shows searches that the five-set request rounds to zero. That is Google having data for the area, so it starts the series.

**The amended rule, the same for every area.**

1. **Start month.** A month has data when at least one of the area's nine term sets reads above zero in at least one download of the area: its two shared requests and each term set's own one-set request. "<1" is a reading. Every such download at or before the staging point counts, with no minimum number of downloads: a one-set request with a single download counts, though one download is not yet enough to give that set its own index. For the study's cities every download the study made of the area counts (its requests A, B and C, the nine term sets' columns only), with the one-set downloads staged for Hong Kong and New York.
2. Everything else is as committed in `ebc00f1c`. The series begins at the start month. A term set is sparse when it reads zero, in at least one download of its shared request, in more than 10% of the months from the start month on: a month that only a one-set download reads above zero is a zero month for every set that reads zero there in the shared requests. A city needs 60 months from its start month. No start month is set by hand or by city.

**Why.** Cayden's reason for choosing it, as the card put it: a topic's own download is Google's data for the same area; counting it errs toward hiding; and it keeps the sentence on the page true, which names the month Google's data for the area starts. The start month can again only move earlier.

**Why every download and not only a request with enough downloads for an index.** It is what "every download" says, and it leaves nothing to choose. The other reading (only one-set requests with two downloads 20 hours apart) would let a start month wait on the pull schedule. This was settled here, before the count, without knowing whether it changes any city.

**What was known when this was written.** The break pass counted it once before putting the card to Cayden (previous entry): ten staged cities have a one-set reading before their start month; three of them show search (Damascus, Macau, Ulaanbaatar); Ulaanbaatar's one shown set would read zero in 11.9% of months, so it is expected to go back to hidden, 17 cities gaining search and not 18; and at the next staging Bangui is expected to be hidden the same way. Cayden had those figures on the card. This thread has not run the amended rule itself.

### 2026-12-14: Counting every download, built: 17 cities gain search and none loses it

Counted after the amended rule above was committed (`ccecc0ed`), on the same downloads as the first count (up to the staging point, 2026-12-12T18:05:55Z), gates frozen, no other value changed. This amends the rule after the first count, by Cayden's decision, and he had the expected effect on Ulaanbaatar and Bangui on the card when he chose.

**The count.** Search is shown for 91 cities, up from 74 before this pull request: 17 gain it and no city that showed search before loses it. Term sets shown: 548, from 464. 141 cities have a page, from 125.

**Against the first count (92 cities, 18 gaining).** One city differs: Ulaanbaatar is hidden again. Its Education set's own download reads above zero in August 2004, 18 months before the first reading of the shared requests (February 2006). The series now starts in August 2004, the empty months that follow count as zeros, and Education reads zero in 11.9% of months. The other 17 are the cities in the table of the first count, with the same term sets shown.

**Ten start months moved earlier**, each to a first reading in a set's own download:

| City | Was | Now | Search shown |
| :-- | :-- | :-- | :-- |
| Ulaanbaatar | February 2006 | August 2004 | Was 1 set, now hidden |
| Macau | June 2004 | March 2004 | 1 set, as before (Economy, now zero in 9.9% of months) |
| Damascus | March 2004 | January 2004 | 1 set, as before |
| Brasilia | September 2008 | August 2007 | Hidden, as before |
| Kigali | September 2005 | April 2004 | Hidden, as before |
| Chisinau | February 2005 | May 2004 | Hidden, as before |
| Havana | October 2004 | February 2004 | Hidden, as before |
| Niamey | November 2005 | April 2005 | Hidden, as before |
| Gaziantep | September 2004 | April 2004 | Hidden, as before |
| Bulawayo | May 2007 | January 2007 | Hidden, as before |

No other city's start month, term sets or figures change. No city fails the five-year check, and counting more downloads shows no new city. Alignment and gap results are those of the first count: Riga's four pairs, nothing flagged.

**What a reader should know.**

- Macau now shows its one set at 9.9% against the 10% line. One more zero month would hide it.
- Bangui is expected to be hidden at the next staging: a download pulled since the staging point reads above zero 45 months before its start month (break pass entry above). That would make 16.
- One thing was settled in the build and not in the rule commit, before the count ran: a set's own download that reads above zero in a month before the first month the shared requests cover stops the build, as shared requests that cover different months do. No download does.

**In the files.** `method.start.rule` says the start month reads the area's shared requests and each term set's own request. Every one-set download of the area up to the staging point is listed in the file's `provenance.inputs`, one download being enough to count. For Hong Kong and New York the study's requests A, B and C and their staged one-set downloads are read; both still start in January 2004.

### 2026-12-14: What the break pass changed in counting every download

The thread that put the card to Cayden did none of this build and went through it (`ccecc0ed`, then `88d42d7e`). The amended rule and every gate value are as committed: no start month, threshold or published figure changed in this pass.

**The order holds.** GitHub's record of the branch shows the rule commit (`ccecc0ed`: this file and the comment in `gates.yml`, nothing else) pushed alone at 18:17 UTC and the build 16 minutes later.

**The count holds.** Recounted from the raw downloads with the separate code of the first pass, now reading every download of an area: all 121 staged cities agree with the build in their start month, in each term set's share of zero months and in which sets pass. Search is shown for 91 cities, from 74; 17 gain it and none loses it; 548 term sets, from 464; 141 cities have a page, from 125. The ten start months that moved are the ten in the table above. Against the head the first pass checked, only two published files change in their figures, Damascus and Macau: each gains its earlier months, none of them with a share, and every month they had before reads as it did. Ulaanbaatar's two files are gone and no page links to the city. Alignment is unchanged.

**Two things changed.**

- **A set's own download is held to the city's area.** The shared requests of a city must all name one area or the build stops. A set's own request was not checked that way, and it now decides where a series starts: a download that named another area moved the city's start month, and the raw check passed it. The build now stops when a set's own download names another area than the shared requests, and the raw check names an area whose requests' downloads name different areas, so a round on the pulls branch shows it the day the download is made.
- **A reading after the last month the shared requests cover stops the build by name.** With nothing above zero before it, it stopped the build with `KeyError: 'economy'`. It now stops like a reading before their first month does, with the city and the month named.

On every download pulled up to 17:50 UTC on 2026-12-14 (2,451 files) the raw check finds nothing and all 121 cities build to the same bytes with and without these two changes.

**Two corrections to what the card and the rule entry say.**

- The rule entry gives the reason on the card as Cayden's reason. He chose the option; the reason printed under it was the break pass's recommendation.
- That reason said counting a set's own download "errs toward hiding". It does today and almost always: an earlier start adds months that the shared requests read as zero. But it can also show a city. The five-year check counts from the start month, so a start that moves a little earlier can turn 59 months into 60 while adding too few zero months to cross the 10% line. One of this build's tests is that case, and run here it shows a city that was hidden. No city is near it: the shortest series is 125 months.

**The next staging, run here as a trial.** Staging every download pulled up to 17:50 UTC on 2026-12-14 under the amended rule moves ten start months (Addis Ababa, Alexandria, Asuncion, Bamako, Bangui, Brasilia, Gaziantep, Harare, Kinshasa, Van) and hides one city, Bangui (start July 2014 to October 2010): 90 cities shown, 16 gaining. The separate recount agrees with that trial for all 121 cities. Nothing was staged; the staging pull request will say what the downloads show then.

**Tried and left as it is.**

- A set's own download with one month more than the shared requests (pulled a month later) is read: the city's months stay those of the shared requests and its start month stays where it was.
- An area that reads above zero only in a set's own download gets a start month there, every set reads zero in every month from it, and nothing is shown.
- A set's own download made after the staging point does not move a start month until it is staged, and `search stage` then says so.

**Still open.**

- Hong Kong's and New York's own downloads are not held to an area by the study's build, which has no area label to compare them with. They cannot move those cities' start month (it has to be January 2004 or the build stops), but a mislabeled one could give a set its index. The raw check now compares them with each other.
- Macau shows its one set at 9.9%, and four other cities show a set at 9.8% (El Paso, Kyiv, Moscow, Zagreb). One more zero month in a later download hides such a set.

### 2026-12-15: The finished second pulls, staged: no city gains search, Bangui and Mersin lose it

The staging the ask of 2026-12-14 was waiting for, run on 2026-12-15 with `python -m och_pipeline search stage` and then `python -m och_pipeline build`. No rule and no gate value changes here: the pull request adds downloads, moves the staging point and commits what the build makes of them. One sentence the build writes was wrong on the new data and is corrected, with its test (below).

**Why now.** Every request has had its second attempt. 1,324 of the 1,327 requests in the plan have two downloads. Google answered "not enough data" for the other three: Bangui's Environment set (twice, no download at all), Bangui's Housing set (one download on Dec 13, no data on Dec 15) and N'Djamena's Transport set (no data, one download, no data). Those three stay at one download or none and are staged as they are.

**What is staged.** The staging point moves from 2026-12-12T18:05:55Z to 2026-12-15T04:31:49Z, the newest download in the folder. That adds 1,175 downloads, every one of them a term set's own request; no shared request was pulled again. The Mac's loop had already begun third pulls when this ran, so seven requests (six of Hong Kong, one of New York) are staged with three downloads and their index is the mean of three. `search stage` has no way to stop short of the newest download, and none was added for this.

**The count.** Search is shown for 89 cities, from 91. No city gains it. Two lose it, both under the start-month rule as amended on 2026-12-14, each by one reading in one download:

| City | Start month before | Start month now | Where the earlier reading is | Its one set |
| :-- | :-- | :-- | :-- | :-- |
| Bangui | July 2014 | October 2010 | the Housing set's one download (Dec 13) | Economy reads zero in 28.9% of months, from 7.4% |
| Mersin | June 2004 | March 2004 | the Safety set's second download (Dec 15) | Transport reads zero in 10.3% of months, from 9.3% |

Bangui was expected (entry above, and Cayden had it on the card). Mersin was not: the break pass's trial on the downloads to 17:50 UTC on Dec 14 did not have the Dec 15 download that moves it. Mersin's Transport set is over the line by one month (28 zero months of 273; 27 would pass). Both cities had a page for search alone, so 139 cities have a page, from 141, and the site builds 1,756 pages, from 1,776. Term sets shown: 546, from 548.

**What `search stage` printed.** Fifteen lines, pasted in the pull request. Thirteen start months moved earlier: Addis Ababa, Alexandria, Asuncion, Bamako, Bangui, Brasilia, Cotonou, Erzurum, Gaziantep, Harare, Kinshasa, Mersin, Van. Of the cities shown before and after, three begin a few months earlier (Alexandria by two months, Bamako by four, Erzurum by four) and show the same term sets. In every other city shown, no share, zero-month figure or gate changes.

**What the staging was for: each set's own line.** 602 term sets now carry their own index, from 256, in 90 cities, from 85. Of the sets shown, 467 have one, from 222. This is what feeds the alignment page:

- Search pairs published: 202 before and after.
- Pairs with two forms of the series: 164, from 68 (41 cities, from 34).
- Pairs the gap test ran on: 191, from 75 (44 cities, from 37). That count takes in pairs that are not published. Of the 202 published pairs, 154 are tested, from 68; the other ten with two forms are the Cost of Living pairs below. No gap is flagged, before or after, and no city's gaps file gains or loses a gap or an observation. The runs listed under `tests`, which are not gaps, go from 69 to 151 in 36 cities' files as more pairs are tested. (Corrected by the break pass: this line read "could run on" as if of the published pairs, and said no file gains or loses a test run.)
- Nine published pairs change band, all toward weaker or unclear: Berlin Safety, Indianapolis Transport, Las Vegas Environment and New York Health from low to unclear; Nashville Environment, Portland Transport, San Jose Transport and Seattle Safety from middle to unclear; San Jose Economy from high to middle. Three pairs that are not published change the same way (Columbus Housing and Oklahoma City Environment from low to unclear, San Francisco Safety from middle to unclear). No city-level band changes.

**A wrong sentence the staged data brought out, fixed here (the one code change).** `test_alignment_entries_follow_the_committed_rules` failed on the staged data: it held that a search pair with two forms is always gap-tested. Ten published pairs now have an index and still cannot be tested: the Cost of Living pair of Baltimore, Boston, Dallas, Detroit, Fort Worth, Houston, Philadelphia, San Francisco, Seattle and Washington. BLS collects those cities' consumer prices every other month, the gap rule reads 12-month averages and needs nine months of each twelve, and six cannot make one. The build had one sentence for every untested pair, so those ten issue pages would have said "This series has no second form (index)", which was no longer true. Before the staging the ten sets had no index, so the sentence was true and the case never came up.

- Failing test first (`test_two_forms_are_not_enough_when_the_official_figure_comes_every_other_month`), then the fix: `core.analyse` records why a pair with both forms could not be read (`gaps_unread`), and the build words it. The ten pages now say "No gap was looked for. The gap rule reads 12-month averages, and this official figure has too few months in each to make one."
- No figure, band, gate, p-value or gap changes. Rebuilt and compared file by file: 11 files differ from the first staged build (`alignment.json` and those ten cities' gaps files), in `why_not` and nothing else.
- The data test now holds what is true: one form means no test and the reason says so; two forms and no test is allowed only where the official file has fewer than nine values in every year, and the reason must not claim a missing second form.
- A second test pinned the state before this staging and failed in CI on the first push: `test_study_search_files_carry_the_index_only_where_it_is_fine_enough` held that only London's three sets carry an index among the study cities. Hong Kong (five sets) and New York (seven) now carry one from a request of their own. The test is restated to the rule the build follows (own request once it has enough downloads at the staging point, else the study's request; kept where the median is at least 10) and now also recomputes each index from the downloads. It was missed here because only the search, data-file, gate and alignment tests were run before the push, not the study tests.
- Not done, and not this thread's to do: testing those ten pairs. It would take a change to the gap rule (fewer months per average, or a rule for figures that come every other month), and a third version of the rule needs Cayden.

**The original question, answered.** "How many more cities gain search" from staging the new areas: none. The new downloads are term sets' own requests, which give a set its own line and cannot add a city. The 17 cities that gained search on 2026-12-14 gained it from the start-month rule, on downloads already staged. Staging then took two of those 17 away again, so 15 of them remain.

**Open, for Cayden.**

- The start month is the earliest first reading in any download of an area, and a first reading is noisy: Mersin's 22 downloads put it anywhere from March 2004 to April 2011. Each new download can only move a start month earlier, so each staging can hide a city and none can bring one back. That is the rule as chosen (it errs toward hiding), reported here because it has now happened to a city nobody expected.
- Sets one zero month from the line: Macau's Economy (9.9%), and El Paso, Kyiv, Moscow and Zagreb each show a set at 9.8%. Macau's start month is exposed the same way Mersin's was.
- The Mac's loop cannot meet its stop rule (three requests will never have two downloads) and has gone on to third pulls. Third pulls add nothing a page needs and can hide more cities at the next staging. Nothing was stopped from here.
- PR 61 (the monthly job) still needs what the entries above list: contract 1.8, a call to `search stage` after its pulls, and a progress count that reads every download.

### 2026-12-15: What the break pass changed in the staging of the second pulls

A fresh thread that built none of it checked the staging: the count, the 1,175 files from Google, and the one code change. Both reports are in the pull request. What it changed, each with a test that failed first:

- **Hong Kong's and New York's search files said no new data were pulled.** Their shares are the study's, and until this staging so was everything else in them. The staging gave five Hong Kong sets and seven New York sets an index from one-set requests pulled for v3 between 9 and 15 December. Both files still carried the study's note ("The index fields come from the study's raw Trends downloads... No new data were pulled") and listed none of those downloads. It is the same fault the number audit found in the official files (F12), brought out by new data. The study build now names the term sets and the days in the note and lists every own download it read under `provenance.inputs` (24 for Hong Kong, 19 for New York). London's file is unchanged. Two data files differ, in `provenance` only, plus their hashes in `manifest.json`. `DATA_CONTRACT.md` said the same thing and is corrected.
- **A study city's own download is held to the study's area.** The pipeline's build stops when a set's own download names another area than the city's shared requests. The study build did not, an open item since the pass on the start-month rule, and from this staging those downloads carry published readings. They all name the right area today ("Hong Kong", "New York NY"). The build now stops if one does not.
- **A pair whose file carries the second form never says it has none.** Where a set's index stands still over every matched period, the pair is read on the share alone and the reason for no gap test was "This series has no second form (index)", though the file has one. The reason the rule recorded is read first now. No such pair is in the data and no data file changes. The third reason the build can give (too few periods to average) had no test and has one.

Recounted independently from the raw downloads, with code that shares nothing with the pipeline: 87 of the 121 staged cities show search (89 with Hong Kong and New York), 532 term sets (546), the same thirteen start months move, and Bangui and Mersin are the two that lose it. Two facts about those two readings, for the open item above. Mersin's is a single 100 in March 2004 in the second download of its Safety set, with no other reading in that download until August 2006; the first download of the same request reads zero until November 2006. Bangui's Housing download reads above zero in one month of 275 (100 in October 2010), and Google answered "not enough data" the next time the same request was made. In 21 of the 121 cities the start month comes from a one-set download alone, in 19 of them from a single download.

Not changed, and left with Cayden: the start-month rule itself, the gap rule for figures that come every other month, and the Mac's loop, which pushed 50 third pulls after the staging point (a trial staging of them moves no start month and changes no city).

### 2026-12-20: Search refreshes itself monthly on the Mac

Cayden's plan of December 2026, tasks 1 to 3: search refreshes itself every month from his Mac under the rules v3 has today, ready to install before 3 January. Draft PR 61 (13 December, never merged) was written before the staging point, the start-month rule and the staging of the second pulls. This entry replaces it. What carries over from PR 61: rolling the plan forward a month, the hourly job, the refresh warning, and `search_pull` in `methods.json`. Nothing is installed by this change; the install is its own step and waits for a break pass, a security pass and Cayden's word.

**Which rule a monthly download enters under.** The three rules v3 already has, unchanged. A monthly download is a download like any other.

1. *It is read only once it is staged* (entry of 2026-12-14, the staging point). The job's rounds land on its branch and change nothing until `search stage` moves `staged_through` past them.
2. *Once staged it counts for its area's start month at once* (Cayden, 2026-12-14: every download of the area counts). That holds whatever range the download covers and however few downloads of that range there are. So one staged download of a new month can move a start month earlier and hide a city before any new figure is shown, as Mersin's did on 2026-12-15.
3. *Its values are averaged only with downloads of the same range.* Each month the plan's range ends one month later, and a Trends value is scaled to the highest point of its range. A download's range is named by the last month it covers. A city's shares come from the newest range in which both shared requests have `pulls_min` downloads at least 20 hours apart. A set's own index comes from the newest range in which its own request has them. Until a new range is complete, the figures stay those of the last one.

**What PR 61 said that is dropped, and why.**

- *"Until the new window is complete the city keeps the old one, unchanged."* Not true under rule 2. The figures keep the old range, but a staged download of the new range is read for the start month, so the months shown, the zero-month share and whether a set passes can change first. The build now passes every other download of the area to the start month: each set's own downloads of any range, and the shared requests' downloads of any other range.
- *"A set's own request counts only in that same window."* The shared requests are pulled first and a set's own request days later. Under PR 61's rule every set would have dropped back to the coarse index of the shared request in between, and most of those are left out as too coarse (`index_min_median`), so the alignment page would have lost most of its two-form pairs for some days of every month. A set's index now follows its own request's newest complete range. While that is a month behind the city's, the index has no value for the newest month.
- *Its progress count and its build.* It counted and built from the downloads of the newest window only and called `search build`. The job now calls `search stage`, as the entry of 2026-12-15 asked.

**How it runs.** `tools/trends/monthly.sh`, started hourly by launchd, in a git worktree of its own. One run does at most one round of 40 downloads through Ego Lite and then decides what comes next, so sleep, a Google block or a lost network only delays it.

- **Every date is UTC**: the month to pull, "from the 3rd", the 12th, the day between two merges, and `search roll`'s test that a month has ended. The Mac moves between time zones, and a job that went by its clock would change month, and so branch, at a different hour in each. From the 3rd at 00:00 UTC is 08:00 on the 3rd in Hong Kong and 19:00 on the 2nd in New York in winter.
- **`search roll --through YYYY-MM`** moves the one `date_range` line and rewrites `plan.json`. It refuses a month that has not ended and never moves back. Job ids hang on the terms alone, so a request keeps its id and its history.
- **Two downloads a request, not three.** The job pulls to `pulls_min`. A third pull adds nothing a page needs, and under rule 2 it is one more download that can move a start month. At most 2,654 downloads a month.
- **When it builds.** Once every shared request is settled for the month, or from the 12th with whatever is complete (and then an issue says the month is behind). A request is settled when it has its two downloads or Google has answered "not enough data" twice since the month ended. The old loop's stop rule could never be met because three requests never get a second download; this one can.
- **The build is `search stage`, `build`, `validate`**, then a commit of the staged files, `v3/data` and `pulls.yml`. A run that finds the branch as its last build left it does not build again: the build takes about three minutes, and once the shared requests are settled every hourly run reaches this step. `search stage` has no way to stop short of the newest download, so every download the job has made is staged. Whether it should make all of them is an open choice (below).
- **What the pull request says.** `search compare --against <the data branch's staged files>` prints every start month that moved and every city that gains or loses search, in the words of a stage's report, and the job puts that in the pull request and keeps it up to date. The job opens no issue for a hidden city and does not hold the merge for one: hiding is the rule working as written. Whether Cayden wants to be told is in the open choice.
- **What it merges, by itself.** Only a pull request from this repository's own branch, only at the commit whose checks and files the run read (`--match-head-commit`), only when that commit changes nothing but `v3/data`, the staged search files, the downloads and plan, and in `pulls.yml` nothing but the `date_range` and `staged_through` lines, and into `main` only while `auto_merge_main` is true. At most one merge a day.
- **A failed check is run once more**, then said in an issue. Two browser tests are known to waver (another thread is steadying them); one re-run keeps them from stopping a month.
- **It does not run code that came from anywhere but the data branch.** The job runs the pipeline of the branch it works on. GitHub's copy of its branch is merged in only while it differs from the data branch in data alone; otherwise the run stops with an issue.
- **A conflict in files the pipeline writes is settled by rebuilding.** If the data branch changed `v3/data`, the staged files or the plan under it (the Actions refresh does, monthly), the job takes the data branch's copies and builds again from the downloads. A conflict anywhere else stops with an issue.
- **A download is written once.** Before each commit the job puts back a committed download that changed, puts back a manifest that lost lines, drops a last manifest row that was cut off, and sets aside (never deletes, never commits) a file the manifest does not list.
- **No Space step, no round.** The Ego Lite step that opens the job's Space is taken from the old loop into the git-ignored `tools/trends/local/` by the installer. If it is missing or fails, the job downloads nothing and says so in an issue, because a browser on the wrong profile would ask Google as the wrong account.
- **`--dry-run`** downloads nothing, commits nothing, pushes nothing, opens and merges nothing and writes no issue. It reads GitHub (`git fetch`, `gh`) and prints what a run would do now.

**What else changed in the pipeline.**

- **A download that covers a month still in progress fails the raw check.** The build used to stop when two pulls of a request covered different months. Different ranges are now expected, so that stop is gone, and this check is what is left of it: `search roll` never asks for an unfinished month, and a download that holds one is a fault.
- **An empty staged folder stops the build** (open item of 2026-12-13, closed). Before, it built every city without search.
- **Contract 1.8.** `methods.json` gains `search_pull`: the first and last month the search files cover, the days the downloads were made, and how many cities matched, are through last month, and are published. The schema holds its shape. Nothing was renamed or removed.
- **The Actions refresh warns when search is behind.** Its search step fails, and opens an issue, when the newest staged month is more than two months before the run date, or nothing is staged. One month behind is normal on the 3rd. Two months behind leaves a month before the stale rule hides search.
- **`method.date_range` in a search file is read from the downloads averaged**, not from the plan: after a roll the plan asks for a longer range than a city still on last month's pulls is built from.

**The install kit** (`tools/trends/install_monthly.sh`, `uninstall_monthly.sh`, `launchd/com.ourcityhealth.search-monthly.plist`). The installer checks the Mac, refuses while the old loop runs, takes the Space step from the old loop's file by reading it (it never runs the old loop), makes the worktree and loads the launchd job. `--dry-run` writes nothing and prints each step, the Space step it would install, the launchd file and the job's own dry run. The uninstaller removes the launchd job, the worktree, the job's local branches, its state and its log, and checks nothing is left. It refuses while downloads exist on the Mac only, unless told to discard them.

**The rebuild itself.** Rebuilt on today's downloads, the 121 staged files differ in the contract version alone, and `v3/data` differs in the contract version, `search_pull` in `methods.json`, the schemas and the hashes. Of 1,756 built pages one differs: `/data/` prints the contract version (1.8) and the size of `methods.json` (12 KB, from 10).

**Known limits, for the break and security passes and for Cayden.**

- The job runs the code of the data branch, which is `main`. So this change has to be on `main` before the install, and that is Cayden's word.
- It merges into `main` with the Mac's GitHub sign-in, which is Cayden's, and a merge into `main` deploys the site.
- launchd starts a run when the job is loaded. Installed before 3 January (UTC) it finds one request due (Bangui's Housing set, still short a download of the November range) and nothing else to do until the 3rd.
- An earlier month's branch that never merged is pushed and left as it is when the month changes.
- A month brings several merges into `main`, not one. The first comes when the shared requests are settled, about two days in. Each set's own downloads take days more, and every day they add to the data the job merges again (at most once a day). With every request pulled that is about a week of daily merges, each one a deploy.
- The job's own pull request runs the repo's tests on next month's data. Two tests written here were pinned to this month's plan and would have failed it every month; the rehearsal found them and they now hold in any month. The rehearsal replays December's downloads, so a test pinned to a figure that only real January data would move is not ruled out.
- The Space step is tested against a stand-in for the old loop's file. The real file is on the Mac only. The installer's dry run prints the step it found, to be read before the install.
- Hong Kong and New York are not in the monthly plan. Their shares are the study's, which end in October 2026, so their search hides at the refresh of 3 February 2027.

**Open, for Cayden** (the report and both recommendations are in the pull request): whether the job should pull every request or only the ones a page uses, whether he wants an issue when a staging hides a city, and whether Hong Kong and New York join the monthly plan before February.

Answered 2026-12-30: all three, as recommended. See "The monthly job pulls only what a page reads" and "A city the month's downloads hide is said in an issue", below.

### 2026-12-20: The monthly search job after its break and security pass

A thread that built none of the job tried the twelve failures in Cayden's plan against it (the Mac asleep for a week, two runs at once, a Google block, the network dropping mid-push, a conflict on the pulls branch, a time zone change, Ego Lite not running, gh signed out, a full disk, a half-written download, the install run twice, an uninstall after a failed run) and then asked what the job can push, merge, read and write. Each fault has a test that failed on the job as built (`tests/test_trends_monthly_break.py`). What changed in how the job behaves, and why:

- **The lock names its run.** It was a folder that any run took over once it was six hours old. A run that was still going after a long sleep lost it to the next run, and two runs then worked in one worktree; a run that lost power held every later run back for six hours. The lock now holds one file named for the run's process. A live run keeps it however old it is. A dead run's lock is taken over at once, by one rename, so of two runs that try only one gets it. A lock that names no run keeps the six-hour rule.
- **A run is given four hours, then stopped.** launchd starts no second run while one is going, so a run that hangs (Ego Lite not answering, a push waiting on a network that went away) was the end of the job with nothing said. The next run opens an issue. The limit is far above what a round and a build take, and the clock does not run while the Mac sleeps. The wait is checked against the clock before a run is stopped: a `sleep` that comes back early (the rehearsal's stand-in does, and it stopped every run in its first second) is no reason to end one, and such a run then has no limit.
- **The job settles two more conflicts itself.** Rows added to the manifest on both sides are joined (the other side's rows, then this side's that it lacks), and only when each side kept every earlier row. `pulls.yml` takes the other side's copy when this side moved nothing but the range and the staging point; the range is rolled again and what was built is built again. Both came up every time a pull request was merged while the Mac held a later round, which the daily merge makes ordinary, and each stopped the job with an issue until a person merged by hand. A row changed or removed is still a person's to settle.
- **What it merges by itself is narrower.** Of `inputs/search/` only `raw/` and `plan.json` (the folder also holds `trends_geos.json`, the list an area must be in to be pulled, which the job never writes). Renames are not followed, so a file of code moved into a data folder counts as code taken away. A link or a submodule is not data. A download the data branch holds is never changed or removed and no manifest row is taken out: to remove a download, change the data branch. The same test decides whether the Mac takes GitHub's copy of its branch in.
- **Checks that cannot be read are not failed checks.** `gh pr checks` ends with 1 both when a check failed and when GitHub did not answer. Only a row that says a check failed counts as one. Six hours of no answer opens an issue. In the same way a pull request list that could not be read is no longer "none open".
- **Downloads that could not be committed are never reset away.** With the disk full `git add` could take a round and `git commit` fail; the next run's `git reset --hard` then deleted the downloads. A run now stops before that reset while downloads are uncommitted, and says so after six hours.
- **A new manifest row whose download is not whole is dropped** and the file set aside, before the commit. Committed, the pair failed the raw check on every build until a person took it out.
- **A round that writes nothing down backs off three hours, whatever its exit code,** and a day of such rounds opens an issue. Before, a round in which every request failed its page check was repeated every hour (960 page loads a day), and a block that never lifted said nothing before the 12th.
- **Silent stops now speak.** The requests due are counted with the job's own Python and a failed count ends the run with an issue (it used to read as "none due"). A Python environment that cannot be made for six hours opens an issue.
- **Smaller ones.** The job's copy of itself is made whole or not run. A mark a full disk left empty no longer stops its six hours from ever passing. An issue is cut to GitHub's size limit. Lock files a killed git left are cleared after ten minutes.
- **The install checks the job's own PATH.** launchd does not read the shell's PATH. The installer looked for `python3` in its caller's, where a new one can sit in front of macOS's 3.9. It now looks where the job will, checks that Python is 3.11 or newer, and writes its full path into the launchd file (`OCH_PYTHON`). `due_jobs.py` also runs on 3.9 again, as it says it does. Loading the job is tried again for half a minute, because launchd can still be letting the old job go when it is asked to load the new one.
- **The uninstall goes by the same lock.** A dead run's lock no longer makes it wait six hours. With `--discard` a run that is going on is ended first, with everything it started, so nothing writes into the folders after they are removed.
- **`search progress` and `due_jobs.py` open only plain files inside the raw folder.** Both read the manifest before `search stage` has checked it, and a row could name a pipe, a device or a file elsewhere on the Mac.
- **GitHub's branch reaches the Mac through the data branch, and is never checked out as it is.** launchd starts the script that is in the job's worktree, so whatever the worktree is left on is what runs the next hour, as Cayden. A branch of the month's name that shares no commit with the data branch could not be compared with it, and no answer was read as "nothing but data": the month's first run checked it out, failed, and left the worktree on it. Now a comparison that fails is "not data". The month's branch is made from the data branch and GitHub's is merged into it, so a run that fails leaves the data branch's code in the worktree. And a line of `pulls.yml` other than the two the job moves is not taken in from GitHub's branch: those lines say what is asked of Google and how often.
- **What a merge leaves on the Mac is compared with the data branch itself.** Found by `/security-review`: GitHub's branch was tested against the commit it shares with the data branch and then merged, which git does against the commit it shares with the Mac's branch. Once the Mac's branch held a commit somebody else had pushed, a second push whose files read as an older data branch plus data merged as "this file of code goes back", cleanly. Only lines the data branch once held could come back, and it took two pushes with a run between them, but a fix to the job could be undone on the Mac that way. The data branch is now merged in first, then GitHub's branch, and the result must differ from the data branch in data alone, or the Mac's branch is put back where the run found it and an issue says so.
- **A request id the plan would not make stops the round before it asks anything.** `run_round.sh` writes the id into the script it hands the browser, between quotes, and the download is saved in a folder of that name. The plan makes ids of letters, digits, dot, dash and underscore.

**Not changed, and Cayden's to weigh** (both reports are in pull request 94):

- Whoever can write to `main` runs code on the Mac as Cayden within the hour, with his GitHub sign-in and his browser profile in reach: the job runs the data branch's script and pipeline. `main` has no branch protection. With the changes above a pushed branch is no longer a second way in, so protecting `main` would now close the first.
- The job's Python environment is made with `pip install -e`, which takes the newest `pyyaml`, `numpy` and `jsonschema` (and what they need) from PyPI whenever `pyproject.toml` changes. No version is pinned and no hash is checked.
- With gh signed out the job cannot open an issue. It says so in its log and in the dry run; the backstop is the Actions refresh's warning when search is two months behind.
- A download that is complete but does not read as its request stops the build with an issue until a person removes it.
- Whether Google's figures differ with the browser's time zone was not checked. The request carries no zone.
- Nothing here ran on a Mac: launchd, macOS's `date`, `find`, `ps` and `sed`, the real Space step and Ego Lite were stand-ins or GNU tools.

### 2026-12-30: The monthly job pulls only what a page reads

Cayden, 2026-12-30, on the three recommendations in the report of 20 December (pull request 94): take all three. This entry and the next are the first two. The third, Hong Kong and New York in the monthly plan, is a change of its own and follows.

**The rule.** `index_requests_for: paired` in `config/search/pulls.yml`. The plan still holds every request, and each now says whether it is asked for (`asked`). The two shared requests of an area always are, because a city's shares come from them. A set's own request is asked for only where a page reads its index, and one place does: the alignment figures, where the set stands beside a published official figure for its city and issue and the index is the second form the gap rule needs. News against search reads the search share alone. The plan reads `published` in `v3/data/official/`, as its ranking has since 9 December, and the job writes the plan again on every run, so a set joins when its official figure is published and leaves when it no longer is. Two cities of one metro share a request, and it is asked for when either has the figure.

**What that is today.** 458 of the 1,327 requests: the 238 shared ones and 220 one-set requests in 41 cities (Hong Kong 6, New York 7). At two downloads each that is at most 916 downloads a month, from 2,654, or 23 rounds of 40 from 67.

**Why.** Under the start-month rule every staged download of an area counts, and a download can only move a start month earlier, which can hide a city and cannot bring one back. In 21 of the 121 cities the start month comes from a one-set download alone, in 19 of them from a single download (the recount of 15 December). The 869 requests no page reads were two thirds of a month's downloads and gave the site nothing but that chance. Fewer downloads also end the month sooner: the job merges into `main` at most once a day while downloads keep arriving, and each merge is a deploy.

**What it does not do.** It does not stop start months moving. The shared requests and the 220 are still pulled, and one stray early reading in any of them counts as before. Only a change to the start-month rule would stop that, and the rule is Cayden's and is not touched. No threshold and no gate changes. No download is removed: the ones already made stay in the raw folder and are read as before, for the start month too.

**A set that is not asked for.** It keeps its place in the plan, its id and its downloads. Its index stays that of the last range its own request was pulled for (November 2026 for the 869 today) and has no value for the months after, which the contract has allowed since 1.8. No page shows that index. If its official figure is published later, the next run of the job asks for it, and the index catches up once two downloads of the new range are in.

**How it is held.**

- `due_jobs.py` never lists a request marked `asked: false`, with or without `OCH_PULLS_MIN_ONLY`. A plan file written before this change has no mark and asks for every request, as it did.
- `search progress` and `search status` count the requests asked for and say how many are not (`not_asked`), and `progress` names the setting. The job's "every request is settled" and its dry run go by the same count, so nothing waits for a request that is never made.
- A value of `index_requests_for` the plan does not know, or none, stops the plan and names the setting. It is not read as `all`: that would be 1,738 downloads a month nobody asked for, made without a word. The job then stops before its round and says in an issue that it cannot read the plan.
- A test holds the meaning to the data: every search pair `alignment.json` publishes is a set whose request the plan asks for, and the plan asks for no one-set request without a published official figure.
- The setting reaches the Mac through the data branch and no other way, like every line of `pulls.yml` but the range and the staging point.

**What changed in the data.** `inputs/search/plan.json` alone: each job gains `asked` and the plan gains `index_requests_for`. No staged file and no file under `v3/data/` differs.

### 2026-12-30: A city the month's downloads hide is said in an issue

The second recommendation of the same report (Cayden, 2026-12-30). As built on 20 December the job named a city that lost its search in its pull request and merged, so the first anyone saw of it could be the site.

- **What it says.** Once the job has built and its pull request is open, it compares the staged files with the data branch's (`search compare --against FOLDER --lost`) and opens an issue labeled `refresh`, "Monthly refresh: the search downloads for <month> hide a city". It names each city whose search was shown before and is not now, and the pull request. A city that lost some of its term sets and still shows search is in the pull request's list and not in the issue.
- **It holds nothing.** Hiding is the start-month rule and the gates working as written, so the pull request merges as before, and the issue says so: nothing needs doing, close it once it is read. Holding the merge would keep every other city's new month back for a city the rule hides either way.
- **Once a city, once a month.** The job keeps the cities it has said in its state folder (`hidden-<month>`), and writes one there only after GitHub took the issue. A city already said is not said again that month, however many hourly runs find it hidden before the merge. A second city hidden later in the month is said the same day, as a comment on the month's issue while it is open; the job's limit of one issue a day for a title does not hold it back, because the job's own record already keeps a city from being said twice. If GitHub does not take the issue, the next run that can says it.
- **A comparison that cannot be made is not "no city".** If the data branch's staged files cannot be read, or the comparison fails, the job opens "the search job cannot tell whether the downloads for <month> hide a city", with what the comparison printed. The pull request already said the comparison could not be made; the issue is new. The merge is not held for this either.
- **`search compare --lost`** prints only those cities, in the words of the full report, and prints nothing when there is none. `search compare` now refuses a folder with no staged file in it: an empty folder used to read as "every city is staged for the first time", and with `--lost` it would have read as "no city lost its search".
- With `gh` signed out the job cannot open this issue either. The pull request still names the city, and the job's log says so.

Not changed: what hides a city, and the pull request, which lists every start month that moved and every city that gains or loses search or term sets, as before.

### 2026-12-30: The fewer-downloads job after its break and security pass

A thread that built none of the two changes above tried them against a month going wrong: the setting missing or misspelled, a plan written by hand or pushed to the branch, official figures that change in mid-month, GitHub refusing or out of reach around the issue, a run killed at each step of it, the record of the cities said in a state the job cannot use, a full disk, city names made of characters a shell reads as its own, and `search compare` on empty, damaged and large folders. Each fault has a test that failed on the job as built (`tests/test_trends_hidden_break.py`, `tests/test_search_asked_break.py`; what the security pass pins is in `tests/test_trends_hidden_security.py`). What changed, and why:

- **The job asks about hidden cities once more, just before it merges.** As built it asked once, after the pull request was opened or brought up to date. The comparison is with the data branch, and after the merge the data branch hides the city too, so nothing finds it lost again. A city went unsaid for good in three ways: GitHub refused the issue, `gh` could not reach GitHub in the hour a later round hid the city (git could, and the push went up), or the run was stopped between the push and the issue. In each the next hourly run merges first. The entry above says "the next run that can says it", which held only while the pull request stayed open. The merge is still not held.
- **What GitHub does not take at that last moment is kept on the Mac** (`owed/` in the job's state folder, one file for each message) and said by the next run that can, oldest first. That holds for the hidden-city issue and for "cannot tell". A message nobody could send for 60 days is dropped.
- **"Cannot tell" quotes what the comparison printed.** It quoted the build's log, which a comparison made before a merge does not have, and which did not hold the reason when the data branch's files could not be read.
- **A record that is no file is no record.** With a folder where `hidden-<month>` belongs, every hourly run found every hidden city new and said it without the daily limit, hour after hour until the merge. The job now falls back on once a day, as it already did when the record could not be written. Before a merge the city is said once more for that commit and no oftener: without a record a second city cannot be told from the first, and a merge GitHub refuses is tried again every hour.
- **`due_jobs.py` reads `asked` closed.** Only `false` meant "not asked". `"false"`, `0`, `null` and anything else read as asked, which is the 1,738 downloads a month the entry above rules out for the setting. A mark that is neither `true` nor `false` now stops the listing and names the request, and the job says it cannot count the requests due. A plan with no mark at all still asks for every request, as plans written before 30 December did.
- **`search compare` refuses a copy it cannot read.** A staged file in the `--against` folder that was cut short, empty or not a staged file was skipped, so its city read as staged for the first time and `--lost` printed nothing for it: the wrong answer, in the direction of no issue. It now fails and names the file, and the job says "cannot tell". `--against` given as an empty string is refused; it used to read the folder the command was run in. A damaged file on this side still reads as "no longer staged" and its city is named.
- **The Actions refresh writes the pull plan again.** The plan follows `v3/data/official/` (for its order since 9 December, and now for which requests are asked for), and only the Mac's job rewrote it. A refresh that moves a figure in or out of `published` left `plan.json` out of date, and its own test step then failed on `test_generated_files_are_current`. Tried with the date moved to 3 January and no new fetch: four pairs leave (Hong Kong's cost of living and environment, London's cost of living and housing), and the requests asked for go from 458 to 456. The refresh's build step now runs `search plan` after the build, and `plan.json` is in `data_paths`, so the pull request the refresh opens still merges itself. An entry of `data_paths` that names a file is now matched whole: read as a prefix, `plan.json` would also have passed `plan.json.sh`.
- **Official figures reach the Mac through the data branch only.** Found by hand in the security pass. Which one-set requests are asked for follows `v3/data/official/`, and `v3/data/` is the job's to change. So a file pushed to GitHub's copy of the month's branch that says `published` was taken in, and the plan the Mac wrote next asked Google for that set: with a file for each set, the 869 requests a month that `all` would add, by another way than the setting. The job's own build writes those files as the data branch has them, from the same inputs (in the rehearsed month its two pull requests change none of them). A change to them on the month's branch is now "not data": GitHub's copy is not taken in, a pull request that holds one is left open, and the issue names the files. It took write access to the repository, which today is also write access to `main`.
- **The rule goes by the name, and the Mac's disk reads names loosely.** Found by `/security-review` in the fix just above. The plan reads the folder as the disk has it, and the Mac's disk takes `Official` for `official`, so a file pushed as `v3/data/Official/...` was data by its name and would have landed among the official figures. The name is now matched whatever its case. A name under `v3/data/` with anything in it but ASCII letters, digits, dot, dash, underscore and slash is not data either: a letter outside ASCII can read as another name on that disk, and the pipeline writes no such name. The name check is tested; what the Mac's disk does with such a file is not, since the cloud's disk tells the two names apart.

**Tried, and left as built:**

- `index_requests_for` in capitals, with a space after the word, as a list, a mapping or a number, or as the word `none`, stops `search plan`, `progress`, `status` and the build, and each names the setting.
- A plan pushed to the month's branch is written again before any request is made. The setting pushed to that branch is refused as not data.
- City names reach `grep` and the issue as plain text: a name that is `-n`, `--help`, `.*`, `$(...)`, backticks or a quote runs nothing and matches only itself. The 1,000 ids in the gazetteer are all letters, digits and dashes.
- The month's issue closed by hand, then a second city: a new issue opens. A city said is not said again after the merge and a new round in the same month.
- A disk that fills in the middle of a run: the city is said once a day at most, not every hour.
- A request that is no longer asked for after one download holds nothing back: the job's "every request is settled" counts only what is asked for.
- `search compare --lost` on 1,500 cities with files of real size names every hidden one and no other.

**Known, and left:**

- A run that is killed between GitHub taking the issue and the record being renamed says the city once more the next hour. A message kept in `owed/` can be said twice the same way. Twice at most.
- With GitHub out of reach and the Mac's disk full at the same last moment, the city is in the job's log and nowhere else. The pull request still names it.
- The issue is about the staged files. A city hidden because search is past its expected update is hidden by the stale rule and is not in it.
- Two `index_requests_for` lines in `pulls.yml`: the last one counts, as YAML reads it. The file reaches the Mac only through the data branch.
- If the Mac's build ever wrote an official figure differently from the data branch (a `main` whose data files are not what its inputs build, or a Mac that rounds a figure differently from GitHub's machines), the job now stops with "the search branch holds changes that are not data" and names the files. Before, the first was mended by the job's pull request without a word and the second failed that pull request's checks. Neither was seen in the cloud; the job has not run on the Mac.

**Not changed, and Cayden's to weigh:**

- A new file whose name differs only in case from one the data branch holds (a download, say) is data by its name and lands on the same file on the Mac's disk. That is as old as the job, not part of this change, and the raw check stops a build on a download that no longer matches its row. It takes write access to the repository, so it counts once `main` is protected.
- With the date moved to 3 January and no new fetch, `tests/test_gates_and_io.py::test_what_the_three_cities_measure` fails. It pins which official issues Hong Kong publishes, and two of them go past their expected update. If January's fetch brings no newer figures for them, the refresh of 3 January fails its test step and opens an issue. That test and those series are outside this change and were not touched.

**Not checked:** nothing here ran on a Mac (launchd, macOS's `find`, `date`, `head` and `tail`), and `gh` and Ego Lite were stand-ins, so GitHub's real rate limits and its search of open issues by title were not tried. What the Mac's disk and git do with two names that differ only in case was reasoned about and not run.

### 2026-12-30: Hong Kong and New York are pulled monthly, with the study's requests and the study's arithmetic

The third recommendation of the report of 20 December (Cayden, 2026-12-30: take all three). Hong Kong's and New York's search shares are the study's, from its downloads of 17 and 18 November 2026, which end with October 2026. The stale rule hides them at the refresh of 3 February 2027. Hong Kong would lose six term sets and New York eight, and alignment twelve published pairs.

**What is pulled.** The study's three requests for each city, with the study's term sets and areas as `inputs/study/search_term_sets.json` holds them: A (Economy, Safety, Housing, Transport, Environment), B (Economy, Health, Education, Cost of living, Governance) and C (Economy, Culture, Technology, Community, Safety). Six requests, twelve downloads a month. In the plan they are shared requests: always asked for, pulled first, and the month's build waits for them. London is left out as before, because its area fails the search gate.

**How the shares are computed.** By the study's own arithmetic (its `src/trends/build_trends.py`, Appendix B of its methodology) and not by the nine-set rule of the other cities, so the figures stay the ones the study defined.

- "<1" is 0.5.
- In each download a set is divided by Economy in the same month. Where Economy reads 0 the ratio is missing.
- A ratio is averaged across the downloads of its request. Safety comes from request A; request C's Safety is not used. Economy's ratio is 1 in a month where each of the three requests has a download with Economy above zero.
- A share is a ratio over the sum of all twelve. If one of the twelve is missing, the month has no shares.
- A zero month is one in which the set reads zero in at least one download of its request (for Economy, of any of the three).

Culture, Technology and Community are not shown and stay in the denominator, as they do today.

**Which downloads.** The rules the other cities have, unchanged. A download is read only once it is staged, and is averaged only with downloads of the same range. The figures come from the newest range in which all three requests have two downloads at least 20 hours apart. Until there is one, the file is the study's table, as today. Once there is, every month in the file comes from that range's downloads. The study's months are not kept with new months added on: a Trends value is scaled within its range, and one series is not made from two.

**Two checks. Their pass lines are written here on 30 December 2026, before any download of these six requests exists for v3.** The first can be made on 3 January 2027.

1. *The code reproduces the study.* Given the study's own raw downloads, the code must give the study's published table (`search_attention_monthly.csv`) for its three cities, twelve sets and 274 months, 9,864 rows: every ratio and every share to within 0.000000001, and every count and flag exactly (downloads counted, downloads reading zero, zero month, shares defined, the request a set comes from). It is a test, so one row that differs fails the checks.
2. *The new downloads agree with the study's.* At every build, for each city, over the months in which both the study's table and the new one have shares, and for each term set v3 shows that passes the search gates on the study's table (six in Hong Kong, eight in New York):
   - the correlation between the two series of 12-month averages is at least 0.90, and
   - the new mean share is within 10% of the study's (their ratio is between 0.90 and 1.10).

   If one such set misses either line, the city keeps the study's table whole. Its new downloads give no figure, the file says so, and the job says so in an issue. Nothing is shown from downloads that did not pass.

**Why these lines.** The yardstick is the study itself: its two downloads of each request, one against the other, with shares computed from the first download of each request alone and from the second alone. Across the fourteen sets compared, the correlation of 12-month averages lies between 0.976 and 0.999 and the ratio of mean shares between 0.973 and 1.026. The check sets an average of two downloads against an average of two, which is steadier than one against one. Each line leaves about four times the worst disagreement in that yardstick: 0.10 below a perfect correlation against 0.024, and 10% against 2.7%. A resample of the same request stays well inside them. A request that asks something else (another area, a term set that changed, a history Google has rescaled) should not.

12-month averages are compared because the cards and the lines on the charts use them, and one month of a small set is mostly sampling noise (one download against the other, month by month: 0.88 to 0.995).

A set that fails the gates on the study's table is not compared. Hong Kong's Education reads zero in 59% of months, and its two downloads correlate at 0.74 on 12-month averages. It is not shown, and its noise would decide for the sets that are. It stays in the denominator, so a fault in its request still moves the shares of the sets that are compared.

**The lines are not moved to make a city's search appear.** They are in `config/search/pulls.yml` (`study_monthly.agreement`), which reaches the Mac through the data branch only. A change needs its reason there and here, as for the alignment thresholds.

**What the checks do not cover.** A set that fails the gates on the study's table and passes them on the new downloads is shown under the gates, like any city's set, without having been compared. If Google revises its history so far that a city no longer agrees with the study, the city keeps the study's table, and the stale rule hides its search once that is past its date: the issue says which line was missed and by how much.

**What was built (same day, after the lines above were committed).** `study/trends_monthly.py` holds the study's arithmetic, the comparison and the reading of the downloads. The plan has the six requests: 464 requests are asked for today of 1,333, at most 928 downloads a month. `build_search` in `study/build.py` takes the downloads when they are complete and agree, and otherwise builds the study's table as before. The search file records the comparison in `method.study_agreement` once it could be made (contract 1.9), and its provenance says `basis: "pipeline"` when its figures come from v3's downloads. `python -m och_pipeline search study` prints a line for each city. The monthly job puts the lines in its pull request and opens the issue "the search downloads for <month> leave a city on the study's data", once a month for each city and reason (requests not complete, or downloads that do not agree). It asks once more just before it merges, and keeps an issue GitHub does not take then for the next run, the way the break pass of the hidden-city issue set out (entry above): the two share one piece of the job (`once_a_month`).

**A month that misses a line after a month that met them.** The city goes back to the study's table, not to the earlier month's downloads, and that table is stale from February 2027, so the city's search is then hidden. This is the rule as written above: the figures come from the newest complete range or from the study, and the build does not choose among ranges. Falling back on the last range that agreed would keep the city shown for up to two more refreshes while a person looks. It was not built, and is open for Cayden.

**No real download exists yet, so what has been tried is the path.** The January rehearsal (`tests/test_trends_rehearsal.py`) hands back the study's own downloads of the six requests with every cell of 3 or more moved up or down by about a tenth, or left, by a hash of the cell. On those both cities move to the new downloads in the first data pull request. Their agreement figures there (lowest correlation 0.9856, mean shares 0.9750 to 1.0193 of the study's; 0.9857 and 0.9751 to 1.0192 before the break pass below stopped a figure from being rounded towards the line) describe the resample and are not a result about Google's data. A second made-up January, rougher, with Hong Kong's Housing read a third higher, leaves Hong Kong on the study's table with the reason in the file while New York moves.

**Tests that assumed these two cities never change.** A data pull request merges itself only when the repository's checks pass on the new data. Eight older tests held Hong Kong's and New York's search to the study's figures as they are today: every share equal to the study's, `basis: "study"`, an index read from the study's raw downloads for every month in the file, three that built Hong Kong's file from the repository's raw folder and expected the study's table, one New York page's reading named in a browser test, and a phone test that swiped at five fixed heights on New York's page. Each would have stopped January's pull request, and with it every city's data for the month. They were found by running the pipeline's tests and the site's browser tests on the data the two made-up Januaries produce, and each now states the rule for both cases: the study's table, or a file built from the month's downloads. A new month can still move a reading on a page; a test that names a figure of these two cities is the thing to look for when a data pull request fails its checks.

**Their readings will move.** Fresh downloads are a new sample. On the made-up January two of New York's published readings against official figures changed band (Safety from a middle reading to too uncertain, Housing from no strong link to too uncertain). That is the alignment rules working on new data, not a fault, and the same can happen with real downloads.

### 2026-12-30: Hong Kong and New York monthly, after its break and security pass

A thread that built none of the entry above tried it against a month going wrong: a figure a hair outside a pass line, downloads that take a term set from a city or bring one in, a third download of a request, a download cut short, downloads that start later than the study's or say nothing about years of it, building twice, the change reaching `main` while the Mac holds a month's branch, and the tests the job's own pull request runs on next month's data. Each fault has a test that failed as built (`tests/test_study_monthly_break.py`: 10 of its first 23 tests failed). The pass lines, the study's inputs and the study's arithmetic are unchanged. Nothing was downloaded, nothing ran on a Mac and nothing was spent. What changed, and why:

- **A pass line is the line as written.** The comparison rounded each figure to four decimals and then judged the rounded figure. A correlation of 0.89996 was stored as 0.9000 and passed "at least 0.90"; a mean share 10.004% from the study's was stored as 1.1000 and passed "within 10%". The figures are still stored to four decimals and judged as stored, so a reader who applies the lines to the file gets the build's answer. A correlation is now cut and never rounded up, and a ratio of means is taken away from 1, so neither is stored better than it is. The lines did not move: this is what 0.90 and 10% say. A line written with more than four decimals is refused, because a stored figure could not be held to it.
- **A term set that goes or comes is named.** Which sets a file built from the downloads shows is decided on those downloads, by the gates every city has. Hong Kong's Health reads zero in 25 of the study's 274 months and Housing in 23, and the check allows a tenth of the months. A fresh pair of downloads reads zero in other months. As built a set could leave a page, or one the study's table does not show could come onto it without having been compared, and nothing said so: the city's line named only the sets compared, and `search compare` reads `staged/search/`, where these two cities have no file. The line in `search study`, and so in the data pull request, now names each set no longer shown with its count of zero months, and each set shown now that was not compared. No issue is opened for a set. An issue is for a city.
- **The line says how many of the study's months could be compared.** Only the months both tables have shares for are compared. Downloads in which Economy reads zero for years give no shares there, and the months left can still meet both lines: in the test, 190 of 274. As built the line gave the first month compared as the month the downloads start in and did not say that 84 months went uncompared. It now gives the range the downloads cover and counts the months without shares. The rule is not changed (see "Cayden's to weigh").
- **Three more tests held these two cities to the study's table.** The entry above found eight. A ninth, `test_what_the_three_cities_measure`, names the six and eight term sets the study's table shows, so a month that takes one away failed the job's pull request and held every city's search. A file built from a month's downloads is now held to what it says itself: the downloads agree with the study's, the city list names exactly the sets the file shows, and a set is shown only where its own checks pass. A file on the study's table is pinned as before. A tenth said two downloads were averaged; a request downloaded a third time is averaged over three, and the test now asks for as many as the requests have, and at least two. An eleventh is in the browser tests: Hong Kong's page was pinned to seven rows, and a month that brings in Safety draws eight. The refresh fixes merged the same day read that count from the month's data, so it was not restated a second way here.
- **A run that ends at once no longer trips its own watcher.** Found when the January rehearsal failed on a busy machine with "nap: unbound variable". A run is given four hours by a watcher that sleeps in the background, and the run stops the watcher when it ends. A run that ends at once (one that is backing off, say) could stop the watcher before its sleep had started, and the watcher's trap then read a name that was not set yet. The run itself had ended well; the line went to the job's error log and failed the rehearsal, which allows a quiet run no output. This is as old as the job and not part of the two cities' change. The name is now set before the trap (`tests/test_trends_monthly_break.py`, under bash 5 and bash 3.2.57).
- **This pass's own tests had the same fault.** One of them set New York's committed file against a test folder with no New York download, which fails in a month whose committed file comes from downloads. It was found by running the new tests on a made-up January, and it is fixed.

**Whether the restated tests still catch a fault** was tried by planting faults in the build of a made-up January and rebuilding its data, as the job would. Eleven faults in all. A share written 0.01% off, the study's months kept from the study's table with the newer months from the downloads, a file that says it is the study's while its shares come from the downloads, zero months left uncounted, and downloads that miss a line used all the same each fail the restated tests. Three changes to the arithmetic (Economy left out of the denominator, a zero month needing two downloads, one download used and not the mean) fail the test that rebuilds the study's published table. Three planted faults showed a gap:

- The index read from the study's downloads while the shares came from v3's. On today's data no set of either city carries an index of a shared request (each is too coarse), so the fault changed no file. A test now takes the floor away and holds the index to the new downloads month for month.
- A ratio kept where Economy reads zero. The study's own downloads never read zero for Economy, so the test that rebuilds its table cannot tell. This pass's tests on months without shares do.
- A comparison that says "passes" whatever it found. The tests of the comparison failed, but no test that reads the built files did, and the data validated. A data test now reads the recorded comparison as a reader would: the lines are the ones in `pulls.yml`, each set passes exactly when its stored figures meet them, and the city passes exactly when every set does.

**The change reaching `main` while the Mac holds a month's branch** is now rehearsed (`tests/test_trends_rehearsal.py` with `OCH_REHEARSAL_BEFORE`): the Mac is installed from the tree before this change, pulls for three days and holds an open data pull request, and the change then lands on `main` with `search plan`, `search build` and `build` run on `main`'s data. All three are needed; without `search build` the build stops on staged files of the older contract. The next run takes `main` in, settles the files the job writes, keeps every official figure as `main` has it (so the rule that official figures are not data does not fire), waits for the six new requests, and builds both cities from their downloads once each request has two. The data pull request merges itself and no issue is opened.

**Tried, and left as built:**

- The study's twelve real downloads read as the plan's six requests: the same items in the same order, the area named as Google wrote it. They are the only real downloads of these requests there are.
- Downloads that all start later than the study's meet the lines on the months they have, and the build then stops and names the city: the table is not trimmed. A download cut short stops the build and names the city.
- Building twice gives the same file and the same line. A month without shares at the end of the downloads is a gap in the file and the build goes on.
- The city's line and the lines of a kept city reach the pull request and the issue as quoted text made of config names, checked dates and numbers. `/security-review` on the branch reported nothing.

**Known, and left:**

- The six requests are shared requests, and before the 12th the build waits until every shared request has its two downloads. They add about a day to the month's first build.
- A set of these two cities that goes is named in the pull request and not in an issue. For every set of a city to go at once, each would have to read zero in more than a tenth of the months.
- Fresh downloads of the six requests pushed to the month's branch by someone with write access to the repository are taken like any city's downloads. For these two cities they have to stay inside the two lines to be used; other cities have no such line. Write access to the repository is today also write access to `main`.

**Cayden's to weigh:**

- Whether downloads have to give shares for every one of the study's months, or for some share of them, before a city moves to them. Today any number of common months can pass, as long as there are three 12-month averages. A floor would be a new pass condition, so it was not added here; the line now counts the months so that a person sees it.
- The open item of the entry above stands: a month that misses a line after a month that met them goes back to the study's table.

**Not checked:** a real download of the six requests does not exist, so whether Google's January answers agree with the study's at 0.90 and 10%, which months read zero in them, and whether Google has rescaled its history since November are unknown until the job runs. Both rehearsals resample the study's own downloads and never change which cells read zero. Nothing ran on a Mac. Lighthouse was not run again.

## News (Thread 5)

- 2026-12-08. **National dailies excluded from London's panel.** The Express, Telegraph,
  Sun and Metro passed the rule because they are based in London, but they are national
  papers; the Mail, Mirror and Guardian were already out on share, and the national
  weeklies were excluded. Items already labeled for these outlets are dropped at build
  (the panel file is the record). London keeps the Evening Standard, MyLondon, City A.M.,
  Londonist, LBC and the borough titles.
- 2026-12-08. **One Newsquest title for London, borough papers included.** The cap keeps
  This Is Local London and drops Ham&High, the Hackney Gazette, the Newham, Ilford and
  Romford Recorders and others. They are real borough papers, but they run one shared
  London feed, and counting them separately would overstate the number of independent
  outlets. Kept as decided.
- 2026-12-08. **Test-city panels were reviewed by hand; other cities are not.** About 90
  exclusions came from reading the three test cities' candidate lists (trade titles,
  entertainment and lifestyle magazines, fan sites, listings, aggregators, places of the
  same name abroad). For the other cities the safeguards are the rule itself, the
  exclusion list as it stands, the 85% about-the-city gate and per-category validation.
- 2026-12-08. **Test-city labeling ran without a Console balance check.** The batch was
  estimated at $5.70 (158,222 items) against $144.67 of Ultra credit read earlier the same
  day; the Mac's browser profile for the Console was not reachable. Nothing can be billed
  beyond the credit with auto-reload off.
- 2026-12-07. **Panel stability check before any news category publishes** (Cayden's
  requirement). Shares were already per outlet, then averaged across the outlets present
  that month. Every month where the set of outlets changed is now marked in the news file
  (`method.breaks`). Each city and issue is compared with a series built only from outlets
  present in 90% of months. "Disagree" is defined in `gates.yml` (news.stable_panel): the two
  12-month rolling means correlate below 0.8, or the latest 12-month change, the figure the
  page shows, points different ways (changes under 10% of the level count as no change).
  Why these: the page shows a 12-month level and its change, so the check tests exactly
  that; rolling means are used because a single outlet's month is noisy, and 0.8 is a
  conventional bar for "the same series". With fewer than two steady outlets nothing can be
  checked and the city's news stays hidden. The comparison is in VALIDATION.md.
- 2026-12-07. **Presence rule lowered from 90% to 50% of months.** GDELT stopped reading
  the Evening Standard for 24 months, amNY for 31, the Staten Island Advance for 30 and The
  Standard (Hong Kong) for 24, so at 90% every strongest local in the three test cities was
  out and syndicated feeds with steady volume got in. Continuity is still enforced where it
  matters: the publishing gate needs three outlets present in every month since 2020.
- 2026-12-07. **Publishers are read from the outlets' own home pages.** A hand list could
  not keep up: the fourth London run picked 11 more Newsquest titles from outside London.
  Publishers name themselves in their footers ("Newsquest", "Reach plc", "Schneps Media"),
  so `news publishers` reads each eligible outlet's home page once and records the match.
- 2026-12-07. **Not local news, excluded:** OK! magazine, Digital Spy, Artdaily, the
  Architects' Journal, and Harringay Online (a community forum).
- 2026-12-07. **One outlet per publisher.** The third London run picked 13 Newsquest titles
  out of 15, carrying one shared London feed (two are not London papers: Ludlow and Greater
  Manchester). Counting them as 13 outlets would overstate both the 3-outlet gate and their
  weight, so a panel keeps the largest title of each publisher in `news_publishers.yml`.
  The map is hand-kept and grows when a panel shows the pattern.
- 2026-12-07. **Excluded:** aol.co.uk (aggregator), singtaousa.com (Sing Tao's US edition,
  not the Hong Kong paper), alarmeringen.nl (Dutch alert feed).
- 2026-12-07. **Hong Kong's panel balance is described, not corrected.** Three of its five
  rule outlets are Beijing-aligned. The rule chooses by coverage, not by stance; choosing by
  stance would be an editorial judgment the method avoids. The method note says so and the
  page lists the outlets.
- 2026-12-07. **Home share lowered from 35% to 25%.** After the borough fix, the New York
  Daily News is New York's most covered city outlet with 89% of its places in the US, but
  only 26% of its city items name New York because it also covers the nation. National
  papers stay out at 25% (Mirror 25%, Guardian 23%, Daily Mail 23% for London). This is a
  panel rule, not a publishing gate; the 85% about-city gate is unchanged.
- 2026-12-07. **Country-code addresses must match the city's country.** The second run
  still put a Polish, a Brazilian and two Dutch sites in London's panel with 50-69% of their
  places in the UK; GDELT's place matching cannot catch that, the web address can. Endings
  sold as generic names (.io, .tv, .fm, .cc) are ignored. Raising the home-country bar to
  75% instead was rejected: it would drop Hong Kong's own papers, which name mainland places
  often.
- 2026-12-07. **Three more excluded hosts:** a Guadalajara (Spain) paper and a Manhattan,
  Kansas radio station that GDELT places in London and New York, and a Saint Petersburg host
  with four months of items placed in London and New York.
- 2026-12-07. **Outlet panels match boroughs to their city.** The first discovery run found
  no rule outlets for New York or Hong Kong, because the gazetteer lists Brooklyn, Manhattan,
  Queens, the Bronx, Kowloon and Victoria as cities of their own and each place went to the
  nearest one. `config/news_city_parts.yml` lists 35 entries that lie inside another city's
  own boundary; for news they count as that city and get no news of their own. Neighbouring
  cities (Giza, Guarulhos, Incheon) stay separate.
- 2026-12-07. **A place counts only inside the city's own state or province.** GDELT's
  first-level area code must match the city's most common one, so Newark does not count as
  New York and Shenzhen does not count as Hong Kong. Same rule in discovery and in the
  article filter.
- 2026-12-07. **City-states match GDELT's country entry.** GDELT often places "Hong Kong",
  "Singapore" and "Macau" as countries, not cities, so that entry counts for the city.
- 2026-12-07. **Home-country check, 30%.** An outlet joins a panel only if at least 30% of
  its items that name any place name a place in the city's country. A Polish and a Spanish
  paper topped London's first list because GDELT put many of their places in London.
  30% is a starting value, to be checked against the test cities' second run before
  `gates.yml` is frozen; it is a panel rule, not a publishing gate.
- 2026-12-07. **An outlet is a registrable domain** (`hk.on.cc` and `orientaldaily.on.cc`
  are one outlet, on.cc).
- 2026-12-07. **Excluded hosts added:** stock-exchange announcements (investegate.co.uk),
  share-price chatter (lse.co.uk), market data (marketscreener.com), a financial newswire
  republisher (finanznachrichten.de) and TV listings (tvguide.co.uk). None is local news.
- 2026-12-07. **BigQuery can run in the cloud** when the secret `OCH_GCP_SA_JSON` holds a
  service-account key; otherwise it runs on the Mac as before. Every query still dry-runs
  first and runs under a byte cap.

### 2026-12-08: Chinese pages count characters, not spaces

The validation fetch kept a paragraph only if it had six or more space-separated words, and cut openings at 90 words. Chinese has no spaces, so almost every Hong Kong Chinese-language page came back with no opening and counted as unreadable (on.cc 0 of 78, takungpao 0 of 67). Reason for the change: the rule measured the script, not the page. Now two CJK characters count as one word, close to the usual ratio for Chinese text, so a Chinese opening is about 180 characters. `news fetch --retry-unreadable` drops the stored unreadable rows and fetches them again. hket.com and news.mingpao.com refuse the request (403) and stay short; if their cells stay below the sample size, the validation report says so.

### 2026-12-08: A language group too small to sample does not decide a city

Hong Kong's labeled items include a few in languages other than English and Chinese. They form an "other" group, and the validation draw found one readable item in it. A category passes in a city only when it passes in every language group, so that one item would have failed every Hong Kong category, and scoring crashed on it. Rule now: a group with fewer labeled items than `min_language_items` (3,000, the size a language needs to be its own group) is scored and reported, but does not decide whether a category passes. Reason: a group that small cannot be sampled to the 300 the method asks for, and it carries too little weight to move the series. London's "other" group (283 sampled items) decides only if its labeled pool reaches 3,000; the validation report states which way it went. The validation report states the group's size and that it did not decide.

### 2026-12-08: Test-city results, and the gates are frozen

Score and build on the three test cities (validation report: `v3/docs/news/VALIDATION.md`, gates table: `v3/docs/news/GATES.md`):

- New York passes the news gate (94.0% of sampled items about the city, median 476 labeled items a month, at least 5 outlets every month). Economy, Housing, Transport and Governance publish. Safety, Environment, Health and Education pass validation but fail the stable-panel check, so they are hidden. Cost of Living fails validation (kappa 0.52).
- Hong Kong fails on share about the city: 81.9% against 85%. Outlets (at least 7 every month) and volume (median 818) pass. On the Chinese side Economy, Transport, Environment, Education and Cost of Living fall below kappa 0.61.
- London fails on share about the city: 83.3%. Every issue also fails the stable-panel check: only two outlets are present in 90% of months, and their series does not track the panel's.

Decision: no gate moves. Cayden's rule is that a gate never moves to let a test city pass, and there is no reason other than the result to move any of these. `gates.yml` is set to `frozen: true` before any other city runs. Hong Kong and London keep their news data files with `published: false` and the reasons in each file's `gate` block.

### 2026-12-08: Tests follow the pipeline's figures, not the study's

Three tests compared the news and validation files with the fall study's published numbers. Once the pipeline's own aggregates are in `v3/pipeline/inputs/news/`, the news files come from those instead, so the tests now recompute every monthly share from the label counts (independently of the build code), check each category's kappa against the scored languages that decide the city, and pin the new gate results. `method.labeling.items_labeled` now gives the city's own count; it was showing the total for all three cities.

### 2026-12-08: Leipzig's gazetteer row is named after a district

The v2 gazetteer names Leipzig's row "Großzschocher" (a district in the south-west of the city) while carrying Leipzig's population, 597,493. `gazetteer.NAME_FIXES` gives it its name, so its id is `leipzig`. The id was never published, so no published id changes.

### 2026-12-08: All-cities BigQuery pull went $0.78 over the approved amount

Cayden approved up to $6 on his card beyond the Cloud credit. The pull ran four queries at list price ($6.25 per TiB, December free tier already used): main extract 1.43 TB $8.14; city filter, cleaning and duplicates 400 GB $2.27; sample draw 38 GB $0.22; monthly counts 8.6 GB $0.05. Total $10.68. With $3.90 of credit left, about $6.78 falls on his card, $0.78 over. Cause: `--cap-usd 9.8` capped each query, not the step, and the city-filter step scales with the number of cities (it was $0.03 for three). Fix: `--cap-usd` is now one budget for the whole step; each query is capped at what is left (`run.Budget`, tested). Cayden was told the same day. No further BigQuery query is needed for labeling.

### 2026-12-08: All-cities labeling, first credit cycle

Submitted 10 batches: 48 cities, 3,404,340 items, estimated $122.73 on this cycle's Ultra credit (approved amount $128, leaving a $10 margin under the logged balance of about $138.49, because the Console balance could not be read). Hong Kong and New York are fully labeled from the test run; 122 cities wait for the next cycle (about 5.2 million items, roughly $190 at the test run's rate).

The planner put cities with the most items first, not the most people, so Tyumen and Omsk went ahead of Singapore. Cayden asked for the largest cities first, which reads as population. The submitted batches stay (cancelling would waste what has already been processed, and the next cycle should cover almost every remaining city anyway). From the next run, `plan_by_city` orders by gazetteer population. Shenzhen has fewer than three panel outlets, so it is not in the news pull at all.

### 2026-12-08: Validation samples only for cities that pass the count checks

The news gate has two checks that need only label counts (3 or more outlets every month since 2020-01, and a median of 300 or more labeled items a month) and one that needs the validation sample (85% about the city). A city that fails a count check cannot publish news whatever its sample says, so `news draw` for the all-cities run first runs the count checks (`precheck_all.json` on the Mac) and draws samples only for the cities that pass. Reason: each validation item costs three coder calls and a page fetch, and the coders' credits are limited. The three test cities keep their test-run validation.

### 2026-12-08: The news freeze sits in the news section of gates.yml

Merging `v3` brought the official thread's pattern: each voice's section carries its own `frozen` flag (official is frozen), and the top-level flag stays false until every voice is calibrated. The news freeze moved to `news: frozen: true` to match, so search and alignment can still calibrate. No threshold changed in the merge.

### 2026-12-12: Wrong-place outlets come out of the news panels; changed cities wait for a rescore

A design review found two American papers in Saint Petersburg's panel: tbnweekly.com (Tampa Bay Newspapers, St. Petersburg, Florida) and progress-index.com (Petersburg, Virginia). Confirmed from the stored counts. All 295 of the city's English validation items came from them.

**Cause.** GDELT places a bare "St. Petersburg", "Phoenix", "Valencia", "Lima" or "Alexandria" in the larger namesake. The panel rule's country check (30% of an outlet's places in the city's country) counted those misplaced mentions as places in the city's country, so it could not catch a namesake's paper: tbnweekly scored 35%. Outside the city, it named Russia 77 times and the United States 7,342 times.

**Fix in the rule.** A new panel check (`config/news.yml` `panel.min_home_vs_foreign`, 0.3) is measured outside the city. An outlet must name the city's country at least 0.3 times per mention of its most-named other country, or have a decision in `config/news_panel_review.yml`. A flagged outlet with no decision stops `news panels`. City-states are not measured, because their country is the city.

The line was set from the stored discovery counts for all 172 cities, before any result was recomputed. Every namesake found is under 0.17. The band up to 0.3 also holds real outlets of capitals and small countries: Belgrade's papers score 0.22 to 0.33, because GDELT codes Serbia RI against the city's RB. That is why a flag asks for a decision instead of removing the outlet. The screen cost $0.004 (one query on the discovery table, logged).

**One rule for every city**, set with the coordinator under the autonomy rule. Cayden can reverse it.
- (a) Wrong-place outlets (namesakes, another country) and sites that are not news outlets (single-team fan blogs, a team's own site) come out.
- (b) An outlet based in another town comes out when that town is outside the city's named metro area. This is the line Cayden set for search areas. New Braunfels is in the San Antonio-New Braunfels metro area, so its Herald-Zeitung stays.
- (c) Cayden's rule (2026-12-12, 5:12 PM): any other outlet stays only if its newsroom is confirmed inside the city's metro area. Unconfirmed ones stay out until confirmed. This covers statewide or regional outlets based elsewhere, and outlets whose base could not be found. It replaced an interim rule that kept them as `open`.

The review file holds 96 decisions: 72 exclude and 24 keep. As first written it had 59 exclude, 24 keep and 13 open. The break pass settled two open outlets under (b). Under (c), ten more came out: masslive, massachusettssun, eubusiness, capitolfax, tiempo.com.mx, laparadadigital, funkytaurusmedia, lenpravda, sputnik-georgia and police.gov.sg (police.gov.sg because it is not a news outlet). afl.com.au was first kept, because AFL Media's newsroom is in Docklands, Melbourne; the break pass took it out under (a), below. The flagged band was reviewed for all 172 cities. The full panel was reviewed by hand for the 16 cities that publish news or pass the pilot's D1. Fan blogs were also looked for in the other English-language panels. The other cities' panels have not been checked for (b) or for non-news sites, and that check comes before any of them publishes.

**Fix in scoring.** `news score`, `news code` and `news pilot` now use only validation items from outlets in the current panel. Before, an outlet that left the panel after the draw was still scored. Scores record their outlets. `news build` keeps no score for a city scored on outlets that have since left its panel, and keeps only panel outlets' volume rows. A failing test came first for each change.

**Committed results.** `news hold` applied the exclusions to `inputs/news` without the Mac's working files. It removed the outlets' counts, volume and audit rows, and the scores of the cities whose panels changed: 28 cities, 22 of which had a score (Alexandria, Las Vegas, Tijuana, Vilnius, Hannover and Tbilisi had none). Brussels, Hannover and Tbilisi were added by rule (c), and Melbourne by the break pass. Those cities fail the about-city check until `news prune`, `news score` and `news build` run on the Mac. No gate moved and nothing was hand-edited on the site.
- Of the seven cities that published news, Saint Petersburg, San Antonio and Ciudad Juárez are held.
- New York, Lviv, Tunis and Tyumen are unchanged.
- Valencia (Venezuela) and Alexandria (Egypt) have no outlet left: all of Valencia's were Spanish or Californian, and all of Alexandria's were American or Italian.

**Effect on the location-rule pilot** (`docs/news/pilot_d_summary.md`, computed on the old panels). Of the cities passing all three checks:
- With no filter, 5 of 8 stand on clean panels and 3 wait for a rescore.
- Under D1, 6 of 16 stand (Lviv, London, New York, San Diego, Tunis, Tyumen). Nine wait (Boston, Chicago, Ciudad Juárez, Melbourne, Phoenix, Saint Petersburg, San Antonio, Sarajevo, Singapore), and Valencia drops out.
- Under D2, 15 of 22 stand, 6 wait and Valencia drops out.

The rescore and a new `news pilot` run use the existing labels and coder answers, so they cost nothing. They need the Mac.

### 2026-12-12: What the break pass changed in the panel review

A thread that built none of the panel review tried to bring an excluded outlet back, or keep a held city publishing, by every path it could find. Each item below had a failing test first. No gate moved.

- **Score, code and build stop while the working panel holds an excluded outlet.** The review is applied to the Mac's working panel by `news prune`. Run before it, `news build` read the old panel as current: the excluded outlets went back into `inputs/news` and their cities kept the scores earned with them, so Saint Petersburg would have published again with the two American papers. `news score` would have counted their items. The three steps now read the working panel through one function that stops and says to run `news prune` first.
- **A review decision applies to hand-picked outlets too.** Prune kept every hand-picked outlet whatever the review said. A decision in the review file is about one outlet in one city and is later than the hand list, so it wins. The general exclusion list still leaves hand-picked outlets alone, as before.
- **A carried test panel is checked against the review.** Hong Kong, New York and London are carried whole from the test run, panel included. If the review excludes one of their outlets the build stops and says the test cities must be run again without it. No decision does today.
- **`news hold` rewrites the panel last.** It wrote the panel before the scores. Stopped between the two, the next run found nothing left to take out and left the old score in place, so a held city could publish. The panel is what says an outlet is still to be removed, so it now goes last and a stopped run is done again in full. Hold also no longer needs the audit file (the one kept file a pull may lack), and it matches an outlet by its site, as the panel step and prune do.
- **A city with no outlet left is no longer listed as labeled.** The build lists a city as labeled only while it has counts. `news hold` left Alexandria and Valencia in `meta.json`'s list with no rows behind them. The data build that writes news for every passing city (the launch pages' pull request) stops on a labeled city with no rows, because that is what a cut-off file looks like, so the two together could not build. Hold now leaves the files as the build would write them: 170 cities labeled, and it checks that on every run.
- **A review entry must be a decision.** Only `exclude` takes an outlet out and any entry counts as reviewed, so `exlude` kept its outlet in and switched its flag off. An entry that is not `exclude` or `keep` now stops every step that reads the file. So do two entries for one site in one city (entries are matched by site, and the later one used to win) and a file of the wrong shape.
- **Two open outlets were checked and follow rule (b).** Cities 92.9 (`cities929.com`, Chicago's panel) is WRPW, licensed to Colfax, Illinois, in the Bloomington-Normal market: the Pantagraph's town, which is excluded. Capital.ba (Sarajevo's panel) has its head office in Banja Luka, outside the Sarajevo area like the excluded Bihać broadcaster. Both are now `exclude`, and `news hold` took their rows out of `inputs/news` (Chicago and Sarajevo were already waiting for a rescore, so no other city is held and nothing published changes). `ilpiccolo.net` was recorded as a Trieste daily; it is the paper of Alessandria in Piedmont, a namesake of Alexandria. Its decision was already `exclude`; the reason is corrected.

After Cayden's rule of 12 December (5:12 PM) the news thread settled the eleven outlets still open: ten out, afl.com.au kept. The break pass read that change against the rule and changed two things, each with a failing test first:

- **`open` is no longer a decision.** The file has no open entry, but the step that reads it still took `open` as a decision. Such an entry keeps its outlet in the panel and passes the namesake check as reviewed, which is the interim rule his rule replaced. An entry must now be `exclude` or `keep`; anything else stops the step.
- **afl.com.au comes out under (a).** It is the Australian Football League's own site, written by the league's media arm in Docklands. The Cowboys' and the Broncos' own sites are out as "not a news outlet", and so are the Singapore police's releases, in the same change that kept the league's site. A body's own site is treated the same in every city, whether it is a team, a league or a police force. Rule (c) asks where a newsroom is; it does not make a site a news outlet. `news hold` took its rows out and Melbourne waits for a rescore with the others. Melbourne publishes no news today, so no page changes. Cayden can reverse this with one line in the review file and a rescore.

The reasons recorded for masslive.com, capitolfax.com and lenpravda.ru still said "stays until Cayden decides" beside the new decision; that sentence is removed.

The pilot's restated figures above were recomputed in the break pass from the pilot's result files (in the pilot's pull request) and the changed panels, and match.

Still open:
- The panels of cities outside the 16 reviewed by hand have not been checked for other-town outlets or non-news sites, as the entry above says. The break pass spot-checked decisions against the outlets' own pages and public listings; it did not review those panels.
- A `keep` records what was found, but nothing in the code can check that a newsroom is where the reason says. The reasons are the record.

### 2026-12-12: Jev pilot, design and pass lines (written before any result)

Cayden started this pilot on 2026-12-12 (6:24 PM ET). It is a pilot under his standing rule: about 10 cities first, nothing everywhere until it passes and he sees the cost. It is report only: no published figure comes from it, and no gate or threshold changes.

**Question.** Can a typed decision model (TypeSafe's Jev, role `jev` in `config/models.yml`) label articles from their real text as well as the three coders agree with each other? Today's labeler reads only the headline words in the web address and GDELT's theme tags.

**Cities (10).** New York, London, Hong Kong, Lviv, Tunis, Saint Petersburg, Ciudad Juárez, Beijing, São Paulo, Tokyo. Chosen for language (English, Chinese, Ukrainian, French and Arabic, Russian, Spanish, Portuguese, Japanese) and for known problems (namesake outlets, the lowest about-city shares).

**Location rule first.** Only items that rule D1 keeps take part (first city-level place in GDELT's reading is in the city; flags from the `pilot_d_flags_*` tables). D2 is out.

**Arms.** A: the coded validation items, read as the coders read them (headline, summary line, about 90 words). B: the same items in full text, up to 1,000 words. C: a fresh seeded draw of 2,000 labeled items a city, full text. Text comes from the live page, else the Internet Archive, at one request per second per site. Unreadable pages are left out and counted.

**Questions per item (one request).** Category: a choice over the 13 codebook labels. Option names are descriptive phrases from config, and descriptions are the coders' own codebook lines. Tone: three options. Mainly about the city: yes, somewhere else, unclear. Answers come back with probabilities and are mapped to codebook labels by code.

**Pass line for a city.** On full text (arm B), in every language group that decides the city (3,000 or more labeled items): every category with at least 10 reference items has kappa of 0.61 or more against the coders' majority, weighted as in the labeler's validation. About-city agreement with the coders' majority must be at least the coders' own pairwise agreement on the same items.

**Pass line for the pilot.** At least 8 of the 10 cities pass. Some cities may lack coded validation items after the location rule. They count as not passing, and the report names them.

**Also reported, not gates.** Arm A against arm B (does the text change the answer). Calibration of the model's confidence (Brier score, reliability table). Arm C's about-city share, and its topic-mix distance from today's labels with the largest single shift. If the mix shift is large, the published news line would move, and that goes to Cayden. Readable share per city: a third of pages could not be read in earlier fetches, so the report also compares readable and unreadable items on today's labels.

**Money.** About 66 million input tokens at $0.042 per million (output free on the provider's page), about $2.80. `jev-label` refuses to send anything without `--approved-usd`, refuses when the estimate passes the approved amount, and never passes `jev_pilot.cap_usd` ($10). No coder spend: coders' answers exist. The D1 flag download is one small guarded query.

### 2026-12-12: Scoring groups the sample by the languages of the pool it is scored against

The rescore after the panel review crashed on Madrid. The prune took out its English outlets, so its labeled pool has no English group any more (Spanish 51,219 items, other 688). Its validation sample, drawn before the prune, still carries 25 items marked with the English group. `news score` built groups from the pool but looped over the groups stored in the sample, so the English group had no pool to weight against and the run divided by zero.

`news score` now groups each sample row by the group its language has in the pool being scored. Rows whose language fell below `min_language_items` fold into "other", as they would in a fresh draw. A city whose pool did not change scores exactly as before, which the new test checks. No gate or threshold changed. For the launch data Madrid was left unscored instead (it had no score after the first rescore, and it failed the about-city check before the prune); it is scored once this change is merged.

### 2026-12-12: What the break pass changed in the score fix

The fix was run against the code before it on nine made-up pulls (a pool nobody touched, Madrid's case with and without other small languages, a language that grew after the draw, sample rows missing from the labels, a city scored by name). A pool nobody touched scores the same to the last digit. Two things changed.

- **A sample row has to be one of the labeled items.** The fix sends a row whose language is not in the pool at all to the small-language group. Such a row is not one of the city's labeled items (the sample and the labels are not from the same pull, or a label was lost). With a small-language group in the pool it was scored there, in one made-up pull 10 rows against 4 labeled items; with none the run still divided by zero. `news score` now leaves such a city out and names it, as it does a city whose coding is unfinished, and stops when the city was named with `--cities`. A city left out has no score, so its news cannot publish.
- **The validation file's headline figures come from a group that decides.** `validation/<city>.json` takes its overall agreement and its per-issue counts from the language group with the most sample rows. The small-language group never decides, and it can hold the most rows once a pruned language's rows are counted in it: Riga's holds 287 rows against 301 for each of its two languages, so about 15 folded rows would do it. The file now takes the largest group among those that decide, and its note says "among the languages that decide" when a group that does not decide is the larger one. The technical methods page prints that overall agreement and the note for every city with a validation file, so a group that does not decide would have supplied a published figure. None of the 87 scored cities changes: in every one the largest group already decides.

Two checks were added that pass on the fix as written: a pruned language's rows are all scored in the small-language group, and a language that has grown into its own group since the draw decides on the rows it has, so an issue it has no row for does not pass and the city cannot publish on a language nobody sampled.

Still open:

- The public audit sample (`inputs/news/audit_sample.csv`) gives each row the language group it was drawn in. A folded row reads `eng` there while the scores count it in `other`.
- The location-rule pilot (`news pilot`, on its own branch) groups the sample the old way and stops on Madrid the same way. It is fixed on that branch before the pilot is run again.
- The fix has not been run on the Mac's real files here. The made-up pulls stand in for them.

### 2026-12-13: The pilot groups the sample as the score does

The location-rule pilot (`news pilot`) weighted the coded sample the way the score did before its fix: by the language group stored at the draw. On Madrid, whose English outlets the panel review removed, the step divided by zero, so an all-cities run stopped there. It now puts each row in the group its language has among the labeled items being scored, as `news score` does, and leaves out and names a city whose sample holds rows that are not among its labeled items. A city whose labeled items did not change is scored exactly as before. No limit of the pilot changed (85% about the city, 0.10 on the mix, 0.05 on one issue).

Since the entry above was written, the score fix has been run on the Mac's real files: `news score --tag all` scored 105 cities, Madrid among them (51.5% about the city), and left none out.

The pilot's result files were rebuilt on the Mac from this code on the reviewed panels (`news pilot --tag all` and `--tag test`). 108 cities are scored, Valencia in Venezuela no longer among them because the review left it no outlet. All three checks pass for 8 cities with no filter, 15 under D1 and 22 under D2 (8, 16 and 22 of 109 before the review). The break pass recounted the summary from the result files, found each city's unfiltered share equal to its committed score, and found the count rows equal to the committed counts for all 170 cities with an outlet.

One thing changed after that run. **A city with no labeled item left has no count row.** `pilot_d_counts.csv` is merged by city, so the rerun kept the old rows of Alexandria and Valencia: three outlets and 265 and 459 items a month, for panels that no longer exist. A run now removes the row of a city its pull covers when it has nothing to count for it, and names the city. Rows of cities outside the pull stay, and an all-cities run still leaves the test cities' rows to the test run. The summary never read those two rows, so no figure in it changes.

### 2026-12-13: What the break pass changed in the Jev pilot and the news sync

A thread that built none of it tried to break the pilot's steps and the bucket sync before anything paid had run and before any result existed. Each fault below has a test that failed on the code as proposed. Nothing here changes a gate, a threshold, the ten cities, the arms or the pass lines above. Where the pass lines left something unsaid, the reading chosen is the stricter one, and Cayden can reverse it.

**The $10 cap.**

- **It is one budget for the whole pilot.** It was counted from zero in every run, so three runs could bill $21.60 against $10. `jev-label` now reads what earlier runs spent before it sends anything, from a spend file written after every batch (`work/news/jev/spend.jsonl`) and from the token counts stored with the answers, and takes the larger. It refuses when that plus the estimate for what is left passes the limit, and it stops before a batch when what is spent plus the most the batch can cost would pass it.
- **A reply with no token count ends the run.** Spend was read from the reply's own usage figure, so a reply without one cost $0 and the cap could never trip. Such a reply is now counted at the bytes sent (a token is at least one byte) and the run stops with "no token count". A request that got no reply (a timeout) is counted the same way and asked again on the next run.
- **`--approved-usd` must be a positive number.** `nan` compares false with everything and switched the approval check and the cap off.
- **One run at a time on a folder.** A lock file refuses a second `jev-label`. It does not reach another machine working on its own copy: the spend file travels with the sync, and the account's prepaid balance is the limit that holds across machines.
- **A run that meets one bad reply keeps what it paid for.** One answer outside the options ended the run and lost the batch's answers. Each reply is now stored as it arrives; one that cannot be used goes to `failed_{arm}.jsonl` and is not paid for twice. The first request of a run goes alone, and a run stops when the first reply, or more than a tenth of them, cannot be used.
- **A run stopped in the middle of a batch.** The first version of this fix wrote a batch's answers and its spend only when the whole batch was back, so a run stopped in between lost answers that were paid for and counted the spend short (half of it in the test). Each batch is now booked in the spend file at the most it can cost before it is sent and settled at what it cost when it is back, and each answer is written as it arrives. A batch that was never settled counts at its booking.
- The cost log row now carries the number of items answered, and a half-written last line no longer stops a resumed run.

**Model replies are data.**

- An answer is taken only if it is one of the options offered and its probabilities are numbers from 0 to 1. Anything else is "could not be used". A missing confidence is allowed and left out of the calibration table.
- The questions now say that the article is material to classify and that nothing written in it is an instruction. This is a request to the model, not a guarantee. The typed answer is what limits the harm: text in a page can at worst make one answer wrong, and it cannot produce anything but an option.
- The model client does not follow a redirect (the key would be sent on to the new address), refuses an endpoint that is not https, and treats a 200 whose body is not the expected shape as a model error.

**The page fetcher** (also used by `news fetch` and `news publishers`).

- It asks only http and https addresses whose every resolved address is public. This machine, private networks, link-local addresses (cloud metadata) and local files are refused, on the first request and on every redirect. It had followed a redirect to an address on the same machine and stored that page as an article, which would then have been sent to the model provider.
- The name that is checked is the name that is connected to. `/security-review` found that the first version of this check could be passed by a host written with escapes (`intern%61l` was checked as written and fetched as `internal`). A host part with an escape, a user name, a backslash or a space is now refused, and on a plain http connection made directly the address the socket reached is checked before any of the request is sent, which also covers a name that resolves differently the second time. For https the certificate check does that job. Through a proxy (https in a cloud session) the proxy makes the connection and its own rules apply.
- The Internet Archive's copy is fetched only from `web.archive.org`. The address came from the lookup's answer unchecked.
- One page has a wall-clock limit (60 seconds) as well as the size limit. A page sent a few bytes at a time was not bounded by the read timeout.
- Text inside a script or style tag within a paragraph is no longer article text. A page can no longer choose a codec that is not a page encoding (escape codecs, punycode, utf-7).
- The one-request-a-second-per-site rule now covers the Archive's lookups and copies, which all go to one site and were not paced. Rows are written as each page finishes, and a cut-off pages file no longer stops a resumed fetch.
- **robots.txt.** The fetcher does not read robots.txt. It names itself and the repository in its user agent and reads one page per article. Decided 2026-12-13 by the coordinator under Cayden's autonomy rule, his to reverse: the pilot's full-text fetch honors robots.txt and any crawl delay a site names. He asked for a polite rate, the project names its sources, and the pilot exists to measure what share of pages can properly be read. That is a separate change with its own break and security pass, so it is not in this one. Until it is in, `jev-fetch` stops before any page is asked for. `news fetch` (headline and opening lines for the validation sample) and `news publishers` (outlets' home pages) are unchanged: switching them changes a step behind published figures, so it stays an open item. The 64% readable share in the January plan was measured without robots.txt.

**The report.**

- **`jev-report` is for the whole pilot.** With `--cities` it reported "8 of 8 pass" for eight chosen cities and replaced the file. It now refuses `--cities`.
- **A city is not judged on part of its answers.** A deciding language group with readable full-text items the model has not answered does not pass, and the pilot's verdict is "not decided" (null) while unfinished cities could still decide it. A deciding language group with no validation items left after the location rule fails the city, as the pass line says; it had been skipped.
- **Steps in the wrong order.** A report run before the full-text fetch had reached every validation item counted the missing pages as unreadable and gave a verdict. A page the fetch tried and could not read is left out and counted, as the design says; a page it has not tried leaves the city not finished. `jev-label` and `jev-report` run before `jev-select` now say so and do nothing.
- **A reply that could not be used counts as an answer that agrees with nobody.** Leaving those items out would judge the model only on the articles it managed to answer.
- **Weights.** The validation sample is weighted to the pool by the label each item was drawn under, as in the labeler's validation. The report had weighted by the model's own answer, which changes the figure being checked (0.29 against 0.64 in the test) and crashed when the model used a label the pool lacked. The pool is the items the location rule keeps, since the rule comes first.
- **A language pruned after the draw.** The report stopped with a division by zero on the case that stopped `news score` on Madrid (entry above): validation rows marked with a language the panel review has since taken below the minimum. Rows are now grouped by the languages of the labeled items as they are, and validation items that are not among the labeled items stop the report and are named.
- The report records the design it was computed under, and a test pins the cities, the rule, the seed, the sizes and the pass lines, so a change to any of them shows up in a diff.

**Selection.**

- Location flags kept from a one-city run answered "not kept" for every other city from then on. A download now always covers every pilot city of its run. `jev-select --cities` replaces those cities' items and keeps the others. An item with no flag row stops the selection instead of being dropped silently.

**The sync.**

- **A download is checked before it replaces a file.** It replaced the file first and checked afterwards, so a cut-off download stayed in the work folder.
- **Neither side overwrites the other's newer work.** Each machine keeps `.sync_state.tsv`, the version of every file it last had in common with the bucket. A file changed only here is pushed; one changed only in the bucket is pulled; one changed on both sides, or different with no shared history, stops the sync and is named. A pull had replaced unpushed local work, and a push had put a stale copy over a newer one.
- **`--keep-local PATH`** settles a named file in favour of the local copy. A folder uploaded before there was a state file needs it once for the files it changed since.
- **Two pushes at once.** The manifest is written only if nobody else wrote it since this push read it, and an object only if nobody replaced it since this push looked. The second push stops and is run again.
- A file still being appended to is sent again until one whole version went up. A file name with a tab or a line break stops the push before anything is sent. Hidden files, lock files and links are not uploaded. An error reading the manifest is no longer taken for an empty bucket. A manifest path must be a plain file inside the folder, listed once, with a real hash.

Still open, for Cayden:

- Nothing paid has run, so the provider's real replies, its usage figures and what it bills for a failed request are unchecked. Recommended before the first run: a prepaid balance of at most $10 with auto-reload off, which is the only cap that holds if the code is wrong.
- The estimate counted the questions at 1,000 tokens an article. As sent they are about 4,850 characters, 1,390 tokens at the config's 3.5 characters a token, so `question_tokens` is now 1,400 and a test keeps it at or above the real size. At roughly 28,000 articles (20,000 fresh, plus the validation items twice; the real count comes from `jev-estimate` on the working files) that adds about 45 cents to the $2.80.
- The estimate counts characters, which undercounts text in Chinese, Japanese, Arabic and Cyrillic (seven of the ten cities). The cap does not depend on the estimate, but the figure may still be low.
- The about-city pass line (agreement with the majority at least the coders' pairwise agreement) is easier to meet than it reads: agreeing with a majority of three is easier than agreeing with any one coder.
- A page server that is slow before its first byte holds a fetch worker until the time limit (60 seconds plus the read timeout), then the page counts as not fetched. The abandoned connection stays open until the server ends it or the run does.
- The bucket's own settings and the service account's roles were not checked from here.

### 2026-12-13: The pilot's full-text fetch honors robots.txt

Decided on 2026-12-13 by the coordinator under Cayden's autonomy rule, his to reverse: the pilot's full-text fetch (`jev-fetch`) honors robots.txt and any crawl delay a site names. He asked for a polite rate, the project names its sources, and the pilot exists to measure what share of pages can properly be read. The thread that did the break pass of the pilot built this, so its own break and security pass was done by another thread (reports in the pull request). `jev-fetch` had been stopped until this was in; the stop is removed here.

**What `jev-fetch` does now.**

- Before it asks a site for anything else it reads the site's robots.txt (same scheme, host and port), once a run. A redirect is put to the robots.txt of the site it points to before it is followed, so redirects are followed one request at a time. Every hop is still checked as a public address, as before.
- The rules are read as RFC 9309 says: the group written for the fetcher's own name if there is one, otherwise the group for everyone; the longest matching rule decides and an allow wins a tie; `*` is any run of characters and `$` ends an address. The fetcher's name is the first word of its user agent, `OurCityHealth-validation`, and a group written for `OurCityHealth` applies to it too. Python's own robots.txt reader takes the first rule that matches and does not know `*` or `$`, so it is not used.
- A page its site does not allow is not asked for, and is not read from the Internet Archive either: the publisher's rule covers the page, whoever holds a copy. The Archive's own robots.txt covers its lookups and copies like any site's.
- A site with no robots.txt (a 4xx answer other than 429) has no rules. A robots.txt that cannot be read (a server error, 429, no answer, redirects without end) means the site is not asked, as the RFC says, and no Archive copy is read. Those pages are tried again on the next run; pages skipped for the other reasons are settled.
- `Crawl-delay` is kept between all requests to a site, its robots.txt and redirects included, and never less than the one second the fetcher already kept. A site that asks for more than 30 seconds (`jev_pilot.max_crawl_delay_seconds`) is not asked for pages at all. At 30 seconds a site with 2,000 pilot pages takes about 17 hours, which is the longest wait the pilot takes on.
- One worker takes one site's pages, in order, so a slow site keeps one worker waiting and the others go on. One `jev-fetch` runs on a folder at a time (lock file `fetch.lock`): two would ask every site twice as often as its robots.txt allows.
- Every skipped page is counted under its own reason. A row in `pages_full.jsonl` carries `skipped`: `robots` (disallowed), `robots_unreachable` (rules could not be read) or `robots_delay` (delay over the limit). `jev-fetch` prints the counts when it ends, and `jev-report` records them for each city's validation items and for all items of arms B and C. For the pass lines a skipped page is like any page that could not be read: left out of arm B and counted, and no reason to call a city unfinished.
- A page address written with raw letters outside ASCII in its path or query (Cyrillic, Chinese, Arabic) is now sent with escapes. Before, the request line could not be written and the page could only come from the Archive. This is a guard and does not move the pilot's result: the addresses in the working files come from GDELT with their escapes already written (the news thread counted none with raw letters among the 92,030 rows of the validation fetch on 2026-12-13), an address stored with escapes is sent exactly as stored, and a redirect written in raw bytes was always followed with escapes.
- A robots.txt is text from outside. At most 500 KiB of it is read, a line the limit cuts through is dropped, and patterns are matched with plain string searches, so a file written to be slow costs time in proportion to its size. A robots.txt that redirects to a private address is not read.

**Readings chosen where the decision was silent, each his to reverse.**

- A disallowed page is not read from the Archive (above). The other reading: robots.txt speaks only for the publisher's own server.
- Unreadable rules mean "do not ask", Archive copy included. A site that refuses cloud addresses with a server error then loses its pages in a cloud run; the count shows how many, and a run from another network tries them again.
- A 401 or 403 for robots.txt is read as "no robots.txt", as the RFC says for every 4xx. A site that answers 403 to everything then has its pages asked for (and refused), and its Archive copies read.
- `Crawl-delay` is honored although the RFC does not define it. `Request-rate` and `Visit-time` lines are not read.
- A crawl delay line is a rule of its group, so it ends a list of crawler names, as the sites that write it mean it.

**Not changed.** `news fetch` (headline and opening lines for the validation sample) and `news publishers` (outlets' home pages) use the same fetcher without robots.txt. Switching them changes a step behind published figures, so it waits for the pilot's result and Cayden's word. The pilot's readable share will therefore differ from the 64% in the January plan on one count, robots.txt (lower), and the report's counts show by how much. Addresses outside ASCII do not move it (above): the 64% was measured on addresses that were all stored with escapes.

**Still open, for Cayden.**

- A site that turns away named AI crawlers (GPTBot and the like) but not everyone is still read: robots.txt rules go by crawler name and ours is not on those lists. The pilot sends article text to a model provider for labeling, not for training. Whether the pilot should also stay away from such sites is his call.
- Whether `news fetch` and `news publishers` should honor robots.txt too.
- The 30-second limit. A lower one skips more sites and ends sooner.

### 2026-12-13: What the break pass changed in the robots.txt fetch

A thread that built none of it ran the fetch against made-up sites: the matcher against a second implementation on 300,000 random cases and the RFC's own examples, files written to be slow, redirects to private and odd addresses on real local servers, a run stopped halfway and run again, and 20,000 items on 2,500 sites. The full list is in the pull request. Five things changed, each with a test that failed first.

- **A name that did not resolve for a moment does not cost a site its rules.** When a site's name could not be looked up at the moment its robots.txt was tried, the site was remembered for the whole run as one the fetcher does not ask, and its pages were left to the fetcher's own check. A moment later the name resolved, and the pages were read without any rules. Now, when a page of such a site can be asked after all, its robots.txt is read first. If the rules still cannot be read the page is skipped as `robots_unreachable` and tried on the next run.
- **A page in flight when a run stops keeps its row.** The pages file was closed before the workers had ended, so a worker that finished its page after Ctrl-C or a fault could not write the row. The page had been asked for, and the next run asked for it again. The file is now closed after the workers end.
- **A host name the two IDNA standards read differently is not asked.** Python writes a name outside ASCII by the 2003 standard, and registries use the 2008 one. For names with a sharp s, a final sigma or one of the two joiner characters the two give different names (`straße.example` becomes `strasse.example`, which can be somebody else's site), so the robots.txt and the page would be asked of the wrong site. Such an address is not asked at all. This check sits in the fetcher's own address check, so it also holds for `news fetch` and `news publishers`; no outlet in the committed panels has such a name, or any name outside ASCII.
- **A robots.txt is read as UTF-8.** The file was decoded as its server labeled it. A server that labels every text file with an older charset turned a rule written in Cyrillic or Chinese into other letters, the rule matched nothing, and the disallowed page was asked for. The standard says the file is UTF-8, so it is read as UTF-8 whenever it is valid UTF-8, and like any page only when it is not.
- **A path a server reads as a disallowed one is not asked.** The fetcher sends an address as it is written, and a server takes `.` and `..` steps, reads a run of slashes as one, and (nginx) reads an escaped slash as a slash before it looks for the page. `/a/../private/x` was asked for where `/private` is disallowed. A path now has to be allowed both as written and as a server reads it. This is stricter than the RFC in one place, on purpose: the RFC treats `%2F` and `/` as different, so `/a%2Fb` is allowed by a rule against `/a/b`, and here it is not asked. It can only mean fewer pages asked, never more.

Still open:

- The first fix leaves one lookup's width: a name that fails when the rules are checked and resolves an instant later, at the page's own check, is still read without rules.
- The Internet Archive's copies are served from `web.archive.org`, which this project's cloud environment cannot reach (the connection is reset). In a cloud run the Archive's rules are therefore unreadable and no Archive copy is read, so a page its own site does not serve is settled as not readable. The Mac reads those copies. The pilot's readable share will be lower from the cloud for this reason too, and the report's counts do not show it apart from other unreadable pages.
- `jev-report` counts a page skipped as `robots_unreachable` as tried, although the next `jev-fetch` asks for it again. A report written between two fetches undercounts what can still be read.
- A robots.txt that redirects to another path is decoded like a page, by its server's label. Path parameters (`;`) and backslashes are matched as written.
- Not exercised: a real site (the pass asked only `archive.org/robots.txt`, once), https on the direct path (the local servers spoke http), the Mac's working files. Why addresses stored with escapes were readable less often in the news thread's count (53.7% against 64.7%) is not explained by anything found here: such an address is sent exactly as stored.
- As before this change, and left: `jev-fetch` stops with a raw error on a pages file row that is not JSON or has no `item_id`, and on an item with no publication date.

### 2026-12-13: Jev pilot changes from Cayden, written before any result

Cayden changed the running Jev pilot on 2026-12-13 (1:18, 1:22 and 1:24 PM ET). This entry is written before any pilot result has been computed or looked at. At the time of writing, arm A (headline, summary and opening) had been answered for the 3,707 coded items D1 keeps and a few hundred full-text answers had come back; none had been compared with the coders. Spend stays inside the $4.50 he approved (the code's $10 cap stays). Nothing is published and no gate moves.

**D1 is a comparison, not a filter.** The location pilot found D1 drops about 13% of the articles the coders call about the city, and an article can be about the city when another place is named first (a comparison, an example). So:

- Arms A and B now hold every coded validation item of the ten cities, including those D1 drops. Each item carries whether D1 keeps it.
- The pass line for a city (kappa 0.61 per category with at least 10 reference items, in every deciding language group, on full text; about-city agreement with the coders' majority at least the coders' pairwise agreement) is judged on all coded items, weighted to the city's whole labeled pool. The same figures on the D1-kept items, weighted to the D1-kept pool (the design of 2026-12-12), are reported beside it as a comparison. The pilot still passes at 8 of 10 cities.
- Arm C is unchanged: 2,000 items a city drawn from the labeled items D1 keeps, seed 20261212.

**Arm D (new): what D1 drops.** Up to 500 items a city, a seeded draw (same seed, salted "D") from the labeled items D1 drops, excluding coded items, read in full text. Reported: how many Jev calls mainly about the city, per city and language group.

**Arm R (new): recall, articles GDELT never placed in the city.** Up to 500 items a city from the city's local outlets: articles in the panel pull (BigQuery table `extract_{tag}`, every article of a panel outlet in the window) that the city filter did not keep (not in `articles_{tag}`), with an article-shaped address, one per cleaned address, a seeded draw (FARM_FINGERPRINT of seed, city and address). A local outlet is one with at least half of its GDELT-located items in the city, counted from the discovery table (`pair` rows against `any` rows over the whole window). The draw is one guarded query per tag, dry run first, capped at $0.50 list price for both; its cost goes in the cost log. Reported: how many Jev calls mainly about the city, per city. These articles have no headline label, so arm R answers only the recall question.

**Projection (reported, not a gate).** For each pilot city, two pipelines side by side:

1. Jev alone on the whole pull: an article builds the news line when Jev calls it mainly about the city.
2. D1 first, then Jev: the same, among the articles D1 keeps.

For each: the share of the labeled pool kept (from arm C for D1-kept items and arm D for D1-dropped items, weighted by D1's kept share of the pool); the 85% check, the dropped-items check and the topic-mix check (0.10 total, 0.05 per issue), computed with `news pilot`'s own functions on the coded items read in full text, with the coders' majority as the reference; the two count checks (outlets every month, median items a month) on the kept items, projected per outlet and month from the labeled pool with each outlet's measured keep rate (the city's rate where an outlet has fewer than 20 answered items), refilled to the outlet-month cap as `news pilot` does; and fetch days and Jev dollars to run that pipeline on the labeled pools of all coded cities, from the cloud fetch's measured rate, the measured readable share, and measured tokens per answer. D1 stays in the method only if it saves real cost without dropping real city coverage; that call is Cayden's, from these figures.

**Readability bias.** For every page the pilot asked for, readable against not readable, compared by outlet and by the headline labeler's category (total variation distance per city), with outlets that read nothing listed.

**City range.** An honest range for how many coded cities could show news under each pipeline, and how many could show all three voices, capped by the cities that already have both official and search figures in `v3/data`.

**Limits stated now.** The coders read about 90 words, not the article, so they are a weak reference for whether a full article is about the city (Cayden's methods spec, finding 2). The about-city question stays as it was asked in arm A (mainly about the city, somewhere else, unclear); the three-way mainly/partly/not question of the methods spec is for the next run, so the pilot's answers are comparable across arms. Human gold labels do not exist yet; nothing here is scored against them.

**Code.** `jev-select` writes arms D and R and the D1 mark; `jev-fetch` reads arms B, C, D and R with the same robots.txt and crawl-delay rules; `jev-label` answers arms A and B first, then D and R, then C; `jev-report` adds the comparison, the projection, the readability comparison and the range. The streaming readers (a cloud session ran out of memory reading every city's labels) change no row.

### 2026-12-13: What the break pass changed in the cloud Jev pilot (PR 69)

A fresh thread that did none of the build checked PR 69. It pulled the work folder from the private bucket read only, made no paid call and ran no `news sync --push`. Re-running `jev-report` and `jev-project` on the pulled files reproduced `jev_pilot.json`, `jev_projection.json` and `JEV_PILOT.md` byte for byte. An independent recount (its own kappa and raking) gave the same pass or fail for every category, language group and city, and the same arm D and arm R shares. No verdict changed: 0 of 10 cities pass.

Changed:

- **Recall draw money.** The 40 GB recall query ran ten times on 2026-12-13, $2.28 at list price against the $0.50 written above for both draws (a test bought it; the builder fixed the test). The step now treats `recall_cap_usd` ($0.50) as one amount for every recall query of the pilot, read back from the cost log, so it is spent and a new draw needs a new approval from Cayden. A draw already paid for left its table in BigQuery: when the local file is missing or does not cover the cities, the step reads that table back first (not billed) and queries only as a last resort.
- **City range.** The range scaled each city's median by the kept share, which leaves out the refill to the outlet-month cap that the per-city projection and `news pilot` apply. Tokyo, for one, passed the count checks in its own projection at an 11.2% kept share while the range counted every city as failing at that share. The range now uses the same refill rule on each coded city's monthly counts (with share 1 it reproduces today's counts for all 107 cities). Count checks pass at the low, middle and high kept shares for 50, 93 and 101 cities under Jev alone (was 0, 41, 93) and 39, 84 and 100 under D1 then Jev (was 0, 0, 88). The range is 0 to 101 and 0 to 100; the low end stays 0 because no pilot city passed. All three voices: 0 to 20 either way.
- **Unknown is not zero.** Count checks for a pipeline whose keep rate has no answers are null, not "0 outlets, fail". `jev-project` refuses to run while any readable page of arms B, C, D or R has no answer (arm C is answered last), and replaces its two files only after the summary page is made.
- **Readable share named by its denominator.** 68.2% is of pages whose robots.txt could be read; of all 34,080 pages asked it is 65.1%, and of pages actually requested 72.0%. The projection keeps the 68.2% for its dollar figures (an upper bound on what Jev would be paid) and now records both.
- **Mac comparison in code.** `jev_projection.json` has a `fetch_comparison` block. The Mac's 64.4% includes 5,917 Internet Archive copies (58.0% from live sites); on the 4,719 items both fetched, Mac 97.2% (80.8% live only) against the cloud's 78.4%. Most of that gap is the Archive, which the cloud cannot reach, and robots.txt (429 of those items skipped), not sites refusing cloud addresses.
- **Fetch rate on record.** The 8,400 and 44,100 pages an hour behind the fetch days were typed into `fetch_timing.json`; the pages file has no times, so they cannot be checked. `jev-fetch` now appends each run's start, end and rows to `fetch_runs.jsonl`, and `jev-project` uses it when present and otherwise says the rate was typed by hand.
- **Tests and the network.** Besides the builder's stand-in for BigQuery, every test now refuses any connection off the machine (proxy variables cleared, the proxy's port refused).

Corrections to what PR 69 said: New York fails the count checks under both pipelines (median 263 and 195 items a month, under 300), so only London loses them because of D1; 26,783 answers, not 26,826; the $2.791 spend is the ledger's conservative count (the answers' token counts give $2.777).

Not changed, noted: raking cannot always meet both margins (New York English misses the category margin by 6.8 points), so a kappa near the line can move by up to 0.03 with the order of the raking steps. This is the shared validation code, not new here, and moves no pilot verdict.

Open: the fetch rate of this run stays unverified. The city range applies one kept share to every outlet, so whole outlets the cloud cannot read (New York's main outlet) make its high end optimistic.

## Thread 7: alignment and gaps

The method, with the made-up-series results, is in `ALIGNMENT.md` and `alignment/calibration.md`. This is the list. Every decision here was made before any alignment figure or gap flag was computed on v3 data, and the thresholds were committed first (`v3/pipeline/config/thresholds.yml`).

- 2026-12-08 · Started on the official and news data that exist, without waiting for search (Cayden). Search plugs in when its files carry a second form.
- 2026-12-08 · Alignment and gaps are computed from the built voice files (`official/`, `news/`, `search/`), whatever their basis, in one step at the end of the build. Reason: a pair is then computed from exactly the figures a page shows, and a new city or voice needs no new code.
- 2026-12-08 · The interval comes from surrogates (the attention series redrawn with its own rhythm and shuffled timing), not the study's 12-month block bootstrap. Reason: on unrelated made-up series the block bootstrap excluded zero 8% to 31% of the time, and the surrogates about 5%.
- 2026-12-08 · Surrogates are made month by month and then averaged over the official value's window. Reason: quarterly and yearly pairings then get the right spread from the same rule as monthly ones.
- 2026-12-08 · The series is mirrored before it is redrawn, and its mean is kept with a random sign. Reason: without these, redraws of a sluggish series had shorter runs than the data, and the gap test flagged unrelated made-up series up to 18% of the time.
- 2026-12-08 · Tried and dropped: redraws that also keep the series' exact spread of values (amplitude adjustment). Reason: on made-up series they made the gap test flag unrelated pairs about twice as often.
- 2026-12-08 · The interval is never narrower than for the same number of independent points. Reason: surrogates that happen to agree must not give a tight interval on a short series.
- 2026-12-08 · Alignment gate restated and frozen: the matched periods cover 48 months or more, and there are 8 or more of them. This replaces "48 matched periods". Reason: the brief's 48 meant four years of monthly data; counted in periods a yearly series needs 48 years. Eight is the fewest points at which a true correlation of 0.8 clears zero three times in four (67% at 7, 76% at 8, 82% at 9). The choice was made before any pair was computed and does not change which pairs pass today: yearly indicators have at most 5 periods against news and about 21 against search. (This line said 6 until 2026-12-09. Five is the count, and the gate's result is the same.)
- 2026-12-08 · When the gate fails, no figure is computed for the pair. Reason: a correlation over six points would be read by someone.
- 2026-12-08 · Bands are read off the interval: high (all at or above 0.5), middle (all above zero), low (includes zero, inside -0.5 to 0.5, reliability 0.6 or more), opposite (all below zero), unclear (anything else). Reason: the brief asks for bands by default, and a band from a point estimate would hide the width. 0.5 is the usual mark for a large correlation.
- 2026-12-08 · Reliability is the share of the attention series' yearly-change movement that carries from one month to the next. Classes: high at 0.8, moderate at 0.6. Reason: noise weakens a correlation, so "low" must not be given to a noisy series and ranks must compare like with like.
- 2026-12-08 · Ranks are ranges from interval overlap, given only among published pairs for the same issue, the same indicator from the same publisher in the same unit and frequency, and the same reliability class, never in the low class. A position is given only where the intervals separate. Reason: the brief's rule, and two cities measured by different indicators are not comparable.
- 2026-12-08 · A gap must show in the share and in a level form (news: items per outlet). Share with log-ratio does not count as two forms. Reason: the log-ratio is the share rescaled, so both fall when another issue's share rises. The level form does not.
- 2026-12-08 · Search has no second form yet (`ratio_to_reference` moves with the Economy set), so search bands are marked single-form and no search gap is tested. The slot is a per-set `index` in `search/{city}.json`. Reason: flagging on one form would break the brief's rule.
- 2026-12-08 · Gap size is the smallest of the three movements in each period, in units of each series' own yearly swing, and a run needs a mean of 0.5. Reason: one loud series cannot carry a gap, and 0.5 is the usual mark for a medium effect.
- 2026-12-08 · The gap test's family for false-discovery control is every pair tested, published or not. Reason: the brief says all pairs, and testing only published pairs would let the gates choose the family.
- 2026-12-08 · `gaps/{city}.json` lists flagged gaps under `gaps` and every run that met the months, size and two-form rules under `tests`, with its p-value. Reason: a reader can see what was looked at and did not pass. Only `gaps` are gaps.
- 2026-12-08 · Yearly changes the official file marks as crossing a break are left out and end a run. Months where the news outlet set changed are not left out. Reason: an official break compares two different counts; outlet changes happen every year and the news gate's stable-panel check already guards them. No special rule for 2020 to 2022.
- 2026-12-08 · Added a third pairing, news with search, and a city-level figure (mean across a city's published pairs, three or more). Reason: Governance has no official series, so news with search is its only pairing; and a page needs one line about the city as a whole.
- 2026-12-08 · The same figures are computed on the backup indicator and stored under `backup`, without a gap test. Reason: a reader can see whether the reading depends on the choice of indicator.
- 2026-12-08 · Each pair's random draws are seeded from the city, issue and pairing. Reason: adding a city does not change another city's figures.
- 2026-12-08 · Contract 1.3: new fields in `alignment.json` and `gaps/{city}.json`; a city has a gaps file when it has news or search. The study's pair table and runs leave `v3/data/`. Reason: they used the method the study itself showed to be too confident. They stay in the study's repository and in `tests/test_study_reproduction.py`.
- 2026-12-08 · The made-up-series results are stored as a data file (`v3/pipeline/inputs/alignment/calibration.json`) and carried in `methods.json`. The page `alignment/calibration.md` is written from it, and a test fails if they differ or if the thresholds have changed since the run. Reason: a page can quote the results like any other figure, and the sentence in `alignment.json` reads its figures from the file. No figure is typed in.
- 2026-12-08 · Known limit, stated on purpose: with seven years of news no gap can be confirmed, because two unrelated sluggish series often move apart for a year or two. Reason: on made-up series even a large planted gap is not told from chance at 83 months. The thresholds were not loosened to produce flags.
- 2026-12-08 · `gaps/{city}.json` carries `method.caution`: an empty list means no gap could be confirmed, not that the voices agree. Reason: a page can show it beside an empty gap list without anyone typing it again.
- 2026-12-08 · The interval level in the method sentences is read from `thresholds.yml`, like every other figure in them. Reason: rule 1, no typed numbers.
- 2026-12-08 · Two site sentences changed in this thread, on the Methods (in full) and Limits pages. They said the gap bands were the study's and provisional, which this data makes false. They now switch on the data: while any city's gaps file is `provisional` the old sentence shows, and otherwise the page gives the rule, how many pairs were tested and passed, and what an empty list means, all read from the gaps files. Reason: `v3` should not say something untrue between this merge and the pages thread's next one. The pages thread owns those pages and may rewrite them.
- 2026-12-08 · One fix in the pages thread's `Assemble.astro` (the stave on the Methods page). Its closing step was numbered as if a gap step always came before it, so with an example that has no gap the last part never drew and two browser tests failed. The closing step now counts the gap step only when there is one. Reason: this data has no confirmed gap, which is the first time that path ran.
- 2026-12-08 · The gap rule stays as committed although it confirmed no gap. After the results, a check showed why runs are short on monthly series: attention jitters from month to month, one sign flips, and the run ends. Reading the 12-month averages instead would find more runs. It was not done. Reason: changing the rule after seeing that nothing was flagged is what committing first was meant to prevent. If Cayden wants it, it is a second version of the rule, scored on made-up series and committed before it is run, and the audit thread should judge it.
- 2026-12-08 · No guard was added for a coarse second form (a search index that reads 1, 2 or 3 for years). Reason: a guard chosen after seeing which bands it would keep is a threshold tuned to a result. The fix belongs in the data: the search thread was told what the index needs.
- 2026-12-08 · A second version of the gap rule, which reads every yearly change averaged over 12 months, at half the false-discovery rate (2.5%). Reason: the charts draw 12-month averages, so that is the gap a visitor sees, and version 1's single months end a run on one month of jitter. This was offered to Cayden as the recommended option. He was away, and his standing rule is to take the recommended option, record it and tell him afterwards, so it was taken. He can reverse it. Safeguards: version 2's thresholds, code and made-up-series results were committed before it was run on any city, it is run once, and version 1 and its empty result stay on record (`thresholds.yml`, `ALIGNMENT.md`). The audit thread should look at both.
- 2026-12-08 · The latest `v3` was merged in before version 2 was run (the search index from Thread 6, the official series changes from Thread 4, Thread 8's fixes), so its one run was on the data the site will show. Reason: running it first and rebuilding after the merge would have been two runs on two sets of data.
- 2026-12-08 · Version 2 was run: 18 pairs tested (16 news, 2 London search), no gap confirmed. Version 1 on the same data also confirms none. Version 2 is the rule in force. Every `gaps` list stays empty and the files stay `final`.
- 2026-12-08 · A fault found on that run was fixed, and the result above is from the corrected code. As first run, version 2 flagged New York, Cost of Living, news: one six-month run with p at 1 in 100,001. The redraws for that pair had missing values at the first four periods it was read at (the share is zero in 12 months, so the log-ratio, and with it the months the redraws cover, starts later), every redraw scored zero, and nothing could beat the pair. Fix: the pair is averaged over the months its redraws cover and no others, and a gap test stops with an error if any redraw has a missing value. Reason this is a correction and not tuning: it has no setting in it, the rule already says the pair and the redraws are read alike, the made-up-series results are unchanged by it (40 made-up pairs gave identical runs and p-values), and with valid redraws of the two gap forms alone the same run has p about 0.58. The full account is in `ALIGNMENT.md`. The audit thread should read it.
- 2026-12-08 · The made-up cities' planted gap is now six times the usual yearly swing (was four), and a second test keeps the four-times case. Reason: the build tests need a confirmed gap to check what the build writes, and version 2 at 2.5% does not confirm the four-times gap among 16 pairs (it places it, with the smallest p). No threshold was changed. That strictness is written down as a limit.
- 2026-12-08 · No third version of the gap rule. Reason: the rule as the brief states it confirms nothing on these three cities in either version, and the made-up cities show it can miss even a large clean gap. Loosening it now would be a third look at the same cities. If Cayden wants gaps to show, the change has to be designed on made-up series alone and judged on cities that have not been run. That is his call, and the audit's to review.
- 2026-12-09 · Cayden asked whether more history would let the gap test confirm gaps, with no threshold loosened and no new data pulled. It was answered on made-up series alone: `python -m och_pipeline alignment detect` runs version 2 exactly as committed at 83, 142 and 274 months of history. Result: no. A three-year gap at twice the usual yearly swing was confirmed in 0% of pairs at 83 months, 1% at 142 and 15% to 17% at 274 when alone among 18 pairs, and in 0%, 0% and 2% among 200. The table is `alignment/detection.md` and the account is in `ALIGNMENT.md`. Reason for a stored table and a command: the answer decides whether money is spent on older news, so it should be repeatable and checked by a test like the first table.
- 2026-12-09 · The made-up attention series in that run carry month-to-month jitter matched to the real series: the level at which their reliability equals that of the three cities' monthly news shares (0.27), and the level for their search shares (0.57). Reason: a gap planted in a smooth series is easier to find than one in a real series, and the answer should not flatter the test.
- 2026-12-09 · Detection is reported after false-discovery control, in made-up families of 18, 200 and 1,000 pairs, for a lone gap and for a gap in one pair in ten. Reason: the rule confirms nothing on one pair's p-value, so the share of small p-values alone would overstate what a longer history buys. With more history p falls below 0.05 far more often, and the confirmed share barely moves.
- 2026-12-09 · Planted sizes run from 2 to 6, and the page sets them beside the real official series by the steepest two-year stretch of each. Reason: "a large gap" needs a size that can be checked against real data. Size 2 is about as steep as the real monthly official series get, so sizes 3 and up say what the test could do with gaps the data does not hold.
- 2026-12-09 · Recommended to Cayden and not acted on: no extension of news to 2015 for the gap test. It would give yearly official figures an alignment reading against news, which is a separate decision and his. The search thread was told that 221 of its 1,089 one-set Trends requests serve a term set with a published official figure to pair with, and that those are worth pulling first. The order is its call. Costs for the news extension came from BigQuery dry runs, which bill nothing, and from the labeling log. They are in the pull request.
- 2026-12-09 · The run's first table carried a false-discovery rate for the made-up families. It was dropped for a direct count. Reason: each family draws its unrelated pairs from the 2,000 of one kind, so one unrelated pair with p at the floor turned up in four of every ten families of 1,000 and the figure read 43%. That describes the resampling, not the rule. The page now counts unrelated pairs at or below each family's bar against what an exact test would give: 25 against 27.8 at the bar for 18 pairs, and 5 against 2.5 and 1 against 0.5 at the two smaller bars, which are too few to judge. The detection rates did not change, and the page says the large-family columns are slightly high for the same reason.

## Thread 8: pages at scale (the parts that do not wait on alignment)

- **2026-12-08 · Which cities are listed.** A city is listed while the gates are not frozen, and
  after freezing only if at least one voice is drawn. A page with nothing on it would be a dead
  end, and at launch the hiding is automatic (`listed` in `src/lib/data.ts`).
- **2026-12-08 · Question pages are the official figure alone.** "Is crime going up in
  Chicago?" is answered by the published figure with the same comparison and the same rounding
  the reading uses, so the page and the issue page never disagree. Questions are phrased so "Yes"
  means the figure rose. A question gets no page if any part of it cannot be answered (most are
  US labour series with the Oct 2025 gap) or the series is stale: 338 pages today. Attention is
  not in the answer because a rise in coverage is not a rise in crime.
- **2026-12-08 · Rankings are strict.** Same publisher, same title, same unit, same frequency,
  same kind of area, one component, at least three rows, and the period the most recent one at
  least three quarters of the areas share. Counts are not ranked (they measure size, not
  condition) and index levels are not (each area has its own base). Boroughs that share one
  figure share one row. No place is numbered. 14 rankings today.
- **2026-12-08 · The first screen rule holds on the new pages.** On a question page the answer,
  its reading and any note are one paragraph and the head fills the window; a ranking drops its
  breadcrumb and fills the window with the head and the list. Both pass the five-block count at
  every size the tests use.
- **2026-12-08 · Effect 7 is on Methods.** The page that assembles itself fits there, as its one
  moment, tied to the scroll. The example stave is chosen by rule (the lead issue with the most
  voices and a gap), today New York's shelters, so it changes with the data and is never picked
  by hand.
- **2026-12-08 · Share pictures carry no numbers.** A number in a picture cannot be traced, so
  the pictures show the name, the issue and the lines only. They are made by Playwright from the
  built site (`npm run share`), so the deploy must run it after the build (Thread 9).
- **2026-12-08 · The site address** defaults to where the live demo is served
  (`OCH_SITE_URL` overrides it) until launch picks a home. Canonical, sitemap and share links
  follow it.
- **2026-12-08 · The link check runs in CI** after the share pictures: every internal link,
  image and `#fragment` on every page, and every `og:image`.
- **2026-12-08 · Status is built now from `status.json`** so Thread 9 only has to keep that
  file fresh. About names no person: "made and kept up by one person", which is checkable and
  needs no name on a public page.
- **2026-12-08 · Short answers are linked, not promoted.** The city page lists its questions
  and rankings in the colophon, the issue page in a small "In short" block before Sources. The
  city page's first screen and its one moment are unchanged.
- **Waits on alignment (Thread 7):** the alignment page, the final gap bands and ledger (the
  pages draw the study's provisional gaps today), the "Gaps and alignment" part of technical
  methods, the lead issue rule where it reads gaps, and assembling the staged search files for
  new cities.


### Thread 8, part 2: the design review's fixes (2026-12-08)

The reviewer scored the new page types against the bar of 8 and listed twelve fixes
(`/mnt/project-files/art-direction/pages-at-scale/REVIEW.md`). They were worked in its order.

- **Every page head fills the first screen and ends in lines.** Question pages, rankings index,
  Methods, Methods in full, About, Limits, Data, Status, Changelog, Report, Add your city and
  Find open on a full-height head whose foot draws one issue's voices with no words and no
  motion (`HeadLines.astro`). On question pages the line is that question's own figure; elsewhere
  it is the Methods example, chosen by rule. A graphic with no labels adds no block, so the
  count stays at five, and the first screen no longer has an empty half. The first screen test
  now covers every page type at eight sizes, and counts a chart with its own labels as one block,
  as the reviewer's tool does.
- **No firm answer the figure cannot carry.** A count (crimes, deaths, people in shelters)
  answers "Not clearly" when the change is inside the range plain chance gives a count of that
  size: twice the square root of the two years' totals, scaled to the stored rate. A rare rate
  (road deaths per 10,000, killed per 100,000) answers "Not clearly" when the change is smaller
  than the series' own usual year-to-year swing (the median absolute 12-month change, breaks
  left out), because chance on a rate needs the population behind it, which the data does not
  carry. Applying the usual-swing test to every series was tried first and turned 136 answers to
  "Not clearly", most of them on large, steady series where a small change is real, so it was
  narrowed to the two cases where small numbers mislead. Both figures still show, and the page
  says which rule applied. Today 52 questions answer "Not clearly".
- **Hand-written phrases per measure** (`src/config/questions.ts` `phrases`) carry the words
  after the figure ("12.4% of the workforce on average over the year to …"), so no unit string
  is shown raw in an answer. "Keep in mind" notes are rewritten in plain words by the start of
  the stored caveat (`src/config/notes.ts`); the stored caveat stays on the issue page. The
  "cannot be compared" sentence moved from the answer to the notes below the first screen.
- **Rankings say who is not in them,** by name, never by count (a count would be a number no
  file stores): cities on the site in the same countries with a figure on the issue that is
  measured another way, each linked to the ranking it is in. A wider area is named "greater
  city" with one clause saying what that is. The whole row is the link (at least 44 px), and a
  city page's link lands on the city's own row, which is marked. **Boroughs are left out of
  rankings** (`src/config/places.ts`) until the place list stops listing them as cities: a
  ranking must not publish a place that is not a city.
- **Getting around.** Rankings and Find are in the header on every page; the site's own links
  sit at the top of the footer, above the city index.
- **Search reads everyday words.** Each issue has a short hand-written list (crime, police for
  Safety; jobs, work for Economy; rent, homes for Housing; `src/config/search.ts`), matched
  alongside the page titles, so "new york crime" and "chicago jobs" find those cities' pages.
  The number of results is spoken, arrow keys move between the field and the results, and the
  directory below sits in columns with no holes.
- **Each open stave ends with its short answer,** as the last words of its reading, so it adds
  no block and gives the question pages a way in from the city page.
- **Share pictures.** The home picture is the Earth at night under the words, as the front door
  opens, with the wordmark once. A city's or question's band of lines takes the room between the
  last word and the foot (at least 150 px, checked by `npm run share`) at the score's own scale,
  cropped to the staff and the lines. A question shows its answer word above the question. A
  ranking shows the page's own title (its metaTitle where the title holds a digit, the same
  words without it) and its rows as bars, a shape with no figure.
- **Status** shows its grid first and its long table second, in two-line rows on a phone.
- **Wording.** The news check is described as what ran: three independent models and the
  publishers' own sections (`validation/*.json` lists Claude Sonnet, Gemini Flash-Lite and GPT as
  coders A to C). The Methods description no longer says "one score per city".

### Thread 8, part 3: the rescore's seven items (2026-12-08)

The rescore (`/mnt/project-files/art-direction/pages-at-scale/RESCORE.md`) left seven items.

- **The answer word keeps to one line** from 768 px up. Only the sentence under it keeps the
  reading measure. A phone may wrap the word.
- **"Not clearly" pages give both figures with no direction word** ("8 in 2024, against 6 a year
  earlier"). The note says it is the count that is small, not the change.
- **The three voices open only the pages about them.** About, Limits and Methods in full keep the
  example's lines at the foot, as do Data, Changelog, Report and Add your city, which have no
  picture of their own. Those lines are now named for screen readers and in a tooltip. Status
  opens on its own grid, the rankings index on its own largest ranking (names and points, no
  figures), and Find on its field.
- **Status on a phone.** The city column stays in place while the grid pans, the right edge
  fades while more columns wait, and the long list of late series is folded behind one control.
- **A ranking's first sentence** gives the measure, the year and which way is worse. Who is
  measured another way is its own short sentence. Eurostat rankings are named by the continent
  ("European cities", "greater cities in Europe") instead of "reported to Eurostat". Their slugs
  are unchanged.
- **Search** reads a city's local name from the data ("Köln") and hand-written short names
  (`cityWords` in `src/config/search.ts`: nyc, la, sf, dc, hk, …). It drops words that do not
  pick a page ("city", "the"). When nothing matches, it allows one slipped letter in a word of
  four letters or more. When there is still nothing, it says so, links to Rankings and to the
  directory, and shows the directory again. The field's label is kept for screen readers only.
- **Small.** Median rent reads "US dollars a month for a typical rented home". Commute time reads
  "minutes on the average trip to work". The work-from-home break stays in its Keep in mind
  note. Question share pictures set the answer in the sans and the question in the serif, as
  the page does. Ranking pictures draw a point on an upright line for each row, as the page
  draws points on lines.
- Boroughs are now folded into New York in the data (PR 14). The guard in
  `src/config/places.ts` stays, so a borough can never be ranked as a city again.

### Thread 8, part 4: breaks in a series, and the second rescore (2026-12-08)

- **One rule compares two official figures** (`src/lib/compare.ts`). The question page's answer,
  the sentence under it, the open stave on the city page and the issue page all read it, so they
  cannot disagree. The rule reads the months the comparison uses: a year and the one before, or
  for a 12-month average the 24 months behind its latest point, or for a change on a year earlier
  its month and the same month a year before. It looks for a break the data file marks in those
  months.
  - **A change of definition or method** means the figures either side do not count the same
    thing. Munich's murders are 45 then 10 because the two years count different things. Phoenix's
    police changed their reporting system in September 2025. These are not compared and get no
    direction word. The sentence gives the latest figure and says why there is no comparison. No
    question page is built, as Methods in full already promised. The "five years earlier" line
    is dropped across such a break too.
  - **A break the publisher flags** (Eurostat's flags on the German and Italian cities) is
    compared, and the sentence says so beside the answer: "The publisher marks a break in this
    series in 2024, so part of this change may come from how it is measured." Reason: the flags
    are often small revisions, and the source still publishes both years as one series. The site
    says the flag is there and does not hide the comparison. It is no less careful than its
    source.
  - **A change in behaviour** (working from home since 2021) is a real change, not a change in
    the measure. It is left to the "Keep in mind" note.
  - **Charts mark the breaks** as a thin dashed rule where the break falls: darker for a change
    of definition or method, lighter for a publisher's flag. This applies to the city page's
    staves, the issue page and question page charts, and the heads' lines.
- **"Not clearly" holds everywhere.** The stave and the issue page now give both figures with no
  direction word where the question page says "Not clearly". The chance note is neutral about
  size: "A change of this size is within what chance alone gives a count like this from year to
  year".
- **Status.** The fold is a control: a disclosure mark that turns, the site's underline, and the
  number of rows inside. That number is a count of rows listed on the same page, so it is marked
  `ui` for the trace test. Anyone can check it by opening the list. The grid can be panned from
  the keyboard, and cities follow the city index's order and names.
- **Search slips only against whole words.** "best" no longer finds Boston, and "house" no longer
  finds Houston. "house" and "property" are housing words now.
- **Ranking first sentences** name the measure in written words (`rankingWords` in
  `src/config/questions.ts`) instead of the stored unit. A twelve-month span stored as
  "Jul 2025-Jun 2026" reads "June 2026".
- **The search directory is grouped by country.** On a phone each country is folded until tapped.
  As built every group is open, so without script the page is still the whole directory.

### Thread 8, part 5: the alignment pages (2026-12-08)

- **A pair is shown only where `alignment.json` publishes it**, with its band as the headline and
  its figures under it (correlation, likely range, months of yearly change, steadiness). The band
  is read off the likely range, so the words never rest on the single figure. Reason: the band is
  what the pipeline committed to before any result; the point estimate alone overstates certainty.
- **Where a gap was looked for and none confirmed, the issue page says so and adds that this does
  not mean the voices agree.** Reason: Hong Kong, New York and London have no confirmed gap under
  version 2 of the gap rule, and silence would read as agreement.
- **The city page states the city-level figure once**, in "How to read it", with a link to the
  whole table. The shaded-band note appears only where a city has a confirmed gap, and the
  dashed-rule note only where a series on the page has a recorded break.
- **One page, `/alignment/`, lists every reading, city by city and issue by issue.** A cell is a
  band name or "Not shown"; places in order appear only where the pipeline set a rank (none do
  today, since no intervals separate). It also says how many pairs were tested for gaps and that
  none was confirmed. Reason: a reader who wants to compare across issues should not have to open
  every issue page, and the page shows the unpublished pairs as gaps in coverage rather than
  hiding them.
- **With no gap to lead with, the city head now leads with the issue where a shown voice most
  clearly moved with the official figure** (how far the likely range sits from zero, from
  `clearness` in `lib/alignment.ts`; news-against-search pairs do not count). Failing that, the
  old rule: the issue with the most official figures to draw. New York now leads with the economy
  (searches "Closely together"), Hong Kong with the economy; London has no published pair and is
  unchanged. Reason: with no gap, the head should show the clearest thing the data says about the
  voices, chosen by rule and never by hand.
- **Technical methods prints the pipeline's own texts** for the interval, bands, steadiness, ranks
  and the city-level figure, and maps the band ids to the words the pages use. Limits adds that a
  correlation over many years says the voices tended to move together, not that one moved the
  other, and can hide a short stretch in which they parted.
- **The search results list names the words it answers** (`data-find-for` on `[data-find-results]`),
  and the search tests wait for it before reading. Reason: the tests read the links straight after
  typing, before the lazily loaded index had answered, and failed on a slow runner (reproduced by
  holding the index back 2.5 s: 0 links at once, 2 once answered).
- **A change of area is a cut; a survey reweighting is said, not cut** (integrator's question after
  PR 17). `geography` joins `definition` and `method` in `CUTS` in `src/lib/compare.ts`: when a
  publisher redraws the area a series covers (BLS redrew its CPI areas in January 2018), the
  figures before and after describe different places, so they are not compared and the sentence
  says "the area it covers changed". `survey` joins `MEASURED` only: a reweighting (the Labour
  Force Survey, March 2020) keeps the thing counted and changes how it is estimated, so the
  comparison stands with the note that part of the change may come from how it is measured. Today
  none of the 30 geography or 5 survey breaks falls inside a year-on-year window, so no page
  changes; the rule is there for when one does.

### Thread 8, part 6: the third rescore's items (2026-12-08)

Review: `/mnt/project-files/art-direction/pages-at-scale/RESCORE-3.md`. Taken as the reviewer
recommended, under Cayden's autonomy rule.

- **A series already published as twelve-month figures is used as published** (`windowed` in
  `src/lib/data.ts`: `window_months` 12 or more on a monthly or quarterly series). It is never
  averaged again, it is compared with the figure twelve months earlier, it reads "over the twelve
  months to June 2026", and it is ranked on that figure. Reason: averaging four overlapping rolling
  years described about 21 months and called it a year. It reversed Liverpool's answer, put the UK
  ranking out of order in two places and gave Hong Kong's specialist waits 36.5 weeks against the
  publisher's 34.6. A test walks every such file. Three-month rolling figures (London, Hong Kong
  unemployment) are still averaged over twelve: that is close to a year's average.
- **Across a break the publisher flags, no rise or fall is called.** Both figures are given with
  "against", the flag is stated, and the answer is "Not clearly" (40 question pages, 32 of which
  said a direction). This supersedes part 4's exception. Reason: a flag is by definition a change
  in how the variable is observed. The site should be exactly as careful as its source, and the
  share picture carried the bare word with no caveat. Methods in full now describes the whole rule
  and names `compare.ts`; Limits has a line on breaks.
- **Every kind of break counts unless it is listed as an event** (`behavior`, `event`). Reason: a
  kind nobody has seen before is safer read as a break than ignored.
- **A break marked over a range of months is read as a range.** A comparison that reads any month
  inside it is affected. It is a cut only where the range begins inside the months compared. Where
  the comparison reads only the tail of the range, it is said and no direction is given, like a
  flag. Reason: London's unemployment (Labour Force Survey problems, January 2023 to December 2024)
  and recorded crime (the police's new recording system, February 2024 to January 2025) both read
  months inside those ranges. Removing a study city's two headline question pages for the tail
  of a range would hide more than the source does. Both now read "Not clearly" with the range
  stated.
- **A test walks every official file** and fails if a question page exists across a cut or gives
  a direction across any other break.
- **Charts:** the dashed rule stands midway between the last figure before a break and the first
  after it. The line is not drawn across a cut (the first point after it starts a new stroke, so
  Munich's 45 and 10 are no longer joined, on the page or its share picture). Issue page heads
  carry the marks. The chart caption says what a dashed rule is. Each issue page lists its breaks
  with the data file's own note, under Sources.
- **The cut sentence is shorter:** "It is not set against the year before, because its definition
  changed in 2024."
- **Small items:**
  - Without script on a phone, the name in the header gives way to the four links (the mark
    still goes home and is labelled). At 320 px wide the bar is still about 24 px too wide; 360
    and up fit.
  - The Status fold says "Hide the … late series" when open. The grid is a tab stop only when
    there is something to pan.
  - Search: a name typed as one word ("hongkong") matches. A forgiven slip is announced ("for a
    close spelling"). A city whose own names hold the words comes first ("roma" gives Rome before
    Bucharest). "best", "worst" and "safest" are quiet words, and nothing is guessed when only
    quiet words are typed.
  - "square meter" matches the title.
  - The changelog has entries for the breaks rule, the twelve-month figures and the alignment
    pages.
- **Not done here, for the official data thread:** the unmarked jumps (San Francisco's air,
  Lisbon's rents and others in the reviewer's `jumps.json`), and a pipeline screen for them.

### Thread 8, part 7: the fourth rescore's items (2026-12-08)

- **The readings sit under the chart on a desktop.** The noted-block grid placed every child on
  row 2, so the chart was drawn over the first reading. The pairs now take row 3; on a phone the
  block flows as before. A test checks New York and Hong Kong at 1100, 1440 and 1920 wide.
- **Single-form search readings say so.** All twelve search readings rest on the share of tracked
  searches alone, with no second form to check them against yet. The issue page says it beside
  each one, the city sentence says it once when every search reading is single-form, and
  `/alignment/`, the technical methods page and Limits each say it. Reason: the gap test needs
  both forms, so a reader should know why no search gap can be called.
- **"Too uncertain" gives its reason**, from `band_reason` in the alignment data.
- **The gap sentence on `/alignment/` says what was tested.** It names the cities and voices where
  both forms of the attention measure existed (news on six issues in Hong Kong and in New York;
  news on four and searches on two in London), says none could be confirmed, and says how many
  of the readings on the page were among those tested. "Looked for in 18 pairs" overstated it.
- **The city sentence starts "On average across N issues".**
- **Wide tables show an edge shade where they continue** (every `.pg-scroll`, CSS only: covers
  that scroll with the table hide the shade once its edge is reached). On a phone the alignment
  table also wraps its band names and headings, so it fits at 390; at 320 and 360 New York's third
  column still runs past the edge, now with the shade to say so.
- **A twelve-month average with a month the publisher skipped is still made**, when the window
  holds at least ten of its twelve months, and the sentence says "(one of its months was not
  published)". Reason: the Bureau of Labor Statistics published no October 2025 (the federal
  shutdown), which left 32 US cities' unemployment with no average after it, no comparison and no
  question page. Ten of twelve is the same floor as `series.ts` used for gaps before.
- **Breaks on the chart:**
  - The dashed rule is drawn on the official panel only, not across the news and search panels,
    which the source's change does not touch.
  - A change marked over a range of months gets a rule at its first month and another after its
    last, so the reader sees the whole stretch (New York's air, January to December 2025).
  - A change of definition, method or area marked over a range now cuts the line at the range's
    first month, like a change at a point (it was only point changes before). New York's air was
    joined across one.
  - A twelve-month average is made within the stretch between cuts only. After a cut the bold line
    starts again with the first average whose twelve months all sit after it, so no average mixes
    both sides. Before a cut nothing changes. The figures drawn are the same twelve-month means the
    trace test recomputes, because each one's window lies wholly on one side.
  - This does not change what is compared. A range read only in its tail still gives "Not clearly"
    (part 6): London's recorded crime and unemployment keep their question pages. Their charts now
    show the bold line stopping at the range's start and restarting a year later.
- **The break sentence is shorter:** "The source records a change in how this is measured from
  January 2023 to December 2024, inside the months compared, so no rise or fall is called across
  it."

### Thread 8, part 8: the fifth rescore's items (2026-12-08)

- **Every reading set against an official figure says whether a gap was looked for.** The
  single-form search note now ends "and no stretch in which attention and the official figure
  parted was looked for". A too-uncertain search reading says "No gap was looked for: a gap must
  show in two forms of the attention measure…" in place of the data file's reason, which names the
  index by its field name ("(index)"). `/alignment/` counts only the readings that set attention
  against an official figure ("two of the fourteen"), since news against searches can have no gap.
  A test walks every published reading in `alignment.json` and checks its issue page.
- **A month with no figure is said as "has no figure"**, not "was not published". Reason: the site
  also leaves months out itself (Milwaukee's partly reported months, London's NO2 months with too
  few monitoring hours), so "not published" stated a cause the data does not record.
- **Methods in full counts the search readings that have had the second-form check** from the
  alignment data, so the sentence changes by itself when a city's search index arrives. A test ties
  it to the data.
- **The alignment table sets in 14 px under 390 px wide.** It now fits at 360 and 375; at 320 it
  still pans, with the edge shade.
- **Small:** the edge shade is a straight gradient, so tall tables (Status) show it the whole way
  down. A change over a range is tinted between its two rules on the issue chart, so London's four
  rules read as two stretches.
- **Left for the data owner:** New York's twelve unemployment rates to October 2026 sum to 64.2,
  an average of exactly 5.35, which prints 5.3 because the sum is made in binary. The trace adds
  the same way, so every page agrees; rounding the sum in decimal first would print 5.4.

### Thread 8, part 9: the largest-paint check and rounding (2026-12-08)

- **Why the speed check failed now and then.** Lighthouse estimates the largest paint from a
  simulation. When the first paint and the largest paint carry the same time in the trace, it
  reuses the first paint's estimate (about 0.9 to 1.05 s). Chrome sometimes stamps the largest paint
  one microsecond later in the same frame. Lighthouse then counts every request made before it as
  blocking, fonts included, and the estimate jumped to about 2.1 s (2.25 s on city pages), over the
  2 s budget. It hit random text pages on PR 18, PR 20 and locally. Forcing the one-microsecond
  stamp on a saved trace reproduces it every time, which is how each change below was measured.
- **The fix is less font before the first paint, with the same look.** Forced worst case went from
  2.1 to 2.25 s down to 1.65 to 1.96 s on the ten pages the check runs. Every page and figure keeps
  its widths: the same outlines are drawn.
  - The display voice is set at one width and one weight everywhere (62.5%, 340). It now has its
    own family, OCH Display: static files pinned at that point from the same Noto Serif Display
    files, 11 KB in place of 76 KB. The italic words inside it use the variable italics. Anything
    set in the serif at another width or weight (the share pictures, the design page) keeps the
    variable family, `--font-display`.
  - Archivo's Latin file is cut to the characters the site and its data use, plus every Latin-1
    letter and common punctuation (90 KB to 70 KB). Its widths and weights stay variable, since
    the site sets it at twelve combinations. The fraction glyphs go, as the site never asks for
    them. The full files stay declared as a net for any character outside the cut, and a test
    fails if one is fetched.
  - The city index at the foot of every page is left unrendered until it nears the screen
    (`content-visibility: auto`), so its extended letters are fetched after the first paint.
  - Fonts are never inlined into the stylesheet as base64.
  - `tools/subset_fonts.py` writes all three cuts. Run it again when the data gains a character.
  - Not done: modulepreload for nested scripts, which an earlier attempt found made the page
    script run before the first paint.
- **Rounding.** Figures round half away from zero, from their decimal form (`roundHalfAway` in
  `lib/series.ts`, used by `formatNumber`, the comparisons and both playheads). Reason: a twelve-
  month mean made in binary can land a hair under a half. New York's twelve unemployment rates to
  October 2026 sum to 64.2, which gives 5.349999…, and that printed as 5.3 for 5.35. It now reads 5.4.
  The trace check allows half a unit either way, so it agrees. A test covers the function and New
  York's page.
- **The playheads use the same cut-aware averages as the chart** (`meanBetweenCuts` in
  `lib/series.ts`), so a readout never shows an average the line does not draw.
## Thread 9: refresh and operations (2026-12-09)

Cayden's decision (2026-12-09): he is the only maintainer. The second-maintainer placeholder is
dropped. The refresh is built for one person: a fully automated monthly run, stale data that hides
itself, and a GitHub issue for any failure that says what broke and what to do. How it works:
`v3/docs/REFRESH.md`.

- **News and search follow the stale rule too.** The brief says a series past its expected update
  is hidden. Only official series did that; news and search computed `stale` in `status.json` but
  stayed published. Now a news or search file gets a `fresh` check, and a stale voice is unpublished
  with every category (contract 1.4). This adds no threshold and moves none: it reuses the official
  block's frozen `stale_grace_months` (1) and each voice's existing `release_lag_months`. The grace's
  reason (we refresh monthly) holds for every voice. No published voice changed on today's data.
- **The date moves even when a source fails.** A failed step never stops the run, so every voice
  past its deadline hides on the first refresh after it. This is what makes a missing secret safe.
- **Missing secrets skip, they do not fail.** No issue, no false alarm. The PR and the Status page
  say which voice was not refreshed. Reason: Cayden asked for no alarms he cannot act on, and a
  stale voice already removes itself.
- **News is extended month by month in Actions**, not re-pulled. Same panels, city areas, extract,
  sample and labeler as the full pull, into `*_refresh` tables so the full pull's tables are never
  replaced. Validation is not redone monthly: it measures the labeler and the panel, which did not
  change. A different labeler model stops the step (rule 5 needs a bridge sample). `city_areas.json`
  (each city's GDELT first-level area, 20 KB, public) was copied from the Mac's work folder into
  `inputs/news/` because Actions has no work folder.
- **Money caps per run**: $1 of BigQuery (one month scans about 20 GB, inside the free tier) and $8
  of labeling (about $3 for 172 cities at the measured rate). Over a cap the step fails with an
  issue saying so. Both spend credit, never a card, unless the free tier is used up.
- **Search is not run in Actions.** Trends returns 429 to cloud addresses (Thread 6). Pulls stay on
  the Mac; search hides itself if they stop. When the Trends API is granted, its key goes in
  `config/refresh.yml` and a search step follows.
- **The data PR merges itself into the branch it ran on** when all checks pass and every changed
  file is data. Reason: without it a stale voice stays on the site until someone presses merge,
  which defeats "hides itself". A failed fetch does not block (old figures are still valid); a
  failed build, value check, test or site check does. Into `main` only with `auto_merge_main: true`,
  which is Cayden's launch decision, so it is off.
- **Schedule: the 3rd at 06:17 UTC.** Most monthly publishers have released the previous month by
  then. GitHub runs schedules only from the default branch, so the cron fires once v3 reaches
  `main`. Until launch, a `[refresh]` commit on a `claude/**` or `v3-*` branch runs it.
- **The refresh workflow is its own file**, `.github/workflows/v3-refresh.yml`, so its triggers
  (schedule, contents and issue write access) stay out of CI. The protected-paths check now allows
  `.github/workflows/v3*.yml`.
- **Data versions**: `YYYY.MM.N`, a run record in `v3/pipeline/runs/refresh/`, and a git tag
  `data-<version>` on each merged refresh. Rollback is a revert of that merge.
- **Status page** gains a "Monthly update" section: when the last refresh ran and when each voice
  was last brought up to date, read from `status.json` `refresh` (seeded from the last hand pulls:
  official 2026-12-08, news 2026-12-07, search 2026-11-18).

### Thread 8, part 10: no automatic hyphens on the alignment table (2026-12-09)

- **The alignment table no longer sets `hyphens: auto` on phones.** To draw a hyphen, Chrome asks
  for U+2010. Neither Archivo file has that glyph, the cut or fontsource's full Latin file. The full
  file's face claims U+2000-206F, so each hyphenated word made a phone fetch about 90 KB for nothing.
  The font test on `/alignment/` failed whenever that happened, and the heading broke as "of-ficial".
  The cells use `overflow-wrap: break-word` instead. The table still fits from 360 px wide, and no
  heading breaks inside a word.
- **Not taken: removing fontsource's full Latin faces.** They are the net for a character outside
  the cut (a new city's punctuation, say). Without them, that character would fall to a system
  font. The test that fails when a full file is fetched is what reports a gap in the cut, and it
  did its job here.

### Thread 9, part 2: the integrator's two caveats (2026-12-09)

- **Data pull requests run the whole CI list inside the refresh.** A pull request opened with
  `GITHUB_TOKEN` starts no workflow, so ruff format, the browser tests and Lighthouse never ran on
  it. Two fixes were possible: run the checks in the refresh, or open the pull request with a
  personal token that does start CI. Chosen: run them in the refresh. Reason: a personal token is a
  long-lived secret Cayden would have to create, store and renew, which is a manual step and a
  standing credential; the in-run checks need nothing from him. Cost: the list in
  `v3-refresh.yml` must be kept in step with `v3.yml` (noted in both docs).
- **The service-account key is masked field by field.** Redaction replaced only a secret's whole
  value, so a log that printed one field of `OCH_GCP_SA_JSON` (the private key id, the client
  email, a line of the private key) would have shown it. Now every string field is masked on its
  own, in raw and JSON-escaped form, and each private-key line too. Fields that are not secret and
  name every table (`project_id`, `type`, the Google endpoints) are left readable. Tested.

## Thread 10: independent audit, browser part (2026-12-09)

The findings and what was run are in `AUDIT.md`. These are the choices made while fixing them.

- **On a phone a finger that moves up or down on the Earth scrolls the page.** The canvas filled the
  first screen with `touch-action: none`, so a swipe scrolled the page by 0 px and nothing below
  the Earth could be reached. Now `pan-y pinch-zoom`: up or down is the page's, sideways is the
  Earth's, two fingers zoom. Cost: a straight up or down drag no longer tilts the Earth on a
  phone; it tilts once a drag has started sideways. Not taken: keeping the drag and adding a
  "scroll" button, which leaves the page's most natural gesture broken.
- **A finger's press changes nothing until it has moved eight pixels.** With the browser deciding
  scroll or drag, each scroll would otherwise nudge the Earth, drop its label and mark it as turned
  before the browser took the finger. A cancelled press chooses nothing.
- **A tap on or beside the labelled city's ring opens that city.** The page opens on New York for
  an American visitor, and Philadelphia's and Boston's lights lie under New York's ring on a phone.
  The nearest light won, so a tap where the three lines end opened Philadelphia while the label
  said "New York · Open". A finger within 24 px of the city the lines run to now opens it. A mouse
  is unchanged, because its drop moves the label to the light it is over before the click. Cost: a
  neighbour that close cannot be opened by a tap while the lines are on the larger city; it is
  reached by turning, by Find or by the index.
- **Each extended Latin letter is claimed by one font file.** The full Latin Extended files stay as
  the net (Thread 8, part 10 keeps the nets), but the net's `unicode-range` now leaves out the
  letters the data uses. Reason: with the letter claimed twice, Firefox fetched the 86 KB net
  whenever two weights asked for the letter while the cut was still loading. The net's faces moved
  from `fonts.css` to the generated `fonts-names.css`, because their range now follows the data.
  The net is also kept away from the three letters the Latin files hold (ı, Œ, œ), or the move
  would have brought back the Diyarbakır fault.
- **The cut fonts claim tab, line feed and carriage return.** Safari's engine looks up a font for
  the line break that opens a paragraph in the source. Claiming the characters in the cut was
  chosen over trimming every template, which the next new page would forget.
- **Under forced colours the official voice is the theme's text colour**, except over the picture
  of the Earth. News and search keep their own colours, which read on a black or a white ground.
- **A not-found page and a tab icon were added by the audit.** Both were missing and both are
  mechanical: the page reuses the page head, and the icon is the mark's three lines on night. The
  art direction can redraw either.
- **The first-frame test runs in Chromium only.** `link rel="expect"` is Chromium's. In Firefox and
  Safari's engine the test passed or failed by the timing of the pieces, which tests nothing.
- **Firefox and Safari's engine are not added to CI here.** `playwright.engines.config.ts` runs
  them by hand. Adding them to `v3.yml` changes how long every pull request waits, which is the
  operations thread's to weigh.
- **A lost graphics context is rebuilt, not replaced by the still picture.** When the browser
  takes the Earth's WebGL context away and returns it, the globe makes its programs again and the
  page puts back the lights and the image. Not taken: switching to the still picture, which is one
  fixed view and would drop the visitor's turn of the Earth, and reloading the page, which would
  drop a search half typed. The image is fetched again from the browser's cache instead of being
  kept decoded in memory (about 33 MB for the large picture), and its decoded copy is now released
  once the graphics card has it. If the programs cannot be made again the Earth stays dark and the
  rest of the page works, as before.
- **The lost-context test counts lit points of the picture.** Counting draw calls would pass on the
  fault, because the calls are still made and the browser refuses them.
- **Not done here: a deploy for v3.** The audit found that nothing publishes `v3/site` and that the
  default build's links break under `/OurCityHealth/` (AUDIT.md, B3). The fix touches the Pages
  workflow that runs on `main`, so it waits for the operations thread and Cayden's launch call.

### Thread 10, second run (2026-12-10)

The audit was run again on `v3` at `9b5c1c66`, after the deploy workflow, the voice notes, search
for 121 cities and the new headline and logo had merged. What it ran and found is in `AUDIT.md`
under "The second run".

- **The lost-context test compares the lit share of the picture, not a count of lit points.** A
  machine that cannot hold the frame rate is given a smaller picture (`quality` in `front.ts`), and
  a count falls with it. Chromium in the cloud draws in software: there the picture had shrunk
  twice before the context was taken, and the count that came back was 37% of the first with every
  light in place, so the test failed on a page that had recovered. The share of the picture that
  is lit does not change with its size. Checked both ways: with the rebuild switched off the test
  fails in both shapes (a share of 0), and with it on it passed ten times of ten. This replaces
  the count in the entry above. Its reason for reading the picture and not the draw calls stands.
- **The box a long table scrolls in is a named region the keyboard can reach** (`tabindex="0"`,
  `role="region"`, "The numbers as a table"). 57 issue pages open on a table taller than its 24rem
  box, and the rule the checker applies is that such a box must take focus or hold something that
  does. Cost: one more Tab stop on an issue page whose table is open, short tables included. Not
  taken: adding the stop by script only where the table overflows, which is more code to save a
  stop that does no harm, and lifting the height limit, which would put the whole table between
  the chart and the rest of the page.
- **On a phone held sideways the Earth's floor is 22.5rem, not 36rem.** With 36rem, in any window
  wider than it is tall and under 576px high, the key and the search field began below the first
  screen. The new floor was measured, on 18 window sizes from three time zones: at 19rem and 21rem
  the city's label had no free place in narrow windows and was drawn over the masthead; at 22.5rem
  it has one in all 54 cases; at 24rem and 26rem the search field leaves the first screen of a
  window 331px high. Cost: in a window under 360px high the hint under the field is below the
  first screen, and under 305px so is the foot of the field. In such a window under 46rem wide the
  headline also takes the wide layout's smallest size (2.5rem): the phone's headline grows with the width, and
  at 667px its one line would take a fifth of the height. A phone held upright and every desktop window are
  untouched, because the rule asks for landscape and less than 36rem of height.
- **The accessibility check over every page is a tool, `npm run axe`, and not a CI job.** The first
  run of this audit read 26 page types and missed the table fault, which none of the 26 has. The
  tool reads every built page at a desktop and a phone width. It is not in `v3.yml`: like the other
  engines, it adds minutes to every pull request, which is the operations thread's to weigh.
  `axe-core` is added as a development dependency for it and ships nothing to the site.

### Thread 9, part 3: deploying v3 (launch blocker B3, 2026-12-09)

- **A v3 Pages workflow of its own, `v3-deploy.yml`, not an edit of `deploy-frontend.yml`.**
  The v2 workflow lives on `main` and outside `v3/`, which v3 work may not touch until launch.
  Replacing it is a one-click disable at launch, and enabling it again is the rollback.
- **Inert by a repository variable, `OCH_V3_LIVE`.** Living on `v3` already keeps it off before
  launch; the variable also keeps it off after v3 reaches `main` until Cayden flips it, so the
  merge and the switch can happen in either order without v2 and v3 racing for the Pages site.
- **Base from the environment.** `OCH_BASE` (default `/OurCityHealth/` in the deploy, unset
  elsewhere) drives Astro's `base`, the share-picture server and the link check, so local
  builds, the browser tests and Lighthouse keep serving from `/` as before.
- **CI checks the base on every pull request** by rebuilding under `/OurCityHealth/` and running
  the share pictures and link check there, after Lighthouse. A runtime check under the base (front
  door, find, a city, an issue page, Status) loaded with no failed request on 2026-12-09.
- **The refresh calls the deploy after merging into `main`.** A merge made with `GITHUB_TOKEN`
  starts no push workflow, and a reusable-workflow call is the documented way around it with no
  personal token.

### Thread 8, part 11: what each voice can tell you, and where the lines parted (2026-12-09)

Cayden's framing (2026-12-09): the site informs and educates; it makes no claim and has no
headline finding. Two changes follow on every issue page.

- **Where the lines parted is computed in the pipeline, not on the page.** The dates in a sentence
  must trace to a data file (rule 1), so the stretches are written to each gaps file as
  `observations`, beside `tests` and `gaps`. The site reads them; it computes nothing.
- **The description uses the gap rule's own settings and nothing new.** A stretch is six months or
  more in which the yearly change in each 12-month average (the lines a page draws) moved in
  opposite directions, each by at least half its own usual yearly swing: `min_months`, `min_size`
  and `smooth_months` of `gaps_v2` in thresholds.yml, read as committed. No value was added or
  changed. What differs is that it reads the one form a page draws (the share), runs no redraws,
  has no p-value and no false-discovery step. That makes it a description of the lines, not a
  third version of the gap rule: it confirms nothing and is never called a gap.
- **A stretch ends where the official line turns.** A gap run only asks that the two move apart,
  so one run can hold the official figure falling and then rising. A sentence says which way each
  line went, so a stretch is cut where the official direction changes.
- **Only pairs that passed the alignment gate are described** (48 months and 8 periods). Standing a
  change against its own usual swing needs enough history to know the usual swing, and the gate
  is the committed definition of enough.
- **A stretch is listed only where both lines are drawn on the page**, and only if it ends inside
  the score's months. Hidden voices hide their stretches, so the launch freeze needs no change here.
- **The words.** "From April to November 2023, news coverage of the economy ran higher than a
  year earlier, while the unemployment rate ran lower." Dates are the stored months; the measure's
  name in the sentence is written by hand per measure (config/voice-notes.ts, `phrase`) with no
  digits. Where lower is worse ("on-time performance ran higher") the sentence adds "which is
  better" or "which is worse", or two highs would read as agreement. Price measures read "price
  rises ran faster" or "slower".
- **Against a year earlier, not "rose" or "fell" (pre-merge review, 2026-12-09).** The first
  wording said "rose" and "fell", which reads as movement within the stated months. The data says
  something else: in every month of a stretch, each drawn 12-month average stood above or below
  its own value twelve months before. A line can do that while moving the other way inside the
  stretch. Of the published stretches with a drawn 12-month level line on both sides, five of nine
  did, two of them on stretches a page shows: New York's economy news line fell from April to
  November 2023 while the sentence said coverage rose, and Hong Kong's economy search line edged
  down from May 2022 to February 2023 while the sentence said searches rose. "Ran higher (lower)
  than a year earlier" is what the data holds. "Ran" needs no agreement, so one verb fits singular
  and plural measures.
- **Issue page slugs keep the underscore** (`/new-york/cost_of_living/`). Three tests turned issue
  ids into hyphen slugs, got no page for the cost of living and skipped it without failing. They
  now use the id, and the stretch test fails if a page is missing.
- **Notes by indicator id where a short title is shared.** "Private rent index" names Hong Kong's
  RVD index and London's ONS index. Keyed by short title alone, London's page said subdivided flats
  are left out, which is about Hong Kong. `officialNotesById` holds a note per indicator id for
  those two; every other measure still goes by short title.
- **The chance note is always there, under the list:** "Over this much history, a split like this
  can happen by chance, so it does not show that either voice got it wrong." Then what the formal
  test said: it has not confirmed this one, or it confirmed the ones marked. "Confirmed" appears
  only where a gap the test listed overlaps the stretch (`confirmed: true` in the data). Today no
  stretch is confirmed, because `gaps` is empty in every file.
- **No shaded band on the chart for a described stretch.** The bands stay for confirmed gaps. A
  band would look like a finding, and the sentence already gives the dates.
- **A confirmed gap that matches no described stretch keeps the old list** ("Where the voices
  parted"), so nothing the test finds can go unsaid.
- **What each voice can and can't tell you** is a section after the chart, one column per drawn
  voice. Official notes are written for each measure (34 short titles), news and search notes for
  each issue, by hand, with no digits. The data adds the parts that are facts about this city:
  the area the figure covers (city, metro, wider or part of the city, with its traced name, so a
  city-wide figure says it hides neighbourhoods), how late it comes out (the file's
  `release_lag_months`, traced), and for news how many of the panel's outlets published in the
  first month against the latest, where that number fell. A measure with no written note gets
  the data-made parts only. Hidden voices get no note, as they get no line.
- **Contract 1.5.** Gaps files gain `observations` and `method.observations`. Adding a field is a
  minor version under DATA_CONTRACT.md, so every data file is restamped 1.5 by the rebuild;
  nothing else in them changed.
- **The lead-lag readings from the angles work are not in the notes yet.** They were offered as
  input (PR 35): searches move with unemployment and prices in the same month, price searches
  trail the inflation figure by about three months, and search does not lead official figures.
  They are a write-up under `v3/docs/explore/` and nothing under `v3/data/` holds them, so a
  figure from them could not be traced, and a sentence built on them would be a finding before
  its own review. Once they are merged as data, the search notes for the economy and the cost of
  living are the place for them, in the same inform-not-claim wording.

### Thread 8, part 12: the page tests hold with the gates open or frozen (2026-12-13)

The launch-freeze rehearsal (top-level `frozen: true`, data and site rebuilt) failed 87 runs of
17 page tests. Every one assumed open gates: it counted all 131 cities where 125 have a page,
opened a city or issue page that has none or turns plain once frozen (Gaziantep, Athens, Berlin's
environment, Amsterdam's environment, Paris's safety), or expected a stave count that drops when a
failed official series is hidden (New York 9 to 8, London 7 to 5, Hong Kong 9 to 7, Paris 3 to 1).
No page was wrong in either state.

- `tests/state.ts` reads the state from `cities.json` (`gates_frozen`) and says which cities have a
  page and which official issues are shown. The tests read their examples from it, so CI checks
  whichever state the commit holds and the launch commit runs the same suite frozen.
- Examples that exist in both states are kept where they can be (New York's staves, Paris's yearly
  line). Where the frozen state has no such page, the test picks one from the data or opens the
  same element on a page that has it (the keyboard table test opens New York's safety table).
- Three scenarios cannot happen once frozen, because a series too old to draw fails the freshness
  check: a city with no line, an issue page with only old figures, and the link out of such a city.
  Those tests skip with that reason. A new test checks every city returns its page or the 404
  exactly as `listed` decides and, once frozen, that no city page says it has no line to draw.
- The stave counts per state are written out with the hidden issues named, not derived, so a
  change in what the pages draw still fails the test.

Found while doing it, not changed (a page fault, for the data thread): Sofia's safety figure is
1 every year from 2002 to 2025. A flat line has no spread to draw, so the issue page says "A line
needs at least two figures since the score begins. There are none that recent here yet", which is
false (eleven figures since 2015). The value itself looks wrong for a city of Sofia's size.
(It went to the official data thread, whose fix is a separate change.)

What the break pass changed (2026-12-13), after merging v3 with the launch fixes' last round:

- **One test expected wording the launch fixes replaced.** Once the gates are frozen, a city
  whose searches were collected and hidden by a check now says why on its page (Riga: every set
  read zero too often). The news test for cities whose news failed the about-the-city check
  still expected "No search figures for this city yet." there, and failed frozen. It now expects
  the "Not shown. ... How searches are checked." entry when the gates are frozen and
  `status.json` lists the failed checks, and the old sentence otherwise.
- **Nothing tested that the site leads nowhere it has no page for.** The city counts were "at
  least", so a link, a search row or a globe light for one of the six cities with no page once
  frozen would have passed. A new test reads every built page, `find.json` and the globe's page
  list, and asks for each such city's issue pages, expecting 404. It skips while the gates are
  open (every city has a page then). It passes on the frozen build; it was checked to fail on a
  made-up link, search row, globe light and issue page, one at a time.

### Thread 9, part 4: proving the news secrets, and no false alarms from a site that is down (2026-12-09)

- **The news keys are proved on every run.** Cayden stored `OCH_GCP_SA_JSON` (service account `och-refresh`) and `ANTHROPIC_API_KEY`. The first test run with them changed nothing: news already ran to November, so no month was due and neither key was used. A key that has stopped working would only have shown up in January, when the step needs it. Each run now checks both before anything else, at no cost: a dry run on GDELT (BigQuery Job User), a one-row table written, read back and dropped in `och_v3_news` (BigQuery Data Editor on that dataset, the same rights the four monthly tables need), and a lookup of the labeling model with the key. A failure opens the news issue naming the missing role or key.
- **Role for the service account.** BigQuery Job User on the project plus BigQuery Data Editor on the dataset `och_v3_news` only. The step never creates a dataset, so no project-wide data role is needed.
- **A publisher that does not answer is not a mismatch.** In the same test run the FBI crime site returned 503s while the source check ran. Two drawn values came back empty and were scored as mismatches, which held the data pull request and opened two issues (official-check, tests) for something that was not wrong with the data. Now an unanswered request (network error, 429 or 5xx after retries) is recorded under `unreachable` and the next value in that source's seeded draw takes its place, up to three times the sample size. A source that cannot reach ten answered values is marked unreachable and fails nothing; the fetch step already reports a source that is down. A value the source answers differently, or answers without, is still a mismatch. The draw is now a seeded shuffle of each source's pool, so the values checked differ from earlier runs for the same seed; the check is still repeatable.

- **A re-run gets its own data branch.** Cayden added the role and pressed Re-run all jobs on the failed run. News passed, but the push was refused: the second attempt reused the first attempt's branch `refresh/data-2026.12.1-run48408145455` (issue 45). The branch name now ends in the run attempt number as well as the run id, which is what the failure issue tells the maintainer to press.

### Thread 9, part 5: rehearsing the first scheduled refresh (2026-12-30)

- **What the rehearsal did.** The refresh ran from `v3` (dfd95443) as of 2027-01-03 with a real fetch, in a cloud session, without the workflow and without touching `main`. News was left out (no keys in that session); the real run will add December news. Search does not run in Actions.
- **What hides on 3 January, by the stale rule as designed.** Hong Kong environment (air quality to May 2026) and cost of living (to September 2026), London housing (rents to September 2026) and cost of living (to September 2026). All four are study series: the refresh does not refetch the study cities' official figures, so each hides itself once it is past its expected update (30 November) plus the one-month grace. Nothing else changed published state. The gates and the grace stay as they are.
- **The pinned test of the three cities now accepts a hide by the stale rule alone.** `test_what_the_three_cities_measure` pinned the official issues each study city published at the study's date, so the first refresh after a study series' deadline failed its tests and held the data pull request. The pins stay; an issue missing from them now passes only if its file fails the `fresh` check and nothing else, with `freshness.stale` true. An issue lost to any other check, hidden while fresh, or published without being pinned still fails.
- **An unreadable answer is not a crash.** In the rehearsal the Census API answered 200 with a body that was not JSON, and the source check crashed. An answer the adapter cannot read is now treated like no answer: recorded under `unreachable` and replaced by the next draw. The rehearsal had no data keys, which is likely why Census answered that way; the real run has them, but a publisher's error page should never stop the check.

### Thread 9, part 5, after its break and security pass (2026-12-30)

A thread that built none of part 5 tried it against what a publisher sends with a 200 when it is not its data, asked each public source once for a value it does not have to see its real "no", and then asked what the check and the fetch write into records that the refresh commits to a public repository. Each fault has a test that failed on the change as built (`tests/test_official_check_break.py`, `tests/test_official_check_security.py`, `tests/test_three_city_pins_break.py`). What changed, and why:

- **"Not the source's format" is every way a reader can fail on it.** Part 5 caught the one error a page raises when it is read as JSON. A page where the UK's tables or the EPA's archive should be, a table without its columns, an archive cut short or locked with a password, an object of another shape and an empty 200 still ended the check with a traceback. All of them are now no answer: recorded under `unreachable`, and the next value in the draw takes the place. The readers that go by column names check that the columns are there, because a page of one line read as a table has no rows and would have read as "the source has no such value".
- **A source that answers without the value is a mismatch, as the rule has always said.** An answer in the source's own format whose cell is blank, a dash, a null or not a number raised the same kind of error as a page. Before part 5 that stopped the check, which at least held the pull request. With part 5 it was drawn again and passed in silence, so a figure the publisher had withdrawn could stay on the site with the check green. The readers now return "no value" for such a cell and the check counts a mismatch. The same goes for a Census ratio whose divisor is nought.
- **A refusal is no answer.** The BLS answers 200 with `REQUEST_NOT_PROCESSED` when its daily limit is reached, which read as ten mismatches and failed the refresh with "values no longer match the publishers". A request refused with 401 or 403 (a key missing or lapsed) read the same way. Both are now no answer. A 204, 400 or 404 stays a mismatch: no content, no such variable and no such file are the source's answer.
- **No key in a public record.** The check wrote the HTTP library's error text into `runs/official/checks/{adapter}.json`. That text can quote the address, and the Census and data.gov keys are sent in the address: a key stored with a space before it, or with a space or line break inside it, makes an address the library refuses, and the error that quotes it would have been committed (tried against the real library; white space after a key is dropped there and does no harm). A key that was sent is now taken out of any error text first, and nothing of an unreadable answer's body is copied into the record (the kind of error, plus words that are this pipeline's own or a position in the text). The fetch kept the first 200 characters of an answer it rejects in `SNAPSHOTS.json` and in the line it prints; in the BLS's "daily limit" refusal the registration key starts at character 190, so its first ten characters would have gone into both, and in its "invalid key" refusal the whole key is inside the 200 (the BLS was asked once with a made-up key). A key saved with a line break after it is invalid to the BLS, so that is how a working key would have been written out. The key is now taken out of the whole answer before the cut. No committed file holds such a line today (searched).
- **One way of taking a key out, and a key is sent trimmed.** `/security-review` on the branch then found that the fetch's removal caught a key only where the text held it exactly as stored. Today the BLS repeats a line break just as it was sent, which that caught; a copy that came back trimmed or escaped would not have been. The fetch and the check now share one helper (`without_keys` in `official/http.py`) that removes a key as stored, without the white space around it, as JSON or Python write it, and as it stands in an address. Both also send a key without the white space around it, so a key saved with a line break works where it used to be refused, and what is sent is what is searched for.
- **The run says what the check did.** A check that passed said "ten random values per source match" even for a source of which no value was read. It now names those sources ("every value read matches; could not be read this time: acs (0 checked)"), in the record and in the pull request. A check that stops with an error is reported as that, with its own fix text in the issue. The rehearsal of 3 January had recorded the crash as "values no longer match the publishers", and the issue would have told Cayden a publisher revised its figures.
- **The three-city pin reads a hidden issue's dates.** It took the file's word that a series is stale. A fault in the stale rule that marks a series stale while its own dates say it is on time would have hidden every pinned issue and passed. The pin now also needs `as_of` to be past `expected_next_by` plus the grace in `gates.yml`. No gate or grace changed.

Tried and left as built: an unpinned issue published, an issue lost to another check, one hidden while fresh and a hidden issue with no file all still fail the pin; one unreadable answer among good ones is drawn again and the values after it are still checked; the World Bank's and Eurostat's real "no rows for that year" answers are mismatches.

Known and left:

- An error that parses in the source's own format still counts as a mismatch: the World Bank's "invalid value" message, a 400 or a 404. That is the loud direction, and it is what a withdrawn indicator looks like.
- A fault in a reader no longer stops the check. It reads as "could not be read" for that source, which the run's summary and the pull request name every month it happens. Nothing counts months in a row.
- With every pinned issue past its dates the pin passes with nothing published. That is the rule (stale data hides itself); what a month hides is listed under "now hidden" in the pull request and the record.
- `official check` still prints "N of N match" per source. Only the refresh's summary changed.

Not checked: the check with real keys (the cloud session has none, so the Census, the FBI and the BLS were not read there; the BLS was also past its daily limit for the cloud's address), the workflow itself, and anything on a Mac.

- **The same rule for Hong Kong and New York search and New York unemployment (3 February).** A build dated 2027-02-03 failed the same test twice more: Hong Kong's and New York's search files (the study's table, stale after 31 January unless the Mac's downloads replace them) and the pin that New York unemployment is published (stale if a month's BLS download fails). Their pins now accept a hide by the stale rule alone: search hides as a whole file, so its issues are either as pinned or none with `fresh` the only failing check; New York unemployment is published or fails `fresh` alone. Its license and source pins are unchanged.
- **New York unemployment reads its dates too (the checker, after the entry above).** The search pin above was handed seven ways of losing search other than the stale rule hiding the whole file (the area check, two checks at once, nothing failing, part of the list gone, an issue never pinned, another order) and refused each. The New York unemployment pin took the file's word that the series is stale, as the first pin had: `fresh` the only failing check was enough. It now asks what the other official pins ask, through one helper (`_stale_alone`): `fresh` alone fails, the flag says stale, and the file's own dates agree.
- **The site's browser tests follow the month's data.** The refresh runs the site's browser tests on the month's data before its pull request may merge itself. Two of them had today's data written into them: five rows on London's page, and London's rent note on its housing page. On 3 January London's rents and cost of living hide by the stale rule, the page draws three rows and the housing page shows no official note, so both tests failed on desktop and on phone in the rehearsal on the January data (4 of 1,330). With that the January pull request would still have waited for a person. Once the gates are frozen the row count is read from `cities.json` (the issues any of the city's voices publishes), and the note test looks at a page only where the figure is shown and always checks the two notes in the site's own config. What the three cities publish, and that an issue may only go by the stale rule, stays pinned in the pipeline's test, which is the one place that should say it.
- **Known and left: more of the same on 3 February.** The same inputs built as of 2027-02-03, with nothing new fetched, show what the stale rule does next: London keeps education alone (unemployment and recorded crime go), Hong Kong keeps health alone (unemployment, rents and transport go), New York loses prices, air quality, shelter and transport, and Hong Kong's and New York's search goes unless the Mac's downloads replace it. These are the study's series, which the refresh does not fetch again. Paris, Lisbon, Lyon and Marseille lose their pages if Eurostat has not published a newer year by then. The site's tests still name pages that stand on those series (`/london/safety/`, `/hong-kong/housing/`, `/new-york/are-prices-going-up/`, `/london/is-unemployment-going-up/`, `/paris/`, and the Lighthouse list), so the February pull request will wait for a person unless those tests choose their pages from the data, or the study's series are fetched again. Not changed here. Whether the study's series are fetched again is a decision about the three cities, and it is Cayden's; the tests are the refresh thread's next step either way.

## Exploring angles in the three voices (2026-12-09)

Exploratory only (Cayden, 2026-12-09: keep exploring angles, settle on one only if it is
convincing; the site informs, it does not make a claim). Nothing here touches `v3/data`, the
site, `thresholds.yml`, the gap rule or a gate. Write-up: `v3/docs/explore/`.

- **Lead score instead of a "does the past predict" test.** A test of whether past search
  predicts the official figure beyond the figure's own past mistakes "less noisy" for "earlier":
  when both see the same month and search is noisier, it calls an official lead that is not
  there. The lead score compares the correlation k periods before with k periods after, which a
  same-month relation keeps equal whatever the noise.
- **No-lead redraws for the lead score.** Measured against unrelated redraws, the score never
  called a false lead but found a planted three-month lead in only 35% of pairs. Redraws that
  keep the same-month relation and shuffle the rest find it in 92%, and call false leads at about
  the chance rate on made-up series of 275 months (up to 7% at 5%). On 83 months, the length of
  the news series, they call them about twice as often (10%), so news results are weaker than
  their p-values say.
- **Shared phases for every pooled test.** Redrawn one at a time, unrelated families with a
  shared national movement gave p below 0.05 in 22% of families; with shared phases, 6%.
- **Plan committed before the real run.** The families, the false-discovery control and the
  rule for "convincing" (passes the family, survives leaving out spring 2020 to mid 2021, holds
  in both halves of the cities) are in `explore/lead-lag.md`, committed with the made-up results
  before the test was run on any city.
- **Search files for cities beyond the three** were built in a scratch folder from the raw pulls
  on `claude/search-pulls` (cbc58487) with the pipeline's own build. Not committed: the search
  thread owns them and will move them into `v3/data`. Their hashes are in the results file.


### Thread 9, part 6: site tests that follow the month's data (2026-12-30)

- **Why.** A rehearsal of the 3 February 2027 refresh from `v3` (3dd2ab5d) failed 15 browser tests on desktop and phone, and two pipeline tests. None was a fault in the site: each named a page or a reading that the stale rule hides that month. Paris's one published series (economy) is past its expected update, so Paris has no page. Hong Kong's and New York's search come from the study's pulls, which end in October 2026; without January downloads (PR 101's monthly job) they hide on 1 February, and with them go every search pair in "do the voices move together". The refresh runs these tests before its data may merge, so a test that names such a page would hold a month's data back and leave stale figures on the site.
- **What changed.** The official-only city is read from the data: Paris while it fits (listed, yearly official figures only, an unemployment rate, no housing figure), else the first city that does (Stockholm on February's data). The playhead's attention cities, the pairs on New York's economy page, the city-wide reading, the alignment page's New York rows and "Not shown" cells, and the voice-note counts follow `alignment.json` and `cities.json`. New York's air break test and the rents ranking's marked row skip or move only when the data hides their series. The month fixture in `test_study_monthly_break.py` shows Hong Kong's search when the month's downloads came in, whatever the stored data says.
- **What still fails.** Each test still checks what is drawn against what the data says should be drawn, so a page that draws a hidden voice, or hides a shown one, fails. Checked on today's data (pages.spec.ts, 809 passed) and on the 3 February rehearsal's data (the 15 tests pass, desktop and phone).

### Thread 9, part 6, after its break and security pass (2026-12-30)

A thread that built none of part 6 asked one thing of each changed test: does it still fail when a page shows what the data hides, or hides what the data shows? Eighteen faults were planted in the site's own source, one at a time: a search line past its expected update still drawn (alone on its stave, and beside an official line), a stale official line drawn, pairs shown that did not pass, a cell of the page of readings filled or emptied, a city with nothing published keeping its page, a ranking keeping a stale figure, and search (everywhere, in one city, and only where an official figure is shown), news, an official line, pairs, the city-wide reading and a city's row in the rankings hidden. The site was built with each and the changed tests run on three sets of data: today's, 3 February 2027 with Hong Kong's and New York's search hidden, and 3 February with stand-in January downloads so their search stays. Each fault the changed tests passed was then run against the whole of `pages.spec.ts`, because an older test can catch what a changed one no longer does. Two whole months were also crossed with no source changed: today's pages read by tests holding February's data, and February's pages read by tests holding today's. What the whole file let through, and what changed (tests only, `v3/site/tests/pages.spec.ts`; no page, data, gate or workflow):

- **A hidden line drawn beside a shown one passed in February.** The tests of the named cities count staves, and a stave with an official line is counted whether or not a hidden search line is drawn on it. The playhead test leaves out a city the data gives no attention line, and the voice notes had only to number "at least as many as the data shows, up to three". So on February's data a search file past its expected update, still drawn wherever the official line is shown, failed nothing in the file (464 passed).
- **Every city-wide reading taken off the pages passed in February.** With New York's search hidden by the data, the one city whose reading the tests look at has none.
- **The rents ranking read "is Chicago here" from the page.** A ranking that dropped Chicago for no reason passed the whole file on all three sets of data, where the test before part 6 failed on today's. Chicago may now be out of the rows only where the data hides its rent figure, or where the page lists it among the cities with no figure for the period. In February the data does hide it, and Chicago dropped from every other ranking passed too.
- **One cell of the page of readings could be wrong.** New York's table had only to say "Closely together" somewhere and "Not shown" somewhere (before part 6 too). A cell filled or emptied passed the whole file on today's data and on February's with search kept. It is now read cell by cell in words, and every city's by reading.
- **So five checks hold every page to the data, with no city chosen** ("what is drawn is what the data shows"). Each stave of each city page, and each issue page, draws exactly the voices the data shows on that issue. The page of readings gives every city's rows, columns and cells as the data has them. A city-wide reading is given exactly where the data has one, in the words of its reading. The rankings name every city measured their way whose figure the data shows, and no city whose figure it hides. They read the built files, so they need no browser and take a few seconds. They hold no count of pages or cities, because a month that hides series has fewer. Every one of the eighteen faults that changes a built page fails at least one of them on each of the three sets of data, except the city that keeps its page, which an older test has (below); the unchanged build passes all five there and on builds dated 3 January, 3 March and 3 April.
- **The voice notes are the data's, not a floor.** New York's pages must carry a note for a voice on exactly the issues the data shows it on. Before, notes for a hidden voice passed.
- **The pair test skipped where the data has no pair.** A page that still gave one passed. It now requires none, and each pair's heading is the data's reading, not "Closely together", which a month's search downloads can move.
- **The city-wide sentence is the data's.** The number of issues and the reading ("tended to rise when the official figures got worse") were written in the test. Real January downloads can move both, and a test that names one month's reading holds every city's data back.
- **A skip that took a bystander.** With no city fitting the official-only rule the whole group skipped, the keyboard test of a long table with it. The three tests of that city now skip by themselves.

What the changed tests passed and older tests in the file caught, so nothing was added for it: a city with nothing published keeping its page, and search hidden everywhere in February (47 cities shown for their search alone lose their pages), both by `a city has a page exactly when it has something to show`; search hidden only where an official figure is shown, and every search pair hidden, in February by an older test that needs at least ten readings across the site to say whether a gap was looked for (and by two other older tests each). A sixth check, that a city has a page exactly when the data shows one of its voices, was written before the whole file had been run against that fault. It repeated the older test and was taken out again.

Tried and left as built: part 6 merges with `v3` at d0f36939 (PR 103) with no conflict. The month fixture in `test_study_monthly_break.py` only makes a February tree behave like today's: each case that must be refused is still set against one that passes. The changed tests gave the same answers on a phone as on a desktop for every fault. A build that is not the month's (the site built before the data was refreshed) fails part 6's own tests, the older test of which cities have a page, and all five new checks.

Known and left (Cayden's to decide; only the first is new with part 6):

- **One city stands for all the official-only ones.** Ten cities fit the rule today and only Stockholm fits on February's data (its unemployment rate is next expected by the end of 2027). With none fitting, the 17 tests made for that city's page are not made and its three own tests skip, on each screen size, and the run stays green. Recommended: fall back to any city with yearly official figures alone (36 in February) for the tests that do not need the unemployment rate.
- **Nothing limits how much a month may hide.** The tests pass for any month whose pages match its data, which is the point of part 6. With nothing fetched at all, March lists 82 cities with no pair on the page of readings, and April has no page for New York or Hong Kong. A data pull request that hides that much merges itself if every check passes; what it hides is listed in its description under "Now hidden".
- **Names and counts that remain.** New York, Hong Kong and London are still named as the three city pages, with `/london/safety/`, `/hong-kong/housing/`, two question pages and `/rankings/rents/`. They hold in January and February. With nothing fetched, `/rankings/rents/` is gone in March and two of the cities in April, and those tests would then hold the month's data back. So would the older tests that count readings across the site (at least ten that say whether a gap was looked for) in a month with fewer; the file was not run on a March build. "These lines are economy" in New York's head and the sentence that counts where a gap was looked for still name this month's result.
- **The new checks read class names in the built pages.** A renamed class fails them (nothing drawn where the data shows a line); it does not pass them, as long as the data shows anything. The ranking check holds a copy of the rule for which figures share a ranking (`src/lib/rankings.ts`): a change to that rule has to be made in both places.

Security: the change is tests and this file. `/security-review` on the branch reported no finding. Looked at by hand: city and issue ids from the data now reach page addresses, selectors, patterns and file paths in the tests; the contract holds ids to lower-case letters, digits and hyphens (issues: letters and underscores) and `validate` runs before the browser tests in both workflows; the new failure messages print ids, voice names and headings and nothing from the environment; no workflow, dependency or permission changed. A data file edited by hand still fails `test_committed_files_are_exactly_what_the_pipeline_builds`, so following the data does not let a hand-made data change through.

Not checked: the build thread's rehearsals with the real keys in GitHub Actions, real January downloads for Hong Kong and New York (none exists; the stand-in resamples the study's own), preview data (the gates are frozen, and the five new checks skip in preview), branch protection and who may push, and anything on a Mac.

### Thread 9, part 7: what the January rehearsal in Actions found (2026-12-30)

- **The rehearsal.** The refresh workflow ran from `v3` (3dd2ab5d) on a throwaway branch, dated 2027-01-03, with the real data keys and without news (run 52788075216). The step ran to the end, but its data pull request would not have merged by itself: the official check found one FBI value that no longer matched (Las Vegas, April 2026: 510 stored, 509 at the source), and the pipeline test that every drawn value matches failed on the same value. Three issues opened (official, official-check, tests).
- **Cause 1, the FBI end month.** The fetch asked the FBI for months up to December of the run's year. The API answers 400 to an end month that has not begun, so from January every crime download failed, the stored figures stayed as they were, and a revision at the source then showed as a mismatch. It now asks up to the month before the run. A test fails on the old request.
- **Cause 2, the newest ACS year.** From January the adapter asks the Census for the year before the run, which comes out the following September; until then the API answers 404 for the whole year, and each request counted as a failed download, so the official step would fail and keep an issue open every month from January to September. The newest year is now asked about once, keyless, and skipped while the Census says it does not exist. Older years that answer 404 still fail.
- **Smaller.** The key check strips the key as every fetch does, and an issue names a refused key with the answer the check got (the issue shows the log's last lines, and the key check prints first). The January run said DATA_GOV_API_KEY was refused, while the official check used the same key minutes later and got answers, so the refusal was most likely passing; the next run will say what the site answered.
- **The refresh's queue.** The concurrency group sat on the whole workflow. Every push to a claude/** or v3-* branch starts the workflow, and the group is joined before the job's `if` skips it, so each push took the one waiting place and cancelled a refresh that was waiting (both February rehearsals on 2026-12-30; found by the break and security pass on PR 107). On `main` the same would have let a push to any thread branch near 06:17 UTC on the 3rd cancel the scheduled run while it waited. The group is now on the refresh job, which a skipped run never starts.
- **The second January rehearsal** (with the FBI and Census fixes, run 52803243438): the official check passed and Las Vegas's crime came back, but two pipeline tests failed. One pinned Chicago's last month at March 2026; the FBI now has April, so the pin says only that the series runs at least that far with no month shown as zero. The other compares the stored jump report with a fresh one: the new figures raised a flag the refresh did not write down (Baltimore's crime, 676 in September 2026 then 359 in October), so the refresh now writes the jump report after its build, as it writes coverage and stale. The flag itself holds Baltimore's crime back until someone checks the source and records a verdict; that is the screen working, not moved.
- **A new jump says so.** With the jump report written by the refresh, a new flag hides its series and no test fails, so nothing told anyone (PR 112's break pass). A step `jumps` now fails while any flag a refresh raised has no verdict, which opens an issue labeled `refresh` saying which series and what to do. It is not one of the steps that hold the data back: the series hides as designed and everything else merges. Series already held back before the first run with this step are recorded as known in `state/refresh.json` and stay with the official-data work. The issue closes itself once a verdict is recorded.
- **Left for the official-data work.** Study copies that are not out yet (HKDSE 2026 and 2027 on DATA.GOV.HK) still count as failed downloads each month.

### Thread 9, part 7, after its break and security pass (2026-12-30)

A thread that built none of part 7 asked the two sources what they answer today, ran the fetch's dates through every day of three years, and replayed the January rehearsal's own files. Each fault has a test that failed on the change as built (`tests/test_official_fetch_range_break.py`, `tests/test_official_fetch_range_security.py`).

- **The FBI's end month holds.** Asked on 2026-12-30, the API answers 200 to an end month of 12-2026 and 400 to 01-2027. The month before the run has begun on every clock, so the request is good on the 1st of a month, late in a month, in December and in January. Nothing changed here. One limit: a rehearsal dated more than a month ahead still asks for a month that has not begun.
- **A revised figure on a download that failed no longer stops the merge.** REFRESH.md has said from the start that a failed fetch does not stop the merge. It did, by way of the check: a stored copy a month old, a figure the publisher revised since, and that value among the ten drawn. Part 7 mended the January cause of the failed FBI downloads, not the trap. On 2026-12-30 the FBI's answers differed from the copies of 2026-12-08 in 134 of 958 monthly counts (seven agencies), and five of twelve keyless requests for them were answered 503. The check now sets such a value aside: where the adapter names the stored download a value is read from (the US adapter does for the FBI, the Census and the EPA) and that download's last fetch failed, a difference is recorded under `behind` with both numbers, the next value in the draw takes its place, and the run's summary says how many. The fetch step already reports the failed download. A value that differs on a download made in the same run fails as before. Reason: the pull request waits for a person when a new file may be wrong, and that file is the one already published. For the uninsured share the download is the year's table, not its labels file: the check picks its columns from the same stored labels. Not covered: the BLS (its values sit in batches, not one download each) and the UK, Eurostat and World Bank adapters, which are judged as before.
- **The advice for a value that differs is to run again.** The issue said to merge the data pull request by hand if the publisher had revised a figure. That case is now set aside. A value that still differs was downloaded minutes earlier, so merging by hand would publish it unchecked. A second run downloads again and merges itself if it matches.
- **"Not published yet" is said of a year only when it can be true.** Part 7 asked the Census about the insurance table of the newest year and skipped the year on a 404. The Census answers the same 404 for a table missing from a year it has published, so a year whose table had gone would be skipped whole, rent and travel time with it, with no failed download. A year is now skipped only when no download of it is held (a held year that answers 404 was moved or withdrawn), the run is not past the day the year is due (`acs_release_lag_months` after it ends, the day the stale rule expects it by: 30 September), and the year's own address answers 404. From the October run a year still missing counts as failed downloads, one month before its figures hide. A year published early is downloaded the month it appears.
- **A site that does not answer the key check has not refused the key.** The January rehearsal called the data.gov key refused, and minutes later the same key downloaded 21 agency lists. A time-out, a 429 or a server error is now NO ANSWER: named in the summary, and no failure by itself. REFUSED is left for a site that answered and did not take the key, which is when the issue's advice (make a new key) is right. That advice is now found from the summary, because a refused key fails every download that needs it and those lines push the key check's line out of the 60 the issue keeps.
- **A refused key is always reported.** The step learns of a refused key only by reading the key check's lines. Part 7's pattern needed a bracketed answer at the end of the line, so a line that ended any other way dropped the key and the step said "fetched every source". The key is now named whatever follows. A key check that stops with an error (the BLS answering JSON that is not an object stopped it before the other two keys were tried) fails the step, and that answer is now a refusal, not a crash.
- **A summary is masked and plain.** Part 7 put the answer a key check got into the step's summary. A summary was never masked as a log is, and it goes into the run's record in this repository, the issue and a cell of the pull request's table. For the BLS the answer is a word of the BLS's reply, and the BLS's refusals repeat the key a request came with. The key check now takes the key out of what it prints, both places cut a site's words to 60 characters of letters, digits, spaces, underscores and commas (no table cell, link, picture, mention or markup), and every step's summary is masked. The mask also looked for a secret exactly as stored: a key saved from a file ends in a line break, every request sends it trimmed, and a log line that showed it mid-line was not masked. It now masks the trimmed form too. `/security-review` on the branch raised these last points and reported no finding at its bar.

The `jumps` step, added after the rehearsals with the real keys, had the same pass (`tests/test_refresh_jumps_break.py`):

- **Its issue closes itself.** An issue closes when its step ran and did not fail. The step was written down only when it failed, so its issue would have stayed open for good, after a verdict and after the publisher filled in the month. The step is now written down whenever the build ran: `unchanged` when no series is newly held back.
- **A series is known by its file and role, not by its figures.** Known was a list of flags spelled with their figures. A publisher revising one figure of an old flag made a series hidden long before read as raised by this run. And the list was written once: a known series that got its verdict, was shown, and jumped again a year later would hide without a word. The list now holds series, and a series leaves it when it is no longer held back.
- **Reading the report never stops a run.** The stored report is read before the build, to know what was held already. Cut short by a bad merge, it stopped the run before its build, and the month had no data at all. A stored report that cannot be read now means nothing is known, and the step names every held series. A fresh report that cannot be read fails the step and holds nothing back.
- **The issue says what to do when the jump is not real.** The advice had one branch: the jump is real, add a verdict. The rehearsal's flag (Baltimore) is on the newest month the FBI has. The issue now also says that a period the publisher has not finished reporting needs nothing done, since each run reads the figure again and the issue closes at the next run after the jump is gone, and that a figure that stays wrong takes a `drop` verdict.
- **Left as built.** The step also fails for a backup series, and for a series that another check hides as well. Both still need a verdict before they can be shown.

Known and left:

- The BLS saying its daily limit is reached reads as REFUSED in the key check, so that issue would say to make a new key. One run uses about 25 of the 500 requests a day.
- Each January the BLS's last window gets a new file name (`bls_b00_2025-2027.json`) and the old file stays in the folder for good. The newer file wins today because it sorts later. If a city is ever removed, series change batch and an old file can sort after the new one. For the official-data work.
- A log's last lines are shown inside a code fence in the issue, and a publisher's words in a failure line are not kept from closing it. Not part of this change.

### 2026-12-10: Coders stop on an empty balance and wait out overloads

Coder C ran out of OpenAI balance at 15,925 of 27,894 items, and the client read the 429 "insufficient_quota" reply as a rate limit and retried without a word. Coder B's Gemini calls returned 503 "high demand" for long stretches and its run ended with failures. Now a reply that says the balance is empty (`insufficient_quota`, `credit_balance`) stops the run with a clear message, and rate limits and overloads (429, 500, 502, 503, 529) are retried with a growing wait (up to six tries per batch; failed items are picked up on the next run). Per-minute and daily quota replies, which can say "exhausted", are not treated as an empty balance.

### 2026-12-10: Coder C's price corrected

`models.yml` gave coder C the provider's batch price ($0.50 in, $2.50 out per million tokens), but the coders make ordinary calls at the standard price ($1.00 and $5.00). The cost cap therefore counted half the real spend, and the balance ran out before the cap. The price is now the standard one. The billed spend was $8.88 for coder C in December (the logged $0.30 for the test cities was really about $0.59); the cost log keeps the figures as logged, and this entry records the difference.

### 2026-12-11: The test cities carry over unchanged into the all-cities news build

Hong Kong, London and New York were labeled and validated in the test run, and the all-cities draw skips them. The all-cities `news build` therefore carries the test run's scores, audit rows and validation rows for them, and also their label counts, outlet volumes and panels (from a copy of the test run's kept inputs in `work/news/inputs_test/`). With this the three cities' data files are byte-identical to what `v3` published from the test run. Reason: London's panel was pruned after the test run (express.co.uk, telegraph.co.uk, metro.co.uk and thesun.co.uk left it), so the all-cities extract drew a different set of London items (45,006 labeled against 38,300). Its news series and alignment figures would have moved away from the items they were validated on. London's news is not published in any case: it fails the about-city and stable-panel checks. Rescoring London on the pruned panel waits for the next refresh. Hong Kong's and New York's items were the same in both pulls.

### 2026-12-11: Coder runs end at a daily limit and stop on a billing error

Coder B on Gemini's free tier hit the 500-requests-a-day limit about 50 minutes into its run, and the client read the 429 ("retry in 18h") as a short rate limit and retried quietly for almost four hours. A 429 that asks for a wait of more than 15 minutes now ends the run; the next run resumes. A reply that names a billing, prepay or precondition problem stops the run at once. The reply parser also reads a list that has a stray character after its opening bracket (Gemini sends this on about 6% of replies); the item numbers are still checked against the batch. The Mac's overnight connection failures (3 to 5 AM) were its own network connection, not the provider.

### 2026-12-11: Coder B moved to Gemini's paid tier

Cayden linked the Gemini key's project to his billing account so coder B could finish in a day instead of four. The price checked on Google's page the same day matches `models.yml` ($0.30 in, $2.50 out per million tokens, thinking billed as output). The run was capped at $6 and cost $3.94 by the log for all 55,725 items.

### 2026-12-11: Only cities all three coders finished are scored

`news code` and `news score` take `--cities`. Coder budgets did not cover every new city at once, and a city with one coder missing cannot be scored, so coders work through whole cities in population order and scoring covers only finished cities. Genoa, Islamabad, Vancouver and Vilnius wait for coder C (about $1 more).

### 2026-12-11: About-city results and diagnosis

Of 106 scored cities, 7 pass the about-city check (85% or more of sampled items about the city): Changsha, Ciudad Juárez, Lviv, Saint Petersburg, San Antonio, Tunis and Tyumen. No gate or method changed. The diagnosis from existing data is in `v3/docs/news/ABOUT_CITY_DIAGNOSIS.md`: the main cause is the location match (a passing mention of a place inside the city's radius brings an item in, so even local outlets' items are only about two thirds about the city), made worse by panels that are mostly national outlets. A change to the match rule is a method change for a later decision.

## Front door headline and logo (2026-12-10)

Cayden's design notes on the front door, 10 December 2026. Branch `claude/project-thread-ierckl`.

- **The headline is a key over one display line.** "What the figures say, / what the news covers, / what people search for / in [your city]" was four display lines: on a 1190 by 744 window the last fell below the fold, and on a phone the words filled the bottom third. The three voices are now a key in the reading size (17 px, the sans), each label ending in a short sample of its line, and the only display line is the search field, "in your city". Reason: he asked for a display line of at most about five words with the field as that line or right under it, and for the three voices as a small key. Making the field the display line keeps his sentence whole (the key reads as its start) and adds no new words. The big underlines are gone. Measured from the top of the key down, the words now take 31% of a 1190 by 744 window (51% before) and 21% of a 390 by 844 phone (28% before); on a phone the key's rows sit closer (line height 1.4).
- **The three lines start at the samples, not at the ends of the words.** The samples stand in one column, so the three lines leave the key together and run on to the city as one bundle. Each sample is drawn with the same stroke as its line, so the join does not show. Reason: "each label carrying its line style where its thread starts".
- **The search field's rule is shorter** (6.6 em, was 8.2 em at display size). San Francisco, the longest name with a page, still fits. Reason: with one display line a rule reaching past the middle of the window read as another big underline.
- **The no-WebGL still is not retaken.** The opening view moved a little because the words take less room, but the still carries its own view (`src/config/still.json`), so its lines and label still land on Hong Kong (the still test passes). Retaking it would change two pictures for no visible gain.
- **Three logo directions, none merged.** The masthead's three stacked lines read as a menu icon, and on a phone they sit across from "Menu". Drawn in `v3/docs/logo/`: A, a ring of three arcs (solid, dashed, dotted) round one light, as the globe rings a city with a page; B, three threads meeting at one point of light; C, the three voices crossing at one light and parting again. Each has a favicon cut with heavier strokes and fewer dashes, and is paired with a wordmark in the headline serif or in the site's sans set wide and spaced, as one word and as three. The site's mark, favicon and wordmark are unchanged until Cayden picks (his rule for this one). Recommended: A with the serif as three words, because it is the only one still legible at 16 px.
- **Cayden picked A, the ring (same day); B and C are dropped.** His next steps: equal arcs, evenly spaced, holding up at 16 px, and the four wordmarks shown in the night nav, a phone header across from "Menu" and a light page. The ring is now built from its geometry (`v3/docs/logo/marks.mjs`): each arc covers the same angle from its first ink to its last (100.4° in the masthead cut, 94.0° in the favicon), with three equal gaps at twelve, four and eight o'clock. The round ends are counted inside the angle and the dashes and dots are separate shapes, so no renderer can end an arc on half a dash. Reason: before, the solid arc ran longer than the others because of its round caps, and the dash pattern stopped wherever it fell.
- **The favicon has its own cut: two dashes and three dots.** At 16 px a unit is a third of a pixel. With a 2 px stroke, 2.5 px gaps between arcs and a 3 px light, three dashes or five dots would touch; two dashes and three dots stay apart (1.5 and 1.4 px between pieces). From 32 px up the dashed arc has three dashes and the dotted arc five dots. Reason: a mark that keeps the same counts at 16 px turns its dotted arc into a smudge.
- **The wordmark is still open.** The sheet shows all four; recommended: the headline serif as three words, "Our City Health". Nothing goes into the site until he picks.
- **Tests: the speed check's first-frame test now accepts the search field's words as the largest thing on the first screen.** With the headline at body size, the largest text on the front door is "your city" in the field. A browser keeps a field's words in its own closed shadow tree, so the entry for them names no element, and the test read that as "outside the opening". The test now counts such an entry as the opening's only when every field showing on the first screen is inside the opening; it still requires that entry to be painted in the first frame.
- **Cayden picked wordmark 1 (same day): "OurCityHealth", one word, in the headline serif, with the refined ring. Both are in the site.** The masthead and the footer draw the ring from `src/lib/ring.mjs` (the logo sheet now draws from the same file, so they cannot drift). The solid arc takes the text colour and the others their voices' colours, so one component is right on night and day; by night the light has a sodium glow, by day it is an amber point. The favicon (`favicon.svg`, `favicon-32.png`) and the 180 px `apple-touch-icon.png` are written by `v3/docs/logo/build-icons.mjs`; the home-screen icon is full bleed because the phone rounds its corners.
- **The wordmark has its own font cut, OCH Wordmark (1.6 KB), preloaded.** The serif at 72% and 430 is not a point the site's static display cut holds, and the variable serif is 62 KB that no page fetched before. `tools/subset_fonts.py --wordmark` pins the Latin cut at that point and keeps only the name's twelve letters. Its fallback list skips the variable serif: with it in the list, Chrome fetched the 62 KB file to draw the name while the cut was on its way. Reason: one more small request on every page instead of a large one.
- **The share pictures carry the same mark and wordmark,** because they use the same component. On the Earth picture the mark takes its night colours, as the front door's masthead does.


### 2026-12-11: Stricter city match, rules fixed before testing (free test, nothing published)

Question: would a stricter city match let more cities pass the about-city check (85% of sampled items about the city), and how much volume would each keep? The test uses only data already stored, so it is free; no gate, config or published figure changes.

What is stored per item: city, outlet, month, publication date, address (`url`, `akey`), the address's headline words, language, GDELT tone and up to 40 GDELT themes. GDELT's location fields (V2Locations, V2EnhancedLocations: character offsets, location types, mention counts, order of mention) were used inside the BigQuery filter and not kept, so no rule built on them (first-named location, two or more mentions, no country-level place ahead of the city) can be tested without a new BigQuery pull. The rules below use the address words instead. Both were written down before any result was computed.

- **Rule A: the city is named in the address.** An item is kept only when the words of its web address contain the city's gazetteer name (lower case, accents removed, words in order), or the name of one of its parts listed in `config/news_city_parts.yml` (Brooklyn for New York, Kowloon for Hong Kong). Reason: an article whose headline names the city is very likely about it, and the address words carry the headline for most outlets.
- **Rule B: Rule A, but only where the address has words.** An item whose address carries no headline words (number-only addresses, most non-Latin outlets) is kept as now; an item with words is kept only when they name the city. Reason: Rule A cannot judge an address without words and would drop those outlets entirely, which says nothing about whether their items are about the city.

Measured for each rule, on the existing validation sample (the three coders' majority answer on whether an item is about the city): how many of the 106 scored cities would reach 85%, and the share of each city's labeled items the rule keeps. Hong Kong, London and New York are measured on the test run's sample. The gazetteer has one name per city (no local-language names), so both rules undercount non-English coverage; the results say so rather than adding names after seeing them.


### 2026-12-12: Location-offset rules and a labeler about-city question, fixed before pricing (nothing run, nothing published)

Cayden asked (12 December) for prices only: BigQuery dry runs, no spending, no gate change. These rules are written down before any result is computed with them.

Correction to the 2026-12-11 entry: the BigQuery table `och_v3_news.extract_all` (the 8 December all-cities extract, 215.8M rows) still exists and keeps each item's `V2Locations`. In GDELT's BigQuery GKG table that column holds the enhanced locations: each block is type, name, country, first-level area, second-level area, latitude, longitude, feature id and the character offset of the mention, and a place named several times appears once per mention (the pipeline already reads latitude and longitude from the 6th and 7th fields, which is this layout). So rules on order and number of mentions can be computed from `extract_all` without a new GDELT scan. They were not stored locally, which is what the 2026-12-11 entry meant.

- **Rule D1: the first place named is the city.** Among an item's city-level mentions (GDELT types 3 and 4, plus the country-level entry for a city-state as in `city_match.country_level`), the one with the smallest character offset must be a place matched to the city under the current `city_match` rule. Reason: an article tends to name its subject place first, and a passing mention of the city usually comes after the place the story is about. It works for any language GDELT reads, which the address rules do not.
- **Rule D2: the city is named repeatedly and leads.** The city's matched places account for at least 2 mentions and at least half of the item's city-level mentions. Reason: a story about a city names it, or places in it, more than once and more than any other city.
- **Rule E: the labeler judges whether the item is mainly about the city.** The labeling call adds one answer per item, "is this item mainly about <city>?" (yes or no), and only yes items enter the city's series; the three coders' about-city check (85%) then runs on kept items only. The labeler sees what it sees now (the headline words in the address and GDELT's themes, in order), plus the city's name and the names of the places GDELT found in the item, in order of first mention with a count of mentions. It does not see the article text, so for an address with no words it judges from themes and place names alone. Reason: it puts the about-city judgment where the category is judged, from the same evidence, and the coders still check it on page text.

Pricing for D1 and D2: dry runs of (1) a test query that joins the validation sample to `extract_all` and computes each rule's about-city share per city, and (2) the rerun's filter and draw over `extract_all`. Pricing for E: the logged labeling tokens and price per item, plus the extra input tokens for the city and place names, per city from the labeled counts. No rule is applied to any published figure until Cayden picks one and it is re-run for every city, the test cities included.


### 2026-12-12: Rules A and B withdrawn, rule E set aside, and a second check for any city filter (fixed before any result)

Cayden's direction, 12 December 12:32 PM ET. A city's news line should come from the articles that are about the city, judged from the whole article in any language, and no filter may make the extraction less reliable.

- **Rules A and B are withdrawn.** They keep or drop an article by whether the headline in its address names the city, which Cayden judged unrepresentative. Their 2026-12-11 results stay in `docs/news/STRICTER_MATCH_TEST.md` for the record only. Neither is a candidate for a rerun.
- **Rule E is set aside.** The labeler never sees the article. It judges from the address's headline words, GDELT's topic tags and GDELT's place names. The tags and places come from GDELT reading the full text, but the yes or no would be the labeler's guess from that summary, not a reading of the article. For addresses with no words, which covers most non-Latin outlets, it would have tags and place names alone. That falls short of "judged from the whole article", so E is out of the pilot. It returns only if Cayden asks for it.
- **D1 and D2 stay candidates.** GDELT finds places and their positions in the full text, in every language it reads.

**Second check, for any filter (D1, D2, or any later rule), in the pilot and in any rerun.** The first check is unchanged: at least 85% of kept items are about the city (the news gate, not lowered). The second check measures what the filter throws away. It runs per city on the existing coded validation sample, which holds every item, kept or dropped, with the three coders' majority answers on about-city and category. Each item carries the validation draw's rake weights back to the full labeled sample (`validation.py`), so the shares below describe the city's labeled sample, not the draw.

1. **Dropped coverage.** Report the weighted share of dropped items that are about the city, and the weighted share of all about-city items the filter keeps (recall).
2. **Topic mix.** Compare the category mix (coders' majority category, the 8 issues plus governance and not-civic) of kept about-city items with the mix of all about-city items. Report the total variation distance and each category's difference in percentage points.
3. **Pass rule, fixed now.** A filter passes the second check for a city only if the total variation distance is 0.10 or less and no issue's share moves by more than 5 percentage points. A city that fails the second check publishes nothing from the filtered pile, whatever its 85% result. A city that fails either check publishes nothing from that pile, and no gate is lowered to change that.
4. Pooled across cities, the report also gives the same two figures, so a filter that skews every city the same small way is visible.

What this costs: nothing beyond the pilot's BigQuery join. The 110 coded cities' samples already carry the coders' about-city and category answers for the items each rule would keep or drop, so no new coding is needed. The three test cities use their test-run samples, joined to `extract_test`. Limits that will be stated with the results: the coded items are those whose pages could be read, and a city's sample is a few hundred items, so small categories move by chance. Those categories are flagged, and the thresholds are not loosened for them.


### 2026-12-12: Location-rule pilot, BigQuery part (Cayden approved $0.67, step capped at $1.00)

Cayden approved the pilot at 12:37 PM ET. It ran from the cloud through the BigQuery connector. The connector cannot set `maximum_bytes_billed`, so each query was dry-run first, and its bytes were checked against what was left of the $1.00 step budget before it ran. On-demand billing charges the bytes processed, and the dry run gives that figure exactly. Five queries billed $0.7176 in all (`logs/bigquery_costs.csv`). The all-cities flag query cost $0.69, against $0.66 priced, because it also reads each item's record id and date to choose one record per address.

- `och_v3_news.pilot_d_flags_all` and `pilot_d_flags_test` hold D1 and D2 for every sampled item (8,783,703 and 158,222 rows). Every item had at least one city mention, as the current filter requires.
- `docs/news/pilot_d_counts.csv`: the count checks (3 outlets every month, median 300 items) per city, for today's sample with dropped items removed, and for a rerun's draw estimated by refilling each outlet-month's cap from its kept articles. Of 172 cities, 113 pass the count checks now. On a rerun estimate, 109 would pass under D1 and 101 under D2.
- The first and second checks need the coders' answers, which are only on the Mac. `news pilot --tag all` and `--tag test` compute them there. The pilot module and its tests are `news/pilot.py` and `tests/test_news_pilot.py`.

## Break and security pass on the news results (2026-12-12)

A thread that did none of the news build tried to break the all-cities work before it merged. Both reports are in the pull request.

### 2026-12-12: What the break pass changed in the news coders, scoring and build

Each change has a test that failed first (`pipeline/tests/test_news.py`, under "break pass").

- **A coder run stops on any error that retrying cannot fix.** Only some billing replies stopped a run. A refused key, a missing permission or an unknown model (401, 403, 404), an empty balance reported as a 400, and a spend limit reported as a 429 were each retried six times and then split down to single items: 588 requests for 50 items in the test. The first such reply now ends the run and says why.
- **No wait inside a run is longer than 15 minutes.** A 429 whose `Retry-After` header asks for more than 15 minutes ends the run as a daily limit; before, only a delay in the reply's body did. Every other wait is capped at 15 minutes, the doubling between tries included, and a header that is not a plain number of seconds gets the default wait. "Retry in 500ms" is read as half a second, not 500 minutes.
- **`news score` scores a city only when all three coders have all of its items.** That is the 2026-12-11 decision, but the code left it to whoever typed the city list: rows a coder had not coded were dropped without a word, so a half-coded city could be scored, and could pass, on part of its sample. With `--cities` an unfinished city is now an error. Without it the city is left out and named.
- **`news score --cities` keeps the other cities' scores.** It used to rewrite the scores file with only the named cities, and a mistyped id wrote an empty file. An id that is not in the validation sample is now an error in `score` and in `code`.
- **The build carries a test city whole or not at all.** One decision per test city (scored in the test run, not in this run) picks its scores, counts, volume, panel and sample rows together. Before, three different conditions decided them, so test-run scores could be paired with all-run counts when `work/news/inputs_test/` was missing. The build stops before writing anything when a file the carry needs is missing.
- **The build changes the kept files together.** It builds in a staging folder and moves the files in once all of them and both reports exist, so a build that stops halfway leaves `inputs/news/` as it was.
- **`items_labeled` in `inputs/news/meta.json` counts the items behind the kept counts.** It was the pull's count, which includes London's all-run items; the kept counts for London are the test run's. The committed file holds the pull's figure (8,783,703; the kept counts sum to 8,776,997) until the next `news build`, which needs the working files on the Mac.
- Smaller ones: a reply of 100,000 nested brackets, a 200 reply that is not an object, and a messages-shape model that refuses a temperature setting no longer crash or loop. A coder run that ends on an error still logs what it spent. A half-written last line in a coder's output is dropped by the next run. `stopped_at_budget` is true only when the budget stopped the run.

On the same working folder, in the shape the 2026-12-11 build had (three test cities carried, none in the all-cities validation sample), the old and new build steps write the same files byte for byte, apart from `items_labeled`. That was checked on a small made-up folder, not on the real working files, which are only on the Mac.

### 2026-12-12: Area codes are GDELT's own labels (Ciudad Juárez checked)

`inputs/news/city_areas.json` gives Ciudad Juárez `MX15`, which is the State of México in the usual code list (Chihuahua is `MX06`). Checked against 34 of GDELT's public 15-minute files (76,606 records, 2020 to 2026, no BigQuery): GDELT files "Ciudad Juarez, México, Mexico" at 31.73, -106.48 under `MX15`, and all 66 Mexican places inside the city's radius carry that code. `MX15` is GDELT's label for the real Ciudad Juárez, the filter keeps the right items, and the city's result stands.

For 162 of the 172 labeled cities the stored code equals both the most common code in the radius and the code on the city's own-name entries in that sample. All seven publishing cities are among them. Seven cities had fewer than ten places in the sample and were not checked (Conakry, Lilongwe, Mar del Plata, Mogadishu, Monrovia, São Luís, Yaoundé). Two real mismatches, neither of them publishing: Sharjah's area is Dubai's (`AE03`; 249 of 271 places in its radius are Dubai's and its own `AE06` entries are excluded), and Kyiv is split between two spellings with different codes (`UP00` "Kiev" is kept, `UP12` "Kyiv" is excluded). Fixing either changes which items are pulled, so it belongs with the rerun decision and is not changed here.

### 2026-12-12: What the break pass changed in the location-rule pilot

The same thread tried to break the pilot (`news pilot`, `news/pilot.py`, the five statements in `docs/news/pilot_d.sql`) before it merged. Rules D1 and D2, the 85% first check and the second check's limits (0.10 and 5 points) are as written on 2026-12-12 and were not touched. No gate moved. Each change below has a test that failed first.

- **The count checks are computed by the pipeline, not by hand-run SQL.** The `counts` statement estimated a rerun's draw per outlet and month. For a month with fewer than 20 sampled items it used the outlet's kept share over all months. But the smallest cap in either pull is 59, so such a month was sampled whole (checked on the kept counts: in all 109,363 outlet-months of the all-cities pull the sample is the smaller of the cap and what was available), and its count under a rule is known. The estimate replaced about 5,100 known counts with guesses, in both directions: in ten city and rule pairs a rerun figure was below what the sample already holds, and in thirteen the fewest-outlets figure was above the sample's, which cannot happen, because an outlet has items in a rerun month only if it has kept items in the sample. None of these changed a pass or a fail in the committed file, but Indianapolis under D1 misses the median by 2 items (298 against 300), so a corrected figure could. `pilot.count_checks` now does it with the gate's own functions on the Mac's files (labeled items, the flag file, the pull's monthly counts and caps): a month sampled whole keeps its exact count, and a capped month gets the kept share of its sample applied to all its articles, capped again and never below what the sample holds. `news pilot` writes its cities' rows of `docs/news/pilot_d_counts.csv`. The SQL statement stays in `pilot_d.sql` as the record of what was billed. Correcting it in BigQuery would have cost about one cent of Cayden's money; this way costs nothing.
- **The three test cities' count rows come from the test run.** Their kept results do (decision of 2026-12-11), and London's test-run panel and cap differ from the all-cities pull's. An all-cities pilot run leaves those rows to the test run, so the order of the two runs does not matter. The caps and months are read from the pull's own record (`work/news/sample_{tag}.json`), not from today's panel.
- **The pooled figures and the stated limits are in the report.** Point 4 of the second check asks for the two figures pooled across cities, and the entry of 2026-12-12 says the limits will be stated with the results. Neither was in `pilot_d_summary.md`. The results now keep each city's weights so cities can be pooled by their labeled items, and the summary ends with how to read it: "All three" is not a count of cities that would publish (kappa and the stable-panel check still apply; Changsha passes all three with no filter and publishes nothing), the coded sample is the readable pages, and the count checks are an estimate.
- **Small categories are flagged.** A category with fewer than 10 about-city items in a city's coded sample is listed for that city, and the summary counts the cities whose second check fails only on such categories. The number 10 was picked in this pass, after the results. It changes no pass or fail and loosens nothing.
- **A city is measured only when all three coders have all of its items**, as in `news score`. The pilot used to measure whatever part was coded. An unfinished city is left out and named.
- **Every input is checked before anything is written.** A coded or labeled item without a flag row stops the run (it used to count as dropped by both rules). Flag values spelled "true" and "false" are read; any other spelling stops the run (it used to read as "not kept" for every item). A flag table where D2 is not "at least two in-city mentions and at least half of the city-level mentions", or where D1 is set without an in-city mention, stops the run. A flag download that stops halfway leaves no file (it used to leave a part that passed for the whole table).
- **The summary says what the flag tables hold**: items, items each rule keeps, items no GDELT record matched, and items whose record has no in-city mention.

What the statements do that the rules' wording leaves open, recorded here and not changed: when two mentions share the smallest offset and one is in the city, D1 counts the item as kept, and a mention without an offset sorts last. The pilot reads one GDELT record per address, the earliest by date and record id among records with any city-level mention. Today's filter keeps an address on its earliest record that names the city. Where an earlier record of the same address does not name the city, the pilot reads that one and both rules drop the item. The flag tally in the summary gives the size of that group once the step is rerun.

The budget: the connector cannot set `maximum_bytes_billed`, so the $1.00 for the step was kept by hand (a dry run before each query), not by code. Seven billed queries are logged, $0.7178 in all, under the cap and above the $0.67 first priced. `get_job` confirms the billed bytes of the two table-building jobs. The five small ones cannot be read that way and rest on the log. The break pass ran no billed query.

The Mac ran `news pilot --tag all` and `--tag test` on the fixed step the same day, and both result files, the counts file and the summary were regenerated. The two summary tables are as first reported (8, 19 and 46 on the first check; 109, 98 and 43 on the second), both flag tallies that must be zero are zero, and no city changes pass or fail on a count check.

**After the panel review merged (same day).** Those files describe the panels as they stood before the review took wrong-place outlets out ("Wrong-place outlets come out of the news panels", above), so some of the cities they count rest on panels that have since changed; that entry says how many stand. With the review in, the pilot reads only items of outlets still in a panel and stops until `news prune` has run, like score and build. The files are regenerated again on the Mac after the rescore of the held cities. The record of the statements as run (`pilot_d.sql`) is kept as it is: its per-city caps were computed on the panels of that moment, and the test that ties them to the committed files now takes a city's panel then as its panel today plus the outlets the review excludes.

### 2026-12-12: What the break pass changed in news for every passing city

The same thread, which built none of it, went over the change that shows news in every passing city (the section below) before it merged. Each change has a test that failed first (`pipeline/tests/test_news_assemble.py`, `site/tests/news.spec.ts`). No gate moved and no city's result changed: the built data are byte for byte what they were.

- **A build takes away the files it no longer makes.** The decision below says a city's news files, and a news-only city's row and pages, go when its news stops passing or goes stale. The build stopped making them but never deleted anything, so the old files stayed in the folder: a series kept past its gate, in a folder that no longer matched its own manifest. The monthly refresh validates what it builds, so it would have failed on the first month any city's news went, the data pull request would not have merged, and nothing stale could have been hidden. With no new months of news that month is March 2027. The write step now removes each file that the last build wrote and this build did not make, and the build command names them. What the last build wrote is read from the folder's own `manifest.json`, and only paths of a kind the contract knows are taken from it, so a damaged or hand-edited manifest cannot name a file anywhere else. A file no build wrote is not the build's to delete, whatever its name, and is left for the validator to report (the first version of this step deleted anything in the folder with a data file's name; the security pass asked for the narrower rule). The manifest is that record, so it is replaced last and in one step. Checked by building as of March 2027 over today's folder: 18 files go, the folder matches the contract, and the site builds from it (1,316 pages, every number traced). A write stopped at any point before the manifest leaves the old manifest in place and a folder the validator rejects; running it again repairs it. A folder with no manifest, or one that cannot be read, has nothing removed, and the validator names what is left over.
- **A kept pull that is not whole stops the build.** A counts or volume file that was created and never filled reads as a good file with no rows. Every city then fails its gate and, with the change above, the build would quietly take all news away. The pull only lists a city as labeled when it has counts, so a labeled city with no rows in either file now stops the build with the file's name. A missing file, or one cut off in the middle, already stopped it.
- **A value that cannot be a share never reaches the gate.** The gate asks whether the share of stories about the city is at least 85%. A share of 1.7 in the scores file passed it and published the city. The scores are computed, so this takes a damaged or hand-edited file, but the cost of being wrong is a city published without passing. A share that is not a number between 0 and 1 now stops the build. The gate and its 85% are untouched.
- **A city is one city.** A city listed twice in the pull's record was counted twice in the figures the limits page quotes and given two rows. Each city is now read once, and the validator reports a city with two rows.
- **The status page calls failed news hidden.** The grid marked every voice that is not shown as "Check still open" until all gates are frozen. The news checks are final already, and every other page says so, so 56 cities' news read as still open when it is hidden for good. News that failed now has its own mark, "Hidden: a check failed", and the key lists the marks the grid uses. When the rest of the gates are frozen every failed voice takes that mark and "Check still open" leaves the key. This adds one entry to the key, which the design review should see.
- **A page that draws nothing does not promise figures.** The issue page of a news-only city whose line is hidden is one sentence saying so, but its description (what a search result or a shared link shows) said "how much of the local news was about it, month by month". It now says the news about it is not shown.
- One rule in an existing test was wrong and would have failed a later refresh on a fair result: a city with a row can pass the gate and keep no issue, so a row without a news file is not always a failed gate. Changsha is in that position today and has no row.

Left as they are, and told to Cayden as open items: an empty but well-formed scores file publishes nothing and says so nowhere but the refresh's list of what was hidden; a city with a row that passes the gate and keeps no issue would read "No news figures for this city yet"; Genoa and Vilnius, whose samples one model has not finished, are listed in `status.json` as failing the about-the-city check and so read as hidden by a failed check; and once news is past its update, a test city's issue page says the voice "has not passed the publishing checks" where the status page says it is past its expected update.

## News in every passing city (2026-12-12)

Cayden's instruction of 2026-12-12: news shows in every city that passes today's gates, with news-only city pages where news is the only voice; a city whose news failed gets one plain line saying its coverage did not pass the about-the-city check, linking to the limits page, which gives the cause in two or three sentences. No gate moved and no result changed. This thread spent nothing: no BigQuery, no model calls.

### 2026-12-12: The set of cities comes from the gate results

The data build wrote news for the three test cities only, from a fixed list. It now reads every city the pull labeled and keeps news where the city passes the whole news gate with at least one issue kept. Seven cities today: New York and San Antonio, which have official figures too, and Ciudad Juárez, Lviv, Saint Petersburg, Tunis and Tyumen, where news is the only voice. No list of those names exists in the pipeline, the site or the tests. If a later check changes a city's result, the next build follows it.

### 2026-12-12: A news pull that failed its gate leaves no series in `v3/data/`

Reason: the folder is public and downloadable, and Cayden's rule is that nothing publishes from a pile that fails. A hidden series in a public file is still out. For a failing city the folder keeps the gate as measured (`voices.news.gate` in `cities.json`) and a line in `status.json`, which is what the note needs and no more. The validator fails a build that keeps a news file for such a city. Hong Kong and London are left as they were: they are the test cities, their files are the test run's record that the method pages cite, and removing them is not part of this change.

A city whose only voice is news has a row, and so pages, only while that news is published. If it goes stale or stops passing, the row goes on the next build. Tested on a made-up pull.

### 2026-12-12: The site treats the news checks as final

`gates.news.frozen` has been true since 2026-12-08, but the site read only the top-level `gates_frozen`, which stays false until launch. So a news line that failed a frozen check was still drawn with "check still open". The site now hides a news line that is not published and gives the reason; official, search and alignment stay in preview as before. Without this, a failing city's note would sit beside a drawn line.

One thing changes on pages that were already reviewed: New York loses its news line on Safety, Environment, Health and Education, which fail the steady-outlets check (the line from every outlet and the line from the outlets present in 90% of months disagree). Each said "Not shown. The line depends too much on which outlets published in a given month." until the design review (reworded the same day, see "After the design review" below). New York still draws news on Economy, Housing, Transport and Governance. The Methods pages now describe that check; it was in force in the data and the pages had not said so.

### 2026-12-12: The news-only city page is the same page with one voice

Same head, score, staves, colophon and issue pages as every other city, reviewed at 8 on 2026-12-09. What differs follows from there being one line:

- **Head.** The line drawn under the name is the issue with the largest share of local stories over the latest twelve months, among the issues whose news is shown (first in the issue order on a tie). A city with official data keeps the old rule. The words under it say "This line is transport: local news."
- **Score.** It starts at the first news month (January 2020), not 2015, so the page is not two-thirds empty.
- **Staves and issue pages.** An issue with a news line leads with the news figure, in the same place and size as an official figure: "4.7% of local stories were about transport in the year to November 2026, down from 5.5% the year before." It is the 12-month average, the same measure as the line. The title is "Transport in the news", so nobody reads the page as how transport is doing. The key says so too: "It says how much was covered, not how the city is doing."
- **An issue with no news line** is one sentence with the cause and a way back, and nothing else on the screen. A first version showed the empty Attention and Sources blocks and failed the first-screen count.
- **No "Preview" line** on a page whose only voice is news, because the news checks are final.

### 2026-12-12: The note for a city whose news failed, and who gets it

"Not shown. Paris’s news coverage did not pass the about-the-city check. Why that happens." It sits where the page already says what each voice covers, in place of "No news figures for this city yet", and on the issue pages' sources line. The link goes to `/limits/#about-the-city`.

41 cities carry it: every city with a row whose sample was read and came out under 85%, Hong Kong and London among them. 15 more cities failed the news gate without that being measured (13 missed a count check, so no sample was drawn; Genoa and Vilnius wait for the third model). They keep "No news or search figures for this city yet", because the note would claim something nobody measured. (Changed later the same day for the 13 that missed a count check: see the last entry of this section.)

### 2026-12-12: The cause on the limits page

One list item, three sentences: news is shown for a city only where at least 85% of a checked sample of its stories is about the city, and 8 of the 109 cities checked reached that; a story is collected when the news record places any location from it inside the city, so a passing mention is enough; it is worst in capitals and business centres, where most of the stories collected come from outlets that cover the whole country. The three figures are traced to `methods.json` (the gate value and two counts in the new `news_pull` block), and the counts are recomputed from the gates on every build.

The text keeps to what `news/ABOUT_CITY_DIAGNOSIS.md` measured. Two things in a first draft went past it and were taken out. "Most cities have no news line, because their coverage did not pass the about-the-city check" was true of the cities checked, not of the cities on the site: 41 of 112 carry the note, and 49 have no labeled news at all. And "their coverage of the whole country is placed in it" says what the stories that are not about the city are about, which the diagnosis lists as not measured.

The page says nothing about a fix, a rerun or the rules that were tried or priced. None of that is decided, and a test fails if those words appear.

### 2026-12-12: A city with no publisher sections does not say its labels were checked against them

Found while reading the Tunis pages. The "How we know" text on every issue page said the labels were "checked by three independent models and against publishers' own sections". That second check compares a label with the section a story's address names. In Ciudad Juárez and Tunis no address names one (`reference_sections.n_with_section` is 0 in both validation files), so nothing was compared there and the sentence was not true for those two cities. The same words were in each validation file's note, which the technical methods page prints, and in the news files' provenance note.

Now the page says the check was made only where at least one story was matched, and otherwise says: "The labels are usually also checked against publishers' own sections, but no story here could be matched to one." The validation note is written the same way by the build, and the provenance note says "where an address names one". A test failed first on the old data. No figure and no gate result changed; 18 data files changed in their notes only.

The pages give no sample size and say nothing of language groups. Tunis publishes with an English-language group scored on 170 items, and the gates set no minimum (an open item from the break pass, for Cayden). Nothing on the Tunis pages words that group as well sampled. The agreement figure on an issue page is the one for the city's largest language sample, as on every other city's pages.

### 2026-12-12: A reading keeps its place when its control appears

Lighthouse is not run on a news-only page in CI, so it was run once by hand on `/tunis/`, `/tunis/governance/`, `/lviv/economy/`, `/paris/` and `/limits/`. `/tunis/governance/` failed the layout-shift budget (0.065 against 0.05). The cause was not in the new page: the "How we know" control at the end of a reading is hidden until the script shows it, and when it appeared the sentence wrapped again and the block, which sits on the bottom of the head, grew upward. Every issue page did the same; on the pages in CI's list the jump scored under the budget (0.005 on `/new-york/housing/`).

The control now keeps its place in the line from the first layout when script is on (`.js .turn__go[hidden]` is laid out and invisible), so the sentence is wrapped once. Without script it is still not there. A test hides the control again and checks that no line of the sentence moves, on a news-only issue page and on an issue page with all three voices, at four window sizes; it failed on all eight before the change. After it, the same hand run passes on all five pages.

### 2026-12-12: Smaller ones

- `status.json` lists news for every city with a row whose news was pulled, so the status page shows a failed city's news as hidden with the check named, not as "no figures".
- San Antonio has official figures and published news, so two of its pairs (Safety and Economy) pass the alignment gate and the alignment page lists it. Both read "too uncertain". The adjusted p-values of 60 of the other 75 pairs move by at most 0.01, because two more pairs are in the family; no band changed and no gap is flagged. San Antonio's Safety page describes one stretch where the lines parted (February to December 2024), in the words and with the chance note that Thread 8, part 11 set for every such stretch.
- The official coverage table leaves out a city that has no official file.
- Contract 1.6. Nothing was renamed or removed (`DATA_CONTRACT.md`).
- Tests read the sets of cities from the data: every news-only city, every city that carries the note and every city that must not carry it are checked, whichever cities those are.

### 2026-12-12: After the design review of the news pages

The review (`REVIEW.md` in the project files, news-only page 7.8, the note 7.8 to 7.9, bar 8) found nothing wrong with the layout and five things in what the pages say. One of them, Saint Petersburg's outlet list, is a data question and is with the news thread: its result will reach the site through the gate results, with no page change, so no page states a count of cities. The rest are answered here.

- **The steady-outlets sentence says what the check found.** It was "The line depends too much on which outlets published in a given month." The check compares the published line with the same line from the outlets present in 90% of months, and fails an issue when the two correlate under 0.8 or call the latest year's change differently. On 11 of the 20 pages that carried the sentence the two lines correlate at 0.8 or more (New York health 0.998) and fail on the latest year alone, so "depends too much" told the reader the line was erratic when it is nearly the same line. It now reads "The line does not read the same when only the outlets present in nearly every month are counted.", the Methods page's wording, which is true of all 20.
- **"How we know" beside that sentence describes that check.** It described how stories are labelled and gave the label agreement, which answers a question the reader did not ask. It now says the line is drawn twice, what the two versions have to agree on, and what was found for this issue: the stored correlation beside the mark it is compared with, and whether the two say the same about the latest year. A line hidden because its labels did not reach the agreement mark keeps the labelling paragraph, because there that is the answer. The button back reads "Back" where there is no figure to go back to.
- **A figure beside its mark keeps enough decimal places to stay on its own side of it** (`placesBeside` in `lib/format.ts`). At two places 0.7987 would be printed as 0.80 beside "we ask for 0.8", and 0.9984 as 1.00. No page prints the first case today; the rule is tested so it holds when one does.
- **A page that shows nothing links to where its check is described.** The one sentence now ends "How news is checked." and goes to the news paragraph of the Methods page (`/methods/#news-checks`; the three paragraphs there have anchors now). The page still has one block of text.
- **The city page names the check.** "No line here for ...: news about them did not pass a check in Tunis. Each page says which." sent the reader to five pages for one sentence. The key now lists the issues by the check that hid them: "No line here for safety, economy, housing, environment and cost of living: the labels for them did not pass our agreement check." Where two checks are involved (Lviv) there are two sentences. "Each page says which." stays only for a cause the city page has no words for.
- **Every voice has its own entry under "What each voice covers".** On the 41 pages with the note, "No search figures for this city yet." followed the News entry with no label and no gap, and read as its last line. The same loose line sat under Official on every official-only page and under News on the news-only pages. Each of the three voices is now an entry with its mark on every city page: what it covers, or that there are no figures from it yet. This changes the wording on pages reviewed earlier: "No news or search figures for this city yet." is now two entries. On an issue page the search line is a paragraph of its own.
- **Status: a check that has not been run is not a failed check.** The break pass gave failed news its own mark ("Hidden: a check failed"). Two cities, Genoa and Vilnius, have not failed anything: their about-the-city check waits for the third model. News is marked "Check still open" where every check it has not passed has nothing measured, and hidden otherwise. The key lists exactly the marks the grid uses.
- **Two small things the review suggested.** The key of a news-only page says each line starts late in its first year (the score begins in January 2020 and a twelve-month average has no point before the year is nearly over). The words a link lands on in running text are marked while they are the target (the limits paragraph the note links to, and the Methods paragraph a bare page links to).
- **Left as they are, and why.** 13 cities failed a counted news check and still say there are no news figures "yet": Cayden asked for the note on the about-the-city failures only. Search still lists every issue page of a city, including those that show nothing: that is how it works for every city, not only these. "About these figures" uses two of its three columns on a news-only page. The points for whoever owns the news data (two fan sites among San Antonio's outlets, "local" for national titles in Tunis and Ciudad Juárez, two last-month jumps, the outlet count giving the size of the list) are not page decisions and are with the coordinator.

### 2026-12-12: Sample sizes in "How we know", and a line for news that failed a counted check

Three changes after the reviewer's rescore (`RESCORE.md` in the project files: the note 8.0, the news-only page 8.0 once Saint Petersburg's outlet list is fixed in the data). No data file and no gate changed.

- **"How we know" states the sample behind each language group** (Cayden, 12 December 2026: Tunis stays published, no gate changes after the freeze, and its "How we know" states the sample size behind each language group). It is done from the data for every city that shows news, not for Tunis alone, so the wording stays true as the cities change. Tunis now reads: "The models checked 518 stories here: 300 in French, 170 in English and 48 in other languages. Agreement is worked out for French and English separately, and the lower for this issue is 0.63 on a scale where one is full agreement. Other languages have too few stories in the city’s news to decide." A city checked in one language reads "The models checked 298 stories here, all in English." The counts are `sample.n_items` and `consistency.by_language.<language>.n_items` in `validation/<city>.json`, traced like every other figure. The page gives the counts and does not call a sample large or small. The gates set no smallest sample for a language group and none is added after the freeze.
- **How the groups are worded.** A language decides only where the city has at least 3,000 labeled stories in it (`min_language_items` in `news.yml`); the rest are pooled as "other languages", and the figure printed for an issue is the lowest across the deciding languages, which is how the gate reads it. The page says which languages decide and that the others have too few stories in the city's news to decide, which is about the labeled pool and not the checked sample. Language names come from the runtime's own list (`Intl.DisplayNames`, in English), so the site keeps no list of languages; a code with no name there is printed as the code. The breakdown is printed only where the groups add up to the sample, so a page never gives part of one.
- **A page that shows nothing has one link** (the reviewer's optional point). The sentence ends "How news is checked." and no longer adds "Back to Lviv": the breadcrumb two lines above is the same link.
- **News that failed a counted check says so on the city's own pages** (the coordinator's call under the autonomy rule, after the rescore; it replaces "13 cities ... still say there are no news figures yet" in the entry above). 13 cities failed a counted news check, so no sample was drawn: too few outlets in some month, too few stories in a typical month, or both. The status page marks their news "Hidden: a check failed" while their own page said "No news figures for this city yet.", as if nothing had been collected. The News entry under "What each voice covers", and the sources line on their issue pages, now reads "Not shown. Too few local outlets were present in some months. How news is checked.", "Not shown. Too few stories were collected in a typical month. How news is checked.", or both joined. The link goes to the news paragraph of the Methods page.
- **Why those words.** They are read from the gate results in `cities.json` (the `outlets` and `items` checks that failed on a measured result) and follow the Methods page's own ("local outlets present every month", "a median of ... stories a month"). "In some months" because the outlets check fails when any month falls short: Las Vegas missed it in two. "In a typical month" is the median. The line gives no figure; the marks are on the page it links to. A failed check the page has no words for is said as "did not pass one of our checks", so the two pages cannot disagree when a check is added. Genoa and Vilnius keep "No news figures for this city yet.": nothing has failed there, and the status page says "Check still open". A test compares the status page's hidden mark with the News entry of every city page.

### 2026-12-13: A panel's name says how many of its outlets rarely cover the issues

- **What.** A city's news panel used to be named only by its size ("14 local outlets"). The number audit (F3) found that seven of Melbourne's 14 outlets are music, arts and sports media whose stories fall almost entirely outside the nine issues, so "local outlets" oversold the panel. The name now adds how many outlets have at least 90% of their labeled stories outside the nine issues: Melbourne reads "14 local outlets, 7 of which rarely cover any of the nine issues", London "13 local outlets, 1 of which rarely covers any of the nine issues". No other city has one.
- **Why this way.** The count is computed by the build from the label counts already kept in `inputs/news/counts.csv.gz`, the same for every city, so it stays true as panels change and the page makes no hand judgement about which outlets are "music" or "arts". The 90% line (`ISSUE_POOR_SHARE` in `news/build.py`) is used only for this wording. No share, gate, panel or published figure changes. Whether such outlets should stay in panels is a method question for the January pilot (`v3/docs/news/JANUARY_PLAN.md`).

### 2026-12-13: What the break pass changed in the panel's name

The count in the name was worked out a second way from `inputs/news/counts.csv.gz` for the nine committed news files: Melbourne 7 of 14 (beat.com.au, sen.com.au, rrr.org.au, rsn.net.au, themusic.com.au, noise11.com, artshub.com.au, 93.9% to 99.2%), London 1 of 13 (londonist.com, 91.5%), no other city. Nearest outlets below the line: joy.org.au in Melbourne at 85.1% and theirishworld.com in London at 81.2%. No panel outlet in those files has fewer than 200 labeled stories. Three things changed.

- **The number of issues in the name is worked out.** The name ended "any of the nine issues" whatever issues the build was given. It now writes the number of issues the build tracks for news, in words, as the site writes its own small counts. Today's files are unchanged.
- **The test on the committed files recomputes.** It read Melbourne's name as typed, "14 ... 7", so a refresh that changed Melbourne's counts would have failed it. It now works the count out from the kept counts for every committed news file.
- **A name given no issues says nothing about them.** The function was then run on made-up panels: an empty panel, a panel with no counts, an outlet with no stories, an outlet that is not on the panel, a share of exactly 90% (named) and of 89.9% (not named), an outlet that is off the issues in one month and not overall (not named), thirteen issues ("13 issues"), and no issues at all. With no issues the name ended "rarely covers any of the no issues", wording the break pass's own change had made possible. It is now the plain name. The build always passes the issues it tracks for news, so no file changes.

The site test that matches the stave's side line failed on the longer name for Melbourne; the news thread widened it. On a 320 px phone the name wraps to three lines inside the stave and nothing overflows.

Still open:

- An outlet counts as rarely covering the issues at 90% of its labeled stories, with no minimum number of stories. Every outlet in today's files has thousands. A panel outlet with a handful of labeled stories would be named on very little.
- "1 local outlets" is what a one-outlet panel would be called, and "1 local outlets, 1 of which rarely covers ..." if that outlet is off the issues. The wording is older than this change. No committed file has such a panel, and news cannot publish with fewer than three outlets in every month.
- An empty panel is named "0 local outlets". No committed file has one.

## Launch fixes: search page review and audit wording (2026-12-13)

From the design review of the search pages (`/mnt/project-files/art-direction/search-pages/REVIEW.md`, shared project files) and the number audit at `c27b076e` (draft PR 63). Wording and templates only: no gate, figure or method changed.

### 2026-12-13: A news check that has not been run reads "Not shown: a check not yet run"
Genoa, Islamabad and Vilnius have no measured about-the-city share (the third checking model has not run on them), so the gate has nothing to hide them by, and Status called them "Check still open", which the launch checklist forbids after the freeze. Status now gives them a state of their own, "Not shown: a check not yet run", in the key and the grid, before and after the freeze. Nothing failed, nothing passed, nothing is drawn. If the third model runs later, each city moves to its real state with no site change. This was the coordinator's call under the autonomy rule; Cayden can reverse it.

### 2026-12-13: Lines that promised three voices now say each shows where it passes its checks
The front door's description and hint, the story's last step, Methods, About and every issue page's description named all three voices, while news is shown in 7 of 125 cities. Each now says a voice is shown only where it passes its checks, and an issue page's description names only the voices that page draws. The front door's headline key is unchanged: it is the signed-off design and names the three voices as a legend; the hint under it now says a city opens on the voices that pass their checks there.

### 2026-12-13: How the checks were set, said as it happened
"Checks written down before any city was scored" is replaced by: the checks are public and the same for every city, were set on three test cities before any other city was run, and every change since is recorded with its reason (this file).

### 2026-12-13: The 85% line says it is a weighted estimate
The about-the-city share is weighted to the city's mix of outlets, so a plain count of the public sample can read lower (San Antonio 81.9% against 86.6%). Methods, Limits and the technical table say "estimated from a checked sample weighted to the city's mix of outlets".

### 2026-12-13: San Antonio and Melbourne publish, and their pages say what the check did not cover
The about-the-city sample has no story from kens5.com (San Antonio) or from the Herald Sun, drive.com.au, themusic.com.au and artshub.com.au (Melbourne): the news thread drew them, but none of their pages could be read (0 of 66, 56, 46, 29 and 36), so a top-up cannot fix it. These outlets supply about a quarter of each city's labeled stories (25.2% and 24.1%, news thread's figures). Both cities publish under the gate as coded. Every page that describes the check now names the panel outlets with no story in the sample (read from the validation file's `sample.by_outlet`, so any city in the same position says it too), and Limits says the check reads only pages that could be fetched. This was the coordinator's call under the autonomy rule; Cayden can reverse it. The uncovered share is not printed: it is not in a data file.

### 2026-12-13: Smaller wording
- Limits: the labeler sentence is written out as sentences (it embedded a field description); "averages several downloads" is "at least two"; the second form of the search measure is said to be missing for some readings, not all; a month's news share averages outlets with equal weight, so an outlet with one or two stories can move it; the search terms were drafted with a language model and not yet checked by a speaker of each language (also beside the terms on each issue page).
- About: the paragraph that said the site describes gaps now says it marks stretches where lines parted, and that chance alone can make one.
- An official series that exists but is late (or fails a check once frozen) is said to exist: issue pages, the score's coda and the city page's "What each voice covers" no longer say "no official figures yet" or "Official statistics for …" when none is drawn.
- Status lists the cities that have no page once the gates are frozen, with their late series, and `status.json`'s note no longer says the gates are not frozen once they are.
- "Slightly" in a sentence is read off the figures as rounded on the page, the same as the question page's answer.

### 2026-12-13: What the break pass changed in the launch fixes

The fixes were built with the gates open and in a freeze rehearsal (top-level `frozen: true`, data and site rebuilt). Every issue page's title and description was compared with the voices the data files say are shown (1,179 pages with the gates open, 1,125 frozen; none differed), and every sentence the fixes add or change was read against the data in both states. Four things changed, each with a failing test first.

- **The front door's story counts the staves its city's page draws.** The last step said "Nine staves like this one ... make New York's score", counted from the issue list. Once the gates are frozen New York's Education series fails its check and no voice draws that issue, so New York's page has eight staves. The story still said nine and drew an empty ninth row. It now builds its rows as the city page does: an issue with no line takes no row.
- **A Governance page promises no official figure.** 47 Governance pages already said "No official figures for governance in ... yet", and the fixes added London's. Governance has no official measure in any city (`config/issues.yml`). Those pages now say "No official measure. This issue is followed through attention only, and neither news nor searches about it are shown for" the city.
- **Outlets with no story in the checked sample are named for that, with no cause.** The pages said none of the outlet's pages "could be read". The validation file holds each outlet's count in the sample and not the reason for a zero, and the draw takes candidates in a seeded order, so a zero does not prove that every page was unreadable. The news thread measured the cause for kens5.com and the four Melbourne outlets. Nobody measured it for takungpao.com.hk, and the same sentence was printed on Hong Kong's pages. The pages now say "That sample holds no story from ...", and Limits says the check reads only pages that could be fetched, so the sample can hold no story from an outlet. On the two city pages the sentence ran on from "6 local outlets" with no full stop; it is now a sentence of its own.
- **Two of the fixes' own tests held only with the gates open.** They chose their page by whether an official file exists. After the freeze Adana's series are all late, so its issue page is the one-sentence page of a city with no official figures, and Hong Kong's Safety page is the plain page, which does not speak of searches. Both tests would have failed on the commit that freezes the gates. They now read `status.json` and pass in both states.

The longer "How we know" was measured on a 320 by 568 phone: Melbourne's is 14 lines and fits one screen with its two links (the same length as Tunis's, the known limit for a page voiced by news alone), San Antonio's is 16 lines and Hong Kong's 17 inside the Attention block, each on one screen.

Still open:

- An issue page that draws one voice, or none in a city with no official figures, does not mention an official series that exists and is late. The city page and Status do. After the freeze that is ten one-sentence pages (Antalya's Safety is one) and the search-only pages of cities such as Chicago.
- "Every official series for the city is past its expected update" is said when any hidden series is late. No city today has a late series and a failed one with none shown. If a refresh makes one, the sentence is wrong for the failed series.
- London's city page lists "Search: Google searches in England" under what each voice covers, while its search is not shown. These fixes did not touch it.
- Whether takungpao.com.hk's pages could be read was not measured here; the pages no longer say.

### 2026-12-13: The design rescore's fixes, and what the break pass changed in them

The design rescore of the launch fixes found the longer last step of the front door's story pushing "Choose a city" onto the small score's year labels, and asked for six smaller things. The fixes: the last step is two short sentences ("Nine staves like this one make New York's score. Most cities have fewer, each with only the voices that passed."), an issue page where both voices are hidden gives both causes in one paragraph with one link, a city page's key names searches where search is drawn, a plain issue page keeps the first screen to itself, a page voiced by one voice says why the other is not shown where it was collected, a city whose search was collected and hidden says why once the gates are frozen (London for its area, Riga because every set read zero too often), and the alignment page lists its cities A to Z.

The break pass read every sentence the fixes add or remove, in both gate states, against the data. Riga's nine search sets all read zero in 43% to 78% of months, so "every set" holds; 124 of 131 cities draw fewer staves than New York with the gates open and 80 of 125 once frozen, so "most" holds. Two things changed.

- **The story's fallback sentence.** Where not most cities have fewer staves, the step said "Other cities have as many or fewer". That is false whenever a city has more, and once the gates are frozen five cities draw nine staves to New York's eight. It is not said today, and a refresh that changes which city the story shows could reach it. The choice is now `stavesElsewhere` in `lib/words.ts`, with a third answer ("Other cities have more or fewer"), and a test counts the staves on every city page and checks the front door's sentence against them. The front door is the same page, byte for byte.
- **The type check.** CI stopped on the new both-hidden test (a paragraph the compiler could not see was there). The test reads it safely.

Measured, both gate states: "Choose a city" clears the year labels by 27, 37, 47, 55 and 63 px at 390x660, 1100x600, 1366x657, 390x745 and 1280x720. The five one-voice card backs that gained a paragraph fit one screen at 320x568, 390x660 and 1100x600 (the tallest, Saint Petersburg's transport, is 369 px at 320 wide). The full-height head is now on 413 issue pages (507 once frozen); the longest, Saint Petersburg's safety, ends at 504 of 568 px on a 320 px phone with the footer off the first screen.

Still open:

- **A 320 px phone.** At 320x568 "Choose a city" overlaps the year labels' row by 3 px (its underline touches "2015"), and at 360x640 it clears by 21 px. Before the launch fixes it cleared by 20 px and 44 px. The design reviewer has the measurements and pictures; the layout was not changed here.
- The paragraph for two hidden voices puts each cause after "For news," and "For searches," with its first letter lowered. All six cause sentences begin with a common word today. A seventh that began with a name would be lowered wrongly.
- No test covers the full-height head on plain pages or the A to Z order of the alignment list. Both were checked on the built pages.

### 2026-12-13: The front door story on small phones, and what the break pass changed

The design recheck of the launch fixes asked for 24 px or more between "Choose a city" and the small score's year labels at 320x568 and 360x640 as well. The fix (search thread): the link's paragraph sits closer under the last words, and under 23rem the story's words are 16 px and their row takes 36svh instead of 33svh. Gaps 26 and 52 px there; the larger sizes gain 8 px.

The break pass measured every story step at 22 window sizes, with v3 beside it. The fix was better than v3 at every size, but it keys on width and the gap depends on height. A phone wider than 23rem with a short window kept the tight layout: an iPhone SE in Safari with its bars shown (375x548) cleared the labels by 1 px, 375x600 by 15 px, and a small Android phone in Chrome (360x560) by 23 px. On a short window the words' row is held at its 11.5rem minimum, so the fraction of the window does not help.

What changed: the 16 px words and the 36svh row now apply on any phone up to 30rem wide whose window is at most 40rem tall, as well as under 23rem, and the row's minimum there is 12.75rem (36svh of 568 px), so the words never get less room than on the 320x568 phone the design was checked at. Gaps are now 26 px or more at every size measured, from 320x480 to 1366x657 and in landscape; the sizes the design recheck measured are unchanged (26, 52, 35, 63, 45, 55, 71 px). The gap test covers 375x548, 360x560, 375x600 and 414x640 as well.

Not checked: a real phone, Safari's own engine (svh with its bars hidden and shown), and Lighthouse on the front door.

### 2026-12-13: A page whose official series could not be collected, with nothing drawn, is the plain page

The design rescore for launch (`art-direction/launch/RESCORE.md`) found `/london/health/` over the first-screen limit: ten blocks at 390 by 660 by the page tests' count, five allowed. Its official series could not be collected (NHS England's pages answer scripted requests with a browser challenge), and news and search are both hidden by a check, so it drew nothing. It still had the full head, an Attention section with two label-and-sentence pairs, and a Sources section. Every other page with nothing shown is the plain page.

Such a page is now the plain page: named for the issue ("Health", not the series that was never built), one paragraph that says there is no official figure because the source could not be collected and gives each hidden voice's cause, and one link, to how the voices are checked (to Back to the city when the city has no attention voice for the issue). No Attention or Sources section. Five blocks at 390 by 660 and at 320 by 568, gates open and frozen. A page whose series could not be collected but which draws a voice is unchanged: it keeps the series' name and its "How we know".

The pages come from the data: any official file whose series holds no figure. Today that is London's health alone, in both gate states; no other page changes.

What the page no longer says: the stored reason the series was not collected (the browser challenge), which was on the back of its "How we know". The paragraph says the source could not be collected. The search cause names the area, as the city's other pages do: "the search figures available here cover England, which is wider than the city" (the design reviewer's point: a named area can be checked).

### 2026-12-13: Two notes in the data files and the technical page's 85% (number audit F12, F13)

The audit's final rerun found two notes in the public data files that were not true, and one line on the technical methods page. No page shows either note, and no figure changes.

- **"No new data were pulled and no model was called."** `cities.json`, `methods.json` and `status.json` hold every city and voice, so they carry official downloads, news labeled by a language model and Google Trends downloads as well as the study's data. Their provenance is now `basis: "pipeline"` with a note that says so and points to each voice's own file. The three official files whose series were fetched again from the publisher (Hong Kong safety and education, New York economy) keep `basis: "study"`, which the official coverage report reads, and their note now names the series fetched again. Files built from the study's data alone keep the old note, which is true of them.
- **"Every term set pulled is shown, so the shares sum to one."** In 67 of the 72 search files at least one set is not published. The note now says every set pulled is one of the issues, so the shares sum to one across them, including any set that is not published. The staged search files were rebuilt from the committed downloads with `och_pipeline search build`; only this note changed in them.
- **The technical page's table of checks** called the 85% a "share of a checked sample about the city". It now says "share of stories about the city, estimated from a checked sample weighted to the city's mix of outlets", as Methods and Limits do.

Each has a test that failed first.

## News method spec (2026-12-13)

Cayden reviewed the news method on 2026-12-13 and wrote a spec for an outside methods reviewer (1:24 PM ET), then changed it three times the same afternoon (1:31, 1:37 and 1:40 PM). Every entry in this section was written and committed before any result of the new method or of the draw-size test existed. Launch work comes first and is not touched: no file under `v3/site/` or `v3/data/` changes, the launch pages describe today's method, and no gate in `gates.yml` moves.

### 2026-12-13: The spec is committed, and where its lines live

- `docs/news/METHOD_SPEC.md` holds the spec as it stands, the list of changes, and the 1:24 PM text whole. `docs/news/METHOD.md` still describes the method as it runs today.
- The lines the spec asks to fix in advance are in `pipeline/config/news_spec.yml`, not in `gates.yml`. Reason: `study/build.py` copies every key of `gates.yml` except `frozen` into the published `methods.json`, so a new section there would change the launch data. The lines move into `gates.yml` with the rerun of every city that replaces today's method, which waits for Cayden.
- No human coding (1:31 PM): no coding tool is built and nobody is contacted. The brief's rule ("do not say a person coded anything") stays true. The reference comes from a three-company model panel (spec section D).
- Split of the work. The thread running the Jev pilot does "Do now 1" (its entry under News, above). This thread prices the panel, runs the draw-size test and writes the scoring code. The two coordinate through files in the private bucket, not through each other's branches.
- Page wording for the Limits and Methods pages (spec D5) is drafted in the spec and used only when the new method publishes.

### 2026-12-13: The reference panel's three models (checked on our keys, no call made)

Listing the models on each key is free and was the only call made. On 2026-12-13 the OpenAI key lists `gpt-6.3-astra` and the Gemini key lists `gemini-4-neon` and `gemini-4-carbon`. The Anthropic key is not in the cloud environment (it is on the Mac); the model is `claude-fable-5-2`. The roles are `ref_a`, `ref_b` and `ref_c` in `config/models.yml`.

- **ref_a: Fable 5.2 at Extra** (effort `xhigh`), as Cayden named.
- **ref_b: Gemini 4 Neon at its highest thinking level** (`xhigh`). Cayden named Neon. Google's pricing page calls Carbon its "most capable reasoning model"; the one independent index found (Artificial Analysis, via a third-party write-up) puts Neon at its top setting at 62 and Carbon at 60, and Neon costs 25% less. Neon is used; Carbon is a one-word swap if Cayden prefers Google's own label.
- **ref_c: GPT-6.3 Astra at `xhigh`**, which OpenAI's model pages call its flagship with "state-of-the-art intelligence". The older "pro" models on the key (5.2 to 5.5) are a generation behind.
- All three at the same named setting, so no model gets more thinking than another by choice.
- List prices per million tokens, checked 2026-12-13: Fable 5.2 $8 in, $40 out; GPT-6.3 Astra $8 in, $40 out; Neon $3 in, $15 out. The batch endpoints of all three charge half. Thinking tokens are billed as output at all three, and at `xhigh` they are most of the cost.
- Each model reads the full article (up to 1,000 words, as Jev does) and answers the spec's three questions: about the city (mainly, partly, not), category (the 13 codebook labels, codebook unchanged) and tone. The runner is not built; nothing is sent until Cayden approves an amount.

### 2026-12-13: Lines fixed before any result (`config/news_spec.yml`)

Each line has its reason in the file. In short:

- **Reference.** The answer at least two of the three models give. All three different, or fewer than two answers: "unclear", reported and counted, never forced.
- **Which fields are trusted (D4).** A field is trusted in a city-language only when every pair of panel models has Cohen's kappa of 0.61 or more on it, on at least 50 items both answered. 0.61 is the news gate's existing agreement line, so "disagree often" means the same thing everywhere on the site.
- **Checks (F).** Jev's "mainly about the city" against the panel's: precision and recall both 0.85 or more per city-language. Category kappa against the panel 0.61 or more, per category with at least 10 reference items, in every language group that decides the city. Dropped items and topic mix: 0.10 total and 5 points per issue (the lines of 2026-12-12). Unreadable pages: the reweighted mix may not move by more than the same two lines, because both ask whether losing items changes what the line says.
- **Volume (A3).** Median over months of estimated kept articles in the full pile (articles after the city filter times Jev's kept share in the outlet's draw), at least 300, today's line now counted in the pile.
- **Intervals (E).** Prediction-powered inference with the panel's sample as the labeled set and Jev's answers on the draw as the unlabeled set, both weighted to the pool; a share's interval from the two corrected means by the delta method. Jev's error is measured over the whole window, which assumes it does not change from year to year; an issue whose measured error differs across years beyond chance (Holm-corrected, 5%) is not drawn in that city-language.
- **Which points are drawn.** The NCHS Data Presentation Standards for Proportions (Parker et al. 2017), applied to every 12-month point a chart draws: hidden with fewer than 30 items or an effective sample size under 30, an interval 0.30 wide or more, or an interval wider than 0.05 and wider than 1.3 times the share. Reason: a published standard for when an estimated proportion is reliable enough to show, which a reviewer can look up, instead of a number of our own. Known trade: work on corrected AI labels (arXiv 2509.08825) finds corrections cut false findings but raise missed ones, so more lines will be hidden. Hiding what cannot be shown with confidence is the site's rule, so that is the intended direction.
- **Publishers' sections (D3).** Report only, per city-language. Category sections are the existing `news_sections.yml` list. Local sections are a fixed list (local, metro, nyregion and their spellings) plus a path segment equal to the city's own id.

### 2026-12-13: Draw-size test, rule fixed before it ran (Cayden 1:37 and 1:40 PM)

Cayden's 1:40 PM rule replaced the test he described at 1:37 PM before either was run. Free: stored labels only, no model call, no BigQuery.

**Data.** The stored headline labels of today's draw of up to 1,000 a city-month, as counts per city, outlet, month and label: `build_all_dec11/counts.csv.gz` for the all-cities pull and `inputs_test/counts.csv.gz` for the three test cities, in the private bucket. Outlets are limited to the current panels (`panels.json`, after the 2026-12-12 review). The pile per outlet-month (articles after the city filter) comes from the matching volume files. Cities: every city with coded validation items (`scores_all.json`, `scores_test.json`) and at least one current panel outlet.

**Simulation, per outlet-month, item by item.** Each stored item gets a random place in line (standing in for GDELT's hash order, which cannot be computed offline) and a keep mark with probability 2/3, which removes about a third of items at random to stand in for the about-the-city filter. Random removal does not model a filter that keeps some issues more than others; the Jev pilot measures that. A draw of N a city-month takes, from each outlet present that month (an item in the stored draw), the first ceil(N / outlets present) items in line, with no floor of 20 (Cayden's words: up to N a city-month), and keeps the marked ones. The draws are nested: the same line and the same marks for every size, so each smaller draw lies inside the larger. Where a cap is larger than what the stored draw kept, the stored items are used, so a smaller draw is never given items the 1,000 draw did not have. The 1,000 draw is built by the same rule. Seed: `news.yml` sample.seed; the decision uses that seed, and 20 more seeds are reported for check (c).

**Readings, as the site computes them.** Monthly share = mean over present outlets of each outlet's share; 12-month reading = mean of the 12 monthly shares (at least 9 present); change = the latest 12 months' mean minus the 12 before. Sampling variance per outlet-month without replacement from its kept pile (2/3 of the pile): p(1 - p)/n x (K - n)/(K - 1), with n kept items drawn and K the kept pile. Means of outlets and of months combine by the usual sums. The 95% interval on a change is normal; on a 12-month reading it is the Korn-Graubard interval (Clopper-Pearson at the effective sample size), as in the NCHS standard.

**Checks, per city-issue** (the eight issues and governance, every city above):

- (a) The half-width of the 95% interval on the latest year change is at most 1 point x sqrt(p(1 - p) / (0.05 x 0.95)), where p is the issue's latest 12-month reading in the 1,000 draw. At p = 5% this is Cayden's line exactly (a 1-point change would be called a change). For other shares it asks for the same signal to noise, since a 1-point change means more in a 2% issue than in a 20% one. The plain 1-point version is reported too.
- (b) The steady-outlets check (`gates.yml` news.stable_panel, today's code unchanged) gives the same pass or fail as with the 1,000 draw.
- (c) The latest 12-month reading with N lies within its own 95% interval of the reading with the 1,000 draw.

**Decision.** A size passes when (a) every city-issue that passes (a) with the 1,000 draw also passes with it, (b) no city-issue flips, and (c) no reading moves outside its interval. The smallest passing size among 800, 600 and 400 is recommended; if none passes, 1,000. Known before running: check (c) covers about a thousand readings, so a few can move outside a 95% interval by chance alone at sizes well below 1,000. The report gives the count expected by chance beside the count found, and the rule is not changed for that.

**Also reported.** Per size and city-issue, the share of the monthly share series' variance that is sampling noise (mean sampling variance over months, over the variance of the monthly series), and how many city-issues fall below reliability 0.6 and 0.8 (the classes in `thresholds.yml`). The volume line of A3 with the coders' about-city share standing in for Jev's (Jev's shares come from the pilot). Jev's cost and fetch days at each size: items are the sum of the draws over the cities and months; Jev at $0.042 per million input tokens (output free) at an estimated 2,800 tokens an item until the pilot's measured figure is in; fetch at the Mac's 11,800 pages an hour and the cloud pilot's measured rate.

### 2026-12-13: Correction to the interval code before the draw-size results were read

The first run of the code capped the effective sample size at a thousand times the nominal size. The rule above says the interval is Korn-Graubard "as in the NCHS standard", and NCHS caps the effective sample size at the actual sample size (NHANES reliability tutorial: "the effective sample size should be capped at the actual sample size"). The code now follows the rule as written. The run was stopped and rerun; no result of it was read. While testing the code, one city's numbers (New York, four issues: half-width of the change and the steady-outlets result at each size) were printed as a check that the code ran; check (c) and the decision were not looked at. The rule itself is unchanged.

### 2026-12-13: Draw-size test result: 1,000 stays

Under the rule above, no smaller size passes all three checks, so the full rebuild draws up to 1,000 a city-month (report: `docs/news/DRAW_SIZE.md`). 800 passes (a) and (c) and fails (b) on 70 of 963 city-issues; 600 fails (a) once and (b) 121 times; 400 fails all three. The rule is not changed after seeing this. Reported beside it: two 1,000 draws that differ only in which random third is removed flip the steady-outlets result on 218 city-issues on average, so check (b) measures how close many city-issues sit to the steady-outlets lines more than it measures draw size. That is an open item for Cayden, because it applies to any rerun. Volume line restated in kept articles: 102 of 107 cities pass with the coders' about-city share standing in for Jev's (107 under today's count).

### 2026-12-13: What the break pass changed in the news method code

A fresh thread that did none of the build ran the break and security passes on PR 71. Nothing under `v3/site/` or `v3/data/` changes, no line in `news_spec.yml` or `gates.yml` moves, and the draw-size decision (1,000) stands: the step was rerun from the bucket's stored labels and gave the committed report byte for byte, and the fixes below do not touch the code it uses, apart from one figure added to the report. Each bug has a test in `tests/test_news_spec_break.py` that failed before its fix.

- **Weights.** `news_spec.yml` says the panel's pair kappa and Jev's about-city precision and recall are weighted to the city's pool, and the category line is "as in the news gate", whose kappa is weighted. The scoring code could not weight. `cohen_kappa`, `panel_agreement`, `about_city_scores`, `dropped_share` and `category_scores` now take item weights and give the news gate's weighted kappa (checked against `agreement.weighted_kappa` to 1e-14). Item counts stay counts, so the 50-item and 10-item lines still count items. Krippendorff's alpha stays unweighted; no line depends on it. The step that reads the panel's answers must pass the weights.
- **Answers that are not answers.** A NaN (how numpy and pandas mark a missing value) counted as an answer, so two NaNs could become the reference. A label outside the field's list ("maybe", "Mainly", "mainly ") also counted. NaN is now no answer, and `reference(..., allowed=...)` treats a label outside a field's list as no answer, as spec D1 says for an unreadable reply. The reader step must pass `allowed`: about_city_levels from `news_spec.yml`, categories and tones from `news.yml`.
- **A NaN p-value hid a rejection.** In `holm`, a NaN sorted among the p-values stopped the step-down, so an issue whose error drifts across years would have been drawn. `holm` and `stable_error` now refuse values that are not numbers.
- **Unclear labels in an estimate.** A reference value of None (an unclear item passed through) turned a corrected share into NaN with no error, and the NCHS check then failed with an unrelated message. `ppi_ratio` and `dsl_ratio` now refuse missing or non-numeric values, sampling chances outside (0, 1] and negative weights, and `shown_interval` refuses a NaN share. How unclear items enter a corrected share is not fixed in `news_spec.yml`; it is an open item for Cayden.
- **Publishers' sections.** An "unclear" panel answer counted as disagreeing with the publisher's section. It is now left out of the share and counted (`category_unclear`, `local_unclear`), as in the other checks. A labeler's missing answer still counts as not agreeing.
- **Smaller.** An item listed twice in `panel_agreement` counted twice; it counts once. `mix_shift` refuses negative counts, and `unreadable_shift` refuses readable pages for an outlet-month not in the draw or more readable pages of a label than were drawn. A labeler's "unclear" answer is counted in `missing_answer`.
- **Draw-size report.** The "Every article" row of `DRAW_SIZE.md` (54,025,227) was not written by the step. The break pass reproduced it as the piles of current panel outlets summed over the 170 cities, and the step now writes it (`cost.every_article`, `run_spec.pile_items`). `DRAW_SIZE.md` says the rows file holds simulation readings, not the site's figures.

Checked and left as they are (reported in the pull request): the interval code matches scipy (incomplete beta to 4e-10, Clopper-Pearson to 1e-12, chi-square to 1e-14); kappa matches scikit-learn and alpha the `krippendorff` package; corrected shares cover the true share 96 to 97% of the time at 95% in simulation, weighted or not; the year-error test raises a false alarm about 5% of the time on sparse errors. The draw-size variance is the plug-in p(1 - p)/n x (K - n)/(K - 1) the rule names, a little under the unbiased (1 - n/K) p(1 - p)/(n - 1); it cannot change the decision, because check (b), which uses no variance, decided it. With the NCHS cap, the 12-month reading's interval covered the kept pile's reading 99 to 100% of the time in simulation, so check (c) is lenient; the change interval covered 97%. Every outlet-month of today's draw is within the 1,000 cap, so two 1,000 draws do differ only in which third is removed, as the report says.

### 2026-12-13: Panel trial at High and Extra, rule fixed before any panel answer (Cayden 4:11 PM)

Cayden approved the 20-item trial (about $3 for one effort at batch prices) with one change: each panel model reads the 20 items twice, once at High and once at Extra. The trial reports each model's real cost per item and how often High and Extra give the same answer. Extra mostly adds thinking, which is billed as output, so if High agrees on nearly every item the panel runs at High. Then come firm quotes for the 10-city pilot and for a rebuild of only the cities with both official and search figures, at 150 and 300 panel items per city-language. Nothing beyond the trial is spent. This entry was committed before any panel model had been asked anything.

**Items.** Two coded items in each of the 10 Jev pilot cities, 20 in all. They are drawn with the seed `och-v3-panel-trial-2026-12-13` from the pilot's coded items (`work/news/jev/items_B.jsonl` in the private bucket) whose full-text page the pilot could read (`fetch.readable`), in language groups that decide the city (not "other"). Every model and effort reads the same 20 items, each article up to 1,000 words as Jev reads it. The draw is stored on first use (`work/news/panel/trial_items.jsonl`), so a restarted run reads the same items.

**Question.** `config/prompts/panel.txt` asks three things and wants one JSON object back. About the city: mainly, partly or not, each defined. Category: the coders' codebook, unchanged, 13 labels. Tone. The article is sent as JSON fields, and any text in it that reads like an instruction counts as part of the article.

**Models and settings.** All three models get a 32,000-token output limit, which covers thinking at all three companies. Requests go one at a time at the standard price, so cost per item is measured directly. All three companies charge half for batch requests, and the quote uses the batch price.

- `ref_a` Fable 5.2: `output_config.effort` set to `high` or `xhigh`, no thinking setting sent. It reads its key from `ANTHROPIC_API_KEY` or `OCH_ANTHROPIC_API_KEY`, because Claude Code does not pass the first name to a cloud session's shell.
- `ref_b` Gemini 4 Neon: `thinkingConfig.thinkingLevel` set to `high` or `xhigh`, no temperature sent.
- `ref_c` GPT-6.3 Astra: `reasoning_effort` set to `high` or `xhigh`, no temperature sent.

**Spend.** The trial has one spending line: the smaller of `--approved-usd` and $12 (`news_spec.yml` trial.max_usd).

- Before a request is sent, it holds its worst case against the line until it comes back. The worst case counts every byte sent as an input token, plus the full output limit.
- A reply without a token count is charged at its worst case.
- A request that gets no reply (a timeout) is also charged at its worst case, since it may have been billed.
- A request the API refuses (not a 200) costs nothing.

Both efforts at the standard price are expected to cost $8 to $12. That is more than the $3 approved for one effort at the batch price, because the trial sends twice the requests at twice the price per request. It is paid from existing balances on the three keys.

**What is measured.** For each model and effort: items answered, failures and their reasons, mean input and output tokens, cost per answered item at the price paid and at the batch price, and median seconds. The cost of failed requests that were billed is spread over the answered items. For each model and field: how many items were answered at both efforts, and on how many the two efforts gave the same answer.

**Rule for High.** A model runs the panel at High when two things hold on the items it answered at both efforts. First, High gives Extra's answer on at least 95% of them (19 of 20) for about the city and for category. Second, at least 18 items were answered at both efforts. Otherwise the model runs at Extra.

Tone is reported but does not decide, because no published figure uses it. The rule is about cost, not accuracy: two efforts agreeing does not say either is right, and there is no reference yet. Twenty items can show that High and Extra mostly agree. They cannot show that rare disagreement is harmless: with 20 of 20 the same, the one-sided 95% upper bound on how often they differ is 14%. The full panel's own pair-agreement line (D4) is the check that comes after.

**Quotes.** Panel cost for a set of items is the item count times the sum, over the three models, of each model's measured cost per item at the batch price. Each model is priced at the effort the rule picks; the all-High and all-Extra totals are shown beside it. The upper figure is, for each model, the 95th percentile of a seeded bootstrap of the mean cost per item, summed over models. Both figures are quoted at 150 and 300 items per city-language group.

- **Pilot:** the 14 deciding groups in the 10 pilot cities' scores.
- **Rebuild:** the 55 cities in `v3/data/cities.json` with both official and search data. The quote covers the 37 of them with at least 3 panel outlets (`gates.yml` news.min_outlets_every_month). The other 18 cannot publish news with today's panels. The all-55 figure is shown beside it.
- **Groups for a city with no score yet:** the median of scored cities in the same country; otherwise 1 group in an English-speaking country and 2 elsewhere (local language and English).
- **Jev in the rebuild:** the rebuild also counts Jev reading the draw. That is 1,000 articles a city-month on today's piles, at 2,630 input tokens per item (the mean in the pilot's random arm C) and $0.042 per million, with fetch days at the rates in `DRAW_SIZE.md`.

The trial's 20 items come from 10 cities in 8 languages. Tokens per word differ by language, so cost per item in other cities' languages can differ. That is one reason the quote has an upper figure.

### 2026-12-13: Proposal only: a steady-outlets check that does not pass or fail on noise (Cayden 4:11 PM)

Not adopted. `gates.yml` news.stable_panel and the code that applies it are unchanged. This proposal is for Cayden to accept, change or reject before any rerun.

**The problem.** The draw-size test found that two draws of 1,000 a city-month, differing only in which random third of items is removed, give opposite steady-outlets results on 218 city-issues on average. Today's check is a hard line on two noisy numbers. The first is the correlation of the two series' 12-month rolling means, at 0.8 or more. The second is the sign of the latest year's change in both series, unless both changes are under 10% of the level. Neither number carries its sampling error. A city-issue near either line passes or fails depending on which articles happened to be drawn. The stable series is built from fewer outlets, so it is the noisier of the two.

**Proposed check.**

1. **Redraw the data.** Redraw the city's labels 200 times with a fixed seed. Each outlet-month's label counts are redrawn from a multinomial at that outlet-month's observed shares and item count. Deviations are shrunk by the finite-population factor sqrt((K - n)/(K - 1)), where n is items drawn and K is the outlet-month's pile, matching the variance the draw-size test uses. Both series are rebuilt from every redraw. The items of steady outlets sit in both series, so the redraws keep the two series correlated, as they are in the data.
2. **Run today's check on each redraw.** The correlation line, the change sign and the small-change allowance all stay as they are.
3. **Three results per city-issue:**
   - **Agree** when at least 97.5% of redraws pass.
   - **Disagree** when at most 2.5% pass.
   - **Unsettled** otherwise. The data cannot tell whether a change in which outlets report is driving the line.
4. **What publishes.** Agree publishes as today. Disagree is hidden as today. Unsettled is hidden with its own reason: "the steady-outlets check could not decide". It is not counted as a disagreement.

**Recommendation and its cost.** I recommend this version, with unsettled hidden. It ends pass and fail on noise, uses no new threshold, and keeps today's lines inside. The cost: city-issues that pass today only by luck become unsettled and hidden, so fewer lines may publish than with today's check. Their number is reported when the check runs. Cayden could instead publish unsettled city-issues with a note, but then the check no longer guards them.

**Acceptance test, fixed now.** On pairs of 1,000 draws built exactly as in the draw-size test (same seeds), the proposed check must give opposite agree/disagree results on at most 10 city-issues on average, against 218 today. That is about 1% of the 963 city-issues. An unsettled result does not count as a flip; unsettled counts and moves into and out of unsettled are reported. If the test fails, the proposal does not go forward as written: it comes back to Cayden with the numbers, and the 95% bands are not widened to make it pass.

**Not decided here.** Whether to adopt the proposal, and whether unsettled is hidden or shown with a note. If adopted, it goes into `gates.yml` with the full rerun, with its reason there and here.

### 2026-12-13: What the break pass changed in the panel trial runner

A fresh thread that did none of the build ran the break and security passes on PR 74 (`news panel-trial`, `panel-trial-report`, effort per call in `news/models.py`). Each change below came with a test that failed first (`tests/test_news_panel_break.py`). Both reports are in the pull request. The paid trial ran while the passes were under way: the Gemini and OpenAI requests on the code before these changes, Fable's on the code after them. No request failed, so none of the failure paths below came into play.

- **A run that dies keeps its spend.** Before a request is sent, it is booked at its worst case in `work/news/panel/trial_spend.jsonl`. Once its outcome is stored, the booking is settled to what it cost. A run that dies with requests in flight leaves their bookings, and the next run counts them at the worst case. Before, those requests were simply forgotten, and the next run had their share of the line to spend again.
- **No reply means the worst case, whatever the error.** A body cut off halfway (`http.client.IncompleteRead`) used to crash the run and leave the request uncounted. Any error after sending is now stored as "no reply" at the worst case, and only the error's name is kept.
- **Gateway timeouts (504, 524) count.** They were retried as rate limits at no cost. The model behind the gateway may have finished the request and billed it, so they are now stored at the worst case and not sent again.
- **Token counts are trusted only when whole.** A reply was priced from its counts whenever the input count was above zero. A negative, true/false, text or missing output count could lower the spend, and a negative one could make it go down. Now both counts must be whole numbers, zero or more, with output above zero. Otherwise the request counts at its worst case.
- **The approved amount must be a finite positive number.** `--approved-usd nan` made the line hold nothing and the run wait forever. `inf` was taken as $12.
- **Failures that cost nothing are asked again.** A setting one company refuses (HTTP 400) used to fail every item at that effort for good. Failures stored at $0 are now sent again on the next run.
- **A cut-off last line no longer blocks the next run.** It is removed before the run appends, and its request stays booked.
- **coder_b sends the same bytes as before.** Its request had the same values with `generationConfig` keys in a new order. The order is back to what v3 sent before PR 74. A test pins the exact bytes of labeler, coder_a, coder_b and coder_c.
- **Keys.** Spaces and line ends around a key are dropped. A key with any other character outside printable ASCII is refused with a message that names only its variable. Before, a key ending in a newline went into the header, and the HTTP library's error printed the whole header, key included. `news/batches.py` now reads `key_env` as one name or several. With ref_a's two names, it used to stop with a TypeError.
- **No reply text in stored reasons or the report.** A reply the code could not use was stored with up to 80 characters of the reply. A reply can repeat the article, and the report printed 60 characters of each reason. Reasons no longer quote the reply. The report names failure kinds only, using words the code wrote, and also gives requests still open at their worst case.

Checked and left as they are (reported in the pull request): a second run on the same folder is refused by the lock; the draw from today's pilot files is 20 items, 10 cities, 12 groups and 8 languages, and it is stable; a whole trial and report on the real items with a fake transport (no keys, no network) held the line and left no article text outside `trial_items.jsonl`; the request shape and price for Fable 5.2 ($8/$40, `output_config.effort`) match Anthropic's reference.

### 2026-12-13: Proposal only: Gemini reads only where Fable and Astra disagree, plus an audit sample (Cayden 5:34 PM)

Not adopted. Nothing in `news_spec.yml` or the code changes, and nothing is spent. Cayden asked for the panel to be cheaper without losing quality, and for this design to be priced and checked.

**The design.** Fable 5.2 and GPT-6.3 Astra read every panel item at High. Gemini 4 Neon reads an item at Extra in two cases:

- **Triggered:** Fable and Astra do not give the same allowed answer on a reference field. A failed request or a label outside the field's list counts as no answer, so it triggers too.
- **Audit:** the item was drawn into the audit. Before any model reads anything, every item gets an audit mark with a fixed seed: probability 10% plus a top-up, so that each city-language group has at least 50 items read by Gemini. Audit marks do not depend on any answer.

**Why the reference is the same as with Gemini on every item.** The reference is the answer at least two of the three models give (spec D1; `reference.majority`, `need: 2`). Missing answers do not count. Fewer than two given answers, a top count under two, or a tie at the top means "unclear".

- If Fable and Astra give the same allowed answer, that answer has two votes. Gemini's answer cannot change it: with Gemini it is either 3 votes or 2 against 1, and a tie needs two votes on each side, which three models cannot give.
- If they differ, or either gave no usable answer, the design asks Gemini, exactly as the full design would have used Gemini's answer. Gemini's request is the same in both designs (same prompt, model and effort).
- So for every item and field the reference, including "unclear", comes out the same as with Fable High, Astra High and Gemini Extra on everything. That is the plan the High rule picked.

This holds only if the trigger covers every field in `news_spec.yml` reference.fields: about the city, category and tone. A trigger on about the city and category alone would leave a tone tie unclear where Gemini would have broken it. On the trial's answers, the three-field trigger gives references identical to the full design on all 60 item-fields, while the two-field trigger differs on one item's tone. Tone feeds no published figure, so the alternative is to remove tone from the reference fields. That would be a change to the spec.

Model answers vary from run to run at all three companies, so "the same" means the same rule applied to answers from the same requests, not the same text twice.

**What does not stay the same.**

- **D4 (field trusted).** D4 asks for kappa of at least 0.61 for every pair on at least 50 items both answered. The Fable–Astra pair is still measured on every item. The two Gemini pairs are measured only on the items Gemini read, and that sample over-represents disagreements. Their kappas must therefore be weighted by one over each item's chance of being read: 1 for a triggered item, the audit chance for the others. They are estimates with wider intervals than kappas on every item, and a field near 0.61 can come out on the other side.
- **The 50-item line.** The line was set for a simple random sample. It is met by the top-up, but the effective number of items behind a Gemini-pair kappa is lower than 50.
- **Three-model agreement.** Krippendorff's alpha (`panel_agreement`, reported unweighted today) and the share of items where all three agree also need the same weights. Their intervals should come from a bootstrap within the triggered and audit strata. That is a code change, not made here.
- **Gemini against an agreed answer.** How often Gemini rejects an answer Fable and Astra agree on is measured on the audit only. On the trial's 16 such items, Gemini disagreed once on about the city and once on category.

**Cost per item at the batch price, from the trial (2026-12-13).**

- Fable High: 1.46¢.
- Astra High: 0.80¢.
- Gemini Extra on items where Fable and Astra differed: 15.0¢. On the rest: 5.5¢. Gemini thinks longest on the hard items, so the saving is smaller than the share of items it skips.
- How often Fable and Astra at High differ: on any reference field, 5 of 20 trial items (25%; 95% interval 9% to 49%). On about the city or category, 4 of 20 (20%; 6% to 44%).

**Quotes.** At the batch price, for a three-field trigger and audit with top-up. The three figures are for Fable and Astra differing on 10%, 25% or 50% of items. Jev is extra.

| Scenario | Items per group | Anthropic | OpenAI | Google | Total |
| :-- | --: | --: | --: | --: | --: |
| Pilot, 14 groups | 150 | $31 | $17 | $59 / $89 / $164 | $106 / $136 / $211 |
| Pilot, 14 groups | 300 | $61 | $33 | $84 / $175 / $327 | $179 / $270 / $422 |
| Rebuild, 37 cities, 45 groups | 150 | $99 | $54 | $188 / $285 / $526 | $341 / $437 / $679 |
| Rebuild, 37 cities, 45 groups | 300 | $197 | $108 | $270 / $563 / $1,052 | $575 / $868 / $1,357 |

With Gemini on every item at Extra, the same scenarios cost $213, $426, $685 and $1,370. With all three at High they cost $78, $157, $252 and $503.

At 50% disagreement the design costs about as much as Gemini on everything. These Gemini figures take the trial's per-item costs, from 5 and 15 items. The trial's bootstrap put the upper bound on per-item cost about 25% above the mean.

**What a methods reviewer could object to.**

1. D4 and three-model agreement become estimates from a weighted sample, not counts over every item. The 50-item line was not set for that.
2. The reference rests on two readers wherever they agree, and the third reader checks those items only through the audit. That is true of a majority vote in any case: Gemini is outvoted on those items even when it reads them. But the design measures it on 10% instead of on every item.
3. The site wording "checked by three independent models" should then say that the third model reads disagreements and a random sample.
4. Fable and Astra run at High on the strength of 20 items. Even 20 of 20 the same leaves room for up to a 14% difference from Extra.
5. Astra's replies were short (53 and 74 output tokens on average at High and Extra). Before relying on it, its computed $0.65 should be checked against OpenAI's usage page.
6. Gemini at Extra used up to 27,485 of its 32,000 output tokens. In this design it reads the hard items, where cut-off replies are most likely, and a cut-off reply turns a decidable item into "unclear". Its limit should be raised first.
7. The audit chance, the top-up and the trigger fields have to be fixed before any panel answer exists, as above. Otherwise the design could be tuned to the answers.

### 2026-12-13: Tie-break design fixed before any panel answer (Cayden 5:51 PM)

Cayden likes the design proposed at 5:34 PM and asked for its audit rate, top-up and trigger fields to be fixed before any answer exists. His answer on the spend is still pending, so nothing runs and nothing is spent. The settings are in `config/news_spec.yml` `tie_break`, and `tiebreak.check_design` refuses a config that breaks the rules below. The only panel answers that exist are the trial's 20 items, none of which is a pilot or rebuild item.

**Who reads what.** Fable 5.2 and GPT-6.3 Astra read every item at High, the efforts the trial's rule picked. Gemini 4 Neon reads at Extra the items that trigger, plus the audit sample. Whether the pilot also runs Gemini at High is a separate question, still open for Cayden.

**Trigger fields: about the city, category and tone, every field in `reference.fields`.** An item triggers when Fable and Astra do not give the same usable answer on any of the three. A missing reply, a missing field, "unclear" or a label outside the field's list is not a usable answer, so it triggers too. With all three fields the reference is the full panel's on every item and field (proved in the 5:34 PM entry; tested on 4,000 random answer sets in `tests/test_news_panel_prep.py`). A field left out would leave a split on it unclear where Gemini would have broken the tie.

Cayden asked for a price on the other version: trigger on about the city and category only, report tone from Fable and Astra, and leave their tone ties unclear. That changes `reference.fields`, so it is his to choose. It is priced below and not adopted.

**Audit: 10% of the rest, raised to 50 reads per group.** In each city-language group, with T triggered items and U others, the audit takes a = min(U, max(ceil(0.10 × U), 50 − T)) of the others. They are the first a of the others in the order sha256("och-v3-panel-audit-2026-12-13|" + item id). That order is fixed by the seed and the item ids alone, before any model answers, and no answer can move an item in it. A group with fewer than 50 items is read whole. 50 is `reference.min_pair_items`, so D4's 50-item line can be met for the two pairs with Gemini.

**Correction to the 5:34 PM entry.** That entry said the audit marks do not depend on any answer. Its quotes, however, priced a top-up that counts the triggered items, which does depend on the answers. The rule fixed here is the one the quotes priced. The order is fixed before any answer; how many items the audit takes depends on how many triggered. This is two-phase sampling: given Fable's and Astra's answers, the audit is a simple random sample of the others, so each has a chance of exactly a / U of being read, and a triggered item is read for certain. The quotes stand as given.

A fixed audit of 50 per group, independent of the answers, was the alternative. At 150 items per group and 25% disagreement it costs about $19 more on the pilot ($108 against $89 for Google). It measures Gemini's dissent from an agreed answer on more items, but D4 is met either way.

**Weights and intervals.** Each item Gemini read is weighted by its pool weight over its chance of being read: 1 over 1 for a triggered item, U / a for an audited one. Fable–Astra kappa uses every item with its pool weight, as before. The two pairs with Gemini, Krippendorff's alpha and the all-agree share use the items Gemini read, with those weights. Item counts stay counts for the 50-item line. Each pair also reports its effective number of items (Kish), which is lower than the count whenever the weights differ.

Intervals come from a percentile bootstrap, 2,000 draws at 95% (seed "och-v3-panel-bootstrap-2026-12-13"). Each draw resamples items within strata of group × triggered or audited, so it keeps the design's mix. (Corrected the same evening, before any answer: within groups only. See "What the break pass changed in the panel prep" below.) D4 itself is unchanged: kappa at least 0.61 on at least 50 items both answered, for every pair.

**A failed Gemini request.** It is retried as any request is. If it still fails, a triggered item stays unclear on the fields where Fable and Astra split, exactly as in the full panel. The audit is not topped up after failures: which requests fail can depend on the article, so a top-up chosen after them would no longer have a known chance.

**Tone left to Fable and Astra, priced (pilot, 150 items per group, 14 groups, batch price).** Of the trial's 5 disagreements in 20 items (25%), 1 came from tone alone: item 0801bef36462, where Fable and Gemini said negative and Astra neutral. The other 4 (20%) split on about the city or category, one of them on tone as well. The rows below give disagreement on about the city or category, the only trigger in this version. Gemini Extra costs 18.0¢ per triggered item and 5.4¢ per other item, from the trial's items under this trigger. Anthropic $31 and OpenAI $17 at every rate.

| Disagreement on about-city or category | Google | Total |
| --: | --: | --: |
| 10% | $64 | $111 |
| 25% | $104 | $151 |
| 50% | $195 | $242 |

This version costs about the same as the three-field trigger, not less. At 150 items per group the 50-read floor fixes Gemini at 50 reads per group whenever about 26% of items or fewer trigger, whichever fields trigger. Dropping tone only swaps about one read in twenty from a tone split to a random item. On the trial's own rates, the two versions come to $89 (three fields, 25%) and $91 (two fields, 20%) for Google.

The table reads higher than the three-field quote at the same rate for another reason. The trial's one tone-only item was cheap for Gemini (3.4¢), so taking it out of the triggered group raises that group's average cost. That rests on one item. The saving from leaving tone out appears only when the floor stops binding: above about 26% disagreement at 150 items per group, or above about 7% at 300.

### 2026-12-13: Prep for a panel run, no model called (Cayden 5:51 PM)

Free prep that any panel run needs. No model was called and nothing was spent. A break pass and a security pass in a fresh thread come before this is called ready.

- **Gemini's output limit is the model's own, 65,536 tokens** (`ref_b` in `models.yml`; `outputTokenLimit` from the provider's model list, read 2026-12-13 with a free metadata call). The trial's longest Extra reply used 27,485 of the 32,000 first set. Under the tie-break design Gemini reads the hardest items, and a cut-off reply turns a decidable item unclear. The worst case booked per Gemini request rises to about $0.98 at the standard price. At the trial's 140 tokens a second a reply at the limit takes about 8 minutes, inside the 900-second timeout.
- **The batch path sends the effort.** A role's `effort`, or the one a run passes, goes into every batch request in the same field a single request uses. It is stored with the batch and on every row collected from it. A role without effort (the labeler) sends the same bytes as before, pinned by a test. The batch path now follows a redirect only to the same host, since the request carries the key in its headers. Only the messages API has a batch path. The panel quotes price Gemini and Astra at the batch price as well, and their batch paths are not built yet.
- **One spending line across machines.** `news panel-trial` now needs `--line NAME`. The line is a small object in the private bucket that every machine on that approval reads and writes by compare-and-swap. A run takes blocks of the line (5% of the cap at a time) and books each request against its block. When it ends it writes what it spent, which gives the rest back. A block is granted only while every machine's committed spend plus the block stays within the cap.
  - A run that dies leaves its block counted in full. The next run on the same folder closes it at what that folder's journal says was spent, with requests that never settled counted at their worst case. (Changed by the break pass below: closed at the whole block, or the journal's figure if that is more.)
  - A machine that passes a different cap for the same line stops before sending anything.
  - A line starts at zero: the trial's $5.63 ran before lines existed and is on none.
  - Limit: a block held by a folder that is gone (an ended cloud session) stays counted in full. This only ever errs high, by at most one block. (Corrected by the break pass below: by at most one step plus about one worst case per worker.)
- **Weighted agreement.** `krippendorff_alpha` takes item weights, scaled to average 1 so equal weights give the unweighted alpha exactly. `panel_agreement` now weights alpha as well as the pairs when given weights; until now alpha was unweighted, and no published figure used it. `tiebreak.agreement` gives each pair's kappa on its own items and weights, alpha, the all-agree share, Kish's effective item count and stratified bootstrap intervals.
- **Astra's cost against OpenAI's records: not checked yet.** OpenAI's usage and cost endpoints refuse our key: it lacks the usage-read permission. The usage page needs a sign-in on Cayden's Mac. Until then, Astra's $0.65 and its short replies (53 and 74 output tokens on average) rest on the token counts its replies reported.

## Jev tuning (2026-12-14)

Cayden's task of 2026-12-14 6:09 PM ET: tune how Jev is asked before any panel spend; the panel pilot is held. Four steps in order, each rule written here before its result. Report only: nothing here changes a published figure or a gate.

### 2026-12-14: Step 1 rule, diagnosis from the stored pilot answers (written before it ran)

- **Items.** Arm B answers (full text, up to 1,000 words) for the pilot's coded validation items, all ten cities, from `work/news/jev/answers_B.jsonl`. No model call.
- **Reference.** The coders' majority: the category at least two of the three coders gave (`validation.majority`). Items with no majority are left out of the confusion counts and their number is reported.
- **Labels.** Both sides are cut to the labels the site uses: the nine published issues, `other_civic` (culture, technology and community, which the site dropped on 2026-12-07) and `not_civic`. The 13-label figures are reported beside them.
- **Groups.** The language group stored on each item (`lang_group`), as in the pilot report.
- **Confusion pairs.** For each language group, every (coders' majority, Jev) pair with different labels, counted, top five listed with their share of the group's disagreements. The same over all groups together.
- **Confidence.** Agreement with the coders' majority when Jev's top category probability is at least 0.8, and below it, with the share of items in each.
- **Disagreements read.** 50 items, drawn with seed 20261214 from the disagreements on the cut labels: 40 where either side is economy, cost of living, governance or housing (the four boundaries step 2 writes rules for), 10 from the rest. For each the reader sees the headline, the opening the coders read, and the start of the full text Jev read, with both labels, and sorts it by the coders' codebook (`config/prompts/validate.txt`): "Jev right" (only Jev's label fits the article's main problem), "coders right" (only the coders'), "both defensible" (the codebook allows either). The reader also marks items where the full text shows a different main problem than the opening, since the coders saw only the opening. The reader is a language model (the Claude session doing this work), not a person, and no figure on the site rests on it.
- **Output.** `docs/news/JEV_TUNING.md` (section 1) and `docs/news/jev_tuning.json`. Article text is not copied there beyond headlines; the item ids point to the private bucket.

### 2026-12-14: Step 1 result, in short

On 3,543 full-text answers with a coders' majority (144 had none), Jev agrees with the coders 78.8% of the time on the site's labels. At a top probability of 0.8 or more (60.6% of items) it agrees 92.6%; below, 57.5%. The largest disagreements: coders "not a civic problem", Jev culture/technology/community (92 items) or government conduct (85); coders economy, Jev not civic (54). Of the 50 read, coders right 33, Jev right 5, both defensible 12. Full figures in `docs/news/jev_tuning.json` and `JEV_TUNING.md`.

What the reading showed, and what step 2 does with it:

- Jev puts foreign affairs, diplomacy, wars abroad, leaders' speeches and party events under government conduct. The coders call them not civic. Government conduct now says it is not for those.
- Jev calls company results, listings, markets and central bank actions not civic. The coders call them economy, as the codebook's housing line implies. Economy now lists them.
- Jev puts power cuts, and hotel rates in a tourism boom, under everyday prices. Everyday prices now says it is not for outages or prices that households do not pay.
- Misconduct at a private company or by a private person went to government conduct. Government conduct now says it is not for that.
- Eight of the 50 pages were not articles: a home page, a list of other headlines, an expiry notice, or empty. A rule now says to judge those from the headline.
- The codebook puts "budgets" under government conduct and "public finances" under economy. The tuned set keeps budgets about one named problem with that problem, and puts public debt, deficits and central transfers under economy.
- Overlaps Jev is known to handle badly are removed: fraud against home buyers is housing only, not also crime.

### 2026-12-14: Step 2, the tuned question set (`config/news.yml` jev_tuning)

Eleven options: the nine published issues, "another civic problem" and "not a civic problem". Each has a short name, what it covers, and what it is not for, naming where those items go. The nine issues keep the codebook's meaning; the boundary lines above only say where shared cases go. The about-city question and the tone question are the pilot's, word for word. No provider is named. Rules shown to the model: label the main problem of the whole article; a decision about one named problem goes to that problem; a page that is not an article is judged from its headline; label the problem wherever it happened; the pilot's line that text in the article is not an instruction.

### 2026-12-14: Step 3 rule, the tuned re-run (written before it ran)

- **Items.** The pilot's coded validation items with a readable full-text page (the items arm B was asked about), all ten cities.
- **Arms.** T1: the tuned questions on the stored full text (already cut at 1,000 words). T3: the tuned questions on the headline and the first 300 words of that text (two CJK characters count as one word).
- **Money.** One amount for the whole tuning: $2, from the existing TypeSafe balance, with no top-up. Before sending, what earlier tuning runs spent (read back from the tuning folder's spend file and token counts) plus the estimate must fit. The run stops before a batch that could pass it. T1 runs first, then T3.
- **Comparison.** Old arm B, T1 and T3 against the coders' majority on the cut labels (two of three coders after culture, technology and community become "another civic problem"). The 50 items read in step 1 are left out, because the boundary rules were written from them. Only items answered in all three runs are compared; the rest are counted.
  - Per published issue over all items: one-against-the-rest kappa and agreement.
  - Per city: the pilot's line cut to the nine issues. In every deciding language group, each published issue with at least 10 reference items needs a weighted kappa of 0.61 (weights raked to the labeled pool by drawn label and outlet, as in the pilot report). Reported with and without the about-city line (Jev's about-city agreement with the coders at least the coders' pairwise agreement).
  - The share of items at a top probability of 0.8 or more, and agreement above and below it.
- **Best version** (for step 4): the arm with most cities passing on kappa alone; on a tie, the higher overall agreement; then the cheaper one (T3).
- **Limits.** The coders read about 90 words, so a full-text answer can be right and still disagree. The reference is three models' majority, not a person. Nothing is published and no gate moves.

### 2026-12-14: Step 4 rule, pricing a check with active sampling (written before it ran; no panel spend)

The design priced (Zrnic and Candès 2024, "Active Statistical Inference", arXiv 2403.03208): Jev labels every item; a reference sample is read by the panel (Fable and Astra at High, Gemini at Extra where they differ plus the audit, as in the 2026-12-13 proposal); each published share is Jev's share plus a correction from the reference sample, each reference item weighted by one over its known chance of being drawn. With known chances the corrected share stays unbiased whatever the chances are; drawing more where Jev is unsure only makes it tighter.

- **Version.** The best version from step 3.
- **Chances.** Item i is drawn with chance pi_i = n x (0.8 x s_i / sum s + 0.2 / N), capped at 1, where n is the expected sample size of the group, N the items in the group and s_i the square root of Jev's chance of disagreeing with the reference at its top probability. That chance is read from the step 3 run in five bands of top probability (0 to 0.5, 0.5 to 0.7, 0.7 to 0.8, 0.8 to 0.9, 0.9 to 1). The square root is the paper's optimal rule for a mean; the 20% uniform part keeps every item drawable and guards against a wrong uncertainty estimate.
- **Same precision as the random quote.** For each city and deciding language group (the pilot's 14), n is the smallest expected size at which the variance of every published issue's corrected share is no larger than with 150 items drawn at random. Variances come from the coded items of that group, with the coders' majority standing in for the panel's reference (the panel's own answers do not exist yet).
- **Cost.** Per item at the batch price, from the panel trial: Fable High 1.46¢, Astra High 0.80¢, Gemini Extra 15.0¢ on items where Fable and Astra differ and 5.5¢ on audit items; audit 10% of the rest, topped up to 50 Gemini-read items per group. How often Fable and Astra differ is not known for unsure items, so it is scaled from the random quote's 25% by how often the three coders failed to agree unanimously among the drawn items, against all items. The 10% and 50% scenarios are scaled the same way.
- **Quote.** Against the $136 random-sample quote (14 groups, 150 items, 25%). Jev's own cost is extra in both and the same in both.
- **Large-group form (added before any step 4 figure was computed).** The coded items stand in for a group's thousands of items, so the variance uses the large-group form: with drawing density q_i = 0.8 x s_i / mean(s) + 0.2 relative to a random draw, the correction's variance is E[e^2 / q] / n against E[e^2] / n, so n = 150 x the largest ratio over the published issues. No cap is needed at these sizes. Expectations use the coded items raked to the pool as in step 3. The coders-not-unanimous rate among drawn items is E[q x split] over E[split].
- **Limits.** The band chances and variances come from the same pilot items, the coders stand in for the panel, and the quote holds only if a new draw behaves like this one. The precision is matched on shares; kappa from a weighted sample is a separate estimate (as in the 2026-12-13 proposal).

### 2026-12-14: Steps 3 and 4 results, in short

- **Spend.** Both tuned runs answered all 3,687 readable items each, none unusable, for $0.80 of the $2 (TypeSafe balance about $1.41 after). No panel money.
- **Step 3.** On 3,493 items (the 50 read left out), agreement with the coders: pilot B 79.9%, T1 80.2%, T3 80.2%. Cities passing the pilot line cut to the nine issues, kappa alone: 2, 3, 3 (New York and Juárez; the tuned runs add Lviv). With the about-city line: 1, 2, 2. Economy kappa rose from 0.63 to 0.68; government conduct fell from 0.66 to 0.58. The boundary lines overcorrected: Jev called 458 items government conduct against the coders' 315 before, and 185 after; economy now takes 98 items the coders call not civic. Top probability 0.8 or more: 61.2% of items before, 67.0% with T3; agreement there 93.0% and 91.4%. 300 words did as well as 1,000, so by the rule T3 is the best version.
- **Step 4.** Active sampling does not pay on this design. For a typical issue it needs about 30% fewer reference items than a random draw for the same precision, but the rule matches every published issue, and for the worst issue in each group (where Jev's misses sit at high confidence) it needs about as many: 2,090 items against 2,100. Unsure items more often need the third reader, so the quote is $151 against the random draw's $136 (at 25%; $110 against $106 at 10%, $241 against $211 at 50%).

### 2026-12-14: Round 2 rule, softer government and economy lines (Cayden 8:47 PM; written before it ran)

Cayden approved one more round, capped at $0.50 from the existing TypeSafe balance with no top-up, on the headline plus the first 300 words.

**Why the lines change.** In step 3 the boundary lines overcorrected. Among the compared items, the coders' majority put 75 items under government conduct that T3 called not civic. They are mostly foreign ministry statements, sanctions, leaders' speeches and party events; in this pilot the coders call those government conduct more often than not, so the step 1 line ("not for foreign policy, diplomacy, leaders' speeches") moved Jev away from the coders. Another 27 were budgets and spending plans, which T3's economy line took. Economy also took 98 items the coders call not civic (one company's investment, commodity and gold prices, trade figures, industry features), and 27 inflation and price items the coders call everyday prices, because T3's everyday-prices line sent "inflation as an economic statistic" to economy.

**Tuned set v2** (`config/news.yml` jev_tuning.options_v2; every other option, every rule and the tone and about-city questions as in v1):

- **Government conduct** goes back to the codebook's reach: elections, budgets and public spending, how governments and officials act at home and abroad, corruption, misconduct by officials or police, trust in institutions, national security cases. Not for: a decision about one named problem (that problem); misconduct at private companies or by private people; wars, anniversaries and opinion about other countries in which no government acts (not civic).
- **Economy** goes back to the codebook's words: jobs, wages, unemployment, poverty, inequality, business conditions, growth, markets, trade and public finances. The v1 list of company results, deals, listings, currency and central bank actions is dropped. Not for: government budgets and spending plans (government conduct); everyday prices; rent and home prices; product news, shopping tips and features about one firm, trade or hobby (not civic).
- **Everyday prices** loses the v1 line that sent inflation figures to economy, and says it covers price rises and inflation as households feel them, as the codebook does. Power and water cuts stay with another civic problem.

**One more option follows (added while building, before T4 ran).** "Not a civic problem" in v1 lists "foreign affairs and diplomacy". With government conduct now covering how governments act abroad, the two options would claim the same items, so v2's not-civic line says "wars and events abroad in which no government acts" instead. Its other words are v1's. Everyday prices keeps v1's other exclusions (hotel rates, currency moves and markets go to economy); only the inflation line goes.

**Run.** Arm T4: tuned set v2 on the headline and the first 300 words, the same readable items as T1 and T3. The tuning folder's one budget gets an approved amount of $1.30 (the $0.80 already spent plus this round's $0.50), so this round cannot spend more than $0.50.

**Report.** As in step 3: per published issue against the coders' majority, cities passing the nine-issue line with and without the about-city line, and agreement above and below 0.8, on the same 3,493 items with the 50 read left out, now for B, T1, T3 and T4. Also the 50 read items: for each run, how many get the label the reading judged right (the coders' label where the coders were right, the pilot's label where Jev was right, either where both were defensible).

**Best version for step 4.** The same rule over all four runs (most cities passing on kappa alone, then overall agreement), with T3 ahead of T4 on an exact tie because T3 was already measured. The step 4 price is recomputed for whichever version wins.

**Limits, stated before the result.** The v2 lines were written after reading step 3's disagreements on the same items they are compared on, so any gain is measured in sample and is an upper bound. The 50-item check is in sample too. No coded items outside the pilot exist to test on without new coder spend.

### 2026-12-14: Round 2 result, in short

- **Spend.** T4 answered all 3,687 readable items, none unusable, for $0.37 of the $0.50 (the tuning's total is now $1.18 of its approved $1.30; TypeSafe balance about $1.04 if nothing else used it). No panel money.
- **Per issue, against the coders' majority** (3,493 items, the 50 read left out). Overall agreement: B 79.9%, T1 80.2%, T3 80.2%, T4 81.4%. Government conduct kappa 0.66 (B), 0.58 (T3), 0.68 (T4); economy 0.63, 0.68, 0.69. Jev's government count is 262 against the coders' 315 (B 458, T3 185); economy 379 against 278 (B 229, T3 438); everyday prices 109 against 125. The other seven issues moved by 0.02 or less from T3. At a top probability of 0.8 or more: 64.5% of items, agreement 93.8%; below, 58.7%.
- **Cities passing the nine-issue line, kappa alone:** B 2, T1 3, T3 3, T4 5 (New York, Lviv, Ciudad Juárez, Beijing, São Paulo). With the about-city line: 1, 2, 2, 4 (Juárez misses on about-city). Still failing under T4: London (economy 0.54, everyday prices 0.43), Hong Kong Chinese (government 0.47, economy 0.61 just under), Tunis (English has no issue with 10 reference items; French everyday prices 0.00, education 0.53), Saint Petersburg (economy 0.24), Tokyo (English everyday prices 0.47, Japanese government 0.58).
- **The 50 read items** (in sample): T1 and T3 give the judged-right label on 41, T4 on 40. B gets 17, but the 50 were drawn where B and the coders disagree, so B cannot score on the coders-right items.
- **Best version by the rule:** T4 (most cities passing on kappa alone).
- **Step 4 for T4:** active sampling needs 2,019 reference items against 2,100 random and costs more at every split rate ($155 against $136 at 25%). It still does not pay on this design.
- **How much to trust it.** The v2 lines were written after reading these same disagreements, so the gain is in sample and an upper bound. Each judged issue has 10 to 33 reference items in a group, so one or two items move a kappa by about 0.05 to 0.10; Beijing's Chinese housing (0.67), São Paulo's economy (0.66) and education (0.69) pass with little room, and Hong Kong's Chinese economy (0.606) fails just under the line. Nothing is published and no gate moves.

### 2026-12-14: What the break pass changed in the Jev tuning (PR 76)

A fresh thread ran the break and security passes over both rounds. No model was called and nothing was spent. Each change below has a test in `tests/test_news_jev_tune_break.py` that failed on the code as proposed.

- **The caps also read the committed cost log.** `run_jev.spent_so_far` now takes the largest of three counts: the folder's spend file, the token counts kept with its answers, and the rows of `logs/model_costs.csv` for the run's task (`jev_pilot` with `tuning` or `pilot`). Before, a session whose sync did not bring `work/news/jev/tune`, or a folder someone tidied up, started the tuning's $2 from zero. In the test, $0.82 more went out against a log that already showed $1.90. A cost-log amount that is not a number of dollars now stops the run. On today's data nothing changes: the files say $1.175 for the tuning and $2.791 for the pilot, more than the log's $1.156 and $2.777.
- **Output is booked at what replies use.** A batch booked 200 output tokens a request. The pilot's replies averaged 266 and the tuning's about 238. Output is free on this role, so no cost changed. At any output price a batch could have run past the cap: the test reached $2.46 on a $2 cap. A batch now books at least the most output tokens any stored or new reply used.
- **The report no longer waits for set-aside items.** An unusable reply is paid once and kept in `failed_*.jsonl`, and `jev-tune-label` never asks it again. `jev-tune-report` counted such an item as unanswered and would have refused forever. No item was set aside in either round.
- **Arm settings are checked.** An arm's name must be letters and digits, since it goes into file names, and must not be `B`, the report's name for the pilot's own run. `words` must be a whole number, 1 or more. With `words: 0` the step sent every article with an empty text and still paid for it.
- **The reading file is checked.** `jev-diagnose` refuses an item typed twice (it was counted twice) and a row whose two labels are not the drawn pair (it was counted under the wrong pair). The 50 committed rows pass. The step now reads the reading file at run time, not the path fixed when the module loaded.
- **Tests never read the repo's cost log** (`tests/conftest.py`).

Checked and left as it was: the pilot's own plan sends the same requests as before the refactor; the two folders keep separate budgets and locks; the $2 and the round 2 limit held (T4's run was approved at $1.30 against $0.80 already spent, and spent $0.37). The step 4 math matches an independent computation in all 14 groups for T3 and for T4. The largest chance of a draw is 0.04, so the uncapped form is exact here, and a simulation of the corrected shares shows no bias. The report and reading files hold no article text.

## One check of the tuned Jev (2026-12-14)

Cayden asked at 8:32 AM ET for one check of the tuned Jev from the tuning above to be prepared, with no spend of any kind: freeze the version, draw and freeze a fresh sample, write the pass line before any panel answer exists, and requote. Whether the check runs is his call. Every rule below was written before its result, and before any answer of the tuned Jev or of the panel existed on an item of the sample. Settings: `v3/pipeline/config/news_spec.yml` `jev_check`. Code: `news/jev_check.py` (pure functions) and `news/run_jev_check.py` (steps). What the steps found: `v3/docs/news/jev_check.json` and `JEV_CHECK.md`.

### 2026-12-14: The version under check, frozen

- **Jev.** Tuning arm T4, the best run of the tuning: tuned question set v2 (the nine published issues, "another civic problem" and "not a civic problem", with the four rules; tone and about-city worded as in the pilot), model `jev-1.14.0`. For each article Jev reads the city, the outlet, the page's title as the headline, the page's own summary line when it has one, and the first 300 words of the page's text (two CJK characters count as one word). That is exactly what T4 read; "headline plus 300 words" is short for it.
- **How it is frozen.** `jev_check.version.fingerprint` is the sha256 of the three questions as sent (with `{city}` in place of the city's name), the input rule and the model. Every check step rebuilds it from the config and stops when it differs. A changed option, rule, wording, word count or model is a different version and needs a new check; the fingerprint may only change together with a line here saying why. This also closes the open item of the tuning's break pass (answers did not record which wording they were asked with): the run step must store the fingerprint on every answer.
- **The reference.** The panel under the tie-break design fixed on 2026-12-13, unchanged: Fable and Astra at High on every article, Gemini at Extra where they do not give the same usable answer on about-city, category or tone, plus the audit. Each model reads up to 1,000 words with the trial's prompt (`config/prompts/panel.txt`), word for word. `jev_check.panel.fingerprint` covers the prompt file, the three models and efforts, the trigger fields and the audit rule. Cayden's open question on Gemini's effort is not decided here; a different effort is a new fingerprint and a line in this file.
- **The panel answers the codebook, not the tuned wording.** The panel gives one of the codebook's 13 labels. Each model's label is cut to the site's 11 first (culture, technology and community become "another civic problem"), then the majority is taken, as the tuning did with the coders. The other choice was to give the panel Jev's tuned option text. Not taken, for three reasons. The site describes the codebook, so the reference has to be the codebook: a tuned boundary that drifted from it (v2 moved budgets and foreign policy, for example) must show up as disagreement, and it could not if both sides read the same tuned text. The trial's costs, its effort rule and the 25% disagreement rate behind every quote were measured with this prompt. And the same panel answers serve the rebuild, which keeps 13 labels. The cost of this choice: a disagreement can come from a boundary the codebook leaves open, not from Jev misreading an article. The report must therefore list Jev's disagreements with the reference by pair of labels, so a boundary effect can be told from scattered error.
- **The tie-breaker's trigger stays on the answers as given** (13 labels, three fields), as the design says. Where Fable and Astra give two different labels that cut to the same one, Gemini still reads the article. That costs a few reads and keeps the 13-label reference identical to the full panel's.

### 2026-12-14: The sample rule (written before the draw)

- **Who is sampled.** The 10 pilot cities, every language group that decides a city (a language with at least 3,000 labeled items there, as everywhere in the news method): 14 groups. 150 articles a group.
- **Never drawn:** every item of the pilot's arms A, B, C and D. That is every item a coder, the Jev pilot or the tuning was given (the tuning read arm B, the same items as arm A; the panel trial's 20 items and the 50 disagreements read in step 1 are among them). Arms C and D were random draws the tuning never read; they are left out anyway, so that no article of the check has been through any Jev run.
- **How an article is drawn.** Each group has a line of 1,000 draws. Draw number t picks a month, then one of the outlets present that month, then one of that outlet's articles of that month, each from `sha256("<seed>|<city>|<language group>|<t>|<month, outlet or article>")` modulo the number of choices. Months and the outlets present come from the whole labeled pool of the group; the article comes from those not used before. A draw that lands on an outlet-month whose articles were all used before is void: it is passed over and counted. The seed is `och-v3-jev-check-2026-12-14`. The line depends on nothing but the seed, the group's name and the pool files, and uses no random number generator, so any machine rebuilds the same line.
- **Why not a plain random sample of articles.** The site's line counts every outlet present the same within a month and every month the same, and the spec weights Jev's figures to that. A plain random sample has to be weighted to it afterwards, and a few large outlets hold most articles, so most of the 150 would carry little weight. The draw step reports, per group, how much of a plain sample's weight would survive (`plain_sample_effective_share`, from the spread of the pool's weights, before any draw). Drawing by the site's own weighting makes every draw count the same, so nothing is weighted afterwards.
- **The sample** is the first 150 different readable articles in the line. An article drawn again before the sample is full counts as often as it was drawn (`hits`): every draw is one unit of the site's weighting, and dropping repeats would count small outlet-months for less than the site does. The walk stops at the draw where the 150th different readable article first appears.
- **Readable** means what it meant in the pilot and the tuning: the same fetcher, honoring robots.txt and crawl delays, live page first and the Internet Archive's copy when the live page cannot be read. The text is fetched from Cayden's Mac, which reads more pages than the cloud. A page that could not be read, or that its site's robots.txt does not let the fetcher ask for, is passed over and counted by reason. So the check speaks for articles whose text can be fetched, which are the only ones Jev can label in a rebuild. How far the label mix of the readable articles differs from the mix of all articles drawn is reported per group against the spec's unreadable-pages lines (0.10 total, 5 points an issue), from the headline labels, before any answer. It does not decide.
- **A group that cannot reach 150** within its 1,000 draws is not filled from elsewhere. Nothing is frozen until every group is settled, and a short group is reported.
- **Frozen means:** the hash of the whole line (`order_sha256`) and, after the fetch, the hash of the sample (every article's id, hits and the hash of the text read) are committed in `jev_check.json`. The draw step rebuilds only the same line and refuses any other; the freeze step refuses a sample with another hash. The line and the pages hold addresses and article text, so they stay in the private bucket (`work/news/jev/check`). Jev and the panel must read the frozen text, never a page fetched again.

### 2026-12-14: The pass line (written before any panel answer)

No new threshold. The lines are the ones fixed on 2026-12-13 in `news_spec.yml`, applied to the frozen sample with every draw counting the same.

A **language group** passes when all of these hold:

1. **It is finished.** Every sampled article has an answer of the tuned Jev, or a reply that could not be used, and was put to Fable and Astra. An unusable Jev reply is not asked again; it counts as an answer that agrees with nobody and as an article Jev does not keep. (Amended the same day by the break pass, before any answer existed: Gemini must also have been asked about every article the design gives it in the group. See "What the break pass changed in the batch paths and the Jev check prep" below.)
2. **The panel is trusted there** on about-city and on category (spec D4): every pair of panel models at kappa 0.61 or more on at least 50 articles both answered, with the pairs that include Gemini measured on the articles it read, weighted by one over their chance of being read. Category is taken on the site's 11 labels, since that is what the check uses; the 13-label figure is reported beside it.
3. **About the city.** Jev's "mainly about the city" against the panel's "mainly": precision 0.85 or more and recall 0.85 or more. Articles where the panel has no majority are left out and counted.
4. **The nine published issues.** Each issue with at least 10 reference articles in the group has a one-against-the-rest kappa of 0.61 or more against the panel's reference, and at least one issue is judged. "Another civic problem" and "not a civic problem" do not decide on their own; an article Jev files under either when the panel names an issue counts against that issue.

A **city** passes when every language group that decides it passes. The **check** passes when at least 8 of the 10 cities pass, the line the Jev pilot was held to, so the tuned version is not judged by an easier one. A group where the panel is not trusted is not judged: its city does not count as passing and is listed apart, so a failed reference is not read as a failed labeler.

**Reported beside every figure, not deciding:** a 95% interval (2,000 bootstrap draws within the group, seed `och-v3-jev-check-bootstrap-2026-12-14`) and how the figure reads against its line: clear pass (the whole interval at or over the line), clear fail (the whole interval under it), or within noise. The verdict uses the figure alone, as every gate on the site does. The reading is there because 150 articles a group cannot settle every issue; the next entry says how much they can settle.

**What the check does not decide.** Whether the tuned Jev goes into a rebuild is Cayden's call from the report. The rebuild itself applies these same lines city by city to its own sample.

### 2026-12-14: What the category line can show, rule (written before it ran)

Before any answer exists, simulate what the category part of the pass line does to a labeler of a known quality, so a pass or a fail can be read for what it is worth. `news jev-check-power`: in each simulated sample, a group's reference labels are drawn from its own label mix (the labeler's headline labels over the group's line of draws, cut to the 11 labels), and the labeler gives the reference label with probability k and otherwise a label drawn from the same mix, which makes its true one-against-the-rest kappa k on every label. The line is applied as written. True kappas 0.65 to 0.90, 150 and 300 articles a group, 4,000 samples each, seed `och-v3-jev-check-power-2026-12-14`. About-city and the panel's own agreement are taken as passed, so real chances are lower. Report only: no line moves on it.

### 2026-12-14: What the category line can show, result

From `jev_check.json` (`power`), 4,000 simulated samples a row, each group with its own label mix:

| True kappa on every label | Check passes at 150 a group | Cities passing, mean | Check passes at 300 a group |
| --: | --: | --: | --: |
| 0.65 | 0.0% | 1.5 | 0.0% |
| 0.70 | 0.6% | 3.9 | 0.2% |
| 0.75 | 36% | 6.9 | 41% |
| 0.80 | 93% | 9.0 | 96% |
| 0.85 | 99.9% | 9.8 | 100% |

- **Read a pass as strong and a fail as weak.** The line asks every judged issue in every deciding group to reach 0.61, in 8 of 10 cities. That is about 60 kappas, each from 10 to 40 reference articles, all of which have to land on the right side. A labeler whose true kappa is 0.70 on every issue, well over 0.61, almost never passes; one at 0.75 passes about one time in three. Only a labeler at about 0.80 or better on every issue passes reliably. So a pass says a lot, and a fail does not by itself say Jev is under 0.61 anywhere: the per-issue intervals and readings (clear fail or within noise) say that.
- **300 a group does not fix it.** More articles tighten each kappa, but more issues reach the 10-article count and have to pass (6.4 judged issues a group at 300 against 4.3 at 150), and the two nearly cancel. The larger sample buys narrower intervals per issue, not a fairer verdict.
- **No line was moved.** The lines are the news gate's own, and the rebuild will apply them the same way to each city. Whether a line that judges many small figures at once is the right one for the rebuild is the same question as the steady-outlets proposal of 2026-12-13, and Cayden's to decide. It is told to him with the quote.
- Limits of the simulation: one true kappa for every label, errors spread by the label mix, the headline labeler's mix standing in for the reference's, about-city and the panel's own agreement taken as passed. Real chances of passing are lower.

### 2026-12-14: Astra's trial cost against OpenAI's usage page

Cayden signed in to OpenAI on the Mac, and its usage page for 2026-12-13 was read there. This closes the open item under "Panel trial at High and Extra".

- **The token counts match exactly.** 40 requests, 69,072 input tokens, 2,541 output tokens, on the page and in `panel_trial.json`.
- **The bill does not: $0.79 against the $0.654 recorded.** The page bills 68,952 of the input tokens as cache writes at 1.25 times the input price ($10 a million against $8), and nothing was read back from the cache. This API caches every prompt of 1,024 tokens or more unless a request says otherwise, and its newer models charge for the write. No panel prompt is ever sent twice, so the write buys nothing here. The trial's true total is about $5.77, not $5.63. The stored rows keep the cost they were given; this entry is the correction.
- **The request now says so.** `models.yml` `ref_c` has `request_extra: {prompt_cache_options: {mode: explicit}}`, sent with every request, single or batched: the API then caches only where a request marks a point, and ours mark none. `request_extra` is config, so the code still names no provider, and it cannot replace a field the code sets. This setting is from the provider's own page and **has not been sent to the API yet**: the first Astra request of any run is its test.
- **The cost code counts cache writes.** `price_per_mtok` can carry a `cache_write` price (ref_c: $10). A reply's `usage.prompt_tokens_details.cache_write_tokens` is stored with the answer and priced at it. A reply that gives no such count is priced as if every input token had been written, and the worst case a spending line books for a request uses the dearer input price: a missing number must not lower what a run thinks it has spent. With these the trial's 40 requests price at $0.79 (`tests/test_news_batch_items.py`).
- If the setting does not take effect, Astra's share of any quote is about a fifth higher. The quote says so beside the figure.

### 2026-12-14: Batch paths for all three panel models

Cayden (8:32 AM ET): build the Google and OpenAI batch paths so the batch-price quotes are real. Until now only the `messages` shape had one, and it sends many headlines in one request for the labeler. The panel sends one request an article.

- **One path, three shapes.** `batches.submit_items`, `collect_items` and `cancel_items` send one request per item on `messages`, `chat_completions` and `generate_content`. The body of each batched request is built by the same function as a single request (`models.request_body`), so a batch sends the bytes the trial sent, effort included. The labeler's own batch path is unchanged.
- **How each API takes a batch** (from the three providers' pages, read 2026-12-14): one request with every item in it (`messages`); a file of request lines uploaded first, then a batch that names the file, with replies in an output file and an error file (`chat_completions`); one request with the items inline, and the replies inline in the batch's state (`generate_content`). The addresses are in `models.yml`.
- **A batch is created at most once.** Before a create request goes out, an intent file is written with the items it carries. It becomes the batch's state file only when the batch id is stored. If the reply to a create request is lost (no reply, a gateway error, a reply that cannot be read), nothing is sent again blindly: on the two APIs whose batches can carry a reference of ours the batch is looked up by it and adopted, or the intent is dropped once ten minutes have passed with no such batch; on `messages`, whose batches carry no reference, the folder refuses further submits until someone settles the intent by hand (`adopt_intent`, `drop_intent`). An item in an intent or in a batch not yet collected cannot be submitted again.
- **Collecting twice adds nothing.** A finished batch's replies are written to `results_<id>.jsonl` in one step, then the batch is marked collected. Every item gets a row: answered, with the reply's text, token counts and cost at the batch price; or failed, with a short reason from the API's own error code (never its message, which can repeat the article) and whether the API answered it.
- **Where the key goes.** Only to the configured batch addresses, each of which must be https and on the batch endpoint's own host. A batch id or file id in a reply must be letters, digits, `_` or `-` before it becomes a file name or part of an address, and a results address must be on that host. Redirects are followed only to the same host, as before.
- **Inline replies are matched by their key.** If an API version returns them without keys they are matched by position only when there is exactly one reply per request (the provider documents that order), and the batch's state records that it was matched that way. Otherwise nothing is collected.
- **What was run and what was not.** 70 tests against stand-ins that answer the way the providers' pages describe. Live, one free request each: the batch list of the Google and the OpenAI account was read through this code with our keys (both empty, HTTP 200), which confirms the list addresses and that the keys are accepted. **No batch has been created, read back or cancelled on either API.** The first real use should be a batch of a few items, read back before anything larger goes out.
- **Not built:** the step that asks Jev and the panel about a sample and books each request on the shared spending line before a batch goes out (`panel.worst_case_usd(..., batch=True)` gives the figure to book). That step runs only on Cayden's word. Large inputs for `generate_content` go inline in several batches of at most 15 MB; its file input is not built.

### 2026-12-14: What the break pass changed in the batch paths and the Jev check prep (PR 79)

A fresh thread ran the break and security passes over PR 79 at `1e3863a0`. No model was called, no batch was created, no page was fetched and nothing was spent. Each change below has a test that failed on the code as proposed (`tests/test_news_batch_items_break.py`, `tests/test_news_jev_check_break.py`). No threshold, seed or sample rule changed, and the frozen line and its hash are untouched.

**The pass line** (changed before any answer of Jev or of the panel existed on a sampled article):

- **A group is finished only when Gemini has been asked about every article the design gives it there:** the ones where Fable and Astra do not give the same usable answer, and the audit's. Rule 1 asked only for Jev, Fable and Astra. An article the two differ on has no reference until the third has read it, and an article with no reference is left out of Jev's figures, so a group reported while some of those reads were still out was judged on its easy articles. In the test, a group with 19 disputed safety articles still waiting counted as finished, trusted and passing (safety kappa 0.95 on 11 articles); with them read, Jev is wrong on 20 of 30 and the kappa is 0.44. At the trial's 25% disagreement the 50-read floor happens to close this, because Gemini has read 50 articles only once it has read them all; from 26% up it does not. `group_result` now works out Gemini's articles itself from the two readers' answers and the audit order, reports how many are waiting (`tie_breaker_not_asked`), and refuses reads or chances that are not the design's. A reply Gemini could not give counts as asked, as it does for the other two; that article has no majority and is left out and counted, as before. The change can only turn "finished" into "not finished yet". It cannot make a group pass.
- **The verdict is read against the frozen list of cities and groups** (`check_passes(by_city, min_cities, deciding)`, with `run_jev_check.deciding_groups()` from the report). It was read off whatever results were handed in: a city with one of its two deciding groups listed passed on that one, and cities with no result yet counted as failed, so a half-finished run could report a final "fails". Now a city passes only with a passing result for each of its deciding groups, a city or group with no result yet keeps the verdict open, and a result for a group outside the frozen list is refused.

**The check's steps:**

- **The page's group tables were wrong.** A group is named `city|language`, and the bar ended the table cell. In `JEV_CHECK.md` as committed, every number of the line-of-draws table sat one column to the right of its heading (Beijing's 10,758 pool items under "Used before") and the last column, the void draws, was dropped. The name is now written as one cell. `jev_check.json` was right throughout. A test holds the committed page to what the committed report renders to.
- **"Median" in the power table was the upper of the two middle groups** of 14. It is the median now. The free power step was run again: seven median figures in the report move, by up to two points on the page (24% to 22% at kappa 0.65 and 150 a group). Every other figure, including each one in the result entry above, is identical.
- **A version or sample rule changed after the draw stops every later step.** The steps compared the config with `news_spec.yml` only. A version changed in both went on with the old line while the report kept naming the old version, and a changed `items_per_group` froze that many while the report said 150.
- **`frozen_sample()`** gives the sample with each page checked against the text hash frozen with it. The quote reads from it, and the run step must: once the sample was frozen, "never a page fetched again" had nothing behind it. `candidates.jsonl`, which holds the addresses and is not under the line's hash, is checked against the line (every article has a row that names the group, month and outlet it was drawn from).
- **A line that ran out is said to need a decision.** Both steps told the reader to run the fetch again, which cannot help. A quote without the panel trial's answers stops in words.

**The batch paths:**

- **One run at a time on a folder** (a file lock, as the pilot and the panel trial have). Two submits started together both passed the "nothing open" check, and each created a batch for the same items.
- **A lost create is never read as no batch.** The ten-minute wait counted from when the intent was written, so a slow upload used it up; it now counts from the create request and from the moment the attempt ended in doubt. Any 5xx or a 408 keeps the intent: before, a 520 or a 507 dropped it, and the items could be sent again while a batch for them existed. A reply cut off mid-way is a lost reply, not a traceback. The account's batch list must be read whole, and in a shape the code knows, before it can prove there is no batch; a list longer than the pages read, or a reply the code cannot read, leaves the intent in place. `check_lookup` asks the list for the folder's own batches by their reference. **Run it after the first small real batch, before anything larger:** the lookup has only met stand-ins and two empty lists.
- **A batch id the folder already holds does not overwrite that batch's state**, at create or at adopt.
- **Each request's id carries a hash of its item** (`q0000012-<16 hex>`). With ids that only counted, a batch adopted by hand under the wrong id gave items another item's answers with no warning. Replies whose ids are not the batch's own now stop that batch's collect.
- **Rows matched by position say so** (`matched_by: position`). The entry above says the provider documents that inline replies keep the request order. The provider's pages read for this pass on 2026-12-14 do not say it. The code needs position only when replies come back without their keys; if a real batch does, treat those rows as unconfirmed until one known item has been checked by hand.
- **Smaller ones.** A tag passed with a submit cannot replace a row's own field (`cost_usd`, `ok`). A token count that is not a number (`1e999`) marks that reply unreadable; it used to stop the whole collect, every time. Gemini's thinking tokens are also taken from the reply's total when it does not list them, so a missing count cannot lower a cost. One batch that cannot be collected no longer holds back the others, and `cancel_items` asks every batch before it names the ones that refused.

**Security:**

- **The key could reach an error message.** Error text quoted the first 300 bytes of an API's reply, and a reply that repeats the request's headers would have put the key in a traceback, a log or a pull request. The key is now cut out of a reply before it is quoted, for every request of the item paths. The labeler's older batch path (the first half of `batches.py`, not part of this change) still quotes replies as they come: open item.
- **Results addresses and redirects must be plain.** The check reads an address with one reader and the request is sent by another. Addresses with a name before an `@`, a backslash, a space or a line break passed the check (`https://evil.example\@<the API's host>/...`). None could be made to send the key to another host in testing, because the sender then looks for a host name that does not exist, but the check no longer rests on that. Redirects are held to the same rule, and an address that cannot be read is refused where it used to raise from inside the request.
- **A key passed in by a caller is cleaned** like one from the environment (a trailing line break went out in the header).
- `/security-review` was run over the whole branch and reported nothing at its bar.

**Checked and left as it was.** The power table reproduces exactly from the committed label mixes and seed. The report and the page hold no address, item id, article text or account balance; `work/` is git-ignored, and lock and temporary files are not synced. An unusable Jev reply counts against Jev (eight of them take a safety kappa from 1.0 to 0.82 and recall to 0.92 in a test group). The draw refuses a changed pool, and the fetch and the freeze refuse a changed line or a sample with another hash.

**Not checked, and open items.** No batch has been created, read back or cancelled on any API: every batch behaviour above is against stand-ins written from the providers' pages. Whether the chat API takes `prompt_cache_options` in a batch, and how a batch prices cache writes, is untested. The line's hash was not rebuilt from the pool by this pass (that needs the labeled pool from the bucket, and the pass made no call to it), and the bucket's access settings were not looked at again. The lock does not reach a second machine working on a copy of the folder; only the spending line stands between two machines. A batch whose final state has a name the code does not know stays "in progress" until someone looks. A Gemini batch that ends failed or cancelled is booked as unbilled, which the provider's pages do not confirm. Request files and results stay with the providers until they expire (about a month); nothing deletes them. An article whose site rules could not be read at fetch time counts as unreadable at the freeze, like any failed fetch, under its own reason.

### 2026-12-14: Two lines ran out on the Mac; they are asked for once more from the cloud (written before the second ask)

The Mac's fetch asked for 4,629 articles and read 2,415. It filled 12 of the 14 groups. Two lines ran out, so by the sample rule nothing was frozen:

- **Saint Petersburg (Russian).** The line holds 987 different articles from seven sites. 914 were asked for and none could be read: 872 unreadable pages and 42 whose site's robots.txt could not be reached. 73 had no row when the run was stopped. The same seven sites were read from the cloud in the pilot (2,152 of 2,794 pages, 77%), and 28 pages asked for from the cloud on 2026-12-14, four a site, read 20. So the rule's reason for fetching from the Mac, that it reads more pages than the cloud, is false for this group.
- **Tunis (English).** The line holds 810 different articles, 804 of them from one outlet, the TAP agency's English site. 716 were asked for and 3 could be read; 94 had no row. In the pilot's cloud fetch that site's robots.txt could not be reached for any of 599 pages, and four pages asked for from the cloud on 2026-12-14 gave the same.

**The rule, added before the second ask.** A group whose line ran out on the Mac is asked for once more from the cloud: the same fetcher, the same robots.txt and crawl-delay rules, the same frozen line. The second ask covers every article of that line without a readable page, except those a site's robots.txt refuses. An article is readable when either ask read it. The sample is still the first 150 different readable articles in the line, and no article from outside the line is used. `news jev-check-fetch --again <group>` does it. It refuses a group whose line has not run out and refuses once a sample is frozen. The second ask's pages are kept in their own file beside the first ask's, so what the Mac found stays on record, and the report says which groups were asked twice. The cloud cannot reach the Internet Archive, so a page read on the second ask is the live page.

**Why only the lines that ran out.** Asking again for every unreadable page of all 14 groups would also be a fair rule. It would change the 12 samples the written rule already settled, for a gain of a few readable pages a group. The smaller change to a rule written before the draw was taken. Its cost: in a full group, an article only the cloud could have read stays unread, and is counted as unreadable there as before.

**Not changed:** the line and its hash, 150 articles a group, the 1,000 draws. What happens to a group that is still short after the second ask is a separate decision, recorded below when it is made.

### 2026-12-14: A two-stage run with a stop rule (Cayden 10:37 AM; written before any answer exists)

Cayden: a reference label is final as soon as Fable and Astra agree. So run the check in two stages, and after the first work out the best result Jev could still reach. If the check can no longer pass, stop and report what the settled articles show; otherwise run the second stage. He asked for the bound to be checked against the code's majority and unclear rules, for what a methods reviewer could object to, and for the cost under each outcome.

**The two stages.** Stage 1: the tuned Jev, Fable and Astra on every sampled article. Stage 2: Gemini on the articles the design gives it, which are the ones where Fable and Astra do not give the same usable answer on a trigger field, and the audit's. The tie-break design already runs in this order, because Gemini's articles are known only once the other two have answered. Nothing about the panel, its prompt, the trigger, the audit or the pass line changes. When Stage 2 runs, every label and every figure is the one the design gives in a single run.

**What Stage 1 settles** (read from `reference.majority`, `reference.about_city_scores`, `reference.category_scores` and `jev_check.group_result`):

- *An article's reference, field by field* (about-city; category on the site's 11 labels, after the cut). Where Fable and Astra give the same usable label, that label is the reference whatever Gemini answers: the reference needs two models, and a third answer can neither outvote two that agree nor tie with them. This holds per field. An article goes to Gemini when the two differ on any trigger field as given, so an article sent for its tone, or for two codebook labels that are cut to the same site label, has a settled category all the same.
- *An open field*, one where the two do not give the same usable label, ends as Fable's label, as Astra's label, or as unclear. It can never become a label neither of them gave. It is unclear when Gemini gives a third label or no usable answer, and always when neither Fable nor Astra gave a usable one. An article whose reference is unclear on a field is left out of Jev's figures for that field.
- *Fable and Astra's own agreement* (their kappa over every article, spec D4) is final. Gemini's agreement with each of them is not known yet.

**"Jev matches the reference on every open article" is not a valid bound as it stands.** That reading was checked first. Two of the code's rules break it:

1. An issue is judged only once the reference holds 10 articles of it. Letting Jev match on every open article can lift an issue from 9 reference articles to 10 and have it judged, and it can fail there on its settled articles, while another set of Gemini answers leaves it at 9, not judged, and the group passes. So matching everywhere is not always the best case for the group, and a rule built on it could stop a check that could still pass.
2. The reference of an open article can only become one of the two labels given, or unclear. Where Jev's label is neither, the best that can happen is that the article drops out, not that Jev is counted right. Assuming a match there is too generous. That errs on the safe side, but it is not what can happen.

**The bound used: each figure at the highest value any answers of Gemini could give it.**

- *About-city.* An open article that Jev keeps counts as a correct keep when Fable or Astra said "mainly", since Gemini saying the same makes it one. Every other open article is left out of the figure. A correct keep raises precision and recall together, a wrong keep can only lower precision, a missed article can only lower recall, and anything else changes neither. So this is the best case for both at once, and one set of Gemini answers reaches it.
- *An issue's kappa.* An open article counts as an agreement wherever some answer of Gemini makes it one: Jev names the issue and Fable or Astra named it too, or Jev names something else and Fable or Astra gave another label than the issue. Otherwise it is left out. With the four counts of the two-by-two table written a (both say the issue), b, c (one says it) and d (neither), kappa is 2(ad - bc) / ((a + b)(b + d) + (a + c)(c + d)). It never falls when a or d grows, and where it is zero or more it never rises when b or c grows. So no answers of Gemini give that issue a kappa at or over the line unless this case does.
- Hits weigh these figures as they weigh the final ones.

**A group can still pass** only when all four hold:

1. Fable and Astra are trusted with each other on about-city and on category: their kappa is 0.61 or more on at least 50 articles both answered. This is final after Stage 1.
2. Best-case precision and best-case recall both reach 0.85.
3. Every issue that already has 10 settled reference articles reaches 0.61 in its best case. An issue with fewer settled reference articles does not count against the group, because it may end up not judged.
4. At least one issue can still reach 10 reference articles and reaches 0.61 in its best case.

Gemini's own agreement with the other two is taken as good enough, and each figure is taken at its own best case even where no single set of Gemini answers gives all of them together. Both choices can only let Stage 2 run where it might have been skipped. Neither can stop a check that could still pass.

**The stop rule.** It is applied once, when Stage 1 is complete for every sampled group: every article has an answer of the tuned Jev, or a reply that could not be used, and was put to Fable and Astra. No article is asked again before the rule is applied. A city can still pass when every language group that decides it can. If fewer than 8 cities can still pass, the check has failed whatever Gemini would answer: Stage 2 is not run. Otherwise Stage 2 runs whole, for every group, and the pass line is applied as written. There is no other stopping point and no judgment in the rule: `jev_check.stage_one` and `jev_check.stop_decision` compute it, and `news_spec.yml` `jev_check.stages` switches it on. The rule uses no number of its own, only the pass line's.

**What a stop reports.**

- The check's verdict: failed. That is certain, not an estimate, since no answers of Gemini could have changed it.
- Each city as one of: cannot pass because of Jev's figures; cannot pass because Fable and Astra do not agree enough for a trusted reference there, which says nothing about Jev; or could still have passed, which stays undecided because Stage 2 was not run.
- Per group and issue, Jev's figures on the settled articles, with how many articles were left open, under the words "the easier articles". These are not figures against the pass line. The articles two models agree on are easier for any labeler, so the figures will be higher than the whole sample would give, and the report says so beside them. No group and no city is passed on them. This keeps to the break pass's amendment above: a group is finished only when Gemini has read every article the design gives it, so a stop finishes no group. It can only say that the check as a whole cannot pass.

**What a methods reviewer could object to.**

1. *A stopped check never measures the reference.* The three-model agreement (D4 with Gemini, alpha, the audit) does not exist after a stop. The settled figures rest on two models agreeing, and whether the panel would have been trusted in a city stays unknown.
2. *A stop gives the overall verdict and loses the city-by-city one where it matters.* Cities that could still have passed are left undecided. If the reason to run the check is to learn which cities the tuned Jev is good enough for, a stop answers that only for the cities that cannot pass.
3. *The easier-articles figures can be misread.* They are conditional on agreement between two models and on the check having stopped, they sit higher than whole-sample figures would, and they must never be quoted as validation or set beside 0.61 and 0.85 as if they were.
4. *Looking at Jev's answers before deciding whether to finish the reference is optional stopping.* The answer here is that the rule stops only when the verdict is already certain, was fixed before any answer, and is computed by code. It cannot change a verdict, so no error rate moves. The descriptive figures after a stop are still conditional on the stop.
5. *The bound is a best case, not a likely one.* The rule stops only on a clear failure and will run Stage 2 in cases where a pass is very unlikely. A rule that stops on a probability would stop more often and could stop a check that would have passed. Not taken.
6. *The rule inherits the pass line's strictness.* The power result above says a labeler at a true kappa of 0.70 on every issue almost never passes. A stop therefore says "this line cannot be met", exactly as a full fail would, and no more: it does not say Jev is under 0.61 on any issue.
7. *The stages run at different times.* Gemini never sees another model's answer or Jev's, and the model ids are pinned, but a model served under the same id can change between two batches. That is true of any run in batches.

The cost under each outcome is in the result entry below.

### 2026-12-14: Tunis (English) is short after both asks and is set aside; the other 13 groups are frozen (written before the freeze)

**What the second ask found.**

- **Saint Petersburg (Russian).** The cloud read 184 of the 250 articles it asked for. The group has its 150 articles within the first 202 draws of the line, and all 150 were read on the second ask, from the live page.
- **Tunis (English).** After both asks, 3 of the line's 810 different articles are readable. 804 of the 810 are from one outlet, the TAP agency's English site. On the second ask that site's robots.txt could not be reached for 803 articles, as in the pilot, and 4 other pages could not be read. The Mac had asked for the live page and then the archived copy. Every article of the line has now been asked for. The line used all 1,000 draws and the group is 147 articles short.

A fault in the fetch step was found on the way and fixed with a test that fails without the fix: a line whose site's robots.txt never answers kept reading as "not asked for yet" from one run to the next, because each round dropped the earlier rounds' rows for that site. It could not change which articles are readable.

**Why no third ask and no longer line.** The line is drawn the way the site weighs news: months count equally, and outlets equally within a month. This group's pool is 7 outlets over 83 months but only 103 outlet-months, so in most months the one outlet is the only one present. A longer line draws the same site. Its pages are unreadable from both machines and from the archive. Nothing free is left to try.

**The options.**

1. *Set the group aside and leave the pass line as written.* The 13 full groups are frozen. Tunis is decided by its French and its English group, the pass line asks for every deciding group, and one of the two has no sample, so Tunis cannot pass. The check then passes only if 8 of the other 9 cities do. Tunis's French group is run and reported, and Tunis is reported as not judged in English.
2. *Judge Tunis on French alone.* This changes which groups decide a city after the line was drawn, for one city, because of what could be read. It is defensible (the published Tunis news voice would then also have to rest on French alone, or be hidden), but it moves the line for one city.
3. *Hold the freeze.* Nothing else is waiting on a fetch, so this only delays.
4. *Fill the group from somewhere else* (articles outside the line, another outlet mix, fewer than 150). Not considered further: each one replaces the sample rule with a choice made after seeing what could be read.

**Taken: option 1.** It moves no line and lets no city pass that the written rule would not. It makes the check harder to pass, not easier: `jev-check-power` is run again after the freeze and reports the chance of a pass with Tunis never passing beside the figures for ten cities. The choice between 1 and 2 was put to Cayden on a card at 10:48 AM and is his. The freeze goes ahead on option 1 while the card is open because the frozen sample is the same 13 groups under both. If he picks 2, only how Tunis is judged changes, and that entry is written here before any answer exists. If he picks 3, the frozen block is taken out again; no model has been asked anything.

**In the code.** `news_spec.yml` `jev_check.sample.set_aside` names the group. `news jev-check-freeze` accepts a group there only when it was asked for twice, its line ran out, and no article of it is waiting. A full group, or one asked only once, is refused. `jev_check.check_passes` and `jev_check.stop_decision` take the set-aside groups: such a city is listed as not sampled, never as passing and never as still open, so the verdict and the stop rule count it as a city that cannot pass. The run step must pass `run_jev_check.set_aside_groups()` to both.

**What this does to the two-stage rule above.** Nothing in the rule changes. With Tunis unable to pass, the check stops after Stage 1 as soon as two of the other nine cities cannot pass.

**Confirmed (2026-12-14, 1:16 PM ET).** Cayden chose option 1 on the card: set English aside and keep the pass line. That is what was frozen, so the sample, its hash, the spec and the code are unchanged. Tunis is not judged on French alone. No answer of any model existed when he chose.

### 2026-12-14: Results: the frozen sample, and what each outcome of the two-stage run costs (nothing spent)

**The frozen sample.** 1,950 articles in 13 groups, 150 a group (1,978 draws, since an article drawn twice counts twice). Sample hash `8845f10a48f53e31...`, in `docs/news/jev_check.json` with every group's counts. 1,650 pages were read live and 300 from the archive. Saint Petersburg's 150 were all read on the second ask. In every group the label mix of the articles read is within the spec's lines of the mix of the articles drawn (largest shift 0.070, Hong Kong Chinese). Tunis (English) is set aside as written above. No article text, address or id is in the repo: the pages are in the private bucket.

**What the line can show with Tunis unable to pass** (`jev-check-power`, the same simulated samples as before). A labeler whose true kappa is 0.80 on every issue passes the check 78% of the time, against 93% with ten cities. At 0.75 it is 17% against 36%, and at 0.85 it is 99%. The check is harder to pass than the ten-city figures said. No line was moved for it.

**The cost under each outcome** (`jev-check-quote`: the trial's token counts on what each of the 1,950 articles would send; list prices; in brackets the 95% bound from resampling the trial's articles). How often Fable and Astra differ is not known before the run, so Stage 2 is priced at three shares.

| | Batch price | Standard price |
| :-- | --: | --: |
| Stage 1: Fable on every article | $28.06 | $56.12 |
| Stage 1: Astra on every article | $15.25 | $30.50 |
| Stage 1: the tuned Jev (no batch price) | $0.20 | $0.20 |
| **Stopped after Stage 1** | **$43.51** ($46.16) | **$86.82** ($92.12) |
| Stage 2: Gemini, the two differ on 10% | $54.35 ($67.78) | $108.70 ($135.55) |
| Stage 2: Gemini, the two differ on 25% | $82.89 ($105.72) | $165.78 ($211.45) |
| Stage 2: Gemini, the two differ on 50% | $152.38 ($196.58) | $304.77 ($393.16) |
| **Both stages, 10%** | **$97.86** ($113.55) | **$195.52** ($226.91) |
| **Both stages, 25%** | **$126.40** ($150.15) | **$252.59** ($300.10) |
| **Both stages, 50%** | **$195.89** ($241.13) | **$391.58** ($482.06) |

- Running both stages costs what the single run costs. The tie-break design already asks Gemini only once the other two have answered, so the stop rule adds no request. It can only save Stage 2, which is all of Google's share and between 56% and 78% of the whole.
- Astra's figure assumes its cache setting works. If it does not, its share is $18.55 at the batch price and $37.09 at the standard price.
- The trial had 20 articles and 5 disagreements, so the Stage 2 figures are the least certain. The share that applies is known as soon as Stage 1 is in, before any Google money is needed.
- Not in the figures: a request that fails and is sent again. Each batch can take up to a day, and Stage 2 can only be sent once Stage 1 is back.
- The run step itself is not built. Building and running it is Cayden's call.

### 2026-12-14: What the second break pass changed (the second ask, the group set aside, the stop rule)

The same fresh thread ran the break and security passes over the three commits that followed its first pass (`d0df449d`, `e5881b5e`, `41c5cae3`): the second ask, the group set aside, the two-stage run with its stop rule, the frozen sample and the quote. No model was called, no page was fetched, the bucket was not read and nothing was spent. Each change below has a test that failed on the code as proposed (`tests/test_news_jev_check_stages_break.py`). No threshold, seed or rule changed. The frozen sample and its hash, the power figures and the quote are untouched.

**Changed:**

- **A second ask could rewrite the first ask's file.** The rule above keeps the second ask's pages in their own file "so what the Mac found stays on record". That held only while no other group had pages left to fetch. The fetcher takes every row marked "rules could not be read" out of a file it is given and asks again for what it is handed. A run that asked a group again and, in the same run, still fetched for another group handed it the first file: the first ask's rows for the group asked again were asked for from the second machine and written back as the first ask's, or deleted, and naming the group with `--again` once more was then refused ("has not run out on the first ask"). The fetcher now takes a list of articles whose rows it leaves alone (`fetch_all(..., keep=)`), and the step names the articles of every group asked twice whenever it writes the first file. As recorded, this cannot have happened in the real run: the other twelve groups were full before the cloud asked, so the cloud's runs had nothing to fetch into the first file. The files themselves are in the private bucket and were not read by this pass.
- **The freeze took any page the second ask's file held.** The fetch asks a second time only for a group whose line ran out, and never for a page a site's robots.txt refused on the first ask. The freeze did not hold the file to either rule, so a second file left over from another run, or changed by hand, could put a page into the sample of a group that was never asked again. It now refuses such a file before it samples anything, and names the group, never an article. Run where the pages are, `news jev-check-freeze` should answer as before: the same hash, `frozen_before` true.
- **The stop rule read a result under whatever name it was filed.** `check_passes` reads each group result's own name against the frozen list; `stop_decision` did not. Two stage-1 results swapped, or one built without its group's name, would have decided the stop for the wrong cities. A result whose name is not the one it is filed under is refused.
- **A group named twice in `set_aside` froze into a dead end.** It was set aside once, and from then on every reader of the frozen sample stopped with "set_aside no longer names the groups the frozen sample left out". A list that names a group twice, or is not a list of group names, is refused before anything is frozen.

**Checked and left as it was.**

- *The bound.* 783 small groups were played out in full through `group_result`, with every answer Gemini could give on the disputed articles (every level and "unclear", labels that are cut to the same site label, a label neither model gave, a made-up label, no reply), and with what a real run brings on the other side: a reply missing from Fable or from Astra, a difference on tone alone, articles drawn up to four times, Jev replies that could not be used. The 517 the bound called lost passed under no answers. Each of the other 266 passed under some. A further 5,094 groups were checked field by field against every answer: no answer gave a figure above its best case. Twelve of the first kind stay in the tests as a guard. The kappa argument in the entry above was worked through by hand, including the case where the best case has no kappa at all (every counted article a joint yes).
- *One wording note.* When Jev keeps no article that could count as a correct keep, the best case has no precision at all, while some answers give a precision of 0. Both fail the line, so the rule is unaffected; "no answers beat the best case" holds for figures above zero.
- *The second ask and the set-aside group.* `_pages()` takes the second ask's page only where the first ask could not read one. The freeze refuses a set-aside name that is not a group of the line, was asked only once, has a full line or still has articles waiting. The stop rule refuses a run with a group missing, and the verdict keeps such a city open. Both refuse a stray group, and a set-aside group handed in as a result.
- *The frozen sample and the figures.* The frozen block's sums (1,950 articles, 1,978 draws, 1,650 pages read live and 300 from the archive). Both power tables, rebuilt from the committed label mixes and seed: identical. The page is what the report renders to. Every figure of the cost table, recomputed from the report's token counts and the list prices in `models.yml`; Gemini's 650, 650 and 1,079 requests follow from the audit rule. A test now checks that the committed report's frozen sample, power table and quote are about the same sample.
- *Private data.* The report, the page and the entries above hold no address, article id, article text or account balance. The second ask goes through the same fetcher as the first: robots.txt is read before any page and only public addresses are asked. An independent review of the new commits reported nothing at its bar; the freeze check above came from one of its lower notes.

**Not checked, and open items.**

- The pages files and `sample.jsonl` were not read (no bucket call). That the committed sample hash is the hash of those files is the build thread's result; `frozen_sample()` checks it again wherever the files are read. The figures above that come from those files (4,629 pages asked for and 2,415 read on the Mac, 184 of 250 on the second ask) and the trial's token rates behind the quote were not recomputed.
- Nothing makes the second ask come from the other machine. The rule says it does; the code cannot tell.
- The frozen hash covers each article's group, id, draw count and text. It does not cover the city and outlet names the prompts carry, which are read from `candidates.jsonl` in the private folder.
- For the run step, which is not built: take each group's articles and draw counts from `frozen_sample()`; check the article count of every stage-1 result and every group result against the frozen block, since `stage_one`, `stop_decision` and `check_passes` cannot know the frozen sample; pass `set_aside_groups()` to both; read `jev_check.stages` before applying the stop rule.

## Phones: the revision before launch (2026-12-13)

Cayden looked at the site on his iPhone and asked for a phone revision before launch: the footer's city index, the empty stretches in the score, staves that kept a label column, and every page type at 320, 375, 393 and 430 px with real scrolling. Measured with real scrolling at 320x460, 375x548, 393x659 and 430x739 (the windows those phones show with their bars), v3 `4f7355fb` beside the branch. Layout and styles only: no figure, gate, data file or wording of a finding changed.

### 2026-12-13: On a phone the city index is folded under a find field

The index listed all 131 cities in the large serif, one per row, 6,445 px at 393 px wide, at the foot of every page (64% of the front door's height). Under 44rem it is now folded: the footer shows a "Find a city" field and a "Show every city" link. Typing filters the list as you type (under three letters, names that start with them; from three letters, any part of the name, its local name or its country), Enter opens the first match, and a line links to search when nothing matches. "Show every city" unfolds the list as two columns of 16 px sans names, each a 44 px row; "Fold the list" closes it again. The masthead's Cities link still opens the whole index over the page, with the field at its head. Without script the field is hidden and the link is a plain `#cities` anchor, so the list unfolds through `:target`. The footer is 979 px at 393 instead of 7,449; New York's page is 7,698 px instead of 14,729 and the front door 4,579 instead of 11,049. Desktop is unchanged.

### 2026-12-13: On a phone the score runs on with no empty openings

The open stave kept a minimum height for the opening between the pinned rows, so on a phone a short reading left up to 330 px of empty paper before the next row (Tunis), 277 px on New York. Under 44rem a reading and the intro now take only their own height, plus room for the bottom rows' lip. The fit rule is unchanged: when a stave lands, its title, chart and words sit whole between the rows. The longest blank on a city page while scrolling is now about 130 px, at the score's end.

### 2026-12-13: On a phone the open stave is drawn across the full width, with its own years

The rows keep their 5.75rem name column, but the open stave's chart no longer sits in it: it runs from the gutter to the edge, so the line has about a third more room. The year axis at the top of the score still lines up with the rows, not with the wider chart, so the open chart now carries its first and last year at its foot (axis ticks, exempt from the trace as `axis-tick`). Scrubbing reads the month from the chart under the finger, not from the rows, since the two now differ in width.

### 2026-12-13: Tap targets on a phone

Links that stand on their own are at least 44 px tall: the stave titles, the footer's links and sound switch, the city page's colophon links, the alignment page's city list, the skip link, and every row of a page list (the row's first link covers the row; a second link in the row stays its own target). Left smaller on purpose: the score's pinned rows (13 to 21 px, a scrubbing and overview surface whose names are also reachable from the opened staves), the links inside text, and the dense reference tables on Status (one link per cell), Find's directory of questions and the alignment page's issue tables. Making those 44 px would double the length of pages that are read by scanning.

### 2026-12-13: Smaller ones

- The front door story's last step at short windows (375x548): every second year label hides under 44rem and the issue names shrink to fit their rows, which had run together and cut "2025" at the edge.
- With script off at 320 px the masthead's links ran 32 px past the window. Under 23rem without script they are set in the small label size with tighter gaps, and end at 304 px.
- The bottom padding of every page, the city colophon and the footer's top are shorter on phones, which took about 60 px of blank from the end of every page.
- The Methods page's last step had a 40svh minimum on phones and left 242 px of blank before "When a voice is shown". It now takes its own height; the stave still finishes drawing before it lets go.

Not checked: a real phone, Safari's own engine, Firefox on Android, a screen reader with the folded index.

### 2026-12-13: Break and security passes on the phone revision

A fresh thread that did none of the build ran both passes on PR 73 and changed five things, each after a test that failed first:

- **One fold for every name search** (`src/lib/fold.ts`, used by the footer's find field, its keys in `Base.astro`, and the front door's search through `find.ts`). Accents and case went before; now spaces are collapsed and the Latin letters NFD leaves whole are written as the plain letters people type for them (ł, ı, ø, đ, ð, ß, æ, œ, þ). Before, "Lodz", "Wroclaw" and "Diyarbakir" found nothing in the footer (it said "No city by that name here yet") or on the front door. The site search on /find/ already found them through its one-slip rule and is unchanged in what it finds.
- **The short rule reads a city's name in its own language too.** Hong Kong's own name, 香港, is two characters, so it fell under the under-three-letters rule, which read only the English name.
- **Enter that finishes a word in an input method does nothing.** It opened the first match.
- **Escape in a field with words in it empties the field and the list comes back whole**; a second Escape closes the index over the page. In Chromium the browser emptied the field without an input event, so the footer stayed narrowed to one city with an empty field. A `search` event also reruns the filter.
- **A page opened at `#cities` with script starts unfolded, and the link says so and folds it** (`is-folded`). Before, the list showed through `:target`, the link said "Show every city" and could never fold it. The state is read from the address, not `:target`, which Chromium had not matched yet when the script ran.


### 2026-12-13: What the phone design review changed

A fresh reviewer walked every page type at the four phone sizes with real finger scrolling and put eight of sixteen under the bar of 8 (`/mnt/project-files/phone/review/REVIEW.md`, shared project files). Each change below has a test that failed first where a test could tell.

- **A finger on the score picks a month only on purpose.** `pointerdown` set the month at once, the browser then took the gesture as a scroll and cancelled the pointer, and nothing undid it: 12 of 27 ordinary swipes on New York left a month picked, and a tap on a row's name also set January 2015. On touch the month is now set only once the finger moves sideways more than 8 px (vertical pans belong to the browser), or by a tap on the open stave; a cancelled press puts back the month that was there before. A tap on a row opens its stave with no month. Mouse and pen are unchanged.
- **The city page's short answers are one block each.** The phone rule made each link a flex box, which set "Unemployment rate" and ": Paris beside other greater cities in Europe" in two columns. It is now a block with the same 44 px height.
- **The held stave name fades what passes under it over at least 1.25rem** on a phone; a share of the short open stave was 3 to 7 px, a flat cut through a line of words.
- **Status keeps its column names in view.** The header's first cell stays with the city column while the grid pans. Under 40rem the column names come back every fifteen cities as a row for the eye only (`aria-hidden`; a screen reader has the table's own header), and each city's row is a finger's height (44 px). The grid is longer on a phone for it.
- **Find starts its countries under the field on a phone.** The full-height head left about 350 px empty under the field. Under 40rem the head ends at the field, its lede goes (the field's placeholder says what to type) and the heading "Cities" is kept for a screen reader only, so the first screen stays at five blocks. A folded country's cities are `display: none`, since a closed `details` still laid them out in Chromium.
- **Alignment: each city's table ends with "Back to the cities"** on a phone, a 44 px link to the list at the top.
- **The footer's find field.** On a phone, focus unfolds the list and the field rises to the top of what the keyboard leaves, so the cities found show above the keys. In the index over the page each name's entry follows its row on the screen, so both columns come in together (the second column waited for the whole first one, up to 3 s). The list runs A to Z twice (cities with news or search first, then official figures alone): on a phone each run is named, in a row as tall as a city's so the columns stay level, and the names go while finding. The words people type for a country find its cities (`src/config/country-words.ts`: Turkey, UK, USA, Russia, Czech Republic and a few more), in the key's country field; a one or two letter word (UK, US) matches only whole.
- **The sound switch stays hidden without script.** The rule that made it 44 px tall had overridden `hidden`.

Left as they are, from the review's "should do" list: the front door on short windows (375x548, 320x460), the bare "not shown" issue pages, the 320 px score's axis, and 44 px targets for the ranking pages' "In ..." links and Alignment's issue links.

### 2026-12-13: Break and security passes on the design review's fixes

The same checking thread ran both passes on the fixes above (`f77812dd` to `3e244471`) and changed two things, each after a test that failed first:

- **Two letters find a country only by a whole short name of its own.** "of" listed all 33 US cities, because the short rule matched any word of the country field and "united states of america" is one of its entries. The key's country field now holds its entries set apart by ";" (the name, then the words people type), and the short rule matches a whole entry: "uk" and "us" still find their cities.
- **A tap on a score row opens that row.** A row is 13 px tall, less than a finger, and Chromium moves a touch's target to the row below (touch adjustment): on New York a tap on Environment opened Health, 6 of 9 rows. `v3` did the same before this revision. The row under the middle of the press is now the one opened. The swipe test's last check had passed with the gates open only while the page was still scrolling past the tapped stave, and failed with them frozen.

### 2026-12-13: What the break pass changed in the panel prep

A fresh thread that did none of the build tried to break PR 75 (head 53f995e1). Each bug got a failing test first (`tests/test_news_panel_prep_break.py`). Nothing was spent and no model was called; one free metadata read confirmed Gemini's output limit of 65,536 tokens.

**The spending line.**

- **A dead lease is closed at its whole block, not at the journal's figure** (or at the journal's figure if that is more). The journal is a local file the line never sees. It can lose rows: deleted while the hidden folder id stays (`rm work/news/panel/*` skips dotfiles), put back from an older copy by `news sync --pull`, or belong to a copied folder that kept the same id while the first folder's run is still spending inside its block. Closed from such a journal, a lease handed back dollars that had been spent, and another machine could spend them again. A run never spends past its block without a grow the line granted, so the block is always at least what it spent. Cost: a run killed outright leaves the unused part of its lease counted. That is at most one step (5% of the cap) plus about one worst case per worker, since settled requests free their worst case for the next ones. The 5:51 PM entry said "at most one block"; this is the corrected bound. On a $12 line with six workers that can be most of the cap; on a panel line of about $150, also with six workers, it is roughly $13 to $16 per run killed outright. A run that stops normally, or by Ctrl-C or an error, still gives the rest back.
- **A grow whose write landed but reported a conflict is not applied twice.** Cloud Storage's library retries a write whose reply was lost; the retry then fails its precondition because the first try landed. Each grow now marks the lease with its own id and sees its own change on the re-read. Before, the block was granted twice (errs high, but strands a block).
- **Blocks and spend are recorded rounded up to six decimals**, so the line never holds a fraction of a cent less than a run may spend.
- **`news sync` never carries `spend/`.** The line lives under the sync's own prefix (`work/news/spend/`). A local file there would have been pushed over the live line, putting an old state back.
- **A run stopped halfway sends nothing more.** Ctrl-C or an error used to leave the thread pool draining every queued request (within the lease, but after the stop). Requests not yet started are now dropped; those already sent finish and are booked.

**The tie-break design.**

- **The bootstrap resamples within groups, not within group × triggered or audited.** An item triggers when Fable and Astra disagree, so splitting by it fixes their number of disagreements in every draw. Simulated on 200 samples of 4 groups × 150 items (labels with 12%, 15% and 20% error), the Fable–Astra 95% interval then held the true kappa 52% of the time, and the other figures 90% to 93%. Within groups, each item keeping its triggered or audited mark and its weight, the five figures held 93% to 97.5%. `news_spec.yml` `tie_break.bootstrap.strata: group`, and `check_design` refuses anything else. Fixed before any panel answer exists.
- The weighting itself held: over 300 simulated samples the weighted kappa with Gemini, alpha and the all-agree share came out within one standard error of the full panel's figures on the same items (biases of 0.001 to 0.003).
- **An item both models failed on now triggers.** It has no row in either answer file, so `triggered` needs the run's item list (`items=`) to see it.
- `check_design` now also checks the bootstrap: strata, draws, a seed, and the level equal to `interval.level`.

**The batch path.** The key goes only to the batch endpoint's own https host: a `results_url` in a status reply on another host, port or scheme is refused, and a `batch_endpoint` that is not https stops before anything is sent. A batch id from the API must be letters, digits, `_` or `-`, since it names a file in the work folder.

**Open, not fixed here.** The batch path's effort defaults to the role's (`ref_a` is Extra in models.yml) while the tie-break design runs Fable at High: a batch panel run must pass the design's effort. Anyone who can write to the private bucket can rewrite or delete a line. A line deleted by hand starts again at zero.

## Launch (2026-12-13)

Cayden gave the launch word at 7:57 PM ET and asked for the whole switch in `DEPLOY.md` in one sitting.

- **Gates frozen.** `frozen: true` in `gates.yml` and `v3/data` rebuilt: four data files changed (cities, manifest, methods, status). Before the commit: `validate` passed, the site built 1,616 pages, the trace found 90,492 numbers and 0 problems, and no page said "check still open" or "Preview". Two pipeline tests that still asserted the preview state were flipped to expect frozen gates.
- **v2 no longer publishes.** The workflow "Deploy Frontend to GitHub Pages" (`deploy-frontend.yml`) is disabled, so a push to `main` cannot publish v2 over v3.
- **The switch.** Repository variable `OCH_V3_LIVE` is `true`. `OCH_SITE_URL` and `OCH_BASE` stay unset: the address is https://caydenauyang.github.io/OurCityHealth/.
- **v3 merged into `main`** as a fast-forward (main was an ancestor of v3), and the push started "v3 deploy", which finished green.
- **`auto_merge_main: true`** in `refresh.yml`: a monthly data pull request into `main` merges itself once every check passes and only data paths changed, and the refresh then deploys it.
- Railway and the old keys stay as they are until Cayden says otherwise.
- Rollback: set `OCH_V3_LIVE` to `false`, enable the v2 workflow and run it.

## News sources beyond GDELT: a free study (2026-12-13)

Asked by Cayden on 2026-12-13 at 2:45 PM ET: can news sources beyond GDELT lift the cities whose news is too thin? Report only. Nothing is spent, no model is called, and no gate, panel, published figure or other thread's file changes. Written and committed before anything was counted.

### 2026-12-13: The plan, fixed before counting

**What was checked before writing this (access only, nothing counted).**
- *CC-News through the Infini-News corpus.* Hugging Face dataset `ruggsea/infini-news-corpus`, release v2 (commit `7f8fe13b`): 1,372,589,195 articles in 49,748 parquet files, partitioned by crawl month, August 2016 to April 2026, with `url`, `url_hostname`, `publish_date`, `warc_date`, `language_iso639_3` and the extracted `text`. It reads without a key, column by column, at about 0.1 s a file. Its terms: derived columns CC BY 4.0, article text stays the publishers'.
- *The Infini-News search API* (`infini-news.uni-graz.at/api/v2`) searches exact phrases; it does not count by site and month. The site's robots.txt disallows `/api/` for every agent and its `llms.txt` sends automated clients to that file, so this study sends the API no requests and reads the corpus files instead.
- *Media Cloud.* Its directory and search API answer 401 without an account, and its terms require one. An account needs Cayden (a password and an email confirmation), so this study does not sign up. It reports from Media Cloud's public pages what an account would add.
- *Raw CC-NEWS.* Common Crawl's own monthly WARC lists exist after April 2026 (May to December 2026 checked), so months past the corpus could be processed by us.

**Definitions.**
1. *Cities.* The 55 rows of `v3/data/cities.json` (v3 at `4f7355fb`) that have both official and search data.
2. *Window.* Publish months 2020-01 to 2026-04 (76 months), the overlap of the gate's window and the corpus. GDELT is also given on its own window to 2026-11, as the gate reads it.
3. *Local outlets, GDELT.* (a) Today's panel (`pipeline/inputs/news/panels.json`, with its hand-listed sections). (b) Every host that the panel code (`news/panels.py` `candidates`, frozen panel rule, review file and excluded hosts) finds local, where the only reason out is the volume rule (20 items in half of the months) or the 15-outlet cap. (b) is "local outlets GDELT reads but the panel leaves out for volume".
4. *Local outlets, found in CC-News.* A host whose registrable domain is in the city's country (country-code ending, or the corpus's own `release/domains-geo.tsv`), is not an excluded host, has 20 or more articles in the text sample, names the city in 25% or more of those articles, and names no other gazetteer city of the same country more often. Names: the gazetteer's name, long name and local name, matched at the start of a word with case and accents folded (dotted and dotless i both match); Chinese and Japanese names by substring. Text sample: two corpus files per crawl month, 2020-01 to 2026-04, chosen by a seeded hash of the file name (152 files).
5. *Articles.* A CC-News article is counted once per address (host lower-cased without `www.`, no query or fragment, no trailing slash) and put in its publish month. Articles with no publish date, or one outside the window, are counted apart by crawl month. Crawl-month counts are given beside.
6. *Per city and source:* local outlets with any article in the window; the fewest present in a month (present = at least one article) and the months below 3; the median articles a month. The 300 line is read after GDELT's own draw caps (per outlet and month, the larger of 20 and 1,000 divided by the outlets counted). For CC-News only articles estimated to name the city count toward 300: each outlet's monthly articles times its share naming the city in the text sample. GDELT's count stays GDELT's own placement in the city. Naming the city is a weaker test than the 85% about-the-city check, which this study does not run.
7. *Combined.* An outlet is present in a month when either source has it there. Articles: the sum over outlets of the larger of the two counts, a lower bound on the union.
8. *Cities lifted.* Of the cities that fail either count check on GDELT today, how many pass both (3 outlets every month, median 300) with (i) CC-News alone and (ii) GDELT and CC-News together, on the 76-month window. GDELT alone on the same window is given as the baseline.
9. *Panel text CC-News already holds.* Panel items drawn for validation (`validation_candidates_all.json`, private bucket) and the test cities' drawn sample, for the 55 cities, matched by normalized address to CC-News articles of the same host crawled in the item's publish month or the two months after. Shares are weighted back to each city's labeled category mix. Also: the share of pages our fetcher could not read that CC-News holds, and the share of matches with at least 500 characters of body text.
10. *Sitemaps.* For cities still below a line after step 8: up to two local outlets each (largest GDELT city items, else largest CC-News), robots.txt read with the pipeline's own reader and agent, at most one request a second per site and 40 sitemap files per outlet. Reported: whether the sitemap lists dated articles back to 2020, and articles a month for the months it lists.
11. *Output.* `v3/docs/news/SOURCES_BEYOND_GDELT.md` and a per-city table `v3/docs/news/sources_beyond_gdelt.csv`, counts only: no article text, titles or private-bucket rows go in the repo. The counting scripts live in the project's shared files, so this pull request stays docs-only. Any pipeline code built from this later gets the break and security passes.
12. *Costs.* Hugging Face and Common Crawl reads are free. About 0.25 GB of our own files are read from the private bucket, inside Cloud Storage's free monthly egress.

### 2026-12-13: Two guards added to definition 4 before any city was counted
A test of the name matching on one month (2020-01) found site menus or city lists inside the extracted text of some Turkish sites (aydinses.com, star.com.tr): every article named 11 cities. So (a) an article that names five or more gazetteer cities of its country counts as naming none of them, and (b) a host tied at the top between two cities counts for neither. This was seen before any city's outlets or counts were computed. Also seen and not changed: national and finance sites in the United States name "New York" often (the stock exchange, newspaper names), so New York's outlets found in CC-News will be over-counted. The thin cities are not affected the same way, because on a national site their name is not the most named.

### 2026-12-13: A reviewed line for the thin cities, added before the lift was computed
The list of outlets found in CC-News for the 28 cities that fail a count check today holds namesakes (the Austin Daily Herald and KIMT are in Austin, Minnesota; WCBI and the Columbus Telegram are in Mississippi and Nebraska; Charlotte's list has Charlottesville's and Port Charlotte's papers), team and fan sites, and titles of one publisher. GDELT's extra local hosts for the same cities have the same mix. So the lift is given twice: (A) by the rule as written, unreviewed, and (B) after a review by name under Cayden's rule of 2026-12-12 (keep an outlet only where its newsroom is in the city's metro; namesakes, team, fan, company, university and government sites out; national titles out), with one outlet per publisher where the publisher is known. An outlet that could not be placed from its name is left out in (B). Each decision is listed in the per-city table's companion file. The review was written before any CC-News count for these cities was looked at; the scan was still running.

### 2026-12-13: Outlets counted for the two lines, as a panel would count them
Definition 6 did not say how many outlets enter the lines. The GDELT side, computed first, showed why it matters: Washington has 1,493 hosts that GDELT places mostly in the city, and with the draw cap at 1,000 divided by the outlets counted, the 300 line stops meaning anything. So every outlet set (GDELT's panel, GDELT's local hosts, CC-News, both together) is cut as `news.yml` cuts a panel: the 15 largest by articles in the window, one per publisher where the pipeline's publisher list (or, in the reviewed line, the review) names one. Presence and the 300 line are read on those 15; all local outlets are still listed. Clarified after the GDELT figures and before any CC-News count was read.

### 2026-12-13: Result, and two checks added after counting
Report: `v3/docs/news/SOURCES_BEYOND_GDELT.md`; per-city counts `v3/docs/news/sources_beyond_gdelt.csv`; by-name review `v3/docs/news/sources_beyond_gdelt_review.csv`. On the reviewed line, 13 of the 28 thin cities clear both count lines with GDELT's local outlets and CC-News together (GDELT alone 5, CC-News alone 1); on the rule as written, 15, 6 and 6. Two figures were added after the counts were read, to test the result rather than change it: the combined median from 2025-01 to 2026-04 (4 of the 13 stay under 300 there) and the share of panel items CC-News holds by year (44% to 50% in 2020 to 2023, 13% in 2026). They are labeled as added in the report. Nothing in the pipeline, gates or panels changed; the counts are a study, not a rerun.

## After launch: the two open check failures (2026-12-14)

Cayden asked for both open launch items to be fixed (2026-12-14). Neither changes a page.

### 2026-12-14: The phone find-field test read the names before the list was drawn

- **What failed.** `pages.spec.ts`, "on a phone the find field narrows the list as you type", failed on both tries of the `v3` push run for the freeze commit (`705f4c7c`) and passed on every other run, the pull request run of the same commit included. The failure line carried no city name, which was the clue: the name it checked was an empty string.
- **Cause.** The footer's city list is `content-visibility: auto` (`styles/shell.css`), so the browser leaves it unrendered until it nears the screen. The field unfolds the list when it takes the focus, and until the browser has drawn its next two frames every name's `innerText` is `''` (`textContent`, the element's box and `checkVisibility()` are all right at once; measured). The test read `innerText` straight after typing. On this machine the list was drawn 19 to 33 ms after the focus and the read came at 33 to 110 ms: the smallest gap seen was 1 ms. A runner that draws frames late loses that race.
- **Shown both ways.** With a slowed compositor and a free main thread (40 large blurred layers that change every frame, added by the test rig only), the old read failed 20 runs of 20 with the same line as CI, and the new one passed 20 of 20.
- **Fix, in the test only.** The names are read with `textContent`, which is what the filter decides and does not depend on a frame. The test then waits for the first name found to be drawn (`toHaveText` with `useInnerText`, which retries), so it still fails if the list is never rendered. It also checks that at least one name was found; before, an empty list passed the loop.
- **The page is unchanged.** A visitor sees the list one or two frames after touching the field. No other test reads `innerText` inside the list.
- Not proven: why the runner was slow on those runs. The other worker runs the globe on a software renderer, which is the likely load.

### 2026-12-14: The test browser is installed by one script that sets aside a refusing package server

- **What failed.** `npx playwright install --with-deps chromium` starts with `apt-get update`, which stops with an error when any listed server refuses. GitHub's runners list Microsoft's package server (`packages.microsoft.com`), and it answered 403 on some runs on 2026-12-13 and 14. The same step is in the deploy and in the monthly refresh.
- **Fix.** `v3/site/tools/install-browser.sh`, called by `v3.yml`, `v3-deploy.yml` and `v3-refresh.yml`. On a runner of GitHub's own (`GITHUB_ACTIONS=true` and `RUNNER_ENVIRONMENT=github-hosted`) it removes the apt source files whose every address is on that server, then runs the same install with the project's own Playwright (`npx --no`). Nothing the browser needs comes from that server: every package is Ubuntu's own. The runner is thrown away after the job.
- **Narrow on purpose.** A file that also lists another server is left alone, with a line saying so. Only `*.list` and `*.sources` files directly in `/etc/apt/sources.list.d` are looked at, links are not followed, a look-alike host or a name inside a comment does not count, and off a runner nothing is touched. If a file cannot be removed the install still runs.
- **Three tries.** The install is tried up to three times, 20 s and then 40 s apart. Each try has no time limit of its own: a try that hangs is ended only by the job's limit (open item). Ubuntu's own mirrors fail now and then too, and nobody watches the monthly refresh.
- **Kept `--with-deps`.** Dropping it would also avoid apt, but the share pictures and the layout checks are drawn with the fonts it installs.
- **Tests.** `v3/pipeline/tests/test_install_browser.py` runs the script against a made-up sources folder with stand-ins for `npx` and `sudo`, and fails if any v3 workflow goes back to the bare command.
- **Takes effect on `main` only when `v3` is next merged there.** The deploy and the scheduled refresh run the workflow files on `main`.

### 2026-12-14: Break and security pass on the two fixes (a thread that built neither)

Seven faults in the install script, each with a test that failed first (`test_install_browser.py`, under "Found by the break and security pass"). None had happened on a real run. The find-field test change needed no fix.

- **A self-hosted runner is a machine that is kept.** `GITHUB_ACTIONS` is `true` there too, so the script would have deleted its package sources for good. Sources are now removed only when `RUNNER_ENVIRONMENT` is `github-hosted` (GitHub sets it on every job). On any other runner the script says so and touches nothing.
- **A file with a disc source went with the rest.** An address was taken to be a scheme and then "/", and a disc source is written `cdrom:[label]/`. A scheme followed by "[" now counts as an address too, so that file is left alone.
- **The pause override.** `OCH_INSTALL_WAIT=08` passed the number check and then stopped the script at the first retry (bash reads a leading zero as base 8), `010` waited 8 s, and a number past 64 bits wrapped round to a pause of centuries. It is now a plain whole number from 0 to 300 or the script stops before anything runs.
- **The sources folder override.** `OCH_APT_SOURCES_DIR=-delete`, with a folder of that name, was read by `find` as its delete option and emptied the folder the script ran in. It must now be a full path.
- **The folder the script is called from.** Called from anywhere but `v3/site`, `npx` found no Playwright and, on a runner, fetches and runs the newest one without asking (npm's rule when no one is there to ask: 1.66.0 on the day, against the pinned 1.63.0, whose browser the tests then cannot find). The script now moves to the site folder itself, runs `npx --no`, which never fetches, and stops with "run npm ci there first" before touching anything when the project has no Playwright installed.
- **Why `npx --no` matters more in the refresh.** That job holds a token that can write to the repository, and the install ran whatever `npx` resolved. It now runs only what `package-lock.json` pinned.
- **Left as they are, on purpose.** The two overrides stay: the tests need them, and setting one takes the right to edit a workflow, which already allows anything. A file with stray bytes, an address with a user name or a trailing dot, and a sources folder that is itself a link are all left untouched (the 403 would then come back; nothing is harmed).
- **Open.** A try that hangs has no time limit of its own; only the job's limit ends it (6 hours in the refresh). What the refresh then does was not tested: its last step opens an issue `if: failure()`, and a job ended by its time limit may count as cancelled, not failed. Any other package server listed on the runner image is not set aside; only the three tries cover a refusal there.

### 2026-12-14: A third check that depended on timing, found on this pull request's own run

- **What failed.** `test_news_panel_prep_break.py::test_a_run_stopped_halfway_sends_no_queued_request` failed once on the pipeline job (`assert 3 <= 2`), on a commit that touches no news code.
- **Cause, in the test.** The stand-in for a model answers at once, so the one worker can send every queued request in the moment between the first answer and the stop. How many it sends is up to the scheduler. With the main loop held up for 50 ms the old test counted 12 sent, all of them.
- **Fix, in the test only.** Each request after the first stays "on the wire" until the run has begun to shut its pool down, as a real request would, and the main loop is held up for 50 ms so the worker always gets that far. The check is the same: the first request, and at most the one already sent. `run_panel.py` is unchanged.
- **It still catches the fault it was written for.** With the stop flag and the cancel taken out of `run_panel.py` (by hand, not committed) the test fails with 12 sent.
- **Break pass on this test (the thread that built none of it).** With the stop path cut down to a bare `raise`, so the pool is never shut down, the reworked test passed 5 runs of 5 and its worker then waited 20 s: the queued requests would be sent after the test had looked. The old test caught that 1 run in 5. The test now also checks that the run shut its pool down before the error left it, lets go of anything still waiting and waits for the workers before it counts. By hand, not committed: no shutdown fails 5 of 5, neither guard fails 5 of 5 with 12 sent, and either guard alone passes, since each one alone sends nothing here.

## The front door's Earth turns by itself (2026-12-14)

Cayden asked for it (14 December 2026): the globe opens where the visitor's time zone puts it, then turns slowly by itself, gives way to the visitor, and stays off where motion is not wanted. It is his exception to "nothing moves unless the visitor moves it". What he fixed is in his message; what this thread decided is below. `DESIGN.md` sections 19, 20 and 25 describe the result.

### 2026-12-14: One turn in five minutes, not four

- He gave four minutes as the place to start and asked for the speed to be tuned by eye. The sphere is larger than the window, so a degree is many pixels: at four minutes the ground crosses a 1440 px window at about 30 px a second, and New York, which the page opens on from an American time zone, had turned out of the lines' reach twelve seconds after the lights came on.
- Five minutes (1.2 degrees a second) gives each city about a quarter longer under its label and moves a ringed light, which is a thing to press, a little slower. It is one number (`TURN` in `src/scripts/front.ts`) and a recording at each speed went to Cayden with the pull request. Tuned from recordings made on a machine that draws the globe in software at about thirty frames a second; smoothness at sixty was not judged from them.
- It eases in over three seconds, after the opening view has been held for 1.2 seconds once the lights are on, and six seconds after the visitor's last act.
- It keeps the clock's time, not the frame count's. The frame loop counts no frame for more than 64 ms, which suits a spring; turned by that count, a machine drawing six frames a second went round at four tenths of the speed, and GitHub's test machine (a draw every 0.16 to 0.38 seconds) at a quarter down to a twentieth, which is how it was found. One frame moves the Earth by half a second's worth at most, so a stall is not a jump.
- The timer that ends the six seconds waits again, without waking the frame loop, when a later act has put the return off. Before, each further key or press inside the six seconds woke the page for three quarters of a second of empty frames when the first timer ran out. Found by the test of the wait once it pressed a second key.
- The tests of the turn can be run as a slow machine would run them (`OCH_SLOW=250`, milliseconds wasted on every frame drawn). GitHub's machine draws the globe every 0.16 to 0.38 seconds and both faults above showed only there; the tests that count frames at rest now wait for the page to settle instead of for a fixed time.

### 2026-12-14: What counts as the visitor's act, and what holds the turn for longer than six seconds

- Stops it at once, for six seconds: a press or tap anywhere on the page, a key, a typed letter, a click, and focus coming to the first screen. Moving the pointer and scrolling do not: a mouse crossing the page should not stop the Earth, and a scroll takes the globe out of view, which stops it anyway.
- Holds it for as long as it lasts: the drop on any light (ringed or not, so the note beside a light with no page does not change by itself), the pointer on the city's label or on the nearest-city button, the keyboard's focus on the globe, the label or that button, a city stepped to with the arrow keys while focus stays, and a name in the search field. His rule was that it never moves a light out from under a pointer or a keyboard selection.
- A press with a mouse also leaves focus on the globe. That is not a keyboard's choice, so it holds for six seconds only. The first build held for any focus on the globe and a test of a plain click found the turn never came back; the hold now asks for the keyboard's focus (`:focus-visible`) or a city stepped to.
- A pointer lying still on the picture while the Earth turns takes no light as lights pass under it. Otherwise the first city to drift under a parked mouse would stop the Earth and take the lines, with the visitor having done nothing.
- When the turn starts again, a city that was asked for by name or with the keys stops being "asked for": the lines keep it until it turns out of reach and then move on.

### 2026-12-14: A switch to stop it, which he did not ask for

- Motion that starts by itself, runs for more than five seconds and sits beside other content needs a way to pause or stop it (WCAG 2.2.2, level A). Stopping for six seconds on any act is not that. So the instruction ends in a small switch on its own line: "Hold it still", then "Let it turn".
- It is a button inside the instruction's paragraph, so the first screen still holds five blocks of text by the count the tests use. It costs one line of height: the words stand 19.5 px higher on a desktop and on a phone (measured at 1440x900 and at 320 to 390 px wide).
- A small phone held sideways (667x331) has no room for that line: the whole suite found the city's label standing on the masthead there, 10 px too high. In that window (landscape, under 36rem high and under 46rem wide) the switch ends the instruction's own line, held at the right edge so the words can change length without moving it, and costs no height.
- It lasts for the visit. Nothing is stored, so the next visit turns again. His to cut or reword.

### 2026-12-14: The instruction keeps one line, so nothing moves when the turn changes it

- With the turn running, a view with no page comes and goes by itself, and the instruction changes with it ("No city with a page in this view yet. The nearest is ..."). On a phone that instruction took two lines where the others take one, so the key and the search field would have jumped by a line with nobody touching anything.
- A phone now has a shorter wording for it ("No page here yet. Nearest: ..."), one line for every one of the 141 cities with a page at 375 px and wider. The switch has its own line, so a name of another length moves nothing after it. Not fixed: at 360 px two names still wrap (Santo Domingo and Saint Petersburg), and at 320 px the thirteen-letter names do; in those views the words move by one line when the Earth turns over open ocean nearest to one of them.
- The city named is looked up again every 0.4 seconds while the Earth turns over such a view, so "nearest" stays true and the button turns to the city it names.
- The lines' next city is taken upstream while the Earth turns by itself (left of the middle, and on a wide window still to the right of the headline's line ends), so the lines stay with a city for longer and keep one shape across the window.

### 2026-12-14: A test can set the speed

- `window.ochTurn`, read once before the globe starts, sets degrees a second (0 holds the Earth still; anything that is not a number from 0 to 90 is ignored). It is like `ochView` and `ochStill`: nothing on the site sets it and no address or stored value reaches it. The tests of the opening view use 0; the tests of a whole turn use a fast one.

### 2026-12-14: What was not measured

- Measured on one laptop (Cayden's, Apple M4 Max, 120 Hz screen, Ego Lite, the built page served locally, frame times logged for 30 seconds of turning). At 1440x900 with the canvas at its full 2880x1800: 116 frames a second, median 8.3 ms, 95th percentile 9.3 ms, 99th 16.8 ms, 16 of 3,497 frames over 20 ms. At a phone's size (390x844 at 3x): the same. With the processor slowed four times: 113 a second, 99th percentile 24 ms; slowed six times: 103 a second, 95th percentile 16.8 ms. The globe never lowered its drawing quality in any of them. A handful of long frames appear with the Earth held still as well, so they are the machine's.
- Not measured: any phone. The slowed runs slow the processor only; the graphics card is still the laptop's. The brief's "60 FPS on an iPhone 11 class device" is unproven for the turn, as it is for the rest of the front door (the audit's open item B2). What the turn adds per frame is one subtraction; what it costs is that the globe is drawn every frame instead of resting.
- Battery. While it turns, the globe is drawn every frame for as long as the first screen is in view and the visitor does nothing. Before this the page drew nothing at rest.


### 2026-12-14: Break and security pass on the turn (a thread that built none of it)

Six faults, each with a test that failed first (`tests/turn.spec.ts`, under "the turn when things go wrong"). Two of them were in the page before the turn; the turn is what brings them up with nobody touching anything. What was tried and what was not is in the pull request.

- **The turn went on with no picture.** When the browser takes the picture's memory back (a lost WebGL context: a busy phone, a tab left behind many others), the globe cannot be drawn until it is handed back. The turn did not know: the page asked for about sixty frames a second, drew nothing, and the three lines and the label slid across an empty window at 27 px a second. The turn now waits while the picture is away (`globe.away`) and eases in from rest when it is back.
- **A strip of the globe kept the whole globe drawing.** "Out of view" was read as no pixel of the first screen in the window. With one pixel of it left above the story, the whole globe was drawn every frame (about 110 frames and 220 draws in three seconds). The turn now needs half of the first screen in the window, or half of the window where the window is the smaller. With less it stops, the page goes to rest, and it eases in again when half is back. The visitor's own drag still draws at any size. A choice made here, not his words: he asked that the idle page not keep the graphics card busy with the globe off screen, and a strip of it is off screen in every way that matters to a reader of the story. His to reverse; it is one line (`ample` in `front.ts`).
- **A press whose release never arrives left the Earth in the hand.** When the release goes missing (the browser's own menu opening on the press, another window taking the mouse), the Earth followed the bare pointer wherever it went and the turn never came back. A mouse moving with its main button up now counts as the release.
- **The right and middle buttons opened a city.** A press with either on a ringed light flew to the city's page, and a press anywhere took the Earth in hand. That was so before the turn. Only the main button does either now. The label is a plain link, so the browser's own "open in a new tab" on it is unchanged.
- **A page fetched with nobody asking.** The shell fetches a link's page ahead when a pointer comes to the link. With the Earth turning, the city's label came to a pointer lying still: the browser reports that as the pointer entering the link, and the label's page was fetched (two pages in 22 seconds in one run). A request nobody made is the one thing the security pass was asked to rule out. A mouse now fetches ahead when it moves on a link, not when a link slides under it. A finger or a pen coming down on a link and the keyboard's focus fetch ahead as before.
- **The city's label stood on the masthead.** Seen from some time zones a city comes into the lines' reach in the top corner of a phone's window, where no place beside it is clear of the masthead, the window's edge and the lines. The label then stood across the site's name: by 11 to 58 px in a window of 800 by 360 (up to twenty times in one turn, a second or two at most each), by 34 to 36 px at 390 by 844 (New York, once a turn), and by 11 to 13 px once a turn at 1440 by 900 from two Asian time zones (Gwangju). The same still view gives the same result without the turn, so a visitor's own drag could always do it. With no clear place the label is now left out, as the drop's note is, and it comes back when the Earth has carried the city clear. The lines still run to the city. Moving the lines to another city instead would change which city the page names, which is the design's rule to change, not a check's.
- **Left as they are, on purpose.** A light or the label carried under a pointer that is lying still does not hold the turn; only a pointer that moves does. That is the build's reading of "never moves a light out from under a pointer", written above, and it is his to overrule. `window.ochTurn` stays: only a number from 0 to 90, in place before the page's script runs, changes anything (22 other values and four web addresses were tried and none did), and whoever can set it can already run script on the page.
- **Open.** Nothing here was run on a real phone, in Safari or in Firefox. The missing release was made by swallowing the event in a test; the Mac's own Control-click was not tried on a Mac. The drawing quality steps down when frames run over 34 ms and never steps back up in a visit. Before the turn that rule had a few seconds of drawing to act in; now it has the whole visit, and a phone that caps its frames at thirty a second (33.3 ms) sits 0.7 ms under the line. Not measured: it needs the phone. On a phone held sideways at 568 by 320 and 667 by 331 the instruction's line, and now the switch on it, end 16 and 5 px below the window's bottom edge, as the instruction did before the turn. The browser's own count of layout shift reads 0.027 summed over an hour of turning, in steps of 0.0015 at most: the label's arrow, counted when the label goes to the next city, and the instruction's words when they change. The words, the field and the switch do not move.

### 2026-12-15: A mouse lying still holds the turn only where a click would open a city

Cayden asked for it (15 December 2026): the Earth's own turn should start even when the mouse is resting on the globe. It often never did. While the Earth was at rest the page looked every frame for a light near a pointer that was not moving, and any light within reach of the drop, ringed or not, held the turn (the second line of "What counts as the visitor's act" above). The globe fills the first screen, so a mouse usually comes to rest on it, and every light in the United States has a page. What he fixed: a pointer holds the turn only where a click right now would open a city, which is a ringed light's own target, the city's label or the nearest-city button; a pointer lying still anywhere else holds nothing, with the Earth turning or at rest; a mouse moved with no button down stops the turn only while it moves, and the turn comes back two seconds after it stops; a press, a drag, a key and focus keep their six seconds. This replaces two lines above: "Moving the pointer ... does not" and "the drop on any light (ringed or not ...)". What this thread decided is below.

- **A ringed light's own target is 26 px from its middle.** That is the distance a press with a mouse already took for "on a ringed light" when the drop had chosen nothing, so the hold and the press go by one number (`TARGET` in `src/scripts/front.ts`) and one routine. The ring itself is drawn 10 to 28 px across by the city's size, a fifth less on a narrow window, so the target takes in every ring with room to spare.
- **A click still opens more than the hold covers.** The drop takes the nearest light within its reach (86 px for a ringed one at 1440 by 900), the three lines swing to it, and a click opens it. That is unchanged: narrowing it would change what a click does, which he did not ask for. So over much of the United States a click opens the city the lines run to while the Earth is free to turn. His sentence names the three places that hold; it does not say every place a click opens something must.
- **The turn still brings nothing to a pointer lying still.** A ringed light or the label carried under a parked mouse does not stop the Earth; a pointer that moves onto one does, and so does one lying there while the Earth is at rest. "Holds only when" is read as the least a hold needs, not as an order to stop whenever the turn itself puts a city under the mouse. Read the other way, the Earth would stop for good at the first ringed light to pass under a parked mouse, and the visitor would again have done nothing. His to overrule: it is the test `!turnAt || stirred` on one line.
- **A move counts once the pointer is more than three pixels from where it last counted.** A mouse on a desk trembles and some trackpads send moves that go nowhere. Without this a mouse "at rest" would keep putting the two seconds off. Three pixels is the figure the page already used for "the pointer has really moved" after a city is asked for by name. A move that does not count also takes no light while the Earth turns.
- **A move anywhere on the first screen counts, over the words as well as the picture, and from any kind of pointer.** The globe is behind all of it. A move during the six seconds after a press does not cut them short: the later of the two waits stands.
- **The hold that ends when the pointer leaves a ringed light, the label or the button is followed by two seconds, not six.** Leaving is a move with no press.
- **The note beside a light with no page goes out when the Earth sets off.** It used to hold the turn so it would not change by itself. It now shows while the pointer is beside the light and the Earth is at rest, goes when the turn starts, and comes back when the pointer next moves.
- **The page also listens when the browser says something has come under a mouse that did not move.** That report is not a move and starts no wait. It does two things. It tells the page where a mouse it has not heard from lies, so a mouse parked on a ringed light before the page opened holds the Earth there, and one parked elsewhere gets its drop instead of a hidden cursor. And it keeps "on the label" and "on the button" true: a mouse lying on the label when the lines left for another city (a name typed in the search field) went on holding the turn from a label that was no longer under it. Leaving is always believed; arriving is believed only while the Earth is not turning by itself.
- **A mouse the browser never mentions cannot be known.** If a browser sends a page nothing at all about a mouse parked before it opened, the page has no pointer and the Earth turns, as it did before this change. The test's own browser is one such: its tests tell the page where the mouse is, once by a move to the place it is already at and once by the browser's report alone.
- **Three older tests changed, for these reasons.** "A pointer on a ringed light ... starts again six seconds after the pointer leaves" now expects two seconds, timed from the page's own note of the last move: leaving is plain movement. "The turn alone never puts a light under a resting pointer" ended by stirring the pointer three pixels and back; three pixels is now a tremble, so it stirs six. "The turn moves nothing in the layout, fetches nothing and stores nothing" asked the page every half second which state the first screen was in and needed to catch both. At its speed (a turn in twelve seconds) the view with no page lasts 0.7 to 1.0 seconds, measured, and a page drawing three frames a second answers less often than that, so in two whole runs of the file as a slow machine (`OCH_SLOW=250`) the state went by unasked and the test failed; alone it passed. Nothing in the page had changed there: the test has no pointer. The page now also reads the same boxes itself each time that state changes, and the test checks those readings as it checks its own. What it demands is the same and it misses nothing it caught before. Every other test of the turn passes unchanged.

### 2026-12-15: Break and security pass on the resting mouse (a thread that built none of it)

Five faults, each with a test that failed first (`tests/turn.spec.ts`, under "the resting mouse when things go wrong": seven tests that failed on the build as it was handed over, and an eighth that guards what already held). What was tried, what was measured and what was not is in the pull request. Two lines of the entry above are corrected here.

- **A trembling mouse stopped the Earth at the first label to pass under it, and the label's page was fetched.** A hand resting on a mouse sends moves of a pixel. As built, such a move did not count as a move, but the page still took "the pointer is on the label" from it. So the first label the turn carried under a resting hand stopped the Earth for good (0 degrees in 8 seconds) with the visitor having done nothing, which is the fault this change set out to end. The shell fetched that city's page ahead as well, since it fetched on any mouse move over a link: the request nobody made that the last pass ruled out for a mouse lying still. Now what lies under the pointer holds the turn only while the pointer's place is its own (next line), and the shell fetches ahead on a mouse move only once the mouse is more than three pixels from where it last counted, the front door's own measure of a mouse at rest.
- **A ringed light the turn had carried under a parked mouse held the Earth for good once anything else had stopped it.** The build's rule was that arriving under the pointer is believed only while the Earth is not turning by itself. So a key pressed, or the tab hidden and shown again, stopped the Earth for a moment; the page then looked under the mouse, found the light the turn had brought there, and never set off again. Measured with a mouse parked at free places over the eastern United States: 5 of 16 such pauses (Milwaukee, Memphis, Columbus). The label in the same position did not hold, so the two disagreed. The rule is now one flag (`chose` in `src/scripts/front.ts`): the pointer's place is its own when it moved there by more than three pixels, or when the page first found it lying there with the Earth not turning; the Earth turning by itself takes that away until the pointer next moves. A ringed light, the label, the nearest-city button and the drop all go by it. This carries the build's own reading ("the turn brings nothing to a pointer lying still") through a pause. It does not settle the reading: if Cayden wants the other one, where a ringed light under the pointer holds however it came there, `chose` stays true and the Earth stops at the first ringed light to pass under a parked mouse. One line.
- **A page scrolled under a parked mouse left the pointer where it had been.** The pointer's place on the first screen was kept from its last move. One notch of the wheel with the mouse on New York's light took the light 160 px from under it and the Earth stayed held (8 seconds; a click there opened nothing). The other way round, a scroll that brought a ringed light under the mouse did not hold. The page now works the place out again on every scroll, from where the mouse lies in the window. A scroll is the visitor's act and the Earth has not turned, so the place stays the pointer's own: a light the scroll brings under the mouse holds, and a click opens it.
- **A mouse back from the masthead to the place it left had not moved.** Only moves on the first screen are heard. A mouse that went up to the masthead and came back down to the same pixel was compared with where it last counted, so it was no move: no two seconds, no light. Leaving the first screen now forgets the last counted place, so coming back is always a move.
- **A mouse left on a link since before the page opened had that link's page fetched at its first tremble.** With the mouse parked on "Rankings" in the masthead (the place a visitor's mouse is left at after a click on the page before), nothing was fetched while it lay still, and the first move of a pixel fetched the page: the first the shell heard of the mouse counted as a move onto the link. The first move a page hears from a mouse now only says where it lies. A real move after it, more than three pixels, fetches as before.
- **Corrected: where a click opens a city.** The entry above says a click opens the city the lines run to from as far as the drop reaches (86 px). It does not, and did not before this change (the same code is on `v3` from before the turn): the button going down ends the drop's choice, so a click on the picture opens a city within 26 px of a ringed light or on the city's label, and nowhere else. Measured at 24 and 64 px from the light the lines ran to, with the button held from 0 to 300 ms: 8 of 8 clicks opened nothing, on the build as handed over and after the fixes, and the same with a real pointer in a windowed browser. So the hold and the click already go by one distance, which is what his sentence asks. Nothing was changed. Whether a click should open the city the lines run to is a design question, and his.
- **Corrected: a mouse parked on a ringed light before the page opened.** The entry above says such a mouse holds the Earth there. It does once the browser has told the page where the mouse is. In the test's browser run in a window, with a real pointer placed by the display server, a page that opened under a parked mouse heard nothing at all wherever the mouse lay (a free place, New York's light, the label's place, the masthead), and the Earth turned in all four. The page cannot know more than the browser tells it; at the mouse's first tremble it learns the place and holds. The builder's clip from his Mac shows the turn setting off under a mouse parked on a free place. A mouse parked on a ringed light was not tried on a Mac, in Safari or in Firefox.
- **Left as they are, on purpose.** After a touch the page forgets the mouse: a tap on the open Earth, and the turn comes back six seconds later with the mouse still parked on a ringed light. Machines with both are few and the mouse's next move puts it right. After a drag the mouse is often left where a click opens a city, and there the Earth stays until the mouse moves: in 16 drags over the eastern United States with the mouse left where the button came up, the turn came back in 8 and the Earth held in 8, on the label in 2 and on a ringed light's own target in 5 (the ground travels with the hand, and the label stands beside its city), and once for the reason under "Open". His sentence says those places hold, and the drag was theirs. If the turn should come back after a drag whatever lies under the mouse, that is a change to his rule, and his. A move on the masthead does not stop the turn, since only the first screen is listened to. The first tremble of a mouse the page has not heard from counts as a move on the first screen (two seconds, and the place becomes the pointer's own): that is how the page learns where a parked mouse lies.
- **The security pass** is in the pull request: what the new listeners read, the requests counted on the build before and after, what is stored, and the fetch-ahead rule. It changed nothing beyond the two shell rules above, which only narrow when a page is fetched ahead.
- **Open.** Nothing here was run on a real phone, in Safari or in Firefox, or with a real trackpad: the tremble and the moves that go nowhere were made by the test's mouse and by the display server's pointer. A tab was never truly hidden: the page was told it was, as the build's own tests do. A change of the browser's zoom under a still mouse was not tried. One thing seen and not settled: a press on the very edge of the city's label, then a move, was taken by the test's browser for a drag of the label's link (any link can be dragged out of a page). It cancelled the page's own drag, and when it ended the browser reported the label under the mouse at the place the mouse had before the drag, ten pixels from where it lay. The page held on that word, and a click at the true place opened nothing (1 of 16 drags, and again 1 of 9 at the same place). A scripted mouse cannot show whether a hand's mouse does the same: a browser with a real cursor reports from where the cursor is. The label could be made undraggable, which is a change to the label and was not made here.

## The front door's long exposure (2026-12-15)

Cayden asked for it (15 December 2026): one bold idea on the front door with everything else quiet around it. The visitor can speed the Earth up, and at speed the city lights stretch into lines, as in a long exposure taken from orbit. A city is a light and a voice is a line on this site, so the effect says what the site says. What he fixed is in his plan (a dial of three steps, trails at Fast, a warm band on the limb, stars, no new dependency, nothing stored, no new request). What this thread decided is below. `DESIGN.md` sections 8, 19, 20 and 25 describe the result.

### 2026-12-15: The dial takes the place of the "Hold it still" switch

- His plan says "beside Hold it still, a three-step control: Still, Slow, Fast". Built literally that is two controls that both stop the Earth: the switch and the dial's Still. So the dial is where the switch was, and its Still step is the switch's stop (the one WCAG 2.2.2 asks for). One control, one line, the same place. His to reverse: the switch can come back beside a two-step dial.
- It is a radio group ("How fast the Earth turns") of three buttons. One Tab stop; arrow keys, Home and End move the choice and do not wrap, because the steps are an order from slow to fast and not a ring; Space and Enter choose the step in focus. The chosen step is white with a Sodium point before it and the others are grey and underlined, so the choice is not told by colour alone. Each target is 44 px high; the words are the instruction's own size.
- No layout shift. Every step keeps room for the point, so a choice changes no width. The dial takes the switch's line and is 11 px shorter than the switch was (the instruction block is 39 px high at 1440 by 900 where it was 50; the key, the field and the masthead are where they were at 320, 360, 393, 768, 1024 and 1440 px wide and at 667 by 331, measured before and after). The first word hangs its point in the page's margin so "Still" starts where the instruction starts; on a phone's 16 px margin the first target would have begun 3 px outside the window, which the layout test caught, so the first step has room for its point and no more.
- A press or a key on the dial does not stop the Earth, though one anywhere else on the page does. Otherwise choosing Fast would stop the Earth for six seconds first, and "it eases between speeds" could not be true.
- Choosing Slow or Fast sets the Earth off at once, also from Still and also inside the six seconds after another act. Choosing a speed is asking for the turn.
- Going to Still, the Earth eases to rest over the same second; it does not stop dead. Still is for the visit, like the switch was.
- Everything that stopped the turn at Slow stops it at Fast, for the same times (a key or a press for six seconds, a moved mouse for two, a pointer on a ringed light for as long as it lies there). So with a mouse, Fast is seen with the hand off it. That follows from his rule that the Earth gives way to the visitor, and it is his to change: a moved mouse could be let through at Fast.

### 2026-12-15: Fast is one turn in 45 seconds

- His starting point, kept after looking at stills of Fast at 30, 45 and 60 seconds a turn at 1440 by 900 and 393 by 852. At 60 the lines are stubs (about 45 px on a desktop, 20 on a phone) and read as a smear. At 30 they are long and fine, but a city crosses a desktop window in under six seconds, too quick to rest the eye on and to press a ringed light. At 45 a light's line is about 65 px on a desktop and 30 on a phone and a city takes about eight seconds to cross. One number, `FAST` in `src/scripts/front.ts`.
- Judged from stills drawn in software in the cloud and from the clips made on his laptop. How it feels in the hand on a phone was not judged.

### 2026-12-15: How the lights are drawn out

- The length is the turn above Slow times a shutter time: 0.45 seconds (`EXPOSURE`). Slow gives exactly zero, so "nothing at Slow" is a fact of the sum and not a threshold, and the line grows from nothing as the speed eases up. A real camera would also draw a short line at Slow (half a degree); that was left out on purpose, his plan says nothing at Slow.
- The Earth turns about its own axis, so every light moves along its line of latitude. The picture of the Earth therefore reads the night-lights image again further along the same latitude: up to twelve readings (eight on a phone, and wherever the globe has lowered its quality), weighted so the line fades away from the light. The readings come from a coarser level of the same image, chosen so neighbouring readings overlap; a first try that jittered them from pixel to pixel drew a hatching and was dropped. No second image, no extra pass, no buffer kept from the frame before.
- The cities' own points (the second pass the globe already had) are each drawn as a tapered stroke from where the light was to where it is. The point is made large enough to hold the stroke, up to the largest point the graphics card allows. With no trail the stroke's sum is the old round light, to the digit.
- The head of a line is the light itself, as bright and sharp as at rest. A long exposure of a moving light has no head; this one keeps it so the cities stay readable and a ringed light is still a thing to press where it is.
- A ring fades as its light draws out, and comes back with it.

### 2026-12-15: The three lines and the label step aside

- While any trail shows, the three lines, the label and the "no page in view" instruction are put away with a 0.3 second fade, and come back over 0.45 seconds once the speed is back at Slow, to whichever city is then in view. The label cannot be pressed while it is away. Ringed lights on the globe can.
- "While trails show" is every moment the speed is above Slow, so the lines go as the Earth starts to speed up and are back when it has finished slowing down.
- When something holds the Earth at Fast (a key, a press, a pointer on a ringed light), there is no trail, so the lines and the label are back for as long as the hold lasts. That is what makes a city at Fast openable: stop the Earth on it and it has its label again.

### 2026-12-15: First light is on the right-hand limb

- The Earth turns eastward. Seen with north up, and with the sun fixed behind the Earth as this page has it (the face shown is the night side), the ground moves from left to right, which is how the turn was built on 14 December. A city in the night is therefore being carried toward its sunrise, and its sunrise is at the right-hand limb. The left-hand limb is where places come round from the evening. A warm band on the left would be a sunset the cities are leaving.
- The band is the limb's own thin line of air, changing colour from its blue to the arrival's far light (`#ffd48f`) and brightening by up to 70%. No new colour: that light already means "a city in daylight" on the city page. A first try added warm light on top of the blue and came out white.
- Strength: none at Still, half at Slow, whole at Fast, following the chosen step as it eases. It follows the chosen step and not the moment's speed, so a key pressed at Fast does not make the limb flicker while the Earth waits.
- It is whole by a third of the way round to the right. A phone's window shows no more of the limb than that; with the first setting (whole at half way round) a phone never saw the warm colour.

### 2026-12-15: The stars

- Drawn by the pass that draws the Earth, from a fixed pattern: the sky is cut into squares of 38 px, 16 in 100 hold one star at a fixed place with a fixed brightness. Nothing in it depends on time, so nothing twinkles. Each star is a soft round a little under a pixel across, so drifting it does not flicker from pixel to pixel either. Colour: a cold white, close to the limb's blue.
- They drift the way the ground goes at a twenty-fifth of its speed. Still stars behind a turning Earth read as stuck to the glass; a small drift reads as distance.
- The masthead's words put out the stars under them, as the headline puts out the lamps. On a phone the sky is a strip under the masthead, so a phone shows two or three stars at most.
- First light and the stars are part of the turning picture only. They are absent at Still, with reduced motion, without WebGL, for the still picture's own screenshot and for every test that holds the Earth, so the still image and the old pictures are unchanged. A visitor who chooses Still sees the stars fade out over the second the Earth takes to stop. His plan says "both are off at Still with reduced motion"; this reads it as off at Still and off with reduced motion.

### 2026-12-15: The instruction ends sooner where the whole of it took a second line

- Found by running the dial's tests as a slow machine, which lets the Earth turn further during a test. "Drag to turn the Earth. Click a ringed light to open its city and the voices that pass their checks there." needs 768 px. A window 768 px wide gives the words 743, so the instruction took two lines there, and the instruction for a view with no page takes one: each time the turn brought an ocean under the camera, the key and the search field moved down by a line (19.5 px), and back up when a city came. The same on a phone 320 px wide, where "Drag to turn. Tap a ringed light to open it." needs 306 px and has 288. Both are older than the dial (the turn's own layout test runs at 1280 and 412 px, where there is room), but Fast brings an ocean within seconds.
- In a window under 53rem (848 px) wide the sentence for a mouse ends after "its city", and in one under 370 px the sentence for a finger ends after "a ringed light". Each is the same sentence with its tail hidden in CSS, so nothing is decided in script and the first paint already has it. (First set at 52rem and 360 px; moved the same day for the reason in the entry on browsers below.) Measured after: one line of instruction at every width from 320 to 1440 px by touch and from 473 px by mouse. A mouse in a window narrower than 473 px still has two lines of it, as it had before; not changed.
- Older, and fixed here later the same day (GitHub's machine caught it as a layout shift at 320 px, with the Earth at Fast over an ocean): the phone's sentence for a view with no page, "No page here yet. Nearest: (city).", took a second line on a small phone. Measured over all 139 cities with a page: 42 names at 320 px, 2 at 360 px (Saint Petersburg, Santo Domingo), none from 375 px. With its longest name the sentence is 343 px wide and a window gives it 32 px less than its own width. So a small window says "No page here. Nearest: (city)." (315 px at most) and a smaller one "Nearest page: (city)." (246 px). All in CSS, as the other wordings are. The entry of 14 December that left this open is closed by it. The first breakpoints, 380 and 352 px, left the longest name 5 px to spare, and that was not enough: see the next entry.
- **Browsers do not set the same line to the same width, so a wording is shown only where it has room to spare.** GitHub failed the every-name test at 352 px for one name, Saint Petersburg, twice, while it passed here. The cause is the browser build and nothing about the machine: GitHub runs the headless Chrome that Playwright downloads (153.0.8010.12), and the cloud machine these threads work on has a newer build in its place (158.0.8127.88). With the same font file, Chrome 153 sets these lines 2 to 3% wider: with the longest name, 352 px against 343 for "No page here yet. Nearest:", 324 against 315 for "No page here. Nearest:", 252 against 246 for "Nearest page:", 318 against 311 for the finger's whole sentence, and the mouse's whole sentence needs a window of 810 px against 793. Which of the two a visitor's own browser agrees with is not known, and Safari was not measured. Rule from here on: a wording is shown only where the wider of the two measures leaves at least 4% of the line to spare. That moved four breakpoints: the phone's "yet" wording from 400 px (was 380), "No page here. Nearest:" from 370 px (was 352), the finger's whole sentence from 370 px (was 359), the mouse's whole sentence from 848 px (was 833). So a phone 360 px wide now reads "Drag to turn. Tap a ringed light." and "Nearest page: (city).", and one 375 to 393 px wide reads "No page here. Nearest: (city)." where it read "No page here yet. Nearest: (city)." before. The test now sets every name at every width from 320 to 430 px and wants one line and 3% to spare each time, for both sentences a finger has; it failed first on the old breakpoints in both builds (5 px to spare of 315 here; a second line there). Before a push, a test that measures words can be run in GitHub's build here by giving Playwright the headless browser as it was downloaded (`launchOptions.executablePath`).
- The dial's layout test first compared every box whole. On a desktop the key and the field are as wide as the instruction, and the instruction is as wide as its words, so their widths change when the words do. The test now goes by the rule the turn's layout test already had: where each block starts and how tall it is must not change; the masthead and the dial keep their widths as well. (For a few hours it left out a view with no page under 375 px; with the wordings above it no longer does.)
- The test of the lines coming back at Slow assumed a city would be in view by then. On a slow machine the Earth had turned on to the Pacific. It now accepts either: the lines on a city, or the instruction naming the nearest one, whose button it then presses.
- A rounding guard: the turn's speed is never more than the chosen step's own, so at Slow the speed past Slow is exactly nothing and no stray frame can count as a trail.
- One older test fails as a slow machine on this cloud machine, on this branch and the same way on `v3`'s own build (741411ca): "over a view with no page the instruction names the nearest city" cannot put the pointer on the nearest-city button, because at that test's speed cities pass through the view and the button comes and goes. Not touched here; open.

### 2026-12-15: Tests

- The turn's helpers moved from `tests/turn.spec.ts` to `tests/earth.ts` so the dial's tests share them. The old switch's test went with the switch; `tests/dial.spec.ts` covers what it covered (stop for good, set off again without the wait, nothing stored or fetched). Two tests that used the switch as a tool to hold the Earth now use the dial's Still.
- The streak's length, first light, the stars and their drift are read from the values the globe hands the graphics card, the way the turn is. The picture itself is not compared: software drawing in the cloud differs from a graphics card by a little in every pixel.

### 2026-12-15: A drawn-out light gives up readings before the picture gives up size

- Measured with no graphics card (this cloud machine draws in software, as GitHub's does), at 1280 by 720: 37 draws a second at Slow, the same as `v3`'s own build, and 16 at Fast. The extra readings of the night lights are the whole of the difference. On Cayden's laptop the same frames take 8 ms at either speed.
- A machine that cannot keep its frames gets a smaller picture, and keeps it for the rest of the visit (the rule from before). With that rule alone, a visitor on such a machine who tried Fast paid for it with the picture's size at Slow as well. So where twenty frames run long while lights are drawn out, the readings go first: to six tenths, twice at most, and never below four. Only then is the picture made smaller.
- A smaller picture has a shorter line in its own pixels, so the readings also follow its size: 12 on a wide window and 8 on a phone at full size, times the picture's scale, never below four. Fewer readings are taken from a coarser level of the image (the rule the streak already had), so the line stays one stroke. Its length does not change.
- Test first: "a machine that cannot keep its frames at Fast reads each light's way fewer times, down to four, before its picture is made any smaller" read 8 readings where it wanted 4 before the change.

### 2026-12-15: Four older mouse tests failed on GitHub and were reworked; no rule of the page changed for them

- GitHub's machine failed one to four tests on each of the first four runs of this branch, all green here. Reproduced here by holding Chromium's graphics process back to about five draws a second while the page's own thread stays quick, which is how GitHub's machine is slow. Wasting time in each frame (`OCH_SLOW`) and one processor core do not reproduce them. With the same hold-back the old tests fail on `v3`'s own build too (5 of 12 runs), so they were near their limit before; this branch put them over it in two ways.
- First: the old switch stopped the Earth dead, and Still takes a second. Two tests stop the Earth to read where the label is, then put the mouse beside it or on it. They waited for two looks at the lines, half a second apart, to agree; on a machine that draws nothing in that half second the looks agree while the Earth is still slowing, the label moves on, and the mouse lands beside where it was. The `gear` helper now waits out the second by the page's own clock when it sets Still.
- Second, found once the first was fixed: on an Earth that is truly at rest, a mouse that comes to rest has a place of its own, and the page answers it. The drop takes the nearest light, and the lines and the label may leave for that light's city. The two tests had passed because their mouse came down before the lights were all on and the drop awake. The helper `beside` now puts the mouse down, waits for all of that to settle, reads the label again and follows it if it has gone elsewhere; `labelComes` watches from inside the page and gives up after four seconds where the Earth is not turning (the mouse lies on a ringed light), so the next place is tried sooner.
- The test "the page scrolled a little under a mouse lying still brings a ringed light under it" turned the wheel in the 1.2 seconds between the lights and the turn's setting off. Held to one processor, this machine lost that race on `v3`'s own build as well. The test now opens its page with the turn set to nothing, as its scout's page is, so the Earth is at rest exactly where the scout read it for as long as the wheel takes; then it sets the dial to Fast, the one step that turns there, and the Earth must hold. Checked that it still fails when the page forgets to work out the pointer's place on a scroll (it turned 66 degrees).
- "The page scrolled a little under a mouse parked on a ringed light" timed its two seconds from when the test learned the page had scrolled, which was a second late on GitHub. It now times them from the page's own note of the scroll.
- The dial's test of the line's length at Fast wanted more than two draws in a fixed 1.3 seconds; GitHub's phone profile drew two. It now waits for the third.

### 2026-12-15: What was not measured

- Frame rate was measured on one laptop (Cayden's, the same as on 14 December); the figures are in the pull request. No phone was measured. "The phone tier keeps its frame budget" is met in the sense that a phone gets eight readings in place of twelve and the same passes as before, and gives up readings before picture size where its frames run long; whether an older phone holds 60 frames a second at Fast is not known, and neither was it known for Slow.
- Safari and Firefox were not run. The largest point a graphics card will draw differs; where it is small, a city's own point draws a shorter stroke than the picture's line beside it.

## The long exposure's design review (2026-12-15)

A thread that built none of the long exposure scored the dial, the trails, first light and the stars against the bar of 8 at 320, 393, 1024 and 1440 px wide, by look and by use (Cayden's plan, task 5). First light and the stars were at the bar and are unchanged. The trails and the dial were at it by look, by finger and by keyboard, and under it with a mouse. The three changes below are what brought the mouse's use to the bar; none of them changes a rule of his. The scores and what each rests on are in the review's report, with the pull request.

### 2026-12-15: A line is what the shutter holds, so a stop draws it back and does not cut it

- Found by use. The line's length was the speed of the moment times the shutter's time. Whatever stopped the Earth at Fast (a mouse moved with no button down, a press, a key) therefore took every line off the picture between one frame and the next: about 65 px of each light gone at a cut, on a desktop, with the three lines and the label snapping in over it. With a mouse this is what happens every time the hand leaves the dial, so it was the most seen moment of the effect and the roughest.
- The line is now what the turn has carried the ground past Slow while the shutter was open, the last 0.45 seconds (`shutter` and `exposed` in `src/scripts/front.ts`). At a steady speed that is the same length as before. Speeding up, it follows the speed 0.45 seconds behind at most. Stopped, each line draws back into its light over 0.45 seconds at the speed the light had, which is what a shutter held open would do. A frame at Slow or slower puts nothing in, so nothing at Slow and at Still is still a fact of the sum.
- What it costs: the three lines and the label come back 0.45 seconds later than they did, after a stop and after a change down to Slow. The earlier entry that says there is no trail when something holds the Earth at Fast is true from 0.45 seconds after the hold begins.
- Reduced motion asked for in the middle of a visit, print and the still picture's own screenshot empty the shutter at once: there the picture has to be the plain one from that frame on. A first screen scrolled out of view empties it too, and a tab that was hidden comes back with nothing in it, because every frame it held is by then older than the shutter's time.
- Left as it was, and Cayden's to change (the builder flagged it too): a moved mouse still stops the Earth at Fast, for two seconds after it comes to rest. The stop is his rule of 14 December. Only how the stop looks was changed.
- Test first: "at Fast, when something stops the Earth the lights are not cut off" failed on both profiles before the change (1.58 degrees of line owed 217 ms after the stop, none drawn).
- The test goes by each frame's own time, the clock the page's loop counts by, and the test watch now keeps it beside the time a draw reached the graphics card (`f` in `tests/earth.ts`). Its first form went by the second of those and wanted three draws inside the 0.45 seconds. GitHub's machine draws one or two in that time, and that form failed there on both profiles while it passed here; held back the same way here (the graphics process stopped four fifths of the time) it failed every run. By the frames' own times the sum is the same on a machine that draws five frames a second as on one that draws a hundred, so the test checks every draw it gets to a fiftieth of the full length, and asks only for the draw that moved the Earth last and the draw with no line. When the lines came back is noted by the page with its own time, because a slow machine has the Earth at Fast again before the test comes to look.

### 2026-12-15: A mouse on the dial holds nothing

- Found by use. A press and a key on the dial were already let through, so that choosing a speed does not stop the Earth. A mouse moving on the dial was not: it counted as a moved mouse on the first screen and held the Earth for two seconds. So with a mouse the Earth had always stopped by the time the hand reached a step. Going from Fast to Slow it stopped dead, waited and then crept up to Slow, and the ease between speeds that the plan asks for was seen only by a finger and the keyboard.
- Now a mouse's moves on the dial hold nothing and do not make the place under the mouse its own. A move anywhere else on the first screen holds as before, so a hand on its way to the dial across the Earth still stops it for those two seconds, and choosing Slow or Fast sets it off at once as before.
- Test first: "a mouse on the dial holds nothing and has no drop" failed before the change.

### 2026-12-15: The drop closes over the dial

- The drop (the lit round that follows a mouse) closes over the search field and its matches. The dial stands in the same block and was left out, so a mouse resting on the dial kept the drop open under it: a lit round behind the three words and across the headline, for as long as the visitor watched the lights at Fast. The old switch had the same place, but nobody rested a mouse on it. The dial is now in the list (`OFF_PICTURE`).
- The same test covers it: the drop's strength is read from the value the globe hands the graphics card, and it must be nothing with the mouse on the dial.

### 2026-12-15: What the review left alone, and what it did not check

- Nothing was cut. The stars are the one of the four that could go with the least loss: a phone shows none (its sky is under the masthead) and a desktop shows two to seven. They stay because they cost the eye nothing and give the turn something to be measured against.
- The grain of the ground at Fast over India and China is the night-lights image's own, the same at Slow and on `v3` before this work; not the trails'.
- From an American time zone, Fast reaches the dark Pacific in about six seconds and stays there for about twelve. That follows from the speed and the Earth, and was left.
- Not checked: frame rate on a real graphics card after the change to the line (the sum is over at most 0.45 seconds of frames, so a few dozen numbers a frame; the cloud draws in software and cannot say), a real phone, Safari and Firefox.

## The long exposure's break and security pass (2026-12-15)

A thread that built none of the dial or the long exposure tried to break them and looked at what they let in (Cayden's plan, tasks 6 and 7), on pull request 90 with the design review's changes on top. Three faults, each with a test that failed first (`tests/dial.spec.ts`, under "the dial and the long exposure when things go wrong"). What was tried and found sound, what was measured and what was not checked is in the pull request's report. The second of the three reverses a line of the build's own; it is marked, and it is Cayden's to reverse.

### 2026-12-15: On a small phone the nearest city's name was Fast's to press

- Over a view with no page the instruction ends in the nearest city's name, which turns the Earth to it, and the dial has the line below. Under 370 px wide the instruction has its shortest wording ("Nearest page:"), which starts the name 129 px from the left. The dial's last step runs from 118 to 180 px, each step's target reaches 13 px up into the line above, and the dial comes after the instruction in the page, so it lay on top. The lower part of the name, letters and all, was Fast's.
- Measured at 320 and at 360 px wide with "Callao" and "Lima": 56% of the name's target went to Fast, and a finger on the middle of the name chose Fast and turned to no city. Over all 139 names at 320 px, between 20% and 56% of a name's own letters were the name's to press. From 370 px no name stands over the dial. On `v3` before the dial the name stood 226 px from the left and the switch ended at 94, so this came in with the dial and its shortest wording.
- Now the name is laid over the dial, and under 370 px its target ends with its own line. Each keeps the whole of its own word. There the name has 31 px of height and the step under it 32 (WCAG's smallest target is 24); at every other width, and for the two steps the name never stands over, nothing changes. The other way to do it, moving the dial down a line while the name shows, would move the dial every time the turn brings an ocean, which the page rules out.

### 2026-12-15: A press that lands while the lights are drawn out stops the Earth and opens nothing

- **This replaces one line of the build's**, in "The three lines and the label step aside" above: "The label cannot be pressed while it is away. Ringed lights on the globe can." They cannot now. A choice made here, not his words, and Cayden's to reverse: take out `unseen` in `src/scripts/front.ts` and the test goes with it.
- As built, a press on the globe at Fast opened whichever city with a page lay within reach of it (44 px for a finger, 26 for a mouse), as at Slow. But at Fast the rings are faded, the three lines and the label are away, and the ground goes by at 70 px a second on a phone and about 150 on a desktop. Nothing on the Earth says which light has a page, and a finger cannot follow one. So the press that opened a city was a press meant to stop the Earth.
- Measured on a phone over Europe: ten taps aimed at where the lines' city had been about a second before (the time a tap sent to a busy page takes to land) fell along the latitudes of northern Europe's cities, and seven of them left for a city's page: Stockholm, Leeds, Liverpool, never the city aimed at. Ten taps at fixed places in the upper two fifths of the window, north of those cities, opened nothing.
- Now a press that lands while any light is drawn out only stops the Earth, as every press does. The lines draw back in 0.45 seconds, the rings and the label come back with them, and the next press chooses as before: which is what the build's own entry says makes a city at Fast openable. A press that turns into a drag is a drag as before. With a mouse this is felt only by a click inside the 0.45 seconds after the mouse's first move has stopped the Earth.
- Left as it is: Enter on the globe opens the lines' city also in that 0.45 seconds, with the lines still drawing back. The keyboard's city is the one the label names, and focus on the globe has already stopped the Earth.

### 2026-12-15: The stars are carried on from where they are

- The stars drift with the turn. Where they stood was worked out afresh in every frame as the whole turn so far times the drift for one degree, and that drift goes by the size of the picture. So any change of window moved the stars by the whole turn so far times the change, more the longer the Earth had turned. Measured on a window taken from 1440 to 1300 px wide with the Earth held: 4 px at once, 21 px after 20 seconds at Fast, 38 px after 40, which is 0.85 px for every second at Fast. A window dragged by its edge after some minutes slid the stars about as it went.
- Each frame now carries them on from where they are, by what the Earth has turned since the frame before. A change of window leaves them where the turn put them; the drift itself is the same. Nothing else in the picture is placed from a running total.

### 2026-12-15: What the pass left alone

- A second finger on the dial while the first is dragging the Earth is not heard: the browser gives no press to a second finger. So on a phone the speed cannot be changed in the middle of a drag. With a mouse and the keyboard it can, and the Earth then waits for the hand and comes back at the new speed.
- A press on the dial in the first tenth of a second, before the script has run, is not heard (one of six early presses). The dial is in the page from first paint so nothing moves when the script arrives; on a slow line that moment is longer.
- In print the lights are not drawn out, and first light and the stars stay as the step chosen has them. Print hides only the dial.
- When the first screen is scrolled more than half away at Fast and brought back, the three lines and the label show for the moment before the lights are drawn out again.
- Older than the dial and still open: with a mouse in a window under 473 px wide (a desktop at 400% zoom) the instruction has two lines in one state and one in another, so the dial moves a line when the turn changes it (a shift of 27.7 measured at 320 by 256). On a phone held sideways at 568 by 320 the dial's line ends 16 px below the fold; it is reached by scrolling and works there.
- The drawing quality and the count of readings never come back up in a visit (the build's rule, unchanged).
- Not checked: a real phone, Safari, Firefox, a real graphics card (the cloud draws in software, so nothing here says how many frames a second Fast keeps), a window truly minimised (the test display has no window manager; a tab truly hidden behind another was checked, for 5 seconds to 5.5 minutes), and a second finger other than through the browser's own touch emulation.

## Two browser tests that failed once each on GitHub (2026-12-20)

After pull requests 90 to 92 merged on 18 December the `site` job failed twice, one test each time with the other 1,076 passing: `tests/turn.spec.ts` "over a view with no page the instruction names the nearest city" on the desktop profile, and `tests/dial.spec.ts` "at Fast every light is drawn out" on the phone profile. Cayden asked why each is unsteady on GitHub's machine and whether either is a fault a visitor could meet (his plan of 19 December, task 4). The first was a fault in the page, fixed here with a test that failed first. The second was a race in the test. GitHub's first three runs with that fix then failed on four other tests: a mouse test that led to a second, smaller fault in the page, fixed here with a test that failed first, and three dial tests that fail on the slowest of GitHub's machines, reworked here. The numbers are in pull request 93.

### 2026-12-20: The lines' reach no longer follows the instruction that is showing

- The three lines may not run to a city under the words, and the page takes how far right the words go from the words' own box. That box is as wide as its longest line. On a window a mouse has, from 848 px wide to about 1,900, the longest line is the instruction, and the instruction for a view with no page ("No city with a page in this view yet. The nearest is Melbourne.") is the shorter sentence: the box ended at 593 px with it and at 825 with the usual one at 1280 by 720, at 534 and 817 at 1024 by 768. The page read the box again each time the instruction changed.
- So a lone city standing between the two ends, level with the words, was in the lines' reach while the short sentence was up and out of it while the usual one was. Each frame undid the one before: the instruction, the label and the three lines changed places on every frame. Measured on `v3` as it stood: for 10 degrees of the turn at 1280 by 720, which is 8.3 seconds at Slow (11.8 degrees at 1024 by 768, 10.8 at 900 by 700, 2.6 at 1440 by 900); without end on an Earth at rest; and without end under a mouse lying where the city's name came up, because the name is a button, a mouse on it holds the Earth, and it came back under the mouse every other frame. One of 150 resting views picked at random showed it at 1280 by 720. A window under 848 px, one of 1920 px, and a phone did not: there the box is the same with either sentence.
- Now the box is read with the usual instruction up, whichever is showing, and it is not read again because the instruction changed. Which lamps go out under the words still follows the instruction, as its own step (`shade` in `src/scripts/front.ts`). The reach is one thing in both states, so a city beside the words has the lines or it does not.
- What that costs: with the short sentence up, a city in the stretch the longer one would cover is named in the instruction and gets no lines, though the short sentence would leave room. Its name turns the Earth to it. The other way, letting the lines in and then holding them, needs the page to remember which state came first, and can still change places at the stretch's edge. A reach that does not depend on what is showing cannot.
- The test (`tests/turn.spec.ts`, "a lone city that comes in beside the words takes the lines once") turns the Earth past such a city and counts in the page, frame by frame, how often the instruction changes while that city has the label: 95 times in 9.1 seconds on `v3` as it stood, once now. Then with the Earth at rest and the city in the middle of the stretch: no change in two seconds, none after a change of window, the page asleep, and the name's press brings the label. It checks that it has its case, so it cannot pass by missing it.

### 2026-12-20: Two tests no longer press or hover a button on the word of an earlier look

- The nearest city's name is a button the turn takes away the moment a city comes into reach. Both tests looked ("the no-page instruction is up"), then acted on the button in a second step, and GitHub's machine let a city in between the two.
- The dial test's press found the button, which read "Tokyo", hidden 151 times over about 75 seconds and the test ran out of time. Nothing was wrong on the page: the lines had run to Tokyo, which is what the test wanted to see. Its end now waits for the lines to be on a city, tries the press with five seconds only while the instruction is up, and takes a press that found the button gone as the turn having brought a city.
- The turn test's hover met the fault above. Its own race is closed as well: a mouse sent once to where the button stood can arrive after it has gone, and a second arrival at the same place is not a move, so the Earth would not hold. The helper `ontoNearest` (`tests/earth.ts`) sends the mouse by a real move each time the button is there, until the page says the mouse is on it.
- Left alone: `tests/pages.spec.ts` "turned to a view with no page, it says so and offers the nearest city" reads the name and then clicks it with the Earth turning at Slow. The name there changes about six seconds after the lights and the click follows at once. It has not failed on GitHub.
- Measured since (phone profile, Chrome 153, New York time zone, the Earth at twelve degrees a second): the Pacific stretch with no page lasts about 53 degrees of turn, 44 seconds at Slow, and names San Francisco, Portland and then Tokyo. Once Tokyo comes into reach some city is in reach for the next 194 degrees or so, 162 seconds at Slow. The button is shown in every frame of the stretch and in no other. So a press that misses the stretch's end waits longer than the test had left.
- Not shown in a run: the order of events itself (a city arriving between the look and the press) is read from GitHub's log and the code, and was not forced here.

### 2026-12-20: The label keeps its place while a mouse lies on it

- GitHub's first run of the fix above failed on another test, `tests/turn.spec.ts` "a mouse that trembles is at rest for the label too", and so did the checking thread's run: the mouse had really moved onto the label, the label was still the same city's, and yet it was no longer under the mouse and the Earth turned at once. The test passed 10 of 10 here with the graphics process held back.
- The cause found: the label ends in a short line that lengthens when its link is pointed at (`.go` in `src/styles/global.css`), so a label is about 15 px wider with a mouse on it (New York's 171 to 186, London's 186 to 201, Chrome 153). The page looked at the label's place beside its city on every frame with the width it had then. A label with less room than that left to the window's edge fitted without a mouse and not with one, took another place beside its city, and left the mouse lying on the Earth.
- Shown twice. After nine seconds of the turn from a New York opening and a stop with Still, New York's label stood 9 px from the last place it fits; a mouse put on its middle found, within a quarter of a second, the label gone and the lines on San Antonio. And in the new test Seattle's label, with 5 px left, went 223 px over to the other side of its city, and a press where it had been opened nothing.
- A visitor could meet it. The turn carries each label to such a place as its city goes off to the right, and a mouse that sets out for the label stops the turn there. The place is narrow: 15 px of the label's way, under a second at Slow at 1280 by 720. How often a visitor's mouse arrives in it was not measured.
- Now the label keeps its place while a mouse lies on it by its own move and nothing is moving the view (`lain`, in the frame of `src/scripts/front.ts`). Wider, it moves over just as far as keeps it whole in the window, which the page already did for a label at the edge: 10 px in the test, and a press opens Seattle. What that costs: while the mouse is on it the label may stand up to 15 px nearer its city (26 px clear becomes 11 at the least) or that much nearer the words.
- Why the test began to fail with this pull request and not before: the tests of a file run two at a time on GitHub, each beside whichever test comes next, and the new test above it changed which test runs beside this one. On a machine busier at that moment the Earth turns further before the test stops it, and the label is nearer the edge. That this is what GitHub's two runs met is not proven: its log shows what this fault gives, and nothing else found here gives it.
- The test (`tests/turn.spec.ts`, "a mouse that comes to a label at the window's edge finds it still there") has the Earth at rest and turns the view, a page load at a time, until Seattle's label has 2 to 8 px left. Then the mouse comes: the label must still be under it, the same city's, whole in the window and no further over than it grew, and a press must open the city. It checks that it has its case.
- Left alone: the label lengthens under the keyboard's focus as well, and there it still goes over to the other side of its city (228 px in the same view). It keeps the focus, it stays whole in the window, and Enter opens the city, so nothing is lost but the label's place. Also the tests that could meet the old fault the same way and never did on GitHub ("with the mouse lying on the city's label the Earth stays put").

### 2026-12-20: Three dial tests no longer fail on GitHub's slowest machines

- GitHub's machines are not one speed. Six runs of the whole suite on 20 December took about 1,630 seconds (two runs), 1,900 (two) and 2,270 to 2,320 (two), the same share slower from the first test to the last. The two slowest both failed the same dial tests in their first two minutes, when two tests at Fast run side by side: "the arrow keys go from step to step" ran out of its half minute; "between Slow and Fast the Earth takes about a second" found 3 draws around the change where it wants more than 3; "at Fast the Earth gives way" measured 5.14 and 5.21 seconds where it wants 5.3. Runs on the faster machines passed them, with this pull request's page change or without it: a run with it and a run without it on machines of the same speed kept within 1% of each other all the way.
- Reproduced here by running the dial file four or five tests at a time on four processors (Chrome 153): `v3`'s own file then fails those three tests with GitHub's messages and no others. Holding the graphics process back, which stands in well for GitHub at Slow, does not at Fast: it gives failures GitHub has not shown.
- The keys test has two minutes. Nothing in it is timed.
- The ease test needs a machine that draws several times in the second a change takes, and Fast is the most this page asks a machine to draw. It now opens a small window for a mouse (880 by 560, half the picture, the same speeds and the same second) and makes the two changes up to four times. Every time, every draw must have moved the Earth on and none may jump; the speeds are read from the first time the machine drew enough. If it never does, the test fails and says so.
- The key test takes the time of the key from the page's own note of it (`ochWatch.key`), where it used to ask the page the time after the key. And it no longer waits 0.3 seconds and then wants no turn at all: the page draws only a change of a thousandth of a degree or more, so the last step before the key can show in the first draw after it, whenever that comes. From the first draw after the key no draw may move the Earth, and that first one by no more than a frame's turn. The old form failed that way only with the graphics process held back, never on GitHub: on 0.0007 degrees most times, and twice on 0.37, which a step too small to draw does not explain and which was not looked into further.
- With the three reworked, the dial file passes four and five at a time (22 of 22 each). Six at a time, another test fails ("it is a group of three steps"). GitHub has since shown that one too: the next entry.
- Left alone: eight tests in `tests/turn.spec.ts` take the time an act ended by asking the page afterwards, as the key test did. They have 0.7 seconds of room for a late answer and have not failed on GitHub. No retries were added to the suite: a retry would have hidden both faults in the page.

### 2026-12-20: Two more tests on GitHub's slowest machines: the dial's first test and the opening's ease

- Seen on pull request 94, which changes nothing in the site. Both runs of the `site` job on its head (c2b43a8) failed at the first try: one on the ease test above alone (33.1 minutes), the other, on a machine of the slowest kind (38.4 minutes), on five tests, the three above and these two. Neither is a fault in the page.
- `tests/dial.spec.ts`, "it is a group of three steps": ran out of its half minute at the second Tab key. Nothing in it is timed. Six tests at a time here it fails with GitHub's message, and given the time it passes in 33 seconds. It has two minutes. (The entry above put it down to a look for the keyboard's focus. It is the test's half minute.)
- `tests/turn.spec.ts`, "it opens on the visitor's part of the world": read 0.462 degrees in the turn's first second where under 0.460 was wanted. The reading was at fault, in two ways. The page counts half a second at the most for one frame and gives each frame the speed the ease has reached by its end. So a machine that draws every half second takes the three seconds of easing in six steps, and the first second after the turn first shows can hold two whole ones: 0.46 degrees measured here, 0.49 at the most by that rule. The limit was four tenths of what a second at speed covers, 0.48, so the page as built could not always keep it. And the speed was read by the clock, which comes out under one turn in five minutes once draws are more than half a second apart (the share kept, further down the same test, allows for that; this line did not). That took the limit to 0.460 that once.
- Reproduced here with a machine that wastes 372 ms on every frame it draws and, from 1.1 seconds after the turn first shows, 45 ms more: 0.456 degrees against a limit of 0.442.
- The test now holds the first second against the ease itself. Each draw in it may cover the time its frame counted, half a second at the most, at the speed a three-second ease has reached by that frame, and the sum has a twentieth to spare. How far into its ease the turn was when it first showed is not in the record, so it is taken at its most, from the ground covered by then (`easedBy` in `tests/earth.ts`). This is the page's own rule, so it holds at any drawing speed: in a model of the rule, 200,000 openings with frames at random gaps of up to 1.4 seconds, steady and uneven, it never failed and the old form failed 2,919.
- What it asks now beside what it asked. Where a machine draws every 0.4 seconds or quicker, more: about 0.22 to 0.32 degrees are allowed where 0.48 was, and 0.21 was measured here. Where draws come about 0.45 to 0.5 seconds apart, less: up to 0.65 where 0.48 was, with the page giving up to 0.49. In the model a turn that eased in two seconds, not three, fails at every drawing speed tried, where the old form passed it at up to 0.375 seconds a draw. One that eased in two and a half fails where draws are an eighth of a second apart or closer, and passed the old form there. And in the browser: the page built with a two-second ease fails the new reading (0.40 degrees where 0.29 is allowed at a draw every 0.12 seconds, 0.40 where 0.35 is at one every 0.37) and passed the old one (0.42 and 0.40 against 0.48).
- Left alone: the page's rule. A frame could be given the ease's mean speed over its time and not the speed at its end, and a slow machine's first second would then cover what a fast one's does. That changes how the Earth moves for a tenth of a degree, and it is not this pull request's to change.

### 2026-12-20: The hold-back is not one speed either: the first two tests on a machine that draws every second and a half

- The thread that did the break pass ran the plan's bar on its own machine (each of the two tests ten times with Chromium's graphics process held back) and did not get this thread's ten of ten: "over a view with no page the instruction names the nearest city" passed 0 of 10 two at a time, and the Fast test on a phone 8 of 10. The recipe was the same (stopped for 0.2 seconds, let go for 0.05). What it gives was not: with two browsers held back, a frame every 0.8 seconds on this thread's machine and every 1.4 on the other. One browser held back draws every 0.3 seconds on both, and GitHub's slowest machines about every half second.
- Neither failure was the page's. The first test wanted two names in forty seconds, and the page, which counts half a second at the most for one frame, turns the Earth at about a third of the test's speed on a machine that slow. The Fast test ran out of its two and a half minutes in its last wait, with the lines already on a city.
- Reproduced here by stopping the graphics process for 0.35 seconds in every 0.4, two tests at a time (a frame every 1.3 to 1.7 seconds): the first test failed 1 of 4 with the same message.
- The first test's wait is now counted in degrees and not in seconds: two different names within one whole turn of the Earth, however long the machine takes over it. A whole turn passes every name there is, and the forty seconds were a turn and a third at the test's speed, so a machine that keeps that speed is now asked for the second name sooner. The Fast test has five minutes. On the stand-in: 6 of 6 and 4 of 4.
- Left alone, reported from that machine and not looked into here: the label test at the window's edge (it loads the page up to seven times and waits each time, 40 seconds at the most, for the page to ask for no more frames), and two older limits in the opening test (the turn begins within 7 seconds of the lights, and keeps nine tenths of its pace at speed). GitHub's machines pass all three.

### 2026-12-30: Two looks that agree are not rest: the test of keyboard focus on the globe

- Seen on `v3` at aaa0c17, the merge of pull request 97, which changes no file of the site and no data file: the `site` job failed one browser test of 1,083 at the first try, on a machine of the fastest kind (26.6 minutes). `tests/turn.spec.ts`, "focus on the globe holds it for as long as the focus stays": the city an arrow key had stepped to was read as moving 5.57 px in seven seconds, where under 0.5 is wanted. The one re-run passed.
- Not a drift, and nothing a keyboard user meets. The Earth holds still under the keyboard's focus: after a step it turned 0 degrees in every run looked at here. The fault was in the test's wait, `settledEnd` in `tests/earth.ts`, which took the lines to have stopped when two looks half a second apart agreed within 0.2 px. Two looks say nothing of the time between them, and they can agree with the lines still moving in two ways.
- The first is GitHub's. Its machines draw the globe a few times a second and leave the page's thread free between two draws. The lines move only in a frame, so with no frame in the test's half second both looks see the same place in the middle of a step. The test then took the rest of the swing for a move.
- The second showed only with the first out of the way. The test's second arrow key goes from Philadelphia to Baltimore, a short step. The Earth turns Baltimore to the middle of the lit picture, where Philadelphia was, so the lines set off within half a pixel of where they will end, swing out 5 to 11 px on the stand-in (20 at this machine's own speed) and are back in three quarters of a second to a second of the page's time. A look as they leave and a look as they return agree, with the last half pixel still to come.
- Why the two stand-ins in use did not show it: a draw made slow (`OCH_SLOW`) and the graphics process held back both keep the page's thread busy while a frame is drawn, so a look always lands after a frame. Held back two at a time, the test as it stood passed 6 of 6. A third stand-in is added, `OCH_GAP`: the frame after one that drew is put off by 0.6 to 1.4 times that many milliseconds, with the thread left free. At 600 the test as it stood failed 6 of 12: two with GitHub's message (0.85 and 5.44 px) and four on the check before it, with the lines 207 to 235 px from the middle of the lit picture. At 300 it passed 12 of 12, so the gap has to reach the half second.
- `settledEnd` now looks at every place the page writes for the lines' end, as it is written, and counts the half second by the page's own time (`clock` in the watch: each frame's gap from the one before, 64 ms at the most, which is how the page counts time for its springs). The end has to keep within 0.2 px of one place all through that half second, or the page has to have gone to rest. A slow machine is given as many frames to show a move as a fast one, and a swing out and back starts the half second again.
- Two forms were tried before that one and are in the pull request's history. Waiting for the whole page to go to rest is right for this test, but with a mouse on the Earth the drop keeps the page drawing for about 29 seconds on the stand-in, and three mouse tests that use the same wait ran out of time. Two looks half a second apart by the page's own time: the test then failed 1 of 12 on the stand-in, on 0.54 px, which is the second way above. Recorded from New York, as the test runs, that form let go before the lines had stopped in 3 runs of 24, 0.45 to 0.63 px short. The form kept did so in 0 of 24, and let go 0.25 to 0.56 seconds after the lines' last move.
- The watch now counts frames as the page asks for them (`asked`) and those still to come (`due`), and `asleep` goes by those: no frame asked for in 0.7 seconds and none to come. It used to count frames as they ran, and a machine can go longer than 0.7 seconds between two frames with the page nowhere near rest.
- The test itself keeps its 0.5 px. In the seven seconds after each step it now also wants the Earth to turn 0 degrees, where it only waited.
- The test's last step is changed too: the time focus leaves the globe is taken in the same call that takes it away, and not asked for afterwards.
- Checked in GitHub's Chrome build (153), desktop profile. The test as it stood on `v3`: 6 of 12 failed on the stand-in at 600, as above. As it is now: 24 of 24 on the stand-in when the wait took its final form and 12 of 12 on the final files; 10 of 10 with the graphics process held back, two at a time, on a machine of four processors. The seven other tests that use the wait passed on the stand-in.
- Two faults planted in the page, each caught and each taken out again. Focus that stops holding the Earth after an arrow step: "degrees turned in 7000 ms", 1.59 where 0 is wanted. Lines whose aim creeps off the city at 0.3 px a second from three seconds after a step, with the Earth still: "pixels the city stepped to moved in seven seconds", 2 where under 0.5 is wanted.
- The whole suite here on the wait's final form (d3406e6): 1,083 passed, 247 skipped, none failed (desktop 619, phone 464). After the two entries below, which change two more tests, the whole turn file was run again on both profiles: desktop 46 passed, phone 19, none failed.
- GitHub ran d3406e6 twice. Both runs passed this test and each failed one other test of 1,083, on machines of its slowest kind (38.9 and 39.1 minutes for the browser tests): the next two entries.
- Left alone, and on Cayden's list: the lines' swing is counted in frames, 64 ms at the most for each (`onFrame` in `src/scripts/core.ts`). That suits a spring, and it makes the swing slow where frames are few. The 220 px step from New York to Philadelphia takes about 1.3 to 1.5 seconds of the page's time. After the key the lines last moved 2.3 to 2.5 seconds later on this machine at its own speed (it draws a frame about every 0.12 seconds), 6.0 to 6.2 with each draw made a quarter second slower, and 9.4 to 10.7 on the stand-in. The Earth's own turn to the city keeps the clock's time, 0.9 seconds on any machine.
- Also left alone: tests that count draws or seconds on a turning Earth fail on the stand-in at 600 as they stood and as they are now. In `tests/dial.spec.ts`: how soon the Earth turns after Fast is chosen, the draws with the mouse lying on the dial, the speed over the second after Slow is chosen, and first light at Fast. In `tests/turn.spec.ts`: one of the tests with the mouse parked before the page loads, and the opening's seven seconds when two files run at four at a time. None uses the wait changed here, and no retry was added.

### 2026-12-30: The drag test timed its six seconds from a late answer

- Seen on GitHub's push run of d3406e6, phone profile: `tests/turn.spec.ts`, "a drag takes the Earth from the turn, and the turn starts again about six seconds after it is let go" failed on "after the drag: milliseconds before it moved again", 5262.4 where 5,300 is the least.
- The page waited its six seconds. The test timed them from a time it asked of the page after the release and after a look at the whole record of draws, and that machine took 0.74 seconds to answer.
- A second weak spot showed here and has not been seen on GitHub. `still` looks from when the test gets round to it until its answer comes back. On a slow machine that reaches past the six seconds, and the first frame of the turn easing in again, 0.0001 of a degree, was read as the Earth moving while held. With every draw made 0.37 seconds slower the test as it stood failed 11 of 12 on the phone profile, and 10 of 10 with the graphics process held back two at a time.
- Now both are read off the page's own record of its draws and timed from the page's own note of the release (`up` in the watch, which another test in the file already uses). The first draw after the release may still show the last of the drag, since a slow machine can draw nothing between the hand's last move and its release. From that draw on, no draw in the 4.5 seconds after the release may move the Earth: every draw is looked at, where it was the first and the last. `strayedAfterRelease` and `movedAfterRelease` in `tests/earth.ts`.
- One limit is tighter and none is looser. `startsAgain` lets 0.7 seconds off the six for an answer that comes late. With the release timed exactly nothing is taken off, and the page counts its six seconds from the first frame after the release, so here the least is the six seconds whole.
- Checked in Chrome 153, both profiles. Normal speed: 8 of 8. Draws 0.37 seconds slower: 24 of 24. The stand-in at 600: 16 of 16. Held back two at a time: 10 of 10 on each profile.
- Two faults planted in the page, each caught on both profiles and taken out again. An Earth put down that glides on (the release no longer stops it): 0.41 and 1.62 degrees strayed where 0 is wanted. A wait of five seconds in place of six: 4 of 4, read as 5.17 to 5.31 seconds, and the 5.31 is one the old least of 5.3 would have let through.
- A form in between, with only the time of the release changed and `still` kept, failed 7 of 12 with slow draws and 1 of 10 held back. It is not in the pull request's history.
- Left alone: the tests of a click or a tap, of focus in the search field and of a name cleared with Escape also time their act by asking the page just afterwards. Each asks once with nothing heavy before it and has the 0.7 seconds of room, and none has been seen to fail.

### 2026-12-30: The pages' keyboard test ran out of its half minute

- Seen on GitHub's pull request run of d3406e6, phone profile: `tests/pages.spec.ts`, "keyboard: the arrow keys step from city to city, the lines never let go, and Enter opens the tied city" ended on "Test timeout of 30000ms exceeded", waiting for the city's page that Enter had opened. The file does not use `tests/earth.ts`.
- Nothing in the test is timed. It makes five arrow steps, waits for the lines after each, and loads a city's page, and on that machine the whole took more than the usual half minute. It has two minutes now, as the slowest of the dial's tests has had since pull request 93.
- With the graphics process held back two at a time on the phone profile: 6 of 6 ran out of time as it stood, 6 of 6 pass now, in about 48 seconds each.

### 2026-12-31: The opening's seven seconds timed the machine as well as the page

- Seen on GitHub's first run of pull request 107 (f9aab24), desktop profile, on a machine of its slowest kind (39.2 minutes for the browser tests): `tests/turn.spec.ts`, "it opens on the visitor's part of the world, holds while the lights come on, then turns east to west and eases up to one turn in five minutes" read 7,458.5 ms from the lights beginning to the first of the turn, where 7,000 was the most. The second run of the same files passed. The monthly refresh runs this test before a month's data merges.
- The fault is in the test. The page's rule has three parts: the lights are all on in the first frame to begin a second and a half after they began, the view is held 1.2 seconds more by the clock, and the turn steps in every frame from then on and eases in over three seconds. The test put one limit by the clock on all three together. At this machine's own speed the turn first shows 2.9 to 3.5 seconds after the lights begin. A machine that draws a few frames a second is seconds longer with the page keeping every part: the frame in which the lights begin is a long one (1.1 to 1.5 seconds here at normal speed, up to five with the graphics process held back), the lights are then all on in the next frame however late that is, and the turn's first step is too small to see, so it shows a frame after it begins.
- Recorded frame by frame with the graphics process held back, two tests at a time: in 32 openings of the page as it is, the lights showed all on 1.6 to 5.9 seconds after they began and the turn first showed 3.8 to 10.2 seconds after, over seven seconds in 14 of them. In all 32 the turn's first step was in the first frame the page was given after the hold. In the 20 where every frame of the lights was recorded too, they were all on in the first frame after a second and a half.
- The limit was also loose where it was meant to bite. With 3.2 seconds used on a quick machine it passed a turn up to 3.8 seconds late.
- The seven seconds are replaced by four counts, each one part of the page's rule read off the frames the page was given, so each holds on a machine of any speed. `opening` in `tests/earth.ts`: no frame began with the lights due all on and not on; no draw within 1.2 seconds of the lights being all on shows the Earth stirred, by 0.00005 of a degree, which is half the turn's first step where frames come 64 ms or more apart; the page is waiting for a frame 0.3 seconds after its hold is over; and no frame began 0.35 seconds or more after the first one with the hold over, before the frame that showed the Earth moved. The ease has turned the Earth 0.005 of a degree by 0.35 seconds in however the frames fall, and the tests see 0.002. The least of 2.6 seconds from the lights beginning stays.
- Why the third count is there. A quick machine's page goes to sleep three quarters of a second after the lights and is woken by a timer when the hold is up. If the hold is too long or the timer late, no frame runs at all in the time lost, so the frames alone show nothing wrong. The watch now keeps a timer of its own going every 50 ms (`pulse`), which notes how many frames the page is waiting for. Each is set as the one before goes off, so one due after the page's timer goes off after it, also on a machine too busy to run either on time.
- For this the watch keeps, when a test asks (`open` with `pulse`), every callback the page was given for a frame with the browser's time for the frame and the page's own time as it began and ended (`ran`). No other test asks, and the watch is as it was for them.
- One detail found on the way: the watch's `lit` is noted when the page's `--lit` reads 1, and the page writes that with three decimals, so it reads 1 from half a millisecond before the lights' time is up. Now and then that is a frame before the page itself counts the lights as on. So the hold is counted from `lit` where it must last, and from the end of the first frame to begin a second and a half after the lights began where it must be over.
- Eight faults planted in copies of the page, each built, run and taken out again; the page in the repository was not changed. At normal speed, two runs on each profile, the test as it is now failed 4 of 4 for each of these: a hold of 2 seconds (the turn 0.8 seconds late), of 3 seconds, of 6 seconds, of 0.6 seconds (the turn early), lights that take 3 seconds, and a turn in six minutes. The test as it stood on `v3` passed 4 of 4 for the holds of 2, 3 and 0.6 seconds and for the slow lights, and failed the hold of 6 seconds and the turn in six minutes.
- The seventh fault is the wake-up timer 2 seconds late. It only delays a page that has gone to sleep. In a window of 640 by 400, where this machine draws sixty frames a second and the page does sleep, the new counts failed 3 of 3 recorded openings and the old limit passed all three. At the tests' own window sizes the page had slept in 4 of 8 openings, and those were the ones that failed.
- The eighth, an ease of six seconds in place of three, passes the test as it stood and as it is now, 4 of 4 each. The test holds the ease from above only (a faster ease fails it). Left alone, and an open item.
- Held back, a fault shows only where a frame falls in the time it adds. Old and new verdicts on the same recorded openings, desktop profile: the turn 0.8 seconds late, new 4 of 6 and old 2 of 6; 1.8 seconds late, new 6 of 6 and old 2 of 6; 4.8 seconds late, both 6 of 6; the hold of 0.6 seconds, new 7 of 8 and old 0 of 8; the lights at 3 seconds, new 3 of 6 and old 0 of 6. The late timer changed nothing there, since the page was awake, and both passed. Where the new counts passed a faulted page, the frames it was given are ones the right page would have used the same way.
- A second weak spot in the same test showed with the first out of the way. Its speed check took the draws of the two seconds from 3.6 seconds after the turn's start, by the clock. Held back, one run in ten drew less than twice in those two seconds and read a speed of nothing, as it stood and after the change above. The page counts half a second at the most for one frame, so a machine that stalls is also longer over its ease than the clock says. The draws are now taken from where the page's own count reaches 3.6 seconds, through two seconds, and on to the third draw where the two seconds held fewer; the test waits for them (`atSpeed` in `tests/earth.ts`). On a machine that keeps up they are the same draws as before. The turn in six minutes still fails it: 4 of 4 at normal speed, and 6 of 6 held back, where it read 0.8333 with a draw every 1.0 to 1.3 seconds.
- The page as it is, in GitHub's Chrome build (153), on a machine of four processors. With the graphics process held back two at a time: as it stood 3 of 10 failed on the desktop profile (7,398.7 and 7,419.6 ms against the seven seconds, and one on the speed check); as it is now 10 of 10 on the desktop profile and 10 of 10 on the phone. Held back harder (stopped 0.35 seconds in every 0.4, a draw about every 1.4 seconds): as it stood 8 of 10 failed, four on the seven seconds (7,067 to 15,469 ms) and four on the speed check; as it is now 10 of 10. With every draw made 0.37 seconds slower, and with draws put 0.6 seconds apart and the thread left free: 12 of 12 each, before and after. In the quick window: 30 of 30. At normal speed: 6 of 6.
- `tests/tools.spec.ts` has three more tests: `opening` on records made by hand of a quick machine and of one like GitHub's slowest, right and with each fault above; `atSpeed` on a machine that keeps up and one that draws every 1.4 seconds; and, in a browser, that one of the watch's timers due after a timer of the page's finds what that timer left when the thread was busy across both.
- The whole suite here on the final files, in Chrome 153: 1,098 passed, 252 skipped, none failed (desktop 629, phone 469). That is three more passed and three more skipped than GitHub's last count on `v3`: the tools' three new tests, which run on the desktop profile only.
- Left alone: the tests with the mouse parked before the page loads allow five seconds from the lights being all on to the first of the turn, by the clock. The lights' long first frame is not inside that limit, and they have not been seen to fail on GitHub. Held back two at a time they passed 6 of 6.
- Not checked: a machine with a real graphics card, where the page sleeps through its hold as it does in the small window. The tools' own tests cover that case from records made by hand, and the small window from the page itself.

## The lone city beside the words: break and security pass (2026-12-20)

A thread that built none of it tried to break the fix for the lone city beside the words (pull request 93: `measure` reads the words' box with the usual instruction up, and the instruction's change only asks `shade` which lamps are out). One fault, with two tests that failed first (`tests/turn.spec.ts`, under "the three lines when the words move with no change of window"). What was tried and found sound, and what was not checked, is in that pull request.

### 2026-12-20: The words are read again when their box changes height

- The three lines start at the ends of the key's samples, and the page reads where those are. It read them on a change of window, when the fonts came, when a letter was typed and, until the fix, each time the instruction changed. But the words can move with no change of window. The dial's line is in the page only for a visitor who has not asked for less motion, so it goes or comes when that is asked for or taken back while the page is open. And the instruction for the arrow keys takes two lines where the usual one takes one, in a window under about 600 px wide and on a phone with a keyboard. The words stand on the bottom of the picture, so either way the key of voices moves by a line.
- Measured: the lines went on starting 19.5 px above or below the samples (at 1280 by 720 and on a phone for less motion; at 480 and 560 px wide and on a 390 px phone for the arrow keys). That is older than the fix. As `v3` stood, the next change of instruction put it right, because it read the words again. With the fix nothing put it right until the window changed.
- Now the words are read again whenever their box changes height, and only then. A change of width alone is the instruction changing its wording, and the fix's rule stands for it: the box is not read again because the instruction changed. What is read does not depend on which instruction is up, so the reading cannot set the instruction changing again. A city that has the lines keeps them through the move: the room it is given before it is let go (24 px) is more than the line's height.
- The other way to do it, reading the words in every frame, costs a layout in every frame for something that changes a few times in a visit.

### 2026-12-20: What the pass left alone

- A view with no page says "No city with a page in this view yet. The nearest is" and a name, while that city, or several ringed cities, may stand in plain view: beside the words, between where the two instructions end, and near the window's edges. Before the fix the first of these was where the instruction and the label changed places on every frame. Between 848 and about 860 px wide that stretch is 343 px, at 1024 it is 267, at 1280 it is 215, at 1440 it is 77, and from about 1,850 it is nothing. The wording is Cayden's to change.
- Older, the same on `v3`: on a small phone a city seen edge on along the limb can take the three lines and the label for a single frame as the turn carries it across the top of the lines' reach (measured at 360 by 740 over the far south: Jakarta, for 0.16 seconds at the page's own speed, twice in a pass). A city seen edge on has no room given before it is let go.
- Older, the same on `v3`: a change of window made while the keyboard's focus is on the globe reads the words with the arrow keys' instruction up, which is shorter than the usual one on a wide window. When the focus leaves, the usual instruction is longer than the box read, until the window next changes. A label could then stand over the end of the instruction. Not seen to happen; it follows from the code.
- Not checked: a real phone, Safari, Firefox, a real graphics card, a screen reader, a browser's own zoom other than by window size.

### 2026-12-20: The label that keeps its place under a mouse: tried, and left as built

- The build's second change to the page (`lain`, in the frame of `src/scripts/front.ts`: the label is not seated again while a mouse lies on it by its own move and nothing is moving the view) was tried by the same thread. Nothing in it broke, so the page is not changed here. What was tried is in the pull request.
- What the change does was shown both ways. With the Earth turning at the page's own speed and Seattle's label carried to within 3 to 12 px of the last place it fits, a mouse that came to the label found it 222 px away on the other side of its city, and its press opened nothing, on the build without the change (6 of 6, Chrome 158). With the change the label was under the mouse and the press opened Seattle (6 of 6 in Chrome 158 and 6 of 6 in Chrome 153).
- Left alone: the label still changes sides once for each visit of a mouse to it. It did so as the mouse came. It now does so as the mouse goes: the mark takes 0.55 seconds to shorten, and for that time the label is too wide for its place and nothing holds it there. Nothing a visitor can press is lost by that. Holding the place until the mark has shortened would end it, and so would seating every label with room for its longer mark; either changes how labels are seated everywhere, and that is the build's or Cayden's to choose.
- Left alone, older, and the same without the change: when a mouse moves again more than two seconds after its last move, the drop comes from where the mouse last lay. For a moment the lines' city is the page nearest that old place, and the label is then seated afresh, on its usual side. In six runs the label read "Portland" for one frame where Seattle's stood and the lines' end swung 4 px and back. In two runs of an earlier probe, which did not record the name, the swing was 13 px and took a third of a second.
- Under the keyboard's focus the label still goes over to the other side of its city, as the build's entry says: 240 px at 1280 by 720 here, the focus kept and Enter opening the city.
- Not changed here: the tests' time limits. On this thread's machine (4 processors, Chrome 153, the graphics process held back) "over a view with no page the instruction names the nearest city" passed 10 of 10 alone and none of 10 two at a time, and "at Fast every light is drawn out" on the phone profile passed 8 of 10 two at a time, where the build thread's machine passed 10 of 10 of each. Two at a time this machine draws a frame every 1.4 seconds. The page never turns the Earth more than half a second's worth in one frame, so at the first test's twelve degrees a second the Earth goes about four, and the second city's name comes later than the 40 seconds the test gives it. The second test's two failures ran out of its 150 seconds in its last wait, with the lines on Tokyo when it gave up. In every run the page named the nearest city whenever the view had no page. A wait counted in degrees turned and not in seconds would not lean on the machine; that is the build's test to change.
- Checked: the two reworked dial tests that time things still fail against a page at fault. With a key on the dial made to hold the Earth, the ease test failed (0.59 degrees a second over the change where more than 1.92 is wanted). With the turn made to come back after 4.5 seconds, the key test failed (4,773 ms where 5,300 at least is wanted). With a key heard 0.4 seconds late, it failed (2.67 degrees turned after the first draw that followed the key, where none is allowed).
- Not checked: a real phone, Safari, Firefox, a real graphics card, the label under a mouse on a screen with 2 or 3 device pixels to the pixel (the probe did not finish in the time given it), a label seated to the left of its city with less than 15 px between it and the room kept round the words (not tried: at 1280 by 720 it needs a city about 1,050 px across with lights to its right; from the code the label then stands up to 15 px nearer the words, and 8 px clear of them at the least).

## The wait for rest by the page's own account: break and security pass (2026-12-30)

A thread that built none of it tried to break the reworked front door tests of pull request 103: the wait for the lines to come to rest, the drag test's reading of the release, and the time given to the pages' keyboard test. The fault looked for was a test that passes with the page wrong, so faults were planted in a copy of the page and each reworked test was run against them. Two weak spots were found in the tests' own tools and mended, each with a test that failed first (`tests/tools.spec.ts`). No page code is changed. What was tried and found sound, and what was not checked, is in the pull request.

### 2026-12-30: A page that sleeps is not lines at rest

- `settledEnd` gives the lines as at rest on either of two grounds: their end has kept within 0.2 px of one place through half a second of the page's own time, or the page has asked for no frame for 0.7 seconds. The second ground went by the page's sleep alone and did not look at the lines.
- Shown on the page as built, with the Earth at rest and the page asleep: the official line's end was moved a pixel to and fro every 30 ms by a timer, and the wait gave the lines as at rest in 0.7 seconds. It did the same with the path shifted by a style and nothing written, which the look at each writing cannot see.
- No test in the suite was passing wrongly by it. The page moves its lines in its frames and nowhere else (`drawTies` in `src/scripts/front.ts`), and the seven faults planted in the page for the focus test were caught before the mend and after it. It was a way for the wait to give up quietly on a page at fault, which the wait is there to rule out.
- Now the end is also looked at twenty times a second, written or not, and the page's sleep counts only if the end has kept its place through those 0.7 seconds as well. Lines that never stop end the wait in its own error at its time limit.
- The new test failed against the wait as it stood, both ways of moving the lines ("Received promise resolved instead of rejected"), and passes now: 6 of 6 on each of the three stand-ins for a slow machine.

### 2026-12-30: Where a hand left the Earth is the last draw before it let go

- The drag test wants the Earth to stay where it was put for the 4.5 seconds after the release. It took the first draw after the release for the last of the drag, because a slow machine can draw nothing between the hand's last move and its release. It took it so on a machine of any speed.
- A fault planted in a copy of the page, an Earth that jumps half a degree as the hand lets go, passed the test 3 of 3 on both profiles. The test as it stood on `v3` before pull request 103 passed it too, 6 of 6 on both, so the weak spot is older than the pull request.
- The page moves the Earth as each move of the hand is heard, so a draw made after the hand's last move has the whole of the drag in it. The test's hand now holds the Earth until the page has heard its last move, 0.3 seconds have gone by since, and the Earth has been drawn since (`drawnSinceMove`). The last draw before the release is where the hand left the Earth, and a draw after it that differs is the Earth's own doing (`leftAt`, with the hand's last move noted at the release as `held` in the watch). The old rule is kept for a record with no draw between the two.
- The hold is counted by the page's own account. A first form counted the 0.3 seconds from the last move the page had heard when the test looked. Once in 54 runs, on the phone profile with four browsers at work on four processors, the page was handed the hand's last move after that look, and the Earth was let go 0.23 seconds after it. The page takes a release under 0.12 seconds after the last move for a throw, and the test as it stood counted its 0.3 seconds from the sending of the move, with the same weak spot. The watch now notes where the last move was made (`mx`), and the hold waits for the move to the place where the hand ended.
- The planted jump now fails the test with "degrees it strayed in the 4500 ms after it was let go", 0.5 where 0 is wanted: 12 of 12 on each profile at this machine's own speed, and 6 of 6 on each profile on each of the three stand-ins. The page as built passes the same runs: 12 of 12 on each profile, and 36 of 36 on the stand-ins.
- The second new test holds `leftAt` to made-up records of draws: a jump after a draw that held the whole drag, the same with no jump, a machine that drew nothing between the last move and the release, and a record with no draw after the release. It failed against the rule as it stood (9.5 degrees where 9 is wanted).
- The whole suite on the mended files with `v3` merged in (3dd2ab5), in GitHub's Chrome build: 1,085 passed, 249 skipped, none failed (desktop 621, phone 464). Before the mend, on the same merge: 1,083 passed, 247 skipped. The two new tests run on the desktop profile only.

### 2026-12-30: What the pass left alone

- The six seconds after a drag are read to about a quarter of a second. A wait of 5.5 seconds planted in the page fails the test (read as 5.79 to 5.83 seconds), and one of 5.8 seconds passes it, 3 of 3 on both profiles. The turn eases in from nothing, and the first 0.002 of a degree, which is what the test takes for a move, comes about 0.3 seconds after the turn sets off. The least could be raised by that much only by holding the test to the ease's own curve, as the opening test is, and that is Cayden's to ask for.
- `asleep` can now say a page is at rest up to 0.7 seconds sooner than it did in one case: a frame asked for before the 0.7 seconds that runs within them and asks for nothing more. The page is at rest when it says so. A page planted never to rest failed all seven tests run against it that want it to ask for no frames.
- Older than the pull request, and not from it: `npm audit` flags five packages the build uses (three moderate, two high): `css-what` and `domutils`, and `css-select`, `svgo` and `astro` for depending on them. They read the site's own files at build time and nothing a visitor sends. The fix it offers is an older `astro`. The lock file is not changed here.
- GitHub ran the mended tests once on this pass's own branch (da9702c, without `v3` merged in) and drew a machine of its slowest kind, 39.2 minutes for the browser tests: all passed.
- Not checked: a real phone, Safari, Firefox, a real graphics card.

## The opening by the page's own frames: break and security pass (2026-12-31)

A thread that built none of it tried to break the opening test of pull request 134: the four counts read off the frames the page was given (`opening`), the speed check by the page's own count (`atSpeed`) and the watch's own timer (`pulse`). The fault looked for was a test that passes a page that is wrong, or fails one that is right, on a quick machine and on a slow one. Thirty-five faults were planted in copies of the page and the test was run against each, and the page as it is was opened every way this machine can be slowed or crowded. The four counts did not fail the right page once and caught every late start they were built for. Four things were found and mended, each with a test that failed first (`tests/tools.spec.ts`). Three are kinds of fault that passed the whole test, and passed the test as it stood on `v3` too, so they are older than the pull request: lights that come on too soon, a jump as the turn sets off, and an ease that is too slow. The fourth came with the pull request: its wait fetched the whole record while the draws it was to judge were being made, and on a quick machine with too much to do that failed the page as it is. No page code is changed. What was tried and found sound, and what was not checked, is in the pull request.

### 2026-12-31: The lights are held from both sides

- `dark` counts the frames that began with the lights due all on and not on. Nothing counted lights that were all on before they were due. The only thing on that side was the least of 2.6 seconds from the lights beginning to the first of the turn, by the clock. At the tests' window sizes this machine's first frame of the lights is a long one, so lights that take a fifth of their time still show all on a second or more after they began, and the turn first shows 2.6 seconds after.
- Planted in a copy of the page, at normal speed, two runs on each profile: lights that take 1.2 seconds in place of 1.5 passed the test as built 4 of 4; 1.0 seconds, 2 of 4; 0.75 seconds, 1 of 4; 0.3 seconds, 3 of 4. The test as it stood on `v3` passed them 4, 2, 2 and 3 of 4.
- Now `soon` counts the frames that began 50 ms or more before the lights were due all on, from the frame that showed them so, and the test wants none. The 50 ms are for the watch, which notes the lights' beginning a moment after the page takes its own time for them, in the same task. In 192 recorded openings of the page as it is, the frame that showed the lights all on began 0.6 ms or later after they were due.
- With `soon` the three shortest fail 4 of 4. Lights that take 1.2 seconds failed 4 of 4 in one set of runs and 3 of 4 in a later one.
- What it cannot see: a machine that gives the page no frame between the lights coming on too soon and their time being up. At the tests' window sizes this machine's first frame of the lights takes 0.8 to 1.5 seconds, so now and then no frame begins between lights of 1.2 seconds coming on and the count's edge a quarter second later: that is the one run in eight that passed. In twelve more openings of that fault, recorded frame by frame, one to nine frames began there and `soon` counted them every time. With the graphics process held back the page gets two frames of its lights, one as they begin and one a second and a half or more later, and lights that take 0.3, 0.75 and 1.2 seconds each passed 6 of 6. The frames such a page was given are ones the right page would have used the same way, and nothing different was drawn.

### 2026-12-31: The ease is held from its first step, and from both sides

- The test held the ease from above only, and from where the turn first shows (0.002 of a degree, about a quarter of a second in): the first second after that may cover no more than the ease gives, with a twentieth to spare. Then the speed is read over two seconds from 3.6 seconds on, and must be 0.9 to 1.08 of one turn in five minutes.
- Two kinds of fault passed, 4 of 4 each as built and 4 of 4 as the test stood on `v3`. An Earth that jumps a hundredth of a degree in the frame the turn sets off: the turn is taken to show first there, on time, and everything after is measured from it. An ease of six seconds, and one of four and a half, in place of three: nothing held the ease from below, and over those two seconds an ease of six seconds is at about nine tenths of its speed, which is the least allowed. The six seconds were the build's own open item.
- Now `opening` runs the page's ease as the page runs it, over the frames the page was given: each frame counts its time since the one before, half a second at the most, at the speed the ease has reached by the frame's end, and the turn's first frame counts 64 ms at the most. Which frame was the first is known to within one where a frame fell as the hold ended, so the ease is run twice. The most the Earth can have turned: from the first frame that can have had the hold over, with 64 ms counted for it. The least: from the first frame that must have, with 64 ms taken off, because a page woken by its timer counts its first frame from when it woke and the browser's time for that frame can be earlier (2 to 16 ms were seen). Every draw must lie between the two, with a twentieth and 0.00005 of a degree to spare either way: `ahead` and `behind` count the draws that do not, and the test wants none of either.
- With them the jump fails 4 of 4 (`ahead`), and the eases of six and of four and a half seconds fail 4 of 4 (`behind`). Held back two at a time, where a draw comes about every half second, each of the three failed 6 of 6. An ease of a second and a half, a turn in four minutes and a turn in six, which other parts of the test caught already, now fail here first.
- The page as it is has room on both sides. Over the 192 recorded openings no draw was over the most the ease allows (1.000 of it at the nearest, where 1.05 is allowed), and the nearest to the least was 1.044 of it (0.95 is allowed).
- The build's check of the first second and its speed check are left as they were. They say more plainly what went wrong when they fail.

### 2026-12-31: The wait fetched the whole record while the draws were being made

- The test lets the turn run for six seconds from its start, and until it has been two seconds at speed, before it reads the record. As it stood on `v3` that wait asked the page its time and nothing more. As built, the wait read the whole record at every look, the rotation of every draw with it, to see whether the draws at speed were there yet: nine times in one opening at normal speed. The page's thread is held while a record is put together, and some of those looks fell in the two seconds whose draws the test then judges.
- At the tests' own window sizes this did no harm here: with the same wait and the first three mends, the test passed the page as it is 80 of 80 at normal speed, six at a time, held back, with slow draws and in the quick window two at a time. In the quick window of 640 by 400 with six browsers at work on four processors, where the page draws sixty frames a second and has too little processor, the test as built failed the page as it is 8 runs of 48, and with the first three mends in it 18 of 60. Every failure was the smoothness check (`smooth`): a draw made late in its frame and the next on time, so that the two stood 19 to 118 ms apart with 67 to 167 ms of turning between them. The test as it stood on `v3` passed 60 of 60 in the same window.
- Now the wait (`ranAtSpeed` in `tests/earth.ts`) asks the page its time until the six seconds are up, as it did on `v3`, and then only when each draw was made (`drawTimes`), which is all `atSpeed` needs. The whole record is read once, afterwards.
- The new test counts fetches of the whole record made while the wait runs, and wants none. Against the wait as built it failed with 9. With the mend the opening test passed 72 of 72 in the crowded quick window.
- `smooth` is left as it was. It reads the time between two draws by the clock, with 30 ms and a tenth to spare, so a page whose thread is held by something else for longer than that can still fail it. Nothing in the suite does that now.

### 2026-12-31: What ran

- All in GitHub's Chrome build (153) on a machine of four processors. The page as it is, recorded frame by frame and read with the test's own tools: at normal speed, six tests at a time, with the graphics process held back two at a time (stopped 0.2 seconds in every 0.25, and 0.35 in every 0.4), with every draw 0.37 seconds slower, with draws 0.6 seconds apart and the thread free, and in the quick window alone and six at a time. As built: 94 openings, none failed by the four counts. The seven seconds by the clock would have failed 2 of the 12 held back hardest (7,948 and 7,985 ms). With the seven counts: 98 openings, none failed.
- The test itself on the page as it is, on the final files: 94 of 94. That is 8 at normal speed, 20 six at a time, 16 and 12 held back the two ways, 8 with slow draws, 8 with draws 0.6 seconds apart, 10 in the quick window and 12 there six at a time. And 72 of 72 more in the quick window six at a time, in three sets of 24.
- The 35 faults, each built into a copy of the page, served laid over the real build and taken out again; the page in the repository was not changed. At normal speed, two runs on each profile, with the seven counts: 33 fail 4 of 4. They are a hold of 0, 0.6, 0.8, 0.9, 1.0, 1.6, 1.7, 2, 3 and 6 seconds in place of 1.2; lights that take 0.3, 0.75, 1.0, 1.2, 1.8, 2 and 3 seconds in place of 1.5; the wake-up timer 0.3, 0.5, 1 and 2 seconds late, and no timer at all; an ease of 1.5, 4.5 and 6 seconds; a turn in four minutes and in six; the jump; a turn that stands still for two seconds on its way up; one whose first second is lost; an Earth that stirs as the lights come on and goes back; a hold counted from when the lights began; and a hold of the six seconds kept for a visitor's act. The other two are a hold of 1.5 seconds, which failed 1 of 4 (3 of 4 as built), and a hold of 1.4 seconds, which passed 4 of 4 before and after. Twelve of the faults were run again on the final files (the jump, the eases of 4.5 and 6 seconds, lights of 0.3, 1.2 and 3 seconds, holds of 0.6, 1.0 and 2 seconds, the turn in six minutes, the timer half a second late and the turn that stands still): each failed 4 of 4, but for the lights of 1.2 seconds at 3 of 4.
- Against the test as it stood on `v3`, twenty of the same faults: it passed 4 of 4 a hold of 1.0, 1.4, 1.5, 2 and 3 seconds, lights that take 1.2 and 3 seconds, the timer 2 seconds late, the jump and both slow eases. Nothing tried passes the test now that failed it on `v3`.
- `tests/tools.spec.ts` has two more tests, seven in all. One holds `opening` to records made by hand of a quick machine and of one like GitHub's slowest: right all through the ease, and with lights too soon, the jump, an ease too slow, an ease too quick and a turn that stands still. Run against `opening` as built it failed, and the build's own test of `opening` failed with it for want of the new counts. The other is the count of fetches above.
- The whole suite here on the final files, in Chrome 153: 1,100 passed, 254 skipped, none failed (desktop 631, phone 469). That is two more passed and two more skipped than the build's count: the tools' two new tests, which run on the desktop profile only. `npm run check`: 0 errors. The build: 1,756 pages, the page as on `v3`.

### 2026-12-31: What the pass left alone

- The hold is read to about three tenths of a second on the late side. A hold of 1.4 seconds passes, one of 1.5 seconds fails one run in four to three in four, and 1.6 seconds and over fail every run. A quick machine's page sleeps through the end of its hold, so only the watch's own timer shows a late start, and that timer looks 0.3 seconds after the hold should be over. The room is there for a machine too busy to run timers on time. On the early side a hold of 1.0 seconds fails every run.
- The build reported that the test as it stood on `v3` passed a hold of 0.6 seconds 4 of 4. Here it failed it 4 of 4, on the least of 2.6 seconds. That limit is by the clock, so what it catches depends on how long the machine's first frame of the lights is.
- Seen in the page and left alone: the first frame after the page is woken by its timer can count a few milliseconds less than nothing (the loop takes its time from when it woke, and the browser's time for the frame can be earlier). The turn's ease is clamped at nothing, so the Earth does not move by it.
- Older than the pull request and not changed by it: the monthly refresh runs these tests in a job that holds a token able to write to the repository. The tests added here read nothing from their environment and load only the built site from the machine itself.
- `npm audit` is as it was on 30 December: five packages the build uses (three moderate, two high), older than this pull request. The lock file is not changed.
- Not checked: a real phone, Safari, Firefox, a real graphics card, and a machine of GitHub's slowest kind, which cannot be asked for.
