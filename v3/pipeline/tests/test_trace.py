"""The trace test harness: a page passes only if every number it shows traces to v3/data/."""

import json

import pytest

from och_pipeline import jsonio, trace

DATA = {
    "news/x.json": {
        "months": ["2024-01", "2024-02"],
        "categories": {"safety": {"share": [0.2456, 0.3], "facts": {"change": -0.0147}}},
    },
    "official/x/safety.json": {
        "indicator": {"name": "PM2.5, mean of 3 sites", "unit_short": "crimes"},
        "components": [
            {
                "values": [
                    {"period": "2023", "value": 80000.0},
                    {"period": "2024-Q3", "value": 73008.0},
                ]
            }
        ],
    },
}


@pytest.fixture()
def data(tmp_path):
    for rel, doc in DATA.items():
        jsonio.write(tmp_path / "data" / rel, doc)
    return trace.DataFiles(tmp_path / "data")


def check(data, body, head=""):
    html = f"<!doctype html><html><head>{head}</head><body>{body}</body></html>"
    return trace.check_html("page.html", html, data)


def kinds(report):
    return [p.kind for p in report.problems]


SHARE = "news/x.json#/categories/safety/share/0"
LATEST = "official/x/safety.json#/components/0/values/1/value"
PRIOR = "official/x/safety.json#/components/0/values/0/value"


def test_a_page_without_numbers_passes(data):
    r = check(data, "<h1>OurCityHealth</h1><p>This site is being rebuilt.</p>")
    assert r.problems == [] and r.traced_numbers == 0


def test_a_traced_number_passes(data):
    r = check(data, f'<p><data value="73008" data-trace="{LATEST}">73,008</data> crimes</p>')
    assert r.problems == [] and r.traced_numbers == 1


def test_an_untraced_number_fails(data):
    r = check(data, "<p>Crime rose 4% last year.</p>")
    assert kinds(r) == ["untraced number"]
    assert "page.html:1" in str(r.problems[0])


def test_a_wrong_value_fails(data):
    r = check(data, f'<data value="73009" data-trace="{LATEST}">73,009</data>')
    assert kinds(r) == ["value mismatch"]


def test_text_must_agree_with_the_value(data):
    r = check(data, f'<data value="73008" data-trace="{LATEST}">75,000</data>')
    assert kinds(r) == ["text mismatch"]
    # without a value attribute the text is checked against the data directly
    r = check(data, f'<span data-trace="{LATEST}">73,009</span>')
    assert kinds(r) == ["text mismatch"]


def test_rounding_to_the_decimals_shown(data):
    ok = f'<data value="24.56" data-trace="{SHARE}" data-derive="percent">24.6%</data>'
    assert check(data, ok).problems == []
    whole = f'<data value="24.56" data-trace="{SHARE}" data-derive="percent">25%</data>'
    assert check(data, whole).problems == []
    wrong = f'<data value="24.56" data-trace="{SHARE}" data-derive="percent">24.7%</data>'
    assert kinds(check(data, wrong)) == ["text mismatch"]


def test_scale_abs_and_round(data):
    thousands = f'<data value="73008" data-trace="{LATEST}" data-scale="0.001">73.0</data>k'
    assert check(data, thousands).problems == []
    rounded = f'<data value="73008" data-trace="{LATEST}" data-round="-3">73,000</data>'
    assert check(data, rounded).problems == []
    assert kinds(check(data, f'<data data-trace="{LATEST}">73,000</data>')) == ["text mismatch"]
    change = "news/x.json#/categories/safety/facts/change"
    fell = (
        f'fell <data value="-1.47" data-trace="{change}" data-derive="percent" data-abs>1.5</data>'
    )
    assert check(data, fell).problems == []
    signed = f'<data value="-1.47" data-trace="{change}" data-derive="percent">−1.5</data>'
    assert check(data, signed).problems == []
    unsigned = f'<data value="-1.47" data-trace="{change}" data-derive="percent">1.5</data>'
    assert kinds(check(data, unsigned)) == ["text mismatch"]


def test_derived_values_are_recomputed(data):
    pct = 100 * (73008 / 80000 - 1)
    ok = f'<data value="{pct}" data-trace="{LATEST} {PRIOR}" data-derive="pct_change">−8.7%</data>'
    assert check(data, ok).problems == []
    lie = f'<data value="-5" data-trace="{LATEST} {PRIOR}" data-derive="pct_change">−5%</data>'
    assert kinds(check(data, lie)) == ["value mismatch"]
    no_op = f'<data value="{pct}" data-trace="{LATEST} {PRIOR}">−8.7%</data>'
    assert kinds(check(data, no_op)) == ["bad derive"]
    bad_op = f'<data value="1" data-trace="{LATEST}" data-derive="guess">1</data>'
    assert kinds(check(data, bad_op)) == ["bad derive"]
    diff = f'<data value="-6992" data-trace="{LATEST} {PRIOR}" data-derive="diff">−6,992</data>'
    assert check(data, diff).problems == []


def test_derive_operations():
    assert trace.derive("percent", [0.25]) == 25
    assert trace.derive("diff", [5, 3]) == 2
    assert trace.derive("pct_change", [110, 100]) == pytest.approx(10)
    assert trace.derive("ratio", [1, 4]) == 0.25
    assert trace.derive("mean", [1, 2, 3]) == 2 and trace.derive("sum", [1, 2, 3]) == 6
    with pytest.raises(ValueError):
        trace.derive("diff", [1])


