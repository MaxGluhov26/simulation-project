"""Input modelling: fit distributions to the observed samples and test the fit.

The Kolmogorov-Smirnov test is run in the form that applies when the
distribution's parameters were estimated from the same data (Law & Kelton,
*Simulation Modeling and Analysis*, table 6.15). The plain KS critical values
assume known parameters and would be far too lenient here, so the D statistic is
adjusted and compared with critical values specific to each family.
"""

import math

import numpy as np
from scipy import stats

# Adjusted critical values c_{1-alpha} (Law & Kelton, table 6.15)
KS_CRITICAL = {
    "exponential": {0.85: 0.926, 0.90: 0.990, 0.95: 1.094, 0.975: 1.190, 0.99: 1.308},
    "normal": {0.85: 0.775, 0.90: 0.819, 0.95: 0.895, 0.975: 0.955, 0.99: 1.035},
}


def fit_exponential(x) -> float:
    """MLE of the rate: lambda = 1 / mean (location fixed at 0)."""
    return 1.0 / float(np.mean(x))


def fit_normal(x) -> tuple[float, float]:
    """MLE of (mu, sigma): the sample mean and the 1/n standard deviation."""
    x = np.asarray(x, dtype=float)
    return float(x.mean()), float(x.std(ddof=0))


def ks_statistic(x, cdf) -> float:
    """Two-sided KS statistic D_n = sup |F_n(x) - F(x)|."""
    x = np.sort(np.asarray(x, dtype=float))
    n = len(x)
    f = cdf(x)
    d_plus = np.max(np.arange(1, n + 1) / n - f)
    d_minus = np.max(f - np.arange(0, n) / n)
    return float(max(d_plus, d_minus))


def ks_test(x, family: str, confidence: float = 0.95) -> dict:
    """Fit ``family`` ('exponential' or 'normal') and run the adjusted KS test."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    if family == "exponential":
        rate = fit_exponential(x)
        params = {"rate": rate}
        d = ks_statistic(x, lambda v: stats.expon.cdf(v, scale=1 / rate))
        adjusted = (d - 0.2 / n) * (math.sqrt(n) + 0.26 + 0.5 / math.sqrt(n))
    elif family == "normal":
        mu, sigma = fit_normal(x)
        params = {"mean": mu, "std": sigma}
        d = ks_statistic(x, lambda v: stats.norm.cdf(v, mu, sigma))
        adjusted = (math.sqrt(n) - 0.01 + 0.85 / math.sqrt(n)) * d
    else:
        raise ValueError(f"unsupported family: {family}")
    critical = KS_CRITICAL[family][confidence]
    return {"family": family, "n": n, "params": params, "D": d,
            "adjusted_D": adjusted, "critical": critical,
            "reject": adjusted > critical}
