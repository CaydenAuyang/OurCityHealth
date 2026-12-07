"""The trace test: every number a page renders must trace back to a value in ``v3/data/``.

BRIEF.md section 2, rule 1: no number on the site is written by a language model, and a build
test fails if any rendered number cannot be traced to a data file. This module is that test.
It reads the built site (static HTML), not the source, so it checks what a visitor gets.

How a page marks a number::

    <data value="0.2456" data-trace="news/new-york.json#/categories/safety/facts/mean_latest_12m"
          data-derive="percent">24.6%</data>

* ``data-trace`` holds one or more pointers, ``FILE#/json/pointer``, FILE relative to v3/data/.
* ``value`` (or ``data-value``, for SVG text) is the raw figure. For one pointer and no
  ``data-derive`` it must equal the stored value. With ``data-derive`` it must equal the
  result of that operation on the pointed values.
* The text shown must be that figure, rounded to the decimals shown. ``data-scale`` multiplies
  before comparing (``data-scale="0.001"`` for thousands), ``data-abs`` drops the sign when the
  direction is said in words, and ``data-round="-3"`` says the text is rounded to thousands.
* A pointer to a string traces a name or a period. The text must equal the string, or every
  run of digits in the text must appear in it ("Mar 2024" against "2024-03").

Any digit in visible text outside a traced element fails, unless the element or an ancestor
carries ``data-trace-exempt="<reason>"`` with a reason listed in ``config/trace.yml``.
Digits in ``<title>``, meta descriptions and ``aria-label``, ``alt`` and ``title`` attributes
must repeat a number that a traced element on the same page shows. A JSON ``<script>`` must be
traced (its content must equal the pointed value) or exempt.

What it cannot see: numbers written out as words, numbers drawn by a script in the browser,
and numbers inside images. The contract document lists these limits.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from . import config
from .jsonio import resolve

VOID = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}
ECHO_ATTRS = ("aria-label", "alt", "title", "placeholder", "aria-description")
ECHO_META = {"description", "og:title", "og:description", "twitter:title", "twitter:description"}
JSON_TYPES = {"application/json", "application/ld+json"}
NUMBER = re.compile(r"[-−–+]?\d[\d,   ']*(?:\.\d+)?")
DIGITS = re.compile(r"\d+")
GROUPING = re.compile(r"[,   ']")


@dataclass
class Problem:
    page: str
    line: int
    kind: str
    detail: str

    def __str__(self) -> str:
        return f"{self.page}:{self.line}: {self.kind}: {self.detail}"


@dataclass
class PageReport:
    page: str
    traced_numbers: int = 0
    traced_strings: int = 0
    traced_islands: int = 0
    exempt: dict[str, list[str]] = field(default_factory=dict)
    problems: list[Problem] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "page": self.page,
            "traced_numbers": self.traced_numbers,
            "traced_strings": self.traced_strings,
            "traced_islands": self.traced_islands,
            "exempt": self.exempt,
            "problems": [str(p) for p in self.problems],
        }


class DataFiles:
    """Lazy access to the JSON files under v3/data/."""

    def __init__(self, data_dir: Path):
        self.data_dir = data_dir.resolve()
        self._cache: dict[str, Any] = {}

    def get(self, spec: str) -> Any:
        """Resolve ``FILE#/pointer``. Raises KeyError with a plain reason when it cannot."""
        if "#" not in spec:
            raise KeyError(f"{spec!r} has no '#/pointer' part")
        rel, pointer = spec.split("#", 1)
        path = (self.data_dir / rel).resolve()
        if self.data_dir not in path.parents or path.suffix != ".json":
            raise KeyError(f"{rel!r} is not a JSON file under the data folder")
        if rel not in self._cache:
            if not path.is_file():
                raise KeyError(f"no data file {rel!r}")
            self._cache[rel] = json.loads(path.read_text(encoding="utf-8"))
        try:
            return resolve(self._cache[rel], pointer)
        except (KeyError, IndexError, ValueError) as e:
            raise KeyError(f"{rel} has nothing at {pointer!r}") from e


