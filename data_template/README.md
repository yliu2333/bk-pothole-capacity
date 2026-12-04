# Data contract

All modules read and write these files. Mock and real data use the same
columns, so code written against mock data runs on real data unchanged.

The demand side follows the cleaned 311 files already in the repo root
(`01_filtered_request_details.csv`, `02_weekly_all_18_districts.csv`).
Their naming is the standard; new files use the same names.

## Shared conventions

| Item | Rule |
| --- | --- |
| Time window | Weeks 2023-01-02 to 2025-12-22 (156 weeks) |
| Week | Starts Monday; column `week` as `YYYY-MM-DD` |
| District | Column `community_board`, values `01 BROOKLYN` … `18 BROOKLYN` |
| Train / test | Train 2023-01-02 – 2024-12-23, test 2024-12-30 – 2025-12-22 (column `split` in the 02 file) |
| Unit of demand and capacity | 311 requests per week |
| Demand definition | All 311 pothole requests, as counted in the 02 file (duplicates included) |

## Files

### Demand — `02_weekly_all_18_districts.csv` (repo root, done)
Key columns: `week`, `community_board`, `new_requests`.
Also carries features: `year`, `month`, `week_of_year`, `sin_week`, `cos_week`,
`lag_1w`, `lag_2w`, `lag_4w`, `past_4w_mean`, `split`.
One row per (week, district): 18 rows per week.

### Capacity — `dot_311_alignment/01_weekly_311_DOT_aligned.csv` (done)
Column `dot_workorders_closed`: DOT work orders closed per district per week (all sources;
no CTZ / YRD split). The optimization uses this file directly and computes r on the train
weeks (r ≈ 2.06), so `capacity_weekly.csv` below is not needed for the real data.

### `capacity_weekly.csv` — mock only
| Column | Type | Meaning |
| --- | --- | --- |
| `week` | date | Monday of the week |
| `n_ctz` | int | Brooklyn work orders closed that week, `source = CTZ` |
| `n_yrd` | int | Brooklyn work orders closed that week, `source = YRD` |

Capacity in request units: `C_t = r * n_ctz`.

### `params.json` — owner: capacity (`r`), optimization (the rest)
| Key | Meaning |
| --- | --- |
| `r` | 311 requests (same definition as the 02 file) per CTZ work order, whole window |
| `r_by_year` | Same, per year |
| `alpha` | Minimum coverage: `x_d >= alpha * C / 18` |
| `service_days` | Completion standard |
| `train_end`, `test_start`, `test_end` | Train / test split (matches the 02 file) |
| `is_mock` | `true` for mock data; set `false` for real data |

### `allocation.csv` — owner: optimization (model output)
| Column | Type | Meaning |
| --- | --- | --- |
| `week` | date | Week being allocated |
| `community_board` | str | `01 BROOKLYN` … `18 BROOKLYN` |
| `x` | float | Capacity assigned (requests/week) |
| `method` | str | `optimized`, `equal`, `last_year` |

## Usage

```bash
pip install pandas numpy
python make_mock_data.py      # writes mock/ (demand file named demand_weekly.csv)
python validate.py mock/      # check mock data
python validate.py ..         # check the real files in the repo root
```

If a file fails `validate.py`, fix the data, not the contract. Changing the
contract needs agreement from all four.
