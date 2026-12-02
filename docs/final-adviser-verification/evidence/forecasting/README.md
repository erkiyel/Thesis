# Forecasting reproducibility evidence

This package preserves the corrected local revenue-forecasting evidence. It contains source files, test assertions, metric/prediction outputs, monthly aggregate data, sanitized diagnostics, a previous one-row reconstruction script, and local execution logs. The original cleaned workbook is not included because it contains client names and transaction references. Its SHA-256 is b6999879c2afac6e43d19ed68e2cf59baaba2ff22269c12df34a59161745876d.

## Reproduction

Use Python 3.14.0 with the recorded package versions. In this directory run `python code/reconstruct_legacy_one_row.py` for the one-row diagnostic. For the privacy-safe future forecast use the included aggregate CSV script as described in code/reproduce_from_monthly_csv.py. For the 1/2/3 month holdout comparison run code/reproduce_horizon_predictions.py. Current repository-relative commands and source workbook replay are documented in the included scripts and Appendix E.

## Interpretation

The May-July one-step window and the seven-observation one-step set are separate. The fixed-origin aggregate three-month metrics use one April origin; the lead-specific May/June/July errors remain separate rows. The small, discontinuous series supports exploratory reproducibility, not model superiority or operational reliability. The one-row legacy reconstruction is an explanatory reconstruction under the current XGBoost library/configuration, not definitive proof of an earlier production binary.

## Privacy and scope

Included CSVs contain monthly totals/record counts and model values only. No client, email, invoice, PO, SI, or DR data are included. No Supabase data was read or written for this evidence package.
