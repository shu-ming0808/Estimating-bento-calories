"""Post-hoc, multiplicity-adjusted RMSE contrasts for the fixed six-model study."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .a_validation import load_cohort_and_training_features
from .ingredient_head_report import MODELS
from .loss_alignment import corrected_interval, holm_adjust
from .project_paths import ProjectPaths, sha256_file, write_json

ENDPOINTS = ("calories", "fat_g", "carb_g", "protein_g")
LABELS = {"ridge_direct": "Direct Ridge", "ridge_density_mass": "Mass-density Ridge",
          "ridge_ingredient": "Ridge ingredient chain", "nn_direct": "Direct NN",
          "nn_density_mass": "Mass-density NN", "nn_ingredient": "NN ingredient chain"}


def compare_fold_rmse(metrics, seeds, group_ratios):
    """Average seeds before testing: five paired folds, never fifteen replications."""
    keys = ["model", "outer_fold", "seed"]
    required = pd.MultiIndex.from_product([MODELS, range(5), seeds], names=keys)
    if (not len(seeds) or len(set(seeds)) != len(seeds)
            or metrics.duplicated(keys).any()
            or set(metrics.set_index(keys).index) != set(required)):
        raise ValueError("Need unique complete six-model x five-fold x seed cells")
    values = metrics[[name + "_rmse" for name in ENDPOINTS]].to_numpy(float)
    counts = metrics.n_dishes.to_numpy(float)
    if (not np.isfinite(values).all() or (values < 0).any() or not np.isfinite(counts).all()
            or (counts <= 0).any() or not np.equal(counts, np.floor(counts)).all()
            or metrics.groupby("outer_fold").n_dishes.nunique().max() != 1):
        raise ValueError("RMSE and paired validation counts must be finite, valid and aligned")
    rows = []
    for endpoint in ENDPOINTS:
        scores = metrics.groupby(["outer_fold", "model"])[endpoint + "_rmse"].mean().unstack()
        for competitor in MODELS:
            if competitor == "nn_direct":
                continue
            difference = scores.nn_direct - scores[competitor]
            result = corrected_interval(difference.to_numpy(), np.asarray(group_ratios, float))
            if result["p_two_sided"] is None:
                raise ValueError("Nonzero constant fold differences do not support this t approximation")
            rows.append({"endpoint": endpoint, "reference": "nn_direct", "competitor": competitor,
                         "mean_direct_fold_rmse": float(scores.nn_direct.mean()),
                         "mean_competitor_fold_rmse": float(scores[competitor].mean()),
                         "direct_lower_folds": int((difference < 0).sum()),
                         "fold_differences_direct_minus_other": difference.tolist(), **result})
    adjusted = holm_adjust([row["p_two_sided"] for row in rows])
    for row, p in zip(rows, adjusted):
        row["holm_p_20"] = float(p)
        row["direct_lower_supported"] = bool(p < .05 and row["mean_difference"] < 0)
        row["other_lower_supported"] = bool(p < .05 and row["mean_difference"] > 0)
    return rows


def run_analysis(paths=None):
    paths = paths or ProjectPaths()
    source = paths.root / "result/ingredient_head_comparison"
    summary_path = source / "summary.json"
    summary = json.loads(summary_path.read_text("utf-8"))
    cohort_path = paths.root / "docs/provenance/week1/cohort.csv"
    pred_path = paths.local / "ingredient_head_comparison/oof.npz"
    destination = paths.root / "result/direct_nn_rmse_inference"
    plan = {"scope": "Post-hoc exploratory analysis requested after the six-model RMSE table was inspected",
            "reference": "nn_direct", "competitors": [m for m in MODELS if m != "nn_direct"],
            "endpoints": list(ENDPOINTS), "family_size": 20,
            "hypotheses": "H0: mean fold RMSE difference direct-minus-other = 0; H1: difference != 0. Require negative mean and adjusted p < 0.05 for lower Direct NN RMSE.",
            "test": "Two-sided Nadeau-Bengio-type corrected t approximation; 5 paired fold differences, df=4",
            "aggregation": "Compute RMSE per validation fold and seed, then average seeds within fold. Do not treat seeds or individual dishes as independent model replications.",
            "multiplicity": "Holm across all four nutrient RMSE endpoints x five competitors (20 tests)",
            "sensitivity": "Replace validation/training proxy-group-count ratios with validation/training dish-count ratios; retain the same 20-test family",
            "estimand": "Mean fold/seed RMSE difference, distinct from the table's per-seed pooled-OOF RMSE",
            "no_new_training": True, "official_test_features_loaded": False,
            "source_sha256": sha256_file(Path(__file__)),
            "input_sha256": {"summary": sha256_file(summary_path), "predictions": sha256_file(pred_path),
                              "cohort": sha256_file(cohort_path)}}
    plan_path = destination / "plan.json"
    if plan_path.exists():
        old = json.loads(plan_path.read_text("utf-8"))
        if {k: v for k, v in old.items() if k != "created_at_utc"} != plan:
            raise ValueError("Existing RMSE inference plan has different inputs or settings")
        plan = old
    else:
        plan["created_at_utc"] = datetime.now(timezone.utc).isoformat()
        write_json(plan_path, plan)
    cohort, _, y, feature_source = load_cohort_and_training_features(paths, cohort_path)
    if (sha256_file(feature_source) != summary["input_sha256"]["training_features"]
            or sha256_file(cohort_path) != summary["input_sha256"]["cohort"]
            or sha256_file(pred_path) != summary["output_sha256"]):
        raise ValueError("Predictions or training cohort/features differ from the six-model report")
    folds, groups = cohort.validation_fold.to_numpy(int), cohort.group_id.to_numpy(str)
    metrics, pooled = [], {m: {name: [] for name in ENDPOINTS} for m in MODELS}
    with np.load(pred_path, allow_pickle=False) as saved:
        if (saved["dish_ids"].tolist() != cohort.dish_id.tolist()
                or saved["validation_fold"].tolist() != folds.tolist()
                or saved["seeds"].tolist() != summary["seeds"]):
            raise ValueError("OOF IDs, folds or seeds do not match the source study")
        seeds = saved["seeds"].tolist()
        truth = y[:, [0, 2, 3, 4]]
        for model in MODELS:
            predictions = saved[model]
            if (predictions.shape != (len(seeds), len(cohort), 4)
                    or not np.isfinite(predictions).all() or (predictions < 0).any()):
                raise ValueError("Invalid six-model prediction array")
            for si, seed in enumerate(seeds):
                error = predictions[si] - truth
                for j, name in enumerate(ENDPOINTS):
                    pooled[model][name].append(float(np.sqrt(np.mean(error[:, j]**2))))
                for outer in range(5):
                    val = folds == outer
                    metrics.append({"model": model, "outer_fold": outer, "seed": seed,
                                    "n_dishes": int(val.sum()),
                                    **{name + "_rmse": float(np.sqrt(np.mean(error[val, j]**2)))
                                       for j, name in enumerate(ENDPOINTS)}})
    metrics = pd.DataFrame(metrics)
    recorded = pd.read_csv(source / "fold_metrics.csv").set_index(["model", "outer_fold", "seed"]).sort_index()
    computed = metrics.set_index(["model", "outer_fold", "seed"]).sort_index()
    if not computed.index.equals(recorded.index):
        raise ValueError("Recorded fold-metric pairing differs")
    for name in ENDPOINTS:
        np.testing.assert_allclose(computed[name + "_rmse"], recorded[name + "_rmse"], rtol=1e-10, atol=1e-10)
    by_model = {row["model"]: row for row in summary["metrics"]}
    for model in MODELS:
        for name in ENDPOINTS:
            np.testing.assert_allclose(np.mean(pooled[model][name]), by_model[model]["pooled_oof"][name + "_rmse"], rtol=1e-10)
    group_ratios, row_ratios = [], []
    for outer in range(5):
        val, fit = folds == outer, folds != outer
        if set(groups[val]) & set(groups[fit]):
            raise ValueError("Training/validation proxy-group overlap")
        group_ratios.append(len(set(groups[val])) / len(set(groups[fit])))
        row_ratios.append(float(val.sum() / fit.sum()))
    comparisons = compare_fold_rmse(metrics, seeds, group_ratios)
    sensitivity = compare_fold_rmse(metrics, seeds, row_ratios)
    for row in comparisons:
        name, other = row["endpoint"], row["competitor"]
        direct, competitor = float(np.mean(pooled["nn_direct"][name])), float(np.mean(pooled[other][name]))
        row.update({"table_pooled_direct_rmse": direct, "table_pooled_competitor_rmse": competitor,
                    "table_pooled_difference": direct - competitor})
    report = {**plan, "n_dishes": len(cohort), "seeds": seeds,
              "fold_metrics_recomputed_and_verified": len(metrics), "comparisons": comparisons,
              "row_ratio_sensitivity": sensitivity,
              "direct_lower_supported_count": sum(r["direct_lower_supported"] for r in comparisons),
              "other_lower_supported_count": sum(r["other_lower_supported"] for r in comparisons),
              "limitations": ["The corrected test is an approximate extension to a single grouped five-fold split and RMSE, not an exact test with guaranteed size.",
                              "Folds overlap in training data; proxy groups are not verified independent meal-series IDs.",
                              "The comparison was requested after seeing model rankings and after earlier model development; Holm cannot remove all prior selection effects.",
                              "A nonsignificant result does not establish equality or equivalence. A numerical minimum is not a significance result."]}
    write_json(destination / "summary.json", report)
    metrics.to_csv(destination / "verified_fold_rmse.csv", index=False)
    pd.DataFrame(comparisons).to_csv(destination / "paired_rmse_contrasts.csv", index=False)
    lines = ["# Direct NN 與其餘五模型的 RMSE 配對檢定", "",
             "此分析依使用者在檢視六模型表格後提出的要求進行；不預設 Direct NN 會顯著勝出。", "",
             "## 方法與資料", "",
             "使用既有固定設定六模型的原圖 OOF 預測，原 2,753 筆 train、原五個群組折、三種子。從預測重新計算並核對 90 筆折／模型／種子指標與 24 個表格 RMSE，未訓練模型或載入官方 test 特徵。",
             "差值為 Direct NN 減比較模型的 RMSE；負值表示 Direct NN 誤差較低。每折先平均三種子，只保留五個配對差。用群組數比例修正的近似雙側 t 推論，自由度 4；四項營養×五模型共 20 項一起作 Holm 校正。需要平均差為負且校正 p<0.05，才支持該終點的 Direct NN RMSE 較低。並非看過方向後再挑單側檢定。",
             "檢定量是五折等權平均的 RMSE 差；原表則先各種子串接全部 OOF 餐點算 RMSE，再平均三種子。兩者彙整方式不同，不能把折差區間直接當成表格 pooled RMSE 差的區間。", "",
             "## 全部 20 項結果", "",
             "| 終點 | 比較模型 | 平均折差 | 個別近似 95% 區間 | 未校正 p | Holm p（20 項） |", "|---|---|---:|---|---:|---:|"]
    for row in comparisons:
        lines.append(f"| {row['endpoint']} | {LABELS[row['competitor']]} | {row['mean_difference']:.4f} | [{row['ci_lower']:.4f}, {row['ci_upper']:.4f}] | {row['p_two_sided']:.4f} | {row['holm_p_20']:.4f} |")
    lines += ["", f"20 項校正後，支持 Direct NN 較低的比較有 {report['direct_lower_supported_count']} 項，支持比較模型較低的有 {report['other_lower_supported_count']} 項。所有未達門檻者均不能據此宣稱等效。", "",
              "## 限制與重現", "",
              "這是單次群組五折 RMSE 的近似修正分析，群組獨立性與名目檢定大小未獲保證。資料已反覆用於開發，不能視為新獨立測試，也不能以校正後不顯著推論模型沒有差異。餐點數比例敏感度見 summary.json；未依結果更換主要檢定或縮小多重比較家族。", "",
              "方法參考：[Nadeau–Bengio (1999)](https://proceedings.neurips.cc/paper_files/paper/1999/hash/7d12b66d3df6af8d429c1a357d8b9e1a-Abstract.html)、[Bengio–Grandvalet (2004)](https://www.jmlr.org/papers/v5/grandvalet04a.html)。這裡採用的是專案的近似延伸，非宣稱原文已證明本設定有效。", "",
              "```powershell", ".venv/Scripts/python.exe -X utf8 scripts/analyze_direct_nn_rmse.py", "```", "",
              "plan.json 在計算這輪比較前記錄方向、家族與來源雜湊；因研究問題已在看過結果後形成，這不是事前登錄。CSV 留本機，Git 僅保留程式、計畫與 JSON／文字摘要。"]
    (destination / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report