def test_names_and_periods_trace_as_strings(data):
    name = "official/x/safety.json#/indicator/name"
    assert check(data, f'<h2 data-trace="{name}">PM2.5, mean of 3 sites</h2>').problems == []
    assert kinds(check(data, f'<h2 data-trace="{name}">PM10, mean of 3 sites</h2>')) == [
        "text mismatch"
    ]
    period = "news/x.json#/months/1"
    ok = f'<time data-trace="{period}">Feb 2024</time> <span data-trace="{period}">02/2024</span>'
    r = check(data, ok)
    assert r.problems == [] and r.traced_strings == 2
    assert kinds(check(data, f'<time data-trace="{period}">Feb 2025</time>')) == ["text mismatch"]
    quarter = "official/x/safety.json#/components/0/values/1/period"
    assert check(data, f'<span data-trace="{quarter}">Q3 2024</span>').problems == []


def test_bad_pointers_fail(data):
    for spec in (
        "news/x.json#/categories/nothing",
        "news/missing.json#/a",
        "news/x.json",
        "../secret.json#/a",
        "news/x.json#/months",
    ):
        r = check(data, f'<data value="1" data-trace="{spec}">1</data>')
        assert kinds(r) == ["bad pointer"], spec


def test_exemptions_need_a_listed_reason(data):
    r = check(data, '<svg><text data-trace-exempt="axis-tick">2020</text></svg>')
    assert r.problems == [] and r.exempt == {"axis-tick": ["2020"]}
    r = check(data, '<p data-trace-exempt="because">2020</p>')
    assert kinds(r) == ["unknown exemption"]
    nested = '<nav data-trace-exempt="ui"><ol><li>Step 1 of 3</li></ol></nav>'
    assert check(data, nested).problems == []


def test_svg_text_uses_data_value(data):
    svg = f'<svg><text data-value="0.2456" data-trace="{SHARE}" data-scale="100">24.6</text></svg>'
    r = check(data, svg)
    assert r.problems == [] and r.traced_numbers == 1


def test_numbers_in_titles_and_labels_must_repeat_a_traced_number(data):
    body = f'<data value="73008" data-trace="{LATEST}">73,008</data>'
    head = "<title>Crime: 73,008 reported</title><meta name='description' content='73,008 crimes'>"
    assert (
        check(data, body + '<svg aria-label="Chart of 73,008 crimes"></svg>', head).problems == []
    )
    r = check(data, body, "<title>Crime: 75,000 reported</title>")
    assert kinds(r) == ["untraced number"] and "page title" in r.problems[0].detail
    r = check(data, body + '<img alt="Up 12%">')
    assert kinds(r) == ["untraced number"] and "alt" in r.problems[0].detail


def test_scripts_and_styles_are_not_text_but_json_must_be_traced(data):
    plain = "<style>p{margin:12px}</style><script>var x = 42;</script>"
    assert check(data, plain).problems == []
    months = json.dumps(DATA["news/x.json"]["months"])
    ok = f'<script type="application/json" data-trace="news/x.json#/months">{months}</script>'
    r = check(data, ok)
    assert r.problems == [] and r.traced_islands == 1
    edited = ok.replace("2024-02", "2024-03")
    assert kinds(check(data, edited)) == ["data mismatch"]
    loose = '<script type="application/json">{"n": 4}</script>'
    assert kinds(check(data, loose)) == ["untraced data"]
    exempt = '<script type="application/ld+json" data-trace-exempt="ui">{"n": 4}</script>'
    assert check(data, exempt).problems == []


def test_a_traced_element_shows_one_number(data):
    r = check(data, f'<data value="73008" data-trace="{LATEST}">73,008 of 80,000</data>')
    assert kinds(r) == ["text mismatch"]


def test_check_site_and_cli(tmp_path, data, capsys):
    site = tmp_path / "dist"
    (site / "new-york").mkdir(parents=True)
    (site / "index.html").write_text("<html><body><p>Hello</p></body></html>")
    (site / "new-york" / "index.html").write_text(
        f'<html><body><data value="73008" data-trace="{LATEST}">73,008</data></body></html>'
    )
    report = tmp_path / "trace.json"
    assert trace.main_cli(site, tmp_path / "data", report) == 0
    assert "2 page(s), 1 traced number(s)" in capsys.readouterr().out
    assert [r["page"] for r in json.loads(report.read_text())] == [
        "index.html",
        "new-york/index.html",
    ]
    (site / "bad.html").write_text("<html><body><p>Up 9%</p></body></html>")
    assert trace.main_cli(site, tmp_path / "data") == 1
    assert trace.main_cli(tmp_path / "nowhere", tmp_path / "data") == 2


def test_real_data_files_can_be_traced(data_dir):
    """A page built on the committed data passes, and a made-up figure on it fails."""
    files = trace.DataFiles(data_dir)
    news = jsonio.read(data_dir / "news" / "new-york.json")
    share = news["categories"]["safety"]["facts"]["mean_latest_12m"]
    ptr = "news/new-york.json#/categories/safety/facts/mean_latest_12m"
    shown = f"{share * 100:.1f}"
    good = (
        f'<p>Safety was <data value="{share * 100}" data-trace="{ptr}" data-derive="percent">'
        f"{shown}%</data> of coverage in "
        '<span data-trace="cities.json#/cities/1/name">New York</span>.</p>'
    )
    r = trace.check_html("new-york.html", f"<html><body>{good}</body></html>", files)
    assert r.problems == [] and r.traced_numbers == 1 and r.traced_strings == 1
    r = trace.check_html(
        "new-york.html", "<html><body><p>Safety was 31% of coverage.</p></body></html>", files
    )
    assert kinds(r) == ["untraced number"]
