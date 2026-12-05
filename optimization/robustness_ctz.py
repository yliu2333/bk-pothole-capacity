"""
Robustness check: build capacity from citizen-reported (CTZ) work orders only.

Main results use all closed work orders (CTZ + YRD + other). Here capacity is
    scale * r_ctz * (CTZ work orders closed in Brooklyn in week t)
with r_ctz = 311 requests per CTZ work order on the train weeks.
Uses the greedy solver, which reaches the same optimum as the ILP.

    python robustness_ctz.py      # writes results/robustness_ctz.csv
"""
from pathlib import Path

import pandas as pd

import run_backtest as rb
from forecast import DISTRICTS, fit_dispersion
from model import greedy_saa

ROOT = Path(__file__).resolve().parent
DETAIL = ROOT.parent / "dot_311_alignment" / "02_DOT_closed_workorders_assigned.csv"


def main(scale: float = 1.2, K: int = 5, alpha: float = 0.5) -> None:
    w = rb.load()
    k = fit_dispersion(w[w["split"] == "train"], rb.CONFIG["forecast"])
    items = rb.weekly_inputs(w, k, rb.CONFIG)

    d = pd.read_csv(DETAIL)
    d = d[d["community_board"].notna()]
    print(f"work orders matched to a district: {len(d)} of {len(pd.read_csv(DETAIL))}")
    ctz = (d[d["source"] == "CTZ"]
           .groupby(["close_week", "community_board"]).size()
           .unstack(fill_value=0).reindex(columns=DISTRICTS, fill_value=0))
    ctz.index = pd.to_datetime(ctz.index)

    train = w[w["split"] == "train"]
    r_ctz = train["new_requests"].sum() / ctz.loc[ctz.index.isin(train["week"].unique())].values.sum()
    r_all = rb.requests_per_workorder(w)
    for it in items:
        it["ctz_total"] = ctz.reindex([it["week"]], fill_value=0).values.sum()

    budgets = {
        "all work orders": rb.budget_from_throughput(K, scale, r_all),
        "CTZ only": lambda it: int(round(scale * r_ctz * it["ctz_total"] / K)),
    }
    rows = []
    for name, budget in budgets.items():
        for m in rb.METHODS:
            out = rb.simulate(m, items, budget, alpha, K, greedy_saa)
            rows.append({"capacity": name, "method": m,
                         "avg_wait_days": out["avg_wait_weeks"] * 7,
                         "worst_district_wait_days": out["worst_district_wait"] * 7,
                         "worst_district": out["worst_district"]})
    res = pd.DataFrame(rows)
    res.to_csv(ROOT / "results" / "robustness_ctz.csv", index=False)
    print(f"r_all = {r_all:.2f}, r_ctz = {r_ctz:.2f}")
    print(res.round(1).to_string(index=False))


if __name__ == "__main__":
    main()