def derive(op: str, values: list[float]) -> float:
    """Apply a named operation to traced values. Raises ValueError when it does not fit."""
    n = len(values)
    if op == "percent" and n == 1:
        return values[0] * 100
    if op == "diff" and n == 2:
        return values[0] - values[1]
    if op == "pct_change" and n == 2:
        return 100 * (values[0] / values[1] - 1)
    if op == "ratio" and n == 2:
        return values[0] / values[1]
    if op == "mean" and n >= 1:
        return sum(values) / n
    if op == "sum" and n >= 1:
        return sum(values)
    raise ValueError(f"operation {op!r} does not take {n} value(s)")


def _is_number(v: Any) -> bool:
    return isinstance(v, int | float) and not isinstance(v, bool)


def _parse_token(token: str) -> tuple[float, int]:
    """A shown number -> (value, decimals shown)."""
    t = GROUPING.sub("", token).replace("−", "-").replace("–", "-")
    decimals = len(t.split(".", 1)[1]) if "." in t else 0
    return float(t), decimals


def _norm_token(token: str) -> str:
    return GROUPING.sub("", token).lstrip("-−–+")


def _digit_runs(text: str) -> list[str]:
    return [d.lstrip("0") or "0" for d in DIGITS.findall(text)]


def _squash(text: str) -> str:
    return " ".join(text.split())


class _Node:
    __slots__ = ("tag", "attrs", "line", "trace", "exempt", "text", "skip", "json_script", "head")

    def __init__(self, tag: str, attrs: dict[str, str], line: int):
        self.tag = tag
        self.attrs = attrs
        self.line = line
        self.trace = attrs.get("data-trace")
        self.exempt = attrs.get("data-trace-exempt")
        self.text: list[str] = []
        self.skip = tag in ("script", "style")
        self.json_script = tag == "script" and attrs.get("type", "").lower() in JSON_TYPES
        self.head = tag == "head"


