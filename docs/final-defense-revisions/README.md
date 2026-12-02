# JacDASH Final Defense Revision Materials

Prepared locally on 1 December 2026. The thesis manuscript was not modified. No production records, schema, or deployment settings were changed.

## Files

- `FINAL_REVISION_GUIDE.docx` — copy-ready revision text, exact latest-manuscript PDF page references where available, existing-state notes, actions, evidence, and status. Ten sections are mapped to the ten numbered workstreams in the supplied brief; the exact adviser comment sheet was not available.
- `FORECASTING_VERIFICATION_REPORT.docx` — reproduced revenue dataset summary, model results, prediction/error tables, fold method, legacy one-row explanation, configuration, and limitations.
- `SYSTEM_TESTING_REPORT.docx` — current local test commands/results, limited live read-only observations, and the preserved 78-case distinction.
- `ADVISER_COMPLIANCE_MATRIX.docx` — quick status table with source caveat.
- `ETHICS_CHRONOLOGY.docx` — actual documentation status, unverified dates, proposed wording, and questions for the university ethics office.
- `STAKEHOLDER_ACKNOWLEDGMENT.docx` — blank editable review/signature form; no approval is asserted.
- `FORECASTING_EVIDENCE_PACKAGE.zip` — sanitized monthly aggregates, forecasting code, requirements, audit JSON, predictions, and reproduction instructions. It excludes the transaction workbook because it contains client and reference details.
- `SYSTEM_TESTING_EVIDENCE.zip` — actual local logs/tests, prior historical retest note, and genuine screenshots.
- `SCREENSHOTS/` — genuine dashboard/API captures dated 2026-12-01; browser chrome was cropped only.
- `evidence/actual-test-execution-2026-12-01.log` — actual local checks; `evidence/revenue-forecast-audit-2026-12-01.json` — workbook reproduction output.

## Main verified findings

The cleaned workbook has 222 included transactions, 19 observed months from 2024-02 to 2026-08, and reconciles to PHP 12,425,321.50. Missing periods were not filled with zeros. The workbook SHA-256 is `b6999879c2afac6e43d19ed68e2cf59baaba2ff22269c12df34a59161745876d`. The 3-month fixed-origin holdout has one fold: Naive has the lowest MAE and MAPE, and Random Forest has the lowest RMSE. XGBoost's May–July expanding one-step MAPE is 32.85% (3 observations); its seven-observation one-step MAPE is 694.84%. No universal XGBoost superiority is supported.

Local tests on 2026-12-01: 21 frontend unit tests, 25 Python tests, 14 PHP order-status assertions, PHP lint for three files, TypeScript, Vite build, and workbook reproduction passed. The Vite build reports an existing >500 kB chunk-size advisory.

The original functional test result remains 78 total, 73 passed, 2 failed, 3 blocked. Do not revise it to 78 passed: the available retest record does not verify the affected manual cases; blocked case IDs are missing.

## Remaining limitations / your actions

1. Compare the ten workstream guide entries with Ma'am Divine's original verbatim comment sheet; provide that sheet if exact quote-by-quote mapping is required.
2. Insert the approved passages yourself, then refresh the Table of Contents, List of Tables/Figures, appendix references, and page numbers.
3. Ask the university ethics office for the applicable review/permission determination and document dates from genuine records. Do not state ethics approval without documentary proof.
4. Obtain original functional case ledger to identify the three blocked IDs and run manual authenticated retests for JAC-TC07.2 and JAC-TC12.2. Preserve original 78-case counts.
5. Get stakeholder review for FR-01/06/07/09 before adding scope.
6. For production integration verification, use an approved test/staging account and safe test data. A fresh production import/run was not initiated. The local shell earlier could not resolve Render DNS; the browser later reached health and dashboard. Cold start is plausible but does not conclusively explain the original fetch failure. PHP server logs and a captured preflight/network trace are still needed for a definitive incident diagnosis.
7. Review whether the cropped screenshots may be shared outside the project; they show company-level operational figures.

## Manuscript sections to update

- Chapter 2 — Research Design / Forecasting Methodology: features, gap handling, folds, XGBoost configuration, parameter-tuning limitation, Linear Regression limitations, and ethics paragraph only after ethics-office guidance.
- Chapter 3 — Forecasting Evaluation, Discussion, Findings: separate one-step and fixed-origin comparison tables; qualify small test samples; separate future projections.
- Chapter 3 — Functional Testing, Requirement Traceability, Findings: retain the 73/2/3 historical result; remove unsupported 78-passed retest statements; detail FR-01, FR-06, FR-07, FR-09 partial verification.
- Chapter 4 — Conclusions/Recommendations: avoid generalized XGBoost superiority; recommend data-coverage improvements, requirement completion, stakeholder validation, and real retesting.
- Abstract: update results only after author/adviser approval.
- Front matter: refresh TOC, lists of tables/figures, appendix references, and page numbers after editing.
