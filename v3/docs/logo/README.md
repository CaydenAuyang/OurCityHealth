# Logo directions (not in the site yet)

Cayden asked on 10 December 2026 for a new mark: the masthead's three stacked lines read as a menu icon, and on a phone they sit across from "Menu". Three directions are drawn here. **None is in the site.** He picks from the comparison sheet first; then the chosen mark replaces `src/components/Mark.astro`, `public/favicon.svg`, `public/favicon-32.png` and `public/apple-touch-icon.png`, and the wordmark replaces the masthead's name in `src/layouts/Base.astro`.

| | Direction | The idea |
| :-- | :-- | :-- |
| A | The ring | Three arcs round one light, the way the globe rings every city that has a page. |
| B | Three threads | The three voices run in from different places and meet at one point of light, as the lines on the front door run from the key to a city. |
| C | Where they meet | The three voices cross at one city's light and part again on either side, as the lines of a city's score come together and leave a gap. |

Each is paired with a wordmark: the headline serif (Noto Serif Display) or the site's sans (Archivo, wide and spaced), as "OurCityHealth" or "Our City Health". The sheet shows every pairing.

## Files

- `marks.mjs`: the three marks, drawn on a 48 unit square in three optical sizes (favicon tile, masthead, large), in the night and day colours of the site's voices.
- `build-sheet.mjs`: writes the comparison sheet (one HTML file with the site's fonts inlined) and the SVG files in `svg/`. It needs three screenshots of the built site with the masthead hidden; see the comment at its top.
- `svg/`: each mark for night and day, and its favicon tile.

```sh
node v3/docs/logo/build-sheet.mjs <screenshots folder> sheet.html
```
