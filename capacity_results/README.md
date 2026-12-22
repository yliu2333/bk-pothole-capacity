# Brooklyn pothole capacity

This analysis covers 156 Monday-start weeks from January 2, 2023 through December 28, 2025. It uses recorded DOT closures as a measure of historical repair activity. The data do not identify how many crews were available or how many repairs they could have completed.

## Run the analysis

From the project root, run the following commands in a Python environment with pandas and Matplotlib. The original figures were rendered with Python 3.11, pandas 2.3.1 and Matplotlib 3.8.0.

```bash
python -m pip install pandas matplotlib
python capacity_results/build_capacity.py --check
python capacity_results/build_capacity.py --output-dir rebuilt
```

The first script command compares all three saved CSVs with fresh calculations. If `optimization/results/ilp_vs_lp.csv` is present, it also checks the 52 test-week budgets. The second command generates the tables and figures in `rebuilt/`. Omit `--output-dir rebuilt` to regenerate them in this folder. The script works offline and reads paths relative to its own location.

## Inputs

- [NYC 311 Service Requests](https://data.cityofnewyork.us/d/erm2-nwe9). The script counts each unique request in `311_cleaned/01_filtered_request_details.csv` by its creation week. Separate reports about the same defect remain in the data. It checks the counts against `311_cleaned/02_weekly_all_18_districts.csv`.
- [DOT Street Pothole Work Orders – Closed](https://data.cityofnewyork.us/d/x9wy-ing4). The script uses the team's district assignments in `dot_311_alignment/02_DOT_closed_workorders_assigned.csv`. It assigns closures to the Monday of their closure week, then verifies both series against `dot_311_alignment/01_weekly_311_DOT_aligned.csv` across all 2,808 district-weeks.
- [Later closures](dot_closed_after_study_window.csv). These 20 Brooklyn orders enter the duration analysis only. They were reported during the study window and closed on December 29 or 30, 2025. The archived extract includes five DOT fields and can be located in the source using the filter below.

```sql
SELECT defnum, boro, rptdate, rptclosed, source
WHERE boro = 'B' AND rptdate >= '2023/01/02' AND rptdate < '2025/12/29'
  AND rptclosed >= '2025/12/29'
ORDER BY defnum
```

## Results

[Weekly counts](capacity_weekly.csv) follow the shared `week,n_ctz,n_yrd` schema. The 12,889 Brooklyn orders closed in the study window include 5,917 CTZ (citizen), 6,628 YRD (yard), 343 OSE and one OFF. The CTZ and YRD series include orders without a district assignment. See the [DOT field definitions](https://www.nyc.gov/html/dot/downloads/pdf/street-potholes-metadata.pdf).

[Period ratios](capacity_r_by_period.csv) divide total requests by total closures in each period. Years and quarters follow the Monday of each week. The optimizer uses **all sources with assigned districts**. The 83 unmatched closures stay outside that denominator.

| Measure | Period and denominator | Requests per closure |
| --- | --- | ---: |
| Model calibration, `r_aligned_all` | 104 training weeks, 17,265 requests / 8,386 assigned closures | 2.0588 |
| Descriptive, `r_aligned_all` | Full period, 25,695 / 12,806 | 2.0065 |
| Supplementary, `r_brooklyn_ctz` | Full period, 25,695 / 5,917 CTZ closures | 4.3426 |

Across all 12 quarters, the assigned all-source ratio ranged from **1.68 to 2.24**. The CTZ-only ratio ranged from **2.88 to 9.52**. Both describe aggregate counts. A 311 request cannot be matched directly to a particular work order here.

### Figure 3. Weekly demand and modeled capacity

Only weeks starting before December 30, 2024 contribute to the calibration. For the medium scenario, the weekly budget in request equivalents is `5 × round(1.2 × r_train × assigned closures / 5)`. The chart uses the full precision of the training ratio. Same-week closures make this a retrospective scenario.

![Weekly demand and modeled capacity](figure3_weekly_demand_vs_capacity.png)

### Figure 4. Time from report to recorded closure

[Closure statistics](capacity_completion_time.csv) follow records **reported** in the study window. Starting from 12,889 closures, the analysis removes 17 orders reported before the window and adds the 20 later closures, giving 12,892 DOT reports. The table uses elapsed time from valid date pairs, including exactly 15 days. The figure uses calendar days because DOT supplies dates at day precision.

| Series | Valid date pairs | Closed within 15 days | Share |
| --- | ---: | ---: | ---: |
| DOT, all sources | 12,883 | 12,880 | 99.98% |
| DOT, CTZ | 5,923 | 5,920 | 99.95% |
| 311 | 25,558 | 25,508 | 99.80% |

The calculation excludes 133 missing 311 closure dates, four negative 311 intervals and nine negative DOT intervals. DOT data cover eventually closed work orders. The 311 dates measure administrative closure. Both measures differ from the simulated backlog-based wait in the policy comparison.

![Calendar days to recorded closure](figure4_completion_time.png)
