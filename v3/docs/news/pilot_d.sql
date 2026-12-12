-- The five BigQuery statements the location-rule pilot ran (DECISIONS.md, News, 2026-12-12),
-- exactly as run through the cloud BigQuery connector, in order. Each statement's SHA-256 is the
-- one BigQuery recorded for that job (INFORMATION_SCHEMA.JOBS_BY_USER, region US), and
-- tests/test_news_pilot.py checks it, and checks that the city and cap arrays follow from the
-- committed gazetteer, inputs/news/city_areas.json and inputs/news/panels.json.
-- Billed bytes per job are in logs/bigquery_costs.csv. Do not rerun: the tables exist.
-- Rules: D1 keeps an item when its first city-level mention by offset is in the city. D2 keeps it
-- when it has at least two in-city mentions and they are at least half of its city-level mentions.
-- One GDELT record per address: the earliest by date, then record id.

-- statement: flags_test | job job_U4a9iMNqaI-FfedpTa0IIjy1wf2Y | created 2026-12-12T17:40:58Z | billed bytes 1909456896 | sha256 6dc4752eb7c1aa71cc3cff03cec6be99a61ecf19095b2dda2973a2380eac352b
-- D1/D2 flags for every sampled test-city item
CREATE OR REPLACE TABLE `ourcityhealth.och_v3_news.pilot_d_flags_test` AS
WITH cities AS (
  SELECT * FROM UNNEST(ARRAY<STRUCT<city STRING, lat FLOAT64, lon FLOAT64, r_km FLOAT64, adm1 STRING, cc STRING>>[
    ('london', 51.50853, -0.12574, 33.9, 'UKH9', ''),
    ('new-york', 40.71427, -74.00597, 33.7, 'USNY', ''),
    ('hong-kong', 22.27832, 114.17469, 31.9, 'HK00', 'HK')])
),
s AS (SELECT city, akey, url FROM `ourcityhealth.och_v3_news.sample_test`),
e AS (
  SELECT city, url, pdate, rid, V2Locations FROM `ourcityhealth.och_v3_news.extract_test`
  WHERE STRUCT(city, url) IN (SELECT AS STRUCT city, url FROM s)
),
m AS (
  SELECT e.city, e.url, e.pdate, e.rid, SPLIT(l, '#') AS x
  FROM e, UNNEST(SPLIT(e.V2Locations, ';')) AS l WHERE l != ''
),
mm AS (
  SELECT m.city, m.url, m.pdate, m.rid,
    SAFE_CAST(x[SAFE_OFFSET(8)] AS INT64) AS off,
    (x[SAFE_OFFSET(0)] IN ('3', '4')
      AND (c.adm1 = '' OR x[SAFE_OFFSET(3)] IN (c.adm1, LEFT(c.adm1, 2)))
      AND ST_DISTANCE(ST_GEOGPOINT(SAFE_CAST(x[SAFE_OFFSET(6)] AS FLOAT64), SAFE_CAST(x[SAFE_OFFSET(5)] AS FLOAT64)),
                      ST_GEOGPOINT(c.lon, c.lat)) <= c.r_km * 1000)
    OR (x[SAFE_OFFSET(0)] = '1' AND c.cc != '' AND x[SAFE_OFFSET(2)] = c.cc) AS in_city
  FROM m JOIN cities c USING (city)
  WHERE x[SAFE_OFFSET(0)] IN ('3', '4') OR (x[SAFE_OFFSET(0)] = '1' AND x[SAFE_OFFSET(2)] IN ('HK', 'MC', 'SN'))
),
per_rid AS (
  SELECT city, url, pdate, rid,
    COUNT(*) AS n_city_level,
    COUNTIF(in_city) AS n_in_city,
    ARRAY_AGG(in_city ORDER BY IFNULL(off, 2147483647), in_city DESC LIMIT 1)[OFFSET(0)] AS first_in_city
  FROM mm GROUP BY 1, 2, 3, 4
),
one AS (
  SELECT * FROM per_rid
  QUALIFY ROW_NUMBER() OVER (PARTITION BY city, url ORDER BY pdate, rid) = 1
)
SELECT s.city, s.akey,
  IFNULL(o.n_city_level, 0) AS n_city_level, IFNULL(o.n_in_city, 0) AS n_in_city,
  IFNULL(o.first_in_city, FALSE) AS d1,
  IFNULL(o.n_in_city >= 2 AND o.n_in_city * 2 >= o.n_city_level, FALSE) AS d2,
  o.city IS NULL AS no_match
