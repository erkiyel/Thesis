"""Generate sanitized Appendix E evidence from the cleaned JACDASH workbook.

Run from the repository root with Backend/.venv/Scripts/python.exe. Outputs
contain monthly aggregates, model features/predictions, and no client details.
"""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Backend" / "python"))

import revenue_forecast
from sales_report import preview_cleaned_workbook


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def model_map(rows: list[dict]) -> dict[str, dict]:
    return {row["modelType"]: row for row in rows}


def independently_calculate_metrics(rows: list[dict]) -> dict:
    """Recalculate the published metrics without calling the forecast module."""
    actual = [float(row["actualRevenue"]) for row in rows]
    predicted = [float(row["predictedRevenue"]) for row in rows]
    errors = [prediction - value for value, prediction in zip(actual, predicted)]
    valid_ape = [abs(error / value) for error, value in zip(errors, actual) if value != 0]
    return {
        "mae": round(sum(abs(error) for error in errors) / len(errors), 2) if errors else None,
        "mape": round(sum(valid_ape) / len(valid_ape) * 100, 2) if valid_ape else None,
        "rmse": round(math.sqrt(sum(error * error for error in errors) / len(errors)), 2) if errors else None,
        "testObservations": len(actual),
        "mapeSamples": len(valid_ape),
        "zeroActualObservations": len(actual) - len(valid_ape),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--output", type=Path, default=Path(__file__).parent)
    args = parser.parse_args()
    workbook_bytes = args.workbook.read_bytes()
    parsed = preview_cleaned_workbook(base64.b64encode(workbook_bytes).decode("ascii"))
    if not parsed.get("valid"):
        raise SystemExit("Workbook validation failed; no evidence written.")
    args.output.mkdir(parents=True, exist_ok=True)
    records = parsed["forecastRecords"]
    result = revenue_forecast.forecast(records, 3, detailed_diagnostics=True)

    monthly = [
        {"month": row["month"], "revenue_php": row["revenue"], "transaction_count": row["records"]}
        for row in parsed["monthlyRevenue"] if row.get("revenue") is not None
    ]
    observed_labels = {row["month"] for row in monthly}
    first_month = revenue_forecast.month_number(monthly[0]["month"])
    last_month = revenue_forecast.month_number(monthly[-1]["month"])
    interior_missing = [
        revenue_forecast.month_label(number)
        for number in range(first_month, last_month + 1)
        if revenue_forecast.month_label(number) not in observed_labels
    ]
    write_csv(args.output / "monthly_revenue.csv", monthly, ["month", "revenue_php", "transaction_count"])

    one_step_rows: list[dict] = []
    one_step_metrics: list[dict] = []
    one_step_models = model_map(result["oneStepEvaluation"]["models"])
    for name, model in one_step_models.items():
        metrics = model["metrics"]
        one_step_metrics.append({"evaluation": "one_step_expanding", "horizon": 1, "method": name, **metrics})
        for row in model["evaluationPredictions"]:
            one_step_rows.append({"method": name, **row})
    write_csv(args.output / "one_step_predictions.csv", one_step_rows, [
        "method", "originPeriod", "period", "horizon", "actualRevenue", "predictedRevenue",
        "absoluteError", "absolutePercentageError",
    ])

    # Preserve every chronological feature row actually available to the
    # XGBoost one-step fold for May, June, and July 2026.
    xgb = one_step_models["xgboost"]
    feature_rows: list[dict] = []
    for fold in xgb["evaluationExecution"]["foldDetails"]:
        if fold.get("period") not in {"2026-05", "2026-06", "2026-07"}:
            continue
        for train_row in fold.get("trainingRows", []):
            feature_rows.append({
                "evaluation_target_month": fold["period"],
                "training_target_month": train_row["targetPeriod"],
                "input_months": ", ".join(train_row["inputPeriods"]),
                **train_row["features"],
                "training_target_revenue_php": train_row["targetRevenue"],
            })
    write_csv(args.output / "may_july_xgboost_training_features.csv", feature_rows, [
        "evaluation_target_month", "training_target_month", "input_months", *revenue_forecast.FEATURE_NAMES,
        "training_target_revenue_php",
    ])

    horizon_results: dict[str, dict] = {}
    horizon_rows: list[dict] = []
    for horizon in (1, 2, 3):
        evaluation = revenue_forecast.forecast(
            records, 3, evaluation_horizon=horizon, detailed_diagnostics=True,
        )
        models = model_map(evaluation["modelComparisons"])
        horizon_results[str(horizon)] = {
            "foldCount": models["xgboost"]["evaluationExecution"]["evaluationFolds"],
            "models": {},
        }
        for name, model in models.items():
            horizon_results[str(horizon)]["models"][name] = {
                "metrics": model["metrics"],
                "foldCount": model["evaluationExecution"]["evaluationFolds"],
                "fitCountPerFold": model["evaluationExecution"]["fitCountPerFold"],
                "trainingRowsByFoldAndStep": model["evaluationExecution"]["trainingRowsByFoldAndStep"],
            }
            for row in model["evaluationPredictions"]:
                horizon_rows.append({"evaluation_horizon": horizon, "method": name, **row})
    write_csv(args.output / "fixed_origin_predictions_horizons_1_to_3.csv", horizon_rows, [
        "evaluation_horizon", "method", "originPeriod", "period", "horizon", "actualRevenue",
        "predictedRevenue", "absoluteError", "absolutePercentageError",
    ])

    eval_predictions = one_step_models["xgboost"]["evaluationPredictions"]
    metrics_check: dict[str, dict] = {}
    for name, model in one_step_models.items():
        all_rows = model["evaluationPredictions"]
        may_jul = [row for row in all_rows if row["period"] in {"2026-05", "2026-06", "2026-07"}]
        metrics_check[name] = {
            "all_seven_observations": independently_calculate_metrics(all_rows),
            "all_seven_matches_reported": independently_calculate_metrics(all_rows) == model["metrics"],
            "may_july_three_observations": independently_calculate_metrics(may_jul),
            "may_july_matches_reported_subset": independently_calculate_metrics(may_jul) == revenue_forecast.regression_metrics(
                [row["actualRevenue"] for row in may_jul], [row["predictedRevenue"] for row in may_jul]
            ),
        }

    fixed_metric_checks: dict[str, dict] = {}
    for horizon in (1, 2, 3):
        evaluation = revenue_forecast.forecast(records, 3, evaluation_horizon=horizon)
        fixed_metric_checks[str(horizon)] = {}
        for model in evaluation["modelComparisons"]:
            recomputed = independently_calculate_metrics(model["evaluationPredictions"])
            fixed_metric_checks[str(horizon)][model["modelType"]] = {
                "independent": recomputed,
                "matches_reported": recomputed == model["metrics"],
            }

    details = {
        "dataset": {
            "filename": args.workbook.name,
            "sha256": hashlib.sha256(workbook_bytes).hexdigest(),
            "included_transactions": parsed["validRows"],
            "excluded_possible_duplicates": parsed["excludedDuplicateRows"],
            "excluded_review_rows": parsed["reviewRows"],
            "invalid_rows": parsed["invalidRows"],
            "reference_document_rows_not_imported": parsed["referenceDocumentRows"],
            "excluded_cancellations": parsed["excludedCancellationRows"],
            "monthly_revenue_total_php": round(sum(float(row["revenue"]) for row in parsed["monthlyRevenue"] if row.get("revenue") is not None), 2),
            "observed_months": monthly,
            "missing_interior_months": interior_missing,
            "unresolved_review_summary": (
                "Two excluded rows remain unresolved. Both lack a valid transaction date; one also lacks quantity, "
                "and the other has an unknown Government/Private classification. Source identifiers and customer/product details are omitted."
                if parsed.get("unresolvedReviewRows") else "None"
            ),
        },
        "forecast": {
            "version": result["forecastVersion"],
            "runtime_versions": result["runtimeVersions"],
            "xgboost_config": result["modelConfig"],
            "feature_names": revenue_forecast.FEATURE_NAMES,
            "valid_lag_training_rows_for_future_fit": result["trainingObservationCount"],
            "one_step_strategy": result["oneStepEvaluation"]["strategy"],
            "one_step_test_observations": len(eval_predictions),
            "one_step_model_execution": {
                name: {
                    "strategy": model["evaluationExecution"]["strategy"],
                    "evaluation_folds": model["evaluationExecution"]["evaluationFolds"],
                    "fit_count": model["evaluationExecution"]["fitCount"],
                    "training_rows_by_fold_and_step": model["evaluationExecution"]["trainingRowsByFoldAndStep"],
                    "fallback_used": model["evaluationExecution"]["fallbackUsed"],
                }
                for name, model in one_step_models.items()
            },
            "one_step_metrics_independently_recomputed": metrics_check,
            "fixed_origin_metrics_independently_recomputed": fixed_metric_checks,
            "fixed_origin_by_horizon": horizon_results,
            "future_three_month_forecast": result["forecastMonthlyRevenue"],
            "data_limitation_warning": result["dataLimitationWarning"],
        },
    }
    (args.output / "appendix_e_results.json").write_text(json.dumps(details, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "sha256": details["dataset"]["sha256"], "included": details["dataset"]["included_transactions"], "monthly_total": details["dataset"]["monthly_revenue_total_php"], "one_step_tests": len(eval_predictions), "horizon_folds": {key: value["foldCount"] for key, value in horizon_results.items()}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
