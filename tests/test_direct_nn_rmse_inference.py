"""Verify pairing, seed aggregation and the complete twenty-contrast family."""
import numpy as np
import pandas as pd
import pytest
from scipy.stats import t

from nutrition5k.direct_nn_rmse_inference import ENDPOINTS, compare_fold_rmse
from nutrition5k.ingredient_head_report import MODELS
from nutrition5k.loss_alignment import holm_adjust


def cells():
    return pd.DataFrame([
        {"model": model, "outer_fold": fold, "seed": seed, "n_dishes": 20 + fold,
         **{endpoint + "_rmse": 10 + j + .4 * fold + .001 * seed
            + (0 if model == "nn_direct" else (mi + 1) * (.1 + .03 * fold))
            for j, endpoint in enumerate(ENDPOINTS)}}
        for mi, model in enumerate(MODELS) for fold in range(5) for seed in (42, 43, 44)])


def test_twenty_comparisons_use_five_seed_averaged_differences_and_corrected_t():
    metrics = cells()
    result = compare_fold_rmse(metrics, (42, 43, 44), [.25] * 5)
    assert len(result) == 20
    pvalues = []
    for row in result:
        assert row["df"] == 4 and row["n_paired_folds"] == 5
        assert row["variance_multiplier"] == pytest.approx(.45)
        d = np.asarray(row["fold_differences_direct_minus_other"])
        se = np.sqrt((1/5 + .25) * d.var(ddof=1))
        p = 2 * t.sf(abs(d.mean() / se), 4)
        assert row["p_two_sided"] == pytest.approx(p)
        pvalues.append(p)
    np.testing.assert_allclose([row["holm_p_20"] for row in result], holm_adjust(pvalues))


def test_duplicate_seed_rows_missing_cells_and_wrong_counts_rejected():
    metrics = cells()
    with pytest.raises(ValueError, match="unique complete"):
        compare_fold_rmse(pd.concat([metrics, metrics.iloc[[0]]]), (42, 43, 44), [.25] * 5)
    with pytest.raises(ValueError, match="unique complete"):
        compare_fold_rmse(metrics.iloc[1:], (42, 43, 44), [.25] * 5)
    metrics.loc[0, "n_dishes"] += 1
    with pytest.raises(ValueError, match="counts"):
        compare_fold_rmse(metrics, (42, 43, 44), [.25] * 5)


def test_repeating_seed_predictions_does_not_increase_effective_sample_size():
    metrics = cells()
    base = compare_fold_rmse(metrics, (42, 43, 44), [.25] * 5)
    copies = []
    for shift in (100, 200):
        extra = metrics.copy()
        extra.seed += shift
        copies.append(extra)
    expanded = pd.concat([metrics, *copies])
    result = compare_fold_rmse(expanded, tuple(expanded.seed.unique()), [.25] * 5)
    np.testing.assert_allclose([r["p_two_sided"] for r in base], [r["p_two_sided"] for r in result])
    assert all(row["df"] == 4 for row in result)


def test_significance_direction_is_not_inferred_from_p_value_alone():
    metrics = cells()
    selected = metrics.model == "nn_direct"
    for name in ENDPOINTS:
        metrics.loc[selected, name + "_rmse"] += 100
    result = compare_fold_rmse(metrics, (42, 43, 44), [.25] * 5)
    assert all(not row["direct_lower_supported"] for row in result)
    assert all(row["other_lower_supported"] for row in result)
