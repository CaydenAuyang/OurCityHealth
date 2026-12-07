# Other national statistics offices

890 of the 1,000 candidate cities have no city-level official series yet; each holds country values from the baseline. Most are in China (255), India (96), Brazil (39), Mexico (37), Russia (35), Indonesia (28), Japan (25), Nigeria (20) and South Korea (19). What was found for the largest groups, from one request each from GitHub Actions:

| Country | Office and route | Answer | Path to a city series |
| :-- | :-- | :-- | :-- |
| China | National Bureau of Statistics, data.stats.gov.cn | 403 (bot check) | City yearbook tables exist but are not reachable by an automated request. Not feasible now. |
| India | data.gov.in API | connection refused | Needs a registered key and a route that answers. Not feasible now. |
| Japan | e-Stat API | answers with an authentication error without an app ID | Free registration. Prefecture and city labour and price data exist. Feasible with a key. |
| South Korea | KOSIS API | answers "key missing" without a key | Free registration. Feasible with a key. |
| Brazil | IBGE SIDRA API | 200, no key | Monthly unemployment by metropolitan region (PNAD) and prices by metro area (IPCA). Feasible next. |
| Mexico | INEGI API | the address probed answered with a "page not found" page; the API needs a free token | City unemployment (ENOE) by metro area. Feasible with a token once the right address is confirmed. |
| Canada | Statistics Canada | 405 (web service) and 403 (CSV download) from GitHub Actions | Metro labour force and CPI tables exist; the route was refused. |
| Australia | ABS SDMX API | 200, no key | Capital-city CPI and labour force. Feasible next. |
| Singapore | SingStat Table Builder API | 200, no key | The city is the country; feasible next. |
| Germany | Destatis GENESIS | answered with its web page, not data | Eurostat already covers the 15 German cities. |
| France | INSEE Melodi API | 200, no key | Eurostat already covers the French cities. |
| Global, city level | WHO Global Health Observatory, OECD SDMX API | both answered (200) | City air quality (WHO) and metro labour data for OECD countries (OECD). Candidates for the next adapter. |

The brief's order is global baseline, United States, United Kingdom, then others. The next adapters by number of cities reached without a key: Brazil (39), Australia (6), Singapore, and the OECD metropolitan database (covers Japan, Korea, Mexico, Canada and others at the metro level).
