"""SQL for the GDELT pulls. Pure string builders, so they can be tested without a network.

Every query on the partitioned GDELT table filters on ``_PARTITIONTIME`` (BRIEF.md rule 4);
``och_pipeline.bq.run`` refuses one that does not. The study's ``src/gdelt_extract.py`` and
``src/gdelt_build.py`` are the pattern.

Steps, each one query:

1. ``discovery_sql``: one scan of host, record id and locations for the window. For every
   item that names a city-level place (GDELT location types 3 and 4), the place is matched
   to the nearest gazetteer city within that city's radius. Writes per host and month: items
   naming any city, and items naming each matched city. This is what panels are chosen from.
2. ``extract_sql``: the panel outlets' items for the window, with the columns labeling needs.
3. ``articles_sql``: city filter, cleaning and duplicate removal, with a seeded random key.
4. ``sample_sql``: a seeded draw per outlet per month.
5. ``monthly_counts_sql``: items per outlet and month before and after the filter.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from .cities import City

NON_ARTICLE = r"/(tag|tags|author|authors|topic|topics|category|search|about|contact|sitemap)(/|$)"


def _q(s: str) -> str:
    """A BigQuery string literal."""
    return "'" + s.replace("\\", "\\\\").replace("'", "\\'") + "'"


def month_bounds(first_month: str, last_month: str) -> tuple[str, str]:
    """Partition bounds: the first day of first_month, and the first day after last_month."""
    y, m = (int(x) for x in last_month.split("-"))
    y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return f"{first_month}-01", f"{y:04d}-{m:02d}-01"


def partition_filter(first_month: str, last_month: str) -> str:
    a, b = month_bounds(first_month, last_month)
    return f"_PARTITIONTIME >= TIMESTAMP('{a}') AND _PARTITIONTIME < TIMESTAMP('{b}')"


def cities_literal(cities: Iterable[tuple[City, float]]) -> str:
    rows = ",\n    ".join(f"({_q(c.id)}, {c.lat:.5f}, {c.lon:.5f}, {r:.1f})" for c, r in cities)
    return (
        "SELECT * FROM UNNEST(ARRAY<STRUCT<city STRING, lat FLOAT64, lon FLOAT64, r_km FLOAT64>>[\n"
        f"    {rows}])"
    )


def discovery_sql(
    *,
    gdelt_table: str,
    cities: Sequence[tuple[City, float]],
    first_month: str,
    last_month: str,
    location_types: Sequence[int] = (3, 4),
    grid_degrees: float = 1,
    min_items_per_pair: int = 200,
) -> str:
    """Per host, month and city: items that name the city. city '*' is items naming any city.

    A host-city pair is kept only when it has at least ``min_items_per_pair`` items in the
    window, so the table holds candidates and not the whole web. '*' rows are kept for every
    host that has a kept pair.
    """
    types = ", ".join(_q(str(t)) for t in location_types)
    g = float(grid_degrees)
    return f"""
