"""Readable A4 figures, separating historical test/repeated CV from the new chain.

This script only plots saved predictions/results. It never fits a model or reads
test images/features. Run without --desktop-dir for repository assets only.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "latex/figures"
COLOR = {"ridge": "#777777", "nn": "#243b83"}
OUTPUTS = []


def save(fig, name):
    fig.savefig(OUT / name, dpi=320, bbox_inches="tight", pad_inches=.10, facecolor="white")
    plt.close(fig)
    OUTPUTS.append(name)


def setup():
    font = Path("C:/Windows/Fonts/msjh.ttc")
    if not font.exists():
        raise FileNotFoundError("Chinese figure font missing: " + str(font))
    plt.rcParams.update({"font.family": FontProperties(fname=str(font)).get_name(),
                         "font.size": 11, "axes.titlesize": 12, "axes.labelsize": 11,
                         "xtick.labelsize": 10, "ytick.labelsize": 10,
                         "axes.unicode_minus": False, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.axisbelow": True})


def comparison(summary):
    by_name = {row["model"]: row for row in summary["metrics"]}
    fig, ax = plt.subplots(figsize=(8.7, 4.2), layout="constrained")
    x = np.arange(3)
    for offset, family, label in ((-.18, "ridge", "Ridge 回歸頭"), (.18, "nn", "NN 回歸頭")):
        values = [by_name[f"{family}_{kind}"]["pooled_oof"]["calories_rmse"]
                  for kind in ("direct", "density_mass", "ingredient")]
        bars = ax.bar(x + offset, values, width=.34, color=COLOR[family], label=label)
        ax.bar_label(bars, labels=[f"{v:.2f}" for v in values], padding=4, fontsize=11)
    ax.set_xticks(x, ["直接預測", "重量 × 營養密度", "食材比例鏈"])
    ax.set(ylabel="熱量折外 RMSE（kcal）", ylim=(0, 195))
    ax.set_yticks([0, 40, 80, 120, 160])
    ax.legend(loc="upper center", ncols=2, frameon=False)
    ax.grid(axis="y", color=".90", lw=.6)
    save(fig, "comparison_method.png")


def historical():
    fig, ax = plt.subplots(figsize=(8.7, 4.2), layout="constrained")
    for offset, values, label, color in ((-.18, [132.79, 146.60, 261.01], "起始版本", "#aaaaaa"),
                                        (.18, [132.79, 140.95, 141.93], "先前改進版本", "#444444")):
        bars = ax.bar(np.arange(3) + offset, values, width=.34, color=color, label=label)
        ax.bar_label(bars, labels=[f"{v:.2f}" for v in values], padding=3, fontsize=10)
    ax.set_xticks(np.arange(3), ["直接 NN", "分解 NN", "Logistic＋Ridge 食材鏈"])
    ax.set(ylabel="熱量折外 RMSE（kcal）", ylim=(0, 315))
    ax.grid(axis="y", color=".90", lw=.6)
    ax.legend(frameon=False, ncols=2, loc="upper center")
    save(fig, "rmse_history.png")


def residuals():
    df = pd.read_csv(ROOT / "result/final_test/predictions.csv")
    df = df.loc[df.split.eq("test")]
    fig, axes = plt.subplots(1, 2, figsize=(9.3, 3.8), sharex=True, sharey=True, layout="constrained")
    for ax, (key, title) in zip(axes, (("nn_direct", "直接 NN"), ("nn_density_mass", "分解 NN"))):
        cell = df.loc[df.model.eq(key)]
        if len(cell) != 506 or cell.dish_id.duplicated().any():
            raise ValueError("Expected 506 unique previously evaluated test meals per model")
        ax.scatter(cell.true_calories, cell.pred_calories - cell.true_calories,
                   s=12, color="#303030", alpha=.32, linewidths=0)
        decorate_residual(ax, title)
    axes[0].set_ylabel("預測減真實熱量（kcal）")
    save(fig, "test_nn_residuals.png")


def decorate_residual(ax, title):
    ax.axhline(0, color=".2", lw=.9)
    ax.axvline(376.5263367, color=".5", ls="--", lw=.8)
    ax.grid(axis="y", color=".9", lw=.6)
    ax.set(xlabel="真實熱量（kcal）", title=title)


def oof_residuals():
    # One figure per dish, using the mean of three seeds for visual diagnosis only.
    with np.load(ROOT / ".local/ingredient_head_comparison/oof.npz", allow_pickle=False) as saved:
        ids, folds = saved["dish_ids"], saved["validation_fold"]
        pred = {name: saved[name].mean(axis=0)[:, 0] for name in ("nn_direct", "nn_density_mass", "nn_ingredient")}
    with np.load(ROOT / "data/features/train_resnet18.npz", allow_pickle=False) as features:
        lookup = {str(key): i for i, key in enumerate(features["dish_ids"])}
        actual = features["targets"][[lookup[str(key)] for key in ids], 0]
    if len(ids) != 2753 or set(folds) != set(range(5)):
        raise ValueError("Wrong fixed OOF cohort")
    fig, axes = plt.subplots(1, 3, figsize=(11.1, 3.8), sharex=True, sharey=True, layout="constrained")
    for ax, (key, title) in zip(axes, (("nn_direct", "直接 NN"), ("nn_density_mass", "分解 NN"),
                                     ("nn_ingredient", "Logistic＋NN 食材鏈"))):
        ax.scatter(actual, pred[key] - actual, s=7, color="#303030", alpha=.19, linewidths=0)
        decorate_residual(ax, title)
    axes[0].set_ylabel("三種子平均預測減真實（kcal）")
    save(fig, "oof_nn_residuals.png")


def forest(rows, labels, name, xlabel):
    fig, ax = plt.subplots(figsize=(9.5, 4.2 if len(rows) == 4 else 3.8))
    maximum = max(float(row["ci_upper"]) for row in rows)
    minimum = min(float(row["ci_lower"]) for row in rows)
    span = maximum - minimum
    text_x = maximum + span * .13
    for i, row in enumerate(rows):
        point, low, high = (float(row[key]) for key in ("mean_difference", "ci_lower", "ci_upper"))
        ax.errorbar(point, i, xerr=[[point-low], [high-point]], color="#333333",
                    marker="o", markersize=5, capsize=4, lw=1.4)
        p = row["holm_p"]
        ax.text(text_x, i, f"{p:.4f}", va="center", fontsize=10)
    ax.text(text_x, -.69, "Holm p", fontsize=11, ha="left")
    ax.axvline(0, color=".5", ls="--", lw=.8)
    ax.set_yticks(range(len(rows)), labels)
    ax.set(xlabel=xlabel, xlim=(minimum-span*.09, text_x+span*.26), ylim=(len(rows)-.45, -.95))
    ax.spines[["left", "right", "top"]].set_visible(False)
    ax.tick_params(axis="y", length=0, pad=10)
    ax.grid(axis="x", color=".93", lw=.6)
    fig.subplots_adjust(left=.36, bottom=.23, right=.98, top=.94)
    save(fig, name)


def paired():
    previous = pd.read_csv(ROOT / "result/architecture_comparison/inference.csv")
    previous = previous.loc[previous.analysis.eq("primary_group_ratio")].set_index("contrast")
    order = ("architecture_original", "architecture_aligned", "loss_direct", "loss_interaction")
    labels = ("原 MSE：分解 NN 減直接 NN", "新增 MAE：分解 NN 減直接 NN",
              "直接 NN：新增 MAE 減原 MSE", "分解的損失效果減直接的損失效果")
    rows = [{**previous.loc[key].to_dict(), "holm_p": previous.loc[key, "p_holm_four_contrasts"]} for key in order]
    forest(rows, labels, "paired_architecture_inference.png", "四項營養標準化 MAE 差值與個別近似 95% 區間")
    current = json.loads((ROOT / "result/ingredient_head_comparison/inference.json").read_text("utf-8"))
    labels = ("NN 食材鏈減 Ridge 食材鏈", "NN 食材鏈減直接 NN", "NN 食材鏈減分解 NN")
    forest(current["comparisons"], labels, "paired_ingredient_inference.png",
           "標準化 MAE 差值與個別近似 95% 區間（負值有利 NN 食材鏈）")


def main(desktop_dir=None):
    setup()
    OUT.mkdir(exist_ok=True)
    summary = json.loads((ROOT / "result/ingredient_head_comparison/summary.json").read_text("utf-8"))
    comparison(summary)
    historical()
    residuals()
    oof_residuals()
    paired()
    shutil.copy2(ROOT / "result/ingredient_head_comparison/ingredient_nn_learning_curves.png",
                 OUT / "ingredient_nn_learning_curves.png")
    OUTPUTS.append("ingredient_nn_learning_curves.png")
    if desktop_dir is not None:
        desktop_dir.mkdir(parents=True, exist_ok=True)
        figures = desktop_dir / "figures"
        figures.mkdir(exist_ok=True)
        # Include supporting existing assets, so the folder matches the user's figures/.
        for source in OUT.glob("*.png"):
            shutil.copy2(source, figures / source.name)
        for name in ("resnet_skip_notes.jpg", "error_diagnosis_notes.jpg"):
            source = ROOT / "presentation/beamer/figures" / name
            if source.exists():
                shutil.copy2(source, figures / name)
        shutil.copy2(figures / "comparison_method.png", figures / "rmse_comparison.png")
        (desktop_dir / "圖片說明.txt").write_text(
            "上傳 figures 資料夾至 Overleaf；檔名沿用圖檔參照。\n\n"
            "comparison_method.png（亦另存 rmse_comparison.png）：新增 NN 食材鏈後，三條路徑×Ridge／NN 的固定設定熱量 OOF RMSE；2,753 筆原圖 train，五折。\n"
            "rmse_history.png：先前起始／改進版本，保留調參歷程；數字不是最新六組比較。\n"
            "test_nn_residuals.png：首次 506 筆保留測試，只含當時已凍結的直接／分解 NN；沒有新增 NN 食材鏈 test。\n"
            "oof_nn_residuals.png：原五折 2,753 筆餐點，直接／分解／食材 NN；每餐三種子平均預測的診斷圖，並非表格的逐種子 RMSE。\n"
            "paired_architecture_inference.png：既有 25 折損失／架構比較，四對照 Holm；沒有補造食材鏈 25 折結果。\n"
            "paired_ingredient_inference.png：新增 NN 食材鏈的五折 S 配對比較，先平均種子，三對照 Holm；事後近似探索。\n"
            "ingredient_nn_learning_curves.png：食材 NN 訓練／驗證曲線，固定 100 epochs，未按曲線選 epoch。\n\n"
            "其餘 PNG 是既有資料／架構圖的支援檔。表格採原生 LaTeX，貼在對話回覆。\n",
            encoding="utf-8")
    print("Updated:", ", ".join(OUTPUTS))
    if desktop_dir is not None:
        print("Desktop export:", desktop_dir)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--desktop-dir", type=Path)
    main(parser.parse_args().desktop_dir)
