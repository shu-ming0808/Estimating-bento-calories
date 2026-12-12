"""Fixed-budget, training-only rotation/reflection learning curves for two NN heads."""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import math
from pathlib import Path
import time

import joblib
import numpy as np
import pandas as pd
from PIL import Image
from sklearn.preprocessing import StandardScaler
import torch
from threadpoolctl import threadpool_limits
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms
from torchvision.models import resnet18

from .a_validation import load_cohort_and_training_features
from .head_comparison import FittedNN, NNConfig, make_network, nutrition_from_outputs, regression_targets
from .loss_alignment import alignment_loss
from .project_paths import ProjectPaths, read_config, sha256_file, write_json

CONFIG = NNConfig(hidden_dim=256, second_hidden_dim=64, dropout=.2, weight_decay=.01,
                  max_epochs=100)
VIEWS = ("original", "rotate_90", "reflect_horizontal")
NUTRIENTS = ("calories", "fat_g", "carb_g", "protein_g")


class TrainingViews(Dataset):
    def __init__(self, image_paths, view, mean, std):
        self.paths, self.view = image_paths, view
        self.transform = transforms.Compose([transforms.ToTensor(), transforms.Normalize(mean, std)])

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, index):
        with Image.open(self.paths[index]) as image:
            rgb = image.convert("RGB")
            if rgb.size != (224, 224):
                raise ValueError("Expected the existing padded 224x224 images")
            if self.view == "rotate_90":
                rgb = rgb.transpose(Image.Transpose.ROTATE_90)
            elif self.view == "reflect_horizontal":
                rgb = rgb.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            return self.transform(rgb)


def prepare_training_views(paths, cohort, original, feature_source, *, cpu_threads=2):
    """Validate every source image and cache only training views with provenance."""
    manifest_path = paths.processed / "manifest.csv"
    manifest = pd.read_csv(manifest_path, dtype={"dish_id": str}).set_index("dish_id", verify_integrity=True)
    ids = cohort.dish_id.to_numpy(dtype=str)
    rows = manifest.loc[ids]
    if not rows.split.eq("train").all():
        raise ValueError("A non-training image entered the view cache")
    image_paths = [(paths.root / p).resolve(strict=True) for p in rows.image_path]
    for path, expected in zip(image_paths, rows.image_sha256):
        if not path.is_relative_to(paths.root.resolve()) or sha256_file(path) != expected:
            raise ValueError(f"Image path/hash mismatch: {path}")
    config = read_config(root=paths.root)
    weights_path = paths.local / "torch/hub/checkpoints/resnet18-f37072fd.pth"
    hashes = {"manifest": sha256_file(manifest_path), "original_features": sha256_file(feature_source),
              "weights": sha256_file(weights_path),
              "configuration": sha256_file(paths.root / "configs/preprocessing.json")}
    signature = hashlib.sha256(json.dumps({"ids": ids.tolist(), "hashes": hashes, "views": VIEWS},
                                          sort_keys=True).encode()).hexdigest()
    cache = paths.local / "nn_augmentation/train_views.npz"
    if cache.is_file():
        with np.load(cache, allow_pickle=False) as saved:
            if saved["signature"].item() != signature or saved["dish_ids"].tolist() != ids.tolist():
                raise ValueError("Stale training view cache; preserve it and use a fresh experiment directory")
            views = {view: saved[view].astype(np.float64) for view in VIEWS[1:]}
        for values in views.values():
            if values.shape != original.shape or not np.isfinite(values).all():
                raise ValueError("Invalid cached feature matrix")
        return {"original": original, **views}, {"input_hashes": hashes, "cache_sha256": sha256_file(cache),
                                                 "cache_reused": True, "new_extraction_seconds": 0.0}
    started = time.perf_counter()
    torch.set_num_threads(cpu_threads)
    model = resnet18(weights=None)
    model.load_state_dict(torch.load(weights_path, map_location="cpu", weights_only=True))
    model.fc = torch.nn.Identity()
    model.requires_grad_(False)
    model.eval()
    checks = np.linspace(0, len(ids)-1, min(8, len(ids)), dtype=int)
    dataset = TrainingViews([image_paths[i] for i in checks], "original", config["mean"], config["std"])
    with torch.inference_mode():
        encoded = model(torch.stack([dataset[i] for i in range(len(dataset))])).numpy()
    if not np.allclose(encoded, original[checks], rtol=1e-5, atol=1e-4):
        raise ValueError("Current image encoder does not reproduce original frozen features")
    views = {}
    for view in VIEWS[1:]:
        dataset = TrainingViews(image_paths, view, config["mean"], config["std"])
        batches = DataLoader(dataset, batch_size=32, shuffle=False, num_workers=0)
        chunks = []
        with torch.inference_mode():
            for batch in batches:
                chunks.append(model(batch).numpy())
        values = np.concatenate(chunks).astype(np.float32)
        if values.shape != original.shape or not np.isfinite(values).all():
            raise ValueError("Invalid transformed features")
        views[view] = values
        print(f"extracted train {view}: {values.shape}", flush=True)
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache, dish_ids=ids, signature=np.asarray(signature), **views)
    audit = {"input_hashes": hashes, "cache_sha256": sha256_file(cache), "cache_reused": False,
             "new_extraction_seconds": time.perf_counter()-started,
             "original_feature_checks": checks.tolist(), "all_training_image_hashes_verified": len(ids)}
    write_json(cache.with_suffix(".json"), audit)
    return {"original": original, **{k: v.astype(float) for k, v in views.items()}}, audit


