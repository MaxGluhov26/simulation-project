"""Improvement alternatives, the budget-constrained combo search and the
statistical comparison against the current plan (BASE).

Every alternative changes its own, disjoint set of scenario knobs, so any subset
of alternatives combines by merging their overrides. A *combo* is any subset
whose total cost fits the 1,000,000 NIS budget.

Comparisons use common random numbers (CRN): replication i of every combo is run
with seed ``base_seed + i``, so all combos face the same random scenarios and the
paired differences have much lower variance than independent runs would.
"""

import itertools
import math
import statistics
from typing import Optional

from scipy.stats import t as t_dist

from . import config as C
from .simulation import Festival

BUDGET = 1_000_000

ALTERNATIVES: dict[str, dict] = {
    "kitchen": {
        "cost": 500_000, "label": "Better kitchen",
        "description": "Fewer disliked dishes (40% -> 10%) and more people eat lunch (70% -> 85%).",
        "overrides": {"unsat_prob": 0.10, "lunch_prob": 0.85}},
    "capacity": {
        "cost": 650_000, "label": "Bigger stages",
        "description": "Security staff for 30% more people at every stage.",
        "overrides": {"capacity_mult": 1.30}},
    "mainstream": {
        "cost": 300_000, "label": "Popular headliners",
        "description": "Better-known mainstream acts: genre weight 3 -> 4, band-shirt sales 30% -> 80%.",
        "overrides": {"band_shirt_prob": 0.80, "mainstage_g": 4}},
    "photo_bodyart": {
        "cost": 150_000, "label": "Photo + body art",
        "description": "A 4th photo booth and a 3rd body-art artist.",
        "overrides": {"photo_stations": 4, "artists": 3}},
    "marketing": {
        "cost": 200_000, "label": "Marketing",
        "description": "A campaign that brings 20% more arrivals of every type.",
        "overrides": {"arrival_multiplier": 1.20}},
    "auto_gates": {
        "cost": 600_000, "label": "Automatic gates",
        "description": "Self-service ticket gates: the ticket-scan step disappears.",
        "overrides": {"auto_gates": True}},
    "benefit_bags": {
        "cost": 200_000, "label": "Welcome bags",
        "description": "A gift bag at the gate: starting satisfaction 5 -> 6.5.",
        "overrides": {"start_satisfaction": 6.5}},
}

METRICS = ("avg_satisfaction", "total_income", "total_visitors")
METRIC_LABELS = {"avg_satisfaction": "Avg satisfaction (0-10)",
                 "total_income": "Total income (NIS)",
                 "total_visitors": "Total visitors"}


# --------------------------------------------------------------------------- #
# Scenarios
# --------------------------------------------------------------------------- #

def build_festival(overrides: Optional[dict] = None) -> Festival:
    """A Festival configured by an overrides dict (None or {} = BASE)."""
    return Festival(**(overrides or {}))


def combo_cost(keys) -> int:
    return sum(ALTERNATIVES[k]["cost"] for k in keys)


def combo_overrides(keys) -> dict:
    merged: dict = {}
    for k in keys:
        merged.update(ALTERNATIVES[k]["overrides"])
    return merged


def combo_label(keys) -> str:
    return " + ".join(ALTERNATIVES[k]["label"] for k in keys) if keys else "BASE (current plan)"


def feasible_combos(budget: int = BUDGET) -> list[tuple]:
    """Every subset of the alternatives that fits the budget, the empty one included."""
    keys = list(ALTERNATIVES)
    return [subset for size in range(len(keys) + 1)
            for subset in itertools.combinations(keys, size)
            if combo_cost(subset) <= budget]


# --------------------------------------------------------------------------- #
# Statistics
# --------------------------------------------------------------------------- #

def ci_half_width(xs: list[float], alpha: float) -> float:
    """Half-width of the (1 - alpha) t confidence interval for the mean."""
    n = len(xs)
    if n < 2:
        return 0.0
    return float(t_dist.ppf(1 - alpha / 2, n - 1)) * math.sqrt(statistics.variance(xs) / n)


def required_replications(n0: int, mean: float, half_width: float, rel_acc: float) -> int:
    """Replications needed for relative precision ``rel_acc`` (Law & Kelton's
    adjusted target gamma / (1 + gamma)), from a pilot of n0 runs."""
    if abs(mean) < 1e-12 or half_width <= 0:
        return n0
    target = abs(mean) * rel_acc / (1 + rel_acc)
    return max(n0, math.ceil(n0 * (half_width / target) ** 2))


def paired_ci(xs: list[float], ys: list[float], alpha: float) -> tuple[float, float, float]:
    """Mean and (1 - alpha) CI of the paired difference xs - ys."""
    diffs = [x - y for x, y in zip(xs, ys, strict=True)]
    mean = statistics.mean(diffs)
    hw = ci_half_width(diffs, alpha)
    return mean, mean - hw, mean + hw


# --------------------------------------------------------------------------- #
# Objective
# --------------------------------------------------------------------------- #

# The three metrics, their targets and weights are fixed *before* any comparison,
# from the festival's goals, so that scores do not depend on the BASE results:
#   - satisfaction: the share of a "great festival" score of 7/10 reached
#   - income: the share of a 2.5M NIS revenue goal reached
#   - visitors: the share of the ~3,500 people who try to get in on an average weekend
# Experience and revenue weigh 40% each, throughput 20%.
TARGETS = {"avg_satisfaction": 7.0, "total_income": 2_500_000, "total_visitors": 3_500}
WEIGHTS = {"avg_satisfaction": 0.4, "total_income": 0.4, "total_visitors": 0.2}