class _PageChecker(HTMLParser):
    def __init__(self, page: str, data: DataFiles, reasons: set[str], operations: set[str]):
        super().__init__(convert_charrefs=True)
        self.report = PageReport(page)
        self.data = data
        self.reasons = reasons
        self.operations = operations
        self.stack: list[_Node] = []
        self.shown: set[str] = set()  # numbers and digit runs that traced elements show
        self.echo: list[tuple[int, str, str]] = []  # (line, where, text) to check at the end

    # -- helpers
    def _problem(self, line: int, kind: str, detail: str) -> None:
        self.report.problems.append(Problem(self.report.page, line, kind, detail))

    def _marker(self) -> _Node | None:
        """The nearest enclosing element that is traced or exempt."""
        for node in reversed(self.stack):
            if node.trace is not None or node.exempt is not None:
                return node
        return None

    def _in(self, tag: str) -> bool:
        return any(n.tag == tag for n in self.stack)

    def _note_exempt(self, node: _Node, text: str, line: int) -> None:
        reason = node.exempt or ""
        if reason not in self.reasons:
            return  # already reported where the element opened
        self.report.exempt.setdefault(reason, []).append(_squash(text)[:80])
        self.shown.update(_digit_runs(text))

    # -- parser callbacks
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: (v or "") for k, v in attrs}
        line = self.getpos()[0]
        node = _Node(tag, a, line)
        if node.exempt is not None and node.exempt not in self.reasons:
            self._problem(line, "unknown exemption", f"data-trace-exempt={node.exempt!r}")
        if tag == "meta":
            name = a.get("name") or a.get("property") or ""
            if name in ECHO_META and DIGITS.search(a.get("content", "")):
                self.echo.append((line, f"meta {name}", a["content"]))
        for attr in ECHO_ATTRS:
            if DIGITS.search(a.get(attr, "")):
                marker = node if (node.exempt is not None) else self._marker()
                if marker is not None and marker.exempt is not None:
                    self._note_exempt(marker, a[attr], line)
                else:
                    self.echo.append((line, f"{attr} on <{tag}>", a[attr]))
        if tag in VOID:
            return
        self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        if not any(n.tag == tag for n in self.stack):
            return
        while self.stack:
            node = self.stack.pop()
            self._close(node)
            if node.tag == tag:
                break

    def handle_data(self, data: str) -> None:
        if not self.stack:
            if DIGITS.search(data):
                self._problem(self.getpos()[0], "untraced number", _squash(data)[:80])
            return
        top = self.stack[-1]
        if top.skip:
            top.text.append(data)
            return
        if self._in("head"):
            if top.tag == "title" and DIGITS.search(data):
                self.echo.append((self.getpos()[0], "page title", data))
            return
        marker = self._marker()
        if marker is not None and marker.trace is not None:
            marker.text.append(data)
        elif not DIGITS.search(data):
            return
        elif marker is not None:
            self._note_exempt(marker, data, self.getpos()[0])
        else:
            self._problem(self.getpos()[0], "untraced number", _squash(data)[:80])

    # -- checks when an element closes
    def _close(self, node: _Node) -> None:
        if node.json_script:
            self._close_island(node)
        elif node.trace is not None and not node.skip:
            self._close_traced(node)

    def _close_island(self, node: _Node) -> None:
        if node.exempt is not None:
            if node.exempt in self.reasons:
                self.report.exempt.setdefault(node.exempt, []).append("JSON script")
            return
        if node.trace is None:
            self._problem(node.line, "untraced data", "a JSON <script> needs data-trace")
            return
        try:
            want = self.data.get(node.trace.strip())
            got = json.loads("".join(node.text))
        except KeyError as e:
            self._problem(node.line, "bad pointer", str(e.args[0]))
            return
        except json.JSONDecodeError:
            self._problem(node.line, "untraced data", "the JSON <script> does not parse")
            return
        if got != want:
            self._problem(node.line, "data mismatch", f"JSON <script> differs from {node.trace}")
        else:
            self.report.traced_islands += 1

    def _close_traced(self, node: _Node) -> None:
        specs = (node.trace or "").split()
        text = _squash("".join(node.text))
        op = node.attrs.get("data-derive")
        raw = node.attrs.get("value", node.attrs.get("data-value"))
        if not specs:
            self._problem(node.line, "bad pointer", "data-trace is empty")
            return
        try:
            values = [self.data.get(s) for s in specs]
        except KeyError as e:
            self._problem(node.line, "bad pointer", str(e.args[0]))
            return
        if op is not None and op not in self.operations:
            self._problem(node.line, "bad derive", f"data-derive={op!r} is not allowed")
            return
        if len(values) > 1 and op is None:
            self._problem(node.line, "bad derive", "several pointers need data-derive")
            return
        if op is None and isinstance(values[0], str):
            self._check_string(node, values[0], raw, text)
            return
        if not all(_is_number(v) for v in values):
            self._problem(node.line, "bad pointer", f"{node.trace} does not point at numbers")
            return
        try:
            expected = derive(op, [float(v) for v in values]) if op else float(values[0])
        except (ValueError, ZeroDivisionError) as e:
            self._problem(node.line, "bad derive", str(e))
            return
        self._check_number(node, expected, raw, text)

    def _check_string(self, node: _Node, want: str, raw: str | None, text: str) -> None:
        if raw is not None and raw != want:
            self._problem(node.line, "value mismatch", f"value={raw!r}, data has {want!r}")
            return
        if text != _squash(want):
            runs = set(_digit_runs(want))
            extra = [d for d in _digit_runs(text) if d not in runs]
            if extra:
                self._problem(
                    node.line, "text mismatch", f"{text!r} shows {extra} not found in {want!r}"
                )
                return
        self.report.traced_strings += 1
        self.shown.update(_digit_runs(text))

    def _check_number(self, node: _Node, expected: float, raw: str | None, text: str) -> None:
        if raw is not None:
            try:
                given = float(raw)
            except ValueError:
                self._problem(node.line, "value mismatch", f"value={raw!r} is not a number")
                return
            if not math.isclose(given, expected, rel_tol=1e-9, abs_tol=1e-12):
                self._problem(
                    node.line, "value mismatch", f"value={raw} but {node.trace} gives {expected!r}"
                )
                return
        tokens = NUMBER.findall(text)
        if len(tokens) != 1:
            self._problem(
                node.line,
                "text mismatch",
                f"a traced element must show exactly one number; {text!r} shows {len(tokens)}",
            )
            return
        shown, decimals = _parse_token(tokens[0])
        try:
            scale = float(node.attrs.get("data-scale", "1"))
            if "data-round" in node.attrs:
                decimals = int(node.attrs["data-round"])
        except ValueError:
            self._problem(node.line, "bad attribute", "data-scale or data-round is not a number")
            return
        target = expected * scale
        if "data-abs" in node.attrs:
            target = abs(target)
        half = 0.5 * 10.0 ** (-decimals)
        if abs(shown - target) > half * (1 + 1e-9) + 1e-12:
            self._problem(
                node.line,
                "text mismatch",
                f"shows {tokens[0]!r} but the traced value is {target!r} ({node.trace})",
            )
            return
        self.report.traced_numbers += 1
        self.shown.add(_norm_token(tokens[0]))
        self.shown.update(_digit_runs(tokens[0]))

    def finish(self) -> PageReport:
        while self.stack:
            self._close(self.stack.pop())
        for line, where, text in self.echo:
            tokens = [_norm_token(t) for t in NUMBER.findall(text)]
            missing = [
                t
                for t in tokens
                if t not in self.shown and (t.lstrip("0") or "0") not in self.shown
            ]
            if missing:
                self._problem(
                    line,
                    "untraced number",
                    f"{where} shows {missing}, which no traced element on the page shows",
                )
        return self.report


