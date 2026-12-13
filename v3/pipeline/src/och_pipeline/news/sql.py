"""SQL for the GDELT pulls. Pure string builders, so they can be tested without a network.

Every query on the partitioned GDELT table filters on ``_PARTITIONTIME`` (BRIEF.md rule 4);
``och_pipeline.bq.run`` refuses one that does not. The study's ``src/gdelt_extract.py`` and
``src/gdelt_build.py`` are the pattern.

Steps, each one query:

1. ``discovery_sql``: one scan of host, record id and locations for the window. For every
   item that names a city-level place (GDELT location types 3 and 4), the place is matched
   to the nearest gazetteer city within that city's radius and inside the city's own
   first-level area. Writes per host and month: items naming any city, and items naming each
   matched city; per host, items naming each country; per city, its first-level area. This
   is what panels are chosen from.
2. ``extract_sql``: the panel outlets' items for the window, with the columns labeling needs.
3. ``articles_sql``: city filter, cleaning and duplicate removal, with a seeded random key.
4. ``sample_sql``: a seeded draw per outlet per month.
5. ``monthly_counts_sql``: items per outlet and month before and after the filter.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence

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


# A host's registrable domain, so "orientaldaily.on.cc" and "hk.on.cc" are one outlet and
# "news.bbc.co.uk" is "bbc.co.uk". The same pattern is in panels.domain (tested to agree).
DOMAIN_RE = r"([a-z0-9-]+[.](?:(?:co|com|net|org|gov|edu|ac|or|ne|go|gob)[.][a-z]{2}|[a-z0-9-]+))$"


def domain_expr(col: str) -> str:
    return f"IFNULL(REGEXP_EXTRACT(LOWER({col}), r'{DOMAIN_RE}'), LOWER({col}))"


def cities_literal(
    cities: Iterable[tuple[City, float]],
    *,
    areas: Mapping[str, str] | None = None,
    country_level: Mapping[str, str] | None = None,
) -> str:
    """Cities as a table. With ``areas`` (city -> GDELT ADM1 code) and ``country_level``
    (city -> GDELT country code) it also carries the columns ``articles_sql`` filters on."""
    if areas is None and country_level is None:
        rows = ",\n    ".join(f"({_q(c.id)}, {c.lat:.5f}, {c.lon:.5f}, {r:.1f})" for c, r in cities)
        return (
            "SELECT * FROM UNNEST(ARRAY<STRUCT<city STRING, lat FLOAT64, lon FLOAT64, "
            f"r_km FLOAT64>>[\n    {rows}])"
        )
    areas, country_level = areas or {}, country_level or {}
    rows = ",\n    ".join(
        f"({_q(c.id)}, {c.lat:.5f}, {c.lon:.5f}, {r:.1f}, {_q(areas.get(c.id, ''))}, "
        f"{_q(country_level.get(c.id, ''))})"
        for c, r in cities
    )
    return (
        "SELECT * FROM UNNEST(ARRAY<STRUCT<city STRING, lat FLOAT64, lon FLOAT64, r_km FLOAT64, "
        f"adm1 STRING, cc STRING>>[\n    {rows}])"
    )


def _country_literal(country_level: Mapping[str, str]) -> str:
    rows = ", ".join(f"({_q(code)}, {_q(city)})" for city, code in sorted(country_level.items()))
    return f"SELECT * FROM UNNEST(ARRAY<STRUCT<code STRING, city STRING>>[{rows}])"


def discovery_sql(
    *,
    gdelt_table: str,
    cities: Sequence[tuple[City, float]],
    first_month: str,
    last_month: str,
    location_types: Sequence[int] = (3, 4),
    grid_degrees: float = 1,
    min_items_per_pair: int = 200,
    country_level: Mapping[str, str] | None = None,
    top_countries: int = 20,
) -> str:
    """One scan; rows of five kinds (columns kind, host, city, key, month, n_items):

    - ``pair``: items of a host in a month that name a place matched to the city. A place
      matches the nearest city within that city's radius, and only if the place lies in the
      city's own first-level area (GDELT ADM1, such as New York State), so Newark is not New
      York. For the cities in ``country_level`` (city-states), GDELT's country-level entry
      (type 1, such as "Hong Kong") also counts.
    - ``any``: items of a host in a month that name any city (city ``*``).
    - ``country``: items of a host over the window that name a place in a country (``key`` is
      GDELT's country code; ``*`` is items naming any place). Top ``top_countries`` per host.
    - ``area``: the city's first-level area (``key``), the most common one among its places.

    A host-city pair is kept only when it has ``min_items_per_pair`` items in the window, and
    ``any`` and ``country`` rows only for hosts with a kept pair. Hosts are registrable
    domains (``domain_expr``).
    """
    types = ", ".join(_q(str(t)) for t in location_types)
    g = float(grid_degrees)
    country_level = dict(country_level or {})
    codes = ", ".join(_q(x) for x in sorted(set(country_level.values()))) or "''"
    return f"""
WITH cities AS (
  {cities_literal(cities)}
),
country_cities AS (
  {_country_literal(country_level)}
),
city_cells AS (  -- each city listed in its own grid cell and the eight around it
  SELECT city, lat, lon, r_km,
    CAST(FLOOR(lat / {g}) AS INT64) + dy AS cy, CAST(FLOOR(lon / {g}) AS INT64) + dx AS cx
  FROM cities, UNNEST([-1, 0, 1]) AS dy, UNNEST([-1, 0, 1]) AS dx
),
docs AS (
  SELECT FORMAT_TIMESTAMP('%Y-%m', _PARTITIONTIME) AS month,
    {domain_expr("SourceCommonName")} AS host, GKGRECORDID AS rid, V2Locations
  FROM `{gdelt_table}`
  WHERE {partition_filter(first_month, last_month)}
    AND V2Locations IS NOT NULL AND SourceCommonName IS NOT NULL
),
locs AS (
  SELECT month, host, rid, SPLIT(l, '#') AS f
  FROM docs, UNNEST(SPLIT(V2Locations, ';')) AS l
  WHERE l != ''
),
places AS (  -- distinct places in each item
  SELECT DISTINCT month, host, rid,
    f[SAFE_OFFSET(0)] AS ltype, f[SAFE_OFFSET(2)] AS cc, f[SAFE_OFFSET(3)] AS adm1,
    CONCAT(f[SAFE_OFFSET(5)], '#', f[SAFE_OFFSET(6)]) AS pkey,
    SAFE_CAST(f[SAFE_OFFSET(5)] AS FLOAT64) AS plat,
    SAFE_CAST(f[SAFE_OFFSET(6)] AS FLOAT64) AS plon
  FROM locs
),
near AS (  -- each city-level place to its nearest city within that city's radius
  SELECT p.month, p.host, p.rid, p.adm1, c.city
  FROM places p JOIN city_cells c
    ON c.cy = CAST(FLOOR(p.plat / {g}) AS INT64) AND c.cx = CAST(FLOOR(p.plon / {g}) AS INT64)
  WHERE p.ltype IN ({types}) AND p.plat IS NOT NULL AND p.plon IS NOT NULL
    AND ST_DISTANCE(ST_GEOGPOINT(p.plon, p.plat), ST_GEOGPOINT(c.lon, c.lat)) <= c.r_km * 1000
  QUALIFY ROW_NUMBER() OVER (
    PARTITION BY p.rid, p.pkey
    ORDER BY ST_DISTANCE(ST_GEOGPOINT(p.plon, p.plat), ST_GEOGPOINT(c.lon, c.lat)), c.city) = 1
),
city_area AS (  -- the city's own first-level area: the most common one among its places
  SELECT city, adm1, n FROM (
    SELECT city, adm1, COUNT(*) AS n FROM near WHERE IFNULL(adm1, '') != '' GROUP BY 1, 2)
  QUALIFY ROW_NUMBER() OVER (PARTITION BY city ORDER BY n DESC, adm1) = 1
),
item_city AS (
  SELECT DISTINCT month, host, rid, city FROM (
    SELECT n.month, n.host, n.rid, n.city FROM near n JOIN city_area a USING (city)
    WHERE n.adm1 = a.adm1 OR n.adm1 = LEFT(a.adm1, 2)  -- GDELT gives the country code alone
    UNION ALL                                           -- when it has no first-level area
    SELECT p.month, p.host, p.rid, k.city FROM places p JOIN country_cities k ON p.cc = k.code
    WHERE p.ltype = '1')
),
pair_counts AS (
  SELECT host, city, month, COUNT(*) AS n_items FROM item_city GROUP BY 1, 2, 3
),
kept AS (
  SELECT host, city FROM pair_counts GROUP BY 1, 2 HAVING SUM(n_items) >= {int(min_items_per_pair)}
),
kept_hosts AS (SELECT DISTINCT host FROM kept),
any_city AS (
  SELECT host, month, COUNT(DISTINCT rid) AS n_items FROM places
  WHERE ltype IN ({types}) OR (ltype = '1' AND cc IN ({codes}))
  GROUP BY 1, 2
),
host_country AS (
  SELECT host, cc, n FROM (
    SELECT host, cc, COUNT(DISTINCT rid) AS n FROM places JOIN kept_hosts USING (host)
    WHERE IFNULL(cc, '') != '' GROUP BY 1, 2)
  QUALIFY ROW_NUMBER() OVER (PARTITION BY host ORDER BY n DESC, cc) <= {int(top_countries)}
),
host_any AS (
  SELECT host, COUNT(DISTINCT rid) AS n FROM places JOIN kept_hosts USING (host) GROUP BY 1
)
SELECT 'pair' AS kind, p.host, p.city, '' AS key, p.month, p.n_items
FROM pair_counts p JOIN kept USING (host, city)
UNION ALL
SELECT 'any', a.host, '*', '', a.month, a.n_items FROM any_city a JOIN kept_hosts USING (host)
UNION ALL
SELECT 'country', host, '', cc, '', n FROM host_country
UNION ALL
SELECT 'country', host, '', '*', '', n FROM host_any
UNION ALL
SELECT 'area', '', city, adm1, '', n FROM city_area"""


def extract_sql(
    *, gdelt_table: str, panels: dict[str, list[dict]], first_month: str, last_month: str
) -> str:
    """Every panel outlet's items in the window, one row per item and city panel.

    panels: city id -> outlets ``{id, host, url_regex?}``. ``host`` is GDELT's
    SourceCommonName, as in discovery. Outlet ids are unique per city. A host in two
    cities' panels gives one row per city; each city's own filter decides later.
    """
    rows = []
    for city, outs in sorted(panels.items()):
        for o in outs:
            rows.append(
                f"({_q(city)}, {_q(o['id'])}, {_q(o['host'])}, {_q(o.get('url_regex') or '')})"
            )
    hosts = ", ".join(_q(h) for h in sorted({o["host"] for outs in panels.values() for o in outs}))
    return f"""
WITH panel AS (
  SELECT * FROM UNNEST(ARRAY<STRUCT<city STRING, outlet STRING, host STRING, url_regex STRING>>[
    {("," + chr(10) + "    ").join(rows)}])
),
g AS (
  SELECT DATE(_PARTITIONTIME) AS pdate, FORMAT_TIMESTAMP('%Y-%m', _PARTITIONTIME) AS month,
    GKGRECORDID AS rid, {domain_expr("SourceCommonName")} AS host, DocumentIdentifier AS url,
    V2Locations, V2Themes, V2Tone, TranslationInfo
  FROM `{gdelt_table}`
  WHERE {partition_filter(first_month, last_month)}
    AND {domain_expr("SourceCommonName")} IN ({hosts})
)
SELECT p.city, p.outlet, g.*
FROM g JOIN panel p USING (host)
WHERE p.url_regex = '' OR REGEXP_CONTAINS(g.url, p.url_regex)"""


def articles_sql(
    *,
    extract_table: str,
    cities: Sequence[tuple[City, float]],
    seed: str,
    areas: Mapping[str, str] | None = None,
    country_level: Mapping[str, str] | None = None,
    location_types: Sequence[int] = (3, 4),
) -> str:
    """City filter, cleaning and duplicate removal.

    An item stays when it names a city-level place within its city's radius and inside the
    city's first-level area (``areas``, from discovery), or for a city-state GDELT's
    country-level entry for it; its address looks like an article; and it is the first time
    GDELT saw that address for the city. ``rnd`` is a seeded hash of the cleaned address,
    so every draw is repeatable.
    """
    types = ", ".join(_q(str(t)) for t in location_types)
    lit = cities_literal(cities, areas=areas or {}, country_level=country_level or {})
    return f"""
WITH cities AS (
  {lit}
),
a AS (
  SELECT e.*,
    REGEXP_REPLACE(REGEXP_REPLACE(REGEXP_REPLACE(REGEXP_REPLACE(LOWER(url),
      r'^https?://(www[0-9]?[.]|m[.]|beta[.])?', ''), r':(80|443)/', '/'),
      r'[?&](utm_[a-z]+|home|mtc|icid|d_str)=[^&]*', ''), r'[/?&]+$', '') AS akey,
    REGEXP_EXTRACT(url, r'^https?://[^/]+(/[^?#]*)') AS path
  FROM `{extract_table}` e
),
al AS (
  SELECT a.rid, a.city, SPLIT(l, '#') AS x
  FROM a, UNNEST(SPLIT(a.V2Locations, ';')) AS l
),
in_city AS (
  SELECT DISTINCT al.rid, al.city
  FROM al JOIN cities c USING (city)
  WHERE (x[SAFE_OFFSET(0)] IN ({types})
      AND (c.adm1 = '' OR x[SAFE_OFFSET(3)] IN (c.adm1, LEFT(c.adm1, 2)))
      AND ST_DISTANCE(
        ST_GEOGPOINT(SAFE_CAST(x[SAFE_OFFSET(6)] AS FLOAT64),
                     SAFE_CAST(x[SAFE_OFFSET(5)] AS FLOAT64)),
        ST_GEOGPOINT(c.lon, c.lat)) <= c.r_km * 1000)
    OR (x[SAFE_OFFSET(0)] = '1' AND c.cc != '' AND x[SAFE_OFFSET(2)] = c.cc)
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


# The cleaned address, as ``articles_sql`` writes it (a test checks the two stay the same).
AKEY_EXPR = r"""REGEXP_REPLACE(REGEXP_REPLACE(REGEXP_REPLACE(REGEXP_REPLACE(LOWER(url),
      r'^https?://(www[0-9]?[.]|m[.]|beta[.])?', ''), r':(80|443)/', '/'),
      r'[?&](utm_[a-z]+|home|mtc|icid|d_str)=[^&]*', ''), r'[/?&]+$', '')"""


def recall_sql(
    *,
    extract_table: str,
    articles_table: str,
    local: Mapping[str, Sequence[str]],
    per_city: int,
    seed: str,
) -> str:
    """The Jev pilot's recall draw: articles of each city's local outlets (``local``: city id
    -> outlet ids) in the pull that the city filter did not keep, cleaned as ``articles_sql``
    cleans them (article-shaped address, first record per cleaned address), and ``per_city``
    of them a city in a seeded order. Reads only tables this project wrote."""
    pairs = [(c, o) for c, outs in sorted(local.items()) for o in sorted(outs)]
    if not pairs:
        raise ValueError("no local outlets to draw from")
    rows = ", ".join(f"({_q(c)}, {_q(o)})" for c, o in pairs)
    cities = ", ".join(_q(c) for c in sorted({c for c, _ in pairs}))
    return f"""
WITH loc AS (
  SELECT * FROM UNNEST(ARRAY<STRUCT<city STRING, outlet STRING>>[{rows}])
),
e AS (
  SELECT e.city, e.outlet, e.month, e.pdate, e.url, e.TranslationInfo,
    {AKEY_EXPR} AS akey,
    REGEXP_EXTRACT(url, r'^https?://[^/]+(/[^?#]*)') AS path
  FROM `{extract_table}` e JOIN loc USING (city, outlet)
),
f AS (
  SELECT * FROM e
  WHERE path IS NOT NULL AND path != '/' AND NOT REGEXP_CONTAINS(LOWER(path), r'{NON_ARTICLE}')
),
d AS (
  SELECT * EXCEPT(rn) FROM (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY city, akey ORDER BY pdate, url) AS rn FROM f)
  WHERE rn = 1
),
kept AS (SELECT DISTINCT city, akey FROM `{articles_table}` WHERE city IN ({cities})),
n AS (
  SELECT d.* FROM d LEFT JOIN kept k USING (city, akey) WHERE k.akey IS NULL
)
SELECT city, outlet, month, CAST(pdate AS STRING) AS pdate, url, akey, lang FROM (
  SELECT city, outlet, month, pdate, url, akey,
    IFNULL(REGEXP_EXTRACT(TranslationInfo, r'srclc:([a-z]+)'), 'eng') AS lang,
    ROW_NUMBER() OVER (PARTITION BY city
      ORDER BY FARM_FINGERPRINT(CONCAT({_q(seed + "|R|")}, city, '|', akey))) AS rk
  FROM n)
WHERE rk <= {int(per_city)}"""