WITH cities AS (
  {cities_literal(cities)}
),
city_cells AS (  -- each city listed in its own grid cell and the eight around it
  SELECT city, lat, lon, r_km,
    CAST(FLOOR(lat / {g}) AS INT64) + dy AS cy, CAST(FLOOR(lon / {g}) AS INT64) + dx AS cx
  FROM cities, UNNEST([-1, 0, 1]) AS dy, UNNEST([-1, 0, 1]) AS dx
),
docs AS (
  SELECT FORMAT_TIMESTAMP('%Y-%m', _PARTITIONTIME) AS month,
    LOWER(SourceCommonName) AS host, GKGRECORDID AS rid, V2Locations
  FROM `{gdelt_table}`
  WHERE {partition_filter(first_month, last_month)}
    AND V2Locations IS NOT NULL AND SourceCommonName IS NOT NULL
),
places AS (  -- distinct city-level places in each item
  SELECT DISTINCT month, host, rid,
    CONCAT(SPLIT(l, '#')[SAFE_OFFSET(5)], '#', SPLIT(l, '#')[SAFE_OFFSET(6)]) AS pkey,
    SAFE_CAST(SPLIT(l, '#')[SAFE_OFFSET(5)] AS FLOAT64) AS plat,
    SAFE_CAST(SPLIT(l, '#')[SAFE_OFFSET(6)] AS FLOAT64) AS plon
  FROM docs, UNNEST(SPLIT(V2Locations, ';')) AS l
  WHERE SPLIT(l, '#')[SAFE_OFFSET(0)] IN ({types})
),
matched AS (  -- each place to its nearest city within that city's radius
  SELECT p.month, p.host, p.rid, c.city
  FROM places p JOIN city_cells c
    ON c.cy = CAST(FLOOR(p.plat / {g}) AS INT64) AND c.cx = CAST(FLOOR(p.plon / {g}) AS INT64)
  WHERE p.plat IS NOT NULL AND p.plon IS NOT NULL
    AND ST_DISTANCE(ST_GEOGPOINT(p.plon, p.plat), ST_GEOGPOINT(c.lon, c.lat)) <= c.r_km * 1000
  QUALIFY ROW_NUMBER() OVER (
    PARTITION BY p.rid, p.pkey
    ORDER BY ST_DISTANCE(ST_GEOGPOINT(p.plon, p.plat), ST_GEOGPOINT(c.lon, c.lat)), c.city) = 1
),
item_city AS (
  SELECT DISTINCT month, host, rid, city FROM matched
),
pair_counts AS (
  SELECT host, city, month, COUNT(*) AS n_items FROM item_city GROUP BY 1, 2, 3
),
kept AS (
  SELECT host, city FROM pair_counts GROUP BY 1, 2 HAVING SUM(n_items) >= {int(min_items_per_pair)}
),
any_city AS (
  SELECT host, '*' AS city, month, COUNT(DISTINCT rid) AS n_items FROM places GROUP BY 1, 3
)
SELECT p.* FROM pair_counts p JOIN kept USING (host, city)
UNION ALL
SELECT a.* FROM any_city a JOIN (SELECT DISTINCT host FROM kept) USING (host)"""


def outlet_case(outlets: Sequence[dict]) -> str:
    """CASE expression that names the outlet an item belongs to.

    outlets: ``{id, host, url_regex?}``. A host matches itself and its subdomains. Section
    outlets (a url_regex on a national site) are listed first so they win.
    """
    ordered = sorted(outlets, key=lambda o: o.get("url_regex") is None)
    lines = []
    for o in ordered:
        host_rx = "(^|[.])" + o["host"].replace(".", "[.]") + "$"
        cond = f"REGEXP_CONTAINS(host, r'{host_rx}')"
        if o.get("url_regex"):
            cond += f" AND REGEXP_CONTAINS(url, r'{o['url_regex']}')"
        lines.append(f"    WHEN {cond} THEN {_q(o['id'])}")
    return "CASE\n" + "\n".join(lines) + "\n  END"


def extract_sql(
    *, gdelt_table: str, panels: dict[str, list[dict]], first_month: str, last_month: str
) -> str:
    """Every panel outlet's items in the window, one row per item and city panel.

    panels: city id -> outlets ``{id, host, url_regex?}``. Outlet ids are unique per city.
    """
    rows = []
    for city, outs in sorted(panels.items()):
        for o in outs:
            rows.append(
                f"({_q(city)}, {_q(o['id'])}, {_q(o['host'])}, {_q(o.get('url_regex') or '')})"
            )
    hosts = sorted({o["host"] for outs in panels.values() for o in outs})
    host_rx = "(^|[.])(" + "|".join(h.replace(".", "[.]") for h in hosts) + ")$"
    return f"""
WITH panel AS (
  SELECT * FROM UNNEST(ARRAY<STRUCT<city STRING, outlet STRING, host STRING, url_regex STRING>>[
    {("," + chr(10) + "    ").join(rows)}])
),
g AS (
  SELECT DATE(_PARTITIONTIME) AS pdate, FORMAT_TIMESTAMP('%Y-%m', _PARTITIONTIME) AS month,
    GKGRECORDID AS rid, LOWER(NET.HOST(DocumentIdentifier)) AS host, DocumentIdentifier AS url,
    V2Locations, V2Themes, V2Tone, TranslationInfo
  FROM `{gdelt_table}`
  WHERE {partition_filter(first_month, last_month)}
    AND REGEXP_CONTAINS(LOWER(NET.HOST(DocumentIdentifier)), r'{host_rx}')
)
SELECT p.city, p.outlet, g.*
FROM g JOIN panel p
  ON REGEXP_CONTAINS(g.host, CONCAT('(^|[.])', REPLACE(p.host, '.', '[.]'), '$'))
 AND (p.url_regex = '' OR REGEXP_CONTAINS(g.url, p.url_regex))"""


def articles_sql(*, extract_table: str, cities: Sequence[tuple[City, float]], seed: str) -> str:
    """City filter, cleaning and duplicate removal.

    An item stays when it names a city-level place within its city's radius (the same rule
    as discovery), its address looks like an article, and it is the first time GDELT saw that
    address for the city. ``rnd`` is a seeded hash of the cleaned address, so every draw is
    repeatable.
    """
    return f"""
