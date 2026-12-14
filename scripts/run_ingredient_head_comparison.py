"""Compare Logistic+Ridge with Logistic+NN ingredient chains on frozen features."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from nutrition5k.ingredient_head_comparison import run_comparison

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu-threads", type=int, default=2)
    args = parser.parse_args()
    report = run_comparison(cpu_threads=args.cpu_threads)
    for row in report["metrics"]:
        print(f"{row['model']}: S={row['mean_fold_S']:.4f}, "
              f"OOF kcal RMSE={row['pooled_oof']['calories_rmse']:.2f}")
