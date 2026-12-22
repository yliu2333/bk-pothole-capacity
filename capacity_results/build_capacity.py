"""Rebuild Brooklyn's pothole capacity tables and figures."""

import argparse
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DEMAND = ROOT / "311_cleaned"
ALIGNMENT = ROOT / "dot_311_alignment"
START = pd.Timestamp("2023-01-02")
TEST_START = pd.Timestamp("2024-12-30")
STOP = pd.Timestamp("2025-12-29")
WEEKS = pd.date_range(START, STOP, freq="W-MON", inclusive="left", name="week")
BOARDS = [f"{i:02d} BROOKLYN" for i in range(1, 19)]
KEYS = ["week", "community_board"]
DOT_FIELDS = ["defnum", "boro", "rptdate", "rptclosed", "source"]
SERVICE_DAYS = 15
SCALE, UNIT = 1.2, 5


def monday(dates):
    return dates.dt.to_period("W-SUN").dt.start_time


def in_window(dates):
    return dates.ge(START) & dates.lt(STOP)


def read_dot(path, extra=()):
    data = pd.read_csv(path, usecols=DOT_FIELDS + list(extra))
    if data[DOT_FIELDS].isna().any().any() or not data["boro"].eq("B").all():
        raise ValueError(f"Missing DOT fields or non-Brooklyn orders in {path.name}")
    for col in ("rptdate", "rptclosed"):
        data[col] = pd.to_datetime(data[col], format="%Y/%m/%d %H:%M:%S")
    return data


def load_inputs():
    requests = pd.read_csv(
        DEMAND / "01_filtered_request_details.csv",
        usecols=["unique_key", "created_date", "closed_date", "community_board"],
    )
    for col in ("created_date", "closed_date"):
        requests[col] = pd.to_datetime(requests[col], format="%Y-%m-%d %H:%M:%S")
    if (requests["unique_key"].isna().any() or not requests["unique_key"].is_unique
            or not in_window(requests["created_date"]).all()
            or not requests["community_board"].isin(BOARDS).all()):
        raise ValueError("Check 311 request IDs, creation dates and districts.")
    requests["week"] = monday(requests["created_date"])

    orders = read_dot(ALIGNMENT / "02_DOT_closed_workorders_assigned.csv",
                      ["community_board", "close_week"])
    orders["week"] = monday(orders["rptclosed"])
    if (not in_window(orders["rptclosed"]).all()
            or not orders["week"].eq(pd.to_datetime(orders["close_week"])).all()
            or not orders["community_board"].dropna().isin(BOARDS).all()):
        raise ValueError("Check DOT closure dates, Monday labels and districts.")

    late = read_dot(HERE / "dot_closed_after_study_window.csv")
    if not (in_window(late["rptdate"]) & late["rptclosed"].ge(STOP)).all():
        raise ValueError("Unexpected report or closure date in the late-closure file.")
    if not pd.concat([orders["defnum"], late["defnum"]]).is_unique:
        raise ValueError("Duplicate DOT defect ID across the two extracts.")
    return requests, orders, late


def weekly_counts(requests, orders):
    grid = pd.MultiIndex.from_product([WEEKS, BOARDS], names=KEYS)
    counts = pd.DataFrame(index=grid)
    counts["new_requests"] = requests.groupby(KEYS).size().reindex(grid, fill_value=0)
    # Unmatched orders count toward borough totals only.
    matched = orders.dropna(subset=["community_board"])
    counts["dot_workorders_closed"] = matched.groupby(KEYS).size().reindex(grid, fill_value=0)
    for path, columns in [
        (DEMAND / "02_weekly_all_18_districts.csv", ["new_requests"]),
        (ALIGNMENT / "01_weekly_311_DOT_aligned.csv", ["new_requests", "dot_workorders_closed"]),
    ]:
        panel = pd.read_csv(path, parse_dates=["week"]).set_index(KEYS, verify_integrity=True)
        panel = panel.sort_index()
        pd.testing.assert_index_equal(panel.index, grid)
        pd.testing.assert_frame_equal(panel[columns], counts[columns], check_exact=True)
        is_train = panel.index.get_level_values("week") < TEST_START
        if not (panel.loc[is_train, "split"].eq("train").all()
                and panel.loc[~is_train, "split"].eq("test").all()):
            raise ValueError(f"Unexpected train/test labels in {path.name}")

    weekly = counts.groupby(level="week").sum().rename(columns={
        "new_requests": "n_311_created", "dot_workorders_closed": "n_dot_aligned",
    })
    by_source = orders.groupby(["week", "source"]).size().unstack(fill_value=0)
    weekly[["n_ctz_brooklyn", "n_yrd_brooklyn"]] = by_source[["CTZ", "YRD"]].reindex(
        WEEKS, fill_value=0
    )
    weekly["split"] = "train"
    weekly.loc[TEST_START:, "split"] = "test"
    return weekly


