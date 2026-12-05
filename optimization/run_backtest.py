"""
Rolling weekly backtest on the test split (2024-12-30 to 2025-12-22).

Each week, for every method:
  1. observe the open backlog b[d] carried over from earlier weeks
  2. forecast new demand mu[d] (forecast.py; GLM by default) and draw S scenarios
  3. set the number of allocation units N = capacity / K
  4. allocate units x[d]
  5. new requests arrive (actual data); serve min(b + D, K x); the rest carries over

Capacity
  Main results use DOT's observed repair throughput:
      capacity_t = scale * r * (DOT work orders closed in Brooklyn in week t)
  r = 311 requests per closed work order on the train weeks (about 2.06).
  Closed work orders measure throughput, not maximum capacity, so scale in
  {1.0, 1.2, 1.4} gives low / medium / high capacity scenarios.
  A second experiment sets capacity = rho * forecast demand (sensitivity check).

Methods
  ILP (SAA)              the model in model.py, backlog-aware
  Forecast-proportional  proportional to forecast + backlog
  DOT historical         proportional to the work orders DOT actually closed
                         in each district that week (DOT's realized split)
  Last-year share        proportional to each district's last 52 weeks of requests
  Equal                  N / 18 each

Metrics over the test period
  avg_wait_weeks        sum of end-of-week backlog / total demand
                        (Little's law: average weeks a request waits beyond its arrival week)
  worst_district_wait   the largest district-level avg_wait_weeks (fairness)
  final_backlog         open requests at the end of the test period

Outputs
  results/summary.csv, results/ilp_vs_lp.csv, results/config.json
  allocation.csv   weekly allocations at the default setting (data contract)

Usage
  python run_backtest.py          # exact ILP everywhere (~7 min)
  python run_backtest.py --fast   # greedy marginal analysis (same optimum, ~30 s)
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from forecast import DISTRICTS, fit_dispersion, predict_mu, sample_scenarios
from model import (equal_allocation, expected_unmet, greedy_saa, min_coverage,
                   proportional_allocation, round_largest_remainder, solve_saa)

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / "311_cleaned" / "02_weekly_all_18_districts.csv"
DOT = ROOT.parent / "dot_311_alignment" / "01_weekly_311_DOT_aligned.csv"

CONFIG = {
    "K": 5,                              # requests per allocation unit (assumed; not observable)
    "K_grid": [1, 2, 5, 10, 20],         # sensitivity test for K
    "forecast": "glm",                   # "glm" (demand model) or "ma4" (4-week average)
    "n_scenarios": 100,
    "seed": 2026,
    "scale_grid": [1.0, 1.2, 1.4],       # capacity = scale * historical throughput
    "default_scale": 1.2,
    "rho_grid": [1.0, 1.1, 1.2, 1.4],    # sensitivity: capacity = rho * forecast demand
    "alpha_grid": [0.0, 0.25, 0.5, 0.75, 1.0],
    "default_alpha": 0.5,
}
METHODS = ["ILP (SAA)", "Forecast-proportional", "DOT historical", "Last-year share", "Equal"]


def load():
    w = pd.read_csv(DATA, parse_dates=["week"])
    dot = pd.read_csv(DOT, parse_dates=["week"],
                      usecols=["week", "community_board", "dot_workorders_closed"])
    w = w.merge(dot, on=["week", "community_board"], how="left", validate="1:1")
    if w["dot_workorders_closed"].isna().any():
        raise SystemExit("DOT work orders missing for some week x district")
    return w.sort_values(["week", "community_board"]).reset_index(drop=True)


def requests_per_workorder(w):
    """r on the train weeks only, so the test period is not used to calibrate."""
    t = w[w["split"] == "train"]
    return t["new_requests"].sum() / t["dot_workorders_closed"].sum()


def weekly_inputs(w, k, cfg):
    """Per test week: forecast, scenarios, actual demand, DOT work orders, last-year totals."""
    rng = np.random.default_rng(cfg["seed"])
    kk = np.array([k[d] for d in DISTRICTS])
    pivot = w.pivot(index="week", columns="community_board", values="new_requests")[DISTRICTS]
    items = []
    for wk, g in w[w["split"] == "test"].groupby("week"):
        g = g.set_index("community_board").loc[DISTRICTS]
        mu = predict_mu(g.reset_index(), cfg["forecast"]).to_numpy()
        hist = pivot.loc[(pivot.index < wk) & (pivot.index >= wk - pd.Timedelta(weeks=52))]
        items.append({
            "week": wk,
            "mu": mu,
            "scen": sample_scenarios(mu, kk, cfg["n_scenarios"], rng),
            "actual": g["new_requests"].to_numpy(),
            "wo": g["dot_workorders_closed"].to_numpy(),
            "last_year": hist.sum().to_numpy(),
        })
    return items


def budget_from_throughput(K, scale, r):
    return lambda it: int(round(scale * r * it["wo"].sum() / K))


def budget_from_forecast(K, rho):
    return lambda it: int(round(rho * it["mu"].sum() / K))


def allocate(method, it, backlog, N, alpha, K, solver):
    if method == "ILP (SAA)":
        return solver(it["scen"] + backlog, K, N, alpha)   # known backlog + uncertain demand
    if method == "Forecast-proportional":
        return proportional_allocation(it["mu"] + backlog, N)
    if method == "DOT historical":
        return proportional_allocation(it["wo"], N)
    if method == "Last-year share":
        return proportional_allocation(it["last_year"], N)
    if method == "Equal":
        return equal_allocation(N)
    raise ValueError(method)


def simulate(method, items, budget, alpha, K, solver, keep=None):
    backlog = np.zeros(len(DISTRICTS))
    tot_demand = np.zeros(len(DISTRICTS))
    tot_backlog = np.zeros(len(DISTRICTS))
    for it in items:
        N = budget(it)
        x = allocate(method, it, backlog, N, alpha, K, solver)
        work = backlog + it["actual"]
        served = np.minimum(work, K * x)
        backlog = work - served
        tot_demand += it["actual"]
        tot_backlog += backlog
        if keep is not None:
            keep.extend({"week": it["week"].date().isoformat(), "community_board": d,
                         "x": int(v) * K, "method": method}
                        for d, v in zip(DISTRICTS, x))
    wait_d = tot_backlog / tot_demand
    return {
        "avg_wait_weeks": tot_backlog.sum() / tot_demand.sum(),
        "worst_district_wait": wait_d.max(),
        "worst_district": DISTRICTS[int(wait_d.argmax())],
        "final_backlog": int(backlog.sum()),
        "demand": int(tot_demand.sum()),
    }


def ilp_vs_lp(items, budget, alpha, K):
    """Along the ILP trajectory, compare the exact ILP with LP relaxation + rounding."""
    rows, backlog, greedy_ok = [], np.zeros(len(DISTRICTS)), 0
    for it in items:
        N = budget(it)
        L = min_coverage(N, alpha)
        scen = it["scen"] + backlog
        x_ilp = solve_saa(scen, K, N, alpha)
        x_lp = solve_saa(scen, K, N, alpha, integer=False)
        x_rnd = round_largest_remainder(x_lp - L, N, floor_min=L)
        greedy_ok += np.isclose(expected_unmet(greedy_saa(scen, K, N, alpha), scen, K),
                                expected_unmet(x_ilp, scen, K))
        rows.append({
            "week": it["week"].date().isoformat(), "N": N,
            "lp_fractional_districts": int((np.abs(x_lp - np.round(x_lp)) > 1e-6).sum()),
            "saa_unmet_lp_bound": expected_unmet(x_lp, scen, K),
            "saa_unmet_ilp": expected_unmet(x_ilp, scen, K),
            "saa_unmet_lp_rounded": expected_unmet(x_rnd, scen, K),
            "districts_changed_by_rounding": int((x_rnd != x_ilp).sum()),
        })
        work = backlog + it["actual"]
        backlog = work - np.minimum(work, K * x_ilp)
    print(f"greedy check: same objective as ILP in {greedy_ok}/{len(items)} weeks")
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fast", action="store_true", help="greedy solver (same optimum)")
    args = ap.parse_args()

    cfg, K = CONFIG, CONFIG["K"]
    a0, s0 = cfg["default_alpha"], cfg["default_scale"]
    solver = greedy_saa if args.fast else solve_saa
    w = load()
    r = requests_per_workorder(w)
    k = fit_dispersion(w[w["split"] == "train"], cfg["forecast"])
    items = weekly_inputs(w, k, cfg)
    print(f"r = {r:.3f} requests per closed work order (train weeks)")

    rows, alloc = [], []

    def run(exp, budget, k_unit, alpha, methods, setting, keep=None, its=None):
        for m in methods:
            rows.append({"experiment": exp, "setting": setting, "K": k_unit, "alpha": alpha,
                         "method": m, **simulate(m, its or items, budget, alpha, k_unit,
                                                 solver, keep)})
            print(exp, setting, m, round(rows[-1]["avg_wait_weeks"] * 7, 2), "days", flush=True)

    # 1. main: capacity from DOT throughput
    for s in cfg["scale_grid"]:
        run("throughput", budget_from_throughput(K, s, r), K, a0, METHODS, s,
            keep=alloc if s == s0 else None)
    # 2. sensitivity: capacity = rho * forecast
    for rho in cfg["rho_grid"]:
        run("forecast_rho", budget_from_forecast(K, rho), K, a0, METHODS, rho)
    # 3. minimum coverage
    base = budget_from_throughput(K, s0, r)
    for alpha in cfg["alpha_grid"]:
        run("alpha", base, K, alpha, ["ILP (SAA)"], s0)
    # 4. unit size K
    for k_unit in cfg["K_grid"]:
        run("K", budget_from_throughput(k_unit, s0, r), k_unit, a0, METHODS, s0)
    # 5. forecast source: demand model (GLM) vs 4-week average
    for src in ["glm", "ma4"]:
        its = items if src == cfg["forecast"] else weekly_inputs(
            w, fit_dispersion(w[w["split"] == "train"], src), {**cfg, "forecast": src})
        run("forecast", base, K, a0, ["ILP (SAA)", "Forecast-proportional"], src, its=its)

    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    summary = pd.DataFrame(rows)
    summary.to_csv(out / "summary.csv", index=False)
    pd.DataFrame(alloc).to_csv(ROOT / "allocation.csv", index=False)
    lp = ilp_vs_lp(items, base, a0, K)
    lp.to_csv(out / "ilp_vs_lp.csv", index=False)
    (out / "config.json").write_text(json.dumps(
        {**cfg, "r_requests_per_workorder": r, "solver": "greedy" if args.fast else "ilp",
         "dispersion_k": k}, indent=2))

    pd.set_option("display.width", 170)
    show = summary.assign(avg_wait_days=summary["avg_wait_weeks"] * 7,
                          worst_wait_days=summary["worst_district_wait"] * 7)
    print(show[["experiment", "setting", "K", "alpha", "method", "avg_wait_days",
                "worst_wait_days", "worst_district", "final_backlog"]].round(2).to_string(index=False))
    print(lp.drop(columns=["week"]).describe().loc[["mean", "min", "max"]].round(2).to_string())


if __name__ == "__main__":
    main()
