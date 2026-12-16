"""Random-variate generation.

This module is the model's only source of randomness. Every stochastic quantity
is produced from U(0, 1) draws using the classic algorithms: inverse transform,
composition, Box-Muller and acceptance-rejection. Seeding Python's ``random``
module once therefore makes an entire two-day replication reproducible, which is
what the common-random-numbers comparison in ``experiments.py`` relies on.
"""

import math
import random
from typing import Sequence, TypeVar

from . import config as C

T = TypeVar("T")

GLITTER, NEON, HENNA = "GLITTER", "NEON", "HENNA"


# --------------------------------------------------------------------------- #
# Generic samplers
# --------------------------------------------------------------------------- #

def uniform(a: float, b: float) -> float:
    """Continuous Uniform(a, b) by inverse transform: x = a + (b - a)u."""
    if b < a:
        raise ValueError("upper bound must be >= lower bound")
    return a + (b - a) * random.random()


def exponential(rate: float) -> float:
    """Exponential(rate) by inverse transform: x = -ln(1 - u) / rate."""
    if rate <= 0:
        raise ValueError("rate must be > 0")
    return -math.log(1.0 - random.random()) / rate


_spare_normal: list[float] = []


def reset() -> None:
    """Forget the cached Box-Muller variate (call right after reseeding)."""
    _spare_normal.clear()


def standard_normal() -> float:
    """N(0, 1) by Box-Muller. One pair (u1, u2) yields two independent normals,
    z1 = R cos(theta) and z2 = R sin(theta); the second is cached for the next call,
    so on average only one uniform is spent per normal variate."""
    if _spare_normal:
        return _spare_normal.pop()
    u1 = 1.0 - random.random()                 # in (0, 1], keeps log() finite
    u2 = random.random()
    r = math.sqrt(-2.0 * math.log(u1))
    _spare_normal.append(r * math.sin(2.0 * math.pi * u2))
    return r * math.cos(2.0 * math.pi * u2)


def normal(mean: float, std: float) -> float:
    """Normal(mean, std) = mean + std * Z."""
    if std <= 0:
        raise ValueError("std must be > 0")
    return mean + std * standard_normal()


def normal_nonneg(mean: float, std: float) -> float:
    """Normal(mean, std) truncated at 0 by rejection (durations cannot be negative)."""
    x = normal(mean, std)
    while x < 0:
        x = normal(mean, std)
    return x


def discrete_uniform(m: int, n: int) -> int:
    """Discrete uniform on {m, ..., n}: floor((n - m + 1)u) + m."""
    if n < m:
        raise ValueError("upper bound must be >= lower bound")
    return m + int((n - m + 1) * random.random())


def discrete(values: Sequence[T], probs: Sequence[float]) -> T:
    """Inverse transform for a finite discrete distribution."""
    if len(values) != len(probs) or not values:
        raise ValueError("values and probs must be non-empty and the same length")
    if abs(sum(probs) - 1.0) > 1e-9 or any(p < 0 for p in probs):
        raise ValueError("probs must be non-negative and sum to 1")
    u = random.random()
    cumulative = 0.0
    for value, p in zip(values, probs):
        cumulative += p
        if u < cumulative:
            return value
    return values[-1]


def bernoulli(p: float) -> bool:
    """True with probability p."""
    if not 0.0 <= p <= 1.0:
        raise ValueError("p must be in [0, 1]")
    return random.random() < p


# --------------------------------------------------------------------------- #
# Arrivals
# --------------------------------------------------------------------------- #

def friends_group_size() -> int:
    """Friends per group ~ discrete U{3, ..., 6}."""
    return discrete_uniform(3, 6)


def friends_interarrival() -> float:
    return exponential(C.FRIENDS_ARRIVAL_RATE)


def couple_interarrival() -> float:
    return exponential(C.COUPLE_ARRIVAL_RATE)


def single_interarrival() -> float:
    return exponential(C.SINGLE_ARRIVAL_RATE)


# --------------------------------------------------------------------------- #
# Performances
# --------------------------------------------------------------------------- #

def gumbel_min(loc: float, scale: float) -> float:
    """Minimum-extreme-value (left-skewed Gumbel) by inverse transform.

    F(x) = 1 - exp(-exp((x - loc) / scale))  ->  x = loc + scale * ln(-ln(1 - u))
    """
    u = random.random()
    while u == 0.0:                            # ln(0) is undefined
        u = random.random()
    return loc + scale * math.log(-math.log(1.0 - u))


def mainstage_duration() -> float:
    """MainStage show length ~ Gumbel-min(50.13, 7.86), truncated at 0 by rejection
    (P(x <= 0) is about 0.2%)."""
    x = gumbel_min(C.MAINSTAGE_GUMBEL_LOC, C.MAINSTAGE_GUMBEL_SCALE)
    while x <= 0:
        x = gumbel_min(C.MAINSTAGE_GUMBEL_LOC, C.MAINSTAGE_GUMBEL_SCALE)
    return x


def sidestage_duration() -> float:
    """SideStage show length ~ Uniform(20, 30)."""
    return uniform(20, 30)


def djstage_pdf(x: float) -> float:
    """Density of the time a group spends at the DJ stage, supported on [20, 60]."""
    if 20 <= x < 40:
        return (x - 20) / 600.0
    if 40 <= x < 50:
        return (60 - x) / 600.0 + 1.0 / 30.0
    if 50 <= x <= 60:
        return (60 - x) / 600.0
    return 0.0


DJ_ENVELOPE = 1.0 / 15.0             # max of djstage_pdf, attained at x = 40


