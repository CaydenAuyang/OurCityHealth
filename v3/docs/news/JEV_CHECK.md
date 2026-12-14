# One check of the tuned Jev: what is frozen

Written by `news jev-check-*` from `jev_check.json`. The rules are in `v3/docs/DECISIONS.md`, "One check of the tuned Jev (2026-12-14)", and `v3/pipeline/config/news_spec.yml` `jev_check`. No model was asked anything to make this page, and no article text or address is in it.

## The version under check

- Jev: tuning arm T4 (option set v2), model `jev-1.14.0`. It reads: city, outlet, headline, summary, text, with the text cut at 300 words.
- Fingerprint of the questions, the input rule and the model: `6c9b32565254277babbfd1392d93d3d855ede4ae7cd9103dbadb74d350786306`.
- Reference: the panel (claude-fable-5-2 at high, gpt-6.3-astra at high, gemini-4-neon at xhigh) reading up to 1000 words with the trial's prompt (sha256 `119c5cec63e4fc1c48700ad092e7878cec62eaaeff051bebf0eb96ccef95d527`), under the tie-break design. Fingerprint: `87a8ea5ff51ed83c36086f71ce2e7ba583a3f97dd01a0a72b9f26bc571dadf65`.

## The line of draws

Seed `och-v3-jev-check-2026-12-14`, 1000 draws a group, drawn 2026-12-14T14:04:23Z. Hash of the whole line: `338718e66415ee8e25d7dd2fb7db9c8d04b242aed46d428886f0bd7dc9c25663`. Items of the pilot's arms A, B, C, D are left out.

| Group | Pool | Used before | Outlets | Outlet-months | With none left | Void draws |
| :-- | --: | --: | --: | --: | --: | --: |
| beijing\|eng | 10758 | 631 | 6 | 256 | 12 | 30 |
| beijing\|zho | 67467 | 2449 | 14 | 1097 | 4 | 2 |
| ciudad-juarez\|spa | 32643 | 2681 | 6 | 403 | 0 | 0 |
| hong-kong\|eng | 10902 | 678 | 9 | 246 | 14 | 54 |
| hong-kong\|zho | 53312 | 2409 | 13 | 951 | 1 | 0 |
| london\|eng | 36301 | 2676 | 12 | 800 | 0 | 0 |
| lviv\|ukr | 70383 | 2799 | 6 | 452 | 0 | 0 |
| new-york\|eng | 42284 | 2798 | 11 | 699 | 2 | 3 |
| saint-petersburg\|rus | 52492 | 2794 | 7 | 539 | 0 | 0 |
| sao-paulo\|por | 66591 | 2800 | 15 | 1036 | 0 | 0 |
| tokyo\|eng | 9059 | 556 | 7 | 398 | 5 | 7 |
| tokyo\|jpn | 69329 | 2533 | 15 | 1128 | 8 | 9 |
| tunis\|eng | 8246 | 614 | 7 | 103 | 14 | 81 |
| tunis\|fra | 39381 | 2349 | 8 | 500 | 2 | 1 |

A line that ran out on the first ask was asked for once more from the other machine (the second ask covers the articles the first could not read). What the first ask found:

| Group | Different articles in the line | Asked for | Readable |
| :-- | --: | --: | --: |
| saint-petersburg\|rus | 987 | 914 | 0 |
| tunis\|eng | 810 | 716 | 3 |

## The frozen sample

1950 articles (1978 draws), frozen 2026-12-14T16:19:48Z. Hash: `8845f10a48f53e3128634a9f05bd1cea8546a12f86758abe7e7b57ae8f34d14b`.

