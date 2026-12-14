"""Reload every new NN chain and independently verify OOF constraints and metrics."""
import json
from pathlib import Path
import sys

import joblib
import numpy as np
import pandas as pd
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from nutrition5k.a_validation import load_cohort_and_training_features
from nutrition5k.ingredient_head_comparison import load_shared_probabilities, metric_row
from nutrition5k.project_paths import ProjectPaths, sha256_file, write_json


def main():
    paths = ProjectPaths()
    torch.set_num_threads(2)
    dest = paths.root / "result/ingredient_head_comparison"
    summary = json.loads((dest / "summary.json").read_text("utf-8"))
    cohort_path = paths.root / "docs/provenance/week1/cohort.csv"
    cohort, x, y, _ = load_cohort_and_training_features(paths, cohort_path)
    metrics = pd.read_csv(dest / "fold_metrics.csv")
    ids = cohort.dish_id.to_numpy(dtype=str)
    folds = cohort.validation_fold.to_numpy(dtype=int)
    checks = []
    with np.load(paths.local / "ingredient_head_comparison/oof.npz", allow_pickle=False) as saved:
        assert sha256_file(paths.local / "ingredient_head_comparison/oof.npz") == summary["output_sha256"]
        np.testing.assert_array_equal(saved["dish_ids"], ids)
        np.testing.assert_array_equal(saved["validation_fold"], folds)
        seeds = saved["seeds"].tolist()
        for outer in range(5):
            fit, val = np.flatnonzero(folds != outer), np.flatnonzero(folds == outer)
            _, p, _ = load_shared_probabilities(paths, cohort, saved["ingredient_ids"], outer, summary["input_sha256"])
            for si, seed in enumerate(seeds):
                run = next(a for a in summary["runs"] if a["outer_fold"] == outer and a["seed"] == seed)
                source = paths.root / run["model"]
                assert sha256_file(source) == run["model_sha256"]
                bundle = joblib.load(source)
                np.testing.assert_array_equal(bundle["fit_dish_ids"], ids[fit])
                np.testing.assert_array_equal(bundle["validation_dish_ids"], ids[val])
                model = bundle["model"]
                assert model.image_scaler.n_samples_seen_ == len(fit)
                np.testing.assert_allclose(model.image_scaler.mean_, x[fit].mean(axis=0))
                mass, shares, prediction = model.predict(x[val], p)
                np.testing.assert_allclose(prediction, saved["nn_ingredient"][si, val], rtol=1e-10, atol=1e-10)
                np.testing.assert_allclose(mass, saved["nn_ingredient_mass"][si, val])
                np.testing.assert_allclose(shares, saved["nn_ingredient_shares"][si, val])
                np.testing.assert_allclose(shares.sum(axis=1), 1, atol=1e-12, rtol=0)
                np.testing.assert_array_equal(shares[:, model.prior == 0], 0)
                np.testing.assert_allclose((shares * mass[:, None]).sum(axis=1), mass, atol=1e-9, rtol=0)
                expected = metric_row(prediction, y[val], y[fit])
                row = metrics.loc[(metrics.model == "nn_ingredient") & (metrics.outer_fold == outer) & (metrics.seed == seed)].iloc[0]
                for key, value in expected.items():
                    np.testing.assert_allclose(row[key], value, rtol=1e-10, atol=1e-10)
                checks.append({"outer_fold": outer, "seed": seed, "model_reloaded": True, "predictions_and_metrics_recomputed": True})
        # The new fixed Ridge chain must reproduce the earlier fixed chain, rather than
        # silently compare against the unrelated tuned/calibrated/augmented variants.
        with np.load(paths.features / "ingredient_proportion/oof.npz", allow_pickle=False) as previous:
            np.testing.assert_array_equal(previous["dish_ids"], ids)
            np.testing.assert_allclose(saved["ridge_ingredient_shares"][0], previous["proportion_chain_features_shares"], atol=1e-10, rtol=1e-10)
            np.testing.assert_allclose(saved["ridge_ingredient_mass"][0], previous["predicted_total_mass_g"], atol=1e-9, rtol=1e-10)
    write_json(dest / "verification.json", {"new_models_verified": len(checks), "checks": checks,
        "fixed_ridge_chain_reproduces_previous": True, "official_test_features_loaded": False})
    print(f"Verified {len(checks)} reloaded models, OOF metrics and fixed Ridge reproduction")


if __name__ == "__main__":
    main()
