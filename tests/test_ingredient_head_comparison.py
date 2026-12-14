"""Guard the added NN chain's physical constraints and validation isolation."""
import copy
import json

import numpy as np
import pandas as pd
import pytest
import torch

from nutrition5k.head_comparison import NNConfig
from nutrition5k.ingredient_head_comparison import (
    decode, design, fit_ingredient_nn, load_reference_nn, load_shared_probabilities,
)
from nutrition5k.project_paths import ProjectPaths, sha256_file


def example():
    rng = np.random.default_rng(12)
    x = rng.normal(size=(16, 4))
    masses = np.column_stack((np.arange(16) + 10, 30 - np.arange(16), np.zeros(16)))
    table = np.asarray([[1, .1, .2, .3], [2, .2, .3, .4], [8, .1, .3, .4]])
    nutrients = masses @ table
    y = np.column_stack((nutrients[:, 0], masses.sum(axis=1), nutrients[:, 1:]))
    p = np.tile([.7, .4, 0.], (len(x), 1))
    return x, p, masses, y, table


def test_validation_labels_cannot_change_parameters_or_training_scalers():
    torch.set_num_threads(1)
    x, p, masses, y, table = example()
    config = NNConfig(hidden_dim=8, second_hidden_dim=4, dropout=.2)
    kwargs = dict(config=config, seed=7, epochs=3)
    a, history = fit_ingredient_nn(x, p, masses, y, table, validation=(x + 100, p, y), **kwargs)
    b, _ = fit_ingredient_nn(x, p, masses, y, table, validation=(x - 100, p, y * 1000), **kwargs)
    for key, tensor in a.network.state_dict().items():
        torch.testing.assert_close(tensor, b.network.state_dict()[key], rtol=0, atol=0)
    np.testing.assert_allclose(a.image_scaler.mean_, x.mean(axis=0))
    assert a.image_scaler.n_samples_seen_ == len(x)
    assert a.share_input_scaler.n_samples_seen_ == len(x)
    assert a.mass_scaler.n_samples_seen_ == len(x)
    assert a.share_target_scaler.n_samples_seen_ == len(x)
    assert set(history.split) == {"train", "validation"}
    assert history.epoch.max() == 3
    mass, share, nutrient = a.predict(x + 1000, p)
    assert np.isfinite(nutrient).all() and (nutrient >= 0).all()
    np.testing.assert_allclose(share.sum(axis=1), 1, rtol=0, atol=1e-12)
    np.testing.assert_array_equal(share[:, 2], 0)
    np.testing.assert_allclose((mass[:, None] * share).sum(axis=1), mass)
    np.testing.assert_allclose(nutrient, (mass[:, None] * share) @ table)


def test_decode_empty_share_rows_use_training_prior_and_preserve_gradients():
    mass = torch.tensor([[-5.], [2.]], requires_grad=True)
    share = torch.tensor([[-10., -10., 100.], [1., 2., 100.]], requires_grad=True)
    m, s = decode(mass, share, torch.tensor([0.]), torch.tensor([1.]),
                  torch.zeros(3), torch.ones(3), torch.tensor([.25, .75, 0.]))
    torch.testing.assert_close(s[0], torch.tensor([.25, .75, 0.]))
    torch.testing.assert_close(s[1], torch.tensor([1/3, 2/3, 0.]))
    (m.sum() + s[:, 0].sum()).backward()
    assert torch.isfinite(mass.grad).all() and torch.isfinite(share.grad).all()
    assert share.grad[1, 0] != 0


@pytest.mark.parametrize("p", [[[1.1]], [[np.nan]], [[.5], [.4]]])
def test_bad_probability_inputs_rejected(p):
    with pytest.raises(ValueError):
        design([[1.]], p)


