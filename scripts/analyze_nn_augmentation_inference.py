"""Post-hoc paired inference for NN augmentation; seeds are averaged within fold."""
from pathlib import Path
import json
import sys

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nutrition5k.loss_alignment import corrected_interval, holm_adjust
from nutrition5k.project_paths import sha256_file, write_json

DEST = ROOT / "result/nn_augmentation"
METRICS = ("standardized_nutrient_mae", "calories_rmse")


def main():
    # This specification is a retrospective analysis request, not a preregistration.
    specification = {
        "scope": "Post-hoc exploratory inference requested after learning curves were reviewed; no refitting or test use",
        "contrasts": "Augmented minus original within each NN architecture, not an architecture superiority test",
        "family": "2 architectures x 2 checkpoints x 2 metrics = 8 two-sided tests; one Holm family",
        "architectures": ["direct", "density_mass"], "checkpoints": ["epoch_100", "matched_updates"],
        "metrics": list(METRICS), "alpha": .05,
        "hypotheses": "H0: mean paired fold error difference = 0; H1: nonzero",
        "pairing": "Mean of 3 training seeds within fold, then 5 paired folds; seeds are not independent observations",
        "inference": "Approximate Nadeau-Bengio corrected resampled t; df=4; group-count validation/training ratio",
        "sensitivity": "Replace group-count ratio by original dish-count ratio; same family of 8",
        "relative_improvement": "100 * (pooled OOF baseline error - pooled OOF augmented error) / baseline; separate from equal-fold paired test",
        "intervals": "Individual 95% corrected intervals for absolute paired differences, not simultaneous intervals",
        "limitations": "Single fixed grouped five-fold run; approximate extension to proxy groups and nonlinear fold RMSE; prior model development and post-hoc choice remain uncorrected",
        "source_hashes": {"checkpoint_metrics.csv": sha256_file(DEST / "checkpoint_metrics.csv"),
                          "analysis.json": sha256_file(DEST / "analysis.json"),
                          "cohort.csv": sha256_file(ROOT / "docs/provenance/week1/cohort.csv")}}
    write_json(DEST / "inference_plan.json", specification)
    detail = pd.read_csv(DEST / "checkpoint_metrics.csv")
    cohort = pd.read_csv(ROOT / "docs/provenance/week1/cohort.csv").query("split == 'train'")
    summaries = json.loads((DEST / "analysis.json").read_text(encoding="utf-8"))["checkpoints"]
    if cohort.dish_id.duplicated().any() or cohort.groupby("group_id").validation_fold.nunique().max() != 1:
        raise ValueError("Invalid original training cohort")
    intervals, paired_rows, improvements = [], [], []
    for kind in specification["architectures"]:
        for checkpoint in specification["checkpoints"]:
            for metric in METRICS:
                selected = detail.loc[detail.kind.eq(kind) & detail.checkpoint.eq(checkpoint)
                                      & detail.evaluation_split.eq("validation")]
                if len(selected) != 30 or selected.duplicated(["outer_fold", "condition", "seed"]).any():
                    raise ValueError("Expected 5 folds x 2 conditions x 3 seeds")
                for _, part in selected.groupby(["outer_fold", "condition"]):
                    if set(part.seed) != {42, 43, 44}:
                        raise ValueError("Incomplete paired training seeds")
                fold = selected.groupby(["outer_fold", "condition"])[metric].mean().unstack("condition")
                if set(fold.index) != set(range(5)):
                    raise ValueError("Incomplete five folds")
                differences = fold.rotation_reflection-fold.original
                ratios, row_ratios = [], []
                for outer in fold.index:
                    fit = cohort.loc[cohort.validation_fold.ne(outer)]
                    val = cohort.loc[cohort.validation_fold.eq(outer)]
                    ratio = val.group_id.nunique()/fit.group_id.nunique()
                    row_ratio = len(val)/len(fit)
                    ratios.append(ratio)
                    row_ratios.append(row_ratio)
                    paired_rows.append({"kind": kind, "checkpoint": checkpoint, "metric": metric,
                        "outer_fold": int(outer), "baseline": float(fold.loc[outer, "original"]),
                        "augmented": float(fold.loc[outer, "rotation_reflection"]),
                        "difference": float(differences.loc[outer]), "group_ratio": ratio, "row_ratio": row_ratio})
                for analysis, ratio in (("group_ratio", ratios), ("row_ratio_sensitivity", row_ratios)):
                    result = corrected_interval(differences, ratio)
                    # Independent calculation guards against accidental use of 15 seeds as n.
                    se = np.sqrt((1/5+np.mean(ratio))*np.var(differences, ddof=1))
                    np.testing.assert_allclose(result["p_two_sided"], 2*stats.t.sf(abs(np.mean(differences)/se), 4))
                    intervals.append({"kind": kind, "checkpoint": checkpoint, "metric": metric,
                                      "analysis": analysis, **result})
                values = {}
                for condition in ("original", "rotation_reflection"):
                    match = [r for r in summaries if r["kind"] == kind and r["checkpoint"] == checkpoint
                             and r["condition"] == condition and r["evaluation_split"] == "validation"]
                    if len(match) != 1:
                        raise ValueError("Missing pooled summary")
                    values[condition] = match[0][metric]
                baseline, augmented = values["original"], values["rotation_reflection"]
                improvements.append({"kind": kind, "checkpoint": checkpoint, "metric": metric,
                    "baseline": baseline, "augmented": augmented,
                    "relative_improvement_percent": 100*(baseline-augmented)/baseline,
                    "folds_improved": int((differences < 0).sum())})
    for analysis in ("group_ratio", "row_ratio_sensitivity"):
        selected = [r for r in intervals if r["analysis"] == analysis]
        adjusted = holm_adjust([r["p_two_sided"] for r in selected])
        for row, p in zip(selected, adjusted):
            row["p_holm_8"] = float(p)
            row["reject_at_005"] = bool(p < .05)
    pd.DataFrame(paired_rows).to_csv(DEST / "inference_paired_folds.csv", index=False, float_format="%.12f")
    write_json(DEST / "inference.json", {"specification": specification, "improvements": improvements,
        "intervals": intervals, "paired_fold_differences": paired_rows,
        "source_reference": "https://proceedings.neurips.cc/paper_files/paper/1999/file/7d12b66d3df6af8d429c1a357d8b9e1a-Paper.pdf"})
    for value in improvements:
        result = next(r for r in intervals if r["analysis"] == "group_ratio" and all(r[k] == value[k] for k in ("kind", "checkpoint", "metric")))
        print(f"{value['kind']:12} {value['checkpoint']:15} {value['metric']:26} "
              f"improvement={value['relative_improvement_percent']:+.3f}% p={result['p_two_sided']:.6f} "
              f"Holm8={result['p_holm_8']:.6f} CI=[{result['ci_lower']:.6f},{result['ci_upper']:.6f}]")


if __name__ == "__main__":
    main()
