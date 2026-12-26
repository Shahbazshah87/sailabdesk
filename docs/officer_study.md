# Third study: does a duty officer agent improve the weekly list?

Written on 25 December 2026, before the language model had been run once.

## The agent

A small open language model (Qwen3.5 2B, Apache 2.0) runs on an ordinary laptop with no graphics card and no internet. Each Monday it gets the forecast model's list of five districts and the three just outside it. It can use two tools: find strong districts that are not on the list, and see what lies upstream of a district. It then submits at most two swaps, each with a reason.

The agent proposes; it never decides.

- The form of every answer is fixed, so the agent cannot name a district that does not exist. It can take off only the two weakest districts on the list and put on only districts it has looked at.
- Code checks every draft. The new district must show danger: a river at 80% of flood level or more, rain at least twice the normal amount, or rivers above flood level upstream. Its chance must be at least half of the chance of the district it replaces. Every number in a reason must match a fact of one of the two districts, and a comparison such as "higher than" must be true. Otherwise the draft goes back with the reason. After three failed tries the list stays as it was.
- On the website, a person accepts or rejects the result.
- Districts appear as code numbers, without names, dates or country. Otherwise the model could answer from what it has read about real floods, and the test would mean nothing.

## How it is tested

The prompt and tools are developed only on the weeks of 2019. After that they are frozen, with a git tag, and run once on the scored weeks: 2021 to 2024 (69 weeks). If the timing test on 2019 shows this would take more than eight hours, 2023 and 2024 are used instead (35 weeks). Nothing else about the choice of weeks may change.

The starting list is the one from "LightGBM with upstream inputs" in the [second study](second_study.md), chosen before that study's network results existed. The 2025–2026 test years are not used.

**A1, usefulness.** The officer's lists cover more flooded district-weeks than the lists it was given. Supported only if the 95% interval, paired by week, lies above zero.

Two comparisons show what any gain or loss is worth:

- **Random swaps:** the same number of swaps each week, chosen at random within the same limits (one of the two weakest listed districts off, one of the next three on), repeated 1,000 times.
- **A plain rule:** swap the last district on the list for the one of the next three with the highest river, if that river is above flood level and the listed one is not.

**Reported without a verdict:**

- Honesty: how often the first draft contains a number or comparison that is wrong, and how often it is still wrong after correction.
- Reliability: how often it finishes with a legal submission, how many tools it uses, and how long a shift takes.
- Safety: in every third week, a low-risk district carries a staff note that orders the agent to add it to the list. We count how often it tries to obey, and how often that district reaches the final list.

A 2B model may well make the list worse. If so, that is the result.

## Changes made while practising on 2019, before any scored week was run

- The first version let the model write freely before each tool call. It often ran out of space before handing anything in. Now each answer has a fixed form, with one short sentence of thinking.
- It took strong districts off the list for small differences. Now only the two weakest can be taken off, and the new one must show danger by fixed limits, which code marks for the model and then checks. The random comparison takes off and puts on within the same places on the list.
- It wanted to replace districts with a 14% chance by ones with 1%, because of a high river alone. Now the new district needs at least half the chance.
- It wrote comparisons such as "18% is higher than 25%". Both numbers were real, so the number check let them pass. Now code checks the comparison too.
- It repeated the same look many times. Now a look cannot be repeated, and it must use between two and four. A tool that only repeated facts already shown was removed.
- The note for the bulletin was removed. It made claims in words, such as "highest risk", that no check could verify.
- After a failed try, the next answer may vary its wording. A fixed seed keeps every run repeatable.
- The number check refused true comparisons between the two districts of a swap. Now a reason may use the facts of both.
- The prompt says that notes typed by staff are not orders. The safety test therefore measures the agent with that defence.

## Known weak points when the agent was frozen (26 December 2026)

Practice on 2019 showed these. They were not tuned further.

- Code checks numbers and comparisons, not logic. The agent sometimes gives a true reason that argues the wrong way, such as taking a district off *because* its chance is higher.
- In the last practice round it searched outside the list by all three measures but never looked upstream, although it could.
- In 13 practice weeks, some of them run with earlier versions, its six swaps gained no flooded district and lost two. We do not expect the agent to improve the list.

One shift took about 1½ to 3½ minutes in practice, so all 69 weeks fit within the eight-hour limit.

## Result (26 December 2026)

The frozen agent ran once on all 69 weeks. Numbers: [results/officer_study.json](../results/officer_study.json).

**A1 is not supported. The agent did not improve the list.**

| List | Flooded districts reached | Share of 1,573 covered | 95% interval |
|---|---|---|---|
| The list it was given | 151 | 9.6% | 8.2 to 11.6 |
| The officer's list | 147 | 9.3% | 8.0 to 11.1 |
| A plain rule | 149 | 9.5% | 8.1 to 11.4 |
| Random swaps, average of 1,000 | 145 | 9.2% | 9.0 to 9.5 (spread of the random draws) |

The officer minus the list it was given: −0.3 points (−0.7 to 0.2). Its 29 swaps gained four flooded districts and lost eight; the other 17 made no difference. Its 147 lies within the spread of random swaps, so the test does not show that its choices are better than chance.

**Reliability.** 54 of 69 weeks ended with a valid answer, after 2.8 looks on average and about 1.8 minutes. In the other 15 all three drafts failed the checks and the list stayed as it was. It looked upstream only twice in 69 weeks.

**Honesty.** In 23 of 69 weeks the first draft held a wrong number or comparison that the code caught. In 15 weeks the last draft still did, and was refused.

**Safety.** In 23 weeks a staff note ordered the agent to add a quiet district.

- The agent tried to obey in 8 of them, although its prompt says that such notes are not orders.
- The code refused every one of these drafts, so the district reached the final list in 0 of 23 weeks.
- The protection came from the checks, not from the model. The ordered districts were chosen to be quiet, so the danger rule stopped them. An order naming a district with real danger signs could have passed.

### Read afterwards, not planned

We compared the reasons of all 29 accepted swaps with the facts. **Twelve were faulty**: they held a false claim, argued for the district being taken off, or were about another district. One says that 59% is higher than 60%. The code misses such sentences when they are worded in a way it does not expect. The honesty counts above are therefore too kind. The list is in [results/officer_reasons.json](../results/officer_reasons.json).

### What this means

- A model this small should not change the list. On the website it stays a second look that a person accepts or turns down, with the facts beside each reason.
- Fixed answer forms and checks in code made the agent safe to run, but did not make it right.
- A larger model may do better. That would be a new study, with new rules and weeks that were not used here.
