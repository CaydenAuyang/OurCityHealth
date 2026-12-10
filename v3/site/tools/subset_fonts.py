#!/usr/bin/env python3
"""Cut the site's font files down to what it uses.

Three cuts, written to src/fonts with a stylesheet each:

- fonts-latin.css: the Latin files of both families, cut to the characters the site and its data
  use plus every Latin-1 letter. These and the display cut below are fetched before the first
  paint, and Lighthouse's estimate of the largest paint counts their weight (DECISIONS, Thread 8
  part 9).
- fonts-display.css: OCH Display, the display voice's serif pinned to the one width and weight
  it is set at (62.5%, 340), a static file a sixth the size of the variable one.
- fonts-names.css: the few extended Latin letters the city names use (below).

The extended letters: cut out of the full Latin Extended font files.

City names such as İstanbul and Łódź need a handful of letters from the Latin Extended files,
and the city index is on every page, so every page fetched the whole 318 KB serif file for
them. This writes a small file per family holding only the letters found in v3/data, and a
stylesheet that declares it beside the full file, which stays as a net for a letter that is not
in the cut. The net's unicode-range leaves out every letter the data uses, so exactly one file
answers for each letter (see net_range below for why).

Run it again when the data gains a city or a source with a new letter (a page test fails
when a page fetches a full Latin Extended file):

    pip install fonttools brotli
    python tools/subset_fonts.py        # from v3/site, after npm ci
    python tools/subset_fonts.py --wordmark   # only the masthead's wordmark cut

The fonts are Noto Serif Display and Archivo, both under the SIL Open Font License.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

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


def net_range(taken: list[int]) -> str:
    """The Latin Extended range less the letters the data uses, as a unicode-range.

    The full file and the cut used to claim the same letters, with the cut declared last so it was
    chosen first. Firefox still fetched the full Archivo file (86 KB) on the Find page and on the
    page of any city whose name has such a letter (\u0141\u00f3d\u017a, \u0130zmir): when text in one weight
    starts the cut loading and text in another weight asks for the same letter while it is on its
    way, Firefox goes on to the next file that claims the letter. With the letter out of the net's
    range there is no next file. A letter the fonts do not hold at all (\u1e28 in Archivo) is left out
    too, so no browser fetches the net to look for it."""
    out = []
    # The Latin files hold three letters of this range, and the Latin cut answers for those.
    gone = set(taken) | LATIN
    for a, b in EXT:
        start = None
        for c in range(a, b + 2):
            if c <= b and c not in gone:
                start = c if start is None else start
            elif start is not None:
                out.append(f"U+{start:04X}" if start == c - 1 else f"U+{start:04X}-{c - 1:04X}")
                start = None
    return ", ".join(out)


def letters() -> list[int]:
    found: set[int] = set()
    for path in sorted(DATA.rglob("*.json")):
        if "schemas" in path.parts:
            continue
        text = json.dumps(json.loads(path.read_text(encoding="utf-8")), ensure_ascii=False)
        found.update(ord(c) for c in set(text))
    return sorted(c for c in found if c not in LATIN and any(a <= c <= b for a, b in EXT))


# The unicode-range of fontsource's Latin files.
LATIN_RANGE = [(0x0000, 0x00FF), (0x0131, 0x0131), (0x0152, 0x0153), (0x02BB, 0x02BC), (0x02C6, 0x02C6), (0x02DA, 0x02DA),
               (0x02DC, 0x02DC), (0x0304, 0x0304), (0x0308, 0x0308), (0x0329, 0x0329), (0x2000, 0x206F), (0x20AC, 0x20AC),
               (0x2122, 0x2122), (0x2191, 0x2191), (0x2193, 0x2193), (0x2212, 0x2212), (0x2215, 0x2215), (0xFEFF, 0xFEFF),
               (0xFFFD, 0xFFFD)]
# Always kept in the Latin cut, used or not: printable ASCII, the no-break space, every Latin-1
# letter (the next city may be São Tomé), and the punctuation and signs a figure or sentence uses.
LATIN_BASE = (set(range(0x20, 0x7F)) | {0xA0} | set(range(0xC0, 0x100))
              | {0xA3, 0xA9, 0xAB, 0xB0, 0xB1, 0xB2, 0xB3, 0xB5, 0xB7, 0xBB, 0x131, 0x152, 0x153,
                 0x2009, 0x200A, 0x2010, 0x2011, 0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D,
                 0x2022, 0x2026, 0x2032, 0x2033, 0x20AC, 0x2212})
# Tab, line feed and carriage return. Safari's engine looks up a font for the line break that
# opens a paragraph in the page's source, and no cut claimed it, so it fetched the full Latin file
# for it (90 KB of Archivo on eleven page types). The cuts claim all three in their unicode-range;
# only the carriage return has a glyph in the fonts, and that one is kept.
CONTROL = {0x09, 0x0A, 0x0D}
# Features the site never asks for, whose extra glyphs only add weight (fractions).
DROP_FEATURES = {"frac", "numr", "dnom"}
LATIN_FAMILIES = [
    ("Noto Serif Display Variable", "62.5% 100%", "@fontsource-variable/noto-serif-display/files/noto-serif-display-latin-wdth-normal.woff2", "noto-serif-display-latin.woff2"),
    ("Archivo Variable", "62% 125%", "@fontsource-variable/archivo/files/archivo-latin-wdth-normal.woff2", "archivo-latin.woff2"),
]
LATIN_CSS = SITE / "src" / "styles" / "fonts-latin.css"
# The display voice is set at one width and one weight everywhere (.display in global.css and the
# quote in Assemble.astro: 62.5% and 340). Static cuts at exactly that point draw the same outlines
# at a sixth of the variable files' weight. They make a family of their own, OCH Display, so the
# browser picks them for that voice and keeps the variable family for anything set otherwise.
DISPLAY_POINT = {"wdth": 62.5, "wght": 340}
DISPLAY_CSS = SITE / "src" / "styles" / "fonts-display.css"
NOTO = "@fontsource-variable/noto-serif-display/files/"


def latin_codes() -> list[int]:
    """Every character in the Latin files' range that the data or the site's own source uses."""
    found: set[int] = set()
    for path in sorted(DATA.rglob("*.json")):
        if "schemas" not in path.parts:
            found.update(map(ord, json.dumps(json.loads(path.read_text(encoding="utf-8")), ensure_ascii=False)))
    for path in sorted((SITE / "src").rglob("*")):
        if path.suffix in {".astro", ".ts", ".css", ".md", ".json"}:
            found.update(map(ord, path.read_text(encoding="utf-8")))
    used = {c for c in found if any(a <= c <= b for a, b in LATIN_RANGE) and c >= 0x20}
    return sorted(used | LATIN_BASE)


def cut_latin() -> list[str]:
    """The Latin files cut to what the site uses. Lighthouse counts every font fetched before the
    first paint when it lands a hair after the largest paint, and these two are preloaded."""
    codes = latin_codes()
    rules = []
    for family, stretch, source, name in LATIN_FAMILIES:
        font = TTFont(SITE / "node_modules" / source)
        have = set(font.getBestCmap())
        keep = [c for c in sorted(set(codes) | CONTROL) if c in have]
        claim = sorted(set(keep) | CONTROL)
        feats = set()
        for tag in ("GSUB", "GPOS"):
            if tag in font:
                feats |= {r.FeatureTag for r in font[tag].table.FeatureList.FeatureRecord}
        options = subset.Options()
        options.flavor = "woff2"
        options.layout_features = sorted(feats - DROP_FEATURES)
        options.notdef_outline = True
        options.name_IDs = ["*"]
        sub = subset.Subsetter(options)
        sub.populate(unicodes=keep)
        sub.subset(font)
        subset.save_font(font, str(OUT / name), options)
        print(f"{name}: {len(keep)} characters, {(OUT / name).stat().st_size} bytes")
        UNICODE_OF[name] = ", ".join(f"U+{c:04X}" for c in claim)
        rules.append(
            "@font-face {\n"
            f"  font-family: '{family}';\n"
            "  font-style: normal;\n"
            "  font-display: swap;\n"
            "  font-weight: 100 900;\n"
            f"  font-stretch: {stretch};\n"
            f"  src: url('../fonts/{name}') format('woff2-variations');\n"
            f"  unicode-range: {UNICODE_OF[name]};\n"
            "}\n"
        )
    return rules


def pin(src: Path, out: str) -> int:
    font = instancer.instantiateVariableFont(TTFont(src), DISPLAY_POINT, updateFontNames=False)
    font.flavor = "woff2"
    font.save(str(OUT / out))
    return (OUT / out).stat().st_size


def display_family() -> None:
    """OCH Display: the full Latin Extended file as a net, then the Latin cut, then the names cut,
    each pinned to the display point, plus the variable italics for the italic words inside it."""
    point = f"  font-weight: {DISPLAY_POINT['wght']};\n  font-stretch: {DISPLAY_POINT['wdth']}%;\n"
    faces = [
        ("och-display-ext.woff2", SITE / "node_modules" / NOTO / "noto-serif-display-latin-ext-wdth-normal.woff2", "noto-serif-display-latin-ext-wdth-normal.woff2"),
        ("och-display-latin.woff2", OUT / "noto-serif-display-latin.woff2", "noto-serif-display-latin.woff2"),
        ("och-display-names.woff2", OUT / "noto-serif-display-names.woff2", "noto-serif-display-names.woff2"),
    ]
    css = (
        "/* Written by tools/subset_fonts.py. Do not edit by hand.\n"
        "   OCH Display: the display voice's serif pinned to the one point it is set at, from the same\n"
        "   files as the variable family (net, Latin cut, names cut, in that order, so the last wins).\n"
        "   Base.astro preloads the Latin cut. Italic words inside the voice use the variable italics. */\n"
    )
    for out, src, _ in faces:
        size = pin(src, out)
        print(f"{out}: pinned at {DISPLAY_POINT}, {size} bytes")
        unicode = UNICODE_OF["net"] + MARKS if out == "och-display-ext.woff2" else UNICODE_OF[src.name]
        css += (
            "@font-face {\n  font-family: 'OCH Display';\n  font-style: normal;\n  font-display: swap;\n"
            + point
            + f"  src: url('../fonts/{out}') format('woff2');\n  unicode-range: {unicode};\n}}\n"
        )
    for f, rng in (("noto-serif-display-latin-ext-wdth-italic.woff2", UNICODE_OF["noto-serif-display-latin-ext-wdth-normal.woff2"]),
                   ("noto-serif-display-latin-wdth-italic.woff2", FULL_LATIN)):
        css += (
            "@font-face {\n  font-family: 'OCH Display';\n  font-style: italic;\n  font-display: swap;\n"
            "  font-weight: 100 900;\n  font-stretch: 62.5% 100%;\n"
            f"  src: url('@fontsource-variable/noto-serif-display/files/{f}') format('woff2-variations');\n  unicode-range: {rng};\n}}\n"
        )
    DISPLAY_CSS.write_text(css, encoding="utf-8")


UNICODE_OF: dict[str, str] = {}
FULL_LATIN = ("U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, "
              "U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD")
# The three combining marks fontsource's Latin Extended files claim besides the ranges in EXT.
MARKS = ", U+0304, U+0308, U+0329"
UNICODE_OF["noto-serif-display-latin-ext-wdth-normal.woff2"] = (
    "U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, "
    "U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C0, U+2113, U+2C60-2C7F, U+A720-A7FF")


# The wordmark: the site's name in the masthead, set in the headline serif a little wider and
# heavier than the display voice so it holds at 25 px (Cayden's pick, 2026-12-10; the sheet is
# v3/docs/logo). A static cut pinned at that point and holding only the name's letters, so every
# page gets it for about 3 KB instead of the 62 KB variable file.
WORDMARK_POINT = {"wdth": 72, "wght": 430}
WORDMARK_TEXT = "OurCityHealth"
WORDMARK_FILE = "och-wordmark.woff2"
WORDMARK_CSS = SITE / "src" / "styles" / "fonts-wordmark.css"


def wordmark() -> None:
    """OCH Wordmark: the Latin cut pinned at the wordmark's point, holding only its letters."""
    font = instancer.instantiateVariableFont(TTFont(OUT / "noto-serif-display-latin.woff2"), WORDMARK_POINT, updateFontNames=False)
    codes = sorted(set(map(ord, WORDMARK_TEXT)))
    options = subset.Options()
    options.layout_features = ["kern", "liga", "calt"]
    options.notdef_outline = True
    options.name_IDs = ["*"]
    options.flavor = "woff2"
    sub = subset.Subsetter(options)
    sub.populate(unicodes=codes)
    sub.subset(font)
    subset.save_font(font, str(OUT / WORDMARK_FILE), options)
    size = (OUT / WORDMARK_FILE).stat().st_size
    print(f"{WORDMARK_FILE}: {WORDMARK_TEXT!r} pinned at {WORDMARK_POINT}, {size} bytes")
    WORDMARK_CSS.write_text(
        "/* Written by tools/subset_fonts.py. Do not edit by hand.\n"
        f"   OCH Wordmark: the headline serif pinned at {WORDMARK_POINT['wdth']}% and {WORDMARK_POINT['wght']}, holding only the letters of\n"
        f"   \"{WORDMARK_TEXT}\". Base.astro preloads it. Anything else falls through to the display serif. */\n"
        "@font-face {\n  font-family: 'OCH Wordmark';\n  font-style: normal;\n  font-display: swap;\n"
        f"  font-weight: {WORDMARK_POINT['wght']};\n  font-stretch: {WORDMARK_POINT['wdth']}%;\n"
        f"  src: url('../fonts/{WORDMARK_FILE}') format('woff2');\n"
        f"  unicode-range: {', '.join(f'U+{c:04X}' for c in codes)};\n}}\n",
        encoding="utf-8",
    )


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    if "--wordmark" in sys.argv:
        wordmark()
        return 0
    LATIN_CSS.write_text(
        "/* Written by tools/subset_fonts.py. Do not edit by hand.\n"
        "   The Latin files cut to the characters the site and its data use, with every Latin-1 letter.\n"
        "   Declared after the full Latin files, so these are chosen first and the full ones stay as a\n"
        "   net for a character that is not in the cut. Base.astro preloads these. */\n" + "".join(cut_latin()),
        encoding="utf-8",
    )
    codes = letters()
    if not codes:
        print("no extended Latin letters in the data; nothing to cut")
        return 1
    rules = []
    UNICODE_OF["net"] = net_range(codes)
    for family, stretch, source, name in FAMILIES:
        # The net: the full file, for a letter the data gains before this tool is run again.
        rules.append(
            "@font-face {\n"
            f"  font-family: '{family}';\n"
            "  font-style: normal;\n"
            "  font-display: swap;\n"
            "  font-weight: 100 900;\n"
            f"  font-stretch: {stretch};\n"
            f"  src: url('{source}') format('woff2-variations');\n"
            f"  unicode-range: {UNICODE_OF['net']};\n"
            "}\n"
        )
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
        UNICODE_OF[name] = rng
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
        "   Latin Extended files. For each family the full file comes first, as a net for a letter the\n"
        "   data gains later; its range leaves those letters out, so only the cut answers for them. */\n" + "".join(rules),
        encoding="utf-8",
    )
    display_family()
    wordmark()
    return 0


if __name__ == "__main__":
    sys.exit(main())
