"""Run twenty paired, multiplicity-adjusted Direct NN RMSE comparisons."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from nutrition5k.direct_nn_rmse_inference import run_analysis

if __name__ == "__main__":
    report = run_analysis()
    for row in report["comparisons"]:
        print(f"{row['endpoint']:10s} vs {row['competitor']:20s} "
              f"fold_diff={row['mean_difference']:+.4f} Holm20 p={row['holm_p_20']:.4f}")
