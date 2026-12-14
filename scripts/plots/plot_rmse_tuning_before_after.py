"""Plot the earlier search/redesign comparison, separately from six fixed heads."""
from pathlib import Path
import hashlib
import json
import shutil

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
NAME = "rmse_tuning_before_after.png"


def metric(folder, model):
    path = ROOT / "result" / folder / "summary.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    rows = report.get("metrics", report.get("nutrition_metrics"))
    matches = [row for row in rows if row["model"] == model and row["target"] == "calories"]
    if len(matches) != 1 or matches[0]["n_dishes"] != 2753:
        raise ValueError("Expected one 2,753-dish pooled OOF calorie metric")
    return matches[0]["rmse"], {"path": str(path.relative_to(ROOT).as_posix()),
                                 "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "model": model}


def main():
    before, after, provenance = [], [], []
    for kind in ("nn_direct", "nn_density_mass"):
        a, pa = metric("head_comparison", kind)
        b, pb = metric("head_tuning", kind)
        before.append(a); after.append(b); provenance.append({"before": pa, "after": pb})
    a, pa = metric("ingredient_mass", "chain")
    b, pb = metric("ingredient_proportion", "proportion_chain_features")
    before.append(a); after.append(b); provenance.append({"before": pa, "after": pb})
    gains = [100 * (a-b)/a for a, b in zip(before, after)]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.axisbelow": True})
    fig, ax = plt.subplots(figsize=(9.1, 4.0), layout="constrained")
    for offset, values, label, color in ((-.18, before, "Initial version", "#888888"),
                                        (.18, after, "After search / redesign", "#273c9a")):
        bars = ax.bar(np.arange(3) + offset, values, width=.34, color=color, label=label)
        ax.bar_label(bars, labels=[f"{v:.2f}" for v in values], padding=4, fontsize=11)
    ax.set_xticks(np.arange(3), ["Direct NN", "Mass-density NN", "Ingredient chain"])
    ax.set(ylabel="Calorie OOF RMSE (kcal)", ylim=(0, 325))
    ax.set_yticks([0, 50, 100, 150, 200, 250, 300])
    ax.grid(axis="y", color=".9", lw=.6)
    ax.legend(frameon=False, loc="upper left", ncols=2)
    output = ROOT / "presentation/beamer/figures" / NAME
    fig.savefig(output, dpi=320, bbox_inches="tight", pad_inches=.10, facecolor="white")
    plt.close(fig)
    record = {"scope": "Earlier parameter-search / ingredient-chain redesign history, not the latest fixed-setting six-head comparison",
              "labels": ["Direct NN", "Mass-density NN", "Ingredient chain"],
              "before_rmse_kcal": before, "after_rmse_kcal": after,
              "decrease_percent": gains, "n_dishes": 2753,
              "nn_initialization": "base seed 42; original grouped five-fold pooled OOF metrics",
              "ingredient_chain": "Logistic+Ridge in both versions; direct ingredient mass -> normalized shares times predicted meal mass",
              "augmentation": False, "new_training": False, "new_test_evaluation": False,
              "sources": provenance}
    destination = ROOT / "result/presentation_figures"
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "rmse_tuning_before_after.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    desktop = Path("C:/Users/User.DESKTOP-4RV84M1/Desktop/參考/figures")
    desktop.mkdir(parents=True, exist_ok=True)
    shutil.copy2(output, desktop / NAME)
    print(json.dumps({"before": before, "after": after, "decrease_percent": gains, "export": str(desktop / NAME)}, indent=2))


if __name__ == "__main__":
    main()
