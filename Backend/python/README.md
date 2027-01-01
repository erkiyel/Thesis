# Forecast service

The PHP API starts `forecast.py` for workbook validation and monthly XGBoost revenue forecasting. Install its dependencies in the backend-local virtual environment:

```powershell
python -m venv Backend/.venv
Backend/.venv/Scripts/python.exe -m pip install -r Backend/python/requirements.txt
```

PHP uses `Backend/.venv/Scripts/python.exe` automatically on Windows. Set the server-side `ONCOPHIL_PYTHON` environment variable when the virtual environment is elsewhere. The uploaded, validated historical workbook rows and non-schema forecast metadata are stored under `Backend/runtime/`, outside the PHP document root and ignored by Git. Back up that directory if these local imports and evaluation metrics must survive moving the backend host.

System sales include orders whose latest payment is paid, attributed to the payment month in Philippine time. All approved Excel imports are combined with those eligible system sales; imports should cover pre-system periods to avoid overlapping and double-counting sales. Both sources are grouped by calendar month, so multiple transactions in one month make one revenue observation. The minimum is three observed calendar-month totals. A contiguous three-month tail is preferred; when the latest tail is shorter but at least three observed months exist overall, the sparse-history fallback uses previous observed values as lags and reports that limitation. Absent calendar months remain absent rather than being invented as zero-sales observations.

The revenue target uses XGBoost as the primary model. Candidate comparisons include XGBoost, a deterministic NumPy/Python Random Forest, Linear Regression, Naive Forecast, and Three-Month Moving Average. Each candidate is evaluated on the same chronological folds and the dashboard reports MAE, MAPE, and RMSE; lower values are better. XGBoost is suitable for this small tabular series because it can model nonlinear relationships among time, calendar seasonality, and recent revenue lags while using shallow, regularized trees. A run can still show another method winning an individual metric; the comparison is evidence for that run, not a universal accuracy guarantee. MAPE skips zero actual revenue months and is unavailable if every held-out actual is zero. Missing months are never filled with invented zeros, and all evaluation and forecast metadata is stored with the saved revenue run.

Run the forecast unit checks from `Backend/python` with `..\.venv\Scripts\python.exe -m unittest -v`.
