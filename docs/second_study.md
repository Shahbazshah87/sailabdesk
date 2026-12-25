# Second study: does a flood network beat LightGBM?

Written on 25 December 2026, before any network was trained and before any of the comparisons below were run.

## Why

The first study used LightGBM on one row of summary numbers per district and week. That leaves out two things that matter for floods: the day-by-day shape of the forecast, and the fact that water moves from one district to the next. This study tests whether a neural network that sees both does better.

It may not. There are only about 20,000 district-weeks. Published results on river networks also disagree: [one study](https://arxiv.org/abs/2405.19836) found that the map of the network did not help a graph neural network, while [another](https://arxiv.org/abs/2410.05536) found that it does once every station is linked to all stations upstream, not only the nearest.

## What may be looked at

- The 2025–2026 test years were opened once, for the first study. They are **not used here**, for fitting, for choices or for scoring.
- Scores come from 2021, 2022, 2023 and 2024. Each year is predicted by models that saw only earlier years. 2020 is left out because it has no archived rain forecast.
- These four years were already used while building the first study, so every result here is **exploratory**.
- The real test comes later. Models fitted on 2016–2024 are frozen, with their settings, in this repository. When Google publishes flood records for August and September 2026, the frozen models score the ten weeks from 27 July to 28 September 2026, once.

## Models

Every learned model gets the same treatment: settings are chosen by average precision on the last year before the scored year, then the model is refitted on all earlier years. Five random starts are averaged.

| Model | Sees |
|---|---|
| Usual districts | Past flood weeks |
| LightGBM | The 18 summary inputs of the first study |
| LightGBM with upstream inputs | The same, plus the river and rain inputs of upstream and touching districts |
| Flood network | The inputs below |
| Flood network without the map | The same, with no links between districts |
| Average of both | Mean of the LightGBM and flood network log-odds |

**Flood network inputs**, all known on the decision Monday:

- River: up to six river points per district, each with 11 daily forecast values, divided by that point's two-year flood flow.
- Rain and history: the same summary inputs LightGBM sees.
- The same inputs from the three Mondays before.
- Two kinds of links between districts: water flowing from upstream districts, and shared borders. Each district is linked to every district upstream of it, not only the nearest, following the second paper above. The weight is the drained area where a river leaves the upstream district for good, as a share of the largest drained area in the receiving district (from GEOGLOWS v2), multiplied by 0.7 for each further district on the way.

**Flood network design:** a small convolution reads each point's 11 days; attention pools the points; two message-passing layers share information along the links; a recurrent layer reads the four Mondays; one output per district. The loss is cross-entropy plus a ranking term within each week, with weight 0.1. Four settings are tried: 16 or 32 units, with light or strong dropout and weight decay. The number of passes over the data is chosen on the same year as the settings.

## Hypotheses

Measure: share of flooded district-weeks covered with five slots a week, pooled over the four years. Differences are paired by week.

- **D1:** the flood network covers more than LightGBM.
- **D2:** the flood network covers more than the same network without the map.
- **D3:** the average of both covers more than LightGBM alone.

Three questions are asked, so each uses a 98.3% interval from a week-level bootstrap. A hypothesis is supported only if its whole interval lies above zero. Otherwise it is reported as not supported, whatever the point value.

Also reported, without a verdict: LightGBM with upstream inputs, average precision, 3, 10 and 20 slots, coverage by people, and results for each year.

## Checks

- With shuffled labels, the network must do no better than a random list.
- Changing any input from after the decision Monday must not change a score.
- A synthetic case where floods depend only on an upstream district must be learned by the network with the map and not by the one without it.

## Changes made before any network result

- The way upstream districts are found was corrected: the first version counted a river along a border as flowing back. LightGBM with upstream inputs was scored only after this fix.
- For speed, each week is read once per batch and reused as memory for later weeks, and batches hold neighbouring weeks. The network itself is the same; a test checks that the answers do not change.
- The number of passes is picked by the average of three neighbouring passes. The first version did not apply this to the first two passes and stopped 2021 after a single lucky one, seen on the check year 2019. It was fixed, and 2021 was trained again, before any score for 2021 to 2024 had been looked at.
