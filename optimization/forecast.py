"""
Placeholder demand forecaster for the optimization module.

The optimizer only needs two things per (week, district):
    mu  - expected number of 311 requests
    k   - Negative Binomial dispersion (variance = mu + mu^2 / k)

Until the demand model (Poisson / NB GLM) is ready, mu = past_4w_mean from
311_cleaned/02_weekly_all_18_districts.csv, and k is estimated per district on the train
split. To plug in the real model, replace `predict_mu` and `fit_dispersion`;
nothing else needs to change.
"""
import numpy as np
import pandas as pd

DISTRICTS = [f"{i:02d} BROOKLYN" for i in range(1, 19)]


def predict_mu(df: pd.DataFrame) -> pd.Series:
    """Expected demand for each row. Uses only past weeks (no leakage)."""
    return df["past_4w_mean"].clip(lower=0.5)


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
