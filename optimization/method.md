# Optimization: weekly allocation of repair capacity

Report-ready draft for the progress report (methods + preliminary results).
Numbers come from `results/summary.csv`, `results/ilp_vs_lp.csv` and, for the
constraints section, `results/constraints_*.csv`.

## Model

Each week *t*, DOT's Brooklyn repair capacity is split across the 18 community
districts. Capacity is allocated in discrete units of *K* 311 requests (a crew-day
equivalent), so the week has N = capacity / K units. K cannot be observed because
crew-level data are not public, so it is a modeling parameter (default 5, tested
from 1 to 20). Unresolved requests carry over as backlog *b*<sub>d</sub>, which is
known at decision time; new demand *D*<sub>d</sub> is uncertain.

**Capacity from data.** Weekly capacity is taken from DOT's closed pothole work
orders in Brooklyn (`dot_311_alignment/01_weekly_311_DOT_aligned.csv`), converted
to request units with r = 2.06 311 requests per closed work order, estimated on the
training weeks (r is stable by year: 2.04, 2.07, 1.91):

```
capacity_t = scale × r × (work orders closed in Brooklyn in week t)
```

Closed work orders measure realized throughput, not maximum capacity, so we use
three scenarios: scale = 1.0 (low), 1.2 (medium, default) and 1.4 (high).

We solve an **integer linear program (ILP)** that is the Sample Average Approximation
(SAA) of a two-stage stochastic program. *S* = 100 demand scenarios are drawn around
the demand model's forecast (Negative Binomial GLM predictions for the test weeks,
`inputs/glm_forecast_mu.csv`) with Negative Binomial noise. The dispersion is the GLM's
own: α = 0.29 (variance = μ + 0.29 μ²), estimated by maximum likelihood on its
training-week fitted values (`inputs/glm_train_fitted.csv`):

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
  size K. At K = 5 the LP relaxation is fractional in 13.7 of 18 districts on average,
  so an LP would need a separate rounding step.
- **Exact and checkable.** The objective is separable and convex in each x_d, so a
  greedy marginal-allocation algorithm reaches the same optimum. It matched the ILP
  objective in 52 of 52 test weeks, which verifies the implementation.
- **Constraints stay explicit.** Minimum coverage, the deadline rule and the fairness
  term below are all linear. With the fairness term the districts are no longer
  separable, so the greedy shortcut is not guaranteed to be optimal and the ILP is needed.
- **Alternatives considered.** Robust optimization needs an uncertainty set we have
  no basis to choose and tends to be over-conservative. A full MDP over 18 district
  backlogs has an intractable state space; the rolling ILP is its myopic approximation
  and the natural stepping stone toward it.

### Baselines

| Method | Rule | Uses backlog? |
| --- | --- | --- |
| Equal | N/18 per district | No |
| Last-year share | Proportional to each district's requests over the previous 52 weeks | No |
| DOT historical | Proportional to the work orders DOT actually closed in each district that week | No |
| Forecast-proportional | Proportional to forecast + backlog | Yes |
| ILP (SAA) | Model above | Yes |

## Preliminary results