def training_rows(views, targets, groups, folds, outer, augmented):
    """Split ORIGINAL dishes first, then expand only their fit-side views."""
    fit, val = np.flatnonzero(folds != outer), np.flatnonzero(folds == outer)
    if not len(fit) or not len(val) or set(groups[fit]) & set(groups[val]):
        raise ValueError("Invalid or overlapping outer groups")
    selected = VIEWS if augmented else VIEWS[:1]
    return (fit, val, np.concatenate([views[view][fit] for view in selected]),
            np.tile(targets[fit], (len(selected), 1)), np.tile(fit, len(selected)))


def train_curves(kind, x_original, y_original, x_fit, y_fit, x_val, y_val, *,
                 config=CONFIG, seed=42, epochs=100, weight=1.0, checkpoints=(20, 100)):
    """Both scalers use original FIT dishes; validation affects monitoring only."""
    x_original, y_original, x_fit, y_fit, x_val, y_val = [np.asarray(a, float)
        for a in (x_original, y_original, x_fit, y_fit, x_val, y_val)]
    if (epochs < 1 or any(e < 1 or e > epochs for e in checkpoints)
            or any(a.ndim != 2 or not len(a) or not np.isfinite(a).all()
                   for a in (x_original, y_original, x_fit, y_fit, x_val, y_val))
            or len(x_original) != len(y_original) or len(x_fit) != len(y_fit)
            or len(x_val) != len(y_val) or x_original.shape[1] != x_fit.shape[1]
            or x_val.shape[1] != x_original.shape[1]):
        raise ValueError("Invalid fixed-budget curve inputs")
    target = regression_targets(kind, y_original)
    scaler = StandardScaler().fit(x_original)
    target_scaler = StandardScaler().fit(target)
    xt = torch.tensor(scaler.transform(x_fit), dtype=torch.float32)
    yt = torch.tensor(target_scaler.transform(regression_targets(kind, y_fit)), dtype=torch.float32)
    nutrient_truth = torch.tensor(y_fit[:, [0, 2, 3, 4]], dtype=torch.float32)
    target_mean, target_scale = [torch.tensor(a, dtype=torch.float32)
                                 for a in (target_scaler.mean_, target_scaler.scale_)]
    scale = y_original[:, [0, 2, 3, 4]].std(axis=0)
    scale = np.where(scale > 0, scale, 1.)
    nutrient_scale = torch.tensor(scale, dtype=torch.float32)
    evaluation = [("train", torch.tensor(scaler.transform(x_original), dtype=torch.float32), y_original),
                  ("validation", torch.tensor(scaler.transform(x_val), dtype=torch.float32), y_val)]
    torch.manual_seed(seed)
    model = make_network(x_fit.shape[1], target.shape[1], config.hidden_dim, config.second_hidden_dim, config.dropout)
    optimizer = torch.optim.Adam(model.parameters(), lr=config.learning_rate, weight_decay=config.weight_decay)
    generator = torch.Generator().manual_seed(seed+1)
    fitted = FittedNN(kind, scaler, target_scaler, config, seed, model, epochs, epochs, None)
    baseline_steps = math.ceil(len(x_original)/config.batch_size)
    matched_budget = baseline_steps*epochs
    monitor_steps = {baseline_steps*e for e in (5, 10, 20, 50, 75, epochs) if e <= epochs}
    history, predictions, states = [], {}, {}
    updates, samples_seen, optimization_seconds = 0, 0, 0.0
    started = time.perf_counter()

    def record(epoch, epoch_end):
        wall_seconds = 0.0 if updates == 0 else time.perf_counter()-started
        model.eval()
        current = {}
        with torch.inference_mode():
            for split, features, truth in evaluation:
                raw = target_scaler.inverse_transform(model(features).numpy().copy()).astype(float)
                pred = nutrition_from_outputs(kind, raw)
                error = pred-truth[:, [0, 2, 3, 4]]
                if not np.isfinite(error).all():
                    raise ValueError("Nonfinite curve predictions")
                row = {"epoch": epoch, "epoch_end": epoch_end, "updates": updates,
                       "samples_seen": samples_seen, "optimization_seconds": optimization_seconds,
                       "wall_seconds": wall_seconds, "evaluation_split": split, "n_dishes": len(truth),
                       "standardized_nutrient_mae": float(np.mean(np.abs(error)/scale))}
                row.update({f"{name}_mae": float(np.abs(error[:, j]).mean()) for j, name in enumerate(NUTRIENTS)})
                row.update({f"{name}_rmse": float(np.sqrt(np.mean(error[:, j]**2))) for j, name in enumerate(NUTRIENTS)})
                history.append(row)
                current[split] = {"prediction": pred, "raw": raw}
        names = ([f"epoch_{int(epoch)}"] if epoch_end and epoch in checkpoints else [])
        if updates == matched_budget:
            names.append("matched_updates")
            states["matched_updates"] = {k: v.detach().clone() for k, v in model.state_dict().items()}
        for name in names:
            predictions[name] = current

    record(0, True)
    for epoch in range(1, epochs+1):
        tick = time.perf_counter()
        order = torch.randperm(len(xt), generator=generator)
        optimization_seconds += time.perf_counter()-tick
        for start in range(0, len(xt), config.batch_size):
            tick = time.perf_counter()
            model.train()
            index = order[start:start+config.batch_size]
            optimizer.zero_grad(set_to_none=True)
            loss = alignment_loss(model(xt[index]), yt[index], nutrient_truth[index],
                                  target_mean, target_scale, nutrient_scale, weight, kind)
            if not torch.isfinite(loss):
                raise ValueError("Nonfinite training loss")
            loss.backward()
            optimizer.step()
            updates += 1
            samples_seen += len(index)
            optimization_seconds += time.perf_counter()-tick
            epoch_end = start+config.batch_size >= len(xt)
            if epoch_end or updates in monitor_steps:
                progress = epoch if epoch_end else epoch-1+min(start+config.batch_size, len(xt))/len(xt)
                record(progress, epoch_end)
    model.eval()
    return fitted, pd.DataFrame(history), predictions, states


