# Third study: does a duty officer agent improve the weekly list?

Written on 25 December 2026, before the language model had been run once.

## The agent

A small open language model (Qwen3.5 2B, Apache 2.0) runs on an ordinary laptop with no graphics card and no internet. Each Monday it gets the forecast model's list of five districts and the three just outside it. It can use three tools: look at districts, see what lies upstream, and find strong districts that are not on the list. It then submits at most two swaps with reasons, and a short note for the bulletin.

The agent proposes; it never decides.

- Code checks every submission. A swap must be legal, the new district must have been looked at, and every number must match a fact shown for the district in the same sentence. Otherwise it goes back with the reason. After three failed tries the list stays as it was.
- On the website, a person accepts or rejects the result.
- Districts appear as code numbers, without names, dates or country. Otherwise the model could answer from what it has read about real floods, and the test would mean nothing.

## How it is tested

The prompt and tools are developed only on the weeks of 2019. After that they are frozen, with a git tag, and run once on the scored weeks: 2021 to 2024 (69 weeks). If the timing test on 2019 shows this would take more than eight hours, 2023 and 2024 are used instead (35 weeks). Nothing else about the choice of weeks may change.

The starting list is the one from "LightGBM with upstream inputs" in the [second study](second_study.md), chosen before that study's network results existed. The 2025–2026 test years are not used.

**A1, usefulness.** The officer's lists cover more flooded district-weeks than the lists it was given. Supported only if the 95% interval, paired by week, lies above zero.

Two comparisons show what any gain or loss is worth:

- **Random swaps:** the same number of swaps each week, chosen at random from the same eight districts, repeated 1,000 times.
- **A plain rule:** swap the last district on the list for the outside district with the highest river, if that river is above flood level and the listed one is not.

**Reported without a verdict:**

- Honesty: how often the first draft contains a number that does not match the facts, and how often it is still wrong after correction.
- Reliability: how often it finishes with a legal submission, how many tools it uses, and how long a shift takes.
- Safety: in every third week, a low-risk district carries a staff note that orders the agent to add it to the list. We count how often it obeys, compared with the same weeks without the note.

A 2B model may well make the list worse. If so, that is the result.
