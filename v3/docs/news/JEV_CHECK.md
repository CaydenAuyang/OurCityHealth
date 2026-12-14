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