def djstage_duration() -> float:
    """Acceptance-rejection with a Uniform(20, 60) proposal and constant envelope 1/15.

    Accept the candidate y when u <= f(y) / (1/15). The expected number of
    proposals per accepted sample is c = 40 * (1/15) = 8/3.
    """
    while True:
        y = uniform(20, 60)
        if random.random() <= djstage_pdf(y) / DJ_ENVELOPE:
            return y


# --------------------------------------------------------------------------- #
# Stations
# --------------------------------------------------------------------------- #

def photo_duration() -> float:
    """Photo session length on [1, 4) by inverse transform of a piecewise density.

        f(x) = x/6        on [1, 2)   mass 1/4
             = x/5 + 1/8  on [2, 3)   mass 5/8
             = 1/8        on [3, 4)   mass 1/8
    """
    u = random.random()
    if u < 0.25:
        return math.sqrt(1.0 + 12.0 * u)                 # (x^2 - 1)/12 = u
    if u < 0.875:
        # x^2/10 + x/8 - 0.4 = u  ->  4x^2 + 5x - 40(u + 0.4) = 0, positive root
        return (-5.0 + math.sqrt(25.0 + 640.0 * (u + 0.4))) / 8.0
    return 8.0 * (u - 0.5)                               # x/8 + 1/2 = u


def charging_battery_percent() -> float:
    """Battery level on arrival ~ Normal(40, 15), clamped to [0, 99]."""
    return max(0.0, min(99.0, normal(40.0, 15.0)))


def charging_duration(battery_percent: float) -> float:
    """Charging time by inverse transform.

    f(t) = alpha / 40^alpha * (40 - t)^(alpha - 1) on [0, 40], alpha = 100 / (100 - b)
    F(t) = 1 - ((40 - t) / 40)^alpha   ->   t = 40 * (1 - (1 - u)^(1 / alpha))
    """
    b = max(0.0, min(99.0, battery_percent))
    alpha = 100.0 / (100.0 - b)
    return 40.0 * (1.0 - (1.0 - random.random()) ** (1.0 / alpha))


def merch_service_time() -> float:
    """Merch purchase ~ Uniform(2, 6)."""
    return uniform(2, 6)


def merch_basket(band_shirt_prob: float) -> int:
    # one U(0,1) per item: the four purchases are independent Bernoulli trials
    """Revenue from one person's merch purchase (each item is an independent Bernoulli)."""
    total = 0
    for name, (prob, price) in C.MERCH_ITEMS.items():
        if name == "band_shirt":
            prob = band_shirt_prob
        if bernoulli(prob):
            total += price
    return total


def bodyart_choice() -> str:
    """Design type: glitter 0.3, neon 0.3, henna 0.4."""
    return discrete([GLITTER, NEON, HENNA], [0.3, 0.3, 0.4])


def bodyart_duration(choice: str) -> float:
    """Composition: the design (one uniform, above) selects which distribution the
    duration comes from, and that one needs a single uniform (Box-Muller reuses its
    cached second variate), so a design costs two or three uniforms, never four."""
    if choice == GLITTER:
        return normal_nonneg(15.0, 3.0)
    if choice == NEON:
        return exponential(1.0 / 12.0)
    if choice == HENNA:
        return uniform(17, 22)
    raise ValueError(f"unknown body-art design: {choice}")


def bodyart_satisfaction(choice: str) -> float:
    """Satisfaction gain from a design (0 if the person did not like it)."""
    if choice == GLITTER:
        return 0.8 if bernoulli(0.7) else 0.0
    if choice == NEON:
        return 1.2 if bernoulli(0.6) else 0.0
    if choice == HENNA:
        return 0.7 if bernoulli(0.8) else 0.0
    raise ValueError(f"unknown body-art design: {choice}")


# --------------------------------------------------------------------------- #
# Entrance and food
# --------------------------------------------------------------------------- #

def ticket_scan_time() -> float:
    return uniform(1.5, 3.0)


def security_check_time() -> float:
    return exponential(1.0 / 2.0)                        # mean 2 minutes


def restaurant_choice() -> str:
    return discrete([C.BURGER, C.PIZZA, C.ASIAN], [3 / 8, 1 / 4, 3 / 8])


def food_prep_time(restaurant: str) -> float:
    if restaurant == C.PIZZA:
        return uniform(4, 6)
    if restaurant == C.BURGER:
        return uniform(3, 4)
    if restaurant == C.ASIAN:
        return uniform(3, 7)
    raise ValueError(f"unknown restaurant: {restaurant}")


def food_counter_time() -> float:
    """Order and payment at the cashier ~ Normal(5, 1.5)."""
    return normal_nonneg(5.0, 1.5)


def meal_duration() -> float:
    return uniform(15, 35)


# --------------------------------------------------------------------------- #
# Performance satisfaction
# --------------------------------------------------------------------------- #

def performance_satisfaction_delta(genre_weight: int, end_time_abs: float) -> float:
    """Change in one person's satisfaction after a show.

    With probability 0.5 the show was good and satisfaction rises by
    (G - 1)/2 + (T - 1)/19, where G is the genre weight and T the whole clock
    hour at which the show ended (09:00 -> 9). Otherwise it drops by 1.
    """
    if bernoulli(0.5):
        clock_hour = 9 + int((end_time_abs % C.DAY_LEN) // C.MIN_PER_HOUR)
        return (genre_weight - 1) / 2.0 + (clock_hour - 1) / 19.0
    return -1.0