def objective(result: dict, weights: dict = WEIGHTS) -> float:
    """Weighted attainment of the pre-set targets (1.0 = every target met)."""
    return sum(w * result[m] / TARGETS[m] for m, w in weights.items())


# --------------------------------------------------------------------------- #
# Experiments
# --------------------------------------------------------------------------- #

def replicate(overrides: dict, n: int, base_seed: int) -> dict[str, list[float]]:
    """n replications of one scenario with seeds base_seed, ..., base_seed + n - 1.
    Returns each metric's observations plus the objective."""
    data: dict[str, list[float]] = {m: [] for m in (*METRICS, "objective")}
    festival = build_festival(overrides)
    for i in range(n):
        result = festival.run(seed=base_seed + i)
        for m in METRICS:
            data[m].append(float(result[m]))
        data["objective"].append(objective(result))
    return data


def screen_combos(R: int, base_seed: int, budget: int = BUDGET) -> list[dict]:
    """Stage 1, screening: every feasible combo on the same R seeds (CRN), ranked by
    the mean objective. Only used to shortlist candidates; no claim is made here."""
    rows = []
    for keys in feasible_combos(budget):
        data = replicate(combo_overrides(keys), R, base_seed)
        rows.append({"keys": keys, "label": combo_label(keys), "cost": combo_cost(keys),
                     "data": data,
                     "mean": {m: statistics.mean(v) for m, v in data.items()}})
    rows.sort(key=lambda r: r["mean"]["objective"], reverse=True)
    return rows


def rinott_h(k: int, n0: int, p_star: float) -> float:
    """Rinott's constant h for k systems, first-stage size n0 and confidence P*.

    Solves  E_Y[ (E_X[ Phi(h / sqrt((n0-1)(1/X + 1/Y))) ])^(k-1) ] = P*
    with X, Y independent chi-square(n0 - 1), by quadrature and root finding.
    """
    from scipy import integrate, optimize, stats
    nu = n0 - 1
    chi = stats.chi2(nu)

    def inner(h, y):
        f = lambda x: stats.norm.cdf(h / math.sqrt(nu * (1 / x + 1 / y))) * chi.pdf(x)
        return integrate.quad(f, 0, math.inf, limit=200)[0]

    def coverage(h):
        g = lambda y: inner(h, y) ** (k - 1) * chi.pdf(y)
        return integrate.quad(g, 0, math.inf, limit=200)[0]

    return optimize.brentq(lambda h: coverage(h) - p_star, 0.1, 20)


def rinott_select(candidates: list[tuple], base_seed: int, n0: int = 20,
                  p_star: float = 0.95, delta: float = 0.01) -> dict:
    """Stage 2, Rinott's two-stage indifference-zone selection of the best.

    With probability at least P*, the system chosen has the largest expected
    objective whenever the best beats the runner-up by at least ``delta``.
    Rinott assumes independent systems, so each candidate gets its own seed block
    (no common random numbers in this stage).
    """
    k = len(candidates)
    h = rinott_h(k, n0, p_star)
    out = []
    for j, keys in enumerate(candidates):
        seed0 = base_seed + 100_000 * (j + 1)
        first = replicate(combo_overrides(keys), n0, seed0)["objective"]
        s2 = statistics.variance(first)
        n_total = max(n0, math.ceil(h * h * s2 / delta ** 2))
        extra = replicate(combo_overrides(keys), n_total - n0, seed0 + n0)["objective"] \
            if n_total > n0 else []
        obs = first + extra
        out.append({"keys": keys, "label": combo_label(keys), "cost": combo_cost(keys),
                    "s": math.sqrt(s2), "n": n_total, "mean": statistics.mean(obs)})
    best = max(out, key=lambda r: r["mean"])
    return {"h": h, "n0": n0, "p_star": p_star, "delta": delta, "systems": out, "best": best}


def pairwise_vs(best_keys: tuple, others: list[tuple], n: int, base_seed: int,
                overall_conf: float = 0.95) -> list[dict]:
    """Stage 3: CRN paired-t intervals of (best - other) for every metric and the
    objective, with a Bonferroni split of ``overall_conf`` over all intervals."""
    measures = ("objective", *METRICS)
    alpha = (1 - overall_conf) / (len(others) * len(measures))
    best = replicate(combo_overrides(best_keys), n, base_seed)
    rows = []
    for keys in others:
        other = replicate(combo_overrides(keys), n, base_seed)
        row = {"vs": combo_label(keys), "alpha_each": alpha}
        for m in measures:
            diff, lo, hi = paired_ci(best[m], other[m], alpha)
            row[m] = {"diff": diff, "lo": lo, "hi": hi,
                      "verdict": "better" if lo > 0 else "worse" if hi < 0 else "no clear difference"}
        rows.append(row)
    return rows


def replications_for_precision(overrides: dict, base_seed: int, pilot_n: int = 20,
                               rel_acc: float = 0.10, overall_conf: float = 0.90) -> dict:
    """Replications needed so that every metric's CI half-width is within
    ``rel_acc`` of its mean, with a Bonferroni split of ``overall_conf``."""
    alpha = (1 - overall_conf) / len(METRICS)
    pilot = replicate(overrides, pilot_n, base_seed)
    out = {}
    for m in METRICS:
        mean = statistics.mean(pilot[m])
        hw = ci_half_width(pilot[m], alpha)
        out[m] = {"mean": mean, "half_width": hw, "relative": hw / mean,
                  "required_n": required_replications(pilot_n, mean, hw, rel_acc)}
    return out
