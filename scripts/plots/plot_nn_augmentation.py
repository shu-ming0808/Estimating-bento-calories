"""Analyze and plot the saved NN augmentation experiment; never load test data."""
from pathlib import Path
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from nutrition5k.nn_augmentation_analysis import METRICS, average_seeds, pool_folds, speed_metrics
from nutrition5k.project_paths import write_json

DEST = ROOT / "result/nn_augmentation"
KINDS = (("direct", "直接 NN"), ("density_mass", "分解 NN（重量 × 營養密度）"))
CONDITIONS = (("original", "原圖訓練", "#536477"),
              ("rotation_reflection", "旋轉＋鏡射訓練", "#b45f20"))


def plot_curves(frame, mode):
    extra = ("updates", "optimization_seconds")
    if mode == "updates":
        # The exact matched snapshot supplements epoch-end observations.
        selected = frame.loc[frame.updates.le(900)].copy()
        selected["point"] = selected.updates
        keys = ["kind", "condition", "seed", "point", "evaluation_split"]
    else:
        selected = frame.loc[frame.epoch_end].copy()
        selected["point"] = selected.epoch
        keys = ["kind", "condition", "seed", "point", "evaluation_split"]
    pooled = pool_folds(selected, keys, extra)
    curves = average_seeds(pooled, [k for k in keys if k != "seed"], (*METRICS, *extra))
    fig, axes = plt.subplots(2, 2, figsize=(12, 7.6), sharex=False, sharey="col")
    for row, (kind, title) in enumerate(KINDS):
        for col, (metric, ylabel) in enumerate((("standardized_nutrient_mae", "四項營養標準化 MAE"),
                                                ("calories_rmse", "熱量 RMSE（kcal）"))):
            ax = axes[row, col]
            for condition, label, color in CONDITIONS:
                for split, split_label, style in (("train", "訓練", "--"), ("validation", "驗證", "-")):
                    part = curves.loc[curves.kind.eq(kind) & curves.condition.eq(condition)
                                      & curves.evaluation_split.eq(split)].sort_values("point")
                    x = part.optimization_seconds if mode == "time" else part.point
                    ax.plot(x, part[metric], color=color, linestyle=style, linewidth=1.7,
                            label=f"{label}：{split_label}")
                    if split == "validation":
                        ax.fill_between(x, part[metric]-part[metric+"_seed_sd"],
                                        part[metric]+part[metric+"_seed_sd"], color=color, alpha=.10, linewidth=0)
            ax.set_title(title, pad=10)
            ax.set_ylabel(ylabel)
            ax.grid(axis="y", color=".88", linewidth=.6)
            ax.set_axisbelow(True)
            ax.set_xlabel({"epoch": "Epoch（增強組每輪處理三倍影像）", "updates": "Optimizer 更新次數",
                           "time": "平均最佳化耗時（秒，不含評分與抽特徵）"}[mode])
            ax.set_xlim(left=0)
            if mode == "updates":
                ax.set_xlim(0, 900)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(.5, .945), ncols=2, frameon=False, fontsize=10)
    fig.suptitle({"epoch": "影像增強對 NN 學習曲線的影響：相同 epochs", "updates": "影像增強對 NN 學習曲線的影響：相同更新預算",
                  "time": "影像增強對 NN 學習曲線的影響：最佳化耗時"}[mode], fontsize=15, y=.99)
    fig.text(.5, .018, "五折先彙整，再平均三個初始化；陰影為初始化 SD，非信賴區間。訓練／驗證均以原圖、關閉 Dropout 評分。",
             ha="center", fontsize=9)
    fig.tight_layout(rect=(0, .045, 1, .93), h_pad=2.0, w_pad=2)
    path = DEST / f"curves_{mode}.png"
    fig.savefig(path, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def plot_validation_detail(frame):
    fig, axes = plt.subplots(2, 2, figsize=(12, 7.6), sharey="row")
    for row, (kind, title) in enumerate(KINDS):
        for col, mode in enumerate(("epoch", "updates")):
            selected = frame.loc[frame.evaluation_split.eq("validation") & frame.kind.eq(kind)].copy()
            if mode == "epoch":
                selected = selected.loc[selected.epoch_end & selected.epoch.ge(5)]
                selected["point"] = selected.epoch
            else:
                selected = selected.loc[selected.updates.between(90, 900)]
                selected["point"] = selected.updates
            keys = ["kind", "condition", "seed", "point", "evaluation_split"]
            pooled = pool_folds(selected, keys)
            curves = average_seeds(pooled, [k for k in keys if k != "seed"])
            ax = axes[row, col]
            for condition, label, color in CONDITIONS:
                part = curves.loc[curves.condition.eq(condition)].sort_values("point")
                value, sd = part.standardized_nutrient_mae, part.standardized_nutrient_mae_seed_sd
                ax.plot(part.point, value, color=color, linewidth=1.7, label=label)
                ax.fill_between(part.point, value-sd, value+sd, color=color, alpha=.12, linewidth=0)
            ax.set_title(title)
            ax.set_ylabel("驗證：四項營養標準化 MAE")
            ax.set_xlabel("Epoch（5–100）" if mode == "epoch" else "Optimizer 更新次數（90–900）")
            ax.set_xlim((5, 100) if mode == "epoch" else (90, 900))
            ax.grid(axis="y", color=".88", linewidth=.6)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(.5, .94), ncols=2, frameon=False)
    fig.suptitle("驗證曲線放大：相同 epochs 與相同更新預算", fontsize=15, y=.99)
    fig.text(.5, .018, "僅放大初期下降後的區段；完整起點與訓練曲線見另外三圖。陰影為三個初始化 SD，非信賴區間。",
             ha="center", fontsize=9)
    fig.tight_layout(rect=(0, .045, 1, .94), h_pad=2.0, w_pad=2)
    fig.savefig(DEST / "validation_detail.png", dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main():
    font = Path("C:/Windows/Fonts/msjh.ttc")
    plt.rcParams.update({"font.family": FontProperties(fname=str(font)).get_name() if font.exists() else "DejaVu Sans",
                         "axes.unicode_minus": False, "axes.spines.top": False, "axes.spines.right": False,
                         "font.size": 10})
    report = json.loads((DEST / "summary.json").read_text(encoding="utf-8"))
    if report["completed_fits"] != 60 or report["official_test_features_loaded"]:
        raise ValueError("Incomplete or unexpected experiment scope")
    detail = pd.read_csv(DEST / "epoch_metrics.csv")
    checkpoint = pd.read_csv(DEST / "checkpoint_metrics.csv")
    keys = ["kind", "condition", "checkpoint", "evaluation_split", "seed"]
    pooled = pool_folds(checkpoint, keys)
    summary = average_seeds(pooled, [k for k in keys if k != "seed"])
    summary.to_csv(DEST / "checkpoint_summary.csv", index=False, float_format="%.10f")
    speed = speed_metrics(detail, report["runs"])
    pd.DataFrame(speed).to_csv(DEST / "speed_metrics.csv", index=False, float_format="%.10f")
    contrasts = []
    for (kind, point, split), part in pooled.groupby(["kind", "checkpoint", "evaluation_split"]):
        plain = part.loc[part.condition.eq("original")].set_index("seed")
        aug = part.loc[part.condition.eq("rotation_reflection")].set_index("seed")
        differences = aug[list(METRICS)]-plain[list(METRICS)]
        contrasts.append({"kind": kind, "checkpoint": point, "evaluation_split": split,
                          **{metric: {"mean_difference": float(differences[metric].mean()),
                                      "seed_sd": float(differences[metric].std(ddof=1))} for metric in METRICS}})
    directions = []
    for (kind, point), part in checkpoint.loc[checkpoint.evaluation_split.eq("validation")].groupby(["kind", "checkpoint"]):
        fold = part.groupby(["condition", "outer_fold"])["standardized_nutrient_mae"].mean().unstack("condition")
        diff = fold.rotation_reflection-fold.original
        directions.append({"kind": kind, "checkpoint": point, "improved_folds": int((diff < 0).sum()),
                           "fold_differences": {str(int(f)): float(d) for f, d in diff.items()}})
    times = []
    for (kind, condition), part in pd.DataFrame(speed).groupby(["kind", "condition"]):
        times.append({"kind": kind, "condition": condition,
                      **{name: float(part[name].mean()) for name in
                         ("normalized_auc_s", "normalized_auc_calorie_rmse", "matched_samples_seen", "matched_optimization_seconds",
                          "full_optimization_seconds", "full_wall_seconds", "full_updates")}})
    write_json(DEST / "analysis.json", {"scope": "Descriptive comparison; no checkpoint/model selection or new test evaluation",
        "seed_summary": "Pool five folds within seed (RMSE from weighted squared errors), then mean and sample SD of three seeds; not an ensemble",
        "checkpoints": summary.to_dict(orient="records"), "paired_differences": contrasts,
        "fold_directions": directions, "speed": times,
        "speed_notes": "Descriptive AUC uses linear interpolation onto 101 common update-grid points over 0..900, not a selection metric. Updates use batch_size256 with smaller final batches, so sample counts differ slightly.",
        "one_time_transformed_feature_extraction_seconds": report["extraction"]["new_extraction_seconds"]})
    for mode in ("epoch", "updates", "time"):
        plot_curves(detail, mode)
    plot_validation_detail(detail)
    print(summary.loc[summary.evaluation_split.eq("validation"),
                      ["kind", "condition", "checkpoint", "standardized_nutrient_mae", "calories_mae", "calories_rmse"]].to_string(index=False))


if __name__ == "__main__":
    main()