WITH cities AS (
  {cities_literal(cities)}
),
a AS (
  SELECT e.*,
    REGEXP_REPLACE(REGEXP_REPLACE(REGEXP_REPLACE(REGEXP_REPLACE(LOWER(url),
      r'^https?://(www[0-9]?[.]|m[.]|beta[.])?', ''), r':(80|443)/', '/'),
      r'[?&](utm_[a-z]+|home|mtc|icid|d_str)=[^&]*', ''), r'[/?&]+$', '') AS akey,
    REGEXP_EXTRACT(url, r'^https?://[^/]+(/[^?#]*)') AS path
  FROM `{extract_table}` e
),
in_city AS (
  SELECT DISTINCT a.rid, a.city
  FROM a JOIN cities c USING (city), UNNEST(SPLIT(a.V2Locations, ';')) AS l
  WHERE SPLIT(l, '#')[SAFE_OFFSET(0)] IN ('3', '4')
    AND ST_DISTANCE(
      ST_GEOGPOINT(SAFE_CAST(SPLIT(l, '#')[SAFE_OFFSET(6)] AS FLOAT64),
                   SAFE_CAST(SPLIT(l, '#')[SAFE_OFFSET(5)] AS FLOAT64)),
      ST_GEOGPOINT(c.lon, c.lat)) <= c.r_km * 1000
),
f AS (
  SELECT a.* FROM a JOIN in_city USING (rid, city)
  WHERE a.path IS NOT NULL AND a.path != '/'
    AND NOT REGEXP_CONTAINS(LOWER(a.path), r'{NON_ARTICLE}')
),
d AS (
  SELECT * EXCEPT(rn) FROM (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY city, akey ORDER BY pdate, url) AS rn FROM f)
  WHERE rn = 1
)
SELECT city, outlet, month, pdate, url, akey,
  FARM_FINGERPRINT(CONCAT({_q(seed + "|")}, akey)) AS rnd,
  SAFE_CAST(SPLIT(V2Tone, ',')[SAFE_OFFSET(0)] AS FLOAT64) AS gdelt_tone,
  IFNULL(REGEXP_EXTRACT(TranslationInfo, r'srclc:([a-z]+)'), 'eng') AS lang,
  (SELECT STRING_AGG(theme, ';' ORDER BY off) FROM (
     SELECT SPLIT(t, ',')[OFFSET(0)] AS theme,
       MIN(IFNULL(SAFE_CAST(SPLIT(t, ',')[SAFE_OFFSET(1)] AS INT64), 999999)) AS off
     FROM UNNEST(SPLIT(V2Themes, ';')) AS t WHERE t != '' GROUP BY 1 ORDER BY off LIMIT 40)
  ) AS themes40
FROM d"""


def sample_sql(*, articles_table: str, caps: dict[str, int]) -> str:
    """A seeded draw per outlet per month: the ``cap`` items with the lowest ``rnd``.

    caps: city id -> items per outlet per month.
    """
    case = " ".join(f"WHEN {_q(c)} THEN {int(n)}" for c, n in sorted(caps.items()))
    return f"""
SELECT * FROM (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY city, outlet, month ORDER BY rnd) AS rk
  FROM `{articles_table}`)
WHERE rk <= CASE city {case} END"""


def monthly_counts_sql(*, extract_table: str, articles_table: str) -> str:
    """Items per city, outlet and month: as pulled, and after the city filter and cleaning."""
    return f"""
SELECT city, outlet, month, n_pulled, IFNULL(n_after_filter, 0) AS n_after_filter
FROM (SELECT city, outlet, month, COUNT(*) AS n_pulled FROM `{extract_table}` GROUP BY 1, 2, 3)
LEFT JOIN (SELECT city, outlet, month, COUNT(*) AS n_after_filter
           FROM `{articles_table}` GROUP BY 1, 2, 3) USING (city, outlet, month)"""
