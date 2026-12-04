# Optimization: weekly allocation of repair capacity

Report-ready draft for the progress report (methods + preliminary results).
All numbers come from `results/summary.csv` and `results/ilp_vs_lp.csv`.

## Model

Each week *t*, DOT's Brooklyn repair capacity is split across the 18 community
districts. Capacity is allocated in discrete units of *K* 311 requests (a crew-day
equivalent), so the week has N = capacity / K units. Total capacity comes from DOT
work orders; K cannot be observed because crew-level data are not public, so it is
a modeling parameter (default 5, tested from 1 to 20). Unresolved requests carry over
as backlog *b*<sub>d</sub>, which is known at decision time; new demand
*D*<sub>d</sub> is uncertain.

We solve an **integer linear program (ILP)** that is the Sample Average Approximation
(SAA) of a two-stage stochastic program. *S* = 100 demand scenarios are drawn from the
forecast (Negative Binomial, dispersion fitted per district on the training weeks):

```
min   (1/S) Σ_s Σ_d u_sd                          expected requests left unresolved
s.t.  u_sd ≥ b_d + D_sd − K·x_d       ∀ s, d
      Σ_d x_d ≤ N                                  capacity budget
      x_d ≥ ⌊α·N / 18⌋                ∀ d          minimum coverage
      x_d ∈ ℤ≥0,  u_sd ≥ 0
```

The problem is re-solved every week with the updated backlog (rolling horizon).
Size: 18 integer and 1,800 continuous variables; HiGHS solves it in under 1 second.

### Why an ILP

- **Discrete decisions.** Repair work is dispatched in whole crews and whole days,
  so the allocation is naturally integer. The ILP solves it exactly for any unit
  size K. At K = 5 the LP relaxation is fractional in 12.8 of 18 districts on average,
  so an LP would need a separate rounding step.
- **Exact and checkable.** The objective is separable and convex in each x_d, so a
  greedy marginal-allocation algorithm reaches the same optimum. It matched the ILP
  objective in 52 of 52 test weeks, which verifies the implementation.
- **Constraints stay explicit.** Minimum coverage, and later per-district caps or
  equity rules, are added as linear constraints without changing the method.
- **Alternatives considered.** Robust optimization needs an uncertainty set we have
  no basis to choose and tends to be over-conservative. A full MDP over 18 district
  backlogs has an intractable state space; the rolling ILP is its myopic approximation
  and the natural stepping stone toward it.

### Baselines

| Method | Rule | Uses backlog? |
| --- | --- | --- |
| Equal | N/18 per district | No |
| Last-year share | Proportional to each district's requests over the previous 52 weeks | No |
| Forecast-proportional | Proportional to forecast + backlog | Yes |
| ILP (SAA) | Model above | Yes |

## Preliminary results

Backtest on the 52 test weeks (2024-12-30 to 2025-12-22, 8,430 requests), K = 5,
capacity N = ρ × forecast demand / K. Metric: average wait beyond the arrival week
(end-of-week backlog summed over weeks ÷ total demand, by Little's law).

At ρ = 1.1, α = 0.5:

| Method | Avg wait (days) | Worst district wait (days) | Backlog at end |
| --- | --- | --- | --- |
| ILP (SAA) | 3.0 | 4.5 | 57 |
| Forecast-proportional | 3.0 | 4.5 | 61 |
| Last-year share | 9.6 | 36.2 | 283 |
| Equal | 27.2 | 90.7 | 1,029 |

![Capacity sweep](figures/fig_capacity_sweep.png)

![Minimum coverage](figures/fig_alpha_tradeoff.png)

Findings so far:

1. **Using the current backlog matters most.** At ρ = 1.1 both backlog-aware
   methods cut average wait about 3× vs. last-year share and 9× vs. equal
   allocation. The gap narrows as capacity grows (1.8× vs. last-year share at ρ = 1.4)
   but never closes.
2. **The ILP is on par with a well-designed heuristic on average**, and does
   slightly better for the worst district when capacity is tight (ρ = 1.2:
   3.1 vs. 3.7 days). Its main value is guaranteed optimality under explicit
   constraints, not a large average gain.
3. **Minimum coverage should be moderate.** α = 0.5 gives the lowest worst-district
   wait (4.5 days). Forcing equal shares (α = 1) roughly doubles everyone's wait,
   because capacity goes where requests are not.
4. **Integrality costs little here.** The LP bound is within about 2% of the ILP
   objective, and LP-plus-rounding changes 1.3 districts per week on average.
5. **The conclusions do not depend on K.** The ranking of methods is the same for
   every unit size tested. Results barely change for K ≤ 5; coarser units (K ≥ 10)
   raise waits for every method because capacity cannot be split finely enough.

Average wait (days) by unit size K, at ρ = 1.1 and α = 0.5:

| K | ILP (SAA) | Forecast-proportional | Last-year share | Equal |
| --- | --- | --- | --- | --- |
| 1 | 2.9 | 2.8 | 8.7 | 26.6 |
| 2 | 2.8 | 2.8 | 8.8 | 26.5 |
| 5 | 3.0 | 3.0 | 9.6 | 27.2 |
| 10 | 3.6 | 3.8 | 12.0 | 28.5 |
| 20 | 5.7 | 5.8 | 50.3 | 77.9 |

## Limitations and next steps

- **Capacity level ρ is still assumed.** Real capacity will come from DOT work
  orders (`capacity_weekly.csv` × r). Run `python run_backtest.py --capacity real`
  once `params.json` holds the real r. K stays a parameter; see the table above.
- **The real system looks over-provisioned.** 99.8% of repaired requests close within
  15 days (median 0.9 days), which matches the high-ρ end of our sweep, where all
  backlog-aware methods converge. The model should matter most in surge weeks
  (e.g. March 2026, 3,839 requests), so we plan a stress test on surge scenarios.
- **Placeholder forecast.** μ is the 4-week moving average; it will be replaced by
  the Poisson / NB GLM from the demand module without changing the optimizer.
- **Myopic.** Each week ignores its effect on future weeks; a multi-week horizon or
  MDP is the planned extension.
- **Demand = complaints.** Districts that under-report receive less capacity; the
  minimum-coverage floor only partly offsets this.
