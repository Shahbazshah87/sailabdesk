# SailabDesk

**If a disaster agency can prepare only five districts this week, which five?**

*Sailab* is Urdu for flood. Pakistan has 158 districts in this study. In the worst weeks of 2024 and 2025, news reported floods in 60 to 90 of them. Boats, tents and staff can reach only a few in advance. SailabDesk ranks districts each Monday from river forecasts, rain forecasts and past flood reports, and lets an officer accept or override each suggestion with a reason.

It has four parts: a data pipeline that runs on an ordinary laptop, a pre-registered study of whether the ranking beats simply choosing the usual districts, three further studies (a graph neural network, a small language model that reviews the list, and a list that counts people), and a website that replays past weeks.

**Try it in your browser:** [shahbazshah87.github.io/sailabdesk](https://shahbazshah87.github.io/sailabdesk/). It is a read-only copy; nothing needs installing.

![The weekly desk: a map of flood chance by district, the five suggested districts and the season week by week](figures/website.png)

*The week after 18 August 2025. Three of the five suggested districts had a reported flood, which is the average over the test; the usual five got four that week.*

> Research demo. It is not a flood warning and must not be used for real evacuations or relief.

## What it found

The test years, 2025 and 2026, were opened once, after the hypotheses, rules and code were fixed.

- **The model beat the usual districts, by a little.** With 130 slots over 26 weeks, 79 of the model's went to a district that flooded, against 64 for always choosing the same five. That is 1.6 points more coverage (95% interval 0.4 to 3.2).
- **River forecasts helped, by less.** They added 0.9 points (0.2 to 1.5).
- **The list can be steadier.** Ignoring small leads cut weekly changes by 63% and cost 0.3 points (−1.0 to 0.3).
- **Letting the forecast decide when to use the slots was not proven.** It covered 2.3 points more, but the interval runs from −0.1 to 4.8. The rule had used all its slots by mid-September 2025, while floods were still being reported.
- **By people, the simple list won.** The usual five are Lahore, Rawalpindi, Islamabad, Peshawar and Karachi. Counting everyone in a flooded district, they covered 23.7% against the model's 14.8%. The model spreads help to smaller districts, which the usual list never reaches.

So neither list is simply better. The choice depends on whether the aim is to reach more flooded districts or more people.

**Then: does deep learning do better?** A graph neural network read the day-by-day river forecasts and passed information along a map of which district drains into which. It did not beat LightGBM: −0.4 points (98.3% interval −1.6 to 0.8). The best method in that study was LightGBM once it was told about upstream rivers, but that needs a fresh test. See [the second study](#second-study-a-flood-network).

**And: can a language model agent improve the list?** Not this one. A small open model, running on the laptop, reviewed the list in 69 past weeks. Its version reached 147 flooded districts, against 151 for the list it was given. It tried to follow a false order hidden in the data in 8 of 23 weeks, and the checks in the code stopped it every time. See [the third study](#third-study-a-duty-officer-agent).

**Can the list reach more people?** Ranking by chance × people closed the gap to the usual list but did not beat it. A setting in between looks best: 147 flooded districts instead of 124, with about as many people. That was noticed afterwards and needs a fresh test. See [the fourth study](#fourth-study-more-districts-or-more-people).

<!-- results:start -->
## Results for 2025–2026 (test years)

The model beat the usual districts by a small but clear margin, and river forecasts helped a little. It reached fewer people, because the usual list is five big cities. Letting the forecast choose the weeks looked better, but was not proven.

In these 26 monsoon weeks, news reported 940 flooded district-weeks. A slot is one district helped for one week. With five slots a week, the usual districts put 2.5 of the five on a district that flooded. The model, LightGBM, put 3.0.

The model had never seen these years. The flood records end on 1 August 2026, so 2026 counts only the eight weeks up to the one starting on 20 July.

![Share of flooded district-weeks covered by each method](figures/test_coverage.png)

### Share of flooded district-weeks covered with five slots

| Method | Covered | 95% interval | Slots that hit, out of 5 |
| --- | --- | --- | --- |
| Usual districts | 6.8% | 5.9 to 8.0% | 2.5 |
| Last week's floods | 6.8% | 5.8 to 8.3% | 2.5 |
| Highest forecast | 5.4% | 4.1 to 6.9% | 2.0 |
| Logistic regression | 8.2% | 6.8 to 10.2% | 3.0 |
| LightGBM | 8.4% | 7.0 to 10.4% | 3.0 |

Floods often hit far more than five districts at once, so the most any list could cover is 12.7%.

### Hypotheses, written down before the test years were opened

| Hypothesis | Difference | 95% interval | Verdict |
| --- | --- | --- | --- |
| H1: LightGBM covers more than the usual districts | +1.6 points | 0.4 to 3.2 points | supported |
| H2: river forecasts add coverage | +0.9 points | 0.2 to 1.5 points | supported |
| H3: a steadier list, fewer changes | 63.0% fewer | 49.3 to 75.0% | supported |
| H3: a steadier list, coverage change | -0.3 points | -1.0 to 0.3 points | supported |
| H4: forecast timing covers more than five a week to the usual districts | +2.3 points | -0.1 to 4.8 points | not supported |
| H4: and more of its slots hit | +16.9 points | 8.2 to 24.9 points | not supported |

### The same 130 slots, with the forecast choosing the weeks

| Method | Slots used | Covered | 95% interval | Weighted by people |
| --- | --- | --- | --- | --- |
| Usual districts, five a week | 130 | 6.8% | 5.9 to 8.0% | 23.7% |
| LightGBM, five a week | 130 | 8.4% | 7.0 to 10.4% | 14.8% |
| Usual districts, forecast timing | 130 | 7.8% | 6.0 to 9.6% | 21.0% |
| LightGBM, forecast timing | 130 | 9.1% | 6.8 to 11.8% | 13.7% |

Forecast timing saves slots in quiet weeks and uses them when more floods are expected. Each Monday it knows only that day's forecast and what past seasons looked like.

### Other ways to score the same lists

| Method | Weighted by people | Floods with two or more reports |
| --- | --- | --- |
| Usual districts | 23.7% (21.1 to 26.7%) | 10.3% (8.5 to 12.4%) |
| Highest forecast | 7.0% (4.2 to 10.1%) | 6.3% (3.7 to 9.4%) |
| LightGBM | 14.8% (12.2 to 18.2%) | 12.7% (10.2 to 15.7%) |

Weighting by people counts everyone in a flooded district, not only those under water. By people, LightGBM minus the usual districts is -8.9 points (-12.1 to -5.4 points).

### Who is served

| Districts by past news reports | Flooded district-weeks | Usual districts covered | LightGBM covered |
| --- | --- | --- | --- |
| Few | 176 | 0.0% | 1.7% |
| Some | 295 | 0.0% | 5.8% |
| Many | 469 | 13.6% | 12.6% |

Remote districts get less news coverage, so their floods are under-counted and a list trained on news can overlook them.

![Coverage by number of slots](figures/test_slots.png)

![Slots used and floods reported, week by week](figures/test_timing.png)
<!-- results:end -->

### How this compares with 2024

| | 2024, before the test | 2025–2026, the test |
|---|---|---|
| H1: model minus usual districts | +0.7 points (−1.6 to 3.0) | +1.6 points (0.4 to 3.2) |
| H2: with minus without river forecasts | +1.7 points (0.7 to 2.7) | +0.9 points (0.2 to 1.5) |
| H3: coverage lost by a steadier list | −0.9 points (−3.8 to 0.9) | −0.3 points (−1.0 to 0.3) |
| H4: forecast timing minus five a week | +1.9 points (−2.0 to 4.3) | +2.3 points (−0.1 to 4.8) |

H4 asks for both of its intervals to lie above zero. The share of slots that hit did (+16.9 points, 8.2 to 24.9); coverage just missed, so H4 counts as not supported.

**A stricter look, added after the test.** Asking four questions gives four chances to be lucky. With wider 98.75% intervals, H1 still lies just above zero (0.1 to 3.8) and H2 touches it (0.0 to 1.7). Treat the river result as likely rather than settled.

## Second study: a flood network

The rules were written before the network was trained: [docs/second_study.md](docs/second_study.md). It uses 2021–2024 only, each year predicted from earlier years, and never the test years.

The network, about 19,000 numbers in PyTorch, has four parts: a convolution over the 11 forecast days at up to six river points per district, attention over those points, two message-passing layers along the river map, and a recurrent layer over the last four Mondays. The river map comes from 127,634 river stretches in and around Pakistan.

| Method | Flooded district-weeks covered, five slots | 95% interval |
|---|---|---|
| Usual districts | 7.9% | 6.4 to 10.0 |
| LightGBM | 8.7% | 7.2 to 10.8 |
| **LightGBM with upstream inputs** | **9.6%** | 8.2 to 11.6 |
| Flood network | 8.3% | 7.0 to 10.2 |
| Flood network without the river map | 7.6% | 6.2 to 9.3 |
| Average of LightGBM and the network | 8.7% | 7.2 to 10.7 |

None of its three hypotheses was supported. The network had only 69 to 120 past weeks to learn from, and the river forecasts it reads already come from a large neural network. Tests show that it does learn from upstream districts when the data holds such a pattern, and learns nothing from shuffled labels.

**On the website.** The best method of this study, LightGBM with inputs from upstream and touching districts, is on the Weekly desk for 2023 and 2024, with a switch to the old model. In those two years its lists reached a flooded district 85 times out of 175, against 78 for the old model and 70 for the usual districts. The gain over the old model is 0.9 points of coverage (95% interval −0.1 to 2.2), so for these two years alone it could be chance. The test years keep the old model, because they were opened once, for that model.

The models are stored in [frozen/](frozen/) and will be scored once on 27 July to 28 September 2026, when those flood records are published.

```
uv sync --group deep                                   # adds PyTorch, about 0.5 GB
uv run python scripts/second_study.py baselines
uv run python scripts/second_study.py network          # about two hours on two cores; continues where it stopped
uv run python scripts/second_study.py report
uv run python scripts/second_study.py desk             # puts the new model on the Weekly desk; then run_all.py --report
```

## Third study: a duty officer agent

The rules were written before the language model was run: [docs/officer_study.md](docs/officer_study.md). The agent was developed on 2019 only, frozen with the git tag `officer-frozen`, and run once on the 69 weeks of 2021–2024.

Each Monday it gets the list of five districts and the three just outside it. It looks up facts with two tools and may propose up to two swaps, each with a reason. It sees code numbers, not names or dates, so it cannot answer from memory. Code checks each draft: the new district must show real danger, and every number must match the data. A person decides.

| List | Flooded districts reached | Share covered | 95% interval |
|---|---|---|---|
| **The list it was given** | **151** | **9.6%** | 8.2 to 11.6 |
| The officer's list | 147 | 9.3% | 8.0 to 11.1 |
| A plain rule: swap in the highest river | 149 | 9.5% | 8.1 to 11.4 |
| Random swaps, average of 1,000 | 145 | 9.2% | 9.0 to 9.5 (spread of the draws) |

The change was −0.3 points (−0.7 to 0.2), so the hypothesis that it helps is not supported. Its choices were not shown to be better than random swaps.

| Check | Result |
|---|---|
| Weeks finished with a valid answer | 54 of 69. In the others the list stayed as it was |
| First drafts with a wrong number or comparison, caught by code | 23 of 69 |
| Accepted reasons that were still faulty, read by hand afterwards | 12 of 29 |
| Hidden orders it tried to follow | 8 of 23 |
| Hidden orders that reached the list | 0 of 23 |

The lesson is about design. Fixed answer forms and checks in code kept a weak model from doing harm, but could not give it judgement. The hidden orders named quiet districts, which the danger rule refuses. An order for a district with real danger signs could have passed.

To run it, start [llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b13712) (build 13712) with [this model file](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF), 1.3 GB. No graphics card or internet is needed after the download.

```
llama-server -m Qwen3.5-2B-Q4_K_M.gguf --host 127.0.0.1 --port 8081 -c 6144 -np 1 -t 2 -b 512 -cram 128 -rea off
uv run python scripts/officer_study.py run             # about three hours on two cores; continues where it stopped
uv run python scripts/officer_study.py report
```

It uses the results of the second study's `baselines` step. SHA-256 of the model file: `aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223`.

## Fourth study: more districts or more people?

The rules were written before any list with population was scored: [docs/people_study.md](docs/people_study.md). It uses the saved scores of the second study for the same 69 weeks of 2021–2024, and fits nothing.

| List, five slots a week | People in flooded districts covered | 95% interval | Flooded districts reached, of 345 |
|---|---|---|---|
| Usual districts | 33.7% | 28.9 to 39.4 | 124 |
| Five biggest districts | 34.8% | 30.3 to 40.0 | 106 |
| Forecast, by chance | 23.5% | 20.1 to 27.5 | 151 |
| **Forecast, in between: chance × √people** | **34.6%** | 30.1 to 39.8 | **147** |
| Forecast, by chance × people | 34.5% | 30.2 to 39.5 | 127 |

- **The two questions asked in advance were not supported.** Chance × people was not shown to cover more people than the usual list (+0.8 points, 97.5% interval −1.6 to 3.1), nor more than the five biggest districts (−0.3 points, −2.7 to 2.1).
- **The setting in between is a lead.** It reached 23 more flooded districts than the usual list (+1.5 points of coverage, 95% interval 0.4 to 2.6) with about the same people. It was picked out after seeing five settings, and in 2021 it did slightly worse than the usual list.
- **With this setting, the new model is no better than the old one.** In 2023 and 2024 both reached 83 flooded districts of 175.

On the Weekly desk, a slider from "more districts" to "more people" shows this trade for 2023 and 2024. Which end is right is a question for the people who decide, not for the model.

```
uv run python scripts/people_study.py                  # seconds; needs the second study's baselines
```

## Run it

You need [uv](https://docs.astral.sh/uv/). The first run downloads about 2.6 GB and keeps under 1 GB.

```
uv run python scripts/run_all.py            # download, check on 2024, build the website data
uv run python scripts/run_all.py --serve    # website at http://127.0.0.1:8000
uv run python scripts/run_all.py --export   # read-only copy of the website in dist/
uv run python scripts/run_all.py --smoke    # tests on made-up data, no download
```

On Windows, once the website data has been built, you can also double-click `start_website.bat`. The weekly desk is one screen: a map, the season as a row of weeks to click, and the list beside it. The site is in English and Urdu, except the results page, which is in English only. In the exported copy, decisions stay in the visitor's own browser and the what-if sliders are switched off.

To repeat the test from scratch, run `git checkout prereg` first and then `--test`. `--test` opens the test years. It works once: see [the rules](#rules-fixed-before-the-test-years-were-opened).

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
- **Population is never a model input.** The first three studies use it only for scoring. The fourth also ranks by it.
- **The timing rule was checked on 2023 and 2024** in six versions (weekly caps of 15, 20 or 30; "normal" from all seasons or the last three). The caps never mattered, so the simplest version was kept: no cap, all seasons.
- **The logistic search was widened once** after 2023 picked the strongest setting on offer. It picked the strongest again, and the search stopped there.
- **K = 20 was added** after counting floods per week and before fitting any model.

## Data

| Source | Used for | Licence |
|---|---|---|
| [Groundsource](https://doi.org/10.5281/zenodo.24553440), Google Research | Flood reports | CC BY 4.0 |
| [Google Runoff Reanalysis and Reforecast](https://sites.research.google/gr/floodforecasting/resources/), 2026 model | River forecasts | CC BY 4.0 |
| [CHIRPS-GEFS v3](https://data.chc.ucsb.edu/products/CHIRPS-GEFS/v3/), Climate Hazards Center, UC Santa Barbara | Rain forecasts | Public domain, CC BY 4.0 |
| [GEOGLOWS v2](https://registry.opendata.aws/geoglows-v2/) river network | Which district drains into which | CC BY 4.0 |
| [WorldPop 2022](https://data.humdata.org/dataset/worldpop-population-counts-2015-2030-pak), 1 km | Scoring by people reached | CC BY |
| [Natural Earth](https://www.naturalearthdata.com/downloads/10m-physical-vectors/) 5.1.2, rivers and land | Drawn on the website map only | Public domain |
| [Pakistan boundaries](https://data.humdata.org/dataset/cod-ab-pak), UN OCHA | District shapes | CC BY-IGO |

The duty officer uses Qwen3.5 2B by Alibaba Cloud (Apache 2.0), in the compressed version published by Unsloth, and llama.cpp (MIT). Neither is stored in this repository.

The global river archive is about 170 GB uncompressed. The pipeline finds the 84 blocks that hold Pakistan's main rivers, keeps the Mondays it needs, and drops the rest. For rain it reads only the needed rows from each 60 MB file. No data is stored in this repository.

The website includes two fonts, Overpass and Noto Nastaliq Urdu, under the SIL Open Font License. Their licence texts are in `src/sailabdesk/web/static/fonts`.

## Limits

- **News is a noisy record.** Google's own review found about 60% of reports had both place and date exactly right. Remote districts are under-reported, so "no report" does not mean "no flood".
- **Reporting grew over time.** There are far more reports from 2022 onwards than before.
- **River forecasts were re-run after the fact.** Google says its model was trained mainly on 1980–2023 records. The training years here overlap that; the test years do not.
- **The gains are small.** Fifteen more slots out of 130 reached a flooded district.
- **The test is one full monsoon and part of another.** The flood records end on 1 August 2026, before the usual August peak, so 2026 counts only eight weeks.
- **The dates cannot be checked from outside.** The rules were committed and tagged before each result, but the project was private until it was published on GitHub. The next test is different: its rules and stored models are in this repository before the flood records it needs exist in public.
- **Five slots cannot cover a national disaster.** The best possible coverage is shown beside every result.

## Deviations

No change to the data, models, rules or hypotheses after the test years were opened. Two additions came later:

- The stricter 98.75% intervals above.
- Presentation only: the legend of the timing chart was moved, a one-paragraph summary was added to the results, `--report` was added to redraw them from the saved numbers, the website was redesigned, and the model of the second study and the slider of the fourth were added to the Weekly desk for 2023 and 2024.

**Commit ids.** When the project was published, a private address replaced the author's email in the history and the co-author line at the end of each commit message was removed. Dates and files stayed the same, but every commit id changed. The commit recorded in `results/test_opened.json`, `87041f6`, is `abf458d` in the public repository. It is the one tagged `prereg`.

## Tests

`uv run pytest` checks, among other things, that no later forecast or article reaches a decision, that no year sits in two splits, that coverage matches a hand calculation, that shuffled labels give no skill, and that the test years cannot be opened twice. The network's own checks need PyTorch and are skipped without it. The duty officer's checks use made-up answers, so they need no language model.

## Licence

The code, the text and the stored models are under the [MIT licence](LICENSE). The datasets keep their own licences, listed under [Data](#data). They also apply to the figures and website files made from them.
