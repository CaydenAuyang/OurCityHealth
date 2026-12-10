# The mark: the ring, with the wordmark "OurCityHealth"

Cayden asked on 10 December 2026 for a new mark: the masthead's three stacked lines read as a menu icon, and on a phone they sit across from "Menu". Three directions were drawn; the same day he picked **A, the ring**, and B and C were dropped. The ring is three arcs round one light, the way the globe rings every city that has a page: solid for the official figures, dashed for the news, dotted for search.

**In the site since 10 December 2026,** with wordmark 1: "OurCityHealth" as one word in the headline serif (72% width, weight 430), from its own font cut (`OCH Wordmark`, written by `tools/subset_fonts.py --wordmark`). The geometry lives in the site, `v3/site/src/lib/ring.mjs`; `src/components/Mark.astro` draws it in the masthead, the footer and the share pictures. The sheet below is kept as the record of the choice.

## How the ring is built

`src/lib/ring.mjs` in the site builds it from numbers, so the three arcs are the same length and the three gaps the same width: each arc covers the same angle from its first ink to its last, round ends included, and the dashes and dots are separate shapes. There are three optical cuts on a 48 unit square:

| Cut | Used for | Pieces |
| :-- | :-- | :-- |
| `tile` | the favicon, drawn for 16 px on a night tile | solid, 2 dashes, 3 dots; 2 px stroke |
| `mark` | the masthead, 32 to 40 px | solid, 3 dashes, 5 dots |
| `big` | 64 px and more | the same, lighter strokes |

## Files

- `marks.mjs`: the ring as SVG strings, in the night and day colours of the voices, from the site's geometry.
- `build-icons.mjs`: writes `favicon.svg`, `favicon-32.png` and `apple-touch-icon.png` into `v3/site/public/`. Run it after any change to the ring.
- `build-sheet.mjs`: writes the wordmark sheet (one HTML file with the site's fonts inlined) and the SVG files in `svg/`. It needs three screenshots of the built site with the masthead hidden; see the comment at its top. It fails if the three arcs ever differ in length. It still shows all four wordmarks, as the record of the choice.
- `svg/`: the mark for night and day, large, and the favicon tile.

```sh
node v3/docs/logo/build-sheet.mjs <screenshots folder> sheet.html
node v3/docs/logo/build-icons.mjs
```
