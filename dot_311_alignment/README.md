# DOT–311 Data Alignment

## 1. Overview

This folder contains the code used to align NYC DOT Street Pothole Work Orders with NYC 311 pothole service requests for Brooklyn's 18 community districts.

**Research Question:**

How should NYC DOT allocate limited weekly repair capacity across Brooklyn's 18 community districts to minimize unmet demand while ensuring fair service coverage?

The purpose of this step is to combine reported pothole demand and historical repair activity into a consistent weekly dataset.

## 2. Data Sources

**NYC 311 Service Requests (2020–Present)**

https://data.cityofnewyork.us/d/erm2-nwe9

We use the cleaned 311 data for January 2, 2023 – December 28, 2025.

The dataset contains:
- Request dates
- Community districts
- Pothole-related complaint counts
- Historical demand features

**NYC DOT Street Pothole Work Orders – Closed**

https://data.cityofnewyork.us/d/x9wy-ing4

This dataset contains closed pothole work orders, including report dates, closure dates, and geographic information.

**NYC Community District Boundaries**

Official geographic boundaries are used to assign DOT work orders to Brooklyn's 18 community districts.

## 3. Data Processing

The alignment process consists of four steps:

1. **Download DOT Work Orders:** Retrieve Brooklyn pothole work orders from NYC Open Data.
2. **Geographic Matching:** Assign each work order to a community district using its road geometry and official district boundaries.
3. **Weekly Aggregation:** Count closed work orders by community district and week, using the work-order closure date.
4. **Data Alignment:** Merge weekly DOT work-order counts with the existing 311 weekly dataset using `week` and `community_board`.

Both datasets cover the same 18 community districts and 156 complete weeks from 2023 to 2025.

## 4. Code

- `align_dot_311_only.py` — Python script for downloading, cleaning, geographically matching, and aligning DOT work orders with 311 data.
- `DOT_311_Alignment_Bilingual_Colab.ipynb` — Google Colab version with English and Chinese explanations.

### How to Run

1. Open Google Colab.
2. Upload `DOT_311_Alignment_Bilingual_Colab.ipynb`.
3. Select **Runtime → Run all**.
4. Upload the three existing 311 CSV files when prompted:
   - `01_filtered_request_details.csv`
   - `02_weekly_all_18_districts.csv`
   - `03_district_summary.csv`
5. The notebook downloads DOT work orders and geographic boundaries, performs the alignment, and exports the resulting CSV files.

## 5. Output Files

**01_weekly_311_DOT_aligned.csv**

Main dataset for subsequent analysis. It combines weekly 311 request counts with DOT closed work-order counts.

Key columns:
- `week`: Beginning of the week (Monday)
- `community_board`: Brooklyn community district (01–18)
- `new_requests`: Number of new 311 pothole requests
- `dot_workorders_closed`: Number of DOT pothole work orders closed that week
- Seasonal and historical demand features

**02_DOT_closed_workorders_assigned.csv**

DOT work orders with their assigned community districts and geographic matching information.

**03_district_summary_with_DOT.csv**

Summary of historical 311 demand and DOT closed work orders across the 18 districts.

**04_alignment_quality_checks.csv**

Data quality checks, including geographic matching results and unmatched records.

## 6. Important Limitations

- A 311 service request is not necessarily a unique pothole. Multiple people may report the same issue.
- A DOT work order closed during a given week does not necessarily correspond to a 311 request created that week.
- DOT work orders may originate from sources other than 311 complaints.
- Historical closed work-order counts measure observed repair throughput, not maximum repair capacity.
- Geographic matching may be uncertain for road segments crossing district boundaries.

The two datasets are aligned at the district-week level, not matched request by request.

## 7. Next Steps

**Step 1 — Validate the aligned data**

Check geographic matching accuracy, missing records, and consistency across the 18 community districts.

**Step 2 — Analyze the work-order-to-request ratio**

Compare the number of DOT closed work orders with 311 requests over time. Examine weekly and four-week ratios, seasonal patterns, and differences across districts.

**Step 3 — Estimate repair capacity scenarios**

Use historical DOT work-order throughput to develop low, medium, and high capacity scenarios. These scenarios should not be interpreted as actual maximum DOT repair capacity.

**Step 4 — Integrate with the modeling pipeline**

- Poisson Regression: Forecast weekly 311 pothole requests.
- Simulation: Model uncertain demand and backlog under assumed capacity.
- Constrained Optimization: Allocate limited weekly repair capacity across districts.
- Policy Evaluation: Compare equal, historical-demand-based, and forecast-based allocation strategies.

## 8. Current Status

The existing 311 data preparation is complete:

- 25,695 cleaned 311 requests
- 18 Brooklyn community districts
- 156 complete weeks
- 2,808 district-week observations

The DOT alignment pipeline has been developed. The actual DOT work-order counts and geographic matching quality should be verified using the exported quality-check file before downstream analysis.

This folder provides the data preparation foundation for the repair capacity analysis and optimization model.
