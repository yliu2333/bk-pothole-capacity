"""
Final-report experiments: service-rule constraints, course-method baselines, and
the value of a better forecast. Reuses the data, capacity and scenarios of run_backtest.py.

  1. Pick the fairness weight on 2024 (validation), never on the 2025 test weeks:
     the weight with the lowest worst-district wait whose average wait is at most
     5% above the ILP without the fairness term.
  2. Compare all methods on the 2025 test weeks, in three capacity scenarios,
     averaged over several scenario seeds.
  3. Trade-off curve: fairness weight vs. average and worst-district wait (2025).
  4. Perfect-forecast bound: how much waiting is due to forecast error.

Outputs: results/constraints_{validation,test,tradeoff,forecast_value}.csv

    python run_constraints.py      # about 25 min on 2 cores
"""
import json
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

import run_backtest as rb
from forecast import DISTRICTS, GLM_TRAIN_PATH, fit_dispersion, sample_scenarios
from mdp import allocate_mdp, value_functions
from model import (expected_unmet, greedy_saa, proportional_allocation, solve_constrained,
                   solve_saa)

OUT = Path(__file__).resolve().parent / "results"
K, ALPHA, S = rb.CONFIG["K"], rb.CONFIG["default_alpha"], rb.CONFIG["n_scenarios"]
SCALES, SEEDS = rb.CONFIG["scale_grid"], [2026, 2027, 2028, 2029, 2030]
WEIGHTS = [0, 5, 10, 20, 50, 100]
MAX_AVG_INCREASE = 0.05
VALIDATION_START = pd.Timestamp("2024-01-01")

ILP, DEADLINE, FAIR, FULL = "ILP", "ILP + deadline", "ILP + fairness", "ILP + both"
POINT, MDP = "Point-forecast optimization", "MDP (per district)"
HEUR, DOT = "Forecast-proportional", "DOT historical"


@lru_cache(maxsize=None)
def load_weeks(split, seed):
    """Weekly inputs for 'test' (2025) or 'validation' (2024, GLM fitted values)."""
    w = rb.load()
    k = fit_dispersion(w[w["split"] == "train"], "glm")
    r = rb.requests_per_workorder(w)
    if split == "test":
        items = rb.weekly_inputs(w, k, {**rb.CONFIG, "seed": seed})
    else:
        rng = np.random.default_rng(seed)
        kk = np.array([k[d] for d in DISTRICTS])
        f = pd.read_csv(GLM_TRAIN_PATH, parse_dates=["week"])
        mu_all = f.pivot(index="week", columns="community_board", values="mu_nb")[DISTRICTS]
        y, wo = (w.pivot(index="week", columns="community_board", values=c)[DISTRICTS]
                 for c in ["new_requests", "dot_workorders_closed"])
        items = []
        for wk in mu_all.index[mu_all.index >= VALIDATION_START]:
            mu = mu_all.loc[wk].clip(lower=0.5).to_numpy()
            hist = y.loc[(y.index < wk) & (y.index >= wk - pd.Timedelta(weeks=52))]
            items.append({"week": wk, "mu": mu, "scen": sample_scenarios(mu, kk, S, rng),
                          "actual": y.loc[wk].to_numpy(), "wo": wo.loc[wk].to_numpy(),
                          "last_year": hist.sum().to_numpy()})
    return items, r


@lru_cache(maxsize=None)
def mdp_values(scale):
    """Value functions from training weeks only."""
    w = rb.load()
    t = w[w["split"] == "train"]
    k = fit_dispersion(t, "glm")
    means = t.groupby("community_board")["new_requests"].mean()[DISTRICTS].to_numpy()
    avg_units = scale * t["new_requests"].sum() / t["week"].nunique() / K
    return value_functions(means, [k[d] for d in DISTRICTS], K, avg_units)


def allocate(method, it, backlog, N, scale, weight):
    scen, usual = it["scen"] + backlog, it["last_year"] / 52
    if method == ILP:
        return solve_saa(scen, K, N, ALPHA)
    if method in (DEADLINE, FAIR, FULL):
        return solve_constrained(scen, K, N, ALPHA, backlog, usual,
                                 deadline=method != FAIR,
                                 fairness=0.0 if method == DEADLINE else weight)
    if method == POINT:      # one scenario = the mean; spare units go out in proportion
        need = it["mu"] + backlog
        x = solve_saa(need[None, :], K, N, ALPHA)
        return x + proportional_allocation(need, N - x.sum())
    if method == MDP:
        return allocate_mdp(scen, K, N, ALPHA, mdp_values(scale))
    if method == HEUR:
        return proportional_allocation(it["mu"] + backlog, N)
    if method == DOT:
        return proportional_allocation(it["wo"], N)
    raise ValueError(method)