| Group | Articles | Draws used | Void | Unreadable | Repeats | Effective | Live | Archive | Mix shift |
| :-- | --: | --: | --: | --: | --: | --: | --: | --: | --: |
| beijing\|eng | 150 | 202 | 9 | 38 | 5 | 145.6 | 121 | 29 | 0.050 |
| beijing\|zho | 150 | 205 | 0 | 55 | 0 | 150.0 | 136 | 14 | 0.059 |
| ciudad-juarez\|spa | 150 | 234 | 0 | 83 | 1 | 149.0 | 130 | 20 | 0.064 |
| hong-kong\|eng | 150 | 180 | 9 | 11 | 10 | 137.6 | 145 | 5 | 0.026 |
| hong-kong\|zho | 150 | 258 | 0 | 107 | 1 | 149.0 | 94 | 56 | 0.070 |
| london\|eng | 150 | 180 | 0 | 29 | 1 | 149.0 | 147 | 3 | 0.041 |
| lviv\|ukr | 150 | 167 | 0 | 17 | 0 | 150.0 | 131 | 19 | 0.025 |
| new-york\|eng | 150 | 190 | 3 | 34 | 3 | 147.2 | 101 | 49 | 0.040 |
| saint-petersburg\|rus | 150 | 202 | 0 | 52 | 0 | 150.0 | 150 | 0 | 0.048 |
| sao-paulo\|por | 150 | 162 | 0 | 12 | 0 | 150.0 | 140 | 10 | 0.025 |
| tokyo\|eng | 150 | 192 | 2 | 37 | 3 | 147.2 | 112 | 38 | 0.043 |
| tokyo\|jpn | 150 | 218 | 2 | 65 | 1 | 149.0 | 113 | 37 | 0.067 |
| tunis\|fra | 150 | 172 | 1 | 18 | 3 | 147.2 | 130 | 20 | 0.050 |

Read on the second ask: saint-petersburg|rus, 150 of its articles.

**Set aside: tunis|eng.** Its line ran out on both asks: 3 of 810 different articles could be read. It is not in the sample. The pass line asks for every deciding group, so its city cannot pass; the city's other groups are run and reported.

## What the category line can show

Simulated, 4000 samples a row: a labeler whose true kappa is the same on every label, against each group's own label mix. About-city and the panel's own agreement are taken as passed, so real chances are lower.

| Articles a group | True kappa | Check passes | Cities passing (mean) | A group passes (lowest) | A group passes (median) |
| --: | --: | --: | --: | --: | --: |
| 150 | 0.65 | 0% | 1.5 | 10% | 22% |
| 150 | 0.70 | 1% | 3.9 | 32% | 50% |
| 150 | 0.75 | 36% | 6.9 | 62% | 77% |
| 150 | 0.80 | 93% | 9.0 | 86% | 93% |
| 150 | 0.85 | 100% | 9.8 | 97% | 99% |
| 150 | 0.90 | 100% | 10.0 | 100% | 100% |
| 300 | 0.65 | 0% | 0.8 | 6% | 13% |
| 300 | 0.70 | 0% | 3.5 | 33% | 45% |
| 300 | 0.75 | 41% | 7.1 | 68% | 79% |
| 300 | 0.80 | 96% | 9.2 | 91% | 94% |
| 300 | 0.85 | 100% | 9.9 | 99% | 99% |
| 300 | 0.90 | 100% | 10.0 | 100% | 100% |

With tunis|eng set aside, tunis cannot pass, so the check passes only when 8 of the other 9 cities do. The same simulated samples, read that way:

| Articles a group | True kappa | Check passes | Cities passing (mean) |
| --: | --: | --: | --: |
| 150 | 0.65 | 0% | 1.4 |
| 150 | 0.70 | 0% | 3.5 |
| 150 | 0.75 | 17% | 6.2 |
| 150 | 0.80 | 78% | 8.1 |
| 150 | 0.85 | 99% | 8.8 |
| 150 | 0.90 | 100% | 9.0 |
| 300 | 0.65 | 0% | 0.8 |
| 300 | 0.70 | 0% | 3.2 |
| 300 | 0.75 | 22% | 6.5 |
| 300 | 0.80 | 85% | 8.3 |
| 300 | 0.85 | 99% | 8.9 |
| 300 | 0.90 | 100% | 9.0 |

## What the check would cost

