# Queuechella: where does a music festival break?

A festival had 1,000,000 NIS to spend on improvements and seven ideas to choose from. I simulated both festival days in Python, found where the day falls apart, and compared every combination of ideas that fits the budget.

**My answer: buy automatic ticket gates, a marketing campaign and welcome gift bags.**

| Over one weekend | Today | With my plan |
|---|---|---|
| People turned away at the gate | about 530 | **0** |
| Visitors admitted | about 2,700 | **about 3,820** (+42%) |
| Income | about 1.99M NIS | **about 2.72M NIS** (+36%) |
| Average satisfaction (0 to 10) | 5.4 | **6.6** |

Three honest footnotes. The satisfaction gain comes from the gift bags, which the assignment defines as raising everyone's starting score from 5 to 6.5. And the plan fixes the gate but not the body-art tent, where more groups now give up on the line (about 400 today, about 650 with the plan). The gate wait is much shorter, not gone: the average falls from about 150 minutes to 32, and one group in ten still waits more than 77.

![People waiting at the entrance, today and with the recommended plan](docs/figures/gate_queue.png)

**Read more:** [the full analysis notebook](Festival_Simulation.ipynb) · [a short slide deck (PDF)](presentation/queuechella-slides.pdf) · [the simulation code](festival_sim/)

## The problem is the front door

Five clerks can let in about 70 groups an hour, but around 170 groups an hour show up in the morning. The groups who do get in have waited about two and a half hours on average, and about one in six people never get in at all.

Automatic gates fix that on their own. Marketing alone adds only about 100 visitors, because new arrivals mostly join the same stuck queue. Put it behind faster gates and it adds about 660.

A few other things I learned:

- Every abandoned queue in today's festival is at body art. Two artists can't keep up.
- A better kitchen barely changes anything. Disliked food costs about 0.04 satisfaction points per person.
- More body-art artists only partly help. It would take about seven to get the give-ups back to today's level.
- Bigger stages cost the most and add almost no visitors.

## How I picked the plan

There are 42 combinations that fit the budget. Simulations are random, so I didn't want to crown a winner that just got a lucky weekend.

1. **Screen all 42** on the same 20 simulated weekends, so every plan faces the same crowd (common random numbers). Keep the best five.
2. **Pick the winner** with Rinott's procedure, which decides how many extra runs each finalist needs to be 95% sure of choosing the best one, as long as it leads by a meaningful margin.
3. **Measure the gap** between the winner, the other finalists and today's setup, using confidence intervals that account for making many comparisons at once (paired t with Bonferroni).

To rank plans I combined satisfaction (40%), income (40%) and visitors (20%) into one score. Those weights are my own choice, so I tried four other weightings. The same plan came first every time.

## Don't assume it's a bell curve

The simulation needs to know how long concerts last. A normal distribution is the obvious guess, and it fails a goodness-of-fit test on the sample data: the show lengths lean to one side. A left-skewed distribution (Gumbel-min) passes, so I used that. Gaps between arriving friend groups fit an exponential distribution.

## Under the hood

The engine is a discrete-event simulation I wrote from scratch: the clock jumps from one event to the next (someone arrives, a show ends, a group gives up on a line). Visitors are friend groups, couples and singles, each with their own route through the gate, three stages, four stations and a food court.

![How a visitor moves through the festival](docs/diagrams/overview.png)

The [event graph](docs/diagrams/event_graph.png) and flowcharts in [`docs/diagrams`](docs/diagrams/) show the logic in detail. The tests check the random-number generators against their expected values, that a run replays exactly from its seed, and that the books balance: everyone who arrives either gets in or is turned away.

**Built with:** Python (NumPy, pandas, SciPy, matplotlib), pytest, Jupyter, Graphviz.

## Run it yourself

You need Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate                       # Windows: .venv\Scripts\activate
pip install -r requirements.txt

pytest                                          # run the tests
jupyter notebook Festival_Simulation.ipynb      # open the analysis (a full rerun takes several minutes)
python scripts/export_presentation_data.py      # recompute the slide deck's numbers (several minutes)
python scripts/make_diagrams.py                 # redraw the diagrams (needs Graphviz installed)
```

## What's where

| Folder | What's inside |
|---|---|
| [`festival_sim/`](festival_sim/) | The simulation: settings, random generators, visitors and venues, the event engine, the experiments |
| [`tests/`](tests/) | The test suite |
| [`data/`](data/) | Sample data used to fit the distributions |
| [`docs/`](docs/) | Diagrams and the results chart |
| [`presentation/`](presentation/) | The slide deck, as a PDF and as a web page |
| [`scripts/`](scripts/) | Helpers that rebuild the diagrams and slide numbers |

## About the project

This was a three-person project for the Simulation course at Ben-Gurion University of the Negev, and I built almost all of it. What you see here is a cleaned-up English version of what we submitted. Arrival rates, costs and visitor behaviour come from the assignment rather than a real festival, so read the results as a comparison between plans under those rules.