FROM s LEFT JOIN one o USING (city, url);

-- statement: check_test | job a9tpKWetjGo1EhNsXmOSQIkTT2br!1a26b581d9b | created 2026-12-12T17:41:06Z | billed bytes 10485760 | sha256 2e48a548919f49cd48dc78d1bb8513884595582180ec8c9e4571e8e328e5b53f
-- check of the test-city flag table
SELECT city, COUNT(*) n, COUNTIF(no_match) no_match, ROUND(AVG(CAST(d1 AS INT64)),3) d1, ROUND(AVG(CAST(d2 AS INT64)),3) d2, ROUND(AVG(CAST(n_in_city>0 AS INT64)),3) any_in_city, ROUND(AVG(n_city_level),1) avg_levels FROM `ourcityhealth.och_v3_news.pilot_d_flags_test` GROUP BY 1;

-- statement: flags_all | job job_1z2VAfHuzTaTl1WWuwnDkUNfIAi- | created 2026-12-12T17:42:56Z | billed bytes 122176929792 | sha256 8adccf669876318caea30d29c7c306d7c2d716e7d66119dcbb363a3b516bcef1
-- D1/D2 flags for every sampled all-cities item
CREATE OR REPLACE TABLE `ourcityhealth.och_v3_news.pilot_d_flags_all` AS
WITH cities AS (
  SELECT * FROM UNNEST(ARRAY<STRUCT<city STRING, lat FLOAT64, lon FLOAT64, r_km FLOAT64, adm1 STRING, cc STRING>>[
('shanghai', 31.22222, 121.45806, 40.0, 'CH23', ''),('beijing', 39.90750, 116.39723, 40.0, 'CH22', ''),('guangzhou', 23.11667, 113.25000, 40.0, 'CH30', ''),('lagos', 6.45407, 3.39467, 40.0, 'NI05', ''),('istanbul', 41.01384, 28.94966, 40.0, 'TU34', ''),('mumbai', 19.07283, 72.88261, 38.5, 'IN16', ''),('sao-paulo', -23.54750, -46.63611, 38.2, 'BR27', ''),('mexico-city', 19.42847, -99.12766, 38.1, 'MX09', ''),('delhi', 28.65195, 77.23149, 36.4, 'IN07', ''),('moscow', 55.75222, 37.61556, 35.8, 'RS48', ''),('dhaka', 23.71040, 90.40744, 35.7, 'BG81', ''),('seoul', 37.56600, 126.97840, 35.7, 'KS11', ''),('cairo', 30.06263, 31.24967, 34.8, 'EG11', ''),('hangzhou', 30.29365, 120.16142, 34.3, 'CH02', ''),('london', 51.50853, -0.12574, 33.9, 'UKH9', ''),('new-york', 40.71427, -74.00597, 33.7, 'USNY', ''),('jakarta', -6.21462, 106.84513, 33.4, 'ID04', ''),('bengaluru', 12.97194, 77.59369, 33.2, 'IN19', ''),('tokyo', 35.68950, 139.69171, 33.1, 'JA40', ''),('hanoi', 21.02450, 105.84117, 32.7, 'VM44', ''),('taipei', 25.04776, 121.53185, 32.4, 'TW03', ''),('lima', -12.04318, -77.02824, 32.3, 'PE15', ''),('bogota', 4.60971, -74.08175, 32.2, 'CO33', ''),('hong-kong', 22.27832, 114.17469, 31.9, 'HK00', 'HK'),('baghdad', 33.34058, 44.40088, 31.5, 'IZ07', ''),('tehran', 35.69439, 51.42151, 31.4, 'IR26', ''),('hyderabad-in', 17.38405, 78.45636, 30.9, 'IN02', ''),('abidjan', 5.35444, -4.00167, 30.1, 'IV82', ''),('singapore', 1.28967, 103.85007, 29.0, 'SN00', 'SN'),('johannesburg', -26.20227, 28.04363, 29.0, 'SF06', ''),('saint-petersburg', 59.93863, 30.31413, 28.5, 'RS66', ''),('alexandria', 31.20176, 29.91582, 28.4, 'EG06', ''),('sydney', -33.86785, 151.20732, 28.3, 'AS02', ''),('bangkok', 13.75398, 100.50144, 28.1, 'TH40', ''),('melbourne', -37.81400, 144.96332, 27.7, 'AS07', ''),('cape-town', -33.92584, 18.42322, 27.4, 'SF11', ''),('chennai', 13.08784, 80.27847, 27.3, 'IN25', ''),('kabul', 34.52813, 69.17233, 26.8, 'AF13', ''),('riyadh', 24.68773, 46.72185, 26.4, 'SA10', ''),('los-angeles', 34.05223, -118.24368, 25.8, 'USCA', ''),('berlin', 52.52437, 13.41053, 24.8, 'GM16', ''),('madrid', 40.41650, -3.70256, 24.4, 'SP29', ''),('casablanca', 33.58831, -7.61138, 24.2, 'MO45', ''),('changsha', 28.19874, 112.97087, 24.1, 'CH11', ''),('caracas', 10.48801, -66.87919, 23.9, 'VE25', ''),('kyiv', 50.45466, 30.52380, 23.4, 'UP00', ''),('nairobi', -1.28333, 36.81667, 23.3, 'KE05', ''),('guayaquil', -2.19616, -79.88621, 23.2, 'EC10', ''),('salvador', -12.97563, -38.49096, 23.2, 'BR05', ''),('chicago', 41.85003, -87.65005, 23.1, 'USIL', ''),('toronto', 43.70011, -79.41630, 22.9, 'CA08', ''),('mogadishu', 2.03711, 45.34375, 22.9, 'SO02', ''),('izmir', 38.41273, 27.13838, 22.7, 'TU35', ''),('dakar', 14.69370, -17.44406, 22.6, 'SG01', ''),('rome', 41.89193, 12.51133, 22.2, 'IT07', ''),('houston', 29.76328, -95.36327, 22.1, 'USTX', ''),('brasilia', -15.77972, -47.92972, 21.9, 'BR07', ''),('perth', -31.95224, 115.86140, 21.8, 'AS08', ''),('havana', 23.13302, -82.38304, 21.8, 'CU02', ''),('paris', 48.85341, 2.34880, 21.7, 'FR00', ''),('la-paz', -16.50000, -68.15000, 21.3, 'BL04', ''),('tashkent', 41.26465, 69.21627, 21.3, 'UZ13', ''),('algiers', 36.73225, 3.08746, 21.3, 'AG01', ''),('almaty', 43.25000, 76.91667, 21.2, 'KZ02', ''),('khartoum', 15.55177, 32.53241, 21.2, 'SU29', ''),('accra', 5.55602, -0.19690, 21.2, 'GH01', ''),('curitiba', -25.42778, -49.27306, 21.2, 'BR18', ''),('tijuana', 32.50270, -117.00371, 21.1, 'MX02', ''),('beirut', 33.89332, 35.50157, 21.1, 'LE04', ''),('bucharest', 44.43225, 26.10626, 21.0, 'RO10', ''),('conakry', 9.53795, -13.67729, 20.6, 'GV04', ''),('montreal', 45.50884, -73.58781, 20.6, 'CA10', ''),('minsk', 53.90000, 27.56667, 20.6, 'BO00', ''),('budapest', 47.49835, 19.04045, 20.6, 'HU05', ''),('warsaw', 52.22977, 21.01178, 20.4, 'PL67', ''),('puebla', 19.03793, -98.20346, 20.4, 'MX21', ''),('vienna', 48.20849, 16.37208, 20.4, 'AU09', ''),('recife', -8.05389, -34.88111, 20.3, 'BR30', ''),('ecatepec-de-morelos', 19.60492, -99.06064, 20.3, 'MX15', ''),('barcelona-es', 41.38879, 2.15899, 20.2, 'SP56', ''),('valencia-ve', 10.16202, -68.00765, 20.2, 'VE07', ''),('novosibirsk', 55.04150, 82.93460, 20.2, 'RS53', ''),('phoenix', 33.44838, -112.07404, 20.1, 'USAZ', ''),('fukuoka', 33.60000, 130.41667, 20.1, 'JA07', ''),('manila', 14.60420, 120.98220, 20.1, 'RPD9', ''),('santiago-de-queretaro', 20.58806, -100.38806, 20.1, 'MX22', ''),('philadelphia', 39.95238, -75.16362, 20.0, 'USPA', ''),('harare', -17.82772, 31.05337, 19.9, 'ZI04', ''),('stockholm', 59.32938, 18.06871, 19.8, 'SW26', ''),('ciudad-juarez', 31.72024, -106.46084, 19.8, 'MX15', ''),('yekaterinburg', 56.85190, 60.61220, 19.8, 'RS71', ''),('kuala-lumpur', 3.14120, 101.68653, 19.6, 'MY14', ''),('kathmandu', 27.70169, 85.32060, 19.6, 'NP01', ''),('san-antonio', 29.42412, -98.49363, 19.6, 'USTX', ''),('kharkiv', 49.98081, 36.25272, 19.6, 'UP07', ''),('san-diego', 32.71571, -117.16472, 19.4, 'USCA', ''),('konya', 37.87135, 32.48464, 19.4, 'TU71', ''),('milan', 45.46427, 9.18951, 19.4, 'IT09', ''),('kampala', 0.31628, 32.58219, 19.3, 'UG37', ''),('cordoba', -31.41350, -64.18105, 19.2, 'AR05', ''),('dallas', 32.78306, -96.80667, 19.1, 'USTX', ''),('yaounde', 3.86667, 11.51667, 19.1, 'CM11', ''),('bamako', 12.65000, -8.00000, 19.1, 'ML01', ''),('sharjah', 25.33737, 55.41206, 19.0, 'AE03', ''),('belgrade', 44.80401, 20.46513, 19.0, 'RB00', ''),('munich', 48.13743, 11.57549, 19.0, 'GM02', ''),('abuja', 9.05785, 7.49508, 18.9, 'NI11', ''),('omsk', 54.99244, 73.36859, 18.7, 'RS54', ''),('prague', 50.08804, 14.42076, 18.6, 'EZ52', ''),('samara', 53.20007, 50.15000, 18.6, 'RS65', ''),('copenhagen', 55.67594, 12.56553, 18.6, 'DA05', ''),('sofia', 42.69751, 23.32415, 18.6, 'BU42', ''),('birmingham', 52.48142, -1.89983, 18.6, 'UK00', ''),('baku', 40.37767, 49.89201, 18.5, 'AJ09', ''),('yerevan', 40.18111, 44.51361, 18.4, 'AM11', ''),('tbilisi', 41.69411, 44.83368, 18.2, 'GG00', ''),('maceio', -9.66583, -35.73528, 18.1, 'BR02', ''),('dublin', 53.33306, -6.24889, 18.1, 'EI07', ''),('brussels', 50.85045, 4.34878, 18.1, 'BE11', ''),('volgograd', 48.71939, 44.50183, 18.1, 'RS84', ''),('jerusalem', 31.76904, 35.21633, 17.9, 'IS00', ''),('monrovia', 6.30054, -10.79690, 17.8, 'LI14', ''),('austin', 30.26715, -97.74306, 17.7, 'USTX', ''),('sao-luis', -2.52972, -44.30278, 17.7, 'BR13', ''),('columbus', 39.96118, -82.99879, 17.6, 'USOH', ''),('bishkek', 42.87000, 74.59000, 17.6, 'KG01', ''),('indianapolis', 39.76838, -86.15804, 17.5, 'USIN', ''),('san-francisco', 37.77493, -122.41942, 17.4, 'USCA', ''),('tegucigalpa', 14.08180, -87.20681, 17.4, 'HO08', ''),('joao-pessoa', -7.11500, -34.86306, 17.2, 'BR17', ''),('ottawa', 45.41117, -75.69812, 17.2, 'CA08', ''),('thiruvananthapuram', 8.48550, 76.94924, 17.1, 'IN13', ''),('niamey', 13.51366, 2.10980, 17.0, 'NG08', ''),('tyumen', 57.15222, 65.52722, 17.0, 'RS78', ''),('winnipeg', 49.88440, -97.14704, 16.9, 'CA03', ''),('riga', 56.94600, 24.10589, 16.9, 'LG25', ''),('amsterdam', 52.37403, 4.88969, 16.9, 'NL07', ''),('seattle', 47.60621, -122.33207, 16.9, 'USWA', ''),('lviv', 49.83826, 24.02324, 16.8, 'UP15', ''),('denver', 39.73915, -104.98470, 16.8, 'USCO', ''),('saltillo', 25.42321, -101.00530, 16.7, 'MX07', ''),('sarajevo', 43.84864, 18.35644, 16.7, 'BK01', ''),('tunis', 36.81897, 10.16579, 16.7, 'TS26', ''),('washington', 38.89511, -77.03637, 16.6, 'USDC', ''),('nashville', 36.16589, -86.78444, 16.6, 'USTN', ''),('oklahoma-city', 35.46756, -97.51643, 16.6, 'USOK', ''),('detroit', 42.33143, -83.04575, 16.6, 'USMI', ''),('boston', 42.35843, -71.05977, 16.6, 'USMA', ''),('athens', 37.98376, 23.72784, 16.5, 'GR35', ''),('zagreb', 45.81444, 15.97798, 16.5, 'HR21', ''),('nouakchott', 18.08581, -15.97850, 16.5, 'MR06', ''),('helsinki', 60.16952, 24.93545, 16.5, 'FI13', ''),('portland', 45.52345, -122.67621, 16.5, 'USOR', ''),('macau', 22.20056, 113.54611, 16.4, 'MC00', 'MC'),('palermo', 38.11660, 13.36360, 16.4, 'IT15', ''),('colombo', 6.93548, 79.84868, 16.4, 'CE36', ''),('lilongwe', -13.96692, 33.78725, 16.4, 'MI11', ''),('chisinau', 47.00556, 28.85750, 16.4, 'MD57', ''),('las-vegas', 36.17497, -115.13722, 16.3, 'USNV', ''),('cuiaba', -15.59611, -56.09667, 16.3, 'BR14', ''),('islamabad', 33.72148, 73.04329, 16.2, 'PK08', ''),('milwaukee', 43.03890, -87.90647, 16.2, 'USWI', ''),('vancouver', 49.24966, -123.11934, 16.2, 'CA02', ''),('leipzig', 51.30147, 12.32322, 16.2, 'GM13', ''),('mar-del-plata', -38.00042, -57.55620, 16.2, 'AR01', ''),('genoa', 44.40478, 8.94439, 16.1, 'IT08', ''),('oslo', 59.91273, 10.74609, 16.1, 'NO12', ''),('libreville', 0.39241, 9.45356, 16.1, 'GB01', ''),('san-miguel-de-tucuman', -26.82414, -65.22260, 15.9, 'AR24', ''),('vilnius', 54.68916, 25.27980, 15.9, 'LH65', ''),('lisbon', 38.71667, -9.13333, 15.8, 'PO14', ''),('hannover', 52.37052, 9.73322, 15.7, 'GM06', '')])
),
s AS (SELECT city, akey, url FROM `ourcityhealth.och_v3_news.sample_all`),
e AS (
  SELECT city, url, pdate, rid, V2Locations FROM `ourcityhealth.och_v3_news.extract_all`
  WHERE STRUCT(city, url) IN (SELECT AS STRUCT city, url FROM s)
),
m AS (
  SELECT e.city, e.url, e.pdate, e.rid, SPLIT(l, '#') AS x
  FROM e, UNNEST(SPLIT(e.V2Locations, ';')) AS l WHERE l != ''
),
mm AS (
  SELECT m.city, m.url, m.pdate, m.rid,
    SAFE_CAST(x[SAFE_OFFSET(8)] AS INT64) AS off,
    (x[SAFE_OFFSET(0)] IN ('3', '4')
      AND (c.adm1 = '' OR x[SAFE_OFFSET(3)] IN (c.adm1, LEFT(c.adm1, 2)))
      AND ST_DISTANCE(ST_GEOGPOINT(SAFE_CAST(x[SAFE_OFFSET(6)] AS FLOAT64), SAFE_CAST(x[SAFE_OFFSET(5)] AS FLOAT64)),
                      ST_GEOGPOINT(c.lon, c.lat)) <= c.r_km * 1000)
    OR (x[SAFE_OFFSET(0)] = '1' AND c.cc != '' AND x[SAFE_OFFSET(2)] = c.cc) AS in_city
  FROM m JOIN cities c USING (city)
  WHERE x[SAFE_OFFSET(0)] IN ('3', '4') OR (x[SAFE_OFFSET(0)] = '1' AND x[SAFE_OFFSET(2)] IN ('HK', 'MC', 'SN'))
),
per_rid AS (
  SELECT city, url, pdate, rid,
    COUNT(*) AS n_city_level,
    COUNTIF(in_city) AS n_in_city,
    ARRAY_AGG(in_city ORDER BY IFNULL(off, 2147483647), in_city DESC LIMIT 1)[OFFSET(0)] AS first_in_city
  FROM mm GROUP BY 1, 2, 3, 4
),
one AS (
  SELECT * FROM per_rid
  QUALIFY ROW_NUMBER() OVER (PARTITION BY city, url ORDER BY pdate, rid) = 1
)
SELECT s.city, s.akey,
  IFNULL(o.n_city_level, 0) AS n_city_level, IFNULL(o.n_in_city, 0) AS n_in_city,
  IFNULL(o.first_in_city, FALSE) AS d1,
  IFNULL(o.n_in_city >= 2 AND o.n_in_city * 2 >= o.n_city_level, FALSE) AS d2,
  o.city IS NULL AS no_match