def ratio_row(period_type, period, weeks):
    totals = weeks[["n_311_created", "n_dot_aligned", "n_ctz_brooklyn"]].sum()
    demand, aligned, ctz = totals
    if aligned == 0 or ctz == 0:
        raise ValueError(f"Zero denominator for {period_type} {period}")
    return {
        "period_type": period_type, "period": str(period), "weeks": len(weeks),
        **totals.to_dict(),
        "r_aligned_all": demand / aligned, "r_brooklyn_ctz": demand / ctz,
    }


def period_ratios(weekly):
    rows = [ratio_row("overall", "2023-2025", weekly)]
    for label, periods in [
        ("split", weekly["split"]),
        ("year", weekly.index.year),
        ("quarter", weekly.index.to_period("Q")),
    ]:
        for period, group in weekly.groupby(periods, sort=False):
            rows.append(ratio_row(label, period, group))
    return pd.DataFrame(rows)


def summarize_duration(label, basis, days):
    valid = days[days.ge(0)]
    if valid.empty:
        raise ValueError(f"No valid intervals for {label} ({basis})")
    within_15 = valid.le(SERVICE_DAYS).sum()
    return {
        "series": label,
        "time_basis": basis,
        "cohort_n": len(days),
        "valid_date_pairs": len(valid),
        "missing_close_date": days.isna().sum(),
        "invalid_negative_interval": days.lt(0).sum(),
        "median_days": valid.median(),
        "p90_days": valid.quantile(0.9),
        "within_15_count": within_15,
        "within_15_rate_valid_pairs": within_15 / len(valid),
        "within_15_documented_fraction_of_cohort": within_15 / len(days),
        "lt_1_day": valid.lt(1).sum(),
        "days_1_to_lt_2": ((valid >= 1) & (valid < 2)).sum(),
        "days_2_to_lt_4": ((valid >= 2) & (valid < 4)).sum(),
        "days_4_to_lt_8": ((valid >= 4) & (valid < 8)).sum(),
        "days_8_to_15": valid.between(8, 15).sum(),
        "gt_15_days": valid.gt(15).sum(),
    }


def completion_times(requests, orders, late):
    start, end = requests["created_date"], requests["closed_date"]
    elapsed = (end - start).dt.total_seconds() / 86400
    calendar = (end.dt.normalize() - start.dt.normalize()).dt.days
    # Preserve negative intervals even when both timestamps fall on the same day.
    calendar = calendar.mask(elapsed.lt(0), elapsed)
    rows = [
        summarize_duration("311 requests in repo demand", "elapsed", elapsed),
        summarize_duration("311 requests in repo demand", "calendar_days", calendar),
    ]
    reported = pd.concat([orders.loc[in_window(orders["rptdate"]), DOT_FIELDS], late],
                         ignore_index=True)
    days = (reported["rptclosed"] - reported["rptdate"]).dt.total_seconds() / 86400
    # DOT records dates only, so both time bases coincide.
    for label, sample in [
        ("DOT work orders, all sources", days),
        ("DOT work orders, CTZ", days[reported["source"].eq("CTZ")]),
    ]:
        for basis in ("elapsed", "calendar_days"):
            rows.append(summarize_duration(label, basis, sample))
    return pd.DataFrame(rows)


