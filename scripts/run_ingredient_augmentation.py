"""Exploratory rotation/reflection study for the fixed-parameter ingredient chain.

Only training rows and their transformed copies are fitted. Outer validation
and official test labels are never used to fit scalers, classifiers or heads.
The official test comparison is exploratory because that split was inspected
earlier in the project.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time

import joblib
import numpy as np
import pandas as pd
import torch
from PIL import Image
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms
from torchvision.models import ResNet18_Weights, resnet18

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from nutrition5k.a_validation import load_cohort_and_training_features
from nutrition5k.ingredient_mass import cross_fit_presence, load_training_mass
from nutrition5k.ingredient_presence import IngredientPresenceModel
from nutrition5k.ingredient_proportion import IngredientProportionModel
from nutrition5k.project_paths import ProjectPaths, read_config, sha256_file, write_json

ROOT = Path(__file__).resolve().parents[1]
VIEWS = ("original", "rotate_90", "reflect_horizontal")
NAMES = ("calories", "fat_g", "carb_g", "protein_g")
SOURCE_COLUMNS = ("calories", "fat_g", "carb_g", "protein_g")


class ViewDataset(Dataset):
    def __init__(self, source_root, manifest, ids, view, transform):
        indexed = manifest.set_index("dish_id", verify_integrity=True)
        rows = indexed.loc[list(ids)]
        if not rows.split.eq("train").all() and not rows.split.eq("test").all():
            raise ValueError("A view batch must contain exactly one official split")
        self.paths = [source_root / p for p in rows.image_path]
        self.view = view
        self.transform = transform

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, index):
        with Image.open(self.paths[index]) as image:
            rgb = image.convert("RGB")
            if rgb.size != (224, 224):
                raise ValueError(f"Expected 224x224 image: {self.paths[index]}")
            if self.view == "rotate_90":
                rgb = rgb.transpose(Image.Transpose.ROTATE_90)
            elif self.view == "reflect_horizontal":
                rgb = rgb.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            return self.transform(rgb)


def extract_views(source_root, manifest, ids, split_name, model, transform, cache):
    cache.parent.mkdir(parents=True, exist_ok=True)
    if cache.is_file():
        with np.load(cache, allow_pickle=False) as saved:
            if saved["dish_ids"].astype(str).tolist() != list(ids):
                raise ValueError(f"Stale augmentation cache: {cache}")
            arrays = {view: saved[view].astype(np.float64) for view in VIEWS[1:]}
        if any(value.shape != (len(ids), 512) for value in arrays.values()):
            raise ValueError(f"Invalid augmentation cache: {cache}")
        return arrays
    result = {}
    for view in VIEWS[1:]:
        dataset = ViewDataset(source_root, manifest, ids, view, transform)
        loader = DataLoader(dataset, batch_size=32, shuffle=False, num_workers=0)
        chunks = []
        with torch.inference_mode():
            for batch in loader:
                chunks.append(model(batch).numpy().astype(np.float32))
        features = np.concatenate(chunks)
        if features.shape != (len(ids), 512) or not np.isfinite(features).all():
            raise ValueError(f"Invalid {split_name} {view} features")
        result[view] = features
        print(f"extracted {split_name} {view}: {features.shape}", flush=True)
    np.savez_compressed(cache, dish_ids=np.asarray(ids), **result)
    return {key: value.astype(np.float64) for key, value in result.items()}


def make_mass_model(x, y, alpha=1000.0):
    model = make_pipeline(StandardScaler(), Ridge(alpha=alpha))
    model.fit(x, y)
    return model


def fit_chain(x, total_mass, ingredient_mass, presence, groups, *, c=1.0, alpha=1000.0):
    # GroupKFold keeps every transformed copy with its original dish's group.
    train_probability, _, audit = cross_fit_presence(
        x, presence, groups, n_splits=4, c=c)
    classifier = IngredientPresenceModel(c, 2000, verbose=False).fit(x, presence)
    mass_model = make_mass_model(x, total_mass, alpha)
    share_model = IngredientProportionModel(alpha, True, False).fit(
        x, ingredient_mass, train_probability)
    return classifier, mass_model, share_model, audit


def predict_chain(models, x, nutrient_table):
    classifier, mass_model, share_model, _ = models
    probability = classifier.predict_proba(x)
    mass = np.maximum(mass_model.predict(x), 0)
    share = share_model.predict(x, probability)
    return mass[:, None] * (share @ nutrient_table)


def metric_rows(scope, method, truth, predicted):
    rows = []
    for j, name in enumerate(NAMES):
        error = predicted[:, j] - truth[:, j]
        rows.append({"scope": scope, "method": method, "target": name,
                     "n_dishes": len(error), "mae": float(np.abs(error).mean()),
                     "rmse": float(np.sqrt(np.mean(error ** 2)))})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True,
                        help="Existing local project with raw images and feature arrays")
    args = parser.parse_args()
    started = time.perf_counter()
    source_root = args.source_root.resolve(strict=True)
    source = ProjectPaths(root=source_root)
    cohort, x, targets, feature_source = load_cohort_and_training_features(
        source, ROOT / "docs/provenance/week1/cohort.csv")
    ids = cohort.dish_id.to_numpy(dtype=str)
    fold = cohort.validation_fold.to_numpy(dtype=int)
    groups = cohort.group_id.to_numpy(dtype=str)
    ingredient_mass, presence, ingredients = load_training_mass(
        source.processed / "supervision.npz", ids)
    vocabulary = json.loads((source.processed / "ingredient_vocabulary.json")
                            .read_text(encoding="utf-8"))
    if [item["ingredient_id"] for item in vocabulary] != ingredients.tolist():
        raise ValueError("Ingredient order mismatch")
    nutrient_table = np.asarray([item["nutrition_per_g"] for item in vocabulary])
    truth = targets[:, [0, 2, 3, 4]]
    manifest_path = source.processed / "manifest.csv"
    manifest = pd.read_csv(manifest_path, dtype={"dish_id": str})
    if not manifest.set_index("dish_id").loc[ids, "split"].eq("train").all():
        raise ValueError("Training cohort includes a non-training dish")

    config = read_config(root=source_root)
    torch.set_num_threads(config["cpu_threads"])
    checkpoint = source.local / "torch/hub/checkpoints/resnet18-f37072fd.pth"
    if not checkpoint.is_file():
        raise FileNotFoundError(f"Local frozen ResNet weights are missing: {checkpoint}")
    torch.hub.set_dir(str(source.local / "torch/hub"))
    model = resnet18(weights=ResNet18_Weights.IMAGENET1K_V1, progress=False)
    model.fc = torch.nn.Identity()
    model.requires_grad_(False)
    model.eval()
    transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(config["mean"], config["std"]),
    ])
    cache_dir = ROOT / ".local/ingredient_augmentation"
    train_views = {"original": x, **extract_views(
        source_root, manifest, ids, "train", model, transform,
        cache_dir / "train_views.npz")}

    # Reference predictions are the published fixed C=1, alpha=1000 chain.
    reference = pd.read_csv(ROOT / "result/ingredient_proportion/proportion_chain_features"
                            / "validation_predictions.csv", dtype={"dish_id": str})
    if reference.set_index("dish_id").loc[ids, "validation_fold"].to_numpy().tolist() != fold.tolist():
        raise ValueError("Published baseline folds differ")
    baseline = reference.set_index("dish_id").loc[
        ids, [f"pred_{name}" for name in NAMES]].to_numpy()
    oof_baseline_tta = np.full_like(truth, np.nan)
    oof_plain = np.full_like(truth, np.nan)
    oof_tta = np.full_like(truth, np.nan)
    rows = metric_rows("group_oof", "published_no_augmentation", truth, baseline)
    fold_rows = []
    with threadpool_limits(limits=4):
        for outer in range(5):
            fit = np.flatnonzero(fold != outer)
            val = np.flatnonzero(fold == outer)
            if set(groups[fit]) & set(groups[val]):
                raise ValueError("Outer group overlap")
            presence_saved = joblib.load(source.local / "models/ingredient_presence"
                                         / f"fold_{outer}.joblib")
            share_saved = joblib.load(source.local / "models/ingredient_proportion"
                                      / f"fold_{outer}.joblib")
            if (presence_saved["fit_dish_ids"].tolist() != ids[fit].tolist()
                    or share_saved["fit_dish_ids"].tolist() != ids[fit].tolist()):
                raise ValueError("Saved baseline model training IDs differ")
            baseline_models = (presence_saved["model"], share_saved["total_model"],
                               share_saved["proportion_models"]["proportion_chain_features"],
                               None)
            baseline_views = [predict_chain(baseline_models, train_views[view][val],
                                            nutrient_table) for view in VIEWS]
            if not np.allclose(baseline_views[0], baseline[val], rtol=0, atol=1e-4):
                raise ValueError("Saved baseline models do not reproduce published OOF")
            oof_baseline_tta[val] = np.mean(baseline_views, axis=0)
            # All copies of a training dish retain its labels and group ID.
            augmented_x = np.concatenate([train_views[view][fit] for view in VIEWS])
            augmented_mass = np.tile(targets[fit, 1], len(VIEWS))
            augmented_ingredients = np.tile(ingredient_mass[fit], (len(VIEWS), 1))
            augmented_presence = np.tile(presence[fit], (len(VIEWS), 1))
            augmented_groups = np.tile(groups[fit], len(VIEWS))
            fitted = fit_chain(augmented_x, augmented_mass, augmented_ingredients,
                               augmented_presence, augmented_groups)
            view_predictions = [predict_chain(fitted, train_views[view][val], nutrient_table)
                                for view in VIEWS]
            oof_plain[val] = view_predictions[0]
            oof_tta[val] = np.mean(view_predictions, axis=0)
            fold_rows.extend(metric_rows(f"group_oof_fold_{outer}",
                                         "published_no_augmentation", truth[val], baseline[val]))
            fold_rows.extend(metric_rows(f"group_oof_fold_{outer}",
                                         "baseline_tta", truth[val], oof_baseline_tta[val]))
            fold_rows.extend(metric_rows(f"group_oof_fold_{outer}",
                                         "train_aug_original_inference", truth[val], oof_plain[val]))
            fold_rows.extend(metric_rows(f"group_oof_fold_{outer}",
                                         "train_aug_tta", truth[val], oof_tta[val]))
            print(f"completed outer fold {outer}", flush=True)
    if (not np.isfinite(oof_baseline_tta).all() or not np.isfinite(oof_plain).all()
            or not np.isfinite(oof_tta).all()):
        raise ValueError("Incomplete OOF predictions")
    rows.extend(metric_rows("group_oof", "baseline_tta", truth, oof_baseline_tta))
    rows.extend(metric_rows("group_oof", "train_aug_original_inference", truth, oof_plain))
    rows.extend(metric_rows("group_oof", "train_aug_tta", truth, oof_tta))

    # The test labels were inspected in previous project work. This comparison
    # is therefore descriptive, never an independent final confirmation.
    with np.load(source.features / "test_resnet18.npz", allow_pickle=False) as saved:
        test_ids = saved["dish_ids"].astype(str)
        test_x = saved["features"].astype(np.float64)
        test_targets = saved["targets"].astype(np.float64)[:, [0, 2, 3, 4]]
    if not manifest.set_index("dish_id").loc[test_ids, "split"].eq("test").all():
        raise ValueError("Test feature rows do not match official test split")
    test_views = {"original": test_x, **extract_views(
        source_root, manifest, test_ids, "test", model, transform,
        cache_dir / "test_views.npz")}
    with threadpool_limits(limits=4):
        baseline_full = fit_chain(x, targets[:, 1], ingredient_mass, presence, groups)
        augmented_full = fit_chain(
            np.concatenate([train_views[view] for view in VIEWS]),
            np.tile(targets[:, 1], len(VIEWS)),
            np.tile(ingredient_mass, (len(VIEWS), 1)),
            np.tile(presence, (len(VIEWS), 1)),
            np.tile(groups, len(VIEWS)))
        test_predictions = {
            "no_augmentation": predict_chain(baseline_full, test_x, nutrient_table),
            "baseline_tta": np.mean([
                predict_chain(baseline_full, test_views[view], nutrient_table)
                for view in VIEWS], axis=0),
            "train_aug_original_inference": predict_chain(augmented_full, test_x, nutrient_table),
            "train_aug_tta": np.mean([
                predict_chain(augmented_full, test_views[view], nutrient_table)
                for view in VIEWS], axis=0),
        }
    for name, prediction in test_predictions.items():
        rows.extend(metric_rows("previously_viewed_test", name, test_targets, prediction))

    result_dir = ROOT / "result/ingredient_augmentation"
    result_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(result_dir / "metrics.csv", index=False, float_format="%.8f")
    pd.DataFrame(fold_rows).to_csv(result_dir / "fold_metrics.csv", index=False,
                                   float_format="%.8f")
    frame = pd.DataFrame({"dish_id": ids, "validation_fold": fold})
    for name, prediction in (("baseline", baseline), ("baseline_tta", oof_baseline_tta),
                             ("train_aug", oof_plain),
                             ("train_aug_tta", oof_tta)):
        for j, target in enumerate(NAMES):
            frame[f"{name}_{target}"] = prediction[:, j]
    frame.to_csv(result_dir / "validation_predictions.csv", index=False,
                 float_format="%.8f")
    test_frame = pd.DataFrame({"dish_id": test_ids})
    for j, target in enumerate(NAMES):
        test_frame[f"actual_{target}"] = test_targets[:, j]
        for method, prediction in test_predictions.items():
            test_frame[f"{method}_{target}"] = prediction[:, j]
    test_frame.to_csv(result_dir / "test_predictions.csv", index=False,
                      float_format="%.8f")
    write_json(result_dir / "summary.json", {
        "scope": "Exploratory grouped OOF and previously-viewed test comparison",
        "augmentation": ["90 degree counterclockwise rotation", "horizontal reflection"],
        "training_views_per_dish": 3,
        "validation_and_test_fitting": False,
        "test_is_independent_confirmation": False,
        "fixed_parameters": {"classifier_C": 1, "mass_alpha": 1000,
                             "share_alpha": 1000},
        "n_train_dishes": len(ids), "n_test_dishes": len(test_ids),
        "source_hashes": {"manifest": sha256_file(manifest_path),
                          "original_train_features": sha256_file(feature_source),
                          "original_test_features": sha256_file(source.features / "test_resnet18.npz")},
        "baseline_oof_model_hashes": {
            f"{kind}_fold_{outer}": sha256_file(source.local / "models" / kind
                                                  / f"fold_{outer}.joblib")
            for kind in ("ingredient_presence", "ingredient_proportion")
            for outer in range(5)},
        "runtime_seconds": time.perf_counter() - started,
    })
    print(pd.DataFrame(rows).query("target == 'calories'").to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
