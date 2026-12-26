# GridLab: AI-powered smart grid digital twin

GridLab is an educational, offline digital-twin prototype. It combines a one-step household demand model, a synthetic radial feeder, scenario controls and a 24-hour replay. It does not connect to or control a real grid.

## Quick start

Requires Python 3 with Tkinter; no third-party packages. From this folder, run `python main.py`.

The app reads `hourly.csv`, trains the model, prints metrics, writes `model.json`, and opens the dashboard. If the cache is absent, place the UCI dataset ZIP here as `household.zip`; the first run aggregates it.

Run tests with `python -m unittest test_main`. Use the hour slider, outage menu and shift checkbox to explore the first complete 24-hour test window.

## Method

Minute-level global active power is averaged into hours with at least 45 valid readings. Samples with gaps in the preceding 24 hours are excluded. The split is chronological: 80% train, 20% test.

Regularized linear regression uses an intercept, previous-hour and previous-day load, hour-of-day sine and cosine, and a weekend indicator. Predictions are clipped at zero. Evaluation uses observed lags at each hour; the replay is not a 24-hour-ahead forecast.

The synthetic feeder scales one household profile to 200 hypothetical homes across three load buses. Simplified voltage drops and fixed thresholds produce alerts. A heuristic shifts up to 15% of the predicted peak to the lowest hour, bounded by half the peak-to-valley difference, conserving the daily total.

## Results and limitations

On the included hourly cache, 27,032 train and 6,759 test hours yielded MAE 0.3779 kW/home versus 0.3976 for persistence. The test starts 2010-02-05 04:00. Four unit tests passed for solver, outages and shift conservation.

Results describe one historical household, not grid-wide performance. The feeder, thresholds and shift are illustrative, not validated power-flow, fault-detection or dispatch models. There is no live telemetry or operational control. Do not use for real-grid decisions.

## Data and files

Data: Hebrail and Berard, Individual Household Electric Power Consumption, UCI Machine Learning Repository: https://archive.ics.uci.edu/dataset/235/individual+household+electric+power+consumption. The cache is derived from global active power; consult the source for terms.

`main.py` contains the pipeline and dashboard; `test_main.py` contains tests; `hourly.csv` is the derived cache; `model.json` is regenerated on each run. To rebuild the cache, remove or rename it and supply the original ZIP.
