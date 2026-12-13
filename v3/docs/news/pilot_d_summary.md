| Of the coded cities | No filter | D1 | D2 |
| :-- | --: | --: | --: |
| Cities scored | 108 | 108 | 108 |
| First check: 85% or more of kept items about the city | 9 | 19 | 49 |
| Second check: topic mix kept (distance 0.10 or less, no issue over 5 points) | 108 | 97 | 40 |
| Second check failed only on small categories (under 10 items) | 0 | 1 | 0 |
| Count checks on a rerun's draw (estimate) | 106 | 102 | 94 |
| All three | 8 | 15 | 22 |

| Median over cities | No filter | D1 | D2 |
| :-- | --: | --: | --: |
| Share of items kept | 1.0 | 0.783 | 0.424 |
| Kept items about the city | 0.664 | 0.725 | 0.837 |
| Dropped items about the city | None | 0.436 | 0.563 |
| About-city items kept | 1.0 | 0.865 | 0.541 |
| Topic-mix distance | 0.0 | 0.041 | 0.108 |
| Largest issue shift | 0.0 | 0.021 | 0.055 |

| Pooled over the coded cities | No filter | D1 | D2 |
| :-- | --: | --: | --: |
| Share of items kept | 1.0 | 0.785 | 0.444 |
| Kept items about the city | 0.633 | 0.693 | 0.797 |
| Dropped items about the city | None | 0.415 | 0.502 |
| About-city items kept | 1.0 | 0.859 | 0.559 |
| Topic-mix distance | 0.0 | 0.007 | 0.032 |
| Largest issue shift | 0.0 | 0.003 | 0.013 |
| Issue that shifts most | none | environment | governance |

| Flag table | all | test |
| :-- | --: | --: |
| Items with a flag row | 8783703 | 158222 |
| Kept by D1 | 6952826 | 122020 |
| Kept by D2 | 3986963 | 87100 |
| No GDELT record matched the address | 178 | 0 |
| The record read has no in-city mention (both rules drop the item) | 1553 | 5 |

## How to read this

- These are not counts of cities that would publish. A category also needs kappa of 0.61 or more in every deciding language, and the stable-panel check. A rerun would measure both again on its own draw.
- The first and second checks use the coded validation sample: the items whose pages could be read, a few hundred a city. Small categories move by chance. A category with fewer than 10 about-city items in a city's sample is listed in the results file as a small category, and the thresholds are not loosened for it.
- The count checks for D1 and D2 are an estimate of a rerun's draw, not a draw. Where an outlet's month was sampled whole the count is exact. Where it was capped, the kept share of the sample is applied to all its articles and the cap is applied again. With no filter every coded city passes them, because only cities that pass were sampled for coding.
- The three test cities' count rows come from the test run, like their kept results.
- The pilot reads one GDELT record per address, the earliest. Today's filter keeps an address on its earliest record that names the city. Where the two differ the record read has no in-city mention, and both rules drop the item.
