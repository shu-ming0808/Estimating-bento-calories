"""Independently reload all NN augmentation models, splits and exact checkpoints."""
from pathlib import Path
import json
import sys

import joblib
import numpy as np
import pandas as pd
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nutrition5k.a_validation import load_cohort_and_training_features
from nutrition5k.head_comparison import regression_targets
from nutrition5k.project_paths import ProjectPaths, sha256_file, write_json


def main():
    paths = ProjectPaths()
    destination = ROOT / "result/nn_augmentation"
    report = json.loads((destination / "summary.json").read_text(encoding="utf-8"))
    plan = json.loads((destination / "plan.json").read_text(encoding="utf-8"))
    assert report["completed_fits"] == len(report["runs"]) == plan["fit_count"] == 60
    assert not report["official_test_features_loaded"]
    torch.set_num_threads(plan["cpu_threads"])
    cohort, x, y, source = load_cohort_and_training_features(paths, ROOT / "docs/provenance/week1/cohort.csv")
    ids = cohort.dish_id.to_numpy(dtype=str)
    folds = cohort.validation_fold.to_numpy(dtype=int)
    groups = cohort.group_id.to_numpy(dtype=str)
    assert sha256_file(source) == plan["input_hashes"]["features"]
    for name, digest in plan["source_hashes"].items():
        assert sha256_file(ROOT / "src/nutrition5k" / name) == digest
    for name, path in (("manifest", paths.processed / "manifest.csv"),
                       ("weights", paths.local / "torch/hub/checkpoints/resnet18-f37072fd.pth"),
                       ("configuration", ROOT / "configs/preprocessing.json")):
        assert sha256_file(path) == report["extraction"]["input_hashes"][name]
    history = pd.read_csv(destination / "epoch_metrics.csv")
    checkpoints = pd.read_csv(destination / "checkpoint_metrics.csv")
    analysis = json.loads((destination / "analysis.json").read_text(encoding="utf-8"))
    assert not history.duplicated(["kind", "condition", "outer_fold", "seed", "updates", "evaluation_split"]).any()
    expected_keys = {(k, c, f, s) for k in ("direct", "density_mass")
                     for c in ("original", "rotation_reflection") for f in range(5) for s in (42, 43, 44)}
    actual_keys = {(a["kind"], a["condition"], a["outer_fold"], a["seed"]) for a in report["runs"]}
    assert actual_keys == expected_keys
    verified_predictions = 0
    for audit in report["runs"]:
        kind, condition, outer, seed = (audit[k] for k in ("kind", "condition", "outer_fold", "seed"))
        fit, val = np.flatnonzero(folds != outer), np.flatnonzero(folds == outer)
        assert not set(groups[fit]) & set(groups[val])
        for name, hash_name in (("model", "model_sha256"), ("predictions", "prediction_sha256")):
            assert sha256_file(ROOT / audit[name]) == audit[hash_name]
        assert audit["plan_sha256"] == sha256_file(destination / "plan.json")
        bundle = joblib.load(ROOT / audit["model"])
        fitted = bundle["model"]
        assert bundle["fit_dish_ids"].tolist() == ids[fit].tolist()
        assert bundle["validation_dish_ids"].tolist() == ids[val].tolist()
        expanded = bundle["expanded_fit_indices"]
        np.testing.assert_array_equal(expanded, np.tile(fit, 1 if condition == "original" else 3))
        assert not set(expanded) & set(val)
        assert fitted.seed == seed+100*outer and fitted.best_validation_score is None
        assert fitted.epochs_run == fitted.best_epoch == plan["fixed_epochs"] == 100
        assert fitted.input_scaler.n_samples_seen_ == fitted.target_scaler.n_samples_seen_ == len(fit)
        np.testing.assert_allclose(fitted.input_scaler.mean_, x[fit].mean(axis=0), rtol=0, atol=1e-12)
        np.testing.assert_allclose(fitted.target_scaler.mean_, regression_targets(kind, y[fit]).mean(axis=0), rtol=0, atol=1e-12)
        rows = history.loc[history.kind.eq(kind) & history.condition.eq(condition)
                           & history.outer_fold.eq(outer) & history.seed.eq(seed)]
        for split in ("train", "validation"):
            run = rows.loc[rows.evaluation_split.eq(split)].sort_values("updates")
            assert run.loc[run.epoch_end, "epoch"].tolist() == list(range(101))
            assert (run.updates.diff().dropna() > 0).all()
            assert (run.optimization_seconds.diff().dropna() >= 0).all()
            assert (run.samples_seen.diff().dropna() > 0).all()
            assert run.updates.iloc[-1] == (900 if condition == "original" else 2600)
            assert len(run.loc[run.updates.eq(900)]) == 1
        with np.load(ROOT / audit["predictions"], allow_pickle=False) as saved:
            assert saved["fit_dish_ids"].tolist() == ids[fit].tolist()
            assert saved["validation_dish_ids"].tolist() == ids[val].tolist()
            for checkpoint in ("epoch_20", "epoch_100", "matched_updates"):
                if checkpoint == "matched_updates":
                    fitted.network.load_state_dict(bundle["states"]["matched_updates"])
                for split, indices in (("train", fit), ("validation", val)):
                    pred = saved[f"{checkpoint}_{split}_prediction"]
                    if checkpoint != "epoch_20":
                        np.testing.assert_allclose(fitted.predict(x[indices]), pred, rtol=1e-6, atol=1e-5)
                        np.testing.assert_allclose(fitted.predict_raw(x[indices]), saved[f"{checkpoint}_{split}_raw"], rtol=1e-6, atol=1e-5)
                        verified_predictions += 1
                    err = pred-y[indices][:, [0, 2, 3, 4]]
                    scale = y[fit][:, [0, 2, 3, 4]].std(axis=0)
                    scale = np.where(scale > 0, scale, 1)
                    selected = checkpoints.loc[checkpoints.kind.eq(kind) & checkpoints.condition.eq(condition)
                        & checkpoints.outer_fold.eq(outer) & checkpoints.seed.eq(seed)
                        & checkpoints.checkpoint.eq(checkpoint) & checkpoints.evaluation_split.eq(split)]
                    assert len(selected) == 1
                    selected = selected.iloc[0]
                    np.testing.assert_allclose([selected.standardized_nutrient_mae, selected.calories_mae, selected.calories_rmse],
                        [np.mean(np.abs(err)/scale), np.mean(np.abs(err[:, 0])), np.sqrt(np.mean(err[:, 0]**2))], rtol=0, atol=1e-8)
                    for j, name in enumerate(("calories", "fat_g", "carb_g", "protein_g")):
                        np.testing.assert_allclose([selected[name+"_mae"], selected[name+"_rmse"]],
                            [np.mean(np.abs(err[:, j])), np.sqrt(np.mean(err[:, j]**2))], rtol=0, atol=1e-8)
                    match = rows.loc[rows.evaluation_split.eq(split) &
                        (rows.updates.eq(900) if checkpoint == "matched_updates" else
                         (rows.epoch_end & rows.epoch.eq(int(checkpoint.split('_')[1]))))]
                    assert len(match) == 1
                    np.testing.assert_allclose(match.iloc[0].calories_rmse, selected.calories_rmse, atol=1e-8, rtol=0)
    # Within an architecture/fold/seed, both conditions must start from the same predictions.
    initial = history.loc[history.updates.eq(0)]
    for _, pair in initial.groupby(["kind", "outer_fold", "seed", "evaluation_split"]):
        assert len(pair) == 2
        np.testing.assert_allclose(pair.standardized_nutrient_mae, pair.standardized_nutrient_mae.iloc[0], atol=1e-10, rtol=0)
    for summary in analysis["checkpoints"]:
        selected = checkpoints.loc[checkpoints.kind.eq(summary["kind"]) & checkpoints.condition.eq(summary["condition"])
            & checkpoints.checkpoint.eq(summary["checkpoint"]) & checkpoints.evaluation_split.eq(summary["evaluation_split"])]
        metrics = [c for c in selected if c.endswith(("_mae", "_rmse"))]
        for metric in metrics:
            values = []
            for _, part in selected.groupby("seed"):
                value = np.average(part[metric]**2 if metric.endswith("_rmse") else part[metric], weights=part.n_dishes)
                values.append(np.sqrt(value) if metric.endswith("_rmse") else value)
            np.testing.assert_allclose(summary[metric], np.mean(values), atol=1e-10, rtol=0)
            np.testing.assert_allclose(summary[metric+"_seed_sd"], np.std(values, ddof=1), atol=1e-10, rtol=0)
    write_json(destination / "artifact_checks.json", {
        "status": "passed", "models_reloaded": 60, "prediction_arrays_reproduced": verified_predictions,
        "checkpoint_metric_rows_recomputed": len(checkpoints), "all_group_splits_preserved": True,
        "scalers_fit_original_training_only": True, "exact_update_900_snapshots_verified": True,
        "same_initial_predictions_paired": True, "official_test_features_loaded": False,
        "full_epoch_and_update_counts_verified": True, "model_and_prediction_hashes_verified": True})
    print(f"Verified 60 models, {verified_predictions} regenerated prediction arrays and {len(checkpoints)} checkpoint metric rows.")


if __name__ == "__main__":
    main()
