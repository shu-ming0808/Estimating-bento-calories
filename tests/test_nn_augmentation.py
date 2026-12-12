"""Exercise augmentation leakage boundaries and exact compute-budget snapshots."""
import numpy as np
import pytest
import torch

from nutrition5k.head_comparison import NNConfig
from nutrition5k.nn_augmentation import VIEWS, train_curves, training_rows
from nutrition5k.nn_augmentation_analysis import METRICS, pool_folds
import pandas as pd


def inputs():
    x = np.random.default_rng(12).normal(size=(10, 3))
    y = np.column_stack((100+np.arange(10)*10, 50+np.arange(10)*3,
                         2+np.arange(10), 4+np.arange(10), 6+np.arange(10)))
    return x, y


def test_augmentation_expands_fit_dishes_only_and_rejects_cross_fold_groups():
    x, y = inputs()
    views = dict(zip(VIEWS, (x, x+10, x+20)))
    folds = np.repeat(np.arange(5), 2)
    groups = np.array([f"g{i}" for i in folds])
    fit, val, xf, yf, expanded = training_rows(views, y, groups, folds, 2, True)
    assert len(xf) == len(yf) == len(expanded) == 3*len(fit)
    assert not set(expanded) & set(val)
    np.testing.assert_array_equal(xf, np.concatenate([views[v][fit] for v in VIEWS]))
    np.testing.assert_array_equal(yf, y[expanded])
    groups[0] = groups[val[0]]
    with pytest.raises(ValueError, match="overlapping"):
        training_rows(views, y, groups, folds, 2, True)


@pytest.mark.parametrize("kind", ["direct", "density_mass"])
def test_validation_truth_cannot_change_weights_and_scalers_use_original_fit_only(kind):
    torch.set_num_threads(1)
    x, y = inputs()
    original, truth = x[:8], y[:8]
    augmented = np.concatenate((original, original+3, original-2))
    labels = np.tile(truth, (3, 1))
    config = NNConfig(hidden_dim=8, second_hidden_dim=4, dropout=.2, batch_size=4)
    a, history, predictions, states = train_curves(kind, original, truth, augmented, labels,
        x[8:], y[8:], config=config, seed=17, epochs=3, checkpoints=(1, 3))
    b, _, changed_predictions, _ = train_curves(kind, original, truth, augmented, labels,
        x[8:], y[8:]*10, config=config, seed=17, epochs=3, checkpoints=(1, 3))
    for key, tensor in a.network.state_dict().items():
        torch.testing.assert_close(tensor, b.network.state_dict()[key], rtol=0, atol=0)
    assert a.best_validation_score is None and a.epochs_run == 3
    assert a.input_scaler.n_samples_seen_ == a.target_scaler.n_samples_seen_ == 8
    np.testing.assert_allclose(a.input_scaler.mean_, original.mean(axis=0))
    np.testing.assert_array_equal(predictions['epoch_3']['validation']['prediction'],
                                   changed_predictions['epoch_3']['validation']['prediction'])
    # Original 8 rows / batch 4 * 3 epochs = 6 updates; augmented 24 rows takes 18 total.
    matched = history.loc[history.updates.eq(6)]
    assert len(matched) == 2 and set(matched.evaluation_split) == {'train', 'validation'}
    assert matched.epoch.eq(1).all() and history.updates.iloc[-1] == 18
    assert not history.duplicated(['updates', 'evaluation_split']).any()
    a.network.load_state_dict(states['matched_updates'])
    np.testing.assert_allclose(a.predict(x[8:]), predictions['matched_updates']['validation']['prediction'])
    assert not any(layer.training for layer in a.network)


def test_equal_initial_predictions_and_identical_no_augmentation_training():
    torch.set_num_threads(1)
    x, y = inputs()
    config = NNConfig(hidden_dim=8, batch_size=4)
    a, h1, p1, _ = train_curves('direct', x[:8], y[:8], x[:8], y[:8], x[8:], y[8:],
                               config=config, epochs=3, checkpoints=(3,), seed=8)
    b, h2, p2, _ = train_curves('direct', x[:8], y[:8], x[:8], y[:8], x[8:], y[8:],
                               config=config, epochs=3, checkpoints=(3,), seed=8)
    for key in a.network.state_dict():
        torch.testing.assert_close(a.network.state_dict()[key], b.network.state_dict()[key], rtol=0, atol=0)
    assert h1.loc[h1.epoch_end, 'epoch'].tolist() == [0, 0, 1, 1, 2, 2, 3, 3]
    np.testing.assert_array_equal(p1['epoch_3']['validation']['prediction'], p1['matched_updates']['validation']['prediction'])
    _, augmented_history, _, _ = train_curves('direct', x[:8], y[:8], np.tile(x[:8], (3, 1)),
        np.tile(y[:8], (3, 1)), x[8:], y[8:], config=config, epochs=3, checkpoints=(3,), seed=8)
    np.testing.assert_array_equal(h1.loc[h1.updates.eq(0), 'standardized_nutrient_mae'],
                                   augmented_history.loc[augmented_history.updates.eq(0), 'standardized_nutrient_mae'])


def test_fold_rmse_is_pooled_from_squared_errors_with_sample_weights():
    frame = pd.DataFrame([{'kind': 'direct', 'outer_fold': f, 'n_dishes': f+1,
                           **{metric: float(f+1) for metric in METRICS}} for f in range(5)])
    result = pool_folds(frame, ['kind']).iloc[0]
    expected = np.sqrt(np.average(np.arange(1, 6)**2, weights=np.arange(1, 6)))
    assert result.calories_rmse == pytest.approx(expected)
    assert result.calories_mae == pytest.approx(np.average(np.arange(1, 6), weights=np.arange(1, 6)))
    with pytest.raises(ValueError, match='all five'):
        pool_folds(frame.iloc[:4], ['kind'])
