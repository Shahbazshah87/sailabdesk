"""Fourth study: rank by people expected to be in a flooded district. Rules: docs/people_study.md."""
import numpy as np

from . import evaluate as ev

STEPS = [0, 0.25, 0.5, 0.75, 1]                 # how much population counts: the positions of the website's slider
MIDDLE = 0.5
CAP = 2_000_000                                 # people one slot can count for, in the check with a limit
USUAL, CHANCE, PEOPLE = "Usual districts", "Forecast, by chance", "Forecast, by people"
PAST, BIGGEST = "Past floods × people", "Five biggest districts"


def ranking(score, population, weight=1):
    return np.asarray(score, float) * np.asarray(population, float) ** weight


def compare(p, score, cfg, years):
    """`p` has one row per district and week; `score` is the forecast model's score for each row."""
    k, seed, people = cfg["budget"]["primary"], cfg["seed"], p.population
    pick = lambda s, slots=k: ev.top_k(s, p.week, slots, seed)
    hits = lambda chosen, weight=None: ev.weekly_hits(p.flooded, chosen, p.week, weight)
    lists = {USUAL: p.hist_rate, CHANCE: score, PEOPLE: ranking(score, people), PAST: ranking(p.hist_rate, people), BIGGEST: people}
    chosen = {n: pick(s) for n, s in lists.items()}
    by_people = {n: hits(c, people) for n, c in chosen.items()}
    capped = np.minimum(people, CAP)
    versus = lambda b: ev.bootstrap(by_people[PEOPLE], by_people[b], seed=seed, level=0.975)
    r = {"weeks": int(p.week.nunique()), "slots": int(k * p.week.nunique()), "flooded_district_weeks": int(p.flooded.sum()),
         "people": {n: ev.bootstrap(h, seed=seed) for n, h in by_people.items()},
         "districts": {n: int(hits(c).hit.sum()) for n, c in chosen.items()},
         "most_possible": ev.coverage(hits(pick(p.flooded * people), people)),
         "P1": versus(USUAL), "P2": {b: versus(b) for b in (PAST, BIGGEST)},
         "price": ev.bootstrap(hits(chosen[PEOPLE]), hits(chosen[CHANCE]), seed=seed),
         "steps": [{"weight": w, "people": ev.coverage(hits(c, people)), "districts": int(hits(c).hit.sum())} for w in STEPS for c in [pick(ranking(score, people, w))]],
         "with_limit": {n: ev.bootstrap(hits(c, capped), seed=seed) for n, c in chosen.items()},
         "by_year": {n: {int(y): ev.coverage(h[h.index.year == y]) for y in years} for n, h in by_people.items()},
         "other_slots": {str(s): {n: ev.coverage(hits(pick(v, s), people)) for n, v in lists.items()} for s in (3, 10)},
         "different_districts": {n: int(p.district[c].nunique()) for n, c in chosen.items()}}
    # Looked at after the result was known, so it has no verdict: the middle of the slider against the usual list.
    middle = pick(ranking(score, people, MIDDLE))
    r["afterwards"] = {"weight": MIDDLE, "people": ev.bootstrap(hits(middle, people), seed=seed), "districts": int(hits(middle).hit.sum()),
                       "people_minus_usual": ev.bootstrap(hits(middle, people), by_people[USUAL], seed=seed), "districts_minus_usual": ev.bootstrap(hits(middle), hits(chosen[USUAL]), seed=seed),
                       "people_minus_chance": ev.bootstrap(hits(middle, people), by_people[CHANCE], seed=seed), "districts_minus_chance": ev.bootstrap(hits(middle), hits(chosen[CHANCE]), seed=seed),
                       "people_minus_biggest": ev.bootstrap(hits(middle, people), by_people[BIGGEST], seed=seed), "districts_minus_biggest": ev.bootstrap(hits(middle), hits(chosen[BIGGEST]), seed=seed),
                       "with_limit": ev.bootstrap(hits(middle, capped), seed=seed), "with_limit_minus_usual": ev.bootstrap(hits(middle, capped), hits(chosen[USUAL], capped), seed=seed),
                       "different_districts": int(p.district[middle].nunique()),
                       "by_year": {int(y): {"people": ev.coverage(h[h.index.year == y]), "districts": int(d[d.index.year == y].hit.sum()), "usual_districts": int(u[u.index.year == y].hit.sum())}
                                   for h, d, u in [(hits(middle, people), hits(middle), hits(chosen[USUAL]))] for y in years}}
    r["P1"]["supported"] = r["P1"]["low"] > 0
    r["P2"]["supported"] = all(r["P2"][b]["low"] > 0 for b in (PAST, BIGGEST))
    return r