def simulate(job):
    split, method, scale, seed, weight = job
    items, r = load_weeks(split, seed)
    budget = rb.budget_from_throughput(K, scale, r)
    backlog, waiting, demand = (np.zeros(len(DISTRICTS)) for _ in range(3))
    late, beats_greedy = 0.0, 0
    for it in items:
        N = budget(it)
        x = allocate(method, it, backlog, N, scale, weight)
        assert x.sum() <= N
        if method == FULL:   # weeks in which greedy would have picked a different plan
            scen = it["scen"] + backlog
            beats_greedy += (expected_unmet(x, scen, K)
                             > expected_unmet(greedy_saa(scen, K, N, ALPHA), scen, K) + 1e-6)
        late += np.maximum(backlog - K * x, 0).sum()
        work = backlog + it["actual"]
        backlog = work - np.minimum(work, K * x)
        waiting += backlog
        demand += it["actual"]
    wait = 7 * waiting / demand
    return {"split": split, "method": method, "scale": scale, "seed": seed, "weight": weight,
            "avg_wait_days": 7 * waiting.sum() / demand.sum(),
            "worst_wait_days": wait.max(), "worst_district": DISTRICTS[int(wait.argmax())],
            "past_deadline": late, "final_backlog": backlog.sum(),
            "weeks_differs_from_greedy": beats_greedy}


def forecast_value():
    """Same ILP, GLM forecast vs. actual demand known in advance (unattainable bound)."""
    items, r = load_weeks("test", SEEDS[0])
    perfect = [{**it, "scen": it["actual"][None, :].astype(float)} for it in items]
    rows = []
    for scale in SCALES:
        for name, its in [("GLM forecast", items), ("Perfect forecast", perfect)]:
            o = rb.simulate("ILP (SAA)", its, rb.budget_from_throughput(K, scale, r), ALPHA, K,
                            greedy_saa)
            rows.append({"scale": scale, "forecast": name,
                         "avg_wait_days": 7 * o["avg_wait_weeks"]})
    return pd.DataFrame(rows)


def main():
    pd.set_option("display.width", 170)
    default = rb.CONFIG["default_scale"]
    with ProcessPoolExecutor(2) as pool:
        # 1. fairness weight, chosen on 2024
        jobs = [("validation", FULL if v else DEADLINE, default, s, v)
                for v in WEIGHTS for s in SEEDS[:2]]
        val = pd.DataFrame(pool.map(simulate, jobs))
        val.to_csv(OUT / "constraints_validation.csv", index=False)
        m = val.groupby("weight")[["avg_wait_days", "worst_wait_days"]].mean()
        ok = m[m["avg_wait_days"] <= (1 + MAX_AVG_INCREASE) * m.loc[0, "avg_wait_days"]]
        weight = int(ok["worst_wait_days"].idxmin())
        print(m.round(2), "\nchosen fairness weight:", weight, flush=True)

        # 2. test comparison
        jobs = [("test", meth, sc, s, weight if meth in (FAIR, FULL) else 0)
                for sc in SCALES for meth in [ILP, DEADLINE, FAIR, FULL, POINT, MDP, HEUR, DOT]
                for s in (SEEDS if meth not in (POINT, HEUR, DOT) else SEEDS[:1])]
        test = pd.DataFrame(pool.map(simulate, jobs))
        test.to_csv(OUT / "constraints_test.csv", index=False)
        cols = ["avg_wait_days", "worst_wait_days", "past_deadline", "weeks_differs_from_greedy"]
        g = test.groupby(["scale", "method"], sort=False)[cols]
        print(g.mean().round(2).join(g.std()[cols[:2]].round(2), rsuffix="_sd"), flush=True)

        # 3. trade-off on the test weeks
        jobs = [("test", FULL if v else DEADLINE, sc, s, v)
                for sc in (1.0, default) for v in WEIGHTS for s in SEEDS[:2]]
        trade = pd.DataFrame(pool.map(simulate, jobs))
        trade.to_csv(OUT / "constraints_tradeoff.csv", index=False)
        print(trade.groupby(["scale", "weight"])[cols[:3]].mean().round(2), flush=True)

    # 4. value of the forecast
    fv = forecast_value()
    fv.to_csv(OUT / "constraints_forecast_value.csv", index=False)
    print(fv.round(2).to_string(index=False))
    (OUT / "constraints_config.json").write_text(json.dumps(
        {"fairness_weight": weight, "weights_tested": WEIGHTS, "seeds": SEEDS,
         "max_avg_increase": MAX_AVG_INCREASE, "validation": "2024", "test": "2025"}, indent=2))


if __name__ == "__main__":
    main()
