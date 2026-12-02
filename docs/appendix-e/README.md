# Appendix E Revenue Forecasting Documentation

## Deliverables

- `Appendix_E_Forecasting_Technical_Documentation.docx` — copy-ready Appendix E with 13 numbered tables.
- `Appendix_E_Forecasting_Technical_Documentation.pdf` — PDF copy exported from the final DOCX using Microsoft Word.
- `evidence/appendix_e_results.json` — sanitized dataset, model, fold, metric-check, and future-forecast evidence.
- `evidence/monthly_revenue.csv` — observed monthly revenue aggregates and source transaction counts; no client-level data.
- `evidence/one_step_predictions.csv` — all five methods for each of the seven one-step evaluation months.
- `evidence/may_july_xgboost_training_features.csv` — exact feature rows for the May, June, and July 2026 XGBoost one-step folds.
- `evidence/fixed_origin_predictions_horizons_1_to_3.csv` — all predictions for the fixed-origin 1-, 2-, and 3-month evaluations.
- `evidence/verification-commands.log` — recorded local frontend, Python, PHP, workbook replay, and build results.
- `evidence/generate_evidence.py` — regenerates the sanitized CSV/JSON evidence from the source workbook.
- `generate_appendix.py` — assembles the DOCX from the evidence files.
- `screenshots/` — intentionally contains no fabricated screenshots. See capture instructions below.

## Evidence sources and scope

The source workbook is `JACDASH_Cleaned_Actual_Sales_2024_2026.xlsx`, SHA-256 `b6999879c2afac6e43d19ed68e2cf59baaba2ff22269c12df34a59161745876d`. The appendix uses the included transaction and Monthly Revenue totals after reconciliation. It omits source transaction details, client names, invoice references, and other direct identifiers.

The replay is local and workbook-only. No Supabase rows were read or written during this appendix generation; paid-and-delivered system-order revenue was not included in the replay. Authenticated API persistence/retrieval and a newly saved production run remain **not verified**. No authenticated deployed browser session was available for capturing screenshots, so the screenshot count is **0 genuine screenshots**.

Numerical metrics were recomputed from the stored actual and predicted monthly rows using a separate standard-library implementation of MAE, MAPE, and RMSE. All one-step and fixed-origin model/horizon checks matched the reported values. Model evaluation is exploratory because the series is sparse, has gaps, and yields only 7 one-step observations and 1 three-month fixed-origin fold.

## Reproduce

Run from the repository root in PowerShell with the existing backend virtual environment and the workbook at the supplied path:

```powershell
Backend\.venv\Scripts\python.exe docs\appendix-e\evidence\generate_evidence.py "C:\Users\Erkiyel\Downloads\JACDASH_Cleaned_Actual_Sales_2024_2026.xlsx"
```

Regenerate the full pre-existing forecast audit output (to a separate file):

```powershell
Backend\.venv\Scripts\python.exe Backend\python\reproduce_revenue_forecast_audit.py "C:\Users\Erkiyel\Downloads\JACDASH_Cleaned_Actual_Sales_2024_2026.xlsx" --horizon 3 --output docs\appendix-e\evidence\reproduced_audit.json
```

Regenerate the DOCX with the bundled workspace Python runtime (which includes `python-docx`):

```powershell
& "C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe" docs\appendix-e\generate_appendix.py
```

## Screenshot capture instructions

After signing into the deployed dashboard with an authorized account, capture genuine browser screenshots without editing the visible values. Use the dashboard's actual current state and record the capture date separately. Redact private client/order information in the thesis copy.

1. `screenshots/Figure_E1_Historical_Evaluation.png` — Historical Evaluation Details, with one-step results, model refit note, and the historical metrics visible.
2. `screenshots/Figure_E2_Fixed_Origin_Comparison.png` — fixed-origin three-month comparison and the April 2026 origin/month labels.
3. `screenshots/Figure_E3_Future_Projection_and_Warning.png` — future three-month revenue chart and the complete AI forecast warning.

Insert each screenshot after the matching Figure E.1–E.3 caption in the DOCX/thesis copy. These are requested manual captures, not images produced by this documentation task.

## Verification status

- Dataset transaction/monthly revenue reconciliation: **verified**; 222 included transaction records and ₱12,425,321.50 total, with 0 reconciliation differences.
- One-step prediction and metric outputs: **verified**; seven chronological test months, no model fallback.
- Fixed-origin prediction and metric outputs: **verified** for horizons 1, 2, and 3; fold counts 4, 2, and 1 respectively.
- Local forecasting tests: **10 passed**.
- Frontend unit tests: **21 passed**; TypeScript check passed; Vite production build passed with an existing non-failing large-chunk warning.
- PHP syntax checks: **passed** for `Backend/php/index.php` and `Backend/php/forecast-sales.php`.
- Live authenticated API/database operation: **not verified**.
- Genuine dashboard screenshots: **0 captured**; manual capture is still required.
- Application source, database schema/data, and deployment configuration: **not modified by this documentation task**.
