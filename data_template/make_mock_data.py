"""
Generate mock data that follows the project's data contract (see README.md).

Use it so the optimization code can run before the real demand / capacity
files are ready. Real files from A (demand) and B (capacity) must have exactly
the same columns, so swapping mock -> real needs no code change.

Usage:
    python make_mock_data.py            # writes into ./mock/
    python make_mock_data.py --seed 7
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

START = "2023-01-02"   # same window as 02_weekly_all_18_districts.csv
END = "2025-12-22"
DISTRICTS = [f"{i:02d} BROOKLYN" for i in range(1, 19)]


def main(seed: int, out_dir: Path) -> None:
    rng = np.random.default_rng(seed)
    out_dir.mkdir(parents=True, exist_ok=True)

    weeks = pd.date_range(START, END, freq="W-MON")

    # seasonality: peak Feb-Mar, trough Oct-Nov
    doy = weeks.dayofyear.to_numpy()
    season = 1.0 + 0.6 * np.cos(2 * np.pi * (doy - 60) / 365.25)

    # district base rates: uneven on purpose (about 4x spread, like real data)
    base = rng.uniform(4, 16, size=len(DISTRICTS))

    # ---- demand_weekly.csv (owner: A) ----
    rows = []
    nb_k = 5.0  # Negative Binomial dispersion, so variance > mean
    for d, b in zip(DISTRICTS, base):
        mu = b * season
        p = nb_k / (nb_k + mu)
        n = rng.negative_binomial(nb_k, p)
        for w, cnt in zip(weeks, n):
            rows.append((w.date().isoformat(), d, int(cnt)))
    demand = pd.DataFrame(rows, columns=["week", "community_board", "new_requests"])
    demand.to_csv(out_dir / "demand_weekly.csv", index=False)

    # ---- capacity_weekly.csv (owner: B) ----
    total_mu = base.sum() * season
    n_ctz = rng.poisson(0.5 * total_mu)       # work orders, not requests
    n_yrd = rng.poisson(0.45 * total_mu)
    capacity = pd.DataFrame({
        "week": [w.date().isoformat() for w in weeks],
        "n_ctz": n_ctz,
        "n_yrd": n_yrd,
    })
    capacity.to_csv(out_dir / "capacity_weekly.csv", index=False)

    # ---- params.json (owner: B for r, C for the rest) ----
    params = {
        "r": 2.0,                    # 311 requests (all, as in 02 file) per CTZ work order
        "r_by_year": {},             # e.g. {"2023": 1.9, "2024": 2.1}
        "alpha": 0.5,                # min coverage: x_d >= alpha * C / 18
        "service_days": 15,          # completion standard
        "train_end": "2024-12-23",   # same split as 02 file
        "test_start": "2024-12-30",
        "test_end": "2025-12-22",
        "is_mock": True,
    }
    (out_dir / "params.json").write_text(json.dumps(params, indent=2))

    print(f"wrote {len(demand)} demand rows, {len(capacity)} capacity rows -> {out_dir}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", type=Path, default=Path(__file__).parent / "mock")
    a = ap.parse_args()
    main(a.seed, a.out)
