"""
MDP baseline: one small Markov decision process per district.

State   b  open requests at the start of the week
Action  x  units of capacity (each serves K requests)
Next    b' = max(b + D - K x, 0),  D ~ Negative Binomial at the district's mean demand
Cost    b' + price * x, discounted by gamma

A joint MDP over 18 backlogs is too large to solve, so the districts are linked only
through a price per unit, set so that average use equals average capacity. Each week
the allocation minimizes (leftover now + discounted value of the leftover) over the
demand scenarios, subject to that week's actual budget.
"""
import numpy as np
from scipy.stats import nbinom

from model import min_coverage

B, X, D_MAX, GAMMA = 150, 30, 150, 0.95


def _solve_district(mean, k, K, price):
    """Value iteration. Returns V over b = 0..B and the long-run average units used."""
    pmf = nbinom.pmf(np.arange(D_MAX + 1), k, k / (k + mean))
    pmf /= pmf.sum()
    b, x = np.arange(B + 1), np.arange(X + 1)
    nxt = np.clip(b[:, None, None] + np.arange(D_MAX + 1) - K * x[None, :, None], 0, B)
    cost = nxt @ pmf + price * x
    V = np.zeros(B + 1)
    for _ in range(1000):
        Q = cost + GAMMA * (V[nxt] @ pmf)
        V_new = Q.min(axis=1)
        done = np.abs(V_new - V).max() < 1e-4
        V = V_new
        if done:
            break
    act = Q.argmin(axis=1)
    P = np.zeros((B + 1, B + 1))
    for i in b:
        np.add.at(P[i], nxt[i, act[i]], pmf)
    dist = np.linalg.matrix_power(P, 512)[0]
    return V, float(dist @ act)


def value_functions(means, k, K, avg_units, steps=12):
    """Bisect the price so that total average use matches avg_units."""
    lo, hi = 0.0, 100.0
    for _ in range(steps):
        price = (lo + hi) / 2
        sol = [_solve_district(m, kk, K, price) for m, kk in zip(means, k)]
        if sum(u for _, u in sol) > avg_units:
            lo = price
        else:
            hi = price
    return np.array([v for v, _ in sol])


def allocate_mdp(scenarios, K, N, alpha, V):
    """Exact split of N units over districts by dynamic programming."""
    n = scenarios.shape[1]
    L = min_coverage(N, alpha, n)
    x = np.arange(N + 1)
    best, choice = np.zeros(N + 1), []
    for d in range(n):
        left = np.maximum(scenarios[:, d, None] - K * x, 0)
        # beyond B, extend V linearly with its last slope
        val = np.interp(left, np.arange(B + 1), V[d]) + np.maximum(left - B, 0) * (V[d][B] - V[d][B - 1])
        f = (left + GAMMA * val).mean(axis=0)
        f[:L] = np.inf
        tot = np.full((N + 1, N + 1), np.inf)            # tot[m, j]: j of m units go to d
        for j in range(L, N + 1):
            tot[j:, j] = best[: N + 1 - j] + f[j]
        choice.append(tot.argmin(axis=1))
        best = tot.min(axis=1)
    out, m = np.zeros(n, dtype=int), N
    for d in reversed(range(n)):
        out[d] = choice[d][m]
        m -= out[d]
    return out
