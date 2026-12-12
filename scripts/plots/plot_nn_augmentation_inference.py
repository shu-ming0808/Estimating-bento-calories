"""Plot absolute paired differences and corrected intervals, not curve minima."""
from pathlib import Path
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / "result/nn_augmentation"


def main():
    data = json.loads((DEST / "inference.json").read_text(encoding="utf-8"))
    font = Path("C:/Windows/Fonts/msjh.ttc")
    plt.rcParams.update({"font.family": FontProperties(fname=str(font)).get_name(),
        "axes.unicode_minus": False, "axes.spines.top": False, "axes.spines.right": False, "font.size": 10})
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6))
    order = [("direct", "epoch_100", "直接 NN：100 epochs"),
             ("density_mass", "epoch_100", "分解 NN：100 epochs"),
             ("direct", "matched_updates", "直接 NN：900 次更新"),
             ("density_mass", "matched_updates", "分解 NN：900 次更新")]
    for ax, metric, title in zip(axes, ("standardized_nutrient_mae", "calories_rmse"),
                                 ("四項營養標準化 MAE 差", "熱量 RMSE 差（kcal）")):
        for y, (kind, checkpoint, label) in enumerate(order):
            row = next(r for r in data["intervals"] if r["analysis"] == "group_ratio"
                and r["kind"] == kind and r["checkpoint"] == checkpoint and r["metric"] == metric)
            color = "#b45f20" if row["reject_at_005"] else "#536477"
            ax.errorbar(row["mean_difference"], y,
                xerr=[[row["mean_difference"]-row["ci_lower"]], [row["ci_upper"]-row["mean_difference"]]],
                fmt="o", color=color, capsize=3, markersize=5)
            ax.text(.98, y+.18, f"Holm p={row['p_holm_8']:.4f}", transform=ax.get_yaxis_transform(),
                    ha="right", va="center", fontsize=8)
        ax.axvline(0, color=".5", linestyle="--", linewidth=.8)
        ax.set_yticks(range(4), [r[2] for r in order])
        ax.set_ylim(3.5, -.5)
        ax.set_title(title, pad=10)
        ax.set_xlabel("增強 - 原圖（負值有利於增強）")
        ax.grid(axis="x", color=".9", linewidth=.6)
    fig.suptitle("NN 影像增強：改善幅度與統計不確定性", fontsize=14)
    fig.text(.5, .02, "點為五折配對平均差；線為個別近似 95% 區間，非同時區間。p 值對八項比較作 Holm 校正；探索性分析。",
             ha="center", fontsize=9)
    fig.tight_layout(rect=(0, .07, 1, .92), w_pad=3)
    fig.savefig(DEST / "paired_inference.png", dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
