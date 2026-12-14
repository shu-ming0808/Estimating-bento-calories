"""Summarize the fixed six-model comparison without refitting or loading test data."""
from __future__ import annotations

import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .loss_alignment import corrected_interval, holm_adjust
from .project_paths import ProjectPaths, sha256_file, write_json

MODELS = ("ridge_direct", "ridge_density_mass", "ridge_ingredient",
          "nn_direct", "nn_density_mass", "nn_ingredient")


def paired_analysis(metrics, seeds, ratios):
    if (metrics.duplicated(["model", "outer_fold", "seed"]).any()
            or set(metrics.model) != set(MODELS) or set(metrics.outer_fold) != set(range(5))):
        raise ValueError("Need unique paired six-model, five-fold metric cells")
    for _, cell in metrics.groupby(["model", "outer_fold"]):
        if set(cell.seed) != set(seeds) or len(cell) != len(seeds) or cell.n_dishes.nunique() != 1:
            raise ValueError("Paired cells need identical seeds and validation counts")
    if metrics.groupby("outer_fold").n_dishes.nunique().max() != 1:
        raise ValueError("Compared methods have different validation counts")
    scores = metrics.groupby(["outer_fold", "model"]).S.mean().unstack()
    rows = []
    for reference in ("ridge_ingredient", "nn_direct", "nn_density_mass"):
        difference = scores.nn_ingredient - scores[reference]
        interval = corrected_interval(difference.to_numpy(), np.asarray(ratios))
        rows.append({"comparison": f"nn_ingredient_minus_{reference}",
                     "reference_mean_S": float(scores[reference].mean()),
                     "nn_ingredient_mean_S": float(scores.nn_ingredient.mean()),
                     "improvement_percent": float(100 * (scores[reference].mean() - scores.nn_ingredient.mean()) / scores[reference].mean()),
                     "improved_folds": int((difference < 0).sum()),
                     "fold_differences": difference.tolist(), **interval})
    adjusted = holm_adjust([row["p_two_sided"] for row in rows])
    for row, p in zip(rows, adjusted):
        row["holm_p"] = float(p)
    return {"scope": "Post-hoc exploratory approximate inference, not a predeclared confirmatory analysis",
            "endpoint": "S only; three pairwise contrasts adjusted together by Holm",
            "unit": "Average three seeds within each fold first; five paired fold differences, df=4",
            "method": "Nadeau-Bengio-type correction using validation/training group-count ratio; single grouped five-fold approximation",
            "limitations": "Overlapping training folds, proxy groups and repeated prior exploration limit calibration; no new independent test and no causal architecture-only claim",
            "comparisons": rows}


