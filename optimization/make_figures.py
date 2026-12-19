"""Report figures, from results/summary.csv and results/constraints_tradeoff.csv."""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "figures"

# categorical slots 1-4, fixed order (validated: CVD-safe; contrast WARN -> direct labels + markers)
STYLE = {
    "ILP (SAA)":             ("#257de0", "o"),
    "Forecast-proportional": ("#f47230", "s"),
    "DOT historical":        ("#00b894", "^"),
    "Last-year share":       ("#f2a600", "v"),
    "Equal":                 ("#ee7fac", "D"),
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
    d = s[s["experiment"] == "throughput"].copy()
    d["scale"] = d["setting"].astype(float)
    d["wait_days"] = d["avg_wait_weeks"] * 7
    fig, ax = plt.subplots(figsize=(6.6, 3.9))
    # nudge labels of line pairs that end close together: higher one up, lower one down
    end = d[d["scale"] == d["scale"].max()].set_index("method")["wait_days"]
    offsets = {}
    for a_, b_ in [("ILP (SAA)", "Forecast-proportional"), ("DOT historical", "Last-year share")]:
        hi, lo = (a_, b_) if end[a_] >= end[b_] else (b_, a_)
        offsets[hi], offsets[lo] = 1.15, 0.87
    for m, (c, mk) in STYLE.items():
        g = d[d["method"] == m].sort_values("scale")
        ax.plot(g["scale"], g["wait_days"], color=c, lw=2, marker=mk, ms=6,
                markeredgecolor="white", markeredgewidth=1.5, label=m)
        last = g.iloc[-1]
        ax.annotate(m, (last["scale"], last["wait_days"] * offsets.get(m, 1.0)),
                    xytext=(8, 0), textcoords="offset points", va="center",
                    color=TEXT, fontsize=9)
    ax.set_yscale("log")
    ax.set_yticks([0.5, 1, 2, 5, 10, 20, 40])
    ax.get_yaxis().set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:g}"))
    ax.minorticks_off()
    ax.set_xticks(sorted(d["scale"].unique()))
    ax.set_xticklabels([f"{v:g}×" for v in sorted(d["scale"].unique())])
    ax.set_xlim(0.96, 1.66)
    ax.set_ylim(0.6, 45)
    ax.set_xlabel("Weekly capacity (multiple of DOT's observed repair throughput)")
    ax.set_ylabel("Average wait beyond arrival week (days, log)")
    ax.set_title("Backlog-aware allocation beats DOT's historical split at every capacity level",
                 loc="left", color=TEXT, fontsize=10)
    ax.legend(frameon=False, fontsize=8, loc="upper right", ncol=2)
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
                (best["alpha"], best["worst_district_wait"] * 7),
                xytext=(0, 28), textcoords="offset points",
                ha="center", va="bottom", color=MUTED, fontsize=8,
                arrowprops={"arrowstyle": "-", "color": MUTED, "lw": 0.8})
    ax.set_xticks(d["alpha"])
    ax.set_xlim(-0.05, 1.3)
    ax.set_ylim(0, d["worst_district_wait"].max() * 7 * 1.25)
    ax.set_xlabel("Minimum-coverage level α  (x_d ≥ ⌊α·N/18⌋)")
    ax.set_ylabel("Average wait beyond arrival week (days)")
    ax.set_title("A moderate floor helps the worst district; equal shares raise the average wait",
                 loc="left", color=TEXT, fontsize=10)
    ax.legend(frameon=False, fontsize=8, loc="lower left")
    fig.savefig(OUT / "fig_alpha_tradeoff.png")
    plt.close(fig)


def fig_fairness(t, scale=1.2):
    d = t[t["scale"] == scale].groupby("weight")[["avg_wait_days", "worst_wait_days"]].mean()
    chosen = json.loads((ROOT / "results" / "constraints_config.json").read_text())["fairness_weight"]
    x = range(len(d))
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    for col, name, c, mk in [("avg_wait_days", "All districts (average)", "#257de0", "o"),
                             ("worst_wait_days", "Worst district", "#f47230", "s")]:
        ax.plot(x, d[col], color=c, lw=2, marker=mk, ms=6,
                markeredgecolor="white", markeredgewidth=1.5)
        ax.annotate(name, (x[-1], d[col].iloc[-1]), xytext=(8, 0),
                    textcoords="offset points", va="center", color=TEXT, fontsize=9)
    i = list(d.index).index(chosen)
    ax.axvline(i, color=MUTED, lw=0.8, ls="--")
    ax.annotate("chosen on 2024 data", (i, 0.15), xytext=(5, 0), textcoords="offset points",
                color=MUTED, fontsize=8)
    ax.set_xticks(list(x), [str(w) for w in d.index])
    ax.set_xlim(-0.2, len(d) + 0.7)
    ax.set_ylim(0, d["worst_wait_days"].max() * 1.2)
    ax.set_xlabel("Fairness weight (0 = deadline rule only)")
    ax.set_ylabel("Average wait beyond arrival week (days)")
    ax.set_title("At medium capacity, fairness helps the worst district at almost no cost",
                 loc="left", color=TEXT, fontsize=10)
    fig.savefig(OUT / "fig_fairness_tradeoff.png")
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    s = pd.read_csv(ROOT / "results" / "summary.csv")
    fig_capacity(s)
    fig_alpha(s)
    fig_fairness(pd.read_csv(ROOT / "results" / "constraints_tradeoff.csv"))
    print("figures ->", OUT)