def plot_figures(weekly, completion, results_dir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt

    plt.style.use("default")
    weekly = weekly.reset_index()
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(weekly["week"], weekly["n_311_created"], label="311 requests created")
    ax.plot(weekly["week"], weekly["capacity_311_default"], "--", label="Modeled capacity (1.2× scenario)")
    ax.set(
        title="Figure 3. Weekly demand and modeled capacity",
        xlabel="Week starting Monday",
        ylabel="311 requests per week",
        ylim=(0, None),
        xlim=(weekly["week"].iloc[0] - pd.Timedelta(days=6),
              weekly["week"].iloc[-1] + pd.Timedelta(days=6)),
    )
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.legend()
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()

    figure3 = results_dir / "figure3_weekly_demand_vs_capacity.png"
    fig.savefig(figure3, dpi=180)
    plt.close(fig)

    bins = {
        "lt_1_day": "0",
        "days_1_to_lt_2": "1",
        "days_2_to_lt_4": "2-3",
        "days_4_to_lt_8": "4-7",
        "days_8_to_15": "8-15",
        "gt_15_days": "16+",
    }
    series_labels = {
        "311 requests in repo demand": "311 requests",
        "DOT work orders, all sources": "DOT work orders",
    }
    calendar = completion.loc[completion["time_basis"].eq("calendar_days")].set_index("series")
    cohorts = calendar.loc[list(series_labels)]
    shares = cohorts[list(bins)].div(cohorts["valid_date_pairs"], axis=0).mul(100).T
    shares = shares.rename(index=bins, columns=series_labels)

    fig, ax = plt.subplots(figsize=(8, 4))
    shares.plot.bar(ax=ax, rot=0)
    ax.set(
        title="Figure 4. Time from report to recorded closure",
        xlabel="Calendar days",
        ylabel="Share of valid records (%)",
    )
    ax.legend()
    ax.grid(axis="y", alpha=0.25)
    ax.set_axisbelow(True)
    fig.tight_layout()

    figure4 = results_dir / "figure4_completion_time.png"
    fig.savefig(figure4, dpi=180)
    plt.close(fig)


def check_results(tables, units):
    for name, frame in tables.items():
        saved = pd.read_csv(HERE / name, parse_dates=["week"] if "week" in frame else None)
        pd.testing.assert_frame_equal(frame, saved, check_exact=False, rtol=1e-12, atol=1e-12)
        print(f"Matched {name} ({len(frame)} rows)")
    budget_file = ROOT / "optimization/results/ilp_vs_lp.csv"
    if budget_file.is_file():
        saved = pd.read_csv(budget_file, parse_dates=["week"]).set_index("week")["N"]
        pd.testing.assert_series_equal(units.loc[TEST_START:], saved.sort_index(),
                                       check_names=False, check_exact=True)
        print(f"Matched all {len(saved)} test-week budgets in {budget_file.name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Compare to submitted CSVs without writing")
    mode.add_argument("--output-dir", type=Path, default=HERE, help="Destination for three CSVs and two PNGs")
    args = parser.parse_args()

    requests, orders, late = load_inputs()
    weekly = weekly_counts(requests, orders)
    ratios = period_ratios(weekly)
    completion = completion_times(requests, orders, late)
    train = ratios.loc[ratios["period"].eq("train")].iloc[0]
    r = train["r_aligned_all"]
    units = (SCALE * r * weekly["n_dot_aligned"] / UNIT).round().astype(int)
    weekly["capacity_311_default"] = UNIT * units
    capacity = weekly[["n_ctz_brooklyn", "n_yrd_brooklyn"]].rename(
        columns={"n_ctz_brooklyn": "n_ctz", "n_yrd_brooklyn": "n_yrd"}
    )
    tables = {
        "capacity_weekly.csv": capacity.reset_index(),
        "capacity_r_by_period.csv": ratios,
        "capacity_completion_time.csv": completion,
    }
    quarter = ratios.loc[ratios["period_type"].eq("quarter"), "r_aligned_all"]
    print(f"{len(weekly)} weeks, {len(requests):,} requests, {len(orders):,} DOT closures, "
          f"{weekly['n_dot_aligned'].sum():,} assigned")
    print(f"Training r = {train['n_311_created']:,} / {train['n_dot_aligned']:,} = {r:.6f}")
    print(f"Quarterly r across the study window: {quarter.min():.2f} to {quarter.max():.2f}")

    if args.check:
        check_results(tables, units)
        return
    args.output_dir.mkdir(parents=True, exist_ok=True)
    plot_figures(weekly, completion, args.output_dir)
    for name, frame in tables.items():
        frame.to_csv(args.output_dir / name, index=False, lineterminator="\n")
    print(f"Saved three tables and two figures to {args.output_dir.resolve()}")


if __name__ == "__main__":
    main()
