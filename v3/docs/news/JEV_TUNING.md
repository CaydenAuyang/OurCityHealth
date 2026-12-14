# Jev tuning (2026-12-14)

Report only. Rules: `v3/docs/DECISIONS.md`, 'Jev tuning (2026-12-14)', each written before its result. Figures: `jev_tuning.json`. Nothing here changes a published figure or a gate.

## 1. Where the pilot's full-text answers disagree with the coders

3,543 answers with a coders' majority (144 had none). Agreement on the site's labels: 78.8%. At a top probability of 0.8 or more (60.6% of items) Jev agrees 92.6%; below, 57.5%.

| Language group | Items | Agreement | Largest disagreements (coders -> Jev, items) |
| :-- | --: | --: | :-- |
| eng | 1254 | 77.8% | not_civic -> other_civic 61; not_civic -> governance 29; economy -> not_civic 15 |
| fra | 266 | 69.2% | not_civic -> governance 26; other_civic -> not_civic 12; economy -> not_civic 8 |
| jpn | 266 | 85.3% | not_civic -> economy 6; economy -> not_civic 4; not_civic -> education 4 |
| other | 514 | 82.7% | not_civic -> governance 11; economy -> not_civic 10; economy -> governance 8 |
| por | 264 | 78.0% | economy -> governance 5; other_civic -> governance 5; not_civic -> economy 4 |
| rus | 226 | 78.8% | other_civic -> not_civic 6; not_civic -> environment 6; economy -> governance 3 |
| spa | 125 | 83.2% | not_civic -> governance 3; economy -> governance 3; health -> safety 2 |
| ukr | 212 | 79.2% | other_civic -> governance 5; housing -> governance 4; other_civic -> not_civic 3 |
| zho | 416 | 77.6% | economy -> not_civic 14; not_civic -> other_civic 12; not_civic -> economy 7 |

Read: 50 disagreements (40 on economy, cost of living, government conduct or housing, 10 others), sorted by the coders' codebook by a language model (the session doing this work), not a person. Coders right 33, Jev right 5, both defensible 12. On 2 the full text showed another main problem than the opening the coders read. Item by item: `jev_tuning_reading.csv`.

