"""
Check a data folder against the data contract. Run before pushing real data.

    python validate.py mock/
    python validate.py ../data/processed/
"""
import json
import sys
from pathlib import Path

import pandas as pd

DISTRICTS = {f"BK{i:02d}" for i in range(1, 19)}


def check(cond: bool, msg: str, errors: list) -> None:
    if not cond:
        errors.append(msg)


def main(folder: Path) -> int:
    errors: list[str] = []

    dem = pd.read_csv(folder / "demand_weekly.csv")
    check(list(dem.columns) == ["week_start", "district", "n_requests"],
          f"demand columns wrong: {list(dem.columns)}", errors)
    wk = pd.to_datetime(dem["week_start"])
    check((wk.dt.dayofweek == 0).all(), "demand week_start must be Monday", errors)
    check(set(dem["district"]) <= DISTRICTS,
          f"unknown districts: {set(dem['district']) - DISTRICTS}", errors)
    check((dem["n_requests"] >= 0).all(), "negative n_requests", errors)
    check(not dem.duplicated(["week_start", "district"]).any(),
          "duplicate (week_start, district) rows", errors)
    n_weeks = dem["week_start"].nunique()
    check(len(dem) == n_weeks * 18,
          "every week needs all 18 districts (fill missing with 0)", errors)

    cap = pd.read_csv(folder / "capacity_weekly.csv")
    check(list(cap.columns) == ["week_start", "n_ctz", "n_yrd"],
          f"capacity columns wrong: {list(cap.columns)}", errors)
    check((pd.to_datetime(cap["week_start"]).dt.dayofweek == 0).all(),
          "capacity week_start must be Monday", errors)
    check(set(cap["week_start"]) == set(dem["week_start"]),
          "demand and capacity must cover the same weeks", errors)

    params = json.loads((folder / "params.json").read_text())
    for k in ["r", "alpha", "service_days", "train_end", "test_start", "test_end"]:
        check(k in params, f"params.json missing '{k}'", errors)

    if errors:
        print("FAIL")
        for e in errors:
            print("  -", e)
        return 1
    print(f"OK: {n_weeks} weeks x 18 districts")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "mock")))
