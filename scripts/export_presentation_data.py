"""Recompute the numbers shown in the presentation (same seeds as the notebook)
and write them to presentation/data.js.

    python scripts/export_presentation_data.py
"""

import json
import pathlib
import statistics
import sys

import numpy as np
import pandas as pd
from scipy import stats

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))                       # run from a fresh clone, no install needed

from festival_sim import experiments as X  # noqa: E402
from festival_sim.simulation import Festival  # noqa: E402

SEED = 2026


def main() -> None:
    out: dict = {}

    # Input modelling
    shows = pd.read_excel(ROOT / "data/samples_for_simulation.xlsx",
                          sheet_name="MainStage_concert_duration")["minutes"].to_numpy()
    mu, sd = shows.mean(), shows.std()
    loc, scale = stats.gumbel_l.fit(shows)
    edges = np.linspace(20, 70, 21)
    counts, _ = np.histogram(shows, bins=edges)
    xs = np.linspace(20, 70, 101)
    out["fit"] = {"edges": edges.tolist(), "density": (counts / len(shows) / 2.5).tolist(),
                  "x": xs.tolist(), "normal": stats.norm.pdf(xs, mu, sd).tolist(),
                  "gumbel": stats.gumbel_l.pdf(xs, loc, scale).tolist(),
                  "mu": mu, "sd": sd, "loc": loc, "scale": scale}

    # One traced BASE run
    f = Festival()
    f.run(seed=SEED, track=True)
    q = pd.DataFrame(f.queue_samples)
    out["queues"] = {"time": q["time"].tolist(), "Entrance": q["Entrance"].tolist(),
                     "BodyArt": q["BodyArt"].tolist(), "PhotoStation": q["PhotoStation"].tolist()}

    # 50 BASE replications
    recs, causes = [], []
    for i in range(50):
        g = Festival()
        recs.append(g.run(seed=SEED + i))
        causes.append({k: v / g.people_counted for k, v in g.sat_by_cause.items()})
    df, cdf = pd.DataFrame(recs), pd.DataFrame(causes).fillna(0)
    out["base"] = {c: df[c].mean() for c in df}
    out["causes"] = cdf.mean().to_dict()

    # Screening, Rinott, paired comparisons (same calls and seeds as the notebook)
    screen = X.screen_combos(R=20, base_seed=SEED + 1_000)
    out["screen"] = [{"plan": r["label"], "cost": r["cost"], "z": r["mean"]["objective"],
                      "sat": r["mean"]["avg_satisfaction"], "income": r["mean"]["total_income"],
                      "visitors": r["mean"]["total_visitors"]} for r in screen[:10]]
    out["base_z"] = next(r["mean"]["objective"] for r in screen if not r["keys"])
    finalists = [r["keys"] for r in screen[:5]]
    rin = X.rinott_select(finalists, base_seed=SEED + 50_000, n0=20, p_star=0.95, delta=0.01)
    out["rinott"] = {"h": rin["h"], "best": rin["best"]["label"],
                     "systems": [{"plan": s["label"], "n": s["n"], "z": s["mean"]} for s in rin["systems"]]}
    best = rin["best"]["keys"]
    others = [k for k in finalists if k != best] + [()]
    pairs = X.pairwise_vs(best, others, n=30, base_seed=SEED + 90_000, overall_conf=0.95)
    out["vs_base"] = {m: pairs[-1][m] for m in ("avg_satisfaction", "total_income", "total_visitors")}

    # Each alternative on its own
    base_obs = X.replicate({}, 20, SEED + 7_000)
    singles = []
    for alt in X.ALTERNATIVES.values():
        obs = X.replicate(alt["overrides"], 20, SEED + 7_000)
        singles.append({"name": alt["label"], "cost": alt["cost"],
                        **{m: statistics.mean(obs[m]) - statistics.mean(base_obs[m]) for m in X.METRICS}})
    out["singles"] = singles

    (ROOT / "presentation" / "data.js").write_text(
        "window.DATA = " + json.dumps(out, indent=1) + ";\n", encoding="utf-8")


if __name__ == "__main__":
    main()
