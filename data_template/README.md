# Data contract

All modules read and write these files. Mock and real data use the same
columns, so code written against mock data runs on real data unchanged.

## Shared conventions

| Item | Rule |
| --- | --- |
| Time window | 2022-12-01 to 2025-12-31 |
| Week | Starts Monday; `week_start` as `YYYY-MM-DD` |
| District | `BK01`–`BK18` (drop Unspecified, CB55, CB56) |
| Missing week × district | Fill with 0, never drop the row |
| Unit of demand and capacity | 311 requests per week |

## Files

### `demand_weekly.csv` — owner: A
| Column | Type | Meaning |
| --- | --- | --- |
| `week_start` | date | Monday of the week |
| `district` | str | `BK01`–`BK18` |
| `n_requests` | int | Valid 311 pothole requests created that week (after removing duplicate / not found / already repaired) |

One row per (week, district): 18 rows per week.

### `capacity_weekly.csv` — owner: B
| Column | Type | Meaning |
| --- | --- | --- |
| `week_start` | date | Monday of the week |
| `n_ctz` | int | Brooklyn work orders closed that week, `source = CTZ` |
| `n_yrd` | int | Brooklyn work orders closed that week, `source = YRD` |

Capacity in request units: `C_t = r * n_ctz`.

### `params.json` — owner: B (`r`), C (the rest)
| Key | Meaning |
| --- | --- |
| `r` | Valid 311 requests per CTZ work order, whole window |
| `r_by_season` | Same, per pothole season (Dec–Jun) |
| `alpha` | Minimum coverage: `x_d >= alpha * C / 18` |
| `service_days` | Completion standard (15) |
| `train_end`, `test_start`, `test_end` | Train / backtest split |
| `is_mock` | `true` for mock data; set `false` for real data |

### `allocation.csv` — owner: C (model output)
| Column | Type | Meaning |
| --- | --- | --- |
| `week_start` | date | Week being allocated |
| `district` | str | `BK01`–`BK18` |
| `x` | float | Capacity assigned (requests/week) |
| `method` | str | `optimized`, `equal`, `last_year` |

## Usage

```bash
pip install pandas numpy
python make_mock_data.py      # writes mock/
python validate.py mock/      # check a folder against this contract
```

Before pushing real data, run `validate.py` on it. If it fails, fix the
data, not the contract. Changing the contract needs agreement from all four.