def create_report(paths=None):
    paths = paths or ProjectPaths()
    dest = paths.root / "result/ingredient_head_comparison"
    summary = json.loads((dest / "summary.json").read_text("utf-8"))
    metrics = pd.read_csv(dest / "fold_metrics.csv")
    curves = pd.read_csv(dest / "learning_curves.csv")
    ratios = []
    row_ratios = []
    for outer in range(5):
        audit = next(run for run in summary["runs"] if run["outer_fold"] == outer)
        ratios.append(audit["validation_group_count"] / audit["training_group_count"])
        row_ratios.append(audit["validation_count"] / audit["fit_count"])
    inference = paired_analysis(metrics, summary["seeds"], ratios)
    inference["row_ratio_sensitivity"] = paired_analysis(metrics, summary["seeds"], row_ratios)["comparisons"]
    inference["source_hashes"] = {name: sha256_file(dest / name) for name in ("summary.json", "fold_metrics.csv")}
    write_json(dest / "inference.json", inference)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False})
    by_model = {row["model"]: row for row in summary["metrics"]}
    positions = np.arange(3)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
    for ax, measure, title in zip(axes, ("S", "RMSE"),
                                   ("Four-nutrient standardized MAE (S)", "Pooled OOF calorie RMSE (kcal)")):
        for family, offset, color in (("ridge", -.19, "#416b9b"), ("nn", .19, "#cc783c")):
            rows = [by_model[f"{family}_{kind}"] for kind in ("direct", "density_mass", "ingredient")]
            values = [r["mean_fold_S"] if measure == "S" else r["pooled_oof"]["calories_rmse"] for r in rows]
            bars = ax.bar(positions + offset, values, width=.36, label="Ridge" if family == "ridge" else "NN", color=color)
            ax.bar_label(bars, labels=[f"{v:.3f}" if measure == "S" else f"{v:.2f}" for v in values], padding=3, fontsize=9)
        ax.set_xticks(positions, ["Direct", "Mass-density", "Ingredient chain"])
        ax.set_title(title, fontsize=11)
        ax.set_ylim(0, ax.get_ylim()[1] * 1.12)
        ax.legend(frameon=False)
    fig.savefig(dest / "six_model_comparison.png", dpi=180)
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
    for ax, metric, title in zip(axes, ("S", "calories_rmse"),
                                  ("Ingredient NN: standardized MAE", "Ingredient NN: calorie RMSE (kcal)")):
        for split, color in (("train", "#416b9b"), ("validation", "#b44b42")):
            selected = curves.loc[curves.split == split]
            for _, fold in selected.groupby("outer_fold"):
                folded = fold.groupby("epoch")[metric].mean()
                ax.plot(folded.index, folded.values, color=color, alpha=.15, lw=.8)
            mean = selected.groupby("epoch")[metric].mean()
            ax.plot(mean.index, mean.values, label=split.capitalize(), color=color, lw=2)
        reference = metrics.loc[metrics.model == "ridge_ingredient", metric].mean()
        ax.axhline(reference, color="#777777", ls="--", lw=1, label="Ridge chain validation")
        ax.set(xlabel="Epoch", title=title, xlim=(0, 100))
        ax.legend(frameon=False, fontsize=8)
    fig.savefig(dest / "ingredient_nn_learning_curves.png", dpi=180)
    plt.close(fig)
    comparisons = inference["comparisons"]
    lines = ["# 食材鏈補齊 Ridge／NN 對照", "", "## 研究問題與比較界線", "",
             "先前只有 Logistic＋Ridge 食材鏈，無法判斷食材鏈的誤差是否受限於回歸模型。本輪保留相同 Logistic 食材分類器與機率，新增 NN 估計整餐總重及食材比例。因 NN 的損失也包含最終營養 MAE，這是完整預測頭訓練方法的比較，不能將全部差異單獨歸因於非線性或推論鏈。", "",
             "| 路徑 | Ridge 版 | NN 版 |", "|---|---|---|",
             "| 直接預測 | 512 特徵→Ridge→四項營養 | 512→256→64→4 |",
             "| 重量×密度 | Ridge→總重＋四項每克營養→相乘 | 512→256→64→5→相乘 |",
             "| 食材鏈 | Logistic→[影像、機率]→Ridge 比例，另以 Ridge 估總重 | 相同 Logistic→[影像、機率]→NN 比例，另以 NN 估總重 |", "",
             "兩種食材鏈均將比例限制為非負且和為 1，訓練未出現食材的比例設為 0，再依預測總重分配食材重量、查同一營養表加總。食材分類仍用 Logistic，故命名為 Logistic＋NN 食材鏈，不能稱為整條皆為 NN。", "",
             "## 執行前固定的設定", "",
             "- 共用原圖 ResNet-18 的 512 特徵、2,753 份 train 餐點與原五折。未使用旋轉、鏡射或推論平均；不讀取 test 特徵。",
             "- 食材機率：C=1 的 Logistic。訓練使用外層訓練資料內的四折 cross-fitting 機率；驗證機率由只看外層訓練資料的分類器產生。兩個家族共用已核對雜湊、ID、食材欄序和群組的快取。",
             "- Ridge α=1000，保留標準平方誤差＋L2。直接與分解 Ridge 本輪重新計算此固定 α，不拿舊的最佳 α 混成同設定實驗。",
             "- NN 比例網路 1067→256→64→555；總重網路 512→256→64→1。隱藏層使用 ReLU、Dropout=0.2；Adam lr=0.001、weight decay=0.01、batch=256。",
             "- 100 epochs、三個種子 42／43／44，各折實際初始化種子加 100×折次。這 15 次新擬合沿用既有 NN 設定，未做新參數搜尋、early stopping 或挑選最佳 epoch。",
             "- NN 損失＝0.5×標準化總重 MSE＋0.5×訓練曾出現食材的標準化比例 MSE＋1×最終四項營養標準化 MAE。前兩項等權避免 555 個比例輸出淹沒一個總重輸出。這是明確固定的設計，未聲稱已證明該權重最佳。",
             "- 所有 scaler、比例平均 fallback、出現過的食材及營養尺度只由當折訓練資料建立。每 5 epochs 記錄 train／validation；監看結果不改變擬合。",
             "- 直接、分解 NN 重用已核對設定、雜湊與餐點 ID 的原圖 100-epoch、λ=1 結果，不額外重訓。", "",
             "## 結果", "",
             "S 先各折以訓練營養標準差計算，再對五折和三種子等權平均。MAE／RMSE 先每個種子串接五折全部餐點計算，再平均種子；Ridge 重複列種子只為配對，不增加樣本數。", "",
             "| 方法 | S ↓ | 熱量 MAE | 熱量 RMSE | 脂肪 MAE | 碳水 MAE | 蛋白質 MAE |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    labels = {"ridge_direct": "直接 Ridge", "ridge_density_mass": "分解 Ridge", "ridge_ingredient": "Logistic＋Ridge 食材鏈",
              "nn_direct": "直接 NN", "nn_density_mass": "分解 NN", "nn_ingredient": "Logistic＋NN 食材鏈"}
    for name in MODELS:
        row = by_model[name]
        v = row["pooled_oof"]
        lines.append(f"| {labels[name]} | {row['mean_fold_S']:.4f} | {v['calories_mae']:.2f} | {v['calories_rmse']:.2f} | {v['fat_g_mae']:.2f} | {v['carb_g_mae']:.2f} | {v['protein_g_mae']:.2f} |")
    lines += ["", "熱量單位 kcal，其餘三項營養單位 g。", "", "![六組方法](six_model_comparison.png)", "",
              "![食材 NN 訓練驗證曲線](ingredient_nn_learning_curves.png)", "",
              "細線為各折三種子的平均，粗線為全部折與種子平均；曲線不是獨立 test，虛線為固定 Ridge 食材鏈的平均折驗證誤差。", "",
              "## 配對差與事後探索性推論", "",
              "本輪完成後額外彙整 S 的三個對照：NN 食材鏈分別與 Ridge 食材鏈、直接 NN、分解 NN 比較。先在同折平均三種子，再對五個折差作群組比例修正的近似 t 推論，df=4；三項 p 一起作 Holm 校正。區間是各別 95% 區間，並非同時區間。", "",
              "| NN 食材鏈相對於 | S 改善率 | 改善折數 | 差值 95% 近似區間 | Holm p |",
              "|---|---:|---:|---|---:|"]
    for row in comparisons:
        reference = row["comparison"].removeprefix("nn_ingredient_minus_")
        lines.append(f"| {labels[reference]} | {row['improvement_percent']:.2f}% | {row['improved_folds']}/5 | [{row['ci_lower']:.4f}, {row['ci_upper']:.4f}] | {row['holm_p']:.4g} |")
    lines += ["", "差值定義為 NN 食材鏈減比較模型，負值表示 NN 食材鏈誤差較小。這是單次分組五折的事後近似分析，訓練折重疊且資料已反覆用於開發，無法提供新的獨立驗證，也不能把種子當成 15 份獨立資料。餐點數比例修正的敏感度另見 inference.json。", "",
              "## 能說與尚未驗證的部分", "",
              "本輪補齊三條路徑×兩種回歸家族的受控固定設定比較。相同特徵、原圖、切分和評估指標使表格可以比較，但食材鏈額外使用食材標註，NN 也增加中間／最終聯合損失，故不能聲稱是純架構因果效果。新 NN 食材鏈尚未進行與既有方法同規模的巢狀調參，也未在新的獨立 test 評估。原先 27 組 Ridge 搜尋與三倍資料實驗繼續保留，不能以本表覆寫為相同調參程序。", "",
              "## 重現與本機產物", "", "```powershell",
              ".venv/Scripts/python.exe -X utf8 scripts/run_ingredient_head_comparison.py --cpu-threads 2",
              ".venv/Scripts/python.exe -X utf8 scripts/summarize_ingredient_head_comparison.py", "```", "",
              "先準備原資料、原五折、ingredient_proportion 的 cross-fit 快取，以及 nn_augmentation 原圖條件的結果；缺失或設定／雜湊不符時程式停止，不靜默混用新舊資料。", "",
              "plan.json 在新擬合前寫入，summary.json 保存來源與 15 次模型稽核；本機 fold_metrics.csv、learning_curves.csv、.local/ingredient_head_comparison/oof.npz 和模型供後續報告分析。CSV、NPZ 和模型不上 Git。"]
    (dest / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return inference
