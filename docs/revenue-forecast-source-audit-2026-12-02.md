# JACDASH revenue forecast source audit

Reviewed 2 December 2026 against repository revision `5ace005`. The June–November 2026 workbook and its run are functional-test evidence only. No official accuracy scores were calculated from that workbook.

| Question | Finding |
| --- | --- |
| Entire sales history | The dashboard sends one optional `importId`. The run endpoint loads only that workbook, scoped to the requesting uploader, plus system revenue. Uploading a file selects it automatically. Existing 2024–2025 files would contribute only if their rows were in the selected workbook or represented by eligible system orders. The live database inventory was not verified. |
| Upload append behavior | Valid uploads insert separate `forecast_imports` rows. A byte-identical workbook uploaded by the same user reuses its record, with an uploader/hash unique index guarding concurrent inserts. Separate import rows do not form a consolidated training dataset. |
| System sales | The endpoint fetches delivered orders across available dates and uses the payment-status check to retain paid orders. Revenue is attributed to the order creation month. Python discards the entire system total for any month also present in the workbook, including unrelated system orders. |
| Duplicate protection | The plain workbook parser can exclude repeated rows with a reference within that workbook. The cleaned parser checks repeated Included transactions and reconciles the monthly totals. Hash protection is per uploader and file bytes. There is no cross-workbook or cross-source transaction reconciliation. The monthly override can avoid counting the same sale twice but can also omit legitimate revenue. |
| Date range | The revenue endpoint accepts a horizon and optional import ID. It applies no user-selected training date cutoff. Missing months stay unknown. Training can use valid lag rows from earlier contiguous segments. The latest contiguous segment supplies recursive context and determines available fixed-origin evaluation blocks. |
| Repeated predictions and metrics | Six consecutive months yield three supervised rows with three lags. A three-month fixed-origin fold needs at least seven consecutive months, four available at the origin and three held out. The main MAE, MAPE and RMSE are therefore null. A separate one-step evaluation can have two folds. The recursive loop advances the calendar, recomputes lags and appends each prediction. Equal outputs can occur when the small depth-one ensemble sends changing inputs to the same leaves. The exact workbook and its fitted tree paths were unavailable for verification. |

## Original audit tests and scope

- `php -l Backend/php/index.php` passed.
- `php Backend/php/tests/order-status.test.php` passed all 14 assertions. This suite covers status normalization and frontend parity.
- A mocked-database PHP test of the actual `completedSystemRevenue()` function passed. It included paid orders from 2024 and 2026 and excluded orders with a newer pending payment or no payment. The test exercised the PHP data provider with stubbed database queries.
- The Python suite and exact six-month XGBoost replay were not run because this workspace has no usable Python interpreter and the exact workbook was unavailable. Live upload and run endpoints were not exercised.
- Repository tracing covered the dashboard request in `Frontend/src/pages/revenue-forecast-dashboard.tsx`, source selection in `Backend/php/index.php`, import parsing and overlap handling in `Backend/python`, and the unique hash index in migration `20261114000100_clean_sales_import_metadata.sql`.
- Live verification still requires a staging run with approved historical reports, eligible system sales, and an authorized fixture. Reconcile source totals month by month, checking reuploads, partial-month overlap, same-amount distinct sales, and missing months.
- This audit changes documentation only. Automatic pooling requires a way to identify approved real imports, establish transaction identity across sources, and resolve overlaps involving monthly-only data. The current import schema has no verified synthetic-data classification. Adding every saved workbook now risks introducing test revenue or double-counting. The original audit retained the existing XGBoost configuration and evaluation methodology.

## Implementation and verification

The review migration adds Pending, Approved for forecasting, and Test only statuses, plus reviewer and review time. Existing and new uploads default to Pending. Managers and admins can review imports in the dashboard. Official runs read approved workbooks across uploaders and the paid, delivered order history. An identical workbook marked Test only also excludes any approved byte-identical copy. Saved runs now carry source IDs, coverage months, included row counts, and duplicate counts.

Cleaned workbooks contribute their reconciled Included transaction rows. Legacy monthly-only records can contribute in months with no other source coverage. Overlapping monthly-only data, overlapping transactions without references, inconsistent invoice lines, and system order links that do not reconcile produce a validation error. When an invoice has repeated product lines, use consistent Invoice Line ID values. Simple and cleaned workbooks can supply a System Order ID so a system order and its imported copy are counted once. Reviewers must verify historical identity where sources do not share a usable reference. The original audit above describes the behavior before these changes.

The model still uses the existing XGBoost configuration, lag features and temporal evaluation. The June–November sample is functional-test evidence. No results from synthetic data were reported as company accuracy.

| Check | Result |
| --- | --- |
| PHP reconciliation test | 14 checks passed, covering historical and recent sources, same-month distinct rows, reuploads, test-only rows, matching orders, and unresolved overlaps. |
| PHP order status regression and syntax | 14 assertions passed and both changed PHP runtime files passed lint. |
| Python forecast suite | 27 tests passed using Python 3.12.10 and XGBoost 3.4.1, including a generated six-month fixture with three lag rows and no three-month holdout. |
| PHP-to-Python integration | A generated fixture sent the PHP reconciler's output to the actual Python forecast entry point. The result had 19 observed months, PHP 350 for July 2025, 16 valid lag rows, and 15 fixed-origin test observations. The test-only workbook did not enter the series. |
| Frontend | 22 unit tests, TypeScript checks and a production build passed. Vite reported a bundle-size warning. |

The migration and code were verified locally. Production Supabase and the live upload flow were not exercised. In staging, apply `20261202000100_forecast_import_review.sql` before deploying the updated API, mark the synthetic workbook Test only, approve the reconciled real workbooks, and verify the saved run's source audit and monthly totals before reporting official results.
