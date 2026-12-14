"""Controlled Logistic + Ridge/NN ingredient-chain comparison, train split only.

The classifier and its cross-fitted probabilities are shared. Only the total-mass
and ingredient-share regressors change family. Fixed settings are declared before
fitting; validation monitoring never selects an epoch or a configuration.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import torch
from torch import nn
from threadpoolctl import threadpool_limits

from .a_validation import _fit_predict, load_cohort_and_training_features
from .head_comparison import NNConfig, make_network
from .ingredient_mass import load_training_mass
from .ingredient_presence import load_presence_fold
from .ingredient_proportion import IngredientProportionModel, allocate_mass, shares_from_mass
from .project_paths import ProjectPaths, sha256_file, write_json

NUTRIENTS = ("calories", "fat_g", "carb_g", "protein_g")
CONFIG = NNConfig(hidden_dim=256, second_hidden_dim=64, dropout=.2,
                  weight_decay=.01, max_epochs=100)


def design(features, probabilities):
    x, p = np.asarray(features, float), np.asarray(probabilities, float)
    if (x.ndim != 2 or p.ndim != 2 or not len(x) or len(x) != len(p)
            or not x.shape[1] or not p.shape[1] or not np.isfinite(x).all()
            or not np.isfinite(p).all() or (p < 0).any() or (p > 1).any()):
        raise ValueError("Expected aligned finite features and ingredient probabilities in [0,1]")
    return x, np.column_stack((x, p))


def decode(raw_mass, raw_share, mass_mean, mass_scale, share_mean, share_scale, prior):
    """Differentiable counterpart of the Ridge nonnegative/unit-sum constraints."""
    mass = torch.relu(raw_mass * mass_scale + mass_mean)
    scores = torch.relu(raw_share * share_scale + share_mean) * (prior > 0)
    total = scores.sum(dim=1, keepdim=True)
    share = torch.where(total > 1e-12, scores / total.clamp_min(1e-12),
                        prior.expand_as(scores))
    return mass, share


class IngredientHeads(nn.Module):
    def __init__(self, feature_dim, ingredient_count, config):
        super().__init__()
        args = (config.hidden_dim, config.second_hidden_dim, config.dropout)
        self.mass = make_network(feature_dim, 1, *args)
        self.shares = make_network(feature_dim + ingredient_count, ingredient_count, *args)

    def forward(self, image_features, share_features):
        return self.mass(image_features), self.shares(share_features)


@dataclass
class FittedIngredientNN:
    network: IngredientHeads
    image_scaler: StandardScaler
    share_input_scaler: StandardScaler
    mass_scaler: StandardScaler
    share_target_scaler: StandardScaler
    prior: np.ndarray
    nutrient_table: np.ndarray
    config: NNConfig
    seed: int
    epochs: int

    def tensors(self):
        return tuple(torch.tensor(a, dtype=torch.float32) for a in
                     (self.mass_scaler.mean_, self.mass_scaler.scale_,
                      self.share_target_scaler.mean_, self.share_target_scaler.scale_, self.prior))

    def predict(self, features, probabilities):
        x, joined = design(features, probabilities)
        a = torch.tensor(self.image_scaler.transform(x), dtype=torch.float32)
        b = torch.tensor(self.share_input_scaler.transform(joined), dtype=torch.float32)
        self.network.eval()
        with torch.inference_mode():
            mass, shares = decode(*self.network(a, b), *self.tensors())
        mass, shares = mass.numpy().astype(float).ravel(), shares.numpy().astype(float)
        # float64 renormalization makes allocation obey the same exact constraint as Ridge.
        shares /= shares.sum(axis=1, keepdims=True)
        nutrient = allocate_mass(shares, mass) @ self.nutrient_table
        return mass, shares, nutrient


def metric_row(prediction, targets, training_targets):
    actual = np.asarray(targets)[:, [0, 2, 3, 4]]
    pred = np.asarray(prediction, float)
    if pred.shape != actual.shape or not np.isfinite(pred).all() or (pred < 0).any():
        raise ValueError("Invalid nutrient predictions")
    scale = np.asarray(training_targets)[:, [0, 2, 3, 4]].std(axis=0)
    scale = np.where(scale > 0, scale, 1.)
    error = pred - actual
    return {"S": float(np.mean(np.abs(error) / scale)),
            **{f"{name}_{key}": float(value) for j, name in enumerate(NUTRIENTS)
               for key, value in (("mae", np.abs(error[:, j]).mean()),
                                  ("rmse", np.sqrt(np.mean(error[:, j]**2))))}}


def fit_ingredient_nn(x, probabilities, masses, targets, nutrient_table, *,
                      config=CONFIG, seed=42, epochs=100, validation=None):
    """All scalers/priors use training rows; optional validation is monitoring only."""
    x, joined = design(x, probabilities)
    fractions = shares_from_mass(masses)
    targets, table = np.asarray(targets, float), np.asarray(nutrient_table, float)
    if (epochs < 1 or fractions.shape != np.shape(probabilities)
            or targets.shape != (len(x), 5) or not np.isfinite(targets).all()
            or (targets < 0).any() or (targets[:, 1] <= 0).any()
            or table.shape != (fractions.shape[1], 4) or not np.isfinite(table).all()
            or (table < 0).any()):
        raise ValueError("Invalid ingredient NN supervision or nutrition table")
    torch.manual_seed(seed)
    model = FittedIngredientNN(
        IngredientHeads(x.shape[1], fractions.shape[1], config),
        StandardScaler().fit(x), StandardScaler().fit(joined),
        StandardScaler().fit(targets[:, [1]]), StandardScaler().fit(fractions),
        fractions.mean(axis=0), table, config, seed, epochs)
    xt = torch.tensor(model.image_scaler.transform(x), dtype=torch.float32)
    pt = torch.tensor(model.share_input_scaler.transform(joined), dtype=torch.float32)
    mass_target = torch.tensor(model.mass_scaler.transform(targets[:, [1]]), dtype=torch.float32)
    share_target = torch.tensor(model.share_target_scaler.transform(fractions), dtype=torch.float32)
    actual = torch.tensor(targets[:, [0, 2, 3, 4]], dtype=torch.float32)
    scale = actual.std(dim=0, correction=0)
    scale = torch.where(scale > 0, scale, torch.ones_like(scale))
    table_tensor = torch.tensor(table, dtype=torch.float32)
    constants = model.tensors()
    seen = constants[-1] > 0
    optimizer = torch.optim.Adam(model.network.parameters(), lr=config.learning_rate,
                                 weight_decay=config.weight_decay)
    generator = torch.Generator().manual_seed(seed + 1)
    history = []

    def record(epoch):
        for split, a, p, truth in [("train", x, probabilities, targets)] + (
                [("validation", *validation)] if validation is not None else []):
            mass, _, prediction = model.predict(a, p)
            history.append({"epoch": epoch, "split": split,
                            "mass_mae_g": float(np.abs(mass - truth[:, 1]).mean()),
                            **metric_row(prediction, truth, targets)})

    record(0)
    for epoch in range(1, epochs + 1):
        model.network.train()
        order = torch.randperm(len(x), generator=generator)
        for start in range(0, len(x), config.batch_size):
            index = order[start:start + config.batch_size]
            optimizer.zero_grad(set_to_none=True)
            raw_mass, raw_share = model.network(xt[index], pt[index])
            mass, share = decode(raw_mass, raw_share, *constants)
            nutrition = mass * (share @ table_tensor)
            # Equal weight to the two supervised stages, then the same lambda=1 final MAE.
            loss = (.5 * nn.functional.mse_loss(raw_mass, mass_target[index])
                    + .5 * nn.functional.mse_loss(raw_share[:, seen], share_target[index][:, seen])
                    + torch.mean(torch.abs(nutrition - actual[index]) / scale))
            if not torch.isfinite(loss):
                raise ValueError("Nonfinite ingredient NN loss")
            loss.backward()
            optimizer.step()
        if epoch % 5 == 0 or epoch == epochs:
            record(epoch)
    return model, pd.DataFrame(history)


def load_shared_probabilities(paths, cohort, ingredients, outer, hashes):
    """Reject stale, misaligned or non-grouped probability caches before either fit."""
    report = json.loads((paths.root / "result/ingredient_proportion/summary.json").read_text("utf-8"))
    if report["input_sha256"] != hashes or report["classifier_C"] != 1.:
        raise ValueError("Shared ingredient probability cache has stale inputs/settings")
    val_p, outer_audit = load_presence_fold(paths, cohort, ingredients, outer,
                                           c=1., max_iter=2000, hashes=hashes)
    audit = report["outer_folds"][outer]
    source = paths.root / audit["inner_cache"]
    if audit["outer_fold"] != outer or sha256_file(source) != audit["inner_cache_sha256"]:
        raise ValueError("Inner probability cache hash/fold mismatch")
    fit = cohort.loc[cohort.validation_fold != outer]
    with np.load(source, allow_pickle=False) as saved:
        p = saved["probabilities"].astype(float)
        assignment = saved["inner_fold"]
        if (saved["dish_ids"].tolist() != fit.dish_id.tolist()
                or saved["group_ids"].tolist() != fit.group_id.tolist()
                or saved["ingredient_ids"].tolist() != ingredients.tolist()
                or saved["outer_validation_fold"].item() != outer
                or assignment.shape != (len(fit),) or set(assignment) != set(range(4))):
            raise ValueError("Inner probability cache IDs, groups or fold membership differ")
    if fit.assign(inner=assignment).groupby("group_id").inner.nunique().max() != 1:
        raise ValueError("Inner probability cache splits a group")
    if p.shape != (len(fit), len(ingredients)) or not np.isfinite(p).all() or (p < 0).any() or (p > 1).any():
        raise ValueError("Invalid shared cross-fitted probabilities")
    return p, val_p, {"inner_cache_sha256": sha256_file(source),
                       "outer_probability_sha256": outer_audit["sha256"]["probabilities"]}


def load_reference_nn(paths, ids_fit, ids_val, outer, seed, kind, plan):
    source_plan = paths.root / "result/nn_augmentation/plan.json"
    previous = json.loads(source_plan.read_text("utf-8"))
    if (previous["input_hashes"] != {"cohort": plan["input_sha256"]["cohort"],
                                    "features": plan["input_sha256"]["training_features"]}
            or previous["config"] != plan["config"] or previous["fixed_epochs"] != plan["epochs"]
            or previous["loss_weight"] != 1. or seed not in previous["seeds"]):
        raise ValueError("Reference NN configuration/data differ from the controlled comparison")
    run = paths.local / "nn_augmentation/runs" / f"{kind}_fold{outer}_seed{seed}_original"
    audit = json.loads((run / "audit.json").read_text("utf-8"))
    source = run / "predictions.npz"
    if (audit["plan_sha256"] != sha256_file(source_plan)
            or audit["prediction_sha256"] != sha256_file(source)
            or audit["kind"] != kind or audit["outer_fold"] != outer
            or audit["seed"] != seed or audit["condition"] != "original"):
        raise ValueError("Reference NN audit/hash mismatch")
    with np.load(source, allow_pickle=False) as saved:
        if saved["fit_dish_ids"].tolist() != ids_fit.tolist() or saved["validation_dish_ids"].tolist() != ids_val.tolist():
            raise ValueError("Reference NN train/validation IDs differ")
        prediction = saved[f"epoch_{plan['epochs']}_validation_prediction"].copy()
    return prediction, {"path": str(source.relative_to(paths.root).as_posix()),
                         "sha256": sha256_file(source)}


def run_comparison(paths=None, *, seeds=(42, 43, 44), epochs=100, cpu_threads=2):
    paths = paths or ProjectPaths()
    if not seeds or len(set(seeds)) != len(seeds) or epochs != 100 or cpu_threads < 1:
        raise ValueError("Use distinct seeds, the fixed 100-epoch reference budget and positive threads")
    cohort_path = paths.root / "docs/provenance/week1/cohort.csv"
    cohort, x, y, feature_source = load_cohort_and_training_features(paths, cohort_path)
    ids, folds, groups = (cohort[c].to_numpy(dtype=t) for c, t in
                         (("dish_id", str), ("validation_fold", int), ("group_id", str)))
    masses, _, ingredients = load_training_mass(paths.processed / "supervision.npz", ids)
    vocab_path = paths.processed / "ingredient_vocabulary.json"
    vocab = json.loads(vocab_path.read_text("utf-8"))
    if [item["ingredient_id"] for item in vocab] != ingredients.tolist():
        raise ValueError("Nutrition table ingredient order differs")
    table = np.asarray([item["nutrition_per_g"] for item in vocab], float)
    if table.shape != (len(ingredients), 4) or not np.isfinite(table).all() or (table < 0).any():
        raise ValueError("Invalid ingredient nutrition dictionary")
    hashes = {"cohort": sha256_file(cohort_path), "training_features": sha256_file(feature_source),
              "supervision": sha256_file(paths.processed / "supervision.npz"), "vocabulary": sha256_file(vocab_path)}
    destination = paths.root / "result/ingredient_head_comparison"
    plan = {"scope": "Exploratory fixed-setting train-only comparison after prior test inspection",
            "config": asdict(CONFIG), "epochs": epochs, "seeds": list(seeds), "folds": 5,
            "new_nn_fits": 5 * len(seeds), "ridge_alpha": 1000., "classifier_C": 1.,
            "classifier": "Shared Logistic; four-fold cross-fit probabilities for training; outer-training-only classifier for validation",
            "nn_heads": {"mass": "512 -> 256 -> 64 -> 1", "shares": "1067 -> 256 -> 64 -> 555"},
            "nn_loss": "0.5 mass standardized MSE + 0.5 seen-ingredient share standardized MSE + 1.0 final nutrient standardized MAE",
            "ridge_loss": "Standard Ridge squared error + L2; unchanged",
            "constraints": "Both families clip shares/mass to nonnegative, zero unseen ingredients and normalize shares; no probability gate or top-k",
            "selection": "No hyperparameter search or early stopping; transfer existing direct/decomposed NN settings; use epoch 100 regardless of curves",
            "primary_metric": "S: four nutrient MAE divided by outer-training nutrient SD, averaged over nutrients then equally over five folds and seeds",
            "reference": "Recompute fixed-alpha direct/decomposed Ridge; reuse verified original-only 100-epoch direct/decomposed NN predictions",
            "augmentation": False, "official_test_features_loaded": False,
            "input_sha256": hashes, "source_sha256": sha256_file(Path(__file__)),
            "shared_probability_report_sha256": sha256_file(paths.root / "result/ingredient_proportion/summary.json"),
            "stopping_rule": "Finish this fixed plan; do not change settings in response to outer validation"}
    plan_path = destination / "plan.json"
    if plan_path.exists():
        old = json.loads(plan_path.read_text("utf-8"))
        if {k: v for k, v in old.items() if k != "created_at_utc"} != plan:
            raise ValueError("Incompatible existing ingredient-head experiment plan")
        plan = old
    else:
        plan["created_at_utc"] = datetime.now(timezone.utc).isoformat()
        write_json(plan_path, plan)
    torch.set_num_threads(cpu_threads)
    torch.use_deterministic_algorithms(True)
    started = time.perf_counter()
    metrics, histories, audits = [], [], []
    predictions = {name: np.full((len(seeds), len(ids), 4), np.nan) for name in
                   ("ridge_direct", "ridge_density_mass", "ridge_ingredient", "nn_direct", "nn_density_mass", "nn_ingredient")}
    chain_mass = {name: np.full((len(seeds), len(ids)), np.nan) for name in ("ridge_ingredient", "nn_ingredient")}
    chain_shares = {name: np.full((len(seeds), len(ids), len(ingredients)), np.nan) for name in chain_mass}
    with threadpool_limits(limits=cpu_threads):
        for outer in range(5):
            fit, val = np.flatnonzero(folds != outer), np.flatnonzero(folds == outer)
            if set(groups[fit]) & set(groups[val]):
                raise ValueError("Outer group overlap")
            train_p, val_p, probability_audit = load_shared_probabilities(paths, cohort, ingredients, outer, hashes)
            mass_model = make_pipeline(StandardScaler(), Ridge(alpha=1000.)).fit(x[fit], y[fit, 1])
            mass = np.maximum(mass_model.predict(x[val]), 0.)
            share_model = IngredientProportionModel(1000., True, False).fit(x[fit], masses[fit], train_p)
            shares = share_model.predict(x[val], val_p)
            predictions["ridge_ingredient"][:, val] = allocate_mass(shares, mass) @ table
            chain_mass["ridge_ingredient"][:, val] = mass
            chain_shares["ridge_ingredient"][:, val] = shares
            for kind in ("direct", "density_mass"):
                predictions[f"ridge_{kind}"][:, val] = _fit_predict(kind, x[fit], y[fit], x[val], 1000.)
            for si, seed in enumerate(seeds):
                run = paths.local / "ingredient_head_comparison" / f"fold{outer}_seed{seed}"
                run.mkdir(parents=True, exist_ok=True)
                model_path, audit_path = run / "model.joblib", run / "audit.json"
                if audit_path.exists():
                    audit = json.loads(audit_path.read_text("utf-8"))
                    if audit["plan_sha256"] != sha256_file(plan_path) or audit["model_sha256"] != sha256_file(model_path):
                        raise ValueError("Cached ingredient NN model/plan hash mismatch")
                    bundle = joblib.load(model_path)
                    if bundle["fit_dish_ids"].tolist() != ids[fit].tolist() or bundle["validation_dish_ids"].tolist() != ids[val].tolist():
                        raise ValueError("Cached ingredient NN fold membership differs")
                    model = bundle["model"]
                    history = pd.read_csv(run / "history.csv")
                else:
                    tick = time.perf_counter()
                    model, history = fit_ingredient_nn(x[fit], train_p, masses[fit], y[fit], table,
                        seed=seed + 100 * outer, epochs=epochs, validation=(x[val], val_p, y[val]))
                    joblib.dump({"model": model, "fit_dish_ids": ids[fit], "validation_dish_ids": ids[val],
                                 "ingredient_ids": ingredients}, model_path)
                    history.to_csv(run / "history.csv", index=False)
                    audit = {"outer_fold": outer, "seed": seed, "initialization_seed": seed + 100 * outer,
                             "fit_count": len(fit), "validation_count": len(val), "group_overlap_count": 0,
                             "training_group_count": len(set(groups[fit])), "validation_group_count": len(set(groups[val])),
                             "plan_sha256": sha256_file(plan_path), "model_sha256": sha256_file(model_path),
                             "model": str(model_path.relative_to(paths.root).as_posix()),
                             "runtime_seconds": time.perf_counter() - tick, **probability_audit}
                    write_json(audit_path, audit)
                mass, shares, pred = model.predict(x[val], val_p)
                predictions["nn_ingredient"][si, val] = pred
                chain_mass["nn_ingredient"][si, val], chain_shares["nn_ingredient"][si, val] = mass, shares
                refs = {}
                for kind in ("direct", "density_mass"):
                    reference, refs[kind] = load_reference_nn(paths, ids[fit], ids[val], outer, seed, kind, plan)
                    predictions[f"nn_{kind}"][si, val] = reference
                audits.append({**audit, "reference_predictions": refs})
                histories.append(history.assign(outer_fold=outer, seed=seed))
                for name, values in predictions.items():
                    metrics.append({"model": name, "outer_fold": outer, "seed": seed,
                                    "n_dishes": len(val), **metric_row(values[si, val], y[val], y[fit])})
                print(f"ingredient NN fold={outer} seed={seed}: S={metrics[-1]['S']:.4f}; "
                      f"calorie RMSE={metrics[-1]['calories_rmse']:.2f}", flush=True)
                write_json(destination / "progress.json", {"completed_nn_fits": len(audits), "planned_nn_fits": 5 * len(seeds)})
    if any(not np.isfinite(v).all() for v in predictions.values()):
        raise ValueError("Incomplete six-model OOF predictions")
    output = paths.local / "ingredient_head_comparison/oof.npz"
    np.savez_compressed(output, dish_ids=ids, validation_fold=folds, ingredient_ids=ingredients,
                         seeds=seeds, **predictions,
                         **{k + "_mass": v for k, v in chain_mass.items()},
                         **{k + "_shares": v for k, v in chain_shares.items()})
    metric_frame = pd.DataFrame(metrics)
    metric_frame.to_csv(destination / "fold_metrics.csv", index=False)
    pd.concat(histories, ignore_index=True).to_csv(destination / "learning_curves.csv", index=False)
    values = ["S"] + [f"{name}_{key}" for name in NUTRIENTS for key in ("mae", "rmse")]
    summary = []
    for name in predictions:
        # Match previous pooled OOF reporting: one metric per seed, then mean seeds.
        pooled = []
        for si in range(len(seeds)):
            err = predictions[name][si] - y[:, [0, 2, 3, 4]]
            pooled.append({f"{n}_{k}": float(v) for j, n in enumerate(NUTRIENTS)
                           for k, v in (("mae", np.abs(err[:, j]).mean()), ("rmse", np.sqrt(np.mean(err[:, j]**2))))})
        summary.append({"model": name, "mean_fold_S": float(metric_frame.loc[metric_frame.model == name, "S"].mean()),
                        "pooled_oof": {k: float(np.mean([row[k] for row in pooled])) for k in pooled[0]},
                        "mean_fold_metrics": {k: float(metric_frame.loc[metric_frame.model == name, k].mean()) for k in values}})
    report = {**plan, "completed_nn_fits": len(audits), "n_dishes": len(ids), "n_ingredients": len(ingredients),
              "metrics": summary, "runs": audits, "runtime_seconds": time.perf_counter() - started,
              "output_sha256": sha256_file(output),
              "mass_allocation_max_error_g": {name: float(np.max(np.abs(chain_shares[name].sum(axis=2) * chain_mass[name] - chain_mass[name]))) for name in chain_mass},
              "limitations": ["Classifier remains Logistic in both chains; this is a regression-head family comparison, not an entirely neural classifier/chain.",
                              "Fixed transferred NN settings, not an equally exhaustive best-model search; stage labels, losses and parameter counts differ across paths.",
                              "Existing training data and original test were used in earlier development; these OOF results are exploratory, not a new independent test.",
                              "Seeds are not independent data replications. No test set loaded, no best epoch selection, no new significant-result claim."]}
    write_json(destination / "summary.json", report)
    return report
