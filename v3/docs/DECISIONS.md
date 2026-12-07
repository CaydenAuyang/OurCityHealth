# Decisions

Decisions made by the build threads under Cayden's standing rule (2026-12-07): decide, write the
decision and its reason here, and keep going. Newest first within each section. Each thread
keeps its own section, so merges don't collide.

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
