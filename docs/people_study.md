# Fourth study: can the list reach more people?

Written on 26 December 2026, before any list that uses population had been scored.

## Why

The forecast lists reach more flooded districts than the usual list, but fewer people. The usual list is five big cities. A list ranked only by the chance of a flood treats a district of 40,000 people like one of 18 million.

This study ranks districts by **chance of a flood × people living there**: the number of people expected to be in a flooded district.

## What was already known

- On the 2025–2026 test years, by people: usual districts 23.7%, LightGBM 14.8%.
- On 2021–2024, by people: usual districts 33.7%, LightGBM 24.1%, LightGBM with upstream inputs 23.5%, flood network 26.7%.
- The population of each district (WorldPop 2022). Half of the districts have fewer than 0.9 million people. Karachi has 18.2 million, Lahore 12.7 million.

No list that uses population had been scored on any year.

## What may be looked at

Only the 69 weeks of 2021–2024, with the saved scores of the second study. Each year was predicted from earlier years only. No model is fitted again. The 2025–2026 test years are not used. The four years have been used several times before, so this study explores; it does not prove.

## Lists compared

Five slots a week. Nothing is tuned.

| List | Ranked by |
|---|---|
| Usual districts | Flood weeks per year so far |
| Forecast, by chance | Score of LightGBM with upstream inputs |
| **Forecast, by people** | That score × population |
| Past floods × people | Flood weeks per year so far × population, with no forecast |
| Five biggest districts | Population |

The score is used as the model gives it, without the later adjustment that the website shows as a chance.

## Questions

Measure: people living in flooded districts that the list covered, as a share of all people living in flooded districts, pooled over the 69 weeks. Differences are paired by week.

- **P1:** the forecast list by people covers more people than the usual districts.
- **P2:** the forecast list by people covers more people than **both** simple people lists: past floods × people, and the five biggest districts. Otherwise the forecast adds nothing and a fixed list of big cities would do.

Two questions are asked, so each uses 97.5% intervals from a week-level bootstrap. P1 needs its interval above zero. P2 needs both of its intervals above zero.

Reported without a verdict:

- **The price:** how many flooded districts the list by people reaches, compared with the list by chance.
- **Steps between:** score × population to the power 0, ¼, ½, ¾ and 1. These are the positions of the slider on the website. None is chosen as the best.
- **A limit on each slot:** the same scoring when a slot counts for at most 2 million people. One slot of boats and tents cannot help 18 million.
- Results for each year, for 3 and 10 slots, and how many different districts each list ever helps.

## Limits known in advance

- The measure counts everyone in a flooded district, not only those under water. It favours big cities.
- News reports more floods in big cities, so both the measure and the model lean towards them.
- Reaching more people this way means reaching fewer small and remote districts. Which matters more is not a technical question. The website therefore offers a slider, not an answer.

## The later test

When Google publishes the flood records for 27 July to 28 September 2026, P1 and P2 will be asked once more on those ten weeks, with the stored model `lightgbm_upstream` in [`frozen/`](../frozen/) and the same rules.

## Result (26 December 2026)

**Neither question is supported.** Ranking by chance × people reached about as many people as the usual districts, not more. A fixed list of the five biggest districts did just as well.

Five slots a week, 69 weeks of 2021–2024. Numbers: [results/people_study.json](../results/people_study.json).

| List | People in flooded districts covered | 95% interval | Flooded districts reached, of 345 slots | Different districts helped |
|---|---|---|---|---|
| Usual districts | 33.7% | 28.9 to 39.4 | 124 | 6 |
| Forecast, by chance | 23.5% | 20.1 to 27.5 | 151 | 72 |
| Forecast, by people | 34.5% | 30.2 to 39.5 | 127 | 27 |
| Past floods × people | 32.4% | 28.0 to 37.7 | 103 | 9 |
| Five biggest districts | 34.8% | 30.3 to 40.0 | 106 | 5 |

| Question | Difference, points | 97.5% interval | Supported |
|---|---|---|---|
| P1: forecast by people minus usual districts | +0.8 | −1.6 to 3.1 | No |
| P2: minus past floods × people | +2.1 | −0.1 to 4.3 | No |
| P2: minus the five biggest districts | −0.3 | −2.7 to 2.1 | No |

**The steps between**, planned without a verdict:

| Population to the power | People covered | Flooded districts reached |
|---|---|---|
| 0 (chance only) | 23.5% | 151 |
| ¼ | 31.1% | 145 |
| **½** | **34.6%** | **147** |
| ¾ | 34.9% | 136 |
| 1 (chance × people) | 34.5% | 127 |

### Looked at after the result

The middle step stood out, so we compared it further. This was not one of the two questions, and it was noticed after seeing five steps, so it is a lead and not a finding.

- **Against the list by chance:** 11.1 points more people (95% interval 8.1 to 14.3), for four fewer flooded districts (−0.3 points, −1.0 to 0.5).
- **Against the usual districts:** 23 more flooded districts (+1.5 points, 0.4 to 2.6), with about the same people (+0.9 points, −1.6 to 3.3). It helped 40 different districts instead of 6.
- **When a slot counts for at most 2 million people:** 15.2%, against 13.1% for the usual districts (+2.1 points, 0.4 to 3.8).
- **Not in every year:** in 2021 it reached 16 flooded districts and the usual list 18.

### Added for the later test, before those flood records exist

- **P3:** the forecast list with population to the power ½ reaches more flooded districts than the usual districts, **and** covers more people than the forecast list by chance. Supported only if both 95% intervals lie above zero.

P3 will be asked with P1 and P2 on the ten weeks from 27 July to 28 September 2026. Ten weeks may be too few for a clear answer.
