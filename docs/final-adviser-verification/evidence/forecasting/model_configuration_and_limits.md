# Model configuration and interpretation

The primary model is XGBoost reg:squarederror with 30 estimators, max_depth=1, learning_rate=0.03, min_child_weight=1, subsample=1.0, colsample_bytree=1.0, reg_lambda=10.0, reg_alpha=0.0, random_state=42, n_jobs=1, tree_method=hist. The code comments describe a shallow, regularized model for small data; four consecutive monthly observations create only one three-lag supervised row. No tuning history proves that these settings are optimal or were selected before all held-out evaluations. No rows are fabricated to increase sample size.

May-July 2026 is the primary three-month window because it is the latest three consecutive observed test months in the cleaned data. It is only n=3. The seven-observation expanding one-step result is also necessary because it provides a broader chronological comparison (still very small and spanning discontinuous segments). These two metrics answer different questions.

The fixed-origin three-month aggregate metrics score the April 2026 origin's complete recursive May-July block as one three-observation set. Lead-specific errors are the May (lead 1), June (lead 2), and July (lead 3) rows in fixed_origin_horizons_1_to_3_predictions.csv. Do not conflate those per-lead errors with expanding one-step predictions, which refit after each actual month becomes known.

The previous repeated PHP 708,755 outputs are reconstructed from a one-row fit under the current XGBoost 3.4.1 configuration: 30 trees, 30 single leaves, zero split nodes, base_score [7.08755E5]. The included script also reconstructs the one-row Random Forest and Naive values. This establishes a technical mechanism under the current environment, not the exact earlier deployed binary or an original request log.

Linear Regression uses seven features plus an intercept with very few lag rows; at the four-month minimum the design is underdetermined. Predictions can be unstable or extreme. The implementation clips negative revenue to zero, which creates a floor and can conceal negative raw extrapolations.
