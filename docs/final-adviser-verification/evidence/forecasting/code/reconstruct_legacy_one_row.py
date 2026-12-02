"""Reconstruct the documented one-row legacy forecast diagnostic.

This is a controlled, local model diagnostic using the current repository's
XGBoost version and current model configuration. It does not claim to recover
the exact earlier production binary or a deployment log.
"""

from __future__ import annotations

import json
import platform
import sys
from pathlib import Path

import numpy as np
import xgboost
from xgboost import XGBRegressor

ROOT = Path(__file__).resolve().parent
if not (ROOT / "revenue_forecast.py").exists():
    for candidate in (
        ROOT / "source",
        ROOT.parents[2] / "docs" / "final-defense-revisions" / "evidence" / "source",
        ROOT.parents[2] / "Backend" / "python",
    ):
        if (candidate / "revenue_forecast.py").exists():
            sys.path.insert(0, str(candidate))
            break
from revenue_forecast import XGBOOST_CONFIG, random_forest_predict


TRAINING_FEATURES = [3.0, 1.0, 0.0, 144_552.50, 118_160.0, 685_355.0, 316_022.50]
TRAINING_TARGET = 708_755.0
MAY_FEATURES = [4.0, 0.8660254037844386, -0.5, 708_755.0, 144_552.50, 118_160.0, 323_822.50]


def count_tree_nodes(node: dict) -> tuple[int, int]:
    children = node.get("children", [])
    if not children:
        return (0, 1)
    splits = 1
    leaves = 0
    for child in children:
        child_splits, child_leaves = count_tree_nodes(child)
        splits += child_splits
        leaves += child_leaves
    return splits, leaves


def main() -> None:
    x = np.asarray([TRAINING_FEATURES], dtype=float)
    y = np.asarray([TRAINING_TARGET], dtype=float)
    may_x = np.asarray([MAY_FEATURES], dtype=float)

    model = XGBRegressor(**XGBOOST_CONFIG, verbosity=0)
    model.fit(x, y)
    xgb_prediction = float(model.predict(may_x)[0])
    booster = model.get_booster()
    config = json.loads(booster.save_config())
    base_score = config.get("learner", {}).get("learner_model_param", {}).get("base_score")
    trees = [json.loads(item) for item in booster.get_dump(dump_format="json")]
    counts = [count_tree_nodes(tree) for tree in trees]

    output = {
        "status": "RECONSTRUCTED_LOCALLY",
        "scope": "Current XGBoost runtime/configuration, not definitive evidence of the earlier deployed binary.",
        "evaluationPeriod": "2026-05",
        "trainingRowCount": 1,
        "trainingFeatures": TRAINING_FEATURES,
        "trainingTargetRevenuePHP": TRAINING_TARGET,
        "predictionFeatures": MAY_FEATURES,
        "xgboostPredictionPHP": round(xgb_prediction, 2),
        "randomForestPredictionPHP": round(random_forest_predict(x, y, may_x), 2),
        "naivePredictionPHP": TRAINING_TARGET,
        "xgboostVersion": xgboost.__version__,
        "pythonVersion": platform.python_version(),
        "modelConfig": XGBOOST_CONFIG,
        "baseScore": base_score,
        "treeCount": len(trees),
        "splitNodeCount": sum(pair[0] for pair in counts),
        "leafNodeCount": sum(pair[1] for pair in counts),
        "leafValuesByTree": [float(tree.get("leaf", 0.0)) for tree in trees if not tree.get("children")],
        "fallbackUsed": False,
    }
    output["allThreePredictionsEqualTarget"] = all(
        abs(float(output[key]) - TRAINING_TARGET) < 0.01
        for key in ("xgboostPredictionPHP", "randomForestPredictionPHP", "naivePredictionPHP")
    )
    destination = Path(__file__).with_name("legacy_one_row_reconstruction.json")
    destination.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
