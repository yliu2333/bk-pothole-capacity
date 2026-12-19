"""
Weekly allocation of repair capacity across Brooklyn's 18 community districts.

Integer linear program (ILP), the deterministic equivalent of a two-stage
stochastic program solved by Sample Average Approximation (SAA):

    min   (1/S) * sum_s sum_d u[s,d]               expected unmet requests
    s.t.  u[s,d] >= D[s,d] - K * x[d]   for all s, d
          sum_d x[d] <= N                          crew-shift budget
          x[d] >= L = floor(alpha * N / 18)        minimum coverage
          x[d] integer >= 0,  u[s,d] >= 0

x[d] : crew-shifts assigned to district d this week (integer)
K    : 311 requests one crew-shift can resolve
D    : demand scenarios drawn from the forecast
"""
import numpy as np
from scipy.optimize import LinearConstraint, Bounds, milp
from scipy.sparse import block_array, csr_matrix, hstack, identity, kron


def min_coverage(N: int, alpha: float, n_districts: int = 18) -> int:
    """Floor per district; alpha in [0, 1] (alpha = 1 is an equal split)."""
    alpha = min(max(alpha, 0.0), 1.0)
    return int(np.floor(alpha * N / n_districts))


def solve_saa(scenarios: np.ndarray, K: float, N: int, alpha: float,
              integer: bool = True) -> np.ndarray:
    """Solve the SAA allocation. Returns x (length n_districts)."""
    S, n = scenarios.shape
    L = min_coverage(N, alpha, n)

    # variables: [x_0..x_{n-1}, u_{0,0}..u_{S-1,n-1}]
    c = np.concatenate([np.zeros(n), np.full(S * n, 1.0 / S)])

    # u[s,d] + K x[d] >= D[s,d]
    A_cover = hstack([kron(np.ones((S, 1)), K * identity(n)), identity(S * n)])
    cover = LinearConstraint(A_cover, lb=scenarios.reshape(-1), ub=np.inf)

    # sum_d x[d] <= N
    A_budget = hstack([csr_matrix(np.ones((1, n))), csr_matrix((1, S * n))])
    budget = LinearConstraint(A_budget, lb=-np.inf, ub=N)

    lb = np.concatenate([np.full(n, L), np.zeros(S * n)])
    ub = np.concatenate([np.full(n, N), np.full(S * n, np.inf)])
    integrality = np.concatenate([np.full(n, 1 if integer else 0), np.zeros(S * n)])

    res = milp(c, constraints=[cover, budget], bounds=Bounds(lb, ub),
               integrality=integrality, options={"disp": False})
    if not res.success:
        raise RuntimeError(f"solver failed: {res.message}")
    x = res.x[:n]
    return np.round(x).astype(int) if integer else x


def solve_constrained(scenarios: np.ndarray, K: float, N: int, alpha: float,
                      backlog: np.ndarray, usual: np.ndarray,
                      deadline: bool = True, fairness: float = 0.0,
                      penalty: float = 100.0) -> np.ndarray:
    """
    solve_saa plus two service rules (scenarios already include the backlog):

        min  (1/S) sum_s sum_d u[s,d] + penalty * sum_d v[d] + fairness * z
        s.t. K x[d] + v[d] >= backlog[d]                  deadline (soft)
             usual[d] * z  >= (1/S) sum_s u[s,d]          fairness: z = worst district
             and the solve_saa constraints

    Deadline: last week's leftovers are finished this week, so no request waits
    past the end of the week after it arrived (at most 14 days, inside the 15-day
    window in NYC Administrative Code 7-201). v[d] is the shortfall when capacity
    is too small, so the problem is always feasible.
    Fairness: z is the largest expected leftover across districts, in weeks of that
    district's usual demand (usual[d] > 0).

    z couples the districts, so greedy_saa is no longer guaranteed to be optimal.
    """
    S, n = scenarios.shape
    L = min_coverage(N, alpha, n)
    I, ones = identity(n), csr_matrix(np.ones((1, n)))
    usual = np.maximum(np.asarray(usual, dtype=float), 1e-6)

    # variables: x (n, integer) | u (S*n) | v (n) | z (1)
    c = np.concatenate([np.zeros(n), np.full(S * n, 1.0 / S), np.full(n, penalty), [fairness]])
    mean_u = kron(np.full((1, S), 1.0 / S), I)
    A = block_array([
        [kron(np.ones((S, 1)), K * I), identity(S * n), None, None],         # u >= D - K x
        [ones, None, None, None],                                            # budget
        [K * I, None, I, None],                                              # deadline
        [None, -mean_u, None, csr_matrix(usual[:, None])],                   # fairness
    ], format="csr")
    lo = np.concatenate([scenarios.reshape(-1), [-np.inf],
                         backlog if deadline else np.full(n, -np.inf), np.zeros(n)])
    hi = np.concatenate([np.full(S * n, np.inf), [N], np.full(2 * n, np.inf)])
    lb = np.concatenate([np.full(n, L), np.zeros(S * n + n + 1)])
    ub = np.concatenate([np.full(n, N), np.full(S * n + n + 1, np.inf)])
    integrality = np.concatenate([np.ones(n), np.zeros(S * n + n + 1)])

    res = milp(c, constraints=LinearConstraint(A, lo, hi), bounds=Bounds(lb, ub),
               integrality=integrality, options={"disp": False, "mip_rel_gap": 0.0})
    if not res.success:
        raise RuntimeError(f"solver failed: {res.message}")
    return np.round(res.x[:n]).astype(int)


def expected_unmet(x: np.ndarray, scenarios: np.ndarray, K: float) -> float:
    """SAA objective: average total unmet requests over scenarios."""
    return float(np.maximum(scenarios - K * x, 0).sum(axis=1).mean())


def greedy_saa(scenarios: np.ndarray, K: float, N: int, alpha: float) -> np.ndarray:
    """
    Marginal-analysis check. The objective is separable and convex in each x[d],
    so adding one crew-shift at a time to the district with the largest drop in
    expected unmet demand reaches the same optimum as the ILP.
    """
    S, n = scenarios.shape
    x = np.full(n, min_coverage(N, alpha, n))
    for _ in range(N - x.sum()):
        cur = np.maximum(scenarios - K * x, 0).mean(axis=0)
        nxt = np.maximum(scenarios - K * (x + 1), 0).mean(axis=0)
        gain = cur - nxt
        if gain.max() <= 1e-12:
            break
        x[np.argmax(gain)] += 1
    return x


def round_largest_remainder(weights: np.ndarray, N: int, floor_min: int = 0) -> np.ndarray:
    """Split N integer units in proportion to weights, each at least floor_min."""
    n = len(weights)
    base = np.full(n, floor_min)
    rest = N - base.sum()
    w = np.asarray(weights, dtype=float)
    w = w / w.sum() if w.sum() > 0 else np.full(n, 1.0 / n)
    raw = w * rest
    x = np.floor(raw).astype(int)
    order = np.argsort(-(raw - x))
    x[order[: rest - x.sum()]] += 1
    return base + x


# ---------- baselines ----------

def equal_allocation(N: int, n: int = 18) -> np.ndarray:
    return round_largest_remainder(np.ones(n), N)


def proportional_allocation(weights: np.ndarray, N: int) -> np.ndarray:
    return round_largest_remainder(weights, N)
