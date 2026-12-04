"""Figures for the progress report, from results/summary.csv."""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "figures"

# categorical slots 1-4, fixed order (validated: CVD-safe; contrast WARN -> direct labels + markers)
STYLE = {
    "ILP (SAA)":             ("#257de0", "o"),
    "Forecast-proportional": ("#f47230", "s"),
    "Last-year share":       ("#00b894", "^"),
    "Equal":                 ("#f2a600", "D"),
}
TEXT, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": MUTED, "axes.labelcolor": TEXT,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.8, "axes.axisbelow": True, "savefig.dpi": 200,
    "savefig.bbox": "tight",
})


def fig_capacity(s):
    d = s[s["experiment"] == "capacity"].copy()
    d["wait_days"] = d["avg_wait_weeks"] * 7
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    offsets = {"ILP (SAA)": 1.12, "Forecast-proportional": 0.88}
    for m, (c, mk) in STYLE.items():
        g = d[d["method"] == m].sort_values("rho")
        ax.plot(g["rho"], g["wait_days"], color=c, lw=2, marker=mk, ms=6,
                markeredgecolor="white", markeredgewidth=1.5, label=m)
        last = g.iloc[-1]
        ax.annotate(m, (last["rho"], last["wait_days"] * offsets.get(m, 1.0)),
                    xytext=(8, 0), textcoords="offset points", va="center",
                    color=TEXT, fontsize=9)
    ax.set_yscale("log")
    ax.set_yticks([1, 2, 5, 10, 20, 40])
    ax.get_yaxis().set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:g}"))
    ax.minorticks_off()
    ax.set_xticks(sorted(d["rho"].unique()))
    ax.set_xlim(0.97, 1.62)
    ax.set_xlabel("Capacity / forecast demand (ρ)")
    ax.set_ylabel("Average wait beyond arrival week (days, log)")
    ax.set_title("Backlog-aware allocation waits less than static rules at every capacity level",
                 loc="left", color=TEXT, fontsize=11)
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    fig.savefig(OUT / "fig_capacity_sweep.png")
    plt.close(fig)


def fig_alpha(s):
    d = s[s["experiment"] == "alpha"].sort_values("alpha")
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    series = [("avg_wait_weeks", "All districts (average)", "#257de0", "o"),
              ("worst_district_wait", "Worst district", "#f47230", "s")]
    for col, name, c, mk in series:
        ax.plot(d["alpha"], d[col] * 7, color=c, lw=2, marker=mk, ms=6,
                markeredgecolor="white", markeredgewidth=1.5, label=name)
        ax.annotate(name, (d["alpha"].iloc[-1], d[col].iloc[-1] * 7), xytext=(8, 0),
                    textcoords="offset points", va="center", color=TEXT, fontsize=9)
    best = d.loc[d["worst_district_wait"].idxmin()]
    ax.annotate(f"α = {best['alpha']:g}: lowest worst-district wait",
                (best["alpha"], best["worst_district_wait"] * 7), xytext=(12, 40),
                textcoords="offset points", ha="left", va="bottom", color=MUTED, fontsize=8,
                arrowprops={"arrowstyle": "-", "color": MUTED, "lw": 0.8})
    ax.set_xticks(d["alpha"])
    ax.set_xlim(-0.05, 1.3)
    ax.set_ylim(0, None)
    ax.set_xlabel("Minimum-coverage level α  (x_d ≥ ⌊α·N/18⌋)")
    ax.set_ylabel("Average wait beyond arrival week (days)")
    ax.set_title("A moderate floor helps the worst district; forcing equal shares hurts everyone",
                 loc="left", color=TEXT, fontsize=10)
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    fig.savefig(OUT / "fig_alpha_tradeoff.png")
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    s = pd.read_csv(ROOT / "results" / "summary.csv")
    fig_capacity(s)
    fig_alpha(s)
    print("figures ->", OUT)
