"""Run the fixed 60-fit NN augmentation/learning-curve experiment (train only)."""
from pathlib import Path
import argparse
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from nutrition5k.nn_augmentation import run_study

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu-threads", type=int, default=2)
    args = parser.parse_args()
    if args.cpu_threads < 1:
        parser.error("--cpu-threads must be positive")
    report = run_study(cpu_threads=args.cpu_threads)
    print(f"Completed {report['completed_fits']} fits in {report['runtime_seconds']:.1f}s", flush=True)
