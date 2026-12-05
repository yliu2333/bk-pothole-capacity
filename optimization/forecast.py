"""
Demand forecast used by the optimization module.

The optimizer only needs two things per (week, district):
    mu  - expected number of 311 requests
    k   - Negative Binomial dispersion (variance = mu + mu^2 / k)

Two forecast sources:
    "glm"  the demand model (Negative Binomial GLM) predictions for the test weeks
           (inputs/glm_forecast_mu.csv: week, community_board, mu)
    "ma4"  4-week moving average (past_4w_mean), the earlier placeholder

Dispersion k:
    "glm"  one k = 1/alpha for all districts, alpha estimated by maximum likelihood
           on the GLM's training-week fitted values (inputs/glm_train_fitted.csv,
           column mu_nb). This reproduces the GLM's own alpha (about 0.30).
    "ma4"  per-district method of moments on 4-week-average residuals.
"""
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

DISTRICTS = [f"{i:02d} BROOKLYN" for i in range(1, 19)]
GLM_PATH = Path(__file__).resolve().parent / "inputs" / "glm_forecast_mu.csv"
GLM_TRAIN_PATH = Path(__file__).resolve().parent / "inputs" / "glm_train_fitted.csv"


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


def glm_alpha() -> float:
    """NB2 alpha by maximum likelihood, mean fixed at the GLM's training fitted values."""
    from scipy.optimize import minimize_scalar
    from scipy.special import gammaln

    f = pd.read_csv(GLM_TRAIN_PATH)
    y, mu = f["new_requests"].to_numpy(), f["mu_nb"].to_numpy()

    def nll(a):
        r = 1.0 / a
        return -(gammaln(y + r) - gammaln(r) - gammaln(y + 1)
                 + r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu))).sum()

    return float(minimize_scalar(nll, bounds=(1e-4, 5.0), method="bounded").x)


def fit_dispersion(train: pd.DataFrame, source: str = "ma4") -> dict[str, float]:
    """NB dispersion k per district (variance = mu + mu^2 / k)."""
    if source == "glm":
        k_all = 1.0 / glm_alpha()
        return {d: k_all for d in DISTRICTS}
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