Backtest on the 52 test weeks (2024-12-30 to 2025-12-22, 8,430 requests), GLM
forecast, K = 5, α = 0.5. Metric: average wait beyond the arrival week (end-of-week backlog summed
over weeks ÷ total demand, by Little's law).

Medium capacity scenario (1.2 × observed throughput):

| Method | Avg wait (days) | Worst district wait (days) | Backlog at end |
| --- | --- | --- | --- |
| ILP (SAA) | 1.5 | 2.8 (CD 08) | 43 |
| Forecast-proportional | 1.5 | 2.6 (CD 08) | 49 |
| DOT historical | 3.6 | 24.3 (CD 05) | 65 |
| Last-year share | 4.6 | 28.0 (CD 08) | 101 |
| Equal | 20.1 | 79.6 (CD 18) | 651 |

![Capacity scenarios](figures/fig_capacity_sweep.png)

![Minimum coverage](figures/fig_alpha_tradeoff.png)

Findings so far:

1. **Using the current backlog matters most.** At medium capacity the two
   backlog-aware methods cut average wait by more than half relative to DOT's
   historical split (1.5 vs. 3.6 days) and the worst district's wait from about
   24 days to under 3. The gap narrows as capacity grows but holds in all three
   scenarios.
2. **DOT's historical split leaves some districts behind.** Allocating in proportion
   to where DOT actually closed work orders gives Community District 05 an average
   wait of 24 days in our simulation, while the borough-wide average is under 4.
3. **The ILP edges out a well-designed heuristic when capacity is tight.** Over five
   scenario seeds its average wait is about 4% lower than the forecast-proportional rule at
   low and medium capacity (3.62 vs. 3.76 days; 1.44 vs. 1.50) and the same at high capacity
   (0.8 days). The worst district waits less at low capacity (4.8 vs. 5.7 days) and about the
   same otherwise. The gain is small; the ILP's main value is guaranteed optimality under
   explicit constraints.
4. **A better forecast helps.** The GLM (test-period MAE 4.2 vs. 4.6 requests per
   district-week) cuts average wait by 11–12% compared with the 4-week moving average
   (ILP 1.7 → 1.5 days; forecast-proportional 1.7 → 1.5 days).
5. **Minimum coverage should be moderate.** At this capacity a floor of α ≤ 0.5 does
   not bind. α = 0.75 gives the lowest worst-district wait (2.4 vs. 2.8 days with no
   floor) at a small cost in average wait (1.54 vs. 1.48 days). Equal shares (α = 1)
   raise the average to 1.9 days without helping the worst district further (2.6),
   because capacity goes where requests are not.
6. **Integrality costs little here.** The LP bound is within about 4% of the ILP
   objective, and LP-plus-rounding changes 1.7 districts per week on average.
7. **The conclusions do not depend on K.** The backlog-aware methods beat every
   baseline at every unit size tested. Results barely change for K ≤ 5; coarser units
   (K ≥ 10) raise waits for every method because capacity cannot be split finely enough.

Average wait (days) by unit size K, medium capacity, α = 0.5:

| K | ILP (SAA) | Forecast-proportional | DOT historical | Last-year share | Equal |
| --- | --- | --- | --- | --- | --- |
| 1 | 1.4 | 1.4 | 3.5 | 3.9 | 19.5 |
| 2 | 1.4 | 1.4 | 3.5 | 3.7 | 19.4 |
| 5 | 1.5 | 1.5 | 3.6 | 4.6 | 20.1 |
| 10 | 1.8 | 1.9 | 4.9 | 5.0 | 19.2 |
| 20 | 3.7 | 3.7 | 9.4 | 30.4 | 57.7 |

A second experiment sets capacity to ρ × forecast demand instead of observed
throughput (ρ = 1.0 to 1.4); the ranking of methods is the same
(`experiment = forecast_rho` in `results/summary.csv`).

## Service rules: deadline and fairness

Two rules are added to the ILP (`solve_constrained` in `model.py`):

```
min   (1/S) Σ_s Σ_d u_sd + 100·Σ_d v_d + w·z
s.t.  K·x_d + v_d ≥ b_d              ∀ d     deadline (soft)
      h_d·z ≥ (1/S) Σ_s u_sd         ∀ d     fairness
      and all constraints above;  v_d, z ≥ 0
```

- **Deadline.** Requests left over from last week are finished this week, so each one
  closes within 14 days, inside the 15-day window in NYC Administrative Code §7-201.
  The shortfall v_d is penalized rather than forbidden, so the problem stays feasible
  when capacity is too small.
- **Fairness.** z is the worst district's expected leftover, in weeks of its usual demand
  h_d (average of the previous 52 weeks).

The weight w = 20 was chosen on 2024, not on the test year: it gives the lowest
worst-district wait while keeping the average within 5% of the model without fairness.
(The 2024 forecasts are the GLM's in-sample fitted values, so they are slightly optimistic.)

Two baselines use course methods. **Point-forecast optimization** solves the same ILP
with the mean forecast instead of demand scenarios. The **MDP** (`mdp.py`) solves one
Markov decision process per district, linked by a price on capacity.

2025 test weeks. Methods that depend on the demand scenarios are averaged over five seeds.
"Past deadline" adds up, over all weeks, the requests still open after the week they were due.

| | Avg wait (days) | | Worst district (days) | | Past deadline | |
| --- | --- | --- | --- | --- | --- | --- |
| **Capacity** | **low** | **medium** | **low** | **medium** | **low** | **medium** |
| ILP | 3.62 | 1.44 | 4.76 | 2.67 | 103 | 0 |
| ILP + deadline | 3.67 | 1.44 | 4.55 | 2.67 | 85 | 0 |
| ILP + fairness | 3.82 | 1.46 | 4.27 | 2.35 | 112 | 0 |
| **ILP + both** | 3.83 | 1.46 | 4.31 | 2.35 | 92 | 0 |
| MDP (per district) | 3.64 | 1.45 | 4.68 | 2.67 | 100 | 0 |
| Point-forecast optimization | 4.60 | 1.43 | 7.00 | 2.53 | 1,364 | 32 |
| Forecast-proportional | 3.76 | 1.50 | 5.70 | 2.59 | 168 | 6 |
| DOT historical | 12.09 | 3.57 | 49.25 | 24.27 | 9,896 | 1,993 |

![Fairness trade-off](figures/fig_fairness_tradeoff.png)

1. **Fairness is nearly free at medium capacity.** The worst district's wait falls 12%
   (2.67 → 2.35 days) and the average barely moves (1.44 → 1.46).
2. **At low capacity there is a real trade-off.** Both rules together cut the worst
   district's wait 9% (4.76 → 4.31) but raise the average 6% (3.62 → 3.83).
3. **The deadline rule matters only when capacity is tight.** At low capacity it cuts
   overdue requests 18% (103 → 85) for a 1% longer average wait. At medium and high
   capacity the plain ILP already meets the deadline.
4. **These rules are what make the ILP necessary.** The full model picks a plan the
   greedy rule would not in about 38–46 of 52 weeks, depending on capacity.
5. **Planning for uncertainty pays off when capacity is tight.** At low capacity the point
   forecast waits 27% longer (4.60 vs. 3.62 days) and misses far more deadlines. At medium
   capacity its average wait is the same as the ILP's.
6. **The MDP matches the ILP but does not beat it.** Unused capacity cannot be saved for
   later weeks, so looking ahead adds little. We keep the ILP because the fairness term
   ties all districts together, which the per-district MDP cannot represent.
7. **The forecast is the bottleneck.** With perfect knowledge of demand the ILP's average
   wait would fall from 1.47 to 0.18 days at medium capacity (single seed). No forecast
   can reach this, but it shows how much of the remaining wait is forecast error.

## Weather features in the forecast

The GLM now includes NOAA weather features. On the 2025 test weeks:

| | Without weather | With weather |
| --- | --- | --- |
| MAE per district-week | 4.21 | 4.19 |
| RMSE per district-week | 5.79 | 5.86 |
| MAE, January–March | 4.92 | 4.71 |
| Average bias, January–March | +0.4 | −1.7 |
| MAE of the Brooklyn weekly total | 30.1 | 34.2 |
| ILP average wait, medium capacity (five seeds) | 1.47 days | 1.44 days |

Overall accuracy is unchanged: the MAE difference is well within week-to-week noise. MAE
improves in the January–March peak, but the model now predicts too few requests there, so the
borough total is less accurate. The allocation results and the ranking of methods are
essentially the same with either forecast.

## Limitations and next steps

- **Capacity definition.** Main results use all closed work orders (12,806 matched to
  a district, 99.4% of the total). Building capacity from citizen-reported (CTZ) work
  orders only, 46% of the total (r = 4.32), raises waits for every method but keeps
  the ranking: backlog-aware methods (5.0–5.1 days) beat DOT's historical split
  (8.2), last-year share (8.4) and equal allocation (23.8). See `robustness_ctz.py`
  and `results/robustness_ctz.csv`.
- **Throughput is not capacity.** Closed work orders show what DOT did, not what it
  could do, hence the three scenarios. The "DOT historical" baseline also includes
  work that crews found themselves, so it approximates DOT's split rather than
  reproducing its dispatch rule.
- **Simulated waits are not observed waits.** In the data 99.8% of repaired requests
  close within 15 days (median 0.9 days); the backtest compares allocation rules
  under the same capacity, not DOT's actual performance.
- **K is a parameter.** See the table above.
- **One dispersion for all districts.** α is a single value, as in the GLM; a
  district-specific dispersion could change the worst-district results.
- **Myopic.** Each week ignores its effect on future weeks; the MDP baseline
  above looks ahead and does no better, so this costs little here.
- **Demand = complaints.** Districts that under-report receive less capacity; the
  minimum-coverage floor only partly offsets this.