def check_html(page: str, html: str, data: DataFiles, cfg: dict | None = None) -> PageReport:
    """Check one page of built HTML."""
    cfg = cfg or config.load("trace")
    checker = _PageChecker(page, data, set(cfg["exempt_reasons"]), set(cfg["derive_operations"]))
    checker.feed(html)
    checker.close()
    return checker.finish()


def check_site(site_dir: Path, data_dir: Path) -> list[PageReport]:
    """Check every HTML file under the built site."""
    data = DataFiles(data_dir)
    cfg = config.load("trace")
    reports = []
    for path in sorted(site_dir.rglob("*.html")):
        rel = path.relative_to(site_dir).as_posix()
        reports.append(check_html(rel, path.read_text(encoding="utf-8"), data, cfg))
    return reports


def main_cli(site_dir: Path, data_dir: Path, report_path: Path | None = None) -> int:
    if not site_dir.is_dir():
        print(f"no built site at {site_dir}")
        return 2
    reports = check_site(site_dir, data_dir)
    if not reports:
        print(f"no HTML files under {site_dir}")
        return 2
    problems = [p for r in reports for p in r.problems]
    for p in problems:
        print(p)
    numbers = sum(r.traced_numbers for r in reports)
    strings = sum(r.traced_strings for r in reports)
    exempt = sum(len(v) for r in reports for v in r.exempt.values())
    print(
        f"trace: {len(reports)} page(s), {numbers} traced number(s), {strings} traced "
        f"label(s), {exempt} exemption(s), {len(problems)} problem(s)"
    )
    if report_path is not None:
        report_path.write_text(
            json.dumps([r.as_dict() for r in reports], indent=1) + "\n", encoding="utf-8"
        )
    return 1 if problems else 0
