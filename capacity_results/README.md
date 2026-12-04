# B. Capacity — Brooklyn pothole repairs

This folder contains the capacity-side results for 156 complete weeks. The
first week begins on Monday, January 2, 2023. The last begins on December 22,
2025 and ends on December 28.

## Files

| File | Contents |
| --- | --- |
| [`capacity_weekly.csv`](capacity_weekly.csv) | One row per week with the team template columns `week,n_ctz,n_yrd`. |
| [`capacity_r_by_period.csv`](capacity_r_by_period.csv) | Overall, quarterly, annual, training and test ratios with their numerators and denominators. |
| [`capacity_completion_time.csv`](capacity_completion_time.csv) | Completion-time bins, valid and excluded record counts, and 15-day closure rates. |
| [Figure 3](figure3_weekly_demand_vs_capacity.png) | Weekly 311 demand and modeled capacity. |
| [Figure 4](figure4_completion_time.png) | Distribution of calendar days from report to recorded closure. |

## Data and definitions

- **DOT work orders.** The borough-wide series uses Brooklyn records
  (`boro = B`) and assigns each closure to the Monday of its `RptClosed`
  week. `n_ctz` counts citizen-originated closures and `n_yrd` counts
  yard-originated closures. Both counts include Brooklyn orders with an
  unassigned community district. [NYC Open Data DOT records](https://data.cityofnewyork.us/d/x9wy-ing4) · [DOT field definitions](https://www.nyc.gov/html/dot/downloads/pdf/street-potholes-metadata.pdf)
- **311 demand.** Demand uses the team's 25,695 pothole requests across the
  18 Brooklyn community districts. Each request is counted in its creation
  week, and repeat reports are retained. [NYC Open Data 311 records](https://data.cityofnewyork.us/d/erm2-nwe9)

The work-order and request counts were reconciled with the archived Open Data
extracts. The borough-wide totals include 83 DOT closures with no district
assignment.

The ratio table reports two conversions. Annual and quarterly groups follow
the calendar period of the week's Monday.

| Ratio | Calculation | Overall |
| --- | --- | ---: |
| `r_brooklyn_ctz` | 311 requests divided by Brooklyn CTZ closures | 25,695 / 5,917 = 4.3426 |
| `r_aligned_all` | 311 requests divided by district-assigned DOT closures across all sources | 25,695 / 12,806 = 2.0065 |

## Preliminary results

Brooklyn recorded 12,889 DOT pothole work-order closures during the study
window, including **5,917 CTZ** and **6,628 YRD** closures. The CTZ-based ratio
ranged from **2.88 to 9.52** across quarters, so the full-period average
represents the study window as a whole and can be misleading as a weekly
conversion.

### Figure 3. Weekly demand and modeled capacity

The blue line shows observed 311 arrivals. The orange line shows the team's
historical-throughput scenario. It uses district-assigned DOT closures from
`dot_311_alignment/01_weekly_311_DOT_aligned.csv` and the training-period
all-source ratio of **17,265 / 8,386 = 2.0588**.
The model multiplies converted work-order counts by **1.2** and rounds
capacity to the nearest five 311 requests per week.

![Figure 3. Weekly demand and modeled capacity](figure3_weekly_demand_vs_capacity.png)

### Figure 4. Time from report to recorded closure

Figure 4 groups records by their report dates and compares their closure
times in calendar days because DOT dates are recorded at day precision. The
table below uses elapsed time from the available timestamps. The DOT cohort
includes 20 orders reported during the study window and closed afterward.

| Record type | Valid date pairs | Recorded closure within 15 days | Rate |
| --- | ---: | ---: | ---: |
| DOT work orders, all sources | 12,883 | 12,880 | **99.98%** |
| DOT work orders, CTZ | 5,923 | 5,920 | **99.95%** |
| 311 requests | 25,558 | 25,508 | **99.80%** |

The calculation excludes 133 missing 311 closure dates, four negative 311
intervals and nine negative DOT intervals. The public DOT dataset covers
eventually closed work orders. The 311 rates measure administrative closure.

![Figure 4. Time from report to recorded closure](figure4_completion_time.png)
