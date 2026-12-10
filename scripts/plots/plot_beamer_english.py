"""Create English plot assets for the plain Madrid Beamer deck."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "presentation/beamer/figures"
OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False,
                     "axes.spines.right": False, "axes.axisbelow": True})


def save(fig, name):
    fig.savefig(OUT / name, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


train = pd.read_csv(ROOT / "data/processed/manifest.csv")
train = train.loc[train.split.eq("train")]
assert len(train) == 2753
fig, axes = plt.subplots(1, 2, figsize=(10.2, 3.4))
axes[0].hist(train.calories, bins=38, color="#6b6b6b", edgecolor="white")
axes[0].axvline(train.calories.median(), color="black", ls="--", lw=1)
axes[0].set(xlabel="Meal calories (kcal)", ylabel="Number of meals", title="(a) Calorie distribution")
axes[1].scatter(train.mass_g, train.calories, s=8, alpha=.25, color="#303030", linewidths=0)
axes[1].set(xlabel="Meal mass (g)", ylabel="Meal calories (kcal)", title="(b) Mass vs. calories")
for ax in axes:
    ax.grid(axis="y", color="#e5e5e5", lw=.6)
fig.tight_layout()
save(fig, "data_eda.png")

pred = pd.read_csv(ROOT / "result/final_test/predictions.csv")
pred = pred.loc[pred.split.eq("test")]
fig, axes = plt.subplots(1, 2, figsize=(10.2, 3.3), sharex=True, sharey=True)
for ax, (key, title) in zip(axes, (("nn_direct", "Direct NN"), ("nn_density_mass", "Mass x density NN"))):
    data = pred.loc[pred.model.eq(key)]
    assert len(data) == 506
    ax.scatter(data.true_calories, data.pred_calories - data.true_calories,
               s=9, alpha=.27, color="#303030", linewidths=0)
    ax.axhline(0, color="black", lw=.8)
    ax.axvline(376.53, color="#777777", ls="--", lw=.8)
    ax.set(xlabel="True calories (kcal)", title=title)
    ax.grid(axis="y", color="#e5e5e5", lw=.6)
axes[0].set_ylabel("Prediction - truth (kcal)")
fig.tight_layout()
save(fig, "test_nn_residuals.png")

inference = pd.read_csv(ROOT / "result/architecture_comparison/inference.csv")
labels = (("architecture_original", "Mass x density - direct\n(original loss)"),
          ("architecture_aligned", "Mass x density - direct\n(aligned loss)"),
          ("loss_direct", "Aligned - original loss\n(direct NN)"),
          ("loss_interaction", "Difference in loss gains\n(between architectures)"))
fig, ax = plt.subplots(figsize=(9.4, 3.7))
for y, (key, label) in enumerate(labels[::-1]):
    row = inference.loc[(inference.contrast.eq(key)) &
                        (inference.analysis.eq("primary_group_ratio"))].iloc[0]
    point = row.mean_difference
    ax.errorbar(point, y, xerr=[[point-row.ci_lower], [row.ci_upper-point]],
                fmt="o", color="#252525", capsize=2)
    ax.text(row.ci_upper + .002, y, f"Holm p={row.p_holm_four_contrasts:.3f}",
            va="center", fontsize=8)
ax.axvline(0, color="#777777", ls="--", lw=.8)
ax.set_yticks(range(4), [name for _, name in labels[::-1]])
ax.set_xlabel("Paired difference in standardized MAE (negative favors first method)")
ax.set_xlim(-.032, .064)
ax.grid(axis="x", color="#e8e8e8", lw=.6)
fig.tight_layout()
save(fig, "paired_architecture_inference.png")

fig, ax = plt.subplots(figsize=(8.8, 3.7))
names = ("Direct NN", "Mass x density NN", "Ingredient chain")
early = (132.79, 146.60, 261.01)
current = (132.79, 140.95, 141.93)
x = np.arange(3)
w = .32
bars1 = ax.bar(x-w/2, early, width=w, color="#777777", label="Initial version")
bars2 = ax.bar(x+w/2, current, width=w, color="#273c9a", label="Before augmentation")
for bars in (bars1, bars2):
    ax.bar_label(bars, fmt="%.2f", padding=2, fontsize=8)
ax.set_xticks(x, names)
ax.set_ylabel("Calorie RMSE (kcal)")
ax.set_ylim(0, 295)
ax.grid(axis="y", color="#e8e8e8", lw=.6)
ax.legend(frameon=False, loc="upper left")
fig.tight_layout()
save(fig, "rmse_comparison.png")
print(OUT)
