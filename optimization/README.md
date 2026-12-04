# optimization/

Weekly crew-shift allocation across Brooklyn's 18 community districts:
an integer linear program (SAA of a two-stage stochastic program), re-solved
every week with the current backlog. Write-up and results: [method.md](method.md).

| File | What it does |
| --- | --- |
| `forecast.py` | Demand forecast: GLM predictions (`inputs/glm_forecast_mu.csv`) or 4-week mean; NB dispersion |
| `model.py` | ILP solver (scipy / HiGHS), greedy check, baselines |
| `run_backtest.py` | Rolling backtest on the test split; capacity from DOT work orders (`dot_311_alignment/`); writes `results/` and `allocation.csv` |
| `make_figures.py` | Report figures into `figures/` |
| `robustness_ctz.py` | Robustness check: capacity from citizen-reported work orders only |

```bash
pip install numpy pandas scipy matplotlib
python run_backtest.py          # exact ILP, about 5–7 min
python run_backtest.py --fast   # greedy, same optimum, about 20 s
python make_figures.py
```

Key settings live in `CONFIG` at the top of `run_backtest.py`
(unit size K and its test grid, capacity scenarios, minimum-coverage levels α, scenario count).
