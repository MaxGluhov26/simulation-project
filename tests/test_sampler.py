"""Sanity checks: each sampler's empirical moments match the theoretical ones,
and a full replication is reproducible from its seed."""

import math
import os
import pathlib
import random
import statistics
import subprocess
import sys

import pytest
from scipy import integrate

from festival_sim import build_festival
from festival_sim import sampler as S
from festival_sim.entities import FriendsGroup

N = 40_000
ROOT = pathlib.Path(__file__).resolve().parent.parent


def sample_mean(fn, *args):
    random.seed(12345)
    return statistics.fmean(fn(*args) for _ in range(N))


def test_exponential_mean():
    assert sample_mean(S.exponential, 0.5) == pytest.approx(2.0, rel=0.03)


def test_box_muller_moments():
    random.seed(1)
    xs = [S.normal(10, 3) for _ in range(N)]
    assert statistics.fmean(xs) == pytest.approx(10, abs=0.05)
    assert statistics.stdev(xs) == pytest.approx(3, rel=0.02)


def test_discrete_uniform_support():
    random.seed(2)
    assert {S.friends_group_size() for _ in range(5_000)} == {3, 4, 5, 6}


def test_djstage_pdf_integrates_to_one():
    total, _ = integrate.quad(S.djstage_pdf, 20, 60, points=[40, 50])
    assert total == pytest.approx(1.0, abs=1e-9)


def test_djstage_acceptance_rejection_mean():
    expected, _ = integrate.quad(lambda x: x * S.djstage_pdf(x), 20, 60, points=[40, 50])
    assert sample_mean(S.djstage_duration) == pytest.approx(expected, rel=0.01)


def test_photo_inverse_transform_mean():
    def pdf(x):
        if 1 <= x < 2:
            return x / 6
        if 2 <= x < 3:
            return x / 5 + 1 / 8
        if 3 <= x < 4:
            return 1 / 8
        return 0.0
    assert integrate.quad(pdf, 1, 4, points=[2, 3])[0] == pytest.approx(1.0)
    expected = integrate.quad(lambda x: x * pdf(x), 1, 4, points=[2, 3])[0]
    random.seed(3)
    xs = [S.photo_duration() for _ in range(N)]
    assert min(xs) >= 1 and max(xs) <= 4
    assert statistics.fmean(xs) == pytest.approx(expected, rel=0.01)


@pytest.mark.parametrize("battery", [0, 40, 80])
def test_charging_duration_mean(battery):
    alpha = 100 / (100 - battery)
    expected = 40 / (alpha + 1)          # E[T] for f(t) = alpha/40^alpha (40-t)^(alpha-1)
    assert sample_mean(S.charging_duration, battery) == pytest.approx(expected, rel=0.03)


def test_replication_is_reproducible():
    a = build_festival().run(seed=7)
    b = build_festival().run(seed=7)
    assert a == b


def test_people_are_conserved():
    f = build_festival()
    m = f.run(seed=11)
    assert f.people_counted == f.people_entered == m["total_visitors"]
    assert m["people_arrived"] == m["total_visitors"] + m["turned_away"]
    assert all(v.exited for v in f.visitors)
    assert 0 <= m["avg_satisfaction"] <= 10
    assert math.isclose(f.total_income, sum(f.income_by_type.values()))


def test_satisfaction_changes_add_up():
    f = build_festival()
    m = f.run(seed=5)
    start = f.people_counted * f.start_satisfaction
    assert math.isclose(start + sum(f.sat_by_cause.values()), m["avg_satisfaction"] * f.people_counted)


def test_gumbel_min_mean():
    mean = S.C.MAINSTAGE_GUMBEL_LOC - 0.5772156649 * S.C.MAINSTAGE_GUMBEL_SCALE
    assert sample_mean(S.mainstage_duration) == pytest.approx(mean, rel=0.01)


@pytest.mark.parametrize("overrides", [{"auto_gates": True}, {"capacity_mult": 1.3},
                                       {"photo_stations": 4, "artists": 3}])
def test_alternatives_run(overrides):
    m = build_festival(overrides).run(seed=3)
    assert m["total_visitors"] > 0


def test_reproducible_across_processes():
    """Same seed, different hash seed: results must not depend on set/dict ordering."""
    code = ("from festival_sim import build_festival;import json;"
            "print(json.dumps(build_festival().run(seed=9)))")
    env = {**os.environ, "PYTHONHASHSEED": "", "PYTHONPATH": str(ROOT)}
    outs = {subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                           env={**env, "PYTHONHASHSEED": h}, cwd=ROOT).stdout for h in ("1", "2", "3")}
    assert len(outs) == 1


@pytest.mark.parametrize("fn, args, expected", [
    (S.uniform, (2, 6), 4.0),
    (S.bernoulli, (0.3,), 0.3),
    (S.security_check_time, (), 2.0),
    (S.friends_interarrival, (), 1 / 0.7293),
    (S.food_counter_time, (), 5.0),
    (S.bodyart_duration, ("GLITTER",), 15.0),
    (S.bodyart_duration, ("NEON",), 12.0),
    (S.bodyart_duration, ("HENNA",), 19.5),
    (S.merch_basket, (0.3,), 0.8 * 100 + 0.4 * 50 + 0.9 * 40 + 0.3 * 200),
])
def test_other_sampler_means(fn, args, expected):
    random.seed(4)
    S.reset()
    assert statistics.fmean(fn(*args) for _ in range(N)) == pytest.approx(expected, rel=0.02)


def test_discrete_frequencies():
    random.seed(5)
    draws = [S.bodyart_choice() for _ in range(N)]
    for design, p in (("GLITTER", 0.3), ("NEON", 0.3), ("HENNA", 0.4)):
        assert draws.count(design) / N == pytest.approx(p, abs=0.01)


def test_stage_never_splits_groups_or_overfills():
    f = build_festival()
    stage = f.side_stage
    groups = [FriendsGroup() for _ in range(40)]
    for g in groups:
        stage.queue.push(g, 0.0)
    admitted = stage.fill_seats()
    assert stage.occupancy == sum(g.group_size for g in admitted) <= stage.capacity
    assert all(g.group_size > stage.capacity - stage.occupancy for g in stage.queue.in_order())


def test_gym_homework_demo_runs():
    result = subprocess.run([sys.executable, "main.py"], cwd=ROOT / "gym_oop_homework",
                            capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
