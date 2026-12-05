# Optimization: weekly allocation of repair capacity

Report-ready draft for the progress report (methods + preliminary results).
All numbers come from `results/summary.csv` and `results/ilp_vs_lp.csv`.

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
own: α = 0.30 (variance = μ + 0.30 μ²), estimated by maximum likelihood on its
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
  size K. At K = 5 the LP relaxation is fractional in 13.9 of 18 districts on average,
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
| ILP (SAA) | 1.4 | 2.7 (CD 08) | 43 |
| Forecast-proportional | 1.5 | 2.7 (CD 08) | 46 |
| DOT historical | 3.6 | 24.3 (CD 05) | 65 |
| Last-year share | 4.6 | 28.0 (CD 08) | 101 |
| Equal | 20.1 | 79.6 (CD 18) | 651 |

![Capacity scenarios](figures/fig_capacity_sweep.png)

![Minimum coverage](figures/fig_alpha_tradeoff.png)

Findings so far:

1. **Using the current backlog matters most.** At medium capacity the two
   backlog-aware methods cut average wait by more than half relative to DOT's
   historical split (1.4–1.5 vs. 3.6 days) and the worst district's wait from about
   24 days to under 3. The gap narrows as capacity grows but holds in all three
   scenarios.
2. **DOT's historical split leaves some districts behind.** Allocating in proportion
   to where DOT actually closed work orders gives Community District 05 an average
   wait of 24 days in our simulation, while the borough-wide average is under 4.
3. **The ILP edges out a well-designed heuristic when capacity is tight.** Its average
   wait is about 5% lower than the forecast-proportional rule at low and medium
   capacity (3.6 vs. 3.8 days; 1.4 vs. 1.5) and about the same at high capacity
   (0.8 vs. 0.8). For the worst district it is better at low capacity (4.5 vs. 5.2 days)
   and about equal otherwise. The gain is small; the ILP's main value is guaranteed
   optimality under explicit constraints.
4. **The ILP needs the right uncertainty.** When scenario noise used a dispersion
   fitted on 4-week-average residuals, which overstated the GLM's uncertainty, the ILP
   only matched the heuristic (1.5 days each at medium capacity). With the GLM's own
   α it pulls ahead (1.4 days).
5. **A better forecast helps.** The GLM (test-period MAE 4.2 vs. 4.6 requests per
   district-week) cuts average wait by 12–14% compared with the 4-week moving average
   (ILP 1.7 → 1.4 days; forecast-proportional 1.7 → 1.5 days).
6. **Minimum coverage should be moderate.** At this capacity a floor of α ≤ 0.5 does
   not bind. α = 0.75 gives the lowest worst-district wait (2.4 vs. 2.7 days with no
   floor) at a small cost in average wait (1.5 vs. 1.4 days). Equal shares (α = 1)
   raise the average to 1.9 days without helping the worst district further (2.6),
   because capacity goes where requests are not.
7. **Integrality costs little here.** The LP bound is within about 3% of the ILP
   objective, and LP-plus-rounding changes 1.6 districts per week on average.
8. **The conclusions do not depend on K.** The backlog-aware methods beat every
   baseline at every unit size tested. Results barely change for K ≤ 5; coarser units
   (K ≥ 10) raise waits for every method because capacity cannot be split finely enough.

Average wait (days) by unit size K, medium capacity, α = 0.5:

| K | ILP (SAA) | Forecast-proportional | DOT historical | Last-year share | Equal |
| --- | --- | --- | --- | --- | --- |
| 1 | 1.4 | 1.4 | 3.5 | 3.9 | 19.5 |
| 2 | 1.4 | 1.4 | 3.5 | 3.7 | 19.4 |
| 5 | 1.4 | 1.5 | 3.6 | 4.6 | 20.1 |
| 10 | 1.8 | 1.9 | 5.0 | 5.0 | 19.2 |
| 20 | 3.6 | 3.6 | 9.4 | 30.4 | 57.7 |

A second experiment sets capacity to ρ × forecast demand instead of observed
throughput (ρ = 1.0 to 1.4); the ranking of methods is the same
(`experiment = forecast_rho` in `results/summary.csv`).

## Limitations and next steps

- **Capacity definition.** Main results use all closed work orders (12,806 matched to
  a district, 99.4% of the total). Building capacity from citizen-reported (CTZ) work
  orders only, 46% of the total (r = 4.32), raises waits for every method but keeps
  the ranking: backlog-aware methods (5.0–5.2 days) beat DOT's historical split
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
- **Myopic.** Each week ignores its effect on future weeks; a multi-week horizon or
  MDP is the planned extension.
- **Demand = complaints.** Districts that under-report receive less capacity; the
  minimum-coverage floor only partly offsets this.
