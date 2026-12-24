# SailabDesk

**If a disaster agency can prepare only five districts this week, which five?**

*Sailab* is Urdu for flood. Pakistan has 158 districts in this study, and in a bad monsoon week 20 to 40 of them flood. Boats, tents and staff can reach only a few in advance. SailabDesk ranks districts each Monday from river forecasts, rain forecasts and past flood reports, and lets an officer accept or override each suggestion with a reason.

It has three parts: a data pipeline that runs on an ordinary laptop, a pre-registered study of whether the ranking beats simply choosing the usual districts, and a website that replays past weeks.

> Research demo. It is not a flood warning and must not be used for real evacuations or relief.

<!-- results:start -->
*Results appear here after `scripts/run_all.py` finishes.*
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
| Test, opened once | 2025–2026 |

**Methods compared**

1. *Usual districts*: always those with the most past flood weeks.
2. *Last week's floods*: districts flooded last week first.
3. *Highest forecast*: rank by forecast rain and river level, with no learning.
4. *Logistic regression.*
5. *LightGBM.*

Intervals come from resampling whole weeks 10,000 times, because districts flood together.

## Hypotheses

Written on 24 December 2026, before any model was fitted to the rain or river data.

- **H1.** With five slots, LightGBM covers more flooded district-weeks than the usual districts.
- **H2.** Adding river forecasts covers more than the same model with only rain and history.
- **H3.** Changing the list only when a newcomer is clearly ahead cuts weekly changes by at least 20% and loses less than 2 points of coverage.

H1 and H2 count as supported only if the 95% interval lies above zero. H3 needs the interval to clear both limits.

### Rules, fixed before the test years were opened

- Settings are chosen on 2016–2024 only.
- `testlock.py` opens the test years once. It refuses if the hypotheses are not committed and tagged, if code has changed since then, or if the years were already opened.
- Any later change is listed under Deviations.
- A failed hypothesis is reported as failed.

What was already known at that point: the number of flood reports per year, including 2025 and 2026, from checking that the data was usable. No forecast or model result for those years had been seen.

## Judgement calls

- **Which district a report belongs to:** the one holding at least half its area. Province-sized reports drop out. 7,960 of 8,256 reports were kept; most of the rest lie across the border.
- **Karachi is one district**, because news says "Karachi", not its city districts.
- **Jammu and Kashmir and the Siachen Glacier are left out**, because Pakistan's disaster agencies do not operate there. No position on status is implied.
- **2020 is not used for training**, because the rain archive has no forecasts for it.
- **Past floods count only once an article about them was published**, so late reports cannot leak in.
- **Rivers:** the six largest forecast points in each district. Flood levels below 5 m³/s are treated as 5, so a trickle in a dry stream does not look like a record flood.
- **Rain:** every fourth row of the grid (0.2°), close to the forecast's own detail.
- **The simple baseline gets its better version**, chosen on 2023 like everything else.
- **Population is used only for scoring**, never as a model input.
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
- **Two test monsoons are few**, and 2026 reports may still be incomplete.
- **Five slots cannot cover a national disaster.** The best possible coverage is shown beside every result.

## Deviations

None so far.

## Tests

`uv run pytest` checks, among other things, that no later forecast or article reaches a decision, that no year sits in two splits, that coverage matches a hand calculation, that shuffled labels give no skill, and that the test years cannot be opened twice.
