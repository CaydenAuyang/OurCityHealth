# Search term packs

One file per language or local variant. Each holds, for every issue, the search terms people in
that language type when the issue is on their mind, most searched first. A city's term set for
an issue is built by `och_pipeline.search.terms`: the city's own `sets` override if it has one,
otherwise the terms of its languages taken in turn (first of each language, then second of
each) up to the cap in `config/search/pulls.yml`, without repeats.

`extends` names a pack whose issues this one inherits; the issues listed here replace them.

Rules for terms:

- No `+` and no `,` (Google Trends uses them to combine and to separate comparisons).
- Words, not topics: Trends matches the text. A space inside a term means all the words.
- Concepts follow the fall study's sets (Appendix B): for each issue, the everyday problems a
  resident would search, not the name of a ministry or a party.

`review` says who has checked a pack. Every pack here was drafted with a language model on
2026-12-07 and has not been checked by a speaker. The sparseness gate catches a set that
residents do not search, but not a set that measures the wrong thing, so a speaker's check is
still owed before launch. It is on the independent audit's list (Thread 10). The term sets are words, not numbers; no figure on the site comes from
them except through Trends data pulled with them.
