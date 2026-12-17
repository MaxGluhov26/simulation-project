# Queuechella: a festival simulation

**Where does a music festival break, and which fix is worth the money?**

*A Simulation course project · Ben-Gurion University of the Negev · 2026*

![Event graph of the festival simulation](docs/diagrams/event_graph.png)

---

## The short version

A music festival had 1,000,000 NIS to spend on improvements, and seven proposals on the table. Instead of guessing, I built a discrete-event simulation of both festival days in Python, found where the day falls apart, and then compared every combination of the proposals that fits the budget.

Short version of the answer: the gate is the real problem. Fix it, and the rest of the money starts to work.

| | |
|---|---|
| **Tools** | Python (NumPy, pandas, SciPy, matplotlib, openpyxl) · pytest · Jupyter · Graphviz for the diagrams |
| **Skills** | Discrete-event simulation · input modelling and goodness-of-fit tests · random-variate generation · variance reduction (common random numbers) · ranking and selection · verification and testing |

## What I found

- **The entrance is the bottleneck.** Five clerks get through about 70 groups an hour, but up to 170 groups an hour show up in the morning. Groups wait about two and a half hours on average, and roughly one in six people who come never gets in.
- **Abandoned queues hurt satisfaction the most.** Every abandonment happens at body art, where two artists can't keep up. The points lost there wipe out almost everything the photo booth adds.
- **Show lengths are not normal.** The sample is clearly left-skewed (skewness about -0.54). The normal fit gets rejected, so I modelled show length with a Gumbel-min distribution. It passes the bootstrap KS test (p = 0.31), and the Q-Q plot follows the line in the tails too.
- **Friend-group arrivals look exponential**, with a rate of about 0.73 groups a minute.
- **Food barely matters** for the scores here. Disliked dishes cost about 0.04 points per person, so the kitchen proposal had little to work on.

## What I'd recommend

**Automatic gates + a marketing campaign + welcome bags**, for the full 1,000,000 NIS.

Compared with the current plan, this option improves all three goals at once:

| Metric | Change vs. the current plan |
|---|---|
| Average satisfaction (0–10) | from 5.4 to 6.6 (about +1.2 points) |
| Total income | about +36% (+0.73M NIS) |
| Visitors admitted | about +42% (+1,120 people) |

Every confidence interval stays well away from zero. The plan came out on top among the five finalists in Rinott's selection procedure (P* = 0.95), and it stayed first under all four weightings I tried.

Each part does a different job. Automatic gates clear the bottleneck on their own. Welcome bags lift satisfaction without needing the queues fixed. Marketing alone does almost nothing, because extra arrivals just make the gate queue longer. Behind the automatic gates, though, those extra arrivals turn into paying visitors.

## How it works

The festival runs for two days, 09:00 to 20:00. Each visitor is a group that moves together, and satisfaction is tracked per person.

- Three visitor types: friend groups of 3 to 6, couples, and singles, each with its own arrival process and itinerary.
- Venues: an entrance with five clerks, three stages (a main stage with timed shows, a side stage, and a DJ stage), four stations (photo, charging, merch, body art), and a food court.
- One event queue on one clock. Every event is a small class, and the event graph and flowcharts in `docs/diagrams` follow the code one to one.
- Each random number comes from a uniform draw, using the generators in `festival_sim/sampler.py`.

The model is checked by tests that compare each generator with its theoretical mean, confirm that a run replays exactly from its seed, and confirm that the books balance: everyone who arrives either gets in or is turned away, and the satisfaction changes add up to the final average.

## The experiments

With 42 feasible combinations of the seven proposals, I compared them in three stages:

1. **Screening.** All 42 combinations on the same random seeds (common random numbers), to shortlist five.
2. **Rinott's two-stage procedure** on the shortlist, to pick the best plan with a stated confidence.
3. **Paired comparisons** of the winner against each finalist and against the current plan, with Bonferroni-adjusted intervals.

## Repo map

| Folder | What's inside |
|---|---|
| [`festival_sim/`](festival_sim/) | The simulation package: `config.py` (all parameters), `sampler.py` (random generators), `entities.py` (visitors, venues, stations), `simulation.py` (the engine and the event classes), `experiments.py` (alternatives, screening, Rinott, comparisons), `input_analysis.py` (KS tests for the fitted distributions) |
| [`tests/`](tests/) | Tests for the generators, reproducibility, and the bookkeeping |
| [`scripts/`](scripts/) | `make_diagrams.py` (event graph and flowcharts) and `export_presentation_data.py` |
| [`docs/diagrams/`](docs/diagrams/) | The event graph and the event-handling flowcharts (SVG and PNG) |
| [`presentation/`](presentation/) | A short HTML slide deck about the project. Open `index.html` in a browser. |
| [`data/`](data/) | The sample data used to fit the input distributions |
| `Festival_Simulation.ipynb` | The full analysis notebook: input modelling, verification, experiments and the recommendation |

## Run it yourself

```bash
pip install -r requirements.txt
pytest                                  # run the tests
python scripts/make_diagrams.py         # regenerate the diagrams (needs Graphviz `dot`)
```

The notebook has the full write-up, with the flowcharts, assumptions, and every table behind the numbers above.
