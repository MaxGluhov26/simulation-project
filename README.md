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

**Read more:** [the full analysis notebook](Festival_Simulation.ipynb) · [the model in detail](docs/model.md) · [every sampling derivation](docs/sampling.md) · [a short slide deck (PDF)](presentation/queuechella-slides.pdf) · [the code](festival_sim/)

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

## What's in the model

Both days run on one clock, 09:00 to 20:00. Visitors move as groups, and every person keeps their own satisfaction score.

| Visitor | Size and arrival | Route | Patience in a station line | Overnight |
|---|---|---|---|---|
| Friend group | 3 to 6, day 1 morning | one show of each genre, then all four stations, shortest line first | 15 min, then -2 | 70% plan to stay |
| Couple | 2, both days | alternates a random show and a random station, skips electronic | 20 min, then -1.5 | stays if satisfaction is above 7 |
| Single | 1, both days | merch tent, then five shows, shortest line first | 20 min, then -1 | never |

| Venue | Capacity | How it behaves |
|---|---|---|
| Entrance | 5 clerks | ticket scan, then security check |
| MainStage | 200 seats | timed shows with 10-minute breaks; the back rows may walk out |
| SideStage | 100 seats | timed shows with 5-minute breaks |
| DJ stage | 70 people | continuous; each group stays its own time |
| Photo, charging, merch | 3, 150, 7 servers | each with its own service time and effect |
| Body art | 2 artists | three designs; a 15-minute break after every 10 |
| Food court | 3 kitchens, 1 cashier each | lunch between 13:00 and 15:00 |

Some of the rules that make it more than a queueing exercise:

- **Seating never splits a group.** If a group doesn't fit, a smaller one behind it can take the last seats.
- **Walk-outs.** 15 minutes into a MainStage show, each of the 10 furthest groups leaves with probability 0.5, and the seats are refilled.
- **Giving up.** A patience timer starts in every station line. A token on each wait makes old timers harmless.
- **Closing time.** Nothing starts unless it can finish by 20:00. Overnight guests carry on to day 2.

![Every event in the simulation and what it can schedule](docs/diagrams/event_graph.png)

Flowcharts for arrivals, routing, shows, stations, charging, lunch, giving up and closing day 1 are in [the model page](docs/model.md).

## The code

About 1,500 lines of Python (not counting blanks) in [`festival_sim/`](festival_sim/): an event engine written from scratch, 13 kinds of festival events, and visitor and venue class hierarchies.

![Class hierarchy: events, venues and visitors](docs/diagrams/class_diagram.png)

A short tour:

| Start here | What you'll see |
|---|---|
| [`Festival.run`](festival_sim/simulation.py#L142) | the event loop |
| [`AbandonEvent`](festival_sim/simulation.py#L518) | one event class, including how stale events are ignored |
| [`ConcertStage.fill_seats`](festival_sim/entities.py#L312) | the group-seating rule |
| [`BodyArtStation`](festival_sim/entities.py#L424) | a station with artists who take breaks |
| [`djstage_duration`](festival_sim/sampler.py#L169) | acceptance-rejection sampling |
| [`rinott_select`](festival_sim/experiments.py#L191) | picking the best plan |

The tests check the samplers against theory, that a run replays exactly from its seed, and that everyone who arrives either gets in or is turned away.

## The input modelling

The simulation needs to know how long concerts last. A normal distribution is the obvious guess, and it fails a goodness-of-fit test: the show lengths lean to one side. A left-skewed one (Gumbel-min) passes, so I used that. Gaps between friend groups fit an exponential.

Every random quantity is generated from uniform draws with inverse transform, Box-Muller, composition or acceptance-rejection. The maximum-likelihood fits and all the derivations are in [sampling.md](docs/sampling.md).

## One weekend of today's setup

This is a single simulated weekend of the festival as it runs today, before any of the recommended changes. Couples end it happiest. The step up in satisfaction at the start of day 2 is mostly about who is left: a couple only stays overnight if it is above 7.

![Satisfaction, income and admissions over both days, and by visitor type](docs/figures/metrics_over_time.png)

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
| [`docs/`](docs/) | The model page, the sampling derivations, diagrams and charts |
| [`presentation/`](presentation/) | The slide deck, as a PDF and as a web page |
| [`scripts/`](scripts/) | Helpers that rebuild the diagrams and slide numbers |

**Built with:** Python (NumPy, pandas, SciPy, matplotlib), pytest, Jupyter, Graphviz.

## About the project

This was a three-person project for the Simulation course at Ben-Gurion University of the Negev, and I built almost all of it. What you see here is a cleaned-up English version of what we submitted. Arrival rates, costs and visitor behaviour come from the assignment rather than a real festival, so read the results as a comparison between plans under those rules.
