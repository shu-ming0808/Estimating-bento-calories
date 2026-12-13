"""Report original N versus augmented 3N images at the fixed 100-epoch endpoint."""
from pathlib import Path
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nutrition5k.loss_alignment import corrected_interval, holm_adjust
from nutrition5k.project_paths import sha256_file, write_json

DEST = ROOT / "result/nn_augmentation"


def main():
    source = DEST / "checkpoint_metrics.csv"
    frame = pd.read_csv(source)
    frame = frame.loc[frame.checkpoint.eq("epoch_100") & frame.evaluation_split.eq("validation")]
    cohort = pd.read_csv(ROOT / "docs/provenance/week1/cohort.csv").query("split == 'train'")
    analysis = json.loads((DEST / "analysis.json").read_text(encoding="utf-8"))
    rows, intervals, paired = [], [], []
    for kind in ("direct", "density_mass"):
        for metric in ("standardized_nutrient_mae", "calories_rmse"):
            selected = frame.loc[frame.kind.eq(kind)]
            if len(selected) != 30 or selected.duplicated(["outer_fold", "condition", "seed"]).any():
                raise ValueError("Expected 5 folds x 2 training conditions x 3 seeds")
            for _, part in selected.groupby(["outer_fold", "condition"]):
                if set(part.seed) != {42, 43, 44}:
                    raise ValueError("Incomplete paired seeds")
            fold = selected.groupby(["outer_fold", "condition"])[metric].mean().unstack()
            difference = fold.rotation_reflection-fold.original
            ratios, row_ratios = [], []
            for outer in fold.index:
                fit, val = cohort.loc[cohort.validation_fold.ne(outer)], cohort.loc[cohort.validation_fold.eq(outer)]
                ratios.append(val.group_id.nunique()/fit.group_id.nunique())
                row_ratios.append(len(val)/len(fit))
                paired.append({"kind": kind, "metric": metric, "fold": int(outer),
                               "original": float(fold.loc[outer, "original"]),
                               "tripled": float(fold.loc[outer, "rotation_reflection"]),
                               "difference": float(difference.loc[outer])})
            values = {}
            for condition in ("original", "rotation_reflection"):
                matches = [r for r in analysis["checkpoints"] if r["kind"] == kind and r["condition"] == condition
                           and r["checkpoint"] == "epoch_100" and r["evaluation_split"] == "validation"]
                if len(matches) != 1:
                    raise ValueError("Missing pooled full-epoch result")
                values[condition] = matches[0][metric]
            baseline, augmented = values["original"], values["rotation_reflection"]
            rows.append({"kind": kind, "metric": metric, "original": baseline, "tripled": augmented,
                         "improvement_percent": 100*(baseline-augmented)/baseline})
            for label, ratio in (("group_ratio", ratios), ("row_ratio_sensitivity", row_ratios)):
                result = corrected_interval(difference, ratio)
                se = np.sqrt((1/5+np.mean(ratio))*np.var(difference, ddof=1))
                np.testing.assert_allclose(result["p_two_sided"], 2*stats.t.sf(abs(np.mean(difference)/se), 4))
                intervals.append({"kind": kind, "metric": metric, "analysis": label, **result})
    for label in ("group_ratio", "row_ratio_sensitivity"):
        selected = [r for r in intervals if r["analysis"] == label]
        for row, adjusted in zip(selected, holm_adjust([r["p_two_sided"] for r in selected])):
            row["p_holm_4"] = float(adjusted)
            row["reject_at_005"] = bool(adjusted < .05)
    payload = {"scope": "User-requested report: N original images versus N originals + N rotations + N reflections, 100 epochs per group",
        "report_scope_revision": "Post-hoc report narrowed by user request on 2026-12-13. No new training. Historical broader inference is preserved unchanged.",
        "images_per_dish": {"original": 1, "tripled": 3}, "independent_train_dishes": 2753,
        "folds": 5, "seeds": [42, 43, 44], "training_epochs": 100,
        "loss": "Existing MSE plus final standardized nutrient MAE, lambda=1; not a newly trained pure-MAE model",
        "validation": "Same original-image validation dishes; split before augmentation; no TTA or official test",
        "family": "2 NN methods x 2 validation metrics = 4 two-sided tests, Holm-adjusted together",
        "inference": "Average 3 seeds within each of 5 folds, approximate corrected paired t with df4 and group ratio; original-dish ratio sensitivity",
        "limitations": "Exploratory post-hoc scope change; approximate grouped-fold inference; Holm4 does not erase prior development or broader comparisons",
        "source_hashes": {"checkpoint_metrics.csv": sha256_file(source), "analysis.json": sha256_file(DEST / "analysis.json"),
                          "historical_inference.json": sha256_file(DEST / "inference.json")},
        "results": rows, "intervals": intervals, "paired_folds": paired}
    write_json(DEST / "tripled_data_report.json", payload)
    font = Path("C:/Windows/Fonts/msjh.ttc")
    plt.rcParams.update({"font.family": FontProperties(fname=str(font)).get_name(), "axes.unicode_minus": False,
                         "axes.spines.top": False, "axes.spines.right": False, "font.size": 12})
    fig, axes = plt.subplots(1, 2, figsize=(12, 3.8))
    for ax, metric, title in zip(axes, ("standardized_nutrient_mae", "calories_rmse"),
                                  ("四項營養標準化 MAE 差", "熱量 RMSE 差（kcal）")):
        for y, kind in enumerate(("direct", "density_mass")):
            result = next(r for r in intervals if r["kind"] == kind and r["metric"] == metric and r["analysis"] == "group_ratio")
            ax.errorbar(result["mean_difference"], y,
                xerr=[[result["mean_difference"]-result["ci_lower"]], [result["ci_upper"]-result["mean_difference"]]],
                fmt="o", capsize=3, color="#536477")
            ax.text(.97, y+.18, f"Holm p={result['p_holm_4']:.4f}", transform=ax.get_yaxis_transform(), ha="right", fontsize=10)
        ax.set_yticks((0, 1), ("直接 NN", "分解 NN"))
        ax.set_ylim(1.4, -.4)
        ax.axvline(0, color=".5", linestyle="--", linewidth=.8)
        ax.set_title(title, fontsize=12)
        ax.set_xlabel("三倍影像組 - 原始影像組", fontsize=11)
        ax.grid(axis="x", color=".9")
    fig.suptitle("原始 N 張與增強 3N 張：兩組均訓練 100 epochs", fontsize=14)
    fig.text(.5, .025, "負值有利於三倍影像組。線為個別近似 95% 區間；顯著性依四項 Holm 校正 p 值判斷。探索性分析。", ha="center", fontsize=10)
    fig.tight_layout(rect=(0, .10, 1, .90), w_pad=3)
    fig.savefig(DEST / "tripled_data_inference.png", dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(pd.DataFrame(rows).to_string(index=False))
    print([(r["kind"], r["metric"], r["p_holm_4"]) for r in intervals if r["analysis"] == "group_ratio"])


if __name__ == "__main__":
    main()