def test_shared_cache_refuses_modified_group_assignment(tmp_path, monkeypatch):
    import nutrition5k.ingredient_head_comparison as module
    paths = ProjectPaths(tmp_path)
    cohort = pd.DataFrame({"dish_id": ["a", "b", "c", "d", "v"],
                           "group_id": ["same", "same", "other", "last", "val"],
                           "validation_fold": [1, 1, 1, 1, 0]})
    cache = tmp_path / "inner.npz"
    np.savez(cache, dish_ids=["a", "b", "c", "d"], group_ids=["same", "same", "other", "last"],
             ingredient_ids=["ing"], probabilities=np.full((4, 1), .5),
             outer_validation_fold=0, inner_fold=[0, 1, 2, 3])
    dest = tmp_path / "result/ingredient_proportion/summary.json"
    dest.parent.mkdir(parents=True)
    dest.write_text(json.dumps({"input_sha256": {"test": "hash"}, "classifier_C": 1.,
        "outer_folds": [{"outer_fold": 0, "inner_cache": "inner.npz", "inner_cache_sha256": sha256_file(cache)}]}))
    monkeypatch.setattr(module, "load_presence_fold", lambda *a, **k: (np.ones((1, 1)), {"sha256": {"probabilities": "ok"}}))
    with pytest.raises(ValueError, match="splits a group"):
        load_shared_probabilities(paths, cohort, np.asarray(["ing"]), 0, {"test": "hash"})
    with pytest.raises(ValueError, match="stale"):
        load_shared_probabilities(paths, cohort, np.asarray(["ing"]), 0, {"test": "wrong"})


def test_reference_predictions_reject_stale_hash_and_swapped_ids(tmp_path):
    paths = ProjectPaths(tmp_path)
    source_plan = tmp_path / "result/nn_augmentation/plan.json"
    source_plan.parent.mkdir(parents=True)
    plan = {"input_sha256": {"cohort": "c", "training_features": "f"}, "config": {"test": 1}, "epochs": 100}
    source_plan.write_text(json.dumps({"input_hashes": {"cohort": "c", "features": "f"},
        "config": {"test": 1}, "fixed_epochs": 100, "loss_weight": 1., "seeds": [42]}))
    run = paths.local / "nn_augmentation/runs/direct_fold0_seed42_original"
    run.mkdir(parents=True)
    prediction = run / "predictions.npz"
    np.savez(prediction, fit_dish_ids=["train"], validation_dish_ids=["val"],
             epoch_100_validation_prediction=np.ones((1, 4)))
    audit = {"plan_sha256": sha256_file(source_plan), "prediction_sha256": sha256_file(prediction),
             "kind": "direct", "outer_fold": 0, "seed": 42, "condition": "original"}
    (run / "audit.json").write_text(json.dumps(audit))
    output, _ = load_reference_nn(paths, np.asarray(["train"]), np.asarray(["val"]), 0, 42, "direct", plan)
    np.testing.assert_array_equal(output, 1)
    with pytest.raises(ValueError, match="IDs differ"):
        load_reference_nn(paths, np.asarray(["wrong"]), np.asarray(["val"]), 0, 42, "direct", plan)
    bad = copy.deepcopy(audit)
    bad["prediction_sha256"] = "stale"
    (run / "audit.json").write_text(json.dumps(bad))
    with pytest.raises(ValueError, match="audit/hash"):
        load_reference_nn(paths, np.asarray(["train"]), np.asarray(["val"]), 0, 42, "direct", plan)


def test_paired_inference_averages_seeds_and_rejects_unpaired_cells():
    from nutrition5k.ingredient_head_report import MODELS, paired_analysis
    metrics = pd.DataFrame([
        {"model": model, "outer_fold": fold, "seed": seed, "n_dishes": 10,
         "S": .4 + .01 * fold + .001 * seed + (.02 + .002 * fold if model != "nn_ingredient" else 0)}
        for model in MODELS for fold in range(5) for seed in (42, 43, 44)])
    analysis = paired_analysis(metrics, (42, 43, 44), [.25] * 5)
    assert len(analysis["comparisons"]) == 3
    for row in analysis["comparisons"]:
        assert row["n_paired_folds"] == 5 and row["df"] == 4
        assert row["holm_p"] >= row["p_two_sided"]
    with pytest.raises(ValueError, match="unique paired"):
        paired_analysis(pd.concat([metrics, metrics.iloc[[0]]]), (42, 43, 44), [.25] * 5)
    with pytest.raises(ValueError, match="identical seeds"):
        paired_analysis(metrics.iloc[1:], (42, 43, 44), [.25] * 5)
