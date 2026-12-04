# DOT–311 Alignment: Column Dictionary

This document explains the columns in the three aligned datasets. The data cover Brooklyn's 18 community districts from 2023 to 2025.

## 1. 01_weekly_311_DOT_aligned.csv

**Purpose:** Main dataset for demand forecasting and repair throughput analysis.

Each row represents one community district in one week.

| Column | Meaning |
|---|---|
| `week` | Start date of the week (Monday) |
| `community_board` | Brooklyn community district (01–18) |
| `new_requests` | Number of new 311 pothole requests that week |
| `year` | Calendar year |
| `month` | Calendar month |
| `week_of_year` | Week number within the year |
| `sin_week` | Sine transformation for seasonal patterns |
| `cos_week` | Cosine transformation for seasonal patterns |
| `lag_1w` | Number of requests one week earlier |
| `lag_2w` | Number of requests two weeks earlier |
| `lag_4w` | Number of requests four weeks earlier |
| `past_4w_mean` | Average weekly requests over the previous four weeks |
| `split` | Training (`train`) or testing (`test`) dataset |
| `dot_workorders_closed` | Number of DOT pothole work orders closed that week |

## 2. 02_DOT_closed_workorders_assigned.csv

**Purpose:** Geographic matching of DOT work orders to community districts.

| Column | Meaning |
|---|---|
| `defnum` | DOT defect reference number |
| `boro` | Borough code (`B` = Brooklyn) |
| `rptdate` | Date the work order was reported |
| `rptclosed` | Date the work order was closed |
| `source` | Source of the work order, if available |
| `reported_at` | Parsed report date |
| `closed_at` | Parsed closure date |
| `dot_row_id` | Row identifier generated during processing |
| `boro_cd` | Official community district code (301–318) |
| `community_board` | Assigned Brooklyn community district |
| `overlap_ft` | Road segment length overlapping the assigned district, in feet |
| `candidate_districts` | Number of districts intersected by the road segment |
| `boundary_tie` | Whether geographic assignment was ambiguous |
| `match_status` | Geographic matching result |
| `report_week` | Week the work order was reported |
| `close_week` | Week the work order was closed |
| `days_to_close` | Days between report and closure |

## 3. 03_district_summary_with_DOT.csv

**Purpose:** Compare historical demand and completed work orders across districts.

| Column | Meaning |
|---|---|
| `community_board` | Brooklyn community district |
| `total_reports` | Total 311 requests during the study period |
| `average_weekly_reports` | Average 311 requests per week |
| `weekly_std` | Standard deviation of weekly request counts |
| `zero_report_weeks` | Number of weeks with zero requests |
| `dot_workorders_closed_total` | Total DOT work orders closed in the district |

## 4. How to Use the Data

- **Poisson Regression:** Predict `new_requests` using seasonal and historical demand features.
- **Repair Throughput Analysis:** Analyze `dot_workorders_closed` to understand historical repair activity.
- **Capacity Modeling:** Use historical work-order counts to develop repair capacity scenarios.
- **Optimization:** Allocate assumed weekly repair capacity across the 18 districts.

## 5. Important Notes

- 311 requests and DOT work orders are aligned by **community district and week**, not matched individually.
- Multiple 311 reports may refer to the same pothole.
- Closed work orders measure **historical throughput**, not maximum repair capacity.
- The first few weeks may have missing lag values because earlier observations are unavailable.
- Same-week closed work orders should not be used to predict that week's new requests.

## Data Sources

- [NYC 311 Service Requests](https://data.cityofnewyork.us/d/erm2-nwe9)
- [NYC DOT Street Pothole Work Orders – Closed](https://data.cityofnewyork.us/d/x9wy-ing4)
- [NYC Community District Boundaries](https://data.cityofnewyork.us/d/5crt-au7u)
