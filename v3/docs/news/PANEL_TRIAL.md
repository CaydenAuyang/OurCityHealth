# Reference panel trial: High against Extra (2026-12-13)

This trial is the 20-item test Cayden approved at 4:11 PM ET, and he approved the run itself at 5:13 PM ET. The rule was written into `DECISIONS.md` ("Panel trial at High and Extra") before any panel model was asked anything. The figures below come from `panel_trial.json`, which `news panel-trial-report` writes. No published figure changes.

**What ran.** Twenty coded items from the Jev pilot, two in each of its 10 cities, covering 12 language groups and 8 languages, each read in full up to 1,000 words. Each of the three panel models read every item once at High and once at Extra. All 120 requests were answered and none failed. Every reply carried token counts and ended normally. The trial spent $5.63 of the $12 cap: $4.40 for Gemini and OpenAI from the cloud, and $1.24 for Fable on Cayden's Mac using the existing API key. Requests were sent one at a time at the standard price. The Mac ran the branch after the break pass's fixes (4b7b7a23) and the cloud ran the commit before them (d9a22c9a). For answered, metered requests, the two send the same request and count cost the same way.

## Cost per item

| Model | Effort | Mean input tokens | Mean output tokens (incl. thinking) | Most output seen | Per item, paid | Per item, batch price |
| :-- | :-- | --: | --: | --: | --: | --: |
| Fable 5.2 | High | 2,622 | 206 | 407 | $0.0292 | $0.0146 |
| Fable 5.2 | Extra | 2,622 | 292 | 858 | $0.0326 | $0.0163 |
| Gemini 4 Neon | High | 1,836 | 1,591 | 5,372 | $0.0294 | $0.0147 |
| Gemini 4 Neon | Extra | 1,836 | 10,153 | 27,485 | $0.1578 | $0.0789 |
| GPT-6.3 Astra | High | 1,727 | 53 | 135 | $0.0159 | $0.0080 |
| GPT-6.3 Astra | Extra | 1,727 | 74 | 201 | $0.0168 | $0.0084 |

Extra costs little more than High for Fable and Astra. For Gemini, Extra writes about six times as many thinking tokens and costs about 5.4 times as much. On one item, Gemini at Extra used 27,485 output tokens, close to the 32,000 limit. A run of thousands of items will have some replies cut off at that limit, so the full panel should raise Gemini's output limit before it runs.

## How often High gives Extra's answer

| Model | About the city | Category | Tone (reported only) |
| :-- | --: | --: | --: |
| Fable 5.2 | 20 of 20 | 19 of 20 | 20 of 20 |
| Gemini 4 Neon | 19 of 20 | 18 of 20 | 19 of 20 |
| GPT-6.3 Astra | 20 of 20 | 20 of 20 | 19 of 20 |

**The rule's pick.** The rule fixed before the trial: High when it matches Extra on at least 19 of 20 for about the city and for category. Under it, Fable runs at High, Astra at High, and Gemini at Extra. Gemini misses the line by one item on category.

Agreement between High and Extra does not say which is right. Even 20 of 20 the same leaves room for the two to differ on up to 14% of items (one-sided 95%).

**Agreement between the models.** For context only; no line uses it. Under the rule's efforts, pairs of models gave the same category on 16, 17 and 19 of 20 items. With all three at High, they did so on 18, 17 and 17. About the city: 19, 19 and 18 under the rule, and 18, 19 and 17 at all High. No item had three different answers. Twenty items cannot show whether Gemini at Extra makes the panel agree more.

## Quotes (batch price)

Each quote is the measured cost per item times the items. The upper figure is a 95% bootstrap bound on each model's mean cost per item, summed over the three models. "Rule" puts each model at the effort the rule picked.

| Scenario | Groups | Items per group | Rule | Rule, upper | All High | All Extra |
| :-- | --: | --: | --: | --: | --: | --: |
| 10-city pilot | 14 | 150 | $213 | $270 | $78 | $218 |
| 10-city pilot | 14 | 300 | $426 | $541 | $157 | $435 |
| Rebuild, 37 cities that can publish news | 45 | 150 | $685 | $869 | $252 | $699 |
| Rebuild, 37 cities that can publish news | 45 | 300 | $1,370 | $1,738 | $503 | $1,399 |
| All 55 cities with official and search figures | 64 | 150 | $974 | $1,236 | $358 | $995 |
| All 55 cities with official and search figures | 64 | 300 | $1,948 | $2,472 | $715 | $1,989 |

**Which cities and groups.** The rebuild covers the 55 cities in `v3/data/cities.json` with both official and search data. 18 of them have fewer than 3 panel outlets (`gates.yml` news.min_outlets_every_month), so they cannot publish news with today's panels. The main rebuild quote is for the other 37. Groups for the 27 scored cities come from their scores. For the 28 unscored cities they come from the rule in `news_spec.yml` quote.

**Jev in the rebuild of the 37 cities.** At 1,000 articles a city-month on today's piles, Jev reads 2,055,988 articles. At 2,630 input tokens an article and $0.042 per million, that costs about $227 (about $224 at the pilot's final mean of 2,597 tokens). Fetching takes about 3.2 days from the cloud or 7.3 days on the Mac at the measured rates.

Prices are list prices per million tokens, input and output: Fable 5.2 $8 and $40, Gemini 4 Neon $3 and $15, GPT-6.3 Astra $8 and $40. All three charge half for batch requests.