FROM s LEFT JOIN one o USING (city, url);

-- statement: kept | job b3qbXMYoq26eUK-65dPB5_MNfmVI!1a26b5a1353 | created 2026-12-12T17:43:14Z | billed bytes 111149056 | sha256 d723dce9de1141ee9ce167e3e481557398c79d3d04f17da5fff0d4feac7df974
-- kept items per city
SELECT city, COUNT(*) n, COUNTIF(no_match) nm, COUNTIF(d1) d1, COUNTIF(d2) d2 FROM `ourcityhealth.och_v3_news.pilot_d_flags_all` GROUP BY 1 ORDER BY 1;

-- statement: counts | job wXS4HGLgfCsUGYn04sPovn7Ae9hq@1a26b5c43fc | created 2026-12-12T17:45:38Z | billed bytes 2017460224 | sha256 fd99a7a2c57a2478215d87c6e4ba6c4dce4b20cddb6d704e85659bb6155fbc9d
-- count checks, first version. Superseded: news/pilot.py count_checks now writes pilot_d_counts.csv (DECISIONS.md, break pass)
WITH caps AS (SELECT * FROM UNNEST(ARRAY<STRUCT<city STRING, cap INT64>>[('abidjan',200),('abuja',77),('accra',91),('alexandria',200),('algiers',167),('almaty',100),('amsterdam',67),('athens',67),('austin',334),('baghdad',200),('baku',72),('bamako',167),('bangkok',200),('barcelona-es',84),('beijing',67),('beirut',125),('belgrade',67),('bengaluru',143),('berlin',84),('birmingham',334),('bishkek',125),('bogota',67),('boston',67),('brasilia',143),('brussels',72),('bucharest',67),('budapest',67),('cairo',67),('cape-town',167),('caracas',67),('casablanca',200),('changsha',250),('chennai',125),('chicago',67),('chisinau',77),('ciudad-juarez',91),('colombo',84),('columbus',334),('conakry',143),('copenhagen',67),('cordoba',334),('cuiaba',167),('curitiba',200),('dakar',100),('dallas',67),('delhi',67),('denver',67),('detroit',84),('dhaka',143),('dublin',67),('ecatepec-de-morelos',334),('fukuoka',334),('genoa',112),('guangzhou',334),('guayaquil',100),('hangzhou',334),('hannover',250),('hanoi',67),('harare',77),('havana',200),('helsinki',67),('hong-kong',67),('houston',67),('hyderabad-in',334),('indianapolis',200),('islamabad',84),('istanbul',67),('izmir',334),('jakarta',67),('jerusalem',67),('joao-pessoa',334),('johannesburg',84),('kabul',250),('kampala',200),('kathmandu',100),('kharkiv',143),('khartoum',167),('konya',334),('kuala-lumpur',167),('kyiv',67),('la-paz',143),('lagos',67),('las-vegas',200),('leipzig',334),('libreville',250),('lilongwe',250),('lima',125),('lisbon',67),('london',77),('los-angeles',67),('lviv',167),('macau',250),('maceio',334),('madrid',67),('manila',125),('mar-del-plata',250),('melbourne',67),('mexico-city',334),('milan',67),('milwaukee',200),('minsk',167),('mogadishu',334),('monrovia',250),('montreal',67),('moscow',67),('mumbai',67),('munich',67),('nairobi',100),('nashville',334),('new-york',91),('niamey',334),('nouakchott',125),('novosibirsk',250),('oklahoma-city',250),('omsk',250),('oslo',334),('ottawa',200),('palermo',67),('paris',67),('perth',334),('philadelphia',67),('phoenix',67),('portland',143),('prague',67),('puebla',125),('recife',334),('riga',84),('riyadh',100),('rome',67),('saint-petersburg',100),('saltillo',334),('salvador',200),('samara',334),('san-antonio',125),('san-diego',67),('san-francisco',67),('san-miguel-de-tucuman',250),('santiago-de-queretaro',334),('sao-luis',334),('sao-paulo',67),('sarajevo',91),('seattle',200),('seoul',67),('shanghai',67),('sharjah',67),('singapore',84),('sofia',67),('stockholm',67),('sydney',67),('taipei',67),('tashkent',250),('tbilisi',334),('tegucigalpa',250),('tehran',125),('thiruvananthapuram',167),('tijuana',200),('tokyo',67),('toronto',67),('tunis',125),('tyumen',250),('valencia-ve',250),('vancouver',67),('vienna',67),('vilnius',84),('volgograd',334),('warsaw',67),('washington',67),('winnipeg',200),('yaounde',334),('yekaterinburg',167),('yerevan',67),('zagreb',67)])),
months AS (SELECT FORMAT_DATE('%Y-%m', d) AS month FROM UNNEST(GENERATE_DATE_ARRAY('2020-01-01','2026-11-01', INTERVAL 1 MONTH)) d),
it AS (
  SELECT s.city, s.outlet, s.month, f.d1, f.d2
  FROM `ourcityhealth.och_v3_news.sample_all` s JOIN `ourcityhealth.och_v3_news.pilot_d_flags_all` f USING (city, akey)
),
om AS (SELECT city, outlet, month, COUNT(*) n0, COUNTIF(d1) n1, COUNTIF(d2) n2 FROM it GROUP BY 1,2,3),
oshare AS (SELECT city, outlet, SAFE_DIVIDE(SUM(n1), SUM(n0)) s1, SAFE_DIVIDE(SUM(n2), SUM(n0)) s2 FROM om GROUP BY 1,2),
avail AS (
  SELECT m.city, m.outlet, m.month, m.n_after_filter AS a, o.n0, o.n1, o.n2, os.s1, os.s2
  FROM `ourcityhealth.och_v3_news.monthly_all` m
  LEFT JOIN om o USING (city, outlet, month) LEFT JOIN oshare os USING (city, outlet)
),
est AS (
  SELECT a.city, a.outlet, a.month, c.cap,
    IFNULL(a.n0, 0) AS t0, IFNULL(a.n1, 0) AS t1, IFNULL(a.n2, 0) AS t2,
    LEAST(c.cap, CAST(ROUND(a.a * IF(IFNULL(a.n0,0) >= 20, a.n1 / a.n0, IFNULL(a.s1, 0))) AS INT64)) AS r1,
    LEAST(c.cap, CAST(ROUND(a.a * IF(IFNULL(a.n0,0) >= 20, a.n2 / a.n0, IFNULL(a.s2, 0))) AS INT64)) AS r2
  FROM avail a JOIN caps c USING (city)
),
cm AS (
  SELECT k.city, mo.month,
    IFNULL(SUM(e.t0),0) t0, IFNULL(SUM(e.t1),0) t1, IFNULL(SUM(e.t2),0) t2, IFNULL(SUM(e.r1),0) r1, IFNULL(SUM(e.r2),0) r2,
    COUNTIF(e.t0 > 0) o0, COUNTIF(e.t1 > 0) o1, COUNTIF(e.t2 > 0) o2, COUNTIF(e.r1 > 0) or1, COUNTIF(e.r2 > 0) or2
  FROM caps k CROSS JOIN months mo LEFT JOIN est e ON e.city = k.city AND e.month = mo.month
  GROUP BY 1, 2
)
SELECT STRING_AGG(FORMAT('%s,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d', city, o0, med0, o1, med1, o2, med2, or1, rmed1, or2, rmed2, n0, n1, n2, nr1, nr2), ';' ORDER BY city) AS csv FROM (
SELECT city,
  MIN(o0) o0, APPROX_QUANTILES(t0, 2)[OFFSET(1)] med0,
  MIN(o1) o1, APPROX_QUANTILES(t1, 2)[OFFSET(1)] med1,
  MIN(o2) o2, APPROX_QUANTILES(t2, 2)[OFFSET(1)] med2,
  MIN(or1) or1, APPROX_QUANTILES(r1, 2)[OFFSET(1)] rmed1,
  MIN(or2) or2, APPROX_QUANTILES(r2, 2)[OFFSET(1)] rmed2,
  SUM(t0) n0, SUM(t1) n1, SUM(t2) n2, SUM(r1) nr1, SUM(r2) nr2
FROM cm GROUP BY city);
