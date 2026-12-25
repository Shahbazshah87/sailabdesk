# SailabDesk

**If a disaster agency can prepare only five districts this week, which five?**

*Sailab* is Urdu for flood. Pakistan has 158 districts in this study, and in a bad monsoon week 20 to 40 of them flood. Boats, tents and staff can reach only a few in advance. SailabDesk ranks districts each Monday from river forecasts, rain forecasts and past flood reports, and lets an officer accept or override each suggestion with a reason.

It has three parts: a data pipeline that runs on an ordinary laptop, a pre-registered study of whether the ranking beats simply choosing the usual districts, and a website that replays past weeks.

> Research demo. It is not a flood warning and must not be used for real evacuations or relief.

<!-- results:start -->
## Results for 2024 (validation year)

In these 18 monsoon weeks, news reported 422 flooded district-weeks. With five slots a week, the usual districts put 2.0 of the five on a district that flooded; LightGBM put 2.2.

These are validation results. The test years, 2025 and 2026, have not been opened, so treat the numbers as provisional.

![Share of flooded district-weeks covered by each method](figures/validation_coverage.png)

### Share of flooded district-weeks covered with five slots

| Method | Covered | 95% interval | Slots that hit, out of 5 |
| --- | --- | --- | --- |
| Usual districts | 8.5% | 5.4 to 14.1% | 2.0 |
| Last week's floods | 9.0% | 6.3 to 14.2% | 2.1 |
| Highest forecast | 3.6% | 2.5 to 4.8% | 0.8 |
| Logistic regression | 7.6% | 5.1 to 12.3% | 1.8 |
| LightGBM | 9.2% | 6.9 to 14.4% | 2.2 |

Floods often hit far more than five districts at once, so the most any list could cover is 16.1%.

### Hypotheses, written down before the test years were opened

| Hypothesis | Difference | 95% interval |
| --- | --- | --- |
| H1: LightGBM covers more than the usual districts | +0.7 points | -1.6 to 3.0 points |
| H2: river forecasts add coverage | +1.7 points | 0.7 to 2.7 points |
| H3: a steadier list, fewer changes | 68.0% fewer | 52.5 to 82.6% |
| H3: a steadier list, coverage change | -0.9 points | -3.8 to 0.9 points |
| H4: forecast timing covers more than five a week to the usual districts | +1.9 points | -2.0 to 4.3 points |
| H4: and more of its slots hit | +8.9 points | -5.6 to 24.0 points |

### The same 90 slots, with the forecast choosing the weeks

| Method | Slots used | Covered | 95% interval | Weighted by people |
| --- | --- | --- | --- | --- |
| Usual districts, five a week | 90 | 8.5% | 5.4 to 14.1% | 34.9% |
| LightGBM, five a week | 90 | 9.2% | 6.9 to 14.4% | 23.8% |
| Usual districts, forecast timing | 90 | 10.7% | 7.0 to 15.9% | 37.0% |
| LightGBM, forecast timing | 90 | 10.4% | 7.5 to 14.5% | 25.5% |

Forecast timing saves slots in quiet weeks and uses them when more floods are expected. Each Monday it knows only that day's forecast and what past seasons looked like.

### Other ways to score the same lists

| Method | Weighted by people | Floods with two or more reports |
| --- | --- | --- |
| Usual districts | 34.9% (24.5 to 47.4%) | 12.0% (6.6 to 25.6%) |
| Highest forecast | 4.8% (1.6 to 8.9%) | 3.0% (0.0 to 5.0%) |
| LightGBM | 23.8% (16.9 to 32.0%) | 10.5% (6.2 to 20.3%) |

Weighting by people counts everyone in a flooded district, not only those under water. By people, LightGBM minus the usual districts is -11.1 points (-21.9 to -2.7 points).

### Who is served

| Districts by past news reports | Flooded district-weeks | Usual districts covered | LightGBM covered |
| --- | --- | --- | --- |
| Few | 52 | 0.0% | 0.0% |
| Some | 153 | 0.0% | 3.9% |
| Many | 217 | 16.6% | 15.2% |

Remote districts get less news coverage, so their floods are under-counted and a list trained on news can overlook them.

![Coverage by number of slots](figures/validation_slots.png)

![Slots used and floods reported, week by week](figures/validation_timing.png)
<!-- results:end -->

## Run it

