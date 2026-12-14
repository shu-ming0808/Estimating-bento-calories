"""Write tables, learning curves and post-hoc paired analysis for the NN chain."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from nutrition5k.ingredient_head_report import create_report

if __name__ == "__main__":
    report = create_report()
    for row in report["comparisons"]:
        print(row["comparison"], f"gain={row['improvement_percent']:.2f}% Holm p={row['holm_p']:.4g}")
