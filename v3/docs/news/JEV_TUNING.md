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

## 3. The tuned questions, run twice

- **B**: pilot questions, full text up to 1,000 words (2026-12-13)
- **T1**: tuned questions, 1000 words
- **T3**: tuned questions, 300 words

Compared on 3,493 items answered in all three runs, with a coders' majority, leaving out the 50 read in step 1.

| | B | T1 | T3 |
| :-- | --: | --: | --: |
| Agreement with the coders | 79.9% | 80.2% | 80.2% |
| Cities passing, kappa only | 2 | 3 | 3 |
| Cities passing, with about-city | 1 | 2 | 2 |
| Share at top probability 0.8+ | 61.2% | 67.6% | 67.0% |
| Agreement at 0.8+ | 93.0% | 90.9% | 91.4% |
| Agreement below 0.8 | 59.2% | 58.0% | 57.5% |
| Kappa, safety | 0.86 | 0.83 | 0.85 |
| Kappa, economy | 0.63 | 0.67 | 0.68 |
| Kappa, housing | 0.87 | 0.88 | 0.88 |
| Kappa, transport | 0.91 | 0.92 | 0.90 |
| Kappa, environment | 0.86 | 0.84 | 0.84 |
| Kappa, health | 0.89 | 0.90 | 0.90 |
| Kappa, education | 0.76 | 0.81 | 0.78 |
| Kappa, cost of living | 0.78 | 0.78 | 0.77 |
| Kappa, governance | 0.66 | 0.58 | 0.58 |

Cities passing the pilot line cut to the nine issues (kappa only):

- new-york: B yes, T1 yes, T3 yes
- london: B no, T1 no, T3 no
- hong-kong: B no, T1 no, T3 no
- lviv: B no, T1 yes, T3 yes
- tunis: B no, T1 no, T3 no
- saint-petersburg: B no, T1 no, T3 no
- ciudad-juarez: B yes, T1 yes, T3 yes
- beijing: B no, T1 no, T3 no
- sao-paulo: B no, T1 no, T3 no
- tokyo: B no, T1 no, T3 no

Best version by the rule: **T3**.

## 4. One check of the best version with active sampling: price

Version T3. Expected reference items: 2,090 against 2,100 drawn at random, for the same precision on every published share. Quote at the batch price: the panel's first two readers at High on every item and the third at Extra where they differ plus the audit; Jev extra in both:

| First two readers differ (random draw) | Random | Active |
| :-- | --: | --: |
| 10% | $106 | $110 |
| 25% | $136 | $151 |
| 50% | $211 | $241 |

The active draw reads more unsure items, where the first two readers differ more often, so its third-reader share is scaled up by how often the coders split on drawn items. No panel money was spent.