You need [uv](https://docs.astral.sh/uv/). The first run downloads about 2.6 GB and keeps under 1 GB.

```
uv run python scripts/run_all.py            # download, check on 2024, build the website data
uv run python scripts/run_all.py --serve    # website at http://127.0.0.1:8000
uv run python scripts/run_all.py --export   # read-only copy of the website in dist/
uv run python scripts/run_all.py --smoke    # tests on made-up data, no download
```

The website is in English and Urdu, except the results page, which is in English only. In the exported copy, decisions stay in the visitor's own browser and the what-if sliders are switched off.

`--test` opens the test years. It works once: see [the rules](#rules-fixed-before-the-test-years-were-opened).

## Study design

| | |
|---|---|
| Decision | Every Monday from June to September |
| Unit | One district in one week |
| Flooded | At least one news-reported flood starts there in the next 7 days, not counting the Monday itself |
| Slots | 5 districts a week. Also 3, 10 and 20 |
| Main measure | Share of all flooded district-weeks covered by the slots |
| Training | 2016–2019, 2021–2022 |
| Choosing settings | 2023 |
| Calibration and provisional check | 2024 |
| Test, opened once | June to September 2025, and 1 June to 20 July 2026, where the flood records end |

**Methods compared**

1. *Usual districts*: always those with the most past flood weeks.
2. *Last week's floods*: districts flooded last week first.
3. *Highest forecast*: rank by forecast rain and river level, with no learning.
4. *Logistic regression.*
5. *LightGBM.*

After settings are chosen, the models are fitted again on 2016–2023 (without 2020) before scoring 2024 and the test years.

Intervals come from resampling whole weeks 10,000 times, because districts flood together.

## Hypotheses

Written on 24 December 2026, before any model was fitted to the rain or river data.

- **H1.** With five slots, LightGBM covers more flooded district-weeks than the usual districts.
- **H2.** Adding river forecasts covers more than the same model with only rain and history.
- **H3.** Changing the list only when a newcomer is clearly ahead cuts weekly changes by at least 20% and loses less than 2 points of coverage.

Added on 25 December 2026, after seeing the 2024 results and before the test years were opened:

- **H4.** With the same number of slots over a season, letting the forecast decide how many to use each week covers more flooded district-weeks than five a week to the usual districts.

The 2024 results showed why H4 was worth asking. The model is only slightly better than the usual list at saying *where* floods come within one week, but much better at saying *when* they come. Five slots every week cannot use that.

H1 and H2 count as supported only if the 95% interval lies above zero. H3 needs the interval to clear both limits. H4 needs two intervals above zero: coverage, and the share of slots that hit.

**The timing rule in H4.** A season's budget is five slots times its number of Mondays. Each Monday spends the share of what is left that this week's expected floods make up of this week plus a normal rest of the season. "Normal" is the average of the seasons the model was trained on. The rule has no setting to tune and never looks at later weeks.

### Rules, fixed before the test years were opened

- Settings are chosen on 2016–2024 only.
- `testlock.py` opens the test years once. It refuses if the hypotheses are not committed and tagged, if code has changed since then, or if the years were already opened.
- Any later change is listed under Deviations.
- A failed hypothesis is reported as failed.

What was already known about 2025 and 2026 at that point, from checking that the data was usable: the number of flood reports in each year, the yearly average rain and river forecasts, and the worldwide date of the last flood record. No model had been run on those years, and nobody had looked at which districts or weeks flooded.

## Judgement calls

- **Which district a report belongs to:** the one holding at least half its area. Province-sized reports drop out. 7,960 of 8,256 reports were kept; most of the rest lie across the border.
- **Karachi is one district**, because news says "Karachi", not its city districts.
- **Jammu and Kashmir and the Siachen Glacier are left out**, because Pakistan's disaster agencies do not operate there. No position on status is implied.
- **The 2026 season stops at the week of 20 July.** Later weeks run past the last flood record and would wrongly count as dry. This was found from worldwide record dates before the test years were opened. The H4 budget for 2026 is 40 slots, for those eight weeks.
- **2020 is not used for training**, because the rain archive has no forecasts for it.
- **Past floods count only once an article about them was published**, so late reports cannot leak in.
- **Rivers:** the six largest forecast points in each district. Flood levels below 5 m³/s are treated as 5, so a trickle in a dry stream does not look like a record flood.
- **Rain:** every fourth row of the grid (0.2°), close to the forecast's own detail.
- **The simple baseline gets its better version**, chosen on 2023 like everything else.
- **Population is used only for scoring**, never as a model input.
- **The timing rule was checked on 2023 and 2024** in six versions (weekly caps of 15, 20 or 30; "normal" from all seasons or the last three). The caps never mattered, so the simplest version was kept: no cap, all seasons.
- **The logistic search was widened once** after 2023 picked the strongest setting on offer. It picked the strongest again, and the search stopped there.
- **K = 20 was added** after counting floods per week and before fitting any model.

## Data

| Source | Used for | Licence |
|---|---|---|
| [Groundsource](https://doi.org/10.5281/zenodo.24553440), Google Research | Flood reports | CC BY 4.0 |
| [Google Runoff Reanalysis and Reforecast](https://sites.research.google/gr/floodforecasting/resources/), 2026 model | River forecasts | CC BY 4.0 |
| [CHIRPS-GEFS v3](https://data.chc.ucsb.edu/products/CHIRPS-GEFS/v3/), Climate Hazards Center, UC Santa Barbara | Rain forecasts | Public domain, CC BY 4.0 |
| [WorldPop 2022](https://data.humdata.org/dataset/worldpop-population-counts-2015-2030-pak), 1 km | Scoring by people reached | CC BY |
| [Pakistan boundaries](https://data.humdata.org/dataset/cod-ab-pak), UN OCHA | District shapes | CC BY-IGO |

The global river archive is about 170 GB uncompressed. The pipeline finds the 84 blocks that hold Pakistan's main rivers, keeps the Mondays it needs, and drops the rest. For rain it reads only the needed rows from each 60 MB file. No data is stored in this repository.

## Limits

- **News is a noisy record.** Google's own review found about 60% of reports had both place and date exactly right. Remote districts are under-reported, so "no report" does not mean "no flood".
- **Reporting grew over time.** There are far more reports from 2022 onwards than before.
- **River forecasts were re-run after the fact.** Google says its model was trained mainly on 1980–2023 records. The training years here overlap that; the test years do not.
- **The test is one full monsoon and part of another.** The flood records end on 1 August 2026, before the usual August peak, so 2026 counts only eight weeks.
- **Five slots cannot cover a national disaster.** The best possible coverage is shown beside every result.

## Deviations

None so far.

## Tests

`uv run pytest` checks, among other things, that no later forecast or article reaches a decision, that no year sits in two splits, that coverage matches a hand calculation, that shuffled labels give no skill, and that the test years cannot be opened twice.
