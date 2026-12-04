"""
Demand forecast used by the optimization module.

The optimizer only needs two things per (week, district):
    mu  - expected number of 311 requests
    k   - Negative Binomial dispersion (variance = mu + mu^2 / k)

Two forecast sources:
    "glm"  the demand model's predictions for the test weeks
           (inputs/glm_forecast_mu.csv: week, community_board, mu)
    "ma4"  4-week moving average (past_4w_mean), the earlier placeholder

k is estimated per district on the train split from the 4-week-average residuals,
because the GLM file only covers the test weeks.
"""
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

DISTRICTS = [f"{i:02d} BROOKLYN" for i in range(1, 19)]
GLM_PATH = Path(__file__).resolve().parent / "inputs" / "glm_forecast_mu.csv"


@lru_cache(maxsize=1)
def _glm_table() -> pd.Series:
    g = pd.read_csv(GLM_PATH, parse_dates=["week"])
    return g.set_index(["week", "community_board"])["mu"]


def predict_mu(df: pd.DataFrame, source: str = "ma4") -> pd.Series:
    """Expected demand for each row of df (needs week and community_board)."""
    if source == "ma4":
        return df["past_4w_mean"].clip(lower=0.5)
    if source == "glm":
        keys = pd.MultiIndex.from_arrays([pd.to_datetime(df["week"]), df["community_board"]])
        mu = _glm_table().reindex(keys)
        if mu.isna().any():
            raise ValueError("GLM forecast missing for some week x district")
        return pd.Series(mu.to_numpy(), index=df.index).clip(lower=0.5)
    raise ValueError(source)


def fit_dispersion(train: pd.DataFrame) -> dict[str, float]:
    """Method-of-moments NB dispersion per district on the train split."""
    k = {}
    t = train.dropna(subset=["past_4w_mean"])
    for d, g in t.groupby("community_board"):
        mu = predict_mu(g).to_numpy()
        y = g["new_requests"].to_numpy()
        excess = ((y - mu) ** 2 - mu).sum()
        k[d] = float(np.clip((mu ** 2).sum() / excess, 0.5, 100.0)) if excess > 0 else 100.0
    return k


def sample_scenarios(mu: np.ndarray, k: np.ndarray, n_scenarios: int,
                     rng: np.random.Generator) -> np.ndarray:
    """Draw demand scenarios, shape (n_scenarios, n_districts)."""
    p = k / (k + mu)
    return rng.negative_binomial(k, p, size=(n_scenarios, len(mu)))
