"""Pool saved learning-curve errors without averaging fold RMSE directly."""
from __future__ import annotations

import numpy as np
import pandas as pd

METRICS = ("standardized_nutrient_mae", "calories_mae", "calories_rmse",
           "fat_g_mae", "fat_g_rmse", "carb_g_mae", "carb_g_rmse", "protein_g_mae", "protein_g_rmse")


def pool_folds(frame, keys, extra=()):
    if frame.empty or not {*keys, "outer_fold", "n_dishes", *METRICS, *extra} <= set(frame):
        raise ValueError("Missing experiment metrics")
    if frame.duplicated([*keys, "outer_fold"]).any():
        raise ValueError("Duplicate fold at an evaluation point")
    if not np.isfinite(frame[["n_dishes", *METRICS, *extra]].to_numpy(float)).all():
        raise ValueError("Nonfinite experiment metrics")
    if (frame.n_dishes <= 0).any() or (frame[list(METRICS)] < 0).any().any():
        raise ValueError("Invalid sample count or error")
    rows = []
    for labels, part in frame.groupby(keys, sort=True):
        if set(part.outer_fold) != set(range(5)):
            raise ValueError("Expected all five outer folds")
        row = dict(zip(keys, labels if isinstance(labels, tuple) else (labels,)))
        row["n_dishes"] = int(part.n_dishes.sum())
        for metric in (*METRICS, *extra):
            value = part[metric].to_numpy(float)
            row[metric] = float(np.sqrt(np.average(value**2, weights=part.n_dishes))
                                if metric.endswith("_rmse") else np.average(value, weights=part.n_dishes))
        rows.append(row)
    return pd.DataFrame(rows)


def average_seeds(frame, keys, metrics=METRICS):
    rows = []
    for labels, part in frame.groupby(keys, sort=True):
        if part.seed.duplicated().any() or set(part.seed) != {42, 43, 44}:
            raise ValueError("Expected the three distinct initialization seeds")
        row = dict(zip(keys, labels if isinstance(labels, tuple) else (labels,)))
        for metric in metrics:
            row[metric] = float(part[metric].mean())
            row[metric+"_seed_sd"] = float(part[metric].std(ddof=1))
        rows.append(row)
    return pd.DataFrame(rows)


def speed_metrics(history, audits):
    """Descriptive common-budget AUC and timings, never checkpoint selection."""
    rows = []
    for audit in audits:
        selected = history.loc[history.kind.eq(audit["kind"]) & history.condition.eq(audit["condition"])
                               & history.outer_fold.eq(audit["outer_fold"]) & history.seed.eq(audit["seed"])
                               & history.evaluation_split.eq("validation")].sort_values("updates")
        budget = audit["matched_updates"]
        selected = selected.loc[selected.updates <= budget]
        if selected.empty or selected.updates.iloc[0] != 0 or selected.updates.iloc[-1] != budget:
            raise ValueError("Missing exact common update-budget endpoint")
        grid = np.linspace(0, budget, 101)
        standardized = np.interp(grid, selected.updates, selected.standardized_nutrient_mae)
        rmse = np.interp(grid, selected.updates, selected.calories_rmse)
        rows.append({"kind": audit["kind"], "condition": audit["condition"], "outer_fold": audit["outer_fold"],
                     "seed": audit["seed"], "validation_dishes": audit["validation_dishes"],
                     "matched_updates": budget, "normalized_auc_s": float(np.trapezoid(standardized, grid)/budget),
                     "normalized_auc_calorie_rmse": float(np.trapezoid(rmse, grid)/budget),
                     "matched_samples_seen": int(selected.samples_seen.iloc[-1]),
                     "matched_optimization_seconds": float(selected.optimization_seconds.iloc[-1]),
                     "full_optimization_seconds": audit["optimization_seconds"],
                     "full_wall_seconds": audit["wall_seconds"], "full_updates": audit["final_updates"]})
    return rows
