#!/usr/bin/env python3
"""Cut the few extended Latin letters the data uses out of the full Latin Extended font files.

City names such as İstanbul and Łódź need a handful of letters from the Latin Extended files,
and the city index is on every page, so every page fetched the whole 318 KB serif file for
them. This writes a small file per family holding only the letters found in v3/data, and a
stylesheet that declares them after the full files, so the small file is chosen first and
the full one stays as a net for a letter that is not in the cut.

Run it again when the data gains a city or a source with a new letter (a page test fails
when a page fetches a full Latin Extended file):

    pip install fonttools brotli
    python tools/subset_fonts.py        # from v3/site, after npm ci

The fonts are Noto Serif Display and Archivo, both under the SIL Open Font License.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

SITE = Path(__file__).resolve().parent.parent
DATA = SITE.parent / "data"
OUT = SITE / "src" / "fonts"
CSS = SITE / "src" / "styles" / "fonts-names.css"

# The unicode-range of fontsource's Latin Extended files, less the marks its Latin files also hold.
EXT = [(0x0100, 0x02BA), (0x02BD, 0x02C5), (0x02C7, 0x02CC), (0x02CE, 0x02D7), (0x02DD, 0x02FF),
       (0x1D00, 0x1DBF), (0x1E00, 0x1E9F), (0x1EF2, 0x1EFF), (0x2020, 0x2020), (0x20A0, 0x20AB),
       (0x20AD, 0x20C0), (0x2113, 0x2113), (0x2C60, 0x2C7F), (0xA720, 0xA7FF)]
# Fontsource's Latin files already hold these two.
LATIN = {0x0131, 0x0152, 0x0153}

FAMILIES = [
    ("Noto Serif Display Variable", "62.5% 100%", "@fontsource-variable/noto-serif-display/files/noto-serif-display-latin-ext-wdth-normal.woff2", "noto-serif-display-names.woff2"),
    ("Archivo Variable", "62% 125%", "@fontsource-variable/archivo/files/archivo-latin-ext-wdth-normal.woff2", "archivo-names.woff2"),
]


def letters() -> list[int]:
    found: set[int] = set()
    for path in sorted(DATA.rglob("*.json")):
        if "schemas" in path.parts:
            continue
        text = json.dumps(json.loads(path.read_text(encoding="utf-8")), ensure_ascii=False)
        found.update(ord(c) for c in set(text))
    return sorted(c for c in found if c not in LATIN and any(a <= c <= b for a, b in EXT))


def main() -> int:
    codes = letters()
    if not codes:
        print("no extended Latin letters in the data; nothing to cut")
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    rules = []
    for family, stretch, source, name in FAMILIES:
        src = SITE / "node_modules" / source
        font = TTFont(src)
        have = set(font.getBestCmap())
        missing = [c for c in codes if c not in have]
        keep = [c for c in codes if c in have]
        options = subset.Options()
        options.flavor = "woff2"
        options.layout_features = ["*"]
        options.notdef_outline = True
        options.name_IDs = ["*"]
        sub = subset.Subsetter(options)
        sub.populate(unicodes=keep)
        sub.subset(font)
        subset.save_font(font, str(OUT / name), options)
        size = (OUT / name).stat().st_size
        print(f"{name}: {len(keep)} letters, {size} bytes" + (f", not in the font: {''.join(map(chr, missing))}" if missing else ""))
        rng = ", ".join(f"U+{c:04X}" for c in keep)
        rules.append(
            "@font-face {\n"
            f"  font-family: '{family}';\n"
            "  font-style: normal;\n"
            "  font-display: swap;\n"
            "  font-weight: 100 900;\n"
            f"  font-stretch: {stretch};\n"
            f"  src: url('../fonts/{name}') format('woff2-variations');\n"
            f"  unicode-range: {rng};\n"
            "}\n"
        )
    CSS.write_text(
        "/* Written by tools/subset_fonts.py. Do not edit by hand.\n"
        "   The extended Latin letters the data uses (" + "".join(map(chr, codes)) + "), cut from the full\n"
        "   Latin Extended files. Declared after them, so these are chosen first. */\n" + "".join(rules),
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