def run_study(paths=None, *, epochs=100, seeds=(42, 43, 44), cpu_threads=2):
    paths = paths or ProjectPaths()
    destination = paths.root / "result/nn_augmentation"
    cohort_path = paths.root / "docs/provenance/week1/cohort.csv"
    cohort, x, y, feature_source = load_cohort_and_training_features(paths, cohort_path)
    ids, folds, groups = (cohort[c].to_numpy(dtype=t) for c, t in
                           (("dish_id", str), ("validation_fold", int), ("group_id", str)))
    plan = {"scope": "Exploratory training-only fixed-budget augmentation study after prior test inspection",
            "config": asdict(CONFIG), "fixed_epochs": epochs, "seeds": list(seeds), "loss_weight": 1.0,
            "loss": "Standardized output MSE + final four-nutrient standardized MAE; same within architecture",
            "kinds": ["direct", "density_mass"], "conditions": ["original", "rotation_reflection"],
            "training_views": list(VIEWS), "validation_views": ["original"], "test_time_averaging": False,
            "folds": 5, "fit_count": 2*2*5*len(seeds), "cpu_threads": cpu_threads,
            "checkpoints": [20, epochs] if epochs >= 20 else [epochs],
            "primary_metric": "four-nutrient standardized MAE", "secondary_metric": "calorie RMSE in kcal",
            "scalers": "Both input/target scalers fit original outer-training dishes only and shared across conditions",
            "monitoring": "Original-view train and validation, eval mode, no L2 penalty; no early stopping or best-point selection",
            "matched_updates": "epochs * ceil(original fit dishes / batch size); save exact snapshot in both conditions",
            "time_axes": "Optimization seconds exclude scoring and feature extraction; wall seconds include monitoring",
            "order": "Alternate condition order by fold and seed; paired initialization seeds",
            "official_test_features_loaded": False, "date_effects_analyzed": False,
            "input_hashes": {"cohort": sha256_file(cohort_path), "features": sha256_file(feature_source)},
            "source_hashes": {name: sha256_file(Path(__file__).with_name(name))
                              for name in ("nn_augmentation.py", "head_comparison.py", "loss_alignment.py")},
            "stopping_rule": "Complete fixed plan; no extension or parameter changes based on validation curves"}
    plan_path = destination / "plan.json"
    if plan_path.exists():
        existing = json.loads(plan_path.read_text(encoding="utf-8"))
        if {k: v for k, v in existing.items() if k != "created_at_utc"} != plan:
            raise ValueError("An incompatible experiment plan already exists")
        plan = existing
    else:
        plan["created_at_utc"] = datetime.now(timezone.utc).isoformat()
        write_json(plan_path, plan)
    started = time.perf_counter()
    torch.set_num_threads(cpu_threads)
    torch.use_deterministic_algorithms(True)
    views, extraction = prepare_training_views(paths, cohort, x, feature_source, cpu_threads=cpu_threads)
    audits, histories, checkpoint_rows = [], [], []
    with threadpool_limits(limits=cpu_threads):
        warm = make_network(1, 1, 1)
        optimizer = torch.optim.Adam(warm.parameters())
        optimizer.zero_grad(); warm(torch.ones(1, 1)).sum().backward(); optimizer.step()
        for kind in plan["kinds"]:
            for outer in range(5):
                for seed_index, seed in enumerate(seeds):
                    conditions = plan["conditions"][::1 if (outer+seed_index) % 2 == 0 else -1]
                    for condition in conditions:
                        fit, val, xf, yf, expanded = training_rows(views, y, groups, folds, outer,
                                                                 condition != "original")
                        run_dir = paths.local / "nn_augmentation/runs" / f"{kind}_fold{outer}_seed{seed}_{condition}"
                        run_dir.mkdir(parents=True, exist_ok=True)
                        done = run_dir / "audit.json"
                        model_path, prediction_path = run_dir / "model.joblib", run_dir / "predictions.npz"
                        if done.is_file():
                            audit = json.loads(done.read_text(encoding="utf-8"))
                            if audit["plan_sha256"] != sha256_file(plan_path):
                                raise ValueError("Cached run belongs to another plan")
                            history = pd.read_csv(run_dir / "history.csv")
                        else:
                            fitted, history, predictions, states = train_curves(
                                kind, x[fit], y[fit], xf, yf, x[val], y[val],
                                seed=seed+100*outer, epochs=epochs, checkpoints=tuple(plan["checkpoints"]))
                            joblib.dump({"model": fitted, "states": states, "fit_dish_ids": ids[fit],
                                         "validation_dish_ids": ids[val], "expanded_fit_indices": expanded}, model_path)
                            arrays = {f"{checkpoint}_{split}_{field}": values for checkpoint, splits in predictions.items()
                                      for split, fields in splits.items() for field, values in fields.items()}
                            np.savez_compressed(prediction_path, fit_dish_ids=ids[fit], validation_dish_ids=ids[val], **arrays)
                            history.to_csv(run_dir / "history.csv", index=False, float_format="%.10f")
                            audit = {"kind": kind, "outer_fold": outer, "seed": seed, "condition": condition,
                                     "fit_dishes": len(fit), "fit_views": len(xf), "validation_dishes": len(val),
                                     "plan_sha256": sha256_file(plan_path),
                                     "model": model_path.relative_to(paths.root).as_posix(), "model_sha256": sha256_file(model_path),
                                     "predictions": prediction_path.relative_to(paths.root).as_posix(),
                                     "prediction_sha256": sha256_file(prediction_path),
                                     "final_updates": int(history.updates.iloc[-1]),
                                     "matched_updates": math.ceil(len(fit)/CONFIG.batch_size)*epochs,
                                     "optimization_seconds": float(history.optimization_seconds.iloc[-1]),
                                     "wall_seconds": float(history.wall_seconds.iloc[-1])}
                            write_json(done, audit)
                        history = history.assign(kind=kind, outer_fold=outer, seed=seed, condition=condition)
                        histories.append(history)
                        with np.load(prediction_path, allow_pickle=False) as saved:
                            if saved["fit_dish_ids"].tolist() != ids[fit].tolist() or saved["validation_dish_ids"].tolist() != ids[val].tolist():
                                raise ValueError("Run prediction IDs differ")
                            for checkpoint in [f"epoch_{e}" for e in plan["checkpoints"]]+["matched_updates"]:
                                for split, indices in (("train", fit), ("validation", val)):
                                    pred = saved[f"{checkpoint}_{split}_prediction"]
                                    err = pred-y[indices][:, [0, 2, 3, 4]]
                                    scale = y[fit][:, [0, 2, 3, 4]].std(axis=0)
                                    scale = np.where(scale > 0, scale, 1.)
                                    checkpoint_rows.append({"kind": kind, "condition": condition, "outer_fold": outer,
                                        "seed": seed, "checkpoint": checkpoint, "evaluation_split": split,
                                        "n_dishes": len(indices), "standardized_nutrient_mae": float(np.mean(np.abs(err)/scale)),
                                        **{f"{n}_mae": float(np.mean(np.abs(err[:, j]))) for j, n in enumerate(NUTRIENTS)},
                                        **{f"{n}_rmse": float(np.sqrt(np.mean(err[:, j]**2))) for j, n in enumerate(NUTRIENTS)}})
                        audits.append(audit)
                        last = history.loc[history.evaluation_split.eq("validation")].iloc[-1]
                        print(f"{len(audits)}/{plan['fit_count']} {kind} fold={outer} seed={seed} {condition}: "
                              f"S={last.standardized_nutrient_mae:.4f} calorie_RMSE={last.calories_rmse:.2f}", flush=True)
                        pd.concat(histories, ignore_index=True).to_csv(destination / "epoch_metrics.csv", index=False,
                                                                     float_format="%.10f")
                        write_json(paths.local / "nn_augmentation/progress.json", {"completed_fits": len(audits),
                                   "planned_fits": plan["fit_count"], "last": audit})
    pd.DataFrame(checkpoint_rows).to_csv(destination / "checkpoint_metrics.csv", index=False, float_format="%.10f")
    report = {**plan, "completed_fits": len(audits), "curve_rows": sum(len(h) for h in histories),
              "training_dishes": len(ids), "extraction": extraction, "runs": audits,
              "runtime_seconds": time.perf_counter()-started,
              "environment": {p: importlib.metadata.version(p) for p in ("torch", "torchvision", "numpy", "pandas", "scikit-learn")}}
    write_json(destination / "summary.json", report)
    return report
