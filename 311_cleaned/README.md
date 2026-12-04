# 311_cleaned/

Cleaned NYC 311 pothole requests for Brooklyn's 18 community districts,
created 2023-01-02 to 2025-12-28 (25,695 requests, 156 weeks).

Source: [NYC 311 Service Requests from 2020 to Present](https://data.cityofnewyork.us/d/erm2-nwe9),
filtered to `borough = BROOKLYN`, `descriptor = Pothole`, community boards 01–18.

| File | One row per | Used by |
| --- | --- | --- |
| `01_filtered_request_details.csv` | 311 request (25,695 rows) | completion-time analysis |
| `02_weekly_all_18_districts.csv` | week × district (156 × 18 = 2,808 rows) | demand model, optimization |
| `03_district_summary.csv` | district (18 rows) | descriptive statistics |

## 01_filtered_request_details.csv

| Column | Meaning |
| --- | --- |
| `unique_key` | 311 request ID |
| `created_date`, `closed_date` | When the request was opened and closed |
| `agency`, `complaint_type`, `descriptor` | Always DOT / Street Condition / Pothole |
| `borough`, `community_board` | Always BROOKLYN; `01 BROOKLYN` … `18 BROOKLYN` |
| `status`, `resolution_description` | Final status and DOT's resolution text |
| `incident_zip`, `latitude`, `longitude` | Location |
| `week` | Monday of the week the request was created |
| `closure_days` | Days from creation to closure |

Duplicates, "did not find" and "already fixed" requests are kept (about 14% of rows);
filter on `resolution_description` if a cleaned version is needed.

## 02_weekly_all_18_districts.csv

| Column | Meaning |
| --- | --- |
| `week` | Monday of the week |
| `community_board` | `01 BROOKLYN` … `18 BROOKLYN` |
| `new_requests` | 311 pothole requests created that week |
| `year`, `month`, `week_of_year` | Calendar fields |
| `sin_week`, `cos_week` | Seasonal encoding |
| `lag_1w`, `lag_2w`, `lag_4w`, `past_4w_mean` | Past demand (no same-week information) |
| `split` | `train` (2023-01-02 – 2024-12-23) or `test` (2024-12-30 – 2025-12-22) |

## 03_district_summary.csv

| Column | Meaning |
| --- | --- |
| `community_board` | District |
| `total_reports` | Requests over the whole period |
| `average_weekly_reports`, `weekly_std` | Mean and standard deviation of weekly requests |
| `zero_report_weeks` | Weeks with no requests |

DOT work orders aligned to these weeks and districts are in `../dot_311_alignment/`.