Nothing was spent to make this. 1950 articles in 13 groups (sample `8845f10a48f53e31...`). `claude-fable-5-2` at high and `gpt-6.3-astra` at high read every article; `gemini-4-neon` at xhigh reads the articles where those two differ and the audit. Token counts are the trial's (20 articles, 5 of them a disagreement), scaled to what each sampled article would send (mean 7,994 bytes against the trial's 8,167). How often the two will differ is not known before the run, so each share is priced. The second figure in a cell is the 95% bound from resampling the trial's articles.

### Batch price

| Model | Differ on 10% | Differ on 25% | Differ on 50% |
| :-- | --: | --: | --: |
| `claude-fable-5-2` | $28.06 ($30.25), 1,950 reads | $28.06 ($30.25), 1,950 reads | $28.06 ($30.25), 1,950 reads |
| `gpt-6.3-astra` | $15.25 ($15.89), 1,950 reads | $15.25 ($15.89), 1,950 reads | $15.25 ($15.89), 1,950 reads |
| `gemini-4-neon` | $54.35 ($67.78), 650 reads | $82.89 ($105.72), 650 reads | $152.38 ($196.58), 1,079 reads |
| `jev-1.14.0` (no batch price) | $0.20 | $0.20 | $0.20 |
| **Total** | **$97.86** ($113.55) | **$126.40** ($150.15) | **$195.89** ($241.13) |

### Standard price

| Model | Differ on 10% | Differ on 25% | Differ on 50% |
| :-- | --: | --: | --: |
| `claude-fable-5-2` | $56.12 ($60.50), 1,950 reads | $56.12 ($60.50), 1,950 reads | $56.12 ($60.50), 1,950 reads |
| `gpt-6.3-astra` | $30.50 ($31.79), 1,950 reads | $30.50 ($31.79), 1,950 reads | $30.50 ($31.79), 1,950 reads |
| `gemini-4-neon` | $108.70 ($135.55), 650 reads | $165.78 ($211.45), 650 reads | $304.77 ($393.16), 1,079 reads |
| `jev-1.14.0` (no batch price) | $0.20 | $0.20 | $0.20 |
| **Total** | **$195.52** ($226.91) | **$252.59** ($300.10) | **$391.58** ($482.06) |

### In two stages

The run is in two stages with a stop rule (DECISIONS.md, "A two-stage run with a stop rule"). Stage 1 is `claude-fable-5-2`, `gpt-6.3-astra` and `jev-1.14.0` on every article, and costs the same whatever they answer. Stage 2 is `gemini-4-neon` on the disagreements and the audit, and runs only if enough cities can still pass. A stop costs Stage 1 alone. Going on costs both, which is the total above: in a single run too, the tie-breaker reads only what the first two leave open, and the audit.

| | Differ on 10% | Differ on 25% | Differ on 50% |
| :-- | --: | --: | --: |
| Stage 1, batch price | $43.51 ($46.16) | $43.51 ($46.16) | $43.51 ($46.16) |
| Stage 2, batch price | $54.35 ($67.78) | $82.89 ($105.72) | $152.38 ($196.58) |
| **Both, batch price** | **$97.86** ($113.55) | **$126.40** ($150.15) | **$195.89** ($241.13) |
| Stage 1, standard price | $86.82 ($92.12) | $86.82 ($92.12) | $86.82 ($92.12) |
| Stage 2, standard price | $108.70 ($135.55) | $165.78 ($211.45) | $304.77 ($393.16) |
| **Both, standard price** | **$195.52** ($226.91) | **$252.59** ($300.10) | **$391.58** ($482.06) |

- `gpt-6.3-astra`: the figures assume the request's cache setting works, so no input is billed as a cache write. If it does not take effect its share is $18.55 at the batch price (not $15.25) and $37.09 at the standard price (not $30.50).
- `jev-1.14.0`: 1,950 requests, about 4,730,811 input tokens at the tokens per byte its tuning run was billed (3,687 answers); at most $0.81 if every byte were a token.
- Not in the figures: a request that fails and is sent again, and pages fetched (free). The trial had no failed request.
