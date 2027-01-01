# The model in detail

A discrete-event simulation: a heap holds future events, the clock jumps to the earliest one, and that event changes
the state and schedules more. Random quantities are derived in [sampling.md](sampling.md).

## State

| Kind | What is tracked |
|---|---|
| Each visitor group | size, each member's satisfaction, status, current venue, what is left on its itinerary, queue token, lodging, lunch |
| Each venue | FIFO queue, and its idle servers, seats taken or cashier busy |
| Body art | designs done per artist, which artists are on a break |
| Festival | event heap, clock, income by source and visitor type, satisfaction by cause, gate waits, abandonments |

## Event handling

### Every event, on one graph
![Event graph](diagrams/event_graph.png)

### Arrival
![Arrival flow](diagrams/flow_arrival.png)

### Where a group goes next
![Routing flow](diagrams/flow_routing.png)

### Starting a show
![Show start flow](diagrams/flow_show_start.png)

### Ending a show
![Show end flow](diagrams/flow_show_end.png)

### Station service
![Service end flow](diagrams/flow_service_end.png)

### Phone charging
![Charging flow](diagrams/flow_charging.png)

### Giving up on a queue
![Abandon flow](diagrams/flow_abandon.png)

### Lunch
![Lunch flow](diagrams/flow_lunch.png)

### Closing day 1
![Day end flow](diagrams/flow_day_end.png)

## Classes

![Class diagram](diagrams/class_diagram.png)

## Experiment statistics

For $n$ runs with sample variance $S^2$, the confidence interval is $\bar X\pm t_{n-1,1-\alpha/2}\sqrt{S^2/n}$.
With several metrics, $\alpha$ is split between them (Bonferroni).

**Runs needed** for relative precision $\gamma$, from a pilot of $n_0$ runs with half-width $h$:
$n=\left\lceil n_0\left(h\,/\,(\gamma'\,|\bar X|)\right)^2\right\rceil$, where $\gamma'=\gamma/(1+\gamma)$, and never below $n_0$.

**Comparing plans.** Run $i$ of every plan uses the same seed, and the interval is built on the paired differences
$D_i=X_i-Y_i$.

**Picking the best (Rinott).** Take $n_0$ runs of each of $k$ plans on independent seeds, then
$N_j=\max\left(n_0,\left\lceil h^2S_j^2/\delta^2\right\rceil\right)$ runs in total, where $\delta$ is the smallest
difference worth detecting and $h$ is computed numerically in `rinott_h`.

## Modelling assumptions

They are listed in section 4 of the [notebook](../Festival_Simulation.ipynb). One worth knowing here: a group takes one
server or charger, whatever its size.
