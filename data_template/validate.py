"""
Check a data folder against the data contract. Run before pushing real data.

    python validate.py mock/
    python validate.py ..            # repo root: uses 02_weekly_all_18_districts.csv

Demand file: demand_weekly.csv, or 02_weekly_all_18_districts.csv if that is absent.
Extra columns (lags, sin/cos, split ...) are allowed; only the key columns are checked.
"""
import json
import sys
from pathlib import Path

import pandas as pd

DISTRICTS = {f"{i:02d} BROOKLYN" for i in range(1, 19)}
DEMAND_KEYS = ["week", "community_board", "new_requests"]
CAPACITY_KEYS = ["week", "n_ctz", "n_yrd"]


def check(cond: bool, msg: str, errors: list) -> None:
    if not cond:
        errors.append(msg)


def main(folder: Path) -> int:
    errors: list[str] = []

    dem_path = folder / "demand_weekly.csv"
    if not dem_path.exists():
        dem_path = folder / "02_weekly_all_18_districts.csv"
    dem = pd.read_csv(dem_path)
    missing = set(DEMAND_KEYS) - set(dem.columns)
    if missing:
        print(f"FAIL\n  - {dem_path.name} missing columns: {missing}")
        return 1

    check((pd.to_datetime(dem["week"]).dt.dayofweek == 0).all(),
          "demand week must be Monday", errors)
    check(set(dem["community_board"]) <= DISTRICTS,
          f"unknown districts: {set(dem['community_board']) - DISTRICTS}", errors)
    check((dem["new_requests"] >= 0).all(), "negative new_requests", errors)
    check(not dem.duplicated(["week", "community_board"]).any(),
          "duplicate (week, community_board) rows", errors)
    n_weeks = dem["week"].nunique()
    check(len(dem) == n_weeks * 18,
          "every week needs all 18 districts (fill missing with 0)", errors)

    cap_path = folder / "capacity_weekly.csv"
    if cap_path.exists():
        cap = pd.read_csv(cap_path)
        check(list(cap.columns) == CAPACITY_KEYS,
              f"capacity columns wrong: {list(cap.columns)}", errors)
        check((pd.to_datetime(cap["week"]).dt.dayofweek == 0).all(),
              "capacity week must be Monday", errors)
        check(set(cap["week"]) == set(dem["week"]),
              "demand and capacity must cover the same weeks", errors)
    else:
        print("note: capacity_weekly.csv not found yet, skipped")

    params_path = folder / "params.json"
    if params_path.exists():
        params = json.loads(params_path.read_text())
        for k in ["r", "alpha", "service_days", "train_end", "test_start", "test_end"]:
            check(k in params, f"params.json missing '{k}'", errors)
    else:
        print("note: params.json not found yet, skipped")

    if errors:
        print("FAIL")
        for e in errors:
            print("  -", e)
        return 1
    print(f"OK: {dem_path.name}, {n_weeks} weeks x 18 districts")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "mock")))
